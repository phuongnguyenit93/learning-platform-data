# Kiểm thử timeout khi xác minh opaque access token qua introspection

**Tình huống thực tế.** Orders API dùng **opaque access token** của OAuth 2.0. Khi token chưa có trong cache hợp lệ, **Resource Server (RS)** gọi **Authorization Server (AS)** qua **Token Introspection (RFC 7662)**. Thông thường AS phản hồi trong 30–50 ms. Một ngày, AS bị chậm: TCP kết nối được, request đã gửi, nhưng response không đến trong năm giây. Một số client chờ vô hạn; một số được trả lỗi; vài request khác lại được cấp quyền từ bản ghi `active:true` hết hạn. Hệ thống còn tự retry quá nhiều lần, chiếm hết connection pool.

Đây không chỉ là bài toán hiệu năng. Với OAuth, một RS **không thể kết luận token còn hiệu lực chỉ vì AS đang không trả lời**. Nếu fail open, attacker có thể trình token đã revoke để lấy dữ liệu khi AS outage. Nếu code biến timeout thành `active:false` rồi negative-cache hàng giờ, người dùng hợp lệ bị từ chối sau khi AS đã phục hồi. Nếu trả `403 insufficient_scope` cho timeout, client tưởng mình thiếu quyền thay vì hệ thống đang lỗi.

Bài **“Kiểm thử timeout”** thuộc chương **Testing opaque token**, mô-đun **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Mục tiêu là thiết kế và kiểm thử chính xác thời hạn chờ trong luồng RS → AS, kết hợp scope, audience, expiration, revocation, caching và khả năng chịu lỗi. Ví dụ dùng Java 17+, Spring Boot 3.x / Spring Security 6.x, Reactor, mock AS, Redis và controlled network faults. Tất cả token/URL/credentials đều là synthetic fixtures; ví dụ code cần điều chỉnh theo phiên bản framework trước khi dùng production.

> **Bất biến bảo mật:** **Timeout không chứng minh token hợp lệ, cũng không chứng minh token đã revoke hoặc thiếu scope.** Nếu RS không có phản hồi introspection đáng tin và không có bản cache đủ mới được chính sách cho phép, **không tạo authenticated principal và không chạy nghiệp vụ**. “Fail closed” nói về quyết định quyền truy cập; HTTP status cho dependency timeout phải được thiết kế và kiểm thử riêng.

## 1. Timeout nằm ở đâu trong luồng OAuth?

```mermaid
sequenceDiagram
    autonumber
    participant C as Client / BFF
    participant R as Orders Resource Server
    participant K as Token cache and deny overlay
    participant A as Authorization Server

    C->>R: POST /api/orders with Bearer T
    R->>K: Lookup trusted metadata for T
    K-->>R: Cache miss / expired
    R->>A: POST /oauth2/introspect (RFC 7662)
    Note over A: Connection established but AS response stalls
    R--xA: Timeout / request cancelled
    R->>R: Do not construct Authentication
    R-->>C: Configured dependency failure response
    Note over R: No order persisted, no scope/tenant bypass
```

### 1.1. RFC 7662 request

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Authorization: Basic <SYNTHETIC_RS_CLIENT_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_SYNTHETIC_TOKEN&token_type_hint=access_token
```

RS phải sử dụng endpoint HTTPS cấu hình đáng tin, xác thực với AS bằng caller identity được cấp phép, truyền token trong form body, **không ghi raw Bearer token, Basic secret hoặc đầy đủ introspection response vào logs**. `token_type_hint` chỉ là gợi ý; không khiến refresh token trở thành access token.

### 1.2. Đối chứng khi AS khỏe

```json
{
  "active": true,
  "sub": "synthetic-user",
  "client_id": "orders-client",
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "exp": 1893456000
}
```

AS cũng có thể trả:

```json
{"active": false}
```

**HTTP 200 + `active:false` là kết luận token inactive**, không phải network timeout hay HTTP dependency error. Hãy giữ hai trường hợp này làm positive/negative control để kiểm chứng test harness.

### 1.3. Opaque token khác JWT ở nơi kiểm chứng

| Khía cạnh | Opaque AT qua RFC 7662 | JWT access token verify offline |
| --- | --- | --- |
| Xác minh hiệu lực | RS thường cần introspection hoặc trusted cached metadata | RS xác minh chữ ký, issuer, aud, exp từ JWT |
| Khi AS introspection timeout | Không có kết luận mới về token | Signature verification không cần call introspection |
| Revocation sớm | AS có thể trả inactive, cache cần đồng bộ | Offline JWT cần denylist/epoch/short lifetime để revoke sớm |
| Audience/scope | Metadata từ trusted AS → RS policy | Signed claims → RS policy |
| Caching | TTL, freshness, deny overlay | Verification/JWK caching có rủi ro riêng |
| Sender binding | Vẫn cần verify DPoP/mTLS proof | Vẫn cần verify proof nếu profile yêu cầu |

Không thay opaque token bằng JWT chỉ vì AS timeout mà bỏ qua mô hình revocation, audience và client trust.

## 2. Những loại timeout phải phân biệt

```mermaid
flowchart LR
    A["Client -> RS<br/>inbound deadline"] --> B["Connection pool<br/>acquire"]
    B --> C["DNS resolution"]
    C --> D["TCP connect"]
    D --> E["TLS handshake"]
    E --> F["Write introspection form"]
    F --> G["Wait response headers"]
    G --> H["Read response body"]
    H --> I["Parse + verify JSON"]
    I --> J["Validate audience, exp, scope"]
```

| Loại | Lúc xảy ra | Fault injection | Assertion |
| --- | --- | --- | --- |
| Pool-acquire timeout | Chờ connection từ pool | Exhaust pool; block existing calls | Không queue vô hạn, fail closed |
| DNS resolution delay | Resolve AS hostname | Resolver stub/controlled DNS fault | Không đổi sang host không tin cậy |
| Connect timeout | Thiết lập TCP | Blackhole/drop ở test proxy | Bounded wait, no principal |
| TLS handshake timeout | TCP kết nối nhưng handshake kẹt | Fake TLS endpoint stall | Không disable TLS verification |
| Write timeout | Gửi request body bị nghẽn | Network toxic/write throttling | Không leak token, bounded |
| Response/header timeout | AS chưa gửi headers | Mock AS headers delay | Deadline hoạt động |
| Read/idle timeout | Headers xong, body dừng | Body delay/partial body | Không tin HTTP 200 thiếu JSON hoàn chỉnh |
| Whole-operation timeout | Tổng retries + backoffs + I/O | Outer deadline | Bound toàn bộ authentication |
| Inbound client timeout | Browser/gateway ngắt trước RS | Cancel request | Không tạo principal/side effect từ late response |
| Redis/deny lookup timeout | Không kiểm tra được cache state | Pause Redis | Không dùng stale positive trái policy |
| AS→DB timeout | AS không lấy được authoritative token state | Fault AS data store | AS không fabricate `active:true` |

**Connection refused** xảy ra nhanh không đồng nghĩa **connect timeout**. **HTTP 503 từ AS** là một HTTP response lỗi, không đồng nghĩa read timeout. **HTTP 504 từ gateway** có thể xuất hiện dù socket bên RS chưa hết timeout. Test phải xác định **timeout ở boundary nào**.

### 2.1. Partial body là một security test

Mock AS gửi headers 200 nhưng body bị ngắt:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":
```

Nếu code chỉ nhìn HTTP 200 để tạo principal, đó là lỗi. RS chỉ tin một **introspection response đã nhận đầy đủ, parse đúng schema**, có `active` boolean và metadata đã kiểm tra theo AS–RS contract.

### 2.2. TLS failure không được “sửa” bằng trust-all

Certificate mismatch, unknown CA và handshake failure phải bị fail closed. Không bật HTTP fallback, không bỏ kiểm tra hostname và không chấp nhận response từ một alternate AS URL do client header cung cấp.

## 3. Error semantics: timeout khác token bị revoke

```text
A. AS confirms active=true + valid token context
   -> May construct principal and continue authorization.

B. AS confirms active=false
   -> Invalid token: deny (usually 401 invalid_token).

C. No trusted conclusion due to timeout/AS outage
   -> Fail closed, dependency error according to API mapping.
```

| Kết quả | Có bằng chứng? | Quyết định auth | HTTP mapping thường gặp |
| --- | --- | --- | --- |
| RFC 7662 `200 active:true`, đúng issuer/aud/exp | Có | Tiếp tục scope/domain checks | 2xx hoặc domain status |
| RFC 7662 `200 active:false` | Có: inactive | Deny | 401 `invalid_token` |
| `active:true`, thiếu `orders.write` | Token valid nhưng scope thiếu | Deny scope | 403 `insufficient_scope` |
| `active:true`, sai audience | Không hợp lệ cho RS | Deny | 401/403 tùy contract |
| AS HTTP 401 vì RS secret sai | Không có kết luận token | Fail closed | Dependency/integration failure |
| AS HTTP 429 | Không | Bounded retry / deny | Dependency status |
| AS HTTP 503 | Không | Bounded retry / deny | Thường 503 |
| Connect/read timeout | Không | Fail closed | Có thể 503/504 |
| JSON body invalid/truncated | Không | Fail closed | Protocol/dependency failure |
| Trusted deny marker của token revoked | Có: revoked | Deny | Thường 401 invalid_token |
| Cached positive expired + AS timeout | Không đủ mới | Fail closed | Dependency status |

**HTTP status bên ngoài phải được test**: Spring Security có thể wrap exception và dùng authentication entry point để trả 401; ứng dụng muốn phân biệt dependency 503 cần custom exception boundary/handler đúng filter-chain. Không tuyên bố Spring mặc định luôn trả 503 cho network timeout.

### 3.1. Fail closed không đồng nghĩa 401 mọi nơi

Một request có invalid token thường nhận `401`. Một request không được xác minh vì AS down có thể nhận `503` sau khi custom mapping. Dù chọn status nào, **không được cấp Authentication hoặc gọi business operation**.

### 3.2. Không negative-cache timeout

Sai:

```text
catch TimeoutException:
  negativeCache[token] = active:false, TTL=3600s
```

Token có thể vẫn active khi AS hồi phục. **Transient dependency failure** phải được theo dõi riêng với **authoritative negative state** `active:false`.

### 3.3. Timeout không có scope metadata

RS không thể trả `403 insufficient_scope` chỉ vì introspection không trả lời. Không có bằng chứng token active hoặc được cấp những scopes nào. Phân loại sai dẫn tới frontend xin quyền vô ích.

## 4. Mục tiêu kiểm thử: năm loại assertions

Một test timeout đạt chất lượng cần chứng minh:

1. **Safety:** Không cấp principal, không tăng privileges, không truy cập dữ liệu, không tạo order.
2. **Bounded latency:** Request kết thúc trong deadline cho phép, không giữ connection/thread mãi.
3. **Classification:** Timeout không bị gắn nhãn `active:false`, `insufficient_scope` hay sai issuer.
4. **Resource bounds:** Retry, pool, inflight, queue và AS QPS được giới hạn.
5. **Recovery:** AS hồi phục thì token hợp lệ hoạt động lại; không có lỗi cache/breaker vĩnh viễn.

### 4.1. Đừng chỉ assert status

Một test tích hợp nên có:

```text
Given:
  valid synthetic opaque token T
  AS intentionally delays introspection beyond deadline
When:
  client POSTs /api/orders with Authorization: Bearer T
Then:
  HTTP status is configured failure status
  no order-service invocation
  no database insert
  no authenticated principal from T
  AS calls <= retry policy budget
  response latency bounded
  no raw bearer token or RS client secret logged
```

Nếu controller đã ghi order rồi trả 503, test **phải fail**, dù HTTP status đúng.

### 4.2. Negative controls

Trong cùng suite:

- **Fast valid AS** trả `active:true` đúng aud/scope/exp → request có thể pass.
- **Fast invalid AS** trả `active:false` → deny 401, **không retry**.
- **Slow AS** → fail closed đúng deadline, **không** lưu token như inactive.
- **AS HTTP 503** → dependency error classification, có thể retry bounded.
- **Invalid JSON** → parser failure, không tạo principal.

Nếu case fast valid cũng fail, test timeout không chứng minh gì về timeout.

## 5. Chọn ngân sách thời gian trước khi thử

```text
Client/BFF budget:                     3,000 ms
Gateway total request budget:          2,500 ms
RS total request budget:               2,000 ms
RS authentication operation deadline:    800 ms
RS business work budget:               1,000 ms
Serialization/network margin:            200 ms
```

Đây là ví dụ giả định, không phải thông số mặc định. **Timeout của một HTTP attempt không phải tổng deadline**.

### 5.1. Tổng thời gian của retries

Với `n` attempts, `T_i` là thời gian attempt, `B_i` là backoff, `H` là overhead:

\[
T_{\mathrm{auth}}\approx\sum_{i=1}^{n}T_i+\sum_{i=1}^{n-1}B_i+H.
\]

Muốn giữ budget:

\[
T_{\mathrm{auth}}\leq D_{\mathrm{auth}}.
\]

Test phải kiểm tra retries **không reset tổng deadline**. Nếu mỗi retry chờ 800 ms, ba attempts đã vượt deadline 800 ms dù từng request timeout đúng.

### 5.2. Ví dụ phân bổ

```text
Authentication deadline = 800ms
Attempt #1 total budget = 300ms
Backoff #1 = 80ms ± jitter
Attempt #2 max budget = min(300ms, remainingDeadline)
Stop when no time remains / retry budget exhausted
```

DNS/TLS/connect/read có semantics chồng nhau tùy transport; đừng cộng giả định các phase bắt buộc chạy nối tiếp cho mọi keep-alive request. Dùng telemetry quan sát thực.

### 5.3. Deadline propagation

Nếu client/gateway chỉ còn 150 ms, RS không nên khởi động request introspection dài 2 giây rồi bỏ mặc inbound deadline. Sử dụng `min(configuredTimeout, remainingDeadline)` khi client/transport hỗ trợ và outer cancellation/deadline. Test cả trường hợp request đã gần hết hạn ngay tại lúc bắt đầu authentication.

### 5.4. Test tolerance thực tế

Đừng assert “trả trong đúng 300 ms”. CI có GC/scheduling/network overhead. Dùng upper bound có margin và metrics, kết hợp **virtual time** cho logic retry/operator để tránh flaky tests.

## 6. Test pyramid cho introspection timeout

| Tầng | Cách làm | Chứng minh | Không chứng minh |
| --- | --- | --- | --- |
| Unit | Fake delegate + controlled clock | Error classification, deadlines, no principal | TCP/TLS |
| Reactive virtual-time | Reactor StepVerifier | Timeout/retry operator, số subscription | HTTP client implementation |
| Component HTTP | MockWebServer/WireMock delays | Real client response timeout, parse behavior | Multi-region AS consistency |
| Spring integration | MockMvc/WebTestClient + real auth chain + mock AS | Error mapping, side effects, filter ordering | Production network mesh |
| Container integration | Toxiproxy/Testcontainers/network toxic | Connect stalls, pool exhaustion, outages | Every AS production quirk |
| Staging chaos | Controlled AS/Gateway/Redis faults | End-to-end SLO/metrics/runbook | Guaranteed proof for all races |

Mỗi test phải ghi rõ **timeout phase** mình kiểm tra. Không lấy một test `Thread.sleep` làm bằng chứng toàn diện cho connect, TLS và read deadlines.

### 6.1. Virtual time vs real time

- **Virtual time:** nhanh và ổn định cho operators/scheduled backoff/TTL nếu code cho phép inject scheduler/clock.
- **Real I/O mock server:** cần thiết để xác minh connect/read timeout thực sự.
- **Network faults:** cần cho DNS/TLS/pool/blackhole scenarios.
- **Production telemetry:** giúp chọn ngưỡng, không thay security tests.

## 7. Mock Authorization Server có kiểm soát

Dùng local **MockWebServer** hoặc WireMock cho HTTP introspection. Không dùng AS công khai hoặc host không thuộc quyền quản trị để mô phỏng timeout.

### 7.1. MockWebServer delay body

```java
import static java.util.concurrent.TimeUnit.SECONDS;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class IntrospectionTimeoutFixtureTest {
    private MockWebServer mockAs;

    @BeforeEach
    void start() throws Exception {
        mockAs = new MockWebServer();
        mockAs.start(); // ephemeral localhost port
    }

    @AfterEach
    void stop() throws Exception {
        mockAs.shutdown();
    }

    @Test
    void prepareBodyDelay() {
        mockAs.enqueue(
            new MockResponse()
                .setResponseCode(200)
                .addHeader("Content-Type", "application/json")
                .setBody("{\"active\":true}")
                .setBodyDelay(2, SECONDS)
        );

        // Wire the REAL HTTP introspector to
        // mockAs.url("/introspect").toString().
        // Configure read timeout shorter than 2 seconds,
        // send a real request, assert fail-closed/no side effect.
    }
}
```

Đoạn code mới **chuẩn bị fault**, chưa có assertion RS vì wiring phụ thuộc ứng dụng. `setBodyDelay` là response body delay, không chứng minh TCP connect timeout.

### 7.2. Delay headers

```java
mockAs.enqueue(
    new MockResponse()
        .setResponseCode(200)
        .addHeader("Content-Type", "application/json")
        .setBody("{\"active\":true}")
        .setHeadersDelay(2, TimeUnit.SECONDS)
);
```

Test response/header wait với deadline nhỏ hơn 2s. Kiểm tra transport thực vì các HTTP clients khác nhau có ngữ nghĩa read/response timeout khác nhau.

### 7.3. Incomplete JSON không phải active token

```java
mockAs.enqueue(
    new MockResponse()
        .setResponseCode(200)
        .addHeader("Content-Type", "application/json")
        .setBody("{\"active\":")
);
```

Phải fail closed do parse/schema error. Một HTTP 200 không đủ để tạo principal, kể cả AS “trả về thành công” ở transport layer.

### 7.4. Ghi nhận request và redaction

Mock HTTP server có thể capture method, path, headers và form body để assert:

```text
method = POST
path = /introspect
Content-Type = application/x-www-form-urlencoded
token = synthetic token T
RS caller authenticated as test client
```

Không log nguyên `RecordedRequest` vào CI: nó có thể chứa raw bearer token trong body và RS Basic credential trong header.

### 7.5. Blackhole kết nối khác refused

Test `ConnectException: connection refused` chỉ xác minh fast failure. Để kích hoạt TCP connect timeout, dùng **controlled network blackhole/packet drop** bằng Toxiproxy hoặc mô hình được phép. Không chọn arbitrary public IP vì DNS/proxy/network có thể trả lỗi khác và test trở nên flaky.

## 8. Spring MVC: HTTP client và timeout integration

### 8.1. Config connect/read timeouts

Spring `RestTemplate` có thể dùng một request factory cấu hình:

```java
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestTemplate;

public final class IntrospectionHttpClients {
    private IntrospectionHttpClients() {}

    public static RestTemplate shortTimeoutClient() {
        SimpleClientHttpRequestFactory requestFactory =
            new SimpleClientHttpRequestFactory();

        requestFactory.setConnectTimeout(200); // ms
        requestFactory.setReadTimeout(350);    // ms

        return new RestTemplate(requestFactory);
    }
}
```

**Lưu ý:** Factory này minh họa connect/read timeout, **không** có đầy đủ pool acquire/write/total deadline controls. Khi cung cấp custom `RestOperations` cho Spring Security introspector, phải giữ đúng Basic/mTLS caller auth, form serialization, JSON conversion, TLS và behavior của version. Không có một setter universal áp cho mọi Spring Security release.

### 8.2. Pseudocode deadline-aware introspection

```text
introspect(token, trustedContext, globalDeadline):
    remaining = globalDeadline.remaining()
    if remaining <= 0:
        failClosed(DEPENDENCY_DEADLINE)

    call configured AS with:
        pool acquire bound
        connect bound
        TLS handshake bound when supported
        response/read bound
        total timeout <= remaining

    on complete RFC 7662 JSON:
        require active boolean
        if active=false -> deny invalid_token
        validate issuer, audience, exp and token kind
        map ONLY verified scopes

    on timeout:
        no principal, no business side effect
        bounded retry only if classification permits
```

Không dùng `@Timeout` của JUnit làm production HTTP timeout. Nó chỉ giới hạn **thời gian chạy test**, không cấu hình socket deadlines cho ứng dụng.

### 8.3. Test thật qua Spring filter chain

```http
POST /api/orders HTTP/1.1
Host: api.orders.example
Authorization: Bearer opq_SYNTHETIC_VALID
Content-Type: application/json

{"itemId":"item-7"}
```

Mock AS delay response quá deadline. Assert:

```text
HTTP status matches documented dependency failure mapping
OrdersService.createOrder invocations == 0
OrderRepository.insert invocations == 0
No valid Authentication created
Actual AS HTTP request count <= retry limit
End-to-end latency bounded
No raw token or caller secret leaked
```

### 8.4. Đừng dùng `opaqueToken()` để “test timeout”

Spring Security Test `opaqueToken()` tạo principal giả được xác thực sẵn, thường bypass HTTP introspection. Nó hữu ích để kiểm tra `SCOPE_*` route authorization, nhưng **không** chứng minh RS gọi AS đúng, không chứng minh timeout hay HTTP caller auth.

### 8.5. Không “cứu” timeout bằng admin principal

```java
// PHẢN VÍ DỤ NGUY HIỂM:
try {
    return delegate.introspect(token);
} catch (Exception error) {
    return cachedAdminPrincipal();
}
```

Một timeout **không** chứng minh token active hoặc có authorities. Không tự sinh `SCOPE_orders.write`/`ROLE_ADMIN` để giữ availability.

### 8.6. Exception mapping trong Spring Security

Một exception khi xác thực có thể được entry point xử lý **trước controller**, nên `@ControllerAdvice` không nhất thiết map được lỗi. Nếu muốn trả 503 cho AS timeout, cần thiết kế classification và xử lý ở đúng filter chain/entry point, rồi xác minh bằng HTTP integration test. Không gắn mọi exception từ introspector là `401 invalid_token`.

---

## 9. Spring WebFlux: timeout và cancellation đúng cách

Spring WebFlux sử dụng `ReactiveOpaqueTokenIntrospector` để xác thực opaque access token trong reactive request pipeline. Reactor cho phép biểu đạt deadline và test logic bằng virtual time, nhưng **timeout operator không tự cấu hình TCP connect/TLS/connection pool**.

### 9.1. Minh họa wrapper bounded deadline

```java
import java.time.Duration;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.ReactiveOpaqueTokenIntrospector;
import reactor.core.publisher.Mono;

public final class DeadlineReactiveOpaqueTokenIntrospector
        implements ReactiveOpaqueTokenIntrospector {

    private final ReactiveOpaqueTokenIntrospector delegate;
    private final Duration deadline;

    public DeadlineReactiveOpaqueTokenIntrospector(
            ReactiveOpaqueTokenIntrospector delegate,
            Duration deadline
    ) {
        this.delegate = delegate;
        this.deadline = deadline;
    }

    @Override
    public Mono<OAuth2AuthenticatedPrincipal> introspect(String token) {
        return Mono.defer(() -> delegate.introspect(token))
            .timeout(deadline);
    }
}
```

Đây là ví dụ **chỉ giới hạn tổng thời gian chờ của một publisher**; chưa bao gồm typed exception mapping, metadata validation, cache, retry, connection-pool timeouts, KMS hoặc resource-scoped authorization. `delegate` phải là trusted reactive introspector thật, không phải một phương thức luôn return principal.

### 9.2. Kiểm thử virtual time với `StepVerifier`

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ReactorTimeoutContractTest {

    @Test
    void cannotReturnPrincipalAfterTimeout() {
        StepVerifier.withVirtualTime(() ->
                Mono.delay(Duration.ofSeconds(5))
                    .thenReturn("synthetic-principal")
                    .timeout(Duration.ofMillis(300))
            )
            .thenAwait(Duration.ofMillis(301))
            .expectError(TimeoutException.class)
            .verify();
    }
}
```

Test này kiểm chứng operator timeout bằng scheduler ảo, không thực sự mở socket đến AS và không chứng minh body read timeout trên WebClient.

### 9.3. Thứ tự operators thay đổi ý nghĩa

```java
// Each attempt has its own timeout:
Mono<Principal> perAttempt = source
    .timeout(Duration.ofMillis(300))
    .retryWhen(retrySpec);

// Entire operation, including all retries/backoffs:
Mono<Principal> global = source
    .retryWhen(retrySpec)
    .timeout(Duration.ofMillis(700));

// Both per-attempt and global guards:
Mono<Principal> both = Mono.defer(() -> source)
    .timeout(Duration.ofMillis(300))
    .retryWhen(retrySpec)
    .timeout(Duration.ofMillis(700));
```

`source`/`retrySpec`/`Principal` là placeholders của ứng dụng. **Không copy code này như một class tự chạy.** Thứ tự operator phải được chọn có chủ đích. Một timeout **bên trong retry** có thể được retry; một outer timeout phải dừng toàn bộ series. Retry filter cần biết `TimeoutException` nào thuộc transient dependency, không retry `active:false`.

### 9.4. Retry classifier với Reactor

Ví dụ **pseudocode theo Reactor**:

```java
Retry strategy = Retry.backoff(1, Duration.ofMillis(80))
    .maxBackoff(Duration.ofMillis(150))
    .jitter(0.3)
    .filter(error -> isRetryableDependencyFailure(error));

// isRetryableDependencyFailure is application-defined.
// It MUST return false for invalid_token, insufficient_scope,
// wrong audience, caller 401/403 and TLS identity failures.
```

`Retry.backoff(1, ...)` nghĩa là cho thêm **một retry** sau attempt đầu, không phải chỉ một attempt tổng cộng. Đừng rely vào tên “retries” mơ hồ; assert actual HTTP request count tại mock AS.

### 9.5. Hủy request và giải phóng tài nguyên

Một integration test dùng WebTestClient/HTTP client có thể:

1. Mở kết nối từ client tới RS.
2. Fake AS nhận introspection, giữ response chờ.
3. Client cancel/disconnect trước AS response.
4. Kiểm tra pipeline được cancel, HTTP connection/future được giải phóng đúng transport contract.
5. Kiểm tra không có “late allow” từ callback bất đồng bộ.
6. Kiểm tra một revocation event vẫn được xử lý độc lập HTTP request lifecycle.

Không gọi `subscribe()` fire-and-forget trong authentication để rồi trả 200 trước khi xác minh. Cancellation đúng là tối ưu resource, **không tự là deny-wins fencing**; response tới muộn vẫn phải bị chặn nếu đã revoke.

### 9.6. Không `block()` trên event loop

```java
// PHẢN VÍ DỤ trong Netty event loop:
OAuth2AuthenticatedPrincipal principal =
    delegate.introspect(token).block();
```

Blocking có thể làm tăng tail latency tới mức AS healthy cũng bị coi timeout, làm khó phân loại nguồn lỗi. Sử dụng reactive WebClient/Redis hoặc bounded scheduler cho blocking code theo kiến trúc và đo tải thực.

## 10. Retry, backoff và tổng deadline

Retry timeout có thể tăng khả năng thành công khi lỗi mạng tạm thời nhưng cũng có thể gây **retry storm**, đặc biệt khi nhiều RS và gateway cùng retry.

### 10.1. Chính sách retryable

| Kết quả introspection | Retry? | Lý do |
| --- | --- | --- |
| `200 active:true` metadata hợp lệ | Không | Thành công |
| `200 active:false` | **Không** | Token inactive là kết luận |
| Token active thiếu scope | **Không** | Authorization denial |
| Token sai audience/issuer/expired | **Không** | Token policy denial |
| HTTP 401/403 do RS caller credential | **Không** cho cùng credential | Credential/config failure |
| TLS hostname/cert mismatch | **Không** | Trust failure |
| HTTP 429 | Có thể, bounded, xét `Retry-After` | Rate limit/transient |
| HTTP 502/503/504 | Có thể, bounded | Dependency failure |
| TCP connect/read timeout | Có thể, bounded | Network/transient |
| Malformed JSON | Thường không retry mù | AS protocol defect |
| AS 5xx liên tục | Breaker/bulkhead | Protect dependency |
| Cancelled request do client disconnect | Không background retry vô hạn | Request no longer needed |

Introspection endpoint theo RFC 7662 được gọi bằng POST. Nó **thường đọc token state**, nhưng theo HTTP semantics không nên khẳng định mọi POST auto-idempotent. AS có thể có rate accounting, audit hoặc anti-abuse side effects. Retry sau read timeout phải tuân AS contract và budget.

### 10.2. Retry amplification

Giả sử:

```text
RS cache misses:               2,000 / second
Maximum total attempts:        3
Worst-case AS call volume:     6,000 / second
Gateway retries:               another potential multiplier
10 RS pods:                    shared global budget required
```

Nếu app và service mesh đều retry, effective attempts có thể lớn hơn 3. **Đếm requests thực tại mock AS**, không chỉ log biến `retryCount` trong app.

### 10.3. `Retry-After` và deadline

AS trả:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 2
```

Nếu auth budget còn 300ms, không thể chờ 2s rồi retry trong cùng inbound request. Phải fail closed hoặc trả dependency failure; có thể dùng `Retry-After` cho global throttling thay vì sleep chặn thread.

### 10.4. Test jitter không assert thời điểm chính xác

Jitter có tính ngẫu nhiên. Test nên assert:

- Backoff nằm trong các bounds được cấu hình.
- Không retry trước **minimum** đã quy định nếu policy yêu cầu.
- Tổng attempts bị giới hạn.
- Toàn bộ operation không vượt deadline.
- Không có burst đồng thời quá ngưỡng.
- Log không chứa token.
- Một test virtual-time với injected deterministic jitter source nếu implementation hỗ trợ.

Không assert mỗi retry đúng `80ms` nếu đã bật jitter.

### 10.5. Tách HTTP timeout và AS slow responses

Nếu AS trả active nhanh trong attempt hai, có thể cho request đi tiếp **chỉ khi token metadata mới verified và vẫn còn trong deadline**. Một response attempt một tới trễ không được ghi cache sau khi một trusted deny marker đã được áp.

### 10.6. Deadline phải thắng retry

```text
t=0:   attempt 1
t=250: attempt 1 times out
t=330: backoff done; attempt 2
t=650: attempt 2 slow
t=700: global deadline
t>700: retry/callback must not allow request
```

Test phải kiểm tra **late result không tạo principal** dù transport vẫn trả response sau outer timeout.

## 11. Circuit breaker, bulkhead, connection pools

Một timeout xảy ra ở mỗi request có thể tích lũy thành 10.000 requests đang chờ AS. Cần test resource bounds.

### 11.1. Circuit breaker

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: excessive dependency failures
    OPEN --> HALF_OPEN: probe wait completed
    HALF_OPEN --> CLOSED: successful probes
    HALF_OPEN --> OPEN: probe failures
```

Test policy:

- `active:false` **không** tính vào AS failure rate.
- `insufficient_scope` **không** tính vào AS dependency failures.
- AS 503/timeout **có thể** tính vào breaker.
- AS caller 401 cần incident/credential fix, không retry vô tận.
- Circuit OPEN và cache không đủ fresh → **fail closed**.
- HALF_OPEN chỉ cho bounded probes; không mở flood vào AS.
- Sau recovery, token vẫn phải đúng scope/audience/expiration/revocation.

### 11.2. Pool exhaustion

Fixture:

```text
outbound connections maximum = 20
pool pending queue maximum = 30
pool-acquire timeout = 100ms

send 100 concurrent Bearer requests to RS
mock AS holds introspection responses
```

Assert:

- Có upper bound on active outbound requests.
- Queue không tăng vô hạn.
- Pool acquire failures không được tạo principal.
- Request hoàn tất/fail closed trong bounded duration.
- Pool active/pending count giảm về mức bình thường sau cancellation.
- Các request tiếp theo đến AS healthy vẫn hoạt động.

### 11.3. Single-flight theo token

Khi 100 requests cùng token T đến đồng thời, một implementation có thể chỉ introspect **một request per token/context** và chia sẻ verified outcome. Test:

```text
Given T with no cache:
  100 concurrent requests arrive.

When AS stalls:
  only one in-flight introspection per configured cache key
  waiters bounded and cancel-safe

Then:
  all requests fail closed after deadline
  no cached active result synthesized
  no leaked future token credential
```

**Key single-flight không được là `sub` hoặc token prefix.** Dùng trusted issuer/resource/caller/tenant context + HMAC(token), nếu AS–RS policy cần. Một token có hai audiences/callers không đương nhiên chia sẻ introspection principal.

### 11.4. Release connection after timeout

Một client có read timeout nhưng không trả connection về pool có thể gây outage sau vài phút. Test hàng trăm cycles timeout→recovery; assert pool metrics ổn định, không chỉ một request.

### 11.5. Ngắt network trong lúc ghi request

Một AS proxy có thể nhận headers/body một phần rồi mất kết nối. Test no raw token leakage in retries/logs, no unbounded body buffering và no fallback sang HTTP. Bounded error classification vẫn áp dụng khi failure xảy ra trước AS parse token.

## 12. Cache introspection trong bài kiểm thử timeout

Caching có thể giúp giảm AS load, nhưng **positive cache stale** có thể trở thành cơ chế chấp nhận token revoked.

### 12.1. Các loại state

| State | Nguồn đáng tin | Khi AS timeout |
| --- | --- | --- |
| Fresh positive `active:true` | AS verified metadata, bounded TTL | Chỉ dùng nếu approved policy và deny channel trustworthy |
| Expired positive | AS metadata đã stale | **Không mặc định ALLOW** |
| Authoritative `active:false` | AS xác nhận inactive | Deny theo negative cache policy |
| Trusted deny marker | AS/control plane revoke event | Deny, thắng cached active |
| Transient timeout error | Không có token decision | Không negative-cache như revoked |
| Missing `exp` | Metadata không có expiry | Dùng bounded TTL contract hoặc no positive cache |

### 12.2. TTL phải không vượt expiration

Với `exp` đáng tin:

\[
TTL_{\mathrm{positive}}
=\max(0,\min(TTL_{\mathrm{configured}},exp-now-skew)).
\]

RFC 7662 cho phép `exp` vắng mặt. Nếu AS–RS profile thiếu `exp`, cần TTL ngắn hữu hạn do policy quy định hoặc không cache; không tự kéo TTL vô hạn.

### 12.3. Không dùng sliding positive TTL

Sai:

```text
on cache hit:
    extend positive TTL by 30 seconds
```

Một attacker liên tục replay token đã revoke có thể khiến entry `active:true` không hết hạn. Test bằng fake clock, assert cache hits không thay đổi absolute freshness deadline.

### 12.4. Cache × AS timeout test matrix

| Cache | AS | Revocation channel | Expected |
| --- | --- | --- | --- |
| Miss | Timeout | Healthy | Fail closed |
| Fresh positive | Timeout | Healthy | Theo explicit freshness policy |
| Expired positive | Timeout | Healthy | Fail closed |
| Fresh positive | Timeout | Event consumer lag vượt SLO | Bypass/revalidate hoặc fail closed |
| Fresh positive | Token revoked | Deny marker exists | **Deny** |
| Positive evicted | Old active response arrives late | Deny marker exists | Atomic write blocked |
| Negative `active:false` còn TTL | Timeout | Healthy | Deny, không đổi thành allow |
| Cache unavailable | AS online | N/A | Online AS hoặc fail closed |
| Cache unavailable | AS timeout | N/A | Fail closed |
| No cache | AS timeout | N/A | Fail closed |

### 12.5. Deny-wins khi introspection tới muộn

```mermaid
sequenceDiagram
    autonumber
    participant RS as Resource Server
    participant AS as Authorization Server
    participant EC as Revocation Consumer
    participant K as Cache

    RS->>AS: Introspect token T (slow)
    Note over AS: T revoked and state committed
    EC->>K: Set trusted deny marker; evict positive
    AS-->>RS: Old active=true response arrives late
    RS->>K: Conditional positive write if no deny
    K-->>RS: Rejected (DENY wins)
    RS-->>RS: Do not authenticate T
```

Đừng chỉ test `cache.evict(T)`. Một response cũ đang in-flight có thể ghi lại active state sau eviction nếu không có marker/generation fence. Cần atomic conditional update, durable/replayable deny marker và version semantics.

### 12.6. Khi revocation channel untrusted

Nếu event bus/kafka consumer mất liên lạc hoặc lag quá threshold, một positive entry còn TTL **có thể không biết revoke mới**. Test phải dùng policy explicit: online authoritative introspection (khi AS khỏe), shared deny source đủ fresh hoặc fail closed. Không mặc định luôn ALLOW đến hết TTL cho high-risk routes.

### 12.7. Khi token còn `orders.write` trong cache

Nếu token đã revoke, token **không hợp lệ** dù metadata cũ có write scope. Không phân loại thành `403 insufficient_scope` chỉ vì AS timeout hay scope không match; không tạo business write.

### 12.8. Multi-tenant cache isolation

Một failure timeout ở tenant Alpha không được khiến RS dùng metadata từ tenant Beta có cùng token string/fingerprint. Cache key và deny namespace cần trusted issuer/tenant/resource/introspection-caller context. Khi AS unavailable, không thử gửi token tới mọi issuers để “tìm endpoint trả lời nhanh”.

## 13. Test timeout kết hợp DPoP, mTLS và tenant

### 13.1. DPoP sender-constrained token

Introspection metadata có thể chứa:

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "scope": "orders.write",
  "cnf": {
    "jkt": "BASE64URL_JWK_THUMBPRINT"
  }
}
```

RS còn phải xác minh **DPoP proof request hiện tại** theo RFC 9449: signature/JWK, thumbprint, `htm`/`htu`, `ath`, `iat`, `jti`/nonce và replay protection. Nếu AS timeout và không có trusted fresh metadata, không dùng DPoP proof một mình để kết luận token active. Sender proof đúng không tự chứng minh token chưa revoke.

### 13.2. mTLS token binding

Với `cnf["x5t#S256"]`, RS so certificate thumbprint của client inbound với metadata AS. Certificate RS dùng outbound tới AS không phải certificate holder. Timeout không cho phép downgrade sang bearer-only để duy trì availability.

### 13.3. Wrong audience và tenant

AS có thể trả `active:true` nhưng `aud=Billing` cho request Orders. Đó là invalid token usage tại Orders, **không phải timeout**. Nếu AS timeout, không thể “giả sử” đúng audience. Trong multi-tenant, request tenant Beta cần verified tenant binding; không tin `X-Tenant-Id` do client khai.

### 13.4. Sender-bound token khi AS timeout

```text
Given:
  T requires DPoP/mTLS,
  proof/certificate is valid,
  AS cannot be reached,
  no fresh verified token metadata.

Then:
  deny authentication
  no fallback to unchecked Bearer acceptance
  no secret/token logged
```

## 14. Multi-region, AS replication và phân cấp deadline

Một môi trường có:

```text
Client 3s deadline
  -> Gateway 2.5s deadline
    -> Orders RS 2s deadline
      -> Auth gate 800ms
        -> AS replica A (fast)
        -> AS replica B (slow)
```

### 14.1. Phân vùng theo AS replica

- AS-A trả trong 50ms.
- AS-B trì hoãn headers 1.5s.
- Replica routing thay đổi giữa requests.
- Token T có thể vừa revoke tại AS primary.
- AS-B có thể còn stale token state.

**Retry không được là cách chọn một AS replica “trả active” để bỏ qua deny marker.** AS replication consistency và revocation state mới phải được tôn trọng.

### 14.2. Region latency and deadline

Một RS region B có baseline RTT cao hơn region A. Policy có thể có budgets khác, nhưng toàn bộ auth deadline phải ngắn hơn gateway/request deadline và tuân security SLO. Không tăng TTL positive vô hạn để bù latency region B.

### 14.3. Gateway 504 và RS 503

Nếu gateway timeout trước RS, client nhận `504` nhưng RS chưa chắc chạm timeout của HTTP client. Test **public path end-to-end** và dùng trace IDs để biết nơi chặn request. Không đánh đồng mọi 504 với AS outage; có thể lỗi gateway→RS.

### 14.4. Event bus lag khi AS timeout

Một region bị partition khiến cả AS call và revocation updates không tới. Nếu RS dùng stale cache để giữ uptime, token đã revoke có thể được chấp nhận. Nếu requirement yêu cầu security freshness chặt, region phải **fail closed hoặc dùng strong alternate verification**.

### 14.5. AS caller credentials per RS

AS có thể rate-limit hoặc từ chối credentials của Orders nhưng Billing vẫn tốt. Test đó là **caller/config-specific outage**, không phải tất cả opaque tokens global invalid. Tránh dùng shared Basic secret admin cho mọi microservice.

## 15. Observability và phân loại incidents

| Metric | Diễn giải |
| --- | --- |
| `introspection_requests_total` | Tổng outbound attempts |
| `introspection_success_total` | Responses JSON hợp lệ |
| `introspection_active_false_total` | Token inactive, không phải AS outage |
| `introspection_connect_timeout_total` | TCP connect deadline exceeded |
| `introspection_pool_acquire_timeout_total` | Pool waiting timeout |
| `introspection_tls_failure_total` | Handshake/trust failures |
| `introspection_response_timeout_total` | Headers/body stalled |
| `introspection_operation_deadline_total` | Whole auth deadline exceeded |
| `introspection_retries_total` | Retry amplification |
| `introspection_retry_budget_rejected_total` | Retry attempts denied by budget |
| `introspection_circuit_open_total` | Circuit breaker trips |
| `introspection_http_429_total` | Rate limit |
| `introspection_http_5xx_total` | AS/proxy failures |
| `introspection_caller_auth_failed_total` | RS secret/caller permissions error |
| `auth_failed_closed_due_to_dependency_total` | Availability cost of safety |
| `cache_fresh_positive_hit_total` | Fresh verified cache hits |
| `cache_stale_positive_rejected_total` | Stale entries not accepted |
| `revocation_deny_marker_hit_total` | Trusted revoke overrides cached state |
| `introspection_inflight_requests` | Concurrent AS calls |
| `introspection_pool_pending` | Connection pool waiters |
| `introspection_latency_seconds` | P50/p95/p99, per AS/region |
| `resource_request_latency_seconds` | Client-facing latency |

### 15.1. Structured log

```json
{
  "event": "oauth.introspection_timeout",
  "issuerAlias": "auth-primary",
  "resourceAlias": "orders",
  "phase": "response_headers",
  "elapsedMs": 351,
  "attempt": 1,
  "decision": "FAIL_CLOSED",
  "traceId": "synthetic-trace-42",
  "accessToken": "REDACTED",
  "introspectionSecret": "REDACTED"
}
```

Không đưa raw tokens, user email, entire introspection response, caller secret, high-cardinality token fingerprints hay arbitrary URL vào metric labels. Đôi khi exception message chứa sensitive URI/body; sanitize trước logging.

### 15.2. Alerts cần tách nguyên nhân

- Response timeout tăng: AS chậm, proxy chậm hoặc DB wait.
- Pool acquire timeout tăng: quá nhiều inflight connections hoặc leak.
- Caller auth 401 tăng sau rotation: RS credentials sai.
- `active:false` tăng: invalid tokens/token spraying hoặc revoke spike, không phải network outage.
- Cache stale hits tăng: nguy cơ stale-if-error policy sai.
- Retry count tăng nhiều: AS có thể đang chịu load amplification.
- HTTP 504 ngoài gateway nhưng RS 503/timeout nội bộ: deadline hierarchy cần xem.
- No business side effect assertion không còn đạt: regression bảo mật nghiêm trọng.

## 16. Runbook khi introspection timeout trong production

1. Xác nhận lỗi xảy ra tại client→gateway, gateway→RS hay RS→AS.
2. Phân loại pool/DNS/connect/TLS/write/read/operation timeout.
3. Phân biệt AS HTTP 429/503 với socket timeout.
4. Xác minh AS `active:false` không bị retry như lỗi mạng.
5. Kiểm tra connect/read/pool/outer deadlines ở đúng HTTP client.
6. So total retry attempts, backoff/jitter và caller budget.
7. Kiểm tra gateway/service-mesh timeout hierarchy.
8. Kiểm tra AS replica/region latency và DB pool.
9. Kiểm tra TLS/caller credentials/secret rotation.
10. Kiểm tra circuit breaker, bulkhead và retry budget.
11. Xác minh fail closed: không có principal giả và business side effect.
12. Kiểm tra cache positive TTL/exp, deny marker, revocation lag.
13. Không bật stale-if-error trái security policy.
14. Giới hạn AS call volume bằng rate limit/single-flight khi cần.
15. Kiểm tra multi-region failover không chuyển token sang wrong issuer.
16. Khi AS hồi phục, chạy synthetic valid/invalid token tests.
17. Xác minh timeout không bị negative-cache thành revoked vĩnh viễn.
18. Báo cáo p95/p99, root cause và test regression bổ sung.

### 16.1. AS outage nhưng cache còn fresh

Chỉ reuse cached verified metadata theo **documented policy**: đúng issuer/aud/scope/exp, còn TTL, deny channel đủ trustworthy. Nếu event consumer lag cao và không biết revocation state, có thể phải bypass cache/revalidate hoặc fail closed.

### 16.2. AS outage khi cache hết TTL

Không accept stale `active:true`. Fail closed, trả dependency error theo API contract. Không tự tạo token mới ở RS.

### 16.3. Một tenant làm AS chung nghẽn

Kiểm tra token spraying, anonymous ingress quota, per-tenant/caller concurrency, global AS budget. Không dùng `X-Tenant-Id` chưa xác thực để quyết định mọi quota.

### 16.4. Timeout thành 401 hàng loạt

Nếu Spring exception mapping biến AS outage thành `401 invalid_token`, client có thể liên tục login/refresh. Chẩn đoán auth entry point và phân loại HTTP response; dù status chưa tối ưu, **không được fail open**.

### 16.5. Revoke event đến khi AS timeout

Deny marker phải có ưu tiên cao hơn cached positive. Nếu một old `active:true` response từ AS tới sau revoke, atomic fencing phải chặn việc tái cache và không có request mới được ALLOW.

---
## 17. Thiết kế test timeout có thể tái lập

Độ trễ của CI chịu ảnh hưởng GC, CPU scheduling, network stack và tải máy. Test nên sử dụng **barriers, mock delays, virtual time và bounded timeouts**, không chỉ đợi một `Thread.sleep` tùy ý rồi đoán.

### 17.1. Barriers thay cho random sleep

```text
Test thread:
    Start an RS request with synthetic token T.
    Await a latch proving mock AS received POST /introspect.
    Hold AS response at a controllable barrier.
    Await RS authentication deadline.
    Assert RS rejects and no business side effect occurs.
    Release old AS active=true response.
    Assert it cannot create a late authenticated principal.
```

Nếu mock AS không nhận request, kết quả “RS thất bại” có thể là wrong URL/connection refused và **không chứng minh response timeout**. Bằng chứng AS đã nhận request là phần bắt buộc của case delay headers/body.

### 17.2. Boundary tests

```text
Configured auth deadline: 300ms
AS replies at 100ms:   expected valid normal path
AS replies at 900ms:   expected timeout/fail closed
AS replies at ~300ms:  timing-sensitive boundary case
```

Trường hợp sát 300 ms nên dùng scheduler/clock có điều khiển hoặc đưa vào stress suite. Đừng đặt một unit CI test với exact wall-clock assertion 300.000ms rồi xem flaky failures là hệ thống sai.

### 17.3. Một ví dụ tolerance

```text
Authentication timeout = 300ms.
Test response upper bound = 1000ms in isolated CI.
Expected no principal and no business side effect.
```

Đây là ngưỡng minh họa để phát hiện request treo vô hạn; production SLO có thể chặt hơn. Test logic retry/backoff bằng virtual time khi có thể, còn transport timeout phải được kiểm tra bằng real HTTP mock server.

### 17.4. Fake clock và monotonic timer

- Token `exp` là Unix time, test với injected `Clock` nếu code hỗ trợ.
- Cache age/positive TTL cần monotonic elapsed-time logic hoặc cache-store expiration.
- Reactor `timeout` có thể kiểm thử bằng `StepVerifier.withVirtualTime`.
- Đổi `Clock` trong Java **không** thay socket TCP timeout.
- Clock skew không được làm token expired trở nên active.

## 18. Fault injection vào HTTP/network

Dùng MockWebServer/WireMock cho AS response delays; dùng Toxiproxy/controlled network chaos để mô phỏng các phase phía dưới HTTP.

```mermaid
flowchart LR
    CLIENT["Synthetic client"] --> RS["Spring Resource Server"]
    RS --> PROXY["Controlled fault proxy"]
    PROXY --> AS["Local mock Authorization Server"]
    RS --> ASSERT["Test assertions / metrics"]
```

| Test | Fault | Expected result |
| --- | --- | --- |
| TCP connect blocked | Packet drop/blackhole | Bounded connect timeout |
| TCP port closed | Connection refused | Fast failure, not mislabeled timeout |
| TLS handshake stalled | Accept socket, withhold handshake | No trust bypass |
| Response headers delayed | Mock AS `setHeadersDelay` | Response timeout |
| Body delayed | Mock AS `setBodyDelay` | Read/total deadline |
| JSON truncated | Close connection mid-body | Parser/protocol failure |
| Partial slow body | Throttled response bytes | Whole-operation deadline |
| Connection reset | Drop after headers | No principal |
| Pool saturated | Hold pool connections | Acquire timeout |
| Recovery | Remove toxic | New valid token can be introspected |

Test trong staging/mock infrastructure thuộc quyền kiểm soát, **không tạo lưu lượng blackhole vào AS production**.

### 18.1. Đếm requests tại mock AS

Khi retry tắt, kỳ vọng một attempt. Khi policy cho thêm một retry, số AS calls không vượt hai (trừ infrastructure retry ngoài lớp app, khi đó phải xử lý budget tổng). Đếm request **thực nhận** tại AS, không chỉ biến counter bên trong ứng dụng.

### 18.2. Test “slow then healthy”

```text
Attempt 1: AS response headers delayed 2s.
Attempt 2: AS returns active=true immediately.

Expected:
    Retry only if classifier permits.
    Total deadline not exceeded.
    Validate aud/scope/exp on second result.
    First late response never overwrites a trusted deny marker.
```

### 18.3. Test cancel phía client

Khi client disconnect giữa introspection, test kiểm tra cancellation được propagate khi transport hỗ trợ, không có future/retry vô hạn, connection được giải phóng, và không có business side effect. Một request đã pass auth gate trước khi client disconnect có semantics domain riêng; test nên chọn rõ **trước hay sau authentication**.

## 19. Các integration scenarios mẫu

### 19.1. Token active, AS phản hồi ngay

```text
AS: 200 {"active":true,"scope":"orders.read","aud":"Orders", ...}
RS: GET Orders requires orders.read

Expected: route scope gate pass, domain ACL still enforced.
```

### 19.2. AS nhận request nhưng trì hoãn headers

```text
AS accepts POST /introspect.
AS keeps response headers pending longer than RS deadline.
RS has no fresh positive cache.

Expected:
    Fail closed.
    Response bounded.
    Controller not invoked.
    AS attempt count bounded.
    Logs classify response timeout, not token revoked.
```

### 19.3. AS trả `active:false`

```text
AS returns 200 {"active":false} without delay.
Expected: invalid_token semantics, no retry, no principal.
```

### 19.4. AS trả 401 vì RS secret sai

```text
AS rejects Resource Server caller.
Expected: no principal; caller-auth diagnostic.
No negative cache marking T revoked.
```

### 19.5. AS trả partial body 200

```text
HTTP headers: 200 OK
Body: {"active":
Expected: parse/protocol failure; no principal.
```

### 19.6. Scope/issuer/audience wrong

```text
T active but has orders.read, POST requires orders.write:
    403 insufficient_scope, not timeout.

T active, aud=Billing, request to Orders:
    reject wrong audience, not timeout.

T expired:
    reject token, not timeout.
```

### 19.7. Timeout khi request inbound đã hết hạn

```text
Inbound remaining deadline: 100ms
Configured per-attempt timeout: 500ms
Expected: use remaining deadline or outer cancellation.
No 500ms-plus background processing after cancellation.
```

### 19.8. Timeout lặp đi lặp lại

```text
1000 synthetic requests over controlled test period
AS deliberately slow
Expected:
    Active connections bounded.
    Pending acquisitions bounded.
    Failure rate high but no Authentication fabrication.
    Circuit breaker/bulkhead work.
    AS recovery returns to normal within tested policy.
```

## 20. JUnit/Reactor virtual-time test có đếm attempts

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Duration;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class IntrospectionDeadlineVirtualTest {

    @Test
    void timeoutDoesNotProducePrincipal() {
        AtomicInteger attempts = new AtomicInteger();

        StepVerifier.withVirtualTime(() ->
                Mono.defer(() -> {
                    attempts.incrementAndGet();

                    return Mono.delay(Duration.ofSeconds(5))
                        .thenReturn("synthetic-principal");
                })
                .timeout(Duration.ofMillis(300))
            )
            .thenAwait(Duration.ofMillis(301))
            .expectError(TimeoutException.class)
            .verify();

        assertEquals(1, attempts.get());
    }
}
```

**Giới hạn của test:** Không có AS HTTP thật, TLS, connection pool hoặc Spring `Authentication`. Nó chứng minh operator timeout và số subscription. Dùng mock AS + real introspector để chứng minh transport và HTTP error mapping.

### 20.1. Virtual-time retry test design

```text
Source: Mono.defer, increment attempts, return slow timeout.
Per attempt: timeout 200ms.
Retry: 1 additional retry, bounded backoff 50ms.
Whole operation: timeout 500ms.

Assert:
    attempts <= 2
    no principal emitted
    terminal error classified as dependency failure
    virtual elapsed <= global deadline (+ scheduler tolerance)
```

### 20.2. Cancellation test design

```text
Source: Mono.never().doOnCancel(markCancelled).
Apply .timeout(200ms).
StepVerifier advances virtual time beyond deadline.
Assert markCancelled=true, no emitted principal.
```

Không suy operator cancellation chứng minh socket đang được đóng; thêm HTTP client integration assertion.

---

## 21. Ma trận kiểm thử timeout — 120 trường hợp

Mỗi dòng dưới đây là một **test scenario cần triển khai với assertions cụ thể**, không phải kết quả thử nghiệm đã chạy. Cần ưu tiên các lớp timeout và bảo đảm negative cases không bị chuyển thành quyền truy cập.

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| 001 | AS trả nhanh `active:true`, aud/scope/exp đúng | Normal authentication/policy path |
| 002 | AS trả nhanh `active:false` | Invalid token, no retry |
| 003 | AS trả nhanh active nhưng thiếu scope | 403 insufficient_scope, no timeout |
| 004 | AS trả nhanh active nhưng wrong audience | Deny for current RS |
| 005 | AS trả nhanh active nhưng expired | Deny |
| 006 | Token missing | 401 Bearer challenge |
| 007 | Bearer malformed | Reject transport error |
| 008 | Token revoked trước call | Deny, no business side effect |
| 009 | AS HTTP 401 vì RS caller credential | Dependency/caller auth failure, no negative-cache |
| 010 | AS HTTP 403 vì introspection caller permissions | Fail closed; no blind retry |
| 011 | AS HTTP 429 và Retry-After ngắn | Bounded retry if deadline allows |
| 012 | AS HTTP 429 và Retry-After dài hơn budget | Stop, fail closed |
| 013 | AS HTTP 500 | Dependency error/retry classifier |
| 014 | AS HTTP 502 | Bounded retry if allowed |
| 015 | AS HTTP 503 | Bounded retry/fail closed |
| 016 | Upstream proxy HTTP 504 | Dependency error, not active:false |
| 017 | AS 200 thiếu `active` | Reject malformed metadata |
| 018 | AS 200 `active:"true"` string | Reject schema |
| 019 | AS 200 empty body | Reject |
| 020 | AS 200 truncated JSON | Reject, no principal |
| 021 | DNS resolution stalls | Deadline/fail closed |
| 022 | DNS returns NXDOMAIN immediately | Classify resolution error |
| 023 | TCP connect blackhole | Connect timeout within budget |
| 024 | TCP port closed | Fast connection refused, not timeout |
| 025 | TCP established, TLS handshake stalled | Handshake/total deadline |
| 026 | TLS hostname mismatch | Trust failure, no fallback |
| 027 | TLS untrusted certificate | Deny, no trust-all |
| 028 | TLS expired certificate | Deny, alert |
| 029 | HTTP body write blocked | Bounded write/operation deadline |
| 030 | AS receives POST then delays headers | Response timeout |
| 031 | AS sends headers but delays body | Read/operation timeout |
| 032 | AS streams incomplete JSON slowly | Whole-operation deadline |
| 033 | AS closes connection mid-body | I/O/parse error, no principal |
| 034 | AS responds HTML 200 | Reject protocol invalid |
| 035 | AS redirects to untrusted host | No token/Basic secret forwarding |
| 036 | AS response before deadline | Valid result processing |
| 037 | AS response well after deadline | Timeout, no principal |
| 038 | Response near deadline boundary | Tolerance/race test |
| 039 | Pool acquisition queue full | Bounded failure |
| 040 | Pool acquire timeout before TCP | Classify pool phase |
| 041 | Keepalive connection skips TCP connect | Read/total timeout still active |
| 042 | 100 concurrent requests to slow AS | Pool/bulkhead bound |
| 043 | 100 requests same token, single-flight on | Bounded AS calls |
| 044 | Single-flight keyed only by subject | Regression catches token identity leak |
| 045 | Shared single-flight request times out | All waiters fail closed |
| 046 | One single-flight waiter cancels | Other waiters follow policy |
| 047 | All waiters cancel | Underlying call released when supported |
| 048 | Retry once after transient timeout | AS attempts ≤ 2 |
| 049 | Retry `active:false` | Must not retry |
| 050 | Retry caller HTTP 401 | Must not retry same credentials |
| 051 | Retry TLS trust failure | Must not retry blindly |
| 052 | Retry wrong audience | Must not retry |
| 053 | Retry insufficient_scope | Must not retry |
| 054 | Backoff exceeds remaining deadline | Stop/fail closed |
| 055 | Jitter configured | Delay within bounds, no exact-time flakiness |
| 056 | Gateway + app retry same introspection | Actual AS requests bounded |
| 057 | Service mesh retries POST unexpectedly | Capture duplicate attempts |
| 058 | Global deadline includes backoff | No over-budget auth |
| 059 | Per-attempt timeout but no global deadline | Regression detects excess latency |
| 060 | Outer deadline but stuck transport future | Cancellation/resource test |
| 061 | Client disconnect before AS response | No business side effect |
| 062 | Disconnect but retry continues forever | Test catches background leak |
| 063 | Late success after outer deadline | No authenticated principal |
| 064 | Late success after trusted revoke | Deny-wins; no cache revival |
| 065 | Breaker CLOSED, AS healthy | Normal traffic |
| 066 | Breaker OPEN after dependency failures | No unchecked principal |
| 067 | Breaker HALF_OPEN probe succeeds | Recover properly |
| 068 | AS active:false counted as breaker failure | Regression catches classifier bug |
| 069 | Retry storm on AS HTTP 429 | Global budget/throttle |
| 070 | Breaker stuck OPEN after recovery | Recovery test catches |
| 071 | HTTP connections leak after timeouts | Resource test flags |
| 072 | Servlet threads saturated by slow AS | Bulkhead/queue bound |
| 073 | WebFlux uses `block()` on event loop | Performance review/test |
| 074 | Reactor timeout virtual-time test | Timeout error at virtual deadline |
| 075 | Reactor timeout inside retry | Per-attempt count correct |
| 076 | Reactor timeout outside retry | Whole-operation bounded |
| 077 | `Mono.cache()` stores AS error indefinitely | Regression catches |
| 078 | Cache miss + AS timeout | Fail closed |
| 079 | Positive cache fresh + AS timeout | Only policy-approved use |
| 080 | Positive cache expired + AS timeout | Fail closed |
| 081 | Cache lacks exp and uses infinite TTL | Security regression |
| 082 | Cache TTL resets on every hit | Sliding freshness regression |
| 083 | Negative cache `active:false` + AS timeout | Deny per negative policy |
| 084 | Timeout negative-cached as inactive for 1h | Regression detects false state |
| 085 | Trusted revoke marker exists | Deny even with cached positive |
| 086 | Revoke event during delayed introspection | Late active write blocked |
| 087 | Event before token-key mapping | Tombstone/fencing wins |
| 088 | Duplicate revoke event | Idempotent deny |
| 089 | Revoke event consumer lag beyond SLO | Cache untrusted, bypass/fail closed |
| 090 | Redis deny lookup times out | No stale allow contrary to policy |
| 091 | Redis unavailable, AS online | Online verify or fail closed |
| 092 | Redis unavailable, AS timeout | Fail closed |
| 093 | Cache key missing issuer/resource | Isolation test detects |
| 094 | Different tenants use same token string | No cross-tenant principal |
| 095 | Unknown issuer fallback after timeout | Do not send token to arbitrary AS |
| 096 | AS replica A fast, B slow | Per-replica metrics/policy |
| 097 | Stale AS replica returns active after revoke | Deny marker wins |
| 098 | Region partitioned from AS and event channel | Region fail-closed policy |
| 099 | Region failover to stale L1 | No stale allow outside SLO |
| 100 | Gateway 504 before RS own deadline | Trace boundary identified |
| 101 | RS dependency 503 through gateway | Error contract retained |
| 102 | Caller secret rotates mid-test | Caller 401, no negative-cache |
| 103 | DPoP-bound token + AS timeout | No proof-only acceptance |
| 104 | DPoP proof replay with cached active | Deny proof replay |
| 105 | mTLS holder certificate mismatch | Deny |
| 106 | mTLS-bound token + AS timeout | No bearer downgrade |
| 107 | Token correct scope but wrong tenant | Domain/tenant deny |
| 108 | Token correct scope but object denied | 403/404 by domain policy |
| 109 | Client retries unsafe POST after ambiguous failure | Idempotency/retry policy |
| 110 | BFF refresh loop on AS introspection outage | No infinite refresh |
| 111 | Invalid token spraying causes AS latency | Edge quota/bulkhead |
| 112 | Tenant Gamma saturates shared pool | Fairness/isolation |
| 113 | Raw bearer token in exception log | Redaction test fails |
| 114 | RS Basic caller secret in trace | Redaction test fails |
| 115 | Token fingerprint used as Prometheus label | Cardinality/security guard |
| 116 | HTTP 503 but order persisted | No-side-effect assertion fails |
| 117 | Timeout fixture AS not started | Test rejects invalid setup |
| 118 | AS recovers but token remains false negative | Recovery test catches |
| 119 | p99 latency exceeds request SLO | Deadline/SLO test flags |
| 120 | End-to-end synthetic outage/recovery | Safety, bounded latency, recovery |

### 21.1. Chuẩn hóa một test case

```yaml
id: 030
name: "AS delays introspection response headers"
setup:
  token: "synthetic-valid-token"
  cache: "miss"
  introspection_deadline_ms: 300
fault:
  type: "delay_headers"
  delay_ms: 2000
assert:
  - "mock AS received POST /introspect"
  - "no Authentication from unverified token"
  - "no business side effect"
  - "bounded HTTP error response"
  - "AS request count within retry budget"
  - "timeout metric classified as response timeout"
cleanup:
  - "release/close mock AS connections"
```

Đây là **schema test case do ứng dụng tự định nghĩa**, không phải cấu hình JUnit hay chuẩn RFC. Tùy suite có thể viết các assertions tương đương bằng JUnit/MockMvc/WebTestClient.

### 21.2. Faults kết hợp

Test quan trọng khi nhiều sự cố xảy ra đồng thời:

- AS read timeout + Redis deny lookup timeout.
- AS HTTP 503 + revocation event lag.
- Region failover + stale AS replica + token revoked.
- Pool exhaustion + client cancellation + retry backoff.
- Caller secret rotation + circuit breaker OPEN.
- Tenant quota saturation + shared AS slowdown.

**Không có tổ hợp lỗi nào tự cho phép RS bỏ qua xác thực**.

## 22. Bài thực hành từng bước

Môi trường:

```text
RS:          https://api.orders.example
AS:          local MockWebServer fixture for /oauth2/introspect
GET scope:   orders.read
POST scope:  orders.write
Token:       opq_SYNTHETIC_T
Cache:       optional, explicit TTL and trusted deny marker
```

### Bước 1 — AS phản hồi hợp lệ

Mock `active:true`, đúng aud/scope và `exp` tương lai. Kiểm tra method POST, form body, RS caller authentication, principal và domain policy. Không log raw token.

### Bước 2 — AS xác nhận inactive

Mock `{"active":false}`. Assert deny invalid_token, no retry và no side effect.

### Bước 3 — Delay headers

Mock AS giữ response headers quá deadline. Assert fail closed và thời gian response hữu hạn, không tạo order.

### Bước 4 — Delay body

Mock AS gửi HTTP 200 headers nhưng chậm body. Assert RS không tạo principal từ 200 trước khi parse response hoàn chỉnh.

### Bước 5 — Malformed JSON

AS trả JSON thiếu `active` hoặc `active` string. Assert reject với protocol error thay vì active token.

### Bước 6 — TCP blackhole

Chạy controlled fault proxy trong môi trường test để drop packets. Xác minh đúng connect timeout (không nhầm fast refused) và no credential leak.

### Bước 7 — Retry transient có giới hạn

AS timeout attempt một, active=true attempt hai. Bật tối đa một retry trong total deadline; assert số HTTP AS calls và policy checks đúng.

### Bước 8 — Không retry kết luận token inactive

AS active:false ngay. Assert chỉ một request, không retry, không negative-cache dependency failure.

### Bước 9 — Test circuit breaker

Gây nhiều AS 503/timeouts, breaker OPEN, thử HALF_OPEN probes; AS hồi phục thì breaker CLOSED. `active:false` không tính là AS outage.

### Bước 10 — Pool saturation

Giữ nhiều AS calls pending; sinh requests đồng thời; assert connection limits, pool acquire deadlines và cleanup sau timeout.

### Bước 11 — Positive cache hết TTL

Làm cache T còn fresh lúc `t0`, tiến fake clock qua TTL, AS timeout. Assert **không stale-if-error** ngoài policy; scope/aud/exp vẫn enforced.

### Bước 12 — Revocation race

Giữ AS response active:true trước revoke, áp trusted deny marker rồi release response cũ. Assert conditional cache write fail và token tiếp tục bị deny.

### Bước 13 — Client cancellation

Ngắt inbound request trước AS response, verify cancellation, no background infinite retry và không business side effect.

### Bước 14 — Wrong audience/insufficient scope

AS phản hồi nhanh active:true nhưng sai `aud` hoặc thiếu `orders.write`. Assert lỗi token policy hoặc scope 403 tương ứng, không phân loại thành timeout.

### Bước 15 — WebFlux virtual time

Dùng StepVerifier để test timeout/retry/cancel logic; sau đó dùng real WebClient với mock AS cho network transport.

### Bước 16 — DPoP/mTLS

Giả lập sender-constrained token khi AS timeout. Assert không fallback sang Bearer dù holder proof có mặt.

### Bước 17 — Multi-region/AS replicas

Một AS replica nhanh, một replica chậm. Đo p95/p99 và verify không chuyển sang AS sai issuer; deny-wins nếu revoke state stale.

### Bước 18 — Recovery

Loại bỏ fault, AS trả valid token. Assert app có thể xác minh lại và circuit breaker không stuck; timeout không bị cache thành token revoked.

### Bước 19 — Gateway contract

Test public route để chắc chắn gateway không biến 503/504 thành 200 hoặc login redirect, trace được timeout boundary.

### Bước 20 — Báo cáo kết quả

Lưu latencies, error classes, AS attempts, no-side-effect proofs, resource metrics, cache freshness và recovery. Không ghi production token/credentials/PII vào artifacts.

## 23. Checklist production cho bài Kiểm thử timeout

1. Có local mock AS cho controlled response delays.
2. Có fast-valid và fast-inactive control cases.
3. Phân biệt pool/DNS/connect/TLS/write/read/whole-operation timeout.
4. Không gọi fast refused là TCP timeout.
5. Không đồng nhất AS HTTP 503 với socket timeout.
6. Không tin HTTP 200 trước khi JSON hoàn chỉnh.
7. Validate `active` là boolean.
8. Validate issuer/audience/expiration/token kind.
9. Scope denial khác AS timeout.
10. AS caller 401/403 khác user token invalid.
11. Không tạo principal khi chưa có trusted response.
12. Không phát sinh business side effect trước auth.
13. Dependency timeout có HTTP error mapping đúng contract.
14. Test error mapping qua Spring filter chain.
15. Test public gateway path, không chỉ controller.
16. `opaqueToken()` trong Spring Security Test không thay HTTP introspection test.
17. Đếm AS HTTP attempts thực tế.
18. Per-attempt timeout không thay total deadline.
19. Total deadline bao retry backoff/jitter.
20. `Retry-After` không vượt remaining budget.
21. Không retry `active:false`.
22. Không retry scope/audience/issuer/expiry denial.
23. Không retry TLS trust failure.
24. Không retry AS caller 401 cùng credential.
25. Có global retry budget.
26. Kiểm tra proxy/service mesh retry duplication.
27. Circuit breaker không count inactive tokens như AS failures.
28. Có pool acquire timeout và bounded queue.
29. Có bulkhead/concurrency cap.
30. Single-flight theo token/resource/caller context nếu cần.
31. Không dùng `sub` làm key single-flight.
32. Cancellations không để background retries vô hạn.
33. Connections/futures được dọn sau timeout.
34. WebFlux không block event loop.
35. Reactor virtual time test operators.
36. Real network tests cho socket/TLS.
37. Positive cache TTL không vượt `exp`.
38. Nếu thiếu `exp`, TTL hữu hạn theo contract hoặc no cache.
39. Không dùng sliding positive TTL.
40. Không negative-cache timeout như revoked token.
41. Stale-if-error không phải chính sách mặc định.
42. Trusted revoke marker thắng cached active result.
43. Late `active:true` response bị fencing sau revoke.
44. Có event-before-key-mapping race test nếu liên quan.
45. Revocation event channel lag phải có degraded-mode policy.
46. Cache key có issuer/tenant/resource/caller context.
47. Không fallback gửi raw token tới unknown AS.
48. Redis outage + AS timeout → fail closed.
49. Multi-region failover không sử dụng stale allow ngoài policy.
50. DPoP/mTLS proof không thay active-state verification.
51. Sender-constrained token không bị downgrade.
52. Có token spraying/noisy-neighbor tests.
53. Không log raw token hoặc Basic secret.
54. Không dùng token fingerprint làm high-cardinality metric label.
55. Metrics phân loại connect/read/pool/total timeout.
56. Cảnh báo AS 429/503 và retries amplification.
57. Alert caller 401/403 sau secrets rotation.
58. Có runbook AS outage và recovery.
59. Test sau AS hồi phục, không giữ false inactive cache.
60. Test breaker HALF_OPEN→CLOSED.
61. Gateway deadline lớn hơn RS auth deadline có margin.
62. Test delay trước/giữa/sau headers.
63. Dùng barrier/latch cho concurrency races.
64. Có test tolerance rõ phù hợp CI.
65. Không load/stress test trên AS production không được phép.
66. Test cancellation và connection pool cleanup.
67. Dùng synthetic token/credentials.
68. Test no business side effect độc lập status.
69. Review Spring/Reactor/HTTP client version semantics.
70. Lưu evidence an toàn không lộ token/PII.

## 24. Những lỗi test thường gặp

| Anti-pattern | Vì sao nguy hiểm | Giải pháp |
| --- | --- | --- |
| Chỉ test `active:true` và `active:false` | Bỏ dependency failure | Thêm delay/stall/partial-body |
| Dùng port đóng cho connect timeout | Connection refused thường rất nhanh | Controlled network packet drop |
| Test bằng sleep tùy tiện | Flaky, thiếu điểm đồng bộ | Latch/barrier và virtual time |
| Dùng JUnit `@Timeout` làm HTTP client timeout | Chỉ giới hạn test, không cấu hình socket | Configure actual client |
| Mock principal bằng `opaqueToken()` để test AS timeout | Không gọi RFC 7662 | Real introspector + mock AS |
| Chỉ assert HTTP 503 | Controller có thể đã ghi dữ liệu | Side-effect assertions |
| Catch mọi error, return cached admin | Fail-open/privilege escalation | Fail closed and classify errors |
| Cache timeout thành `active:false` | Sai trạng thái token | Transient errors riêng |
| Stale `active:true` khi AS down | Chấp nhận token revoked | Freshness+deny policy |
| Retry token inactive/scope denial | Không phải transient | Error classifier |
| Retry không có total deadline | Request latency/AS load vượt ngưỡng | Outer deadline + budget |
| Không biết gateway có retry | Amplification | Count mock AS requests |
| Tắt TLS verification khi test | Token/secret exfiltration | Trusted test certificates |
| Chọn AS nào trả active nhanh | Có thể là replica stale | Authoritative deny/consistency |
| Không test cleanup | Socket/thread leaks | Resource metrics |
| L1 cache bypass deny marker | Token revoked vẫn pass | Deny-aware read/fencing |

## 25. Kết luận

**Kiểm thử timeout** của **OAuth 2.0 opaque token** không chỉ là làm cho AS phản hồi chậm rồi chờ HTTP lỗi. Đây là việc chứng minh một **Resource Server không được cấp quyền khi chưa xác minh được token qua RFC 7662**, không nhầm timeout với `active:false`, `insufficient_scope` hoặc wrong audience, và không để retries/connection pools làm outage lan rộng.

Một bộ test đáng tin phải kết hợp **các phase pool/DNS/TCP/TLS/read**, **per-attempt và total deadlines**, Spring Security Servlet/WebFlux, virtual time, controlled HTTP/network faults, retry/bulkhead/circuit breaker, cache TTL và revocation race. Kết quả cần quan sát được: **không principal giả, không business side effects, thời gian chờ có giới hạn, không stale-token fail-open, và phục hồi đúng khi AS hoạt động lại**.

### Tài liệu tham khảo

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** grants, client authentication and scopes.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** invalid request/token/scope semantics and Bearer handling.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active`, `scope`, `aud`, `exp`, protected introspection endpoint.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revoke lifecycle and RS visibility.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** audience/resource isolation.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** certificate-bound token usage.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender proof and replay protection.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** OAuth security recommendations.
- **RFC 9110 — HTTP Semantics:** status codes, retry and idempotency considerations.
- **Spring Security Reference — OAuth 2.0 Resource Server / Opaque Tokens:** introspection and principal mapping.
- **Spring Security Reference — Reactive OAuth 2.0 Resource Server:** `ReactiveOpaqueTokenIntrospector`.
- **Spring Security Test Reference — MockMvc/WebTestClient and opaqueToken():** mock authorization vs live introspection.
- **Spring Framework Reference — RestTemplate, WebClient and ClientHttpRequestFactory:** HTTP client setup.
- **Project Reactor Reference — Retry, timeout, cancellation, backpressure:** reactive composition.
- **Reactor Test Reference — StepVerifier and VirtualTimeScheduler:** virtual time tests.
- **OkHttp MockWebServer reference:** local HTTP responses with delayed headers/body.
- **WireMock documentation:** HTTP stub/fault testing.
- **Toxiproxy documentation:** controlled network faults.
- **Resilience4j documentation — Retry, CircuitBreaker, Bulkhead, TimeLimiter:** dependency resilience.
- **Redis documentation — Expiration, scripting and replication:** cache/deny consistency.
- **OWASP API Security Top 10:** authentication, authorization and resource consumption threats.
- **OWASP Logging Cheat Sheet:** avoid token/PII leakage in logs and metrics.
- **OWASP Secrets Management Cheat Sheet:** RS introspection credentials lifecycle and rotation.

