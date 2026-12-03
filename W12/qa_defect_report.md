## QA 檢驗結果 － 對應評分：qa_response
（繳交後，QA 工程師在戰情室回覆的驗收結果就是這裡要回應的內容，可以把那段文字複製貼上。
第一次繳交還沒有被退件過時，這一段先留著，被退件後再填。）

- 被退件的原因（貼上 QA 驗收結果）：`signup_at` 有 140 列不符合欄位規格（時間格式未統一為標準 ISO-8601 UTC）
- 問題出在我流程的哪一步（為什麼當初會漏掉）：在 `etl_script.py` 處理 `signup_at` 時，只做了時區轉換／字串輸出，沒有將有效時間統一格式化為標準 ISO-8601 UTC（如 `YYYY-MM-DDTHH:MM:SSZ`），導致部分列與欄位規格不符
- 我做了什麼修正：更新 `etl_script.py` 中的 `clean_signup_at`，將無效值／`not-a-date` 轉為空值，其餘有效時間統一轉為 UTC 後輸出標準 ISO-8601 格式，重新執行產生新的 `credit-clean.csv` 並更新至 GitHub。

## 殘餘風險 － 對應評分：residual_risk
（不是要你猜自己不知道的問題。依據只有兩個：你在 decision_log.md 做的決定，
以及繳交結果裡「系統量到的清洗結果」那幾個數字。）

- 被排除或隔離的列：幾筆？為什麼？共排除 29 筆（17 筆完全相同的整列重複、12 筆 ID 缺值），原因為避免同一批資料重複匯出造成重複計算，以及 ID 缺值無法與還款紀錄對帳且不得自行編號；另外 `LEAK_FUTURE_DEFAULT` 屬催收部門結果期後回填的未來資訊，需在建模與決策階段隔離不可使用。
- 清洗後仍是空值的欄位與比例（照抄系統量到的數字）：`AGE`、`MARITAL_STATUS`、`PAY_0`、`BILL_AMT1`、`signup_at` 皆有部分空值（以最新產出的 `credit-clean.csv` 與系統量測數字為準；`ID`、`default`、`LEAK_FUTURE_DEFAULT` 為 0.0）。
- 這些限制對這份資料之後的用途會造成什麼影響：`AGE` 與 `BILL_AMT1` 缺漏比例仍偏高，直接建模或做平均／總和統計可能產生偏差或樣本縮減；`MARITAL_STATUS` 除有拒答空值外，依法遵規定不得用於授信決策模型；`signup_at` 已轉為 ISO-8601 UTC，但 `not-a-date` 轉空值部分仍會影響時間序列或開戶年資分析；`LEAK_FUTURE_DEFAULT` 若誤用會造成資料洩漏。
