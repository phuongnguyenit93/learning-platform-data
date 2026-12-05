# Lan truyền yêu cầu hủy và thu hồi tài nguyên sau timeout

## 1. Timeout không tự dừng công việc

Timeout là giới hạn thời gian caller sẵn sàng chờ một operation. Khi hết thời gian, caller có thể ngừng chờ và trả lỗi cho phía trên. Nhưng operation ở worker, database, HTTP client hoặc hệ thống downstream có thể vẫn đang chạy nếu không nhận được tín hiệu hủy và không có cơ chế dừng phù hợp.

Ví dụ một request có deadline 800 ms gọi service A. Service A gửi truy vấn database và một HTTP request song song. Caller hết deadline sau 800 ms, nhưng query vẫn giữ connection/lock và HTTP exchange vẫn giữ socket nếu các operation con không được cancel hoặc timeout riêng. Request bên ngoài đã kết thúc nhưng tài nguyên bên trong vẫn tiếp tục bị giữ.

Vì vậy, timeout cần đi cùng hai hành động:

1. **Lan truyền cancellation:** báo cho các operation con rằng kết quả không còn cần thiết hoặc deadline đã hết.
2. **Thu hồi tài nguyên:** mỗi owner dừng công việc, đóng resource, rollback nếu cần và trả lease/permit khi resource thực sự không còn được sử dụng.

Một timeout ở tầng gọi chỉ là tín hiệu bắt đầu quá trình hủy. Nó không chứng minh worker đã dừng, connection đã được trả về pool hay remote server đã ngừng xử lý.

## 2. Phân biệt timeout, deadline và cancellation

Ba khái niệm có liên quan nhưng không đồng nghĩa:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Timeout | Khoảng thời gian tối đa cho một thao tác hoặc giai đoạn | Chờ lấy connection tối đa 100 ms |
| Deadline | Thời điểm tuyệt đối mà toàn bộ operation không còn được tiếp tục | Request phải kết thúc trước hạn 800 ms kể từ lúc nhận |
| Cancellation | Tín hiệu yêu cầu dừng operation đang chạy hoặc đang chờ | Hủy query, ngừng đọc stream, cancel child future |

Một request có deadline tổng và nhiều timeout cục bộ. Timeout cục bộ không nên kéo dài quá phần thời gian còn lại của deadline cha.

Ví dụ request còn 300 ms. Nó không nên bắt đầu một HTTP call với timeout 2 giây chỉ vì HTTP client có default timeout như vậy. Timeout thực tế của operation con phải là giá trị nhỏ hơn giữa timeout cấu hình và remaining deadline.

Các timeout thường cần được cấu hình riêng:

| Timeout | Giới hạn giai đoạn | Resource được bảo vệ |
|---|---|---|
| Admission/acquire timeout | Chờ slot, permit hoặc connection | Waiter, thread và request context |
| Connect timeout | Thiết lập TCP/TLS hoặc session | Socket setup và worker |
| Request/response timeout | Chờ response từ downstream | Connection, stream và request state |
| Read/write timeout | Một lần đọc/ghi hoặc khoảng không có tiến triển | Socket và buffer |
| Query timeout | Thời gian statement chạy theo driver | DB connection, cursor và lock |
| Transaction timeout | Tổng thời gian transaction | Connection, lock và transaction state |
| Cleanup grace period | Thời gian cho cancellation/close/rollback | Worker và resource chưa thu hồi |

Các timeout không cộng độc lập vào nhau; tất cả đều phải nằm trong deadline tổng. Read timeout theo từng lần đọc có thể cho phép một stream kéo dài vô hạn nếu mỗi chunk tới trước timeout. Khi cần giới hạn toàn bộ body, phải có deadline tổng hoặc idle-progress deadline riêng.

Cancellation cũng có thể xảy ra trước deadline: người dùng đóng kết nối, caller bỏ request, service shutdown hoặc một nhánh song song đã đủ kết quả. Ngược lại, timeout có thể chỉ làm caller ngừng chờ mà chưa hủy được operation phía dưới. API cần thể hiện rõ hai hành động này.

## 3. Deadline tổng phải được truyền xuyên các tầng

Giả sử một request có budget 1.000 ms và đi qua các bước:

```text
Gateway       40 ms
Authentication 60 ms
Service A     100 ms
Database      300 ms
HTTP service  250 ms
Serialization 50 ms
```

Tổng dự kiến là 800 ms, còn 200 ms dự phòng. Nếu mỗi tầng lại tự đặt timeout 1.000 ms, request có thể kéo dài nhiều giây khi các bước lần lượt chạm timeout.

Hãy truyền deadline hoặc remaining budget tới operation con. Mỗi tầng:

1. Tính thời gian còn lại.
2. Từ chối công việc mới nếu budget đã hết.
3. Chọn timeout cục bộ không vượt remaining budget.
4. Truyền deadline mới xuống các child operation.
5. Khi deadline hết, cancel các child còn hoạt động.

Deadline của child không được dài hơn deadline của parent. Nếu một operation cần thêm timeout nội bộ, hãy lấy minimum giữa giới hạn nội bộ và thời gian còn lại của parent.

## 4. Dùng đồng hồ monotonic để đo thời gian còn lại

Trong một process Java, dùng `System.nanoTime()` để đo elapsed time và remaining budget. Không dùng `System.currentTimeMillis()` để tính timeout vì đồng hồ lịch có thể bị đồng bộ NTP hoặc điều chỉnh thủ công.

Ví dụ helper đơn giản cho budget có giới hạn thực tế:

```java
final class Deadline {
    private final long endNanos;

    private Deadline(long endNanos) {
        this.endNanos = endNanos;
    }

    static Deadline after(Duration budget) {
        if (budget.isNegative()) {
            throw new IllegalArgumentException("budget must not be negative");
        }
        long nanos = budget.toNanos();
        // Giữ khoảng thời gian nhỏ hơn nửa miền long để phép trừ an toàn.
        if (nanos < 0 || nanos > Long.MAX_VALUE / 2) {
            throw new IllegalArgumentException("budget is too large");
        }
        return new Deadline(System.nanoTime() + nanos);
    }

    long remainingNanos() {
        return Math.max(0L, endNanos - System.nanoTime());
    }

    boolean isExpired() {
        return remainingNanos() == 0L;
    }
}
```

Đây là helper minh họa cho budget hữu hạn. `Duration.toNanos()` có thể ném `ArithmeticException` khi giá trị quá lớn; production code cần chuyển lỗi đó thành validation error phù hợp. Phép trừ giữa deadline và `nanoTime()` hoạt động với điều kiện budget nhỏ hơn nửa miền `long`, như ví dụ đã giới hạn.

Không gửi trực tiếp giá trị `endNanos` sang process khác: `nanoTime()` chỉ có ý nghĩa trong cùng clock domain/process. Khi qua network hoặc message broker, truyền deadline theo timestamp UTC hoặc remaining budget kèm quy tắc xử lý clock skew; mỗi service chuyển thành deadline monotonic cục bộ khi nhận.

## 5. Cancellation phải lan truyền theo cây operation

Một request thường tạo ra cây công việc: request cha gọi nhiều service con, mỗi service lại tạo query, HTTP call hoặc task async. Khi parent bị cancel, các child không còn cần thiết thường cũng phải nhận tín hiệu hủy.

```mermaid
flowchart TD
    A[Request parent deadline/cancel] --> B[Service A]
    A --> C[Service B]
    B --> D[Database query]
    B --> E[HTTP call]
    C --> F[Async task]
    D --> G[Rollback / close statement / return connection]
    E --> H[Cancel exchange / close body]
    F --> I[Stop work / release lease]
```

Mỗi node cần giữ handle tới child operation để có thể cancel nó. Nếu chỉ truyền một timeout number mà không giữ handle hoặc cancellation token, parent có thể không có cách yêu cầu child dừng sớm.

Cancellation tree cũng cần xử lý chiều ngược: khi một child thất bại và nghiệp vụ không cần các nhánh còn lại, parent có thể cancel sibling. Nếu nghiệp vụ cho phép partial result, không nên hủy các nhánh vẫn có giá trị.

## 6. Cancellation là cooperative

Trong Java, không có cách an toàn chung để cưỡng bức dừng bất kỳ thread nào ngay lập tức. `Thread.stop()` không phải cơ chế cancellation hợp lệ vì có thể dừng thread giữa lúc invariant hoặc lock đang ở trạng thái không nhất quán.

Cancellation thường là cooperative:

- Gửi interrupt cho thread đang chạy nếu API hỗ trợ.
- Đặt cancellation flag/token để code kiểm tra định kỳ.
- Gọi API cancel của thư viện như `Statement.cancel()` hoặc cancel HTTP exchange.
- Đóng resource do operation sở hữu nếu việc đóng giúp unblock I/O.
- Dùng deadline/timeout ở tầng driver hoặc network để operation tự kết thúc.

Code CPU-bound cần kiểm tra interrupt/token tại các điểm an toàn, chẳng hạn giữa các batch hoặc vòng lặp xử lý chunk. Code blocking cần dùng API có timeout/cancel hoặc đóng resource đúng owner để đánh thức thao tác đang chờ.

Cancellation không đảm bảo remote server đã ngừng xử lý. Một HTTP request có thể đã tới server trước khi client cancel. Nếu operation có side effect, cần idempotency key hoặc reconciliation để xử lý kết quả không rõ.

## 7. Tôn trọng interrupt status

Nhiều API Java ném `InterruptedException` và xóa interrupt status khi ném. Nếu tầng hiện tại không thể truyền exception lên, cần khôi phục status:

```java
try {
    blockingQueue.take();
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    throw new OperationCancelledException("Worker interrupted", interrupted);
}
```

Nếu method có thể khai báo `throws InterruptedException`, thường nên truyền exception lên để tầng owner quyết định cleanup và kết thúc operation.

Không bắt `InterruptedException` rồi bỏ qua và tiếp tục xử lý như bình thường. Làm vậy khiến shutdown, timeout và cancellation không thể dừng worker đúng lúc.

`Thread.interrupted()` đọc và xóa interrupt status; `Thread.currentThread().isInterrupted()` chỉ kiểm tra mà không xóa. Dùng đúng API để tránh vô tình nuốt tín hiệu hủy.

## 8. Hủy một task chạy bằng Future

Với `ExecutorService.submit()`, `Future.get(timeout, unit)` chỉ giới hạn thời gian caller chờ. Khi hết timeout, task không tự dừng; caller phải yêu cầu cancel:

```java
<T> T awaitWithTimeout(Future<T> future, Duration timeout)
        throws InterruptedException, ExecutionException, TimeoutException {
    long timeoutNanos = timeout.toNanos();
    if (timeoutNanos < 0) {
        throw new IllegalArgumentException("timeout must not be negative");
    }
    try {
        return future.get(timeoutNanos, TimeUnit.NANOSECONDS);
    } catch (TimeoutException timeoutFailure) {
        future.cancel(true);
        throw timeoutFailure;
    } catch (InterruptedException interrupted) {
        future.cancel(true);
        throw interrupted;
    }
}
```

`cancel(true)` yêu cầu interrupt thread đang chạy nếu Future implementation hỗ trợ; nó không bảo đảm task dừng ngay. Worker phải kiểm tra interrupt, dùng API có thể bị interrupt/cancel và đóng resource trong `finally`.

Ví dụ giả định `timeout` là `Duration` hữu hạn có thể chuyển sang nanosecond; `toNanos()` có thể ném `ArithmeticException` nếu giá trị quá lớn. Vì method truyền `InterruptedException` lên caller, nó không khôi phục interrupt status trước khi ném lại; tầng bắt exception mà không thể tiếp tục truyền cần khôi phục status theo quy tắc ở phần trước.

Nếu task chưa bắt đầu và còn nằm trong executor queue, thân task sẽ không chạy nên `finally` bên trong task không được thực thi. Phần code đã reserve permit, buffer hoặc byte budget trước khi submit phải có đường cleanup khi submit bị reject hoặc Future bị cancel trước khi task nhận ownership.

Nếu caller timeout rồi trả permit trong `finally` của caller trong khi worker vẫn chạy, semaphore có thể cấp cùng capacity cho task khác và làm vượt giới hạn thật. Permit phải do worker/resource owner giữ đến khi công việc thực sự kết thúc.

## 9. CompletableFuture timeout không đồng nghĩa hủy operation nguồn

`CompletableFuture.orTimeout()` hoàn tất future bằng `TimeoutException` khi hết thời gian. Nó không tự bảo đảm computation, HTTP request hoặc I/O nguồn đã dừng.

Tương tự, `completeOnTimeout()` hoàn tất future bằng giá trị thay thế. Đây là quyết định về kết quả mà caller quan sát; không phải lệnh thu hồi tài nguyên của operation nền.

`CompletableFuture.cancel(true)` cũng không nên được xem như cách interrupt chắc chắn thread đang thực thi computation. CompletableFuture không nhất thiết sở hữu thread hoặc handle của operation nguồn.

Nếu cần cancellation thực sự, giữ riêng handle tới operation nguồn:

```java
CompletableFuture<Result> source = startRemoteOperation();
CompletableFuture<Result> exposed = source.thenApply(result -> result)
        .orTimeout(500, TimeUnit.MILLISECONDS);

exposed.whenComplete((value, failure) -> {
    if (failure instanceof TimeoutException) {
        cancelRemoteOperation(); // API cancel cụ thể của operation nguồn.
    }
});
```

Đây là pattern minh họa. Trong code production, lỗi timeout có thể được bọc trong `CompletionException`; cần unwrap cause trước khi phân loại. Cũng cần xử lý race khi source hoàn tất đúng lúc timeout, tránh cancel một operation đã hoàn tất hoặc release resource hai lần.

## 10. Lan truyền cancellation qua nhiều CompletableFuture

Khi một future tạo các child stage, cancel future cuối không nhất thiết cancel mọi stage hoặc I/O đang chạy ở upstream. Hãy lưu handle nguồn và thiết kế cancellation propagation rõ ràng.

Ví dụ cấu trúc quản lý:

```java
final class RequestWork {
    private final List<CancelableOperation<?>> children =
            new CopyOnWriteArrayList<>();
    private final AtomicBoolean cancelled = new AtomicBoolean();

    void register(CancelableOperation<?> child) {
        if (cancelled.get()) {
            child.cancel();
            return;
        }
        children.add(child);
        if (cancelled.get() && children.remove(child)) {
            child.cancel();
        }
    }

    void cancel() {
        if (cancelled.compareAndSet(false, true)) {
            children.forEach(CancelableOperation::cancel);
        }
    }
}
```

`CancelableOperation` là abstraction do ứng dụng định nghĩa, có thể bọc `Future`, HTTP call, database statement hoặc stream. Ví dụ cho thấy cần xử lý race giữa register và cancel: child được đăng ký đồng thời với lúc parent bị hủy vẫn phải nhận cancellation.

Production implementation cần xóa child khỏi registry khi hoàn tất, xử lý exception trong từng `cancel()`, và không giữ reference tới operation đã kết thúc. Nếu có hàng nghìn child, cancellation nên được thực hiện có giới hạn để không tạo một đợt cleanup đồng thời quá lớn.

## 11. Truyền deadline xuống HTTP client

Mỗi HTTP call nên nhận remaining budget từ request cha. Ví dụ với JDK `HttpClient`:

```java
long remainingNanos = deadline.remainingNanos();
if (remainingNanos == 0L) {
    throw new TimeoutException("Request deadline expired");
}

HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofNanos(remainingNanos))
        .GET()
        .build();

CompletableFuture<HttpResponse<InputStream>> exchange =
        httpClient.sendAsync(request, HttpResponse.BodyHandlers.ofInputStream());
```

Với streaming body, khi response headers đã về, application còn sở hữu `InputStream` và phải đóng nó khi đọc xong, timeout hoặc cancel. Không để body stream mở sau khi request đã bị hủy.

Nếu caller timeout, hãy cancel exchange và đóng body nếu nó đã được tạo. Cancellation của HTTP client là best effort; server có thể đã nhận request và vẫn xử lý. Timeout của request cũng cần được hiểu theo semantics của JDK/BodyHandler đang dùng; nếu body được tiêu thụ sau khi response được trả, hãy có giới hạn thời gian đọc body riêng hoặc deadline tổng bao trùm cả quá trình tiêu thụ.

## 12. Truyền cancellation tới JDBC

JDBC có một số cơ chế hỗ trợ dừng query:

- `Statement.setQueryTimeout(seconds)` đặt query timeout theo driver/database semantics.
- `Statement.cancel()` yêu cầu driver hủy statement đang chạy.
- Rollback transaction khi operation thất bại và transaction còn có thể rollback.
- Đóng connection do transaction owner sở hữu để trả về pool hoặc loại connection không còn an toàn.

Ví dụ:

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try (PreparedStatement statement = connection.prepareStatement(SQL)) {
        statement.setQueryTimeout(2);
        try {
            executeWork(statement);
            connection.commit();
        } catch (SQLException | RuntimeException failure) {
            try {
                connection.rollback();
            } catch (SQLException rollbackFailure) {
                failure.addSuppressed(rollbackFailure);
            }
            throw failure;
        }
    }
}
```

Ví dụ cấu hình query timeout và rollback khi thao tác thất bại. Cancellation bên ngoài có thể gọi `Statement.cancel()` qua handle tới statement đang chạy, nhưng API này là best effort và có semantics/độ trễ tùy driver; nó không thay thế rollback hoặc close. Nếu commit đã được gửi và acknowledgement bị mất, kết quả transaction có thể không rõ; rollback sau đó không thể bảo đảm đảo ngược một commit đã được database xác nhận.

Không đóng connection từ một thread bất kỳ nếu connection đang được dùng chung hoặc ownership không rõ. Transaction owner phải quyết định cancel, rollback và close; nếu connection bị lỗi hoặc rollback không thành công, pool cần loại bỏ nó theo cơ chế implementation.

## 13. Đóng resource để unblock I/O

Một số blocking I/O không phản ứng ngay với interrupt. Nếu operation đang chờ đọc socket, đóng socket/channel do operation sở hữu có thể giúp unblock; hiệu quả phụ thuộc API, nền tảng và trạng thái I/O.

Ví dụ ownership:

| Resource | Cách dừng/cleanup thường dùng | Lưu ý |
|---|---|---|
| `InputStream` của HTTP body | Close stream khi không đọc tiếp | Trả/đóng response body theo contract client |
| `Socket`/`SocketChannel` | Close socket/channel thuộc operation | Không đóng socket dùng chung bởi operation khác |
| `FileChannel` | Close channel | Đảm bảo task khác không còn dùng channel |
| `Statement` | Query timeout/cancel rồi close | Driver quyết định mức độ dừng query |
| `Connection` | Rollback nếu cần rồi close/return | Pool proxy close thường trả logical connection |
| Direct/native buffer | Release qua allocator sở hữu | `ByteBuffer` chuẩn không có public close portable |
| Semaphore/lease | Release khi resource thực sự không còn được giữ | Không release chỉ vì caller ngừng chờ |

Không dùng một thread timeout bên ngoài để đóng mọi resource mà không kiểm tra ownership. Đóng một resource dùng chung có thể làm hỏng operation khác hoặc phá invariant của pool.

## 14. Ownership quyết định ai phải cleanup

Mỗi resource cần một owner rõ ràng. Owner chịu trách nhiệm:

1. Cấp phát hoặc borrow resource.
2. Chuyển ownership tường minh nếu giao cho child task.
3. Nhận cancellation và dừng sử dụng resource.
4. Close/rollback/release đúng một lần.
5. Ghi nhận lỗi cleanup mà không làm mất lỗi gốc.

Ví dụ: request handler tạo `InputStream` rồi chuyển cho async task. Sau khi chuyển ownership, handler không được đóng stream ngay khi method trả về; task phải đóng stream khi hoàn tất hoặc bị cancel. Nếu submit bị reject trước khi task nhận ownership, handler vẫn phải đóng stream.

Không lưu resource mượn từ pool trong field của singleton hoặc static cache. Resource thuộc một operation phải có lifecycle gắn với operation đó, không phụ thuộc vào garbage collector.

## 15. Cleanup phải chạy trong finally hoặc try-with-resources

Với resource có `AutoCloseable`, dùng try-with-resources để đóng trên đường thành công, exception và cancellation:

```java
Result process(Request request) throws Exception {
    try (InputStream input = openInput(request);
         OutputStream output = openOutput(request)) {
        return transform(input, output);
    }
}
```

Khi block kết thúc, resource được đóng theo thứ tự ngược khai báo. Nếu xử lý đã ném exception và `close()` cũng ném exception, exception cleanup được gắn suppressed vào lỗi chính.

Với lease không triển khai `AutoCloseable`, dùng `try/finally` hoặc tạo wrapper `AutoCloseable` để giảm nguy cơ quên release. Không gọi release trong nhiều nhánh độc lập mà không có exactly-once guard.

## 16. Caller timeout nhưng worker vẫn chạy: ai giữ permit?

Đây là lỗi phổ biến gây vượt concurrency limit:

1. Caller acquire semaphore permit.
2. Caller submit task và đợi 200 ms.
3. Caller timeout, trả permit trong `finally`.
4. Worker vẫn chạy thêm 2 giây vì không phản ứng với interrupt.
5. Request mới acquire permit vừa được trả, trong khi task cũ vẫn giữ buffer/socket.

Kết quả là số operation thực tế đang chạy vượt giới hạn permit. Giới hạn chỉ đúng nếu permit gắn với resource owner và chỉ release sau khi worker dừng/cleanup hoàn tất.

Nếu caller chỉ chịu trách nhiệm chờ kết quả, caller không nên sở hữu permit của task sau khi đã chuyển ownership. Task giữ lease trong `try/finally`; caller cancel task và ngừng chờ, còn lease chỉ được trả khi task thực sự kết thúc.

Nếu worker không thể dừng ngay, hệ thống vẫn phải tính nó là in-flight. Có thể từ chối công việc mới hoặc chờ resource; không giả định timeout làm capacity lập tức khả dụng.

## 17. Task bị cancel trước khi bắt đầu

Khi submit task, ứng dụng có thể reserve buffer, byte budget hoặc semaphore permit trước. Nếu executor reject hoặc Future bị cancel khi task còn nằm trong queue, code trong thân task chưa chạy và `finally` của task không thể release reservation.

Hãy xác định rõ trạng thái ownership:

```text
Caller owns reservation
        |
        +-- submit rejected/cancelled before start --> caller releases
        |
        +-- task starts and accepts ownership ------> task releases in finally
```

Race giữa cancel và task start cần được giải quyết bằng state machine/atomic ownership transfer. Không để cả caller và task cùng release, cũng không để cả hai cùng nghĩ bên kia sẽ release.

Với `ThreadPoolExecutor`, `remove(task)` hoặc `purge()` có thể giúp loại task đã cancel khỏi queue, nhưng cần kiểm tra semantics và không dựa vào chúng thay cho ownership cleanup. Queue bounded và rejection handler vẫn cần thiết để backlog không tăng vô hạn.

## 18. Cancellation trong pipeline nhiều bước

Một pipeline streaming có thể gồm đọc socket, decode, transform, ghi file và upload. Khi deadline hết:

1. Ngừng yêu cầu/đọc chunk mới từ producer.
2. Đánh dấu cancellation để các stage CPU-bound dừng ở checkpoint.
3. Cancel future/operation con đang chờ.
4. Đóng stream/channel thuộc pipeline để unblock I/O khi phù hợp.
5. Chờ child task dừng trong một grace period hữu hạn.
6. Release buffer, reference count và byte budget sau consumer cuối cùng.
7. Xóa queue entry hoặc buffer chưa xử lý.
8. Trả worker/connection permit khi resource thực sự đã được thu hồi.

Nếu pipeline có buffer chuyển giữa các stage, producer không được tái sử dụng buffer trước khi consumer cuối cùng hoàn tất. Với reference-counted buffer, mỗi lần retain/chuyển ownership phải có release tương ứng.

Không xóa queue và release mọi buffer ngay khi parent timeout nếu worker vẫn đang đọc buffer đó. Cancellation cần phối hợp với ownership, không chỉ đổi một boolean chung.

## 19. Graceful cancellation và hard stop policy

Cleanup có thể mất thời gian, đặc biệt khi driver hoặc native library phản hồi chậm. Có thể định nghĩa hai mốc:

- **Cancellation grace period:** khoảng thời gian cho operation dừng hợp tác, hoàn tất rollback và close resource.
- **Hard deadline:** thời điểm service không thể tiếp tục giữ worker/resource cho operation đó.

Sau grace period, hệ thống có thể đóng resource thuộc operation hoặc đánh dấu connection/native handle cần eviction nếu contract cho phép. Không có một cách an toàn chung để cưỡng bức dừng Java thread đang chạy code tùy ý.

Với task không thể dừng, cần giới hạn số lượng task treo, cô lập executor/bulkhead và cảnh báo. Restart process có thể là biện pháp cuối cùng cho resource không thể phục hồi, nhưng không thay thế cleanup và idempotency ở cấp nghiệp vụ.

## 20. Timeout và retry phải dùng chung deadline

Nếu một operation có deadline 2 giây, không nên thực hiện ba lần retry, mỗi lần timeout 2 giây, rồi kết luận tổng thời gian là 2 giây. Mọi attempt, backoff và cleanup đều tiêu thụ cùng một budget.

Ví dụ:

```text
Deadline tổng: 2.000 ms
Attempt 1:     500 ms
Backoff:       100 ms
Attempt 2:     600 ms
Backoff:       150 ms
Attempt 3:     400 ms
Cleanup:       100 ms
----------------------
Tổng:        1.850 ms
```

Nếu còn 150 ms, attempt tiếp theo chỉ được bắt đầu nếu có thể hoàn thành trong budget còn lại và vẫn chừa thời gian cleanup. Không schedule retry có thời điểm đến sau deadline.

Cancellation do caller không còn quan tâm thường không nên retry. Timeout của một attempt có thể retry nếu lỗi transient, operation idempotent và còn retry budget/deadline. Timeout không chứng minh remote side effect chưa xảy ra.

## 21. Không retry khi kết quả remote không rõ

Một HTTP call có thể đã được server xử lý nhưng response bị mất. Client timeout và cancel connection không thể chứng minh server chưa commit side effect.

Trước khi retry:

- Phân biệt timeout trước khi gửi request và timeout sau khi request có thể đã tới server.
- Dùng idempotency key ổn định qua các attempt.
- Với operation có trạng thái, truy vấn trạng thái theo operation ID trước khi gửi lại.
- Nếu không thể xác định, dùng reconciliation/compensation thay vì retry mù.
- Không đổi idempotency key mỗi lần retry.

Đối với database, lỗi trong `commit()` có thể làm kết quả transaction không chắc chắn. Rollback best effort và close connection là cleanup; chúng không chứng minh commit chưa thành công.

## 22. Shutdown service cũng là một dạng cancellation

Khi service shutdown hoặc deploy:

1. Ngừng nhận request/task mới.
2. Ngừng nhận message mới hoặc pause consumer.
3. Đánh dấu deadline/cancellation cho operation còn active theo policy.
4. Chờ request/task hoàn tất trong grace period.
5. Cancel phần còn lại và close resource do service sở hữu.
6. Rollback transaction chưa hoàn tất nếu có thể.
7. Trả pool, executor, buffer allocator và network client theo dependency order.
8. Ghi nhận task/resource chưa dừng được trước khi process kết thúc.

Đóng connection pool trước khi worker đang dùng nó dừng có thể làm các task đang chạy lỗi giữa chừng. Thứ tự shutdown cần theo quan hệ ownership: dừng producer trước, drain/cancel consumer, chờ borrower trả resource rồi đóng pool.

## 23. Logging và metrics cho cancellation/cleanup

Theo dõi cả tín hiệu cancel và kết quả cleanup:

| Metric | Ý nghĩa |
|---|---|
| `operation_started_total` | Số operation bắt đầu |
| `operation_completed_total` | Số operation hoàn tất bình thường |
| `operation_timeout_total` | Số operation hết deadline |
| `operation_cancel_requested_total` | Số yêu cầu cancel được gửi |
| `operation_cancel_acknowledged_total` | Số operation xác nhận đã dừng |
| `operation_cancel_duration` | Thời gian từ cancel request đến khi dừng |
| `operation_still_running_after_timeout` | Task vẫn chạy sau khi caller timeout |
| `resource_cleanup_failure_total` | Số lỗi close/rollback/release |
| `resource_hold_duration` | Thời gian resource được giữ |
| `pool_active_after_cancel` | Resource active sau cancellation |
| `executor_cancelled_queue_tasks` | Task cancel còn nằm trong queue hoặc đã được loại bỏ |
| `interrupt_ignored_total` | Số worker không phản ứng với interrupt nếu đo được |

Log nên có request/operation ID, parent ID, deadline remaining, cancellation reason, child operation, resource type và cleanup result. Không log payload hoặc credential nhạy cảm.

Một chỉ số quan trọng là chênh lệch giữa `cancel_requested` và `cancel_acknowledged`. Nếu khoảng cách tăng, worker có thể bỏ qua interrupt, I/O không có timeout hoặc cleanup bị treo.

## 24. Kiểm thử cancellation và thu hồi tài nguyên

Một bộ test cần xác minh trạng thái resource sau timeout, không chỉ assert caller nhận `TimeoutException`:

1. CPU-bound task kiểm tra interrupt/token và dừng tại checkpoint.
2. Blocking queue/socket read thoát khi interrupt hoặc resource được đóng theo contract.
3. Future timeout gọi `cancel(true)` và worker cleanup trong `finally`.
4. CompletableFuture timeout không bị nhầm là source operation đã dừng.
5. Parent cancel lan truyền tới mọi child đang active.
6. Child register đồng thời với parent cancel vẫn nhận tín hiệu.
7. Caller timeout nhưng worker còn chạy thì permit chưa được release sớm.
8. Task bị cancel/reject trước khi bắt đầu vẫn release reservation.
9. Race giữa task start và cancel không gây double release hoặc leak.
10. HTTP body stream được đóng sau timeout/cancel.
11. JDBC query cancel/timeout/rollback được kiểm tra trên driver thực tế.
12. Cleanup exception được giữ dưới dạng suppressed và lỗi gốc không mất.
13. Retry không vượt deadline tổng và không retry cancellation không cần thiết.
14. Remote timeout với side effect không rõ được bảo vệ bằng idempotency.
15. Shutdown drain/cancel theo đúng dependency order.
16. Sau soak test, active lease/connection/thread không tăng dần sau nhiều lần timeout.

Dùng latch/barrier hoặc controllable fake operation để điều khiển chính xác thời điểm task start, acquire resource, timeout và cleanup. Tránh chỉ dùng `Thread.sleep()` vì test dễ flaky. Integration test phải dùng HTTP/JDBC client và driver gần với production để xác minh cancel semantics thực tế.

## 25. Những sai lầm thường gặp

- **Nghĩ timeout tự dừng task:** caller có thể ngừng chờ trong khi worker vẫn chạy. Gửi cancellation và đo thời điểm task dừng.
- **Chỉ cancel future ngoài cùng:** child I/O có thể tiếp tục. Giữ handle và lan truyền cancel xuống nguồn.
- **Coi `orTimeout()` là cancel nguồn:** future timeout không chứng minh network/database đã dừng. Gọi API cancel cụ thể.
- **Coi `CompletableFuture.cancel(true)` luôn interrupt worker:** CompletableFuture không nhất thiết sở hữu thread. Giữ handle tới operation nguồn.
- **Nuốt InterruptedException:** worker không thể shutdown/cancel. Truyền hoặc khôi phục interrupt.
- **Release permit khi caller timeout:** task vẫn chạy và giữ resource. Resource owner release sau cleanup thực tế.
- **Để task cancel trước start tự cleanup trong finally:** thân task chưa chạy nên finally không được gọi. Caller/coordinator cleanup reservation.
- **Đóng resource dùng chung từ timeout thread:** có thể làm hỏng operation khác. Chỉ owner đóng resource theo contract.
- **Chỉ cancel mà không close stream/statement:** blocking I/O có thể tiếp tục chờ. Dùng API timeout/cancel/close phù hợp.
- **Cleanup không giới hạn:** close/rollback có thể chậm. Có grace period, metric và policy xử lý resource không an toàn.
- **Retry sau mọi timeout:** remote side effect có thể đã hoàn tất. Dùng idempotency và reconciliation.
- **Cho child deadline dài hơn parent:** công việc tiếp tục sau khi request gốc hết hạn. Luôn lấy minimum remaining budget.
- **Truyền `nanoTime()` qua network:** clock domain không tương thích. Truyền timestamp/deadline có quy tắc rồi chuyển sang monotonic cục bộ.
- **Shutdown pool trước worker:** task đang chạy mất resource. Dừng producer, drain/cancel worker rồi đóng pool.

## 26. Checklist thiết kế

- Mỗi request có deadline tổng rõ ràng chưa?
- Child timeout có bị giới hạn bởi remaining parent deadline không?
- Deadline được đo bằng monotonic clock trong từng process chưa?
- Cancellation có handle/token để lan truyền tới child không?
- CPU loop có checkpoint kiểm tra interrupt/cancel không?
- Blocking I/O có timeout/cancel/close path phù hợp không?
- `Future` và `CompletableFuture` có được hiểu đúng semantics không?
- Resource owner có giữ lease đến khi task thực sự dừng không?
- Task bị cancel trước start/reject có cleanup reservation không?
- Race giữa cancel và ownership transfer có được xử lý exactly-once không?
- Stream, statement, connection, channel và buffer có cleanup đúng owner không?
- Rollback/close failure có được ghi nhận mà không che lỗi gốc không?
- Retry có dùng chung deadline và idempotency key không?
- Shutdown có dừng producer, drain/cancel worker rồi đóng pool theo thứ tự không?
- Metrics có phân biệt cancel requested, cancel acknowledged và cleanup failure không?
- Đã kiểm thử timeout/cancel trên client, driver và runtime thực tế chưa?

## 27. Kết luận

Timeout chỉ giới hạn thời gian chờ; cancellation mới là yêu cầu dừng công việc, còn cleanup là phần owner phải thực hiện để trả tài nguyên. Ba bước này cần được thiết kế cùng nhau. Deadline tổng phải được truyền xuống các operation con, timeout cục bộ không vượt remaining budget và cancellation phải đi theo cây operation.

Trong Java, interrupt và cancel thường mang tính cooperative. `Future.cancel(true)` có thể yêu cầu interrupt worker, nhưng `CompletableFuture.orTimeout()` hoặc `completeOnTimeout()` không tự bảo đảm operation nguồn đã dừng. Giữ handle tới HTTP/JDBC/I/O operation, dùng timeout/cancel API phù hợp và đóng resource do đúng owner quản lý.

Đặc biệt, caller timeout không có nghĩa worker đã kết thúc. Permit, buffer, connection và lease chỉ được release sau khi task thực sự dừng sử dụng chúng. Task bị cancel trước khi bắt đầu cần đường cleanup riêng; task đã chuyển ownership thì worker chịu trách nhiệm cleanup trong `finally`. Kết hợp deadline, cancellation propagation, idempotency, bounded grace period và metrics giúp timeout không biến thành rò rỉ tài nguyên hoặc concurrency vượt giới hạn.
