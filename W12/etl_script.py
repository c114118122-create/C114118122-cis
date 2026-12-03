from pathlib import Path
import numpy as np
import pandas as pd

RANDOM_SEED = 42  # 固定 seed，任何隨機步驟都要用它，確保可重現
np.random.seed(RANDOM_SEED)

TARGET_TZ = "Asia/Taipei"


def resolve_input_path(filename: str = "credit-dirty.csv") -> Path:
    cwd_path = Path.cwd() / filename
    if cwd_path.exists():
        return cwd_path
    downloads_path = Path.home() / "Downloads" / filename
    if downloads_path.exists():
        return downloads_path
    raise FileNotFoundError(
        f"找不到 {filename}。請確認檔案在目前資料夾（{Path.cwd()}）或下載資料夾（{Path.home() / 'Downloads'}）。"
    )


def calc_missing_rate(df: pd.DataFrame, col: str) -> float:
    if col not in df.columns or len(df) == 0:
        return 0.0
    return float(df[col].isna().mean())


def clean_id_and_duplicates(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    stats = {}
    before_rows = len(df)

    # 1. 移除完全相同的整列重複（保留第一筆，避免同一批匯出重複計算）
    exact_dup_mask = df.duplicated(keep="first")
    stats["exact_duplicate_rows_removed"] = int(exact_dup_mask.sum())
    df = df.loc[~exact_dup_mask].copy()

    # 2. 排除 ID 為空白／空字串／無效值者（核心授信申請案編號，無法對帳且不自行補號）
    if "ID" in df.columns:
        id_str = df["ID"].astype(str).str.strip()
        missing_id_mask = (
            df["ID"].isna()
            | (id_str == "")
            | (id_str.str.lower().isin(["nan", "none", "null", "na", "n/a"]))
        )
        stats["missing_id_rows_removed"] = int(missing_id_mask.sum())
        df = df.loc[~missing_id_mask].copy()
    else:
        stats["missing_id_rows_removed"] = 0

    stats["rows_before"] = before_rows
    stats["rows_after"] = len(df)
    return df, stats


def clean_age(df: pd.DataFrame) -> pd.DataFrame:
    # -1（舊系統預設值）、空白、unknown（字跡無法辨識）皆轉為空值，避免假年齡干擾分析與建模
    if "AGE" not in df.columns:
        return df

    def parse_age(val):
        if pd.isna(val):
            return np.nan
        s = str(val).strip()
        if s == "" or s.lower() in ["unknown", "null", "na", "n/a", "none"]:
            return np.nan
        try:
            num = float(s)
            if num.is_integer() and 18 <= int(num) <= 100:
                return int(num)
            return np.nan
        except ValueError:
            return np.nan

    df["AGE"] = df["AGE"].apply(parse_age).astype("Int64")
    return df


def clean_marital_status(df: pd.DataFrame) -> pd.DataFrame:
    # 保留欄位；?? 與空值／NULL 轉為空值（依客戶說明與法遵規定，不得用於授信決策模型）
    if "MARITAL_STATUS" not in df.columns:
        return df

    s = df["MARITAL_STATUS"].astype(str).str.strip()
    invalid_mask = (
        df["MARITAL_STATUS"].isna()
        | (s == "")
        | (s == "??")
        | (s.str.lower().isin(["null", "na", "n/a", "none"]))
    )
    df.loc[invalid_mask, "MARITAL_STATUS"] = np.nan
    return df


def clean_pay_0(df: pd.DataFrame) -> pd.DataFrame:
    # -2、-1、0 與合法整數代碼保留；late 缺乏具體逾期月數，轉為空值避免臆測
    if "PAY_0" not in df.columns:
        return df

    def parse_pay0(val):
        if pd.isna(val):
            return np.nan
        s = str(val).strip()
        if s == "" or s.lower() in ["late", "null", "na", "n/a", "none"]:
            return np.nan
        try:
            num = float(s)
            if num.is_integer():
                return int(num)
            return np.nan
        except ValueError:
            return np.nan

    df["PAY_0"] = df["PAY_0"].apply(parse_pay0).astype("Int64")
    return df


def clean_bill_amt1(df: pd.DataFrame) -> pd.DataFrame:
    # 空白（新戶尚未出帳）與 n/a（帳務系統同步失敗）皆轉為空值以保持數值型別乾淨
    if "BILL_AMT1" not in df.columns:
        return df

    def parse_bill(val):
        if pd.isna(val):
            return np.nan
        s = str(val).strip()
        if s == "" or s.lower() in ["n/a", "na", "null", "none"]:
            return np.nan
        try:
            return float(s)
        except ValueError:
            return np.nan

    df["BILL_AMT1"] = df["BILL_AMT1"].apply(parse_bill)
    return df


def clean_signup_at(df: pd.DataFrame) -> pd.DataFrame:
    # not-a-date（舊系統欄位損毀）轉為空值；其餘來源統一轉為同一時區（Asia/Taipei）
    if "signup_at" not in df.columns:
        return df

    def parse_timestamp(val):
        if pd.isna(val):
            return pd.NaT
        s = str(val).strip()
        if s == "" or s.lower() in ["not-a-date", "nat", "null", "na", "n/a", "none"]:
            return pd.NaT

        ts = pd.to_datetime(s, errors="coerce", utc=False)
        if pd.isna(ts):
            return pd.NaT
        if ts.tzinfo is None:
            return ts.tz_localize(TARGET_TZ)
        return ts.tz_convert(TARGET_TZ)

    df["signup_at"] = df["signup_at"].apply(parse_timestamp)
    return df


def main():
    input_path = resolve_input_path("credit-dirty.csv")
    output_path = input_path.parent / "credit-clean.csv"

    raw_df = pd.read_csv(input_path, dtype=str)
    before_missing = {col: round(calc_missing_rate(raw_df, col), 4) for col in raw_df.columns}

    df, row_stats = clean_id_and_duplicates(raw_df.copy())
    df = clean_age(df)
    df = clean_marital_status(df)
    df = clean_pay_0(df)
    df = clean_bill_amt1(df)
    df = clean_signup_at(df)

    # default 為預測目標（0/1），不更動；LEAK_FUTURE_DEFAULT 為未來資訊，保留於表內但建模／決策時隔離不使用
    after_missing = {col: round(calc_missing_rate(df, col), 4) for col in df.columns}

    # 輸出包含 ID, PAY_0, default，並保留所有其他欄位
    df.to_csv(output_path, index=False)

    print("=== 清洗執行摘要 ===")
    print(f"來源檔案：{input_path}")
    print(f"輸出檔案：{output_path}")
    print(f"處理前總列數：{row_stats['rows_before']}，處理後總列數：{row_stats['rows_after']}")
    print(
        f"排除／移除列數：完全重複列 {row_stats['exact_duplicate_rows_removed']} 筆、"
        f"ID 缺值列 {row_stats['missing_id_rows_removed']} 筆"
    )
    print("清洗前後缺漏率（missing_rate）：")
    for col in df.columns:
        print(f"  - {col}: {before_missing.get(col, 0)} -> {after_missing.get(col, 0)}")


if __name__ == "__main__":
    main()
