# Ghi nhận từng lần thử và dừng retry khi tác vụ bị hủy

## 1. Vì sao retry cần ghi nhận attempt và tôn trọng cancellation?

Trong chương **Thử lại an toàn** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, một HTTP client đáng tin cậy phải xử lý được lỗi mạng tạm thời, timeout, phản hồi 429/503 và tình huống upstream chưa sẵn sàng. Retry có thể giúp thao tác hoàn tất sau lỗi tạm thời, nhưng cũng có thể tạo thêm tải, gửi lặp side effect hoặc tiếp tục làm việc sau khi caller đã bỏ yêu cầu.

Một chính sách retry chỉ vận hành được khi trả lời bốn câu hỏi:

1. Đã có bao nhiêu lần thực hiện request? Phải phân biệt **attempt** với **retry**.
2. Mỗi attempt kết thúc thế nào: thành công, lỗi HTTP, lỗi transport, timeout hay bị hủy?
3. Có được phép thử tiếp không? Cần xét loại lỗi, idempotency, body có thể phát lại, deadline và retry budget.
4. Ai có quyền dừng? Khi caller hủy subscription, client disconnect hoặc service shutdown, chuỗi retry phải dừng và giải phóng tài nguyên.

Ví dụ ứng dụng gửi yêu cầu tạo phiếu nhập kho:

- Attempt đầu gửi request nhưng upstream trả 503.
- Client chờ backoff rồi thực hiện attempt thứ hai.
- Attempt thứ hai đã gửi body; server có thể đã ghi nhận thao tác nhưng response bị mất.
- Caller đóng màn hình và hủy tác vụ trong lúc client đang chờ retry.
- Nếu client không truyền cancellation xuống HTTP exchange và timer, công việc có thể vẫn chạy, gửi thêm request và tạo side effect ngoài mong muốn.

Bài học này tập trung vào **ghi nhận attempt, quản lý retry state và dừng đúng lúc khi tác vụ bị hủy**. Ví dụ dùng Java 17+, Spring WebClient/Reactor và JDK HttpClient; phần lifecycle của JDK HttpClient được ghi rõ theo phiên bản.

## 2. Phân biệt logical operation, attempt và network exchange

Ba khái niệm cần được theo dõi riêng:

| Khái niệm | Định nghĩa | Ví dụ |
| --- | --- | --- |
| Logical operation | Một ý định nghiệp vụ của caller | Tạo phiếu nhập kho với operation key `op-991` |
| Attempt | Một lần ứng dụng thực thi request cho logical operation đó | Gửi POST lần đầu, rồi gửi lại lần hai |
| Network exchange | Một lần trao đổi HTTP thực tế ở transport | Request/response, redirect, auth challenge hoặc retry nội bộ |

Một logical operation có thể có nhiều attempt. Một attempt cũng có thể có nhiều network exchange nếu transport xử lý redirect hoặc authentication follow-up. Vì vậy, đếm số lần gọi method Java không nhất thiết bằng số request đến upstream.

~~~mermaid
flowchart TD
    A["Logical operation: op-991"] --> B["Attempt 1"]
    B --> C["Network exchange 1"]
    C --> D["HTTP 503"]
    D --> E["Ghi attempt 1 thất bại"]
    E --> F["Backoff"]
    F --> G["Attempt 2"]
    G --> H["Network exchange 2"]
    H --> I{"Response hoặc lỗi"}
    I -- "200/201" --> J["Logical operation hoàn tất"]
    I -- "503 / lỗi retryable" --> K["Xét retry budget"]
    K -- "Còn budget" --> F
    K -- "Hết budget" --> L["Logical operation thất bại"]
    I -- "Caller cancel" --> M["Dừng timer, cancel exchange, cleanup"]
~~~

### 2.1. Các bộ đếm cần phân biệt

- `attempt_number`: số thứ tự attempt bắt đầu từ 1 trong một logical operation.
- `retry_count`: số lần đã quyết định retry sau một attempt thất bại; attempt đầu tiên chưa phải retry.
- `network_exchange_count`: số exchange thực tế nếu transport có thể quan sát.
- `retry_budget_remaining`: số retry còn được phép.
- `elapsed_total_ms`: thời gian từ lúc bắt đầu logical operation.
- `attempt_elapsed_ms`: thời gian của từng attempt.
- `backoff_ms`: thời gian chờ trước attempt tiếp theo.
- `cancelled`: logical operation hoặc attempt bị hủy bởi caller/subscriber.

Nếu cấu hình tối đa 3 lần retry, số attempt tối đa thông thường là **4**: một attempt ban đầu và tối đa ba lần retry. Không đặt metric `attempt_count=3` rồi diễn giải đó là “3 retries”.

### 2.2. ID ổn định và ID theo attempt

| ID | Vòng đời | Khi retry |
| --- | --- | --- |
| Operation ID | Một thao tác nghiệp vụ | Giữ nguyên |
| Idempotency key | Một thao tác có side effect theo hợp đồng API | Giữ nguyên giữa các attempt của cùng thao tác |
| Correlation/trace ID | Theo logical operation hoặc trace context | Thường giữ nguyên trong một trace |
| Attempt ID | Một lần gửi riêng | Tạo mới mỗi attempt |
| Network exchange ID | Một lần exchange transport | Có thể khác giữa các follow-up |

Không tạo idempotency key mới cho mỗi retry nếu mục đích là bảo vệ cùng một thao tác khỏi bị thực hiện hai lần. Ngược lại, attempt ID phải phân biệt được lần thử thứ nhất với lần thử thứ hai để điều tra.

## 3. Vòng đời retry: lỗi, quyết định, backoff và attempt tiếp theo

Một retry policy nên có các giai đoạn tách biệt:

1. Bắt đầu logical operation và tạo state theo subscription/call.
2. Bắt đầu attempt, cấp attempt number và ghi thời điểm.
3. Gửi request và ghi nhận kết quả HTTP/transport.
4. Kết thúc attempt, ghi duration và outcome.
5. Nếu lỗi retryable, còn retry budget và caller chưa hủy, ghi retry decision.
6. Chờ backoff có giới hạn.
7. Kiểm tra deadline/cancellation rồi bắt đầu attempt tiếp theo.
8. Kết thúc logical operation đúng một lần với success, error hoặc cancel.

~~~mermaid
sequenceDiagram
    participant Caller
    participant Policy as Retry policy
    participant Client as HTTP client
    participant Server as Upstream
    Caller->>Policy: start operation
    Policy->>Client: attempt 1
    Client->>Server: HTTP request
    Server-->>Client: 503
    Client-->>Policy: HTTP failure
    Policy->>Policy: record attempt 1
    Policy->>Policy: retry allowed?
    Policy->>Policy: wait backoff
    Policy->>Client: attempt 2
    Client->>Server: HTTP request
    Server--xClient: response lost
    Caller--xPolicy: cancel operation
    Policy->>Client: cancel in-flight request
    Policy->>Policy: record cancellation / unknown outcome
    Policy-->>Caller: cleanup complete
~~~

**Retry chỉ được tạo ra từ lỗi được policy cho phép.** Cancellation là một tín hiệu kết thúc riêng, không phải HTTP status hay lỗi transient để retry tiếp.

## 4. Ghi nhận từng attempt: những dữ liệu nào cần có?

Mỗi attempt nên được ghi bằng structured event, thay vì chỉ in một dòng log tổng cho toàn bộ logical operation.

| Trường | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `operation_id` | `op-991` | Cùng một thao tác nghiệp vụ |
| `attempt_id` | `att-2-7f31` | Nhận diện lần thử riêng |
| `attempt_number` | 2 | Thứ tự bắt đầu attempt |
| `retry_count_before_attempt` | 1 | Đã retry bao nhiêu lần trước attempt này |
| `dependency` | `warehouse-provider` | Hệ thống đích |
| `operation` | `createReceipt` | Tên nghiệp vụ |
| `method` | POST | HTTP method |
| `route_template` | `/v1/receipts` | Route không chứa ID nhạy cảm |
| `started_at` | Timestamp | Thời điểm bắt đầu |
| `duration_ms` | 142 | Thời gian attempt |
| `outcome` | HTTP_ERROR | Kết quả attempt |
| `http_status` | 503 | Có khi đã nhận HTTP response |
| `failure_kind` | HTTP_STATUS / TIMEOUT / CONNECT | Phân loại nguyên nhân |
| `retry_decision` | RETRY / STOP | Quyết định sau attempt |
| `backoff_ms` | 300 | Thời gian chờ nếu retry |
| `cancel_reason` | CALLER_DISCONNECTED | Lý do hủy nếu biết |

Không phải trường nào cũng có ở mọi attempt. Ví dụ DNS failure không có HTTP status; caller cancel trong backoff không có attempt mới; attempt bị timeout có thể không biết server đã xử lý đến đâu.

### 4.1. Một bộ outcome nhất quán

Có thể định nghĩa các outcome ở tầng ứng dụng:

| Outcome | Ý nghĩa |
| --- | --- |
| `SUCCESS` | Response và contract được chấp nhận |
| `HTTP_ERROR` | Có HTTP response nhưng status không được chấp nhận |
| `TRANSPORT_ERROR` | DNS, connect, TLS hoặc I/O failure |
| `TIMEOUT` | Vượt timeout/deadline được cấu hình |
| `DECODE_ERROR` | Body không thể giải mã theo contract |
| `CANCELLED` | Caller/operation hủy attempt |
| `UNKNOWN_REMOTE_OUTCOME` | Không biết upstream đã commit side effect hay chưa |

Outcome của attempt và outcome của logical operation có thể khác nhau. Ví dụ attempt 1 có HTTP_ERROR 503, attempt 2 thành công; logical operation cuối cùng là SUCCESS. Nếu attempt 2 bị caller cancel sau khi body đã gửi, logical operation có thể kết thúc CANCELLED ở phía client nhưng remote outcome vẫn UNKNOWN.

## 5. Không dùng state mutable chung cho nhiều logical operations

Một HTTP client singleton có thể phục vụ nhiều request đồng thời. Nếu lưu bộ đếm attempt trong field của singleton service, các operation sẽ ghi đè hoặc tăng chung một bộ đếm.

Ví dụ sai:

~~~java
@Service
public class UnsafeGateway {
    private int attemptNumber; // Dùng chung cho mọi caller.

    public Mono<Result> create(Command command) {
        return Mono.defer(() -> {
            attemptNumber++;
            return callUpstream(command);
        });
    }
}
~~~

Hai request cùng chạy có thể làm bộ đếm nhảy từ 1 lên 2 dù mỗi operation mới chỉ thực hiện attempt đầu tiên. Log và retry policy sẽ sai.

State attempt phải được tạo **bên trong ranh giới của mỗi subscription/logical operation**:

~~~java
public Mono<Result> create(Command command) {
    return Mono.defer(() -> {
        AtomicInteger attemptNumber = new AtomicInteger();

        return Mono.defer(() -> {
            int currentAttempt = attemptNumber.incrementAndGet();
            return callUpstream(command, currentAttempt);
        }).retryWhen(retryPolicy);
    });
}
~~~

Outer `Mono.defer` tạo một bộ đếm mới mỗi lần có subscriber. Inner `Mono.defer` chạy lại mỗi khi retry resubscribe nguồn, tăng attempt number cho đúng logical operation đó.

Không giữ `AtomicInteger` ở field chỉ để “thread-safe”: atomic bảo vệ thao tác tăng, nhưng không sửa được lỗi **chia sẻ sai phạm vi**. Mỗi operation cần state riêng.

## 6. Reactor RetrySignal: đếm retry và ghi nhận quyết định

Với Reactor, `retryWhen(Retry)` nhận một policy mô tả khi nào được retry và cách xử lý retry signal.

Một ví dụ cấu hình:

~~~java
import java.time.Duration;
import reactor.util.retry.Retry;

Retry retryPolicy = Retry.backoff(3, Duration.ofMillis(200))
        .maxBackoff(Duration.ofSeconds(2))
        .jitter(0.25)
        .filter(this::isRetryable)
        .doBeforeRetry(signal -> {
            long retriesAlreadyPerformed = signal.totalRetries();
            Throwable failure = signal.failure();

            retryRecorder.record(
                    retriesAlreadyPerformed + 1,
                    classify(failure));
        });
~~~

Ở đây `Retry.backoff(3, ...)` cho phép tối đa **ba lần retry** sau attempt ban đầu. `RetrySignal.totalRetries()` là số retry đã được thực hiện trước quyết định hiện tại; tại tín hiệu retry đầu tiên giá trị là 0. Do đó:

- Attempt hiện tại vừa thất bại: `totalRetries() + 1`.
- Retry sắp thực hiện: số thứ tự retry là `totalRetries() + 1`.
- Attempt sắp bắt đầu: số thứ tự attempt là `totalRetries() + 2`.

`RetrySignal` còn cung cấp `failure()` để phân loại lỗi. Không log toàn bộ exception message hoặc response body; dùng failure kind, status và dependency đã được lọc.

### 6.1. Filter phải là allowlist lỗi retryable

~~~java
import java.io.IOException;
import org.springframework.web.reactive.function.client.WebClientRequestException;
import org.springframework.web.reactive.function.client.WebClientResponseException;

boolean isRetryable(Throwable error) {
    if (error instanceof WebClientResponseException responseError) {
        int status = responseError.getStatusCode().value();
        return status == 429 || status == 502
                || status == 503 || status == 504;
    }

    return error instanceof IOException
            || error instanceof WebClientRequestException;
}
~~~

Ví dụ trên minh họa allowlist. Trong code production cần xét cause cụ thể của `WebClientRequestException`, deadline, loại operation và body replayability. Không retry mọi exception; đặc biệt không retry lỗi decode/validation, lỗi lập trình, 400/401/403/404/409/422 hoặc cancellation theo một policy chung.

Nếu timeout được phát dưới dạng `TimeoutException`, chỉ retry khi thao tác an toàn, deadline còn đủ và remote outcome có thể đối soát. Một timeout sau POST không chứng minh server chưa xử lý.

### 6.2. Ghi nhận retry decision và backoff riêng

Attempt failure và retry decision là hai event khác nhau:

- `attempt_failed`: attempt đã kết thúc với lỗi.
- `retry_scheduled`: policy quyết định retry và xác định delay.
- `attempt_started`: attempt tiếp theo thực sự bắt đầu.
- `operation_cancelled`: caller hủy trước khi attempt kế tiếp bắt đầu.

Có thể dùng `doBeforeRetry` để ghi retry decision; duration backoff có thể được lấy từ RetrySignal/policy hoặc tính ở tầng orchestration. Không ghi một `attempt_started` ngay khi mới schedule retry: caller có thể cancel trong lúc chờ và attempt đó sẽ không bao giờ xảy ra.

## 7. Ví dụ WebClient: ghi nhận từng attempt và toàn bộ operation

Ví dụ dưới đây dùng state riêng cho mỗi subscription. `AttemptRecorder` và `OperationRecorder` là abstraction do ứng dụng định nghĩa để gửi metrics/log an toàn.

~~~java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;
import reactor.core.publisher.SignalType;
import reactor.util.retry.Retry;

public final class ReceiptGateway {
    private final WebClient client;
    private final AttemptRecorder attemptRecorder;
    private final OperationRecorder operationRecorder;

    public ReceiptGateway(
            WebClient client,
            AttemptRecorder attemptRecorder,
            OperationRecorder operationRecorder) {
        this.client = client;
        this.attemptRecorder = attemptRecorder;
        this.operationRecorder = operationRecorder;
    }

    public Mono<Receipt> create(
            CreateReceipt command,
            String operationId,
            String idempotencyKey) {

        return Mono.defer(() -> {
            AtomicInteger attemptCounter = new AtomicInteger();
            long operationStarted = System.nanoTime();

            Retry retryPolicy = Retry.backoff(
                            2, Duration.ofMillis(200))
                    .maxBackoff(Duration.ofSeconds(2))
                    .filter(this::isRetryable)
                    .doBeforeRetry(signal ->
                            operationRecorder.retryScheduled(
                                    operationId,
                                    signal.totalRetries() + 1,
                                    classify(signal.failure())));

            Mono<Receipt> attempts = Mono.defer(() -> {
                int attempt = attemptCounter.incrementAndGet();
                long attemptStarted = System.nanoTime();
                AtomicReference<Throwable> failure =
                        new AtomicReference<>();

                return client.post()
                        .uri("/v1/receipts")
                        .header("Idempotency-Key", idempotencyKey)
                        .header("X-Operation-ID", operationId)
                        .header("X-Attempt-Number",
                                Integer.toString(attempt))
                        .bodyValue(command)
                        .retrieve()
                        .bodyToMono(Receipt.class)
                        .doOnNext(receipt ->
                                attemptRecorder.responseReceived(
                                        operationId,
                                        attempt,
                                        receipt))
                        .doOnError(failure::set)
                        .doFinally(signal -> {
                            long elapsed = System.nanoTime()
                                    - attemptStarted;
                            attemptRecorder.finished(
                                    operationId,
                                    attempt,
                                    signal,
                                    elapsed,
                                    failure.get());
                        });
            });

            return attempts
                    .retryWhen(retryPolicy)
                    .doFinally(signal ->
                            operationRecorder.finished(
                                    operationId,
                                    signal,
                                    System.nanoTime()
                                            - operationStarted));
        });
    }

    private boolean isRetryable(Throwable error) {
        // Implement allowlist status/transport và kiểm tra operation policy.
        return false;
    }

    private String classify(Throwable error) {
        // Trả nhãn đã kiểm soát, không dùng exception message làm label.
        return error.getClass().getSimpleName();
    }
}
~~~

Các kiểu `Receipt`, `CreateReceipt`, `AttemptRecorder` và `OperationRecorder` là thành phần minh họa cần được định nghĩa trong ứng dụng. `responseReceived(...)` không nên log toàn bộ DTO nếu DTO có dữ liệu nhạy cảm; chỉ ghi outcome/status hoặc mã đã được cho phép.

### 7.1. Vì sao đặt doFinally bên trong và bên ngoài retry?

- `doFinally` nằm **bên trong** nguồn attempt: được gọi cho mỗi lần attempt kết thúc bằng complete, error hoặc cancel.
- `doFinally` nằm **bên ngoài** `retryWhen`: được gọi một lần cho subscription logical operation sau khi retry kết thúc, lỗi cuối cùng hoặc caller cancel.

Khi attempt 1 lỗi và retry được thực hiện, `doFinally` của attempt 1 nhận `ON_ERROR`. Khi attempt 2 thành công, `doFinally` của attempt 2 nhận `ON_COMPLETE`. Cuối cùng, outer `doFinally` ghi logical operation hoàn tất.

Nếu caller cancel trong backoff, không có attempt mới. Outer `doFinally` nhận `CANCEL`; attempt đã lỗi trước đó vẫn có event `ON_ERROR`.

### 7.2. Không để recorder làm thay đổi kết quả request

Recorder/metrics callback nên nhanh, không blocking và không ném exception vào reactive pipeline. Nếu ghi log hoặc publish event cần I/O, hãy chuyển sang cơ chế telemetry phù hợp và giới hạn buffer. Một metrics exporter lỗi không nên làm một request HTTP vốn thành công trở thành thất bại.

Tránh log headers/body ở chế độ đầy đủ khi ghi attempt. Những dữ liệu cần thiết nên là dependency, operation, attempt number, failure kind, status, duration và cancellation reason đã được chuẩn hóa.

## 8. RetryWhen và cancellation: cancellation không phải retryable error

Trong Reactive Streams, downstream có thể hủy subscription bằng `cancel()`. Với Reactor, hủy subscription là một tín hiệu điều khiển, không phải `onError`.

Khi caller cancel:

- Publisher upstream nhận cancellation nếu có hỗ trợ propagation.
- HTTP connector có thể hủy request đang hoạt động hoặc ngừng đọc body.
- Timer/backoff đang chờ có thể bị hủy.
- `doFinally` có thể quan sát `SignalType.CANCEL`.
- `retryWhen` không được kích hoạt chỉ vì subscription bị cancel.

**Không viết một retry policy biến cancellation thành lỗi transient.** Cancellation thường biểu thị caller không còn cần kết quả, hoặc service đang dừng. Retry sau cancellation sẽ tiếp tục dùng tài nguyên trái với ý định của caller.

### 8.1. Phân biệt cancel với timeout

Hai trường hợp này khác nhau:

| Tình huống | Tín hiệu downstream | Retry có thể xảy ra? |
| --- | --- | --- |
| Caller disconnect và cancel subscription | `CANCEL` | Không; subscription đã dừng |
| Service chủ động dispose subscription | `CANCEL` | Không |
| `Mono.timeout(...)` hết hạn | Thường phát `TimeoutException` rồi cancel upstream | Có thể, nếu filter cho phép |
| Connect/read timeout từ transport | Error signal tùy connector | Có thể, theo allowlist và budget |
| Thread bị interrupt trong code đồng bộ | `InterruptedException`/interrupt flag | Phải dừng và bảo toàn interrupt |
| HTTP 503 | HTTP error signal | Có thể theo policy |

Timeout operator thường biến quá hạn thành lỗi ở phía downstream, vì vậy retry policy đặt bên ngoài nó có thể nhận `TimeoutException`. Nếu không muốn timeout đó được retry, hãy loại nó khỏi filter hoặc đặt deadline tổng bên ngoài toàn bộ retry chain.

### 8.2. Hủy trong backoff

Giả sử attempt 1 lỗi, retry policy chờ 10 giây, nhưng caller cancel sau 200 ms. Kết quả mong muốn:

1. Ghi nhận attempt 1 đã thất bại.
2. Ghi nhận retry đã được schedule nếu policy đã quyết định.
3. Cancel timer/backoff.
4. Không bắt đầu attempt 2.
5. Ghi nhận logical operation kết thúc với `CANCEL`.
6. Không tạo thêm network request.

Không ghi attempt 2 là thất bại hoặc cancelled nếu attempt 2 **chưa từng bắt đầu**. Hãy ghi event `retry_abandoned` hoặc `operation_cancelled_during_backoff` nếu cần phân biệt.

## 9. Hủy trong lúc HTTP request đang chạy

Khi cancellation đến trong lúc request đã gửi, client cần truyền cancellation xuống transport. Với WebClient/Reactor Netty, cancellation được truyền qua reactive subscription và connector có thể dừng exchange, đóng/discard body hoặc giải phóng connection theo tình trạng giao thức.

Tuy nhiên, **cancel không phải rollback**:

- Server có thể đã nhận toàn bộ body.
- Server có thể đã commit database transaction.
- Response có thể đang trên đường về nhưng bị caller hủy.
- Một phần dữ liệu response có thể đã được đọc.
- Một stream có thể bị ngắt sau một số event đã phát.

Vì vậy, kết quả client thấy `CANCEL` không đủ để kết luận nghiệp vụ thất bại hoặc chưa xảy ra.

### 9.1. Ví dụ ghi nhận cancellation

~~~java
import java.util.concurrent.atomic.AtomicBoolean;
import reactor.core.publisher.Mono;
import reactor.core.publisher.SignalType;

AtomicBoolean cancelled = new AtomicBoolean();

Mono<String> source = Mono.<String>never()
        .doOnCancel(() -> cancelled.set(true))
        .doFinally(signal -> {
            if (signal == SignalType.CANCEL) {
                metrics.operationCancelled();
            }
        });

Disposable subscription = source.subscribe();
subscription.dispose();

assert cancelled.get();
~~~

Ví dụ minh họa lifecycle của một publisher. Trong HTTP client thật, thay `Mono.never()` bằng request WebClient; không gọi `dispose()` ngay lập tức ngoài bài test nếu chưa muốn hủy thao tác.

### 9.2. Cancel response body và release

Nếu đang đọc streaming response:

~~~java
Flux<Event> stream = webClient.get()
        .uri("/v1/events")
        .retrieve()
        .bodyToFlux(Event.class)
        .doFinally(signal -> {
            if (signal == SignalType.CANCEL) {
                streamMetrics.cancelled();
            }
        });
~~~

Khi subscriber dùng `take(n)`, `timeout` hoặc tự dispose, cancellation được gửi upstream. Connector chịu trách nhiệm dọn tài nguyên của exchange. Với API low-level dùng `DataBuffer`, `InputStream` hoặc raw response, ứng dụng phải tuân thủ ownership và release/close tương ứng; không giữ body stream ngoài lifecycle của response.

## 10. Đảm bảo cleanup chạy đúng một lần

Một request có thể giữ tài nguyên như:

- Lease connection từ pool.
- Response body/InputStream.
- File handle của upload/download.
- Temporary file hoặc buffer.
- Semaphore/bulkhead permit.
- Timer/scheduled task.
- Tracing span hoặc operation context.

Cleanup phải chạy khi complete, error **và** cancel. Với tài nguyên bất đồng bộ, Reactor cung cấp `usingWhen` để khai báo cleanup theo các đường kết thúc.

~~~java
Mono<Result> operation = Mono.usingWhen(
        acquirePermit(),
        permit -> callPartner()
                .doFinally(signal ->
                        attemptMetrics.finished(signal)),
        permit -> releasePermit(permit),
        (permit, error) -> releasePermit(permit),
        permit -> releasePermit(permit)
);
~~~

`acquirePermit()`, `callPartner()` và `releasePermit(...)` là API minh họa của ứng dụng. `usingWhen` có các cleanup path cho complete, error và cancel. Nếu có retry, cần quyết định tài nguyên thuộc **mỗi attempt** hay **toàn logical operation**:

- Permit giới hạn concurrency có thể được giữ trong toàn logical operation, kể cả backoff, hoặc chỉ trong attempt; chọn theo ý nghĩa bulkhead.
- Connection lease thường thuộc attempt/exchange và phải được giải phóng khi attempt kết thúc.
- Một file upload source phải được tạo lại/rewind cho mỗi attempt nếu retry được phép.
- Idempotency key thuộc logical operation và giữ nguyên qua attempts.

Đừng dùng một `doFinally` đơn lẻ thay cho cleanup bất đồng bộ cần await; nếu cần cleanup hoàn tất trước khi báo kết thúc, dùng API lifecycle phù hợp.

## 11. Ghi nhận retry budget và dừng trước khi hết deadline

Một policy nên xét tổng thời gian, không chỉ số lần retry.

Ví dụ caller cho phép tối đa 4 giây:

- Attempt 1 dùng 1.2 giây.
- Backoff dự kiến 500 ms.
- Attempt 2 dự kiến cần ít nhất 1.5 giây.
- Còn 800 ms cho decode và trả kết quả.

Nếu chỉ nhìn `maxRetries=3`, policy có thể bắt đầu attempt tiếp theo dù deadline tổng không còn đủ. Hãy kiểm tra thời gian còn lại trước khi schedule và trước khi bắt đầu attempt.

### 11.1. Logical deadline và attempt timeout

| Giới hạn | Phạm vi | Cách dùng |
| --- | --- | --- |
| Attempt timeout | Một lần HTTP call | Giới hạn response/connect/read theo transport |
| Backoff cap | Thời gian chờ giữa attempts | Không chờ lâu hơn policy/deadline |
| Max retries | Số lần retry sau lỗi | Ngăn retry vô hạn |
| Logical deadline | Toàn bộ operation | Bao gồm attempts, backoff và xử lý |
| Cancellation | Caller không còn cần kết quả | Dừng ngay các bước tiếp theo và cleanup |

Một ví dụ kiểm tra deadline trước khi attempt:

~~~java
Mono<Result> createWithDeadline(
        Command command,
        Instant deadline) {

    return Mono.defer(() -> {
        Duration remaining = Duration.between(
                Instant.now(), deadline);

        if (remaining.isNegative() || remaining.isZero()) {
            return Mono.error(new OperationDeadlineExceeded());
        }

        return callPartner(command)
                .timeout(remaining);
    });
}
~~~

Đoạn trên minh họa kiểm tra deadline cho một attempt; nếu đặt trong retry chain, phải tính lại `remaining` mỗi lần resubscribe bằng `Mono.defer`. `Instant` hữu ích cho deadline truyền qua process; khi đo duration trong cùng process, dùng `System.nanoTime()` để tránh ảnh hưởng đồng hồ hệ thống bị chỉnh.

### 11.2. Backoff phải bị giới hạn bởi thời gian còn lại

Không schedule một retry có backoff 5 giây nếu logical deadline chỉ còn 500 ms. Policy có thể dừng với lỗi cuối cùng/deadline exceeded hoặc trả trạng thái chưa xác định theo nghiệp vụ. Nếu server trả `Retry-After`, hãy xét nó cùng deadline; không chờ vượt quá ngân sách caller.

## 12. Giữ idempotency và body replayability giữa các attempts

Retry chỉ an toàn khi request có thể được gửi lại và server xử lý lặp theo contract.

### 12.1. Giữ cùng idempotency key

~~~java
String operationId = operationIdProvider.next();
String idempotencyKey = operationId;

Mono<Receipt> result = Mono.defer(() ->
        webClient.post()
                .uri("/v1/receipts")
                .header("Idempotency-Key", idempotencyKey)
                .header("X-Operation-ID", operationId)
                .bodyValue(command)
                .retrieve()
                .bodyToMono(Receipt.class))
        .retryWhen(retryPolicy);
~~~

`operationId` và `idempotencyKey` được tạo **bên ngoài attempt publisher** nhưng trong scope của logical operation. Vì vậy các lần resubscribe dùng cùng key. Không tạo key mới bên trong `Mono.defer` của mỗi attempt.

Server phải hỗ trợ idempotency và định nghĩa retention/behavior cho key đó; client chỉ gửi header không tự bảo vệ được side effect nếu server bỏ qua.

### 12.2. Body phải có thể phát lại

Các body sau thường có thể tái tạo:

- DTO/record bất biến được serialize lại mỗi attempt.
- Byte array đã được giữ trong bộ nhớ với giới hạn kích thước.
- File có thể mở lại từ đầu bằng một resource supplier.
- Publisher cold có thể tạo lại nội dung xác định.

Các body có nguy cơ không replay được:

- `InputStream` đã đọc một phần.
- `Flux<DataBuffer>` hot hoặc nguồn chỉ phát một lần.
- File stream đã bị đóng/xóa.
- Upload lấy dữ liệu trực tiếp từ socket.
- Request body có side effect khi được subscribe.

Đưa việc tạo body vào factory theo attempt nếu nguồn có thể tạo lại; không tái sử dụng một InputStream đã tiêu thụ. Nếu không thể replay, dừng retry hoặc dùng protocol upload resumable/chunk ID do server hỗ trợ.

## 13. Retry một Flux: tránh phát lại các phần tử đã được phát

Với `Mono<T>`, thông thường chưa có giá trị nghiệp vụ được phát trước khi lỗi xảy ra. Với `Flux<T>`, publisher có thể đã phát nhiều phần tử rồi mới gặp lỗi.

Ví dụ:

~~~java
Flux<Event> events = webClient.get()
        .uri("/v1/events")
        .retrieve()
        .bodyToFlux(Event.class)
        .retryWhen(retryPolicy);
~~~

Nếu server đã phát Event A, B, C rồi connection reset, `retryWhen` có thể subscribe lại từ đầu. Caller có thể nhận A, B, C lần thứ hai. Đây là **duplicate delivery**, không nhất thiết là duplicate business operation nhưng có thể làm consumer xử lý lặp.

Các biện pháp:

1. API stream cung cấp cursor/offset hoặc `Last-Event-ID`.
2. Lưu checkpoint sau khi consumer xử lý thành công event.
3. Reconnect từ checkpoint đã commit, không từ đầu.
4. Dedupe theo event ID ổn định ở consumer.
5. Đảm bảo side effect của consumer idempotent.
6. Giới hạn số reconnect và thời gian stream.
7. Ghi `stream_attempt`, `last_committed_cursor` và số event đã nhận.

Với stream không có cursor hoặc event ID, không thể bảo đảm exactly-once chỉ bằng `retryWhen`. Hãy thiết kế contract phía server hoặc chấp nhận at-least-once với deduplication.

### 13.1. totalRetriesInARow và transient errors

Reactor có `RetrySignal.totalRetriesInARow()` và cấu hình `transientErrors(true)` để tính retry liên tiếp kể từ lần phát giá trị gần nhất. Điều này có thể hữu ích cho stream dài có nhiều đoạn thành công xen giữa lỗi. Tuy nhiên, một lần phát event thành công không chứng minh consumer đã commit side effect. Reset retry counter không thay thế checkpoint, dedupe hay logical stream lifetime policy.

## 14. Cancellation trong code đồng bộ: interruption phải được bảo toàn

Với code đồng bộ sử dụng RestClient, Apache classic hoặc JDK `HttpClient.send(...)`, cancellation thường được biểu diễn qua thread interruption, task cancellation hoặc một token của ứng dụng.

Một retry loop cần kiểm tra interrupt trước khi bắt đầu attempt và trong backoff:

~~~java
import java.io.IOException;
import java.time.Duration;

public Result executeWithRetry(
        Command command,
        int maxAttempts,
        Sleeper sleeper) throws IOException, InterruptedException {

    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("Operation interrupted");
        }

        long started = System.nanoTime();
        try {
            Result result = callPartner(command);
            recordAttempt(attempt, "SUCCESS",
                    System.nanoTime() - started);
            return result;
        } catch (IOException error) {
            recordAttempt(attempt, "TRANSPORT_ERROR",
                    System.nanoTime() - started);

            if (!isRetryable(error) || attempt == maxAttempts) {
                throw error;
            }

            try {
                sleeper.sleep(backoffFor(attempt));
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                throw interrupted;
            }
        }
    }

    throw new IllegalStateException("Unreachable");
}
~~~

`Sleeper`, `callPartner`, `recordAttempt`, `isRetryable` và `backoffFor` là abstraction minh họa. Điểm quan trọng là khi sleep bị interrupt, code khôi phục interrupt flag và thoát khỏi retry loop.

**Không bắt `InterruptedException` rồi bỏ qua.** Nếu tiếp tục retry, service có thể không shutdown đúng hoặc tiếp tục công việc sau khi executor đã yêu cầu dừng.

### 14.1. Phân biệt interruption và lỗi I/O

- `InterruptedException` khi chờ backoff thường là tín hiệu dừng từ caller/executor.
- `IOException` do connection reset có thể là lỗi retryable tùy operation.
- `InterruptedIOException` có thể biểu diễn I/O bị ngắt/timeout trong một số API; phải xem cause và contract, không tự động xem mọi trường hợp là caller cancel.
- `CancellationException` có thể xuất hiện từ Future API; không retry như một lỗi upstream.

## 15. JDK HttpClient sendAsync: hủy CompletableFuture

JDK `HttpClient.sendAsync(...)` trả về `CompletableFuture`. Caller có thể hủy future nếu tác vụ không còn cần:

~~~java
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.concurrent.CompletableFuture;

CompletableFuture<HttpResponse<String>> future =
        client.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofString());

future.whenComplete((response, error) -> {
    if (error != null) {
        recordAsyncFailure(error);
    } else {
        recordHttpResponse(response.statusCode());
    }
});

// Khi owner/caller quyết định hủy:
boolean cancellationRequested = future.cancel(true);
recordCancellationRequested(cancellationRequested);
~~~

`cancel(true)` yêu cầu hủy future và công việc liên quan theo API. Nó **không bảo đảm server chưa nhận hoặc chưa xử lý request**. Với request body publisher/response body handler dạng stream, phải xem rõ ownership và lifecycle; hủy future không thay thế việc đóng stream mà ứng dụng đã nhận được.

Nếu dùng `orTimeout(...)`, future có thể hoàn tất exceptional do timeout; đó là một kết quả timeout chứ không đồng nhất với caller cancellation. Retry policy phải phân loại riêng.

## 16. Không retry sau khi caller đã hủy: những nơi dễ vô tình tiếp tục

| Anti-pattern | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Tạo retry bằng scheduler độc lập, không gắn vào subscription | Timer vẫn chạy sau khi caller cancel | Dùng Reactor `retryWhen` hoặc cancellable task |
| Dùng `subscribe()` bên trong service để chạy nền | Caller cancel publisher trả về không hủy subscription tự tạo | Trả publisher cho owner hoặc quản lý task handle rõ |
| Dùng `onErrorResume` để biến mọi lỗi thành giá trị mặc định | Che giấu lỗi và có thể kích hoạt flow tiếp theo | Match exception cụ thể |
| Bắt `InterruptedException` rồi tiếp tục loop | Bỏ qua yêu cầu dừng | Restore interrupt và thoát |
| Tạo attempt counter ở field singleton | Nhiều operation dùng chung state | Tạo state trong `defer`/per-call scope |
| Ghi `attempt_started` khi schedule retry | Caller có thể cancel trước attempt | Ghi riêng `retry_scheduled` và `attempt_started` |
| Retry mọi `TimeoutException` | Có thể gửi lại side effect đã commit | Xét idempotency và remote outcome |
| Retry Flux từ đầu sau khi đã phát event | Consumer nhận event trùng | Cursor/checkpoint/dedupe |
| Cleanup chỉ ở `onComplete` | Bỏ qua error/cancel | `doFinally`/`usingWhen` hoặc resource owner |
| Ghi response body/token trong attempt log | Rò dữ liệu nhạy cảm | Allowlist metadata |
| Retry body InputStream đã tiêu thụ | Request sau có body thiếu hoặc lỗi | Tạo stream mới từ source có thể replay |
| Tạo subscription nền không lưu Disposable | Không có handle để hủy | Trả publisher hoặc giữ task handle theo owner |

## 17. Observability: một logical operation, nhiều attempt

Nên có hai lớp event/metric.

### 17.1. Operation-level telemetry

Ghi một lần cho toàn logical operation:

- Operation ID.
- Dependency và operation name.
- Tổng thời gian.
- Tổng attempts/retries.
- Final outcome: SUCCESS, ERROR, CANCELLED hoặc UNKNOWN.
- Cancellation reason nếu biết.
- Deadline/budget đã dùng.
- Có cần reconciliation hay không.

### 17.2. Attempt-level telemetry

Ghi một event cho mỗi attempt thực sự bắt đầu:

- Attempt number và attempt ID.
- Start/end/duration.
- HTTP status nếu có.
- Failure kind/cause category.
- Response bytes hoặc event count nếu cần và an toàn.
- Retry decision và backoff.
- Cancel/cleanup result.

Ví dụ structured log:

~~~json
{
  "event": "http_attempt_finished",
  "operationId": "op-991",
  "attemptId": "att-2-7f31",
  "attemptNumber": 2,
  "dependency": "warehouse-provider",
  "operation": "createReceipt",
  "method": "POST",
  "routeTemplate": "/v1/receipts",
  "outcome": "HTTP_ERROR",
  "httpStatus": 503,
  "durationMillis": 142,
  "retryDecision": "RETRY"
}
~~~

Và khi caller hủy trong backoff:

~~~json
{
  "event": "http_operation_finished",
  "operationId": "op-991",
  "attemptsStarted": 1,
  "retryCount": 1,
  "outcome": "CANCELLED",
  "cancelPhase": "BACKOFF",
  "nextAttemptStarted": false,
  "remoteOutcome": "NOT_DETERMINED"
}
~~~

Đây là dữ liệu minh họa. Không ghi Authorization, Cookie, request body, response body hoặc URL query có secret/PII. Không dùng operation ID/attempt ID làm label của Prometheus metric vì cardinality sẽ tăng không giới hạn; các ID chỉ phù hợp cho log/trace. Metric nên dùng nhãn ít biến động như dependency, operation, outcome và status class.

### 17.3. Không đếm attempt hai lần

Nếu attempt được đo ở `doFinally` bên trong publisher và transport interceptor cũng đếm network exchange, hãy đặt tên khác nhau:

- `http_client_attempts_total`: số lần ứng dụng bắt đầu attempt.
- `http_network_exchanges_total`: số exchange quan sát tại transport.
- `http_retry_decisions_total`: số lần policy quyết định retry.
- `http_operations_cancelled_total`: số logical operations bị hủy.

Một attempt có redirect hoặc authentication challenge có thể tạo nhiều network exchanges. Không cộng các metric này thành một con số không rõ ý nghĩa.

## 18. Kiểm thử retry và cancellation bằng StepVerifier

Reactor Test cung cấp `StepVerifier` để xác minh tín hiệu và thời điểm trong publisher. Test cần chứng minh cả số attempt lẫn việc cancellation dừng retry.

### 18.1. Retry hai lần rồi thành công

~~~java
import java.io.IOException;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import reactor.util.retry.Retry;

@Test
void recordsAttemptsAndSucceedsAfterTwoRetries() {
    AtomicInteger attempts = new AtomicInteger();

    Mono<String> source = Mono.defer(() -> {
        int current = attempts.incrementAndGet();
        if (current < 3) {
            return Mono.error(new IOException("temporary"));
        }
        return Mono.just("ok");
    }).retryWhen(Retry.max(2));

    StepVerifier.create(source)
            .expectNext("ok")
            .verifyComplete();

    assertEquals(3, attempts.get());
}
~~~

Test xác nhận ba attempts gồm một lần đầu và hai retries. Trong bài test thực tế, nên assert thêm số attempt events, retry decisions và duration/budget.

### 18.2. Hủy trong lúc backoff: không có attempt tiếp theo

~~~java
import java.io.IOException;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import reactor.util.retry.Retry;

@Test
void cancellationDuringBackoffPreventsNextAttempt() {
    AtomicInteger attempts = new AtomicInteger();

    Mono<String> source = Mono.defer(() -> {
        attempts.incrementAndGet();
        return Mono.error(new IOException("temporary"));
    }).retryWhen(
            Retry.fixedDelay(5, Duration.ofSeconds(30)));

    StepVerifier.create(source)
            .thenCancel()
            .verify();

    assertEquals(1, attempts.get());
}
~~~

Nguồn phát lỗi ngay ở attempt đầu và retry được schedule sau khoảng chờ dài. StepVerifier cancel subscription trước khi timer hết hạn. Assert `attempts == 1` chứng minh attempt tiếp theo chưa bắt đầu.

### 18.3. Hủy publisher đang chạy

~~~java
import java.util.concurrent.atomic.AtomicBoolean;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

@Test
void cancellationPropagatesToUpstream() {
    AtomicBoolean upstreamCancelled = new AtomicBoolean();

    Mono<String> source = Mono.<String>never()
            .doOnCancel(() -> upstreamCancelled.set(true));

    StepVerifier.create(source)
            .thenCancel()
            .verify();

    assertTrue(upstreamCancelled.get());
}
~~~

Test này xác minh cancellation propagation của publisher giả. Cần integration test với HTTP test server để xác minh connector thực tế đóng/cancel request và giải phóng connection khi caller hủy.

### 18.4. Dùng virtual time để kiểm thử backoff

~~~java
StepVerifier.withVirtualTime(() -> {
    AtomicInteger attempts = new AtomicInteger();

    return Mono.defer(() -> {
        int current = attempts.incrementAndGet();
        if (current < 2) {
            return Mono.error(new IOException("temporary"));
        }
        return Mono.just("ok");
    }).retryWhen(
            Retry.fixedDelay(1, Duration.ofSeconds(10)));
})
.thenAwait(Duration.ofSeconds(10))
.expectNext("ok")
.verifyComplete();
~~~

Virtual time yêu cầu publisher/scheduler được tạo bên trong supplier của `withVirtualTime`. Nếu tạo publisher trước đó và đã capture scheduler thật, test có thể không điều khiển được thời gian như mong muốn.

## 19. Kiểm thử HTTP thật: caller cancel và server đã nhận request

Một test server có thể ghi nhận request, giữ response hoặc đóng socket để kiểm tra:

1. Client gửi attempt đầu.
2. Server ghi nhận operation ID/idempotency key.
3. Server trì hoãn response hoặc đóng kết nối.
4. Caller cancel trước khi backoff kết thúc.
5. Client không gửi attempt mới.
6. Server có thể đã nhận request đầu; test phải phân biệt **không có attempt 2** với **server chưa xử lý attempt 1**.

### 19.1. Ma trận kiểm thử

| Tình huống | Điều cần assert |
| --- | --- |
| Lỗi 503 rồi retry thành công | Attempt count, retry count, final success |
| Hết retry budget | Không có attempt vượt giới hạn |
| Caller cancel trước attempt đầu | Không có HTTP request |
| Caller cancel trong backoff | Không bắt đầu attempt tiếp theo |
| Caller cancel trong exchange | Connector nhận cancel; resource cleanup được quan sát |
| Timeout operator | Phát timeout error, retry theo filter nếu được phép |
| Caller cancel khi timeout đang chờ | Cancel được phân biệt với timeout |
| Service shutdown | Ngừng nhận operation mới, cancel/await operation đang chạy |
| POST body đã được server nhận rồi response mất | Remote outcome UNKNOWN; cùng idempotency key |
| Flux đã phát một số event rồi lỗi | Reconnect từ cursor, không xử lý lặp ngoài ý muốn |
| Body InputStream không replay | Retry bị từ chối hoặc tạo body source mới |
| Recorder/metrics exporter lỗi | Không làm thay đổi kết quả nghiệp vụ |
| Hai logical operations đồng thời | Attempt counters độc lập |
| Một operation có nhiều attempts | Operation ID giữ nguyên, attempt ID khác nhau |

### 19.2. Kiểm tra thứ tự event

Với một logical operation có một lần lỗi rồi bị cancel trong backoff, chuỗi event mong đợi:

~~~text
operation_started
attempt_started(attempt=1)
attempt_failed(attempt=1)
retry_scheduled(retry=1)
operation_cancelled(phase=backoff)
operation_finished(outcome=CANCELLED)
~~~

Không được có:

~~~text
attempt_started(attempt=2)
~~~

vì attempt 2 chưa bắt đầu. Nếu cancel xảy ra trong attempt 2, khi đó phải có `attempt_started(2)` và event kết thúc attempt mang `CANCEL`, sau đó logical operation cũng kết thúc `CANCEL`.

## 20. Tình huống thực hành: tạo phiếu nhập kho có retry

Một ứng dụng gửi lệnh tạo phiếu nhập kho tới Warehouse API:

- `POST /v1/receipts` nhận command và `Idempotency-Key`.
- Server có thể trả 201 với receipt ID.
- Khi quá tải, server trả 503 hoặc 429 kèm `Retry-After`.
- Đôi khi response bị mất sau khi server đã ghi nhận phiếu.
- Caller có thể hủy khi đóng màn hình hoặc request gateway disconnect.
- Một worker background có thể tiếp tục xử lý nếu nghiệp vụ cho phép, nhưng đó phải là một job có ownership riêng.

Thiết kế cần hoàn thành:

1. Tạo một operation ID và idempotency key cho logical operation.
2. Tạo attempt counter trong `Mono.defer` để mỗi subscription có state độc lập.
3. Ghi `attempt_started`, `attempt_finished`, `retry_scheduled` và `operation_finished`.
4. Retry chỉ 429/503/transport failure đã được cho phép, tối đa theo budget.
5. Parse `Retry-After`, backoff có jitter và kiểm tra deadline trước khi schedule.
6. Giữ nguyên idempotency key qua các attempts.
7. Khi caller cancel trong backoff, không bắt đầu attempt mới.
8. Khi caller cancel trong request, cancel publisher/transport và release response body/connection.
9. Nếu response mất sau khi server nhận POST, ghi `UNKNOWN_REMOTE_OUTCOME` và tra cứu operation theo key trước khi tạo thao tác mới.
10. Test với StepVerifier, virtual time và HTTP test server; xác minh số request server thực nhận.

**Tiêu chí đạt:** mỗi attempt được ghi nhận đúng một lần, logical operation có outcome cuối rõ ràng, cancellation dừng timer/request và cleanup, không tạo retry sau cancel, không làm lộ side effect trùng.

## 21. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Sửa như thế nào |
| --- | --- | --- |
| Đếm retries như số attempts | Báo cáo số lần gọi sai | Attempt tối đa = 1 + max retries |
| State attempt ở field singleton | Trộn số liệu giữa caller | State riêng theo subscription |
| Ghi attempt trước khi retry timer kết thúc | Đếm attempt chưa xảy ra | Tách `retry_scheduled` và `attempt_started` |
| Xem cancellation như IOException retryable | Tác vụ tiếp tục sau khi caller bỏ | Cancellation là terminal signal |
| Dùng `subscribe()` bên trong service | Tạo subscription tách khỏi caller | Trả publisher hoặc quản lý task handle |
| Dùng `doOnError` để cleanup duy nhất | Không cleanup khi cancel/complete | `doFinally`/`usingWhen` theo ownership |
| Bỏ qua interrupt | Shutdown không dừng được worker | Restore interrupt và thoát |
| Retry timeout của POST mù quáng | Duplicate transaction | Idempotency key/đối soát |
| Retry Flux từ đầu | Duplicate events | Cursor/checkpoint/dedupe |
| Tạo idempotency key trong attempt | Mỗi retry trở thành thao tác mới | Tạo key một lần cho logical operation |
| Dùng lại InputStream đã đọc | Body attempt sau không đầy đủ | Replayable body source |
| Retry không xét deadline | Kết quả đến sau khi caller hết chờ | Deadline tổng và budget trước mỗi attempt |
| Log raw exception/body | Rò token/PII | Structured metadata allowlist |
| Không test cancellation | Không phát hiện timer/request còn chạy | StepVerifier + integration test |

## 22. Checklist review trước production

1. Có phân biệt logical operation, attempt và network exchange không?
2. Attempt number có bắt đầu từ 1 và retry count có tách riêng không?
3. Attempt state có được tạo trong scope riêng của từng subscription/call không?
4. Mỗi attempt có event bắt đầu, kết thúc, duration và outcome không?
5. Retry decision/backoff có được ghi riêng với attempt_started không?
6. Filter có allowlist lỗi retryable và loại trừ lỗi decode/validation/cancellation không?
7. `maxRetries` có được hiểu là số retry sau attempt đầu không?
8. Caller cancel có truyền xuống HTTP publisher, transport, timer và resource cleanup không?
9. Timeout operator có được phân biệt với caller cancellation không?
10. Code đồng bộ có bảo toàn thread interrupt và dừng backoff không?
11. Body request có thể replay an toàn cho mỗi attempt không?
12. Idempotency key có giữ nguyên cho cùng logical operation không?
13. Retry budget có bị giới hạn bởi deadline tổng không?
14. Flux reconnect có cursor/checkpoint và deduplication không?
15. Response body, connection lease, file và permit có cleanup ở complete/error/cancel không?
16. Metrics/log có phân biệt operation-level và attempt-level không?
17. Test có chứng minh không có attempt tiếp theo khi cancel trong backoff không?
18. Test có xác minh remote outcome vẫn có thể unknown sau cancel/timeout không?

## 23. Tài liệu tham khảo

- [Project Reactor — Retry](https://projectreactor.io/docs/core/release/api/reactor/util/retry/Retry.html): `Retry`, `RetrySignal`, retry count và hook.
- [Project Reactor — RetryBackoffSpec](https://projectreactor.io/docs/core/release/api/reactor/util/retry/RetryBackoffSpec.html): backoff, jitter, filter và retry hooks.
- [Project Reactor — Mono API](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Mono.html): `retryWhen`, `doFinally`, cancellation và timeout.
- [Project Reactor — Reference Guide](https://projectreactor.io/docs/core/release/reference/): Reactive Streams, cancellation, context và resource lifecycle.
- [Spring WebFlux — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): request/response reactive và connector integration.
- [Java HttpClient API](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): `sendAsync`, `CompletableFuture` cancellation và Java 21 lifecycle.
- [HTTP Semantics — RFC 9110](https://www.rfc-editor.org/rfc/rfc9110): method semantics, idempotency và response behavior.

## 24. Ghi nhớ

1. **Logical operation, attempt và network exchange là ba đơn vị khác nhau.** Một operation có nhiều attempts; mỗi attempt có thể có nhiều exchange.
2. **Ghi nhận attempt ở ranh giới thực thi**, không ghi attempt mới khi mới schedule backoff.
3. **Tạo attempt state theo subscription/call**, không đặt bộ đếm mutable dùng chung trên singleton service.
4. **RetrySignal** cho biết số retry đã thực hiện và failure; phân biệt retry count với attempt number.
5. **Cancellation không phải lỗi retryable.** Khi caller hủy, dừng backoff, cancel request và chạy cleanup.
6. **Timeout khác caller cancellation.** Timeout có thể là error signal và chỉ được retry nếu policy cho phép, deadline còn đủ và thao tác an toàn.
7. **Cancel không rollback server.** Sau POST timeout/cancel, remote outcome có thể UNKNOWN; dùng idempotency key và đối soát.
8. **Body phải replay được** nếu muốn retry; stream đã tiêu thụ không thể tự phát lại.
9. **Retry Flux có thể phát trùng event.** Cần cursor/checkpoint, event ID và consumer idempotent.
10. **Đo cả operation lẫn attempt.** Ghi outcome, duration, retry decision, cancellation phase và resource cleanup bằng metadata an toàn.

Ghi nhận chính xác từng attempt và tôn trọng cancellation giúp retry trở thành cơ chế phục hồi có giới hạn. Client có thể dừng đúng lúc, giải phóng tài nguyên, tránh gửi thêm request sau khi caller đã rời đi và vẫn giữ được khả năng đối soát các thao tác mà server có thể đã xử lý.

