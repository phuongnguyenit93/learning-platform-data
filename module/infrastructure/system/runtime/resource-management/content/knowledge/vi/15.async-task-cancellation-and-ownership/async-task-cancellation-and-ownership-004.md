# Timeout của Future hoặc CompletableFuture và vòng đời công việc nền

Trong module **RUNTIME_RESOURCE_MANAGEMENT – Quản lý tài nguyên runtime**, người học quản lý CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm; kiểm soát vòng đời cấp phát, thu hồi, timeout và giới hạn tải; đồng thời theo dõi chỉ số JVM/container để xử lý nghẽn hoặc rò rỉ. Khi chạy tác vụ bất đồng bộ, thời gian chờ của caller và thời gian sống của công việc là hai khái niệm khác nhau. Một HTTP request có thể hết hạn sau hai giây trong khi tác vụ nền vẫn đang truy vấn database, đọc file hoặc giữ buffer.

`Future.get(timeout, unit)` giới hạn thời gian caller chờ kết quả. `CompletableFuture.orTimeout()` làm future hoàn tất bất thường khi hết hạn; `completeOnTimeout()` hoàn tất bằng giá trị dự phòng. Các API timeout này không tự bảo đảm computation nền dừng, thread được interrupt hay tài nguyên đang dùng được giải phóng. Muốn hủy công việc thật sự, ứng dụng cần thiết kế cancellation hợp tác, xác định owner của task và resource, truyền deadline đến dependency, rồi cleanup tại nơi đang sở hữu tài nguyên.

## 1. Tách thời gian chờ khỏi vòng đời thực thi

Một tác vụ bất đồng bộ thường có các giai đoạn:

1. Caller tạo và submit task.
2. Executor nhận task và có thể giữ task trong queue.
3. Worker bắt đầu chạy task.
4. Task sử dụng CPU, heap, connection, socket, file hoặc buffer.
5. Task hoàn tất, thất bại hoặc được yêu cầu hủy.
6. Owner cleanup resource và công bố trạng thái cuối.

Caller có thể ngừng chờ ở bất kỳ thời điểm nào trong các giai đoạn trên. Việc caller timeout không làm các giai đoạn còn lại tự biến mất.

Ví dụ: request gửi công việc tạo báo cáo vào executor rồi chờ tối đa ba giây. Sau ba giây, request trả timeout cho client. Nếu task vẫn chạy, nó có thể tiếp tục giữ request metadata, database connection, file handle và buffer. Nếu client retry và submit lần nữa, hai bản công việc có thể chạy đồng thời.

### Bốn loại thời gian cần phân biệt

| Loại thời gian | Giới hạn điều gì? | Hết hạn thì cần làm gì? |
|---|---|---|
| Queue wait timeout | Thời gian task được phép chờ trước khi bắt đầu | Từ chối hoặc bỏ task chưa chạy |
| Caller wait timeout | Thời gian caller chờ kết quả | Caller ngừng chờ; quyết định riêng có yêu cầu cancel hay không |
| Execution timeout/deadline | Thời gian task được phép tiếp tục thực hiện | Gửi cancellation và yêu cầu task/dependency dừng hợp tác |
| Dependency timeout | Thời gian chờ database, HTTP, socket hoặc resource cụ thể | Hủy/đóng thao tác theo API của dependency và cleanup |

Một timeout ở lớp ngoài không tự cấu hình timeout cho lớp bên trong. Ví dụ, HTTP request timeout không tự giới hạn JDBC query nếu driver/query không được cấu hình deadline hoặc query timeout riêng.

## 2. `Future.get(timeout)` chỉ giới hạn thời gian chờ của caller

`Future.get(timeout, unit)` chờ kết quả tối đa trong khoảng thời gian chỉ định. Nếu chưa có kết quả, method ném `TimeoutException`. Timeout này không tự gọi `cancel()` và không bảo đảm task dừng.

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

Result awaitResult(ExecutorService executor) throws Exception {
    Future<Result> future = executor.submit(this::performWork);

    try {
        return future.get(3, TimeUnit.SECONDS);
    } catch (TimeoutException timeout) {
        // Caller hết thời gian chờ. Task có thể vẫn đang chạy.
        throw timeout;
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        throw interrupted;
    } catch (ExecutionException failed) {
        throw new RuntimeException("Background task failed", failed.getCause());
    }
}
```

Ví dụ trên chỉ dừng chờ khi timeout. Nếu chính sách nghiệp vụ yêu cầu hủy task, cần gọi `future.cancel(true)` hoặc dùng một cancellation mechanism phù hợp, đồng thời bảo đảm task thực sự hợp tác với yêu cầu hủy.

### Không nhầm TimeoutException với task failure

- `TimeoutException`: caller chờ quá thời hạn; trạng thái task có thể vẫn queued hoặc running.
- `ExecutionException`: computation đã hoàn tất bất thường; nguyên nhân nằm trong `getCause()`.
- `CancellationException`: future đã được đánh dấu cancelled.
- `InterruptedException`: thread caller đang chờ bị interrupt; caller nên xử lý interruption và thường khôi phục interrupt status nếu không truyền exception lên trên.

Timeout chỉ cho biết caller không nhận kết quả đúng hạn. Nó không nói task đã dừng, rollback hay giải phóng resource.

## 3. `Future.cancel()` và interruption

Với các implementation như `FutureTask`, `cancel(true)` yêu cầu hủy computation và có thể interrupt thread đang chạy task. Đây là yêu cầu best-effort: task phải kiểm tra interrupt hoặc gọi API blocking có phản ứng với interrupt thì mới dừng kịp thời.

```java
boolean cancelled = future.cancel(true);
```

Giá trị trả về cho biết future có chuyển sang trạng thái cancelled được hay không. Nó không phải bằng chứng rằng mọi side effect đã được rollback hoặc mọi resource đã được giải phóng.

### `cancel(false)` và `cancel(true)`

- `cancel(false)`: yêu cầu hủy nhưng không yêu cầu interrupt thread đang chạy. Nếu task chưa bắt đầu, executor/future có thể ngăn nó chạy tùy implementation; nếu đang chạy, computation có thể tiếp tục.
- `cancel(true)`: yêu cầu hủy và cho phép interrupt thread đang chạy nếu implementation hỗ trợ. Task vẫn có thể tiếp tục nếu bỏ qua interrupt hoặc đang ở API không phản ứng với interrupt.

Nếu task đã hoàn tất, cancel thường không thể đổi kết quả đã công bố. Nếu task đang chạy native call hoặc một API không hỗ trợ cancellation, interrupt có thể không dừng thao tác bên dưới.

### Task cần kiểm tra interrupt

```java
void processItems(Iterable<Item> items) throws InterruptedException {
    for (Item item : items) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("Task cancellation requested");
        }
        process(item);
    }
}
```

Đối với blocking operation, dùng API có hỗ trợ interrupt/cancel hoặc timeout riêng. Không nên bắt `InterruptedException` rồi bỏ qua:

```java
try {
    queue.take();
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    return;
}
```

Nếu method có thể khai báo `throws InterruptedException`, truyền exception lên caller thường rõ ràng hơn. Nếu phải bắt ở tầng không thể truyền tiếp, khôi phục interrupt status và thoát khỏi công việc một cách có kiểm soát.

## 4. Cleanup phải nằm ở owner của resource

Task thường acquire resource sau khi bắt đầu chạy. Thread đang thực hiện task là nơi biết resource nào đã được mở, transaction nào đã bắt đầu và buffer nào đang được sử dụng. Vì vậy, cleanup nên nằm trong `try-with-resources` hoặc `finally` bên trong task.

```java
Result performWork() throws Exception {
    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(SQL)) {
        statement.setQueryTimeout(5);
        try (ResultSet rows = statement.executeQuery()) {
            return mapResult(rows);
        }
    }
}
```

Đoạn mã minh họa rằng task sở hữu connection, statement và result set trong phạm vi xử lý. Nếu task bị interrupt hoặc ném exception, try-with-resources vẫn gọi `close()` theo thứ tự ngược khi control thoát khỏi scope. `setQueryTimeout()` là timeout phía JDBC driver/database theo semantics của driver; không thay thế deadline tổng của task.

Không nên để caller timeout rồi tự đóng connection hoặc buffer mà task đang dùng, trừ khi API được thiết kế rõ ràng để caller điều phối cancellation/close an toàn. Đóng resource từ thread khác có thể là cách hủy I/O hợp lệ ở một số API, nhưng cũng có thể gây race hoặc use-after-close nếu không có hợp đồng đồng bộ.

## 5. `CompletableFuture.orTimeout()` và `completeOnTimeout()`

`CompletableFuture` cung cấp hai API timeout từ Java 9:

- `orTimeout(timeout, unit)`: nếu future chưa hoàn tất trong thời gian quy định, future được hoàn tất bất thường bằng `TimeoutException`.
- `completeOnTimeout(value, timeout, unit)`: nếu chưa hoàn tất, future được hoàn tất bình thường bằng giá trị dự phòng.

Hai method trả về chính `CompletableFuture` được gọi và thay đổi trạng thái hoàn tất của nó. Chúng điều khiển kết quả của future; không tự bảo đảm computation nền bị interrupt hoặc dừng.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

CompletableFuture<Result> work = CompletableFuture.supplyAsync(
    this::performWork,
    ioExecutor
);

CompletableFuture<Result> response = work.thenApply(result -> result)
    .orTimeout(3, TimeUnit.SECONDS);
```

Trong ví dụ này, `response` là stage phụ thuộc. Nếu timeout xảy ra, stage `response` có thể hoàn tất bằng `TimeoutException`, trong khi `work` vẫn tiếp tục chạy. Caller có thể nhận timeout sớm nhưng task nguồn vẫn giữ resource cho đến khi tự hoàn tất hoặc được hủy bằng cơ chế riêng.

Nếu gọi trực tiếp `work.orTimeout(...)`, trạng thái của chính `work` bị hoàn tất bất thường khi timeout. Điều đó vẫn không đồng nghĩa computation đang thực thi bị dừng.

### `completeOnTimeout()` không phải fallback computation

`completeOnTimeout(fallback, ...)` chỉ hoàn tất future bằng giá trị fallback nếu chưa có kết quả. Nó không tự chạy một phương án dự phòng khác và không dừng source computation. Nếu source vẫn chạy sau khi future đã trả fallback, side effect của source vẫn có thể xảy ra.

Chỉ dùng fallback khi semantics nghiệp vụ chấp nhận kết quả mặc định và side effect nền không gây mâu thuẫn. Nếu cần chuyển sang nguồn dữ liệu dự phòng thật sự, xây dựng fallback stage rõ ràng và kiểm soát cancellation/ownership của source.

## 6. Hủy `CompletableFuture` không giống interrupt `FutureTask`

`CompletableFuture.cancel(true)` hoàn tất future theo hướng cancellation (tương đương hoàn tất bất thường với `CancellationException`). Tham số `mayInterruptIfRunning` không được dùng để điều khiển computation bằng interrupt; `CompletableFuture` không sở hữu thread chạy stage theo cách `FutureTask` quản lý runner.

Vì vậy:

- Hủy một `CompletableFuture` không bảo đảm thread chạy `supplyAsync()` bị interrupt.
- Hủy một dependent stage không tự động hủy source stage.
- Timeout của dependent stage không tự động hủy source computation.
- Nếu cần dừng tác vụ thực tế, giữ reference tới task handle/cancellation token hoặc dùng API client có cancellation riêng.

Ví dụ tách handle thực thi và future dùng để trả kết quả:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

CompletableFuture<Result> work = CompletableFuture.supplyAsync(
    this::performWork,
    ioExecutor
);

CompletableFuture<Result> response = work.copy()
    .orTimeout(3, TimeUnit.SECONDS);
```

`copy()` tạo một future phụ thuộc để caller áp timeout mà không thay đổi trạng thái trực tiếp của `work`. Tuy vậy, khi `response` timeout, `work` vẫn cần một cơ chế cancellation riêng nếu không nên chạy tiếp. `copy()` không tạo task mới và không quản lý lifecycle của computation.

## 7. Timeout và cancellation trong chuỗi stage

Một pipeline có thể gồm nhiều stage:

```text
load request -> query database -> call HTTP service -> transform -> persist
```

Timeout ở stage cuối không tự động dừng các stage trước hoặc thao tác I/O đang chạy. `CompletableFuture` biểu diễn dependency giữa kết quả, nhưng không phải một cancellation scope tự động cho toàn bộ công việc.

Các điểm cần xác định:

- Stage nào sở hữu task gốc và thread/executor thực thi nó?
- Stage nào chỉ là view hoặc transformation của kết quả?
- Timeout áp dụng cho toàn pipeline hay một dependency?
- Khi caller hủy, những child task nào phải được yêu cầu hủy?
- Nếu một stage đã ghi side effect, cancellation có còn an toàn không?
- Ai đóng connection, stream, response body và buffer?

### Async stage không chỉ định executor

Các method `thenApplyAsync`, `thenComposeAsync` hoặc `supplyAsync` không nhận executor tường minh thường dùng `ForkJoinPool.commonPool()` (với một số fallback theo cấu hình runtime). Không nên chạy blocking I/O dài trong common pool mà không đánh giá capacity. Dùng executor phù hợp cho blocking I/O hoặc virtual thread executor, đồng thời giới hạn dependency bằng connection pool/semaphore.

Các method không có hậu tố `Async` có thể chạy continuation trên thread hoàn tất stage trước đó hoặc thread gọi method nếu stage đã hoàn tất. Tránh đặt công việc nặng hoặc blocking không kiểm soát trong continuation không async.

## 8. Dùng deadline tổng thay vì cộng nhiều timeout độc lập

Một request có deadline tổng 5 giây. Nếu mỗi dependency đều được cấp timeout 5 giây, pipeline ba bước có thể kéo dài lâu hơn nhiều so với deadline của request.

Hãy tính một deadline monotonic và truyền thời gian còn lại cho mỗi dependency:

```java
import java.time.Duration;
import java.util.concurrent.TimeUnit;

final class Deadline {
    private final long deadlineNanos;

    Deadline(Duration budget) {
        this.deadlineNanos = System.nanoTime() + budget.toNanos();
    }

    long remainingNanos() {
        return Math.max(0L, deadlineNanos - System.nanoTime());
    }

    long remainingMillis() {
        return TimeUnit.NANOSECONDS.toMillis(remainingNanos());
    }
}
```

Khởi tạo bằng `new Deadline(Duration.ofSeconds(5))` rồi truyền cùng object tới các tầng cần dùng. `System.nanoTime()` phù hợp đo khoảng thời gian vì monotonic; không dùng `currentTimeMillis()` để tính elapsed deadline vì clock hệ thống có thể được điều chỉnh. Với budget do người dùng cung cấp, cần xác thực giá trị dương và giới hạn trên hợp lý trước khi chuyển sang nanosecond.

Trước mỗi thao tác:

1. Tính thời gian còn lại.
2. Nếu đã hết deadline, không bắt đầu thao tác mới.
3. Đặt timeout của dependency không vượt thời gian còn lại.
4. Khi hết hạn, gửi cancellation và cleanup theo hợp đồng của dependency.
5. Không khởi động retry nếu deadline không còn đủ thời gian hoặc retry không an toàn.

Deadline tổng giúp giới hạn thời gian sống hữu ích của request. Nó vẫn cần được kết hợp với cancellation hợp tác để dừng công việc đang chạy.

## 9. Queue timeout và task chưa bắt đầu

Task có thể hết hạn khi vẫn đang nằm trong executor queue. Khi đó chưa có worker thực thi để nhận interrupt. Hủy một `Future` trước khi task bắt đầu sẽ ngăn computation đó chạy; tuy nhiên queue có thể vẫn giữ wrapper/task đã cancel một thời gian nếu implementation không tự loại nó khỏi queue.

Với `ThreadPoolExecutor`, có thể giữ reference tới `RunnableFuture` để gọi `remove()` nếu task đã nằm trong queue. `purge()` có thể loại các `Future` đã cancel khỏi queue, nhưng quét queue có chi phí và không nên gọi quá thường xuyên mà không đo.

Một chiến lược khác là task tự kiểm tra deadline ngay khi bắt đầu. Nếu đã hết hạn, task bỏ qua công việc và trả resource chưa acquire. Cách này không giải phóng payload sớm khi task còn nằm trong queue, vì vậy vẫn cần bounded queue và admission control.

## 10. Cancellation là yêu cầu hợp tác

Java không thể an toàn cưỡng bức dừng bất kỳ thread nào tại một lệnh tùy ý. `Thread.stop()` đã deprecated từ lâu vì có thể để object ở trạng thái không nhất quán. Cancellation nên là tín hiệu mà task kiểm tra ở các điểm an toàn.

Một task hợp tác với cancellation thường:

- Kiểm tra interrupt/token giữa các bước xử lý.
- Dùng timeout cho blocking I/O, lock và queue wait.
- Truyền cancellation tới HTTP/database client nếu API hỗ trợ.
- Không bắt và bỏ qua `InterruptedException`.
- Dừng tạo child task khi đã nhận cancellation.
- Không bắt đầu side effect mới sau deadline.
- Release resource trong `finally`.
- Công bố trạng thái cuối rõ ràng: cancelled, failed, succeeded hoặc timed out.

Nếu một thao tác native hoặc thư viện không hỗ trợ interruption, cần dùng API cancel/close riêng, giới hạn thời gian bằng cơ chế của thư viện hoặc cô lập công việc trong process có thể kết thúc an toàn. Không giả định interrupt sẽ hủy mọi system call.

## 11. Cancellation token cho logic nhiều tầng

Một cancellation token cho phép tầng gọi gửi tín hiệu dừng mà không phụ thuộc trực tiếp vào thread cụ thể. Java không có một cancellation token chung cho mọi API; ứng dụng có thể định nghĩa abstraction hoặc dùng token của framework/client.

Ví dụ tối giản:

```java
import java.util.concurrent.CancellationException;
import java.util.concurrent.atomic.AtomicBoolean;

final class CancellationToken {
    private final AtomicBoolean cancelled = new AtomicBoolean();

    void cancel() {
        cancelled.set(true);
    }

    boolean isCancelled() {
        return cancelled.get();
    }

    void throwIfCancelled() {
        if (cancelled.get() || Thread.currentThread().isInterrupted()) {
            throw new CancellationException("Cancellation requested");
        }
    }
}
```

Mỗi tầng kiểm tra token trước khi bắt đầu bước tiếp theo. Với blocking I/O, token cần được nối với API cancel/close tương ứng; chỉ kiểm tra token sau khi I/O trả về sẽ không giúp dừng thao tác đang block.

Token không thay thế ownership. Nó chỉ báo ý định hủy; task owner vẫn phải quyết định khi nào an toàn để dừng, đóng resource và ghi trạng thái.

## 12. Resource ownership trong tác vụ bất đồng bộ

Khi submit task, cần xác định ai sở hữu từng tài nguyên:

| Tài nguyên | Owner thường phù hợp | Quy tắc khi cancellation |
|---|---|---|
| Executor/task handle | Service hoặc component tạo executor | Service quản lý shutdown; caller chỉ yêu cầu cancel theo API |
| Connection/statement/result set | Task đang thực thi hoặc transaction scope | Task đóng trong `finally`/try-with-resources |
| HTTP response body/stream | Task đọc response | Task đóng body khi hoàn tất hoặc hủy |
| File/channel | Task mở file hoặc component sở hữu file lifecycle | Owner đóng sau khi operation dừng |
| Direct/native buffer | Owner/lease/refcount theo API buffer | Không release khi consumer khác còn sử dụng |
| Request context/MDC | Scope của task | Capture rõ ràng và restore/clear sau task |
| Background job record | Job service/workflow manager | Cập nhật trạng thái và lưu kết quả cancellation |

Không chuyển resource sang task async bằng cách capture một object có lifetime ngắn hơn task. Ví dụ, request thread mở stream rồi submit lambda giữ stream; request thread đóng stream khi trả response trong khi worker vẫn đang đọc. Cần chuyển ownership rõ ràng cho task hoặc để task tự mở resource bằng ID/metadata.

### Acquire resource muộn, release sớm

Nếu task nằm trong queue, tránh acquire connection hoặc mở file trước khi worker bắt đầu. Acquire resource khi thực sự cần, giữ trong thời gian ngắn nhất, rồi release ngay khi xong. Điều này ngăn queue chờ giữ connection, transaction hoặc buffer không cần thiết.

## 13. Timeout của request và công việc nền độc lập

Không phải task nào cũng nên bị hủy khi HTTP request kết thúc. Cần phân biệt hai loại công việc:

**Request-scoped work:** chỉ có ý nghĩa trong request hiện tại. Khi client disconnect hoặc deadline hết, thường nên yêu cầu hủy các bước chưa cần thiết và cleanup resource.

**Durable/background job:** có vòng đời độc lập với request, ví dụ tạo báo cáo lớn, xử lý file nhập, gửi batch notification hoặc đồng bộ dữ liệu. Request chỉ tạo job và nhận `jobId`; job tiếp tục theo lifecycle do service quản lý dù client đã ngắt kết nối.

Với durable job, timeout của HTTP request chỉ giới hạn thời gian tạo/tra cứu job. Không được tự động hủy job nền chỉ vì caller ngừng chờ, trừ khi nghiệp vụ định nghĩa rõ request là owner của job.

### Job lifecycle rõ ràng

Một mô hình trạng thái:

```text
ACCEPTED -> QUEUED -> RUNNING -> SUCCEEDED
                         |  \-> FAILED
                         \----> CANCEL_REQUESTED -> CANCELLED
```

`CANCEL_REQUESTED` là trạng thái yêu cầu; task có thể vẫn đang cleanup hoặc chờ dependency dừng. Chỉ đánh dấu `CANCELLED` khi worker đã dừng theo semantics của ứng dụng và resource đã được giải phóng. Không báo cancelled ngay khi API nhận request cancel nếu computation vẫn đang chạy.

Job service nên lưu trạng thái, thời điểm bắt đầu/kết thúc, progress, cancellation reason, retry count và kết quả/lỗi. Nếu job phải tồn tại qua restart, dùng durable queue/job store thay vì chỉ giữ trạng thái trong một map trong heap.

## 14. Thiết kế API cho background job

Một API thường có dạng:

1. Client gửi yêu cầu tạo job cùng idempotency key.
2. Service xác thực, ghi job record và enqueue công việc bền vững.
3. Service trả `202 Accepted` cùng `jobId`.
4. Worker claim job và cập nhật `RUNNING`.
5. Client poll hoặc nhận callback để xem trạng thái.
6. Client gửi yêu cầu cancel theo `jobId` nếu nghiệp vụ cho phép.
7. Worker nhận cancellation, dừng hợp tác và cleanup.
8. Job service cập nhật `CANCELLED`, `FAILED` hoặc `SUCCEEDED`.

API cancel nên phân biệt:

- Job chưa chạy: có thể loại khỏi queue và đánh dấu cancelled.
- Job đang chạy: gửi cancellation signal và chờ worker xác nhận.
- Job đã hoàn tất: trả trạng thái hiện tại; không đảo ngược side effect đã commit.
- Job không tồn tại/không thuộc caller: trả lỗi phù hợp và không tiết lộ thông tin nhạy cảm.

Không dùng trạng thái của HTTP connection làm nguồn sự thật về trạng thái job. Client có thể mất mạng trong khi job vẫn hoàn tất bình thường.

## 15. Idempotency, retry và side effect

Timeout làm caller không biết chắc task đã thực hiện side effect hay chưa. Ví dụ, server đã ghi dữ liệu vào database nhưng response bị trễ; client timeout rồi retry, tạo thao tác trùng.

Để xử lý:

- Dùng idempotency key cho yêu cầu có thể retry.
- Ghi nhận trạng thái/claim job một cách nguyên tử.
- Đặt unique constraint hoặc deduplication key ở nơi commit side effect.
- Dùng transactional outbox khi cần đồng bộ database và message broker.
- Retry có giới hạn, backoff và jitter; không retry khi deadline đã hết.
- Phân biệt lỗi trước commit với lỗi không rõ kết quả sau commit.
- Với side effect không thể rollback, thiết kế compensation hoặc trạng thái reconciliation.

Cancellation không có nghĩa rollback tự động. Nếu task đã gửi email, gọi API bên ngoài hoặc commit transaction, yêu cầu hủy đến sau đó không thể xóa side effect đã xảy ra. Cần thiết kế ranh giới commit và trạng thái nghiệp vụ rõ ràng.

## 16. Shutdown và ownership của executor

Component tạo executor thường chịu trách nhiệm quản lý lifecycle của nó. Không để executor sống ngoài service scope hoặc tạo executor mới cho từng request mà không shutdown.

Một trình tự shutdown có kiểm soát:

1. Ngừng nhận task mới.
2. Ngừng producer hoặc scheduler tạo thêm job.
3. Cho task đang chạy hoàn tất trong thời gian graceful shutdown.
4. Sau deadline, gửi cancellation/interrupt cho task còn chạy.
5. Xử lý task chưa bắt đầu: persist, requeue hoặc đánh dấu trạng thái phù hợp.
6. Chờ worker cleanup resource.
7. Đóng client, pool và tài nguyên mà worker sử dụng sau khi worker dừng.

`ExecutorService.shutdown()` ngừng nhận task mới nhưng cho task đã submit tiếp tục. `shutdownNow()` cố gắng interrupt worker và trả về task chưa bắt đầu; nó không bảo đảm task đang chạy dừng. Task phải tôn trọng interruption và có timeout cho dependency.

Nếu service cần durable background jobs, shutdown thường nên dừng consumer, để message chưa claim nằm trong broker hoặc trả lease/visibility timeout để worker khác xử lý. Không nên mất job chỉ vì process restart.

## 17. Theo dõi timeout, cancellation và task ownership

Các metric cần thiết:

| Metric | Ý nghĩa |
|---|---|
| Task submitted/queued/running/completed | Lưu lượng và trạng thái công việc |
| Queue wait duration | Thời gian từ submit đến start |
| Execution duration | Thời gian task thực sự chạy |
| Caller timeout count | Caller hết thời gian chờ, chưa nói task đã dừng |
| Cancellation requested/confirmed | Phân biệt yêu cầu hủy với task thực sự dừng |
| Cancellation latency | Thời gian từ request cancel đến cleanup/terminal state |
| Task still running after caller timeout | Công việc tiếp tục sau khi caller đã ngừng chờ |
| Active resource count | Connection, file, stream, direct buffer hoặc permit đang được giữ |
| Task expired before start | Task hết deadline trong queue |
| Retry/idempotency duplicate count | Tác động của timeout/retry đến công việc trùng |
| Background job age/progress | Job lâu không tiến triển hoặc bị kẹt |

Theo dõi riêng timeout của caller và cancellation đã xác nhận. Nếu hai metric luôn được gộp thành một “timeout count”, đội vận hành có thể nghĩ công việc đã dừng trong khi worker vẫn giữ connection và memory.

### Cảnh báo hữu ích

- Task vẫn running lâu sau caller timeout.
- Cancellation request tăng nhưng cancellation confirmation thấp.
- Queue age hoặc execution duration vượt deadline.
- Resource active count không giảm sau khi task kết thúc.
- Job `CANCEL_REQUESTED` tồn tại quá lâu.
- Retry/duplicate tăng sau các đợt dependency latency cao.
- Executor không terminate sau graceful shutdown.

## 18. Quy trình điều tra khi task vẫn chạy sau timeout

1. **Xác định loại timeout:** `Future.get`, `orTimeout`, HTTP request timeout, queue deadline hay dependency timeout.
2. **Xác định trạng thái task:** queued, running, completed, cancelled hay chỉ có caller đã ngừng chờ.
3. **Xác định executor/runner:** thread nào chạy task, task có còn trong queue hoặc đang block không.
4. **Kiểm tra cancellation semantics:** `cancel(true)` có được gọi không; task có kiểm tra interrupt; dependency có API cancel không.
5. **Tìm resource owner:** connection, stream, buffer, transaction hoặc context được acquire ở đâu và ai đóng.
6. **Đọc thread dump/JFR:** task đang CPU-bound, blocked I/O, chờ lock hay stuck trong native call.
7. **Kiểm tra side effect:** transaction đã commit chưa, request có thể retry an toàn không, idempotency key có hoạt động không.
8. **Kiểm tra job state:** background job có thực sự phụ thuộc request hay có lifecycle độc lập.
9. **Sửa và kiểm thử:** cancellation, deadline propagation, cleanup, retry và shutdown dưới timeout/cancel race.
10. **Theo dõi sau sửa:** cancellation latency, resource count, task age, duplicate side effect và memory trend.

Không kết luận “task đã dừng” chỉ từ `Future.isCancelled()` hoặc việc HTTP response đã trả timeout. Cần xác minh worker đã thoát và resource owner đã cleanup.

## 19. Ví dụ tổng hợp: timeout request nhưng job báo cáo tiếp tục chạy

Một endpoint nhận yêu cầu tạo báo cáo lớn. Thiết kế sai submit task rồi chờ kết quả trong 30 giây; khi timeout, handler trả 504 nhưng task vẫn chạy và giữ connection, file stream cùng buffer. Client retry, tạo thêm báo cáo trùng.

Nếu báo cáo là công việc nền hợp lệ, thiết kế phù hợp hơn:

1. Endpoint ghi job record với idempotency key.
2. Endpoint enqueue job và trả `202 Accepted` cùng `jobId` nhanh chóng.
3. Worker claim job và tự mở connection/file trong scope của task.
4. Worker dùng page/batch hữu hạn và truyền deadline cho từng dependency.
5. Job service lưu progress và trạng thái.
6. Client poll trạng thái bằng `jobId`; HTTP request timeout không hủy job.
7. Khi người dùng yêu cầu cancel, job service đánh dấu `CANCEL_REQUESTED` và gửi token/interruption tới worker.
8. Worker kiểm tra cancellation giữa các page, dừng I/O theo API hỗ trợ, đóng resource trong `finally` rồi xác nhận `CANCELLED`.
9. Nếu side effect đã commit một phần, job dùng checkpoint/idempotency hoặc compensation để xử lý tiếp an toàn.

Nếu công việc chỉ có ý nghĩa trong request, không nên chuyển nó thành durable job. Khi caller timeout, gửi cancellation, chờ task dừng trong giới hạn hợp lý và trả resource. Chọn ownership theo nghiệp vụ thay vì chỉ theo cách submit task.

## 20. Checklist review

Khi review code bất đồng bộ, hãy kiểm tra:

1. Timeout đang giới hạn caller wait, queue wait, execution hay dependency?
2. Khi timeout, source task còn chạy không?
3. `Future.cancel(true)` có được gọi và task có hợp tác với interrupt không?
4. Nếu dùng `CompletableFuture`, timeout/cancel có chỉ hoàn tất stage hay có cơ chế dừng computation thực tế?
5. Cancellation có được truyền đến child task và dependency không?
6. Ai sở hữu connection, stream, buffer, file và context; cleanup nằm ở đâu?
7. Caller timeout có đóng resource mà worker còn sử dụng không?
8. Task có deadline tổng và thời gian còn lại được truyền xuống dependency không?
9. Background job có lifecycle/status/ownership độc lập với HTTP request không?
10. Retry có idempotency và xử lý side effect sau commit không?
11. Shutdown có dừng producer, xử lý queue và chờ worker cleanup không?
12. Metric có phân biệt cancellation requested với cancellation confirmed không?

## 21. Những điểm cần ghi nhớ

- `Future.get(timeout)` chỉ giới hạn thời gian caller chờ; `TimeoutException` không tự dừng task.
- `Future.cancel(true)` có thể yêu cầu interrupt nhưng task phải hợp tác; cancellation không tự rollback side effect.
- `CompletableFuture.orTimeout()` hoàn tất future bất thường; `completeOnTimeout()` hoàn tất bằng fallback. Cả hai không bảo đảm computation nền dừng.
- `CompletableFuture.cancel(true)` không dùng interrupt để điều khiển computation; hủy dependent stage không tự động hủy source task.
- Tách task handle khỏi future/view trả kết quả khi cần quản lý cancellation và timeout độc lập.
- Dùng deadline monotonic tổng, truyền thời gian còn lại tới database/HTTP/socket và không bắt đầu bước mới sau deadline.
- Task owner nên acquire resource khi thực sự chạy và cleanup trong `finally`/try-with-resources.
- Không để caller đóng connection/buffer mà task vẫn đang dùng nếu không có hợp đồng cancel/close an toàn.
- Request-scoped task thường gắn với request lifecycle; durable background job có owner và trạng thái độc lập.
- Retry cần idempotency; timeout không cho biết chắc side effect đã xảy ra hay chưa.
- Theo dõi caller timeout, cancellation request, cancellation confirmation, resource count và task còn chạy sau timeout như các chỉ số riêng.

Quản lý timeout đúng nghĩa là quản lý cả thời gian chờ, thời gian thực thi và thời điểm resource được giải phóng. Khi tách rõ caller, task owner và background job lifecycle, ứng dụng có thể trả lời timeout nhanh mà không để công việc vô chủ tiếp tục giữ tài nguyên hoặc tạo side effect ngoài dự kiến.
