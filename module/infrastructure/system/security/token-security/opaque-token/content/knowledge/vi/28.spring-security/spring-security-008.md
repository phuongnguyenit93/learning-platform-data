# GrantedAuthority trong Spring Security: chuyển scope của opaque token thành quyền truy cập API

**`GrantedAuthority`** là một abstraction cốt lõi của **Spring Security** để biểu diễn **một quyền được gắn vào `Authentication` đã xác thực**. Một authority thường là một chuỗi, ví dụ `SCOPE_orders:read`, `SCOPE_orders:write` hoặc `ROLE_ADMIN`. Spring Security dùng những quyền này trong các rule như `hasAuthority(...)`, `hasRole(...)`, `@PreAuthorize` và `AuthorizationManager` để đưa ra quyết định tại HTTP endpoint hoặc method.

Đối với **OAuth 2.0 Resource Server dùng opaque access token**, authority thường được xây dựng **sau khi AS xác nhận token qua introspection**. Spring Security mặc định ánh xạ từng scope từ response introspection thành một `GrantedAuthority` có tiền tố **`SCOPE_`**. Ví dụ scope `orders:read` trở thành authority `SCOPE_orders:read`; **không** trở thành `ROLE_orders:read` và **không** tự cấp quyền trên mọi đơn hàng.

Bài **“GrantedAuthority”** thuộc chương **Spring Security** của module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Ta học sâu vai trò và vòng đời của authority, cách sử dụng với opaque token/introspection RFC 7662, khác biệt với JWT, cách tùy chỉnh mapper, kiểm soát issuer/audience/scope/tenant, thời hạn/thu hồi/cache, lỗi 401/403, phân quyền đối tượng và kiểm thử. Ví dụ dùng **Spring Security servlet stack hiện đại với Java**, đồng thời chỉ ra sự khác biệt khi dùng WebFlux.

> **Nguyên tắc an toàn:** **`GrantedAuthority` là biểu diễn quyền trong ứng dụng, không tự chứng minh token hợp lệ**. Chỉ tạo authorities từ **token đã được xác thực bởi nguồn tin cậy** và thêm quyền theo **chính sách có thể kiểm chứng**. Một `SCOPE_orders:read` không thay việc kiểm tra `active`, issuer, audience, expiry, tenant và quyền trên bản ghi nghiệp vụ.

## 1. Học xong bài này cần làm được gì?

1. Giải thích `GrantedAuthority`, `Authentication`, `Principal`, `SecurityContext` và mối quan hệ giữa chúng.
2. Dự đoán authority nào Spring Security tạo từ trường `scope` của introspection response.
3. Viết đúng `hasAuthority("SCOPE_...")` và hiểu khi nào `hasRole("...")` phù hợp.
4. Cấu hình Resource Server với `opaqueToken`, không nhầm sang `jwt`.
5. Tùy biến authorities an toàn với `OpaqueTokenIntrospector`/`OAuth2AuthenticatedPrincipal`.
6. Chặn tăng quyền từ metadata sai, issuer khác, audience khác và claim `roles` không được kiểm chứng.
7. Tách **coarse-grained scope authorization** khỏi **object-level authorization**.
8. Thiết kế test cho 401/403, scope mapping, revocation/cache, lỗi dependency và multi-tenant.
9. Biết giới hạn của authorities được cache, ánh xạ role và phiên bản Spring Security.

## 2. Định nghĩa `GrantedAuthority`

Interface:

```java
package org.springframework.security.core;

public interface GrantedAuthority extends java.io.Serializable {
    String getAuthority();
}
```

Đây là dạng rút gọn để minh họa API. Cài đặt thông dụng là **`SimpleGrantedAuthority`**:

```java
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

GrantedAuthority read = new SimpleGrantedAuthority("SCOPE_orders:read");
GrantedAuthority admin = new SimpleGrantedAuthority("ROLE_ADMIN");

System.out.println(read.getAuthority());  // SCOPE_orders:read
System.out.println(admin.getAuthority());  // ROLE_ADMIN
```

### Điều cần hiểu

- `GrantedAuthority` **không phải một access token**.
- `GrantedAuthority` **không phải bản ghi từ AS**; nó là quyền mà Spring Security dùng sau khi ánh xạ nguồn dữ liệu đáng tin.
- Các rule dựa trên string thường so khớp **chính xác tên authority**, gồm tiền tố và chữ hoa/thường.
- `SimpleGrantedAuthority` chỉ mang chuỗi; nó không tự xác minh issuer, scope hay quyền đối tượng.
- Một `GrantedAuthority` có thể biểu diễn scope, role hoặc quyền ứng dụng; **chuỗi không tự mang ngữ nghĩa** nếu policy không định nghĩa.
- Một implementation phức tạp có thể không trả string trực tiếp qua `getAuthority()`; khi đó rule string matching có thể không áp dụng như mong đợi và cần custom authorization logic.

**Chọn tên authority có namespace rõ ràng**, ví dụ `SCOPE_` cho OAuth scopes, `ROLE_` cho application roles, tránh tự dùng chung `ADMIN` hoặc `READ` cho các trust domains khác nhau.

## 3. Authority nằm ở đâu trong Spring Security?

Một authentication result thường có:

```text
SecurityContext
  └── Authentication
        ├── principal
        ├── credentials
        ├── details
        ├── isAuthenticated()
        └── getAuthorities()
              ├── SCOPE_orders:read
              └── SCOPE_orders:write
```

### Thành phần

| Thành phần | Ý nghĩa | Ví dụ với opaque token |
|---|---|---|
| `SecurityContextHolder` | Truy cập `SecurityContext` trong luồng xử lý được Spring quản lý | Request hiện tại |
| `SecurityContext` | Giữ `Authentication` | Authentication từ Bearer token |
| `Authentication` | Principal, credential representation, authorities và trạng thái xác thực | `BearerTokenAuthentication` theo cấu hình mặc định |
| `Principal` | Đối tượng đại diện caller đã xác thực | `OAuth2AuthenticatedPrincipal` |
| `getAuthorities()` | Tập quyền đã gắn cho caller | `SCOPE_orders:read` |
| `GrantedAuthority` | Một quyền cụ thể | `SimpleGrantedAuthority` |
| `AuthorizationManager` | Đánh giá quyền theo request hoặc method | Cho GET/POST theo scope |

**`authentication.isAuthenticated() == true` không đồng nghĩa có authority cần thiết**. Một caller có thể đã được AS xác thực nhưng chỉ có scope `orders:read`, trong khi endpoint yêu cầu `orders:write`.

### Ví dụ Java đọc authorities

```java
Authentication authentication =
    SecurityContextHolder.getContext().getAuthentication();

if (authentication != null && authentication.isAuthenticated()) {
    authentication.getAuthorities().forEach(authority ->
        System.out.println(authority.getAuthority())
    );
}
```

Đây là ví dụ học thuật. **Không in raw token, thông tin chủ thể hoặc toàn bộ `Authentication` trong production**: một authentication object có thể giữ credential và metadata nhạy cảm.

## 4. Luồng opaque token → introspection → authorities → quyết định

```mermaid
sequenceDiagram
    autonumber
    participant C as Client / BFF
    participant F as Spring Security Filter Chain (RS)
    participant P as AuthenticationProvider / Introspector
    participant A as Authorization Server
    participant Z as AuthorizationManager
    participant H as Orders Handler
    C->>F: GET /api/orders/42 + Bearer opaque-T
    F->>P: Xác thực Bearer token
    P->>A: Authenticated introspection(T)
    A-->>P: active=true, scope=orders:read, aud, exp, ...
    P->>P: Tạo OAuth2AuthenticatedPrincipal
    P->>P: Ánh xạ scope -> SCOPE_orders:read
    P-->>F: Authentication có GrantedAuthority
    F->>Z: GET route cần SCOPE_orders:read?
    Z-->>F: Cho qua coarse-grained scope
    F->>H: Xử lý request
    H->>H: Kiểm tra tenant và ownership của Order 42
    H-->>C: Response hoặc 403/404
```

Cần phân biệt **ba lớp**:

1. **Authentication:** Bearer token được giải mã/xác minh trạng thái bởi AS qua introspection. Nếu inactive → không có authentication hợp lệ.
2. **Authority mapping:** Spring tạo `GrantedAuthority` từ metadata đã xác thực.
3. **Authorization:** HTTP/method rule và business ACL quyết định request cụ thể có được xử lý không.

**Nếu introspection thất bại hoặc response không đáng tin, không được tự tạo authorities dựa trên chuỗi token**. Opaque token không tự công bố scope.

## 5. Ví dụ introspection và ánh xạ scope mặc định

AS trả:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "sub": "user-123",
  "client_id": "orders-bff",
  "scope": "orders:read orders:write",
  "aud": "https://api.example.com/orders",
  "exp": 1924992000
}
```

Với cấu hình introspection tiêu chuẩn, Resource Server có các authority scope:

```text
scope: "orders:read orders:write"

authorities liên quan scope:
  SCOPE_orders:read
  SCOPE_orders:write
```

Đây là hành vi mặc định được Spring Security mô tả trong **OAuth 2.0 Resource Server Opaque Token**. Các phiên bản mới có thể còn thêm **factor authority** hoặc authority khác vào `Authentication`; **không viết assertion “tổng số authority luôn đúng 2”** chỉ dựa trên hai scope. Hãy kiểm tra sự hiện diện/không hiện diện của **quyền liên quan nghiệp vụ**.

### Scope nào tạo authority nào?

| Response `scope` | Authority scope | Rule tương ứng |
|---|---|---|
| `orders:read` | `SCOPE_orders:read` | `hasAuthority("SCOPE_orders:read")` |
| `orders:write` | `SCOPE_orders:write` | `hasAuthority("SCOPE_orders:write")` |
| `orders:read orders:write` | Hai authority riêng | Có thể dùng `hasAnyAuthority` hoặc policy AND |
| `billing:read` | `SCOPE_billing:read` | Không mặc định đủ quyền Orders API |
| Không có scope | Không có authority scope tương ứng | Scope-protected endpoint bị chặn |
| `admin` | `SCOPE_admin` | **Không tự là `ROLE_ADMIN`** |
| `ROLE_ADMIN` trong `scope` | `SCOPE_ROLE_ADMIN` | **Không tự thành `ROLE_ADMIN`** |

**Tên scope là string do AS phát hành theo grant/policy**, thường phân cách bằng dấu cách trong introspection response theo RFC 7662. Không để client sửa `scope` từ request header rồi dùng trực tiếp tạo `SimpleGrantedAuthority`.

## 6. Phân biệt `scope`, `GrantedAuthority`, `role` và `permission`

Bốn thuật ngữ thường bị trộn lẫn:

| Thuật ngữ | Lớp | Ví dụ | Nguồn đáng tin |
|---|---|---|---|
| **OAuth scope** | AS/grant/token | `orders:read` | AS xác định và introspect |
| **GrantedAuthority** | Spring Security | `SCOPE_orders:read` | Mapper từ xác thực/policy |
| **Application role** | Ứng dụng/IdP | `ORDER_MANAGER` | Hệ thống quản lý vai trò được tin cậy |
| **Object permission/ACL** | Domain/data | User có quyền với Order 42 | Database và business policy |

**Scope** thường là quyền **coarse-grained** (loại thao tác có thể làm trên API). **Role** có thể mô tả vị trí/chức năng trong tổ chức. **Permission** có thể quyết định với từng record, tenant, action và trạng thái.

Một quản lý có authority `ROLE_ORDER_MANAGER` vẫn **không** được tự xem order của tenant khác. Một token có `SCOPE_orders:read` vẫn phải kiểm tra subject/tenant/owner theo nghiệp vụ.

## 7. `hasAuthority` và `hasRole`: khác biệt tiền tố

`hasAuthority("X")` kiểm tra có authority đúng string `X`.

`hasRole("ADMIN")` là lối viết tiện lợi cho role, mặc định tương đương kiểm tra **`ROLE_ADMIN`** (hoặc role prefix đã được cấu hình khác).

```java
// Token scope orders:read -> SCOPE_orders:read
hasAuthority("SCOPE_orders:read");  // ĐÚNG

hasAuthority("orders:read");        // Không khớp mapping mặc định
hasRole("orders:read");             // Tìm ROLE_orders:read, không khớp
hasRole("ADMIN");                   // Tìm ROLE_ADMIN, không phải SCOPE_admin
```

### Ma trận

| `Authentication#getAuthorities()` | Rule | Kết quả |
|---|---|---|
| `SCOPE_orders:read` | `hasAuthority("SCOPE_orders:read")` | Cho qua điều kiện authority |
| `SCOPE_orders:read` | `hasRole("orders:read")` | Từ chối |
| `ROLE_ADMIN` | `hasRole("ADMIN")` | Cho qua điều kiện role |
| `SCOPE_admin` | `hasRole("ADMIN")` | Từ chối |
| `SCOPE_orders:read` và `ROLE_ADMIN` | `hasAuthority("ROLE_ADMIN")` | Cho qua điều kiện role trực tiếp |
| Không có `SCOPE_orders:write` | `hasAuthority("SCOPE_orders:write")` | Từ chối |

**Không chỉ đổi `hasAuthority` thành `hasRole` vì câu chữ “quyền”.** Role prefixes có ý nghĩa riêng. Khi cần kiểm tra scope từ OAuth, **dùng `SCOPE_`** hoặc API scope-aware do phiên bản Spring Security cung cấp.

## 8. Spring Boot cấu hình opaque introspection bằng properties

Trong Spring Boot Resource Server, cấu hình điển hình:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: orders-resource-server
          client-secret: REPLACE_WITH_SECURE_INJECTION
```

**`client-id` và `client-secret` ở đây là credential để RS gọi introspection endpoint**, không phải raw access token do người dùng gửi. Trong môi trường thật, đưa secret qua secret manager/environment/configuration bảo mật, **không commit nó vào repository hoặc ghi lên logs**.

Khi Spring Boot auto-configuration được kích hoạt đúng và có dependency cần thiết, Resource Server sẽ xử lý `Authorization: Bearer ...`, gửi token tới AS theo cấu hình, nhận principal và ánh xạ scope.

### Một request minh họa

```http
GET /api/orders/42 HTTP/1.1
Host: api.example.com
Authorization: Bearer <opaque-access-token>
```

Spring Security không cần biết opaque token được tạo từ JWT, UUID hay random bytes; nó cần **AS đã được tin cậy xác minh trạng thái token** qua introspection. Tuy vậy **token chỉ hợp lệ với resource/audience và chính sách đã cấp**, không nên để auto configuration làm nguồn authorization duy nhất.

### Dependency

Với Maven/Spring Boot thường có:

```xml
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
```

Tên dependency theo Spring Boot artifact; nó khác mô-đun lõi `spring-security-oauth2-resource-server`. **Khóa phiên bản qua BOM tương thích** và kiểm tra APIs của đúng Spring Security version; không trộn API ở Spring 5/6/7 một cách ngẫu nhiên.

## 9. Cấu hình `SecurityFilterChain` dùng authorities ở HTTP layer

Ví dụ **Spring Security servlet stack hiện đại**, với HTTP routes đã được định nghĩa ở ứng dụng:

```java
import static org.springframework.http.HttpMethod.GET;
import static org.springframework.http.HttpMethod.POST;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
public class ApiSecurityConfig {

    @Bean
    SecurityFilterChain apiFilterChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(resourceServer ->
                resourceServer.opaqueToken(Customizer.withDefaults())
            );
        return http.build();
    }
}
```

**Giải thích:**

- `GET /api/orders/**` cần `SCOPE_orders:read`.
- `POST /api/orders/**` cần `SCOPE_orders:write`.
- Những route khác **bị từ chối** trong chain ví dụ (cần thiết kế riêng health/public endpoints có kiểm soát).
- `opaqueToken(...)` dùng introspection; **`jwt(...)` là nhánh khác**, không thay tương đương.
- `@EnableMethodSecurity` bật xử lý các annotation method như `@PreAuthorize`, **không có nghĩa mọi method tự được bảo vệ**.
- Nếu có nhiều `SecurityFilterChain`, thứ tự và `securityMatcher` cần được kiểm soát để không tạo đường bypass.

**Vấn đề ngoài phạm vi snippet:** CSRF/session policy cho một pure stateless API, CORS, exception handling và actuator security cần cấu hình theo kiến trúc thật. Đừng tắt CSRF tùy tiện cho cùng chain có session/cookie nếu không có threat model.

## 10. Vì sao `authenticated()` chưa đủ?

Một cấu hình tối giản thường có:

```java
http.authorizeHttpRequests(auth -> auth
    .anyRequest().authenticated());
```

Nó chỉ yêu cầu **có authentication hợp lệ**, chưa áp điều kiện scope theo endpoint. Ví dụ token `billing:read` vẫn có thể vượt rule `authenticated()` để vào Orders handler, trừ khi tầng khác từ chối.

### So sánh

| Rule | Ý nghĩa | Đủ cho Orders API có nhiều quyền? |
|---|---|---|
| `authenticated()` | Có authentication hợp lệ | Không, nếu endpoint cần scope |
| `hasAuthority("SCOPE_orders:read")` | Có quyền đọc cấp coarse-grained | Còn cần audience/tenant/ACL |
| `hasAuthority("SCOPE_orders:write")` | Có quyền ghi cấp coarse-grained | Còn cần audience/tenant/ACL |
| `hasRole("ADMIN")` | Có `ROLE_ADMIN` | Cần nguồn role đáng tin và policy |
| `denyAll()` | Không cho phép | Dùng làm default cho route không khai báo |
| `permitAll()` | Không yêu cầu authority cho route | Chỉ cho endpoint thực sự public |

**Thứ tự request matchers cũng quan trọng**: một rule rộng đặt trước rule hẹp có thể chặn luôn hoặc vô tình mở quyền cho route nhạy cảm. Luôn test những request có và không có scope ở đúng HTTP method.

## 11. Đặt rule ở HTTP layer và method layer

HTTP authorization tốt để chặn sớm, nhưng controller/service có thể được gọi từ nhiều đường khác nhau. Method security giúp tái sử dụng rule cho business operation.

### HTTP layer

```java
.requestMatchers(GET, "/api/orders/**")
    .hasAuthority("SCOPE_orders:read")
```

### Method layer

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class OrderQueryService {

    @PreAuthorize("hasAuthority('SCOPE_orders:read')")
    public OrderDto getOrder(String orderId) {
        // Phải kiểm tra business ACL hoặc gọi repository
        // đã ràng buộc subject/tenant/ownership.
        return loadAuthorizedOrder(orderId);
    }

    private OrderDto loadAuthorizedOrder(String orderId) {
        throw new UnsupportedOperationException("domain implementation");
    }
}
```

**Đoạn `loadAuthorizedOrder` chỉ là placeholder domain logic**, không phải mã production cho phép lấy order tùy ý.

### Tại sao không chỉ dùng controller?

Nếu service method được gọi qua scheduled task, message listener hoặc service khác, HTTP filter có thể không chạy trên cùng context. Method security cần policy rõ, và những luồng máy–máy phải có **identity/authorization riêng**, không tạo giả `SecurityContext` với authorities do caller tự khai.

### Cẩn trọng self-invocation

Với proxy-based method security, một method gọi `this.securedMethod()` bên trong cùng object có thể **bypass interceptor** tùy cơ chế proxy. Tránh giả định `@PreAuthorize` luôn chạy trong self-invocation; thiết kế bean boundaries/test và cân nhắc AspectJ hoặc cách bảo vệ domain khác khi cần.

## 12. `@PreAuthorize` và cách kiểm tra đồng thời nhiều quyền

`@PreAuthorize` có thể dùng Spring Expression Language trên authentication hiện hành.

```java
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
public OrderDto getOrder(String id) { ... }

@PreAuthorize("hasAuthority('SCOPE_orders:read') and hasAuthority('SCOPE_orders:export')")
public byte[] exportOrders() { ... }

@PreAuthorize("hasAnyAuthority('SCOPE_orders:read','SCOPE_orders:admin')")
public OrderDto getForApprovedRole(String id) { ... }

@PreAuthorize("hasRole('ADMIN')")
public void administerSystem() { ... }
```

Các dấu `...` là pseudocode về method bodies. Những điều kiện **AND**, **OR** cần xuất phát từ chính sách thật; đừng dùng `hasAnyAuthority` khi nghiệp vụ yêu cầu đủ hai authority.

### Kiểm tra object-level permission

```java
@PreAuthorize(
    "hasAuthority('SCOPE_orders:read') " +
    "and @orderAccess.canRead(authentication, #orderId)"
)
public OrderDto getOrder(String orderId) {
    return orderRepository.fetchVisibleOrder(orderId);
}
```

`orderAccess` là bean business policy cần kiểm tra **principal, tenant và ownership**. Không xây dựng authorization từ tên/orderId do request tự khai mà không xác thực nguồn quyền.

### Method parameter names

Biểu thức `#orderId` cần binding tên tham số khả dụng. Dự án có thể dùng compiler `-parameters` hoặc annotation hỗ trợ theo Spring; hãy test annotation thật trong build và tránh lỗi fail-open bằng một interceptor tự viết không chặt.

## 13. Truy cập `Authentication` và `OAuth2AuthenticatedPrincipal`

Với opaque token mặc định, `Authentication` thường là **`BearerTokenAuthentication`** và principal implement **`OAuth2AuthenticatedPrincipal`**. Controller có thể đọc metadata đã introspect:

```java
import java.util.List;
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CurrentPermissionsController {

    @GetMapping("/api/me/permissions")
    public List<String> permissions(Authentication authentication) {
        return authentication.getAuthorities().stream()
            .map(authority -> authority.getAuthority())
            .filter(name -> name != null && name.startsWith("SCOPE_"))
            .sorted()
            .toList();
    }

    @GetMapping("/api/me/subject")
    public String subject(BearerTokenAuthentication authentication) {
        Object sub = authentication.getTokenAttributes().get("sub");
        return sub instanceof String ? (String) sub : "";
    }
}
```

**Cảnh báo security/privacy:**

- Endpoint trên chỉ là ví dụ học tập; trong production cần quyết định có nên công bố toàn bộ scope/subject metadata không.
- `getTokenAttributes()` là metadata từ introspection, **không phải dữ liệu đã được phép công bố cho browser**. Không return nguyên map khi không cần.
- Không log `Authentication#getCredentials()` hoặc raw token.
- `sub` không nhất thiết là tên đăng nhập hoặc email. Có grant machine-to-machine mà subject khác user.
- Khi tùy biến `OpaqueTokenAuthenticationConverter`, loại Authentication cụ thể có thể thay đổi: **ưu tiên lập trình theo interface `Authentication` trừ khi contract bảo đảm type**.

## 14. `scope` đến từ đâu? Chỉ tin AS và claim đã được kiểm chứng

Trong opaque token, một request user có thể mang:

```http
GET /api/orders/42 HTTP/1.1
Authorization: Bearer opaque-T
X-Scopes: orders:read orders:write
X-Role: ADMIN
```

**`X-Scopes` và `X-Role` không phải nguồn quyền đáng tin.** User có thể tự đặt. Cách lấy authority từ header đó là **privilege escalation**.

### Đúng

```text
opaque token T
  -> fixed trusted AS introspection endpoint
  -> authenticated introspection response
  -> validate issuer/audience/exp/active/tenant contract
  -> map only approved scope/role metadata
  -> Spring GrantedAuthority
  -> authorization checks
```

### Sai

```text
opaque token T
  -> parse arbitrary token prefix / HTTP headers / query
  -> new SimpleGrantedAuthority("ROLE_ADMIN")
  -> allow
```

Với JWT, nguồn dữ liệu là **claims của JWT đã xác minh chữ ký và các ràng buộc**; với opaque token, nguồn dữ liệu chủ yếu là **introspection**. Hai trường hợp giống nhau ở bước authorization bằng authority, khác ở bước thu thập và xác minh claims.

## 15. Tùy biến authorities bằng `OpaqueTokenIntrospector`

Spring Security cung cấp interface:

```java
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
```

Đây là **hình dạng rút gọn** của API để hiểu, không phải mã định nghĩa lại interface trong ứng dụng. Cài đặt Spring cung cấp `SpringOpaqueTokenIntrospector` và các tùy chọn khác theo phiên bản.

### Cách tùy biến thường dùng

Một wrapper:

1. Gọi **delegate introspector** để xác thực token với AS trước.
2. Nhận `OAuth2AuthenticatedPrincipal` đáng tin theo chính sách.
3. Kiểm tra metadata bổ sung mà ứng dụng yêu cầu.
4. Chọn hoặc thêm **authority theo allowlist**.
5. Trả principal có authorities đã được kiểm soát.
6. Khi validation lỗi: **ném authentication exception**, không tạo principal giả “hợp lệ”.

**Không tự trả `DefaultOAuth2AuthenticatedPrincipal` với scope cấp sẵn khi introspection bị timeout**. Làm vậy biến lỗi dependency thành auth bypass.

## 16. Ví dụ custom introspector: giữ scope, thêm quyền theo allowlist

Ví dụ Java minh họa cách lấy **scope authorities hiện có** và chỉ thêm quyền nghiệp vụ nếu có một claim **được AS phát hành và hệ thống đã thống nhất**.

```java
import java.util.LinkedHashSet;
import java.util.Set;

import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class OrdersAuthorityIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;

    public OrdersAuthorityIntrospector(OpaqueTokenIntrospector delegate) {
        this.delegate = delegate;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);

        Set<GrantedAuthority> authorities =
            new LinkedHashSet<>(principal.getAuthorities());

        // "app_role" là extension claim được AS xác thực theo hợp đồng.
        // Không lấy từ header/body do request tự khai.
        Object appRole = principal.getAttribute("app_role");

        if ("order_auditor".equals(appRole)) {
            authorities.add(
                new SimpleGrantedAuthority("ROLE_ORDER_AUDITOR"));
        }

        return new DefaultOAuth2AuthenticatedPrincipal(
            principal.getName(),
            principal.getAttributes(),
            authorities
        );
    }
}
```

**Tại sao dùng allowlist?** Vì `app_role` có thể bị cấu hình sai, hoặc AS trả một giá trị lạ. Câu lệnh kiểu:

```java
new SimpleGrantedAuthority("ROLE_" + principal.getAttribute("role"))
```

**không an toàn nếu không có contract, issuer/tenant binding và mapping policy**. Một claim `role=superadmin` không được phép tự động cấp `ROLE_SUPERADMIN` chỉ vì nó tồn tại.

### Điểm cần bổ sung trước production

- Validate issuer/audience/expiry/tenant trước khi thêm authority.
- Xác nhận `app_role` thực sự do **AS được tin cậy** phát hành và phù hợp grant/client.
- Định nghĩa scope mà role được phép bổ sung, tránh role rộng hơn quyền được cấp.
- Không thêm role chỉ vì subject string khớp một pattern.
- Đối với nhiều tenant, role cần gắn tenant context; một `ROLE_ORDER_AUDITOR` không tự áp dụng toàn bộ tenants.
- Có test cho claim null, sai type, unknown role và role thuộc issuer khác.

## 17. Tạo `OpaqueTokenIntrospector` bean và kết nối wrapper

Ví dụ với Spring Security builder hiện hành:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
public class OpaqueIntrospectionConfig {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
            IntrospectionSettings settings) {

        OpaqueTokenIntrospector delegate =
            SpringOpaqueTokenIntrospector
                .withIntrospectionUri(settings.uri())
                .clientId(settings.clientId())
                .clientSecret(settings.clientSecret())
                .build();

        return new OrdersAuthorityIntrospector(delegate);
    }
}
```

`IntrospectionSettings` là **configuration record/class nội bộ giả định** đã được bind từ secret/config hợp lệ; triển khai thực tế phải khai báo class và binding phù hợp. Đừng đưa secret trực tiếp vào code hoặc commit nó vào repository.

### Một lưu ý auto-configuration

Nếu Spring Boot tạo `OpaqueTokenIntrospector` từ `spring.security.oauth2.resourceserver.opaquetoken`, việc khai báo **custom bean** sẽ thay thế đường auto-config ở những cấu hình liên quan. Phải bảo đảm custom bean vẫn **xác thực token qua AS thật**, có timeout/TLS, và test đầy đủ.

**Không dùng custom introspector chỉ để cấp quyền** rồi quên gọi delegate. Cũng không tự nhận `active:true` từ cache không có nguồn đáng tin.

## 18. Kiểm tra issuer và audience trước khi diễn giải authorities

**Default scope mapping không phải một policy cross-resource đầy đủ.** Nếu AS trả `active:true` cho token dành cho Billing API, Orders API cần xác minh audience theo hợp đồng. Nếu nhiều AS/tenant, cần trust boundary rõ ràng.

Một response:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/orders"],
  "scope": "orders:read",
  "sub": "user-123",
  "tenant_id": "tenant-a"
}
```

### Bất biến

```text
grant authorities only if:
  introspection_result_is_trusted
  AND token_is_active
  AND issuer_context_is_expected
  AND audience_contains_this_resource
  AND token_not_expired
  AND tenant_binding_is_valid
  AND sender_proof_is_valid_when_required
```

**RFC 7662 không bắt buộc tất cả các trường `iss`, `aud`, `exp`, `tenant_id`.** Vì vậy hãy đặt contract AS–RS: metadata nào được trả và biến thể nào được chấp nhận. Nếu API yêu cầu `aud` mà response không có, không suy “token dùng mọi resource”.

### Ví dụ helper kiểm tra audience

```java
import java.util.Collection;

static boolean audienceContains(Object aud, String expected) {
    if (aud instanceof String one) {
        return expected.equals(one);
    }
    if (aud instanceof Collection<?> multiple) {
        return multiple.stream().anyMatch(expected::equals);
    }
    return false;
}
```

Dữ liệu JSON may be normalized khác nhau ở introspection implementation; code trên chỉ chấp nhận `String` hoặc `Collection` theo contract, **không cast mù hoặc mặc định allow**.

## 19. Wrapper introspector kiểm tra metadata bắt buộc

Nếu AS contract quy định `iss` và `aud` luôn có, có thể tạo wrapper trước khi ánh xạ role:

```java
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class ResourcePolicyIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedIssuer;
    private final String expectedAudience;

    public ResourcePolicyIntrospector(
            OpaqueTokenIntrospector delegate,
            String expectedIssuer,
            String expectedAudience) {
        this.delegate = delegate;
        this.expectedIssuer = expectedIssuer;
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal principal =
            delegate.introspect(token); // AS đã được xác thực trước

        Object issuer = principal.getAttribute("iss");
        Object audience = principal.getAttribute("aud");

        // Contract của ví dụ yêu cầu iss là String chính xác.
        if (!(issuer instanceof String)
                || !expectedIssuer.equals(issuer)) {
            throw new BadOpaqueTokenException(
                "Token issuer does not match resource policy");
        }
        if (!audienceContains(audience, expectedAudience)) {
            throw new BadOpaqueTokenException(
                "Token audience does not match resource policy");
        }
        return principal;
    }

    private static boolean audienceContains(Object aud, String expected) {
        if (aud instanceof String one) return expected.equals(one);
        if (aud instanceof java.util.Collection<?> multiple) {
            return multiple.stream().anyMatch(expected::equals);
        }
        return false;
    }
}
```

**Lưu ý kỹ thuật:** Exception message không nên chứa raw token hoặc metadata nhạy cảm. Cần kiểm soát cách Spring/framework ánh xạ exception thành HTTP 401 và logs.

**Giới hạn ví dụ:** Nó chưa tự kiểm tra mọi chi tiết của `exp`, `nbf`, tenant, client/grant state, sender proof, và không thay việc AS kiểm tra `active`. Những policy này phải được xác nhận bằng integration tests. Nếu AS **không gửi `iss`** theo contract, thay bước so claim bằng trust anchor AS được cấu hình/verified; không giả định issuer metadata là bắt buộc theo RFC.

## 20. Tùy biến mapping khi AS dùng trường khác `scope`

Một AS có thể trả **extension claim** như `permissions`, `roles` hoặc `entitlements`, nhưng đây **không phải trường scope chuẩn của RFC 7662**. Mỗi claim cần contract rõ ràng.

### Ví dụ policy mapping

| AS extension claim | Kiểu kỳ vọng | Authority được phép tạo |
|---|---|---|
| `app_role="order_auditor"` | String | `ROLE_ORDER_AUDITOR` |
| `permissions=["order.export"]` | List of allowlisted strings | `PERM_order.export` |
| `tenant_roles={"tenant-a":["viewer"]}` | Map (schema riêng) | **Không tạo global `ROLE_VIEWER`**; dùng tenant-aware policy |
| `is_admin=true` | Boolean | **Không tự tạo `ROLE_ADMIN`** nếu không có policy/nguồn tin cậy |
| `scope="orders:read"` | OAuth scope string | `SCOPE_orders:read` theo mapping chuẩn |

### Quy tắc an toàn

1. Extension claim phải đến từ **AS tin cậy**, được xác nhận ở introspection.
2. Schema/kiểu dữ liệu rõ, versioned và có allowlist.
3. Không tùy tiện đổi vai trò toàn cục từ một role gắn **tenant**.
4. Không làm mapping thành **superuser** dựa trên field do caller sửa được.
5. Nếu dùng scope để suy role, phải có quy tắc tối thiểu và không mở quyền ngoài scope.
6. Xử lý unknown/invalid/empty claim bằng **no extra authority**, không default admin.
7. Audit các thay đổi mapping (source/version), nhưng **không log raw token**.
8. Test security cho claim có Unicode/case variants, dữ liệu cực dài và nested claims.

## 21. `OpaqueTokenAuthenticationConverter` có vai trò gì?

Spring Security cũng có **`OpaqueTokenAuthenticationConverter`** để **chuyển kết quả introspection đã thành công thành `Authentication`**. Nó khác `OpaqueTokenIntrospector`:

| Extension point | Input | Output | Dùng khi nào? |
|---|---|---|---|
| `OpaqueTokenIntrospector` | Raw token | `OAuth2AuthenticatedPrincipal` đã xác minh | Xác minh token, bổ sung/check metadata, authorities của principal |
| `OpaqueTokenAuthenticationConverter` | Token string + authenticated principal | `Authentication` | Muốn đổi cách tạo authentication, authorities/identity/credential representation |
| `AuthorizationManager` | Authentication + secured context | Authorization decision | Xác định request/method có được thực hiện không |
| `PermissionEvaluator`/domain policy | Principal + domain object | Object-level authorization | Quyền trên order/tenant/case cụ thể |

API chính theo Javadoc:

```java
Authentication convert(
    String introspectedToken,
    OAuth2AuthenticatedPrincipal authenticatedPrincipal
);
```

**Chỉ gọi converter sau khi introspection thành công theo pipeline**. Nếu custom converter bỏ qua kết quả và cấp `ROLE_ADMIN` hoặc trả Authentication `authenticated=true` cho token invalid, đó là một lỗi nghiêm trọng.

### Chọn extension point thế nào?

- Chỉ thêm `ROLE_ORDER_AUDITOR` dựa trên trusted principal? **Wrapper `OpaqueTokenIntrospector`** thường đơn giản hơn.
- Cần một subtype Authentication đặc thù, principal format khác, credential representation đặc biệt? Cân nhắc **converter** và test kỹ các tích hợp.
- Cần kiểm tra tenant, scope + owner order? Dùng **AuthorizationManager/business policy**, không nhồi mọi ACL vào authority lúc xác thực.
- Cần đổi 401 thành 403? Xác định lớp lỗi trước; **không sử dụng converter để ngụy tạo token hợp lệ**.

**Lưu ý phiên bản:** DSL và cách đăng ký converter có thể thay đổi theo Spring Security release; kiểm tra Javadoc/version của dự án trước khi wiring. Không dùng snippets Spring Security 5 cũ dựa trên `WebSecurityConfigurerAdapter` trong dự án Spring Security hiện đại.

## 22. Không biến scope thành role có quyền cao hơn

Một anti-pattern:

```java
// KHÔNG AN TOÀN nếu scope mapping không có chính sách đã kiểm chứng:
if (scopes.contains("admin")) {
    authorities.add(new SimpleGrantedAuthority("ROLE_SUPERADMIN"));
}
```

Vấn đề:

- Scope `admin` có thể chỉ là quyền quản trị **một API cụ thể**, không phải global superadmin.
- Một client từ issuer khác có scope trùng tên.
- Một token với audience Billing có thể chứa scope `admin` nhưng không dành cho Orders API.
- User thuộc tenant A có thể bị cấp quyền toàn hệ thống.
- Mapping thay đổi theo release có thể tăng quyền ngoài sự đồng ý ban đầu.

### Mô hình tốt hơn

```text
(issuer, client_id, audience, tenant, scope)
  -> trusted policy mapping
  -> limited application authority for a specific context
```

Thậm chí nên **không tạo `ROLE_...`** nếu policy authorization có thể kiểm tra trực tiếp `SCOPE_...` + tenant/ACL. Ít mapping hơn thường dễ audit hơn.

## 23. Namespace và multi-tenant isolation

Giả sử hai tenant dùng cùng API Orders:

```text
Token A:
  iss = https://auth-a.example.com
  tenant = tenant-a
  scope = orders:read
  aud = orders-api

Token B:
  iss = https://auth-b.example.com
  tenant = tenant-b
  scope = orders:read
  aud = orders-api
```

Cả hai có thể được ánh xạ thành **`SCOPE_orders:read`**. Điều này **không có nghĩa** token A được đọc dữ liệu tenant B.

### Kiểm tra ít nhất ba cấp

1. **Issuer/trust domain:** Token được AS thuộc allowlist xác minh.
2. **Audience/resource:** Token được cấp cho RS này.
3. **Tenant/object ACL:** Tài nguyên thuộc tenant/subject mà principal có quyền.

### Vì sao không đặt tenant trong authority string?

Một số hệ thống có thể tạo `TENANT_tenant-a` nhưng như vậy vẫn cần kiểm tra binding, role change và object ownership. Với hàng nghìn tenant, authority explosion làm Authentication lớn và mapping khó quản lý. Cân nhắc để tenant/subject ở **trusted principal attributes** và kiểm tra bằng **domain authorization service**.

### Cẩn trọng multi-AS

Opaque token không tự báo issuer đáng tin từ chuỗi. **Không nhận `X-Issuer` hoặc URL introspection do caller tùy ý chọn**, vì có thể gây SSRF, rò token/RS credential và chấp nhận `active:true` giả. Strategy route phải từ cấu hình/trust anchor đáng tin, trước khi mapping authorities.

## 24. Scope authorization khác object-level ACL

Đây là lỗi quan trọng hơn cú pháp `hasAuthority`.

```text
Token:
  SCOPE_orders:read
  sub=user-123
  tenant=tenant-a

Request:
  GET /api/orders/987

Order 987:
  owner=user-999
  tenant=tenant-b
```

HTTP rule `hasAuthority("SCOPE_orders:read")` có thể **cho qua bước coarse-grained**, nhưng **phải từ chối truy cập Order 987**.

### Ví dụ domain policy

```java
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Component;

@Component("orderAccess")
public class OrderAccessPolicy {

    private final OrderRepository orders;

    public OrderAccessPolicy(OrderRepository orders) {
        this.orders = orders;
    }

    public boolean canRead(Authentication auth, String orderId) {
        if (auth == null || !auth.isAuthenticated()) return false;

        // Pseudocode domain APIs: get trusted tenant and subject identity.
        String tenantId = PrincipalContext.trustedTenant(auth);
        String subjectId = PrincipalContext.trustedSubject(auth);

        if (tenantId == null || subjectId == null) return false;

        return orders.existsAuthorizedForSubjectAndTenant(
            orderId, subjectId, tenantId);
    }
}
```

`OrderRepository` và `PrincipalContext` là **giả định thuộc domain**, không phải Spring-provided types; phải implement query an toàn, tenant isolation và fail closed. Không tin tenant từ path/query header nếu nó không khớp principal.

### Vì sao cần authorization tại tầng dữ liệu?

Đối với list endpoints, nếu query lấy toàn bộ order rồi filter ở UI, record khác tenant vẫn có thể lộ qua counts, pagination hoặc logs. Policy nên được áp tại query hoặc service phía server.

## 25. Thời hạn và thu hồi: authority không có lifetime độc lập

Giả sử AS cấp token T:

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "exp": 1924992000
}
```

Spring ánh xạ thành `SCOPE_orders:read`. Nhưng **authority này không tự hết hạn sau một phút**. Nó tồn tại trong authentication result tại thời điểm xác thực. Sự hợp lệ của một **request mới** phụ thuộc token có còn được xác minh theo AS/cache policy hay không.

### Những trường hợp

| Sự kiện | Token state | Rủi ro nếu chỉ nhìn authority |
|---|---|---|
| Token hết hạn | Không còn active theo AS | RS vẫn dùng authentication cũ/cache quá TTL |
| Token bị revoke | AS đánh dấu inactive | RS giữ positive cache cũ |
| Grant bị revoke | Có thể cascade token state | RS không kiểm tra lại |
| Scope bị thu hẹp ở grant mới | Token cũ có thể còn quyền theo policy | Mapping/cache không cập nhật tức thời |
| User bị mất role tại IdP | Token hiện tại có claim cũ | Local role cache không thấy thay đổi |
| Tenant membership bị thu hồi | Domain policy đã đổi | `SCOPE_orders:read` vẫn có |
| AS introspection outage | Không biết token state mới | RS fail-open bằng cached/forged authorities |

**Không cố giải quyết revocation chỉ bằng xóa `SimpleGrantedAuthority` khỏi một object Authentication cũ**. Cần quản lý token state, cache và quyền domain theo đúng trust model.

## 26. Cache introspection và authority freshness

Opaque token có lợi thế là RS có thể hỏi AS về trạng thái mỗi lần, nhưng chi phí network/DB có thể cao. Vì vậy một số kiến trúc dùng cache kết quả introspection.

### Hai dữ liệu nên phân biệt

1. **Introspection result:** `active`, scope, client, sub, audience, expiration, sender-binding metadata.
2. **Authorization decision:** một request cụ thể có được dùng API/order/tenant không.

Có thể cache introspection hợp lệ với TTL chính sách, nhưng **không phải mọi authorization decision đều cache cùng TTL**.

### TTL an toàn khi có `exp`

```text
remaining = exp_seconds - now_seconds

positive_ttl = max(0, min(
    configured_max_ttl,
    remaining - safety_margin
))
```

**Không dùng cached `active:true` sau `exp`**. Nếu AS không công bố `exp`, dùng policy rõ và TTL bảo thủ; không tự suy token còn hạn lâu.

### Authority mapping và cache

- Cache có thể giữ **raw verified introspection metadata** rồi map authority theo **policy version hiện hành**.
- Nếu cache luôn giữ `Authentication`/authorities, đổi role mapping policy có thể không áp dụng ngay.
- Cache key cần ngữ cảnh issuer, RS identity, tenant/audience khi response phụ thuộc caller; không dùng token string làm key dễ lộ.
- Không cache timeout/AS 5xx thành `active:false` đã xác minh.
- Event revocation có thể invalidate cache nhanh hơn TTL nhưng cần quyền tin cậy/idempotency.
- Mỗi request với sender-constrained token vẫn phải kiểm tra proof, ngay cả khi introspection cache hit.

### Ví dụ timeline

```text
10:00:00  T active, scope=orders:read; RS cache 30s
10:00:08  AS revoke T
10:00:15  RS có thể còn dùng cached authority theo policy
10:00:30  Cache hết hạn; introspection lại -> active:false
```

**Đừng ghi “revoke thành công nên authority biến mất tức thời”** khi hệ thống có positive cache. Phải định nghĩa và đo **revocation enforcement SLO** tại RS.

## 27. Khi AS không trả lời: 401, 403 hay 503?

Một thiết kế đúng phân biệt **authn**, **authz** và **dependency failure**:

| Tình huống | Phân loại | Kết quả điển hình |
|---|---|---|
| Không có Bearer token, endpoint bảo vệ | Chưa xác thực | 401 với Bearer challenge |
| Access token không active/expired/revoked | Xác thực không hợp lệ | 401 `invalid_token` |
| Token active nhưng không có `SCOPE_orders:write` | Xác thực được nhưng thiếu authority | 403 `insufficient_scope` khi phù hợp |
| Token có scope nhưng sai audience | Token không hợp lệ với resource | Từ chối, thường 401 theo policy |
| Token đúng scope nhưng order khác tenant | Thiếu quyền đối tượng | 403/404 theo policy |
| AS introspection timeout, không cache còn hạn | Không có kết luận | **Fail closed**, có thể 503 |
| AS trả malformed JSON | Lỗi protocol/trust | Không cấp quyền |
| Credential để RS introspect bị sai | Lỗi kết nối RS–AS | Không mặc định kết luận user token hết hạn |
| Token bị mTLS/DPoP proof mismatch | Sender authentication/binding sai | Từ chối, thường 401 theo profile |

**Spring Security default exception handling có thể không tự trả đúng mọi mã 503 theo nhu cầu hệ thống.** Muốn phân biệt outage vs invalid token ở HTTP contract, cần handler/exception strategy riêng đã được kiểm thử, **không can thiệp bằng cách đánh dấu token “valid”**.

### Response `insufficient_scope`

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope"
Content-Type: application/json

{"error":"insufficient_scope"}
```

Mã lỗi/headers cần tuân RFC 6750 và Spring Security version/configuration. Đừng phản chiếu toàn bộ scope nội bộ, raw token hoặc introspection response vào body.

## 28. Các lỗi phổ biến khi dùng authorities

| Sai lầm | Hậu quả | Hướng sửa |
|---|---|---|
| `hasRole("orders:read")` cho OAuth scope | Luôn deny hoặc sai khi có role trùng | `hasAuthority("SCOPE_orders:read")` |
| `hasAuthority("orders:read")` với mapping mặc định | Không khớp | Dùng `SCOPE_` |
| Coi `SCOPE_admin` là `ROLE_ADMIN` | Tăng quyền/nhầm namespace | Tách scope và role |
| Map mọi `role` claim thành `ROLE_...` | Claim lạ tạo quyền bất ngờ | Allowlist + AS trust + tenant context |
| Tạo authority từ header `X-Role` | Attacker tự cấp quyền | Không tin client input |
| Chỉ có `authenticated()` ở mọi route | Thiếu scope enforcement | Route/method-specific authorization |
| Cho phép chỉ vì `active:true` | Bỏ aud/scope/ACL | Validate đủ metadata và domain |
| Không kiểm tra issuer/audience | Token của RS khác dùng được | Strict resource policy |
| Role toàn cục cho tenant-scoped user | Cross-tenant access | Tenant-aware policy |
| Cache `Authentication` vô hạn | Revoke/scope change chậm hoặc không áp | TTL, invalidation, freshness |
| Fail-open khi introspection 5xx | Truy cập không cần token hợp lệ | Fail closed |
| Method annotation không bật/không được proxy | Rule không chạy | `@EnableMethodSecurity` + integration tests |
| Log `Authentication`/token attributes | Rò token/PII/permission metadata | Structured safe audit |
| Mọi service dùng cùng introspection credential | Blast radius lớn | Least privilege per RS |
| Chỉ test `@WithMockUser` | Không kiểm tra opaque token mapping thực | Mock introspector + integration tests |
| Suy authorities phải luôn đúng N phần tử | Phiên bản thêm factor/infra authorities | Test đúng business authority names |
| Dùng JWT converter cho opaque token | Converter không chạy như mong đợi | Đúng extension point của opaque |

**Bài học:** Quyền sai có thể tạo **false denial** (401/403 vô cớ) hoặc **privilege escalation**. Những ca “test thành công có scope” cần đi kèm test **không có scope/sai issuer/sai tenant**.

## 29. `@WithMockUser`, `opaqueToken()` và mock introspector kiểm thử khác nhau

Spring Security Test cung cấp những cách kiểm thử ở các lớp khác nhau:

### `@WithMockUser`

Tạo mock authentication với username/roles đã chỉ định. Phù hợp kiểm tra method/role policy đơn giản, **không mô phỏng introspection thật**.

```java
@WithMockUser(authorities = "SCOPE_orders:read")
@Test
void methodRequiresReadScope() {
    // Test một secured method trong Spring test context.
}
```

### `opaqueToken()` trong MockMvc

Spring Security Test có request post-processor để tạo authentication như thể token đã được kiểm tra. Phù hợp kiểm tra **authorities và authorization rules**, không tự gọi AS.

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

class OrdersApiAuthorizationTests {

    @Autowired MockMvc mockMvc;

    @Test
    void allowsReadScope() throws Exception {
        mockMvc.perform(get("/api/orders/42")
                .with(opaqueToken().authorities(
                    new SimpleGrantedAuthority("SCOPE_orders:read")
                )))
            .andExpect(status().isOk());
    }
}
```

**Đoạn test trên cần test context/controller/fixture** có Order 42 đọc được. Nếu không có controller hoặc domain ACL không cho phép, expected 200 không phù hợp. Import static và dependency `spring-security-test` cần được cấu hình theo project.

### Mock `OpaqueTokenIntrospector`

Để kiểm tra filter/provider **thực sự gọi introspector**, cấu hình test-specific introspector giả và gửi header `Authorization: Bearer T`. Phải kiểm tra:

- `active:true` + scope → authorities và 200/403 tùy rule.
- `active:false` → 401, không tạo authentication hợp lệ.
- Timeout/exception → không 200; handler phân loại dependency.
- Audience/issuer sai → reject.
- Không gửi raw token vào test failure logs.

**Không khẳng định `opaqueToken()` đã kiểm tra kết nối AS/TLS hoặc custom introspector**. Nó nhằm **mô phỏng authentication** cho phần authorization.

## 30. Test mapping với fake principal đáng tin trong unit test

Một unit test có thể tạo principal với trusted attributes và scope authorities để kiểm tra **wrapper**. Ví dụ:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.when;

import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class OrdersAuthorityIntrospectorTest {

    @Test
    void addsOnlyApprovedRole() {
        OAuth2AuthenticatedPrincipal verifiedPrincipal =
            new DefaultOAuth2AuthenticatedPrincipal(
                "subject-1",
                Map.of("sub", "subject-1", "app_role", "order_auditor"),
                List.of(new SimpleGrantedAuthority("SCOPE_orders:read"))
            );

        OpaqueTokenIntrospector delegate = token -> verifiedPrincipal;
        OpaqueTokenIntrospector wrapper =
            new OrdersAuthorityIntrospector(delegate);

        OAuth2AuthenticatedPrincipal result =
            wrapper.introspect("opaque-test-token");

        assertThat(result.getAuthorities())
            .extracting(authority -> authority.getAuthority())
            .contains("SCOPE_orders:read", "ROLE_ORDER_AUDITOR")
            .doesNotContain("ROLE_SUPERADMIN");
    }
}
```

**Đây là unit test cho mapping, không xác thực token thật**. Delegate giả trả principal luôn; production delegate phải introspect qua AS và kiểm tra token. Cần thêm test âm `app_role=superadmin`, thiếu role và null/sai type.

### Vì sao test “mình tự tạo SimpleGrantedAuthority” chưa đủ?

Vì lỗi thật có thể ở **cách lấy claim `scope` từ AS**, cách parse `active`, caching, hostname/issuer, audience hoặc injection vào `SecurityContext`. Test mapping riêng phải đi kèm test **end-to-end filter + AS stub** và security integration.

## 31. Kiểm thử theo ma trận 64 trường hợp

Các trường hợp dưới đây được phân nhóm theo **mapping, HTTP/method authorization, issuer/audience, tenant, lỗi phụ thuộc và vận hành**. Một số kết quả phụ thuộc policy cụ thể; phải ghi hợp đồng trước khi assert.

| # | Tình huống | Expected |
|---:|---|---|
| 1 | Introspection `active:true`, `scope=orders:read` | Có `SCOPE_orders:read` |
| 2 | `scope=orders:read orders:write` | Có hai scope authorities tương ứng |
| 3 | Không có `scope` | Không tạo `SCOPE_orders:read` mặc định |
| 4 | Scope không liên quan `billing:read` | Không có quyền Orders |
| 5 | Scope string `admin` | Không tự có `ROLE_ADMIN` |
| 6 | Scope string `ROLE_ADMIN` | Không tự có `ROLE_ADMIN` (mặc định `SCOPE_ROLE_ADMIN`) |
| 7 | HTTP GET có `SCOPE_orders:read` | Qua coarse-grained rule |
| 8 | HTTP GET thiếu `SCOPE_orders:read` | 403 khi authenticated |
| 9 | HTTP POST có `SCOPE_orders:write` | Qua coarse-grained rule |
| 10 | HTTP POST chỉ có `SCOPE_orders:read` | 403 |
| 11 | `hasRole("orders:read")` khi chỉ có `SCOPE_orders:read` | Không khớp |
| 12 | `hasAuthority("orders:read")` khi chỉ có `SCOPE_orders:read` | Không khớp |
| 13 | `ROLE_ADMIN` và `hasRole("ADMIN")` | Khớp nếu role prefix mặc định |
| 14 | `SCOPE_admin` và `hasRole("ADMIN")` | Không khớp |
| 15 | Không có Bearer token | 401 cho protected route |
| 16 | Malformed Bearer token | Không tạo Authentication hợp lệ |
| 17 | Introspection `active:false` | 401, không có business side effect |
| 18 | Token hết hạn | Không cấp quyền |
| 19 | Token revoked | Không cấp quyền theo AS/cache SLO |
| 20 | Token active nhưng issuer sai | Từ chối theo trust policy |
| 21 | Token active nhưng audience Billing | Orders API từ chối |
| 22 | Token active nhưng audience thiếu theo contract | Không tự cho phép |
| 23 | Token active nhưng `exp` thiếu theo required contract | Không cho phép hoặc xử lý theo profile đã thỏa thuận |
| 24 | Token đúng audience/scope, tenant khác | Chặn bởi tenant/domain policy |
| 25 | Token đúng scope nhưng order của user khác | Chặn bởi ACL |
| 26 | Header `X-Role=ADMIN` do client gửi | Không có role tương ứng |
| 27 | Header `X-Scope=orders:write` do client gửi | Không có write authority |
| 28 | `app_role=order_auditor` từ trusted AS | Chỉ thêm `ROLE_ORDER_AUDITOR` theo policy |
| 29 | `app_role=superadmin` lạ | Không thêm superadmin |
| 30 | `app_role` thiếu/null | Không thêm role |
| 31 | `app_role` là list/object thay String | Không tạo role trái schema |
| 32 | Một token từ issuer khác có cùng role text | Không nhận mapping nếu issuer chưa được tin |
| 33 | Mapper vô tình bỏ các scope authorities ban đầu | Test fail cho quyền hợp lệ |
| 34 | Mapper tự bổ sung `ROLE_ADMIN` khi introspection timeout | Test security fail |
| 35 | Rule scope được cấu hình sau catch-all `permitAll` | Test phát hiện bypass |
| 36 | Endpoint không nằm trong route allowlist | Default deny theo SecurityFilterChain |
| 37 | `@PreAuthorize` hoạt động ở service method | Enforce authority |
| 38 | `@EnableMethodSecurity` bị bỏ | Test phát hiện annotation không được áp |
| 39 | Self-invocation bỏ qua interceptor | Test phát hiện đường bypass |
| 40 | `@WithMockUser` pass nhưng AS stub inactive | Integration test bắt lỗi |
| 41 | `opaqueToken()` test pass nhưng introspection URL sai | Integration test bắt lỗi cấu hình |
| 42 | Credential RS gọi AS bị lộ/đổi | Caller authentication và secret rotation |
| 43 | AS timeout khi cache miss | Fail closed; có thể 503 |
| 44 | AS 503 khi cache miss | Fail closed |
| 45 | AS response `active:"true"` kiểu string | Không chấp nhận |
| 46 | AS response thiếu `active` | Không cấp quyền |
| 47 | AS response có `scope` lạ/cực dài | Parser/mapping hạn chế theo contract |
| 48 | AS response có authority từ custom claim không allowlisted | Không cấp quyền mới |
| 49 | Positive cache quá `exp` | Không dùng để authorize |
| 50 | Cache còn `active:true` sau revoke | Đo enforcement lag và policy |
| 51 | Cache trả kết quả issuer/tenant khác | Không cho phép |
| 52 | Policy mapping đổi, Authentication cache cũ | Invalidate/version đúng |
| 53 | Token mTLS-bound dùng cert không khớp `cnf` | Từ chối |
| 54 | Token DPoP-bound không có proof | Từ chối |
| 55 | RS introspection caller không có quyền xem token | Không tin response hoặc cấp quyền |
| 56 | `BearerTokenAuthentication` chứa metadata nhạy cảm | Không trả/log toàn bộ |
| 57 | `Authentication#getAuthorities()` có thêm factor authority | Test không giả định chỉ N authorities |
| 58 | Role mapping nâng quyền trên scope hẹp | Test fail khi vượt policy |
| 59 | Cross-tenant query response/pagination | Không lộ dữ liệu |
| 60 | Token của Orders dùng ở Audit API | Từ chối sai audience |
| 61 | GET có authority nhưng DB resource inactive | Domain deny theo policy |
| 62 | Controller trả 200 khi method security chưa chạy | Test fail |
| 63 | 401/403 exception handler log raw Authorization | Redaction kiểm tra |
| 64 | Introspection AS hồi phục sau outage | Từ chối cache stale, xác minh lại đúng |

**Đừng viết tất cả trường hợp expected 200/401 chỉ theo scope**: kết quả cuối phụ thuộc **issuer/audience/ACL và thời điểm token**. Test đơn vị authority và test end-to-end business access nên tách rõ.

## 32. Test 401 và 403: hai thất bại không giống nhau

Giả sử:

- `GET /api/orders/42` yêu cầu `SCOPE_orders:read`.
- Client gửi token không hợp lệ hoặc bị thu hồi.
- Client thứ hai có token hợp lệ nhưng chỉ có `SCOPE_orders:write`.

### Kỳ vọng

```text
Case A:
  AS introspection -> active:false
  Spring Authentication -> không hợp lệ
  API -> 401 invalid_token (thường theo Bearer scheme)

Case B:
  AS introspection -> active:true, scope=orders:write
  Spring GrantedAuthorities -> SCOPE_orders:write
  Rule GET cần SCOPE_orders:read
  API -> 403 insufficient_scope khi phù hợp

Case C:
  AS timeout
  Không có cache introspection hợp lệ
  API -> fail closed (có thể 503 theo exception strategy)
  KHÔNG tự suy token đã hết hạn
```

**Không dùng HTTP status code như nguồn cấp authority**. Authority có từ authentication result; error handling chỉ là cách trình bày kết quả.

### Header challenge

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
```

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope"
```

Phản hồi cụ thể phụ thuộc `BearerTokenAuthenticationEntryPoint`, access denied handler, phiên bản Spring và cấu hình. Trong production, test cả **status, headers và không có side effect**.

## 33. Spring Security 7 và factor authorities

Spring Security hiện đại có khái niệm **factor authorities** cho những cơ chế xác thực và hỗ trợ MFA. Tài liệu Spring Security 7 mô tả trường hợp Bearer authentication có thể mang thêm authority **`FACTOR_BEARER`**.

### Điều này tác động gì?

Một token có scope `orders:read` có thể dẫn tới một `Authentication` chứa:

```text
SCOPE_orders:read
FACTOR_BEARER                 # tùy phiên bản và cơ chế xác thực
```

**`FACTOR_BEARER` không phải OAuth scope** và không có nghĩa caller được quyền `orders:read`. Nó mô tả **factor đã được dùng khi xác thực**, không thay business authorization.

### Test đúng

```java
assertThat(authorityNames).contains("SCOPE_orders:read");
assertThat(authorityNames).doesNotContain("SCOPE_orders:write");
```

**Test dễ hỏng khi nâng version:**

```java
assertThat(authentication.getAuthorities()).hasSize(1);
```

Nội dung chi tiết về factor có thể khác giữa Spring Security 6 và 7. **Đừng tự thêm/xóa `FACTOR_*` để vượt MFA policy**; nếu hệ thống áp yêu cầu nhiều factor, hãy sử dụng cơ chế chính thức và integration tests.

## 34. Servlet và WebFlux: giống khái niệm, khác APIs

Bài chủ yếu dùng **Servlet**. Nếu ứng dụng là **Spring WebFlux**, tên một số thành phần khác:

| Chủ đề | Servlet stack | WebFlux stack |
|---|---|---|
| HTTP security | `HttpSecurity` | `ServerHttpSecurity` |
| Filter chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| Opaque introspection | `OpaqueTokenIntrospector` | `ReactiveOpaqueTokenIntrospector` |
| Introspector mặc định | `SpringOpaqueTokenIntrospector` | `SpringReactiveOpaqueTokenIntrospector` |
| Principal | `OAuth2AuthenticatedPrincipal` | `OAuth2AuthenticatedPrincipal` |
| Authorities | `GrantedAuthority` | `GrantedAuthority` |
| HTTP rule | `authorizeHttpRequests` | `authorizeExchange` |
| Method security | `@EnableMethodSecurity` | `@EnableReactiveMethodSecurity` khi cần |

**Không dùng Servlet `SecurityContextHolder` tùy ý trong reactive pipeline** rồi giả định principal luôn đúng request. Reactive security context được propagate qua Reactor context; nên dùng reactive APIs và tests thích hợp.

### Ví dụ WebFlux khái niệm

```java
@Bean
SecurityWebFilterChain webfluxSecurity(ServerHttpSecurity http) {
    return http
        .authorizeExchange(exchange -> exchange
            .pathMatchers("/api/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .anyExchange().denyAll()
        )
        .oauth2ResourceServer(resourceServer ->
            resourceServer.opaqueToken(Customizer.withDefaults())
        )
        .build();
}
```

Đây là cấu trúc minh họa; route method-specific, dependency và reactive introspector cần cấu hình theo WebFlux version của dự án.

## 35. Threat model: authority mapping có thể thành đường tăng quyền thế nào?

```mermaid
flowchart TD
    T["Bearer opaque token từ caller"] --> A{"AS introspection đáng tin và active?"}
    A -- "Không" --> D["401 / Fail closed"]
    A -- "Có" --> V{"Issuer, aud, exp, tenant, binding hợp lệ?"}
    V -- "Không" --> D
    V -- "Có" --> M["Mapping scope/role theo allowlist"]
    U["Untrusted header X-Role/X-Scope"] -.-> X["Không được nhập vào mapping"]
    X -.-> M
    M --> Q{"GrantedAuthority đáp ứng HTTP/method rule?"}
    Q -- "Không" --> F["403"]
    Q -- "Có" --> B{"Business ACL cho record/tenant?"}
    B -- "Không" --> F
    B -- "Có" --> P["ALLOW đúng phạm vi"]
```

### Các điểm rủi ro chính

**Spoofing:** Một request tự đặt `X-Role=ADMIN`; custom mapper tin header.

**Tampering/trust confusion:** Dùng introspection URL từ request và chấp nhận `active:true` giả.

**Elevation of privilege:** Scope `admin` ở tenant A bị map `ROLE_SUPERADMIN` toàn cục.

**Information disclosure:** Controller expose toàn bộ token attributes ra browser hoặc logs.

**DoS:** Mỗi request phải introspect; cache miss storm hoặc AS outage gây quá tải.

**Stale authorization:** Cache `Authentication`/authorities quá lâu sau revocation, role change hoặc tenant removal.

### Phòng vệ theo lớp

- AS token/grant policy có quyền rõ.
- RS chỉ tin introspection từ fixed trusted AS.
- Mapping theo allowlist, namespace và schema.
- HTTP + method authorization theo scope.
- Business ACL/tenant isolation.
- Positive cache TTL/invalidation phù hợp.
- Token/metadata redaction.
- Security integration tests, không chỉ unit tests.

## 36. Tình huống thực tế: Orders API với user và service client

Giả sử Orders API phục vụ hai dạng caller:

1. **BFF của người dùng:** Token có `sub=user-123`, `scope=orders:read` và `aud=orders-api`.
2. **Inventory worker:** Token client credentials có `client_id=inventory-worker`, `scope=orders:write` và audience phù hợp.

### Rule chính sách

| Hành động | Required authority | Điều kiện thêm |
|---|---|---|
| GET order theo ID | `SCOPE_orders:read` | User/worker thuộc tenant và có quyền trên order |
| POST order | `SCOPE_orders:write` | Business policy cho phép tạo order ở tenant |
| Export orders | `SCOPE_orders:export` | Role/approval và giới hạn export |
| Update admin policy | `ROLE_ORDER_ADMIN` và/hoặc scope riêng | Chỉ trusted admin identity, tenant scope, MFA khi cần |

**Không nhất thiết mọi client credentials token đều có `sub` là người dùng**. Với machine-to-machine, identity và ACL có thể dựa trên `client_id` và workload policy.

### Lỗi dễ xảy ra

Một developer thêm:

```java
.requestMatchers("/api/orders/**").authenticated()
```

để khắc phục 403 do scope mismatch, vô tình **mở toàn bộ Orders API cho token Billing còn active**. Cần sửa **scope mapping hoặc grant** đúng, không nới rule tùy tiện.

### Quy trình debug đúng

1. Xác nhận token issuer và audience theo contract, không paste raw token vào ticket.
2. Đối chiếu AS introspection có trả đúng `scope` không.
3. Kiểm tra authorities mà Resource Server đã map bằng audit **chỉ ghi tên quyền an toàn**.
4. So route/method rule đúng string `SCOPE_...`.
5. Xác minh domain ACL và tenant.
6. Phân biệt 401 invalid token, 403 missing authority và AS timeout.
7. Kiểm tra cache/policy versions sau thay đổi grants.

## 37. Checklist triển khai `GrantedAuthority` an toàn

### Khái niệm và scope mapping

- [ ] Team phân biệt `OAuth scope`, `GrantedAuthority`, `ROLE_` và domain ACL.
- [ ] Scope `orders:read` tạo đúng `SCOPE_orders:read` theo mapping mặc định.
- [ ] Các rule dùng `hasAuthority("SCOPE_...")`, không lẫn `hasRole`.
- [ ] Không assume mọi authority đều là scope (có thể có roles/factors).
- [ ] Unknown scope/role không tự thành admin.
- [ ] Custom mappings có allowlist, version và tests.
- [ ] Không tạo authority từ HTTP header/query do client tự khai.

### Cấu hình và authentication

- [ ] `SecurityFilterChain` dùng `oauth2ResourceServer(...opaqueToken...)` đúng stack.
- [ ] Introspection URI/credential của RS được cấu hình từ nguồn tin cậy, bảo vệ secret.
- [ ] Delegate introspector thực hiện xác minh AS trước khi map roles.
- [ ] Không dùng user-selected introspection URI gây SSRF/token leak.
- [ ] `active:false` và lỗi schema được từ chối, không tạo authenticated principal.
- [ ] RS kiểm tra issuer, audience, expiration, tenant và sender proof theo contract.
- [ ] Multi-AS/multi-tenant không dùng chung quyền sai ngữ cảnh.
- [ ] Không bật mọi route bằng `authenticated()` nếu cần scope.
- [ ] `@EnableMethodSecurity` thực sự hoạt động; self-invocation được test.
- [ ] Kiểm tra tương thích API theo phiên bản Spring Security hiện hành.

### Authorization và vận hành

- [ ] HTTP và method rules yêu cầu đúng authority.
- [ ] Business ACL kiểm tra quyền trên order/customer/tenant thực tế.
- [ ] 401, 403, AS outage được phân loại đúng; không fail-open.
- [ ] Cache introspection/authorities có TTL hữu hạn không vượt `exp`.
- [ ] Revocation, role removal và tenant removal có SLO/enforcement tests.
- [ ] Không log raw Bearer token, principal attributes/PII hoặc client secret.
- [ ] Có test mapping chuẩn, custom role, issuer mismatch, audience mismatch, ACL và method security.
- [ ] Có test AS unavailable, cache expired, signer/issuer mix-up, sender-bound token nếu sử dụng.
- [ ] Test không assert tổng số authorities cố định nếu framework thêm factor authorities.
- [ ] Dùng `spring-security-test` và test end-to-end opaque introspection, không chỉ `@WithMockUser`.

## 38. Câu hỏi tự kiểm tra

**1. `GrantedAuthority` là gì?**

Là abstraction đại diện quyền trong `Authentication`, thường thông qua `SimpleGrantedAuthority` với tên string dùng ở các authorization rules.

**2. Opaque token có scope `orders:read`. Spring Security mặc định tạo authority nào?**

`SCOPE_orders:read`. Không tự thành `ROLE_orders:read` hay `ROLE_ADMIN`.

**3. `hasRole("ADMIN")` có kiểm tra `SCOPE_admin` không?**

Không. Mặc định nó kiểm tra `ROLE_ADMIN` (nếu role prefix không bị tùy chỉnh).

**4. Một token đã xác thực nhưng không có `SCOPE_orders:write` thì POST Orders thường trả gì?**

Thông thường 403 do thiếu authority/scope khi authentication hợp lệ và endpoint yêu cầu write. Vẫn phải xét cấu hình handlers.

**5. Vì sao có `GrantedAuthority` không chứng minh token vẫn active?**

Authority là dữ liệu ánh xạ từ một thời điểm xác thực; token có thể hết hạn hoặc revoke về sau. RS phải bảo đảm validation/cache freshness theo policy.

**6. Có thể tạo `ROLE_ADMIN` từ request header `X-Role` không?**

Không. Header do caller điều khiển là untrusted; chỉ được map từ nguồn policy/AS đã xác minh và qua allowlist.

**7. Khi nào nên dùng `OpaqueTokenIntrospector` wrapper?**

Khi cần kiểm tra metadata bổ sung hoặc ánh xạ authorities dựa trên principal đã được AS xác thực. Không bỏ qua delegate.

**8. `OpaqueTokenAuthenticationConverter` khác introspector thế nào?**

Converter chuyển **principal đã introspect thành `Authentication`**; introspector xác minh token và tạo principal/attributes. Chúng có mục đích khác.

**9. Token có `SCOPE_orders:read`, có thể đọc Order 42 của tenant khác không?**

Không. RS phải kiểm tra tenant và business ACL; scope không thay quyền đối tượng.

**10. Một token có `aud=billing-api` và `scope=orders:read` có được Orders API chấp nhận không?**

Không nếu audience không bao gồm Orders API. Scope không ghi đè audience.

**11. Vì sao `@WithMockUser` test pass chưa chứng minh introspection hoạt động?**

Vì `@WithMockUser` tạo mock authentication; nó không gọi AS hay kiểm tra mapping scope từ introspection.

**12. `opaqueToken()` của Spring Security Test có tự gửi token tới AS không?**

Không. Nó thường tạo authentication mô phỏng để test authorization rules. Cần test riêng pipeline introspector thật/stub.

**13. Nếu AS timeout thì nên cấp một `SCOPE_orders:read` tạm để API còn hoạt động không?**

Không. Thiếu bằng chứng active thì fail closed; có thể dùng cache verified còn TTL theo chính sách, không tạo authority giả.

**14. Vì sao sau nâng Spring Security 7 test `authorities.size()==1` có thể hỏng?**

Authentication có thể bổ sung factor authority như `FACTOR_BEARER`. Test nên kiểm tra đúng business authorities, không giả định chính xác tổng số.

**15. Có nên trả `authentication.getTokenAttributes()` nguyên vẹn qua endpoint `/me` không?**

Không mặc định. Metadata introspection có thể chứa PII, scope, tenant và thông tin bảo mật. Chỉ công bố projection cần thiết.

**16. Nếu các scope có cùng tên giữa nhiều issuers thì xử lý thế nào?**

Chỉ map authorities sau khi token được xác minh trong **đúng trust domain/issuer**, kiểm tra audience và tenant. Không sử dụng quyền chéo issuer.

**17. Vì sao thêm `ROLE_ORDER_MANAGER` vào mọi token có scope `orders:read` có thể nguy hiểm?**

Vì scope đọc có thể thuộc nhiều client/tenant, trong khi role manager có quyền rộng hơn; mapping đó là privilege escalation nếu không có policy rõ.

**18. Tại sao method security không loại bỏ nhu cầu business ACL?**

Vì `@PreAuthorize("hasAuthority(...)")` thường chỉ kiểm tra quyền coarse-grained. Quyền trên record cụ thể vẫn cần owner/tenant/ACL.

## Ghi nhớ

**`GrantedAuthority` là cầu nối giữa kết quả xác thực và quyết định quyền trong Spring Security.** Với **opaque access token**, Resource Server introspect token qua Authorization Server và Spring Security thường chuyển scope thành **`SCOPE_<scope>`** (ví dụ `orders:read` → `SCOPE_orders:read`). Dùng **`hasAuthority("SCOPE_orders:read")`** để kiểm tra scope; **`hasRole("ADMIN")`** mặc định dành cho authority `ROLE_ADMIN`, không phải OAuth scope.

**Không tạo authority từ dữ liệu caller tự khai hoặc từ token chưa được xác minh.** Nếu cần tùy biến, dùng `OpaqueTokenIntrospector`/`OpaqueTokenAuthenticationConverter` đúng vai trò, bảo toàn trust validation, allowlist role mapping và kiểm tra issuer/audience/expiration/tenant/sender-binding khi áp dụng. **Authority không thay domain ACL hoặc token revocation**; cache và policy phải có freshness/TTL rõ, khi AS không xác minh được phải fail closed. Kiểm thử ở cả HTTP rules, method rules, introspection integration, phân quyền dữ liệu và các trường hợp 401/403/AS failure.

**Tài liệu tham khảo chính thức:**

- [Spring Security — OAuth 2.0 Resource Server: Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): cấu hình introspection, mapping `SCOPE_`, custom introspector và authentication.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@EnableMethodSecurity`, `@PreAuthorize`, `hasAuthority`/`hasRole`.
- [Spring Security — `OpaqueTokenAuthenticationConverter` Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenAuthenticationConverter.html): convert kết quả introspection thành authentication.
- [Spring Security — Multi-Factor Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/mfa.html): `FactorGrantedAuthority` và cơ chế factors ở các phiên bản mới.
- [Spring Security — Opaque Token (WebFlux)](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): reactive equivalents.
- [Spring Security — Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): so sánh JWT claims→authority với opaque token.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662).
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749).
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750).
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009).
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700).

**Ghi chú về phiên bản:** Ví dụ hướng tới cấu hình Spring Security servlet hiện đại, tránh API legacy như `WebSecurityConfigurerAdapter`. Chi tiết builder, converter registration và factor authorities nên được xác minh với **version chính xác** của dự án trước khi đưa vào production.
