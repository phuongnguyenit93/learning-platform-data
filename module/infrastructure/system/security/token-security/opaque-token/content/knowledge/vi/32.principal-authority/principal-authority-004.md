# Scope thành authority trong Spring Security với opaque access token

Trong chương **Principal và authority** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, bài học **Scope thành authority** tập trung vào câu hỏi: **làm thế nào quyền `scope` được Authorization Server (AS) cấp trong OAuth 2.0 trở thành `GrantedAuthority` mà Resource Server (RS) sử dụng để bảo vệ API trong Spring Security?**

Module này hướng tới việc hiểu **opaque access token**, phân biệt với JWT và cách Resource Server xác minh hiệu lực bằng **RFC 7662 Token Introspection**, đồng thời quản lý scope, audience, thời hạn, thu hồi, caching và khả năng chịu lỗi. Bài hiện tại tập trung vào **bước ánh xạ scope sang authority**: token có thể `active:true` nhưng chưa chắc có quyền vào endpoint; `scope` hợp lệ mới là một phần đầu vào của quyết định phân quyền.

**Quy tắc cốt lõi:**

> Trong Spring Security OAuth2 Resource Server theo cấu hình thông dụng, scope `orders:read` được biểu diễn thành authority `SCOPE_orders:read`. Quy tắc route dùng `hasAuthority("SCOPE_orders:read")` để yêu cầu quyền đó. **Không được tự thêm authority không tồn tại trong scope đã được AS xác minh, và không được nhầm việc token active với quyền trên mọi resource.**

**Giới hạn phiên bản:** Ví dụ sử dụng phong cách **Spring Boot 3.x + Spring Security 6.x Servlet + Java 17+**. API/DSL và default converter có thể khác giữa versions; trước khi triển khai cần đối chiếu Spring Security Reference/Javadoc tương ứng với dependency thật. Nội dung sau diễn giải mô hình chuẩn và các chiến lược kiểm thử, không khẳng định mọi bản Spring mặc định xử lý mọi extension của AS giống nhau.

**Mục tiêu học tập:**

1. Phân biệt `scope` của OAuth, `GrantedAuthority` của Spring, `role` và phân quyền nghiệp vụ.
2. Hiểu quá trình AS → introspection response → `OAuth2AuthenticatedPrincipal` → `BearerTokenAuthentication` → SecurityContext → request/method authorization.
3. Biết cách kiểm tra tên authority mặc định tiền tố `SCOPE_` và vì sao `hasRole` không thay `hasAuthority`.
4. Xử lý scope vắng mặt, chuỗi rỗng, scope sai định dạng, duplicate scopes và những chuỗi gần giống.
5. Kiểm token issuer, audience, expiry và trạng thái thu hồi trước khi tin authorities.
6. Viết custom `OpaqueTokenIntrospector` để lọc scope bằng allowlist, không nâng quyền, không lộ PII.
7. Dùng `SecurityFilterChain`, `@PreAuthorize` và object-level authorization đúng trách nhiệm.
8. Kiểm thử 401 so với 403, AS outage, cross-audience/cross-tenant, cache, mTLS/DPoP và logging.
9. Xây một bộ test matrix, runbook và checklist cho production.

---

## 1. Tại sao cần chuyển scope thành authority?

OAuth 2.0 dùng **scope** để mô tả phạm vi truy cập được cấp cho access token. Trong khi đó, Spring Security kiểm tra quyền của principal thông qua tập **`GrantedAuthority`** trong một đối tượng `Authentication`.

Hai từ thuộc **hai lớp trừu tượng khác nhau**:

- **`scope`:** thông tin grant/token do AS quản lý theo OAuth.
- **`GrantedAuthority`:** kiểu dữ liệu Spring Security dùng khi áp quy tắc phân quyền.
- **`SCOPE_...`:** cách ánh xạ phổ biến giúp chuyển một scope thành một authority có tên rõ ràng.
- **Quy tắc route/method:** quyết định có yêu cầu authority nào.
- **Quy tắc nghiệp vụ:** tiếp tục xác định người gọi có quyền với object/tenant cụ thể hay không.

Ví dụ token T được AS cấp với `scope="orders:read"`. Khi gọi `GET /api/orders/123`, RS phải chứng minh token active và đúng audience, sau đó tạo authority `SCOPE_orders:read` để Spring kiểm route. Nhưng RS vẫn phải kiểm principal có quyền đọc **đơn hàng 123**; scope không đồng nghĩa quyền đọc mọi đơn.

### 1.1. Không phải quyền do người gửi request tự khai

Client không thể viết:

```http
GET /api/orders/123 HTTP/1.1
Authorization: Bearer <OPAQUE_TOKEN>
X-Scopes: orders:read orders:write
```

rồi khiến RS cấp `SCOPE_orders:write`. Header `X-Scopes` là dữ liệu không có thẩm quyền. Chỉ scope từ **introspection/trust evidence hợp lệ** mới được dùng tạo authorities.

## 2. Đường đi của scope trong opaque-token Resource Server

```mermaid
flowchart TD
    C["OAuth client"] -->|"Bearer opaque token T"| F["BearerTokenAuthenticationFilter"]
    F --> AM["AuthenticationManager / ProviderManager"]
    AM --> P["OpaqueTokenAuthenticationProvider"]
    P --> I["OpaqueTokenIntrospector"]
    I -->|"POST /introspect + RS caller auth"| AS["Authorization Server"]
    AS --> STATE[("Token state / grants")]
    STATE --> AS
    AS -->|"active, scope, aud, exp, iss..."| I
    I --> PRINCIPAL["OAuth2AuthenticatedPrincipal"]
    PRINCIPAL --> MAP["Authority mapping: scope -> SCOPE_*"]
    MAP --> AUTH["BearerTokenAuthentication"]
    AUTH --> SC["SecurityContext"]
    SC --> ROUTE["hasAuthority / @PreAuthorize"]
    ROUTE --> OBJ["Owner/tenant/object authorization"]
    OBJ --> API["Business handler"]
```

Sơ đồ trình bày **luồng logic**; implementation cụ thể có thể xây authorities ngay trong introspector trước khi provider tạo `BearerTokenAuthentication`. Điểm bất biến: **Spring chỉ được dùng authorities suy ra từ metadata token đã được xác minh**.

### 2.1. HTTP tương tác giữa RS và AS

RS gửi:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RS_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<FORM_ENCODED_OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
```

AS trả:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["orders-api"],
  "scope": "orders:read orders:write",
  "exp": 1893456900,
  "sub": "orders-subject-42"
}
```

Trong contract ví dụ, RS kiểm `active`, issuer, audience, expiry, rồi hiểu **hai scope tách bởi ký tự khoảng trắng**: `orders:read` và `orders:write`.

### 2.2. Kết quả khi đã ánh xạ

```text
AS metadata:
    scope = "orders:read orders:write"

Spring authorities:
    SimpleGrantedAuthority("SCOPE_orders:read")
    SimpleGrantedAuthority("SCOPE_orders:write")

Authentication:
    isAuthenticated() = true
    authorities       = [SCOPE_orders:read, SCOPE_orders:write]

HTTP authorization:
    GET  /api/orders/** requires SCOPE_orders:read
    POST /api/orders/** requires SCOPE_orders:write
```

Một token có `active:true` nhưng thiếu `orders:write` có thể **xác thực thành công**, rồi bị từ chối ở bước **authorization** khi gọi POST.

## 3. RFC 7662 nói gì về trường scope?

**RFC 7662 Token Introspection** yêu cầu introspection response có trường `active` kiểu boolean. Những trường khác như `scope`, `client_id`, `sub`, `aud`, `iss`, `exp`, `iat`, `nbf` và `token_type` **không bắt buộc theo schema nền**.

Trường `scope`, nếu được trả theo RFC 7662, là **một chuỗi** danh sách scopes cách nhau bằng dấu cách, có semantics phù hợp OAuth 2.0.

```json
{"active": true, "scope": "orders:read orders:write"}
```

**Phân biệt “tùy chọn theo RFC” với “bắt buộc theo hợp đồng ứng dụng”:** nếu route GET phải có `orders:read` thì response không mang scope hoặc nguồn bằng chứng quyền tương đương sẽ **không** cho phép route đó. Không được tự hiểu “không có scope nghĩa là mọi scope”.

### 3.1. Active false không mang authorities

```json
{"active": false}
```

Token inactive, unknown, expired hoặc revoked không được biến thành principal authenticated. AS cũng nên tránh tiết lộ metadata đi kèm inactive token theo RFC 7662. Một response HTTP 200 với `active:false` là xử lý introspection thành công nhưng **token không active**.

### 3.2. Introspection endpoint phải bảo vệ metadata

RS introspection client cần tự xác thực và được AS cho phép xem metadata của token phù hợp. Nếu AS trả scope và subject của token thuộc issuer/tenant/resource khác cho mọi caller, đó là **rò rỉ metadata**. Scope không phải password, nhưng tên scope có thể lộ API đặc quyền, vai trò hoặc kiến trúc nội bộ.

## 4. Scope, authority, role và permission khác nhau thế nào?

| Khái niệm | Nơi xác định | Ví dụ | Ý nghĩa |
| --- | --- | --- | --- |
| **OAuth scope** | AS/grant/token | `orders:read` | Loại quyền được cấp cho token |
| **Spring GrantedAuthority** | RS/Spring Security | `SCOPE_orders:read` | Quyền được biểu diễn để authorization checks |
| **Role** | Chính sách ứng dụng/tổ chức | `ROLE_ADMIN` | Nhóm quyền, thường có convention riêng |
| **Business permission** | Domain/tenant/resource policy | “Chỉ đọc đơn hàng của tenant A” | Quyền cụ thể đối với đối tượng |
| **Audience** | AS/token | `orders-api` | RS nào được phép nhận token |
| **Principal** | Identity đã được xác minh | `orders-subject-42` | Chủ thể/workload gắn với `Authentication` |
| **Authentication** | Spring Security | `BearerTokenAuthentication` | Kết quả xác thực kèm principal, credentials và authorities |

**Không gộp những tầng trên thành một chuỗi duy nhất.** Một token của Billing có scope `orders:read` do một thiết kế grant lỗi vẫn không nên được chấp nhận ở Orders khi `aud` không khớp.

### 4.1. Role không tự hình thành từ scope

`hasRole("ADMIN")` trong nhiều cấu hình Spring kiểm authority có tiền tố `ROLE_`. Nó **không tương đương** `hasAuthority("SCOPE_ADMIN")`.

Hai authority dưới đây là **khác nhau**:

```text
SCOPE_admin
ROLE_ADMIN
```

Dù tên gợi ý đặc quyền, không tự chuyển `scope=admin` thành `ROLE_ADMIN`. Nếu ứng dụng thiết kế một mapping như vậy, phải có **AS trust contract, allowlist, risk review và negative tests**.

## 5. Quy tắc mặc định `SCOPE_` trong Spring Security

Trong Spring Security OAuth2 Resource Server với opaque token, cách ánh xạ phổ biến của implementation introspector tiêu chuẩn là:

```text
Scope từ response:
  "inventory:read inventory:write"

GrantedAuthority:
  SCOPE_inventory:read
  SCOPE_inventory:write
```

Tên authority được tạo bằng:

```text
authority = "SCOPE_" + scope
```

**Tiền tố `SCOPE_` là quy ước của Spring Security, không phải định dạng bắt buộc mà AS phải đưa vào `scope`.** AS thông thường trả `inventory:read`, không trả `SCOPE_inventory:read`.

### 5.1. Không tự gắn tiền tố hai lần

Nếu AS trả `scope="orders:read"`, Spring cần authority `SCOPE_orders:read`. Một custom mapper sai có thể tạo `SCOPE_SCOPE_orders:read`. Khi đó matcher đúng sẽ không khớp.

### 5.2. Không giả định quy tắc mapping đã bất biến

Một dự án có thể tự định nghĩa bean `OpaqueTokenIntrospector` hoặc `AuthenticationProvider`, thay default mapping. Khi đọc code thực tế, kiểm:

- Implementation introspector nào đang được filter chain dùng?
- Response `scope` được parser xử lý ra sao?
- Có normalize hay map thành permission khác không?
- `principal.getAuthorities()` có đúng `SCOPE_...` không?
- Có authority lạ như `ROLE_ADMIN` được thêm ngoài contract không?

**Unit test bean riêng chưa chứng minh filter chain đang sử dụng bean đó.** Cần test HTTP request thực qua Spring Security.

## 6. Ví dụ tối thiểu với Spring Boot và Resource Server

### 6.1. Dependencies

```xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-security</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
  </dependency>
</dependencies>
```

Để Spring Boot quản lý phiên bản tương thích, tránh tự trộn các phiên bản `spring-security-*` không theo dependency management của Boot.

### 6.2. Cấu hình introspection

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-resource-server
          client-secret: ${OAUTH2_RS_INTROSPECTION_SECRET}
```

Ba properties trên cấu hình kết nối RS→AS. Secret là placeholder, phải cấp qua secret manager hoặc runtime environment. **`client-id`/`client-secret` là của RS introspection caller, không phải OAuth client đang gửi bearer token**.

### 6.3. Cấu hình route theo authority

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersApiSecurity {

    @Bean
    SecurityFilterChain api(HttpSecurity http) throws Exception {
        return http
            // CHỈ dành cho API stateless, Bearer-only, không có cookie auth.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(sm -> sm.sessionCreationPolicy(
                SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults()))
            .build();
    }
}
```

Ví dụ nhắm vào API **không dùng browser session/cookie để xác thực**. Nếu dự án có browser cookies hoặc form login, phải thiết kế bảo vệ **CSRF** thay vì copy cấu hình disable. Khi có nhiều `SecurityFilterChain`, phải xác minh matcher/order của mọi route.

### 6.4. Những gì ví dụ chưa kiểm được chỉ bằng properties

- Audience của token có đúng `orders-api` hay không.
- Issuer có đúng AS đã phê duyệt hay không nếu hợp đồng yêu cầu.
- Token có bị revoked trong cửa sổ cache hay không.
- Token có `cnf` bắt buộc mTLS/DPoP proof hay không.
- Người dùng có quyền với order/tenant cụ thể hay không.

**Scope thành authority là một bước trong pipeline**, không thay thế các kiểm tra đó.

## 7. Quyết định 401 so với 403

Một API đúng phải phân biệt **chưa xác thực được** và **đã xác thực nhưng thiếu quyền**.

| Tình huống | Authentication | Authorization | Phản hồi thường phù hợp |
| --- | --- | --- | --- |
| Thiếu Bearer token ở protected route | Chưa có principal hợp lệ | Chưa thể kiểm quyền | `401` |
| Token không tồn tại/expired/revoked | Thất bại | Không chạy | `401`, `invalid_token` khi phù hợp |
| AS trả `active:false` | Thất bại | Không chạy | `401` |
| Token active nhưng wrong issuer/audience | Không hợp lệ cho RS | Không được cho qua | Thường `401` |
| Token active đúng audience, thiếu `orders:write` | Thành công | Không đạt rule POST | `403`, `insufficient_scope` khi phù hợp |
| Scope đúng nhưng order thuộc tenant khác | Thành công | Domain deny | `403` hoặc `404` theo policy |
| AS introspection timeout/503 | **Không có bằng chứng active** | Không chạy | Fail closed; có thể `503` nếu đã cấu hình exception handling |
| AS trả `429` | **Chưa xác minh được token** | Không chạy | Fail closed; backoff và error policy |

**Không khẳng định mọi Spring Security version tự động trả `503` khi AS timeout.** Cần thiết kế exception taxonomy và kiểm integration để ánh xạ lỗi hạ tầng chính xác mà không tạo authenticated principal giả.

### 7.1. Bearer challenge

Thiếu hoặc sai token có thể trả:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

Token hợp lệ nhưng thiếu scope có thể trả:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:write"
```

Những ví dụ là **hình dạng response theo RFC 6750**, không bảo đảm mọi custom handler tự gửi đúng header. Không lộ metadata user/token hoặc stack trace trong response lỗi.

## 8. `hasAuthority`, `hasAnyAuthority` và thứ tự matcher

Các rule phổ biến:

```java
.requestMatchers(HttpMethod.GET, "/api/orders/**")
    .hasAuthority("SCOPE_orders:read")

.requestMatchers(HttpMethod.POST, "/api/orders/**")
    .hasAuthority("SCOPE_orders:write")

.requestMatchers("/api/reports/**")
    .hasAnyAuthority("SCOPE_reports:read", "SCOPE_reports:admin")
```

### 8.1. “Any” khác “All”

- `hasAnyAuthority("A", "B")`: chỉ cần **một** trong hai.
- `hasAuthority("A")`: cần authority `A`.
- Nếu endpoint yêu cầu **cả A và B**, sử dụng authorization expression/composed policy phù hợp, không dùng `hasAnyAuthority`.

Ví dụ Spring Security 6.x có thể dùng:

```java
.requestMatchers("/api/exports/**")
    .access((authentication, context) -> {
        var names = authentication.get().getAuthorities().stream()
            .map(a -> a.getAuthority())
            .collect(java.util.stream.Collectors.toSet());
        boolean allowed =
            names.contains("SCOPE_orders:read")
            && names.contains("SCOPE_exports:create");
        return new org.springframework.security.authorization.AuthorizationDecision(allowed);
    })
```

Đây là **đoạn DSL minh họa**; phải kiểm chữ ký API theo phiên bản Spring Security đang dùng. Với policy phức tạp, ưu tiên tách thành một `AuthorizationManager` riêng hoặc kết hợp các managers theo API phiên bản hỗ trợ, rồi kiểm tra route bằng integration tests.

### 8.2. Quy tắc đầu tiên khớp có ý nghĩa

Spring request matchers thường được đánh giá theo thứ tự khai báo trong configuration. Nếu đặt:

```java
.requestMatchers("/api/**").permitAll()
.requestMatchers("/api/orders/**").hasAuthority("SCOPE_orders:read")
```

ở cùng authorization rules theo thứ tự như vậy, quy tắc rộng có thể bắt trước, khiến policy hẹp không được áp dụng. Luôn test route coverage, matchers và chain ordering.

### 8.3. Không dùng `authenticated()` thay thế scope check

`anyRequest().authenticated()` chỉ đòi có authenticated principal; nó **không đòi `SCOPE_orders:write`**. Một API nhạy cảm cần rule cụ thể hoặc method/service policy. Khi chọn default deny, `anyRequest().denyAll()` giúp tránh route mới được mở ngoài ý muốn.

## 9. Method Security với `@PreAuthorize`

Không phải API nào cũng đủ kiểm theo HTTP method/path. Một service có thể gọi từ nhiều controller, jobs hoặc message consumers; **method-level authorization** giúp đặt ràng buộc gần business operation.

### 9.1. Bật method security

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {}
```

### 9.2. Kiểm scope tại service

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    @PreAuthorize("hasAuthority('SCOPE_orders:read')")
    public OrderDto readOrder(String orderId) {
        return loadAuthorizedOrder(orderId);
    }

    @PreAuthorize("hasAuthority('SCOPE_orders:write')")
    public void updateOrder(String orderId, UpdateOrderCommand command) {
        updateAuthorizedOrder(orderId, command);
    }
}
```

Đây là khung code minh họa: `OrderDto`, `UpdateOrderCommand` và các hàm `loadAuthorizedOrder`/`updateAuthorizedOrder` phải được dự án triển khai. Những hàm đó **vẫn phải kiểm subject/tenant/object ownership**.

### 9.3. Bẫy self-invocation/proxy

Tùy cơ chế proxy/advice của Spring, một method gọi trực tiếp một method khác trên cùng object có thể **bỏ qua method security interceptor**. Không chỉ viết `@PreAuthorize` và giả định mọi invocation path đều đi qua proxy. Cần test gọi từ controller, service khác và đường nội bộ.

## 10. Scope và principal khác nhau thế nào?

`OAuth2AuthenticatedPrincipal` có hai tập thông tin quan trọng:

- **Attributes:** metadata đã xác minh như `sub`, `client_id`, `aud`, `scope`, `exp`.
- **Authorities:** các `GrantedAuthority` mà Spring sử dụng cho authorization.

Ví dụ:

```java
OAuth2AuthenticatedPrincipal principal = ...;

Object scopeClaim = principal.getAttribute("scope");
var authorities = principal.getAuthorities();
```

**Không đồng nhất attributes với authorities.** Một custom introspector có thể giữ `scope` đầy đủ trong attributes nhưng **đã lọc** authorities theo resource; nếu business code tự đọc `scopeClaim` rồi cấp quyền ngoài allowlist, nó có thể bypass mapping.

### 10.1. Tên principal không phải là scope

`principal.getName()` không có cùng ý nghĩa với `scope`. Với user flow, principal identity có thể dựa trên `sub`; với Client Credentials, có thể là client/workload identity theo AS contract. Không tự giả định mọi opaque token đều có người dùng hay email.

### 10.2. Không serialize toàn bộ Authentication

`BearerTokenAuthentication`, principal attributes hoặc các credentials được Spring giữ có thể chứa bearer token hay PII. Không log:

```java
log.info("auth={}", SecurityContextHolder.getContext().getAuthentication());
```

Không gửi `principal.getAttributes()` nguyên vẹn trong business API response. Hãy tạo DTO theo mục đích, hoặc log safe event fields như outcome, route group, request ID.

## 11. Parse scope chính xác: chuỗi cách nhau bởi dấu cách

Trong RFC 6749, scope values của OAuth có dạng **space-delimited list**. Một response RFC 7662 thông thường:

```json
{
  "active": true,
  "scope": "orders:read orders:write"
}
```

RS tạo **hai** authority, không một authority chứa cả chuỗi.

### 11.1. Các ví dụ cần phân biệt

| Response `scope` | Diễn giải hợp lý |
| --- | --- |
| `"orders:read"` | Một scope |
| `"orders:read orders:write"` | Hai scope |
| `""` | Không có scope |
| Vắng mặt | Không có metadata scope; không mặc nhiên full access |
| `"orders:read orders:read"` | Scope lặp; normalize hoặc reject theo contract |
| `"orders:reader"` | Scope khác `orders:read` |
| `"Orders:read"` | Scope khác `orders:read` nếu policy case-sensitive |
| `"orders:read,payroll:admin"` | Một chuỗi sai so với contract space-delimited; không tự split dấu phẩy rồi cấp quyền |
| `["orders:read", "orders:write"]` | Không phải dạng chuỗi chuẩn RFC 7662 `scope`; chỉ hỗ trợ nếu AS–RS contract công bố rõ extension |
| `{"scope":"orders:read"}` | Sai kiểu ở field; reject theo contract |

### 11.2. Case-sensitive và so sánh chính xác

Authority names là chuỗi. `SCOPE_orders:read` khác `SCOPE_orders:reader` và `SCOPE_Orders:Read`.

Sai:

```java
if (scopeString.contains("read")) {
    authorities.add(new SimpleGrantedAuthority("SCOPE_orders:read"));
}
```

Với `scope="orders:reader"` hoặc `scope="payroll:read"`, code trên có thể cấp `orders:read` trái phép.

Đúng: parse tokens có boundaries, so sánh **toàn bộ chuỗi scope** với allowlist.

### 11.3. Không tự chuyển chữ hoa/thường

Nếu AS cấp `Orders:Read` nhưng RS cần `orders:read`, đừng tự lowercase để “tiện” trừ khi đó là contract của hệ thống đã được review. Thay đổi chữ hoa/thường có thể gộp hai quyền vốn khác nhau.

## 12. Tên scope theo resource và hành động

Nên chọn naming convention giúp phân biệt **resource** và **operation**:

```text
orders:read
orders:write
orders:cancel
reports:read
payments:initiate
payments:approve
```

Không có một bộ tên scope toàn cầu cố định trong OAuth 2.0; tổ chức tự định nghĩa theo AS/RS contract.

### 12.1. Ưu điểm của resource-qualified scope

Nếu chỉ dùng `read`, token cấp cho một resource có thể gây nhầm khi được trình bày tại resource khác nếu audience validation sai. Scope dạng `orders:read` giúp giảm ambiguity, nhưng **không thay audience check**.

### 12.2. Một scope không tự bao hàm scope khác

Ví dụ `orders:write` **không mặc nhiên bao hàm** `orders:read`. Nếu policy muốn write cho phép read, phải thể hiện rõ ở AS grant hoặc policy RS; đừng suy ngầm.

### 12.3. Wildcard scope không có nghĩa tự động

`orders:*` hoặc `*` chỉ có ý nghĩa đặc biệt nếu AS và RS cùng định nghĩa semantics. Spring `hasAuthority("SCOPE_orders:read")` **không tự coi `SCOPE_orders:*` là match**. Tự viết wildcard matcher có thể mở quyền quá rộng nếu không kiểm thử nghiêm ngặt.

## 13. Audience check phải đi trước authority được tin cậy

Một token có thể `active:true` và có `scope="orders:read"` nhưng `aud=["billing-api"]`. Nó không được dùng để truy cập Orders.

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["billing-api"],
  "scope": "orders:read",
  "exp": 1893456900
}
```

Một RS không kiểm audience có thể bị **cross-resource token substitution**.

### 13.1. Không đủ khi chỉ filter scope

Sai:

```text
if scope contains "orders:read":
    allow GET /api/orders/**
```

Đúng:

```text
if not verified_active:
    reject
if not trusted_issuer:
    reject
if not correct_audience:
    reject
if expired_or_revoked:
    reject
derive only allowed authorities from verified scope
then authorize route and business object
```

### 13.2. `iss`/`aud` là optional trong RFC 7662

Nếu AS không trả `aud` hoặc `iss`, ứng dụng phải có **AS–RS contract và attestation tương đương** được chứng minh. Một bài học dùng chúng như field bắt buộc trong ví dụ **không có nghĩa RFC 7662 luôn bắt AS trả chúng**.

## 14. Scope minimization: quyền ít nhất và dữ liệu ít nhất

Một token:

```text
aud   = [orders-api, payroll-api, reports-api]
scope = orders:read payroll:admin reports:write
```

có **blast radius lớn** nếu bị lộ và có thể làm RS nhìn thấy permission metadata không liên quan.

Chiến lược tốt hơn thường là **phát hành token cho đúng audience** và scope cần thiết, ví dụ theo **RFC 8707 Resource Indicators** hoặc AS resource policy:

```text
aud   = [orders-api]
scope = orders:read
```

Khi token đa audience thực sự cần thiết, RS có thể **chỉ map authorities thuộc resource của mình**, nhưng không được sửa `aud` và nói dối token được phát hành cho RS. Nếu AS trả scoped metadata projection, phải giữ semantics đúng và giới hạn theo quyền của introspection caller.

### 14.1. Least privilege không phải tự giảm nghĩa vụ bảo mật

Không được cắt `cnf` hay identity cần cho object authorization chỉ vì “muốn ít attributes”. Tối thiểu phải **đủ bằng chứng** để kiểm đúng quyền.

## 15. Tùy biến OpaqueTokenIntrospector: chọn đúng extension point

Các trường hợp thực tế cần mapping khác default:

- AS trả scope từ trường riêng, cần normalize **sau khi chứng minh response đáng tin**.
- RS chỉ muốn authorities thuộc `orders:*` mà AS cấp, không cho scope resource khác.
- RS cần thêm issuer/audience/expiry checks.
- AS dùng rich authorization details, nhưng cần chuyển thành một permission giới hạn theo resource.
- Ứng dụng cần không đưa user PII từ introspection vào SecurityContext nếu không cần.
- Legacy role migration cần mapping có governance, không thể dùng default `SCOPE_`.
- RS cần enforce token profile (Bearer-only vs mTLS/DPoP) để tránh downgrade.

### 15.1. Không custom `AuthenticationManager` khi chỉ cần scope mapper

Trong opaque resource server, **bọc `OpaqueTokenIntrospector`** hoặc dùng extension point converter do version hỗ trợ thường đủ. Tránh tự tạo provider “allow if AS down”.

### 15.2. Decorator chuẩn

```text
AS-backed OpaqueTokenIntrospector
    -> validate issuer, audience, expiry, profile
    -> parse trusted scope exactly
    -> intersect with RS allowed scopes
    -> build minimal OAuth2AuthenticatedPrincipal
    -> OpaqueTokenAuthenticationProvider
    -> BearerTokenAuthentication
```

**Không bỏ kiểm `active` ở delegate**, và không nới quyền bằng cách thêm scopes mới chỉ vì route yêu cầu.

## 16. Java: policy profile và data types

Ví dụ RS có hợp đồng:

- issuer `https://auth.example.test`;
- audience `orders-api`;
- `scope` là chuỗi space-delimited;
- `exp` phải có và còn hạn;
- chỉ map authorities `orders:read` và `orders:write`;
- token sender-constrained không được dùng trên **Bearer-only route** trong ví dụ;
- principal identity đến từ `sub` hoặc `client_id` đã được AS xác minh.

Lưu ý: **Bearer-only restriction chỉ áp cho pipeline minh họa**; route DPoP/mTLS cần một profile khác có request-proof verification đúng.

### 16.1. Interface contract và policy

```java
import java.time.Clock;
import java.util.Set;
import java.util.Objects;

public record ResourceScopePolicy(
        String issuer,
        String audience,
        Set<String> acceptedScopes,
        Clock clock) {

    public ResourceScopePolicy {
        Objects.requireNonNull(issuer);
        Objects.requireNonNull(audience);
        Objects.requireNonNull(acceptedScopes);
        Objects.requireNonNull(clock);

        if (issuer.isBlank() || audience.isBlank()) {
            throw new IllegalArgumentException("issuer/audience required");
        }
        acceptedScopes = Set.copyOf(acceptedScopes);
    }
}
```

`acceptedScopes` là **allowlist**, không phải danh sách scope tự động cấp cho mọi token.

### 16.2. Vì sao cần allowlist?

Giả sử AS trả:

```json
{
  "active": true,
  "scope": "orders:read payroll:admin"
}
```

Orders chỉ nhận **`SCOPE_orders:read`**; `payroll:admin` không được biến thành authority tại Orders dù chuỗi thực sự được AS trả về. Nếu AS phát hành token có quyền quá rộng, còn phải review **AS scope design**, không chỉ lọc ở RS.

## 17. Java: lớp introspector kiểm metadata và map authorities

Ví dụ dưới đây đủ chiều sâu để thấy các bước quan trọng. Nó **giả định delegate AS-backed đã xác minh `active`**. Để tránh trường `scope` sai kiểu biến thành quyền bất ngờ, parser chỉ chấp nhận string theo RFC 7662. Một số AS adapters có thể normalize `scope` thành collection; trong trường hợp đó phải mở rộng parser **theo contract và test**, không tự ép kiểu mơ hồ.

```java
import java.time.Clock;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class OrdersScopeIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final ResourceScopePolicy policy;

    public OrdersScopeIntrospector(
            OpaqueTokenIntrospector delegate,
            ResourceScopePolicy policy) {
        this.delegate = Objects.requireNonNull(delegate);
        this.policy = Objects.requireNonNull(policy);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // Delegate kiểm RFC 7662 active/caller auth/TLS,
        // throw khi inactive hoặc không thể xác minh.
        OAuth2AuthenticatedPrincipal source = delegate.introspect(token);

        if (source == null) {
            throw new BadOpaqueTokenException("No verified principal");
        }

        Object rawIssuer = source.getAttribute("iss");
        if (!(rawIssuer instanceof String issuer)
                || !policy.issuer().equals(issuer)) {
            throw new BadOpaqueTokenException("Untrusted issuer");
        }

        Object rawAudience = source.getAttribute("aud");
        if (!hasAudience(rawAudience, policy.audience())) {
            throw new BadOpaqueTokenException("Wrong token audience");
        }

        Instant expiry = parseExpiry(source.getAttribute("exp"));
        if (expiry == null || !policy.clock().instant().isBefore(expiry)) {
            throw new BadOpaqueTokenException("Missing or expired token");
        }

        // Ví dụ chỉ chấp nhận bearer thuần.
        if (source.getAttribute("cnf") != null) {
            throw new BadOpaqueTokenException(
                "Sender-constrained token requires another pipeline");
        }

        Set<String> grantedScopes = parseScope(source.getAttribute("scope"));

        Collection<GrantedAuthority> authorities = new ArrayList<>();
        Set<String> projectedScopes = new LinkedHashSet<>();
        for (String scope : policy.acceptedScopes()) {
            if (grantedScopes.contains(scope)) {
                projectedScopes.add(scope);
                authorities.add(
                    new SimpleGrantedAuthority("SCOPE_" + scope));
            }
        }

        String subject = nonBlankString(source.getAttribute("sub"));
        String clientId = nonBlankString(source.getAttribute("client_id"));
        String principalName = subject != null ? subject : clientId;

        if (principalName == null) {
            throw new BadOpaqueTokenException("Principal ID unavailable");
        }

        Map<String, Object> attributes = new LinkedHashMap<>();
        attributes.put("iss", policy.issuer());
        // Bài giả định AS–RS contract cho một resource audience tại Orders.
        attributes.put("aud", List.of(policy.audience()));
        attributes.put("exp", expiry);
        attributes.put("scope", String.join(" ", projectedScopes));

        if (subject != null) {
            attributes.put("sub", subject);
        } else {
            attributes.put("client_id", clientId);
        }

        // Không copy username/email/jti/internal risk flags.
        return new DefaultOAuth2AuthenticatedPrincipal(
            principalName, attributes, authorities);
    }

    static Set<String> parseScope(Object raw) {
        if (raw == null) {
            return Set.of();
        }
        if (!(raw instanceof String scopes)) {
            throw new BadOpaqueTokenException("Invalid scope metadata type");
        }
        if (scopes.isBlank()) {
            return Set.of();
        }

        Set<String> parsed = new LinkedHashSet<>();
        for (String candidate : scopes.trim().split(" +")) {
            if (!candidate.matches("[A-Za-z0-9:._-]+")) {
                // Đơn giản hóa theo naming contract CỤ THỂ của Orders.
                // Không phải toàn bộ syntax scope-token của RFC 6749.
                throw new BadOpaqueTokenException("Invalid scope syntax");
            }
            parsed.add(candidate);
        }
        return parsed;
    }

    static boolean hasAudience(Object raw, String expected) {
        if (raw instanceof String aud) {
            return aud.equals(expected);
        }
        if (raw instanceof Collection<?> values) {
            return values.stream().anyMatch(
                item -> item instanceof String s && expected.equals(s));
        }
        return false;
    }

    static Instant parseExpiry(Object raw) {
        if (raw instanceof Instant instant) {
            return instant;
        }
        if (raw instanceof Integer seconds) {
            return Instant.ofEpochSecond(seconds.longValue());
        }
        if (raw instanceof Long seconds) {
            return Instant.ofEpochSecond(seconds);
        }
        return null;
    }

    static String nonBlankString(Object raw) {
        if (raw instanceof String value && !value.isBlank()) {
            return value;
        }
        return null;
    }
}
```

**Lưu ý kỹ thuật quan trọng:**

- Đây là **một profile minh họa cụ thể**, không phải converter chuẩn dùng được cho mọi OAuth AS. Regex `[A-Za-z0-9:._-]+` **hẹp hơn RFC 6749 scope-token syntax** và chỉ hợp lệ nếu AS–RS contract của Orders quy định tên scope như vậy; production phải thiết kế parser/validation đúng AS profile.
- `scope` từ RFC 7662 là string; implementation introspector có thể normalize representation. Trước khi sử dụng class, **kiểm actual `OAuth2AuthenticatedPrincipal.getAttribute("scope")` trên Spring Security version và AS đang dùng**. Nếu delegate trả `Collection<String>`, bổ sung branch có test và fail closed với phần tử không hợp lệ.
- Nếu AS trả `exp` NumericDate nhưng adapter dùng dạng `BigInteger`/`Double`, cần normalize có kiểm tra số nguyên và overflow. Không tự truncate số thực rồi chấp nhận token.
- `aud` trong ví dụ được project thành một audience của RS **chỉ sau khi kiểm nó tồn tại trong token**; nếu token thật sự multi-audience, cần ghi rõ semantics của projection để không giả rằng đây là bản sao nguyên vẹn grant. Một thiết kế an toàn hơn thường là phát hành token chỉ dành cho một audience từ đầu.
- `sub`/`client_id` có thể là định danh nhạy cảm. Chỉ giữ field cần cho object/workload authorization; không echo ra public response.
- Nếu RS yêu cầu `nbf`, `token_type`, tenant, client state hoặc grant-specific permissions, phải thêm validations tương ứng.
- Với sender-constrained profile, phải có validator riêng kiểm `cnf` và **request proof**; không đơn giản xóa đoạn chặn `cnf` rồi cho qua.
- Unit test và AS HTTP integration bắt buộc để đảm bảo không sai scope mapping, expired token hoặc issuer confusion.

### 17.1. Tại sao không copy `source.getAuthorities()`?

Một delegate có thể trả `ROLE_ADMIN` hoặc `SCOPE_payroll:admin` theo một custom mapping khác. Nếu mapper chỉ nối thêm Orders authorities nhưng vẫn giữ nguyên các authorities cũ, có thể **giữ đặc quyền vượt chính sách RS**.

Đúng là **xây authorities mới từ scope đã được xác minh giao với RS allowlist**, không copy cả collection cũ trừ khi có policy rõ ràng.

### 17.2. Tại sao không tự thêm scope?

Sai:

```java
authorities.add(new SimpleGrantedAuthority("SCOPE_orders:write"));
// Chỉ vì endpoint cần quyền viết, dù token không có orders:write.
```

Đúng:

```text
result_authorities =
    granted_scopes_from_trusted_AS
    INTERSECT
    resource_server_allowed_scopes
    THEN prefix "SCOPE_"
```

Đây là bất biến quan trọng: **mapper có thể giảm quyền, không được tự nâng quyền**.

## 18. Đăng ký introspector và kết nối filter chain

Có hai cách phổ biến:

1. Để Spring Boot tự cấu hình AS-backed introspector từ properties khi không cần custom.
2. Nếu cần custom, tạo **delegate AS-backed rõ ràng**, bọc bằng `OrdersScopeIntrospector` và gắn đúng `SecurityFilterChain`.

### 18.1. Cấu hình bằng properties cho delegate

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-rs
          client-secret: ${OAUTH2_RS_INTROSPECTION_SECRET}

app:
  security:
    oauth:
      expected-issuer: https://auth.example.test
      expected-audience: orders-api
      allowed-scopes:
        - orders:read
        - orders:write
```

`app.security.oauth.*` là **namespace custom**, không tự được Spring Security dùng nếu chưa có `@ConfigurationProperties`/bean wiring.

### 18.2. Tạo delegate và wrapper rõ ràng

Tùy Spring Security version, implementation AS-backed có thể là `NimbusOpaqueTokenIntrospector` hoặc một builder/implementation khác được tài liệu chính thức hỗ trợ. Ví dụ minh họa cho version có constructor tương ứng:

```java
import java.time.Clock;
import java.util.Set;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Configuration
class TokenIntrospectionConfig {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String introspectionUri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String rsClientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String rsClientSecret) {

        OpaqueTokenIntrospector asDelegate =
            new NimbusOpaqueTokenIntrospector(
                introspectionUri, rsClientId, rsClientSecret);

        ResourceScopePolicy policy = new ResourceScopePolicy(
            "https://auth.example.test",
            "orders-api",
            Set.of("orders:read", "orders:write"),
            Clock.systemUTC());

        return new OrdersScopeIntrospector(asDelegate, policy);
    }
}
```

**Quan trọng:**

- Class/constructor trên là **ví dụ theo một nhánh Spring Security 6.x**; có phiên bản đã chuyển hoặc thay implementation HTTP introspector. **Không copy khi API hiện tại khác**: đối chiếu Javadoc/dependency, chọn implementation được phiên bản dự án hỗ trợ.
- Đặt bean `OpaqueTokenIntrospector` tùy biến có thể khiến Boot auto-config **không tạo delegate**. Tránh tạo wrapper với constructor inject lại `OpaqueTokenIntrospector` cùng type không qualifier, dễ circular dependency/ambiguous wiring.
- Runtime secrets không được hard-code; mã trên nhận từ properties đã externalize.
- Những giá trị policy issuer/audience/scopes được hard-code chỉ để minh họa, production nên inject typed validated configuration.
- Ví dụ chưa tùy biến transport timeout/TLS/credential rotation, cần thêm theo deployment.

### 18.3. Gắn đúng vào SecurityFilterChain

```java
@Bean
SecurityFilterChain ordersApi(
        HttpSecurity http,
        OpaqueTokenIntrospector introspector) throws Exception {

    return http
        .securityMatcher("/api/orders/**")
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders:write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(opaque -> opaque.introspector(introspector)))
        .build();
}
```

Đây là snippet đặt trong configuration class đã có imports; phải thêm chính sách cho các routes ngoài `/api/orders/**`. Với nhiều filter chains, integration tests cần chứng minh route đúng thật sự dùng custom introspector.

## 19. Client Credentials và Authorization Code khác nhau ở principal

Scope sang authority không đòi mọi token có một human subject.

### 19.1. Client Credentials (machine-to-machine)

AS có thể cấp:

```json
{
  "active": true,
  "aud": ["reports-api"],
  "scope": "reports:read",
  "client_id": "reporting-batch-worker",
  "exp": 1893456900
}
```

RS có thể dùng `client_id` từ AS như workload principal và tạo authority `SCOPE_reports:read`. **Không tự tạo `sub=user-guest` hay dùng email** khi không có user. Nếu quota/business policy dựa trên client identity, `client_id` có thể là field bắt buộc theo contract.

### 19.2. Authorization Code + PKCE (end user)

AS có thể cấp:

```json
{
  "active": true,
  "aud": ["orders-api"],
  "scope": "orders:read",
  "sub": "orders-scoped-user-42",
  "exp": 1893456900
}
```

RS tạo `SCOPE_orders:read` nhưng **user ownership** vẫn kiểm theo `sub` scoped và object/tenant policy. Không tự cấp quyền trên tài nguyên người dùng khác vì token có read scope.

### 19.3. Scope còn liên quan đến client policy

AS có thể giới hạn scope theo client registration, grant type, consent và resource indicators. RS không được “bù” quyền vì client được đăng ký là “trusted”. **Token hiện tại chỉ nên cấp những quyền AS thực sự xác nhận**.

## 20. Multi-tenant: scope đúng không có nghĩa được xem mọi đơn hàng

Trong hệ thống đa tenant, `orders:read` chỉ mô tả **loại hành động**, không phải quyền đọc mọi order ở mọi tổ chức.

```text
Token T: active=true; aud=orders-api
         scope=orders:read
         sub=tenant-a-user-42

Request: GET /api/tenants/tenant-b/orders/123

Scope check:    PASS (SCOPE_orders:read)
Tenant check:   DENY (principal A không được xem đơn B)
```

RS phải ràng buộc identity từ **AS/domain identity đáng tin** với tenant, ownership, delegation và object policy. Header `X-Tenant-ID`, URL `/tenants/{tenantId}` hoặc tenant name trong query là **định danh tài nguyên đích**, không phải bằng chứng caller được phép vào tenant đó.

### 20.1. Issuer namespace cũng là security boundary

`SCOPE_orders:read` của issuer A không tự chứng minh quyền của issuer B. Nếu RS phục vụ nhiều issuer, phải kiểm đúng issuer/audience và giữ cache/identity mapping cách ly theo issuer, tenant và policy version.

### 20.2. Kiểm ownership sau `@PreAuthorize`

```java
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
public OrderDto readOrder(String tenantId, String orderId) {
    var actor = currentAuthenticatedActor(); // từ principal đã xác minh
    return orderRepository
        .findByIdAndTenantId(orderId, actor.tenantId())
        .filter(order -> policy.canRead(actor, order))
        .map(orderMapper::toDto)
        .orElseThrow(ResourceNotAccessibleException::new);
}
```

Đây là **pseudocode Java**. `currentAuthenticatedActor`, repository, mapper và policy phải do ứng dụng định nghĩa; không tin tenantId của caller thay cho principal tenant membership.

## 21. Một endpoint cần hai scope: phép AND, không phải OR

Một tác vụ xuất đơn hàng có thể yêu cầu **cả** `orders:read` lẫn `exports:create`.

| Token | Scope được cấp | Có đủ hai scope? |
| --- | --- | --- |
| A | `orders:read` | Không |
| B | `exports:create` | Không |
| C | `orders:read exports:create` | Có nếu các kiểm tra khác đạt |

`hasAnyAuthority(...)` kiểm **ít nhất một authority**. Nếu cần cả hai, viết policy AND:

```java
@PreAuthorize(
    "hasAuthority('SCOPE_orders:read') and " +
    "hasAuthority('SCOPE_exports:create')")
public ExportJob createExport(ExportRequest request) {
    return exportService.scheduleAuthorized(request);
}
```

Không tự suy `orders:write` bao hàm `orders:read` hoặc `orders:admin` bao hàm mọi scope, trừ khi AS–RS contract quy định tường minh. Business service vẫn phải giới hạn object/tenant, loại dữ liệu, quota và audit.

## 22. Chuyển scope thành role có nên không?

Spring dùng convention `ROLE_` cho `hasRole`, nhưng OAuth scope không tự động là role. Một ứng dụng kế thừa có `hasRole("ADMIN")` không nên map bừa `scope=admin` thành `ROLE_ADMIN`.

Nếu buộc phải ánh xạ, cần:

1. Token active, đúng issuer/audience.
2. Mapping **tường minh theo resource**, không phải kiểm substring hay hậu tố `admin`.
3. Role mới **không vượt quyền mà scope thực sự biểu diễn**.
4. Risk review và regression tests cho những route dùng role đó.
5. Không đọc `X-Roles` hoặc `X-Scopes` client-supplied để tạo role.

Ví dụ policy nội bộ đã duyệt:

```text
(issuer A, aud orders-api, scope orders:operate)
    -> SCOPE_orders:operate
    -> optional ORDER_OPERATOR_FOR_ORDERS

Do NOT automatically grant ROLE_PLATFORM_ADMIN.
```

Tốt nhất khi có thể là giữ authority có ngữ cảnh như `SCOPE_orders:operate` hoặc tạo domain `AuthorizationManager` rõ.

## 23. Sender-constrained token: authority mapping chưa đủ chống replay

Opaque Bearer token bị lộ có thể được trình bày lại ở RS đúng audience khi token còn active. `GrantedAuthority` chỉ biểu diễn quyền, không chứng minh **người trình bày token sở hữu khóa bí mật tương ứng**.

| Cơ chế | Cần thêm gì ngoài scope? |
| --- | --- |
| Bearer qua HTTPS | TLS, đúng audience, expiry, revocation |
| mTLS certificate-bound token | `cnf.x5t#S256` và TLS client certificate đã verify **trên request hiện tại** |
| DPoP-bound token | `cnf.jkt` và DPoP proof gồm chữ ký, `htm`, `htu`, `iat`, `jti`, `ath`, nonce khi cần |

### 23.1. mTLS ví dụ

```json
{
  "active": true,
  "aud": ["billing-api"],
  "scope": "payments:read",
  "cnf": {"x5t#S256": "BASE64URL_SHA256_DER_CERT"}
}
```

Chỉ dùng `SCOPE_payments:read` sau khi kiểm mTLS proof của **cùng request** khớp binding theo RFC 8705; không tin `X-Client-Cert` do client gửi công khai.

### 23.2. DPoP ví dụ

```json
{
  "active": true,
  "aud": ["reports-api"],
  "scope": "reports:read",
  "cnf": {"jkt": "BASE64URL_JWK_THUMBPRINT"}
}
```

Với RFC 9449, kiểm DPoP JWT proof, chữ ký, request method/URI, access-token hash, `jti` replay, iat/nonce theo profile. **`introspect(String token)` không chứa HTTP request, TLS certificate hoặc DPoP header**, nên phải có request-level verification riêng. Không bỏ `cnf` rồi cho bound token đi qua như Bearer thuần.

## 24. Cache introspection lưu authorities cũng có revocation lag

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant AS as Authorization Server
    participant DB as Token State
    C->>RS: Bearer T
    RS->>AS: Introspect T
    AS->>DB: Read
    DB-->>AS: active=true, scope=orders:write
    AS-->>RS: Verified metadata
    Note over RS: Cache trong TTL hợp đồng
    C->>AS: Revoke T
    AS->>DB: Commit revoked(T)
    DB-->>AS: Commit OK
    C->>RS: Gửi lại T
    Note over RS: Cached active có thể còn hạn
    RS->>AS: Introspect lại sau TTL
    AS-->>RS: active=false
    RS-->>C: Deny
```

**`SCOPE_orders:write` trong cache không phải quyền vĩnh viễn**; cache entry phải giữ thời hạn token và policy.

### 24.1. TTL bị chặn bởi expiry

\[
TTL_{\mathrm{effective}}
=\max(0,\min(TTL_{\mathrm{configured}},exp-now-margin))
\]

Ví dụ token còn 6 giây, cache config 30 giây và margin 1 giây → TTL tối đa 5 giây. Khi `exp` vắng mặt, áp TTL theo AS–RS contract hoặc reject nếu `exp` là field bắt buộc.

### 24.2. Key phân vùng theo trust context

```text
cache_key =
    issuer_id + ":" + authenticated_rs_identity + ":" +
    expected_audience + ":" + tenant_context + ":" +
    authority_policy_version + ":" +
    HEX(HMAC_SHA256(cache_secret, raw_token))
```

Không dùng raw access token làm Redis key/log/metric label. Không reuse cached principal của Orders cho Billing, hoặc từ issuer khác. Nếu allowlist/authority policy đổi, phải invalidate hay namespace lại.

### 24.3. AS replica lag và negative cache

Nếu AS read replica còn trả active sau revoke, giảm RS TTL chưa chắc giải quyết. Đo **end-to-end revocation enforcement lag**. Không cache AS 429/503/timeout thành `active:false`; negative cache cho token rác phải giới hạn size/TTL/eviction.

## 25. Khi AS không xác minh được token, không tạo scope giả

Sai nghiêm trọng:

```java
try {
    return delegate.introspect(token);
} catch (RuntimeException ex) {
    return makePrincipal("SCOPE_orders:read");
}
```

Đây là **fail-open**: outage biến thành quyền.

| Trạng thái | Quyết định |
| --- | --- |
| **Verified active** | Kiểm issuer/audience/exp/binding rồi map scopes |
| **Verified inactive** (AS `active:false`) | Reject credential, không tạo principal |
| **Verification unavailable** (timeout, 429, 503, TLS/schema) | **Không cấp quyền**, xử lý lỗi tạm thời |

Thường invalid token → 401, authenticated nhưng thiếu scope → 403. AS outage có thể được biểu diễn 503 nếu **ứng dụng cấu hình riêng**; không mặc định Spring ánh xạ mọi HTTP client error thành 503.

## 26. Principal projection và riêng tư

AS có thể trả `username`, email, `jti`, `sub`, `client_id` hoặc nội bộ risk flags. Một mapper chỉ lọc authorities nhưng copy toàn bộ attributes vẫn có nguy cơ **lộ PII trong SecurityContext, logs, APM và error responses**.

Chỉ tạo attributes phục vụ policy:

```java
Map<String, Object> safe = new LinkedHashMap<>();
safe.put("iss", verifiedIssuer);
safe.put("aud", List.of(expectedAudience));
safe.put("exp", verifiedExpiry);
safe.put("scope", String.join(" ", resourceGrantedScopes));
if (scopedSubjectNeeded) {
    safe.put("sub", trustedScopedSubject);
}
```

Giữ `client_id` nếu business quota cần workload identity, và **giữ `cnf` nếu route sender-constrained phải kiểm proof**. AS cũng nên có per-RS introspection response allowlist để không đưa dữ liệu thừa lên wire.

Log tốt:

```json
{
  "event": "oauth.authorization_denied",
  "service": "orders-api",
  "route_group": "orders-write",
  "reason": "insufficient_scope",
  "request_id": "req-730"
}
```

Không log `Authorization`, secret, full `Authentication`, raw introspection JSON, `sub`/`jti` hay token fingerprint thành metric label.

## 27. Unit test parser scope bằng JUnit 5

```java
import java.util.Set;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import static org.junit.jupiter.api.Assertions.*;

class ScopeParserTest {
    @Test
    void parsesSpaceDelimitedScopes() {
        assertEquals(Set.of("orders:read", "orders:write"),
            OrdersScopeIntrospector.parseScope(
                "orders:read orders:write"));
    }

    @Test
    void emptyScopeGrantsNothing() {
        assertEquals(Set.of(),
            OrdersScopeIntrospector.parseScope(null));
        assertEquals(Set.of(),
            OrdersScopeIntrospector.parseScope(""));
    }

    @Test
    void duplicateScopeDoesNotAddPrivilege() {
        assertEquals(Set.of("orders:read"),
            OrdersScopeIntrospector.parseScope(
                "orders:read orders:read"));
    }

    @Test
    void nearMatchRemainsDifferent() {
        var scopes = OrdersScopeIntrospector.parseScope("orders:reader");
        assertFalse(scopes.contains("orders:read"));
    }

    @Test
    void caseIsSignificant() {
        var scopes = OrdersScopeIntrospector.parseScope("Orders:Read");
        assertFalse(scopes.contains("orders:read"));
    }

    @Test
    void rejectsWrongTypeForThisContract() {
        assertThrows(BadOpaqueTokenException.class, () ->
            OrdersScopeIntrospector.parseScope(
                java.util.List.of("orders:read")));
    }

    @Test
    void rejectsCommaSeparatedScopes() {
        assertThrows(BadOpaqueTokenException.class, () ->
            OrdersScopeIntrospector.parseScope(
                "orders:read,orders:write"));
    }
}
```

**Giới hạn:** parser ví dụ chỉ chấp nhận `String`; AS adapter khác có thể normalize `scope` thành collection. Khi ấy mở rộng parser **theo contract**, không suy mọi Spring version sẽ có String. Regex của ví dụ hẹp hơn `scope-token` theo RFC 6749, cần chỉnh nếu AS dùng scope names khác.

## 28. Unit test authority mapping của custom introspector

Dùng `Clock.fixed` để kiểm expiry không phụ thuộc đồng hồ máy.

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import static org.junit.jupiter.api.Assertions.*;

class OrdersScopeIntrospectorTest {
    static final Instant NOW =
        Instant.parse("2030-01-01T00:00:00Z");

    static final ResourceScopePolicy POLICY =
        new ResourceScopePolicy(
            "https://auth.example.test", "orders-api",
            Set.of("orders:read", "orders:write"),
            Clock.fixed(NOW, ZoneOffset.UTC));

    static OAuth2AuthenticatedPrincipal principal(
            String scope, String aud) {
        return new DefaultOAuth2AuthenticatedPrincipal(
            "subject-42",
            Map.of(
                "iss", "https://auth.example.test",
                "aud", List.of(aud),
                "scope", scope,
                "exp", NOW.plusSeconds(300),
                "sub", "subject-42",
                "email", "should-not-leak@example.test"),
            List.of(new SimpleGrantedAuthority("ROLE_ADMIN")));
    }

    static OrdersScopeIntrospector mapper(
            OAuth2AuthenticatedPrincipal input) {
        OpaqueTokenIntrospector delegate = token -> input;
        return new OrdersScopeIntrospector(delegate, POLICY);
    }

    @Test
    void grantsOnlyVerifiedRelevantScopes() {
        var actual = mapper(principal(
            "orders:read payroll:admin", "orders-api"))
            .introspect("synthetic-active");

        var names = actual.getAuthorities().stream()
            .map(a -> a.getAuthority())
            .collect(java.util.stream.Collectors.toSet());

        assertEquals(Set.of("SCOPE_orders:read"), names);
        assertFalse(names.contains("ROLE_ADMIN"));
        assertFalse(actual.getAttributes().containsKey("email"));
    }

    @Test
    void rejectsWrongAudience() {
        assertThrows(BadOpaqueTokenException.class, () ->
            mapper(principal("orders:read", "billing-api"))
                .introspect("synthetic-active"));
    }

    @Test
    void emptyScopeGivesNoAuthorities() {
        var result = mapper(principal("", "orders-api"))
            .introspect("synthetic-active");
        assertTrue(result.getAuthorities().isEmpty());
    }
}
```

**Unit test dùng delegate stub trả principal không qua AS**: chưa kiểm RFC 7662 `active`, caller authentication, HTTP/TLS, hay filter chain. Cần integration tests trước production.

## 29. HTTP integration và MockMvc: phải kiểm authority thật

Unit test parser/wrapper chưa chứng minh:

- `BearerTokenAuthenticationFilter` thật có đọc Bearer header không.
- `SecurityFilterChain` có đúng matcher/order không.
- AS nhận `POST /introspect` với credential của RS hay không.
- Implementation introspector của Spring có parse `scope` ra đúng shape không.
- `active:false` có tạo authentication failure không.
- Route thiếu authority trả 403 hay bị CSRF chặn trước.
- Method/business authorization có hoạt động không.
- Không có alternate provider/chain tự cho request đi qua.

### 29.1. AS test server trả token có scope thực

Có thể dùng WireMock, MockWebServer hoặc AS test cô lập:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893456900,
  "sub": "subject-42"
}
```

Đừng chỉ mock `OAuth2AuthenticatedPrincipal` ở tất cả tests: như vậy bạn có thể bỏ qua **HTTP parser** và default scope mapping của Spring.

### 29.2. MockMvc phác thảo

```java
// PSEUDOCODE: cần MockMvc có Spring Security filters,
// AS test server/introspector, controller và service test phù hợp.

mockMvc.perform(get("/api/orders/123"))
    .andExpect(status().isUnauthorized());

mockMvc.perform(get("/api/orders/123")
        .header("Authorization", "Bearer synthetic-read-token"))
    .andExpect(status().isOk());

mockMvc.perform(post("/api/orders/123")
        .header("Authorization", "Bearer synthetic-read-token"))
    .andExpect(status().isForbidden());

mockMvc.perform(post("/api/orders/123")
        .header("Authorization", "Bearer synthetic-write-token"))
    .andExpect(status().isOk());
```

**Thiết kế test đúng nguyên nhân:** POST `403` có thể do CSRF (nếu bật), owner/tenant, expired token hay thiếu scope. Muốn chứng minh thiếu authority, giữ **tất cả điều kiện khác hợp lệ** và kiểm reason/handler behavior phù hợp.

### 29.3. Không dùng mỗi `@WithMockUser`

`@WithMockUser` có thể tạo sẵn SecurityContext và **bỏ qua đường Bearer token → RFC 7662 → authorities**. Nó hữu ích để test business/method authorization độc lập, nhưng phải có integration test với header Bearer thực.

### 29.4. Kiểm response status và challenge

- Token invalid/inactive → thường `401` với Bearer challenge thích hợp.
- Token active, đúng audience nhưng thiếu scope → thường `403`/`insufficient_scope`.
- AS 429/503/timeout → không cấp quyền, nhưng HTTP error type phụ thuộc exception handler đã cấu hình.
- Object/tenant deny → 403 hoặc 404 theo data disclosure policy.

Không hard-code mọi lỗi thành `403` hoặc khẳng định mọi AS outage mặc định là `503`.

## 30. Ma trận 80 trường hợp kiểm thử scope → authority

Bảng sau minh họa các tiêu chí **đầu-cuối**; từng mục cần ánh xạ tới unit test, integration test, monitoring hoặc review evidence cụ thể.

| # | Tình huống | Kết quả mong đợi |
| ---: | --- | --- |
| 1 | Token `active:true` đúng issuer/audience, scope read | Có `SCOPE_orders:read` |
| 2 | Token `active:true` đúng issuer/audience, scope write | Có `SCOPE_orders:write` |
| 3 | `scope="orders:read orders:write"` | Hai authorities riêng |
| 4 | `scope=""` | Không tự cấp authority |
| 5 | `scope` vắng mặt | Không suy full access |
| 6 | `scope="orders:read orders:read"` | Không tạo đặc quyền mới do duplicate |
| 7 | `scope="orders:reader"` | Không khớp `orders:read` |
| 8 | `scope="Orders:Read"` | Không tự lowercase |
| 9 | Scope có dấu phẩy ngoài contract | Không tự split và cấp quyền |
| 10 | `scope` có dạng map | Reject schema theo contract |
| 11 | `scope` collection do custom adapter | Chỉ chấp nhận khi contract/test hỗ trợ |
| 12 | `scope` có ký tự không được policy cho phép | Reject, không im lặng grant |
| 13 | `scope=payroll:admin` tại Orders | Không có authority payroll |
| 14 | `scope=orders:read payroll:admin` | Chỉ grant Orders theo allowlist |
| 15 | Scope hợp lệ nhưng mapper copy `ROLE_ADMIN` cũ | Test phát hiện privilege leak |
| 16 | Map `orders:read` thành `ROLE_ADMIN` | Test phải thất bại nếu không có policy |
| 17 | Mapper tự thêm `orders:write` | Test fail nếu AS không cấp write |
| 18 | Mapper tạo `SCOPE_SCOPE_orders:read` | Test bắt double prefix |
| 19 | `hasAuthority("SCOPE_orders:read")` với read token | Match |
| 20 | `hasRole("orders:read")` với read token | Không tự coi tương đương |
| 21 | `hasAnyAuthority(read,write)` với read token | Match theo OR |
| 22 | Policy yêu cầu cả read và export, chỉ có read | Deny theo AND |
| 23 | Policy yêu cầu cả read và export, có cả hai | Pass scope layer |
| 24 | `orders:write` nhưng route chỉ cần read | Không tự suy write bao hàm read |
| 25 | Wildcard `orders:*` không được định nghĩa | Không tự match `orders:read` |
| 26 | Token active có wrong issuer | Reject trước authority trust |
| 27 | Token active có wrong audience | Reject trước authority trust |
| 28 | AS không trả `iss` khi contract yêu cầu | Reject |
| 29 | AS không trả `aud` khi contract yêu cầu | Reject |
| 30 | Token multi-audience chứa Orders | Chỉ chấp nhận theo đúng AS–RS policy |
| 31 | Token multi-audience không chứa Orders | Reject |
| 32 | Token expired tại `now == exp` | Reject |
| 33 | Token `exp` quá khứ | Reject |
| 34 | `exp` sai kiểu/đơn vị | Reject hoặc chuẩn hóa theo contract, có test |
| 35 | Token revoked | Không có auth success sau enforcement window |
| 36 | HTTP 200 + `active:false` | Reject credential |
| 37 | HTTP 200 thiếu `active` | Không tạo principal |
| 38 | HTTP 200 `active:"true"` | Reject sai kiểu |
| 39 | AS HTTP 401 do RS caller secret sai | Fail closed, alert config |
| 40 | AS HTTP 403 do RS caller không có quyền | Không lộ metadata token |
| 41 | AS HTTP 429 | Không coi inactive, không grant |
| 42 | AS HTTP 503/timeout | Không grant fake authority |
| 43 | TLS AS certificate sai hostname | Không gửi credential sang peer không tin |
| 44 | AS redirect sang host lạ | Không gửi token/RS secret ra ngoài trust |
| 45 | Token không tồn tại | Không có authorities |
| 46 | Token đúng scope nhưng wrong tenant | Business authorization deny |
| 47 | Token đúng scope nhưng wrong order owner | Deny object |
| 48 | `client_id` user-supplied header | Không sửa trusted principal |
| 49 | Client Credentials token không có `sub` | Dùng workload identity khi contract cho phép |
| 50 | User token thiếu `sub` cho object-owned route | Deny nếu không có identity thay thế hợp lệ |
| 51 | `username`/email dư trong introspection | Principal projection không lộ PII |
| 52 | Full Authentication bị log | Privacy test phát hiện |
| 53 | Raw bearer token xuất hiện trong trace | Secret redaction test phát hiện |
| 54 | Token fingerprint dùng làm metric label | Privacy/cardinality test thất bại |
| 55 | Cache key là raw token | Security review/test phát hiện |
| 56 | Cache key trộn issuer A/B | Test phát hiện cross-issuer confusion |
| 57 | Cache key trộn RS caller Orders/Billing | Không reuse projected authorities |
| 58 | Cache không chứa policy version | Test invalidate khi mapper change |
| 59 | Positive cache TTL vượt `exp` | Không chấp nhận |
| 60 | Token revoke nhưng cache còn hạn | Đo lag theo approved policy |
| 61 | AS replica stale sau revoke | Đo end-to-end enforcement lag |
| 62 | AS timeout và cache hết TTL | Không dùng stale active |
| 63 | Cache HTTP 503 thành inactive | Test fail vì sai semantics |
| 64 | Negative cache bị token-random flood | Bounded size/TTL/eviction |
| 65 | Single-flight gộp cùng token | Giảm AS duplicate requests |
| 66 | 1.000 token khác nhau gây load | Rate/concurrency limits bảo vệ AS |
| 67 | mTLS token đúng scope nhưng cert sai | Reject sender binding |
| 68 | mTLS token thiếu cert | Reject trên bound route |
| 69 | DPoP token đúng scope nhưng thiếu proof | Reject |
| 70 | DPoP `ath` không khớp token | Reject |
| 71 | DPoP `jti` replay qua hai instances | Replay protection reject |
| 72 | Introspection cache hit nhưng DPoP proof sai | Reject từng request |
| 73 | Client spoof `X-Client-Cert` | Không tin public header |
| 74 | Client gửi `X-Issuer` để chọn AS | Không SSRF/token exfiltration |
| 75 | `securityMatcher` không bảo vệ Orders | Integration test phát hiện public route |
| 76 | Matcher `permitAll` bắt trước rule scope | Route coverage test phát hiện |
| 77 | `@WithMockUser` test pass nhưng introspection hỏng | Bearer E2E phát hiện |
| 78 | POST nhận 403 do CSRF thay vì scope | Test xác định đúng reason |
| 79 | Spring Boot/Security upgrade đổi scope converter | Contract/regression tests phát hiện |
| 80 | Scope mapping policy đổi nhưng cached principal cũ | Reprojection/invalidation trước khi tin quyền |

### 30.1. Những tiêu chí không thể chứng minh bằng một unit test

- **AS HTTP contract:** chỉ integration test với endpoint và RS client authentication thật hoặc stub tương đương.
- **Spring filter coverage:** phải test qua Bearer header/MockMvc hoặc real HTTP server.
- **Object/tenant authorization:** cần database policy fixtures.
- **mTLS/DPoP:** cần verified transport/proof và replay-store tests.
- **Revocation lag:** cần test end-to-end với AS state/replicas/cache.
- **Secrets/PII:** cần inspect logs/traces/APM bằng test markers.
- **Config drift:** cần runtime effective-config validation, không chỉ đọc YAML trong Git.

## 31. Gherkin: kịch bản hành vi cốt lõi

```gherkin
Feature: OAuth opaque token scope trở thành Spring GrantedAuthority

  Scenario: Token active có scope read trở thành authority tương ứng
    Given AS xác minh token T active cho orders-api
    And token T có scope orders:read
    When client gọi GET /api/orders/123 bằng T
    Then Spring có authority SCOPE_orders:read
    And request còn phải qua object ownership policy

  Scenario: Token active nhưng thiếu scope write
    Given T active, đúng issuer/audience, chưa expired
    And T chỉ có scope orders:read
    When client POST /api/orders yêu cầu orders:write
    Then Authentication thành công
    And authorization từ chối vì thiếu SCOPE_orders:write
    And response là 403 theo API contract

  Scenario: Wrong audience chặn scope dù chuỗi scope đúng
    Given T active với aud=billing-api và scope orders:read
    When client gọi Orders API bằng T
    Then token validation từ chối
    And Orders không cấp authority có hiệu lực

  Scenario: Scope gần giống không khớp
    Given AS chỉ cấp scope orders:reader
    When Orders mapper xử lý token
    Then mapper không tạo SCOPE_orders:read

  Scenario: Role của delegate không được copy vô điều kiện
    Given delegate trả SCOPE_orders:read và ROLE_ADMIN
    And policy Orders chỉ cho phép orders:read
    When wrapper map authorities
    Then principal chỉ có SCOPE_orders:read
    And không giữ ROLE_ADMIN

  Scenario: Không tự cấp write khi AS chưa cấp
    Given scope từ AS chỉ là orders:read
    When custom mapper chạy
    Then SCOPE_orders:write không xuất hiện

  Scenario: Tenant khác bị chặn dù scope đúng
    Given token có SCOPE_orders:read và thuộc tenant A
    When client đọc đơn hàng của tenant B
    Then object/tenant authorization từ chối

  Scenario: Token bị thu hồi không sinh authorities mới
    Given T đã revoked tại nguồn có thẩm quyền
    And RS không có positive cache hợp lệ
    When client gửi T tới API
    Then AS trả active=false
    And RS không tạo authenticated principal

  Scenario: AS outage không được tạo principal giả
    Given RS không có cache validation còn hạn
    And AS introspection timeout
    When client trình bày bearer token
    Then RS không tạo SCOPE_orders:read
    And business operation không chạy

  Scenario: DPoP proof sai không được vượt qua nhờ scope đúng
    Given token DPoP-bound active có SCOPE_reports:read
    And request DPoP proof có ath sai
    When RS kiểm request
    Then proof verifier từ chối dù scope hợp lệ

  Scenario: Bảo vệ token khỏi logs
    Given client gửi một synthetic bearer token
    When RS introspect rồi authorize
    Then logs không chứa raw Authorization header
    And metrics không chứa subject hoặc token ID làm label
```

Gherkin là **đặc tả hành vi**, chưa là bộ test executable nếu thiếu step definitions, fixtures, AS stub và assertions.

## 32. Case study: Orders, Billing và Reports dùng chung Authorization Server

Giả sử AS cấp opaque access tokens và cả ba RS đều dùng RFC 7662. Mỗi RS có caller credentials riêng và quyền introspection phù hợp.

| API | Audience | Scope chính | Principal cần | Kiểm thêm |
| --- | --- | --- | --- | --- |
| Orders | `orders-api` | `orders:read`, `orders:write` | Scoped `sub` | Order owner/tenant |
| Billing | `billing-api` | `payments:read`, `payments:initiate` | Client/actor reference | mTLS certificate binding và giao dịch |
| Reports | `reports-api` | `reports:read` | `client_id` workload | Quota/service-level authorization |

### 32.1. Kịch bản hợp lệ

Client gửi token Orders có `scope="orders:read"`. AS trả active true, issuer/aud/exp đúng. Orders mapper tạo `SCOPE_orders:read`. Route GET pass, domain check subject thuộc tenant/order pass → trả dữ liệu được phép.

### 32.2. Kịch bản scope không đủ

Token vẫn active với read scope nhưng client POST. Spring authentication thành công; matcher `hasAuthority("SCOPE_orders:write")` từ chối 403. Không refresh token/đổ lỗi AS nếu nguyên nhân là **thiếu grant**.

### 32.3. Kịch bản cross-audience

Token Billing có `payments:read`, trình bày tại Orders. Dù AS trả active true, Orders phải **reject sai audience**, không thử map scope Billing thành Orders role.

### 32.4. Kịch bản cache trước revoke

Token Reports active, RS cache `SCOPE_reports:read`; AS revoke token. Reports có thể tiếp tục nhìn cached active cho đến TTL được cho phép, nên phải đo revoke lag. Billing nhạy cảm hơn có thể chọn TTL thấp hơn và mTLS binding; đây là **policy vận hành**, không phải giá trị hard-coded chung.

### 32.5. Kịch bản AS lỗi

Một RS bị flood token ngẫu nhiên khiến AS chậm/429. RS không cấp principal mặc định và không bỏ scope checks. Tăng AS capacity, pre-auth rate limiting, bounded retries, concurrency limit, single-flight phù hợp. Không biến outage thành `permitAll`.

## 33. Observability: đo authority quyết định mà không lộ credential

Metrics có ích:

- `opaque_introspection_requests_total` theo caller RS và safe outcome.
- `opaque_authentication_failures_total` theo `inactive`, `wrong_audience`, `wrong_issuer`, `malformed`.
- `resource_authorization_denied_total` theo route group và `insufficient_scope`/`object_denied`.
- `introspection_latency_seconds` p50/p95/p99.
- `introspection_cache_hit_ratio`, cache TTL và eviction.
- `revocation_enforcement_lag_seconds` theo resource/region, không theo token.
- `scope_mapping_unexpected_metadata_total` theo safe field category.
- `security_policy_version` và config revision không nhạy cảm.

### 33.1. Tránh metric cardinality cao

Không đặt raw token, `sub`, `jti`, email, DPoP `jti` hoặc per-token HMAC fingerprint thành label. Những label đó vừa làm bùng nổ cardinality vừa tạo tracking/correlation handle.

### 33.2. Cần biết bị chặn ở tầng nào

`401 invalid_token` khác `403 insufficient_scope` và `403 object_denied`. Nếu dashboard gộp cả ba thành “login failed”, đội vận hành có thể yêu cầu client xin token lại trong khi vấn đề thật là thiếu scope hoặc BOLA.

### 33.3. Không log toàn bộ Authentication

`BearerTokenAuthentication` hoặc principal có thể chứa credential và metadata nhạy cảm. Chỉ log safe outcome, route template, request ID và reason enum, không serialize object.

## 34. Những anti-pattern thường gặp

| Anti-pattern | Rủi ro | Hướng khắc phục |
| --- | --- | --- |
| Dùng `active:true` như quyền đọc mọi endpoint | Bypass authorization | Scope/route/object policy |
| Dùng `hasRole("orders:read")` thay `hasAuthority("SCOPE_orders:read")` | Rule không khớp | Kiểm convention |
| Kiểm scope bằng `contains("read")` | Near-match privilege escalation | Parse exact tokens |
| Tự lowercase scope | Gộp quyền khác nhau | So khớp đúng case contract |
| Scope có dấu phẩy rồi tự split không review | Cấp quyền ngoài schema | Parse/validate theo RFC/AS profile |
| Thêm `ROLE_ADMIN` từ scope chung `admin` | Nâng quyền toàn hệ thống | Explicit resource policy |
| Copy mọi delegate authority | Giữ đặc quyền ngoài RS | Xây authorities từ allowlist |
| Prefix thành `SCOPE_SCOPE_...` | Mismatch policy | Test mapping |
| Thêm missing scope để endpoint chạy | Privilege escalation | Không cấp quyền không có grant |
| Dùng only `authenticated()` cho update endpoint | Không cần write scope | Rule rõ |
| Dùng `hasAnyAuthority` thay AND | Thiếu một scope vẫn pass | Composed policy |
| Bỏ audience vì đã có scope | Cross-resource token reuse | Aud validation |
| Tin issuer từ client header | SSRF/confusion | Trusted AS registry |
| Coi token Client Credentials như human user | Identity/ownership sai | Workload principal policy |
| Không kiểm tenant/object | BOLA/IDOR | Domain authorization |
| Cache positive qua `exp` | Token hết hạn vẫn hoạt động | TTL bound |
| Cache chung issuer/tenant/policy | Cross-context principal leak | Scoped cache namespace |
| Cache `503` như `active:false` | False inactive/outage bị che | Error taxonomy |
| Dùng stale active khi AS không có sẵn | Fail-open | Deny/unavailable |
| Bỏ `cnf` của bound token | Token replay/downgrade | Proof verification per request |
| Log full `Authentication` | Raw token/PII leak | Structured allowlist logs |
| Dùng mỗi `@WithMockUser` | Không test introspection/mapper | Bearer HTTP integration |
| 403 do CSRF bị hiểu là scope check pass | Test false confidence | Kiểm nguyên nhân |
| Custom bean không được filter chain dùng | Không có mapping dự kiến | E2E route tests |

## 35. Runbook rollout mapping scope mới

### Trước thay đổi

1. Chốt AS issuer, audience, scope contract và resource policy.
2. Kiểm `scope` thực tế từ AS-backed introspector, đúng kiểu String/collection.
3. Liệt kê toàn bộ HTTP route, method security, object/tenant policy.
4. Định nghĩa allowlist; **mapping mới không tạo quyền chưa được AS cấp**.
5. Đánh giá role conversion/wildcards, DPoP/mTLS, PII và revocation lag.
6. Chốt cache TTL, policy version và invalidation plan.

### Khi triển khai

1. Viết parser chính xác và unit tests cho case/duplicates/near-matches.
2. Đặt issuer/aud/exp validation trước khi tin authorities.
3. Xây authorities mới từ trusted scope giao với resource allowlist.
4. Không copy full principal/roles vượt phạm vi.
5. Wire đúng `OpaqueTokenIntrospector`/filter chain.
6. Ràng buộc route và method policies.
7. Bảo vệ TLS/AS credentials và secrets redaction.
8. Kiểm cache namespace và expiry.

### Trước production

1. Chạy unit tests parser/mapper.
2. Chạy AS HTTP contract test.
3. Chạy MockMvc/E2E qua Bearer header thật.
4. Test wrong audience/issuer, expired/revoked, scope missing.
5. Test 401 vs 403, ownership/tenant và CSRF interaction.
6. Test AS 429/503/timeout và không fail-open.
7. Nếu sender constrained, test DPoP proof/replay và mTLS certificate mismatch.
8. Test cache invalidation/revoke lag và anti-token-spraying.
9. Kiểm logs/metrics/APM không chứa raw token/PII.
10. Canary với monitoring false-deny, privilege-deny và rollback plan.

### Khi lỗi

Không giải quyết một chuỗi 403 bằng cách đổi `hasAuthority` thành `permitAll`. Trước tiên xác nhận token active, issuer/audience đúng, scope thực cấp, mapper/route policy và business tenant permission. Nếu có AS outage, xử lý capacity/trust/credentials mà **không cấp quyền giả**.

## 36. Checklist để kiểm tra hệ thống

### AS và token metadata

- [ ] RS chỉ tin AS/issuer đã cấu hình và xác thực introspection caller.
- [ ] `active` được kiểm đúng boolean, inactive không sinh principal.
- [ ] `aud`/`iss`/`exp` được xử lý theo AS–RS contract.
- [ ] Scope từ nguồn có thẩm quyền, không từ user-supplied header.
- [ ] Inactive/revoked/expired không được cấp authorities.
- [ ] Scope được phát hành hạn chế theo resource/least privilege.

### Spring mapping

- [ ] Scope tokens được parse chính xác, case-sensitive, không substring.
- [ ] `SCOPE_` prefix được dùng đúng một lần.
- [ ] `hasAuthority`/`hasAnyAuthority`/AND policy đúng semantics.
- [ ] Không tự đổi scope thành role admin.
- [ ] Không copy `GrantedAuthority` ngoài allowlist.
- [ ] `OAuth2AuthenticatedPrincipal` chỉ giữ metadata cần thiết.
- [ ] Client Credentials dùng workload identity thích hợp.
- [ ] Method/route matchers và multiple filter chains được kiểm.

### Authorization nghiệp vụ và binding

- [ ] Object/tenant/owner checks độc lập với scope.
- [ ] Không dùng `authenticated()` thay authority rule ở route nhạy cảm.
- [ ] Token mTLS/DPoP chỉ được dùng khi proof của request đúng.
- [ ] `cnf` không bị xóa khỏi profile yêu cầu binding.
- [ ] Replay checks không bị bypass khi introspection cache hit.

### Cache, resilience và monitoring

- [ ] Positive TTL không vượt `exp` hoặc policy.
- [ ] Cache keys cách ly issuer, RS, tenant và policy version.
- [ ] Negative cache size/TTL bounded và không cache 429/503 thành inactive.
- [ ] AS outage không tạo fake authorities hoặc dùng stale active.
- [ ] Có rate limit/concurrency/single-flight phù hợp.
- [ ] Có đo revoke enforcement lag.
- [ ] Logs/metrics/trace không lộ raw token, secret, PII.
- [ ] Test contract sau Spring Security/Boot upgrade.

## 37. Câu hỏi tự kiểm tra

1. Tại sao OAuth scope và Spring GrantedAuthority không phải cùng một kiểu dữ liệu?
2. Scope `orders:read` thường trở thành authority nào?
3. Ai là nguồn có thẩm quyền xác nhận scope của opaque token?
4. RFC 7662 có bắt buộc trường `scope` không?
5. Vì sao `active:true` chưa đồng nghĩa token được đọc mọi order?
6. Khi HTTP introspection trả 200 với `active:false`, RS có được tạo principal không?
7. `hasAuthority("SCOPE_orders:read")` và `hasRole("orders:read")` khác nhau thế nào?
8. `hasAnyAuthority` khác điều kiện cần **cả hai** authorities ra sao?
9. Vì sao `orders:reader` không được coi là `orders:read`?
10. Lowercase scope tự động có thể gây rủi ro gì?
11. Khi AS trả scopes trùng, mapper nên làm gì?
12. Vì sao không được tự tạo authority `SCOPE_orders:write` khi token chỉ có read?
13. Nếu delegate trả `ROLE_ADMIN` không có trong RS policy, có nên copy không?
14. Scope wildcard có semantics mặc định trong Spring `hasAuthority` không?
15. Token có scope Orders nhưng audience Billing thì xử lý thế nào?
16. Khi AS không trả `aud`, RS cần điều kiện nào để an toàn?
17. Token Client Credentials có nhất thiết có human `sub` không?
18. Vì sao `client_id` có thể cần cho workload quota?
19. Khi nào `sub` là metadata nhạy cảm?
20. Scope đúng nhưng order thuộc tenant khác thì phải làm gì?
21. `@PreAuthorize` có thể bị bỏ qua bởi self-invocation/proxy path nào?
22. Vì sao `@WithMockUser` không đủ chứng minh scope được tạo từ introspection?
23. Một HTTP 403 do CSRF có chứng minh insufficient_scope không?
24. Tại sao positive cache TTL phải chặn bởi `exp`?
25. Vì sao AS replica lag có thể làm revoked token còn active dù RS TTL ngắn?
26. Cache key chỉ dùng raw token có những rủi ro gì?
27. Khi policy allowlist thay đổi, cache authorities cũ cần xử lý sao?
28. AS HTTP 429 và `active:false` khác nhau thế nào?
29. Vì sao không được fail-open khi AS timeout?
30. mTLS certificate-bound token yêu cầu kiểm chứng bằng gì?
31. `cnf.jkt` có chứng minh request DPoP hiện tại hợp lệ không?
32. Khi cache token state hit, có thể bỏ DPoP proof verification không?
33. Vì sao không nên log `Authentication` toàn bộ?
34. Khi nào mapping OAuth scope thành role có thể chấp nhận được?
35. Một API cần hai scopes phải áp AND hay OR?
36. Phân biệt 401 token invalid, 403 insufficient scope, 403 object denied bằng cách nào?
37. Khi nâng Spring Security version, cần test lại thành phần nào?
38. Một triển khai scope-to-authority “đúng” cần những bằng chứng end-to-end nào?

## 38. Ghi nhớ

**Scope-to-authority mapping là phép nối giữa quyền do Authorization Server đã cấp và cơ chế phân quyền của Spring Security.** Với opaque token:

```text
Client -> Bearer opaque token
       -> Resource Server
       -> RFC 7662 introspection
       -> active/issuer/audience/expiry validation
       -> verified scope: orders:read
       -> GrantedAuthority: SCOPE_orders:read
       -> hasAuthority / @PreAuthorize
       -> owner/tenant/object authorization
```

**Không cấp scope mới trong mapper.** Mapper có thể giới hạn scope theo allowlist của RS, nhưng không được tạo quyền mà AS chưa cấp. Đừng nhầm `SCOPE_` với `ROLE_`, `hasAnyAuthority` với yêu cầu AND hoặc `orders:reader` với `orders:read`.

**Scope chỉ là một lớp bảo vệ.** Token vẫn phải active, đúng issuer/audience, chưa hết hạn/chưa bị revoke; profile mTLS/DPoP cần proof đúng request; route/method và object/tenant policy phải đạt. Introspection cache có thể stale theo TTL/revocation lag nhưng không được dùng quá hạn hoặc fail-open khi AS không khả dụng.

**Viết test chứng minh đường thật:** unit parser/mapping, AS HTTP contract, Spring Bearer filter, 401/403, object authorization, outages, replay/cache và redaction. Chỉ khi các lớp này nhất quán mới có thể coi authority được tạo từ scope là bằng chứng quyền phù hợp.

### Tài liệu chuẩn và tham khảo

- [Spring Security Reference — Servlet OAuth2 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection và ánh xạ scopes sang authorities.
- [Spring Security Reference — Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html): `AuthenticationManager`, provider, `Authentication` và `GrantedAuthority`.
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): `hasAuthority`, matchers, authorization policy.
- [Spring Security Reference — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@EnableMethodSecurity`, `@PreAuthorize`.
- [Spring Boot Reference — Spring Security](https://docs.spring.io/spring-boot/reference/web/spring-security.html): resource server integration/auto-configuration.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): `scope` semantics và scope-token syntax.
- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): `invalid_token` và `insufficient_scope`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, `scope`, response metadata và caching.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation lifecycle.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): audience/resource restriction.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): sender-constrained mTLS tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): `cnf.jkt`, proof/`jti`/`ath` và replay protection.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth security best practices.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): BOLA và kiểm quyền object-level.

*Đây là bài soạn STEP 4 của module SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN. URI, epoch, principal identifiers, Java code, TTL, policy và kiểm thử đều là ví dụ kỹ thuật; cần đối chiếu Spring Security/Javadoc đúng phiên bản, chạy integration tests với AS thử nghiệm và thực hiện Content QA chuyên môn ở STEP 6.*
