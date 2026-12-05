# SCOPE_ prefix trong Principal và authority của Spring Security OAuth 2.0 Resource Server

Một Resource Server viết bằng **Spring Boot** nhận một **opaque access token** và gọi **Authorization Server (AS)** để introspect token. AS trả về scope:

```json
{
  "active": true,
  "sub": "user-42",
  "aud": "https://api.orders.example",
  "scope": "orders.read orders.write",
  "exp": 1893456000
}
```

Nhưng khi cấu hình Spring Security, lập trình viên lại viết:

```java
.requestMatchers(HttpMethod.GET, "/api/orders/**")
.hasAuthority("SCOPE_orders.read")
```

Vì sao không kiểm tra `orders.read` trực tiếp? **`SCOPE_` được thêm ở đâu?** Nó có phải một trường trong OAuth access token không? Có giống `ROLE_ADMIN` không? Điều gì xảy ra khi scope sai kiểu dữ liệu, bị thiếu, hoặc khi người dùng có scope hợp lệ nhưng đang truy cập dữ liệu của tenant khác?

Đây là trọng tâm bài **“SCOPE_ prefix”** thuộc chương **Principal và authority**, trong mô-đun **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Bài tập trung vào cách Spring Security biến **scope đã được xác minh từ OAuth 2.0 Token Introspection (RFC 7662)** thành **`GrantedAuthority`**, rồi dùng authority này trong authorization rule. Từ đó, bài mở rộng đến kiểm tra audience, expiration, revocation, caching, principal, method security, role mapping, đa tenant và các lỗi phân quyền trong hệ thống thực.

**Phạm vi ví dụ:** Spring Boot **3.x**, Spring Security **6.x**, Java **17+**, Servlet/Spring MVC nếu không nói khác. Các chi tiết extension point có thể thay đổi theo phiên bản; cần đối chiếu API đang dùng khi triển khai production. Những ví dụ JSON, token, tài khoản và domain là **giả định học thuật**, không dùng credential thật.

> **Kết luận ngắn:** `SCOPE_` là **quy ước đặt tên `GrantedAuthority` của Spring Security**, không phải một phần bắt buộc của chuỗi scope OAuth. Khi introspection trả `scope: "orders.read"`, cấu hình mặc định thường ánh xạ thành authority `SCOPE_orders.read`. **`SCOPE_orders.read` chỉ có ý nghĩa sau khi token đã được xác minh hợp lệ**, và vẫn không thay thế audience check, quyền trên object/tenant hay sender constraint.

## 1. Đặt scope, principal và authority vào đúng vị trí

Trong OAuth 2.0:

- **Scope** thể hiện **phạm vi quyền được ủy nhiệm** cho access token, ví dụ `orders.read`.
- **Principal** là đại diện danh tính đã được xác thực mà ứng dụng sử dụng, ví dụ subject `user-42` hoặc danh tính client của machine-to-machine flow.
- **Authority** là một giá trị quyền mà **Spring Security** dùng trong access decisions.
- **Authentication** là đối tượng đại diện kết quả xác thực và tập authorities trong Spring Security.
- **Resource Server** tiếp nhận token, xác minh token và quyết định yêu cầu truy cập API được phép tiếp tục hay không.
- **Authorization Server** phát hành/duy trì trạng thái token; với opaque token, AS thường cung cấp metadata qua **introspection**.

### 1.1. Một ví dụ thực tế

Giả sử Orders API có các thao tác:

| Thao tác | Scope OAuth cần có | Authority Spring Security thường kiểm tra |
| --- | --- | --- |
| Xem một order | `orders.read` | `SCOPE_orders.read` |
| Tạo order | `orders.write` | `SCOPE_orders.write` |
| Xóa order | `orders.delete` | `SCOPE_orders.delete` |
| Đọc profile | `profile.read` | `SCOPE_profile.read` |
| Kiểm tra health công khai | Không yêu cầu token | Không yêu cầu authority |

**Không nên hiểu rằng mọi principal có `orders.read` đều được đọc tất cả đơn hàng của hệ thống**. Token scope giúp xác định loại thao tác API; quyền trên order cụ thể còn cần kiểm tra **owner, tenant, organization membership, ACL hoặc policy nghiệp vụ**.

### 1.2. Vì sao Spring có thêm tiền tố?

Trong `Authentication.getAuthorities()`, Spring có thể chứa nhiều loại thông tin quyền:

```text
SCOPE_orders.read
SCOPE_orders.write
ROLE_SUPPORT
PERM_ORDER_APPROVE
TENANT_ADMIN
```

Prefix giúp:

1. **Giữ namespace rõ ràng:** `SCOPE_orders.read` là OAuth scope, khác `ROLE_SUPPORT`.
2. **Tránh va chạm tên:** nếu role và scope đều tên `admin`, không tự coi chúng là một.
3. **Viết policy tường minh:** endpoint cần OAuth scope hay business role?
4. **Dễ audit:** xem một authority đến từ scope hay từ domain permission mapping đã được cho phép.

Prefix **không phải cryptographic security boundary**: một custom introspector có thể tạo authority tùy ý. Bảo mật đến từ **nguồn metadata đã xác minh và quy tắc ánh xạ được kiểm soát**, không chỉ từ việc chuỗi bắt đầu bằng `SCOPE_`.

## 2. Luồng từ opaque access token đến `SCOPE_` authority

Bước đầu tiên là xác thực token, không phải ghép thêm prefix.

```mermaid
sequenceDiagram
    autonumber
    participant CL as OAuth Client / BFF
    participant BF as BearerTokenAuthenticationFilter
    participant INT as OpaqueTokenIntrospector
    participant AS as Authorization Server
    participant AUTH as Spring Authorization
    participant D as Orders Domain Policy

    CL->>BF: GET /api/orders/ord-123<br/>Authorization: Bearer T
    BF->>INT: introspect(T)
    INT->>AS: POST /introspect (RFC 7662)<br/>token=T, RS caller authentication
    AS-->>INT: active=true, scope=orders.read,<br/>aud=Orders, sub=user-42
    INT->>INT: Validate token and normalize metadata
    INT->>BF: OAuth2AuthenticatedPrincipal<br/>with SCOPE_orders.read
    BF->>AUTH: Authentication + GrantedAuthority
    AUTH->>AUTH: hasAuthority("SCOPE_orders.read")
    AUTH->>D: Check requested order/tenant/owner
    D-->>CL: Allowed response or denial
```

### 2.1. Các bước cần phân biệt

1. Client trình **opaque Bearer access token** trong request.
2. `BearerTokenResolver` tìm chuỗi token; `BearerTokenAuthenticationFilter` bắt đầu xác thực.
3. `OpaqueTokenIntrospector` liên hệ AS qua endpoint đáng tin, thường theo **RFC 7662**.
4. AS quyết định token **`active`** hay không và trả metadata phù hợp cho RS.
5. Spring Security tạo principal đã xác thực và ánh xạ scopes thành `GrantedAuthority` có prefix `SCOPE_` theo cấu hình mặc định thường dùng.
6. `SecurityFilterChain`/method security kiểm tra authority cần thiết.
7. Ứng dụng kiểm tra object/tenant policy trước khi trả dữ liệu hoặc thực hiện giao dịch.

**Quan trọng:** Bước 5 **chỉ hợp lệ nếu các bước 2–4 đã được thực hiện đúng**. Không lấy một claim `scope` chưa được xác minh hoặc header tự khai rồi tạo `SCOPE_admin`.

## 3. Scope của OAuth và authority của Spring Security là hai lớp khác nhau

**RFC 6749** định nghĩa scope là danh sách các **space-delimited strings**. **RFC 7662** có thể trả scope trong introspection response.

Ví dụ:

```json
{
  "active": true,
  "scope": "orders.read orders.write profile.read"
}
```

Đây là **một string chứa ba scope tokens**. Khi ánh xạ theo cách thông dụng:

| Scope token theo OAuth | Authority trong Spring Security |
| --- | --- |
| `orders.read` | `SCOPE_orders.read` |
| `orders.write` | `SCOPE_orders.write` |
| `profile.read` | `SCOPE_profile.read` |

### 3.1. Những gì không được tự động sửa

Spring Security **không nên**:

- Biến `orders.readall` thành `SCOPE_orders.read`.
- Biến `orders.read` thành `ROLE_ORDERS_READ` nếu policy không chỉ định.
- Tự suy `orders.write` bao gồm `orders.read`.
- Tự suy `admin` là mọi quyền.
- Tự thêm `SCOPE_*` khi AS không cung cấp scope đó.
- Tự thêm prefix `SCOPE_` vào **giá trị scope yêu cầu AS cấp**.

### 3.2. Prefix là convention, không phải phần của token

Nếu AS trả:

```json
{
  "scope": "orders.read"
}
```

thì scope OAuth là **`orders.read`**, không phải `SCOPE_orders.read`.

Trong một yêu cầu cấp token, client cũng thường dùng:

```http
POST /oauth2/token HTTP/1.1
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <AUTHORIZED_CLIENT_CREDENTIALS>

grant_type=client_credentials&scope=orders.read
```

Không gửi `scope=SCOPE_orders.read` chỉ vì Spring kiểm tra authority `SCOPE_orders.read`, trừ khi **AS thật sự định nghĩa** một OAuth scope mang tên đó (một contract khác).

### 3.3. Case sensitivity và exact matching

Theo OAuth, scope strings là **case-sensitive**. Ví dụ:

```text
orders.read
Orders.Read
orders.READ
orders.readall
orders.read:all
```

là các scope strings khác nhau, trừ khi AS và ứng dụng có hợp đồng chuẩn hóa riêng.

Trong Spring Security:

```java
.hasAuthority("SCOPE_orders.read")
```

kiểm tra **chính xác** authority đó. Không dùng `contains("orders.read")` để kiểm tra tập quyền vì sẽ nhận nhầm `orders.readall`.

## 4. `Authentication`, `Principal` và `GrantedAuthority` là gì?

Một request đã được Spring Security xác thực có thể có:

```text
Authentication
  principal = OAuth2AuthenticatedPrincipal(...)
  authenticated = true
  authorities = [
    SCOPE_orders.read,
    SCOPE_orders.write
  ]
```

### 4.1. `Authentication`

`org.springframework.security.core.Authentication` là contract tiêu chuẩn:

- `getPrincipal()` trả về principal đã được xác thực hoặc đại diện caller.
- `getName()` trả về tên định danh theo strategy của Authentication.
- `getAuthorities()` trả về tập `GrantedAuthority`.
- `isAuthenticated()` thể hiện trạng thái được hệ thống xác thực.

**`isAuthenticated()==true` không có nghĩa caller đã đủ quyền cho mọi endpoint.** Một token active nhưng không có scope vẫn có thể tạo `Authentication` đã xác thực theo profile, trong khi route đòi `SCOPE_orders.read` phải từ chối.

### 4.2. `OAuth2AuthenticatedPrincipal`

Trong luồng opaque token, principal có thể là một `OAuth2AuthenticatedPrincipal` chứa:

```json
{
  "sub": "user-42",
  "client_id": "dashboard-web",
  "scope": "orders.read orders.write",
  "aud": "https://api.orders.example"
}
```

Đây là cách biểu diễn **metadata đã introspect**, không phải JSON object trả thẳng cho frontend.

### 4.3. `GrantedAuthority`

`GrantedAuthority` là interface đơn giản cho quyền được Spring Security sử dụng. Một implementation phổ biến:

```java
new SimpleGrantedAuthority("SCOPE_orders.read")
```

Giá trị authority là **chuỗi quyền đã được application/adapter ánh xạ**. Spring Security sẽ so authority đó với policy, nhưng không tự biết ý nghĩa nghiệp vụ của `orders.read` nếu không có rule rõ ràng.

### 4.4. Ví dụ đọc authorities trong Controller

```java
package example.orders;

import java.util.Map;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class IdentityController {

    @GetMapping("/api/me")
    Map<String, Object> me(Authentication authentication) {
        return Map.of(
            "authenticated", authentication.isAuthenticated(),
            "principalName", authentication.getName(),
            "authorities", authentication.getAuthorities().stream()
                .map(GrantedAuthority::getAuthority)
                .sorted()
                .toList()
        );
    }
}
```

Ví dụ này chỉ cho mục đích học và giả định request đã được route policy cho phép. **Production không nên công khai toàn bộ attributes introspection, raw token hoặc thông tin PII chỉ để debug**.

## 5. `SCOPE_` khác `ROLE_` như thế nào?

Đây là nguồn gây lỗi rất phổ biến.

| Khái niệm | Ví dụ | Nguồn ý nghĩa |
| --- | --- | --- |
| **OAuth scope** | `orders.read` | AS cấp và xác nhận trong token metadata |
| **Spring scope authority** | `SCOPE_orders.read` | Ánh xạ scope → authority của Spring Resource Server |
| **Spring role authority** | `ROLE_ADMIN` | Application/identity policy gán role |
| **Business permission** | `PERM_ORDER_APPROVE` | Domain/authorization service cấp quyền theo nghiệp vụ |

### 5.1. `hasAuthority(...)` kiểm tra tên authority chính xác

```java
.hasAuthority("SCOPE_orders.read")
```

Nó kiểm tra liệu `Authentication.getAuthorities()` có phần tử với tên **`SCOPE_orders.read`** hay không.

### 5.2. `hasRole(...)` thường thêm tiền tố `ROLE_`

Theo cấu hình Spring Security thông dụng:

```java
.hasRole("ADMIN")
```

tương đương yêu cầu một authority **`ROLE_ADMIN`**, không phải `SCOPE_ADMIN`.

**Sai với scope thông thường:**

```java
// SAI nếu bạn muốn scope "orders.read".
.hasRole("orders.read")
```

Rule này sẽ tìm authority dạng `ROLE_orders.read` trong cấu hình role-prefix thông dụng, không phải `SCOPE_orders.read`.

**Đúng:**

```java
.hasAuthority("SCOPE_orders.read")
```

### 5.3. Đừng dùng `hasRole("SCOPE_orders.read")`

```java
// SAI theo cấu hình role-prefix thông thường:
.hasRole("SCOPE_orders.read")
```

Nó là yêu cầu role, không phải scope, và prefix `ROLE_` vẫn được áp theo role semantics.

**Lưu ý phiên bản/cấu hình:** Spring có khả năng tùy chỉnh default role prefix tại những điểm nhất định. Ví dụ ở đây dựa trên **mặc định `ROLE_`**. Việc tùy chỉnh role prefix không tự đổi cách Spring Resource Server ánh xạ OAuth scopes thành `SCOPE_`.

### 5.4. Role không tự thay thế scope

`ROLE_ADMIN` có thể là role nội bộ của ứng dụng. Nhưng token dùng cho Billing API vẫn không được gọi Orders API chỉ vì role admin, nếu token có `aud` khác. Đó là **confused deputy / audience isolation**.

Một policy có thể yêu cầu **cả** role và scope:

```java
@PreAuthorize(
    "hasAuthority('SCOPE_orders.delete') " +
    "and hasAuthority('ROLE_ORDER_ADMIN')"
)
```

Chỉ áp dụng khi role được cấp qua nguồn tin cậy và kiểm tra đúng ngữ cảnh. Không tự biến mọi token có `scope=admin` thành `ROLE_ADMIN`.

## 6. Vì sao opaque token vẫn có `SCOPE_` authority?

Opaque token không tự chứa JSON claims để RS giải mã. Nhưng **AS introspection** có thể trả metadata gồm `scope`.

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Authorization: Basic <RESOURCE_SERVER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=opq_EXAMPLE_TOKEN&token_type_hint=access_token
```

AS trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "sub": "user-42",
  "client_id": "dashboard",
  "aud": "https://api.orders.example",
  "scope": "orders.read orders.write",
  "exp": 1893456000
}
```

Spring Security sẽ dùng introspector đã cấu hình để **xác minh** và **chuẩn hóa principal metadata**. Mapping scope thành authority là một **chức năng Spring Security sau introspection**, không yêu cầu RS hiểu định dạng bên trong chuỗi token.

### 6.1. HTTP 200 không có nghĩa token active

AS cũng có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

Đây là response introspection thành công **với kết luận token không active**. Không được tạo principal hoặc `SCOPE_*` authority rồi cho phép request chỉ vì HTTP status 200.

### 6.2. Scope không được tự suy từ OAuth Client

RS không được lấy một list scopes đã đăng ký cho client từ config rồi áp vào mọi access token của client đó. AS có thể cấp **tập scope hẹp hơn** scope client được phép yêu cầu, hoặc revoke từng token.

**Quyền sử dụng API phải dựa trên token cụ thể đã được xác minh**, không dựa trên “client này thường có quyền orders.write”.

### 6.3. Phân biệt caller introspection với token client

Trong cấu hình Spring Boot:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example/oauth2/introspect
          client-id: orders-resource-server
          client-secret: ${ORDERS_INTROSPECTION_CLIENT_SECRET}
```

`client-id=orders-resource-server` là **định danh của RS khi gọi AS**, trong khi introspection response có thể trả `client_id=dashboard` cho OAuth client đã xin token.

**Hai trường này không cần giống nhau**. Caller introspection được phép hỏi token không có nghĩa họ sở hữu OAuth scope của token.

## 7. Ví dụ Spring Boot: kiểm tra `SCOPE_` theo route

### 7.1. Dependency

Maven:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
    </dependency>
</dependencies>
```

`spring-boot-starter-oauth2-resource-server` hỗ trợ Spring Security Resource Server; với opaque token cần cấu hình introspection đúng.

### 7.2. `application.yml`

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example/oauth2/introspect
          client-id: orders-resource-server
          client-secret: ${ORDERS_INTROSPECTION_CLIENT_SECRET}
```

Đừng commit secret thật vào repository; dùng vault/environment injection đã phân quyền. `introspection-uri` phải là endpoint AS được tin cậy, không nhận URL từ request user.

### 7.3. `SecurityFilterChain` có scope authorities

```java
package example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

import static org.springframework.security.config.Customizer.withDefaults;

@Configuration
@EnableMethodSecurity
public class OrdersApiSecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {

        http
            // Chỉ minh họa API stateless dùng Bearer token.
            // App dựa vào browser cookie cần đánh giá CSRF riêng.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS)
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()

                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")

                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")

                .requestMatchers(HttpMethod.DELETE, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.delete")

                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(withDefaults())
            );

        return http.build();
    }
}
```

**Cách đọc:**

- `GET /api/orders/**` chỉ qua lớp route nếu Authentication có `SCOPE_orders.read`.
- `POST /api/orders/**` cần `SCOPE_orders.write`.
- `DELETE /api/orders/**` cần `SCOPE_orders.delete`.
- Route khác mặc định bị chặn bằng `denyAll`.
- Authentication phải đến từ **opaque-token introspection** đã được cấu hình.
- Domain vẫn phải kiểm tra owner/tenant/ACL của order.

### 7.4. Không nhầm HTTP method

```java
.requestMatchers(HttpMethod.GET, "/api/orders/**")
    .hasAuthority("SCOPE_orders.read")
.requestMatchers(HttpMethod.POST, "/api/orders/**")
    .hasAuthority("SCOPE_orders.write")
```

**`orders.write` không mặc nhiên bao gồm `orders.read`**, và `orders.read` không cho phép POST. Nếu nghiệp vụ định nghĩa write-scope có quyền đọc, phải thể hiện rõ điều đó bằng policy được kiểm soát và test cụ thể, không dựa vào substring.

### 7.5. `authenticated()` có thể quá rộng

Sai cho API nhạy cảm:

```java
// Token active là đủ, không có scope gate.
.requestMatchers("/api/orders/**").authenticated()
```

Một token active chỉ có `profile.read` có thể qua URL-level gate này nếu domain layer cũng quên kiểm tra. Nên yêu cầu scope đúng ở điểm phù hợp.

**Không phải mọi endpoint bắt buộc có scope**, nhưng khi scope là phần của authorization contract, phải enforce rõ.

## 8. Method-level security với `@PreAuthorize`

URL rules là bước đầu. Service method có thể được bảo vệ bằng `@PreAuthorize` khi đã bật `@EnableMethodSecurity`.

```java
package example.orders.application;

import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class OrderApplicationService {

    private final OrderRepository repository;

    public OrderApplicationService(OrderRepository repository) {
        this.repository = repository;
    }

    @PreAuthorize(
        "hasAuthority('SCOPE_orders.read') " +
        "and @orderAcl.canRead(authentication, #orderId)"
    )
    public OrderView findOne(String orderId) {
        return repository.loadView(orderId);
    }

    @PreAuthorize(
        "hasAuthority('SCOPE_orders.write') " +
        "and @orderAcl.canCreate(authentication, #command)"
    )
    public OrderView create(CreateOrderCommand command) {
        return repository.create(command);
    }
}
```

Ở đây `OrderRepository`, `OrderView`, `CreateOrderCommand` và bean `orderAcl` là **thành phần domain cần tự triển khai**; ví dụ không phải lớp có sẵn trong Spring Security.

### 8.1. Vì sao cần thêm `@orderAcl.canRead`?

`SCOPE_orders.read` chỉ xác nhận loại thao tác API mà token được cấp. Để đọc `ord-123`, ứng dụng cần xác minh:

- Subject/client nào đang gọi?
- Order thuộc tenant nào?
- User có phải owner, thành viên, nhân viên hỗ trợ được phân quyền hoặc service được ủy nhiệm không?
- Quyền của user có còn hiệu lực sau khi token được cấp không?
- Có ràng buộc state/data classification hoặc approval workflow không?

**Scope là điều kiện cần theo policy, không phải bằng chứng quyền với mọi object.**

### 8.2. Lưu ý Spring method proxy

Một số trường hợp **self-invocation** (method trong cùng bean gọi trực tiếp method có annotation) có thể bỏ qua proxy-based method security. Cần test đường gọi thực và bảo đảm những method nhạy cảm được bảo vệ tại boundary đã chọn.

Nếu tên tham số `#orderId` không được giữ lại theo cấu hình build, cần dùng kỹ thuật name discovery/parameter binding được Spring version hỗ trợ, hoặc thiết kế policy API nhận dữ liệu một cách tường minh.

### 8.3. Kiểm tra authorities không thay thế object query scoping

Ngay cả method đã có `@PreAuthorize`, repository query cũng nên **ràng buộc tenant/owner** để tránh load hàng loạt object không thuộc quyền, khi kiến trúc phù hợp:

```sql
-- Ví dụ ý tưởng, không phải schema thực.
SELECT *
FROM orders
WHERE id = :orderId
  AND tenant_id = :authorizedTenantId;
```

**Không lấy tenant ID từ path do client tự khai làm `authorizedTenantId`** nếu chưa xác minh principal được phép truy cập tenant đó.

## 9. `hasAuthority`, `hasAnyAuthority` và biểu thức phức hợp

### 9.1. Một scope bắt buộc

```java
.hasAuthority("SCOPE_orders.read")
```

Chỉ cần chính xác một authority.

### 9.2. Một trong nhiều scope

```java
.hasAnyAuthority(
    "SCOPE_orders.read",
    "SCOPE_orders.audit"
)
```

Một trong hai được phép theo business policy.

### 9.3. Yêu cầu cả hai scope

```java
@PreAuthorize(
    "hasAuthority('SCOPE_orders.read') " +
    "and hasAuthority('SCOPE_tenant.access')"
)
```

Chỉ dùng nếu contract AS có `tenant.access` và cả hai quyền thật sự cần. Thêm “scope bảo mật” tùy tiện không giúp hệ thống nếu client/AS không bao giờ cấp hoặc policy chưa phân định ý nghĩa.

### 9.4. Scope + role + object permission

```java
@PreAuthorize(
    "hasAuthority('SCOPE_orders.refund') " +
    "and hasAuthority('ROLE_FINANCE_OPERATOR') " +
    "and @refundPolicy.mayRefund(authentication, #orderId)"
)
```

Policy hợp lệ khi `ROLE_FINANCE_OPERATOR` được cấp từ nguồn tin cậy và có quy tắc hạn quyền.

### 9.5. Đừng hiểu wildcards như permission hierarchy mặc định

```text
SCOPE_orders.*
SCOPE_orders.read
SCOPE_orders.write
```

Trong `SimpleGrantedAuthority` và `hasAuthority` mặc định, `SCOPE_orders.*` là **một chuỗi cụ thể**, không tự bao gồm các scope khác. Nếu muốn wildcard hoặc hierarchy, phải dùng policy/authorization manager riêng có kiểm thử đầy đủ.

## 10. Những khác biệt dễ gây nhầm về `scope`

### 10.1. Một chuỗi chứa nhiều scope

Theo OAuth 2.0:

```json
{
  "scope": "orders.read orders.write"
}
```

Tập scope logic là:

```text
orders.read
orders.write
```

Không phải một authority duy nhất `SCOPE_orders.read orders.write`.

### 10.2. Không phải JSON array chuẩn mặc định của RFC 7662

Một AS có thể trả custom response:

```json
{
  "active": true,
  "scope": ["orders.read", "orders.write"]
}
```

**RFC 7662 định nghĩa `scope` là string**. Nếu provider trả array theo extension, phải biết Spring version/custom converter có normalize được hay không. Không được giả định mọi implementation tự hiểu string và array tương đương.

### 10.3. Trường `scp` không tự thay `scope`

Một số AS/JWT profiles sử dụng `scp`:

```json
{
  "active": true,
  "scp": ["orders.read", "orders.write"]
}
```

`scp` không phải cách thay thế mặc định được bảo đảm cho **`scope` của RFC 7662**. Nếu AS dùng extension, cần custom mapping rõ và test contract.

### 10.4. Trường scope bị thiếu

```json
{
  "active": true,
  "sub": "user-42"
}
```

Token có thể được coi **active** nhưng không mang quyền `orders.read`. Route yêu cầu `SCOPE_orders.read` phải từ chối, chứ không tự lấy scopes từ client registration hoặc cấu hình route để bù.

### 10.5. Scope rỗng

```json
{
  "active": true,
  "scope": ""
}
```

Kết quả mong đợi theo policy an toàn: không có `SCOPE_*` quyền nghiệp vụ. Không mặc định `SCOPE_admin` hoặc `ROLE_USER` khi field rỗng.

### 10.6. Trường scope sai kiểu

```json
{
  "active": true,
  "scope": 123
}
```

Nếu app yêu cầu scope theo RFC 7662, đây là response sai contract. Custom converter nên **fail closed hoặc loại bỏ quyền** theo policy đã định; không dùng `toString()` rồi tạo `SCOPE_123` mà không hiểu ngữ nghĩa.

### 10.7. Ký tự phân cách

RFC OAuth scope sử dụng **space-delimited string**. Không coi dấu phẩy hoặc dấu chấm phẩy là scope separator nếu AS–RS contract không định nghĩa:

```text
orders.read,orders.write
```

không đồng nghĩa mặc định với hai scopes `orders.read` và `orders.write`.

## 11. Câu hỏi “Principal là ai?” trong access token

OAuth access token có thể đại diện **người dùng** hoặc **service client**. Spring Security vẫn có `Authentication`, nhưng `getName()` và `sub` cần được hiểu theo grant/profile.

### 11.1. User-delegated access token

```json
{
  "active": true,
  "sub": "user-42",
  "client_id": "dashboard-web",
  "scope": "orders.read",
  "aud": "https://api.orders.example"
}
```

`sub` thường là user, `client_id` là ứng dụng đã xin token. Để cho phép đọc order, vẫn cần user/tenant permission.

### 11.2. Client credentials token

```json
{
  "active": true,
  "client_id": "invoice-worker",
  "scope": "orders.read",
  "aud": "https://api.orders.example"
}
```

Flow machine-to-machine có thể không có user end-user. Khi đó:

- Principal có thể định danh client/service theo AS/Spring profile.
- Không gắn token vào một user ngẫu nhiên để “cho qua owner check”.
- Domain policy phải có rule riêng cho service account: service nào được đọc loại order nào, ở tenant nào, khi nào.
- `SCOPE_orders.read` không tự cấp quyền mọi tenant cho service.

### 11.3. `authentication.getName()` không phải identity toàn cầu

Nếu có nhiều issuer:

```text
issuer A: sub=user-42
issuer B: sub=user-42
```

Không được mặc định là cùng người. Một identity key có thể gồm **issuer + subject**, hoặc dùng identity mapping được xác thực. Prefix `SCOPE_` không mang thông tin issuer.

## 12. Authorization Server: scope yêu cầu và scope được cấp

Một client có thể **yêu cầu**:

```text
scope = orders.read orders.write
```

AS có thể **chỉ cấp**:

```text
scope = orders.read
```

Khi RS introspect access token, nó chỉ nên sử dụng **scope mà AS xác nhận cho token đó**, không lấy request scopes ban đầu từ frontend.

### 12.1. Vì sao AS có thể cấp ít quyền hơn?

- User chỉ đồng ý quyền đọc.
- Client registration không cho phép quyền ghi.
- Tenant policy không cho phép write.
- Security policy/step-up authentication chưa được đáp ứng.
- Resource indicators giới hạn quyền theo audience.
- Grant bị điều chỉnh hoặc AS có chính sách cấp quyền tối thiểu.

### 12.2. Không dựa vào UI scope

Một UI có thể hiển thị nút “Xóa đơn” cho người dùng theo role cũ, nhưng RS vẫn phải kiểm tra **access token scope** và domain permission trước khi thực hiện DELETE. **Ẩn nút frontend không phải backend authorization.**

### 12.3. Không tự nâng scope trong resource server

Sai:

```java
// PHẢN VÍ DỤ: thêm quyền dựa vào request chưa đáng tin.
if ("true".equals(request.getHeader("X-Admin"))) {
    authorities.add(new SimpleGrantedAuthority("SCOPE_orders.delete"));
}
```

Đúng hướng: scope được dẫn từ **metadata AS đáng tin** hoặc từ policy authorization đã được xác minh, với kiểm soát privilege escalation và audit.

## 13. Khi audience sai, đúng scope vẫn phải bị từ chối

Đây là lỗi thiết kế rất thường gặp với nhiều API dùng chung một AS.

AS introspection trả:

```json
{
  "active": true,
  "aud": "https://api.billing.example",
  "scope": "orders.read"
}
```

Spring có thể ánh xạ `orders.read` thành `SCOPE_orders.read` theo metadata, nhưng **Orders API phải từ chối** vì token **không dành cho Orders**.

### 13.1. Công thức policy

```text
ALLOW =
    token.active == true
    AND token.aud includes expectedOrdersResource
    AND token has exact "orders.read" scope
    AND token is not expired/revoked
    AND senderConstraintValidIfRequired
    AND principalIsAllowedToRead(orderId, tenantId)
```

**Cấu hình mặc định `hasAuthority("SCOPE_orders.read")` không tự chứng minh expected audience đã được enforce**. Cần hợp đồng AS–RS và validator/authorization manager thích hợp.

### 13.2. Audience exact match

Đúng audience:

```text
https://api.orders.example
```

Những giá trị không được mặc định tương đương:

```text
https://api.orders.example.attacker.test
https://api.orders.example/other-resource
https://api.order.example
```

Tùy định nghĩa resource identifier của AS, so khớp phải dựa vào **định danh chính xác hoặc chính sách rõ ràng**, không so chuỗi prefix.

### 13.3. Token nhiều audience

```json
{
  "active": true,
  "aud": [
    "https://api.orders.example",
    "https://api.inventory.example"
  ],
  "scope": "orders.read inventory.read"
}
```

Orders chỉ xét những scopes/ngữ nghĩa được phép cho Orders, tiếp tục domain authorization; Inventory làm tương tự. Một token multi-audience làm tăng blast radius khi bị lộ, nên cần thiết kế resource isolation phù hợp.

## 14. Expiration, revocation và cache liên quan gì tới `SCOPE_`?

`SCOPE_orders.read` có thể được tạo từ introspection response **khi token đang active**. Nhưng token có thể hết hạn hoặc bị revoke sau đó.

### 14.1. Trạng thái quyền theo thời gian

```text
T0: AS introspection -> active=true, scope=orders.read
    Spring Authentication authorities=[SCOPE_orders.read]

T1: AS revokes T

T2: RS receives a new request with T
    -> Nếu introspect mới: active=false, DENY
    -> Nếu cache active cũ: nguy cơ stale ALLOW
```

Vì vậy **authority không phải một quyền vĩnh viễn**. Nó chỉ có giá trị trong phạm vi Authentication/context và thời điểm token state được xác minh.

### 14.2. RFC 7009 revocation

**RFC 7009** định nghĩa endpoint thu hồi token. Việc client/incident controller nhận HTTP 200 từ revoke endpoint **không tự chứng minh mọi RS đã nhìn thấy token inactive**, bởi caching hoặc propagation delay.

### 14.3. Cache metadata chứa cả scopes

Nếu RS cache một principal/metadata:

```json
{
  "active": true,
  "scope": "orders.read",
  "aud": "https://api.orders.example",
  "exp": 1893456000
}
```

thì cache có thể giữ cả ánh xạ `SCOPE_orders.read`. Cần:

- TTL dương hữu hạn.
- Không dùng cache sau `exp` nếu có.
- Cache namespace theo issuer/resource/introspection caller context.
- Invalidation/deny overlay theo revoke-to-deny SLO.
- Không cho cached allow cũ ghi đè authoritative deny mới.
- Không lưu raw token trong metric labels hoặc logs.
- Không áp scope metadata của token A cho token B hoặc issuer khác.

### 14.4. Tính TTL theo thời hạn

```text
remaining = max(
    0,
    expUnixSeconds - trustedNowUnixSeconds - skewMargin
)

positiveCacheTtl = min(configuredMaxPositiveTtl, remaining)
```

`exp` là **Unix seconds** theo profile; không nhầm milliseconds. `exp` có thể optional theo RFC 7662; nếu thiếu, phải có TTL hữu hạn theo contract hoặc không cache trong đường nhạy cảm.

### 14.5. Stale authority sau revoke

```mermaid
sequenceDiagram
    autonumber
    participant CL as Client / Attacker
    participant RS as Orders Resource Server
    participant CA as Introspection Cache
    participant AS as Authorization Server

    CL->>RS: Bearer T
    RS->>AS: Introspect T
    AS-->>RS: active=true, scope=orders.read
    RS->>CA: Cache principal with SCOPE_orders.read
    Note over AS: AS revokes T
    CL->>RS: Replay T
    RS->>CA: Read cached principal
    CA-->>RS: Cached authority may be stale
    AS-->>CA: Trusted revoke event (if supported)
    CA->>CA: Evict / authoritative deny
    CL->>RS: Replay T
    RS-->>CL: 401 invalid_token
```

**Authority tên đúng không bù được việc token state đã stale.** Test revoke phải xác minh RS thực sự từ chối token cũ trong thời gian mục tiêu.

## 15. Spring không tự bảo đảm mọi introspection metadata đều có quyền

### 15.1. `active:false`

```json
{
  "active": false
}
```

Không được tạo `SCOPE_*` từ một token inactive dù response có thêm metadata không hợp lệ.

### 15.2. `active:true` nhưng thiếu scope

```json
{
  "active": true,
  "sub": "user-42",
  "aud": "https://api.orders.example"
}
```

Token có thể được xác thực theo AS profile nhưng **không có scope cần thiết**. Endpoint có `hasAuthority("SCOPE_orders.read")` phải từ chối.

### 15.3. `active:"true"` sai kiểu

```json
{
  "active": "true",
  "scope": "orders.read"
}
```

RFC 7662 dùng JSON boolean. Một custom introspector không được tự ép chuỗi `"true"` thành bằng chứng hợp lệ mà bỏ qua contract.

### 15.4. AS caller HTTP 401

Nếu introspection endpoint trả **HTTP 401** do credential RS→AS sai, đừng suy token người dùng không có scope hay đã revoke. Đây là **lỗi caller authentication/dependency**, và RS phải không cấp quyền khi thiếu chứng cứ token hợp lệ.

### 15.5. AS outage

Nếu AS timeout/5xx và cache không còn hợp lệ, **fail closed**; có thể trả **503** qua handler thích hợp để phân biệt dependency error với invalid token, nhưng tuyệt đối không cấp scope mặc định.

## 16. Tùy biến authority mapping: khi nào cần?

Một số AS/provider có metadata hoặc policy khác:

- Scope nằm trong `scp` thay vì `scope` theo extension.
- Muốn **allowlist** scope mà Orders RS được phép hiểu.
- Có business permission riêng không nên gọi là OAuth scope.
- Cần chuyển đổi namespace, ví dụ chỉ chấp nhận `orders.read` và `orders.write`.
- Muốn thêm authority dựa trên dữ liệu **đã được xác minh từ nguồn có thẩm quyền**.
- Cần phân biệt user tokens và machine-to-machine tokens.

**Không nên tùy biến** nếu chỉ muốn `orders.read` thành `SCOPE_orders.read`: đó đã là mapping thông dụng của Spring Security opaque Resource Server.

### 16.1. Điểm extension `OpaqueTokenIntrospector`

Trong Servlet Spring Security, interface:

```java
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
```

Có thể tạo **decorator**:

1. Gọi delegate `OpaqueTokenIntrospector` đã cấu hình đúng AS.
2. Chỉ dùng principal/attributes **sau khi delegate đã xác minh token**.
3. Chuẩn hóa/giới hạn authorities theo chính sách RS.
4. Trả principal mới hoặc từ chối khi metadata thiếu điều kiện.
5. Không bỏ qua kiểm tra token active hoặc lỗi AS.
6. Không log raw token.

### 16.2. Ví dụ: allowlist các `SCOPE_` authorities

Một Orders RS chỉ hiểu ba scope:

```text
orders.read
orders.write
orders.delete
```

Implementation minh họa:

```java
package example.orders.security;

import java.util.List;
import java.util.Set;

import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

/**
 * Giới hạn authorities theo allowlist của Orders API.
 *
 * Delegate phải là introspector đã xác minh AS token status.
 */
public final class ScopeAllowlistIntrospector
        implements OpaqueTokenIntrospector {

    private static final Set<String> ALLOWED_AUTHORITIES = Set.of(
        "SCOPE_orders.read",
        "SCOPE_orders.write",
        "SCOPE_orders.delete"
    );

    private final OpaqueTokenIntrospector delegate;

    public ScopeAllowlistIntrospector(
            OpaqueTokenIntrospector delegate
    ) {
        this.delegate = delegate;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal verified =
                delegate.introspect(token);

        List<GrantedAuthority> restrictedAuthorities =
                verified.getAuthorities().stream()
                    .map(GrantedAuthority::getAuthority)
                    .filter(ALLOWED_AUTHORITIES::contains)
                    .distinct()
                    .map(name ->
                        (GrantedAuthority) new SimpleGrantedAuthority(name)
                    )
                    .toList();

        return new DefaultOAuth2AuthenticatedPrincipal(
            verified.getName(),
            verified.getAttributes(),
            restrictedAuthorities
        );
    }
}
```

**Phân tích:**

- Delegate **vẫn chịu trách nhiệm** xác thực token qua AS và kiểm tra `active`.
- Decorator **chỉ làm hẹp** tập authorities có prefix `SCOPE_` và được allowlist.
- Nếu AS trả `SCOPE_billing.admin`, code không biến nó thành quyền Orders.
- Nếu AS không trả scope cần thiết, không tự thêm quyền.
- Attributes từ delegate vẫn được giữ; audience/object checks **phải được triển khai thêm** ở policy thích hợp.
- Code intentionally **loại mọi non-scope authorities**, phù hợp nếu Orders RS không dùng role/permission khác. Nếu ứng dụng cần role, phải định nghĩa nguồn và policy rõ, không bỏ/giữ tùy tiện.
- Tùy phiên bản Spring, factory/principal implementation cụ thể có thể khác; kiểm tra Java imports và tests khi áp dụng.

### 16.3. Không viết decorator theo kiểu “nâng quyền”

Sai:

```java
// PHẢN VÍ DỤ: chưa kiểm tra provenance/policy.
List<GrantedAuthority> authorities = new ArrayList<>();
authorities.add(new SimpleGrantedAuthority("SCOPE_orders.read"));
authorities.add(new SimpleGrantedAuthority("SCOPE_orders.delete"));
return new DefaultOAuth2AuthenticatedPrincipal(
    "any-user",
    Map.of(),
    authorities
);
```

Đoạn code giả lập principal có mọi quyền, không dựa trên AS. Nếu đưa nó vào đường authentication, token bất kỳ có thể trở thành credential đặc quyền.

### 16.4. Không phụ thuộc URI/token prefix để cấp quyền

Một opaque token `opq_ADMIN_...` không chứng minh scope admin. Không dùng prefix, độ dài, issuer URL chưa verify hoặc substring từ raw token làm nguồn cấp `SCOPE_*`.

## 17. Tùy biến ánh xạ `scp` mà không làm mất trust boundary

Giả sử một AS theo hợp đồng trả extension:

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "scp": ["orders.read", "orders.write"]
}
```

**Cần biết**:

- `scp` có nguồn AS đã xác thực hay do client tự đưa vào?
- Nó có phải một JSON array of strings theo contract?
- Những giá trị nào được RS cho phép sử dụng?
- Có trùng lặp hoặc xung đột với `scope` string tiêu chuẩn không?
- Quy tắc nào áp dụng nếu cả `scope` và `scp` cùng xuất hiện?

### 17.1. Pseudocode mapping extension

```text
verified = trustedDelegate.introspect(rawToken)

if verified.active was not confirmed by trusted delegate:
    REJECT

if expectedAudience not in verified.aud:
    REJECT

rawScopes = readExactlyFromTrustedContract(
    verified.attributes,
    acceptedField = "scp",
    type = listOfStrings
)

authorities = []
for scope in rawScopes:
    if scope in RESOURCE_ALLOWLIST:
        authorities.add("SCOPE_" + scope)

return principalWithAuthorities(verified, authorities)
```

Đây là **pseudocode**; không phải API Spring chính thức. Không suy rằng mọi field `scp` của mọi AS có cùng kiểu/ý nghĩa.

### 17.2. Không “merge tất cả claims thành authorities”

Sai:

```text
for every attribute in introspectionResponse:
    authorities.add("SCOPE_" + attributeValue)
```

Một field như `sub`, `aud`, `client_id` hoặc `tenant_id` không phải OAuth scope. Mapping bừa bãi có thể gây privilege escalation hoặc collision.

### 17.3. Tôn trọng least privilege khi đổi mapper

Khi hệ thống trước đây chỉ nhận `scope` string, sau đó thêm `scp` array, phải có negative tests với:

- `scp` và `scope` trái ngược.
- `scp` chứa quyền ngoài resource.
- `scp` là object/number/null.
- `scp` trùng lặp, có ký tự lạ.
- `scp` chứa `orders.readall`.
- Provider đổi format nhưng không nâng version contract.

## 18. Tên authority có prefix sẵn trong metadata: tránh nhân đôi

Một số hệ thống legacy có thể trả:

```json
{
  "active": true,
  "scope": "SCOPE_orders.read"
}
```

Nếu converter thêm prefix bình thường, authority có thể trở thành:

```text
SCOPE_SCOPE_orders.read
```

Đây là **scope string khác** với `orders.read`. Không tự strip `SCOPE_` bằng substring trên mọi provider vì có thể xóa ý nghĩa của scope được AS định nghĩa thật.

Cần:

1. Định nghĩa scope vocabulary chung giữa AS và RS.
2. Quy định token `scope` lưu raw OAuth scope names không chứa prefix Spring, nếu đó là lựa chọn kiến trúc.
3. Chuyển đổi legacy bằng mapper có **allowlist và contract tests**.
4. Không tự tạo fallback chấp nhận cả `orders.read`, `SCOPE_orders.read` và `ROLE_orders.read` vô điều kiện.

## 19. `ROLE_ADMIN` và `SCOPE_admin`: không được coi là tương đương

Một attacker hoặc client không đáng tin có thể cố đưa scope `admin` vào yêu cầu token. Dù AS có cấp scope này theo một profile, ứng dụng **không nên tự hiểu** nó như role quản trị toàn hệ thống.

| Authority | Ý nghĩa nên được định nghĩa |
| --- | --- |
| `SCOPE_admin` | OAuth scope mang tên `admin` do AS cho phép; phải xác định resource/phạm vi |
| `ROLE_ADMIN` | Application role quản trị theo identity/domain policy |
| `PERM_TENANT_MANAGE` | Quyền quản trị một tenant trong domain |
| `SCOPE_orders.delete` | Phạm vi gọi API xóa order theo token |

### 19.1. Định nghĩa role mapping minh bạch

Nếu business yêu cầu service account có role operator dựa trên một entitlement ở AS, policy mapping cần:

- **Nguồn đã verify** và đúng issuer/resource.
- **Điều kiện cụ thể** chứ không dựa raw prefix token.
- **Role allowlist**.
- **Giới hạn tenant và object** khi role có tính theo tenant.
- **Audit** điều kiện cấp role và thay đổi.
- **Test** không có quyền khi metadata không đủ.
- Không cache role quá hạn policy nếu role có thể bị thu hồi ngoài token lifecycle.

**Không coi role từ frontend `X-Role`, query param hoặc cookie chưa verify là authority đáng tin**.

### 19.2. Role hierarchy không tự xuất phát từ OAuth scope

Một ứng dụng có thể định nghĩa role hierarchy `ROLE_ADMIN > ROLE_USER`. Điều đó không đồng nghĩa `SCOPE_orders.write` tự bao gồm `SCOPE_orders.read` hay `SCOPE_admin` bao gồm mọi `SCOPE_*`. Đây là hai hệ thống quyền có ngữ nghĩa khác nhau.

## 20. Spring Security Servlet và Reactive WebFlux

### 20.1. Servlet/Spring MVC

Các thành phần:

- `HttpSecurity` / `SecurityFilterChain`.
- `BearerTokenResolver` / `BearerTokenAuthenticationFilter`.
- `OpaqueTokenIntrospector`.
- `OAuth2AuthenticatedPrincipal`, `Authentication`, `GrantedAuthority`.
- `@EnableMethodSecurity` / `@PreAuthorize` khi có method policy.

Ví dụ cấu hình ở phần 7 áp dụng cho servlet stack.

### 20.2. WebFlux

Spring WebFlux dùng:

- `ServerHttpSecurity` / `SecurityWebFilterChain`.
- `ReactiveOpaqueTokenIntrospector`.
- Reactive authentication/authorization pipeline.

Ví dụ:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

import static org.springframework.security.config.Customizer.withDefaults;

@Configuration
class ReactiveApiSecurityConfiguration {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(
            ServerHttpSecurity http
    ) {
        return http
            .authorizeExchange(ex -> ex
                .pathMatchers("/actuator/health").permitAll()
                .pathMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .anyExchange().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(withDefaults())
            )
            .build();
    }
}
```

`SCOPE_` authority semantics có thể giống nhau khi mapper được cấu hình tương đương, nhưng extension point/transport khác. **Không dùng blocking Servlet `OpaqueTokenIntrospector` trực tiếp trên event-loop WebFlux** khi custom reactive stack.

### 20.3. CORS và CSRF không phải scope

CORS là browser enforcement policy, không thay token authentication. CSRF cần được phân tích nếu sử dụng browser cookie/session. Một API stateless Bearer token có threat model khác với BFF session cookie. **Không tắt CSRF mù quáng chỉ vì có `SCOPE_`**.

## 21. Sender-constrained token có thể có đúng scope nhưng vẫn bị từ chối

**`SCOPE_orders.read` không phải bằng chứng token holder đã chứng minh quyền sở hữu khóa.**

### 21.1. DPoP (RFC 9449)

DPoP-bound token có thể có:

```json
{
  "active": true,
  "scope": "orders.read",
  "aud": "https://api.orders.example",
  "cnf": {
    "jkt": "BASE64URL_JWK_THUMBPRINT"
  }
}
```

RS cần kiểm tra **DPoP proof** trong request client→RS: signature, public key thumbprint, `htm`, `htu`, `iat`, `jti`, `ath` và nonce nếu profile yêu cầu.

**Một Spring opaque-token introspector tạo `SCOPE_orders.read` không tự chứng minh DPoP verification đã được thực thi.** Nếu token yêu cầu sender constraint mà proof thiếu/sai, request phải bị từ chối.

### 21.2. mTLS certificate-bound token (RFC 8705)

AS có thể trả:

```json
{
  "active": true,
  "scope": "orders.read",
  "cnf": {
    "x5t#S256": "BASE64URL_SHA256_DER_CERT"
  }
}
```

RS/gateway phải kiểm tra client certificate đã xác thực trên TLS và so thumbprint với `cnf`. Nếu TLS terminate ở gateway, verified client certificate context phải được truyền qua trust boundary đáng tin, không tin `X-Client-Cert` do Internet caller tự khai.

### 21.3. Không downgrade về Bearer

Token DPoP/mTLS-bound vẫn có thể mang scope giống Bearer token, nhưng **không được chấp nhận như Bearer** khi proof/certificate thiếu chỉ vì authority có tên đúng.

## 22. BFF, browser và cách quyền đi vào API

Trong Backend for Frontend (BFF):

```mermaid
flowchart LR
    BR["Browser<br/>HttpOnly session cookie"] -->|"HTTPS"| BFF["Backend for Frontend"]
    BFF -->|"Authorization: Bearer opaque T"| RS["Spring Orders RS"]
    RS -->|"RFC 7662 introspection"| AS["Authorization Server"]
    RS -->|"domain permission check"| DB["Orders / Tenant Policies"]
```

Browser chỉ giữ session cookie; BFF giữ OAuth token server-side. Nhưng khi BFF gọi RS bằng access token, RS vẫn nhận:

```http
Authorization: Bearer opq_T
```

và kiểm tra `SCOPE_*` theo introspection.

### 22.1. BFF session role không tự thành OAuth scope

Một user có role `ROLE_CUSTOMER` tại BFF không có nghĩa access token mà BFF dùng đã được AS cấp `orders.read`. Phải cấp token đúng scope/audience hoặc thiết kế trusted service authorization riêng rõ ràng.

### 22.2. Cookie không thay authorization header ở RS

Việc browser có cookie hợp lệ với BFF không cho phép một HTTP client tự gọi RS bằng cookie đó, trừ khi RS có một session authentication system riêng đã được bảo vệ. `SCOPE_` thuộc Authentication từ OAuth token RS xác minh, không phải UI cookie tự khai.

### 22.3. XSS và token leakage

Nếu SPA trực tiếp giữ Bearer token, XSS có thể đọc/sử dụng token tùy storage/runtime. Opaque string bị đánh cắp vẫn là credential. Chỉ giảm scope không thay revoke/incident response, nhưng **least-privilege scope làm giảm tác động**.

## 23. Khi AS bị lỗi: không cấp `SCOPE_` dự phòng

Một RS opaque token cần introspection qua mạng trừ khi có cache policy hợp lệ.

| Kết quả introspection | Có nên tạo `SCOPE_*`? | Giải thích |
| --- | --- | --- |
| `active:true` và scope hợp lệ | Có, theo mapper/allowlist | Vẫn cần aud/time/permission checks |
| `active:false` | **Không** | Token inactive |
| HTTP 200 thiếu `active` | **Không** | Không đủ dữ kiện xác minh |
| `active:"true"` kiểu string | **Không** | Sai contract |
| AS HTTP 401 caller secret sai | **Không** | Lỗi credential RS→AS |
| AS HTTP 403 caller không được phép | **Không** | Không được introspect token |
| AS 5xx/timeout | **Không từ dữ liệu mới** | Chỉ cache hợp lệ theo policy hoặc fail closed |
| Cache metadata đã hết TTL | **Không** | Không còn dữ kiện tin cậy |
| Token bị authoritative deny | **Không** | Deny mới ưu tiên |
| Token đúng scope nhưng sai audience | **Không cho Orders** | Không cấp quyền vào RS này |

Không viết:

```java
// PHẢN VÍ DỤ NGUY HIỂM:
try {
    return delegate.introspect(token);
} catch (Exception ex) {
    return principalWith(
        "SCOPE_orders.read",
        "SCOPE_orders.write",
        "ROLE_ADMIN"
    );
}
```

**Fail closed**: khi không có bằng chứng token hợp lệ thì không ALLOW. HTTP 401, 403 hoặc 503 phụ thuộc lỗi và API contract; riêng AS outage có thể được map 503 cho dependency error nếu handler thiết kế phù hợp.

## 24. Chống lỗi scope confusion và privilege escalation

### 24.1. Scope name gần giống

```text
orders.read
orders.readall
orders.read.public
orders.read:all
```

Chỉ `SCOPE_orders.read` đáp ứng `hasAuthority("SCOPE_orders.read")` theo exact match thông thường.

### 24.2. Scope có prefix “admin”

```text
admin
orders.admin
orders.read
```

Không suy scope `admin` cho phép mọi API hay tenant. Từng scope phải có **ngữ nghĩa rõ và expected audience**.

### 24.3. Nhiều AS cùng đặt tên scope

AS-A và AS-B đều có `orders.read` nhưng quy trình phê duyệt scope khác nhau. Nếu một RS tin cả hai, cần xác định issuer trust, expected audience và scope mapping riêng; không dùng tên scope giống nhau làm bằng chứng hai nguồn đáng tin ngang nhau.

### 24.4. Scope bị thu hẹp sau khi cấp

Nếu AS thực hiện downscoping, token mới có thể không có `orders.write` dù client từng nhận quyền đó. RS phải dùng **metadata của token hiện tại**.

### 24.5. Scope được cấp rộng hơn nhu cầu

Để giảm blast radius khi token bị lộ, AS nên cấp đúng scope cần thiết cho client/resource. RS cũng nên thiết kế protected routes đủ cụ thể, tránh dùng `authenticated()` cho API nhạy cảm.

### 24.6. Subject/tenant spoofing

`X-Tenant-Id` hoặc `X-User-Id` từ request không được biến thành verified principal attribute mà không có trust boundary. Nếu cần tenant từ URL, phải kiểm tra user/service có quyền trong tenant đó.

## 25. Testing `SCOPE_` với Spring Security

Cần tách **hai lớp kiểm thử**:

1. **Authorization rule tests**: khi Authentication có `SCOPE_orders.read` thì GET được xét tiếp; thiếu scope bị chặn.
2. **Introspection-to-authority contract tests**: khi AS trả `scope="orders.read"`, hệ thống thực tế có tạo đúng `SCOPE_orders.read` hay không.

Một test MockMvc chỉ chèn sẵn authority có thể chứng minh URL rule, nhưng **không chứng minh mapper thật hoạt động**.

### 25.1. Unit test quy tắc authority

```text
Given Authentication authorities = [SCOPE_orders.read]
When  GET /api/orders/ord-123
Then  pass URL-level scope gate

Given Authentication authorities = [SCOPE_orders.readall]
When  GET /api/orders/ord-123
Then  deny

Given Authentication authorities = [ROLE_ADMIN]
When  GET /api/orders/ord-123
Then  deny unless application policy explicitly permits role

Given Authentication authorities = []
When  GET /api/orders/ord-123
Then  deny
```

### 25.2. `spring-security-test` và `MockMvc`

Với Spring Security test support, có thể mock authenticated opaque principal nhằm test URL policy:

```java
// Đoạn minh họa test; imports tùy test setup.
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

import org.springframework.security.core.authority.SimpleGrantedAuthority;

// Khi test:
mockMvc.perform(
        get("/api/orders/ord-123")
            .with(opaqueToken().authorities(
                new SimpleGrantedAuthority("SCOPE_orders.read")
            ))
    )
    .andExpect(status().isOk());
```

**Điều kiện:** Test fixture phải có order và domain policy cho phép user giả tương ứng. Code là **minh họa trong test method**, không phải class test hoàn chỉnh.

**Quan trọng:** `opaqueToken()` test request post-processor **chèn mock authentication**, nên có thể bỏ qua đường gọi `OpaqueTokenIntrospector` HTTP thật. **Không dùng test này để tuyên bố mapping AS `scope` → `SCOPE_` đã được kiểm tra**.

### 25.3. Contract test introspection

Mock AS trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "sub": "user-42",
  "aud": "https://api.orders.example",
  "scope": "orders.read orders.write",
  "exp": 1893456000
}
```

Client test trình:

```http
GET /api/orders/ord-123 HTTP/1.1
Authorization: Bearer opq_SYNTHETIC_TEST_TOKEN
```

Kiểm tra end-to-end:

- RS gọi AS đúng `POST`, form body và caller authentication.
- AS response `active` được kiểm tra đúng boolean.
- `scope` được biến thành `SCOPE_orders.read`/`SCOPE_orders.write`.
- GET qua scope gate.
- Domain policy chặn object/tenant không phù hợp.
- Token active nhưng wrong audience vẫn bị từ chối.
- AS trả inactive hoặc timeout không tạo principal đặc quyền.

### 25.4. Unit test custom allowlist mapper

Với `ScopeAllowlistIntrospector`:

```text
Given trusted delegate returns authorities:
  SCOPE_orders.read
  SCOPE_orders.write
  SCOPE_billing.admin

When wrapper introspect(token)

Then resulting authorities:
  SCOPE_orders.read
  SCOPE_orders.write

And:
  SCOPE_billing.admin is absent
  token principal name and trusted attributes are preserved
```

Tương tự, kiểm tra delegate ném invalid-token/timeout thì wrapper **không nuốt exception để tạo principal**.

## 26. Ma trận kiểm thử tổng hợp

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| 01 | AS trả `scope="orders.read"` | Spring tạo `SCOPE_orders.read` theo mapper mặc định |
| 02 | AS trả `scope="orders.read orders.write"` | Hai authorities riêng biệt |
| 03 | AS trả `scope=""` | Không được tự thêm scope nghiệp vụ |
| 04 | AS trả thiếu `scope` | Route cần scope bị từ chối |
| 05 | AS trả `scope=null` | Không cấp scope mặc định |
| 06 | AS trả `scope=123` | Không cấp quyền ngoài contract |
| 07 | AS trả `scope=["orders.read"]` theo extension | Chỉ xử lý nếu mapper hỗ trợ rõ |
| 08 | AS trả `scp` thay `scope` | Không tự assume default mapping |
| 09 | AS trả cả `scope` và `scp` khác nhau | Quy tắc contract xác định hoặc reject |
| 10 | AS trả `scope="orders.readall"` | Không khớp `SCOPE_orders.read` |
| 11 | AS trả `scope="Orders.Read"` | Không khớp case-sensitive lowercase |
| 12 | AS trả `scope="orders.read,orders.write"` | Không tự split theo dấu phẩy |
| 13 | AS trả scope trùng lặp | Không nâng quyền; output ổn định theo mapper |
| 14 | AS trả `scope="SCOPE_orders.read"` | Không tự hiểu là `orders.read` |
| 15 | Client yêu cầu `scope=SCOPE_orders.read` | Không thay thế contract scope gốc |
| 16 | `hasAuthority("SCOPE_orders.read")` với exact authority | Cho qua scope gate |
| 17 | `hasAuthority("orders.read")` với default mapper | Không match |
| 18 | `hasRole("orders.read")` với default role prefix | Không match `SCOPE_orders.read` |
| 19 | `hasRole("ADMIN")` với `ROLE_ADMIN` | Role semantics hoạt động riêng |
| 20 | `hasRole("ADMIN")` với chỉ `SCOPE_admin` | Không auto-equivalent |
| 21 | `hasAnyAuthority(read,audit)` với audit | Pass theo OR policy |
| 22 | `hasAuthority(read) AND hasAuthority(tenant.access)` chỉ có read | Deny |
| 23 | Token `orders.write` nhưng GET đòi `orders.read` | Không tự suy write bao gồm read |
| 24 | Token `orders.read` nhưng POST đòi `orders.write` | 403 |
| 25 | Token `orders.read` nhưng DELETE đòi `orders.delete` | 403 |
| 26 | Token active nhưng chỉ có `profile.read` | Orders gate deny |
| 27 | Token active đúng scope nhưng `aud=Billing` | Orders deny |
| 28 | Token multi-audience có Orders và scopes phù hợp | Tiếp tục domain checks |
| 29 | Audience gần giống bằng prefix | Exact-match policy deny |
| 30 | `active:false` nhưng có `scope=orders.read` | Không tạo authenticated principal |
| 31 | AS HTTP 200 nhưng `active:"true"` | Reject |
| 32 | AS HTTP 200 thiếu `active` | Reject |
| 33 | AS HTTP 401 caller credential sai | Không cấp authority |
| 34 | AS HTTP 403 caller không được phép introspect | Không cấp authority |
| 35 | AS HTTP 5xx/timeout, cache hết hạn | Fail closed |
| 36 | Token đã hết `exp`, cache vẫn active | Không sử dụng stale authority |
| 37 | Token bị revoke, AS trả inactive lần mới | 401/deny |
| 38 | Token bị revoke nhưng cache active cũ | Đo revoke-to-deny và invalidate |
| 39 | Deny event đến trước old active response | Deny thắng stale allow |
| 40 | Cache authority từ issuer A áp cho issuer B | Chặn cross-issuer contamination |
| 41 | Cache authority của token A dùng cho token B | Chặn cross-token contamination |
| 42 | User đúng scope nhưng không phải owner | 403/404 theo domain policy |
| 43 | User đúng scope nhưng tenant khác | Deny |
| 44 | Service token client_credentials không có user `sub` | Domain service-account policy áp đúng |
| 45 | Token subject `user-42` từ hai issuers | Không tự coi cùng danh tính |
| 46 | Token scope admin nhưng role không có | Không tự nâng `ROLE_ADMIN` |
| 47 | Header `X-Role=ADMIN` do client khai | Không cấp authority |
| 48 | Header `X-Tenant-Id` giả | Không làm verified tenant |
| 49 | Custom introspector thêm `SCOPE_orders.delete` không có trong AS | Test phát hiện privilege escalation |
| 50 | Custom introspector allowlist chỉ Orders scopes | Không cấp Billing scope |
| 51 | Custom introspector thay delegate bằng stub always-active | Security review/negative test chặn |
| 52 | Custom mapper dùng `attribute.toString()` với JSON number/object | Contract test chặn |
| 53 | Method security chưa được enable | Integration test phát hiện |
| 54 | Self-invocation bypass `@PreAuthorize` | Regression test phát hiện |
| 55 | Route chưa khai báo, `anyRequest().denyAll()` | Deny |
| 56 | `authenticated()` thay scope check trên Orders | Test phát hiện token ít quyền vẫn vào |
| 57 | MockMvc `opaqueToken()` test pass | Chưa xem là bằng chứng AS mapping |
| 58 | AS mock trả valid scope nhưng wrong audience | Real contract test deny |
| 59 | AS mock trả valid scope nhưng wrong tenant | Domain contract test deny |
| 60 | DPoP-bound token đúng scope nhưng proof thiếu | Deny |
| 61 | DPoP proof `ath` hoặc `cnf.jkt` sai | Deny |
| 62 | mTLS-bound token đúng scope nhưng cert sai | Deny |
| 63 | Gateway forward `X-Verified-Role` do client khai | Không tạo authorities |
| 64 | JWT-looking token trình ở opaque introspection mode | AS contract quyết định, không tự verify JWT |
| 65 | Opaque token trình ở JWT mode | Không tự giải mã được thành JWT hợp lệ |
| 66 | Scope nhiều audience được dùng cho một API không được cấp quyền | Reject by aud/resource contract |
| 67 | Access token bị lộ nhưng chưa revoke | Scope least privilege làm giảm blast radius, không thay revoke |
| 68 | Introspection credential bị lộ | Rotate RS caller secret; không coi token user tự revoke |
| 69 | `SCOPE_orders.read` xuất trong error response với raw token | Redaction test chặn secret leakage |
| 70 | AS thay scope serialization sau nâng phiên bản | Contract tests phát hiện |
| 71 | WebFlux custom mapper dùng blocking introspection trên event loop | Architecture/performance test phát hiện |
| 72 | OAuth scope không có prefix nhưng Spring rule dùng `SCOPE_` | Positive path thành công |
| 73 | App có custom role prefix khác `ROLE_` | Role tests theo cấu hình, scope namespace độc lập |
| 74 | Scope wildcard `orders.*` | Không tự mở rộng trong `hasAuthority` mặc định |
| 75 | Parent role hierarchy được định nghĩa | Không tự đổi OAuth scope semantics |
| 76 | Cache principal tồn tại sau AS grant revocation | Policy invalidate/expiry đúng |
| 77 | Service account đúng `orders.read` nhưng không được truy cập tenant | Deny |
| 78 | Token chỉ `orders.read`, URL GET có object thuộc tenant khác | Deny trước khi trả dữ liệu |
| 79 | Metrics authority check ghi raw bearer header | Logging security test chặn |
| 80 | Scope mapper trả authorities với dữ liệu trùng lặp/lạ | Strict allowlist và schema rules |

Nên kết hợp **unit tests, MockMvc/WebTestClient, AS HTTP contract tests, database/domain policy integration tests** và môi trường nhiều region/cache. Chỉ dùng synthetic token và AS test fixture trong môi trường được phép, không gửi production token sang công cụ public.

## 27. Chẩn đoán lỗi thực tế theo triệu chứng

### 27.1. Token active nhưng API trả 403

Kiểm tra:

1. AS có trả `scope=orders.read` thật không?
2. Spring có authority `SCOPE_orders.read` hay không?
3. Rule đang dùng `hasAuthority("SCOPE_orders.read")` hay nhầm `hasRole("orders.read")`?
4. Client chỉ có `orders.write` nhưng endpoint cần `orders.read`?
5. `@PreAuthorize`/domain policy có chặn owner/tenant?
6. Có custom mapper loại scope vì allowlist không?
7. Có `aud`/issuer mismatch, sender proof hoặc route-specific policy không?

**Đừng sửa bằng cách đổi toàn bộ API thành `permitAll`**.

### 27.2. Introspection trả scope nhưng authorities rỗng

Có thể:

- `scope` sai kiểu hoặc nằm ở `scp` theo provider extension.
- Delegate/client parsing chưa normalize field.
- Custom introspector trả principal mới nhưng quên giữ authorities.
- Allowlist cố ý lọc hết scope không thuộc resource.
- Token bị inactive hoặc introspection lỗi nên authentication không được tạo.
- Test chèn mock principal không mô phỏng mapping thật.

Xem AS–RS contract và thử mock AS HTTP ở test environment; **không log raw token để debug**.

### 27.3. Một role admin không qua rule `SCOPE_orders.delete`

Đây có thể là hành vi **đúng**. `ROLE_ADMIN` và `SCOPE_orders.delete` khác namespace. Nếu nghiệp vụ muốn admin có khả năng delete, thiết kế policy explicit, ví dụ yêu cầu role+scope hoặc một OR rule đã được security review; không mở role thành mọi scope toàn hệ thống.

### 27.4. Thêm `SCOPE_` trong `application.yml` vẫn lỗi

Có thể team nhầm **scope yêu cầu AS cấp** với **authority Spring kiểm tra**. Nếu client xin `SCOPE_orders.read` nhưng AS chỉ cho phép `orders.read`, token endpoint có thể từ chối hoặc cấp giá trị khác. Dùng raw scope names trong OAuth contract.

### 27.5. Sau revoke, request vẫn được phép

Kiểm tra:

- AS đã commit token inactive chưa?
- RS có cache positive `active:true` còn hạn?
- Gateway/RS nào chưa nhận invalidation?
- Có stale introspection response ghi đè deny mới?
- Có đường backend bypass authentication?
- Access token khác trong cùng session vẫn active?

Tên authority đúng không ngăn replay khi cache/token state sai.

### 27.6. AS mất kết nối và các API trả 401/503

Đây là vấn đề **dependency của opaque-token introspection**, không phải scope naming. Phân biệt caller RS HTTP 401/403 với token `active:false`; kiểm tra timeout/TLS/connection pool/secret rotation. Không chế tạo `SCOPE_` authorities để giữ availability.

## 28. Bài thực hành end-to-end

Bối cảnh:

```text
Authorization Server:
  https://auth.example

Orders Resource Server:
  https://api.orders.example

OAuth scope vocabulary:
  orders.read
  orders.write
  orders.delete

Endpoints:
  GET    /api/orders/{id}
  POST   /api/orders
  DELETE /api/orders/{id}
```

### Thực hành 1 — Cấu hình opaque token

- Thêm Resource Server starter.
- Khai báo `introspection-uri` và caller credential được bảo vệ.
- Bật `oauth2ResourceServer(...opaqueToken...)`.
- Dùng `SecurityFilterChain` mặc định deny các route chưa khai báo.

### Thực hành 2 — Hiểu mapping scope

AS mock trả:

```json
{
  "active": true,
  "sub": "user-42",
  "aud": "https://api.orders.example",
  "scope": "orders.read"
}
```

Kỳ vọng `Authentication.getAuthorities()` có `SCOPE_orders.read` theo mapper đang dùng.

### Thực hành 3 — Gắn GET rule

```java
.requestMatchers(HttpMethod.GET, "/api/orders/**")
    .hasAuthority("SCOPE_orders.read")
```

Token có `orders.read` qua scope gate; token có `orders.readall` không qua.

### Thực hành 4 — Gắn POST/DELETE rules

```java
.requestMatchers(HttpMethod.POST, "/api/orders/**")
    .hasAuthority("SCOPE_orders.write")

.requestMatchers(HttpMethod.DELETE, "/api/orders/**")
    .hasAuthority("SCOPE_orders.delete")
```

Test token chỉ có `orders.read` không được POST/DELETE.

### Thực hành 5 — Wrong audience

AS trả `aud=Billing` nhưng scope vẫn `orders.read`. RS phải deny qua audience policy, dù `SCOPE_orders.read` có thể được mapper tạo.

### Thực hành 6 — Object-level authorization

Token có scope đúng nhưng `ord-999` thuộc tenant khác. Domain policy phải deny, không chỉ dừng ở `hasAuthority`.

### Thực hành 7 — So sánh role và scope

Tạo fixture có authority:

```text
ROLE_ADMIN
```

nhưng không có `SCOPE_orders.delete`. Kiểm tra route yêu cầu `hasAuthority("SCOPE_orders.delete")` không tự cho qua.

### Thực hành 8 — Custom mapping/allowlist

Thêm `ScopeAllowlistIntrospector` để chỉ chấp nhận Orders scopes. Test delegate trả `SCOPE_billing.admin` không làm RS cấp quyền Billing vào domain Orders.

### Thực hành 9 — Token revoked và cache

AS trả `active:false` cho token đã bị revoke. Đảm bảo authentication bị từ chối; nếu có cache, kiểm tra TTL/invalidation và thời gian revoke-to-deny.

### Thực hành 10 — AS outage

Giả lập timeout/HTTP 500. Không có cache hợp lệ thì RS **không ALLOW**, không thêm scopes giả khi dependency lỗi.

### Thực hành 11 — Sender constraint

Nếu token DPoP/mTLS-bound, thử trường hợp thiếu proof/cert. `SCOPE_orders.read` đúng **không đủ** để cho phép request thiếu binding.

### Thực hành 12 — Audit an toàn

Theo dõi 401/403, scope policy failures, audience mismatch và introspection latency **không log raw token, client secret hoặc metadata PII không cần thiết**.

## 29. Checklist production khi dùng `SCOPE_` prefix

1. **Hiểu `SCOPE_` là convention Spring**, không phải trường OAuth phải yêu cầu từ AS.
2. **Dùng scope names thô trong OAuth request**, ví dụ `orders.read`.
3. **Dùng `hasAuthority("SCOPE_orders.read")`** theo mapping mặc định.
4. **Không nhầm `hasRole` với `hasAuthority`** hoặc `ROLE_` với `SCOPE_`.
5. **Không suy role admin từ scope admin** nếu policy không định nghĩa.
6. **Dùng `SecurityFilterChain` để bảo vệ routes** và default deny hợp lý.
7. **Bật `@EnableMethodSecurity`** khi dùng `@PreAuthorize`.
8. **Test method proxy/self-invocation** nếu method security là boundary quan trọng.
9. **AS introspection phải trả `active` boolean true** cho token hợp lệ.
10. **Không dựa vào HTTP 200 introspection** để tự coi token active.
11. **Kiểm tra `scope` đúng kiểu string/contract**, không ngầm chấp nhận extension.
12. **Không mặc định scope khi field thiếu/rỗng**, đặc biệt quyền ghi/xóa.
13. **Exact match scope và case sensitivity**, không substring.
14. **Không suy `orders.write` luôn bao gồm `orders.read`**.
15. **Kiểm tra audience theo RS**, không chỉ scope.
16. **Phân biệt user và client-credentials principals**; không giả có user end-user.
17. **Kiểm tra owner/tenant/ACL** trên object từng request.
18. **Không tạo authorities từ HTTP headers chưa xác thực**.
19. **Không tạo principal có quyền cao khi AS timeout**; fail closed.
20. **Cache token metadata hữu hạn**, không vượt `exp` nếu có.
21. **Đảm bảo revoke propagation/deny overlay** theo security SLO.
22. **Không dùng cached authorities cho issuer/token/resource khác**.
23. **Không để stale allow ghi đè authoritative deny mới**.
24. **DPoP/mTLS phải verify sender proof khi profile yêu cầu**, không dừng ở scope.
25. **Custom mapper phải có allowlist và delegate đã xác minh token**.
26. **Không đưa scopes từ token chưa verify hoặc token prefix** vào authorities.
27. **Dùng test authorization rule và AS contract test riêng**.
28. **Không coi `MockMvc opaqueToken()` là test thực của introspection mapping**.
29. **Kiểm tra Servlet/WebFlux extension point đúng phiên bản**.
30. **Bảo vệ introspection URI/caller credential qua TLS và secret management**.
31. **Không log raw token, Basic caller secret và PII** trong diagnostics.
32. **Đo 401/403, scope mismatch, audience mismatch, AS latency và cache stale**.
33. **Tách issuer/tenant khi cần**, tránh subject và authority confusion.
34. **Định nghĩa và quản trị scope vocabulary** giữa AS, clients và từng RS.
35. **Xem lại Spring Security version/BOM** trước khi tùy biến introspector/converter.

**Kết luận:** Trong Spring Security OAuth 2.0 Resource Server sử dụng **opaque access token**, **`SCOPE_`** là quy ước ánh xạ OAuth **scope** đã được Authorization Server xác nhận qua **introspection** thành **`GrantedAuthority`** cho URL/method authorization. **`scope="orders.read"`** thường trở thành **`SCOPE_orders.read`**; ứng dụng kiểm tra bằng **`hasAuthority("SCOPE_orders.read")`**, không nhầm sang `hasRole` và `ROLE_`. Quy ước này giúp phân quyền rõ ràng nhưng **không tự đảm bảo token đúng audience, còn hiệu lực sau revoke, có sender proof, hay principal được phép truy cập object/tenant cụ thể**. Thiết kế an toàn phải giữ chuỗi kiểm tra: **token active → audience hợp lệ → scope exact → sender binding nếu có → domain authorization**, đồng thời quản lý cache/revocation và fail closed khi thiếu bằng chứng xác minh đáng tin.

### Tài liệu tham khảo

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** khái niệm scope, OAuth client, AS, RS và grant.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** cách dùng Bearer access token ở Resource Server, `invalid_token` và `insufficient_scope`.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active` và các metadata như `scope`, `aud`, `sub`, `client_id`, `exp`.
- **RFC 7009 — OAuth 2.0 Token Revocation:** trạng thái token sau revoke và tác động đến RS validation.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** resource/audience isolation.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** certificate-bound token và proof.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender-constrained access token.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** scope/least privilege và token security recommendations.
- **Spring Security Reference — OAuth 2.0 Resource Server: Opaque Tokens:** introspection và mapping scope authorities.
- **Spring Security Reference — Authorize HTTP Requests:** `hasAuthority`, request matchers và authorization decisions.
- **Spring Security Reference — Method Security:** `@EnableMethodSecurity`, `@PreAuthorize`, authorization expressions.
- **Spring Security Reference — Testing OAuth 2.0:** `spring-security-test` và mock opaque token authentication.
- **Spring Boot Reference — OAuth 2.0 Resource Server Auto-configuration:** `spring.security.oauth2.resourceserver.opaquetoken`.
- **OWASP API Security Top 10 — Broken Object Level Authorization:** quyền truy cập đối tượng/tenant.
- **OWASP Logging Cheat Sheet:** không ghi Bearer token/secret vào log và tracing.
- **OWASP Secrets Management Cheat Sheet:** quản lý introspection caller credentials.
