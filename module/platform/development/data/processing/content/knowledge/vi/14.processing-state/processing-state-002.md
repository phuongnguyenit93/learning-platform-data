# Trạng thái theo khóa, theo công đoạn và theo toàn bộ công việc

## 1. Vì sao phải phân biệt ba phạm vi trạng thái?

Trong module **DATA_PROCESSING**, một pipeline có thể đọc dữ liệu từ collection, tệp, truy vấn hoặc nguồn sự kiện; sau đó chuẩn hóa, lọc, biến đổi, nhóm, join và tổng hợp bằng Java Collections, Stream API hay một nền tảng batch/streaming phân tán. Để vận hành đúng, pipeline không chỉ cần biết **kết quả đã tính** mà còn phải biết **đang xử lý đến đâu**, **đầu vào nào đã được chấp nhận**, **phần nào có thể chạy lại** và **khi nào kết quả có thể công bố**.

Từ “trạng thái” (*state*) có ít nhất ba phạm vi quan trọng:

1. **Trạng thái theo khóa (*per-key state*)**: dữ liệu tích lũy cho một khóa nghiệp vụ, ví dụ tổng doanh thu của khách A trong cửa sổ 5 phút hoặc phiên bản đơn hàng mới nhất.
2. **Trạng thái theo công đoạn (*per-stage state*)**: tiến độ, kết quả và lỗi của bước `VALIDATE`, `DEDUP`, `AGGREGATE` hoặc `SINK`, có thể chi tiết tới từng partition và từng attempt.
3. **Trạng thái của toàn bộ công việc (*job/run-wide state*)**: tình trạng chung của một lần chạy, chẳng hạn `RUNNING`, `READY_TO_COMMIT`, `COMPLETED`, `FAILED` hoặc `CANCELLED`.

Ba trạng thái này **liên quan nhưng không đồng nghĩa**. Một khách hàng có tổng tiền đúng không chứng minh job đã hoàn thành; một stage tính xong trong RAM không chứng minh kết quả đã được ghi vào sink; một job báo `FAILED` không có nghĩa tất cả kết quả từng stage đều vô dụng.

### 1.1. Tình huống xuyên suốt

Giả sử job `daily-payments-2026-11-29` xử lý 4 lần xuất hiện của bản ghi:

| Vị trí nguồn | eventId | customerId | amount (USD) | Ý nghĩa |
| --- | --- | --- | ---: | --- |
| 1 | `e-1` | A | 10.00 | Sự kiện hợp lệ |
| 2 | `e-2` | A | 5.00 | Sự kiện hợp lệ |
| 3 | `e-2` | A | 5.00 | Bản sao được phát lại |
| 4 | `e-3` | B | 7.50 | Sự kiện hợp lệ |

Sau bước khử trùng, còn ba sự kiện duy nhất. Nếu nhóm theo `(customerId,currency)`, ta có:

| Phạm vi | Trạng thái mẫu |
| --- | --- |
| Theo khóa `(A,USD)` | `count=2`, `sum=15.00` |
| Theo khóa `(B,USD)` | `count=1`, `sum=7.50` |
| Stage `VALIDATE` | `input=4`, `output=4`, `SUCCEEDED` |
| Stage `DEDUP` | `input=4`, `output=3`, `duplicate=1`, `SUCCEEDED` |
| Stage `AGGREGATE` | `input=3`, `outputGroups=2`, `SUCCEEDED` |
| Job | `READY_TO_COMMIT` nếu mới tính trong RAM; chỉ `COMPLETED` sau khi cam kết đầu ra bền vững theo hợp đồng |

Tổng doanh thu hợp lệ là **22.50 USD**, không phải 27.50 USD. Quan trọng hơn, **tổng 22.50 vẫn chưa đủ để kết luận job hoàn tất** nếu chưa ghi kết quả và tiến độ xử lý an toàn.

### 1.2. Mục tiêu học tập

Sau bài học, người học có thể:

- Thiết kế ba phạm vi state, chỉ rõ khóa định danh, vòng đời, nơi lưu và tiêu chí hoàn thành.
- Phân biệt **trạng thái nghiệp vụ**, **trạng thái thực thi** và **chứng cứ đã commit**.
- Dùng Java `Map`, `Set`, `record` và Stream API để triển khai state đơn giản, phát hiện trùng và đối soát.
- Hiểu giới hạn giữa state trong RAM với state bền vững, snapshot, checkpoint và event log.
- Xử lý retry, partition, race condition, idempotency, lỗi giữa các stage và thay đổi phiên bản logic.
- Quản lý keyed state, window, TTL, watermark, late events và backpressure trong streaming.
- Kiểm thử bất biến số lượng, tính đúng đắn tổng hợp và vòng đời hoàn thành của job.

## 2. Mô hình ba tầng trạng thái

| Khía cạnh | Theo khóa | Theo công đoạn | Theo toàn bộ công việc |
| --- | --- | --- | --- |
| Đối tượng | Một `customerId`, `orderId` hoặc `(key,window)` | Một stage/operator/partition/attempt | Một `jobId + runId` |
| Dữ liệu chính | `sum`, `count`, revision, dedup flags, timer | Số vào/ra/lỗi, offset, phase, attempt, watermark | Kết quả các stage, nguồn/snapshot, manifest, trạng thái cuối |
| Vòng đời | Tạo, cập nhật, hết hạn hoặc xóa theo hợp đồng | Pending → Running → Succeeded/Failed/Skipped | Created → Running → Committing → Completed/Failed/Cancelled |
| Độ lớn | Theo số khóa và số cửa sổ còn sống | Theo số stage, task và partition | Theo số job/run cần lưu lịch sử |
| Khả năng phục hồi | Keyed state/checkpoint/changelog hoặc DB | Stage checkpoint, metadata tiến độ, logs | Orchestrator/metadata store và trạng thái commit |
| Sai lầm điển hình | Dùng key sai, duplicate count, TTL quá ngắn | Đếm nhầm retry, ghi `SUCCEEDED` quá sớm | Đánh dấu `COMPLETED` khi một sink còn lỗi |

### 2.1. State khác dữ liệu sự kiện và metric

Cần phân biệt:

- **Event/data record:** thông tin đầu vào như `PaymentCreated(eventId, amount, eventTime)`.
- **State:** giá trị được giữ giữa các thao tác, ví dụ `sumByCustomer[A] = 15.00`.
- **Decision/audit:** lý do vì sao đã giữ hoặc loại một sự kiện, hoặc vì sao job chuyển trạng thái.
- **Metric:** quan sát vận hành như `records_processed_total` và `checkpoint_latency_ms`.

Không phải mọi metric là state có thể khôi phục. Một bộ đếm trên dashboard có thể bị cộng lại sau retry; một aggregate được dùng để quyết định tiền phải ghi xuống sink cần bảo đảm nhất quán mạnh hơn.

Trong batch nhỏ, state có thể nằm trong `HashMap`. Trong hệ phân tán, state theo khóa có thể được lưu trong state store và tái dựng bằng checkpoint/changelog. Trạng thái job thường được ghi ở kho metadata của orchestrator; **không thể thay thế** bằng một map tổng tiền.

### 2.2. Chọn định danh đủ phạm vi

Ví dụ:

~~~text
Keyed state:
  (tenantId, customerId, currency, windowStart, policyVersion)

Stage execution state:
  (jobId, runId, stageId, partitionId, attemptId)

Job execution state:
  (jobId, runId)
~~~

Không dùng `customerId` đơn lẻ nếu cùng mã có thể xuất hiện ở nhiều tenant, nhiều currency hoặc nhiều cửa sổ. Không dùng `stageId` đơn lẻ để ghi tiến độ khi một stage được chạy nhiều lần hoặc có nhiều partition.

**`jobId`** mô tả công việc logic; **`runId`** phân biệt các lần chạy. Một job có thể được chạy lại cùng input, chạy backfill theo ngày khác hoặc dùng phiên bản rule mới. Nếu không tách hai định danh, retry và backfill có thể ghi đè metadata lịch sử.

## 3. Trạng thái theo khóa: bản ghi tích lũy, phiên bản và cửa sổ

### 3.1. Phân loại keyed state

| Loại keyed state | Ví dụ | Cần kiểm soát |
| --- | --- | --- |
| **Aggregate state** | `(count, sum)` của khách hàng | Dedup, tiền tệ, phép gộp, overflow |
| **Latest-state** | Revision lớn nhất của đơn hàng | Event đến muộn, tombstone, xung đột cùng revision |
| **Dedup state** | `eventId → fingerprint` | Phạm vi uniqueness, TTL, replay |
| **Join state** | Bản ghi phía A chờ bản ghi phía B | Thời hạn chờ, join cardinality, unmatched records |
| **Window state** | Tổng tiền của khách A trong `[10:00,10:05)` | Event time, watermark, allowed lateness |
| **Timer/session state** | Phiên hoạt động chưa kết thúc | Timer, idle timeout, merge window |
| **Review state** | Quyết định của một hồ sơ đang chờ kiểm tra | Version, approval, bảo mật và concurrency |

Một khóa có thể có nhiều thành phần state; nhưng không nhất thiết nên dồn mọi thứ vào một object khổng lồ. Phân chia theo chức năng và vòng đời giúp giảm bộ nhớ, tránh đọc/ghi những phần không liên quan.

### 3.2. Hàm chuyển trạng thái theo khóa

Một phép cập nhật điển hình:

\[
S_{k,t+1} = F(S_{k,t}, e_t, policyVersion).
\]

Trong đó:

- `S` là state hiện tại cho khóa `k`.
- `e_t` là sự kiện đầu vào được xử lý.
- `F` là hàm chuyển state đã công bố.
- `policyVersion` xác định bộ luật xử lý.

Với sum/count:

\[
count' = count + 1,\qquad sum' = sum + amount.
\]

Công thức chỉ đúng nếu **sự kiện được phép tính đúng một lần**. Nếu `e-2` phát lại, việc gọi hàm cộng lần nữa tạo trạng thái sai dù phép cộng `BigDecimal` hoàn toàn chính xác.

Trước khi cập nhật:

1. Kiểm tra schema, kiểu và đơn vị.
2. Chuẩn hóa key theo quy tắc được hai phía thống nhất.
3. Kiểm tra idempotency/dedup và xung đột cùng ID.
4. Áp dụng hàm chuyển state.
5. Ghi state và đầu ra theo đảm bảo bền vững đã chọn.

### 3.3. Tính thuần và tính xác định

Lý tưởng là `F` không có side effect không kiểm soát, không phụ thuộc `Locale.getDefault()`, clock hiện tại hoặc dữ liệu tham chiếu bất định. Nếu cần tỷ giá, trạng thái chặn hoặc bảng giá, hãy cung cấp snapshot/version đã xác định.

Khi replay cùng lịch sử và cùng policy, state phải được dựng lại theo cùng cách. Với phép tổng `BigDecimal` không làm tròn trung gian, thứ tự cộng các số hữu hạn không làm đổi giá trị toán học. Nhưng với `double`, thứ tự cộng có thể làm thay đổi sai số; với `MathContext` hoặc `setScale` áp dụng ở các bước khác nhau, các partial aggregate cũng có thể khác nhau.

### 3.4. Keyed state không tự được giải phóng

Một stream có thể có hàng triệu `customerId`, và một khách hàng có thể có state ở nhiều window. Cần đo:

- `active_keys` và `active_key_windows`.
- Bytes state, số key mới theo phút.
- `state_ttl_evictions`, `state_restore_duration`.
- Tỷ lệ event đến sau TTL hoặc sau watermark.

**TTL bảo vệ tài nguyên, nhưng có thể thay đổi ngữ nghĩa.** Nếu dedup state chỉ giữ 24 giờ, một sự kiện phát lại sau 30 giờ có thể bị coi là mới nếu không có lớp unique constraint bền vững khác. Nếu window state bị xóa trước khi late event được xử lý, báo cáo có nguy cơ thiếu dữ liệu.

## 4. Trạng thái theo công đoạn: tiến độ và lỗi của từng bước

Một pipeline thường có các công đoạn như:

~~~text
READ → PARSE → NORMALIZE → VALIDATE → DEDUP → TRANSFORM
     → GROUP/AGGREGATE → SINK → VERIFY
~~~

Trạng thái theo stage không nên chỉ là một `boolean done`. Với mỗi stage cần biết:

- **Đầu vào:** bao nhiêu bản ghi hoặc vị trí nguồn đã nhận.
- **Đầu ra:** bao nhiêu bản ghi, bao nhiêu nhóm hoặc bytes đã tạo.
- **Nhánh rẽ:** bị từ chối, bị cách ly, trùng lặp, chờ xét duyệt.
- **Thực thi:** phase, attempt, owner, thời gian bắt đầu/kết thúc, lỗi cuối cùng.
- **Bền vững:** output manifest, checkpoint hoặc transaction ID.
- **Phụ thuộc:** stage trước đã có đầu ra ổn định chưa, stage sau có dùng kết quả đó chưa.

### 4.1. Máy trạng thái minh họa

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> RUNNING: Bắt đầu attempt
    RUNNING --> SUCCEEDED: Hoàn tất và đạt điều kiện bền vững
    RUNNING --> FAILED: Có lỗi
    RUNNING --> CANCELLED: Hủy
    PENDING --> SKIPPED: Điều kiện không cần chạy
    FAILED --> RUNNING: Retry với attempt mới
    SUCCEEDED --> [*]
    CANCELLED --> [*]
    SKIPPED --> [*]
~~~

Trong mô hình này, `SUCCEEDED` nghĩa là đã đạt **tiêu chí hoàn thành của stage**. Nếu stage có nhiệm vụ ghi sink, không được báo thành công khi chỉ serialize xong nội dung trong RAM. Nếu stage là phép biến đổi thuần trong một job chưa commit, có thể ghi `COMPUTED` hoặc `READY` riêng thay vì khẳng định đã xuất bản.

**Retry không phải quay ngược lịch sử.** Một stage có attempt 1 thất bại rồi attempt 2 thành công. Nên giữ lịch sử hai attempt, đồng thời có trạng thái hiệu lực hiện tại. Nếu chỉ ghi đè `FAILED` bằng `SUCCEEDED` mà không lưu `attemptId`, mất khả năng điều tra và phân biệt retry với lần chạy mới.

### 4.2. Stage với nhiều partition/task

Nếu stage `AGGREGATE` có 8 partition, toàn stage chỉ nên được đánh dấu thành công khi **tất cả partition bắt buộc** đã đáp ứng tiêu chí hoàn tất và đầu ra được công nhận.

Ví dụ trạng thái:

~~~text
stage = AGGREGATE
runId = run-42
partition 0: SUCCEEDED, checkpoint=cp-100
partition 1: SUCCEEDED, checkpoint=cp-100
partition 2: FAILED, attempt=3
partition 3..7: SUCCEEDED, checkpoint=cp-100
stage effectiveStatus: FAILED / RETRYING, không phải SUCCEEDED
~~~

Không suy ra stage thành công vì “7/8 partition đã xong”. Với một số hệ thống, partial outputs có thể tồn tại để tránh xử lý lại toàn bộ; nhưng cần **manifest và giao thức commit** bảo đảm output của attempt cũ không bị nhân đôi với output của attempt mới.

### 4.3. Đếm bản ghi giữa các stage không luôn bằng nhau

Các phép biến đổi có thể thay đổi số dòng:

| Stage | Input | Output | Lý do |
| --- | ---: | ---: | --- |
| VALIDATE | 4 | 4 | Không bản ghi lỗi trong ví dụ |
| DEDUP | 4 | 3 | Loại 1 lần phát lại |
| AGGREGATE | 3 | 2 | Ba sự kiện thành hai nhóm |
| SINK | 2 nhóm | 2 nhóm | Ghi hai summary |

Vì vậy **không được yêu cầu `input_count == output_count` cho mọi stage**. Bất biến phải dựa trên ý nghĩa:

\[
N_{\mathrm{dedupInput}}
= N_{\mathrm{uniqueOutput}} + N_{\mathrm{duplicates}}
\]

nếu hai nhánh loại trừ nhau và mọi record đều được phân loại; đối với phép nhóm mà mỗi sự kiện thuộc đúng một nhóm:

\[
N_{\mathrm{uniqueOutput}} = \sum_k count(k).
\]

Nếu có join một-nhiều hoặc record thuộc nhiều hopping windows, số lượng bản ghi/assignment sẽ khác; cần thay phương trình đối soát tương ứng.

## 5. Trạng thái toàn bộ công việc: từ bắt đầu đến commit

Trạng thái job cho biết tiến độ chung của một **run** có đầu vào, policy và đầu ra cụ thể.

### 5.1. Các mốc đề xuất

| Job phase | Ý nghĩa | Khi nào chuyển |
| --- | --- | --- |
| `CREATED` | Đã định danh job/run, chưa nhận xử lý | Nhận yêu cầu chạy |
| `VALIDATING_INPUT` | Kiểm tra tham số, snapshot, quyền và schema | Đầu vào đã được xác minh |
| `RUNNING` | Có stage đang xử lý | Bắt đầu thực thi |
| `READY_TO_COMMIT` | Kết quả đã tính/kiểm tra sơ bộ, chưa công bố bền vững | Các stage tính toán đạt điều kiện |
| `COMMITTING` | Đang ghi hoặc công bố đầu ra theo giao thức commit | Bắt đầu commit |
| `COMPLETED` | Mọi đầu ra bắt buộc, checkpoint và đối soát đã đạt hợp đồng | Commit và xác minh thành công |
| `FAILED` | Không thể hoàn thành với attempt hiện tại | Lỗi không thể tiếp tục hoặc vượt retry policy |
| `CANCELLED` | Được hủy theo cơ chế có kiểm soát | Có tín hiệu hủy |
| `PARTIAL` | Một phần có kết quả nhưng chưa đáp ứng toàn bộ mục tiêu | Chỉ dùng nếu hợp đồng cho phép công bố từng phần |

`PARTIAL` không được gán nhãn như `COMPLETED`. Với luồng vô hạn, job thường ở `RUNNING` lâu dài và được theo dõi bằng **checkpoint/watermark/lag**. “Hoàn tất một checkpoint” không có nghĩa “luồng sự kiện đã kết thúc”.

### 5.2. Điều kiện hoàn thành phải rõ ràng

Để đánh dấu `COMPLETED` cho batch xuất báo cáo:

1. Đầu vào xác định bằng `snapshotId`, manifest hoặc ranh giới offset.
2. Tất cả stage bắt buộc được xử lý theo chính sách.
3. Không còn record hoặc partition `PENDING` bị bỏ quên.
4. Những đầu ra cần công bố được ghi **bền vững**, không chỉ còn trong RAM.
5. Các nhánh lỗi/quarantine/audit cần thiết đã được ghi hoặc có cam kết rõ ràng.
6. Đã đối soát số bản ghi, các aggregate và phiên bản policy.
7. Metadata commit hoặc checkpoint được ghi an toàn, đồng bộ với mức đảm bảo sink.
8. Báo cáo đã được công bố theo version thích hợp, nếu bước publish là một phần job.

**Một stage trả `SUCCEEDED` không thay thế điều kiện hoàn thành toàn job.** Ví dụ `AGGREGATE` tính xong, nhưng `SINK` timeout: trạng thái job phải tiếp tục `COMMITTING`/chuyển `FAILED` hoặc retry, không được kết luận đã hoàn thành.

### 5.3. Job ID, run ID và attempt ID

Giả sử:

~~~text
jobId = daily-payments
runId = 2026-11-29-v1
stageId = AGGREGATE
partitionId = 3
attemptId = 2
~~~

Khóa này phân biệt retry của một partition với lần backfill khác. Nếu cùng job chạy lại để sửa dữ liệu tháng trước, nên dùng run/snapshot/version rõ ràng. Không dùng duy nhất ngày hiện tại làm định danh nếu có thể chạy nhiều lần trong một ngày.

## 6. Quan hệ giữa ba phạm vi state

~~~mermaid
flowchart TD
    J["Job run: RUNNING / COMMITTING"] --> V["Stage VALIDATE + metrics"]
    J --> D["Stage DEDUP + source checkpoint"]
    J --> A["Stage AGGREGATE + partition attempts"]
    J --> S["Stage SINK + output manifest"]
    A --> K1["Key A/USD: count=2, sum=15.00"]
    A --> K2["Key B/USD: count=1, sum=7.50"]
    S --> C["Durable commit + reconciliation"]
    C --> F["Job COMPLETED"]
~~~

Cấu trúc quan hệ cần được thiết kế theo **hợp đồng và ranh giới bền vững**:

- `keyState` là đầu vào để tính summary; nó có thể được tái dựng từ log nếu lưu đủ sự kiện.
- `stageState` cho biết operator/task đã hoàn thành tới đâu, kết quả đã ghi ở đâu và lỗi gì xảy ra.
- `jobState` điều phối sự phụ thuộc giữa các stage và quyết định kết quả tổng thể có thể công bố không.

Không bắt buộc cả ba phải lưu trong cùng database. Điều quan trọng là biết **điểm nhất quán**: metadata của job có thể nói `COMPLETED` khi đầu ra nào, phiên bản nào đã được commit.

### 6.1. Bản đồ phân quyền ghi

| State | Thành phần nên có quyền ghi | Để tránh |
| --- | --- | --- |
| Keyed aggregate | Operator/key owner hoặc transaction có concurrency control | Hai worker cùng cộng một sự kiện hai lần |
| Stage progress | Task/coordinator với `attemptId` và version | Attempt cũ ghi đè tiến độ mới |
| Job status | Orchestrator/coordinator điều phối run | Một worker tự đánh dấu toàn job thành công |
| Audit/quarantine | Nhánh xử lý lỗi với quyền phù hợp | Mất chứng cứ do lỗi sink phụ |
| Output manifest | Thành phần commit/publish | Công bố kết quả chưa đầy đủ hoặc trộn hai run |

Trong batch có thể có một coordinator duy nhất; trong hệ phân tán cần cơ chế **fencing token, optimistic locking hoặc version check** để một worker đã hết quyền không ghi đè trạng thái hiện tại.

## 7. Ví dụ Java 17: mô hình ba phạm vi trong bộ nhớ

Ví dụ này minh họa một batch nhỏ được xử lý trong RAM. Nó **chưa kết nối sink bền vững**, vì vậy khi tính xong chỉ trả `READY_TO_COMMIT`, không báo `COMPLETED`.

Hợp đồng của mẫu:

- Các bản ghi đã được parse, schema hợp lệ, `amount` là USD decimal chính xác với scale thống nhất.
- `eventId` duy nhất cho một sự kiện. Nếu cùng ID và payload khác, coi là xung đột.
- Dùng cùng key `(customerId,currency)` để tổng hợp; không cộng khác currency.
- `eventTime` là `Instant`; thông tin `latestEventTime` chỉ là trạng thái bổ sung theo key.
- Dòng dữ liệu trong `List` có thứ tự nhưng không suy nghĩa thời gian nghiệp vụ từ vị trí phần tử.

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public class ThreeScopeStateExample {

    enum Stage { VALIDATE, DEDUP, AGGREGATE }
    enum StageStatus { SUCCEEDED }
    enum JobStatus { READY_TO_COMMIT }

    record Payment(
        String eventId,
        String customerId,
        String currency,
        BigDecimal amount,
        Instant eventTime
    ) {}

    record GroupKey(String customerId, String currency) {}

    record KeyState(
        long count, BigDecimal total, Instant latestEventTime
    ) {
        static KeyState first(Payment p) {
            return new KeyState(1L, p.amount(), p.eventTime());
        }

        KeyState add(Payment p) {
            Instant latest = p.eventTime().isAfter(latestEventTime)
                ? p.eventTime() : latestEventTime;
            return new KeyState(
                Math.addExact(count, 1L),
                total.add(p.amount()),
                latest
            );
        }
    }

    record StageState(
        long inputRecords,
        long outputRecords,
        long discardedRecords,
        StageStatus status
    ) {}

    record JobSnapshot(
        String runId,
        JobStatus status,
        Map<GroupKey, KeyState> byKey,
        Map<Stage, StageState> byStage
    ) {}

    static void validate(Payment p) {
        Objects.requireNonNull(p, "payment");
        Objects.requireNonNull(p.eventId(), "eventId");
        Objects.requireNonNull(p.customerId(), "customerId");
        Objects.requireNonNull(p.currency(), "currency");
        Objects.requireNonNull(p.amount(), "amount");
        Objects.requireNonNull(p.eventTime(), "eventTime");

        if (p.eventId().isBlank() || p.customerId().isBlank()) {
            throw new IllegalArgumentException("Blank identity field");
        }
        if (!"USD".equals(p.currency())
                || p.amount().signum() < 0
                || p.amount().scale() != 2) {
            throw new IllegalArgumentException("Invalid USD amount");
        }
    }

    static JobSnapshot computeInMemory(
            String runId, List<Payment> inputs) {
        Map<String, Payment> firstByEvent = new HashMap<>();
        Map<GroupKey, KeyState> keyed = new HashMap<>();
        long discardedDuplicates = 0L;

        for (Payment p : inputs) {
            validate(p);
            Payment previous = firstByEvent.putIfAbsent(
                p.eventId(), p);

            if (previous != null) {
                if (!previous.equals(p)) {
                    throw new IllegalStateException(
                        "Conflicting eventId: " + p.eventId()
                    );
                }
                discardedDuplicates =
                    Math.addExact(discardedDuplicates, 1L);
                continue;
            }

            GroupKey key = new GroupKey(
                p.customerId(), p.currency());
            keyed.compute(
                key, (k, state) -> state == null
                    ? KeyState.first(p)
                    : state.add(p)
            );
        }

        long rawCount = inputs.size();
        long uniqueCount = firstByEvent.size();
        EnumMap<Stage, StageState> stages =
            new EnumMap<>(Stage.class);

        stages.put(Stage.VALIDATE,
            new StageState(rawCount, rawCount, 0L,
                StageStatus.SUCCEEDED));
        stages.put(Stage.DEDUP,
            new StageState(rawCount, uniqueCount,
                discardedDuplicates, StageStatus.SUCCEEDED));
        stages.put(Stage.AGGREGATE,
            new StageState(uniqueCount, keyed.size(), 0L,
                StageStatus.SUCCEEDED));

        return new JobSnapshot(
            runId,
            JobStatus.READY_TO_COMMIT,
            Map.copyOf(keyed),
            Map.copyOf(stages)
        );
    }

    public static void main(String[] args) {
        Instant t = Instant.parse("2026-11-29T10:00:00Z");

        List<Payment> rows = List.of(
            new Payment("e-1", "A", "USD",
                new BigDecimal("10.00"), t),
            new Payment("e-2", "A", "USD",
                new BigDecimal("5.00"), t.plusSeconds(1)),
            new Payment("e-2", "A", "USD",
                new BigDecimal("5.00"), t.plusSeconds(1)),
            new Payment("e-3", "B", "USD",
                new BigDecimal("7.50"), t.plusSeconds(2))
        );

        JobSnapshot snapshot =
            computeInMemory("run-2026-11-29", rows);

        System.out.println(snapshot.status());
        // READY_TO_COMMIT (chưa có durable sink)

        System.out.println(snapshot.byKey().get(
            new GroupKey("A", "USD")).total()); // 15.00
        System.out.println(snapshot.byKey().get(
            new GroupKey("B", "USD")).total()); // 7.50

        System.out.println(snapshot.byStage().get(
            Stage.DEDUP).discardedRecords()); // 1

        long groupedCount = snapshot.byKey().values()
            .stream().mapToLong(KeyState::count).sum();

        BigDecimal grandTotal = snapshot.byKey().values()
            .stream().map(KeyState::total)
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        System.out.println(groupedCount); // 3
        System.out.println(grandTotal);   // 22.50
    }
}
~~~

### 7.1. Những điểm mẫu minh họa

- **State theo khóa**: `Map<GroupKey, KeyState>` giữ count, total và latestEventTime cho mỗi nhóm.
- **State theo stage**: `Map<Stage, StageState>` ghi số bản ghi vào/ra/bị loại và kết quả tính toán logic.
- **State theo job**: `JobSnapshot` chứa `runId`, các state con và `READY_TO_COMMIT`.
- **Dedup trước aggregate**: `firstByEvent` chặn `e-2` phát lại; payload khác cùng ID sẽ làm fail-fast.
- **Số học**: `BigDecimal` dùng để cộng số thập phân; `Math.addExact` dùng ở bộ đếm cập nhật.
- **Kiểu immutable**: `record` và `Map.copyOf` tạo snapshot khó bị sửa tình cờ; bản thân map đầu vào vẫn là dữ liệu RAM.
- **Stream API**: tổng hợp các `KeyState` để đối soát count và total.

Mã chỉ trình diễn nhánh đầu vào hợp lệ và duplicate chính xác. Nếu `validate` hoặc kiểm tra conflict ném ngoại lệ, hàm **không trả về JobSnapshot thành công**. Hệ thống sản xuất cần tạo bản ghi lỗi, trạng thái stage `FAILED` hoặc tuyến quarantine, tùy hợp đồng.

### 7.2. Vì sao stage `SUCCEEDED` vẫn chưa phải job `COMPLETED`?

Trong ví dụ, stage `AGGREGATE` đã tính xong các summary **trong RAM**. Nhưng chương trình chưa thực hiện:

- Ghi summary vào database hoặc object store.
- Ghi audit của duplicate và conflict nếu cần.
- Tạo output manifest.
- Commit tiến độ đọc nguồn.
- Xác minh số bản ghi và tổng tiền đã được ghi bền vững.

Vì vậy trạng thái cao nhất hợp lệ của job là `READY_TO_COMMIT`. Trong một pipeline thực, `SINK` hoặc `PUBLISH` sẽ có state riêng; coordinator chuyển job sang `COMPLETED` **chỉ khi toàn bộ điều kiện hoàn thành đã thỏa**.

### 7.3. Điểm mở rộng cho dữ liệu lớn

Ví dụ dùng `List` và `HashMap`, nên giữ toàn bộ đầu vào/dedup key trong bộ nhớ. Với hàng triệu key hoặc luồng vô hạn:

- Đọc theo batch/cursor thay vì giữ toàn bộ `List`.
- Dùng state store hoặc database để lưu keyed state.
- Dùng TTL/window cho state có thời hạn, nhưng không đánh đổi tính đúng đắn một cách âm thầm.
- Định nghĩa unique constraint hoặc dedup state theo phạm vi replay.
- Lưu stage/job metadata trong hệ có thể khôi phục.
- Kiểm tra hiệu năng và giới hạn bộ nhớ của state theo số key/cửa sổ.

## 8. Tính nhất quán khi một record tác động nhiều phạm vi state

Một sự kiện hợp lệ thường có ít nhất ba tác động:

1. Cập nhật `KeyState(customerId,currency)`.
2. Tăng bộ đếm `StageState(AGGREGATE)` và ghi tiến độ partition.
3. Tham gia điều kiện giúp job hoàn tất.

Nếu hệ thống chỉ lưu thành công một phần, các trạng thái **lệch nhau**. Ví dụ: tổng tiền A đã tăng 5.00 USD nhưng offset của `e-2` chưa commit. Sau restart, broker phát lại `e-2`; nếu không có dedup/idempotency, tổng sẽ tăng thêm 5.00.

### 8.1. Ba ranh giới cần phân biệt

| Ranh giới | Câu hỏi | Cách tiếp cận |
| --- | --- | --- |
| **Atomicity trong state store** | Cập nhật keyed state + local progress có nguyên tử không? | Transaction hoặc snapshot/checkpoint của framework, theo phạm vi cam kết |
| **Atomicity giữa state và sink** | State đã tăng nhưng output chưa ghi? | Transaction end-to-end nếu hỗ trợ, outbox, idempotent upsert, giao thức commit |
| **Atomicity giữa nhiều sink** | Aggregate thành công nhưng audit/quarantine thất bại? | Staging/manifest, outbox, retry có idempotency hoặc bù trừ có kiểm soát |

“Exactly-once” không nên được suy ra chỉ từ tên tính năng của broker. Cần xác định **phạm vi end-to-end** bao gồm source, state, sink và external side effects. Có thể đạt hiệu ứng một lần thông qua at-least-once delivery cộng với sink idempotent và điều kiện cập nhật được kiểm soát.

### 8.2. Crash timeline

~~~text
t0  Consumer đọc event e-2 ở offset 100
t1  Dedup xác nhận chưa xử lý
t2  KeyState[A] cộng 5.00
t3  Sink ghi summary thành công
t4  Worker crash trước khi commit offset 100
t5  Consumer replay event e-2
~~~

Nếu state t2 chưa được checkpoint nhưng sink t3 đã ghi, replay có thể dẫn đến ghi trùng hoặc ghi đè không mong muốn. Một giao thức an toàn phải quy định cách liên kết state/checkpoint/sink và xử lý lại t5.

Nếu sink ghi **aggregate snapshot với khóa `(runId,groupKey)`** qua upsert idempotent, replay cùng state có thể ghi lại cùng giá trị. Nhưng nếu sink thực hiện `balance = balance + 5.00` mỗi lần retry mà không có idempotency key/transaction, tổng sẽ bị nhân đôi.

### 8.3. Không dùng bộ đếm vận hành thay cho sự thật nghiệp vụ

Metric `attempts_processed_total` có thể tăng mỗi lần retry. Trong khi đó:

- `unique_events_applied` phải phản ánh số sự kiện logic đã thực sự ảnh hưởng keyed state.
- `records_read` có thể đếm lần xuất hiện nguồn hoặc số lần đọc; phải công bố cách đếm.
- `stage_output_committed` chỉ tăng hoặc được suy ra từ output đã commit.
- `job_status` phải dựa trên trạng thái bền vững, không dựa trên metric có thể bị reset khi restart.

## 9. Retry, idempotency và các phiên bản trạng thái

### 9.1. Attempt không phải một run mới

Một stage có thể retry nhiều lần trong cùng `runId`. Thông tin cần giữ:

~~~text
jobId: daily-payments
runId: 2026-11-29-v1
stageId: AGGREGATE
partitionId: 2
attemptId: 3
checkpointRef: cp-2026-11-29-42
policyVersion: v1
status: RUNNING
~~~

Khi attempt 2 thất bại, attempt 3 không được ghi nhầm tiến độ cũ như tiến độ mới. Cần kiểm soát version/lease/fencing token; nếu worker cũ vẫn đang chạy, không cho nó commit sau khi coordinator giao nhiệm vụ cho worker mới.

### 9.2. Optimistic concurrency cho trạng thái nghiệp vụ

Một bản ghi state trong database có thể mang `version` tăng dần. Ý tưởng SQL:

~~~sql
UPDATE customer_state
SET total_amount = :new_total,
    version = version + 1
WHERE customer_id = :customer_id
  AND currency = :currency
  AND version = :expected_version;
~~~

Nếu cập nhật 0 dòng vì version thay đổi, worker cần đọc lại state và tính lại theo chính sách, không tự ghi đè bản mới. Mẫu này chỉ minh họa; còn cần transaction, kiểm tra row count, xử lý insert lần đầu, duplicate ID và uniqueness.

**Không được tự đồng nhất `version` của DB row với `revision` nghiệp vụ.** Row version có thể tăng do nhiều cập nhật metadata; revision nghiệp vụ phải theo hợp đồng nguồn.

### 9.3. Version hóa state khi thay logic

Thay đổi quy tắc từ `groupKey=(customerId,currency)` sang `(customerId,currency,businessDate)` làm thay đổi **miền khóa**. State cũ không thể được hiểu như state mới bằng cách đổi tên trường. Cần:

1. Định danh `stateSchemaVersion` và `aggregationPolicyVersion`.
2. Xác định cách backfill hoặc migrate keyed state.
3. Dự kiến thay đổi partition/repartition và TTL.
4. Xử lý checkpoint cũ và khả năng rollback.
5. Đối soát số key, count, tổng tiền trước/sau trên phạm vi tương đương.

Tương tự, đổi timezone hoặc quy tắc Unicode sẽ làm bản ghi rơi vào group/window khác. Thay đổi logic phải được coi là thay đổi **hợp đồng trạng thái**, không chỉ một dòng code.

## 10. Batch: snapshot, stage checkpoint và job completion

Batch có phạm vi hữu hạn. Một job thường biết điểm bắt đầu và kết thúc:

~~~text
inputSnapshot = s3://.../manifest-42 hoặc databaseSnapshotId
sourceRange = fileId + row ranges, hoặc query với snapshot
runId = job-2026-11-29
outputVersion = v42
~~~

Quy trình tham khảo:

~~~mermaid
flowchart TD
    A["CREATED: định danh run"] --> B["VALIDATE INPUT: cố định snapshot"]
    B --> C["RUNNING: stages + per-key summaries"]
    C --> D["READY_TO_COMMIT: đối soát"]
    D --> E["COMMITTING: durable sink/manifest"]
    E -->|Xác minh thành công| F["COMPLETED"]
    B -->|Lỗi| G["FAILED / chờ xử lý"]
    C -->|Lỗi| G
    D -->|Sai đối soát| G
    E -->|Lỗi commit| H["RETRY / recovery"]
    H --> E
~~~

### 10.1. Stage checkpoint trong batch

Nếu input chia thành 20 partition, có thể ghi dấu tiến độ theo từng partition để retry đúng phần bị lỗi. Nhưng checkpoint phải chứa đủ để nhận ra output đã ghi trước đó. Ví dụ:

- `inputSnapshotId`.
- `stageId`, `partitionId`, `attemptId`.
- `lastDurableSourcePosition`.
- `partialOutputManifest` hoặc transaction ID.
- `stagePolicyVersion` và checksum kết quả nếu cần.

Chỉ lưu “đã đọc tới dòng 10000” mà không biết kết quả các dòng trước đã commit hay chưa có thể gây mất bản ghi hoặc nhân đôi khi chạy lại.

### 10.2. Đầu ra nhiều file và publish atomic

Nếu stage `AGGREGATE` tạo hàng trăm file partition, không nên công bố từng file như một báo cáo hoàn chỉnh khi các file còn lại chưa có. Có thể ghi vào **thư mục staging có runId** và công bố một manifest/snapshot marker chỉ sau khi mọi file bắt buộc đã tồn tại và được kiểm tra.

Hành vi atomic của rename/manifest/object store khác nhau tùy hệ thống, nên phải kiểm tra **tính chất thực tế của storage**. Không mặc định việc đổi tên thư mục qua nhiều hệ thống luôn là giao dịch nguyên tử.

### 10.3. Bản ghi lỗi và job có thể hoàn tất không?

Một job có 10 bản ghi invalid trên 1 triệu record có thể vẫn `COMPLETED` **nếu hợp đồng cho phép hoàn thành với quarantine** và mọi bản ghi invalid đã được ghi an toàn, tỷ lệ lỗi nằm trong ngưỡng quy định.

Nếu hợp đồng yêu cầu không có lỗi dữ liệu, cùng 10 bản ghi đó buộc job thất bại hoặc chờ sửa. **Trạng thái job** phải phản ánh tiêu chí hoàn thành được công bố, không chỉ có/không có bất kỳ log lỗi nào.

## 11. Streaming: keyed state, watermark và tiến độ không có điểm kết thúc

Streaming thường xử lý nguồn không giới hạn. Một job `RUNNING` có thể là bình thường, miễn lag/checkpoint/watermark ở mức chấp nhận. Không nên dùng `COMPLETED` như trạng thái mặc định của luồng đang hoạt động.

### 11.1. State theo key và cửa sổ event time

Ví dụ tổng thanh toán theo `(customerId,currency,windowStart)` trong mỗi cửa sổ 5 phút:

~~~text
window = [10:00, 10:05)
keyState[A, USD, 10:00] = {count:2, sum:15.00}
keyState[B, USD, 10:00] = {count:1, sum:7.50}
~~~

Nếu e-2 xảy ra lúc 10:04:59 nhưng tới worker lúc 10:07, nó vẫn thuộc cửa sổ 10:00 theo **event time**. Việc nó có được xử lý vào kết quả hay không phụ thuộc watermark và allowed lateness. Một job có thể đã công bố kết quả tạm và cần phát correction/retraction khi late event hợp lệ đến.

Khi cửa sổ kết thúc, state có thể được giải phóng theo policy. Tuy nhiên nếu **replay** từ trước khi state bị xóa, cần cơ chế xác định đã xử lý sự kiện nào; TTL của window state không tự thay thế dedup/unique constraint.

### 11.2. Stage progress trong streaming

Một stage có thể theo dõi:

- Offset đã đọc và offset đã commit theo partition.
- Watermark/event-time progress.
- Số records đang chờ xử lý, inflight requests.
- Last successful checkpoint ID và thời gian checkpoint.
- Bytes state và thời gian restore sau restart.
- Lag, throughput, lỗi deserialize, timeout và side-output/quarantine.

Với nguồn không có thứ tự toàn cục, **không lấy offset lớn nhất của các partition** làm tiến độ chung có ý nghĩa. Cần đánh giá tiến độ theo từng partition và cơ chế watermark của nền tảng.

### 11.3. Job-wide health khác job completion

Một job streaming có thể có:

~~~text
jobStatus = RUNNING
health = DEGRADED
reason = "partition 3 lag > threshold"
lastCheckpoint = cp-101
watermarkLag = 2 minutes
~~~

`RUNNING` mô tả vòng đời; `DEGRADED` mô tả chất lượng vận hành. Gộp cả hai thành một trường `status` duy nhất có thể làm mất thông tin cần cho alert và tự động khôi phục.

Nếu hệ thống có yêu cầu xử lý một snapshot hữu hạn từ broker đến offset mục tiêu, job có thể `COMPLETED` khi **toàn bộ ranh giới được công bố đã xử lý và commit**, không cần giả định topic đã ngừng phát dữ liệu mới.

### 11.4. Backpressure và phân chia tải

Một hot key có thể khiến một partition luôn tụt lag, dù stage tổng thể có nhiều worker. Tăng số worker không tự khắc phục nếu mọi event của cùng key vẫn phải xử lý trên một owner.

Cần đo:

- `active_keys`, `state_bytes`, `per_partition_lag`.
- `checkpoint_duration`, `restore_duration`.
- `processing_latency_p95`, queue depth, bộ nhớ và GC.
- Phân phối sự kiện theo key, hot-key share.

Khi có backpressure, không được đánh dấu offset đã xử lý chỉ vì bản ghi đã được đưa vào buffer mà chưa hoàn tất đầu ra bền vững theo hợp đồng.

## 12. State phân tán và những lỗi thường gặp

### 12.1. Hai worker cùng sửa một key

Nếu hai worker đọc `sum=10`, mỗi worker cộng thêm 5 rồi cùng ghi `sum=15`, kết quả đúng phải là `20` nhưng trạng thái cuối chỉ là `15`. Đây là **lost update**.

Giải pháp tùy nền tảng:

- Mọi sự kiện của một key đi về cùng partition/key owner.
- Dùng cập nhật nguyên tử/transaction.
- Dùng compare-and-swap hoặc optimistic locking với version.
- Thiết kế phép hợp nhất partial có tính kết hợp, với idempotency rõ ràng.

Không nên coi `ConcurrentHashMap` là giải pháp end-to-end cho nhiều JVM hoặc nhiều node. Nó chỉ cung cấp tính chất đồng thời **trong một tiến trình** theo API.

### 12.2. Chỉ giữ state trong RAM

Một `HashMap` có thể mất khi process crash. Nếu source có thể replay và phép xử lý xác định, có thể tái dựng state. Nhưng nếu sink đã ghi một phần hoặc nguồn hết retention, replay không còn đủ; cần checkpoint/snapshot/changelog và giao thức sink thích hợp.

### 12.3. Đánh dấu stage thành công trước khi ghi đầu ra

Stage tính xong nhưng output chưa durable; coordinator nhảy sang stage tiếp theo sẽ đọc thiếu hoặc lấy dữ liệu chưa commit. Phải định nghĩa `SUCCEEDED` rõ cho từng stage và lưu output reference.

### 12.4. Chỉ nhìn job status để đánh giá chất lượng

Một job `RUNNING` có thể đang tụt lag nhiều giờ, state store sắp đầy hoặc retry liên tục. Cần health metrics và alert riêng. Một job `COMPLETED` vẫn có thể cần kiểm tra kết quả dữ liệu nếu tiêu chí đối soát bị định nghĩa thiếu; phải giám sát cả data quality.

### 12.5. Gộp state theo khóa với state theo công đoạn

Dùng một `Map<String,Object>` chung chứa `customerId`, `stageStatus` và `runId` dễ dẫn đến collision namespace, thay đổi schema khó kiểm soát và sai vòng đời. Hãy dùng kiểu dữ liệu có cấu trúc và store/namespace tách biệt.

### 12.6. Không có phiên bản khi thay đổi quy tắc

Đổi chuẩn hóa `customerId`, policy dedup, timezone hoặc schema state nhưng khôi phục checkpoint cũ không tương thích có thể làm gộp sai key hoặc mất state. Cần đánh giá migration và khả năng rollback trước deploy.

### 12.7. Bỏ qua bản ghi xóa và correction

Với latest-state theo `orderId`, một sự kiện DELETE revision mới nhất có thể là trạng thái hiện hành. Nếu lọc DELETE trước khi chọn latest, state cũ có thể bị “hồi sinh”. Với aggregate, event refund/correction thường cần phép trừ hoặc retract có idempotency, không phải cứ cộng amount dương.

## 13. Thiết kế quan sát và đối soát ba phạm vi

### 13.1. Bất biến theo khóa

Nếu mỗi sự kiện hợp lệ sau dedup thuộc đúng một nhóm:

\[
\sum_{k} count(k)=N_{\mathrm{uniqueAcceptedEvents}}.
\]

Nếu cùng currency và không có thao tác điều chỉnh đặc biệt:

\[
\sum_{k} sumAmount(k)
= \sum_{e\in UniqueAcceptedEvents} amount(e).
\]

Trong ví dụ: `2+1=3` và `15.00+7.50=22.50`. Với hopping windows, một record có thể thuộc nhiều cửa sổ nên tổng count các nhóm/window có thể lớn hơn số event gốc; phải đối soát theo **số lần gán vào cửa sổ**.

### 13.2. Bất biến theo stage

Nếu `DEDUP` phân loại mọi input thành unique hoặc exact duplicate (không có conflict/invalid):

\[
N_{\mathrm{dedupInput}} =
N_{\mathrm{uniqueOutput}} + N_{\mathrm{duplicates}}.
\]

Nếu stage `VALIDATE` có ba nhánh `VALID`, `REJECTED`, `REVIEW`, thì tổng các nhánh bằng input **chỉ khi** nhánh loại trừ nhau và bản ghi được tính một lần theo vị trí nguồn. Retry không được làm metric logic tăng sai.

Với một stage phân tán, số record committed giữa các partition phải được suy ra từ dữ liệu/manifest/tiến độ **đã công nhận**, không chỉ tổng số lần attempt gọi xử lý.

### 13.3. Bất biến theo job

Một job `COMPLETED` phải có:

- `inputSnapshotId` hoặc ranh giới nguồn xác định.
- `outputManifestId` hoặc dữ liệu đích đã xác nhận.
- Bộ policy/schema/state version tương ứng.
- Tất cả stage bắt buộc đạt điều kiện hoàn tất.
- Không còn pending output không được giải thích.
- Báo cáo đối soát và các trường hợp ngoại lệ đã được xử lý theo ngưỡng hợp đồng.

Nếu thiếu một thành phần bắt buộc, trạng thái phù hợp có thể là `RUNNING`, `COMMITTING`, `FAILED` hoặc `PARTIAL`, **không âm thầm là `COMPLETED`**.

### 13.4. Metric khuyến nghị

| Phạm vi | Metric |
| --- | --- |
| Per-key | `active_key_count`, `state_bytes`, `key_updates`, `late_updates`, `state_evictions` |
| Per-stage | `stage_input`, `stage_output`, `stage_rejected`, `stage_retries`, `stage_latency`, `partition_lag` |
| Per-job | `job_elapsed_time`, `job_status`, `last_checkpoint_age`, `commit_success`, `reconciliation_errors` |
| Across scopes | `dedup_unique_count`, `sum_by_currency`, `failed_commits`, `policy_version_mismatch` |

Tránh dùng raw `customerId` làm nhãn metric cho mọi key nếu cardinality rất cao; điều này có thể làm hệ thống giám sát quá tải và lộ thông tin nhạy cảm. Nên dùng bucket, histogram, top hot keys có phân quyền hoặc truy vấn điều tra riêng.

## 14. Kiểm thử hành vi state và phục hồi

Bộ test cần kiểm tra **giá trị, chuyển trạng thái và khả năng replay**, không chỉ việc code chạy không ném ngoại lệ.

| Ca | Dữ liệu/tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| T01 | Một sự kiện hợp lệ | KeyState count=1; stage counts đúng |
| T02 | Hai sự kiện khác ID cùng khóa A | KeyState[A] count=2 và sum chính xác |
| T03 | Cùng ID, cùng payload bị phát lại | Không cộng trùng; `DEDUP.discarded=1` |
| T04 | Cùng ID nhưng amount khác | Phát hiện conflict, không âm thầm cộng |
| T05 | Mẫu 4 lần xuất hiện ở mục 1 | Unique=3, A=15.00, B=7.50, total=22.50 |
| T06 | `AGGREGATE` tính xong nhưng chưa có sink | Job chỉ `READY_TO_COMMIT`, chưa `COMPLETED` |
| T07 | SINK timeout sau khi key state đã cập nhật | Retry/rollback hoặc idempotent commit; không nhân đôi tiền |
| T08 | Crash sau ghi sink, trước commit offset | Replay không tạo double count hoặc duplicate output |
| T09 | Stage có 8 partition, 1 partition lỗi | Stage/job không `COMPLETED` |
| T10 | Attempt cũ hoàn tất sau khi worker mới nhận quyền | Fencing/version ngăn ghi đè |
| T11 | Hai worker cập nhật cùng key | Không lost update |
| T12 | Input sai schema hoặc thiếu ID | Error/quarantine theo hợp đồng, không tạo key giả |
| T13 | Key thay đổi Unicode NFC/NFD | State theo canonical key đã công bố |
| T14 | Có USD và EUR | Không cộng chung aggregate amount |
| T15 | Stream vô hạn đang hoạt động bình thường | Job `RUNNING` với health/checkpoint bình thường |
| T16 | Late event vào cửa sổ chưa đóng | State cập nhật theo watermark/allowed lateness |
| T17 | Late event sau TTL | Correction/side output theo chính sách, không mất im lặng |
| T18 | Thay aggregation key giữa hai version | Có migration/backfill và kiểm tra state cũ |
| T19 | Backfill cùng snapshot nhưng runId khác | Lịch sử run giữ được, không ghi đè mơ hồ |
| T20 | Job cho phép quarantine 10 record | `COMPLETED` chỉ nếu các ngoại lệ đã ghi an toàn và nằm trong ngưỡng |
| T21 | Job bị cancel khi đang commit | Có quy trình khôi phục và phân biệt output đã commit/chưa commit |
| T22 | State store tăng số key đột biến | Alert cardinality/backpressure, không crash âm thầm |
| T23 | Chuyển phiên bản schema state khi restore | Bị chặn hoặc migrate có kiểm soát |
| T24 | Sai quy tắc cộng count trong retry | Đối soát số sự kiện logic phát hiện chênh lệch |

### 14.1. Kiểm thử máy trạng thái

Ngoài test dữ liệu, nên kiểm thử:

- Không chuyển trực tiếp từ `CREATED` sang `COMPLETED` nếu chưa đủ điều kiện.
- Không chuyển từ `FAILED` sang `SUCCEEDED` bằng cách sửa attempt cũ; retry phải có attempt mới.
- Không cho một worker stage tự gán job `COMPLETED` khi có sink chưa xác nhận.
- Một event `COMMIT_SUCCEEDED` lặp lại không sinh hai lần publish cùng output version.
- Nếu output manifest không khớp số partition, coordinator từ chối hoàn tất.
- Khôi phục checkpoint dẫn tới cùng state khi replay theo một policy tương thích.

## 15. Tình huống thực hành: trạng thái qua pipeline thanh toán

Một hệ thống DATA_PROCESSING nhận tệp batch lịch sử và luồng sự kiện giao dịch mới. Các bước là:

~~~text
READ → NORMALIZE → VALIDATE → DEDUP → AGGREGATE_BY_CUSTOMER_DAY → WRITE_REPORT
~~~

Mỗi bản ghi có `eventId`, `customerId`, `currency`, `amount`, `eventTime`, `schemaVersion`. Có sự kiện bị phát lại và giao dịch hoàn tiền. Báo cáo yêu cầu tổng doanh thu theo khách hàng/ngày kinh doanh ở `Asia/Ho_Chi_Minh`; nguồn có thể đến muộn tới 10 phút.

**Yêu cầu thiết kế:**

1. Xác định keyed state cho `(customerId,currency,businessDate)`, bao gồm count/sum và cơ chế áp dụng correction/refund.
2. Xác định dedup state theo `eventId`, TTL/retention phù hợp thời gian replay, cách phát hiện conflict cùng ID.
3. Thiết kế `StageState` cho mỗi stage và partition với `input`, `output`, `rejected`, `attemptId`, `checkpointRef`.
4. Thiết kế `JobState` cho batch theo `jobId,runId,inputSnapshotId,outputManifestId` và quy tắc `COMPLETED`.
5. Giải thích trạng thái nào mất khi JVM crash và trạng thái nào phải phục hồi từ checkpoint/event log/DB.
6. Đặt chính sách event time, watermark, late event, window state TTL và cập nhật báo cáo đã công bố.
7. Thử crash sau khi ghi báo cáo nhưng trước commit offset, và crash sau khi lưu stage metadata nhưng trước khi ghi sink.
8. Đối soát số event đọc/unique/quarantine và tổng tiền trước/sau nhóm; tách tiền theo currency.
9. Thử thay đổi timezone từ UTC sang giờ Việt Nam và giải thích migration/backfill cần thiết.
10. Đề xuất metric/dashboard cho job health, stage latency, số active key, checkpoint age và lỗi commit.

**Gợi ý trả lời:**

- KeyState phải dùng khóa bao gồm currency và businessDate theo timezone cố định.
- Dedup phải xác định event identity, không bỏ thông điệp refund chỉ vì cùng `orderId`.
- Per-stage state phải gắn `attemptId`, `partitionId` và output ref để tránh attempt cũ ghi đè.
- Job hoàn tất khi mọi đầu ra bắt buộc đã commit và đối soát, không phải ngay khi `AGGREGATE` hết phần tử.
- Window state có thể cần correction/retraction cho late event; không được âm thầm bỏ khi đã vượt TTL.
- Chính sách retry/idempotency phải áp dụng từ source tới state và sink, không dừng ở Java `HashMap`.

### 15.1. Bài tập nhỏ với mã Java

Từ ví dụ `ThreeScopeStateExample`:

1. Thêm một bản ghi `e-4` của khách A, amount `2.50`: kiểm tra A có count 3, sum `17.50`; toàn bộ sum thành `25.00`.
2. Thêm bản sao `e-4` đúng payload: tổng không đổi, số duplicate tăng 1.
3. Thêm `e-4` nhưng amount `9.00`: hàm phải phát hiện conflict thay vì cộng.
4. Tạo `FakeSink` có thể thất bại ở lần ghi thứ hai; thử bảo đảm job không `COMPLETED` trước khi sink bền vững.
5. Thiết kế `RunMetadata` có `outputVersion`, `snapshotId` và checkpoint ID, rồi chứng minh retry có thể kiểm tra idempotency.

## 16. Checklist trước khi đưa processing state vào vận hành

- [ ] Đã phân biệt rõ trạng thái **theo key**, **theo stage/partition/attempt** và **theo job/run**.
- [ ] Mỗi phạm vi state có định danh, schema/version, chủ sở hữu và vòng đời rõ ràng.
- [ ] Khóa group/state được chuẩn hóa, có currency/window/tenant khi cần và kiểm soát collision.
- [ ] Cập nhật keyed state được bảo vệ khỏi duplicate, lost update và event đến muộn.
- [ ] Có chiến lược lưu bền vững, checkpoint/changelog/snapshot và restore cho từng state.
- [ ] Stage status có điều kiện `SUCCEEDED`, không chỉ là tính xong trong bộ nhớ.
- [ ] Stage phân tán có progress/manifest theo partition và lịch sử attempt.
- [ ] Job chỉ `COMPLETED` khi output và ngoại lệ bắt buộc đã commit, đối soát và công bố đúng version.
- [ ] Retry, rollback, crash recovery và idempotent sink đã có kịch bản kiểm thử.
- [ ] Với streaming, đã xác định event time, watermark, allowed lateness, TTL, backpressure và health.
- [ ] Có kế hoạch state schema migration, repartition và backfill khi đổi quy tắc.
- [ ] Đã kiểm chứng bất biến record count, sum/currency và điều kiện hoàn thành.
- [ ] Metric tránh cardinality quá cao, có dashboard per-key/per-stage/per-job và phân quyền truy vết.

**Kết luận:** Trạng thái theo khóa trả lời **“đang tích lũy gì cho thực thể hoặc cửa sổ này?”**; trạng thái theo công đoạn trả lời **“bước xử lý nào đã làm gì, ở partition và attempt nào?”**; trạng thái toàn bộ công việc trả lời **“lần chạy này đã hoàn tất và công bố an toàn hay chưa?”**. Trong DATA_PROCESSING, kết hợp đúng ba phạm vi state với Java Collections và Stream API, cơ chế dedup, checkpoint, xử lý window, idempotency và đối soát giúp pipeline batch, streaming và phân tán có thể phục hồi mà không đánh đổi tính đúng đắn dữ liệu.
