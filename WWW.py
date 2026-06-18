import pandas as pd

print("正在讀取 7 張檔案並進行精準編碼與對齊調整...")

# ==========================================
# 1. 精準編碼讀取
# ==========================================
with open('證卷與期貨代號.csv', 'r', encoding='utf-8', errors='ignore') as f:
    df_mapping = pd.read_csv(f)

with open('現貨收盤價.csv', 'r', encoding='cp950', errors='ignore') as f:
    df_spot = pd.read_csv(f, sep='\t')

with open('除權息名單.csv', 'r', encoding='cp950', errors='ignore') as f:
    df_dividend = pd.read_csv(f)

with open('期貨價格.csv', 'r', encoding='cp950', errors='ignore') as f:
    df_future = pd.read_csv(f)

with open('處置股列表.csv', 'r', encoding='cp950', errors='ignore') as f:
    df_disposal = pd.read_csv(f)

with open('股東會預告表.csv', 'r', encoding='cp950', errors='ignore') as f:
    df_meeting = pd.read_csv(f)

with open('融卷餘額.csv', 'r', encoding='cp950', errors='ignore') as f:
    df_margin = pd.read_csv(f)


# ==========================================
# 2. 全面清洗所有表格的欄位隱形空白與BOM頭
# ==========================================
for df in [df_mapping, df_spot, df_dividend, df_future, df_disposal, df_meeting, df_margin]:
    df.columns = df.columns.str.strip().str.replace(r'\ufeff', '', regex=True).str.replace('ï»¿', '')


# ==========================================
# 3. 【順位前移】欄位名稱自動校正（防呆機制）
# ==========================================
# 現貨表防呆：如果找不到 '證券代號'，自動尋找替代或強制指定第一個欄位
if '證券代號' not in df_spot.columns:
    spot_id_col = [c for c in df_spot.columns if '代號' in c or '代碼' in c or '股票' in c or '證券' in c]
    if spot_id_col: 
        df_spot.rename(columns={spot_id_col[0]: '證券代號'}, inplace=True)
    else:
        # 如果因為編碼或特殊原因連關鍵字都沒有，直接抓第一個欄位當代號
        df_spot.rename(columns={df_spot.columns[0]: '證券代號'}, inplace=True)

if '收盤價' not in df_spot.columns:
    spot_price_col = [c for c in df_spot.columns if '收盤' in c or '價格' in c]
    if spot_price_col: df_spot.rename(columns={spot_price_col[0]: '收盤價'}, inplace=True)

# 融券餘額表防呆
if '股票代號' not in df_margin.columns:
    margin_id_col = [c for c in df_margin.columns if '代號' in c or '代碼' in c or '股票' in c or '證券' in c]
    if margin_id_col: df_margin.rename(columns={margin_id_col[0]: '股票代號'}, inplace=True)

# 除權息名單防呆
if '股票代號' not in df_dividend.columns:
    div_id_col = [c for c in df_dividend.columns if '代號' in c or '代碼' in c or '股票' in c]
    if div_id_col: df_dividend.rename(columns={div_id_col[0]: '股票代號'}, inplace=True)

# 處置股防呆
if '證券代號' not in df_disposal.columns:
    disp_id_col = [c for c in df_disposal.columns if '代號' in c or '代碼' in c or '股票' in c]
    if disp_id_col: df_disposal.rename(columns={disp_id_col[0]: '證券代號'}, inplace=True)

# 股東會防呆
if '公司代號' not in df_meeting.columns:
    meet_id_col = [c for c in df_meeting.columns if '代號' in c or '代碼' in c or '公司' in c]
    if meet_id_col: df_meeting.rename(columns={meet_id_col[0]: '公司代號'}, inplace=True)


# ==========================================
# 4. 資料前處理與文字清洗 (此時欄位有名稱了，不會再報 KeyError)
# ==========================================
df_mapping['期貨商品代號'] = df_mapping['期貨商品代號'].astype(str).str.strip()
df_mapping['標的證券代號'] = df_mapping['標的證券代號'].astype(str).str.strip()
df_spot['證券代號'] = df_spot['證券代號'].astype(str).str.strip()
df_future['契約'] = df_future['契約'].astype(str).str.strip()
df_future['到期月份(週別)'] = df_future['到期月份(週別)'].astype(str).str.strip()
df_dividend['股票代號'] = df_dividend['股票代號'].astype(str).str.strip()
df_disposal['證券代號'] = df_disposal['證券代號'].astype(str).str.strip()
df_meeting['公司代號'] = df_meeting['公司代號'].astype(str).str.strip()
df_margin['股票代號'] = df_margin['股票代號'].astype(str).str.strip()

# 排除「跨月價差」報價列（到期月份含 '/'，例如 202606/202607）
# 這種列的「收盤價」其實是兩個月份合約之間的價差報價，不是某一口合約的實際成交價，
# 混進來會讓近月篩選誤把價差數字當成絕對價格，產生離譌的套利結果。
df_future = df_future[~df_future['到期月份(週別)'].str.contains('/')].copy()

# 轉換數值欄位
df_spot['收盤價'] = pd.to_numeric(df_spot['收盤價'], errors='coerce')
df_future['收盤價'] = pd.to_numeric(df_future['收盤價'], errors='coerce')

# 個股期貨常常當天零成交，交易所的「收盤價」欄位會是「-」（即上面轉換後的 NaN）。
# 此時改用「結算價」(交易所每日公告、用於計算保證金與損益的官方價格) 來補值，
# 避免超過一半的合約因為沒有成交量就整列被當成沒有期貨價格。
if '結算價' in df_future.columns:
    df_future['結算價'] = pd.to_numeric(df_future['結算價'].astype(str).str.replace(',', ''), errors='coerce')
    df_future['收盤價'] = df_future['收盤價'].fillna(df_future['結算價'])

if '現金股利' in df_dividend.columns:
    df_dividend['現金股利'] = pd.to_numeric(df_dividend['現金股利'], errors='coerce')

# 強轉融券與借券餘額為數字
for col in ['融券餘額', '借券賣出餘額']:
    if col in df_margin.columns:
        df_margin[col] = df_margin[col].astype(str).str.replace(',', '')
        df_margin[col] = pd.to_numeric(df_margin[col], errors='coerce')

# --- ETF 標的代號修正 ---
# 「證卷與期貨代號.csv」裡 ETF 的代號常因 Excel/CSV 自動去除前導 0 而出錯，
# 例如 元大上證50ETF 應為 006206，檔案裡卻變成 6206；
# 而 6206 剛好是另一家公司「飛捷」的真實股票代號，導致對到現貨價格時誤抓成飛捷的收盤價(141.5)，
# 而不是元大上證50ETF真正的價格(約36元)，使絕對價差、價差比率全部失真。

# 另外發現「期貨商品代號」PFF / SSF（元大高股息ETF）對照表上寫的代號是 56，
# 但元大高股息ETF真正的代號是 55；補零後的 0056 剛好又是另一檔真實存在的基金「富邦摩台」，
# 導致誤抓到 $319.25 這個完全不相關的價格。這是對照表本身打錯字，不是前導0被去掉的問題，
# 所以在補零修正之前先手動校正這個已知的代號錯誤。
known_code_corrections = {
    'PFF': '55',
    'SSF': '55',
}
df_mapping['標的證券代號'] = df_mapping.apply(
    lambda r: known_code_corrections.get(r['期貨商品代號'], r['標的證券代號']), axis=1
)

# 這裡只針對名稱含 "ETF" 的商品，嘗試用補零後的代號去比對現貨檔，找得到才覆寫，
# 避免影響一般個股代號。
spot_code_set = set(df_spot['證券代號'])

def _fix_etf_underlying_code(row):
    code, name = row['標的證券代號'], str(row['標的證券名稱'])
    if 'ETF' in name:
        padded = '00' + code  # 臺灣 ETF 代號一律以「00」開頭，CSV/Excel 常把這個前導 00 去掉
        if padded in spot_code_set:
            return padded
    return code

df_mapping['標的證券代號'] = df_mapping.apply(_fix_etf_underlying_code, axis=1)


# ==========================================
# 5. 【核心交織】多表大對齊與整合
# ==========================================
print("進行跨維度 7 表交叉數據對齊...")

# Step 5-1: 期貨價格 + 期現貨代號對照
df_merged = pd.merge(df_future, df_mapping, left_on='契約', right_on='期貨商品代號', how='inner')

# Step 5-2: 串接現貨收盤價
spot_cols = ['證券代號', '收盤價']
if '成交股數' in df_spot.columns: spot_cols.append('成交股數')
df_merged = pd.merge(df_merged, df_spot[spot_cols], left_on='標的證券代號', right_on='證券代號', how='inner', suffixes=('_期貨', '_現貨'))

# Step 5-3: 串接除權息名單
if '現金股利' in df_dividend.columns:
    df_merged = pd.merge(df_merged, df_dividend[['股票代號', '現金股利']], left_on='標的證券代號', right_on='股票代號', how='left')
    df_merged['現金股利'] = df_merged['現金股利'].fillna(0)
else:
    df_merged['現金股利'] = 0

# Step 5-4: 串接「融券餘額」與「借券賣出餘額」
margin_cols = ['股票代號', '融券餘額', '借券賣出餘額']
margin_cols = [c for c in margin_cols if c in df_margin.columns or c == '股票代號']
df_merged = pd.merge(df_merged, df_margin[margin_cols], left_on='標的證券代號', right_on='股票代號', how='left')
df_merged['融券餘額'] = df_merged['融券餘額'].fillna(0)
df_merged['借券賣出餘額'] = df_merged['借券賣出餘額'].fillna(0)

# Step 5-5: 標記風險因子
df_merged['是否處置股'] = df_merged['標的證券代號'].isin(df_disposal['證券代號']).map({True: '是', False: '否'})
df_merged['是否有股東會預告'] = df_merged['標的證券代號'].isin(df_meeting['公司代號']).map({True: '是', False: '否'})


# ==========================================
# 6. 套利指標計算與排序
# ==========================================
df_merged['絕對價差'] = df_merged['收盤價_期貨'] - df_merged['收盤價_現貨']
df_merged['價差比率(%)'] = (df_merged['絕對價差'] / df_merged['收盤價_現貨']) * 100
df_merged['扣息後實質價差'] = df_merged['絕對價差'] + df_merged['現金股利']

# 精選核心輸出欄位
final_columns = [
    '交易日期', '標的證券代號', '標的證券名稱', '契約', '到期月份(週別)',
    '收盤價_現貨', '收盤價_期貨', '絕對價差', '價差比率(%)', '扣息後實質價差',
    '融券餘額', '借券賣出餘額', '是否處置股', '是否有股東會預告'
]
final_columns = [col for col in final_columns if col in df_merged.columns]
df_download = df_merged[final_columns]

# 依價差比率由大到小排序
df_download = df_download.sort_values(by='價差比率(%)', ascending=False)


# ==========================================
# 7. 自動下載 (儲存) 檔案
# ==========================================
output_filename = '期現貨套利機會總表_含券額版.csv'
df_download.to_csv(output_filename, index=False, encoding='utf-8-sig')

print("\n" + "="*50)
print(f"🎉 成功整合融券數據！檔案已儲存至： {output_filename}")
print(f"📊 目前總表包含 {len(df_download)} 筆套利追蹤標的。")
print("="*50)
print(df_download[['契約', '標的證券代號', '價差比率(%)', '融券餘額', '借券賣出餘額']].head())