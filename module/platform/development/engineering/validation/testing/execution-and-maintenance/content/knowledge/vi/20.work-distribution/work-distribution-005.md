# Giữ định danh ổn định khi tổng hợp kết quả nhiều worker

Khi một đợt kiểm thử được chia cho nhiều worker, kết quả thường đến không theo thứ tự: worker nhanh gửi report trước, worker chậm gửi sau, một worker có thể mất kết nối rồi được thay thế, và một test có thể được chạy lại ở attempt tiếp theo. Nếu hệ thống tổng hợp chỉ dựa vào tên máy, số thứ tự dòng hoặc thời điểm nhận report, cùng một test có thể bị đếm nhiều lần hoặc kết quả cũ ghi đè kết quả mới.

Muốn tổng hợp đúng, cần định danh ổn định cho toàn bộ chuỗi thực thi: run, test invocation, work item, worker assignment và attempt. Định danh của test phải tồn tại độc lập với worker đang chạy nó. Mỗi kết quả cần mang đủ khóa để truy vết về run và test gốc; aggregator cần xử lý message lặp, kết quả đến muộn, retry và worker bị thay thế theo một quy tắc xác định.

## 1. Vì sao định danh ổn định quan trọng?

Một test suite có thể chạy trên một máy hoặc được phân phối qua nhiều process/container. Trong môi trường phân tán, các tình huống sau là bình thường:

- Hai worker cùng lúc gửi kết quả về một aggregator.
- Worker gửi report thành công nhưng không nhận được acknowledgement, nên gửi lại.
- Worker bị mất heartbeat, work item được giao cho worker khác, rồi worker cũ bất ngờ gửi kết quả.
- Một test fail và được retry; attempt đầu và attempt sau đều cần lưu lại.
- Kết quả đến theo thứ tự khác nhau giữa các lần chạy.
- Một shard hoàn tất trong khi shard khác còn chạy hoặc bị hủy.
- Một report bị thiếu, bị trùng hoặc có schema version khác.

Nếu mỗi report không có định danh ổn định, aggregator khó phân biệt “một kết quả được gửi hai lần” với “hai test khác nhau có nội dung giống nhau”. Hệ thống có thể đếm sai số test, đánh dấu sai trạng thái cuối, mất bằng chứng flaky hoặc gắn defect vào nhầm worker.

Định danh ổn định giúp:

- Nhận diện duy nhất một lần chạy và từng test invocation.
- Phân biệt logical test với worker/process thực thi nó.
- Lưu riêng các attempt mà không tạo thêm test case giả.
- Khử trùng lặp khi message được gửi lại.
- Bỏ qua kết quả lỗi thời từ worker đã mất quyền sở hữu.
- Tái tạo cùng một báo cáo dù thứ tự message thay đổi.
- Truy vết từ kết quả tới source revision, test data, worker và evidence.

## 2. Mô hình định danh theo nhiều cấp

Không dùng một trường `id` cho mọi đối tượng. Mỗi cấp có vòng đời và ý nghĩa khác nhau.

| Định danh | Đại diện cho | Vòng đời | Có đổi khi retry/reassign không? |
|---|---|---|---|
| `run_id` | Một đợt thực thi được orchestrator khởi tạo. | Từ lúc lập kế hoạch tới khi run đóng. | Không đổi trong cùng run. |
| `suite_id` / `plan_id` | Bộ test hoặc kế hoạch phân phối đã được chọn. | Gắn với cấu hình run. | Không đổi trong run; revision được ghi riêng. |
| `test_case_id` | Một test logic trong catalog. | Ổn định qua nhiều run. | Không đổi chỉ vì đổi worker hoặc tên hiển thị. |
| `invocation_id` | Một lần gọi cụ thể của test case, gồm tham số/data case. | Một invocation trong một run. | Không đổi khi invocation được retry hoặc chuyển worker. |
| `work_item_id` | Đơn vị công việc mà orchestrator phân phối. | Trong một run hoặc plan. | Không đổi khi reassign. |
| `worker_slot_id` | Vị trí logic trong pool worker của run. | Trong một run. | Có thể giữ nguyên khi process được thay thế. |
| `worker_instance_id` | Một process/container thực tế. | Từ lúc process khởi tạo tới lúc kết thúc. | Đổi khi worker process được thay thế. |
| `assignment_id` / `lease_id` | Một lần giao work item cho worker. | Một lease/assignment cụ thể. | Tạo mới khi reassign. |
| `attempt_no` | Số thứ tự lần thử của một invocation. | Trong invocation. | Tăng khi retry. |
| `attempt_id` | Định danh duy nhất của một attempt. | Một lần thực thi cụ thể. | Mỗi attempt có ID riêng. |
| `event_id` / `result_id` | Một message hoặc record kết quả được phát ra. | Theo event/result. | Không đổi khi gửi lại cùng event. |

Một quan hệ điển hình:

```text
run_id
  |
  +-- invocation_id (test_case_id + data/parameter identity)
  |      |
  |      +-- attempt 1 / attempt_id A
  |      |       +-- assignment X -> worker_instance_1
  |      |
  |      +-- attempt 2 / attempt_id B (retry)
  |              +-- assignment Y -> worker_instance_2
  |
  +-- invocation_id khác
         +-- attempt 1 / attempt_id C
                 +-- assignment Z -> worker_instance_3
```

`worker_instance_id` cho biết process nào thực thi attempt. Nó không phải định danh của test. Nếu attempt được chuyển từ worker 1 sang worker 2, `invocation_id` vẫn giữ nguyên; `assignment_id`, `worker_instance_id` và `attempt_id` phản ánh lần thực thi mới.

## 3. Tạo run ID một lần ở orchestrator

Orchestrator tạo `run_id` khi bắt đầu một đợt kiểm thử và truyền nguyên giá trị đó tới mọi shard, worker, subprocess và result reporter. Worker không tự sinh run ID riêng vì aggregator sẽ coi các report thuộc cùng đợt là nhiều run độc lập.

Một run ID cần:

- Duy nhất trong phạm vi hệ thống lưu kết quả.
- Không phụ thuộc hostname, PID hoặc thứ tự worker khởi động.
- Được tạo trước khi phân phối work.
- Có mặt trong log, artifact path, event và report.
- Không bị tái sử dụng khi rerun cùng commit hoặc cùng suite.

UUID hoặc ULID có thể dùng làm run ID. Nếu dùng ULID để dễ sắp xếp gần theo thời gian tạo, không dùng thứ tự ULID thay cho thứ tự nghiệp vụ giữa các worker. Thời gian tạo và thứ tự hoàn tất là hai khái niệm khác nhau.

Ví dụ:

```text
run_id = 01JEV8Q9K6Z7R4M2W5P3N1A0BC
source_revision = 8f1a2d7
suite_revision = regression-v42
environment_id = qa-cluster-03
```

Run ID là khóa tương quan. Các thuộc tính như source revision, suite revision và environment nên là field riêng, không nối tất cả vào chuỗi ID vì chúng có thể dài, nhạy cảm hoặc thay đổi định dạng.

## 4. Định danh test case và test invocation

`test_case_id` đại diện cho test logic, không nên phụ thuộc vào tên worker hay vị trí trong report. Có thể dùng ID tường minh trong test catalog hoặc quy ước ổn định từ module/class/method và framework identifier.

Ví dụ:

```text
test_case_id = checkout.payment.declined-card
```

Tên hiển thị có thể thay đổi để dễ đọc, nhưng nếu ID được dùng trong lịch sử, dashboard và defect linkage thì việc đổi ID cần được xem như thay đổi contract dữ liệu. Có thể lưu `display_name` riêng để không buộc ID gánh nhiệm vụ hiển thị.

### 4.1. Parameterized test cần invocation ID riêng

Một test case có thể được gọi nhiều lần với bộ tham số khác nhau. Nếu chỉ dùng `test_case_id`, aggregator sẽ gộp nhiều lần gọi thành một kết quả.

Ví dụ test kiểm tra ba loại thẻ:

| `test_case_id` | `case_key` | `invocation_id` |
|---|---|---|
| `checkout.payment.authorization` | `visa-declined` | `runA:checkout.payment.authorization:visa-declined` |
| `checkout.payment.authorization` | `mastercard-expired` | `runA:checkout.payment.authorization:mastercard-expired` |
| `checkout.payment.authorization` | `amex-valid` | `runA:checkout.payment.authorization:amex-valid` |

`case_key` nên là mã ổn định của bộ dữ liệu. Không dùng index dòng trong CSV nếu thứ tự dòng có thể thay đổi. Nếu cần sinh ID từ tham số, chuẩn hóa tham số trước rồi băm bằng thuật toán ổn định như SHA-256; không dùng `Object.hashCode()` hoặc hash mặc định có thể khác giữa process/runtime.

### 4.2. Canonicalize dữ liệu trước khi băm

Nếu invocation ID chứa hash tham số, cần xác định quy tắc canonicalization:

- Sắp xếp key của object/map trước khi serialize.
- Chuẩn hóa kiểu số và định dạng chuỗi.
- Xác định rõ cách biểu diễn `null`, field vắng mặt và giá trị mặc định.
- Chuẩn hóa Unicode nếu dữ liệu đầu vào có thể dùng nhiều dạng tương đương.
- Loại bỏ field ngẫu nhiên hoặc timestamp không thuộc logic test.
- Không đưa password, token hoặc dữ liệu cá nhân vào ID.

Tốt nhất là dùng `case_key` do test data quản lý. Hash canonical parameters chỉ nên là phương án khi không có khóa dữ liệu ổn định và cần phát hiện thay đổi input.

### 4.3. ID ổn định không có nghĩa giữ ID khi test logic đổi

Nếu test được tách thành hai scenario khác nhau hoặc semantics thay đổi đáng kể, tạo ID mới hoặc quản lý migration/alias rõ ràng. Không tái sử dụng một ID cũ cho test logic khác chỉ để dashboard không xuất hiện dòng mới; điều đó làm lịch sử kết quả mất ý nghĩa.

## 5. Work item và định danh worker

Orchestrator thường chia test invocation thành work item rồi giao cho worker. Một work item nên có ID riêng, ví dụ `work_item_id`, và chứa `invocation_id` mà nó đại diện.

### 5.1. Phân biệt worker slot và worker instance

- `worker_slot_id` là vị trí logic như `worker-02` trong một run. Nó có thể được tái sử dụng khi process chết và được khởi động lại.
- `worker_instance_id` định danh process/container cụ thể, ví dụ UUID tạo lúc worker khởi động.
- `hostname`, `PID`, container ID và executor thread name là metadata chẩn đoán; không nên dùng làm khóa duy nhất toàn hệ thống.

Hostname có thể trùng giữa container, PID được tái sử dụng sau khi process kết thúc, thread name có thể lặp giữa worker. Có thể ghi các giá trị này để điều tra nhưng cần `worker_instance_id` riêng.

### 5.2. Work item giữ nguyên khi reassign

Khi worker không heartbeat, orchestrator có thể thu hồi lease và giao cùng work item cho worker khác. `work_item_id` và `invocation_id` vẫn giữ nguyên. Tạo `assignment_id`/`lease_id` mới để phân biệt lần giao mới.

Nếu mỗi lần reassign tạo work item ID mới, aggregator có thể tưởng đó là hai test độc lập và đếm trùng. Nếu giữ nguyên assignment ID, không thể phân biệt kết quả đến từ lease cũ hay lease mới.

### 5.3. Fencing token chống worker cũ ghi kết quả muộn

Giả sử worker A giữ lease version 4, bị timeout và orchestrator giao lại work cho worker B với lease version 5. Worker A sau đó hoàn thành và gửi kết quả muộn. Nếu aggregator chỉ kiểm tra `work_item_id`, kết quả từ A có thể ghi đè kết quả của B.

Dùng fencing token hoặc assignment generation tăng đơn điệu:

```text
work_item_id = work-784
worker A assignment_generation = 4
worker B assignment_generation = 5
```

Aggregator chỉ chấp nhận trạng thái authoritative từ generation hiện hành theo policy. Kết quả từ generation cũ vẫn có thể lưu ở vùng audit/late-result để điều tra, nhưng không được ghi đè trạng thái work item đã được giao lại.

Fencing token cần được kiểm tra ở nơi ghi kết quả, không chỉ ở worker. Nếu worker cũ vẫn có quyền ghi trực tiếp database mà không có điều kiện generation, lease timeout một mình không ngăn được stale write.

## 6. Attempt ID và retry history

Một invocation có thể có nhiều attempt. Mỗi attempt phải được lưu riêng để giữ lịch sử lỗi, thời gian, log và evidence.

Ví dụ:

```text
run_id: run-1842
invocation_id: run-1842:checkout.payment.declined-card:case-07
attempt_no: 1
attempt_id: attempt-01
status: FAILED
worker_instance_id: worker-instance-a

run_id: run-1842
invocation_id: run-1842:checkout.payment.declined-card:case-07
attempt_no: 2
attempt_id: attempt-02
status: PASSED
worker_instance_id: worker-instance-b
```

Kết quả cuối của invocation được tính theo retry policy, không phải bằng cách xóa attempt trước. Trường hợp attempt 1 fail, attempt 2 pass cần giữ cả hai thông tin và có thể phân loại `flaky = true`.

### 6.1. `attempt_no` và `attempt_id` có mục đích khác nhau

`attempt_no` là số thứ tự dễ đọc trong một invocation. `attempt_id` là ID duy nhất của lần chạy thực tế. Nếu một message của attempt 1 được gửi lại, nó vẫn giữ nguyên attempt ID và event ID; không tạo attempt mới chỉ vì delivery retry.

Chỉ tăng `attempt_no` khi orchestrator quyết định thực sự chạy lại test. Việc gửi lại report do lỗi acknowledgement không phải là một lần chạy test mới.

### 6.2. Phân biệt execution retry và message retry

| Tình huống | `attempt_no` | `attempt_id` | `event_id` |
|---|---:|---|---|
| Worker gửi lại cùng report vì không nhận ACK | Giữ nguyên | Giữ nguyên | Giữ nguyên |
| Test chạy lại sau failure | Tăng | Tạo mới | Tạo mới cho result event mới |
| Worker bị thay thế và thực thi lại invocation | Tăng theo policy | Tạo mới | Tạo mới |
| Aggregator xử lý lại event do consumer restart | Giữ nguyên | Giữ nguyên | Giữ nguyên |

Phân biệt hai loại retry này giúp hệ thống không đếm một report delivery thành một test execution mới.

## 7. Thiết kế result envelope thống nhất

Mọi worker nên phát cùng một schema kết quả, bất kể framework hoặc ngôn ngữ thực thi. Có thể thêm field tùy chọn nhưng các khóa định danh cốt lõi cần được chuẩn hóa.

Ví dụ JSON:

```json
{
  "schema_version": 1,
  "event_id": "evt-7c2f1d",
  "run_id": "run-1842",
  "suite_id": "regression-v42",
  "source_revision": "8f1a2d7",
  "test_case_id": "checkout.payment.declined-card",
  "invocation_id": "run-1842:checkout.payment.declined-card:case-07",
  "work_item_id": "work-784",
  "assignment_id": "assign-912",
  "assignment_generation": 5,
  "worker_slot_id": "worker-02",
  "worker_instance_id": "worker-instance-b",
  "attempt_no": 2,
  "attempt_id": "attempt-02",
  "status": "PASSED",
  "started_at": "2026-12-11T04:10:02.100Z",
  "finished_at": "2026-12-11T04:10:03.420Z",
  "duration_ms": 1320,
  "evidence": [
    {
      "type": "junit-xml",
      "uri": "artifacts/run-1842/worker-02/attempt-02/result.xml",
      "sha256": "<64-hex-character-digest>"
    }
  ]
}
```

Các giá trị trong ví dụ là minh họa; chuỗi digest là placeholder có dạng 64 ký tự hex. `started_at` và `finished_at` là wall-clock timestamp để truy vết; `duration_ms` nên được đo bằng monotonic clock trong worker. Không tính duration bằng cách trừ timestamp của hai máy khác nhau nếu clock skew chưa được kiểm soát.

### 7.1. Schema version

`schema_version` cho phép aggregator biết cách đọc report. Khi thêm field bắt buộc hoặc đổi semantics, tăng version hoặc dùng quy tắc tương thích rõ ràng. Không âm thầm đổi ý nghĩa của `status`, `duration_ms` hoặc `invocation_id`.

### 7.2. Metadata không phải định danh

Các field như `hostname`, `container_id`, `branch_name`, `browser_version`, `os_name` và `display_name` có giá trị chẩn đoán nhưng không thay thế khóa định danh. Metadata có thể thay đổi mà logical invocation vẫn là một.

### 7.3. Evidence URI phải có namespace

Artifact path nên có `run_id`, worker hoặc attempt để tránh ghi đè:

```text
artifacts/<run_id>/<worker_instance_id>/<attempt_id>/result.xml
artifacts/<run_id>/<worker_instance_id>/<attempt_id>/screenshot.png
```

Nếu test được reassign, attempt mới có path riêng. Không dùng `report.xml` chung cho mọi worker trong cùng thư mục vì worker có thể ghi đè nhau.

## 8. Aggregator phải idempotent

Trong hệ thống phân tán, message có thể được giao ít nhất một lần (at-least-once). Consumer có thể xử lý event xong nhưng crash trước khi ACK; broker sẽ gửi lại. Vì vậy, aggregator phải chấp nhận cùng event nhiều lần mà không nhân đôi kết quả.

### 8.1. Khử trùng lặp bằng event ID

Lưu `event_id` với unique constraint. Khi event đã tồn tại và payload hash giống nhau, coi lần nhận tiếp theo là duplicate hợp lệ và trả ACK. Nếu cùng `event_id` nhưng payload khác, không âm thầm ghi đè; ghi conflict để điều tra producer hoặc corruption.

### 8.2. Dùng khóa nghiệp vụ cho logical result

Một khóa tự nhiên cho attempt result có thể là:

```text
(run_id, invocation_id, attempt_id)
```

Một khóa cho attempt number có thể là:

```text
(run_id, invocation_id, attempt_no)
```

Nếu schema đảm bảo một attempt ID cho một attempt number, có thể enforce cả hai. Result summary của invocation có khóa:

```text
(run_id, invocation_id)
```

Không dùng `worker_instance_id` trong khóa logical result vì một invocation có thể được thực thi trên worker khác sau reassignment.

### 8.3. Ví dụ schema lưu kết quả

```sql
CREATE TABLE test_attempt_results (
    run_id VARCHAR(80) NOT NULL,
    invocation_id VARCHAR(200) NOT NULL,
    attempt_id VARCHAR(80) NOT NULL,
    attempt_no INTEGER NOT NULL,
    event_id VARCHAR(100) NOT NULL UNIQUE,
    worker_instance_id VARCHAR(100) NOT NULL,
    assignment_generation BIGINT NOT NULL,
    status VARCHAR(30) NOT NULL,
    duration_ms BIGINT,
    payload_hash VARCHAR(64) NOT NULL,
    received_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (run_id, invocation_id, attempt_id),
    UNIQUE (run_id, invocation_id, attempt_no)
);
```

Đây là schema minh họa. Cần điều chỉnh kiểu timestamp, giới hạn độ dài, cú pháp upsert và isolation theo DBMS. `received_at` là thời điểm aggregator nhận event, không phải thời điểm test bắt đầu/kết thúc.

### 8.4. Transaction khi nhận event

Trong một transaction, aggregator nên:

1. Kiểm tra hoặc insert `event_id` vào inbox/deduplication table.
2. Xác thực run, invocation, attempt và assignment generation.
3. Insert attempt result với unique key.
4. Cập nhật summary nếu event còn authoritative theo policy.
5. Commit rồi mới ACK message.

Nếu transaction commit nhưng ACK bị mất, message gửi lại sẽ bị nhận diện duplicate. Nếu transaction rollback, message có thể được xử lý lại an toàn. Không ACK trước khi lưu kết quả bền vững.

## 9. Chống kết quả đến muộn và stale worker

Kết quả đến muộn không phải lúc nào cũng sai. Một attempt có thể hoàn thành sau khi deadline run đã đóng, hoặc worker cũ có thể gửi report sau khi lease bị thu hồi. Aggregator cần phân biệt kết quả muộn có giá trị audit với kết quả được phép thay đổi trạng thái hiện tại.

### 9.1. Kiểm tra assignment generation

Mỗi lần assignment tăng `assignment_generation` hoặc fencing token. Khi nhận kết quả:

- Generation hiện hành: có thể cập nhật work item theo policy.
- Generation cũ: lưu vào late-result/audit nếu cần, nhưng không ghi đè kết quả authoritative.
- Generation không tồn tại: từ chối hoặc quarantine event.

### 9.2. Không dùng timestamp nhận làm thứ tự authoritative

Message đến muộn có thể có `finished_at` sớm hơn nhưng được nhận sau; clock giữa worker có thể lệch. Không dùng `received_at` để quyết định attempt nào mới hơn. Dùng `attempt_no`, assignment generation và state transition do orchestrator cấp.

Timestamp vẫn hữu ích để điều tra latency, nhưng không nên là cơ chế duy nhất giải quyết race condition.

### 9.3. Đóng run và late result policy

Khi run chuyển sang trạng thái đóng, định nghĩa rõ:

- Có chấp nhận report đến muộn trong một grace period không?
- Report muộn có được cập nhật summary cuối không?
- Khi nào report chỉ được lưu audit?
- Ai được phép mở lại run?
- Báo cáo đã publish có cần version mới nếu kết quả muộn được chấp nhận không?

Không âm thầm sửa report đã chốt. Nếu policy cho phép cập nhật, tạo report revision mới và lưu lịch sử thay đổi.

## 10. Quy tắc tổng hợp trạng thái nhiều attempt

Aggregator cần tách ba khái niệm:

- **Attempt status:** kết quả của một lần thực thi cụ thể.
- **Invocation final status:** kết quả cuối của một test invocation sau khi áp dụng retry policy.
- **Run status:** trạng thái tổng thể của đợt kiểm thử.

Các trạng thái attempt có thể gồm:

| Status | Ý nghĩa |
|---|---|
| `PASSED` | Assertion và bước kiểm tra của attempt thành công. |
| `FAILED` | Assertion nghiệp vụ thất bại. |
| `ERROR` | Lỗi test harness, setup hoặc exception ngoài assertion. |
| `TIMEOUT` | Attempt vượt ngân sách thời gian. |
| `SKIPPED` | Test không được thực thi theo điều kiện skip rõ ràng. |
| `CANCELLED` | Attempt bị hủy theo yêu cầu orchestrator/CI. |
| `INFRA_ERROR` | Lỗi hạ tầng khiến không thể kết luận test logic. |

### 10.1. Final status theo retry policy

Ví dụ policy cho một invocation:

- Không retry: final status bằng attempt duy nhất.
- Retry tối đa N lần và có ít nhất một attempt pass: final status có thể là `PASSED`, đồng thời `flaky = true` nếu có attempt trước đó fail/error/timeout.
- Tất cả attempt đều fail: final status `FAILED` hoặc `ERROR` theo phân loại cuối cùng/policy.
- Run bị hủy trước khi có attempt kết thúc: `CANCELLED` hoặc `INCOMPLETE`, không coi là pass.
- Không có report nhưng invocation đã được plan: `MISSING_RESULT`/`INCOMPLETE`, không tự chuyển thành `SKIPPED`.

Đây là policy mẫu; dự án cần công bố quy tắc chính thức. Giữ đầy đủ attempt history để người đọc biết một test pass ngay lần đầu hay chỉ pass sau retry.

### 10.2. Không cộng số attempt thành số test

Nếu một invocation chạy ba attempt, dashboard vẫn đếm một logical test, ba execution attempts. Cần hiển thị riêng:

- Expected invocations.
- Completed invocations.
- Attempt count.
- Final pass/fail/error/timeout.
- Flaky invocation count.
- Missing/incomplete invocation count.

Nếu cộng tất cả attempt vào tổng số test, tỷ lệ pass/fail sẽ bị sai khi retry xảy ra.

### 10.3. Run chỉ hoàn tất khi biết tập expected work

Aggregator cần manifest hoặc plan ghi rõ danh sách invocation dự kiến. Chỉ nhìn vào số report đã nhận không đủ để biết suite đã hoàn thành. Một run có 99 report có thể đã đủ nếu plan có 99 invocation, hoặc thiếu một report nếu plan có 100.

Manifest nên được lưu cùng run với plan revision, invocation IDs và shard assignment. Run chỉ được đánh dấu hoàn tất khi mọi invocation ở trạng thái cuối theo policy hoặc run bị đóng/hủy rõ ràng.

## 11. Phân phối shard có tính xác định

Nếu cùng một plan và cùng tập invocation, phân phối shard ổn định giúp tái hiện lỗi, so sánh thời gian và tránh thay đổi assignment không cần thiết.

### 11.1. Không dùng thứ tự file làm định danh

Không định danh test bằng dòng thứ 25 trong report, index của mảng sau khi sort tùy runtime hoặc thứ tự file filesystem. Thứ tự có thể đổi khi thêm test, đổi runner hoặc chạy parallel.

### 11.2. Dùng stable hash hoặc partition manifest

Một cách đơn giản là canonicalize invocation ID rồi tính hash ổn định:

```text
shard = unsigned(SHA-256(invocation_id)) mod shard_count
```

Đây là ví dụ ý tưởng; cần định nghĩa chính xác byte encoding, lấy phần hash nào và chuyển sang số unsigned theo cùng một cách ở mọi implementation. Nếu shard count thay đổi, modulo có thể chuyển nhiều test sang shard khác. Với hệ thống cần hạn chế movement, cân nhắc consistent hashing hoặc lưu partition manifest của run.

### 11.3. Ghi lại partition plan

Manifest của run nên ghi:

- `shard_count`.
- Thuật toán và version partition.
- Danh sách invocation trong mỗi shard.
- Plan revision.
- Worker assignment generation.

Khi debug, có thể tái tạo đúng cách phân phối của run cũ thay vì tính lại theo cấu hình mới.

## 12. Tổng hợp kết quả theo cách xác định

Kết quả phải giống nhau bất kể message đến theo thứ tự nào, miễn là tập event hợp lệ và policy giống nhau.

### 12.1. Không dùng arrival order làm thứ tự test

Sắp xếp báo cáo bằng khóa ổn định, ví dụ:

1. `test_case_id`.
2. `invocation_id` hoặc `case_key`.
3. `attempt_no`.
4. `attempt_id` để phân biệt duy nhất.

Không sắp xếp theo thời điểm aggregator nhận event nếu mục tiêu là tạo report tái lập. Có thể cung cấp chế độ chronological view riêng để điều tra timeline.

### 12.2. Không dùng counter tăng tại thời điểm nhận làm ID

Nếu aggregator cấp `result_number = 1, 2, 3...` theo thứ tự message đến, số thứ tự sẽ khác giữa các lần chạy. Dùng khóa ổn định làm ID; nếu cần số thứ tự hiển thị, tạo sau khi đã sort theo quy tắc xác định.

### 12.3. Tính lại summary từ dữ liệu nguồn

Summary nên là phép tổng hợp có thể tái tạo từ attempt results và run manifest. Tránh cập nhật counter bằng phép cộng không idempotent khi nhận message. Nếu cần materialized summary để đọc nhanh, cập nhật trong transaction hoặc rebuild được từ dữ liệu nguồn.

### 12.4. Các phép tổng hợp phải đúng ngữ nghĩa

Một số phép tính có thể cộng trực tiếp nếu event được deduplicate, như tổng duration của các invocation final. Nhưng duration của nhiều attempt không phải duration của logical test nếu mục tiêu là đo thời gian người dùng chờ. Cần xác định metric:

- `attempt_duration_ms`: thời lượng một lần thực thi.
- `invocation_elapsed_ms`: từ attempt đầu bắt đầu tới final completion, bao gồm backoff/retry nếu đo trải nghiệm tổng.
- `worker_busy_ms`: thời gian worker thực sự bận.
- `run_wall_time_ms`: từ run start tới run completion.

Không cộng duration của worker song song để suy ra wall-clock duration của run.

## 13. Ví dụ aggregator xử lý event lặp và kết quả đến muộn

Giả sử aggregator nhận ba event:

| Event | Invocation | Attempt | Generation | Status | Nhận xét |
|---|---|---:|---:|---|---|
| `evt-A` | `inv-01` | 1 | 4 | `TIMEOUT` | Attempt đầu từ worker A. |
| `evt-B` | `inv-01` | 2 | 5 | `PASSED` | Retry trên worker B, lease mới. |
| `evt-A` (gửi lại) | `inv-01` | 1 | 4 | `TIMEOUT` | Delivery duplicate của cùng event. |

Aggregator xử lý:

1. Lưu `evt-A` và attempt 1.
2. Lưu `evt-B` và attempt 2; generation 5 hiện hành nên attempt 2 là execution authoritative sau reassignment.
3. Nhận lại `evt-A`; unique `event_id` cho biết event đã xử lý, nên ACK mà không tăng attempt count hoặc ghi đè summary.
4. Invocation final là `PASSED` theo retry policy; `flaky = true` vì attempt 1 timeout.
5. Báo cáo hiển thị một invocation, hai attempts, một retry và một flaky test.

Nếu `evt-A` có cùng event ID nhưng payload khác, aggregator ghi conflict và quarantine thay vì chọn payload đến sau. Nếu một event generation cũ chưa từng được nhận, vẫn có thể lưu làm audit nhưng không được ghi đè trạng thái authoritative của generation 5.

## 14. Ví dụ cấu trúc dữ liệu và truy vấn

Một mô hình lưu trữ có thể tách run, invocation, attempt và event inbox:

```sql
CREATE TABLE test_runs (
    run_id VARCHAR(80) PRIMARY KEY,
    plan_revision VARCHAR(100) NOT NULL,
    source_revision VARCHAR(100) NOT NULL,
    status VARCHAR(30) NOT NULL,
    started_at TIMESTAMP WITH TIME ZONE NOT NULL,
    finished_at TIMESTAMP WITH TIME ZONE
);

CREATE TABLE test_invocations (
    run_id VARCHAR(80) NOT NULL,
    invocation_id VARCHAR(200) NOT NULL,
    test_case_id VARCHAR(200) NOT NULL,
    case_key VARCHAR(160),
    final_status VARCHAR(30),
    flaky BOOLEAN NOT NULL DEFAULT FALSE,
    max_attempts INTEGER NOT NULL DEFAULT 1,
    PRIMARY KEY (run_id, invocation_id),
    FOREIGN KEY (run_id) REFERENCES test_runs(run_id)
);

CREATE TABLE processed_result_events (
    event_id VARCHAR(100) PRIMARY KEY,
    payload_hash VARCHAR(64) NOT NULL,
    processed_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Bảng `test_attempt_results` ở phần trước lưu từng attempt. `max_attempts` là giới hạn retry được lập kế hoạch, không phải số attempt đã chạy; số thực tế được đếm từ bảng attempt. Các bảng này chỉ là ví dụ về khóa và quan hệ; hệ thống thực tế có thể dùng event store, document database hoặc object storage thay cho một schema quan hệ.

Truy vấn lịch sử attempt của một invocation:

```sql
SELECT attempt_no, attempt_id, worker_instance_id,
       assignment_generation, status, duration_ms
FROM test_attempt_results
WHERE run_id = :run_id
  AND invocation_id = :invocation_id
ORDER BY attempt_no, attempt_id;
```

Truy vấn phải sắp xếp bằng khóa ổn định. Không phụ thuộc thứ tự mặc định của database.

## 15. Bảo đảm provenance và khả năng truy vết

Một kết quả test cần trả lời được: chạy ở đâu, bằng code nào, dữ liệu nào, worker nào, attempt nào và evidence nằm ở đâu.

Metadata nên có:

- Run ID, plan/suite revision và source commit.
- Test case ID, invocation ID và data case key.
- Attempt ID/number và assignment generation.
- Worker slot/instance ID, runtime version và environment.
- Browser/OS/DBMS version khi liên quan.
- Started/finished timestamp và monotonic duration.
- Result status, error category và failure message đã redact.
- Evidence URI, checksum và retention metadata.
- Aggregator schema version và receive/processing timestamp.

Không đưa token, password, cookie hoặc dữ liệu cá nhân vào định danh hay report. Nếu test data chứa thông tin nhạy cảm, dùng alias và dữ liệu giả; artifact cần quyền truy cập và thời hạn lưu rõ ràng.

### 15.1. Correlation ID xuyên suốt pipeline

Truyền `run_id`, `invocation_id` và `attempt_id` qua log context, request header, message metadata và database audit fields khi phù hợp. Khi test gọi service bất đồng bộ, dùng correlation ID để nối command, worker event và kết quả cuối.

Không dùng một ID chung cho mọi lớp. Ví dụ, `run_id` tương quan toàn đợt; `attempt_id` tương quan một lần thực thi; `event_id` khử trùng lặp một message. Mỗi ID có phạm vi riêng.

### 15.2. Evidence bất biến

Sau khi worker upload artifact, lưu checksum và path gắn với attempt ID. Nếu upload lại cùng artifact, checksum giống nhau có thể xác nhận nội dung không đổi. Nếu cùng URI nhưng checksum khác, không âm thầm thay thế evidence cũ; tạo version hoặc báo conflict.

## 16. Kiểm tra tính toàn vẹn trước khi đóng run

Trước khi aggregator đánh dấu run hoàn tất, kiểm tra các invariant:

- Mọi invocation trong manifest có final status hoặc được đánh dấu missing/cancelled theo policy.
- Mỗi attempt thuộc đúng run và invocation.
- Attempt number không trùng trong một invocation.
- Event ID không trùng với payload khác.
- Assignment generation phù hợp lịch sử giao việc.
- Không có stale result ghi đè trạng thái hiện hành.
- Summary counts khớp số invocation duy nhất, không phải số event/attempt.
- Artifact URI có thể truy cập và checksum hợp lệ theo policy.
- Run có trạng thái terminal và thời điểm đóng.

Nếu thiếu report, không tự điền `PASSED`. Đánh dấu `INCOMPLETE` hoặc `MISSING_RESULT`, tạo diagnostic và giữ run ở trạng thái chưa hoàn tất nếu policy yêu cầu. Đây là cách tránh một pipeline xanh giả do worker mất tích.

## 17. Chẩn đoán lỗi định danh và tổng hợp

| Triệu chứng | Nguyên nhân có thể có | Cách kiểm tra |
|---|---|---|
| Một test xuất hiện hai lần trong report | Invocation ID phụ thuộc worker hoặc event chưa deduplicate. | So sánh run/invocation/attempt/event IDs. |
| Retry bị đếm thành test mới | Dùng attempt ID hoặc worker ID làm test identity. | Kiểm tra khóa logical invocation. |
| Kết quả cũ ghi đè kết quả mới | Không kiểm tra assignment generation hoặc dùng arrival timestamp. | Xem lease history và fencing token. |
| Report thay đổi giữa hai lần tổng hợp | Sort theo arrival order hoặc counter cấp khi nhận event. | Sort theo test/invocation/attempt key. |
| Mất attempt đầu sau retry | Summary ghi đè attempt history. | Tách attempt table khỏi invocation summary. |
| Run báo pass dù thiếu worker report | Không đối chiếu expected manifest. | So sánh expected invocation với received final result. |
| Artifact bị ghi đè | Path dùng tên cố định chung cho worker. | Namespace theo run/worker/attempt. |
| Duplicate event tạo tăng counter | Consumer không idempotent. | Unique event ID và transaction inbox. |
| Worker cũ tiếp tục ghi sau reassignment | Lease không có fencing token ở storage boundary. | Kiểm tra generation khi ghi. |
| Parameterized cases bị gộp | Chỉ dùng test case ID. | Thêm stable case key/invocation ID. |

Khi điều tra, giữ raw event và payload hash để có thể tái dựng cách aggregator tính summary. Không chỉ lưu report cuối đã tổng hợp vì thông tin về duplicate, late event hoặc conflict có thể đã mất.

## 18. Checklist review work distribution và aggregation

### Định danh

- [ ] Orchestrator tạo một `run_id` và truyền cho mọi worker.
- [ ] `test_case_id` ổn định, tách khỏi display name.
- [ ] Parameterized invocation có `case_key`/`invocation_id` riêng.
- [ ] `work_item_id` giữ nguyên khi reassign.
- [ ] Worker slot và worker process instance được phân biệt.
- [ ] Assignment/lease có generation hoặc fencing token.
- [ ] Attempt ID khác event ID và không đổi khi gửi lại cùng message.

### Result và aggregation

- [ ] Mọi worker phát cùng result schema có version.
- [ ] Event ID có unique constraint và payload hash.
- [ ] Attempt result có khóa idempotent.
- [ ] Summary invocation được tính từ attempt history và retry policy.
- [ ] Duplicate event không tăng counter hoặc tạo bản ghi mới.
- [ ] Late/stale result không ghi đè trạng thái authoritative.
- [ ] Report được sort theo khóa ổn định.
- [ ] Expected manifest được đối chiếu trước khi đóng run.

### Truy vết và vận hành

- [ ] Log, artifact và message mang run/invocation/attempt correlation IDs.
- [ ] Artifact path có namespace và checksum.
- [ ] Raw events, conflicts và late results có retention phù hợp.
- [ ] Dashboard phân biệt logical tests, attempts, retries và flaky tests.
- [ ] Không lưu secret hoặc dữ liệu cá nhân trong ID/report.
- [ ] Có kiểm thử aggregator với duplicate, out-of-order, stale worker và partial run.

## 19. Duy trì định danh ổn định trong CI/CD

Định nghĩa result schema và identity contract trong thư viện reporter dùng chung. Orchestrator chịu trách nhiệm tạo run, invocation manifest, work item và assignment generation. Worker chỉ bổ sung worker instance, attempt và result của phần việc được giao. Aggregator xác thực khóa, deduplicate event, lưu attempt history và tính summary theo policy đã version.

Khi thay đổi cách đặt test ID, partition algorithm hoặc result schema, xem đó là thay đổi ảnh hưởng tới lịch sử và dashboard. Cần version hóa, hỗ trợ dữ liệu cũ trong thời gian chuyển đổi và kiểm tra khả năng đọc report của run trước. Không đổi thuật toán hash hoặc canonicalization mà không ghi partition/schema version.

Trong CI, theo dõi số invocation dự kiến/đã nhận, duplicate event, late result, stale generation, retry, flaky rate, missing report và thời gian aggregation. Các chỉ số này cho biết lỗi nằm ở test logic, worker, transport hay aggregator.

Khi mọi lớp dùng định danh đúng phạm vi, kết quả nhiều worker có thể được tổng hợp bất kể thứ tự đến, retry không làm tăng số test giả, worker cũ không ghi đè kết quả mới và mỗi failure vẫn truy ngược được tới attempt cùng evidence cụ thể. Đây là nền tảng để phân phối công việc có thể tái lập và báo cáo kiểm thử đáng tin cậy.
