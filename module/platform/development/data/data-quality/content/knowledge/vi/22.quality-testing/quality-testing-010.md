# Kiểm thử báo sai, bỏ sót và tính ổn định của ngưỡng

## Mục tiêu bài học

Trong hệ thống **DATA_QUALITY**, một quy tắc gắn nhãn bất thường hoặc yêu cầu cách ly dữ liệu thường sử dụng một **điểm rủi ro (risk score)** và một **ngưỡng ra quyết định**. Ví dụ, khi điểm rủi ro từ 75/100 trở lên, hệ thống gắn cờ để điều tra. Nhưng câu hỏi “ngưỡng 75 có tốt không?” **không** được trả lời chỉ bằng số record bị gắn cờ, tỷ lệ PASS hay việc code chạy thành công.

Cần phân biệt ít nhất ba vấn đề:

1. **Báo sai (false positive, FP):** dữ liệu thực sự **đạt yêu cầu**, nhưng hệ thống gắn cờ **cần xử lý lỗi**.
2. **Bỏ sót (false negative, FN):** dữ liệu thực sự **có vấn đề**, nhưng hệ thống **không gắn cờ**.
3. **Tính ổn định của ngưỡng:** khi thay ngưỡng một chút, đổi kỳ quan sát, đổi tenant hoặc phân bố dữ liệu thay đổi, quyết định và các tỷ lệ sai sót có biến động quá mạnh không?

Bài thuộc chương **Kiểm thử chất lượng**, chủ đề **“Kiểm thử báo sai, bỏ sót và tính ổn định của ngưỡng”**. Nội dung gắn trực tiếp với mục đích của module **DATA_QUALITY**: đánh giá **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**; thực hành profiling, rule, metric, phát hiện bất thường, cách ly bản ghi lỗi và quality gate bằng **SQL/Java**.

Sau bài học, người học có thể:

- Xác định **ground truth/adjudication** độc lập, lớp positive, phạm vi áp dụng, grain và snapshot trước khi tính FP/FN.
- Tính **TP, FP, FN, TN**, precision, recall, FPR, FNR, specificity, accuracy và **balanced accuracy** với mẫu số đúng.
- Không nhầm **record thiếu nhãn kiểm chứng** với TN, cũng không nhầm record **ngoài phạm vi** với PASS.
- Kiểm thử **ngưỡng bao gồm điểm biên**, các trường hợp thiếu điểm và không có phạm vi, và đảm bảo rule implementation đúng đặc tả.
- So sánh các ngưỡng **70, 75, 80** theo quality metrics, chi phí sai sót và độ nhạy, không tối ưu một con số tùy tiện.
- Phân biệt **ổn định quyết định theo thay đổi ngưỡng** và **ổn định chất lượng theo thời gian/nhóm**.
- Tái lập PostgreSQL với **30 case nguồn**: **24 có nhãn kiểm toán**, **4 đang chờ kết luận**, **2 ngoài phạm vi**, phân bổ ở hai kỳ W1/W2.
- Thực hành **Java 17** áp đúng một ngưỡng và phân tích confusion matrix độc lập; thiết kế CI tests, shadow evaluation, monitoring, incident và 40+ bài tập.

**Lưu ý:** Toàn bộ điểm, nhãn, khoản chi phí và ngày trong bài là **fixture giả định phục vụ giáo dục**. Điểm rủi ro không tự chứng minh dữ liệu sai; nhãn kiểm toán được giả định lấy từ **nguồn xác minh độc lập**. Production phải có nguồn/bằng chứng thực sự, quyền review, độ tin cậy của nhãn và audit version.

---

## 1. “Báo sai” và “bỏ sót” chỉ có nghĩa khi có sự thật đối chứng

Một pipeline phát hiện bất thường có thể gắn cờ sự kiện vì:

- Một trường bắt buộc thiếu giá trị.
- Giá tiền chênh đáng kể với bản ghi tham chiếu.
- Giá trị vượt khoảng phân bố lịch sử.
- Tần suất nhận tăng đột biến.
- Một bản ghi có khả năng bị trùng.
- Điểm do các tín hiệu chất lượng kết hợp vượt ngưỡng.

**Gắn cờ không đồng nghĩa chắc chắn dữ liệu sai.** Có những ngoại lệ nghiệp vụ hợp lệ: đợt khuyến mại, giá bằng 0 có phê duyệt, tenant mới, hoạt động theo mùa, hoặc đột biến volume do nguồn được mở rộng.

Tương tự, **không bị gắn cờ không bảo đảm dữ liệu đúng**. Một sự kiện sai có thể có rủi ro thấp vì dữ liệu đầu vào thiếu tín hiệu, rule thiếu use case, nguồn tham chiếu sai hoặc threshold quá cao.

### 1.1. Hai loại nhãn phải tách biệt

| Nhãn | Ai/cái gì quyết định? | Dùng làm gì? |
| --- | --- | --- |
| **Prediction**: `FLAG` / `NO_FLAG` | Rule engine dựa trên score, threshold, version và scope. | Quyết định vận hành: triage, quarantine, cảnh báo. |
| **Ground truth**: `BAD` / `GOOD` | Reviewer/nguồn có thẩm quyền, evidence theo snapshot. | Chứng minh quyết định báo sai hay bỏ sót. |
| **PENDING_TRUTH** | Chưa có kết luận đủ tin cậy. | Theo dõi vùng chưa thể tính FP/FN. |
| **NOT_APPLICABLE** | Chính sách xác định không thuộc population của rule. | Không tính vào confusion matrix của rule. |
| **UNKNOWN_SCORE** | Thiếu tín hiệu để tính dự đoán. | HOLD/điều tra dữ liệu đầu vào, không tự coi NO_FLAG. |

Một sample được tạo bằng cách dùng **chính score >= threshold** để gán truth là BAD sẽ tạo đánh giá tự xác nhận. Khi đó hệ thống trông như không có FP/FN dù rule có thể sai với nghiệp vụ. **Truth phải độc lập** với prediction.

### 1.2. Quy định lớp positive

Trong toàn bộ bài:

- **Positive truth** = `BAD`: bản ghi thực sự vi phạm yêu cầu chất lượng theo nguồn kiểm chứng.
- **Positive prediction** = `FLAG`: hệ thống yêu cầu điều tra/xử lý.
- **Negative truth** = `GOOD`: bản ghi được xác nhận hợp lệ.
- **Negative prediction** = `NO_FLAG`.

Nếu đổi positive class thành “record hợp lệ”, toàn bộ tên TP/FP/FN đảo nghĩa. Hãy ghi rõ positive class trong mọi dashboard, query và hồ sơ thử nghiệm.

### 1.3. Ma trận nhầm lẫn

| | Truth = BAD | Truth = GOOD |
| --- | ---: | ---: |
| Prediction = **FLAG** | **TP**: phát hiện đúng lỗi | **FP**: báo sai |
| Prediction = **NO_FLAG** | **FN**: bỏ sót lỗi | **TN**: bỏ qua đúng |

Với một tập audit có nhãn hoàn chỉnh:

\[
N_{\mathrm{audited}}=TP+FP+FN+TN.
\]

Bốn ô này **chỉ** tính trên các bản ghi **thuộc phạm vi, có nhãn BAD/GOOD có bằng chứng và có dự đoán hợp lệ**. Các record đang chờ audit, thiếu score hoặc ngoài rule scope được theo dõi **riêng**.

### 1.4. Ví dụ về một false positive và false negative

Giả định rule `R-RISK-001:v1` có ngưỡng 75:

- **W105** có score **85**, prediction **FLAG**, nhưng kiểm toán xác nhận `GOOD` ⇒ **FP**.
- **W104** có score **73**, prediction **NO_FLAG**, nhưng kiểm toán xác nhận `BAD` ⇒ **FN**.
- **W101** có score **92**, truth `BAD` ⇒ **TP**.
- **W111** có score **55**, truth `GOOD` ⇒ **TN**.

**Phân biệt với kỹ thuật:** Các quyết định này có thể **đúng hoàn toàn theo công thức threshold** nhưng vẫn là FP/FN **so với business truth**. Đây không nhất thiết là bug so sánh `>=`; có thể là tín hiệu yếu, ngưỡng không phù hợp hoặc policy chưa mô hình hóa ngoại lệ.

## 2. Các chỉ số và mẫu số: không đổi một mẫu số để có tỷ lệ đẹp

### 2.1. Precision, recall và lỗi bỏ sót

\[
\mathrm{Precision}=\frac{TP}{TP+FP}.
\]

Trong các cảnh báo có nhãn, bao nhiêu cảnh báo là BAD thật?

\[
\mathrm{Recall}\ (\mathrm{TPR})=\frac{TP}{TP+FN}.
\]

Trong các BAD đã được kiểm chứng, hệ thống phát hiện được bao nhiêu?

\[
\mathrm{FNR}=\frac{FN}{TP+FN}=1-\mathrm{Recall}.
\]

**FNR** phản ánh tỷ lệ **bỏ sót** trong tập BAD đã audit. Nếu BAD rất hiếm, số FN có thể nhỏ về số tuyệt đối nhưng chi phí nghiệp vụ lớn. Tránh báo chỉ `FN=1` mà không có `TP+FN`.

### 2.2. False-positive rate và specificity

\[
\mathrm{FPR}=\frac{FP}{FP+TN},\qquad
\mathrm{Specificity}=\frac{TN}{FP+TN}.
\]

**FPR** là tỷ lệ người/bản ghi **GOOD bị gắn cờ sai**, không phải `FP / total alerts`. Phần `FP/(TP+FP)` gọi là **false discovery proportion** (bằng `1-precision`) trên các cảnh báo có nhãn.

Ví dụ cùng có FP=5 nhưng:

- Có 10 GOOD ⇒ FPR=50%.
- Có 1.000 GOOD ⇒ FPR=0,5%.

Vì vậy không so số FP độc lập khỏi số GOOD.

### 2.3. Accuracy và balanced accuracy

\[
\mathrm{Accuracy}=\frac{TP+TN}{TP+FP+FN+TN}.
\]

\[
\mathrm{BalancedAccuracy}
=\frac{\mathrm{Recall}+\mathrm{Specificity}}{2}.
\]

Nếu 99,9% nguồn là GOOD, hệ thống luôn `NO_FLAG` có accuracy gần 99,9% nhưng **recall với BAD bằng 0%**. Không chọn ngưỡng chỉ bằng accuracy, nhất là khi tỷ lệ lỗi thật thay đổi theo source/tenant.

### 2.4. Khi mẫu số bằng 0

- Không có cảnh báo có nhãn (`TP+FP=0`) ⇒ **precision không xác định**, không phải 100%.
- Không có BAD đã kiểm chứng (`TP+FN=0`) ⇒ **recall/FNR không xác định**.
- Không có GOOD đã kiểm chứng (`FP+TN=0`) ⇒ **FPR/specificity không xác định**.
- Không có nhãn ⇒ **không thể kết luận FP/FN**.
- Rule không chạy do timeout ⇒ **RULE_NOT_EXECUTED**, không tự mặc định NO_FLAG.

Dùng `NULLIF(denominator,0)` trong SQL; API/dashboard nên hiển thị **N/A / INSUFFICIENT_EVIDENCE**, đồng thời ghi numerator và denominator.

### 2.5. Audit coverage và applicability coverage

Giả sử có:

- 30 records nguồn.
- 2 records ngoài phạm vi của rule.
- 28 records thuộc phạm vi.
- 24 records có truth BAD/GOOD.
- 4 records đang chờ kiểm chứng.

Khi ấy:

\[
\mathrm{AuditCoverage}
=\frac{24}{28}\approx85,71\%.
\]

Còn:

\[
\mathrm{ApplicabilityCoverage}
=\frac{28}{30}\approx93,33\%.
\]

**Audit coverage 85,71% không bảo đảm nhãn ngẫu nhiên hoặc đại diện.** Nếu chỉ audit các records đã bị FLAG, precision có thể tính trên cảnh báo đã review, nhưng **recall không thể suy ra** vì thiếu xác minh nhóm NO_FLAG.

### 2.6. Tỷ lệ gắn cờ khác tỷ lệ phát hiện đúng

\[
\mathrm{FlagRate}=\frac{N_{\mathrm{FLAG\ on\ in\_scope}}}
{N_{\mathrm{in\_scope\ with\ valid\ score}}}.
\]

Flag rate có thể tính **không cần ground truth**. Nó đo **tải vận hành** cần review/quarantine, không đo độ chính xác cảnh báo. Khi có dữ liệu chưa kiểm chứng, FlagRate bao gồm cả alerts chưa xác minh, còn precision chỉ nên dùng **tập đã audit**.

## 3. Hợp đồng ngưỡng cho DATA_QUALITY

### 3.1. Quy tắc ví dụ

Tên rule: `R-RISK-001:v1`.

- Grain: một `case_id` nguồn tại `source_snapshot_id`; không cộng các technical retries.
- Phạm vi: `applicable=true` theo data contract của luồng.
- Score: số nguyên **0–100**, **điểm cao nghĩa là rủi ro dữ liệu cao**.
- Ngưỡng vận hành ban đầu: **75**.
- Phép so sánh: **`risk_score >= threshold`** thì `FLAG`.
- Nếu `risk_score < threshold` thì `NO_FLAG`.
- Nếu `applicable=false` ⇒ `NOT_APPLICABLE` bất kể score.
- Nếu thiếu thông tin phạm vi ⇒ `UNKNOWN_SCOPE`.
- Nếu score thiếu hoặc không hợp miền ⇒ `UNKNOWN_SCORE/INVALID_SCORE`.
- Nếu threshold thiếu/ngoài miền ⇒ `INVALID_POLICY`, không phát hành.
- Ground truth được **adjudication độc lập** xác định với `BAD/GOOD`.
- Threshold candidates để đánh giá: **70, 75 và 80**.
- Version threshold/scoring/labels/snapshot phải được lưu và kiểm toán.

### 3.2. Hai hợp đồng riêng

**Contract của rule implementation:** với score=75, threshold=75, applicable=true, phải trả `FLAG`. Khi score=74 thì `NO_FLAG`. Khi applicable=false, score dù 96 cũng phải `NOT_APPLICABLE`. Đây là điều có thể **kiểm thử bằng golden cases không cần ground truth**.

**Contract đánh giá business quality:** so dự đoán của engine với nhãn BAD/GOOD độc lập trong một tập representative; tính FP/FN, precision, recall, FPR và drift. Đây là điều **không thể chứng minh chỉ từ các golden tests về cú pháp so sánh**.

### 3.3. Không dùng một ngưỡng chung không có bằng chứng

Một điểm 75 của tenant A có thể không tương đương 75 của tenant B khi:

- Nguồn dữ liệu, schema, scoring version khác nhau.
- BASE rate của BAD khác nhau.
- Quality rule có mức độ quan trọng khác nhau.
- Một tenant có thêm feature hoặc nhiều trường UNKNOWN.
- Giá trị tài chính, dữ liệu nhạy cảm hoặc hậu quả sai sót khác.
- Score chưa được calibrated theo từng cohort.

Tùy contract, có thể cần threshold theo **rule/source/tenant/risk tier**, nhưng phải tránh “tối ưu riêng theo vài trường hợp đã biết” gây overfit hoặc bỏ sót nhóm nhỏ. Việc phân tách phải có **lý do, cỡ mẫu, chủ sở hữu và kiểm thử ổn định**.

## 4. Trước khi xem metric: cách thu thập nhãn thật

### 4.1. Adjudication phải độc lập

Một quy trình reviewer đáng tin có:

1. Xác định **population, snapshot/as-of, tenant và grain** trước khi lấy mẫu.
2. Lấy mẫu có kế hoạch từ cả **FLAG và NO_FLAG**; có thể oversample cases gần ngưỡng.
3. Cho reviewer xem **bằng chứng nghiệp vụ độc lập**: nguồn thẩm quyền, chứng từ, reference, mapping và thời gian hiệu lực.
4. Giữ score/prediction **ẩn khỏi reviewer khi khả thi** để giảm confirmation bias.
5. Có nhãn **BAD/GOOD/UNRESOLVED**, không buộc phỏng đoán khi thiếu evidence.
6. Có second reviewer hoặc escalation cho bất đồng/critical records.
7. Lưu `review_version`, `evidence_ref`, thời điểm và quy tắc gán nhãn.
8. Lưu xác suất được chọn mẫu/stratum nếu muốn ước lượng tỷ lệ cho population lớn.
9. Tách test fixture, tuning sample, holdout và production shadow sample.
10. Có khả năng sửa nhãn khi phát hiện reviewer error, nhưng **giữ lịch sử**.

**Không** lấy `truth_label = (risk_score>=75)` làm ground truth; cũng không coi các record chưa ai kiểm chứng là `GOOD` chỉ vì hệ thống không gắn cờ.

### 4.2. Selection bias và verification bias

Nếu team chỉ review alerts, bộ dữ liệu labeled sẽ chứa chủ yếu `FLAG`. Khi ấy:

- Có thể ước lượng precision **trong các cảnh báo được review** nếu cách chọn đủ đại diện.
- Không tính được recall/FNR chính xác nếu chưa review các records `NO_FLAG`.
- Không so FPR đúng nếu chưa biết số GOOD trong tập NO_FLAG.
- Ngưỡng có vẻ tốt giả nếu chỉ tính các cases đã được gắn nhãn trước bởi model.

Để đánh giá toàn luồng, cần **kiểm toán cả non-alerts**, có thể lấy mẫu phân tầng và áp trọng số phù hợp với probability sampling. Nếu oversample vùng gần threshold hoặc BAD hiếm, metric mẫu không tự đại diện tỷ lệ thật.

### 4.3. Không tự đánh đồng anomaly với lỗi nghiệp vụ

Một giao dịch bất thường về giá nhưng được finance duyệt có thể là `GOOD` theo business truth. Một giao dịch có score thấp nhưng ID trùng và thiếu bản ghi nguồn có thể là `BAD`. Rule “anomaly risk” là một bộ **tín hiệu**, không phải thẩm quyền cuối cùng.

Ví dụ cho sáu chiều chất lượng:

| Chiều chất lượng | Ground truth có thể cần |
| --- | --- |
| **Completeness** | Manifest, source IDs, required fields và eligibility. |
| **Validity** | Domain, schema, hợp đồng giá trị và policy version. |
| **Accuracy** | Chứng từ, master data, dữ liệu nguồn có thẩm quyền. |
| **Consistency** | Quan hệ giữa fields, hệ thống, thời điểm/currency. |
| **Uniqueness** | Business key, event ID, source version và canonical state. |
| **Timeliness** | Event/ingestion/publish time, deadline, watermark và SLA. |

**Một ngưỡng risk score không thể thay hard validation rules** ở các trường hợp bất hợp lệ đã biết chắc, như thiếu khóa chính critical hoặc cross-tenant reference không được phép.

## 5. Bộ dữ liệu minh họa: hai kỳ, hai tenant, ba ngưỡng

Fixture dùng hai **kỳ quan sát độc lập**:

- **W1:** ngày 01/12/2026.
- **W2:** ngày 08/12/2026.

Mỗi kỳ có **15 case**, gồm 12 case đã kiểm chứng BAD/GOOD, hai case đang chờ nhãn và một case ngoài phạm vi. Nguồn có hai tenant **A/B**.

Dữ liệu có **đúng 30 unique `case_id`**: không giả định kỹ thuật retry. Trong mỗi kỳ có:

- **6 BAD đã xác minh**.
- **6 GOOD đã xác minh**.
- **2 PENDING_TRUTH**.
- **1 NOT_APPLICABLE**.

**24 labels BAD/GOOD** được gán độc lập với score; tỷ lệ BAD=50% trong tập audited là **cách dựng ví dụ**, không phải giả định rằng tỷ lệ lỗi production là 50%.

### 5.1. Danh sách 24 trường hợp đã kiểm chứng

| ID | Kỳ | Tenant | Truth | Score | Dự đoán tại ngưỡng 75 |
| --- | --- | --- | --- | ---: | --- |
| W101 | W1 | A | BAD | 92 | FLAG / TP |
| W102 | W1 | A | BAD | 82 | FLAG / TP |
| W103 | W1 | A | BAD | 76 | FLAG / TP |
| W104 | W1 | A | BAD | 73 | NO_FLAG / FN |
| W105 | W1 | A | GOOD | 85 | FLAG / FP |
| W106 | W1 | A | GOOD | 74 | NO_FLAG / TN |
| W107 | W1 | B | BAD | 88 | FLAG / TP |
| W108 | W1 | B | BAD | 69 | NO_FLAG / FN |
| W109 | W1 | B | GOOD | 81 | FLAG / FP |
| W110 | W1 | B | GOOD | 72 | NO_FLAG / TN |
| W111 | W1 | B | GOOD | 55 | NO_FLAG / TN |
| W112 | W1 | B | GOOD | 20 | NO_FLAG / TN |
| W201 | W2 | A | BAD | 95 | FLAG / TP |
| W202 | W2 | A | BAD | 83 | FLAG / TP |
| W203 | W2 | A | BAD | 78 | FLAG / TP |
| W204 | W2 | A | BAD | 74 | NO_FLAG / FN |
| W205 | W2 | A | GOOD | 84 | FLAG / FP |
| W206 | W2 | A | GOOD | 76 | FLAG / FP |
| W207 | W2 | B | BAD | 89 | FLAG / TP |
| W208 | W2 | B | BAD | 71 | NO_FLAG / FN |
| W209 | W2 | B | GOOD | 79 | FLAG / FP |
| W210 | W2 | B | GOOD | 73 | NO_FLAG / TN |
| W211 | W2 | B | GOOD | 58 | NO_FLAG / TN |
| W212 | W2 | B | GOOD | 30 | NO_FLAG / TN |

Ở ngưỡng 75, **FP IDs** = W105, W109, W205, W206, W209. **FN IDs** = W104, W108, W204, W208. Những ID cụ thể này giúp người học truy vết vì sao metric thay đổi.

### 5.2. Sáu trường hợp chưa thể vào confusion matrix

| ID | Kỳ | Tenant | Score | Trạng thái | Kết luận ở ngưỡng 75 |
| --- | --- | --- | ---: | --- | --- |
| W113 | W1 | A | 75 | In scope, chưa có truth | FLAG / PENDING_TRUTH |
| W114 | W1 | B | 65 | In scope, chưa có truth | NO_FLAG / PENDING_TRUTH |
| W115 | W1 | B | 96 | Ngoài scope | NOT_APPLICABLE |
| W213 | W2 | A | 80 | In scope, chưa có truth | FLAG / PENDING_TRUTH |
| W214 | W2 | B | 72 | In scope, chưa có truth | NO_FLAG / PENDING_TRUTH |
| W215 | W2 | B | 90 | Ngoài scope | NOT_APPLICABLE |

Hai điểm cần nhớ:

- W113 có score **đúng bằng 75** ⇒ `FLAG` theo điều kiện **`>=`**, dù **chưa biết là TP hay FP**.
- W115/W215 có score rất cao nhưng **ngoài scope** ⇒ **không** gắn cờ bởi rule này. Nếu bỏ kiểm tra applicability, false alarms có thể phát sinh ngoài population.

---

## 6. PostgreSQL 14+: tách dữ liệu chấm điểm khỏi nguồn truth

Đoạn SQL dùng **temporary tables/views**, chạy trong **một session**. Không cần extension hoặc broker streaming. Đây là ví dụ giả lập để làm rõ phép đo, **không** phải mô hình thống kê đã được huấn luyện trên dữ liệu công ty.

### 6.1. Tạo case table và bảng nhãn độc lập

~~~sql
CREATE TEMP TABLE scored_cases (
    case_id text PRIMARY KEY,
    period_id text NOT NULL
        CHECK (period_id IN ('W1','W2')),
    tenant_id text NOT NULL
        CHECK (tenant_id IN ('A','B')),
    applicable boolean NOT NULL,
    risk_score integer NOT NULL
        CHECK (risk_score BETWEEN 0 AND 100)
);

CREATE TEMP TABLE independent_audits (
    case_id text PRIMARY KEY
        REFERENCES scored_cases(case_id),
    truth_label text NOT NULL
        CHECK (truth_label IN ('BAD','GOOD')),
    evidence_ref text NOT NULL,
    review_version text NOT NULL
);

CREATE TEMP TABLE candidate_thresholds (
    threshold integer PRIMARY KEY
        CHECK (threshold BETWEEN 0 AND 100)
);

INSERT INTO candidate_thresholds VALUES
    (70),(75),(80);
~~~

`independent_audits` chứa **truth** từ reviewer/source thẩm quyền giả định; `scored_cases` chứa score do detector tạo. Giữ hai bảng riêng để tránh việc predicted FLAG bị nhầm làm ground truth.

### 6.2. Chèn đủ 30 case nguồn

~~~sql
INSERT INTO scored_cases (
    case_id,period_id,tenant_id,applicable,risk_score
)
VALUES
    ('W101','W1','A',TRUE,92),
    ('W102','W1','A',TRUE,82),
    ('W103','W1','A',TRUE,76),
    ('W104','W1','A',TRUE,73),
    ('W105','W1','A',TRUE,85),
    ('W106','W1','A',TRUE,74),
    ('W107','W1','B',TRUE,88),
    ('W108','W1','B',TRUE,69),
    ('W109','W1','B',TRUE,81),
    ('W110','W1','B',TRUE,72),
    ('W111','W1','B',TRUE,55),
    ('W112','W1','B',TRUE,20),
    ('W113','W1','A',TRUE,75),
    ('W114','W1','B',TRUE,65),
    ('W115','W1','B',FALSE,96),

    ('W201','W2','A',TRUE,95),
    ('W202','W2','A',TRUE,83),
    ('W203','W2','A',TRUE,78),
    ('W204','W2','A',TRUE,74),
    ('W205','W2','A',TRUE,84),
    ('W206','W2','A',TRUE,76),
    ('W207','W2','B',TRUE,89),
    ('W208','W2','B',TRUE,71),
    ('W209','W2','B',TRUE,79),
    ('W210','W2','B',TRUE,73),
    ('W211','W2','B',TRUE,58),
    ('W212','W2','B',TRUE,30),
    ('W213','W2','A',TRUE,80),
    ('W214','W2','B',TRUE,72),
    ('W215','W2','B',FALSE,90);
~~~

Kiểm tra:

~~~sql
SELECT period_id,
       COUNT(*) AS source_rows,
       COUNT(*) FILTER (WHERE applicable)
           AS in_scope,
       COUNT(*) FILTER (WHERE NOT applicable)
           AS out_of_scope
FROM scored_cases
GROUP BY period_id
ORDER BY period_id;
~~~

Mỗi kỳ có **15 source rows**, **14 in-scope** và **1 out-of-scope**. Toàn bộ: **30, 28, 2**.

### 6.3. Chèn 24 nhãn kiểm toán

~~~sql
INSERT INTO independent_audits (
    case_id,truth_label,evidence_ref,review_version
)
VALUES
    ('W101','BAD','review:W101','audit-v1'),
    ('W102','BAD','review:W102','audit-v1'),
    ('W103','BAD','review:W103','audit-v1'),
    ('W104','BAD','review:W104','audit-v1'),
    ('W105','GOOD','review:W105','audit-v1'),
    ('W106','GOOD','review:W106','audit-v1'),
    ('W107','BAD','review:W107','audit-v1'),
    ('W108','BAD','review:W108','audit-v1'),
    ('W109','GOOD','review:W109','audit-v1'),
    ('W110','GOOD','review:W110','audit-v1'),
    ('W111','GOOD','review:W111','audit-v1'),
    ('W112','GOOD','review:W112','audit-v1'),

    ('W201','BAD','review:W201','audit-v1'),
    ('W202','BAD','review:W202','audit-v1'),
    ('W203','BAD','review:W203','audit-v1'),
    ('W204','BAD','review:W204','audit-v1'),
    ('W205','GOOD','review:W205','audit-v1'),
    ('W206','GOOD','review:W206','audit-v1'),
    ('W207','BAD','review:W207','audit-v1'),
    ('W208','BAD','review:W208','audit-v1'),
    ('W209','GOOD','review:W209','audit-v1'),
    ('W210','GOOD','review:W210','audit-v1'),
    ('W211','GOOD','review:W211','audit-v1'),
    ('W212','GOOD','review:W212','audit-v1');
~~~

**Đừng tự chèn nhãn cho W113/W114/W213/W214** chỉ vì đã có score. Các nhãn `review:Wxxx` là **tham chiếu giả định**; trong production cần trỏ tới chứng từ hoặc reviewer case có ACL, không để mọi người sửa bảng truth tùy tiện.

### 6.4. Kiểm tra tính đầy đủ và phạm vi của nhãn

~~~sql
SELECT
    c.period_id,
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (WHERE c.applicable)
        AS applicable_rows,
    COUNT(a.case_id) AS audited_rows,
    COUNT(*) FILTER (
        WHERE c.applicable AND a.case_id IS NULL
    ) AS pending_truth,
    COUNT(*) FILTER (WHERE NOT c.applicable)
        AS not_applicable,
    COUNT(*) FILTER (WHERE a.truth_label='BAD')
        AS truth_bad,
    COUNT(*) FILTER (WHERE a.truth_label='GOOD')
        AS truth_good
FROM scored_cases c
LEFT JOIN independent_audits a
  ON a.case_id=c.case_id
GROUP BY c.period_id
ORDER BY c.period_id;

-- Không có audit label nào được gắn cho ngoài-scope.
SELECT c.case_id
FROM scored_cases c
JOIN independent_audits a ON a.case_id=c.case_id
WHERE NOT c.applicable;
~~~

Mỗi kỳ: **15 total, 14 applicable, 12 audited, 2 pending, 1 N/A, 6 BAD, 6 GOOD**. Anti-check cuối trả **0 dòng**. Trong production, đây là preflight để không đếm nhãn sai phạm vi vào confusion matrix.

## 7. Kiểm thử implementation của threshold bằng golden cases riêng

Có **hai hoạt động kiểm thử khác nhau**:

- **Golden threshold test:** đầu vào score/scope/threshold có kết quả **FLAG/NO_FLAG/UNKNOWN/NOT_APPLICABLE/INVALID** được đặc tả trước.
- **FP/FN evaluation:** so **FLAG/NO_FLAG** với **BAD/GOOD truth độc lập**.

Không lấy nhãn BAD/GOOD làm kỳ vọng đầu ra cho một rule threshold: một rule đúng đặc tả có thể vẫn tạo FP/FN với truth.

### 7.1. Bộ 14 golden cases

~~~sql
CREATE TEMP TABLE threshold_goldens (
    test_id text PRIMARY KEY,
    applicable boolean,
    risk_score integer,
    threshold integer,
    expected_prediction text NOT NULL
);

INSERT INTO threshold_goldens VALUES
    ('G01',TRUE,74,75,'NO_FLAG'),
    ('G02',TRUE,75,75,'FLAG'),
    ('G03',TRUE,76,75,'FLAG'),
    ('G04',TRUE, 0,75,'NO_FLAG'),
    ('G05',TRUE,100,75,'FLAG'),
    ('G06',FALSE,96,75,'NOT_APPLICABLE'),
    ('G07',TRUE,70,70,'FLAG'),
    ('G08',TRUE,80,80,'FLAG'),
    ('G09',TRUE,79,80,'NO_FLAG'),
    ('G10',NULL,85,75,'UNKNOWN_SCOPE'),
    ('G11',TRUE,NULL,75,'UNKNOWN_SCORE'),
    ('G12',TRUE,75,NULL,'INVALID_POLICY'),
    ('G13',TRUE,101,75,'INVALID_SCORE'),
    ('G14',TRUE,75,-1,'INVALID_POLICY');
~~~

Bốn trường hợp ở cuối minh họa lỗi evidence/policy khác với việc detector trả NO_FLAG. Trong bảng nguồn `scored_cases`, schema đã chặn score ngoài miền; golden table **cố ý cho phép** để test nhánh sai dữ liệu.

### 7.2. Một implementation dùng chung cho golden và dữ liệu quan sát

Đầu tiên xây view đầu vào thống nhất; golden giữ `expected_prediction`, còn dữ liệu quan sát giữ `truth_label` độc lập.

~~~sql
CREATE TEMP VIEW threshold_inputs AS
SELECT
    'GOLDEN'::text AS population,
    g.test_id AS case_id,
    NULL::text AS period_id,
    NULL::text AS tenant_id,
    g.applicable,
    g.risk_score,
    g.threshold,
    g.expected_prediction,
    NULL::text AS truth_label
FROM threshold_goldens g

UNION ALL

SELECT
    'OBSERVED'::text AS population,
    c.case_id,
    c.period_id,
    c.tenant_id,
    c.applicable,
    c.risk_score,
    t.threshold,
    NULL::text AS expected_prediction,
    a.truth_label
FROM scored_cases c
CROSS JOIN candidate_thresholds t
LEFT JOIN independent_audits a
  ON a.case_id=c.case_id;

CREATE TEMP VIEW threshold_decisions AS
SELECT
    i.*,
    'R-RISK-001:v1'::text AS rule_version,
    CASE
        WHEN applicable IS NULL
            THEN 'UNKNOWN_SCOPE'
        WHEN NOT applicable
            THEN 'NOT_APPLICABLE'
        WHEN risk_score IS NULL
            THEN 'UNKNOWN_SCORE'
        WHEN threshold IS NULL
          OR threshold NOT BETWEEN 0 AND 100
            THEN 'INVALID_POLICY'
        WHEN risk_score NOT BETWEEN 0 AND 100
            THEN 'INVALID_SCORE'
        WHEN risk_score >= threshold
            THEN 'FLAG'
        ELSE 'NO_FLAG'
    END AS prediction
FROM threshold_inputs i;
~~~

**Thứ tự rule:** `NOT_APPLICABLE` có ưu tiên trước score/policy trong ví dụ; production có thể kiểm tra policy validity ở cấp run trước mọi record để BLOCK phát hành toàn bộ job. Trường hợp **candidate threshold được chấp thuận** trong `candidate_thresholds` luôn thuộc 0–100. Đừng gộp `UNKNOWN_SCORE` thành `NO_FLAG`.

### 7.3. Chạy 14 golden cases

~~~sql
SELECT
    COUNT(*) AS golden_cases,
    COUNT(*) FILTER (
        WHERE prediction=expected_prediction
    ) AS matched,
    COUNT(*) FILTER (
        WHERE prediction IS DISTINCT FROM expected_prediction
    ) AS mismatched
FROM threshold_decisions
WHERE population='GOLDEN';

SELECT test_id,score,expected_prediction,prediction
FROM (
    SELECT
        case_id AS test_id,
        risk_score AS score,
        expected_prediction,
        prediction
    FROM threshold_decisions
    WHERE population='GOLDEN'
) x
WHERE prediction IS DISTINCT FROM expected_prediction;
~~~

Kỳ vọng **14 golden cases, 14 matched, 0 mismatched**, truy vấn thứ hai không trả dòng nào. `G02` kiểm tra chính xác **ngưỡng 75 bao gồm giá trị 75**, `G06` xác nhận record ngoài scope không bị gắn cờ dù score=96, `G11` xác nhận score thiếu không tự thành âm tính.

**14/14 golden tests matched ≠ 0 false positives/false negatives**. Golden tests chỉ xác nhận implementation của policy, còn FP/FN được đo bằng dữ liệu đã xác minh bên dưới.

## 8. Phân loại TP/FP/FN/TN từ nhãn độc lập

### 8.1. Ánh xạ confusion class

~~~sql
CREATE TEMP VIEW threshold_evaluations AS
SELECT
    d.*,
    CASE
        WHEN population='GOLDEN'
         AND prediction=expected_prediction
            THEN 'TEST_MATCH'
        WHEN population='GOLDEN'
            THEN 'TEST_MISMATCH'
        WHEN prediction='NOT_APPLICABLE'
            THEN 'NOT_APPLICABLE'
        WHEN prediction NOT IN ('FLAG','NO_FLAG')
            THEN 'UNKNOWN_PREDICTION'
        WHEN truth_label IS NULL
            THEN 'PENDING_TRUTH'
        WHEN truth_label='BAD' AND prediction='FLAG'
            THEN 'TP'
        WHEN truth_label='BAD' AND prediction='NO_FLAG'
            THEN 'FN'
        WHEN truth_label='GOOD' AND prediction='FLAG'
            THEN 'FP'
        WHEN truth_label='GOOD' AND prediction='NO_FLAG'
            THEN 'TN'
        ELSE 'UNCLASSIFIED'
    END AS evidence_class
FROM threshold_decisions d;
~~~

Hai cột dễ bị nhầm:

- `prediction` là output rule (FLAG/NO_FLAG).
- `evidence_class` là đánh giá output **so với truth** (TP/FP/FN/TN), hoặc PENDING/N/A.

Một case PENDING có thể `FLAG` và vẫn **PENDING_TRUTH**. Không được thêm nó vào TP chỉ vì điểm cao. Ngược lại, NO_FLAG không làm case UNKNOWN trở thành TN.

### 8.2. Xem từng record ở ngưỡng 75

~~~sql
SELECT
    period_id,tenant_id,case_id,risk_score,
    prediction,truth_label,evidence_class
FROM threshold_evaluations
WHERE population='OBSERVED'
  AND threshold=75
ORDER BY period_id,case_id;
~~~

Những bản ghi đáng kiểm tra:

- **FP:** W105, W109, W205, W206, W209.
- **FN:** W104, W108, W204, W208.
- **PENDING_TRUTH:** W113, W114, W213, W214.
- **NOT_APPLICABLE:** W115 và W215 (dù score lần lượt 96 và 90).

Có **13 alerts đã audit** tại ngưỡng 75 (**8 TP + 5 FP**). Tuy nhiên, **tổng số alerts vật lý** trong 28 applicable cases là **15** vì W113 và W213 cũng bị FLAG nhưng chưa có truth.

Vì thế **precision = 8/13**, **không** phải 8/15; hai alert chưa kiểm chứng phải được báo bằng metric riêng.

### 8.3. Tạo confusion matrix theo kỳ và toàn bộ

~~~sql
CREATE TEMP VIEW confusion_by_period AS
SELECT
    CASE
        WHEN GROUPING(period_id)=1 THEN 'ALL'
        ELSE period_id
    END AS period_scope,
    threshold,
    COUNT(*) AS observed_rows,
    COUNT(*) FILTER (WHERE evidence_class='TP')
        AS tp,
    COUNT(*) FILTER (WHERE evidence_class='FP')
        AS fp,
    COUNT(*) FILTER (WHERE evidence_class='FN')
        AS fn,
    COUNT(*) FILTER (WHERE evidence_class='TN')
        AS tn,
    COUNT(*) FILTER (
        WHERE evidence_class='PENDING_TRUTH'
    ) AS pending_truth,
    COUNT(*) FILTER (
        WHERE evidence_class='NOT_APPLICABLE'
    ) AS not_applicable
FROM threshold_evaluations
WHERE population='OBSERVED'
GROUP BY GROUPING SETS (
    (period_id,threshold),
    (threshold)
);

SELECT *
FROM confusion_by_period
ORDER BY period_scope,threshold;
~~~

Kết quả **mỗi kỳ**:

| Kỳ | Ngưỡng | TP | FP | FN | TN | Pending truth | N/A |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| W1 | **70** | 5 | 4 | 1 | 2 | 2 | 1 |
| W1 | **75** | 4 | 2 | 2 | 4 | 2 | 1 |
| W1 | **80** | 3 | 2 | 3 | 4 | 2 | 1 |
| W2 | **70** | 6 | 4 | 0 | 2 | 2 | 1 |
| W2 | **75** | 4 | 3 | 2 | 3 | 2 | 1 |
| W2 | **80** | 3 | 1 | 3 | 5 | 2 | 1 |

Kết quả **gộp hai kỳ**:

| Ngưỡng | TP | FP | FN | TN | Audited = TP+FP+FN+TN |
| ---: | ---: | ---: | ---: | ---: | ---: |
| **70** | **11** | **8** | **1** | **4** | **24** |
| **75** | **8** | **5** | **4** | **7** | **24** |
| **80** | **6** | **3** | **6** | **9** | **24** |

Ở cả ba ngưỡng, **24 audited + 4 pending + 2 N/A = 30 source cases**. Không được cộng kết quả của ba ngưỡng thành 90 business records: đó là **ba lần áp chính sách lên cùng 30 case**, dùng để so sánh sensitivity.

### 8.4. Tính metrics bằng SQL với mẫu số an toàn

~~~sql
CREATE TEMP VIEW threshold_metrics AS
SELECT
    period_scope,threshold,observed_rows,
    tp,fp,fn,tn,pending_truth,not_applicable,
    (tp+fp+fn+tn) AS audited,
    ROUND(100.0*tp/NULLIF(tp+fp,0),2)
        AS precision_pct,
    ROUND(100.0*tp/NULLIF(tp+fn,0),2)
        AS recall_pct,
    ROUND(100.0*fn/NULLIF(tp+fn,0),2)
        AS fnr_pct,
    ROUND(100.0*fp/NULLIF(fp+tn,0),2)
        AS fpr_pct,
    ROUND(100.0*tn/NULLIF(fp+tn,0),2)
        AS specificity_pct,
    ROUND(
        100.0*(tp+tn)/NULLIF(tp+fp+fn+tn,0),
        2
    ) AS accuracy_pct,
    ROUND(
        50.0*tp/NULLIF(tp+fn,0)
        + 50.0*tn/NULLIF(fp+tn,0),
        2
    ) AS balanced_accuracy_pct,
    (8*fn + fp) AS loss_fn8_fp1,
    (fn + 4*fp) AS loss_fn1_fp4
FROM confusion_by_period;

SELECT *
FROM threshold_metrics
ORDER BY period_scope,threshold;
~~~

Các tỷ lệ đều dùng **nhãn BAD/GOOD đã kiểm toán**. Nếu thiếu lớp BAD hoặc GOOD, `NULLIF` tạo NULL metric; không biến trường hợp không thể ước lượng thành 100%.

## 9. Phân tích ba ngưỡng trên cùng bộ dữ liệu

### 9.1. Metrics gộp cả hai kỳ

| Metric | Threshold 70 | Threshold 75 | Threshold 80 |
| --- | ---: | ---: | ---: |
| TP | **11** | **8** | **6** |
| FP | **8** | **5** | **3** |
| FN | **1** | **4** | **6** |
| TN | **4** | **7** | **9** |
| Precision | **57,89%** | **61,54%** | **66,67%** |
| Recall / TPR | **91,67%** | **66,67%** | **50,00%** |
| FNR | **8,33%** | **33,33%** | **50,00%** |
| FPR | **66,67%** | **41,67%** | **25,00%** |
| Accuracy | **62,50%** | **62,50%** | **62,50%** |

**Điểm then chốt:** Cả ba ngưỡng có **accuracy giống hệt 62,50%**, nhưng:

- Ngưỡng **70** chỉ bỏ sót **1 BAD**, đổi lại **8 GOOD bị gắn cờ nhầm**.
- Ngưỡng **75** bỏ sót **4 BAD** và gắn cờ nhầm **5 GOOD**.
- Ngưỡng **80** bỏ sót **6 BAD**, chỉ còn **3 FP**.

Một người chọn threshold dựa trên “accuracy cao nhất” sẽ **không có cơ sở chọn** trong ví dụ này. Cần xét **chi phí sai sót, recall/FPR tối đa chấp nhận, tầng critical rules và năng lực xử lý alert**.

### 9.2. Không có ngưỡng nào đáp ứng đồng thời mọi ràng buộc

Giả định consumer đặt:

- **FNR ≤ 20%**, để không bỏ sót quá nhiều BAD.
- **FPR ≤ 40%**, để giảm báo sai tới team vận hành.

Kiểm tra:

| Threshold | FNR ≤ 20%? | FPR ≤ 40%? | Kết luận |
| --- | --- | --- | --- |
| 70 | 8,33% ⇒ đạt | 66,67% ⇒ không đạt | **HOLD** |
| 75 | 33,33% ⇒ không đạt | 41,67% ⇒ không đạt | **HOLD** |
| 80 | 50,00% ⇒ không đạt | 25,00% ⇒ đạt | **HOLD** |

**Không có candidate được chấp nhận** theo hợp đồng này. Cách xử lý đúng là **cải thiện tín hiệu/model/rule, bổ sung hard checks, phân tầng review hoặc xem lại ngưỡng chi phí được nghiệp vụ duyệt**. Không nới threshold tùy tiện rồi báo “đã đạt”.

### 9.3. Cân nhắc cost-sensitive risk

Khi tác động của FN/FP khác nhau, có thể định nghĩa **đơn vị tổn thất giả định**:

\[
L(t)=C_{\mathrm{FN}}\cdot FN(t)+
C_{\mathrm{FP}}\cdot FP(t).
\]

**Tình huống A:** bỏ sót lỗi nghiêm trọng đắt hơn một cảnh báo sai: `C_FN=8` và `C_FP=1`.

| Threshold | Loss = 8×FN + FP |
| --- | ---: |
| 70 | **16** |
| 75 | **37** |
| 80 | **51** |

Trong **chính ba candidate** và theo chi phí giả định này, threshold **70** có tổng loss thấp nhất, **nhưng vẫn không đạt điều kiện FPR ≤ 40%** ở trên.

**Tình huống B:** chi phí review sai cao, `C_FN=1`, `C_FP=4`:

| Threshold | Loss = FN + 4×FP |
| --- | ---: |
| 70 | **33** |
| 75 | **24** |
| 80 | **18** |

Threshold **80** có loss thấp nhất trong ba candidate. **Đây không phải khuyến nghị triển khai thực tế**: khoản chi phí được dựng ra để luyện tư duy; quyết định cần approval, dữ liệu đại diện, kiểm tra nhóm critical, ngân sách alert và validation holdout.

### 9.4. Tối ưu cost vẫn có thể bỏ sót critical records

W108 có truth BAD nhưng score chỉ **69**. Cả 70, 75 và 80 đều bỏ sót W108. Nếu W108 đại diện cho lỗi khóa tham chiếu xuyên tenant hoặc dữ liệu tài chính critical, không nên chỉ hạ ngưỡng liên tục để “bắt bằng được”. Cần kiểm tra:

- Tín hiệu tạo score đã thiếu/mất dữ liệu nào?
- Có hard validation rule phải BLOCK bất kể risk score không?
- Source reference đúng version/as-of không?
- Có thể dùng **two-stage decision** (hard rules + risk score + manual review) không?
- Độ tin cậy của nhãn W108 có rõ ràng không?

Với các điểm score của GOOD có thể cao hơn BAD, **một threshold duy nhất không thể tách hoàn toàn hai lớp**. Rule/model cần được cải thiện thay vì “vặn ngưỡng” vô hạn.

## 10. Kiểm thử tính ổn định khi thay ngưỡng

### 10.1. Định nghĩa “đổi ít mà ảnh hưởng nhiều”

Với threshold rule `score>=t`, so sánh hai chính sách trên **cùng tập case, cùng score version**:

\[
\mathrm{DecisionFlipRate}(t_1,t_2)
=
\frac{\#\{i:\hat y_i(t_1)\ne \hat y_i(t_2)\}}
{\#\{\text{case in-scope, có score hợp lệ}\}}.
\]

Đây là **độ nhạy quyết định theo ngưỡng**, không tự nói ngưỡng nào đúng. Muốn tính số FP/FN bị tác động, cần **truth độc lập**.

Trong bài, khi đổi từ **70 sang 80**, các record audited có `70 ≤ score < 80` sẽ đổi từ FLAG sang NO_FLAG:

- W1: **W103, W104, W106, W110** (4/12 audited).
- W2: **W203, W204, W206, W208, W209, W210** (6/12 audited).

Gộp **10/24 audited ≈ 41,67%** đổi quyết định. Nếu tính **tất cả in-scope** có score, còn các case PENDING score 75 và 72 đổi, nên **12/28 ≈ 42,86%**. Hai tỷ lệ đúng trên **hai population khác nhau**; cần đặt tên.

### 10.2. SQL: liệt kê records nhạy giữa hai ngưỡng

~~~sql
WITH paired AS (
    SELECT
        case_id,period_id,tenant_id,truth_label,
        MAX(risk_score) AS risk_score,
        MAX(prediction) FILTER (
            WHERE threshold=70
        ) AS decision_70,
        MAX(prediction) FILTER (
            WHERE threshold=80
        ) AS decision_80
    FROM threshold_evaluations
    WHERE population='OBSERVED'
      AND applicable
    GROUP BY
        case_id,period_id,tenant_id,truth_label
)
SELECT
    case_id,period_id,tenant_id,risk_score,
    truth_label,decision_70,decision_80
FROM paired
WHERE decision_70<>decision_80
ORDER BY period_id,case_id;
~~~

Kết quả có **12 rows in-scope** đổi quyết định, gồm **10 audited + 2 pending truth**. Nếu chỉ muốn phân tích FP/FN sau khi đổi ngưỡng, lọc `truth_label IN ('BAD','GOOD')` và có **10 rows**.

### 10.3. Đo vùng sát ngưỡng ±2 điểm

Tại ngưỡng 75, định nghĩa vùng gần ngưỡng:

\[
\lvert score-75\rvert\le2.
\]

Các audited cases: **W103 (76), W104 (73), W106 (74), W204 (74), W206 (76), W210 (73)**, tức **6/24=25%**.

~~~sql
SELECT
    period_id,
    COUNT(*) AS audited_rows,
    COUNT(*) FILTER (
        WHERE ABS(risk_score-75)<=2
    ) AS near_threshold_rows,
    ROUND(
        100.0*COUNT(*) FILTER (
            WHERE ABS(risk_score-75)<=2
        )/NULLIF(COUNT(*),0),2
    ) AS near_threshold_pct
FROM threshold_evaluations
WHERE population='OBSERVED'
  AND threshold=75
  AND truth_label IN ('BAD','GOOD')
GROUP BY period_id
ORDER BY period_id;
~~~

Mỗi kỳ có **3/12=25%** audited cases sát ngưỡng theo định nghĩa ±2. Đây là **con số mô tả trên fixture**, không phải xác suất tương lai. Với threshold là số nguyên, các khoảng biên phải ghi **bao gồm hay không bao gồm** rõ ràng.

### 10.4. Flip rate không đồng nghĩa error-rate

Một nhóm GOOD đổi từ FLAG ở threshold70 sang NO_FLAG ở threshold80 là **cải thiện FP**. Một nhóm BAD đổi như vậy là **tăng FN**. Vì thế cần phân nhóm flips theo **truth**:

- Trong 10 audited flips: **5 BAD** (W103, W104, W203, W204, W208) trở thành **bỏ sót** khi tăng tới80 so với70; **5 GOOD** (W106, W110, W206, W209, W210) được giải phóng khỏi gắn cờ sai.
- W1 có **2 BAD + 2 GOOD** thay đổi; W2 có **3 BAD + 3 GOOD**.
- Các case với score ngoài [70,80) không đổi prediction giữa hai ngưỡng, dù vẫn có thể là FP/FN ở cả hai.

Tổng sai sót (FP+FN) trên 24 vẫn bằng **9** ở cả 70,75,80, nhưng **bản chất sai sót đã thay đổi đáng kể**.

## 11. Ổn định theo thời gian khác ổn định theo ngưỡng

### 11.1. Cố định ngưỡng 75 rồi so W1 với W2

| Metric | W1 | W2 |
| --- | ---: | ---: |
| Audited BAD / GOOD | 6 / 6 | 6 / 6 |
| TP | 4 | 4 |
| FP | **2** | **3** |
| FN | 2 | 2 |
| TN | **4** | **3** |
| Precision | **66,67%** | **57,14%** |
| Recall | **66,67%** | **66,67%** |
| FPR | **33,33%** | **50,00%** |
| FNR | **33,33%** | **33,33%** |
| Accuracy | **66,67%** | **58,33%** |

Đây là **thay đổi hiệu năng theo thời gian khi giữ policy cố định**. FPR tăng từ 2/6 lên 3/6, nhưng cỡ mẫu mỗi kỳ chỉ **12 audited cases**. **Không tuyên bố đã chứng minh drift có ý nghĩa thống kê** từ hai kỳ nhỏ như vậy; cần thêm dữ liệu, khoảng tin cậy, kiểm soát thành phần mẫu và kiểm tra label quality.

### 11.2. Đo ổn định bằng cùng cohort và bằng cohort mới

**Threshold sensitivity:** cố định data, scoring version, audit labels; thay ngưỡng 70/75/80. Điều này đo **độ nhạy của policy**.

**Temporal stability:** cố định threshold và scoring version; so W1/W2 bằng các cohort độc lập. Điều này chịu ảnh hưởng **data/label/population drift**.

**Code stability:** giữ input, threshold và rule version; rerun nhiều lần có cùng quyết định không? Determinism, idempotency, rounding và race conditions.

**Operational stability:** khi upstream lag, score thiếu, watermark chậm, labels chưa có, số alerts/quarantine có giữ ý nghĩa không? Tính **availability, evidence coverage** tách khỏi score performance.

**Hysteresis stability:** khi score theo thời gian dao động 74↔76, một rule threshold75 có thể bật/tắt liên tục. Chính sách “bật cảnh báo ở 80, tắt ở70” cần lưu state và test event sequence; nó **không tương đương** phép chọn threshold tĩnh 75.

### 11.3. Không dùng sự thay đổi do rule version làm “data improvement”

Nếu tháng trước dùng threshold70, tháng này dùng80, flag rate giảm chưa đủ chứng minh dữ liệu tốt hơn. Cần:

1. Cố định cùng source snapshot để so các versions.
2. Chạy shadow old/new threshold, có version.
3. Đối chiếu thay đổi confusion metrics trên **cùng nhãn đã audit**.
4. Xem nguồn, tenant, channel và pattern dữ liệu có đổi không.
5. Theo dõi nhãn truth được sửa hoặc review version thay đổi.
6. Giữ kết quả lịch sử và publish corrected revision nếu cần.

Khi thay threshold, luôn lưu `threshold_policy_version`; khi thay cách tính score, lưu thêm `scoring_model_version`. Một điểm 75 của mô hình mới có thể **không tương đương** 75 của mô hình cũ.

## 12. Phân tầng theo tenant: nhìn tổng có thể che nhóm bị ảnh hưởng

Đánh giá toàn luồng chỉ là một góc nhìn. Nếu source A và B có **prevalence, score distribution và đặc điểm nghiệp vụ khác nhau**, một global threshold có thể gây nhiều báo sai ở nhóm này và bỏ sót ở nhóm kia.

### 12.1. SQL: tính confusion matrix theo tenant

~~~sql
SELECT
    tenant_id,
    threshold,
    COUNT(*) FILTER (WHERE evidence_class='TP')
        AS tp,
    COUNT(*) FILTER (WHERE evidence_class='FP')
        AS fp,
    COUNT(*) FILTER (WHERE evidence_class='FN')
        AS fn,
    COUNT(*) FILTER (WHERE evidence_class='TN')
        AS tn
FROM threshold_evaluations
WHERE population='OBSERVED'
  AND truth_label IN ('BAD','GOOD')
GROUP BY tenant_id,threshold
ORDER BY tenant_id,threshold;
~~~

Ở ngưỡng **75**:

| Tenant | Truth BAD | Truth GOOD | TP | FP | FN | TN | FPR | Recall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 8 | 4 | **6** | **3** | **2** | **1** | **75,00%** | **75,00%** |
| B | 4 | 8 | **2** | **2** | **2** | **6** | **25,00%** | **50,00%** |

Tenant A có nhiều BAD trong bộ audit giả định; B có nhiều GOOD. **Precision, FPR và recall theo tenant khác biệt**, nhưng sample mỗi nhóm chỉ có **12 labeled records**. Không kết luận nguyên nhân là thiên lệch hoặc ngưỡng bất công nếu chưa kiểm tra **selection bias, reference truth, cỡ mẫu, nguồn và chính sách nhóm**.

### 12.2. Simpson's paradox và metric chuẩn hóa theo composition

Nếu tỷ trọng tenant A tăng, tỷ lệ gắn cờ toàn luồng có thể tăng **ngay cả khi chất lượng trong từng tenant không thay đổi**. Ngược lại, tổng precision có thể nhìn cải thiện do đổi thành phần source, không phải scoring engine tốt hơn.

Để so W1/W2 công bằng hơn:

- Báo **counts và rates theo tenant/source/channel**.
- So cùng **audit policy, truth label definition và scoring version**.
- Báo macro/weighted metrics với **trọng số có ý nghĩa nghiệp vụ**; không mặc định mỗi nhóm đại diện cùng quy mô.
- Tách thay đổi base rate khỏi thay đổi rule.
- Không dùng toàn bộ mẫu đã chủ đích cân bằng BAD/GOOD để ước lượng prevalence production.

Nếu thiếu mẫu đáng tin ở một nhóm, hãy trả **INSUFFICIENT_EVIDENCE** thay vì ép nhóm ấy dùng estimate không vững.

## 13. Độ bất định thống kê: một điểm ước lượng chưa đủ

### 13.1. Vì sao hai kỳ nhỏ chưa chứng minh drift?

W1 tại ngưỡng 75 có FPR **2/6 = 33,33%**; W2 có **3/6 = 50,00%**. Chênh **16,67 điểm phần trăm**, nhưng mỗi mẫu chỉ có **sáu GOOD được kiểm toán**. Một record đổi trạng thái đủ làm FPR dịch đáng kể.

Trong production:

- Tính khoảng tin cậy phù hợp cho tỷ lệ (ví dụ **Wilson** khi giả định lấy mẫu ngẫu nhiên độc lập).
- Nếu audit phân tầng/oversample, dùng **weights/inclusion probability** và phương pháp uncertainty tương ứng; không áp công thức IID tùy tiện.
- Có thể bootstrap theo **business key, source partition hoặc cụm phụ thuộc**, tránh giả định tất cả rows độc lập khi có retries/related records.
- Lưu số mẫu BAD/GOOD; không công bố chỉ phần trăm.
- Xem xét **nhiều kỳ liên tiếp**, seasonality, release calendar và thay đổi schema/source.
- Không kết luận “ổn định” chỉ vì không có thống kê đủ mạnh để bác bỏ thay đổi.

Một khoảng tin cậy rộng cần được diễn giải là **chưa đủ bằng chứng**, không phải “bảo đảm ngưỡng ổn định”.

### 13.2. Chỉ số nào dễ bị thay đổi khi prevalence đổi?

Tại cùng sensitivity/recall và specificity/FPR, **precision phụ thuộc base rate BAD**. Ví dụ giả định:

- Recall=80%.
- FPR=10%.
- Nếu BAD prevalence=1% thì:
  \[
  \mathrm{Precision}
  =\frac{0,8\times0,01}
         {0,8\times0,01+0,1\times0,99}
  \approx7,48\%.
  \]
- Nếu BAD prevalence=20%:
  \[
  \mathrm{Precision}
  =\frac{0,8\times0,2}
         {0,8\times0,2+0,1\times0,8}
  \approx66,67\%.
  \]

Hai trường hợp có **recall và FPR giống nhau** nhưng precision rất khác. Đây là tính chất toán học của predictive value, **không** chứng minh code có bug. Vì vậy không mang precision đo trên bộ audit cân bằng 50/50 sang hệ thống lỗi hiếm mà không kiểm tra **prevalence và sampling scheme**.

### 13.3. Tuning–validation–holdout

Không lựa chọn ngưỡng rồi đánh giá duy nhất trên chính những labels dùng để chọn ngưỡng.

Một quy trình hợp lý:

1. **Định nghĩa tổn thất và ngưỡng chất lượng tối thiểu** cùng business owner trước khi nhìn kết quả.
2. **Development/tuning set:** dùng để đề xuất threshold candidates.
3. **Validation:** so các candidates, giới hạn false alarms/recall, kiểm tra nhóm.
4. **Holdout theo thời gian hoặc nguồn:** chỉ mở sau khi có proposal cố định; đo generalization.
5. **Shadow deployment:** chạy ngưỡng mới nhưng không ảnh hưởng publication thật.
6. **Canary có rollback:** theo dõi volume alerts, quality findings và SLA.
7. **Production monitoring:** phát hiện thay đổi prevalence, score distribution, reviewer disagreement và calibration.
8. **Version/effective dates:** ghi rõ ngưỡng nào tạo quyết định nào trong từng kỳ.

Nếu tuning trên cùng 24 labels của fixture, mọi kết luận threshold70/75/80 **chỉ là mô tả trên fixture**, không phải bằng chứng hiệu năng tương lai.

### 13.4. Phân biệt calibration và threshold

Risk score 80/100 **không mặc nhiên** đồng nghĩa xác suất BAD=80%. Nếu score được dựng như heuristic tổng trọng số, việc giải thích dưới dạng probability cần **calibration study** trên dữ liệu có nhãn độc lập (reliability plot, Brier score, expected calibration error theo policy).

Một score model thay đổi phiên bản có thể đổi phân bố scores dù bản chất dữ liệu không đổi. Đừng so threshold75 qua hai model versions như thể một thang đo không đổi.

## 14. Java 17: kiểm thử threshold và phân tích confusion matrix độc lập

Code dưới đây dùng **Java 17 và thư viện chuẩn**. Nó triển khai hàm `predict` thuần, bộ **14 golden tests** để xác minh quyết định ở biên, rồi dùng một **population quan sát khác** với nhãn kiểm toán giả định độc lập để tính TP/FP/FN/TN.

**Đây là demo thuật toán, không đọc PostgreSQL.** Dữ liệu Java được sao chép từ SQL fixture để người học so kết quả, còn trong production nên có lớp truy xuất, integrity check, source/adjudication version và test parity đúng environment.

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

public class FalseAlertsMissesThresholdStability {

    enum Decision {
        FLAG, NO_FLAG, NOT_APPLICABLE,
        UNKNOWN_SCOPE, UNKNOWN_SCORE,
        INVALID_POLICY, INVALID_SCORE
    }

    enum Truth { BAD, GOOD }

    record Golden(
        String id, Boolean applicable, Integer score,
        Integer threshold, Decision expected
    ) {}

    record CaseRow(
        String id, String period, String tenant,
        boolean applicable, int score
    ) {}

    record Evaluation(
        CaseRow row, Decision prediction,
        String evidenceClass
    ) {}

    static Decision predict(
        Boolean applicable, Integer score, Integer threshold
    ) {
        if (applicable == null)
            return Decision.UNKNOWN_SCOPE;
        if (!applicable)
            return Decision.NOT_APPLICABLE;
        if (score == null)
            return Decision.UNKNOWN_SCORE;
        if (threshold == null
                || threshold < 0 || threshold > 100)
            return Decision.INVALID_POLICY;
        if (score < 0 || score > 100)
            return Decision.INVALID_SCORE;
        return score >= threshold
            ? Decision.FLAG : Decision.NO_FLAG;
    }

    static List<Golden> goldenCases() {
        return List.of(
            new Golden("G01",true,74,75,Decision.NO_FLAG),
            new Golden("G02",true,75,75,Decision.FLAG),
            new Golden("G03",true,76,75,Decision.FLAG),
            new Golden("G04",true,0,75,Decision.NO_FLAG),
            new Golden("G05",true,100,75,Decision.FLAG),
            new Golden("G06",false,96,75,Decision.NOT_APPLICABLE),
            new Golden("G07",true,70,70,Decision.FLAG),
            new Golden("G08",true,80,80,Decision.FLAG),
            new Golden("G09",true,79,80,Decision.NO_FLAG),
            new Golden("G10",null,85,75,Decision.UNKNOWN_SCOPE),
            new Golden("G11",true,null,75,Decision.UNKNOWN_SCORE),
            new Golden("G12",true,75,null,Decision.INVALID_POLICY),
            new Golden("G13",true,101,75,Decision.INVALID_SCORE),
            new Golden("G14",true,75,-1,Decision.INVALID_POLICY)
        );
    }

    static List<CaseRow> observedCases() {
        return List.of(
            new CaseRow("W101","W1","A",true,92),
            new CaseRow("W102","W1","A",true,82),
            new CaseRow("W103","W1","A",true,76),
            new CaseRow("W104","W1","A",true,73),
            new CaseRow("W105","W1","A",true,85),
            new CaseRow("W106","W1","A",true,74),
            new CaseRow("W107","W1","B",true,88),
            new CaseRow("W108","W1","B",true,69),
            new CaseRow("W109","W1","B",true,81),
            new CaseRow("W110","W1","B",true,72),
            new CaseRow("W111","W1","B",true,55),
            new CaseRow("W112","W1","B",true,20),
            new CaseRow("W113","W1","A",true,75),
            new CaseRow("W114","W1","B",true,65),
            new CaseRow("W115","W1","B",false,96),

            new CaseRow("W201","W2","A",true,95),
            new CaseRow("W202","W2","A",true,83),
            new CaseRow("W203","W2","A",true,78),
            new CaseRow("W204","W2","A",true,74),
            new CaseRow("W205","W2","A",true,84),
            new CaseRow("W206","W2","A",true,76),
            new CaseRow("W207","W2","B",true,89),
            new CaseRow("W208","W2","B",true,71),
            new CaseRow("W209","W2","B",true,79),
            new CaseRow("W210","W2","B",true,73),
            new CaseRow("W211","W2","B",true,58),
            new CaseRow("W212","W2","B",true,30),
            new CaseRow("W213","W2","A",true,80),
            new CaseRow("W214","W2","B",true,72),
            new CaseRow("W215","W2","B",false,90)
        );
    }

    static Map<String,Truth> independentAudit() {
        Map<String,Truth> result = new HashMap<>();

        for (String id : List.of(
                "W101","W102","W103","W104","W107","W108",
                "W201","W202","W203","W204","W207","W208"
        )) {
            result.put(id,Truth.BAD);
        }

        for (String id : List.of(
                "W105","W106","W109","W110","W111","W112",
                "W205","W206","W209","W210","W211","W212"
        )) {
            result.put(id,Truth.GOOD);
        }

        return Map.copyOf(result);
    }

    static String classify(
        Decision prediction, Truth truth
    ) {
        if (prediction == Decision.NOT_APPLICABLE)
            return "NOT_APPLICABLE";
        if (prediction != Decision.FLAG
                && prediction != Decision.NO_FLAG)
            return "UNKNOWN_PREDICTION";
        if (truth == null)
            return "PENDING_TRUTH";
        if (truth == Truth.BAD)
            return prediction == Decision.FLAG ? "TP" : "FN";
        return prediction == Decision.FLAG ? "FP" : "TN";
    }

    static class Confusion {
        int tp, fp, fn, tn, pending, notApplicable, unknown;

        void add(String cls) {
            switch (cls) {
                case "TP" -> tp++;
                case "FP" -> fp++;
                case "FN" -> fn++;
                case "TN" -> tn++;
                case "PENDING_TRUTH" -> pending++;
                case "NOT_APPLICABLE" -> notApplicable++;
                default -> unknown++;
            }
        }

        int audited() { return tp+fp+fn+tn; }
        int sourceRows() {
            return audited()+pending+notApplicable+unknown;
        }
        int expectedLoss(int fnCost, int fpCost) {
            return fn*fnCost+fp*fpCost;
        }

        String rate(int numerator, int denominator) {
            if (denominator == 0) return "N/A";
            return String.format(
                Locale.ROOT,"%.2f%%",
                100.0*numerator/denominator
            );
        }

        String summary(String label) {
            return label
                + " TP=" + tp + " FP=" + fp
                + " FN=" + fn + " TN=" + tn
                + " PENDING=" + pending
                + " NA=" + notApplicable
                + " precision=" + rate(tp,tp+fp)
                + " recall=" + rate(tp,tp+fn)
                + " FPR=" + rate(fp,fp+tn)
                + " FNR=" + rate(fn,tp+fn)
                + " loss(8,1)=" + expectedLoss(8,1);
        }
    }

    static Confusion evaluate(
        List<CaseRow> rows,
        Map<String,Truth> audited,
        int threshold,
        String periodFilter
    ) {
        Confusion result = new Confusion();
        for (CaseRow row : rows) {
            if (periodFilter != null
                    && !periodFilter.equals(row.period()))
                continue;

            Decision predicted =
                predict(row.applicable(),row.score(),threshold);
            String cls = classify(
                predicted,audited.get(row.id())
            );
            result.add(cls);
        }
        return result;
    }

    static void require(
        boolean condition, String message
    ) {
        if (!condition) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        List<String> goldenMismatches = new ArrayList<>();
        for (Golden g : goldenCases()) {
            Decision actual = predict(
                g.applicable(),g.score(),g.threshold()
            );
            if (actual != g.expected()) {
                goldenMismatches.add(g.id());
            }
        }
        System.out.println(
            "GOLDEN=" + goldenCases().size()
            + " mismatches=" + goldenMismatches
        );
        require(goldenMismatches.isEmpty(),"GOLDEN_FAILED");

        List<CaseRow> rows = observedCases();
        Map<String,Truth> audits = independentAudit();
        require(rows.size() == 30,"SOURCE_SIZE");
        require(audits.size() == 24,"AUDIT_SIZE");

        int[] thresholds = {70,75,80};
        int[][] expected = {
            // threshold, TP,FP,FN,TN,PENDING,NA,loss(8,1)
            {70,11,8,1,4,4,2,16},
            {75,8,5,4,7,4,2,37},
            {80,6,3,6,9,4,2,51}
        };

        for (int i=0;i<thresholds.length;i++) {
            Confusion m = evaluate(
                rows,audits,thresholds[i],null
            );
            System.out.println(m.summary(
                "threshold=" + thresholds[i]
            ));

            require(
                m.tp==expected[i][1]
                && m.fp==expected[i][2]
                && m.fn==expected[i][3]
                && m.tn==expected[i][4]
                && m.pending==expected[i][5]
                && m.notApplicable==expected[i][6]
                && m.sourceRows()==30
                && m.expectedLoss(8,1)==expected[i][7],
                "CONFUSION_MISMATCH_" + thresholds[i]
            );
        }

        Confusion w1 = evaluate(rows,audits,75,"W1");
        Confusion w2 = evaluate(rows,audits,75,"W2");
        require(
            w1.tp==4 && w1.fp==2 && w1.fn==2 && w1.tn==4,
            "W1_MISMATCH"
        );
        require(
            w2.tp==4 && w2.fp==3 && w2.fn==2 && w2.tn==3,
            "W2_MISMATCH"
        );

        int flipAll=0,flipAudited=0,nearAudited=0;
        for (CaseRow row:rows) {
            if (!row.applicable()) continue;
            boolean changed = predict(true,row.score(),70)
                != predict(true,row.score(),80);
            if (changed) {
                flipAll++;
                if (audits.containsKey(row.id())) flipAudited++;
            }
            if (audits.containsKey(row.id())
                    && Math.abs(row.score()-75)<=2) {
                nearAudited++;
            }
        }
        System.out.println(
            "flipsAll=" + flipAll
            + " flipsAudited=" + flipAudited
            + " nearAudited=" + nearAudited
        );
        require(
            flipAll==12 && flipAudited==10 && nearAudited==6,
            "THRESHOLD_SENSITIVITY_MISMATCH"
        );

        System.out.println(
            "RULE_TESTS_PASS_BUT_BUSINESS_ERRORS_REMAIN"
        );
    }
}
~~~

### 14.1. Đọc output Java đúng ngữ nghĩa

- **`GOLDEN=14 mismatches=[]`**: hàm `predict` khớp 14 trường hợp kỳ vọng theo rule contract.
- Threshold70: **TP11 FP8 FN1 TN4**, loss(8,1)=16.
- Threshold75: **TP8 FP5 FN4 TN7**, loss(8,1)=37.
- Threshold80: **TP6 FP3 FN6 TN9**, loss(8,1)=51.
- Có **4 PENDING_TRUTH** và **2 NOT_APPLICABLE** ở mọi threshold; chúng không vào TP/FP/FN/TN.
- Flips giữa 70 và80: **12/28 in-scope**, trong đó **10/24 audited**.
- Vùng ±2 của threshold75: **6/24 audited**.
- `require` kiểm tra nhất quán của **fixture giả định**, không phải độ chính xác của risk model trong production.

**Giới hạn Java:** Không đọc evidence thực, không xác minh reviewer independence, không tính khoảng tin cậy hoặc sampling weights, không xử lý retry/CDC, không phát sự kiện Kafka hoặc transaction sink. Khi triển khai thực tế cần **source snapshot, scored model version, audit authority, quality gate và lineage**.

## 15. Bộ kiểm thử ngưỡng nên bao phủ điều gì?

### 15.1. Test các ranh giới và trạng thái không xác định

| Test class | Ví dụ | Expected |
| --- | --- | --- |
| **Bên dưới ngưỡng** | score=74, threshold=75 | NO_FLAG |
| **Bằng ngưỡng** | score=75, threshold=75 | FLAG |
| **Vượt ngưỡng** | score=76, threshold=75 | FLAG |
| **Biên score thấp** | score=0 | NO_FLAG nếu trong scope |
| **Biên score cao** | score=100 | FLAG với threshold≤100 |
| **Ngoài scope** | applicable=false, score=96 | NOT_APPLICABLE |
| **Scope không biết** | applicable=NULL | UNKNOWN_SCOPE |
| **Thiếu score** | score=NULL | UNKNOWN_SCORE |
| **Score ngoài miền** | score=101 | INVALID_SCORE |
| **Threshold NULL** | threshold=NULL | INVALID_POLICY |
| **Threshold ngoài miền** | threshold=-1 | INVALID_POLICY |
| **Idempotent replay** | cùng input/snapshot/version | Cùng prediction và không nhân side effect |
| **New scoring version** | score thay đổi theo model | So riêng version, không tự so ngang |
| **Policy change** | 70→80 trên cùng cohort | Chỉ đổi records trong vùng nhạy |
| **Out-of-scope high score** | score=90, N/A | Không tính FP/TP |

### 15.2. Metamorphic và property-based tests

Một số thuộc tính có thể kiểm tra không cần ground truth:

**Monotonicity theo score:** Khi scope=true, threshold cố định và score tăng, quyết định chỉ có thể chuyển `NO_FLAG→FLAG`, không chuyển ngược.

**Monotonicity theo threshold:** Khi scope=true, score cố định và threshold tăng, quyết định chỉ có thể chuyển `FLAG→NO_FLAG`, không chuyển ngược.

**Inclusivity:** Nếu score=threshold, phải FLAG. Thay `>=` thành `>` sẽ bị golden G02/G07/G08 bắt.

**N/A invariance:** Với applicable=false, đổi score từ 0 tới100 vẫn NOT_APPLICABLE theo v1.

**Label independence:** Đổi nhãn audit BAD↔GOOD không được làm `prediction` thay đổi; chỉ `evidence_class` thay đổi. Nếu label có ảnh hưởng tới prediction, có thể đã **data leakage**.

**Conservation:** TP+FP+FN+TN+PENDING+N/A+UNKNOWN_PREDICTION phải bằng số applicable/out-of-scope cases của snapshot tương ứng, không mất row.

**Determinism:** Cùng rule version, score inputs và threshold tạo cùng prediction khi replay. Nếu score là rolling/streaming state, cần cố định as-of và source/reference versions.

**Cross-language parity:** SQL và Java phải đưa ra cùng prediction, có cùng NULL/unknown semantics và quy ước inclusive boundary.

**Không dùng metamorphic tests làm thay thế ground truth**: thuật toán có thể monotonic nhưng vẫn tạo rất nhiều FP/FN do score chưa phân biệt tốt BAD và GOOD.

### 15.3. Mutation tests có giá trị

| Sai sót cố ý | Golden hoặc invariant bắt |
| --- | --- |
| Đổi `>=` thành `>` | G02, G07, G08 |
| Bỏ applicability check | G06 và N/A high score W115/W215 |
| Dùng `COALESCE(score,0)` | G11 |
| Ngầm chấp nhận threshold NULL | G12 |
| Ngầm clamp score101 thành100 | G13 |
| Bỏ kiểm tra threshold âm | G14 |
| Coi PENDING là GOOD/TN | Invariant confusion, pending=4 |
| Gộp cùng 30 records ở 3 thresholds thành 90 observations | Conservation per policy, business grain |
| Đổi positive class ngầm | Expected FP/FN IDs và checked confusion |
| Tính FPR bằng FP/total alerts | Golden metric denominator tests |
| Tự chọn threshold theo accuracy | Ba candidates accuracy bằng nhau nhưng costs khác |

Một suite đủ tốt phải bắt **lỗi code**, nhưng còn phải có kiểm thử chất lượng **nguồn score, truth, version và population**.

## 16. Quality gate: chính sách điều hành khác với metric

### 16.1. Những điều kiện nên BLOCK ngay

- Score computation không chạy, input critical mất hoặc unknown vượt policy.
- Source snapshot/manifest thiếu, không xác minh được tập record cần chấm.
- Same logical key có conflicting payload/version, dẫn đến nhầm label hoặc nhân output.
- Rule version hoặc threshold thiếu approval và effective time.
- Chính sách có yêu cầu **FNR/FPR tối đa**, nhưng không candidate nào đạt trên dữ liệu validation đáng tin.
- Trường critical vi phạm hard rule (ví dụ cross-tenant FK, thiếu khóa, số tiền âm theo domain), bất kể score.
- Kết quả evaluation chứa duplicate audit IDs hoặc nhãn conflict chưa được giải quyết.
- Không bảo toàn phân nhánh `FLAG/NO_FLAG/UNKNOWN/N/A` theo unique event grain.

### 16.2. Khi nào HOLD thay vì tự động quyết định?

| Trường hợp | Gate thích hợp |
| --- | --- |
| Chỉ có score nhưng chưa có truth cho các case cần đánh giá | **HOLD_EVALUATION_EVIDENCE** cho kết luận FP/FN. |
| Threshold có FP thấp nhưng FN vượt tolerance | **HOLD_THRESHOLD_POLICY**. |
| Nhãn chỉ thu từ alerts, thiếu non-alert audit | **HOLD_RECALL_ESTIMATE**. |
| Drift được báo nhưng cỡ mẫu quá nhỏ | **WATCH / INSUFFICIENT_SAMPLE**, chưa khẳng định nguyên nhân. |
| Candidate tốt trên tuning nhưng chưa có temporal holdout | **HOLD_RELEASE_VALIDATION**. |
| Source thiếu manifest | **HOLD_SOURCE_COMPLETENESS**. |
| Quarantine còn bản ghi critical chưa giải quyết | **HOLD_DATA_PUBLICATION** hoặc BLOCK theo policy. |

**Báo cáo ngưỡng không đạt không nên bị sửa thành PASS bằng cách đổi mẫu số hoặc loại các cases khó ra khỏi audit sample.** Cần owner xem xét thay đổi tín hiệu, rule hoặc acceptance criteria.

### 16.3. Một gate quyết định theo chi phí và ràng buộc

Ví dụ policy giả định:

~~~text
threshold_policy=R-RISK-001:v1
candidate_thresholds=[70,75,80]
positive_truth=BAD
positive_prediction=FLAG
min_audited_BAD=6
min_audited_GOOD=6
max_FNR=20%
max_FPR=40%
cost_FN=8_units
cost_FP=1_unit
ground_truth_policy=audit-v1
decision=HOLD_THRESHOLD_POLICY
reason=NO_CANDIDATE_MEETS_BOTH_FNR_AND_FPR_LIMITS
fallback=DO_NOT_AUTOPUBLISH_WITH_UNVALIDATED_THRESHOLD
next_action=improve_signals_and_collect_independent_holdout
~~~

Dòng trên là **một chính sách minh họa**, không phải giá trị ngưỡng phù hợp mọi hệ thống. Khi áp vào production, ngưỡng tối thiểu về sample size phải có cơ sở thống kê, chi phí và risk appetite do owner duyệt, cùng chiến lược rollback.

## 17. Quan sát và giám sát trong pipeline

Một dashboard DATA_QUALITY nên tách **quy tắc đã được kiểm thử**, **dự đoán trên dữ liệu hiện có** và **chất lượng so với truth đã kiểm toán**.

| Metric | Công thức/scope | Cần tránh |
| --- | --- | --- |
| `threshold_golden_match_rate` | Matched golden / all expected golden | Không gọi là precision. |
| `in_scope_case_count` | Cases rule áp dụng | Không cộng out-of-scope. |
| `valid_score_coverage` | In-scope valid score / in-scope | Thiếu score không thành NO_FLAG. |
| `flag_rate` | FLAG / in-scope scored | Không gọi là tỷ lệ lỗi thật. |
| `pending_truth_count` | In-scope chưa có nhãn thẩm quyền | Không biến thành TN. |
| `audit_coverage` | Labeled / in-scope | Không nhầm với representative sampling. |
| `TP/FP/FN/TN` | Chỉ audited BAD/GOOD và valid predictions | Không đếm alerts chưa review như TP. |
| `precision/recall` | TP/(TP+FP); TP/(TP+FN) | Denominator chính xác. |
| `FPR/FNR` | FP/(FP+TN); FN/(TP+FN) | Không gọi FP/alerts là FPR. |
| `critical_FN_count` | BAD critical missed | Không ẩn trong average. |
| `near_threshold_share` | Scores trong vùng đã định nghĩa | Phải nêu ±width và population. |
| `threshold_flip_rate` | Decisions đổi theo candidates | Tách audited và all in-scope. |
| `false_alert_cost` | FP×cost, khi cost đã duyệt | Không coi chi phí giả định là tiền thật. |
| `temporal_metric_delta` | So cùng threshold/version qua periods | Xét intervals, sample size, composition. |
| `score_distribution_drift` | So quantiles/PSI/KS phù hợp | Drift ≠ lỗi chắc chắn. |
| `truth_prevalence` | BAD/labeled trong audit sample | Mẫu cân bằng không phản ánh production. |
| `reviewer_disagreement` | Bất đồng nhãn, evidence pending | Label quality là điều kiện. |
| `rule_execution_lag` | As-of tới lúc chấm xong | Kịp thời riêng với accuracy. |
| `quarantine_backlog_age` | Tuổi alerts/chờ sửa | Tác động vận hành. |
| `source_manifest_coverage` | Received/source expected khi finalized | Không suy expected từ received. |
| `policy_revision_count` | Các phiên bản threshold/scoring | Phân biệt policy drift/data drift. |

### 17.1. Một alert giàu bằng chứng

~~~text
DATA_QUALITY / THRESHOLD_EVALUATION
dataset=quality_risk_demo
source_snapshot=fixture-2026-12
as_of=2026-12-10T09:00:00+07:00
rule_id=R-RISK-001
rule_version=v1
audit_version=audit-v1
threshold=75
positive_truth=BAD
positive_prediction=FLAG
observed_source_cases=30
in_scope=28
audited=24
pending_truth=4
out_of_scope=2
TP=8
FP=5
FN=4
TN=7
precision=61.54%
recall=66.67%
FPR=41.67%
FNR=33.33%
accuracy=62.50%
near_threshold_plus_minus_2=6/24
flip_70_vs_80_audited=10/24
constraint_FNR_max=20%
constraint_FPR_max=40%
gate=HOLD_THRESHOLD_POLICY
reason=BOTH_CONSTRAINTS_NOT_MET_AT_75
next_action=review_FN_cases_and_FP_cost_then_validate_new_candidate
~~~

Không đưa PII, payload nhạy cảm, giá trị hợp đồng riêng tư hoặc evidence files chưa kiểm soát quyền vào metric labels công khai.

### 17.2. Theo dõi xác nhận sau khi công bố một threshold

Nếu threshold đã được phê duyệt trong một trường hợp khác:

1. Theo dõi số record in-scope theo source, tenant, ngày và version.
2. Theo dõi số alert review theo SLA và reviewer capacity.
3. Audit **random non-alerts** để có cơ hội phát hiện FN.
4. Audit alerts để tìm false alarms và reviewer agreement.
5. So score histogram, percentile, missing-feature-rate và drift.
6. Chụp snapshot trước/sau thay model hoặc threshold.
7. Khi trend thay đổi, xác định đó là **data drift, concept drift, label drift, selection bias hay pipeline defect**.
8. Chạy shadow candidate mới; không âm thầm đổi threshold production.
9. Ghi kết quả và correction version khi có false alarms được minh oan hoặc FN được bổ sung.
10. Escalate ngay critical FN dù trung bình FNR có vẻ trong tolerance.

## 18. Quy trình incident cho báo sai, bỏ sót và ngưỡng dao động

### 18.1. Khi báo sai tăng mạnh

- Xác định `rule_version, scoring_model_version, threshold`, source snapshot/as-of.
- Chứng thực các alert có thật sự `GOOD` theo authority, hay reviewer đang dùng hợp đồng cũ.
- So phân bố score, NULL features, source schema, mapping currency và timezone.
- Kiểm tra loại sự kiện ngoại lệ hợp lệ: promotion, source migration, expected spikes, seasonal campaigns.
- Đo FP theo tenant/source/channel và severity, không chỉ toàn luồng.
- Phân biệt score bug, drift và đặc tả rule thiếu exception.
- Không tự xóa alerts khỏi audit chỉ để precision trông đẹp.
- Đề xuất sửa feature/rule hoặc threshold; bổ sung golden/regression cases.
- Shadow trên holdout, review tác động FN trước khi giảm alert workload.

### 18.2. Khi bỏ sót một record lỗi critical

- Đối chiếu nhãn BAD theo source có thẩm quyền và thời điểm hiệu lực.
- Truy lại features và các bước tính score của record.
- Kiểm tra source data loss, NULL imputation, format conversion và temporal join.
- Kiểm tra threshold đúng version, inclusive boundary và authorization scope.
- So với hard rules: lỗi đã biết có nên bị BLOCK bất kể điểm risk không?
- Lấy mẫu các NO_FLAG cùng pattern để tìm FN chưa phát hiện.
- Xác định downstream đã sử dụng/sao chép data chưa; đánh giá blast radius.
- Quarantine/repair, publish correction theo version và SLA.
- Thêm regression case để không bỏ sót pattern tương tự.
- Không chỉ hạ threshold 1 điểm nếu score không phân biệt được GOOD/BAD.

### 18.3. Khi alert bật/tắt liên tục gần ngưỡng

Giả sử cùng source key được cập nhật score:

~~~text
as_of=10:00  score=74  -> NO_FLAG
as_of=10:01  score=76  -> FLAG
as_of=10:02  score=74  -> NO_FLAG
as_of=10:03  score=76  -> FLAG
~~~

Một rule không có state có thể phát **hai alerts** và hai lần đóng cảnh báo trong ba phút. Các lựa chọn:

- Tách **decision per record** khỏi **notification policy**.
- Dùng *debounce* hoặc yêu cầu vi phạm liên tiếp N windows **chỉ khi có lý do nghiệp vụ**.
- Dùng **hysteresis**: bắt đầu cảnh báo ở score≥80, chỉ kết thúc khi score<70.
- Thiết kế idempotency key theo `(source_key,rule_version,incident_episode)`.
- Ghi trạng thái trước, timestamp, watermark/late events và correction.
- Kiểm thử **event order, replay, duplicate deliveries, state TTL, restart**, không chỉ case đơn lẻ.
- Với lỗi critical đã xác minh, không trì hoãn BLOCK chỉ vì debounce/hysteresis dành cho cảnh báo drift.

**Không dùng confusion matrix tĩnh của threshold75 để tuyên bố hysteresis policy đã được kiểm thử.** Hysteresis phụ thuộc chuỗi thời gian và state, cần test riêng.

### 18.4. Quy trình báo cáo sau sự cố

Sau khi xử lý, báo:

- Original decision, truth evidence và outcome FP/FN.
- Threshold/rule/source/model versions đã áp dụng.
- Mẫu số trước/sau remediation; labels nào mới được bổ sung.
- Số cases, consumer decisions và khoản tổn thất thực sự được xác minh.
- Data-quality correction, late resolution và source manifest.
- Golden tests thêm mới, shadow/holdout metrics và rollback decision.
- Owner, deadline, approver và audit trail.

**Không sửa lịch sử FP thành TP bằng cách thay nhãn thiếu evidence**, cũng không xóa một FN khỏi báo cáo khi đã repair. Có thể công bố **revised adjudication** có reason và version khi tìm thấy bằng chứng mới.

## 19. Những lỗi phân tích thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Gọi mọi FLAG là BAD | FP bị biến mất khỏi báo cáo. | Truth BAD/GOOD độc lập. |
| Gọi mọi NO_FLAG là GOOD | FN bị che, recall giả. | Kiểm toán non-alerts. |
| Nhãn từ cùng score | Data leakage/circular validation. | Reviewer/evidence độc lập. |
| Chỉ gán nhãn alerts | Không đủ cơ sở tính FN/recall. | Sampling có cả NO_FLAG. |
| Lấy `FP/(TP+FP)` gọi là FPR | Sai mẫu số. | FPR=FP/(FP+TN). |
| Dùng accuracy duy nhất | Bỏ qua chi phí và class imbalance. | Recall/FPR/cost + hard gates. |
| Gộp PENDING thành TN | Đánh giá tốt giả. | PENDING_TRUTH riêng. |
| Bỏ out-of-scope high scores rồi vẫn tính FP trên tất cả | Metric không đúng population. | Applicability trước prediction. |
| Precision không kiểm base rate | Metric không chuyển được sang production. | Prevalence, sampling weights, validation. |
| Tuning và report trên cùng labels | Overfitting, optimistic bias. | Holdout/shadow. |
| So threshold giữa model versions | Điểm không cùng thang đo. | Freeze scoring version hoặc calibration. |
| So W1/W2 với threshold khác nhau | Nhầm policy drift với data drift. | Tính paired shadow trên cùng snapshot. |
| Dùng threshold tĩnh để test hysteresis | Bỏ lỗi state/notification replay. | Sequence tests. |
| Chỉ báo % không n | Nhóm nhỏ gây ảo tưởng chắc chắn. | Numerator, denominator, uncertainty. |
| Thấy FPR cao rồi xóa alerts | Mất evidence và che lỗi logic. | Review mẫu có authority. |
| Hạ threshold để xử lý critical FN | Có thể tạo nhiều FP nhưng vẫn bỏ sót lỗi khác. | Hard rules và tín hiệu mới. |
| Coi UNKNOWN_SCORE là NO_FLAG | Nhiều lỗi do thiếu feature không được phát hiện. | HOLD/unknown channel. |
| Điểm score=threshold nhưng dùng `>` | Boundary bug. | Golden tests ngưỡng inclusive. |
| Cộng confusion qua ba thresholds | Đếm một case nhiều lần. | Grain `(case,policy_version)`. |
| Không lưu model/rule snapshot | Không tái lập được kết quả. | Versioning, lineage, audit. |

## 20. Bài tập thực hành

Chạy theo thứ tự các bảng và view đã trình bày: `scored_cases`, `independent_audits`, `candidate_thresholds`, `threshold_goldens`, `threshold_inputs`, `threshold_decisions`, `threshold_evaluations`, `confusion_by_period` và `threshold_metrics`.

1. **Định nghĩa:** giải thích khác nhau giữa prediction FLAG và ground truth BAD.
2. **Positive class:** nếu positive=BAD, mô tả TP, FP, FN, TN với ví dụ đơn hàng.
3. **Case FP:** vì sao W105 score85 là FP ở threshold75?
4. **Case FN:** vì sao W104 score73 là FN ở threshold75?
5. **Test vs evaluation:** G02 score75 có expected FLAG; đây có phải bằng chứng record thật BAD không?
6. **Boundary:** tại score=threshold=75, toán tử là `>=` hay `>`?
7. **N/A:** W115 score96 vì sao không phải một alert?
8. **Pending truth:** W113 score75 FLAG nhưng chưa review; tại sao không tính vào TP?
9. **Missing score:** hàm predict phải trả gì khi applicable=true, score=NULL?
10. **Invalid policy:** ngưỡng -1 có được tự sửa thành 0 và chạy không?
11. **Source counts:** kiểm tra mỗi kỳ có 15 rows, 14 in-scope, 1 out-of-scope.
12. **Audit coverage:** tính 24/28 và giải thích vì sao chưa chứng minh tính đại diện.
13. **Confusion W1:** tại 75, tính TP4 FP2 FN2 TN4.
14. **Confusion W2:** tại 75, tính TP4 FP3 FN2 TN3.
15. **Gộp hai kỳ:** tại 75, vì sao TP8 FP5 FN4 TN7 mà không cộng PENDING?
16. **Precision:** tính 8/(8+5) và diễn giải mẫu số.
17. **Recall/FNR:** tính 8/12 và 4/12; ý nghĩa với khả năng bỏ sót.
18. **FPR/specificity:** tính 5/12 và 7/12, so `1-precision`.
19. **Accuracy:** chứng minh accuracy ba ngưỡng đều 15/24=62,5%.
20. **Cost A:** tính loss với FN cost8, FP cost1 cho thresholds70/75/80.
21. **Cost B:** tính loss với FN cost1, FP cost4 cho ba candidates.
22. **Constraint:** kiểm tra FNR≤20% và FPR≤40%; ngưỡng nào đạt cả hai?
23. **FN IDs:** liệt kê tất cả FN tại threshold75 và kiểm tra source/reference evidence cần thêm.
24. **FP IDs:** liệt kê tất cả FP tại threshold75 và giả định root cause hợp lệ có thể gây báo sai.
25. **Threshold sensitivity:** vì sao chỉ score trong `[70,80)` đổi prediction từ threshold70 sang80?
26. **Flip rate:** phân biệt 10/24 audited và 12/28 in-scope.
27. **Near boundary:** tính 6/24 audited trong ±2 điểm quanh 75.
28. **Threshold tradeoff:** vì sao tăng threshold từ70 lên80 giảm FP nhưng tăng FN?
29. **Temporal stability:** tại threshold75, vì sao FPR W1=33,33% và W2=50% chưa đủ chứng minh drift?
30. **Tenant stratification:** tính TP/FP/FN/TN tenant A/B tại threshold75.
31. **Composition:** nếu tỷ trọng tenant A tăng, tại sao global alert rate có thể thay đổi dù per-tenant rule không đổi?
32. **Prevalence:** giải thích vì sao precision đo trên mẫu BAD=50% không thể dùng nguyên cho production BAD hiếm.
33. **Holdout:** chia tuning/validation/temporal holdout để chọn threshold và đánh giá generalization.
34. **Calibration:** risk score80 có chắc xác suất BAD80% không? Cần kiểm tra gì?
35. **Golden cases:** chạy 14 golden tests trên SQL và Java; có bao nhiêu mismatches?
36. **Mutation test:** thay `>=` thành `>`, những golden IDs nào bắt lỗi?
37. **Property test:** tăng score trong cùng scope/threshold có được làm FLAG thành NO_FLAG không?
38. **Missing truth:** nếu reviewer không có bằng chứng, có nên gán GOOD để bảng metric không bị NULL?
39. **Reviewer bias:** khi chỉ review FLAG, những chỉ số nào có thể và không thể ước lượng đáng tin?
40. **Six dimensions:** cho ví dụ một record không FLAG nhưng vẫn vi phạm uniqueness hoặc referential integrity.
41. **Hysteresis:** thiết kế test sequence score 74→76→74→76 và so với policy enter80/exit70.
42. **CI vs runtime:** phân biệt golden rule test gate và quality threshold acceptance gate.
43. **Critical FN:** vì sao W108 score69 cần rule bổ sung thay vì chỉ hạ ngưỡng tùy tiện?
44. **Source coverage:** nếu source manifest expected1000 nhưng chỉ chấm 700 rows, confusion matrix đẹp có cho phép publish không?
45. **Incident:** khi FP tăng sau rollout model v2, liệt kê evidence và phiên bản cần giữ.
46. **Monitoring:** xây dashboard gồm flag rate, audit coverage, precision/recall/FPR/FNR, near-threshold, policy drift và quarantine SLA.
47. **Business approval:** đề xuất nội dung quyết định threshold khi không candidate nào đạt cả hai ràng buộc.
48. **Kết luận cuối:** viết báo cáo phân biệt “code so sánh ngưỡng đã test đúng”, “FP/FN trên sample”, “chưa đủ bằng chứng generalization” và “publication gate hiện tại”.

### Đáp án kiểm tra nhanh

- **Population:** 30 cases, 28 in-scope, 2 N/A, 24 audited BAD/GOOD, 4 PENDING. `AuditCoverage=24/28≈85,71%`.
- **Goldens:** 14 test cases, **14 matched / 0 mismatched** với rule inclusive `score>=threshold`; **không** có nghĩa FP=FN=0.
- **Threshold70:** **TP11 FP8 FN1 TN4**, precision **57,89%**, recall **91,67%**, FPR **66,67%**, FNR **8,33%**.
- **Threshold75:** **TP8 FP5 FN4 TN7**, precision **61,54%**, recall **66,67%**, FPR **41,67%**, FNR **33,33%**.
- **Threshold80:** **TP6 FP3 FN6 TN9**, precision **66,67%**, recall **50%**, FPR **25%**, FNR **50%**.
- **Accuracy cả ba ngưỡng:** `15/24=62,50%`; không thể chọn ngưỡng chỉ từ accuracy.
- **Cost FN=8, FP=1:** threshold 70→**16**, 75→**37**, 80→**51**.
- **Cost FN=1, FP=4:** threshold 70→**33**, 75→**24**, 80→**18**.
- **Ràng buộc FNR≤20% và FPR≤40%:** **không candidate nào đạt cả hai**; gate **HOLD_THRESHOLD_POLICY**.
- **W1 ở 75:** TP4 FP2 FN2 TN4; **W2 ở 75:** TP4 FP3 FN2 TN3.
- **Theo tenant ở 75:** A: TP6 FP3 FN2 TN1; B: TP2 FP2 FN2 TN6.
- **FP IDs ở 75:** W105, W109, W205, W206, W209. **FN IDs:** W104, W108, W204, W208.
- **12/28 in-scope** đổi prediction khi đi từ70 lên80; trong số đó **10/24 audited**. Vùng ±2 quanh75 có **6/24 audited**.
- **UNKNOWN/N/A** không tạo TP/FP/FN/TN. Precision/recall không suy được trên nhóm chưa có truth.
- **Mẫu audit cân bằng BAD/GOOD** chỉ để luyện tập; cần sampling/holdout/uncertainty trước khi áp ngưỡng cho production.
- **Critical rule và source completeness** vẫn được kiểm tra độc lập; score thấp không là giấy phép cho dữ liệu sai đi qua.

## Ghi nhớ

**Kiểm thử báo sai và bỏ sót đòi hỏi ground truth độc lập, xác định lớp positive và mẫu số chính xác.** Một ngưỡng có thể được cài đặt đúng hoàn toàn theo golden tests mà vẫn gây nhiều FP/FN trên dữ liệu thực. **Tính ổn định** không chỉ là accuracy ít thay đổi: cần đo **decision flips khi đổi ngưỡng, FP/FN theo kỳ và tenant, sample size, prevalences, score drift, unknown coverage và chi phí tác động**. Với PostgreSQL/Java, dữ liệu có phiên bản, audit sampling có căn cứ, quality gate và correction có bằng chứng, hệ thống DATA_QUALITY mới có thể chọn và vận hành ngưỡng một cách đáng tin cậy.
