import streamlit as st
import pandas as pd
import numpy as np

# 設定網頁標題與寬度
st.set_page_config(page_title="期現貨套利決策系統", layout="wide")

# ==========================================
# 1. 讀取並動態篩選資料
# ==========================================
@st.cache_data
def load_and_filter_data():
    try:
        # 讀取剛剛生成的總表（標的證券代號用字串讀取，避免 ETF 代號如 0050 的前導 0 被當成數字吃掉）
        df = pd.read_csv('期現貨套利機會總表_含券額版.csv', encoding='utf-8-sig', dtype={'標的證券代號': str})
    except FileNotFoundError:
        st.error("找不到 '期現貨套利機會總表_含券額版.csv'，請先運行前的資料對齊程式！")
        return pd.DataFrame(), ""

    # --- 條件篩選邏輯 ---
    # 條件 1: 是否處置股 = 是 -> 剔除
    df = df[df['是否處置股'] != '是']
    
    # 條件 2: 是否有股東會預告 = 是 -> 剔除
    df = df[df['是否有股東會預告'] != '是']
    
    # 條件 3: 價差比率(%) < 0 且 融券餘額 == 0 -> 剔除
    # 建立一個布林遮罩，找出不符合規定的行
    mask_short_risk = (df['價差比率(%)'] < 0) & (df['融券餘額'] == 0)
    df = df[~mask_short_risk]
    
    # 條件 4: 只保留「近月」合約 -> 剔除其他到期月份
    # 改為依資料中的交易日期自動判斷近月（當月），不再寫死 202606。
    # 個股期貨到期日固定在當月第三個星期三，所以近月合約必然在月底(6/30 之類)前到期。
    df['到期月份(週別)'] = df['到期月份(週別)'].astype(str).str.strip()
    trade_dates = pd.to_datetime(df['交易日期'], errors='coerce')
    near_month = trade_dates.max().strftime('%Y%m') if trade_dates.notna().any() else ""
    if near_month:
        df = df[df['到期月份(週別)'] == near_month]
    
    return df, near_month

df_clean, near_month = load_and_filter_data()

# ==========================================
# 2. 網頁導覽設計（首頁 vs 個股詳細試算）
# ==========================================
# 在側邊欄建立搜尋與導覽
st.sidebar.title("🔍 導覽與個股搜尋")
search_query = st.sidebar.text_input("輸入證券代號或名稱搜尋：", "").strip()

# 自動過濾搜尋結果
if search_query:
    df_display = df_clean[
        df_clean['標的證券代號'].astype(str).str.contains(search_query) | 
        df_clean['標的證券名稱'].astype(str).str.contains(search_query)
    ]
else:
    df_display = df_clean

# --- 分流：如果有點擊或搜尋特定個股，進入詳細頁；否則留在首頁 ---
selected_stock = None
if not df_display.empty and search_query != "":
    # 如果搜尋結果只有一筆，或用戶選擇了某一筆
    stock_list = df_display['標的證券名稱'].unique()
    if len(stock_list) == 1:
        selected_stock = df_display.iloc[0]['標的證券代號']
    else:
        chosen = st.sidebar.selectbox("請選擇具體個股：", df_display['標的證券名稱'].unique())
        selected_stock = df_display[df_display['標的證券名稱'] == chosen].iloc[0]['標的證券代號']

# ==========================================
# 3. 網頁主畫面渲染
# ==========================================
if selected_stock is None:
    # --------------------------------------
    # 【首頁】正價差與逆價差結果總覽
    # --------------------------------------
    st.title(f"📊 期現貨套利機會總覽 ({near_month[:4]}年{int(near_month[4:6])}月合約)" if near_month else "📊 期現貨套利機會總覽")
    st.markdown(f"已自動剔除：處置股、股東會停券股、無券可放空的逆價差股，且僅顯示近月（{near_month}）合約。")
    
    # 分流正逆價差
    df_positive = df_clean[df_clean['絕對價差'] >= 0].sort_values(by='價差比率(%)', ascending=False)
    df_negative = df_clean[df_clean['絕對價差'] < 0].sort_values(by='價差比率(%)', ascending=True)
    
    tab1, tab2 = st.tabs(["📈 正價差套利機會 (適合買現貨/賣期貨)", "📉 逆價差套利機會 (適合放現貨/買期貨)"])
    
    with tab1:
        st.subheader(f"正價差標的計 {len(df_positive)} 筆")
        # 拿掉 .style.format，直接輸出乾淨的 dataframe
        st.dataframe(df_positive[[
            '交易日期', '標的證券代號', '標的證券名稱', '契約', '到期月份(週別)', 
            '收盤價_現貨', '收盤價_期貨', '絕對價差', '價差比率(%)', '融券餘額'
        ]], use_container_width=True)
        
    with tab2:
        st.subheader(f"逆價差標的計 {len(df_negative)} 筆")
        # 拿掉 .style.format，直接輸出乾淨的 dataframe
        st.dataframe(df_negative[[
            '交易日期', '標的證券代號', '標的證券名稱', '契約', '到期月份(週別)', 
            '收盤價_現貨', '收盤價_期貨', '絕對價差', '價差比率(%)', '融券餘額'
        ]], use_container_width=True)

else:
    # --------------------------------------
    # 【個股詳細網頁】卡片顯示與試算表單
    # --------------------------------------
    # 撈出該股資料
    row = df_clean[df_clean['標的證券代號'].astype(str) == str(selected_stock)].iloc[0]
    
    st.title(f"🔍 套利個股詳情：{row['標的證券名稱']} ({row['標的證券代號']})")
    st.markdown(f"**合約規格**: {row['契約']} | **到期月份**: {row['到期月份(週別)']}")
    
    # 2個 Card 顯示現貨與期貨價格
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric(label="🏪 現貨收盤價", value=f"${row['收盤價_現貨']:.2f}")
    with col2:
        st.metric(label="📈 期貨收盤價", value=f"${row['收盤價_期貨']:.2f}")
    with col3:
        basis_type = "🟢 正價差" if row['絕對價差'] >= 0 else "🔴 逆價差"
        st.metric(label=f"📊 目前價差型態 ({basis_type})", value=f"{row['絕對價差']:.2f}", delta=f"{row['價差比率(%)']:.2f}%")
        
    st.divider()
    
    # 互動式表單計算成本
    st.subheader("🧮 模擬套利成本與利潤試算表單")
    
    # 根據價差自動預設交易方向
    is_positive_basis = row['絕對價差'] >= 0
    
    col_form1, col_form2 = st.columns(2)
    
    with col_form1:
        st.markdown("### 🏬 現貨交易設定")
        spot_lots = st.number_input("現貨張數 (1張=1000股):", min_value=1, value=2, step=1)
        spot_fee_rate = st.number_input("現貨手續費率 (%):", min_value=0.0, value=0.1425, format="%.4f") / 100
        
        # 根據正逆價差自動判斷是否需要融券
        need_margin_short = st.checkbox("是否需要融券放空現貨？", value=not is_positive_basis)
        margin_interest_rate = 0.0008 if need_margin_short else 0.0
        
        # 計算現貨成本
        spot_total_value = row['收盤價_現貨'] * spot_lots * 1000
        spot_fee = spot_total_value * spot_fee_rate
        spot_tax = spot_lots * row['收盤價_現貨'] * 0.0003 * 1000  # 題目要求: 張數*價格*0.03% (即換算股數)
        spot_interest = spot_total_value * margin_interest_rate
        
        st.caption(f"現貨總總價值: ${spot_total_value:,.0f}")
        st.caption(f"↳ 估計手續費: ${spot_fee:,.0f} | 交易稅: ${spot_tax:,.0f}")
        if need_margin_short:
            st.caption(f"↳ 融券利息費用 (0.08%): ${spot_interest:,.0f}")
            
    with col_form2:
        st.markdown("### ⚡ 期貨交易設定")
        # 台灣個股期貨1口合約等於2張現貨 (2000股)
        default_fut_lots = int(spot_lots / 2) if spot_lots >= 2 else 1
        future_lots = st.number_input("期貨口數 (1口=2000股):", min_value=1, value=max(1, default_fut_lots), step=1)
        future_fee = st.number_input("期貨單口手續費 (元):", min_value=0, value=30, step=5) * future_lots
        
        # 期貨交易稅 (口數*價格*2000股*0.0002%)
        future_tax = future_lots * row['收盤價_期貨'] * 2000 * 0.000002
        
        # 模擬保證金 (通常個股期貨為現貨價值的 13.5% ~ 20.25%，這邊提供欄位自填)
        margin_req_rate = st.number_input("期貨原始保證金率 (%):", min_value=0.0, value=13.5) / 100
        future_margin = row['收盤價_期貨'] * future_lots * 2000 * margin_req_rate
        
        st.caption(f"期貨名目總價值: ${row['收盤價_期貨'] * future_lots * 2000:,.0f}")
        st.caption(f"↳ 🔒 需押期貨保證金: ${future_margin:,.0f}")
        st.caption(f"↳ 估計手續費: ${future_fee:,.0f} | 交易稅: ${future_tax:,.0f}")

    # --- 計算損益結果 ---
    st.markdown("---")
    st.subheader("🏁 套利利潤分析結果")
    
    total_transaction_cost = spot_fee + spot_tax + spot_interest + future_fee + future_tax
    
    # 理論總價差空間 (換算成股數對齊，1張現貨=1000股，1口期貨=2000股)
    # 我們以期貨口數交易的總股數為主體來計算套利利潤
    total_traded_shares = future_lots * 2000
    
    if is_positive_basis:
        # 正價差套利：賺取 (期貨賣出價 - 現貨買進價)
        gross_profit = (row['收盤價_期貨'] - row['收盤價_現貨']) * total_traded_shares
        strategy_desc = "執行【正價差套利】: 買現貨股票 + 賣出個股期貨，鎖定價差"
    else:
        # 逆價差套利：賺取 (現貨賣出價 - 期貨買進價)
        gross_profit = (row['收盤價_現貨'] - row['收盤價_期貨']) * total_traded_shares
        strategy_desc = "執行【逆價差套利】: 融券放空現貨 + 買進個股期貨，鎖定價差"
        
    net_profit = gross_profit - total_transaction_cost
    
    # 輸出大看板
    res_col1, res_col2 = st.columns(2)
    with res_col1:
        st.info(f"💡 **建議策略**: {strategy_desc}")
        st.metric(label="總交易交易成本 (現貨+期貨)", value=f"${total_transaction_cost:,.0f}")
        
    with res_col2:
        if net_profit > 0:
            st.success(f"💰 **有利可圖！** 預估淨利潤： ${net_profit:,.0f}")
        else:
            st.error(f"❌ **無利可圖 / 成本過高！** 預估淨損益： ${net_profit:,.0f}")
            
    # 回首頁按鈕
    if st.button("⬅️ 返回首頁總覽"):
        st.experimental_rerun()