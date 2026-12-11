# Kiểm thử retry, Retry-After, idempotency key và số lần gọi

Trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, HTTP client tin cậy phải xử lý URI, headers, method, response, xác thực, timeout, retry và kết nối khi mạng hoặc dịch vụ đối tác không ổn định. Một request có thể trả 429/503, bị reset giữa chừng hoặc không nhận được response dù server đã thực hiện tác vụ. Thiết kế retry đúng chưa đủ: cần **kiểm thử chính xác số lần gọi, khoảng chờ, tính an toàn khi phát lại request và kết quả cuối cùng**.

Bài thuộc chương **Kiểm thử client**, tập trung vào **kiểm thử retry, Retry-After, idempotency key và số lần gọi**. Chúng ta sẽ thực hành Java 17+, JUnit 5, Spring RestClient (Spring Framework 6.1+), MockRestServiceServer (spring-test), MockWebServer 4.x và Spring WebClient/Reactor khi phù hợp. Các ví dụ Spring Boot `@RestClientTest` hướng tới Boot 3.2+; cần kiểm tra import và auto-configuration của phiên bản thực tế nếu dùng Boot 4.x.

> **Nguyên tắc cốt lõi:** `maxAttempts=3` thường nghĩa là **một attempt ban đầu + tối đa hai retries**; `Retry-After` nhận **số giây** hoặc **HTTP-date**, không phải mặc định là milliseconds; và một POST có side effect chỉ được thử lại khi server có **idempotency contract** rõ ràng. Trong cùng logical operation, phải giữ nguyên idempotency key và nội dung nghiệp vụ qua mọi attempts.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt logical operation, HTTP attempt, retry và wire request.
2. Kiểm thử retry cho 429/503, network failures và các non-retryable statuses.
3. Parse `Retry-After` dạng số giây hoặc HTTP-date bằng injected `Clock`.
4. Kiểm thử delay mà không dùng `Thread.sleep` thực tế.
5. Xác minh retry backoff, jitter, max attempts, max wait và total deadline.
6. Dùng MockRestServiceServer kiểm tra thứ tự response và số lần client gửi request.
7. Dùng MockWebServer đếm requests thực qua HTTP engine và socket loopback.
8. Xác minh POST luôn sử dụng cùng `Idempotency-Key` giữa các attempts.
9. Phân biệt idempotency của HTTP methods với idempotency do partner cam kết.
10. Không retry 400/401/403/409/422 hoặc JSON/schema error một cách mù quáng.
11. Nhận diện **outcome unknown** khi POST đã tới server nhưng response bị mất.
12. Kiểm thử cancellation, interruption và retry budget.
13. Dùng Reactor `StepVerifier.withVirtualTime` khi kiểm thử `WebClient.retryWhen`.
14. Kiểm soát retry amplification khi nhiều lớp hoặc nhiều replicas cùng retry.
15. Viết test matrix và metrics giúp quan sát retry trong production.

## 2. Một logical operation có thể tạo nhiều HTTP attempts

Giả sử ứng dụng gọi GET:

~~~http
GET /v1/orders/A-101 HTTP/1.1
Host: orders.partner.example
Accept: application/json
~~~

Server trả:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 2
~~~

Client chờ ít nhất hai giây, sau đó thử lại:

~~~http
GET /v1/orders/A-101 HTTP/1.1
Host: orders.partner.example
Accept: application/json
~~~

Lần hai thành công:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"A-101","status":"PAID"}
~~~

~~~mermaid
sequenceDiagram
    participant App as Application service
    participant C as Retry coordinator
    participant P as Partner API
    App->>C: getOrder(A-101)
    C->>P: Attempt 1 GET
    P-->>C: 503 + Retry-After: 2
    Note over C: Delay >= 2s if budget permits
    C->>P: Attempt 2 GET
    P-->>C: 200 + Order JSON
    C-->>App: OrderView(A-101, PAID)
~~~

Trong ví dụ: có **một logical operation**, **hai HTTP attempts**, **một retry**, **một khoảng chờ** và **một kết quả cuối cùng**.

### 2.1. Lỗi off-by-one thường gặp

| Tên tham số | Ý nghĩa thường gặp | Tổng calls nếu giá trị là 3 |
| --- | --- | --- |
| `maxAttempts` | Bao gồm lần đầu | Tối đa 3 |
| `maxRetries` | Số lần gọi lại **sau lần đầu** | Tối đa 4 |
| Reactor `Retry.max(3)` | Số retries | Tối đa 4 subscriptions |
| `MockRestServiceServer.ExpectedCount.times(3)` | Số mock requests bắt buộc | Chính xác 3 |
| `MockWebServer.getRequestCount()` | Requests mà server loopback đã nhận | Tùy client/transport |

**Luôn đọc semantics của từng thư viện**. `maxRetries=3` không mặc nhiên có nghĩa ba tổng requests.

### 2.2. Một app attempt không nhất thiết bằng một wire request

HTTP engine có thể tự retry một số trường hợp transport tùy implementation, redirect hoặc thực hiện proxy/authentication handshake. Ví dụ ba attempts do service decorator tạo ra có thể tạo nhiều hơn ba requests trên wire.

Vì vậy bộ kiểm thử nên có **hai cấp**:

- Mock/unit test: đếm attempts do retry coordinator tạo.
- HTTP-loopback test: đếm requests thực mà MockWebServer nhận.

## 3. Phân loại lỗi trước khi viết retry policy

Một policy chỉ đúng nếu biết **khi nào không được retry**.

| Tình huống | GET read-only | POST tạo order có server-side idempotency | Kiểm thử bắt buộc |
| --- | --- | --- | --- |
| 200/201 hợp lệ | Không | Không | 1 attempt |
| 429 | Có thể retry | Chỉ nếu contract cho phép | Honor Retry-After |
| 503 | Có thể retry | Chỉ nếu safe replay | Bounded retries |
| 502/504 | Có điều kiện | Có điều kiện | Outcome unknown |
| 408 | Tùy API | Tùy API | Retry budget |
| Connection refused | Có thể | Phân loại kỹ | Transport error |
| Connection reset sau gửi body | Có thể | Không kết luận chưa commit | Same key/reconcile |
| 400 | Không | Không | 1 request |
| 401/403 | Không với cùng credentials | Không | 1 request |
| 404 | Theo port contract | Theo business semantics | Không retry mặc định |
| 409/422 | Thường không | Thường không | Business conflict |
| 200 + malformed JSON | Thường không | Không mù quáng | Protocol error |
| TLS trust/hostname failure | Không | Không | Security failure |
| Caller cancellation | Không | Không | Không gửi retry mới |
| Total deadline exhausted | Không | Không | Stop immediately |

HTTP status khác với transport exception. Khi nhận được 429/503, ta có thể đọc `Retry-After` trong response. Khi connect fail, không có response header để đọc. Khi JSON parse lỗi, body đã nhận nhưng contract bị vi phạm; retry không tự sửa dữ liệu sai.

### 3.1. Không catch mọi exception rồi retry

Sai:

~~~java
for (int attempt = 0; attempt < 3; attempt++) {
    try {
        return callPartner();
    } catch (Exception e) {
        // SAI: retry cả 400, 401, invalid JSON,
        // cancellation và bug trong mapper.
    }
}
~~~

Đúng hơn là chỉ retry **typed transient errors** theo từng operation; propagate lỗi authentication, authorization, business rejection, protocol và cancellation.

### 3.2. Retry response error khác timeout giữa POST

Một POST có thể được server commit rồi response bị mất. Client không thể tự suy ra operation đã rollback. Với side-effect request, **idempotency key và cách reconcile outcome** phải là một phần của contract.

## 4. Idempotency của HTTP method và idempotency key

Theo HTTP semantics, GET/HEAD là safe và idempotent; PUT/DELETE thường idempotent về intended effect. POST/PATCH **không mặc định** idempotent. Một DELETE lần đầu trả 204, lần sau trả 404 vẫn có thể giữ cùng intended effect; idempotent không yêu cầu mọi HTTP responses giống nhau.

### 4.1. Một key cho một logical command

~~~text
Logical command: createOrder(customer=C-7, amount=12000)
Key: idem-abc-123

Attempt 1: POST /v1/orders, Idempotency-Key: idem-abc-123
Attempt 2: POST /v1/orders, Idempotency-Key: idem-abc-123
Attempt 3: POST /v1/orders, Idempotency-Key: idem-abc-123
~~~

Dùng cùng key **và cùng payload**. Không tạo key bên trong retry lambda:

~~~java
// SAI: mỗi attempt là một logical key mới.
retry.execute(() -> restClient.post()
        .uri("/v1/orders")
        .header("Idempotency-Key", UUID.randomUUID().toString())
        .body(command)
        .retrieve()
        .body(OrderView.class));
~~~

Tạo key trước retry:

~~~java
String operationKey = UUID.randomUUID().toString();

// Chỉ dùng khi partner thực sự cam kết deduplication.
retry.execute(() -> restClient.post()
        .uri("/v1/orders")
        .header("Idempotency-Key", operationKey)
        .body(command)
        .retrieve()
        .body(OrderView.class));
~~~

Đoạn code chỉ minh họa vị trí tạo key; cần khai báo dependencies và ánh xạ response theo API contract. Key được tạo một lần cho operation và giữ nguyên nếu job restart từ checkpoint. Một logical command khác phải dùng key khác.

### 4.2. Header có mặt không chứng minh exactly-once

Mock request xác minh header được gửi **không chứng minh server deduplicate**. Nếu partner có idempotency contract, cần kiểm tra:

- Key lưu bao lâu/TTL.
- Key có scoped theo tenant/account không.
- Cùng key + cùng payload nhận lại result gì.
- Cùng key + payload khác bị từ chối ra sao.
- Hai requests đồng thời cùng key có tạo hai side effects không.
- Server lưu key trước, trong hay sau transaction.
- Khi kết quả ban đầu chưa hoàn thành, response retry có semantics gì.

Với server do bạn sở hữu, có thể viết stateful test server để chứng minh `2 HTTP requests → 1 business commit`. Với partner bên ngoài, cần bằng chứng từ API contract và sandbox/integration tests.

### 4.3. Body phải replayable

Nếu request body là byte array hoặc JSON DTO có thể serialize lại, retry có cơ hội phát lại. Nếu là stream đã đọc hết hoặc custom BodyPublisher one-shot, retry có thể gửi body rỗng/sai. Test phải xác minh cả hai attempts có **cùng payload**, không chỉ cùng key.

## 5. Retry-After có hai dạng

`Retry-After` là chỉ dẫn server về thời gian chờ trước khi request tiếp theo, thường gặp với 429 và 503.

### 5.1. Delay-seconds

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 3
~~~

Giá trị `3` là **3 giây**, không phải 3 mili giây. `Retry-After: 0` có nghĩa server không yêu cầu thêm delay; client vẫn có thể áp dụng local backoff tối thiểu.

### 5.2. HTTP-date

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: Fri, 11 Dec 2026 12:00:10 GMT
~~~

Client tính khoảng cách từ thời điểm hiện tại tới ngày giờ GMT được chỉ định. Dùng `Clock` có thể inject để test không phụ thuộc giờ CI chạy hoặc timezone hệ điều hành.

### 5.3. Các ca parser phải xử lý

| Input | Ý nghĩa |
| --- | --- |
| `2` | 2 seconds |
| `0` | Zero duration |
| HTTP-date tương lai | Date minus now |
| HTTP-date quá khứ | 0 seconds |
| Không có header | Không có server delay |
| `-1` | Invalid |
| `1.5` | Invalid delay-seconds |
| Số vượt range của long | Invalid hoặc policy reject |
| Malformed date | Invalid |
| Delay rất lớn | Phải kiểm tra overall deadline/max wait |
| Nhiều header values | Contract/parser policy rõ |

**Không sleep một giờ nếu job chỉ còn mười giây.** Nếu header lớn hơn budget, dừng/ghi nhận throttled hoặc schedule follow-up thích hợp; không tự ý retry sớm hơn server yêu cầu.

## 6. Parse Retry-After với Clock

Ví dụ Java tách được đơn vị thời gian khỏi môi trường:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.Optional;

public final class RetryAfter {
    private RetryAfter() {}

    public static Optional<Duration> parse(
            String rawHeader, Clock clock) {

        if (rawHeader == null || rawHeader.isBlank()) {
            return Optional.empty();
        }

        String value = rawHeader.trim();

        try {
            long seconds = Long.parseLong(value);
            if (seconds < 0) {
                return Optional.empty();
            }
            return Optional.of(Duration.ofSeconds(seconds));
        } catch (NumberFormatException ignored) {
            // Có thể là HTTP-date.
        }

        try {
            Instant until = ZonedDateTime.parse(
                    value, DateTimeFormatter.RFC_1123_DATE_TIME)
                    .toInstant();

            Duration wait = Duration.between(
                    clock.instant(), until);

            return Optional.of(
                    wait.isNegative() ? Duration.ZERO : wait);
        } catch (DateTimeParseException ignored) {
            return Optional.empty();
        }
    }
}
~~~

`Optional.empty()` nghĩa là không parse được hoặc không có header. Ở ví dụ này tầng retry có thể dùng client backoff. Production có thể chọn ghi metric malformed header hoặc coi nó là protocol error theo hợp đồng.

Các lưu ý:

- Header HTTP-date tính theo **wall clock**; cần theo dõi clock skew.
- Đo total elapsed deadline bằng monotonic time/ticker, không đo bằng `Clock.systemUTC()` có thể bị NTP chỉnh.
- Một raw header value không nhất thiết đại diện cho tất cả duplicate headers; đặt policy xử lý nhiều values.
- Delay-seconds nguyên không âm; không dùng `Duration.ofMillis` trực tiếp trên con số từ header.
- Từ chối wait dài quá budget, bất kể parse thành công.

## 7. JUnit test parser không ngủ thật

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import org.junit.jupiter.api.Test;

class RetryAfterTest {
    private final Clock fixed = Clock.fixed(
            Instant.parse("2030-01-01T00:00:00Z"),
            ZoneOffset.UTC);

    @Test
    void delaySecondsAreNotMilliseconds() {
        assertEquals(
                Duration.ofSeconds(3),
                RetryAfter.parse("3", fixed).orElseThrow());
    }

    @Test
    void httpDateUsesInjectedClock() {
        String date = DateTimeFormatter.RFC_1123_DATE_TIME
                .format(ZonedDateTime.now(fixed).plusSeconds(12));

        assertEquals(
                Duration.ofSeconds(12),
                RetryAfter.parse(date, fixed).orElseThrow());
    }

    @Test
    void pastDateIsClampedToZero() {
        String date = DateTimeFormatter.RFC_1123_DATE_TIME
                .format(ZonedDateTime.now(fixed).minusSeconds(10));

        assertEquals(Duration.ZERO,
                RetryAfter.parse(date, fixed).orElseThrow());
    }

    @Test
    void rejectsNegativeAndMalformedValues() {
        assertTrue(RetryAfter.parse("-1", fixed).isEmpty());
        assertTrue(RetryAfter.parse("1.5", fixed).isEmpty());
        assertTrue(RetryAfter.parse("garbage", fixed).isEmpty());
        assertTrue(RetryAfter.parse(null, fixed).isEmpty());
    }
}
~~~

HTTP-date được tạo từ frozen Clock để weekday, GMT và timezone không bị ghi tay sai. Thêm test date đúng deadline, header nhiều giá trị và số quá lớn để hoàn thiện policy.

## 8. Thiết kế dễ kiểm thử: một attempt và một retry coordinator

~~~mermaid
flowchart LR
    A["Application use case"] --> B["Retry coordinator"]
    B --> C["Typed retry policy"]
    B --> D["Clock / monotonic ticker"]
    B --> E["Sleeper / scheduler"]
    B --> F["One HTTP attempt"]
    F --> G["RestClient / JDK / WebClient"]
    G --> H["Partner API"]
~~~

Tách trách nhiệm:

1. **HTTP adapter** thực hiện một request attempt, trả kết quả hoặc typed failure.
2. **Retry coordinator** xác định lỗi có retry được không, số lần còn lại, delay và deadline.
3. **Sleeper/scheduler** thực hiện chờ, có thể fake trong test.
4. **Clock** parse Retry-After date; monotonic ticker đo elapsed time.
5. **Operation context** giữ idempotency key, correlation ID, tenant/deadline và payload.
6. **Metrics** đếm attempts, retries, wait, exhausted và errors riêng.

Không đặt `Thread.sleep`, `Instant.now()` hoặc `UUID.randomUUID()` sâu trong retry lambda nếu behavior đó cần test deterministic.

## 9. Exception taxonomy cho retry

Ví dụ chia lỗi retryable và non-retryable:

~~~java
public final class RetryableResponseException
        extends RuntimeException {

    private final int status;
    private final String retryAfter;

    public RetryableResponseException(
            int status, String retryAfter) {
        super("Retryable upstream response: HTTP " + status);
        this.status = status;
        this.retryAfter = retryAfter;
    }

    public int status() {
        return status;
    }

    public String retryAfter() {
        return retryAfter;
    }
}

public final class NonRetryableResponseException
        extends RuntimeException {

    private final int status;

    public NonRetryableResponseException(int status) {
        super("Non-retryable upstream response: HTTP " + status);
        this.status = status;
    }

    public int status() {
        return status;
    }
}
~~~

Trong Java, nếu dùng `public`, mỗi top-level class phải ở file `.java` riêng. Đây là các snippets đặt vào đúng source files của dự án; bài chỉ ghi lý thuyết và ví dụ, không tạo source files trong workspace.

## 10. Sleeper giả thay cho Thread.sleep trong unit tests

~~~java
import java.time.Duration;

@FunctionalInterface
public interface Sleeper {
    void pause(Duration duration) throws InterruptedException;
}
~~~

Production (blocking worker thread):

~~~java
Sleeper realSleeper = duration ->
        Thread.sleep(duration.toMillis());
~~~

Test:

~~~java
List<Duration> recordedPauses = new ArrayList<>();

Sleeper fakeSleeper = recordedPauses::add;
~~~

Ở test, `pause` chỉ thêm Duration vào list, không chờ thời gian thật. `Thread.sleep` production chỉ dành cho blocking execution model, **không chạy trên Reactor Netty event-loop**.

## 11. BoundedRetry mẫu: maxAttempts, local backoff và Retry-After

~~~java
import java.time.Clock;
import java.time.Duration;
import java.util.function.Supplier;

public final class BoundedRetry {
    private final int maxAttempts;
    private final Duration maxSingleWait;
    private final Clock clock;
    private final Sleeper sleeper;

    public BoundedRetry(
            int maxAttempts,
            Duration maxSingleWait,
            Clock clock,
            Sleeper sleeper) {

        if (maxAttempts < 1 || maxAttempts > 10) {
            throw new IllegalArgumentException(
                    "maxAttempts must be between 1 and 10");
        }
        if (maxSingleWait.isNegative()) {
            throw new IllegalArgumentException(
                    "maxSingleWait cannot be negative");
        }

        this.maxAttempts = maxAttempts;
        this.maxSingleWait = maxSingleWait;
        this.clock = clock;
        this.sleeper = sleeper;
    }

    public <T> T execute(Supplier<T> attemptCall) {
        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            try {
                return attemptCall.get();
            } catch (RetryableResponseException failure) {

                // Không chờ sau attempt cuối.
                if (attempt == maxAttempts) {
                    throw failure;
                }

                // Backoff minh họa: 100, 200, 400,
                // 800, 1600 ms (giới hạn bởi maxAttempts).
                long millis = Math.min(
                        2_000L,
                        100L * (1L << Math.min(attempt - 1, 4)));

                Duration clientDelay = Duration.ofMillis(millis);
                Duration serverDelay = RetryAfter.parse(
                        failure.retryAfter(), clock)
                        .orElse(Duration.ZERO);

                Duration wait = clientDelay.compareTo(serverDelay) >= 0
                        ? clientDelay : serverDelay;

                if (wait.compareTo(maxSingleWait) > 0) {
                    // Không retry sớm hơn Retry-After,
                    // cũng không chờ vượt budget.
                    throw failure;
                }

                try {
                    sleeper.pause(wait);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException(
                            "Retry interrupted", interrupted);
                }
            }
        }

        throw new IllegalStateException("Unreachable retry state");
    }
}
~~~

**Semantics được test:**

- `maxAttempts` bao gồm attempt đầu; exhaustion không ngủ thêm.
- `RetryableResponseException` là lỗi duy nhất được retry trong mẫu.
- Delay hiệu lực là `max(clientBackoff, serverRetryAfter)`.
- Nếu Retry-After vượt `maxSingleWait`, dừng thay vì vi phạm chỉ dẫn server.
- Interrupted flag được giữ khi sleeper bị interrupt.
- Không có jitter trong mẫu để kiểm thử deterministic; production cần inject jitter source.
- `maxSingleWait` **không phải total deadline**; phải bổ sung monotonic budget, request timeout và cancellation ở tầng orchestration.
- `Supplier<T>` phải gửi đúng **một attempt** mỗi lần chạy; không được chứa retry ẩn bên trong.

Nếu không có `Retry-After`, local backoff được dùng. Nếu parse header lỗi, mẫu cũng fallback về local delay; production nên ghi metric và quyết định policy rõ ràng.

## 12. RestClient: phân loại status trong một HTTP attempt

Ví dụ DTO:

~~~java
public record OrderView(String id, String status) {}

public record CreateOrderCommand(
        String customerId, long amount) {}
~~~

Client:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import org.springframework.http.MediaType;
import org.springframework.http.client.ClientHttpResponse;
import org.springframework.web.client.RestClient;

public final class RetryingOrdersClient {
    private final RestClient restClient;
    private final ObjectMapper mapper;
    private final BoundedRetry retry;

    public RetryingOrdersClient(
            RestClient restClient,
            ObjectMapper mapper,
            BoundedRetry retry) {
        this.restClient = restClient;
        this.mapper = mapper;
        this.retry = retry;
    }

    public OrderView getOrder(String id) {
        return retry.execute(() ->
                restClient.get()
                        .uri("/v1/orders/{id}", id)
                        .accept(MediaType.APPLICATION_JSON)
                        .exchange((request, response) ->
                                decode(response, 200)));
    }

    public OrderView createOrder(
            CreateOrderCommand command,
            String idempotencyKey) {

        if (idempotencyKey == null || idempotencyKey.isBlank()) {
            throw new IllegalArgumentException(
                    "Idempotency key required");
        }

        // Chỉ retry POST nếu partner cam kết server-side
        // idempotency và command có body replayable.
        return retry.execute(() ->
                restClient.post()
                        .uri("/v1/orders")
                        .accept(MediaType.APPLICATION_JSON)
                        .contentType(MediaType.APPLICATION_JSON)
                        .header("Idempotency-Key", idempotencyKey)
                        .body(command)
                        .exchange((request, response) ->
                                decode(response, 201)));
    }

    private OrderView decode(
            ClientHttpResponse response,
            int expectedStatus) throws IOException {

        int status = response.getStatusCode().value();

        if (status == 429 || status == 503) {
            throw new RetryableResponseException(
                    status,
                    response.getHeaders().getFirst("Retry-After"));
        }

        if (status != expectedStatus) {
            throw new NonRetryableResponseException(status);
        }

        return mapper.readValue(
                response.getBody(), OrderView.class);
    }
}
~~~

Contract mẫu: GET nhận **200**, POST nhận **201**; 429/503 được retry, mã còn lại không. Nếu partner trả 200/202/204 hợp lệ, cập nhật contract và test rõ. Nếu payload malformed, Jackson ném decoding error, không bị `BoundedRetry` bắt để retry.

Với `RestClient.exchange(...)`, callback chịu trách nhiệm đọc status; `retrieve().onStatus(...)` không tự chạy cho cùng call. Response được đóng theo exchange lifecycle. Nếu cần diagnostic error body, chỉ đọc có giới hạn và không log secrets.

**Không mặc định mọi `ResourceAccessException` retryable.** TLS trust/hostname failure, authentication hoặc lỗi cấu hình không thể giải quyết bằng việc gọi lại. Adapter phải phân loại root cause.

## 13. MockRestServiceServer: bind trước khi build

Ví dụ client test sử dụng `MockRestServiceServer` của Spring Test:

~~~java
RestClient.Builder builder = RestClient.builder()
        .baseUrl("https://orders.test");

MockRestServiceServer server =
        MockRestServiceServer.bindTo(builder).build();

RestClient realClientUnderTest = builder.build();
~~~

Bind vào **chính builder** tạo RestClient trong test. `MockRestServiceServer` chặn requests tại request-factory boundary, không mở TCP socket. Không build RestClient trước rồi bind một builder khác.

### 13.1. Test fixture: Clock.fixed và fake Sleeper

~~~java
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

class RetryingOrdersClientTest {
    private MockRestServiceServer server;
    private RetryingOrdersClient client;
    private List<Duration> pauses;

    @BeforeEach
    void setUp() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://orders.test");

        server = MockRestServiceServer.bindTo(builder).build();
        pauses = new ArrayList<>();

        Clock fixedClock = Clock.fixed(
                Instant.parse("2030-01-01T00:00:00Z"),
                ZoneOffset.UTC);
        Sleeper fakeSleeper = pauses::add;

        BoundedRetry retry = new BoundedRetry(
                3, Duration.ofSeconds(5), fixedClock, fakeSleeper);

        client = new RetryingOrdersClient(
                builder.build(),
                new ObjectMapper(),
                retry);
    }

    @Test
    void retries429AfterTwoSecondsThenSucceeds() {
        String url = "https://orders.test/v1/orders/A-101";

        server.expect(requestTo(url))
                .andExpect(method(HttpMethod.GET))
                .andRespond(withStatus(HttpStatus.TOO_MANY_REQUESTS)
                        .header("Retry-After", "2"));

        server.expect(requestTo(url))
                .andExpect(method(HttpMethod.GET))
                .andRespond(withSuccess(
                        """
                        {"id":"A-101","status":"PAID"}
                        """,
                        MediaType.APPLICATION_JSON));

        OrderView result = client.getOrder("A-101");

        assertEquals("PAID", result.status());
        assertEquals(
                List.of(Duration.ofSeconds(2)), pauses);
        server.verify();
    }
}
~~~

Bài viết đưa snippets của `RetryAfter`, `Sleeper`, `BoundedRetry`, DTO và client ở các mục trước. Đặt từng `public` class vào file Java phù hợp trong dự án nếu sao chép nguyên ví dụ.

**Tại sao fake sleeper ghi 2 giây?** Backoff local lần thứ nhất là 100ms; server yêu cầu tối thiểu 2s; policy chọn `max(100ms,2s)=2s`. Không có thời gian ngủ thật.

## 14. Test 503 → 503 → 200: đúng ba attempts

Các methods dưới đây đặt trong cùng test class và dùng `server`, `client`, `pauses` từ `@BeforeEach` ở mục 13.

~~~java
@Test
void retriesTwiceAndStopsOnSuccess() {
    String url = "https://orders.test/v1/orders/A-101";

    server.expect(requestTo(url))
            .andRespond(withStatus(HttpStatus.SERVICE_UNAVAILABLE));

    server.expect(requestTo(url))
            .andRespond(withStatus(HttpStatus.SERVICE_UNAVAILABLE));

    server.expect(requestTo(url))
            .andRespond(withSuccess(
                    """
                    {"id":"A-101","status":"PAID"}
                    """,
                    MediaType.APPLICATION_JSON));

    OrderView result = client.getOrder("A-101");

    assertEquals("A-101", result.id());
    assertEquals(
            List.of(Duration.ofMillis(100), Duration.ofMillis(200)),
            pauses);
    server.verify();
}
~~~

**Ba requests, hai waits**. Nếu client gửi request thứ tư ngoài mong đợi, mock sẽ phát hiện unexpected call. Nếu gửi ít hơn, `verify()` phát hiện expectation còn thiếu.

### 14.1. Exhaustion: không ngủ sau attempt cuối

~~~java
@Test
void stopsAfterThreeFailedAttempts() {
    String url = "https://orders.test/v1/orders/A-101";

    for (int i = 0; i < 3; i++) {
        server.expect(requestTo(url))
                .andRespond(withStatus(
                        HttpStatus.SERVICE_UNAVAILABLE));
    }

    RetryableResponseException error = assertThrows(
            RetryableResponseException.class,
            () -> client.getOrder("A-101"));

    assertEquals(503, error.status());
    assertEquals(
            List.of(Duration.ofMillis(100), Duration.ofMillis(200)),
            pauses);
    server.verify();
}
~~~

### 14.2. Success ngay: chỉ một attempt

~~~java
@Test
void firstAttemptSuccessHasNoRetry() {
    String url = "https://orders.test/v1/orders/A-101";

    server.expect(requestTo(url))
            .andRespond(withSuccess(
                    """
                    {"id":"A-101","status":"PAID"}
                    """,
                    MediaType.APPLICATION_JSON));

    assertEquals("PAID", client.getOrder("A-101").status());
    assertTrue(pauses.isEmpty());
    server.verify();
}
~~~

## 15. Test non-retryable status và lỗi parser

Khi 401/403/400/404/409/422 là non-retryable theo contract, **chỉ có một request**. Ví dụ:

~~~java
@Test
void unauthorizedDoesNotRetry() {
    String url = "https://orders.test/v1/orders/A-101";

    server.expect(requestTo(url))
            .andRespond(withStatus(HttpStatus.UNAUTHORIZED));

    NonRetryableResponseException error = assertThrows(
            NonRetryableResponseException.class,
            () -> client.getOrder("A-101"));

    assertEquals(401, error.status());
    assertTrue(pauses.isEmpty());
    server.verify();
}
~~~

Cần thêm tests riêng:

- `400`: bad input, không retry.
- `403`: permission/configuration error, không retry.
- `404`: missing order mapping theo port contract, không retry mặc định.
- `409/422`: business conflict, không retry vô hạn.
- `200` nhưng invalid JSON: protocol error, không retry.
- TLS trust/hostname error: không retry cùng cấu hình.
- Caller cancellation/InterruptedException: không retry.

Nếu upstream có ngoại lệ như 401 sau token refresh hoặc 409 do operation vẫn đang xử lý, hãy đặt **policy riêng có giới hạn** và test những trường hợp đó; không mở rộng catch-all retry.

## 16. Test POST giữ nguyên idempotency key qua retries

Giả sử Partner Orders API **cam kết** POST /v1/orders hỗ trợ server-side idempotency key trong TTL phù hợp. Khi 503 xuất hiện rồi request tiếp theo trả 201, test phải xác minh **cả hai requests** gửi cùng method, URL, idempotency key và JSON body.

~~~java
@Test
void postRetriesWithSameIdempotencyKeyAndBody() {
    String url = "https://orders.test/v1/orders";
    String key = "idem-abc-123";

    server.expect(requestTo(url))
            .andExpect(method(HttpMethod.POST))
            .andExpect(header("Idempotency-Key", key))
            .andExpect(content().contentType(
                    MediaType.APPLICATION_JSON))
            .andExpect(content().json(
                    """
                    {"customerId":"C-7","amount":12000}
                    """))
            .andRespond(withStatus(
                    HttpStatus.SERVICE_UNAVAILABLE));

    server.expect(requestTo(url))
            .andExpect(method(HttpMethod.POST))
            .andExpect(header("Idempotency-Key", key))
            .andExpect(content().json(
                    """
                    {"customerId":"C-7","amount":12000}
                    """))
            .andRespond(withStatus(HttpStatus.CREATED)
                    .contentType(MediaType.APPLICATION_JSON)
                    .body("""
                          {"id":"A-102","status":"PENDING"}
                          """));

    OrderView created = client.createOrder(
            new CreateOrderCommand("C-7", 12000),
            key);

    assertEquals("A-102", created.id());
    assertEquals(
            List.of(Duration.ofMillis(100)),
            pauses);
    server.verify();
}
~~~

Giải thích:

- **Hai HTTP attempts**, một retry.
- **Cùng header `Idempotency-Key`**, không sinh UUID mới khi attempt 2.
- **Cùng JSON body**, nên server có thể nhận diện cùng logical command.
- **Một delay** là 100ms local backoff vì 503 không có Retry-After.
- Kết quả trả về là 201 đã decode.
- Không chứng minh partner đã thực thi side effect đúng một lần; cần test server-side riêng.

### 16.1. Test key bị thiếu: không gửi request

~~~java
@Test
void missingKeyRejectsBeforeSending() {
    assertThrows(IllegalArgumentException.class, () ->
            client.createOrder(
                    new CreateOrderCommand("C-7", 12000),
                    " "));

    assertTrue(pauses.isEmpty());
    server.verify();
}
~~~

Không đăng ký expectation. Nếu code vô tình gửi HTTP request, mock server không nên nhận nó. Điều kiện này chỉ có ý nghĩa nếu application contract **bắt buộc** key cho operation này.

### 16.2. Test key của hai logical operations khác nhau

Khai báo hai POST expectations:

- Operation A: payload `(C-7,12000)`, key `idem-A`.
- Operation B: payload `(C-7,12000)` hoặc payload khác, key `idem-B`.

Dù payload giống nhau, hai operations độc lập phải có keys khác nhau để không bị server deduplicate thành một transaction. Không dùng một constant idempotency key cho toàn bộ traffic production.

### 16.3. Test cùng key với payload khác

Đối với **server của chính bạn**: lần đầu key K + payload A tạo resource; lần hai K + payload B phải bị từ chối theo idempotency contract, không sửa dữ liệu đã ghi. Với partner bên ngoài, test điều này bằng sandbox và đọc contract; MockRestServiceServer chỉ phản hồi theo kịch bản đã viết, không chứng minh behavior thật của partner.

## 17. Retry-After vượt giới hạn: không sleep và không retry sớm

Ví dụ server trả:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 3600
~~~

Client chỉ cho phép maxSingleWait=5s. Nó không được đợi một giờ hoặc chờ 5s rồi thử lại (vi phạm chỉ dẫn server). Test:

~~~java
@Test
void retryAfterBeyondWaitBudgetStopsImmediately() {
    String url = "https://orders.test/v1/orders/A-101";

    server.expect(requestTo(url))
            .andRespond(withStatus(
                    HttpStatus.TOO_MANY_REQUESTS)
                    .header("Retry-After", "3600"));

    RetryableResponseException error = assertThrows(
            RetryableResponseException.class,
            () -> client.getOrder("A-101"));

    assertEquals(429, error.status());
    assertTrue(pauses.isEmpty());
    server.verify();
}
~~~

Có một request và không có wait. Production nên map terminal failure thành `PARTNER_THROTTLED` hoặc `RETRY_BUDGET_EXHAUSTED`, có thể kèm thời điểm được phép chạy lại job. Không che lỗi bằng empty result.

### 17.1. HTTP-date trong integration retry test

Dùng `Clock.fixed` như ở mục 7. Trong test, format HTTP-date dựa trên clock đó:

~~~java
Clock fixedClock = Clock.fixed(
        Instant.parse("2030-01-01T00:00:00Z"),
        ZoneOffset.UTC);

String httpDate = DateTimeFormatter.RFC_1123_DATE_TIME
        .format(ZonedDateTime.now(fixedClock).plusSeconds(3));

// Response 503 chứa Retry-After: httpDate.
// Assert fakeSleeper ghi Duration.ofSeconds(3).
~~~

Snippet này cần các imports `Clock`, `Instant`, `ZoneOffset`, `ZonedDateTime` và `DateTimeFormatter` ở mục 7. Không viết tay weekday trong HTTP-date rồi phụ thuộc hệ thống chấp nhận một date không nhất quán.

## 18. Total deadline khác maxAttempts và maxSingleWait

Giả sử một logical operation có budget tổng 10 giây:

~~~text
Attempt 1 HTTP duration: 3.5 s
Retry wait 1:             2.0 s
Attempt 2 HTTP duration: 3.5 s
Remaining budget:         1.0 s
Retry-After next attempt: 5.0 s
~~~

Client không thể ngủ 5s rồi tiếp tục attempt vì đã vượt deadline. Nó phải dừng/ghi nhận terminal failure hoặc schedule một follow-up ngoài synchronous call nếu business workflow có quy định.

| Giới hạn | Ý nghĩa | Test |
| --- | --- | --- |
| `maxAttempts` | Số HTTP attempts tối đa | 503 x N, server.verify |
| `maxSingleWait` | Delay tối đa giữa hai attempts | Retry-After rất lớn |
| `maxElapsedTime` | Toàn bộ logical call | Fake monotonic ticker |
| `connectTimeout` | Connect/TLS setup theo engine | HTTP-loopback/TLS test |
| `responseTimeout` | Chờ headers/body theo client semantics | Delayed response |
| `rateLimit` | Tốc độ bắt đầu request | Fake token bucket |
| `bulkhead` | Số operations đồng thời | Controlled latches |
| `jobDeadline` | Network + processing + persistence | Orchestration test |

**Runner ở mục 11 mới minh họa maxAttempts và maxSingleWait**; nó chưa enforce tổng elapsed deadline. Không hiểu nhầm nó thành production resilience framework hoàn chỉnh.

### 18.1. Dùng monotonic ticker cho elapsed time

`Clock` thích hợp để parse HTTP-date, nhưng `Clock.systemUTC()` có thể bị NTP điều chỉnh. Elapsed time nên dùng `System.nanoTime()` (monotonic ticker) hoặc abstraction tương tự:

~~~java
@FunctionalInterface
public interface Ticker {
    long nanoTime();
}
~~~

Trong production:

~~~java
Ticker ticker = System::nanoTime;
~~~

Trong test:

~~~java
import java.util.concurrent.atomic.AtomicLong;

AtomicLong nanos = new AtomicLong();
Ticker ticker = nanos::get;

Sleeper fakeSleeper = duration ->
        nanos.addAndGet(duration.toNanos());
~~~

Fake HTTP operation cũng có thể tăng `nanos` để mô phỏng attempt tốn thời gian. Orchestrator phải kiểm tra **remaining budget trước khi gọi một attempt mới và trước khi sleep**. Với request có timeout, remaining budget phải được truyền xuống HTTP engine nếu API hỗ trợ.

### 18.2. Test deadline exhausted

Kịch bản:

1. Clock/ticker bắt đầu 0.
2. Attempt 1 trả 503 sau simulated 4s.
3. Server yêu cầu Retry-After 3s; còn 6s nên chấp nhận.
4. Fake sleeper tăng ticker 3s.
5. Attempt 2 mất 3s rồi trả 503.
6. Remaining budget bằng 0; không schedule attempt 3.
7. Assert tổng số HTTP attempts là 2, terminal category `DEADLINE_EXCEEDED`.

Không sleep 10 giây trong JUnit để chứng minh điều này. Dùng fake ticker/scheduler.

## 19. Exponential backoff, jitter và test deterministic

Một backoff tham khảo:

~~~text
baseDelay = 100ms
maxDelay  = 2000ms

retry 1 -> 100ms
retry 2 -> 200ms
retry 3 -> 400ms
retry 4 -> 800ms
retry 5 -> 1600ms
retry 6 -> 2000ms (cap)
~~~

Nhiều instances có thể bị 503 cùng lúc. Nếu mọi client retry chính xác sau 100ms, 200ms, 400ms, chúng có thể tạo **retry storm**. Jitter giúp phân tán:

~~~text
cap    = min(maxDelay, baseDelay × 2^(retryIndex-1))
delay  = random(0, cap)       // full jitter
actual = max(delay, Retry-After)
~~~

Lưu ý `Retry-After` là delay tối thiểu theo server policy; jitter không được làm request đến sớm hơn header đó.

### 19.1. Kiểm thử jitter

Không dùng kết quả `ThreadLocalRandom` rồi assert một con số cố định. Inject `RandomGenerator`/`DoubleSupplier` hoặc nguồn jitter:

- Giả lập random=0, assert nằm trong lower bound.
- Giả lập random gần 1, assert không vượt cap.
- Assert delay không âm.
- Assert cap không tăng vô hạn hoặc overflow khi retryIndex lớn.
- Assert effective delay vẫn ≥ Retry-After.
- Assert remaining total deadline đủ trước khi chờ.
- Có thể dùng seeded PRNG cho một vài tests, nhưng tránh phụ thuộc thuật toán RNG chi tiết.

### 19.2. Test policy khác test clock thật

- **Unit tests:** fake sleeper/clock, không wait thật.
- **Reactive tests:** virtual-time scheduler.
- **Loopback tests:** HTTP engine và socket thật, delays ngắn.
- **Load tests:** phối hợp retry + rate limit + bulkhead dưới tải.

Không biến toàn bộ test suite thành hàng trăm sleeps vài giây gây CI chậm và flaky.

## 20. MockRestServiceServer: ExpectedCount và request order

`MockRestServiceServer` đăng ký expectations cho request method, URL, headers, body và response. Nếu mọi attempts trả cùng kết quả, `ExpectedCount` rất tiện:

~~~java
import org.springframework.test.web.client.ExpectedCount;

server.expect(
        ExpectedCount.times(3),
        requestTo("https://orders.test/v1/orders/A-101"))
        .andExpect(method(HttpMethod.GET))
        .andRespond(withStatus(
                HttpStatus.SERVICE_UNAVAILABLE));
~~~

Sau khi gọi operation và assert lỗi cuối, `server.verify()` yêu cầu đúng số calls như expectation. Nếu client gửi ít hơn thì còn expectation chưa được gọi; nếu gửi nhiều hơn, mock thường phát hiện unexpected request.

Nếu response thay đổi theo attempt (503 → 200), dùng **hai expectations tách biệt**; không dùng `times(2)` cùng response rồi mong nó thay đổi status.

### 20.1. Request ordering

MockRestServiceServer thường ghép expectations theo order mặc định. Với nhiều requests độc lập không có thứ tự cố định, một số phiên bản Spring Test hỗ trợ:

~~~java
MockRestServiceServer server = MockRestServiceServer
        .bindTo(builder)
        .ignoreExpectOrder(true)
        .build();
~~~

Tùy version, API này giúp test matching bớt phụ thuộc order. Tuy nhiên, **nó không chứng minh bounded network concurrency**. Nếu cần đo actual in-flight requests hoặc connection-pool behavior, dùng local HTTP test server/instrumentation.

### 20.2. Không assert quá nhiều chi tiết tình cờ

Nên assert:

- Method, path/query và scheme/host theo contract.
- Accept/Content-Type/Authorization scope và Idempotency-Key khi liên quan.
- JSON fields thay vì raw whitespace nếu wire signature không yêu cầu byte-exact.
- Chính xác số attempts và policy delays.
- Error category cuối.

Tránh assert internal helper invocation order, User-Agent tùy implementation hoặc JSON field order nếu không thuộc contract.

## 21. MockWebServer: đếm số requests tới HTTP socket thật

`MockRestServiceServer` không tạo socket. Khi cần kiểm tra HTTP engine thật, sử dụng `okhttp3.mockwebserver.MockWebServer`, tạo local server và dùng RestClient/JDK/WebClient kết nối tới nó.

### 21.1. Test actual wire requests của RestClient

~~~java
import static org.junit.jupiter.api.Assertions.*;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;

class RetryingOrdersClientWireTest {

    @Test
    void countsRealLoopbackRequests() throws Exception {
        MockWebServer upstream = new MockWebServer();
        upstream.start();

        try {
            upstream.enqueue(new MockResponse()
                    .setResponseCode(503)
                    .setHeader("Retry-After", "1"));

            upstream.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .setHeader("Content-Type", "application/json")
                    .setBody("""
                            {"id":"A-101","status":"PAID"}
                            """));

            List<Duration> delays = new ArrayList<>();
            BoundedRetry retry = new BoundedRetry(
                    3, Duration.ofSeconds(5),
                    Clock.fixed(
                            Instant.parse("2030-01-01T00:00:00Z"),
                            ZoneOffset.UTC),
                    delays::add);

            RestClient rest = RestClient.builder()
                    .baseUrl(upstream.url("/").toString())
                    .build();

            RetryingOrdersClient client =
                    new RetryingOrdersClient(
                            rest, new ObjectMapper(), retry);

            OrderView result = client.getOrder("A-101");

            assertEquals("PAID", result.status());
            assertEquals(2, upstream.getRequestCount());
            assertEquals(
                    List.of(Duration.ofSeconds(1)),
                    delays);

            RecordedRequest first =
                    upstream.takeRequest(1, TimeUnit.SECONDS);
            RecordedRequest second =
                    upstream.takeRequest(1, TimeUnit.SECONDS);

            assertNotNull(first);
            assertNotNull(second);
            assertEquals("GET", first.getMethod());
            assertEquals("GET", second.getMethod());
            assertEquals("/v1/orders/A-101", first.getPath());
            assertEquals("/v1/orders/A-101", second.getPath());

        } finally {
            upstream.shutdown();
        }
    }
}
~~~

Khác biệt quan trọng:

- Requests thật đi qua HTTP engine và socket loopback.
- `getRequestCount()` đếm những requests mà server **đã nhận**.
- Một connection refused trước khi request tới server có thể tạo app attempt nhưng count server bằng 0.
- Không tự chứng minh TLS nếu local server chạy HTTP.
- Không chứng minh HTTPS/proxy/HTTP2 behavior khi connector không dùng chúng.
- Một vài HTTP engines có transparent network retries tùy điều kiện; test wire count giúp phát hiện chúng.

### 21.2. Kiểm tra POST body và key bằng RecordedRequest

Khi loopback server enqueue 503 rồi 201 cho cùng POST:

~~~java
RecordedRequest first = upstream.takeRequest();
RecordedRequest second = upstream.takeRequest();

assertEquals("POST", first.getMethod());
assertEquals("POST", second.getMethod());

assertEquals(
        "idem-abc-123",
        first.getHeader("Idempotency-Key"));

assertEquals(
        first.getHeader("Idempotency-Key"),
        second.getHeader("Idempotency-Key"));

assertEquals(
        first.getBody().readUtf8(),
        second.getBody().readUtf8());
~~~

Đây là assertion trong test với dữ liệu giả. Không log raw body production. Nếu serializer có thể đảo thứ tự JSON fields, so sánh cấu trúc JSON bằng Jackson thay vì so sánh raw text.

### 21.3. Không tạo HTTP client mới ở mỗi retry

Reuse RestClient/JDK HttpClient và connection pool theo lifecycle. Tạo HTTP client mới từng attempt có thể gây mất connection reuse, rò tài nguyên và làm các default timeouts lệch nhau.

## 22. POST mất response: kết quả chưa xác định

Một lỗi quan trọng không thể phát hiện chỉ bằng response queue 503 → 201: server có thể đã commit side effect **trước khi** socket bị reset.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Partner server
    C->>S: POST /orders (key K)
    S->>S: Commit order O-1
    Note over C,S: Response mất do reset/timeout
    C--xS: No complete response
    Note over C: OUTCOME_UNKNOWN
    C->>S: Retry POST (same key K), only if allowed
    S-->>C: Previously recorded result O-1
~~~

Các điều kiện cần test:

1. **Connect fail trước khi gửi request**: transport failure, có thể chưa side effect.
2. **Reset sau khi server nhận body**: server có thể đã commit.
3. **Timeout đợi response**: outcome unknown.
4. **HTTP 503 sau khi server commit**: status không chứng minh rollback.
5. **Caller cancel**: dừng local work, không rollback remote side effects.

### 22.1. SocketPolicy để test disconnect

MockWebServer 4.x cung cấp `SocketPolicy` cho một số tình huống abnormal socket behavior:

~~~java
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.SocketPolicy;

upstream.enqueue(new MockResponse()
        .setSocketPolicy(SocketPolicy.DISCONNECT_AFTER_REQUEST));
~~~

Cần kiểm tra chính xác semantics của `SocketPolicy` trong version đang dùng và HTTP engine behavior; không khẳng định timing ngắt luôn ở một byte boundary nhất định. Test nên xác minh:

- POST không bị báo thành công khi response không hoàn chỉnh.
- Error category là `OUTCOME_UNKNOWN` hoặc tương đương.
- Không retry nếu partner **không** có idempotency contract.
- Nếu retry được phép, giữ **cùng key và cùng body**.
- Sau retry, application reconciles result theo server contract.
- Connection/body được giải phóng, không leak resource.

### 22.2. Stateful fake server để kiểm tra đúng một side effect

Một server giả có thể có persistent map:

~~~text
idempotencyKey -> {
    payloadHash,
    createdResourceId,
    storedResponse,
    expiry
}
~~~

Trong request handler:

1. Key mới: validate body, tạo resource, commit và lưu result atomic.
2. Key cũ, cùng payload: trả kết quả đã lưu, không commit thêm.
3. Key cũ, payload khác: trả conflict theo contract.
4. Hai requests đồng thời cùng key: serialize/lock atomic operation để tránh double commit.
5. Đếm riêng `httpRequestCount` và `businessCommitCount`.

Kỳ vọng có thể là **2 HTTP requests nhưng 1 business commit**. Với partner bên ngoài, đó chỉ là simulated contract cho đến khi có bằng chứng sandbox/provider.

## 23. JDK HttpClient và request count

JDK `java.net.http.HttpClient` không dùng Spring ClientHttpRequestFactory nên `MockRestServiceServer` sẽ không intercept trực tiếp. Dùng MockWebServer/WireMock để kiểm tra wire behavior.

Ví dụ một request attempt:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient http = HttpClient.newHttpClient();

HttpRequest request = HttpRequest.newBuilder(
        URI.create(upstream.url("/v1/orders/A-101").toString()))
        .timeout(Duration.ofSeconds(3))
        .header("Accept", "application/json")
        .GET()
        .build();

HttpResponse<String> response = http.send(
        request, HttpResponse.BodyHandlers.ofString());

int status = response.statusCode();
String retryAfter = response.headers()
        .firstValue("Retry-After")
        .orElse(null);
~~~

Đây là **một attempt**; retry policy bao ngoài phải quyết định call lại. Khi test JDK adapter:

- `HttpRequest.timeout` là timeout cho request, không thay job deadline.
- `HttpTimeoutException` là một subtype của IOException; không dùng multi-catch gồm cả subtype và superclass.
- `InterruptedException` cần restore interrupt flag.
- `BodyPublisher` phải replayable nếu retry.
- Với `sendAsync`, test future completion/cancellation, không tạo unbounded futures.
- Đếm actual requests bằng `upstream.getRequestCount()`.
- Đừng tự coi `CompletableFuture.cancel(true)` là rollback server-side side effect.

## 24. WebClient/Reactor: retryWhen và virtual time

WebClient dùng Reactive Streams. Không sleep blocking thread trong Reactor Netty event-loop. Khi dùng Reactor retry, chú ý semantics:

~~~java
Retry.fixedDelay(2, Duration.ofSeconds(3))
~~~

`2` là số **retries** sau subscription đầu, nên có thể thành **3 subscriptions/attempts**.

### 24.1. Kiểm thử với StepVerifier.withVirtualTime

Test này dùng fake `ExchangeFunction` và virtual scheduler, không mở socket và không đợi 6s thật:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.web.reactive.function.client.ClientResponse;
import org.springframework.web.reactive.function.client.ExchangeFunction;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;

import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import reactor.util.retry.Retry;

class ReactiveRetryTest {

    @Test
    void retriesTwiceWithVirtualTime() {
        AtomicInteger calls = new AtomicInteger();

        ExchangeFunction fakeExchange = request ->
                Mono.fromSupplier(() -> {
                    int attempt = calls.incrementAndGet();

                    if (attempt <= 2) {
                        return ClientResponse
                                .create(HttpStatus.SERVICE_UNAVAILABLE)
                                .build();
                    }

                    return ClientResponse
                            .create(HttpStatus.OK)
                            .header("Content-Type", "application/json")
                            .body("""
                                  {"id":"A-101","status":"PAID"}
                                  """)
                            .build();
                });

        StepVerifier.withVirtualTime(() -> {
            WebClient client = WebClient.builder()
                    .exchangeFunction(fakeExchange)
                    .build();

            return client.get()
                    .uri("https://orders.test/v1/orders/A-101")
                    .retrieve()
                    .bodyToMono(OrderView.class)
                    .retryWhen(
                            Retry.fixedDelay(
                                    2, Duration.ofSeconds(3))
                                    .filter(error ->
                                            error instanceof
                                            WebClientResponseException
                                                    .ServiceUnavailable));
        })
        .expectSubscription()
        .thenAwait(Duration.ofSeconds(6))
        .assertNext(order ->
                assertEquals("PAID", order.status()))
        .verifyComplete();

        assertEquals(3, calls.get());
    }
}
~~~

Điểm cần nhớ:

- `ExchangeFunction` fake không tạo socket; đếm subscriptions/attempts ở reactive layer.
- Tạo publisher và retry operator **bên trong supplier** của `withVirtualTime` để scheduler phù hợp.
- Nếu code đã capture custom scheduler trước khi virtual time được cài, cần inject scheduler cụ thể.
- Test cho WebClient HTTP connector thật nên dùng MockWebServer, `StepVerifier` và local port.
- Không gọi `block()` bên trong Netty event-loop.

### 24.2. Retry.fixedDelay không tự đọc Retry-After

`Retry.fixedDelay`/`Retry.backoff` chạy theo local policy; **không tự động parse** `Retry-After` của response 429/503. Nếu cần honor header:

1. Với WebClient, map status 429/503 thành typed retryable error chứa raw header.
2. Tính delay từ Retry-After và local policy.
3. Dùng reactive delay (`Mono.delay`/custom Retry companion), không block.
4. Giới hạn retries, max delay, total deadline và cancellation.
5. Test bằng fake Clock + StepVerifier virtual scheduler.
6. Không retry mapping/schema errors hoặc non-retryable HTTP statuses.

Fragment:

~~~java
Retry policy = Retry.from(signals ->
        signals.concatMap(signal -> {
            Throwable error = signal.failure();

            if (!(error instanceof RetryableResponseException failed)
                    || signal.totalRetries() >= 2) {
                return Mono.error(error);
            }

            Duration serverDelay = RetryAfter.parse(
                    failed.retryAfter(), clock)
                    .orElse(Duration.ZERO);

            Duration localDelay = Duration.ofMillis(100);
            Duration delay =
                    serverDelay.compareTo(localDelay) >= 0
                            ? serverDelay : localDelay;

            if (delay.compareTo(maxAllowedWait) > 0) {
                return Mono.error(error);
            }

            return Mono.delay(delay);
        }));
~~~

Ở đây `clock` và `maxAllowedWait` là injected variables. Đây là fragment, không phải class hoàn chỉnh: production còn cần convert HTTP errors, xác minh server idempotency, cancellation và total deadline. `StepVerifier.withVirtualTime` không tự thay `Clock.systemUTC()`; inject Clock cho HTTP-date parser riêng.

### 24.3. Cancel subscription trong thời gian backoff

Một test cần dùng virtual time hoặc controlled publisher để:

- Nhận 503 và schedule retry.
- Cancel subscription **trước khi timer retry phát ra**.
- Xác minh request count vẫn bằng 1.
- Xác minh không có success emission sau cancel.
- Với POST, không gửi side effect attempt tiếp theo.

Đừng swallow cancellation rồi trả `Mono.empty()` như thể operation thành công.

## 25. Retry trong hệ thống nhiều replicas

Phân biệt:

- **Retry-After:** server yêu cầu đợi sau response nhất định.
- **Rate limiter:** giới hạn tốc độ bắt đầu requests.
- **Bulkhead/concurrency limiter:** giới hạn logical calls đang chạy.
- **Connection pool:** giới hạn tài nguyên transport; HTTP/2 còn có multiplexing.

Một service có 4 replicas, mỗi replica tự cho 10 QPS trên cùng credential, có thể tạo 40 QPS trên upstream dù quota toàn cục là 20 QPS. Retry requests cũng tiêu tốn quota. Cần tính budgets theo replica hoặc dùng shared/distributed limiter theo provider contract.

### 25.1. Test retry storm và jitter

Tạo 10 operations đồng thời nhận 429, dùng fake token bucket/scheduler:

- Không vượt global start-rate theo policy.
- Không mở vô hạn waiting threads/queue.
- Không retry trước Retry-After của từng response.
- Jitter làm bớt các retry đồng bộ.
- Cancellation giải phóng pending requests.
- Per-operation maxAttempts vẫn được enforce.
- Nếu circuit breaker open, không liên tục retry `CallNotPermittedException`.

### 25.2. Nested retry amplification

Ví dụ minh họa:

~~~text
Transport retries:       2 attempts
Service decorator:       3 attempts
Job scheduler:           4 runs

Worst-case wire requests: 2 × 3 × 4 = 24
~~~

Nếu ứng dụng chỉ đếm số lần gọi `OrdersGateway.createOrder`, có thể không thấy 24 requests trên wire. Dùng test local server để đếm actual requests; phân tách token fetch, redirects, HTTP retries và business operations trước khi kết luận.

## 26. Kiểm thử cancellation và interruption

### 26.1. Blocking policy

Nếu fake sleeper ném InterruptedException:

~~~java
Sleeper interruptedSleeper = duration -> {
    throw new InterruptedException("test cancellation");
};
~~~

Runner mẫu restore interrupted flag rồi ném IllegalStateException để dừng. Khi test trên test thread JUnit hiện tại, hãy chú ý **không để interrupted flag từ test lan sang tests khác**; kiểm thử trong worker thread riêng và xác minh thread state/exception trong worker.

Điều cần assert:

- Không gửi attempt mới sau interrupted wait.
- Exception được propagate.
- Không return success rỗng.
- Các request/response resources được release.
- Cancellation không rollback remote side effects.

### 26.2. Reactive cancellation

- Cancel subscription trước retry timer.
- Xác minh không có request tiếp theo.
- Hủy active request/buffers theo connector lifecycle.
- Không retry side-effect operation nếu parent task đã hủy.
- `StepVerifier.thenCancel()` hữu ích với publisher chưa complete.

### 26.3. Cancellation không phải retryable error

Không biến `InterruptedException`, `CancellationException` hoặc reactive cancel thành `RetryableResponseException`. Chúng biểu thị caller không còn muốn tiếp tục, khác với transient upstream outage.

## 27. Đo những loại request count nào?

| Counter | Đo điều gì? | Công cụ |
| --- | --- | --- |
| Application service call | Số lần use case gọi port | Fake/mock port |
| Retry supplier execution | Attempts nhìn từ retry coordinator | AtomicInteger |
| Mock Spring HTTP request | Request qua Spring request factory | MockRestServiceServer |
| Loopback wire request | Request server cục bộ nhận | MockWebServer.getRequestCount |
| Business commit | Side effect thực sự được server commit | Stateful fake/DB assertion |
| Retry waits | Số lần và durations chờ | Fake Sleeper |
| Active HTTP calls | Requests đồng thời | Server dispatcher/latches |
| Circuit rejects | Bị bulkhead/circuit từ chối trước wire | Resilience metrics |

**Những counters này không đồng nhất.** Một connect failure có thể tính là application attempt nhưng không đến MockWebServer. Một request bị redirect hoặc transparent retry có thể khiến wire count cao hơn số attempts do application tưởng tượng.

### 27.1. Gợi ý tên metrics

- `http.client.logical_operations`: số logical calls.
- `http.client.attempts`: tổng HTTP attempts.
- `http.client.retries`: attempts sau initial attempt.
- `http.client.retry_delay`: thời gian trì hoãn.
- `http.client.retry_exhausted`: exhaustion.
- `http.client.throttled`: số 429.
- `http.client.outcome_unknown`: POST outcome ambiguous.
- `http.client.operation_duration`: thời gian toàn operation.
- `http.client.pool_pending`: chờ connection pool.

Đây là **tên minh họa**, không phải metric framework tự động tạo. Tags nên có cardinality thấp (downstream, operation template, status class, outcome), không chứa raw key, token, order ID hoặc full URL.

### 27.2. Tracing logical call và attempts

Một parent span mô tả logical operation, các child spans/events mô tả attempts 1/2/3. Header correlation ID có thể giữ qua attempts, nhưng mỗi attempt nên có attempt index riêng trong telemetry. **Không dùng idempotency key làm metric label.**

## 28. Test matrix tổng hợp

| Scenario | Attempts | Wait | Idempotency | Outcome |
| --- | ---: | --- | --- | --- |
| GET 200 ngay | 1 | 0 | Không cần | Success |
| GET 503 → 200 | 2 | 100ms | Không cần | Success |
| GET 503 → 503 → 200 | 3 | 100ms, 200ms | Không cần | Success |
| GET 503 ba lần | 3 | 2 waits | Không cần | Exhausted |
| GET 429 + Retry-After 2s → 200 | 2 | 2s | Không cần | Success |
| GET 429 + Retry-After 3600s | 1 nếu vượt budget | 0 | Không cần | Throttled / stop |
| GET 401/403 | 1 | 0 | Không cần | Auth/permission failure |
| GET 400/404/409 | 1 | 0 | Không cần | Non-retryable |
| GET 200 malformed JSON | 1 | 0 | Không cần | Protocol error |
| POST có key K, 503 → 201 | 2 | 100ms | **K trên cả hai** | Success theo contract |
| POST thiếu key | 0 nếu validate local | 0 | Thiếu | Input failure |
| POST không có server dedup contract | 1 | 0 | Không đủ để safe retry | Unknown khi response mất |
| POST socket reset sau body | Theo contract | Theo policy | Key không đổi nếu replay | Unknown/reconcile |
| Operation hết total deadline | Không attempt thêm | Không vượt deadline | Theo operation | Deadline exceeded |
| Caller cancel trong backoff | Không attempt thêm | Timer bị hủy | Giữ state nếu resume | Cancelled |
| Nhiều operations nhận 429 | Bounded | Retry-After+jitter | Mỗi operation một key | Không tạo retry storm |

Một bộ test tốt có **cả positive và negative assertions**. Phần lớn bug không phải “không retry được”, mà là **retry những thứ không được retry hoặc gửi quá nhiều calls**.

## 29. Các lỗi thiết kế và kiểm thử thường gặp

**“maxRetries=3 nghĩa chỉ có 3 HTTP calls.”** Không nhất thiết. Có thể là initial + 3 retries.

**“Chỉ cần assert cuối cùng trả 200.”** Chưa đủ. Có thể đã gửi 10 calls trước đó.

**“Retry-After: 2 là 2 milliseconds.”** Sai. Dạng delay-seconds tính bằng giây.

**“Retry-After luôn là integer.”** Sai. HTTP-date cũng hợp lệ.

**“Dùng Thread.sleep trong mọi unit test.”** Test chậm/flaky. Inject Sleeper/virtual scheduler.

**“Dùng Instant.now() trong date parser test.”** Phụ thuộc wall clock/timezone; inject Clock.

**“Có Retry-After thì POST được retry.”** Sai. Header chỉ hướng dẫn chờ, không tạo idempotency guarantee.

**“Mỗi attempt tạo UUID mới.”** Sai với cùng logical command; key phải ổn định.

**“Cùng key cho mọi order để tiết kiệm dữ liệu.”** Sai. Các logical operations khác nhau phải có keys khác nhau.

**“Test header Idempotency-Key chứng minh exactly-once.”** Sai. Phải kiểm tra server-side dedup/stateful contract.

**“Retry mọi IOException.”** Có thể retry TLS trust failure hoặc operation đã commit; phải phân loại.

**“Retry mọi 4xx.”** Dễ gây auth/bad request retry loop.

**“JSON parse error là transient network error.”** Thường không; đây là protocol/data contract failure.

**“MockRestServiceServer chứng minh network timeout.”** Sai. Nó không chạy TCP/TLS thật.

**“Rate limit khác retry nên không cần phối hợp.”** Sai. Retry attempts cũng tiêu tốn rate quota.

**“Cancel future là server rollback.”** Sai. Cancellation không bảo đảm remote side effects dừng.

**“Không cần test hidden retries của HTTP engine.”** Sai. Wire request count có thể lớn hơn application attempts.

**“Sau exhaustion trả empty list cho dễ xử lý.”** Có thể biến lỗi mất dữ liệu thành success, rất nguy hiểm với export/pagination.

## 30. Checklist triển khai và kiểm thử

- [ ] Xác định `maxAttempts` hay `maxRetries` theo API của mỗi thư viện.
- [ ] Có retry matrix theo method, operation, status và exception.
- [ ] Không retry auth/validation/protocol errors không được phép.
- [ ] POST chỉ retry nếu provider hỗ trợ server-side idempotency phù hợp.
- [ ] Key được tạo một lần cho logical operation và giữ nguyên qua attempts.
- [ ] Body/headers quan trọng giữ ổn định khi replay cùng operation.
- [ ] Key mới cho logical operation mới; không reuse key với payload khác.
- [ ] Có test concurrent same-key requests và dedup nếu bạn sở hữu server.
- [ ] Có parse Retry-After seconds/HTTP-date/past/invalid/huge.
- [ ] Không sleep sớm hơn server Retry-After.
- [ ] Có max attempts, max single delay và monotonic total deadline.
- [ ] Có backoff và jitter, inject randomness để unit test deterministic.
- [ ] Unit tests dùng fake sleeper/clock, không real sleep.
- [ ] Có test 200 ngay, 503→200, 503xN, 429 + Retry-After.
- [ ] Có test 401/403/400/409 và malformed JSON không retry.
- [ ] Có test unexpected extra HTTP requests bị phát hiện.
- [ ] Có test POST cùng key/body qua retries, missing key không gửi network.
- [ ] Có HTTP-loopback test đếm wire request count thật.
- [ ] Có socket reset/response timeout và outcome-unknown scenario.
- [ ] Có test cancellation/interruption không tạo attempts mới.
- [ ] Có test Retry-After vượt deadline/budget.
- [ ] Retry attempts chia sẻ concurrency/rate budget và không khuếch đại qua các layers.
- [ ] Không log raw Authorization, idempotency key hoặc sensitive body.
- [ ] Metrics tách logical operations, attempts, retries, exhausted, waits và outcome unknown.
- [ ] Đã phân biệt mock request tests với TLS/HTTP2/pool/network integration tests.
- [ ] CI tests độc lập clock thời gian thật, DNS công cộng và partner production.

## 31. Bài tập thực hành tổng hợp

Bạn triển khai Partner Orders API có GET /orders/{id} và POST /orders. Partner giới hạn 20 requests/second cho một credential, trả 429/503 khi quá tải và hỗ trợ idempotency key cho POST trong 24 giờ theo tenant + payload.

1. Thiết kế retry policy table cho GET/POST cùng 400/401/403/404/409/429/503 và transport errors.
2. Giải thích `maxAttempts=3` gồm bao nhiêu retries.
3. Viết Retry-After parser hỗ trợ delay-seconds và HTTP-date.
4. Test parser bằng fixed Clock; không sử dụng Instant.now() trong assertions.
5. Viết fake sleeper ghi wait durations không sleep thật.
6. Test GET 503→200, đếm đúng 2 requests.
7. Test GET 503→503→200, waits 100ms và 200ms.
8. Test GET 503x3, exhaustion không có attempt 4.
9. Test 429 Retry-After=2s, delay hiệu lực không ít hơn 2s.
10. Test Retry-After quá lớn, không sleep và không retry sớm.
11. Test 401, 403, 400, 409 không retry.
12. Test 200 malformed JSON không retry.
13. Test POST 503→201, giữ cùng Idempotency-Key và body.
14. Test POST key rỗng bị từ chối trước khi gửi request.
15. Test hai logical POST operations dùng keys khác nhau.
16. Thiết kế stateful fake server để chứng minh 2 HTTP requests nhưng 1 business commit.
17. Dùng MockWebServer để đếm actual wire requests và kiểm tra request headers.
18. Mô phỏng socket reset sau POST, phân loại OUTCOME_UNKNOWN.
19. Thêm monotonic deadline 5s và fake ticker để test exhausted budget.
20. Thêm injected jitter source, test delay luôn nằm trong giới hạn policy.
21. Dùng WebClient fake ExchangeFunction và StepVerifier.withVirtualTime cho 503x2→200.
22. Xác minh Reactor Retry.fixedDelay không tự parse Retry-After.
23. Mô phỏng 10 logical calls đồng thời nhận 429, kiểm tra shared rate budget.
24. Hủy operation trong retry backoff, xác minh request count không tăng.
25. Gắn nested retry vào adapter + decorator, tìm retry amplification qua wire count.
26. Viết báo cáo metrics và test coverage: logical calls, attempts, retries, waits, exhausted, throttled, outcome unknown.

### Câu hỏi tự kiểm tra

**1.** `maxAttempts=3` nghĩa là bao nhiêu retries tối đa?  
**Đáp án:** Hai retries sau initial attempt.

**2.** `Retry-After: 5` nghĩa là gì?  
**Đáp án:** Năm giây, không phải năm mili giây.

**3.** Retry-After có hỗ trợ HTTP-date không?  
**Đáp án:** Có, cần tính duration so với injected Clock.

**4.** Vì sao không dùng Thread.sleep trong unit test retry?  
**Đáp án:** Test chậm/flaky; fake Sleeper hoặc virtual scheduler cho kết quả deterministic.

**5.** POST có Idempotency-Key header là an toàn retry chưa?  
**Đáp án:** Chưa; server phải cam kết dedup và client giữ cùng key/payload trong operation.

**6.** Khi POST mất response sau khi đã gửi body, điều gì chưa biết?  
**Đáp án:** Server có thể đã commit side effect; outcome unknown, cần reconcile/idempotent replay theo contract.

**7.** MockRestServiceServer.verify xác minh điều gì?  
**Đáp án:** Mock expectations được thỏa mãn, không chứng minh TLS/socket timing hoặc business dedup.

**8.** Khi nào dùng MockWebServer?  
**Đáp án:** Khi cần HTTP engine/socket thật, wire request count, disconnect/timeout/TLS tests.

**9.** Reactor Retry.fixedDelay(2, ...) thường tạo bao nhiêu attempts?  
**Đáp án:** Tối đa ba subscriptions: initial + hai retries.

**10.** Retry.fixedDelay có tự honor Retry-After không?  
**Đáp án:** Không. Cần parse header và xây reactive delay policy riêng.

**11.** Khi Retry-After vượt total deadline, làm gì?  
**Đáp án:** Dừng hoặc schedule follow-up theo business policy; không đợi quá budget và không retry trước server delay.

**12.** Tại sao phải tách logical operation count với wire request count?  
**Đáp án:** Transparent retries, redirects và nested retry layers có thể tạo nhiều wire requests hơn số lần gọi ở application.

> **Ghi nhớ:** Kiểm thử retry phải chứng minh **đúng số attempts, đúng delay, đúng lỗi được phép retry, đúng key/body phát lại và dừng đúng điều kiện**. MockRestServiceServer phù hợp kiểm thử request contract của Spring RestClient; MockWebServer kiểm thử actual HTTP requests. Với side-effect POST, **không suy ra chưa commit khi response bị mất**: chỉ retry khi partner có idempotency contract rõ ràng và luôn sử dụng **cùng key cho cùng logical operation**.


