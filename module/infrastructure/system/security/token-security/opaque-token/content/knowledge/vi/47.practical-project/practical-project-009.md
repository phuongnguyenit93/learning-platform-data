# Thêm kiểm thử bảo mật cho hệ thống opaque access token

Một Resource Server dùng opaque access token chỉ an toàn khi toàn bộ đường đi từ request đến quyết định authorization được kiểm tra. Một token có thể được introspect thành công nhưng vẫn sai audience; có scope đúng nhưng thuộc tenant khác; đã bị revoke nhưng còn nằm trong positive cache; hoặc request có thể được chấp nhận khi Authorization Server timeout do một fallback không an toàn. Vì vậy, kiểm thử bảo mật cần xác minh **hành vi của cả filter chain, introspection client, authorization policy, cache, failure handling và telemetry**, không chỉ kiểm tra một method parse token.

Bài **“Thêm kiểm thử bảo mật”** thuộc chương **“Dự án thực hành”** của mô-đun `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Mô-đun giúp hiểu opaque access token trong OAuth 2.0, phân biệt với JWT và cách RS xác minh hiệu lực qua introspection; đồng thời quản lý scope, audience, expiration, revocation, caching và resilience. Bài này hướng dẫn xây dựng một test suite thực tế cho Spring Boot 3.x/Spring Security 6.5+ với Java 17+: thiết kế test matrix, dựng Authorization Server giả lập, gửi Bearer token qua security filter chain thật, kiểm tra positive/negative authorization, mô phỏng lỗi mạng và xác minh token/secret không rò rỉ vào log.

Các service, endpoint, token alias, client và số liệu bên dưới là giả lập. Đây là bài lab thiết kế kiểm thử; hãy thay endpoint, claim mapping và SLO theo contract của hệ thống thực tế. Không dùng access token, refresh token, client secret hoặc private key production trong test.

## 1. Mục tiêu dự án

Sau bài thực hành, nhóm cần có thể:

1. Phân biệt unit test, slice test, integration test, contract test và fault test trong token security.
2. Gửi request có Authorization: Bearer ... qua SecurityFilterChain thật.
3. Xác minh RS gọi đúng introspection endpoint bằng caller credential được cấu hình.
4. Reject inactive, expired, malformed, wrong-audience và insufficient-scope tokens.
5. Kiểm tra tenant/object authorization sau khi authentication thành công.
6. Xác minh cache không làm verdict active vượt expiration hoặc revocation SLO.
7. Chứng minh AS timeout/5xx không tạo authenticated principal khi không có verdict đáng tin.
8. Phát hiện lỗi filter-chain matcher, chain order và cross-validator fallback.
9. Kiểm tra logs/traces không chứa raw bearer token hoặc client secret.
10. Đưa security tests vào CI với kết quả ổn định, dễ chẩn đoán.

### 1.1. Kết quả mong đợi

Một bài lab hoàn chỉnh nên tạo ra:

- Test matrix có positive, negative và failure cases.
- Test-only token aliases và introspection response fixtures.
- Mock introspection endpoint hoặc deterministic OpaqueTokenIntrospector.
- Integration tests qua HTTP/filter chain.
- Authorization tests cho scope, audience, tenant và object ownership.
- Expiration/revocation/cache tests.
- AS outage, malformed response và caller-authentication tests.
- Logging/privacy regression tests.
- CI report và acceptance criteria.

Không cần một test cho mọi dòng code. Mục tiêu là kiểm tra các security properties và boundary có thể gây ra unauthorized access.

## 2. Kiến trúc mẫu cho bài lab

Giả sử có:

- OAuth client `orders-web-test`.
- Authorization Server `https://identity.test.local`.
- Resource Server `orders-api`.
- Introspection endpoint `/oauth2/introspect`.
- Audience `https://api.test.local/orders`.
- Scope `orders:read` và `orders:write`.
- RS caller identity `orders-rs-test`.

Luồng request:

```mermaid
sequenceDiagram
    participant Test as Test Client
    participant RS as Orders Resource Server
    participant Filter as Spring Security Filter Chain
    participant Intro as OpaqueTokenIntrospector
    participant AS as Stub Authorization Server
    participant API as Orders Controller
    Test->>RS: GET /api/orders/42 + Bearer token
    RS->>Filter: HTTP request
    Filter->>Intro: introspect(token)
    Intro->>AS: POST /oauth2/introspect + RS authentication
    AS-->>Intro: active + scope + aud + exp
    Intro-->>Filter: authenticated principal / reject
    Filter->>API: authorized request
    API-->>Test: 200 / 403 / 401 / 5xx
```

Trong test, AS là một HTTP stub riêng. Nhờ vậy, integration test xác minh serialization, endpoint, HTTP authentication, response parsing và error mapping. Unit test của authorization policy có thể dùng OAuth2AuthenticatedPrincipal dựng trực tiếp, nhưng không thay thế integration test.

### 2.1. Trust boundaries cần được kiểm thử

| Boundary | Test question |
|---|---|
| Test client → RS | Missing/duplicate/malformed Bearer header bị xử lý thế nào? |
| RS filter chain → introspector | Token có đến đúng validator không? |
| RS → AS | Endpoint/TLS/caller authentication có đúng không? |
| AS response → RS principal | active, aud, scope, exp có được xác minh không? |
| Principal → controller | Tenant/object authorization có chạy không? |
| RS → logs/traces | Raw token/secret có bị ghi không? |
| Cache → request | Verdict cũ có vượt TTL/expiry/revocation contract không? |

### 2.2. Threats mà test suite phải bao phủ

- Bearer token theft/replay.
- Token confusion giữa JWT và opaque.
- Cross-audience hoặc cross-resource acceptance.
- Scope escalation.
- Cross-tenant/object access.
- Revoked/expired token acceptance.
- Introspection caller impersonation.
- Fail-open khi AS unavailable.
- Cache poisoning hoặc stale positive verdict.
- Secret/token leakage qua logs, traces, exceptions hoặc test reports.

## 3. Phân tầng test

Một test suite bền vững phân chia theo điều cần chứng minh:

| Layer | Thành phần thật | Thành phần giả lập | Mục tiêu |
|---|---|---|---|
| Unit | Policy/mapper/cache logic | Principal, clock, repositories | Quy tắc cục bộ |
| Spring slice | Security config/filter chain | Introspector hoặc HTTP client | Chain/matcher/authorization |
| Integration | Boot app, filters, HTTP client | AS stub, database nếu cần | End-to-end request path |
| Contract | Request/response schema | AS contract server | Tương thích AS–RS |
| Fault/resilience | RS HTTP path | AS timeout/5xx/429/TLS error | Failure behavior |
| Security regression | Logging, authorization, cache | Test credentials | Không tái phát vulnerability |
| Performance | RS + introspection/cache | Load generator, AS test double | QPS, latency, concurrency |

### 3.1. Không chỉ dùng mock authentication

SecurityMockMvcRequestPostProcessors.opaqueToken() hữu ích để kiểm tra authorization rule với một authentication đã dựng sẵn. Nó **không chứng minh** Bearer token được đọc, introspection HTTP được gọi, caller credential được gửi hoặc lỗi AS được xử lý đúng.

Vì vậy:

- Dùng opaqueToken() cho policy unit/slice tests.
- Dùng Bearer header thật với AS stub cho integration tests.
- Assert introspection request count/body/authentication để xác minh đúng boundary.

### 3.2. Không chỉ assert HTTP status

Một request trả 401 có thể bị reject bởi CSRF, route matcher, missing authentication hoặc introspection. Với security tests, status đơn lẻ không đủ.

Hãy assert thêm:

- Controller có được gọi không.
- Introspector/decoder nào được gọi.
- AS stub nhận bao nhiêu request.
- Principal/authority nào được tạo.
- Cache hit/miss và invalidation event.
- Log có chứa marker token/secret không.

## 4. Chuẩn bị project và test dependencies

Ví dụ Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
    testImplementation("org.wiremock:wiremock-standalone:3.9.2")
}
```

Ví dụ version WireMock chỉ để minh họa. Trong dự án, dùng version đã được dependency management/security review chấp nhận; không thêm dependency chỉ để chạy một ví dụ nếu project đã có HTTP mock server phù hợp.

### 4.1. Cấu trúc test gợi ý

```text
src/test/java/com/example/orders/
  security/
    OpaqueTokenSecurityConfigTest.java
    OpaqueTokenIntrospectionIT.java
    OpaqueTokenAuthorizationTest.java
    OpaqueTokenFailureHandlingIT.java
    OpaqueTokenRevocationCacheIT.java
    OpaqueTokenPrivacyTest.java
    TestTokenFixtures.java
    StubAuthorizationServer.java
src/test/resources/
  application-test.yml
  logback-test.xml
```

Tên test class là gợi ý. Chọn naming convention hiện có của project. Hậu tố IT thường dành cho integration tests nếu build tách unit và integration tasks.

### 4.2. Test environment phải cô lập

- Dùng issuer và endpoint local/test-only.
- Dùng key/certificate/client secret giả lập.
- Không kết nối production AS hoặc token store.
- Không tái sử dụng database chứa dữ liệu thật.
- Tắt hoặc redirect outbound integrations ngoài phạm vi.
- Không dùng shared test credential giữa nhiều pipeline nếu có thể tránh.

## 5. Tạo token fixtures an toàn

Opaque token fixture chỉ là chuỗi ngẫu nhiên giả lập. Đặt alias dễ đọc để test không phụ thuộc token value thật:

```java
final class TestTokenFixtures {
    static final String ACTIVE_ORDERS_READ = "test-opaque-active-orders-read-001";
    static final String ACTIVE_ORDERS_WRITE = "test-opaque-active-orders-write-002";
    static final String INACTIVE = "test-opaque-inactive-003";
    static final String EXPIRED = "test-opaque-expired-004";
    static final String WRONG_AUDIENCE = "test-opaque-wrong-aud-005";
    static final String WRONG_SCOPE = "test-opaque-wrong-scope-006";
    static final String MALFORMED_RESPONSE = "test-opaque-malformed-007";

    private TestTokenFixtures() {}
}
```

Các alias trên không phải token production và không được AS thật chấp nhận. Nếu test cần định dạng entropy cao hơn, tạo bằng SecureRandom trong setup rồi hủy sau test; không commit token có thể dùng ở môi trường khác.

### 5.1. Introspection response fixtures

Một response active điển hình:

```json
{
  "active": true,
  "client_id": "orders-web-test",
  "sub": "user-42",
  "aud": ["https://api.test.local/orders"],
  "scope": "orders:read",
  "exp": 1796472000,
  "iat": 1796471100,
  "iss": "https://identity.test.local"
}
```

Các timestamp trong fixture phải được tạo tương đối với test Clock hoặc test date cố định. Không copy timestamp hiện tại rồi để test hết hạn theo thời gian thật.

### 5.2. Active không đồng nghĩa được phép

Test fixture active:true chỉ khẳng định AS nhận diện token đang active. RS vẫn phải validate audience, expiry, scope mapping, tenant context và application-level object authorization.

## 6. Dựng Authorization Server stub

Integration tests nên dùng HTTP server giả lập để RS gửi request thật. WireMock có thể kiểm tra path, method, headers, body và trả response theo token alias.

Ví dụ skeleton:

```java
class StubAuthorizationServer {
    private final WireMockServer server =
        new WireMockServer(wireMockConfig().dynamicPort());

    void start() {
        server.start();
    }

    String baseUrl() {
        return server.baseUrl();
    }

    void stubActive(String token, String responseJson) {
        server.stubFor(post(urlPathEqualTo("/oauth2/introspect"))
            .withRequestBody(containing("token=" + token))
            .willReturn(okJson(responseJson)));
    }

    void stubInactive(String token) {
        server.stubFor(post(urlPathEqualTo("/oauth2/introspect"))
            .withRequestBody(containing("token=" + token))
            .willReturn(okJson("{\"active\":false}")));
    }

    void stop() {
        server.stop();
    }
}
```

Đây là skeleton minh họa. Trong test thực tế, URL-encode form body đúng cách và match parsed form parameter thay vì nối chuỗi thủ công; nếu dùng HTTP Basic hoặc private_key_jwt, assert đúng caller authentication. Với mTLS, dùng test certificate và HTTPS stub tương ứng.

### 6.1. Xác minh RS caller authentication

Không chỉ stub trả active. Kiểm tra request có caller identity/credential đúng:

- Client ID hoặc workload identity đúng với Orders RS.
- Credential method đúng contract.
- Secret không xuất hiện trong request body nếu contract yêu cầu HTTP Basic hoặc signed assertion.
- Wrong/missing credential nhận 401/403 từ AS stub.
- Payments RS credential không được dùng cho Orders RS.

### 6.2. Không ghi credential vào WireMock journal/report

Test server có thể lưu toàn bộ request headers/body trong memory và in ra khi failure. Hãy cấu hình redaction hoặc chỉ assert header presence/value nội bộ mà không dump secret. Test report chỉ hiển thị tên alias.

## 7. Cấu hình test profile cho Resource Server

Ví dụ cấu hình endpoint được override bằng property test:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${TEST_INTROSPECTION_URI}
          client-id: orders-rs-test
          client-secret: ${TEST_INTROSPECTION_SECRET}
```

Tên property phụ thuộc cấu hình cụ thể của Spring Security/application. Với custom OpaqueTokenIntrospector, hãy inject baseUrl và credentials qua configuration properties. Không hardcode production endpoint hoặc secret vào test source.

### 7.1. Test property override

Test nên:

- Cấp dynamic port từ stub server.
- Inject URI vào application context trước khi bean được tạo.
- Dùng secret giả lập có thể rotate giữa tests.
- Reset stub mappings/journal giữa test cases.
- Đóng server/context sau test.

Không đổi environment variable toàn process trong test chạy song song nếu có thể gây race. Dùng property source/context riêng hoặc dynamic property registration.

## 8. Kiểm thử SecurityFilterChain bằng MockMvc

Integration test phải gửi Bearer header thực qua filter chain. Ví dụ cấu trúc:

```java
@SpringBootTest
@AutoConfigureMockMvc
class OpaqueTokenIntrospectionIT {
    @Autowired
    MockMvc mockMvc;

    @Test
    void acceptsActiveOrdersReadToken() throws Exception {
        // AS stub trả active=true, aud=Orders, scope=orders:read.
        mockMvc.perform(get("/api/orders/42")
                .header(HttpHeaders.AUTHORIZATION,
                    "Bearer " + TestTokenFixtures.ACTIVE_ORDERS_READ))
            .andExpect(status().isOk());
    }
}
```

Đây là skeleton; test setup cần start AS stub trước khi Spring context tạo introspector và đăng ký dynamic endpoint. Controller nên trả một fixture không chứa dữ liệu thật.

### 8.1. Xác minh introspection được gọi

Sau request, verify stub:

```java
verify(1, postRequestedFor(urlPathEqualTo("/oauth2/introspect"))
    .withRequestBody(containing("token=" +
        TestTokenFixtures.ACTIVE_ORDERS_READ)));
```

Nếu production có cache, số request có thể khác khi cache hit. Test này nên dùng cache disabled/isolated hoặc assert đúng số lần theo cache policy.

### 8.2. Assert endpoint và HTTP method

Kiểm tra:

- Method là POST theo RFC 7662 request profile.
- Path là introspection endpoint từ trusted config.
- Content-Type đúng format.
- Token nằm trong request body theo contract.
- Không gửi token vào query string hoặc URL.
- Không gửi token tới endpoint lấy từ client request/header.

### 8.3. Test missing và malformed Authorization header

Các case:

| Request header | Expected |
|---|---|
| Không có Authorization | 401 cho protected endpoint |
| `Bearer` không có credential | 401 |
| `Basic ...` khi chỉ cho phép Bearer | 401 |
| Scheme sai chữ/format theo parser | Reject theo contract |
| Bearer rỗng | 401 |
| Hai Authorization headers xung đột | Reject hoặc xử lý rõ ràng ở gateway |
| Header có whitespace/encoding bất thường | Reject nếu không hợp lệ |

Assert rằng AS stub **không nhận request** nếu header không thể parse thành Bearer token.

## 9. Cấu hình security chain rõ ràng

Ví dụ minh họa một API stateless dùng opaque token:

```java
@Configuration
@EnableWebSecurity
class OrdersSecurityConfiguration {
    @Bean
    SecurityFilterChain ordersApi(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/api/**")
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth -> oauth.opaqueToken(
                Customizer.withDefaults()))
            .build();
    }
}
```

Đây là cấu hình rút gọn. Trong production cần cung cấp introspector/endpoint/caller credentials và custom validation cho audience/issuer/tenant nếu profile yêu cầu. Với nhiều SecurityFilterChain, phải có fallback chain rõ ràng và test thứ tự/matcher.

### 9.1. Test method authorization

| Token authority | Request | Expected |
|---|---|---|
| `SCOPE_orders:read` | GET `/api/orders/**` | 200 |
| `SCOPE_orders:read` | POST `/api/orders` | 403 |
| `SCOPE_orders:write` | GET `/api/orders/42` | 403 nếu read là quyền riêng |
| Không có scope | GET `/api/orders/42` | 403 |
| `SCOPE_orders:admin` | Route read | Chỉ được nếu policy quy định rõ admin hierarchy |

Không tự động giả định `orders:write` bao gồm `orders:read`. Scope hierarchy phải là policy được ghi và test.

### 9.2. CSRF trong stateless API

POST có thể trả 403 do CSRF trước khi scope authorization chạy nếu ứng dụng giữ CSRF protection cho cookie/session flows. Với API chỉ nhận Bearer token và không dùng ambient browser credentials, có thể cấu hình CSRF theo security design; nhưng phải giữ bảo vệ cho các browser/session routes khác. Đừng tắt CSRF toàn ứng dụng chỉ để test POST pass.

## 10. Kiểm thử OpaqueTokenIntrospector và principal mapping

Spring Security cung cấp `OpaqueTokenIntrospector` để chuyển token thành `OAuth2AuthenticatedPrincipal`. Nếu cần kiểm tra issuer, audience, expiry hoặc metadata custom, có thể bọc introspector mặc định bằng validator riêng.

Ví dụ wrapper minh họa:

```java
final class OrdersAudienceIntrospector implements OpaqueTokenIntrospector {
    private final OpaqueTokenIntrospector delegate;
    private final String expectedIssuer;
    private final String expectedAudience;
    private final Clock clock;

    OrdersAudienceIntrospector(
            OpaqueTokenIntrospector delegate,
            String expectedIssuer,
            String expectedAudience,
            Clock clock) {
        this.delegate = delegate;
        this.expectedIssuer = expectedIssuer;
        this.expectedAudience = expectedAudience;
        this.clock = clock;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal principal =
            delegate.introspect(token);

        Map<String, Object> attributes = principal.getAttributes();
        if (!expectedIssuer.equals(attributes.get("iss"))) {
            throw invalidToken();
        }

        if (!containsAudience(attributes.get("aud"), expectedAudience)) {
            throw invalidToken();
        }

        Instant exp = readInstant(attributes.get("exp"));
        if (exp == null || !clock.instant().isBefore(exp)) {
            throw invalidToken();
        }

        return principal;
    }

    private OAuth2AuthenticationException invalidToken() {
        return new OAuth2AuthenticationException(
            new OAuth2Error(OAuth2ErrorCodes.INVALID_TOKEN));
    }
}
```

Đây là pseudocode có chủ đích: `containsAudience` và `readInstant` cần xử lý đúng kiểu JSON mà AS trả, cả string/number nếu contract cho phép; không ép kiểu không kiểm tra. Có thể dùng một `OAuth2TokenValidator`-style component riêng để dễ unit test. Không giả định mọi implementation `OpaqueTokenIntrospector` tự enforce issuer/audience/expiry giống JWT decoder.

### 10.1. Unit test audience

Test matrix:

| Introspection attribute | Expected |
|---|---|
| `aud` chứa đúng Orders URI | Pass |
| `aud` chỉ chứa Payments URI | Reject |
| `aud` chứa cả Orders và Payments | Theo multi-audience policy đã duyệt |
| `aud` thiếu/null | Reject |
| `aud` sai kiểu dữ liệu | Reject |
| Issuer sai | Reject |

Nếu contract cho phép nhiều audience, test phải xác minh RS chỉ chấp nhận tập audience đã allowlist; không chỉ kiểm tra `aud` có chứa một chuỗi tùy ý.

### 10.2. Unit test expiration

Inject `Clock` để test deterministic:

```java
Clock fixedClock = Clock.fixed(
    Instant.parse("2026-12-05T10:00:00Z"),
    ZoneOffset.UTC);
```

Test:

- `exp` ở tương lai: pass.
- `exp` đúng thời điểm hiện tại: reject.
- `exp` trong quá khứ: reject.
- `exp` null/missing: reject nếu contract yêu cầu.
- `exp` sai kiểu/overflow: reject.
- Clock skew chỉ được áp dụng nếu policy xác định rõ.

Không dùng `Thread.sleep()` để đợi token hết hạn; thay clock hoặc dùng controllable ticker.

### 10.3. Principal mapping

Kiểm tra:

- `sub` được map thành principal name theo issuer namespace.
- Client/workload token không bị hiểu nhầm là end-user token.
- Scope string được split thành authorities theo contract.
- Không tự cấp role từ claim không được tin.
- Missing/invalid subject được xử lý theo profile.
- Tenant attribute được lấy từ trusted metadata.

Không để principal name collision giữa hai issuer nếu nhiều issuer cùng tồn tại.

## 11. Test matrix: authentication và introspection

Đây là bộ case nền tảng:

| ID | AS response | Request | Expected |
|---|---|---|---|
| AUTH-01 | `active:true`, đúng aud/scope | GET Orders | 200 |
| AUTH-02 | `active:false` | GET Orders | 401 |
| AUTH-03 | `active:true`, sai issuer | GET Orders | 401 |
| AUTH-04 | `active:true`, sai audience | GET Orders | 401 |
| AUTH-05 | `active:true`, hết exp | GET Orders | 401 |
| AUTH-06 | `active:true`, thiếu read scope | GET Orders | 403 |
| AUTH-07 | JSON thiếu `active` | GET Orders | Fail closed |
| AUTH-08 | `active` sai kiểu | GET Orders | Fail closed |
| AUTH-09 | HTTP 401 từ AS | GET Orders | Server integration error; không coi user token inactive |
| AUTH-10 | HTTP 403 từ AS | GET Orders | Server integration error |
| AUTH-11 | HTTP 429/5xx | GET Orders | Fail closed theo error contract |
| AUTH-12 | Timeout/TLS/DNS error | GET Orders | Fail closed, không controller |
| AUTH-13 | Token malformed | GET Orders | 401 |
| AUTH-14 | Không có Bearer token | GET Orders | 401 |

Status cho AS integration errors phụ thuộc exception mapping của application. Điều bắt buộc là không tạo principal hoặc cho protected controller chạy khi không có verdict đáng tin; đồng thời không gắn lỗi caller/AS thành `invalid_token` của end-user nếu làm sai chẩn đoán.

### 11.1. Test inactive khác error

`HTTP 200` với `active:false` là verdict token không active. `HTTP 401` từ introspection server thường có thể là RS caller credential sai/hết hạn. Hai case cần metric, log reason code và API mapping khác nhau.

### 11.2. Test malformed response

Các response cần reject:

- Empty body.
- Invalid JSON.
- JSON array thay vì object.
- `active` bị thiếu.
- `active` là string `"true"` nếu contract yêu cầu boolean.
- `scope` sai kiểu.
- `aud` sai kiểu.
- Timestamp không parse được.
- Response content-type không đúng.

Không tự suy `active:true` khi field bị thiếu hoặc parse failure.

## 12. Kiểm thử authorization: scope, audience, tenant và object

Authentication xác minh token; authorization quyết định token được làm gì.

### 12.1. Scope matrix

| Scope trong token | Operation | Expected |
|---|---|---|
| `orders:read` | GET order | Allow |
| `orders:read` | POST order | Deny |
| `orders:write` | POST order | Allow nếu resource policy cho phép |
| `payments:read` | GET order | Deny |
| Empty scope | GET order | Deny |
| Unknown scope | GET order | Ignore/reject theo contract; không tự map thành role |

### 12.2. Audience matrix

| Audience | Target RS | Expected |
|---|---|---|
| Orders | Orders API | Allow nếu các điều kiện khác pass |
| Payments | Orders API | Deny |
| Orders + Payments | Orders API | Chỉ allow nếu policy explicitly supports multi-audience |
| Missing | Orders API | Deny |
| Wrong issuer + Orders aud | Orders API | Deny |

### 12.3. Tenant isolation

Fixture:

```text
Token subject: user-42
Token tenant: tenant-blue
Order 100: tenant-blue
Order 200: tenant-red
```

Expected:

- `GET /api/orders/100` có thể được allow nếu scope và ownership policy pass.
- `GET /api/orders/200` phải bị deny dù token active và có `orders:read`.
- Client gửi `X-Tenant-Id: tenant-red` không được override tenant context đã xác minh.
- Thiếu trusted tenant mapping phải fail closed.

### 12.4. Object-level authorization

Không chỉ test role/scope. Test resource ownership, relationship, delegated access và service-account access. Một token có `orders:read` không đồng nghĩa có thể đọc mọi order trong mọi tenant.

### 12.5. Test no side effects on denial

Khi token invalid hoặc authorization denied:

- Controller business method không được chạy nếu reject tại filter/method security.
- Repository write không được gọi.
- Event/queue không được publish.
- Audit denial event có thể được ghi nhưng không chứa bearer token.

Assert side-effect counters hoặc test database state; chỉ assert 403 là chưa đủ.

## 13. Test filter-chain selection và không cross-fallback

Nếu ứng dụng có JWT legacy routes và opaque routes, test đúng chain được chọn.

| Request path | Credential | Expected path |
|---|---|---|
| `/api/orders/**` | Active opaque | Opaque introspector |
| `/api/orders/**` | Valid JWT | Reject |
| `/api/legacy/**` | Valid JWT | JWT decoder |
| `/api/legacy/**` | Opaque token | Reject |
| `/api/unmapped/**` | Any token | Deny by fallback policy |

### 13.1. Assert validator invocation

Dùng spy/mock riêng cho decoder và introspector trong filter-chain test:

- Orders route gọi opaque introspector đúng một lần (trừ cache hit).
- JWT decoder không được gọi khi request tới opaque-only route.
- JWT signature failure không được fallback sang introspection.
- Introspection timeout không được fallback sang JWT.
- Unknown route không rơi vào permissive chain.

### 13.2. Chain order

Spring Security chọn chain đầu tiên có matcher phù hợp. Test cần phát hiện:

- Matcher quá rộng ở chain đầu.
- Chain chuyên biệt không bao giờ được chọn.
- Route mới không match chain nào.
- Fallback chain cho phép request ngoài ý muốn.

Assert chain behavior bằng endpoint marker hoặc validator invocation; đừng chỉ dựa trên status.

## 14. Kiểm thử expiration, revocation và cache

Đây là phần dễ bị bỏ sót khi chỉ mock introspection response. Cache có thể biến một verdict hợp lệ tại thời điểm T0 thành quyền truy cập stale ở T1.

### 14.1. Expiration phải thắng cache TTL

Nếu token hết hạn sau 4 giây nhưng positive cache TTL là 15 giây, RS không được tiếp tục accept token thêm 11 giây. Effective cache expiry phải bị giới hạn bởi token expiration:

`effectiveCacheExpiry = min(cacheInsertedAt + positiveTtl, tokenExp)`

Test:

1. Tạo active token có exp sau 4 giây.
2. Introspect lần đầu và nhận active.
3. Advance test clock 3 giây; request vẫn có thể được accept.
4. Advance thêm 2 giây; request phải bị reject dù cache entry chưa hết configured TTL.
5. Assert không cần gọi AS lần nữa nếu local expiry check đủ để reject.

### 14.2. Test clock controllable

Ví dụ test clock:

```java
final class MutableClock extends Clock {
    private Instant current;

    MutableClock(Instant initial) {
        this.current = initial;
    }

    void advance(Duration duration) {
        current = current.plus(duration);
    }

    @Override
    public Instant instant() {
        return current;
    }

    @Override
    public ZoneId getZone() {
        return ZoneOffset.UTC;
    }

    @Override
    public Clock withZone(ZoneId zone) {
        return this;
    }
}
```

Đây là ví dụ tối giản cho test đơn luồng. Nếu test chạy song song, dùng clock instance riêng cho mỗi test hoặc một Clock thread-safe. Cache library có thể dùng ticker/monotonic time riêng; hãy inject ticker tương ứng thay vì chỉ đổi wall clock.

### 14.3. Revocation test

Scenario:

1. AS stub trả active=true.
2. Request đầu tiên thành công và tạo positive cache entry.
3. Test thay AS state thành active=false hoặc phát revocation invalidation event.
4. Request tiếp theo phải bị reject trong revocation SLO đã định.
5. Assert cache entry bị invalidate hoặc hết TTL.

Không chỉ assert AS đã revoke. Cần đo **thời điểm revoke được commit đến lần cuối cùng RS chấp nhận token**.

### 14.4. Positive cache

Kiểm tra:

- TTL không vượt policy.
- TTL không vượt token exp.
- Cache key không collision giữa issuer/resource context.
- Một token của Payments không dùng chung verdict của Orders.
- Cache không lưu raw bearer token nếu thiết kế có thể dùng keyed fingerprint.
- Cache eviction không làm hệ thống fail-open.
- Cache backend outage được xử lý theo failure policy.

### 14.5. Negative cache

Negative caching có thể giảm lặp lại introspection cho token inactive/unknown, nhưng phải có TTL bounded. Test:

- Unknown token bị inactive cache theo TTL.
- Khi token mới được issue, negative cache không chặn token sau thời gian dài.
- Cache key có issuer/resource context.
- Cache invalidation có thể xóa negative entry nếu AS consistency yêu cầu.

### 14.6. Concurrency và single-flight

Nếu nhiều request đồng thời đến với cùng token cache miss:

- Có single-flight/request coalescing theo thiết kế không?
- Bao nhiêu introspection request được gửi?
- Một lỗi của request đầu có lan sai sang request khác không?
- Có race giữa cache fill và revocation invalidation không?
- Có thể cache một response cho sai audience/resource không?

Dùng barrier/latch và deterministic stub để tạo concurrency. Không dùng sleep ngẫu nhiên để “mong” race xảy ra.

## 15. Kiểm thử resilience và failure handling

Opaque introspection tạo remote dependency. Test phải xác minh RS không biến lỗi dependency thành authorization success.

### 15.1. Failure matrix

| Failure | Có verdict đáng tin? | Expected behavior |
|---|---|---|
| AS trả active:false | Có | 401 invalid token |
| AS trả HTTP 401/403 cho RS | Không | Server-side integration failure, alert |
| AS trả 429 | Không | Fail closed; retry theo budget nếu policy cho phép |
| AS trả 5xx | Không | Fail closed; bounded retry/circuit breaker |
| Connect/read timeout | Không | Fail closed khi cache miss |
| DNS/TLS failure | Không | Fail closed, alert dependency |
| Malformed JSON | Không | Fail closed, protocol error |
| Missing active | Không | Fail closed |
| Cache hit còn hợp lệ | Có theo policy | Có thể tiếp tục trong bounded window |
| Cache hit đã hết exp | Không | Reject |

### 15.2. Timeout test

Stub AS giữ connection hoặc delay response vượt read timeout. Assert:

- Request không được authenticated.
- Protected controller không được gọi.
- API trả status theo contract server dependency (thường 503/5xx), không giả dạng active:false.
- Timeout metric tăng.
- Raw token không xuất hiện trong exception/log.
- Không retry vô hạn.

### 15.3. Retry budget

Nếu client có retry:

- Chỉ retry lỗi transient đã định nghĩa.
- Giới hạn số lần và tổng thời gian.
- Không retry HTTP 401/403 caller credential failure.
- Có backoff/jitter nếu phù hợp.
- Không vượt request deadline của API.
- Không gửi lại raw token tới endpoint khác.

Test số lần request bằng WireMock verification. Một API request không được khuếch đại thành hàng chục introspection calls khi AS trả 503.

### 15.4. Circuit breaker

Nếu có circuit breaker, test:

- Mở circuit sau threshold đã định.
- Khi open, cache miss bị fail closed.
- Cache hit chỉ được dùng nếu còn trong TTL/policy.
- Half-open probe có giới hạn.
- Circuit reset khi dependency phục hồi.
- Không có một fallback JWT/allow path khi circuit open.

### 15.5. AS 401 không phải user token 401

Đây là phân biệt quan trọng. Nếu AS trả 401 cho request introspection, có thể RS caller credential đã rotate sai hoặc client registration bị disable. API không nên nói với end-user rằng access token của họ invalid nếu nguyên nhân là service integration. Dùng reason code/metric riêng và status server-side theo API error contract.

## 16. Kiểm thử caller authentication và credential rotation

Introspection credential là credential của workload RS, tách biệt với bearer token của user.

### 16.1. Caller authentication tests

- Đúng RS credential được chấp nhận.
- Missing credential bị từ chối.
- Credential sai bị từ chối.
- Credential đã revoke bị từ chối.
- Orders RS không dùng Payments RS credential.
- Caller không được introspect resource ngoài authorization scope.
- AS audit nhận diện đúng RS client/workload.

### 16.2. Secret rotation test

Scenario:

1. AS stub chấp nhận credential version A.
2. RS deploy credential version B trong overlap window.
3. Verify request dùng B.
4. AS ngừng chấp nhận A.
5. Verify request vẫn thành công bằng B.
6. Kiểm tra không log A/B.

Test cả failure khi RS chưa reload secret hoặc AS đã retire A quá sớm. Rotation cần có overlap/coordination contract; không để credential fallback không giới hạn.

### 16.3. Không ghi secret vào test failure output

Không dùng assertion message in nguyên Authorization header. Nếu test fail, report nên ghi “caller credential missing/wrong alias” thay vì in plaintext secret.

## 17. Kiểm thử privacy và secret redaction

Bearer token là credential dù opaque và không decode được. Introspection response có thể chứa subject, client, audience, scope và tenant metadata.

### 17.1. Sentinel test

Dùng test-only marker:

```java
String tokenMarker = "TEST_ONLY_OPAQUE_SECRET_SENTINEL_7F2A";
String clientSecretMarker = "TEST_ONLY_CLIENT_SECRET_SENTINEL_9C1B";
```

Gửi request qua application, tạo một authentication failure có chủ đích, thu logs/traces test rồi assert marker không xuất hiện. Dùng log appender test hoặc in-memory test exporter; không scan production logs bằng production credentials.

### 17.2. Kiểm tra mọi kênh

- Application logs.
- Gateway/proxy logs nếu nằm trong test environment.
- Traces/span attributes.
- Exception messages.
- WireMock journal.
- Test reports/screenshots.
- CI console output.
- Metrics labels.

Không đưa raw token, client secret, refresh token hoặc full introspection response vào metrics labels. Metric labels phải có cardinality thấp và không chứa PII.

### 17.3. Audit có thể ghi gì?

Có thể ghi:

- Event type: token_validation.
- Resource server alias.
- Issuer alias.
- Token format.
- Outcome/reason code.
- Request/correlation ID không chứa credential.
- Timestamp.

Không cần ghi token value để chứng minh request đã được xác thực. Nếu cần correlation token, dùng identifier/fingerprint được thiết kế và bảo vệ riêng, không tự tạo hash tùy tiện rồi coi là anonymous.

## 18. Contract tests cho AS–RS

Contract tests giúp phát hiện thay đổi response schema hoặc caller authentication giữa AS và RS.

### 18.1. Response contract

Kiểm tra:

- JSON object hợp lệ.
- active boolean bắt buộc.
- scope theo format thống nhất.
- aud theo array/string contract đã chốt.
- exp, iat, nbf đúng type và semantics.
- iss/client_id/sub theo mapping đã thống nhất.
- Unknown fields được xử lý theo forward-compatibility policy.
- Null/missing required fields bị reject.

### 18.2. Request contract

- POST tới endpoint đúng.
- Token truyền đúng form field.
- RS client authentication đúng profile.
- Không dùng query string cho bearer token.
- TLS trust và endpoint config được pin/allowlist.
- Request timeout nằm trong budget.

### 18.3. Schema compatibility

Nếu AS đổi aud từ string sang array, hoặc scope thay delimiter, contract test phải fail trước khi rollout production. Không “tolerate” mọi kiểu dữ liệu vì điều đó có thể biến malformed response thành authorization bypass.

### 18.4. Consumer-driven contract

Nếu có nhiều RS, mỗi consumer ghi fields cần thiết và behavior khi thiếu field. AS có thể dùng contract suite để tránh breaking change; RS dùng provider fixtures để phát hiện regression. Không để test contract phụ thuộc vào production AS.

## 19. Unit và slice tests với spring-security-test

Đối với authorization rules, có thể dựng một opaque authentication giả lập để kiểm tra policy mà không cần gọi AS.

Ví dụ:

```java
mockMvc.perform(get("/api/orders/42")
        .with(opaqueToken()
            .attributes(attrs -> {
                attrs.put("sub", "user-42");
                attrs.put("aud", List.of(
                    "https://api.test.local/orders"));
                attrs.put("tenant_id", "tenant-blue");
            })
            .authorities(
                new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isOk());
```

Đây là test của authorization/filter integration với Authentication đã tạo. Nó không gọi introspection endpoint. Đặt tên test thể hiện đúng phạm vi, ví dụ `allowsReadWhenPrincipalHasOrdersReadScope`, không đặt tên khiến reviewer nghĩ đã kiểm tra AS.

### 19.1. Dùng mock principal cho negative authorization

Tạo principal có:

- Scope thiếu.
- Audience sai.
- Tenant sai.
- Subject sai.
- Client principal thay vì user principal.

Nếu audience/tenant validation nằm trong custom introspector, dùng unit test riêng cho validator và integration test xác nhận validator được gắn vào filter chain. Mock authentication trực tiếp có thể bypass custom introspector.

### 19.2. Method security

Nếu controller/service dùng @PreAuthorize, test method security ở slice/service layer:

- Scope đúng được allow.
- Scope thiếu bị deny.
- Authority string không đúng format bị deny.
- Admin hierarchy chỉ áp dụng nếu policy khai báo.
- Không tin role do client tự gửi trong header.

Đừng để test method security thay thế endpoint integration test.

## 20. Kiểm thử custom introspector độc lập

Nếu có wrapper để kiểm tra issuer/audience/expiry, viết unit tests cho từng validator:

```java
@Test
void rejectsWrongAudience() {
    OAuth2AuthenticatedPrincipal delegatePrincipal =
        principal(Map.of(
            "iss", "https://identity.test.local",
            "aud", List.of("https://api.test.local/payments"),
            "exp", Instant.parse("2026-12-05T11:00:00Z")));

    OpaqueTokenIntrospector delegate =
        token -> delegatePrincipal;

    OpaqueTokenIntrospector subject =
        new OrdersAudienceIntrospector(
            delegate,
            "https://identity.test.local",
            "https://api.test.local/orders",
            fixedClock);

    assertThatThrownBy(() -> subject.introspect("test-token"))
        .isInstanceOf(OAuth2AuthenticationException.class);
}
```

Helper `principal(...)` và `fixedClock` được lược bỏ để tập trung vào assertion. Test phải dùng cùng type/format mà introspection client thực tế tạo ra; nếu AS trả numeric epoch seconds nhưng test principal lại dùng Instant, test fixture có thể che lỗi parser.

### 20.1. Test field types

Với mỗi field, test đúng contract:

| Field | Cases |
|---|---|
| `active` | boolean true/false, missing, null, string |
| `aud` | string, array, empty, missing, wrong type |
| `scope` | space-delimited string, empty, null, wrong type |
| `exp` | epoch seconds, boundary, expired, missing, malformed |
| `iss` | expected, wrong, missing |
| `sub` | expected type, missing, empty |
| `client_id` | expected client, unexpected client, missing |

Không chấp nhận mọi kiểu chỉ để parser “linh hoạt”. Chỉ support những representations mà AS contract cho phép.

## 21. Kiểm thử rate, load và concurrency

Performance tests không thay security tests nhưng giúp chứng minh AS dependency có capacity phù hợp.

### 21.1. Workload model

Tạo load với:

- Token cardinality thấp/cao.
- Reuse ratio cao/thấp.
- Burst traffic.
- Nhiều RS instances.
- Cache warm/cold.
- AS latency bình thường và tail latency cao.
- Cache invalidation trong lúc có request.
- Token hết hạn/revoke trong lúc tải.

### 21.2. Metrics cần thu

- RS authentication requests/second.
- Introspection calls/second.
- Positive/negative cache hit ratio.
- Introspection p50/p95/p99 latency.
- AS 4xx/5xx/timeout rates.
- Cache eviction/memory usage.
- Revoke-to-denial latency.
- API 401/403/5xx rate.
- Retry amplification và concurrent in-flight calls.

### 21.3. Capacity estimate

Ví dụ minh họa:

```text
Authenticated API requests:  10,000 requests/second
Positive cache hit ratio:        90%
Approx. introspection calls: 1,000 calls/second

This is a first-order estimate only.
Load-test actual token reuse, cache keys, concurrency and burst behavior.
```

Không lấy một cache hit ratio staging làm guarantee production. Traffic shape, token cardinality, rollout cohort và invalidation event có thể làm QPS thay đổi mạnh.

### 21.4. Không biến load test thành credential leak

Load generator chỉ dùng test credentials; không log Authorization header. Giới hạn access tới test report và xóa test data sau khi hoàn tất theo retention policy.

## 22. Đưa security tests vào CI

Một pipeline có thể chạy theo các lớp:

```mermaid
flowchart TD
    A[Commit / Pull Request] --> B[Compile and static checks]
    B --> C[Unit security tests]
    C --> D[Spring slice tests]
    D --> E[AS stub integration tests]
    E --> F[Contract and negative tests]
    F --> G[Privacy / secret sentinel tests]
    G --> H[Build test report]
    H --> I{Required checks pass?}
    I -->|Yes| J[Allow merge]
    I -->|No| K[Block merge and report failures]
```

### 22.1. CI gates bắt buộc

- Inactive token không được authenticate.
- Wrong audience/issuer bị reject.
- Insufficient scope trả deny.
- Cross-tenant access bị deny.
- AS timeout/5xx không fail-open.
- Token/secret sentinel không xuất hiện trong logs/traces.
- RS caller credential không bị dùng nhầm.
- Filter chain chọn đúng validator.

### 22.2. Test flaky phải được xử lý, không retry để che lỗi

Flaky security tests thường do:

- Clock real-time và expiry boundary.
- WireMock server lifecycle/race.
- Shared static cache giữa test cases.
- Global system properties/environment variables.
- Parallel tests dùng chung token aliases.
- Async invalidation chưa được await.
- Port cố định bị process khác chiếm.

Khắc phục bằng dynamic ports, injected Clock/ticker, isolated cache namespace, per-test server và deterministic synchronization. Không cấu hình retry test vô hạn để biến lỗi không ổn định thành pass.

### 22.3. Tách unit và integration tasks

Nếu build dùng task riêng:

```text
./gradlew test
./gradlew integrationTest
```

Tên task phụ thuộc build script. Không giả định mọi project có integrationTest; kiểm tra task hiện có trong project khi triển khai. Bài lab không yêu cầu chạy build tại đây.

### 22.4. Lưu test artifacts an toàn

Test report có thể chứa request/response khi failure. Cấu hình:

- Redact Authorization, Cookie, client secret và token body.
- Không upload heap dump hoặc raw HTTP capture rộng rãi.
- Hạn chế quyền đọc CI artifacts.
- Retention phù hợp.
- Không đưa secret vào test names/parameterized display names.

## 23. Troubleshooting khi security test fail

| Symptom | Nguyên nhân thường gặp | Cách xác minh |
|---|---|---|
| 401 dù stub active | Wrong endpoint, caller auth, malformed response, issuer/aud validator | Kiểm tra request stub, response parsing, reason code |
| 403 dù scope đúng | Authority mapping hoặc CSRF/method security | Assert Authentication authorities và filter order |
| AS stub không nhận request | Header parse fail, wrong chain, cache hit | Assert selected chain, cache metrics, header |
| Stub nhận nhiều request | Cache disabled, retry, concurrent miss | Verify retry count và cache key |
| Revoked token vẫn 200 | Positive cache stale hoặc invalidation race | Đo revoke-to-denial, inspect cache entry |
| Wrong audience vẫn 200 | Custom audience validator chưa được gắn | Integration test qua filter chain |
| AS timeout nhưng controller chạy | Fail-open/fallback hoặc permissive chain | Fault injection, assert controller invocation |
| Secret xuất hiện trong report | HTTP logging/journal/assertion message | Sentinel scan, redact failure output |
| Test expiry lúc pass lúc fail | Clock thật, boundary race | Inject fixed/mutable clock |
| Chạy song song thì fail | Shared static server/cache/properties | Per-test resources và dynamic port |

### 23.1. Debug theo boundary

Khi test fail, đi theo thứ tự:

1. Request có tới đúng endpoint không?
2. SecurityFilterChain nào được chọn?
3. Bearer token có được parse không?
4. Introspector có được gọi không?
5. AS stub có nhận đúng request/caller không?
6. Response có parse thành principal không?
7. Custom issuer/audience/expiry validation có pass không?
8. Scope authority có đúng không?
9. Tenant/object policy có pass không?
10. Controller có side effect ngoài dự kiến không?

Tránh sửa test expected status trước khi biết request bị reject ở boundary nào.

## 24. Thứ tự triển khai bài lab

Thực hiện theo các bước để mỗi lớp có thể kiểm chứng:

### Bước 1 — Ghi security requirements

Chốt issuer, audience, scopes, token TTL, revocation SLO, cache policy, timeout và failure behavior. Nếu chưa có SLO, ghi giả định lab rõ ràng.

### Bước 2 — Tạo token aliases và response fixtures

Tạo active/inactive/expired/wrong-audience/wrong-scope/malformed cases. Dùng test-only identifiers.

### Bước 3 — Dựng AS stub

Start trên dynamic port, hỗ trợ response theo token alias và verify caller authentication. Reset mapping giữa tests.

### Bước 4 — Chạy positive integration test

Gửi Bearer header qua MockMvc; assert introspection request, principal và controller response.

### Bước 5 — Thêm negative authentication tests

Missing token, inactive, malformed, expired, wrong issuer và wrong audience.

### Bước 6 — Thêm authorization tests

Scope, audience, tenant, object ownership và no side effects on denial.

### Bước 7 — Thêm filter-chain tests

JWT/opaque routes nếu có, chain order, fallback chain và no cross-fallback.

### Bước 8 — Thêm cache/revocation tests

Inject clock/ticker, verify TTL, expiration cap, invalidation và revoke-to-denial.

### Bước 9 — Thêm failure/rotation tests

Timeout, 401/403 caller, 429, 5xx, TLS/DNS, retry budget, circuit breaker và secret rotation.

### Bước 10 — Thêm privacy/CI gates

Sentinel scan logs/traces/reports, verify CI artifacts và required checks.

### Bước 11 — Review coverage và residual risks

Kiểm tra mỗi threat quan trọng có test/evidence; ghi các giới hạn không thể mô phỏng bằng stub.

## 25. Acceptance criteria cho bài thực hành

Bài lab được xem là hoàn tất khi:

- Positive opaque token qua filter chain thật được accept.
- Inactive/expired/malformed token bị reject.
- Wrong issuer/audience bị reject.
- Scope thiếu trả deny.
- Cross-tenant/object access bị deny.
- No side effects khi authentication/authorization thất bại.
- RS gọi đúng introspection endpoint và authenticate đúng caller.
- AS caller 401/403 được phân biệt với user token inactive.
- AS timeout/5xx/malformed response không tạo principal khi cache miss.
- Không có cross-fallback giữa JWT và opaque validator.
- Positive cache không vượt token expiry hoặc revocation policy.
- Revocation-to-denial được đo bằng deterministic test.
- Cache key không gây cross-resource/cross-tenant reuse.
- Retry/circuit breaker có giới hạn.
- Secret rotation có test overlap và retirement.
- Token/client secret sentinel không xuất hiện trong logs/traces/reports.
- Test fixtures không chứa production data/credentials.
- CI required checks chạy ổn định và report có thể chẩn đoán.
- Owner và residual risks được ghi lại.

## 26. Những lỗi thường gặp trong bài lab

**Chỉ dùng opaqueToken() rồi kết luận introspection đã được test.** Request postprocessor tạo authentication giả; nó không gọi AS. Bổ sung HTTP integration test.

**Chỉ test token active.** Cần inactive, expiry, wrong issuer/audience, scope, tenant và malformed response.

**Tin active:true là đủ.** RS vẫn cần audience, scope và application authorization.

**Dùng real clock và sleep.** Test sẽ flaky ở expiry boundary. Inject Clock/ticker.

**Stub AS trả active cho mọi token.** Test không thể phân biệt alias hoặc phát hiện token confusion. Match token cụ thể.

**Không kiểm tra caller credential.** Có thể test pass dù RS đang dùng credential sai hoặc shared credential quá rộng.

**Coi AS HTTP 401 là token user invalid.** Đây có thể là RS caller authentication failure; tách reason code.

**Cho phép fallback khi introspection timeout.** Có thể tạo downgrade/fail-open. Test phải assert controller không chạy.

**Không test cache và revocation.** Token đã revoke có thể vẫn được chấp nhận trong positive cache.

**Chỉ assert HTTP status.** Cần assert validator, controller invocation, side effects và outbound request.

**Ghi token vào test logs.** Opaque không decode được nhưng vẫn là bearer credential.

**Dùng production credential để tạo test realism.** Tạo test issuer, client, token store và key riêng.

## 27. Mở rộng bài lab

Sau khi bộ test nền tảng pass, có thể mở rộng:

### 27.1. DPoP hoặc mTLS-bound token

Test token chỉ được accept khi proof/certificate đúng; replay proof, wrong key thumbprint và missing binding bị reject. Giữ test key/certificate riêng.

### 27.2. Multi-issuer

Test issuer namespace, endpoint allowlist, audience mapping và cache key tách biệt. Token từ issuer A không được validate theo policy issuer B.

### 27.3. Multi-region

Mô phỏng revocation event delay, region partition, stale replica và failover. Đo worst-case revoke-to-denial theo SLO.

### 27.4. Refresh token lifecycle

Test rotation, reuse detection, concurrent refresh, revoked family và client binding. Không chỉ kiểm tra access token mới được phát.

### 27.5. Fuzzing/parser robustness

Fuzz malformed introspection JSON, large claims, unexpected arrays, nulls, unicode, duplicate fields và oversized responses. Giới hạn body size/time để parser không tạo DoS.

### 27.6. Property-based authorization tests

Sinh tổ hợp issuer/audience/scope/tenant/subject và xác minh invariant: chỉ token có đủ trusted context mới được truy cập đúng resource/object. Seed phải cố định khi tái hiện failure.

## 28. Kết luận

**Kiểm thử bảo mật opaque token phải đi qua đúng boundary mà production dùng để đưa ra quyết định truy cập.** Unit tests xác minh mapper và policy; slice tests xác minh filter chain và authorization; integration tests gửi Bearer token thật tới RS và gọi AS stub; contract tests kiểm tra request/response; fault tests chứng minh AS outage không dẫn tới fail-open; privacy tests bảo đảm credential không rò rỉ.

Một bộ test tốt không dừng ở active:true. Nó xác minh issuer, audience, expiration, scope, tenant, object ownership, caller authentication, cache freshness và revocation. Nó phân biệt HTTP 200 với active:false khỏi HTTP 401/403/429/5xx hoặc timeout từ AS; đồng thời kiểm tra không có principal hay side effect khi không có verdict đáng tin. Positive cache phải bị giới hạn bởi token expiry và revocation SLO, còn failure policy phải có timeout/retry/circuit breaker rõ ràng.

Khi đưa test vào CI, dùng test-only credentials, dynamic endpoints, controllable clock, isolated cache và sentinel redaction. Assert cả HTTP result lẫn introspection call, selected validator, controller invocation và side effects. **Acceptance criteria dựa trên security properties có thể đo** sẽ giúp đội ngũ phát hiện regression trước production và cung cấp evidence cho các quyết định token security.

## 29. Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): token endpoint và OAuth client behavior.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): Bearer header, invalid token và insufficient scope.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): revocation semantics.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): introspection request/response và caller authorization.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): resource/audience restriction.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): OAuth threat mitigations.
- [Spring Security 6.5 — OAuth 2.0 Resource Server: Opaque Token](https://docs.spring.io/spring-security/reference/6.5/servlet/oauth2/resource-server/opaque-token.html): OpaqueTokenIntrospector và resource server behavior.
- [Spring Security 6.5 — Testing OAuth 2.0](https://docs.spring.io/spring-security/reference/6.5/servlet/test/mockmvc/oauth2.html): MockMvc OAuth2 test support.
- [Spring Security 6.5 — Testing Bearer Authentication](https://docs.spring.io/spring-security/reference/6.5/servlet/test/mockmvc/oauth2.html): opaque-token request postprocessor.
- [WireMock — Stubbing](https://wiremock.org/docs/stubbing/): HTTP stub request matching và response behavior.
- [WireMock — Verification](https://wiremock.org/docs/verifying/): xác minh outbound introspection calls.
- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/): test lifecycle, parameterized tests và extensions.
- [OWASP — Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/): security testing methodology.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): sensitive data redaction và log protection.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): test/prod secret separation, rotation và access.
