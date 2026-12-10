# Khoanh vùng thời điểm bắt đầu suy giảm chất lượng

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Phân biệt **thời điểm suy giảm bắt đầu**, **thời điểm đánh giá**, **thời điểm hệ thống phát cảnh báo** và **thời điểm con người nhận sự cố**.
2. Xác định **grain thời gian, source population, numerator, denominator, rule version, snapshot cutoff và watermark** của phép đo.
3. Tìm **last-known-good / first-known-bad** và báo khoảng onset có độ phân giải phù hợp, thay vì công bố một giây bắt đầu thiếu chứng cứ.
4. So sánh trước/sau với **baseline phù hợp seasonality, cohort, source, partition và dữ liệu đối chứng**, phát hiện các change-point.
5. Phân biệt suy giảm dữ liệu thật với **monitor outage, thay rule, thiếu reference, backfill, late records, thay đổi traffic mix hoặc mẫu quá nhỏ**.
6. Tạo truy vấn **PostgreSQL** tính tỷ lệ, khoanh vùng giờ đầu tiên vi phạm, phát hiện chuỗi breach liên tiếp, đối chiếu nguồn và xác định phạm vi ảnh hưởng.
7. Viết **Java 17** thực hiện cùng logic trên bộ dữ liệu vàng.
8. Giải thích các mốc khác nhau giữa validity và timeliness trong một sự cố và không suy nguyên nhân chỉ từ correlation.
9. Lập timeline điều tra, giả thuyết, chứng cứ raw, corrective action, xác minh phục hồi và báo cáo postmortem.
10. Áp dụng tư duy DATA_QUALITY để giữ riêng sáu chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**.

## 1. “Từ khi nào chất lượng bắt đầu xấu đi?” là câu hỏi về bằng chứng

Trong chương **Điều tra nguyên nhân** của dịch vụ **DATA_QUALITY**, một dashboard cho thấy validity giảm còn 84% vẫn chưa trả lời: *lỗi bắt đầu khi nào, ở nguồn nào, rule nào, vì sao và mức độ tin cậy của kết luận?*

Giả sử hệ thống thông báo lúc **17:10 UTC** rằng trong dữ liệu đơn hàng vùng NORTH, kiểu `amount_vnd` sai nhiều hơn bình thường. Một bản deploy producer xảy ra lúc **13:50 UTC**. On-call không nên khẳng định sự cố bắt đầu lúc17:10 hoặc mặc nhiên quy lỗi cho deploy chỉ dựa vào các timestamp này.

Một câu trả lời có trách nhiệm phải nêu:

- **Observable onset:** cửa sổ sớm nhất được xác nhận suy giảm.
- **Last confirmed good:** cửa sổ tốt liền trước, với cùng metric contract.
- **Detection time:** lúc monitor báo động, khác onset.
- **Affected cohort:** dataset, source, region, partition, producer/rule version.
- **Evidence:** raw/manifest/reference/run ID, số đếm, cutoff, trạng thái FINAL.
- **Uncertainty:** giới hạn độ phân giải và nguyên nhân chưa được chứng minh.
- **Next action:** kiểm nghiệm giả thuyết, xử lý nguồn, kiểm tra phục hồi, phiên bản hóa kết quả.

### 1.1. Phân biệt lỗi đầu tiên với suy giảm chất lượng

Một nguồn ổn định có thể có tỷ lệ sai kiểu **1%**. Vì vậy:

| Mốc | Ý nghĩa |
|---|---|
| **First erroneous record** | Bản ghi lỗi đầu tiên trong lịch sử quan sát được |
| **First threshold breach** | Cửa sổ đầu tiên tỷ lệ lỗi vượt ngưỡng policy |
| **Statistical change-point** | Dấu hiệu thay đổi quá trình sinh dữ liệu |
| **First monitoring alert** | Thời gian đủ điều kiện trigger cảnh báo |
| **Root cause onset** | Lúc điều kiện gây lỗi phát sinh, có thể trước first observed breach |
| **First successful remediation** | Lúc chứng cứ cho thấy rủi ro đã giảm sau sửa |
| **Incident closure** | Lúc owner xác minh/duyệt đóng, thường muộn hơn remediation |

Trong bài này trước giờ14 NORTH **đã có một bản sai kiểu trong mỗi 100 bản/giờ**. Do đó kết luận là **bắt đầu suy giảm bất thường ở giờ14**, không phải “trước 14 tuyệt đối không có lỗi”.

### 1.2. Ba mức phát biểu nhân quả

1. **Quan sát:** NORTH invalid rate tăng từ 1% lên12% trong cửa sổ [14:00,15:00).
2. **Liên hệ thời gian:** producer NORTH chuyển v2.3→v2.4 lúc13:50; SOUTH không tăng.
3. **Căn cứ nhân quả:** mã serializer v2.4 và raw records chứng minh `amount_vnd` đổi number→string, test canary tái hiện, rollback/forward fix xóa lỗi, các khả năng khác được xem xét.

Bảng tỷ lệ + deployment log chỉ hỗ trợ (1) và gợi ý (2), **chưa đủ để tự khẳng định (3)**.

## 2. Năm loại thời gian không được đánh đồng

| Timestamp | Diễn giải | Lưu ý khi điều tra |
|---|---|---|
| `event_at` | Lúc nghiệp vụ ghi nhận sự kiện | Có thể clock lệch, timezone, out-of-order |
| `source_committed_at` | Lúc producer ghi/xác nhận event | Transaction, queue, batch source |
| `ingested_at` | Lúc pipeline nhận event | Network lag, retry, queue |
| `evaluated_at` | Lúc rule đo được data | Scheduler, watermark, reference readiness |
| `alert_created_at` | Lúc detector phát cảnh báo | Consecutive windows và delay |
| `incident_ack_at` | Lúc owner nhận xử lý | SLA con người, không phải onset dữ liệu |

Một sự cố **source serializer** nên ưu tiên so theo event/source commit timestamps. Một sự cố **consumer parser** cần kiểm ingestion/processing và job run. Giữ nhiều clock để có thể phân biệt chứ không chọn trục thuận tiện rồi quên phần còn lại.

### 2.1. Cửa sổ nửa mở và múi giờ

Bộ ví dụ chia theo UTC thành:

\[
W_h=[h{:}00,(h+1){:}00).
\]

Event tại đúng15:00 thuộc W15, không thuộc W14. Quy ước này tránh một event bị đếm ở hai giờ.

Nếu chỉ có hourly counters, một record sai nào đó bên trong W14 có thể xuất hiện tại14:00:01 hoặc14:59:59. **Không suy chính xác tới giây** từ một hàng aggregate.

### 2.2. Watermark / FINAL khác trạng thái “đã thấy một ít data”

Bài giả định:

\[
finalized\_at = window\_start + 70\ \mathrm{minutes}.
\]

Như vậy W14 [14,15) chỉ FINAL ở15:10, W15 ở16:10, W16 ở17:10. Đây là policy giả lập: trong hệ thống thực, chỉ FINAL khi đủ source manifest, điều kiện lateness/watermark và reference cần thiết.

- `PARTIAL`: denominator chưa chốt, không khẳng định first breach.
- `FINAL`: đủ nghĩa nghiệp vụ để so cùng-window.
- `ERROR_EVALUATING`: monitor lỗi, không coi data healthy/invalid.
- `UNKNOWN_REFERENCE`: thiếu chứng cứ accuracy, không tự tính 100%.

### 2.3. Detection lag và onset interval

Alert policy của ví dụ là **ba cửa sổ FINAL liên tiếp** vượt ngưỡng validity tại cùng region. Nếu W14, W15 và W16 vi phạm, W16 FINAL lúc17:10 → alert phát **17:10**.

Onset từ hourly evidence nằm trong:

\[
T_{\mathrm{onset}}\in[14{:}00,15{:}00).
\]

Trễ từ **đầu cửa sổ onset** đến alarm là190 phút. Nếu xét onset thực tế chưa biết trong W14 thì độ trễ thuộc khoảng **hơn130 phút đến190 phút**. Đây là giới hạn tính từ độ phân giải giờ, không phải timestamp lỗi đầu tiên.

### 2.4. Khi event-time khác processing-time

Backfill lúc17:00 có thể nạp nhiều event đã xảy ra lúc14:00. Nếu vẽ lỗi theo ingestion time, ta tưởng onset17:00; nếu vẽ theo event time, first bad window14:00. Cần kiểm hai series và thời điểm source committed. Đừng tự quy dữ liệu đến muộn là dữ liệu không hợp lệ; **timeliness** có rule deadline riêng.

## 3. Khoanh vùng theo từng chiều chất lượng

| Chiều DATA_QUALITY | Tín hiệu regression | Trục/scope đầu tiên nên xem |
|---|---|---|
| **Completeness** | Không đủ keys trong manifest expected | Expected universe, source partitions, cutoff |
| **Validity** | Kiểu JSON đổi number→string, enum sai | Producer/schema/rule version, field path |
| **Accuracy** | Tiền/số lượng lệch ledger chuẩn | Reference snapshot độc lập, as-of |
| **Consistency** | Status và amount mâu thuẫn | Cross-field/business rules, transformations |
| **Uniqueness** | Retries/keys trùng bất thường | Source event ledger, idempotency |
| **Timeliness** | Queue lag tăng, event quá deadline | Event/ingest clock, watermark, run ID |

**Mỗi chiều có thể có onset khác nhau.** Trong bộ mẫu:
- Validity NORTH vi phạm từ **W14**.
- Timeliness NORTH vi phạm từ **W16**.
- Completeness không suy giảm trong fixture.
- Accuracy không có reference source-of-truth trong fixture nên **NOT_ASSESSED**, không giả tạo tỷ lệ.

Mỗi metric cần **numerator/denominator + sample count + scope + rule version**. Với validity:

\[
validity=\frac{physical\_rows-invalid\_rows}{physical\_rows}.
\]

Với timeliness:

\[
timeliness=\frac{physical\_rows-late\_rows}{physical\_rows}.
\]

Với completeness, nếu có independent manifest:

\[
completeness=\frac{matched\_expected\_keys}{expected\_keys}.
\]

Không được dùng physical/expected để báo completeness>100% khi duplicate làm số hàng vật lý phình to. Accuracy phải đi cùng **reference coverage**, nếu không numerator/denominator được đánh giá có thể che phần chưa có bằng chứng.

### 3.1. Một metric chung có thể che dấu sự suy giảm

Giả sử NORTH tăng invalid nhưng SOUTH ổn định. Tỷ lệ invalid toàn stream trung bình có thể tăng từ1% lên6,5% trong W14, nhưng tổng hợp toàn doanh nghiệp qua nhiều vùng lớn khác có thể làm thay đổi này trông nhỏ. Vì vậy truy vấn onset phải giữ các cohort quan trọng, nhất là source, region, producer, event type, partition và schema version.

### 3.2. Tránh Simpson's paradox và thay đổi population

Nếu producer không hỏng nhưng traffic mix đổi từ các record dễ kiểm sang loại khó kiểm, overall validity có thể giảm dù tỷ lệ ở mỗi nhóm không thay đổi. Cần so cả:
- Per-cohort and overall rates.
- Numerator/denominator qua thời gian.
- Rule applicability và null/evidence coverage.
- Source/product mix và new producer cohorts.
- Same-version replay/re-evaluation trước khi tuyên bố regression.

## 4. Bảo toàn bằng chứng trước khi phân tích timeline

Khi alert đầu tiên xuất hiện, cần chụp lại:

| Evidence | Tại sao cần? |
|---|---|
| Alert ID, rule ID, trigger condition, severity | Biết chính xác monitor đo gì |
| Source/dataset ID, region, partition, event type | Giữ cohort, không mất vùng lỗi |
| Raw source pointer, immutable hash, source event IDs | Đối chiếu record-level và phát hiện retries |
| Event/source commit/ingest/evaluate/alert timestamps | Tách onset với detection |
| Manifest ID và population cutoff | Xác định expected universe, denominator |
| Reference snapshot và trạng thái available/final | Không biến UNKNOWN accuracy thành PASS |
| Rule/schema/policy version | Phát hiện thay rule làm trend giả |
| Deployment/feature flag/config timeline | Có giả thuyết nguồn cần kiểm |
| Monitor job/run, worker build, query version | Điều tra chính bộ đo |
| Watermark, late grace, snapshot revision | Phân biệt partial, FINAL và restatement |
| Owner/on-call, incident ID, first action | Truy trách nhiệm và SLA |

**Không sửa raw** hoặc sửa threshold trong khi đang điều tra mà không lưu before/after và rule version. Nếu backfill làm số hôm trước thay đổi, cần **snapshot revision + as-was-known/restated views**, không xóa kết quả đã kích hoạt alert.

### 4.1. Sàng lọc nguyên nhân thay thế

| Dấu hiệu | Có thể là | Kiểm chứng |
|---|---|---|
| Validity tăng lỗi nhưng raw không đổi | Rule/version thay | Shadow re-evaluate trên cùng raw |
| Tỷ lệ xấu chỉ ở một giờ partial | Denominator chưa FINAL | Chờ/kiểm manifest và watermark |
| Nhiều “lỗi” xuất hiện cùng processing minute | Backfill/queue | Xem event/source commit time |
| Accuracy đột ngột 0% | Reference lỗi hoặc hết hạn | API status và reference snapshot |
| Source traffic phân vùng khác hẳn | Composition/eligibility change | Group theo cohort/producer |
| Số bản rất ít | Random volatility | Confidence interval, sample minimum |
| Cả NORTH và SOUTH xấu cùng lúc | Shared transformation/monitor | Negative control và shared dependencies |
| Lỗi chỉ trong phiên bản producer mới | Producer regression có thể | Raw diff, code diff, canary/rollback |

Với **critical data elements**, có thể cần BLOCK publication ngay khi evidence thiếu, nhưng không nên nhầm hành động bảo thủ ấy với “đã chứng minh nguồn tạo dữ liệu sai”.

## 5. Last-known-good và first-known-bad

Giả sử metric validity NORTH có:

- W13 (13:00–14:00): **1/100 invalid**, FINAL, cùng rule version.
- W14 (14:00–15:00): **12/100 invalid**, FINAL, vượt threshold 5%.

Khi đó **last confirmed good = W13**, **first confirmed bad = W14**. Kết luận từ ảnh chụp theo giờ:

\[
T_{\mathrm{regression\ onset}}\in[14{:}00,15{:}00).
\]

Không được viết onset **14:00:00 chính xác** vì aggregate không lưu event lỗi đầu tiên trong W14. Muốn thu hẹp tới phút phải đọc các source records trong W14, kiểm trustworthiness của clocks và tái đánh giá theo bucket 5 phút (không chia đều dữ liệu một giờ để tự tạo điểm giả).

### 5.1. Nếu thiếu cửa sổ ngay trước?

Nếu W13 bị thiếu/ERROR, last good có thể là W12. Khi đó một regression có thể đã bắt đầu trong W13 hoặc W14; **uncertainty interval nới rộng**. Không điền W13=0 hoặc copy-forward W12 để đồ thị xanh liên tục.

Nếu có ba cửa sổ healthy, rồi hai UNKNOWN, rồi một breach, cần báo:

~~~text
last_good_window=W12
unknown_windows=W13,W14
first_bad_window=W15
onset_interval_wide=[13:00,16:00)
confidence=LOWER_DUE_TO_MISSING_EVIDENCE
~~~

Kết luận kiểu này không xác định được onset chính xác; đây là giới hạn của measurement, không phải thất bại cần che.

### 5.2. Điều kiện để binary search hợp lý

Từ phạm vi 24 giờ xuống giờ rồi xuống phút có thể làm bằng partition pruning và chia đôi **nếu** tình trạng lỗi sau điểm chuyển tương đối ổn định và có mẫu số đầy đủ. Nếu lỗi xuất hiện từng đợt, nhiều change points hoặc tự phục hồi, không được dùng một quyết định “nửa trái tốt” để xóa vĩnh viễn mọi đợt lỗi trong đó.

Với dữ liệu không monotonic, nên:
- Xem toàn bộ timeline có state/gap.
- Xác định **mọi** đoạn breach.
- Dùng bucketing nhỏ và record-level.
- Giữ hiệu lực rule/policy theo thời gian.
- Chia cohort tới khi lỗi tập trung đủ rõ.

## 6. Baseline, seasonality, volume và change-point

### 6.1. Baseline phải phù hợp

Trong bài, sáu giờ **08–13 cùng ngày** được dùng làm baseline minh họa. Nó cho invalid1/100 mỗi giờ NORTH và SOUTH, nên baseline rate **1%**.

Trong production, cần baseline:
- Cùng giờ trong ngày, cùng thứ/chu kỳ tuần và business calendar.
- Cùng vùng/source, record type, traffic mix.
- Cùng policy/rule/schema interpretation.
- Loại known outage/backfill hoặc dán nhãn.
- Ghi sample size và variability/interval uncertainty.
- Cân nhắc sự thay đổi eligibility và reference coverage.

Không nên suy baseline “bình thường thứ Hai” từ sáu giờ của một ngày bất kỳ. Dữ liệu học tập ở đây **không cung cấp lịch sử nhiều tuần**.

### 6.2. Threshold rule so với change-point

Ngưỡng vận hành ví dụ:

\[
\widehat p_{invalid}=\frac{invalid}{observed}
>0.05 \Rightarrow breach.
\]

Với timeliness:

\[
\widehat p_{on\ time}=\frac{observed-late}{observed}
<0.95 \Rightarrow breach.
\]

Hai điều kiện bằng nhau về mặt tỷ lệ khi cùng denominator, nhưng **đo hai tập lỗi khác nhau**, không được dùng lỗi validity để tính late.

Change-point detectors có thể dùng CUSUM, EWMA, Bayesian posterior, segmented models hoặc two-proportion tests. Chúng hữu ích với gradual drift, nhưng:
- False alerts tăng khi scan rất nhiều cohorts và rất nhiều candidate onset times.
- Cửa sổ có thể autocorrelation vì replay, session/user clusters.
- Độ nhạy phụ thuộc volume/sampling và baseline.
- Seasonality/rule change có thể gây dấu hiệu giả.
- Một p-value không chứng minh deploy gây lỗi.

### 6.3. Ví dụ CUSUM, chỉ mang tính phương pháp

Một dạng CUSUM minh họa:

\[
S_t=\max\{0,S_{t-1}+(\widehat p_t-p_0)-k\}
\]

với \(p_0\) baseline invalid rate, \(k\) mức drift được bỏ qua; báo động khi \(S_t>h\). Threshold \(h\) phải được hiệu chuẩn trên các cửa sổ lịch sử và false-alert budget.

**CUSUM không phải bộ detector chính của fixture**: ví dụ SQL/Java dùng một rule dễ kiểm là **ba giờ FINAL liên tiếp có invalid rate >5%**.

### 6.4. Số lượng lỗi và denominator đều quan trọng

NORTH ở baseline có 1/100=1%. Từ W14 đến W18 có invalid counts 12,15,18,18,20:

\[
12+15+18+18+20=83\quad\text{trên}\quad5\times100=500.
\]

Vì vậy incident invalid rate =**16,6%**, khác baseline **6/600=1%**. Tại cùng năm giờ SOUTH có 5/500=1%.

Một change-point gần deployment NORTH 13:50 là **giả thuyết mạnh**, nhưng vẫn cần sample raw và các controls để khẳng định nguyên nhân.

## 7. Hợp đồng dữ liệu thực hành

### 7.1. Giả lập, không phải dữ liệu vận hành

- Dataset: `orders_events` của dịch vụ DATA_QUALITY.
- Ngày UTC: **09/12/2026**.
- Grain: **region × event-time hour**.
- Regions: **NORTH, SOUTH**.
- Hours: 08:00–23:59 (16 cửa sổ mỗi vùng → **32 hàng**).
- Mỗi cửa sổ kỳ vọng 100 bản và quan sát100 bản; mọi denominator có đủ evidence, FINAL.
- Validity lỗi là `amount_vnd` không có JSON number type theo `dq-orders-v7`.
- Timeliness lỗi là record quá deadline của hợp đồng event-to-ingestion.
- Rule version ổn định: **dq-orders-v7** cho toàn bộ 32 hàng.
- Validity breach: `invalid/observed >5%`.
- Timeliness breach: `on-time/observed <95%`.
- Monitoring finalization: end+10 phút = window start+70 phút.
- Alert validity cần **3 cửa sổ FINAL liên tiếp** tại cùng region.
- NORTH producer v2.3 trước14; **v2.4 trong W14–W18**; rollback về v2.3 từ W19.
- SOUTH producer v2.3 ổn định.
- Log deployment NORTH v2.4 lúc13:50, rollback hoàn tất ở **19:00 UTC**.

Hai deployment logs là chứng cứ thời gian giả lập. Cột producer_version mô tả **dominant producer version của cohort theo giờ** trong demo; production cần lưu version **theo record** nếu chuyển đổi nằm giữa một cửa sổ.

### 7.2. Bảng tổng hợp vàng

| Hour UTC | NORTH invalid | SOUTH invalid | NORTH late | SOUTH late | NORTH producer |
|---|---:|---:|---:|---:|---|
| 08 | 1 | 1 | 2 | 2 | v2.3 |
| 09 | 1 | 1 | 2 | 2 | v2.3 |
| 10 | 1 | 1 | 2 | 2 | v2.3 |
| 11 | 1 | 1 | 2 | 2 | v2.3 |
| 12 | 1 | 1 | 2 | 2 | v2.3 |
| 13 | 1 | 1 | 2 | 2 | v2.3 |
| **14** | **12** | 1 | 3 | 2 | **v2.4** |
| **15** | **15** | 1 | 5 | 2 | v2.4 |
| **16** | **18** | 1 | **9** | 2 | v2.4 |
| **17** | **18** | 1 | **12** | 2 | v2.4 |
| **18** | **20** | 1 | **15** | 2 | v2.4 |
| 19 | 2 | 1 | 6 | 2 | v2.3 |
| 20 | 1 | 1 | 2 | 2 | v2.3 |
| 21 | 1 | 1 | 2 | 2 | v2.3 |
| 22 | 1 | 1 | 2 | 2 | v2.3 |
| 23 | 1 | 1 | 2 | 2 | v2.3 |

Tất cả invalid/late counts trong bảng là **trên 100 deliveries cho từng region-hour**. Một record có thể vừa invalid vừa late; không cộng hai số để suy số record khác nhau bị lỗi.

### 7.3. Golden results

| Câu hỏi | Kết quả mong đợi |
|---|---|
| Raw regional-hour aggregates | **32**, tổng observed **3.200** |
| Last confirmed good NORTH validity | **W13** |
| First breached NORTH validity | **W14 = [14:00,15:00)** |
| First breached NORTH timeliness | **W16 = [16:00,17:00)** |
| Timeliness W15 | **95%** đúng ngưỡng, PASS |
| Validity SOUTH breach | **0 cửa sổ** |
| Timeliness SOUTH breach | **0 cửa sổ** |
| First 3-window validity streak NORTH | **W14, W15, W16** |
| Alert after W16 finalized | **17:10 UTC** |
| Pre NORTH W08–W13 invalid | **6/600=1%** |
| Incident NORTH W14–W18 invalid | **83/500=16,6%** |
| Control SOUTH W14–W18 invalid | **5/500=1%** |
| Excess invalid NORTH vs baseline | **78 records** (ước tính, không phải danh sách keys) |
| Descriptive difference-in-differences | **+15,6 điểm phần trăm** |
| NORTH validity dưới breach threshold trở lại | **W19** (invalid2%) |
| NORTH validity trở về baseline rate | **W20** (invalid1%) |
| NORTH timeliness đạt SLO lại | **W20** (98% on time) |

### 7.4. Timeline đã biết và những gì chưa biết

| Time UTC | Evidence | Cách diễn giải |
|---|---|---|
| 13:50 | Producer NORTH bắt đầu v2.4 | Candidate causal change |
| W14 | NORTH 12/100 invalid | First confirmed validity breach |
| 15:10 | W14 FINAL | Lúc có thể khẳng định kết quả W14 |
| W16 | NORTH 9/100 late | First confirmed timeliness breach |
| 17:10 | W16 FINAL, alert ba giờ validity | Detection, **không phải onset** |
| 19:00 | Rollback producer về v2.3 | Candidate remediation |
| W19 | NORTH invalid2%, on-time94% | Validity dưới ngưỡng, timeliness còn breach |
| W20 | NORTH invalid1%, on-time98% | Trở lại baseline/đạt SLO |

**Không khẳng định timeliness suy giảm do cùng deployment** từ bảng này. Cần queue lag, source commit/ingestion timestamps và khả năng retry; một root cause có thể dẫn đến nhiều tín hiệu trễ, nhưng cũng có thể là hai sự cố độc lập.

## 8. Quy trình điều tra trước khi sửa nguồn

~~~mermaid
flowchart TD
    A["DQ alert / anomaly"] --> B["Freeze source, rules, cutoff, alert evidence"]
    B --> C{"Measurements FINAL and comparable?"}
    C -->|No| X["UNKNOWN/ERROR: restore evidence"]
    C -->|Yes| D["Choose one metric and denominator"]
    D --> E["Last good / first bad window"]
    E --> F["Baseline & preceding/following windows"]
    F --> G["Segment by region, producer, partition"]
    G --> H["Negative control + deployment timeline"]
    H --> I{"Record-level proof exists?"}
    I -->|No| J["Hypothesis; test serializer, canary, replay"]
    I -->|Yes| K["Document root cause and scope"]
    J --> K
    K --> L["Remediate with versions, keep raw"]
    L --> M["Validate recovery, downstream impact"]
    M --> N["Approval / restatement / close incident"]
~~~

Nguyên tắc **bắt đầu từ lỗi được đo**:

1. Xác định rule cụ thể: JSON type của `amount_vnd`.
2. Xác nhận W13 healthy, W14 bad, cả hai FINAL/cùng rule version.
3. Phân theo region: NORTH xấu, SOUTH ổn.
4. Phân producer version: v2.4 xuất hiện đúng cohort NORTH W14–W18.
5. Lấy raw bad/healthy samples, kiểm serializer, code diff, schema change.
6. Kiểm timeliness W16 là một triệu chứng **xuất hiện muộn hơn**.
7. Theo dõi W19, W20 tách riêng validity và timeliness.
8. Xác minh completeness/uniqueness/accuracy evidence để phát hiện tác động khác.

## 9. Điều kiện để tuyên bố một onset đã được xác nhận

- [ ] Metric/rule, scope và denominator rõ.
- [ ] Last good và first bad được đo **cùng version**.
- [ ] Cả hai windows FINAL; manifest/reference sẵn sàng khi rule cần.
- [ ] Cửa sổ không bị gap/low-volume làm méo kết luận.
- [ ] So ngưỡng trên tỷ lệ thật, không ROUND trước.
- [ ] Event-time/ingestion-time đã tách rõ, timezone thống nhất.
- [ ] Mẫu dữ liệu và filters/eligibility nhất quán.
- [ ] Có khoảng onset và độ phân giải, không bịa một giây chính xác.
- [ ] Có negative controls hoặc kiểm giả thuyết common dependency.
- [ ] Có đường truy vết từ số liệu xuống source records/deployments.
- [ ] Nếu phát biểu về nguyên nhân, có chứng cứ **ngoài tương quan timestamp**.

Khi thiếu các điều kiện trọng yếu, dùng `SUSPECTED_ONSET / INSUFFICIENT_EVIDENCE`; với CDE cần thiết có thể **HOLD publication** trong khi vẫn điều tra.

## 10. PostgreSQL: dựng bộ dữ liệu thời gian có thể tái lập

Các lệnh dưới đây dùng **PostgreSQL 14+**, chạy theo thứ tự trong **cùng một session**. Tất cả bảng/view là `TEMP`, chỉ làm việc trên dữ liệu giả lập của bài. Không chạy trên bảng production.

### 10.1. Bảng region-hour và ràng buộc dữ liệu

~~~sql
CREATE TEMP TABLE dq_rca_hourly (
    window_start TIMESTAMPTZ NOT NULL,
    region TEXT NOT NULL
      CHECK (region IN ('NORTH','SOUTH')),
    expected_events INTEGER NOT NULL
      CHECK (expected_events>0),
    observed_events INTEGER NOT NULL
      CHECK (observed_events>=0),
    invalid_amount_type INTEGER NOT NULL
      CHECK (invalid_amount_type>=0),
    late_events INTEGER NOT NULL
      CHECK (late_events>=0),
    producer_version TEXT NOT NULL,
    rule_version TEXT NOT NULL,
    evaluation_state TEXT NOT NULL
      CHECK (evaluation_state IN (
          'FINAL','PARTIAL','ERROR_EVALUATING'
      )),
    PRIMARY KEY (region,window_start),
    CHECK (invalid_amount_type<=observed_events),
    CHECK (late_events<=observed_events)
);

INSERT INTO dq_rca_hourly (
    window_start,region,
    expected_events,observed_events,
    invalid_amount_type,late_events,
    producer_version,rule_version,evaluation_state
)
VALUES
  (TIMESTAMPTZ '2026-12-09 08:00:00+00','NORTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 08:00:00+00','SOUTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 09:00:00+00','NORTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 09:00:00+00','SOUTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 10:00:00+00','NORTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 10:00:00+00','SOUTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 11:00:00+00','NORTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 11:00:00+00','SOUTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 12:00:00+00','NORTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 12:00:00+00','SOUTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 13:00:00+00','NORTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 13:00:00+00','SOUTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 14:00:00+00','NORTH',100,100,12,3,'v2.4','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 14:00:00+00','SOUTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 15:00:00+00','NORTH',100,100,15,5,'v2.4','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 15:00:00+00','SOUTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 16:00:00+00','NORTH',100,100,18,9,'v2.4','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 16:00:00+00','SOUTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 17:00:00+00','NORTH',100,100,18,12,'v2.4','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 17:00:00+00','SOUTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 18:00:00+00','NORTH',100,100,20,15,'v2.4','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 18:00:00+00','SOUTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 19:00:00+00','NORTH',100,100,2,6,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 19:00:00+00','SOUTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 20:00:00+00','NORTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 20:00:00+00','SOUTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 21:00:00+00','NORTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 21:00:00+00','SOUTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 22:00:00+00','NORTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 22:00:00+00','SOUTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 23:00:00+00','NORTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 23:00:00+00','SOUTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL');
~~~

Định nghĩa của hai cột lỗi độc lập:
- `invalid_amount_type` đếm physical records có kiểu JSON không đáp ứng hợp đồng `$.amount_vnd`.
- `late_events` đếm records đến sau deadline theo source event-time policy.
- Một record có thể đồng thời invalid và late.
- `expected_events=observed_events=100` trong **fixture này**; production phải lấy expected từ manifest độc lập và kiểm duplicate/unique matching đúng grain.

### 10.2. Kiểm tra row conservation và dữ liệu giả lập

~~~sql
SELECT
    COUNT(*) AS region_hour_rows,
    COUNT(DISTINCT window_start) AS hourly_windows,
    COUNT(DISTINCT region) AS regions,
    SUM(expected_events) AS expected_events,
    SUM(observed_events) AS observed_events,
    SUM(invalid_amount_type) AS invalid_records,
    SUM(late_events) AS late_records,
    COUNT(DISTINCT rule_version) AS rule_versions,
    COUNT(*) FILTER (
        WHERE evaluation_state<>'FINAL'
    ) AS unfinished_windows
FROM dq_rca_hourly;
~~~

Kỳ vọng:

~~~text
region_hour_rows=32
hourly_windows=16
regions=2
expected_events=3200
observed_events=3200
invalid_records=111
late_records=102
rule_versions=1
unfinished_windows=0
~~~

**Lưu ý:** 111 invalid records là tổng đếm theo các regional-hour rows; trong dữ liệu thật cần stable event identities và dedup policy nếu một event có thể hiện diện trong nhiều windows hoặc replay.

### 10.3. View đánh giá các cửa sổ FINAL

~~~sql
CREATE TEMP VIEW dq_rca_measures AS
SELECT
    h.*,
    h.window_start+INTERVAL '1 hour' AS window_end,
    h.window_start+INTERVAL '70 minutes'
        AS finalized_at,
    h.invalid_amount_type::NUMERIC
      / NULLIF(h.observed_events,0)
        AS invalid_ratio,
    (h.observed_events-h.invalid_amount_type)::NUMERIC
      / NULLIF(h.observed_events,0)
        AS validity_ratio,
    (h.observed_events-h.late_events)::NUMERIC
      / NULLIF(h.observed_events,0)
        AS timeliness_ratio,
    CASE
      WHEN h.evaluation_state<>'FINAL'
        OR h.observed_events=0 THEN NULL
      ELSE
        h.invalid_amount_type::NUMERIC
          /h.observed_events > 0.05
    END AS validity_breach,
    CASE
      WHEN h.evaluation_state<>'FINAL'
        OR h.observed_events=0 THEN NULL
      ELSE
        (h.observed_events-h.late_events)::NUMERIC
          /h.observed_events < 0.95
    END AS timeliness_breach
FROM dq_rca_hourly AS h;
~~~

SQL `NULL` của boolean breach ở đây nghĩa là **chưa thể đánh giá được**, không phải `FALSE/healthy`. Trên fixture không có trường hợp đó; negative tests bên dưới sẽ phân biệt.

**Dùng NUMERIC và so trước khi ROUND**: ở W15, NORTH có 5 late trên100 nên on-time95%, **không breach**; W16 có 9 late nên on-time91%, breach.

### 10.4. Profile theo cohort và cửa sổ

~~~sql
SELECT
    region,
    window_start,
    producer_version,
    invalid_amount_type,
    observed_events,
    ROUND(100*invalid_ratio,2) AS invalid_pct,
    ROUND(100*validity_ratio,2) AS validity_pct,
    ROUND(100*timeliness_ratio,2) AS timeliness_pct,
    validity_breach,
    timeliness_breach,
    finalized_at
FROM dq_rca_measures
ORDER BY window_start,region;
~~~

Nhìn theo region làm rõ NORTH thay đổi từ W14, trong khi SOUTH không đổi. Không lấy `AVG(invalid_ratio)` giữa các nguồn khi volume khác nhau mà không nêu mục đích: phép tỷ lệ chung muốn tính **theo physical rows** thì dùng `SUM(invalid)::NUMERIC/SUM(observed)`.

## 11. PostgreSQL: first bad, last good và khoảng onset

### 11.1. First validity breach theo region

~~~sql
WITH regions AS (
    SELECT DISTINCT region
    FROM dq_rca_measures
), first_bad AS (
    SELECT
        region,
        MIN(window_start) FILTER (
            WHERE validity_breach IS TRUE
        ) AS first_bad_window
    FROM dq_rca_measures
    GROUP BY region
)
SELECT
    r.region,
    f.first_bad_window,
    CASE WHEN f.first_bad_window IS NOT NULL
      THEN f.first_bad_window+INTERVAL '1 hour'
    END AS onset_interval_upper_exclusive
FROM regions AS r
JOIN first_bad AS f ON f.region=r.region
ORDER BY r.region;
~~~

Kỳ vọng NORTH `2026-12-09 14:00+00`, SOUTH **NULL** (không thấy breach trong 16 cửa sổ đã đánh giá). **NULL ở SOUTH không chứng minh mọi thời kỳ trước/sau đều healthy**.

### 11.2. Last confirmed good ngay trước first bad

~~~sql
WITH first_bad AS (
  SELECT
    region,
    MIN(window_start) FILTER (
      WHERE validity_breach IS TRUE
    ) AS first_bad
  FROM dq_rca_measures
  GROUP BY region
)
SELECT
    f.region,
    f.first_bad,
    g.window_start AS immediately_prior_window,
    g.validity_breach AS prior_window_breach,
    CASE
      WHEN f.first_bad IS NULL
        THEN 'NO_BREACH_OBSERVED'
      WHEN g.window_start IS NULL
        THEN 'GAP_OR_UNOBSERVED_PREDECESSOR'
      WHEN g.validity_breach IS FALSE
        THEN 'BRACKET_CONFIRMED'
      ELSE 'PREDECESSOR_NOT_CONFIRMED_GOOD'
    END AS onset_bracket_status
FROM first_bad AS f
LEFT JOIN dq_rca_measures AS g
  ON g.region=f.region
 AND g.window_start=f.first_bad-INTERVAL '1 hour'
ORDER BY f.region;
~~~

Kỳ vọng NORTH: first_bad W14, prior W13, prior breach FALSE, **BRACKET_CONFIRMED**. Với SOUTH: NO_BREACH_OBSERVED.

Nếu thiếu W13 hoặc W13 còn PARTIAL/ERROR, **không tự gán W13 tốt**. Phải tìm earlier last-known-good và nới uncertainty interval theo khoảng không có chứng cứ.

### 11.3. So onset validity và timeliness riêng

~~~sql
SELECT
    region,
    MIN(window_start) FILTER (
        WHERE validity_breach IS TRUE
    ) AS first_validity_breach,
    MIN(window_start) FILTER (
        WHERE timeliness_breach IS TRUE
    ) AS first_timeliness_breach
FROM dq_rca_measures
GROUP BY region
ORDER BY region;
~~~

Kỳ vọng:

~~~text
NORTH first_validity_breach=2026-12-09 14:00 UTC
NORTH first_timeliness_breach=2026-12-09 16:00 UTC
SOUTH first_validity_breach=NULL
SOUTH first_timeliness_breach=NULL
~~~

Không biến hai mốc thành một “onset chung” thiếu định nghĩa. Nếu consumer có một hard gate tập hợp, có thể lấy mốc sớm nhất **trong các critical rules**, nhưng vẫn phải lưu onset theo rule.

### 11.4. Cửa sổ hồi phục đầu tiên

Để đo **bắt đầu phục hồi** sau chuỗi suy giảm, cần xem first non-breached window **sau last confirmed breach**, đồng thời kiểm contiguous windows:

~~~sql
WITH last_bad AS (
    SELECT
        region,
        MAX(window_start) FILTER (
           WHERE validity_breach IS TRUE
        ) AS last_validity_bad,
        MAX(window_start) FILTER (
           WHERE timeliness_breach IS TRUE
        ) AS last_timeliness_bad
    FROM dq_rca_measures
    GROUP BY region
)
SELECT
    b.region,
    b.last_validity_bad+INTERVAL '1 hour'
      AS first_expected_validity_recovery_window,
    b.last_timeliness_bad+INTERVAL '1 hour'
      AS first_expected_timeliness_recovery_window
FROM last_bad AS b
WHERE b.region='NORTH';
~~~

Kỳ vọng validity recovery window **W19**, timeliness recovery **W20**. Truy vấn này tính **cửa sổ dự kiến ngay sau last breach**, vì vậy production cần kiểm nó có thật, FINAL và non-breached. Nếu chỉ dùng MAX(bad) mà missing following window thì không chứng minh phục hồi.

### 11.5. Đối chiếu recovery thực tế và return-to-baseline

~~~sql
SELECT
    region,
    window_start,
    invalid_amount_type,
    late_events,
    ROUND(100*invalid_ratio,2) AS invalid_pct,
    ROUND(100*timeliness_ratio,2) AS timeliness_pct,
    validity_breach,
    timeliness_breach
FROM dq_rca_measures
WHERE region='NORTH'
  AND window_start>=
      TIMESTAMPTZ '2026-12-09 18:00:00+00'
ORDER BY window_start;
~~~

- W18: invalid20%, on-time85% → cả hai còn BREACH.
- W19: invalid2%, on-time94% → validity **dưới ngưỡng**, timeliness **còn BREACH**.
- W20: invalid1% như baseline; on-time98% → cả hai đạt.
- W21–W23: các tỷ lệ ở mức nền.

Cần phân biệt **ngừng vi phạm threshold** với **trở lại đúng baseline**; W19 invalid2% không breach nhưng vẫn gấp đôi mức nền1%.

## 12. PostgreSQL: ba giờ liên tiếp, thời điểm alarm và detection lag

### 12.1. Vì sao cần kiểm tra cửa sổ **liên tiếp**?

Một detector kiểm `COUNT(*) FILTER (WHERE breached)>=3` trong 24 giờ không đồng nghĩa **ba giờ liên tiếp**, vì có thể W14 và W16 và W20 đều bad, xen kẽ healthy/UNKNOWN.

Ngay cả `LAG(breached)` cũng có nguy cơ sai nếu một giờ **bị thiếu**: hai row liền nhau trong bảng không nhất thiết sát nhau theo event time. Vì vậy cần:

1. Current, lag1, lag2 đều **TRUE** và FINAL.
2. Time difference giữa current/lag1/lag2 chính xác 1 và 2 giờ.
3. Rule version/policy và cohort không đổi.
4. Lúc alert không sớm hơn `finalized_at` của cửa sổ thứ ba.
5. Chọn **lần đầu tiên** chuỗi ba cửa sổ đủ điều kiện.

### 12.2. Truy vấn detector

~~~sql
WITH ordered AS (
    SELECT
        m.*,
        LAG(validity_breach,1) OVER w AS prev1_bad,
        LAG(validity_breach,2) OVER w AS prev2_bad,
        LAG(window_start,1) OVER w AS prev1_start,
        LAG(window_start,2) OVER w AS prev2_start,
        LAG(rule_version,1) OVER w AS prev1_rule,
        LAG(rule_version,2) OVER w AS prev2_rule
    FROM dq_rca_measures AS m
    WINDOW w AS (
        PARTITION BY region ORDER BY window_start
    )
), candidates AS (
    SELECT
        region,
        window_start-INTERVAL '2 hours'
          AS first_streak_window,
        window_start AS third_streak_window,
        finalized_at AS alert_at
    FROM ordered
    WHERE validity_breach IS TRUE
      AND prev1_bad IS TRUE
      AND prev2_bad IS TRUE
      AND prev1_start=window_start-INTERVAL '1 hour'
      AND prev2_start=window_start-INTERVAL '2 hours'
      AND rule_version=prev1_rule
      AND rule_version=prev2_rule
)
SELECT DISTINCT ON (region)
    region,
    first_streak_window,
    third_streak_window,
    alert_at,
    alert_at-first_streak_window
      AS alarm_lag_from_first_window_start
FROM candidates
ORDER BY region,alert_at;
~~~

Kỳ vọng đúng **một row**:

~~~text
region=NORTH
first_streak_window=2026-12-09 14:00 UTC
third_streak_window=2026-12-09 16:00 UTC
alert_at=2026-12-09 17:10 UTC
alarm_lag_from_first_window_start=03:10:00
~~~

**03:10:00** là từ *mốc start W14* tới lúc alert, không phải thời gian chậm từ timestamp của record lỗi đầu tiên. Với onset thật bất kỳ trong W14, lag từ onset có thể khác.

### 12.3. Alert trễ không có nghĩa W14 chưa từng bị lỗi

Kết quả detector chỉ hoàn thành lúc W16 FINAL. **Last known good và first bad** là một bài toán khác với **giờ đủ điều kiện báo động**. Sau khi phát alarm nên tìm ngược toàn bộ các FINAL windows chứ không chỉ truy vấn hiện tại.

Nếu policy giảm từ ba cửa sổ xuống một, alert có thể đến lúc W14 FINAL (15:10) **mà onset không đổi**. Đây là thay đổi monitor policy, không phải thay đổi dữ liệu nguồn.

## 13. PostgreSQL: baseline, incident, negative control và tác động

### 13.1. Chia các giai đoạn không chồng nhau

- **BASELINE**: W08–W13, sáu cửa sổ mỗi vùng.
- **REGRESSION**: W14–W18, năm cửa sổ mỗi vùng.
- **RECOVERY**: W19–W23, năm cửa sổ mỗi vùng.

Tất cả dùng interval nửa mở; mốc 14:00 thuộc REGRESSION, 19:00 thuộc RECOVERY.

~~~sql
CREATE TEMP VIEW dq_rca_periods AS
SELECT
    m.*,
    CASE
      WHEN window_start<
        TIMESTAMPTZ '2026-12-09 14:00:00+00'
        THEN 'BASELINE'
      WHEN window_start<
        TIMESTAMPTZ '2026-12-09 19:00:00+00'
        THEN 'REGRESSION'
      ELSE 'RECOVERY'
    END AS phase
FROM dq_rca_measures AS m;
~~~

### 13.2. Cộng numerator và denominator trước khi chia

~~~sql
SELECT
    region,
    phase,
    COUNT(*) AS hour_windows,
    SUM(observed_events) AS physical_rows,
    SUM(invalid_amount_type) AS invalid_rows,
    SUM(late_events) AS late_rows,
    ROUND(
      100*SUM(invalid_amount_type)::NUMERIC
      /NULLIF(SUM(observed_events),0),2
    ) AS invalid_pct,
    ROUND(
      100*(SUM(observed_events)-SUM(late_events))::NUMERIC
      /NULLIF(SUM(observed_events),0),2
    ) AS on_time_pct
FROM dq_rca_periods
GROUP BY region,phase
ORDER BY region,phase;
~~~

Kỳ vọng:

| Region | Phase | Hours | Observed | Invalid | Late | Invalid % | On-time % |
|---|---|---:|---:|---:|---:|---:|---:|
| NORTH | BASELINE | 6 | 600 | 6 | 12 | 1,00% | 98,00% |
| NORTH | REGRESSION | 5 | 500 | **83** | **44** | **16,60%** | 91,20% |
| NORTH | RECOVERY | 5 | 500 | 6 | 14 | 1,20% | 97,20% |
| SOUTH | BASELINE | 6 | 600 | 6 | 12 | 1,00% | 98,00% |
| SOUTH | REGRESSION | 5 | 500 | 5 | 10 | 1,00% | 98,00% |
| SOUTH | RECOVERY | 5 | 500 | 5 | 10 | 1,00% | 98,00% |

**Không** gọi recovery 1,20% là đúng 1,00% của baseline: trong W19 NORTH còn 2 invalid, dù mức chung giai đoạn phục hồi đã giảm nhiều.

### 13.3. Excess invalid count, ý nghĩa và giới hạn

Nếu tỷ lệ nền NORTH là 1% và có 500 records trong W14–W18:

\[
E[\mathrm{invalid\ at\ baseline}]=500\times0.01=5.
\]

Thực tế có 83 invalid, chênh:

\[
83-5=\mathbf{78\ excess\ invalid\ records}.
\]

Đây là **ước lượng excess count theo baseline**, không phải danh sách 78 record IDs xác thực. Nếu traffic mix khác, exposure thay đổi, hoặc baseline1% không ổn định, excess 78 cần báo với giả định.

### 13.4. Difference-in-differences như một đối chiếu mô tả

Tính phần thay đổi invalid rate:

\[
\Delta_N=16.6\%-1.0\%=\mathbf{+15.6\ pp}.
\]

\[
\Delta_S=1.0\%-1.0\%=0\ \mathrm{pp}.
\]

\[
\mathrm{DiD}=\Delta_N-\Delta_S=\mathbf{15.6\ pp}.
\]

SQL:

~~~sql
WITH rate_by_phase AS (
    SELECT
        region,phase,
        SUM(invalid_amount_type)::NUMERIC
          /NULLIF(SUM(observed_events),0)
          AS invalid_rate
    FROM dq_rca_periods
    WHERE phase IN ('BASELINE','REGRESSION')
    GROUP BY region,phase
), changes AS (
    SELECT
        region,
        MAX(invalid_rate) FILTER (
          WHERE phase='REGRESSION'
        ) -
        MAX(invalid_rate) FILTER (
          WHERE phase='BASELINE'
        ) AS rate_change
    FROM rate_by_phase
    GROUP BY region
)
SELECT
    ROUND(
      100*(
        MAX(rate_change) FILTER (
          WHERE region='NORTH'
        ) -
        MAX(rate_change) FILTER (
          WHERE region='SOUTH'
        )
      ),2
    ) AS difference_in_differences_pp
FROM changes;
~~~

Kỳ vọng **15.60** điểm phần trăm.

**Giới hạn:** đây là một phép **DiD mô tả**, không phải nghiên cứu nhân quả đầy đủ. DiD causal cần giả định về parallel trends, không có can thiệp chéo/spillovers, ổn định đo lường và so sánh các nhóm. Chỉ sáu giờ baseline trong một ngày chưa chứng minh những giả định đó.

### 13.5. Negative control SOUTH

SOUTH có cùng rule v7, cùng số physical records theo giờ nhưng producer ổn định v2.3; không có validity/timeliness breach. Đây là **negative control hữu ích** chống giả thuyết “mọi dataset đều bị hỏng bởi một rule change chung”.

Nhưng SOUTH có thể khác upstream, payload mix hoặc cách định tuyến, nên việc SOUTH ổn định **không loại trừ hoàn toàn** shared upstream hoặc monitor problem. Kiểm deployment scope và record-level metadata.

## 14. PostgreSQL: đối chiếu giả thuyết thay đổi phiên bản

### 14.1. Sự tương ứng producer version và lỗi

~~~sql
SELECT
    region,
    producer_version,
    MIN(window_start) AS first_window,
    MAX(window_start) AS last_window,
    SUM(observed_events) AS physical_rows,
    SUM(invalid_amount_type) AS invalid_rows,
    ROUND(
      100*SUM(invalid_amount_type)::NUMERIC
      /NULLIF(SUM(observed_events),0),2
    ) AS invalid_pct
FROM dq_rca_hourly
GROUP BY region,producer_version
ORDER BY region,producer_version;
~~~

Kỳ vọng:
- NORTH v2.4 chỉ nằm W14–W18, invalid83/500=16,6%.
- NORTH v2.3 ở W08–W13 và W19–W23, invalid12/1100≈1,09%.
- SOUTH v2.3 suốt 16 giờ, invalid16/1600=1%.

**Cảnh báo suy luận:** trong fixture, producer version và time window gần như trùng hoàn toàn. Nếu hệ thống có một thay đổi upstream khác cùng lúc, phép phân nhóm theo version **chưa tách được tác động của hai thay đổi**.

### 14.2. Thử khác biệt JSON type trên raw samples

Sau khi có quyền truy cập và kiểm raw source identity, có thể dùng câu SQL mô phỏng:

~~~sql
WITH raw_samples AS (
  SELECT
      'BEFORE'::TEXT AS cohort,
      '{"amount_vnd":100,"order_id":"O001"}'::JSONB
          AS payload
  UNION ALL
  SELECT
      'AFTER',
      '{"amount_vnd":"100","order_id":"O002"}'::JSONB
)
SELECT
    cohort,
    jsonb_typeof(payload->'amount_vnd')
      AS amount_json_type,
    payload->>'amount_vnd' AS amount_as_text
FROM raw_samples
ORDER BY cohort;
~~~

Kỳ vọng:
- BEFORE: JSON type `number`, text representation "100".
- AFTER: JSON type `string`, text representation "100".

**Cả hai có thể có cùng text value** khi dùng `->>`, nên kiểm tra bằng `payload->>'amount_vnd' ~ '^[0-9]+$'` không chứng minh JSON type đúng. Rule cần `jsonb_typeof` hoặc schema validator trước khi cast.

Hai mẫu ví dụ chứng minh *cơ chế lỗi có thể xảy ra*, không chứng minh v2.4 là nguồn lỗi thật khi chưa liên kết được với event IDs, producer build và deployment log xác thực.

### 14.3. Những chứng cứ nâng độ tin cậy của giả thuyết

1. Payload source commit sau deployment cho thấy số string-valued amounts tăng, so trước/sau cùng record type.
2. Code/serializer diff chỉ ra thay đổi biểu diễn `amount_vnd`.
3. Lỗi xảy ra ở source **trước** consumer parser và đúng metadata producer v2.4.
4. Canary replay cùng input trên v2.3/v2.4 có output khác đúng như dự đoán.
5. Rollback/forward fix giúp giảm lỗi với rule version không đổi, sau khi kiểm lag/backlog.
6. SOUTH giữ ổn định với cùng monitoring, nếu các cohort thực sự so sánh được.
7. Loại trừ rule update, reference outage, upstream mapping, traffic mix và schema negotiation.
8. Incident evidence có thể tái lập bằng test record-level được lưu version.

Một giả thuyết là “high confidence” phải giải thích vì sao, không chỉ dán nhãn CONFIRMED khi số liệu trông khớp.

## 15. SQL negative tests: gap, partial, đổi rule và tỷ lệ bị tính sai

### 15.1. Missing hour không được xem là healthy

Giả sử snapshot W13 NORTH bị thất lạc khỏi bảng quan sát:

~~~sql
WITH seen AS (
    SELECT *
    FROM dq_rca_measures
    WHERE NOT (
       region='NORTH'
       AND window_start=
         TIMESTAMPTZ '2026-12-09 13:00:00+00'
    )
), first_bad AS (
    SELECT
        MIN(window_start) AS first_bad
    FROM seen
    WHERE region='NORTH'
      AND validity_breach IS TRUE
)
SELECT
    f.first_bad,
    g.window_start AS immediate_prior_window
FROM first_bad AS f
LEFT JOIN seen AS g
  ON g.region='NORTH'
 AND g.window_start=f.first_bad-INTERVAL '1 hour';
~~~

Kỳ vọng first_bad vẫn W14 nhưng immediate prior = **NULL**. Không được báo interval onset chính xác W14 nếu W13 chưa có evidence; last confirmed good có thể là W12, nên khoảng bất định lớn hơn.

### 15.2. Không được phát alert 3-window xuyên qua gap

Giả sử W15 bị thiếu. Khi đó W14, W16, W17 là **ba hàng có validity breach**, nhưng **không** là ba cửa sổ giờ liền nhau. Detector ở mục 12 dùng `prev1_start/prev2_start` để từ chối chuỗi này.

Câu kiểm thử:

~~~sql
WITH seen AS (
  SELECT region,window_start,validity_breach
  FROM dq_rca_measures
  WHERE NOT (
     region='NORTH'
     AND window_start=
       TIMESTAMPTZ '2026-12-09 15:00:00+00'
  )
), x AS (
  SELECT *,
      LAG(window_start,1) OVER w AS prev1_start,
      LAG(window_start,2) OVER w AS prev2_start,
      LAG(validity_breach,1) OVER w AS prev1_bad,
      LAG(validity_breach,2) OVER w AS prev2_bad
  FROM seen
  WINDOW w AS (
    PARTITION BY region ORDER BY window_start
  )
)
SELECT
    window_start,
    validity_breach,
    prev1_bad,
    prev2_bad,
    (
      validity_breach IS TRUE
      AND prev1_bad IS TRUE
      AND prev2_bad IS TRUE
      AND prev1_start=window_start-INTERVAL '1 hour'
      AND prev2_start=window_start-INTERVAL '2 hours'
    ) AS is_verified_three_consecutive
FROM x
WHERE region='NORTH'
ORDER BY window_start;
~~~

Nếu W16 và W17 bad, chỉ từ W16/W17 và W18 có ba cửa sổ thực sự liên tiếp → alert có thể xảy ra muộn hơn. Đây là **kịch bản kiểm thử riêng**, không thay bộ 32 hàng vàng.

### 15.3. Partial/error không được biến thành FALSE

~~~sql
SELECT
    region,
    window_start,
    CASE
      WHEN window_start=
        TIMESTAMPTZ '2026-12-09 14:00:00+00'
       AND region='NORTH'
        THEN 'PARTIAL'
      ELSE evaluation_state
    END AS simulated_evaluation_state,
    CASE
      WHEN window_start=
        TIMESTAMPTZ '2026-12-09 14:00:00+00'
       AND region='NORTH'
        THEN NULL::BOOLEAN
      ELSE validity_breach
    END AS simulated_validity_breach
FROM dq_rca_measures
WHERE region='NORTH'
  AND window_start BETWEEN
      TIMESTAMPTZ '2026-12-09 13:00:00+00'
      AND
      TIMESTAMPTZ '2026-12-09 15:00:00+00'
ORDER BY window_start;
~~~

Trong negative test này, W14 không còn được **CONFIRMED**, dù raw invalid count là12. Không sửa source counts để phản ánh lỗi evaluator; cần ghi monitoring state và điều tra window finality.

### 15.4. Tránh chia/mapping sai population

Sai khi cửa sổ có duplicate hoặc chưa FINAL:

~~~sql
-- Không dùng khi expected khác observed, bị replay hoặc partial:
-- observed_events::numeric / expected_events AS completeness
~~~

Đúng là đo **matched expected unique keys/expected manifest keys**, với source manifest độc lập. Trong bài expected=observed=100 chỉ là đặc tính của fixture, không chứng minh metric định nghĩa ở production.

Đối với tỷ lệ validity chung nhiều cohort:

~~~sql
SELECT
    window_start,
    SUM(invalid_amount_type)::NUMERIC
      /NULLIF(SUM(observed_events),0)
      AS weighted_invalid_ratio_on_physical_rows
FROM dq_rca_hourly
GROUP BY window_start
ORDER BY window_start;
~~~

Đây là **pooled physical-row invalid rate**, khác `AVG(invalid_ratio)` nếu mỗi cohort có sample size khác. Không dùng một trung bình gộp để xác định onset của một nhóm ít volume nhưng critical.

## 16. Java 17: mô phỏng khoanh vùng onset từ cùng 32 fixture

### 16.1. Mục tiêu và ý nghĩa kiểm thử

Dịch vụ Java trong pipeline thường đánh giá rule theo record/window, còn SQL phục vụ điều tra ad hoc. Hai phía phải dùng cùng population, cutoff, rule và toán học. Ví dụ này dùng **thư viện chuẩn Java 17** (`record`, `BigDecimal`, `Instant`), không dùng `double` để so ngưỡng.

Chương trình dưới đây:
- Chứa **chính 32 bộ đếm từ INSERT SQL** của mục 10.
- Phân biệt `FINAL` với `PARTIAL/ERROR`; trạng thái breach `null` nghĩa UNKNOWN.
- So tỷ lệ chính xác trước khi định dạng phần trăm.
- Tìm last-good, first-bad, first 3 **consecutive finalized** validity breaches.
- Kiểm ngày giờ UTC, onset interval và alert 17:10.
- Kiểm các tổng baseline/regression/control/DiD và phát hiện gap.
- Thử negative case PARTIAL không thể là healthy chỉ vì chưa đánh giá.

Lưu tên `RcaOnsetExample.java` trong một project đã cài Java 17.

### 16.2. Mã Java độc lập

~~~java
import java.math.BigDecimal;
import java.math.MathContext;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

public final class RcaOnsetExample {
    private static final MathContext MC=MathContext.DECIMAL128;
    private static final BigDecimal MAX_INVALID=
        new BigDecimal("0.05");
    private static final BigDecimal MIN_TIMELY=
        new BigDecimal("0.95");

    record Hour(
        int h, String region, int expected, int observed,
        int bad, int late, String producer,
        String rule, String state
    ) {
        Instant start() {
            return LocalDateTime.of(2026,12,9,h,0)
                .toInstant(ZoneOffset.UTC);
        }
        Instant finalizedAt() {
            return start().plus(Duration.ofMinutes(70));
        }
    }

    record Checked(
        Hour source,
        BigDecimal invalidRatio,
        BigDecimal timelyRatio,
        Boolean invalidBreach,
        Boolean timelyBreach
    ) {}

    record Alarm(
        String region,
        int firstHour,
        int thirdHour,
        Instant emittedAt
    ) {}

    record Sum(
        int windows,
        long observed,
        long invalid,
        long late
    ) {
        BigDecimal invalidRate() {
            return divide(invalid,observed);
        }
    }

    static void require(boolean pass,String message) {
        if (!pass) {
            throw new IllegalStateException(message);
        }
    }

    static BigDecimal divide(long a,long b) {
        return b==0?null:
            BigDecimal.valueOf(a)
                .divide(BigDecimal.valueOf(b),MC);
    }

    static Checked evaluate(Hour x) {
        require(
            x.h()>=0 && x.h()<24,
            "Invalid hour "+x.h()
        );
        require(
            x.expected()>0 && x.observed()>=0
            && x.bad()>=0 && x.bad()<=x.observed()
            && x.late()>=0 && x.late()<=x.observed(),
            "Impossible numerator/denominator"
        );
        if (!"FINAL".equals(x.state())
            || x.observed()==0) {
            return new Checked(x,null,null,null,null);
        }
        BigDecimal invalid=divide(x.bad(),x.observed());
        BigDecimal timely=divide(
            x.observed()-x.late(),x.observed());
        return new Checked(
            x,invalid,timely,
            invalid.compareTo(MAX_INVALID)>0,
            timely.compareTo(MIN_TIMELY)<0
        );
    }

    static List<Hour> fixture() {
        return List.of(
            new Hour(8,"NORTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL"),
            new Hour(8,"SOUTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL"),
            new Hour(9,"NORTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL"),
            new Hour(9,"SOUTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL"),
            new Hour(10,"NORTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL"),
            new Hour(10,"SOUTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL"),
            new Hour(11,"NORTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL"),
            new Hour(11,"SOUTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL"),
            new Hour(12,"NORTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL"),
            new Hour(12,"SOUTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL"),
            new Hour(13,"NORTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL"),
            new Hour(13,"SOUTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL"),
            new Hour(14,"NORTH",100,100,12,3,"v2.4","dq-orders-v7","FINAL"),
            new Hour(14,"SOUTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL"),
            new Hour(15,"NORTH",100,100,15,5,"v2.4","dq-orders-v7","FINAL"),
            new Hour(15,"SOUTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL"),
            new Hour(16,"NORTH",100,100,18,9,"v2.4","dq-orders-v7","FINAL"),
            new Hour(16,"SOUTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL"),
            new Hour(17,"NORTH",100,100,18,12,"v2.4","dq-orders-v7","FINAL"),
            new Hour(17,"SOUTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL"),
            new Hour(18,"NORTH",100,100,20,15,"v2.4","dq-orders-v7","FINAL"),
            new Hour(18,"SOUTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL"),
            new Hour(19,"NORTH",100,100,2,6,"v2.3","dq-orders-v7","FINAL"),
            new Hour(19,"SOUTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL"),
            new Hour(20,"NORTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL"),
            new Hour(20,"SOUTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL"),
            new Hour(21,"NORTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL"),
            new Hour(21,"SOUTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL"),
            new Hour(22,"NORTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL"),
            new Hour(22,"SOUTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL"),
            new Hour(23,"NORTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL"),
            new Hour(23,"SOUTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL")
        );
    }

    static List<Checked> group(
        List<Hour> rows,String region
    ) {
        return rows.stream()
            .filter(x -> x.region().equals(region))
            .map(RcaOnsetExample::evaluate)
            .sorted(Comparator.comparingInt(x -> x.source().h()))
            .toList();
    }

    static Checked at(List<Checked> list,int h) {
        for (Checked x:list) {
            if (x.source().h()==h) return x;
        }
        return null;
    }

    static boolean breached(Checked x,boolean validity) {
        return x!=null && Boolean.TRUE.equals(
            validity?x.invalidBreach():x.timelyBreach());
    }

    static Checked firstBad(
        List<Checked> list,boolean validity
    ) {
        for (Checked x:list) {
            if (breached(x,validity)) return x;
        }
        return null;
    }

    static Checked immediateLastGood(
        List<Checked> list,
        Checked firstBad,
        boolean validity
    ) {
        if (firstBad==null) return null;
        Checked prior=at(list,firstBad.source().h()-1);
        if (prior==null) return null;
        Boolean state=validity
            ?prior.invalidBreach():prior.timelyBreach();
        return Boolean.FALSE.equals(state)?prior:null;
    }

    static Alarm firstThree(
        List<Checked> regionRows
    ) {
        for (int i=2;i<regionRows.size();i++) {
            Checked a=regionRows.get(i-2);
            Checked b=regionRows.get(i-1);
            Checked c=regionRows.get(i);
            if (!breached(a,true)
                || !breached(b,true)
                || !breached(c,true)) {
                continue;
            }

            if (b.source().h()!=a.source().h()+1
                || c.source().h()!=b.source().h()+1) {
                continue;
            }

            if (!a.source().rule().equals(
                    b.source().rule())
                || !b.source().rule().equals(
                    c.source().rule())) {
                continue;
            }

            return new Alarm(
                c.source().region(),
                a.source().h(),c.source().h(),
                c.source().finalizedAt()
            );
        }
        return null;
    }

    static Sum sum(
        List<Hour> rows,String region,
        int fromInclusive,int toExclusive
    ) {
        int windows=0;
        long observed=0,invalid=0,late=0;
        for (Hour x:rows) {
            if (!x.region().equals(region)
                || x.h()<fromInclusive
                || x.h()>=toExclusive) continue;
            windows++;
            observed+=x.observed();
            invalid+=x.bad();
            late+=x.late();
        }
        return new Sum(windows,observed,invalid,late);
    }

    static void equalRate(
        BigDecimal actual,String expected,String label
    ) {
        require(actual!=null && actual.compareTo(
            new BigDecimal(expected))==0,
            "Ratio mismatch "+label+": "+actual);
    }

    static void golden(List<Hour> rows) {
        require(rows.size()==32,"Expected 32 rows");
        Set<String> keys=new HashSet<>();
        long raw=0,bad=0,late=0;
        for (Hour x:rows) {
            require(keys.add(x.region()+"@"+x.h()),
                "Duplicate region-hour");
            require(x.expected()==100 && x.observed()==100,
                "Fixture population changed");
            require(x.rule().equals("dq-orders-v7")
                && x.state().equals("FINAL"),
                "Fixture rule/finality changed");
            raw+=x.observed();
            bad+=x.bad();
            late+=x.late();
        }
        require(raw==3200 && bad==111 && late==102,
            "Global fixture totals");

        List<Checked> north=group(rows,"NORTH");
        List<Checked> south=group(rows,"SOUTH");
        require(north.size()==16 && south.size()==16,
            "Region sample count");

        Checked firstV=firstBad(north,true);
        Checked firstT=firstBad(north,false);
        require(firstV!=null && firstV.source().h()==14,
            "First validity regression must be W14");
        require(firstT!=null && firstT.source().h()==16,
            "First timeliness regression must be W16");
        require(firstBad(south,true)==null
            && firstBad(south,false)==null,
            "SOUTH is a negative control");

        Checked lastGood=immediateLastGood(
            north,firstV,true);
        require(lastGood!=null && lastGood.source().h()==13,
            "Last-good/first-bad interval mismatch");
        equalRate(at(north,15).timelyRatio(),
            "0.95","W15 deadline boundary");
        require(!breached(at(north,15),false),
            "Equality at SLO must not breach");

        Alarm alarm=firstThree(north);
        require(alarm!=null
            && alarm.firstHour()==14
            && alarm.thirdHour()==16
            && alarm.emittedAt().equals(
                Instant.parse("2026-12-09T17:10:00Z")),
            "Alert timing mismatch");
        require(Duration.between(
            firstV.source().start(),
            alarm.emittedAt()).toMinutes()==190,
            "Detection lag from W14 start");

        require(breached(at(north,18),true)
            && breached(at(north,18),false),
            "Both metrics breach at W18");
        require(!breached(at(north,19),true)
            && breached(at(north,19),false),
            "Validity recovers earlier than timeliness");
        require(!breached(at(north,20),true)
            && !breached(at(north,20),false),
            "Both metrics recover at W20");
        equalRate(at(north,19).invalidRatio(),
            "0.02","W19 validity partial recovery");
        equalRate(at(north,20).invalidRatio(),
            "0.01","W20 baseline");

        Sum nPre=sum(rows,"NORTH",8,14);
        Sum nReg=sum(rows,"NORTH",14,19);
        Sum nRec=sum(rows,"NORTH",19,24);
        Sum sPre=sum(rows,"SOUTH",8,14);
        Sum sReg=sum(rows,"SOUTH",14,19);
        require(nPre.windows()==6 && nPre.observed()==600
            && nPre.invalid()==6,
            "NORTH baseline");
        require(nReg.windows()==5 && nReg.observed()==500
            && nReg.invalid()==83 && nReg.late()==44,
            "NORTH regression");
        require(nRec.windows()==5 && nRec.observed()==500
            && nRec.invalid()==6 && nRec.late()==14,
            "NORTH recovery");
        require(sPre.invalid()==6 && sPre.observed()==600
            && sReg.invalid()==5 && sReg.observed()==500,
            "SOUTH control");
        equalRate(nPre.invalidRate(),"0.01","baseline");
        equalRate(nReg.invalidRate(),"0.166","regression");
        equalRate(sReg.invalidRate(),"0.01","control");
        require(nReg.invalid()-5==78,
            "Excess count under 1 percent baseline");

        BigDecimal did=nReg.invalidRate()
            .subtract(nPre.invalidRate())
            .subtract(
                sReg.invalidRate()
                    .subtract(sPre.invalidRate())
            );
        equalRate(did,"0.156","difference-in-differences");

        // Missing W15 must not bridge W14 and W16.
        List<Hour> gap=new ArrayList<>();
        for (Hour x:rows) {
            if (!(x.region().equals("NORTH")
                && x.h()==15)) gap.add(x);
        }
        Alarm shifted=firstThree(group(gap,"NORTH"));
        require(shifted!=null
            && shifted.firstHour()==16
            && shifted.thirdHour()==18
            && shifted.emittedAt().equals(
                Instant.parse("2026-12-09T19:10:00Z")),
            "Gap incorrectly counted as consecutive");

        // PARTIAL is UNKNOWN rather than a false breach.
        Hour old=at(north,14).source();
        Hour partial=new Hour(
            old.h(),old.region(),old.expected(),old.observed(),
            old.bad(),old.late(),old.producer(),old.rule(),
            "PARTIAL"
        );
        Checked unknown=evaluate(partial);
        require(unknown.invalidBreach()==null
            && unknown.timelyBreach()==null,
            "PARTIAL incorrectly marked healthy");
    }

    public static void main(String[] args) {
        List<Hour> rows=fixture();
        golden(rows);
        for (String region:List.of("NORTH","SOUTH")) {
            List<Checked> states=group(rows,region);
            Checked v=firstBad(states,true);
            Checked t=firstBad(states,false);
            Alarm a=firstThree(states);
            System.out.printf(
                Locale.ROOT,
                "%s validity=%s timeliness=%s alert=%s%n",
                region,
                v==null?"NONE":v.source().start(),
                t==null?"NONE":t.source().start(),
                a==null?"NONE":a.emittedAt()
            );
        }
        Sum baseline=sum(rows,"NORTH",8,14);
        Sum incident=sum(rows,"NORTH",14,19);
        Sum control=sum(rows,"SOUTH",14,19);
        System.out.printf(Locale.ROOT,
            "NORTH baseline=%s/%s incident=%s/%s"
            +" SOUTH incident=%s/%s%n",
            baseline.invalid(),baseline.observed(),
            incident.invalid(),incident.observed(),
            control.invalid(),control.observed()
        );
        System.out.println("Golden tests PASS");
    }
}
~~~

### 16.3. Kết quả mong đợi

~~~text
NORTH validity=2026-12-09T14:00:00Z
      timeliness=2026-12-09T16:00:00Z
      alert=2026-12-09T17:10:00Z
SOUTH validity=NONE timeliness=NONE alert=NONE
NORTH baseline=6/600 incident=83/500 SOUTH incident=5/500
Golden tests PASS
~~~

Output trên được xuống dòng để dễ đọc; chương trình in một dòng cho mỗi region.

### 16.4. Giới hạn

- Java chỉ tính từ counters tổng hợp, không đọc source events, manifest, reference hay deployment logs.
- Kiểm region-hour coverage và negative gap nhưng không thực hiện source completeness theo từng expected key.
- Dùng UTC cố định, không tự xử lý source clocks lệch, DST, event-time corrections hoặc watermark động.
- Không triển khai CUSUM/seasonality baseline; detector của fixture là ba cửa sổ FINAL liên tiếp.
- Không chứng minh triển khai v2.4 gây lỗi; cần raw diff, serializer code, canary và kiểm confounders.
- Mã là ví dụ để người học chạy trong môi trường Java 17, chưa phải kết quả thực thi trong bước soạn Markdown.

## 17. Thu hẹp từ cửa sổ giờ xuống raw event timestamps

### 17.1. Một event có thể thuộc hai cửa sổ khác nhau

Giả sử một record có:
- `event_at = 2026-12-09 14:58 UTC`.
- `source_committed_at = 14:58:01 UTC`.
- `ingested_at = 15:07 UTC`.

Record thuộc **W14 theo event time**, nhưng thuộc **W15 theo ingestion time**. Một đồ thị gom theo ingestion time có thể cho “onset 15:00” trong khi chất lượng **do producer tạo từ W14**. Hai kết luận đang đo hai thứ khác nhau, không được coi là mâu thuẫn nếu có nhãn trục rõ.

Cần kiểm cả `event_at,source_committed_at,ingested_at,evaluated_at` và producer build attestation. Với nguồn có clock drift, thời gian client tự gửi không phải timestamp đủ tin cậy để kết luận nhân quả.

### 17.2. Truy vết ví dụ bằng SQL

Bốn events sau chỉ là **trace examples** minh họa cơ chế, **không được cộng** vào 32 regional-hour aggregate rows ở mục10.

~~~sql
CREATE TEMP TABLE dq_rca_trace_example (
    event_id TEXT PRIMARY KEY,
    region TEXT NOT NULL,
    event_at TIMESTAMPTZ NOT NULL,
    source_committed_at TIMESTAMPTZ NOT NULL,
    ingested_at TIMESTAMPTZ NOT NULL,
    evaluated_at TIMESTAMPTZ NOT NULL,
    producer_version TEXT NOT NULL,
    payload JSONB NOT NULL,
    CHECK (ingested_at>=event_at),
    CHECK (evaluated_at>=ingested_at)
);

INSERT INTO dq_rca_trace_example VALUES
 ('N-1402','NORTH',
  '2026-12-09 14:02:00+00',
  '2026-12-09 14:02:01+00',
  '2026-12-09 14:03:00+00',
  '2026-12-09 15:10:00+00',
  'v2.4','{"amount_vnd":"100"}'::jsonb),
 ('N-1458','NORTH',
  '2026-12-09 14:58:00+00',
  '2026-12-09 14:58:01+00',
  '2026-12-09 15:07:00+00',
  '2026-12-09 15:10:00+00',
  'v2.4','{"amount_vnd":"120"}'::jsonb),
 ('S-1411','SOUTH',
  '2026-12-09 14:11:00+00',
  '2026-12-09 14:11:01+00',
  '2026-12-09 14:12:00+00',
  '2026-12-09 15:10:00+00',
  'v2.3','{"amount_vnd":100}'::jsonb),
 ('N-1610','NORTH',
  '2026-12-09 16:10:00+00',
  '2026-12-09 16:10:01+00',
  '2026-12-09 16:30:00+00',
  '2026-12-09 17:10:00+00',
  'v2.4','{"amount_vnd":"150"}'::jsonb);
~~~

Một SLA ví dụ ở cấp record là **event-to-ingest không quá5 phút**:

~~~sql
SELECT
    event_id,
    region,
    date_trunc('hour',event_at) AS event_hour,
    date_trunc('hour',ingested_at) AS ingest_hour,
    ingested_at-event_at AS ingestion_lag,
    ingested_at>event_at+INTERVAL '5 minutes'
       AS late_by_example_sla,
    jsonb_typeof(payload->'amount_vnd')
       AS amount_json_type
FROM dq_rca_trace_example
ORDER BY event_at,event_id;
~~~

| Event | Event hour | Ingest hour | Lag | Late? | amount JSON type |
|---|---|---|---|---|---|
| N-1402 | 14 | 14 | 1 phút | Không | string |
| N-1458 | **14** | **15** | 9 phút | Có | string |
| S-1411 | 14 | 14 | 1 phút | Không | number |
| N-1610 | 16 | 16 | 20 phút | Có | string |

Mô hình này minh họa đồng thời type regression và lag, **không** khẳng định sample bốn event đủ đại diện cho 3.200 physical rows.

### 17.3. First observed invalid trace event không chứng minh first toàn nguồn

~~~sql
SELECT
    MIN(event_at) AS first_invalid_in_trace_sample,
    COUNT(*) AS invalid_trace_rows
FROM dq_rca_trace_example
WHERE region='NORTH'
  AND event_at>=
      TIMESTAMPTZ '2026-12-09 14:00:00+00'
  AND event_at<
      TIMESTAMPTZ '2026-12-09 15:00:00+00'
  AND jsonb_typeof(payload->'amount_vnd')
      IS DISTINCT FROM 'number';
~~~

Kết quả ở **trace sample**: 14:02, hai hàng. **Không** nâng nó thành “first invalid event của toàn bộ W14” vì còn 98+ records chưa được xem. Muốn onset đến phút phải có full eligible record population, source identity, clock đáng tin và window nhỏ có mẫu số.

### 17.4. Thu nhỏ cửa sổ có kiểm chứng

Để khoanh từ giờ xuống 5 phút:

1. Đọc full raw W14 theo quyền, không chia đều 12 invalid cho 12 bucket.
2. Tạo bucket event-time nửa mở với nguồn giờ UTC rõ.
3. Đếm expected/observed/invalid, kiểm uniqueness và finality cho từng bucket.
4. Tách producer version ở cấp record vì rollout có thể nằm giữa một bucket.
5. So baseline nhiều ngày cho cùng bucket/region.
6. Không bỏ bucket ít dữ liệu khỏi báo cáo mà không ghi UNKNOWN.
7. Báo **onset interval mới** và evidence pointer, giữ kết luận hourly cũ làm audit.

## 18. Độ tin cậy, confounders và tránh gán nhân quả vội

### 18.1. Tỷ lệ giống nhau không có độ chắc chắn giống nhau

1/10 invalid và 100/1000 invalid đều10%, nhưng **sample sizes khác nhau**. Không chọn onset chỉ theo “partition có tỷ lệ cao nhất” mà bỏ denominator, variance, sampling rate và number of cohorts scanned.

Một công cụ tham khảo cho dữ liệu nhị thức là khoảng tin cậy Wilson. Với \(x\) failures, \(n\) trials và \(p=x/n\), \(z\approx1.96\):

\[
CI_{\mathrm{Wilson}}=
\frac{
p+\frac{z^2}{2n}
\ \pm\
z\sqrt{\frac{p(1-p)}{n}+\frac{z^2}{4n^2}}
}{
1+\frac{z^2}{n}
}.
\]

Áp dụng không máy móc khi records có tương quan trong user/session, nhiều retries hoặc nguồn có overdispersion; khi đó nên dùng clustered/bootstrap/appropriate model. Khoảng tin cậy đo **uncertainty thống kê**, không chứng minh deploy là nguyên nhân.

### 18.2. Nhiều cohorts và multiple comparisons

Quét 1.000 nguồn ×20 rules ×24 giờ dễ tìm ra vài bucket “đáng báo động” do ngẫu nhiên. Giảm nhiễu bằng:
- Minimum sample size phù hợp rủi ro.
- Baseline có seasonality và source mix.
- Consecutive-window/hysteresis policy.
- Thêm effect size và incident severity, không chỉ p-value.
- Theo dõi false-positive alerts và validation delay.
- Kiểm độc lập với negative controls và raw sample evidence.

Không cần dùng cùng sensitivity cho mọi dữ liệu: một money CDE có thể có **zero-mismatch hard gate**, trong khi một diagnostic latency metric có SLO/hysteresis.

### 18.3. Rule/version change tạo điểm “suy giảm” giả

Nếu producer đã gửi string amount cả ngày, nhưng lúc14:00 validator mới bắt đầu coi string là sai, dashboard có thể đỏ ở W14 mà **producer không đổi dữ liệu**.

Phải so:
- Raw source bytes trước/sau.
- Rule config và implementation build digest, không chỉ label version.
- Source producer version, rollout scope, feature flags.
- Mẫu raw đánh giá lại bằng cùng rule version (shadow re-evaluation).
- Manifest/source partition mix.
- Reference accuracy availability và error states.

Một `rule_version` ghi như nhau trong bảng chưa tuyệt đối chứng minh code/binary không đổi; cần artifact hash, deployment audit và quyền owner.

### 18.4. Difference-in-differences không thay thử nghiệm nhân quả

Fixture có NORTH tăng **+15,6 điểm phần trăm** invalid, SOUTH không đổi. Đó là một **tương phản mô tả có ích**.

Để gọi DiD là ước lượng nguyên nhân, cần bảo vệ các giả định: parallel trends, tính so sánh cohorts, không có spillovers, không có simultaneous interventions, measurement ổn định và xử lý time-varying confounders. Baseline chỉ sáu giờ cùng ngày **không tự chứng minh** các giả định này.

## 19. Ma trận giả thuyết: điều tra để bác bỏ, không chỉ tìm điều khớp

| Giả thuyết | Tín hiệu ủng hộ | Bằng chứng cần thêm / tiêu chí bác bỏ |
|---|---|---|
| **H1 — NORTH producer v2.4 đổi amount number thành string** | Rollout 13:50, first breach W14, SOUTH ổn | Source raw, serializer diff, build attestation, canary replay; nếu v2.4 vẫn xuất number trên cùng cohort thì xem lại |
| **H2 — Consumer validation thay đổi âm thầm** | Rule error rate tăng sau release monitor | Rule artifact/config hash và same-raw re-evaluation; nếu source bytes đổi trước parser thì H2 yếu |
| **H3 — NORTH traffic mix khác trước** | Tỷ trọng một loại event khó kiểm tăng | Per-type rates, denominator và eligibility; nếu rates từng loại tăng thì không chỉ do mix |
| **H4 — Shared transform hỏng** | Nhiều consumer gặp vấn đề | Source-vs-transform payload, lineage; lỗi đã có ở producer thì transform không phải điểm đầu |
| **H5 — Queue lag/retries gây timeliness W16** | Tăng late sau validity 2 giờ | Lag by source/partition, retry/topic depth, clock; nếu lag ổn định thì kiểm deadline policy |
| **H6 — Window chưa FINAL hoặc monitor lỗi** | Denominator thay đổi/backfill | Watermark, source manifest, evaluator logs; FINAL cùng version bác bỏ cách giải thích này |
| **H7 — Reference outage** | Accuracy UNKNOWN hoặc coverage giảm | API status và reference snapshot, không coi timeout là mismatch |
| **H8 — Duplicate/replay** | Physical rows tăng mà keys không đổi | Source event ledger/hash/revision, không dùng DISTINCT bừa |

Bảng tổng hợp **không chứng minh** H1, dù H1 phù hợp nhất với mô phỏng. H5 có thể là một nguyên nhân độc lập hoặc là hậu quả của H1 khi retries tăng. Root-cause analysis có thể gồm **trigger, root cause, contributing factors và detection delay** khác nhau.

### 19.1. Quy trình xác minh giả thuyết về producer

1. Lấy full source event IDs và raw của W13–W15 NORTH ở cùng event type, không chỉ vài lỗi được dashboard lấy mẫu.
2. Kiểm `producer_version` từ metadata đáng tin, source build digest và rollout cohort.
3. So JSON token/type trên source trước mọi transformation; `->>` ra cùng chuỗi "100" không chứng minh type giống nhau.
4. Kiểm serializer v2.3/v2.4 code/config diff và mapping schema.
5. Replay input giống nhau ở môi trường cách ly với hai build versions.
6. So negative control SOUTH và các cohorts NORTH không nằm trong rollout.
7. Kiểm rule implementation hash, data eligibility, watermark và source mix.
8. Đối chiếu rollback và recovery nhưng chú ý residual, queue và thời gian chốt.
9. Ghi hypotheses bị bác bỏ và giới hạn confidence, thay vì chỉ thu các evidence phù hợp.
10. Chỉ công bố **CONFIRMED_CAUSE** sau khi đáp ứng tiêu chí chứng cứ/approval của tổ chức.

### 19.2. Không gộp tương quan thành nguyên nhân

NORTH v2.4 và incident window trong fixture gần như trùng nhau hoàn toàn, nên có **time/version confounding**. Muốn nâng mức tin cậy, cần canary, randomized/controlled rollout khi khả thi, source diff, negative control thực sự so sánh được và kiểm simultaneous changes.

Một phép DiD trên sáu giờ baseline và năm giờ incident chỉ là **đối chiếu mô tả**; chưa chứng minh parallel trends hoặc tính ngẫu nhiên của thay đổi.

## 20. Runbook: điều tra, sửa và xác minh phục hồi

### 20.1. Phân quyền điều tra theo loại nguyên nhân

| Tình huống | Owner chính | Nhóm phối hợp |
|---|---|---|
| Serializer/source JSON type | Producer/source owner | Steward, consumer owner |
| Validator/rule implementation bug | DQ platform/on-call | Governance, producer |
| Queue/stream lag | Pipeline custodian/SRE | Producer, streaming team |
| Manifest thiếu/chưa FINAL | Source manifest owner | Data platform |
| Reference timeout | Reference/ledger service owner | Finance, SRE |
| CDE amount mismatch được xác minh | Business data owner | Finance, steward/audit |
| Duplicate/revision conflict | Source/pipeline owners | Steward, business approver |
| Rule policy đổi ngữ nghĩa | Steward/governance | Business approver |

### 20.2. Các bước từ cảnh báo đến đóng incident

1. **ACK:** ghi alert/incident ID, time, cohort, severity và người chịu trách nhiệm.
2. **Freeze:** giữ snapshot/rule/source manifest/reference IDs, raw pointers, deployment timeline.
3. **Sensor health:** kiểm monitor/evaluator FINAL, không coi ERROR là nguồn xấu.
4. **Single-metric scope:** chọn rule validity hoặc timeliness, numerator/denominator rõ.
5. **Find first bad:** đi ngược theo event-time FINAL windows với cùng version.
6. **Find last good:** xác nhận có ngay trước first bad, không có gap giả.
7. **Bound onset:** báo W14=[14,15) validity và W16=[16,17) timeliness.
8. **Compare baseline:** 08–13 so với14–18, giữ hạn chế seasonality/sample.
9. **Segment:** NORTH/SOUTH, producer, partition, event type, source checkpoint.
10. **Hypothesize:** source deploy, rule changes, mix, shared transformation, queue lag.
11. **Falsify:** raw diff, build digests, negative controls, canary/replay.
12. **Estimate impact:** affected keys, volumes, consumer materializations, CDE gates.
13. **Mitigate:** rollback/forward fix/quarantine khi có quyền và phê duyệt.
14. **Re-evaluate:** cùng policy hoặc version mới được phê duyệt, không sửa raw cũ.
15. **Verify recovery:** W19 validity đã dưới threshold nhưng timeliness còn breach; W20 hai chiều đạt.
16. **Reconcile:** source manifest, reference ledger nếu cần, idempotent replays.
17. **Approval:** business/CDE owner quyết định publication và historical restatement.
18. **Postmortem:** lưu causal chain, onset interval, detection lag, contributors, regression test.
19. **Close:** chỉ sau bằng chứng hoàn thành, không đơn thuần vì thẻ dashboard xanh.

### 20.3. Một rollback có thể có hai mốc phục hồi

Bộ mẫu thể hiện:
- W19 invalid2% (<5%), **validity hết breach**.
- W19 on-time94% (<95%), **timeliness vẫn breach**.
- W20 invalid1% về mức nền và on-time98%, **cả hai đạt**.

Có thể schema được sửa trước khi backlog được xử lý xong. Không đánh đồng “root cause một phần đã sửa” với “data product đã đủ điều kiện công bố”.

### 20.4. Correction và restatement có audit

Khi nguồn phát correction cho records W14–W18:
- Giữ raw immutability, source event ID, original checksum và version.
- Không tự điền default tiền/giá trị nếu thiếu chứng cứ.
- Nhận correction từ source owner có thẩm quyền và revision identity.
- Revalidate, reconcile độc lập nếu là tài chính, giữ disposition của bản cũ.
- Công bố revision mới idempotently, không double count sau replay.
- Cập nhật consumers về affected report periods và restatement.
- Ghi approval, evidence và thời điểm đóng sự cố.

## 21. Mẫu biên bản RCA về onset

~~~yaml
incident_id: RCA-ORDERS-NORTH-20261209
dataset_id: orders_events
rule_id: validity_amount_json_type
rule_version: dq-orders-v7
region: NORTH
window_grain: event_time_one_hour_utc
population: eligible_physical_order_events
baseline_period: "[08:00,14:00) UTC on 2026-12-09"
last_confirmed_good: "[13:00,14:00) UTC"
first_confirmed_breach: "[14:00,15:00) UTC"
onset_resolution: one_hour
validity_breach_threshold: "invalid_rate > 0.05"
first_bad_finalized_at: "2026-12-09T15:10:00Z"
alert_created_at: "2026-12-09T17:10:00Z"
alert_rule: three_consecutive_final_breached_windows
baseline_invalid: "6/600"
regression_invalid: "83/500"
control_south_invalid: "5/500"
descriptive_difference_in_differences_pp: 15.6
source_deployment_candidate:
  version: v2.4
  deployed_at: "2026-12-09T13:50:00Z"
  causal_status: CORRELATED_NOT_PROVEN
first_validity_below_threshold: "[19:00,20:00) UTC"
first_validity_at_baseline: "[20:00,21:00) UTC"
first_timeliness_below_slo: "[16:00,17:00) UTC"
first_timeliness_recovered: "[20:00,21:00) UTC"
evaluation_evidence: FINAL_SYNTHETIC
source_raw_verification: NOT_PROVIDED_BY_AGGREGATES
publication_decision: REQUIRES_BUSINESS_EVIDENCE_AND_APPROVAL
~~~

Biên bản này là **dữ liệu giả lập**. Không đổi `causal_status` thành CONFIRMED nếu mới có timestamp rollout và tỷ lệ aggregate. Nếu sau đó record-level evidence xác định onset chính xác hơn, tạo revision của báo cáo kèm source pointers và giải thích cơ sở thay đổi.

### 21.1. Các KPI điều tra phải có định nghĩa clock

| KPI | Định nghĩa đề xuất | Tránh hiểu sai |
|---|---|---|
| Time to detect | Alert−first confirmed breach window start/interval | Không coi là trễ từ exact first bad record |
| Time to acknowledge | ACK−alert created | Không nhầm với onset |
| Time to isolate | Xác định cohort/giả thuyết−alert | Không tự đồng nghĩa root cause confirmed |
| Time to mitigate | Biện pháp có hiệu lực−incident start theo SLA | Cần ghi hành động và bằng chứng |
| Time to verified recovery | Finalized healthy window−first bad | Có thể khác theo dimension |
| Time to publication clearance | Approval−affected reporting cutoff | Không suy từ một rule đã PASS |
| False negative detection count | Critical defects không được cảnh báo trước impact | Cần independent audit/consumer evidence |
| Window evidence coverage | FINAL comparable windows / expected windows | Không lấp gaps bằng zeros |

Trigger ba cửa sổ liên tiếp giảm alert noise nhưng có thể **tăng detection lag**. Với CDE tài chính nghiêm trọng, cần cân nhắc hard gate tức thì và confirmation riêng.

## 22. Anti-patterns khi khoanh vùng thời điểm suy giảm

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| Lấy thời điểm alert làm onset | Sai thời gian nguồn lỗi | Báo onset interval và detection riêng |
| Lấy đầu giờ bucket làm exact timestamp | Chính xác giả | Dùng cửa sổ nửa mở và confidence |
| Chỉ xem snapshot mới nhất | Không tìm được first bad | Timeline từ last good |
| Chỉ tìm first invalid record | Nhầm lỗi nền với regression | Baseline và change-point |
| Trộn event time với ingestion time | Backfill làm onset giả | Hai trục clock có nhãn |
| Không ghi timezone | Sai khi DST/offset thay đổi | UTC hoặc timezone chính thức |
| Dùng hai biên đóng | Event ở biên đếm hai lần | [start,end) |
| Dùng PARTIAL như FINAL | Denominator chưa đủ | State FINAL/PENDING/ERROR |
| Lấp missing hour bằng 0 errors | Xóa khoảng bất định | Gap-aware bracket |
| Coi ERROR_EVALUATING là dữ liệu FAIL | Quy trách nhiệm sai | Phân loại lỗi đo riêng |
| Reference timeout thành mismatch | Accuracy decline giả | UNKNOWN/ERROR, coverage |
| Không ghi numerator/denominator | Low-volume false positives | Đếm thực và sample count |
| Chỉ so tỷ lệ đã ROUND | Bỏ lỗi ngay sát threshold | So NUMERIC gốc |
| AVG các cohort không trọng số | Che vùng lỗi | Phân nhóm và weight rõ |
| Tính completeness=physical/expected | Duplicate có thể tạo hơn100% | Matched expected unique keys |
| Cộng invalid+late thành distinct bad IDs | Double count | Event ID union |
| Không so negative control | Bỏ shared monitor issue | Source/control comparison |
| Coi DiD mô tả là causal estimate | Kết luận vượt evidence | Parallel trends/reproduction |
| Gắn deploy là root cause chỉ vì trước alert | Post hoc fallacy | Raw/serializer diff, canary |
| Tin tên rule_version nhưng bỏ code hash | Rule change ngầm | Artifact/config checksum |
| Rollback làm chart xanh là proof duy nhất | Có thể có thay đổi đồng thời | Đánh giá alternative causes |
| Một chiều hồi phục thì đóng toàn incident | Timeliness/reference còn lỗi | Recovery theo critical rule |
| Đếm ba bad rows không kiểm giờ liền nhau | Trigger qua khoảng gap | So timestamps±1h |
| Gộp windows khác rule versions | Đo không comparable | Re-evaluate cùng contract |
| Dùng một giờ làm baseline mùa vụ | Noise/seasonality | Historical comparable cohorts |
| Chỉ dựa vào p-value | Thiếu impact/effect size | Counts, confidence, severity |
| Quét hàng nghìn nhóm bỏ multiple testing | False positives | Backtesting/FDR/min-volume |
| Dùng trace bốn rows suy full first record | Sai granularity | Full source population |
| Sửa threshold để giảm cảnh báo | Che sự cố | Versioned policy/approval |
| Backfill ghi đè số cũ | Mất lịch sử onset | As-was-known/restated |
| Không có owner/action | Chỉ biết lỗi, không sửa được | Incident ledger, RACI |
| Coi một lỗi financial được bù bởi score cao | Bỏ critical gate | Fail-closed evidence |
| Đóng incident khi chưa xác minh source correction | Nguy cơ tái diễn | Reconciliation và approval |
| Dùng cùng alert policy cho mọi data product | Detection chậm với CDE | Severity-specific gates |

Mỗi hàng là một lớp test có thể biến thành golden vector. Đặc biệt, khi một root cause gây cả validity và timeliness, dashboard **vẫn phải giữ hai mốc onset riêng**.

## 23. Bài tập thực hành có lời giải

### Bài tập A — Onset khác alert

Monitor báo động lúc17:10 UTC, nhưng W14 là cửa sổ đầu tiên suy giảm validity. Hãy viết kết luận đúng.

**Lời giải:** First confirmed validity-breached window là **[14:00,15:00) UTC**; alert17:10 chỉ là detection time sau ba cửa sổ FINAL liên tiếp. Không dùng 17:10 làm source onset.

### Bài tập B — Có thể biết chính xác một giây không?

Có 12/100 records sai kiểu trong W14. Có được viết “sự suy giảm bắt đầu đúng14:00:00” không?

**Lời giải:** **Không.** Hourly aggregate chỉ xác định một khoảng một giờ. Cần full raw timestamps và trustworthy source/event clocks nếu muốn thu hẹp.

### Bài tập C — Detection latency

Đầu W14 là14:00, alert17:10. Tính thời gian.

**Lời giải:** **190 phút** tính từ window start. Từ onset thực tế chưa biết trong W14 tới alert, latency nằm trong khoảng hơn130 tới190 phút, không có một giá trị chính xác.

### Bài tập D — Ngưỡng timeliness W15

NORTH W15 có5 late trong100, SLO on-time ít nhất95%.

**Lời giải:** (100−5)/100=**95%**, đạt đúng ngưỡng; không breach. Đổi so sánh thành `<=0.95` là lỗi off-by-one.

### Bài tập E — Ngưỡng timeliness W16

NORTH W16 có9 late trong100.

**Lời giải:** On-time=91%, dưới95%, **first timeliness breach W16**, trong khi validity đã bắt đầu breach từ W14.

### Bài tập F — Baseline invalid rate

NORTH W08–W13 mỗi giờ 1 invalid/100.

**Lời giải:** **6/600=1%**. Không khẳng định đây là baseline mùa vụ bền vững nếu chỉ có sáu giờ cùng ngày.

### Bài tập G — Incident invalid rate

NORTH W14–W18 có 12+15+18+18+20 invalid, 100 records mỗi giờ.

**Lời giải:** **83/500=16,6%**.

### Bài tập H — Excess count

Giữ baseline1%, có500 NORTH records ở thời kỳ suy giảm và83 invalid.

**Lời giải:** Expected invalid theo baseline=500×1%=5. Excess ≈**78 records**; đây là chênh đếm giả định, chưa phải 78 event IDs đã được xác minh.

### Bài tập I — Negative control

SOUTH W14–W18 có mỗi giờ1 invalid/100. Tỷ lệ thế nào?

**Lời giải:** **5/500=1%**, không có validity breach. Nó giúp khoanh vùng NORTH, không tự là một randomized control.

### Bài tập J — Difference-in-differences

NORTH từ1% lên16,6%; SOUTH từ1% lên1%. Tính DiD mô tả.

**Lời giải:** (16,6−1)−(1−1)=**+15,6 điểm phần trăm**. Không đồng nhất DiD với bằng chứng nhân quả đầy đủ.

### Bài tập K — Overall W14

NORTH có12 invalid/100, SOUTH1 invalid/100. Tỷ lệ toàn stream là gì?

**Lời giải:** **13/200=6,5%**, thấp hơn NORTH12%. Nếu chỉ xem pooled rate, ta có thể đánh giá thấp rủi ro của một region.

### Bài tập L — Global invalid count

NORTH có tổng95 invalid, SOUTH16 trên hai vùng16 giờ.

**Lời giải:** **111 invalid/3200 physical rows ≈3,47%**. Tỷ lệ cả ngày không xác định onset cụ thể.

### Bài tập M — Global late count

NORTH late12 baseline,44 regression,14 recovery; SOUTH2×16=32.

**Lời giải:** NORTH70, SOUTH32, tổng **102 late rows**. Không cộng111 invalid+102 late để gọi 213 distinct erroneous events, vì hai tập có thể giao nhau.

### Bài tập N — Vắng W13

W13 NORTH bị thiếu, W12 FINAL/healthy, W14 FINAL/bad. Có chắc onset nằm trong W14 không?

**Lời giải:** **Không.** Khoảng có thể rộng **[13:00,15:00)** vì W13 không có bằng chứng. Ghi GAP/INSUFFICIENT_EVIDENCE; không tự fill zero.

### Bài tập O — Thiếu W15 trong detector

W14,W16,W17 invalid-breached, nhưng W15 không có dữ liệu. Có đủ chuỗi ba giờ liên tiếp không?

**Lời giải:** **Không**. Trong fixture còn W16–W18 liên tiếp nên first triple sẽ là W16,W17,W18, alarm vào **19:10** sau W18 FINAL.

### Bài tập P — W14 PARTIAL

W14 có invalid count12 nhưng trạng thái evaluator là PARTIAL.

**Lời giải:** Không đủ điều kiện **CONFIRMED_BREACH_WINDOW**. Đánh giá validity là UNKNOWN/PENDING, đợi/khôi phục manifest/watermark theo policy, không cho PARTIAL trở thành healthy hoặc chắc chắn bad.

### Bài tập Q — Event time khác ingestion time

Event N-1458 có event_at14:58 nhưng ingested_at15:07. Nó thuộc giờ nào?

**Lời giải:** **W14 theo event time**, **W15 theo ingestion time**. Nếu tìm nguồn tạo dữ liệu sai, ưu tiên source event/commit evidence; nếu đo pipeline lag, cần cả hai timestamps.

### Bài tập R — JSON number khác JSON string

Producer v2.3 gửi `{"amount_vnd":100}`, v2.4 gửi `{"amount_vnd":"100"}`. Vì sao `->>` có thể che lỗi?

**Lời giải:** Cả hai trả text "100" khi lấy `->>`, nhưng `jsonb_typeof` là **number** và **string**. Hợp đồng v7 yêu cầu JSON number nên bản sau FAIL validity.

### Bài tập S — Không được cộng lỗi hai chiều

Trong W14 có12 invalid,3 late trên100 physical records. Có thể khẳng định15 records khác nhau bị ảnh hưởng không?

**Lời giải:** **Không**, vì các tập có thể giao nhau. Số unique affected records thuộc khoảng **12–15** nếu cả hai tập cùng eligible population; chỉ event IDs mới tính union chính xác.

### Bài tập T — Deploy trước lỗi có là root cause?

Producer NORTH v2.4 triển khai13:50, first bad W14. Có thể kết luận CAUSE_CONFIRMED không?

**Lời giải:** **Chưa**. Đó là temporal correlation; cần raw source diff, serializer code/build evidence, canary replay và kiểm simultaneous changes.

### Bài tập U — Rule version text không đổi

Các rows đều ghi `dq-orders-v7`. Điều gì còn cần xác minh?

**Lời giải:** Cần **implementation build digest, rule config hash và deployment history**; cùng tên version không loại trừ binary/config thay đổi âm thầm.

### Bài tập V — Recovery mốc thứ nhất

NORTH W19 có2 invalid và6 late trên100.

**Lời giải:** Invalid2% **không còn validity breach** (>5% mới breach), nhưng on-time94% **còn timeliness breach** (<95%).

### Bài tập W — Recovery mốc thứ hai

NORTH W20 có1 invalid và2 late trên100.

**Lời giải:** Invalid1% trở về baseline; on-time98% đạt SLO. Đây là first hourly window trong fixture cả hai chiều đã phục hồi.

### Bài tập X — Monitor outage

Monitor W14 timeout; dữ liệu raw chưa được đánh giá hoàn chỉnh. Có báo invalid rate0% cho W14 không?

**Lời giải:** **Không**. Ghi ERROR_EVALUATING/UNKNOWN và giữ denominator/evidence status; có thể HOLD publication theo criticality, nhưng không tự kết luận nguồn hoàn toàn sạch hay sai.

### Bài tập Y — Sample size

Partition A có1/10 invalid, partition B có100/1000 invalid. Có nên coi chứng cứ giống nhau vì cả hai 10% không?

**Lời giải:** **Không.** B có số mẫu lớn hơn và thường ước lượng ổn hơn nếu trials độc lập; cần confidence intervals và điều chỉnh clustering, volume, seasonality.

### Bài tập Z — Composition drift

Overall invalid tăng sau khi traffic chuyển sang event type khó kiểm, nhưng trong từng type invalid rate không đổi.

**Lời giải:** Có thể là **composition effect**, không phải regression của serializer trong từng cohort. Nên kiểm both stratified and weighted pooled rates.

### Bài tập AA — Reference service 503

Accuracy của batch không đo được do reference unavailable. Tình trạng chất lượng thế nào?

**Lời giải:** Đánh dấu **ERROR_EVALUATING/INSUFFICIENT_EVIDENCE**, không khẳng định accuracy0% hoặc100%. Cần retry kỹ thuật và financial hard gate nếu relevant.

### Bài tập AB — Backfill thay lịch sử

Source backfill events vào cửa sổ W14 đã FINAL theo bản cũ. Có ghi đè toàn bộ số đếm cũ không?

**Lời giải:** **Không**. Tạo snapshot revision mới, lưu **as-was-known** và **restated** cùng source checkpoint, manifest, rule version, approval; công bố ảnh hưởng tới downstream.

### Bài tập AC — Muốn onset chính xác 5 phút

Có 12 invalid trong W14. Có thể giả định một invalid mỗi bucket 5 phút và ghi first bad14:00 không?

**Lời giải:** **Không**. Phải đọc full source events, true event/source-commit timestamps và denominator/finality từng bucket. Chia đều từ một aggregate là suy diễn không có bằng chứng.

### Bài tập AD — Closing incident khi validity xanh

W19 validity đã dưới breach threshold; được đóng toàn incident ngay không?

**Lời giải:** **Không mặc định.** Timeliness W19 vẫn vi phạm, có thể còn consumer backlog, source manifest/reference pending và cần business publication approval. Theo fixture hai chiều chỉ đồng thời PASS từ W20.

## 24. Golden tests và tiêu chí nghiệm thu

### 24.1. Ma trận test theo giả thuyết, cửa sổ, timestamp và dữ liệu

| ID | Điều kiện | Expected result |
|---|---|---|
| G01 | Số regional-hour aggregates | **32 = 16 giờ × 2 vùng** |
| G02 | Tổng observed | **3.200 physical records** |
| G03 | Tổng expected trong fixture | **3.200** |
| G04 | Tổng invalid JSON type | **111** |
| G05 | Tổng late | **102** |
| G06 | Finality fixture | **32 FINAL** |
| G07 | Rule versions | **1: dq-orders-v7** |
| G08 | NORTH baseline W08–W13 | **6/600=1%** |
| G09 | NORTH incident W14–W18 | **83/500=16,6%** |
| G10 | NORTH recovery W19–W23 | **6/500=1,2%** |
| G11 | SOUTH baseline | **6/600=1%** |
| G12 | SOUTH incident | **5/500=1%** |
| G13 | NORTH incident late count | **44** |
| G14 | SOUTH incident late count | **10** |
| G15 | NORTH last good validity | **W13** |
| G16 | NORTH first bad validity | **W14 [14:00,15:00)** |
| G17 | NORTH W14 invalid | **12/100** |
| G18 | NORTH W15 invalid | **15/100** |
| G19 | NORTH W16 invalid | **18/100** |
| G20 | NORTH W17 invalid | **18/100** |
| G21 | NORTH W18 invalid | **20/100** |
| G22 | NORTH first timeliness breach | **W16** |
| G23 | NORTH W15 on-time | **95%**, không breach |
| G24 | NORTH W16 on-time | **91%**, breach |
| G25 | NORTH W19 on-time | **94%**, breach |
| G26 | NORTH W20 on-time | **98%**, pass |
| G27 | NORTH W19 invalid | **2%**, không breach validity |
| G28 | NORTH W20 invalid | **1%**, baseline |
| G29 | SOUTH validity breach count | **0** |
| G30 | SOUTH timeliness breach count | **0** |
| G31 | First 3 consecutive validity breaches | **NORTH W14–W16** |
| G32 | Alert trigger | **17:10 UTC** |
| G33 | Alert−start W14 | **190 phút** |
| G34 | Bỏ W15 NORTH | Không nối W14 với W16 |
| G35 | Bỏ W13 NORTH | Không confirmed immediate last good |
| G36 | W14 PARTIAL | **UNKNOWN**, không FINAL |
| G37 | W14 ERROR_EVALUATING | Không biến thành healthy |
| G38 | N-1458 event/ingest buckets | **W14/W15** |
| G39 | JSON number vs string amount | Hai kiểu khác nhau dù text giống |
| G40 | Producer v2.4 NORTH | **W14–W18** |
| G41 | Producer SOUTH | **v2.3** suốt sample |
| G42 | DiD mô tả | **+15,6 điểm phần trăm** |
| G43 | Excess invalid vs baseline | **78** ước tính |
| G44 | Pooled invalid W14 | **13/200=6,5%** |
| G45 | NORTH recovery pooled invalid | **6/500=1,2%** |
| G46 | First bad window vs exact record | **Không đánh đồng** |
| G47 | Independent accuracy in fixture | **NOT_ASSESSED** |
| G48 | Completeness when duplicate exists | Matched expected distinct keys |
| G49 | Same rule label but code changed | Phải so build/config hash |
| G50 | Same fixture/rule/cutoff rerun | Cùng onset/alert/counts |

Các negative tests như PARTIAL, missing W13/W15 và reference outage là **trường hợp kiểm thử thêm**, không tự thêm vào 32 rows vàng ban đầu. Golden assertions cần so cả window identity, state, numerator/denominator, timestamp và confidence, không chỉ một boolean PASS.

### 24.2. SQL assertion tìm khác biệt so với expected onset

~~~sql
WITH expected (
    region,first_validity,first_timeliness
) AS (
  VALUES
   ('NORTH'::TEXT,
    TIMESTAMPTZ '2026-12-09 14:00:00+00',
    TIMESTAMPTZ '2026-12-09 16:00:00+00'),
   ('SOUTH'::TEXT,
    NULL::TIMESTAMPTZ,NULL::TIMESTAMPTZ)
), actual AS (
  SELECT
      region,
      MIN(window_start) FILTER (
        WHERE validity_breach IS TRUE
      ) AS first_validity,
      MIN(window_start) FILTER (
        WHERE timeliness_breach IS TRUE
      ) AS first_timeliness
  FROM dq_rca_measures
  GROUP BY region
)
SELECT
    e.region,
    e.first_validity AS expected_validity,
    a.first_validity AS actual_validity,
    e.first_timeliness AS expected_timeliness,
    a.first_timeliness AS actual_timeliness
FROM expected AS e
LEFT JOIN actual AS a
  ON a.region=e.region
WHERE a.region IS NULL
   OR e.first_validity IS DISTINCT FROM a.first_validity
   OR e.first_timeliness IS DISTINCT FROM a.first_timeliness;
~~~

Kỳ vọng **0 rows**. Nếu mismatch, kiểm finality, hour timezone, threshold equality, rule/producer version và fixture. Không lấy output đang sai rồi sửa golden labels cho test xanh.

### 24.3. SQL tổng số vàng không thay thế tests theo giờ

~~~sql
WITH totals AS (
    SELECT
        COUNT(*) AS regional_hours,
        SUM(observed_events) AS observed,
        SUM(invalid_amount_type) AS invalid,
        SUM(late_events) AS late
    FROM dq_rca_hourly
)
SELECT
    *,
    regional_hours=32 AND observed=3200
      AND invalid=111 AND late=102 AS golden_pass
FROM totals;
~~~

Kỳ vọng `golden_pass=TRUE`. Tổng đúng vẫn có thể che việc invalid bị **chuyển nhầm từ W14 sang W15**; phải kết hợp assertions về mốc đầu tiên, độ liên tục và source cohort.

### 24.4. Acceptance criteria

- **32/32 regional-hour fixtures** tồn tại, 16 giờ cho mỗi vùng, không duplicate khóa.
- SQL và Java đánh giá **cùng 32 payload counters, same policy và UTC time semantics**.
- Tổng expected/observed=3.200, invalid=111, late=102.
- NORTH validity first bad W14 và last good W13.
- NORTH timeliness first bad W16, W15 equality95% vẫn PASS.
- SOUTH không có breach trong sample.
- Three-window validity alert được tính tại **17:10**, với contiguity/time check.
- W19 validity dưới threshold nhưng timeliness vẫn breach; W20 cả hai đạt.
- Baseline/incident/control tỷ lệ và DiD=15,6pp khớp expected.
- Nếu W13/W15 mất hoặc W14 PARTIAL, detector không “tự sửa” absence.
- Alert time không được dùng thay onset, raw sample không được dùng thay full population.
- Chưa có independent accuracy/reference trong fixture thì phải nói **NOT_ASSESSED**.
- Nguyên nhân producer v2.4 vẫn chỉ là **hypothesis** tới khi có raw diff/canary confirmation.

## 25. Checklist triển khai thực tế

- [ ] Dataset, source owner, business context và severity đã xác nhận.
- [ ] Event time, source commit, ingestion, evaluation, alert và ACK time không bị trộn.
- [ ] Window là nửa mở và timezone/cutoff có version.
- [ ] Numerator/denominator có nghĩa và cùng population.
- [ ] Source manifest/reference đủ và FINAL khi rule yêu cầu.
- [ ] Cửa sổ PARTIAL/ERROR/missing hiển thị UNKNOWN hoặc governance state riêng.
- [ ] Last good và first bad cùng rule/implementation version.
- [ ] Không dùng tỷ lệ đã ROUND để kết luận threshold.
- [ ] Alert policy ghi rõ N consecutive hours, adjacency và finality.
- [ ] Cần ghi onset interval, không bịa exact first-bad second.
- [ ] Low-volume, seasonality, composition và sampling được kiểm.
- [ ] Có negative control và source/producer/partition drill-down.
- [ ] Source deployment/config/feature flag timeline có chứng cứ độc lập.
- [ ] Rule binary/config hash được lưu để phát hiện policy confounder.
- [ ] Có raw event records, source identity và source version đủ để verify.
- [ ] CUSUM/EWMA/other detectors nếu dùng được backtest và gắn confidence.
- [ ] Effect size, count, false alert budget và multiple testing được giải thích.
- [ ] Không gán causal root cause chỉ từ correlation/DiD.
- [ ] Có falsification criteria và reproducible test cho các giả thuyết.
- [ ] Timeliness onset và recovery được theo dõi riêng các chiều còn lại.
- [ ] Validity improvement không tự xóa accuracy/evidence/consumer impact.
- [ ] CDE critical hard gates chặn khi thiếu chứng cứ trọng yếu.
- [ ] Raw, manifest, reference, snapshot và incident đều versioned/immutable.
- [ ] Correction/replay phải idempotent, có approval và restatement khi cần.
- [ ] Gold includes gaps, partial windows, zero denominator, source version changes.
- [ ] SQL và Java có chính sách nullable/unknown tương thích.
- [ ] Dashboard chứa last-good, first-bad, alert, owner và evidence links.
- [ ] RCA hậu kiểm ghi confidence, uncertainty, alternative hypotheses và chủ xử lý.
- [ ] Đã đối chiếu 32 fixture rows, 30 bài tập và 50 golden test IDs.
- [ ] Kiểm soát đủ sáu chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**.

## 26. Ghi nhớ

1. **Onset không đồng nghĩa thời điểm cảnh báo.** NORTH validity suy giảm trong **W14=[14:00,15:00)**, còn alert theo ba giờ FINAL chỉ phát **17:10 UTC**.
2. **Last-known-good/first-known-bad phải có chứng cứ.** W13 FINAL là last good; nếu W13 missing, khoảng onset phải rộng hơn hoặc vẫn chưa được xác nhận.
3. **Các chiều có thể suy giảm và hồi phục khác nhau.** Timeliness NORTH mới breach từ W16; W19 validity hết breach, nhưng timeliness chỉ đạt SLO ở W20.
4. **Giữ numerator/denominator và controls.** NORTH tăng từ1% lên16,6% invalid trong khi SOUTH giữ1%, tạo tương phản mô tả +15,6 điểm phần trăm, nhưng không tự chứng minh nhân quả.
5. **Event time, ingestion time và evaluation time là các clock khác nhau.** Một event W14 có thể được nhận ở W15; backfill không thay nguồn event time.
6. **RCA đáng tin cần giả thuyết có thể bị bác bỏ.** Deployment timestamp phải đi cùng raw payload diff, producer/validator versions, canary và kiểm các tác động đồng thời.
7. **Correction phải giữ lịch sử và kiểm downstream.** Không xóa bằng chứng cũ chỉ để dashboard xanh; cần versioned re-evaluation, owner, approval và restatement.
8. Khoanh vùng thời điểm bắt đầu suy giảm kết nối **profiling, SQL/Java, sáu chiều DATA_QUALITY, monitoring và quy trình xử lý lỗi** thành một hoạt động có thể tái lập và có người chịu trách nhiệm.




















