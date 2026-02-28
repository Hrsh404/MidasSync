import os
import time
import urllib.parse
from datetime import datetime
import json
import pandas as pd
from nsepython import nsefetch

INDEX_NAME = "NIFTY MIDCAP 150"

MASTER_FILE = "midcap150_master.csv"
HISTORY_FILE = "midcap150_prices_history.csv"


def fetch_index_df():
    index_url = "https://www.nseindia.com/api/equity-stockIndices?index=" + urllib.parse.quote(INDEX_NAME)
    index_data = nsefetch(index_url)

    df = pd.DataFrame(index_data["data"])
    df = df[df["symbol"] != INDEX_NAME]

    return df


def update_master(symbols, batch_size=10):
    """
    Master contains: symbol, companyName, industry
    We only fetch missing symbols in small batches per run.
    """

    if os.path.exists(MASTER_FILE):
        df_master = pd.read_csv(MASTER_FILE)
    else:
        df_master = pd.DataFrame(columns=["symbol", "companyName", "industry"])

    existing = set(df_master["symbol"].astype(str).tolist())
    missing = [s for s in symbols if s not in existing]

    if not missing:
        print("Master already up to date.")
        return df_master

    # take only a small batch per run
    batch = missing[:batch_size]

    print(f"Updating master for missing symbols: {len(missing)} (fetching now: {len(batch)})")

    new_rows = []

    for sym in batch:
        try:
            quote_url = "https://www.nseindia.com/api/quote-equity?symbol=" + urllib.parse.quote(sym)
            q = nsefetch(quote_url)

            info = q.get("info", {})

            new_rows.append({
                "symbol": sym,
                "companyName": info.get("companyName"),
                "industry": info.get("industry"),
            })

            time.sleep(0.7)  # safe delay

        except Exception as e:
            print("Master fetch failed:", sym, e)

    if new_rows:
        df_new = pd.DataFrame(new_rows)
        # print("\nJSON data being written to MASTER:")
        # print(json.dumps(new_rows, indent=4))
        df_master = pd.concat([df_master, df_new], ignore_index=True)
        df_master.to_csv(MASTER_FILE, index=False)

    return df_master



def append_history(df_index):
    fetched_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    df_prices = df_index.copy()
    df_prices.insert(0, "fetchedAt", fetched_at)

    # Keep only useful columns (you can add more)
    keep_cols = [
        "fetchedAt",
        "symbol",
        "lastPrice",
        "change",
        "pChange",
        "previousClose",
        "open",
        "dayHigh",
        "dayLow",
        "yearHigh",
        "yearLow",
        "totalTradedVolume",
        "totalTradedValue",
    ]

    keep_cols = [c for c in keep_cols if c in df_prices.columns]
    df_prices = df_prices[keep_cols]

    if os.path.exists(HISTORY_FILE):
        df_old = pd.read_csv(HISTORY_FILE)
        df_final = pd.concat([df_old, df_prices], ignore_index=True)
    else:
        df_final = df_prices

    print("\nJSON data being appended to HISTORY:")
    print(df_prices.to_json(orient="records", indent=4))
    df_final.to_csv(HISTORY_FILE, index=False)

    print("Saved history:", os.path.abspath(HISTORY_FILE))
    print("Rows added:", len(df_prices))
    print("Total rows:", len(df_final))


# ---------------- MAIN ---------------- #

df_index = fetch_index_df()
symbols = df_index["symbol"].tolist()

print("Total stocks:", len(symbols))
print(df_index[["symbol", "lastPrice", "pChange"]].head())

# Update master ONLY for missing symbols
df_master = update_master(symbols)

# Append prices every run (FAST)
append_history(df_index)

print("Master saved at:", os.path.abspath(MASTER_FILE))
