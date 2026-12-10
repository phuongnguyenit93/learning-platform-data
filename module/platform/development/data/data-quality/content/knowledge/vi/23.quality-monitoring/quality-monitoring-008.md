# Gom nhóm, chống lặp và hạn chế cảnh báo không hữu ích

## 1. Vì sao cảnh báo chất lượng dữ liệu dễ trở thành nhiễu?

Một pipeline **DATA_QUALITY** kiểm tra độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời của dữ liệu theo từng nguồn, tenant, bảng dữ liệu và cửa sổ thời gian. Mỗi lần tỷ lệ bản ghi lỗi vượt ngưỡng, một rule có thể phát ra một tín hiệu:

```text
10:00 tenant=A dataset=orders partition=P0
      rule=REQUIRED_CUSTOMER_ID null_rate=40% -> BREACH
10:05 tenant=A dataset=orders partition=P0
      rule=REQUIRED_CUSTOMER_ID null_rate=45% -> BREACH
10:10 tenant=A dataset=orders partition=P0
      rule=REQUIRED_CUSTOMER_ID null_rate=43% -> BREACH
```

Nếu hệ thống gửi một trang cảnh báo tới người trực vận hành **cho từng receipt**, ba cửa sổ liên tiếp cùng một sự cố sẽ làm người nhận nhận ba thông báo gần giống nhau. Broker giao lại một receipt có thể tạo thông báo thứ tư. Trái lại, một hệ thống “chống nhiễu” quá thô có thể gộp nhầm lỗi của **tenant B** với tenant A, hoặc bỏ qua một **nguồn dữ liệu hoàn toàn mất tín hiệu**.

Mục tiêu của bài học trong chương **Giám sát chất lượng** là xây quy trình phân biệt:

- **Kết quả đánh giá (evaluation result):** quan sát rule đối với một population, cutoff và window cụ thể.
- **Tín hiệu (signal):** điều kiện `BREACH`, `HEALTHY`, `UNKNOWN` hoặc vấn đề về pipeline/coverage được suy ra từ kết quả.
- **Sự cố/incident:** một nhóm tín hiệu cùng nguyên nhân/phạm vi hợp lý, có vòng đời mở, cập nhật, giải quyết.
- **Thông báo/notification:** hành động gửi đến một người/hệ thống, không phải đồng nghĩa một signal.

**Gom nhóm đúng** làm người vận hành thấy một vấn đề thay vì một cơn mưa bản tin. **Chống lặp đúng** không làm mất evidence. **Hạn chế cảnh báo vô ích** phải bảo toàn những cảnh báo thực sự cần xử lý và không dùng việc im lặng làm bằng chứng dữ liệu tốt.

### Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **transport redelivery**, **evaluation retry**, **persistent breach**, **correlated incidents** và **duplicate notification**.
2. Thiết kế khóa định danh ổn định cho event/evaluation, alert fingerprint, incident và notification idempotency.
3. Gom tín hiệu theo đúng **tenant, dataset, rule/version, source partition, scope và thời gian**, không gộp qua ranh giới quyền hoặc business impact.
4. Áp dụng **consecutive-window thresholds, hysteresis, cooldown, suppression, severity escalation, routing, acknowledgement, silence có hạn và auto-resolution** có kiểm soát.
5. Viết PostgreSQL và Java 17 xử lý một golden dataset **19 physical receipts, 16 logical evaluations, 5 incidents mở và 2 incidents giải quyết**, đối chiếu metric có mẫu số.
6. Thiết kế xử lý **missing/unknown evaluation, watermark, source completeness, late arrivals, out-of-order data, flap** và nguồn tham chiếu chưa sẵn sàng.
7. Đo **alert usefulness, dedupe efficacy, false alert/noise, SLO, incident ageing, MTTA/MTTR**, đưa vào runbook, audit và kiểm thử hồi quy.

## 2. Bốn tầng đơn vị đếm cần tách biệt

### 2.1. Từ receipt đến thông báo

```mermaid
flowchart TD
    A["Raw rule-result deliveries"] --> B["Validate schema, provenance, event identity"]
    B --> C{"Same event/version/payload?"}
    C -->|"Verified duplicate"| D["Suppress duplicate processing; count redelivery"]
    C -->|"Identity conflict"| E["Quarantine + data integrity incident"]
    C -->|"New evaluation"| F["Normalize scope, time, rule outcome"]
    F --> G["Compare manifest/reference and DQ coverage"]
    G --> H["BREACH / HEALTHY / UNKNOWN"]
    H --> I["Fingerprint and incident state machine"]
    I --> J{"Open, escalate, resolve or update?"}
    J -->|"Update only"| K["Evidence + metrics, no page"]
    J -->|"Transition"| L["Route, dedupe notification, deliver"]
    D --> M["Auditable receipts / ledger"]
    E --> M
    K --> M
    L --> M
```

Một receipt có thể không sinh signal mới nếu là bản giao lại. Một signal `BREACH` mới có thể chỉ cập nhật **incident đã mở**, không gửi thêm pager. Một incident có thể gửi **thông báo OPEN**, **ESCALATE**, **RESOLVED** và thông báo acknowledgement theo policy, nhưng không được phát lại vô hạn khi worker retry.

### 2.2. Ví dụ về các khóa và phạm vi

| Khái niệm | Khóa gợi ý | Có cố định qua các lần lặp? |
|---|---|---|
| Transport receipt | `(topic,partition,offset,attempt)` | Không, mỗi lần nhận có thể khác. |
| Logical evaluation | `(source,tenant,dataset,rule_id,rule_version,partition,window_start,window_end,source_snapshot_revision)` | Có, khi chính cùng bản đánh giá được gửi lại. |
| Incident fingerprint | `(environment,source,tenant,dataset,rule_id,rule_version,partition,dimension/scope)` | Giữ qua nhiều cửa sổ khi cùng một vấn đề tồn tại. |
| Incident occurrence ID | `fingerprint + open_generation` | Giữ trong một vòng OPEN→RESOLVED; đổi khi sự cố tái phát thật. |
| Notification key | `(incident_occurrence_id,transition_type,revision)` | Có, một transition retry không gửi trùng hiệu ứng. |

**Không dùng một khóa cho cả bốn mục đích.** Nếu fingerprint chứa `window_start`, mỗi cửa sổ bị coi là incident mới và việc gom không hoạt động. Nếu evaluation identity bỏ `window_start`, những cửa sổ hợp lệ sau có thể bị triệt tiêu thành “transport duplicate”. Nếu fingerprint bỏ `tenant_id`, một tenant có thể bị che mất bởi tenant khác và sai phạm vi bảo mật.

Một rule thay version có thể đổi semantics/cutoff. Khi fingerprint chứa `rule_version`, incident v2 được phân biệt rõ; nếu có kế hoạch migration/continuity giữa hai versions, phải có policy liên kết và audit, không tự gộp hai kết quả khác nghĩa.

### 2.3. “Trùng lặp” có nhiều nguyên nhân

| Hiện tượng | Ví dụ | Cách xử lý |
|---|---|---|
| **Delivery duplicate** | Broker redeliver evaluation `EV-02` y hệt. | Dedup bằng identity+payload/version, giữ count receipt. |
| **Evaluation replay** | Cùng window/rule được tính lại trên cùng source snapshot. | Idempotent upsert nếu kết quả tương đương; conflict nếu cùng revision mà payload khác. |
| **Legitimate correction** | Window W1 được re-evaluate với source snapshot revision v2. | New version/retraction/correction theo contract; không discard như duplicate. |
| **Persistent breach** | Null rate 40%,45%,43% ở ba cửa sổ liên tiếp. | Một incident đang mở, cập nhật metrics/evidence, hạn chế repeated pages. |
| **Correlated failures** | Một source outage làm nhiều rule báo FAIL/NOT_EVALUATED. | Có thể gộp dưới parent incident nhưng **giữ child signals/coverage**. |
| **Independent failures** | Cùng rule nhưng tenant khác, partition khác hoặc source khác. | Không gộp tự động nếu owner/impact/isolation khác nhau. |
| **Notification retry** | Pager API nhận request nhưng response timeout. | Notification outbox/inbox idempotency với stable operation ID. |

**Không đồng nhất giảm số notifications với tăng chất lượng dữ liệu.** Có thể giảm thông báo bằng cách tắt rule, hạ coverage hoặc discard dữ liệu; đó là thất bại giám sát, không phải cải thiện.

## 3. Gom nhóm an toàn: fingerprint, scope và root cause

### 3.1. Fingerprint tốt phải giữ những chiều phân biệt sự cố

Trong ví dụ chính:

```text
environment
source_system
tenant_id
dataset_id
rule_id
rule_version
source_partition
```

Được đóng gói thành một **tuple có cấu trúc**, không chỉ nối raw string bằng `"|"` có thể va chạm khi tên trường chứa dấu phân cách. Nếu phải băm fingerprint để lưu/truyền, dùng **canonical serialization/version** của tuple (và hash ổn định) với kiểm soát collision/identity, lưu trường gốc phục vụ điều tra.

Một số rule có scope `WHOLE_DATASET` thay vì per-partition; với rule đó, partition key có thể là một **giá trị scope tường minh**. Không gắn `NULL` tùy tiện làm mọi unknown partition bị gộp chung. Nếu thiếu partition ID bắt buộc, nên tạo `INVALID_ENVELOPE/UNKNOWN_SCOPE` và có owner triage.

### 3.2. Không phải mọi signals cùng root cause đều là một incident đồng cấp

Ví dụ producer A ngừng gửi vào `orders`:

- Completeness theo source manifest bị thiếu.
- Timeliness `lag_minutes` tăng.
- Validity monitor không có dữ liệu để kiểm.
- Một số rule consistency không được đánh giá do thiếu input/reference.

Có thể tạo một **parent incident** `UPSTREAM_SOURCE_UNAVAILABLE` với nhiều **child signals** để tránh pager flood. Nhưng:

1. Giữ từng child signal và coverage/evaluation status.
2. Không biến `NOT_EVALUATED` thành `PASS` để giấu lỗi.
3. Không che một critical failure **độc lập** chỉ vì nó có cùng dataset.
4. Ghi evidence/causal link trước khi tự động correlation; nếu chưa chắc, link là `SUSPECTED_CAUSE` và vẫn giữ xử lý riêng.
5. Chọn owner phù hợp: source team xử lý outage, DQ team xử lý missing results, consumer owner đánh giá business impact.

**Correlation khác dedup:** hai rule khác nhau thường không phải cùng một logical event; chúng chỉ có thể liên quan cùng một root cause.

### 3.3. Hạn chế cardinality nhưng không xóa phạm vi nghiệp vụ

Đừng tạo fingerprint từ từng `record_id` cho rule giám sát tỷ lệ null: một triệu records sẽ tạo một triệu incidents. Ngược lại, nếu issue là **một khoản thanh toán nghi ngờ/critical record-specific** cần hành động riêng, có thể cần record-level case/ticket key.

Tách:

- **Raw rule failures / quarantined rows:** evidence theo record ID.
- **Window-level quality metric:** `invalid_n/assessed_n` theo source/tenant/partition.
- **Incident:** vấn đề có owner, threshold, horizon và action.
- **Notification:** hành động chuyển trạng thái cần được gửi một lần logic.

Để điều tra, incident có thể giữ **count + sample evidence refs được mask**; không nhét toàn bộ raw identifiers/PII vào pager message. Nếu path/template hoặc dynamic map key chứa PII, dùng redaction/grouping thay vì đưa nguyên vào fingerprint ở dashboard công cộng.

### 3.4. Chính sách severity và routing

Ví dụ ngưỡng chỉ để minh họa:

| Rule | BREACH khi | Severity gợi ý | Owner |
|---|---|---|---|
| `REQUIRED_CUSTOMER_ID` | `invalid_n/assessed_n ≥ 0.20`, population hợp lệ. | WARN nếu `<0.50`, CRITICAL nếu ≥0.50. | Order/data source owner. |
| `SOURCE_LAG` | `lag_minutes > 15` theo nguồn và cutoff. | WARN khi >15 đến dưới60; CRITICAL nếu ≥60. | Pipeline/on-call. |
| `SOURCE_COVERAGE` | Expected IDs không được đối soát đủ sau SLA. | CRITICAL/HOLD tùy impact. | Producer + DQ owner. |
| `RULE_EVALUATION_COVERAGE` | Rules không chấm đủ population áp dụng. | UNKNOWN/HOLD, có thể tạo riêng dependency incident. | Rule executor owner. |

**Không cho severity từ dữ liệu thiếu bằng 0**: nguồn không gửi event không có nghĩa null rate=0%. Severity cần xét **consumer impact, affected population, hợp đồng và thời gian kéo dài**. Một lỗi compliance/financial critical có thể yêu cầu mở incident ngay, **không chờ hai windows**.

## 4. Khi nào cảnh báo thực sự nên được gửi?

### 4.1. Ngưỡng, hysteresis và trạng thái

Một chính sách đơn giản cho monitoring window 5 phút:

- **OPEN:** cần **hai cửa sổ BREACH liên tiếp** trên cùng fingerprint khi incident chưa mở.
- **UPDATE:** nếu incident đang OPEN và tiếp tục BREACH, cập nhật count/max/severity nhưng không gửi cùng thông báo OPEN mỗi window.
- **RESOLVE:** cần **hai cửa sổ HEALTHY liên tiếp** và bằng chứng source/evaluation coverage đầy đủ.
- **UNKNOWN:** trạng thái không đủ dữ liệu để xác nhận BREACH/HEALTHY; **không tự resolve** và không coi là đợt healthy.
- **ESCALATE:** severity tăng vượt mức đã thông báo hoặc SLO critical; có thể gửi notification riêng theo policy.

Ngưỡng xác nhận hai cửa sổ làm giảm false alarm từ spike đơn lẻ, nhưng **tăng detection latency**. Với rule critical kiểu mất dữ liệu hoàn toàn, rủi ro tài chính, bảo mật hoặc điều kiện pháp lý, policy có thể `open_after=1` hoặc paging ngay. Phải chọn theo risk budget, không áp ngưỡng hai cửa sổ cho mọi rule.

### 4.2. Hysteresis khác suppression

**Hysteresis** là logic tránh trạng thái OPEN↔RESOLVED nhảy liên tục quanh ngưỡng. Ví dụ yêu cầu hai BREACH để mở và hai HEALTHY để đóng. **Suppression/silence** là việc giữ incident/evidence nhưng **không gửi một nhóm thông báo** trong thời gian/phạm vi nhất định. Chúng giải quyết hai vấn đề khác nhau.

Một số hệ thống dùng **hai ngưỡng khác nhau** để chống flap, ví dụ:

```text
open when null_rate >= 20%
consider healthy only when null_rate < 10%
```

hoặc dùng consecutive windows. Có thể kết hợp hai cách, nhưng phải mô tả trạng thái **giữa các ngưỡng** (NEUTRAL/HOLD, không reset tùy tiện). Bài thực hành dùng **một ngưỡng + hai cửa sổ liên tiếp**, để phép tính minh bạch.

### 4.3. Cooldown, silence và acknowledge

| Cơ chế | Ý nghĩa | Rủi ro nếu lạm dụng |
|---|---|---|
| **Cooldown** | Giới hạn số notification lặp cho cùng incident trong khoảng thời gian. | Có thể bỏ escalation mới hoặc giấu tình trạng kéo dài nếu cấu hình thô. |
| **Scheduled silence** | Không gửi paging trong bảo trì có owner, phạm vi, thời hạn. | Silence không hết hạn trở thành outage giám sát. |
| **Acknowledge (ACK)** | Người trực xác nhận đã nhận/xử lý cảnh báo. | ACK không đồng nghĩa incident được giải quyết hay data đã PASS. |
| **Dedup notification** | Retry cùng transition gửi không tạo thông báo thứ hai. | Nếu key quá rộng, có thể chặn thông báo escalation/resolution. |
| **Routing/grouping** | Gửi một nhóm vấn đề đến owner phù hợp. | Gộp tenant/source không liên quan, làm sai trách nhiệm. |
| **Rate limit/budget** | Giữ ngưỡng thông báo theo team/source. | Nếu chỉ drop excess, incident critical có thể bị bỏ qua. |

Rate limit cần **ưu tiên severity, lưu trạng thái pending và có fallback/escalation**, không xóa evidence sau khi vượt ngân sách. Silence nên giữ `reason,requested_by,approved_by,scope,starts_at,expires_at` và có chính sách chống lạm dụng (đặc biệt CRITICAL).

### 4.4. Một nguồn không có data không được tự coi là HEALTHY

Giả sử cửa sổ 10:15 có **0 records**, nên `invalid_n=0`. Nếu tính `invalid_rate=0/0` thành 0%, incident có thể đóng giả. Cần:

```text
expected_manifest_count = 100
observed_count = 0
evaluation_coverage = 0/100 = 0%
null_rate = N/A (không có assessed population)
source_presence = 0/100 = 0%
signal_status = UNKNOWN or SOURCE_COVERAGE_BREACH
```

**Một rule không báo FAIL không chứng minh dữ liệu tốt** nếu nguồn hoặc evaluator chưa chạy. Hãy giữ source presence và evaluation coverage như first-class monitoring metrics.

## 5. Golden dataset: 19 receipts nhưng chỉ 16 đánh giá logic

Chúng ta quan sát các cửa sổ **5 phút** của hai nguồn giả, hai tenant và hai datasets trong ngày `2026-12-09`. Tất cả các cửa sổ nêu trong bộ mẫu đã có **manifest/cutoff được xác nhận** và **population cần đánh giá đã được xử lý đầy đủ**. Không có kết quả UNKNOWN trong bộ mẫu chính; bài sau sẽ cố ý chèn UNKNOWN để kiểm thử.

### 5.1. Các quy tắc và ngưỡng minh họa

| Rule ID | Đơn vị | BREACH | HEALTHY | Severity khi mở |
|---|---|---|---|---|
| `REQUIRED_CUSTOMER_ID` | `invalid_n / assessed_n` | Tỷ lệ ≥20%, khi `assessed_n>0` và coverage hoàn tất. | Tỷ lệ dưới20%, khi coverage hoàn tất. | WARN nếu dưới50%, CRITICAL nếu từ50%. |
| `SOURCE_LAG` | Số phút lag ≥0 với nguồn đúng scope. | Lag `>15` phút, metric đã được xác thực. | Lag ≤15 phút và nguồn/coverage hợp lệ. | WARN nếu dưới60 phút, CRITICAL nếu ≥60. |

Chính sách incident cho cả hai rule trong bộ ví dụ: **2 BREACH liên tiếp để OPEN, 2 HEALTHY liên tiếp để RESOLVE**, không tự động gửi lại OPEN khi incident còn mở. Trong production phải xét SLA/window finality và rule critical exceptions. Tất cả time points dùng **UTC**.

### 5.2. Mười sáu logical evaluation events

| Event | Giờ UTC | Tenant | Dataset | Source | Rule | Partition | Giá trị | Kết luận |
|---|---|---|---|---|---|---|---|---|
| E01 | 10:00 | A | orders | ORDER_API | REQUIRED_CUSTOMER_ID | P0 | 40/100 | BREACH |
| E02 | 10:05 | A | orders | ORDER_API | REQUIRED_CUSTOMER_ID | P0 | 45/100 | BREACH |
| E03 | 10:10 | A | orders | ORDER_API | REQUIRED_CUSTOMER_ID | P0 | 43/100 | BREACH |
| E04 | 10:15 | A | orders | ORDER_API | REQUIRED_CUSTOMER_ID | P0 | 2/100 | HEALTHY |
| E05 | 10:20 | A | orders | ORDER_API | REQUIRED_CUSTOMER_ID | P0 | 1/100 | HEALTHY |
| E06 | 10:25 | A | orders | ORDER_API | REQUIRED_CUSTOMER_ID | P0 | 0/100 | HEALTHY |
| E07 | 10:00 | A | orders | ORDER_API | SOURCE_LAG | P0 | 25 phút | BREACH |
| E08 | 10:05 | A | orders | ORDER_API | SOURCE_LAG | P0 | 32 phút | BREACH |
| E09 | 10:10 | A | orders | ORDER_API | SOURCE_LAG | P0 | 5 phút | HEALTHY |
| E10 | 10:15 | A | orders | ORDER_API | SOURCE_LAG | P0 | 4 phút | HEALTHY |
| E11 | 10:00 | A | orders | ORDER_API | REQUIRED_CUSTOMER_ID | P1 | 60/100 | BREACH |
| E12 | 10:05 | A | orders | ORDER_API | REQUIRED_CUSTOMER_ID | P1 | 65/100 | BREACH |
| E13 | 10:00 | B | orders | ORDER_API | REQUIRED_CUSTOMER_ID | P0 | 50/100 | BREACH |
| E14 | 10:05 | B | orders | ORDER_API | REQUIRED_CUSTOMER_ID | P0 | 55/100 | BREACH |
| E15 | 10:00 | A | customers | CRM_SYNC | REQUIRED_CUSTOMER_ID | P0 | 50/100 | BREACH |
| E16 | 10:05 | A | customers | CRM_SYNC | REQUIRED_CUSTOMER_ID | P0 | 55/100 | BREACH |

Tất cả records có `rule_version=v1`, `environment=training`, source-event version `v1`, một `event_id` ổn định và payload digest có thể kiểm chứng. Trong CTE SQL bên dưới, tên event `E01..E16` đóng vai trò `event_id` nội bộ fixture.

### 5.3. Ba physical redeliveries có nội dung giống hệt

Transport gửi lại:

```text
receipt-17 -> E01 (exact same event/version/payload)
receipt-18 -> E08 (exact same event/version/payload)
receipt-19 -> E14 (exact same event/version/payload)
```

Vì thế:

\[
\mathrm{PhysicalReceipts}=16+3=19,\quad
\mathrm{DistinctEvaluations}=16.
\]

\[
\mathrm{VerifiedRedeliverySurplus}=19-16=3.
\]

Ba receipts lặp này **không được tăng** bộ đếm breach windows, mở thêm incidents hoặc tạo duplicate pages. Nếu cùng `event_id/version` nhưng payload khác, phải **block identity conflict**; không tự chọn bản mới nhất theo timestamp rồi xem đó là retry hợp lệ.

### 5.4. Năm fingerprints, năm lần mở incident

Khi bỏ `window_start` khỏi incident fingerprint nhưng **giữ nguồn/tenant/dataset/rule/partition**, dữ liệu tạo năm nhóm:

| Incident group | Logical events | Kết quả của state machine | Trạng thái cuối |
|---|---|---|---|
| G1 — A/orders/ORDER_API/REQUIRED_CUSTOMER_ID/P0 | E01–E06 | OPEN tại **10:05 (E02)**; RESOLVED tại **10:20 (E05)**. | RESOLVED |
| G2 — A/orders/ORDER_API/SOURCE_LAG/P0 | E07–E10 | OPEN tại **10:05 (E08)**; RESOLVED tại **10:15 (E10)**. | RESOLVED |
| G3 — A/orders/ORDER_API/REQUIRED_CUSTOMER_ID/P1 | E11–E12 | OPEN tại **10:05 (E12)**. | OPEN |
| G4 — B/orders/ORDER_API/REQUIRED_CUSTOMER_ID/P0 | E13–E14 | OPEN tại **10:05 (E14)**. | OPEN |
| G5 — A/customers/CRM_SYNC/REQUIRED_CUSTOMER_ID/P0 | E15–E16 | OPEN tại **10:05 (E16)**. | OPEN |

Kết quả tổng:

```text
raw physical receipts                19
verified redelivery receipts         3
distinct logical evaluations        16
logical BREACH results              11
logical HEALTHY results              5
raw BREACH receipts                 14 (11 + 3 retries)
distinct incident fingerprints       5
OPEN transition notifications        5
RESOLVED transition notifications    2
total meaningful transitions         7
OPEN incidents at end                3
RESOLVED incidents at end            2
evaluation identity conflicts        0
```

Nếu hệ thống *naive* gửi pager cho **mỗi physical BREACH receipt**, sẽ gửi **14 breach pages**. Theo policy có hysteresis/dedup, chỉ cần **5 OPEN notifications** cho năm vấn đề; các lần duy trì breach chỉ cập nhật evidence. Hệ thống vẫn gửi thêm **2 RESOLVED notifications** phù hợp khi hai incidents khôi phục, tổng **7 transitions**. Không thể lấy `14−7` làm một tỷ lệ “giảm breach pages” nhất quán vì 7 bao gồm **hai loại notification khác nhau**.

Nếu tính riêng OPEN-type page reduction so với **raw breach pages**:

\[
\mathrm{OpenPageReduction}=\frac{14-5}{14}
=\frac{9}{14}\approx64{,}29\%.
\]

Chỉ số này mô tả **chiến lược thông báo trên dữ liệu mẫu**, không nói tỷ lệ sự cố thật ngoài production giảm 64,29%. Sự cố nguồn còn đó dù pager ít kêu hơn.

### 5.5. Những điểm dễ tính sai

1. **E03** là BREACH thứ ba của G1 nhưng không mở G1 lần hai vì đã OPEN.
2. **E04** là HEALTHY đầu tiên sau BREACH, **chưa RESOLVE**.
3. **E05** là HEALTHY thứ hai, G1 mới RESOLVE. **E06** tiếp tục HEALTHY, không tạo notification mới.
4. **E09** mới là HEALTHY đầu tiên của G2; **E10** mới RESOLVE G2.
5. **G3/G4/G5** không tự đóng chỉ vì dữ liệu mẫu ngừng ở 10:05. Chúng vẫn OPEN cho đến khi có hai kết quả HEALTHY hợp lệ hoặc owner xử lý theo policy.
6. **G3 tenant A partition P1** không gộp mất vào G1 tenant A partition P0. **G4 tenant B** cũng không được gộp vào tenant A.
7. **G5 customers/CRM_SYNC** không gộp vào `orders/ORDER_API` chỉ vì trùng tên rule.
8. **Receipt-18 lặp E08** không là cửa sổ BREACH mới ở 10:10, và không được làm `streak=3`.

## 6. Trạng thái incident, severity và thông báo có thể kiểm toán

### 6.1. Mô hình vòng đời

```mermaid
stateDiagram-v2
    [*] --> INACTIVE
    INACTIVE --> PENDING_OPEN: first BREACH
    PENDING_OPEN --> OPEN: second consecutive BREACH
    PENDING_OPEN --> INACTIVE: HEALTHY before threshold
    OPEN --> OPEN: BREACH continuation or evidence update
    OPEN --> PENDING_RESOLVE: first HEALTHY
    PENDING_RESOLVE --> RESOLVED: second consecutive HEALTHY
    PENDING_RESOLVE --> OPEN: new BREACH
    RESOLVED --> PENDING_OPEN: new BREACH occurrence
    OPEN --> OPEN: UNKNOWN / hold, keep state
    PENDING_RESOLVE --> PENDING_RESOLVE: UNKNOWN / no false close
```

Sơ đồ mô tả **logic đơn giản** của bài. Trên production có thể có `ACKNOWLEDGED`, `SILENCED`, `ESCALATED`, `BLOCKED`, `CLOSED_BY_OPERATOR`, nhưng các trạng thái giao tiếp đó **không thay thế kết quả chất lượng của rule**. Một incident ACK vẫn có thể OPEN và cần khắc phục.

### 6.2. Mở lại sau RESOLVED

Nếu G1 đã RESOLVED tại10:20, rồi tại10:30 và10:35 có hai BREACH đầy đủ và liên tiếp, hệ thống tạo **incident occurrence mới** (generation 2) cùng fingerprint. Không “khóa vĩnh viễn” fingerprint vì nó đã xuất hiện hôm qua. Hai phạm vi:

```text
fingerprint       = same source/tenant/dataset/rule/partition
incident occurrence = fingerprint + open_generation
```

Mọi lần update/retry của generation 1 vẫn phải map về generation 1; một breach tái phát có đủ điều kiện sau khi đã RESOLVED mới sinh generation 2.

### 6.3. Flapping và reset streaks

Xét chuỗi `BREACH, BREACH, HEALTHY, BREACH, BREACH`. Khi incident mở ở phần tử thứ hai, một HEALTHY đơn lẻ **chưa đủ đóng**; hai BREACH cuối chỉ duy trì OPEN, **không gửi OPEN mới**. Code dùng phương pháp đơn giản “mỗi run của BREACH có streak≥2 thì OPEN” mà **không kiểm current incident state** sẽ gửi duplicate OPEN sai. Bởi vậy SQL phân tích streak cần đi với **stateful incident lifecycle** hoặc query recursive đúng điều kiện; phần Java sau minh họa state machine.

Với `UNKNOWN`, phải định nghĩa rõ policy: giữ OPEN, không tăng healthy streak; có thể reset streak hoặc pause deadline dựa trên source coverage. Ví dụ ở mục 8 dùng **reset healthy streak** khi UNKNOWN, vì không có bằng chứng liên tục về việc hồi phục.

### 6.4. Severity escalation không nằm trong cooldown chung

Giả sử một incident WARN đã OPEN, nhưng null rate tăng từ 40% lên 80% ở một cửa sổ hoàn tất. Cần **ESCALATE** đến CRITICAL theo rule policy, có thể bypass suppression dành cho repeated WARN pages. Không mở incident thứ hai cùng fingerprint chỉ vì severity thay đổi. Nếu sau đó giảm về WARN nhưng vẫn BREACH, cần định nghĩa severity downgrade/notification policy riêng, không tự RESOLVE.

Nếu severity được tính trên window đã thiếu 70% expected events, không thể công bố đầy đủ “null rate chỉ 10%” như bằng chứng tốt. Coverage gate có ưu tiên trước việc resolve hay hạ severity.

### 6.5. Notification idempotency và trạng thái delivery

Đề xuất:

```text
notification_operation_id:
  (incident_occurrence_id, transition_type, transition_revision)

outbox states:
  PENDING -> DELIVERING -> CONFIRMED
                         -> RETRYABLE_ERROR
                         -> DEAD_LETTER / MANUAL_REVIEW
```

Publisher có thể crash **sau khi pager nhận message nhưng trước khi outbox đánh dấu CONFIRMED**. Khi gửi lại, destination cần nhận ra **cùng operation ID** để không tạo thông báo trùng. Nếu pager không hỗ trợ idempotency, dùng adapter/inbox do hệ thống kiểm soát, reconciliation và mức bảo đảm được công bố; không tự hứa exactly-once external delivery.

### 6.6. ACK/silence không đổi outcome của DQ rule

Ví dụ G3 OPEN/CRITICAL:

```text
rule_outcome: BREACH
incident_lifecycle: OPEN
ack_status: ACKNOWLEDGED_BY_OWNER
notification_status: SILENCED_UNTIL_11:00
data_release_gate: HOLD
```

Không được đổi thành `rule_outcome=PASS` chỉ vì on-call ACK hoặc tạm silence. Nếu incident kéo dài qua thời hạn silence, notification routing cần tái hoạt động hoặc escalation theo policy; evidence phải giữ suốt.

## 7. PostgreSQL: dedupe, fingerprint và state machine theo cửa sổ

Ví dụ dùng cú pháp PostgreSQL với CTE `WITH RECURSIVE` và `VALUES`; không cần tạo bảng hoặc truy cập production. Nó cố ý thể hiện **hai phạm vi khóa**: event identity dùng để chống redelivery và incident fingerprint dùng để gom qua windows. Rule metrics được chấm chỉ khi giá trị và mẫu số hợp lệ; trong mẫu này mỗi fingerprint có **một đánh giá cuối cùng cho mỗi window**.

### 7.1. Truy vấn đầy đủ, tự chứa

```sql
WITH RECURSIVE
base(
    event_id,environment,source_system,tenant_id,dataset_id,
    rule_id,rule_version,source_partition,window_start,
    invalid_n,assessed_n,lag_minutes,source_event_version
) AS (
    VALUES
    ('E01'::text,'training'::text,'ORDER_API'::text,'A'::text,
     'orders'::text,'REQUIRED_CUSTOMER_ID'::text,'v1'::text,
     'P0'::text,TIMESTAMPTZ '2026-12-09 10:00:00+00',
     40::bigint,100::bigint,NULL::numeric,'v1'::text),
    ('E02','training','ORDER_API','A','orders',
     'REQUIRED_CUSTOMER_ID','v1','P0',
     '2026-12-09 10:05:00+00',45,100,NULL,'v1'),
    ('E03','training','ORDER_API','A','orders',
     'REQUIRED_CUSTOMER_ID','v1','P0',
     '2026-12-09 10:10:00+00',43,100,NULL,'v1'),
    ('E04','training','ORDER_API','A','orders',
     'REQUIRED_CUSTOMER_ID','v1','P0',
     '2026-12-09 10:15:00+00',2,100,NULL,'v1'),
    ('E05','training','ORDER_API','A','orders',
     'REQUIRED_CUSTOMER_ID','v1','P0',
     '2026-12-09 10:20:00+00',1,100,NULL,'v1'),
    ('E06','training','ORDER_API','A','orders',
     'REQUIRED_CUSTOMER_ID','v1','P0',
     '2026-12-09 10:25:00+00',0,100,NULL,'v1'),
    ('E07','training','ORDER_API','A','orders',
     'SOURCE_LAG','v1','P0',
     '2026-12-09 10:00:00+00',NULL,NULL,25,'v1'),
    ('E08','training','ORDER_API','A','orders',
     'SOURCE_LAG','v1','P0',
     '2026-12-09 10:05:00+00',NULL,NULL,32,'v1'),
    ('E09','training','ORDER_API','A','orders',
     'SOURCE_LAG','v1','P0',
     '2026-12-09 10:10:00+00',NULL,NULL,5,'v1'),
    ('E10','training','ORDER_API','A','orders',
     'SOURCE_LAG','v1','P0',
     '2026-12-09 10:15:00+00',NULL,NULL,4,'v1'),
    ('E11','training','ORDER_API','A','orders',
     'REQUIRED_CUSTOMER_ID','v1','P1',
     '2026-12-09 10:00:00+00',60,100,NULL,'v1'),
    ('E12','training','ORDER_API','A','orders',
     'REQUIRED_CUSTOMER_ID','v1','P1',
     '2026-12-09 10:05:00+00',65,100,NULL,'v1'),
    ('E13','training','ORDER_API','B','orders',
     'REQUIRED_CUSTOMER_ID','v1','P0',
     '2026-12-09 10:00:00+00',50,100,NULL,'v1'),
    ('E14','training','ORDER_API','B','orders',
     'REQUIRED_CUSTOMER_ID','v1','P0',
     '2026-12-09 10:05:00+00',55,100,NULL,'v1'),
    ('E15','training','CRM_SYNC','A','customers',
     'REQUIRED_CUSTOMER_ID','v1','P0',
     '2026-12-09 10:00:00+00',50,100,NULL,'v1'),
    ('E16','training','CRM_SYNC','A','customers',
     'REQUIRED_CUSTOMER_ID','v1','P0',
     '2026-12-09 10:05:00+00',55,100,NULL,'v1')
),
raw_receipts AS (
    SELECT 'original-' || event_id AS receipt_id, b.*
    FROM base AS b
    UNION ALL
    SELECT 'redelivery-' || event_id AS receipt_id, b.*
    FROM base AS b
    WHERE event_id IN ('E01','E08','E14')
),
identity_profile AS (
    SELECT
        event_id,
        COUNT(*) AS receipt_count,
        COUNT(DISTINCT ROW(
            environment,source_system,tenant_id,dataset_id,
            rule_id,rule_version,source_partition,window_start,
            invalid_n,assessed_n,lag_minutes,source_event_version
        )) AS payload_variants
    FROM raw_receipts
    GROUP BY event_id
),
numbered_receipts AS (
    SELECT
        r.*,
        ROW_NUMBER() OVER (
            PARTITION BY r.event_id
            ORDER BY r.receipt_id
        ) AS receipt_rank
    FROM raw_receipts AS r
),
canonical_evaluations AS (
    SELECT r.*
    FROM numbered_receipts AS r
    JOIN identity_profile AS p USING(event_id)
    WHERE r.receipt_rank=1 AND p.payload_variants=1
),
scoped_evaluations AS (
    SELECT
        c.*,
        jsonb_build_array(
            c.environment,c.source_system,c.tenant_id,c.dataset_id,
            c.rule_id,c.rule_version,c.source_partition
        )::text AS incident_fingerprint
    FROM canonical_evaluations AS c
),
signals AS (
    SELECT
        s.*,
        CASE
            WHEN rule_id='REQUIRED_CUSTOMER_ID'
             AND assessed_n>0
             AND invalid_n BETWEEN 0 AND assessed_n
             AND invalid_n::numeric/NULLIF(assessed_n,0) >= 0.20
                THEN 'BREACH'
            WHEN rule_id='REQUIRED_CUSTOMER_ID'
             AND assessed_n>0
             AND invalid_n BETWEEN 0 AND assessed_n
                THEN 'HEALTHY'
            WHEN rule_id='SOURCE_LAG'
             AND lag_minutes>=0
             AND lag_minutes>15
                THEN 'BREACH'
            WHEN rule_id='SOURCE_LAG'
             AND lag_minutes>=0
                THEN 'HEALTHY'
            ELSE 'UNKNOWN'
        END AS signal_status,
        CASE
            WHEN rule_id='REQUIRED_CUSTOMER_ID'
              AND assessed_n>0 AND invalid_n BETWEEN 0 AND assessed_n
              AND invalid_n::numeric/NULLIF(assessed_n,0)>=0.50
                THEN 'CRITICAL'
            WHEN rule_id='SOURCE_LAG' AND lag_minutes>=60
                THEN 'CRITICAL'
            ELSE 'WARN'
        END AS observed_severity
    FROM scoped_evaluations AS s
),
ordered_signals AS (
    SELECT
        s.*,
        ROW_NUMBER() OVER (
            PARTITION BY incident_fingerprint
            ORDER BY window_start,event_id
        ) AS seq
    FROM signals AS s
),
incident_walk AS (
    -- Hàng đầu của mỗi fingerprint chỉ tích lũy 1 streak.
    SELECT
        o.incident_fingerprint,o.event_id,o.window_start,
        o.signal_status,o.observed_severity,o.seq,
        CASE WHEN o.signal_status='BREACH'
             THEN 1 ELSE 0 END::integer AS breach_streak,
        CASE WHEN o.signal_status='HEALTHY'
             THEN 1 ELSE 0 END::integer AS healthy_streak,
        'INACTIVE'::text AS incident_state,
        0::bigint AS incident_generation,
        NULL::text AS transition
    FROM ordered_signals AS o
    WHERE o.seq=1

    UNION ALL

    SELECT
        o.incident_fingerprint,o.event_id,o.window_start,
        o.signal_status,o.observed_severity,o.seq,
        ns.breach_streak,ns.healthy_streak,
        CASE
            WHEN p.incident_state<>'OPEN'
              AND o.signal_status='BREACH'
              AND ns.breach_streak>=2
                THEN 'OPEN'
            WHEN p.incident_state='OPEN'
              AND o.signal_status='HEALTHY'
              AND ns.healthy_streak>=2
                THEN 'RESOLVED'
            ELSE p.incident_state
        END AS incident_state,
        CASE
            WHEN p.incident_state<>'OPEN'
              AND o.signal_status='BREACH'
              AND ns.breach_streak>=2
                THEN p.incident_generation+1
            ELSE p.incident_generation
        END AS incident_generation,
        CASE
            WHEN p.incident_state<>'OPEN'
              AND o.signal_status='BREACH'
              AND ns.breach_streak>=2
                THEN 'OPEN'
            WHEN p.incident_state='OPEN'
              AND o.signal_status='HEALTHY'
              AND ns.healthy_streak>=2
                THEN 'RESOLVED'
            ELSE NULL::text
        END AS transition
    FROM incident_walk AS p
    JOIN ordered_signals AS o
      ON o.incident_fingerprint=p.incident_fingerprint
     AND o.seq=p.seq+1
    CROSS JOIN LATERAL (
        SELECT
            CASE WHEN o.signal_status='BREACH'
                 THEN CASE WHEN p.signal_status='BREACH'
                           THEN p.breach_streak+1 ELSE 1 END
                 ELSE 0 END::integer AS breach_streak,
            CASE WHEN o.signal_status='HEALTHY'
                 THEN CASE WHEN p.signal_status='HEALTHY'
                           THEN p.healthy_streak+1 ELSE 1 END
                 ELSE 0 END::integer AS healthy_streak
    ) AS ns
),
latest_by_fingerprint AS (
    SELECT DISTINCT ON (incident_fingerprint)
        incident_fingerprint,incident_state
    FROM incident_walk
    ORDER BY incident_fingerprint,seq DESC
),
stats AS (
    SELECT
        (SELECT COUNT(*) FROM raw_receipts) AS physical_receipts,
        (SELECT COUNT(*) FROM canonical_evaluations)
            AS logical_evaluations,
        (SELECT COALESCE(
            SUM(receipt_count-1) FILTER (WHERE payload_variants=1),
            0::numeric
         ) FROM identity_profile) AS verified_redelivery_surplus,
        (SELECT COUNT(*) FROM identity_profile
         WHERE payload_variants>1) AS identity_conflict_ids,
        (SELECT COUNT(DISTINCT incident_fingerprint)
         FROM ordered_signals) AS incident_fingerprints,
        (SELECT COUNT(*) FROM incident_walk
         WHERE signal_status='BREACH') AS logical_breaches,
        (SELECT COUNT(*) FROM incident_walk
         WHERE signal_status='HEALTHY') AS logical_healthy,
        (SELECT COUNT(*) FROM incident_walk
         WHERE transition='OPEN') AS open_notifications,
        (SELECT COUNT(*) FROM incident_walk
         WHERE transition='RESOLVED') AS resolved_notifications,
        (SELECT COUNT(*) FROM latest_by_fingerprint
         WHERE incident_state='OPEN') AS open_at_end
)
SELECT
    o.event_id,o.window_start,
    o.source_system,o.tenant_id,o.dataset_id,
    o.rule_id,o.source_partition,
    w.signal_status,w.breach_streak,w.healthy_streak,
    w.incident_state,w.incident_generation,w.transition,
    st.physical_receipts,st.logical_evaluations,
    st.verified_redelivery_surplus,st.identity_conflict_ids,
    st.incident_fingerprints,st.logical_breaches,st.logical_healthy,
    st.open_notifications,st.resolved_notifications,st.open_at_end
FROM incident_walk AS w
JOIN ordered_signals AS o
  ON o.incident_fingerprint=w.incident_fingerprint
 AND o.event_id=w.event_id
CROSS JOIN stats AS st
ORDER BY o.event_id;
```

### 7.2. Đọc kết quả đúng

Truy vấn trả **16 dòng** (mỗi logical evaluation một dòng) sau khi loại ba physical redeliveries. Các cột `stats` toàn bộ run **lặp lại trên từng dòng**; không được SUM chúng để tính lại số receipts.

| Event | Signal | Breach streak | Healthy streak | Incident state | Transition |
|---|---|---:|---:|---|---|
| E01 | BREACH | 1 | 0 | INACTIVE | *NULL* |
| E02 | BREACH | 2 | 0 | OPEN | **OPEN** |
| E03 | BREACH | 3 | 0 | OPEN | *NULL* |
| E04 | HEALTHY | 0 | 1 | OPEN | *NULL* |
| E05 | HEALTHY | 0 | 2 | RESOLVED | **RESOLVED** |
| E06 | HEALTHY | 0 | 3 | RESOLVED | *NULL* |
| E07 | BREACH | 1 | 0 | INACTIVE | *NULL* |
| E08 | BREACH | 2 | 0 | OPEN | **OPEN** |
| E09 | HEALTHY | 0 | 1 | OPEN | *NULL* |
| E10 | HEALTHY | 0 | 2 | RESOLVED | **RESOLVED** |
| E11 | BREACH | 1 | 0 | INACTIVE | *NULL* |
| E12 | BREACH | 2 | 0 | OPEN | **OPEN** |
| E13 | BREACH | 1 | 0 | INACTIVE | *NULL* |
| E14 | BREACH | 2 | 0 | OPEN | **OPEN** |
| E15 | BREACH | 1 | 0 | INACTIVE | *NULL* |
| E16 | BREACH | 2 | 0 | OPEN | **OPEN** |

Các stats lặp trên 16 dòng phải là:

```text
physical_receipts=19
logical_evaluations=16
verified_redelivery_surplus=3
identity_conflict_ids=0
incident_fingerprints=5
logical_breaches=11
logical_healthy=5
open_notifications=5
resolved_notifications=2
open_at_end=3
```

### 7.3. Tại sao không `SELECT DISTINCT` tùy tiện?

Nếu làm:

```sql
SELECT DISTINCT rule_id,source_partition
FROM raw_monitoring_events;
```

ta sẽ làm mất tenant/dataset/source/window và nhiều sự cố hợp lệ có cùng tên rule/partition. Hơn nữa, `SELECT DISTINCT` không kiểm sự kiện có **cùng ID nhưng payload mâu thuẫn**. Đúng quy trình là:

1. Scope identity theo `source,tenant,event_id,event_version` thực tế.
2. Verify payload equivalence (canonical digest + required metadata/rule version) trước khi dedupe.
3. Giữ **một** canonical evaluation khi đã verified.
4. Nếu same ID/version nhưng payload variants khác, phát `IDENTITY_CONFLICT` và **không tùy tiện chọn một bản**.
5. Nếu bản đánh giá mới của cùng window có revision khác, áp **monotonic latest revision/retraction semantics** trước khi tính incident states.

CTE `identity_profile` của bài chỉ dùng `event_id` vì **fixture bảo đảm duy nhất toàn tập**. Trong production phải thêm source/tenant/version vào khóa; nếu event ID có thể trùng giữa hai tenants, chỉ `PARTITION BY event_id` sẽ gây mất dữ liệu.

### 7.4. Vai trò của fingerprint trong câu SQL

`jsonb_build_array(...)::text` ghép các trường có thứ tự thành một representation cho ví dụ. Không dùng đơn giản `source || '|' || tenant || '|' || dataset` khi một field có thể chứa dấu `|` và gây va chạm. Production có thể lưu composite columns cùng một `fingerprint_hash` được tính từ **canonical serializer có version**.

Fingerprint **không chứa window_start** để các kết quả cùng vấn đề nối được qua thời gian. Tuy nhiên **evaluation identity** vẫn chứa window_start để không loại bỏ tín hiệu hợp lệ của cửa sổ khác.

### 7.5. Những điều kiện tiền đề của recursive state machine

Truy vấn giả định:

- Một **final** logical evaluation cho mỗi fingerprint/window trong dataset.
- Các cửa sổ đều có thứ tự và không bị mất; `seq+1` đồng nghĩa **hai cửa sổ 5 phút liên tiếp trong fixture**, không có gap.
- Source coverage/reference/assessment đủ để BREACH hoặc HEALTHY có nghĩa.
- Không có event revision đến muộn sau khi state đã được xuất ra sink.
- `open_after=2` và `resolve_after=2` cho toàn bộ rules mẫu.

Nếu có cửa sổ 10:05 vắng, 10:00 và 10:10 có `seq` liên tiếp nhưng **không phải window kề nhau**. Production phải có **expected time grid**, watermark/manifest cutoff, explicit UNKNOWN slots và không để hai BREACH cách nhau 10 phút được tính như consecutive 5-minute windows. Cũng không nên chạy lại recursive query trên bảng đầy đủ rồi **append mọi OPEN**: cần versioned/idempotent notification sink và khả năng retract/replace khi có late corrections.

### 7.6. Kiểm tra gap trước khi dùng consecutive counters

Một cách kiểm tra cửa sổ bị ngắt:

```sql
-- Minh họa trên bảng giả định có đúng cột nguồn.
-- Mỗi dòng đã là canonical per (fingerprint, window_start).
WITH ordered AS (
    SELECT
        fingerprint,window_start,
        LAG(window_start) OVER (
            PARTITION BY fingerprint
            ORDER BY window_start
        ) AS prior_window
    FROM dq_canonical_window_evaluations
    WHERE evaluation_run_id=:run_id
)
SELECT fingerprint,prior_window,window_start
FROM ordered
WHERE prior_window IS NOT NULL
  AND window_start-prior_window<>INTERVAL '5 minutes';
```

**Hạn chế:** truy vấn chỉ nhận ra gap **giữa hai rows đã có**. Nó không phát hiện việc **toàn bộ dataset/fingerprint** biến mất trước window đầu hoặc sau window cuối, và không chứng minh source manifest đủ. Cần so với expected windows/partitions riêng để tạo signal `SOURCE_COVERAGE_BREACH` hoặc `NOT_EVALUATED` khi mất dữ liệu.

### 7.7. Không đồng nhất missing measurements với HEALTHY

Nếu `assessed_n=NULL` hoặc `assessed_n=0` trong rule null, câu SQL `signals` trả **UNKNOWN**, không tính tỷ lệ0. Nếu `invalid_n>assessed_n`, trả UNKNOWN vì metric invalid, cần điều tra upstream counts. Nếu `lag_minutes=NULL` hoặc âm, cũng không tự HEALTHY. Trong production, thêm validator báo `INVALID_METRIC_ENVELOPE` và coverage incident; chưa có evidence thì **không resolve**.

### 7.8. Query tổng hợp incident từ lịch sử thay vì page theo raw events

Khi muốn dashboard theo owner/tenant, nên dùng state/projection hoặc query kết quả incident transitions đã dedup:

```sql
-- Các bảng ở đây là contract minh họa cho production.
-- Chỉ đếm latest incident occurrences, không nhân bởi signals.
SELECT
    tenant_id,source_system,dataset_id,
    COUNT(*) FILTER (
        WHERE lifecycle='OPEN'
    ) AS open_incident_n,
    COUNT(*) FILTER (
        WHERE lifecycle='RESOLVED'
    ) AS resolved_incident_n
FROM dq_incident_current
WHERE environment=:environment
GROUP BY tenant_id,source_system,dataset_id;
```

Để đếm **incident occurrences lịch sử**, dùng bảng transitions/occurrences theo khóa `fingerprint+generation`; bảng current chỉ có trạng thái hiện tại và có thể không phản ánh số lần reopen trong quá khứ. Không JOIN incidents với mọi signals rồi `COUNT(*)` mà quên `DISTINCT incident_occurrence_id`.

## 8. Java 17: gom tín hiệu và điều khiển incident theo trạng thái

Ví dụ Java sau chạy trong **JDK 17 thuần**, không dùng broker/framework. Nó hiện thực đầy đủ các bước:

1. Nhận 19 receipts, xác nhận cùng `event_id` có cùng evaluation payload rồi loại 3 redeliveries.
2. Group canonical evaluations bằng **typed fingerprint tuple** thay vì nối string mơ hồ.
3. Sắp xếp windows tăng dần, **chặn gap** trong bộ 5-minute fixtures thay vì âm thầm coi chúng là liên tiếp.
4. Chuyển metric thành `BREACH/HEALTHY/UNKNOWN`.
5. Mở incident sau hai BREACH liên tiếp, đóng sau hai HEALTHY liên tiếp.
6. Không mở lại trong chuỗi BREACH nếu incident đang OPEN; giữ UNKNOWN không tự giải quyết.
7. Tạo `OPEN/RESOLVED/ESCALATE` transitions với notification keys có định danh riêng; so tổng đúng golden dataset.

**Giới hạn mô hình:** tất cả rule results của sample đã là final, nguồn đã đủ coverage, các event IDs duy nhất trong fixture, một rule outcome per fingerprint/window, không có correction revision hay external side effects. Production phải dùng durable state/checkpoints, outbox/inbox, source/tenant/version-scoped event IDs, timezone, manifest and incident reconciliation.

### 8.1. Lớp `QualityAlertDemo.java` chạy độc lập

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class QualityAlertDemo {
    private static final Instant ORIGIN =
        Instant.parse("2026-12-09T10:00:00Z");
    private static final long WINDOW_SECONDS = 300L;
    private static final String NULL_RULE =
        "REQUIRED_CUSTOMER_ID";
    private static final String LAG_RULE = "SOURCE_LAG";

    public enum Signal { BREACH, HEALTHY, UNKNOWN }
    public enum Severity { WARN, CRITICAL }
    public enum Kind { OPEN, RESOLVED, ESCALATE }

    public record Evaluation(
        String eventId,
        String environment,
        String sourceSystem,
        String tenantId,
        String datasetId,
        String ruleId,
        String ruleVersion,
        String sourcePartition,
        Instant windowStart,
        Integer invalidN,
        Integer assessedN,
        Integer lagMinutes,
        String sourceEventVersion
    ) {}

    public record Receipt(String receiptId, Evaluation evaluation) {}

    public record Fingerprint(
        String environment,
        String sourceSystem,
        String tenantId,
        String datasetId,
        String ruleId,
        String ruleVersion,
        String sourcePartition
    ) {}

    public record NotificationKey(
        Fingerprint fingerprint,
        long incidentGeneration,
        Kind transitionKind,
        int transitionRevision
    ) {}

    public record Transition(
        String triggeringEventId,
        Instant windowStart,
        NotificationKey notificationKey,
        Severity severity
    ) {}

    public record Report(
        int physicalReceipts,
        int verifiedRedeliveryReceipts,
        int distinctLogicalEvaluations,
        int logicalBreaches,
        int logicalHealthy,
        int distinctIncidentFingerprints,
        int openNotifications,
        int resolvedNotifications,
        int escalations,
        int openIncidentsAtEnd,
        List<Transition> transitions
    ) {}

    private static final class IncidentState {
        int breachStreak = 0;
        int healthyStreak = 0;
        boolean open = false;
        long generation = 0L;
        Severity highestNotifiedSeverity = Severity.WARN;
    }

    private QualityAlertDemo() {}

    private static Evaluation checked(Evaluation e) {
        Objects.requireNonNull(e);
        if (e.eventId() == null || e.eventId().isBlank()
            || e.environment() == null
            || e.sourceSystem() == null
            || e.tenantId() == null
            || e.datasetId() == null
            || e.ruleId() == null
            || e.ruleVersion() == null
            || e.sourcePartition() == null
            || e.windowStart() == null
            || e.sourceEventVersion() == null) {
            throw new IllegalArgumentException(
                "INVALID_EVALUATION_ENVELOPE");
        }
        if (!e.windowStart().equals(
            ORIGIN.plusSeconds(
                Math.floorDiv(
                    e.windowStart().getEpochSecond()
                      - ORIGIN.getEpochSecond(),
                    WINDOW_SECONDS
                ) * WINDOW_SECONDS))) {
            throw new IllegalArgumentException(
                "WINDOW_NOT_ALIGNED_TO_5_MINUTES");
        }
        return e;
    }

    private static Fingerprint fingerprint(Evaluation e) {
        return new Fingerprint(
            e.environment(),e.sourceSystem(),e.tenantId(),
            e.datasetId(),e.ruleId(),e.ruleVersion(),
            e.sourcePartition());
    }

    private static Signal status(Evaluation e) {
        if (NULL_RULE.equals(e.ruleId())) {
            if (e.invalidN() == null || e.assessedN() == null
                || e.assessedN() <= 0 || e.invalidN() < 0
                || e.invalidN() > e.assessedN()) {
                return Signal.UNKNOWN;
            }
            // So sánh integer cross-products, không dùng floating point.
            return 5L * e.invalidN() >= e.assessedN()
                ? Signal.BREACH : Signal.HEALTHY;
        }
        if (LAG_RULE.equals(e.ruleId())) {
            if (e.lagMinutes() == null || e.lagMinutes() < 0) {
                return Signal.UNKNOWN;
            }
            return e.lagMinutes() > 15
                ? Signal.BREACH : Signal.HEALTHY;
        }
        return Signal.UNKNOWN;
    }

    private static Severity severity(Evaluation e) {
        if (NULL_RULE.equals(e.ruleId())
            && e.invalidN() != null && e.assessedN() != null
            && e.assessedN() > 0
            && 2L * e.invalidN() >= e.assessedN()) {
            return Severity.CRITICAL;
        }
        if (LAG_RULE.equals(e.ruleId())
            && e.lagMinutes() != null && e.lagMinutes() >= 60) {
            return Severity.CRITICAL;
        }
        return Severity.WARN;
    }

    private static void emit(
        List<Transition> out,
        Set<NotificationKey> emittedKeys,
        Fingerprint key,
        IncidentState state,
        Evaluation event,
        Kind kind,
        Severity level
    ) {
        // Trong demo mỗi kind phát tối đa một lần mỗi occurrence.
        // Production có thể có nhiều escalation revisions có version.
        NotificationKey id = new NotificationKey(
            key,state.generation,kind,1);
        if (emittedKeys.add(id)) {
            out.add(new Transition(
                event.eventId(),event.windowStart(),id,level));
        }
    }

    public static Report process(List<Receipt> raw) {
        Objects.requireNonNull(raw);
        Map<String,Evaluation> canonical = new HashMap<>();
        Set<String> receiptIds = new HashSet<>();
        int verifiedRedeliveries = 0;

        for (Receipt receipt : raw) {
            Objects.requireNonNull(receipt);
            if (!receiptIds.add(receipt.receiptId())) {
                throw new IllegalStateException(
                    "DUPLICATE_RECEIPT_ID");
            }
            Evaluation e = checked(receipt.evaluation());
            Evaluation prior = canonical.putIfAbsent(
                e.eventId(),e);
            if (prior != null) {
                // Equality includes source scope, window,
                // value, rule/version, not just event ID.
                if (!prior.equals(e)) {
                    throw new IllegalStateException(
                        "IDENTITY_PAYLOAD_CONFLICT: " + e.eventId());
                }
                verifiedRedeliveries++;
            }
        }

        Map<Fingerprint,List<Evaluation>> groups = new HashMap<>();
        int breachCount = 0;
        int healthyCount = 0;
        for (Evaluation e : canonical.values()) {
            groups.computeIfAbsent(
                fingerprint(e),ignored -> new ArrayList<>()).add(e);
            switch (status(e)) {
                case BREACH -> breachCount++;
                case HEALTHY -> healthyCount++;
                case UNKNOWN -> { /* no fabricated healthy */ }
            }
        }

        List<Transition> transitions = new ArrayList<>();
        Set<NotificationKey> emittedKeys = new HashSet<>();
        int openAtEnd = 0;

        for (var group : groups.entrySet()) {
            Fingerprint key = group.getKey();
            List<Evaluation> evaluations = group.getValue();
            evaluations.sort(
                Comparator.comparing(Evaluation::windowStart)
                    .thenComparing(Evaluation::eventId));
            IncidentState state = new IncidentState();
            Instant previousWindow = null;
            for (Evaluation e : evaluations) {
                if (previousWindow != null &&
                    !e.windowStart().equals(
                        previousWindow.plusSeconds(WINDOW_SECONDS))) {
                    throw new IllegalStateException(
                        "NON_CONSECUTIVE_OR_DUPLICATE_WINDOWS");
                }
                previousWindow = e.windowStart();
                Signal current = status(e);

                if (current == Signal.UNKNOWN) {
                    state.breachStreak = 0;
                    state.healthyStreak = 0;
                    // Không đóng incident bằng unknown.
                    continue;
                }
                if (current == Signal.BREACH) {
                    state.breachStreak++;
                    state.healthyStreak = 0;
                    Severity level = severity(e);
                    if (!state.open && state.breachStreak >= 2) {
                        state.open = true;
                        state.generation++;
                        state.highestNotifiedSeverity = level;
                        emit(transitions,emittedKeys,key,state,e,
                            Kind.OPEN,level);
                    } else if (state.open &&
                        level.ordinal() >
                          state.highestNotifiedSeverity.ordinal()) {
                        state.highestNotifiedSeverity = level;
                        emit(transitions,emittedKeys,key,state,e,
                            Kind.ESCALATE,level);
                    }
                } else {
                    state.healthyStreak++;
                    state.breachStreak = 0;
                    if (state.open && state.healthyStreak >= 2) {
                        state.open = false;
                        emit(transitions,emittedKeys,key,state,e,
                            Kind.RESOLVED,
                            state.highestNotifiedSeverity);
                    }
                }
            }
            if (state.open) openAtEnd++;
        }

        transitions.sort(
            Comparator.comparing(Transition::windowStart)
                .thenComparing(Transition::triggeringEventId));
        int openN = 0;
        int resolvedN = 0;
        int escalationN = 0;
        for (Transition t : transitions) {
            switch (t.notificationKey().transitionKind()) {
                case OPEN -> openN++;
                case RESOLVED -> resolvedN++;
                case ESCALATE -> escalationN++;
            }
        }
        return new Report(
            raw.size(),verifiedRedeliveries,canonical.size(),
            breachCount,healthyCount,groups.size(),
            openN,resolvedN,escalationN,openAtEnd,
            List.copyOf(transitions));
    }

    private static Instant window(int minute) {
        return ORIGIN.plusSeconds(60L*minute);
    }

    private static Evaluation required(
        String eventId,String source,String tenant,
        String dataset,String partition,int minute,int invalidN
    ) {
        return new Evaluation(
            eventId,"training",source,tenant,dataset,
            NULL_RULE,"v1",partition,window(minute),
            invalidN,100,null,"v1");
    }

    private static Evaluation lag(
        String eventId,int minute,int lagMinutes
    ) {
        return new Evaluation(
            eventId,"training","ORDER_API","A","orders",
            LAG_RULE,"v1","P0",window(minute),
            null,null,lagMinutes,"v1");
    }

    public static List<Receipt> goldenReceipts() {
        List<Evaluation> originals = List.of(
            required("E01","ORDER_API","A","orders","P0",0,40),
            required("E02","ORDER_API","A","orders","P0",5,45),
            required("E03","ORDER_API","A","orders","P0",10,43),
            required("E04","ORDER_API","A","orders","P0",15,2),
            required("E05","ORDER_API","A","orders","P0",20,1),
            required("E06","ORDER_API","A","orders","P0",25,0),
            lag("E07",0,25),lag("E08",5,32),
            lag("E09",10,5),lag("E10",15,4),
            required("E11","ORDER_API","A","orders","P1",0,60),
            required("E12","ORDER_API","A","orders","P1",5,65),
            required("E13","ORDER_API","B","orders","P0",0,50),
            required("E14","ORDER_API","B","orders","P0",5,55),
            required("E15","CRM_SYNC","A","customers","P0",0,50),
            required("E16","CRM_SYNC","A","customers","P0",5,55)
        );
        List<Receipt> out = new ArrayList<>();
        Map<String,Evaluation> byId = new HashMap<>();
        for (Evaluation e : originals) {
            out.add(new Receipt("original-" + e.eventId(),e));
            byId.put(e.eventId(),e);
        }
        for (String id : List.of("E01","E08","E14")) {
            out.add(new Receipt("redelivery-"+id,byId.get(id)));
        }
        return List.copyOf(out);
    }

    public static void main(String[] args) {
        Report r = process(goldenReceipts());
        if (r.physicalReceipts()!=19
            || r.verifiedRedeliveryReceipts()!=3
            || r.distinctLogicalEvaluations()!=16
            || r.logicalBreaches()!=11
            || r.logicalHealthy()!=5
            || r.distinctIncidentFingerprints()!=5
            || r.openNotifications()!=5
            || r.resolvedNotifications()!=2
            || r.escalations()!=0
            || r.openIncidentsAtEnd()!=3
            || r.transitions().size()!=7) {
            throw new IllegalStateException(
                "GOLDEN_ALERT_CONTROL_TOTAL_MISMATCH");
        }
        for (Transition t : r.transitions()) {
            System.out.println(
                t.triggeringEventId() + " "
                + t.notificationKey().transitionKind()
                + " generation="
                + t.notificationKey().incidentGeneration()
                + " severity=" + t.severity());
        }
        System.out.println(
            "PASS: receipts19, logical16, redeliveries3,"
            + " groups5, OPEN5, RESOLVED2, finalOpen3");
    }
}
```

### 8.2. Kết quả dự kiến

Lưu file `QualityAlertDemo.java` rồi chạy với JDK 17:

```text
javac QualityAlertDemo.java
java QualityAlertDemo
```

Các transitions được sắp theo `windowStart,eventId`, vì vậy thứ tự dự kiến:

```text
E02 OPEN generation=1 severity=WARN
E08 OPEN generation=1 severity=WARN
E12 OPEN generation=1 severity=CRITICAL
E14 OPEN generation=1 severity=CRITICAL
E16 OPEN generation=1 severity=CRITICAL
E10 RESOLVED generation=1 severity=WARN
E05 RESOLVED generation=1 severity=WARN
PASS: receipts19, logical16, redeliveries3, groups5, OPEN5, RESOLVED2, finalOpen3
```

Đây là **kết quả dự kiến từ logic code** cho dữ liệu minh họa, không phải lời xác nhận chương trình đã được compile/chạy trong giai đoạn viết tài liệu. Việc thực thi/học thuật QA sẽ do bước kiểm thử chuyên biệt đảm nhận.

### 8.3. Tại sao code không dùng `event_id` làm incident fingerprint?

`event_id` định danh **một đánh giá trong một window**, còn incident cần gom qua nhiều windows. Nếu mỗi `E01,E02,E03` là một incident riêng, G1 phát pager liên tục; nếu cả E01 và E02 bị coi là delivery duplicate do cùng rule/partition, ta lại bỏ mất tín hiệu kéo dài. Java giữ:

- `Map<eventId,Evaluation>` cho chống physical redelivery trong fixture.
- `Map<Fingerprint,List<Evaluation>>` để gom incident scope.
- `IncidentState` để quản lý streak, generation và transition.
- `Set<NotificationKey>` để chống gửi cùng transition nhiều lần **trong một lần process**.

Production phải **persist** những trạng thái này qua restart; một `HashSet` trong RAM không thể bảo đảm external notification exactly-once.

### 8.4. Lý do UNKNOWN không được tính là HEALTHY

Hàm `status` trả UNKNOWN nếu thiếu population, denominator ≤0, `invalid_n>assessed_n` hoặc lag invalid. State machine reset streaks nhưng **giữ incident open**. Bằng chứng đóng incident phải xuất phát từ **hai cửa sổ HEALTHY hợp lệ** và manifest/coverage đủ, không phải từ mất nguồn hoặc rule tạm ngừng.

Nếu trong G1 thay E05 bằng một evaluation không hợp lệ `assessed_n=0`, code coi E05 UNKNOWN và **không resolve G1** tại 10:20. E06 HEALTHY mới là cửa sổ healthy đầu tiên sau UNKNOWN; cần một cửa sổ healthy tiếp theo mới đóng. Đồng thời operational monitor cần mở/ghi một signal `INVALID_METRIC_ENVELOPE` riêng.

### 8.5. Cấu hình mở sớm và escalation cho critical

Trong bài dùng hai windows để OPEN cho tất cả. Trong hệ thống thật, `critical_loss_of_expected_partition` có thể yêu cầu OPEN ngay tại window đầu, và mức độ nghiêm trọng tăng có thể gửi ESCALATE không đợi hết cooldown. Có thể mở rộng hàm policy:

```text
open_after(rule,severity) = 1 for high-impact critical
open_after(rule,severity) = 2 for ordinary ratios
resolve_after(rule)       = 2 healthy finalized windows
cooldown(rule,severity)   = versioned
escalation_bypass         = true for material worsening
```

Không áp chính sách mới vào lịch sử mà không version/re-evaluate; việc thay các ngưỡng có thể làm khác thời điểm OPEN/RESOLVED và số notifications.

### 8.6. Test flapping, reorder và identity conflict

| Thay đổi | Kết quả mong đợi |
|---|---|
| Nhân thêm receipt chính xác của E02. | Physical receipts tăng1, logical16 và transitions7 **không đổi**. |
| Sửa payload receipt redelivery E01 khác original nhưng giữ event ID/version. | **IDENTITY_PAYLOAD_CONFLICT**, không chọn đại diện tùy tiện. |
| Đảo thứ tự các receipts. | Cùng logical evaluations/transitions sau sort theo window. |
| Bỏ E02 nhưng vẫn giữ E01/E03. | Có **gap 10:05** ở G1; demo **chặn**, không giả hai cửa sổ liên tiếp. |
| Thay E05 `assessed_n=0`. | UNKNOWN, G1 **không đóng** ở E05. |
| Thêm hai BREACH ở10:30/10:35 sau G1 RESOLVED và không có gap từ E06 10:25. | G1 **OPEN generation=2** tại10:35. |
| Cho G1 chuỗi BREACH,BREACH,HEALTHY,BREACH,BREACH. | Chỉ một OPEN, không mở mới khi incident chưa RESOLVED. |
| Sau OPEN WARN, thêm một BREACH có severity CRITICAL. | Một ESCALATE, không thêm OPEN; notification key riêng. |
| Gộp tenant A và B thành một fingerprint. | Test phải FAIL vì G4 bị gộp sai owner/impact. |

**Lưu ý:** với việc bỏ E02, CTE `ordered_signals` trong mục 7 vẫn có row sequence liên tục nếu không thêm expected time grid; Java demo bảo vệ bằng kiểm khoảng cách chính xác 300 giây. Trong production, cần kết hợp **watermark + expected window grid/source manifest**, chứ không chỉ dựa vào hai rows quan sát được.

## 9. Bối cảnh production: late events, correction và nguồn không có tín hiệu

### 9.1. Đừng chốt HEALTHY trước khi có đủ coverage

Một cửa sổ được rule tính `invalid_n=0, assessed_n=50` có vẻ là HEALTHY. Nhưng manifest độc lập có thể ghi `expected_n=500`, tức pipeline mới chấm **10% population**. Khi ấy:

```text
expected_n=500
observed_n=50
evaluated_n=50
invalid_n=0
source_presence=50/500=10%
evaluation_coverage=50/500=10%
rule_ratio=0/50=0%
signal=UNKNOWN_OR_COVERAGE_BREACH
```

**Không dùng 0/50=0% để RESOLVE** nếu điều kiện của rule yêu cầu đủ 500 records. Cửa sổ “đã đến event-time watermark” không tự chứng minh producer đã gửi mọi expected ID; source manifest và watermark phục vụ **hai mục tiêu khác nhau**.

Nếu expected population hợp lệ bằng 0, phải có **expected-empty marker/cutoff** và policy riêng. Không tự `COALESCE(0/0,0)` rồi báo HEALTHY; một cửa sổ rỗng chưa được xác nhận có thể là nguồn bị ngắt.

### 9.2. Đếm đúng khi một cửa sổ được đánh giá lại

Giả sử G1 tại 10:05 đã ghi `E02 v1 invalid45/100`, rồi source gửi correction có phép `E02 v2 invalid10/100` với provenance đầy đủ. V2 là **evaluation revision mới**, không phải transport duplicate của v1.

Quy trình đúng:

1. Giữ history v1 và v2, source/input snapshot refs và reason.
2. Xác nhận v2 là revision được phép, cùng rule semantics hay rule version mới đã duyệt.
3. Chọn **latest committed revision** làm current evaluation cho (scope,rule,window) theo contract.
4. Recompute incident state theo event-time từ cửa sổ bị ảnh hưởng, bao gồm quyết định OPEN/RESOLVED.
5. Nếu notification OPEN v1 đã gửi nhưng v2 làm điều kiện OPEN không còn đúng, tạo **revisioned correction/retraction** và giải thích cho người nhận, không xóa lịch sử bằng chứng cũ.
6. Không gửi lại nguyên mọi pages khi chạy historical replay; apply incident transition diff qua idempotent notification outbox.

Ví dụ nếu E01 BREACH, E02 v2 HEALTHY, E03 BREACH: chuỗi `BREACH,HEALTHY,BREACH` **chưa có hai BREACH liên tiếp** để OPEN G1. Nhưng trước khi correction, hệ thống có thể đã thông báo OPEN tại E02. Đó là **một quyết định từng đúng theo snapshot v1**, nay cần điều chỉnh bằng audit/correction, không nói “không có sự cố nào từng được báo”.

### 9.3. Out-of-order results và materialization

Event-time window 10:00 có thể được tính sau 10:05 do một partition chậm. Nếu state machine xử lý theo **arrival time**, nó có thể đếm sai consecutive streak hoặc gửi OPEN/RESOLVED sai thứ tự. Cần:

- Per-fingerprint logical window state với `window_start,window_end,source_snapshot_revision,committed_at`.
- Source watermark/manifest cutoff xác định window có đủ điều kiện đánh giá.
- Buffer/ordered materialization hoặc versioned state recomputation khi có late corrections.
- Không tự chấp nhận một trạng thái chỉ vì `ingested_at` lớn nhất; xem event time và source revision contract.
- Truy xuất audit về input windows làm cơ sở chuyển trạng thái.

Nếu window bị thiếu giữa hai observed windows, tạo **UNKNOWN slot** hoặc chặn consecutive counter cho đến khi có evidence rõ. Không suy hai mốc 10:00 và10:10 là “hai windows liên tiếp” khi spec là 5 phút.

### 9.4. Coverage và reference dependency riêng với rule validity

Ví dụ khi bảng customer reference chưa tải xong:

```text
customer_id_format: VALID
customer_exists_in_reference: NOT_EVALUATED
reason: REFERENCE_SNAPSHOT_UNAVAILABLE
```

Hệ thống có thể **nhóm** nhiều `REFERENCE_SNAPSHOT_UNAVAILABLE` dưới một parent incident reference outage, nhưng không được biến các kiểm tra chưa chạy thành FAIL `CUSTOMER_UNKNOWN` cho mọi record. Khi reference phục hồi, replay/backfill các rule còn NOT_EVALUATED và tính lại coverage/cutoff.

Tương tự, một data source bị down có thể gây **không có row nào để chạy completeness/validity rules**, vì vậy phải có source-liveness/manifest controls ngoài chính bảng kết quả rule.

### 9.5. Flapping: tại sao cooldown một mình chưa đủ?

Xem chuỗi `BREACH,HEALTHY,BREACH,HEALTHY,BREACH,HEALTHY`; nếu policy mở/đóng chỉ cần một window, incident sẽ chuyển trạng thái sáu lần và có nhiều notifications. Cooldown chỉ làm một số notifications không được gửi, **vẫn để incident state nhảy loạn**.

Hysteresis (2 BREACH để OPEN, 2 HEALTHY để RESOLVE) tránh churn. Tuy nhiên nếu nguồn rất nhỏ hoặc windows rất thưa, đòi hai cửa sổ có thể **quá chậm** cho critical failures. Đặt policy theo:

```text
consumer risk / business criticality
window size and population n
seasonality, expected volume
source delivery SLA / late-event policy
historical false alarm statistics
on-call load and incident response budget
```

Một số rule cần **hysteresis theo tỷ lệ**, ví dụ trigger ≥20% nhưng recovery <10% liên tiếp; các trường hợp nằm giữa là NEUTRAL/HOLD. Không biến 19% thành “đã hồi phục hoàn toàn” nếu nguồn vẫn có một lượng lớn errors và consumer yêu cầu chuẩn cao hơn.

### 9.6. Source partition rebalance, checkpoint và restart

Khi consumer failover:

1. Nạp checkpoint đã commit cho source cursor, evaluation idempotency state và incident state.
2. Replay từ committed source positions; **same evaluation ID/version/payload** phải trở lại cùng canonical event.
3. Dedupe outbox notifications theo operation ID, không tạo lại OPEN cho incident còn mở.
4. Sử dụng writer epoch/lease/fencing để ngăn task cũ và mới cùng ghi incident state.
5. Không coi lag tạm sau restart là một *rule failure về dữ liệu* nếu chính metric pipeline chưa tin cậy; có thể mở riêng operational incident.
6. Sau catch-up, đối soát expected windows/partitions và final incidents.

Nếu state khôi phục chỉ chứa incidents nhưng mất source cursors hoặc dedupe ledger, replay có thể nhân một loạt OPEN. Nếu khôi phục cursors mà bỏ incident states, hệ thống có thể bỏ lỡ một incident tồn tại từ trước. Cần **giao thức nhất quán**, không chỉ một bộ cache chống lặp trong RAM.

### 9.7. “Một root cause” và những trường hợp không nên tự gộp

| Tình huống | Nên làm |
|---|---|
| Cùng upstream outage làm lag và completeness breach ở một tenant/source. | Tạo parent incident có bằng chứng quan hệ; child signals vẫn giữ, owner rõ. |
| Tenant A và tenant B cùng null rate tăng sau chung deploy. | Có thể có parent deployment incident, nhưng **không xóa hai tenant-scoped incidents**. |
| Một field required null và accuracy mismatch xuất hiện đồng thời. | Hai rule outcomes khác nhau; correlation chỉ khi có causal evidence. |
| Critical payment mismatch và vài WARN schema format cùng dataset. | Critical được page riêng theo policy; không ẩn dưới một summary WARN. |
| Monitoring mất hoàn toàn tất cả results khi source outage. | SOURCE_COVERAGE/NO_DATA alert riêng; không lấy `0 FAIL` thành HEALTHY. |
| Cùng record ID ở hai tenants. | Không dedupe/gộp qua tenant nếu không có authorized global contract. |

Nếu hệ thống machine-learning/root-cause correlation tự suy nhóm, ghi **confidence, evidence, version và fallback**; không tự “resolve child” vì model gợi ý cùng nguyên nhân. Chính sách phối hợp cần kiểm toán và review.

## 10. Thiết kế bảng incident và notification idempotency

### 10.1. Bốn ledger độc lập

Một kiến trúc thực tế có thể giữ:

| Ledger | Grain | Dùng để |
|---|---|---|
| **Evaluation ledger** | Một source/rule/window/revision. | Reconcile coverage, kết quả và duplicate source events. |
| **Signal history** | Một normalized status trên mỗi final evaluation. | Theo dõi breach/healthy/unknown, alert evidence. |
| **Incident occurrences** | Một fingerprint + open generation. | Vòng đời, owner, severity, ACK, correction. |
| **Notification outbox/inbox** | Một transition operation ID. | Gửi retry an toàn, audit delivery và rate limiting. |

Không lấy một bảng `alerts` chứa đồng thời mọi receipt và incident rồi `COUNT(*)` làm số sự cố; grain khác nhau gây đếm trùng.

### 10.2. PostgreSQL DDL minh họa

Các bảng dưới đây là **đề xuất thiết kế**, không được tạo trong quá trình viết bài; mục 7 không phụ thuộc chúng:

```sql
CREATE TABLE dq_incident_occurrences (
    environment         text NOT NULL,
    source_system       text NOT NULL,
    tenant_id           text NOT NULL,
    dataset_id          text NOT NULL,
    rule_id             text NOT NULL,
    rule_version        text NOT NULL,
    source_partition    text NOT NULL,
    incident_generation bigint NOT NULL,
    lifecycle           text NOT NULL,
    current_severity    text NOT NULL,
    first_breach_window timestamptz NOT NULL,
    opened_at           timestamptz NOT NULL,
    last_observed_at    timestamptz NOT NULL,
    resolved_at         timestamptz,
    acknowledged_by     text,
    owner_team          text,
    evidence_ref        text,
    state_revision      bigint NOT NULL,
    PRIMARY KEY (
        environment,source_system,tenant_id,dataset_id,
        rule_id,rule_version,source_partition,incident_generation
    )
);

CREATE TABLE dq_notification_outbox (
    operation_id         text PRIMARY KEY,
    incident_key_digest  text NOT NULL,
    incident_generation  bigint NOT NULL,
    transition_type      text NOT NULL,
    transition_revision  bigint NOT NULL,
    channel              text NOT NULL,
    payload_digest       text NOT NULL,
    delivery_status      text NOT NULL,
    next_retry_at        timestamptz,
    attempt_count        bigint NOT NULL DEFAULT 0,
    created_at           timestamptz NOT NULL,
    confirmed_at         timestamptz,
    UNIQUE (
        incident_key_digest,incident_generation,
        transition_type,transition_revision,channel
    )
);
```

Trong production, **fingerprint gốc phải được canonical serialize** cùng schema/version và uniqueness scope, digest không được thay bằng một hash quá ngắn có collision không kiểm soát. Bảng outbox có `payload_digest` để phát hiện **same operation ID nhưng khác nội dung**; không `ON CONFLICT DO NOTHING` mù che bất nhất.

### 10.3. Giao dịch chuyển trạng thái và tạo outbox

Logic giao dịch tham khảo:

```text
BEGIN TRANSACTION
  acquire owner/fencing or lock incident fingerprint state
  verify current source/window revision and idempotency
  update incident occurrence state + state_revision
  if material transition and not silenced by authorized policy:
      insert stable notification operation into outbox
  persist evidence and suppression decision reason
COMMIT

outbox publisher:
  deliver at least once with stable operation_id
  receiver/adapter idempotency checks operation_id + digest
  update delivery acknowledgment with status/attempt info
```

Khi suppression/silence được áp, **không xóa incident state**, chỉ quyết định có notification delivery hay không; vẫn cần record `SUPPRESSED_BY_MAINTENANCE`, policy ID, owner, expiration và level. Nếu critical override, ghi vì sao chính sách không chặn gửi.

**Chú ý cross-system transaction:** cập nhật DB outbox và ACK source broker thường nằm ở **hai hệ thống**; transaction DB đơn lẻ không tự bảo đảm exactly-once end-to-end. Cần checkpoint-aware transaction, durable inbox, idempotent effects hoặc reconciliation được thiết kế rõ.

### 10.4. Fingerprint/source version và tenant isolation

Khi đổi từ rule v1 sang v2:

```text
old fingerprint: tenantA/orders/REQUIRED_CUSTOMER_ID/v1/P0
new fingerprint: tenantA/orders/REQUIRED_CUSTOMER_ID/v2/P0
```

Đừng tự xoá incident v1 và gộp v2 vào đó. Có thể đóng v1 bằng `SUPERSEDED_BY_RULE_VERSION` khi thay đổi policy, mở v2 hoặc chuyển trạng thái có audit theo nghiệp vụ. Severity, sampling method, denominator và effective time phải được version hóa.

Khi một operator có quyền xem nhiều tenants, UI có thể hiển thị **roll-up số lượng incidents** nhưng không để thông điệp chứa raw evidence/PII của tenant A xuất sang team B. Routing, access control và correlation phải giữ ranh giới tenant.

### 10.5. Suppression audit trail tối thiểu

```json
{
  "incidentRef": "restricted://incident/G3/gen1",
  "decision": "SILENCE_NOTIFICATION_ONLY",
  "policyId": "MAINTENANCE-2026-12-09-01",
  "scope": {
    "tenant": "A",
    "source": "ORDER_API",
    "dataset": "orders",
    "partition": "P1"
  },
  "requestedBy": "maintenance-operator",
  "approvedBy": "oncall-owner",
  "startsAt": "2026-12-09T10:30:00Z",
  "expiresAt": "2026-12-09T11:00:00Z",
  "ruleOutcomeUnchanged": "BREACH",
  "incidentStateUnchanged": "OPEN",
  "dataReleaseGateUnchanged": "HOLD"
}
```

Đây là **JSON minh họa**, không phản ánh một silence có thật. Không sử dụng cùng `policyId` cho nhiều phạm vi khác nhau nếu nó làm mờ audit. Thời gian hiệu lực cần timezone rõ, tối đa duration được phê duyệt, escalation cho critical và khả năng thu hồi khẩn cấp.

## 11. Chỉ số đánh giá alert quality và SLO

### 11.1. Tách các mẫu số và đối tượng đo

| Metric | Công thức / đơn vị | Diễn giải |
|---|---|---|
| `physical_receipt_count` | Số deliveries vào monitor. | Chứa broker retries. |
| `logical_evaluation_count` | Số event/version canonical sau identity validation. | Không bằng số incident. |
| `verified_redelivery_surplus` | Tổng receipts dư có cùng event/version/payload. | Không gồm conflict hay correction. |
| `event_identity_conflicts` | Số logical identities có payload variants mâu thuẫn. | Cần quarantine, không áp dedup mù. |
| `logical_breach_evaluations` | Số final evaluations có BREACH. | Cùng incident có thể trải nhiều windows. |
| `unknown_evaluations` | Số outcomes thiếu dữ liệu/cutoff/type; phụ thuộc contract. | Không gộp vào HEALTHY. |
| `distinct_incident_fingerprints` | Số unique fingerprint trong population quan sát. | Không luôn bằng số **incident occurrences** nếu reopen. |
| `incident_open_occurrences` | Số generation chuyển INACTIVE/RESOLVED→OPEN. | Đếm transition, không đếm receipt. |
| `currently_open_incidents` | Số incident occurrences current state OPEN. | Khác tổng lịch sử đã mở. |
| `notification_delivery_attempts` | Physical requests tới pager. | Có thể > logical notifications do timeout/retry. |
| `unique_notification_operations` | Số distinct stable operation IDs. | Không phải số on-call đọc được. |
| `acknowledged_notifications` | Số operation IDs được destination ACK. | Không chứng minh incident resolved. |
| `suppressed_notification_decisions` | Số transitions/update theo policy không page. | Phải có reason, scope và expiry. |
| `open_incident_age` | Current time − first eligible OPEN time. | Theo occurrence/owner; cần kiểm timezone. |
| `MTTA` | Trung bình thời gian từ thông báo đủ điều kiện đến ACK/ownership. | Cần actual ACK time; không suy từ source window. |
| `MTTR` | Trung bình thời gian từ OPEN đến RESOLVED đối với population đã giải quyết. | Phải báo censored/unresolved incidents và definition. |

**Không dùng `COUNT(*)` trên một bảng JOIN raw signals × notification attempts** để lấy số incidents: một incident có nhiều signals và một notification nhiều attempts sẽ nhân nhau.

### 11.2. Các con số minh họa tính được

Trong golden dataset:

\[
\mathrm{VerifiedRedeliveryFraction}=\frac{3}{19}
\approx15{,}79\%.
\]

\[
\mathrm{LogicalBreachFraction}=\frac{11}{16}
=68{,}75\%.
\]

\[
\mathrm{OpenPageReductionVsNaiveRawBreaches}
=\frac{14-5}{14}
\approx64{,}29\%.
\]

**Đừng diễn giải 68,75% là “tỷ lệ dữ liệu không hợp lệ”**: 11/16 ở đây là **breach windows của monitor**, được dựng cố ý để test quy tắc alert; các window còn chứa lượng population khác nhau, và rule `SOURCE_LAG` không phải một bản ghi sai định dạng.

Hai resolved incidents trong dữ liệu mẫu có thời gian giữa **nhãn cửa sổ OPEN và RESOLVED**:

- G1: 10:05→10:20 = **15 phút**.
- G2: 10:05→10:15 = **10 phút**.

Trung bình của **hai resolved occurrences** = **12,5 phút**. Đây chỉ là **window-label elapsed time**; không phải operational MTTR đã được kiểm chứng vì thiếu thời điểm notification delivered/ACK, finality, recovery validation và chính sách incident closure. **Ba incidents còn OPEN là dữ liệu censored**, không được bỏ qua khi mô tả sức khỏe hệ thống.

### 11.3. Measuring usefulness phải có nhãn review/impact

Các thước đo “cảnh báo hữu ích” cần đánh giá độc lập, ví dụ:

```text
actionable_incidents / reviewed_incidents
false_or_no_action_alerts / reviewed_alerts
duplicate_pages / delivered_notification_operations
unacknowledged_critical_incidents_over_SLA
suppressed_critical_incidents_without_approved_reason
repeat_outages / incidents by root cause
time_to_owner, time_to_diagnosis, time_to_recovery
```

Không thể biết **precision/false alert rate thực** chỉ từ 19 receipts và 16 evaluations. Cần reviewer labels/incident outcomes, sampling plan và tiêu chí “actionable” tường minh. Một alert bị ACK chậm hoặc không có comment **không tự là false positive**; một incident được resolved nhanh **không tự là nhiễu**.

### 11.4. Alert budgets và ưu tiên

Một nhóm có thể đặt budget minh họa: WARN lặp chỉ digest một lần mỗi giờ, CRITICAL yêu cầu notification ngay và escalation nếu quá SLA. Khi số incidents vượt quota:

1. Ưu tiên **CRITICAL có business impact**, source/tenant critical, incident chưa ACK.
2. Nhóm bằng root-cause evidence, không gộp bừa qua tenant.
3. Trì hoãn WARN repeats với audit và digest, nhưng không bỏ transition quan trọng.
4. Ghi `rate_limited,queued,expired,escalated`, không drop im lặng.
5. Giám sát budget/suppression effectiveness để phát hiện chính hệ thống alert không hoạt động.

**Một hệ thống “rất yên tĩnh” có thể là hệ thống bị mute.** Cần watchdog kiểm monitor heartbeat, expected evaluation windows, source completeness, sink delivery health và owner assignment.

### 11.5. Synthetic dashboard cho bộ dữ liệu mẫu

| Thuộc tính | Kỳ vọng | Ý nghĩa |
|---|---:|---|
| Physical receipts | 19 | Có ba deliveries lặp. |
| Canonical evaluations | 16 | Không mất các window có ID khác. |
| Identity conflicts | 0 | Các receipts lặp có cùng payload. |
| Fingerprints | 5 | Phân biệt tenant/source/dataset/rule/partition. |
| OPEN transitions | 5 | Chỉ khi đạt streak2. |
| RESOLVED transitions | 2 | Chỉ khi đạt healthy streak2. |
| OPEN current | 3 | G3, G4 và G5 chưa đủ HEALTHY. |
| CRITICAL OPEN transitions | 3 | G3/G4/G5. |
| WARN OPEN transitions | 2 | G1/G2. |
| Missing windows / source gaps | 0 *(giả định đã kiểm)* | Không suy từ việc query trả đủ dữ liệu. |

**Những giá trị này là golden expectations**, không chứng nhận một streaming cluster thật đã xử lý thành công. Production dashboard phải lấy metrics từ source/incident/notification ledgers đã được audit, không hardcode số theo ví dụ.

## 12. Runbook giảm nhiễu mà không bỏ sót sự cố

### 12.1. Khi pager đang phát quá nhiều thông báo

1. Xác định số **physical deliveries**, distinct logical evaluations, incident occurrences và unique notifications theo từng lớp.
2. Kiểm source retries/consumer rebalances và xem same-ID payload có trùng hoàn toàn hay conflict.
3. Kiểm fingerprint: có chứa `window_start` hoặc `receipt_id` khiến mỗi window thành incident mới không?
4. Kiểm các chiều bị bỏ: tenant, source, dataset, rule_version, partition; không giảm noise bằng cách gộp các owners không liên quan.
5. Kiểm window finality và event-time order; một late correction có đang phát lại OPEN cũ không?
6. Kiểm state persist/restart: monitor có reset `open=false` sau mỗi deploy không?
7. Kiểm notification outbox idempotency: same operation ID retry có bị gửi thành nhiều pages không?
8. Áp hysteresis/cooldown/silence **có owner/expiry** và không che critical/coverage issues.
9. So incident history trước/sau với expected/source manifests, không chỉ đếm notifications.
10. Lưu thay đổi policy version và kết quả regression bằng golden dataset.

### 12.2. Khi nguồn không gửi gì nhưng alert dashboard xanh

Ví dụ:

```text
expected logical evaluations for window = 5
observed final evaluations            = 0
FAIL_count                             = 0
health_widget                          = GREEN
```

Đây là dấu hiệu **monitoring blind spot**. Hành động:

- Kiểm manifest expected source partitions/windows, source heartbeat và event ingestion lag.
- Kiểm evaluator job còn chạy, output commit và reference snapshot.
- Xác nhận time cutoff, watermark và age của last successful evaluation.
- Chuyển source presence/evaluation coverage thành `UNKNOWN` hoặc `BREACH` đúng policy.
- Không “resolve mọi incidents vì không thấy lỗi” khi missing population chưa xử lý.
- Kiểm watchdog cho monitor pipeline, tránh phụ thuộc một thành phần đang hỏng để báo chính việc nó hỏng.

### 12.3. Khi một tenant bị gộp vào tenant khác

Một incident được định danh chỉ bằng `rule_id='REQUIRED_CUSTOMER_ID'`, bỏ tenant/dataset. Kết quả có thể:

- Tenant B không nhận được alert riêng.
- Một owner xem dữ liệu/evidence trái phạm vi quyền.
- G3 partition P1 bị che bởi P0 có số lượng lớn hơn.
- Dữ liệu nhóm bị tính sai denominator, severity và SLA.

**Khắc phục:** ngừng routing sai, bảo vệ evidence, bổ sung composite scope và canonical fingerprint version, rebuild incidents theo source history, lưu mapping old→new keys có audit, xác minh quyền và thông báo impacted owners. Không sửa raw source outcomes để “gắn” chúng vào fingerprint mới mà mất lịch sử.

### 12.4. Khi một incident không thể đóng dù metric nhìn ổn

Kiểm:

1. Đã có **hai HEALTHY finalized windows** liên tiếp chưa, hay mới một?
2. Có UNKNOWN/missing window chen giữa làm reset healthy streak không?
3. Window bị lag/late correction làm kết quả hiện tại khác snapshot cũ không?
4. Rule version/threshold có đổi trong lúc incident mở không?
5. Source manifest/reference/evaluation coverage có đủ để nói HEALTHY không?
6. State revision và checkpoint có được commit, owner epoch có phù hợp không?

Nếu thiếu dữ liệu mà alert vẫn OPEN, **đừng sửa bằng cách cưỡng ép RESOLVED**. Có thể tách một operational incident cho monitor/reference problem, giữ data-quality impact cho đến khi có bằng chứng.

### 12.5. Khi incident đã RESOLVED nhưng lại mở ngay

Chuỗi `BREACH,BREACH,HEALTHY,HEALTHY,BREACH,BREACH` sẽ **đúng policy** mở occurrence generation2 vì đã có hai cửa sổ hồi phục. Nhưng nếu bộ dữ liệu đến out of order, nguồn v1/v2 chồng lấn hoặc rule đang flapping quanh ngưỡng:

- So event-time/revision history và xem correction nào là authoritative.
- Kiểm streak tính từ **finalized windows** chứ không từ every receipt.
- Kiểm window gap/UNKNOWN và hysteresis settings.
- Review hiện tượng thật: lỗi tái phát hay chỉ báo động do sample ít/seasonality.
- Nếu cần đổi hysteresis, version policy, thử regression và đánh giá latency tradeoff.

Không tự tạo một suppression vô thời hạn cho G1 vì “nó thường tự khỏi”. Incident tái phát có thể biểu thị producer bug nghiêm trọng.

### 12.6. Khi silence kéo dài quá hạn hoặc mức độ tăng

Silence không có `expires_at` hoặc owner sẽ trở thành “tắt chuông vĩnh viễn”. Cần:

```text
silence_id,approved_by,reason,scope,start,end
affected incident occurrences
critical override / escalation rule
silence_expiry_watchdog
audit when silence changed, canceled or extended
```

Nếu trong khoảng silence severity tăng lên CRITICAL hoặc nguồn mất dữ liệu hoàn toàn, policy có thể **bypass silence** hoặc gửi riêng cho incident commander. Không dùng một cooldown WARN chung để triệt một alert CRITICAL mới.

### 12.7. Khi monitor restart và gửi lại tất cả alerts

Kiểm checkpoint của evaluation/incident state, source positions và notification outbox. Nếu một process chỉ giữ `Set<NotificationKey>` trong RAM, restart làm mất chống lặp; cùng notification có thể được gửi lần nữa. Production cần:

- Durable ledger keys và unique constraints ở sink.
- Stable incident generation, transition revision và payload digest.
- Fencing ownership khi hai workers chạy song song.
- Atomic/compensating strategy cho incident state và outbox.
- Reconciliation giữa intended notifications và delivered operations.
- Replay tests có crash injection và expected controls.

**Không giải quyết bằng cách tắt replay**: bỏ replay có thể làm mất kết quả DQ. Phải làm replay an toàn, không nhân business effect.

### 12.8. Incident evidence và bảo mật

Một thông báo nên ưu tiên:

```text
incident_id + severity + source/dataset/rule
tenant scope theo quyền
first/last affected window UTC
invalid_n,assessed_n hoặc lag với denominator
source/evaluation coverage
owner,runbook,masked evidence link
current lifecycle + ACK/silence state
```

Không nhét email, customer IDs, raw invalid payload hoặc dynamic map keys nhạy cảm vào pager và fingerprint công cộng. Tên dataset/tenant cũng có thể là metadata nhạy cảm; áp access control theo người nhận. Nếu cần điều tra record-level, mở evidence store có audit thay vì nhắn raw dữ liệu cho toàn nhóm.

### 12.9. Điều kiện đóng một sự cố alert-noise

Một incident về “pager quá ồn” chỉ nên đóng khi:

1. Dedupe receipts và event identity conflicts được giải thích.
2. Composite fingerprints đúng scope, không che tenant/source/partition.
3. Incident lifecycle (OPEN/UPDATE/RESOLVE/REOPEN) nhất quán với finalized windows và policies.
4. Notification delivery duplicate/retry đã được chặn hoặc có kế hoạch reconciliation rõ.
5. Critical events vẫn được page/escalate, suppression có audit và expiry.
6. Source coverage/evaluation coverage không suy giảm hoặc bị giấu.
7. Test fixture golden và các regression cases (gap, UNKNOWN, flap, retry, correction) vẫn khớp.
8. Có owner, runbook version, evidence, follow-up và monitoring SLO.

Nếu số pager giảm nhưng source completeness hoặc critical detection giảm, đó **không** là cải thiện thành công.

## 13. Bài thực hành

Các bài dùng golden dataset `E01..E16`, cùng ba redeliveries `E01/E08/E14` và policy hai cửa sổ ở mục 5. **Mỗi biến thể là một kịch bản độc lập** (không tích lũy mutations từ bài khác). Nêu rõ grain, scope, event-time order, source coverage và expected transitions.

### Bài 1 — Phân loại các tầng cảnh báo

1. Phân biệt raw delivery receipt, logical rule evaluation, normalized signal, incident occurrence và notification.
2. Vì sao `E01` và receipt redelivery của E01 là cùng một logical evaluation?
3. Vì sao `E01` và `E02` không là duplicate dù cùng tenant, dataset, rule và partition?
4. Vì sao `E11` và `E01` không nên chung incident fingerprint?
5. Vì sao `E13` và `E01` không được gộp, mặc dù cùng rule và partition?
6. Vì sao `E15` và `E01` là hai sự cố khác nhau?
7. Khi nào hai signals của hai rule khác nhau có thể liên kết parent root-cause incident?
8. Khi nào một rule critical cần mở incident ngay thay vì chờ hai windows?

### Bài 2 — Đếm golden dataset và mẫu số

1. Tính raw physical receipts, verified redeliveries và distinct logical evaluations.
2. Tính logical BREACH và HEALTHY evaluation counts.
3. Tính raw BREACH receipts nếu cả ba retries đều là BREACH.
4. Tính số fingerprint groups và liệt kê phạm vi chúng phân biệt.
5. Tính số OPEN transitions, RESOLVED transitions và currently OPEN incidents.
6. Tính OPEN-page reduction so với gửi page cho từng raw BREACH receipt.
7. Có thể lấy `open+resolved=7` rồi nói “giảm từ 14 xuống7 breach pages” không?
8. Tính verified-redelivery fraction và logical-breach fraction, giải thích mỗi mẫu số.

### Bài 3 — Tính state machine theo cửa sổ

1. G1 tại E01, E02, E03 ở trạng thái gì?
2. E04 HEALTHY có đóng G1 không? Vì sao?
3. E05 và E06 gây transitions gì?
4. G2 ở E07–E10 chuyển trạng thái thế nào?
5. G3/G4/G5 sau hai BREACH có trạng thái gì? Có tự resolve khi hết rows không?
6. Nếu G1 sau E06 có thêm 10:30 BREACH và10:35 BREACH, incident occurrence generation là bao nhiêu?
7. Nếu G1 có chuỗi BREACH,BREACH,HEALTHY,BREACH,BREACH, cần gửi mấy OPEN?
8. Với policy chỉ một healthy để resolve, số thông báo có thể thay đổi như thế nào và rủi ro gì?

### Bài 4 — Dedupe và identity conflict

1. Thêm một receipt thứ hai cho E02 với payload/version giống hệt. Metrics nào thay đổi?
2. Một receipt E08 có same event/version nhưng `lag_minutes=99` thay vì32. Có được chọn newest receipt không?
3. Nếu nguồn gửi `E02 revision v2` với null rate10% có approval, nó có phải verified redelivery của E02 v1 không?
4. Nếu uniqueness key chỉ gồm `rule_id`, 16 logical events sẽ bị đếm sai thế nào?
5. Nếu fingerprint có cả `window_start`, sẽ xảy ra điều gì?
6. Nếu fingerprint bỏ `tenant_id`, sai phạm vi nào xuất hiện?
7. Nếu một source ID lặp lại giữa tenant A/B nhưng dedup chỉ theo ID, hậu quả?
8. Đề xuất một logical evaluation key, một fingerprint và một notification key riêng.

### Bài 5 — Missing window, UNKNOWN và coverage

1. Bỏ E02 nhưng vẫn giữ E01 và E03; có được xem E01/E03 là hai BREACH liên tiếp của các cửa sổ 5 phút không?
2. Thay E05 bằng `assessed_n=0` và `invalid_n=0`. G1 có RESOLVE ở10:20 không?
3. Nếu sau E05 UNKNOWN lại có E06 HEALTHY, cần thêm gì để resolve G1?
4. Một window có `expected_n=500,observed_n=50,evaluated_n=50,invalid_n=0`. Có thể tuyên bố tỷ lệ lỗi0% đủ để CLOSE không?
5. Nếu một source hoàn toàn mất từ10:00 nhưng dashboard `COUNT(FAIL)=0`, nên tạo loại signal gì?
6. Chỉ có `event_time watermark` đã tiến đủ, có chứng minh source đã cung cấp hết expected IDs không?
7. Reference snapshot chưa sẵn sàng để chấm customer FK. Có nên coi mọi customer ID là UNKNOWN_CUSTOMER_ID không?
8. Định nghĩa coverage/finality gate trước khi coi một cửa sổ HEALTHY.

### Bài 6 — PostgreSQL CTE

1. Chạy query `WITH RECURSIVE base(...)` và đối chiếu 16 rows.
2. Vì sao có 19 raw receipts nhưng `canonical_evaluations` chỉ 16?
3. Vì sao `identity_profile` kiểm `payload_variants` trước khi lấy `receipt_rank=1`?
4. Vì sao `jsonb_build_array(...)` dùng cho fingerprint mà không dùng `rule_id||'|'||tenant` trần?
5. CTE `incident_walk` xử lý `BREACH,BREACH,HEALTHY,BREACH,BREACH` tốt hơn phương án streak-only ở điểm nào?
6. Nếu `assessed_n=0`, vì sao cần `NULLIF(assessed_n,0)` hoặc equivalent guard?
7. Khi bỏ E02, query mẫu có tự nhận ra missing window không? Cần thêm gì?
8. Nếu thêm revision v2 của E02, query cần bước nào trước recursive state evaluation?
9. Có được SUM các cột `stats` lặp trên 16 dòng để báo physical_receipts không?

### Bài 7 — Java 17

1. Chạy `QualityAlertDemo` và kiểm `PASS: receipts19,logical16,...`.
2. Đảo thứ tự raw receipts có đổi kết quả không?
3. Vì sao Java dùng `record Fingerprint` thay vì nối delimiter tùy tiện?
4. Khi bỏ E02, Java phản hồi gì?
5. Khi thay E05 thành UNKNOWN, final OPEN incidents tăng bao nhiêu so với bộ chuẩn?
6. Chạy thêm hai BREACH liên tiếp sau G1 đã RESOLVED, generation mới là gì?
7. Vì sao `HashSet<NotificationKey>` trong RAM chưa đủ chống external retries sau restart?
8. Java code có trực tiếp gọi pager hoặc tạo bảng incident production không?
9. Một rule mới không có trong `status` nên được coi HEALTHY hay UNKNOWN?

### Bài 8 — Hysteresis, suppression và escalation

1. Phân biệt hysteresis với cooldown.
2. ACK một cảnh báo có làm rule outcome chuyển PASS không?
3. Silence có cần `expires_at` và approver không? Vì sao?
4. Nếu WARN incident đang OPEN và severity lên CRITICAL, cần notification gì?
5. Một team dùng rate limit và bỏ thẳng mọi notification vượt quota. Rủi ro là gì?
6. Nếu service trải sáu windows luân phiên BREACH/HEALTHY, policy mở/đóng mỗi window gây gì?
7. Có nên áp `open_after=2` cho một sai lệch thanh toán critical cần xử lý ngay không?
8. Tại sao không lấy pager giảm làm bằng chứng data quality tăng?

### Bài 9 — SQL/operational metrics và runbook

1. Phân biệt incident fingerprints, incident occurrences và open incident count.
2. Tính window-label elapsed time cho G1/G2, trung bình hai resolved occurrences.
3. Vì sao giá trị đó không đủ là MTTR operation đã được chứng minh?
4. Có thể tính tỷ lệ false alert/precision từ golden dataset nếu không có reviewer labels không?
5. Nếu một notification cùng operation ID bị gửi lại do timeout, cần gì để idempotent?
6. Nếu evaluator không gửi results trong một giờ, nên theo dõi chỉ số watchdog nào?
7. Khi số pages tăng đột biến, hãy nêu ít nhất tám bước triage.
8. Nếu một tenant bị lộ trong nhóm alert của tenant khác, cần xử lý audit/privacy ra sao?

### Bài 10 — Thiết kế production mở rộng

Giả sử `ORDER_API` có ba partitions, hai tenants, một rule amount critical và một rule null-rate WARN. Một input partition bị ngắt, còn một rule bị đổi version v1→v2 đúng lúc deploy.

1. Định nghĩa evaluation identity đủ để chống redelivery mà không mất cửa sổ hợp lệ.
2. Định nghĩa fingerprint với scope và version phù hợp.
3. Cần nguồn expected coverage nào để thấy partition bị ngắt dù count FAIL=0?
4. Làm sao gộp các symptoms cùng upstream outage mà không che những critical independent failures?
5. Thiết kế incident generation và policy khi rule version thay đổi.
6. Khi input correction đến muộn làm một OPEN cũ không còn hợp lệ, phải xử lý historical notification thế nào?
7. Đề xuất state/notification outbox transaction đủ để tránh duplicate pages khi worker restart.
8. Liệt kê ít nhất 15 trường metadata của incident/notification evidence có thể kiểm toán.

## 14. Đáp án và hướng dẫn giải

### 14.1. Bài 1 — Các tầng cảnh báo

**Receipt** là một lần nhận message vật lý; **logical evaluation** là kết luận rule với source/window/revision; **signal** là BREACH/HEALTHY/UNKNOWN của evaluation; **incident occurrence** là vòng đời của một vấn đề có fingerprint/generation; **notification** là lệnh gửi thông điệp về một transition.

- E01 gốc và receipt giao lại E01 có cùng event identity/version/payload, nên chỉ **một logical evaluation**.
- E01 và E02 có **window_start khác nhau**; đây là hai evaluations liên tiếp xác định tình trạng kéo dài, **không phải retry**.
- E11 thuộc partition P1, E01 thuộc P0; có thể cùng source outage gốc nhưng vẫn phải giữ partition-scoped signal.
- E13 tenant B, E01 tenant A; không được gộp mất tenant và quyền truy cập.
- E15 thuộc dataset customers/source CRM_SYNC, khác E01 orders/ORDER_API dù tên rule giống.
- Signals khác rule có thể liên kết dưới **parent root cause** khi có bằng chứng cùng dependency/deploy/outage và policy rõ; không dedupe chúng như một evaluation.
- Các failure critical có business/safety/compliance impact có thể `open_after=1` theo rule risk policy; không chờ hai windows nếu chậm báo tạo hậu quả không chấp nhận.

### 14.2. Bài 2 — Đếm đầy đủ

```text
Physical receipts               19
Verified redelivery receipts      3
Distinct logical evaluations    16
Logical BREACH evaluations       11
Logical HEALTHY evaluations       5
Physical BREACH receipts         14
Distinct scoped fingerprints      5
OPEN transitions                  5
RESOLVED transitions              2
Open incidents at end             3
Resolved incidents at end         2
```

Năm groups: **A/orders/ORDER_API/null-rule/P0**, **A/orders/ORDER_API/lag/P0**, **A/orders/ORDER_API/null-rule/P1**, **B/orders/ORDER_API/null-rule/P0**, **A/customers/CRM_SYNC/null-rule/P0**. Tất cả rule versions v1, environment training.

\[
\mathrm{OpenPageReduction}
=\frac{14-5}{14}
=\frac{9}{14}\approx64{,}29\%.
\]

\[
\mathrm{RedeliveryFraction}
=\frac{3}{19}\approx15{,}79\%.
\]

\[
\mathrm{LogicalBreachFraction}
=\frac{11}{16}=68{,}75\%.
\]

`OPEN+RESOLVED=7` là **tổng hai loại transition**, không phải số BREACH pages; không được so 14 raw breach receipts với 7 notifications hỗn hợp rồi kết luận chính xác mức giảm **OPEN pages**. Mẫu số của từng metric được ghi rõ để không lẫn receipt/logic/incident.

### 14.3. Bài 3 — Incident state

| Event | G1 state | Lý do |
|---|---|---|
| E01 | INACTIVE, breach streak1 | Chưa đủ hai lần liên tiếp. |
| E02 | OPEN, breach streak2 | Gửi OPEN generation1. |
| E03 | OPEN, breach streak3 | Update evidence, không OPEN lần hai. |
| E04 | OPEN, healthy streak1 | Chưa đủ hai HEALTHY. |
| E05 | RESOLVED, healthy streak2 | Gửi RESOLVED generation1. |
| E06 | RESOLVED, healthy streak3 | Không gửi RESOLVED lần hai. |

G2: E07 breach1 → E08 breach2/OPEN → E09 healthy1 → E10 healthy2/RESOLVED. G3, G4 và G5 mỗi nhóm có hai BREACH nên **OPEN từ 10:05**, **không tự resolve** khi hết dataset.

Sau G1 RESOLVED, thêm 10:30 BREACH và10:35 BREACH sẽ tạo **generation2 tại10:35** (vì các windows tiếp nối 10:25 không bị gap). Chuỗi `BREACH,BREACH,HEALTHY,BREACH,BREACH` chỉ một OPEN bởi vì incident **chưa từng RESOLVED**. Nếu dùng một HEALTHY để đóng, trạng thái dễ flap và có thêm mở lại; phải đánh đổi detection/recovery latency với độ ổn định.

### 14.4. Bài 4 — Identity và revision

Thêm exact receipt của E02: **physical receipts=20**, **verified redeliveries=4**, nhưng logical evaluations vẫn16, năm OPEN/two RESOLVED giữ nguyên.

E08 same event/version nhưng lag99 khác32 ⇒ **IDENTITY_PAYLOAD_CONFLICT**, phải giữ evidence và điều tra; không chọn newer receipt theo `ingested_at`. Nếu một revision mới đã được source cấp **v2** có approval, đó là **correction** cần chính sách latest-version/incident recomputation, không là redelivery verified của v1.

Dedup chỉ theo `rule_id` làm rơi hàng loạt evaluations của tenants/windows/partitions khác nhau. Fingerprint có `window_start` sẽ tạo một incident cho từng window; bỏ tenant khiến A/B bị gộp sai quyền/owner; dedup một `event_id` trần giữa tenants có thể xoá sự kiện hợp lệ.

Gợi ý khóa:

```text
logical_evaluation_key:
  source,tenant,rule_id,rule_version,dataset,
  source_partition,window_start,window_end,
  input_snapshot_revision/evaluation_revision

incident_fingerprint:
  environment,source,tenant,dataset,rule_id,
  rule_version,source_partition,monitoring_scope

notification_key:
  incident_fingerprint + open_generation +
  transition_kind + transition_revision + channel
```

Khi dùng source event ID thay logical evaluation key, phải scope nó theo source/tenant/event_version và xác minh payload; nếu source không cấp ID ổn định, thiết kế canonical event identity khác có contract rõ.

### 14.5. Bài 5 — Missing/UNKNOWN

**Bỏ E02:** E01 lúc10:00 và E03 lúc10:10 **không kề nhau theo 5 phút**, vì thiếu cửa sổ10:05. Java demo reject gap; truy vấn SQL recursive mẫu **không tự nhận ra** nếu thiếu time grid, cần join với expected windows/manifest và tạo UNKNOWN slot.

**E05 assessed_n=0:** E05 thành UNKNOWN, **không RESOLVE G1** tại10:20. E06 10:25 là một HEALTHY mới, healthy streak1; phải có một HEALTHY finalized tiếp theo (10:30 nếu window đó có data đúng) để RESOLVE.

**expected500/observed50/evaluated50/invalid0:** source presence và evaluation coverage đều `50/500=10%`. Tỷ lệ trên 50 rows đã chấm là0%, nhưng **chưa đủ chứng cứ** đóng incident nếu rule yêu cầu expected population đầy đủ.

Một nguồn mất toàn bộ data cần `SOURCE_COVERAGE_BREACH` hoặc `NO_DATA/UNKNOWN` có ownership; `COUNT(FAIL)=0` không là điều kiện HEALTHY. Event-time watermark chỉ là tiến độ event-time của stream, không bảo đảm expected IDs đã đến. Reference chưa sẵn phải tạo `NOT_EVALUATED/REFERENCE_UNAVAILABLE`, không gán bừa tất cả ID là không tồn tại.

**Finality gate** nên yêu cầu source expected set/cutoff, rule applicability/evaluation coverage, window revision đã commit, event-time/allowed-lateness policy và identity conflict state rõ. Sau đó mới được tính BREACH/HEALTHY.

### 14.6. Bài 6 — SQL

CTE cần trả 16 logical rows từ 19 receipts vì ba receipts có payload identical được verified và giữ một canonical representative. `identity_profile` kiểm `payload_variants` để tránh `ROW_NUMBER()=1` âm thầm chọn một bản sai khi same identity có hai payload mâu thuẫn.

Fingerprint bằng array có structured slots để không va chạm delimiter/nhầm thứ tự. `incident_walk` duy trì **current lifecycle** nên không gửi OPEN mới khi vẫn OPEN; phương pháp chỉ nhìn streak2 mỗi đợt có thể nhầm chuỗi flapping. `NULLIF(assessed_n,0)` tránh division-by-zero nếu input invalid.

**Bỏ E02:** recursive query hiện tại đánh số `seq` trên rows được quan sát và có thể xem E01→E03 là liền nhau; đây là **hạn chế có chủ đích** đã nêu. Production phải thêm expected time grid, source manifest, UNKNOWN slots hoặc gate trên `window_start - prior_window`.

Revision v2 của cùng scope/window phải được **chọn theo committed evaluation revision**, giữ v1 history và reconcile resulting state transitions trước khi đưa vào `incident_walk`. Không SUM các stats global lặp trên16 rows; đọc một lần hoặc select riêng từ CTE stats.

### 14.7. Bài 7 — Java

`QualityAlertDemo` kỳ vọng:

```text
physical19, redeliveries3, logical16
logical BREACH11, HEALTHY5
fingerprints5, OPEN5, RESOLVED2
escalations0, openAtEnd3, transitions7
```

Đảo thứ tự receipts không làm đổi kết quả vì canonical events được sort theo event-time/window. Typed record fingerprint bảo toàn trường/loại/tenant, không va chạm dấu phân cách.

Bỏ E02 ⇒ `NON_CONSECUTIVE_OR_DUPLICATE_WINDOWS` (G1 thiếu một cửa sổ). E05 UNKNOWN ⇒ G1 còn OPEN ở cuối; **openAtEnd từ3→4**, resolved notifications từ2→1. Thêm hai BREACH sau E06 ⇒ G1 OPEN **generation2**.

`HashSet<NotificationKey>` chỉ nằm trong RAM của một process và không bảo vệ external paging qua restart. Cần durable outbox/inbox/unique constraints, stable operation ID, recipient idempotency/reconciliation. Java demo **không gọi pager, network hay database**. Rule ID mới không được nhận diện trả UNKNOWN thay vì HEALTHY để tránh mặc định green khi thiếu rule implementation.

### 14.8. Bài 8 — Chính sách giảm nhiễu

**Hysteresis** thay đổi điều kiện mở/đóng bằng nhiều windows hoặc ngưỡng vào/ra khác nhau; **cooldown** hạn chế tần suất gửi notification. ACK chỉ xác nhận người nhận đã phản hồi, **không** chuyển rule FAIL thành PASS. Silence phải có owner/approver, scope, mục đích, `starts_at/expires_at` và watchdog để tránh mute vô hạn.

Nếu incident WARN vẫn OPEN nhưng severity tăng lên CRITICAL, có thể gửi **ESCALATE** theo operation ID riêng, bypass WARN cooldown theo policy; không mở lại một incident thứ hai khi cùng fingerprint/occurrence. Rate limit bỏ mọi thông báo vượt quota có nguy cơ **giấu critical alerts** và làm on-call tưởng hệ thống khỏe.

Chuỗi luân phiên BREACH/HEALTHY và policy một window dễ gây flapping. Hysteresis giúp ổn định nhưng tăng latency, do đó những sự cố thanh toán/bảo mật/compliance critical có thể cần `open_after=1`. **Giảm pager không tương đương giảm chất lượng kém**: một monitor mất input có thể im lặng một cách nguy hiểm.

### 14.9. Bài 9 — Metric, MTTR và vận hành

`incident_fingerprints` là số scopes có vấn đề; một fingerprint có thể phát sinh **nhiều occurrences** qua các lần reopen. `currently_open` chỉ là số occurrences chưa RESOLVED tại cutoff; không bằng tổng OPEN trong lịch sử.

G1 từ OPEN10:05 đến RESOLVED10:20 = **15 phút**. G2 từ10:05 đến10:15 = **10 phút**. Trung bình của đúng **hai resolved occurrences** theo window labels = **12,5 phút**. Chưa phải operational MTTR đã kiểm chứng vì không có actual delivery/ACK/cutoff/commit timestamps và ba incidents vẫn OPEN (censored).

Không thể tính false-alert precision/actionable rate mà không có **reviewer labels, business impact, sample frame và định nghĩa “false”**. Nếu pager retry cùng operation ID, cần idempotent inbox/adapter với matching payload digest, hoặc reconcile nếu destination không hỗ trợ idempotency.

Watchdog nên theo dõi `expected_eval_windows,source_manifest_presence,last_successful_evaluation_at,source_lag,rule_evaluation_coverage,checkpoint_age,notification_outbox_backlog`; một nguồn im lặng không được báo GREEN.

Triage pager flood tối thiểu: (1) raw receipts; (2) logical event dedup/conflict; (3) correct fingerprint scope; (4) event-time/window gaps; (5) incident state persist; (6) retry/outbox idempotency; (7) severity/routing; (8) ACK/silence/cooldown; (9) source coverage; (10) reproducible golden regression. Nếu alert gộp sai tenant, cần **giới hạn/thu hồi access, giữ audit, xem dữ liệu đã lộ, thông báo đúng security/privacy owner** theo policy; tách fingerprints và rebuild history không làm mất evidence.

### 14.10. Bài 10 — Thiết kế production

Một thiết kế có thể lưu:

```text
evaluation_key:
  environment,source,tenant,dataset,rule_id,rule_version,
  partition,window_start,window_end,
  source_snapshot_revision,evaluation_revision

fingerprint_key:
  environment,source,tenant,dataset,
  rule_id,rule_version,partition_or_dataset_scope

incident_occurrence:
  fingerprint_key + open_generation

notification_operation:
  incident_occurrence + transition_type
  + transition_revision + recipient_channel
```

Source manifest phải có expected partitions/windows/IDs hoặc counts với cutoff, producer heartbeat/sequence và retention. Nếu P2 không gửi dữ liệu, source coverage hoặc source-liveness signal báo thiếu dù rule output `FAIL_COUNT=0`.

Có thể gom lag, missing source và NOT_EVALUATED của cùng outage dưới một parent incident khi có evidence. **Critical amount mismatch của partition/tenant khác phải được bảo toàn**, không che vì same deploy. Khi rule đổi v1→v2, tạo scope/version mới hoặc policy migration có `SUPERSEDED` + old→new linkage và audit.

Late correction khiến một OPEN cũ không còn hợp lệ cần **versioned recompute + correction/retraction thông báo** đến người nhận, không xóa lịch sử. Worker restart cần state/checkpoint/source positions nhất quán, fencing owner, outbox/notification keys có durable uniqueness, same-operation payload check và reconciliation.

Các trường metadata cần có:

```text
incident_id,incident_generation
environment,source_system,tenant_id,dataset_id
rule_id,rule_version,source_partition
fingerprint_schema_version,fingerprint_hash
first_affected_window,last_affected_window
expected_n,observed_n,evaluated_n,invalid_n
source_manifest_ref,reference_snapshot_ref
rule_outcome,coverage_status,incident_lifecycle
current_severity,owner_team,acknowledged_by
silence_id,silence_expires_at,policy_version
state_revision,writer_epoch,checkpoint_id
notification_operation_id,transition_revision
notification_channel,delivery_status,attempt_count
evidence_ref,created_at,updated_at,resolved_at
```

Mỗi field có thể cần classification/access control. Lưu structured evidence đủ truy xuất nhưng không gửi raw PII hoặc payload vào pager. Audit đầy đủ không có nghĩa tất cả người trực đều được quyền xem mọi dữ liệu.

## 15. Checklist trước khi dùng cơ chế gom nhóm và chống lặp

### 15.1. Định danh và nguồn đánh giá

1. **Source/tenant/environment scope đúng:** không gộp rủi ro, quyền hay owner khác nhau.
2. **Evaluation ID ổn định:** gồm source event/version hoặc rule/window/snapshot revision.
3. **Không dùng receipt ID làm business evaluation identity:** redelivery phải không tăng logical windows.
4. **Kiểm payload equivalence trước dedup:** same ID/version + khác payload là conflict, không chọn đại diện ngẫu nhiên.
5. **Correction được version hóa:** source revision mới không bị triệt như transport duplicate.
6. **Incident fingerprint tách riêng:** không chứa `window_start`/receipt ID làm mất khả năng gom.
7. **Không dùng fingerprint quá rộng:** giữ source,tenant,dataset,rule/version,partition/scope.
8. **Fingerprint encoding an toàn:** structured tuple/canonical serialization, kiểm version/collision.
9. **Incident occurrence ID riêng:** fingerprint + generation khi reopen.
10. **Notification operation ID riêng:** occurrence + transition + revision + channel.

### 15.2. Trạng thái và tránh cảnh báo giả

11. **Policy thresholds có version:** ngưỡng, min population, window size, finality, timezone.
12. **Hysteresis được kiểm thử:** OPEN sau đúng số BREACH, RESOLVE sau đúng số HEALTHY.
13. **Không gửi lại OPEN khi vẫn OPEN:** persistent breach chỉ update evidence.
14. **Flapping được xử lý:** HEALTHY đơn lẻ không tự resolve nếu contract đòi hai.
15. **UNKNOWN không tự HEALTHY:** missing denominator/reference/coverage phải có reason.
16. **Kiểm expected time grid:** hai observed windows cách nhau quá 5 phút không tự là liên tiếp.
17. **Window revision/late correction có policy:** recompute và retraction/audit, không append history như facts độc lập.
18. **Severity escalation bypass hợp lý:** critical không bị chặn bởi WARN cooldown.
19. **ACK/silence/cooldown độc lập rule result:** thao tác vận hành không chuyển FAIL thành PASS.
20. **Silence có owner/expiry:** watchdog và critical overrides.

### 15.3. Dữ liệu, metrics và quan sát hệ thống

21. **Source presence và evaluation coverage độc lập:** không chỉ theo `COUNT(FAIL)`.
22. **Không có data không là chất lượng100%:** expected-empty phải được chứng minh theo manifest.
23. **Tỷ lệ theo đúng mẫu số:** physical receipts, logical evaluations, windows, incidents, notifications không lẫn.
24. **Root-cause correlation giữ child evidence:** gộp pager không xóa tính truy xuất của từng rule.
25. **Không khai precision khi không có reviewer labels:** đánh giá usefulness cần ground truth và sampling.
26. **Theo dõi current OPEN + incident history:** generation/reopen không biến mất.
27. **MTTA/MTTR có timestamps đáng tin:** unresolved incidents phải được báo riêng.
28. **Watchdog cho chính monitor:** no-data, stale checkpoint, missing windows và notification delivery failure.
29. **Privacy trong alerts:** mã/tenant/path/record evidence được redacted và phân quyền.

### 15.4. Duy trì sau restart và kiểm thử

30. **Incident/checkpoint/dedupe state bền vững:** không chỉ HashMap/HashSet trong RAM.
31. **Notification outbox/inbox có unique keys:** retry không tạo duplicate external pages.
32. **Fencing worker owner:** task cũ không được commit incident/notification sau failover.
33. **Audit suppression:** reason, approver, effective window, expiry và affected incidents.
34. **Golden regression:** đúng 19 receipts/16 logical/3 duplicate/5 OPEN/2 RESOLVED/3 final OPEN.
35. **Negative tests:** identity conflict, missing window, UNKNOWN, flapping, late correction, cross-tenant collision.
36. **Critical monitoring không bị che:** giảm pager phải đi cùng giữ source coverage và cảnh báo có ích.

## 16. Tổng kết: giảm tiếng ồn, không giảm khả năng phát hiện

### 16.1. Cách đọc bốn con số của một hệ thống monitoring

| Câu hỏi | Nên nhìn vào | Không nên thay bằng |
|---|---|---|
| Nguồn có nhận đủ dữ liệu không? | Manifest expected vs observed, source liveness, coverage. | `COUNT(FAIL)=0`. |
| Quy tắc đang phát hiện điều gì? | Final rule outcomes theo source/tenant/rule/window. | Số pager đã gửi. |
| Có bao nhiêu vấn đề cần xử lý? | Incident occurrences/current lifecycle theo fingerprint. | Raw receipt count. |
| Người trực đã được thông báo hợp lý chưa? | Unique notification operations, ACK/delivery, suppression policy. | Đếm số rows lỗi và coi đó là số lần page. |

### 16.2. Bốn câu hỏi cuối bài

**Câu hỏi 1.** 19 physical receipts và 16 logical evaluations có nghĩa ba rule results đã bị xóa mất không?

**Đáp án:** không. Ba receipts là **verified transport redeliveries** của E01, E08 và E14, nên chỉ loại **ba lần xử lý lặp**, không xóa logical events.

**Câu hỏi 2.** Null-rate của G1 từ40% xuống2% trong một cửa sổ. Có được RESOLVE ngay không?

**Đáp án:** không theo chính sách bài. E04 mới là HEALTHY đầu tiên; **E05 là HEALTHY thứ hai** nên G1 RESOLVED tại10:20, khi đã xác minh window coverage.

**Câu hỏi 3.** Số page giảm từ 14 raw breach notifications xuống 5 OPEN pages. Chất lượng dữ liệu có tăng 64,29% không?

**Đáp án:** không. Đây là **mức giảm thông báo OPEN so với mô hình naive**, không là thước đo tăng độ đầy đủ/hợp lệ/accuracy của dữ liệu.

**Câu hỏi 4.** Nếu một partition ngừng gửi, không có evaluation nào FAIL, có thể tự động đóng mọi incidents của partition đó không?

**Đáp án:** không. Cần signal **SOURCE_COVERAGE/NO_DATA/UNKNOWN**, expected-window manifest, source heartbeat và finality checks; không có kết quả không phải HEALTHY.

**Ghi nhớ:** **Gom nhóm là gom hành động xử lý, chống lặp là chống tác động trùng, còn giám sát chất lượng vẫn phải giữ nguyên bằng chứng.** Với golden dataset, 19 raw receipts tương ứng **16 đánh giá logic**, dẫn tới **5 sự cố được mở, 2 được giải quyết, 3 còn mở** sau khi đã loại ba retries và áp quy tắc hai cửa sổ. Khi thiết kế fingerprint theo **đúng tenant/source/dataset/rule/partition**, bảo vệ **cửa sổ không đầy đủ, UNKNOWN, late corrections, restart và critical escalation**, rồi dùng **PostgreSQL, Java 17, incident/outbox ledgers, runbooks và metrics có mẫu số**, hệ thống **DATA_QUALITY** có thể giảm cảnh báo không hữu ích mà không im lặng trước các lỗi đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời của dữ liệu.
