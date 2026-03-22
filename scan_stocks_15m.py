import yfinance as yf
import pandas as pd
import numpy as np
from pykrx import stock as pykrx_stock
from datetime import datetime, timedelta
import time
import os

# Configuration
TIMEFRAME = "15m"
SHORT_MA = 75
LONG_MA = 120
PROXIMITY_PCT = 0.005  # 0.5%
CONVERGENCE_PCT = 0.01  # 1.0%
LOOKBACK_DAYS = 15  # Sufficient days for 120 15m intervals (~5 days needed)
MAX_STOCKS = 100  # Limit per market to avoid heavy rate limiting
REPORT_FILE = "scan_report.md"

def get_tickers():
    ticker_file = "tickers.txt"
    if os.path.exists(ticker_file):
        with open(ticker_file, 'r', encoding='utf-8') as f:
            tickers = [line.strip() for line in f if line.strip()]
        print(f"Loaded {len(tickers)} tickers from {ticker_file}")
        return tickers[:MAX_STOCKS]
    else:
        print(f"{ticker_file} not found. Using default small set for demo.")
        # Fallback demos
        return ["^KS11", "005930.KS", "000660.KS", "035420.KS"]

def analyze_ticker(ticker, start_date, end_date):
    try:
        raw = yf.download(ticker, start=start_date, end=end_date, interval=TIMEFRAME, progress=False)
        if raw.empty or len(raw) < LONG_MA:
            return None
        
        # Handle MultiIndex or Flat columns
        data = raw.copy()
        if isinstance(data.columns, pd.MultiIndex):
            data.columns = ['_'.join(col).strip() for col in data.columns.values]
            close_col = [c for c in data.columns if c.startswith('Close')][0]
            data['Price'] = data[close_col]
        else:
            data['Price'] = data['Close']
            
        data['MA75'] = data['Price'].rolling(SHORT_MA).mean()
        data['MA120'] = data['Price'].rolling(LONG_MA).mean()
        
        latest = data.iloc[-1]
        price = latest['Price']
        ma75 = latest['MA75']
        ma120 = latest['MA120']
        
        if pd.isna(price) or price == 0 or pd.isna(ma75) or pd.isna(ma120):
            return None
            
        ma_diff_pct = abs(ma75 - ma120) / price
        price_vs_ma75 = abs(price - ma75) / price
        price_vs_ma120 = abs(price - ma120) / price
        
        is_converged = ma_diff_pct <= CONVERGENCE_PCT
        is_near_ma75 = price_vs_ma75 <= PROXIMITY_PCT
        is_near_ma120 = price_vs_ma120 <= PROXIMITY_PCT
        
        if is_converged and is_near_ma75 and is_near_ma120:
            return {
                "ticker": ticker,
                "price": price,
                "ma75": ma75,
                "ma120": ma120,
                "ma_diff_pct": ma_diff_pct * 100,
                "price_vs_ma75": price_vs_ma75 * 100,
                "price_vs_ma120": price_vs_ma120 * 100
            }
    except Exception as e:
        # print(f"Error analyzing {ticker}: {e}")
        pass
    return None

def main():
    tickers = get_tickers()
    if not tickers:
        print("No tickers found.")
        return

    end_date = datetime.now()
    start_date = end_date - timedelta(days=LOOKBACK_DAYS)
    
    matches = []
    print(f"Scanning {len(tickers)} tickers for patterns...")
    
    for i, ticker in enumerate(tickers):
        if i % 10 == 0:
            print(f"Progress: {i}/{len(tickers)}...")
        
        result = analyze_ticker(ticker, start_date, end_date)
        if result:
            matches.append(result)
        
        # Small delay to reduce rate limiting risk
        time.sleep(0.5)

    # Write Report
    with open(REPORT_FILE, "w", encoding="utf-8") as f:
        f.write(f"# Stock Scan Report ({datetime.now().strftime('%Y-%m-%d %H:%M')})\n\n")
        f.write(f"**Condition:** 15m timeframe, 75/120 MA convergence (<1%), Price proximity (<0.5%)\n\n")
        
        if not matches:
            f.write("No matching stocks found in the scanned subset.\n")
        else:
            f.write(f"Found {len(matches)} stocks matching the criteria:\n\n")
            f.write("| Ticker | Price | MA75 | MA120 | MA Diff % | Price vs MA75 % | Price vs MA120 % |\n")
            f.write("| --- | --- | --- | --- | --- | --- | --- |\n")
            for m in matches:
                f.write(f"| {m['ticker']} | {m['price']:.2f} | {m['ma75']:.2f} | {m['ma120']:.2f} | {m['ma_diff_pct']:.2f}% | {m['price_vs_ma75']:.2f}% | {m['price_vs_ma120']:.2f}% |\n")
    
    print(f"Scan complete. Found {len(matches)} matches. Report saved to {REPORT_FILE}")

if __name__ == "__main__":
    main()
