# Đặt timeout, retry, circuit breaker và giới hạn tốc độ ở cơ chế tích hợp

## 1. Vì sao outbound integration cần cơ chế bảo vệ?

Một ứng dụng học tập gọi dịch vụ thanh toán, email và danh mục khóa học của đối tác. Những dịch vụ này có thể chậm, tạm ngừng, giới hạn số request hoặc trả lỗi không nhất quán. Nếu mỗi use case tự đặt timeout và retry theo cách riêng, hệ thống dễ tạo tải dây chuyền, gửi lệnh trùng và khó kiểm soát khi provider gặp sự cố.

Bốn cơ chế có mục tiêu khác nhau:

- **Timeout:** giới hạn thời gian chờ một thao tác.
- **Retry:** thử lại khi lỗi có thể phục hồi và việc lặp lại an toàn.
- **Circuit breaker:** tạm ngừng gọi dependency đang có tỷ lệ lỗi cao để tránh tiếp tục làm quá tải.
- **Rate limiter:** giới hạn tốc độ gửi request theo quota hoặc năng lực của dependency.

Chúng là **cơ chế tích hợp ở vòng ngoài**. Trong Clean Architecture, application phụ thuộc một port như `PaymentGateway`; adapter triển khai port và áp dụng timeout/retry/circuit breaker/rate limiter khi gọi HTTP hoặc SDK.

Sau bài, người học có thể chọn vị trí của từng cơ chế, cấu hình theo deadline và quota, tránh retry không an toàn, và kiểm thử hành vi khi dependency chậm hoặc ngừng hoạt động.

## 2. Đặt cơ chế tại outbound adapter

Application khai báo contract theo ngôn ngữ nghiệp vụ:

~~~java
// application/PaymentGateway.java
package com.acme.enrollment.application;

import java.math.BigDecimal;
import java.util.UUID;

public interface PaymentGateway {
    PaymentResult authorize(AuthorizePayment command);
}

public record AuthorizePayment(
    UUID workflowId,
    BigDecimal amount,
    String currency,
    String idempotencyKey
) {}

public sealed interface PaymentResult {
    record Authorized(String authorizationId) implements PaymentResult {}
    record Declined(String reasonCode) implements PaymentResult {}
}
~~~

Các public top-level types trong ví dụ được đặt ở các file Java riêng (`PaymentGateway.java`, `AuthorizePayment.java`, `PaymentResult.java`). Chúng được gom trong một khối để thể hiện contract liên quan.

Application không biết HTTP client, retry library hay trạng thái circuit breaker. Adapter chịu trách nhiệm:

~~~text
RegisterEnrollment use case
  -> PaymentGateway port
  -> ResilientPaymentAdapter
      -> overall deadline
      -> retry policy
          -> rate limiter
          -> circuit breaker
          -> per-attempt timeout
          -> HTTP/SDK client
  -> Payment provider
~~~

Đây là sơ đồ logic; thứ tự chính xác của decorator cần chọn theo semantics (ví dụ rate limit tính từng HTTP attempt hay từng logical operation). Không đưa `Retry`, `CircuitBreaker` hoặc `HttpResponse` vào domain model.

## 3. Timeout: giới hạn thời gian cho từng attempt và cả operation

Một timeout duy nhất thường chưa đủ:

| Timeout | Ý nghĩa |
| --- | --- |
| Connect timeout | Thời gian thiết lập kết nối |
| Response/read timeout | Thời gian chờ dữ liệu phản hồi |
| Per-attempt timeout | Giới hạn tổng thời gian của một lần gọi |
| Overall deadline | Giới hạn toàn bộ operation, gồm retry và backoff |
| Pool-acquire timeout | Thời gian chờ lấy connection từ pool |

Ví dụ: tổng deadline là 3 giây. Nếu mỗi lần gọi được chờ 2 giây rồi retry thêm 2 lần, operation có thể vượt xa deadline. Vì vậy mỗi attempt phải dùng **thời gian còn lại**, không chỉ một timeout cố định.

~~~text
overall deadline: 3,000 ms
attempt 1: 700 ms
backoff:   100 ms
attempt 2: 900 ms
backoff:   150 ms
attempt 3: tối đa phần thời gian còn lại
sau deadline: dừng và trả timeout/failure
~~~

Deadline nên được truyền hoặc tính xuyên suốt operation. Không reset lại toàn bộ timeout khi bắt đầu retry.

### Timeout không bảo đảm server đã dừng

Client hết thời gian chờ không có nghĩa provider chưa xử lý request. Provider có thể đã charge tiền nhưng response bị mất. Timeout khi gửi command có side effect có thể tạo **unknown outcome**; cần idempotency key hoặc API tra cứu operation trước khi gửi lại.

Nếu HTTP client hỗ trợ cancellation, hủy request khi deadline hết hạn để giải phóng tài nguyên. Cancellation cũng không chứng minh server đã rollback side effect.

## 4. Retry chỉ dành cho lỗi có thể phục hồi và thao tác an toàn

Phân loại dựa trên cả lỗi lẫn trạng thái side effect:

| Kết quả | Retry tự động? | Ghi chú |
| --- | --- | --- |
| DNS/network tạm lỗi trước khi gửi request | Có thể | Tôn trọng deadline và retry budget |
| Connection reset | Có điều kiện | Xác định request đã được gửi/chấp nhận chưa |
| HTTP 429 | Có điều kiện | Tôn trọng `Retry-After` và quota |
| HTTP 502/503/504 | Có điều kiện | Chỉ retry nếu operation an toàn |
| HTTP 400/401/403/404/422 | Thường không | Sửa request/credential/permission; 401 có flow refresh riêng |
| Business decline | Không | Kết quả nghiệp vụ, không phải lỗi transient |
| Timeout sau payment command | Không gửi lệnh mới mù quáng | Unknown outcome; query/retry cùng idempotency key |
| Bug hoặc invariant violation | Không | Sửa lỗi code |

HTTP status một mình không đủ phân loại. Provider có thể trả 500 sau khi đã commit side effect; cần hiểu contract của provider.

**Idempotency** bảo đảm nhiều lần gửi cùng một logical command có hiệu ứng tương đương một lần. Với payment, tạo key một lần cho workflow/operation và giữ nguyên qua mọi retry. Không tạo key mới cho mỗi attempt.

## 5. Exponential backoff, jitter và retry budget

Retry liên tục có thể làm provider quá tải hơn. Một policy thường kết hợp số attempt tối đa, overall deadline, exponential backoff, jitter, `Retry-After` và retry budget.

Full jitter:

\[
delay_n = random(0,\min(cap,base \times 2^n))
\]

Ví dụ `base = 100 ms`, `cap = 2 s`. Attempt đầu chọn ngẫu nhiên từ 0–100 ms; các attempt sau tăng mức trần nhưng không vượt 2 giây.

Pseudocode:

~~~java
for (int attempt = 1; attempt <= maxAttempts; attempt++) {
    try {
        return callProvider(idempotentCommand);
    } catch (TransientFailure failure) {
        if (attempt == maxAttempts) throw failure;

        Duration delay = fullJitter(attempt, baseDelay, maxDelay);
        if (deadline.remaining().compareTo(delay) <= 0) {
            throw new DeadlineExceeded();
        }
        sleeper.sleep(delay);
    }
}
~~~

Đây là pseudocode: `deadline`, `sleeper`, `fullJitter` và exception types cần được cung cấp. Mỗi lần retry phải dùng connection/transaction attempt mới nếu attempt trước đã thất bại ở tầng transaction.

Không retry `PermanentFailure` hoặc `UnknownOutcome` theo cùng policy. Với unknown outcome, tra cứu trạng thái hoặc retry cùng key theo contract của provider.

## 6. Circuit breaker: ngừng gọi khi dependency đang lỗi

Circuit breaker thường có ba trạng thái:

~~~mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: failure threshold reached
    OPEN --> HALF_OPEN: wait duration elapsed
    HALF_OPEN --> CLOSED: probe calls succeed
    HALF_OPEN --> OPEN: probe call fails
~~~

- **CLOSED:** request được phép đi qua; breaker ghi nhận kết quả.
- **OPEN:** từ chối nhanh, không gọi provider, thường trả `CallNotPermitted`.
- **HALF_OPEN:** chỉ cho một số probe giới hạn để xác định dependency đã phục hồi chưa.

Cấu hình thường gặp: sliding window theo số request hoặc khoảng thời gian; failure/slow-call threshold; số call tối thiểu; thời gian OPEN; số probe HALF_OPEN.

Không tính mọi lỗi là provider failure. `PaymentDeclined`, lỗi validation của client hoặc lỗi domain không nên làm breaker mở. Chỉ ghi nhận lỗi kỹ thuật/slow call thuộc dependency được bảo vệ.

Circuit breaker **không tự sửa lỗi và không thay retry**. Nó ngăn gọi liên tục khi dependency đang không khỏe. Fallback chỉ hợp lệ nếu có semantics rõ, ví dụ cache dữ liệu catalog cũ; không giả `Authorized` khi payment provider không phản hồi.

## 7. Rate limiter: kiểm soát tốc độ request

Rate limiter bảo vệ quota provider và ngân sách outbound. Các thuật toán phổ biến:

| Thuật toán | Đặc điểm |
| --- | --- |
| Fixed window | Đơn giản; có thể burst ở ranh giới hai cửa sổ |
| Sliding window | Phân phối đều hơn; tốn thêm state |
| Token bucket | Giới hạn tốc độ trung bình, cho phép burst theo bucket capacity |
| Leaky bucket | Làm phẳng tốc độ xử lý đầu ra |

Ví dụ token bucket: refill 10 token/giây, bucket chứa tối đa 20 token. Một request lấy một token; nếu hết token thì chờ hoặc từ chối theo policy.

~~~text
capacity = 20 tokens
refill = 10 tokens/second

available tokens = 0
request arrives -> wait for token or reject
token available -> consume 1 -> send request
~~~

Xác định quota theo provider account, tenant, API key hoặc endpoint. Limiter process-local không tự bảo vệ quota toàn hệ thống nếu chạy 10 replicas; khi quota là global, cần shared/distributed limiter hoặc chia ngân sách cho từng replica.

### Xử lý HTTP 429

Nếu provider trả `429 Too Many Requests`:
- Đọc và tuân thủ `Retry-After` (delta seconds hoặc HTTP date theo chuẩn).
- Không retry trước thời điểm provider cho phép.
- Nếu thời gian chờ vượt overall deadline, trả lỗi phù hợp hoặc xếp công việc vào queue.
- Cập nhật limiter local nếu contract/quota model cho phép.

Rate limiter của client và quota response của provider là hai nguồn tín hiệu; cần phối hợp để tránh request vượt hạn mức.

## 8. Bulkhead và connection pool là cơ chế bổ trợ

Rate limiter giới hạn **tốc độ**; bulkhead giới hạn **số công việc đồng thời**. Hai cơ chế không thay thế nhau.

Ví dụ, giới hạn tối đa 20 request payment đang chạy song song để một provider chậm không chiếm hết thread/connection của toàn ứng dụng. Dùng semaphore hoặc thread pool riêng cho dependency. Nếu hết permit, chờ có giới hạn hoặc fail fast.

Connection pool cũng cần max connections phù hợp, acquire timeout, idle/max lifetime theo provider; không giữ connection trong thời gian backoff và luôn đóng response body/stream đúng cách.

Không tăng pool size để che latency hoặc provider rate limit; việc đó có thể làm quá tải dependency.

## 9. Ghép các cơ chế theo một ngân sách thống nhất

Một logical operation có thể đi qua pipeline:

~~~text
PaymentGateway.authorize(command)
  -> establish overall deadline
  -> retry loop (only safe transient failures)
      -> check circuit breaker
      -> acquire rate-limit permit
      -> execute HTTP call with remaining per-attempt timeout
      -> record dependency outcome
  -> return result or classified failure
~~~

Ý nghĩa thứ tự:

- Rate limiter đặt trong retry loop nếu **mỗi HTTP attempt** đều tính quota.
- Kiểm tra breaker trước khi chờ permit để không tiêu quota cho request chắc chắn bị từ chối; limiter rejection không được ghi nhận nhầm là provider failure.
- Circuit breaker có thể đếm mỗi attempt hoặc một logical operation; chọn rõ để failure threshold có ý nghĩa.
- Per-attempt timeout nằm sát HTTP client; overall deadline bao cả retry/backoff.
- Retry không lặp lại `PaymentDeclined`.
- Nếu breaker OPEN, không retry `CallNotPermitted` liên tục; có thể trả lỗi tạm thời hoặc để workflow queue retry sau.

Thứ tự decorator ảnh hưởng hành vi. Breaker bao ngoài retry thường đếm một logical operation sau khi retry kết thúc; breaker nằm trong retry có thể đếm từng attempt. Rate limiter nằm trong retry thường tính mỗi attempt; nằm ngoài retry thường tính một logical operation. Chọn theo quota và failure-rate semantics; không có thứ tự duy nhất đúng cho mọi hệ thống.

## 10. Adapter triển khai port và che giấu resilience library

Một adapter có thể dùng thư viện như Resilience4j, nhưng application chỉ thấy `PaymentGateway`:

~~~java
public final class ResilientPaymentAdapter implements PaymentGateway {
    private final PaymentHttpClient client;
    private final OutboundCallPolicy callPolicy;

    public ResilientPaymentAdapter(
        PaymentHttpClient client,
        OutboundCallPolicy callPolicy
    ) {
        this.client = client;
        this.callPolicy = callPolicy;
    }

    @Override
    public PaymentResult authorize(AuthorizePayment command) {
        return callPolicy.execute(
            "payment-authorize",
            context -> client.authorize(command, context.attemptTimeout())
        );
    }
}
~~~

Các contract hỗ trợ của adapter:

~~~java
public interface PaymentHttpClient {
    PaymentResult authorize(
        AuthorizePayment command,
        Duration attemptTimeout
    );
}

public interface OutboundCallPolicy {
    <T> T execute(
        String operation,
        java.util.function.Function<AttemptContext, T> action
    );
}

public record AttemptContext(Duration attemptTimeout) {}
~~~

`PaymentHttpClient` và `OutboundCallPolicy` là abstraction thuộc adapter/infrastructure. `OutboundCallPolicy` cung cấp timeout còn lại cho mỗi attempt và thực thi retry/limiter/breaker theo cấu hình; nó không phải domain service. Các Java type public trong ví dụ là các file riêng theo quy tắc tổ chức source file của Java.

Ví dụ cấu hình minh họa:

~~~yaml
payment:
  connect-timeout: 300ms
  response-timeout: 900ms
  overall-deadline: 2500ms
  retry:
    max-attempts: 3
    base-delay: 100ms
    max-delay: 700ms
    jitter: full
    retryable: [connection-reset, 429, 502, 503, 504]
  circuit-breaker:
    window-size: 20
    minimum-calls: 10
    failure-rate-threshold: 50
    open-duration: 10s
    half-open-probes: 2
  rate-limit:
    permits-per-second: 10
    burst-capacity: 20
  bulkhead:
    max-concurrent-calls: 20
~~~

Đây là cấu hình minh họa, không phải mặc định cho mọi provider. Điều chỉnh theo SLA, quota, latency distribution, retry safety và overall deadline. Danh sách status retryable phải khớp semantics provider; không retry 502/503/504 với operation không idempotent.

## 11. Quan sát và vận hành

Theo dõi metric theo dependency/operation, tránh nhãn cardinality cao như user ID:

- Request count, success/failure rate.
- Latency p50/p95/p99.
- Timeout và connection pool wait.
- Retry attempts, retries exhausted, retry budget used.
- Circuit breaker state/open transitions.
- Rate-limit permits denied và provider 429.
- Bulkhead rejected/waiting calls.
- Unknown outcomes và reconciliation backlog.

Log/tracing nên có correlation ID và operation ID; không log API key, payment data nhạy cảm hoặc payload chứa PII. Cảnh báo khi breaker mở lâu, retry tăng bất thường hoặc queue reconciliation tồn đọng.

Fallback phải đo được và nhận diện trong response/telemetry. Không âm thầm trả dữ liệu stale hoặc kết quả giả như thể provider vừa xác nhận.

## 12. Kiểm thử timeout, retry, breaker và limiter

Không dùng sleep thật dài hoặc phụ thuộc mạng ngoài trong unit tests. Inject clock, scheduler, sleeper và fake HTTP client để kiểm soát thời gian/kết quả.

### Retry chỉ transient và dừng đúng số lần

~~~java
@Test
void retriesTransientFailureThenSucceeds() {
    AtomicInteger calls = new AtomicInteger();
    PaymentHttpClient client = (command, timeout) -> {
        if (calls.incrementAndGet() < 3) {
            throw new TransientFailure();
        }
        return new PaymentResult.Authorized("auth-1");
    };

    var result = adapterWithRetry(client).authorize(commandWithStableKey());

    assertInstanceOf(PaymentResult.Authorized.class, result);
    assertEquals(3, calls.get());
}

@Test
void doesNotRetryPaymentDeclined() {
    AtomicInteger calls = new AtomicInteger();
    PaymentHttpClient client = (command, timeout) -> {
        calls.incrementAndGet();
        return new PaymentResult.Declined("INSUFFICIENT_FUNDS");
    };

    adapterWithRetry(client).authorize(commandWithStableKey());

    assertEquals(1, calls.get());
}
~~~

Các helper là test fixtures minh họa. Test thêm: max attempts, overall deadline, Retry-After, stable idempotency key và không retry unknown outcome bằng key mới.

### Circuit breaker

- Sau đủ số lỗi kỹ thuật, breaker chuyển OPEN.
- Khi OPEN, client không được gọi fake provider.
- Sau wait duration, HALF_OPEN chỉ cho số probe cấu hình.
- Probe thành công đủ điều kiện thì CLOSED; probe thất bại thì OPEN lại.
- Business decline không làm breaker mở.

Dùng fake clock để test chuyển trạng thái mà không phải chờ thời gian thật.

### Rate limiter và timeout

- Burst không vượt bucket capacity.
- Refill theo thời gian đúng rate.
- Request vượt quota chờ/từ chối theo policy.
- Provider 429 với Retry-After không được retry sớm hơn.
- Request quá deadline bị timeout; không tạo attempt mới.
- Bulkhead đầy không làm số concurrent calls vượt giới hạn.

### Integration test

Dùng mock HTTP server hoặc sandbox provider để kiểm:
- Connect/read timeout và cancellation.
- Mapping HTTP response/headers thành error contract.
- Idempotency key được giữ nguyên qua retry.
- 429/Retry-After được xử lý đúng.
- Circuit breaker chỉ bảo vệ dependency đã cấu hình.
- Response body/connection được giải phóng sau timeout/failure.

## 13. Anti-pattern và checklist

| Anti-pattern | Rủi ro | Điều chỉnh |
| --- | --- | --- |
| Timeout rất dài hoặc không timeout | Giữ thread/connection vô hạn | Connect/read/per-attempt và overall deadline |
| Retry mọi exception | Lặp business rejection và lỗi vĩnh viễn | Error classification |
| Retry payment với key mới | Charge trùng | Stable idempotency key |
| Mỗi tầng đều retry | Khuếch đại tải | Một retry owner và retry budget |
| Circuit breaker tính business decline là failure | Mở breaker sai | Chỉ đếm dependency failures/slow calls |
| Rate limiter process-local cho global quota | Nhiều replica cộng dồn vượt quota | Shared limiter hoặc chia quota |
| Dùng circuit breaker thay rate limiter | Không giữ được quota | Dùng đúng cơ chế |
| Giữ connection trong backoff | Cạn pool | Release giữa attempts |
| Fallback giả thành công | Che lỗi và tạo dữ liệu sai | Fallback có semantics/telemetry |
| Retry sau unknown outcome bằng operation mới | Duplicate side effect | Query/reconcile hoặc cùng key |

Checklist review:
- Timeout connect/read/per-attempt/overall đã có chưa?
- Deadline có bao gồm retry và backoff không?
- Timeout có thể xảy ra sau side effect không?
- Retry chỉ áp dụng transient và thao tác idempotent?
- Idempotency key ổn định qua các attempt?
- Có attempt limit, jitter, Retry-After và retry budget?
- Retry có bị nhân qua nhiều tầng?
- Circuit breaker bỏ qua business rejection?
- Half-open probe và recovery duration phù hợp?
- Rate limit scope là process, tenant hay provider account?
- Bulkhead/pool giới hạn concurrency?
- Metrics/logs đủ chẩn đoán mà không lộ secrets?
- Tests bao phủ timeout, retry, breaker, quota và integration mapping?

## 14. Tổng kết

Timeout giới hạn thời gian chờ; retry phục hồi lỗi tạm thời; circuit breaker ngăn gọi dependency đang không khỏe; rate limiter kiểm soát tốc độ request. Bulkhead và connection pool giới hạn tài nguyên đồng thời.

Trong Clean Architecture, các cơ chế này thuộc **outbound adapter/infrastructure**. Application chỉ phụ thuộc port nghiệp vụ như `PaymentGateway`; composition root chọn adapter và cấu hình policy theo provider. Retry phải có giới hạn, deadline và idempotency; timeout phải được xem xét cùng unknown outcome; breaker chỉ đếm lỗi của dependency; limiter phải phù hợp phạm vi quota thực tế.

**Tích hợp bền vững không phải là thử lại nhiều lần. Đó là biết khi nào nên chờ, khi nào nên dừng, giới hạn tải ra sao và làm thế nào giữ đúng semantics nghiệp vụ khi dependency thất bại.**
