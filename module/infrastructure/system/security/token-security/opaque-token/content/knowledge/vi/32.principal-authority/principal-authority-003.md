# Attributes của principal trong Spring Security với opaque access token

**Chương:** Principal và authority  
**Mô-đun:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

Khi một **Resource Server (RS)** nhận **opaque access token** trong OAuth 2.0, chuỗi token thường không mang thông tin tự đọc được về người dùng, Client, scope hoặc audience. RS xác minh token với **Authorization Server (AS)** qua **token introspection (RFC 7662)**; Spring Security tiếp nhận phản hồi đã xác minh và chuyển metadata cần thiết thành **`OAuth2AuthenticatedPrincipal`**. Những cặp tên–giá trị trong principal được gọi là **attributes**.

**Attributes của principal** có thể gồm `sub`, `client_id`, `scope`, `aud`, `iss`, `exp`, `username` hoặc metadata mở rộng theo hợp đồng như `tenant_id`. Chúng giúp ứng dụng xác định *credential đang đại diện cho chủ thể/Client nào, được cấp quyền gì và trong ngữ cảnh nào*. Nhưng một attribute **không tự động là quyền truy cập**: ứng dụng phải phân biệt **principal attributes**, **`GrantedAuthority`**, **authentication state**, **bearer credentials** và **authorization nghiệp vụ**.

Bài này tập trung vào cách Spring Security tạo, truy cập, xác minh, tối thiểu hóa và kiểm thử principal attributes khi dùng opaque token. Những chủ đề liên quan như **scope, audience, expiration, revocation, caching và xử lý lỗi introspection** được trình bày ở góc nhìn bảo vệ độ tin cậy của metadata sau authentication.

> **Phạm vi:** Ví dụ dùng **Spring Security Servlet Resource Server, nhánh 6.x/7.x** với Java hiện đại. Các API `OAuth2AuthenticatedPrincipal`, `DefaultOAuth2AuthenticatedPrincipal`, `BearerTokenAuthentication` và `OpaqueTokenIntrospector` có thể được dùng trong các nhánh tương thích; chi tiết chuyển đổi kiểu claims, authorities hoặc authentication factors phải kiểm bằng Javadoc và test của phiên bản triển khai. Với WebFlux, pipeline sử dụng thành phần reactive riêng nhưng nguyên tắc trust/metadata tương tự.

## 1. Principal là gì, và attributes nằm ở đâu?

Trong Spring Security, **`Authentication`** mô tả một yêu cầu xác thực hoặc kết quả đã xác thực; **principal** là thực thể được xác thực, còn **authorities** là những quyền/quy ước quyền được cung cấp cho authorization layer.

```text
HTTP request
  Authorization: Bearer opa_EXAMPLE_RANDOM_TOKEN
          |
          v
BearerTokenAuthenticationFilter
          |
          v
OpaqueTokenAuthenticationProvider
          |
          v
OpaqueTokenIntrospector -> Authorization Server
          |
          v
OAuth2AuthenticatedPrincipal
  name:       "ord_sub_7x9q"          (tên principal theo hợp đồng)
  attributes:
    sub:      "ord_sub_7x9q"
    aud:      ["api://orders"]
    scope:    ["orders:read"]          (kiểu Java có thể được chuẩn hóa)
    exp:      ...                     (thời gian/token metadata)
  authorities:
    SCOPE_orders:read
          |
          v
BearerTokenAuthentication -> SecurityContext
          |
          v
Route + object-level authorization
```

**Tên principal, attributes và authorities không đồng nhất.** `principal.getName()` trả một tên định danh theo cách principal được xây dựng. `principal.getAttributes()` trả metadata; `principal.getAuthorities()` trả những `GrantedAuthority` dùng cho luật quyền. Một số phiên bản còn bổ sung authentication factors trong authorities; **đừng giả định mỗi attribute tương ứng đúng một authority**.

### Vì sao opaque token cần principal attributes?

Giá trị opaque có thể là một chuỗi khó đoán:

```text
opa_5p4w...random...1j8f
```

RS không thể suy `sub` hoặc `orders:read` từ chuỗi này. Thay vào đó, RS introspect token, kiểm tính hợp lệ của response rồi sử dụng metadata được AS cho phép tiết lộ. **Attributes được tạo sau xác thực, không phải được Client tùy ý gắn vào request để tự cấp quyền.**

## 2. Luồng tạo attributes từ introspection

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant F as BearerTokenAuthenticationFilter
    participant P as OpaqueTokenAuthenticationProvider
    participant I as OpaqueTokenIntrospector
    participant AS as Authorization Server
    participant API as Orders API
    C->>F: Authorization: Bearer A
    F->>P: BearerTokenAuthenticationToken(A)
    P->>I: introspect(A)
    I->>AS: POST /introspect, token=A, RS credential
    AS-->>I: active=true, sub, aud, scope, exp...
    I-->>P: OAuth2AuthenticatedPrincipal(attributes, authorities)
    P-->>F: BearerTokenAuthentication
    F->>API: SecurityContext có principal đã xác thực
    API->>API: Kiểm audience, scope, tenant và object ownership
```

### HTTP request introspection

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <CREDENTIAL_CUA_RESOURCE_SERVER>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opa_EXAMPLE_RANDOM_TOKEN&token_type_hint=access_token
```

**Token `A`** đến từ Client→RS; **Basic credential** là credential **riêng của RS** để gọi AS, không phải raw token của người dùng. Endpoint introspection phải được bảo vệ bằng HTTPS và xác thực/phân quyền bên hỏi.

### HTTP response introspection

```json
{
  "active": true,
  "sub": "ord_sub_7x9q",
  "client_id": "orders-web",
  "scope": "orders:read orders:write",
  "aud": ["api://orders"],
  "iss": "https://auth.example.test",
  "exp": 2000000600
}
```

`OpaqueTokenIntrospector` kiểm response và **chỉ trả `OAuth2AuthenticatedPrincipal` khi token hợp lệ theo adapter/chính sách**. Nếu AS trả `{"active":false}` hoặc không thể xác minh, **không được tự tạo một principal đã xác thực từ response lỗi**.

### Không coi HTTP 200 là `active:true`

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

RFC 7662 cho phép introspection endpoint trả HTTP 200 dù token inactive. `active` là **Boolean bắt buộc** trong một response hợp lệ; những metadata khác nhìn chung là tùy chọn theo RFC. Một ứng dụng **không nên** lấy `sub` hoặc scope từ một token inactive rồi coi đó là identity được xác thực.

## 3. Các attributes tiêu chuẩn theo RFC 7662

Những tên field dưới đây có thể xuất hiện trong **introspection JSON**. Việc chúng có mặt và kiểu Java cuối cùng cần dựa vào hợp đồng giữa AS và RS.

| Attribute | Ý nghĩa | Điều cần nhớ khi dùng |
|---|---|---|
| **`active`** | Trạng thái token trong response introspection. | **Bắt buộc** là Boolean ở response; introspector phải loại token inactive. Không mặc định mọi principal còn giữ field này nguyên dạng. |
| **`scope`** | Danh sách scope cấp cho token, biểu diễn **chuỗi cách nhau bằng dấu cách** theo RFC. | Spring có thể chuẩn hóa kiểu Java; ưu tiên authorities `SCOPE_...` để kiểm scope. |
| **`client_id`** | OAuth Client đã yêu cầu/được cấp token. | **Không phải** username và không chứng minh user identity. |
| **`username`** | Tên người dùng dạng hiển thị khi AS cung cấp. | Optional; có thể lộ thông tin cá nhân, không cần cho nhiều RS. |
| **`sub`** | Subject identifier. | Có thể là user ID, pseudonym hoặc chủ thể khác; không nhất thiết là email/login. |
| **`aud`** | Audience (RS/tài nguyên mà token dành cho). | Phải kiểm **đúng API đích**; kiểu có thể là string/collection. |
| **`iss`** | Issuer/nguồn phát hành. | Không nhận issuer từ nguồn không tin cậy thay cấu hình AS; kiểm hợp đồng trust. |
| **`exp`** | Hạn token, Unix epoch seconds trong JSON. | Không dùng cache active vượt hạn; Java adapter có thể chuyển sang kiểu thời gian khác. |
| **`iat`** | Thời điểm token được phát hành. | Không thay thế `exp` hoặc bằng chứng active. |
| **`nbf`** | Thời điểm bắt đầu có hiệu lực. | Phải thống nhất với quyết định active/hợp đồng AS. |
| **`token_type`** | Loại token nếu AS cung cấp. | Không suy có thể dùng cho mọi API chỉ từ token type. |
| **`jti`** | Token identifier nếu được AS công bố. | Không phải username; có thể liên kết request, cần bảo vệ log. |

Theo RFC 7662, **`active` là field bắt buộc của response introspection**, còn nhiều field khác trong bảng là optional. **Mặc định principal có thể không có `sub` hoặc `username`**; đối với Client Credentials Grant, chủ thể có thể là Client chứ không phải con người.

### Metadata mở rộng

AS có thể thỏa thuận thêm các claims không chuẩn:

```json
{
  "active": true,
  "sub": "ord_sub_7x9q",
  "aud": ["api://orders"],
  "scope": "orders:read",
  "tenant_id": "tenant-a",
  "organization_id": "org-17",
  "cnf": {
    "jkt": "DEMO_JWK_THUMBPRINT"
  }
}
```

`tenant_id` và `organization_id` là **extension theo hợp đồng ứng dụng**; tên, kiểu và ngữ nghĩa phải được AS và RS thống nhất. `cnf` có thể phục vụ sender-constrained token theo profile, **nhưng sự hiện diện của `cnf` không có nghĩa Spring đã tự kiểm DPoP/mTLS proof cho request hiện tại**.

**Không coi mọi JSON field do AS trả đều là quyền nghiệp vụ.** Metadata là đầu vào đã xác minh; authorization layer vẫn phải áp dụng policy cụ thể.

## 4. Principal attributes khác gì JWT claims?

Về mặt sử dụng, Spring Security có thể cung cấp cho ứng dụng một bản đồ claims/attributes ở cả hai cách xác thực. **Nguồn chứng minh tính tin cậy** lại khác:

| Khía cạnh | Opaque token introspection | JWT access token |
|---|---|---|
| RS có đọc claims từ raw token không? | Thường **không**; chuỗi không tự mô tả. | Có thể đọc payload JWT, nhưng phải **kiểm chữ ký và claims** trước khi tin. |
| Nguồn attributes | AS introspection response đã được introspector xử lý. | Token claims sau `JwtDecoder` kiểm chữ ký, issuer, audience, thời gian theo cấu hình. |
| Principal thường gặp | `OAuth2AuthenticatedPrincipal` trong `BearerTokenAuthentication`. | `Jwt`/principal tùy converter, thường trong `JwtAuthenticationToken`. |
| Trạng thái revoke sớm | AS có thể phản ánh qua introspection; cache gây trễ. | Cần thêm cơ chế thu hồi hoặc TTL ngắn nếu muốn revoke trước `exp`. |
| Scope mapping | Thường sang `SCOPE_*` authorities. | Tùy JWT converter/claim source và cấu hình. |
| Privacy | AS có thể lọc metadata theo bên introspect. | Claims trong JWT không mã hóa có thể đọc bởi bất kỳ bên giữ token. |

**Opaque không đồng nghĩa claims bí mật mãi mãi.** Metadata có thể bị lộ qua introspection, SecurityContext debug, log và API response. **JWT Base64URL không phải mã hóa**; chữ ký JWT không tự che thông tin trong payload.

## 5. `OAuth2AuthenticatedPrincipal`: API thực sự dùng

Principal đã xác thực theo Spring Security OAuth2 có các phương thức quan trọng:

```java
import java.util.Map;
import java.util.Collection;
import org.springframework.security.core.GrantedAuthority;

// Mô tả chữ ký cốt lõi, không phải bản chép đầy đủ của Javadoc.
interface OAuth2AuthenticatedPrincipalLike {
    String getName();
    Map<String, Object> getAttributes();
    <A> A getAttribute(String name);
    Collection<? extends GrantedAuthority> getAuthorities();
}
```

Trong code thực, sử dụng **`org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal`**, không tạo interface giả ở trên.

### Bốn khái niệm dễ nhầm

1. **`getName()`**: tên định danh của principal theo implementation/hợp đồng.
2. **`getAttributes()`**: Map chứa metadata đã được đưa vào principal.
3. **`getAttribute("sub")`**: lấy một attribute, có thể trả `null` hoặc kiểu dữ liệu khác mong đợi.
4. **`getAuthorities()`**: danh sách `GrantedAuthority` để kiểm quyền Spring Security.

**Không dùng `getAttributes().toString()` trong log**: nó có thể chứa username, email, organization, role, token IDs hoặc các thông tin nhạy cảm khác.

### Gọi attributes trực tiếp

```java
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

public final class PrincipalAttributes {

    public static String requiredSubject(
            OAuth2AuthenticatedPrincipal principal) {
        Object raw = principal.getAttribute("sub");
        if (!(raw instanceof String subject) || subject.isBlank()) {
            throw new IllegalStateException("Required subject is missing");
        }
        return subject;
    }
}
```

**Vì sao không ép trực tiếp `(String) principal.getAttribute("sub")`?** Vì contract AS/adapter có thể trả field thiếu hoặc sai kiểu; ứng dụng cần **fail closed hoặc lỗi hợp đồng có kiểm soát**, không tự gán một user mặc định.

## 6. `DefaultOAuth2AuthenticatedPrincipal` tạo principal từ metadata

`DefaultOAuth2AuthenticatedPrincipal` là một implementation hữu ích cho **unit test hoặc decorator introspector**. Nó nhận một tên principal tùy chọn/explicit cùng `attributes` và `authorities`.

### Ví dụ tạo principal giả cho unit test

```java
import java.util.List;
import java.util.Map;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

Map<String, Object> attrs = Map.of(
        "sub", "ord_sub_7x9q",
        "aud", List.of("api://orders"),
        "scope", "orders:read",
        "tenant_id", "tenant-a");

OAuth2AuthenticatedPrincipal principal =
        new DefaultOAuth2AuthenticatedPrincipal(
                "ord_sub_7x9q",
                attrs,
                List.of(new SimpleGrantedAuthority("SCOPE_orders:read")));

String name = principal.getName();                      // "ord_sub_7x9q"
Object subject = principal.getAttribute("sub");          // "ord_sub_7x9q"
Object audience = principal.getAttribute("aud");         // List<String>
boolean canRead = principal.getAuthorities().stream()
        .anyMatch(a -> a.getAuthority().equals("SCOPE_orders:read"));
```

**Đây là fixture**; `DefaultOAuth2AuthenticatedPrincipal` tự nó **không gọi AS và không chứng minh token hợp lệ**. Trong unit test, ta tạo dữ liệu tin cậy giả định để kiểm policy. Trong production, principal phải đến từ introspector/nguồn xác thực đã được kiểm.

### Dùng constructor có tên explicit để tránh ambiguity

Khi tạo custom principal, có thể truyền `name` explicit. Nếu dựa vào constructor suy tên từ attributes, hành vi sẽ phụ thuộc dữ liệu/implementation; đừng coi `username`, `sub` và `getName()` luôn trùng nhau. **Hãy xác định contract về principal name cho từng loại token/grant**.

## 7. `BearerTokenAuthentication` giữ gì?

Khi opaque Bearer token xác thực thành công trong Spring Security Servlet, pipeline mặc định thường tạo **`BearerTokenAuthentication`**.

```text
BearerTokenAuthentication
  principal:    OAuth2AuthenticatedPrincipal
  credentials:  thông tin bearer access token trong authentication object
  authorities:  các GrantedAuthority dùng kiểm quyền
  tokenAttributes: những attributes token được introspector giữ lại
  authenticated: true
```

`BearerTokenAuthentication#getTokenAttributes()` giúp truy cập metadata token. Tuy nhiên, **raw bearer token có thể còn nằm trong authentication/credentials**, nên không log hoặc serialize toàn bộ `Authentication`.

### Đọc authentication đã được Spring thiết lập

```java
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

Authentication authentication =
        SecurityContextHolder.getContext().getAuthentication();

if (authentication != null
        && authentication.isAuthenticated()
        && authentication.getPrincipal() instanceof OAuth2AuthenticatedPrincipal p) {
    Object sub = p.getAttribute("sub");
    // Tiếp tục xác minh subject/tenant và quyền ở domain layer.
}
```

Đoạn trên là **fragment để học API**, không phải cách xử lý authorization đầy đủ. Trong web application, ưu tiên inject `Authentication` hoặc `@AuthenticationPrincipal` tại endpoint, hạn chế gọi static context trong business code. **`isAuthenticated()` không có nghĩa mọi thao tác được phép**.

### Đừng nhầm token attributes và HTTP request attributes

`principal.getAttributes()` là metadata **identity/token** trong principal; `HttpServletRequest.getAttribute(...)` là dữ liệu gắn với HTTP request và **có thể do middleware điền vào**. Request attribute tự nó **không phải** claims do AS xác minh.

## 8. Phân biệt `principal.getName()`, `sub`, `username` và `client_id`

Giả sử introspection trả:

```json
{
  "active": true,
  "sub": "ord_sub_7x9q",
  "username": "linh.nguyen",
  "client_id": "orders-web",
  "scope": "orders:read",
  "aud": ["api://orders"]
}
```

| Giá trị | Có nghĩa là gì? | Có nên làm khóa authorization? |
|---|---|---|
| `sub=ord_sub_7x9q` | Chủ thể token theo AS; ví dụ pseudonym của orders-api. | **Có thể**, nếu được AS ràng buộc ổn định với tenant/audience và hợp đồng yêu cầu. |
| `username=linh.nguyen` | Tên đăng nhập/hiển thị, có thể đổi hoặc tái sử dụng. | **Tránh** dùng làm primary key của ownership. |
| `client_id=orders-web` | ID OAuth Client. | Không suy user identity từ field này. |
| `principal.getName()` | Tên principal do implementation/converter chọn. | Chỉ dùng như identity key khi contract đã nêu rõ. |

### Grant không có resource owner là người dùng

Với **Client Credentials Grant**, token đại diện cho một **Client application/service**, không nhất thiết có user `sub`. Khi code nghiệp vụ bắt buộc `sub`, phải phân biệt:

```text
user-delegated token:
    actor = end user
    client = orders-web

client-credentials token:
    actor = service/client
    user = không bắt buộc tồn tại
```

**Không tự tạo username từ `client_id`**, rồi ghi audit rằng một nhân viên đã thực hiện hành động. Policy máy–máy cần phân quyền theo service principal tương ứng.

## 9. Attributes có phải authorities không?

**Không.** `getAttributes()` trả dữ liệu; `getAuthorities()` trả quyền đã được ánh xạ theo cơ chế tin cậy.

```text
Principal attributes:
  scope: "orders:read orders:write"
  sub: "ord_sub_7x9q"
  tenant_id: "tenant-a"

GrantedAuthority strings:
  SCOPE_orders:read
  SCOPE_orders:write

Authorization rules:
  GET /orders/**  -> hasAuthority("SCOPE_orders:read")
  POST /orders/** -> hasAuthority("SCOPE_orders:write")
```

Spring Security opaque token mapping mặc định thường tạo `SCOPE_<scope>` authorities từ scope introspection; các cấu hình/phiên bản có thể thêm authorities/factors khác. **Một field `scope` không phải mảng các vai trò admin** và không tự có nghĩa `ROLE_ADMIN`.

### Cú pháp scope ở JSON và Java

Theo **RFC 7662**, field `scope` trên HTTP introspection response là **một chuỗi các giá trị cách nhau bằng dấu cách**:

```json
{
  "active": true,
  "scope": "orders:read orders:write"
}
```

Khi dùng `OAuth2AuthenticatedPrincipal`, kiểu Java của `scope` có thể đã được adapter **chuẩn hóa** thành một collection, tùy implementation/version. **Không tự viết `((String) getAttribute("scope")).split(" ")` nếu chưa kiểm contract**. Để kiểm scope trong Spring Security, thường dùng **`GrantedAuthority`** được tạo bởi introspector.

### Roles có nguồn riêng

Nếu AS cung cấp một extension `roles`, việc ánh xạ thành `ROLE_*` cần **policy riêng**:

- Chỉ đọc roles từ introspection đã được xác thực và được RS phân quyền nhận.
- Chỉ nhận **allowlist** vai trò đã định nghĩa, không nối giá trị tùy ý của Client vào `ROLE_`.
- Kiểm tenant/audience và phân biệt vai trò ứng dụng A với vai trò ứng dụng B.
- Không lấy `X-Roles`, `roles` query parameter hay request body do Client khai để tự cấp authority.

**Không ép mọi claim thành authority**: `email`, `sub` hoặc `username` là metadata định danh, không phải quyền tương đương `orders:delete`.

## 10. Cấu hình Spring Security Resource Server cho opaque token

Với Spring Boot Servlet API:

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
}
```

`application.yml`:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH_INTROSPECTION_URI}
          client-id: ${OAUTH_INTROSPECTION_CLIENT_ID}
          client-secret: ${OAUTH_INTROSPECTION_CLIENT_SECRET}
```

Biến môi trường ví dụ:

```text
OAUTH_INTROSPECTION_URI=https://auth.example.test/oauth2/introspect
OAUTH_INTROSPECTION_CLIENT_ID=orders-api-rs
OAUTH_INTROSPECTION_CLIENT_SECRET=<managed-secret>
```

Đây là **credential của RS** để introspect tại AS, không phải bearer token mà Client gửi đến API. Không commit secret thật vào Git/log, luôn bảo vệ kết nối RS→AS bằng HTTPS và kiểm certificate.

### `SecurityFilterChain`

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersSecurityConfiguration {
    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults()));
        return http.build();
    }
}
```

**Điều kiện áp dụng:** ví dụ cho API stateless dùng Bearer header; các endpoint khác cần route rules riêng. Nếu hệ thống dùng cookie/session browser để xác thực, **CSRF policy phải xét riêng**, không vô điều kiện tắt CSRF. `SCOPE_orders:read` vẫn chưa đủ để chứng minh quyền với đơn hàng 42.

### Custom introspector có thể bổ sung metadata policy

```java
OpaqueTokenIntrospector base =
        SpringOpaqueTokenIntrospector.withIntrospectionUri(uri)
                .clientId(clientId)
                .clientSecret(clientSecret)
                .build();
```

Đây là **fragment minh họa Spring Security 6.5+** với `uri/clientId/clientSecret` được ứng dụng cung cấp từ cấu hình. Nếu dùng phiên bản cũ hơn, xem API tương ứng; không tự trộn nhiều beans/filter chains mà không kiểm context thực tế.

## 11. Đọc attributes trong Controller bằng `@AuthenticationPrincipal`

Controller có thể nhận principal đã được Spring Security đặt trong context:

```java
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ProfileController {

    @GetMapping("/me/subject")
    public String subject(
            @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {
        Object raw = principal.getAttribute("sub");
        if (!(raw instanceof String subject) || subject.isBlank()) {
            throw new IllegalStateException("No trusted subject available");
        }
        return subject;
    }
}
```

Đây là ví dụ **học cách lấy attribute**; production phải cân nhắc **mục đích và quyền của endpoint** trước khi trả `sub` ra bên ngoài. Nếu `sub` là user-global ID, đưa nó vào mọi API response có thể tạo khả năng liên kết giữa hệ thống.

### Không dùng `@RequestParam` như identity đáng tin

```java
// SAI nếu dùng làm căn cứ cấp quyền:
@GetMapping("/orders")
String orders(@RequestParam String username) {
    return orderService.findAllForUsername(username).toString();
}
```

`username` đến từ query do caller tự khai, **không phải principal đã được AS xác minh**. Nếu muốn tìm đơn hàng của chính người gọi, hãy lấy subject từ `@AuthenticationPrincipal` và tra mapping được cấp quyền ở tầng nghiệp vụ.

### Không trả mọi attribute một cách thuận tiện

```java
// KHÔNG KHUYẾN NGHỊ:
@GetMapping("/debug-principal")
Map<String, Object> all(
        @AuthenticationPrincipal OAuth2AuthenticatedPrincipal p) {
    return p.getAttributes();
}
```

Đoạn trên có thể rò email/username, tenant, client ID hoặc metadata nội bộ. Không để endpoint debug như vậy trong production. Hãy xây response DTO được **allowlist field theo mục đích và quyền**.

## 12. Typed access: kiểm dữ liệu trước khi dùng

`Map<String,Object>` không bảo đảm compile-time types. Một AS có thể trả `aud` là chuỗi, một AS khác trả danh sách; Java introspector còn có thể chuyển các giá trị thời gian thành `Instant`.

### `sub` và `tenant_id`

```java
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

public record ActorContext(String subject, String tenantId) {
    public static ActorContext from(OAuth2AuthenticatedPrincipal p) {
        Object subValue = p.getAttribute("sub");
        Object tenantValue = p.getAttribute("tenant_id");

        if (!(subValue instanceof String sub) || sub.isBlank()) {
            throw new IllegalStateException("Missing subject");
        }
        if (!(tenantValue instanceof String tenant) || tenant.isBlank()) {
            throw new IllegalStateException("Missing trusted tenant");
        }
        return new ActorContext(sub, tenant);
    }
}
```

**Giới hạn:** `tenant_id` là extension theo hợp đồng, không có sẵn ở mọi AS. Nếu RS bắt buộc tenant và AS không cung cấp, phải có **dịch vụ identity/authorization đáng tin** để lấy tenant hoặc từ chối; không lấy tenant ID từ header `X-Tenant-Id` do Client tự đặt làm bằng chứng.

### `aud` dưới dạng String hoặc Collection

```java
import java.util.Collection;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

public final class AudienceAttributes {

    public static boolean contains(
            OAuth2AuthenticatedPrincipal principal, String audience) {
        Object value = principal.getAttribute("aud");
        return audience.equals(value)
                || (value instanceof Collection<?> values
                    && values.contains(audience));
    }
}
```

**Đối chiếu chính xác** `"api://orders"`; không dùng `contains("orders")` kiểu substring. Nếu attribute có kiểu/giá trị không thuộc contract, phải **từ chối hoặc báo lỗi hợp đồng**, không tự phân tích bằng phép đoán.

### `exp` ở HTTP khác kiểu Java

```text
Raw RFC 7662 response:
    exp = 2000000600   (Unix epoch seconds)

Java OAuth2AuthenticatedPrincipal:
    exp có thể là Instant, Number hoặc kiểu đã chuẩn hóa
    tùy introspector/version và contract
```

Không viết code ép `(Long) principal.getAttribute("exp")` mà chưa kiểm kiểu. Hợp đồng phải nói rõ: AS bảo đảm `active` bao gồm expiration hay RS phải kiểm thêm? Nếu RS cache kết quả, cần bảo đảm **cache hết hạn không muộn hơn token**.

## 13. Kiểm quyền sở hữu tài nguyên bằng principal attributes

Ví dụ `GET /orders/42`: token có `scope=orders:read` nhưng người dùng không sở hữu order 42. **Route-level authority không đủ**.

```text
Token A:
  active = true
  aud = api://orders
  scope = orders:read
  sub = ord_sub_7x9q
  tenant_id = tenant-a

Order 42:
  owner_subject = ord_sub_OTHER
  tenant_id = tenant-a

Result:
  DENY (sai owner), dù token active và scope đúng.
```

### Java policy cho owner/tenant

```java
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

record OrderRecord(
        String orderId,
        String tenantId,
        String ownerSubject) {
}

final class OrderAccessPolicy {
    boolean canRead(
            OAuth2AuthenticatedPrincipal principal,
            OrderRecord order) {
        Object sub = principal.getAttribute("sub");
        Object tenant = principal.getAttribute("tenant_id");

        return sub instanceof String subject
                && tenant instanceof String tenantId
                && !subject.isBlank()
                && !tenantId.isBlank()
                && tenantId.equals(order.tenantId())
                && subject.equals(order.ownerSubject());
    }
}
```

**Đây chỉ là object-level check.** Endpoint phải có authentication, đúng `aud` và `SCOPE_orders:read` trước khi dùng policy này; bản thân `OrderAccessPolicy` không tự introspect token. Với service accounts, policy khác có thể dựa trên `client_id` và quyền dịch vụ; không được gán mặc định một user giả.

### Vì sao phải kiểm cả tenant?

Hai tenant có thể cùng một format `sub`, hoặc một subject alias chỉ có nghĩa trong một tenant. **Chỉ khớp `sub` mà bỏ tenant/issuer** dễ dẫn đến cross-tenant access nếu mapping không được namespaced đúng.

## 14. Kiểm audience trước khi dùng attributes như identity

Một introspection response có thể trả `active:true` cho token được cấp tới `payments-api`:

```json
{
  "active": true,
  "sub": "pay_sub_4n2m",
  "scope": "payments:read",
  "aud": ["api://payments"]
}
```

**Orders API không được nhận token này**, dù `sub` là string hợp lệ. Không dùng một `sub` từ token sai audience để quyết định ownership.

### Decorator introspector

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
            OpaqueTokenIntrospector delegate, String expectedAudience) {
        this.delegate = delegate;
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String rawToken) {
        OAuth2AuthenticatedPrincipal p = delegate.introspect(rawToken);
        Object aud = p.getAttribute("aud");

        boolean valid = expectedAudience.equals(aud)
                || (aud instanceof Collection<?> audiences
                    && audiences.contains(expectedAudience));

        if (!valid) {
            throw new BadOpaqueTokenException(
                    "Token is not intended for this Resource Server");
        }
        return p;
    }
}
```

**Chỉ áp dụng khi audience của RS được cấu hình đáng tin**, không nhận `expectedAudience` trực tiếp từ header do caller tự khai. Implementation mẫu hỗ trợ `aud` String hoặc Collection; production phải validate schema/issuer/tenant, cache và cấu hình đúng ứng dụng.

**Decorator này phải chạy trước khi principal được dùng cho authorization**. Không để endpoint kiểm `sub` rồi mới phát hiện token không đúng audience.

## 15. Attributes từ nguồn nào là đáng tin?

Một attribute có thể có cùng tên nhưng đến từ **nhiều nguồn**, với mức tin cậy rất khác:

| Nguồn của `sub`/`roles`/`tenant_id` | Đáng tin cho authorization? | Điều kiện |
|---|---|---|
| **AS introspection đã được xác thực** | **Có thể**, trong phạm vi hợp đồng. | AS đáng tin, RS được phép introspect; check active/aud/tenant/expiry. |
| JWT claims sau khi decoder xác minh | **Có thể**, nếu token type/claims đúng policy. | Chữ ký, key issuer, audience, exp/nbf và trust boundary hợp lệ. |
| `X-Verified-Subject` từ gateway | **Chỉ khi** kênh và gateway được xác thực. | Strip/overwrite ingress headers, mTLS/service identity, chống backend bypass. |
| `X-User-Id` trực tiếp từ Internet | **Không**. | Caller tự đặt được. |
| Query `?sub=...` hoặc body `{"roles":["ADMIN"]}` | **Không**. | Dữ liệu do Client tự khai. |
| Session data từ hệ thống riêng | **Có thể**, nếu có xác thực và session integrity. | Không nhầm principal cookie/session với OAuth token principal. |
| Cached introspection response | **Có thể trong thời hạn policy**. | Namespaced key, TTL/`exp`/no-store/revocation freshness. |

**Quy tắc:** chỉ đưa metadata đã được **xác minh từ nguồn đáng tin** vào principal phục vụ authorization. Đừng nhận một header `sub` của Client rồi copy thẳng vào `SecurityContext`.

### Khi Gateway introspect thay backend

Nếu Gateway kiểm token rồi gửi identity context cho backend:

```text
Client -> Gateway -> Backend

BAD:
  Client: X-Verified-Subject: admin
  Gateway: forwards header unchanged
  Backend: trusts "admin"

BETTER:
  Gateway: strips external identity headers
  Gateway: authenticates token via AS
  Gateway: creates trusted internal identity assertion/context
  Gateway -> Backend: authenticated secure channel
  Backend: verifies caller/context and checks local permissions
```

**Không coi “ở mạng nội bộ” tự động bằng “đã xác thực”**. Backend phải chống đường gọi trực tiếp và giả mạo metadata.

## 16. Principal attributes và quyền riêng tư

Opaque token có thể giảm việc lộ claims trong chuỗi credential, nhưng introspection response và principal **vẫn có thể chứa PII**.

```json
{
  "active": true,
  "username": "linh.nguyen",
  "sub": "linh.nguyen@example.test",
  "client_id": "orders-web",
  "scope": "orders:read",
  "aud": ["api://orders"]
}
```

Ở ví dụ này, **username/email vẫn có thể bị lộ** khi log `principal.getAttributes()` hoặc trả JSON debug. Có thể thiết kế response tối thiểu:

```json
{
  "active": true,
  "sub": "ord_sub_7x9q",
  "scope": "orders:read",
  "aud": ["api://orders"]
}
```

### Mức giảm tiết lộ

- **Không trả `username`/email** cho RS không cần thông tin định danh trực tiếp.
- **`sub` dạng pseudonym theo audience** có thể giảm liên kết người dùng xuyên dịch vụ.
- Không gắn user ID nội bộ toàn cục làm `sub` cho mọi bên nếu không có mục đích.
- Không trả full principal attributes ở Controller/log/API gateway.
- Nếu cần hồ sơ người dùng, dùng **API/profile service có authorization riêng**, không biến introspection thành dịch vụ lộ PII.

**Pseudonym không đồng nghĩa anonymous:** bên có mapping hoặc các dữ liệu kết hợp như IP, hành vi và số điện thoại vẫn có thể nhận diện người dùng. Mục tiêu ở đây là **data minimization** chứ không tuyên bố ẩn danh tuyệt đối.

## 17. Lọc và chuẩn hóa attributes bằng decorator

Một AS có thể trả metadata nhiều hơn RS cần. Spring Security cho phép bọc `OpaqueTokenIntrospector` để kiểm hợp đồng và trả principal tối thiểu cho phần còn lại của ứng dụng.

### Mẫu decorator giảm dữ liệu

```java
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Set;

import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class MinimizedPrincipalIntrospector
        implements OpaqueTokenIntrospector {

    private static final Set<String> ALLOWED = Set.of(
            "sub", "aud", "scope", "exp", "client_id", "tenant_id");

    private final OpaqueTokenIntrospector delegate;
    private final String audience;

    public MinimizedPrincipalIntrospector(
            OpaqueTokenIntrospector delegate, String audience) {
        this.delegate = delegate;
        this.audience = audience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // Delegate phải xác minh token tại AS đáng tin.
        OAuth2AuthenticatedPrincipal source = delegate.introspect(token);

        Object rawAudience = source.getAttribute("aud");
        boolean allowed = audience.equals(rawAudience)
                || (rawAudience instanceof Collection<?> values
                    && values.contains(audience));
        if (!allowed) {
            throw new BadOpaqueTokenException("Wrong token audience");
        }

        Object rawSub = source.getAttribute("sub");
        if (!(rawSub instanceof String subject) || subject.isBlank()) {
            throw new BadOpaqueTokenException("Missing required subject");
        }

        Map<String, Object> minimal = new LinkedHashMap<>();
        for (String key : ALLOWED) {
            if (source.getAttributes().containsKey(key)) {
                minimal.put(key, source.getAttributes().get(key));
            }
        }

        // Authorities vẫn được lấy từ introspector tin cậy.
        return new DefaultOAuth2AuthenticatedPrincipal(
                subject, minimal, source.getAuthorities());
    }
}
```

**Ràng buộc của ví dụ:** dành cho **user-bound tokens** có `sub` đáng tin và một audience cố định. Với `client_credentials`, ứng dụng có thể cần service principal khác. Mã trên **không tự kiểm revocation, token binding, exp/nbf, client authentication hoặc tenant isolation** ngoài những gì delegate/AS và cấu hình khác đã làm.

### Vì sao không xóa `aud` hoặc `scope` tùy tiện?

Một số middleware/authorization components cần metadata để thực thi chính sách. Nếu lọc hết field rồi API không kiểm audience/tenant nữa, việc “giảm PII” có thể làm **yếu bảo mật**. Chỉ xóa những field không có mục đích, giữ đúng dữ liệu để các kiểm tra còn lại vẫn chạy.

### Vì sao không thay tên bằng username?

`new DefaultOAuth2AuthenticatedPrincipal(username, ...)` có thể khiến code business, audit và log dùng username làm identity key. Nếu có pseudonymous `sub`, ưu tiên tên principal tương ứng hợp đồng **subject alias**; không tự tiết lộ username hoặc biến nó thành khóa ổn định khi không cần.

## 18. Thêm authority từ attributes: cần chính sách nghiêm ngặt

Một API có thể cần mapping một extension role đã được AS chứng thực thành Spring authority. **Không phải cứ thấy attribute `roles` là tự thêm mọi `ROLE_*`**.

### Ví dụ allowlist mapping

```java
import java.util.Collection;
import java.util.HashSet;
import java.util.Set;

import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

public final class TrustedRoleMapping {

    private static final Set<String> ALLOWED = Set.of(
            "orders_viewer", "orders_editor");

    public static Set<GrantedAuthority> map(
            OAuth2AuthenticatedPrincipal principal) {

        Set<GrantedAuthority> authorities =
                new HashSet<>(principal.getAuthorities());
        Object raw = principal.getAttribute("roles");

        if (raw instanceof Collection<?> roles) {
            for (Object value : roles) {
                if (value instanceof String role && ALLOWED.contains(role)) {
                    switch (role) {
                        case "orders_viewer" ->
                                authorities.add(new SimpleGrantedAuthority(
                                        "ROLE_ORDERS_VIEWER"));
                        case "orders_editor" ->
                                authorities.add(new SimpleGrantedAuthority(
                                        "ROLE_ORDERS_EDITOR"));
                        default -> { }
                    }
                }
            }
        }
        return authorities;
    }
}
```

**Chỉ gọi mapping này trên `OAuth2AuthenticatedPrincipal` đã đến từ introspector tin cậy**, và chỉ khi AS có contract `roles` đúng đối tượng, audience và tenant. Nếu API công khai còn nhận `roles` từ JSON request, **không bao giờ trộn chúng** với AS roles. Ví dụ chỉ tạo `GrantedAuthority`, **không tự cài converter/filter** vào Spring context; cần kiểm pipeline thực tế khi tích hợp.

### Role theo tenant

Nếu `orders_editor` chỉ áp dụng trong `tenant-a`, một authority toàn cục `ROLE_ORDERS_EDITOR` có thể gây lỗi xuyên tenant. Hãy ràng buộc tenant tại domain authorization, hoặc dùng authority có scope tenant theo policy. **Authority không mang ngữ cảnh tenant thường không đủ để cho phép sửa mọi dữ liệu**.

## 19. Expiration, revocation và cache ảnh hưởng attributes thế nào?

Một `OAuth2AuthenticatedPrincipal` có thể chứa metadata **đúng tại thời điểm introspection**, nhưng trạng thái token có thể đổi theo thời gian.

```text
T0: AS phát token A, exp=T0+600
T1: RS introspect A -> active=true, sub=ord_sub_7x9q, scope=orders:read
T2: RS cache principal/metadata trong TTL được phép
T3: AS revoke A
T4: Một RS node có thể còn cache active cho đến TTL/invalidation
T5: RS kiểm lại AS -> active=false; authentication thất bại
```

**Principal attributes trong cache không tự là chứng cứ token hiện vẫn active**. Nếu RS lưu metadata lâu hơn `exp` hoặc SLA thu hồi, token hết hạn/revoked có thể tiếp tục được chấp nhận.

### Một chính sách TTL khái niệm

```text
remaining_token_lifetime = max(0, exp - now)
allowed_positive_cache_ttl = min(
    local_configured_ttl,
    AS_permitted_ttl,
    remaining_token_lifetime,
    revocation_freshness_budget
)

if introspection_HTTP_response_says_no_store:
    do_not_cache()
```

`AS_permitted_ttl` và `revocation_freshness_budget` là **giới hạn policy/contract**, không phải JSON fields bắt buộc của RFC 7662. Khi thiếu `exp` hoặc thiếu guarantee trạng thái, cần policy hữu hạn và cẩn trọng, có thể **không cache**.

### Cache key và audience

Đừng cache một principal theo raw token rồi **tái sử dụng quyền của `orders-api` tại `payments-api`**. Cache phải gắn **issuer/AS, tenant, resource audience, token identity hoặc lookup tag an toàn, quyền của introspection caller** theo kiến trúc. Không dùng raw bearer token làm log/metrics label.

### Khi AS mất kết nối

Nếu cache còn hợp lệ **theo chính sách được phép**, RS có thể dùng nó. Nếu đã hết TTL hoặc có `Cache-Control: no-store`, **không dùng `lastKnownPrincipal` để tự cho qua**. Cần **fail closed** khi không xác minh được token.

## 20. Lỗi introspection và attributes không hợp lệ

| Tình huống | Điều RS biết | Kết quả an toàn |
|---|---|---|
| `active:false` | Token không active/unknown/RS không được phép biết. | Không tạo principal được xác thực. |
| `active:true` nhưng thiếu `sub`, RS cần user subject. | Không đủ identity metadata theo hợp đồng. | Không cấp quyền cho nghiệp vụ user-bound; lỗi hợp đồng hoặc từ chối. |
| `active:true` nhưng `aud` sai. | Token dành cho RS khác. | Từ chối qua introspector decorator/authorization. |
| `scope` thiếu quyền cần cho route. | Token xác thực nhưng không đủ scope. | Thường 403, không side effect. |
| `tenant_id` sai/không có. | Không chứng minh thuộc tenant mong đợi. | Từ chối object/domain authorization. |
| `exp` đã qua hạn. | Token không còn hợp lệ theo policy. | Từ chối, dù record AS còn tồn tại. |
| AS timeout/HTTP 5xx. | Chưa có quyết định active đáng tin. | Fail closed nếu không có cache hợp lệ. |
| HTTP 200 nhưng JSON `active` là string. | Response sai schema RFC. | Không ép thành Boolean rồi tạo principal. |
| `cnf` có DPoP/mTLS binding, request thiếu proof. | Có metadata binding nhưng chưa chứng minh possession. | Nếu route bắt buộc sender-binding, từ chối; không downgrade. |

**HTTP 401/403/503 cụ thể phụ thuộc entry point/exception handling/version của Spring Security**, không thể suy từ `principal.getAttributes()` riêng lẻ. Tách **token invalid** khỏi **AS outage** trong telemetry để không che lấp lỗi hạ tầng.

### Authentication không có nghĩa authorization

Ngay cả khi `Authentication#isAuthenticated()` là `true`, ứng dụng vẫn có thể trả 403 cho thiếu scope hoặc object ownership. Đừng đổi một request thiếu quyền thành “user anonymous” rồi tiếp tục API bằng dữ liệu mặc định.

## 21. Unit test attributes và authorities

Unit test có thể xây **fake `OAuth2AuthenticatedPrincipal`** để kiểm code xử lý attributes. Nó **không gọi AS và không xác minh một token thật**.

### Test typed subject và audience

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

class PrincipalAttributesTest {

    @Test
    void readsSubjectAndAudience() {
        OAuth2AuthenticatedPrincipal p =
                new DefaultOAuth2AuthenticatedPrincipal(
                    "ord_sub_7x9q",
                    Map.of(
                        "sub", "ord_sub_7x9q",
                        "aud", List.of("api://orders"),
                        "tenant_id", "tenant-a"),
                    List.of());

        assertEquals("ord_sub_7x9q", p.getName());
        assertEquals("ord_sub_7x9q", PrincipalAttributes.requiredSubject(p));
        assertTrue(AudienceAttributes.contains(p, "api://orders"));
        assertFalse(AudienceAttributes.contains(p, "api://payments"));
    }

    @Test
    void missingSubjectIsNotAccepted() {
        OAuth2AuthenticatedPrincipal p =
                new DefaultOAuth2AuthenticatedPrincipal(
                    "unknown",
                    Map.of("aud", List.of("api://orders")),
                    List.of());

        assertThrows(IllegalStateException.class,
                () -> PrincipalAttributes.requiredSubject(p));
    }
}
```

**Test dùng các helper đã định nghĩa ở mục 5 và 12**, và kiểm hợp đồng của ứng dụng; không đánh đồng `getName()` có giá trị với việc có `sub` đáng tin. Thiếu subject user-bound phải được xử lý rõ, không fallback sang `username` do Client tự khai.

### Test object ownership

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;

class OrderAccessPolicyTest {
    @Test
    void rejectsAnOrderOwnedByAnotherSubject() {
        var principal = new DefaultOAuth2AuthenticatedPrincipal(
                "ord_sub_7x9q",
                Map.of("sub", "ord_sub_7x9q", "tenant_id", "tenant-a"),
                List.of());

        var policy = new OrderAccessPolicy();

        assertTrue(policy.canRead(
                principal, new OrderRecord("order-42", "tenant-a", "ord_sub_7x9q")));
        assertFalse(policy.canRead(
                principal, new OrderRecord("order-99", "tenant-a", "ord_sub_other")));
        assertFalse(policy.canRead(
                principal, new OrderRecord("order-42", "tenant-b", "ord_sub_7x9q")));
    }
}
```

**Unit test trên không kiểm scope/AS state**; chúng thuộc authentication/filter integration tests. Nếu cần multi-tenancy, phải kiểm cả issuer/tenant namespace và quyền khi resource ownership thay đổi giữa hai request.

## 22. Integration test Spring Security principal với MockMvc

Trong Spring Security Test, `SecurityMockMvcRequestPostProcessors.opaqueToken()` có thể **tạo một opaque-token Authentication giả** cho unit/MockMvc authorization tests. Nó **không gọi introspection endpoint thật**; vì thế dùng nó để test Controller/authorization, không dùng để kết luận cấu hình HTTP introspection của AS đã đúng.

### Ví dụ MockMvc với opaqueToken test postprocessor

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
class OrdersAuthorizationIntegrationTest {

    @Autowired
    MockMvc mvc;

    @Test
    void principalAttributesAreAvailableForProtectedRoute() throws Exception {
        mvc.perform(get("/orders/42").with(opaqueToken()
                .attributes(attrs -> {
                    attrs.put("sub", "ord_sub_7x9q");
                    attrs.put("tenant_id", "tenant-a");
                    attrs.put("aud", java.util.List.of("api://orders"));
                })
                .authorities(new SimpleGrantedAuthority("SCOPE_orders:read"))))
            .andExpect(status().isOk());
    }
}
```

**Điều kiện của ví dụ:** ứng dụng test phải có endpoint `GET /orders/42` và test fixture đơn hàng 42 thuộc `ord_sub_7x9q` trong `tenant-a`; các route/policy phải nhất quán. `import static` phải có cú pháp Java hợp lệ như dòng import ngay đầu ví dụ.

Thêm dependency `spring-security-test` và Spring Boot test starter tương thích. **MockMvc postprocessor bypass introspection thật**; cần test riêng với fake HTTP AS cho `active:true/false`, malformed JSON, timeout, auth RS→AS và token revoked.

### Đừng chỉ kiểm HTTP 200

Nếu endpoint `POST /orders` bị thiếu scope, test không chỉ `403` mà còn xác minh **không có order mới hoặc event được phát**. Với token sai tenant/subject, kiểm response không lộ dữ liệu của người khác. Dùng fake test tokens, **không dùng bearer token production trong test/log**.

## 23. Ma trận kiểm thử principal attributes

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| **P01** | AS trả `active:true` và `sub` hợp lệ. | Introspector tạo principal với subject theo contract. |
| **P02** | AS trả `active:false`. | Không tạo principal authenticated. |
| **P03** | AS HTTP 200 nhưng `active` là string `"true"`. | Không ép kiểu rồi cấp quyền. |
| **P04** | `username` có nhưng `sub` thiếu, API đòi user subject. | Không tự coi username tương đương principal key. |
| **P05** | Client Credentials Grant, không có user subject. | API phân biệt service principal với user-bound policy. |
| **P06** | `scope="orders:read orders:write"`. | Authorities `SCOPE_orders:read`/`SCOPE_orders:write` theo mapping. |
| **P07** | `scope` thiếu `orders:write`, gọi POST. | Authorization từ chối, không tạo side effect. |
| **P08** | `aud=api://payments` tại orders-api. | Từ chối dù `active:true`. |
| **P09** | `aud` trả String và List theo hợp đồng AS. | Validator xử lý đúng hai dạng, không substring. |
| **P10** | `tenant_id` thiếu hoặc sai. | Không truy cập đơn hàng của tenant khác. |
| **P11** | Đúng tenant/scope nhưng sai owner subject. | Object authorization từ chối. |
| **P12** | `exp` ở ranh giới hết hạn. | Không cho token dùng quá hạn hoặc cache stale. |
| **P13** | Token revoked giữa các request. | Đáp ứng SLA thu hồi theo cache/invalidation. |
| **P14** | AS timeout/HTTP 5xx, không có cache hợp lệ. | Fail closed, không trả principal giả. |
| **P15** | AS `Cache-Control: no-store`. | Cache không lưu response trái policy. |
| **P16** | Introspection metadata có email/username không cần thiết. | Data minimization, không log hoặc trả full attributes. |
| **P17** | AS trả `roles=["admin"]` sai audience/tenant. | Không tự cấp `ROLE_ADMIN`; kiểm allowlist/trust. |
| **P18** | Client gửi header `X-Verified-Subject=admin`. | Backend không tin nếu thiếu gateway trust boundary. |
| **P19** | Cùng raw token ở hai audience khác nhau. | Không dùng cached principal của RS A để cấp quyền tại B. |
| **P20** | DPoP/mTLS-bound token thiếu proof. | RS sender-bound từ chối dù introspection active. |
| **P21** | MockMvc `opaqueToken()` test passes. | Không tuyên bố HTTP introspection thật đã được kiểm. |
| **P22** | Attribute kiểu sai, ví dụ `sub` là số. | Type validation từ chối, không tự fallback. |
| **P23** | `getName()` khác `sub`. | Business code dựa vào contract subject cụ thể, không nhầm name. |
| **P24** | Log in cả `Authentication`/`principal.attributes`. | Phát hiện rò metadata và sửa redaction. |

### Cách tổ chức tests

1. **Unit tests:** `DefaultOAuth2AuthenticatedPrincipal` và các helper lấy subject/audience/tenant; không cần network.
2. **Authorization tests:** Spring Security Test `opaqueToken()`, kiểm scopes và resource ownership.
3. **Integration tests:** HTTP mock AS trả introspection `active:true/false`, AS auth errors, exp/nbf và schema lỗi.
4. **Fault injection:** timeout, cache stale, revocation và cross-audience; test side effects bị chặn.
5. **Privacy tests:** kiểm log/metrics/response không chứa raw token, username hoặc profile metadata ngoài quyền.

**Không dùng test principal tự tạo để chứng minh RS đã xác thực đúng token thật.** Thứ tự tin cậy là HTTP→Filter→Introspector→Principal→Authorization.

## 24. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Cho rằng `principal.getAttributes()` là dữ liệu có sẵn trong chuỗi opaque token. | Nhầm nguồn xác thực và privacy. | Attributes đến từ introspection/nguồn tin cậy sau xác minh. |
| Dùng `principal.getName()` mặc định như username thật. | Sai identity mapping, audit và ACL. | Xác định contract cho `sub`, username và principal name. |
| Dùng `client_id` làm user ID với mọi grant. | Gán nhầm hành động Client thành người dùng. | Phân biệt service principal và user-delegated token. |
| Biến bất kỳ field `roles` thành `ROLE_ADMIN`. | Privilege escalation. | Allowlist roles và kiểm AS/audience/tenant. |
| Dùng `scope.contains("read")` để kiểm quyền. | Substring match sai scope. | Dùng `SCOPE_orders:read` authority chính xác. |
| Có `scope` rồi cho đọc mọi order. | BOLA/IDOR. | Object ownership/tenant authorization. |
| Chỉ kiểm `active:true` rồi bỏ audience. | Token API khác được dùng sai. | Exact audience validation. |
| Copy `X-User-Id` vào principal mà không có gateway trust. | Identity spoofing. | Strip header, internal authentication/integrity. |
| Ép kiểu mọi `exp` Java thành `Long`. | Runtime lỗi hoặc hiểu sai thời hạn. | Kiểm contract type; hiểu epoch seconds vs `Instant`. |
| Thiếu `sub` thì fallback “anonymous” nhưng cho phép request. | Fail open ở user-bound authorization. | Từ chối khi subject bắt buộc không có. |
| Log `principal.getAttributes()` để debug. | Rò username/email/audience/scope. | Redaction và data minimization. |
| Dùng raw bearer token làm correlation ID. | Credential leak và linkability. | Request ID ngẫu nhiên, audit reference riêng. |
| Cache principal `active:true` vượt `exp`. | Token expired/revoked vẫn có quyền. | TTL, invalidation, `no-store` theo policy. |
| AS timeout rồi dùng principal cache hết TTL. | Xác thực dựa trên bằng chứng stale. | Fail closed. |
| Thấy `cnf` là mặc định đã kiểm DPoP/mTLS. | Bypass sender binding. | Proof/certificate verification theo từng request. |
| Dùng `opaqueToken()` test postprocessor rồi tuyên bố AS integration đúng. | Bỏ lỗi HTTP/credential/protocol. | HTTP mock AS integration tests riêng. |

## 25. Checklist và câu hỏi ôn tập

Trước khi triển khai một API sử dụng opaque token principal:

1. **Xác định AS/issuer đáng tin** và introspection endpoint qua HTTPS với credential riêng của RS.
2. **Chỉ tạo principal sau khi introspection hợp lệ**, không dùng claims/headers do Client tự khai.
3. **Có contract rõ cho `sub`, `client_id`, `username` và `getName()`**, phân biệt user token với client credentials.
4. **Biết các field RFC 7662 optional**; nếu API đòi `sub`/`aud`/tenant, thiếu field phải xử lý an toàn.
5. **Kiểm kiểu attributes**: string/collection/epoch, không ép kiểu theo phỏng đoán.
6. **Dùng authorities cho scope**, không tự cho `ROLE_*` từ bất kỳ JSON field nào.
7. **Kiểm audience/issuer/tenant** trước khi dùng metadata làm căn cứ phân quyền.
8. **Kiểm object ownership** với subject/tenant đã xác minh; không dùng query username làm user principal.
9. **Giữ privacy**: hạn chế `username`/email, dùng pseudonym nếu thích hợp, không log full `Authentication`.
10. **Nếu custom introspector hoặc principal converter**, bảo toàn trust boundary và những metadata cần cho authorization.
11. **Cache theo hợp đồng**, TTL không vượt `exp`/revocation budget; lỗi AS không thành authenticated success.
12. **Nếu token sender-constrained**, RS phải có DPoP/mTLS proof validation, không chỉ tin `cnf`.
13. **Test riêng** unit principal, MockMvc authorization, HTTP introspection, timeout/revocation và side effects.
14. **Kiểm behavior theo Spring Security version**, đặc biệt claim type normalization và authorities/factors.

### Câu hỏi tự kiểm tra

**1. `getAttributes()` có phải chính là `getAuthorities()` không?**  
Không. Attributes là metadata tên–giá trị; authorities là quyền đã được ánh xạ/được tin cậy để Spring Security áp dụng authorization.

**2. `sub` có luôn là username hoặc email không?**  
Không. `sub` là subject identifier theo AS, có thể là pseudonym theo RS/audience. `username` optional và không nên làm identity key ổn định khi có thể đổi.

**3. Vì sao `principal.getName()` không luôn dùng làm owner ID?**  
Vì tên principal phụ thuộc implementation/converter và có thể không trùng `sub`. Quyền đối tượng phải dựa vào subject/tenant được hợp đồng xác nhận.

**4. `scope` trong introspection JSON có kiểu gì?**  
RFC 7662 định nghĩa chuỗi scope cách nhau bằng dấu cách. Java adapter có thể chuẩn hóa kiểu; để kiểm quyền Spring Security nên sử dụng authorities `SCOPE_*`.

**5. Nếu AS trả `active:true` và `aud=api://payments`, orders-api nên làm gì?**  
Từ chối token vì sai audience. Không đọc `sub` rồi xử lý đơn hàng chỉ vì token active.

**6. Vì sao không log `getAttributes()`?**  
Map có thể chứa username, email, tenant, scope và token identifiers; log tạo thêm bản sao dữ liệu nhạy cảm. Dùng request ID và trường đã redact theo mục đích.

**7. Principal có giữ quyền mãi mãi khi AS revoke token không?**  
Không. Nếu cache vẫn giữ active metadata, trạng thái có thể stale; RS phải tuân thủ TTL, `exp`, invalidation và SLA thu hồi.

**8. Khi mock `opaqueToken()` trong MockMvc, có đang gọi AS introspection thật không?**  
Không. Test postprocessor dựng authentication giả cho authorization tests; cần integration test riêng cho HTTP AS và parser.

**Ghi nhớ cốt lõi:** **Attributes của principal là metadata đã được đưa vào Spring Security sau bước xác thực token, không phải quyền được Client tự khai.** Với opaque token, nguồn metadata thường là **AS introspection**. `OAuth2AuthenticatedPrincipal` cung cấp `getName()`, `getAttributes()`, `getAttribute(...)` và `getAuthorities()`, nhưng **metadata ≠ authority ≠ quyền nghiệp vụ**. API an toàn phải **kiểm subject, audience, scope, tenant, object ownership, thời hạn, revocation, privacy và sender binding** theo hợp đồng đáng tin.

### Tài liệu tham khảo

- [Spring Security — Opaque Token Resource Server (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security API — OAuth2AuthenticatedPrincipal](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/core/OAuth2AuthenticatedPrincipal.html)
- [Spring Security API — DefaultOAuth2AuthenticatedPrincipal](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/core/DefaultOAuth2AuthenticatedPrincipal.html)
- [Spring Security API — BearerTokenAuthentication](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/authentication/BearerTokenAuthentication.html)
- [Spring Security API — OpaqueTokenIntrospector](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html)
- [Spring Security Test — Testing OAuth2](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8705 — OAuth 2.0 Mutual-TLS and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
