# Dọn tài nguyên và dữ liệu tạm sau khi hủy hoặc lỗi

## 1. Vì sao cleanup là một phần của tính đúng đắn dữ liệu?

Trong module **DATA_PROCESSING**, một pipeline đọc dữ liệu từ Java Collections, tệp, truy vấn hoặc nguồn sự kiện; rồi chuẩn hóa, lọc, biến đổi, gom nhóm, join, tổng hợp bằng Java Collections/Stream API, xử lý batch, streaming và phân tán. Ngoài dữ liệu nghiệp vụ, pipeline thường giữ **tài nguyên sống**: stream mở, file handles, JDBC connections, thread pool, network requests, bộ đệm, cache, keyed/window state, transaction và các tệp tạm để shuffle hoặc ghi output.

Khi một tác vụ **hoàn tất**, **thất bại**, **bị hủy**, **hết hạn** hoặc **mất quyền sở hữu do rebalance**, tài nguyên không còn cần dùng phải được đóng; dữ liệu tạm không còn hợp lệ phải được xử lý an toàn. Nếu thiếu cleanup, hệ thống có thể:

- Cạn file descriptors, connections hoặc threads; job sau lỗi không thể chạy tiếp.
- Để hàng đợi và direct buffers tiếp tục giữ RAM, gây GC pressure/OOM.
- Để tệp staging/shuffle/spill chất đầy ổ đĩa hoặc object storage.
- Giữ transaction/row locks quá lâu; những worker khác bị treo.
- Gửi request bên ngoài tiếp sau khi người dùng đã hủy hoặc lease đã hết.
- Công bố nhầm output chưa hoàn tất, hoặc xóa nhầm output đã commit.
- Làm retry/backfill nhân đôi dữ liệu vì không phân biệt attempt tạm với kết quả chính thức.
- Rò rỉ bản ghi nhạy cảm qua temp file, debug dump hay log chưa được bảo vệ.

**Cleanup đúng không đơn giản là “xóa mọi thứ trong finally”.** Cần xác định *ai sở hữu tài nguyên, trạng thái commit hiện tại, điều gì còn cần cho recovery và ai được phép xóa*. Đặc biệt, một output đã ghi bền vững có thể cần giữ lại để tránh mất dữ liệu, ngay cả khi worker bị hủy ngay sau đó.

### 1.1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **cancel**, **failure**, **timeout**, **shutdown**, **rebalance**, **rollback** và **recovery**.
2. Thiết kế lifecycle và phân quyền sở hữu cho stream, connection, executor, temp file, checkpoint, output và state.
3. Dùng Java 17 `try-with-resources`, `AutoCloseable`, `finally`, `Files.deleteIfExists` và interruption đúng cách.
4. Dọn kết quả tạm mà không xóa dữ liệu đã commit, kể cả khi fail/crash giữa staging và publish.
5. Rollback JDBC transaction; xử lý lỗi rollback/close mà không che lỗi gốc.
6. Thiết kế hủy có giới hạn thời gian với blocking I/O, async tasks, backpressure và bounded queues.
7. Xử lý stale worker, job attempts, file/object storage orphans, Kafka checkpoint, state TTL và shuffle cleanup trong hệ phân tán.
8. Đo, fault-inject và đối soát cleanup để bảo đảm không mất/nhân đôi dữ liệu sau retry.

## 2. Năm trạng thái kết thúc cần phân biệt

| Tình huống | Đặc điểm | Hành động cleanup phù hợp |
| --- | --- | --- |
| **SUCCESS** | Kết quả đã được xác nhận theo contract | Đóng resources; xóa staging *không được tham chiếu*, giữ committed output |
| **FAILED** | Parse, biến đổi, I/O hoặc sink có lỗi | Dừng phát tác dụng phụ mới; rollback phần chưa commit; giữ diagnostics và replay state cần thiết |
| **CANCELLED** | Người dùng/coordinator yêu cầu hủy | Phát tín hiệu cancellation, cho tác vụ hợp tác dừng, đóng resources, xử lý partial work theo policy |
| **TIMED_OUT** | Hết thời hạn chờ, trạng thái operation có thể chưa rõ | Cancel/interrupt best effort; đánh dấu `IN_DOUBT` nếu external commit không chắc; reconcile |
| **REVOKED/LOST_LEASE** | Worker mất quyền xử lý partition/key | Ngừng commit, fencing stale writer, bàn giao state/checkpoint và dọn tài nguyên thuộc attempt cũ |

Ngoài ra còn **process crash, node failure, kill -9, mất điện**: `finally`, shutdown hook và `close()` **có thể hoàn toàn không chạy**. Vì vậy cleanup không được chỉ dựa trên code của worker đang chết; cần recovery scanner/garbage collector độc lập theo lease, metadata và retention.

### 2.1. Hủy khác thất bại vì lỗi dữ liệu

- Một record sai schema có thể được chuyển quarantine và pipeline tiếp tục.
- Một request hủy do người vận hành phải dừng công việc đang chạy theo nguyên tắc có kiểm soát.
- Một retryable database timeout cần rollback/retry hoặc reconciliation; không nên xóa dấu vết của operation chỉ vì timeout.
- Một bug assertion hoặc checksum mismatch có thể yêu cầu giữ staging để điều tra, không cứ tự động xóa sạch.

**Không nhầm “đã nhận yêu cầu hủy” với “mọi task đã thực sự dừng”.** Async request có thể vẫn đang ở phía server, JVM thread có thể chưa phản hồi interruption và stale writer có thể tiếp tục chạy nếu không có fencing.

## 3. Lifecycle hai pha: ngừng hoạt động rồi mới thu hồi tài nguyên

Một kế hoạch cleanup có thể đi theo hai pha:

1. **Quiesce/stop admission:** không nhận thêm input; gửi cancellation token; ngừng lịch retry; giảm/khóa outstanding demand; pause source/fetch nếu được.
2. **Drain hoặc abort:** chờ hữu hạn để in-flight operations hoàn tất theo contract, hoặc yêu cầu abort; xác nhận trạng thái commit; sau đó đóng handle, giải phóng buffer và xử lý staging.

~~~mermaid
flowchart TD
    A["Task RUNNING"] --> B{"Finish / fail / cancel / revoke?"}
    B --> C["Stop intake + notify downstream"]
    C --> D{"Drain được trong deadline?"}
    D -->|Có| E["Finish/confirm in-flight durable effects"]
    D -->|Không| F["Abort/cancel best effort; mark uncertain"]
    E --> G["Record commit/checkpoint decision"]
    F --> G
    G --> H["Close owned handles + stop executors"]
    H --> I{"Staging đang được output commit tham chiếu?"}
    I -->|Có| J["Giữ committed artifacts"]
    I -->|Không, an toàn để xóa| K["Cleanup attempt-only staging"]
    J --> L["Report + reconcile metrics"]
    K --> L
~~~

Nếu `D` không thể trả lời do mất kết nối, không được tự chọn “chưa ghi” và gửi side effect mới. Hãy giữ trạng thái **UNKNOWN/IN_DOUBT** và dùng idempotency/reconciliation theo hợp đồng.

### 3.1. Drain và abort có trade-off

- **Graceful drain:** phù hợp việc cần hoàn tất các writes đã nhận, nhưng có thể kéo dài khi sink chậm.
- **Abort:** giải phóng nhanh, nhưng chỉ an toàn nếu có khả năng rollback hoặc replay/idempotency; request đã gửi tới provider có thể không hủy được.
- **Hard kill:** có thể cần khi worker không phản hồi, nhưng đòi cơ chế quét orphan và fencing ở nơi lưu bên ngoài.

Một timeout cần **deadline hữu hạn**, không chỉ `awaitTermination()` không giới hạn. Deadline có thể theo request, stage hoặc toàn job; cần tính cả thời gian flush, rollback và báo cáo trạng thái.

## 4. Bảng quyền sở hữu tài nguyên và dữ liệu tạm

| Tài nguyên | Ai tạo/sở hữu? | Đóng/dọn khi nào? | Rủi ro nếu làm sai |
| --- | --- | --- | --- |
| `InputStream`, `Reader`, `Files.lines` stream | Stage đọc nguồn | Sau stage hoặc cancel/fail | File handle không giải phóng |
| JDBC `Connection`, `Statement`, `ResultSet` | Transaction/stage tạo hoặc mượn | Đóng đúng scope; rollback khi chưa commit | Hết connection pool, khóa DB |
| HTTP response body/socket | Client task | Đọc/đóng body, cancel theo API | Hết connection, leak bộ đệm |
| Executor/thread/queue | Component tạo | Stop intake, drain/abort rồi shutdown | Zombie tasks, task mới chạy sau hủy |
| Temporary file/dir | Một job attempt có ID rõ | Khi không được tham chiếu và đã qua safety horizon | Xóa nhầm dữ liệu worker khác |
| Shuffle/spill files | Framework task/stage | Sau consume hoàn tất hoặc retry checkpoint an toàn | Thiếu input để replay, hoặc đầy disk |
| Keyed/window state | Operator/key-group và checkpoint | Theo watermark/TTL + recovery protocol | Mất correction/replay state |
| Checkpoint/savepoint | Engine/coordinator | Theo retention và restore horizon | Mất khả năng phục hồi |
| Published report/manifest | Output commit protocol | Giữ theo version/retention | Mất kết quả đã công bố |
| Outbox/inbox/dedup ledger | Transaction/side-effect service | Theo replay/idem horizon, không theo timeout task | Double charge/duplicate effects |
| Cache/temp dữ liệu nhạy cảm | Stage đã được phân quyền | Hết scope + security retention | Rò rỉ PII/secrets |

**Quy tắc sở hữu:** chỉ thành phần có quyền sở hữu một artifact mới được quyết định xóa, hoặc một garbage collector được ủy quyền qua manifest/lease hợp lệ. Không để worker xóa thư mục output chung, checkpoint chung hay cache mà worker khác còn dùng.

### 4.1. Resource ownership nên có tên trong code

Mỗi tài nguyên nên thuộc một scope rõ: **request**, **record**, **batch**, **partition task**, **worker**, **job** hoặc **cluster**. Không tự đóng một shared `DataSource` do ứng dụng cấp khi chỉ kết thúc một `Connection` của task. Ngược lại, nếu task tự tạo một `ExecutorService`, nó chịu trách nhiệm shutdown executor đó.

### 4.2. Tách ephemeral data và durable recovery data

`temp` có thể là:

- **Ephemeral scratch:** có thể bỏ khi task chết vì sẽ tái tính từ nguồn.
- **Staging output:** chỉ bỏ sau khi xác minh chưa được manifest/version tham chiếu.
- **Checkpoint snapshot:** dữ liệu phục hồi quan trọng, không được xóa trong cleanup task thông thường.
- **Outbox intent:** bằng chứng một tác dụng phụ cần được gửi/đối soát, không phải rác chỉ vì worker đã hủy.
- **Diagnostics/quarantine:** có retention và quyền truy cập riêng; không tự loại bỏ theo logic “task failed”.

Đặt tên và metadata khác nhau ngay từ đầu để garbage collector biết artifact nào cần giữ.

## 5. Java 17: try-with-resources và AutoCloseable

`try-with-resources` là cơ chế mặc định để đóng tài nguyên implement `AutoCloseable`/`Closeable`. Nó đóng tài nguyên đã mở thành công khi thoát scope do thành công hoặc exception, theo thứ tự ngược với thứ tự khai báo.

~~~java
import java.io.BufferedReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static long countNonBlank(Path source) throws Exception {
    try (BufferedReader reader =
            Files.newBufferedReader(
                source, StandardCharsets.UTF_8)) {

        return reader.lines()
            .filter(line -> !line.isBlank())
            .count();
    }
    // reader được close cả khi stream operation ném lỗi.
}
~~~

Đoạn trên là **phương thức minh họa**, không phải chương trình độc lập. `BufferedReader.lines()` tạo một Stream sử dụng reader; owner thực sự của handle trong ví dụ là `reader` được đóng bởi try-with-resources.

### 5.1. Streams giữ I/O cần được đóng

Java `Stream` từ collection thường không sở hữu I/O resource, nhưng `Files.lines` và `Files.walk` có thể mở file/directory handles:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

static long countLines(Path source) throws Exception {
    try (Stream<String> lines =
            Files.lines(source, StandardCharsets.UTF_8)) {
        return lines.filter(s -> !s.isBlank()).count();
    }
}
~~~

Không dùng `Files.lines(path).toList()` mà quên đóng stream; với input lớn, `toList()` còn **materialize toàn bộ nội dung** gây áp lực bộ nhớ. Stream pipeline có thể **lazy**, khiến lỗi I/O xuất hiện trong terminal operation và tài nguyên cần tồn tại tới khi stream được tiêu thụ.

### 5.2. Đóng stream không làm tác dụng phụ rollback

Một stream có:

~~~java
events.stream().forEach(event -> remoteApi.send(event));
~~~

không tự rollback các calls đã hoàn tất nếu `send` fail giữa chừng. `forEach` cũng không tạo checkpoint hoặc idempotency; `parallelStream()` còn khiến các side effects hoàn tất ngoài thứ tự. Dùng pure `map/filter/reduce` khi có thể; đưa external effects vào stage có commit, retry và cleanup contract riêng.

## 6. Không che lỗi gốc bằng lỗi cleanup

Giả sử xử lý file lỗi, rồi `close()` cũng lỗi. Nếu viết `finally { resource.close(); }` sơ suất, exception của cleanup có thể che mất exception ban đầu. Try-with-resources bảo tồn **primary exception** và đặt exception phát sinh khi đóng vào **suppressed exceptions**.

~~~java
try (AutoCloseable resource = openResource()) {
    process(resource);             // Có thể ném lỗi gốc.
} catch (Exception failure) {
    logFailure(failure);           // Bao gồm suppressed failures.
    for (Throwable suppressed : failure.getSuppressed()) {
        logFailure(suppressed);
    }
    throw failure;
}
~~~

Đây là pseudocode Java với `openResource`, `process` và `logFailure` giả định. Trên production không bỏ qua suppressed exceptions: cleanup failure có thể chỉ ra leak/rollback failure, dù lỗi gốc vẫn cần được giữ làm nguyên nhân chính.

### 6.1. Cleanup nên idempotent, best-effort nhưng có báo cáo

- Gọi `close()` lần hai có an toàn hay không tùy API; tài nguyên custom nên định nghĩa semantics rõ.
- `Files.deleteIfExists` tránh lỗi khi file đã biến mất, nhưng không chứng minh file là **đúng file được phép xóa**.
- Nếu một resource không đóng được, đừng âm thầm coi toàn bộ cleanup thành công; ghi metric và thêm suppressed lỗi khi có thể.
- Nếu lỗi rollback làm transaction còn không chắc trạng thái, đánh dấu effect/connection **IN_DOUBT**, không tự tuyên bố abort đã thành công.
- Trong quá trình xử lý exception, tránh thực hiện thêm side effects non-idempotent như gửi email cảnh báo không có dedup.

### 6.2. Không bắt Throwable rồi tiếp tục một cách mù quáng

`OutOfMemoryError`, `ThreadDeath` và các lỗi nghiêm trọng không nên được xử lý như validation error bình thường. Một khối `catch(Throwable t)` nuốt mọi thứ và chạy tiếp có thể làm state/sink không nhất quán. Chọn phạm vi exceptions theo API, thực hiện cleanup đơn giản và để supervisor quyết định restart khi cần.

## 7. Cancellation token và Thread.interrupt trong Java

`Thread.interrupt()` thường là **yêu cầu hợp tác dừng**, không phải kill thread cưỡng bức. Một blocking operation có thể phản hồi bằng `InterruptedException`; một số I/O có cơ chế cancel riêng; một task đang chạy CPU cần tự kiểm tra cancellation flag.

### 7.1. Loop xử lý hữu hạn và điểm kiểm tra

~~~java
import java.util.List;

static void processAll(List<String> records)
        throws InterruptedException {
    for (String record : records) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException(
                "Cancelled before next record");
        }
        // Gọi xử lý một record theo transaction contract.
        processOne(record);
    }
}
~~~

`processOne` là phương thức ứng dụng giả định. Nếu một record vừa phát request bất đồng bộ và bị interrupt, không được suy request bên ngoài cũng đã hủy. Phải lưu intent và resolve trạng thái effect.

### 7.2. Xử lý InterruptedException đúng

~~~java
try {
    queue.take();          // BlockingQueue có thể bị interrupt.
} catch (InterruptedException cancelled) {
    Thread.currentThread().interrupt(); // Khôi phục cờ interrupt.
    // Ngừng nhận thêm; để cấp trên cleanup/rollback.
    return;
}
~~~

Đoạn dùng `queue` giả định có trong scope. `InterruptedException` thường xóa cờ interrupt khi ném; **khôi phục** cờ nếu method không truyền exception lên caller. Không bắt rồi `continue` loop vô hạn vì có thể khiến worker không thể dừng.

Nếu method cho phép `throws InterruptedException`, có thể **truyền tiếp** thay vì khôi phục cờ thủ công tại chính tầng đó.

### 7.3. CompletableFuture.cancel không là rollback

`CompletableFuture.cancel(true)` đánh dấu future bị hủy, nhưng không có nghĩa underlying HTTP request hoặc task đã bị interrupt/cancel vật lý theo mong muốn; hành vi phụ thuộc implementation. Với side effect, cancellation là **ngưng orchestration**, còn trạng thái của request gửi đi phải được xác minh bằng API/idempotency.

### 7.4. Cancellation có thể đến từ nhiều nguồn

- Người dùng hủy job.
- Coordinator ngắt vì deadline.
- Container shutdown hoặc deployment rollout.
- Kafka partition revocation/rebalance.
- Parent task fail khiến các child tasks không còn hợp lệ.
- Circuit breaker/throttling yêu cầu dừng tạm hoặc abort.

Tất cả nên đi qua lifecycle thống nhất, nhưng **reason codes** khác nhau để metric và chính sách retry không lẫn: `USER_CANCELLED`, `DEADLINE_EXCEEDED`, `OWNER_REVOKED`, `PROCESS_FAILED`, `RESOURCE_EXHAUSTED`.

## 8. Hủy executor, queue và những task còn đang chạy

Một `ExecutorService` do component tạo phải được shutdown theo lifecycle. `shutdown()` ngừng nhận task mới nhưng cho task đã submit tiếp tục; `shutdownNow()` cố interrupt active tasks và trả danh sách tasks chưa chạy, **không đảm bảo** active tasks đã dừng hoặc external side effects đã rollback.

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

static void stopOwnedExecutor(ExecutorService executor) {
    executor.shutdown();
    boolean interrupted = false;
    try {
        if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
            executor.shutdownNow();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                // Báo supervisor: tasks có thể vẫn đang chạy.
                System.err.println("Executor did not terminate");
            }
        }
    } catch (InterruptedException ex) {
        interrupted = true;
        executor.shutdownNow();
    } finally {
        if (interrupted) {
            Thread.currentThread().interrupt();
        }
    }
}
~~~

Không sử dụng `shutdownNow()` như bằng chứng “mọi thao tác đã được hủy”. Hãy đặt **request timeout**, **connection timeout**, retry budget, cancellation token, **fencing** và trạng thái pending operations để có thể reconcile.

### 8.1. Đừng làm mất work trong bounded queue

Nếu thread producer đã commit source offset sau khi đưa event vào queue RAM, sau đó cancel khiến worker bỏ queue, dữ liệu có thể mất. Nếu cần at-least-once, source checkpoint phải gắn với **durable downstream effect/side output**, hoặc queue phải durable và có progress protocol.

Trong một pipeline có backpressure, khi hủy cần:

1. Dừng phát demand/đọc thêm nguồn.
2. Chọn drain hay abort cho các records đã nhận.
3. Giải quyết trạng thái các writes đang inflight.
4. Release permits/buffers đúng một lần.
5. Commit source progress **chỉ tới vị trí liên tiếp an toàn** theo partition.
6. Đảm bảo những records chưa commit có thể replay.

### 8.2. Zombie worker sau cancel

Nếu một worker bị ngắt nhưng request DB cũ vẫn chạy, nó có thể ghi kết quả sau khi worker mới restore checkpoint. Với stateful distributed processing cần **owner generation/fencing token** hoặc conditional version update để tránh stale write; việc xóa object của worker cũ không ngăn request đã gửi thực thi ở server.

## 9. Batch phân tán: attempt, retry và final manifest

Một batch phân tán có thể chia đầu vào thành ba logical partitions. Nếu một attempt lỗi, coordinator có thể chạy lại đúng partition đó:

~~~text
run-42:
  p0 attempt-1 -> COMMITTED
  p1 attempt-1 -> FAILED after partial output
  p1 attempt-2 -> COMMITTED
  p2 attempt-1 -> COMMITTED
~~~

Final output **không được** chứa nửa file của p1 attempt-1 hoặc ghép hai attempts như hai logical partitions riêng. Ví dụ manifest:

~~~json
{
  "runId": "run-42",
  "inputSnapshotId": "payments-s42",
  "partitionPlanVersion": "hash-v3",
  "outputVersion": 1,
  "files": [
    {"partitionId": 0, "attemptId": 1, "path": "p0/a1/file"},
    {"partitionId": 1, "attemptId": 2, "path": "p1/a2/file"},
    {"partitionId": 2, "attemptId": 1, "path": "p2/a1/file"}
  ]
}
~~~

### 9.1. Commit/cleanup theo danh tính logic

1. Mỗi attempt ghi vào staging namespace của riêng mình.
2. Output được seal với checksum, row count, input snapshot ID và plan version.
3. Coordinator chọn đúng **một winner** cho mỗi logical partition.
4. Chỉ publish manifest nếu đủ các partitions bắt buộc và đối soát đạt.
5. Attempts không thắng trở thành `ORPHAN_CANDIDATE`, chưa tự động được xóa ngay.
6. GC xóa khi không còn manifest/checkpoint tham chiếu và đã qua recovery horizon.

Một task báo timeout **sau khi output commit** có thể không biết kết quả đã publish. Trước khi xóa phải tra commit marker/version, không chỉ dựa vào exception.

### 9.2. Giữ source snapshot cho replay

Nếu input file hoặc DB snapshot bị thay đổi giữa attempt-1 và attempt-2, cùng checkpoint có thể cho output khác. Cần cố định source version/checksum/ranges. Khi chia CSV, phải tránh cắt giữa record có quoted newline hoặc UTF-8 multibyte; byte boundaries ngẫu nhiên không tự là ranh giới record.

### 9.3. Intermediate dùng lại trong downstream retry

External sort spill, shuffle runs hoặc cached joins có thể còn được downstream cần sau khi producer task xong. Nếu downstream failed và retry, xóa intermediate ngay khi producer thoát có thể làm mất khả năng replay. Cleanup phải dựa trên **dependency DAG, stage completion và recompute guarantee**, không chỉ hậu tố `.tmp`.

### 9.4. Version đã publish được giữ theo report retention

Ngay cả khi worker p1 attempt-2 đã shutdown, file p1/a2 vẫn phải tồn tại khi final manifest còn tham chiếu. Xóa output version cũ là hoạt động retention/version management riêng, không phải cleanup tức thời của một task.

## 10. Streaming: source offsets, state và hủy hợp tác

Streaming pipeline có thể đọc Kafka, dedup theo eventId, cập nhật keyed/window state, ghi sink, rồi checkpoint nguồn.

~~~text
Kafka input
  -> validate / normalize
  -> dedup / keyed window aggregate
  -> sink durable commit
  -> source offset + state checkpoint
~~~

### 10.1. Enqueue trong RAM không phải durable progress

Nếu consumer đọc offsets 100, 101, 102, đưa vào queue RAM, commit source offset 102 và bị cancel, queue mất mà records chưa sink commit có thể bị bỏ qua sau restart. Hệ cần:

- Stop intake trước khi drain/abort.
- Theo dõi những effects đã commit và những records còn pending.
- Commit tiến độ nguồn theo **vị trí liên tiếp an toàn** của từng source partition.
- Replay những records chưa được xác nhận bền vững.
- Dùng idempotency chống ghi trùng nếu sink commit trước checkpoint.

### 10.2. Offset hoàn tất ngoài thứ tự

~~~text
offset 100 -> sink COMMITTED
offset 101 -> sink PENDING
offset 102 -> sink COMMITTED
~~~

Không checkpoint như thể 101 cũng xong chỉ vì 102 đã hoàn tất. Với xử lý song song, cần contiguous committed frontier theo partition, không dùng max completed offset toàn task.

### 10.3. Keyed state thuộc logical task, không thuộc JVM suốt đời

Keyed/window state, dedup state và timers cần sống qua rebalance/restoration theo checkpoint policy. Worker bị hủy không có quyền xóa shared checkpoint/changelog hoặc state sẽ được worker khác restore. TTL phải dựa trên event-time watermark, grace và replay/correction horizon theo business contract.

### 10.4. Late event và side output

Khi window đóng theo watermark, aggregate state có thể được giải phóng theo policy; nhưng audit, too-late side output hoặc correction ledger có thể cần giữ lâu hơn. Nếu xóa dedup ledger trước replay horizon, bản ghi trễ được phát lại có thể tạo side effect trùng.

### 10.5. Kafka pause và backlog

Consumer pause/revoke không làm producer dừng ghi vào broker. Cần theo dõi consumer lag và retention headroom; khi rebalance, worker cũ ngừng commit partition đã bị thu hồi, đóng handles thuộc scope và để new owner restore state. Async callbacks của old owner cần fencing/conditional version guard.

## 11. Shuffle, sort spill và caches trong hệ phân tán

Các bước grouping, join, sorting và partitioning có thể ghi intermediate data ra đĩa hoặc object store.

| Artifact | Khi tạo | Điều kiện cleanup |
| --- | --- | --- |
| Shuffle output | Sau map/repartition | Consumer đã hoàn tất hoặc có đường recompute bảo đảm |
| External sort spill | Khi RAM không đủ | Merge/commit hoàn tất, không còn retry reference |
| Broadcast dimension | Cache reference snapshot tại workers | Không còn task tham chiếu và hết retention của snapshot |
| Keyed-state checkpoint | Engine snapshot | Theo chính sách restore/savepoint |
| Network buffers | Inflight exchange | Transport đã dừng/đóng hợp lệ |
| Partition mapping manifest | Khi chia key/range | Không còn attempt/checkpoint cần plan này |
| Quarantine/late data | Khi lỗi dữ liệu hoặc quá cutoff | Theo audit và repair SLA |

### 11.1. Producer kết thúc chưa chắc shuffle được phép xóa

Downstream task có thể thất bại sau khi chỉ đọc nửa shuffle output, rồi retry. Nếu producer xóa intermediate ngay khi bản thân đã thành công, downstream không còn dữ liệu cần dùng. Hệ có thể giữ shuffle tới khi whole-stage completion hoặc recompute upstream; phải có hợp đồng rõ.

### 11.2. State skew và disk pressure

Một hot key hoặc join có fanout lớn có thể tạo rất nhiều spill files. Không dùng cleanup ngẫu nhiên đối với files đang được stage sử dụng chỉ để giải phóng disk; cần quota, backpressure, partitioning/salting phù hợp, kiểm soát fanout và metric.

### 11.3. Khi worker chết trên một node

Local scratch của worker cũ có thể mất hoặc bị orphan trên node đó; shared storage còn có thể được new owner dùng. Coordinator cần quyết định **reuse, recompute hoặc GC** theo references/leases. Không xóa shared artifact chỉ vì hostname của owner cũ không còn hoạt động.

## 12. JDBC: rollback và trả tài nguyên về pool

Một batch có thể mở transaction, ghi nhiều rows rồi fail ở giữa. Cleanup phải xử lý **transaction** và **handles** riêng. Gọi `Connection.close()` là cần thiết, nhưng không thay thế quyết định commit/rollback có chủ đích.

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.List;
import javax.sql.DataSource;

// Minh họa: nguồn đã validate trước khi vào stage.
record Payment(String id, String account, long cents) {}

static void persist(
        DataSource source, List<Payment> rows) throws Exception {

    try (Connection connection = source.getConnection()) {
        connection.setAutoCommit(false);
        try {
            try (PreparedStatement insert =
                    connection.prepareStatement(
                        "INSERT INTO payment_ledger " +
                        "(event_id, account, cents) VALUES (?, ?, ?)")) {
                for (Payment p : rows) {
                    insert.setString(1, p.id());
                    insert.setString(2, p.account());
                    insert.setLong(3, p.cents());
                    insert.executeUpdate();
                }
            }
            connection.commit();
        } catch (Exception failure) {
            try {
                connection.rollback();
            } catch (SQLException rollbackFailure) {
                failure.addSuppressed(rollbackFailure);
            }
            throw failure;
        }
    }
}
~~~

Đây là đoạn minh họa transaction boundary, không phải một chương trình độc lập. Bảng ledger phải có schema và unique constraints, input cần validation và xử lý duplicate đúng nghiệp vụ. Không tự suy rằng code này đạt exactly-once khi replay.

### 12.1. Commit mơ hồ

Nếu `connection.commit()` báo timeout do mất phản hồi, DB **có thể đã commit** ở server. Thử `rollback()` không chứng minh commit trước đó được đảo ngược. Hãy tra cứu theo event/effect ID hoặc transaction marker; giữ trạng thái `IN_DOUBT` nếu chưa xác minh. Không tự gửi side effect mới với ID mới để “retry cho chắc”.

### 12.2. Rollback DB không thu hồi tác dụng phụ ngoài transaction

~~~text
BEGIN DB TRANSACTION
  -> UPDATE account balance
  -> HTTP sendEmail() SUCCESS
  -> DB ROLLBACK
~~~

Email vẫn có thể đã gửi dù DB rollback. Với external effects, dùng transactional outbox, idempotent endpoint hoặc reconciliation theo hợp đồng. Không gọi non-transactional API trong DB transaction rồi kỳ vọng rollback xóa được tác động bên ngoài.

### 12.3. Connection, Statement, ResultSet và timeout

- Đóng từng handle đúng scope; trả connection về pool, không đóng toàn bộ shared DataSource khi chỉ hủy một task.
- Không giữ transaction mở trong suốt backoff/sleep dài; nó giữ lock và ảnh hưởng worker khác.
- Một số driver cho phép `Statement.cancel()` hoặc query timeout, nhưng khả năng hủy I/O phụ thuộc driver/server; xác minh transaction outcome.
- Connection đã hỏng không được tự coi là sẵn sàng cho request mới; connection pool cần xử lý according to contract.
- Dù source checkpoint chưa commit, external DB transaction có thể đã commit; dùng idempotency để retry an toàn.

## 13. Tệp tạm: staging trước, publish sau

Một output batch nên phân biệt:

1. **Staging file** của một attempt chưa được người dùng xem.
2. **Immutable attempt output** sau khi ghi/kiểm tra đầy đủ.
3. **Final manifest** xác nhận những attempt nào được chọn cho mỗi logical partition.
4. **Current pointer/version** mà consumer sử dụng.

~~~mermaid
flowchart TD
    A["Input snapshot + task attempt"] --> B["Write attempt-scoped staging"]
    B --> C{"All rows written and validated?"}
    C -->|Không| D["Close + mark aborted"]
    C -->|Có| E["Seal immutable attempt output"]
    E --> F{"Commit manifest selected this attempt?"}
    F -->|Có| G["Publish versioned manifest"]
    F -->|Không| H["Orphan candidate"]
    D --> I["Safe cleanup only owned artifacts"]
    H --> I
    G --> J["Keep published outputs"]
~~~

Đóng writer chỉ hoàn tất việc ghi theo API, **không tự chứng minh output đã được publish**. Atomic rename cũng không đương nhiên đảm bảo durability sau mất điện; có thể phải fsync file/thư mục hoặc dùng commit protocol của object store.

### 13.1. Java 17: staging và cleanup khi lỗi

Ví dụ chạy độc lập, ghi CSV-like lines vào một attempt-specific target trong thư mục do chương trình quản lý. Nếu filesystem không hỗ trợ atomic move thì fail thay vì tự coi non-atomic fallback là an toàn.

~~~java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.List;
import java.util.Objects;

public class TempReportExample {

    static Path stageAttempt(
            Path attemptTarget, List<String> lines)
            throws Exception {

        Objects.requireNonNull(attemptTarget);
        Objects.requireNonNull(lines);
        Path parent = Objects.requireNonNull(
            attemptTarget.getParent(), "target parent");

        if (!Files.isDirectory(parent)) {
            throw new IOException("Missing staging directory");
        }
        if (Files.exists(attemptTarget)) {
            throw new IOException("Attempt path already exists");
        }

        Path temp =
            Files.createTempFile(parent, ".stage-", ".tmp");

        try {
            try (BufferedWriter writer =
                    Files.newBufferedWriter(
                        temp, StandardCharsets.UTF_8)) {
                for (String line : lines) {
                    if (Thread.currentThread().isInterrupted()) {
                        throw new InterruptedException(
                            "Cancelled during staging");
                    }
                    writer.write(
                        Objects.requireNonNull(line));
                    writer.newLine();
                }
            }

            Files.move(
                temp, attemptTarget,
                StandardCopyOption.ATOMIC_MOVE);

            // Chưa publish manifest/current pointer.
            return attemptTarget;

        } catch (Exception failure) {
            try {
                Files.deleteIfExists(temp);
            } catch (IOException cleanupFailure) {
                failure.addSuppressed(cleanupFailure);
            }
            throw failure;
        }
    }

    public static void main(String[] args)
            throws Exception {

        Path directory =
            Files.createTempDirectory("dp-demo-");
        Path target = directory.resolve(
            "run42-p0-attempt1.csv");

        try {
            Path staged = stageAttempt(
                target,
                List.of("eventId,amount",
                        "e1,10.00", "e2,5.00"));
            System.out.println(Files.readString(staged));
        } finally {
            // Chỉ dọn artifacts do demo tạo, chưa publish.
            Files.deleteIfExists(target);
            Files.deleteIfExists(directory);
        }
    }
}
~~~

### 13.2. Giới hạn của ví dụ

- `attemptTarget` phải độc quyền với attempt; không cho nhiều workers ghi cùng target.
- `Files.exists` trước `Files.move` **không phải atomic uniqueness guard**. Với `ATOMIC_MOVE`, hành vi khi target đã tồn tại phụ thuộc implementation; production cần namespace/ownership độc lập hoặc conditional commit đúng nghĩa.
- Nếu atomic move không được hỗ trợ, mã ném lỗi và xóa temp; không hứa có atomic publication trên mọi file system/object store.
- Mã không thực hiện fsync, không chứng minh durability khi mất điện; output chỉ được publish ở bước manifest riêng.
- Trong `main`, output được xóa vì chương trình sở hữu toàn bộ thư mục demo và chưa publish. Worker production **không** được xóa artifact đã được manifest đang hiệu lực tham chiếu.
- Khi JVM bị kill, catch/finally có thể không chạy và staging có thể thành orphan, đòi cleanup bên ngoài.
- Đây chỉ là các lines minh họa, không phải một CSV encoder tổng quát có xử lý quote/embedded newline.

### 13.3. Tác dụng phụ đã commit không phải “dữ liệu tạm”

Nếu source checkpoint chưa commit nhưng output report đã publish, replay cần được bảo vệ bằng idempotent output/versioning. Không xóa kết quả đã commit để “dọn rác” rồi kỳ vọng mọi lần retry luôn tạo lại được chính xác dữ liệu cũ.

## 14. Kiểm tra an toàn trước khi xóa temp data

Một cleanup job chỉ được xóa artifact khi đã có đủ bằng chứng:

- Artifact thuộc đúng **run/attempt/owner generation** hoặc nằm trong phạm vi GC được ủy quyền.
- Không có manifest/checkpoint/state snapshot còn hiệu lực nào tham chiếu artifact.
- Không có lease hợp lệ đang ghi/đọc; writer cũ đã bị fencing nếu cần.
- Đã qua grace/retention dành cho recovery, audit và debugging.
- Đường dẫn được validate trong root được phép; không đi qua symlink hoặc path traversal ngoài dự kiến.
- Hành động xóa có reason, version, kết quả và retry metric.
- Nếu xóa không thành công, có backoff và `CLEANUP_PENDING` thay vì báo thành công giả.
- Việc phân loại orphan không chỉ dựa trên một lần listing thư mục trong lúc writers khác đang chạy.

### 14.1. Không xóa shared root trong finally

Sai về sở hữu:

~~~java
finally {
    deleteRecursively(sharedOutputRoot);
}
~~~

Đây là đoạn mã giả định, không phải hàm nên viết. Một worker lỗi có thể xóa output đã publish hoặc temp của worker khác. Tạo **attempt-scoped staging path**; chỉ xóa artifact xác nhận chưa được tham chiếu. Dọn shared root bằng garbage collector có metadata/retention rõ.

### 14.2. Đường dẫn đến từ event không đủ đáng tin

Không cho `tenantId` hoặc đường dẫn do event cung cấp trực tiếp quyết định root cần xóa. `Path.normalize()` chỉ chuẩn hóa cú pháp, không tự chống symlink race. Với local filesystem, dùng root được cấu hình tin cậy, validation/real path phù hợp, không follow symbolic links ngoài ý muốn, phân quyền tối thiểu và kiểm tra trước khi xóa.

### 14.3. Xóa file không đồng nghĩa xóa khỏi mọi bản sao

File tạm nhạy cảm có thể tồn tại trong OS cache, snapshot, backup hoặc object-store versions. Phải tuân thủ retention, encryption, ACL và data deletion policy của hạ tầng. Không lưu token/secrets, PII thô trong tên file, metric labels hay error logs.

### 14.4. Xóa idempotent và tiếp tục được sau crash

`Files.deleteIfExists` giúp retry khi file đã biến mất nhưng không chứng minh đang xóa đúng file. Với nhiều objects, lưu cleanup journal chứa `artifactId`, `ownerGeneration`, `retentionDeadline`, `deletionAttempts`, `result` để tiếp tục từ lần lỗi, đồng thời ghi metric orphan age/bytes.

## 15. Rebalance, stale worker và fencing

Một race trong xử lý phân tán:

~~~text
t0  Worker-A sở hữu partition P, state revision=7
t1  Lease A hết hạn, coordinator chuyển P sang B
t2  B restore checkpoint và ghi revision=8
t3  A hồi phục sau pause dài, thử ghi revision=7
~~~

Một request của A có thể còn thực thi ở external server dù A đã bị hủy. Nếu sink ghi vô điều kiện, revision 7 có thể ghi đè revision 8.

### 15.1. Các biện pháp bảo vệ không thay thế nhau

| Biện pháp | Bảo vệ | Không tự bảo vệ |
| --- | --- | --- |
| Cancellation token | Worker hợp tác dừng | Request đã tới server |
| Executor shutdown | Ngừng nhận task và thử ngắt active tasks | Remote commit/IO không phản hồi |
| Lease/generation | Xác định owner hiện hành | Sink không kiểm owner generation |
| Fencing token | Sink chặn stale owner | Bug logic của owner mới |
| Revision guard | Không ghi đè state mới bằng revision cũ | Duplicate effect khác revision |
| Idempotency ledger | Không lặp cùng logical side effect | Tính đúng business policy |
| Checkpoint | Restore state và source progress | External effect không tham gia protocol |

Fencing/version guard cần được **kiểm tra nguyên tử tại sink**, không chỉ ở RAM của worker.

### 15.2. Handoff tham khảo

1. Đánh dấu old owner `REVOKED`, ngừng nhận input mới.
2. Xác định safe source frontier và in-flight effect statuses.
3. Coordinator tăng generation, sink từ chối stale writes.
4. Snapshot/restore state, timers và dedup metadata theo framework.
5. New owner resume từ source checkpoint; idempotency ngăn replay double apply.
6. Old owner đóng handles và dọn local scratch **chỉ khi disposable**.
7. Reconcile output versions, counts, offsets và cleanup artifacts.

Hard kill old owner không thay thế fencing. Một request đã gửi trước khi kill vẫn có thể hoàn tất ở bên ngoài sau khi new owner tiếp tục.

## 16. Timeout, retry và external effect chưa rõ trạng thái

Timeout có thể xảy ra **sau khi** database/payment API đã commit. Kết luận “timeout nghĩa là chưa ghi” là sai; xóa operation intent rồi retry với ID mới có thể gây double effect.

~~~text
Worker                             Provider
  | ---- charge(effectId=K) ------> |
  |                                 | COMMIT charge
  | <------ ACK lost / timeout -----X
  |
  | STATUS = IN_DOUBT
~~~

### 16.1. Quy trình sau timeout

1. Duy trì effect ID, source reference và request fingerprint ổn định.
2. Khi timeout, truy vấn trạng thái theo effect ID hoặc transaction reference nếu provider hỗ trợ.
3. Nếu committed và payload khớp, ghi `CONFIRMED`.
4. Nếu chưa committed và API đảm bảo retry idempotent, dùng **cùng ID** và backoff/jitter.
5. Nếu chưa thể xác minh, giữ `IN_DOUBT` cùng owner/SLA để reconciliation.
6. Không checkpoint source như thể business effect bắt buộc đã hoàn thành.
7. Chỉ cleanup intent/outbox/ledger khi qua replay/retention/audit policy.

### 16.2. Email/SMS không tự rollback

Sau khi gửi email thành công nhưng ACK mất, cancel không thu hồi email. Nếu provider không hỗ trợ idempotency/status query, phải công bố trade-off: có thể trùng hoặc có thể mất; hoặc chọn provider/giao thức phù hợp. Không hứa exactly-once notification chỉ vì task đã checkpoint hoặc chạy finally.

### 16.3. Tránh retry storm

Hàng nghìn tasks cùng timeout rồi retry tức thì có thể khiến sink quá tải hơn. Cần bounded retry queue, retry budget, exponential backoff với jitter và phân biệt lỗi transient với poisoned record. Cleanup nên tiếp tục được sau lỗi, nhưng không tạo thêm một vòng overload.

## 17. Garbage collector cho orphan artifacts sau crash

Khi process bị kill hoặc mất điện, Java `finally` có thể không chạy. Một orphan garbage collector độc lập cần phân biệt artifacts đã publish với staging còn sót.

### 17.1. Vòng đời artifact

~~~text
WRITING -> SEALED -> COMMITTED -> RETAINED
   |         |
   v         v
ABORTED   ORPHAN_CANDIDATE
    \       /
   CLEANUP_PENDING -> DELETED
~~~

`ORPHAN_CANDIDATE` chỉ là ứng viên, không tự là bằng chứng được xóa. Artifact có thể vẫn thuộc job pause hợp lệ, checkpoint cũ được giữ để rollback hoặc output đang chờ manifest publish.

### 17.2. Metadata minh họa

~~~json
{
  "artifactId": "run42-p1-a1-stage03",
  "runId": "run-42",
  "partitionId": 1,
  "attemptId": 1,
  "ownerGeneration": 7,
  "state": "ORPHAN_CANDIDATE",
  "createdAt": "2026-11-29T09:00:00Z",
  "retentionDeadline": "2026-11-30T09:00:00Z",
  "referencedByActiveManifest": false
}
~~~

Field `referencedByActiveManifest=false` trong một object không có giao thức đồng bộ có thể stale. GC phải dùng nguồn metadata/manifest đáng tin và conditional delete/version guard nếu storage hỗ trợ.

### 17.3. Thuật toán GC theo bằng chứng

~~~text
for each cleanup_candidate:
    verify approved staging root / run / owner
    verify old writer lease expired and generation fenced
    verify no active manifest or checkpoint reference
    verify recovery/audit/rollback retention passed
    acquire cleanup lease if supported
    delete with version guard when supported
    record success or retryable failure
~~~

Không dựa duy nhất vào một lần list object store trong môi trường có concurrent writers. Nếu xóa lỗi, lưu `CLEANUP_PENDING`, backlog và số lần thử để tiếp tục an toàn.

### 17.4. Không để GC xóa dữ liệu phục vụ rollback

Report version 2 đang hiện hành có thể cần version 1 để rollback; checkpoint cũ có thể vẫn được supervisor chọn khi triển khai lỗi. Retention phải nêu số versions, thời hạn và luật dọn. Không áp dụng một quy tắc tuổi file duy nhất cho staging, checkpoint, ledger và published reports.

### 17.5. GC không được tự “sửa” business effect

GC không tự ý xóa payment ledger, bỏ quarantine backlog, xác nhận source offset hay hoàn tiền chỉ để job sạch. Những hành động này thuộc workflow nghiệp vụ/reconciliation có kiểm toán và phân quyền.

## 18. Cleanup và bảo vệ dữ liệu nhạy cảm

Một staging file có thể chứa raw payment event, ID người dùng, mã truy cập hoặc dữ liệu cá nhân. Việc dọn phải phù hợp chính sách bảo mật:

- Giới hạn quyền truy cập filesystem/object store theo attempt và GC.
- Mã hóa các spill/shuffle/temp objects khi môi trường yêu cầu.
- Không đưa secrets hoặc PII vào tên file, metric labels và error logs.
- Đặt retention đủ ngắn nhưng không phá recovery/audit horizon.
- Định nghĩa quyền truy cập và vòng đời cho quarantine/diagnostic snapshots.
- Xem xét backup, cache, object versions và snapshots; xóa một local file không đương nhiên xóa mọi bản sao.
- Dùng deletion lifecycle có bằng chứng nếu có yêu cầu tuân thủ, không tự xác nhận “đã xóa an toàn” chỉ từ `deleteIfExists`.

### 18.1. Giữ diagnostics tối thiểu

Nếu cleanup xóa toàn bộ stack trace, effect ID, checksums, checkpoint references và metadata, sẽ không thể truy nguyên sự cố. Nên lưu **diagnostic metadata tối thiểu, có phân quyền và retention**; không giữ raw sensitive payload khi không cần thiết.

### 18.2. Kết hợp privacy và correctness

Nếu nguồn sắp hết retention, chưa có output bền vững và dữ liệu replay tạm bị xóa, hệ có thể mất dữ liệu. Cần cân bằng source retention, encryption, access control và recovery horizon; không chỉ tối ưu storage hoặc xóa nhanh.

## 19. Quan sát cleanup và đối soát tính đúng

Một lệnh gọi `close()` hoặc `deleteIfExists()` không đủ để kết luận cleanup thành công. Cần đo **trạng thái cuối** và quan sát những tác động còn tồn tại.

| Metric | Ý nghĩa | Tín hiệu nguy cơ |
| --- | --- | --- |
| `active_file_handles` | Số handles đang mở | Tăng qua nhiều lần retry/cancel |
| `jdbc_connections_in_use` | Connections đang mượn | Pool không hồi phục sau lỗi |
| `active_worker_threads` | Threads/async tasks còn chạy | Zombie tasks sau shutdown |
| `pending_inflight_writes` | Side effects đang xử lý | Commit không chắc sau cancel |
| `executor_queue_depth` | Công việc chờ trong RAM | Queue không drain sau cancel |
| `temp_files_count` và `temp_bytes` | Số lượng/kích thước scratch | Storage tăng sau nhiều runs |
| `orphan_candidates_count` | Artifacts có thể GC | Backlog tăng theo ngày |
| `cleanup_pending_count` | Xóa thất bại chờ retry | Permission, I/O, references sai |
| `cleanup_duration_p95/p99` | Thời gian cleanup | Graceful shutdown vượt deadline |
| `cleanup_failures_total` | Lỗi đóng/xóa/rollback | Lỗi bị nuốt hoặc không phục hồi |
| `owner_generation_conflicts` | Stale writer bị chặn | Rebalance/race quá thường xuyên |
| `checkpoint_age_seconds` | Tuổi checkpoint bền vững | Recovery point lỗi thời |
| `source_uncommitted_records` | Events chưa sink/side output commit | Nguy cơ mất nếu source retention hết |
| `duplicate_effects_suppressed` | Replay bị idempotency chặn | Retry sau crash có xảy ra |
| `output_manifest_conflicts` | Cùng logical part/version khác nội dung | Hai attempts cùng publish |
| `quarantine_backlog` | Dữ liệu lỗi chưa giải quyết | Cleanup không được xóa evidence |
| `reconciliation_mismatch` | Chênh input với output authoritative | Có mất/trùng business effects |

Đếm **logical events** tách khỏi **delivery attempts**. Một event replay ba lần có thể làm attempts tăng ba nhưng không được tăng số business effects lên ba. Không dùng user ID hoặc event ID thô làm label metric cardinality cao; tra chi tiết qua audit có phân quyền.

### 19.1. Bất biến dữ liệu nhận/commit/chờ xử lý

Ví dụ một snapshot có 7 source occurrences:

| Occurrence | Event ID | Amount USD | Outcome khi đo |
| --- | --- | ---: | --- |
| 1 | e1 | 10.00 | COMMITTED |
| 2 | e2 | 5.00 | COMMITTED |
| 3 | e3 | 7.50 | COMMITTED |
| 4 | e3 replay | 7.50 | DUPLICATE_SUPPRESSED |
| 5 | e4 | 2.50 | COMMITTED |
| 6 | e5 | không hợp lệ | QUARANTINED |
| 7 | e6 | 4.00 | PENDING |

Theo **source occurrences** có thể đối soát:

\[
7 = 4_{\mathrm{committed}} +
    1_{\mathrm{duplicate}} +
    1_{\mathrm{quarantined}} +
    1_{\mathrm{pending}}.
\]

Theo **unique valid business events**, e1,e2,e3,e4,e6 tạo tổng có thẩm quyền 29.00 USD; 4 events đã commit tạo 25.00 USD, e6 còn pending 4.00:

\[
29.00 = 25.00_{\mathrm{committed}}
       + 4.00_{\mathrm{pending}}.
\]

e5 invalid không được tự gán amount bằng 0 để “đối soát” nếu nghiệp vụ cần điều tra. Cùng currency mới được cộng; EUR phải có đối soát riêng.

### 19.2. Bất biến file/manifest

Với một run cần ba logical partitions:

\[
N_{\mathrm{requiredPartIds}}
=
N_{\mathrm{committedUniquePartIds}}
+
N_{\mathrm{uncommittedPartIds}}.
\]

Chỉ publish final manifest khi `uncommittedPartIds=0`, đủ checksum/row counts và kết quả hợp lệ. Nếu p1 có hai attempts, chúng vẫn là **một logical partition** trong manifest. Xóa attempt không thắng phải **không làm thiếu bất kỳ object nào được manifest tham chiếu**.

### 19.3. Bất biến tài nguyên

Sau một task kết thúc và hết grace period:

- Tài nguyên **do task sở hữu** không còn active, trừ tài nguyên được chuyển giao ownership hợp lệ.
- Inflight effects đều `CONFIRMED`, `ABORTED` hoặc `IN_DOUBT` có owner và recovery path.
- Temp scratch disposable có thể `DELETED` hoặc `CLEANUP_PENDING`; không được im lặng quên.
- Durable output, audit và checkpoint được giữ theo retention policy.

Không đặt kỳ vọng tất cả JVM heap usage trở về đúng giá trị ban đầu tức thì vì GC/JIT/pool có thể giữ bộ nhớ; cần đo memory leak theo nhiều vòng chạy và live objects/resources có ownership.

## 20. Ma trận kiểm thử lỗi, hủy và cleanup

Đây là ma trận kỹ thuật gợi ý cho môi trường có fault injection. Mỗi test cần xác minh **đúng đầu ra và tài nguyên** sau khi retry/restart, không chỉ có exception như kỳ vọng.

| Test | Tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| T01 | Reader xử lý thành công | Stream/handle được đóng |
| T02 | Reader ném IOException giữa chừng | Try-with-resources đóng reader |
| T03 | Files.lines terminal operation ném lỗi | Stream được đóng trong scope |
| T04 | Primary processing lỗi, close cũng lỗi | Primary giữ nguyên, close lỗi suppressed |
| T05 | Reader bị cancel trước record tiếp | Không đọc/thực hiện thêm record mới |
| T06 | BlockingQueue.take bị interrupt | Restore interrupt hoặc propagate; không continue vô hạn |
| T07 | CPU loop dài không kiểm tra cancellation | Test phát hiện shutdown treo |
| T08 | Executor shutdown trong drain thành công | Không nhận task mới, tasks cũ kết thúc theo contract |
| T09 | Executor shutdownNow nhưng task không dừng | Có timeout/alert; không coi effect đã rollback |
| T10 | CompletableFuture.cancel khi HTTP đang chạy | Không suy API đích đã hủy/không commit |
| T11 | Worker chết bằng kill -9 | Orphan GC xử lý vì finally không chạy |
| T12 | JDBC insert lỗi giữa transaction | Rollback cả transaction, close handles |
| T13 | JDBC rollback cũng lỗi | Giữ primary failure, báo suppressed/in-doubt |
| T14 | DB commit thành công rồi ACK mất | Reconcile theo effect ID, không double effect |
| T15 | JDBC transaction gọi email rồi rollback | Kiểm thử phát hiện email không được rollback |
| T16 | Source ack ngay sau enqueue RAM, trước sink commit | Test phát hiện mất record khi cancel |
| T17 | Source offset 102 done, 101 pending | Không checkpoint vượt hole |
| T18 | Hai Kafka source partitions | Tiến độ từng partition đúng |
| T19 | Kafka consumer rebalance sau cancel | Old owner ngừng commit và trả resources |
| T20 | Stale worker gửi write sau owner generation mới | Fencing/version guard từ chối |
| T21 | Keyed state restore trên worker mới | Không xóa checkpoint theo worker lifetime |
| T22 | Window state hết grace | Cleanup theo policy, không mất audit/correction |
| T23 | Dedup ledger TTL ngắn hơn replay horizon | Phát hiện nguy cơ double effect |
| T24 | Event đã sink commit nhưng checkpoint chưa xong | Replay idempotent, không double count |
| T25 | File write lỗi sau một nửa rows | Close writer, temp xóa hoặc cleanup pending |
| T26 | Files.move ATOMIC_MOVE không được hỗ trợ | Fail an toàn, không publish giả |
| T27 | Writer close xong nhưng manifest chưa publish | Artifact staging không được coi là final |
| T28 | Source file thay giữa attempts | Snapshot checksum/ID phát hiện mismatch |
| T29 | CSV split giữa quoted newline | Parser/record boundaries không mất record |
| T30 | Batch p1 attempt1 fail, attempt2 success | Manifest chọn đúng một attempt |
| T31 | Report p1 attempt2 đã publish | Task cleanup không xóa file referenced |
| T32 | Two attempts cùng target | Ownership/conditional commit chặn conflict |
| T33 | Crash sau publish manifest, trước source checkpoint | Retry không phát thêm bản report sai |
| T34 | Shuffle producer complete, consumer retry | Intermediate còn hoặc recompute được |
| T35 | Hot key làm spill files rất nhiều | Backpressure/quota, không xóa active files |
| T36 | Old node chết, shared shuffle còn được dùng | GC không xóa active reference |
| T37 | Lease expired nhưng writer chưa bị fenced | Chưa xóa theo tuổi file đơn lẻ |
| T38 | Orphan có no-reference và hết retention | GC có thể xóa theo version guard |
| T39 | GC crash sau xóa, trước đánh dấu deleted | Retry idempotent, không xóa đối tượng mới |
| T40 | Storage delete permission denied | CLEANUP_PENDING, metric/alert |
| T41 | Temp file chứa symlink/path traversal | Cleanup bị chặn ngoài approved root |
| T42 | Input tenantId được chèn vào đường xóa | Không cho điều khiển shared root |
| T43 | Object store có version/backup | Chính sách xóa xét cả versions/retention |
| T44 | External payment timeout sau provider commit | IN_DOUBT/reconcile, không charge lại key mới |
| T45 | Email gửi xong, cancel trước ACK | Chính sách duplicate/loss được công bố |
| T46 | Retry storm khi sink lỗi | Bounded retries/backoff, không overload thêm |
| T47 | e3 replay hai lần trong ví dụ 7 occurrences | Chỉ 4 committed unique effects |
| T48 | e6 pending chưa commit | Tổng 25.00 + pending 4.00 = 29.00 |
| T49 | Multi-currency records | Đối soát theo currency, không trộn |
| T50 | Same grand total nhưng một missing + duplicate | Reconcile event IDs phát hiện |
| T51 | Cancel khi đang batch join | Dừng intake, close I/O, state/replay vẫn đúng |
| T52 | Cancel khi đang export báo cáo | Chỉ xóa staging không referenced |
| T53 | Rebalance làm timers/callbacks cũ chạy muộn | Fencing và source/state ownership đúng |
| T54 | Cleanup có primary + suppressed failures | Logs có đủ nguyên nhân để điều tra |
| T55 | Nhiều lần fail/restart liên tiếp | Handle/thread/connection/temp bytes không tăng mãi |
| T56 | Final report v2 thay v1 | Retention/rollback policy giữ version cần dùng |
| T57 | Privacy deletion request trên temp backups | Tuân thủ lifecycle, không chỉ local unlink |
| T58 | GC và publisher chạy đồng thời | Manifest/lease protocol không xóa output mới |
| T59 | Output đã commit nhưng worker báo thất bại | Kiểm tra commit marker trước cleanup |
| T60 | Quarantine/backfill cần source snapshot | Không xóa dữ liệu phục hồi trước retention |

### 20.1. Kiểm thử chính tại từng ranh giới

Với một record:

~~~text
read input
  -> validate
  -> stage
  -> flush/close
  -> sink commit
  -> checkpoint
  -> publish manifest
  -> cleanup scratch
~~~

Cần inject crash/hủy **trước và sau từng bước**. Sau restart, xác minh không mất logical business effects, không duplicate, output manifest nhất quán và temp orphan được GC sau deadline. Một test chạy xong không báo lỗi có thể vẫn thiếu records nếu cleanup xóa nhầm staging.

### 20.2. Kiểm thử cleanup độc lập với dữ liệu nghiệp vụ

Bên cạnh count/sum và event identity, đo:

- Open file descriptors hoặc số file handles còn hoạt động.
- JDBC connections in-use sau mỗi run/failure.
- Active threads/executors và request inflight đã ngừng hay chưa.
- Temp bytes/orphan age và tiến độ GC.
- Số xóa nhầm artifact referenced phải bằng 0.
- Pending/IN_DOUBT có owner và recovery SLA.
- Thời gian graceful shutdown không vượt deadline cấu hình.

## 21. Bài tập vận dụng: job doanh thu bị hủy giữa chừng

Một pipeline DATA_PROCESSING:

~~~text
Kafka + CSV snapshot
    -> normalize/filter/dedup
    -> join order reference
    -> group by (customerId,currency,businessDate)
    -> stage CSV/Parquet
    -> publish manifest + database report
~~~

Giả định:

- Job có 4 workers, mỗi worker tối đa 2 batch inflight.
- Một worker đang xuất file staging lớn, một worker đang JDBC transaction, worker còn lại có keyed state/event-time window.
- Người vận hành nhấn Cancel khi sink DB đang chậm.
- Một payment effect đã commit nhưng source checkpoint chưa kịp ghi.
- Một partition bị rebalance, owner cũ có HTTP request chưa phản hồi.
- Báo cáo v1 đã publish, còn v2 là run sửa dữ liệu đang staging.
- Có nguồn chứa dữ liệu cá nhân và policy giữ dữ liệu tạm 24 giờ, nhưng recovery cần 48 giờ.

**Yêu cầu:**

1. Vẽ lifecycle task `RUNNING → QUIESCING → DRAINING/ABORTING → CLEANUP_PENDING → TERMINATED`.
2. Lập ownership matrix cho input reader, JDBC connection, executor, temp file, checkpoint và manifest.
3. Phân biệt resource cleanup với business rollback/compensation.
4. Xác định điều kiện có thể close reader, rollback DB, shutdown executor, delete temp file.
5. Chọn timeout của drain và cơ chế xử lý task không phản hồi interruption.
6. Thiết kế idempotency cho payment đã commit nhưng offset chưa checkpoint.
7. Chứng minh v1 không bị xóa khi v2 bị cancel trước publish.
8. Xác định điều kiện GC của attempts không thắng, kiểm tra references/leases.
9. Với Kafka offsets 100 done, 101 pending, 102 done, chọn safe checkpoint frontier.
10. Thiết kế fencing cho owner cũ sau rebalance.
11. Đề xuất chiến lược retention giải quyết xung đột 24 giờ temp và 48 giờ recovery: giữ input authoritative phù hợp, phân loại loại artifact hoặc thay storage với chính sách được duyệt.
12. Lập dashboard cleanup failures/temp bytes/pending writes/checkpoint age.
13. Chạy fault injection tại các bước flush, publish, source commit và cleanup.
14. Đối soát số eventIds/amount/currency sau restart và báo cáo kết quả có bằng chứng.

### 21.1. Bài tập Java mở rộng

Từ `TempReportExample`:

1. Thêm `CancellationToken` và test hủy khi mới ghi nửa file.
2. Giả lập `IOException` khi writer đang ghi, kiểm tra file handle được đóng.
3. Thử failure trong delete và xác nhận cleanup error được gắn suppressed.
4. Thử `ATOMIC_MOVE` không hỗ trợ, kiểm tra không có manifest published.
5. Bổ sung checksum/row count và inputSnapshotId trước khi seal attempt.
6. Tạo mock manifest publisher có compare-and-set version.
7. Giả lập hai attempts cho cùng partition, final manifest chỉ chọn một.
8. Thêm test crash trước/sau manifest publish với idempotent retry.
9. Đảm bảo cleanup chỉ xóa đúng file thuộc attempt, không xóa shared root.
10. Thêm worker pool và test shutdown/cancel với jobs đang có inflight writes.
11. Đưa thao tác DB vào transaction marker + business effect, mô phỏng commit timeout.
12. Đối soát source record IDs với output manifest sau khi retry.

## 22. Checklist triển khai cleanup production

- [ ] Mỗi resource có scope/owner/lifecycle rõ ràng.
- [ ] Phân biệt SUCCESS, FAILED, CANCELLED, TIMED_OUT và REVOKED.
- [ ] Có stop-intake và drain/abort theo deadline.
- [ ] Java I/O streams, readers, JDBC handles được đóng bằng try-with-resources khi có thể.
- [ ] Cleanup failures không che lỗi gốc; suppressed được ghi nhận.
- [ ] InterruptedException được propagate hoặc restore interrupt flag phù hợp.
- [ ] Không coi cancel future/shutdownNow là rollback external effect.
- [ ] Executor, retry queue, connection pool và buffers có giới hạn tài nguyên.
- [ ] JDBC transaction được commit/rollback rõ, commit timeout có reconciliation.
- [ ] Không để source checkpoint vượt qua những writes chưa commit.
- [ ] Có idempotency khi sink commit trước checkpoint và record bị replay.
- [ ] Batch outputs có attempt-scoped staging và final manifest chỉ chọn một attempt/partition.
- [ ] Không xóa output/report/checkpoint còn được tham chiếu.
- [ ] Atomic rename chỉ dùng trong phạm vi được filesystem hỗ trợ; có publication protocol.
- [ ] Garbage collector xử lý process crash, orphan, cleanup failures và retention.
- [ ] GC kiểm tra approved root, lease, owner generation, manifest và checkpoint references.
- [ ] Không xóa shared root do đường dẫn được sinh từ dữ liệu nguồn.
- [ ] Stateful workers bị revoke có fencing, version guard và handoff.
- [ ] Shuffle/spill/cache có chính sách riêng cho downstream retry và recompute.
- [ ] Window/dedup/late-output state retention phù hợp replay/correction horizon.
- [ ] External IN_DOUBT operations có owner, SLA và audit.
- [ ] Temp data nhạy cảm tuân thủ mã hóa, ACL và data lifecycle.
- [ ] Metrics về handles, threads, connections, temp bytes, cleanup pending và checkpoint được giám sát.
- [ ] Đã kiểm thử crash/hủy trước/sau các ranh giới commit/publish.
- [ ] Đã đối soát count, event identities, amount/currency và output versions sau recovery.
- [ ] Chưa gộp công việc cleanup vào “chứng nhận exactly-once” nếu sink chưa có giao thức phù hợp.

**Kết luận:** Dọn tài nguyên và dữ liệu tạm sau khi hủy hoặc lỗi là **một phần của giao thức phục hồi và bảo đảm kết quả** trong DATA_PROCESSING. Java `try-with-resources`, `finally`, `Thread.interrupt`, executor shutdown và `Files.deleteIfExists` giúp quản lý tài nguyên trong một process, nhưng không tự xử lý crash cưỡng bức, commit mơ hồ hay stale worker. Một pipeline batch/streaming/phân tán an toàn cần **ownership rõ, stop/drain/abort theo deadline, transaction và idempotency, attempt-scoped staging, manifest versioning, checkpoint/lease/fencing, orphan garbage collection, retention và đối soát**. Nguyên tắc quan trọng nhất: **chỉ xóa thứ thực sự còn là tạm và không được tham chiếu; giữ những gì cần để khôi phục hoặc đã được công bố.**
