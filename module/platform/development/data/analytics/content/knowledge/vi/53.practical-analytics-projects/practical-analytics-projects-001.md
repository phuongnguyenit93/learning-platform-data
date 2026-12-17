# Chuyển một vấn đề kinh doanh thành analysis plan và metric dictionary

## Mục tiêu học tập

Trong chương **Dự án thực hành** của module **DATA_ANALYTICS**, analyst cần biến một vấn đề kinh doanh còn mơ hồ thành kế hoạch phân tích có thể thực hiện, kiểm tra và dùng để ra quyết định. Một analysis plan tốt xác định câu hỏi, phạm vi, dữ liệu, phương pháp, đầu ra, người chịu trách nhiệm và giới hạn suy luận trước khi truy vấn sâu.

Câu hỏi trọng tâm của bài:

> **Làm thế nào chuyển một vấn đề kinh doanh thành analysis plan và metric dictionary đủ rõ để các bên hiểu cùng một câu hỏi, tính cùng một chỉ số và biết kết quả sẽ hỗ trợ quyết định nào?**

Sau bài, người học có thể:

1. Làm rõ business problem, decision owner, lựa chọn và deadline.
2. Chuyển vấn đề thành primary question, supporting questions và hypotheses.
3. Xác định population, unit of analysis, grain, time anchor và outcome window.
4. Lập metric dictionary gồm numerator, denominator, filters, exclusions và caveats.
5. Xác định nguồn dữ liệu, field, join keys, lineage và owner.
6. Thiết kế data quality checks và tiêu chí chấp nhận.
7. Chọn descriptive, diagnostic, predictive hoặc causal methods phù hợp.
8. Lập kế hoạch phân tích theo giai đoạn, deliverables và timeline.
9. Viết SQL/Python/R để kiểm tra metric contract trên fixture.
10. Phân biệt kết quả mô tả với bằng chứng nhân quả.
11. Trình bày recommendation, uncertainty, guardrails và điều kiện rollout.
12. Hoàn thành **24 bài tập có đáp án** để luyện xây dựng một project analysis plan.

> **Toàn bộ tên bảng, số liệu và tình huống trong bài là giả lập cho mục đích học tập**, không đại diện dữ liệu hay hiệu suất thực tế của Rental App. Ví dụ tập trung vào tỷ lệ hoàn tất thanh toán ở checkout; các bảng và giả định được nêu đầy đủ để người học có thể tự đối chiếu. SPECIAL_NOTE được truyền rỗng; không có ràng buộc bổ sung riêng cho bài này.

## 1. Vì sao cần analysis plan và metric dictionary?

Một yêu cầu như “payment success đang giảm, hãy phân tích giúp” chưa đủ để bắt đầu truy vấn. Hai analyst có thể hiểu khác nhau:

- Người thứ nhất tính số payment attempts thành công chia cho tổng attempts.
- Người thứ hai tính số checkout có ít nhất một payment capture chia cho số checkout có ít nhất một attempt.
- Người thứ ba tính số paid bookings chia cho eligible checkouts.
- Người thứ tư loại các giao dịch pending hoặc retry theo quy tắc riêng.

Cả bốn con số có thể được tính đúng theo cách định nghĩa của từng người, nhưng không trả lời cùng một câu hỏi.

**Analysis plan** ghi rõ cách biến vấn đề thành một cuộc phân tích có phạm vi và phương pháp. **Metric dictionary** định nghĩa các chỉ số được dùng trong plan, để người tạo dữ liệu, analyst, reviewer và người đọc báo cáo hiểu cùng một khái niệm.

### 1.1. Analysis plan trả lời những gì?

- Vấn đề kinh doanh là gì và quyết định nào đang chờ?
- Ai là decision owner?
- Câu hỏi phân tích chính và các câu hỏi phụ là gì?
- Population, unit of analysis và thời gian nào thuộc phạm vi?
- Cần dữ liệu nào, từ nguồn nào và ở grain nào?
- Metric nào là primary, secondary và guardrail?
- Phương pháp nào trả lời được câu hỏi?
- Những giả định và giới hạn nào có thể làm kết luận sai?
- Deliverable, deadline, reviewer và tiêu chí hoàn thành là gì?

### 1.2. Metric dictionary trả lời những gì?

Với mỗi metric, cần biết:

- Tên và mục đích.
- Định nghĩa nghiệp vụ.
- Numerator và denominator.
- Unit/grain.
- Population và eligibility.
- Time anchor, window, timezone và as-of.
- Filters, exclusions và treatment của missing/unknown.
- Nguồn và field được sử dụng.
- Cách aggregation.
- Owner, version, refresh và caveats.

Một tên metric như `payment_success_rate` không đủ. Cần biết đó là success trên payment attempts, checkout sessions hay booking IDs.

## 2. Worked project: tỷ lệ thanh toán ở checkout giảm

### 2.1. Business context giả lập

Nhóm vận hành nhận thấy tỷ lệ checkout có thanh toán thành công giảm qua bốn tuần. Product và Payments cần quyết định nên:

- Điều tra payment provider trước.
- Ưu tiên cải thiện checkout UX.
- Kiểm tra thay đổi app/platform hoặc instrumentation.
- Chạy thử phương án fallback provider.
- Tiếp tục quan sát nếu chưa đủ bằng chứng.

Mục tiêu của analyst không phải chỉ tạo chart payment success. Analyst phải giúp decision owner biết **sự suy giảm nằm ở bước nào, nhóm nào bị ảnh hưởng, nguyên nhân nào có bằng chứng hỗ trợ và hành động nào cần kiểm chứng tiếp**.

### 2.2. Fixture tổng hợp theo tuần

| Cohort week | Eligible checkouts | Checkouts with valid payment attempt | Paid checkouts within 24h | Paid bookings cancelled within 30d |
| --- | ---: | ---: | ---: | ---: |
| 2026-W18 | 10.000 | 8.000 | 7.200 | 360 |
| 2026-W19 | 10.500 | 8.400 | 7.140 | 428 |
| 2026-W20 | 10.250 | 8.200 | 6.724 | 470 |
| 2026-W21 | 10.625 | 8.500 | 6.800 | 544 |

Giả định của fixture:

- Mỗi checkout có một `checkout_id` duy nhất.
- Mỗi eligible checkout được tính một lần trong cohort tuần.
- Một checkout có thể có nhiều payment attempts/retries.
- `Checkouts with valid payment attempt` là số `checkout_id` có ít nhất một valid attempt trong 24 giờ kể từ checkout creation.
- `Paid checkouts within 24h` là số `checkout_id` có ít nhất một successful capture trong cùng cửa sổ 24 giờ.
- Mỗi checkout trong fixture liên kết tối đa một booking ID; mỗi paid checkout tương ứng một paid booking trong các hàng số liệu này. Hệ thống thật cần kiểm tra quan hệ và cardinality này trước khi dùng paid checkout count làm cancellation denominator.
- Cancellation rate dùng booking đã paid và đã đủ 30 ngày theo dõi. Các cohort trong bảng đã mature tại snapshot giả lập **2026-07-01 00:00 UTC**.
- Không cộng các payment attempts thành số checkout; retries không làm tăng denominator hoặc numerator của metric checkout-level.

Đây là một fixture tổng hợp cho ví dụ xu hướng. Nó không phải dữ liệu theo provider, platform hay region; muốn xác định nguyên nhân cần lấy các dimension phù hợp ở bước diagnostic.

### 2.3. Đọc nhanh fixture

Payment success rate theo checkout:

- W18: \(7.200/8.000=90\%\).
- W19: \(7.140/8.400=85\%\).
- W20: \(6.724/8.200=82\%\).
- W21: \(6.800/8.500=80\%\).

Từ W18 tới W21, metric giảm **10 điểm phần trăm**. Tỷ lệ paid checkout trên eligible checkout lần lượt là 72%, 68%, 65,6% và 64%.

Cancellation trong 30 ngày trên paid bookings mature:

- W18: \(360/7.200=5\%\).
- W19: \(428/7.140\approx5,99\%\).
- W20: \(470/6.724\approx6,99\%\).
- W21: \(544/6.800=8\%\).

Gộp bốn tuần bằng ratio of sums: **27.864/33.100 = 84,18%** payment success; **27.864/41.375 = 67,35%** eligible-to-paid; và **1.802/27.864 = 6,47%** cancellation 30d. Không lấy trung bình không trọng số của bốn weekly rates khi denominator khác nhau.

Các số này gợi ý payment completion giảm và cancellation tăng. Chúng chưa cho biết nguyên nhân là provider, platform, user mix, pricing, fraud rule, release hay tracking. Không được kết luận causal từ xu hướng tổng hợp bốn tuần.

## 3. Bắt đầu bằng decision brief

Trước khi lấy dữ liệu chi tiết, viết một decision brief ngắn.

| Thành phần | Nội dung project giả lập |
| --- | --- |
| Business problem | Checkout payment success giảm từ 90% xuống 80% trong bốn cohort tuần |
| Decision | Nên ưu tiên điều tra provider, checkout UX, app/platform hay risk rules? Có nên thử fallback provider? |
| Decision owner | Payments/Product lead |
| Supporting owners | Data Analytics, Payments Engineering, Product, Risk/Operations |
| Deadline | Trước kỳ planning tiếp theo |
| Options | Điều tra provider; sửa UX; kiểm release/instrumentation; thử fallback; tiếp tục đo |
| Primary outcome | Checkout-level payment success rate trong 24h |
| Secondary outcomes | Eligible-to-paid rate, retry rate, time to capture |
| Guardrails | Cancellation 30d, refund, duplicate charge, fraud/loss, support contacts |
| Scope | Eligible checkout cohorts trong giai đoạn được phê duyệt |
| Evidence | Data quality + trend + segment diagnostics; experiment nếu cần xác nhận tác động |
| Known limitations | Fixture tổng hợp; chưa có provider/platform breakdown hoặc causal evidence |

### 3.1. Phân biệt vấn đề, câu hỏi và quyết định

- **Problem:** payment success đang giảm.
- **Analysis question:** tỷ lệ giảm ở bước nào, từ nhóm nào, bắt đầu khi nào và có liên quan đến thay đổi nào?
- **Decision question:** cần ưu tiên hành động nào để khôi phục payment completion mà không làm tăng rủi ro hoặc chi phí?
- **Decision rule:** điều kiện nào đủ để chọn, triển khai hoặc dừng phương án?

Không nhảy thẳng từ “metric giảm” sang “provider A có lỗi”. Đó là giả thuyết cần kiểm chứng.

### 3.2. Primary question và supporting questions

**Primary question**

> Payment success rate ở cấp checkout có thực sự giảm trong các cohort tuần gần đây, mức giảm tập trung ở đâu và bằng chứng hiện có hỗ trợ hành động tiếp theo nào?

**Supporting questions**

1. Sự giảm bắt đầu từ thời điểm nào?
2. Eligible-to-attempt rate có thay đổi hay chỉ success sau attempt?
3. Tỷ lệ theo provider, payment method, platform, app version và region có khác nhau không?
4. Failure code, timeout, latency và retry patterns thay đổi thế nào?
5. Có thay đổi tracking, event schema, routing, risk rules hoặc release trùng thời điểm không?
6. Cancellation/refund/duplicate-charge/support guardrails có thay đổi không?
7. Có cần experiment để ước lượng tác động của fallback routing không?

## 4. Viết hypotheses trước khi phân tích

Hypothesis giúp tổ chức việc kiểm tra; chúng không phải kết luận.

| ID | Hypothesis | Bằng chứng cần xem | Điều có thể bác bỏ |
| --- | --- | --- | --- |
| H1 | Một provider có timeout/decline tăng | Success, timeout, latency theo provider và thời gian | Các provider đều giảm tương tự, failure mix không đổi |
| H2 | Một app release/platform làm payment flow lỗi | Rate theo app version/platform; release timeline; event QA | Không có khác biệt theo version/platform |
| H3 | Payment method/customer mix thay đổi | Volume share và success theo method/segment | Chuẩn hóa mix vẫn giữ nguyên mức giảm |
| H4 | Risk/fraud rules chặn nhiều giao dịch hợp lệ | Decline reason, rule version, review outcomes | Rule/false-decline rates ổn định |
| H5 | Retry/callback hoặc instrumentation thay đổi | Attempt sequences, callback lag, missing events | Ledger/provider reconciliation khớp và event coverage ổn định |
| H6 | User intent hoặc booking mix thay đổi | Eligible-to-attempt, funnel, cohort/segment | Eligible-to-attempt ổn định và phần giảm chỉ sau payment attempt |

### 4.1. Hypothesis matrix

Với mỗi hypothesis, ghi:

- Prior evidence.
- Data needed.
- Analysis/test.
- Expected pattern nếu đúng.
- Pattern nếu sai.
- Owner.
- Priority.
- Decision impact.

Ưu tiên theo mức độ có thể giải thích sự thay đổi, khả năng kiểm tra, chi phí kiểm tra và hậu quả nếu bỏ sót. Không chọn hypothesis chỉ vì nó tạo câu chuyện hấp dẫn.


## 5. Xác định phạm vi và đơn vị phân tích

Trước khi viết metric, xác định population và grain. Nếu các bên không đồng ý về population, cùng một công thức vẫn tạo ra những kết quả khác nhau.

### 5.1. Population và eligibility

Trong project giả lập:

- **Population:** checkout sessions được tạo trong khoảng thời gian phân tích và thỏa điều kiện eligibility đã được Product/Payments xác nhận.
- **Eligible:** checkout không phải test/internal/bot, không bị loại theo rule đã định nghĩa, có currency và payment flow được hỗ trợ.
- **Cohort anchor:** thời điểm checkout được tạo.
- **Payment outcome window:** 24 giờ kể từ checkout creation.
- **Cancellation follow-up:** 30 ngày kể từ thời điểm paid.
- **As-of:** 2026-07-01 00:00 UTC cho fixture.
- **Timezone:** lưu timestamp nguồn ở UTC; hiển thị cohort theo timezone nghiệp vụ được thống nhất.

Không loại checkout thất bại khỏi denominator chỉ vì chúng không tạo booking. Nếu câu hỏi là payment success sau khi bắt đầu attempt, denominator là checkout có valid attempt; nếu câu hỏi là eligible-to-paid conversion, denominator là eligible checkouts. Hai metric khác nhau và cần được báo riêng.

### 5.2. Grain và unit of analysis

| Bảng/metric | Grain | Khóa | Vì sao |
| --- | --- | --- | --- |
| Eligible checkout cohort | Một row/checkout | `checkout_id` | Đếm mỗi checkout một lần |
| Payment attempts | Một row/payment attempt | `attempt_id` | Một checkout có thể retry nhiều lần |
| Payment success rate | Một outcome/checkout | `checkout_id` | Retry không làm một checkout thành nhiều success |
| Booking status | Một row/booking snapshot hoặc event tùy source | `booking_id` + version/as-of | Status có thể thay đổi theo thời gian |
| Cancellation 30d | Một outcome/paid booking | `booking_id` | Đo hậu quả sau paid, không đếm attempt |
| Segment breakdown | Checkout hoặc booking theo metric | Khóa tương ứng | Không đổi unit chỉ vì thêm dimension |

**Nguyên tắc:** aggregate child table về grain parent trước khi join nếu đang tính metric ở parent grain. Payment attempts raw không được nối trực tiếp rồi SUM/COUNT booking-level values.

### 5.3. Phân biệt ba denominator quan trọng

1. **Attempt success rate:** successful attempts / valid attempts, grain `attempt_id`.
2. **Checkout payment success rate:** checkouts có ít nhất một capture trong 24h / checkouts có ít nhất một valid attempt, grain `checkout_id`.
3. **Eligible-to-paid conversion:** eligible checkouts có ít nhất một capture trong 24h / eligible checkouts, grain `checkout_id`.

Attempt success rate có thể thay đổi vì retry behavior. Checkout-level rate trả lời liệu một checkout cuối cùng có thanh toán thành công hay không. Eligible-to-paid rate bao gồm cả bước quyết định bắt đầu payment attempt.

## 6. Metric dictionary cho project

Metric dictionary là hợp đồng nghiệp vụ và kỹ thuật. Dưới đây là bản đầu tiên cho project giả lập; owner cần xác nhận trước khi đưa vào production.

### 6.1. Core metrics

| Metric name | Role | Numerator | Denominator | Grain | Window |
| --- | --- | --- | --- | --- | --- |
| `eligible_checkout_count` | Population/control | Distinct eligible `checkout_id` | — | Checkout | Created in cohort week |
| `payment_attempted_checkout_count` | Funnel | Distinct eligible checkout có ≥1 valid attempt | — | Checkout | Attempt trong 24h |
| `payment_success_rate_24h` | **Primary** | Checkouts có ≥1 captured payment trong 24h | Checkouts có ≥1 valid payment attempt | Checkout | 24h từ checkout creation |
| `eligible_to_paid_rate_24h` | Secondary | Eligible checkouts có ≥1 capture trong 24h | Eligible checkouts | Checkout | 24h |
| `retry_checkout_rate` | Diagnostic | Checkouts có ≥2 valid attempts | Checkouts có ≥1 valid attempt | Checkout | 24h |
| `attempt_success_rate` | Diagnostic | Valid attempts thành công | Tổng valid attempts | Attempt | 24h |
| `median_capture_latency` | Diagnostic | Median seconds từ first valid attempt đến first capture | Successful checkouts | Checkout | Capture trong 24h |
| `cancellation_rate_30d` | Guardrail | Paid bookings cancelled trong 30d | Paid bookings có đủ 30d follow-up | Booking | 30d từ paid time |
| `refund_rate_30d` | Guardrail | Paid bookings có refund trong 30d | Paid bookings mature | Booking | 30d |
| `support_contact_rate_7d` | Guardrail | Eligible checkouts có support contact liên quan trong 7d | Eligible checkouts | Checkout | 7d từ checkout creation |

### 6.2. Định nghĩa chi tiết primary metric

**Tên:** `payment_success_rate_24h`

- **Purpose:** đo tỷ lệ checkout có payment attempt hợp lệ và đạt ít nhất một successful capture trong 24 giờ.
- **Numerator:** số `checkout_id` distinct có ít nhất một attempt được xác nhận captured trong cửa sổ 24 giờ.
- **Denominator:** số `checkout_id` distinct có ít nhất một valid payment attempt trong cùng cửa sổ.
- **Grain:** một outcome/checkout.
- **Population:** eligible checkout thuộc cohort trong phạm vi.
- **Time anchor:** `checkout_created_at`.
- **Window:** [`checkout_created_at`, `checkout_created_at + 24 hours`).
- **Timezone:** UTC trong tính toán.
- **Retries:** nhiều attempts trên một checkout chỉ tạo một numerator/denominator checkout.
- **Exclusions:** test/internal/bot và attempt invalid theo rule được Payments owner duyệt.
- **Missing:** không có attempt không thuộc denominator; không được tự động xem missing callback là payment failure nếu ledger chưa đối soát.
- **As-of:** chỉ dùng cohort đủ 24h và qua ingestion buffer.
- **Caveat:** không đo eligible-to-paid conversion; không chứng minh nguyên nhân giảm.

Công thức:

\[
\text{Payment success rate}_{24h}
=
\frac{\text{Distinct checkouts paid within 24h}}
{\text{Distinct checkouts with a valid attempt within 24h}}.
\]

Không tính trung bình các success rates theo ngày/segment nếu denominator khác nhau. Tính **ratio of sums**:

\[
\frac{\sum \text{paid checkouts}}{\sum \text{attempted checkouts}}.
\]

### 6.3. Guardrail cancellation 30d

**Tên:** `cancellation_rate_30d`

- **Numerator:** distinct paid `booking_id` có cancellation event trong 30 ngày sau `paid_at`.
- **Denominator:** distinct paid `booking_id` đã đủ 30 ngày follow-up tại as-of.
- **Grain:** booking.
- **Window:** [`paid_at`, `paid_at + 30 days`).
- **Maturity:** chỉ đưa booking có `paid_at + 30 days <= as_of` vào denominator.
- **Caveat:** phải phân biệt cancellation với refund, chargeback và reversal; status hiện tại không thay thế event history/as-of.

### 6.4. Dictionary template dùng lại

| Field | Nội dung cần ghi |
| --- | --- |
| `metric_name` | Tên ổn định, duy nhất |
| `business_definition` | Định nghĩa bằng ngôn ngữ nghiệp vụ |
| `purpose` | Quyết định/câu hỏi được hỗ trợ |
| `role` | Primary, secondary, diagnostic hoặc guardrail |
| `numerator` | Entity/event được đếm hoặc giá trị được cộng |
| `denominator` | Population/entity làm mẫu số |
| `unit_of_analysis` | Checkout, booking, account, attempt, session... |
| `grain` | Một row đại diện điều gì |
| `population` | Eligibility và scope |
| `time_anchor` | Mốc bắt đầu cửa sổ |
| `window` | Độ dài và boundary inclusive/exclusive |
| `filters_exclusions` | Rule lọc và loại trừ |
| `null_unknown_policy` | Missing/unknown được xử lý thế nào |
| `source_fields` | Table/field và lineage |
| `aggregation` | SUM, COUNT DISTINCT, ratio of sums, percentile... |
| `timezone_as_of` | Timezone, snapshot và maturity |
| `owner_version` | Business owner, technical owner, version |
| `refresh_sla` | Tần suất và thời gian sẵn sàng |
| `caveats` | Giới hạn diễn giải và known risks |

## 7. Data inventory và source-to-metric mapping

Không truy vấn mọi bảng có tên liên quan đến payment. Trước tiên lập inventory theo metric và hypothesis.

### 7.1. Nguồn dữ liệu cần cho project

| Source (giả lập) | Grain | Fields cần | Dùng cho |
| --- | --- | --- | --- |
| payment_ledger | Một row/financial ledger entry | ledger_entry_id, payment_reference, posted_at, entry_type, amount, currency | Reconcile captures, reversals và refunds |
| `checkout_sessions` | Một row/checkout | `checkout_id`, `created_at`, `eligible_flag`, `platform`, `app_version`, `region_bucket`, `payment_method` | Population, cohort, segments |
| `payment_attempts` | Một row/attempt | `attempt_id`, `checkout_id`, `attempted_at`, `provider`, `status`, `failure_code`, `captured_at`, `is_valid` | Success, retry, failure, latency |
| `bookings` | Một row/booking snapshot hoặc event | `booking_id`, `checkout_id`, `paid_at`, `status`, `cancelled_at`, `refunded_at` | Paid/cancellation/refund outcomes |
| `provider_health` | Một row/provider/time bucket | `provider`, `time_bucket`, `timeout_rate`, `latency_p95`, `incident_flag` | External provider diagnostics |
| `release_calendar` | Một row/release | `platform`, `app_version`, `release_at`, `change_summary` | Release timeline |
| `risk_rule_changes` | Một row/rule version | `rule_version`, `effective_at`, `scope`, `change_type` | Risk-rule hypothesis |
| `support_contacts` | Một row/contact | `contact_id`, `checkout_id` hoặc approved token, `created_at`, `category` | Support guardrail |

Không cần lấy name, email, phone, raw card data, full address hoặc free-text support content cho câu hỏi chính. Nếu investigation cụ thể cần thêm trường, phải ghi mục đích, owner, quyền truy cập và thời hạn riêng.

### 7.2. Data inventory record

Với mỗi nguồn, ghi:

- Business owner và technical owner.
- Source of truth hay derived table.
- Grain, primary key và foreign keys.
- Event time và ingestion/available time.
- Update frequency và freshness SLA.
- Snapshot/history behavior.
- Schema/version changes.
- Known missingness, duplicates và late arrivals.
- Access classification và approved path.
- Downstream consumers và retention.

### 7.3. Join contract

Trước join, viết rõ:

| Parent | Child | Join key | Expected cardinality | Xử lý trước join |
| --- | --- | --- | --- | --- |
| payment_attempts | payment_ledger | payment reference | 1:N hoặc N:1 theo ledger contract | Map capture/refund entries, reconcile amount và currency |
| `checkout_sessions` | `payment_attempts` | `checkout_id` | 1:N | Aggregate attempts về 1 row/checkout |
| `checkout_sessions` | `bookings` | `checkout_id` | 1:0..1 theo fixture | Kiểm tra unique booking/checkout |
| `checkout_sessions` | `support_contacts` | `checkout_id` | 1:N | Aggregate contact flag/count về checkout |
| `payment_attempts` | `provider_health` | provider + time bucket | N:1 hoặc N:N tùy bucket | Chuẩn hóa time bucket, kiểm duplicate |

Không mặc định quan hệ trong fixture là quan hệ production. Kiểm tra uniqueness, unmatched keys và fanout trên source thật trước khi tính metric.


## 8. Analysis plan: các giai đoạn và câu hỏi cần trả lời

Một analysis plan tốt không chỉ liệt kê “làm SQL, làm chart, viết report”. Mỗi giai đoạn phải có câu hỏi, phương pháp, đầu vào, đầu ra và tiêu chí hoàn thành.

| Phase | Câu hỏi | Công việc | Deliverable / exit criteria |
| --- | --- | --- | --- |
| 0. Intake | Quyết định nào đang chờ? | Decision brief, owner, options, deadline, scope | Brief được owner xác nhận |
| 1. Metric validation | Metric có được tính nhất quán? | Review dictionary, reproduce weekly trend, reconcile ledger | Metric contract và QA pass |
| 2. Descriptive trend | Sự giảm bắt đầu khi nào, lớn đến đâu? | Weekly trend, funnel, control chart/intervals | Baseline và change window |
| 3. Diagnostic | Nhóm/bước nào đóng góp vào giảm? | Provider/platform/method/region/version/failure breakdown | Prioritized diagnostic findings |
| 4. Root-cause investigation | Hypothesis nào có bằng chứng? | Timeline, release/rule/incident comparison, log/trace review | Evidence matrix, unresolved questions |
| 5. Causal validation | Hành động nào thực sự cải thiện outcome? | Experiment/holdout hoặc quasi-experimental design | Effect estimate + uncertainty + guardrails |
| 6. Decision | Có nên triển khai, sửa hay tiếp tục test? | Economics, risk, options, thresholds | Recommendation có điều kiện |
| 7. Monitoring | Sau hành động có giữ được kết quả? | Dashboard, alerts, rollback thresholds | Owner, SLA và review cadence |

### 8.1. Phase 0 — Intake và scope

Chốt trước:

- Business question và decision owner.
- Primary metric và guardrails.
- Population, date range và as-of.
- Các platform/payment methods/providers trong scope.
- Những trường hợp bị loại và lý do.
- Data access path, privacy classification và retention.
- Người review metric definition và kết quả.
- Deadline và thời gian cần cho follow-up maturity.

Không nhận deadline mà bỏ qua thời gian outcome cần mature. Cancellation 30d không thể được báo final cho cohort mới quan sát 5 ngày.

### 8.2. Phase 1 — Metric validation

Tái tạo metric độc lập từ nguồn đã được phê duyệt:

1. Đếm distinct eligible checkout IDs.
2. Đếm distinct checkout IDs có valid payment attempt.
3. Đếm distinct checkout IDs có capture trong 24h.
4. Đối soát attempt/ledger/provider callbacks.
5. Kiểm missing/late events và cohort maturity.
6. So sánh với dashboard hiện có và giải thích chênh lệch.

Nếu metric hiện tại sai do instrumentation hoặc query, sửa measurement trước khi điều tra nguyên nhân kinh doanh.

### 8.3. Phase 2 — Descriptive trend

Trình bày ít nhất:

- Eligible checkout volume.
- Attempted checkout volume/rate.
- Payment success rate 24h.
- Eligible-to-paid rate 24h.
- Retry checkout rate.
- Failure/timeout/decline mix.
- Cancellation/refund guardrails.
- Annotation cho release, provider incidents và risk rule changes.

Đánh dấu các cohort chưa đủ maturity là provisional hoặc loại khỏi final view theo rule. Không nối hai định nghĩa metric khác nhau vào cùng một trend line.

### 8.4. Phase 3 — Diagnostic decomposition

Breakdown theo dimensions có lý do:

- Provider và provider routing.
- Payment method.
- Platform, OS major version, app version.
- Region bucket.
- New/returning user nếu cần và được phép.
- Failure code / timeout / issuer decline.
- Hour/day of week nếu có hypothesis về load.

Với mỗi segment, báo numerator, denominator, rate, volume share và missing/unknown share. Một segment có rate thấp nhưng volume rất nhỏ chưa chắc giải thích phần lớn overall decline.

### 8.5. Phase 4 — Root-cause investigation

Ghép timeline của:

- Provider incidents và latency.
- App/backend releases.
- Payment routing changes.
- Risk/fraud rule changes.
- Event schema/instrumentation.
- Payment method availability.
- Pricing, fee hoặc checkout copy changes.
- Data pipeline freshness/backfill.

Một sự kiện xảy ra cùng thời điểm với metric change là clue, không phải bằng chứng causal. Cần kiểm xem exposure thực tế, affected population và cơ chế có khớp nhau không.

### 8.6. Phase 5 — Causal validation

Nếu muốn biết fallback provider có cải thiện payment success, cần xác định counterfactual. Khi có thể, chạy randomized experiment ở unit phù hợp (checkout hoặc account theo thiết kế), có:

- Assignment log bất biến.
- Eligibility và allocation ratio.
- Treatment/control routing.
- Primary metric và guardrails đăng ký trước.
- Outcome windows/maturity.
- Sample size/power và stopping rule.
- Contamination/crossover checks.
- Intention-to-treat analysis.

Nếu không thể randomize, cân nhắc quasi-experimental design và ghi assumptions, confounding risks, sensitivity checks. Không gọi một before/after chart là causal proof.

### 8.7. Phase 6–7 — Decision và monitoring

Decision memo cần so sánh các options, expected benefits, costs, uncertainty và guardrails. Nếu rollout:

- Bắt đầu ở phạm vi nhỏ/stepwise nếu phù hợp.
- Định nghĩa success và rollback thresholds trước.
- Theo dõi primary outcome và guardrails.
- Có alert owner và escalation.
- Ghi version, start time và affected population.
- Review sau khi đủ maturity, không chỉ ngay sau launch.

## 9. Data quality và acceptance criteria

Data quality không phải một checklist chung chung. Mỗi check cần có expected behavior và hành động khi fail.

### 9.1. Source/structure checks

- `checkout_id` không NULL và unique trong checkout cohort table.
- `attempt_id` không NULL và unique trong payment attempt source.
- Mỗi attempt tham chiếu tới checkout hợp lệ hoặc được ghi unmatched.
- `eligible_flag` thuộc domain hợp lệ.
- `attempted_at` không trước checkout creation ngoài tolerance được duyệt.
- `captured_at` chỉ có khi payment state tương ứng cho phép.
- Provider, payment method, platform và failure code có unknown bucket rõ.
- Amount/currency hợp lệ và được chuẩn hóa trước aggregation.
- Snapshot/as-of và event-time/ingestion-time được phân biệt.

### 9.2. Cardinality và reconciliation checks

- Một row/checkout trong eligible population.
- Payment attempts được aggregate về một row/checkout trước join.
- Booking-to-checkout cardinality được kiểm theo source thật.
- Không có fanout làm nhân đôi eligible checkouts.
- Tổng counts sau segment breakdown bằng total nếu các segments exhaustive và mutually exclusive.
- Tổng paid checkouts không vượt attempted checkouts.
- Cancellation numerator không vượt matured paid booking denominator.
- Source ledger/provider reconciliation có tolerance được owner phê duyệt.

### 9.3. Time and maturity checks

- Dùng half-open intervals: `>= start` và `< end`.
- UTC trong computation; business timezone chỉ dùng để định nghĩa cohort/display.
- Payment window 24h phải đủ mature cộng ingestion buffer.
- Cancellation follow-up 30d chỉ dùng booking đủ 30 ngày tại as-of.
- Late callbacks, retry events và backfills được xử lý nhất quán.
- Không gắn pending hoặc chưa mature thành failure.

### 9.4. Acceptance criteria cho project giả lập

| Check | Pass condition | Nếu fail |
| --- | --- | --- |
| Eligible checkout uniqueness | Một row/checkout | Dừng metric build, xử lý duplicate |
| Attempt ID uniqueness | Không duplicate attempt ID | Đối soát ingestion/source |
| Payment window | Đủ 24h + buffer | Đánh dấu provisional/loại cohort |
| Booking follow-up | Đủ 30 ngày | Không công bố cancellation rate final |
| Join cardinality | Child aggregates one row/checkout | Sửa aggregate/join |
| Reconciliation | Counts/amounts khớp tolerance đã duyệt | Điều tra source/definition |
| Segment coverage | Unknown/missing được báo | Không diễn giải segment thiếu |
| Metric reproducibility | Cùng snapshot/contract cho cùng kết quả | Pin source/code và tái chạy |

Không tự đặt tolerance tiền hoặc missingness sau khi thấy kết quả. Business/data owner phải phê duyệt ngưỡng trước.

## 10. Chọn phương pháp phân tích theo hypothesis

| Hypothesis / câu hỏi | Phương pháp | Đầu ra | Giới hạn |
| --- | --- | --- | --- |
| Payment success giảm thật? | Metric validation + trend | Rate, volume, uncertainty | Không tìm nguyên nhân |
| Giảm ở provider nào? | Segment breakdown | Provider rates, shares, failure mix | Mix/selection có thể gây khác biệt |
| Release có liên quan? | Timeline + version comparison | Affected versions/time windows | Temporal association chưa chứng minh causal |
| Provider latency tăng? | Time series/percentiles | p50/p95 latency, timeout rate | Correlation với success chưa đủ causal |
| Fallback có hiệu quả? | Randomized experiment | ITT effect + CI + guardrails | Cần power, compliance, no harmful interference |
| Không randomize được? | DiD/controlled interrupted time series/observational design | Adjusted estimate + sensitivity | Assumptions khó kiểm chứng hoàn toàn |
| Cancellation tăng? | Mature cohort analysis | Cancellation 30d rate | Phải đủ follow-up và status history |

### 10.1. Không chạy mọi phương pháp chỉ vì có thể

Một plan cần giải thích phương pháp nào trả lời hypothesis nào. Nếu H1 là provider timeout, bắt đầu từ provider/time bucket failure mix và latency; chưa cần clustering hoặc deep learning.

### 10.2. Statistical inference

Khi so sánh rates, xác định:

- Unit độc lập là checkout hay account?
- Có clustering theo account/provider/time bucket không?
- Có repeated checkouts từ cùng account?
- Có nhiều segment/hypothesis được kiểm tra?
- Primary contrast và minimum detectable effect là gì?
- Sample size/power có phù hợp?
- Confidence interval và multiplicity correction có cần?

Không tính p-value bằng cách coi mọi payment attempt là independent nếu assignment/outcome unit là checkout.

### 10.3. Mix shift và standardization

Overall rate có thể giảm vì tỷ trọng provider/method/platform thay đổi, ngay cả khi rate trong từng segment không giảm. Tính segment rates và weights; có thể standardize về mix tham chiếu để tách mix effect khỏi within-segment changes. Đây là decomposition mô tả, không tự chứng minh nguyên nhân.

## 11. Analysis plan có thể giao thực hiện

Dùng bảng sau làm execution plan. Mỗi task phải có owner, input, output và exit criteria.

| Task | Input | Method | Output | Owner (role) | Exit criteria |
| --- | --- | --- | --- | --- | --- |
| T01. Confirm decision | Stakeholder brief | Workshop/clarification | Signed decision brief | Analyst + decision owner | Decision/options/deadline rõ |
| T02. Approve metrics | Metric dictionary draft | Definition review | Versioned metric contract | Product/Payments metric owner | Numerator/denominator/grain duyệt |
| T03. Inventory sources | Source catalog/owners | Source mapping | Data inventory + lineage | Data engineer | Keys, freshness, access rõ |
| T04. Validate inputs | Checkout/attempt/booking snapshots | Schema/uniqueness/reconciliation | QA report | Analyst + data engineer | Critical checks pass |
| T05. Reproduce trend | Validated inputs | SQL aggregation | Weekly baseline | Analyst | Dashboard trend reconciled |
| T06. Decompose | Validated dimensions | Segment analysis | Diagnostic matrix | Analyst | Volume/rate/missingness đủ |
| T07. Investigate | Release/provider/risk timelines | Hypothesis tests | Evidence matrix | Payments/Product/Risk | Competing explanations assessed |
| T08. Design test | Candidate intervention | Power/design review | Experiment plan | Analyst + experiment owner | Assignment/guardrails/stopping rule approved |
| T09. Estimate economics | Effect, margin, cost, risk | Scenario analysis | Decision model | Analyst + finance/owner | Assumptions reviewed |
| T10. Recommend | All validated outputs | Decision memo | Options and recommendation | Analyst | Owner accepts/rejects with rationale |
| T11. Monitor | Approved rollout | Dashboard/alerts | Monitoring plan | Product/Payments Ops | Thresholds/owner/rollback ready |

### 11.1. Timeline mẫu

| Thời gian | Công việc |
| --- | --- |
| Ngày 1 | Intake, decision brief, metric definition |
| Ngày 2 | Source inventory, access, schema/grain checks |
| Ngày 3 | Reconciliation và baseline trend |
| Ngày 4–5 | Segment diagnostics và hypothesis investigation |
| Ngày 6 | Review findings, quyết định có cần experiment |
| Ngày 7 | Experiment/causal design và economics assumptions |
| Sau đó | Chạy test theo sample size/maturity; không tự ấn định ngày kết thúc trước power |
| Sau test | Decision memo, rollout/hold/stop và monitoring |

Đây là timeline minh họa, không phải cam kết thời gian cố định. Data access, incident investigation, sample size và 30-day guardrail follow-up có thể kéo dài hơn.




## 12. SQL: tái tạo metric ở đúng grain

Query PostgreSQL dưới đây dùng checkout cohort làm parent, aggregate payment attempts về một row/checkout rồi mới tính weekly metrics. Các placeholder phải được bind bằng parameter binding an toàn.

### 12.1. Payment success rate theo checkout

~~~sql
WITH eligible AS (
    SELECT
        checkout_id,
        created_at,
        DATE_TRUNC('week', created_at) AS cohort_week,
        platform,
        app_version,
        payment_method
    FROM analytics.checkout_sessions
    WHERE eligible_flag = TRUE
      AND created_at >= :start_at
      AND created_at < :end_at
),
attempt_by_checkout AS (
    SELECT
        e.checkout_id,
        COUNT(DISTINCT p.attempt_id) AS valid_attempt_count,
        BOOL_OR(
            p.status = 'captured'
            AND p.captured_at >= e.created_at
            AND p.captured_at < e.created_at + INTERVAL '24 hours'
        ) AS paid_within_24h
    FROM eligible AS e
    JOIN analytics.payment_attempts AS p
      ON p.checkout_id = e.checkout_id
     AND p.is_valid = TRUE
     AND p.attempted_at >= e.created_at
     AND p.attempted_at < e.created_at + INTERVAL '24 hours'
    GROUP BY e.checkout_id
),
checkout_outcomes AS (
    SELECT
        e.checkout_id,
        e.cohort_week,
        e.platform,
        e.app_version,
        e.payment_method,
        COALESCE(a.valid_attempt_count, 0) AS valid_attempt_count,
        COALESCE(a.paid_within_24h, FALSE) AS paid_within_24h
    FROM eligible AS e
    LEFT JOIN attempt_by_checkout AS a
      ON a.checkout_id = e.checkout_id
)
SELECT
    cohort_week,
    COUNT(*) AS eligible_checkouts,
    COUNT(*) FILTER (
        WHERE valid_attempt_count > 0
    ) AS attempted_checkouts,
    COUNT(*) FILTER (
        WHERE valid_attempt_count > 0 AND paid_within_24h
    ) AS paid_checkouts_24h,
    COUNT(*) FILTER (
        WHERE valid_attempt_count > 0 AND paid_within_24h
    )::DECIMAL
    / NULLIF(
        COUNT(*) FILTER (WHERE valid_attempt_count > 0), 0
    ) AS payment_success_rate_24h,
    COUNT(*) FILTER (
        WHERE paid_within_24h
    )::DECIMAL / NULLIF(COUNT(*), 0) AS eligible_to_paid_rate_24h
FROM checkout_outcomes
GROUP BY cohort_week
ORDER BY cohort_week;
~~~

### 12.2. Cancellation rate ở grain booking

Đây là query riêng vì cancellation có unit là booking ID, không phải payment attempt. Giả định bảng bookings lưu paid time và cancellation event/time có thể xác định; nếu source chỉ giữ current status, cần snapshot/history phù hợp.

~~~sql
WITH paid_booking_cohort AS (
    SELECT
        b.booking_id,
        DATE_TRUNC('week', c.created_at) AS cohort_week,
        MIN(b.paid_at) AS paid_at,
        BOOL_OR(
            b.cancelled_at >= b.paid_at
            AND b.cancelled_at < b.paid_at + INTERVAL '30 days'
        ) AS cancelled_within_30d
    FROM analytics.bookings AS b
    JOIN analytics.checkout_sessions AS c
      ON c.checkout_id = b.checkout_id
    WHERE b.paid_at IS NOT NULL
    GROUP BY b.booking_id, DATE_TRUNC('week', c.created_at)
),
matured AS (
    SELECT *
    FROM paid_booking_cohort
    WHERE paid_at + INTERVAL '30 days' <= :as_of_utc
)
SELECT
    cohort_week,
    COUNT(DISTINCT booking_id) AS paid_bookings_matured_30d,
    COUNT(DISTINCT booking_id) FILTER (
        WHERE cancelled_within_30d
    ) AS cancelled_bookings_30d,
    COUNT(DISTINCT booking_id) FILTER (
        WHERE cancelled_within_30d
    )::DECIMAL
    / NULLIF(COUNT(DISTINCT booking_id), 0) AS cancellation_rate_30d
FROM matured
GROUP BY cohort_week
ORDER BY cohort_week;
~~~

### 12.3. Những điểm cần review trong query

- Eligible CTE phải có một row mỗi checkout; nếu không, COUNT(*) bị nhân.
- Attempt-by-checkout aggregate nhiều retries về một row/checkout.
- Query cancellation giữ grain booking ID; không lấy checkout count làm booking denominator nếu quan hệ không phải 1:1.
- BOOL_OR tạo cờ outcome; nó không thay thế đối soát payment ledger.
- Cancellation denominator chỉ gồm booking có đủ 30 ngày tại as-of.
- COALESCE được dùng cho count/flag trong join; phải phân biệt “không có event” với “source chưa load” bằng freshness/coverage checks.
- Query trên tổng hợp weekly. Muốn breakdown theo provider, cần định nghĩa provider attribution (first valid attempt, successful attempt hay route cuối) và tính đúng grain trước khi group.
- Placeholder start_at, end_at, as_of_utc được bind an toàn bởi SQL client/BI tool; không nối chuỗi đầu vào trực tiếp.

### 12.4. Không để retry làm phình metric

Không dùng query như:

~~~sql
SELECT
    DATE_TRUNC('week', c.created_at) AS cohort_week,
    COUNT(*) AS attempt_rows,
    SUM(CASE WHEN p.status='captured' THEN 1 ELSE 0 END) AS captured_rows
FROM analytics.checkout_sessions AS c
JOIN analytics.payment_attempts AS p
  ON p.checkout_id=c.checkout_id
GROUP BY DATE_TRUNC('week', c.created_at);
~~~

Đây là attempt-level result. Nó không tính checkout-level success và không thể dùng trực tiếp làm payment_success_rate_24h. Một checkout retry ba lần sẽ có ba rows. Cần aggregate attempts theo checkout trước khi tính outcome.

## 13. Python/pandas: xây metric table từ fixture

Ví dụ sau dùng dữ liệu đã tổng hợp theo tuần, không phải raw personal data. Các assertions kiểm tra tỷ lệ và quan hệ giữa counts.

~~~python
import pandas as pd

weekly = pd.DataFrame([
    ("2026-W18", 10000, 8000, 7200, 7200, 360),
    ("2026-W19", 10500, 8400, 7140, 7140, 428),
    ("2026-W20", 10250, 8200, 6724, 6724, 470),
    ("2026-W21", 10625, 8500, 6800, 6800, 544),
], columns=[
    "cohort_week",
    "eligible_checkouts",
    "attempted_checkouts",
    "paid_checkouts_24h",
    "paid_bookings_matured_30d",
    "cancelled_bookings_30d"
])

assert weekly["cohort_week"].is_unique
assert (weekly["eligible_checkouts"] > 0).all()
assert (weekly["attempted_checkouts"] <= weekly["eligible_checkouts"]).all()
assert (weekly["paid_checkouts_24h"] <= weekly["attempted_checkouts"]).all()
assert (weekly["cancelled_bookings_30d"] <= weekly["paid_bookings_matured_30d"]).all()

weekly["payment_success_rate_24h"] = (
    weekly["paid_checkouts_24h"] / weekly["attempted_checkouts"]
)
weekly["eligible_to_paid_rate_24h"] = (
    weekly["paid_checkouts_24h"] / weekly["eligible_checkouts"]
)
weekly["cancellation_rate_30d"] = (
    weekly["cancelled_bookings_30d"] / weekly["paid_bookings_matured_30d"]
)

assert weekly["payment_success_rate_24h"].round(2).tolist() == [
    0.90, 0.85, 0.82, 0.80
]
assert weekly["eligible_to_paid_rate_24h"].round(3).tolist() == [
    0.720, 0.680, 0.656, 0.640
]
assert weekly["cancellation_rate_30d"].round(2).tolist() == [
    0.05, 0.06, 0.07, 0.08
]

change_pp = (
    weekly.loc[3, "payment_success_rate_24h"]
    - weekly.loc[0, "payment_success_rate_24h"]
) * 100

print(weekly)
print({"change_percentage_points": change_pp})
~~~

### 13.1. Vì sao dùng ratio of sums?

Nếu gộp nhiều tuần, không lấy trung bình đơn giản của các weekly rates nếu denominator khác nhau. Dùng:

~~~python
total_rate = (
    weekly["paid_checkouts_24h"].sum()
    / weekly["attempted_checkouts"].sum()
)
~~~

Đây là payment success rate trên toàn bộ checkout attempts theo định nghĩa checkout-level. Trung bình không trọng số của bốn tỷ lệ trả lời câu hỏi khác.

### 13.2. Segment output cần cả volume và rate

Khi có provider/platform dimension, bảng kết quả tối thiểu gồm:

- Segment name.
- Eligible/attempted checkout count.
- Paid checkout count.
- Payment success rate.
- Share of total attempts.
- Unknown/missing share.
- Time range và as-of.
- Confidence interval nếu so sánh inferentially.

Chỉ sort theo rate thấp có thể đưa segment rất nhỏ lên đầu danh sách dù nó không giải thích phần lớn business impact.

## 14. Base R: kiểm tra metric dictionary trên cùng fixture

~~~r
weekly <- data.frame(
  cohort_week=c("2026-W18","2026-W19","2026-W20","2026-W21"),
  eligible_checkouts=c(10000,10500,10250,10625),
  attempted_checkouts=c(8000,8400,8200,8500),
  paid_checkouts_24h=c(7200,7140,6724,6800),
  paid_bookings_matured_30d=c(7200,7140,6724,6800),
  cancelled_bookings_30d=c(360,428,470,544),
  stringsAsFactors=FALSE
)

stopifnot(
  !anyDuplicated(weekly$cohort_week),
  all(weekly$eligible_checkouts>0),
  all(weekly$attempted_checkouts<=weekly$eligible_checkouts),
  all(weekly$paid_checkouts_24h<=weekly$attempted_checkouts),
  all(weekly$cancelled_bookings_30d<=weekly$paid_bookings_matured_30d)
)

weekly$payment_success_rate_24h <- (
  weekly$paid_checkouts_24h/weekly$attempted_checkouts
)
weekly$eligible_to_paid_rate_24h <- (
  weekly$paid_checkouts_24h/weekly$eligible_checkouts
)
weekly$cancellation_rate_30d <- (
  weekly$cancelled_bookings_30d/weekly$paid_bookings_matured_30d
)

stopifnot(
  all(round(weekly$payment_success_rate_24h,2)==c(0.90,0.85,0.82,0.80)),
  all(round(weekly$eligible_to_paid_rate_24h,3)==c(0.720,0.680,0.656,0.640)),
  all(round(weekly$cancellation_rate_30d,2)==c(0.05,0.06,0.07,0.08))
)

change_pp <- (
  weekly$payment_success_rate_24h[4]
  - weekly$payment_success_rate_24h[1]
) * 100

print(weekly)
print(change_pp)
~~~

SQL, Python và R cần dùng cùng snapshot, eligibility, time window và metric version. Việc ba công cụ khớp nhau giúp kiểm tra implementation; nó không chứng minh source data hoặc metric definition đúng nếu cả ba cùng dùng một giả định sai.


## 15. Thiết kế experiment nếu cần xác nhận hành động

Sau diagnostic, giả sử evidence cho thấy fallback routing có thể giảm timeout ở một số payment methods. Trước khi kết luận nó hiệu quả, thiết kế experiment.

### 15.1. Xác định estimand

Ví dụ:

> Average treatment effect của fallback routing lên xác suất một eligible checkout có ít nhất một captured payment trong 24 giờ, theo assignment ban đầu.

- **Assignment unit:** checkout hoặc account; chọn một unit và giữ nhất quán.
- **Treatment:** routing policy mới.
- **Control:** routing policy hiện tại.
- **Population:** eligible checkouts thuộc phạm vi đã duyệt.
- **Primary outcome:** payment success 24h ở grain checkout.
- **Guardrails:** cancellation 30d, refund, duplicate charge, fraud/loss, support contacts và latency.
- **Analysis:** intention-to-treat (ITT) theo assignment, kể cả checkout không thực sự nhận được treatment do lỗi routing.

### 15.2. Tránh các lỗi thiết kế

- Một account có nhiều checkout; nếu randomize theo account, các checkout của cùng account cần cùng variant.
- Nếu randomize theo checkout, một account có thể thấy hai variants; có thể gây contamination.
- Nếu provider routing có ảnh hưởng lẫn nhau do shared capacity, cần đánh giá interference.
- Không loại treatment non-compliers khỏi ITT chỉ vì họ không nhận đúng routing.
- Không dừng test ngay khi p-value vừa nhỏ hơn ngưỡng.
- Không thay primary metric sau khi đã xem kết quả.
- Không chọn subgroup thắng cuộc sau nhiều phép thử mà không điều chỉnh/replicate.

### 15.3. Sample size và power plan

Trước test, owner và analyst cần thống nhất:

1. Baseline payment success rate.
2. Minimum detectable effect (MDE) có ý nghĩa kinh doanh.
3. Significance level và statistical power.
4. Allocation ratio.
5. Assignment unit và mức clustering.
6. Expected eligible volume và duration.
7. Outcome maturity (24h primary, 30d guardrail).
8. Multiple comparisons nếu có nhiều variants/primary metrics.
9. Stopping rule và handling missing/late outcomes.

Không tự bịa sample size nếu chưa có MDE, baseline, power và clustering assumptions. Dùng calculator hoặc simulation phù hợp với binary outcome và design thực tế; ghi inputs, method và version vào experiment plan.

### 15.4. Experiment readiness checklist

- [ ] Randomization và assignment logging được kiểm.
- [ ] Sample ratio mismatch check được định nghĩa.
- [ ] Exposure/routing compliance được đo.
- [ ] Primary metric dictionary được freeze.
- [ ] Guardrails và stopping rule được đăng ký trước.
- [ ] Data pipeline và event maturity được xác nhận.
- [ ] Power/sample size được owner review.
- [ ] Rollback và incident owner sẵn sàng.
- [ ] Analysis population và ITT logic rõ.
- [ ] Kế hoạch phân tích subgroup được pre-specify.

## 16. Economics và decision rule

Metric cải thiện không tự động có nghĩa nên triển khai. Quyết định cần tính lợi ích tăng thêm, chi phí và rủi ro.

### 16.1. Một khung kinh tế

\[
\text{Net value}
=
\text{Incremental contribution}
-
\text{Implementation cost}
-
\text{Operating cost}
-
\text{Expected risk cost}.
\]

Với payment project, xem xét:

- Contribution margin từ booking paid/completed.
- Provider fees và routing cost.
- Retry/timeout gây mất booking.
- Refund, cancellation, chargeback.
- Fraud/loss và manual review.
- Support contact và operations workload.
- Engineering/maintenance cost.
- Opportunity cost và rollout risk.

Không dùng gross payment amount làm lợi ích ròng nếu chưa trừ variable costs và các khoản liên quan.

### 16.2. Đặt decision thresholds trước khi xem kết quả

Ví dụ decision rule cần owner xác nhận:

- Payment success uplift vượt MDE hoặc lower confidence bound vượt ngưỡng tối thiểu.
- Cancellation/refund không tăng vượt tolerance.
- Duplicate charge/fraud không tăng đáng kể.
- Latency và provider costs nằm trong giới hạn.
- Net contribution kỳ vọng dương theo assumptions đã duyệt.
- Rollback được nếu guardrail breach.

Threshold phải được ghi trước khi đọc final result. Nếu thay đổi sau khi xem kết quả, ghi lý do và phân biệt exploratory với confirmatory analysis.

### 16.3. Scenario analysis

Nếu effect estimate còn bất định, trình bày low/base/high scenarios:

| Scenario | Incremental successful checkouts | Margin assumption | Incremental cost | Net value |
| --- | ---: | ---: | ---: | ---: |
| Low | Conservative estimate | Low margin | High cost | Calculate |
| Base | Central estimate | Expected margin | Expected cost | Calculate |
| High | Optimistic estimate | High margin | Low cost | Calculate |

Không điền số giả như dự báo thật. Nêu nguồn/owner của assumptions và sensitivity. Với quyết định rủi ro cao, xem lower-bound/expected downside, không chỉ expected value.

## 17. Deliverables của một project hoàn chỉnh

Một project không chỉ là notebook. Deliverables phải giúp reviewer kiểm tra và người ra quyết định sử dụng.

| Artifact | Nội dung | Người dùng chính |
| --- | --- | --- |
| Decision brief | Problem, decision, options, owner, deadline | Stakeholder/decision owner |
| Analysis plan | Questions, hypotheses, phases, methods, risks | Analyst/project team |
| Metric dictionary | Definitions, numerator/denominator, grain, windows | Analyst/data/product |
| Data inventory | Sources, owners, keys, freshness, lineage | Data engineer/analyst |
| QA/reconciliation report | Schema, uniqueness, maturity, source controls | Reviewer/data owner |
| Analysis notebook/scripts | Reproducible calculations and diagnostics | Analyst/peer reviewer |
| Diagnostic matrix | Segment rates, volume, failure mix, evidence | Product/Payments |
| Experiment plan/result | Design, power, assignment, ITT, CI, guardrails | Experiment owner |
| Decision memo | Recommendation, uncertainty, economics, trade-offs | Decision owner |
| Monitoring/rollback plan | KPIs, alerts, thresholds, owners | Operations/Product |
| Run manifest | Snapshot, code revision, metric version, parameters | Audit/reproduction |

### 17.1. Notebook không phải source of truth duy nhất

Notebook hữu ích để khám phá và trình bày, nhưng logic quan trọng nên được đưa vào module/query có thể review và test. Ghi input snapshot, code revision, package versions, parameters, timezone, seed nếu có và output artifact.

### 17.2. Kết quả cần có evidence trail

Một người khác phải có thể xác định:

- Data snapshot nào được dùng?
- Metric definition/version nào áp dụng?
- Query/code revision nào tạo output?
- Những checks nào pass/fail?
- Ai review và approve?
- Recommendation dựa trên evidence nào?
- Limitations nào còn tồn tại?

## 18. Roles và trách nhiệm

| Vai trò | Trách nhiệm |
| --- | --- |
| Decision owner | Xác nhận câu hỏi, lựa chọn, thresholds và quyết định cuối |
| Business/product owner | Định nghĩa outcome, eligibility và guardrails |
| Analyst | Analysis plan, metric dictionary, QA, analysis và recommendation |
| Data engineer | Source mapping, lineage, freshness, transformations và access path |
| Payments engineer/provider owner | Provider behavior, routing, failure codes và incident context |
| Risk/Operations | Fraud rules, false declines, support/cancellation risks |
| Experiment owner | Assignment, exposure, rollout và stopping controls |
| Finance/Commercial owner | Margin, cost và economic assumptions |
| Reviewer | Kiểm định độc lập về metric, logic, inference và limitations |

Một người có thể đảm nhận nhiều vai trò trong project nhỏ, nhưng decision owner phải rõ và các metric quan trọng cần business owner xác nhận. Analyst không tự phê duyệt assumptions nghiệp vụ chỉ vì đã có dữ liệu.

## 19. Risk register và assumptions log

Analysis plan cần ghi những gì có thể làm kết quả sai hoặc không dùng được.

| Risk/assumption | Ảnh hưởng | Cách kiểm/giảm thiểu | Owner |
| --- | --- | --- | --- |
| Callback đến trễ | Paid checkout bị xem là failure | Watermark, buffer, ledger reconciliation | Payments/Data |
| Duplicate attempts | Attempt count bị phình | Deduplicate theo attempt ID | Data |
| Multiple bookings/checkout | Cancellation denominator sai | Validate cardinality, tách booking grain | Product/Data |
| Provider mix thay đổi | Overall rate đổi dù within-provider rate ổn | Mix decomposition/standardization | Analyst |
| Release đồng thời | Không tách được nguyên nhân | Version/time diagnostics, experiment nếu cần | Product/Engineering |
| Risk rule change | False declines tăng | Rule version và reason analysis | Risk |
| Cohort chưa mature | Guardrail bị thấp giả | Maturity filter, provisional status | Analyst |
| Tracking/schema change | Metric discontinuity | Event QA/schema version audit | Data |
| Selection bias | Segment comparison sai lệch | Eligibility review, causal design | Analyst |
| Provider capacity interference | Experiment arms ảnh hưởng nhau | Design review, isolated ramp if feasible | Experiment owner |

### 19.1. Assumptions log

Mỗi assumption có:

- ID.
- Mô tả.
- Lý do đang dùng.
- Bằng chứng hỗ trợ.
- Tác động nếu sai.
- Cách kiểm chứng.
- Owner.
- Status (open/validated/rejected).
- Ngày review.

Không biến assumption thành fact chỉ vì nó xuất hiện trong notebook hoặc slide.

## 20. Trình bày findings và recommendation

Một báo cáo nên đi theo logic quyết định:

1. Decision cần đưa ra.
2. Kết quả chính và mức độ thay đổi.
3. Metric definition/population/as-of.
4. Diagnostic findings có volume và denominator.
5. Evidence ủng hộ/bác bỏ từng hypothesis.
6. Uncertainty và alternative explanations.
7. Economics và guardrails.
8. Recommendation/options.
9. Conditions, monitoring, rollback và owner.

### 20.1. Ví dụ executive summary giả lập

> “Checkout payment success 24h giảm từ 90% ở W18 xuống 80% ở W21 trong fixture tổng hợp. Eligible-to-attempt rate giữ ở 80%, vì vậy cần ưu tiên kiểm tra bước sau payment attempt; đây là hướng điều tra, chưa phải kết luận nguyên nhân. Cancellation 30d trên paid bookings mature tăng từ 5% lên 8%, nên rollout cần guardrail riêng. Bước tiếp theo là đối soát callback/ledger, phân rã theo provider, platform và failure code, sau đó đánh giá fallback routing bằng experiment nếu diagnostic evidence đủ mạnh. Chỉ mở rộng khi effect estimate, uncertainty, cost và guardrails đạt decision thresholds đã được owner duyệt.”

### 20.2. Không che giấu kết quả âm tính hoặc không kết luận

Nếu không thấy provider-specific difference, nói rõ. Nếu event coverage không đủ, không đưa ra root cause. Nếu experiment CI bao gồm cả no effect và meaningful harm, không tuyên bố thành công chỉ vì point estimate dương.

### 20.3. Tách finding, interpretation và recommendation

- **Finding:** payment success rate giảm 10 pp.
- **Interpretation:** giảm tập trung sau bước valid attempt trong metric tổng hợp; nguyên nhân chưa xác định.
- **Recommendation:** ưu tiên provider/platform/failure-code diagnostics và kiểm callback/ledger trước khi chọn can thiệp.

Cách viết này ngăn người đọc nhầm mô tả với giải thích nhân quả.

## 21. Metric dictionary governance và versioning

Metric dictionary sẽ lỗi thời nếu không có owner và quy trình thay đổi.
### 21.1. Quy tắc quản trị

- Mỗi metric có business owner và technical owner.
- Tên metric ổn định; thay đổi definition phải tạo version/change record.
- Thay numerator, denominator, eligibility, time window hoặc exclusions là thay đổi có ý nghĩa.
- Dashboard phải hiển thị metric version/as-of nếu cần.
- Historical restatement cần được ghi và giải thích.
- Không ghi đè definition cũ mà xóa audit trail.
- Downstream reports cần được đánh giá impact khi contract thay đổi.

### 21.2. Khi nào cần tạo metric version mới?

Tạo version mới khi thay đổi làm thay đổi ý nghĩa hoặc population, ví dụ:

- Chuyển từ attempt-level sang checkout-level success.
- Đổi payment window từ 24h sang 48h.
- Thay eligibility rules.
- Đổi cách xử lý retries hoặc pending.
- Đổi timezone/cohort anchor.
- Đổi cancellation window hoặc maturity policy.

Sửa lỗi typo hoặc bổ sung mô tả không nhất thiết phải tạo version mới, nhưng vẫn cần change history theo quy trình.

### 21.3. Metric change record

~~~text
Metric name:
Old version:
New version:
Business reason:
Definition change:
Affected numerator/denominator:
Affected population/history:
Expected impact:
Validation/reconciliation:
Downstream dashboards/reports:
Business owner approval:
Technical owner:
Effective date:
Backfill/restatement decision:
~~~




## 22. Template analysis plan và metric dictionary có thể tái sử dụng

Template dưới đây là điểm bắt đầu cho project mới. Không điền các field bằng phỏng đoán; nếu chưa biết, ghi `TBD`, owner và cách xác minh.

### 22.1. Analysis plan template

~~~text
PROJECT
Project name:
Business area:
Analyst / contributors:
Created date / version:

BUSINESS CONTEXT
Problem statement:
Why it matters:
Decision to support:
Decision owner:
Deadline:
Options (including no change):

SCOPE
Population:
Eligibility:
Unit of analysis:
Grain:
Date range:
Time anchor:
Outcome window:
Timezone / as-of:
Exclusions:
Out of scope:

QUESTIONS AND HYPOTHESES
Primary analysis question:
Supporting questions:
H1:
H2:
H3:
Evidence that would support/reject each hypothesis:

METRICS
Primary metric:
Secondary metrics:
Diagnostic metrics:
Guardrails:
Metric dictionary version:
Business owner:

DATA
Source tables:
Source owners:
Required fields:
Join keys / cardinality:
Snapshot / freshness:
Access and privacy constraints:
Known quality risks:

METHOD
Descriptive:
Diagnostic:
Predictive (if needed):
Causal/experiment (if needed):
Statistical assumptions:
Power/MDE/stopping rule (if applicable):
Sensitivity checks:

EXECUTION
Tasks / owners / dependencies:
Timeline:
QA / acceptance criteria:
Deliverables:
Reviewers:
Risks / assumptions:
Decision thresholds:

RECOMMENDATION AND MONITORING
Options:
Expected benefits:
Costs / trade-offs:
Uncertainty:
Recommendation:
Conditions / rollback:
Monitoring metrics / alerts:
Owner / review date:
~~~

### 22.2. Metric dictionary template

~~~text
Metric name:
Metric version:
Business definition:
Purpose / decision supported:
Role: primary / secondary / diagnostic / guardrail
Unit of analysis:
Grain:
Population / eligibility:
Numerator:
Denominator:
Filters / exclusions:
Time anchor:
Outcome window:
Timezone / as-of / maturity:
Retry / duplicate policy:
Null / unknown policy:
Source tables and fields:
Join keys / cardinality:
Aggregation rule:
Owner / approver:
Technical owner:
Refresh SLA:
Known caveats:
Change history:
~~~

### 22.3. Project readiness scorecard

Trước khi phân tích sâu, đánh dấu từng mục:

| Area | Ready when |
| --- | --- |
| Decision | Có decision owner, options và deadline |
| Scope | Population, unit, grain và time range được xác nhận |
| Metrics | Primary/guardrails có definition và owner |
| Data | Sources, keys, freshness và access path rõ |
| Quality | Critical checks và reconciliation có tiêu chí pass |
| Method | Phương pháp khớp câu hỏi và assumptions được ghi |
| Execution | Task, owner, dependency và timeline rõ |
| Governance | Privacy, retention, versioning và approval path rõ |

Nếu một mục critical chưa ready, ghi blocker và xử lý trước khi tạo kết luận. Không dùng điểm readiness tổng để che một blocker nghiêm trọng.

## 23. Bài tập thực hành

**Bài 1–24** dùng fixture payment theo tuần ở mục 2 và các giả định được nêu trong bài. Các câu hỏi về provider breakdown, experiment và economics là tình huống thiết kế; không tự cộng dữ liệu giả định đó vào fixture tổng hợp.

### Bài 1 — Viết lại business problem

Stakeholder nói: “Payment success đang giảm, hãy làm dashboard.” Viết problem statement và quyết định mà dashboard/analysis cần hỗ trợ.

### Bài 2 — Decision brief

Nêu decision owner, ít nhất ba options, primary outcome, hai guardrails và deadline cần chốt cho project.

### Bài 3 — Primary question

Viết một primary analysis question và ít nhất ba supporting questions.

### Bài 4 — Hypotheses

Viết ba hypotheses khác nhau để giải thích payment success giảm. Với mỗi hypothesis, nêu một bằng chứng ủng hộ và một kết quả có thể bác bỏ.

### Bài 5 — Tính payment success rate

Tính payment success rate 24h của W18, W19, W20 và W21.

### Bài 6 — Percentage point và relative change

Payment success giảm từ 90% xuống 80%. Tính absolute change theo percentage points và relative change so với baseline.

### Bài 7 — Eligible-to-paid rate

Tính paid checkouts / eligible checkouts cho từng tuần. Metric này khác payment success rate 24h ở điểm nào?

### Bài 8 — Cancellation rate

Tính cancellation rate 30d trên paid bookings mature cho W18 và W21. Diễn giải guardrail.

### Bài 9 — Retries và unit

Một checkout có ba payment attempts, trong đó attempt thứ ba thành công. Checkout này được tính bao nhiêu lần trong numerator/denominator của checkout-level payment success rate? Vì sao?

### Bài 10 — Metric dictionary

Liệt kê ít nhất mười field cần có trong metric dictionary. Chọn primary metric và giải thích denominator.

### Bài 11 — Grain

Nêu grain của checkout sessions, payment attempts và bookings. Vì sao không được join raw attempts rồi đếm checkout-level outcomes?

### Bài 12 — Join contract

Viết cardinality mong đợi giữa checkout_sessions và payment_attempts. Cần làm gì trước khi join để tính checkout metrics?

### Bài 13 — Data quality

Nêu sáu critical checks trước khi tin weekly trend. Với một check fail, cho biết hành động.

### Bài 14 — Data inventory

Chọn ba nguồn cần thiết cho primary metric và hai nguồn chỉ cần cho diagnostic hypotheses. Nêu field chính từ mỗi nguồn.

### Bài 15 — Provider diagnostics

Một provider có success rate 70% nhưng chỉ chiếm 2% attempted checkouts; provider khác có 84% và chiếm 70%. Vì sao không thể chỉ xếp hạng theo rate để quyết định ưu tiên?

### Bài 16 — Method selection

Phân biệt phương pháp phù hợp cho: (a) xác nhận metric giảm; (b) tìm segment; (c) kiểm release association; (d) ước lượng fallback routing có tác động causal không.

### Bài 17 — Experiment design

Thiết kế experiment để kiểm tra fallback routing: assignment unit, treatment/control, primary metric, guardrails và analysis principle.

### Bài 18 — Power plan

Nêu các inputs cần trước khi tính sample size/power. Vì sao không nên chọn sample size theo một con số tiện lợi?

### Bài 19 — Maturity

Cohort mới chỉ có 10 ngày follow-up. Có thể đưa vào cancellation_rate_30d final không? Giải thích.

### Bài 20 — Timeline

Sắp xếp các công việc chính từ intake tới recommendation và nêu một dependency có thể kéo dài timeline.

### Bài 21 — Deliverables

Liệt kê ít nhất sáu artifacts cần bàn giao để project có thể review và tái lập.

### Bài 22 — Recommendation

Viết recommendation dựa trên fixture: payment success giảm 10 pp và cancellation rate tăng từ 5% lên 8%, nhưng chưa có provider/platform breakdown.

### Bài 23 — Metric versioning

Nếu đổi payment outcome window từ 24h sang 48h, có cần version mới không? Cần kiểm tra và thông báo những gì?

### Bài 24 — Decision memo

Viết một memo ngắn có decision, evidence, uncertainty, options, recommendation, conditions và owner cho project.

### Gợi ý tự đối chiếu

1. **Bài 1:** Problem: tỷ lệ checkout có valid attempt và captured payment trong 24h giảm qua bốn cohort tuần. Decision: ưu tiên provider, UX, release/instrumentation hay risk investigation; có cần thử fallback không. Dashboard chỉ là deliverable, không phải mục tiêu.
2. **Bài 2:** Owner Payments/Product lead; options điều tra provider, sửa UX, kiểm release/risk, thử fallback, tiếp tục quan sát; primary payment_success_rate_24h; guardrails cancellation_30d và refund/duplicate-charge/fraud/support; deadline trước planning cycle tiếp theo.
3. **Bài 3:** Primary: payment success 24h có giảm thực sự, tập trung ở đâu và bằng chứng hỗ trợ hành động nào? Supporting: eligible-to-attempt có đổi không; provider/platform/failure code nào đóng góp; release/risk/incident nào trùng thời điểm; guardrails có xấu đi không?
4. **Bài 4:** Ví dụ H1 provider timeout tăng; support: latency/timeout theo provider tăng; reject: latency/failure mix ổn định. H2 release gây lỗi; support: version mới có success thấp; reject: không có khác biệt theo version. H3 mix payment method đổi; support: share method có success thấp tăng; reject: standardized mix vẫn giữ nguyên decline.
5. **Bài 5:** W18 \(7200/8000=90\%\); W19 \(7140/8400=85\%\); W20 \(6724/8200=82\%\); W21 \(6800/8500=80\%\).
6. **Bài 6:** Absolute change \(80\%-90\%=\boxed{-10\text{ pp}}\). Relative change \((80\%-90\%)/90\%=\boxed{-11,11\%}\) xấp xỉ.
7. **Bài 7:** W18 \(7200/10000=72\%\); W19 \(7140/10500=68\%\); W20 \(6724/10250=65,6\%\); W21 \(6800/10625=64\%\). Denominator của payment success chỉ gồm checkout có valid attempt; eligible-to-paid gồm toàn bộ eligible checkouts.
8. **Bài 8:** W18 \(360/7200=\boxed{5\%}\); W21 \(544/6800=\boxed{8\%}\). Guardrail xấu đi 3 pp, cần xem refund/cancellation reason/cost; đây không phải bằng chứng payment provider gây ra cancellation.
9. **Bài 9:** Một lần ở denominator (checkout có valid attempt) và một lần ở numerator (nếu có capture trong 24h). Đếm attempts sẽ biến retry thành nhiều observations và đổi unit metric.
10. **Bài 10:** metric name, business definition, purpose, role, numerator, denominator, unit/grain, population, time anchor/window, filters/exclusions, null policy, source fields, aggregation, timezone/as-of, owner/version, refresh SLA, caveats. Primary denominator là distinct checkout IDs có valid attempt trong 24h.
11. **Bài 11:** checkout_sessions: một row/checkout; payment_attempts: một row/attempt; bookings: một row/booking hoặc status snapshot/event. Raw attempts là 1:N; join làm checkout bị lặp theo số retries.
12. **Bài 12:** Checkout 1:N attempts. Aggregate attempts về một row/checkout, tạo attempt_count và paid_within_24h flag, kiểm uniqueness trước khi left join.
13. **Bài 13:** Ví dụ: checkout_id unique/non-null; attempt_id unique; attempt checkout FK valid; timestamp trong window; cohort maturity; paid <= attempted; source/ledger reconciliation; unknown coverage; join cardinality. Nếu uniqueness fail, dừng metric build và điều tra duplicate/source.
14. **Bài 14:** Primary: checkout_sessions (checkout ID, created_at, eligible flag), payment_attempts (attempt ID, checkout ID, attempted_at, status, captured_at). Booking table để cancellation guardrail. Diagnostic: provider_health (provider, time bucket, timeout/latency) và release_calendar/risk_rule_changes (version/effective time).
15. **Bài 15:** Provider 70% chỉ 2% volume có thể đóng góp ít vào overall decline; provider 84% với 70% volume có thể ảnh hưởng nhiều hơn. Cần volume, contribution to total failures, baseline change, uncertainty và routing mix, không chỉ rate rank.
16. **Bài 16:** (a) metric validation + time trend; (b) segment breakdown/decomposition; (c) release timeline/version diagnostics (association, chưa causal); (d) randomized experiment/holdout nếu khả thi, hoặc quasi-experimental design với assumptions.
17. **Bài 17:** Randomize theo checkout hoặc account tùy contamination/repeat behavior; treatment fallback, control routing hiện tại; primary payment success 24h; guardrails cancellation/refund/duplicate/fraud/support/latency/cost; ITT theo assignment, kiểm SRM/compliance/maturity và power.
18. **Bài 18:** Baseline rate, MDE, alpha, power, allocation ratio, assignment unit, clustering/ICC nếu có, expected traffic, test duration, outcome maturity, multiple comparisons và stopping rule. Chọn tiện lợi có thể underpowered hoặc lãng phí; không đảm bảo decision precision.
19. **Bài 19:** Không. Cần đủ 30 ngày kể từ paid_at cộng ingestion buffer; cohort mới chỉ 10 ngày chưa mature, phải để provisional/loại khỏi final denominator.
20. **Bài 20:** Intake/decision brief → metric approval → source inventory → QA/reconciliation → trend → diagnostics → root-cause review → causal design/test nếu cần → economics/decision memo → monitoring. Access/incident investigation, sample size và 30-day maturity có thể kéo dài.
21. **Bài 21:** Decision brief, analysis plan, metric dictionary, data inventory/lineage, QA report, notebook/query + run manifest, diagnostic matrix, experiment plan/result nếu có, decision memo, monitoring/rollback plan.
22. **Bài 22:** “Payment success 24h giảm từ 90% xuống 80% trong fixture, còn cancellation 30d tăng 5% lên 8%. Dữ liệu tổng hợp chưa chỉ ra provider/platform hoặc nguyên nhân; không nên chọn fallback chỉ dựa trên trend. Ưu tiên đối soát callback/ledger, phân rã provider/platform/method/failure code và kiểm release/risk changes. Chỉ thiết kế fallback experiment khi diagnostic evidence xác định một intervention có thể test. Giữ cancellation/refund/duplicate/fraud làm guardrails và báo kết quả với uncertainty.”
23. **Bài 23:** Có. 24h→48h đổi outcome window và numerator, có thể thay đổi denominator maturity/definition; tạo metric version mới, tính bridge historical nếu có, so sánh impact, cập nhật dashboard/consumers và owner approval.
24. **Bài 24:** Memo cần nêu decision owner/options/deadline; primary metric và guardrails; trend với numerator/denominator/as-of; data quality và segment findings; causal status/uncertainty; economics; recommendation có điều kiện; monitoring/rollback owner và review date.

## 24. Kết luận

**Chuyển một vấn đề kinh doanh thành analysis plan và metric dictionary** bắt đầu bằng quyết định cần hỗ trợ, không bắt đầu bằng việc truy vấn mọi bảng có sẵn. Decision brief làm rõ owner, options, deadline và guardrails. Analysis plan chuyển vấn đề thành câu hỏi, hypotheses, population, unit, methods, data requirements, QA, deliverables và acceptance criteria. Metric dictionary khóa numerator, denominator, grain, time window, exclusions, source, aggregation, owner và caveats để các nhóm tính cùng một chỉ số.

Trong fixture giả lập, payment success 24h giảm từ **90% ở W18 xuống 80% ở W21**, trong khi cancellation 30d tăng từ **5% lên 8%**. Đây là tín hiệu cần điều tra, chưa xác định nguyên nhân. Kế hoạch tách metric validation, trend, provider/platform/failure diagnostics, root-cause investigation và causal validation nếu cần thử fallback. Checkout-level payment success và booking-level cancellation có grain khác nhau; payment retries phải được aggregate về checkout trước khi tính, còn cancellation cần đủ 30 ngày follow-up.

Một project hoàn chỉnh bàn giao decision brief, analysis plan, metric dictionary, data inventory, QA/reconciliation, analysis artifacts, decision memo và monitoring plan. Kết luận cần tách **finding, interpretation và recommendation**, nêu uncertainty, assumptions, trade-offs và điều kiện hành động. Khi làm đúng các bước này, DATA_ANALYTICS biến câu hỏi kinh doanh thành **kế hoạch phân tích có thể kiểm chứng và khuyến nghị có căn cứ cho quyết định thực tế**.

