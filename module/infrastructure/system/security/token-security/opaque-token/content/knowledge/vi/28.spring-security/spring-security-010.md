# Luồng xác thực Spring Security với OAuth 2.0 opaque access token

## 1. Bài toán: một request Bearer token đi qua Spring như thế nào?

Giả sử một ứng dụng `orders-mobile` đã được **Authorization Server (AS)** cấp một **opaque access token** và gọi API:

```http
GET /api/orders/42 HTTP/1.1
Host: orders-api.example.test
Authorization: Bearer otk_example_A1
Accept: application/json
```

`orders-api` là ứng dụng **Spring Boot** có cấu hình **Spring Security OAuth2 Resource Server**. Về mặt nghiệp vụ, request chỉ được thành công nếu:

1. Access token **còn hoạt động** theo AS, không bị thu hồi hoặc hết hạn.
2. Token thuộc **issuer** đáng tin, được cấp cho **audience/resource** tương ứng với `orders-api`.
3. Token có **scope `orders.read`** và đáp ứng các ràng buộc khác của hợp đồng AS–RS.
4. Người dùng/service principal gắn với token **có quyền đọc đơn hàng 42**, không chỉ có scope chung.
5. Nếu token **sender-constrained** bằng DPoP/mTLS, request phải có proof/chứng chỉ phù hợp.

Spring Security cung cấp các lớp để **đọc Bearer token từ HTTP request, xác thực nó, tạo Authentication và kiểm soát truy cập**. Nhưng **không phải mọi điều kiện bên trên đều được framework tự kiểm theo mặc định**: các điều kiện issuer/audience cụ thể, quyền theo đối tượng, chiến lược cache/revocation, sender-binding và xử lý lỗi AS có thể cần hợp đồng và cấu hình bổ sung.

Bài **“Luồng xác thực Spring”** thuộc chương **Spring Security** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Mục tiêu là hiểu **luồng thực thi từ Filter đến Authorization**, cách kết nối **RFC 7662 introspection**, so sánh opaque với JWT, và thiết kế **scope, audience, expiry, thu hồi, caching và fault tolerance** an toàn.

> **Quy tắc trọng tâm:** Trong Spring Security, **Authentication** trả lời “request đã được xác minh là chủ thể/Client nào?”, còn **Authorization** trả lời “request này có được phép truy cập API hoặc bản ghi cụ thể không?”. `active:true` của introspection **không** thay thế toàn bộ authorization tại RS.

## 2. Bức tranh hệ thống: Spring Resource Server không phải Authorization Server

| Thành phần | Nhiệm vụ chính | Không nên nhầm với |
| --- | --- | --- |
| **OAuth Client** | Xin access token và trình token tới API | Không tự quyết định token có active hay có quyền ở RS |
| **Authorization Server (AS)** | Cấp token, quản lý grant/refresh/revocation, triển khai introspection | Không phải controller kinh doanh của `orders-api` |
| **Spring Resource Server (RS)** | Xác minh token, áp dụng scope và quyền API | Không phát access token chỉ vì nhận Bearer header |
| **Token Introspection Endpoint** | Cho caller được xác thực hỏi trạng thái token theo RFC 7662 | Không phải API công khai trả full user profile |
| **Spring Security Filter Chain** | Chặn request trước controller và thực thi bảo vệ | Không phải cơ chế tạo OAuth grant |
| **Business authorization** | Kiểm ownership/tenant/entitlements cho order cụ thể | Không chỉ kiểm `SCOPE_orders.read` |

Ví dụ **Authorization Code + PKCE** xảy ra giữa Client và AS trước đó. Spring Resource Server trong bài **nhận access token đã cấp**, không cần biết mật khẩu của user và không tự gọi refresh-token grant cho Client.

**Opaque token** nghĩa RS thường **không suy metadata từ chuỗi token**. RS đưa token tới AS để introspect hoặc dùng một cơ chế xác minh đã được thiết kế tương đương. Spring có tích hợp cho mô hình này qua **`OpaqueTokenIntrospector`**.

## 3. Hai tuyến xử lý: Servlet MVC và Reactive WebFlux

Spring Security có hai kiến trúc:

| Kiến trúc | Điểm vào bảo mật | Token flow |
| --- | --- | --- |
| **Servlet / Spring MVC** | `DelegatingFilterProxy` → `FilterChainProxy` → `SecurityFilterChain` | `BearerTokenAuthenticationFilter`, `AuthenticationManager`, `OpaqueTokenIntrospector` |
| **Reactive / Spring WebFlux** | `SecurityWebFilterChain` trong reactive web filter chain | Reactive authentication components và `ReactiveOpaqueTokenIntrospector` |

**Không trộn trực tiếp các API Servlet và Reactive**. Phần code chính của bài dùng **Spring Boot 3.x / Spring Security 6.x, Java 17+, Servlet MVC**, bởi tên lớp/DSL có thể khác giữa phiên bản. **Khi triển khai trên Spring Security mới hơn, cần đối chiếu API/deprecation và dependency của đúng phiên bản đang chạy**; các nguyên tắc kiểm token, introspection và phân quyền vẫn giữ nguyên.

Không được lấy ví dụ `SecurityFilterChain(HttpSecurity)` trong bài rồi gắn vào dự án WebFlux chỉ vì cả hai đều gọi là Spring Security.

## 4. Điểm vào Servlet: từ container tới SecurityFilterChain

Trong ứng dụng Servlet, các filter của Spring Security được kết nối với Servlet container thông qua **`DelegatingFilterProxy`**. Proxy chuyển trách nhiệm vào **`FilterChainProxy`**, thường được đăng ký qua bean `springSecurityFilterChain`.

`FilterChainProxy` chọn **`SecurityFilterChain` đầu tiên có matcher phù hợp**. Filter chain đó có thể chứa các bước:

- Thiết lập/nạp **SecurityContext** cho request.
- Đọc Bearer credential và yêu cầu xác thực.
- Xử lý bảo vệ bổ sung, exception và các header security.
- Kiểm **authorization** theo route.

Thứ tự filter có ý nghĩa và **được framework cấu hình theo các filter đang bật**. Không nên tuyên bố một danh sách thứ tự cố định áp dụng mọi phiên bản, mọi filter và mọi loại cấu hình.

```mermaid
flowchart TD
    A[HTTP request tới Servlet container] --> B[DelegatingFilterProxy]
    B --> C[FilterChainProxy]
    C --> D{SecurityFilterChain nào khớp?}
    D -- API chain --> E[Security context + Bearer filter]
    E --> F[AuthenticationManager / provider]
    F --> G[Opaque token introspection]
    G --> H[Authentication trong SecurityContext]
    H --> I[AuthorizationFilter / method security]
    I --> J{Có quyền API/object?}
    J -- Có --> K[Controller / service]
    J -- Không --> L[Reject / access denied]
    D -- Chain khác --> M[Quy tắc security của chain đó]
```

**Điểm dễ mắc lỗi:** nếu cấu hình nhiều `SecurityFilterChain` với `@Order` và `securityMatcher` không đúng, một request có thể đi vào chain không bật Resource Server hoặc không có rule authorization phù hợp. Việc kiểm tra **matcher và thứ tự chain** là một phần của security review.

## 5. Luồng chuẩn: BearerTokenAuthenticationFilter đến introspection

Trong trường hợp Servlet opaque token, các lớp chính thường gồm:

1. **`BearerTokenAuthenticationFilter`** đọc giá trị Bearer token từ request bằng `BearerTokenResolver`.
2. Filter tạo yêu cầu xác thực dưới dạng **`BearerTokenAuthenticationToken`**.
3. Filter gọi **`AuthenticationManager`**, thường là `ProviderManager` chọn provider hỗ trợ loại yêu cầu.
4. Với opaque token, **`OpaqueTokenAuthenticationProvider`** sử dụng **`OpaqueTokenIntrospector`**.
5. Introspector hỏi AS về token; xử lý response theo hợp đồng.
6. Khi xác thực thành công, provider tạo **`BearerTokenAuthentication`** chứa principal và authorities.
7. Spring lưu `Authentication` vào **`SecurityContext`** của request; các bước authorization và controller có thể truy cập chủ thể.
8. **`AuthorizationFilter`**, method security và business policy quyết định có được thực hiện thao tác không.

Tên lớp ở đây mô tả kiến trúc phổ biến của **Spring Security 6.x Servlet Resource Server**; các customization và phiên bản khác có thể thay đổi điểm nối.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant F as BearerTokenAuthenticationFilter
    participant M as AuthenticationManager
    participant P as OpaqueTokenAuthenticationProvider
    participant A as Authorization Server
    participant Z as Authorization tại RS
    participant B as Business Controller
    C->>F: GET /api/orders/42 + Bearer T1
    F->>M: BearerTokenAuthenticationToken(T1)
    M->>P: authenticate(T1)
    P->>A: RFC 7662 POST /introspect
    A-->>P: active và metadata được công bố
    P-->>M: BearerTokenAuthentication + authorities
    M-->>F: Authentication thành công
    F->>Z: SecurityContext có principal
    Z->>Z: Kiểm route + scope + business policy
    Z->>B: Cho phép nếu đạt tất cả điều kiện
    B-->>C: API response
```

**Khi token không hợp lệ**, pipeline **không đi tiếp tới controller như một authenticated principal**. Khi token hợp lệ nhưng thiếu quyền, authentication đã thành công nhưng authorization thất bại. Hai lỗi phải được phân biệt.

## 6. Điều gì xảy ra nếu request không có token?

Với cấu hình chỉ cho phép authenticated request:

```http
GET /api/orders/42 HTTP/1.1
Host: orders-api.example.test
Accept: application/json
```

Bearer filter không tìm thấy credential hợp lệ để xác thực. Quy tắc **`authenticated()`** của route yêu cầu có principal đã được xác minh. Kết quả thường là **401 Unauthorized** kèm **`WWW-Authenticate` Bearer challenge** khi resource server dùng Bearer scheme.

Nếu một route được khai báo `permitAll()`, request **không có token** có thể được phép tới controller. Tuy nhiên, **request mang token malformed hoặc invalid** vẫn có thể bị Bearer filter bắt lỗi trước khi authorization rule của route được áp dụng. Đừng suy ra rằng `permitAll()` buộc Spring bỏ qua mọi cơ chế xác thực cho request có Bearer header.

### Không nên tự parse token trong Controller

Ví dụ anti-pattern:

```java
// KHÔNG KHUYẾN KHÍCH: bỏ qua pipeline Spring Resource Server.
@GetMapping("/api/orders/{id}")
public Order getOrder(
    @RequestHeader("Authorization") String authorization,
    @PathVariable String id) {
  String token = authorization.replace("Bearer ", "");
  return orderService.readWithoutTrustedAuthorization(id, token);
}
```

Cách này có nguy cơ bỏ qua active/revocation, issuer, scope và lỗi Bearer parsing. **Hãy để Spring Security xác thực credential**, sau đó nhận `Authentication` đáng tin và áp dụng quyền nghiệp vụ.

## 7. Cấu hình phụ thuộc cho Spring Boot Resource Server

Ví dụ Gradle dành cho ứng dụng **Spring Boot Servlet**:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

Sử dụng **Spring Boot dependency management/BOM** của dự án để chọn phiên bản đồng bộ; không trộn `spring-security-*` nhiều major version tùy tiện.

Nếu ứng dụng chỉ cần nhận opaque access token, **không phải vì thế mà thêm Spring Authorization Server để tự cấp token**. AS là service riêng trừ khi kiến trúc được thiết kế kết hợp có chủ đích.

Nếu dùng Maven, các ý tưởng tương tự với `spring-boot-starter-oauth2-resource-server` và `spring-security-test`. Trong Spring Security version cụ thể, cần kiểm dependency cho introspection/JOSE theo tài liệu phiên bản đó.

## 8. Cấu hình introspection endpoint trong application.yml

Ví dụ cấu hình Spring Boot phổ biến cho opaque token:

```yaml
server:
  port: 8080

spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-api
          client-secret: ${RS_INTROSPECTION_CLIENT_SECRET}
```

Trong cấu hình này:

- `introspection-uri` trỏ tới endpoint AS mà RS **đã tin cậy qua cấu hình**.
- `client-id`/`client-secret` là credential của RS (hoặc introspection caller đã đăng ký) để được phép hỏi trạng thái token, **không phải** Client ID/secret của ứng dụng mobile.
- Secret nên được **injected từ secret manager/environment an toàn**, không commit literal production secret vào source code.
- Endpoint phải dùng **TLS** và RS phải xác minh chứng chỉ của AS.
- Không tạo URI introspection dựa trên `iss` hoặc một URL do người gọi API tự khai trước khi kiểm trust.

**Cấu hình URI và client credential không đồng nghĩa đã kiểm đủ issuer/audience cho từng token**. AS và RS cần **hợp đồng metadata** riêng; một số thuộc tính phải được RS kiểm bổ sung.

### Lưu ý mẫu YAML

Chuỗi `${RS_INTROSPECTION_CLIENT_SECRET}` ở trên minh họa **Spring property placeholder** cho biến môi trường. Không để log Startup in ra giá trị secret; xác định rõ cách secret được mount và rotate trong môi trường thực.

## 9. SecurityFilterChain cho API dùng opaque token

Ví dụ **Spring Security 6.x, Java 17+**:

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
public class ApiSecurityConfiguration {

  @Bean
  SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/api/**")
        .csrf(AbstractHttpConfigurer::disable)
        .sessionManagement(session ->
            session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults()))
        .build();
  }
}
```

**Giới hạn quan trọng của ví dụ:**

1. `csrf().disable()` chỉ được minh họa cho **API stateless thực sự dùng bearer header, không dựa vào cookie browser tự gửi**. Với BFF/session cookie, phải đánh giá CSRF và **không sao chép cấu hình disable** một cách máy móc.
2. `STATELESS` tránh dựa vào HTTP session cho authentication của API này; nó **không tự tắt mọi cookie, bảo vệ CSRF, CORS hoặc security headers khác**.
3. `securityMatcher("/api/**")` chỉ áp dụng cho các request `/api/**`; những request khác cần **security chain khác** hoặc một chính sách chặn mặc định.
4. `hasAuthority("SCOPE_orders.read")` kiểm **granted authority** sau introspection; **không tự biết user có quyền với một order cụ thể**.
5. Nếu AS không trả scope như contract, request phải không có quyền tương ứng; không map mặc định mọi token active thành `SCOPE_orders.read`.
6. Nếu RS đòi issuer/audience/exp và sender-binding, cần **kiểm bổ sung** theo hợp đồng; ví dụ này chưa tự hiện thực tất cả.

## 10. Một request đi qua từng lớp trong ví dụ

Giả sử Client gửi Bearer T1 với scope `orders.read`:

| Chặng | Đầu vào | Kết quả |
| --- | --- | --- |
| Servlet container | `GET /api/orders/42` | Chuyển tới Spring filter chain |
| `FilterChainProxy` | Request path | Chọn API chain khớp `/api/**` |
| `BearerTokenAuthenticationFilter` | `Authorization: Bearer T1` | Tạo `BearerTokenAuthenticationToken` |
| `AuthenticationManager` / provider | Credential T1 | Gọi opaque introspector |
| `OpaqueTokenIntrospector` | T1 | Đối chiếu token tại AS theo RFC 7662 |
| `OpaqueTokenAuthenticationProvider` | Principal và metadata | Tạo `BearerTokenAuthentication` đã xác thực |
| `SecurityContext` | Authentication | Cung cấp principal/authorities cho tầng còn lại |
| Request authorization | `GET` và `/api/orders/**` | Đòi authority `SCOPE_orders.read` |
| Service policy | `orderId=42` và principal | Kiểm user/tenant được xem order 42 |
| Controller | Request đã được phép | Trả dữ liệu |

Nếu ở bước introspection token `active:false`, request bị chặn **trước khi tới controller**. Nếu scope chỉ là `orders.write`, GET có thể bị **403** do thiếu `orders.read`. Nếu scope đúng nhưng user không có quyền order 42, business policy vẫn phải từ chối.

**Không log raw T1 để “nhìn cho rõ filter nào chạy”**. Dùng debug log có redaction, correlation ID và test instrumentation đã kiểm soát.

## 11. HTTP introspection RFC 7662 mà Spring cần thực hiện

Một request introspection điển hình:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-introspection-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=otk_example_A1&token_type_hint=access_token
```

Response thành công:

```json
{
  "active": true,
  "client_id": "orders-mobile",
  "sub": "orders-sub-89f",
  "scope": "orders.read",
  "aud": ["https://orders-api.example.test"],
  "iss": "https://auth.example.test",
  "exp": 1893456000
}
```

Sau khi token bị revoke, hết hạn hoặc không được AS coi là active trong ngữ cảnh caller:

```json
{
  "active": false
}
```

Điểm cần nhớ theo **RFC 7662**:

- `active` là field **bắt buộc** trong phản hồi introspection thành công.
- `scope`, `client_id`, `sub`, `aud`, `iss`, `exp` và nhiều field khác là **tùy chọn theo chuẩn**, nhưng có thể **bắt buộc trong hợp đồng AS–RS**.
- HTTP 200 kèm `active:false` **không có nghĩa token hợp lệ**.
- `token_type_hint` chỉ là **gợi ý**, không bảo đảm token được xác minh đúng loại nếu AS/RS không kiểm.
- Introspection phải được **xác thực và phân quyền caller**; RS không được truy vấn AS bất kỳ do Client chỉ định.
- AS không nên trả email/địa chỉ/hồ sơ người dùng nếu RS không cần.

Spring's opaque-token support dùng metadata trả về để tạo principal và authorities; tuy nhiên **Spring không thể tự suy policy issuer/audience của một API chỉ từ việc AS trả HTTP 200**.

## 12. Khi introspection thất bại, Spring xác thực ra sao?

Ba tình huống có ý nghĩa khác nhau:

| Tình huống | Ý nghĩa | Hướng xử lý |
| --- | --- | --- |
| HTTP 200, `{"active":true}`, metadata đủ | Token có thể hợp lệ theo AS | Tiếp tục issuer/audience/scope/rights |
| HTTP 200, `{"active":false}` | AS coi token inactive trong ngữ cảnh caller | Authentication thất bại, không vào controller |
| Timeout, DNS/TLS failure, HTTP 5xx, response malformed | **Không thể xác minh** hoặc lỗi AS | **Không cho phép**, nhưng phân loại lỗi vận hành |

**Fail closed** là bất biến quan trọng: khi RS không xác minh được credential, không tự giả lập `active:true` để giữ availability. Tuy vậy, cách **Spring Security mặc định biến ngoại lệ thành HTTP status** có thể phụ thuộc loại exception, provider và error handler. Không được giả định rằng framework **tự trả 503 cho mọi introspection outage**; nếu yêu cầu phân biệt `invalid_token` và lỗi dịch vụ, cần **exception translation phù hợp, test thật và tránh log secret**.

Một resource server **không nên yêu cầu người dùng đăng nhập lại** chỉ vì AS tạm mất mạng nếu token thực ra chưa bị xác nhận invalid; trải nghiệm người dùng và chính sách retry phải phản ánh nguyên nhân có thể biết.

## 13. Spring ánh xạ scope thành GrantedAuthority thế nào?

Theo mô hình tích hợp opaque token thông dụng, Spring chuyển scopes trong metadata thành **`GrantedAuthority` với tiền tố `SCOPE_`**.

```text
Introspection:
  "scope": "orders.read orders.write"

Spring authorities tương ứng:
  SCOPE_orders.read
  SCOPE_orders.write
```

Khi cấu hình:

```java
.requestMatchers(HttpMethod.GET, "/api/orders/**")
    .hasAuthority("SCOPE_orders.read")
```

Spring kiểm chính xác chuỗi `GrantedAuthority`. **`hasAuthority("orders.read")` không tương đương `hasAuthority("SCOPE_orders.read")`** nếu mapping mặc định được dùng.

Phân biệt:

- **Scope** là ràng buộc quyền do AS cấp trong grant/token.
- **GrantedAuthority** là representation quyền của Spring sau authentication.
- **Role** trong Spring thường có cách biểu diễn `ROLE_...` khi dùng các API `hasRole(...)` theo quy ước.
- **Permission trên bản ghi** như “được đọc order 42” phải được kiểm theo dữ liệu nghiệp vụ.

Đừng dùng `hasRole("orders.read")` để kiểm OAuth scope nếu không có **một mapping rõ ràng có kiểm thử**. Cũng không tự coi scope `orders.read` bao hàm `orders.write` hoặc ngược lại.

## 14. Scope được cấp, scope được yêu cầu và scope thực sự có hiệu lực

Ví dụ:

```text
Client request:     "orders.read orders.write"
AS grant permitted: "orders.read"
Issued access token scope: "orders.read"
RS route requires:  "orders.write"
Result:             DENY
```

Theo OAuth 2.0, scope là các token phân cách bằng **dấu cách**, **phân biệt chữ hoa/thường**; không có hierarchy/wildcard tự động trừ khi AS–RS contract định nghĩa riêng.

Một token có `SCOPE_orders.read` không có `SCOPE_orders.write`. Một token `orders.readall` không thể được xem là `orders.read` bằng cách dùng `String.contains("orders.read")`.

**Token introspection active:true chỉ là điều kiện cần**, không phải bằng chứng rằng mọi scope request đều được cấp. AS có thể cấp scope **hẹp hơn** scope Client từng yêu cầu. RS dựa trên **scope thực sự được phát** và các metadata được xác minh.

Nếu muốn tự định nghĩa hierarchy/role mapping, ghi trong policy, source of truth và test; không tự suy `admin` hay `*` có quyền toàn hệ thống khi không được hợp đồng quy định.

## 15. SecurityContext và principal trong Controller

Khi authentication thành công, Spring lưu **`Authentication`** trong **`SecurityContext`** của request hiện tại theo cách quản lý của Spring Security. Trong Servlet MVC, một controller có thể đọc **`Authentication`** hoặc **`@AuthenticationPrincipal`**:

```java
import java.util.Map;
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api")
class SessionController {

  @GetMapping("/whoami")
  Map<String, Object> whoami(
      Authentication authentication,
      @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {
    // Chỉ trả thông tin demo tối thiểu. Không dump all attributes.
    return Map.of(
        "authenticated", authentication.isAuthenticated(),
        "principalName", principal.getName());
  }
}
```

**Lưu ý:**

- `OAuth2AuthenticatedPrincipal` đại diện metadata tin cậy đã được introspect, **không bảo đảm `getName()` luôn là email hoặc đúng ID người dùng**. Định danh phải tuân theo hợp đồng issuer/AS.
- Không trả `principal.getAttributes()` nguyên vẹn trong API hoặc log, vì có thể chứa `sub`, Client, scope hoặc PII.
- Controller chỉ xuất hiện sau những rule authorization tương ứng. Ví dụ `/api/whoami` trong chain phần 9 bị `anyRequest().denyAll()` vì chưa cấp rule, dù có code controller.
- `SecurityContextHolder` mang ngữ cảnh request; đừng giữ `Authentication` trong biến static/global để tái sử dụng giữa người dùng.

### Rule cho endpoint demo có chủ ý

Nếu cần route này trong môi trường test, phải thêm rule được phê duyệt trước `anyRequest().denyAll()`:

```java
.requestMatchers(HttpMethod.GET, "/api/whoami").authenticated()
```

Đừng mở `/api/whoami` ra Internet trong production chỉ để debug identity metadata; cân nhắc vô hiệu hoặc hạn chế endpoint.

## 16. Authentication thành công chưa bảo đảm quyền trên tài nguyên

Giả sử introspection trả:

```json
{
  "active": true,
  "sub": "orders-user-89f",
  "scope": "orders.read",
  "aud": ["https://orders-api.example.test"],
  "iss": "https://auth.example.test",
  "exp": 1893456000
}
```

Người dùng có `orders.read` nhưng **đơn hàng 42 thuộc người khác**. `hasAuthority("SCOPE_orders.read")` sẽ cho đi qua kiểm tra route, nhưng controller/service **phải từ chối khi ownership/tenant không phù hợp**.

Ví dụ service policy:

```java
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.stereotype.Service;

@Service
class OrderReadService {
  private final OrderRepository orders;

  OrderReadService(OrderRepository orders) {
    this.orders = orders;
  }

  OrderDto readById(String orderId, Authentication authentication) {
    OAuth2AuthenticatedPrincipal principal =
        (OAuth2AuthenticatedPrincipal) authentication.getPrincipal();

    String issuer = principal.getAttribute("iss");
    String subjectRef = principal.getAttribute("sub");
    if (issuer == null || subjectRef == null) {
      throw new AccessDeniedException("Missing trusted identity reference");
    }

    Order order = orders.findById(orderId)
        .orElseThrow(OrderNotFoundException::new);
    if (!order.canBeReadBy(issuer, subjectRef)) {
      throw new AccessDeniedException("Object access denied");
    }
    return OrderDto.from(order);
  }
}
```

**Mã minh họa** giả định `OrderRepository`, `Order`, `OrderDto` và exception nghiệp vụ đã có. Kiểm tra **tenant, trạng thái đơn hàng, delegation và business rules** cần bổ sung tùy ứng dụng.

Việc dùng `sub` trong phép so quyền phải hiểu đúng namespace của nó: **issuer + tenant/resource** theo hợp đồng, không ghép hai `sub` trùng nhau ở hai AS khác nhau thành cùng một người.

## 17. Điều kiện issuer, audience và expiration tại Resource Server

Với opaque token, AS có thể biết đầy đủ metadata, nhưng **RS vẫn phải định nghĩa nó chấp nhận issuer và audience nào**.

| Trường | Ý nghĩa | Rủi ro nếu không kiểm |
| --- | --- | --- |
| `active` | AS coi token còn hiệu lực trong ngữ cảnh caller | Token revoked/expired được cấp quyền |
| `iss` | Nguồn phát token | Trộn trust domain, issuer confusion |
| `aud` | Resource Server được token hướng tới | Token của API A dùng nhầm ở API B |
| `exp` | Thời điểm hết hạn | Cache hoặc xử lý token quá hạn |
| `scope` | Quyền được cấp | Token active được dùng cho route vượt quyền |
| `sub`/`client_id` | Principal và OAuth Client | Identity mix-up, phân quyền sai |
| `cnf` | Sender-binding metadata nếu token yêu cầu | DPoP/mTLS-bound token bị chấp nhận như bearer |

Trong **RFC 7662**, các trường ngoài `active` là tùy chọn theo chuẩn. **Nhưng RS có thể và nên yêu cầu những trường cần thiết trong hợp đồng AS–RS**. Nếu API đòi audience/issuer/exp mà metadata thiếu, không suy ra “cho phép”.

Spring Security hỗ trợ opaque introspection và scope mapping, nhưng **việc kiểm issuer/audience cụ thể theo hợp đồng là trách nhiệm cấu hình/extension của RS**. Không nên coi `.opaqueToken(Customizer.withDefaults())` là bảo đảm tự động hoàn chỉnh tất cả policy của API.

## 18. Tùy biến OpaqueTokenIntrospector để kiểm issuer/audience

Trong Spring Security 6.x có thể dùng một `OpaqueTokenIntrospector` để bọc bước introspection chuẩn, rồi từ chối metadata không đạt policy. Mã ví dụ dưới đây dùng **`NimbusOpaqueTokenIntrospector`**, có mặt trong nhiều phiên bản Spring Security 6.x; khi chuyển phiên bản, hãy kiểm class/builder thay thế và exception contract của phiên bản đó.

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Collection;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Configuration
class OpaqueIntrospectionPolicy {

  @Bean
  OpaqueTokenIntrospector opaqueTokenIntrospector(
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
          String uri,
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
          String clientId,
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
          String clientSecret) {

    OpaqueTokenIntrospector delegate =
        new NimbusOpaqueTokenIntrospector(uri, clientId, clientSecret);
    String expectedIssuer = "https://auth.example.test";
    String expectedAudience = "https://orders-api.example.test";
    Clock clock = Clock.systemUTC();

    return rawToken -> {
      OAuth2AuthenticatedPrincipal principal = delegate.introspect(rawToken);

      String issuer = principal.getAttribute("iss");
      Object audience = principal.getAttribute("aud");
      Object expiresAt = principal.getAttribute("exp");

      if (!expectedIssuer.equals(issuer) ||
          !audienceMatches(audience, expectedAudience) ||
          !expiresInFuture(expiresAt, clock)) {
        throw new BadOpaqueTokenException(
            "Token does not meet resource server policy");
      }
      return principal;
    };
  }

  private static boolean audienceMatches(Object aud, String expected) {
    if (aud instanceof String value) return expected.equals(value);
    if (aud instanceof Collection<?> values) return values.contains(expected);
    return false;
  }

  private static boolean expiresInFuture(Object exp, Clock clock) {
    Instant instant;
    if (exp instanceof Instant value) {
      instant = value;
    } else if (exp instanceof Number value) {
      instant = Instant.ofEpochSecond(value.longValue());
    } else {
      return false;
    }
    return instant.isAfter(clock.instant());
  }
}
```

**Vì sao decorator có ích?** Sau khi delegate đã xác minh token qua AS, RS thực thi một lớp **điều kiện tin cậy riêng**. Với hợp đồng đã đặt ra, thiếu `iss`, `aud` hoặc `exp` sẽ khiến authentication không thành công.

**Những điều ví dụ chưa làm:**

- Kiểm `client_id`, token type, grant/security epoch, `nbf` hoặc scope policy theo yêu cầu hệ thống.
- Xử lý **AS outage** thành lỗi vận hành riêng thay vì `BadOpaqueTokenException`.
- Xác minh DPoP/mTLS `cnf` và proof của request hiện tại (introspector đơn thuần chưa có ngữ cảnh HTTP đầy đủ).
- Tạo WebClient với timeout, connection pool, TLS trust và retry policy riêng.
- Hỗ trợ nhiều issuer hoặc introspection endpoint khác nhau.

**Không tự cắt/ghép token hoặc regex để “kiểm aud”**; hãy kiểm metadata do AS tin cậy trả và bảo đảm chỉ nhận kiểu dữ liệu đã được thẩm định.

## 19. Nguy cơ khi tạo custom introspector không đúng

Một số anti-pattern:

```java
// SAI: tự chấp nhận mọi token, không hỏi AS.
OpaqueTokenIntrospector allowAll = rawToken ->
    new DefaultOAuth2AuthenticatedPrincipal(
        "any-user",
        java.util.Map.of("sub", "any-user"),
        java.util.List.of(
            new SimpleGrantedAuthority("SCOPE_orders.read")));
```

Mã trên chỉ phù hợp làm **test fake có phạm vi cô lập** nếu thiết kế test yêu cầu. Nó **không phải validator production**. Nếu vô tình được đưa vào production, mọi chuỗi token có thể biến thành principal có quyền.

Các lỗi khác:

- Bọc introspector rồi **catch tất cả exception** để trả principal cũ trong cache vô hạn.
- Coi HTTP 200 `active:false` là request thành công.
- Chỉ kiểm `scope`, bỏ `aud` hoặc issuer khác.
- Lấy token metadata từ request headers do Client tự khai.
- Khi AS outage, tạo principal tạm có quyền admin để “duy trì hệ thống”.
- Trả toàn bộ introspection JSON cho controller và frontend dù không cần.
- Tin `client_id` của metadata là bằng chứng **request HTTP hiện tại** thực sự do Client đó gửi, trong khi bearer token có thể bị sao chép.

**Không vì muốn giảm call introspection mà thay đổi ý nghĩa `active` hoặc phạm vi quyền**. Nếu cần caching, phải thiết kế cache rõ với TTL, trust context và thu hồi.

## 20. Spring Method Security và quyền trên đối tượng

Ngoài route authorization, Spring hỗ trợ **method security**:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {
}
```

Ví dụ:

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
class OrderCommandService {

  @PreAuthorize("hasAuthority('SCOPE_orders.write')")
  public void updateOrder(String orderId, UpdateOrderCommand command) {
    // Không dừng ở scope: vẫn phải kiểm user/tenant được sửa orderId.
    // Ví dụ thật sẽ gọi orderPolicy.canWrite(...) và validate state.
  }
}
```

**Đừng viết method annotation rồi bỏ service-level tenant/object check**. Một attacker có token `orders.write` hợp lệ vẫn không mặc nhiên được sửa order của người khác.

Lưu ý **Spring method security dựa trên proxy/interception** ở nhiều cấu hình; self-invocation trong cùng class có thể làm annotation không được áp dụng như kỳ vọng. Các kiểm tra quyền nghiệp vụ quan trọng nên có **test thực tế ở service boundary**, không chỉ dựa vào việc annotation có mặt trong source.

## 21. CSRF, CORS, session và security headers trong API

OAuth access token không tự tắt các vấn đề bảo mật web:

| Chủ đề | Quyết định |
| --- | --- |
| **CSRF** | Với API chỉ nhận Bearer header và không dùng browser cookie tự gửi, chính sách khác BFF/session cookie. Không disable CSRF cho cookie-auth app mà không đánh giá |
| **CORS** | Cấu hình origin/method/header theo Client và API; CORS không thay xác thực Bearer token |
| **Session** | `STATELESS` cho token-based REST thường hợp lý; không giữ SecurityContext xuyên user/tenant tùy ý |
| **TLS** | Bảo vệ token, introspection credential và metadata; không chấp nhận plain HTTP trên đường tin cậy |
| **Security headers** | Chống clickjacking/content type sniffing... tùy ứng dụng; không giải quyết OAuth scopes |
| **Cookie** | Nếu dùng BFF/session: Secure, HttpOnly, SameSite, CSRF/session lifecycle phù hợp |
| **Proxy** | Chỉ tin forwarded headers và client cert metadata qua trusted proxy |

**CORS không phải access control API thay cho OAuth**. Một service-to-service Client ngoài trình duyệt không chịu cùng ràng buộc CORS, nên RS vẫn phải xác minh token và quyền.

## 22. Nhiều SecurityFilterChain và yêu cầu deny-by-default

Một ứng dụng có thể có:

- `/actuator/health` công khai một số kiểm tra sức khỏe đã phê duyệt.
- `/api/**` yêu cầu opaque Bearer token.
- `/admin/**` yêu cầu authentication/authorization nghiêm ngặt khác.

Lỗi điển hình: API chain chỉ khớp `/api/**` nhưng không có chain bảo vệ `/admin/**`. Khi **không có `SecurityFilterChain` nào khớp**, một số endpoint có thể không nhận các bảo vệ mà người thiết kế tưởng đã cấu hình.

Mẫu suy nghĩ:

```text
Chain 1: /api/**       -> OAuth opaque token + scope/object policy
Chain 2: /admin/**     -> Admin-specific protection
Chain 3: mọi request  -> deny by default / protected fallback
```

Các chain có thể được sắp xếp bằng `@Order`, và `securityMatcher` giới hạn phạm vi mỗi chain. **Phải kiểm thứ tự/coverage bằng test**, nhất là khi thêm route mới hoặc đổi cấu trúc path.

Không coi `permitAll()` của một route duy nhất là cho phép bỏ qua **authentication filter** hoàn toàn; nếu token sai được gửi lên một endpoint public, pipeline có thể trả lỗi credential theo cách filter được cấu hình.

## 23. Authentication failure và access denied: 401 hay 403?

Spring Security phân biệt hai tình huống quan trọng:

- **Authentication failure:** Credential bị thiếu, malformed, revoked, expired hoặc không đáp ứng điều kiện token validation.
- **Access denied:** Credential đã được xác thực, nhưng principal không có đủ authority hoặc không được phép thực hiện thao tác.

Các thành phần xử lý có thể gồm **`AuthenticationEntryPoint`**, **`AccessDeniedHandler`** và các filter xử lý exception theo cấu hình. Với OAuth Bearer, Spring có các thành phần như `BearerTokenAuthenticationEntryPoint` và `BearerTokenAccessDeniedHandler` để tạo response phù hợp.

| Tình huống | Quyết định bảo mật | HTTP thường phù hợp |
| --- | --- | --- |
| Không có Bearer token cho route bảo vệ | Chưa xác thực | **401** với `WWW-Authenticate` |
| Token malformed, inactive hoặc revoked | Authentication thất bại | **401** / `invalid_token` khi phù hợp |
| Token sai issuer/audience | Authentication không đạt policy | **401** / `invalid_token` khi phù hợp |
| Token active nhưng thiếu `orders.read` | Authentication có thể thành công, Authorization thất bại | **403** / `insufficient_scope` khi phù hợp |
| Token đủ scope nhưng sai tenant/order owner | Không có quyền trên tài nguyên | **403** hoặc **404** theo contract |
| AS không thể xác minh do outage | Không thể chứng thực; phải fail closed | **503** hoặc lỗi vận hành riêng nếu đã cấu hình |
| Rate limit do Client request quá nhiều | Điều khiển quota, chưa chắc token invalid | **429** khi phù hợp |

Ví dụ Bearer challenge:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Ví dụ thiếu scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.read"
Cache-Control: no-store
```

**Không tùy ý đưa token, email, subject ID hay nội dung introspection vào message của response**. Thông điệp `scope="orders.read"` chỉ nên xuất hiện khi việc công bố scope cần thiết/phù hợp với contract và tiêu chuẩn sử dụng.

Một triển khai có **DPoP** cần dùng error/challenge flow của profile DPoP; không lấy Bearer challenge làm kết luận rằng token DPoP có thể được trình lại dưới Bearer scheme.

## 24. Phân biệt AS outage với token inactive trong Spring

Đây là vấn đề production rất dễ bỏ sót. Trên đường đi của Resource Server, **một exception từ introspection** có thể biểu hiện như request không xác thực được. Nếu lỗi do **AS timeout**, không nên suy ra người dùng vừa bị revoke.

Hướng thiết kế:

```text
token introspection response active=false:
    classify = INVALID_CREDENTIAL
    allow = false
    report = 401 when suitable

introspection timeout / DNS / TLS / HTTP 5xx:
    classify = VERIFICATION_UNAVAILABLE
    allow = false
    report = 503 or operational failure policy

token verified active but missing permission:
    classify = INSUFFICIENT_AUTHORIZATION
    allow = false
    report = 403 when suitable
```

**Lưu ý Spring:** Việc custom `AuthenticationEntryPoint` hoặc `AccessDeniedHandler` **đơn lẻ** không bảo đảm phân biệt được lỗi nếu tầng provider/adapter đã chuyển nhiều nguyên nhân thành cùng `AuthenticationException`. Muốn trả mã ổn định, phải thiết kế **loại exception, adapter và filter error mapping** đồng bộ với phiên bản Spring Security đang chạy, sau đó kiểm bằng integration test.

Nếu AS chưa chứng minh token inactive nhưng Client nhận 401, một SDK có thể cố **refresh token liên tục** và tạo thêm tải AS. Ngược lại, nếu server “cho qua” do lỗi AS, nó đã biến availability failure thành **authorization bypass**. Cần xử lý **retry có giới hạn, backoff và circuit breaker** bên cạnh fail closed.

## 25. Caching introspection: không mặc định đồng nghĩa Spring tự cache

Một opaque Resource Server có thể gọi introspection **cho mỗi request** nếu không có cache ở tầng AS/RS theo thiết kế. Nếu muốn giảm độ trễ và tải AS, có thể xây **decorator quanh `OpaqueTokenIntrospector`** hoặc dùng hạ tầng cache phù hợp.

```mermaid
flowchart TD
    R[HTTP request tới RS] --> F[Spring Bearer authentication]
    F --> C{Introspection cache hợp lệ?}
    C -- Hit --> M[Trusted cached metadata]
    C -- Miss --> A[AS token introspection]
    A --> V{active và metadata đạt policy?}
    V -- Không --> X[Reject]
    V -- Có --> W[Cache tối thiểu với TTL trần]
    W --> M
    M --> P[Spring Authentication + authorities]
    P --> Z[Scope + object authorization]
```

Một cache an toàn cần trả lời:

1. **Key:** gắn với token cụ thể nhưng **không phơi raw bearer token** trong cache/log. Có thể dùng HMAC fingerprint với khóa nội bộ.
2. **Trust context:** phân tách issuer, RS/introspection caller identity, tenant, token type và policy epoch khi các chiều này ảnh hưởng kết quả.
3. **TTL dương:** không vượt `exp` nếu biết và mức **revocation staleness** mà API chấp nhận.
4. **Metadata:** cache đúng `active`, `scope`, `aud`, `iss`, `exp` và những trường/binding cần thiết, **không lưu PII dư thừa**.
5. **Negative cache:** nếu dùng phải có TTL rất thận trọng và không biến lỗi AS thành `active:false` được cache dài.
6. **Cache isolation:** nhiều RS có quyền xem metadata khác nhau không được chia sẻ nguyên response khi không có contract tương đương.
7. **Invalidation:** revoke/issuer suspension cần đường chặn phù hợp, không chỉ trông chờ event delivery.
8. **Failure mode:** cache hết hạn và AS lỗi thì **không gia hạn cache stale để cấp quyền**.

### TTL bảo thủ

```text
positive_cache_ttl = min(
  max_configured_ttl,
  access_token_remaining_lifetime_if_known,
  maximum_revocation_staleness,
  trust_policy_limit,
  other_security_limits
)

if positive_cache_ttl <= 0:
    do_not_cache_positive()
```

Nếu AS không trả `exp`, RS nên yêu cầu nó trong hợp đồng hoặc chọn policy **không cache/cache TTL bảo thủ theo dữ liệu có thẩm quyền**. Không lấy thời hạn từ một field do Client tự gửi.

**Không có bảo đảm Framework mặc định giúp chặn access token ngay sau revoke nếu RS đã cache `active:true`**. Caching là một quyết định có đánh đổi về hiệu năng, staleness, privacy và an ninh.

## 26. Revocation và propagation: từ AS đến quyết định của Spring

Khi token `T1` bị thu hồi qua AS:

1. AS cập nhật **token/grant state** theo chính sách.
2. Introspection mới phải phản ánh `active:false` với token bị ảnh hưởng khi state đã visible.
3. Spring RS nếu cache miss/expired sẽ nhận kết quả mới và **không tạo authenticated principal** cho T1.
4. Nếu RS còn cache dương, request có thể tiếp tục được chấp nhận **trong cửa sổ stale** nếu chưa nhận invalidation.
5. Business authorization phải tiếp tục kiểm đúng request; **scope đúng không hồi sinh token inactive**.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client hoặc attacker
    participant R as Spring Resource Server
    participant K as Cache introspection của RS
    participant A as Authorization Server
    A->>A: Revoke token/grant T1
    C->>R: GET /api/orders/42 Bearer T1
    R->>K: Lookup T1
    alt Cache hit còn trong TTL
        K-->>R: Snapshot active=true cũ
        Note over R: Có thể còn stale nếu chưa invalidation
    else Cache miss/expired
        R->>A: Introspect T1
        A-->>R: active=false
        R-->>C: 401 invalid_token
    end
```

Với **RFC 7009**, Client có thể yêu cầu AS revoke token theo chính sách và loại token. Nhưng **Spring Resource Server không nhất thiết nhận push event từ RFC 7009**. Đường truyền thay đổi tới RS là vấn đề kiến trúc: introspection mới, TTL, invalidation và cơ chế xử lý state consistency.

### SLO cần đo

Không chỉ đo **AS đã commit revoked_at**. Hãy đo thời gian từ commit hoặc issuer trust suspension tới **request cuối cùng được bất kỳ RS nào chấp nhận** trong phạm vi token bị ảnh hưởng.

Nếu nhiều vùng RS và AS có replication lag, cần đo cả **state visibility**, **cache invalidation** và **clock skew**.

## 27. Retry và timeout khi gọi introspection

Introspection là network call trên đường xác thực, nên có rủi ro **latency, timeout, DNS failure, TLS failure, rate limit và outage**.

Một policy vận hành:

| Điều khiển | Nguyên tắc |
| --- | --- |
| **Timeout** | Có deadline phù hợp API; không để một request treo vô hạn khi AS lỗi |
| **Connection pool** | Giới hạn connection, chia tải ổn định tới introspection endpoint tin cậy |
| **Retry** | Chỉ retry transient failures có giới hạn và backoff; không retry `active:false` |
| **Circuit breaker** | Giảm thác lũ request khi AS lỗi, nhưng không tự cho phép credential chưa xác minh |
| **Rate limiting** | Bảo vệ RS và AS khỏi token guessing/introspection storm |
| **Bulkhead** | Không để mọi request API chiếm hết thread/connection bởi introspection |
| **Metrics** | p50/p95/p99, cache ratio, timeout rate, rejected tokens, outage distinct from invalid token |
| **Fallback** | Chỉ dùng cache còn hạn hoặc cơ chế tin cậy đã được phê duyệt; không dùng expired/stale grant để cấp quyền |

**Không phải mọi request introspection đều idempotent về mặt vận hành khi có rate counters/audit**, dù truy vấn theo semantics là đọc. Retry phải giới hạn vì AS có thể đang chịu tải cao; không biến lỗi một RS thành thác lũ trên toàn hệ thống.

### Tránh thread starvation

Trong Servlet MVC, nhiều cách introspection dùng **HTTP client blocking**. Khi AS chậm, số request đang chờ có thể chiếm thread của server. Cần đo concurrency và triển khai timeout/bulkhead hợp lý. Với WebFlux, một client reactive không đồng nghĩa không có nguy cơ queue exhaustion: vẫn phải kiểm backpressure và timeout.

## 28. Bearer token theft: Spring xác minh token không xác minh người cầm token

Đối với `Authorization: Bearer T1`, nếu attacker sao chép được T1 từ log, trình duyệt hoặc device, họ có thể thử gọi cùng API. Nếu AS coi T1 active và token không sender-bound, **Spring không thể chỉ dựa vào chuỗi T1 để phân biệt hai người gửi**.

Những phòng vệ cần kết hợp:

- Token ngắn hạn, audience và scope tối thiểu.
- TLS, không ghi raw `Authorization` header, secret storage phía Client.
- Introspection/revocation và cache TTL hợp lý.
- Rate limit, audit, anomaly detection với **token fingerprint HMAC nội bộ**.
- Sender-constrained token bằng **DPoP/mTLS** nếu cả AS, Client và RS cùng hỗ trợ.
- Object-level authorization và tenant isolation ở controller/service.

**Không coi IP hoặc User-Agent là bằng chứng mật mã** về ai nắm token. Mobile roaming, NAT, proxy và nhiều backend worker có thể làm những tín hiệu đó thay đổi hợp lệ.

Spring Security giải quyết một phần pipeline, còn threat model và **kiểm soát leak/replay** cần thiết kế cả AS, Client, proxy và vận hành.

## 29. DPoP và mTLS với Spring: không chỉ bật opaqueToken()

**DPoP (RFC 9449)** gắn access token với public key, yêu cầu Client gửi **`Authorization: DPoP <token>`** và DPoP proof JWT ký theo request. **mTLS certificate-bound token (RFC 8705)** gắn token với chứng chỉ TLS Client.

Với opaque token, AS có thể công bố binding metadata:

```json
{
  "active": true,
  "aud": ["https://orders-api.example.test"],
  "scope": "orders.read",
  "cnf": {
    "jkt": "<public-jwk-thumbprint>"
  }
}
```

Hoặc, với mTLS certificate-bound:

```json
{
  "active": true,
  "cnf": {
    "x5t#S256": "<sha256-client-certificate-thumbprint>"
  }
}
```

**Một cấu hình `oauth2ResourceServer(...opaqueToken...)` tiêu chuẩn không nên được xem là đã tự bật đầy đủ DPoP/mTLS sender-binding**. Cần xác định phiên bản Spring Security và thành phần hỗ trợ/profile đang dùng, rồi kiểm:

- **DPoP:** proof JWT signature, `jkt` binding, `ath`, `htm`, `htu`, `iat`, `jti`, nonce nếu áp dụng, replay cache/atomicity.
- **mTLS:** client certificate thực của TLS connection, trust chain, cert thumbprint binding và proxy trust boundary.
- **Anti-downgrade:** sender-bound token không được chấp nhận chỉ như bearer khi thiếu proof.
- **Metadata:** `cnf` phải được AS trả và RS dùng nếu route/profile yêu cầu.
- **Outage:** replay cache, nonce validation hoặc mTLS proof source không sẵn sàng thì không im lặng bỏ kiểm tra.

Với DPoP, **`BearerTokenAuthenticationFilter` đọc Bearer scheme** không tự trở thành một validator DPoP đầy đủ chỉ vì thêm header `DPoP`. Hãy dùng tích hợp dành riêng cho profile/phiên bản hoặc một pipeline đã được review; **không tự sửa header DPoP thành Bearer và bỏ proof**.

Với mTLS qua gateway, RS không được tin `X-Client-Cert` do Client tự đặt. Nếu gateway terminate TLS, phải xác định **ai thực thi sender binding** và cách thông tin peer cert được truyền qua kênh nội bộ có xác thực/toàn vẹn.

## 30. Refresh token flow không chạy trong Spring Resource Server

Một nhầm lẫn phổ biến: khi access token hết hạn, Spring Resource Server phải tự dùng refresh token để xin token mới. **Không đúng với kiến trúc OAuth thông thường**.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant R as Spring Resource Server
    participant A as Authorization Server
    C->>R: API request với access A1
    R->>A: Introspection A1
    A-->>R: active=false nếu A1 hết hạn/revoked
    R-->>C: 401 invalid_token theo profile
    C->>A: Token endpoint + refresh R1 (nếu được phép)
    A-->>C: Access A2 + refresh R2 nếu rotation
    C->>R: API request mới với A2
    R->>A: Introspection A2
    A-->>R: active=true + scope/aud
    R-->>C: API result nếu đủ quyền
```

**Refresh token là credential dành cho AS/token endpoint**, không gửi tới business RS như access token. Nếu một API `/api/orders` nhận refresh token và coi nó là bearer access token, đó là **token type confusion** nghiêm trọng.

Với **refresh token rotation**, AS cần phát hiện token cũ bị dùng lại và có chính sách revoke active successor/family khi nghi replay theo **RFC 9700**. Resource Server không tự thực hiện cơ chế đó từ `BearerTokenAuthenticationFilter`.

**Client** cần phối hợp refresh single-flight, tránh ba request cùng dùng một refresh token; AS vẫn phải đảm bảo atomic consume với nhiều instance.

## 31. Opaque vs JWT trong Spring Security Resource Server

Spring cung cấp cả mô hình **opaque token introspection** và **JWT validation**. Hai luồng khác nhau ở bước xác minh:

| Đặc điểm | Opaque access token | JWT access token |
| --- | --- | --- |
| Cấu hình Spring thường dùng | `oauth2ResourceServer().opaqueToken(...)` | `oauth2ResourceServer().jwt(...)` |
| Thành phần xử lý | `OpaqueTokenIntrospector` | `JwtDecoder`, JWT validators |
| Nguồn quyền | Introspection metadata | Claims của JWT đã được verify |
| Phụ thuộc AS online | Thường có ở cache miss | Có thể validate cục bộ nếu key/trust có sẵn |
| Revocation sớm | AS có thể trả inactive, còn cache lag | Cần cơ chế state/denylist/introspection bổ sung |
| Identity metadata | AS có thể trả từng RS theo disclosure policy | JWS claim payload thường đọc được với bên giữ token |
| Audience/issuer check | Contract/extension ở introspector và RS | Claim validators phải được cấu hình |
| Sender-constrained | DPoP/mTLS verifier riêng cùng binding metadata | DPoP/mTLS verifier riêng cùng `cnf` đã verify |

Ví dụ Spring Security 6.x JWT configuration chỉ để **đối chiếu luồng**, không áp dụng cho opaque token:

```java
.oauth2ResourceServer(oauth2 ->
    oauth2.jwt(Customizer.withDefaults()))
```

Không “đoán” một opaque token là JWT bằng cách thử Base64-decode rồi cho qua nếu có các dấu chấm. **Token format và validator phải theo contract của issuer/resource**, không chọn tùy tiện theo dữ liệu do Client gửi.

JWT có chữ ký **không đồng nghĩa bảo mật payload**; JWS payload có thể đọc được. Opaque có thể giảm tiết lộ trực tiếp từ token string, nhưng AS/introspection/log/cache vẫn phải bảo vệ metadata.

## 32. Spring WebFlux: cùng nguyên tắc, khác pipeline

Với WebFlux, thay vì `HttpSecurity` và Servlet `SecurityFilterChain`, cấu hình thường dùng `ServerHttpSecurity` và **`SecurityWebFilterChain`**.

Ví dụ mang tính định hướng với Spring Security reactive DSL:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Bean
SecurityWebFilterChain reactiveApiSecurity(ServerHttpSecurity http) {
  return http
      .csrf(ServerHttpSecurity.CsrfSpec::disable)
      .authorizeExchange(auth -> auth
          .pathMatchers(HttpMethod.GET, "/api/orders/**")
              .hasAuthority("SCOPE_orders.read")
          .anyExchange().denyAll())
      .oauth2ResourceServer(oauth2 ->
          oauth2.opaqueToken(Customizer.withDefaults()))
      .build();
}
```

**Giải thích giới hạn:**

- Dành cho **reactive Resource Server**; phải dùng dependency/tích hợp WebFlux phù hợp.
- Introspection reactive dùng thành phần kiểu **`ReactiveOpaqueTokenIntrospector`**, không tự dùng các decorator Servlet blocking trên event-loop.
- Security context của reactive pipeline được truyền qua **Reactor Context**, không dùng `SecurityContextHolder` thread-local theo cách Servlet.
- Disable CSRF chỉ phù hợp khi endpoint thực sự không dựa vào cookie/session tự gửi; với browser-cookie flow cần đánh giá lại.
- DSL có thể khác giữa Spring Security versions; kiểm signature của chính phiên bản được dùng.

Mọi ràng buộc **`active`, issuer, audience, scope, expiration, sender-binding và object authorization** vẫn phải được thực thi; **“reactive” không tự bảo mật hơn “servlet”**.

## 33. Nhiều issuer hoặc nhiều tenant với Spring

Hệ thống SaaS có thể tin nhiều AS:

```text
Issuer A -> tenant group A -> introspection endpoint A
Issuer B -> tenant group B -> introspection endpoint B
orders-api -> phải chọn issuer theo trust config đáng tin
```

Trong Spring Security có các cơ chế **`AuthenticationManagerResolver`** và extension points cho việc chọn authentication manager theo request, nhưng **không phải mọi cách chọn tenant/issuer đều an toàn**.

Nguy cơ thường gặp:

1. **Token không xác minh** tự khai `iss=https://attacker.test`, RS dùng URL đó làm introspection endpoint → SSRF/trust bypass.
2. Token A và B có cùng `sub=user-123` → RS trộn danh tính vì không namespaced issuer.
3. Cache introspection chỉ theo token string nhưng response phụ thuộc RS caller/tenant → lộ metadata hoặc cấp quyền sai.
4. Một issuer đã bị đình chỉ vì compromise nhưng RS tiếp tục tin cached `active:true`.
5. Tenant rời tổ chức nhưng các token/grant cũ chưa được vô hiệu hóa đúng policy.

Nguyên tắc:

- **Issuer allowlist và cấu hình endpoint** được quản trị ngoài dữ liệu đầu vào chưa tin.
- Chọn issuer/tenant theo **host/route/mapping được kiểm soát và xác minh**, không chỉ dựa vào text trong token opaque.
- Xác minh `iss`/`aud` và **tenant namespace** sau introspection.
- Cache tách **issuer + RS + tenant/trust epoch**.
- Có khả năng **suspend/distrust issuer** qua control plane tin cậy khi cần.

Đối với opaque token, **chuỗi token không bảo đảm chứa issuer có thể parse**; có thể cần thiết kế routing/trust khác, không nên cố decode/đọc `iss` từ token string.

## 34. Logging, APM và privacy trong luồng Spring

Luồng security có thể vô tình lộ dữ liệu tại:

- Reverse proxy trước Spring.
- Spring request debug logging hoặc exception handler.
- HTTP client gửi introspection request.
- APM tự capture `Authorization` header, body form `token=...`, response metadata.
- `SecurityContext` hoặc principal attributes được controller dump khi debug.
- Cache key dùng raw token hoặc trace ID gắn user ID toàn cục.

Một sự kiện tối thiểu:

```json
{
  "event_id": "evt-91b2",
  "request_id": "req-4aa9",
  "resource_server": "orders-api",
  "issuer_ref": "auth-primary",
  "route_template": "/api/orders/{id}",
  "method": "GET",
  "decision": "DENIED",
  "reason_code": "INSUFFICIENT_SCOPE",
  "token_ref": "hmac-fingerprint-internal-only"
}
```

**`token_ref`** là HMAC fingerprint có khóa riêng để liên kết event; nó vẫn có rủi ro theo dõi hành vi và cần retention/IAM, không phải dữ liệu “ẩn danh tuyệt đối”.

Không ghi **raw bearer token, refresh token, client secret, DPoP proof hoặc full introspection JSON** vào SIEM chỉ vì chúng xuất hiện trong request. Lưu **route template** thay vì URL chứa email/ID nhạy cảm khi phù hợp.

Nếu cấu hình debug logging cho Spring Security để điều tra, cần môi trường được kiểm soát, log redaction và thời hạn giới hạn; **không bật verbose token logging vô thời hạn ở production**.

## 35. Kiểm thử Spring Security với MockMvc

Spring Security Test cung cấp các request post processors giúp mô phỏng **authenticated opaque token** trong test Servlet.

Ví dụ ý tưởng:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

class OrderControllerSecurityTest {
  @Autowired MockMvc mvc;

  @Test
  void readScopeMayReachOrderController() throws Exception {
    // Test fixture cần gắn Controller, filter chain và OrderService mock
    // sao cho order 42 thuộc principal của test.
    mvc.perform(get("/api/orders/42")
            .with(opaqueToken().authorities(
                new SimpleGrantedAuthority("SCOPE_orders.read"))))
        .andExpect(status().isOk());
  }

  @Test
  void writeScopeAloneMustNotSatisfyReadRule() throws Exception {
    mvc.perform(get("/api/orders/42")
            .with(opaqueToken().authorities(
                new SimpleGrantedAuthority("SCOPE_orders.write"))))
        .andExpect(status().isForbidden());
  }
}
```

Đây là **minh họa các method test**, không phải class có thể chạy độc lập: phải cấu hình `@WebMvcTest`/`@SpringBootTest`, controller, `MockMvc`, security filter chain và stub nghiệp vụ đúng.

**Cảnh báo quan trọng:** `opaqueToken()` trong Spring Security Test **mô phỏng Authentication**, có thể **bỏ qua HTTP introspection thật và custom `OpaqueTokenIntrospector`**. Test này phù hợp để kiểm **authorization rule**, **không chứng minh AS endpoint hoạt động, token inactive bị chặn hoặc issuer/audience decorator đúng**.

Để kiểm luồng trọn vẹn, cần gửi **HTTP Bearer header thật của môi trường test** và dùng introspection test server/mock HTTP endpoint, không chỉ post-process principal.

## 36. Integration test introspection: trạng thái và lỗi phải được kiểm

Mô hình test:

```mermaid
flowchart LR
    T[HTTP test client / MockMvc] --> R[Spring Security filter chain thật]
    R --> I[OpaqueTokenIntrospector thật]
    I --> M[Mock Authorization Server introspection]
    M --> I
    R --> P[Controller + business policy test fixture]
```

Ma trận nên có:

| Test | Introspection/đầu vào | Kỳ vọng |
| --- | --- | --- |
| Token active hợp lệ | `active:true`, issuer/audience đúng, scope `orders.read` | Authentication thành công, sau đó kiểm object |
| Token inactive | `active:false` | Không vào controller |
| Sai issuer | `iss` khác expected | Introspector decorator từ chối |
| Sai audience | `aud` không chứa `orders-api` | Không cấp quyền |
| Thiếu audience theo contract | Không có `aud` | Fail closed |
| Hết hạn | `exp` trong quá khứ | Không cấp quyền |
| Scope thiếu | Chỉ `orders.write` | GET bị 403 |
| Principal thuộc tenant khác | Scope đúng, object không thuộc user | 403/404 theo policy |
| AS timeout | Không có response trong deadline | Không cấp quyền, phân loại lỗi vận hành |
| AS trả 5xx | HTTP failure | Không chấp nhận token, không cache `active:true` giả |
| HTTP 200 nhưng JSON malformed | Không đủ response contract | Không cấp quyền |
| Metadata `active` là string `"true"` | Sai kiểu nếu contract đòi boolean | Không coi như true |
| Credential introspection sai | AS từ chối RS caller | Không lộ metadata, lỗi cấu hình/credential |
| Dùng refresh token gọi RS | Token type sai | Không xác thực như access token |
| DPoP token thiếu proof | Binding bắt buộc, request chỉ Bearer | Từ chối, không downgrade |
| Token revoked, cache dương còn | Có sự kiện revoke/invalidation | Enforce đúng TTL/SLO |

**Mock AS không thay thế một integration test với AS thật ở môi trường test** cho TLS, Client authentication, response quirks và mTLS/DPoP profile. Nên có cả **contract tests** khi AS và RS do hai team khác nhau sở hữu.

### Test race và replication

Nếu hệ thống có nhiều AS instance hoặc RS vùng, kiểm:

- Token vừa được AS cấp có **read-after-issue visibility** cho introspection.
- Revoke ở vùng A được phản ánh ở vùng B trong ngân sách quy định.
- RS cache không gia hạn dương khi AS timeout.
- DPoP replay cache, nếu có, chặn cùng proof ở nhiều RS instance theo policy.

## 37. Performance và năng lực chịu lỗi của Spring Resource Server

Mỗi request API có thể cần introspection; nếu hệ thống nhận `10.000 req/s` và không cache, một RS cluster có thể tạo **gần 10.000 introspection/s** (giả sử một token check mỗi request). Đây là ví dụ phép tính tải, **không phải benchmark thực tế**.

Các yếu tố:

- **Latency network:** p99 introspection ảnh hưởng p99 API.
- **Cache hit ratio:** giảm AS requests nhưng tăng nguy cơ dùng stale state.
- **Cardinality:** số token khác nhau, issuer/tenant khác nhau và cache occupancy.
- **Concurrency:** Servlet thread/HTTP connection chờ AS.
- **AS rate limit:** RS phải phân biệt 429/5xx với `active:false`.
- **Revocation freshness:** TTL càng dài càng tăng cửa sổ chấp nhận token đã revoke khi chưa invalidation.
- **Privacy:** lưu metadata/`sub` trong cache nhiều node tạo thêm bản sao nhạy cảm.
- **Token entropy:** token lookup phải chống đoán/DoS; raw token không được dùng làm metric label.

Các chỉ số vận hành gợi ý:

| Metric | Mục đích |
| --- | --- |
| `introspection_requests_total` theo kết quả | Tải và phân biệt invalid/outage |
| `introspection_latency_ms` p50/p95/p99 | Theo dõi độ trễ AS |
| `introspection_cache_hit_ratio` | Đánh giá hiệu quả và staleness tradeoff |
| `token_authentication_rejected_total` | Quan sát từ chối credential |
| `authorization_insufficient_scope_total` | Phát hiện Client thiếu quyền hoặc probing |
| `resource_object_access_denied_total` | Kiểm tra policy dữ liệu/tenant |
| `revocation_commit_to_enforced_ms` | Đo độ trễ chặn tại mọi RS |
| `as_introspection_unavailable_total` | Theo dõi outage, không gộp với inactive |
| `sender_binding_failure_total` | Theo dõi token DPoP/mTLS sai proof nếu áp dụng |

Không thêm **raw token, email, `sub` hoặc fingerprint** làm labels cardinality cao. Các metric tên trên là **mẫu nội bộ**, không phải tên metric Spring mặc định hay chuẩn OAuth.

## 38. Case study: orders-api triển khai Spring MVC với opaque token

Một hệ thống:

- **Authorization Server:** `auth.example.test`, phát opaque token.
- **Spring orders-api:** nhận `GET /api/orders/{id}` và `POST /api/orders/{id}`.
- **Client:** `shop-mobile` dùng Authorization Code + PKCE và refresh token riêng với AS.
- **RS introspection:** dùng credential riêng `orders-api`.
- **Scope:** `orders.read` và `orders.write`.
- **Cache:** positive TTL tối đa 5 giây theo chính sách minh họa; revoke event chỉ tối ưu thời gian chặn.
- **Business rule:** user chỉ được thao tác đơn hàng thuộc tenant và ownership phù hợp.

### Tình huống 1 — token hợp lệ, đúng quyền

AS trả `active:true`, `aud=orders-api`, `scope=orders.read`, `sub=orders-user-42`. Spring tạo `Authentication` có authority `SCOPE_orders.read`; route GET vượt qua filter authorization. Service kiểm đơn 42 thuộc user/tenant này và trả kết quả.

### Tình huống 2 — token dành cho billing-api

AS có thể trả `active:true` vì token vẫn đang hoạt động, nhưng `aud=billing-api`. Nếu không có **audience validator** trong RS, token có thể bị dùng sai resource nếu AS không giới hạn introspection theo RS. **Decorator kiểm audience** từ chối; không cho authorization tới controller.

### Tình huống 3 — scope đúng nhưng đơn hàng của người khác

Spring route rule thấy `SCOPE_orders.read`. Nhưng service tìm order 99 thuộc user/tenant khác; object-level policy trả từ chối. **Authentication và scope authorization thành công không thay thế ownership**.

### Tình huống 4 — user đổi mật khẩu hoặc refresh family bị revoke

AS có chính sách thu hồi access token liên quan. Introspection mới trả `active:false`. Spring từ chối request. Nếu RS cache dương còn 5 giây, thời gian enforcement có thể trễ; tổ chức phải **đo và chấp nhận hoặc rút ngắn khoảng này** theo mức nhạy cảm.

### Tình huống 5 — AS outage

RS không có cache hợp lệ và introspection timeout. Không tạo Authentication giả. Spring trả lỗi theo **error mapping đã cấu hình**; có thể là `503` cho lỗi vận hành. Client không nên retry refresh vô hạn do nhầm rằng token chắc chắn bị revoked.

### Tình huống 6 — attacker có bản sao Bearer token

Nếu token là Bearer thuần và vẫn active, người giữ bản sao có thể thử gọi API. Scope/audience/authorization giới hạn tác động, nhưng **không xác định được danh tính người cầm token từ token string**. Có thể cần DPoP/mTLS, log redaction, TTL ngắn và giám sát.

## 39. Checklist thiết kế và những lỗi thường gặp

| Câu hỏi / lỗi cần kiểm | Quyết định đúng hướng |
| --- | --- |
| Chọn đúng Spring MVC hay WebFlux? | Không dùng nhầm `HttpSecurity` với `ServerHttpSecurity` |
| Resource Server starter đã bật? | Dùng đúng dependency và versions tương thích |
| `SecurityFilterChain` nào khớp route? | Test matcher/order và deny-by-default |
| Bearer token có được parse ở controller không? | Dùng Spring authentication pipeline |
| RS introspection credential có an toàn? | Secret manager, TLS, rotation, không log |
| URI introspection có lấy từ Client? | Không; dùng trusted AS config/allowlist |
| HTTP 200 `active:false` được xử lý ra sao? | Không tạo authenticated principal |
| Introspection timeout được xử lý ra sao? | Fail closed, tách với invalid token khi phù hợp |
| Scope được map thành gì? | `SCOPE_*` đúng semantics; không tự thêm quyền |
| Spring có kiểm `iss`/`aud` theo policy API chưa? | Custom validator/contract khi cần |
| Thiếu `exp` theo contract? | Từ chối hoặc chính sách bảo thủ đã phê duyệt |
| Spring route authorization đã đủ? | Kiểm thêm quyền object/tenant |
| Request dùng refresh token như access token? | Từ chối token type confusion |
| DPoP/mTLS có được thực thi end-to-end? | Không mặc định chỉ từ `opaqueToken()` |
| CSRF có bị tắt sai trên cookie browser app? | Đánh giá thực tế theo loại Client |
| CORS có bị coi là authorization? | Không; token và quyền vẫn phải kiểm |
| Cache có khóa theo trust context? | Token HMAC + issuer/RS/tenant/policy epoch khi cần |
| Cache dương có TTL trần? | Giới hạn bởi exp, revoke budget và policy |
| AS outage có làm RS dùng cache hết hạn? | Không mặc định |
| Revoke có chặn tại mọi RS trong SLO? | Test thực tế nhiều vùng |
| Token hoặc introspection metadata có vào log? | Redaction, field allowlist, retention |
| MockMvc `opaqueToken()` có kiểm HTTP introspection thật? | Không; cần integration test riêng |
| Public endpoint có Bearer malformed? | Test filter behavior trước authorization |
| Có tự đồng bộ SecurityContext qua async thread? | Dùng context propagation phù hợp, không lưu global |
| Có phục hồi AS bằng cách “cho qua” auth? | Không; fail closed và có runbook |

**Những lỗi gây rủi ro cao nhất** thường không nằm ở việc thiếu `spring-boot-starter-oauth2-resource-server`, mà ở **giả định sai về các kiểm tra mà framework thực sự làm**: token active nhưng sai audience, thiếu object-level authorization, quá tin metadata Client, bỏ sender proof, hoặc gia hạn cache stale lúc AS outage.

## 40. Câu hỏi tự kiểm tra

1. Spring Security trong ứng dụng Servlet được nối vào Servlet container qua lớp nào?
2. `DelegatingFilterProxy`, `FilterChainProxy` và `SecurityFilterChain` có vai trò khác nhau thế nào?
3. Vì sao request có thể đi vào sai security chain khi `@Order`/`securityMatcher` không đúng?
4. `BearerTokenAuthenticationFilter` tạo loại Authentication request nào?
5. `AuthenticationManager` và `OpaqueTokenAuthenticationProvider` phối hợp ra sao?
6. `OpaqueTokenIntrospector` làm gì với một opaque access token?
7. Vì sao `active:true` không có nghĩa Controller được phép đọc mọi order?
8. `SecurityContext` và `Authentication` giúp controller/method security biết principal như thế nào?
9. Spring thường map `scope="orders.read"` thành authority nào?
10. `hasAuthority("SCOPE_orders.read")` khác `hasRole("orders.read")` ở điểm nào?
11. Khi token active nhưng thiếu `orders.read`, HTTP code nào thường phù hợp?
12. Khi token inactive/expired, lỗi khác với thiếu scope ra sao?
13. Vì sao AS introspection timeout không nên bị đồng nhất với `active:false`?
14. Trong RFC 7662, field nào bắt buộc và các field nào có thể được yêu cầu thêm theo contract?
15. Vì sao cần kiểm issuer và audience riêng cho một Spring RS nhận opaque token?
16. Trong decorator introspector, khi metadata không có `aud` thì xử lý thế nào theo contract?
17. Vì sao không được tự đọc `sub` hay `aud` từ chuỗi opaque token?
18. Khi nào cần dùng method security bên cạnh route matcher?
19. Vì sao một `@PreAuthorize` có thể không được áp dụng như mong đợi với self-invocation?
20. Với `/api/orders/{id}`, object ownership cần được kiểm ở tầng nào?
21. Tại sao không disable CSRF tùy tiện trong BFF/session cookie application?
22. `STATELESS` có đồng nghĩa tắt mọi rủi ro CORS hoặc cookie không?
23. Introspection cache key và TTL cần bảo vệ những gì?
24. Vì sao một cache `active:true` còn hạn có thể gây revocation lag?
25. Khi AS timeout, có nên chấp nhận cached metadata đã hết TTL để giữ uptime không?
26. DPoP/mTLS-bound token có được Spring xác minh đầy đủ chỉ vì cấu hình `opaqueToken()` không?
27. RS nhận một refresh token tại `Authorization: Bearer` có nên dùng nó thay access token không?
28. Opaque token introspection và JWT decoder khác nhau ở bước validation nào?
29. `SecurityFilterChain` Servlet khác `SecurityWebFilterChain` Reactive ở điểm nào?
30. Vì sao cần issuer allowlist khi hệ thống đa tenant/đa issuer?
31. Các test dùng `opaqueToken()` post-processor kiểm được gì và bỏ qua điều gì?
32. Cần mô phỏng những tình huống nào trên mock introspection endpoint để chứng minh fail closed?
33. Làm sao đo thời gian từ khi AS revoke đến khi mọi Spring RS ngừng chấp nhận token?
34. Những dữ liệu nào không được ghi khi debug Spring Security và introspection?
35. Thiết kế ra sao để giảm tải AS mà không biến cache thành nguồn cấp quyền vô hạn?

**Ghi nhớ:** **Luồng xác thực Spring Security cho opaque OAuth 2.0 access token** bắt đầu từ Servlet **`DelegatingFilterProxy` → `FilterChainProxy` → `SecurityFilterChain`**, đi qua **`BearerTokenAuthenticationFilter` → `AuthenticationManager`/`OpaqueTokenAuthenticationProvider` → `OpaqueTokenIntrospector`** để hỏi **AS qua RFC 7662 introspection**. Khi token được xác minh, Spring tạo **`BearerTokenAuthentication`** trong **`SecurityContext`**, ánh xạ scopes thành authorities như **`SCOPE_orders.read`**, rồi thực thi **route/method authorization**. Để API an toàn, **không dừng ở `active:true`**: RS phải kiểm **issuer, audience, scope, expiry, sender-binding khi áp dụng và quyền trên từng tài nguyên**; phân biệt **401/403 với lỗi AS outage**, fail closed, giới hạn **TTL cache/revocation lag**, không dùng refresh token tại RS và không log credential. **Framework cung cấp pipeline; hợp đồng AS–RS, business authorization và vận hành mới quyết định tính an toàn cuối cùng.**
