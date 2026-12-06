# Hủy công việc, hết thời gian chờ và công việc vẫn đang chạy

Trong ứng dụng Java/Spring Boot, một request có thể gửi công việc sang `ExecutorService`, `CompletableFuture`, scheduler hoặc một hệ thống xử lý nền. Request ban đầu có thể hết thời gian chờ hoặc bị client hủy trong khi tác vụ nền vẫn đang chạy. Đây là hai vòng đời khác nhau: **caller ngừng chờ** không có nghĩa **worker đã dừng**.

Phân biệt rõ timeout, cancellation và việc thực thi thực tế giúp tránh giữ tài nguyên quá lâu, ghi nhận sai kết quả nghiệp vụ và kết thúc span OpenTelemetry trước khi công việc thật sự hoàn tất. Mỗi tầng cần có chính sách deadline, tín hiệu hủy, xử lý interrupt và telemetry tương ứng.

## 1. Ba khái niệm khác nhau

- **Timeout** giới hạn thời gian một bên sẵn sàng chờ kết quả. Khi hết hạn, caller có thể nhận `TimeoutException`, fallback hoặc lỗi tương ứng. Timeout tự nó không bảo đảm mã đang chạy bị dừng.
- **Cancellation** là yêu cầu hủy một công việc. API có thể đánh dấu future đã bị hủy hoặc gửi tín hiệu interrupt đến thread thực thi. Worker phải hợp tác xử lý tín hiệu đó.
- **Task termination** là thời điểm mã worker thực sự ngừng chạy, hoàn tất cleanup và không còn thực hiện side effect mới.

```mermaid
sequenceDiagram
    participant R as Request thread
    participant E as Executor
    participant W as Worker task
    R->>E: Submit task
    E->>W: Start task
    R->>R: Wait with timeout
    Note over R: Timeout: caller ngừng chờ
    R->>E: Request cancellation / interrupt
    Note over W: Worker có thể vẫn đang chạy
    W->>W: Kiểm tra interrupt, cleanup
    W-->>E: Task thực sự kết thúc
```

Một task có thể kết thúc trước timeout, bị hủy trước khi bắt đầu, dừng sau khi nhận interrupt hoặc tiếp tục chạy vì không kiểm tra tín hiệu hủy. Do đó, log “future cancelled” không đủ để khẳng định tài nguyên worker đã được giải phóng.

## 2. `Future.get(timeout)` chỉ giới hạn thời gian chờ

Với `Future`, phương thức `get(timeout, unit)` chờ tối đa khoảng thời gian chỉ định. Nếu hết hạn, nó ném `TimeoutException`; lời gọi này không tự gọi `cancel()` và không tự interrupt worker.

```java
Future<Report> future = executor.submit(this::generateReport);

try {
    Report report = future.get(2, TimeUnit.SECONDS);
    return report;
} catch (TimeoutException timeout) {
    // Caller đã hết thời gian chờ.
    // Worker vẫn có thể tiếp tục chạy.
    throw new ReportTimeoutException(timeout);
}
```

Nếu chính sách yêu cầu hủy công việc khi caller timeout, phải yêu cầu riêng:

```java
try {
    return future.get(2, TimeUnit.SECONDS);
} catch (TimeoutException timeout) {
    boolean cancellationAccepted = future.cancel(true);
    // true cho biết Future chuyển sang trạng thái cancelled;
    // không chứng minh worker đã kết thúc ngay tại đây.
    throw new ReportTimeoutException(timeout);
}
```

Với `FutureTask` hoặc các triển khai executor thông dụng, `cancel(true)` cố gắng interrupt thread đang chạy. Nếu task chưa bắt đầu, nó có thể bị hủy trước khi được thực thi. Nếu task đã chạy, khả năng dừng phụ thuộc vào việc mã worker và các thư viện nó gọi có phản ứng với interrupt hay không.

Giá trị trả về của `cancel` mô tả kết quả chuyển trạng thái cancellation của Future, không phải xác nhận rằng mọi side effect đã dừng. `isCancelled()` và `isDone()` cũng mô tả trạng thái Future; chúng không thay thế việc quan sát vòng đời thật của worker.

## 3. `CompletableFuture` có semantics khác với `Future` đang chạy

`CompletableFuture.orTimeout(...)` hoàn tất CompletableFuture bằng `TimeoutException` nếu kết quả chưa có trong thời gian quy định. `completeOnTimeout(...)` hoàn tất nó bằng giá trị fallback. Cả hai API điều khiển kết quả mà caller quan sát; chúng không cung cấp bảo đảm rằng computation nền đã bị dừng.

```java
CompletableFuture<Report> result = CompletableFuture.supplyAsync(
        this::generateReport,
        executor);

result.orTimeout(2, TimeUnit.SECONDS)
        .exceptionally(error -> {
            // Caller thấy TimeoutException hoặc lỗi khác.
            // Supplier có thể vẫn tiếp tục chạy trong executor.
            return null;
        });
```

Gọi `cancel(true)` trên `CompletableFuture` cũng không có nghĩa thread đang chạy supplier sẽ bị interrupt. Tham số `mayInterruptIfRunning` không được `CompletableFuture` sử dụng để điều khiển computation theo cách mà `FutureTask` làm. Nếu cần hủy computation nền, ứng dụng phải giữ handle của công việc thực thi thực tế hoặc truyền một cancellation signal/token mà worker kiểm tra.

Một thiết kế thường gặp là tách hai đối tượng: `CompletableFuture` đại diện kết quả cho caller và `Future<?>` hoặc cancellation token đại diện quyền yêu cầu dừng công việc nền. Cần nối trạng thái của chúng bằng một chính sách rõ ràng, tránh giả định rằng hoàn tất exceptional của future kết quả sẽ tự dừng executor task.

## 4. Interrupt là tín hiệu hợp tác

Java không buộc một thread phải dừng ngay khi nhận interrupt. `Thread.interrupt()` đặt trạng thái interrupt hoặc đánh thức một số thao tác blocking có hỗ trợ interrupt. Worker cần kiểm tra và phản ứng phù hợp.

Các trường hợp thường gặp:

- `Thread.sleep`, `Object.wait` và một số thao tác blocking ném `InterruptedException` khi thread bị interrupt; khi ném exception, trạng thái interrupt thường bị xóa.
- Mã tính toán CPU-bound cần chủ động kiểm tra `Thread.currentThread().isInterrupted()` tại các điểm an toàn.
- Một số thư viện I/O hoặc native call có thể không phản ứng ngay; cần kiểm tra contract của API cụ thể.
- Nếu worker bắt `InterruptedException` nhưng bỏ qua, task có thể tiếp tục chạy dù caller đã yêu cầu hủy.

Ví dụ worker xử lý theo từng phần và tôn trọng interrupt:

```java
public void rebuildIndex() {
    for (Partition partition : partitions) {
        if (Thread.currentThread().isInterrupted()) {
            throw new CancellationException("Index rebuild interrupted");
        }

        rebuildPartition(partition);
    }
}
```

Với thao tác blocking:

```java
try {
    waitForRemoteSignal();
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    throw new CancellationException("Task interrupted");
}
```

Khôi phục interrupt flag trước khi thoát giúp tầng gọi phía trên vẫn có thể nhận biết tín hiệu. Nếu method có thể khai báo `throws InterruptedException`, thường nên truyền exception lên thay vì chuyển đổi tùy tiện. Không bắt `InterruptedException` rồi tiếp tục vòng lặp như thể không có chuyện gì.

## 5. Cancellation không phải rollback

Hủy một task không tự hoàn tác những gì task đã thực hiện. Worker có thể đã ghi một phần dữ liệu, gửi request sang dịch vụ khác hoặc phát message trước khi nhận interrupt. Dừng thread cũng không bảo đảm giao dịch phân tán được rollback.

Với công việc có side effect, cần thiết kế thêm:

- **Idempotency**: chạy lại cùng một yêu cầu không tạo tác động lặp ngoài ý muốn.
- **Checkpoint**: lưu tiến độ để biết phần nào đã hoàn tất.
- **Compensation**: thực hiện thao tác bù nếu nghiệp vụ cho phép và cần khôi phục trạng thái.
- **Transactional boundary**: giữ các thay đổi nguyên tử trong phạm vi transaction mà hệ thống hỗ trợ.
- **Cancellation point**: kiểm tra tín hiệu hủy tại ranh giới an toàn, không ngắt giữa một cập nhật không nhất quán.

Không nên dùng interrupt như cơ chế đảm bảo tính nguyên tử. Cancellation là tín hiệu điều khiển luồng thực thi; tính đúng đắn dữ liệu vẫn cần được bảo đảm bởi thiết kế transaction và nghiệp vụ.

## 6. Timeout, deadline và ngân sách thời gian

Timeout thường giới hạn một thao tác cụ thể, ví dụ chờ một future tối đa hai giây. **Deadline** biểu diễn thời điểm cuối cùng mà toàn bộ request hoặc workflow còn được phép hoàn tất. Một request có thể gọi nhiều dịch vụ; nếu mỗi dịch vụ tự đặt timeout mới dài hơn phần thời gian còn lại, tổng thời gian có thể vượt quá ngân sách caller.

Ví dụ: request có ngân sách 3 giây, đã dùng 1 giây ở gateway và 1 giây ở service A. Service B chỉ còn khoảng 1 giây, không nên bắt đầu một timeout 3 giây mới.

Nên:

1. Xác định deadline hoặc budget ở biên request.
2. Tính thời gian còn lại trước mỗi lời gọi downstream.
3. Dành một phần budget cho xử lý response và cleanup.
4. Khi deadline hết hạn, phát tín hiệu cancellation đến các công việc có thể hủy.
5. Theo dõi worker nào đã dừng và worker nào vẫn chạy sau deadline.

Dùng đồng hồ đơn điệu như `System.nanoTime()` để đo thời gian đã trôi qua trong cùng tiến trình; không dùng `System.currentTimeMillis()` để đo duration vì đồng hồ hệ thống có thể bị điều chỉnh. Khi truyền deadline qua mạng, dùng cơ chế deadline của giao thức hoặc metadata ứng dụng đã định nghĩa rõ, rồi tính lại budget còn lại ở nơi nhận.

W3C Trace Context chỉ truyền định danh và trạng thái tracing; nó không định nghĩa deadline hay cancellation token. OpenTelemetry `Context` cũng không tự hủy task khi một span kết thúc. Deadline/cancellation phải được quản lý bởi API thực thi hoặc giao thức nghiệp vụ tương ứng, còn trace context dùng để quan sát luồng công việc đó.

## 7. Thiết kế cancellation cho ExecutorService

Một worker có thể nhận context để tiếp tục trace và vẫn cần một cơ chế hủy riêng. Ví dụ dưới đây cho thấy cách bọc task bằng OpenTelemetry `Context` và tôn trọng interrupt:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

Future<?> submitReport(ExecutorService executor, Tracer tracer) {
    Context parentContext = Context.current();

    return executor.submit(parentContext.wrap(() -> {
        Span taskSpan = tracer.spanBuilder("report.generate").startSpan();
        try (Scope scope = taskSpan.makeCurrent()) {
            generateInChunks();
        } catch (CancellationException cancelled) {
            if (taskSpan.isRecording()) {
                taskSpan.addEvent("task.cancelled");
            }
            throw cancelled;
        } catch (RuntimeException failure) {
            taskSpan.recordException(failure);
            taskSpan.setStatus(StatusCode.ERROR);
            throw failure;
        } finally {
            taskSpan.end();
        }
    }));
}
```

`parentContext.wrap(...)` kích hoạt context đã chụp khi task chạy và khôi phục context của thread executor sau đó. Span `report.generate` được tạo bên trong worker nên thời lượng của nó phản ánh thời gian thực thi thực tế. Khi task ném `CancellationException`, span vẫn được kết thúc trong `finally`.

Ví dụ giả định `generateInChunks()` kiểm tra interrupt hoặc chuyển interrupt thành cancellation. Nếu nó bỏ qua interrupt và tiếp tục, span task cũng tiếp tục mở cho đến khi method thực sự thoát. Caller có thể đã timeout từ trước; hai mốc này cần được quan sát riêng.

Nếu task là công việc tách khỏi request và có thể sống lâu hơn request, hãy cân nhắc tạo span gốc riêng và thêm link đến span khởi tạo thay vì giữ một cây parent-child kéo dài qua nhiều giai đoạn độc lập. Nếu task là phần việc đồng bộ logic mà request đang chờ, child span thường diễn tả quan hệ tốt hơn. Chọn mô hình theo quan hệ nghiệp vụ và vòng đời thật.

## 8. Thiết kế cancellation cho CompletableFuture

Với `CompletableFuture`, hãy giữ riêng handle điều khiển computation nếu cần dừng worker. Một cách đơn giản là submit công việc vào executor để nhận `Future<?>`, đồng thời hoàn tất một `CompletableFuture` cho caller:

```java
CompletableFuture<Report> result = new CompletableFuture<>();

Future<?> worker = executor.submit(() -> {
    try {
        Report report = generateReportInterruptibly();
        result.complete(report);
    } catch (CancellationException cancelled) {
        result.cancel(false);
    } catch (RuntimeException | Error failure) {
        result.completeExceptionally(failure);
        throw failure;
    }
});

result.orTimeout(2, TimeUnit.SECONDS)
        .whenComplete((value, error) -> {
            Throwable cause = error;
            while (cause instanceof CompletionException && cause.getCause() != null) {
                cause = cause.getCause();
            }
            if (cause instanceof TimeoutException) {
                worker.cancel(true);
            }
        });
```

Đây là mẫu minh họa ý tưởng quản lý hai handle; mã production còn cần xử lý lỗi submit và race giữa task hoàn tất với timeout. `orTimeout` có từ Java 9. Khi dùng `whenComplete`, lỗi timeout có thể được bọc trong `CompletionException`; ví dụ unwrap nguyên nhân trước khi so sánh kiểu lỗi.

Điểm cốt lõi vẫn là: `orTimeout` điều khiển kết quả caller nhận được; `worker.cancel(true)` mới là yêu cầu interrupt đến task thực thi. Worker phải hợp tác mới dừng được.

## 9. Công việc vẫn chạy sau khi request đã kết thúc

Một số task được thiết kế để tồn tại độc lập với request, chẳng hạn tạo báo cáo, gửi email, đồng bộ dữ liệu hoặc xử lý message. Không nên giữ request thread hoặc Scope của request mở chỉ để chờ task nền.

Mô hình phù hợp thường là:

- Request span ghi nhận việc tiếp nhận và lên lịch công việc.
- Worker span ghi nhận quá trình thực thi thực tế.
- Nếu worker là phần việc con mà request chờ kết quả, dùng parent context để tạo child span.
- Nếu worker là workflow tách rời và có thể chạy lâu sau request, tạo span riêng với link đến context nguồn hoặc dùng message context theo mô hình messaging.
- Worker span chỉ kết thúc khi worker thật sự hoàn tất, thất bại hoặc dừng do cancellation.

Không dùng `Span.end()` hoặc đóng `Scope` như một cách hủy worker. Scope chỉ quản lý Context hiện hành của thread; Span chỉ ghi nhận vòng đời thao tác. Cancellation signal phải đi qua Future, interrupt, token hoặc API điều khiển công việc.

## 10. Ghi nhận timeout và cancellation bằng OpenTelemetry

Telemetry nên phản ánh hai kết quả khác nhau: caller hết thời gian chờ và worker thực sự dừng lúc nào. Có thể dùng event hoặc attributes có tên rõ ràng, tránh ghi mỗi lần kiểm tra interrupt thành một event.

Ví dụ các mốc có ích:

- `task.cancel_requested`: hệ thống gửi yêu cầu hủy.
- `task.cancel_observed`: worker đã nhận biết tín hiệu hủy.
- `task.completed_after_timeout`: worker hoàn tất sau khi caller đã timeout.
- `task.cleanup.completed`: worker hoàn thành cleanup.

Các tên trên là ví dụ instrumentation riêng; nếu dự án có convention nội bộ hoặc semantic convention phù hợp, hãy dùng quy ước đã thống nhất. Có thể ghi `task.cancelled=true` hoặc `task.outcome` với tập giá trị nhỏ. Tránh đưa task ID hoặc request ID có cardinality cao vào metric attributes.

### Khi nào đặt span status là ERROR?

Không phải mọi cancellation đều là lỗi. Ví dụ người dùng rời trang và request bị hủy có thể là kết quả bình thường theo contract. Ngược lại, một dependency timeout khiến thao tác nghiệp vụ thất bại có thể cần đánh dấu span liên quan là `ERROR`.

- Span của caller có thể ghi timeout là lỗi nếu caller không nhận được kết quả đúng hạn theo contract.
- Span của worker cần phản ánh kết quả thực tế: đã hủy, hoàn tất muộn hay thất bại.
- Chỉ đặt `StatusCode.ERROR` khi kết quả của thao tác thực sự được xem là thất bại; cancellation có chủ đích có thể chỉ cần event/attribute.
- Ghi exception khi có exception đại diện cho lỗi cần chẩn đoán; không tạo exception giả chỉ để mọi cancellation hiện màu đỏ.

Khi caller timeout nhưng worker tiếp tục, không nên đánh dấu worker span đã kết thúc. Có thể ghi một event trên span caller tại thời điểm timeout, rồi để worker span ghi nhận thời điểm nó thực sự hoàn tất.

## 11. Cleanup và giới hạn tài nguyên

Khi nhận cancellation, worker cần có đường cleanup rõ ràng:

```java
try {
    openResources();
    processWork();
} finally {
    closeResources();
}
```

Đối với stream, file, database cursor, lock hoặc semaphore, dùng try-with-resources và cấu trúc `finally` phù hợp. Không giữ lock trong lúc chờ một thao tác có thể không bao giờ kết thúc. Nếu worker không phản ứng với interrupt, executor có thể cạn thread dù caller đã nhận timeout.

Theo dõi các chỉ số vận hành như số task đang chạy, queue depth, tuổi task lâu nhất, số cancellation request và số task hoàn tất sau timeout. Dùng metric có cardinality thấp; trace và log có thể bổ sung chi tiết cho một task cụ thể khi cần điều tra.

`ExecutorService.shutdown()` ngừng nhận task mới nhưng cho task đã submit cơ hội hoàn tất. `shutdownNow()` cố gắng dừng task đang chạy bằng cách interrupt và trả về các task chưa bắt đầu; nó không bảo đảm tất cả worker chấm dứt tức thì. Sau đó có thể dùng `awaitTermination` để chờ trong một khoảng thời gian có giới hạn và áp dụng chính sách tiếp theo nếu executor chưa dừng.

## 12. Chẩn đoán các trường hợp timeout nhưng worker vẫn chạy

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Caller nhận timeout nhưng CPU vẫn cao | Worker tiếp tục tính toán và không kiểm tra interrupt | Thread dump, trạng thái interrupt và điểm cancellation trong vòng lặp |
| Future báo cancelled nhưng tài nguyên chưa được giải phóng | Cancellation state đã đổi nhưng worker chưa thoát hoặc cleanup còn chạy | Theo dõi task thực tế, thread và thời điểm cleanup hoàn tất |
| `orTimeout` trả lỗi nhưng executor vẫn có task | CompletableFuture chỉ hoàn tất kết quả caller | Giữ handle worker riêng và gửi cancellation signal |
| Request span đã kết thúc nhưng worker span còn mở | Task sống lâu hơn request | Xác định child span hay detached span + link phù hợp; theo dõi worker lifecycle |
| Thread pool dần cạn | Task blocking không interruptible hoặc bỏ qua interrupt | Thread dump, queue depth, task age và contract của I/O client |
| Công việc bị thực hiện hai lần sau retry | Cancellation không rollback side effect đã xảy ra | Kiểm tra idempotency key, checkpoint và compensation |
| Trace cho thấy task kết thúc ngay khi caller timeout dù worker còn chạy | Span gắn với future/caller thay vì vòng đời worker | Tạo span tại worker và kết thúc khi worker thực sự thoát |

Khi điều tra, đối chiếu ít nhất bốn mốc thời gian: submit, caller timeout, cancellation request và worker termination. Khoảng thời gian từ timeout đến worker termination cho biết hệ thống còn tiêu tốn tài nguyên bao lâu sau khi caller đã ngừng chờ.

## Checklist thiết kế

- [ ] Phân biệt timeout của caller với việc worker thực sự kết thúc.
- [ ] Không giả định `Future.get(timeout)` tự hủy task.
- [ ] Hiểu `CompletableFuture.orTimeout` và `completeOnTimeout` không bảo đảm dừng supplier.
- [ ] Giữ handle hoặc cancellation token cho computation nền nếu cần dừng nó.
- [ ] Worker kiểm tra interrupt tại các điểm an toàn và không nuốt `InterruptedException`.
- [ ] Có cleanup, idempotency, checkpoint hoặc compensation cho side effect phù hợp.
- [ ] Dùng deadline/budget xuyên các lời gọi downstream thay vì reset timeout ở từng hop.
- [ ] Không nhầm W3C Trace Context với cơ chế truyền deadline hoặc cancellation.
- [ ] Tạo span theo vòng đời thực của worker; không kết thúc span chỉ vì caller timeout.
- [ ] Dùng child span hoặc span link theo quan hệ thực giữa request và task nền.
- [ ] Ghi nhận riêng cancellation requested, cancellation observed và worker termination.
- [ ] Theo dõi task age, queue depth và số worker còn chạy sau timeout.

Timeout cho biết caller đã chờ đủ lâu; cancellation cho biết hệ thống đã yêu cầu dừng; termination mới xác nhận worker đã ngừng thực thi. Trong JVM, cancellation thường là cơ chế hợp tác dựa trên interrupt hoặc token. Khi tách rõ ba mốc này và gắn span với đúng vòng đời công việc, telemetry OpenTelemetry sẽ cho thấy request đã hết hạn nhưng tài nguyên nền còn bị sử dụng trong bao lâu, từ đó giúp kiểm soát độ trễ và độ tin cậy của ứng dụng Java/Spring Boot.
