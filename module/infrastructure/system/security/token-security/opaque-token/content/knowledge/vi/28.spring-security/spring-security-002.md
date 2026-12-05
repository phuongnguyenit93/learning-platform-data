# Opaque token support trong Spring Security: cấu hình Resource Server với OAuth 2.0 Introspection

Khi xây dựng REST API bằng **Spring Boot** và **Spring Security**, một câu hỏi thường gặp là: “Làm thế nào để API chấp nhận **opaque access token**, xác minh token với Authorization Server (AS) và biến thông tin xác thực thành quyền truy cập API?”. Spring Security cung cấp **OAuth 2.0 Resource Server opaque-token support**, giúp Resource Server (RS) nhận Bearer token, gửi token tới **introspection endpoint** của AS và thiết lập `Authentication` trong `SecurityContext` khi kết quả hợp lệ.

Bài **“Opaque token support”** thuộc chương **Spring Security**, trong mô-đun **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Bài tập trung vào cơ chế **opaque access token trong OAuth 2.0**, phân biệt với JWT và cách Spring Security hỗ trợ **Token Introspection (RFC 7662)**. Ngoài cách chạy được ví dụ cơ bản, bạn sẽ biết những việc framework **không tự đảm bảo**: kiểm tra audience theo hợp đồng của ứng dụng, phân quyền object/tenant, sender constraint, cache invalidation, revocation và khả năng chịu lỗi khi AS không khả dụng.

**Phạm vi phiên bản:** Các ví dụ Java dùng kiểu cấu hình **lambda DSL quen thuộc của Spring Security 6.x với Spring Boot 3.x**, Java 17+. Tên class, factory, cấu hình HTTP client và API mở rộng có thể thay đổi ở phiên bản Spring Security mới hơn; khi áp dụng cần đối chiếu với dependency version thực tế. Các phần đánh dấu *pseudocode* minh họa thiết kế, không phải mã production có thể sao chép nguyên trạng.

> **Mục tiêu bảo mật:** Spring Security có thể giúp RS xác định token **`active: true`** và ánh xạ `scope` thành authorities, nhưng **token active không đồng nghĩa request được phép đọc mọi tài nguyên**. Ứng dụng vẫn phải enforce **audience, scope, thời hạn theo policy, quyền owner/tenant**, và **proof-of-possession** nếu profile token yêu cầu.

## 1. Hiểu vai trò Spring Security trong kiến trúc OAuth 2.0

Một ứng dụng Spring Boot có thể đóng những vai trò khác nhau:

| Vai trò | Chức năng | Trong bài này |
| --- | --- | --- |
| **OAuth Client** | Xin/refresh access token để gọi API thay user hoặc chính client | Không phải vai trò chính |
| **Authorization Server** | Phát hành, quản lý grant, introspect và revoke token | AS bên ngoài ứng dụng RS |
| **Resource Server** | Nhận access token và bảo vệ endpoint | **Vai trò chính** |
| **API Gateway** | Route và đôi khi xác minh token trước backend | Tùy kiến trúc, vẫn có trust boundary |

**Spring Security Resource Server opaque token support** thuộc ứng dụng **RS**; nó không biến ứng dụng thành AS, không tự tạo một revocation endpoint và không tự quản lý vòng đời refresh token cho client.

### 1.1. Opaque token nghĩa là gì?

Ví dụ token:

```text
opq_9Qk7J...opaque-reference...
```

Chuỗi này không có cấu trúc JWT chuẩn mà RS tự tin cậy để đọc claims. AS có thể lưu một token record và dùng chuỗi làm khóa tra cứu; hoặc AS có định dạng nội bộ khác. RS không nên phụ thuộc cách AS tạo chuỗi opaque.

**Resource Server hỏi AS**:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Authorization: Basic <rs-introspection-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_9Qk7J...opaque-reference...&token_type_hint=access_token
```

AS có thể trả:

```json
{
  "active": true,
  "sub": "user-42",
  "client_id": "dashboard-app",
  "scope": "orders.read orders.write",
  "aud": "https://api.orders.example",
  "token_type": "Bearer",
  "exp": 1893456000
}
```

Theo **RFC 7662**, `active` phải là **JSON boolean** trong phản hồi introspection thành công. Các trường `scope`, `aud`, `exp` không bắt buộc với mọi implementation theo chuẩn, nhưng một RS có thể **yêu cầu chúng theo hợp đồng AS–RS** để cấp quyền an toàn.

### 1.2. Luồng request trong Spring Security

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client / Browser / BFF
    participant S as Spring Security Filter Chain
    participant I as OpaqueTokenIntrospector
    participant AS as Authorization Server
    participant API as Orders Controller + Domain Policy
    C->>S: GET /api/orders/ord-123<br/>Authorization: Bearer T
    S->>S: Trích xuất Bearer token
    S->>I: introspect(T)
    I->>AS: POST /introspect, xác thực RS
    AS-->>I: active, scope, sub, aud, exp
    I-->>S: OAuth2AuthenticatedPrincipal / lỗi
    S->>S: Authentication + SecurityContext
    S->>S: Kiểm tra URL-level authorities
    S->>API: Principal có nguồn tin cậy
    API->>API: Kiểm tra tenant, owner, quyền đơn hàng
    API-->>C: 200 hoặc 401/403/404
```

Sơ đồ mô tả trường hợp **servlet stack**. Có thể thêm cache introspection hoặc policy ở gateway; mọi tối ưu đó phải giữ tính đúng đắn của token validation.

## 2. Những thành phần chính của Spring Security

| Thành phần | Vai trò |
| --- | --- |
| **`SecurityFilterChain`** | Khai báo security policy cho HTTP requests |
| **`HttpSecurity`** | DSL cấu hình authorization, session, CSRF và Resource Server |
| **`BearerTokenAuthenticationFilter`** | Tham gia xử lý Bearer token trên servlet request |
| **`OpaqueTokenIntrospector`** | Giao diện trừu tượng để xác minh token và lấy principal metadata |
| **`OAuth2AuthenticatedPrincipal`** | Principal được xây dựng từ thông tin token đã xác minh |
| **`BearerTokenAuthentication`** | Một dạng `Authentication` chứa principal, token và authorities |
| **`SecurityContextHolder`** | Cung cấp `SecurityContext` trong luồng xử lý request theo mô hình servlet |
| **`GrantedAuthority`** | Quyền dùng bởi `hasAuthority`, `@PreAuthorize` và access decisions |
| **`@EnableMethodSecurity`** | Bật method-level security nếu ứng dụng sử dụng annotation |
| **`ReactiveOpaqueTokenIntrospector`** | Giao diện tương ứng cho WebFlux/reactive stack |

Các class/luồng nội bộ có thể thay đổi chi tiết giữa các phiên bản. Điều quan trọng hơn tên một implementation là **trust contract**: đầu vào là chuỗi token từ request không tin cậy; đầu ra sau introspection là principal/authorities **chỉ đáng tin khi AS response và policy đã được kiểm chứng**.

### 2.1. Spring Security không tự giải mã opaque token

Một token có dạng giống JWT:

```text
eyJhbGciOi...eyJzdWIiOi...signature
```

vẫn có thể được gửi tới **opaque-token introspection** nếu RS cấu hình để hỏi AS, bởi trong cơ chế này RS không dựa vào việc giải mã định dạng. Ngược lại, việc cấu hình **JWT verification** không làm một opaque reference token ngẫu nhiên trở nên verify được.

**Cơ chế xác minh được chọn bằng cấu hình/hợp đồng**, không phải bằng mẹo nhận diện chuỗi có hai dấu chấm.

## 3. Thêm dependency cho Spring Boot Resource Server

Ví dụ ứng dụng **Spring MVC / servlet** với Maven:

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

Starter Resource Server cung cấp tích hợp Spring Security cần thiết cho OAuth 2.0 Bearer resource-server authentication.

Nếu ứng dụng đã dùng starter web hoặc starter security khác, **kiểm tra dependency management/version BOM của dự án** để tránh kéo nhiều phiên bản Spring Security không tương thích. Không thêm JWT verification chỉ vì muốn introspect opaque token.

### 3.1. Cần có Authorization Server độc lập

Ví dụ này giả định AS có:

- Endpoint introspection qua HTTPS.
- Credential cho **Resource Server** gọi introspection.
- Cơ chế trả `active` và metadata cần thiết theo RFC 7662.
- Token record/grant state để xử lý revoke theo thiết kế.
- Hợp đồng audience/scope/token type với Orders API.

Spring Security **không tự dựng AS** từ `introspection-uri`. Nếu endpoint hoặc credential sai, RS sẽ không có bằng chứng token hợp lệ.

## 4. Cấu hình opaque-token introspection trong application.yml

Ví dụ:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example/oauth2/introspect
          client-id: orders-resource-server
          client-secret: REPLACE_WITH_SECRET_FROM_SECURE_CONFIGURATION
```

Ba thuộc tính thường dùng:

| Thuộc tính | Ý nghĩa |
| --- | --- |
| `introspection-uri` | Endpoint AS mà RS gửi token tới để hỏi trạng thái |
| `client-id` | Định danh **caller introspection** được AS cấp quyền |
| `client-secret` | Bí mật để RS xác thực với AS theo cấu hình mặc định tương ứng |

**`client-id` ở đây không nhất thiết là `client_id` của ứng dụng đã xin access token.** Một token có thể được cấp cho `dashboard-app`, trong khi Orders RS introspect với định danh `orders-resource-server`.

### 4.1. Không đưa secret thật vào repository

Ví dụ YAML chứa placeholder để minh họa. Trong production:

- Lấy secret từ secret manager, vault hoặc environment injection có ACL thích hợp.
- Có thể sử dụng biến môi trường Boot tương ứng, ví dụ `SPRING_SECURITY_OAUTH2_RESOURCESERVER_OPAQUETOKEN_CLIENT_SECRET`.
- Không commit secret production vào Git, container image, dashboard hay ticket.
- Không in giá trị `client-secret` khi ứng dụng khởi động.
- Có quy trình rotation credential và đánh giá introspection failures.

Nếu AS yêu cầu **mTLS** hoặc **private_key_jwt** thay cho HTTP Basic ở endpoint introspection, **cấu hình ba thuộc tính trên chưa chắc đủ**. Cần cấu hình HTTP client/introspector hỗ trợ đúng phương thức xác thực mà AS yêu cầu.

### 4.2. Endpoint phải đến từ cấu hình tin cậy

Không làm:

```text
GET /api/orders?introspectionUrl=https://attacker.example/check
RS POST raw access token đến URL do client cung cấp
```

RS phải gửi credential tới **AS endpoint tin cậy được cấu hình sẵn**. Đừng lấy URL từ header, claim chưa verify hoặc phần prefix của opaque token; đó là rủi ro **SSRF và token leakage**.

## 5. SecurityFilterChain tối thiểu cho API stateless

Ví dụ dùng Spring Security 6.x lambda DSL:

```java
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
public class SecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http
            // Chỉ dành cho API stateless dùng Bearer token,
            // KHÔNG copy mù quáng sang app cookie/session.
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
                .requestMatchers("/api/me").authenticated()
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(withDefaults())
            );

        return http.build();
    }
}
```

**Điều được cấu hình:**

1. Request tới protected route cần `Authentication` hợp lệ.
2. Spring Security sử dụng **opaque token introspection** thay vì JWT signature verification.
3. Scope thường được ánh xạ thành authority bắt đầu bằng `SCOPE_`.
4. GET Orders yêu cầu `SCOPE_orders.read`.
5. POST Orders yêu cầu `SCOPE_orders.write`.
6. Các route không khai báo bị `denyAll` theo mặc định của ví dụ.

### 5.1. Về CSRF

Ví dụ tắt CSRF vì **giả định API stateless chỉ nhận Authorization Bearer token và không dùng browser cookie để tự xác thực thao tác**. Đây **không phải** khuyến nghị tắt CSRF trên mọi ứng dụng Spring.

Nếu ứng dụng có login form, BFF session cookie, Basic authentication từ browser hoặc các cơ chế browser tự gửi credential, phải phân tích **CSRF threat model** và có thể dùng chain/chính sách CSRF riêng.

### 5.2. Về session

`SessionCreationPolicy.STATELESS` tránh dùng `HttpSession` làm nơi lưu ngữ cảnh authentication cho Bearer API theo cấu hình này. Nhưng:

- Không có nghĩa ứng dụng không còn cache ở bất kỳ tầng nào.
- Không tự làm AS revoke token sau logout.
- Không tự giải quyết rate limiting, DPoP replay hoặc BOLA.
- Không nên áp cho một BFF cần session cookie nếu không có kiến trúc tách bạch.

### 5.3. Về mặc định chặn route

Đoạn `anyRequest().denyAll()` là lựa chọn **fail closed** cho ví dụ. Nếu ứng dụng có nhiều nhóm endpoint, hãy thêm rule rõ ràng hoặc chia nhiều `SecurityFilterChain` có `@Order` và matcher cẩn thận. **Một endpoint không được chain nào bảo vệ** có thể tạo lỗ hổng tùy cấu hình thực tế.

## 6. Spring Security xác thực Bearer token theo các bước nào?

Trên một protected request, đường logic chính có thể tóm tắt:

```mermaid
flowchart TD
    A["HTTP request vào Spring servlet stack"] --> B["SecurityFilterChain và BearerTokenAuthenticationFilter"]
    B --> C{"Tìm thấy access token đúng vị trí?"}
    C -->|Không| X["401/challenge hoặc xử lý public route"]
    C -->|Có| D["OpaqueTokenIntrospector.introspect(token)"]
    D --> E["HTTPS POST /introspect với AS"]
    E --> F{"AS active=true và response hợp lệ?"}
    F -->|Không| X
    F -->|Có| G["Tạo OAuth2AuthenticatedPrincipal"]
    G --> H["Ánh xạ scope -> GrantedAuthority"]
    H --> I{"HTTP route rule / method rule cho phép?"}
    I -->|Không| Y["403 hoặc từ chối theo policy"]
    I -->|Có| J["Domain owner/tenant authorization"]
    J --> K{"Đúng quyền tài nguyên?"}
    K -->|Không| Y
    K -->|Có| L["Controller/Service xử lý request"]
```

**Sơ đồ là mô hình khái niệm**. Vị trí quyết định 401/403 cụ thể và exception handling có thể khác tùy authentication entry point, access denied handler hoặc cấu hình nhiều filter chains.

### 6.1. Điều gì xảy ra khi introspection trả active=false?

Ví dụ:

```json
{
  "active": false
}
```

Mặc định, đường opaque-token validation **không tạo một authenticated principal hợp lệ**. Request được bảo vệ sẽ bị từ chối. Đây là **lỗi xác thực token**, không phải “có principal nhưng không đủ scope”.

### 6.2. HTTP 200 không tự có nghĩa token hợp lệ

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

HTTP 200 biểu thị request introspection đã được xử lý; **`active: false`** mới biểu thị token không active. Tránh viết custom introspector lấy `status == 200` làm điều kiện xác thực.

Tương tự, `active: "true"` là **string**, không phải boolean `true`. Custom adapter hoặc API giả lập AS không được ép kiểu thiếu kiểm soát.

## 7. Principal và GrantedAuthority từ metadata

Một response có:

```json
{
  "active": true,
  "sub": "user-42",
  "scope": "orders.read orders.write",
  "client_id": "dashboard-app"
}
```

Thông thường Spring Security ánh xạ mỗi scope thành một authority có prefix `SCOPE_`:

| Scope token | Authority |
| --- | --- |
| `orders.read` | `SCOPE_orders.read` |
| `orders.write` | `SCOPE_orders.write` |
| `profile.read` | `SCOPE_profile.read` |

Rule:

```java
.requestMatchers(HttpMethod.GET, "/api/orders/**")
.hasAuthority("SCOPE_orders.read")
```

đối chiếu **authority đầy đủ** `SCOPE_orders.read`, không tìm substring `read` trong chuỗi.

### 7.1. `scope` thiếu hoặc không có quyền

Nếu AS trả `active: true` nhưng không có scope, các route đòi `SCOPE_orders.read` **không nên được cho phép**. Một route chỉ dùng `authenticated()` có thể đủ cho thao tác “chỉ cần một principal”, nhưng không đủ cho nghiệp vụ cần scope cụ thể.

**Không tự mặc định quyền admin** khi AS thiếu metadata scope. Nếu dự án có custom authority mapper, phải có quy tắc và test riêng.

### 7.2. `sub`, `client_id` và `getName()`

`sub` thường định danh một subject; `client_id` định danh OAuth client. Trong client credentials flow có thể không có user cuối; không được mặc định mọi token là token người dùng.

**Không dùng `authentication.getName()` như một user ID toàn cầu** ở hệ thống multi-issuer mà chưa có contract mapping. Một `sub=user-42` của AS-A không mặc nhiên cùng người với `sub=user-42` của AS-B.

### 7.3. Controller minh họa

```java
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
            "name", authentication.getName(),
            "authorities", authentication.getAuthorities().stream()
                .map(GrantedAuthority::getAuthority)
                .sorted()
                .toList()
        );
    }
}
```

Ví dụ chỉ trả **một tập thông tin hạn chế để học**. Trong production, không tự trả toàn bộ introspection attributes, raw token, group metadata hoặc thông tin nhạy cảm để debug.

## 8. Cấu hình bảo vệ endpoint theo scope

Một Orders API có thể có:

| HTTP API | Scope cần có | Kiểm tra domain bắt buộc |
| --- | --- | --- |
| `GET /api/orders/{id}` | `orders.read` | Subject được xem order đó |
| `GET /api/orders` | `orders.read` | Chỉ trả orders thuộc tenant/owner được phép |
| `POST /api/orders` | `orders.write` | Được tạo order cho đúng tenant |
| `DELETE /api/orders/{id}` | `orders.delete` | Được xóa order này theo policy |
| `GET /api/me` | Principal hợp lệ | Không lộ metadata không cần thiết |
| `GET /actuator/health` | Public theo ví dụ | Không đưa secret vào health response |

Không vì `scope=orders.read` mà cho phép export toàn bộ orders hoặc đổi tenant tùy ý. **Scope là điều kiện quyền ở mức API**, không phải quyết định đầy đủ trên từng object.

### 8.1. Method-level security

Có thể viết:

```java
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
        "and @orderPolicy.canRead(authentication, #orderId)"
    )
    public OrderView readOrder(String orderId) {
        return repository.loadAuthorizedOrderView(orderId);
    }
}
```

Ở đây `orderPolicy` là **bean ứng dụng tự triển khai** để kiểm tra tenant, owner, quan hệ phân quyền, state tài nguyên hoặc delegation. `OrderRepository` và `OrderView` cũng là thành phần domain minh họa, không phải class Spring Security mặc định.

**`@EnableMethodSecurity`** cần được bật để những annotation này có hiệu lực theo cấu hình ví dụ. Đừng tin rằng thêm annotation vào code tự động bảo vệ mọi service method nếu method security không được kích hoạt hoặc lời gọi nội bộ không đi qua proxy phù hợp.

### 8.2. Chống BOLA

Ví dụ user-42 có token:

```json
{
  "active": true,
  "sub": "user-42",
  "aud": "https://api.orders.example",
  "scope": "orders.read"
}
```

Request `GET /api/orders/ord-999`, nhưng `ord-999` thuộc tenant khác. Dù token active và có `orders.read`, domain policy phải **DENY**. Đây là kiểm tra **Broken Object Level Authorization**, không có trong introspection protocol.

## 9. Spring Security opaque token khác JWT Resource Server thế nào?

Spring Security có hai mô hình thường gặp:

| Khía cạnh | `oauth2ResourceServer().opaqueToken(...)` | `oauth2ResourceServer().jwt(...)` |
| --- | --- | --- |
| Đầu vào | Chuỗi access token | JWT access token theo profile |
| Xác thực | Hỏi AS qua introspection/delegate | Verify JWS và claims theo cấu hình |
| Nguồn metadata | AS introspection response | Claims trong JWT đã verify |
| Phụ thuộc AS trên request | Có nếu không cache hoặc chưa có metadata hợp lệ | Không bắt buộc nếu local verifier có key |
| Revoke trước expiration | AS có thể báo inactive ở lần introspection mới | Signature verification offline không tự biết revoke |
| Rủi ro cache | `active: true` stale sau revoke | Denylist/state phụ trợ và key rotation nếu có |
| Scope → authorities | Có thể ánh xạ `scope` | Có thể ánh xạ JWT scope/scp |
| Audience/tenant/object | **Phải kiểm tra** theo app profile | **Phải kiểm tra** theo app profile |
| Token leakage | Bearer opaque có thể bị replay | Bearer JWT cũng có thể bị replay |

**Điều dễ nhầm:** “Opaque support” trong Spring Security không có nghĩa framework dùng mật mã riêng để xác minh chuỗi opaque. Nó dùng **AS như nguồn thẩm quyền**. Nếu AS outage, RS phải có chính sách kiểm soát việc không thể lấy metadata mới.

### 9.1. Không chọn cơ chế chỉ dựa vào hình dạng token

Một số AS có thể phát cả opaque AT và JWT AT cho những client/resource khác nhau. Khi đó cần **hợp đồng xác minh theo route/issuer**, không tự chuyển qua JWT mode chỉ vì token có dấu chấm. Nếu RS chấp nhận nhiều dạng token, phải cấu hình rõ trust profiles, không tạo fallback lỏng lẻo giữa các đường kiểm tra.

## 10. RFC 7662 introspection contract và schema validation

Một AS có thể trả:

```json
{
  "active": true,
  "token_type": "Bearer",
  "iss": "https://auth.example",
  "client_id": "dashboard-app",
  "sub": "user-42",
  "aud": ["https://api.orders.example"],
  "scope": "orders.read",
  "iat": 1893455700,
  "exp": 1893456000
}
```

**RS phải định nghĩa trường nào bắt buộc theo chính sách:**

- `active`: boolean `true` chính xác.
- `aud`: phải chứa expected audience của API.
- `scope`: phải có quyền cần thiết cho route hoặc method.
- `exp`: nếu được cấp, không được dùng token sau hạn; nếu thiếu, áp hợp đồng AS–RS.
- `iss` hoặc issuer context: phải phù hợp AS được cấu hình tin cậy.
- `sub`/`client_id`: xem theo profile user vs client credential.
- `cnf`: bắt buộc nếu token cần DPoP/mTLS binding.
- `token_type`: nếu profile yêu cầu, kiểm tra không bị lẫn token loại khác.

**Không phải mọi trường trên đều bắt buộc theo RFC 7662**. Ứng dụng có thể **yêu cầu thêm** trong trust contract; khi thiếu, fail closed thay vì đoán quyền.

### 10.1. Kiểm tra kiểu dữ liệu

| Dữ liệu | Đúng | Sai/không đủ theo policy |
| --- | --- | --- |
| `active` | `true` boolean | `"true"`, `1`, `null` |
| `aud` | Expected audience đúng string hoặc collection được hỗ trợ | Prefix match, host nhìn giống |
| `scope` | Tập scope nguyên vẹn | `contains("read")` substring |
| `exp` | Unix time seconds hoặc kiểu đã normalize theo library | Nhầm seconds với milliseconds |
| `sub` | Subject từ metadata đáng tin | Header `X-User-Id` do client tự gửi |
| `cnf` | Confirmation metadata có nguồn AS tin cậy | Client tự khai fingerprint chưa verify |

### 10.2. Không dùng HTTP response status thay `active`

- HTTP 200 + `active:false` → token không active.
- HTTP 401 từ introspection endpoint → RS caller có thể sai credential hoặc không đủ quyền.
- HTTP 503/timeout → AS dependency không có kết quả mới.
- JSON sai schema → không cấp quyền.

Không hợp thức hóa các lỗi dependency thành “token hợp lệ” hoặc tự cấp scope khi backend gặp lỗi.

## 11. Đặc biệt quan trọng: kiểm tra audience

Một cấu hình thông thường:

```java
.requestMatchers(HttpMethod.GET, "/api/orders/**")
.hasAuthority("SCOPE_orders.read")
```

**chưa phải ví dụ kiểm tra audience đầy đủ**. Nếu AS trả `scope=orders.read` cho token có audience Billing, việc chỉ check scope có thể không đảm bảo token được cấp cho Orders. Dù AS có thể lọc introspection theo RS caller, **nên xác định rõ hợp đồng và thực thi audience validation ở điểm thích hợp**.

### 11.1. Ví dụ token sai audience

```json
{
  "active": true,
  "aud": "https://api.billing.example",
  "scope": "orders.read",
  "sub": "user-42"
}
```

Orders API phải **DENY**, không chỉ dựa vào `active` và `orders.read`.

### 11.2. Decorator cho OpaqueTokenIntrospector

Spring Security cho phép mở rộng `OpaqueTokenIntrospector` để bổ sung policy. Ví dụ class Java chỉ minh họa bước **audience check**, và dùng một delegate đã được cấu hình đúng phương thức introspection:

```java
import java.util.Collection;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AudienceCheckingIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;

    public AudienceCheckingIntrospector(
            OpaqueTokenIntrospector delegate,
            String expectedAudience
    ) {
        this.delegate = delegate;
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // Delegate phải verify RFC 7662 "active" và AS trust.
        OAuth2AuthenticatedPrincipal principal =
                delegate.introspect(token);

        Object aud = principal.getAttribute("aud");

        boolean allowed =
                expectedAudience.equals(aud)
                || (aud instanceof Collection<?> values
                    && values.contains(expectedAudience));

        if (!allowed) {
            // Không log token hoặc toàn bộ metadata.
            throw new BadOpaqueTokenException(
                "Access token is not intended for this resource"
            );
        }

        return principal;
    }
}
```

**Điểm cần nhớ:**

1. Delegate phải là **introspector thật đã được cấu hình đáng tin**, không phải stub `active=true` cho mọi chuỗi.
2. Giá trị `aud` có thể được thư viện normalize khác nhau theo provider; kiểm tra kiểu và hợp đồng cụ thể.
3. Đoạn code chỉ kiểm tra audience, **không thay scope/object policy**.
4. **Không tin prefix**: `https://api.orders.example.evil.test` khác `https://api.orders.example`.
5. Không tự phát HTTP call tới introspection URL do token chỉ định.
6. Ngoài audience, có thể cần xác nhận issuer/subject/client/token type/expiration theo ứng dụng.

### 11.3. Wiring custom introspector

Có thể gắn một `OpaqueTokenIntrospector` vào Resource Server DSL:

```java
// Đoạn minh họa wiring; cần có bean policyIntrospector được
// xây dựng từ một HTTP introspection delegate hợp lệ.
@Bean
SecurityFilterChain apiChain(
        HttpSecurity http,
        OpaqueTokenIntrospector policyIntrospector
) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/**").authenticated()
            .anyRequest().denyAll()
        )
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(opaque ->
                opaque.introspector(policyIntrospector)
            )
        );
    return http.build();
}
```

Đây là **mẫu cấu trúc cấu hình**, không phải file hoàn chỉnh để đặt cạnh `SecurityConfig` tối thiểu ở trên. Chỉ dùng **một cấu hình SecurityFilterChain nhất quán**; tự tạo bean `OpaqueTokenIntrospector` wrapper dựa vào chính bean đó có thể tạo **circular dependency**.

Khi cần một custom delegate đầy đủ, chọn implementation/factory và HTTP client **phù hợp đúng phiên bản Spring Security** của dự án, sau đó bọc nó bằng decorator. Không tự sao chép lớp nội bộ từ phiên bản khác.

### 11.4. Vì sao không chỉ check `aud` ở Controller?

Nếu mỗi Controller tự kiểm tra, một endpoint mới có thể bị quên. Đối với invariant bắt buộc của toàn RS, nên thực thi ở **token validation / authentication policy** hoặc policy layer bắt buộc, kèm negative tests. Domain object authorization vẫn đặt ở service/domain.

## 12. Scope, role và claim mapping tùy chỉnh

Mặc định, `scope` từ introspection thường tạo `SCOPE_*` authorities. Ứng dụng có thể muốn:

- Map scopes nội bộ từ `scp` hoặc custom claim theo AS contract.
- Phân tách service-account scopes và user scopes.
- Giới hạn các authorities chỉ đúng namespace của RS.
- Từ chối metadata thiếu field profile bắt buộc.

### 12.1. Không nâng quyền từ dữ liệu tự khai

Sai:

```java
// Không dùng header client làm quyền thật!
String role = request.getHeader("X-Role");
if ("ADMIN".equals(role)) {
    allowDelete();
}
```

Đúng hướng: authorities phải đến từ **principal đã được xác minh**, sau đó được kiểm tra theo policy. Nếu ứng dụng map claim `roles` thành authorities, phải xác định **nguồn AS tin cậy, danh sách role cho phép và phạm vi resource**.

### 12.2. Quy tắc exact matching

Nếu route yêu cầu `SCOPE_orders.read`:

- `SCOPE_orders.read` → khớp.
- `SCOPE_orders.readall` → không khớp.
- `SCOPE_orders.write` → không khớp.
- `ROLE_ADMIN` → chỉ cho phép nếu **policy** nói admin có quyền đó, không suy ngược.

Không chuyển tất cả scopes từ mọi issuer thành quyền admin toàn hệ thống.

## 13. Kiểm tra thời hạn và trạng thái token

**AS chịu trách nhiệm chính** quyết định token có `active` hay không dựa trên expiration, revocation, grant policy và các yếu tố khác. Nhưng RS cần có chính sách rõ về:

- `exp` (Unix seconds) nếu AS cung cấp.
- `nbf`/`iat` nếu profile sử dụng và phù hợp validation.
- Thời điểm kiểm tra tại RS và clock skew allowance.
- Có cache introspection hay không.
- Revoke-to-deny SLO nếu token bị lộ.
- Request dài hoặc job bất đồng bộ cần kiểm tra lại quyền ở điểm nào.

Không nhầm `expires_in` do client nhận khi xin token với `exp` trong introspection response của RS. Client có thể nghĩ token còn hạn nhưng AS đã revoke; **RS phải theo authoritative validation**.

### 13.1. Expiration và caching

Ví dụ token có `exp` chỉ còn 10 giây, trong khi config cache định 60 giây:

```text
positiveTtl = min(
    configuredMaxCacheTtl,
    max(0, tokenExpiration - now - clockSkewMargin)
)
```

Cache `active=true` không được giữ tới 60 giây nếu token đã hết hạn sau 10 giây. Ngược lại, token còn hạn 10 phút vẫn có thể bị revoke ngay; cache TTL phải xét **mục tiêu thu hồi**, không chỉ expiration.

## 14. Caching opaque token introspection: nên làm gì?

Introspection qua mạng có latency và tải AS. Với ứng dụng có traffic cao, cache metadata là một lựa chọn vận hành — **không nên giả định framework mặc định bảo đảm cache policy phù hợp với security SLO**.

### 14.1. Không dùng `@Cacheable` đơn giản cho mọi token

Ví dụ nguy hiểm về tư duy:

```text
@Cacheable(token)
introspect(token) -> active=true

Cache vô hạn hoặc TTL vài giờ
AS revoke token
RS vẫn dùng active=true cũ
```

Rủi ro:

- Cached active stale sau revoke.
- Token đã `exp` nhưng cache chưa hết.
- Raw token trở thành cache key/logged metric.
- Cache của một issuer/caller bị dùng cho issuer/resource khác.
- Negative cache quá lâu làm user khó đăng nhập lại sau thay đổi hợp lệ.
- Timeout AS dẫn tới fallback `allow` không kiểm soát.

### 14.2. Thiết kế cache có kiểm soát

```text
function introspectWithSafeCache(rawToken, trustedContext):
    fp = HMAC(cacheKeySecret, rawToken)
    key = (trustedContext.issuer, trustedContext.resource, fp)

    if authoritativeDenyStore.has(key):
        return REJECT

    cached = introspectionCache.get(key)
    if cached exists and cached.notExpired:
        return cached.metadata

    metadata = callTrustedIntrospectionEndpoint(rawToken)

    if metadata.active is not exactly true:
        optionallyCacheNegativeBriefly()
        return REJECT

    validateRequiredMetadata(metadata, trustedContext)

    ttl = min(
        configuredMaxPositiveTtl,
        remainingTokenLifetimeIfKnown(metadata.exp)
    )

    if ttl > 0:
        introspectionCache.put(key, metadata, ttl)

    if authoritativeDenyStore.has(key):
        return REJECT

    return metadata
```

Đây là **pseudocode**, không phải implementation Spring production. Một giải pháp hoàn chỉnh cần:

- TTL hữu hạn và không vượt `exp` nếu có.
- Invalidation hoặc deny overlay khi có revoke.
- Atomicity/version handling để stale introspection không ghi đè deny mới.
- Namespacing theo issuer và caller/resource context.
- Rate limit, bounded cache, retry/backoff và single-flight khi phù hợp.
- Bảo vệ fingerprint HMAC key và raw token khỏi log.
- Không áp dụng `active=true` của AS-A cho AS-B.

### 14.3. Cache introspection khác cache authorization

Metadata `scope=orders.read` có thể được cache, nhưng quyền trên order `ord-123` có thể đã đổi sau đó. Object/tenant authorization cần policy/invalidation riêng. **Token metadata cache không tự tạo quyền sở hữu tài nguyên**.

## 15. Revocation: framework không thay thế AS token state

**RFC 7009 — OAuth 2.0 Token Revocation** cho phép client/authority được phép yêu cầu AS thu hồi token. Spring Security Resource Server **không phải nơi sở hữu grant** và không tự biết request revoke được gửi từ client nào.

Luồng:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client / BFF
    participant AS as Authorization Server
    participant RS as Spring Resource Server
    participant K as Introspection Cache
    C->>AS: POST /revoke token=T
    AS->>AS: Commit T revoked
    AS-->>C: HTTP 200
    C->>RS: Request cũ với T
    RS->>K: Kiểm tra cache
    K-->>RS: Có thể active=true stale
    Note over RS: Cần TTL/invalidation/deny đúng policy
    RS->>AS: Introspect T nếu cache không hợp lệ
    AS-->>RS: active=false
    RS-->>C: 401/invalid_token
```

**HTTP 200 từ revocation endpoint không chứng minh mọi RS đã chặn token**. Một access token opaque mới được introspect sau revoke thường cho kết quả `active:false` khi AS hỗ trợ revoke AT; nhưng cache vẫn có thể stale.

### 15.1. Phạm vi revoke

- Revoke **access token** không mặc nhiên revoke mọi RT.
- Revoke **refresh token** có thể ảnh hưởng AT liên quan tùy AS policy.
- Revoke **grant/refresh family** cần cơ chế AS thực sự hỗ trợ.
- Xóa `SecurityContext` hoặc logout web session **không tự revoke** AT ở AS.
- Key/certificate compromise có thể cần revoke **token gắn khóa cũ** và rotate key.

Muốn xác minh end-to-end, test cả AS state và request thực tại RS qua những regions/gateway liên quan.

### 15.2. Race với cached active

```text
T0: RS introspection T -> active=true đang trên đường mạng.
T1: AS commit revoke T, event v42 đến RS.
T2: RS đặt deny marker v42.
T3: Response active=true cũ tới RS.
Expected: Không được xóa deny marker v42.
```

Dù viết `OpaqueTokenIntrospector` decorator, cần giữ **deny precedence** trên cache; không cho một kết quả cũ làm token đã revoke “sống lại”.

## 16. Khả năng chịu lỗi: khi Authorization Server outage

Spring Resource Server opaque token phụ thuộc AS introspection trên **cache miss** hoặc khi không có cơ chế xác minh token cục bộ.

### 16.1. Các lỗi thường thấy

| Tình huống | Ý nghĩa | Hướng xử lý |
| --- | --- | --- |
| `active:false` | Token không được AS chấp nhận | Deny credential |
| Introspection HTTP 401 | RS caller authentication sai/hết hạn | Không cấp quyền, rotate/sửa credential |
| Introspection HTTP 403 | Caller RS không được AS cho introspect token hoặc endpoint | Không cấp quyền, điều tra policy |
| HTTP 5xx | AS hoặc dependency lỗi | Timeout, backoff, circuit breaker theo policy, fail closed |
| Timeout | Không có kết quả mới | Không tự coi token active |
| TLS hostname/cert invalid | Kênh AS không đáng tin | Từ chối, xử lý TLS |
| JSON thiếu `active` | Sai schema/hợp đồng | Từ chối |
| AS trả metadata thiếu `aud` bắt buộc | Thiếu bằng chứng policy | Từ chối |

### 16.2. “Fail closed” không nhất thiết là HTTP 401

**Không cấp quyền khi không có bằng chứng hợp lệ** là yêu cầu bảo mật. Nhưng việc trả lỗi cho client có thể phân biệt:

- **401**: token invalid, thiếu credential hoặc authentication fail.
- **403**: authentication hợp lệ nhưng không có scope/quyền theo policy.
- **503**: dependency AS không khả dụng và RS không thể xác minh mới.

Spring Security mặc định có thể ánh xạ exception introspection khác nhau tùy implementation và configuration; nếu muốn 503 trên dependency outage cần **thiết kế exception classification/handler phù hợp và kiểm thử**. Đừng bừa bãi bắt mọi `Exception` rồi biến thành `active=false` hoặc `active=true`.

### 16.3. Timeout và retry

Tùy SLA, nên cấu hình HTTP client introspection với:

- Connect timeout.
- Read/response timeout.
- Connection pool giới hạn.
- Concurrency/bulkhead.
- Retry rất hạn chế với backoff cho lỗi có khả năng tạm thời.
- Circuit breaker và monitoring.
- Bounded response body và TLS verification.

**Các thuộc tính cấu hình timeout cụ thể phụ thuộc HTTP client và Spring Security version**. Không tự bịa `spring.security.oauth2.resourceserver.opaquetoken.timeout` nếu framework không hỗ trợ property đó.

### 16.4. Availability không đồng nghĩa bỏ xác thực

Nếu AS outage, phương án là dùng **cached result còn hạn theo security policy** hoặc từ chối request. Không viết:

```java
// PHẢN VÍ DỤ: tuyệt đối không dùng trong production.
try {
    return introspect(token);
} catch (Exception ex) {
    return authenticatedAsAdmin();
}
```

Đây là **fail open**: một attacker có token bất kỳ hoặc token đã revoke có thể lợi dụng AS lỗi để truy cập API.

## 17. Mở rộng OpaqueTokenIntrospector: các điều nên và không nên

`OpaqueTokenIntrospector` là điểm mở rộng mạnh, nhưng cũng có thể trở thành **điểm yếu authentication** nếu triển khai sai.

### 17.1. Các use case hợp lý

- **Audience checking** theo API.
- Kiểm tra issuer/context/token type theo AS profile.
- Chuẩn hóa thông tin principal và authorities từ metadata đã verify.
- Tích hợp cache có TTL/invalidation đúng security SLO.
- Instrumentation latency và error classification **không log raw token**.
- Chặn token dựa trên authoritative deny state.
- Phối hợp policy riêng cho machine-to-machine token.

### 17.2. Anti-pattern

```text
if introspection HTTP 200:
    return principalWithAllAuthorities()

if AS timeout:
    return lastKnownPrincipalWithoutExpiry()

if scope absent:
    grant SCOPE_admin

if aud absent:
    allow every resource

if token begins with "internal_":
    skip introspection
```

Các nhánh trên làm yếu trust boundary giữa chuỗi credential không đáng tin và `Authentication` được Spring Security chấp nhận.

### 17.3. Authentication conversion phải giữ provenance

Nếu custom introspector ánh xạ `sub`, `client_id`, `tenant`, `scope` thành một principal/domain identity, hãy ghi rõ **issuer và kiểu token nào được phép cấp mỗi attribute**. Không dùng claim tự khai từ HTTP request để bổ sung quyền cao hơn những gì AS/RS domain policy cho phép.

## 18. Multi-issuer và multi-tenant Resource Server

Một Orders API có thể tin token từ AS-A và AS-B. Opaque token không có JWT `iss` tự xác minh offline, nên việc xác định AS cần một **trusted routing strategy**.

### 18.1. Không chọn AS theo token do client tự khai

Sai:

```text
token = request.Authorization
issuer = request.X-Issuer-Url
introspect(token, issuer + "/introspect")
```

Attacker có thể đổi `X-Issuer-Url` để RS gửi raw Bearer token tới host khác. Điều này gây SSRF/credential exfiltration.

Đúng hướng:

- Issuer/endpoint nằm trong **registry/allowlist** được quản trị.
- Gateway hoặc route có trust config đã xác minh.
- Token namespace/hint chỉ được dùng khi **AS binding đã được đảm bảo theo thiết kế**, không để token tùy ý chỉ định URL.
- Tách cache theo issuer, resource và caller context.
- Identity key nên gồm issuer + subject nếu multi-issuer.
- Đo/kiểm thử không gửi token issuer A sang endpoint của issuer B ngoài chính sách.

### 18.2. Multi-tenant authorization

Một token có `tenant_id` do AS trả có thể là **một dữ kiện đáng tin theo contract**, nhưng vẫn phải kiểm tra quan hệ user/tenant đối với object cụ thể.

Không làm:

```text
GET /api/tenants/tenant-other/orders
Authorization: Bearer token-for-tenant-a

RS dùng tenant ID trên URL làm quyền thay vì so với principal.
```

Ngay cả với đúng audience/scope, request vẫn bị từ chối nếu principal không có quyền với tenant được yêu cầu.

## 19. Opaque token support với DPoP và mTLS

Spring Security cấu hình `.opaqueToken(...)` cung cấp **introspection**. Nó **không tự chứng minh** Resource Server đã enforce mọi sender-constrained profile như DPoP hoặc certificate-bound token.

### 19.1. DPoP (RFC 9449)

DPoP access token có thể được AS gắn với `cnf.jkt`. Khi client gọi RS, nó phải gửi:

```http
GET /api/orders/ord-123 HTTP/1.1
Host: api.orders.example
Authorization: DPoP opq_DPOP_BOUND_ACCESS_TOKEN
DPoP: eyJ...SIGNED_DPOP_PROOF_EXAMPLE...
```

RS cần verify:

1. DPoP proof JWT có chữ ký hợp lệ từ public JWK.
2. JWK thumbprint theo **RFC 7638** khớp `cnf.jkt` đáng tin của token.
3. `htm`/`htu` đúng method và external URL.
4. `iat`/`jti` còn trong cửa sổ, proof không bị replay.
5. `ath` khớp access token; nonce nếu server yêu cầu.
6. Token `active=true`, audience/scope và domain authorization đều hợp lệ.

**Không coi `.opaqueToken(withDefaults())` là toàn bộ DPoP verifier.** Cần kiểm tra khả năng hỗ trợ của phiên bản Spring Security và thêm security filters/components được kiểm thử nếu profile yêu cầu. Không fallback `Authorization: Bearer` khi thiếu DPoP proof cho token bound.

### 19.2. mTLS certificate-bound token (RFC 8705)

AS introspection có thể trả:

```json
{
  "active": true,
  "cnf": {
    "x5t#S256": "BASE64URL_SHA256_DER_CERTIFICATE"
  }
}
```

RS hoặc gateway tin cậy cần:

- Xác minh client certificate trong TLS.
- Tính thumbprint của **client leaf certificate**.
- So với `cnf["x5t#S256"]`.
- Tiếp tục kiểm tra token active, audience, scope và quyền.

Nếu TLS terminate ở gateway, backend có thể chỉ thấy **certificate của gateway**, không phải cert client. Không dùng header `X-Client-Cert` tự khai; phải truyền verified client-certificate context qua trust boundary đã xác thực hoặc giao việc check binding cho gateway.

### 19.3. Khi bị lộ chuỗi token

Sender constraint giúp giảm khả năng attacker **chỉ có chuỗi AT** replay, nhưng không ngăn attacker có **cả private key**, hoặc XSS dùng key tại client runtime. Khi có compromise, phải đánh giá token/grant và khóa/chứng chỉ, không chỉ bật thêm `.opaqueToken(...)`.

## 20. Servlet Spring MVC và reactive WebFlux

Spring Security có hai stack. **Đừng dùng API servlet blocking trong một reactive application một cách vô ý**.

### 20.1. Servlet / Spring MVC

Các thành phần chính:

- `HttpSecurity`.
- `SecurityFilterChain`.
- `OpaqueTokenIntrospector`.
- `SecurityContextHolder` trong mô hình servlet.

Ví dụ `SecurityConfig` ở trên áp dụng cho trường hợp này.

### 20.2. Spring WebFlux

Mã minh họa theo kiểu cấu hình reactive:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

import static org.springframework.security.config.Customizer.withDefaults;

@Configuration
public class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain springSecurityFilterChain(
            ServerHttpSecurity http
    ) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers("/actuator/health").permitAll()
                .pathMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .anyExchange().authenticated()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(withDefaults())
            )
            .build();
    }
}
```

Ở WebFlux, custom introspection thường dùng **`ReactiveOpaqueTokenIntrospector`**, hoạt động theo kiểu non-blocking tương thích reactive HTTP client. Không gọi một thư viện blocking `RestTemplate`/`RestClient` trực tiếp trên event-loop cho mọi request.

**Cấu hình CSRF của WebFlux** phải được đánh giá theo mô hình browser/cookie hay token-based API; đoạn reactive minh họa trên không đặt giả định tắt CSRF. Nếu dùng stateless Bearer API cần cấu hình theo policy phù hợp.

## 21. API Gateway và Resource Server: ai xác minh token?

Có hai mô hình phổ biến:

### 21.1. Backend tự introspect

```text
Client -> Gateway (routing/TLS) -> Spring Orders RS
                                     |
                                     +--> AS introspection
                                     +--> domain object policy
```

Ưu điểm: RS không phụ thuộc vào identity header của gateway để xác thực token. Nhược điểm: có thể tăng AS load nếu nhiều backend và không có caching phù hợp.

### 21.2. Gateway là điểm xác minh chính

```text
Client -> Gateway (introspects + validates) -> Spring Orders RS
                           |
                           +--> authenticated identity context
```

Cần bảo đảm:

- Gateway validate **đúng expected audience và scope**.
- Gateway xóa identity headers do client tự khai.
- Backend chỉ được gọi từ gateway/service identity đáng tin.
- Gateway→backend có kênh xác thực và integrity.
- Backend vẫn kiểm tra **object/tenant authorization**.
- Không có debug port/alternate route bypass gateway.
- DPoP/mTLS nếu dùng được kiểm tra ở đúng trust boundary.

Không cấu hình Orders `permitAll` rồi tin `X-Verified-User` từ request chưa xác thực. Với gateway đã là enforcement point, chọn rõ mô hình trách nhiệm thay vì tin một header mặc định.

## 22. Phân biệt 401, 403 và dependency failure

| Trường hợp | HTTP phản hồi phù hợp | Ghi chú |
| --- | --- | --- |
| Thiếu Bearer token ở protected route | **401 Unauthorized** | Có thể có `WWW-Authenticate: Bearer` |
| Token introspection `active:false` | **401** + `invalid_token` | Token không hoạt động |
| Token sai audience | Thường **401** theo token validation policy | Không cho token cấp cho API khác |
| Token active nhưng thiếu scope | **403 Forbidden** + `insufficient_scope` khi phù hợp | Cần quyền khác, không tự refresh vô hạn |
| Token active nhưng sai owner/tenant | **403** hoặc **404** theo concealment policy | Chống BOLA |
| Introspection AS không khả dụng, không cache hợp lệ | **503** khi application handler hỗ trợ | Không cấp quyền; lỗi dependency |
| Caller RS bị AS từ chối | Không cấp quyền; alert vận hành | Không tuyên bố user token bị revoke |
| DPoP/mTLS proof không khớp | **401/challenge** theo profile | Không downgrade về Bearer |

Ví dụ Bearer:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Ví dụ thiếu scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.read"
```

**Không expose AS introspection credentials, raw token hoặc nội dung metadata nhạy cảm** trong error response.

## 23. Kiểm thử Spring Security opaque token

Nên kiểm thử **hai tầng**:

1. **Security integration test**: kiểm tra filter chain, principal, authorities, 401/403 và domain authorization.
2. **HTTP/introspection contract test**: dựng AS mock để kiểm tra request POST, caller auth, TLS/error semantics, body `active`, metadata, timeout, caching và revocation.

Một test `mock principal` không tự kiểm tra introspection HTTP. Một test `AS HTTP 200` không tự kiểm tra method-level domain authorization.

### 23.1. Unit test custom introspector

Với `AudienceCheckingIntrospector`, test:

```text
Given delegate returns:
  active principal
  aud = https://api.orders.example
When introspect(token)
Then return principal unchanged

Given delegate returns:
  aud = https://api.billing.example
When introspect(token)
Then throw invalid-token error

Given delegate returns:
  aud = [https://api.orders.example, https://api.inventory.example]
Then exact audience matching passes

Given delegate throws invalid/timeout
Then decorator does not fabricate an authenticated principal
```

### 23.2. MockMvc concept

Với Spring MVC, có thể kiểm thử request qua `MockMvc` và **mock `OpaqueTokenIntrospector`** để quan sát đường filter chain:

```java
// Pseudocode kiểm thử; @MockBean/@MockitoBean phụ thuộc phiên bản
// Spring Boot/Spring Framework của dự án.
when(introspector.introspect("test-token-read"))
    .thenReturn(principalWith(
        "sub", "user-42",
        "aud", "https://api.orders.example",
        "scope", "orders.read",
        "SCOPE_orders.read"
    ));

mockMvc.perform(get("/api/orders/ord-123")
        .header("Authorization", "Bearer test-token-read"))
    .andExpect(status().isOk());
```

**`principalWith(...)` là helper giả định của test fixture**, không phải Spring Security API sẵn có. Endpoint `ord-123` và domain policy phải được tạo trong fixture. Mục đích đoạn ví dụ là **test đường HTTP thực qua SecurityFilterChain**, không khẳng định code chạy nguyên trạng.

Có thể dùng test principal `OAuth2AuthenticatedPrincipal` với authorities `SCOPE_orders.read`; cần bảo đảm mock luôn mô phỏng **trạng thái token đã được introspector xác minh**, không chèn authorities để bỏ qua policy mà test đang cần đánh giá.

### 23.3. Contract test với mock Authorization Server

Một AS fixture có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "sub": "user-42",
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "exp": 1893456000
}
```

Test lần lượt:

- RS gửi **POST**, body có `token` và đúng caller authentication.
- AS trả `active:false`.
- AS trả JSON sai schema.
- AS trả `active:true` nhưng scope thiếu.
- AS trả wrong audience.
- AS timeout/HTTP 401/HTTP 500.
- AS revoke token khi cache còn active.
- RS dùng cache theo expected issuer/resource.

Dùng synthetic test tokens và AS mock trong môi trường được ủy quyền; **không gửi token production tới một HTTP mock/public test endpoint**.

## 24. Ma trận kiểm thử đầy đủ

| Test case | Kết quả mong đợi |
| --- | --- |
| Chưa cấu hình introspection URI | Startup/configuration fail theo setup; không âm thầm allow |
| Sai client ID/secret RS introspection | Authentication fail; protected API không cấp quyền |
| URI introspection dùng HTTP không bảo vệ | Policy/configuration review chặn môi trường production |
| Client gửi token ở Authorization Bearer header | Resource Server xử lý theo profile |
| Client không gửi token cho protected endpoint | 401/challenge |
| Client gửi nhiều credential mâu thuẫn | Từ chối theo token resolver policy |
| AS trả `active:true` + `orders.read` | Scope mapper tạo `SCOPE_orders.read` |
| AS trả `active:false` | 401 token invalid |
| AS trả `active:"true"` | Không coi là authenticated |
| AS trả `active:1` | Không ép kiểu thành true |
| AS trả thiếu `active` | Không cấp quyền |
| AS trả JSON sai/response quá lớn | Không cấp quyền; bounded processing |
| AS trả 401 vì caller credential sai | Không fail open |
| AS trả 403 vì caller introspection thiếu quyền | Không fail open |
| AS trả 500 hoặc timeout | Fail closed hoặc cache hợp lệ theo policy |
| Token active, đúng scope, sai audience | Từ chối |
| `aud` chứa host giả cùng prefix | Exact match, từ chối |
| Token multi-audience gồm Orders | Được xét tiếp chỉ khi profile cho phép |
| Metadata `aud` không có nhưng route yêu cầu | Từ chối |
| Token `scope=orders.readall` nhưng route đòi `orders.read` | Từ chối |
| Token có `orders.read` nhưng POST yêu cầu `orders.write` | 403 thiếu scope |
| Token có `orders.write` nhưng GET yêu cầu `orders.read` | Không tự suy quyền đọc trừ policy |
| Token có scope đúng nhưng subject không được xem object | 403/404 |
| Token có scope đúng nhưng tenant khác | Từ chối |
| `@PreAuthorize` chưa bật method security | Kiểm thử phát hiện annotation không bảo vệ |
| JWT-looking token được gửi vào opaque introspection mode | Theo AS contract, không tự verify JWT offline |
| Opaque token gửi vào JWT mode | Không giả định JWT signature verify được |
| Access token `exp` đã qua | Không chấp nhận theo AS/policy |
| Introspection `active:true` nhưng cache vượt `exp` | Không kéo dài token |
| AS revoke token, lần introspection sau trả false | RS từ chối |
| AS revoke token nhưng cache active còn lâu | Đo/kiểm tra revoke-to-deny SLO |
| Response active cũ đến sau deny event | Deny marker thắng |
| Event revoke trùng/đảo thứ tự | Không hồi sinh token |
| Gateway region A nhận revoke, region B chưa | Phát hiện propagation gap |
| RS cache sai issuer hoặc caller context | Không dùng metadata chéo |
| Client đưa introspection URL trong request | RS không fetch URL do client chọn |
| Client cố chèn `X-Verified-User` | Không tạo principal từ header giả |
| Backend bị gọi trực tiếp bỏ qua gateway | Từ chối/bị chặn network |
| BFF forward AT tới URL ngoài allowlist | Không gửi credential |
| DPoP-bound opaque token thiếu proof | Từ chối, không downgrade Bearer |
| DPoP proof hợp lệ nhưng `cnf.jkt` không khớp | Từ chối |
| DPoP proof `ath`/`htu`/`htm` sai | Từ chối |
| DPoP proof `jti` replay qua hai replicas | Chặn theo anti-replay policy |
| mTLS-bound token với cert khác | Thumbprint mismatch, từ chối |
| mTLS cert đến từ header client tự khai | Không tin |
| RS introspection TLS trust sai | Từ chối |
| Secret xuất hiện trong application log | Security regression test phát hiện |
| Token raw xuất hiện trong tracing/error response | Redact và kiểm tra audit |
| 401 token revoked khiến client refresh vô hạn | Client bounded retry/reauth |
| Grant/refresh token bị revoke | Không giả định AT cascade, test AS behavior |
| Controller `@AuthenticationPrincipal` nhận metadata user | Chỉ dùng thuộc tính đã xác minh và hạn chế trả ra |
| Cấu hình một chain bỏ quên admin/debug route | Route không được unprotected ngoài chủ đích |
| Reactive WebFlux dùng blocking introspection trực tiếp trên event-loop | Test/architecture review phát hiện |
| AS load cao, introspection latency tăng | Circuit breaker/timeout/capacity policy không fail open |
| Token khác cùng user ngoài phạm vi incident | Không tự revoke ngoài policy |
| Token active có scope admin nhưng object policy chặn | Domain authorization vẫn chặn |
| Client-id trong config RS khác token `client_id` | Không nhầm caller introspection với token client |
| AS outage và cache hết hạn | Protected API không tự ALLOW |
| Signed introspection response nếu triển khai RFC 9701 | RS verify JWT response đúng profile trước dùng metadata |

## 25. Debugging theo triệu chứng

| Triệu chứng | Nguyên nhân cần kiểm tra | Điều không nên làm |
| --- | --- | --- |
| Mọi request đều 401 | AS URI/credential sai, token inactive, principal parsing | Disable security |
| GET được, POST 403 | Thiếu `SCOPE_orders.write` hoặc CSRF policy không phù hợp | Bật `permitAll` cho POST |
| Token active, scope đúng nhưng 401 | Audience validator/issuer/token type/expiry | Bỏ kiểm tra audience |
| Token active nhưng 403 | Domain ACL, method security, scope mapper | Cấp role admin mặc định |
| AS 401 khi introspection | Caller client ID/secret/cert hết hạn hoặc bị từ chối | Dùng credential của client browser |
| Latency cao | Introspection network, AS load, timeout, cache | Cache active vô hạn |
| Token đã revoke vẫn dùng được | Cache stale, event lost, backend bypass | Chỉ test database AS |
| Một region fail, region khác OK | Cấu hình/caches/secret/AS routing lệch | Nới token policy cho cả hệ |
| DPoP token không hoạt động | Thiếu proof verifier, nonce, `htu` proxy | Fallback Bearer |
| mTLS cert mismatch | TLS terminator dùng sai cert context | Tin `X-Client-Cert` do client đưa |
| JWT mode hoạt động, opaque mode lỗi | Nhầm validation strategy | Parse opaque như JWT |
| Client không thể đọc response do CORS | CORS browser policy | Coi CORS là authentication |
| 503 tăng khi AS down | Không có cache hợp lệ hoặc dependency lỗi | Fail open |
| Bean circular dependency | Custom introspector inject chính nó | Bỏ toàn bộ validation |
| Method annotation không có tác dụng | Thiếu `@EnableMethodSecurity`/proxy boundary | Tin annotation mà không test |

### 25.1. Log và observability nên ghi gì?

- Introspection latency, timeout, HTTP class (không ghi caller Basic secret).
- 401 invalid vs 403 insufficient scope vs dependency failures.
- Issuer/resource namespace đã cấu hình.
- Cache hit/miss, positive TTL, stale/missing metadata.
- Revoke-to-deny latency theo RS/region.
- Audience/scope check failures, quyền object/tenant failures.
- DPoP/mTLS binding failures nếu áp dụng.
- Tần suất unknown-token/invalid input để phát hiện token spraying.

**Không log raw access token, refresh token, `Authorization` header, client secret hoặc nguyên introspection payload nhạy cảm**. Khi cần tương quan, dùng token fingerprint HMAC dẫn xuất có khóa bảo vệ nội bộ và tránh đưa fingerprint vào metric label số lượng vô hạn.

## 26. Bài thực hành end-to-end

Giả sử cần bảo vệ Orders API dùng Spring Boot 3.x:

**Thông số minh họa:**

```text
AS introspection:
  https://auth.example/oauth2/introspect

RS expected audience:
  https://api.orders.example

Scopes:
  GET /api/orders/{id}  -> orders.read
  POST /api/orders      -> orders.write

Principal:
  sub = user-42
  tenant = tenant-a
```

### Bước 1 — Bật opaque token support

- Thêm Resource Server starter.
- Cấu hình `introspection-uri`, `client-id` và `client-secret` qua nguồn an toàn.
- Tạo `SecurityFilterChain`, khai báo route permissions.
- Chọn đúng chế độ stateless/API hoặc session/BFF.

### Bước 2 — Kiểm tra positive path

AS trả:

```json
{
  "active": true,
  "sub": "user-42",
  "scope": "orders.read",
  "aud": "https://api.orders.example",
  "exp": 1893456000
}
```

Client gửi:

```http
GET /api/orders/ord-123 HTTP/1.1
Host: api.orders.example
Authorization: Bearer opq_TEST_READ_TOKEN
```

Spring xác thực và ánh xạ `SCOPE_orders.read`. Domain service chỉ trả order nếu user-42 thật sự được đọc `ord-123`.

### Bước 3 — Kiểm tra wrong audience

AS trả `aud=https://api.billing.example` nhưng scope vẫn `orders.read`. **Expected: DENY** qua audience validator, không dựa vào scope duy nhất.

### Bước 4 — Kiểm tra insufficient scope

AS trả đúng audience nhưng chỉ có `orders.read`. Client POST Orders. **Expected: 403** theo rule `SCOPE_orders.write`.

### Bước 5 — Kiểm tra revoked token

AS trả `active:false`. **Expected: protected API từ chối**, không tạo principal tin cậy.

### Bước 6 — Kiểm tra AS outage

Giả lập HTTP 5xx/timeout. Nếu không có cache metadata còn hạn và hợp lệ theo policy, **Expected: không ALLOW**; dùng 503 hoặc mapped error thích hợp theo handler.

### Bước 7 — Kiểm tra cache và revoke

Cache `active:true` trong thời gian hữu hạn, AS revoke token rồi test các region/gateway. **Expected: không vượt mục tiêu revoke-to-deny**, deny mới có ưu tiên response/cache cũ.

### Bước 8 — Kiểm tra owner/tenant

Token đúng audience/scope nhưng `ord-123` thuộc tenant khác. **Expected: 403/404**, không trả dữ liệu.

### Bước 9 — Kiểm tra token leakage

Kiểm tra access logs, APM, error tracker, traces và test snapshots **không chứa token thô hoặc client secret**.

### Bước 10 — Kiểm tra rollout thật

Sau khi canary, theo dõi 401/403, introspection latency, AS errors, cache hit/miss, backend bypass và domain authorization metrics. Không mở rộng rollout khi thiếu trust/identity guarantees.

## 27. Checklist production cho Spring Security opaque-token Resource Server

1. **Chọn đúng vai trò Resource Server**, không nhầm OAuth Client/Authorization Server.
2. **Dùng Resource Server dependency** tương thích Spring Boot/Security version.
3. **Cấu hình introspection URI tin cậy**, không cho request chỉ định endpoint.
4. **Quản lý introspection credentials bằng secret manager**, có rotation/audit.
5. **Dùng `SecurityFilterChain` rõ ràng**, mặc định deny với route chưa được cấp phép.
6. **Phân tích CSRF và session theo kiến trúc**; không tắt CSRF mù quáng nếu dùng cookie/BFF.
7. **Kiểm tra `active` boolean true**, không dùng HTTP 200 làm bằng chứng token active.
8. **Ánh xạ `scope` thành `SCOPE_*`** và test quyền chính xác theo route/method.
9. **Bổ sung audience validation** nếu AS–RS contract yêu cầu; không chỉ check scope.
10. **Tách issuer, subject, client và tenant context** khi multi-issuer/multi-tenant.
11. **Kiểm tra quyền object/owner/tenant** trong domain service, chống BOLA.
12. **Không tự parse opaque token như JWT**, không phát động fallback validation thiếu kiểm soát.
13. **Mở rộng `OpaqueTokenIntrospector` an toàn**, delegate tới nguồn AS tin cậy và fail closed.
14. **Giới hạn thời gian/độ lớn introspection HTTP**, cấu hình TLS, timeout, retry, connection pool.
15. **Cache có TTL hữu hạn**, không vượt `exp` và đúng caller/issuer/resource context.
16. **Có cơ chế revocation phù hợp**: invalidation hoặc deny overlay nếu cần revoke nhanh.
17. **Không để cached active cũ ghi đè deny mới**, test race và event order.
18. **Xác định AS outage policy**, không để thiếu metadata trở thành ALLOW.
19. **DPoP/mTLS nếu yêu cầu phải được verify bổ sung**, không giả định opaque DSL tự enforce binding.
20. **Không tin identity headers từ client**, bảo vệ gateway→backend trust boundary.
21. **Kiểm thử authn và authz riêng**: 401, 403, audience, scope, object, active=false.
22. **Dùng MockMvc/WebTestClient và mock AS contract**, không chỉ unit test controller.
23. **Không log raw Bearer/refresh token hoặc introspection secret**, kể cả trên error path.
24. **Theo dõi latency, AS failure, cache stale và revoke-to-deny SLO**.
25. **Đối chiếu API/version của Spring Security thực tế** trước khi triển khai class custom hoặc DSL nâng cao.

**Kết luận:** **Opaque token support trong Spring Security** cung cấp nền tảng để một Spring Boot **Resource Server** tiếp nhận Bearer token, thực hiện **OAuth 2.0 introspection** và tạo `Authentication`/`GrantedAuthority` cho URL- và method-level security. Nó giúp loại bỏ nhu cầu RS tự hiểu cấu trúc token opaque, đồng thời cho phép AS quyết định token còn `active` hay không. Nhưng cấu hình `.oauth2ResourceServer(...opaqueToken...)` **không thay thế** kiểm tra audience, object/tenant authorization, sender-binding DPoP/mTLS, quản lý timeout, caching và revocation. Một triển khai đúng cần coi introspection metadata là **đầu vào có thẩm quyền nhưng vẫn phải áp đúng ngữ cảnh và policy**, và không bao giờ fail open khi không có bằng chứng token hợp lệ.

### Tài liệu tham khảo

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** Client, AS, RS, grant và scope.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** HTTP Bearer token, `invalid_token`, `insufficient_scope`.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active` và metadata.
- **RFC 7009 — OAuth 2.0 Token Revocation:** thu hồi token trước hạn và phạm vi tác động.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** audience/resource phù hợp.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** mTLS token binding.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** DPoP proof và sender-constrained token.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** khuyến nghị an toàn OAuth 2.0.
- **RFC 9701 — OAuth 2.0 Token Introspection with JWT Response:** signed response nếu AS hỗ trợ profile.
- **Spring Security Reference — OAuth 2.0 Resource Server / Opaque Token:** cách cấu hình servlet và reactive resource servers.
- **Spring Boot Reference — OAuth 2.0 Resource Server Auto-configuration:** các thuộc tính `spring.security.oauth2.resourceserver.opaquetoken`.
- **OWASP API Security Top 10 — Broken Object Level Authorization:** kiểm soát quyền từng object.
- **OWASP Logging Cheat Sheet:** bảo vệ credential trong logs và telemetry.
- **OWASP Cross-Site Request Forgery Prevention Cheat Sheet:** đánh giá CSRF cho browser/session.
