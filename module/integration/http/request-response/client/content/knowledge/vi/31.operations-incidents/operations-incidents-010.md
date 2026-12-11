# Retry storm, circuit breaker mở và giới hạn lưu lượng từ nhà cung cấp

Một dịch vụ Checkout gọi Payment Provider để xác thực thanh toán. Provider bắt đầu trả `503 Service Unavailable` và `429 Too Many Requests`. Client tự retry ba lần; API gateway cũng retry; service mesh retry thêm; nhiều workers cùng dùng một connection pool. Một request ban đầu nhanh chóng trở thành nhiều requests lặp lại. Provider càng chậm, các requests càng tồn tại lâu, pool càng đầy, queue càng dài và các lần retry tiếp tục đổ vào. Khi Provider hồi phục, lượng retry tồn đọng lại tạo một đợt tải mới, khiến hệ thống vừa hồi phục lại suy sụp.

Đây là **retry storm**: lượng requests được khuếch đại bởi các cơ chế thử lại, thường xảy ra khi dependency đang suy giảm. **Circuit breaker** giúp ngừng gửi calls tới một dependency đang lỗi trong một khoảng thời gian, còn **rate limit/concurrency limit** kiểm soát tốc độ và số calls được phép vào. Ba cơ chế bổ trợ nhau, nhưng mỗi cơ chế bảo vệ một giới hạn khác nhau.

Bài học thuộc chương **Vận hành và sự cố**, module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`. Module tập trung thiết kế HTTP client tin cậy từ URI, header, method, response đến authentication, timeout, retry, connection pooling, observability và kiểm thử các tình huống mạng bất thường. Bài này đi sâu vào cách vận hành khi provider throttling hoặc outage, dùng JDK `HttpClient`, Spring `RestClient`/`WebClient` và Resilience4j để thiết kế resilience có giới hạn.

> **Nguyên tắc:** Retry chỉ hữu ích khi lần thử tiếp theo có cơ hội thành công và còn nằm trong deadline/budget. Circuit breaker không thay thế rate limiter; rate limiter không thay thế timeout; timeout không chứng minh một write chưa xảy ra. Mọi retry write phải giữ idempotency contract và xử lý outcome UNKNOWN.

Các provider, thresholds, quotas và số liệu trong bài là **ví dụ minh họa**. Cần đối chiếu tài liệu API, SLA, rate limit scope, idempotency retention và chính sách vận hành của provider trước khi áp dụng. Không chạy load test hoặc fault injection trên provider thật khi chưa có phê duyệt.

## 1. Nhận diện retry storm và failure amplification

Một lần retry có thể là hợp lý khi lỗi transient và request có thể thực hiện lại an toàn. Nhưng retry không miễn phí. Nó tiêu thụ:
- bandwidth, connection/stream slots và provider quota;
- CPU để serialize/parse, TLS, auth và xử lý responses;
- thread, event-loop, executor và memory trong lúc chờ;
- retry budget của chính operation và thời gian deadline của caller;
- năng lực phục hồi của provider đang quá tải.

### Một request trở thành nhiều attempts

Giả sử mỗi tầng cho phép tối đa 3 attempts (tính cả lần đầu):

```text
Caller
  -> API Gateway: maxAttempts = 3
      -> Order Service: maxAttempts = 3
          -> Payment Adapter: maxAttempts = 3
              -> Provider

Worst-case attempts per logical call = 3 × 3 × 3 = 27
```

Nếu 1.000 logical calls/s cùng thất bại, hệ thống có thể tạo tới **27.000 outbound attempts/s** trong tình huống worst-case, chưa tính retries của service mesh/load balancer. Đây là upper bound đơn giản khi retry lồng nhau; thực tế phụ thuộc error classification, timeout, backoff và việc mỗi tầng có gửi lại hay không.

**Retry ownership nên tập trung tại một tầng hiểu semantics nghiệp vụ và idempotency**, thường là integration adapter/operation coordinator. Tầng dưới không nên âm thầm retry mọi lỗi nếu tầng trên cũng có policy. Có thể vẫn có transport retry rất hẹp, nhưng phải được tính vào một **shared attempt budget** và quan sát được.

### Retry storm hình thành như thế nào?

```mermaid
flowchart TD
    A["Provider chậm / 429 / 503"] --> B["Request duration tăng"]
    B --> C["In-flight và pool occupancy tăng"]
    C --> D["Timeout / caller deadline"]
    D --> E["Clients retry đồng loạt"]
    E --> F["Provider nhận thêm traffic"]
    F --> A
    E --> G["Queue / executor / connection pool đầy"]
    G --> H["Unrelated requests cũng chậm"]
    H --> E
```

Vòng lặp này là **positive feedback**: một lỗi nhỏ có thể khuếch đại thành outage đa dịch vụ. Circuit breaker, admission control, bounded queue, retry budget và jitter cắt các mắt xích khác nhau.

### Dấu hiệu nhận biết

- Attempts/s tăng nhanh nhưng logical operations/s không tăng tương ứng.
- Requests per operation tăng; retries/operation vượt baseline.
- Provider 429/503/504 hoặc connection/read timeouts tăng.
- Pool pending acquisitions, in-flight requests, executor queue và memory tăng.
- p95/p99 latency và deadline failures tăng; successful goodput giảm.
- Nhiều clients bắt đầu retries tại thời điểm gần giống nhau.
- Khi provider phục hồi, retry backlog/half-open probes tạo burst thứ hai.

Không kết luận retry storm chỉ vì retry counter lớn: một client có thể retry có kiểm soát và vẫn đạt goodput. Cần chứng minh **traffic amplification + suy giảm hiệu quả/ảnh hưởng resource hoặc provider**.

## 2. Phân biệt retry, timeout, circuit breaker, rate limit và bulkhead

Các cơ chế thường bị gộp chung thành “resilience”. Mỗi cơ chế có mục tiêu riêng:

| Cơ chế | Kiểm soát | Khi kích hoạt | Không giải quyết một mình |
| --- | --- | --- | --- |
| Timeout/deadline | Thời gian tối đa chờ | Một phase hoặc toàn operation quá hạn | Không chứng minh remote chưa xử lý |
| Retry | Số lần thử lại | Lỗi transient, operation còn budget | Không bảo vệ provider nếu không có rate/budget |
| Backoff + jitter | Thời điểm retry | Tránh retries dồn cục | Không giới hạn tổng attempts nếu không có cap |
| Retry budget | Tổng retries được phép | Retries vượt phần ngân sách | Không giới hạn requests ban đầu |
| Circuit breaker | Có cho phép gọi dependency không | Failure/slow-call threshold đạt | Không giới hạn tốc độ khi circuit CLOSED |
| Rate limiter | Arrival rate trong cửa sổ | Vượt quota requests/time | Không giới hạn số calls đang chạy nếu latency cao |
| Concurrency limiter/bulkhead | In-flight calls | Đạt số slot tối đa | Không đảm bảo provider quota theo giây |
| Bounded queue | Số việc chờ | Hàng đợi đầy | Không sửa dependency chậm; phải reject/degrade |
| Load shedding | Loại bỏ tải không thiết yếu | Không còn capacity/deadline | Không thể cứu một operation đã gửi side effect |
| Fallback/cache | Hành vi khi dependency lỗi | Optional dependency unavailable | Không được giả lập payment/auth success |

### Phối hợp theo một request

```mermaid
flowchart TD
    A["Logical operation + absolute deadline"] --> B["Admission / per-tenant rate limit"]
    B --> C{"Circuit permits?"}
    C -->|No| X["Fail fast / approved fallback"]
    C -->|Yes| D["Bulkhead concurrency permit"]
    D --> E["HTTP attempt with phase timeouts"]
    E --> F{"Outcome?"}
    F -->|Valid success| G["Return result; release permit"]
    F -->|Permanent / unsafe| H["Return terminal error"]
    F -->|Transient and retry-safe| I["Check retry budget + deadline"]
    I -->|No budget| H
    I -->|Allowed| J["Backoff + jitter + Retry-After"]
    J --> C
    F -->|Unknown write outcome| K["Reconcile / same idempotency key"]
    K --> G
    K --> H
```

Rate limiter thường đặt **trước** việc chiếm expensive concurrency permit; retry cũng phải đi qua giới hạn lưu lượng. Circuit breaker kiểm tra trước attempt, và failure classification cần cập nhật state sau attempt. Bulkhead permit phải được giải phóng trong mọi nhánh kết thúc, kể cả timeout/cancel; với async body streaming, không release quá sớm khi network resource còn giữ.

## 3. Hiểu rate limit từ hợp đồng của provider

Provider có thể giới hạn theo:
- API key, OAuth client, merchant/account, tenant hoặc subscription;
- endpoint/operation (ví dụ `authorize` khác `GET /catalog`);
- IP/egress region, organization hoặc toàn provider;
- requests per second, requests per minute, concurrent operations;
- weighted quota theo payload, page size hoặc cost của operation.

Không suy rate limit từ một con số duy nhất trong response. Đọc contract và response headers/error body để xác định **scope, window, burst capacity, reset semantics và policy**.

### 429 và Retry-After

HTTP `429 Too Many Requests` thường báo rate limiting; provider có thể trả `Retry-After` theo delay-seconds hoặc HTTP-date. Header này là tín hiệu cần được diễn giải theo RFC 9110 và provider contract. Nó không phải cam kết rằng quota chắc chắn được reset đúng lúc, cũng không cho phép client chờ vô hạn nếu business deadline ngắn hơn.

Ví dụ:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 3
RateLimit-Limit: 100
RateLimit-Remaining: 0
RateLimit-Reset: 1733911200
```

Header `RateLimit-Limit`, `RateLimit-Remaining` và `RateLimit-Reset` ở ví dụ là **provider-specific/convention**, không mặc định tồn tại hoặc có cùng semantics ở mọi API. Client phải dựa trên tài liệu provider; `Retry-After` có chuẩn HTTP riêng.

### 429 khác 503

| Response | Ý nghĩa thường gặp | Phản ứng |
| --- | --- | --- |
| `429 Too Many Requests` | Client/account vượt rate/quota | Giảm tốc, áp quota scope đúng, tôn trọng Retry-After |
| `503 Service Unavailable` | Server tạm không sẵn sàng/quá tải/bảo trì | Backoff, retry bounded nếu safe, circuit breaker |
| `504 Gateway Timeout` | Gateway/proxy không nhận upstream response kịp | Outcome có thể mơ hồ, xem operation semantics |
| Client connect timeout | Không thiết lập được connection trong thời hạn | Xem phase; retry chỉ khi safe |
| Client read/response timeout | Không nhận/đọc đủ response trong thời hạn | Với write, remote outcome có thể UNKNOWN |

429 có thể được tạo bởi WAF/API gateway trước origin; 503 có thể đến từ origin hoặc intermediary. Không thể chỉ nhìn status để biết chính xác tầng nào gây lỗi. Correlate headers/request IDs và provider telemetry nếu được phép.

### Rate-limit scope và fairness

Một global limiter cho tất cả tenants có thể khiến một tenant sử dụng gần hết quota và làm các tenant khác bị starvation. Thiết kế:
- global provider quota;
- per-provider-account/credential quota;
- per-tenant fair share hoặc weighted quota;
- per-operation class (critical vs optional);
- concurrency cap theo từng provider/region.

Tuy nhiên, quá nhiều per-tenant limiters có thể gây memory/cardinality growth. Dùng bounded lifecycle/eviction và không đưa tenant IDs thành metric labels vô hạn. Một account có quota riêng phải có key riêng trong limiter state; không trộn token của account A với quota account B.

## 4. Mô hình rate limiting và concurrency limiting

### Token bucket

Token bucket tích lũy tokens với tốc độ `r` tokens/second đến capacity `B`. Mỗi request cần một hoặc nhiều tokens. Khi đủ tokens, request được admit; khi hết, request bị reject hoặc đợi theo bounded policy.

```text
Capacity B = 100 tokens
Refill rate r = 20 tokens/second

At full bucket:
  A burst of up to 100 requests can be admitted.
After burst:
  Sustained average admission rate is limited to ~20 requests/second.
```

Đây là mô hình tốt khi provider cho phép burst ngắn và steady rate riêng. Nếu provider chỉ cho fixed window “100 requests/minute”, token bucket 100/s sẽ không tương đương. Phải map đúng semantics provider.

### Fixed window và sliding window

| Thuật toán | Ưu điểm | Rủi ro |
| --- | --- | --- |
| Fixed window | Dễ triển khai, ít state | Boundary burst: gần cuối và đầu hai windows có thể gấp đôi rate |
| Sliding log | Chính xác theo từng timestamp | Memory/CPU cao với lượng requests lớn |
| Sliding window counter | Xấp xỉ mượt, ít state hơn log | Là ước lượng, phụ thuộc window |
| Token bucket | Burst + sustained rate rõ | Không tự mô tả concurrency |
| Leaky bucket / paced queue | Làm phẳng tốc độ phát | Queue delay, cần cap/reject khi backlog |

Nếu provider áp quota theo credential trên nhiều app replicas, limiter **per-process** không đảm bảo global quota. Ví dụ 10 pods mỗi pod cho 100 req/s sẽ có thể tạo 1.000 req/s đến provider. Cần distributed limiter/shared quota coordinator, partitioned budget có accounting, hoặc phân bổ static quota an toàn cho từng replica.

### Rate limit không phải concurrency limit

Một service cho phép 100 requests/s nhưng latency 5 giây có thể giữ xấp xỉ 500 calls in-flight ở steady state (theo Little’s Law `L=λW`). Nếu client chỉ có concurrency cap 50, nó sẽ không đạt 100 RPS ở latency đó; nếu chỉ có rate limit 100/s mà không cap concurrency, slow responses có thể giữ quá nhiều resources.

**Dùng cả hai:**
- rate limiter kiểm soát requests mới mỗi đơn vị thời gian;
- bulkhead/semaphore giới hạn in-flight;
- bounded queue/admission timeout giới hạn chờ;
- deadline tổng giới hạn tuổi operation.

### Reject hay wait?

Với synchronous user request, chờ lâu trong queue có thể tiêu thụ deadline và connection/thread của caller. Khi queue đầy:
- reject nhanh với lỗi nội bộ/HTTP 429 hoặc 503 theo API contract;
- trả 202 chỉ khi đã ghi công việc bền vững và thật sự xử lý async;
- degrade optional dependency nếu business contract cho phép;
- không xếp hàng vô hạn.

Một request bị limiter từ chối **trước khi gửi HTTP** không được tính là provider attempt hay provider failure; nó là admission rejection ở phía client/service.


## 5. Quyết định lỗi nào được retry

Không phải mọi exception/status đều là transient. Policy cần kết hợp:
1. **Operation semantics:** GET read-only, POST tạo charge, PUT cập nhật state, DELETE có side effect.
2. **Outcome certainty:** client biết chắc request chưa gửi, đã nhận terminal response, hay remote outcome UNKNOWN.
3. **Provider contract:** status/error code, idempotency key, retryable conditions và retention.
4. **Time budget:** còn deadline và retry budget không?
5. **Load condition:** circuit, rate limit, queue và provider quota có cho phép attempt tiếp theo không?

### Ma trận retry mẫu

| Lỗi/kết quả | Retry mặc định? | Lý do / bước tiếp theo |
| --- | --- | --- |
| DNS temporary failure | Có điều kiện | Retry bounded với jitter; nếu hostname sai/cấu hình sai thì dừng |
| TCP connect timeout/refused | Có điều kiện | Chỉ khi operation safe và dependency có thể phục hồi |
| TLS certificate/hostname invalid | **Không** | Lỗi cấu hình/trust/security, retries không sửa được |
| Pool acquire timeout | Thường không retry ngay | Local saturation; retry tạo thêm queue |
| HTTP 408 | Có điều kiện | Xem request có được xử lý và provider contract |
| HTTP 429 | Có | Tôn trọng Retry-After, quota scope và deadline |
| HTTP 500 | Không mặc định | Provider có thể đã commit side effect trước khi lỗi |
| HTTP 502/503 | Có điều kiện | Thường transient nhưng proxy/origin outcome vẫn có thể mơ hồ |
| HTTP 504 | Có điều kiện | Gateway timeout không chứng minh origin chưa xử lý |
| HTTP 400/401/403/404/405/415 | Thường không | Request/auth/route/media contract cần sửa; ngoại lệ do API contract |
| HTTP 409 | Theo typed error | Có thể duplicate-in-flight, version conflict hoặc business conflict |
| HTTP 422 | Theo typed error | Validation/decline thường terminal; không retry payload y hệt |
| JSON/schema/contract error | Không | Response không phù hợp hợp đồng; điều tra provider/client version |
| Caller cancellation | Không | Caller đã rút; không khởi động attempt mới |
| Global deadline exceeded | Không | Operation hết ngân sách |

Đây là policy khởi điểm, không thay thế provider contract. Ví dụ 404 có thể là eventual-consistency window khi lookup; 409 có thể là “same idempotency key is processing”; 500 có thể xảy ra trước hoặc sau remote commit. Phải parse **typed error code** trong body bounded và có semantics rõ ràng.

### Phân biệt safe read với write có side effect

- GET read-only thường retry được nếu URI/headers/snapshot/filter giữ nguyên và provider thực sự tuân thủ semantics.
- PUT/DELETE có semantics idempotent theo HTTP nhưng application side effects, version preconditions và external effects vẫn phải theo contract.
- POST thường không idempotent mặc định. Muốn retry an toàn cần provider-side idempotency key/dedup, cùng payload canonical và cùng key qua mọi attempts.
- Một POST timeout sau khi gửi body có thể đã tạo effect. Ghi outcome **UNKNOWN**, lookup/reconcile theo operation ID/key trước khi quyết định.
- Không tự tạo key mới để “thử lại” khi outcome cũ chưa rõ; key mới có thể tạo khoản charge/đơn mới.

### Cây quyết định retry

```mermaid
flowchart TD
    A["Attempt ended"] --> B{"Valid terminal success?"}
    B -->|Yes| S["Return success"]
    B -->|No| C{"Permanent contract/auth/business error?"}
    C -->|Yes| F["Stop; return terminal outcome"]
    C -->|No| D{"Remote write outcome unknown?"}
    D -->|Yes| R["Lookup/reconcile using same operation/key"]
    D -->|No| E{"Retry-safe and transient?"}
    E -->|No| F
    E -->|Yes| G{"Deadline + retry budget + limiter allow?"}
    G -->|No| F
    G -->|Yes| H["Backoff + jitter + Retry-After"]
    H --> I["Circuit/bulkhead/admission check"]
    I --> A
```

## 6. Exponential backoff, jitter và Retry-After

Nếu mọi client retry sau đúng 1 giây, chúng có thể tiếp tục đồng bộ với nhau. Exponential backoff tăng khoảng chờ qua attempts; jitter phân tán thời điểm gửi lại.

### Exponential backoff có cap

Một dạng cơ bản:

\[
d_n=\min(d_{\max},d_0 \times 2^{n-1})
\]

Với `d0=200 ms`, `dmax=5 s`:

| Attempt tiếp theo | Delay base |
| ---: | ---: |
| 1 | 200 ms |
| 2 | 400 ms |
| 3 | 800 ms |
| 4 | 1.600 ms |
| 5 | 3.200 ms |
| 6 trở đi | 5.000 ms (cap) |

Không nhất thiết mọi retry policy phải dùng multiplier 2. Điều quan trọng là delay có giới hạn, phù hợp retry deadline và không làm queue tồn đọng vô hạn.

### Jitter strategies

| Strategy | Công thức minh họa | Tác dụng |
| --- | --- | --- |
| Full jitter | `U(0, min(cap, base × 2^n))` | Phân tán mạnh, giảm đồng bộ |
| Equal jitter | `base/2 + U(0, base/2)` | Không quá ngắn, vẫn có phân tán |
| Decorrelated jitter | `U(base, min(cap, previous × 3))` | Phân tán phụ thuộc delay trước |

Không dùng `Thread.sleep(fixedDelay)` cho toàn bộ clients khi đang outage. Random jitter phải được kiểm thử reproducibly bằng seed trong test; production dùng random source phù hợp.

### Xử lý Retry-After

RFC 9110 cho phép `Retry-After` dưới dạng:
- delay-seconds: chuỗi số nguyên không âm, ví dụ `Retry-After: 3`;
- HTTP-date: ngày/giờ HTTP hợp lệ.

Quy trình:
1. Parse header theo RFC; từ chối giá trị malformed/âm/overflow.
2. Nếu là HTTP-date, tính delay so với clock hiện tại; dùng clock có đồng bộ và cân nhắc clock skew.
3. Không cắt ngắn một delay tối thiểu do provider yêu cầu. So delay với local maximum và operation deadline; nếu vượt budget thì không retry đồng bộ, hãy fail/defer theo contract.
4. Kết hợp jitter nếu contract cho phép, tránh tất cả clients phát lại đúng một thời điểm. Không được giảm delay dưới mức provider yêu cầu khi header là minimum wait.
5. Nếu Retry-After lớn hơn deadline, **không retry operation đồng bộ**; trả/defer/reconcile theo contract.
6. Quan sát giá trị delay được áp dụng ở metric histogram, không tạo metric label cho từng giá trị.

Nếu provider yêu cầu “đợi tối thiểu 30 giây” mà caller deadline còn 2 giây, trả lỗi/defer lành mạnh hơn là vi phạm Retry-After để thử ngay.

### Retry chỉ khi còn deadline

Ví dụ caller deadline 2 giây:
- attempt 1 mất 700 ms;
- backoff 200 ms;
- attempt 2 mất 900 ms;
- tổng 1.800 ms, còn 200 ms để mapping/return.

Nếu bắt đầu attempt 3, dù timeout của mỗi HTTP request là 1 giây, logical operation chắc chắn vượt deadline. Từng request timeout riêng **không thay thế** một absolute deadline được truyền qua các tầng.

### Java helper cho full jitter và Retry-After

```java
import java.time.Clock;
import java.time.Duration;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.Optional;
import java.util.concurrent.ThreadLocalRandom;

final class RetryDelays {
    static Duration fullJitter(
            int retryNumber, Duration base, Duration cap) {
        if (retryNumber < 1 || base.isNegative() ||
                base.isZero() || cap.isNegative() || cap.isZero()) {
            throw new IllegalArgumentException("Invalid retry policy");
        }

        long multiplier = 1L << Math.min(retryNumber - 1, 30);
        long baseMillis = Math.min(
                cap.toMillis(),
                saturatingMultiply(base.toMillis(), multiplier));
        long jitterMillis = baseMillis <= 0
                ? 0
                : baseMillis == Long.MAX_VALUE
                    ? ThreadLocalRandom.current().nextLong(Long.MAX_VALUE)
                    : ThreadLocalRandom.current().nextLong(baseMillis + 1);
        return Duration.ofMillis(jitterMillis);
    }

    static Optional<Duration> parseRetryAfter(
            String header, Clock clock) {
        if (header == null || header.isBlank()) {
            return Optional.empty();
        }
        String value = header.trim();

        try {
            if (value.matches("[0-9]+")) {
                long seconds = Long.parseLong(value);
                Duration parsed = Duration.ofSeconds(seconds);
                return Optional.of(parsed);
            }
        } catch (ArithmeticException | NumberFormatException invalid) {
            return Optional.empty();
        }

        try {
            var retryAt = ZonedDateTime.parse(
                    value, DateTimeFormatter.RFC_1123_DATE_TIME);
            Duration parsed = Duration.between(
                    clock.instant(), retryAt.toInstant());
            if (parsed.isNegative()) {
                parsed = Duration.ZERO;
            }
            return Optional.of(parsed);
        } catch (DateTimeParseException invalid) {
            return Optional.empty();
        }
    }

    private static long saturatingMultiply(long value, long multiplier) {
        try {
            return Math.multiplyExact(value, multiplier);
        } catch (ArithmeticException overflow) {
            return Long.MAX_VALUE;
        }
    }
}
```

Đây là helper minh họa. Production cần policy khi header malformed (bỏ retry hoặc dùng local fallback theo contract), đảm bảo `base.toMillis()` không bị 0 do duration nhỏ hơn 1 ms nếu không mong muốn, và **không cắt ngắn delay tối thiểu do provider yêu cầu**. Caller phải so delay đã parse với local maximum và remaining deadline; nếu không đủ thời gian thì dừng retry/defer, không retry sớm hơn header. Với HTTP-date, parse thành công nhưng clock skew vẫn có thể ảnh hưởng; cần NTP/time sync và metrics.

## 7. Retry budget, attempt cap và bảo vệ retry amplification

Một retry budget giới hạn **phần traffic được phép dùng cho attempts bổ sung**. Nó có thể tính theo:
- max attempts per logical operation;
- tỷ lệ retries trên initial requests trong một cửa sổ;
- token bucket riêng cho retries;
- deadline tổng;
- provider/account quota còn lại;
- global budget chia sẻ giữa pods/instances.

### Ví dụ budget theo tỷ lệ

Giả sử cho phép tối đa 10 retries trên 100 initial attempts trong cửa sổ đo. Khi retry budget token bucket cạn, requests mới vẫn có thể được gửi **lần đầu** nếu admission/rate policy cho phép, nhưng các retries bổ sung bị từ chối. Một số hệ thống áp budget chặt hơn cho toàn logical operation; hãy ghi rõ semantics.

```text
initial attempts: 100
retry budget:      10 tokens
retry needed:      25
retry admitted:    10
retry denied:      15

Total outbound attempts = 110, not 125
```

Tỷ lệ 10% chỉ minh họa. Khi hệ thống vừa khởi động, budget bucket có thể full; refill rate và burst capacity phải được tính để không tạo retry burst sau restart. Nếu mỗi pod có retry budget riêng, tổng budget toàn cụm bằng tổng các pod budgets, nên phải phân bổ theo replicas hoặc dùng shared coordinator.

### Retry budget khác maxAttempts

- `maxAttempts=3` giới hạn mỗi operation tối đa ba lần, nhưng một triệu operations vẫn có thể tạo ba triệu attempts.
- Retry budget toàn provider giới hạn tổng retries trong một thời gian, nhưng một operation có thể dùng hết phần budget của mình nếu không có per-operation cap.
- Cần cả **per-operation attempt cap + shared retry budget + absolute deadline**.
- Retry budget không thay thế initial admission rate limit hoặc concurrency bulkhead.

### Một attempt budget thống nhất qua các tầng

Thiết kế logical operation context có:
- `operationId` và deadline tuyệt đối;
- attempts đã dùng và max attempts;
- retry tokens/permission;
- provider quota key/operation class;
- stable idempotency key cho write;
- trace/correlation context.

Các tầng gateway, service, adapter và transport phải **không nhân retry độc lập**. Có thể truyền metadata nội bộ hoặc dùng orchestration service chịu trách nhiệm duy nhất; đừng tin client caller tự khai retry budget mà không validate.

## 8. Timeout hierarchy và retry scheduling

Timeouts nên được đặt theo phase và tổng operation budget:

```text
Caller / business deadline:     2,000 ms
  Admission queue max wait:       50 ms
  Pool acquire timeout:          100 ms
  Connect timeout:               300 ms
  TLS/handshake budget:           within connect/setup policy
  HTTP response/read timeout:    900 ms per attempt
  Retry backoff budget:          200 ms total (example)
  Mapping/validation reserve:    150 ms
  Safety margin:                 remaining budget
```

Các số chỉ minh họa. Không cộng cơ học mọi timeout như thể chúng diễn ra tuần tự: DNS, TCP, TLS, request write, server wait và body read có thể có overlap hoặc phụ thuộc transport. Cần đo thực tế và cấu hình sao cho **mỗi phase deadline không vượt absolute deadline còn lại**.

### Deadline propagation

Nếu service A còn 800 ms và gọi service B, B không nên bắt đầu một request với timeout 2 giây. Truyền deadline/remaining budget trong nội bộ (không expose untrusted header thành authority) và mỗi hop tính:

\[
T_{\mathrm{attempt}} \leq
T_{\mathrm{remaining}} - T_{\mathrm{reserved\ mapping}} - T_{\mathrm{reserved\ response}}
\]

Nếu thời gian còn lại không đủ một attempt hữu ích, fail fast/defer. Không reset timeout 2 giây ở mỗi retry; điều đó biến một operation 2 giây thành 6–10 giây.

### Hủy không đồng nghĩa remote rollback

Khi caller cancel, `Mono.timeout`, future timeout hoặc socket reset:
- có thể hủy local subscription/request processing;
- có thể đóng stream/release connection;
- **không đảm bảo** provider chưa nhận hoặc đã hủy side effect;
- với write, trạng thái có thể UNKNOWN và cần tra cứu/idempotency.

Vì vậy, timeout policy là bảo vệ tài nguyên/thời gian; idempotency/reconciliation là bảo vệ correctness nghiệp vụ. Hai việc này phải được thiết kế riêng nhưng phối hợp.


## 9. Circuit breaker: CLOSED, OPEN và HALF_OPEN

Circuit breaker bảo vệ caller khỏi tiếp tục gọi một dependency đang lỗi. Nó không sửa provider; nó **tạm thời từ chối calls mới** dựa trên kết quả của những calls trước.

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: failure/slow-call threshold reached
    OPEN --> HALF_OPEN: wait duration elapsed
    HALF_OPEN --> CLOSED: permitted probes succeed
    HALF_OPEN --> OPEN: probe failure / slow call
    OPEN --> OPEN: calls rejected fast
```

### Ba trạng thái

| State | Hành vi | Ý nghĩa |
| --- | --- | --- |
| **CLOSED** | Cho phép calls; ghi nhận outcomes | Dependency đang được thử bình thường |
| **OPEN** | Từ chối calls nhanh bằng CallNotPermitted | Tránh tiếp tục tải vào dependency đang lỗi |
| **HALF_OPEN** | Chỉ cho một số ít probe calls | Kiểm tra provider đã hồi phục chưa |

Ở Resilience4j, `waitDurationInOpenState` xác định thời gian trước khi cho phép HALF_OPEN theo cấu hình. HALF_OPEN chỉ cho một số `permittedNumberOfCallsInHalfOpenState`; không phải “mở hết traffic”. Nếu các probes thành công theo policy, breaker CLOSED; nếu thất bại/slow threshold, trở lại OPEN.

### Circuit breaker threshold

Circuit breaker có thể sử dụng:
- **failure rate threshold**: phần trăm calls được coi là failure trong sliding window;
- **slow call rate threshold**: phần trăm calls vượt một duration threshold;
- **minimum number of calls**: đủ mẫu trước khi tính rate;
- **sliding window type/size**: count-based hoặc time-based;
- **wait duration/open state** và HALF_OPEN permitted probes;
- **exception/status predicate**: loại nào được tính failure, loại nào ignore.

Ví dụ:
- sliding window 20 calls;
- minimum calls 10;
- failure rate threshold 50%;
- slow call duration threshold 800 ms;
- slow call rate threshold 60%;
- open wait 10 s;
- HALF_OPEN probes 3.

Đây là số liệu giả định. Một dependency chỉ có 2 requests/phút sẽ không nên dùng cùng window/count threshold như 2.000 requests/s. Với low traffic, circuit có thể không mở kịp; cần synthetic health, longer window hoặc policy riêng.

### Không tính mọi lỗi là provider failure

Một số lỗi phản ánh client-side usage:
- invalid URL/URI, serialization bug, schema validation;
- 400/401/403/404 expected theo contract;
- local rate limiter rejection, bulkhead rejection, circuit already open;
- caller cancellation hoặc deadline đã hết trước khi gửi request.

Nếu đưa các lỗi này vào breaker như provider failure, circuit có thể mở sai. Ngược lại, nếu bỏ 429/503 hoặc slow calls ra ngoài policy một cách vô điều kiện, breaker không phản ánh overload thật. Cần một **allowlist/denylist có giải thích** theo operation/provider.

Với write HTTP, timeout sau gửi request có thể là UNKNOWN. Breaker có thể xem attempt là lỗi transport/slow call để bảo vệ resources, nhưng **business operation state vẫn UNKNOWN**; không biến nó thành DECLINED_FINAL.

### Một breaker theo dependency hay theo endpoint?

- Một breaker cho toàn provider account đơn giản, nhưng lỗi một endpoint optional có thể làm chặn payment critical.
- Breaker per operation/route cô lập tốt hơn, nhưng tăng số breaker states và khó phân bổ provider-wide quota.
- Breaker per tenant có thể tăng state/cardinality không kiểm soát.
- Chọn key có ý nghĩa vận hành: ví dụ `payments-authorize-region-a` hoặc `inventory-read-region-b`, giới hạn số cấu hình được phép.

Nếu provider có global outage, nhiều breakers per endpoint có thể cùng mở. Alerting nên group theo dependency/provider để tránh một page cho từng breaker.

## 10. Rate limiter, bulkhead và circuit breaker hoạt động cùng nhau

Một hệ thống bảo vệ provider thường có nhiều lớp admission:

1. **Global/per-account rate limiter:** giới hạn tốc độ theo quota provider.
2. **Per-operation limiter:** bảo vệ critical vs optional traffic.
3. **Circuit breaker:** từ chối calls khi failure/slow signals cho thấy provider suy giảm.
4. **Bulkhead:** giới hạn concurrent calls/in-flight resource use.
5. **Bounded queue/admission deadline:** chặn backlog không giới hạn.
6. **Retry budget:** dành một phần nhỏ capacity cho retry thay vì làm tăng tải tùy ý.

### Ví dụ sizing sơ bộ

Giả sử provider quota 120 requests/s, mean response 300 ms, max latency budget 1,5 s. Theo Little's Law, 120 × 0,3 ≈ 36 calls in-flight trung bình. Một bulkhead cap 60 có thể có headroom, nhưng p95/slow tail và fan-out cần được load test. Rate limiter 100/s (giữ headroom 20/s) **không bảo đảm** 60 concurrency đủ nếu provider latency tăng lên 1 giây; khi đó L≈100. Có thể phải reject/backpressure hoặc hạ rate theo health signal.

Không suy max concurrency từ mean latency duy nhất. Đo in-flight/p95/p99, response size, retries và provider quota thực.

### Bảng phản ứng khi provider suy giảm

| Tín hiệu | Rate limiter | Circuit breaker | Bulkhead |
| --- | --- | --- | --- |
| 429 tăng | Giảm rate theo scope, honor Retry-After | Có thể count theo policy | Không nhất thiết đổi |
| 503/slow calls tăng | Có thể giảm rate | Mở theo failure/slow threshold | Cap in-flight để bảo vệ client |
| Pool pending tăng | Admission thấp hơn | Breaker có thể chưa biết provider lỗi | Giảm queue/limit |
| Provider hồi phục | Tăng dần rate | HALF_OPEN probes rồi CLOSED | Giữ cap an toàn |
| Tenant A vượt quota | Giảm A / fair share | Không nhất thiết mở breaker toàn provider | Không để A chiếm hết permits |
| Client DNS/TLS misconfig | Rate limiter không sửa | Có thể mở nếu được classify failure | Ngăn tài nguyên bị giữ quá lâu |

### Retry có đi qua rate limiter và circuit breaker không?

Mỗi attempt mới phải được kiểm tra **retry budget, rate limiter, circuit breaker và bulkhead**. Nếu một retry bỏ qua limiter, nó có thể vượt quota chính xác khi provider đang quá tải. Nếu circuit OPEN, không nên ngủ rồi thử lại liên tục trong mỗi caller thread; fail fast hoặc schedule lại async theo policy.

Thứ tự chi tiết phụ thuộc framework decorator composition. Cần test thứ tự gọi để tránh:
- retry quanh breaker làm mỗi attempt được breaker ghi nhận đúng (hoặc ngược lại breaker bao ngoài retry chỉ ghi logical call);
- rate limiter chỉ áp một lần cho logical operation trong khi attempts lặp không bị tính quota;
- bulkhead permit giữ suốt thời gian backoff dù không có HTTP request;
- fallback bị đo như provider success.

Một cấu hình rõ ràng thường có retry policy ở orchestration layer, mỗi **actual attempt** đi qua limiter/breaker/bulkhead, còn operation timer đo toàn bộ retries/backoff.

## 11. Resilience4j với Spring: cấu hình breaker, limiter và bulkhead

Resilience4j cung cấp các module riêng cho CircuitBreaker, RateLimiter, Retry và Bulkhead; Spring integration có thể sử dụng annotation/AOP hoặc programmatic decorators. Cần quản lý version qua dependency BOM tương thích với Spring Boot hiện tại; tên properties và behavior cụ thể phải kiểm tra theo phiên bản đang dùng.

### Cấu hình mẫu

```yaml
resilience4j:
  circuitbreaker:
    instances:
      paymentAuthorize:
        slidingWindowType: COUNT_BASED
        slidingWindowSize: 20
        minimumNumberOfCalls: 10
        failureRateThreshold: 50
        slowCallDurationThreshold: 800ms
        slowCallRateThreshold: 60
        waitDurationInOpenState: 10s
        permittedNumberOfCallsInHalfOpenState: 3
        automaticTransitionFromOpenToHalfOpenEnabled: true
  ratelimiter:
    instances:
      paymentProvider:
        limitForPeriod: 100
        limitRefreshPeriod: 1s
        timeoutDuration: 0
  bulkhead:
    instances:
      paymentAuthorize:
        maxConcurrentCalls: 60
        maxWaitDuration: 0
```

Đây là **YAML mẫu**, không phải một provider quota đã xác nhận. RateLimiter config minh họa 100 permits/giây theo cách Resilience4j refreshes permissions; không nhất thiết mô phỏng chính xác mọi token-bucket semantics của provider. `timeoutDuration: 0` và `maxWaitDuration: 0` thể hiện fail fast thay vì queue; xác nhận syntax/behavior trên phiên bản dependency. Nếu provider cho burst hoặc Retry-After, limiter cần cập nhật policy tương ứng chứ không chỉ hard-code 100/s.

### Programmatic call với RestClient

```java
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.ratelimiter.RateLimiter;
import io.github.resilience4j.bulkhead.Bulkhead;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

final class ProtectedPaymentClient {
    private final RestClient http;
    private final CircuitBreaker breaker;
    private final RateLimiter limiter;
    private final Bulkhead bulkhead;

    ProtectedPaymentClient(
            RestClient http,
            CircuitBreaker breaker,
            RateLimiter limiter,
            Bulkhead bulkhead) {
        this.http = http;
        this.breaker = breaker;
        this.limiter = limiter;
        this.bulkhead = bulkhead;
    }

    PaymentReply authorize(PaymentCommand command) {
        // Retry orchestration được đặt ở một tầng duy nhất.
        // Mỗi lần gọi method này là một actual HTTP attempt.
        var decorated = Bulkhead.decorateSupplier(bulkhead,
                RateLimiter.decorateSupplier(limiter,
                    CircuitBreaker.decorateSupplier(breaker,
                        () -> http.post()
                                .uri("/v1/charges")
                                .contentType(MediaType.APPLICATION_JSON)
                                .header("Idempotency-Key",
                                        command.idempotencyKey())
                                .body(command.toWireRequest())
                                .retrieve()
                                .body(PaymentReply.class))));
        return decorated.get();
    }
}
```

Đoạn code minh họa composition; **thứ tự decorator trong thực tế là policy cần review/test**. Nếu CircuitBreaker bao quanh rate limiter/bulkhead, local rejection có thể bị breaker ghi nhận như provider failure tùy exception predicate. Có thể cấu hình `ignoreExceptions`/`recordException` hoặc chuyển admission check ra ngoài breaker để loại local rejections. Phải viết test chứng minh một bulkhead rejection không làm breaker mở sai.

Các types `PaymentCommand`, `PaymentReply` và method `toWireRequest()` là domain adapters giả định. Với POST charge, retry orchestration phải giữ cùng idempotency key và immutable request; timeout/connection reset được map UNKNOWN/reconciliation, không tự gọi method với key mới.

### Retry decorator: đừng gắn annotation một cách mù quáng

Resilience4j có `Retry` module và Spring AOP annotations; nhưng annotation nesting/ordering giữa Retry, CircuitBreaker, RateLimiter và Bulkhead phụ thuộc proxy/aspect order. Một config nhìn ngắn có thể:
- retry toàn bộ cả local bulkhead rejections;
- gọi breaker một lần cho logical call thay vì mỗi attempt;
- retry cả 401/403/400;
- giữ semaphore trong lúc backoff;
- tạo nested retries với gateway/service mesh.

Với workflow quan trọng, có thể điều phối retry **programmatically** để nhìn rõ attempt boundary và deadline. Nếu dùng annotations, ghi rõ aspect order và kiểm thử số lần provider thực nhận, breaker event counts, limiter permissions và permit release.

### Fallback không được giả lập thành công

- Optional profile enrichment có thể trả cached/stale profile nếu contract cho phép và gắn freshness.
- Inventory lookup có thể trả “temporarily unavailable/unknown” và chặn fulfillment theo policy.
- Payment authorization **không** được trả success giả khi circuit OPEN.
- Authentication/authorization không được bỏ qua để giữ availability.
- Một fallback cache hit không được tính thành provider HTTP success; đo outcome `fallback` riêng.

### Cần có health của breaker và limiter

Export metrics/events:
- breaker state (CLOSED/OPEN/HALF_OPEN), failure rate, slow call rate, buffered calls;
- rejected calls do OPEN;
- rate limiter available permissions, rejected calls;
- bulkhead available concurrent calls, rejected/waiting;
- retry attempts, retries denied by budget, Retry-After delay;
- dependency status/latency, logical operation outcome, UNKNOWN backlog.

Không tạo metric labels từ arbitrary breaker names do caller gửi. Cấu hình instances theo allowlist và giới hạn số instance.

## 12. Resilience với WebClient: mỗi subscription là một attempt mới

Với reactive pipeline, `retryWhen` resubscribe upstream, do đó request HTTP có thể được gửi lại. Operator ordering quyết định mỗi attempt đi qua rate limiter, circuit breaker và bulkhead bao nhiêu lần.


Một pattern dễ hiểu là có một outer operation timer/deadline, một retry orchestration có attempt cap/budget, mỗi attempt gọi adapter method, và bên trong attempt admission/rate/circuit/bulkhead kiểm tra đúng một lần. Mỗi attempt ghi một outcome; outer operation ghi một terminal outcome. Không bọc cùng pipeline bằng retry annotation ở gateway, Spring service và WebClient connector đồng thời.

### Ví dụ WebClient với Retry bounded

```java
import java.time.Duration;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

record ReadReply(String id, String state) {}

final class CatalogAdapter {
    private final WebClient http;

    CatalogAdapter(WebClient http) {
        this.http = http;
    }

    Mono<ReadReply> read(String id) {
        return Mono.defer(() ->
                http.get()
                    .uri("/v1/items/{id}", id)
                    .retrieve()
                    .bodyToMono(ReadReply.class))
            .retryWhen(Retry.backoff(2, Duration.ofMillis(100))
                .maxBackoff(Duration.ofSeconds(1))
                .jitter(0.5)
                .filter(this::isRetryableReadFailure))
            .timeout(Duration.ofSeconds(2));
    }

    private boolean isRetryableReadFailure(Throwable error) {
        if (error instanceof WebClientResponseException response) {
            int status = response.getStatusCode().value();
            return status == 429 || status == 502
                    || status == 503 || status == 504;
        }
        // Production: inspect allowlisted transport causes:
        // temporary DNS/connect/reset, not TLS trust or contract errors.
        return false;
    }
}
```

Ví dụ trên minh họa một GET read-only. `Retry.backoff(2, ...)` nghĩa là **tối đa hai retries sau lần đầu** trong API Reactor Retry; tổng tối đa ba subscriptions khi mọi lần đều thuộc filter. `timeout(Duration.ofSeconds(2))` bao toàn pipeline ở vị trí này, nhưng cần xác minh semantics của Reactor version và phase-specific timeouts ở connector. Một timeout từ outer operator có thể được đưa vào filter nếu operator order thay đổi; test chính xác số attempts và cancellation.

**Retry-After chưa được tích hợp trong ví dụ này.** Production adapter phải đọc response header trước khi chuyển status thành exception, parse delay theo mục 6, kiểm tra deadline và schedule delay tương ứng. Không retry 429/503 ngay chỉ vì generic `Retry.backoff` chưa biết Retry-After.

Với GET catalogue, một 503 có thể retry bounded. Với POST charge, body phải replayable/immutable, cùng Idempotency-Key qua tất cả attempts, provider phải dedupe cùng key + payload atomically, outcome UNKNOWN phải trigger lookup/reconciliation, và không retry sau khi key retention hết nếu chưa biết kết quả. Một generic WebClient filter không tự biết những semantics này; đặt retry tại adapter/use-case cụ thể.

Reactive bulkhead phải **không block event-loop** bằng semaphore chờ lâu. Dùng fail-fast/concurrency operators hoặc bulkhead implementation hỗ trợ reactive semantics; nếu dùng blocking semaphore, chỉ chạy ở scheduler bounded riêng. Permit được giữ tới khi body publisher kết thúc/cancel cleanup, không chỉ đến lúc headers về.

### JDK HttpClient: policy nằm ở lớp điều phối bên ngoài

JDK `HttpClient` cung cấp HTTP transport, connection reuse và `send`/`sendAsync`; nó không tự cung cấp circuit breaker, provider quota limiter hay business retry budget. Có thể bọc một **attempt** bằng Resilience4j giống RestClient, nhưng phải đo/giữ body lifecycle đúng.

Ví dụ minh họa cho fixture nhỏ, có response size cap được bảo đảm từ test server:

```java
import java.io.IOException;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.concurrent.CancellationException;
import java.util.concurrent.CompletionException;
import java.util.function.Supplier;

import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.ratelimiter.RateLimiter;

Supplier<HttpResponse<byte[]>> oneAttempt = () -> {
    try {
        return httpClient.send(
                request,
                HttpResponse.BodyHandlers.ofByteArray());
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        throw new CancellationException("HTTP attempt interrupted");
    } catch (IOException transportFailure) {
        throw new CompletionException(transportFailure);
    }
};

// Áp admission/breaker/bulkhead cho MỖI attempt.
// Retry orchestration vẫn nằm ở một owner bên ngoài.
var protectedAttempt = Bulkhead.decorateSupplier(bulkhead,
        RateLimiter.decorateSupplier(limiter,
            CircuitBreaker.decorateSupplier(breaker, oneAttempt)));

HttpResponse<byte[]> response = protectedAttempt.get();
```

Đoạn code giả định `httpClient`, `request`, và các Resilience4j instances đã được cấu hình; body byte array chỉ dùng cho response nhỏ, bounded. Với response lớn dùng `BodyHandlers.ofInputStream()` và giữ bulkhead permit tới khi body đã được consume/close; không giải phóng permit ngay khi headers về. Cấu hình breaker để bỏ qua cancellation/local admission exceptions và chỉ record transport/status failures phù hợp; không record mọi `CompletionException` như provider failure mà không inspect cause.

Mỗi retry cần tạo request mới với **remaining absolute deadline**, cùng URI/body/idempotency key và cùng operation identity. `HttpRequest.timeout` đặt timeout của request đó; nó không tự duy trì tổng deadline qua backoff. Với POST có body, BodyPublisher phải replayable và provider phải hỗ trợ idempotency. Nếu send/response timeout xảy ra sau khi body đã gửi, operation có thể UNKNOWN; dùng lookup/reconciliation trước khi quyết định attempt tiếp theo. Với `sendAsync`, bounded concurrency và cancellation cleanup vẫn bắt buộc; không tạo futures không giới hạn.
## 13. Một rate limiter token bucket đơn giản cho local process

Ví dụ sau chỉ minh họa thuật toán token bucket trong **một JVM**. Nó không phải distributed quota coordinator và không bảo đảm tổng provider quota qua nhiều pods.

```java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.ReentrantLock;

final class LocalTokenBucket {
    private final ReentrantLock lock = new ReentrantLock();
    private final double capacity;
    private final double refillPerNano;
    private double tokens;
    private long lastRefillNanos;

    LocalTokenBucket(double capacity, double tokensPerSecond) {
        if (capacity <= 0 || tokensPerSecond <= 0) {
            throw new IllegalArgumentException("Invalid bucket");
        }
        this.capacity = capacity;
        this.refillPerNano =
                tokensPerSecond / TimeUnit.SECONDS.toNanos(1);
        this.tokens = capacity;
        this.lastRefillNanos = System.nanoTime();
    }

    boolean tryAcquire() {
        lock.lock();
        try {
            long now = System.nanoTime();
            long elapsed = Math.max(0L, now - lastRefillNanos);
            tokens = Math.min(capacity,
                    tokens + elapsed * refillPerNano);
            lastRefillNanos = now;

            if (tokens < 1.0) {
                return false;
            }
            tokens -= 1.0;
            return true;
        } finally {
            lock.unlock();
        }
    }
}
```

Đây là limiter local process; 10 instances mỗi instance 100 tokens/s có thể cùng phát 1.000 requests/s. Token bucket cho burst ban đầu tới capacity; nếu provider quota là fixed window, thuật toán có thể không khớp. `System.nanoTime()` thích hợp để tính elapsed refill trong một process; không persist giá trị nanoTime qua restart. Một request bị reject là local admission rejection, không tính provider failure. Production cần metrics granted/rejected, token availability, capacity, refill rate và limiter key; không tạo object vô hạn cho mỗi tenant. Code không có blocking wait/queue; caller có thể fail fast hoặc schedule retry nội bộ bounded nhưng không giữ thread chờ token. Cần distributed coordination/partitioned budgets nếu quota chia sẻ qua pods.

### Fairness và priority classes

Nếu critical payment và optional profile enrichment cùng một limiter, traffic optional có thể tiêu hết quota. Dùng provider-wide ceiling, reserved capacity/weighted share cho critical operation, per-tenant fair scheduling, bounded low-priority queue và emergency shed optional calls khi provider rate-limits. Không tạo hai limiter độc lập mỗi cái được phép dùng 100% provider quota; nếu quota tổng là 100 req/s, payment 100/s + catalog 100/s vẫn có thể vi phạm provider.

## 14. Xử lý 429/503 tại runtime và điều chỉnh lưu lượng

Khi nhận 429 hoặc 503, phản ứng nên theo một chuỗi có quan sát:

1. **Classify:** ghi status/error code, provider account/operation và response headers cần thiết (không log secrets).
2. **Respect provider hints:** parse Retry-After, quota reset và request correlation ID theo contract.
3. **Reduce admission:** giảm rate/concurrency cho đúng scope bị giới hạn; tránh hạ global traffic nếu chỉ một account bị throttle.
4. **Bound retries:** retry budget, max attempts, deadline, jitter.
5. **Open circuit khi cần:** nếu failure/slow-call signals cho thấy provider không thể phục vụ, fail fast.
6. **Protect critical work:** ưu tiên operations quan trọng; shed optional calls/cache nếu contract cho phép.
7. **Reconcile writes:** timeout/502/503 sau POST có thể UNKNOWN; lookup cùng operation/key.
8. **Observe recovery:** giảm dần throttling sau khi probes và metrics cho thấy provider ổn định.

### Không tăng rate đột ngột ngay sau khi circuit đóng

Khi breaker chuyển HALF_OPEN rồi CLOSED, toàn bộ clients có thể đồng thời thấy “provider healthy” và xả backlog. Dùng ít half-open probes, gradual ramp-up, rate limiter giữ ceiling, jitter cho scheduled jobs/retries, bounded queues có expiration và retry backlog ưu tiên theo deadline/business value.

### Quota headers và adaptive concurrency

Nếu provider có quota theo account và response header báo remaining/reset, update limiter theo đúng account key; xử lý header missing/malformed/clock skew; không tin client-supplied quota values; đặt upper/lower bounds cho adaptive control; tránh oscillation bằng smoothing/hysteresis; đảm bảo replicas không race khi update distributed state.

Một số hệ thống giảm concurrency khi latency/queue tăng và tăng từ từ khi ổn định. Đây là feedback controller; nếu điều chỉnh quá nhanh hoặc tín hiệu noisy, có thể oscillate. Bắt đầu với static safe cap, đo baseline, sau đó thử adaptive policy trong staging. Đặt min/max, rate of change, cooldown, provider-specific signals và kill switch. Không dùng thuật toán adaptive không kiểm soát trên payment critical path ngay trong incident.


## 15. Metrics, logs, traces và cảnh báo cho retry storm

Không chỉ đếm số lần retry. Cần đo được **tải đầu vào, attempts được gửi, kết quả cuối nghiệp vụ, limiter/circuit state và resource saturation**.

### Bộ metrics tối thiểu

| Metric | Type | Labels bounded | Mục đích |
| --- | --- | --- | --- |
| `outbound_http_attempts_total` | Counter | dependency, operation, result | Số HTTP attempts và outcome |
| `outbound_retries_total` | Counter | dependency, operation, reason | Số retries được thực hiện |
| `outbound_retries_denied_total` | Counter | dependency, reason | Retry budget/deadline từ chối |
| `logical_operations_total` | Counter | dependency, operation, outcome | Logical success/failed/unknown/fallback |
| `outbound_attempt_duration_seconds` | Histogram | dependency, operation, result | Latency của mỗi attempt |
| `logical_operation_duration_seconds` | Histogram | dependency, operation, outcome | Latency toàn operation gồm backoff |
| `outbound_inflight_requests` | Gauge | dependency, operation | Attempts đang hoạt động |
| `outbound_pool_pending_acquires` | Gauge | dependency, pool | Chờ connection/stream slot |
| `outbound_pool_active` | Gauge | dependency, pool | Resource đang dùng trong pool |
| `resilience_circuit_state` | Gauge | dependency, operation, state | Breaker CLOSED/OPEN/HALF_OPEN |
| `resilience_circuit_rejected_total` | Counter | dependency, operation | Calls fail-fast do circuit OPEN |
| `resilience_rate_limited_total` | Counter | dependency, scope, reason | Local/provider admission rejection |
| `resilience_bulkhead_rejected_total` | Counter | dependency, operation | In-flight cap từ chối |
| `retry_after_delay_seconds` | Histogram | dependency, operation | Delay server yêu cầu |
| `payment_unknown_age_seconds` | Histogram/Gauge | dependency, operation | Tuổi operation chưa xác định |
| `provider_quota_remaining` | Gauge | dependency, account_alias | Quota còn lại nếu provider cung cấp |

Tên trên là **convention do bài học đặt**, không phải metric mặc định của Spring/Resilience4j. Micrometer, Prometheus registry và Resilience4j integration có tên khác nhau tùy version. Cần kiểm tra actual scrape output và tránh tạo duplicate instruments.

### Tính retry amplification

Một chỉ số dễ hiểu:

\[
\text{attemptsPerOperation} =
\frac{\text{outbound HTTP attempts}}{\text{logical operations}}
\]

Giá trị bình thường có thể gần 1. Khi tăng lên 2,5 cùng lúc goodput giảm, 503/429 và latency tăng, đó là dấu hiệu amplification. Tuy nhiên, nếu một logical operation fan-out 3 dependencies thì cần tính attempts theo **dependency/operation** tương ứng, không chia toàn bộ outbound attempts cho một counter business tổng.

PromQL minh họa với bộ metrics quy ước:

```promql
sum by (dependency, operation) (
  rate(outbound_http_attempts_total[5m])
)
/
sum by (dependency, operation) (
  rate(logical_operations_total[5m])
)
```

Query chỉ có ý nghĩa nếu một logical operation tương ứng với một call của dependency/operation label đó và counters bao phủ cùng cohort. Với asynchronous/pending operations, denominator terminal có thể đến muộn; đo riêng in-flight/age để tránh ratio méo.

### Alert signals cần kết hợp

```promql
sum by (dependency) (
  rate(outbound_retries_total[5m])
)
/
sum by (dependency) (
  rate(outbound_http_attempts_total[5m])
)
```

Đây là **retry share** theo định nghĩa metric cụ thể; nếu counter retry tăng đồng thời counter attempts cũng tính retry attempts, ratio khác với retries/initial requests. Ghi rõ denominator semantics trước khi dùng threshold.

Các alerts quan trọng:
- retry attempts/operation tăng vượt baseline trong khi goodput giảm;
- 429/503 tăng và provider quota remaining về 0;
- circuit OPEN kéo dài hoặc HALF_OPEN liên tục fail;
- rate limiter/bulkhead rejects tăng làm caller failures;
- pool pending và in-flight tăng, queue age vượt deadline;
- retry budget exhausted tăng nhanh;
- UNKNOWN write operations vượt SLA hoặc tuổi lớn;
- metrics exporter/telemetry mất dữ liệu (không coi no data là zero).

### Dashboard cần có

1. **Overview:** logical goodput, failed/deadline/unknown, p95/p99, request volume.
2. **Attempts:** initial vs retry attempts, retries per operation, status/transport causes.
3. **Admission:** provider quota, local rate limiter permits/rejections, bulkhead in-flight/rejections, queue.
4. **Circuit breaker:** state transitions, failure/slow call rate, OPEN duration, half-open probe results.
5. **Resources:** connection pool, threads/event loop, CPU, heap/direct memory, GC, network bytes.
6. **Business recovery:** UNKNOWN backlog/age, idempotency lookup, webhook reconciliation, manual review.

Metric labels không chứa raw URL, user ID, tenant ID, API key, idempotency key hoặc exception message. Dùng dependency/operation allowlists; IDs để điều tra nằm trong logs/traces có ACL và redaction.

## 16. Runbook xử lý incident: retry storm hoặc provider throttling

Khi alert firing, ưu tiên **giảm amplification và bảo vệ business correctness** trước khi cố làm provider “xanh” lại.

### Giai đoạn A — Xác minh và khoanh vùng

1. Xác nhận environment, dependency/provider account, region và operation bị ảnh hưởng.
2. So sánh logical operations/s với HTTP attempts/s; tính attempts per operation.
3. Xem 429, 503, 504, connect/read timeout và pool acquire timeout riêng.
4. Kiểm tra provider quota headers, Retry-After, account/merchant scope và provider status page nếu có.
5. Xem breaker state, limiter rejects, bulkhead saturation, pool pending và queue age.
6. Kiểm tra deployment/config changes, retry settings, DNS/TLS/token rotation, service mesh/gateway retries.
7. Xác định POST operations có outcome UNKNOWN và số lượng giao dịch cần reconciliation.

### Giai đoạn B — Mitigation theo mức độ

| Tình huống | Hành động trước | Tránh làm |
| --- | --- | --- |
| 429 theo account | Giảm rate đúng account, honor Retry-After, fair-share quota | Tăng retries hoặc giảm global quota mọi account |
| 503/slow calls diện rộng | Hạ concurrency/rate, circuit breaker, shed optional calls | Mở circuit cưỡng bức, xả backlog |
| Retry amplification | Tắt retry tầng trùng lặp, hạ max attempts/budget | Tăng attempts để “bù success rate” |
| Pool/executor saturation | Bounded admission, inspect stream/body cleanup | Tăng pool/threads vô hạn |
| TLS/DNS misconfiguration | Rollback config/cert/trust change, kiểm tra resolver | Disable certificate/hostname validation |
| 401/403 sau credential rotation | Khôi phục đúng scope/secret/audience | Retry liên tục hoặc dùng credential khác tenant |
| Payment write timeout | UNKNOWN + lookup/reconciliation bằng cùng key | Gửi POST mới với idempotency key mới |
| Optional dependency outage | Degrade theo contract/cache freshness | Giả lập success hoặc trả dữ liệu sai |

### Giai đoạn C — Phục hồi có kiểm soát

- Đợi provider signal và HALF_OPEN probes có bằng chứng.
- Giữ rate ceiling; ramp traffic từng bước, không mở hết queue cùng lúc.
- Đưa queued work về lại theo deadline/business priority; expire các jobs đã quá hạn.
- Không retry operations có outcome UNKNOWN bằng key mới; reconciliation trước.
- Quan sát logical goodput, p95/p99, 429/503, retry amplification, pool pending và breaker transitions.
- Khi hệ thống ổn định, đóng incident nhưng tiếp tục theo dõi backlog/late webhooks/duplicate effects.

### Giai đoạn D — Post-incident review

Ghi timeline (alert → acknowledge → mitigation → recovery), root cause, blast radius, customer impact, request amplification, provider quota, policy/config changes, false positives/negatives, và các actions có owner/deadline. Xác minh có tests cho retry budget exhaustion, breaker state, limiter distribution across replicas và UNKNOWN write reconciliation.

### Quyết định nhanh: có nên retry ngay không?

```text
Provider returned 429 + Retry-After 10s
Caller deadline remaining 2s
=> Do not retry synchronously; fail/defer according to API contract.

Provider returned 503
Read-only GET, deadline remaining 3s, retry budget available
=> One bounded retry with jitter; re-check limiter/circuit/bulkhead.

POST charge timed out after request body sent
=> Mark UNKNOWN, query provider with same operation/idempotency key.
   Do not create a new charge attempt with a new key.

Circuit OPEN
=> Fail fast or approved fallback; do not poll the breaker in a tight loop.
```

Một incident response tốt không chỉ phục hồi throughput; nó bảo đảm **không gây side effect trùng, không vượt quota và không làm mất công việc bền vững**.


## 17. Fault injection và game day: chứng minh các giới hạn có tác dụng

Resilience policy không được đánh giá chỉ bằng cách đọc YAML. Cần test rằng mỗi cơ chế thực sự chặn đúng traffic, giải phóng resources, ghi metrics đúng và không làm sai trạng thái nghiệp vụ.

### Ma trận test bắt buộc

| Fault/điều kiện | Điều cần chứng minh |
| --- | --- |
| Provider 429 với Retry-After delay-seconds | Client tôn trọng delay, không gửi trước thời điểm cho phép |
| Provider 429 với Retry-After HTTP-date | Parse date, clock handling, deadline policy |
| Header Retry-After malformed/overflow | Fallback policy an toàn, không chờ vô hạn |
| Provider 503 transient | Retry bounded, jitter, budget và circuit policy đúng |
| Provider 503 kéo dài | Circuit OPEN sau threshold, calls fail-fast |
| HALF_OPEN probe thành công | Chỉ một số probes được phép; traffic ramp-up có giới hạn |
| HALF_OPEN probe fail/slow | Breaker quay lại OPEN, không xả traffic |
| 401/403/TLS cert invalid | Không retry storm; security/config incident được ghi nhận |
| Bulkhead cap đạt | Calls vượt cap bị reject/degrade theo policy, permits được release |
| Local rate limiter hết token | Không có provider HTTP attempt; metrics local rejection tăng |
| N replicas cùng quota | Tổng rate không vượt provider ceiling đã phân bổ |
| Retry budget exhausted | Initial calls và retries được phân biệt; retry denied counter tăng |
| Deadline hết trong backoff | Không bắt đầu attempt tiếp theo |
| HTTP POST timeout sau provider commit | UNKNOWN; reconciliation/same key không duplicate effect |
| Circuit OPEN + fallback | Fallback chỉ trả dữ liệu được contract cho phép |
| Slow response giữ body stream | Permit/connection không release trước khi body cleanup |
| Client cancellation | Subscription/socket/stream cleanup, không leak permits |
| Provider hồi phục cùng retry backlog | Ramp-up, jitter, queue bounds ngăn recovery storm |

### JUnit/Resilience4j: breaker mở và fail fast

Ví dụ kiểm thử ở cấp Resilience4j, không phụ thuộc một network stack cụ thể:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;

import io.github.resilience4j.circuitbreaker.CallNotPermittedException;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;
import org.junit.jupiter.api.Test;

class PaymentCircuitBreakerTest {
    @Test
    void opensAfterConfiguredFailuresAndRejectsNextCall() {
        var config = CircuitBreakerConfig.custom()
                .slidingWindowSize(4)
                .minimumNumberOfCalls(4)
                .failureRateThreshold(50)
                .waitDurationInOpenState(Duration.ofSeconds(30))
                .permittedNumberOfCallsInHalfOpenState(1)
                .build();

        CircuitBreaker breaker =
                CircuitBreaker.of("payment-test", config);
        AtomicInteger calls = new AtomicInteger();

        for (int i = 0; i < 4; i++) {
            assertThrows(IllegalStateException.class,
                    () -> CircuitBreaker.decorateRunnable(breaker, () -> {
                        calls.incrementAndGet();
                        throw new IllegalStateException("simulated 503");
                    }).run());
        }

        assertEquals(CircuitBreaker.State.OPEN, breaker.getState());
        int before = calls.get();

        assertThrows(CallNotPermittedException.class,
                () -> CircuitBreaker.decorateRunnable(breaker, () -> {
                    calls.incrementAndGet();
                }).run());

        assertEquals(before, calls.get(),
                "OPEN breaker must reject without invoking provider");
    }
}
```

Đoạn test minh họa threshold count-based; xác nhận event timing và state transition với đúng version Resilience4j trong project. Với actual HTTP integration, MockWebServer có thể trả một chuỗi 503 rồi 200 để kiểm tra request count, status classification và response body cleanup.

### Test Retry-After và deadline

Dùng fake `Clock` và scheduler để kiểm thử deterministic:
- delay-seconds = 3;
- HTTP-date ở tương lai;
- HTTP-date quá khứ;
- malformed/negative/overflow;
- Retry-After lớn hơn remaining deadline;
- clock skew giả lập;
- nhiều clients không cùng retry đúng một instant nếu policy có jitter.

Không dùng `Thread.sleep(3000)` trong unit tests; dùng virtual time/fake scheduler để tránh tests chậm/flaky.

### Game day có kiểm soát

Trước khi chạy:
1. Chọn test provider/fake server và test namespace riêng.
2. Ghi quota/concurrency/duration cap, stop conditions và người quan sát.
3. Bắt đầu từ baseline, bật fault từng loại một.
4. Tăng tải theo các nấc đã phê duyệt; không gây tải không giới hạn.
5. Quan sát provider calls, retry amplification, breaker/limiter states, pool, queue và business outcomes.
6. Dừng ngay nếu resource, quota hoặc side effects vượt giới hạn.
7. Khôi phục cấu hình và xác minh queue/backlog/UNKNOWN được giải quyết.

Một game day đạt không chỉ vì breaker đã mở. Nó phải chứng minh caller nhận phản hồi có nghĩa, critical traffic được bảo vệ, optional traffic degrade đúng, không duplicate side effects và system hồi phục ổn định.

## 18. Case study: Checkout gặp 429 rồi 503 trên nhiều replicas

Một Order Gateway có 8 replicas gọi Payment Provider. Quota provider là 400 requests/s theo merchant account, burst tối đa 80 requests. Baseline Checkout tạo 250 logical authorizations/s, mỗi logical operation thường chỉ có một POST. Khi campaign bắt đầu, traffic tăng lên 350 operations/s. Một deploy mới vô tình bật retry ba attempts ở adapter, trong khi gateway đã retry hai attempts.

### 18.1. Điều xảy ra

- Mỗi logical call có thể tạo tới 2 × 3 = 6 attempts.
- Nếu 350 logical operations/s cùng gặp lỗi, upper bound có thể tới 2.100 attempts/s.
- Provider bắt đầu trả 429; gateway và adapter cùng retry.
- Retry-After 5 giây bị bỏ qua bởi generic retry interceptor.
- Connection pool active/pending tăng; p95 vượt business deadline.
- Một số POST timeout sau khi gửi body; outcome thanh toán chưa xác định.
- Provider chuyển sang 503 do quá tải và circuit breaker chưa được cấu hình.

### 18.2. Phản ứng incident

**Bước 1 — Dừng amplification.** Tắt một retry layer trùng lặp qua config/feature flag đã được phê duyệt; giữ một retry owner tại payment operation coordinator. Giới hạn max attempts, bật retry budget và honor Retry-After.

**Bước 2 — Giảm admission.** Điều chỉnh rate theo merchant account xuống dưới provider quota còn khả dụng, giữ headroom; giảm concurrency và shed optional calls. Không chia 400 req/s cho mỗi pod vì quota là **global theo merchant**.

**Bước 3 — Bật circuit policy.** Circuit breaker ghi nhận 503/slow calls; OPEN fail-fast. HALF_OPEN chỉ cho vài probes. Không force-close circuit để xả backlog.

**Bước 4 — Xử lý UNKNOWN.** Tìm tất cả POST operations timeout sau send; lookup theo idempotency key/merchant reference. Không phát charge mới với key khác. Những kết quả không thể tra cứu được chuyển manual review.

**Bước 5 — Phục hồi.** Khi provider ổn định, giảm dần retry backlog theo deadline/business priority. Theo dõi quota remaining, 429/503, goodput, attempts/operation, pool pending và UNKNOWN age.

### 18.3. Thiết kế sau incident

- Một retry owner; gateway/mesh retry chỉ bật cho methods/conditions đã review.
- Global merchant quota coordinator hoặc static partitioned budgets cho 8 replicas.
- Per-operation rate/concurrency caps, bounded queue, retry budget.
- Circuit breaker per critical operation/region, failure + slow-call thresholds.
- Stable idempotency key và immutable payment payload; reconciliation worker.
- Alert attempts/logical ratio, 429/503, breaker OPEN, limiter reject, unknown backlog.
- Load test với burst, 429 Retry-After, 503 và response timeout trước rollout.

### 18.4. Tính toán quota sau incident

Giả sử provider quota 400 req/s, giữ 20% headroom cho các flows khác:
- quota budget của Checkout: tối đa 320 attempts/s;
- 8 replicas, nếu chia đều static: 40 attempts/s mỗi replica;
- retry share giới hạn 5% của initial attempts (ví dụ budget policy), nên initial admission cần thấp hơn tổng ceiling để còn chỗ cho retries.

Không được hiểu 40 requests/s/pod là 40 logical operations/s nếu có retries/fan-out. Đo cả **initial attempts** và **retry attempts**. Nếu mỗi operation có 1,1 attempts trung bình, initial goodput rate cần thấp hơn attempt budget; capacity planning phải dùng worst-case/controlled retry budget, không chỉ mean.

## 19. Câu hỏi tự kiểm tra, checklist và tài liệu tham khảo

### 19.1. Câu hỏi tự kiểm tra

1. Retry storm là gì và vì sao latency tăng có thể làm request volume tăng thêm?
2. Ba tầng retry mỗi tầng 3 attempts có thể tạo bao nhiêu attempts cho một logical call?
3. Vì sao retry policy nên có một owner?
4. Retry khác timeout và circuit breaker ở điểm nào?
5. Rate limit khác concurrency limit ra sao?
6. Bulkhead bảo vệ loại tài nguyên nào?
7. Vì sao bounded queue quan trọng trong incident?
8. HTTP 429 và 503 khác nhau thế nào?
9. Retry-After có thể mang những định dạng nào?
10. Vì sao không được bỏ qua Retry-After nếu provider yêu cầu wait tối thiểu?
11. Vì sao retry cùng một thời điểm có thể tạo synchronized retry storm?
12. Full jitter có tác dụng gì?
13. Retry budget khác maxAttempts như thế nào?
14. Vì sao cần absolute deadline thay vì timeout reset mỗi attempt?
15. Timeout sau POST có thể tạo outcome nào?
16. Khi nào nên lookup/reconcile thay vì gửi lại POST?
17. Circuit breaker có những trạng thái nào?
18. HALF_OPEN có phải cho tất cả traffic đi qua không?
19. Minimum number of calls dùng để làm gì?
20. Vì sao local bulkhead rejection không nên được tính là provider failure?
21. Một breaker per tenant có rủi ro vận hành gì?
22. Tại sao circuit OPEN không giới hạn RPS khi CLOSED?
23. Vì sao retry attempt cũng phải đi qua rate limiter?
24. Nếu mỗi pod có 100 req/s limiter và có 10 pods, provider có thể nhận bao nhiêu?
25. Vì sao per-process token bucket không đảm bảo global provider quota?
26. Khi provider hồi phục, tại sao không xả toàn bộ backlog ngay?
27. Fallback có được trả payment success giả không?
28. Những metrics nào giúp thấy retry amplification?
29. Retry-After lớn hơn caller deadline thì xử lý ra sao?
30. Cần kiểm thử những gì trong game day?

**Gợi ý trả lời:** (1) Retry làm tăng tải đúng lúc dependency suy giảm. (2) 27. (3) Tránh nhân attempts giữa các layers. (4) Retry thử lại; timeout giới hạn thời gian; breaker fail-fast khi dependency lỗi. (5) Requests/second vs calls in-flight. (6) Threads/connections/streams/capacity. (7) Ngăn backlog vô hạn. (8) Quota vs unavailable. (9) Delay-seconds hoặc HTTP-date. (10) Có thể vi phạm quota và tăng outage. (11) Clients đồng bộ phát lại. (12) Phân tán thời điểm. (13) Per-call cap vs shared retry traffic. (14) Ngăn tổng operation kéo dài vô hạn. (15) UNKNOWN. (16) Khi remote effect có thể đã xảy ra. (17) CLOSED/OPEN/HALF_OPEN. (18) Không, chỉ một số probes. (19) Tránh mở breaker theo sample quá nhỏ. (20) Vì provider chưa được gọi. (21) State/cardinality explosion. (22) Chỉ chặn calls khi OPEN, không giới hạn tốc độ lúc CLOSED. (23) Retry cũng là traffic. (24) 1.000 req/s. (25) Mỗi process có budget riêng. (26) Recovery storm. (27) Không. (28) Attempts/operation, retry rate, logical goodput, 429/503. (29) Không retry đồng bộ; fail/defer theo contract. (30) Retry-After, 503, slow call, breaker, rate limit, budget, cancellation, UNKNOWN/idempotency, recovery.

### 19.2. Checklist triển khai

- [ ] Có một retry owner; ghi rõ max attempts và tổng deadline.
- [ ] Chỉ retry lỗi transient được allowlist và operation có semantics an toàn.
- [ ] Với POST/write, dùng stable idempotency key, immutable payload và provider dedup contract.
- [ ] Timeout sau write được ghi UNKNOWN; có lookup/reconciliation và manual review.
- [ ] Exponential backoff có cap và jitter; tôn trọng Retry-After theo RFC/provider contract.
- [ ] Có per-operation attempt cap, shared retry budget và deadline propagation.
- [ ] Rate limiter theo provider/account/operation quota scope, không chỉ per-process nếu quota global.
- [ ] Có concurrency bulkhead, bounded queue/admission timeout và load shedding policy.
- [ ] Circuit breaker có failure/slow thresholds, minimum calls, sliding window, open wait và half-open probes.
- [ ] Loại local admission errors, expected 4xx, caller cancellation và schema bugs khỏi provider failure metrics theo policy.
- [ ] Retry attempts đi qua limiter/circuit/bulkhead; permit release sau body completion/cancel cleanup.
- [ ] Fallback không giả lập payment/auth success; optional fallback có freshness/contract rõ.
- [ ] Có metrics retries, attempts/logical operations, breaker state, limiter/bulkhead rejects, pool pending và UNKNOWN age.
- [ ] Alert theo retry amplification, provider 429/503, breaker OPEN, queue/pool saturation và business impact.
- [ ] Có runbook 429/503/outage, mitigation và recovery ramp-up.
- [ ] Test 429 Retry-After seconds/date/malformed, 503, TLS/auth permanent errors, deadline, retry budget exhausted.
- [ ] Test breaker CLOSED→OPEN→HALF_OPEN→CLOSED/OPEN và local rejection không làm breaker mở sai.
- [ ] Test multi-replica global quota, fairness, burst, slow provider và recovery backlog.
- [ ] Fault injection chỉ dùng fake/sandbox/test namespace được phê duyệt; có abort conditions.
- [ ] Post-incident review ghi rõ root cause, amplification factor, customer impact và corrective actions.

### 19.3. Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — 429, 503, Retry-After, method semantics và status codes.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585) — định nghĩa 429 Too Many Requests.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) — cache semantics khi thiết kế fallback đọc.
- [Resilience4j — CircuitBreaker](https://resilience4j.readme.io/docs/circuitbreaker) — state machine, sliding window, failure/slow call rates.
- [Resilience4j — Retry](https://resilience4j.readme.io/docs/retry) — max attempts, wait duration và retry predicates.
- [Resilience4j — RateLimiter](https://resilience4j.readme.io/docs/ratelimiter) — refresh period, permissions và timeout.
- [Resilience4j — Bulkhead](https://resilience4j.readme.io/docs/bulkhead) — semaphore/thread-pool bulkheads.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — reactive HTTP pipeline, status handling và cancellation.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — RestClient and synchronous HTTP adapters.
- [Reactor — Retry API](https://projectreactor.io/docs/core/release/api/reactor/util/retry/Retry.html) — retryWhen, backoff và jitter.
- [Google SRE Book — Addressing Cascading Failures](https://sre.google/sre-book/addressing-cascading-failures/) — overload, retries, backpressure và cascading failures.
- [Google SRE Book — Handling Overload](https://sre.google/sre-book/handling-overload/) — admission control, load shedding và capacity.
- [Google SRE Workbook — Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/) — SLO-driven alerts và error budget.
- [AWS Builders' Library — Timeouts, retries, and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/) — thiết kế retries/backoff/jitter và timeout.
- [Microsoft Azure Architecture Center — Throttling pattern](https://learn.microsoft.com/azure/architecture/patterns/throttling) — quota/rate limiting.
- [Microsoft Azure Architecture Center — Bulkhead pattern](https://learn.microsoft.com/azure/architecture/patterns/bulkhead) — cô lập resource pools.
- [Martin Fowler — CircuitBreaker](https://martinfowler.com/bliki/CircuitBreaker.html) — circuit breaker pattern.
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/) — latency distributions and alert metrics.
- [OkHttp — MockWebServer](https://square.github.io/okhttp/#mockwebserver) — controlled HTTP failures and fault injection.
