# SecurityContext trong Spring Security: từ opaque access token đến danh tính của request

**SecurityContext** là ngữ cảnh xác thực mà Spring Security sử dụng khi xử lý một yêu cầu. Trong ứng dụng **OAuth 2.0 Resource Server**, client gửi access token; Spring Security xác minh token rồi tạo `Authentication` và đặt nó vào `SecurityContext`. Controller, service và cơ chế authorization có thể đọc context để biết **chủ thể nào đã được xác thực** và những **authority** nào có hiệu lực trong lần xử lý đó.

Với **opaque access token**, Resource Server (RS) không tự giải mã token như JWT. Nó xác minh token bằng **OAuth 2.0 Token Introspection (RFC 7662)** tại Authorization Server (AS), hoặc một nguồn xác minh tin cậy tương đương. AS lưu/kiểm hiệu lực, thời hạn, scope, audience, revocation và grant state. Sau xác thực, Spring Security thường tạo `BearerTokenAuthentication` với principal kiểu `OAuth2AuthenticatedPrincipal`; `SecurityContext` giữ kết quả đó trong phạm vi xử lý phù hợp.

Bài thuộc chương **Spring Security** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, tập trung vào `SecurityContext` trong **Spring MVC/Servlet Resource Server**, đồng thời kết nối với introspection, scope, audience, expiration, revocation, caching, fail-closed và xử lý đa luồng. Các đoạn code là mẫu học tập dành cho **Spring Security hiện đại**; chỗ API phụ thuộc phiên bản được ghi chú. **WebFlux** có kiến trúc lưu context khác.

> **Nguyên tắc cốt lõi:** `SecurityContext` **không phải** access token, HTTP session, cache introspection hay bằng chứng rằng user được làm mọi thứ. Nó chỉ đáng tin khi `Authentication` được tạo bằng **quy trình xác thực đúng**, và RS vẫn phải kiểm **audience, scope, object/tenant authorization** cùng token binding nếu áp dụng.

## 1. Bức tranh tổng thể: request được xử lý như thế nào?

Một OAuth client gọi Orders API:

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_demo_T1
Accept: application/json
```

Luồng logic:

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant F as Spring Security Filter Chain
    participant I as OpaqueTokenIntrospector
    participant AS as Authorization Server
    participant H as SecurityContextHolder
    participant A as Controller / Service
    C->>F: HTTP request + Bearer opaque T1
    F->>I: introspect(T1)
    I->>AS: POST /introspect (RS authenticated)
    AS-->>I: active=true, scope, aud, sub, exp
    I-->>F: OAuth2AuthenticatedPrincipal
    F->>H: Set SecurityContext(Authentication)
    F->>A: Tiếp tục authorization và xử lý request
    A->>H: Lấy principal / GrantedAuthority
    A->>A: Kiểm quyền đối với order 42
    A-->>C: Dữ liệu được phép hoặc lỗi
    Note over F,H: Context được dọn cuối lifecycle request
```

**Lưu ý:** đoạn trên chỉ diễn tả luồng thành công. Token không hợp lệ, hết hạn, đã bị thu hồi hoặc introspection lỗi sẽ **không** được chuyển thành principal hợp lệ theo cùng luồng.

## 2. Phân biệt SecurityContext, Authentication, Principal và GrantedAuthority

| Thành phần | Ý nghĩa | Với opaque token |
| --- | --- | --- |
| **`SecurityContext`** | Vỏ chứa đối tượng `Authentication` trong ngữ cảnh hiện tại | Được gắn vào holder sau xác thực thành công |
| **`SecurityContextHolder`** | Cách Spring Security truy cập ngữ cảnh theo chiến lược lưu trữ | Mặc định dựa trên `ThreadLocal` trong Servlet |
| **`Authentication`** | Trạng thái xác thực, principal, credential, authorities | Thường là `BearerTokenAuthentication` |
| **`Principal`** | Danh tính người dùng/client đã được xác thực | Thường là `OAuth2AuthenticatedPrincipal` |
| **`GrantedAuthority`** | Quyền tổng quát được dùng khi authorization | Scope thường thành `SCOPE_orders.read` |
| **`SecurityContextRepository`** | Cơ chế load/save context theo policy | Quan trọng với session persistence, không đồng nghĩa token cache |
| **`OpaqueTokenIntrospector`** | Kiểm token qua AS hoặc nguồn tin cậy | Trả principal khi token được chấp nhận |

`Authentication` có các thuộc tính quan trọng:

- `getPrincipal()`: chủ thể được xác thực; **không luôn là end user**.
- `getName()`: tên principal theo cách ánh xạ của authentication provider, thường từ `sub` khi có.
- `getAuthorities()`: những `GrantedAuthority` đã được ánh xạ từ metadata/policy.
- `getCredentials()`: credential liên quan, **có thể chứa bearer token raw**; không log/serialize.
- `isAuthenticated()`: cờ xác thực của object, **không tự thay audience/scope/ownership checks**.
- `getDetails()`: thông tin phụ thuộc provider; IP hay User-Agent không tự trở thành quyền truy cập.

**Không được dùng** `Authentication.getName()` làm danh tính user nếu token chỉ dành cho **Client Credentials grant**. Trong trường hợp đó, principal có thể biểu diễn **service/client**, không phải một người dùng đã đồng ý quyền.

## 3. Cách đọc SecurityContextHolder trong Spring MVC

```java
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;

SecurityContext securityContext = SecurityContextHolder.getContext();
Authentication authentication = securityContext.getAuthentication();

if (authentication != null) {
    String principalName = authentication.getName();
    // Không trả authentication.getCredentials() ra HTTP/log.
    // Không tự kết luận caller có quyền đọc mọi đơn hàng.
}
```

Trong request đã qua Spring Security, **đọc context** là thao tác bình thường. Tuy nhiên, kiểm `authentication != null` **không đủ để xác định request đã có user hợp lệ**: Spring Security có thể dùng `AnonymousAuthenticationToken` cho request chưa đăng nhập.

**Cách khuyến nghị** là sử dụng:

- `authorizeHttpRequests(...).authenticated()` khi route yêu cầu xác thực;
- `hasAuthority("SCOPE_orders.read")` khi route yêu cầu authority;
- method security và domain authorization cho từng object;
- injection `Authentication` hoặc `@AuthenticationPrincipal` ở controller khi cần principal.

Đừng tự thay framework authorization bằng phép kiểm null hoặc so sánh tên string.

## 4. Spring Security tạo SecurityContext từ opaque token

Trên Servlet stack, các thành phần liên quan thường gồm `FilterChainProxy`, `SecurityContextHolderFilter`, `BearerTokenAuthenticationFilter`, `AuthenticationManager`, `OpaqueTokenAuthenticationProvider` và `OpaqueTokenIntrospector`.

```mermaid
flowchart TD
    R["HTTP request"] --> F["SecurityFilterChain"]
    F --> H["SecurityContextHolderFilter\nload context theo policy"]
    H --> B["BearerTokenAuthenticationFilter\ntrích Bearer token"]
    B --> M["AuthenticationManager"]
    M --> P["OpaqueTokenAuthenticationProvider"]
    P --> I["OpaqueTokenIntrospector"]
    I --> A["AS introspection"]
    A --> D{"Token được công nhận?"}
    D -- "Không" --> X["Authentication failure / từ chối"]
    D -- "Có" --> T["BearerTokenAuthentication\nOAuth2AuthenticatedPrincipal"]
    T --> S["SecurityContextHolder"]
    S --> Z["AuthorizationFilter / method security"]
    Z --> Q{"Đủ quyền?"}
    Q -- "Không" --> E["403 / deny"]
    Q -- "Có" --> C["Controller + Service"]
    C --> END["Kết thúc request / clear context"]
```

Sơ đồ là **mô hình khái niệm**, không phải thứ tự chính xác của mọi filter hoặc mọi phiên bản. Các filter CSRF, CORS, anonymous, exception translation và tích hợp async có thể hiện diện tùy cấu hình.

**Không cần tự viết một filter lấy `Authorization: Bearer` rồi gán user ID**: hỗ trợ opaque Resource Server sẵn có đã đảm nhận luồng xác thực token. Một filter tự tạo `Authentication` từ header chưa được kiểm chứng có thể làm mất toàn bộ ý nghĩa của SecurityContext.

## 5. Introspection metadata chuyển thành principal và authorities ra sao?

Giả sử AS trả JSON theo RFC 7662:

```json
{
  "active": true,
  "client_id": "sales-portal",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders.read orders.write",
  "exp": 1999999999
}
```

Với cấu hình opaque token mặc định, Spring Security tạo principal từ metadata và ánh xạ scope thành authorities:

```text
SecurityContext
  Authentication = BearerTokenAuthentication
    principal = OAuth2AuthenticatedPrincipal
      sub       = user-123
      client_id = sales-portal
      aud       = orders-api
      scope     = orders.read orders.write
    authorities:
      SCOPE_orders.read
      SCOPE_orders.write
    credentials:
      bearer credential (CẦN BẢO VỆ)
```

**`active` là field bắt buộc của introspection response theo RFC 7662**. Các field như `aud`, `scope`, `sub`, `exp` là **tùy chọn theo chuẩn**, dù RS có thể yêu cầu chúng theo hợp đồng AS–RS. Nếu metadata thiếu một trường RS cần để quyết định quyền, phải **từ chối hoặc lấy từ nguồn được ủy quyền khác**, không tự suy đủ quyền từ `active:true`.

`scope` phân biệt hoa/thường và các scope được ngăn cách bằng dấu cách. `SCOPE_orders.read` **khác** `SCOPE_Orders.Read` và `SCOPE_orders.read.all`. Đừng tự thiết kế phép matching bằng substring.

### So với SecurityContext khi Resource Server dùng JWT

Cả JWT và opaque token đều có thể tạo một `SecurityContext` chứa `Authentication` mà controller/method security sử dụng. **Khác biệt nằm ở con đường xác minh**: cấu hình `oauth2ResourceServer().jwt()` thường dùng `JwtDecoder` để xác minh chữ ký, issuer, thời hạn và các điều kiện token cần thiết, rồi tạo `JwtAuthenticationToken`; cấu hình `opaqueToken()` dùng `OpaqueTokenIntrospector` và thường tạo `BearerTokenAuthentication`. Vì vậy, **không ép cast principal/JWT claim kiểu của JWT khi đang dùng opaque**, cũng không suy `JwtDecoder` có thể kiểm một opaque token bất kỳ. JWT kiểm cục bộ cũng không tự nhận biết việc AS thu hồi sớm nếu không có cơ chế trạng thái bổ sung.

## 6. Cấu hình Spring Boot Resource Server sử dụng introspection

Ví dụ dependency Maven:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
```

Ví dụ `application.yml`:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-api-introspection
          client-secret: REPLACE_WITH_SECRET_MANAGER_INJECTION
```

**Không commit secret thật** vào file cấu hình. `client-id` và `client-secret` trong cấu hình này là credential **RS dùng để gọi AS introspection**, không nhất thiết là `client_id` của ứng dụng gửi Bearer token.

| Định danh | Ví dụ | Vai trò |
| --- | --- | --- |
| OAuth client xin token | `sales-portal` | Ứng dụng được AS cấp token |
| Introspection client | `orders-api-introspection` | RS được AS cho phép hỏi trạng thái token |
| Resource Server audience | `orders-api` | Đích mà access token được cấp cho |
| Subject | `user-123` | Chủ thể được AS thể hiện trong token, nếu có |

AS phải xác thực/phân quyền introspection caller, dùng TLS, timeout phù hợp và không log raw token trong form body. Khi không tự khai báo bean `OpaqueTokenIntrospector`, Spring Boot có thể tự cấu hình introspector từ các property tương ứng.

## 7. SecurityFilterChain tối thiểu có kiểm soát scope và stateless

Ví dụ bảo vệ **toàn bộ** ứng dụng, chỉ public health endpoint đã định nghĩa:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http
            // Chỉ phù hợp nếu API KHÔNG xác thực bằng cookie trình duyệt.
            .csrf(csrf -> csrf.disable())
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health/liveness").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(Customizer.withDefaults())
            );
        return http.build();
    }
}
```

**Điểm cần hiểu:**

1. `oauth2ResourceServer().opaqueToken()` kích hoạt luồng xử lý opaque Bearer token, không phải JWT decoder.
2. `SessionCreationPolicy.STATELESS` không có nghĩa SecurityContext biến mất ngay khi handler chạy; nó vẫn tồn tại **trong request**, nhưng không được dùng làm session login lâu dài.
3. `csrf.disable()` chỉ phù hợp cho API không dựa vào **cookie/session authentication**. Với BFF/cookie-authenticated endpoints phải có CSRF protection phù hợp.
4. `anyRequest().denyAll()` khiến route mới không tự thành public.
5. `hasAuthority("SCOPE_orders.read")` đúng với scope mapping mặc định; `hasRole("orders.read")` dùng semantics khác (thường prefix `ROLE_`).
6. Ví dụ **chưa tự bảo đảm kiểm audience** hoặc object ownership. Chúng là các bước phải bổ sung.

Không copy cấu hình vào production mà không kiểm các phiên bản dependency, TLS, CORS, route policy, Actuator exposure và nhiều `SecurityFilterChain` nếu ứng dụng có những đường xác thực khác nhau.

## 8. Đọc Authentication trong controller, tránh làm lộ token

Spring MVC hỗ trợ injection `Authentication` vào handler:

```java
import java.util.Map;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CurrentSessionController {

    @GetMapping("/api/whoami")
    Map<String, Object> whoAmI(Authentication authentication) {
        boolean canRead = authentication.getAuthorities().stream()
            .anyMatch(a -> "SCOPE_orders.read".equals(a.getAuthority()));
        return Map.of("authenticated", true, "canReadOrders", canRead);
    }
}
```

Với opaque token mặc định, có thể sử dụng `BearerTokenAuthentication`:

```java
import java.util.Map;
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class TokenSubjectController {

    @GetMapping("/api/token-subject")
    Map<String, Object> subject(BearerTokenAuthentication authentication) {
        Object sub = authentication.getTokenAttributes().get("sub");
        return Map.of("hasUserSubject", sub instanceof String);
    }
}
```

**Không return** `Authentication`, `getTokenAttributes()` toàn bộ hoặc `getCredentials()` để debug. Kết quả có thể chứa raw token hoặc thông tin user/client/tenant cần được hạn chế.

## 9. `@AuthenticationPrincipal` và user identity

Thay vì truy cập holder tĩnh, có thể lấy principal được framework cung cấp:

```java
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class MyProfileController {

    @GetMapping("/api/profile")
    String profile(@AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {
        Object rawSub = principal.getAttribute("sub");
        if (!(rawSub instanceof String sub) || sub.isBlank()) {
            throw new AccessDeniedException("End-user identity required");
        }
        // Lấy profile từ service bằng danh tính đã xác minh, không dùng header.
        return "Profile is available";
    }
}
```

**Các phân biệt quan trọng:**

- `@AuthenticationPrincipal` là principal từ `Authentication` trong `SecurityContext`, **không phải field bất kỳ client gửi**.
- `getName()` thường dựa trên `sub` nếu AS trả, nhưng không được mặc định là email hay username ổn định toàn hệ thống.
- Với **Client Credentials**, không tự suy rằng principal là end user; policy cần dùng identity/authority của client.
- Với token exchange hoặc delegation, subject/actor có thể khác; AS–RS phải định nghĩa rõ mapping và quyền theo hợp đồng.
- Nếu endpoint cần user identity mà token không mang bằng chứng tương ứng, **từ chối** thay vì tự đặt `anonymous-user` rồi cho truy cập.

## 10. Scope mapping và method security

Từ response:

```json
{"active": true, "scope": "orders.read orders.write", "aud": "orders-api"}
```

Spring Security opaque token mặc định ánh xạ:

```text
orders.read  -> GrantedAuthority("SCOPE_orders.read")
orders.write -> GrantedAuthority("SCOPE_orders.write")
```

`authorizeHttpRequests` kiểm quyền theo URL/method. Khi muốn kiểm sâu hơn tại service, bật method security:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {
}
```

Rồi dùng `@PreAuthorize` trong Spring-managed service:

```java
import java.util.UUID;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
class OrderService {

    @PreAuthorize("hasAuthority('SCOPE_orders.read') and "
                + "@orderAuthorization.canRead(authentication, #orderId)")
    OrderDto getOrder(UUID orderId) {
        return findAuthorizedOrder(orderId);
    }
}
```

`OrderDto`, `findAuthorizedOrder` và bean `orderAuthorization` là **domain placeholders** phải được triển khai. `canRead` cần kiểm user/tenant/ownership dựa trên **principal đã xác minh** và dữ liệu server-side. Không suy quyền sở hữu order từ `scope` đơn lẻ.

Chú ý Spring AOP: gọi method có `@PreAuthorize` **từ một method khác trong cùng bean** (self-invocation) có thể không đi qua security proxy. Khi dùng SpEL `#orderId`, cần bảo đảm tên tham số được Spring Security tìm thấy (ví dụ biên dịch có thông tin tham số thích hợp), hoặc khai báo tên bằng annotation được hỗ trợ. Phải thiết kế service boundary và kiểm integration thực tế.

## 11. Audience không tự trở thành authority

Một token có thể:

```json
{
  "active": true,
  "scope": "orders.read",
  "aud": "billing-api"
}
```

`orders-api` **không được chấp nhận** token chỉ vì scope trùng một tên operation. Audience xác định **Resource Server đích**; scope xác định **quyền thao tác được cấp**.

`OpaqueTokenIntrospector` mặc định xác minh token theo contract của AS. **Không mặc định rằng Resource Server đã tự kiểm audience phù hợp ứng dụng của bạn** khi chỉ bật `opaqueToken()`. Nếu RS cần audience, hãy thêm validation ở introspector/authorization layer với **expected audience từ cấu hình server**.

Một decorator minh họa:

```java
import java.util.Collection;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

final class AudienceCheckingIntrospector implements OpaqueTokenIntrospector {
    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;

    AudienceCheckingIntrospector(OpaqueTokenIntrospector delegate,
                                 String expectedAudience) {
        this.delegate = delegate;
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);
        Object aud = principal.getAttribute("aud");
        boolean matches = expectedAudience.equals(aud)
            || (aud instanceof Collection<?> c && c.contains(expectedAudience));

        if (!matches) {
            throw new BadOpaqueTokenException("Wrong token audience");
        }
        return principal;
    }
}
```

Đưa decorator vào `oauth2ResourceServer().opaqueToken().introspector(...)` hoặc khai báo bean theo cấu hình thực tế, **không để bean tự wrap chính nó gây vòng phụ thuộc**. Ví dụ xử lý `aud` string/collection theo profile; production cần kiểm issuer, kiểu dữ liệu, nhiều AS, client/grant state và error mapping.

**Không lấy `expectedAudience` từ header `X-Audience`, `Host` không được chuẩn hóa hoặc tham số do client tự khai**. Nếu AS timeout, không biến lỗi dependency thành `BadOpaqueTokenException` chỉ để nhận 401; như vậy đánh mất khả năng phân biệt token bị từ chối với dịch vụ xác minh không khả dụng.

## 12. Vòng đời của SecurityContext trong một request Servlet

`SecurityContextHolder` mặc định dùng `ThreadLocal` trên Servlet stack. Framework gắn context cho thread xử lý request và dọn nó ở cuối lifecycle khi dùng filter chain đúng.

```text
Request #1
  Authorization: Bearer T_READ
  -> xác thực T_READ
  -> SecurityContext(Authentication có SCOPE_orders.read)
  -> Controller / service
  -> clear context

Request #2
  không có Authorization
  -> KHÔNG tự có lại Authentication của Request #1
  -> protected endpoint phải từ chối
```

Đây là lý do không nên đưa `SecurityContext` vào singleton field hay `static` variable, cũng không dựa vào một `ThreadLocal` tự tạo không được dọn trong thread pool.

| Cơ chế | Vai trò | Cảnh báo |
| --- | --- | --- |
| `SecurityContextHolder` | Context của quá trình xử lý hiện tại | Không phải cache token cross-request |
| `SecurityContextRepository` | Load/save context theo policy | Có thể liên quan session-based authentication |
| HTTP session | Trạng thái web có thể tồn tại giữa requests | Không mặc nhiên mong muốn trong stateless Bearer API |
| Introspection cache | Cache hiệu lực/metadata token theo TTL | Khác context; phải xét revocation |
| AS token/grant store | Nguồn trạng thái token có thẩm quyền | Không do `SecurityContext` thay thế |

**Spring Security 6+** đưa `SecurityContextHolderFilter` và mô hình explicit save vào luồng persistence hiện đại. Nếu muốn **lưu context qua request** trong ứng dụng session-based, phải thiết kế `SecurityContextRepository`/save theo đúng phiên bản. Trong Resource Server stateless, **không biến Authentication của bearer token thành session login** để né introspection.

## 13. Authentication anonymous và lỗi kiểm `!= null`

Spring Security có cơ chế **anonymous authentication** cho request chưa được xác thực; vì thế:

```java
// KHÔNG dùng làm điều kiện bảo mật:
boolean seemsLoggedIn =
    SecurityContextHolder.getContext().getAuthentication() != null;
```

Một anonymous principal có thể khiến phép kiểm trên đúng dù token chưa được xác minh. Dùng `authenticated()` và `hasAuthority(...)` qua Spring Security authorization thay vì tự suy “login”.

| Request | Authentication/context có thể thấy | Policy an toàn |
| --- | --- | --- |
| Có Bearer hợp lệ | BearerTokenAuthentication | Kiểm aud/scope/object |
| Không có credential | Null hoặc anonymous tùy filter chain | Deny trên protected route |
| Token đã revoked | Không xác thực bearer thành công | 401 |
| Token active nhưng thiếu scope | Auth có thể hợp lệ, quyền thiếu | 403 |
| Public route `permitAll` | Không cần principal | Không cho truy cập private data chỉ vì handler chạy |

Không dùng `principalName == "anonymousUser"` như một quy tắc security tùy tiện; tên principal và cách áp dụng anonymous có thể phụ thuộc config.

## 14. ThreadLocal, @Async và context propagation

Khi rời request thread, `SecurityContextHolder` mặc định **không tự đi theo mọi thread mới**. Cách xử lý:

| Bối cảnh | Điều xảy ra | Thiết kế |
| --- | --- | --- |
| Cùng request thread | Context thường sẵn có | Đọc qua holder/injection |
| `new Thread` | Context thường không có | Không tự giả định principal |
| `Executor`/thread pool | Context không được truyền an toàn theo mặc định | Propagate có kiểm soát khi thật sự cần |
| `@Async` | Tùy TaskExecutor và tích hợp | Kiểm cấu hình và vòng đời |
| Worker/job chạy muộn | Context của request cũ đã lạc hậu | Dùng service identity/delegation riêng |

Spring Security có wrapper `DelegatingSecurityContextExecutor`:

```java
import java.util.concurrent.Executor;
import org.springframework.security.concurrent.DelegatingSecurityContextExecutor;

// executor là thread-pool do ứng dụng quản lý lifecycle.
Executor secureExecutor = new DelegatingSecurityContextExecutor(executor);

secureExecutor.execute(() -> {
    // Chỉ dùng SecurityContext tại đây nếu task được phép
    // thừa hưởng ngữ cảnh khi submit.
    performShortScopedTask();
});
```

`executor` và `performShortScopedTask()` là placeholders. **Không truyền bearer token, context hoặc quyền user vào hàng đợi lâu dài** chỉ để tiện gọi service sau vài giờ. Khi job chạy trễ, grant/token có thể đã bị thu hồi; hãy xác thực service/job principal và kiểm authorization theo chính sách tại thời điểm xử lý.

**Không đặt `SecurityContextHolder.MODE_GLOBAL` trong web server** để “sửa mất authentication giữa threads”: nguy cơ chia sẻ danh tính giữa request. `MODE_INHERITABLETHREADLOCAL` cũng có rủi ro với pooled threads; ưu tiên các cơ chế propagation có cleanup rõ ràng.

## 15. Tạo SecurityContext thủ công: trường hợp đặc biệt

Trong integration với custom authentication đáng tin, có thể cần tạo context mới:

```java
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;

void inVerifiedContext(Authentication verified, Runnable action) {
    // 'verified' phải là Authentication đã xác minh thực sự.
    SecurityContext previous = SecurityContextHolder.getContext();
    SecurityContext current = SecurityContextHolder.createEmptyContext();
    current.setAuthentication(verified);
    try {
        SecurityContextHolder.setContext(current);
        action.run();
    } finally {
        SecurityContextHolder.setContext(previous);
    }
}
```

Ví dụ trên dành cho **phạm vi xử lý đồng bộ có kiểm soát**, không phải mẫu thay filter chain/session management production. Chú ý snapshot/context reference nếu chạy đồng thời. **Không làm kiểu sau**:

```java
// SAI: header Internet không chứng minh được identity hay role.
String requestedUser = request.getHeader("X-User-ID");
Authentication auth = createAdminAuthentication(requestedUser);
SecurityContextHolder.getContext().setAuthentication(auth);
```

Nếu đi qua trusted gateway có identity assertion nội bộ, phải bảo vệ mTLS/kênh truyền, xóa header giả do client gửi và có chính sách phân quyền rõ; chỉ khi đó mới được tạo Authentication theo hợp đồng.

## 16. Revocation và introspection cache khác SecurityContext thế nào?

Giả sử AS công nhận T1 lúc 10:00, rồi thu hồi lúc 10:05:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Spring Resource Server
    participant Cache as Introspection cache
    participant AS as Authorization Server
    C->>RS: Request #1 Bearer T1
    RS->>AS: Introspect T1
    AS-->>RS: active=true
    RS->>RS: SecurityContext cho Request #1
    RS-->>C: Response #1
    Note over RS: Context #1 được clear
    AS->>AS: Revoke T1 (commit)
    C->>RS: Request #2 Bearer T1
    RS->>Cache: Kiểm result còn TTL?
    alt Cache cũ còn hạn theo policy
        Cache-->>RS: active=true từ trước revoke
    else Hết TTL / bị invalidated
        RS->>AS: Introspect lại
        AS-->>RS: active=false
        RS-->>C: 401 invalid_token
    end
```

**SecurityContext của request #1 không phải nguyên nhân chính của staleness ở request #2** khi framework cleanup đúng. Độ trễ chủ yếu đến từ **introspection cache**, AS grant-state cache, replica lag hoặc invalidation chậm.

Introspection cache nên có khóa theo **issuer/AS, fingerprint của token và ngữ cảnh RS/caller**, TTL không quá hạn token và tương thích **SLO thu hồi**. Không cache cả `SecurityContext` theo `sub` rồi reuse cho token khác; cùng user có thể có token khác **scope/aud/exp/binding**.

## 17. AS unavailable: fail-closed mà không đánh tráo trạng thái

| Kết quả introspection | Ý nghĩa | Kết quả ở RS |
| --- | --- | --- |
| HTTP 200 với `active:true` và metadata đủ | Token được AS công nhận cho caller tại thời điểm kiểm tra | Có thể tạo Authentication, tiếp tục authorization |
| HTTP 200 với `active:false` | Token không được công nhận | Không xác thực; thường 401 |
| AS timeout, lỗi TLS, storage lỗi | **Không biết chắc hiệu lực token** | Không cấp quyền, lỗi dependency có thể 503 |
| Metadata thiếu audience mà RS cần | Chưa có bằng chứng đúng đích | Từ chối token |
| Cache tích cực đã hết TTL | Bằng chứng cũ hết hiệu lực theo policy | Không kéo dài TTL chỉ vì outage |

**Không tự tạo `Authentication` “cho qua tạm” khi introspection timeout**; `SecurityContext` được lập như vậy chỉ che giấu lỗi xác thực. Đồng thời, không lưu lỗi mạng thành negative introspection result `active:false` rồi gây từ chối kéo dài. Phải phân biệt **invalid credential** với **verification unavailable** trong logging, metrics và HTTP mapping.

Khi cache response còn TTL theo policy cho phép sử dụng lúc AS outage, phải tính revocation latency và đảm bảo audience/scope/permission vẫn được kiểm. Tính availability không được dựa vào fail-open.

## 18. Sender-constrained token: SecurityContext không thay DPoP/mTLS proof

Spring Security có hỗ trợ opaque **Bearer** token; `SecurityContext` chứa `BearerTokenAuthentication` sau introspection không tự chứng minh client đã thực hiện **proof of possession**.

Với token DPoP-bound (RFC 9449), AS có thể trả `cnf.jkt`. RS còn cần kiểm:

- DPoP proof JWT được ký bằng private key tương ứng;
- `htm`/`htu` khớp method/URI, `iat` đủ mới, `jti` chống replay và nonce khi yêu cầu;
- `ath` khớp access token được trình;
- public JWK thumbprint của proof khớp `cnf.jkt` từ AS.

Với mTLS certificate-bound token (RFC 8705), RS phải lấy **certificate thực sự đã được TLS stack/trusted ingress xác minh**, so `cnf["x5t#S256"]` và không tin header certificate do Internet tự khai.

**Không tự hạ cấp DPoP/mTLS-bound token thành Bearer** khi thiếu proof hoặc certificate. Cần tích hợp authentication/validation layer phù hợp profile đang dùng, trước khi coi Authentication là hoàn chỉnh và cho xử lý nghiệp vụ.

## 19. HTTP 401/403 và bảo vệ metadata trong thông báo lỗi

| Tình huống | Response thường gặp | Ghi chú |
| --- | --- | --- |
| Không có token khi route yêu cầu auth | `401 Unauthorized` | Challenge phù hợp |
| Opaque token bị thu hồi/hết hạn | `401 invalid_token` | Không tiết lộ lý do nội bộ |
| Token đúng nhưng scope thiếu | `403 insufficient_scope` | Authenticated nhưng không đủ quyền |
| Token active nhưng audience sai | Từ chối, thường `401 invalid_token` | Validation bổ sung theo RS contract |
| Token scope đủ nhưng object không thuộc caller | `403` hoặc `404` theo chính sách | Object-level authorization |
| AS introspection unavailable, không cache hợp lệ | Không cấp quyền; có thể `503` | Cần cấu hình/kiểm HTTP exception mapping |
| Token DPoP nhưng thiếu proof | Từ chối theo token-type/DPoP policy | Không chuyển sang Bearer |

Ví dụ:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.write"
```

**Đừng đưa `sub`, `client_id`, token raw, `Authentication.getCredentials()` hoặc toàn bộ `SecurityContext` vào public error body và log**. Dùng correlation ID, route template, error category, latency và controlled security audit. Mã HTTP cụ thể phụ thuộc exception handler và phiên bản framework; không giả định mọi AS timeout mặc định thành 503 nếu chưa kiểm thử.

## 20. MockMvc: kiểm authorization với context giả lập

`spring-security-test` cung cấp `opaqueToken()` `RequestPostProcessor` tạo `BearerTokenAuthentication` trong MockMvc mà không cần AS thật.

```xml
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
```

Ví dụ (controller và order test fixture phải tồn tại trong ứng dụng):

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderEndpointSecurityTest {
    @Autowired MockMvc mvc;

    @Test
    void permitsReadScope() throws Exception {
        mvc.perform(get("/api/orders/42")
                .with(opaqueToken().authorities(
                    new SimpleGrantedAuthority("SCOPE_orders.read"))))
            .andExpect(status().isOk());
    }

    @Test
    void rejectsMissingReadScope() throws Exception {
        mvc.perform(get("/api/orders/42")
                .with(opaqueToken().authorities(
                    new SimpleGrantedAuthority("SCOPE_unrelated"))))
            .andExpect(status().isForbidden());
    }
}
```

**Ranh giới của test:** `with(opaqueToken())` **không gọi introspection endpoint**, không chứng minh token raw, audience, expiry, revocation hoặc DPoP/mTLS proof thật. Nó phù hợp để kiểm **controller authorization / method security khi Authentication đã được giả lập**.

Khi controller trả 404 do order fixture thiếu, `isOk()` cần điều chỉnh test data đúng, không nên tắt quyền để “cho test pass”. Khi kiểm AS/token integration, dùng **mock/stub introspection server** và Bearer HTTP request thật qua Spring Security filter chain.

## 21. Integration tests và negative tests cần có

| Kiểm thử | Kỳ vọng |
| --- | --- |
| Bearer T1 active, audience đúng, scope read | Tạo `BearerTokenAuthentication`, cho endpoint read nếu object hợp lệ |
| Token trả `active:false` | Không cho request vào protected handler, 401 |
| Token active nhưng audience khác | Từ chối, dù scope trùng |
| Token active nhưng thiếu scope | 403, không coi là lỗi AS |
| Scope có chữ hoa khác `orders.read` | Không match chính xác |
| Same user nhưng order khác tenant | Từ chối tại service/query |
| Client Credentials token gọi API yêu cầu end-user | Không giả `sub` của user |
| Không gửi Authorization ở request tiếp theo | Không kế thừa SecurityContext từ request trước |
| `permitAll` request không có token | Không thể đọc dữ liệu riêng tư chỉ nhờ route public |
| Custom filter tin `X-User-ID` | Security test phát hiện và loại bỏ bypass |
| AS timeout nhưng không cache hợp lệ | Không tạo Authentication cho phép truy cập |
| AS trả 200 nhưng `active:false` | Không hiểu nhầm HTTP 200 thành valid token |
| Introspection client secret bị sai | Không fail-open hoặc log secret |
| RS introspection cache hết hạn sau revoke | Yêu cầu xác minh mới, token bị chặn |
| Cache dùng user ID thay vì token fingerprint | Test phát hiện nhầm authority/audience giữa T1 và T2 |
| Spring Security test `opaqueToken()` | Xác nhận chỉ cover mock context, không chứng minh AS behavior |
| Thread pool bị reuse giữa user A và B | Không rò context/authority |
| `@Async` không có propagation | Không tự tin anonymous/null như user A |
| Context chạy background quá lâu sau revoke | Có reauthorization/service identity theo policy |
| Token DPoP thiếu proof khi AS yêu cầu | Từ chối; không downgrade Bearer |
| Token mTLS không có cert được xác minh | Từ chối sender constraint |
| Log/trace serialize Authentication | Không có bearer token, client secret, subject metadata trái policy |

Tách **unit test** mapping/authorization, **MockMvc test** bảo vệ request và **integration test** mô phỏng AS introspection, proxy, cache và revocation. Không dùng token/secret production trong kiểm thử và không chạy thử trực tiếp trên hệ thống ngoài phạm vi cho phép.

## 22. Tình huống xuyên suốt: một user, nhiều token và context khác nhau

AS đã cấp:

```text
T_ORDERS:
  sub=user-123, aud=orders-api, scope=orders.read, active=true

T_BILLING:
  sub=user-123, aud=billing-api, scope=billing.read, active=true
```

| Bước | Request | Kỳ vọng |
| --- | --- | --- |
| 1 | GET `/api/orders/42` với T_ORDERS | AS xác nhận, context có `SCOPE_orders.read` |
| 2 | Order 42 thuộc user-123 | Service kiểm ownership, cho phép |
| 3 | GET order 99 thuộc user-999 với T_ORDERS | Scope vẫn đủ, nhưng **object-level authorization** từ chối |
| 4 | GET Orders với T_BILLING | Audience sai; RS từ chối token |
| 5 | Request Orders không Bearer token | Không thừa hưởng Authentication của bước 1 |
| 6 | AS revoke T_ORDERS | Request mới bị từ chối khi RS nhận revoke theo cache SLO |
| 7 | Background job xử lý order sau nhiều giờ | Không lấy context user cũ làm quyền vĩnh viễn |

**Mấu chốt:** `SecurityContext` biểu diễn **kết quả xác thực của lần xử lý hiện tại**, không phải “đã đăng nhập vĩnh viễn”. Hai token có cùng `sub` vẫn có **audience, scope, expiry và binding** khác nhau.

## 23. Checklist triển khai SecurityContext cho opaque token

- Dùng đúng stack **Spring MVC/Servlet** hoặc **WebFlux/Reactor**; không trộn chiến lược lưu context.
- Cấu hình Resource Server `oauth2ResourceServer().opaqueToken()` và AS introspection endpoint tin cậy.
- Credential introspection là danh tính **RS**, được giữ trong secret manager/TLS và không log.
- Không tạo `Authentication` từ header `X-User-ID`, `X-Role`, `X-Client-ID` do caller tự khai.
- Hiểu `SecurityContext → Authentication → Principal/GrantedAuthority`, và `BearerTokenAuthentication` mặc định.
- Kiểm token `active`, audience, scope theo hợp đồng; không chỉ dựa trên HTTP status 200 của introspection.
- Scope được map `SCOPE_` chính xác; không nhầm `hasRole` với `hasAuthority`.
- Xử lý Client Credentials khác end-user delegation; không tự giả định `sub` luôn là user.
- Kiểm object/tenant authorization tại service/database; dùng method security khi phù hợp.
- API Bearer stateless không lưu context sang HTTP session chỉ để tránh introspection.
- Context được dọn theo request; async/thread-pool phải propagate có kiểm soát hoặc dùng service identity.
- Không cache `SecurityContext` theo user; introspection cache theo issuer/token/caller với TTL và SLO revoke.
- Khi AS unavailable, **fail closed** và phân biệt dependency error với invalid token.
- Nếu sender-constrained, kiểm DPoP/mTLS proof **trên request hiện tại**, không dựa riêng vào `cnf`.
- Không log raw `Authentication`, `getCredentials()`, raw access/refresh token hay metadata nhạy cảm.
- Có MockMvc tests cho context giả lập và integration tests thật cho AS/revoke/cache/audience.

### Câu hỏi tự kiểm tra

1. `SecurityContext` khác gì với access token, HTTP session và introspection cache?
2. Trong opaque Resource Server, thành phần nào gọi AS và đối tượng `Authentication` mặc định thường là loại gì?
3. `SecurityContextHolder` lưu context như thế nào trong Spring MVC/Servlet mặc định?
4. Vì sao `authentication != null` không đủ xác định user đã đăng nhập?
5. `scope=orders.read` thường được map thành authority gì? `hasRole` có tương đương `hasAuthority` không?
6. Vì sao token có `active:true` và đúng scope nhưng sai audience vẫn cần bị từ chối?
7. `@AuthenticationPrincipal` lấy principal từ đâu? Nếu token Client Credentials thì có luôn user end-user không?
8. Vì sao không thể chỉ kiểm scope để bảo đảm user-123 được xem order của user-999?
9. Trong API stateless, request sau có dùng lại context của request trước không?
10. Cần xử lý gì khi chạy `@Async` hoặc `Executor` mà cần identity?
11. Vì sao `with(opaqueToken())` trong MockMvc chưa chứng minh token thật được AS chấp nhận?
12. Khi AS introspection timeout, vì sao tự set authenticated context là lỗi bảo mật?
13. Nếu token đã revoked nhưng RS còn positive cache, độ trễ thu hồi nằm ở đâu?
14. Khi token DPoP/mTLS-bound, chỉ nhìn `BearerTokenAuthentication` có đủ xác minh proof chưa?

**Ghi nhớ:** **`SecurityContext` là trạng thái xác thực gắn với quá trình xử lý request**. Opaque Bearer token được xác minh qua **`OpaqueTokenIntrospector`**, Spring Security tạo `OAuth2AuthenticatedPrincipal` và thường là `BearerTokenAuthentication`, rồi áp dụng authorities như `SCOPE_orders.read`. Bảo mật đúng còn yêu cầu kiểm **audience, scope, grant/expiry/revocation, dữ liệu/tenant, sender binding khi áp dụng, context lifecycle, async propagation và khả năng chịu lỗi**. **Đừng đồng nhất SecurityContext với nguồn chân lý token của Authorization Server.**

**Tài liệu chính thức và RFC tham khảo:**

- Spring Security — *Servlet Authentication Architecture / SecurityContext*: https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html
- Spring Security — *OAuth 2.0 Resource Server Opaque Token*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html
- Spring Security — *Authentication Persistence and Session Management*: https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html
- Spring Security — *Concurrency Support*: https://docs.spring.io/spring-security/reference/servlet/integrations/concurrency.html
- Spring Security — *Method Security*: https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html
- Spring Security — *Testing OAuth 2.0 with MockMvc*: https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html
- RFC 6749 — *The OAuth 2.0 Authorization Framework*: https://www.rfc-editor.org/rfc/rfc6749.html
- RFC 6750 — *OAuth 2.0 Bearer Token Usage*: https://www.rfc-editor.org/rfc/rfc6750.html
- RFC 7009 — *OAuth 2.0 Token Revocation*: https://www.rfc-editor.org/rfc/rfc7009.html
- RFC 7662 — *OAuth 2.0 Token Introspection*: https://www.rfc-editor.org/rfc/rfc7662.html
- RFC 8705 — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*: https://www.rfc-editor.org/rfc/rfc8705.html
- RFC 9449 — *OAuth 2.0 Demonstrating Proof of Possession (DPoP)*: https://www.rfc-editor.org/rfc/rfc9449.html
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*: https://www.rfc-editor.org/rfc/rfc9700.html
