# Kiểm thử error response của OAuth 2.0 opaque token: từ RFC 7662 tới Spring Security và API Gateway

> **Chương:** Testing opaque token  
> **Bài học:** Kiểm thử error response  
> **Phạm vi:** OAuth 2.0 opaque access token, Bearer HTTP authentication, Authorization Server (AS), Resource Server (RS), RFC 7662 introspection, Spring Security Servlet/WebFlux, MockMvc, WireMock, API Gateway, caching và các ứng dụng nhiều API/tenant.  
> **Kết quả mong đợi:** Tự thiết kế được một **test suite chứng minh lỗi được phản hồi đúng** về HTTP status, `WWW-Authenticate`, JSON Problem Details, privacy, retry, side effects và log/metrics. Đặc biệt, biết kiểm tách biệt **token không hợp lệ**, **token hợp lệ nhưng thiếu quyền**, **AS không khả dụng** và **lỗi nghiệp vụ**.

## 1. Vì sao “test API trả 401” chưa đủ?

Trong ứng dụng Resource Server sử dụng opaque token, một request tới `/api/orders` có thể bị từ chối ở nhiều tầng:

```text
Client Authorization header
  -> BearerTokenResolver
  -> SecurityFilterChain / BearerTokenAuthenticationFilter
  -> OpaqueTokenIntrospector
  -> Remote AS /oauth/introspect
  -> OAuth2AuthenticatedPrincipal + authorities
  -> HTTP authorization (scope / method)
  -> Domain authorization (tenant / owner / ACL)
  -> Controller / persistence / side effects
  -> Gateway / public response
```

Cùng một `401` có thể xảy ra do token đã revoke hoặc do hệ thống **gắn nhầm AS timeout thành invalid token**. Cùng một `403` có thể xảy ra do thiếu scope, lỗi CSRF, owner khác, hoặc một bộ lọc mặc định chặn mọi request. Chỉ assert `status().isForbidden()` không chứng minh đã kiểm đúng scope.

Một test error response tốt phải kiểm ít nhất **năm mặt**: **nguyên nhân thực, HTTP status, authentication challenge, error body, tác động bảo mật**. Các ca cần quan sát thêm **AS call count**, credential caller, cache behavior và log redaction.

## 2. Kiến trúc đường đi của lỗi

```mermaid
flowchart TD
    C[Client gửi Bearer T] --> G[Gateway]
    G --> F[RS Bearer filter]
    F --> R[BearerTokenResolver]
    R -->|Malformed| E400[400 invalid_request]
    R --> I[OpaqueTokenIntrospector]
    I --> AS[AS RFC 7662]
    AS -->|200 active:false| E401[401 invalid_token]
    AS -->|200 active:true| P[Principal + scopes]
    AS -->|401 caller secret| EU[Upstream auth failure]
    AS -->|429/503/timeout| EU
    P --> A[Scope / audience / tenant / owner]
    A -->|Deny| E403[403/404 authz policy]
    A -->|Allow| OK[Business 2xx]
    EU --> FC[Fail closed: không tạo principal]
    FC --> E5[5xx theo app failure contract]
    E400 --> RESP[Public status + headers + body]
    E401 --> RESP
    E403 --> RESP
    E5 --> RESP
    OK --> RESP
```

**Lưu ý:** nhánh AS outage → public `5xx` trong sơ đồ là **chính sách API mục tiêu** cần code mapping tương ứng. Không mặc định Spring Security hoặc mọi phiên bản tự chuyển timeout thành `503`.

Test phải xác minh **cả nhánh quyết định và response thực tế ngoài gateway**, không chỉ từng method trong service.

## 3. Các chuẩn cần đưa vào test oracle

Một **test oracle** là căn cứ khách quan để biết response đúng hay sai.

| Nguồn | Điều phải kiểm |
| --- | --- |
| [RFC 6750 `3](https://www.rfc-editor.org/rfc/rfc6750.html#section-3) | `WWW-Authenticate: Bearer` và challenge parameters |
| [RFC 6750 `3.1](https://www.rfc-editor.org/rfc/rfc6750.html#section-3.1) | `invalid_request`, `invalid_token`, `insufficient_scope`; status 400/401/403 được khuyến nghị |
| [RFC 7662 `2.2](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2) | Introspection HTTP 200 + `active:false` là kết quả hợp lệ, không phải AS outage |
| [RFC 7662 `2.3](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.3) | AS trả HTTP 401 khi RS introspection caller credentials không hợp lệ |
| [RFC 7662 `4](https://www.rfc-editor.org/rfc/rfc7662.html#section-4) | Cache không được kéo dài response qua `exp` nếu response có `exp` |
| [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457.html) | `application/problem+json`, `type/title/status/detail/instance` và tránh lộ thông tin |
| Spring Security Resource Server docs | Default introspection, scope mapping, `BearerTokenAuthenticationEntryPoint`, `BearerTokenAccessDeniedHandler` |
| OpenAPI/team error contract | Application-specific `code`, public body, status mapping 503/502/504, trace ID |
| Domain policy | Quyết định 403/404 khi thiếu owner/tenant; no side effects |
| Gateway/SDK contract | Không xóa Bearer challenge, không tự logout khi AS unavailable |

**Không biến tùy chọn của đội dự án thành yêu cầu của RFC.** Ví dụ `503` cho AS timeout, `problem+json` body, `trace_id` và `AUTH_AS_UNAVAILABLE` là policy ứng dụng; test đúng dựa trên hợp đồng đã triển khai.

## 4. Năm lớp kiểm thử bổ sung cho nhau

| Tầng test | Input | Assertion trọng tâm | Điều nó **không** chứng minh |
| --- | --- | --- | --- |
| Unit mapping | Internal error category | Code/status/retry/redaction | HTTP security filter đã chạy |
| Unit authorization | Principal/authorities giả | Scope/domain conditions | Token thực được introspect |
| Integration AS HTTP stub | Raw Bearer + fake AS HTTP | Filter→AS→response, `active`/credential | Gateway không rewrite lỗi |
| Multi-service/gateway E2E | Client gọi public URL | Status/header/body tới client | Tự chứng minh AS replication production |
| Chaos/load/client | Timeout, circuit breaker, concurrency | Fail closed, SLO, retry budget | Giá trị pháp lý/QA nội dung |

Đừng cố làm tất cả bằng một unit test; cũng đừng chỉ có E2E chậm, không cô lập được nguyên nhân.

Một test suite tốt có **nhiều unit tests nhanh** và **một nhóm contract/negative integration tests không được phép bị bỏ** khi release.

## 5. Chuẩn hóa fixture trước khi viết tests

Tạo synthetic tokens **không phải credential thật**:

```text
T_READ          = it-orders-read-A
T_WRITE         = it-orders-write-A
T_EXPIRED       = it-expired-A
T_REVOKED       = it-revoked-A
T_UNKNOWN       = it-unknown
T_BILLING       = it-billing-only
T_TENANT_B      = it-tenant-B
T_BAD_FORMAT    = it-malformed
T_DPOP          = it-dpop-bound
```

Một fixture ổn định chứa:

```json
{
  "active": true,
  "sub": "test-user-A",
  "scope": "orders:read",
  "aud": ["https://api.example.test/orders"],
  "iss": "https://as.example.test",
  "exp": 1893499200,
  "client_id": "test-web-client",
  "tenant_id": "tenant-A"
}
```

Đây là **fixture ứng dụng mở rộng RFC 7662**: `tenant_id` không phải claim bắt buộc; `aud`/`iss` phải theo contract AS. Mốc `exp` là Unix epoch seconds ví dụ, **test phải dùng thời gian cố định hoặc tính expiry động** để không thành flaky khi đồng hồ tiến.

Không commit raw production access tokens, client secrets hoặc PII vào fixture. Với AS mock, Basic credential chỉ là **test-only**.

## 6. Test input, output và quan sát phụ trợ

Mỗi test case nên được mô tả bằng tuple:

```text
Given:
  resource, AS caller, raw token, AS response/latency,
  gateway, cache, role, tenant, domain fixture

When:
  HTTP method + path + Authorization header

Then:
  public status
  WWW-Authenticate
  Content-Type and error body
  protected-data exposure = none on deny
  side-effects count = 0 on deny
  AS call count / protocol request
  error category + trace correlation
  retry behavior
```

Đặc biệt, `401 invalid_token` đúng status nhưng **đã thực hiện write DB trước khi reject** vẫn là lỗi nghiêm trọng.

Test phải kiểm service/repository **không được gọi**, transaction rollback hoặc DB state không thay đổi, tùy nơi authorization diễn ra.

## 7. `401` khi không có access token

Request:

```http
GET /api/orders/A-101 HTTP/1.1
Host: api.example.test
```

Response Bearer thường kỳ vọng:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Cache-Control: no-store
```

Assertion:

- Đúng `401` với Bearer challenge.
- Không có scope/tenant/owner data.
- Không gọi introspection AS vì không có token.
- Không tạo `Authentication` hợp lệ.
- Nếu có body, không bắt buộc Bearer error `invalid_token` cho missing credentials.
- Gateway không đổi `401` thành HTML login redirect cho machine-to-machine API nếu contract yêu cầu pure HTTP API.

[RFC 6750](https://www.rfc-editor.org/rfc/rfc6750.html) khuyến nghị không thêm error code khi request hoàn toàn thiếu authentication information.

## 8. `401 invalid_token` khi token bị revoke

AS giả lập trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

RS cần từ chối:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Cache-Control: no-store
```

Kiểm:

1. AS thực sự nhận `POST /introspect` cho synthetic token.
2. AS trả HTTP 200, không phải HTTP 401.
3. RS không tạo principal.
4. RS response có Bearer invalid-token semantics.
5. Không reveal lý do revoked/expired/user ID.
6. Không retry introspection cho `active:false` chỉ vì response có `active:false`.
7. Không gọi domain controller/repository protected data.

`active:false` cũng có thể là token unknown hoặc AS caller không có quyền xem token cụ thể; **không suy token bị thu hồi toàn cục từ một introspection caller**.

## 9. `403 insufficient_scope` với token active

AS fixture:

```json
{
  "active": true,
  "sub": "test-user-A",
  "scope": "orders:read",
  "aud": ["https://api.example.test/orders"]
}
```

HTTP client gửi:

```http
POST /api/orders/A-101/cancel HTTP/1.1
Authorization: Bearer it-orders-read-A
```

Nếu endpoint yêu cầu `SCOPE_orders:cancel`:

- RS xác thực token thành công.
- AS call thành công; `active:true`.
- Authorities phải có `SCOPE_orders:read`, **không tự có** `SCOPE_orders:cancel`.
- HTTP `403` (thường có `error="insufficient_scope"` khi handler nhận biết OAuth2 Authentication).
- Không cancel order.
- Không tạo client action “refresh token ngay” chỉ vì `403`.

**Đừng chỉ assert 403:** một `403` do CSRF filter có thể khiến test scope “xanh” dù scope rule bị vô hiệu hóa.

## 10. `400 invalid_request` khi Bearer transport sai

Các input cần test:

```text
Authorization: Bearer             (thiếu token)
Authorization: Bearer T1, Bearer T2   (giá trị header lẫn lộn)
Authorization: Bearer <malformed-characters>
Header Bearer + form/query token đồng thời (khi endpoint/resolver cho phép)
Header quá dài hoặc có ký tự xuống dòng
Request lặp tham số token
```

Với Bearer transport sai, RFC 6750 mô tả `invalid_request` và khuyến nghị `400`. Nhưng **default Spring `DefaultBearerTokenResolver` có policy riêng** về chấp nhận query/form tokens (thường không bật); hãy kiểm **effective resolver config** và actual response, không ép mọi input thành cùng một lỗi.

Phân biệt với:

```json
{"quantity":-1}
```

đó là validation của business body, không phải OAuth `invalid_request` dù cùng dùng HTTP 400.

## 11. Test cú pháp `WWW-Authenticate`, không chỉ substring

Không đủ:

```java
.andExpect(header().string("WWW-Authenticate",
    containsString("invalid_token")))
```

Để kiểm contract mạnh hơn, cần parser/tập assertions:

- Auth-scheme đúng `Bearer`.
- Challenge tồn tại cho authn failure.
- `realm` theo policy, không lặp.
- `error` thuộc RFC 6750 codes và không bị quote/escaping sai.
- `error_description` nếu có, không chứa CRLF/newline/control characters.
- Không có raw token, client secret, exception message trong header.
- `scope` ở insufficient-scope chỉ xuất hiện khi disclosure policy cho phép.
- Nếu gateway có nhiều challenges, không trộn Basic từ AS introspection vào Bearer của RS.

Có thể dùng parser test helper đơn giản cho config cố định; với general HTTP auth parser, **không split bằng dấu phẩy tùy tiện** khi giá trị quoted có escapes.

## 12. Test RFC 9457 `application/problem+json`

Nếu API công bố Problem Details:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://errors.example.test/auth/invalid-token",
  "title": "Unauthorized",
  "status": 401,
  "detail": "The request could not be authenticated.",
  "instance": "urn:request:it-42",
  "code": "AUTH_INVALID_TOKEN",
  "trace_id": "it-42"
}
```

Test:

- `status` trong body **khớp HTTP status** do server phát, theo RFC 9457.
- `type` là problem type ổn định, không phải một URL nội bộ chứa secret.
- `code` extension của ứng dụng ổn định qua các service versions.
- `detail` là text cho người đọc; client **không parse text** để quyết định recovery.
- `trace_id` an toàn, không liên quan trực tiếp raw token.
- `instance` không copy request URL query chứa OAuth code/state/token.
- `WWW-Authenticate` vẫn có sau khi error body được thêm.

**Problem Details là tùy chọn ứng dụng**, không phải bắt buộc để tuân RFC 6750.

## 13. AS 401 caller credential lỗi: test khác `active:false`

AS giả lập:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="introspection"
Content-Type: application/json

{"error":"invalid_client"}
```

Đây có thể là **credential Orders RS dùng để introspect bị sai**. Test phải bảo đảm:

- Không tạo principal từ T, kể cả T là token active ở AS thật.
- Internal category là `AS_CALLER_AUTH_FAILURE`, không `TOKEN_REVOKED`.
- Không forward `WWW-Authenticate: Basic` của AS ra OAuth client.
- Không phản chiếu `invalid_client` và AS registration identifiers trong public body.
- Có alert/metric cho secret rotation/config fault.
- Public response theo **policy đã cấu hình**; ví dụ `503 AUTH_AS_UNAVAILABLE` hoặc một `5xx` generic.
- Không giả định Spring Security mặc định map AS 401 thành public 503; phải test response thực của chính build/version.

**RS caller credential** và **user access token** là hai loại credential độc lập. Test không được để frontend refresh token user khi server-side secret sai.

## 14. Test AS 429, 503, timeout và TLS error

Những fault cần tạo tách biệt:

| AS fault | Security invariant | Loại đo thêm |
| --- | --- | --- |
| `429 Too Many Requests` | Không tạo unauthenticated principal | Bounded retries, backoff, quota |
| `500` | Fail closed | Retry policy / error body |
| `503` | Fail closed | Circuit breaker / Retry-After policy |
| Connect timeout | Không chờ vô hạn | Connect deadline, no AS fallback |
| Read timeout | Không cấp quyền | Read deadline, total deadline |
| TLS trust mismatch | Không tắt TLS verification | Trust error classification |
| Connection reset | Không tạo principal | Retry cap |
| Malformed JSON | Không parse thành `active:true` | Schema validation |
| Empty body | Không tạo principal | Error propagation |
| Circuit breaker OPEN | Không cho qua | Failure category, latency |
| Bulkhead full | Không cho qua | Load shedding |

Nếu ứng dụng có **positive introspection cache còn TTL**, được phép reuse **chỉ** theo policy đã phê duyệt; test expired entry + AS outage phải reject. **Không coi AS timeout là bằng chứng token bị revoke**.

Không dùng retry/connection timeouts thực tế dài trong unit tests; dùng test clock, mock HTTP fault hoặc các deadline nhỏ có giới hạn.

## 15. Spring Security `opaqueToken()` helper không test AS

Theo [Spring Security Testing OAuth2](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html), `SecurityMockMvcRequestPostProcessors.opaqueToken()` tạo một `BearerTokenAuthentication` với principal/authorities giả.

Ví dụ:

```java
mvc.perform(get("/api/orders/A-101")
        .with(opaqueToken()
            .authorities(
                new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isOk());
```

Test này **phù hợp** để kiểm:

- Scope/authority rules.
- Owner/tenant domain checks.
- Controller/principal mapping.
- Method security.
- Response serialization sau khi authenticated.

Nó **không chứng minh**:

- Client thật gửi Bearer header.
- `BearerTokenResolver` hoạt động.
- HTTP call đến AS.
- AS trả `active:false`/caller 401.
- Introspection client credentials, timeout, cache hoặc revocation.

**Không dùng `.with(opaqueToken())` để “test token bị revoked”**: nó đã cấy Authentication thành công.

## 16. Ba phương án tạo AS behavior trong tests

| Phương án | Cách thực hiện | Phạm vi đúng |
| --- | --- | --- |
| Mock `OpaqueTokenIntrospector` | Mockito delegate trả principal hoặc ném exception | Filter/provider mapping, nhanh |
| WireMock/MockWebServer làm AS | Stub HTTP `/introspect`, RS dùng HTTP client thật | Form POST, Basic caller credential, network errors, RFC7662 wire |
| AS test instance/integration environment | Chạy AS thật/test container | End-to-end AS rules, grants, revoke, caller authorization |

Dùng mock introspector để test `401` từ `BadOpaqueTokenException`, nhưng **không khẳng định HTTP 200 active:false semantics đã kiểm**, vì không có network call.

Dùng HTTP AS stub để kiểm request thực từ Spring Security introspector, nhưng nếu AS thật có caller-specific response projection, cần test contract thêm với AS thật/staging.

Không dùng test OAuth server mock để gửi real production token hoặc secret.

## 17. Ví dụ test app bảo vệ Orders GET/POST

Một Spring Security Servlet config tối giản:

```java
@Configuration(proxyBeanMethods = false)
@EnableWebSecurity
class TestOrdersSecurity {

    @Bean
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/api/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults()));
        return http.build();
    }
}
```

Lưu ý:

- Cần imports, dependency BOM và real controller route.
- Nếu đây là pure stateless Bearer-only API, **cấu hình CSRF phải có chủ đích** cho POST; nếu CSRF đang bật, test POST có thể `403` do thiếu CSRF chứ không phải scope.
- `securityMatcher("/api/**")` chỉ bảo vệ routes khớp; cần fallback SecurityFilterChain bảo vệ mọi path còn lại.
- Nếu app custom `OpaqueTokenIntrospector` bean, phải kiểm Boot properties có thực sự được dùng.
- Scope từ introspection mặc định được map thành `SCOPE_...` authorities theo Spring docs.

## 18. WireMock dynamic port và test-only introspection credentials

Một test class dựng AS HTTP stub, không cần AS thật:

```java
@SpringBootTest
@AutoConfigureMockMvc
class OrdersOpaqueErrorIT {

    static final WireMockServer as = new WireMockServer(
        wireMockConfig().dynamicPort());

    static {
        as.start();
    }

    @AfterAll
    static void stopAs() {
        as.stop();
    }

    @DynamicPropertySource
    static void introspectionSettings(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.introspection-uri",
            () -> as.baseUrl() + "/oauth/introspect");
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-id",
            () -> "orders-rs-test");
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-secret",
            () -> "test-only-secret");
    }

    @Autowired
    MockMvc mvc;

    // Individual tests set AS stubs.
}
```

Imports cần dùng: `@SpringBootTest`, `@AutoConfigureMockMvc`, `@DynamicPropertySource`, `DynamicPropertyRegistry`, `WireMockServer`, `wireMockConfig`, JUnit `@AfterAll`. Mẫu này dựa trên static lifecycle; trong dự án thực cần quản lý server start/stop khi context cache hoặc parallel tests tái sử dụng JVM. Có thể dùng WireMock JUnit 5 extension hoặc test container nếu phù hợp.

**Test-only secrets không được tái dùng ở production.** Không có token thật/credential thật trong test output.

## 19. Stub RFC 7662 `active:false` với WireMock

Định nghĩa một AS stub:

```java
as.stubFor(post(urlEqualTo("/oauth/introspect"))
    .withBasicAuth("orders-rs-test", "test-only-secret")
    .withRequestBody(containing("token=it-revoked-A"))
    .willReturn(aResponse()
        .withStatus(200)
        .withHeader("Content-Type", "application/json")
        .withBody("{\"active\":false}")));
```

Sau đó test HTTP request:

```java
mvc.perform(get("/api/orders/A-101")
        .header("Authorization", "Bearer it-revoked-A"))
    .andExpect(status().isUnauthorized())
    .andExpect(header().string(
        "WWW-Authenticate",
        containsString("invalid_token")));
```

Nên bổ sung `as.verify(1, postRequestedFor(...))` và verify `Content-Type: application/x-www-form-urlencoded`, token nằm **trong body**, Basic auth đúng caller credential. Không assert body Problem Details nếu app chưa bật.

**Quan trọng:** Test nêu trên **kiểm thật Bearer filter và HTTP introspection**, khác hoàn toàn `with(opaqueToken())`.

## 20. Stub token active nhưng read-only

```java
as.stubFor(post(urlEqualTo("/oauth/introspect"))
    .withBasicAuth("orders-rs-test", "test-only-secret")
    .withRequestBody(containing("token=it-orders-read-A"))
    .willReturn(aResponse()
        .withStatus(200)
        .withHeader("Content-Type", "application/json")
        .withBody("""
            {
              "active": true,
              "sub": "test-user-A",
              "scope": "orders:read",
              "aud": ["https://api.example.test/orders"]
            }
            """)));
```

Với đúng SecurityFilterChain và controller GET:

```java
mvc.perform(get("/api/orders/A-101")
        .header("Authorization", "Bearer it-orders-read-A"))
    .andExpect(status().isOk());
```

Với POST cần write:

```java
mvc.perform(post("/api/orders/A-101/cancel")
        .header("Authorization", "Bearer it-orders-read-A"))
    .andExpect(status().isForbidden());
```

**Lưu ý test isolation:** nếu app bật CSRF, bổ sung CSRF token hoặc sử dụng policy stateless được cấu hình đúng để chắc rằng `403` là do scope. Nếu app không có endpoint POST tương ứng, nhận 404 không chứng minh `SCOPE_orders:write`.

## 21. Tại sao phải kiểm introspection caller Basic credential?

Có hai credentials khác nhau:

```text
Authorization: Bearer it-orders-read-A
  -> Client gửi cho Orders API.

Authorization: Basic <base64 of orders-rs-test:test-only-secret>
  -> Orders Resource Server dùng khi POST /oauth/introspect.
```

Test cần chứng minh:

- AS nhận đúng Basic credentials của RS.
- Raw bearer token được truyền trong form POST `token=...`.
- RS không vô tình dùng client credential của Billing, staging hoặc một service khác.
- AS không nhận token qua query URL.
- Không log Authorization headers.
- Credential rotation/invalid Basic dẫn tới **không authenticated principal**, không phải `active:false`.
- Khi có nhiều AS registrations, test wrong tenant/issuer caller selection.

Một test chỉ mock `introspector.introspect(...)` không thể kiểm Basic credential trên wire.

## 22. Test malformed `active` phải xem implementation thực tế

**Chuẩn RFC 7662:** `active` là Boolean:

```json
{"active":true}
```

Các response không tuân schema:

```json
{"active":"true"}
```

```json
{"active":1}
```

```json
{"scope":"orders:read"}
```

Test nên xác định hệ thống **muốn chấp nhận response đúng chuẩn** hay chủ đích hỗ trợ backward compatibility với AS bị lỗi.

**Một nuance quan trọng của Spring:** mã `SpringOpaqueTokenIntrospector` trong một số phiên bản chuyển chuỗi `"true"` bằng `Boolean.parseBoolean(...)`, nên string có thể bị **coerce thành true** thay vì bị reject. Không được khẳng định mọi thư viện mặc định strict Boolean. Nếu contract yêu cầu strict JSON Boolean, cần validator **ở tầng đọc raw response** hoặc HTTP client adapter, trước khi delegate tự convert; kiểm trực tiếp với phiên bản đang dùng.

Tests cần bảo đảm **không cấp quyền từ response malformed** theo security contract đã chốt, chứ không chỉ so với một giả định về thư viện.

## 23. Test các trường introspection khác có thể sai kiểu

Một response active không chứng minh metadata còn lại đúng:

```json
{
  "active": true,
  "sub": "test-user-A",
  "scope": {"orders": ["read", "write"]},
  "aud": 12345,
  "exp": "not-a-timestamp",
  "tenant_id": ["tenant-A"]
}
```

Các phản ví dụ cần kiểm:

- `scope` string/list theo AS contract; không tạo admin authority khi parser không hiểu.
- `aud` string/list nhưng phải chứa đúng resource identifier.
- `exp` numeric seconds; không nhầm milliseconds.
- `nbf`/`iat` numeric và ràng buộc thời gian.
- `sub` có thể thiếu với machine token; không tự gán user.
- `client_id` phải đúng principal kind hoặc grant policy.
- `tenant_id` là claim mở rộng, chỉ dùng nếu AS contract.
- `cnf` sender constraint không được bỏ qua proof.

Đừng ép tất cả fields là required nếu RFC/AS profile cho phép thiếu; nhưng **các fields ứng dụng phụ thuộc để cấp quyền phải được validate rõ**.

## 24. Test audience restriction và issuer đúng API

Token T có:

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["https://api.example.test/billing"],
  "iss": "https://as.example.test"
}
```

Khi gọi Orders, token sai audience phải **không cho access**, dù active và có `orders:read`.

Test các trường:

- `aud` đúng Orders.
- `aud` chỉ Billing.
- `aud` chứa cả Orders + Billing: theo multi-audience contract.
- `aud` chỉ prefix gần giống như `orders-admin`.
- Missing `aud` với policy bắt buộc.
- `iss` staging khi RS production.
- AS trả `active:true` nhưng response từ introspection caller sai.
- Cache hit token đã được xác minh cho resource khác.

Spring Boot `opaquetoken.introspection-uri`/`client-id`/`client-secret` **không tự tạo audience validator** cho mọi custom AS profile. Nếu ứng dụng cần audience kiểm strict, phải có custom introspector/validator và test **bean thực sự wired**, không chỉ thêm `app.expected-audience` vào YAML.

## 25. Test quyền ở tenant/owner dù token active

```text
T_A = valid Orders token, sub=Alice, tenant_id=tenant-A
Order A-101 belongs to Alice/A.
Order B-201 belongs to Bob/B.
```

Bộ negative tests:

1. Alice GET `/tenants/tenant-A/orders/A-101` → có thể thành công.
2. Alice GET `/tenants/tenant-B/orders/B-201` → phải deny.
3. Alice GET order của Bob trong tenant A → deny.
4. Alice có scope read nhưng POST delete → deny.
5. Membership Alice bị thu hồi khỏi tenant A nhưng token vẫn active → deny theo freshness SLO.
6. Client thay `X-Tenant-Id` → không tự có quyền.
7. Không rò nội dung/owner vào error body.
8. Không có side effect khi fail.
9. Nếu dùng 404 che tồn tại, assert nguyên nhân trong audit và response nhất quán.

**Một `403` do thiếu CSRF** không chứng minh tenant authorization; một `404` do route không được đăng ký cũng không chứng minh owner check.

## 26. Kiểm thử error-response vs introspection cache

Nếu dự án có positive/negative introspection cache, phải kiểm các tình huống:

```text
t=0  AS active=true, cache T for 5s
t=2  AS revokes T
t=3  RS may still return previously cached active
t=5  Cache expires; RS asks AS again
t=5  AS active=false
=> Deny from t>=5 under assumed AS consistency
```

Test cả:

- TTL không vượt `exp` nếu response có.
- Cache hit không gia hạn expiry trên read.
- AS active:false mới không bị positive cache cũ override.
- Event invalidate có tác dụng ở mọi pods.
- Delayed old active response không resurrect cache sau revoke.
- Negative caching `active:false` đúng issuer/RS caller/tenant context.
- AS outage + expired entry phải fail closed.
- Error body không bị cache chung cho user/token khác.

**Test bằng fake Clock/time provider**, tránh `Thread.sleep` trong unit tests. Với multi-pod/Redis, thêm chaos tests ở staging.

## 27. Lỗi cần assert không có side effect

Một lỗi auth xuất hiện **sau khi** dữ liệu đã bị thay đổi vẫn là lỗi nghiêm trọng.

Ví dụ khi cancel order:

```java
mvc.perform(post("/api/orders/A-101/cancel")
        .header("Authorization", "Bearer it-orders-read-A"))
    .andExpect(status().isForbidden());

verify(orderCancellationService, never())
    .cancel(anyString(), any());
```

Đây là ví dụ dùng Mockito spy/mock service; nếu endpoint thực hiện validation trước service, assertion phù hợp. Nhưng nếu business logic có transaction, side effect có thể nằm trong event bus, DB, payment provider hoặc queue:

- DB row không thay đổi.
- Không phát `order.cancelled` event.
- Không gửi payment/notification.
- Không tạo audit “success”.
- Không trả private data trong response.
- Không để một batch thực hiện một phần công việc trước denial nếu contract atomic.

**Status 403 không chứng minh side effects = 0.** Test phải kiểm đúng nơi có thể gây tác động.

## 28. Phân biệt `@ControllerAdvice` với lỗi ở filter

Opaque token authentication chạy trong Spring Security filter chain **trước MVC controller**.

```text
BearerTokenAuthenticationFilter
  -> authentication provider
  -> introspector
  -> AuthenticationEntryPoint on rejection

Authorized request
  -> Controller
  -> Domain service
  -> @ControllerAdvice on MVC exception
```

Một `@RestControllerAdvice` có thể chuẩn hóa business errors nhưng **không bảo đảm nhận được** mọi exception từ `BearerTokenAuthenticationFilter`.

Khi test Problem Details:

- Missing/invalid token phải đi qua `AuthenticationEntryPoint`.
- Thiếu scope/role qua `AccessDeniedHandler`.
- Domain business deny qua method security/exception mapping phù hợp.
- AS 401/503/timeout cần classifier **đúng security filter boundary** nếu muốn public 503.
- Nếu handler viết body sau delegate, phải tránh response đã committed.
- Đừng mất `WWW-Authenticate` khi thêm JSON body.

Có thể thiết kế một shared error writer nhưng **nguồn gọi/exception taxonomy** phải đúng tầng.

## 29. Kiểm thử `AS unavailable` phải dùng contract của ứng dụng

Khi AS trả 503 hoặc timeout, điều bất biến:

```text
No fresh trustworthy result
  => no newly authenticated principal
  => protected data inaccessible
```

Không phải bất biến của mọi Spring Security version:

```text
AS 503 => public HTTP 503
```

Bởi lẽ behavior còn phụ thuộc exception wrapping, `AuthenticationEntryPoint`, response mapper và tùy biến của hệ thống. Nếu requirement của API là:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://errors.example.test/auth/introspection-unavailable",
  "title": "Service Unavailable",
  "status": 503,
  "code": "AUTH_INTROSPECTION_UNAVAILABLE"
}
```

thì phải **triển khai classifier + HTTP response mapper tại security filter boundary** rồi test với AS stub thật. Nếu chỉ quan sát mặc định không ra 503, đó là thiếu custom implementation hoặc mismatch contract, không nên bịa assertion vượt capabilities của thư viện.

## 30. HTTP AS stub cho 503 và read timeout

Tạo response 503:

```java
as.stubFor(post(urlEqualTo("/oauth/introspect"))
    .withRequestBody(containing("token=it-as-unavailable"))
    .willReturn(aResponse()
        .withStatus(503)
        .withHeader("Content-Type", "application/json")
        .withBody("{\"error\":\"temporarily_unavailable\"}")));
```

Tạo response chậm hơn read timeout của client:

```java
as.stubFor(post(urlEqualTo("/oauth/introspect"))
    .withRequestBody(containing("token=it-read-timeout"))
    .willReturn(aResponse()
        .withStatus(200)
        .withFixedDelay(400)
        .withHeader("Content-Type", "application/json")
        .withBody("{\"active\":true}")));
```

Trong test config, đặt read timeout nhỏ hơn 400 ms và total request deadline có giới hạn. **Nếu HTTP client timeout đang là 30 giây, stub delay 400 ms không tạo timeout**.

Assertions:

- No successful Authentication/authorized body.
- HTTP public response theo **app error contract thực tế**, ví dụ 503 nếu đã custom.
- Không có `WWW-Authenticate: Bearer error="invalid_token"` khi status là dependency error theo policy.
- Không đưa AS internal error payload ra public.
- Request không treo quá total timeout budget.
- Số lần retry hữu hạn, không avalanche khi nhiều callers đồng thời.

## 31. Cách viết test cho public 503 mà không “giả lập kết quả”

Trong ứng dụng đã có custom AS-error mapper trả 503:

```java
@Test
void asUnavailableShouldFailClosedAndUsePublicServiceError()
        throws Exception {

    as.stubFor(post(urlEqualTo("/oauth/introspect"))
        .willReturn(aResponse().withStatus(503)));

    mvc.perform(get("/api/orders/A-101")
            .header("Authorization", "Bearer it-as-unavailable"))
        .andExpect(status().isServiceUnavailable())
        .andExpect(header().string("Cache-Control",
            containsString("no-store")))
        .andExpect(jsonPath("$.status").value(503))
        .andExpect(jsonPath("$.code").value(
            "AUTH_INTROSPECTION_UNAVAILABLE"));

    // Also assert no service/repository read and no success event.
}
```

**Đây là contract test cho implementation đã custom**, không phải test sẽ pass trên mọi default `SpringOpaqueTokenIntrospector` setup. Để có test runnable, phải có mapper/filter-level error writer đúng thực tế.

Nếu dự án chưa định nghĩa mapper 503, trước hết ghi một **characterization test** quan sát phản hồi mặc định cùng version, rồi đề xuất/change policy; không đổi assertions để “làm test xanh” mà đánh mất phân loại AS outage.

## 32. Phân loại AS errors bằng một test table

Tách internal categories khỏi HTTP public status:

| AS observation | Internal category | Có phải token invalid? |
| --- | --- | --- |
| 200 `active:true` | `TOKEN_ACTIVE` | Không |
| 200 `active:false` | `TOKEN_REJECTED` | Có, không usable ở caller này |
| 200 malformed body | `AS_PROTOCOL_FAILURE` | **Chưa chứng minh** |
| 401 caller credential | `AS_CALLER_AUTH_FAILURE` | **Chưa chứng minh** |
| 403 caller policy | `AS_CALLER_POLICY_FAILURE` | **Chưa chứng minh** |
| 429 | `AS_RATE_LIMITED` | **Chưa chứng minh** |
| 500/502/503/504 | `AS_DEPENDENCY_FAILURE` | **Chưa chứng minh** |
| Timeout/connection reset | `AS_NETWORK_FAILURE` | **Chưa chứng minh** |
| TLS hostname/trust failure | `AS_TRUST_FAILURE` | **Chưa chứng minh** |
| Circuit breaker OPEN | `AS_CIRCUIT_OPEN` | **Chưa chứng minh** |

Hai loại test:

- Unit test classifier: đúng enum/category theo HTTP exception.
- WireMock/filter integration: đúng HTTP public result và invariant fail closed.

**Không catch mọi `OAuth2IntrospectionException` rồi biến thành `BadOpaqueTokenException`**: cách đó có thể làm client logout hàng loạt vì lỗi server.

## 33. Test `WWW-Authenticate` không bị gateway làm mất

Giả sử RS trả:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Type: application/problem+json
```

Gateway có thể sai:

```http
HTTP/1.1 302 Found
Location: /login
Content-Type: text/html
```

hoặc bỏ `WWW-Authenticate` khi chuẩn hóa JSON body.

E2E test ngoài gateway cần assert:

- Public status/headers/body vẫn theo machine API contract.
- `realm` đúng API, không dùng realm của AS introspection Basic.
- Gateway không đổi 401 thành 200 JSON error.
- Không thêm HTML login redirect cho machine-to-machine client nếu contract Bearer-only.
- Không retry request từ gateway khiến AS bị gọi nhiều lần không kiểm soát.
- Cache-Control vẫn an toàn.
- No protected data and no side effect on deny.

**MockMvc không đi qua gateway**, nên không thể kết luận external public response giống kết quả controller test.

## 34. HTTP 429 của AS khác HTTP 429 của Resource Server

Hai tình huống:

```text
Orders API rate limits user/client:
  client hits Orders 429.
  Client may respect Retry-After within API quota contract.

AS rate limits Orders introspection client:
  Orders calls AS and receives 429.
  RS cannot verify token.
  Public response may be 503 or another documented dependency error.
```

Test phải biết ai là owner của quota. Nếu AS 429 được copy thẳng ra client, SDK có thể hiểu là user bị rate-limit và không biết hệ thống bị AS-side saturation.

Các assertions:

- AS 429 không tạo Authentication.
- Retry count hữu hạn và có backoff/jitter theo policy.
- `Retry-After` từ AS không được copy bừa khi ý nghĩa quota không thuộc caller.
- Client 429 ở RS không tự đổi thành `invalid_token`.
- Trong burst, AS QPS/retry amplification vẫn nằm trong budget.
- Error body/metrics phân biệt `as_rate_limited` và `api_client_rate_limited`.

## 35. Kiểm thử `Retry-After` và idempotency

Ví dụ public response:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 3
Content-Type: application/problem+json
```

Test:

- `Retry-After` có integer seconds không âm hoặc HTTP-date hợp lệ.
- Không phát header nếu không có cơ sở ước tính/contract phù hợp.
- Client chỉ retry khi method/idempotency policy cho phép.
- Một `POST /payments/transfer` không lặp side effects vì retry.
- Có deadline tổng và max attempts.
- Retry không sử dụng access token đã biết invalid.
- Retry gặp 401 invalid_token không biến thành retry storm.
- Nếu AS rate-limit đủ lớn, circuit breaker/bulkhead không “retry đến chết”.

Không dùng `Thread.sleep(3000)` trong unit tests để kiểm retry; dùng fake scheduler, probe HTTP attempts hoặc integration timeout budget có giới hạn.

## 36. SDK behavior khi gặp `401`, `403`, `503`

Một client SDK có thể có decision table:

| Response | Hành động |
| --- | --- |
| 401 + Bearer challenge không có error | Xin authentication nếu hiện chưa có token |
| 401 + `invalid_token` | Reacquire/refresh theo OAuth client policy, thử lại tối đa giới hạn |
| 400 + `invalid_request` | Sửa cú pháp Bearer request, không retry y hệt |
| 403 + `insufficient_scope` | Xin grant phù hợp, không refresh cùng scope mãi |
| 403/404 domain deny | Dừng, không lặp request hy vọng tăng quyền |
| 503 AS unavailable theo API contract | Retry có budget nếu idempotent, không logout |
| 429 local quota | Tôn trọng rate limit/Retry-After |
| 502/504 gateway | Quyết định retry theo idempotency và total deadline |

Test client thật bằng mock HTTP server: `401` liên tục không tạo refresh loop vô hạn; `503` không xóa session hàng loạt; `403` không tự request rộng hơn permission model.

**Recovery behavior là một phần của error semantics, không chỉ là phần “frontend xử lý sau”.**

## 37. Nhiều Resource Server: lỗi phải đồng nhất nhưng không trộn trust

Giả sử Orders và Billing cùng AS:

```text
T_orders: active=true, aud=Orders, scope=orders:read
T_billing: active=true, aud=Billing, scope=billing:invoice:read
```

Test:

1. `T_orders` gọi Orders GET → có thể 2xx.
2. `T_orders` gọi Billing GET → không authentication/authorization hợp lệ.
3. `T_billing` gọi Billing GET → có thể 2xx.
4. `T_billing` gọi Orders GET → deny.
5. Wrong-audience response là `401 invalid_token` nếu RS policy coi token unusable.
6. Đúng audience nhưng thiếu scope là `403 insufficient_scope` khi phù hợp.
7. Orders/Billing dùng **introspection caller credentials** khác nếu AS contract yêu cầu.
8. Shared cache không trả Orders principal cho Billing.
9. Các error `type`/`code` nhất quán về **nghĩa**, không ép mọi lỗi thành một status.
10. Gateway routing không làm lẫn realm/challenge.

RFC 7662 cho phép caller-specific introspection responses. Một AS có thể trả `active:false` cho Billing caller với token chỉ dành cho Orders, dù Orders caller nhận `active:true`.

## 38. Multi-tenant: test che giấu tồn tại tài nguyên

Alice của tenant A yêu cầu order B-201 của tenant B. Cấu hình domain có thể dùng:

- `403` Forbidden để chỉ rõ không có quyền, hoặc
- `404` Not Found theo **conceal existence policy**.

Test quan trọng:

- Response cho resource không tồn tại và resource bị che bởi ACL có shape an toàn tương đương theo policy.
- Không lộ owner Bob, tenant B, invoice number trong `detail`.
- Không leak từ `instance` (raw URL query) hoặc trace metadata.
- Không phát side effect.
- Tenant selector `X-Tenant-Id` không được coi là proof.
- Không dùng 401 cho membership bị thu hồi nếu token vẫn active và policy phân loại là domain deny.
- Cache `ALLOW` theo subject/tenant/policy không bị tái sử dụng cho resource khác.
- Domain metrics/audit vẫn cho biết lỗi thật ở kênh nội bộ có quyền.

`404` nhận được khi route không tồn tại **không** chứng minh ACL; phải verify domain guard đã xử lý đúng.

## 39. Negative test: nội dung lỗi không được trở thành oracle

Một attacker có thể gửi hàng nghìn tokens để suy:

```text
unknown token -> 401 "unknown"
known but revoked token -> 401 "revoked for Alice"
valid for other tenant -> 401 "belongs to tenant-B"
wrong audience -> 401 "valid for Billing"
```

Đây có thể là token-existence/metadata oracle.

Test security privacy:

- Public bodies/headers không có `sub`, email, tenant ID, raw token, `exp` cụ thể hay full audience khi không cần.
- Invalid token reasons có public category generic đúng policy.
- Timing/response shape/rate limiting không cho enumeration quá dễ.
- Internal logs lưu reason có phân quyền, retention và redaction.
- No stack traces or AS endpoint/secret identifiers in public error.
- Error `trace_id` không mở một endpoint công khai đọc internal logs.

Không hiểu nhầm rằng mọi 401 phải có body giống từng byte; **sự khác biệt chỉ được phép khi contract và privacy threat model chấp nhận**.

## 40. Header injection và dữ liệu client điều khiển

Các fields có thể bị lạm dụng:

```text
Authorization: Bearer <malformed controls>
X-Request-Id: malicious-CRLF
X-Tenant-Id: long-or-unicode
Accept-Language: unexpected strings
error_uri input controlled by upstream
```

Test:

- Không chấp nhận CRLF trong header values.
- `WWW-Authenticate` không chứa token hoặc unescaped input.
- `error_description` không phản chiếu `AuthenticationException.getMessage()` khi chứa user-provided data.
- `instance` và `trace_id` validate length/allowed characters.
- Unicode in `detail` được serialize đúng, không XSS khi UI render.
- Không trả HTML chứa reflected input nếu API expected JSON.
- No response splitting/new headers injected.
- HTTP server/proxy không normalize theo cách tạo ambiguous Bearer parsing.

Fuzzing là lớp bổ sung, không thay các test RFC contract cố định.

## 41. Property-based và fuzz testing cho Bearer resolver

Một chiến lược:

```text
Generate:
  random whitespace
  token characters
  repeated Authorization headers
  long token
  Unicode control chars
  duplicate query/form/header token methods
  mixed Basic/Bearer schemes

Invariant:
  accepted token matches allowed RFC/service transport grammar
  otherwise deny without stacktrace or private data
  no request causes successful Authentication unexpectedly
  no request hangs or creates memory blowup
```

Dùng jqwik/QuickTheories/JUnit parameterized tests tùy stack. Với mỗi input malformed, **không mặc định HTTP 400** nếu resolver có chính sách riêng; phải áp contract đã document.

Các fuzz fixtures synthetic, có cap kích thước và timeout. Đừng gửi malformed tokens đến AS production để “thử bảo mật”.

## 42. Mutation testing để tránh false positive `403`

Một suite có thể xanh vì:

```text
All POST endpoints get 403 from CSRF filter.
Tests expect 403 for missing scope.
But scope checks were removed accidentally.
```

Để phát hiện:

- Mutation: tạm bỏ `hasAuthority("SCOPE_orders:write")` → test phải fail.
- Mutation: luôn trả `active:true` → invalid-token tests phải fail.
- Mutation: bỏ audience check → wrong-audience tests phải fail.
- Mutation: nhầm AS 401 thành user invalid token → outage-classification test fail.
- Mutation: bỏ `WWW-Authenticate` → contract test fail.
- Mutation: bật allow-all fallback → no-side-effect/tenant tests fail.

Không nhất thiết dùng tool mutation tự động, nhưng có thể áp nguyên lý “**test phải thất bại nếu bảo vệ bị bỏ đi**”. Nếu `403` test vẫn xanh khi scope rule bị xóa, test đang kiểm nhầm thứ.

## 43. Concurrency: khi lỗi remote xảy ra giữa nhiều requests

Tình huống:

```text
100 simultaneous requests carry token T.
AS becomes slow.
Some requests hit cache, some miss.
One request triggers circuit breaker.
AS recovers and returns active:false.
```

Test:

- Không có request không xác minh nào được ALLOW khi AS down.
- Inflight responses không làm revoked token sống lại trong cache.
- Single-flight đúng issuer/RS/tenant context, không trộn token outcomes.
- Retry fan-out có giới hạn, không biến 100 requests thành 1000 AS calls.
- No cross-request SecurityContext/tenant leakage.
- AS unavailable error categories không làm client refresh storm.
- Response status/body consistent theo cùng policy.
- Executor saturation không biến thành fallback permissive principal.
- Cancellation cleanup in-flight futures/resources.

Một test đơn luồng với một token `active:false` không phát hiện được các lỗi concurrency này.

## 44. Fault injection, chaos và timeout budget

Một bài chaos phù hợp nên mô phỏng:

- AS 503 liên tục 10–30s trong staging.
- AS chậm tăng dần, vượt connect/read/total deadline.
- Packet loss, DNS failure, TLS trust problem.
- AS multi-replica trả state không đồng bộ.
- Credential rotation đúng lúc traffic cao.
- Redis L2 unavailable, L1 cache hết hạn.
- Gateway retry/wrapping lỗi.
- Một pod có clock skew ảnh hưởng `exp`.
- Một pod dùng security filter config cũ.

Quan sát:

```text
public HTTP errors by semantic category
p95/p99 latency for auth failures
AS introspection calls and retry attempts
cache hit/miss and age
denied protected data reads/writes
active:false vs network errors
circuit breaker state
SDK refresh/retry counts
```

**Không chạy chaos production thiếu blast-radius/rollback và phê duyệt.** Mục tiêu là chứng minh fail closed và hiểu availability degradation, không phải gây outage thật.

## 45. WebFlux: test reactive error response riêng

Trong Spring WebFlux:

| Servlet | Reactive |
| --- | --- |
| `HttpSecurity` | `ServerHttpSecurity` |
| `SecurityFilterChain` | `SecurityWebFilterChain` |
| `OpaqueTokenIntrospector` | `ReactiveOpaqueTokenIntrospector` |
| `MockMvc` | `WebTestClient` |
| `AuthenticationEntryPoint` | `ServerAuthenticationEntryPoint` |
| `AccessDeniedHandler` | `ServerAccessDeniedHandler` |
| Servlet response writer | `ServerWebExchange` response writer |

Sử dụng `WebTestClient` và AS mock reactive hoặc embedded HTTP stub, không dựa trên `MockMvc` tests.

Điểm cần kiểm thêm:

- `onErrorResume` không trả principal giả khi AS timeout.
- `Mono.error` không bị silently converted thành authenticated success.
- No blocking `RestTemplate` on event loop nếu architecture yêu cầu nonblocking.
- Cancellation không ghi response sau khi committed.
- Reactive SecurityContext không bị reuse giữa subscribers.
- Backpressure/timeout không kéo dài request vô hạn.
- Same Bearer WWW-Authenticate và Problem Details contract trong reactive APIs.

**Một Servlet test pass không chứng minh reactive filter chain đang giữ đúng error handling**.

## 46. DPoP/mTLS-bound token có lỗi riêng

Với DPoP (RFC 9449), RS có thể nhận:

```http
GET /api/orders/A-101 HTTP/1.1
Authorization: DPoP <opaque-bound-token>
DPoP: <signed-proof-jwt>
```

Bên cạnh active status, RS phải kiểm proof:

- Signature/key thumbprint phù hợp `cnf.jkt`.
- `htm`, `htu`, `ath` khớp request/access token.
- `jti`, `iat`, nonce/replay checks theo profile.
- Bad/missing proof → reject, không dùng `insufficient_scope` làm lý do giả.
- DPoP nonce challenge/error như `use_dpop_nonce` nếu profile yêu cầu, không cho client retry vô hạn.
- Không log raw signed proof hoặc private key material.

Với mTLS-bound token (RFC 8705):

- Peer certificate hiện tại phải khớp `cnf.x5t#S256`.
- Test wrong/no certificate bị từ chối dù introspection cache `active:true`.
- TLS terminated gateway cần trust contract và kiểm spoofed client-cert headers.

**Không áp một Bearer-only response template lên mọi sender-constrained profile**; test đúng protocol được dự án hỗ trợ.

## 47. Kiểm thử privacy cho error logs, body và metrics

Dùng synthetic sentinel:

```text
rawToken = "it-secret-token-DO-NOT-LOG-12345"
asSecret = "it-basic-secret-DO-NOT-LOG-67890"
email = "sensitive-fixture@example.test"
```

Sau khi chạy các ca lỗi:

1. Capture structured application logs và AS stub request journal trong môi trường test có giới hạn.
2. Inspect **public response headers/body** và logs với sanitizer.
3. Assert raw token/secret/email **không xuất hiện ở kênh không được phép**.
4. Assert `trace_id` hợp lệ và không chứa credential.
5. Assert metrics tags **không dùng token/sub/email**.
6. Kiểm exception logging không in full `Authorization` hoặc form body.
7. Kiểm gateway/APM access logs và error reporting middleware.
8. Không lưu request bodies introspection lâu hơn mục tiêu test/privacy.

Lưu ý: **AS stub trong test cần nhìn token để xác minh request**; assertion không có raw token ở public logs không đồng nghĩa AS HTTP request body không chứa token. Phải phân biệt **đường credential hợp pháp** với **kênh telemetry không được phép**.

## 48. OpenAPI contract cho một error response

Một đoạn OpenAPI minh họa schema và headers:

```yaml
components:
  schemas:
    AuthProblem:
      type: object
      required: [type, title, status, code]
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
          format: int32
        detail:
          type: string
        instance:
          type: string
          format: uri-reference
        code:
          type: string
        trace_id:
          type: string

  responses:
    MissingOrInvalidBearer:
      description: Bearer authentication required or invalid token
      headers:
        WWW-Authenticate:
          description: Bearer challenge per RFC 6750
          schema:
            type: string
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/AuthProblem'

    InsufficientScope:
      description: Valid principal lacks required permission
      headers:
        WWW-Authenticate:
          description: Bearer insufficient_scope when appropriate
          schema:
            type: string
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/AuthProblem'

    IntrospectionUnavailable:
      description: Resource server cannot currently verify token
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/AuthProblem'
```

Trong ví dụ, `$ref` dùng local OpenAPI reference. Đây **chưa phải OpenAPI spec đầy đủ**; cần khai báo response status của từng endpoint, security scheme `type: http, scheme: bearer` và versioning.

Một điểm quan trọng: `401` Bearer challenge vẫn cần theo RFC 6750 **dù body không được yêu cầu**. Nếu API có hỗ trợ clients cũ, test content negotiation với `Accept` khác nhau và tránh breaking changes không có kế hoạch.

## 49. Parameterized tests để giữ status/header/body đồng nhất

Thay vì copy code cho hàng chục tokens, tạo một contract table:

```text
testId | token scenario | AS behavior | HTTP method | expected public category
M01    | missing        | no AS call  | GET         | AUTH_REQUIRED
M02    | revoked        | active=false| GET         | AUTH_INVALID_TOKEN
M03    | read-only      | active=true | POST        | AUTH_INSUFFICIENT_SCOPE
M04    | AS caller bad   | AS 401      | GET         | AUTH_AS_UNAVAILABLE or configured 5xx
M05    | AS timeout      | delayed    | GET         | AUTH_AS_UNAVAILABLE or configured 5xx
```

Một helper test có thể kiểm Problem Details:

```java
static void assertProblemBody(
        MockMvc mvc,
        RequestBuilder request,
        int expectedStatus,
        String expectedCode) throws Exception {

    mvc.perform(request)
        .andExpect(status().is(expectedStatus))
        .andExpect(content()
            .contentTypeCompatibleWith("application/problem+json"))
        .andExpect(jsonPath("$.status").value(expectedStatus))
        .andExpect(jsonPath("$.code").value(expectedCode));
}
```

Đây là **helper dành cho API có custom Problem Details body**; dùng overload/Matchers tương thích phiên bản Spring MVC Test của dự án. Nó **không** kiểm `WWW-Authenticate`; hãy bổ sung assertion chuyên biệt theo Bearer error code và test non-body challenge-only endpoints nếu có.

Không ép expected `AUTH_AS_UNAVAILABLE` cho AS 401 nếu implementation chưa có classification/response writer; trước tiên xác định contract và bảo đảm đúng.

## 50. Test isolation: tránh WireMock stubs chồng lên nhau

Các test có thể trở nên **flaky hoặc false positive** khi một AS mock server chia sẻ fixtures:

```text
Test A installs generic POST /introspect -> active:true.
Test B installs POST /introspect for revoked token -> active:false.
Test A's generic stub matches before B's specific stub.
Test B sometimes gets active:true.
```

Biện pháp:

- Reset stubs/request journal trước mỗi test (`as.resetAll()` nếu phù hợp lifecycle).
- Ưu tiên specific matcher `token=...`, Basic caller, URL chính xác.
- Tránh một catch-all `active:true` vô tình match mọi token.
- Nếu cần fallback, stub `active:false` hoặc error theo profile, đặt explicit priority.
- Không chạy song song tests dùng cùng mutable WireMock instance trừ khi partition ports/fixtures hoặc serialized execution.
- Không cho Spring test context cache giữ bean trỏ tới AS server đã stop.
- Verify số lần introspection gọi theo token (lưu ý retries/custom cache).
- Dùng synthetic tokens duy nhất cho các fault scenarios.
- Tắt/restart timers, Redis cache, background workers giữa tests khi cần.
- Luôn chứng minh test scenario **thật sự kích hoạt** intended AS stub.

Một test có `status=401` nhưng AS stub không bị gọi có thể do route không được bảo vệ, sai filter chain, thiếu Authorization header hoặc error filter khác. Verify provenance là bắt buộc cho các ca bảo mật quan trọng.

## 51. Cách tránh brittle assertions với message và framework versions

Không nên assert:

```java
.andExpect(content().string(
  "{\"error\":\"Provided token isn't active\"}"))
```

Lý do:

- Spring Security đổi wording của exception.
- Gateway thay JSON indentation.
- Localization/Accept-Language làm `detail` khác.
- AS intentionally hides invalid token reason.
- Problem Details extensions có thể tăng mà không breaking schema.
- Minor framework upgrade có thể đổi khoảng trắng/field order.

Nên assert:

- HTTP status đúng.
- `WWW-Authenticate` hợp lệ, Bearer error code chính xác.
- JSON `status/type/code` theo schema ổn định.
- No raw token/PII/stacktrace.
- No private data/side effect.
- Correct AS observation and request count.
- Client recovery behavior không sai.

Có thể kiểm `title/detail` tối thiểu theo privacy policy, nhưng đừng để test phụ thuộc stack trace hoặc message của thư viện.

## 52. Ma trận 80 tình huống kiểm thử error response

| # | Tình huống | Kết quả/assertion trọng tâm |
| --- | --- | --- |
| 1 | Không có Authorization header | 401, Bearer challenge, AS not called |
| 2 | Có Basic header trên Bearer-only API | Không được coi là authenticated Bearer |
| 3 | Empty Bearer credential | Deny, đúng resolver contract |
| 4 | Token có ký tự control trong header | Reject, không CRLF/header injection |
| 5 | Token quá dài vượt limit | Deny và bounded resource usage |
| 6 | Multiple token transport methods | `invalid_request` theo RFC/resolver |
| 7 | Header Bearer + query token | Không ambiguous token acceptance |
| 8 | Header Bearer + form token | Không accept multiple methods |
| 9 | Unknown token, AS HTTP 200 inactive | 401 `invalid_token` |
| 10 | Revoked token, AS HTTP 200 inactive | 401 `invalid_token` |
| 11 | Expired token, AS inactive | 401 `invalid_token` |
| 12 | AS HTTP 200 `active:false` | Token rejected; not AS outage |
| 13 | AS HTTP 200 `active:true` | Continue authorization |
| 14 | AS response thiếu `active` | Fail closed, contract/protocol policy |
| 15 | AS `active:"true"` string | Enforce selected strictness, know parser coercion |
| 16 | AS `active:1` numeric | Fail closed/schema policy |
| 17 | AS malformed JSON | No principal, classify protocol failure |
| 18 | AS empty body | No principal |
| 19 | AS truncated HTTP body | No principal |
| 20 | AS 401 RS Basic secret sai | No principal, no user-token invalidation assertion |
| 21 | AS 403 caller forbidden | No principal; upstream caller policy category |
| 22 | AS 429 rate limit | Bounded retry, no principal from error |
| 23 | AS 500 | Fail closed; app public error contract |
| 24 | AS 502/503/504 | Fail closed; dependency category |
| 25 | AS connection refused | Fail closed; bounded latency |
| 26 | AS read timeout | Fail closed; bounded latency |
| 27 | AS connect timeout | Fail closed; bounded latency |
| 28 | AS TLS trust failure | No TLS bypass, no principal |
| 29 | AS DNS lookup failure | No principal, safe public details |
| 30 | AS circuit breaker OPEN | No unverified principal |
| 31 | AS bulkhead full | No unverified principal |
| 32 | AS responds valid read token | GET may pass after domain ACL |
| 33 | Read token calls write endpoint | 403 insufficient_scope / no side effect |
| 34 | Token scope capitalization differs | No accidental extra scope |
| 35 | Token has valid scope but wrong audience | Deny wrong recipient |
| 36 | Token has valid audience but wrong issuer | Deny per issuer trust policy |
| 37 | Missing audience when required | Deny, verify custom validator wired |
| 38 | `aud` is wrong type | Deny/schema contract |
| 39 | `scope` wrong type | Never privilege inflation |
| 40 | `exp` wrong type/milliseconds confusion | Reject/validate; no over-cache |
| 41 | Cached positive after hard `exp` | Never reuse beyond exp |
| 42 | Cache hit repeated every second | No sliding TTL extension |
| 43 | Cache expired, AS unavailable | Fail closed |
| 44 | Cache fresh but AS unavailable | Only approved reuse within freshness budget |
| 45 | Revoke event during cache TTL | Deny within revoke visibility SLO |
| 46 | Old active response races after revoke | Fence prevents cache resurrection |
| 47 | Negative cache AS caller A vs caller B | No cross-context false response |
| 48 | Token Orders sent to Billing | Deny, no cross-RS projection reuse |
| 49 | Token tenant-A sent for tenant-B | No cross-tenant data |
| 50 | Valid token lacks current membership | Domain authorization deny |
| 51 | Valid scope but wrong owner | Domain 403/404 policy |
| 52 | Valid machine token hits user-only route | Deny principal-kind rule |
| 53 | CSRF failure produces 403 | Test does not mislabel as insufficient_scope |
| 54 | CORS/preflight mismatch | Test distinguishes CORS from OAuth auth |
| 55 | Invalid business JSON | 400/422 domain error, not Bearer invalid_request |
| 56 | Missing token with gateway rewriting | Challenge preserved in public response |
| 57 | Gateway converts 401 to 302 login HTML | Fail machine-API contract |
| 58 | Gateway converts 401/403 to HTTP 200 | Fail HTTP semantics |
| 59 | Gateway drops `WWW-Authenticate` | Fail RFC6750 contract |
| 60 | AS Basic challenge forwarded externally | Fail; must not leak AS auth challenge |
| 61 | 401 body `status=200` | Fail RFC9457 consistency |
| 62 | 503 body `status=401` | Fail RFC9457 consistency |
| 63 | 401 invalid_token missing Bearer error in configured contract | Fail contract |
| 64 | 403 insufficient_scope has unrelated body code | Fail taxonomy |
| 65 | Error body contains raw token | Fail privacy/redaction |
| 66 | Error body contains AS secret/internal host | Fail privacy/security |
| 67 | Error body contains subject/email/tenant reason | Enforce disclosure policy |
| 68 | `instance` echoes secret URL query | Fail privacy |
| 69 | Header `error_description` contains CRLF | Prevent response splitting |
| 70 | Duplicate/invalid Bearer challenge parameters | Fail parser compliance |
| 71 | AS outage causes SDK refresh loop | Fail client recovery contract |
| 72 | 403 insufficient_scope causes repeated same-grant refresh | Fail client recovery contract |
| 73 | POST payment retried after 503 without idempotency | Fail operation-safety contract |
| 74 | AS 429 causes unbounded retries | Fail retry budget |
| 75 | Shared WireMock catch-all incorrectly matches case | Detect provenance/stub match |
| 76 | Concurrent same token/different RS contexts | No cross-context success |
| 77 | DPoP-bound cached token missing valid proof | Deny sender binding |
| 78 | mTLS-bound token presented with wrong cert | Deny |
| 79 | Parallel A/B requests reuse mutable SecurityContext | Fail isolation test |
| 80 | Fully authorized active token and resource | Expected 2xx, no false denial |

**Cách dùng ma trận:** chọn các hàng trọng yếu (1, 9–13, 20, 22–28, 32–36, 41–46, 48–51, 56–64, 65–74) làm release-gating contract tests. Các hàng performance/chaos/concurrency có thể chạy định kỳ theo quy mô. **Đừng xóa negative tests chỉ vì chúng làm CI chậm**; chuyển sang một pipeline được đảm bảo thực thi trước khi production change.

## 53. Tiêu chí nghiệm thu và CI gates

Một báo cáo CI có thể có:

```text
Unit category mapping:              PASS
Bearer WWW-Authenticate contract:  PASS
Introspection 200 inactive:         PASS
Introspection 401 caller credentials: PASS
AS timeout fail-closed:            PASS
Scope and tenant denial:           PASS
Problem Details schema:            PASS
Gateway public response:           PASS
Privacy (no token/secret leak):    PASS
Client recovery budget:            PASS
```

Gates đề xuất:

- **MUST PASS:** token invalid, missing token, wrong audience, insufficient scope, owner/tenant ACL, AS outage fail closed, privacy redaction.
- **MUST PASS nếu có:** Error body schema và custom 503 mapping đã công bố.
- **MUST PASS nếu có:** cache `exp`/revocation behavior khi deployment sử dụng caching.
- **MUST PASS nếu có:** DPoP/mTLS proof khi token sender-constrained được bật.
- **PERIODIC:** chaos, multi-replica AS and Redis failures, load/retry storm, gateway failover.

Không dùng số tests pass làm bằng chứng duy nhất. Phải chứng minh **tests sẽ fail khi loại bỏ guard** bằng mutation/negative control.

## 54. Case study: một incident AS outage bị coi là token expired

Một hệ thống có Orders API và một SPA:

```text
09:00:00 SPA has valid opaque token T.
09:00:10 AS introspection service begins returning 503.
09:00:11 Orders converts any introspection exception to invalid_token.
09:00:11 SPA receives HTTP 401 Bearer invalid_token.
09:00:11 SPA refreshes token repeatedly, increasing AS traffic.
09:00:12 SPA logs out user despite T not known to be revoked.
```

**Cách biến incident thành test suite:**

1. HTTP AS stub trả `200 active:true` cho T để chứng minh happy path.
2. Đổi AS stub thành `503` cho T.
3. Assert RS không gửi `200` protected data và không tạo principal.
4. Assert internal reason là `AS_UNAVAILABLE`, không `TOKEN_REJECTED`.
5. Nếu đã thiết kế custom `503` mapper, assert HTTP 503 + Problem Details code.
6. Assert RS không forward AS body chứa secret/internal service details.
7. Fake SPA client nhận response và **không refresh token** đối với dependency 503.
8. Inject 50 concurrent requests, đo bounded retries/AS QPS.
9. Khi AS hồi phục, T vẫn active, GET Orders thành công không cần new token nếu T chưa hết hạn.
10. Trong một test riêng, trả `active:false` để xác minh `401 invalid_token` và token reacquisition mới được kích hoạt.

Điểm học thuật: **AS unavailable không phải bằng chứng Bearer token hết hạn**. Một bài test chỉ mock `BadOpaqueTokenException` không tái hiện được incident xảy ra do upstream HTTP 503.

## 55. Checklist thực hành trước khi kết luận “error response đã được test”

### Chuẩn, status và header

- [ ] Dùng RFC 6750 làm oracle cho Bearer challenges.
- [ ] Missing credentials → 401 và `WWW-Authenticate: Bearer`.
- [ ] `active:false` → token unusable, không AS outage.
- [ ] Malformed Bearer request → `invalid_request` theo resolver policy.
- [ ] Valid token thiếu scope → 403 khi source đúng; không bị CSRF test đánh lừa.
- [ ] AS caller HTTP 401 không bị map cẩu thả thành user invalid token.
- [ ] AS 429/5xx/timeout không tạo principal.
- [ ] Không forward AS Basic challenge ra external client.
- [ ] `WWW-Authenticate` vẫn tồn tại khi dùng JSON body.
- [ ] Header values chống CRLF và tiết lộ token.

### Dữ liệu, body và domain

- [ ] Nếu dùng RFC 9457, `Content-Type: application/problem+json` phù hợp.
- [ ] Body `status` khớp HTTP status thực.
- [ ] `type`/`code` ổn định, client không parse `detail`.
- [ ] Không raw bearer, AS secret, sub/email, private tenant data trong response.
- [ ] `trace_id`/`instance` an toàn, không phản chiếu query secrets.
- [ ] Denied requests không truy cập protected data hoặc tạo side effects.
- [ ] Tenant, owner, principal-kind và audience checks không bị bypass.
- [ ] 404 conceal-existence policy được test đúng nguồn denial.
- [ ] Body/cache `Cache-Control` tránh cross-client leakage.

### Spring Security và AS HTTP

- [ ] Test `opaqueToken()` chỉ dùng cho principal/authorization simulation.
- [ ] Dùng raw Bearer header + AS stub để test introspection HTTP.
- [ ] Verify AS POST body form-urlencoded và đúng caller Basic credentials.
- [ ] Spring Boot properties/custom `OpaqueTokenIntrospector` được wired đúng.
- [ ] Cấu hình `BearerTokenAuthenticationEntryPoint`/`BearerTokenAccessDeniedHandler` không bị thay sai.
- [ ] `@ControllerAdvice` không phải đường duy nhất cho filter-level errors.
- [ ] Nếu muốn 503 cho AS outage, đã implement và test mapping thực.
- [ ] Servlet/WebFlux test stack phù hợp.
- [ ] Tests reset WireMock stubs, request journal và local caches.
- [ ] Positive test chứng minh route tồn tại và thực sự có thể ALLOW khi được phép.

### Cache, gateway, client và SRE

- [ ] `exp`/TTL/revocation budget được test nếu cache enabled.
- [ ] Cache của nhiều RS/issuers/tenants không trộn projections.
- [ ] AS outage + expired cache = fail closed.
- [ ] Gateway public response giữ status, challenge và body.
- [ ] Client không refresh/logout nhầm khi AS down.
- [ ] Retry có budget, idempotency và không khuếch đại AS load.
- [ ] DPoP/mTLS proof được kiểm theo request nếu profile enabled.
- [ ] Logs/metrics/traces không lộ secrets/PII.
- [ ] Có dashboard phân biệt `invalid_token`, `insufficient_scope` và `as_unavailable`.
- [ ] Chaos/load/multi-replica tests được lên lịch và có rollback.

## 56. Câu hỏi tự kiểm tra

**1. Test HTTP `401` có đủ chứng minh opaque token revocation không?**  
Không. Cần AS thật/stub trả `active:false`, xác nhận HTTP introspection được gọi và không có protected data.

**2. `with(opaqueToken())` của Spring Security Test có gọi AS không?**  
Không. Nó inject `BearerTokenAuthentication` giả để test authorization/controller.

**3. AS HTTP 200 `active:false` là AS error hay token rejection?**  
Đó là introspection response hợp lệ; token không usable cho caller đó.

**4. AS HTTP 401 vì RS Basic secret sai có đồng nghĩa user token expired không?**  
Không. Đây là upstream caller authentication failure.

**5. RFC 6750 khuyến nghị HTTP status nào cho `invalid_token`?**  
401, cùng Bearer challenge theo protocol.

**6. Khi nào dùng `403 insufficient_scope`?**  
Khi bearer token được xác thực hợp lệ nhưng thiếu privilege cho resource/action.

**7. Vì sao một test `403` có thể false positive?**  
CSRF/WAF/fallback rule có thể trả 403 trước scope/ACL guard.

**8. RFC 9457 buộc `status` trong JSON khác status line được không?**  
Không. Generator phải dùng cùng HTTP status khi có `status`.

**9. Nếu AS timeout, có thể khẳng định Spring mặc định luôn trả 503 không?**  
Không. Phụ thuộc version/exception mapping; cần custom policy và integration test nếu yêu cầu 503.

**10. Tại sao test `WWW-Authenticate` quan trọng?**  
Đó là Bearer HTTP challenge, có thể bị custom error body hoặc gateway vô tình loại bỏ.

**11. Test nào xác minh Basic credential RS dùng gọi introspection?**  
HTTP AS stub/WireMock kiểm request `Authorization: Basic` và form `token`.

**12. AS trả `active:"true"` nên test điều gì?**  
Schema policy strict/compatibility; biết rằng một số Spring versions có thể coerce string thành Boolean, nên không giả định strict sẵn.

**13. Token active mà audience Billing được gửi Orders xử lý sao?**  
Orders phải từ chối theo audience policy, bất kể AS `active:true`.

**14. Cache hit có thể bỏ quyền tenant/owner không?**  
Không. Cached token state không thay permission checks tại domain layer.

**15. Làm gì khi Redis L2 entry được đưa lên L1 cache?**  
Giữ absolute expiry và trust namespace; không reset TTL hay trộn RS/tenant.

**16. AS 429 có nhất thiết được forward thành public 429 không?**  
Không. AS caller rate limit khác RS client quota; phải theo dependency error contract.

**17. Tại sao không tự retry `POST` sau `503`?**  
Có thể lặp side effects; cần idempotency key, deadline và retry budget.

**18. Vì sao cần test gateway E2E ngoài MockMvc?**  
Gateway có thể rewrite status, xóa `WWW-Authenticate` hoặc làm lộ upstream errors.

**19. Làm sao chứng minh test đúng security source?**  
Verify AS stub match/request count, filter/handler provenance và mutation/negative controls; không chỉ status.

**20. Quy tắc cốt lõi khi test opaque-token error responses là gì?**  
**Kiểm đúng nguồn lỗi, status, Bearer challenge, body, privacy và absence of protected side effects; AS unavailable phải fail closed nhưng không được coi là token invalid một cách mù quáng.**

## 57. Tài liệu tham khảo

- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): token transport, `WWW-Authenticate`, error codes.
- [RFC 6750 `3 — WWW-Authenticate](https://www.rfc-editor.org/rfc/rfc6750.html#section-3): cú pháp và challenge parameters.
- [RFC 6750 `3.1 — Error Codes](https://www.rfc-editor.org/rfc/rfc6750.html#section-3.1): `invalid_request`, `invalid_token`, `insufficient_scope`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): `active`, caller authorization, caching, privacy.
- [RFC 7662 `2.2 — Introspection Response](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2): HTTP 200 `active:false`.
- [RFC 7662 `2.3 — Error Response](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.3): AS HTTP 401 caller credential error.
- [RFC 7662 `4 — Cache and Expiry](https://www.rfc-editor.org/rfc/rfc7662.html#section-4): stale/revocation tradeoff, không cache quá `exp`.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html): response body machine-readable và public disclosure.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): 400/401/403/404/429/503 và `Retry-After`.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700.html): issuer/audience restrictions và token theft.
- [RFC 9449 — Demonstrating Proof of Possession](https://www.rfc-editor.org/rfc/rfc9449.html): DPoP proof/nonce/replay errors.
- [RFC 8705 — OAuth mTLS](https://www.rfc-editor.org/rfc/rfc8705.html): certificate-bound access tokens.
- [Spring Security — Servlet Opaque Token Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): default introspector, scope authorities và custom wiring.
- [Spring Security — Testing OAuth2 with MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `opaqueToken()`, principal/authority stubs.
- [Spring Security — BearerTokenAuthenticationEntryPoint](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/BearerTokenAuthenticationEntryPoint.html): `WWW-Authenticate` generation.
- [Spring Security — BearerTokenAccessDeniedHandler](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/oauth2/server/resource/web/access/BearerTokenAccessDeniedHandler.html): `insufficient_scope` behavior.
- [Spring Framework — Error Responses](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-rest-exceptions.html): `ProblemDetail` và `ResponseEntityExceptionHandler`.
- [WireMock — Stubbing](https://wiremock.org/docs/stubbing/): HTTP fault/response stubs và request matching.
- [WireMock — Verifying](https://wiremock.org/docs/verifying/): xác minh AS calls, headers, form body.
- [JUnit 5 — User Guide](https://junit.org/junit5/docs/current/user-guide/): parameterized tests và lifecycle.
- [OWASP REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): authentication, failure handling.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): deny by default, least privilege.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): credential/PII redaction.
- [OWASP API Security — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): domain tenant/owner checks.

> **Ghi nhớ:** Kiểm thử error response của opaque token **không chỉ là assert `401`/`403`**. Cần tạo đúng AS behavior bằng HTTP stub, đi qua **Bearer filter thật**, xác minh `WWW-Authenticate` theo RFC 6750, phân biệt RFC 7662 `200 active:false` với `401` của AS introspection caller và với timeout/`503`, kiểm scope/audience/tenant/owner sau khi token active, giữ Problem Details RFC 9457 đúng nếu có, và test **không có protected data/side effects** khi bị deny. `with(opaqueToken())` chỉ giúp mô phỏng principal, không chứng minh introspection. Khi AS gặp sự cố, RS phải **fail closed**, nhưng public 503 chỉ là policy đã được triển khai và kiểm; không được bịa token invalid để client refresh vô ích. Test thật qua gateway, cache, multi-RS và SDK, dùng fixture synthetic và không để raw token/PII xuất hiện trong lỗi hay logs. **Một test suite đáng tin phải thất bại nếu bỏ đi bất kỳ lớp bảo vệ cần thiết nào.**


