# Đo độ mới và phát hiện khoảng trống theo thời gian

## 1. Vì sao kiểm tra dữ liệu “mới” chưa đủ?

Một pipeline **DATA_QUALITY** có thể nhận dữ liệu hợp lệ về định dạng, không có trường NULL, không trùng và đối soát đúng, nhưng vẫn làm dashboard sai nếu **dữ liệu đến trễ**, **một khoảng thời gian không có bản ghi đáng lẽ phải có**, hoặc **một nguồn ngừng cập nhật**. Trong các hệ thống giao dịch, CDC, ingestion batch, streaming và đồng bộ từ đối tác, sai sót này ảnh hưởng trực tiếp đến độ chính xác, tính đầy đủ, nhất quán và đặc biệt là **tính kịp thời (*timeliness*)**.

Ví dụ dashboard doanh thu dự kiến nhận một tín hiệu mỗi 15 phút. Tại 12:10 UTC, có bản tin vừa được nạp lúc 12:06, nhưng bản tin đó đại diện cho sự kiện lúc 11:20. Đồng thời dữ liệu các khoảng 09:45 và 10:00 đã mất. Nếu chỉ lấy `MAX(ingested_at)` và thấy “vừa nạp 4 phút trước”, dashboard có thể báo xanh dù **khuyết 30 phút dữ liệu**.

**Độ mới (*freshness*)** và **phát hiện khoảng trống (*gap detection*)** phải được đo riêng:

- Freshness đo **tuổi của mốc thời gian mới nhất có ý nghĩa**, chẳng hạn `as_of − MAX(event_time)` của sự kiện hợp lệ hoặc `as_of − last_heartbeat` của nguồn.
- Gap detection so **khoảng dữ liệu dự kiến phải có** với **khoảng đã quan sát và xác minh**, có xét lịch nguồn, cutoff và thời gian được phép đến muộn.
- **Delivery latency** đo `ingested_at − event_time` hoặc `ingested_at − slot_end`; một nguồn có event mới vẫn có thể có các events cũ đến quá SLA.
- **Coverage** cho biết có bao nhiêu khoảng/sự kiện dự kiến đã được đánh giá; không có rows không phải bằng chứng chắc chắn rằng không có lỗi.

### 1.1. Tình huống mở đầu

```text
Source: ORDERS_API
Schedule: one required checkpoint per 15-minute slot
Business window: 2026-12-09 09:00..12:00 UTC
As-of: 2026-12-09T12:10:00Z
Maximum arrival grace: 10 minutes after slot end
Latest event timestamp: 11:50 UTC → event freshness age = 20m
Latest original/canonical ingestion: 12:06 UTC → ingestion age = 4m

Expected due slots: 12
Observed canonical due slots: 10
Missing due slots: 09:45 and 10:00 → one 30-minute gap
```

Với ngưỡng event freshness 30 phút, nguồn này **còn mới theo latest-event age**, nhưng **không đầy đủ theo timeline**. Một chỉ số xanh không được che một chỉ số đỏ. Cần công bố **hai kết quả riêng** và chỉ quyết định release theo policy bao phủ cả hai.

### 1.2. Người học sẽ thực hành gì?

Sau bài, người học có thể:

1. Phân biệt `event_time`, `slot_start/slot_end`, `received_at/ingested_at`, `processed_at`, `observed_at`, `watermark` và `as_of`.
2. Xây **expected time grid** từ lịch nguồn độc lập, gắn **grace**, **SLA** và **nguồn dữ liệu chuẩn hóa**.
3. Dùng PostgreSQL `generate_series`, `LEFT JOIN`/anti-join, `FILTER`, `DISTINCT ON`, `LAG` và **window islands** để tìm khoảng thiếu liên tiếp.
4. Tính freshness tuổi sự kiện so với ingestion heartbeat; phát hiện **stale source**, **late arrivals**, **missing due slots**, **pending slots**, duplicate retries và **coverage** với mẫu số rõ.
5. Viết một truy vấn SQL tự chứa và Java 17 mô phỏng để kiểm đúng một bộ dữ liệu cố định: **24 expected slots, 23 due, 20 observed, 3 missing, 1 pending, 2 late canonical events, 22 physical receipts**.
6. Thiết lập quality gates phân biệt **FAIL**, **PASS**, **PENDING**, **NOT_EVALUATED**, **SOURCE_INCOMPLETE** và **HOLD**.
7. Hiểu vì sao `MAX(timestamp)`, `COUNT(*)` và việc lọc chỉ các rows tồn tại không chứng minh timeline đầy đủ.
8. Thiết kế giám sát, backfill/replay, watermark và runbook khắc phục mất dữ liệu theo ngày/tenant/partition.

### 1.3. Một chỉ số chất lượng phải công bố nhiều hơn một con số

| Trục giám sát | Ví dụ chỉ số | Giải thích đúng |
|---|---|---|
| **Event freshness** | `as_of - MAX(event_ts)` | Mốc sự kiện mới nhất còn cách thời điểm đánh giá bao lâu? |
| **Ingestion freshness** | `as_of - MAX(canonical_ingested_at)` | Nguồn/kho có nhận bản tin mới được chấp nhận gần đây không? |
| **Delivery latency** | `ingested_at - event_ts` | Bản tin mất bao lâu từ phát sinh đến khi vào kho? |
| **Timeliness SLA** | `ingested_at <= slot_end + grace` | Có bản tin nào đến sau deadline của slot? |
| **Due-slot coverage** | `observed_due_n / expected_due_n` | Có đủ các slot đã đến hạn không? |
| **Consecutive gaps** | Thời gian từ slot đầu thiếu đến hết slot cuối thiếu | Khoảng gián đoạn dài bao nhiêu? |
| **Source manifest coverage** | Expected source partitions/IDs so với observed | Có phần nguồn nào chưa đến/tạo không? |
| **Evaluation health** | Due slots đã được evaluator kiểm / due expected slots | Rule còn hoạt động hay chỉ data source còn hoạt động? |

**Không** gọi một nguồn PASS chỉ vì `MAX(ingested_at)` mới, nếu `missing_due_n>0` hoặc reference/evaluator chưa hoạt động. Các chiều quality của DATA_QUALITY phải dùng chung **population và evidence** nhưng giữ **ngữ nghĩa từng rule**.

## 2. Định nghĩa thời gian: dùng đồng hồ nào để đo?

### 2.1. Sáu timestamp thường bị đánh đồng

| Tên | Ý nghĩa | Rủi ro nếu nhầm |
|---|---|---|
| `event_ts` | Thời điểm sự kiện phát sinh theo nguồn nghiệp vụ. | Clock skew/timezone/precision khiến event age sai. |
| `slot_start` / `slot_end` | Khoảng nghiệp vụ một signal/checkpoint đại diện. | Tạo grid theo UTC trong khi hợp đồng theo timezone địa phương. |
| `received_at` | Thời điểm gateway/collector nhận sự kiện. | Không có nghĩa đã được lưu bền hoặc được kiểm. |
| `ingested_at` | Thời điểm bản tin được ghi thành công vào vùng ingest. | Retry hay backfill có thể khiến `MAX(ingested_at)` mới giả. |
| `processed_at` | Thời điểm job đã transform/validate. | Dữ liệu xử lý lại hôm nay không tự là dữ liệu sự kiện hôm nay. |
| `as_of` | Thời điểm snapshot đánh giá có căn cứ. | Dùng `NOW()` nhiều lần trong query làm cửa sổ và deadline không nhất quán. |

Một pipeline còn có `published_at` (data được consumer nhìn thấy), `source_commit_at` và `last_heartbeat_at`. Các mốc này trả lời những câu hỏi khác nhau; **không dùng thay thế** chỉ vì chúng đều là timestamp.

### 2.2. Phân biệt độ trễ, độ mới và deadline

Với bản tin của slot \(s\):

\[
\begin{aligned}
\text{SlotEnd}(s)&=\text{SlotStart}(s)+\Delta,\\
\text{DueAt}(s)&=\text{SlotEnd}(s)+g_{\text{source}},\\
\text{DeliveryLag}&=\text{IngestedAt}-\text{EventTime},\\
\text{LateBeyondDeadline}&=\max(0,\ \text{IngestedAt}-\text{DueAt}),\\
\text{EventFreshnessAge}&=\text{AsOf}-\max(\text{EventTime}),\\
\text{IngestionAge}&=\text{AsOf}-\max(\text{CanonicalIngestedAt}).
\end{aligned}
\]

Ở đây \(\Delta\) là chu kỳ slot (15 phút trong bài), \(g_{\text{source}}\) là thời gian grace theo **từng nguồn**. `DeliveryLag` và `LateBeyondDeadline` là hai số khác nhau: một event tạo lúc đầu slot có thể có delivery lag 13 phút nhưng vẫn **đến đúng hạn** 10 phút sau slot kết thúc.

**Quy tắc:** một slot chỉ bị coi là **đến hạn** khi `due_at <= as_of`. Nếu nguồn chưa nộp slot 11:45 nhưng deadline là12:20 và snapshot as-of12:10, slot đó là **PENDING**, không phải MISSING.

### 2.3. Time window nửa mở

Định nghĩa slot bằng khoảng **nửa mở**:

\[
[\text{slot_start},\text{slot_end}).
\]

Sự kiện đúng ở `10:15:00Z` thuộc slot `[10:15,10:30)`, **không** thuộc slot `[10:00,10:15)`. Điều kiện SQL:

```sql
WHERE event_ts >= TIMESTAMPTZ '2026-12-09 10:00:00+00'
  AND event_ts <  TIMESTAMPTZ '2026-12-09 10:15:00+00'
```

Tránh `BETWEEN start AND end` cho timestamp nếu các slots kề nhau, vì `BETWEEN` gồm cả hai biên và có thể đếm trùng tại điểm kết thúc.

### 2.4. Time zone và daylight saving time

Lịch “mỗi 15 phút” có thể được quy định theo **UTC instants** hoặc theo **business local time**. Nếu lịch theo vùng có daylight saving time, một ngày địa phương có thể có 23/25 giờ, giờ bị lặp/bỏ qua. Không lấy `DATE(event_ts)` theo timezone phiên làm nguồn truth.

Với Việt Nam, lịch địa phương thường UTC+07:00, nhưng **không được tự cộng7 giờ** để xử lý mọi vùng hoặc mọi kỳ lịch. Hãy lưu `zone_id` (ví dụ `Asia/Ho_Chi_Minh`) cùng rule schedule/version, chuyển boundaries thành `timestamptz` đúng thời điểm và kiểm DST nếu hệ thống có nhiều quốc gia. Golden fixture cố ý dùng **UTC** để các phép tính có thể tái lập.

### 2.5. Source-time, consumer-time và processing-time

Một source có thể gửi heartbeat đều đặn nhưng dữ liệu nghiệp vụ ngừng; ngược lại, một nguồn đơn hàng ít phát sinh có thể hoàn toàn không có đơn trong một giờ nhưng pipeline vẫn khỏe. Vì vậy **lịch nguồn định nghĩa “đáng lẽ phải có tín hiệu nào”**:

- Nếu nguồn là **heartbeat/checkpoint bắt buộc mỗi 15 phút**, thiếu slot có thể là lỗi nguồn hoặc ingest.
- Nếu nguồn là **business event tùy phát sinh**, không có orders trong slot chưa chắc là lỗi; cần manifest, producer watermark, business expectation hoặc control total.
- Nếu job là batch hằng ngày, time grid có thể là “một batch per day” chứ không phải mỗi15 phút.

**Bài này giả lập lịch bắt buộc một checkpoint/sự kiện mỗi slot**. Không áp `generate_series` ép mọi stream thực tế phải có event mỗi15 phút nếu producer không có hợp đồng đó.

### 2.6. Clock skew, timestamp tương lai và timestamp NULL

Các bản tin có `event_ts > as_of` có thể do clock skew, sai timezone hoặc producer ghi tương lai. Nếu ta tính tuổi sự kiện âm rồi coi “cực mới”, quy tắc freshness bị qua mặt. Cần chính sách:

```text
event_ts NULL                       → INVALID_EVENT_TIMESTAMP / NOT_EVALUATED
event_ts > as_of + allowed_clock_skew → FUTURE_TIMESTAMP_QUARANTINE
ingested_at < event_ts beyond tolerance → CLOCK_SKEW_OR_BAD_TIMESTAMP
ingested_at > as_of for this snapshot    → NOT_VISIBLE_AS_OF / reject
malformed timezone / string timestamp     → PARSE_ERROR
```

Không silently `GREATEST(0,as_of-event_ts)` để che timestamp tương lai. Với SLA có yêu cầu tính kịp thời, một timestamp không đáng tin phải tạo **reason code/evidence** và được loại khỏi tính “latest valid event” theo policy.

## 3. Hợp đồng phát hiện gap: expected, due, observed và missing

### 3.1. Mẫu số quan trọng nhất là expected slots đã đến hạn

Cho một nguồn có tập expected slots \(E\), snapshot as-of \(t\):

\[
\begin{aligned}
D_t&=\{s\in E:\text{due_at}(s)\le t\},\\
O_t&=\{s\in D_t:\text{đã có event/checkpoint canonical hợp lệ}\},\\
M_t&=D_t\setminus O_t,\\
P_t&=E\setminus D_t.
\end{aligned}
\]

Nếu không có trạng thái phụ khác, **phân hoạch**:

\[
|E|=|O_t|+|M_t|+|P_t|.
\]

Với fixture ở mục 4: \(24=20+3+1\). Coverage đúng theo due slots:

\[
\mathrm{DueCoverage}
=\frac{|O_t|}{|D_t|}
=\frac{20}{23}
\approx86{,}96\%.
\]

**Không** dùng `20/24` làm “due-slot coverage” khi có một slot chưa đến hạn. Nếu muốn báo coverage của **toàn window** ở thời điểm đang chạy, phải ghi tên khác và thể hiện **pending**.

### 3.2. Phân biệt MISSING và PENDING

| Điều kiện | Status nên ghi | Có tính vào missing due? |
|---|---|---|
| `due_at>as_of`, không có event. | **PENDING_NOT_DUE** | Không. |
| `due_at<=as_of`, canonical event có và ingestion<=as_of. | **OBSERVED_DUE** (on-time hoặc late). | Không. |
| `due_at<=as_of`, không có canonical event. | **MISSING_DUE** | Có. |
| Event có nhưng chưa xác minh identity/schema. | **NOT_EVALUATED_INVALID_EVENT** theo contract. | Không tự OBSERVED; cần điều tra. |
| Expected schedule/manifest chưa sẵn. | **UNKNOWN_EXPECTED** | Không được tính 0 missing. |
| Planned maintenance có authority. | **EXCLUDED_APPROVED_WINDOW** hoặc modified expectation. | Phải ghi lý do, scope, approval và mẫu số điều chỉnh. |

Nếu một slot đã quá deadline nhưng bản tin đến muộn sau đó, kết quả tại snapshot trước có thể là **MISSING_DUE**, snapshot sau chuyển **OBSERVED_LATE**. **Giữ lịch sử hai snapshots** để audit SLA chứ không ghi đè quá khứ thành “luôn đúng giờ”.

### 3.3. Không đồng nhất độ bao phủ với tính kịp thời

Một event vẫn là **observed** nếu đến sau deadline, miễn đã vào snapshot và xác thực; đồng thời phải ghi **late**:

```text
expected slot: 11:15..11:30
due_at: 11:40
ingested_at: 12:06
as_of: 12:10

observed=true
late=true
late_by=26 minutes
```

Nếu query lọc `ingested_at<=due_at` **trước** khi tính coverage, nó sẽ biến event đến muộn thành **missing** và mất evidence phân biệt hai loại lỗi. Đúng hơn:

- `observed_due_n` gồm cả đúng giờ và đến muộn đã có.
- `on_time_n` chỉ đếm `ingested_at<=due_at`.
- `late_n` đếm `ingested_at>due_at`.
- `missing_due_n` đếm expected due slots không có canonical observation.

### 3.4. Nguồn expected phải độc lập

Một cách sai:

```sql
-- SAI nếu kỳ vọng do chính observed suy ra
SELECT COUNT(*) AS expected_n FROM events WHERE event_day=:day;
```

Nếu nguồn mất toàn bộ partition, query trả0 và hệ thống có thể công bố “0 expected, 0 missing”. Cách an toàn là lấy expected grid từ **source schedule/manifest được phê duyệt**, lập các slots kể cả khi bảng event không có row, rồi **LEFT JOIN** observed.

Các nguồn expected có thể là:

- Schedule version theo tenant/source/kỳ hạn, calendar, holiday/maintenance policy.
- Producer heartbeat/partition manifest/commit sequence xác nhận finality.
- Expected business keys/counts theo batch control totals.
- CDC log/offsets và watermark có nguồn gốc rõ.

Một rule tự tính expected bằng dữ liệu sau khi lọc bỏ missing sẽ **không thể phát hiện cái chưa đến**.

### 3.5. Khoảng trống liên tiếp

Một gap run gồm các slots **MISSING_DUE** liền kề theo cùng source/tenant/schedule, không có slot expected nào chen giữa:

```text
orders missing: [09:45,10:00) [10:00,10:15)
→ one continuous gap [09:45,10:15) = 30 minutes

ledger missing: [10:30,10:45)
→ one continuous gap = 15 minutes
```

Nếu một slot được **approved excluded** nằm giữa hai missing slots, định nghĩa có/không nối hai gap phải nêu trong policy; không im lặng gộp qua các khoảng không expected. Với lịch không đều, không được dùng `row_number×15min` nếu có thời điểm lịch bị bỏ hoặc đổi chu kỳ.

### 3.6. Một slot có nhiều records và một record phủ nhiều slots

Trong bài này mỗi slot expected **một canonical checkpoint**. Production có thể:

- Mong **ít nhất một** heartbeat per slot: group by slot và dùng `COUNT(*)>=1`.
- Mong **một số lượng N** records per slot: coverage cần `expected_count vs observed_count` và event identity.
- Cho phép một **batch manifest** chứng minh nhiều slots: mapping slot↔batch coverage cần explicit.
- Mong **không có events** trong planned quiet period: expected slot grid có thể không bao gồm nó hoặc có expected-zero marker.

Không biến sự kiện giao dịch tùy ý thành “thiếu” chỉ vì slot rỗng nếu không có hợp đồng phát sinh.

## 4. Golden dataset: 24 expected slots, 23 đến hạn và ba khoảng thiếu

Toàn bộ dữ liệu dưới đây là **synthetic fixture**, không đại diện hệ thống vận hành thật. Chọn một snapshot **cố định** để SQL, Java và bài tập có cùng kết quả:

```text
evaluation_as_of        = 2026-12-09T12:10:00Z
window_start            = 2026-12-09T09:00:00Z
window_end_exclusive    = 2026-12-09T12:00:00Z
slot_interval           = 15 minutes
expected_schedule       = 1 canonical checkpoint per slot/source
sources                 = ORDERS_API, LEDGER_SYNC
source_manifest         = SYN-20261209-FINAL
event_version           = v1
event_time_per_slot     = slot_start + 5 minutes
freshness_SLA_event_age = 30 minutes (both sources)
ORDERS_API.grace        = 10 minutes after slot_end
LEDGER_SYNC.grace       = 20 minutes after slot_end
default_receipt_delay   = slot_end + 3 min (orders)
                          slot_end + 7 min (ledger)
```

Manifest `SYN-20261209-FINAL` của fixture xác nhận **12 expected slots cho mỗi nguồn**, kể cả khi không có observation. Ở production, manifest/schedule phải được version hóa và kiểm tra source authority trước khi dùng để công bố coverage. Không lấy số slots sinh từ events đã đến để suy expected.

### 4.1. Bảng trạng thái 12 slots theo nguồn

| Slot UTC | ORDERS_API | LEDGER_SYNC | Giải thích |
|---|---|---|---|
| 09:00 | ON_TIME | ON_TIME | Cả hai nguồn có checkpoint. |
| 09:15 | ON_TIME | ON_TIME | Cả hai nguồn có checkpoint. |
| 09:30 | ON_TIME + 1 retry | ON_TIME | Retry cùng event/version không làm tăng logical count. |
| 09:45 | **MISSING_DUE** | ON_TIME | Orders mất slot thứ nhất. |
| 10:00 | **MISSING_DUE** | ON_TIME | Orders mất slot thứ hai, liền trước. |
| 10:15 | ON_TIME | ON_TIME | Orders hoạt động lại. |
| 10:30 | ON_TIME | **MISSING_DUE** | Ledger mất một slot. |
| 10:45 | ON_TIME | **LATE** + 1 retry | Ledger nhận bản chính lúc 12:00, retry lúc12:04. |
| 11:00 | ON_TIME | ON_TIME | Cả hai có checkpoint. |
| 11:15 | **LATE** | ON_TIME | Orders nhận lúc12:06, sau hạn11:40. |
| 11:30 | ON_TIME | ON_TIME | Ledger nhận lúc11:52, trước hạn12:05. |
| 11:45 | ON_TIME | **PENDING_NOT_DUE** | Ledger hạn12:20, as-of12:10 chưa đến hạn. |

Mỗi slot kéo dài15 phút; `slot_end` là lúc kết thúc nửa mở. Ví dụ:

```text
ORDERS 11:15:
  slot_end=11:30, grace=10m, due_at=11:40
  event_ts=11:20, original_ingested_at=12:06
  event_to_ingest=46m, late_beyond_due=26m

LEDGER 10:45:
  slot_end=11:00, grace=20m, due_at=11:20
  event_ts=10:50, original_ingested_at=12:00
  event_to_ingest=70m, late_beyond_due=40m

LEDGER 11:45:
  slot_end=12:00, grace=20m, due_at=12:20
  as_of=12:10 < due_at → PENDING, not MISSING
```

**Các bản tin đến muộn vẫn được tính là OBSERVED** nếu đã nằm trong snapshot as-of và identity hợp lệ; chúng đồng thời có **LATE** finding. Nếu đến sau `as_of`, chúng chưa hiện diện trong snapshot và không được dùng để “sửa lại” kết quả cũ.

### 4.2. Raw receipts và canonical events

Ở tất cả các slot hiện diện, fixture có **một original receipt**, ngoại lệ có hai bản tin **gửi lại y hệt**:

```text
ORDERS_API 09:30:
  original ingested 09:48, retry ingested 09:51
LEDGER_SYNC 10:45:
  original ingested 12:00, retry ingested 12:04
```

Các retries có cùng source/event ID/version/payload/event timestamp nhưng khác delivery/ingestion timestamp. Canonicalization giữ bản ghi hợp lệ đầu tiên **theo `ingested_at`**, đồng thời ghi retry evidence. Không xóa nguyên bản raw receipts và không dùng retry để nhân số checkpoint.

| Source | Expected slots | Due | Observed canonical due | Missing due | Pending | On-time | Late | Physical receipts |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **ORDERS_API** | 12 | 12 | 10 | 2 | 0 | 9 | 1 | 11 |
| **LEDGER_SYNC** | 12 | 11 | 10 | 1 | 1 | 9 | 1 | 11 |
| **Tổng** | **24** | **23** | **20** | **3** | **1** | **18** | **2** | **22** |

Kiểm bảo toàn số:

\[
\begin{aligned}
24&=20+3+1
&&(\text{observed due + missing due + pending}),\\
23&=20+3
&&(\text{due slots}),\\
20&=18+2
&&(\text{on time + late}),\\
22&=20+2
&&(\text{canonical + verified retries}).
\end{aligned}
\]

### 4.3. Coverage và tỷ lệ trễ

\[
\begin{aligned}
\mathrm{OrdersCoverage}&=\frac{10}{12}=83{,}33\ldots\%,\\
\mathrm{LedgerCoverage}&=\frac{10}{11}=90{,}90\ldots\%,\\
\mathrm{OverallDueCoverage}&=\frac{20}{23}=86{,}9565\ldots\%,\\
\mathrm{ObservedOnTimeShare}&=\frac{18}{20}=90\%,\\
\mathrm{DueSlotsOnTimeShare}&=\frac{18}{23}=78{,}2608\ldots\%.
\end{aligned}
\]

Đừng lấy trung bình đơn giản `83,33%` và `90,91%` để báo coverage toàn hệ thống: hai nguồn có **due denominator khác nhau**. Hãy gộp numerator/denominator rồi tính `20/23`.

### 4.4. Độ mới theo event-time và theo ingestion-time

Nguồn ORDERS có event mới nhất tại **11:50**, ingestion canonical mới nhất tại **12:06**. Nguồn LEDGER có event mới nhất tại **11:35**, ingestion canonical mới nhất tại **12:00** (bản retry LEDGER lúc12:04 **không** làm timestamp ingest của event canonical mới hơn).

| Source | Latest canonical `event_ts` | Event age tại12:10 | Latest canonical `ingested_at` | Canonical ingestion age | Freshness SLA30m |
|---|---|---:|---|---:|---|
| ORDERS_API | 11:50 | **20 phút** | 12:06 | **4 phút** | **FRESH** theo event age. |
| LEDGER_SYNC | 11:35 | **35 phút** | 12:00 | **10 phút** | **STALE** theo event age. |

Với `MAX(raw ingested_at)`, LEDGER có bản retry lúc12:04 nên age sẽ là **6 phút**, càng dễ tạo **freshness giả** nếu pipeline lấy timestamp mới nhất của raw deliveries. Cần monitor cả ingest heartbeat lẫn **age theo event time và canonical identity**, đúng mục đích đo.

**Điểm đặc biệt:** ORDERS **FRESH nhưng có gap 30 phút**. LEDGER **STALE theo event time dù vừa nhận bản tin 10 phút trước**; nguồn còn một missing due slot, một late event và một slot chưa đến hạn. Hai kết luận phải tồn tại đồng thời.

### 4.5. Khoảng trống liên tiếp và mức độ ưu tiên

```text
ORDERS_API:
  missing slot starts = 09:45, 10:00
  one contiguous gap = [09:45,10:15)
  gap duration = 30 minutes; gap_slots = 2

LEDGER_SYNC:
  missing slot starts = 10:30
  one contiguous gap = [10:30,10:45)
  gap duration = 15 minutes; gap_slots = 1

LEDGER_SYNC 11:45 is PENDING, NOT a missing gap.
```

Một rule có thể định nghĩa **missing_any_due_slot ⇒ FAIL**, hoặc cho phép một số late slots dưới một ngưỡng, hoặc chỉ cảnh báo khi gap liên tiếp ≥2. Không được tự thay threshold vì dashboard cần màu xanh; phải lưu **rule version, tolerance và consumer effect**.

### 4.6. Oracle độc lập trước khi viết SQL

| ID kiểm | Expected |
|---|---|
| `EX-01` | 24 expected slots, gồm12 mỗi nguồn. |
| `EX-02` | 23 due slots, 1 pending (LEDGER 11:45). |
| `EX-03` | 20 canonical observations, 22 raw receipts và 2 verified retries. |
| `EX-04` | 3 missing due slots: ORDERS 09:45,10:00; LEDGER 10:30. |
| `EX-05` | 2 contiguous gap runs: ORDERS30m, LEDGER15m. |
| `EX-06` | 2 late observations: ORDERS 11:15 (26m late), LEDGER 10:45 (40m late). |
| `EX-07` | 18 on-time observations, 20 observed due, coverage20/23. |
| `EX-08` | ORDERS event age20m ⇒ FRESH, dù có gap. |
| `EX-09` | LEDGER event age35m ⇒ STALE, dù canonical ingest age10m. |
| `EX-10` | Missing/pending/late không bị trộn hoặc tự gán PASS khi source/evaluator gặp lỗi. |

**Oracle này là hợp đồng kiểm thử**, không tạo bằng cách sao chép output SQL/Java sau khi chạy. Nếu một implementation in 20/23 nhưng đánh dấu nhầm ORDERS 09:45 thành PENDING và LEDGER 11:45 thành MISSING, **tổng có thể vẫn trùng** nhưng thực tế sai. Cần đối chiếu theo **source + slot + trạng thái**, không chỉ totals.

## 5. PostgreSQL: tạo timeline dự kiến và phát hiện thiếu/trễ bằng một truy vấn tự chứa

### 5.1. Cấu trúc phép tính

Để giữ nguyên ngữ nghĩa, viết theo chuỗi:

```mermaid
flowchart TD
    A["Source schedule + manifest + fixed as_of"]
    B["Expected slots and due_at"]
    C["Raw receipts with event identity/version"]
    D["Verify identity variants and canonicalize retries"]
    E["LEFT JOIN expected slots to canonical observations"]
    F["Classify PENDING / MISSING / LATE / ON_TIME"]
    G["Aggregate freshness, coverage, lateness and evidence"]
    A --> B
    A --> C
    C --> D
    B --> E
    D --> E
    E --> F --> G
```

Vì `expected_slots` được dựng **độc lập** từ lịch nguồn, một slot không xuất hiện trong raw events **vẫn có hàng trong kết quả đánh giá**. `LEFT JOIN` làm việc này; một query thuần `GROUP BY(received_events)` không thể tự tạo ra rows của slots vắng mặt.

### 5.2. Truy vấn PostgreSQL hoàn chỉnh

Truy vấn sau dùng `generate_series`, `VALUES` và các CTE trong **một SQL statement**, không tạo bảng, không đụng dữ liệu sản xuất. Dùng PostgreSQL có hỗ trợ `TIMESTAMPTZ`/`FILTER`/`DISTINCT ON`.

```sql
WITH
parameters AS (
    SELECT
      TIMESTAMPTZ '2026-12-09 09:00:00+00'
        AS window_start,
      TIMESTAMPTZ '2026-12-09 12:00:00+00'
        AS window_end,
      TIMESTAMPTZ '2026-12-09 12:10:00+00'
        AS as_of,
      INTERVAL '15 minutes' AS slot_interval
),
sources(source_name,grace,freshness_max_age) AS (
    VALUES
      ('ORDERS_API'::text,
       INTERVAL '10 minutes',INTERVAL '30 minutes'),
      ('LEDGER_SYNC'::text,
       INTERVAL '20 minutes',INTERVAL '30 minutes')
),
expected_slots AS (
    SELECT
      s.source_name,
      s.grace,
      s.freshness_max_age,
      g.slot_start,
      g.slot_start+p.slot_interval AS slot_end,
      g.slot_start+p.slot_interval+s.grace AS due_at
    FROM sources AS s
    CROSS JOIN parameters AS p
    CROSS JOIN LATERAL generate_series(
      p.window_start,
      p.window_end-p.slot_interval,
      p.slot_interval
    ) AS g(slot_start)
),
absent_receipts(source_name,slot_start) AS (
    VALUES
      ('ORDERS_API'::text,
       TIMESTAMPTZ '2026-12-09 09:45:00+00'),
      ('ORDERS_API',
       TIMESTAMPTZ '2026-12-09 10:00:00+00'),
      ('LEDGER_SYNC',
       TIMESTAMPTZ '2026-12-09 10:30:00+00'),
      ('LEDGER_SYNC',
       TIMESTAMPTZ '2026-12-09 11:45:00+00')
),
original_events AS (
    SELECT
      e.source_name,
      e.slot_start,
      e.source_name||'|'||
        to_char(e.slot_start AT TIME ZONE 'UTC',
                'YYYYMMDDHH24MI') AS event_id,
      'v1'::text AS event_version,
      e.slot_start+INTERVAL '5 minutes' AS event_ts,
      'synthetic-payload-v1'::text AS payload_signature,
      CASE
        WHEN e.source_name='ORDERS_API'
         AND e.slot_start=
           TIMESTAMPTZ '2026-12-09 11:15:00+00'
          THEN TIMESTAMPTZ '2026-12-09 12:06:00+00'
        WHEN e.source_name='LEDGER_SYNC'
         AND e.slot_start=
           TIMESTAMPTZ '2026-12-09 10:45:00+00'
          THEN TIMESTAMPTZ '2026-12-09 12:00:00+00'
        WHEN e.source_name='ORDERS_API'
          THEN e.slot_end+INTERVAL '3 minutes'
        ELSE e.slot_end+INTERVAL '7 minutes'
      END AS ingested_at
    FROM expected_slots AS e
    WHERE NOT EXISTS (
      SELECT 1
      FROM absent_receipts AS a
      WHERE a.source_name=e.source_name
        AND a.slot_start=e.slot_start
    )
),
raw_receipts AS (
    SELECT
      'original|'||event_id AS receipt_id,
      o.*
    FROM original_events AS o

    UNION ALL

    SELECT
      'retry|'||event_id AS receipt_id,
      o.source_name,
      o.slot_start,
      o.event_id,
      o.event_version,
      o.event_ts,
      o.payload_signature,
      o.ingested_at+
        CASE WHEN o.source_name='ORDERS_API'
             THEN INTERVAL '3 minutes'
             ELSE INTERVAL '4 minutes'
        END AS ingested_at
    FROM original_events AS o
    WHERE (
      o.source_name='ORDERS_API'
      AND o.slot_start=
        TIMESTAMPTZ '2026-12-09 09:30:00+00'
    ) OR (
      o.source_name='LEDGER_SYNC'
      AND o.slot_start=
        TIMESTAMPTZ '2026-12-09 10:45:00+00'
    )
),
visible_receipts AS (
    SELECT r.*
    FROM raw_receipts AS r
    CROSS JOIN parameters AS p
    WHERE r.ingested_at<=p.as_of
),
identity_profile AS (
    SELECT
      source_name,event_id,event_version,
      COUNT(*)::bigint AS physical_receipts,
      COUNT(DISTINCT ROW(
        slot_start,event_ts,payload_signature
      ))::bigint AS payload_variants
    FROM visible_receipts
    GROUP BY source_name,event_id,event_version
),
canonical AS (
    SELECT DISTINCT ON (
      r.source_name,r.event_id,r.event_version
    )
      r.*
    FROM visible_receipts AS r
    JOIN identity_profile AS i
      ON i.source_name=r.source_name
     AND i.event_id=r.event_id
     AND i.event_version=r.event_version
    WHERE i.payload_variants=1
    ORDER BY
      r.source_name,r.event_id,r.event_version,
      r.ingested_at,r.receipt_id
),
slot_evaluations AS (
    SELECT
      e.source_name,e.slot_start,e.slot_end,
      e.due_at,e.grace,e.freshness_max_age,
      c.event_id,c.event_ts,c.ingested_at,
      CASE
        WHEN e.due_at>p.as_of
          THEN 'PENDING_NOT_DUE'
        WHEN c.event_id IS NULL
          THEN 'MISSING_DUE'
        WHEN c.ingested_at>e.due_at
          THEN 'OBSERVED_LATE'
        ELSE 'OBSERVED_ON_TIME'
      END AS slot_state
    FROM expected_slots AS e
    CROSS JOIN parameters AS p
    LEFT JOIN canonical AS c
      ON c.source_name=e.source_name
     AND c.slot_start=e.slot_start
),
source_metrics AS (
    SELECT
      source_name,
      COUNT(*)::bigint AS expected_slots_n,
      COUNT(*) FILTER (
        WHERE slot_state<>'PENDING_NOT_DUE'
      )::bigint AS due_slots_n,
      COUNT(*) FILTER (
        WHERE slot_state='PENDING_NOT_DUE'
      )::bigint AS pending_n,
      COUNT(*) FILTER (
        WHERE slot_state='MISSING_DUE'
      )::bigint AS missing_due_n,
      COUNT(*) FILTER (
        WHERE slot_state='OBSERVED_ON_TIME'
      )::bigint AS on_time_n,
      COUNT(*) FILTER (
        WHERE slot_state='OBSERVED_LATE'
      )::bigint AS late_n,
      MAX(event_ts) AS latest_event_ts,
      MAX(ingested_at) AS latest_canonical_ingested_at,
      MAX(ingested_at-due_at) FILTER (
        WHERE slot_state='OBSERVED_LATE'
      ) AS maximum_lateness
    FROM slot_evaluations
    GROUP BY source_name
),
raw_metrics AS (
    SELECT
      source_name,
      COUNT(*)::bigint AS raw_receipts_n,
      MAX(ingested_at) AS latest_raw_ingested_at
    FROM visible_receipts
    GROUP BY source_name
),
identity_metrics AS (
    SELECT
      source_name,
      COALESCE(SUM(physical_receipts-1)
        FILTER (WHERE payload_variants=1),
        0::numeric) AS verified_retry_surplus,
      COUNT(*) FILTER (
        WHERE payload_variants>1
      )::bigint AS identity_conflicts
    FROM identity_profile
    GROUP BY source_name
)
SELECT
    m.source_name,
    m.expected_slots_n,
    m.due_slots_n,
    m.pending_n,
    (m.on_time_n+m.late_n) AS observed_due_n,
    m.missing_due_n,
    m.on_time_n,m.late_n,
    r.raw_receipts_n,i.verified_retry_surplus,
    i.identity_conflicts,
    ROUND(
      100.0*(m.on_time_n+m.late_n)::numeric
      /NULLIF(m.due_slots_n,0),
      2
    ) AS due_coverage_pct,
    m.latest_event_ts,
    p.as_of-m.latest_event_ts AS event_age,
    m.latest_canonical_ingested_at,
    p.as_of-m.latest_canonical_ingested_at
      AS canonical_ingestion_age,
    r.latest_raw_ingested_at,
    p.as_of-r.latest_raw_ingested_at
      AS raw_ingestion_age,
    m.maximum_lateness,
    CASE
      WHEN i.identity_conflicts>0
        THEN 'NOT_EVALUATED_IDENTITY_CONFLICT'
      WHEN m.latest_event_ts IS NULL
        THEN 'NOT_EVALUATED_NO_VALID_EVENT'
      WHEN m.latest_event_ts>p.as_of
        THEN 'INVALID_FUTURE_EVENT'
      WHEN p.as_of-m.latest_event_ts
           >s.freshness_max_age
        THEN 'STALE_EVENT_TIME'
      ELSE 'FRESH_EVENT_TIME'
    END AS event_freshness_state
FROM source_metrics AS m
JOIN sources AS s USING(source_name)
JOIN raw_metrics AS r USING(source_name)
JOIN identity_metrics AS i USING(source_name)
CROSS JOIN parameters AS p
ORDER BY m.source_name;
```

### 5.3. Giải thích những chỗ dễ làm sai

**`generate_series` tạo timeline expected:** vì có 12 slots mỗi nguồn, tổng24 rows được lập dù bốn slot chưa có receipt. Trong fixture, ba trong bốn slot vắng là **MISSING_DUE**, một là **PENDING_NOT_DUE**.

**`absent_receipts` là dữ liệu giả dựng observation, không phải expected manifest:** nó cố ý xóa bốn source/slot combinations khỏi receipts. Production phải lấy receipts từ raw input thật và expected từ manifest riêng.

**`identity_profile` không gộp vội:** tập retry có cùng `event_id/version` và payload, nhưng ingestion time khác nên **không** đưa `ingested_at` vào payload-equivalence key. `DISTINCT ON` chọn receipt đến đầu tiên; nếu identity có payload conflict, phải báo riêng và giữ evidence. Ví dụ production cần quyền truy cập, raw payload digest và schema version đáng tin, không chỉ một chuỗi `synthetic-payload-v1`.

**`slot_evaluations` dùng LEFT JOIN:** mất một source slot không biến mất khỏi output. Trình tự CASE ưu tiên PENDING khi chưa đến hạn; trong fixture chưa có observation early cho slot pending. Ở hệ thống thật nên hỗ trợ thêm `OBSERVED_NOT_DUE` khi event đã đến trước deadline, không nhầm với missing.

**`FILTER` phân biệt đủ các loại:** nếu chỉ tính `COUNT(*) WHERE ingested_at<=due_at` sẽ loại late events khỏi coverage, sai. Nếu chỉ đếm `MAX(ingested_at)` sẽ che gaps và retry mask.

**Số phút của `event_age` là interval chính xác trên UTC instants:** không lấy ngày hiện tại của máy thực thi để thay `as_of` cố định. Với live monitoring, tính một `as_of` tại đầu run và lưu nó cùng snapshot.

### 5.4. Expected output theo từng nguồn

| Cột | LEDGER_SYNC | ORDERS_API |
|---|---:|---:|
| `expected_slots_n` | 12 | 12 |
| `due_slots_n` | 11 | 12 |
| `pending_n` | 1 | 0 |
| `observed_due_n` | 10 | 10 |
| `missing_due_n` | 1 | 2 |
| `on_time_n` | 9 | 9 |
| `late_n` | 1 | 1 |
| `raw_receipts_n` | 11 | 11 |
| `verified_retry_surplus` | 1 | 1 |
| `identity_conflicts` | 0 | 0 |
| `due_coverage_pct` | ~90,91% | ~83,33% |
| `latest_event_ts` | 11:35 UTC | 11:50 UTC |
| `event_age` | **35 phút** | **20 phút** |
| `canonical_ingestion_age` | **10 phút** | **4 phút** |
| `raw_ingestion_age` | **6 phút** | **4 phút** |
| `maximum_lateness` | **40 phút** | **26 phút** |
| `event_freshness_state` | **STALE_EVENT_TIME** | **FRESH_EVENT_TIME** |

Truy vấn trả hai rows theo `source_name` (LEDGER đứng trước ORDERS khi sắp xếp alphabetically). Một số database clients có thể hiển thị `interval` dưới dạng `00:35:00`/`00:20:00`.

**Về coverage:** làm tròn **sau phép chia**, không làm tròn từng phần trước khi gộp. Công thức trong truy vấn:

```sql
ROUND(
  100.0*(m.on_time_n+m.late_n)::numeric
  /NULLIF(m.due_slots_n,0),
  2
) AS due_coverage_pct
```

Với fixture, `100×10/11` được làm tròn thành **90,91%** và `100×10/12` thành **83,33%**. Nếu `due_slots_n=0`, `NULLIF` trả NULL rate thay vì chia0; policy phải ghi rõ `NOT_APPLICABLE` khi nguồn có expected-zero đã được chứng minh, hoặc `UNKNOWN_EXPECTED` khi chưa có manifest.

### 5.5. Tự kiểm tra conservation invariants

Một DQ evaluator nên assert trên từng nguồn:

```text
expected_slots_n
  = pending_n + observed_due_n + missing_due_n

due_slots_n
  = observed_due_n + missing_due_n

observed_due_n
  = on_time_n + late_n

raw_receipts_n
  = canonical_events_n + verified_retry_surplus
    (chỉ khi không có invalid/conflicted/unexpected receipts)
```

Nếu các phép cộng không khớp, **không tiếp tục publish một chỉ số freshness xanh**; mở evaluator/identity-contract incident. Với dữ liệu thật phải tách cả **unexpected events, duplicate event versions, pending observations và quarantined payloads** khỏi các invariants đơn giản của fixture.

## 6. SQL tìm gap liên tiếp, evidence theo slot và cảnh báo theo độ dài

### 6.1. Tại sao phải nhóm MISSING_DUE thành runs?

Một pipeline có thể thiếu 10 slots nhưng có hai mẫu rất khác nhau:

- 10 slots thiếu rải rác trong cả ngày.
- 10 slots thiếu liên tiếp, tạo một outage dài 150 phút.

Tổng `missing_due_n=10` giống nhau, nhưng **nguyên nhân, impact và mức độ ưu tiên** có thể khác. DQ monitoring nên giữ **cả count và từng khoảng liên tục**, cùng những trường cần cho RCA:

```text
source_name
tenant_scope
calendar/schedule_version
gap_start, gap_end_exclusive, gap_duration
missing_slot_count, first_due_at, last_due_at
as_of, source_snapshot, expected_manifest
affected partitions/consumer datasets
incident_id, ownership, investigation state
```

### 6.2. Phương pháp islands-and-gaps bằng `ROW_NUMBER`

Lấy **kết quả MISSING_DUE** (không chứa PENDING) của fixture làm input. Truy vấn sau tự chứa chỉ làm nhiệm vụ **gom các missing slots đã được xác định trước**; mục 5 đã chỉ cách xác định missing từ expected grid và canonical receipts:

```sql
WITH
missing_due(source_name,slot_start) AS (
    VALUES
      ('ORDERS_API'::text,
       TIMESTAMPTZ '2026-12-09 09:45:00+00'),
      ('ORDERS_API',
       TIMESTAMPTZ '2026-12-09 10:00:00+00'),
      ('LEDGER_SYNC',
       TIMESTAMPTZ '2026-12-09 10:30:00+00')
),
numbered AS (
    SELECT
      source_name,slot_start,
      ROW_NUMBER() OVER (
        PARTITION BY source_name
        ORDER BY slot_start
      ) AS sequence_n
    FROM missing_due
),
island_keys AS (
    SELECT
      source_name,slot_start,
      slot_start
        -sequence_n*INTERVAL '15 minutes'
        AS island_key
    FROM numbered
)
SELECT
    source_name,
    MIN(slot_start) AS gap_start,
    MAX(slot_start)+INTERVAL '15 minutes'
        AS gap_end_exclusive,
    COUNT(*)::bigint AS gap_slots,
    COUNT(*)*INTERVAL '15 minutes'
        AS gap_duration
FROM island_keys
GROUP BY source_name,island_key
ORDER BY source_name,gap_start;
```

Expected output:

| Source | Gap start | Gap end exclusive | Gap slots | Duration |
|---|---|---|---:|---|
| LEDGER_SYNC | 10:30 | 10:45 | 1 | **15 phút** |
| ORDERS_API | 09:45 | 10:15 | 2 | **30 phút** |

Vì hai missing slots orders `09:45` và `10:00` cách nhau đúng15 phút, biểu thức `slot_start − sequence_n×15min` giống nhau trong một run. Khi có một khoảng cách lớn hơn15 phút, island key đổi, tạo gap run mới.

**Điều kiện:** kỹ thuật này dùng **fixed 15-minute interval và one expected row per slot**. Nếu nguồn có lịch thay đổi, ngày nghỉ, lịch không đều hoặc slot duration khác nhau, phải so theo **thứ tự các expected slots thực** thay vì cố nhân `ROW_NUMBER` với15 phút.

### 6.3. Phương pháp `LAG` và running SUM

Với lịch cố định, có thể kiểm adjacency trực tiếp bằng `LAG`:

```sql
WITH
missing_due(source_name,slot_start) AS (
    VALUES
      ('ORDERS_API'::text,
       TIMESTAMPTZ '2026-12-09 09:45:00+00'),
      ('ORDERS_API',
       TIMESTAMPTZ '2026-12-09 10:00:00+00'),
      ('LEDGER_SYNC',
       TIMESTAMPTZ '2026-12-09 10:30:00+00')
),
ordered AS (
    SELECT
      source_name,slot_start,
      LAG(slot_start) OVER (
        PARTITION BY source_name
        ORDER BY slot_start
      ) AS previous_missing_start
    FROM missing_due
),
marked AS (
    SELECT *,
      CASE
        WHEN previous_missing_start IS NULL
          OR slot_start<>previous_missing_start
                         +INTERVAL '15 minutes'
        THEN 1 ELSE 0
      END AS begins_new_gap
    FROM ordered
),
islands AS (
    SELECT
      source_name,slot_start,
      SUM(begins_new_gap) OVER (
        PARTITION BY source_name
        ORDER BY slot_start
        ROWS BETWEEN UNBOUNDED PRECEDING
                 AND CURRENT ROW
      ) AS gap_id
    FROM marked
)
SELECT
    source_name,
    MIN(slot_start) AS gap_start,
    MAX(slot_start)+INTERVAL '15 minutes'
      AS gap_end_exclusive,
    COUNT(*)::bigint AS missing_slots_n
FROM islands
GROUP BY source_name,gap_id
ORDER BY source_name,gap_start;
```

Kết quả gap start/end/count giống mục 6.2. Ưu điểm của phương pháp `LAG` là dễ thêm logic khác về adjacency. Nhưng khi timetable có planned breaks, vẫn phải **so adjacency theo expected calendar** — hai slots có timestamp cách nhau30 phút đôi khi vẫn có thể **liền nhau về các expected slots** nếu lịch bỏ một slot hợp lệ.

### 6.4. Missing ở đầu và cuối window

Nếu missing xuất hiện ở slot đầu window, run bắt đầu bằng `window_start`. Nếu một slot cuối chưa đến hạn, nó là **PENDING**, không kéo dài gap run hiện tại. Ví dụ:

```text
expected slots: 11:00,11:15,11:30,11:45
as_of=12:10
grace=20 minutes
observed: 11:00,11:15,11:30
not observed: 11:45
due for 11:45: 12:20

missing_due_n=0
pending_n=1
gap_runs=0
```

Với một source khác có grace10, cùng slot 11:45 đến hạn đúng12:10; nếu không có observation, nó chuyển sang **MISSING_DUE** tại as-of12:10. Vì vậy kết quả phụ thuộc **source contract**, không chỉ một `WHERE slot_start<=as_of`.

### 6.5. Evidence per-slot thay vì chỉ COUNT

Để điều tra, lưu một row cho mỗi expected source/slot:

```text
evaluation_run_id
source_name,tenant_id,slot_start,slot_end,due_at
expected_manifest_ref,source_snapshot_id
observed_event_id,event_version,event_ts
original_ingested_at,canonical_ingested_at
slot_state: OBSERVED_ON_TIME | OBSERVED_LATE
          | MISSING_DUE | PENDING_NOT_DUE
late_by_seconds (when LATE)
identity_conflict_n,verified_retry_n
reason_code,evidence_ref
```

Không lưu raw PII hoặc payload không cần thiết trong các row trạng thái. Với bản ghi lỗi, dùng link đến evidence store có quyền truy cập. **Một gap record là một phát hiện thời gian**, không phải cùng loại với violation trên một order cụ thể.

### 6.6. Quyết định alert theo độ dài, số lượng và impact

Một policy ví dụ:

```text
MISSING_DUE count > 0             → warning
any contiguous gap >= 30 minutes → high-severity incident
critical source event age > 30m   → stale-source alert
any late canonical event         → lateness metric / reason code
source expected manifest unknown → NOT_EVALUATED + independent alert
```

Trong fixture, ORDERS kích hoạt cảnh báo high severity vì **gap 30 phút**, dù event freshness20 phút nằm dưới ngưỡng. LEDGER kích hoạt **stale-source** vì event age35 phút, và có một gap15 phút. Đây là **ngưỡng giáo dục**, không khẳng định đúng cho mọi ngành hoặc hệ thống.

### 6.7. Gap xuất hiện rồi được backfill

Giả sử lúc12:10, ORDERS 09:45 đang `MISSING_DUE`. Lúc13:00 producer gửi backfill original event của slot này; audit phải giữ:

```text
run R1 as_of12:10:
  ORDERS 09:45 = MISSING_DUE

run R2 as_of13:05:
  ORDERS 09:45 = OBSERVED_LATE
  ingested_at=13:00, due_at=10:10
  late_by=2 hours 50 minutes
```

Đây là **biến thể độc lập**, không làm thay đổi golden snapshot R1. Nên có stable finding ID và lifecycle `OPEN→RECOVERED_WITH_LATE_BACKFILL`; không xóa finding cũ hoặc sửa `ingested_at` thành trước deadline để làm metrics đẹp.

## 7. Từ ví dụ SQL tới hệ thống thật: schema, indexes, snapshot và contract

### 7.1. Phân tách registry schedule và raw receipts

Một schema tham khảo trong PostgreSQL:

```sql
-- Minh họa DDL. KHÔNG thực thi trong quá trình soạn bài.
CREATE TABLE dq_source_schedule (
    schedule_id text PRIMARY KEY,
    source_name text NOT NULL,
    tenant_scope text NOT NULL,
    effective_from timestamptz NOT NULL,
    effective_to timestamptz,
    slot_interval interval NOT NULL,
    arrival_grace interval NOT NULL,
    event_freshness_limit interval NOT NULL,
    schedule_timezone text NOT NULL,
    schedule_version text NOT NULL,
    expected_manifest_ref text NOT NULL,
    CHECK (
      effective_to IS NULL OR effective_to>effective_from
    )
);

CREATE TABLE dq_raw_receipts (
    receipt_id text PRIMARY KEY,
    source_name text NOT NULL,
    tenant_id text NOT NULL,
    event_id text NOT NULL,
    event_version text NOT NULL,
    event_ts timestamptz,
    slot_start timestamptz,
    ingested_at timestamptz NOT NULL,
    payload_digest text NOT NULL,
    source_snapshot_id text NOT NULL
);

CREATE TABLE dq_slot_evaluations (
    evaluation_run_id text NOT NULL,
    source_name text NOT NULL,
    tenant_id text NOT NULL,
    slot_start timestamptz NOT NULL,
    slot_end timestamptz NOT NULL,
    due_at timestamptz NOT NULL,
    as_of timestamptz NOT NULL,
    slot_state text NOT NULL,
    observed_event_id text,
    first_ingested_at timestamptz,
    event_ts timestamptz,
    evidence_ref text,
    PRIMARY KEY (
      evaluation_run_id,source_name,tenant_id,slot_start
    )
);
```

Đây là **khung mô hình**, chưa tự bảo đảm tất cả invariants, foreign keys, row-level security, no-overlapping schedule versions hoặc immutable audit. Production cần:

- Enum/check hợp lệ cho source state, grace và slot interval.
- Authority/authentication của schedule và source manifest.
- Phân quyền đa tenant, retention và evidence ACL.
- Uniqueness/identity policy theo `source+tenant+event_id+version`.
- CDC revisions, source transaction snapshot và idempotent retries.
- Effective schedule versions không chồng lấn cùng source/tenant.
- Alert/outbox idempotency và audit diễn tiến của findings.

### 7.2. Index và partition phù hợp truy vấn

Các pattern thường gặp:

```sql
-- Index candidate cho truy vấn theo source/tenant/slot/cutoff.
CREATE INDEX dq_raw_receipts_scope_slot_idx
ON dq_raw_receipts(
    source_name,tenant_id,slot_start,ingested_at
);

-- Index candidate cho đối soát event identity/version.
CREATE INDEX dq_raw_receipts_identity_idx
ON dq_raw_receipts(
    source_name,tenant_id,event_id,event_version
);

-- Index candidate cho truy vấn timeline đã chấm.
CREATE INDEX dq_slot_eval_scope_time_idx
ON dq_slot_evaluations(
    source_name,tenant_id,slot_start,as_of
);
```

Chỉ tạo trên cơ sở query-plan/benchmark; indexes tăng write/maintenance cost. Với partitioned event tables, partition key nên khớp access patterns và late-arrival/revision semantics; nếu partition theo **ingestion day**, một event business day trước đến hôm sau sẽ nằm trong partition khác. Khi query theo event time, đừng prune ingestion-day partitions quá chặt rồi bỏ late events.

### 7.3. SARGable time predicates

Nếu `event_ts` lưu `timestamptz` và kiểm một khoảng UTC:

```sql
SELECT COUNT(*)
FROM dq_raw_receipts
WHERE event_ts >= TIMESTAMPTZ '2026-12-09 09:00:00+00'
  AND event_ts <  TIMESTAMPTZ '2026-12-09 12:00:00+00'
  AND source_name='ORDERS_API';
```

Nhiều hệ thống có thể tận dụng index/range pruning tốt hơn khi không bao `DATE(event_ts)` hoặc các hàm tùy ý quanh cột lọc. Nhưng optimizer/connector có thể rewrite một số hàm; cần **`EXPLAIN (ANALYZE, BUFFERS)`** trên dữ liệu/plan thực, không tự khẳng định plan đã pushdown.

Quan trọng hơn tốc độ: **khoảng theo event-time** phải có đủ các late receipts nằm trong snapshot ingest. Một query chỉ đọc `WHERE ingested_at BETWEEN window_start AND window_end` có thể đánh rơi events thuộc window nhưng đến sau window_end.

### 7.4. Snapshot và tính tái lập

Không chạy expected-grid generation lúc12:10 rồi query observations lúc12:15 mà vẫn gọi đó là **một snapshot as-of12:10**. Dữ liệu có thể đã thay đổi; đến khi gộp, `missing_due_n` không còn đúng với một thời điểm nào.

Tối thiểu:

1. Cố định `as_of` ở đầu evaluation run.
2. Dùng một transaction snapshot thích hợp (ví dụ `REPEATABLE READ` khi đọc nhiều câu truy vấn từ cùng PostgreSQL database) hoặc data lake snapshot ID.
3. Định nghĩa visibility: receipts `ingested_at<=as_of` **và đã commit/được snapshot xác nhận**, không chỉ timestamp tự khai.
4. Khóa schedule version/reference manifest/canonicalization trong run.
5. Ghi `evaluated_at` (lúc engine chạy) tách với `as_of` (lúc dữ liệu được diễn giải).

Một `ingested_at` nằm trước `as_of` **không tự chứng minh** transaction đã commit trước as-of: source có thể backfill timestamp hoặc commit muộn. Muốn tái dựng lịch sử chuẩn, cần **bitemporal/commit metadata**, MVCC snapshot hoặc immutable ledger theo ingestion commit. Với synthetic fixture mọi receipt đều được giả định visible đúng as-of.

### 7.5. Reference và trạng thái evaluator

Quality pipeline có thể không thể đánh giá slot vì reference unavailable hoặc rule job lỗi, dù source event có mặt. Hãy tách:

```text
source_presence_state
slot_delivery_state
rule_evaluation_state
rule_quality_outcome
```

Ví dụ:

```text
slot_delivery_state = OBSERVED_ON_TIME
rule_evaluation_state = NOT_EVALUATED_REFERENCE_UNAVAILABLE
rule_quality_outcome = UNKNOWN
```

Không tự gán `PASS` chỉ vì source đã có row. Ngược lại, nếu source có schedule nhưng không có checkpoint, không thể kiểm các trường bên trong record không tồn tại; phải có **MISSING_SOURCE_CHECKPOINT** và các phụ thuộc `NOT_EVALUATED` theo chính sách.

### 7.6. Chống nhân đôi khi một slot có nhiều event

Với model cần ít nhất một heartbeat, nhiều heartbeat hợp lệ trong một slot không đồng nghĩa nhiều expected slots. Có thể viết:

```sql
SELECT
  source_name,tenant_id,slot_start,
  COUNT(DISTINCT event_id) AS canonical_events,
  MIN(ingested_at) AS first_ingested_at,
  MAX(event_ts) AS newest_event_ts
FROM dq_raw_receipts
WHERE source_snapshot_id=:snapshot_id
GROUP BY source_name,tenant_id,slot_start;
```

Tuy nhiên ví dụ trên **chưa dedupe event version, chưa phát hiện payload conflict và chưa kiểm cutoff**; không copy làm final evidence. Phải canonicalize trước, áp source schedule/identity contract và báo unexpected extra events rõ ràng.

### 7.7. Bảo mật và quản trị dữ liệu timeline

Metadata `source_name,tenant_id,event_id,ingested_at` có thể tiết lộ lưu lượng, outage hoặc hành vi của khách hàng. Production cần:

- Row-level security/tenant scoping **trước** khi đưa raw receipts qua network.
- Audit quyền đọc error evidence, không đưa raw payload/PII vào pager.
- Hạn chế `EXPLAIN` hoặc logs chứa constants/timestamp/token nhạy cảm.
- Tránh cross-tenant comparison khi không có quyền và business purpose.
- Retain hợp lý theo incident/audit/privacy policies; exception/maintenance approval có chữ ký và thời hạn.

**Dữ liệu giám sát chất lượng cũng phải có chất lượng và kiểm soát truy cập.** Một slot status thiếu schedule version hoặc sai tenant có thể khiến đội vận hành kết luận nhầm nguồn gặp sự cố.

## 8. Java 17: cùng timeline, cùng oracle, không phụ thuộc database

### 8.1. Vì sao vẫn cần Java khi SQL đã tính được?

SQL thường hiệu quả để tạo expected grid, anti-join và aggregate gần dữ liệu. Java có thể bổ sung:

- Canonicalization, phân loại schema/identity và domain-specific validations với rule version.
- Thực thi unit tests **không cần dữ liệu production**.
- Kiểm độc lập **per-slot classification** đối với SQL.
- Lưu structured DQ evidence, quyết định release và phối hợp retries/replay.

**Không** cho Java tự dùng giờ hiện tại của máy khi so oracle: fixture phải đóng băng `as_of`, lịch nguồn, timezone, cutoff và data snapshot. Chương trình dưới đây không truy cập mạng, file ngoài hay database; nó **mô phỏng** 22 receipts.

### 8.2. Java tự chứa: `TimelineQualityDemo.java`

Mã dùng **JDK 17**, `Instant`/`Duration` để tránh lỗi string time và múi giờ. `State` khác với business data quality verdict; một source slot có thể observed nhưng rule trường dữ liệu bên trong vẫn FAIL hoặc NOT_EVALUATED.

```java
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class TimelineQualityDemo {
    private static final Instant START =
        Instant.parse("2026-12-09T09:00:00Z");
    private static final Instant AS_OF =
        Instant.parse("2026-12-09T12:10:00Z");
    private static final Duration STEP = Duration.ofMinutes(15);
    private static final Duration FRESHNESS_LIMIT =
        Duration.ofMinutes(30);
    private static final DateTimeFormatter EVENT_ID_TIME =
        DateTimeFormatter.ofPattern(
            "yyyyMMddHHmm",Locale.ROOT
        ).withZone(ZoneOffset.UTC);

    enum State {
        OBSERVED_ON_TIME,
        OBSERVED_LATE,
        MISSING_DUE,
        PENDING_NOT_DUE
    }

    record SourceSpec(
        String name,int graceMinutes,int normalDelayMinutes
    ) {}

    record SlotKey(String source,Instant slotStart) {}

    record SourceEvent(
        SlotKey slot,
        String eventId,
        String eventVersion,
        Instant eventTs,
        String payloadSignature
    ) {}

    record Receipt(
        String receiptId,
        SourceEvent event,
        Instant ingestedAt
    ) {}

    record Canonical(
        Map<SlotKey,Receipt> bySlot,
        int exactRedeliveries
    ) {}

    record Gap(
        String source,Instant start,Instant endExclusive,
        int missingSlots
    ) {}

    record Summary(
        String source,
        int expectedN,int dueN,int pendingN,
        int observedDueN,int missingDueN,
        int onTimeN,int lateN,
        int physicalN,int canonicalN,int retriesN,
        Duration eventAge,
        Duration canonicalIngestionAge,
        Duration rawIngestionAge,
        Duration maxLateBeyondDue,
        String freshnessState
    ) {}

    record Result(
        Map<SlotKey,State> states,
        Map<String,Summary> sourceSummaries,
        List<Gap> gaps,
        int physicalReceipts,
        int canonicalEvents,
        int exactRedeliveries
    ) {}

    private static final List<SourceSpec> SOURCES =
        List.of(
            new SourceSpec("ORDERS_API",10,3),
            new SourceSpec("LEDGER_SYNC",20,7)
        );

    // Một helper chỉ đọc các thời điểm UTC của fixture.
    static Instant at(String hhmm) {
        return Instant.parse(
            "2026-12-09T"+hhmm+":00Z");
    }

    static SlotKey key(String source,String hhmm) {
        return new SlotKey(source,at(hhmm));
    }

    // Đây là DATA INPUT mô phỏng, không là expected oracle.
    private static final Set<SlotKey> ABSENT_INPUT =
        Set.of(
            key("ORDERS_API","09:45"),
            key("ORDERS_API","10:00"),
            key("LEDGER_SYNC","10:30"),
            key("LEDGER_SYNC","11:45")
        );

    private TimelineQualityDemo() {}

    static List<Receipt> syntheticReceipts() {
        List<Receipt> raw = new ArrayList<>();
        for (SourceSpec spec : SOURCES) {
            for (int i=0;i<12;i++) {
                Instant start=START.plus(STEP.multipliedBy(i));
                SlotKey slot=new SlotKey(spec.name(),start);
                if (ABSENT_INPUT.contains(slot)) continue;

                String id=spec.name()+"|"+
                    EVENT_ID_TIME.format(start);
                SourceEvent event=new SourceEvent(
                    slot,id,"v1",
                    start.plus(Duration.ofMinutes(5)),
                    "synthetic-payload-v1");
                Instant ingestedAt=
                    start.plus(STEP).plus(
                        Duration.ofMinutes(
                            spec.normalDelayMinutes()));

                if (slot.equals(
                        key("ORDERS_API","11:15"))) {
                    ingestedAt=at("12:06");
                }
                if (slot.equals(
                        key("LEDGER_SYNC","10:45"))) {
                    ingestedAt=at("12:00");
                }

                raw.add(new Receipt(
                    "original|"+id,event,ingestedAt));

                if (slot.equals(
                        key("ORDERS_API","09:30"))) {
                    raw.add(new Receipt(
                        "retry|"+id,event,
                        ingestedAt.plus(
                            Duration.ofMinutes(3))));
                }
                if (slot.equals(
                        key("LEDGER_SYNC","10:45"))) {
                    raw.add(new Receipt(
                        "retry|"+id,event,
                        ingestedAt.plus(
                            Duration.ofMinutes(4))));
                }
            }
        }
        return List.copyOf(raw);
    }

    static Canonical canonicalize(
        List<Receipt> physicalReceipts
    ) {
        Map<String,Receipt> byIdentity=new HashMap<>();
        Set<String> seenReceiptIds=new HashSet<>();
        int retries=0;

        for (Receipt r : physicalReceipts) {
            Objects.requireNonNull(r);
            Objects.requireNonNull(r.event());
            Objects.requireNonNull(r.ingestedAt());
            if (r.ingestedAt().isAfter(AS_OF)) {
                continue; // Không visible trong snapshot này.
            }
            if (!seenReceiptIds.add(r.receiptId())) {
                throw new IllegalStateException(
                    "DUPLICATE_RECEIPT_ID");
            }
            SourceEvent e=r.event();
            if (e.eventTs()==null ||
                e.eventTs().isAfter(AS_OF)) {
                throw new IllegalStateException(
                    "INVALID_FUTURE_OR_NULL_EVENT_TS");
            }
            Instant end=e.slot().slotStart().plus(STEP);
            if (e.eventTs().isBefore(
                    e.slot().slotStart()) ||
                !e.eventTs().isBefore(end)) {
                throw new IllegalStateException(
                    "EVENT_OUTSIDE_DECLARED_SLOT");
            }

            String identity=e.slot().source()+"|"+
                e.eventId()+"|"+e.eventVersion();
            Receipt first=byIdentity.putIfAbsent(
                identity,r);
            if (first!=null) {
                if (!first.event().equals(e)) {
                    throw new IllegalStateException(
                        "IDENTITY_PAYLOAD_CONFLICT: "+
                        identity);
                }
                retries++;
                if (r.ingestedAt().isBefore(
                        first.ingestedAt())) {
                    byIdentity.put(identity,r);
                }
            }
        }

        Map<SlotKey,Receipt> bySlot=new HashMap<>();
        for (Receipt r : byIdentity.values()) {
            if (bySlot.putIfAbsent(
                    r.event().slot(),r)!=null) {
                throw new IllegalStateException(
                    "TWO_EVENTS_FOR_ONE_EXPECTED_SLOT");
            }
        }
        return new Canonical(
            Map.copyOf(bySlot),retries);
    }

    static Duration ageOrNull(Instant latest) {
        return latest==null
            ? null : Duration.between(latest,AS_OF);
    }

    static Instant later(Instant left,Instant right) {
        if (right==null) return left;
        if (left==null || right.isAfter(left)) return right;
        return left;
    }

    static Result evaluate(List<Receipt> receipts) {
        Canonical canonical=canonicalize(receipts);
        Map<SlotKey,State> states=new HashMap<>();
        Map<String,Summary> summary=new HashMap<>();
        List<Gap> gaps=new ArrayList<>();

        for (SourceSpec spec : SOURCES) {
            int due=0,pending=0,missing=0,onTime=0,late=0;
            int physical=0,canonicalN=0;
            Instant latestEvent=null;
            Instant latestCanonicalIngest=null;
            Instant latestRawIngest=null;
            Duration maxLateness=Duration.ZERO;
            List<Instant> missingStarts=new ArrayList<>();

            for (Receipt r : receipts) {
                if (r.event().slot().source().equals(
                        spec.name()) &&
                    !r.ingestedAt().isAfter(AS_OF)) {
                    physical++;
                    latestRawIngest=later(
                        latestRawIngest,r.ingestedAt());
                }
            }

            for (int i=0;i<12;i++) {
                Instant start=START.plus(
                    STEP.multipliedBy(i));
                SlotKey slot=new SlotKey(spec.name(),start);
                Instant dueAt=start.plus(STEP).plus(
                    Duration.ofMinutes(spec.graceMinutes()));
                Receipt r=canonical.bySlot().get(slot);

                if (r!=null) {
                    canonicalN++;
                    latestEvent=later(latestEvent,
                        r.event().eventTs());
                    latestCanonicalIngest=later(
                        latestCanonicalIngest,r.ingestedAt());
                }

                State state;
                if (dueAt.isAfter(AS_OF)) {
                    state=State.PENDING_NOT_DUE;
                    pending++;
                } else {
                    due++;
                    if (r==null) {
                        state=State.MISSING_DUE;
                        missing++;
                        missingStarts.add(start);
                    } else if (r.ingestedAt().isAfter(dueAt)) {
                        state=State.OBSERVED_LATE;
                        late++;
                        Duration delay=Duration.between(
                            dueAt,r.ingestedAt());
                        if (delay.compareTo(maxLateness)>0) {
                            maxLateness=delay;
                        }
                    } else {
                        state=State.OBSERVED_ON_TIME;
                        onTime++;
                    }
                }
                states.put(slot,state);
            }

            // Group contiguous missing slots.
            missingStarts.sort(
                Comparator.naturalOrder());
            Instant gapStart=null,last=null;
            int slots=0;
            for (Instant start : missingStarts) {
                if (gapStart==null) {
                    gapStart=start;slots=1;
                } else if (start.equals(last.plus(STEP))) {
                    slots++;
                } else {
                    gaps.add(new Gap(
                        spec.name(),gapStart,
                        last.plus(STEP),slots));
                    gapStart=start;slots=1;
                }
                last=start;
            }
            if (gapStart!=null) {
                gaps.add(new Gap(
                    spec.name(),gapStart,
                    last.plus(STEP),slots));
            }

            Duration eventAge=ageOrNull(latestEvent);
            String freshness;
            if (eventAge==null) {
                freshness="NOT_EVALUATED_NO_VALID_EVENT";
            } else if (eventAge.isNegative()) {
                freshness="INVALID_FUTURE_EVENT";
            } else if (eventAge.compareTo(
                    FRESHNESS_LIMIT)>0) {
                freshness="STALE_EVENT_TIME";
            } else {
                freshness="FRESH_EVENT_TIME";
            }

            summary.put(spec.name(),new Summary(
                spec.name(),12,due,pending,
                onTime+late,missing,onTime,late,
                physical,canonicalN,physical-canonicalN,
                eventAge,ageOrNull(latestCanonicalIngest),
                ageOrNull(latestRawIngest),
                maxLateness,freshness));
        }

        return new Result(
            Map.copyOf(states),
            Map.copyOf(summary),
            List.copyOf(gaps),
            receipts.size(),
            canonical.bySlot().size(),
            canonical.exactRedeliveries());
    }

    static void require(boolean condition,String reason) {
        if (!condition) {
            throw new IllegalStateException(reason);
        }
    }

    // Oracle ghi RIÊNG trạng thái từng slot, không lấy
    // status thực tế của evaluate() làm expected.
    static void checkPerSlotOracle(Result result) {
        Map<String,List<State>> expected=Map.of(
            "ORDERS_API",List.of(
                State.OBSERVED_ON_TIME, // 09:00
                State.OBSERVED_ON_TIME, // 09:15
                State.OBSERVED_ON_TIME, // 09:30
                State.MISSING_DUE,      // 09:45
                State.MISSING_DUE,      // 10:00
                State.OBSERVED_ON_TIME, // 10:15
                State.OBSERVED_ON_TIME, // 10:30
                State.OBSERVED_ON_TIME, // 10:45
                State.OBSERVED_ON_TIME, // 11:00
                State.OBSERVED_LATE,    // 11:15
                State.OBSERVED_ON_TIME, // 11:30
                State.OBSERVED_ON_TIME  // 11:45
            ),
            "LEDGER_SYNC",List.of(
                State.OBSERVED_ON_TIME, // 09:00
                State.OBSERVED_ON_TIME, // 09:15
                State.OBSERVED_ON_TIME, // 09:30
                State.OBSERVED_ON_TIME, // 09:45
                State.OBSERVED_ON_TIME, // 10:00
                State.OBSERVED_ON_TIME, // 10:15
                State.MISSING_DUE,      // 10:30
                State.OBSERVED_LATE,    // 10:45
                State.OBSERVED_ON_TIME, // 11:00
                State.OBSERVED_ON_TIME, // 11:15
                State.OBSERVED_ON_TIME, // 11:30
                State.PENDING_NOT_DUE   // 11:45
            )
        );
        require(result.states().size()==24,
            "EXPECTED_24_SLOTS");
        for (SourceSpec spec : SOURCES) {
            List<State> oracle=expected.get(spec.name());
            for (int i=0;i<12;i++) {
                SlotKey key=new SlotKey(
                    spec.name(),
                    START.plus(STEP.multipliedBy(i)));
                require(
                    result.states().get(key)==oracle.get(i),
                    "SLOT_ORACLE_MISMATCH: "+key);
            }
        }
    }

    static void checkTotals(Result result) {
        require(result.physicalReceipts()==22,
            "PHYSICAL_22");
        require(result.canonicalEvents()==20,
            "CANONICAL_20");
        require(result.exactRedeliveries()==2,
            "RETRIES_2");

        Summary orders=result.sourceSummaries().get(
            "ORDERS_API");
        Summary ledger=result.sourceSummaries().get(
            "LEDGER_SYNC");
        require(
            orders.expectedN()==12 && orders.dueN()==12
            && orders.pendingN()==0
            && orders.observedDueN()==10
            && orders.missingDueN()==2
            && orders.onTimeN()==9 && orders.lateN()==1
            && orders.physicalN()==11
            && orders.canonicalN()==10
            && orders.retriesN()==1,
            "ORDERS_TOTAL_ORACLE");
        require(
            ledger.expectedN()==12 && ledger.dueN()==11
            && ledger.pendingN()==1
            && ledger.observedDueN()==10
            && ledger.missingDueN()==1
            && ledger.onTimeN()==9 && ledger.lateN()==1
            && ledger.physicalN()==11
            && ledger.canonicalN()==10
            && ledger.retriesN()==1,
            "LEDGER_TOTAL_ORACLE");

        require(orders.eventAge().equals(
            Duration.ofMinutes(20)), "ORDERS_EVENT_AGE");
        require(ledger.eventAge().equals(
            Duration.ofMinutes(35)), "LEDGER_EVENT_AGE");
        require(orders.canonicalIngestionAge().equals(
            Duration.ofMinutes(4)), "ORDERS_INGEST_AGE");
        require(ledger.canonicalIngestionAge().equals(
            Duration.ofMinutes(10)), "LEDGER_INGEST_AGE");
        require(ledger.rawIngestionAge().equals(
            Duration.ofMinutes(6)), "RAW_RETRY_MUST_DIFFER");
        require(orders.maxLateBeyondDue().equals(
            Duration.ofMinutes(26)), "ORDERS_LATE_BY");
        require(ledger.maxLateBeyondDue().equals(
            Duration.ofMinutes(40)), "LEDGER_LATE_BY");
        require(
            orders.freshnessState().equals(
                "FRESH_EVENT_TIME")
            && ledger.freshnessState().equals(
                "STALE_EVENT_TIME"),
            "FRESHNESS_ORACLE");
        require(result.gaps().equals(List.of(
            new Gap("ORDERS_API",at("09:45"),
                    at("10:15"),2),
            new Gap("LEDGER_SYNC",at("10:30"),
                    at("10:45"),1)
        )), "EXACT_GAP_RUN_ORACLE");
    }

    static void identityConflictNegativeTest(
        List<Receipt> originals
    ) {
        Receipt r=originals.stream()
            .filter(x -> x.receiptId().startsWith(
                "original|ORDERS_API")
                && x.event().slot().slotStart()
                    .equals(at("09:30")))
            .findFirst().orElseThrow();
        SourceEvent e=r.event();
        SourceEvent tampered=new SourceEvent(
            e.slot(),e.eventId(),e.eventVersion(),
            e.eventTs(),"DIFFERENT-PAYLOAD");
        List<Receipt> corrupted=new ArrayList<>(originals);
        corrupted.add(new Receipt(
            "conflicted|"+e.eventId(),tampered,
            at("12:09")));
        boolean caught=false;
        try {
            canonicalize(corrupted);
        } catch (IllegalStateException ex) {
            caught=ex.getMessage().startsWith(
                "IDENTITY_PAYLOAD_CONFLICT");
        }
        require(caught,"CONFLICT_MUST_NOT_BECOME_RETRY");
    }

    public static void main(String[] args) {
        List<Receipt> receipts=syntheticReceipts();
        Result result=evaluate(receipts);
        checkPerSlotOracle(result);
        checkTotals(result);
        identityConflictNegativeTest(receipts);

        Summary o=result.sourceSummaries().get(
            "ORDERS_API");
        Summary l=result.sourceSummaries().get(
            "LEDGER_SYNC");
        System.out.println(
            "ORDERS expected=12 due=12 observed=10"
            +" missing=2 pending=0 ontime=9 late=1"
            +" raw=11 canonical=10");
        System.out.println(
            "LEDGER expected=12 due=11 observed=10"
            +" missing=1 pending=1 ontime=9 late=1"
            +" raw=11 canonical=10");
        System.out.println(
            "ALL expected=24 due=23 observed=20"
            +" missing=3 pending=1 ontime=18 late=2"
            +" raw=22 canonical=20 retries=2");
        System.out.println(
            "ORDERS event_age="+o.eventAge().toMinutes()
            +"m ingest_age="+
            o.canonicalIngestionAge().toMinutes()
            +"m max_late="+
            o.maxLateBeyondDue().toMinutes()
            +"m "+o.freshnessState());
        System.out.println(
            "LEDGER event_age="+l.eventAge().toMinutes()
            +"m ingest_age="+
            l.canonicalIngestionAge().toMinutes()
            +"m raw_ingest_age="+
            l.rawIngestionAge().toMinutes()
            +"m max_late="+
            l.maxLateBeyondDue().toMinutes()
            +"m "+l.freshnessState());
        for (Gap gap : result.gaps()) {
            System.out.println(
                "GAP "+gap.source()+" "+
                gap.start()+".."+gap.endExclusive()
                +" slots="+gap.missingSlots());
        }
        System.out.println(
            "PASS: 24 exact slot states, 2 gap runs,"
            +" freshness/coverage/late/identity oracle");
    }
}
```

### 8.3. Cách chạy và kết quả dự kiến

Lưu thành `TimelineQualityDemo.java` rồi chạy với JDK 17:

```text
javac TimelineQualityDemo.java
java TimelineQualityDemo
```

Expected output **suy từ mã và fixture**, không phải tuyên bố đã compile/chạy trong giai đoạn biên soạn:

```text
ORDERS expected=12 due=12 observed=10 missing=2 pending=0 ontime=9 late=1 raw=11 canonical=10
LEDGER expected=12 due=11 observed=10 missing=1 pending=1 ontime=9 late=1 raw=11 canonical=10
ALL expected=24 due=23 observed=20 missing=3 pending=1 ontime=18 late=2 raw=22 canonical=20 retries=2
ORDERS event_age=20m ingest_age=4m max_late=26m FRESH_EVENT_TIME
LEDGER event_age=35m ingest_age=10m raw_ingest_age=6m max_late=40m STALE_EVENT_TIME
GAP ORDERS_API 2026-12-09T09:45:00Z..2026-12-09T10:15:00Z slots=2
GAP LEDGER_SYNC 2026-12-09T10:30:00Z..2026-12-09T10:45:00Z slots=1
PASS: 24 exact slot states, 2 gap runs, freshness/coverage/late/identity oracle
```

### 8.4. Vì sao Java đối chiếu cả 24 slot?

Phần `checkPerSlotOracle` khai báo **24 trạng thái mong đợi theo lịch riêng**, không đọc output của `evaluate` để làm expected. Một lỗi chuyển `PENDING_NOT_DUE` thành `MISSING_DUE` có thể giữ tổng số rows tương tự nếu đồng thời đếm sai một nguồn khác; kiểm **per-slot** sẽ bắt regression.

Phần `checkTotals` kiểm thêm **conservation equations**, freshness/ingestion age, độ trễ tối đa, raw retry và **hai gap runs**. `identityConflictNegativeTest` bổ sung receipt có cùng identity nhưng payload khác; canonicalizer **phải từ chối**, không coi là verified retry.

### 8.5. Giới hạn của chương trình demo

Mã có **lịch nguồn và expected slots được hard-code** vì dữ liệu giả. Production không thể dùng `List.of(12 slots)` thay **signed schedule/manifest và source-time finality**. Nếu source event ID chỉ unique theo tenant hoặc có CDC revisions, `identity` phải đổi theo hợp đồng nguồn; một `Map` tự ý gộp version có thể làm mất logic event hợp lệ.

`Instant` giúp tránh lỗi timezone khi so thời điểm UTC, nhưng không tự bảo đảm clock nguồn đúng. Cần kiểm clock skew, future timestamps, source commit metadata, time zone rules và schema. Mã dùng `payloadSignature` là token **giả**, không phải cryptographic signature hoặc raw hash proof. Mọi quyết định release production vẫn cần quyền, audit và runtime evidence riêng.

### 8.6. Negative tests nên bổ sung

| Biến thể độc lập | Kỳ vọng |
|---|---|
| Đổi ledger 11:45 từ PENDING thành MISSING ở as-of12:10. | Oracle fail; due_at12:20 chưa tới. |
| Dùng `MAX(raw_ingested_at)` cho ledger. | Ingestion age sai từ10m thành6m do retry lúc12:04. |
| Bỏ orders 11:45 observation. | ORDERS sẽ missing3; event age có thể tăng vì latest event thay đổi. |
| Đổi orders grace từ10 sang20, giữ as-of12:10. | Orders 11:45 chuyển thành PENDING (due12:20), due count giảm1. |
| Source gửi late 11:15 tại12:06. | Vẫn OBSERVED_LATE, không MISSING. |
| Đổi as-of thành11:50, chạy với dữ liệu cutoff mới. | Chỉ các receipts đến trước11:50 được thấy; cần tạo oracle mới. |
| Cùng event ID/version nhưng payload khác. | IDENTITY_PAYLOAD_CONFLICT, không chọn latest receipt. |
| Event timestamp lớn hơn as-of đáng kể. | INVALID_FUTURE_EVENT/QUARANTINE, không coi freshness âm là PASS. |
| Manifest có ORDERS 09:45 nhưng producer mất slot. | Anti-join phải thấy MISSING_DUE, không tự co expected grid. |
| Khóa schedule đang thiếu hoàn toàn. | UNKNOWN_EXPECTED/NOT_EVALUATED, không tự expected=0. |

Không cập nhật oracle theo hướng “sửa test cho xanh” khi đổi logic. Nếu policy thay grace hoặc cutoff, đó là **fixture revision và rule/schedule version mới**, cần xác nhận expected mới có căn cứ.

## 9. Thiết kế metrics, dashboard và cảnh báo: đừng gộp tất cả thành một cờ xanh

### 9.1. Bộ metric tối thiểu cho mỗi source/tenant/window

| Nhóm | Tên metric gợi ý | Grain và cách diễn giải |
|---|---|---|
| Timeline | `expected_slots_n` | Đếm từ schedule/manifest của source. |
| Timeline | `due_slots_n` | Expected slots có `due_at<=as_of`. |
| Timeline | `pending_slots_n` | Expected slots chưa đến hạn, **không** được coi lỗi. |
| Coverage | `observed_due_slots_n` | Due slots có canonical valid observation. |
| Coverage | `missing_due_slots_n` | Due slots không có canonical observation. |
| Coverage | `due_slot_coverage` | Observed due / expected due, mẫu số có tính grace. |
| Timeliness | `on_time_slots_n` | Canonical ingestion không sau due_at. |
| Timeliness | `late_slots_n` | Canonical ingestion sau due_at. |
| Timeliness | `max_lateness_seconds` | Lateness lớn nhất trong observed due slots. |
| Freshness | `latest_valid_event_age_seconds` | Từ as-of đến latest canonical valid event time. |
| Freshness | `latest_canonical_ingestion_age_seconds` | Từ as-of đến ingestion của canonical receipts mới nhất. |
| Source health | `latest_raw_receipt_age_seconds` | Chỉ phản ánh hoạt động gateway, có thể bị retry mask. |
| Gap | `gap_run_count` | Số dải MISSING_DUE liên tiếp trong scope. |
| Gap | `max_gap_duration_seconds` | Outage gap dài nhất dựa expected calendar. |
| Identity | `physical_receipts_n` | Bao gồm retries. |
| Identity | `verified_retry_surplus_n` | Raw retries đã được xác minh. |
| Identity | `identity_conflict_n` | Số logical identities có payload bất đồng. |
| Evaluator | `evaluated_due_slots_n` | Slots mà rule thực sự hoàn tất đánh giá. |
| Evaluator | `not_evaluated_due_slots_n` | Slots không được chấm vì runner/schema/reference lỗi. |

**Không dùng cùng một denominator cho mọi metric.** `DueSlotCoverage=20/23`, `OnTimeAmongObserved=18/20` và `OnTimeAmongDue=18/23` đều hợp lệ nhưng trả lời **các câu hỏi khác nhau**; phải ghi nhãn, không lén thay chúng cho nhau.

### 9.2. Ví dụ dashboard của fixture

| Source | Latest event age | Due coverage | Longest gap | Late events | Đánh giá tổng quan |
|---|---:|---:|---:|---:|---|
| ORDERS_API | 20 phút — **FRESH** | 10/12 =83,33% | **30 phút** | 1 | Không đạt coverage; freshness xanh không che gap. |
| LEDGER_SYNC | 35 phút — **STALE** | 10/11 =90,91% | **15 phút** | 1 | Không đạt freshness và coverage; còn 1 pending không bị báo lỗi. |

Chỉ hiển thị `last_ingestion_at` hoặc “updated 4 minutes ago” sẽ che vấn đề của ORDERS; với LEDGER, một retry lúc12:04 làm latest raw receipt age6 phút dù **event mới nhất đã35 phút tuổi**.

### 9.3. Structured result có thể đưa lên API

```json
{
  "evaluation_run_id": "SYN-TIME-008-R1",
  "source_name": "ORDERS_API",
  "tenant_scope": "training",
  "source_snapshot_id": "SYN-SNAPSHOT-1",
  "expected_manifest_ref": "SYN-20261209-FINAL",
  "schedule_version": "v1",
  "rule_version": "DQ-TIME-GAP-v1",
  "window": {
    "start": "2026-12-09T09:00:00Z",
    "end_exclusive": "2026-12-09T12:00:00Z",
    "as_of": "2026-12-09T12:10:00Z",
    "slot_minutes": 15,
    "grace_minutes": 10
  },
  "expected_slots": 12,
  "due_slots": 12,
  "observed_due_slots": 10,
  "missing_due_slots": 2,
  "pending_slots": 0,
  "on_time_slots": 9,
  "late_slots": 1,
  "due_coverage": 0.8333333333333334,
  "latest_valid_event_age_minutes": 20,
  "latest_canonical_ingest_age_minutes": 4,
  "event_freshness": "FRESH_EVENT_TIME",
  "longest_gap": {
    "start": "2026-12-09T09:45:00Z",
    "end_exclusive": "2026-12-09T10:15:00Z",
    "minutes": 30
  },
  "quality_gate": "FAIL_MISSING_DUE_SLOTS",
  "evidence_ref": "restricted://synthetic/timing/SYN-TIME-008-R1"
}
```

Đây là **JSON minh họa, không phải response của API thật**. `evidence_ref` là chuỗi giả, không phải tệp được tạo. Với production cần ACL và masking; không phơi bày raw event IDs của tenant khác.

### 9.4. Alerting phải tách triage và data release

Một hệ thống có thể đặt:

```text
FRESHNESS_STALE               → source/pipeline on-call
MISSING_DUE_SLOT              → ingestion/producer + data owner
CONSECUTIVE_GAP >= 30m        → high-priority incident
LATE_CHECKPOINT              → lag-rate alert/metric
SOURCE_MANIFEST_UNAVAILABLE  → evaluation HOLD
IDENTITY_PAYLOAD_CONFLICT    → quarantine + security/quality review
EVALUATOR_HEARTBEAT_MISSING  → operational incident
```

**Alert ACK khác quality PASS.** Nếu người trực ca xác nhận đã nhận cảnh báo, finding vẫn FAIL cho tới khi nguồn được sửa/backfill và consumer impact đã đối soát; không đổi historical due-slot evidence.

### 9.5. Tránh alert storms

Nếu ORDERS thiếu hai slot liền nhau, có thể gửi một incident **contiguous gap30 phút** thay vì hàng chục thông báo trùng lặp khi query chạy mỗi phút. Mẫu idempotency key:

```text
incident_key = (source,tenant,schedule_version,
                gap_start,rule_id,scope)
```

Khi gap kéo dài, **update một incident run đang mở** và giữ history `first_detected_at,last_detected_at,as_of,missing_slots_n`. Khi backfill, ghi recovery event; đừng tạo incident mới mỗi lần chạy do `as_of` đổi.

Nếu hai gaps được nhập làm một do một slot ở giữa bị xoá sau CDC, xử lý bằng **revisioned reconciliation** và liên kết incident IDs, không sửa lịch sử mù. Thiết kế uniqueness/idempotency phải xét source/tenant/timezone và rule version.

### 9.6. Thời điểm chốt cửa sổ và publication delay

Một slot có thể có `due_at` trước `as_of` nhưng evaluation job bị backlog. Cần tách:

- **Source expected deadline:** producer được phép gửi muộn bao lâu.
- **Evaluation completion deadline:** DQ job phải kiểm xong khi nào.
- **Consumer publication deadline:** dashboard/batch phải công bố dữ liệu khi nào.

Nếu source gửi đúng giờ nhưng evaluator chạy quá SLA, **source timeliness PASS** không có nghĩa **quality-control timeliness PASS**. Tách owner và lý do `SOURCE_LATE`, `EVALUATOR_LATE`, `PUBLISHER_LATE`.

## 10. Streaming, watermark, late events và correction: điều gì xảy ra sau lần đánh giá đầu?

### 10.1. Watermark không đơn giản là `MAX(event_ts)`

Trong streaming engines, **event-time watermark** thường biểu thị tiến độ mà engine dùng để quyết định thời điểm hoàn tất cửa sổ theo một chính sách lateness. Một ví dụ định tính:

```text
max_event_time_seen=11:50
allowed_event_lateness=20 minutes
illustrative_watermark=11:30
```

**Không** mặc định mọi engine dùng `MAX(event_ts)-lateness`; thuật toán watermark tùy runtime và cấu hình nguồn/partition. Watermark có thể đi lùi/đứng yên khi partition idle, hoặc có policy idleness để tiến. Ngoài ra `allowed_lateness_for_window` và **arrival grace của source slot** là hai khái niệm khác: một dùng để quyết định event-time window finality, một dùng để phân loại giao hàng đúng/late theo SLA.

### 10.2. Nguồn có thể late nhưng cửa sổ đã được chốt

Tại `as_of=12:10`, slot ORDERS 11:15 có observation lúc12:06 (late26 phút so với deadline11:40). Một streaming window có thể từng phát `MISSING_DUE` ở snapshot sớm hơn rồi nhận late event sau đó.

Nên chọn một trong các hợp đồng rõ:

1. **Append-only preliminary + final:** publish preliminary khi đến due, chốt final khi producer watermark/manifest đủ, update bằng revisioned result.
2. **Upsert/retract:** khi late event đến, rút outcome missing cũ và thêm observed-late outcome trong **current view**, vẫn giữ historical audit.
3. **Immutable as-of snapshots:** giữ mọi lần chấm theo run/as-of, consumer có thể xem quan điểm tại từng thời điểm.

Không tự xóa historical evidence như thể slot luôn có mặt; SLA timeliness tại thời điểm ban đầu vẫn có ý nghĩa dù backfill đã khôi phục completeness.

### 10.3. Out-of-order và retries

Hai receipts có thể đến không theo thứ tự sự kiện. Nếu nguồn có:

```text
event A: event_ts 11:00, ingested_at 11:25
event B: event_ts 10:45, ingested_at 12:00
```

lọc chỉ các events có `event_ts>=MAX(event_ts_seen)` sẽ **bỏ B**, dù B thuộc một slot expected còn thiếu. Một stream cần watermark/state retention và keyed dedupe phù hợp.

Với retries, không được để `last_raw_ingested_at` trông mới mãi nếu producer chỉ gửi lại cùng một event cũ. Theo dõi:

```text
last_raw_receipt_at
last_new_canonical_event_at
last_valid_event_ts
last_verified_source_heartbeat_at
redelivery_rate
```

### 10.4. Khi một late event trở thành correction

Một source có thể gửi `event_id` đã có nhưng **event_version=v2` thay amount/slot/time. Đây không phải exact retry. Hệ thống cần:

- Event identity/source revision contract, source offset/LSN và payload digest.
- Quy tắc chọn authoritative current revision theo source commit order, không theo ingestion time tùy ý.
- Nếu `slot_start` đổi, reconcile **old slot** và **new slot**, nếu không old gap/số đếm sai.
- Giữ v1/v2 historical evaluations và consumer impact.
- Cập nhật materialized counts bằng **retract old contribution** rồi add new hoặc recompute affected windows.

Một HLL/dedup state chỉ giữ số distinct không thể tự biết event correction làm một slot mất observation nếu không có identity/revision ledger.

### 10.5. Daily batch và lịch ngoài giờ hoạt động

Không phải tất cả nguồn phải nhận dữ liệu 24/7:

- Lịch hằng ngày có cutoff 03:00 sáng (business day khác ingestion day).
- Nguồn chỉ hoạt động ngày làm việc, loại ngày nghỉ theo calendar version.
- Planned maintenance đã được chấp thuận từ trước, có scope và effective range.
- Source không phát sinh business events trong một khoảng, nhưng vẫn gửi **empty batch manifest** xác nhận expected-zero.

Time grid phải xuất phát từ schedule/holiday calendar **đúng phiên bản tại thời điểm chấm**. Nếu source không có business events nhưng đã phát signed empty manifest, **không** đánh dấu missing chỉ vì `COUNT(*)=0`; nếu chưa có manifest, giữ UNKNOWN/PENDING theo cutoff.

### 10.6. Phân biệt “zero expected”, “zero received” và “zero evaluated”

| Tình huống | Expected | Observed | Evaluated | Kết luận đúng |
|---|---:|---:|---:|---|
| Lịch nguồn xác nhận rỗng. | 0 | 0 | N/A | `NOT_APPLICABLE/EXPECTED_EMPTY`, không tự 100% quality. |
| Chưa có manifest, query trả0. | UNKNOWN | 0 | 0 | `UNKNOWN_EXPECTED/NOT_EVALUATED`. |
| Expected10 slots đã đến hạn, nguồn chưa gửi. | 10 | 0 | 10 trạng thái missing nếu evaluator chạy | `MISSING_DUE=10`; mở incident. |
| Expected10, observed10 nhưng DQ runner lỗi. | 10 | 10 | 0 rule evaluations | `SOURCE_PRESENT, RULE_NOT_EVALUATED`. |
| Expected10, observed10, check pass. | 10 | 10 | 10 | Có thể PASS nếu policy/other controls đạt. |

**Metric không có failure records vì evaluator không chạy không phải quality PASS.** Một watchdog độc lập cần biết expected evaluation outputs và runner heartbeat.

### 10.7. Multi-source reconciliation

Nếu ORDERS và LEDGER có cùng kỳ báo cáo nhưng khác grace, không thể dùng `MIN(MAX(event_ts))` một cách mù để kết luận “toàn pipeline đã đủ”. Một publish gate có thể cần:

```text
ORDERS:
  due coverage complete?
  required partitions complete?
  event freshness within threshold?

LEDGER:
  due coverage complete?
  reference snapshot final?
  event freshness within threshold?

JOIN/RECONCILIATION:
  same business cutoff and currency/timezone?
  missing joins/keys count?
  amount/control totals matched?
```

Đối soát phải gắn **source snapshots và cutoffs tương thích**. Một bên đến muộn có thể làm join trông như mất reference, nhưng không nên tự quy tất cả thành business data invalid; dùng `NOT_EVALUATED_DEPENDENCY_PENDING` hoặc HOLD theo chính sách.

## 11. Hiệu năng SQL: phát hiện gap trên dữ liệu lớn mà không bỏ sót

### 11.1. Pushdown điều kiện thời gian trước khi chấm

Với khối lượng lớn, đọc tất cả raw receipts mỗi phút để tính `MAX(event_ts)` hoặc tạo timeline cho mọi tenant không hiệu quả. Một kế hoạch tốt:

1. Đọc **schedule/manifest theo source và scope** đã được phê duyệt.
2. Dựng **chỉ expected slots trong window cần kiểm**.
3. Lọc receipts theo đúng source/tenant/snapshot/cutoff, cộng **phần history/late-arrival lookback cần thiết**.
4. Canonicalize source identities/versions trước khi group by slots.
5. Anti-join expected↔canonical; lưu per-slot states và gap runs.
6. Dùng incremental state/snapshots cho giám sát lặp lại, nhưng **replay khi CDC/late updates**.

**Đừng pushdown một điều kiện như `ingested_at>=window_start` nếu điều đó bỏ late receipts từ các sự kiện cũ đáng lẽ nằm trong window.** Một plan tiết kiệm I/O nhưng giảm observed coverage bằng cách lọc sai là không hợp lệ.

### 11.2. SARGability và plan evidence

Một truy vấn có thể hỗ trợ index/range pruning khi dùng:

```sql
SELECT source_name,tenant_id,event_id,slot_start,ingested_at
FROM dq_raw_receipts
WHERE source_name='ORDERS_API'
  AND tenant_id=:tenant
  AND slot_start>=:window_start
  AND slot_start<:window_end
  AND ingested_at<=:as_of;
```

Nhưng còn cần account cho events **được reclassified sang slot khác** bởi correction, các receipts nằm trong partitions ingestion-day khác và expected-window metadata; một time predicate đơn lẻ không đủ.

Trong PostgreSQL, tham khảo:

```sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT COUNT(DISTINCT event_id)
FROM dq_raw_receipts
WHERE source_name='ORDERS_API'
  AND tenant_id=:tenant
  AND slot_start>=:window_start
  AND slot_start<:window_end
  AND ingested_at<=:as_of;
```

**`EXPLAIN ANALYZE` thực sự chạy SELECT**, tạo read load; không chạy ồ ạt trên production. Kiểm `Index Cond` so `Filter`, partition pruning, actual rows, loops, buffer reads/hits, memory/spills. Query `COUNT(DISTINCT event_id)` chỉ là phép minh họa plan, **chưa đủ** làm exact canonicalization nếu có event versions hoặc payload conflicts.

### 11.3. Expected time grid phải giới hạn phạm vi nhưng không thu hẹp sai

Nếu window12 giờ và slot15 phút, mỗi source có48 expected slots. Với 1000 tenants×100 sources, dựng grid cho cả năm có thể tạo hàng tỷ rows. Thay vì:

```text
every tenant × every source × 1 year of 15-minute slots
```

hãy dùng **active source/tenant schedule versions** theo thời gian và chỉ tạo grid cho:

```text
window(s) currently due
overdue gaps still under investigation
late-arrival correction lookback
approved historical replay windows
```

Không loại source/tenant chỉ vì **không có observed events**; active expected schedule vẫn phải xuất hiện. Với large environments, có thể materialize `expected_slots` từ control plane riêng, version hóa và dùng anti-join incremental.

### 11.4. Lưu results incremental một cách idempotent

Một khóa per-slot hợp lệ cho current view:

```text
(environment,source,tenant,schedule_version,
 slot_start,logical_event_contract_version)
```

Lịch sử kết quả dùng thêm:

```text
(evaluation_run_id,as_of,source_snapshot_id,rule_version)
```

Khi late event đến, upsert current slot state dựa trên **revision/cutoff**, không tạo hai current rows cùng slot. Khi publish finding/alert, dùng stable idempotency key và outbox transaction; retry job không được nhân alerts hoặc quality counts.

### 11.5. Partial aggregates và per-source freshness

Khi xử lý phân tán:

- `MAX(valid event_ts)` trên các canonical partitions có thể gộp bằng `MAX` **nếu đủ partitions và cùng snapshot**.
- `SUM(expected_n/observed_n/missing_n)` gộp được khi partitions **rời nhau theo expected slots** và no duplicates.
- `max_gap_duration` **không thể** suy chỉ từ `MAX(local gap length)` nếu một gap băng qua partition boundary. Cần gửi **prefix/suffix gap metadata** và hợp nhất hoặc group gaps toàn window.
- `COUNT(DISTINCT event_id)` không thể cộng local distinct counts khi event ID có thể xuất hiện ở nhiều partitions.
- `MIN(ingested_at)` cho earliest canonical receipt phải xét mọi verified retries/snapshot visibility, không tùy tiện chọn latest raw.

Nếu các partitions đến không đủ, partial metrics chỉ là **preliminary**, không phát thành final quality kết luận.

### 11.6. Benchmark ba kế hoạch

| Plan | Hành vi | Điều phải kiểm |
|---|---|---|
| **P0 full replay** | Tạo toàn bộ expected và đọc mọi receipts trong source snapshot. | Exact oracle, bytes/CPU/latency. |
| **P1 pruned SQL** | Đọc đúng source/tenant/window + late lookback, anti-join expected. | Same per-slot status và gap runs, physical I/O giảm thực. |
| **P2 incremental** | Materialized expected state + upsert/retraction khi late/CDC. | Current state đúng, historical as-of còn truy, no double counting. |

Benchmark cùng `as_of,source snapshot,schedule version,rule version`; đo:

```text
partitions scanned,physical bytes/pages,network bytes
query p50/p95/p99,CPU,peak memory/spills
expected slots,canonical observations,missing,pending,late
per-slot outcome parity,consecutive gap parity
replay cost,late-correction cost,alert duplicate rate
```

Nếu query nhanh hơn nhưng bỏ ORDERS 09:45 khỏi expected set, phải **FAIL correctness gate**, không ghi thành công.

### 11.7. Không chỉ tính `MAX(event_ts)` từ một source không đầy đủ

Một nguồn có thể gửi một event mang timestamp mới ngay trước deadline nhưng thiếu mọi event ở giữa:

```text
latest_event_ts=11:50
event_age=20m → freshness PASS
expected_due=12
observed_due=1
missing_due=11 → coverage FAIL
```

**Freshness của latest event và continuity không có quan hệ thay thế.** Do đó tối ưu một truy vấn `MAX` từ index là hữu ích để cảnh báo nguồn cũ, nhưng không thay thế anti-join expected timeline.

## 12. Quality gate và runbook xử lý khoảng trống thời gian

### 12.1. Cổng đánh giá tối thiểu

Đề xuất phân tầng điều kiện:

```text
GATE 0 — CONTEXT
  verified schedule,scope,as_of,source manifest,rule version?
  NO → NOT_EVALUATED / HOLD

GATE 1 — INPUT/IDENTITY
  source snapshot visible and canonical event identity valid?
  NO → IDENTITY_CONFLICT / INPUT_NOT_VERIFIED / HOLD

GATE 2 — DUE COVERAGE
  missing_due_n=0 for required scope?
  NO → FAIL_SOURCE_GAP / HOLD or approved fallback

GATE 3 — FRESHNESS/TIMELINESS
  latest valid event age within SLA?
  late event count/duration within policy?
  NO → FAIL_STALE / FAIL_LATE

GATE 4 — RULE EXECUTION
  all applicable DQ rules actually evaluated and evidence retained?
  NO → NOT_EVALUATED_RULE / HOLD

GATE 5 — PUBLICATION
  required controls PASS or authorized scoped exception?
  YES → RELEASE with run/snapshot evidence
  NO  → HOLD/QUARANTINE and notify owners
```

**Một trường hợp có thể vừa FAIL_SOURCE_GAP vừa FAIL_STALE.** Không ghi chỉ reason code đầu và bỏ các failures khác; báo primary reason cùng danh sách tất cả failed gates.

### 12.2. Quyết định của fixture

Giả sử policy yêu cầu:

```text
any MISSING_DUE on either critical source → HOLD
event_freshness_age > 30m → STALE finding
late delivery → LATE finding and owner triage
expected slot PENDING → not a defect yet
identity_conflict → HOLD and quarantine
```

Với golden dataset:

- **ORDERS_API:** event freshness20m **FRESH**, nhưng missing2 due slots → **FAIL_SOURCE_GAP**; late1 event.
- **LEDGER_SYNC:** event freshness35m → **FAIL_STALE_EVENT**, missing1 due slot → **FAIL_SOURCE_GAP**; late1 event; pending1 không tính FAIL.
- **Tổng:** HOLD theo giả định hai nguồn CRITICAL; không thể publish data như đã đủ timeline chỉ vì các bản tin gần nhất đã đến.

Nếu business owner cho phép release theo risk acceptance cho một số vùng, phải có **explicit exception** ghi scope/slot/source/consumer/timebox/signature; không đổi raw `MISSING_DUE` hay `OBSERVED_LATE` thành PASS.

### 12.3. Runbook khi một source “fresh” nhưng có gap

ORDERS trong fixture:

1. Kiểm `as_of=12:10` và schedule grace10, cùng source snapshot.
2. Liệt kê expected slots đúng scope: từ09:00 tới11:45 mỗi15 phút.
3. Đối soát raw receipts và verified canonical event IDs; giữ retry09:30 riêng.
4. Xác nhận thiếu **09:45 và10:00**, cả hai đã quá hạn; không để `latest_event_ts=11:50` che vấn đề.
5. Kiểm producer logs/offset/manifest cho 09:45–10:15 và ingestion errors.
6. Kiểm source có thật sự không tạo checkpoint, hay checkpoint bị parse/quarantine/drop.
7. Mở incident gap30m, báo data owner/consumers bị ảnh hưởng.
8. Nếu backfill, thực hiện có idempotency và bảo toàn `original event_ts,actual ingested_at,source version`.
9. Re-run impacted windows từ snapshot mới; giữ historical R1 missing evidence.
10. Chỉ đóng incident khi source coverage, consumer backfill và data quality gates đã được đối soát.

Đừng lấy bản tin cuối giờ thay cho các slot vắng mặt nếu hợp đồng yêu cầu **mỗi slot có checkpoint riêng**.

### 12.4. Runbook khi ingestion mới nhưng event-time đã stale

LEDGER:

1. `latest_canonical_ingested_at=12:00`, raw retry latest12:04.
2. `latest_valid_event_ts=11:35`, age35m vượt freshness30m.
3. Kiểm source clock, producer watermark, source commit lags và mapping event timestamp.
4. Kiểm có một event mới bị quarantine/missing hoặc producer thật sự ngừng cập nhật.
5. Kiểm `MISSING_DUE 10:30` và late event10:45 độc lập.
6. Escalate ingestion/service health; tránh retry một event cũ chỉ để “làm mới” heartbeat.
7. Khi source phục hồi, verify new canonical event timestamp, gap backfill và consumer reconciliation.

**Câu hỏi đúng không phải “có một row vừa được ghi?” mà là “source có cung cấp các sự kiện đúng kỳ và đủ deadline không?”**

### 12.5. Runbook khi slot chưa đến hạn bị báo missing

LEDGER 11:45 có `due_at=12:20`. Nếu evaluator chạy lúc12:10 và báo MISSING:

- Kiểm code có dùng `slot_start<=as_of` thay `due_at<=as_of` không.
- Kiểm đúng source grace20, schedule version và timezone.
- Kiểm `as_of` có cố định suốt run không.
- Phân biệt `PENDING_NOT_DUE` với `MISSING_DUE`.
- Sửa rule/test oracle và replay, không tắt toàn bộ alerting tùy tiện.

Nếu tại **12:20** nguồn vẫn chưa có receipt, slot này vừa chuyển **MISSING_DUE** theo policy dấu `<=`; đó là một **lần chấm mới** với snapshot/as-of mới, không phải kết quả của R1 lúc12:10.

### 12.6. Runbook khi late event đã tới nhưng dashboard vẫn missing

Kiểm:

```text
late event appears in raw receipts visible at current as_of?
event_id/source/tenant/version canonicalization valid?
event_ts maps to correct business slot?
event ingested_at is actual committed timestamp?
new snapshot/watermark used for evaluation?
old finding retracted from current view?
historical missed-deadline evidence preserved?
downstream consumer backfill applied and acknowledged?
```

Một event có thể có hai findings:

```text
historical snapshot R1: MISSING_DUE
current snapshot R2: OBSERVED_LATE
```

Đó không phải mâu thuẫn nếu snapshots/as-of khác nhau. Nếu dashboard trộn `R1.expected_n` với `R2.observed_n`, kết quả mới là sai.

### 12.7. Runbook khi không có source manifest

Nếu schedule/expected count chưa có:

1. **Không** tạo expected=0 từ observed SQL.
2. Kiểm control-plane/producer manifest service, schedule version và owner.
3. Ghi `UNKNOWN_EXPECTED` và `NOT_EVALUATED_SOURCE_MANIFEST`.
4. Nếu critical release, HOLD hoặc fallback được ủy quyền và có evidence.
5. Khôi phục manifest, xác định expected slots, replay input snapshot và gắn findings mới với run version.

Một trạng thái **UNKNOWN** được công bố rõ là tốt hơn một dashboard **100%** dựa trên mẫu số tự bịa.

### 12.8. Runbook khi source không có event nhưng vẫn có heartbeat

Nếu hệ thống chỉ giám sát **heartbeat**, có thể thấy pipeline khỏe trong khi business transactions không có. Cần xác định liệu đó có phải hợp đồng đúng:

- Nếu business cho phép zero orders, heartbeat OK + empty manifest có thể là hợp lệ.
- Nếu mỗi batch phải có ≥N orders theo control total, một heartbeat không đáp ứng volume check.
- Nếu heartbeat bị retry liên tục mà không có fresh event-time progress, cần monitor `last_new_canonical_event` và source watermark.

Kết hợp **timeliness, completeness, volume profiling và reference/consistency checks** để không đánh đồng liveness với data correctness.

### 12.9. Hậu kiểm một sự cố gap

Báo cáo RCA nên chứa:

```text
incident_id,owner,source,tenant,affected_consumers
schedule_version,expected_manifest,source_snapshot
window_start/end,as_of,grace,time_zone
gap_start,end_exclusive,missing_due_n
late_events,event-to-ingest_lag,max_lateness
physical_receipts,canonical_events,retry/identity conflicts
root_cause: producer | transport | ingestion | parser | evaluator
backfill_plan/replay_id,impact_scope,quarantine/release_decision
current_recovery_status,historical_first_detected_at
signed_review,preventive_monitoring_actions
```

Không chỉ ghi “gap fixed” nếu consumer báo cáo đã phát hành trong thời gian thiếu dữ liệu. Cần đối soát số liệu đã publish và ghi correction/backfill provenance để tránh silent changes.

## 13. Các lỗi SQL/logic thường gặp khi đo độ mới và phát hiện gap

### 13.1. Chỉ dùng `MAX(ingested_at)` để chứng minh pipeline khỏe

Sai:

```sql
SELECT MAX(ingested_at) AS latest_receipt
FROM dq_raw_receipts
WHERE source_name='LEDGER_SYNC';
```

Trong fixture, latest **raw** receipt LEDGER là retry lúc12:04, nhưng latest **canonical** ingestion là12:00 và latest **event** chỉ11:35. Ba số khác nhau, không được dùng interchangeably. Cần thêm **source timeline coverage**, valid event-age và freshness của heartbeat thực nếu có.

### 13.2. Dùng `MAX(event_ts)` thay cho kiểm continuity

Một event mới nhất **11:50** không chứng minh các slots **09:45 và10:00** có mặt. `MAX` chỉ nhận giá trị lớn nhất của tập đã thấy, **không thấy khoảng trống nội bộ**. Muốn phát hiện gaps, dựng expected grid rồi anti-join.

### 13.3. Gộp MISSING và LATE bằng cách lọc `ingested_at<=due_at`

Sai:

```sql
SELECT COUNT(*)
FROM dq_raw_receipts
WHERE source_name='ORDERS_API'
  AND ingested_at<=:due_at;
```

Nếu dùng kết quả này làm observed coverage, event trễ sẽ bị loại dù nó đã có. Đúng là lưu **canonical observation** và đánh dấu `OBSERVED_LATE` riêng. Ngược lại, nếu chỉ kiểm observed count20/23, không có chỉ số late, pipeline có thể che các breach SLA.

### 13.4. Sinh thừa slot ở cuối window

`generate_series(window_start,window_end,interval)` bao gồm **điểm kết thúc** nếu rơi đúng bước. Với `09:00..12:00` mỗi15 phút, nếu coi12:00 là **slot start** cũng được sinh thì có **13 slots** thay vì12.

Đúng cho một window nửa mở và fixed interval chia hết:

```sql
SELECT slot_start
FROM generate_series(
  TIMESTAMPTZ '2026-12-09 09:00:00+00',
  TIMESTAMPTZ '2026-12-09 12:00:00+00'
    -INTERVAL '15 minutes',
  INTERVAL '15 minutes'
) AS g(slot_start);
-- 12 starts: 09:00 ... 11:45
```

Với window không chia hết interval, phải định nghĩa **partial last slot** hoặc cách cắt window; không tự lặp công thức trừ15 phút và bỏ phần cuối.

### 13.5. Lấy `DATE(ingested_at)` làm business time

Một event ORDERS thuộc slot11:15 có `event_ts=11:20` nhưng `ingested_at=12:06`. Trong ví dụ cùng ngày nên lỗi chưa lộ, nhưng với late event qua ngày, lọc theo ingestion date có thể làm mất source slot ngày trước. Dùng schedule/business time để định nghĩa expected population, dùng ingested/commit timestamp **để biết đã đến và đúng hạn chưa**.

### 13.6. Không xử lý SQL NULL khi anti-join

Một anti-join kiểu:

```sql
WHERE expected_event_id NOT IN (
  SELECT observed_event_id FROM raw_events
)
```

có thể cho kết quả không mong muốn nếu subquery chứa `NULL` (do SQL three-valued logic). Dùng `NOT EXISTS` với điều kiện join rõ hoặc `LEFT JOIN ... WHERE observed.key IS NULL`, cùng validation của key và duplicate semantics.

Ví dụ standalone:

```sql
WITH
expected(event_id) AS (
  VALUES ('E1'::text),('E2'),('E3')
),
observed(event_id) AS (
  VALUES ('E1'::text),(NULL::text)
)
SELECT e.event_id
FROM expected AS e
WHERE NOT EXISTS (
  SELECT 1
  FROM observed AS o
  WHERE o.event_id=e.event_id
)
ORDER BY e.event_id;
-- E2,E3
```

`NULL` trong observed là **invalid identity evidence** cần kiểm riêng; nó không được tự matched với tất cả expected keys hoặc làm anti-join báo “không missing”.

### 13.7. Dùng raw `COUNT(*)` mà không canonicalize retries

Trong fixture, có22 receipts nhưng20 logical events. Nếu retry không được dedupe, Ledger10:45 có hai receipts cùng event; SUM/COUNT nhiều metrics tăng giả. Nếu dùng `MAX(raw ingested_at)`, retry còn làm LEDGER có vẻ tươi mới hơn. Source identity/version/payload equivalence phải được xác nhận, với **payload conflicts làm HOLD** chứ không chọn winner không căn cứ.

### 13.8. Nhầm late event với missing source event

ORDERS 11:15 đến lúc12:06, after deadline11:40 nhưng đã hiện diện tại as-of12:10. Đếm nó thành MISSING_DUE làm source coverage báo9/12 thay vì10/12, trong khi on-time count9 đúng. Một trạng thái phải có đủ:

```text
OBSERVED = true
ON_TIME  = false
LATE     = true
```

Không dùng một Boolean `is_valid` để chứa cả ba facts.

### 13.9. Nhầm PENDING với missing

LEDGER11:45 due12:20; as-of12:10. Nếu `WHERE slot_start<=as_of`, evaluator dễ phát hiện thiếu sai. Dùng `slot_end+grace<=as_of` mới xác định due theo fixture. Nguồn khác có grace khác, vì vậy phải join đúng schedule row theo source/tenant/version.

### 13.10. Dùng lịch cố định cho nguồn không có hợp đồng đều đặn

Một hệ thống không có orders lúc02:15 sáng có thể hoàn toàn bình thường. Muốn phát hiện “thiếu” cần expected business volume, heartbeat/empty manifests, source schedule hoặc quy tắc completeness theo business calendar. Không tự đặt `every15minutes` rồi báo gap do hoạt động thấp.

### 13.11. Lẫn time zone và dấu biên

Những nguy cơ:

- Dùng `timestamp without time zone` rồi suy thành UTC dù source ghi giờ địa phương.
- Cast `event_ts::date` phụ thuộc session timezone.
- Dùng `BETWEEN` cho cửa sổ kề nhau và đếm trùng đúng điểm end.
- So `due_at<as_of` thay `due_at<=as_of` làm sai slot đến hạn **đúng bằng** as-of.
- Bỏ qua daylight saving time ở các vùng có chuyển giờ.

Trong fixture, ORDERS11:45 `due_at=12:10` **đã đến hạn** theo dấu `<=`, nên source expected due count12, không phải11.

### 13.12. Sai do JOIN làm nhân hoặc mất rows

Nếu một source checkpoint join với reference có hai rows match, aggregate `COUNT(*)` có thể nhân đôi observation. Nếu dùng `INNER JOIN` với reference thiếu, event có thể biến mất và bị báo MISSING_DUE nhầm, dù raw source đã có. Hãy xác minh **reference cardinality/as-of và trạng thái evaluation**, dùng `LEFT JOIN` cho source presence và reason code `REFERENCE_NOT_EVALUATED` khi cần.

### 13.13. Dùng timestamp ingest nhưng không kiểm commit visibility

Một backfill ghi `ingested_at=11:30` lúc13:00. Nếu replay snapshot as-of12:10 chỉ bằng `WHERE ingested_at<=12:10`, query ở thời điểm13:00 có thể tính bản tin ấy đã xuất hiện trước12:10 trong khi thực tế chưa commit. Cần **transaction/immutable commit time, snapshot ID và lineage** để tái dựng as-of chính xác. Timestamp từ payload không tự là transaction commit proof.

### 13.14. Làm đẹp dashboard bằng cách thay reason codes

Các thao tác sai:

```text
PENDING_NOT_DUE → PASS
MISSING_DUE → NULL and ignored
OBSERVED_LATE → OBSERVED_ON_TIME after backfill
NOT_EVALUATED_SOURCE_MISSING → PASS
STALE_EVENT_TIME → FRESH from retry ingestion
```

Những phép đổi đó che sự thật. Đúng là ghi **current state và historical status** với rule/snapshot/as-of, thêm exception có approval và lý do nếu business chấp nhận risk. Một exception không khiến sự kiện trong quá khứ trở thành đúng hạn.

### 13.15. Thiếu quyền truy cập hoặc mất evaluator bị hiểu nhầm là zero gap

Nếu query chỉ được phép xem tenant A nhưng metric tự ghi `scope=all-tenants`, expected/observed có thể trông đầy đủ giả. Nếu evaluator tắt, `missing_count=0` vì không có evaluation rows không nói gì về dữ liệu. Cần:

- Access boundary và tenant-scoped manifests đúng.
- Job heartbeat, expected outputs và evaluation-run completion.
- Error status khi query/connector bị từ chối, không dùng zero default.
- Reconciliation giữa rule registry, source inventory và actual runtime.

## 14. Bài thực hành

Các câu sau mặc định dùng snapshot **2026-12-09T12:10:00Z**, window **09:00–12:00 UTC**, source schedules trong mục 4 và **oracle 24 expected slots**. Mỗi mutation/tình huống riêng **không tích lũy** từ câu khác. Trả lời cần ghi **scope, cutoff, denominator, source/event/ingest timestamp và reason code**, không chỉ “PASS/FAIL”.

### Bài 1 — Đọc đúng thời gian và deadline

1. Phân biệt `event_ts,slot_start,slot_end,ingested_at,as_of`.
2. Tính due_at của ORDERS slot11:45 và quyết định nó đã đến hạn chưa lúc12:10.
3. Tính due_at của LEDGER slot11:45 và trạng thái nó lúc12:10.
4. Tính delivery lag và late-beyond-due cho ORDERS11:15.
5. Tính delivery lag và late-beyond-due cho LEDGER10:45.
6. Vì sao `event_age` khác `ingestion_age`?
7. Một event có `event_ts>as_of`, freshness age âm: có nên đánh dấu rất mới không?
8. Vì sao query theo `BETWEEN slot_start AND slot_end` có nguy cơ đếm trùng?
9. Nếu lịch nguồn theo Asia/Ho_Chi_Minh nhưng dữ liệu lưu UTC, cần xử lý boundaries thế nào?

### Bài 2 — Golden fixture và conservation equations

1. Hai nguồn có bao nhiêu expected slots mỗi nguồn và tổng?
2. Xác định due/pending counts cho từng nguồn.
3. Liệt kê mọi MISSING_DUE source/slot.
4. Liệt kê mọi OBSERVED_LATE source/slot.
5. Đếm ON_TIME, LATE, OBSERVED, MISSING và PENDING.
6. Đếm physical receipts, canonical events và verified retries.
7. Tính coverage từng nguồn và toàn bộ, nêu mẫu số.
8. Tính OnTimeAmongObserved và OnTimeAmongDue.
9. Kiểm ba conservation equations `24=20+3+1`, `23=20+3`, `20=18+2`.

### Bài 3 — Freshness, ingestion và gap length

1. Latest valid event timestamp của mỗi nguồn là gì?
2. Tính event age tại12:10 và phân loại với SLA30 phút.
3. Latest canonical ingestion của mỗi nguồn là khi nào?
4. Latest raw ingestion của LEDGER là khi nào? Vì sao khác canonical?
5. Tính canonical/raw ingestion age của LEDGER và giải thích “mới giả”.
6. Có bao nhiêu gap runs trong fixture?
7. Tính start/end/duration của gap ORDERS và LEDGER.
8. Vì sao ORDERS FRESH vẫn không được coi timeline complete?
9. Vì sao LEDGER event STALE dù vừa nhận một receipt?

### Bài 4 — SQL dựng expected grid và anti-join

1. `generate_series` nhận những boundaries nào để sinh đúng12 slot starts cho 09:00–12:00?
2. Nếu dùng end12:00 trực tiếp làm điểm cuối, sẽ tạo bao nhiêu starts?
3. Vì sao dùng `LEFT JOIN expected_slots→canonical` thay `INNER JOIN`?
4. `due_at>as_of` được kiểm trước `event_id IS NULL` nhằm tránh lỗi gì?
5. Vì sao một late event phải được đưa vào observed coverage?
6. Mục đích của `identity_profile` và `DISTINCT ON` là gì?
7. Nếu `payload_variants>1`, có được tự chọn bản đầu tiên và coi PASS không?
8. Vì sao `COUNT(*) FILTER (WHERE slot_state='MISSING_DUE')` đúng hơn chỉ đếm raw exceptions?
9. Trong query `due_coverage_pct`, vì sao dùng `NULLIF(due_slots_n,0)`?
10. Vì sao SQL `NOT IN` với subquery có NULL có thể làm mất missing IDs?

### Bài 5 — SQL islands, LAG và nhóm gaps

1. Viết bảng ba MISSING_DUE slots của fixture.
2. Dùng `ROW_NUMBER()` và `slot_start−sequence_n×15min` để xác định island keys.
3. Vì sao ORDERS 09:45/10:00 thuộc cùng một gap?
4. Vì sao LEDGER10:30 là một gap khác?
5. Viết expected output của `GROUP BY source_name,island_key`.
6. Nếu có thêm ORDERS10:30 missing nhưng10:15 observed, ORDERS có bao nhiêu gap runs?
7. Vì sao `LAG` của missing slots cần so với expected interval?
8. Nếu schedule bỏ slot10:00 hợp lệ, có nên coi missing09:45 và10:15 là gián đoạn liên tiếp không?
9. Vì sao LEDGER11:45 không được nối vào bất kỳ gap nào lúc12:10?

### Bài 6 — Java 17 và độc lập oracle

1. Chương trình `TimelineQualityDemo` dự kiến in bao nhiêu source summary và gap rows?
2. Vì sao Java dùng `Instant`/`Duration` thay cộng string timestamp?
3. Những record keys nào có thể dùng để phân biệt source event identity với physical receipt?
4. Vì sao `checkPerSlotOracle` cần nêu đủ24 trạng thái?
5. Nếu Java đếm thêm retry ledger10:45 như một logical event, oracle nào fail?
6. Nếu retry ledger lúc12:04 được dùng làm newest canonical ingestion, kết quả nào thay đổi sai?
7. Nếu event payload khác dưới cùng event ID/version, chương trình có nên chọn latest receipt không?
8. Vì sao chạy lại với `Instant.now()` sẽ phá tính tái lập?
9. Java demo có chứng minh production source manifest đáng tin không?

### Bài 7 — Watermark, late arrivals và corrections

1. Phân biệt arrival grace và event-time watermark.
2. Nếu checkpoint ORDERS09:45 đến lúc13:00, kết quả historical R1 và current R2 khác nhau thế nào?
3. Tính late_by của backfill ORDERS09:45 ingested13:00 với grace10.
4. Nếu source sửa event11:15 sang slot11:00 ở revision mới, phải reconcile những slots nào?
5. Vì sao không dùng `MAX(event_ts_seen)` để bỏ các events cũ đến muộn?
6. Một source nghỉ ngày chủ nhật, muốn tránh false gap cần thông tin gì?
7. Khi producer gửi một signed empty manifest, có thể có expected-zero business events không?
8. Nếu watermark chậm vì một partition idle, có nên tự cho tất cả windows PASS không?
9. Vì sao phải giữ cả current state và historical as-of evaluations?

### Bài 8 — Monitoring và release gates

1. Thiết kế rule set yêu cầu no gaps, freshness≤30m và nhận late events để cảnh báo.
2. ORDERS và LEDGER sẽ vi phạm gates nào?
3. Vì sao “latest ingest 4 phút trước” không đủ để chấp nhận ORDERS?
4. Với source có0 expected đã được xác nhận, `due coverage=0/0` nên biểu diễn thế nào?
5. Khi source manifest unavailable, decision nào an toàn?
6. Khi source observed đủ nhưng rule evaluator không chạy, có được công bố data PASS không?
7. Làm sao dedupe alerts của cùng một 30-minute gap?
8. Khi incident đã ACK nhưng chưa backfill, outcome MISSING_DUE có được sửa thành PASS không?
9. Nếu consumer được phép release exception, phải lưu những facts gì?

### Bài 9 — Các tối ưu SQL và bẫy sản xuất

1. Một query theo `DATE(ingested_at)` có thể bỏ late event thuộc hôm trước như thế nào?
2. Vì sao tạo expected grid cho tất cả tenants×all years mỗi phút không nên?
3. Trên `EXPLAIN (ANALYZE,BUFFERS)` cần đọc những chỉ số nào?
4. Vì sao `COUNT(DISTINCT event_id)` không đủ chứng minh canonical identity khi có CDC?
5. Nếu hai partitions có một gap trải qua boundary, local `MAX(gap_length)` có thể sai thế nào?
6. Nếu `source_manifest` và receipts được đọc ở snapshots khác nhau, kết quả có đáng tin không?
7. Tại sao `ingested_at<=as_of` chưa đủ tái dựng MVCC commit-at-as-of?
8. Nếu source tenant A không có events nhưng data chỉ được phép đọc A, có được tuyên bố gap toàn tổ chức không?
9. Cần dùng những keys nào để upsert per-slot current state idempotently?

### Bài 10 — Thiết kế hệ thống DATA_QUALITY thực tế

Một pipeline gồm ORDER_API, CDC_LEDGER, REFERENCE_CUSTOMER và Java validators, có batch hằng ngày và events gần thời gian thực, đa tenant, business timezone khác nhau. Hãy:

1. Thiết kế schema expected schedule/manifest có version và calendar/holiday support.
2. Đề xuất source-time/ingestion-time/processing-time fields và cách xử lý clock skew.
3. Viết SQL outline cho expected grid, canonical receipts, LEFT JOIN và per-slot status.
4. Đề xuất query tìm contiguous gaps kể cả scheduled maintenance.
5. Phân biệt source presence, due-slot coverage, delivery lateness và rule evaluation coverage.
6. Xác định điểm dùng `NOT_EVALUATED_REFERENCE_UNAVAILABLE` thay vì FAIL/ PASS.
7. Thiết kế watermark/late/correction handling có replay/retraction và audit.
8. Đặt ít nhất ba stop/rollback criteria cho một phiên bản SQL tối ưu mới.
9. Đề xuất ít nhất20 metadata fields cho evaluation/gap evidence record.
10. Thiết kế dashboard và runbook cho một source FRESH nhưng mất nhiều slots.

## 15. Đáp án và hướng dẫn giải

### 15.1. Bài 1 — Timestamp, deadline và timezone

1. `event_ts` là mốc business/source phát sinh; `slot_start/slot_end` là khoảng schedule mà một checkpoint đại diện; `ingested_at` là thời điểm receipt vào kho; `as_of` là thời điểm evaluation snapshot được diễn giải. Chúng không đồng nghĩa dù cùng kiểu `timestamptz`.
2. ORDERS11:45: slot_end12:00, grace10 phút ⇒ **due_at12:10 UTC**. Tại as-of12:10, điều kiện `due_at<=as_of` đúng ⇒ **đã đến hạn**; bản tin original lúc12:03 ⇒ **OBSERVED_ON_TIME**.
3. LEDGER11:45: slot_end12:00, grace20 phút ⇒ **due_at12:20 UTC**. Tại12:10 chưa hạn, không có event ⇒ **PENDING_NOT_DUE**, **không** MISSING.
4. ORDERS11:15: event_ts11:20, ingested12:06 ⇒ delivery lag **46 phút**. Due11:40 ⇒ late beyond deadline **26 phút**.
5. LEDGER10:45: event_ts10:50, ingested12:00 ⇒ delivery lag **70 phút**. Due11:20 ⇒ late beyond deadline **40 phút**.
6. `event_age` đo tuổi mốc sự kiện mới nhất; `ingestion_age` đo thời gian từ receipt canonical mới nhất đến as-of. Một bản tin cũ đến muộn có thể làm ingestion age rất nhỏ mà event age vẫn lớn.
7. Không. Event timestamp tương lai quá clock-skew allowance là **INVALID_FUTURE_EVENT**, không tự quy age âm thành0 hoặc FRESH; phải điều tra timezone/clock/source.
8. `BETWEEN` bao gồm cả start và end, nên event đúng10:15 có thể rơi vào hai slots `[10:00,10:15]` và `[10:15,10:30]`. Dùng half-open `>=start AND <end`.
9. Lịch nghiệp vụ theo `Asia/Ho_Chi_Minh` phải đổi từng boundary thành **UTC instant** có zone ID/schedule version; data storage/SQL dùng `timestamptz` và không phụ thuộc session timezone. Với nguồn đa quốc gia cần xử lý DST ở các zones có chuyển giờ.

### 15.2. Bài 2 — Exact golden counts và mẫu số

| Metric | ORDERS_API | LEDGER_SYNC | Total |
|---|---:|---:|---:|
| Expected slots | 12 | 12 | **24** |
| Due slots | 12 | 11 | **23** |
| Pending slots | 0 | 1 | **1** |
| Observed due canonical | 10 | 10 | **20** |
| Missing due | 2 | 1 | **3** |
| On-time | 9 | 9 | **18** |
| Late | 1 | 1 | **2** |
| Physical receipts | 11 | 11 | **22** |
| Canonical logical events | 10 | 10 | **20** |
| Verified retries | 1 | 1 | **2** |

Ba `MISSING_DUE`: **ORDERS09:45, ORDERS10:00, LEDGER10:30**. Hai `OBSERVED_LATE`: **ORDERS11:15, LEDGER10:45**. Một `PENDING_NOT_DUE`: **LEDGER11:45**.

Coverage:

\[
\begin{aligned}
C_{\text{orders}}&=10/12=83{,}333\ldots\%,\\
C_{\text{ledger}}&=10/11=90{,}909\ldots\%,\\
C_{\text{overall}}&=20/23=86{,}9565\ldots\%.
\end{aligned}
\]

On-time among observed = **18/20=90%**; on-time among expected due = **18/23≈78,26%**. Nếu muốn metric “đúng giờ và có mặt trên mọi expected due”, dùng mẫu số23; nếu hỏi “trong các events đã đến có bao nhiêu đúng hạn”, dùng20.

Các phương trình:

\[
\underbrace{24}_{\text{expected}}
=\underbrace{20}_{\text{observed due}}
+\underbrace3_{\text{missing due}}
+\underbrace1_{\text{pending}};
\]

\[
\underbrace{23}_{\text{due}}
=20+3;\qquad
\underbrace{20}_{\text{observed due}}
=18+2.
\]

Đây là các **invariants của fixture** vì không có unexpected/conflicted events; production có thể cần categories bổ sung và không được tự cắt bỏ exceptions khỏi tổng mà không ghi evidence.

### 15.3. Bài 3 — Freshness và gap runs

| Giá trị | ORDERS_API | LEDGER_SYNC |
|---|---|---|
| Latest canonical event_ts | **11:50** | **11:35** |
| Event age tại12:10 | **20m** | **35m** |
| Threshold30m | FRESH | STALE |
| Latest canonical ingestion | **12:06** | **12:00** |
| Canonical ingestion age | **4m** | **10m** |
| Latest raw ingestion | **12:06** | **12:04** |
| Raw ingestion age | **4m** | **6m** |

LEDGER raw retry10:45 đến12:04, mới hơn bản chính lúc12:00, nên **MAX(raw ingested_at)** cho age6m. Đây là một độ mới của **delivery activity**, không phải sự kiện mới trong dữ liệu nghiệp vụ.

Hai gap runs:

```text
ORDERS_API: [09:45,10:15)  → 2 slots ×15m = 30m
LEDGER_SYNC: [10:30,10:45) → 1 slot  ×15m = 15m
```

ORDERS FRESH do latest event11:50 cách as-of20m, nhưng vẫn thiếu09:45/10:00, vì **MAX không chứng minh continuity**. LEDGER STALE do last event11:35 cách as-of35m dù original ingestion lúc12:00 (do một event cũ late); ingestion age nhỏ không làm event-time age nhỏ.

### 15.4. Bài 4 — Expected-grid SQL và anti-join

1. Với một source, `generate_series('09:00Z','11:45Z',INTERVAL '15 minutes')` cho **12 slot starts**.
2. Nếu end của `generate_series` là12:00Z và chia hết15 phút, nó bao gồm slot start12:00 ⇒ **13 starts**, sai với window nửa mở [09:00,12:00).
3. `LEFT JOIN` từ expected giữ cả các rows expected nhưng không có observation; `INNER JOIN` làm **các missing slots biến mất khỏi kết quả**.
4. Kiểm `due_at>as_of` trước khi đánh missing để không tạo false positive cho **LEDGER11:45**, vốn mới đến hạn12:20.
5. Late event vẫn là một canonical observation. Nếu loại khỏi `observed_due_n`, coverage sẽ giảm sai và không còn phân biệt missing versus late.
6. `identity_profile` đếm receipts và payload variants cho cùng source/event/version; `DISTINCT ON` chọn earliest valid receipt theo ingestion timestamp, không nhân một logical event thành hai; payload conflict cần được báo riêng.
7. Không. Payload conflict là input integrity issue, cần **quarantine/HOLD**, không tự chọn bản “đến đầu tiên” và gọi hợp lệ.
8. `COUNT(*) FILTER (WHERE slot_state='MISSING_DUE')` tính trên **expected-grid rows đã được phân loại**. Raw exceptions có thể chỉ ghi các events đã nhận, không thể đại diện source slot mất hẳn.
9. `NULLIF(due_slots_n,0)` ngăn chia0. Khi expected due0 có source manifest hợp lệ, rate là **N/A/NOT_APPLICABLE**, không tự100%; nếu chưa có expected manifest thì **UNKNOWN_EXPECTED**, không tự zero.
10. `NOT IN` với observed subquery chứa NULL có thể trả UNKNOWN trên nhiều expected keys; `NOT EXISTS`/`LEFT JOIN` tránh bẫy đó khi join theo key đã được validate và có rule null riêng.

### 15.5. Bài 5 — Gap islands và lịch kỳ vọng

```text
missing input sorted by source:
LEDGER_SYNC 10:30
ORDERS_API 09:45
ORDERS_API 10:00
```

Với `ROW_NUMBER` theo source:

| Source | Missing slot | sequence_n | Island key = slot_start − n×15m |
|---|---|---:|---|
| ORDERS_API | 09:45 | 1 | 09:30 |
| ORDERS_API | 10:00 | 2 | 09:30 |
| LEDGER_SYNC | 10:30 | 1 | 10:15 |

ORDERS có cùng island key và hai slots cách đúng15 phút, nên một gap **[09:45,10:15), 30m**. LEDGER thuộc source khác nên gap riêng **[10:30,10:45),15m**.

Nếu thêm ORDERS10:30 missing nhưng10:15 vẫn observed, ORDERS có **hai gap runs**: [09:45,10:15) và[10:30,10:45). Tổng toàn hai sources thành **ba runs** (thêm LEDGER10:30).

`LAG` của missing starts so `slot_start = previous_missing + interval` để biết contiguous trong schedule cố định. Nếu schedule **bỏ 10:00 hợp lệ**, ORDERS09:45 và10:15 có thể được coi **liền nhau theo expected-row order**, dù cách nhau30 phút thực; phải định nghĩa gap theo **schedule adjacency**, không chỉ phép trừ timestamps.

LEDGER11:45 có `due_at12:20>as_of12:10`, nên **PENDING**, không có mặt trong `missing_due` input và không nối vào run nào. Nếu tương lai đến hạn mà vẫn vắng, một evaluation mới có thể đưa nó vào missing runs.

### 15.6. Bài 6 — Java oracle và idempotency

1. Chương trình dự kiến in **hai source summary lines**, một all-totals line, hai source freshness lines, **hai GAP lines** và một dòng PASS; Java source summary có expected/due/observed/missing/pending/on-time/late/raw/canonical.
2. `Instant` là mốc thời gian tuyệt đối UTC, `Duration` biểu diễn hiệu/chu kỳ; tránh cast string và nhầm local timezone. Nhưng vẫn cần source clock/skew validation.
3. Event identity giả là `source_name+event_id+event_version`, gắn `slot_start` trong object; physical receipt có `receipt_id` khác nhau cho original/retry. Production còn cần tenant/source offset/payload digest và revision authority.
4. Oracle liệt kê **12 trạng thái ORDERS và12 LEDGER** để bắt lỗi phân loại sai dù tổng count tình cờ đúng. Tổng số chỉ là một lớp assertion bổ sung.
5. Nếu retry LEDGER10:45 bị đếm như event mới, `canonicalEvents()==20` hoặc per-source `canonicalN==10`/retry count sẽ FAIL; một phép SUM/check downstream có thể bị nhân.
6. Dùng raw receipt12:04 thay canonical12:00 làm LEDGER ingestion age thành6 phút thay vì10; check `LEDGER_INGEST_AGE` phải FAIL dù latest event age vẫn35.
7. Không. Cùng source/event/version mà payload khác cần **IDENTITY_PAYLOAD_CONFLICT**, kiểm revision/LSN, không chọn latest receipt tùy ý.
8. `Instant.now()` đổi as-of theo giờ chạy, làm PENDING chuyển MISSING, age tăng và window visibility thay. Golden test phải cố định as-of.
9. Không. Hard-coded 12 slots/source là **fixture schedule**, không chứng minh producer thật có hợp đồng tương tự hoặc manifest đã commit. Production phải kiểm nguồn expected độc lập.

### 15.7. Bài 7 — Watermark, backfill và correction

1. **Arrival grace** đặt hạn giao checkpoint theo slot. **Watermark** biểu diễn tiến độ event-time của streaming engine để quản lý windows/late events; chúng có thể có các tham số và authority khác nhau.
2. Historical R1 as-of12:10 có ORDERS09:45=MISSING_DUE; nếu backfill lúc13:00, current R2 as-of13:05 có ORDERS09:45=OBSERVED_LATE. Cần giữ cả hai evaluations, không ghi đè R1.
3. ORDERS09:45: slot_end10:00, grace10 ⇒ due10:10. Ingest13:00 ⇒ late **2 giờ 50 phút =170 phút**.
4. Nếu một revision chuyển event11:15→11:00, phải cập nhật coverage của **cả slot11:15 (mất event có thể thành missing)** và **slot11:00 (có thể nhiều events/identity conflict)**, cùng downstream time-window aggregates.
5. `MAX(event_ts_seen)` chỉ phản ánh mốc lớn nhất, events cũ có thể đến out-of-order và vẫn thuộc expected slots. Lọc bỏ chúng sẽ che late recovery và tạo gaps giả.
6. Calendar có timezone và `holiday/working-days` theo version, planned maintenance approval và effective interval; expected grid chỉ tạo các slots hợp lệ theo schedule.
7. Có. Producer có thể gửi **signed empty manifest** để xác nhận một business window thật sự expected-zero; cần source authority và không nhầm với source outage không có manifest.
8. Không. Watermark bị kẹt/partition idle có thể làm windows không final; phải báo pending/unknown và kiểm source+runner health, không tự PASS.
9. Current state phản ánh dữ liệu đã backfill/correct, historical as-of lưu SLA breach và consumer đã thấy gì tại thời điểm đó. Hai loại evidence hỗ trợ audit/RCA, không loại trừ nhau.

### 15.8. Bài 8 — Metrics và release gates

Với policy ví dụ:

```text
freshness_limit = 30 minutes
missing_due_slots_allowed = 0
late events trigger findings and alert (not silently removed)
source expected manifest and DQ evaluator must be ready
```

- **ORDERS:** `FRESH_EVENT_TIME` vì event age20m, nhưng `FAIL_SOURCE_GAP` vì thiếu hai due slots, một gap30m; có `OBSERVED_LATE` cho slot11:15. **HOLD** nếu rule gap là CRITICAL.
- **LEDGER:** `STALE_EVENT_TIME` do age35m>30m, `FAIL_SOURCE_GAP` vì thiếu slot10:30, `OBSERVED_LATE` slot10:45 và **PENDING_NOT_DUE** cho11:45. **HOLD** nếu required controls CRITICAL.

Vì latest ingestion của ORDERS ở12:06 (4 phút trước as-of) chỉ là **một observation** không chứng minh các slots 09:45/10:00 đã có mặt, không đủ mở gate.

Nếu manifest hợp lệ nói **expected due=0**, coverage `0/0` là **NOT_APPLICABLE/EXPECTED_EMPTY**, không chia0 hay tự100%. Nếu manifest unavailable, phải **UNKNOWN_EXPECTED/NOT_EVALUATED**, và critical publication **HOLD**.

Nếu source đã có10/10 checkpoints nhưng rule evaluator chưa hoàn thành bất kỳ evaluation nào, **SOURCE_PRESENT** có thể đúng nhưng **RULE_NOT_EVALUATED**; không được ghi PASS cho các dimensions dependent.

Alert dedupe có thể dùng `(source,tenant,gap_start,schedule_version,rule_id)`, cập nhật một incident active khi gap dài hơn, giữ `as_of` history. ACK chỉ nói alert đã được đọc, **không đổi missing finding thành PASS**.

Nếu có scoped exception, ghi **reason, affected source/tenant/slots, duration, decision/approver authority, fallback, consumer impact, evidence và expiration**. Không làm lệch dữ liệu lịch sử hoặc bỏ qua watchdog.

### 15.9. Bài 9 — SQL performance và snapshots

1. `DATE(ingested_at)` chọn theo lúc receipt vào kho. Một event business ngày trước nhưng đến hôm sau sẽ biến mất khỏi query hôm trước dù source event time thuộc ngày đó, tạo gap giả.
2. Expected grid toàn tenants×years rất lớn, gây CPU/memory/I/O; dùng **scope/window đang đến hạn, active schedules và late lookback**, nhưng không cắt source chỉ vì không có observed events.
3. Xem `Index Cond`, `Filter`, partitions pruned, actual rows/loops, buffer reads/hits, query execution/plan times, memory/spills và network của connector; `EXPLAIN ANALYZE` thực thi query nên cần môi trường/load budget.
4. `COUNT(DISTINCT event_id)` có thể gộp các source revisions hợp lệ hoặc bỏ payload conflict và source/tenant scopes, không tự là canonical source-of-truth. Cần identity/version/source commit contract.
5. Nếu một gap liên tiếp băng qua hai partition boundaries, mỗi partition có local gap length nhỏ; lấy `MAX(local_length)` bỏ qua đoạn nối, **underestimate gap tổng**. Cần prefix/suffix gap metadata và merge hoặc group global expected slots.
6. Không. Expected và observed phải theo **snapshot/cutoff version tương thích**. Đọc hai snapshots khác nhau có thể gây missing/late giả hoặc làm biến mất errors do concurrent backfills.
7. `ingested_at` có thể là timestamp do ứng dụng ghi hoặc được backfill; một row commit sau `as_of` vẫn có `ingested_at<=as_of`. Muốn historical as-of cần **MVCC/commit-time/event ledger/snapshot identity**.
8. Không. Tenant-scoped evidence không chứng minh quality toàn tổ chức; cần quyền truy cập thích hợp và expected manifests của mọi tenants trong phạm vi. Không dùng service account vượt quyền không kiểm soát.
9. Current-view upsert key có thể gồm `environment,source,tenant,schedule_version,slot_start,logical_event_contract_version`; history thêm `run_id,as_of,source_snapshot,rule_version`. Ghi alert idempotency và event lineage.

### 15.10. Bài 10 — Thiết kế production cho nhiều nguồn

**(1) Schedule/manifest schema:** 

```text
schedule_id,source_system,tenant_scope,dataset_id
effective_from,effective_to,schedule_version
slot_interval,window_start,window_end,time_zone_id
arrival_grace,event_freshness_sla,publication_sla
working_calendar_version,holiday_policy
approved_exclusions,maintenance_window_ref
expected_partition_manifest,expected_count_or_event_ids
source_snapshot_id,manifest_signed_at,owner
```

Lịch batch hàng ngày và realtime cần contract riêng; không áp 15-minute grid cứng cho mọi nguồn. Approved maintenance có scope/timebox, không tự điều chỉnh lịch đã chấm trong quá khứ.

**(2) Temporal/clock schema:** lưu `event_ts,source_commit_ts,received_at,ingested_at,processed_at,published_at,as_of,slot_start,slot_end,due_at`, timezone origin và clock-skew policy. Normalize to UTC instants khi so timestamps; không tự lấy một event tương lai làm latest valid data.

**(3) SQL outline:**

```sql
WITH
expected AS (
  -- generate approved slots from schedule/manifest,
  -- including those with no received records
  SELECT source_name,tenant_id,slot_start,slot_end,due_at
  FROM approved_expected_slots
  WHERE snapshot_id=:manifest_snapshot
),
canonical AS (
  -- read raw receipts visible as-of and resolve
  -- event ID/version/payload conflicts BEFORE metrics
  SELECT source_name,tenant_id,slot_start,
         event_id,event_ts,first_ingested_at
  FROM verified_canonical_events
  WHERE snapshot_id=:source_snapshot
),
status AS (
  SELECT e.source_name,e.tenant_id,e.slot_start,
    CASE
      WHEN e.due_at>:as_of THEN 'PENDING_NOT_DUE'
      WHEN c.event_id IS NULL THEN 'MISSING_DUE'
      WHEN c.first_ingested_at>e.due_at
        THEN 'OBSERVED_LATE'
      ELSE 'OBSERVED_ON_TIME'
    END AS slot_state
  FROM expected AS e
  LEFT JOIN canonical AS c
    ON c.source_name=e.source_name
   AND c.tenant_id=e.tenant_id
   AND c.slot_start=e.slot_start
)
SELECT * FROM status;
```

Đây là **outline trên các bảng hợp đồng giả định**, không phải query chạy độc lập; mục5 là bản `VALUES/generate_series` tự chứa. Production cần xử lý source nào có nhiều logical events trên một slot bằng grouping/bridge contract, đảm bảo không nhân output.

**(4) Gap detection:** từ statuses lọc `MISSING_DUE`, group theo source/tenant/schedule và expected-slot adjacency; dùng `LAG`/islands hoặc một gap-state machine. Với maintenance break, adjacency cần dựa trên **thứ tự expected calendar**, không nối qua các periods không yêu cầu theo timestamp đơn thuần.

**(5) Bốn metric khác nhau:** source presence = expected source IDs/partitions có mặt; due-slot coverage = canonical due observed/expected due; delivery lateness = received after due; evaluation coverage = DQ evaluator xử lý/applicability outcomes của expected/observed. Một metric tốt không thay ba metric còn lại.

**(6) Reference unavailability:** nếu CUSTOMER_REFERENCE chưa final, referential/accuracy rules trả `NOT_EVALUATED_REFERENCE_UNAVAILABLE` và pipeline HOLD/fallback theo policy; không biến unknown customer thành confirmed invalid hoặc PASS tùy tiện. Source timeliness checks có thể độc lập vẫn chạy nếu metadata đủ.

**(7) Late/CDC:** lưu source event/version/offset/commit metadata và bitemporal results; timeline/current view có thể upsert/retract bằng stable key. Keep historical as-of findings; replay impacted slots/consumers khi revision đổi business time hoặc source payload.

**(8) Stop/rollback criteria:** **(a)** exact per-slot oracle mismatch hoặc đổi due/late/missing semantics; **(b)** drop source/tenant/expected partitions/manifest coverage; **(c)** duplicate or future timestamp accidentally counts as valid; **(d)** unexpected late backfill lost because filter; **(e)** critical data published when any required gate fails; **(f)** privacy/tenant leakage.

**(9) Audit metadata hơn20 fields:**

```text
evaluation_run_id,environment,source_name,tenant_id
dataset_id,rule_id,rule_version,schedule_version
expected_manifest_ref,source_snapshot_id,reference_snapshot_id
window_start,window_end_exclusive,slot_start,slot_end,due_at
as_of,evaluated_at,source_commit_cutoff,watermark
event_id,event_version,payload_digest
event_ts,received_at,first_ingested_at,processed_at
expected_slots_n,due_slots_n,pending_slots_n
observed_due_slots_n,missing_due_slots_n
on_time_n,late_n,verified_retry_n,identity_conflict_n
gap_start,gap_end_exclusive,gap_duration
event_age_seconds,ingestion_age_seconds,late_by_seconds
slot_state,evaluation_state,quality_decision
evidence_ref,incident_id,owner,policy_version
```

Không điền giá trị giả cho fields chưa có; dùng `NOT_AVAILABLE`/NULL có lý do và giữ access control.

**(10) Dashboard và runbook:** hiển thị cùng lúc `freshness_age=20m` và **gap30m** của ORDERS, coverage10/12, two missing IDs/times và latest canonical ingestion. Alert đến source owner và ingestion team, tra producer manifest/offset/parse/quarantine, backfill có audit, reconcile data đã công bố và theo dõi source recovery. Chỉ kết luận complete khi expected timeline, DQ rule evaluation và consumer impact đều được xác nhận.

## 16. Checklist triển khai và tổng kết

### 16.1. Checklist trước khi chạy truy vấn timeliness

**A. Khóa ngữ cảnh source và business time**

1. **Tên source/tenant/dataset đúng:** không trộn nhiều scopes có SLA khác nhau.
2. **Schedule có version:** one checkpoint per slot, expected volume hoặc empty business manifest được định nghĩa.
3. **Time zone đúng:** dùng UTC instants cho so sánh và zone ID/calendar phù hợp business schedule.
4. **Window nửa mở:** `[window_start,window_end)` và slot start/end rõ ràng.
5. **Grace theo source:** deadline `slot_end+grace`; không dùng một hằng chung khi nguồn khác hợp đồng.
6. **As-of cố định:** toàn bộ SQL/Java sử dụng một cutoff và source snapshot.
7. **Manifest độc lập:** không lấy observed table làm expected source count.
8. **Ngày nghỉ/maintenance được kiểm:** approved excluded periods có scope, hiệu lực và evidence.
9. **Clock skew/future events có policy:** không dùng timestamp âm tuổi làm FRESH giả.
10. **Expected-empty vs missing-manifest khác nhau:** tránh “0 records nên100%”.

**B. Định danh, kiểm theo slot và độ mới**

11. **Physical receipts khác logical events:** retries được kiểm bằng source/event/version/payload digest.
12. **Identity conflicts có reason code:** không chọn một bản khi payload không nhất quán.
13. **Canonical first arrival đúng:** không dùng retry muộn hơn để làm đẹp last-ingest metric.
14. **Event timestamp hợp lệ:** trong slot/source range hoặc mapping được producer xác thực.
15. **Source visibility theo commit snapshot:** `ingested_at<=as_of` thôi chưa đủ cho historical replay.
16. **Expected grid đủ cả missing slots:** dùng `generate_series`/manifest và `LEFT JOIN`.
17. **Due logic chính xác:** `due_at<=as_of`, phân biệt PENDING/OBSERVED/MISSING.
18. **Late vẫn observed:** ghi `OBSERVED_LATE` riêng khỏi `MISSING_DUE`.
19. **Freshness và ingestion age tách biệt:** `MAX(event_ts)` không thay `MAX(ingested_at)`.
20. **Nguồn thiếu evaluator phải NOT_EVALUATED:** không ghi PASS chỉ vì source có dữ liệu.

**C. Đúng số đếm và gap runs**

21. **Conservation 24=20+3+1** trên fixture; production có taxonomy rộng hơn khi có quarantine/unknown.
22. **Due coverage đúng mẫu số:** `20/23`, không `20/24` nếu có pending.
23. **On-time share phân biệt:** `18/20` trong observed và `18/23` trong due.
24. **Gap grouping đúng source/tenant:** không nối qua ranh giới source hoặc lịch không expected.
25. **Gap start/end nửa mở:** ORDERS `[09:45,10:15)`, LEDGER `[10:30,10:45)`.
26. **Không bỏ leading/trailing gaps:** expected grid có cả slots không có observation.
27. **Không nhầm planned exclusion thành gap:** calendar/schedule adjacency được version hóa.
28. **Không gộp missed deadline và source absence:** backfilled late event vẫn để lại lịch sử SLA breach.
29. **Expected result per-slot:** so source+slot+state, không chỉ totals giống nhau.
30. **SLA đầy đủ:** freshness30m khác delivery grace10m/20m và publication deadline.

**D. Hiệu năng, giám sát và an toàn**

31. **Time predicate SARGable:** filter source/snapshot/window ở storage khi an toàn, giữ late lookback.
32. **Physical plan được kiểm:** `EXPLAIN`, partition pruning, bytes/pages và hiệu năng thực.
33. **No false green do retry:** source heartbeat có thể mới mà event content cũ.
34. **Metrics đủ chủng loại:** expected/due/pending/observed/missing/late/on-time/gap/freshness/evaluator.
35. **Quality gates risk-based:** critical missing/source unknown/reference unavailable có HOLD rõ.
36. **Alerts idempotent:** một gap30m không gây alert storm mỗi phút, vẫn ghi revisions.
37. **Backfill không sửa lịch sử:** current và as-of snapshots/evidence tồn tại song song.
38. **CDC revisions/retractions đúng:** khi event chuyển slot, cập nhật old/new expected slots và metrics.
39. **Tenant privacy được bảo vệ:** logs/evidence/manifests/snapshots có ACL, không lộ raw PII.
40. **RCA/consumer reconciliation đầy đủ:** xử lý dữ liệu đã publish trong khoảng bị thiếu, có owner và signed closure.

### 16.2. Bảng tóm tắt golden fixture

| Câu hỏi | Đáp án chuẩn |
|---|---|
| Thời điểm đánh giá? | **2026-12-09 12:10 UTC**. |
| Khoảng dữ liệu cần kiểm? | **09:00–12:00 UTC**, 15 phút/slot. |
| Nguồn? | **ORDERS_API** grace10m và **LEDGER_SYNC** grace20m. |
| Số expected slots? | **24** =12 mỗi nguồn. |
| Số due slots? | **23** =ORDERS12+LEDGER11. |
| Số pending slots? | **1** =LEDGER11:45, due12:20. |
| Số observed canonical due slots? | **20** =10 mỗi nguồn. |
| Số missing due slots? | **3** =ORDERS09:45, ORDERS10:00, LEDGER10:30. |
| Số on-time/late? | **18 on-time**, **2 late**. |
| Đến trễ vượt deadline? | ORDERS11:15 **26m**, LEDGER10:45 **40m**. |
| Physical receipts / logical events? | **22 / 20**, có2 verified retries. |
| Overall due coverage? | **20/23≈86,96%**. |
| ORDERS latest event age? | **20m → FRESH** theo limit30m. |
| LEDGER latest event age? | **35m → STALE** theo limit30m. |
| ORDERS latest canonical ingestion age? | **4m**. |
| LEDGER canonical/raw ingestion age? | **10m / 6m** (raw retry12:04). |
| ORDERS gap run? | **[09:45,10:15), 30m**. |
| LEDGER gap run? | **[10:30,10:45), 15m**. |
| Có được publish nếu no-missing critical policy? | **Không**, HOLD vì3 missing due slots. |

### 16.3. Năm câu hỏi tự kiểm nhanh

**Câu 1.** Tại12:10, vì sao LEDGER11:45 không là MISSING dù chưa có event?

**Đáp án:** LEDGER có grace20 phút sau slot_end12:00, nên `due_at=12:20>as_of12:10`. Trạng thái là **PENDING_NOT_DUE**. Chỉ ở evaluation mới từ12:20 trở đi nếu vẫn thiếu mới có thể trở thành MISSING_DUE.

**Câu 2.** Vì sao ORDERS có latest event11:50 nhưng vẫn bị gap alert30 phút?

**Đáp án:** Event-age20 phút chỉ chứng minh có một sự kiện tương đối mới, **không** chứng minh các expected slots 09:45/10:00 đã được giao. Gap là **[09:45,10:15)**, một control khác freshness.

**Câu 3.** LEDGER có original ingestion12:00 và retry12:04, dùng raw max timestamp để đo event freshness có đúng không?

**Đáp án:** **Không.** Raw ingestion age6 phút chỉ là hoạt động delivery. Canonical ingestion age10 phút, latest valid event age35 phút ⇒ **STALE** theo event freshness30 phút. Retry không tạo một event mới.

**Câu 4.** Nếu chỉ đếm events đến trước deadline, hệ thống báo observed18 thay vì20. Có đúng coverage không?

**Đáp án:** **Không.** `observed_due_n` phải bao gồm cả2 late events, nên **20/23**. Chỉ số `on_time_n` là18 và có thể công bố `18/20` hoặc `18/23` tùy câu hỏi; không đổi missing_n vì event đến muộn.

**Câu 5.** Sau backfill, một slot trong historical R1 từ MISSING chuyển sang OBSERVED_LATE ở current R2. Có được xóa R1 không?

**Đáp án:** **Không.** R1 là bằng chứng trạng thái đúng tại `as_of` cũ; R2 là trạng thái sau recovery. Giữ lineage, snapshots, actual ingested_at và SLA breach history để audit/consumer correction.

### 16.4. Công thức nhớ nhanh

\[
\begin{aligned}
\mathrm{due\_at}
  &=\mathrm{slot\_end}+\mathrm{source\_grace},\\
\mathrm{event\_age}
  &=\mathrm{as\_of}-\max(\mathrm{valid\ event\_ts}),\\
\mathrm{ingestion\_age}
  &=\mathrm{as\_of}-\max(\mathrm{canonical\ ingested\_at}),\\
\mathrm{due\_coverage}
  &=\frac{\mathrm{observed\_due}}
           {\mathrm{expected\_due}},\\
\mathrm{late\_by}
  &=\max(0,\mathrm{ingested\_at}-\mathrm{due\_at}),\\
\mathrm{gap\_duration}
  &=\mathrm{gap\_end\_exclusive}-\mathrm{gap\_start}.
\end{aligned}
\]

Các mẫu số bằng0 cần trạng thái **N/A/UNKNOWN theo manifest**, không chia0; các thuật toán chấm `event_age` phải từ chối invalid/future timestamps. Phương trình giả định canonical visibility theo snapshot đáng tin và source schedule đúng.

### 16.5. Tổng kết

Bài **“Đo độ mới và phát hiện khoảng trống theo thời gian”** minh họa cách chuyển quy tắc timeliness sang **SQL có expected time grid, source-specific deadline, canonical identity và snapshot cutoff**. Truy vấn `MAX(event_ts)` đo tuổi dữ liệu, `MAX(ingested_at)` đo hoạt động nạp, còn `LEFT JOIN expected→observed` phát hiện các **slots đáng lẽ phải có nhưng chưa đến**. `ROW_NUMBER/LAG` nối các missing slots thành từng **gap run**; `FILTER` giữ riêng đúng giờ, đến trễ, thiếu và chưa đến hạn. Java 17 giúp kiểm **đúng 24 trạng thái theo slot** cùng phép tính freshness/late/gap bằng oracle độc lập.

Trong dữ liệu minh họa, tại **12:10 UTC** có **24 slots dự kiến**, **23 đến hạn**, **20 observations hợp lệ**, **3 thiếu**, **1 chưa đến hạn** và **2 bản tin đến trễ**. **ORDERS_API còn mới theo event time nhưng thiếu một gap30 phút**; **LEDGER_SYNC stale theo event time dù raw receipts trông gần đây**. Điều này cho thấy **freshness, coverage, delivery latency và evaluation health là các hợp đồng bổ trợ, không thể thay thế nhau**.

**Ghi nhớ:** **Một bản ghi mới nhất không chứng minh dòng dữ liệu liên tục và đầy đủ.** Muốn kiểm soát chất lượng ở quy mô lớn, phải biết **nguồn mong đợi gì, hạn khi nào, bản tin nào thực sự đến, bản tin nào chỉ được gửi lại, khoảng nào còn PENDING và lịch sử nào phải giữ khi backfill**. Trong **DATA_QUALITY**, kết hợp **PostgreSQL, Java 17, source manifest, quality gates, monitoring và replay có audit** giúp phát hiện thiếu dữ liệu theo thời gian mà không đổi `NOT_EVALUATED` thành PASS hay để một timestamp mới che mất các khoảng trống nghiêm trọng.
