# Kiểm thử dữ liệu đến muộn, trùng lặp và chạy lại

Một job xử lý luồng vừa đạt đủ `schema_valid=true` và không có lỗi cú pháp JSON, nhưng số đơn của cửa sổ 10:00–10:05 vẫn sai sau một lần khởi động lại. Có thể do event đến muộn sau watermark, một retry được đếm lần thứ hai, một kết quả đã final bị sửa không có revision, hoặc một bản chạy lại theo chính sách mới vô tình ghi đè bản cũ. Những sai lệch này không được phát hiện bằng kiểm tra kiểu dữ liệu đơn thuần.

Bài **“Kiểm thử dữ liệu đến muộn, trùng lặp và chạy lại”** thuộc chương **Kiểm thử chất lượng** của mô-đun **DATA_QUALITY**. Mô-đun đánh giá chất lượng qua **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, đồng thời thực hành profiling, quy tắc và chỉ số chất lượng, phát hiện bất thường, cách ly bản ghi lỗi, giám sát pipeline và SQL/Java. Bài này tập trung vào **phép thử và bằng chứng** cho ba đặc tính có liên hệ nhưng không đồng nghĩa: **late events**, **duplicate deliveries** và **replay/reprocessing**.

> **Nguyên tắc:** Không đánh đồng **giao lại một sự kiện** với **một sự kiện kinh doanh mới**; không đánh đồng **event đến muộn** với **event sai**; và không đánh đồng **chạy lại thành công** với **kết quả được phép thay bản đã công bố**. Kiểm thử phải nêu trước **expected keys, decisions, amounts, revisions** và kiểm trạng thái lưu bền sau retry/crash.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt event time, receipt time, processing time, watermark và thời điểm công bố.
2. Thiết kế tình huống kiểm thử **WINDOW_OPEN**, **LATE_WITHIN_GRACE**, **TOO_LATE**, **UNKNOWN_WATERMARK** và **INVALID_CLOCK**.
3. Kiểm các biên cửa sổ `[start,end)`, dấu bằng tại `end` và `end+grace`, dữ liệu đảo thứ tự và watermark không đơn điệu.
4. Phân biệt **duplicate delivery**, **same-ID payload conflict**, **business duplicate**, **CDC stale update** và **out-of-order event**.
5. Thiết kế idempotency bảo đảm **một business effect** dù có nhiều delivery attempts, retry và crash.
6. Phân biệt **replay nguyên trạng** cùng dữ liệu/chính sách với **re-evaluation** theo rule mới và **restatement** bản đã công bố.
7. Dựng oracle độc lập và kiểm invariant **source manifest→raw unique→accepted/late/quarantine→fact/publication**.
8. Sử dụng PostgreSQL 15+ để seed fixture, đo retry/conflict, phân loại theo captured watermark, đối soát keys/amounts và thử rollback.
9. Viết Java 17+ mô phỏng bộ phân loại và kiểm idempotency mà không phụ thuộc thứ tự truyền tải.
10. Xây ma trận test, metrics, quality gates, incident runbook và bài tập định lượng có đáp án.

## 2. Ba vấn đề khác nhau phải kiểm độc lập

| Hiện tượng | Câu hỏi chính | Ví dụ | Điều không được suy |
|---|---|---|---|
| **Late arrival** | Event còn được nhận vào window hay đã quá hạn? | `event_at=10:02:40`, WM lúc nhận `10:05:15` | Muộn ≠ sai dữ liệu |
| **Out-of-order** | Event đến sau một event có timestamp/sequence lớn hơn trong scope nào? | `10:04:20` đến trước `10:02:40` | Đảo thứ tự ≠ duplicate |
| **Duplicate delivery** | Cùng event identity được gửi bao nhiêu lần? | `E01` ở offset 101 và 107 | Hai deliveries ≠ hai giao dịch |
| **Payload conflict** | Cùng identity nhưng bytes/meaning khác? | `E01` cùng ID, hash khác | Không được chọn bản mới nhất mù quáng |
| **Business duplicate** | Hai event IDs khác nhau cùng biểu diễn một hành động? | Hai charge IDs cùng payment reference | Không suy chỉ từ số tiền bằng nhau |
| **CDC stale update** | Một version cũ tới sau version mới? | `v11` đến sau `v12` | Arrival order ≠ source version order |
| **Replay** | Chạy lại từ checkpoint/raw source để phục hồi hay tái đánh giá? | Replay từ offset cũ | Replay ≠ quyền ghi đè publication |
| **Restatement** | Có công bố revision thay bản final hay không? | `window-r2` supersedes `r1` | Parity PASS ≠ tự động publish |

**Bài kiểm thử phải có các assertion riêng.** Một event có thể vừa **late** vừa **out-of-order** nhưng không duplicate. Một retry của event đã được chấp nhận có thể xảy ra **sau hạn final của window**; kết quả đúng vẫn là **duplicate no-op**, không tạo thêm side output vì thời điểm retry muộn.

### 2.1. Các đồng hồ cần phân biệt

Với event `e`:

\[
\text{arrival lag}(e)=received\_at-event\_at
\]

\[
\text{processing latency}(e)=processed\_at-received\_at
\]

\[
\text{publication latency}(e)=published\_at-event\_at.
\]

**Event time** gán sự kiện vào khoảng nghiệp vụ. **Receipt time** đo khi hệ thống nhận. **Processing time** đo khi operator chạy. **Watermark** là tiến độ event time của operator, không phải wall clock. **Publication time** là lúc dữ liệu đầu ra được commit/consumer đọc được.

Nếu `received_at<event_at` quá mức cho phép, phải kiểm clock skew hoặc semantic timestamp. Không tự chuyển arrival lag âm thành 0 rồi ghi “đến đúng hạn”.

## 3. Hợp đồng thời gian cho fixture W0

Dùng một cửa sổ **tumbling 5 phút**, time zone UTC:

\[
W_0=[10{:}00{:}00,\ 10{:}05{:}00)
\]

\[
W_1=[10{:}05{:}00,\ 10{:}10{:}00).
\]

Event xảy ra **đúng 10:05:00** thuộc **W1**, không thuộc W0. Trong bài, `G=2 phút` là khoảng **allowed lateness/grace tính theo tiến độ watermark sau window end**. Mốc final theo policy:

\[
T_{\mathrm{final}}=end(W_0)+G=10{:}07{:}00.
\]

Dùng **watermark đã ghi nhận ngay trước khi quyết định cho delivery đầu tiên của mỗi unique event**:

| Điều kiện | Decision cho W0 |
|---|---|
| `watermark<10:05:00` | `WINDOW_OPEN` |
| `10:05:00≤watermark<10:07:00` | `LATE_WITHIN_GRACE` |
| `watermark≥10:07:00` | `TOO_LATE` |
| Watermark NULL/không đáng tin | `UNKNOWN_WATERMARK`, chưa thể tự pass |
| Event time nằm quá xa tương lai so receipt | `INVALID_CLOCK`, cách ly/điều tra |

**Quan trọng:** Đó là **quy ước bài học**, không phải cấu hình mặc định cho mọi engine. Một số framework gọi event time trước watermark là late và có semantics riêng cho trigger, late firing, cleanup state hoặc side output. Khi triển khai phải ánh xạ chính sách sang engine và version thực tế.

### 3.1. Grace không phải “arrival lag tối đa 120 giây”

`E03` trong fixture có arrival lag 190 giây, nhưng vẫn nhận trong grace vì **watermark 10:05:15 còn trước 10:07**. Đừng viết phép kiểm:

```text
if received_at - event_at > 120 seconds:
    DROP
```

rồi gọi đó là “allowed lateness=2 phút”; phép kiểm trên đang dùng **arrival lag** chứ không dùng **watermark so với deadline window**.

### 3.2. Watermark là bằng chứng được lưu, không phải tính lại sau

Nếu hôm sau watermark đã tới 11:00 và kiểm lại event của 10:02 bằng watermark hiện tại, bạn sẽ đổi kết luận lịch sử thành `TOO_LATE`. Phải lưu `watermark_at_first_decision, watermark_policy_version, source offsets, evaluation_run, partition progress snapshot`.

Với nhiều partition, watermark hiệu dụng thường do **partition chậm nhất đang hoạt động và đáng tin** ràng buộc; partition idle chỉ được loại theo idle-evidence policy. Không dùng `MAX(watermark_by_partition)` để final sớm, và không để một timestamp nguồn nhiều giờ trong tương lai đẩy watermark khi chưa qua clock-validation gate.

## 4. Fixture xuyên suốt: tám delivery attempts, sáu event IDs

Nguồn `ORDER_API` cung cấp **sáu business events duy nhất** trong W0 của tenant `T1`, mọi event sử dụng **VND minor units**, mỗi event ID biểu diễn đúng **một contribution**. Source manifest `B1` đã chốt và xác minh `expected_unique_events=6`. Giá trị hash `h01`... chỉ là **nhãn fixture**, không phải SHA-256 của bytes thực.

| Event | Event time UTC | First received UTC | Watermark lúc quyết định đầu | Amount minor VND | Phân loại |
|---|---|---|---|---:|---|
| **E01** | 10:01:00 | 10:01:05 | 10:00:40 | 100.000 | WINDOW_OPEN |
| **E05** | 10:01:40 | 10:02:00 | 10:01:00 | 50.000 | WINDOW_OPEN |
| **E02** | 10:04:20 | 10:04:22 | 10:03:55 | 200.000 | WINDOW_OPEN |
| **E03** | 10:02:40 | 10:05:50 | 10:05:15 | 150.000 | LATE_WITHIN_GRACE |
| **E06** | 10:04:59 | 10:06:30 | 10:06:20 | 120.000 | LATE_WITHIN_GRACE |
| **E04** | 10:03:30 | 10:07:15 | 10:07:05 | 80.000 | TOO_LATE |

Watermark trong bảng được ghi **trước khi xử lý event** và có thể tiến lên do các event khác của stream **không được liệt kê**. Không giả định nó được sinh bằng cách lấy max của chính sáu events.

### 4.1. Hai lần giao lại sau final

Nguồn gửi thêm **hai delivery attempts** hợp lệ:

| Attempt | Event ID | Received | Watermark lúc retry | Payload hash |
|---|---|---|---|---|
| D07 | E01 | 10:07:30 | 10:07:25 | h01, giống D01 |
| D08 | E03 | 10:08:00 | 10:07:55 | h03, giống D04 |

Điểm kiểm quan trọng:

- E01 đã được chấp nhận ở `WINDOW_OPEN`, E03 đã được chấp nhận ở `LATE_WITHIN_GRACE`.
- D07/D08 có watermark sau final, **nhưng là retry cùng business event identity/hash**.
- Đúng logic **dedup trước reclassification** → `DUPLICATE_NOOP`, **không tạo hai TOO_LATE events mới**.
- Nếu D07 hoặc D08 có cùng ID nhưng **payload khác**, đó là `BLOCK_PAYLOAD_CONFLICT`, không phải retry no-op.
- Source offset có thể khác trên retries; **offset khác không tự chứng minh event ID mới**.

### 4.2. Oracle độc lập cho fixture B1

```text
source manifest expected unique = 6

receipt:
  delivery_attempts = 8
  unique_event_ids  = 6
  identical_retries = 2
  payload_conflicts = 0

window decisions, first unique events:
  WINDOW_OPEN        = {E01,E05,E02}      count 3
  LATE_WITHIN_GRACE  = {E03,E06}          count 2
  TOO_LATE           = {E04}              count 1

fact:
  accepted unique IDs = {E01,E02,E03,E05,E06}
  published rows      = 5
  accepted total VND  = 620000

durable late side output:
  {E04} amount_minor=80000

raw unique W0 amount = 700000
raw = accepted + too_late = 620000 + 80000
```

**Không làm phép cộng tiền giữa currency khác nhau.** Trong fixture tất cả là VND nên đối soát số tiền thuận tiện; khi nhiều currency, cần so theo currency trước khi tính một lượng tổng đã quy đổi theo FX contract.

### 4.3. Chỉ số kỳ vọng

\[
\text{receipt coverage}=\frac{6}{6}=100\%
\]

\[
\text{duplicate delivery share}
=\frac{8-6}{8}=25\%
\]

\[
\text{late-within-grace share}
=\frac{2}{6}=33.33\%
\]

\[
\text{too-late share}
=\frac{1}{6}=16.67\%.
\]

**Báo mẫu số:** hai lần giao lại chiếm **2/8 delivery attempts**, còn trạng thái của window được đo trên **6 unique events**. Nếu ai đó dùng mẫu số 8 cho too-late, tỷ lệ không còn mô tả đúng số business events. Các tỷ lệ này chỉ dùng cho fixture nhỏ, **không phải ngưỡng SLA production**.

## 5. Phát hiện đảo thứ tự không giống phát hiện late

Xét **chỉ các unique events**, theo thứ tự nhận đầu tiên:

```text
E01  event_at=10:01:00  running max before = none
E05  event_at=10:01:40  running max before = 10:01:00
E02  event_at=10:04:20  running max before = 10:01:40
E03  event_at=10:02:40  running max before = 10:04:20
E06  event_at=10:04:59  running max before = 10:04:20
E04  event_at=10:03:30  running max before = 10:04:59
```

Theo phép đo `event_at < previous_max_event_at` trên cùng partition, **E03 và E04** là out-of-order: `2/6≈33.33%`. E06 đến muộn trong grace nhưng **không out-of-order so với running max**. Không cộng hai tỷ lệ rồi gọi là một loại lỗi.

### 5.1. Chọn phạm vi so thứ tự

- **Per partition + event time:** đo disorder quan sát tại operator.
- **Per entity + source sequence:** phát hiện stale update có nguy cơ ghi đè state.
- **Global across partitions:** thường **không có thứ tự total**; không tạo lỗi giả bằng cách so offsets của hai partitions khác nhau.

Dùng `LAG(event_at)` chỉ so với **một record ngay trước** có thể bỏ sót các event vẫn nằm sau **running max** nhưng lớn hơn record kề trước. Khi cần kiểm **trễ của một phiên bản nghiệp vụ**, hãy dùng source version/LSN đáng tin, không dựa duy nhất vào timestamp.

## 6. Identity và idempotency: điều kiện cần cho retry an toàn

Một event delivery cần tối thiểu:

```text
tenant_id, source_system, event_id
source_partition, source_offset
producer_event_version / transaction_id (nếu có)
payload_hash_of_original_bytes
event_at, received_at, watermark_at_decision
schema_version, semantic_version
business_key, source_entity_version (nếu dùng CDC)
```

### 6.1. Các loại “giống nhau” phải tách riêng

| Trường hợp | Đánh giá | Xử lý |
|---|---|---|
| Same ID, same authoritative payload hash | Duplicate delivery hợp lệ | `DUPLICATE_NOOP` |
| Same ID, **different** payload hash | Identity conflict | **BLOCK/QUARANTINE**, không chọn last-write-wins |
| Different IDs, same amount/time | Chưa đủ bằng chứng duplicate | Không gộp tự động |
| Different IDs, same business operation ID | Có thể là business duplicate | Kiểm contract nghiệp vụ và nguồn authoritative |
| Same entity, smaller source version | Stale update | Audit, không ghi đè current state |
| Same ID, different schema version | Có thể producer correction hoặc conflict | Cần hợp đồng correction có version, audit |

Không dùng `SELECT DISTINCT amount,event_at` để dedup giao dịch. Hai đơn thật có thể cùng số tiền và thời điểm; làm vậy gây **mất dữ liệu hợp lệ**.

### 6.2. Idempotency key cần phù hợp grain

Với fixture, `(tenant_id,source_system,event_id)` nhận diện **business event**. Nếu một event được phép điều chỉnh qua các version, phải thiết kế riêng **event revision identity** và current projection semantics; không tùy tiện đổi idempotency key chỉ để replay không đụng unique constraint.

Với sink aggregates, idempotency key có thể là `(window,group,event_id,contribution_version)` hoặc một **versioned replacement key**; cách chọn phụ thuộc sink nhận **upsert/retraction** hay **delta**.

### 6.3. Thứ tự kiểm tra quan trọng

```text
RAW DELIVERY ATTEMPT
      │
      ├── authenticate & validate source identity
      ├── check event ID + payload hash against durable registry
      │      ├── same ID/hash → DUPLICATE_NOOP
      │      └── same ID/different hash → PAYLOAD_CONFLICT
      ▼
FIRST UNIQUE EVENT
      │
      ├── validate event time & captured watermark
      ├── classify window disposition
      ├── persist one immutable decision
      ▼
ACCEPTED FACT / TOO-LATE SIDE OUTPUT / QUARANTINE
```

Nếu phân loại late **trước** khi kiểm durable event ID/hash, D07/D08 có thể bị tính thành hai `TOO_LATE` giả sau khi watermark đã qua hạn.

## 7. Chạy lại gồm nhiều mục đích khác nhau

| Hình thức | Đầu vào/chính sách | Kỳ vọng |
|---|---|---|
| **Exact replay** | Cùng raw snapshot, schema, rule, captured WM, reference versions | Cùng decisions, keys, values và logical output hash |
| **Recovery replay** | Phát lại deliveries từ offset cũ sau crash | Không mất/nhân business effect |
| **Backfill** | Bổ sung kỳ chưa từng xử lý | Có publication mới cho scope mới, không lẫn scope cũ |
| **Re-evaluation** | Raw cũ, nhưng rule/reference version mới | Có thể ra quyết định khác; ghi new run & diff |
| **Restatement** | Bản lịch sử đã final cần sửa theo approval | Phát **new publication revision**, có `supersedes` |
| **CDC rebuild** | Fold source events theo source version/LSN | Current state bằng oracle, bất kể arrival order |
| **Forensic replay** | Tái hiện quyết định cũ để điều tra | Dùng historical policy/evidence, không chỉnh dữ liệu gốc |

### 7.1. Replay đúng không nhất thiết phát hành thêm

Một **exact replay** có thể chạy hoàn chỉnh và trả `REPLAY_PARITY_PASS`, nhưng **không tạo thêm 5 fact rows** vì chúng đã tồn tại. Đối với sink hiện hành, kỳ vọng:

```text
before retry/replay:
  fact keys = 5
  late output keys = 1
  accepted VND sum = 620000

after retry/replay under identical snapshot/policy:
  fact keys = 5
  late output keys = 1
  accepted VND sum = 620000
  publication revision remains unchanged
  audit attempts/run logs may increase
```

### 7.2. Replay với watermark hiện tại có thể đổi kết luận

Nếu dùng **current watermark** ở ngày sau để phân loại lại E01–E06, tất cả event time của W0 đều có thể được gắn `TOO_LATE`. Đây là lỗi **không tái lập được** quyết định đã công bố.

- **Exact replay:** giữ/khôi phục watermark **theo lần quyết định gốc**, policy version và input sequence.
- **Re-evaluation:** chủ động dùng policy khác, lưu new evaluation ID và reasons.
- **Restatement:** phát revision mới có approval khi có thay đổi dữ liệu cần consumer nhận.

Không được dùng một lần re-evaluation dưới policy mới để âm thầm ghi đè quyết định của run cũ.

### 7.3. Không nhầm “same data” với “same source cutoff”

Nếu source raw snapshot sau một ngày nhận thêm late event, snapshot đó **không giống** bản mà stream đã nhìn thấy trước final. Muốn so deterministic replay, phải **pin source event set/high-water mark, captured watermark/progress, rule/reference versions và time semantics**. Nếu cố ý tính lại với raw cuối kỳ đã đủ, đó là **restatement candidate** hoặc completeness audit, không phải phép thử replay nguyên trạng.

## 8. Các invariants cần kiểm sau mọi lần thử

Với tập raw **unique** `R`, decision categories `A` (accepted), `L` (too-late), `Q` (quarantined-invalid) và `U` (unknown/not assessed):

\[
|R|=|A|+|L|+|Q|+|U|
\]

nếu các nhóm **rời nhau** và mỗi unique event có đúng một **quyết định hiện hành trong run đó**. Fixture: `6=5+1+0+0`.

Với tập fact keys `F` của publication được chọn:

\[
\operatorname{keys}(F)=\operatorname{keys}(A),
\]

và `amount/currency/source` phải khớp theo từng key, không chỉ tổng. Với late side output keys `S_L`:

\[
\operatorname{keys}(S_L)=\operatorname{keys}(L).
\]

Khi replay không thay đổi contract:

\[
\operatorname{canonical\_projection}_{run2}
=
\operatorname{canonical\_projection}_{run1}.
\]

Chỉ so **những cột nghiệp vụ và idempotent effects**; `assessed_at,attempt_id,log_offset` và các metadata của replay có thể khác, không được khiến bản chạy lại bị coi là sai.

### 8.1. Tử số/mẫu số phải rõ

- Source receipt: unique observed / manifest expected.
- Duplicate delivery: extra attempts / all delivery attempts.
- Accepted window coverage: accepted unique / raw unique in the window.
- Too late: too-late **unique** / raw unique eligible.
- Decision coverage: unique events có terminal decision / raw unique.
- Fact key parity: missing/extra/value mismatches theo **event key**.
- Replay parity: số keys/value differences giữa **hai runs đã pin**.
- Recovery: số business effects bị tạo thêm sau retry — kỳ vọng **0**.

**Không gán PASS khi mẫu số không biết.** Nếu manifest chưa được xác minh, trả `UNKNOWN_SOURCE_COMPLETENESS`; không tự tính `COUNT(raw)/COUNT(raw)=100%`.

## 9. Oracle độc lập và cấu trúc bộ kiểm thử

Một test suite thực tế nên có các lớp:

```text
TEST FIXTURE / ORACLE (được review độc lập)
  manifest, raw attempts, expected terminal decisions,
  expected accepted event IDs and amount,
  expected late side output, expected publication revision
            │
            ▼
TEST RUNNER
  real adapter / broker or contract mock
  real PostgreSQL/transaction/outbox in isolated environment
  controllable watermark & crash/failure injection
            │
            ▼
POST-RUN ASSERTIONS
  source unique+conflict counts
  first-arrival decisions & captured watermark
  accepted/late/invalid/unknown keys
  fact values and side-output completeness
  exact replay parity, idempotency, version monotonicity
  consumer readiness separate from test execution
```

**Golden output không được sinh bằng chính implementation đang thử**; nếu pipeline đang sai và oracle gọi lại cùng hàm thì test sẽ xanh giả. Với fixture B1, lập expected decision mapping **trước** khi chạy integration.

### 9.1. Những metadata phải pin

```text
test_run_id, test_case_id, code_commit
tenant_id, source_system, source_snapshot_id
source manifest and expected partition inventory
event identity namespace and payload fingerprint
schema_version, rule_version, semantic_version
watermark_strategy_version, grace_duration
captured_watermark_per_first_unique_event
reference_snapshot_id, currency and unit contract
window_start/window_end, evaluation_generation
publication_id, revision, supersedes
expected/actual key sets, reasons and currency totals
test database ID and migration version
```

### 9.2. Unit test khác integration test

- **Unit test** phân loại một event theo `WM/end/grace` với đồng hồ cố định.
- **Contract test** xác thực source event ID, hash, schema, correction/CDC version.
- **Integration test** chạy ingestion + PostgreSQL thật, kiểm transaction, uniqueness và side output.
- **Recovery test** inject lỗi trước/sau DB commit, broker retry, xác minh durable state.
- **End-to-end test** kiểm cả publication revision và consumer ACK/visibility.
- **Production monitoring** quan sát nguồn thiếu, watermark đứng, tỷ lệ late, retry storm, restatement backlog.

Đừng tuyên bố đã kiểm transaction khi chỉ chạy một `HashMap`. Nhưng **mô phỏng trong bộ nhớ** rất hữu ích để định nghĩa oracle thuần túy và kiểm biên.

## 10. PostgreSQL 15+: mô hình test tối thiểu

Các ví dụ sau dành cho **database kiểm thử cô lập**, không phải script chạy trên production. Nên dùng disposable schema/container, fixed timestamps, fixture đã pin; **không xóa hoặc reset dữ liệu thật**. DDL mô tả các quan sát và kết quả, nhưng **actual decisions/facts phải do pipeline đang kiểm thử ghi**, không được seed bằng golden output rồi khẳng định integration PASS.

### 10.1. Source manifest và raw delivery log

```sql
CREATE TABLE dq_ltr_manifest (
    batch_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    window_start TIMESTAMPTZ NOT NULL,
    window_end TIMESTAMPTZ NOT NULL,
    expected_unique_events BIGINT NOT NULL,
    is_closed BOOLEAN NOT NULL,
    is_verified BOOLEAN NOT NULL,
    CHECK (window_end > window_start),
    CHECK (expected_unique_events >= 0)
);

CREATE TABLE dq_ltr_delivery (
    batch_id TEXT NOT NULL
        REFERENCES dq_ltr_manifest(batch_id),
    attempt_id TEXT NOT NULL,
    partition_id INT NOT NULL,
    source_offset BIGINT NOT NULL,
    event_id TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    event_at TIMESTAMPTZ NOT NULL,
    received_at TIMESTAMPTZ NOT NULL,
    watermark_at_arrival TIMESTAMPTZ,
    amount_minor NUMERIC(20,0) NOT NULL,
    currency_code TEXT NOT NULL,
    payload_hash TEXT NOT NULL,
    PRIMARY KEY (batch_id, attempt_id),
    UNIQUE (batch_id, partition_id, source_offset),
    CHECK (partition_id >= 0),
    CHECK (source_offset >= 0),
    CHECK (amount_minor >= 0),
    CHECK (BTRIM(event_id) <> ''),
    CHECK (BTRIM(payload_hash) <> '')
);
```

**Nguồn thật:** `payload_hash` phải được tính/xác minh từ raw bytes bất biến với thuật toán và canonicalization policy rõ. Các nhãn `h01` của fixture **không phải cryptographic hashes**. PK `(batch_id,event_id)` sẽ không phù hợp cho bảng delivery vì retry phải được lưu; bảng decision bên dưới mới có một row hiện hành cho mỗi unique event trong batch.

### 10.2. Decision, late side output và fact

```sql
CREATE TABLE dq_ltr_decision (
    batch_id TEXT NOT NULL REFERENCES dq_ltr_manifest(batch_id),
    event_id TEXT NOT NULL,
    first_attempt_id TEXT NOT NULL,
    event_at TIMESTAMPTZ NOT NULL,
    watermark_at_decision TIMESTAMPTZ,
    window_start TIMESTAMPTZ NOT NULL,
    window_end TIMESTAMPTZ NOT NULL,
    disposition TEXT NOT NULL,
    amount_minor NUMERIC(20,0) NOT NULL,
    currency_code TEXT NOT NULL,
    payload_hash TEXT NOT NULL,
    rule_version TEXT NOT NULL,
    generation BIGINT NOT NULL,
    PRIMARY KEY (batch_id,event_id),
    CHECK (disposition IN (
        'WINDOW_OPEN',
        'LATE_WITHIN_GRACE',
        'TOO_LATE',
        'UNKNOWN_WATERMARK',
        'INVALID_CLOCK'
    )),
    CHECK (generation > 0),
    CHECK (window_end > window_start)
);

CREATE TABLE dq_ltr_late_output (
    batch_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    reason_code TEXT NOT NULL,
    watermark_at_decision TIMESTAMPTZ NOT NULL,
    raw_ref TEXT NOT NULL,
    PRIMARY KEY (batch_id,event_id),
    FOREIGN KEY (batch_id,event_id)
        REFERENCES dq_ltr_decision(batch_id,event_id)
);

CREATE TABLE dq_ltr_fact (
    batch_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    amount_minor NUMERIC(20,0) NOT NULL,
    currency_code TEXT NOT NULL,
    publication_revision BIGINT NOT NULL,
    PRIMARY KEY (batch_id,event_id),
    FOREIGN KEY (batch_id,event_id)
        REFERENCES dq_ltr_decision(batch_id,event_id),
    CHECK (publication_revision > 0)
);
```

**Chú ý:** FK từ fact đến decision **không** tự bảo đảm decision là accepted. Transaction/quality gate phải chặn fact cho `TOO_LATE` hoặc `UNKNOWN`. Tương tự, late side output phải có đúng decision `TOO_LATE`. Có thể dùng trigger/transaction contract/typed state machine để enforce sớm, nhưng bài vẫn cần assertion độc lập sau chạy.

### 10.3. Publication revision và replay audit

```sql
CREATE TABLE dq_ltr_publication (
    batch_id TEXT NOT NULL,
    window_start TIMESTAMPTZ NOT NULL,
    revision BIGINT NOT NULL,
    publication_id TEXT NOT NULL UNIQUE,
    supersedes_revision BIGINT,
    event_count BIGINT NOT NULL,
    total_amount_minor NUMERIC(20,0) NOT NULL,
    currency_code TEXT NOT NULL,
    status TEXT NOT NULL,
    rule_version TEXT NOT NULL,
    published_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (batch_id,window_start,revision),
    CHECK (revision > 0),
    CHECK (event_count >= 0),
    CHECK (status IN ('PROVISIONAL','FINAL','RESTATED'))
);

CREATE TABLE dq_ltr_replay_audit (
    run_id TEXT PRIMARY KEY,
    batch_id TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    rule_version TEXT NOT NULL,
    watermark_policy_version TEXT NOT NULL,
    replay_mode TEXT NOT NULL,
    generation BIGINT NOT NULL,
    approved_by TEXT,
    created_at TIMESTAMPTZ NOT NULL,
    CHECK (replay_mode IN (
        'EXACT','RECOVERY','RE_EVALUATION','RESTATEMENT'
    )),
    CHECK (generation > 0)
);
```

`dq_ltr_publication` là lịch sử revisions: không update mất dấu bản cũ. Một bảng **current publication projection** riêng có thể chỉ giữ revision được consumer chọn. Một sự kiện gửi tới sink hai lần **không được nhân** aggregate; cần transaction/outbox và revision-aware consumers.

## 11. SQL: seed sáu event và hai retries

### 11.1. Manifest W0

```sql
INSERT INTO dq_ltr_manifest
VALUES (
    'B1','T1','ORDER_API','source-B1-v1',
    '2026-12-10T10:00:00Z',
    '2026-12-10T10:05:00Z',
    6,TRUE,TRUE
);
```

### 11.2. Tám delivery attempts

```sql
INSERT INTO dq_ltr_delivery (
    batch_id,attempt_id,partition_id,source_offset,
    event_id,entity_id,event_at,received_at,
    watermark_at_arrival,amount_minor,currency_code,
    payload_hash
) VALUES
('B1','D01',0,101,'E01','O01',
 '2026-12-10T10:01:00Z','2026-12-10T10:01:05Z',
 '2026-12-10T10:00:40Z',100000,'VND','h01'),
('B1','D02',0,102,'E05','O05',
 '2026-12-10T10:01:40Z','2026-12-10T10:02:00Z',
 '2026-12-10T10:01:00Z', 50000,'VND','h05'),
('B1','D03',0,103,'E02','O02',
 '2026-12-10T10:04:20Z','2026-12-10T10:04:22Z',
 '2026-12-10T10:03:55Z',200000,'VND','h02'),
('B1','D04',0,104,'E03','O03',
 '2026-12-10T10:02:40Z','2026-12-10T10:05:50Z',
 '2026-12-10T10:05:15Z',150000,'VND','h03'),
('B1','D05',0,105,'E06','O06',
 '2026-12-10T10:04:59Z','2026-12-10T10:06:30Z',
 '2026-12-10T10:06:20Z',120000,'VND','h06'),
('B1','D06',0,106,'E04','O04',
 '2026-12-10T10:03:30Z','2026-12-10T10:07:15Z',
 '2026-12-10T10:07:05Z', 80000,'VND','h04'),
-- Same ID/hash retry after window final:
('B1','D07',0,107,'E01','O01',
 '2026-12-10T10:01:00Z','2026-12-10T10:07:30Z',
 '2026-12-10T10:07:25Z',100000,'VND','h01'),
('B1','D08',0,108,'E03','O03',
 '2026-12-10T10:02:40Z','2026-12-10T10:08:00Z',
 '2026-12-10T10:07:55Z',150000,'VND','h03');
```

D07/D08 **không tạo event mới** vì identity và hash giống. Watermark của chúng có thể sau hạn final nhưng không được ghi đè `first-decision watermark`.

## 12. SQL: test receipt, conflict và dedup

### 12.1. Đếm attempts, unique và hash conflict

```sql
WITH per_id AS (
    SELECT
        batch_id,event_id,
        COUNT(*) AS attempts,
        COUNT(DISTINCT payload_hash) AS hash_variants
    FROM dq_ltr_delivery
    WHERE batch_id='B1'
    GROUP BY batch_id,event_id
),
metrics AS (
    SELECT
        COUNT(*)::BIGINT AS unique_events,
        COALESCE(SUM(attempts),0)::BIGINT AS delivery_attempts,
        COALESCE(SUM(attempts-1),0)::BIGINT AS retry_attempts,
        COUNT(*) FILTER (
            WHERE hash_variants>1
        )::BIGINT AS conflicting_event_ids
    FROM per_id
)
SELECT
    m.expected_unique_events,
    m.is_closed,m.is_verified,
    x.unique_events,
    x.delivery_attempts,
    x.retry_attempts,
    x.conflicting_event_ids,
    CASE
      WHEN NOT m.is_closed OR NOT m.is_verified
        THEN 'UNKNOWN_SOURCE_MANIFEST'
      WHEN x.conflicting_event_ids>0
        THEN 'BLOCK_PAYLOAD_CONFLICT'
      WHEN x.unique_events<>m.expected_unique_events
        THEN 'BLOCK_RECEIPT_COVERAGE'
      ELSE 'PASS_RECEIPT'
    END AS receipt_gate
FROM dq_ltr_manifest AS m
CROSS JOIN metrics AS x
WHERE m.batch_id='B1';
```

Kết quả: `expected=6`, `unique=6`, `attempts=8`, `retry=2`, `conflict=0`, `PASS_RECEIPT`.

**Không dedup trước khi kiểm hash conflict rồi mới kết luận tất cả retries an toàn.** Cùng event ID có hai payloads khác nhau cần quarantine và điều tra. Nguồn có thể hỗ trợ correction version chính thức; khi đó identity/version contract phải nói rõ xử lý, không chọn arbitrarily `LAST_VALUE`.

### 12.2. Chọn first-delivery chỉ sau khi gate hợp lệ

```sql
WITH first_unique AS (
    SELECT DISTINCT ON (batch_id,event_id)
        batch_id,event_id,attempt_id,
        partition_id,source_offset,
        entity_id,event_at,received_at,
        watermark_at_arrival,
        amount_minor,currency_code,payload_hash
    FROM dq_ltr_delivery
    WHERE batch_id='B1'
    ORDER BY batch_id,event_id,
             received_at,source_offset,attempt_id
)
SELECT *
FROM first_unique
ORDER BY received_at,source_offset;
```

Chỉ dùng `first_unique` **sau khi kiểm không có conflicting hashes, tenant/namespace hợp lệ và manifest được xác minh**; nếu dùng `DISTINCT ON` tùy ý để “sửa” conflict sẽ che lỗi nguồn. Khi chạy nhiều workers, **read/check/write phải nằm trong transaction/cùng snapshot** để không bị race với một delivery xung đột đến giữa chừng.

### 12.3. Test malicious retry

Thử biến riêng D07 thành `payload_hash='h01-corrupt'` trong **fixture cô lập**. Expected:

```text
attempts=8
unique_events=6
retry_attempts=2
conflicting_event_ids=1
receipt_gate=BLOCK_PAYLOAD_CONFLICT
no overwrite of E01 accepted fact/decision
raw conflicting attempt preserved
```

Khi test xong phải **rollback/đổi fixture mới**; không sửa lại production raw. Cũng cần kiểm conflict nếu hash giữ nguyên nhưng parsed fields thay đổi, vì fixture hash chỉ là nhãn mô phỏng.

## 13. SQL: phân loại unique events bằng captured watermark

Dùng `DATE_BIN` cho tumbling windows 5 phút. Trong ví dụ `W0`, grace 2 phút. Ngưỡng `maxFutureSkew=30 giây` chỉ là policy test, phải có version và approval trong hệ thống thật.

```sql
WITH first_unique AS (
    SELECT DISTINCT ON (batch_id,event_id)
        batch_id,event_id,attempt_id,
        event_at,received_at,
        watermark_at_arrival,
        amount_minor,currency_code
    FROM dq_ltr_delivery
    WHERE batch_id='B1'
    ORDER BY batch_id,event_id,
             received_at,source_offset,attempt_id
),
windowed AS (
    SELECT
        *,
        DATE_BIN(
            INTERVAL '5 minutes',
            event_at,
            TIMESTAMPTZ '2026-01-01T00:00:00Z'
        ) AS window_start
    FROM first_unique
),
classified AS (
    SELECT
        *,
        window_start + INTERVAL '5 minutes'
            AS window_end,
        window_start + INTERVAL '7 minutes'
            AS final_boundary,
        CASE
          WHEN watermark_at_arrival IS NULL
            THEN 'UNKNOWN_WATERMARK'
          WHEN event_at >
               received_at + INTERVAL '30 seconds'
            THEN 'INVALID_CLOCK'
          WHEN watermark_at_arrival >=
               window_start + INTERVAL '7 minutes'
            THEN 'TOO_LATE'
          WHEN watermark_at_arrival >=
               window_start + INTERVAL '5 minutes'
            THEN 'LATE_WITHIN_GRACE'
          ELSE 'WINDOW_OPEN'
        END AS disposition,
        EXTRACT(EPOCH FROM (received_at-event_at))
            AS arrival_lag_seconds
    FROM windowed
)
SELECT
    event_id,attempt_id,window_start,window_end,
    watermark_at_arrival,arrival_lag_seconds,
    disposition
FROM classified
ORDER BY received_at,event_id;
```

Expected per-event decisions:

| Event | First attempt | Lag (s) | Decision |
|---|---|---:|---|
| E01 | D01 | 5 | WINDOW_OPEN |
| E05 | D02 | 20 | WINDOW_OPEN |
| E02 | D03 | 2 | WINDOW_OPEN |
| E03 | D04 | 190 | LATE_WITHIN_GRACE |
| E06 | D05 | 91 | LATE_WITHIN_GRACE |
| E04 | D06 | 225 | TOO_LATE |

**Kết quả đúng không chứa D07/D08 như hai quyết định nữa.** Chúng là duplicate delivery attempts, được xét ở receipt/idempotency gate.

### 13.1. Kiểm dấu bằng tại các ranh giới

Test với cùng `event_at=10:03` thuộc W0:

| Watermark trước khi xử lý | Expected |
|---|---|
| 10:04:59.999 | WINDOW_OPEN |
| **10:05:00.000** | LATE_WITHIN_GRACE |
| 10:06:59.999 | LATE_WITHIN_GRACE |
| **10:07:00.000** | TOO_LATE |
| NULL | UNKNOWN_WATERMARK |

Nếu dùng `>` thay `>=` tại final boundary thì event ở đúng `10:07` sẽ đi sai nhánh. Với event time đúng `10:05:00`, phải tính **W1** trước khi so watermark.

### 13.2. Test watermark không đơn điệu

Một watermark ứng với cùng partition/run được kỳ vọng **không giảm**:

```sql
WITH wm AS (
    SELECT
        batch_id,partition_id,source_offset,
        watermark_at_arrival,
        LAG(watermark_at_arrival) OVER (
            PARTITION BY batch_id,partition_id
            ORDER BY source_offset
        ) AS prior_watermark
    FROM dq_ltr_delivery
    WHERE batch_id='B1'
)
SELECT *
FROM wm
WHERE watermark_at_arrival IS NOT NULL
  AND prior_watermark IS NOT NULL
  AND watermark_at_arrival<prior_watermark;
```

Fixture chuẩn → **0 hàng**. Giới hạn: offset order chỉ đúng **trong một partition** và đoạn SQL **không kiểm full progress history/idle epochs**. Nếu engine hỗ trợ reset generation sau rebalance, phải bổ sung `progress_epoch`; không kết luận regression chỉ từ dữ liệu hai epochs khác nhau.

## 14. SQL: phát hiện out-of-order bằng running maximum

```sql
WITH first_unique AS (
    SELECT DISTINCT ON (batch_id,event_id)
        batch_id,event_id,partition_id,
        source_offset,received_at,event_at
    FROM dq_ltr_delivery
    WHERE batch_id='B1'
    ORDER BY batch_id,event_id,
             received_at,source_offset,attempt_id
),
observations AS (
    SELECT
        *,
        MAX(event_at) OVER (
            PARTITION BY batch_id,partition_id
            ORDER BY received_at,source_offset,event_id
            ROWS BETWEEN UNBOUNDED PRECEDING
                 AND 1 PRECEDING
        ) AS previous_max_event_at
    FROM first_unique
)
SELECT
    event_id,event_at,previous_max_event_at,
    (
      previous_max_event_at IS NOT NULL
      AND event_at<previous_max_event_at
    ) AS out_of_order
FROM observations
ORDER BY received_at,source_offset;
```

Fixture: **E03 và E04** là out-of-order. **E06 là late-within-grace nhưng không out-of-order** theo max trước đó. Khẳng định này thuộc **một partition** của fixture; trên stream nhiều partitions, cần xác định phạm vi so thứ tự riêng và không dùng broker offset như source version toàn cục.

## 15. SQL: test actual decisions, late output và fact

Sau khi runner chạy **pipeline thật** trên fixture, các bảng `dq_ltr_decision`, `dq_ltr_late_output` và `dq_ltr_fact` phải được **pipeline ghi**, không được nạp từ expected table rồi gọi integration PASS.

### 15.1. Oracle per-key cho decisions

```sql
WITH expected(event_id,disposition,amount_minor) AS (
    VALUES
      ('E01','WINDOW_OPEN',100000::NUMERIC),
      ('E05','WINDOW_OPEN', 50000::NUMERIC),
      ('E02','WINDOW_OPEN',200000::NUMERIC),
      ('E03','LATE_WITHIN_GRACE',150000::NUMERIC),
      ('E06','LATE_WITHIN_GRACE',120000::NUMERIC),
      ('E04','TOO_LATE', 80000::NUMERIC)
),
actual AS (
    SELECT event_id,disposition,amount_minor
    FROM dq_ltr_decision
    WHERE batch_id='B1'
),
diff AS (
    SELECT
        COALESCE(e.event_id,a.event_id) AS event_id,
        CASE
          WHEN e.event_id IS NULL
            THEN 'EXTRA_DECISION'
          WHEN a.event_id IS NULL
            THEN 'MISSING_DECISION'
          WHEN e.disposition IS DISTINCT FROM a.disposition
            OR e.amount_minor IS DISTINCT FROM a.amount_minor
            THEN 'DECISION_MISMATCH'
          ELSE 'MATCH'
        END AS diff_reason
    FROM expected e
    FULL OUTER JOIN actual a
      ON a.event_id=e.event_id
)
SELECT
    diff_reason,COUNT(*) AS event_count
FROM diff
GROUP BY diff_reason
ORDER BY diff_reason;
```

Kỳ vọng duy nhất một hàng `MATCH=6`. Nếu kết quả `MATCH=5, MISSING=1`, test **FAIL** dù tổng accepted có thể bằng 5, vì thiếu decision E04 hoặc một event khác.

**Có thể thêm assertions** cho `first_attempt_id, captured_watermark, window_start/end, payload_hash, rule_version, generation`; một decision đúng disposition nhưng dùng watermark/revision sai **chưa thể tái lập**.

### 15.2. Kiểm accepted→fact bằng khóa, currency và amount

```sql
WITH accepted AS (
    SELECT event_id,amount_minor,currency_code
    FROM dq_ltr_decision
    WHERE batch_id='B1'
      AND disposition IN (
        'WINDOW_OPEN','LATE_WITHIN_GRACE'
      )
),
fact AS (
    SELECT event_id,amount_minor,currency_code
    FROM dq_ltr_fact
    WHERE batch_id='B1'
),
paired AS (
    SELECT
        COALESCE(a.event_id,f.event_id) AS event_id,
        CASE
          WHEN a.event_id IS NULL
            THEN 'FACT_WITHOUT_ACCEPTED'
          WHEN f.event_id IS NULL
            THEN 'ACCEPTED_NOT_PUBLISHED'
          WHEN a.amount_minor IS DISTINCT FROM f.amount_minor
            OR a.currency_code IS DISTINCT FROM f.currency_code
            THEN 'FACT_VALUE_MISMATCH'
          ELSE 'MATCH'
        END AS result
    FROM accepted a
    FULL OUTER JOIN fact f ON f.event_id=a.event_id
)
SELECT result,COUNT(*) AS count
FROM paired
GROUP BY result
ORDER BY result;
```

Kỳ vọng `MATCH=5`, mọi mismatch type đều **0**. Không chỉ so `COUNT(accepted)=COUNT(fact)`: E03 thiếu nhưng E04 thừa sẽ vẫn có **5 rows**, dù business logic sai.

### 15.3. Kiểm late output không bị mất

```sql
WITH too_late AS (
    SELECT event_id,watermark_at_decision
    FROM dq_ltr_decision
    WHERE batch_id='B1' AND disposition='TOO_LATE'
),
side AS (
    SELECT event_id,watermark_at_decision
    FROM dq_ltr_late_output
    WHERE batch_id='B1'
),
diff AS (
    SELECT
        COALESCE(t.event_id,s.event_id) AS event_id,
        CASE
          WHEN t.event_id IS NULL
            THEN 'SIDE_WITHOUT_TOO_LATE'
          WHEN s.event_id IS NULL
            THEN 'TOO_LATE_WITHOUT_SIDE'
          WHEN t.watermark_at_decision
               IS DISTINCT FROM s.watermark_at_decision
            THEN 'WATERMARK_MISMATCH'
          ELSE 'MATCH'
        END AS result
    FROM too_late t FULL OUTER JOIN side s
      ON s.event_id=t.event_id
)
SELECT result,COUNT(*) AS count
FROM diff
GROUP BY result;
```

Kỳ vọng `MATCH=1` (E04), không có mismatch. Side output phải lưu **raw ref, reason, owner, retry/restate status** chứ không phải chỉ đếm một event đã loại.

### 15.4. Đối soát 700.000 bằng hai kết quả khác nhau

```sql
WITH unique_raw AS (
    SELECT DISTINCT ON (batch_id,event_id)
        batch_id,event_id,amount_minor,currency_code
    FROM dq_ltr_delivery
    WHERE batch_id='B1'
    ORDER BY batch_id,event_id,received_at,
             source_offset,attempt_id
),
accepted AS (
    SELECT event_id,amount_minor,currency_code
    FROM dq_ltr_decision
    WHERE batch_id='B1'
      AND disposition IN (
        'WINDOW_OPEN','LATE_WITHIN_GRACE'
      )
),
late AS (
    SELECT event_id,amount_minor,currency_code
    FROM dq_ltr_decision
    WHERE batch_id='B1' AND disposition='TOO_LATE'
)
SELECT 'RAW' AS layer,currency_code,
       COUNT(*) AS n,SUM(amount_minor) AS amount
FROM unique_raw GROUP BY currency_code
UNION ALL
SELECT 'ACCEPTED',currency_code,COUNT(*),
       SUM(amount_minor)
FROM accepted GROUP BY currency_code
UNION ALL
SELECT 'TOO_LATE',currency_code,COUNT(*),
       SUM(amount_minor)
FROM late GROUP BY currency_code;
```

Kết quả:

```text
RAW       VND 6 700000
ACCEPTED  VND 5 620000
TOO_LATE  VND 1 80000
```

**Đây chỉ là phép đối soát sau khi** kiểm source manifest, unique hash consistency, **zero invalid/unknown decisions** và cùng currency. Nếu có quarantine/invalid/unknown, phải thêm nhóm tương ứng; không ép `raw=accepted+late` khi một event chưa được phân loại.

## 16. Kiểm thử retry sau crash và transaction rollback

Một failure injection tốt phải kiểm **trạng thái durable sau lỗi**, không chỉ exception.

### 16.1. Crash trước DB commit

```text
1. receive E03
2. validate identity and grace policy
3. write decision(E03,LATE_WITHIN_GRACE)
4. attempt to insert fact(E03)
5. INJECT database error before COMMIT
6. transaction ROLLBACK
7. do not ACK source offset
8. retry E03
9. commit one decision + one fact + one outbox record
```

Expected sau step 6: **không có half-committed accepted decision/fact/outbox** của transaction; sau retry: **một business effect**. Cần dùng PostgreSQL thật hoặc test DB tương đương cho transaction contract, không chỉ fake store.

### 16.2. Crash sau DB commit nhưng trước ACK

```text
1. receive E01
2. commit durable decision/fact/outbox
3. CRASH before source ACK
4. broker redelivers same event ID/hash
5. dedup recognizes existing durable event
6. no extra fact/no new too-late side record
7. ACK after confirming committed effect
```

Đây là trường hợp chính khiến **at-least-once delivery** cần **idempotent storage effects**. Nếu retry tới khi WM đã 10:07:25, không được coi E01 là too late ở lần thứ hai.

### 16.3. Atomicity của side output

Nếu `E04` bị `TOO_LATE`, decision và side output cần được lưu như một kết quả **đủ bằng chứng**. Nếu decision đã commit nhưng side output insert fail, hệ thống có thể báo `TOO_LATE=1` mà không lưu event để xử lý lại. Test phải phát hiện bằng `too_late↔side-output key parity`.

### 16.4. Concurrent writers

Hai workers đọc `E01` cùng lúc đều có thể thấy “chưa xử lý” trước khi insert. `SELECT NOT EXISTS` không đủ chống race. Cần:

- unique constraint trên durable business event ID;
- transaction/conditional insert hoặc compare-and-swap;
- so hash/version khi conflict, không `DO NOTHING` vô điều kiện;
- phiên bản/generation đơn điệu để replay cũ không ghi đè mới;
- retry cho serialization/deadlock trong giới hạn;
- outbox idempotent với publication ID.

Một test chạy song song cần dùng **barrier** để hai writers thật sự tranh cùng key, rồi assert chỉ có **một fact/side effect**, bất kể thứ tự hoàn thành.

## 17. Replay: không được nhân số liệu hoặc làm mất lịch sử

### 17.1. Bốn snapshot khác nhau phải nhận diện

```text
source raw snapshot  = tập delivery/event cố định
decision snapshot    = một run/generation của phân loại
projection snapshot  = accepted event contributions hiện hành
publication snapshot = revision đã được consumer nhìn thấy
```

Replay có thể tạo **decision run mới** mà **không** thay publication hiện hành. Nếu muốn đổi kết quả đã công bố, cần **restatement decision và publication revision** có owner, evidence, consumer notification và fallback/rollback.

### 17.2. Replay equality không nên so audit timestamps

Một phép kiểm deterministic replay nên so:

```text
sorted(canonical_event_keys)
event_id → decision, amount, currency, window, source_version
accepted key set and totals per currency
late side-output key set and reason
business projection hash under stable canonical encoding
publication revision (should not increase on exact retry)
```

Không so `run_id, processed_at, worker_id, debug trace` vì chúng có thể thay đổi qua lần chạy mà không ảnh hưởng nghiệp vụ.

### 17.3. Replay dưới policy mới phải có generation mới

Giả sử owner đồng ý nhận E04 bằng restatement sau final. Run mới có thể cho:

```text
initial final r1:
  keys {E01,E02,E03,E05,E06}
  count 5, sum 620000 VND
  side output {E04}

approved restatement r2:
  keys {E01,E02,E03,E04,E05,E06}
  count 6, sum 700000 VND
  supersedes r1
  reason = APPROVED_TOO_LATE_RESTATEMENT
```

**Không đồng nhất restatement với việc tăng grace toàn hệ.** Có thể chấp nhận một event quá hạn theo phê duyệt cụ thể, giữ nguyên policy history và ghi đúng revision. Nếu điều chỉnh policy chung thì phải thay `policy_version` và chạy thử trên cùng raw history, đánh giá tác động tới SLA/storage/consumer.

### 17.4. Giao thức revision và idempotency

Nếu `r1` chứa count 5 và `r2` chứa count 6:

- **Replacement/upsert:** consumer thay giá trị `r1` bằng `r2` → 6.
- **Delta:** consumer nhận một điều chỉnh `+1` có idempotency key và gắn vào state cũ.
- **Retraction:** rút contribution cũ rồi thêm bản mới nếu sink hỗ trợ.

**Sai:** cộng `5+6=11` vì coi hai snapshots là hai kỳ khác nhau. Retry cùng revision/hash phải no-op; **cùng revision nhưng hash khác** là `REVISION_CONFLICT`. Một **publication state** phải chống replay generation thấp ghi đè generation cao.

## 18. Kiểm thử CDC đảo thứ tự và stale replay

Dù fixture B1 dùng event contributions độc lập, nhiều pipeline còn duy trì **current entity state**. Với đơn `O9`:

| Event | Source version | Status | Arrival |
|---|---:|---|---|
| U12 | 12 | PAID | 10:06:05 |
| U11 | 11 | PENDING | 10:06:10 |

Đúng kết quả của current projection là `O9.version=12,status=PAID`. `U11` là **stale update**, không được ghi đè dù đến sau.

### 18.1. Test cases tối thiểu

1. `v12` đến trước `v11` → current vẫn 12.
2. Retry `U12` cùng ID/hash → no-op.
3. Hai event IDs claim cùng entity/source version 12 nhưng payload khác → **BLOCK_VERSION_CONFLICT**.
4. Replay old run chứa v11 sau khi current đã v12 → generation/version guard ngăn rollback.
5. Source version 13 tới muộn cho một historical window → quyết định **current state** và **window restatement** độc lập.
6. Cross-partition offsets không dùng làm total-order source versions.
7. Sau rollback DB, retry áp v12 **đúng một lần**.

Một `event_at` lớn hơn không luôn là source version cao hơn: thiết bị có clock-skew, transaction với event time bằng nhau hoặc producer clock không đồng bộ. Với CDC, chọn **source LSN/sequence có thẩm quyền** và effective business rules.

## 19. Java 17+: bộ kiểm thử quyết định và idempotency

Ví dụ Java sử dụng **một in-memory oracle** để mô phỏng first-event decisions và retry effects. Đây là **unit/component reference model**, chưa phải integration test của broker/PostgreSQL. Giá trị được dùng để viết golden assertions trước khi chạy cùng tình huống trên storage thật.

```java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Objects;

public final class LateDuplicateReplayOracle {
    enum Disposition {
        WINDOW_OPEN, LATE_WITHIN_GRACE, TOO_LATE,
        UNKNOWN_WATERMARK, INVALID_CLOCK
    }

    record Delivery(
        String attemptId, String eventId, String hash,
        Instant eventAt, Instant receivedAt,
        Instant watermark, BigDecimal amountMinor,
        String currency
    ) {}

    record Decision(
        String eventId, Disposition disposition,
        Instant firstWatermark, BigDecimal amountMinor,
        String currency, String payloadHash
    ) {}

    record Outcome(String action, Decision decision) {}

    static final Duration WINDOW = Duration.ofMinutes(5);
    static final Duration GRACE = Duration.ofMinutes(2);
    static final Duration MAX_FUTURE_SKEW = Duration.ofSeconds(30);

    static Instant windowStart(Instant eventAt) {
        long seconds = eventAt.getEpochSecond();
        // floorDiv xử lý được cả thời điểm trước Unix epoch.
        return Instant.ofEpochSecond(
            Math.floorDiv(seconds, 300L) * 300L
        );
    }

    static Disposition classify(Delivery d) {
        Objects.requireNonNull(d.eventAt());
        Objects.requireNonNull(d.receivedAt());

        if (d.watermark() == null)
            return Disposition.UNKNOWN_WATERMARK;

        if (d.eventAt().isAfter(
                d.receivedAt().plus(MAX_FUTURE_SKEW)))
            return Disposition.INVALID_CLOCK;

        Instant end = windowStart(d.eventAt()).plus(WINDOW);
        if (!d.watermark().isBefore(end.plus(GRACE)))
            return Disposition.TOO_LATE;
        if (!d.watermark().isBefore(end))
            return Disposition.LATE_WITHIN_GRACE;
        return Disposition.WINDOW_OPEN;
    }

    static final class Gate {
        private final Map<String,Decision> byEvent =
            new LinkedHashMap<>();
        private final Map<String,String> hashByEvent =
            new HashMap<>();
        int duplicateAttempts = 0;
        int hashConflicts = 0;

        Outcome receive(Delivery d) {
            if (d.eventId() == null
                || d.eventId().isBlank()
                || d.hash() == null || d.hash().isBlank()
                || d.currency() == null || d.currency().isBlank()
                || d.amountMinor() == null
                || d.amountMinor().signum() < 0)
                return new Outcome("INVALID_DELIVERY",null);

            // Dedup BEFORE classifying watermark on this retry.
            String existing = hashByEvent.get(d.eventId());
            if (existing != null) {
                if (!existing.equals(d.hash())) {
                    hashConflicts++;
                    return new Outcome(
                        "BLOCK_PAYLOAD_CONFLICT",
                        byEvent.get(d.eventId())
                    );
                }
                duplicateAttempts++;
                return new Outcome(
                    "DUPLICATE_NOOP",byEvent.get(d.eventId())
                );
            }

            Disposition state = classify(d);
            Decision decision = new Decision(
                d.eventId(),state,d.watermark(),
                d.amountMinor(),d.currency(),d.hash()
            );
            // Demo only: production needs atomic DB insert/commit.
            hashByEvent.put(d.eventId(),d.hash());
            byEvent.put(d.eventId(),decision);
            return new Outcome("FIRST_DECISION",decision);
        }

        Map<String,Decision> decisions() {
            return Map.copyOf(byEvent);
        }

        BigDecimal acceptedAmount(String currency) {
            BigDecimal total = BigDecimal.ZERO;
            for (Decision d : byEvent.values()) {
                if ((d.disposition()==Disposition.WINDOW_OPEN
                    || d.disposition()==Disposition.LATE_WITHIN_GRACE)
                    && d.currency().equals(currency))
                    total = total.add(d.amountMinor());
            }
            return total;
        }

        long count(Disposition disposition) {
            return byEvent.values().stream()
                .filter(d -> d.disposition()==disposition)
                .count();
        }
    }

    static Delivery d(
            String attempt, String event, String hash,
            String eventTime, String received,
            String wm, String amount) {
        return new Delivery(
            attempt,event,hash,
            Instant.parse(eventTime),
            Instant.parse(received),
            wm == null ? null : Instant.parse(wm),
            new BigDecimal(amount),"VND"
        );
    }

    static void require(boolean assertion, String message) {
        if (!assertion) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        Gate g = new Gate();

        Delivery[] fixture = {
            d("D01","E01","h01",
              "2026-12-10T10:01:00Z","2026-12-10T10:01:05Z",
              "2026-12-10T10:00:40Z","100000"),
            d("D02","E05","h05",
              "2026-12-10T10:01:40Z","2026-12-10T10:02:00Z",
              "2026-12-10T10:01:00Z","50000"),
            d("D03","E02","h02",
              "2026-12-10T10:04:20Z","2026-12-10T10:04:22Z",
              "2026-12-10T10:03:55Z","200000"),
            d("D04","E03","h03",
              "2026-12-10T10:02:40Z","2026-12-10T10:05:50Z",
              "2026-12-10T10:05:15Z","150000"),
            d("D05","E06","h06",
              "2026-12-10T10:04:59Z","2026-12-10T10:06:30Z",
              "2026-12-10T10:06:20Z","120000"),
            d("D06","E04","h04",
              "2026-12-10T10:03:30Z","2026-12-10T10:07:15Z",
              "2026-12-10T10:07:05Z","80000"),
            // E01/E03 retries after final; same event+hash.
            d("D07","E01","h01",
              "2026-12-10T10:01:00Z","2026-12-10T10:07:30Z",
              "2026-12-10T10:07:25Z","100000"),
            d("D08","E03","h03",
              "2026-12-10T10:02:40Z","2026-12-10T10:08:00Z",
              "2026-12-10T10:07:55Z","150000")
        };

        for (Delivery delivery : fixture) {
            Outcome result = g.receive(delivery);
            System.out.println(
                delivery.attemptId()+": "+result.action()
            );
        }

        require(g.decisions().size()==6,
                "Exactly 6 unique decisions");
        require(g.duplicateAttempts==2,
                "Exactly 2 retries");
        require(g.hashConflicts==0,"No payload conflicts");
        require(g.count(Disposition.WINDOW_OPEN)==3,
                "Window open count");
        require(g.count(Disposition.LATE_WITHIN_GRACE)==2,
                "Late-within-grace count");
        require(g.count(Disposition.TOO_LATE)==1,
                "Too-late count");
        require(g.acceptedAmount("VND").compareTo(
                new BigDecimal("620000"))==0,
                "Accepted amount");
        require(g.decisions().get("E01").disposition()
                ==Disposition.WINDOW_OPEN,
                "Retry must not overwrite E01 decision");
        require(g.decisions().get("E03").disposition()
                ==Disposition.LATE_WITHIN_GRACE,
                "Retry must not overwrite E03 decision");

        // Same ID, different hash must be BLOCK, not overwrite.
        Outcome conflict = g.receive(
            d("D09","E01","h01-different",
              "2026-12-10T10:01:00Z",
              "2026-12-10T10:09:00Z",
              "2026-12-10T10:08:00Z","999999")
        );
        require(conflict.action().equals(
                "BLOCK_PAYLOAD_CONFLICT"),
                "Conflicting retry must block");
        require(g.acceptedAmount("VND").compareTo(
                new BigDecimal("620000"))==0,
                "Conflict must not change projection");

        // Pure exact replay on a fresh gate:
        Gate replay = new Gate();
        for (Delivery delivery : fixture)
            replay.receive(delivery);
        require(
            replay.decisions().equals(g.decisions()),
            "Replay canonical decisions must match"
        );
        require(
            replay.acceptedAmount("VND").compareTo(
                g.acceptedAmount("VND"))==0,
            "Replay accepted amount must match"
        );
        System.out.println(
            "PASS: 6 unique, 2 retries, 3 open, 2 grace,"
            + " 1 too late, accepted 620000 VND"
        );
    }
}
```

### 19.1. Giới hạn mô hình Java

1. `HashMap` chỉ là bộ nhớ quá trình, **không bảo đảm durable idempotency** qua restart hoặc hai workers đồng thời. Phải test lại cùng fixture trên PostgreSQL transaction/unique key.
2. `hash` là nhãn fixture, không phải hash của raw payload được xác minh; production phải lưu immutable raw và check authoritative source identity.
3. `Gate.receive` lưu decision ngay khi phân loại; production cần transaction gắn **decision + fact/side output + outbox** atomically.
4. `Map.equals` chỉ so record fields ổn định; production còn phải pin input snapshot, WM history và version metadata.
5. `MAX_FUTURE_SKEW=30s` là ngưỡng minh họa; cần contract/đồng hồ đồng bộ. Nếu watermark NULL mà event timestamp sai, có thể có nhiều reasons; model này ưu tiên UNKNOWN_WATERMARK.
6. Amount dùng `BigDecimal`, nhưng không xác minh currency reference, conversion hay rounding; cần quality gates riêng.
7. Code không sửa current CDC state, không chạy real timers, và không xuất publication.
8. Trong fixture, sau khi thêm attempt D09 **khác hash**, tổng projection vẫn giữ 620000 nhưng hệ thống thật còn phải lưu incident/blocked status; không coi việc bỏ qua update conflict là đã xử lý xong sự cố.

## 20. Ma trận test cần có trước khi phát hành

| ID | Kích thích / biến đổi fixture | Expected assertion |
|---|---|---|
| T01 | Sáu unique, hai retries | 8 attempts, 6 decisions, 5 facts, 1 side output |
| T02 | Retry E01 sau WM≥final | `DUPLICATE_NOOP`, E01 vẫn WINDOW_OPEN |
| T03 | Retry E03 sau WM≥final | `DUPLICATE_NOOP`, E03 vẫn LATE_WITHIN_GRACE |
| T04 | Retry E01 khác hash | BLOCK_PAYLOAD_CONFLICT, không sửa fact |
| T05 | Event time đúng 10:05:00 | Thuộc W1, không W0 |
| T06 | WM đúng 10:05:00 | LATE_WITHIN_GRACE |
| T07 | WM đúng 10:07:00 | TOO_LATE |
| T08 | WM NULL | UNKNOWN_WATERMARK, không tự PASS |
| T09 | Event time > receipt+30s | INVALID_CLOCK theo test policy |
| T10 | E03/E04 out-of-order | Không mất event; cờ disorder đúng |
| T11 | Thiếu raw E06 trong manifest 6 | Receipt coverage 5/6, NOT_READY |
| T12 | Broker retry cùng ID với offset mới | Không sinh business event mới |
| T13 | Crash trước transaction commit | Rollback decision/fact/outbox |
| T14 | Crash sau commit trước source ACK | Retry no-op trên durable state |
| T15 | Two-worker race trên E01 | Một business effect, không LOST UPDATE |
| T16 | Side output E04 ghi lỗi | Test fail, không mất chứng cứ |
| T17 | Extra fact E04 dù TOO_LATE | BLOCK accepted→fact parity |
| T18 | Fact thiếu E03, thừa E04 | Counts có thể bằng nhưng key diff FAIL |
| T19 | Fact amount E02 tăng 10.000 | Key-level VALUE_MISMATCH dù count đúng |
| T20 | Reprocess cùng snapshot/policy | Canonical decisions/facts không đổi |
| T21 | Replay với current WM thay captured WM | Phải phát hiện non-deterministic replay |
| T22 | Rule version mới | New generation, old decision/audit giữ |
| T23 | Approved restatement E04 | r2=6 keys/700000, supersedes r1 |
| T24 | Consumer cộng r1+r2 | Test fail: 11 thay vì 6 |
| T25 | Same revision nhưng payload khác | REVISION_CONFLICT |
| T26 | Replay generation cũ sau generation mới | Không ghi đè current projection |
| T27 | CDC v12 rồi v11 | Final entity version 12 |
| T28 | Two CDC updates same version different hash | BLOCK_VERSION_CONFLICT |
| T29 | Partition watermark regress không có new epoch | Alert/UNKNOWN_PROGRESS |
| T30 | Partition idle giả hoặc missing partition | Không final sớm |
| T31 | Source manifest chưa chốt | UNKNOWN_SOURCE_COMPLETENESS |
| T32 | Đổi timezone/event time boundary | Regression expected window key |
| T33 | Different currency/tenant/source IDs | Không dedup/gộp nhầm |
| T34 | Replay outbox publisher retry | Một consumer effect và ACK theo revision |
| T35 | Fact publish sau consumer deadline | Timeliness gate riêng dù parity PASS |

**Không cần chạy mọi test ở mọi PR** nhưng phải có chiến lược: nhanh và deterministic ở PR, transaction/broker/replay tại integration CI, canary và monitoring ở production. Không bỏ hẳn failure injection chỉ vì happy path xanh.

## 21. Kiểm thử thứ tự sự kiện với broker và partition

### 21.1. Broker offset không phải event-time order

Trong một partition, offsets 101–108 tăng đúng nhưng event times không tăng đều. Đây có thể là disorder tự nhiên chứ không phải broker lỗi. Test nên ghi **hai metrics**:

- `offset_order_integrity` theo partition (không tự suy source global).
- `event_time_out_of_order` trong một comparison scope đã chọn.

Nếu có partitions khác nhau, **không lấy offset số nhỏ hơn là event cũ hơn**. Chọn event ID+source sequence/transaction version thích hợp.

### 21.2. Các case source replay đặc biệt

- Broker redeliver sau consumer rebalance.
- Offset commit trước DB commit (đây là lỗi thiết kế, có thể mất event).
- Offset commit sau DB commit, crash trước ACK (retry hợp lệ).
- Source retention đã xóa offsets cần replay (không thể tự cam kết recovery).
- Connector chuyển partition keys giữa deploy.
- Multiple producers gửi cùng event ID không có namespace.
- Late event qua side output nhưng downstream subscription bị lỗi.
- Poison event retry vô hạn gây backlog; cần bounded retry/dead-letter/owner.

**Một hệ thống có metric duplicate thấp chưa chắc tốt**: nếu consumer mất kết nối và không nhận gì, duplicate=0 có thể che **source incompleteness**.

## 22. Metrics vận hành để xác minh chất lượng

| Metric | Định nghĩa/mẫu số | Ý nghĩa |
|---|---|---|
| `delivery_attempts` | Số attempts từ source | Tải mạng/retry |
| `raw_unique_events` | Unique event identities sau kiểm conflict | Population thật |
| `identical_retry_attempts` | `attempts−unique` trong scope hợp lệ | Idempotency pressure |
| `payload_conflict_event_ids` | Unique IDs có ≥2 hashes | Source integrity risk |
| `source_receipt_coverage` | Observed unique / verified expected | Completeness |
| `window_open_count` | Unique events được nhận trước end WM | Trạng thái window |
| `late_within_grace_rate` | Unique grace events / eligible unique | Correction pressure |
| `too_late_rate` | Unique too-late / eligible unique | Late loss from final |
| `behind_watermark_count` | Event time < captured WM trên unique events | Disorder relative to progress |
| `out_of_order_rate` | Event time < prior running max / unique by scope | Thứ tự quan sát |
| `decision_coverage` | Classified unique / raw unique | Tránh silent drops |
| `fact_key_symmetric_diff` | Missing+extra accepted/fact keys | Output correctness |
| `late_side_output_gap` | Symmetric diff TOO_LATE↔side keys | Data loss evidence |
| `replay_parity_failures` | Canonical key/value diffs under identical inputs | Determinism |
| `extra_business_effects_after_replay` | New fact/side effects không được phép | Idempotency |
| `revision_conflict_count` | Same revision, mismatching payload hashes | Consumer consistency |
| `stale_cdc_write_count` | Updates cũ ghi đè version mới | State correctness |
| `watermark_lag/regression` | Progress per partition/epoch | Pipeline timing |
| `source_partition_coverage` | Verified active/idle partitions / expected | Đủ nguồn để final |
| `restate_backlog_age` | Tuổi late events chờ xử lý | Timeliness/remediation |
| `consumer_stale_revision_count` | Consumer còn đọc revision bị supersede | Downstream impact |

**Báo rõ scope:** `source_snapshot,tenant,stream,window,rule_version,WM_policy,reference_version,run_id,revision,consumer`. Nếu metadata thiếu, kết luận phải ghi `UNKNOWN` thay vì cho tỷ lệ “đẹp”.

### 22.1. Số liệu fixture B1

```text
receipt: 6/6 = 100%        (manifest đã verified)
retry attempts: 2/8 = 25%   (không phải 2 duplicate facts)
window open: 3/6 = 50%
late within grace: 2/6 = 33.33%
too late: 1/6 = 16.67%
out-of-order: 2/6 = 33.33% (per partition running max)
decision coverage: 6/6 = 100%
fact parity: 5/5 accepted keys, 620000 VND
side output: 1/1 too-late key E04, 80000 VND
```

**Các tỷ lệ này không tương đương một quality score duy nhất**. Một too-late event có monetary impact lớn có thể buộc Finance BLOCK dù nhiều chỉ số khác PASS.

## 23. Gate theo consumer và test execution status

| Điều kiện | Finance settlement | Ops dashboard sơ bộ |
|---|---|---|
| Same event ID/different hash | **BLOCK** | **BLOCK** |
| Missing manifest/source partitions | **UNKNOWN/NOT_READY** | Theo policy, không tự PASS |
| Event too late sau final | Cần restate hoặc phê duyệt chênh rõ | Có thể hiện provisional/limitations |
| Unknown watermark/clock invalid | **BLOCK/UNKNOWN** | Chỉ theo policy có evidence |
| Accepted↔fact key/value mismatch | **BLOCK** | **BLOCK** cho metric bị ảnh hưởng |
| Retry tạo thêm business effect | **BLOCK** | **BLOCK** |
| Same revision/payload conflict | **BLOCK** | **BLOCK** |
| Replay dưới same inputs không deterministic | **BLOCK** | **BLOCK** |
| Source coverage 100%, finality verified | Điều kiện cần, chưa đủ | Điều kiện cần tùy scope |
| Publication deadline quá hạn | Gate nghiệp vụ riêng | Theo SLA consumer |

Phân biệt hai trục:

```text
TEST_EXECUTION:
  PASS / FAIL / SKIPPED / INFRA_ERROR

DATA_READINESS:
  READY / READY_WITH_LIMITATIONS / BLOCK
  / NOT_READY / UNKNOWN / NOT_COMPARABLE
```

Ví dụ fixture B1 có thể có **TEST_PASS** vì hệ thống xử lý E04 `TOO_LATE` đúng policy, lưu side output đầy đủ và không nhân retry. Nhưng Finance yêu cầu **đủ sáu đơn W0** có thể kết luận **NOT_READY**, trong khi dashboard Ops được phép hiển thị năm đơn được chấp nhận, có **owner, scope, disclosure và expiry**.

**Không sửa giá trị `TEST_PASS` thành `DATA_READY`** nếu còn too-late event chưa được đưa vào bản quyết toán chính thức. Và `INFRA_ERROR` không phải `PASS` khi database/broker test container không hoạt động.

## 24. Runbook khi replay hoặc late-processing sai lệch

1. **Khoanh scope:** stream, tenant, partition, event IDs, time window, source snapshot, consumer.
2. **Đóng băng bằng chứng:** immutable raw attempts, hashes, offsets, manifest, watermark snapshots, rules/reference versions, current publication revision.
3. **Kiểm source completeness:** đối soát expected unique/partition list và received unique; không xem “không có late” là nguồn khỏe.
4. **Tách retry/conflict:** cùng ID/hash no-op; khác hash phải block; business duplicates cần contract riêng.
5. **Tái hiện classification:** dùng captured first-decision watermark và đúng policy version, kiểm `end/end+grace`.
6. **So decision population:** raw unique→accepted/too-late/quarantine/unknown, theo key và reason.
7. **So sink effects:** accepted→fact, too-late→side output, publication revision/outbox/consumer ACK.
8. **Xác minh crash/partial commit:** transaction boundary, source offset ACK, idempotency và concurrent writers.
9. **Lập plan replay:** exact, recovery, re-evaluation hay restatement; ghi lý do, approval, impacted keys và source cutoff.
10. **Dry-run trên snapshot bất biến:** expected/actual diffs theo key, amount, currency, version và business impact.
11. **Chạy lại có version:** checkpoint/transaction, conditional upsert, no stale overwrite, revision conflict protection.
12. **Phát hành có kiểm toán:** new publication ID/revision, `supersedes`, consumer notification và quyền truy cập.
13. **Kiểm sau sửa:** parity, source coverage, side-output backlog, deadline, owner approval và không nhân effect.
14. **Ngăn tái phát:** bổ sung regression case, sửa root cause, giám sát watermark/duplicate/replay anomalies.

### 24.1. Không “sửa” bằng những cách che lỗi

- Không tăng grace vô hạn chỉ để giảm too-late rate mà không kiểm latency/SLA/state cost.
- Không xóa event quá muộn không dấu vết.
- Không đổi event ID mỗi khi retry để vượt unique constraint.
- Không dùng `DROP DUPLICATES` chỉ theo amount/timestamp.
- Không viết lại bản final r1 thành “luôn đúng” rồi mất audit.
- Không nạp trực tiếp batch oracle vào fact để tạo parity giả.
- Không lấy watermark hôm nay thay watermark của lần đánh giá gốc.
- Không cho source version thấp hơn ghi đè current entity projection.

## 25. Bài thực hành có đáp án

### 25.1. Bài tập A — Attempts và unique events

Fixture có 8 attempts: 6 event IDs và hai retries cùng hash (E01, E03). Manifest expected 6.

**Yêu cầu:** Tính `unique`, retry attempts, receipt coverage và duplicate attempt share.

**Đáp án A:** `unique=6`, `retries=8−6=2`, `receipt coverage=6/6=100%`, `retry share=2/8=25%`. Không ghi 8 fact rows.

### 25.2. Bài tập B — Grace và watermark

W0 `[10:00,10:05)`, grace 2 phút. E03 có event time 10:02:40, received 10:05:50 và captured watermark 10:05:15.

**Yêu cầu:** Arrival lag và disposition?

**Đáp án B:** Lag `3 phút 10 giây=190 giây`; vì `10:05≤WM10:05:15<10:07`, kết quả **LATE_WITHIN_GRACE**, không phải TOO_LATE chỉ vì arrival lag>120 giây.

### 25.3. Bài tập C — Event quá hạn

E04 event 10:03:30, nhận 10:07:15, captured watermark 10:07:05.

**Yêu cầu:** E04 thuộc window nào; có xuất hiện trong final r1 không?

**Đáp án C:** E04 thuộc **W0** theo event time, nhưng quá hạn vì `WM≥10:07`. Không nằm trong accepted final r1; phải có **durable TOO_LATE side output** và raw/evidence để xem xét restatement.

### 25.4. Bài tập D — Retry sau final

E01 ban đầu được chấp nhận khi watermark 10:00:40; cùng event ID/hash được gửi lại lúc watermark 10:07:25.

**Yêu cầu:** Có phải tạo một TOO_LATE event mới không?

**Đáp án D:** **Không**. Kiểm identity/hash ở durable store trước khi phân loại lại. Retry hợp lệ trả **DUPLICATE_NOOP**, E01 giữ `WINDOW_OPEN` của first-decision; không tạo fact/late output thứ hai.

### 25.5. Bài tập E — Cùng ID, hash khác

Một attempt D09 gửi `event_id=E01` và payload hash khác, amount thay 100.000 thành 999.999.

**Yêu cầu:** Có thể chọn bản đến sau hoặc tự đổi event ID thành E01b?

**Đáp án E:** **Không.** Trả **BLOCK_PAYLOAD_CONFLICT**, giữ cả hai raw attempts với provenance, không ghi đè fact E01; cần nguồn xác nhận correction có version và rule riêng nếu dữ liệu đầu tiên sai.

### 25.6. Bài tập F — Count bằng nhưng keys sai

Accepted keys `{E01,E02,E03,E05,E06}`. Fact lại có `{E01,E02,E04,E05,E06}`.

**Yêu cầu:** `COUNT` phát hiện gì, full outer key diff tìm gì?

**Đáp án F:** Counts đều 5 nên `COUNT` không phát hiện. Key diff: **E03 ACCEPTED_NOT_PUBLISHED**, **E04 FACT_WITHOUT_ACCEPTED**; fact đã đưa too-late event vào sai kỳ. **BLOCK**.

### 25.7. Bài tập G — Đếm và đối soát tiền

Nguồn có sáu unique event amounts lần lượt `100000,50000,200000,150000,120000,80000`. E04 (80.000) quá hạn; năm event khác accepted.

**Yêu cầu:** Raw total, accepted total, too-late total; đối soát?

**Đáp án G:** `raw=700000` VND, `accepted=620000` VND, `too-late=80000` VND; `700000=620000+80000`. Có thể đúng kỹ thuật nhưng Finance cần 100% giao dịch có thể **NOT_READY**.

### 25.8. Bài tập H — Watermark đúng biên

`W0=[10:00,10:05)`, `G=2m`. Một event W0 có captured watermark:

```text
10:04:59.999
10:05:00.000
10:06:59.999
10:07:00.000
NULL
```

**Đáp án H:** Lần lượt **WINDOW_OPEN, LATE_WITHIN_GRACE, LATE_WITHIN_GRACE, TOO_LATE, UNKNOWN_WATERMARK**. Event có `event_at=10:05:00` thuộc W1 dù captured WM thế nào.

### 25.9. Bài tập I — Chạy lại bằng watermark hiện tại

Exact replay hôm sau dùng `watermark=11:00` cho toàn bộ events W0, thay vì captured watermarks ở D01–D06.

**Yêu cầu:** Vì sao replay mismatch và sửa thế nào?

**Đáp án I:** Tất cả có thể bị đánh dấu **TOO_LATE** do dùng progress hiện tại, làm sai lịch sử. Exact replay phải pin **source snapshot, original/captured WM or deterministic progress, rule/reference versions, order**; còn đánh giá lại policy phải tạo run/generation mới và diff rõ lý do.

### 25.10. Bài tập J — Crash trước và sau commit

Pipeline xử lý E03. Case 1 crash **sau insert decision nhưng trước commit**. Case 2 crash **sau commit decision/fact/outbox nhưng trước source ACK**.

**Đáp án J:** Case 1 phải **rollback** toàn bộ effects của transaction; retry tạo một committed decision/fact/outbox. Case 2 durable effect đã có, retry là **idempotent no-op**, sau đó ACK nguồn. Không đánh đồng retry/ACK với exactly-once delivery.

### 25.11. Bài tập K — Replay revision bị nhân

Window final r1 có **count=5, amount=620000**; restatement r2 có **count=6, amount=700000**. Consumer cộng hai message và báo `count=11`, `amount=1320000`.

**Đáp án K:** Consumer đang cộng hai **replacement snapshots**. Cần upsert revision r2 **thay** r1, hoặc dùng delta có idempotency/retraction theo contract. Correct current result r2 là **6/700000**; giữ r1 cho audit, không cộng dồn.

### 25.12. Bài tập L — Out-of-order và late khác nhau

Thứ tự nhận đầu tiên theo event time: `10:01:00,10:01:40,10:04:20,10:02:40,10:04:59,10:03:30`.

**Yêu cầu:** Event nào out-of-order theo prior running max? Event nào late-within-grace?

**Đáp án L:** Out-of-order: **E03 và E04**, vì thấp hơn prior max; late-within-grace: **E03 và E06** vì captured WM nằm trong `[10:05,10:07)`. Các tập giao nhau nhưng không giống nhau. E04 là too-late, E06 không out-of-order.

### 25.13. Bài tập M — CDC source version

U12 version 12 trạng thái PAID đến trước U11 version 11 trạng thái PENDING; một replay cũ chỉ chứa U11 được chạy sau khi current state đã version 12.

**Đáp án M:** Current state phải giữ **version 12 PAID**. U11 là **STALE_VERSION_NOOP**, dù replay tới sau; cần guard cả **source version** và **publication generation**. Không dùng broker offset hai partitions như thứ tự version toàn cục.

### 25.14. Bài tập N — Dataset READY và suite PASS

Fixture B1 cho đúng **5 accepted, 1 TOO_LATE side output**, mọi facts/decisions/retry đúng kỳ vọng. Finance yêu cầu tất cả 6 giao dịch trước settlement; dashboard Ops được phép provisional với disclaimer.

**Đáp án N:** **Integration suite PASS** vì pipeline làm đúng policy và lưu evidence. **Finance NOT_READY** khi chưa có restatement/approval bảo đảm completeness. **Ops có thể READY_WITH_LIMITATIONS** nếu có policy được duyệt, owner, scope, as-of, 1 event quá hạn được công bố, expiry và kế hoạch sửa.

## 26. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Kiểm late trước khi dedup | Retry sau final thành too-late giả | Identity/hash check trước |
| Dùng arrival lag thay watermark grace | Loại nhầm E03 | Captured WM so window deadline |
| Phân loại event theo processing time window | Sai cửa sổ nghiệp vụ | Event-time window `[start,end)` |
| Coi out-of-order đồng nghĩa late | Cờ lỗi và action sai | Đo riêng hai khái niệm |
| Dùng `LAG` thay running max | Bỏ sót event disorder | Window running MAX theo scope |
| Dùng offset từ hai partitions làm total order | CDC update sai | Source version/LSN |
| Dedup bằng amount/timestamp | Mất business events hợp lệ | Authoritative event identity |
| Same ID khác hash → last-write-wins | Che source integrity conflict | Block/quarantine |
| `ON CONFLICT DO NOTHING` không kiểm hash | Che payload changes | Compare immutable identity |
| Recompute với current WM | Replay decisions thay đổi giả | Historical WM/policy |
| Coi source manifest rỗng là expected 0 | Pass completeness giả | Verified manifest/partition inventory |
| Không lưu TOO_LATE side output | Không thể restate | Durable side output+raw ref |
| Accepted→fact chỉ so COUNT | Missing và extra keys triệt tiêu | FULL OUTER JOIN |
| Sum amount nhiều currency | Tổng vô nghĩa | Group by currency |
| Crash sau DB commit trước ACK sinh extra fact | Duplicate business effect | Durable idempotency |
| ACK source trước DB commit | Có thể mất event | ACK sau durable effect |
| Retry sink không kiểm revision/hash | Cộng lặp hoặc ghi sai | Versioned upsert/outbox |
| Replay old generation ghi đè mới | Hồi quy trạng thái | Monotonic source and publication versions |
| Gộp exact replay với restatement | Xóa lịch sử | Mode/approval/version riêng |
| Khi test PASS tự cho Finance READY | Bỏ too-late unresolved | Separate consumer gates |
| Bỏ quarantine/side outputs khỏi numerator | Metric “đẹp” giả | Raw→all decisions reconciliation |
| Dùng một quality rate không ghi scope | Sai mẫu số và mức rủi ro | Explicit cohort, denominator, source |
| Tăng grace vô hạn để giảm late | Trễ final và tốn state | Trade-off theo SLA |
| Bỏ regression về dấu bằng tại end+grace | Lỗi off-by-one | Boundary cases |
| Chỉ thử unit HashMap, không thử DB | Bỏ sót race/rollback | Isolated PostgreSQL integration |
| Không kiểm tác động sau crash | Half-committed state bị bỏ sót | Post-failure durable assertions |

## 27. Ghi nhớ

**Kiểm thử dữ liệu đến muộn, trùng lặp và chạy lại** phải bảo đảm: **mỗi unique business event có một quyết định nhất quán theo captured watermark và rule version; mỗi retry hợp lệ không tạo thêm business effect; mọi quá-hạn được lưu side output có thể truy vết; mọi replay cùng input/policy tái lập cùng canonical projection; và mọi thay đổi sau final là restatement có revision/approval rõ ràng**. Với fixture B1, **8 delivery attempts→6 unique events→3 window-open+2 late-within-grace+1 too-late→5 accepted facts tổng 620.000 VND và một side-output 80.000 VND**. Đây là **bằng chứng kiểm thử kỹ thuật**; consumer chỉ được dùng khi **source manifest, key/value reconciliation, timeliness, quyền truy cập và hard gates theo mục đích sử dụng** đều đạt.
