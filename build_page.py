import pandas as pd
import json
import os

def load_and_filter_data():
    try:
        # 讀取總表（標的證券代號用字串讀取，避免 ETF 代號如 0050 的前導 0 被當成數字吃掉）
        df = pd.read_csv('期現貨套利機會總表_含券額版.csv', encoding='utf-8-sig', dtype={'標的證券代號': str})
    except FileNotFoundError:
        print("錯誤：找不到 '期現貨套利機會總表_含券額版.csv'，請確認檔案路徑！")
        return pd.DataFrame(), ""

    # --- 條件篩選邏輯 (與原 Streamlit 完全一致) ---
    df = df[df['是否處置股'] != '是']
    df = df[df['是否有股東會預告'] != '是']
    
    mask_short_risk = (df['價差比率(%)'] < 0) & (df['融券餘額'] == 0)
    df = df[~mask_short_risk]
    
    # 只保留「近月」合約：依資料中的交易日期自動判斷當月，不再寫死 202606。
    # 個股期貨到期日固定在當月第三個星期三，所以近月合約必然在月底前到期（如 6/30）。
    df['到期月份(週別)'] = df['到期月份(週別)'].astype(str).str.strip()
    trade_dates = pd.to_datetime(df['交易日期'], errors='coerce')
    near_month = trade_dates.max().strftime('%Y%m') if trade_dates.notna().any() else ""
    if near_month:
        df = df[df['到期月份(週別)'] == near_month]
    
    return df, near_month

def generate_html():
    df_clean, near_month = load_and_filter_data()
    if df_clean.empty:
        return

    # 將 DataFrame 轉換為前端方便處理的 Dict List
    # 確保數值欄位型態正確，避免 JSON 轉換出錯
    records = df_clean.to_dict(orient='records')
    json_data = json.dumps(records, ensure_ascii=False)

    near_month_title = f"({near_month[:4]}年{int(near_month[4:6])}月合約)" if near_month else ""
    near_month_caption = f"且僅顯示近月（{near_month}）合約。" if near_month else ""

    # HTML 樣板
    html_template = """<!DOCTYPE html>
<html lang="zh-TW">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>期現貨套利決策系統</title>
    <script src="https://cdn.tailwindcss.com"></script>
</head>
<body class="bg-gray-900 text-gray-100 min-h-screen font-sans">

    <header class="bg-gray-800 border-b border-gray-700 p-4 sticky top-0 z-50 shadow-md">
        <div class="max-w-7xl mx-auto flex flex-col md:flex-row justify-between items-center gap-4">
            <h1 class="text-2xl font-bold text-emerald-400 cursor-pointer" onclick="showDashboard()">📊 期現貨套利決策系統 <span class="text-xs text-gray-400">__NEAR_MONTH_TITLE__</span></h1>
            <div class="w-full md:w-80">
                <input type="text" id="searchInput" oninput="handleSearch()" placeholder="🔍 輸入證券代號或名稱搜尋..." class="w-full bg-gray-700 text-white placeholder-gray-400 border border-gray-600 rounded-lg px-4 py-2 focus:outline-none focus:border-emerald-500">
            </div>
        </div>
    </header>

    <main class="max-w-7xl mx-auto p-4 md:p-6">
        <div id="dashboardView">
            <p class="text-gray-400 mb-6 text-sm">💡 系統已自動剔除：處置股、股東會停券股、無券可放空的逆價差股，__NEAR_MONTH_CAPTION__</p>
            
            <div class="flex border-b border-gray-700 mb-6">
                <button id="tabPosBtn" onclick="switchTab('positive')" class="py-2.5 px-6 font-medium border-b-2 border-emerald-500 text-emerald-400 focus:outline-none transition-colors">
                    📈 正價差套利機會 (<span id="posCount">0</span>)
                </button>
                <button id="tabNegBtn" onclick="switchTab('negative')" class="py-2.5 px-6 font-medium border-b-2 border-transparent text-gray-400 hover:text-gray-200 focus:outline-none transition-colors">
                    📉 逆價差套利機會 (<span id="negCount">0</span>)
                </button>
            </div>

            <div class="bg-gray-800 border border-gray-700 rounded-xl overflow-hidden shadow-xl">
                <div class="overflow-x-auto">
                    <table class="w-full text-left border-collapse">
                        <thead>
                            <tr class="bg-gray-700 text-gray-300 text-sm uppercase tracking-wider">
                                <th class="p-4">代號</th>
                                <th class="p-4">名稱</th>
                                <th class="p-4">契約</th>
                                <th class="p-4">到期月</th>
                                <th class="p-4 text-right">現貨收盤</th>
                                <th class="p-4 text-right">期貨收盤</th>
                                <th class="p-4 text-right">絕對價差</th>
                                <th class="p-4 text-right">價差比率</th>
                                <th class="p-4 text-right">融券餘額</th>
                                <th class="p-4 text-center">操作</th>
                            </tr>
                        </thead>
                        <tbody id="tableBody" class="divide-y divide-gray-700 text-sm text-gray-300">
                            </tbody>
                    </table>
                </div>
            </div>
        </div>

        <div id="detailView" class="hidden">
            <button onclick="showDashboard()" class="mb-6 px-4 py-2 bg-gray-800 hover:bg-gray-700 text-gray-300 border border-gray-600 rounded-lg text-sm transition-colors">
                ⬅️ 返回首頁總覽
            </button>

            <div class="bg-gray-800 border border-gray-700 rounded-xl p-6 shadow-xl mb-6">
                <h2 class="text-2xl font-bold text-white mb-2" id="detTitle">股票名稱 (0000)</h2>
                <p class="text-sm text-gray-400 mb-6" id="detSpec">合約規格: -- | 到期月份: --</p>

                <div class="grid grid-cols-1 md:grid-cols-3 gap-4 mb-6">
                    <div class="bg-gray-700/50 p-4 rounded-lg border border-gray-600">
                        <span class="text-xs text-gray-400 block mb-1">🏪 現貨收盤價</span>
                        <span class="text-xl font-bold text-white" id="mSpot">$--</span>
                    </div>
                    <div class="bg-gray-700/50 p-4 rounded-lg border border-gray-600">
                        <span class="text-xs text-gray-400 block mb-1">📈 期貨收盤價</span>
                        <span class="text-xl font-bold text-white" id="mFuture">$--</span>
                    </div>
                    <div class="bg-gray-700/50 p-4 rounded-lg border border-gray-600">
                        <span class="text-xs text-gray-400 block mb-1" id="mBasisLabel">📊 目前價差型態</span>
                        <div class="flex justify-between items-baseline">
                            <span class="text-xl font-bold" id="mBasisAbs">--</span>
                            <span class="text-sm font-semibold" id="mBasisPct">--</span>
                        </div>
                    </div>
                </div>

                <hr class="border-gray-700 my-6">

                <h3 class="text-lg font-bold text-emerald-400 mb-4">🧮 模擬套利成本與利潤試算表單</h3>
                <div class="grid grid-cols-1 md:grid-cols-2 gap-8">
                    <div class="bg-gray-700/30 p-5 rounded-lg border border-gray-700">
                        <h4 class="text-md font-bold text-white mb-3 border-b border-gray-600 pb-2">🏬 現貨交易設定</h4>
                        <div class="space-y-4">
                            <div>
                                <label class="block text-xs text-gray-400 mb-1">現貨張數 (1張=1000股):</label>
                                <input type="number" id="inpSpotLots" value="2" min="1" step="1" oninput="onSpotLotsChange()" class="w-full bg-gray-800 border border-gray-600 rounded px-3 py-1.5 text-white focus:outline-none focus:border-emerald-500">
                                <span class="text-[10px] text-gray-500">已與期貨口數連動 (2張=1口)</span>
                            </div>
                            <div>
                                <label class="block text-xs text-gray-400 mb-1">現貨手續費率 (%):</label>
                                <div class="grid grid-cols-2 gap-2">
                                    <div>
                                        <input type="number" id="inpSpotFee" value="0.1425" step="0.0001" min="0" oninput="calculateArbitrage()" class="w-full bg-gray-800 border border-gray-600 rounded px-3 py-1.5 text-white focus:outline-none focus:border-emerald-500" title="券商牌告手續費率">
                                        <span class="text-[10px] text-gray-500">牌告費率</span>
                                    </div>
                                    <div>
                                        <input type="number" id="inpSpotFeeDiscount" value="10" step="0.1" min="0" max="10" oninput="calculateArbitrage()" class="w-full bg-gray-800 border border-gray-600 rounded px-3 py-1.5 text-white focus:outline-none focus:border-emerald-500" title="手續費折數，例如 6 折請輸入 6">
                                        <span class="text-[10px] text-gray-500">折數 (10折=不打折)</span>
                                    </div>
                                </div>
                            </div>
                            <div class="flex items-center pt-2">
                                <input type="checkbox" id="chkMarginShort" onchange="calculateArbitrage()" class="w-4 h-4 text-emerald-500 bg-gray-800 border-gray-600 rounded focus:ring-emerald-500">
                                <label for="chkMarginShort" class="ml-2 text-sm text-gray-300">是否需要融券放空現貨？</label>
                            </div>
                            <div class="text-xs text-gray-400 space-y-1 bg-gray-800/50 p-2 rounded border border-gray-700/60 mt-2">
                                <p>現貨總總價值: <span id="lblSpotVal" class="text-gray-200">$--</span></p>
                                <p>↳ 實際費率: <span id="lblSpotFeeRate" class="text-gray-200">--</span> | 估計手續費: <span id="lblSpotFee" class="text-gray-200">$--</span></p>
                                <p>↳ 交易稅 (0.03%): <span id="lblSpotTax" class="text-gray-200">$--</span></p>
                                <p id="lblInterestRow" class="hidden">↳ 融券利息費用 (0.08%): <span id="lblSpotInterest" class="text-gray-200">$--</span></p>
                            </div>
                        </div>
                    </div>

                    <div class="bg-gray-700/30 p-5 rounded-lg border border-gray-700">
                        <h4 class="text-md font-bold text-white mb-3 border-b border-gray-600 pb-2">⚡ 期貨交易設定</h4>
                        <div class="space-y-4">
                            <div>
                                <label class="block text-xs text-gray-400 mb-1">期貨口數 (1口=2000股):</label>
                                <input type="number" id="inpFutLots" value="1" min="1" step="1" oninput="onFutLotsChange()" class="w-full bg-gray-800 border border-gray-600 rounded px-3 py-1.5 text-white focus:outline-none focus:border-emerald-500">
                                <span class="text-[10px] text-gray-500">已與現貨張數連動 (1口=2張)</span>
                            </div>
                            <div>
                                <label class="block text-xs text-gray-400 mb-1">期貨單口手續費 (元):</label>
                                <input type="number" id="inpFutFee" value="30" step="5" min="0" oninput="calculateArbitrage()" class="w-full bg-gray-800 border border-gray-600 rounded px-3 py-1.5 text-white focus:outline-none focus:border-emerald-500">
                            </div>
                            <div>
                                <label class="block text-xs text-gray-400 mb-1">期貨原始保證金率 (%):</label>
                                <input type="number" id="inpFutMarginRate" value="13.5" step="0.1" min="0" oninput="calculateArbitrage()" class="w-full bg-gray-800 border border-gray-600 rounded px-3 py-1.5 text-white focus:outline-none focus:border-emerald-500">
                            </div>
                            <div class="text-xs text-gray-400 space-y-1 bg-gray-800/50 p-2 rounded border border-gray-700/60 mt-2">
                                <p>期貨名目總價值: <span id="lblFutVal" class="text-gray-200">$--</span></p>
                                <p>↳ 🔒 需押期貨保證金: <span id="lblFutMargin" class="text-gray-200">$--</span></p>
                                <p>↳ 估計手續費: <span id="lblFutFee" class="text-gray-200">$--</span> | 交易稅 (0.0002%): <span id="lblFutTax" class="text-gray-200">$--</span></p>
                            </div>
                        </div>
                    </div>
                </div>

                <hr class="border-gray-700 my-6">

                <h3 class="text-lg font-bold text-white mb-4">🏁 套利利潤分析結果</h3>
                <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div class="bg-blue-950/40 border border-blue-800 rounded-lg p-4">
                        <p class="text-sm text-blue-300 font-semibold mb-2" id="resStrategyDesc">執行策略: --</p>
                        <span class="text-xs text-gray-400 block mb-1">總交易交易成本 (現貨+期貨)</span>
                        <span class="text-xl font-bold text-white" id="resTotalCost">$--</span>
                    </div>
                    <div id="resProfitCard" class="border rounded-lg p-4 flex flex-col justify-center">
                        <p class="text-sm font-bold mb-1" id="resProfitStatus">預估淨利潤</p>
                        <span class="text-2xl font-black" id="resNetProfit">$--</span>
                    </div>
                </div>
            </div>
        </div>
    </main>

    <script>
        // 核心資料注入
        const rawData = __DATA_PLACEHOLDER__;
        
        let currentTab = 'positive'; // 'positive' or 'negative'
        let currentKeyword = '';
        let selectedRow = null;

        // 初始化
        window.onload = () => {
            renderTable();
        };

        // 切換頁籤
        function switchTab(type) {
            currentTab = type;
            const posBtn = document.getElementById('tabPosBtn');
            const negBtn = document.getElementById('tabNegBtn');
            
            if(type === 'positive') {
                posBtn.className = "py-2.5 px-6 font-medium border-b-2 border-emerald-500 text-emerald-400 focus:outline-none transition-colors";
                negBtn.className = "py-2.5 px-6 font-medium border-b-2 border-transparent text-gray-400 hover:text-gray-200 focus:outline-none transition-colors";
            } else {
                negBtn.className = "py-2.5 px-6 font-medium border-b-2 border-emerald-500 text-emerald-400 focus:outline-none transition-colors";
                posBtn.className = "py-2.5 px-6 font-medium border-b-2 border-transparent text-gray-400 hover:text-gray-200 focus:outline-none transition-colors";
            }
            renderTable();
        }

        // 搜尋處理
        function handleSearch() {
            currentKeyword = document.getElementById('searchInput').value.trim().toLowerCase();
            renderTable();
        }

        // 格式化數字
        const fmt = (num) => new Intl.NumberFormat('zh-TW', { maximumFractionDigits: 0 }).format(num);
        const fmt2 = (num) => new Intl.NumberFormat('zh-TW', { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(num);

        // 渲染大表格
        function renderTable() {
            const tbody = document.getElementById('tableBody');
            tbody.innerHTML = '';

            // 1. 關鍵字過濾
            let filtered = rawData.filter(item => {
                if (!currentKeyword) return true;
                return String(item['標對證券代號'] || item['標的證券代號']).toLowerCase().includes(currentKeyword) || 
                       String(item['標的證券名稱']).toLowerCase().includes(currentKeyword);
            });

            // 2. 正逆價差分流與排序
            let positiveList = filtered.filter(item => item['絕對價差'] >= 0).sort((a,b) => b['價差比率(%)'] - a['價差比率(%)']);
            let negativeList = filtered.filter(item => item['絕對價差'] < 0).sort((a,b) => a['價差比率(%)'] - b['價差比率(%)']);

            // 更新 Tabs 上計數器
            document.getElementById('posCount').innerText = positiveList.length;
            document.getElementById('negCount').innerText = negativeList.length;

            let targetList = currentTab === 'positive' ? positiveList : negativeList;

            if(targetList.length === 0) {
                tbody.innerHTML = `<tr><td colspan="10" class="p-8 text-center text-gray-500">查無對應的套利標的資料</td></tr>`;
                return;
            }

            targetList.forEach(row => {
                const tr = document.createElement('tr');
                tr.className = "hover:bg-gray-700/50 transition-colors";
                
                const code = row['標的證券代號'];
                const name = row['標的證券名稱'];
                const basisAbs = row['絕對價差'];
                const basisPct = row['價差比率(%)'];

                tr.innerHTML = `
                    <td class="p-4 font-mono font-medium text-emerald-400">${code}</td>
                    <td class="p-4 font-bold text-white">${name}</td>
                    <td class="p-4">${row['契約'] || ''}</td>
                    <td class="p-4">${row['到期月份(週別)']}</td>
                    <td class="p-4 text-right font-mono">$${fmt2(row['收盤價_現貨'])}</td>
                    <td class="p-4 text-right font-mono">$${fmt2(row['收盤價_期貨'])}</td>
                    <td class="p-4 text-right font-mono ${basisAbs >= 0 ? 'text-emerald-400':'text-rose-400'}">${basisAbs >= 0 ? '+':''}${fmt2(basisAbs)}</td>
                    <td class="p-4 text-right font-mono font-semibold ${basisPct >= 0 ? 'text-emerald-400':'text-rose-400'}">${basisPct >= 0 ? '+':''}${fmt2(basisPct)}%</td>
                    <td class="p-4 text-right font-mono">${fmt(row['融券餘額'])}</td>
                    <td class="p-4 text-center">
                        <button onclick="goToDetail('${code}')" class="bg-emerald-600 hover:bg-emerald-500 text-white font-semibold text-xs px-3 py-1.5 rounded transition-colors shadow">
                            詳細試算
                        </button>
                    </td>
                `;
                tbody.appendChild(tr);
            });
        }

        // 前往細頁
        function goToDetail(stockCode) {
            selectedRow = rawData.find(item => String(item['標的證券代號']) === String(stockCode));
            if(!selectedRow) return;

            // 隱藏總表，顯示詳細
            document.getElementById('dashboardView').classList.add('hidden');
            document.getElementById('detailView').classList.remove('hidden');

            // 填入個股基本資訊
            document.getElementById('detTitle').innerText = `${selectedRow['標的證券名稱']} (${selectedRow['標的證券代號']})`;
            document.getElementById('detSpec').innerText = `合約規格: ${selectedRow['契約'] || '個股期'} | 到期月份: ${selectedRow['到期月份(週別)']}`;
            
            document.getElementById('mSpot').innerText = `$${fmt2(selectedRow['收盤價_現貨'])}`;
            document.getElementById('mFuture').innerText = `$${fmt2(selectedRow['收盤價_期貨'])}`;

            const isPos = selectedRow['絕對價差'] >= 0;
            const basisLabel = document.getElementById('mBasisLabel');
            const basisAbs = document.getElementById('mBasisAbs');
            const basisPct = document.getElementById('mBasisPct');

            if(isPos) {
                basisLabel.innerText = "📊 目前價差型態 (🟢 正價差)";
                basisAbs.className = "text-xl font-bold text-emerald-400";
                basisPct.className = "text-sm font-semibold text-emerald-400";
            } else {
                basisLabel.innerText = "📊 目前價差型態 (🔴 逆價差)";
                basisAbs.className = "text-xl font-bold text-rose-400";
                basisPct.className = "text-sm font-semibold text-rose-400";
            }
            basisAbs.innerText = `${isPos ? '+':''}${fmt2(selectedRow['絕對價差'])}`;
            basisPct.innerText = `${isPos ? '+':''}${fmt2(selectedRow['價差比率(%)'])}%`;

            // 自動化預設試算表單設定
            document.getElementById('chkMarginShort').checked = !isPos;
            
            // 預設期貨口數連動 (現貨預設2張 = 期貨1口)
            document.getElementById('inpSpotLots').value = 2;
            document.getElementById('inpFutLots').value = 1;

            // 執行第一次利潤計算
            calculateArbitrage();
        }

        // 返回首頁
        function showDashboard() {
            document.getElementById('detailView').classList.add('hidden');
            document.getElementById('dashboardView').classList.remove('hidden');
            selectedRow = null;
        }

        // 現貨張數 與 期貨口數 連動：1口期貨 = 2張現貨股票 (2000股 / 1000股)
        function onSpotLotsChange() {
            const spotLots = parseInt(document.getElementById('inpSpotLots').value) || 0;
            const futLots = Math.max(1, Math.round(spotLots / 2));
            document.getElementById('inpFutLots').value = futLots;
            calculateArbitrage();
        }

        function onFutLotsChange() {
            const futLots = parseInt(document.getElementById('inpFutLots').value) || 0;
            const spotLots = Math.max(1, futLots * 2);
            document.getElementById('inpSpotLots').value = spotLots;
            calculateArbitrage();
        }

        // 動態試算利潤邏輯
        function calculateArbitrage() {
            if(!selectedRow) return;

            const spotPrice = selectedRow['收盤價_現貨'];
            const futurePrice = selectedRow['收盤價_期貨'];
            const isPositiveBasis = selectedRow['絕對價差'] >= 0;

            // 讀取輸入數值
            const spotLots = parseInt(document.getElementById('inpSpotLots').value) || 0;
            const spotFeeListed = (parseFloat(document.getElementById('inpSpotFee').value) || 0) / 100;
            const spotFeeDiscount = parseFloat(document.getElementById('inpSpotFeeDiscount').value);
            const spotFeeRate = spotFeeListed * ((isNaN(spotFeeDiscount) ? 10 : spotFeeDiscount) / 10); // 折數：6折=乘以0.6
            const needMarginShort = document.getElementById('chkMarginShort').checked;
            
            const futureLots = parseInt(document.getElementById('inpFutLots').value) || 0;
            const futureFeeSingle = parseFloat(document.getElementById('inpFutFee').value) || 0;
            const marginReqRate = (parseFloat(document.getElementById('inpFutMarginRate').value) || 0) / 100;

            // --- 1. 現貨成本計算 ---
            const spotTotalValue = spotPrice * spotLots * 1000;
            const spotFee = spotTotalValue * spotFeeRate;
            const spotTax = spotLots * spotPrice * 0.0003 * 1000; // 張數*價格*0.03%
            
            const marginInterestRate = needMarginShort ? 0.0008 : 0.0;
            const spotInterest = spotTotalValue * marginInterestRate;

            // 更新現貨小提示 UI
            document.getElementById('lblSpotVal').innerText = `$${fmt(spotTotalValue)}`;
            document.getElementById('lblSpotFeeRate').innerText = `${(spotFeeRate * 100).toFixed(4)}%`;
            document.getElementById('lblSpotFee').innerText = `$${fmt(spotFee)}`;
            document.getElementById('lblSpotTax').innerText = `$${fmt(spotTax)}`;
            
            const interestRow = document.getElementById('lblInterestRow');
            if(needMarginShort) {
                interestRow.classList.remove('hidden');
                document.getElementById('lblSpotInterest').innerText = `$${fmt(spotInterest)}`;
            } else {
                interestRow.classList.add('hidden');
            }

            // --- 2. 期貨成本計算 ---
            const futureNominalValue = futurePrice * futureLots * 2000;
            const futureFee = futureFeeSingle * futureLots;
            const futureTax = futureLots * futurePrice * 2000 * 0.000002; // 0.0002%
            const futureMargin = futureNominalValue * marginReqRate;

            // 更新期貨小提示 UI
            document.getElementById('lblFutVal').innerText = `$${fmt(futureNominalValue)}`;
            document.getElementById('lblFutMargin').innerText = `$${fmt(futureMargin)}`;
            document.getElementById('lblFutFee').innerText = `$${fmt(futureFee)}`;
            document.getElementById('lblFutTax').innerText = `$${fmt(futureTax)}`;

            // --- 3. 總損益結算 ---
            const totalTransactionCost = spotFee + spotTax + spotInterest + futureFee + futureTax;
            document.getElementById('resTotalCost').innerText = `$${fmt(totalTransactionCost)}`;

            // 以期貨口數對齊的總股數為主
            const totalTradedShares = futureLots * 2000;
            let grossProfit = 0;
            let strategyDesc = "";

            if (isPositiveBasis) {
                grossProfit = (futurePrice - spotPrice) * totalTradedShares;
                strategyDesc = "執行【正價差套利】: 買現貨股票 + 賣出個股期貨，鎖定價差";
            } else {
                grossProfit = (spotPrice - futurePrice) * totalTradedShares;
                strategyDesc = "執行【逆價差套利】: 融券放空現貨 + 買進個股期貨，鎖定價差";
            }

            const netProfit = grossProfit - totalTransactionCost;
            document.getElementById('resStrategyDesc').innerText = `💡 建議策略: ${strategyDesc}`;

            // 更新利潤看板顏色與文字
            const profitCard = document.getElementById('resProfitCard');
            const profitStatus = document.getElementById('resProfitStatus');
            const netProfitTxt = document.getElementById('resNetProfit');

            if(netProfit > 0) {
                profitCard.className = "border border-emerald-800 bg-emerald-950/40 rounded-lg p-4 flex flex-col justify-center";
                profitStatus.className = "text-sm text-emerald-400 font-bold mb-1";
                profitStatus.innerText = "💰 有利可圖！預估淨利潤：";
                netProfitTxt.className = "text-2xl font-black text-emerald-400";
                netProfitTxt.innerText = `$${fmt(netProfit)}`;
            } else {
                profitCard.className = "border border-rose-800 bg-rose-950/40 rounded-lg p-4 flex flex-col justify-center";
                profitStatus.className = "text-sm text-rose-400 font-bold mb-1";
                profitStatus.innerText = "❌ 無利可圖 / 成本過高！預估淨損益：";
                netProfitTxt.className = "text-2xl font-black text-rose-400";
                netProfitTxt.innerText = `$${fmt(netProfit)}`;
            }
        }
    </script>
</body>
</html>
"""

    # 將 Python JSON 資料塞入前端 `__DATA_PLACEHOLDER__` 位置
    html_output = html_template.replace('__DATA_PLACEHOLDER__', json_data)
    html_output = html_output.replace('__NEAR_MONTH_TITLE__', near_month_title)
    html_output = html_output.replace('__NEAR_MONTH_CAPTION__', near_month_caption)

    # 輸出最終網頁檔
    output_filename = 'index.html'
    with open(output_filename, 'w', encoding='utf-8') as f:
        f.write(html_output)
        
    print(f"🎉 網頁生成成功！請雙擊打開當前目錄下的 '{output_filename}' 檢視。")

if __name__ == "__main__":
    generate_html()