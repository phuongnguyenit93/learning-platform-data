# Kiểm tra HTTP adapter với giả lập timeout, retry và response lỗi

> **Chương:** Thực hành tổng hợp  
> **Module:** VALIDATION_TESTING_SCOPE_INTEGRATION_TEST  
> **Định hướng:** Học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

## Mục tiêu và sản phẩm sau bài học

Sau khi thực hành, người học có thể:

1. Thiết kế một **HTTP outbound adapter** theo ports-and-adapters: code nghiệp vụ phụ thuộc vào cổng trừu tượng, còn RestClient/WebClient phụ thuộc HTTP provider.
2. Dựng một HTTP server giả lập **thực sự lắng nghe TCP** bằng MockWebServer hoặc WireMock, không chỉ mock phương thức Java trả DTO giả.
3. Xác minh **HTTP method, path, query parameters, headers, JSON response và error body** theo hợp đồng; phân biệt chi tiết bảo đảm và chi tiết implementation.
4. Mô phỏng **connect timeout, read/response timeout, disconnect, 429, 500/502/503/504, 400/401/403/404/422, malformed JSON** và quan sát chính xác cách adapter phân loại.
5. Thực thi một retry policy có **max attempts, delay/backoff, Retry-After, tổng deadline, giới hạn tài nguyên và error classification**, không retry mọi lỗi.
6. Phân biệt **request an toàn để retry** với mutation đã commit nhưng mất response; bảo vệ lệnh POST bằng **idempotency key** hoặc cơ chế reconciliation.
7. Dùng **JUnit Jupiter, MockWebServer, Spring RestClient, Spring TestContext, PostgreSQL Testcontainers** để kiểm tra response HTTP, database transaction, side effect và fixture isolation.
8. Thu báo cáo có ích cho CI: requestId, attempt count, duration, mapped ports, root error, trạng thái committed/inconclusive, không log credentials.
9. Nhận diện những giới hạn: mock HTTP server không chứng minh remote provider thật tương thích 100%, MockMvc không chứng minh TLS/TCP inbound, và test một retry sequence không chứng minh mọi interleaving phân tán.

**Sản phẩm thực hành:** một bộ test deterministic kiểm tra adapter báo giá vận chuyển qua HTTP, bao phủ đường thành công, response lỗi, retry, timeout và nhánh không ghi reservation khi downstream thất bại; có checklist triển khai trong CI.

## 1. Vì sao HTTP adapter là trọng điểm của integration testing?

Một unit test:

~~~java
when(shippingClient.quote("SKU-42", 2))
    .thenReturn(new ShippingQuote("q-1", 2500, "USD"));
~~~

chỉ chứng minh service sử dụng kết quả mock theo cách đã lập trình. Nó **không** chứng minh:

- Adapter thực sự gửi HTTP **GET** đúng URI, encode query parameters đúng hoặc gắn tenant/correlation headers.
- JSON thực tế được deserialise thành DTO đúng kiểu và đơn vị tiền tệ.
- HTTP 429/503 được phân loại và retry theo chính sách.
- Lỗi TLS/DNS/connect/read timeout được ánh xạ phù hợp.
- Timeout sau khi provider thực hiện side effect có bị retry thành thao tác trùng không.
- Controller có trả đúng API error và PostgreSQL có **không commit dữ liệu nửa chừng** khi báo giá thất bại không.

Integration test cần giữ **adapter thật + HTTP client thật + codec thật + TCP server thật**; chỉ **thay hệ thống HTTP phụ thuộc bên ngoài bằng server mô phỏng có kịch bản rõ**.

### 1.1. Hệ thống ví dụ

~~~mermaid
flowchart LR
    C[API client] --> API[ReservationController]
    API --> S[ReservationService]
    S --> P[ShippingQuotePort]
    P --> A[ShippingQuoteHttpAdapter]
    A --> H[RestClient / HTTP stack]
    H -->|TCP GET| M[MockWebServer]
    S --> TX[Spring transaction]
    TX --> DB[(PostgreSQL Testcontainers)]
    M -->|200 / 429 / 503 / timeout| H
    API --> O[HTTP receipt or error]
~~~

Trong production, M được thay bằng dịch vụ báo giá vận chuyển của nhà cung cấp. Trong integration tests, MockWebServer ghi nhận request và phát response/script lỗi tại cùng HTTP boundary. **Không** dùng mạng hoặc credentials production để giả lập lỗi.

### 1.2. Contract tối thiểu của provider

Request:

~~~http
GET /v1/quotes?sku=SKU-42&quantity=2 HTTP/1.1
Accept: application/json
X-Tenant-Id: tenant-it-123
X-Correlation-Id: 8db297f2-57fa-4f53-a80e-b12c6163e651
~~~

Response thành công:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "quoteId": "quote-001",
  "shippingMinorUnits": 2500,
  "currency": "USD"
}
~~~

Trong ví dụ này USD có đơn vị nhỏ nhất là cent; **shippingMinorUnits** tránh tính tiền bằng double và phân biệt rõ đơn vị. Hợp đồng của ứng dụng có thể sử dụng VND/tiền nguyên hoặc Money object khác, nhưng test phải biết chính xác giá trị và currency.

Response giới hạn tốc độ:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 2
Content-Type: application/json

{"code":"RATE_LIMITED"}
~~~

Response provider tạm thời không khả dụng:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 1
Content-Type: application/json

{"code":"UPSTREAM_UNAVAILABLE"}
~~~

Response không tồn tại báo giá:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/json

{"code":"QUOTE_NOT_FOUND"}
~~~

**Lưu ý hợp đồng:** Mã lỗi và Retry-After trong ví dụ là giả định của nhà cung cấp. Hệ thống thật phải đọc tài liệu provider và xác định rõ semantics, auth, versioning, rate limits, idempotency.

## 2. Định nghĩa đúng ranh giới của bài thực hành

| Thành phần | Dùng thật hay giả? | Bằng chứng thu được |
|---|---|---|
| ShippingQuoteHttpAdapter | **Thật** | Build URI, headers, timeout, mapping, retries |
| Spring RestClient | **Thật** | HTTP request/response, serialization/deserialization |
| MockWebServer | **Server giả, TCP thật** | Method/path/query/header/response status/delay |
| ReservationService | **Thật** trong full integration suite | Service orchestration và transaction |
| PostgreSQLContainer | **PostgreSQL thật trong Docker** | SQL, constraints, commit/rollback |
| Spring TestContext | **Thật** | Bean wiring, injected HTTP base URL, datasource |
| Shipping provider production | **Không gọi** | Không thể kết luận live provider luôn đúng |
| Production DNS/CDN/TLS/load balancer | **Không mặc định kiểm tra** | Cần môi trường contract/sandbox/TLS riêng |

**Phân biệt integration test với fake:** Fake server là **thay một process bên ngoài**, không thay RestClient/adapter bằng Mockito. Tương tác HTTP vẫn đi qua socket, status code, headers và codec.

### 2.1. Ba cấp độ test bổ sung nhau

1. **Unit test retry policy:** truyền lỗi giả, clock/sleeper giả và assert decisions/backoff mà không phải khởi động TCP.
2. **HTTP adapter integration:** khởi động MockWebServer, dùng RestClient thật, kiểm tra wire requests và responses sau retry.
3. **Application integration:** Spring TestContext + PostgreSQL Testcontainers + HTTP stub, kiểm tra API error và database state khi downstream thất bại.

Thêm contract test với **provider sandbox** nếu cần xác minh response schema/cert/semantics của provider thật. Không ghép mọi scenario vào một test khổng lồ rồi khi FAIL không biết lỗi nằm ở đâu.

## 3. Ma trận lỗi HTTP và hành vi mong đợi

### 3.1. Quyết định theo loại lỗi, không catch toàn bộ Exception

| Quan sát từ adapter | Ví dụ | Retry GET quote? | Kết quả hướng tới |
|---|---|---|---|
| **200 + valid JSON** | Quote ID + amount + currency | Không | Trả ShippingQuote |
| **200 + invalid body** | Thiếu amount, currency sai | Không mặc định | DependencyProtocolException |
| **204 No Content** | Không có DTO theo contract | Không | Protocol error |
| **400 Bad Request** | SKU/quantity không hợp lệ | Không | UpstreamRejectedRequest |
| **401 Unauthorized** | Invalid API credential | Không | DependencyAuthenticationFailure |
| **403 Forbidden** | Access denied | Không | DependencyAuthorizationFailure |
| **404 Not Found** | Quote không có | Không mặc định | ShippingQuoteNotFound |
| **409 Conflict** | Conflict theo provider | Theo contract | Conflict typed; không mặc định retry |
| **422 Unprocessable Entity** | Validation failed | Không | UpstreamRejectedRequest |
| **429 Too Many Requests** | Rate limited | Có, nếu bounded | Retry-After/backoff rồi typed unavailable |
| **500 Internal Server Error** | Provider bug | Theo policy riêng | Không tự động retry vô hạn |
| **502 Bad Gateway** | Proxy/gateway transient | Có, nếu bounded | Retry rồi success/unavailable |
| **503 Service Unavailable** | Overload/maintenance | Có, nếu bounded | Retry rồi success/unavailable |
| **504 Gateway Timeout** | Downstream gateway timeout | Có, nếu GET an toàn | Retry rồi success/unavailable |
| **Connect timeout** | Không thiết lập TCP kịp | Có, nếu policy | Transport timeout |
| **Read/response timeout** | TCP có, server không phản hồi | Có với GET an toàn | Unknown response, bounded retry |
| **TLS auth/certificate** | CA/hostname không hợp lệ | **Không** | Configuration/security failure |
| **DNS permanent invalid** | Domain sai | Thường không | Configuration/network failure |
| **Client timeout after POST commit** | Payment đã charge | **Không retry mù** | Reconcile theo key |

Không có luật bắt buộc mọi 500 phải retry. Một số provider gửi 500 cho lỗi vĩnh viễn; policy phải dựa vào contract và quan sát thực tế. Bài thực hành sẽ chỉ retry **429, 502, 503, 504 và transport I/O được cho phép**, còn 500 được phân loại là lỗi provider không tự retry.

### 3.2. “Timeout” gồm nhiều giai đoạn khác nhau

~~~mermaid
sequenceDiagram
    participant A as HTTP Adapter
    participant N as Network/Proxy
    participant P as Provider
    A->>N: DNS/TCP/TLS connect
    Note over A,N: Connect timeout xảy ra ở giai đoạn này
    N->>P: Send request
    Note over A,P: Request may already reach provider
    P->>P: Calculate quote / side effect
    P-->>N: Response headers/body
    N-->>A: Response bytes
    Note over A,P: Read timeout nếu response đến quá muộn
~~~

- **Connection timeout:** TCP endpoint không hoàn thành kết nối trong budget; với TLS còn handshake timeout ở tầng phù hợp.
- **Read/response timeout:** kết nối có thể đã thiết lập và request có thể đã được xử lý; không thể suy ra provider chưa làm gì.
- **Write/request-body timeout:** gửi dữ liệu lên chậm hoặc connection reset; một phần body có thể đã đến provider.
- **Overall deadline:** giới hạn tổng thời gian cho mọi lần thử và backoff; không được nhầm với riêng per-attempt timeout.

Một response **HTTP 504** là thông điệp từ server/gateway, khác một **IOException** timeout ở HTTP client. Test nên phân biệt vì logging, retry và cách reconcile có thể khác nhau.

### 3.3. Response status khác exception

RestClient thường chuyển 4xx/5xx từ retrieve() thành **RestClientResponseException** với status/headers/body. Các lỗi mạng đi qua **ResourceAccessException** hoặc exception transport tùy request factory. Trường hợp JSON response hợp lệ HTTP nhưng schema sai là **protocol/decoding error**, không tự động cùng nhóm với 503.

Thiết kế adapter giữ các nhóm riêng để controller hoặc orchestration không catch Exception rồi trả **404 hoặc 409** cho cả lỗi kết nối database/provider.

## 4. Kịch bản kiểm thử tổng hợp và tiêu chí chấp nhận

| ID | Given (stub) | When | Then adapter / business |
|---|---|---|---|
| S01 | 200 valid quote | GET once | DTO đúng; một HTTP request |
| S02 | 503 rồi 200 | GET quote | Hai provider responses; retry đúng budget |
| S03 | 429 Retry-After: 2 rồi 200 | GET quote | Respect delay cap, không ngủ thật trong unit test |
| S04 | 503 liên tiếp | GET quote | Sau maxAttempts lỗi typed; không thử vô hạn |
| S05 | 404 | GET quote | Typed not-found; không retry |
| S06 | 401/403 | GET quote | Fail fast, không log Authorization |
| S07 | 400/422 | GET quote | Typed invalid request; không retry |
| S08 | 500 | GET quote | Theo policy bài này: fail fast |
| S09 | 200 JSON thiếu/sai field | GET quote | Protocol failure, không thành công giả |
| S10 | Kết nối bị cắt | GET quote | Lỗi transport typed; bounded retry nếu cho phép |
| S11 | Server không trả response kịp | GET quote | Read timeout; không treo suite |
| S12 | 429 Retry-After HTTP-date | GET quote | Delay tính theo Clock được inject |
| S13 | Query chứa ký tự đặc biệt | GET quote | Giá trị query decode đúng, không nối URL thủ công |
| S14 | Adapter bất khả dụng | POST reservation | Không ghi reservation/stock/outbox nửa chừng |
| S15 | Retry cùng idempotency key | POST mutation khác | Không double charge/booking khi response mất |
| S16 | N requests đồng thời | Provider overload | Retry budget không tạo retry storm/bulkhead leak |

**Tiêu chí đạt:** Mỗi scenario xác định rõ **request ngoài mạng**, kết quả trả về hoặc exception typed, số attempts theo policy, tổng thời gian bounded và side effect trong DB nếu orchestration có transaction.

## 5. Chuẩn bị dự án: dependency, phiên bản và cấu trúc test

### 5.1. Thành phần cần thiết

Ví dụ sử dụng Java 17 trở lên và Spring Boot 3.x với Spring Framework 6.1+ có RestClient. Cấu trúc thư viện:

| Mục đích | Thành phần | Lưu ý |
|---|---|---|
| HTTP client outbound | spring-web / RestClient | Dùng implementation thật |
| Spring dependency injection | spring-boot-starter | Dành cho app integration tests |
| JUnit/AssertJ/Mockito | spring-boot-starter-test | Mockito chỉ dùng ở unit/layer thích hợp |
| TCP fake HTTP server | okhttp3.mockwebserver.MockWebServer | Version phù hợp OkHttp/Okio |
| DB Testcontainers | Testcontainers PostgreSQL + JUnit Jupiter | Cần Docker daemon truy cập được |
| SQL/transaction | spring-jdbc + PostgreSQL driver | Dùng PostgreSQL thật |
| HTTP inbound test | spring-boot-starter-web + spring-test | MockMvc hoặc RANDOM_PORT |
| Async waiting | Awaitility khi cần | Polling có deadline, không sleep cố định |
| Metrics | Micrometer nếu dự án có | Không buộc mọi adapter test đo metrics |

Ví dụ cấu hình Gradle Kotlin DSL cho dự án đã dùng Spring Boot dependency management:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-jdbc")
    runtimeOnly("org.postgresql:postgresql")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("com.squareup.okhttp3:mockwebserver")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
    testImplementation("org.awaitility:awaitility")
}
~~~

**Quan trọng:** Gradle không tự biết version nếu project/BOM/version catalog chưa quản lý dependency đó. MockWebServer, OkHttp và Okio phải có version tương thích; Testcontainers modules phải đi qua BOM hoặc version matching. Một số major version của Testcontainers thay tên artifact/package; khóa phiên bản theo project, không ghép các ví dụ của hai major versions bất kỳ.

### 5.2. Cấu trúc code và bài test đề xuất

~~~text
src/main/java/example/shipping/
  ShippingQuotePort.java
  ShippingQuote.java
  QuoteFailure.java
  QuoteHttpAdapter.java
  QuoteHttpConfiguration.java
  ReservationService.java

src/test/java/example/shipping/
  QuoteHttpAdapterIT.java
  QuoteRetryPolicyTest.java
  QuoteHttpAdapterSpringIT.java
  ReservationWithQuoteIT.java

src/main/resources/db/migration/
  V1__reservation.sql

src/test/resources/
  application-test.yml
~~~

Đây là bản thiết kế để học viên triển khai; ví dụ code trong bài được chia thành các khối có liên hệ với nhau. Thay package, dependency versions, security configuration và HTTP contract theo ứng dụng thực tế trước khi chạy.

### 5.3. Test nào cần Docker?

- Các bài **QuoteHttpAdapterIT** dùng MockWebServer lắng nghe TCP trong JVM có thể chạy **không cần Docker**.
- Các bài **ReservationWithQuoteIT** cần PostgreSQLContainer và Spring TestContext nên **cần Docker/Testcontainers runtime**.
- Nếu provider stub chạy trong GenericContainer thay vì trong JVM, cả adapter-only suite có thể cần Docker.

Tách hai nhóm giúp xác định lỗi do **HTTP adapter** hay **database/container/Spring wiring**. Một sự cố Docker image pull không phải là bằng chứng adapter retry sai.

## 6. Ports-and-adapters: dữ liệu domain và lớp lỗi ổn định

### 6.1. Port không phụ thuộc HTTP status code

~~~java
package example.shipping;

public interface ShippingQuotePort {
    ShippingQuote quote(
        String tenantId,
        String sku,
        int quantity,
        String correlationId
    );
}
~~~

Domain value:

~~~java
package example.shipping;

public record ShippingQuote(
    String quoteId,
    long shippingMinorUnits,
    String currency
) {}
~~~

Những lời gọi nghiệp vụ không cần biết implementation dùng RestClient, WebClient hay gRPC. Adapter có trách nhiệm chuyển lỗi transport/provider thành lỗi typed có ý nghĩa. **Không** lộ response body thô chứa secrets cho controller.

### 6.2. Hệ lỗi typed cho application xử lý

~~~java
package example.shipping;

public final class QuoteFailure extends RuntimeException {

    public enum Kind {
        NOT_FOUND,
        INVALID_REQUEST,
        AUTHENTICATION,
        AUTHORIZATION,
        UPSTREAM_UNAVAILABLE,
        TRANSPORT,
        PROTOCOL,
        INTERRUPTED
    }

    private final Kind kind;
    private final Integer upstreamStatus;

    public QuoteFailure(
            Kind kind,
            Integer upstreamStatus,
            String message,
            Throwable cause) {
        super(message, cause);
        this.kind = kind;
        this.upstreamStatus = upstreamStatus;
    }

    public Kind kind() { return kind; }
    public Integer upstreamStatus() { return upstreamStatus; }
}
~~~

**Kind là phân loại cho ứng dụng**, không phải tên exception HTTP client. Một provider 401 không có nghĩa user của API cần đăng nhập lại; nó thường chỉ rằng **credentials của service gọi provider sai**. Controller nên trả response/alert theo security policy của hệ thống, không forward nguyên văn token hoặc provider body.

### 6.3. DTO wire và validation

~~~java
package example.shipping;

public record QuoteWireResponse(
    String quoteId,
    Long shippingMinorUnits,
    String currency
) {}
~~~

Khác với domain:

- Sử dụng **Long** nullable trong wire DTO để phát hiện missing field.
- Domain **long** chỉ được tạo sau khi xác nhận không null và không âm.
- quoteId không được rỗng.
- currency phải nằm trong allowlist/đúng contract; ở ví dụ chỉ chấp nhận **USD**.
- Không lấy giá trị mặc định 0 cho amount thiếu rồi coi thành công.

Mã kiểm tra:

~~~java
private ShippingQuote validate(QuoteWireResponse body) {
    if (body == null
            || body.quoteId() == null
            || body.quoteId().isBlank()
            || body.shippingMinorUnits() == null
            || body.shippingMinorUnits() < 0
            || !"USD".equals(body.currency())) {
        throw new QuoteFailure(
            QuoteFailure.Kind.PROTOCOL,
            null,
            "Quote response violates provider contract",
            null
        );
    }
    return new ShippingQuote(
        body.quoteId(),
        body.shippingMinorUnits(),
        body.currency()
    );
}
~~~

Nếu provider hỗ trợ nhiều currencies, thay điều kiện hardcoded bằng **business currency policy** tương ứng. Quan trọng là test kiểm tra **kiểu, giá trị và mối quan hệ** với request, không chỉ JSON parse thành công.

## 7. Thiết kế retry policy trước khi viết vòng lặp

### 7.1. Những thông số bắt buộc

~~~text
maxAttempts = 3
connectTimeout = 300 ms
readTimeout = 700 ms
initialBackoff = 50 ms
maxBackoff = 500 ms
maxElapsedBudget = 5 s
retryable statuses = 429, 502, 503, 504
retryable transport = selected transient I/O for safe GET
non-retryable = 400, 401, 403, 404, 422, 500, protocol decoding
~~~

Những con số là **cấu hình minh họa**, không phải timeout/SLO tối ưu cho mọi hệ thống. Hãy xác định từ provider contract, latency distribution và deadline của API caller. **maxAttempts là số lần gửi tối đa, bao gồm lần đầu**, không phải số lần retry sau lần đầu.

### 7.2. Retry budget và tổng thời gian

Nếu cả ba attempts mất:

~~~text
Attempt 1: up to 700 ms response timeout (+ connect budget)
Wait 1: 50 ms
Attempt 2: up to 700 ms
Wait 2: 100 ms
Attempt 3: up to 700 ms
~~~

Tổng thời gian có thể lớn hơn tổng các backoff, và còn DNS/TCP/TLS, queuing, parsing. **Đặt maxAttempts không tự bảo đảm tổng deadline**. Cần per-request/attempt timeouts, kiểm tra thời gian còn lại trước retry, và nếu cần **hard end-to-end deadline** phải có cơ chế cancel/timeout bao phủ cả hoạt động HTTP.

Với synchronous RestClient, một overall deadline đúng nghĩa có thể đòi request timeout end-to-end từ underlying client hoặc deadline ở tầng caller; không giả định rằng tự so System.nanoTime trước lần retry là đủ để interrupt một read đã bị treo.

### 7.3. Exponential backoff có jitter

Backoff cơ bản:

\[
d_n = \min(d_{\max}, d_0 \times 2^{n-1})
\]

trong đó \(n=1\) là khoảng đợi **sau lần gọi đầu tiên bị lỗi**. Với d0=50 ms và cap=500 ms: 50, 100, 200, 400, 500, ...

Jitter tránh hàng nghìn clients retry đồng loạt. Ví dụ **full jitter** chọn ngẫu nhiên trong [0, d_n]. Trong unit tests, inject random seed/strategy để assert có ý nghĩa; không assert một độ trễ wall-clock ngẫu nhiên chính xác đến từng mili giây trên CI.

### 7.4. Retry-After có ưu tiên khi server yêu cầu chờ lâu hơn

HTTP Retry-After có thể là:

~~~http
Retry-After: 2
~~~

hoặc một HTTP-date theo RFC:

~~~http
Retry-After: Sat, 12 Dec 2026 08:00:00 GMT
~~~

**Không giảm Retry-After: 120 xuống 1 giây để retry sớm chỉ vì maxBackoff=1s.** Nếu server yêu cầu đợi 120s nhưng caller deadline còn 4s, trả lỗi typed/bỏ lần retry đó; tránh spam provider vi phạm rate-limit policy. MaxBackoff giới hạn **client-generated backoff**, không phải giấy phép bỏ qua thời gian server yêu cầu.

### 7.5. Retry được phép khi operation có semantic an toàn

GET quote thường được thiết kế **safe/idempotent**, nên retry có thể hợp lý. Nhưng:

- Một số provider thu phí mỗi request quote; cần đọc contract, rate limit/cost.
- POST charge/payment/cancel có side effect: timeout sau commit không được retry bằng requestId mới.
- PUT/PATCH/DELETE không phải mọi cách dùng đều an toàn trong mọi backend; HTTP method alone không thay thế idempotency guarantees của provider.
- Cùng idempotency key nhưng **payload khác** phải là conflict, không coi là replay hợp lệ.

Retry policy phải gắn với **operation semantics và business deadline**, không phải blanket retry mọi HTTP call.

### 7.6. Hai giới hạn để tránh retry storm

Một client có maxAttempts=3 chưa đủ khi 10.000 requests đồng thời:

~~~text
10,000 initial requests
10,000 second attempts
10,000 third attempts
= up to 30,000 outbound attempts
~~~

Kết hợp concurrency limit/bulkhead, circuit breaker, retry budget toàn service, rate-limit handling, jitter và timeout. Đặt retry đúng tầng; tránh một HTTP adapter retry 3 lần nhưng service caller cũng retry 3 lần và API gateway retry 3 lần, tạo **27 requests**.

## 8. Cấu hình RestClient với timeout có chủ đích

### 8.1. Spring configuration mẫu

~~~java
package example.shipping;

import java.net.http.HttpClient;
import java.time.Clock;
import java.time.Duration;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration
public class QuoteHttpConfiguration {

    @Bean("shippingQuoteRestClient")
    RestClient shippingQuoteRestClient(Environment env) {
        String baseUrl = env.getRequiredProperty(
            "shipping.quote.base-url"
        );

        HttpClient jdkClient = HttpClient.newBuilder()
            .connectTimeout(Duration.ofMillis(300))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        JdkClientHttpRequestFactory factory =
            new JdkClientHttpRequestFactory(jdkClient);
        factory.setReadTimeout(Duration.ofMillis(700));

        return RestClient.builder()
            .baseUrl(baseUrl)
            .requestFactory(factory)
            .build();
    }

    @Bean
    ShippingQuotePort shippingQuotePort(
            @Qualifier("shippingQuoteRestClient")
                RestClient client) {

        QuoteRetrySettings policy = new QuoteRetrySettings(
            3,
            Duration.ofMillis(50),
            Duration.ofMillis(500),
            Duration.ofSeconds(5)
        );

        return new QuoteHttpAdapter(
            client, policy,
            delay -> Thread.sleep(delay.toMillis()),
            Clock.systemUTC(),
            System::nanoTime
        );
    }
}
~~~

Đây là cấu hình cho **Spring Framework hỗ trợ JdkClientHttpRequestFactory.setReadTimeout(Duration)**. Với Spring/HTTP client khác, API có thể khác; kiểm tra phiên bản của project. Read timeout cùng connect timeout giúp chặn nhiều dạng chờ vô hạn, nhưng **không tự tạo một global end-to-end deadline cho mọi operation trong quy trình**.

Không cấu hình global RestClient dùng chung với timeout cho mọi dependency: provider khác nhau có thể có latency/security policy riêng. Dùng named bean/typed configuration theo adapter.

### 8.2. Vì sao không dùng một time budget cho mọi request?

Shipping quote có thể cần đáp ứng nhanh để API giữ hàng trong một vài giây. Nhưng file upload 100 MB hoặc batch export có budget khác. Một configuration:

~~~yaml
shipping:
  quote:
    base-url: "http://localhost:9999"
    connect-timeout: 300ms
    response-timeout: 700ms
    retry:
      max-attempts: 3
      base-delay: 50ms
      max-delay: 500ms
      budget: 5s
~~~

chỉ là **mẫu property names**; snippet Java phía trên hardcode settings để dễ học và chưa bind tất cả fields. Khi triển khai thực, dùng @ConfigurationProperties có validation, profile/test overrides và safe defaults. Không để production base URL làm default cho integration tests: tests phải **tiêm URL của MockWebServer**.

### 8.3. Một lỗi cấu hình dễ gây timeout bí ẩn

JVM chạy trong Docker job container, HTTP stub chạy trong **container khác**, nhưng adapter được cấu hình:

~~~text
shipping.quote.base-url=http://localhost:8080
~~~

Localhost trong JVM không nhất thiết là stub container. Với MockWebServer chạy cùng JVM, URL trả về từ server là endpoint đúng cho JVM. Nếu ứng dụng Spring chạy trong container riêng, cần dùng **network alias/internal port** hoặc host gateway phù hợp.

## 9. Implementation: retry adapter có thể kiểm thử

### 9.1. Các abstraction nhỏ cho thời gian chờ

~~~java
package example.shipping;

import java.time.Duration;

public record QuoteRetrySettings(
    int maxAttempts,
    Duration initialBackoff,
    Duration maxBackoff,
    Duration maxElapsed
) {
    public QuoteRetrySettings {
        if (maxAttempts < 1
                || initialBackoff.isNegative()
                || initialBackoff.isZero()
                || maxBackoff.compareTo(initialBackoff) < 0
                || maxElapsed.isNegative()
                || maxElapsed.isZero()) {
            throw new IllegalArgumentException(
                "Invalid quote retry configuration"
            );
        }
    }
}
~~~

~~~java
package example.shipping;

import java.time.Duration;

@FunctionalInterface
public interface RetrySleeper {
    void pause(Duration duration) throws InterruptedException;
}

@FunctionalInterface
public interface MonotonicTicker {
    long nanoTime();
}
~~~

RetrySleeper có thể là **Thread.sleep** trong production và một recording fake trong unit tests. MonotonicTicker dùng tính elapsed time, **không** dùng Clock wall time cho duration; Clock dùng parse HTTP-date Retry-After. Tách hai nguồn thời gian vì wall time có thể bị NTP điều chỉnh.

### 9.2. Adapter gửi HTTP qua RestClient thật

~~~java
package example.shipping;

import java.net.UnknownHostException;
import java.util.Map;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import javax.net.ssl.SSLException;

import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestClientResponseException;

import example.shipping.QuoteFailure.Kind;

public final class QuoteHttpAdapter implements ShippingQuotePort {

    private final RestClient client;
    private final QuoteRetrySettings settings;
    private final RetrySleeper sleeper;
    private final Clock clock;
    private final MonotonicTicker ticker;

    public QuoteHttpAdapter(
            RestClient client,
            QuoteRetrySettings settings,
            RetrySleeper sleeper,
            Clock clock,
            MonotonicTicker ticker) {
        this.client = client;
        this.settings = settings;
        this.sleeper = sleeper;
        this.clock = clock;
        this.ticker = ticker;
    }

    @Override
    public ShippingQuote quote(
            String tenantId,
            String sku,
            int quantity,
            String correlationId) {

        requireValidInput(tenantId, sku, quantity, correlationId);
        long started = ticker.nanoTime();

        for (int attempt = 1;
             attempt <= settings.maxAttempts();
             attempt++) {
            try {
                ResponseEntity<QuoteWireResponse> entity =
                    client.get()
                        .uri(builder -> builder
                            .path("/v1/quotes")
                            .queryParam("sku", "{sku}")
                            .queryParam("quantity", "{quantity}")
                            .build(Map.of(
                                "sku", sku,
                                "quantity", quantity
                            )))
                        .accept(MediaType.APPLICATION_JSON)
                        .header("X-Tenant-Id", tenantId)
                        .header("X-Correlation-Id", correlationId)
                        .retrieve()
                        .toEntity(QuoteWireResponse.class);

                if (entity.getStatusCode().value() != 200) {
                    throw new QuoteFailure(
                        Kind.PROTOCOL,
                        entity.getStatusCode().value(),
                        "Unexpected successful quote status",
                        null
                    );
                }

                MediaType type = entity.getHeaders().getContentType();
                if (type == null
                        || !MediaType.APPLICATION_JSON
                            .isCompatibleWith(type)) {
                    throw new QuoteFailure(
                        Kind.PROTOCOL,
                        200,
                        "Unexpected quote content type",
                        null
                    );
                }

                return validate(entity.getBody());

            } catch (RestClientResponseException responseFailure) {
                int status = responseFailure.getStatusCode().value();
                if (!retryableStatus(status)) {
                    throw mapPermanentResponse(responseFailure);
                }
                Duration delay = retryDelay(
                    attempt,
                    responseFailure.getResponseHeaders()
                );
                QuoteFailure exhausted = new QuoteFailure(
                    Kind.UPSTREAM_UNAVAILABLE,
                    status,
                    "Quote provider unavailable after retry budget",
                    responseFailure
                );
                pauseOrFail(attempt, started, delay, exhausted);

            } catch (ResourceAccessException ioFailure) {
                if (hasCause(ioFailure, SSLException.class)
                        || hasCause(
                            ioFailure, UnknownHostException.class
                        )) {
                    throw new QuoteFailure(
                        Kind.TRANSPORT,
                        null,
                        "Quote transport configuration failure",
                        ioFailure
                    );
                }
                QuoteFailure exhausted = new QuoteFailure(
                    Kind.TRANSPORT,
                    null,
                    "Quote I/O failure after retry budget",
                    ioFailure
                );
                pauseOrFail(
                    attempt, started, exponentialDelay(attempt),
                    exhausted
                );

            } catch (RestClientException protocolFailure) {
                throw new QuoteFailure(
                    Kind.PROTOCOL,
                    null,
                    "Unable to decode quote response",
                    protocolFailure
                );
            }
        }

        throw new IllegalStateException(
            "Retry loop exited without outcome"
        );
    }

    private void requireValidInput(
            String tenantId, String sku,
            int quantity, String correlationId) {
        if (tenantId == null || tenantId.isBlank()
                || sku == null || sku.isBlank()
                || quantity <= 0
                || correlationId == null
                || correlationId.isBlank()) {
            throw new IllegalArgumentException(
                "Invalid quote request"
            );
        }
    }

    private ShippingQuote validate(QuoteWireResponse body) {
        if (body == null
                || body.quoteId() == null
                || body.quoteId().isBlank()
                || body.shippingMinorUnits() == null
                || body.shippingMinorUnits() < 0
                || !"USD".equals(body.currency())) {
            throw new QuoteFailure(
                Kind.PROTOCOL,
                200,
                "Quote response violates provider contract",
                null
            );
        }
        return new ShippingQuote(
            body.quoteId(),
            body.shippingMinorUnits(),
            body.currency()
        );
    }

    private boolean retryableStatus(int status) {
        return status == 429
            || status == 502
            || status == 503
            || status == 504;
    }

    private QuoteFailure mapPermanentResponse(
            RestClientResponseException failure) {
        int status = failure.getStatusCode().value();
        Kind kind = switch (status) {
            case 404 -> Kind.NOT_FOUND;
            case 400, 409, 422 -> Kind.INVALID_REQUEST;
            case 401 -> Kind.AUTHENTICATION;
            case 403 -> Kind.AUTHORIZATION;
            default -> Kind.UPSTREAM_UNAVAILABLE;
        };
        return new QuoteFailure(
            kind,
            status,
            "Quote provider returned non-retryable error",
            failure
        );
    }

    private Duration exponentialDelay(int attempt) {
        long base = settings.initialBackoff().toMillis();
        long cap = settings.maxBackoff().toMillis();
        long factor = 1L << Math.min(attempt - 1, 20);
        long value = base > Long.MAX_VALUE / factor
            ? cap : base * factor;
        return Duration.ofMillis(Math.min(cap, value));
    }

    private Duration retryDelay(
            int attempt, HttpHeaders headers) {
        Duration backoff = exponentialDelay(attempt);
        Duration serverDelay = parseRetryAfter(headers);
        return serverDelay.compareTo(backoff) > 0
            ? serverDelay : backoff;
    }

    private Duration parseRetryAfter(HttpHeaders headers) {
        if (headers == null) return Duration.ZERO;
        String raw = headers.getFirst(HttpHeaders.RETRY_AFTER);
        if (raw == null || raw.isBlank()) {
            return Duration.ZERO;
        }
        String text = raw.trim();
        try {
            long seconds = Long.parseLong(text);
            if (seconds < 0) return Duration.ZERO;
            return Duration.ofSeconds(seconds);
        } catch (NumberFormatException notSeconds) {
            try {
                Instant date = ZonedDateTime.parse(
                    text, DateTimeFormatter.RFC_1123_DATE_TIME
                ).toInstant();
                Duration remaining = Duration.between(
                    clock.instant(), date
                );
                return remaining.isNegative()
                    ? Duration.ZERO : remaining;
            } catch (java.time.format.DateTimeParseException badDate) {
                return Duration.ZERO;
            }
        }
    }

    private void pauseOrFail(
            int attempt,
            long started,
            Duration delay,
            QuoteFailure terminalFailure) {
        if (attempt >= settings.maxAttempts()) {
            throw terminalFailure;
        }
        long elapsed = Math.max(
            0L, ticker.nanoTime() - started
        );
        long budget = settings.maxElapsed().toNanos();
        if (elapsed >= budget
                || delay.toNanos() >= budget - elapsed) {
            throw terminalFailure;
        }
        try {
            sleeper.pause(delay);
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new QuoteFailure(
                Kind.INTERRUPTED,
                null,
                "Quote retry interrupted",
                interrupted
            );
        }
    }

    private <T extends Throwable> boolean hasCause(
            Throwable failure, Class<T> type) {
        Throwable cursor = failure;
        while (cursor != null) {
            if (type.isInstance(cursor)) return true;
            cursor = cursor.getCause();
        }
        return false;
    }
}
~~~

### 9.3. Giới hạn của ví dụ

Đoạn adapter là **mẫu để thực hành**, không phải resilience library production hoàn chỉnh:

- maxElapsed kiểm tra thời gian trước **retry/wait**, nhưng **không interrupt một HTTP call đang diễn ra**; hard deadline cần request-level timeout hoặc lifecycle cancellation.
- HTTP client có thể có **transparent transport retries** ở tầng thấp; số lần request đến server không luôn trùng số vòng lặp Java nếu transport tự retry.
- Chưa có circuit breaker, per-host bulkhead, jitter và metrics. Có thể bổ sung bằng Resilience4j hoặc policy riêng; cần tránh nested retries.
- Chưa giới hạn độ dài error body và JSON response. Production adapter cần response-size cap và redaction để tránh memory pressure/secrets leak.
- Header Retry-After invalid được coi như không có và dùng backoff; nếu provider contract yêu cầu strict parsing, cần fail đúng dạng.
- Với application transaction, không nên giữ PostgreSQL row lock trong lúc **gọi HTTP timeout/retry dài**. Xem phần orchestration ở phía sau.

### 9.4. Vì sao không catch QuoteFailure rồi retry tiếp?

Mọi lỗi QuoteFailure từ validate hoặc từ policy đều là **kết quả đã phân loại**. Vì QuoteFailure không phải RestClientException, nó không rơi vào catch protocol của HTTP client. Lỗi JSON sai trở thành **PROTOCOL** thay vì retry vô ích; 401 là **AUTHENTICATION**, không lấy được quote thành công chỉ bằng thử lại 3 lần.

### 9.5. Giữ nguyên cờ interrupt

Khi thread đang shutdown/cancel, một InterruptedException từ sleeper phải **restore interrupt flag** rồi fail đúng loại. Nếu nuốt interrupt và tiếp tục retry, test full suite có thể không dừng worker, cleanup DB chạy trước khi background request kết thúc và làm bẩn fixture test kế tiếp.

## 10. MockWebServer: khởi tạo fixture TCP có lifecycle rõ

### 10.1. Vì sao dùng server thật thay vì Mockito mock RestClient?

Trong test HTTP adapter, MockWebServer:

- Bind tới **port động** do hệ điều hành cấp.
- Nhận request qua socket, ghi method/URI/headers/body.
- Trả response tuần tự từ queue hoặc dùng Dispatcher quyết định theo request.
- Có thể delay headers/body, disconnect socket hoặc không phản hồi.
- Hoạt động với RestClient thật và message converters thật.

Đây là sự thay thế **remote HTTP process**, không phải thay thế adapter bằng stub Java. Mức độ tin cậy cao hơn cho mapping ở HTTP boundary nhưng vẫn không chứng minh TLS/proxy/DNS/behavior của provider production.

### 10.2. Fixture chung cho các adapter tests

~~~java
package example.shipping;

import java.net.http.HttpClient;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

import static org.junit.jupiter.api.Assertions.*;

class QuoteHttpAdapterIT {

    private static final String VALID_JSON =
        """
        {
          "quoteId":"quote-001",
          "shippingMinorUnits":2500,
          "currency":"USD"
        }
        """;

    MockWebServer server;
    QuoteHttpAdapter adapter;
    List<Duration> recordedDelays;
    AtomicLong fakeNanos;

    @BeforeEach
    void startServer() throws Exception {
        server = new MockWebServer();
        server.start();
        recordedDelays = new ArrayList<>();
        fakeNanos = new AtomicLong();

        adapter = newAdapter(3, Duration.ofSeconds(5));
    }

    @AfterEach
    void stopServer() throws Exception {
        server.shutdown();
    }

    private QuoteHttpAdapter newAdapter(
            int attempts, Duration maxElapsed) {
        HttpClient jdk = HttpClient.newBuilder()
            .connectTimeout(Duration.ofMillis(250))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        JdkClientHttpRequestFactory factory =
            new JdkClientHttpRequestFactory(jdk);
        factory.setReadTimeout(Duration.ofMillis(350));

        RestClient client = RestClient.builder()
            .baseUrl(server.url("/").toString())
            .requestFactory(factory)
            .build();

        QuoteRetrySettings settings = new QuoteRetrySettings(
            attempts,
            Duration.ofMillis(50),
            Duration.ofMillis(500),
            maxElapsed
        );

        RetrySleeper recordingSleeper = delay -> {
            recordedDelays.add(delay);
            fakeNanos.addAndGet(delay.toNanos());
        };

        return new QuoteHttpAdapter(
            client,
            settings,
            recordingSleeper,
            Clock.fixed(
                Instant.parse("2026-12-12T00:00:00Z"),
                ZoneOffset.UTC
            ),
            fakeNanos::get
        );
    }

    private MockResponse okJson() {
        return new MockResponse()
            .setResponseCode(200)
            .setHeader("Content-Type", "application/json")
            .setBody(VALID_JSON);
    }

    private ShippingQuote call() {
        return adapter.quote(
            "tenant-it-123",
            "SKU-42",
            2,
            "correlation-it-123"
        );
    }

    private RecordedRequest captured() throws Exception {
        RecordedRequest request = server.takeRequest(
            1, TimeUnit.SECONDS
        );
        assertNotNull(request, "Expected a real HTTP request");
        return request;
    }

    // Test methods will be added in the next sections.
}
~~~

Hãy đặt các test methods ở mục tiếp theo **bên trong class QuoteHttpAdapterIT**, không tạo một class thứ hai trùng tên. Dependencies, imports và helper fixture này là phần chung cho các snippet tiếp theo.

**Lưu ý quan trọng:** fakeNanos chỉ tiến khi recordingSleeper nhận delay; nó không phản ánh thời gian mà request TCP thật đã dùng. Điều này thích hợp khi muốn assert **backoff decisions**, không thích hợp để khẳng định adapter thực sự tuân thủ hard wall-clock deadline. Test real deadline/timeout riêng phải dùng monotonic clock thật và per-request timeout.

### 10.3. Tại sao dùng port động?

~~~java
server.start();
String baseUrl = server.url("/").toString();
~~~

Không khởi động mọi test ở cổng 8080, 9090 hoặc 10000 cố định; full suite parallel trên CI sẽ xung đột cổng. URL do server trả về chỉ nên dùng trong JVM/network namespace thực sự kết nối được đến nó.

### 10.4. Queue response và Dispatcher khác nhau

Queue:

~~~java
server.enqueue(
    new MockResponse().setResponseCode(503)
);
server.enqueue(okJson());
~~~

Phù hợp test **một workflow tuần tự có thứ tự request đã biết**. Nhưng nếu hai tests chạy song song trên cùng server, một test có thể nhận response đã enqueue cho test khác.

Dispatcher:

~~~java
server.setDispatcher(new okhttp3.mockwebserver.Dispatcher() {
    @Override
    public MockResponse dispatch(RecordedRequest request) {
        if ("/v1/quotes".equals(
                request.getRequestUrl().encodedPath())) {
            String sku = request.getRequestUrl()
                .queryParameter("sku");
            if ("SKU-FAIL".equals(sku)) {
                return new MockResponse()
                    .setResponseCode(503);
            }
        }
        return new MockResponse().setResponseCode(404);
    }
});
~~~

Phù hợp route response theo **request identity/parameters**, nhưng nếu muốn giả lập “lần đầu 503, lần hai 200”, dùng state counter được scope riêng theo requestId/tenant và reset giữa tests. Không để Dispatcher có mutable global counter từ class A gây leak sang class B.

## 11. S01 — Success: xác minh response và request gửi ra mạng

Đặt method bên trong fixture class ở mục 10:

~~~java
@Test
void successReturnsQuoteAndSendsCorrectRequest()
        throws Exception {
    server.enqueue(okJson());

    ShippingQuote quote = call();

    assertEquals("quote-001", quote.quoteId());
    assertEquals(2500L, quote.shippingMinorUnits());
    assertEquals("USD", quote.currency());

    RecordedRequest request = captured();
    assertEquals("GET", request.getMethod());
    assertEquals(
        "/v1/quotes",
        request.getRequestUrl().encodedPath()
    );
    assertEquals(
        "SKU-42",
        request.getRequestUrl().queryParameter("sku")
    );
    assertEquals(
        "2",
        request.getRequestUrl().queryParameter("quantity")
    );
    assertEquals(
        "tenant-it-123",
        request.getHeader("X-Tenant-Id")
    );
    assertEquals(
        "correlation-it-123",
        request.getHeader("X-Correlation-Id")
    );
    assertTrue(request.getHeader("Accept")
        .contains("application/json"));
    assertEquals(1, server.getRequestCount());
    assertTrue(recordedDelays.isEmpty());
}
~~~

**Vì sao không so raw URL string?** Query parameter order không nhất thiết là contract. Nếu refactor đổi vị trí sku và quantity nhưng vẫn gửi đúng giá trị đã URL-encode, test không nên FAIL. Dùng RecordedRequest.getRequestUrl().queryParameter để so **giá trị đã decode**.

### 11.1. S13 — SKU có dấu cách, slash và ampersand

~~~java
@Test
void specialCharactersInSkuAreEncodedAsOneQueryValue()
        throws Exception {
    server.enqueue(okJson());
    String special = "SKU/blue & large";

    ShippingQuote quote = adapter.quote(
        "tenant-it-123",
        special,
        2,
        "correlation-it-123"
    );

    assertEquals("quote-001", quote.quoteId());
    RecordedRequest request = captured();
    assertEquals(
        special,
        request.getRequestUrl().queryParameter("sku")
    );
    assertEquals(
        "2",
        request.getRequestUrl().queryParameter("quantity")
    );
    assertEquals(1, server.getRequestCount());
}
~~~

Sử dụng URI template variables trong adapter giúp Spring encode input như **một query value**, không nối chuỗi theo cách biến dấu & thành tham số mới. Nếu provider yêu cầu **canonical URL bytes để ký HMAC**, lúc đó phải có suite exact canonicalization riêng; test semantic query bình thường không thay thế signature test.

### 11.2. Chống false positive khi chỉ assert status thành công

Một test chỉ assert quote != null có thể PASS nếu:

- Adapter trả quoteId từ response khác.
- shippingMinorUnits bị map sai từ minor sang major units.
- tenant header không được gửi, khiến provider dùng default tenant.
- Quantity bị hardcode thành 1 trong khi request là 2.

Nên assert **response domain semantics** và **outbound HTTP request contract** cùng nhau. Với ứng dụng có PostgreSQL, còn cần đối chiếu quote với reservation/checkout records khi quote là input cho transaction.

### 11.3. Header nhạy cảm

Nếu provider dùng Authorization: Bearer token:

- Gắn token từ test-only configuration/secret store.
- Trong adapter HTTP test, assert **header hiện diện/đúng prefix** nếu phù hợp, không in token vào assertion failure.
- Với mock server, có thể dùng một sentinel token không phải secret production.
- Không log RecordedRequest toàn bộ khi nó chứa Authorization.
- Test riêng việc thiếu/expired token dẫn tới 401 và adapter không retry.

## 12. S02 và S04 — Retry khi 503, dừng ở maxAttempts

### 12.1. 503 rồi 200: phải có đúng một retry ở tầng adapter

~~~java
@Test
void serviceUnavailableThenSuccessRetriesOnce() {
    server.enqueue(new MockResponse()
        .setResponseCode(503)
        .setHeader("Content-Type", "application/json")
        .setBody("{\"code\":\"UPSTREAM_UNAVAILABLE\"}"));
    server.enqueue(okJson());

    ShippingQuote quote = call();

    assertEquals("quote-001", quote.quoteId());
    assertEquals(2, server.getRequestCount());
    assertEquals(
        List.of(Duration.ofMillis(50)),
        recordedDelays
    );
}
~~~

Chính sách bài này: 503 nằm trong tập retryable; maxAttempts=3. MockWebServer trả **HTTP status thật**, và adapter phải đưa ra request lần hai. Đây là một phép kiểm tra **retry behavior của adapter**, nên assertion về số request có ý nghĩa.

Nếu đặt assertion “exactly 2” ở một API business test bình thường chỉ quan tâm receipt thì có thể quá chặt: architecture có thể thay retry decorator hoặc circuit breaker mà vẫn giữ public contract. Chọn assertion theo tầng.

### 12.2. 503 ba lần: lỗi typed và không gọi lần thứ tư

~~~java
@Test
void repeated503StopsAfterThreeTotalAttempts() {
    for (int i = 0; i < 3; i++) {
        server.enqueue(new MockResponse()
            .setResponseCode(503)
            .setHeader("Content-Type", "application/json")
            .setBody("{\"code\":\"UPSTREAM_UNAVAILABLE\"}"));
    }

    QuoteFailure failure = assertThrows(
        QuoteFailure.class, this::call
    );

    assertEquals(
        QuoteFailure.Kind.UPSTREAM_UNAVAILABLE,
        failure.kind()
    );
    assertEquals(
        Integer.valueOf(503),
        failure.upstreamStatus()
    );
    assertEquals(3, server.getRequestCount());
    assertEquals(
        List.of(
            Duration.ofMillis(50),
            Duration.ofMillis(100)
        ),
        recordedDelays
    );
}
~~~

Với ba attempts chỉ có **hai khoảng chờ**. Một lỗi phổ biến là sleep thêm sau attempt cuối rồi mới fail, làm tăng latency vô ích. Mọi retry loops phải dừng đúng budget ngay cả khi fake server tiếp tục gửi 503.

### 12.3. 502 và 504 theo chính sách

~~~java
@Test
void gatewayTimeoutThenSuccessCanRecover() {
    server.enqueue(new MockResponse().setResponseCode(504));
    server.enqueue(okJson());

    assertEquals("quote-001", call().quoteId());
    assertEquals(2, server.getRequestCount());
}
~~~

Thêm biến thể 502 trong bài tập. Nếu provider luôn trả 504 vì route sai, retry không sửa được; metrics nên ghi **attempt reason/status** và circuit breaker/rate limit cần giới hạn bão request.

## 13. S03 và S12 — Retry-After seconds, HTTP-date và budget

### 13.1. 429 yêu cầu chờ hai giây

~~~java
@Test
void rateLimitedRespectsRetryAfterSeconds() {
    server.enqueue(new MockResponse()
        .setResponseCode(429)
        .setHeader("Retry-After", "2")
        .setBody("{\"code\":\"RATE_LIMITED\"}"));
    server.enqueue(okJson());

    ShippingQuote result = call();

    assertEquals("quote-001", result.quoteId());
    assertEquals(2, server.getRequestCount());
    assertEquals(
        List.of(Duration.ofSeconds(2)),
        recordedDelays
    );
}
~~~

Recording sleeper **không ngủ hai giây thật**, nên test nhanh và deterministic. Nó chứng minh adapter **quyết định đợi hai giây**, không chứng minh scheduling thực tế của thread trên CI. Đó là việc riêng của một integration test với clock thật nếu SLA đòi đo thời gian.

### 13.2. HTTP-date dựa vào Clock được inject

~~~java
@Test
void rateLimitedParsesRetryAfterHttpDate() {
    server.enqueue(new MockResponse()
        .setResponseCode(429)
        .setHeader(
            "Retry-After",
            "Sat, 12 Dec 2026 00:00:03 GMT"
        ));
    server.enqueue(okJson());

    assertEquals("quote-001", call().quoteId());
    assertEquals(
        List.of(Duration.ofSeconds(3)),
        recordedDelays
    );
    assertEquals(2, server.getRequestCount());
}
~~~

Clock.fixed trong fixture ở **2026-12-12T00:00:00Z**, nên khoảng chờ đúng ba giây. Không dựa vào system wall-clock của runner; ngày và giờ trong bài test là dữ liệu giả để kiểm chứng parsing.

### 13.3. Provider yêu cầu đợi lâu hơn toàn bộ budget

~~~java
@Test
void longRetryAfterStopsWithoutPrematureRetry() {
    server.enqueue(new MockResponse()
        .setResponseCode(429)
        .setHeader("Retry-After", "120"));

    QuoteFailure failure = assertThrows(
        QuoteFailure.class, this::call
    );

    assertEquals(
        QuoteFailure.Kind.UPSTREAM_UNAVAILABLE,
        failure.kind()
    );
    assertEquals(
        Integer.valueOf(429),
        failure.upstreamStatus()
    );
    assertEquals(1, server.getRequestCount());
    assertTrue(recordedDelays.isEmpty());
}
~~~

Một retry policy **không nên cắt Retry-After 120 xuống 500 ms và gọi lại**. Ở đây policy chọn fail fast vì không đủ budget; tầng API có thể trả 503/429 phù hợp contract và **Retry-After cho caller** nếu policy cho phép, nhưng phải phân biệt upstream throttle với end-user throttle.

### 13.4. Header sai định dạng

~~~java
@Test
void invalidRetryAfterFallsBackToClientBackoff() {
    server.enqueue(new MockResponse()
        .setResponseCode(503)
        .setHeader("Retry-After", "not-a-date"));
    server.enqueue(okJson());

    assertEquals("quote-001", call().quoteId());
    assertEquals(
        List.of(Duration.ofMillis(50)),
        recordedDelays
    );
}
~~~

Đây là quyết định **lenient parsing** của ví dụ. Một số provider/protocol yêu cầu strict behavior; lúc đó cần test bắt INVALID_HEADER. Không tự hiểu string sai thành delay=0 rồi retry bão nếu không có fallback backoff.

## 14. S05–S08 — Lỗi không được retry: 400, 401, 403, 404, 422, 500

### 14.1. Parameterized test cho HTTP error categories

Thêm imports vào QuoteHttpAdapterIT:

~~~java
import java.util.stream.Stream;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;
~~~

Thêm methods vào cùng test class:

~~~java
static Stream<Arguments> nonRetryableStatuses() {
    return Stream.of(
        Arguments.of(400, QuoteFailure.Kind.INVALID_REQUEST),
        Arguments.of(401, QuoteFailure.Kind.AUTHENTICATION),
        Arguments.of(403, QuoteFailure.Kind.AUTHORIZATION),
        Arguments.of(404, QuoteFailure.Kind.NOT_FOUND),
        Arguments.of(409, QuoteFailure.Kind.INVALID_REQUEST),
        Arguments.of(422, QuoteFailure.Kind.INVALID_REQUEST),
        Arguments.of(500, QuoteFailure.Kind.UPSTREAM_UNAVAILABLE)
    );
}

@ParameterizedTest(name = "HTTP {0} must not retry")
@MethodSource("nonRetryableStatuses")
void nonRetryableErrorMapsToTypedFailure(
        int status, QuoteFailure.Kind expectedKind) {
    server.enqueue(new MockResponse()
        .setResponseCode(status)
        .setHeader("Content-Type", "application/json")
        .setBody("{\"code\":\"UPSTREAM_REJECTED\"}"));

    QuoteFailure failure = assertThrows(
        QuoteFailure.class, this::call
    );

    assertEquals(expectedKind, failure.kind());
    assertEquals(
        Integer.valueOf(status),
        failure.upstreamStatus()
    );
    assertEquals(1, server.getRequestCount());
    assertTrue(recordedDelays.isEmpty());
}
~~~

**Chú ý:** 500 không nằm trong tập retryable của ví dụ. Nếu nhà cung cấp xác nhận 500 là transient và retries an toàn, đổi policy có chủ đích rồi cập nhật test. Không đưa 500 vào retry chỉ vì số bắt đầu bằng 5.

### 14.2. 401 của provider không phải 401 của user

Nếu service-to-service API key hết hạn, provider gửi 401. Adapter phải phân loại **dependency authentication failure**. Controller của ứng dụng có thể trả **503 hoặc 502 theo public error contract**, và gửi alert cấu hình/rotation — không nhất thiết trả 401 khiến người dùng đăng nhập lại.

Không ghi nguyên header Authorization trong failure message hoặc JUnit XML. Nếu test kiểm tra auth failure, dùng sentinel test credential và assert status/kind/count, không cần in secret.

### 14.3. 404 có thể là business not found hoặc route config sai

Nếu GET quote/SKU trả 404 hợp lệ, adapter có thể map NOT_FOUND. Nhưng nếu **mọi SKU** trả 404 sau thay đổi API version, khả năng là base URL/path sai. Test:

- Xác minh request path được ghi bởi MockWebServer.
- Kiểm tra endpoint version với provider contract.
- Phân biệt 404 business response body với gateway-generated HTML 404 nếu provider yêu cầu.
- Không retry 404 vô hạn.

### 14.4. Assertion body/error code

Ở test adapter hiện tại, lỗi được map **theo status** và không parse provider error code. Để phân biệt nhiều loại 409 hay 422, ứng dụng thật có thể cần parse một JSON error envelope được xác thực schema. Đừng map mọi 409 thành một business exception nếu provider trả nhiều mã con khác nhau. Thêm tests cho **Content-Type, missing code, oversized error body, malformed error JSON** và fallback an toàn.

### 14.5. Vì sao không assert exact exception message?

Message có thể thay theo logging policy hoặc wording mà behavior vẫn đúng. Với contract ứng dụng, ưu tiên:

~~~text
failure.kind = NOT_FOUND
failure.upstreamStatus = 404
requestId = same correlation ID
attempts = 1
~~~

Không nên assert cả stack trace hoặc text của JDK/Spring exception; nó có thể thay theo phiên bản thư viện.

## 15. S09 — Response lỗi về nội dung, không phải status

### 15.1. 200 nhưng JSON thiếu amount

~~~java
@Test
void missingAmountIsProtocolFailure() {
    server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeader("Content-Type", "application/json")
        .setBody(
            "{\"quoteId\":\"q-1\",\"currency\":\"USD\"}"
        ));

    QuoteFailure failure = assertThrows(
        QuoteFailure.class, this::call
    );
    assertEquals(
        QuoteFailure.Kind.PROTOCOL,
        failure.kind()
    );
    assertEquals(1, server.getRequestCount());
    assertTrue(recordedDelays.isEmpty());
}
~~~

Wire DTO sử dụng nullable Long, nên missing shippingMinorUnits **không** mặc định thành 0. Nếu dùng primitive long cho response, một số deserializers có thể điền 0 và biến response thiếu field thành báo giá hợp lệ giả.

### 15.2. 200 nhưng amount âm hoặc currency không phù hợp

~~~java
@Test
void negativeAmountMustNeverBecomeSuccess() {
    server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeader("Content-Type", "application/json")
        .setBody(
            """
            {
              "quoteId":"q-bad",
              "shippingMinorUnits":-5,
              "currency":"USD"
            }
            """
        ));

    QuoteFailure failure = assertThrows(
        QuoteFailure.class, this::call
    );
    assertEquals(
        QuoteFailure.Kind.PROTOCOL,
        failure.kind()
    );
}
~~~

Thêm test currency=EUR nếu contract chỉ chấp nhận USD. Không chỉ assert DTO được parse: dữ liệu có thể đúng cú pháp nhưng **sai nghiệp vụ**, nguy hiểm nếu adapter biến số tiền âm thành discount không được phép.

### 15.3. JSON không hợp lệ

~~~java
@Test
void malformedJsonIsProtocolFailureWithoutRetry() {
    server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeader("Content-Type", "application/json")
        .setBody("{broken-json"));

    QuoteFailure failure = assertThrows(
        QuoteFailure.class, this::call
    );

    assertEquals(
        QuoteFailure.Kind.PROTOCOL,
        failure.kind()
    );
    assertEquals(1, server.getRequestCount());
}
~~~

JSON parse failure thường không được tự retry: nếu provider deploy contract sai và mọi response đều malformed, retry chỉ tăng tải. Nếu một provider chứng minh lỗi decode là transient do truncated stream, cần phân loại truncation transport riêng; không blanket retry mọi Jackson exception.

### 15.4. 204 và unexpected 3xx

~~~java
@Test
void noContentDoesNotSilentlyReturnZeroQuote() {
    server.enqueue(
        new MockResponse().setResponseCode(204)
    );

    QuoteFailure failure = assertThrows(
        QuoteFailure.class, this::call
    );
    assertEquals(
        QuoteFailure.Kind.PROTOCOL,
        failure.kind()
    );
}
~~~

Theo contract ví dụ, thành công phải là **200 có JSON quote đầy đủ**, không phải mọi 2xx. HTTP 302 chuyển hướng sang một host khác cũng cần được kiểm soát: client mẫu đã cấu hình không tự follow redirects; adapter sẽ coi status không phải 200 là protocol mismatch. Điều này ngăn vô tình chuyển Authorization header sang một host không được duyệt.

### 15.5. Content-Type sai và response vượt giới hạn

Nếu server trả 200 với **text/html** và body báo lỗi, adapter không được parse như báo giá hợp lệ. Trong thực tế, các proxy/CDN có thể trả HTML error page 200 do cấu hình sai.

Test:

~~~java
@Test
void html200IsNotAValidQuote() {
    server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeader("Content-Type", "text/html")
        .setBody("<html>maintenance</html>"));

    QuoteFailure failure = assertThrows(
        QuoteFailure.class, this::call
    );
    assertEquals(
        QuoteFailure.Kind.PROTOCOL,
        failure.kind()
    );
}
~~~

Các bộ HTTP client có thể báo decoder exception **trước** khi tới bước kiểm tra Content-Type, nhưng outcome typed vẫn phải là PROTOCOL. Với body cực lớn, bổ sung max-response-size tại HTTP codec/filter layer, tránh cố tải hàng trăm MB vào RAM chỉ để đọc error code.

## 16. S10–S11 — Giả lập timeout và ngắt kết nối mà không làm test treo

### 16.1. Định nghĩa lỗi đang cố tái hiện

Phân biệt:

~~~text
Connect timeout:
  No TCP connection completed within configured budget.

Read timeout:
  TCP connection is established, request is sent,
  but response headers/body do not arrive by deadline.

Disconnect before response:
  TCP connection closes; may be ECONNRESET/EOF.

HTTP 504:
  A gateway returned a valid HTTP response status 504.
  It is NOT the same event as client read timeout.
~~~

MockWebServer đang chạy trên localhost **không phải cách đáng tin để mô phỏng connect timeout** vì kết nối loopback thường thành công ngay. Hãy dùng một **fault proxy/controlled dialer** hoặc test seam riêng cho connect timeout; không cố tạo timeout bằng IP trên Internet không thuộc quyền kiểm soát.

### 16.2. Mô phỏng read timeout với delayed response

Thêm imports MockWebServer và JUnit:

~~~java
import org.junit.jupiter.api.Timeout;
import java.util.concurrent.TimeUnit;
~~~

Đặt test trong QuoteHttpAdapterIT:

~~~java
@Test
@Timeout(value = 6, unit = TimeUnit.SECONDS)
void responseHeadersDelayExceedsReadTimeout() {
    adapter = newAdapter(
        1,
        Duration.ofSeconds(5)
    );

    server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeader("Content-Type", "application/json")
        .setHeadersDelay(1500, TimeUnit.MILLISECONDS)
        .setBody(VALID_JSON));

    QuoteFailure failure = assertThrows(
        QuoteFailure.class, this::call
    );

    assertEquals(
        QuoteFailure.Kind.TRANSPORT,
        failure.kind()
    );
    assertTrue(
        recordedDelays.isEmpty(),
        "Only one adapter attempt was configured"
    );
}
~~~

Fixture cấu hình response timeout 350 ms; server trì hoãn headers 1500 ms, nên client **dự kiến** timeout trước response. Không assert thời gian chính xác 350 ms: CI scheduling, JVM warmup và transport implementation có sai lệch. **JUnit timeout 6 giây** là safety cap để test không treo.

**Giới hạn:** loại IOException cụ thể (HttpTimeoutException, SocketTimeoutException hay wrapped ResourceAccessException) phụ thuộc HTTP request factory và JDK. Assert adapter Kind.TRANSPORT, không pin exact stack trace/exception message.

### 16.3. Server không phản hồi và disconnect

MockWebServer có các SocketPolicy như:

~~~java
import okhttp3.mockwebserver.SocketPolicy;

MockResponse neverReplies = new MockResponse()
    .setSocketPolicy(SocketPolicy.NO_RESPONSE);

MockResponse cutsConnection = new MockResponse()
    .setSocketPolicy(SocketPolicy.DISCONNECT_AT_START);
~~~

Có thể enqueue từng policy trong **test riêng** và assert adapter kết thúc trong budget với typed transport failure. Tránh gộp hai policies vào một queue mà không kiểm soát retry: client HTTP có thể tự retry connection lỗi ở tầng transport.

Ví dụ với NO_RESPONSE và một attempt:

~~~java
@Test
@Timeout(6)
void noResponseFailsWithinConfiguredClientTimeout() {
    adapter = newAdapter(1, Duration.ofSeconds(5));
    server.enqueue(new MockResponse()
        .setSocketPolicy(SocketPolicy.NO_RESPONSE));

    QuoteFailure failure = assertThrows(
        QuoteFailure.class, this::call
    );
    assertEquals(
        QuoteFailure.Kind.TRANSPORT,
        failure.kind()
    );
}
~~~

Nếu MockWebServer/HTTP client phiên bản cụ thể không xử lý policy này theo kỳ vọng, dùng **headers delay với timeout rõ** (mục 16.2) hoặc fault proxy có kiểm soát; không để test đợi vô hạn.

### 16.4. Test số attempts với transport lỗi cần thận trọng

Một số HTTP clients có thể reconnect/retry request GET **ngay trong implementation** sau connection reset; một vòng lặp adapter có thể tạo nhiều hơn một TCP request vật lý. Vì thế:

- Với **HTTP 503 responses**, assert exact adapter retry count trên MockWebServer là ổn định và phù hợp.
- Với **connection reset/no response**, assert typed outcome và bounded behavior trước.
- Muốn đếm attempts do **adapter** thực hiện, thêm một interceptor/attempt observer hoặc dùng unit test seam kiểm soát client exchange.
- Muốn chứng minh một request được gửi chính xác một lần ở **transport layer**, cần kiểm soát client retry configuration; không tự suy từ maxAttempts=1.

### 16.5. Không đánh đồng timeout với operation chưa được thực thi

Khi gọi GET quote an toàn, adapter có thể retry theo policy. Nhưng nếu remote side effect đã xảy ra (ví dụ POST thu tiền) thì **read timeout sau request** không nói provider đã rollback. Phần idempotency ở các mục sau là bắt buộc khi mở rộng từ GET sang mutation.

## 17. Unit test chính sách thời gian: khi nào giả lập là đúng và khi nào không?

### 17.1. Test thời gian bằng đồng hồ ảo

Một recording sleeper giúp xác minh thứ tự backoff mà không bắt CI ngủ một vài giây. Khi cần kiểm tra **maxElapsed** ngoài delay, ticker giả phải tiến cùng thời gian:

~~~java
AtomicLong virtualNanos = new AtomicLong(0L);
List<Duration> waits = new ArrayList<>();

RetrySleeper fake = duration -> {
    waits.add(duration);
    virtualNanos.addAndGet(duration.toNanos());
};

MonotonicTicker ticker = virtualNanos::get;
~~~

Test mẫu tại mục 10 đã dùng cách này. Khi response 503 rồi 503, waits sẽ là 50 ms rồi 100 ms; không cần Thread.sleep(50) thật. Khi Retry-After quá thời gian còn lại, thuật toán phải **không gửi thêm request**.

### 17.2. Giới hạn của ticker ảo

Ticker ảo chỉ tiến khi fake sleeper được gọi. Nó **không tính thời gian HTTP request thật** đã mất. Do đó:

- Dùng nó để kiểm tra **policy branching, backoff, header parsing**.
- Dùng **monotonic ticker thật** cho integration tests xác minh latency/deadline.
- Nếu cần hard deadline, implement timeout/cancellation ở HTTP call; **không** tuyên bố có hard budget chỉ vì vòng lặp kiểm tra thời gian giữa attempts.

### 17.3. Kiểm tra budget exhausted ở giai đoạn retry

~~~java
@Test
void retryBudgetCanPreventSecondRequest() {
    adapter = newAdapter(
        3,
        Duration.ofMillis(40)
    );
    server.enqueue(new MockResponse()
        .setResponseCode(503));

    QuoteFailure failure = assertThrows(
        QuoteFailure.class, this::call
    );

    assertEquals(
        QuoteFailure.Kind.UPSTREAM_UNAVAILABLE,
        failure.kind()
    );
    assertEquals(1, server.getRequestCount());
    assertTrue(recordedDelays.isEmpty());
}
~~~

Retry đầu tiên yêu cầu 50 ms, nhưng budget chỉ 40 ms. Đây là quyết định **không retry**; không phải hard timeout của request đầu tiên, vì phép thử chỉ bảo vệ bước bắt đầu attempt tiếp theo.

### 17.4. Interrupted sleeper không được bị nuốt

Khi caller hủy request hoặc CI shutdown, sleeper có thể bị interrupt. Adapter minh họa thực hiện:

~~~java
try {
    sleeper.pause(delay);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw new QuoteFailure(
        QuoteFailure.Kind.INTERRUPTED,
        null,
        "Quote retry interrupted", e
    );
}
~~~

Để test nhánh này, dùng executor thread **riêng** và assert sau khi worker trả về rằng cờ interrupt của worker đã được restore, không cố tình interrupt thread đang chạy JUnit suite rồi để cờ đó ảnh hưởng các tests khác.

### 17.5. Retry decisions không phải total outbound attempts

JDK HttpClient có thể transparently retry một GET khi connection drop (tùy version, HTTP protocol và policy). Nếu test cần khẳng định **adapter gọi RestClient ba lần**, đếm ở tầng adapter/interceptor. Nếu test cần khẳng định **provider nhận bao nhiêu TCP requests**, đo tại MockWebServer nhưng kiểm soát transport implementation và retry behavior. Hai metrics có thể khác nhau; không sửa maxAttempts cho tới khi hiểu sự khác biệt đó.

## 18. Spring TestContext: kiểm tra wiring và cấu hình base URL thật

### 18.1. Sự khác nhau giữa khởi tạo adapter trực tiếp và Spring integration

Ở mục 10, test tạo RestClient/QuoteHttpAdapter bằng constructor, kiểm tra outbound HTTP đầy đủ nhưng **chưa kiểm tra Spring wiring**.

Một bài @SpringBootTest còn có giá trị:

- Bean ShippingQuotePort thật được inject vào ReservationService.
- shipping.quote.base-url thực sự lấy từ test property và không trỏ production.
- Spring active profile, HTTP request factory, timeout/retry configuration được áp dụng.
- Credentials/test headers được gắn từ config phù hợp.
- Failure của adapter được map thành response công khai đúng và transaction không commit nửa chừng.

### 18.2. Khởi động MockWebServer trước khi Spring context đọc properties

~~~java
@SpringBootTest
@DirtiesContext(
    classMode = DirtiesContext.ClassMode.AFTER_CLASS
)
class QuoteHttpAdapterSpringIT {

    static final MockWebServer provider = new MockWebServer();

    static {
        try {
            provider.start();
        } catch (java.io.IOException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    @DynamicPropertySource
    static void providerUrl(DynamicPropertyRegistry props) {
        props.add(
            "shipping.quote.base-url",
            () -> provider.url("/").toString()
        );
    }

    @Autowired ShippingQuotePort quotePort;

    @Test
    void springWiresTheRealHttpAdapter() {
        provider.enqueue(new MockResponse()
            .setResponseCode(200)
            .setHeader("Content-Type", "application/json")
            .setBody(
                """
                {"quoteId":"from-spring",
                 "shippingMinorUnits":120,
                 "currency":"USD"}
                """
            ));

        ShippingQuote result = quotePort.quote(
            "tenant-it",
            "SKU-42",
            1,
            "correlation-1"
        );

        assertEquals("from-spring", result.quoteId());
        assertEquals(1, provider.getRequestCount());
    }

    @AfterAll
    static void stopProvider() throws Exception {
        provider.shutdown();
    }
}
~~~

Với cấu hình Spring Boot test thực, cần imports JUnit/Spring/MockWebServer tương ứng. Vì server là static process có **port động**, dùng @DirtiesContext(AFTER_CLASS) cho class minh họa để tránh cached Spring context từ class này bị reuse sau khi server đã dừng. **@DirtiesContext không thay cleanup PostgreSQL/Redis/Kafka**, và lạm dụng annotation làm suite khởi động chậm hơn.

### 18.3. Tại sao @BeforeAll đôi khi chưa đủ?

Spring TestContext và một số JUnit extensions có thể khởi tạo/resolve properties trước khi method @BeforeAll của test class được gọi, tùy lifecycle. Nếu dynamic property supplier đọc URL khi server chưa start sẽ gặp lỗi hoặc URL sai.

Chọn một lifecycle được bảo đảm:

- Start server trong static initializer/test ApplicationContextInitializer và stop sau khi context không còn sử dụng, **hoặc**
- Dùng một test resource lifecycle extension tích hợp trực tiếp với Spring context.

Đừng giữ cùng cached ApplicationContext qua test classes mà mỗi class tự start/stop một MockWebServer khác nhưng **cùng property key/cache key**; đó là nguồn lỗi “class riêng PASS, full suite connection refused”.

### 18.4. Test không được gọi provider production

Trong CI:

~~~text
shipping.quote.base-url = MockWebServer URL
spring.profiles.active = integration-test
credentials = test-only
external network egress = restricted where possible
~~~

Thêm một fail-fast check cho base URL ở test profile nếu tổ chức có policy, ví dụ chỉ cho localhost/test-container network/sandbox allowlist. Không dùng default production URL khi test property thiếu.

### 18.5. Test nhiều class cần endpoint thật tương ứng

Nếu hai classes cùng @SpringBootTest được Spring cache chung context, nhưng mỗi class muốn một provider URL/port riêng, phải:

1. Tách test contexts có cấu hình khác nhau theo cache key, hoặc
2. Dùng một HTTP server lifecycle chung với context và dispatcher route theo requestId, hoặc
3. Tạo một test infrastructure bean reset được an toàn giữa tests.

Không kỳ vọng @DynamicPropertySource sẽ “cập nhật DataSource/RestClient đang sống” khi context được reuse; properties thường được đọc tại thời điểm tạo bean.

## 19. Kết hợp PostgreSQL Testcontainers: lỗi HTTP không được làm commit sai

### 19.1. Tình huống nghiệp vụ mở rộng

Client gọi:

~~~http
POST /v1/reservations
Idempotency-Key: 11111111-1111-4111-8111-111111111111
Content-Type: application/json

{"sku":"SKU-42","quantity":2}
~~~

ReservationService phải lấy báo giá từ ShippingQuotePort **trước khi** commit một reservation mới. Khi provider trả 503 sau retry budget, contract của API giả định:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json

{"code":"SHIPPING_QUOTE_UNAVAILABLE"}
~~~

Database:

~~~text
stock initial = 5
stock after = 5
reservation row for requestId = 0
outbox event for requestId = 0 (nếu có outbox)
~~~

Một test chỉ assert HTTP 503 chưa đủ: code có thể đã trừ stock hoặc INSERT reservation trước khi gặp exception. Cần đọc **authoritative PostgreSQL state** sau response.

### 19.2. Tránh gọi HTTP bên trong transaction khóa hàng tồn kho

**Không nên**:

~~~java
@Transactional
public ReservationReceipt reserve(...) {
    // SELECT FOR UPDATE inventory row
    // GET ShippingQuote through HTTP with retries/timeouts
    // INSERT reservation
}
~~~

HTTP có thể chờ nhiều giây, khiến PostgreSQL lock bị giữ quá lâu và làm các requests khác timeout, đặc biệt khi CI full suite chạy song song.

**Phân tách phù hợp cho bài toán ví dụ:**

~~~java
@Service
class ReservationService {
    private final ShippingQuotePort quotes;
    private final ReservationCommitter committer;

    public ReservationReceipt reserve(ReserveCommand command) {
        ShippingQuote quote = quotes.quote(
            command.tenantId(),
            command.sku(),
            command.quantity(),
            command.requestId().toString()
        );
        return committer.commit(command, quote);
    }
}

@Service
class ReservationCommitter {
    @Transactional
    public ReservationReceipt commit(
            ReserveCommand command,
            ShippingQuote quote) {
        // Atomic stock guard + idempotent insert + outbox.
        // All DB writes commit together, or roll back together.
        throw new UnsupportedOperationException(
            "Implement DB transaction in project"
        );
    }
}
~~~

Đoạn trên là **kiến trúc/pseudocode Java**: phần commit cố ý chưa triển khai, phải có transaction/idempotency logic thực trong project. Khi tách service thành hai Spring beans, lời gọi committer.commit đi qua Spring proxy, tránh self-invocation khiến @Transactional bị bỏ qua.

**Tradeoff:** Quote lấy trước commit có thể hết hiệu lực/giá thay đổi trước lúc giữ hàng. Nếu contract yêu cầu quote validity deadline, lưu quoteId/expiresAt, kiểm tra trong DB transaction hoặc dùng reservation saga/revalidation theo thiết kế business. Không giả định việc dời HTTP khỏi transaction tự giải quyết mọi consistency problem.

### 19.3. Schema để quan sát side effects

~~~sql
CREATE TABLE inventory_stock (
    tenant_id VARCHAR(80) NOT NULL,
    sku VARCHAR(100) NOT NULL,
    available INTEGER NOT NULL CHECK (available >= 0),
    PRIMARY KEY(tenant_id, sku)
);

CREATE TABLE reservations (
    reservation_id UUID PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    request_id UUID NOT NULL,
    sku VARCHAR(100) NOT NULL,
    quantity INTEGER NOT NULL CHECK(quantity > 0),
    quote_id VARCHAR(100) NOT NULL,
    UNIQUE(tenant_id, request_id),
    FOREIGN KEY(tenant_id, sku)
        REFERENCES inventory_stock(tenant_id, sku)
);

CREATE TABLE reservation_outbox (
    event_id UUID PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    request_id UUID NOT NULL,
    event_type VARCHAR(80) NOT NULL,
    UNIQUE(tenant_id, request_id, event_type)
);
~~~

Đây là schema học tập. Trong project thực, dùng Flyway/Liquibase migrations và xét FK/migration compatibility/transaction semantics đầy đủ. Test không được tạo bảng riêng chỉ để né migration đang fail.

### 19.4. Một implementation database transaction để hiểu assertion

Các records dùng trong phần command:

~~~java
package example.shipping;

import java.util.UUID;

public record ReserveCommand(
    String tenantId,
    UUID requestId,
    String sku,
    int quantity
) {}

public record ReservationReceipt(
    UUID reservationId,
    String quoteId,
    String sku,
    int quantity
) {}
~~~

Exception nghiệp vụ:

~~~java
package example.shipping;

public class StockUnavailableException
        extends RuntimeException {
    public StockUnavailableException() {
        super("Not enough stock");
    }
}

public class IdempotencyConflictException
        extends RuntimeException {
    public IdempotencyConflictException() {
        super("RequestId was used with different payload");
    }
}
~~~

Hai public classes trong snippet cần được đặt **hai file Java tương ứng**. Thay stub committer trong mục 19.2 bằng phần sau (ứng dụng thật cần bổ sung validation/security):

~~~java
package example.shipping;

import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ReservationCommitter {
    private final JdbcTemplate jdbc;

    public ReservationCommitter(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public ReservationReceipt commit(
            ReserveCommand command,
            ShippingQuote quote) {

        UUID newId = UUID.randomUUID();

        int inserted = jdbc.update(
            """
            INSERT INTO reservations(
                reservation_id, tenant_id,
                request_id, sku, quantity, quote_id
            ) VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT (tenant_id, request_id) DO NOTHING
            """,
            newId,
            command.tenantId(),
            command.requestId(),
            command.sku(),
            command.quantity(),
            quote.quoteId()
        );

        if (inserted == 0) {
            ReservationReceipt existing =
                jdbc.queryForObject(
                    """
                    SELECT reservation_id, quote_id,
                           sku, quantity
                    FROM reservations
                    WHERE tenant_id = ? AND request_id = ?
                    """,
                    (rs, row) -> new ReservationReceipt(
                        rs.getObject(
                            "reservation_id", UUID.class
                        ),
                        rs.getString("quote_id"),
                        rs.getString("sku"),
                        rs.getInt("quantity")
                    ),
                    command.tenantId(),
                    command.requestId()
                );
            if (!existing.sku().equals(command.sku())
                    || existing.quantity() != command.quantity()) {
                throw new IdempotencyConflictException();
            }
            return existing;
        }

        int changed = jdbc.update(
            """
            UPDATE inventory_stock
            SET available = available - ?
            WHERE tenant_id = ?
              AND sku = ?
              AND available >= ?
            """,
            command.quantity(),
            command.tenantId(),
            command.sku(),
            command.quantity()
        );

        if (changed != 1) {
            throw new StockUnavailableException();
        }

        jdbc.update(
            """
            INSERT INTO reservation_outbox(
                event_id, tenant_id, request_id, event_type
            ) VALUES (?, ?, ?, ?)
            """,
            UUID.randomUUID(),
            command.tenantId(),
            command.requestId(),
            "ReservationCreated"
        );

        return new ReservationReceipt(
            newId,
            quote.quoteId(),
            command.sku(),
            command.quantity()
        );
    }
}
~~~

**Tại sao thứ tự INSERT rồi guarded UPDATE vẫn an toàn trong transaction này?** Nếu available không đủ, exception runtime làm Spring transaction rollback **cả reservation INSERT**. Nếu cùng tenant/requestId được gửi đồng thời, PostgreSQL UNIQUE constraint bảo vệ chỉ một row mới; transaction thua conflict chờ transaction kia hoàn tất rồi đọc receipt đã commit. Với payload khác, trả idempotency conflict chứ không tạo operation mới.

**Giới hạn kiến trúc:** Ví dụ kiểm tra cùng SKU/quantity để xác định same payload; một request thật có thể còn price, shipping address, currency, coupon, revision... Hãy lưu **canonical payload fingerprint** hoặc immutable business fields đầy đủ để bảo vệ idempotency; không coi cùng SKU/quantity luôn là cùng business command.

**Giới hạn retry:** Quote HTTP xảy ra trước khi kiểm tra existing receipt. Khi client replay một reservation đã commit, service vẫn gọi provider quote lần nữa. Nếu provider không khả dụng, replay không đọc được receipt dù operation cũ đã commit. Ứng dụng production nên tối ưu **status lookup theo idempotency key trước outbound call** và vẫn giữ database unique key để xử lý races. Test replay/unknown outcome ở mục 21 cần bao phủ điều này.

### 19.5. Vì sao Testcontainers và PostgreSQL thật cần thiết?

Những kiểm tra như:

~~~text
ON CONFLICT (tenant_id, request_id) DO NOTHING
atomic guarded UPDATE available >= quantity
database UNIQUE (tenant_id,request_id)
transaction rollback on StockUnavailableException
commit outbox with reservation
~~~

có semantics đặc thù của PostgreSQL/transaction isolation. H2 hoặc Mockito không thay thế được bằng chứng này khi module đang dạy integration testing thật.

### 19.6. Không giữ transaction DB qua HTTP retry

Kiểm tra bằng trace có kiểm soát:

~~~text
T0  REST API received
T1  ShippingQuotePort.quote starts HTTP attempt 1
T2  503 response, backoff
T3  HTTP attempt 2 succeeds
T4  ReservationCommitter.commit transaction BEGIN
T5  Atomic UPDATE + INSERT + outbox
T6  COMMIT
T7  API returns receipt
~~~

Trong thiết kế này, transaction DB **chỉ bắt đầu sau khi quote thành công**. Nếu quote thất bại tại T2/T3, các writes ở T5 không diễn ra. Có thể test bằng connection/transaction instrumentation, nhưng acceptance test chính vẫn phải assert **authoritative DB state**.

## 20. Full integration test: Spring MVC + MockWebServer + PostgreSQLContainer

### 20.1. Fixture integration theo class, isolate dữ liệu theo method

Giả định ứng dụng đã triển khai API/controller với mapping ví dụ:

- POST /v1/reservations nhận Idempotency-Key và JSON body.
- Tenant được lấy từ **identity đã xác thực** trong production; ví dụ test profile có principal và tenant riêng.
- QuoteFailure.UPSTREAM_UNAVAILABLE được API mapper chuyển thành **HTTP 503 + SHIPPING_QUOTE_UNAVAILABLE**.
- PostgreSQL migration tạo ba bảng ở mục 19.3.
- Spring bean ShippingQuotePort là QuoteHttpAdapter thật.

Test:

~~~java
package example.shipping;

import java.util.UUID;
import java.util.concurrent.TimeUnit;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.http.MediaType;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
@DirtiesContext(
    classMode = DirtiesContext.ClassMode.AFTER_CLASS
)
class ReservationWithQuoteIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("integration_db")
            .withUsername("integration_user")
            .withPassword("test-only");

    static final MockWebServer quoteServer = new MockWebServer();

    static {
        try {
            quoteServer.start();
        } catch (java.io.IOException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url",
            postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username",
            postgres::getUsername
        );
        registry.add(
            "spring.datasource.password",
            postgres::getPassword
        );
        registry.add(
            "shipping.quote.base-url",
            () -> quoteServer.url("/").toString()
        );
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;

    String tenant;
    String sku;

    @BeforeEach
    void seedOwnStock() {
        tenant = "tenant-it-" + UUID.randomUUID();
        sku = "SKU-" + UUID.randomUUID();

        jdbc.update(
            """
            INSERT INTO inventory_stock(
                tenant_id, sku, available
            ) VALUES (?, ?, 5)
            """,
            tenant, sku
        );
    }

    @AfterEach
    void cleanupOwnRows() {
        if (tenant == null) return;
        jdbc.update(
            "DELETE FROM reservation_outbox WHERE tenant_id = ?",
            tenant
        );
        jdbc.update(
            "DELETE FROM reservations WHERE tenant_id = ?",
            tenant
        );
        jdbc.update(
            "DELETE FROM inventory_stock WHERE tenant_id = ?",
            tenant
        );
    }

    @AfterAll
    static void closeQuoteServer() throws Exception {
        quoteServer.shutdown();
    }

    private MvcResult reserve(
            UUID requestId, int quantity) throws Exception {
        return mvc.perform(
            post("/v1/reservations")
                .header(
                    "Idempotency-Key",
                    requestId.toString()
                )
                .header("X-Test-Tenant", tenant)
                .contentType(MediaType.APPLICATION_JSON)
                .content(
                    "{\"sku\":\"" + sku
                        + "\",\"quantity\":" + quantity + "}"
                )
        ).andReturn();
    }

    int stock() {
        return jdbc.queryForObject(
            """
            SELECT available FROM inventory_stock
            WHERE tenant_id = ? AND sku = ?
            """,
            Integer.class, tenant, sku
        );
    }

    int reservationsFor(UUID requestId) {
        return jdbc.queryForObject(
            """
            SELECT count(*) FROM reservations
            WHERE tenant_id = ? AND request_id = ?
            """,
            Integer.class, tenant, requestId
        );
    }

    int outboxFor(UUID requestId) {
        return jdbc.queryForObject(
            """
            SELECT count(*) FROM reservation_outbox
            WHERE tenant_id = ? AND request_id = ?
            """,
            Integer.class, tenant, requestId
        );
    }

    @Test
    void quote503DoesNotCommitReservationOrOutbox()
            throws Exception {
        for (int i = 0; i < 3; i++) {
            quoteServer.enqueue(new MockResponse()
                .setResponseCode(503));
        }

        UUID requestId = UUID.randomUUID();
        MvcResult response = reserve(requestId, 2);

        assertEquals(
            503, response.getResponse().getStatus()
        );
        assertTrue(
            response.getResponse().getContentAsString()
                .contains("SHIPPING_QUOTE_UNAVAILABLE")
        );
        assertAll(
            "No partial writes after quote failure",
            () -> assertEquals(5, stock()),
            () -> assertEquals(0, reservationsFor(requestId)),
            () -> assertEquals(0, outboxFor(requestId))
        );
    }
}
~~~

**Chạy trên Spring Boot có Security:** Một endpoint được bảo vệ sẽ cần test principal/authentication đã được cấu hình đúng thay vì chỉ X-Test-Tenant. Header X-Test-Tenant ở đây là **test-only fixture mechanism**; production **không được tin** một tenant header do client tùy ý gửi nếu chưa ràng buộc với authenticated principal. Nếu CSRF/security filter đang bật, test phải gửi token hoặc security test principal phù hợp; không tắt toàn bộ bảo vệ chỉ để test HTTP adapter.

**Quan hệ với source code khác:** Mẫu trên chỉ chạy khi API mapper, ReservationService, ReservationCommitter và migration đã được implement đúng. Nó minh họa cách ghép Testcontainers với MockWebServer, không phải một project build hoàn chỉnh; không có Gradle/test execution thực tế được thực hiện trong bước viết tài liệu.

### 20.2. Fixture cleanup không được xóa dữ liệu test khác

Ở đây mỗi test tạo tenant/SKU riêng. Các câu DELETE chỉ chọn tenant của test và chạy sau request sync đã hoàn tất. Nếu kiến trúc có Kafka consumer hoặc async worker **vẫn đang có thể ghi**, cần chờ **terminal checkpoint** trước teardown; không mặc định MockMvc response đồng nghĩa mọi background worker đã dừng.

Tránh:

~~~sql
TRUNCATE reservations CASCADE;
~~~

trên database/container dùng chung khi các test classes có thể chạy parallel.

### 20.3. Phần mở rộng: 503 rồi 200 và cuối cùng commit một lần

~~~java
@Test
void transient503ThenQuoteSuccessCommitsOneReservation()
        throws Exception {
    quoteServer.enqueue(new MockResponse()
        .setResponseCode(503));
    quoteServer.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeader("Content-Type", "application/json")
        .setBody(
            """
            {
              "quoteId":"q-after-retry",
              "shippingMinorUnits":2500,
              "currency":"USD"
            }
            """
        ));

    UUID requestId = UUID.randomUUID();
    MvcResult response = reserve(requestId, 2);

    assertEquals(201, response.getResponse().getStatus());
    assertEquals(1, reservationsFor(requestId));
    assertEquals(1, outboxFor(requestId));
    assertEquals(3, stock());

    String quoteId = jdbc.queryForObject(
        """
        SELECT quote_id FROM reservations
        WHERE tenant_id = ? AND request_id = ?
        """,
        String.class, tenant, requestId
    );
    assertEquals("q-after-retry", quoteId);
}
~~~

Thêm test này **vào cùng class**, không tạo một class mới với @DynamicPropertySource trùng config nhưng server khác mà không quản lý context cache. Nếu chạy các tests trên class này ở chế độ JUnit parallel, queue responses có thể bị tráo; dùng **per-test server** hoặc dispatcher route theo requestId khi cần parallel execution.

### 20.4. Vì sao không dùng @Transactional trên test method?

Giữ test-managed transaction mở trong JUnit thread có thể gây fixture vô hình với server thread HTTP thật. Với MockMvc cùng JVM/test thread, một số bước còn vô tình tham gia test transaction khiến kết luận commit/rollback không đại diện production.

Test integration ở đây **không có @Transactional trên method**; seed JDBC được commit trước request và readback được thực hiện sau service transaction hoàn tất. Khi chuyển sang RANDOM_PORT hoặc thêm messaging, điều này càng quan trọng.

### 20.5. Bản đồ lỗi public API không được rò chi tiết provider

Một mapper ví dụ:

~~~java
@RestControllerAdvice
class QuoteErrorAdvice {
    record PublicError(String code) {}

    @ExceptionHandler(QuoteFailure.class)
    ResponseEntity<PublicError> quoteFailure(QuoteFailure e) {
        return switch (e.kind()) {
            case NOT_FOUND -> ResponseEntity
                .status(422)
                .body(new PublicError("QUOTE_NOT_AVAILABLE"));
            case INVALID_REQUEST -> ResponseEntity
                .badRequest()
                .body(new PublicError("INVALID_QUOTE_REQUEST"));
            default -> ResponseEntity
                .status(503)
                .body(new PublicError(
                    "SHIPPING_QUOTE_UNAVAILABLE"
                ));
        };
    }
}
~~~

Đây là **public API error contract giả định**; mã 422/400/503 cần được quyết định dựa vào chính sách dự án. Điểm cần giữ: không gửi raw provider error body, Authorization hay full upstream stack trace cho người dùng. Lỗi 401 từ **provider credentials** không nên tự động chuyển thành 401 khiến end-user bị đăng xuất.

### 20.6. Test security không được bị vô hiệu hóa chỉ vì stub

Tầng web của API thật có thể cần JWT, tenant claims và authorization. Một test đầy đủ có thể gửi test principal qua Spring Security Test với claims tenantId và scope thích hợp, đồng thời khẳng định tenant khác bị chặn. MockWebServer chỉ **thay HTTP provider**, không làm mất nhu cầu kiểm thử quyền truy cập API và isolation database.

## 21. S15 — Timeout sau POST commit: idempotency và unknown outcome

### 21.1. Vấn đề khác biệt hoàn toàn với GET quote

Một POST thu tiền:

~~~mermaid
sequenceDiagram
    participant C as Payment Adapter
    participant N as Proxy/Network
    participant P as Payment Provider
    C->>N: POST /charges key=K amount=2500
    N->>P: Forward request
    P->>P: COMMIT charge K
    P--xN: Response dropped
    N--xC: Read timeout / connection reset
    Note over C: Client sees error, provider may have charged
    C->>P: GET /charges/by-idempotency-key/K
    P-->>C: Existing charge receipt
~~~

Timeout của client không chứng minh server rollback. Nếu adapter tự tạo **key K2** rồi gửi lại POST, có thể phát sinh **double charge**, dù retry loop vẫn giới hạn số lần thử.

### 21.2. Contract tối thiểu cho mutation có retry

~~~text
request identity:
  tenantId
  idempotencyKey K
  canonical payload fingerprint

first POST:
  K + amount=2500 + currency=USD
  provider may commit, response may be lost

retry / status lookup:
  K must not change
  payload must not change
  provider returns same charge ID if K already committed

same K + different payload:
  conflict, never silently execute as new charge
~~~

Chỉ retry POST tự động khi provider **cam kết idempotency theo key** hoặc hệ thống có reconciliation protocol đủ mạnh. Một POST được gửi lại tối đa ba lần không tương đương chỉ một lần charge.

### 21.3. Mô phỏng provider journal thay vì chỉ đếm số HTTP requests

MockWebServer có Dispatcher có thể lưu **test-owned in-memory journal** theo key:

~~~java
Map<String, String> chargedByKey =
    new ConcurrentHashMap<>();
AtomicInteger uniqueCharges = new AtomicInteger();
AtomicBoolean dropFirstResponse = new AtomicBoolean(true);

server.setDispatcher(new Dispatcher() {
    @Override
    public MockResponse dispatch(RecordedRequest request) {
        String key = request.getHeader("Idempotency-Key");
        if (key == null || key.isBlank()) {
            return new MockResponse().setResponseCode(400);
        }
        String chargeId = chargedByKey.computeIfAbsent(
            key,
            ignored -> {
                uniqueCharges.incrementAndGet();
                return "charge-" + key;
            }
        );
        if (dropFirstResponse.compareAndSet(true, false)) {
            return new MockResponse().setSocketPolicy(
                SocketPolicy.DISCONNECT_AFTER_REQUEST
            );
        }
        return new MockResponse()
            .setResponseCode(200)
            .setHeader("Content-Type", "application/json")
            .setBody(
                "{\"chargeId\":\"" + chargeId + "\"}"
            );
    }
});
~~~

Cần imports java.util.concurrent.ConcurrentHashMap, AtomicBoolean, AtomicInteger và MockWebServer Dispatcher/SocketPolicy. Đoạn này là **fault-provider fixture**, chưa có PaymentAdapter trong bài; người học triển khai PaymentPort và test theo contract. Bản nâng cao phải còn lưu **canonical payload fingerprint** theo key và trả conflict khi key được dùng với payload khác. Không dùng journal static chia sẻ giữa các parallel tests.

### 21.4. Assertion đúng sau timeout

~~~text
Given:
  provider journal empty
  same idempotencyKey K across all attempts

When:
  first response is dropped after provider commits
  client reconciles or retries with same key K

Then:
  uniqueCharges == 1
  returned chargeId matches journal[K]
  amount and currency match original request
  no second charge for same key
  no unknown outcome remains after reconciliation
~~~

Test một cái **uniqueCharges == 1** có thể PASS khi request thứ hai mang sai amount. Phải thêm payload equality và owner/tenant identity. Ngược lại, test **exact provider request count == 1** có thể FAIL hợp lệ khi network timeout buộc client gửi lại cùng key; unique business effect mới là invariant.

### 21.5. Nếu provider không hỗ trợ idempotency/status lookup

Trong trường hợp này, không thể bảo đảm retry POST sau timeout không double effect chỉ bằng Java retry loop. Các lựa chọn:

- Dừng tự động retry và trả **INCONCLUSIVE/UNKNOWN** có correlation ID.
- Đưa operation vào reconciliation queue với provider transaction reference nếu có.
- Dùng outbox/saga để điều phối và ngăn application tự tạo operation mới khi chưa xác định kết quả cũ.
- Thực hiện giao thức confirmation/cancellation nếu business cho phép.

**Không** báo payment failed chỉ vì client timeout; payment có thể đã thành công ở provider.

### 21.6. Vì sao timeout sau commit phải có test riêng?

GET quote retry được thiết kế ở HTTP adapter. POST payment/reservation mutation còn phải kiểm tra distributed semantics: idempotency, duplicate requests, status reconciliation và compensation. Đây là một bài học trực tiếp về **kiểm thử tích hợp qua ranh giới ngoài process**, vượt quá unit test mock method returns.

## 22. HTTP adapter reactive: WebClient, Reactor và timeout/retry

### 22.1. Khi dự án dùng WebFlux

Một khung WebClient:

~~~java
Mono<ShippingQuote> quoteReactive(
        String sku, int quantity) {
    return webClient.get()
        .uri(builder -> builder
            .path("/v1/quotes")
            .queryParam("sku", "{sku}")
            .queryParam("quantity", "{quantity}")
            .build(Map.of(
                "sku", sku,
                "quantity", quantity
            )))
        .retrieve()
        .onStatus(
            status -> status.value() == 404,
            response -> Mono.error(
                new QuoteFailure(
                    QuoteFailure.Kind.NOT_FOUND,
                    404,
                    "Quote not found", null
                )
            )
        )
        .bodyToMono(QuoteWireResponse.class)
        .map(this::validate)
        .timeout(Duration.ofMillis(700))
        .retryWhen(
            reactor.util.retry.Retry
                .backoff(2, Duration.ofMillis(50))
                .maxBackoff(Duration.ofMillis(500))
                .filter(this::isRetryableFailure)
        );
}
~~~

**Đoạn trên chỉ là khung thiết kế**, chưa phải adapter reactive hoàn chỉnh: phải bổ sung onStatus mapping cho 429/502/503/504, timeout exception classification, Retry-After, version-compatible isRetryableFailure, content-type/status validation và retry exhaustion mapping. Không dùng trực tiếp nếu thiếu những phần đó.

**Đếm số lần thử chính xác:** Reactor Retry.backoff(2,...) nghĩa là **tối đa hai retries sau lần gọi đầu**, khác maxAttempts=3 của ví dụ imperative. Cần hiểu API của framework đang dùng.

### 22.2. Vị trí timeout so với retry quan trọng

~~~text
request.timeout(700 ms).retryWhen(...)
    → mỗi attempt có timeout riêng

request.retryWhen(...).timeout(5 s)
    → timeout cho toàn sequence theo cancellation semantics
~~~

Nhiều dịch vụ cần cả **per-attempt timeout** và **overall deadline**. Nếu timeout đặt trước retry, sequence có thể kéo dài hơn 700ms; nếu timeout sau retry, một request lẻ có thể chiếm gần toàn deadline.

Không chèn **block()** hay **Thread.sleep** vào event loop của WebFlux để gọi một HTTP client đồng bộ; blocking I/O có thể gây starvation làm test chỉ fail trên CI khi tải cao. Nếu cần tích hợp blocking client, chuyển sang scheduler phù hợp với resource limits hoặc chọn reactive adapter thật.

### 22.3. Test reactive retry/backoff deterministic

Kết hợp:

- **MockWebServer** để kiểm tra TCP requests/headers/status.
- **StepVerifier** để assert Mono success/error/complete.
- **VirtualTimeScheduler/StepVerifier.withVirtualTime** để kiểm tra backoff/delay do Reactor scheduler điều khiển, khi publisher/scheduler được tạo đúng lifecycle.
- **@Timeout** hoặc bounded StepVerifier.verify để không treo CI.

Không dùng StepVerifier virtual time làm bằng chứng network read timeout thật trên socket; TCP/JDK/Netty timeout vẫn liên quan thực tế I/O và scheduler. Tách **policy time** và **network fault** như ví dụ RestClient.

### 22.4. Retry đặt sai chỗ có thể lặp cả transaction

Sai về semantic:

~~~text
Mono:
  chargeProvider()
    .then(insertReservation())
    .retryWhen(...)
~~~

Nếu retry toàn pipeline sau khi insert đã commit hoặc charge đã thành công nhưng response mất, có thể duplicate effect. Retry phải được đặt tại **ranh giới operation an toàn** hoặc có idempotency/reconciliation để xử lý unknown outcomes; không mặc định toàn bộ reactive flow là idempotent.

### 22.5. WebTestClient và MockWebServer giải quyết hai hướng khác nhau

| Tool | Test hướng nào? |
|---|---|
| WebTestClient | Inbound WebFlux API/controller |
| MockMvc | Inbound Spring MVC |
| MockWebServer/WireMock | Outbound HTTP adapter |
| PostgreSQL Testcontainers | Transaction/SQL persistence |
| StepVerifier | Reactive Publisher behavior |

Một test WebTestClient có thể mock ShippingQuotePort nên **chưa test outbound HTTP**, trong khi một test MockWebServer trực tiếp gọi QuoteHttpAdapter **chưa test inbound security/HTTP routing**. Ghép chúng có chủ đích theo rủi ro.

## 23. WireMock: lựa chọn khác cho stub HTTP và fault injection

### 23.1. Khi nào chọn WireMock?

MockWebServer rất phù hợp cho **sequence responses**, kiểm tra RecordedRequest và network fault đơn giản. WireMock hữu ích khi:

- Nhiều endpoints/routes, scenario state transitions.
- Matching query/header/body bằng điều kiện, không phụ thuộc raw request ordering.
- Ghi nhận serve events và verification theo request patterns.
- Mô phỏng delays, status, faults và provider contract ở mức richer DSL.

Không cần dùng cả hai thư viện trong cùng test nếu một server đã đủ. Mỗi server cần lifecycle port động và cleanup riêng.

### 23.2. WireMock server port động

~~~java
WireMockServer provider = new WireMockServer(
    wireMockConfig().dynamicPort()
);
provider.start();

try {
    provider.stubFor(
        get(urlPathEqualTo("/v1/quotes"))
            .withQueryParam(
                "sku", equalTo("SKU-42")
            )
            .withQueryParam(
                "quantity", equalTo("2")
            )
            .willReturn(
                aResponse()
                    .withStatus(503)
                    .withHeader(
                        "Retry-After", "1"
                    )
            )
    );

    String providerBaseUrl = provider.baseUrl();
    // Build the real HTTP client with this test URL.
    // Call the adapter and verify typed failure/retry policy.
} finally {
    provider.stop();
}
~~~

Đoạn DSL cần đúng imports/version của WireMock (ví dụ WireMockServer, WireMock static matchers, WireMockConfiguration.wireMockConfig); version 2/3 có API và dependencies khác. Một stub luôn trả 503 chỉ dùng để test **retry exhaustion**, không có response 200 tiếp theo trừ khi dùng scenarios/matching riêng.

### 23.3. Fault injection bằng stub có kiểm soát

WireMock có thể mô phỏng:

~~~text
HTTP status faults: 429, 500, 502, 503, 504
Fixed delay / random delay
Bad response framing / reset
Malformed JSON body
Response header mismatch
~~~

Khi test network behavior, cần biết fault này thể hiện điều gì ở client: **HTTP response có status** hay **transport failure không có status**. Không dùng cùng exception assertion cho hai loại mà bỏ qua boundary semantics.

### 23.4. Reset mapping và request journal đúng thời điểm

Test A có thể đăng ký stub 503, test B đăng ký 200. Nếu reuse server và không reset stubs/serve events, B có thể match rule cũ. Giải pháp:

- Server per test, hoặc
- Reset **chỉ server test-owned** trong @BeforeEach/AfterEach, tránh reset khi test khác đang dùng server parallel, hoặc
- Route theo test-specific correlation/tenant/request path có isolation.

Một test chạy riêng PASS nhưng full suite FAIL vì stub state chưa reset là **fixture contamination**, không phải lỗi RestClient.

## 24. Concurrency, rate limit và retry storm

### 24.1. Khi nhiều requests gặp 429 cùng lúc

~~~text
N=100 API requests
Provider returns 429 Retry-After: 2
All clients wait exactly 2s
All clients retry at T+2s
Provider overloaded again
~~~

Chỉ respect Retry-After vẫn có thể tạo **thundering herd**. Chính sách có thể thêm jitter **sau thời điểm sớm nhất mà provider cho phép retry**, không thêm jitter âm khiến retry trước yêu cầu. Với deadline không đủ cho delay + jitter, fail fast và trả typed error.

### 24.2. Phân biệt maxAttempts và retry concurrency budget

Một adapter có maxAttempts=3, 100 requests đồng thời, có thể tạo 300 provider requests. Bulkhead/circuit breaker giúp giới hạn concurrent I/O, nhưng policy cần xác định:

- Khi bulkhead full, trả **client-side rejection** thuộc loại nào?
- Có retry rejection đó không? (thường không nên tự tạo bão retry).
- Circuit breaker open có gọi provider không? (không).
- Half-open cho bao nhiêu probes?
- Retry count được ghi theo operationId hay mỗi TCP connection?

Unit test chính sách và test với stub 429/503 cần tách khỏi stress test 100 threads trên CI nhỏ.

### 24.3. Controlled concurrency test không assert thread nào thắng

Ví dụ 20 callers cùng lấy quote:

~~~text
20 request IDs / correlation IDs riêng
MockWebServer Dispatcher returns:
  10 immediate HTTP 200
  10 HTTP 429 with Retry-After

Expected:
  Every result belongs to matching correlation ID
  No missing Future outcome
  No unbounded retries
  All workers terminate within global deadline
  Provider request count respects declared budget bounds
~~~

Không chỉ assert tổng request count rồi bỏ qua tasks timeout. Dùng ExecutorService, CountDownLatch start barrier, Future.get với deadline, phân loại exceptions và shutdown/awaitTermination trước cleanup. Nếu một Future bị cancel, **không** suy ra HTTP remote operation chắc chắn chưa thực thi.

### 24.4. Lưu ý nội bộ HTTP client có connection pooling

Người học có thể thấy serial test PASS nhưng parallel CI fail vì:

- Connection pool/bulkhead cạn.
- DNS stale hoặc TTL không phù hợp.
- Per-host maximum connections thấp.
- JVM thread starvation.
- Stub response queue bị trộn giữa tests.
- Timeout quá ngắn dưới CPU throttling.

Không sửa bằng cách nới hết timeout; cần đo active connections, pending requests, latency, server request IDs và client retries. Khi muốn kiểm tra resource saturation, dùng suite riêng với quota/threshold được định nghĩa.

## 25. Logs, metrics và tracing: nhìn thấy retry mà không rò secrets

### 25.1. Event timeline của một operation

Ví dụ một quote request:

~~~text
09:00:00.000  quote.request.start
  provider=shipping  correlationId=C  sku=test-S

09:00:00.105  quote.attempt.failed
  attempt=1  category=HTTP_STATUS  code=503

09:00:00.156  quote.retry.scheduled
  attempt_next=2  delay=50ms  reason=HTTP_503

09:00:00.290  quote.attempt.succeeded
  attempt=2  upstream_status=200

09:00:00.291  quote.request.complete
  outcome=SUCCESS  attempts=2  elapsed_ms=291
~~~

Đây là timeline **minh họa**, không phải latency expectation để assert trong mọi CI run. Logs nên hỗ trợ câu hỏi: có thật một retry xảy ra? lỗi thuộc HTTP response hay transport? Còn bao nhiêu budget? Transaction DB đã commit chưa?

### 25.2. Những trường nên log

| Trường | Có ích vì | Lưu ý |
|---|---|---|
| provider/operation | Định danh dependency | Low-cardinality |
| correlationId | Nối HTTP inbound, outbound, DB, outbox | Dùng trong logs/traces, không dùng high-cardinality metric tag |
| attempt number | Biết lần thử hiện tại | Kèm maxAttempts |
| HTTP status hoặc error kind | Phân loại 429/503/timeout | Không in raw body tùy tiện |
| latency/delay/retry budget | Chẩn đoán SLA và timeout | Dùng monotonic durations |
| circuit/bulkhead state | Giải thích request bị chặn | Đảm bảo policy đúng |
| image/runtime/test run | CI reproduce | Không in credentials |
| transaction outcome | Có commit/rollback không? | Chỉ log sau khi xác định authoritative outcome |

### 25.3. Những trường không nên log

- Authorization header, API keys, cookies, session tokens.
- Docker registry token, mTLS private keys.
- Full request/response body chứa PII hoặc dữ liệu thanh toán.
- Connection URLs có embedded username/password.
- Raw provider error body chưa được sanitize.
- Entire Java environment variables hoặc Docker inspect output.

Trong JUnit failure output, in **test-safe request IDs và expected/actual business values**, không in mọi RecordedRequest headers nguyên bản.

### 25.4. Metrics có cardinality hợp lý

Gợi ý:

~~~text
http_adapter_attempts_total{provider, outcome, status_class}
http_adapter_retries_total{provider, reason}
http_adapter_request_duration_seconds{provider, outcome}
http_adapter_retry_delay_seconds{provider}
http_adapter_timeouts_total{provider, phase}
http_adapter_bulkhead_rejections_total{provider}
~~~

Không đưa requestId, SKU hoặc full URL query vào metric labels: cardinality cao gây áp lực hệ giám sát và có thể làm rò dữ liệu. Correlation ID nên ở logs/traces với retention và access control phù hợp.

### 25.5. Dùng OpenTelemetry trace để phân biệt các attempts

Một server request có thể có:

~~~text
Trace: API POST /reservations
  Span: ShippingQuotePort.quote (logical operation)
    Span: HTTP GET /v1/quotes attempt=1, status=503
    Span: retry.backoff delay=50ms
    Span: HTTP GET /v1/quotes attempt=2, status=200
  Span: PostgreSQL transaction commit
~~~

Không tạo span riêng cho every tiny local method nếu nó làm trace khó đọc. Quan trọng là **logical operation** và **từng network attempt** đều có correlation, đồng thời không capture Authorization và sensitive payload trong span attributes.

### 25.6. Phân biệt retry thành công với provider đang xuống cấp

Nếu 95% quote requests cuối cùng vẫn SUCCESS nhưng mỗi request phải retry 2–3 lần, latency và tải provider đã tăng. Một dashboard chỉ đếm final success sẽ che vấn đề. Theo dõi:

- Initial attempt success rate.
- Retried request ratio.
- Attempt counts distribution.
- Provider status 429/5xx ratio.
- End-to-end latency P95/P99.
- Rejections due to retry budget/deadline.

Test integration không phải performance benchmark, nhưng có thể assert **metrics event/counters increment đúng category** ở một test chuyên trách nếu hệ đo đã được wiring.

## 26. CI: chạy test thật, phân loại lỗi và lưu bằng chứng

### 26.1. Chia suite theo hạ tầng

~~~text
Unit/domain:
  QuoteRetryPolicyTest
  No network, fake sleeper/clock

HTTP adapter integration:
  QuoteHttpAdapterIT
  Real TCP + MockWebServer; usually no Docker needed

Spring wiring integration:
  QuoteHttpAdapterSpringIT
  Spring TestContext + MockWebServer

Application/database integration:
  ReservationWithQuoteIT
  Spring TestContext + PostgreSQLContainer + MockWebServer

Resilience/failure-injection:
  Controlled timeouts, disconnects, retry budget
  Explicit resource and time limits
~~~

Nếu CI runner không có Docker, **QuoteHttpAdapterIT** vẫn có thể chạy, nhưng không được báo **ReservationWithQuoteIT** PASS khi task đó bị skip.

### 26.2. GitHub Actions workflow minh họa

Giả định project đã cấu hình task Gradle **integrationTest** để chạy các tests phù hợp:

~~~yaml
name: shipping-http-adapter-integration

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  integration:
    runs-on: ubuntu-24.04
    timeout-minutes: 30
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Set up JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - name: Docker preflight for Testcontainers
        run: |
          set -eu
          java -version
          docker version
          docker info --format 'Server={{.ServerVersion}} Arch={{.Architecture}}'

      - name: Run JUnit and integration tests
        run: |
          set -eu
          chmod +x ./gradlew
          ./gradlew --no-daemon --console=plain test integrationTest

      - name: Verify integration report exists
        if: always()
        run: |
          set -eu
          test -d build/test-results/integrationTest
          find build/test-results/integrationTest \
            -name 'TEST-*.xml' -print | grep -q .

      - name: Save test artifacts
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: shipping-adapter-test-reports
          path: |
            build/test-results/
            build/reports/tests/
          if-no-files-found: warn
          retention-days: 7
~~~

Đây là **mẫu YAML minh họa, chưa chạy thực tế**. Action tags và runner images thay đổi; môi trường có security policy nên pin approved action commit SHA. Nếu project chưa tạo task integrationTest, cần cấu hình Gradle JVM Test Suite/source sets, hoặc chạy tests qua task đang tồn tại; **không xem task không chạy là PASS**.

### 26.3. Báo cáo phải phân biệt những trạng thái này

| Trạng thái | Ví dụ | Kết luận |
|---|---|---|
| PASS | JUnit test executed, assertions đúng | Behavior đã kiểm tra đạt |
| FAIL_TEST | Expected two attempts, observed one; DB partial write | Adapter/application regression |
| FAIL_INFRA | Docker daemon unavailable; image unauthorized | Không đủ môi trường để đánh giá business |
| FAIL_SETUP | Spring context/migration không start | Setup failure, not business result |
| NOT_RUN | Task/test not discovered hoặc skipped toàn suite | Không có integration evidence |
| INCONCLUSIVE | POST timeout sau remote commit, chưa reconcile | Chưa biết cuối cùng thành công hay thất bại |

JUnit XML hiện diện chưa đủ: phải xác nhận **executed tests > 0**, các suites/cases bắt buộc tồn tại và không bị skip ngoài policy. Test step exit nonzero phải giữ pipeline đỏ, dù bước upload-artifact chạy thành công.

### 26.4. Port động và lifecycle trên CI

MockWebServer:

~~~java
server = new MockWebServer();
server.start();                  // port do OS cấp
String url = server.url("/").toString();
~~~

PostgreSQLContainer:

~~~java
String jdbcUrl = postgres.getJdbcUrl();
~~~

Không hardcode localhost:8080 hoặc 5432 khi nhiều jobs/test classes chạy song song. Nếu JVM trong DinD job container và PostgreSQL do Docker daemon ở container khác tạo, mapped host/port cần được định tuyến đúng; **Docker API reachable không đồng nghĩa database port reachable**.

### 26.5. Không dùng timeout quá ngắn để biến CI thành performance test

Fixture timeout 350 ms cố ý dùng cho test lỗi **delayed response 1500 ms**, nghĩa là cách nhau rõ ràng. Không assert một response bình thường luôn hoàn thành trong 40 ms trên shared runner, vì CPU quotas, class loading/JIT/GC và socket scheduling có thể gây false failure.

Khi muốn kiểm tra SLA thật, chạy performance suite trên môi trường và workload đã kiểm soát, có percentile/threshold đã thỏa thuận. HTTP adapter correctness test tập trung vào **kết quả và phân loại lỗi**, không pin thời gian nano.

### 26.6. Docker/Testcontainers cleanup

Testcontainers dọn containers/networks theo lifecycle và có thể dùng resource reaper. Không tắt cleanup/reaper mặc định chỉ để CI khởi động nhanh, vì có thể để lại DB containers/volumes gây disk full hoặc contamination giữa jobs. Trên runner dùng chung, không prune toàn bộ Docker resources thay cho cleanup theo ownership.

MockWebServer cũng phải được shutdown trong @AfterEach/@AfterAll. Một server cũ còn giữ port hoặc queue responses có thể khiến test chạy riêng PASS nhưng full suite fail.

### 26.7. Không cấp production credentials cho fault simulation

Mock server chạy local/test namespace. Việc simulate 429/503/timeout **không yêu cầu registry admin, payment production token hoặc cloud admin role**. Fork PR từ nguồn chưa tin cậy không nên được cấp Docker host socket quyền cao hoặc secrets sensitive; chạy trên runner cô lập với fake data.

## 27. Runbook: khi chỉ CI hoặc full suite mới thất bại

### 27.1. Ma trận triệu chứng, nguyên nhân và bằng chứng

| Triệu chứng | Nghi ngờ ban đầu | Bằng chứng cần thu | Cách sửa phù hợp |
|---|---|---|---|
| MockWebServer không start | Port fixed/conflict, resource leak | Server port, lifecycle, stack cause | Dùng dynamic port, shutdown đúng |
| Adapter gọi nhầm provider thật | Base URL test property thiếu | Actual endpoint host (không token) | Fail-fast/allowlist test host |
| 503 rồi 200 nhưng chỉ một request | Retry policy không chạy | RecordedRequest count, typed exception | Kiểm tra status classifier |
| 503 ba lần nhưng không fail | Infinite retry/loop bug | Attempts, elapsed, thread stack | Max attempts + budget |
| 429 với Retry-After bị retry quá sớm | Client cap sai | Recorded decision delay | Respect server minimum hoặc fail fast |
| 404 bị retry | Classifier quá rộng | HTTP status và count | Fail fast |
| 401 trở thành end-user 401 | Provider auth bị map sai | Upstream vs public error code | Phân biệt service auth và user auth |
| 200 malformed body thành quote 0 | DTO primitive/default | Recorded JSON và DTO | Nullable wire DTO, semantic validation |
| Timeout test treo | Thiếu HTTP request deadline | Client timeout, server socket policy | Read timeout + JUnit safety timeout |
| Connection reset tạo thêm request | Underlying client retry | TCP recorded count vs adapter attempts | Quan sát cả hai tầng |
| CI chỉ fail ở DNS/port | JVM khác network namespace | Host/port, Docker vs stub location | Dynamic endpoint/network alias |
| Full suite nhận nhầm stub response | Shared response queue | Request ID, enqueued sequence | Server per test/dispatcher |
| Test B dùng URL server A đã dừng | Spring ContextCache reuse | Context identity, stop/start times | Đồng bộ context/server lifecycle |
| Test báo 503 nhưng DB stock giảm | Transaction/ordering sai | SQL readback by requestId | Quote trước commit, atomic transaction |
| Test DB cleanup xóa fixture test khác | TRUNCATE/shared tenant | SQL/tenant IDs, parallel run | Owned cleanup/isolated namespace |
| Kafka projection chưa đến | Async consumer chưa checkpoint | Event ID, offset, projection | Bounded await theo contract |
| JUnit report trống mà job xanh | Test task không chạy | Executed count, tags/filters | Fail NOT_RUN gate |
| JDK/WireMock/OkHttp errors chỉ CI | Version/dependency drift | Locked versions, runtime arch | Pin/align dependencies |
| 100 concurrent requests gây 429 storm | Retry không có bulkhead/jitter | Attempt ratios, P95/429 rate | Budget/limit/circuit |

Đây là **thứ tự gợi ý điều tra**, không phải phép chẩn đoán từ một dòng log. Xác nhận root cause bằng minimal reproduction và bằng chứng tương ứng.

### 27.2. Runbook A — Adapter không gửi request

~~~text
Test:
  server.enqueue(okJson())
  adapter.quote(...)
  server.getRequestCount() == 0

Possible causes:
  wrong base URL
  proxy configuration
  request rejected during local validation
  Spring injected mocked ShippingQuotePort
  circuit breaker open
  DNS/TLS failure before request reaches server
~~~

Đối chiếu URI base, injected bean type, request interceptors và QuoteFailure kind. **Nếu local validation fail trước network**, getRequestCount=0 là hành vi đúng, không phải lỗi server. Không tự bật retry vì chẳng có request nào được gửi.

### 27.3. Runbook B — Retry-After không được tôn trọng

Một 429 header:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 120
~~~

Với budget còn 5 giây, test phải kiểm tra **không có retry sớm**. Nếu observed request count là 2 sau 500 ms, adapter đang vi phạm min delay. Kiểm tra:

- Parser seconds vs HTTP-date.
- Clock/timezone và thời gian server gửi header.
- MaxBackoff có bị áp nhầm lên Retry-After không?
- Nested retries ở gateway/HTTP client khác.
- RecordingSleeper/ticker có được gắn đúng bean trong test?

### 27.4. Runbook C — Lỗi 504 khác IOException timeout

~~~text
Case 1:
  HTTP response status=504
  RestClientResponseException with status 504
  Retry policy may retry based on status

Case 2:
  No valid HTTP status
  ResourceAccessException wrapping I/O timeout
  Retry policy may retry based on transport category
~~~

Nếu cả hai đều map Kind.UPSTREAM_UNAVAILABLE và bạn cần phân biệt để vận hành, mở rộng typed failure với **origin=HTTP_STATUS/TRANSPORT**. Giữ behavior public API thích hợp nhưng không xóa thông tin nguyên nhân khỏi logs/metrics.

### 27.5. Runbook D — Test timeout FAIL chỉ ở CI

Thực hiện lần lượt:

1. Xác định timeout nằm ở **DNS/connect/TLS/read/body decoding/sleeper/overall request**.
2. Ghi thời gian đã mất ở từng attempt, không chỉ tổng.
3. Xác định worker/server thread có thực sự chạy và socket lắng nghe đúng port.
4. Kiểm tra CPU/RAM/GC/throttling và HTTP connection pool.
5. Kiểm tra fixture queue responses chưa bị test khác tiêu thụ.
6. Nếu là controlled timeout test, đặt **delay đủ lớn so với read timeout** và safety @Timeout có headroom.
7. Không tăng tất cả timeout mà không tìm root cause.

Một response headers delay 1500 ms so với read timeout 350 ms có khoảng cách rõ ràng. Nhưng nếu CI bị dừng hẳn bởi runner 30 giây, đó là **infrastructure/job timeout**, không chứng minh adapter xử lý timeout sai.

### 27.6. Runbook E — Kết quả JUnit xanh, nhưng PostgreSQL còn row

Đừng dừng ở:

~~~java
assertEquals(503, result.getResponse().getStatus());
~~~

Hãy đọc:

~~~sql
SELECT count(*)
FROM reservations
WHERE tenant_id = :tenant
  AND request_id = :requestId;

SELECT available
FROM inventory_stock
WHERE tenant_id = :tenant
  AND sku = :sku;

SELECT count(*)
FROM reservation_outbox
WHERE tenant_id = :tenant
  AND request_id = :requestId;
~~~

Nếu response 503 mà reservation row đã commit, workflow có thể đã ghi trước quote, hoặc exception không rollback do self-invocation/transaction misconfiguration. Xử lý **transaction boundary** và giữ regression test; không thay expected rowCount thành 1 để cho test qua.

### 27.7. Runbook F — Test chạy riêng PASS, full suite FAIL

Các nguyên nhân thường gặp:

- MockWebServer instance/Dispatcher queue dùng chung giữa test classes.
- Static server đã stop nhưng Spring context cache bean HTTP client với URL cũ.
- Test A thay system properties/proxy/auth settings mà không restore.
- Redis/DB fixture dùng tenant/testRunId chung.
- JUnit parallel methods tiêu thụ response theo thứ tự không xác định.
- Background executor chưa dừng sau test A.

Thu nhỏ về **A→B reproduction**, đo trạng thái server/context và test IDs. Đừng thêm @Order để che thứ tự hoặc dùng @DirtiesContext mọi nơi mà không chứng minh state leak.

### 27.8. Runbook G — 503 lặp ba lần nhưng HTTP client tự gửi bốn TCP requests

Phân biệt:

~~~text
Adapter attempts: 3 (three RestClient calls)
TCP requests observed: 4 (one connection-level retry)
~~~

Nếu fault là network reset, client có thể internal retry. Test cần:

- Ghi cả adapter attempt count và MockWebServer request count.
- Kiểm tra HTTP client configuration và retry semantics.
- Không khẳng định maxAttempts ở adapter tương đương hard cap transport TCP attempts nếu underlying client có retry.
- Với POST mutation, đặc biệt phải xét idempotency và status reconciliation.

### 27.9. Runbook H — Token bị lộ trong test report

Nếu assertion in nguyên RecordedRequest hoặc application debug log chứa Authorization:

1. Hạn chế artifact access và xử lý secret exposure theo policy.
2. Revoke/rotate credential nếu là secret thật.
3. Thay bằng sentinel token trong test.
4. Redact headers/body tại logging/exception layer.
5. Thêm một test kiểm tra error response không lộ raw authorization.

Không coi CI masking là đủ, vì base64/escaped/partial secret có thể không được che.

## 28. Các anti-pattern cần tránh

### 28.1. Dùng Mockito thay cho HTTP integration

~~~java
when(restClient.get()).thenReturn(...);
~~~

Nếu RestClient bị mock từ đầu tới cuối, test không kiểm tra URI encoding/status/headers/codec. Giữ unit tests thuần logic, nhưng **HTTP adapter integration cần TCP fake server**.

### 28.2. Retry tất cả exceptions

~~~java
catch (Exception e) {
    Thread.sleep(1000);
    retry();
}
~~~

Đoạn này retry cả 401, 404, invalid JSON, InterruptedException, lỗi logic và unknown outcomes. Có thể tạo retry vô hạn hoặc double charge. Dùng classifier, maxAttempts, budget và response typed.

### 28.3. Max attempts không rõ nghĩa

Một thư viện quy định retries=3 nghĩa là **4 total requests**, nhưng team nghĩ 3 total attempts. Test cần ghi rõ:

~~~text
maxAttempts = 3
first attempt = 1
retries possible = 2
~~~

Không chỉ đặt biến attempts=3 mà không có contract.

### 28.4. Bỏ qua Retry-After vì đã có exponential backoff

Nếu provider gửi Retry-After 60 nhưng client chờ 100ms rồi retry, rate limit càng nặng. Policy đúng là respect minimum server delay **hoặc dừng** khi không đủ deadline; không cắt xuống maxBackoff để vi phạm.

### 28.5. Thread.sleep để chờ response hoặc background transaction

~~~java
Thread.sleep(500);
assertEquals(1, projectionRowCount());
~~~

Sleep không chứng minh consumer xong; dùng Awaitility/chờ eventId checkpoint nếu contract eventual. Với timeout test, dùng **server-controlled delay** và **client timeout được cấu hình**, không ngủ tùy hứng trong test thread để đoán.

### 28.6. Dùng localhost/cổng cứng trên CI

Localhost của JVM ở job container không phải Docker service container. MockWebServer có port động, PostgreSQL Testcontainers có mapped port động. Lấy endpoint từ resource tương ứng, đừng giả định port 8080/5432 luôn rảnh.

### 28.7. Bỏ body validation vì HTTP 200

Provider có thể trả 200 với HTML lỗi, JSON thiếu amount, amount âm, currency sai. Dữ liệu parse thành Java object chưa có nghĩa đúng hợp đồng. Validate response semantics và không biến field thiếu thành zero quote.

### 28.8. Gọi HTTP dưới DB lock rồi tăng Hikari pool

Nếu transaction SELECT FOR UPDATE hàng tồn kho rồi chờ HTTP timeout 5s, lock được giữ lâu. Tăng Hikari connections không giải quyết contention root cause; tách quote read trước short DB transaction hoặc dùng saga/reservation protocol theo business requirement.

### 28.9. Coi client timeout là remote rollback

Đặc biệt nguy hiểm với POST payment. Timeout **không** chứng minh provider chưa commit; cần idempotency key ổn định, status lookup hoặc reconciliation. Không tự tạo key mới khi retry cùng operation.

### 28.10. Dùng shared MockWebServer queue giữa parallel tests

Kết quả phụ thuộc scheduler; một test có thể nhận 503 của test khác. Per-test server hoặc dispatcher theo requestId/tenant, có lifecycle và reset đúng scope.

### 28.11. Update snapshot hoặc relax assertion cho test xanh

Nếu quote amount thực sai 2500 → 0, đổi assertEquals(2500) thành assertNotNull không sửa được bug. Sửa mapper/fixture/contract và giữ assertion semantic mạnh.

### 28.12. Coi test không chạy là PASS

Nếu CI chỉ compile nhưng Gradle integrationTest chưa được cấu hình hoặc skipped do Docker, không có evidence về HTTP/DB integration. Report **NOT_RUN/FAIL_SETUP**, không green release gate.

### 28.13. Giữ response headers/body không giới hạn

Một provider có thể gửi JSON hàng chục MB hoặc HTML lỗi rất lớn; nếu adapter buffer toàn bộ, CI runner có thể OOM. Đặt giới hạn response body, streaming/codec policies và không log toàn bộ response khi error. Một test dedicated có thể kiểm tra oversized body bị từ chối theo limit.

### 28.14. Tin retry count là business exactly-once

HTTP attempts=1 không chứng minh commit ở provider; attempts=2 cũng không nhất thiết tạo hai business effects. Với mutation, assert **unique remote operation/ledger entry + payload equality + idempotency key**, không chỉ count phương thức hoặc socket.

### 28.15. Dùng hardcoded status mapping từ provider mà không có contract

Provider A trả 404 nghĩa không có quote, provider B trả 404 vì API endpoint đổi, provider C trả 409 với errorCode RATE_LIMIT. Một status-only mapping thiếu error-envelope contract có thể sai. Phải ghi rõ giả định và test provider-specific rules thay vì copy classifier giữa các adapters.

### 28.16. Nới timeout sau một lần CI fail mà không đo nguyên nhân

Một read timeout trên CI có thể do runner CPU throttle, DNS, connection pool saturation, server stub queue sai hoặc app deadlock. Nới tất cả lên 30s che triệu chứng và làm pipeline lâu hơn. Thu timeline, requestId, attempts, pool metrics rồi sửa đúng boundary.

## 29. Lộ trình thực hành end-to-end: triển khai có thứ tự

### 29.1. Bước 1 — Chốt hợp đồng HTTP

~~~text
Operation: GET /v1/quotes
Query: sku, quantity
Headers: X-Tenant-Id, X-Correlation-Id, Accept
Success: 200 + quoteId + shippingMinorUnits + currency
Non-retryable: 400/401/403/404/409/422/500
Retryable: 429/502/503/504, selected transient I/O
Max total attempts: 3
Backoff: 50ms, 100ms, cap=500ms
Retry-After: do not retry earlier than requested
Budget before retries: 5s
No production calls in tests
~~~

**Deliverable:** Một bảng đủ rõ để viết positive/negative assertions mà không đoán semantics.

### 29.2. Bước 2 — Viết domain port và typed errors

Tạo ShippingQuotePort, ShippingQuote, QuoteFailure và QuoteWireResponse theo mục 6. Unit tests phải xác nhận:

- Input thiếu tenant/sku/correlationId hoặc quantity <= 0 bị từ chối trước network.
- Response thiếu amount/currency không bị coi là quote=0.
- Provider 401 là dependency-authentication failure.
- Domain port không phụ thuộc HTTP library.

### 29.3. Bước 3 — Dựng MockWebServer per test

Khởi động port động, inject server.url vào RestClient và dùng recording sleeper/ticker. Test S01 xác minh GET, path, query values đã encode, headers và DTO. Shutdown server đúng lifecycle, không share mutable response queue giữa parallel tests.

### 29.4. Bước 4 — Bổ sung retry và response errors

~~~text
503 → 200         : success after one retry
503 → 503 → 503   : fail after three total attempts
429 Retry-After 2 → 200
429 Retry-After 120 : fail without early retry
502 → 200
504 → 200
400/401/403/404/409/422/500 : fail without retry
200 malformed/missing/negative amount : protocol failure
204 or 200 text/html : protocol failure
~~~

Assert số attempts ở adapter policy test, không ngủ sau attempt cuối; đừng relax assertion business để test xanh.

### 29.5. Bước 5 — Mô phỏng I/O faults

Tạo test riêng cho response-header delay vượt read timeout, NO_RESPONSE, disconnect phù hợp client version và interrupt. Đặt per-request timeout và JUnit safety timeout. Connect timeout cần controlled dialer/fault proxy chứ không suy từ MockWebServer đang lắng nghe loopback.

### 29.6. Bước 6 — Kiểm chứng Spring wiring

Sử dụng @SpringBootTest và @DynamicPropertySource: real ShippingQuoteHttpAdapter bean, MockWebServer URL động, timeout/retry configuration đúng profile và context lifecycle phù hợp. Tránh test vô tình gọi provider production.

### 29.7. Bước 7 — Kiểm chứng transaction PostgreSQL

Dùng Testcontainers + fixture tenant/SKU mới:

- Provider 503 ba lần → API 503 code phù hợp, stock không đổi, reservation/outbox bằng 0.
- Provider 503 rồi 200 → một reservation, quoteId đúng, stock giảm đúng, một outbox event.
- Replay same requestId/payload → không double decrement.
- Same key/different payload → conflict thay vì tạo operation mới.

Đọc authoritative database state sau service commit, không chỉ verify repository method calls.

### 29.8. Bước 8 — Fault sau remote commit

Provider giả có journal theo idempotency key, gửi response lỗi do mất mạng sau khi ghi effect, client retry/lookup bằng **cùng key và payload**. Assert một unique remote effect, cùng receipt ID. Nếu không hỗ trợ status lookup/idempotency, report UNKNOWN và reconcile, không tự động retry POST mù.

### 29.9. Bước 9 — CI evidence

~~~text
Unit policy tests executed > 0
Adapter HTTP tests executed > 0
Spring context tests executed > 0
PostgreSQL Testcontainers tests executed > 0
Required assertions passed
No unexpected retries/timeouts
JUnit XML belongs to current run
MockWebServer and Docker resources cleaned
No secrets in logs or artifacts
~~~

Nếu Docker không có, suite PostgreSQL là **BLOCKED/NOT_RUN**, không phải PASS. Nếu bất biến nghiệp vụ sai, kết quả là **FAIL_TEST** và phải giữ failure evidence.

### 29.10. Tiêu chí hoàn tất

Học viên phải giải thích được:

1. Vì sao MockWebServer là real TCP integration dù provider là giả.
2. Vì sao connect timeout khác read timeout và HTTP 504.
3. Vì sao maxAttempts=3 chỉ cho hai retries.
4. Vì sao Retry-After dài hơn budget thì không retry sớm.
5. Vì sao POST timeout sau commit không có nghĩa rollback.
6. Vì sao API 503 vẫn phải kiểm tra PostgreSQL chưa bị ghi một phần.
7. Vì sao CI report không có test executed là NOT_RUN.

## 30. Bài tập mở rộng và đáp án định hướng

### Bài tập A — HTTP request contract không bị phụ thuộc thứ tự query parameters

Provider nhận:

~~~http
GET /v1/quotes?quantity=2&sku=SKU-42
X-Tenant-Id: tenant-it
Accept: application/json
~~~

Yêu cầu:

1. Viết JUnit + MockWebServer assert method GET, path và từng query value đã decode.
2. Đổi thứ tự hai query params; test vẫn phải PASS nếu provider không yêu cầu canonical URL ordering.
3. Thêm SKU chứa slash, space và ampersand; test phải kiểm tra giá trị không bị tách thành tham số mới.
4. Thử bỏ X-Tenant-Id; test phải FAIL.
5. Đề xuất một test riêng khi URL canonical bytes được dùng làm đầu vào HMAC signature.

**Đạt:** Assert semantics của request đúng contract, không so toàn bộ raw URI chỉ vì implementation hiện tại tạo ra thứ tự đó.

### Bài tập B — 503 rồi 200

MockWebServer enqueue 503, rồi JSON 200. Viết test kiểm tra:

- Quote domain amount=2500, currency=USD, quoteId đúng.
- Server đã nhận đúng hai HTTP requests.
- Adapter quyết định đúng một backoff 50ms.
- Không có lần retry thứ ba sau success.
- Không in raw provider error body chứa tokens.

**Đạt:** Vừa có outbound TCP evidence vừa xác minh đúng policy.

### Bài tập C — Hết retry budget

Provider trả 503 ba lần:

~~~text
maxAttempts=3
baseDelay=50ms
maxBackoff=500ms

Expected:
  attempts=3
  backoff decisions=[50ms,100ms]
  terminal Kind.UPSTREAM_UNAVAILABLE
~~~

Yêu cầu viết test không có lần thứ tư và không đợi thêm sau attempt cuối. Thử đổi maxAttempts=1 rồi diễn giải kết quả.

**Đạt:** Không nhầm retries count với total attempts.

### Bài tập D — Retry-After lớn hơn caller budget

Provider:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 120
~~~

Caller chỉ còn 5 giây. Hãy thiết kế policy:

- Không gọi lại sau 500ms chỉ vì maxBackoff=500ms.
- Không treo thread 120 giây rồi timeout CI.
- Trả typed failure/budget-exhausted cho caller theo public error contract.
- Ghi log attempts, remaining budget và server delay nhưng không in credentials.

**Đạt:** Server minimum delay và local budget không mâu thuẫn; chọn dừng thay vì retry sớm.

### Bài tập E — 401 từ provider và 401 của user

Shipping API key hết hạn, upstream trả 401. User đã đăng nhập hợp lệ vào reservation API.

Hãy:

1. Assert adapter Kind.AUTHENTICATION, upstreamStatus=401.
2. Assert adapter không retry.
3. Thiết kế public response của API là một dependency failure theo contract, không buộc user logout.
4. Kiểm tra logs không chứa Authorization bearer token.
5. Nêu hành động vận hành: alert credential rotation và verify sandbox token scope.

**Đạt:** Tách principal của user khỏi identity của service khi gọi provider.

### Bài tập F — 200 nhưng payload sai

Thử lần lượt:

~~~json
{"quoteId":"q-1","currency":"USD"}
~~~

~~~json
{"quoteId":"q-1","shippingMinorUnits":-1,"currency":"USD"}
~~~

~~~json
{"quoteId":"","shippingMinorUnits":2500,"currency":"USD"}
~~~

~~~html
<html>maintenance</html>
~~~

Yêu cầu adapter trả Kind.PROTOCOL và không tự retry chỉ vì parse/validation lỗi. Nêu tại sao dùng primitive long cho wire amount có thể che missing field.

**Đạt:** HTTP 200 không được đồng nhất với business quote hợp lệ.

### Bài tập G — Read timeout và connect timeout

Yêu cầu:

1. MockWebServer delay headers 1500ms trong khi HTTP read timeout 350ms.
2. Dùng @Timeout(6) làm safety cap, assert Kind.TRANSPORT.
3. Không assert wall-clock chính xác 350ms trên CI.
4. Tạo một test connect timeout bằng controlled fault proxy/dialer thay vì IP Internet tùy ý.
5. Phân biệt HTTP 504 status với client IOException timeout.

**Đạt:** Fault injection đúng lớp và không làm test treo.

### Bài tập H — Spring ApplicationContext cache và server port cũ

Hai test classes tạo hai MockWebServer port động nhưng dùng Spring TestContext cache. Class A kết thúc và shutdown server, class B sử dụng cached RestClient URL của A.

Yêu cầu:

- Thu context identity, server start/stop timestamps và configured base URL.
- Thiết kế HTTP server lifecycle cùng context hoặc @DirtiesContext có chủ đích.
- Không thay URL cố định localhost:8080.
- Không cho tests parallel dùng chung FIFO response queue.
- Chạy lại minimal A→B reproduction.

**Đạt:** Sửa lifecycle coupling, không chỉ tăng connect timeout.

### Bài tập I — 503 không được làm ghi một phần database

Given stock=5, POST reservation qty=2, provider 503 ba lần:

~~~text
Expected public status=503
Expected business code=SHIPPING_QUOTE_UNAVAILABLE
reservation rows for requestId=0
outbox rows for requestId=0
stock after=5
~~~

Hãy sử dụng MockMvc/Spring TestContext/PostgreSQLContainer và queries theo tenant/requestId để kiểm chứng. Giải thích vì sao chỉ assert HTTP 503 chưa đủ và vì sao không dùng @Transactional trên test method để giả commit/rollback của worker thread.

**Đạt:** Có authoritative state evidence sau response.

### Bài tập J — 503 rồi 200 commit đúng một lần

Provider trả 503 rồi quote hợp lệ USD 2500. Test:

- HTTP reservation trả 201.
- DB có đúng một row và quoteId của provider.
- Stock từ 5 còn 3.
- Outbox có đúng một event intent theo requestId.
- Nếu client replay cùng key, không double decrement.
- Nếu same key khác payload, phải conflict.

**Đạt:** Tương tác HTTP retry được kết nối với dữ liệu business đúng.

### Bài tập K — POST charge đã commit, response bị mất

Mock provider journal ghi charge K sau request đầu nhưng socket bị cắt. Adapter định gửi lại:

1. Chứng minh timeout không tương đương rollback.
2. Retry với **cùng idempotency key và canonical payload** hoặc lookup operation status.
3. Assert uniqueCharges=1 và receipt ID ổn định.
4. Nếu provider không hỗ trợ idempotency, báo UNKNOWN và reconcile.
5. Kiểm tra provider body có cùng amount/currency/owner qua các attempts.

**Đạt:** Không double charge khi response đầu bị mất.

### Bài tập L — Phân biệt lỗi hạ tầng với lỗi adapter

CI có các kết quả:

~~~text
Run 1: No valid Docker environment
Run 2: PostgreSQLContainer started, Spring migration failed
Run 3: MockWebServer 429, adapter ignored Retry-After
Run 4: JUnit XML exists but executed tests=0
Run 5: HTTP 503 + stock decreased despite no receipt
~~~

Yêu cầu:

- Phân loại FAIL_INFRA, FAIL_SETUP, FAIL_TEST, NOT_RUN.
- Với mỗi run ghi **first failed boundary** và evidence cần thu.
- Không sửa Run 3 bằng cách tắt Retry-After assertion.
- Không gọi Run 4 PASS vì Gradle BUILD SUCCESSFUL.
- Không công bố toàn bộ business integration PASS chỉ vì Run 1–2 đã được fix.

**Đạt:** Có runbook điều tra, regression test và báo cáo có thể kiểm toán.

### Bài tập M — Backpressure và retry storm

Giả sử 500 clients cùng gặp 429, provider yêu cầu Retry-After=2:

~~~text
500 initial attempts
up to 1000 retries if maxAttempts=3
potential synchronized burst after 2 seconds
~~~

Thiết kế bulkhead/rate limiter/jitter sau minimum delay và overall request budgets. Viết một concurrency integration test dùng Dispatcher theo correlation ID, thu mọi Future result, đợi executor termination; không assert cụ thể thread nào được success.

**Đạt:** Không bỏ sót exception hoặc cancellation trong concurrent callers, không tạo retry storm vô hạn.

### Bài tập N — Kiểm chứng adapter refactor từ RestClient sang WebClient

Team đổi implementation nhưng public ShippingQuotePort contract giữ nguyên:

- Test business quote value/status/kind/error vẫn phải có thể reuse.
- Wire contract test method/path/query/headers vẫn đúng.
- Tests gắn với implementation-specific blocking thread count có thể cần tách.
- WebClient reactive retry dùng số retries khác semantics với maxAttempts; cập nhật policy test tương ứng.
- Chứng minh không gọi block() trên Reactor event loop.

**Đạt:** Contract không bị phụ thuộc tên HTTP client, nhưng resilience semantics vẫn được kiểm tra đầy đủ.

## 31. Checklist kiểm tra bài thực hành trước khi merge

### 31.1. Contract HTTP outbound

- [ ] HTTP method/path đúng theo provider contract.
- [ ] Query parameter values được encode an toàn; không nối URL bằng string không kiểm soát.
- [ ] Test không pin thứ tự query parameters khi provider không hứa thứ tự đó.
- [ ] X-Tenant-Id/X-Correlation-Id được gửi đúng scope và không lộ qua logs.
- [ ] Accept/Content-Type được kiểm tra theo schema contract.
- [ ] 200 response được validate quoteId, amount, currency; không chỉ notNull.
- [ ] Missing/null/negative/invalid payload bị coi là protocol failure.
- [ ] Unexpected 204, 3xx, HTML hoặc malformed JSON không trở thành success giả.
- [ ] Nếu provider có error envelope, errorCode được parse/validate riêng.
- [ ] Response size/body limits và safe redaction được xem xét.
- [ ] Client không tự follow redirect sang host khác mà bỏ qua security policy.

### 31.2. Timeout và retry

- [ ] Phân biệt connect timeout, read/response timeout, disconnect và HTTP 504.
- [ ] Có timeout per connection/request, không có I/O chờ vô hạn.
- [ ] Nếu yêu cầu hard overall deadline, có deadline/cancellation thực sự bao trùm HTTP call.
- [ ] maxAttempts được định nghĩa rõ là tổng số requests/attempts ở tầng adapter.
- [ ] Có test 503→200 và 503 exhaustion.
- [ ] Có test 429 với Retry-After seconds và HTTP-date.
- [ ] Không retry trước Retry-After minimum; nếu không đủ budget thì dừng.
- [ ] Invalid Retry-After được xử lý theo policy rõ, không tạo hot loop.
- [ ] 400/401/403/404/422/500 được phân loại đúng chính sách; không blanket retry.
- [ ] Protocol/decoding failure không tự retry như transient transport.
- [ ] UnknownHost/TLS certificate errors không bị xem là lỗi transient bình thường.
- [ ] InterruptedException restore interrupt flag, không bị nuốt.
- [ ] Backoff/jitter được test bằng injected clock/sleeper hoặc virtual time.
- [ ] Không assert exact wall-clock delay trên shared CI runner khi không có SLA đo chuẩn.
- [ ] Không sleep sau attempt cuối hoặc retry sau successful response.
- [ ] Các tầng retry (HTTP client, adapter, service, gateway) không nhân số attempts ngoài dự kiến.
- [ ] Retry storm được giới hạn bằng concurrency/bulkhead/circuit/rate policy khi cần.

### 31.3. MockWebServer/WireMock fixture

- [ ] Fake server thật sự lắng nghe TCP, adapter HTTP client thật được dùng.
- [ ] Server dùng port động và test lấy đúng base URL.
- [ ] @BeforeEach/@AfterEach hoặc server lifecycle theo Spring context được quản lý.
- [ ] Response queue không bị parallel tests tiêu thụ chéo.
- [ ] Dispatcher có state riêng theo testRunId/correlation ID nếu dùng chung server.
- [ ] Các tests fault injection không làm server/socket bị leak.
- [ ] Khi simulate disconnect, hiểu client có thể transparent retry.
- [ ] Tests kiểm tra request method/path/query/header và response semantics.
- [ ] Không in raw RecordedRequest nếu chứa Authorization hoặc PII.
- [ ] Static MockWebServer được dừng đúng thời điểm để không phá context cache.
- [ ] Không coi localhost bên trong JVM container là localhost của stub container khác.

### 31.4. Spring TestContext và ứng dụng

- [ ] ShippingQuotePort được inject với implementation thật trong app integration tests.
- [ ] Dynamic test property thay production base URL bằng fake server URL.
- [ ] Không có test gọi production API vô ý.
- [ ] Bean RestClient/request factory dùng timeout đúng profile.
- [ ] Không dùng test-managed @Transactional để che commit từ server/worker thread.
- [ ] HTTP call không giữ PostgreSQL row lock xuyên suốt retry dài.
- [ ] @Transactional được gọi qua Spring proxy, không self-invocation vô tình.
- [ ] Context caching không giữ RestClient trỏ server đã stop.
- [ ] @DirtiesContext chỉ áp dụng khi thực sự cần thay đổi resource/context lifecycle.
- [ ] Public API response không lộ raw provider error/token/internal trace.
- [ ] Application security/tenant isolation không bị tắt chỉ vì dùng stub.
- [ ] Resource ownership/test fixture namespace riêng khi chạy parallel.

### 31.5. PostgreSQL/Testcontainers/side effects

- [ ] PostgreSQLContainer dùng image version đã duyệt, Docker daemon accessible.
- [ ] Dynamic JDBC URL, username/password lấy đúng từ container.
- [ ] Migrations thật chạy trước test; không dùng H2 thay PostgreSQL khi cần SQL semantics.
- [ ] Seed tenant/SKU/testRunId/stock được commit trước operation.
- [ ] Provider failure trả API error đúng contract.
- [ ] Stock không đổi khi quote thất bại; reservations/outbox rows bằng 0.
- [ ] 503→200 quote success dẫn đến một reservation, stock giảm đúng và quoteId khớp DB.
- [ ] Unique tenant/requestId và guarded stock update hoạt động trong transaction.
- [ ] Same key/same payload replay không double decrement.
- [ ] Same key/different payload bị conflict.
- [ ] Không có partial side effect Kafka/outbox khi transaction rollback.
- [ ] Queries assert theo tenant/requestId; không COUNT(*) toàn shared schema.
- [ ] Cleanup child-parent rows thuộc test, không TRUNCATE toàn DB dùng chung.
- [ ] Async workers/consumers đạt checkpoint hoặc dừng trước cleanup.

### 31.6. Idempotency và unknown outcomes

- [ ] GET quote retries chỉ khi provider semantics cho phép.
- [ ] POST mutation không retry mù khi client timeout.
- [ ] Idempotency key và canonical payload giữ nguyên qua retries.
- [ ] Remote journal/ledger effect được assert unique, không chỉ số HTTP requests.
- [ ] Duplicate key/payload mismatch bị conflict.
- [ ] Nếu provider có status lookup, reconciliation được kiểm tra.
- [ ] Nếu không xác định remote outcome, báo UNKNOWN/INCONCLUSIVE theo policy.
- [ ] Response dropped sau remote commit có một regression test.
- [ ] Caller không tự coi IOException là server rollback.

### 31.7. CI, security và evidence

- [ ] Adapter-only tests và DB integration suites được chạy qua task thực sự tồn tại.
- [ ] Required suites/cases executed > 0; skipped/NOT_RUN không bị gắn PASS.
- [ ] Image/OS/JDK/Testcontainers/OkHttp/WireMock versions tương thích và ghi nhận được.
- [ ] Network topology đúng cho JVM→MockWebServer và JVM→PostgreSQL mapped ports.
- [ ] JUnit XML/HTML artifacts thuộc current run, có assertion failure/root cause.
- [ ] Test failure không bị che bằng artifact upload success hoặc continue-on-error.
- [ ] Logs có correlationId, attempt/status/kind/duration mà không lộ secrets.
- [ ] Metrics tags không chứa requestId/SKU/high-cardinality sensitive data.
- [ ] HTTP/network timeouts có safety bounds, không treo CI.
- [ ] Test errors được phân loại FAIL_TEST/FAIL_INFRA/FAIL_SETUP/NOT_RUN/INCONCLUSIVE.
- [ ] No production credentials; private registry secrets có scope/rotation nếu cần.
- [ ] Không chạy untrusted PR trên Docker privileged host có production secrets.
- [ ] MockWebServer, Testcontainers, executors và test resources cleanup đúng ownership.
- [ ] Chỉ công bố những ranh giới thực sự được kiểm tra; không gọi stub test là live provider certification.

### 31.8. Câu hỏi tự đánh giá trước code review

1. Nếu 503 trở thành 404, test có phát hiện adapter đã retry sai không?
2. Nếu provider trả 200 với amount âm, test có bị đỏ không?
3. Nếu Retry-After tăng lên 120s nhưng budget còn 5s, có xảy ra retry sớm không?
4. Nếu response HTTP bị mất sau remote commit, có cơ chế không double business effect không?
5. Nếu HTTP status 503 đúng nhưng PostgreSQL stock giảm, test có phát hiện không?
6. Nếu MockWebServer chạy chung giữa hai tests parallel, response queue có bị trộn không?
7. Nếu CI không chạy integrationTest vì Docker unavailable, pipeline có hiển thị NOT_RUN không?
8. Nếu đổi RestClient sang WebClient mà contract giữ nguyên, những assertions nào nên tiếp tục đúng?

Nếu không trả lời được câu hỏi nào, hãy bổ sung **bằng chứng quan sát** tại boundary liên quan trước khi coi bài thực hành hoàn tất.

## 32. Tổng kết: HTTP adapter integration testing kiểm chứng điều gì?

~~~mermaid
flowchart TD
    A[Provider HTTP contract] --> B[Real HTTP adapter + client]
    B --> C[MockWebServer/WireMock over TCP]
    C --> D{Response scenario}
    D -->|200 valid| E[Validate semantic quote]
    D -->|400/401/403/404| F[Typed non-retryable]
    D -->|429/502/503/504| G[Bounded retry / Retry-After]
    D -->|Read/connect failure| H[Transport categorization]
    D -->|Invalid JSON/body| I[Protocol failure]
    E --> J[Spring service boundary]
    F --> J
    G --> J
    H --> J
    I --> J
    J --> K[(PostgreSQL transaction readback)]
    K --> L[JUnit XML + sanitized CI evidence]
~~~

**Tóm lại**, một bộ integration test HTTP adapter tốt không chỉ gọi một method rồi assert DTO trả về. Nó phải **đi qua HTTP client thật và TCP server giả lập có kiểm soát**, xác minh request/response contract, phân biệt **HTTP status với transport exceptions**, mô phỏng **timeout và retry có giới hạn**, và không lẫn **response 200 nhưng body sai** với thành công nghiệp vụ.

Từ góc nhìn resilience, hãy ghi rõ **max total attempts**, connect/read timeouts, backoff, Retry-After, deadline/cancellation và những mã lỗi không nên retry. Không gửi request sớm hơn thời gian provider yêu cầu khi bị 429; nếu budget không đủ, dừng có phân loại. Khi triển khai mutation như POST thanh toán, **client timeout không chứng minh provider rollback**: giữ cùng idempotency key/payload hoặc reconciliation, rồi assert **unique business effect**.

Từ góc nhìn kiểm thử tích hợp toàn ứng dụng, lỗi báo giá phải được đối chiếu với **PostgreSQL stock, reservation rows và outbox đã commit/rollback thật** qua Spring TestContext và Testcontainers. HTTP 503 đúng nhưng stock giảm là regression nghiêm trọng. MockWebServer/WireMock là dependency test đôi hợp lệ, nhưng cần phân biệt ranh giới đã kiểm tra với live provider/TLS/network production.

**Nguyên tắc chốt:** Mỗi failure simulation phải có giả thuyết rõ, request identity rõ, timeout hữu hạn, assertion đúng contract, evidence độc lập và cleanup an toàn. Không làm test xanh bằng cách retry vô hạn, nuốt exceptions, tăng sleep tùy ý hoặc bỏ qua database state. Đó là cách xây **bộ kiểm thử HTTP adapter đáng tin cậy, ổn định trong CI và có thể bảo trì khi thay đổi implementation**.
