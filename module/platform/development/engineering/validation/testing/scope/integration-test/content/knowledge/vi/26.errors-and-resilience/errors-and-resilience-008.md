# Kiểm tra hủy yêu cầu khi công việc chưa hoàn thành

> **Chương:** Lỗi và khả năng phục hồi  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Định hướng:** Học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

Một người dùng gửi yêu cầu tạo báo cáo mất 40 giây, nhưng đóng tab sau 3 giây. Một reverse proxy ngắt kết nối vì timeout. Hoặc một HTTP client hết deadline trong khi server đã gửi lệnh thanh toán sang nhà cung cấp. Ở cả ba trường hợp, phía gọi **không còn chờ kết quả**, nhưng điều đó **không chứng minh công việc phía server đã dừng, database đã rollback hoặc tác dụng phụ ở hệ thống ngoài chưa xảy ra**.

Đây là lý do **kiểm tra hủy yêu cầu khi công việc chưa hoàn thành** là một bài kiểm thử tích hợp về *ranh giới* chứ không chỉ về exception handling: kết nối HTTP, thread hoặc reactive subscription, task trong executor, transaction PostgreSQL, outbound HTTP, message/outbox và tài nguyên đang mở có vòng đời khác nhau. Nếu chỉ gọi `future.cancel(true)` rồi assert `isCancelled()`, ta mới biết trạng thái của một handle trong JVM, chưa biết backend có ngừng tính toán, connection được trả về pool hay side effect đã commit.

Bài này dùng một dịch vụ **tạo bản tính giá vận chuyển** để minh họa: HTTP API nhận yêu cầu, gọi dịch vụ định giá bên ngoài, sau đó ghi PostgreSQL và có thể phát event từ outbox. Các kịch bản kiểm thử sẽ tách **hủy trước commit**, **hủy sau commit**, **đứt kết nối khi response đang stream**, **deadline của downstream**, **hủy tác vụ nền** và **khởi động lại khi chưa hoàn tất**. Mục tiêu là một hệ thống có hành vi được xác định và kiểm chứng, không hứa rằng mọi lần client mất kết nối đều được server phát hiện tức thời.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt client disconnect, HTTP timeout, explicit cancellation, `Future.cancel`, reactive cancellation và hủy một nghiệp vụ lâu dài.
2. Vẽ timeline từ lúc nhận request đến DB commit, outbox publish và gửi response; xác định **điểm không thể hoàn tác**.
3. Chọn chính sách **best-effort abort**, **cooperative cancellation**, **durable cancel request** hoặc **để công việc tiếp tục** tùy nghiệp vụ.
4. Truyền deadline/cancellation signal qua các lớp mà không suy rằng một HTTP socket đóng sẽ tự động rollback mọi transaction.
5. Giải thích `Thread.interrupt`, `Future.cancel(true)`, `CompletableFuture.cancel`, `DeferredResult`, `StreamingResponseBody` và Reactor `CANCEL` đúng phạm vi.
6. Thiết kế PostgreSQL transaction để một yêu cầu bị hủy **trước commit** không tạo business row, và một yêu cầu đã commit không bị coi là chưa xảy ra.
7. Xác minh timeout, retry, idempotency key và trạng thái `UNKNOWN` khi outbound HTTP có thể đã được provider xử lý.
8. Tạo JUnit 5/Spring TestContext/PostgreSQL Testcontainers tests với latch và fault injection tất định thay vì dựa vào `Thread.sleep`.
9. Kiểm tra hủy HTTP thật qua `RANDOM_PORT`, đóng response stream, xử lý I/O cancellation và release connection/thread.
10. Tách test Reactive/`StepVerifier.thenCancel()`, Kafka/outbox, S3 multipart và task executor theo bằng chứng chúng thật sự tạo ra.
11. Đánh giá HTTP status, DB state, open resources, in-flight tasks, metrics và residual risks sau cancellation.

## 1. Bài toán xuyên suốt và những ranh giới thực thi

Giả sử API:

```http
POST /api/quotes
Idempotency-Key: quote-command-7d4a
Content-Type: application/json

{"orderId":"56d552fa-b9c8-4b54-8424-4ecdbd0c7736","destination":"HCM"}
```

Đường xử lý:

```mermaid
flowchart LR
    C["Client / reverse proxy"] --> A["Spring Boot API"]
    A --> S["Quote service / deadline"]
    S --> H["External pricing HTTP"]
    S --> DB[("PostgreSQL: quotes + outbox")]
    DB --> P["Outbox publisher"]
    P --> K[("Kafka")]
    A --> R["HTTP response"]
```

Có ít nhất **sáu mốc**:

| Mốc | Sự kiện | Điều được chứng minh | Điều chưa được chứng minh |
|---|---|---|---|
| T0 | HTTP request đến | Server có thể bắt đầu xử lý | Không có side effect nào chắc chắn đã xảy ra |
| T1 | Service bắt đầu gọi pricing | Outbound attempt được khởi tạo | Provider đã nhận và xử lý chưa? |
| T2 | Provider trả giá hợp lệ | Có dữ liệu để tính quote | Local DB đã commit chưa? |
| T3 | Transaction INSERT quote + outbox | SQL được thực thi trong transaction | Transaction có thể rollback |
| T4 | PostgreSQL COMMIT thành công | Quote/outbox đã có hiệu lực bền vững theo DB contract | Client đã nhận response hay Kafka đã nhận event chưa? |
| T5 | HTTP 201 response gửi thành công ở phía server | Server ghi ra response transport | Client đã đọc đủ hoặc lưu kết quả chưa? |

Người dùng có thể đóng kết nối **giữa bất kỳ hai mốc nào**. Đóng trước T4 *có thể* dẫn đến rollback nếu application nhận được tín hiệu hủy kịp thời và thực hiện policy đó. Đóng sau T4 **không thể** biến một DB commit thành chưa từng xảy ra; lúc ấy client cần truy vấn kết quả theo `Idempotency-Key` hoặc một operation ID.

## 2. Phân biệt các khái niệm “hủy”

| Tình huống | Ai khởi phát? | Server có luôn nhận tín hiệu ngay? | Kết quả mong muốn |
|---|---|---|---|
| Client đóng tab/socket | HTTP client | **Không**; server có thể chỉ thấy khi read/write | Theo business policy, giải phóng tài nguyên khi phát hiện |
| Client cancel HTTP request | HTTP client/SDK | Tùy transport HTTP/1.1, HTTP/2 và framework | Ngừng chờ, cố hủy I/O nếu hỗ trợ |
| Proxy trả 504/đóng upstream | Reverse proxy | Không đồng nhất với cancel method phía server | Server deadline/cleanup riêng |
| Server request timeout | Servlet async handler hoặc filter | Framework có callback/exception theo API | Dừng/cancel hợp tác, trả lỗi nếu còn gửi được |
| Outbound HTTP timeout | HTTP client ở server | Biết attempt hết hạn, **không biết chắc provider đã làm gì** | Retry/reconcile theo idempotency |
| `Future.cancel(true)` | Application | Gửi yêu cầu interrupt nếu task đang chạy; không bảo đảm task kết thúc | Code kiểm tra interrupt và cleanup |
| `CompletableFuture.cancel(true)` | Application | Có thể chỉ complete future ở trạng thái canceled; không mặc định interrupt supplier | Cần cơ chế hủy task/I/O thật |
| Reactor subscription cancel | Subscriber | Operator có cancellation signal, phụ thuộc các nguồn/bridge | Dispose tài nguyên và không emit thêm downstream |
| `DELETE /operations/{id}` hoặc POST cancel | Người dùng/điều phối | **Có một command HTTP rõ** để ghi bền vững | Operation state machine và chống race |
| Process kill / node shutdown | Hạ tầng | Java `finally` không được bảo đảm khi bị kill đột ngột | Lease/timeout/recovery sau restart |

### Hủy xử lý khác hủy kết quả trả về

Một request có thể bị cancel trên **client** nhưng backend tiếp tục chạy đến T4. Một response có thể bị cắt sớm trong khi DB đã commit. Ngược lại, server có thể hoàn tất việc tính toán mà không thể gửi response vì connection đã đóng. Test phải ghi rõ **ta muốn hủy cái gì**: transport, computation, operation, external attempt, hay việc publish side effect.

### Không suy trạng thái tác vụ từ HTTP status

- `408 Request Timeout` liên quan request không hoàn tất trong thời hạn theo cách server xử lý.
- `504 Gateway Timeout` thường do gateway/proxy không nhận phản hồi upstream kịp thời.
- `503 Service Unavailable` có thể là overload/dependency down theo policy, không tự nói công việc đã rollback.
- `499` là mã **phi chuẩn** thường xuất hiện trong một số log reverse proxy cho client closed request; không phải mã HTTP ứng dụng có thể tin là đã gửi tới client.
- Khi client đã đóng kết nối, server có thể **không gửi được bất kỳ response status** nào. Không nên viết integration test yêu cầu client nhận `499` từ Spring Boot.
- Với explicit cancellation của operation lâu dài, API có thể trả `202 Accepted` cho yêu cầu hủy, còn kết quả terminal `CANCELLED`/`COMPLETED` được truy vấn sau; mã cụ thể thuộc contract.

## 3. Chọn chính sách theo tính chất nghiệp vụ

Không có một câu trả lời “cứ client ngắt là rollback” cho mọi hệ thống.

| Loại việc | Chính sách thường hợp lý | Vì sao |
|---|---|---|
| Tìm kiếm/GET tính toán tốn CPU chưa có side effect | Best-effort cooperative abort | Không nên lãng phí CPU khi người dùng không chờ |
| Truy vấn DB read-only chậm | Cancel query/deadline khi transport/driver hỗ trợ | Trả connection, hạn chế load |
| Báo giá chưa commit | Có thể rollback khi explicit cancel/deadline trước commit | Không công bố kết quả chưa cần |
| Tạo đơn hàng sau khi commit | Không “undo” chỉ vì response bị mất | Dùng idempotency/result lookup/compensating command |
| Payment capture/refund | Không tự đảo giao dịch bằng cách cắt socket | Kết quả provider có thể đã xảy ra; cần status/reconciliation |
| Job xuất báo cáo 10 phút | Durable operation có state + cancel endpoint | Client có thể quay lại; không buộc job sống theo HTTP connection |
| Kafka consumer xử lý event | Ack/retry theo broker, không phụ thuộc người gọi HTTP cũ | Operation đã thành background work |
| S3 multipart upload | Abort phiên multipart nếu chưa complete, cleanup pending parts | Storage multipart có lifecycle độc lập |

**Nguyên tắc:** policy cancellation cần được thể hiện trong acceptance criteria: trước commit thì outcome gì, sau commit thì outcome gì, release tài nguyên trong deadline nào, và trạng thái nào client có thể hỏi lại.

## 4. Vòng đời của một yêu cầu đã hủy

Với tác vụ ngắn, có thể chỉ dùng cancellation signal trong bộ nhớ. Với tác vụ dài hoặc nhiều worker, nên có **durable state machine**:

```mermaid
stateDiagram-v2
    [*] --> PENDING: nhận command
    PENDING --> RUNNING: worker claim
    PENDING --> CANCELLED: cancel before work
    RUNNING --> CANCEL_REQUESTED: explicit cancel
    RUNNING --> COMPLETED: commit thành công
    RUNNING --> FAILED: lỗi không hồi phục
    CANCEL_REQUESTED --> CANCELLED: cleanup/rollback xong
    CANCEL_REQUESTED --> COMPLETED: đã qua điểm commit
    CANCEL_REQUESTED --> FAILED: lỗi cần điều tra
    CANCELLED --> [*]
    COMPLETED --> [*]
    FAILED --> [*]
```

`CANCEL_REQUESTED` là **ý định**; `CANCELLED` chỉ được ghi khi task thực sự đạt điều kiện hủy của contract. Nếu side effect đã commit, operation có thể kết thúc `COMPLETED` dù client đã yêu cầu cancel. Muốn đảo tác dụng phụ cần một **compensating operation** (ví dụ refund/cancel order) có danh tính và audit riêng.

### Race: cancel đến đồng thời với commit

```text
Worker A                     Client B
read state=RUNNING           request CANCEL
perform business write      write state=CANCEL_REQUESTED?
COMMIT?                     response "cancellation accepted"?
```

Không thể giải quyết race chỉ bằng `if (cancelled)` trong Java nếu có nhiều JVM/DB transactions. Cần định nghĩa **linearization point**: ví dụ transaction kiểm tra `cancel_requested` dưới row lock/version, ghi business state và terminal outcome cùng một transaction; cancel command cập nhật state với điều kiện tương ứng. Với nhiều worker/lease, thêm fencing/ownership. Test cả hai thứ tự cancel-wins và commit-wins.

### Idempotency và terminal states

Lặp lệnh cancel hai lần không được xóa dữ liệu hai lần. `GET /operations/{id}` trả terminal result khi đã hoàn tất, không dùng “HTTP disconnect” làm nguồn duy nhất của sự thật. Một cancel operation có thể trả `409 Conflict` hoặc state hiện tại nếu đã COMPLETED tùy API contract, nhưng không được tự sửa COMPLETED thành CANCELLED để làm người dùng hài lòng.

## 5. Deadline propagation: hạn chót chứ không chỉ timeout rời rạc

Một request có budget 2 giây không nên lần lượt dùng ba outbound clients với mỗi timeout 2 giây và retry nhiều lần, vì tổng thời gian có thể vượt request budget rất xa.

```mermaid
flowchart LR
    REQ["Incoming deadline T+2s"] --> S["Business service"]
    S --> H["Pricing HTTP: <= remaining budget"]
    S --> DB["PostgreSQL: statement/transaction budget"]
    S --> Q["Outbox/job deadline policy"]
```

Mỗi tầng tính `remaining = deadline - now` rồi chọn timeout phù hợp, có upper cap để bảo vệ tài nguyên. Nếu budget còn 0, **không bắt đầu outbound attempt mới**. Deadline phải được đồng bộ bằng một monotonic clock trong cùng process khi đo elapsed duration; khi truyền qua process khác, cần hợp đồng timestamp/relative timeout, clock-skew policy và không tin client-supplied deadline tùy ý.

### Một helper Deadline đơn giản

```java
import java.time.Duration;

public final class RequestDeadline {
    private final long stopAtNanos;

    private RequestDeadline(long stopAtNanos) {
        this.stopAtNanos = stopAtNanos;
    }

    public static RequestDeadline after(Duration budget) {
        if (budget.isNegative() || budget.isZero()) {
            throw new IllegalArgumentException("budget");
        }
        return new RequestDeadline(
            System.nanoTime() + budget.toNanos());
    }

    public Duration remaining() {
        long nanos = stopAtNanos - System.nanoTime();
        return Duration.ofNanos(Math.max(0L, nanos));
    }

    public void throwIfExpired() {
        if (remaining().isZero()) {
            throw new RequestAbortedException("Deadline exceeded");
        }
    }
}

final class RequestAbortedException
        extends RuntimeException {
    public RequestAbortedException(String message) {
        super(message);
    }
}
```

Code trên là **minh họa in-process**; `System.nanoTime()` không phải Unix timestamp và không thể serialize sang process khác. Với deadline rất lớn/cộng overflow, cần kiểm tra budget cap; với framework có context/deadline native, ưu tiên dùng abstraction của framework để propagate qua I/O và callbacks.

### Timeout không phải cancellation đã hoàn tất

Một `TimeoutException` của client chỉ nói **hạn đợi đã hết**. Server-side task/SQL query có thể vẫn đang chạy. Thử nghiệm phải có **terminal cleanup oracle** (transaction rollback, task completed, connection released) bên cạnh việc client nhận timeout.

## 6. Cooperative cancellation trong Java: tín hiệu phải được quan sát

Với một tác vụ compute hoặc business service, cách dễ kiểm thử là dùng một token có trạng thái, được truyền theo **operation attempt** chứ không dùng biến global cho cả ứng dụng.

```java
import java.util.concurrent.CancellationException;
import java.util.concurrent.atomic.AtomicBoolean;

public final class CancellationSignal {
    private final AtomicBoolean requested = new AtomicBoolean();

    public boolean cancel() {
        return requested.compareAndSet(false, true);
    }

    public boolean isCancellationRequested() {
        return requested.get();
    }

    public void check() {
        if (requested.get() || Thread.currentThread().isInterrupted()) {
            throw new CancellationException(
                "Operation cancelled before commit");
        }
    }
}
```

Ứng dụng gọi `signal.check()` ở các **điểm có ý nghĩa**: trước outbound request, sau khi nhận response và đặc biệt **trước business commit**. Chạy compute loop dài phải kiểm tra định kỳ; không thể yêu cầu Java tự dừng code không hợp tác.

### Vì sao `interrupt` không đủ?

- `Thread.interrupt()` đặt cờ interrupt; nhiều phương thức blocking hỗ trợ nó bằng cách ném `InterruptedException`, nhưng **không phải tất cả network/socket/JDBC drivers** đều dừng ngay.
- Nếu catch `InterruptedException`, hãy cleanup và thường khôi phục cờ bằng `Thread.currentThread().interrupt()` khi không propagate trực tiếp.
- Không dùng `Thread.stop()`; nó có thể dừng giữa invariant critical section và gây hỏng state.
- `Future.cancel(true)` **yêu cầu** interrupt task chạy trên executor khi có thể; một task bỏ qua interrupt vẫn có thể tiếp tục business side effects.
- `CompletableFuture.cancel(true)` theo JDK implementation đánh dấu future canceled; cờ `mayInterruptIfRunning` không bắt buộc điều khiển luồng computation bên dưới. Dùng cancellation token/handle I/O thực nếu mục tiêu là dừng công việc.
- Nếu task giữ một DB transaction rồi thread bị interrupt, cần kiểm tra transaction manager có rollback khi exception thoát; **cờ interrupt một mình không rollback** transaction.

### Ví dụ lặp tính toán có điểm hủy

```java
long evaluateQuotes(
        java.util.List<Long> prices, CancellationSignal signal) {
    long sum = 0;
    int index = 0;
    for (long value : prices) {
        if ((index++ & 255) == 0) {
            signal.check();
        }
        sum = Math.addExact(sum, value);
    }
    signal.check();
    return sum;
}
```

Đoạn code thực hiện bounded periodic checks. **Nó không bảo đảm hủy đúng tại nanosecond được yêu cầu**, mà bảo đảm ở điểm check tiếp theo; test có thể tạo hàng triệu items và yêu cầu task dừng trong **một deadline hợp lý** sau khi signal được bật.

## 7. Sở hữu tài nguyên: cancellation phải đóng đúng thứ

| Resource | Điểm mở | Khi cancel/failure cần làm | Điều không nên làm |
|---|---|---|---|
| `InputStream` đọc file/S3 | Storage adapter | `close`/`abort` phù hợp SDK, release handle | Chờ GC/Finalizer |
| `OutputStream` của HTTP response | Servlet container | Để container quản lý, callback kết thúc | Đóng shared response stream tùy tiện |
| `ResponseInputStream` AWS S3 SDK | `getObject` | `close`/`abort` theo HTTP transport và trạng thái đọc | Bỏ response chưa đóng khi client disconnect |
| HTTP client response body | Outbound client adapter | Consume/close hoặc dispose/cancel theo framework | Giữ leased connection trong pool |
| JDBC Connection | Transaction manager/DataSource | Rollback/kết thúc transaction, release connection | Giữ connection qua async task dài |
| JPA persistence context | Framework scope | Không truyền lazy entity sang thread bất đồng bộ | Để async task đọc context đã close |
| Executor `Future` | Executor owner | Hủy/complete, release task capacity | Gọi cancel rồi coi work đã ngừng |
| Reactor `DataBuffer` | Reactor/Netty source | Dùng operator hỗ trợ discard/release đúng | Giữ pooled buffer sau cancel |
| Kafka consumer/ack | Spring Kafka container | Theo ack/retry policy sau commit | Ack trước business transaction |
| Multipart upload S3 | S3 API | Abort unfinished multipart, lifecycle cleanup | Giả process kill sẽ chạy `finally` |

**Một nguyên tắc kiểm thử:** nếu tài nguyên là đối tượng đóng được, đo **close được gọi**; nếu là tài nguyên hệ thống, đo thêm pool/FD/connection active; nếu nó đã tạo side effect bền vững, đo trạng thái sau transaction/recovery. Metric `activeRequests=0` có thể vẫn “xanh giả” nếu ứng dụng decrement counter mà quên đóng stream.

### Mẫu `try/finally` cho công việc có token

```java
void importStream(
        java.io.InputStream input,
        CancellationSignal cancel,
        java.nio.file.Path root,
        java.nio.file.Path publishedPath) throws java.io.IOException {
    java.nio.file.Path temp = null;
    boolean published = false;
    try (input) {
        temp = java.nio.file.Files.createTempFile(
            root, ".ingest-", ".part");
        try (var target = java.nio.file.Files.newOutputStream(temp)) {
            byte[] buffer = new byte[64 * 1024];
            int n;
            while ((n = input.read(buffer)) != -1) {
                cancel.check();
                if (n > 0) target.write(buffer, 0, n);
            }
        }
        cancel.check();
        // Đích do server sinh, ở cùng filesystem và key duy nhất.
        java.nio.file.Files.move(
            temp, publishedPath,
            java.nio.file.StandardCopyOption.ATOMIC_MOVE);
        published = true;
    } finally {
        if (!published && temp != null) {
            java.nio.file.Files.deleteIfExists(temp);
        }
    }
}
```

**Đây là ví dụ cancellation/cleanup ở filesystem**, chưa bao gồm xác minh checksum, quota và DB metadata. Nó ghi temp, đóng output, kiểm tra signal trước publish rồi dùng `ATOMIC_MOVE` (chỉ khả thi khi filesystem hỗ trợ); nếu move thất bại thì cleanup temp, không fallback âm thầm sang copy non-atomic. `publishedPath` phải do server tạo, không lấy trực tiếp từ filename client. Input được đóng kể cả khi cấp phát temp thất bại. **Vẫn có race** giữa `cancel.check()` và lệnh publish: signal đến sau check có thể không ngăn move. Nếu cần cancel-wins tuyệt đối, phải định nghĩa linearization point/state transaction và compensate sau publish. Với process kill, `finally` **không được bảo đảm** chạy: phải có cleanup/reconciler theo upload/job ID.

## 8. Spring MVC đồng bộ: client disconnect không phải `InterruptedException`

Với controller Spring MVC đồng bộ:

```java
@PostMapping("/api/quotes")
ResponseEntity<QuoteResponse> create(
        @RequestBody QuoteRequest request) {
    QuoteResponse quote = quoteService.create(request);
    return ResponseEntity.status(201).body(quote);
}
```

Nếu client đóng connection khi `quoteService.create(...)` còn đang chờ một blocking HTTP client, servlet thread **có thể tiếp tục chạy**. Server thường chỉ phát hiện disconnect khi cố đọc request body còn thiếu hoặc ghi response. Việc proxy trả 504 cũng không mặc định interrupt worker đang chạy. Vì vậy:

1. Không đặt mục tiêu hủy transactional business side effect chỉ dựa vào socket close khi framework không bảo đảm tín hiệu.
2. Dùng deadline server-side và timeout cho downstream để giới hạn work.
3. Nếu nghiệp vụ cần hủy chắc chắn, cung cấp **explicit cancellation command** có durable state.
4. Với tác vụ dài, xem xét chuyển sang `202 Accepted + operationId` và worker nền có quyền hủy, thay vì giữ request socket 10 phút.
5. Nếu callback nhận `IOException` khi ghi response, cần cleanup output/resource; nhưng DB có thể đã commit, không tự thử lại transaction như thể chưa thành công.

### Blocking I/O bên ngoài phải có timeout riêng

`RestClient`/`RestTemplate`, Apache HTTP Client hoặc JDK `HttpClient` có timeout/connect/read semantics khác nhau. Cấu hình request/response deadline ở đúng client adapter, tránh một blocking read giữ servlet thread vô hạn. Một request timeout ném exception không nói provider chưa nhận lệnh; với POST có side effect dùng idempotency/reconciliation.

## 9. Spring MVC bất đồng bộ: `DeferredResult` và sự kiện hoàn tất

`DeferredResult<T>` cho phép request thread trở lại servlet container trong khi một executor xử lý nền. Nó có callbacks liên quan timeout/error/completion, nhưng **không có một callback “client disconnect chắc chắn và kịp thời trong mọi tình huống”** cho mọi Servlet container/transport.

Ví dụ một adapter **test-oriented** sở hữu handle hủy:

```java
import java.util.concurrent.CancellationException;
import java.util.concurrent.Future;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.context.request.async.DeferredResult;

@RestController
class AsyncQuoteController {
    private final java.util.concurrent.ExecutorService workers;
    private final QuoteService service;

    AsyncQuoteController(
            java.util.concurrent.ExecutorService workers,
            QuoteService service) {
        this.workers = workers;
        this.service = service;
    }

    @GetMapping("/api/quotes/preview")
    DeferredResult<ResponseEntity<QuoteResponse>> preview() {
        var result =
            new DeferredResult<ResponseEntity<QuoteResponse>>(2_000L);
        var cancel = new CancellationSignal();

        Future<?> work = workers.submit(() -> {
            try {
                QuoteResponse quote = service.preview(cancel);
                result.setResult(ResponseEntity.ok(quote));
            } catch (CancellationException e) {
                // Không giả định response còn gửi được.
                result.setErrorResult(e);
            } catch (Exception e) {
                result.setErrorResult(e);
            }
        });

        result.onTimeout(() -> {
            cancel.cancel();
            work.cancel(true);
            result.setErrorResult(
                new RequestAbortedException("Preview timed out"));
        });

        result.onError(error -> {
            cancel.cancel();
            work.cancel(true);
        });

        // onCompletion cũng chạy sau xử lý thành công;
        // không dùng nó để tuyên bố "client đã cancel".
        result.onCompletion(() -> {
            // Idempotent release of per-request handles/metrics.
        });
        return result;
    }
}
```

**Điều kiện:** Đây là khung minh họa cần `QuoteService`, `QuoteResponse`, bean `ExecutorService` có kích thước/queue/teardown giới hạn, MVC async configuration, exception handler mapping và kiểm thử thực tế với Servlet container đang dùng. `onError` và `onTimeout` được gọi theo Spring MVC async lifecycle; network disconnect có thể không kích hoạt chúng ngay khi công việc không đụng socket. `setResult`/`setErrorResult` có thể không thắng cuộc đua nếu request đã hoàn tất; phải chịu được return false/ignored và không coi response là delivery receipt.

### Các điểm dễ mắc

- `onCompletion` chạy cả khi hoàn tất bình thường: không đếm mọi completion là cancellation.
- `work.cancel(true)` không chứng minh I/O đang chạy đã dừng; service phải hợp tác và client adapter có timeout.
- Một `Future` đã được cancel có thể có `isDone=true` trong khi task bỏ qua interrupt và vẫn đang chạy. Dùng separate completion probe/active worker metric.
- Không để `ExecutorService` tự sinh hàng nghìn threads cho mỗi request.
- Không giữ một `@Transactional` ở request thread rồi đợi worker thread dùng transaction đó: transaction context không tự di chuyển sang executor thread.

## 10. `StreamingResponseBody`: hủy giữa lúc gửi response

`StreamingResponseBody` được dùng khi GET trả một file hoặc report dài và viết body trong asynchronous task. Đường hủy thường được quan sát **khi viết output stream**.

```java
import java.io.InputStream;
import java.io.IOException;
import org.springframework.http.ResponseEntity;
import org.springframework.web.servlet.mvc.method.annotation.StreamingResponseBody;

ResponseEntity<StreamingResponseBody> streamReport(String reportKey) {
    StreamingResponseBody body = output -> {
        try (InputStream source = reportStore.open(reportKey)) {
            byte[] buffer = new byte[64 * 1024];
            int n;
            while ((n = source.read(buffer)) != -1) {
                if (n > 0) {
                    output.write(buffer, 0, n);
                    output.flush();
                }
            }
        }
        // Container sở hữu HTTP output stream: không close tùy ý.
    };

    return ResponseEntity.ok().body(body);
}
```

Khi client abort, `output.write`/`flush` **có thể** ném `IOException`; `try` đóng `source`. Nhưng server **không thể đổi 200 thành JSON lỗi** khi headers/body đã gửi một phần. Cần metric `stream_aborted`, bytes sent/attempted, active stream counter và caller-side checksum. Không tạo job khác để “retry” một response đang đóng; client có thể gọi lại GET hoặc dùng HTTP Range theo contract.

### Kiểm thử phải có hai lớp

1. **Deterministic callback test:** truyền `OutputStream` chủ động ném `IOException` sau N bytes; assert nguồn được đóng trong `finally`. Test này kiểm tra Java cleanup logic, không chứng minh TCP behavior.
2. **Real HTTP test:** `@SpringBootTest(RANDOM_PORT)`, client nhận một đoạn body rồi đóng stream/socket; đợi bằng latch/metrics để quan sát callback dừng và close. Không chỉ assert client gọi `close`: đó là hành động phía client, **không phải bằng chứng server đã thấy nó**.

Nếu server đang blocking đọc S3 mà client đã đóng socket, phát hiện abort có thể đến muộn tới khi có một write tiếp theo. Do đó cần storage read timeout và bounded executor, không chỉ dựa vào callback.

## 11. Spring WebFlux: subscription cancellation là tín hiệu rõ hơn, nhưng không là rollback toàn hệ thống

Trong một pipeline Reactor, khi subscriber `cancel()`, upstream operators thường nhận cancellation và có thể dispose tài nguyên hoặc dừng phát dữ liệu. Khác MVC đồng bộ, **mô hình subscription** cho phép kiểm tra cancellation như một sự kiện trong cùng pipeline. Tuy nhiên nếu bạn bọc một thư viện blocking không biết cancel, I/O vẫn có thể chạy đến timeout.

### Ví dụ có resource lifecycle gắn với subscription

```java
import java.util.concurrent.atomic.AtomicBoolean;
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;

AtomicBoolean cancelled = new AtomicBoolean();
AtomicBoolean cleaned = new AtomicBoolean();

Flux<Integer> stream = Flux.<Integer>create(sink -> {
    sink.onCancel(() -> cancelled.set(true));
    sink.onDispose(() -> cleaned.set(true));
    sink.next(1);
    // Không gọi complete: subscriber chủ động cancel.
}).doFinally(signal -> {
    if (signal == SignalType.CANCEL) {
        cancelled.set(true);
    }
});
```

Test bằng `reactor-test`:

```java
import reactor.test.StepVerifier;
import static org.assertj.core.api.Assertions.assertThat;

StepVerifier.create(stream)
    .expectNext(1)
    .thenCancel()
    .verify();

assertThat(cancelled.get()).isTrue();
assertThat(cleaned.get()).isTrue();
```

**Bằng chứng:** subscription thực đã nhận cancel và cleanup hooks chạy. **Chưa chứng minh:** Netty TCP connection đã đóng đúng thời điểm, R2DBC statement đang chạy đã cancel, một blocking HTTP call ngoài pipeline đã ngừng, hay DB commit bị rollback.

### Reactive resources phải có cleanup cho cancel/error/complete

`Flux.usingWhen(...)`/`Mono.usingWhen(...)` phù hợp khi một resource asynchronous cần cleanup theo **complete, error và cancel**. `doFinally` phù hợp cho metrics/cleanup callback nhưng không tự giải phóng pooled `DataBuffer` nếu bạn đã giữ reference và bỏ qua framework discard semantics. Với Spring WebFlux, nên dùng body handling chuẩn của WebClient/ServerResponse, xem kỹ ownership của `DataBuffer`; không giữ data buffers trong global list rồi ngừng subscriber mà quên release.

### Một anti-pattern khi bọc blocking code

```java
Mono.fromCallable(() -> blockingJdbcCall())
    .subscribeOn(Schedulers.boundedElastic());
```

`subscribeOn(boundedElastic())` chuyển blocking work sang worker pool để không khóa event loop, **không biến JDBC call thành cancellable I/O**. Nếu subscriber cancel trong khi query đang chạy, behavior phụ thuộc scheduler/driver, task interruption và JDBC query timeout. Với transactional DB mutation, giữ chính sách commit/rollback/idempotency; không suy subscriber cancel đồng nghĩa rollback.

### WebClient outbound cancellation

`WebClient` dùng reactive HTTP client có khả năng dispose subscription và giải phóng connection theo contract implementation. Nhưng một `POST` đã tới provider trước cancel **vẫn có thể commit remotely**. Dù application không còn nhận response, cần idempotency key/reconciliation cho mutation; còn với read-only GET, có thể tận dụng cancel để tiết kiệm network/pool.

## 12. PostgreSQL: cancellation trước commit khác sau commit

Một business transaction chỉ được rollback nếu nó **chưa commit** và exception/rollback được áp dụng đúng. Ví dụ:

```mermaid
sequenceDiagram
    participant T as Request worker
    participant PG as PostgreSQL
    participant C as Cancellation controller
    T->>PG: BEGIN
    T->>PG: INSERT quote Q
    C->>T: cancel signal
    T->>T: check cancellation => exception
    T->>PG: ROLLBACK
    PG-->>T: No committed Q
    Note over T,PG: Nếu COMMIT đã thành công trước cancel thì không undo được
```

### Spring `@Transactional` và unchecked cancellation exception

```java
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class QuoteTransactionService {
    private final JdbcTemplate jdbc;
    private final CancellationTestGate gate;

    public QuoteTransactionService(
            JdbcTemplate jdbc, CancellationTestGate gate) {
        this.jdbc = jdbc;
        this.gate = gate;
    }

    @Transactional
    public void createQuote(
            UUID commandId, CancellationSignal cancel) {
        cancel.check();
        jdbc.update("""
            INSERT INTO quotes(id, status)
            VALUES (?, 'CREATING')
            """, commandId);

        // Hook test-only: chờ sau INSERT nhưng trước COMMIT.
        gate.pauseBeforeCommit(commandId);

        cancel.check();
        jdbc.update("""
            UPDATE quotes
               SET status = 'READY'
             WHERE id = ?
            """, commandId);
        // Spring interceptor commit sau khi method return.
    }
}
```

**Điều kiện:** `CancellationTestGate` chỉ tồn tại trong test configuration và là no-op ở production (hoặc được inject qua interface với implementation no-op). Không bao giờ giữ DB transaction mở chờ người dùng hoặc một latch trong production. Hook chỉ tạo một **điểm lỗi tất định** cho integration test. `CancellationSignal.check()` ném `CancellationException` unchecked; Spring mặc định rollback cho unchecked exceptions khi transaction được áp dụng qua proxy.

### Vì sao phải kiểm tra transaction từ connection khác?

Nếu test cũng đánh dấu `@Transactional` và đọc SQL trong cùng transaction/thread, nó có thể thấy row chưa commit rồi suy sai rằng database đã lưu. Trong test này, business method chạy ở **worker thread riêng** với transaction riêng; JDBC từ JUnit thread khác (read committed) kiểm tra row không visible trong lúc paused, và sau cancellation/rollback row không tồn tại.

### Transaction chỉ bảo vệ một database local

Nếu `createQuote` gọi payment provider, gửi Kafka record hoặc ghi S3 giữa hai câu SQL, việc Spring rollback PostgreSQL **không undo side effect đó**. Transaction manager và resource ownership phải được nêu rõ; nếu hai datasources/transaction managers khác nhau, không được suy chúng tham gia cùng commit. Với event cần publish, dùng outbox row trong cùng PostgreSQL transaction rồi publisher xử lý sau.

## 13. Durable operation: so sánh cancel và commit bằng conditional update

Với operation chạy dài nhiều phút, chỉ giữ `CancellationSignal` trong RAM không đủ. Nếu pod restart, signal biến mất; worker mới phải quyết định có tiếp tục không dựa vào trạng thái lưu trong DB.

Schema minh họa:

```sql
CREATE TABLE operations (
    id UUID PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (
        status IN (
            'PENDING','RUNNING','CANCEL_REQUESTED',
            'CANCELLED','COMPLETED','FAILED')),
    cancel_requested BOOLEAN NOT NULL DEFAULT false,
    owner_token BIGINT NOT NULL DEFAULT 0,
    result_ref TEXT,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_operations_pending
    ON operations(status, updated_at);
```

### Cancel command

```sql
UPDATE operations
   SET cancel_requested = true,
       status = CASE
           WHEN status = 'RUNNING' THEN 'CANCEL_REQUESTED'
           WHEN status = 'PENDING' THEN 'CANCEL_REQUESTED'
           ELSE status
       END,
       updated_at = now()
 WHERE id = :operationId
   AND tenant_id = :authorizedTenantId
   AND status IN ('PENDING','RUNNING','CANCEL_REQUESTED')
RETURNING status, cancel_requested;
```

Nếu query trả 0 rows, cần phân biệt **không tồn tại/không có quyền/đã terminal**, theo disclosure policy. Một lệnh cancel không được sửa `COMPLETED` thành `CANCELLED`; người dùng phải nhận được trạng thái thực hoặc một command bù trừ.

### Worker terminal transition

Worker khi hoàn tất cần kiểm tra cả **ownership** và cancel state (ví dụ row-level lock/optimistic version), rồi transactionally quyết định:

```sql
UPDATE operations
   SET status = 'COMPLETED',
       result_ref = :resultRef,
       updated_at = now()
 WHERE id = :operationId
   AND owner_token = :myOwnerToken
   AND status = 'RUNNING'
   AND cancel_requested = false;
```

Chỉ khi `UPDATE` ảnh hưởng một row thì transition được chấp nhận theo policy này. Nếu 0 rows, cần đọc trạng thái và xử lý `CANCEL_REQUESTED`/mất lease/đã terminal; **không** vẫn gửi “completed” như thể transition thành công.

**Giới hạn của SQL trên:** Nếu worker đã tạo side effect không cùng transaction **trước** conditional update, một terminal cancel có thể đi cùng external effect đã xảy ra. Phải đặt business DB mutation và state transition cùng transaction khi có thể, hoặc tạo durable intent và reconciliation cho commit domains khác.

### Fencing khi lease hết hạn

Nếu worker A bị pause, lease hết hạn và worker B nhận cùng operation, A không được tiếp tục commit state cũ. `owner_token` tăng mỗi lần claim/lease transfer; mọi terminal update yêu cầu token của chủ hiện tại. Đây là một hướng giảm stale-owner writes ở PostgreSQL, nhưng external provider cũng cần idempotency hoặc cơ chế fencing riêng nếu nó chấp nhận calls từ cả A/B.

## 14. Outbound HTTP: timeout không cho biết provider đã làm gì

Kịch bản:

```mermaid
sequenceDiagram
    participant API as Quote API
    participant P as Pricing/Payment provider
    participant DB as PostgreSQL
    API->>P: POST /reserve, Idempotency-Key=cmd-123
    P->>P: Commit reservation
    Note over P,API: Response bị mất / client timeout
    API-->>API: TimeoutException
    API->>DB: Mark operation UNKNOWN/PENDING_RECONCILIATION
    API->>P: GET status by idempotency key (nếu hỗ trợ)
    P-->>API: Reservation already created
    API->>DB: Resolve final outcome
```

**Không retry một POST không idempotent chỉ vì thấy `SocketTimeoutException`.** Có hai nhánh:

- **Read-only / idempotent theo hợp đồng:** retry bounded với deadline tổng còn lại, chống retry storm.
- **Mutation có side effect:** sử dụng cùng idempotency key, provider status lookup và reconciliation; nếu provider không hỗ trợ, duy trì `UNKNOWN`/manual review thay vì báo CANCELLED chắc chắn.

### Ba cấp độ bằng chứng

| Test | Bằng chứng có | Chưa được chứng minh |
|---|---|---|
| Mock `PricingClient` ném timeout | Business error mapping khi timeout | HTTP request/connection/cancel đã xảy ra |
| WireMock/HTTP stub phục vụ chậm | Real HTTP client timeout/retry config, request headers | Provider production commit/side effect thực |
| Stub stateful ghi request đã được nhận rồi cắt response | Application retry/reconcile với same key, số logical effects | Những đặc tính live provider chưa mô phỏng |

Với client HTTP, timeouts thường gồm connection acquisition, connect, TLS handshake, response read, total call. Test phải bảo đảm lỗi được inject **sau request được nhận** nếu muốn chứng minh case “provider đã làm rồi nhưng response mất”, thay vì dừng stub trước khi server nhận bất kỳ byte nào.

### Deadline và retry không được nhân vô hạn

Nếu incoming deadline 2 giây, outbound `readTimeout=5s` và retry 3 lần, response có thể đến khi phía gọi đã bỏ. Cần truyền remaining budget, giới hạn số attempts và dùng retry/backoff chỉ cho transient failure thực. `Retry-After` của provider nếu dài hơn remaining budget phải dẫn tới deferred work/controlled failure, không ngủ giữ request thread vượt deadline.

## 15. Kafka/outbox: client cancel không có quyền xóa sự kiện đã commit

Giả sử API ghi quote + outbox trong một PostgreSQL transaction:

```sql
BEGIN;
INSERT INTO quotes(id, status) VALUES (:id, 'READY');
INSERT INTO quote_outbox(event_id, quote_id, type)
VALUES (:eventId, :id, 'QuoteReady');
COMMIT;
```

Sau commit, Kafka publisher có trách nhiệm phát event theo retry policy. Nếu client đóng connection đúng sau DB commit, không được xóa outbox chỉ để diễn giải request là “bị hủy”. Nếu nghiệp vụ cho phép hủy quote sau commit, đó là **một business command mới** (ví dụ `QuoteCancelled`) với transaction/outbox event khác, cần ordering/idempotency của consumer.

### Timeline sự cố

| Mốc cancel | Quote DB | Outbox | Kafka | Điều nên làm |
|---|---|---|---|---|
| Trước transaction | Chưa có | Chưa có | Không | Dừng tính toán, release resources |
| Giữa transaction, trước COMMIT | Rollback nếu policy/hook kịp | Rollback cùng transaction | Không do transaction này | Retry command có idempotency |
| Sau COMMIT, trước publisher | READY | Pending event | Chưa chắc | Trả outcome bằng query; publisher retry |
| Sau Kafka ack, trước response | READY | Có thể published | Record đã tồn tại | Không tái thực hiện command vì client mất response |
| Client cancel consumer wait | READY | Đã commit | Consumer có thể chưa hoàn tất | Không coi downstream đã cancel nếu không có command riêng |

**Kafka EOS** trong phạm vi Kafka transactions không đồng nghĩa có một distributed transaction với PostgreSQL hoặc HTTP client. Consumer phải dedup khi outbox publisher gửi lặp. Một client-side `cancel()` không phải Kafka offset ack và không tự dừng listener.

## 16. Tệp lớn, S3 và tác vụ nền: mỗi thứ có cách hủy khác nhau

### Multipart upload chưa complete

Khi client/app ngừng upload trước `CompleteMultipartUpload`, ứng dụng có thể gọi `AbortMultipartUpload` theo provider API và giữ lifecycle cleanup cho những sessions process bị kill. Nếu `CompleteMultipartUpload` đã thành công nhưng response mất, không được tự kết luận object chưa tồn tại; dùng upload session/object metadata và reconciliation.

### Download qua HTTP

Khi client đóng download giữa chừng, đóng nguồn `InputStream`/S3 `ResponseInputStream`, giải phóng connection, kết thúc callback. Không hứa client đã nhận đầy đủ chỉ vì server đã ghi body. Nếu hỗ trợ Range, phải xử lý `206`/`416` và object version consistency riêng.

### Background job đã được enqueue

Nếu API trả `202 Accepted` với `operationId` và enqueue job, HTTP connection không còn là nguồn điều phối vòng đời. Job có thể hoàn tất **sau khi browser đóng** — đây có thể là hành vi đúng. Muốn dừng, dùng explicit `POST /operations/{id}/cancel` hoặc cơ chế điều phối tương đương; worker kiểm tra durable state/lease, cleanup và publish terminal result.

### Batch chunk giữa transaction

Nếu hủy Spring Batch job sau khi một số chunks đã commit, `STOPPED`/cancel request không rollback các chunks trước. Reader checkpoint/JobRepository và business idempotency quyết định restart. Tránh dùng `Thread.stop` hoặc kill thread đang giữ locks; dùng cơ chế stop/interrupt/cooperative completion của framework và test trạng thái JobExecution/DB sau đó.

## 17. Thiết kế các test theo đúng ranh giới

| Test | Dependencies thật | Fault được tạo | Oracle |
|---|---|---|---|
| Cooperative service test | JVM threads + signal | Cancel tại latch | Task thoát, cleanup, không tính tiếp |
| JDBC transaction test | Spring proxy/transaction + PostgreSQL | Cancel sau INSERT, trước COMMIT | Không có committed row |
| Commit-wins test | Spring transaction + PostgreSQL | Cancel ngay sau COMMIT | Row READY vẫn có, lookup/idempotency đúng |
| WebFlux operator test | Reactor publisher/subscription | `StepVerifier.thenCancel` | `doFinally(CANCEL)`/cleanup hook |
| MVC async timeout test | Real servlet async config/executor | Async timeout | Signal/cancel invoked, worker eventually finished |
| HTTP disconnect test | `RANDOM_PORT` + socket/client | Đóng response khi server đang ghi | Source close, callback terminal, pool restored |
| Pricing HTTP timeout | Real HTTP client + stub | Response chậm/cắt sau nhận request | Bounded timeout, attempt count |
| External mutation response-lost | Stateful provider stub | Provider commit nhưng mất response | Idempotency key, một logical effect |
| Kafka/outbox | PostgreSQL + broker + listener | Cancel sau DB commit, trước event publish | Outbox không bị xóa, consumer cuối cùng xử lý |
| Durable operation cancel | PostgreSQL state + 2 workers | Cancel/commit race | Một terminal outcome, không side effects trùng |
| Crash recovery | Process/container riêng + DB | Kill worker khi RUNNING | Lease expiry/reclaim hoặc terminal state nhất quán |

Một bài test **không cần chạy tất cả dependencies** để có giá trị. Tuy nhiên phải ghi rõ điều nào thực, điều nào thay thế. Một service test với `CancellationSignal` không được gọi là “HTTP client disconnect integration” khi không có HTTP socket thật.

## 18. JUnit 5 + PostgreSQL Testcontainers: cancel trước commit phải rollback

Để tạo **đúng vị trí failure** mà không dựa vào thời gian ngẫu nhiên, test dùng hai latch:

- `entered` được mở sau khi `INSERT` chạy trong transaction, nhưng trước khi service return/commit.
- `release` cho phép JUnit thread quyết định **cancel-wins** hoặc **commit-wins**.

### Hook chỉ dành cho test

```java
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.CancellationException;

interface CancellationTestGate {
    void pauseBeforeCommit(UUID commandId);
}

final class ControlledCommitGate
        implements CancellationTestGate {
    static final class Gate {
        final CountDownLatch entered = new CountDownLatch(1);
        final CountDownLatch release = new CountDownLatch(1);
    }

    private final ConcurrentHashMap<UUID, Gate> gates =
        new ConcurrentHashMap<>();

    Gate install(UUID id) {
        Gate gate = new Gate();
        if (gates.putIfAbsent(id, gate) != null) {
            throw new IllegalArgumentException("Duplicate gate");
        }
        return gate;
    }

    void remove(UUID id) {
        gates.remove(id);
    }

    @Override
    public void pauseBeforeCommit(UUID id) {
        Gate gate = gates.get(id);
        if (gate == null) return; // No-op khi không thuộc scenario.
        gate.entered.countDown();
        try {
            if (!gate.release.await(15, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Gate timeout");
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new CancellationException(
                "Interrupted while awaiting test gate");
        }
    }
}
```

Trong production, `CancellationTestGate` phải được thay bằng **no-op hook** hoặc gỡ hoàn toàn khi đóng gói ứng dụng; không được đưa latch thử nghiệm vào business request flow. Test bean là một phương pháp quan sát/fault injection, không phải khuyến nghị cho code sản phẩm.

### Schema và test configuration

```sql
CREATE TABLE quotes (
    id UUID PRIMARY KEY,
    status TEXT NOT NULL
        CHECK (status IN ('CREATING', 'READY')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

```java
import java.util.UUID;
import java.util.concurrent.CancellationException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertThrows;

@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.NONE)
@Import(QuoteCancellationPostgresIT.Hooks.class)
class QuoteCancellationPostgresIT {
    @Container
    static final PostgreSQLContainer<?> pg =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("quotes_it")
            .withUsername("it")
            .withPassword("it");

    @DynamicPropertySource
    static void db(DynamicPropertyRegistry p) {
        p.add("spring.datasource.url", pg::getJdbcUrl);
        p.add("spring.datasource.username", pg::getUsername);
        p.add("spring.datasource.password", pg::getPassword);
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class Hooks {
        @Bean
        ControlledCommitGate controlledCommitGate() {
            return new ControlledCommitGate();
        }
    }

    @Autowired QuoteTransactionService service;
    @Autowired ControlledCommitGate gate;
    @Autowired JdbcTemplate jdbc;

    long committedCount(UUID id) {
        return jdbc.queryForObject(
            "SELECT count(*) FROM quotes WHERE id = ?",
            Long.class, id);
    }

    @Test
    void cancelBeforeCommitRollsBackWholeTransaction()
            throws Exception {
        UUID id = UUID.randomUUID();
        CancellationSignal cancel = new CancellationSignal();
        ControlledCommitGate.Gate controls = gate.install(id);
        var workers = Executors.newSingleThreadExecutor();
        try {
            var future = workers.submit(
                () -> service.createQuote(id, cancel));
            assertThat(controls.entered.await(
                10, TimeUnit.SECONDS)).isTrue();

            // INSERT đang nằm trong transaction chưa commit.
            assertThat(committedCount(id)).isZero();

            cancel.cancel();
            controls.release.countDown();

            ExecutionException thrown = assertThrows(
                ExecutionException.class,
                () -> future.get(10, TimeUnit.SECONDS));
            assertThat(thrown.getCause())
                .isInstanceOf(CancellationException.class);

            assertThat(committedCount(id)).isZero();
        } finally {
            controls.release.countDown();
            workers.shutdownNow();
            gate.remove(id);
        }
    }

    @Test
    void cancellationAfterCommitDoesNotUndoReadyQuote()
            throws Exception {
        UUID id = UUID.randomUUID();
        CancellationSignal cancel = new CancellationSignal();
        ControlledCommitGate.Gate controls = gate.install(id);
        var workers = Executors.newSingleThreadExecutor();
        try {
            var future = workers.submit(
                () -> service.createQuote(id, cancel));
            assertThat(controls.entered.await(
                10, TimeUnit.SECONDS)).isTrue();

            controls.release.countDown();
            future.get(10, TimeUnit.SECONDS); // Transaction đã return.
            cancel.cancel(); // quá muộn để rollback commit.

            assertThat(committedCount(id)).isEqualTo(1);
            String status = jdbc.queryForObject(
                "SELECT status FROM quotes WHERE id = ?",
                String.class, id);
            assertThat(status).isEqualTo("READY");
        } finally {
            controls.release.countDown();
            workers.shutdownNow();
            gate.remove(id);
            jdbc.update(
                "DELETE FROM quotes WHERE id = ?", id);
        }
    }
}
```

### Điều kiện để ví dụ chạy được

Đây là **khung tích hợp minh họa**, chưa được compile hoặc chạy trong repository. Cần Java 17+, JUnit Jupiter, AssertJ, `spring-boot-starter-jdbc`/transactions, PostgreSQL JDBC, Testcontainers PostgreSQL, Spring TestContext, và migration tạo bảng `quotes`. `QuoteTransactionService` và `CancellationSignal` đến từ mục 6/12. Spring Boot application phải scan service; test import `Hooks` bean để thỏa `CancellationTestGate`. Test không dùng `@Transactional` trên JUnit methods để không che commit của worker.

**Lỗi quan sát quan trọng:** khi `@Transactional` service throw `CancellationException` sau khi ghi `INSERT`, transaction interceptor rollback và JDBC connection trở về pool. Nếu bạn gọi service bằng `new` thay vì Spring bean/proxy, `@Transactional` không được áp dụng, và test có thể tạo row ngoài ý muốn. Sử dụng PostgreSQL thật làm failure này hiển lộ.

### Bằng chứng có và chưa có

- **Có:** DB connection/transaction thật; dữ liệu trước commit không visible từ JUnit thread khác; cancel trước commit khiến rollback; cancel sau commit không xóa READY row.
- **Chưa có:** disconnect HTTP thực, cancel một JDBC query đang blocked, provider HTTP có trả connection pool không, Kafka consumer có nhận event không.
- **Chưa có:** crash máy giữa commit; `Future.get` hoàn tất ở đây chỉ chứng minh task đã trả/throw và interceptor đã xử lý transaction trong JVM.

### Tại sao không dùng `future.cancel(true)` để quyết định test cancel-wins?

Nếu gọi `future.cancel(true)` trước `future.get`, future có thể trả `CancellationException` **ngay khi handle được đánh dấu cancel**, trong khi business thread còn chạy. Khi đó assertion ngay sau `future.cancel` có thể vượt trước DB commit/rollback. Ví dụ dùng **signal + gate release + `future.get` chờ task thoát** nên bảo vệ oracle committed DB state tốt hơn. Để kiểm tra `Future.cancel` riêng, dùng completion probe độc lập với `Future.isCancelled()`.

## 19. Test hủy một blocking JDBC query: tách cancel signal khỏi query cancellation

`CancellationSignal.check()` chỉ được chạy khi Java thread trở về từ JDBC call. Nếu đang chờ lock hoặc một query dài, token đã bật mà JDBC chưa trở về thì transaction có thể giữ connection tiếp tục.

Tùy database/driver, những lựa chọn là:

- `PreparedStatement.setQueryTimeout(seconds)`/`JdbcTemplate.setQueryTimeout` với giới hạn, kiểm tra behavior thực tế.
- PostgreSQL `statement_timeout`/transaction timeouts hoặc cancel statement qua driver khi hỗ trợ.
- Connection pool acquire timeout và transaction timeout/rollback policy.
- `Statement.cancel()` nếu application thực sự sở hữu statement handle và driver hỗ trợ.
- Hạn chế số concurrent long-running requests để tránh bão hòa connection pool.

### PostgreSQL lock-wait scenario

```text
Connection A: BEGIN; UPDATE account SET ... WHERE id=X; giữ lock
Connection B: BEGIN; UPDATE account SET ... WHERE id=X; bị block
Test: request B bị cancel/deadline expire
Expected: B không commit mutation, không giữ lock/pool connection mãi
Release A: COMMIT/ROLLBACK trong finally
Verify: B transaction terminal, pool khỏe, DB state đúng
```

Sử dụng **hai connections độc lập** và latch để biết A đã giữ lock trước khi khởi động B. Fault bằng `statement_timeout` có thể cho PostgreSQL trả SQLState về query cancellation; transaction B sau lỗi ở trạng thái aborted và phải rollback. Không lấy một exception timeout do Mockito ném làm bằng chứng driver đã gửi cancel packet hay PostgreSQL đã giải phóng lock.

### Cancel JDBC cũng có race với commit

Một câu query có thể hoàn thành đúng lúc `cancel()` được gửi, rồi transaction code commit. Không được tuyên bố “người dùng đã cancel nên DB chắc chắn không ghi” nếu policy không có check ngay trước commit/conditional update. Với tiền, đơn hàng và invoice, kết quả cuối phải truy vấn bằng operation ID và business idempotency, không dựa vào biến bool trong JVM.

## 20. HTTP socket disconnect test với `RANDOM_PORT`

Để kiểm thử **disconnect thực** cần một HTTP client có thể **đọc một phần body rồi chủ động đóng**, không dùng `MockMvc` làm bằng chứng TCP.

### Server fixture: callback có điểm dừng tất định

```java
import java.io.IOException;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.servlet.mvc.method.annotation.StreamingResponseBody;

final class DownloadProbe {
    final CountDownLatch firstChunkSent = new CountDownLatch(1);
    final CountDownLatch allowMoreWrites = new CountDownLatch(1);
    final CountDownLatch finished = new CountDownLatch(1);
    final AtomicBoolean inputClosed = new AtomicBoolean();
    final AtomicBoolean writeFailed = new AtomicBoolean();
}

@RestController
class CancellationDownloadFixture {
    private final DownloadProbe probe;
    CancellationDownloadFixture(DownloadProbe probe) {
        this.probe = probe;
    }

    @GetMapping("/it/slow-download")
    ResponseEntity<StreamingResponseBody> download() {
        StreamingResponseBody body = output -> {
            byte[] chunk = new byte[64 * 1024];
            try {
                // Trong sản phẩm, thay bằng try-with-resources
                // cho nguồn InputStream/S3 thật.
                output.write(chunk);
                output.flush();
                probe.firstChunkSent.countDown();
                if (!probe.allowMoreWrites.await(
                        10, TimeUnit.SECONDS)) {
                    throw new IOException("Test release timeout");
                }
                for (int i = 0; i < 256; i++) {
                    output.write(chunk);
                    output.flush();
                }
            } catch (IOException e) {
                probe.writeFailed.set(true);
                throw e;
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw new IOException(
                    "Interrupted while streaming", e);
            } finally {
                probe.inputClosed.set(true);
                probe.finished.countDown();
            }
        };
        return ResponseEntity.ok().body(body);
    }
}
```

Ở fixture này `inputClosed` thực chất là **cờ callback cleanup**, không phải tracker của một file stream thật; đừng dùng riêng nó để tuyên bố đã đóng S3 `ResponseInputStream`. Khi đưa vào production-like test, mở `InputStream` trong callback, dùng wrapper đo `close` và kiểm tra SDK connection pool.

### HTTP client đọc một đoạn rồi đóng

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class CancellationDownloadHttpIT {
    @LocalServerPort int port;
    @Autowired DownloadProbe probe;

    @Test
    void closingHttpBodyEventuallyReleasesServerCallback()
            throws Exception {
        var request = HttpRequest.newBuilder()
            .uri(URI.create("http://127.0.0.1:" + port +
                "/it/slow-download"))
            .timeout(Duration.ofSeconds(20))
            .GET()
            .build();
        var client = HttpClient.newHttpClient();
        try {
            HttpResponse<java.io.InputStream> response =
                client.send(request,
                    HttpResponse.BodyHandlers.ofInputStream());
            assertThat(response.statusCode()).isEqualTo(200);
            assertThat(probe.firstChunkSent.await(
                10, TimeUnit.SECONDS)).isTrue();

            try (var body = response.body()) {
                assertThat(body.read()).isNotEqualTo(-1);
                // Cố tình không đọc hết body.
            } // Client đóng response body.
        } finally {
            probe.allowMoreWrites.countDown();
        }

        assertThat(probe.finished.await(
            15, TimeUnit.SECONDS)).isTrue();
        assertThat(probe.inputClosed.get()).isTrue();
    }
}
```

**Điều kiện chạy:** Cần đăng ký fixture controller và `DownloadProbe` vào Spring test context (`@Import`/`@TestConfiguration` hoặc test-only component scan). Nếu có nhiều test methods/parallel runs, tạo probe riêng mỗi scenario; ví dụ chỉ mô tả một method. Cấu hình Spring MVC async TaskExecutor và timeout hữu hạn. Java `HttpClient` được dùng qua TCP socket, nhưng implementation có thể buffer một số bytes và thời điểm network FIN/RST đến server khác nhau.

**Oracle đúng:** kiểm tra body client đóng, callback server terminal và cleanup được gọi. Không nên **bắt buộc** `writeFailed=true` trên mọi Servlet container/OS: server có thể không phát hiện abort ngay, hoặc hoàn tất vòng ghi trước khi transport báo lỗi. Đối với mục tiêu “cancel phải dừng computation sớm”, test cần thêm explicit signal/server-side deadline; HTTP disconnect một mình chưa đủ.

### Trường hợp stream có nguồn thật

Thêm một `TrackingInputStream` với `close` latch trong `StreamingResponseBody`; mở nguồn **bên trong callback** và đóng bằng `try-with-resources`. Khi ghi body gặp IOException hoặc cancellation, assert `closeLatch` đạt trong deadline. Nếu nguồn là S3, kết hợp metric leased connections và một GET tiếp theo để chắc pool chưa bị cạn sau nhiều cancels.

## 21. Test outbound HTTP timeout và “provider đã commit nhưng response mất”

Hai loại lỗi thường bị gộp:

1. **Request chưa tới provider** (ví dụ DNS/connect failed): phần lớn không có external side effect, nhưng vẫn cần biết transport attempt thật.
2. **Provider đã nhận và xử lý request**, response bị trễ/mất: external effect **có thể đã commit**, dù client ném timeout.

Đối với kịch bản thứ hai, HTTP stub nên có **stateful effect store** thay vì chỉ dùng `WireMock.stubFor(... fixedDelay(...))` rồi suy rằng provider đã thực hiện nghiệp vụ.

### Stateful HTTP stub minh họa bằng JDK `HttpServer`

```java
import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

final class StatefulReserveStub implements AutoCloseable {
    private final HttpServer server;
    private final ConcurrentHashMap<String, UUID> effects =
        new ConcurrentHashMap<>();
    final CountDownLatch providerCommitted =
        new CountDownLatch(1);
    final CountDownLatch releaseResponse =
        new CountDownLatch(1);

    StatefulReserveStub() throws Exception {
        server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/reserve", exchange -> {
            try {
                String key = exchange.getRequestHeaders()
                    .getFirst("Idempotency-Key");
                if (key == null || key.isBlank()) {
                    exchange.sendResponseHeaders(400, -1);
                    return;
                }

                // Đây là "commit" giả lập trong stateful stub.
                effects.computeIfAbsent(key, k -> UUID.randomUUID());
                providerCommitted.countDown();
                if (!releaseResponse.await(10, TimeUnit.SECONDS)) {
                    exchange.sendResponseHeaders(504, -1);
                    return;
                }

                byte[] body = effects.get(key).toString()
                    .getBytes(java.nio.charset.StandardCharsets.UTF_8);
                exchange.sendResponseHeaders(201, body.length);
                exchange.getResponseBody().write(body);
            } catch (Exception ignored) {
                // Client có thể đã hết timeout và đóng socket.
            } finally {
                exchange.close();
            }
        });
        server.start();
    }

    String baseUrl() {
        return "http://127.0.0.1:" +
            server.getAddress().getPort();
    }

    int logicalEffects() {
        return effects.size();
    }

    @Override
    public void close() {
        releaseResponse.countDown();
        server.stop(0);
    }
}
```

Đây là một **protocol-level test double**: “commit” được mô phỏng trong `ConcurrentHashMap`, không phải actual payment/booking database. Nó cho phép kiểm soát **request đã tới provider trước khi response bị mất**. Không dùng stub này làm bằng chứng production provider đã hỗ trợ idempotency.

### Kịch bản JUnit

```java
@Test
void providerMayCommitBeforeClientReadTimeout()
        throws Exception {
    try (var provider = new StatefulReserveStub()) {
        String key = "reserve-" + UUID.randomUUID();
        var client = java.net.http.HttpClient.newHttpClient();
        var request = java.net.http.HttpRequest.newBuilder()
            .uri(java.net.URI.create(
                provider.baseUrl() + "/reserve"))
            .timeout(java.time.Duration.ofMillis(400))
            .header("Idempotency-Key", key)
            .POST(java.net.http.HttpRequest.BodyPublishers
                .ofString("{}"))
            .build();

        var pool = java.util.concurrent.Executors
            .newSingleThreadExecutor();
        try {
            var first = pool.submit(() ->
                client.send(request,
                    java.net.http.HttpResponse.BodyHandlers.ofString()));
            assertThat(provider.providerCommitted.await(
                5, TimeUnit.SECONDS)).isTrue();

            assertThatThrownBy(() -> first.get(
                5, TimeUnit.SECONDS))
                .hasCauseInstanceOf(
                    java.net.http.HttpTimeoutException.class);

            assertThat(provider.logicalEffects()).isEqualTo(1);

            provider.releaseResponse.countDown();
            var retry = client.send(request,
                java.net.http.HttpResponse.BodyHandlers.ofString());
            assertThat(retry.statusCode()).isEqualTo(201);
            assertThat(provider.logicalEffects()).isEqualTo(1);
        } finally {
            provider.releaseResponse.countDown();
            pool.shutdownNow();
        }
    }
}
```

**Imports:** JUnit 5 `@Test`, AssertJ `assertThat/assertThatThrownBy`, `UUID` và `TimeUnit`. Cần test server/client read timeout được hỗ trợ trên JDK/transport đang dùng. Khi timeout quá ngắn, sự khác biệt startup/JIT có thể làm request fail trước khi stub nhận; latch `providerCommitted` bảo đảm mục tiêu *provider đã xử lý* được tạo ra trước khi quan sát timeout. Trong CI nên chọn timeout đủ cách biệt với readiness và điều phối bằng gate; không chọn 1 ms rồi suy từ IOException.

**Điểm học được:** một exception timeout không có quyền biến logical effect=1 thành 0. Nếu provider không hỗ trợ idempotency key, một retry có thể tạo logical effects=2; test tốt sẽ phát hiện và yêu cầu reconciliation/manual review.

### Phân biệt hủy downstream GET và POST

Với GET không tạo side effect, hủy I/O sớm thường có lợi. Với POST create/capture, hủy response stream có thể chỉ bỏ khả năng nhận biết outcome, không hủy transaction của provider. Do đó operation state có thể phải là `PENDING_RECONCILIATION` hoặc `UNKNOWN`, không phải `CANCELLED`.

## 22. Explicit cancellation và commit đồng thời: kiểm thử PostgreSQL conditional state

Với durable operation, hai request đến từ hai threads/JVM: worker muốn hoàn tất, người dùng muốn hủy. Hãy làm hai test có thứ tự **được điều phối**:

### Cancel-wins

```text
Given operation O status=RUNNING, owner_token=7
When cancel transaction cập nhật CANCEL_REQUESTED rồi COMMIT
And worker thực hiện terminal UPDATE có điều kiện:
    status=RUNNING AND cancel_requested=false AND owner_token=7
Then worker UPDATE count=0
And operation cuối cùng = CANCELLED sau cleanup
And không có quote/business effect đã commit
```

### Commit-wins

```text
Given operation O status=RUNNING, owner_token=7
When worker tạo quote + UPDATE operation=COMPLETED trong một DB TX
And COMMIT thành công
Then cancellation đến sau không được đổi status=COMPLETED
And GET /operations/O trả quote đã commit
And nếu người dùng thực sự muốn đảo quote, tạo command bù trừ
```

### Một phép kiểm tra concurrency quan trọng

Không dùng:

```java
if (!operation.isCancelled()) {
    repository.saveCompleted(operation);
}
```

Đọc ở thread A và cancel ở thread B có thể xảy ra giữa hai câu lệnh. Phải đưa check và update vào **atomic DB transaction/conditional UPDATE** hoặc optimistic locking; dùng affected-row count làm oracle. Với side effect trong **database khác**, conditional update của operation table vẫn chưa tạo cross-DB atomicity — cần outbox/saga/reconciliation.

### Trường hợp hai lệnh cancel

Hai clients cùng gửi cancel O. Một lệnh cập nhật `CANCEL_REQUESTED`, lệnh sau thấy state đó và nên trả trạng thái tương thích/idempotent; không tạo hai external refunds. Hãy test số business cancel events, number of cleanup jobs và trạng thái cuối. Không lấy `202` từ cả hai calls làm bằng chứng đã xong cleanup.

## 23. Kịch bản hủy mà tác vụ không hợp tác

Một số dependencies không có cơ chế hủy tốt:

- Blocking JDBC driver đang chờ network không hỗ trợ interrupt kịp thời.
- HTTP client thiếu response timeout.
- Thư viện native/compression chạy CPU không check interrupt.
- S3 upload multipart SDK đã queue requests in flight.
- Kafka send future đã được cancel ở caller, nhưng producer vẫn có thể gửi record.

Khi đó một cancellation signal là **mong muốn**, không phải bảo đảm tức thời. Cách bảo vệ:

1. Đặt timeouts cứng ở I/O client/DB.
2. Dùng bounded thread/connection pools, queue và admission control.
3. Không đưa operation bên ngoài chưa cancellable vào một DB transaction dài.
4. Với nhiệm vụ CPU nặng, kiểm tra signal theo chunk/batch.
5. Có durable state/lease để task không hợp tác bị phát hiện khi đã quá deadline; dùng fencing token trước commit.
6. Với external side effects có thể đã xảy ra, reconciliation thay cho suy đoán.

**Anti-pattern:** gọi `future.cancel(true)`, assert `future.isCancelled()` và ngay lập tức cho phép worker khác tái thực hiện cùng payment. Task cũ có thể đang chạy; hai attempts tạo double charge. Cần idempotency/lease/fencing ở boundary thực.

### Cách thử task bỏ qua interrupt

Tạo một worker test-only với vòng lặp có latch:

```text
Worker nhận Future
  enters blocking operation ignoring interrupt
JUnit future.cancel(true) → isCancelled=true
Worker vẫn chưa báo terminal completion
JUnit phát release signal
Worker finally closes resource, completes
```

Test cần thêm `workerFinished` latch và kiểm tra **trước release** nó chưa hoàn tất, để chứng minh cancel handle khác actual work completion. Không viết infinite loop trong CI; mọi latch có timeout và `finally` luôn release.

## 24. Lỗi timeout/cancel và response mapping trong HTTP API

| Tình huống | Response có thể quan sát | Business oracle quan trọng hơn |
|---|---|---|
| Validation lỗi trước làm việc | 400/422 theo contract | Không tạo side effect |
| Server deadline hết khi còn connection | 503/504/408 hoặc domain-specific theo thiết kế | Worker cuối cùng dừng hoặc chuyển pending/recovery |
| Client disconnect trước response | **Không có response tới client** | Server cleanup, DB state theo policy |
| Async request timeout và result chưa set | Framework/error handler trả lỗi nếu connection còn | Work handle phải được hủy hợp tác; task terminal |
| Outbound GET timeout | Server trả controlled error/degrade | Không giữ connection/worker vô hạn |
| Outbound POST timeout | Có thể 502/503 hoặc 202 UNKNOWN theo contract | Provider effect có thể đã xảy ra; idempotency/reconcile |
| DB đã commit, response mất | Client thấy network error | Query by operation/idempotency key trả committed result |
| Cancel command accepted | 202 hoặc state response | Chưa suy `CANCELLED` terminal |
| Cancel sau operation completed | 200/409/state-specific | Không sửa COMMITTED result thành CANCELLED |
| Long job canceled đúng | 200 operation status/terminal event | Checkpoint, cleanup, partial business commits theo policy |

**Không chuẩn hóa 499 thành status mà application tự gửi.** Khi client đã đóng stream, không có transport để server trả kết quả. Phía server chỉ có thể ghi event/metric và giải phóng resource khi phát hiện; client muốn biết business outcome phải sử dụng state/query endpoint.

### Bảo mật của cancel endpoint

`POST /operations/{id}/cancel` phải kiểm tra **principal, tenant và quyền trên operation** trước khi thay state. Không cho user A cancel job tenant B chỉ vì biết UUID. Hãy kiểm tra object-level authorization ngay cả khi cancel chỉ là “đặt cờ”; cờ ấy có thể gây từ chối dịch vụ với khách hàng khác. Với payment/refund, cancel có thể cần permission khác quyền đọc status.

## 25. Ma trận kiểm thử lỗi/hủy theo ranh giới

| ID | Given | Khi/fault | Oracle |
|---|---|---|---|
| `CANCEL-01` | Compute chưa bắt đầu | Signal cancel trước start | Không task I/O/DB mới |
| `CANCEL-02` | Loop CPU đang chạy | Cancel giữa batch | Worker ngừng tại checkpoint, cleanup |
| `CANCEL-03` | Transaction đã INSERT chưa commit | Cancel token sau INSERT | Rollback, row không tồn tại |
| `CANCEL-04` | PostgreSQL đã COMMIT READY | Client cancel sau commit | Row vẫn tồn tại, lookup trả result |
| `CANCEL-05` | Lock wait JDBC | Statement timeout/cancel | Transaction B rollback, lock/pool release |
| `CANCEL-06` | MVC sync request chờ HTTP | Client đóng socket | Không giả định task đã dừng; deadline/metrics đúng |
| `CANCEL-07` | MVC `DeferredResult` trong timeout | Async timeout | onTimeout signal, worker terminal |
| `CANCEL-08` | MVC async thành công | onCompletion | Không ghi metric client_cancel sai |
| `CANCEL-09` | `StreamingResponseBody` đang ghi | OutputStream IOException | InputStream source được close |
| `CANCEL-10` | HTTP GET stream qua TCP | Client đọc một phần rồi close | Callback terminal, close/pool phục hồi |
| `CANCEL-11` | Reactor publisher active | `StepVerifier.thenCancel` | `doFinally(CANCEL)`, cleanup hook |
| `CANCEL-12` | Reactor + blocking JDBC | Subscriber cancel | Không tuyên bố JDBC đã rollback nếu chưa đo |
| `CANCEL-13` | HTTP GET downstream chậm | Client adapter timeout | Deadline bounded, HTTP connection release |
| `CANCEL-14` | Provider POST đã commit | Response mất | Logical effect=1 với same idempotency key |
| `CANCEL-15` | Provider POST chưa biết kết quả | Retry không có idempotency | Không tự retry mù, status UNKNOWN |
| `CANCEL-16` | Operation RUNNING | Cancel-wins race | CANCELLED sau cleanup, no DB effect |
| `CANCEL-17` | Operation READY/COMPLETED | Commit-wins race | COMMIT giữ nguyên, cancel không undo |
| `CANCEL-18` | Hai cancel clients | Cùng operationId | Idempotent terminal result, một cleanup |
| `CANCEL-19` | Hai worker owners | Lease hết hạn | Stale worker không commit nhờ fencing |
| `CANCEL-20` | Quote + outbox commit | Client disconnect | Outbox vẫn publish, consumer idempotent |
| `CANCEL-21` | Kafka consumer đang xử lý | Group rebalance/cancel worker | Offset/DB commit đúng; redelivery an toàn |
| `CANCEL-22` | S3 multipart đang upload | Cancel trước complete | Abort/lifecycle cleanup |
| `CANCEL-23` | S3 complete, DB chưa READY | Cancel | Object orphan/reconcile đúng |
| `CANCEL-24` | Report download dài | Client abort | Source/connection/executor capacity release |
| `CANCEL-25` | Spring Batch đã commit nhiều chunks | Job stop | Chunks cũ không bị coi rollback |
| `CANCEL-26` | HTTP 202 operation đã enqueue | Browser đóng tab | Task tiếp tục theo durable policy |
| `CANCEL-27` | HTTP cancellation endpoint tenant A | Cancel operation tenant B | 403/404, không đổi state |
| `CANCEL-28` | DB transaction canceled | Retry same Idempotency-Key | Không duplicate effect |
| `CANCEL-29` | Process kill khi RUNNING | Restart | Lease/reclaimer và terminal state nhất quán |
| `CANCEL-30` | 100 concurrent slow clients | Cancel một nửa | Bounded memory/threads, pool hồi phục |

### Oracle cần tách rõ

| Lớp | Quan sát thực tế | Tránh kết luận sai |
|---|---|---|
| Client transport | Socket đóng, future canceled, timeout | Server đã rollback là điều **chưa được biết** |
| Server task | Latch completed, cancellation checks, active worker count | Future `isDone` không luôn chứng minh thread đã dừng |
| Spring transaction | Committed DB state, rollback, connection returned | Method ném exception chưa chắc transaction có advice |
| Outbound HTTP | Stub received request, response lost, idempotency key | Timeout không đồng nghĩa provider không commit |
| PostgreSQL operation | Conditional state transition, fencing token | Java boolean check không chống race nhiều pods |
| Kafka/outbox | Outbox committed, broker record, consumer effect | Client disconnect không tự hủy event đã gửi |
| Storage | S3 parts/object, stream close, leased connection | `finally` không chạy khi process kill |
| Metrics | Active tasks, abort reasons, pool, timeout rate | Active=0 tự ghi không chứng minh resource close thật |

**Test tốt phải có bằng chứng “đã xử lý bao xa”**. Nếu fault chỉ xảy ra trước khi request vào service, không được dùng nó để chứng minh service có thể rollback sau INSERT. Nếu cancel signal đến sau COMMIT, không được ghi test expected DB row count=0 bằng cách xóa thủ công trong teardown.

## 26. Tổ chức JUnit, Spring TestContext và CI để kết quả không flaky

Cancellation tests nhạy với **thời điểm**. Nếu chỉ `Thread.sleep(100)` rồi đóng socket, đôi lúc server chưa vào service; đôi lúc đã commit; test cùng tên nhưng đang đo hai hành vi khác nhau.

### Bốn quy tắc điều phối

1. **Đợi ranh giới thật:** dùng `CountDownLatch` được phát tín hiệu sau một mốc như INSERT, HTTP request received, first stream chunk flushed hoặc DB COMMIT.
2. **Một fault mỗi scenario:** client cancel ở một mốc xác định, giữ dependency còn lại healthy; chỉ thêm fault chồng khi muốn test resilience tổng hợp.
3. **Timeout hữu hạn:** mọi latch, `Future.get`, Awaitility, HTTP request, DB lock và server task đều có deadline để tránh treo CI.
4. **Đợi terminal work, không chỉ cancel handle:** dùng completion latch/DB terminal state/pool counters. Không dùng mỗi `Future.isCancelled()`.

### Các nguồn xung đột trong suite

| Nguy cơ | Nguyên nhân | Biện pháp |
|---|---|---|
| Test A cancel task của B | Global `AtomicBoolean`/shared token | Token theo operation ID, map có cleanup |
| Latch mở sớm | Signal trước SQL commit/đúng phase | Phát signal đúng sau statement, mô tả phase |
| Server đã commit trước khi test cancel | Race giữa threads | Gắn gate trước commit hoặc conditional state trong DB |
| Spring TestContext reuse server/container đã stop | Static `@Container` per class và context cache | Lifecycle phù hợp, `@DirtiesContext` khi cần |
| PostgreSQL rows còn sau test | Worker thread đã commit, JUnit rollback không áp dụng | Cleanup theo operationId, đợi task kết thúc trước |
| HTTP port hard-code | CI chạy song song | `@SpringBootTest(RANDOM_PORT)`/dynamic port |
| WireMock/HTTP stub shared | Scenarios thay stubs đồng thời | Stub instance riêng hoặc reset theo class, test không parallel |
| JDBC connection pool cạn | Long transaction chờ latch | Test pool đủ cho observer connection, release latch trong `finally` |
| Task vẫn chạy sau JUnit teardown | Cancel không hợp tác | Completion probe, shutdown executor, deadline, no orphan |
| Test lúc nào cũng thấy timeout | Client timeout quá ngắn trước khi request tới server | Provider-received latch trước timeout assertion |
| OS không báo disconnect ngay | Kernel/socket buffering | Không assert `IOException` xảy ra tức thời trên mọi platform |
| Kafka outbox tiếp tục chạy | Background publisher ngoài scope test | Tắt hoặc đợi terminal state tùy scope |
| Metric active=0 nhưng resource leak | Increment/decrement bookkeeping sai | Track actual stream close/pool/FD |
| Quá phụ thuộc giờ máy | Deadline wall-clock/DST/slow CI | Monotonic budget, controllable clock abstraction |
| Test bị skip/0 cases | Maven/Gradle test naming/filter sai | Kiểm tra JUnit executed count/report |

### Lifecycle `@Transactional` và `@DirtiesContext`

`@Transactional` trên JUnit method tạo **test-managed transaction** trong JUnit thread, nhưng HTTP `RANDOM_PORT`, executor worker và Kafka listener chạy ở các threads/transactions khác. Rollback của test không undo DB writes do chúng commit. Với test cancel-before-commit, **đừng annotate JUnit method `@Transactional`** rồi đọc qua cùng connection — bạn có thể tự tạo ảo giác không có commit hoặc nhìn thấy row chưa commit. Dùng operation IDs riêng và JDBC từ outside business transaction.

`@DirtiesContext` xây lại Spring context khi cần, **không** xóa PostgreSQL data, Kafka offsets, S3 objects hay HTTP provider effects. Cleanup phải dựa vào resource ownership của từng scenario, và chỉ xảy ra **sau khi worker đã terminal**.

### Không dùng barrier chờ dưới cùng một connection pool bị khóa

Nếu transaction worker giữ một connection và test observer cần connection thứ hai nhưng Hikari pool chỉ có size=1, test sẽ treo/chết vì **observer không vào DB được**, chứ không vì logic cancellation sai. Bảo đảm pool có tối thiểu hai connections trong test và timeouts rõ; nếu hai transactions cùng chờ row lock, cần release/rollback trong `finally`.

### Chọn bộ kiểm thử theo chi phí

| Bộ test | Mục tiêu | Dependencies |
|---|---|---|
| `CancellationSignalTest` | Cooperative cancel/interrupt semantics | Java/JUnit |
| `ReactiveCancellationTest` | `StepVerifier.thenCancel`/resource hook | Reactor Test |
| `QuoteCancellationPostgresIT` | Rollback trước commit, commit-wins | PostgreSQL Testcontainers + Spring TX |
| `CancellationDownloadHttpIT` | HTTP disconnect + callback cleanup | Real Spring Boot web server/socket |
| `DownstreamTimeoutIT` | HTTP deadline, request received, response lost | WireMock/stateful HTTP stub |
| `OperationCancelRaceIT` | DB conditional transitions/fencing | PostgreSQL + two concurrency participants |
| `CancelJdbcLockIT` | Driver/query timeout/lock release | PostgreSQL + coordinated connections |
| `CancelOutboxKafkaIT` | DB outbox event sau client cancel | PostgreSQL + Kafka Testcontainers |
| `CancelMultipartS3IT` | Abort multipart/object orphan cleanup | S3-compatible Testcontainers |
| `CancelProcessRecoveryIT` | Worker kill/restart, lease reclaim | Separate process/container + persistent DB |

**Không phải mọi PR cần full stack E2E**: sửa một `CancellationSignal` có thể chạy unit test trước. Sửa DB commit order cần `QuoteCancellationPostgresIT`. Sửa timeout/WebClient phải có HTTP stub thật. Sửa cancellation của background job cần durable state/worker test; không giảm scope chỉ vì unit tests chạy nhanh.

### Thời gian và async test

Với Reactor có `VirtualTimeScheduler`, bạn có thể kiểm tra backoff/deadline operators bằng virtual time khi không có I/O thật. Nhưng virtual time **không làm PostgreSQL, socket hoặc S3 chạy nhanh hơn**. Với những tầng đó, dùng timeouts có hạn và test hooks; không biến `Thread.sleep` thành điều kiện chờ duy nhất.

## 27. Quan sát sự cố và kiểm tra không rò tài nguyên

Một hệ thống có thể trả HTTP timeout đúng nhưng vẫn giữ 200 JDBC connections hoặc 1000 executor tasks chạy tới hết. Metrics và log cần phân biệt **đã yêu cầu cancel**, **đã nhận signal**, **đã dừng**, **đã commit**, **không thể hủy**.

| Metric/log | Ý nghĩa | Điều cần tránh |
|---|---|---|
| `requests_cancel_requested_total` | Cancel command/client-side signal | Không dùng làm completed count |
| `requests_cancelled_terminal_total` | Operation thực sự CANCELLED theo DB policy | Không tính COMMIT-wins vào đây |
| `requests_completed_after_cancel_total` | Client cancel nhưng work đã commit | Không coi mặc định là bug nếu policy cho phép |
| `requests_deadline_exceeded_total` | Server-side budget hết | Không gộp provider read timeout và HTTP client disconnect |
| `active_quote_workers` | In-flight computation | Decrement `finally` và kiểm tra terminal tasks thật |
| `jdbc_pool_active/pending` | Connection kẹt vì query/transaction | Hikari metrics cần được bật đúng |
| `outbound_http_connections_leased` | Pool chưa trả connections | Tùy HTTP client transport |
| `s3_active_get_streams` | Object stream đang mở | Theo dõi close/abort |
| `cancel_to_terminal_duration_seconds` | Hủy mất bao lâu để dừng/resolve | Không lấy zero khi task chưa terminal |
| `operation_outcome_unknown_total` | External commit chưa biết | Cần reconciliation/owner |
| `reconciliation_pending_age_seconds` | Task chưa rõ trạng thái kéo dài | Alert theo SLA, tránh pending vĩnh viễn |
| `outbox_pending_after_disconnect` | Công việc bền vững còn chờ publish | Không xóa vì connection cũ đóng |

Các metric names chỉ là **đề xuất instrumentation**; không giả định framework tự export đúng tên. Không đưa raw token, cookie, URL chứa secret, full exception body hoặc operation IDs tùy ý vào Prometheus labels (cardinality cao và có thể lộ PII). Log event IDs/operation IDs ở nơi được quyền và có retention; phân biệt `cancel_requested`, `abort_observed`, `rollback`, `commit`, `cleanup_finished`.

### Debug timeline gợi ý

```text
T0  operation O accepted; idempotency key K
T1  worker started; owner token 17
T2  downstream pricing request received
T3  DB transaction begins
T4  DB INSERT quote O
T5  client disconnect observed? (maybe no)
T6  server deadline cancel requested
T7  worker cancellation check
T8  ROLLBACK (or COMMIT if already crossed point)
T9  worker finally closes resources
T10 terminal state persisted
T11 outstanding connections/pool tasks back to baseline
```

Khi một testcase lỗi, câu hỏi đầu tiên là **fault đã được inject trước hay sau T4/T8**, không phải “vì sao assert status không đúng”. Nếu cancel signal không được quan sát đến sau khi worker đã commit, hành vi khác cancel-wins hoàn toàn có thể là kết quả chính xác.

### Hai mức leak detection

1. **Functional:** `TrackingInputStream.close` được gọi, executor task hoàn tất, callback không còn in-flight. Phù hợp test nhanh.
2. **System-level:** dưới nhiều cancels/slow clients, open file descriptors/S3 HTTP pool/JDBC active connections quay về baseline và requests tiếp theo vẫn chạy. Phù hợp Testcontainers/load CI riêng.

Không dùng `System.gc()` và hy vọng resource sẽ tự đóng; cancellation resource lifecycle cần deterministic cleanup. Nếu process bị kill, không có `finally` để đo: dùng lease expiry, orphan scanner và restart recovery tests.

## 28. Các anti-pattern phổ biến và cách khắc phục

| Anti-pattern | Tại sao sai | Hướng tốt hơn |
|---|---|---|
| “Client closed ⇒ DB rollback” | HTTP transport không điều khiển mọi transaction | Server deadline/cooperative cancel trước commit, query outcome sau |
| `future.cancel(true)` ⇒ task đã dừng | Interrupt có thể bị bỏ qua | Completion probe/cancel token + I/O timeouts |
| `CompletableFuture.cancel` ⇒ socket bị đóng | Future state không luôn truyền xuống I/O | Hủy transport qua client API, release response |
| `Thread.stop()` để ngắt | Có thể phá invariants/locks | Cooperative cancel, timeout, durable state |
| `catch(Exception) { return success; }` | Nuốt lỗi, commit sai | Phân loại exception, rollback/FAILED |
| Hủy response stream rồi trả JSON 500 | Headers đã commit/connection đóng | Cleanup/log; client query/retry riêng |
| `@Transactional` giữ xuyên network call dài | Chiếm DB connection/locks | Tách durable work intent, transaction ngắn |
| Gọi payment rồi rollback PostgreSQL | Remote side effect không rollback | Provider idempotency/reconciliation |
| Xóa outbox sau client disconnect | Event đã commit là công việc bền vững | Publish theo outbox policy, cancel là command riêng |
| `onCompletion` luôn là “client canceled” | Chạy cả success/error | Tách tín hiệu timeout/error/explicit cancel/complete |
| `StepVerifier.thenCancel` ⇒ TCP abort tested | Chỉ publisher subscription | HTTP socket test riêng |
| Mock DB throw timeout ⇒ query cancel tested | Không chạy driver/lock/transaction | PostgreSQL + statement timeout + connections thật |
| Test dùng `Thread.sleep(50)` rồi cancel | Không biết task tới mốc nào | Latch sau phase cần kiểm |
| Dùng biến cancel global | Hủy nhầm requests khác | Token theo operation ID/owner |
| Cancel endpoint không auth | Có thể dừng job tenant khác | Object-level tenant authorization |
| Xóa dữ liệu trong teardown trước khi worker dừng | Worker late-write tạo leak/flaky | Đợi terminal state rồi cleanup |
| Chờ vô hạn để test ổn định | CI hang khi failure | Timeouts bounded, release `finally` |
| Nhầm `499` với HTTP response | Phi chuẩn, thường chỉ proxy logs | Quan sát transport + server state, không assert 499 response |

### Câu hỏi review trước khi nói “đã kiểm tra cancellation”

Bạn có chứng minh **công việc bắt đầu chưa**, **tín hiệu tới đâu**, **transaction đã commit chưa**, **external provider có thể đã thực hiện gì**, **các connection/streams đã đóng chưa**, và **operation terminal state có thể được truy vấn lại chưa**? Nếu chưa, tên test “cancelWorks” chưa thể hiện đủ bằng chứng.

## 29. Bài thực hành có đáp án định hướng

**Bối cảnh:** Một hệ thống xử lý báo giá và tạo báo cáo có `POST /api/quotes`, `GET /api/reports/{id}/download`, một external pricing provider, PostgreSQL metadata và transactional outbox. Một số công việc chuyển sang background worker với `operationId` và cancel endpoint. Mỗi bài thực hành yêu cầu chỉ rõ ranh giới nào chạy thật và bằng chứng cụ thể để kết luận.

### Bài 1 — Phân loại năm yêu cầu hủy

Cho:

1. Người dùng nhấn Stop trong giao diện, ứng dụng client gọi `AbortController.abort()`.
2. Server báo `504 Gateway Timeout` tại reverse proxy.
3. Người dùng gọi `POST /operations/O/cancel` thành công.
4. Test gọi `CompletableFuture.cancel(true)`.
5. `StepVerifier` dùng `thenCancel()`.

Hãy cho biết kết quả nào **bảo đảm** PostgreSQL transaction rollback.

**Đáp án định hướng:** Không có trường hợp nào tự bảo đảm rollback nếu chưa biết transaction boundary và việc server nhận/áp dụng cancel. (3) có thể ghi yêu cầu hủy bền vững nhưng chưa có nghĩa worker đã terminal. (4) có thể chỉ đổi trạng thái Future; (5) chỉ đảm bảo cancellation ở reactive subscription theo pipeline test; (1)-(2) là dấu hiệu transport/UI.

### Bài 2 — Cancel trước và sau PostgreSQL commit

Dùng `QuoteTransactionService` và `ControlledCommitGate` mục 18:

- **Case A:** Bật signal khi INSERT quote nằm trong DB transaction chưa commit, rồi mở gate. Yêu cầu row count=0 từ JDBC connection khác sau task terminal.
- **Case B:** Mở gate để transaction commit, đợi `future.get` hoàn tất rồi cancel. Yêu cầu row count=1 và status READY.
- **Case C:** Ném `RuntimeException` sau khi INSERT và trước commit, xác minh rollback.
- **Case D:** Throw exception **sau khi service đã return/commit**, giải thích vì sao transaction trước không bị undo.

**Đáp án định hướng:** Với A/C, Spring AOP transaction phải thực sự chạy qua proxy và exception unchecked thoát khỏi method. Với B/D, phải dùng idempotency/result lookup/compensating command nếu muốn xử lý hậu quả, không sửa DB để “giả” cancel thành công.

### Bài 3 — Test `Future.cancel(true)` có thể xanh giả

Viết một task test-only:

```java
var entered = new CountDownLatch(1);
var allowFinish = new CountDownLatch(1);
var workerFinished = new CountDownLatch(1);

Future<?> task = pool.submit(() -> {
    entered.countDown();
    try {
        boolean done = false;
        while (!done) {
            try {
                allowFinish.await();
                done = true;
            } catch (InterruptedException ignored) {
                // Cố ý mô phỏng library không hợp tác.
            }
        }
    } finally {
        workerFinished.countDown();
    }
});
```

Yêu cầu: đợi `entered` rồi gọi `task.cancel(true)`. Ngay sau đó `task.isCancelled()` có thể true, nhưng `workerFinished` chưa được mở. Đặt `allowFinish.countDown()` trong `finally` của JUnit để không treo. Sau đó xây phiên bản đúng dùng `CancellationSignal.check` và một deadline.

**Đáp án định hướng:** Trạng thái task handle không phải bằng chứng computation dừng. Tuy nhiên test về việc worker bỏ qua interrupt phải dùng `await(timeout)` cho mọi latch và có shutdown trong `finally`; tuyệt đối không dùng vòng lặp vô hạn.

### Bài 4 — Đóng HTTP stream giữa chừng

Chạy ứng dụng tại `RANDOM_PORT`, GET report dài:

1. Server callback mở `TrackingInputStream` và gửi chunk đầu, phát `firstChunkSent`.
2. Client dùng `BodyHandlers.ofInputStream()`, đọc 4 KiB, đóng response body.
3. Mở gate để server viết tiếp và chờ `callbackFinished` với timeout.
4. Assert `TrackingInputStream.close` đã gọi, active streams trở về baseline.
5. Thực hiện một GET mới để xác nhận server/connection pool còn sử dụng được.

**Đáp án định hướng:** Không bắt buộc mọi môi trường phải ném `Broken pipe` ngay vì socket buffers. Cần signal/terminal/resource oracle, phân biệt **client đã đóng** với **server đã phát hiện và cleanup**. `MockMvc` không thay socket test này.

### Bài 5 — Reactor cancel và một nguồn blocking

Tạo `Flux` dùng `Flux.create` với `sink.onCancel(...)` và `onDispose(...)`; dùng `StepVerifier.thenCancel()`.

- Assert cancel hook và dispose hook.
- Thay nguồn bằng `Mono.fromCallable(() -> blockingJdbcQuery())` chạy `boundedElastic`.
- Giải thích vì sao subscription bị cancel **không tự chứng minh** blocking JDBC query đã dừng hoặc transaction rollback.
- Bổ sung PostgreSQL statement timeout/driver test để kiểm chứng database resource thật.

**Đáp án định hướng:** Reactor có cancellation signals có thể quan sát được, nhưng nguồn bên dưới có thể không hỗ trợ hủy. Khi xử lý `DataBuffer` pooled, release/usingWhen phải đúng trên cancel/error.

### Bài 6 — Deadline propagation qua ba tầng

Incoming budget 1.500 ms, pricing HTTP dự kiến 500 ms, fraud-check API 800 ms và database transaction dự kiến 400 ms.

Yêu cầu:

1. Không cộng ba timeout độc lập mà bỏ qua thời gian đã trôi.
2. Với các calls tuần tự, 500+800+400=1.700 ms đã vượt 1.500 ms ngay cả trước overhead: lựa chọn fail/degrade/durable operation.
3. Nếu pricing đã mất 700 ms, không cấp fraud-check 800 ms **và** DB 400 ms từ đầu.
4. Đặt server deadline, outbound client timeouts và DB query timeout nhất quán.
5. Với một POST mutation đã tới provider, deadline hết không được coi như effect=0.

**Đáp án định hướng:** Truyền **remaining budget**, có ceiling theo downstream và overall deadline. Không tạo lỗi false-positive bằng cách mock service ném `TimeoutException` trước khi HTTP call được thực hiện rồi tuyên bố connection release.

### Bài 7 — Provider đã commit nhưng response mất

Dùng `StatefulReserveStub` mục 21:

- Gửi POST với `Idempotency-Key=K`.
- Đợi `providerCommitted` latch.
- Giữ response tới khi client read timeout.
- Assert effect store có một key K.
- Gửi lại với **cùng K**, assert logical effects vẫn là một.
- Đổi sang `K2` để chứng minh hai operation keys khác nhau tạo hai logical effects.

**Đáp án định hướng:** Test xác minh app dùng idempotency key nhất quán khi retry, chứ không kiểm tra production provider đã thực sự chống double charge. Với provider không hỗ trợ idempotency/status lookup, cần `UNKNOWN` và manual reconciliation.

### Bài 8 — Cancel/commit race trong database

Tạo operation O trạng thái `RUNNING`, `owner_token=17`:

1. Transaction cancel cập nhật `cancel_requested=true` trước; worker conditional update để COMPLETED phải trả 0 rows.
2. Worker commit COMPLETED trước; cancel đến sau không được thay terminal state.
3. Hai cancel clients đồng thời phải idempotent.
4. Stale worker owner token 16 không được commit bất kể cancel state.
5. Dùng SQL row count + committed DB state làm oracle, không dựa vào synchronized của một JVM.

**Đáp án định hướng:** Conditional UPDATE/row lock/optimistic version phải bảo vệ chính **linearization point**; một boolean trong service chỉ đủ cho một worker scope, không đủ nhiều pods.

### Bài 9 — Hủy sau outbox commit

Orders/Quotes service đã commit quote + `QuoteReady` outbox row trong PostgreSQL, nhưng client đóng tab trước HTTP response.

Hãy trả lời:

- Outbox event có nên bị xóa? (**Không**, trừ khi có business cancel transaction phù hợp.)
- Client nên retry toàn POST hay lookup theo `Idempotency-Key`? (Ưu tiên lookup/result hoặc idempotent retry.)
- Kafka publisher gửi lặp E sau crash thì sao? (Consumer dedup/inbox/business invariant.)
- Nếu user muốn hủy quote đã hoàn thành? (Một command bù trừ với state/outbox riêng.)
- HTTP timeout có xác nhận Kafka đã xử lý event chưa? (**Không**.)

**Đáp án định hướng:** Client transport và durable business workflow là hai ranh giới khác nhau; transaction đã commit không biến mất khi người dùng thôi chờ.

### Bài 10 — S3 upload/download bị hủy

Với object lớn:

- Upload có `uploadId` đang ở part 3, client cancel: gọi `AbortMultipartUpload` best-effort, giữ orphan cleanup/lifecycle cho process kill.
- `CompleteMultipartUpload` thành công nhưng response mất: phải query HeadObject/version/metadata thay vì tạo object thứ hai mù.
- GET từ S3 rồi stream tới client, client abort: đóng hoặc abort `ResponseInputStream` theo SDK, pool phục hồi.
- Reuse cùng object key cho version A/B: khi resume Range, phải có version validator để không trộn bytes.

**Đáp án định hướng:** HTTP cancellation không tự rollback object storage; S3 multipart và PostgreSQL metadata mỗi bên có trạng thái/commit khác nhau.

### Bài 11 — Job kéo dài 10 phút, người dùng đóng tab

API trả `202 Accepted` và `operationId=O` rồi worker chạy nền.

Yêu cầu:

1. Định nghĩa `GET /operations/O` trả trạng thái/progress/result.
2. Định nghĩa `POST /operations/O/cancel` với tenant authorization.
3. Khi cancel đến, worker kiểm tra DB state, dừng ở safe point, ghi `CANCELLED` khi thực sự hoàn tất cleanup.
4. Với chunks đã commit, phân biệt kết quả không rollback và chiến lược compensation/restart.
5. Với worker crash ở `RUNNING`, thiết kế lease expiry/reclaimer, không kẹt vĩnh viễn.

**Đáp án định hướng:** Browser đóng tab **không phải** lệnh hủy durable work. Worker có thể tiếp tục hợp lệ nếu chính sách yêu cầu. Cancel endpoint cần một terminal state có thể quan sát, chứ không đơn thuần gọi `future.cancel(true)` trên pod hiện tại.

### Bài 12 — Đo độ hồi phục của resource pool

Khởi tạo PostgreSQL Hikari pool nhỏ, outbound HTTP pool nhỏ và 12 clients gọi một endpoint chậm. Sau khi 6 clients cancel:

- Đợi 6 worker callbacks terminal hoặc trạng thái `UNKNOWN` rõ.
- JDBC active count phải về mức bình thường khi transaction kết thúc.
- HTTP response bodies phải được consume/close/dispose.
- Thử gửi 2 yêu cầu mới; chúng phải hoàn tất trong deadline.
- Nếu vẫn có 6 workers chạy hợp lệ theo policy, report điều đó **thay vì ép activeCount=0**.

**Đáp án định hướng:** Không có một metric đơn lẻ đủ chứng minh leak-free. Kết hợp terminal task probes, actual resource close, connection pool metrics và requests sau cancellation.

### Bài 13 — Viết báo cáo phạm vi kiểm chứng

Hoàn thiện mẫu:

```text
Requirement: CANCEL-TRANSACTION-008
Test: QuoteCancellationPostgresIT.cancelBeforeCommitRollsBack...
Real:
  Spring transaction interceptor, JdbcTemplate, PostgreSQL Testcontainers,
  two application/test threads and committed DB queries
Test-only:
  ControlledCommitGate after INSERT, CancellationSignal
Stimulus:
  Signal cancel while transaction is paused before commit
Evidence:
  Reached gate, uncommitted row invisible, CancellationException
  escaped Spring service proxy, committed row count = 0
Excluded:
  HTTP socket disconnect, provider HTTP cancel, Kafka, process kill,
  S3, network DB query cancellation
Residual:
  Race with DB commit outside controlled gate,
  multi-pod fencing, downstream provider uncertain outcome
```

**Tiêu chí đạt:** reviewer hiểu test đo **cooperative cancellation + rollback**, không đo transport cancellation hay externally committed side effects. Một lần call `Future.cancel(true)` và thấy `isCancelled=true` không thay thế các oracle committed-state.

### Bảng nghiệm thu thực hành

| Chủ đề | Bằng chứng cần có |
|---|---|
| Taxonomy | Transport cancel, deadline, explicit cancel và durable cancel phân biệt |
| Before commit | Transaction rollback và DB committed row count=0 |
| After commit | Result vẫn tồn tại, lookup/idempotency đúng |
| Thread/future | Task completion khác `Future.isCancelled` |
| Reactive | Cancel signal/cleanup hook, không suy driver rollback |
| HTTP | Socket thật, read/close một phần, callback/resource terminal |
| Downstream | Provider received request trước timeout, logical effect/idempotency |
| Cluster | Conditional DB transition, owner fencing, cancel/commit race |
| Background | Durable state, cancel request, cleanup/recovery |
| CI | Dynamic ports, bounded latches, cleanup theo ownership |

## 30. Checklist trước khi kết luận một request cancellation test đã PASS

- [ ] Đã phân biệt rõ client disconnect, client timeout, server deadline, user cancel command và future/reactive cancellation.
- [ ] Có định nghĩa cụ thể “hủy thành công” cho **business operation**, không chỉ socket hoặc Future.
- [ ] Chính sách trước commit/sau commit được mô tả trong acceptance criteria.
- [ ] Không giả định client đóng tab là server tự interrupt worker hoặc rollback PostgreSQL.
- [ ] Không assert HTTP 499 là response chuẩn từ Spring Boot.
- [ ] Nếu response đã bắt đầu stream, không mong server đổi thành error JSON.
- [ ] Deadline được tính theo tổng budget/remaining time, không nhân vô hạn qua retries.
- [ ] Mỗi outbound call có connect/read/acquire/overall timeouts phù hợp.
- [ ] Cancellation signal được truyền theo request/operation ID, không dùng cờ global.
- [ ] Task CPU dài kiểm tra signal/interrupted flag ở safe points có bounded latency.
- [ ] `Thread.interrupt` không bị dùng thay business rollback/transaction check.
- [ ] `Future.cancel(true)` được phân biệt với thực tế task đã terminal.
- [ ] `CompletableFuture.cancel` không bị coi là bảo đảm interrupt hoặc socket close.
- [ ] Spring MVC `DeferredResult` timeout/error/completion callbacks được hiểu đúng semantics.
- [ ] `onCompletion` không tự được đếm là client cancellation.
- [ ] MVC streaming mở source trong callback, dùng `try-with-resources` để close trên error.
- [ ] Servlet output stream do container sở hữu, không đóng sai phạm vi.
- [ ] Reactor `StepVerifier.thenCancel` chỉ được báo là subscription cancellation.
- [ ] Reactor/WebFlux resources được release cả complete/error/cancel paths.
- [ ] Blocking JDBC/HTTP trong reactive chain không bị coi là tự cancellable.
- [ ] `@Transactional` service được gọi qua Spring proxy và dùng datasource/transaction manager thật.
- [ ] Test rollback đọc committed DB state từ connection/transaction độc lập.
- [ ] JUnit method không dùng `@Transactional` để che dữ liệu commit trong thread khác.
- [ ] Có test cancel **trước** DB COMMIT và cancel **sau** DB COMMIT.
- [ ] Khi cancel và commit đồng thời, có conditional DB update/locking/version/fencing rõ.
- [ ] Cancel command nhiều lần là idempotent và có tenant/owner authorization.
- [ ] Worker stale không được commit terminal state khi lease/owner token hết hiệu lực.
- [ ] Không xóa business row/outbox đã commit chỉ vì client response bị mất.
- [ ] HTTP POST mutation có idempotency key hoặc reconciliation khi provider outcome unknown.
- [ ] Test provider timeout phân biệt request chưa tới server với provider đã nhận/commit.
- [ ] Nếu dùng WireMock/stateful stub, đã nêu đây là test double, không phải provider live.
- [ ] Kafka outbox/consumer ack không được suy từ request socket; broker boundary được test riêng.
- [ ] S3 multipart cancel có abort/lifecycle cleanup, không giả process kill chạy `finally`.
- [ ] Long background job có durable operation status/lease và cancel endpoint khi yêu cầu.
- [ ] Hủy Spring Batch job không được giả tự rollback những chunks đã commit.
- [ ] Không dùng `Thread.stop` hoặc `catch(Exception)` rồi return success để “hủy” công việc.
- [ ] Có test resource close/connection pool phục hồi trên success, timeout, cancel và failure.
- [ ] Không dùng chỉ metric active=0 để chứng minh file/socket/connection thật đã đóng.
- [ ] HTTP cancel test dùng `RANDOM_PORT`/socket thật nếu claim kiểm tra TCP disconnect.
- [ ] Client đọc một phần response rồi đóng stream; server có completion/cleanup oracle riêng.
- [ ] Không ép assertion `Broken pipe` ngay tức thời trên mọi OS/Servlet container.
- [ ] Fault injection có latch ở **đúng phase** thay vì `Thread.sleep` đoán thời điểm.
- [ ] Mọi latch, Future, DB lock và HTTP call trong test có timeout hữu hạn.
- [ ] Trong `finally` luôn release gate/close client/shutdown executor trước cleanup DB.
- [ ] Test fixtures có operation IDs riêng; không xóa state của suite khác.
- [ ] Spring TestContext không giữ datasource/proxy tới container đã stop.
- [ ] Không dọn DB row khi worker còn có thể late-write sau cancellation.
- [ ] JUnit report xác nhận test methods được thực thi, không skipped/0 tests.
- [ ] Báo cáo cuối nêu rõ ranh giới **đã chứng minh** và residual risk của process kill, network, provider, Kafka, storage.

## 31. Tổng kết

**Kiểm tra hủy yêu cầu khi công việc chưa hoàn thành** đòi hỏi phân biệt ba câu hỏi: **client còn chờ không**, **server work thực sự đã ngừng chưa**, và **tác dụng phụ đã commit đến đâu**. Một HTTP socket bị đóng, một `Future` được đánh dấu canceled hoặc một Reactor subscription có `CANCEL` chỉ là tín hiệu ở **một tầng**. Không tín hiệu nào tự làm mọi transaction, HTTP provider, Kafka publisher và S3 upload rollback theo.

Đối với thao tác chưa commit, dùng cooperative cancellation/deadline và transaction boundary rõ, rồi kiểm chứng bằng JUnit, Spring TestContext và PostgreSQL Testcontainers: fault xảy ra **sau INSERT trước COMMIT**, exception đi qua transaction interceptor, DB committed state trở về không có row. Đối với thao tác đã commit, cần operation status, idempotency key, outbox và/hoặc compensation. Đối với HTTP streaming, test client đóng socket thật và assert nguồn/connection/task được giải phóng; với downstream POST, test tình huống **provider đã xử lý nhưng response mất** thay vì coi timeout là chưa có side effect.

Trong CI, chọn **một ranh giới thất bại có thể điều phối bằng latch cho mỗi scenario**, dùng bounded deadlines, fixture riêng và terminal-state oracle. Lộ trình hợp lý là Java cancellation token tests → Spring/PostgreSQL rollback/commit tests → HTTP socket cancellation + stateful outbound stub → durable operation/cluster/fencing → Kafka/S3/process recovery khi thực sự cần. Đừng gọi một test đã chứng minh future cancellation là “exactly-once distributed cancellation”.

**Câu hỏi tự đánh giá:** Nếu client đóng tab ngay sau khi quote đã COMMIT, kết quả có biến mất không? Nếu `future.cancel(true)` trả true nhưng thread bỏ qua interrupt, worker đã dừng chưa? Nếu provider đã tạo payment nhưng TCP response bị mất, retry có dùng cùng idempotency key không? Nếu worker đã nhận cancel nhưng vừa hoàn thành external side effect, trạng thái nên là `CANCELLED` hay `UNKNOWN/COMPLETED` theo policy? Một bài kiểm thử đáng tin phải trả lời bằng **timeline, commit points, terminal state và resource cleanup được quan sát thật**, không chỉ bằng status hoặc exception.
