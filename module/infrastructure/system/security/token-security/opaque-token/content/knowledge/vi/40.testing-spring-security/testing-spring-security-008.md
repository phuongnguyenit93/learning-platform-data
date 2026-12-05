# Test filter chain trong Spring Security với OAuth 2.0 opaque access token

## 1. Bài toán: test xanh nhưng request thật đi qua filter nào?

Ứng dụng Spring Boot có API đọc đơn hàng:

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer otk_test_read_42
```

Ứng dụng dùng **Spring Security Resource Server** và **OAuth 2.0 opaque access token**. Resource Server (RS) dùng **token introspection RFC 7662** để hỏi Authorization Server (AS); sau đó ánh xạ principal, kiểm issuer/audience, scope, expiration và quyền với order.

Lập trình viên có test:

```java
mockMvc.perform(get("/api/orders/42")
        .with(opaqueToken()))
    .andExpect(status().isOk());
```

Test PASS, nhưng **chưa chứng minh**:

- Header `Authorization: Bearer ...` thật được trích xuất và xác minh.
- `BearerTokenAuthenticationFilter` gọi đúng `OpaqueTokenIntrospector` và AS.
- Route đi vào **SecurityFilterChain đúng** thay vì chain dễ dãi hoặc không có chain nào.
- Token expired/revoked hoặc sai audience bị chặn **401** với Bearer challenge.
- Token hợp lệ nhưng thiếu `orders.read` bị từ chối **403**.
- Filter chain không bỏ qua tenant/object authorization hay để side effects chạy sau 401.
- AS timeout không bị diễn giải sai thành token expired hoặc fail-open.

**`opaqueToken()` của Spring Security Test giúp cung cấp principal giả cho authorization test, không phải bằng chứng đã có HTTP introspection thực.**

Bài **“Test filter chain”** thuộc chương **“Testing Spring Security”** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Module hướng tới hiểu opaque token khác JWT, Resource Server xác minh qua introspection, scope, audience, thời hạn, thu hồi, caching và khả năng chịu lỗi. Bài này chuyển các điều kiện đó thành **bộ kiểm thử Spring Servlet security pipeline** có khả năng phát hiện sai cấu hình.

**Thông điệp:** Phải có **test gửi Bearer header thật qua filter chain**, bên cạnh unit test và test cấp principal giả.

## 2. Mô hình xử lý HTTP qua Spring Security filters

```mermaid
flowchart TD
    C[HTTP request] --> D[Servlet Filter registration]
    D --> P[DelegatingFilterProxy]
    P --> X[FilterChainProxy]
    X --> Q{First matching SecurityFilterChain}
    Q -->|Orders API| O[Orders bearer authentication]
    Q -->|Fallback| F[Fallback deny-by-default]
    Q -->|No chain matches| U[No Spring Security chain protection]
    O --> B[BearerTokenAuthenticationFilter]
    B --> I[OpaqueTokenIntrospector / AS]
    I --> S[Authenticated SecurityContext]
    S --> A[AuthorizationFilter]
    A --> M[Controller and business policy]
```

Hình là **luồng khái niệm**, không phải toàn bộ danh sách/thứ tự filters thực tế. Spring còn có các filter xử lý security context, exceptions, headers, CORS, CSRF, anonymous authentication và nhiều trường hợp redispatch/async tùy cấu hình và version.

**Câu hỏi trọng tâm:** request `/api/orders/42` match chain nào, token được lấy từ đâu, ai xác minh, ai quyết định có quyền và Controller có được gọi hay không?

## 3. Phân biệt các thành phần dễ nhầm

| Thành phần | Công việc chính | Kiểm thử cần có |
| --- | --- | --- |
| `DelegatingFilterProxy` | Liên kết Servlet container với Spring security filter bean | Test filters được đăng ký thật |
| `FilterChainProxy` | Chọn chain dựa trên request matcher | Test chain selection/priority |
| `SecurityFilterChain` | Nhóm security filters cho một miền request | Test matcher, default policy |
| `BearerTokenAuthenticationFilter` | Lấy Bearer token và khởi tạo authentication flow | Header syntax, invalid token |
| `OpaqueTokenIntrospector` | Xác minh bằng introspection và trả principal | RFC 7662 active/metadata/errors |
| `SecurityContext` | Giữ authenticated principal trong request scope | Không rò context giữa requests |
| `AuthorizationFilter` | Áp dụng request authorization rules | 401/403, scope/HTTP methods |
| `ExceptionTranslationFilter` | Chuyển security exception thành entry point/denied handler | Status, `WWW-Authenticate` |
| `@PreAuthorize` | Method authorization nếu bật và proxy được gọi | Tenant/object/action checks |

**Có một SecurityFilterChain bean không nghĩa mọi URL đều nằm trong chain đó.** Nếu `securityMatcher("/api/**")` bỏ sót `/internal/**` và không có fallback, đường ngoài phạm vi có thể không được Spring Security bảo vệ.

**Gateway trả 401 cũng không chứng minh Spring filter đã chạy.** Test phải chỉ rõ response sinh ở gateway, Servlet filter, method security hay business policy.

## 4. First-match semantics khi có nhiều chains

`FilterChainProxy` dùng **chain đầu tiên** có matcher khớp; không ghép nhiều chains để cộng quyền:

```text
Chain @Order(1): /api/admin/**
Chain @Order(2): /api/**
Chain @Order(3): fallback

GET /api/admin/users -> admin chain
GET /api/orders/42   -> API chain
GET /health/live     -> fallback chain
```

Nếu đảo `/api/**` lên trước `/api/admin/**`, chain admin có thể không được chọn cho đường admin. **Test phải kiểm user thường không được phép gọi admin**, không chỉ test admin hợp lệ được 200.

**`securityMatcher` quyết định chain có được chọn**, còn `requestMatchers` bên trong `authorizeHttpRequests` chỉ quyết định authorization **sau khi request đã vào chain đó**. `anyRequest()` là quy tắc còn lại **trong phạm vi chain**, không bảo vệ URL ngoài matcher.

## 5. Luồng authentication opaque token qua Bearer filter

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant F as BearerTokenAuthenticationFilter
    participant M as AuthenticationManager
    participant I as OpaqueTokenIntrospector
    participant A as Trusted Authorization Server
    participant Z as Authorization and business rules
    C->>F: Authorization Bearer T1
    F->>M: Authenticate bearer credential
    M->>I: introspect(T1)
    I->>A: POST /introspect with RS caller identity
    A-->>I: HTTP 200 plus active/claims
    I-->>M: Verified principal / authorities
    M-->>F: Authenticated context
    F->>Z: Continue protected request
    Z-->>C: Allowed or forbidden
```

Theo RFC 7662, response thành công phải có boolean `active`. `iss`, `aud`, `scope`, `sub` và `exp` optional theo RFC nhưng **AS–RS contract có thể yêu cầu**. Filter của Spring không tự đảm bảo mọi application-specific issuer/audience/tenant policy; phải có validator/decorator/authorization tương ứng.

Một AS `{"active":false}` phải dẫn đến authentication failure, không tạo principal. AS timeout **không chứng minh token inactive** nhưng RS cũng không được cấp quyền khi chưa có kết quả tin cậy.

## 6. Lớp kiểm thử nào chứng minh được điều gì?

| Tầng test | Cần để | Không đủ để chứng minh |
| --- | --- | --- |
| Unit policy test | `iss`, `aud`, `exp`, scope, tenant functions | Actual HTTP/security chain |
| `MockMvc + opaqueToken()` | Rule `hasAuthority`/method/Controller, principal mapping | Bearer filter/AS call |
| `MockMvc + Bearer header + fake introspector` | Token extraction, chain choice, 401/403 | AS HTTP RFC 7662 wire contract |
| `MockMvc + Bearer header + HTTP AS stub` | Spring introspection HTTP transport, parser, caller credentials | AS authoritative grant state |
| AS+RS integration test | Issue→introspect→revoke→API | Multi-node/region propagation |
| Distributed/fault tests | Cache TTL, event races, replica lag/outage | Failure modes chưa mô phỏng |

Một test xanh ở tầng nông **không thay test của tầng sâu**. `opaqueToken()` giúp giảm phụ thuộc AS trong authorization tests, nhưng chính vì vậy nó có thể **bỏ qua HTTP token validation cần được kiểm riêng**.

## 7. Dependencies và test environment

Ví dụ Spring Boot 3.x / Spring Security 6.x Servlet MVC với Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

Mã trên là phần dependencies, chưa gồm Boot plugin/BOM/Java toolchain. Trong bài, test dùng Java 17. Muốn kiểm HTTP introspection thật nên dùng **test AS/WireMock/MockWebServer** trên địa chỉ test; tuyệt đối không dùng Bearer token của user production hoặc đưa RS client secret vào CI logs.

## 8. Mô hình bảo vệ API và fallback rõ ràng

Resource Server có API orders, một endpoint public trong API và health live:

```text
/api/public/ping              -> public
/api/orders/{id} GET          -> SCOPE_orders.read
/api/orders/{id} POST         -> SCOPE_orders.write
/api/unlisted                 -> deny
/health/live                  -> public via fallback
/internal/admin               -> deny via fallback
```

**Cần test cả positive và negative paths**, vì thiếu fallback có thể mở `/internal/admin`; thiếu `denyAll` có thể mở những đường mới ngoài ý muốn. Nếu thêm admin API riêng, chain admin cụ thể phải đứng **trước** chain `/api/**` tổng quát.

## 9. Java: cấu hình hai SecurityFilterChain cho test có ý nghĩa

Đây là cấu hình minh họa **Spring Security 6.x Servlet**:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ApiSecurityConfiguration {

  @Bean
  @Order(1)
  SecurityFilterChain apiChain(
      HttpSecurity http,
      OpaqueTokenIntrospector introspector) throws Exception {

    return http
        .securityMatcher("/api/**")
        .csrf(AbstractHttpConfigurer::disable)
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/public/ping").permitAll()
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(opaque -> opaque.introspector(introspector)))
        .build();
  }

  @Bean
  @Order(2)
  SecurityFilterChain fallbackChain(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/health/live").permitAll()
            .anyRequest().denyAll())
        .build();
  }
}
```

**Các giả định phải test:**

1. API chain match `/api/orders/42` và chạy trước fallback.
2. `/api/public/ping` được phép **khi không gửi Bearer token**, nhưng token sai gửi kèm có thể khiến Bearer filter từ chối.
3. `/api/missing` không được mở do `anyRequest().denyAll()`.
4. `/internal/admin` phải được fallback deny, không nằm ngoài mọi chain.
5. Config `csrf.disable()` chỉ minh họa **stateless API xác thực bằng header**, không thích hợp nếu API còn dùng cookie-authenticated browser session.
6. `get("/api/orders/42")` đúng scope vẫn phải qua **object authorization** trong service/controller.
7. Đối với multiple security chains, nếu fallback dùng `denyAll` mà không có authentication mechanism, response cụ thể 401/403 có thể khác theo entry point; **quan trọng trước tiên là không được 2xx và không chạy Controller**.

Nếu triển khai admin chain riêng, thêm `@Order(0)` với `securityMatcher("/api/admin/**")` và chính sách mạnh hơn. **Test chính chain được chọn**, không chỉ nội dung response.

## 10. `permitAll` không có nghĩa bỏ qua mọi filter

Một endpoint public:

```http
GET /api/public/ping HTTP/1.1
Host: orders.example.test
```

có thể trả 200 vì rule `permitAll`.

Nhưng nếu request mang một token không hợp lệ:

```http
GET /api/public/ping HTTP/1.1
Host: orders.example.test
Authorization: Bearer bad-test-token
```

**BearerTokenAuthenticationFilter** vẫn có thể cố xác thực token được gửi trước khi authorization permitAll chạy; request có thể trả 401. Hai behavior này **không mâu thuẫn**.

**Test tối thiểu:**

| Request tới public API | Kỳ vọng cần làm rõ |
| --- | --- |
| Không có Authorization | `permitAll` cho qua |
| Có Bearer token active | Cho qua nếu authentication hợp lệ |
| Có Bearer token invalid | Có thể 401 do authentication fail |
| Có Bearer syntax malformed | Có thể 400/401 theo resolver/entry point |
| CORS preflight không mang auth | Không được buộc token cho OPTIONS preflight |

Nếu yêu cầu sản phẩm là public route **bỏ qua Bearer token dù nó sai**, phải thiết kế **chain riêng hoặc token resolver policy riêng** và kiểm security implications, không trông đợi `permitAll` tự miễn mọi authentication.

**Không dùng `web.ignoring()` bừa bãi** để “sửa” test public: bỏ qua toàn bộ security filters có thể bỏ luôn security headers, CORS integration và các lớp bảo vệ mong muốn.

## 11. BearerTokenResolver: test nguồn và cú pháp token

Một request chuẩn gửi:

```http
Authorization: Bearer otk_example_T1
```

Filter cần **đưa nguyên giá trị token** đến introspector. Các test nên bao gồm:

- Thiếu `Authorization`.
- `Authorization: Bearer` thiếu token value.
- Header Bearer đúng syntax nhưng token unknown.
- Chuỗi token khác **chữ hoa/chữ thường**; không được lowercase raw opaque token.
- `Authorization: Basic ...` không bị nhận là Bearer token.
- Gửi cùng lúc Bearer header và `access_token` query theo chính sách resolver.
- Hai hoặc nhiều header Authorization, header có dấu cách/control characters trái syntax.
- Custom `BearerTokenResolver` nếu ứng dụng cấu hình (gateway hoặc WebSocket handshake).

**Không dùng raw token làm URL query parameter cho API thông thường**. RFC 6750 đề cập một số transport methods có điều kiện nhưng không khuyến nghị query-string token vì có thể bị lộ qua logs, history và referrer.

**Một test chỉ xác nhận Controller đọc được header không chứng minh authentication.** Khi sử dụng fake introspector, phải assert nó được gọi với **đúng synthetic raw token**, không bị biến đổi.

## 12. Trạng thái authentication khác authorization

| Đầu vào | Authentication | Authorization | HTTP theo Bearer profile |
| --- | --- | --- | --- |
| Không token, protected GET | Chưa có | Chưa đánh giá | Thường 401 + Bearer challenge |
| Bearer token revoked | Thất bại | Không chạy | 401 `invalid_token` |
| Bearer token expired | Thất bại | Không chạy | 401 `invalid_token` |
| `active:true` nhưng sai issuer/audience | Không hợp lệ cho RS | Không chạy | Thường 401 |
| Token active `orders.read`, GET orders | Thành công | Đạt route scope | Có thể 200 nếu object right đạt |
| Token active `orders.read`, POST orders | Thành công | Thiếu `orders.write` | 403; `insufficient_scope` khi phù hợp |
| Token active, đúng scope, order không thuộc user | Thành công | Business denied | 403/404 theo app policy |
| AS introspection timeout | Không xác minh được | Không mở quyền | Fail closed; 503 nếu có handler phù hợp |
| Token active nhưng DPoP proof sai | Thất bại theo bound profile | Không chạy | Từ chối theo token scheme |

**RFC 7662 introspection HTTP 200 + `{"active":false}` là kết quả xác minh không thành công**, không phải protected API được HTTP 200. Ngoài ra, HTTP 401 từ AS khi **RS caller secret sai** không đồng nghĩa access token của người dùng đã hết hạn.

**Không dùng test revoked token bị 403 do thiếu scope làm bằng chứng revoke.** Token phải được chứng minh hợp lệ cho route **trước revoke**, rồi sau revoke bị authentication từ chối.

## 13. Bộ fixture cần dùng để kiểm chain

Đặt tên token giả rõ ràng:

| Test token | Fake/AS state | Authorities | Mục tiêu |
| --- | --- | --- | --- |
| `test-read` | active | `SCOPE_orders.read` | GET success |
| `test-write` | active | `SCOPE_orders.write` | POST success |
| `test-revoked` | inactive/revoked | Không principal | 401 |
| `test-expired` | expired | Không principal | 401 |
| `test-unknown` | unknown | Không principal | 401 |
| `test-wrong-aud` | AS active, audience=billing | RS validator reject | 401 |
| `test-wrong-iss` | AS active, issuer không tin | RS validator reject | 401 |
| `test-wrong-scope` | active, `SCOPE_billing.read` | Wrong route scope | 403 |
| `test-other-owner` | active, orders scope | Owner mismatch | 403/404 |
| `test-timeout` | AS unavailable | Không có result xác minh | Fail closed |
| `test-dpop` | active, bound `cnf.jkt` | Theo profile DPoP | Sender-binding negative tests |

**Fixture `test-read` phải có data order sở hữu đúng**; nếu test HTTP GET thất bại vì order không tồn tại hoặc user không sở hữu, bạn không đo đúng chain.

**Nên có control token U độc lập** trong revocation tests: nếu sau khi revoke T mọi token đều trả 401 do AS outage, test đơn giản “T bị từ chối” sẽ PASS giả.

## 14. Test authorization tiện lợi với `opaqueToken()`

Spring Security Test cung cấp `SecurityMockMvcRequestPostProcessors.opaqueToken()`:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

mockMvc.perform(get("/api/orders/42")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders.read"))))
    .andExpect(status().isOk());
```

Để kiểm quyền scope cần **xác định authorities**, thay vì để default principal/authorities mang ý nghĩa không rõ:

```java
mockMvc.perform(get("/api/orders/42")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_billing.read"))))
    .andExpect(status().isForbidden());
```

Trong test này, `opaqueToken()` tạo một `Authentication` theo mô hình opaque token mà **không cần gửi Bearer header thật hoặc HTTP call tới AS**. Nó phù hợp để test **authorize rules** nhưng có thể không chạy token extraction/introspection.

**Đừng đưa test này vào báo cáo dưới tên “AS introspection end-to-end PASS”.**

## 15. `@WithMockUser` và `jwt()` không thay `opaqueToken()`

Những công cụ test khác nhau:

| Test helper | Dữ liệu tạo ra | Phù hợp với |
| --- | --- | --- |
| `@WithMockUser` | User/password-like `Authentication` giả | Method/role authorization chung |
| `opaqueToken()` | Opaque-token OAuth2 `Authentication` giả | Scope/principal authorization của opaque RS |
| `jwt()` | JWT-based `Authentication` giả | JWT Resource Server rule/claim mapping |
| Bearer HTTP header + real/fake introspector | Đi qua Bearer filter của RS | Authentication/chain integration |

Nếu ứng dụng dùng opaque introspection nhưng test với `jwt()`, một test `hasAuthority("SCOPE_orders.read")` vẫn có thể PASS vì authorities giống nhau. **Điều đó không chứng minh cấu hình opaque token được dùng đúng ở production.**

Tương tự, `@WithMockUser(roles="ADMIN")` có thể khiến route hợp lệ trong test dù AS không hề cung cấp `ROLE_ADMIN`. **Không suy ra mapping từ OAuth scope thành Spring role** nếu chưa có explicit policy.

Để test principal claims như `sub`, `iss`, `aud` và tenant với `opaqueToken()`, cần tạo đúng attributes/authorities trong post-processor và kiểm method-security rules. Để test **nguồn tin cậy** của các claims, phải dùng AS HTTP integration.

## 16. MockMvc phải thực sự đăng ký Spring Security filters

Một cấu hình tích hợp cơ bản:

```java
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrdersHttpSecurityIntegrationTest {

  @Autowired MockMvc mockMvc;

  @Test
  void contextStartsWithSecurityFilters() {
    // Các request assertions xuất hiện ở mục tiếp theo.
  }
}
```

**`@AutoConfigureMockMvc` mặc định tích hợp Servlet filters khi được cấu hình bình thường**. Nếu test dùng `@AutoConfigureMockMvc(addFilters = false)`, hoặc tự xây `MockMvcBuilders.standaloneSetup(controller)` mà không áp Spring Security, request có thể vào Controller **không qua security chain**.

Với `MockMvcBuilders.webAppContextSetup(context)`, nên dùng:

```java
import static org.springframework.security.test.web.servlet.setup.SecurityMockMvcConfigurers.springSecurity;

MockMvc mockMvc = MockMvcBuilders.webAppContextSetup(context)
    .apply(springSecurity())
    .build();
```

Đây là **snippet**, cần imports của `MockMvcBuilders`/`WebApplicationContext`/test setup. Với `@WebMvcTest` slice, bảo đảm **security config thật được import** hoặc test phải công bố rõ chỉ kiểm MVC slice, không kết luận tất cả application chains đã hiện diện.

**Kiểm tra setup đầu tiên:** request protected GET không có token phải bị chặn, và fake introspector được gọi khi có Bearer header. Nếu không, **không công bố filter-chain test PASS**, kể cả mọi business assertions đều xanh.

## 17. Fake introspector: kiểm filter extraction mà không gọi AS

Một fake `OpaqueTokenIntrospector` hữu ích cho **filter-chain integration test** vì nó chỉ trả principal cho các token synthetic định nghĩa sẵn. Khi Bearer filter trích token sai, test sẽ từ chối.

```java
import java.time.Clock;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentLinkedQueue;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class FakeOrdersIntrospector implements OpaqueTokenIntrospector {

  // Chỉ synthetic tokens; không dùng access tokens thật.
  private final ConcurrentLinkedQueue<String> observed =
      new ConcurrentLinkedQueue<>();
  private final Clock clock;

  public FakeOrdersIntrospector(Clock clock) {
    this.clock = clock;
  }

  public void clearCalls() {
    observed.clear();
  }

  public List<String> calls() {
    return List.copyOf(observed);
  }

  @Override
  public OAuth2AuthenticatedPrincipal introspect(String token) {
    observed.add(token);

    if ("test-revoked".equals(token)
        || "test-expired".equals(token)
        || "test-unknown".equals(token)) {
      throw new BadOpaqueTokenException("Inactive synthetic token");
    }

    if ("test-read".equals(token)) {
      return principal("orders.read");
    }
    if ("test-write".equals(token)) {
      return principal("orders.write");
    }
    if ("test-wrong-scope".equals(token)) {
      return principal("billing.read");
    }

    throw new BadOpaqueTokenException("Unknown synthetic token");
  }

  private OAuth2AuthenticatedPrincipal principal(String scope) {
    return new DefaultOAuth2AuthenticatedPrincipal(
        "test-user-17",
        Map.of(
            "sub", "test-user-17",
            "iss", "https://auth.example.test",
            "aud", List.of("https://orders.example.test"),
            "scope", scope,
            "exp", Instant.now(clock).plusSeconds(600)),
        List.of(new SimpleGrantedAuthority("SCOPE_" + scope)));
  }
}
```

**Giới hạn cố ý:**

- Fake không có HTTP, Client authentication, actual AS active state hoặc revocation store.
- Fake trả principals đã có attributes/authorities; **không kiểm mapping thực của AS JSON**.
- `observed` lưu token value chỉ vì đây là **synthetic credentials trong unit/integration test**; **không làm tương tự trong production logs**.
- `test-revoked` luôn invalid; để test **state transition before→after** cần fake stateful hoặc test AS thật.
- `exp` minh họa được tạo động lúc introspection, nên **không thích hợp để test expiry boundary**. Dùng `Clock.fixed` và fixed expiration khi test TTL/expiry.

Điều test chứng minh là: **khi request thật có Bearer header, Spring đã đưa raw token vào bean fake** và xử lý thành principal hoặc authentication failure. Không tuyên bố fake này chứng minh RFC 7662.

## 18. Test configuration: chỉ đăng ký fake bean trong test

```java
import java.time.Clock;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;

@TestConfiguration
public class FakeIntrospectorTestConfiguration {
  @Bean
  @Primary
  FakeOrdersIntrospector fakeOrdersIntrospector() {
    return new FakeOrdersIntrospector(Clock.systemUTC());
  }
}
```

Test context:

```java
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
@Import(FakeIntrospectorTestConfiguration.class)
class OrdersFilterChainIT {

  @Autowired MockMvc mvc;
  @Autowired FakeOrdersIntrospector fake;

  @BeforeEach
  void clearFake() {
    fake.clearCalls();
  }

  // HTTP assertions ở phần tiếp theo.
}
```

`@Primary` chỉ có ý nghĩa khi Spring **giải quyết dependency injection** theo type; nếu production chain cấu hình trực tiếp một instance/bean khác, fake có thể **không được dùng**. Vì vậy test phải assert `fake.calls()` sau request.

**Không tạo đồng thời hai bean `@Primary OpaqueTokenIntrospector`**. Trong ứng dụng thực tế, hãy chọn `@Qualifier` hoặc test bean override có kiểm soát nếu có nhiều beans; bảo đảm giả lập chỉ tồn tại ở test classpath/profile và không thể được kích hoạt bởi Client ở production.

## 19. MockMvc: HTTP Bearer header và assertion fake được gọi

Thêm tests vào `OrdersFilterChainIT` ở mục trước:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;

@Test
void readTokenCallsActualBearerFilter() throws Exception {
  mvc.perform(get("/api/orders/42")
          .header(HttpHeaders.AUTHORIZATION, "Bearer test-read"))
      .andExpect(status().isOk());

  assertThat(fake.calls()).containsExactly("test-read");
}

@Test
void missingBearerIsRejectedBeforeController() throws Exception {
  mvc.perform(get("/api/orders/42"))
      .andExpect(status().isUnauthorized());

  assertThat(fake.calls()).isEmpty();
}

@Test
void invalidBearerCallsFakeAndGetsRejected() throws Exception {
  mvc.perform(get("/api/orders/42")
          .header(HttpHeaders.AUTHORIZATION, "Bearer test-revoked"))
      .andExpect(status().isUnauthorized());

  assertThat(fake.calls()).containsExactly("test-revoked");
}
```

Đây là **method snippets** để thêm vào test class, không phải một file Java độc lập với `@Test` ở top-level. Ngoài ra, giả định có một Controller fixture trả 200 cho `/api/orders/42` khi user được phép đọc; nếu thiếu controller hoặc object policy chặn, response có thể khác và **test phải sửa fixture**, không bỏ assertion bảo mật.

Nếu `fake.calls()` rỗng khi Bearer header đã gửi, nghi ngờ:

- `SecurityFilterChain` bị chọn nhầm.
- Bearer filter không được đưa vào MockMvc.
- `@AutoConfigureMockMvc(addFilters=false)` hoặc standalone setup.
- Chain đang sử dụng introspector/AuthenticationManager khác.
- Gateway/filter trước đó đã chặn hoặc rewrite header.

**Kiểm chứng cả 401 lẫn số lần fake được gọi** giúp nhận diện trường hợp một 401 bất kỳ che lấp việc chính Bearer filter chưa từng chạy.

## 20. Test không gọi Controller/repository sau khi authentication thất bại

Không chỉ assert HTTP status. Một revoked token không được tạo:

- Database write hoặc refund.
- Message queue event hay audit business action “success”.
- File export.
- Truy vấn dữ liệu tenant khác.
- Email/job phụ có side effect.

Một Controller/service test có thể cài một **test-only spy/counter**:

```java
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
class TestOrderController {
  static final AtomicInteger calls = new AtomicInteger();

  @GetMapping("/{orderId}")
  String getOrder(@PathVariable String orderId) {
    calls.incrementAndGet();
    return "test-order-" + orderId;
  }
}
```

Trong test:

```java
TestOrderController.calls.set(0);
// Call revoked synthetic token through MockMvc:
mvc.perform(get("/api/orders/42")
        .header(HttpHeaders.AUTHORIZATION, "Bearer test-revoked"))
    .andExpect(status().isUnauthorized());
assertThat(TestOrderController.calls.get()).isZero();
```

**Đây chỉ là minh họa kỹ thuật test**, không khuyến khích dùng static mutable counter trong production Controller. Tests chạy song song có thể tranh chấp counter; tốt hơn dùng test spy/mock service fixture hoặc isolated context và reset đúng vòng đời.

Với scope denial/tenant/object denial, phải assert **business write path không chạy**; nếu quyền object chỉ kiểm sau khi đọc row, repository read có thể vẫn chạy có kiểm soát, nên phân biệt **read-for-authorization** và **side effect bị cấm**.

## 21. Filter chain selection: thử mọi lớp URL và HTTP method

Đối với hai chains ở mục 9, kiểm tối thiểu:

| Request | Chain dự kiến | Kỳ vọng |
| --- | --- | --- |
| GET `/api/orders/42` | API | Yêu cầu `orders.read` |
| POST `/api/orders/42` | API | Yêu cầu `orders.write` |
| DELETE `/api/orders/42` | API | `denyAll` nếu chưa khai rule |
| GET `/api/public/ping` | API | Public khi không có token |
| GET `/api/unknown` | API | `denyAll` |
| GET `/health/live` | Fallback | `permitAll` |
| GET `/internal/admin` | Fallback | `denyAll` |
| GET `/api/admin/users` | API (mẫu này) | `denyAll`; nếu có admin chain riêng, phải match admin chain |
| GET `/api/orders/42/` | Phụ thuộc route/path matching | Không bypass auth |
| GET `/api/orders/%2e%2e/admin` | Container normalization | Không bypass auth bằng encoded path |

**Các đường encoded/normalize phụ thuộc Servlet container, firewall và matcher version.** Không chỉ test MockMvc nếu production reverse proxy/servlet path xử lý khác; thêm test qua web-server thực khi ranh giới path normalization có nguy cơ cao.

### Kiểm trực tiếp matcher của chains (tùy nhu cầu)

Có thể dùng bean `FilterChainProxy`/`SecurityFilterChain` để kiểm danh sách và matcher trong integration test. Nhưng **một test trực tiếp `chain.matches(mockRequest)` chưa chứng minh toàn HTTP request đi qua filters**, vì context path, servlet path và firewall normalization có thể khác. Dùng nó bổ sung, không thay MockMvc/real-server integration.

**Đừng chỉ kiểm tên bean hoặc số chain.** Các chains có thể tồn tại nhưng `@Order` sai, matcher rộng che matcher hẹp, hoặc chain quan trọng đã bị disable qua test profile.

## 22. RFC 6750: assert Bearer challenge đúng lúc

Khi request thiếu token:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
```

Khi token được gửi nhưng AS/validator từ chối:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

Khi token hợp lệ nhưng thiếu required scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.write"
```

Header cụ thể (realm, scope và error_description) phụ thuộc cấu hình và có những trường tùy chọn. Test nên kiểm **status + Bearer scheme + error code khi contract yêu cầu**, không phụ thuộc thứ tự các challenge parameters không quan trọng.

```java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;

mvc.perform(get("/api/orders/42")
        .header(HttpHeaders.AUTHORIZATION, "Bearer test-revoked"))
    .andExpect(status().isUnauthorized())
    .andExpect(header().string(
        HttpHeaders.WWW_AUTHENTICATE, containsString("invalid_token")));
```

**Không gửi raw token, refresh token hoặc introspection caller secrets trong `error_description` hoặc JSON error body.** Từ `active:false` không suy riêng “token expired” để tiết lộ chi tiết AS state.

## 23. Test 403: scope, tenant và object policy không phải token revoked

Spring scope thường map:

```text
scope: "orders.read"
-> GrantedAuthority("SCOPE_orders.read")
```

Rule `hasAuthority("SCOPE_orders.write")` phải từ chối token chỉ có `SCOPE_orders.read` khi gọi POST.

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

mvc.perform(post("/api/orders/42")
        .header(HttpHeaders.AUTHORIZATION, "Bearer test-read"))
    .andExpect(status().isForbidden());

assertThat(fake.calls()).containsExactly("test-read");
```

Với một **stateless API đã disable CSRF** theo ví dụ, kết quả 403 này được giải thích bởi **authority rule**, không phải thiếu CSRF token. Khi có CSRF bảo vệ, POST thiếu CSRF token có thể bị từ chối **trước khi đến authorization**, làm test “thiếu scope” PASS giả. Bổ sung CSRF token trong test khi muốn cô lập scope decision, và giữ test riêng chứng minh CSRF protection.

Một user có `orders.read` vẫn có thể bị từ chối nếu order thuộc user khác hoặc tenant khác. Không gắn mã `insufficient_scope` cho mọi business object failure nếu thiếu scope không phải nguyên nhân.

**Test revocation** phải có positive control 200 trước revoke, sau revoke 401; nếu từ đầu token đã 403 do thiếu scope, test đó không xác minh revocation.

## 24. Test Principal và SecurityContext: không rò user giữa requests

Các lỗi nguy hiểm:

- Singleton/ThreadLocal giữ tenant/principal từ request trước.
- Test dùng global static `SecurityContextHolder` nhưng không clear.
- Async task dùng wrong user context.
- Controller tin `X-User-ID` header thay vì principal đã xác minh.
- Custom authentication filter tự tạo `Authentication` dù introspection trả inactive.

Một test chuỗi:

```text
Request A: Bearer test-read      -> authentication user-A
Request B: no Authorization      -> must be anonymous/unauthenticated
Request C: Bearer test-revoked   -> must not inherit user-A
Request D: Bearer test-write     -> authentication user-B (if fixture defines)
```

Nếu request B/C vẫn đọc được dữ liệu của A, có thể có rò `SecurityContext`, cache theo user sai hoặc test setup giữ security context giữa requests.

**`MockMvc` xử lý mock requests trong cùng process** nên hữu ích để phát hiện một số bugs, nhưng thread scheduling/async/reactive contexts khác production. Với WebFlux phải dùng **`WebTestClient` + reactive Spring Security context**, không áp thẳng test Servlet vào reactive app.

## 25. HTTP introspection stub: kiểm đường RS→AS thật

Fake introspector cho biết filter được nối đúng, nhưng không kiểm **HTTP request đến AS**. Khi cần kiểm OAuth 2.0 introspection, nên chạy **stub AS** (ví dụ WireMock hoặc MockWebServer) và để RS dùng **real introspector**.

```mermaid
sequenceDiagram
    autonumber
    participant T as Integration test
    participant F as Spring FilterChain
    participant I as Real OpaqueTokenIntrospector
    participant A as Stub AS HTTP server
    participant C as Orders controller/service
    T->>F: GET /api/orders/42 Bearer test-token
    F->>I: introspect(test-token)
    I->>A: POST /oauth2/introspect + RS caller auth
    A-->>I: HTTP 200 JSON active=true
    I-->>F: Validated principal and authorities
    F->>C: Authenticated request
    C-->>T: 200 if route/object checks pass
    T->>F: GET /api/orders/42 Bearer inactive
    F->>I: introspect(inactive)
    I->>A: POST /oauth2/introspect
    A-->>I: HTTP 200 JSON active=false
    I--xF: Bad/invalid opaque token
    F-->>T: 401 Bearer invalid_token
```

Test phải assert cả hai hướng:

1. RS tạo `POST` đến **đúng introspection URI**.
2. HTTP body dùng `application/x-www-form-urlencoded` có `token`; `token_type_hint` nếu implementation gửi thì chỉ là hint.
3. AS caller authentication được gửi trên kênh tin cậy bằng phương thức được AS hỗ trợ, ví dụ Basic credentials dành riêng RS.
4. `active:true` tạo principal theo metadata/authority mapping chính xác.
5. `active:false` không tạo principal và protected request nhận Bearer `invalid_token`.
6. AS response malformed, HTTP 429/5xx, timeout/TLS error **không tự trở thành authenticated principal**.
7. Không log raw token hoặc Basic secrets từ HTTP recorder.

**Stub AS không chứng minh token store ở AS thật thay đổi khi revoke**, trừ khi fixture có state machine riêng. Kiểm RFC 7009 revoke cần **AS integration test riêng**.

## 26. Ví dụ WireMock-style stub: active và inactive

Đoạn Java dùng **WireMock API minh họa** (chưa khai dependency/import và test server lifecycle):

```java
// Pseudocode theo WireMock DSL; names/overloads cần khớp version.
stubFor(post(urlEqualTo("/oauth2/introspect"))
    .withHeader("Content-Type", containing("application/x-www-form-urlencoded"))
    .withRequestBody(containing("token=test-read"))
    .willReturn(okJson("""
        {
          "active": true,
          "iss": "https://auth.example.test",
          "aud": ["https://orders.example.test"],
          "sub": "test-user-17",
          "scope": "orders.read",
          "exp": 2000000600
        }
        """)));

stubFor(post(urlEqualTo("/oauth2/introspect"))
    .withRequestBody(containing("token=test-revoked"))
    .willReturn(okJson("""
        { "active": false }
        """)));
```

**Cần chú ý trước khi dùng:**

- `exp=2000000600` chỉ là **test timestamp**; phải đặt future tương ứng với **test clock** hoặc tạo fixture động để không hết hạn khi CI chạy vào thời điểm khác.
- Dùng matcher form-urlencoded chính xác khi test parser, **không chỉ `containing("token=...")`** nếu token chứa ký tự cần URL-encode.
- Stub nên kiểm **RS caller authentication** nhưng không in raw `Authorization: Basic ...`; WireMock request journal phải được hạn chế/redact.
- Không dùng cùng lúc **fake `@Primary OpaqueTokenIntrospector`** và real introspector trong một test rồi tưởng real HTTP đã được gọi.
- Real introspector có thể dùng `RestClient`/`RestOperations` tùy Spring version; test timeout cần cấu hình **đúng HTTP client mà production sử dụng**.
- `okJson`/DSL behavior phụ thuộc WireMock version; xem đây là mô hình cấu hình stub, không phải một class Java chạy độc lập.

Ví dụ Spring Boot properties trỏ tới test AS:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: http://127.0.0.1:18089/oauth2/introspect
          client-id: test-rs-orders
          client-secret: synthetic-test-only-secret
```

**`http://127.0.0.1` chỉ dùng cho localhost test stub**; production phải sử dụng AS endpoint **HTTPS có certificate validation**. Test URI/port có thể được inject động (ví dụ `@DynamicPropertySource`) để chạy CI song song không xung đột cổng.

## 27. AS–RS contract: kiểm `active` và metadata của đúng resource

Theo RFC 7662, thành công:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["https://orders.example.test"],
  "scope": "orders.read",
  "sub": "test-user-17",
  "exp": 2000000600
}
```

**`active` bắt buộc theo RFC 7662.** Các fields còn lại optional theo chuẩn nhưng có thể **bắt buộc trong AS–RS contract**, nhất là issuer, audience và expiry cho hệ orders.

Test các tình huống:

| AS body | Kỳ vọng RS theo policy bắt buộc `iss/aud/exp` |
| --- | --- |
| `{"active":false}` | Reject; không cần metadata thêm |
| `{"active":true, ...valid fields...}` | Có thể authenticate |
| `{}` | Contract violation; reject |
| `{"active":"true"}` | Sai kiểu; reject |
| `active:true` thiếu issuer | Reject khi contract bắt buộc |
| `active:true` thiếu audience | Reject, không tự điền orders |
| `active:true` có audience=billing | Reject dù scope có `orders.read` |
| `active:true` thiếu exp | Reject hoặc policy bảo thủ theo AS–RS contract |
| `active:true` exp đã qua | Reject theo expiry policy |
| `active:true` nhưng scope `billing.read` | Authentication có thể đạt; route GET orders bị 403 |

**Spring default opaque introspection không tự hiểu mọi validation rule của ứng dụng.** Nếu policy bắt buộc issuer/audience/exp, viết **custom `OpaqueTokenIntrospector` decorator** hoặc tầng xác minh đáng tin và test nó thông qua filter.

Đừng coi `client_id` là user ID hoặc dùng `sub` thiếu issuer namespace để truy vấn order; hai token cùng `sub` ở issuers khác nhau không mặc nhiên là cùng người.

## 28. Tự viết introspector decorator và kiểm nó có được gọi

Một decorator để enforce resource policy:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Collection;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class OrdersPolicyIntrospector implements OpaqueTokenIntrospector {

  private final OpaqueTokenIntrospector delegate;
  private final Clock clock;

  public OrdersPolicyIntrospector(OpaqueTokenIntrospector delegate, Clock clock) {
    this.delegate = delegate;
    this.clock = clock;
  }

  @Override
  public OAuth2AuthenticatedPrincipal introspect(String token) {
    OAuth2AuthenticatedPrincipal p = delegate.introspect(token);

    if (!"https://auth.example.test".equals(p.getAttribute("iss"))
        || !forOrders(p.getAttribute("aud"))
        || !validExpiry(p.getAttribute("exp"))) {
      throw new BadOpaqueTokenException(
          "Opaque access token violates resource policy");
    }
    return p; // Không tự thêm scope/role chưa có trong trusted metadata.
  }

  private static boolean forOrders(Object value) {
    return (value instanceof String one
                && one.equals("https://orders.example.test"))
        || (value instanceof Collection<?> many
                && many.contains("https://orders.example.test"));
  }

  private boolean validExpiry(Object value) {
    final Instant expiry;
    try {
      if (value instanceof Instant instant) {
        expiry = instant;
      } else if (value instanceof Number seconds) {
        // Ví dụ chỉ nhận NumericDate nguyên giây theo contract.
        long count = new java.math.BigDecimal(
            seconds.toString()).longValueExact();
        expiry = Instant.ofEpochSecond(count);
      } else {
        return false;
      }
    } catch (NumberFormatException
             | ArithmeticException
             | java.time.DateTimeException invalid) {
      return false;
    }
    return expiry.isAfter(clock.instant());
  }
}
```

Code cần xử lý thời gian fractional nếu AS contract cho phép, trust registry nhiều issuers và sender binding riêng. **Mẫu chỉ minh họa token policy của orders**, không phải OAuth verifier sản xuất hoàn chỉnh.

**Điều test phải phát hiện**: nếu bean `OrdersPolicyIntrospector` được tạo nhưng `SecurityFilterChain` vẫn inject plain delegate, token `aud=billing` có thể qua được. Vì vậy test qua HTTP với stub AS trả **active true nhưng sai audience**, kỳ vọng authentication failure, là thiết yếu.

## 29. Lỗi AS: response fail-closed nhưng không gán nguyên nhân sai

Hệ thống cần tách:

```text
RFC7662 HTTP 200 active=false:
  token not active for context -> reject

AS HTTP 401 / 403:
  RS introspection caller authentication/authorization failure
  -> verification unavailable / operational error

AS HTTP 429, 5xx, timeout, TLS error:
  no trusted state -> fail closed
  -> do not cache inactive as if AS had replied
```

Không nhất thiết mọi lỗi mạng được Spring mặc định map 503. Thư viện có thể gói lỗi thành `OAuth2IntrospectionException`/`AuthenticationException` theo version; nếu ứng dụng muốn phân biệt **401 invalid_token** với **503 verification_unavailable**, cần **typed exception classification và handler** phù hợp trước/ngoài MVC Controller, cùng tests xác nhận.

**Một `@ControllerAdvice` không đủ chắc chắn** vì Bearer authentication xảy ra trong filter pipeline trước controller.

Test fault injection:

- Connect timeout, read timeout và **total request deadline**.
- AS trả HTTP 429/500/503.
- AS trả 200 nhưng body JSON malformed hoặc `active` thiếu.
- AS trả 401 vì **RS caller secret** sai (không kết luận user token expired).
- TLS certificate mismatch, không tự fallback HTTP.
- HTTP client pool saturation và retry storm.
- Cache expired cộng AS unavailable → **không sử dụng stale active vô hạn**.

**Test cần chứng minh không có protected side effect**, và Client-facing response theo đúng error contract của ứng dụng, không phải chỉ `status != 200`.

## 30. Cache introspection: filter chain test phải biết staleness

Khi cache wrapper bọc `OpaqueTokenIntrospector`:

```text
BearerTokenAuthenticationFilter
  -> caching introspector
       -> hit: previously validated principal metadata
       -> miss: trusted AS introspection
  -> resource-specific token policy
  -> route authorization
```

**Không đặt logic policy/expiry sau một nơi mà cached principal được trả thẳng và bỏ qua validation**. Nếu cache lưu principal đã được xác minh thì key/metadata phải đúng trust context, TTL và policy version; các kiểm tra request-specific (tenant/object, DPoP/mTLS proof) vẫn chạy mỗi request.

Test:

1. Token T active, AS trả `active:true`, RS cache positive.
2. Gọi lại T và assert AS QPS giảm (tùy cache design).
3. Revoke T tại AS, xác nhận **AS authoritative state** đã thay.
4. Kiểm request với T trên từng RS pod trong **revocation staleness budget**.
5. Sau TTL/invalidation, phải bị reject.
6. AS timeout sau TTL **không được kéo dài stale positive**.
7. `exp` ngắn hơn TTL phải là **hard deadline**.
8. Nếu event đến khi một in-flight load còn active, không được cache stale lại vượt contract.
9. Token U không liên quan vẫn active, tránh PASS giả do AS outage toàn hệ.

**Cache key không nên chỉ theo `sub`**: cùng một user có nhiều opaque tokens với `exp`, scope, audience và revoke state khác nhau. Có thể dùng HMAC token fingerprint và trust partition riêng cho issuer/resource/policy.

## 31. Sender-constrained tokens: filter chain không tự kiểm mọi proof

Token có thể yêu cầu:

- **DPoP RFC 9449:** `Authorization: DPoP ...` + signed DPoP proof có `jti`, `iat`, `htm`, `htu`, `ath` và nonce khi áp dụng, public-key binding `cnf.jkt`.
- **mTLS RFC 8705:** `cnf["x5t#S256"]` gắn token với certificate của **Client→RS TLS channel**.

**OpaqueTokenIntrospector chỉ nhận token string** nên không tự có đầy đủ HTTP method, URL, proof JWT và authenticated peer certificate của request. Nếu profile yêu cầu sender-binding, cần **request/TLS-aware authentication layer** và tests chuyên biệt.

| Trạng thái | Proof/certificate | Kỳ vọng |
| --- | --- | --- |
| Token active, proof DPoP hợp lệ | Ký đúng, URL/method/ath/nonce/jti đúng | Có thể authenticate |
| Token revoked, proof hợp lệ | Dù proof đúng | Deny |
| Token active, proof sai key | Không khớp `cnf.jkt` | Deny |
| Token active, DPoP proof replay | `jti` đã dùng | Deny trong replay window |
| Token active, mTLS peer cert sai | Thumbprint không khớp | Deny |
| Token active, gateway gửi `X-Client-Cert` do Client giả | Không tin spoofed header | Deny |

**Không coi một request Bearer-only có fake `opaqueToken()` là test DPoP/mTLS**, và không tự downgrade sender-bound token khi hệ thiếu proof filter. Hãy kiểm **filter chain có verifier thực, nằm đúng chỗ và không bị bypass khi cache hit**.

## 32. CSRF test: đừng nhầm 403 CSRF với 403 thiếu scope

CSRF (Cross-Site Request Forgery) là một lớp phòng vệ cho **request dùng credentials tự động được trình duyệt gửi**, thường là cookie/session. Với **stateless API dùng Bearer token chỉ trong Authorization header**, ứng dụng có thể chọn tắt CSRF sau khi đánh giá threat model.

Với chain ở mục 9, `csrf.disable()` khiến POST missing `orders.write` bị 403 vì **authority rule**, không phải thiếu CSRF token. Nhưng một ứng dụng BFF có browser cookie/session không nên vô điều kiện copy `csrf.disable()`:

```text
Cookie-authenticated BFF / browser form:
  POST /orders/42
  no CSRF token
  -> CSRF filter may deny before method/route authorization.

Bearer-only stateless API:
  POST /api/orders/42
  Bearer token active, orders.read only
  -> route authority missing orders.write -> 403.
```

Với chain có CSRF enabled, để kiểm scope **độc lập**, dùng Spring Security Test:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;

mockMvc.perform(post("/orders/42")
        .with(csrf())
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders.read"))))
    .andExpect(status().isForbidden());
```

Đây là **đường và chain giả định khác** vì ví dụ `/api/**` đã disable CSRF. Trong test CSRF, cần:

1. `POST` không có CSRF token bị deny theo policy cookie-auth.
2. `POST` có CSRF token nhưng thiếu scope vẫn bị deny.
3. `POST` có CSRF token, authentication và scope đúng có thể tới business layer.
4. Không dùng `with(csrf())` để làm token Bearer invalid trở thành valid.
5. CSRF bypass/exclusion chỉ áp đúng routes/credentials được review.

**Nếu test 403 thiếu scope PASS chỉ vì thiếu CSRF token, đó là false positive authorization test.** Assert thêm introspector invocation/CSRF reason hoặc cấp CSRF test token để cô lập nguyên nhân.

## 33. CORS preflight: OPTIONS có thể không mang Bearer token

Trình duyệt có thể gửi preflight:

```http
OPTIONS /api/orders/42 HTTP/1.1
Host: orders.example.test
Origin: https://app.example.test
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization
```

Request này **thường không chứa Bearer token** của API call thực. CORS cần được xử lý trước authentication challenge theo policy, nếu không browser có thể chặn request dù access token hợp lệ.

Spring có thể tích hợp CORS qua:

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Bean
CorsConfigurationSource apiCorsConfiguration() {
  CorsConfiguration cors = new CorsConfiguration();
  cors.setAllowedOrigins(List.of("https://app.example.test"));
  cors.setAllowedMethods(List.of("GET", "POST"));
  cors.setAllowedHeaders(List.of("Authorization", "Content-Type"));
  cors.setAllowCredentials(false); // Ví dụ: Bearer-header-only API.

  UrlBasedCorsConfigurationSource source =
      new UrlBasedCorsConfigurationSource();
  source.registerCorsConfiguration("/api/**", cors);
  return source;
}
```

Kết nối vào API chain:

```java
// Trong HttpSecurity builder khi dùng cấu hình CORS:
// .cors(org.springframework.security.config.Customizer.withDefaults())
```

**Đây là thiết kế CORS minh họa**, cần so với Spring version, proxy/ingress và thực tế credentials của frontend. Đừng dùng `allowedOrigins("*")` cùng credentials hoặc trả `Access-Control-Allow-Origin` tùy tiện.

Test cases:

| Preflight/request | Kỳ vọng |
| --- | --- |
| OPTIONS origin được phép, method/header được phép | Không bị yêu cầu Bearer token; CORS response đúng |
| OPTIONS origin lạ | Bị từ chối theo CORS policy, không rò nội dung |
| OPTIONS yêu cầu method không trong allowlist | Không cấp CORS permission |
| GET thực không token | Protected route vẫn 401 |
| GET thực Bearer revoked | Protected route vẫn 401, dù Origin hợp lệ |
| GET thực token đúng | Có thể 200 theo authorization |

**CORS không phải authentication và không thay thế OAuth 2.0 scope/audience.** Một request không đến từ browser vẫn có thể trực tiếp gọi API, dù Origin không trong allowlist. Test CORS chỉ xác nhận hành vi trình duyệt/proxy policy, không phải cấp quyền truy cập.

## 34. Method Security và object authorization phải có test riêng

Một Controller có thể được filter cho qua với `SCOPE_orders.read` nhưng business service vẫn cần kiểm **order ownership**. Ví dụ:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {}
```

Service policy minh họa:

```java
@PreAuthorize(
    "hasAuthority('SCOPE_orders.read') " +
    "and @ordersPermission.canRead(authentication, #tenantId, #orderId)")
public OrderDto getOrder(String tenantId, String orderId) {
  return repository.findInTenant(tenantId, orderId)
      .map(OrderDto::from)
      .orElseThrow(OrderNotFoundException::new);
}
```

`ordersPermission`, `OrderDto`, `repository` và `OrderNotFoundException` là **application abstractions**, không phải Spring mặc định. `#tenantId` và `#orderId` cần tên tham số được khai báo/lưu bởi compiler (ví dụ `-parameters`) hoặc cơ chế annotation phù hợp.

Test:

- Token active đúng scope, user được phép ở tenant Acme và owner của order → có thể 200.
- Token active đúng scope, user khác owner → 403/404.
- Token active đúng scope, tenant Beta khi user chỉ thuộc Acme → 403/404.
- `@EnableMethodSecurity` bị bỏ hoặc service self-invocation bypass proxy → test negative phải phát hiện.
- Cache business object key phải chứa **authorized tenant/context**, không chỉ orderId, nếu IDs lặp giữa tenants.
- Token bị revoke không được tới service business path dù user đã từng có quyền.

**Một test `opaqueToken()` có thể giúp kiểm method-security conditions**, nhưng **không chứng minh principal/tenant metadata đó thực sự được AS xác minh**. Test AS→RS validator riêng để kiểm nguồn tin cậy.

## 35. Servlet dispatch, async và đường lỗi: không chỉ test dispatcher REQUEST

Một API có thể trả:

- JSON đồng bộ.
- `Callable`/`DeferredResult`/`@Async`.
- File stream hoặc server-sent events.
- Error dispatch (HTTP 500/404 page).
- Forward nội bộ tới endpoint khác.

Các trường hợp cần kiểm:

1. **Authentication per request:** một `SecurityContext` không bị rò sang request mới trên reused threads.
2. **Async:** context propagation và authorization trên async execution phù hợp contract.
3. **Error dispatch:** trang lỗi không lộ metadata/principal/token; không vô tình vào chain khác.
4. **Forward:** không tạo đường bypass nếu route/method security giả định chỉ có một dispatcher type.
5. **SSE/WebSocket/streaming:** không dựa vô hạn vào một lần introspection nếu long-lived session có revocation/expiry requirements.
6. **Servlet path/context path:** gateway rewrite không làm matcher chọn chain sai.

**Không yêu cầu mọi phiên bản Spring kiểm lại Bearer token trên mọi redispatch/async continuation**; đó là behavior phụ thuộc filter chain/container. Kiểm **security contract** của ứng dụng: tenant/identity đúng, không lộ credential, request mới không inherit `Authentication` và long-lived operations có reauthorization policy được duyệt.

Với **WebFlux**, dùng `SecurityWebFilterChain`/`WebTestClient` và **ReactiveOpaqueTokenIntrospector** thay cho ví dụ Servlet; các khái niệm giống nhau nhưng classes và execution context khác.

## 36. Test isolation, concurrency và anti-flaky practices

Một suite có thể PASS từng test nhưng FAIL khi chạy song song vì test state rò:

```text
Test 1: fake introspector records token T1
Test 2: expects call list empty
Test 1/2 run concurrently on shared Spring context
-> shared call list/clock/cache -> flaky assertions.
```

Thực hành:

- Dùng **fixture reset** trước mỗi test hoặc **isolated test context** cho mutable state.
- Không dùng raw production tokens trong fake maps hoặc test reports.
- Khi test token expiration, dùng `Clock.fixed` và future `exp` relative to test clock; không dựa vào `Thread.sleep` dài.
- Khi test cache, dùng `Ticker`/fake clock và bounded expiry; không nâng TTL vô hạn để test nhanh.
- Với integration AS stub, dùng **dynamic port** hoặc isolated process để tránh CI parallel port collision.
- Test lỗi concurrent refresh/AS load bằng **barrier/latch** thay random sleeps; có hard timeout.
- Tránh `@DirtiesContext` bừa bãi nếu có thể cô lập state nhẹ hơn, nhưng sử dụng khi production config/cache singletons không thể reset an toàn.
- Đảm bảo `@AutoConfigureMockMvc(addFilters=false)` không xuất hiện ở security integration suite.
- Không để test profile chứa `permitAll` override production policy rồi công bố đó là kiểm filter production.
- Phân biệt **filter test** với **real web server/gateway test**: MockMvc không hoàn toàn thay network ingress, TLS/mTLS hoặc proxy rewrites.

**Một test PASS đáng tin cần ghi rõ setup, chain, HTTP input, introspector được gọi hay không, expected status/challenge và side effects**, không chỉ kiểm một controller DTO.

## 37. Ma trận test filter chain: 72 tình huống cần phủ

Ma trận tập trung vào **Spring Servlet Security + OAuth opaque Resource Server**. Những cases gắn DPoP/mTLS, nhiều chain, multi-tenant hoặc cache chỉ áp dụng khi ứng dụng thực sự có tính năng tương ứng.

| ID | Input/tình huống | Kỳ vọng cần chứng minh |
| --- | --- | --- |
| FC01 | GET protected route không Bearer | 401 Bearer challenge, controller không chạy |
| FC02 | GET protected route với `test-read` | Filter gọi introspector, có thể 200 nếu owner đúng |
| FC03 | POST orders với `test-write` | Được qua route scope, vẫn kiểm business/CSRF profile |
| FC04 | GET với token unknown | 401 `invalid_token` |
| FC05 | GET với token revoked | 401 `invalid_token` |
| FC06 | GET với token expired | 401 `invalid_token`, không chấp nhận cache cũ |
| FC07 | AS HTTP 200 `active:false` | Không tạo Authentication |
| FC08 | AS HTTP 200 `active:true` đủ metadata | Tạo principal với authorities đúng |
| FC09 | AS HTTP 200 thiếu boolean `active` | Contract error; fail closed |
| FC10 | AS HTTP 200 `"active":"true"` | Không ép string thành boolean trusted |
| FC11 | Token `active:true` issuer sai | Custom RS policy từ chối |
| FC12 | Token `active:true` audience=billing | Orders policy từ chối |
| FC13 | Token `active:true` thiếu `exp` theo contract | Từ chối, không tự điền |
| FC14 | Token `exp` trước hoặc bằng now | Từ chối đúng boundary |
| FC15 | Token có `orders.read` trên GET | Authority rule đạt |
| FC16 | Token chỉ có `billing.read` trên GET orders | 403, không nhầm revoke |
| FC17 | Token chỉ có `orders.read` trên POST | 403 thiếu `orders.write` |
| FC18 | Token có `orders.write` trên GET nhưng không `orders.read` | Deny nếu contract không coi write bao gồm read |
| FC19 | Token có scope đúng nhưng order owner khác | 403/404 business authorization |
| FC20 | Token có scope đúng nhưng tenant sai | 403/404; không dùng request header để cấp quyền |
| FC21 | Token active nhưng user principal bị giả từ Client header | Không tin `X-User-ID` |
| FC22 | Service token thiếu user `sub` cho route user-bound | Từ chối theo principal-type policy |
| FC23 | `/api/orders/**` nhận chain API | Introspector fake ghi đúng token |
| FC24 | `/health/live` nhận fallback public | Có thể 200 không token |
| FC25 | `/internal/admin` nhận fallback deny | Không 2xx; không chạy controller |
| FC26 | `/api/unknown` nhận API chain deny | Không mở route mặc định |
| FC27 | `/api/admin/**` khi thêm chain admin cụ thể | Admin chain ưu tiên đúng |
| FC28 | Đảo `@Order`, generic chain che admin chain | Test phát hiện bypass |
| FC29 | Chain `securityMatcher` bỏ sót URL nội bộ | Test phát hiện unprotected path |
| FC30 | GET `/api/public/ping` không token | `permitAll` cho qua |
| FC31 | GET `/api/public/ping` Bearer invalid | Kiểm behavior Bearer auth trước permitAll |
| FC32 | GET `/api/public/ping` Bearer active | Đúng public response, không nâng quyền |
| FC33 | Bearer header syntactically malformed | Không tạo Authentication, resolver/entry point đúng |
| FC34 | Nhiều credential delivery methods | Reject theo Bearer resolver policy |
| FC35 | Basic header gửi tới opaque Bearer resource | Không được xem như Bearer token |
| FC36 | Token có case khác | Raw token không bị normalize |
| FC37 | GET có query `?access_token=...` | Không tự chấp nhận ngoài resolver contract |
| FC38 | `@AutoConfigureMockMvc(addFilters=false)` | Suite security phải phát hiện/vô hiệu cấu hình |
| FC39 | `MockMvcBuilders.standaloneSetup` thiếu security | Không coi là auth filter test |
| FC40 | `opaqueToken()` post-processor | Chỉ tuyên bố authorization test, không HTTP introspection |
| FC41 | `jwt()` post-processor trong opaque RS test | Không coi là kiểm opaque introspector |
| FC42 | `@WithMockUser` vào route scope | Test phải nhận diện giả authorities khác OAuth principal |
| FC43 | Fake introspector không được chain gọi | Assert fake call count/synthetic token |
| FC44 | Production introspector bean được wire thay fake | Detect test configuration ineffective |
| FC45 | HTTP AS stub không nhận POST introspect | Test FAIL, không chỉ xem controller status |
| FC46 | RS introspection caller secret sai | AS caller failure; không coi user token expired |
| FC47 | AS HTTP 429 | Dependency rate-limit handling, fail closed |
| FC48 | AS HTTP 500/503 | Dependency handling, không cache state giả |
| FC49 | AS read/connect timeout | Fail closed, classify outage |
| FC50 | AS TLS validation failure | Không fallback HTTP/disable TLS |
| FC51 | AS trả JSON lỗi parse | Fail closed, không authenticated |
| FC52 | AS `active:false` và RS cache expired | 401 `invalid_token` |
| FC53 | Cached `active:true` nhưng `exp` đã tới | Reject despite cache hit |
| FC54 | AS revoke token trước `exp` | RS reject trong revoke SLO |
| FC55 | AS outage sau positive cache TTL | Không stale-allow vô hạn |
| FC56 | Revoke-vs-cache-load race | Late active response không vượt invalidation/fencing contract |
| FC57 | Cache key theo `sub` trộn T1/T2 | Test bắt lỗi/require per-token key |
| FC58 | Token U khác T revoked | U vẫn active, loại false positive |
| FC59 | OPTIONS preflight Origin allowed | CORS response đúng, không đòi Bearer nếu policy cho phép |
| FC60 | OPTIONS preflight Origin denied | Không cấp Access-Control-Allow-Origin sai |
| FC61 | Browser cookie POST không CSRF token | CSRF filter chặn nếu profile yêu cầu |
| FC62 | Bearer-only stateless POST đúng scope | Không bị CSRF bất ngờ theo thiết kế |
| FC63 | POST thiếu scope nhưng cũng thiếu CSRF | Test cô lập nguyên nhân 403 |
| FC64 | Method `@PreAuthorize` bị bỏ bật | Negative method auth test phát hiện |
| FC65 | Service self-invocation bỏ proxy | Không bypass object/tenant authorization |
| FC66 | Two sequential HTTP requests khác users | Không rò SecurityContext |
| FC67 | Async/DeferredResult request | Identity/tenant context đúng trong continuation |
| FC68 | Error/forward dispatch | Không lộ dữ liệu hoặc bypass chain |
| FC69 | DPoP-bound token với proof đúng | Request-specific sender verifier chạy |
| FC70 | DPoP-bound token thiếu/sai proof | Từ chối dù introspection active/cache hit |
| FC71 | mTLS-bound token sai peer certificate | Từ chối, không tin forged proxy header |
| FC72 | Body/header/log trace chứa raw token/Client secret | Security test FAIL; redaction được kiểm |

### Nhóm test nên là release gate

Đối với một **Bearer-only opaque RS cơ bản**, ưu tiên **FC01–FC18**, **FC23–FC26**, **FC30–FC31**, **FC33–FC36**, **FC38–FC49**, **FC52–FC55**, **FC58** và **FC72**. Các test khác bổ sung theo chức năng được bật.

**Một case PASS cần có expected chain, HTTP input, AS/fake state, expected status/challenge và expected Controller/service side effects.** Ghi rõ test nào dùng real HTTP AS stub và test nào chỉ dùng fake principal.

## 38. Case study: user thường lọt admin API vì test bỏ filter

### 38.1. Bối cảnh

Ứng dụng có:

```text
GET /api/orders/42       -> orders.read
GET /api/admin/users     -> admin.read
GET /health/live         -> public
```

Nhóm phát triển có hai filter chains:

```java
// Cấu hình sai thứ tự:
@Order(1)
SecurityFilterChain apiChain(...) {  // securityMatcher("/api/**")
  // only orders rules; permissive fallback in old version
}

@Order(2)
SecurityFilterChain adminChain(...) { // securityMatcher("/api/admin/**")
  // requires SCOPE_admin.read
}
```

Vì chain API khớp `/api/admin/users` trước, admin chain **không được chọn**. Nếu API chain có một `anyRequest().permitAll()` legacy, đường admin có thể truy cập trái phép.

### 38.2. Vì sao các test cũ vẫn xanh?

```java
@AutoConfigureMockMvc(addFilters = false)
class AdminControllerTest {
  @Test
  void adminPageWorks() {
    // test chỉ mong 200 khi mock user được cấp quyền bên ngoài filter
  }
}
```

**Hai lỗi kiểm thử chồng nhau:**

1. Test controller dùng `addFilters=false` nên không hề chạy `FilterChainProxy`.
2. Chỉ kiểm **admin user được 200**, không có negative test **ordinary user phải 403/401**.

Một test authorization dùng `with(opaqueToken())` cũng có thể che lấp **introspection không chạy** nếu chỉ kiểm controller output.

### 38.3. Kế hoạch sửa và regression tests

Sửa cấu hình:

```text
@Order(1): /api/admin/**  -> strict SCOPE_admin.read
@Order(2): /api/**        -> orders specific rules, deny-by-default
@Order(3): fallback       -> only explicit public routes, deny others
```

Kiểm thử:

| Request | Kỳ vọng |
| --- | --- |
| Admin token active đúng audience/scope, GET admin | 200 theo business policy |
| Orders token active `orders.read`, GET admin | 403 thiếu admin authority |
| Bearer inactive, GET admin | 401 `invalid_token` |
| Không token, GET admin | 401 |
| Orders token active GET orders | 200 nếu owner đúng |
| Không token GET internal unpublished route | Không 2xx |
| Test AS stub active true nhưng wrong admin audience | Reject |
| Fake introspector call count khi gửi Bearer | Đúng chain/bean được gọi |

**Lưu ý:** Đường admin cụ thể có thể dùng **introspector profile riêng và audience khác**. Nếu vậy, cần kiểm một token orders **không tự dùng được tại admin** dù có cùng `sub` hoặc AS issuer.

### 38.4. Bổ sung test chống lỗi cấu hình trở lại

Kiểm chain được selected không chỉ bằng output:

1. Sử dụng **actual Bearer header** trên admin route.
2. Inject **admin-specific test introspector** và verify calls.
3. Assert orders introspector **không nhận** admin Bearer token nếu profile phân biệt.
4. Kiểm admin chain đứng trước API chain trong cấu hình và request thực.
5. Dùng **real HTTP AS stub** khi muốn chứng minh AS caller audience/issuer policy.
6. Chạy test qua **real embedded web server** cho path normalization/proxy behavior nhạy cảm.
7. Đặt `anyRequest().denyAll()` trên các chains trừ khi route thật sự được policy cho phép.

**Bài học:** Một “security unit test” không đăng ký filter chain có thể PASS ngay cả khi production authentication/authorization bị bypass. Bộ test phải chứng minh **đúng chain, đúng filter, đúng introspector và đúng denial**, không chỉ 200 của Controller.

## 39. Checklist production, runbook và 35 anti-pattern

### 39.1. Checklist filter-chain release gate

| Kiểm tra | Bằng chứng PASS cần có |
| --- | --- |
| API chain match đúng path/method? | Positive/negative MockMvc HTTP Bearer tests |
| Có fallback chain deny-by-default? | Protected non-API/internal paths không 2xx |
| Multi-chain order không bị generic matcher che? | Admin-vs-API tests |
| Test có chạy Spring Security filters thật? | `@AutoConfigureMockMvc` with filters, call counts |
| Không dùng `addFilters=false` trong security IT? | CI/static review |
| Không chỉ dựa vào `opaqueToken()` mock? | Có real Authorization header test |
| Bearer header được resolver đọc đúng? | Fake introspector nhận đúng synthetic token |
| Missing token tạo Bearer challenge? | 401 + `WWW-Authenticate` |
| Invalid/revoked token bị chặn? | 401 `invalid_token`, controller không chạy |
| Wrong issuer/audience bị chặn? | Real introspector + policy negative tests |
| RFC 7662 `active` được kiểm đúng? | AS stub active:false/missing/invalid type |
| Scope được map `SCOPE_*` chính xác? | 200/403 route tests |
| Không nâng `ROLE_ADMIN` từ Client input? | Principal mapping/role tests |
| Tenant/object authorization vẫn có? | Cross-user/tenant tests |
| Method security không bị self-invocation bypass? | Proxy boundary negative tests |
| CSRF/CORS phù hợp Client authentication model? | Cookie vs Bearer stateless tests |
| Public permitAll kèm bad Bearer có contract rõ? | Two-request test |
| Preflight không cần Bearer khi CORS policy cho phép? | OPTIONS Origin/header tests |
| No request leaves SecurityContext in next request? | Sequential/concurrent context tests |
| Custom introspector bean thực sự được chain dùng? | Fake/spy call assertions |
| AS introspection HTTP parser/caller auth đúng? | Stub AS request journal được redaction |
| AS timeout/5xx/RS caller 401 không được coi active? | Fault injection, fail closed |
| AS outage được phân loại khác invalid token? | HTTP error contract, metrics |
| Cache TTL không vượt exp/revocation budget? | Fake Clock/Ticker/revoke tests |
| Cache positive cũ không resurrect sau invalidation? | Barrier/race tests nếu có event |
| DPoP/mTLS request-binding có verifier riêng? | Proof/cert negative tests |
| No token/secret in logs, headers or error body? | Log/API response redaction scan |
| Test profiles không weaken authorization? | Compare production/test configurations |
| Async/dispatch/stream semantics được xét? | App-specific integration tests |
| Production ingress/proxy rewrite có test? | Embedded web server/gateway tests |
| CI runs tests concurrently without state leak? | Repeat/parallel runs with reset |
| Có owner và rollback an toàn? | Reviewed incident/runbook & release gate |

**Không đánh dấu PASS bằng “Context loads” hoặc “1 request trả 200”.** Mỗi mục cần **evidence**: test nào chạy thực, chain nào được chọn, policy nào được xác minh và trường hợp phủ định nào có trong suite.

### 39.2. Khi API bất ngờ trả 200 dù Bearer token invalid

Runbook:

1. **Xác nhận request thực** có Bearer token invalid và route đúng, không dùng token khác qua proxy/BFF.
2. Ghi request ID, route, HTTP method, instance và deployment version; **không ghi raw token**.
3. Kiểm `FilterChainProxy` có được Servlet container đăng ký không; filter có bị disable qua config profile không.
4. Kiểm **matchers và `@Order`**: route có rơi vào fallback `permitAll` hoặc chain khác không.
5. Kiểm `BearerTokenAuthenticationFilter` thật có được bật cho chain đã chọn không.
6. Kiểm token được trích ra từ header nào và có **resolver custom** cho phép bypass qua query/header khác không.
7. Kiểm **`OpaqueTokenIntrospector` bean chính xác**; có fake/test bean nhầm lọt vào production không.
8. Xác minh AS `active:false` ở caller đúng; không suy từ AS 200 là token active.
9. Kiểm **cache active stale**, expiry, revocation TTL và event race.
10. Kiểm Controller/service **có bypass authentication** qua cấu hình `permitAll`, forward hoặc custom filter không.
11. **Contain** bằng deny-by-default/disable endpoint hoặc sửa chain order, không bỏ introspection để cứu availability.
12. Chạy regression tests gồm **missing/invalid/revoked token, ordinary-user admin access, wrong audience/issuer**.
13. Kiểm side effects/logs và tenant data đã bị lộ; thực hiện incident response/privacy process nếu cần.

**Đừng tự động kết luận “AS compromise”** nếu nguyên nhân là một `@Order` sai. Xác định ranh giới đã bị bypass trước khi mở rộng xử lý.

### 39.3. Khi tất cả API trả 401 sau deploy

1. Tách **401 RS Bearer invalid_token** với **AS HTTP 401 do RS introspection caller credentials**.
2. Kiểm AS introspection URI, Client secret version, TLS/hostname verification, network policy.
3. Kiểm custom introspector có **issuer/audience** contract đúng cho environment hay đã hardcode sai URL.
4. Kiểm AS `active:true`/`exp` data types và Spring token mapping sau version upgrade.
5. Kiểm filter chain selection có generic deny-all đứng trước API chain không.
6. Kiểm **clock skew** và cache key policy epoch/key rotation.
7. Kiểm CORS preflight bị yêu cầu authentication khiến browser thất bại trong khi curl hoạt động.
8. Kiểm client refresh/invalid_grant behavior; không kết luận mọi user session expired từ AS timeout.
9. Đảm bảo **fail-closed** trong khi sửa, không `permitAll` toàn bộ protected API.
10. Rollback theo cấu hình đã qua security review và chạy negative regression suite.

**Một AS timeout hoặc caller secret error không chứng minh access token expired.** Nếu ứng dụng muốn 503 cho verification unavailable, phải có typed error mapping và test, không tự giả Spring luôn trả đúng status.

### 39.4. Các anti-pattern thường gặp

1. **“`opaqueToken()` test PASS nghĩa AS introspection hoạt động.”** Không; có thể fake principal.
2. **“`@WithMockUser` là đủ test OAuth scope.”** Không nếu authorities/claims khác token thật.
3. **“`jwt()` giúp test opaque introspector.”** Không kiểm đúng token format/validation path.
4. **“`@AutoConfigureMockMvc(addFilters=false)` giúp integration tests chạy nhanh hơn mà vẫn kiểm security.”** Sai: bỏ filter.
5. **“Standalone MockMvc tự chạy toàn SecurityFilterChain.”** Không nếu chưa apply integration.
6. **“Một `SecurityFilterChain` bean bảo vệ mọi URL.”** Không nếu matcher hạn chế phạm vi.
7. **“`anyRequest().denyAll()` trong API chain bảo vệ mọi URL của app.”** Không; chỉ URL match chain.
8. **“Spring cộng tất cả các matching chains.”** Không; first matching chain.
9. **“`@Order` không ảnh hưởng bảo mật.”** Có thể che chain hẹp bằng chain rộng.
10. **“CORS allowed origin chính là quyền API.”** Không: browser policy khác authn/authz.
11. **“OPTIONS preflight luôn mang Bearer token.”** Thường không; cần CORS xử lý đúng.
12. **“`permitAll` tự bỏ qua Bearer authentication filter.”** Không nhất thiết.
13. **“`web.ignoring()` như `permitAll` nhưng gọn hơn.”** Không: bỏ toàn security chain.
14. **“CSRF 403 chứng minh thiếu scope.”** Sai nguyên nhân nếu CSRF đã chặn trước.
15. **“Disabled CSRF an toàn cho mọi browser API.”** Không với cookie/session auth.
16. **“Controller đọc được Authorization header nghĩa introspection đã chạy.”** Không.
17. **“HTTP 200 từ introspection nghĩa token active.”** Không, có thể `active:false`.
18. **“`active:true` nghĩa token dùng cho mọi Resource Server.”** Không: audience.
19. **“Scope `orders.read` chứng minh user sở hữu mọi order.”** Không: object/tenant rights.
20. **“`client_id` luôn là user ID.”** Không: OAuth Client identity.
21. **“Token hết hạn trong cache vẫn hợp lệ vì cache chưa evict.”** Không: exp hard deadline.
22. **“Hash cache key tự xác minh token.”** Không: chỉ lookup identifier.
23. **“AS timeout là `active:false`.”** Không có bằng chứng token state.
24. **“AS caller secret sai nghĩa user token revoked.”** Không: caller authentication lỗi.
25. **“Mọi security exception đều có thể bắt bằng `@ControllerAdvice`.”** Filter chạy trước MVC.
26. **“Không cần assert `WWW-Authenticate` nếu đã assert 401.”** Thiếu Bearer semantics.
27. **“Một 401 bất kỳ chứng minh đúng introspector đã chạy.”** Không; có thể từ gateway/fallback.
28. **“Cần bật DEBUG log raw tokens để test nhanh.”** Không: credential leakage.
29. **“Test principal có ROLE_ADMIN chứng minh AS scope mapping đúng.”** Không khi dùng fake.
30. **“Bật DPoP/mTLS ở AS tự bảo vệ mọi RS.”** Không: RS phải verify per request.
31. **“Thay fake bean mà không kiểm calls vẫn là integration test.”** Có thể injection không có tác dụng.
32. **“Test CORS preflight PASS nghĩa token active.”** Không có token trong preflight.
33. **“Token revoke test PASS vì request sau revoke nhận 403.”** Có thể bị scope deny từ đầu.
34. **“Một pod đã chặn revoked token nghĩa mọi pods đều chặn.”** Không nếu caches local/replicas.
35. **“Test filters xanh nghĩa không cần test proxy/TLS/network.”** MockMvc không thay toàn môi trường ingress.

## 40. Câu hỏi tự kiểm tra, bài tập thiết kế và ghi nhớ

### 40.1. Câu hỏi tự kiểm tra

1. `DelegatingFilterProxy`, `FilterChainProxy` và `SecurityFilterChain` khác nhau thế nào?
2. Vì sao nhiều `SecurityFilterChain` không có nghĩa request đi qua mọi chain match?
3. Cấu hình `/api/**` đặt trước `/api/admin/**` có thể tạo lỗi gì?
4. `securityMatcher` khác `requestMatchers` trong `authorizeHttpRequests` ở đâu?
5. `anyRequest().denyAll()` của một chain có bảo vệ request nằm ngoài `securityMatcher` của nó không?
6. Vì sao nên có fallback chain deny-by-default cho routes chưa khai?
7. `BearerTokenAuthenticationFilter` làm gì và `OpaqueTokenIntrospector` làm gì?
8. RFC 7662 field nào bắt buộc trong introspection success response?
9. Vì sao `active:true` chưa đủ cho RS nếu audience/issuer không khớp?
10. Vì sao scope `orders.read` không chứng minh quyền trên order của user khác?
11. `SecurityContext` có thể bị rò giữa requests theo những anti-pattern nào?
12. `opaqueToken()` của Spring Security Test tạo loại bằng chứng gì?
13. Vì sao `opaqueToken()` POST không chứng minh RS thật đã gọi AS?
14. `jwt()` khác `opaqueToken()` như thế nào trong test OAuth?
15. `@WithMockUser(roles="ADMIN")` có thể che bug mapping scope thành role ra sao?
16. Tại sao phải gửi `Authorization: Bearer test-token` để kiểm token extraction?
17. Nếu fake introspector call count bằng zero sau Bearer request, điều gì có thể sai?
18. Vì sao test 401 phải kiểm thêm `WWW-Authenticate`?
19. Một 401 do gateway trả có chứng minh Spring Security filter đã chạy không?
20. Token active thiếu `orders.write` gọi POST khác token revoked gọi POST ra sao?
21. Test `permitAll` không Bearer và test `permitAll` kèm invalid Bearer có thể khác nhau thế nào?
22. Vì sao `web.ignoring()` khác `permitAll`?
23. `addFilters=false` ảnh hưởng test security như thế nào?
24. Khi dùng standalone MockMvc, cần thêm gì để test Spring Security?
25. AS HTTP 200 `{"active":false}` có được tạo principal không?
26. AS HTTP 401 vì RS caller secret sai có chứng minh token user expired không?
27. Nếu AS timeout, RS cần giữ ranh giới fail-closed bằng cách nào?
28. `@ControllerAdvice` có luôn bắt authentication exceptions trong filter không?
29. Opaque token bị revoke nhưng cache dương còn TTL tạo tình huống gì?
30. Vì sao cache introspection key theo `sub` có thể trộn token scopes/revocation state?
31. CORS preflight thường có Bearer token không và filter phải xử lý thế nào?
32. Tại sao HTTP 403 trên POST có thể do CSRF chứ không phải thiếu scope?
33. Khi test scope cho cookie-authenticated POST, vì sao phải đưa CSRF token thích hợp?
34. `@EnableMethodSecurity` và Spring proxy self-invocation có ý nghĩa gì cho object authorization?
35. Vì sao một `SecurityFilterChain` đúng trên MockMvc chưa chứng minh mTLS peer certificate/ingress thực?
36. DPoP proof và opaque access token introspection phải được kiểm ở những tầng nào?
37. Một test chỉ assert `status()!=200` có thể PASS giả như thế nào?
38. Test chạy song song dùng chung fake/cache có thể gây race gì?
39. Khi cấu hình AS–RS policy thay đổi, test nào chứng minh custom introspector đã được chain sử dụng?
40. Trong case study, đâu là hai lỗi dẫn đến admin API bị mở mà tests vẫn xanh?

### 40.2. Bài tập thiết kế bộ test filter chain hoàn chỉnh

Hệ thống giả định:

```text
Authorization Server:
  https://auth.test.example
  opaque access token + RFC 7662 introspection

Resource Server:
  Spring Boot 3.x / Spring Security 6.x, Java 17, Servlet MVC

Routes:
  GET  /api/orders/{orderId}        -> orders.read
  POST /api/orders/{orderId}        -> orders.write
  GET  /api/admin/users             -> admin.read
  GET  /api/public/ping             -> public within API chain
  GET  /health/live                 -> public fallback
  ANY  /internal/**                 -> denied by fallback

Resource policies:
  trusted issuer = https://auth.test.example
  audience = https://orders.test.example
  token exp must be valid
  tenant and order ownership enforced by business service

Infrastructure:
  OAuth opaque introspection
  optional bounded positive cache
  HTTPS ingress
  optional DPoP/mTLS sender-binding
```

**Yêu cầu nộp 12 thành phần:**

1. Vẽ **FilterChainProxy/chain-selection diagram**, đánh dấu generic và admin matchers, thứ tự `@Order` và fallback.
2. Viết **`SecurityFilterChain` configuration** bảo vệ routes và mặc định deny, không để admin matcher bị che.
3. Viết **test helper `opaqueToken()`** kiểm read/write/admin authority với principal giả, ghi rõ giới hạn.
4. Viết **fake `OpaqueTokenIntrospector`** chỉ chấp nhận synthetic tokens và kiểm call counts từ real Bearer HTTP requests.
5. Viết **MockMvc integration tests** cho missing token 401, invalid/revoked 401, valid read 200, wrong-scope 403, public 200, fallback denied.
6. Viết **AS HTTP stub tests** cho `active:true`, `active:false`, missing `active`, wrong issuer/audience, expiry và malformed JSON.
7. Viết **error contract tests** phân biệt invalid token, insufficient scope, AS caller credential lỗi, timeout và HTTP 429/5xx.
8. Test **CORS preflight** cùng actual GET/POST và **CSRF** theo quyết định Client dùng Bearer-only hay cookie/BFF.
9. Test **method/tenant/object authorization** bằng two-user/two-tenant fixtures, kiểm DB/service side effects không xảy ra.
10. Test **revocation/caching**: warm positive entry, revoke tại AS, validate TTL/invalidation và không stale-allow khi AS timeout.
11. Nếu hệ có DPoP/mTLS, test **proof/certificate per request** và chống downgrade; nếu không có, document rằng ngoài scope.
12. Lập **release checklist và incident runbook** cho nhầm filter chain, login 401 spike, AS outage và security test profiles.

### 40.3. Tiêu chí đánh giá bài thực hành

Một bộ test được coi là đạt khi:

- **Có bằng chứng `FilterChainProxy` chọn đúng chain** cho mọi loại URL, và fallback bảo vệ routes chưa khai.
- **Dùng Bearer header thật** trong ít nhất một integration test đi qua `BearerTokenAuthenticationFilter`.
- **Xác minh introspector được gọi** với synthetic token; không chỉ assert 401 do một filter khác.
- Test `opaqueToken()`/`jwt()`/`@WithMockUser` được gắn nhãn đúng là **mock authentication/authorization tests**, không gắn nhãn “AS HTTP introspection PASS”.
- **RFC 7662 `active:false`, invalid issuer/aud/exp** không tạo principal; `active:true` không tự cấp mọi quyền.
- Kiểm **401 Bearer challenge, 403 thiếu scope, tenant/object denial và AS verification unavailable** ở đúng tầng.
- **CORS/CSRF** được test phù hợp browser credential model; không coi CORS là API authorization.
- **Cache, revocation, DPoP/mTLS khi áp dụng** không bypass per-request security requirements.
- Không có test-only fake hoặc `permitAll` nới lỏng lọt vào cấu hình production.
- Logs/CI artifacts không lộ raw tokens, refresh tokens, Client secrets hoặc DPoP private keys.

**Ghi nhớ:** **Test filter chain trong Spring Security** phải chứng minh request HTTP được **`FilterChainProxy` chọn đúng `SecurityFilterChain`**, Bearer token được **`BearerTokenAuthenticationFilter` trích xuất**, `OpaqueTokenIntrospector` **xác minh qua nguồn tin cậy hoặc test fake đúng phạm vi**, và **request authorization, method/tenant/object policy** chạy trước khi cho phép business operation. **`opaqueToken()` và `@WithMockUser` chỉ hữu ích để test principal/authority đã giả lập; chúng không thay HTTP Bearer + introspection integration test.** Với nhiều chains, **first-match, `@Order`, `securityMatcher` và fallback deny-by-default** là những điểm cần negative tests. Phải phân biệt **401 invalid token, 403 insufficient scope, CORS/CSRF denial và AS dependency outage**, đồng thời bảo vệ **expiration/revocation cache TTL, issuer/audience, sender-binding và security context isolation**. **Một test suite thực sự bảo vệ hệ thống phải phát hiện request nào đi sai chain, bỏ filter, bypass validation hoặc chạy side effect dù token không hợp lệ — chứ không chỉ chứng minh Controller trả 200.**
