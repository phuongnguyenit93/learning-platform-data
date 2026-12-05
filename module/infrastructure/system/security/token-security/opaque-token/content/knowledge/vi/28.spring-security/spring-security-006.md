# OpaqueTokenAuthenticationProvider trong Spring Security

**Chương:** Spring Security  
**Mô-đun:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

`OpaqueTokenAuthenticationProvider` là một `AuthenticationProvider` của **Spring Security OAuth 2.0 Resource Server (Servlet)**. Nó tiếp nhận một yêu cầu xác thực chứa **opaque Bearer access token**, nhờ `OpaqueTokenIntrospector` xác minh token, sau đó tạo `Authentication` cho Spring Security. Khi cấu hình Resource Server bằng DSL chính thức, Spring Security có thể tự lắp ráp provider này trong chuỗi xác thực.

Opaque access token thường chỉ là một chuỗi bí mật có entropy cao. Resource Server (RS) không thể đọc chuỗi đó để tự biết `sub`, `scope`, `aud`, thời hạn hoặc trạng thái thu hồi. **Authorization Server (AS)** là nguồn có thẩm quyền; RS thường gọi **Token Introspection Endpoint theo RFC 7662** để biết token còn hoạt động hay không. Đây là khác biệt thiết kế quan trọng so với luồng JWT tự kiểm chữ ký và claims.

Bài này giải thích chi tiết vị trí của `OpaqueTokenAuthenticationProvider` trong **filter chain**, giao diện `supports`/`authenticate`, cách dùng `OpaqueTokenIntrospector` và `OpaqueTokenAuthenticationConverter`, cấu hình Spring Boot, tùy biến kiểm audience, mapping scope, xử lý lỗi, caching, revocation và kiểm thử. Mục tiêu không chỉ khiến API “nhận token”, mà còn thiết kế **ủy quyền đúng, không fail open và kiểm soát được tính mới của trạng thái token**.

> **Phạm vi phiên bản:** Ví dụ tập trung **Spring Security Servlet 6.5+ và 7.x**. `OpaqueTokenAuthenticationProvider` có từ 5.2; `setAuthenticationConverter` từ 5.8; builder `SpringOpaqueTokenIntrospector.withIntrospectionUri(...)` từ 6.5. Spring Security WebFlux dùng **ReactiveOpaqueTokenIntrospector** và các thành phần reactive tương ứng, không dùng trực tiếp provider Servlet như trong bài. Khi dùng Spring Boot, nên để BOM quản lý bộ phiên bản tương thích.

## 1. Provider này giải quyết việc gì?

Một Client gọi API đơn hàng:

```http
GET /orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opa_DEMO_RANDOM_TOKEN
```

RS không được phép giả định mọi chuỗi có tiền tố `opa_` đều hợp lệ; đây chỉ là ký hiệu giả trong ví dụ. Nếu không có cơ chế tự xác minh khác được AS cấp quyền, RS cần **introspection**:

```text
Bearer token từ Client
  -> Resource Server kiểm trạng thái qua AS
  -> nếu token active, lấy scope/audience/sub...
  -> xác thực token thành công
  -> kiểm quyền theo route và dữ liệu
  -> trả API response nếu được phép
```

`OpaqueTokenAuthenticationProvider` là một phần của **bước xác thực credential**, không trực tiếp phát hành, thu hồi hoặc làm mới access token.

| Công việc | Thành phần chính | Trách nhiệm của provider? |
|---|---|---|
| Đọc Bearer header từ HTTP request. | `BearerTokenAuthenticationFilter` và token resolver/converter của tầng web. | **Không**. |
| Chọn một provider phù hợp để xác thực. | `AuthenticationManager` / `ProviderManager`. | **Không**. |
| Introspect token và trả metadata đã xác minh. | `OpaqueTokenIntrospector`. | **Ủy quyền** cho introspector. |
| Tạo `Authentication` đã xác thực từ metadata hợp lệ. | `OpaqueTokenAuthenticationProvider` + converter. | **Có**. |
| Đặt authentication vào `SecurityContextHolder`. | Authentication filter và security context infrastructure. | **Không** trực tiếp trong Controller. |
| Kiểm route được cấp scope nào. | Spring Security authorization rules. | **Không**. |
| Kiểm người dùng có sở hữu đơn hàng cụ thể. | Authorization ở business/domain layer. | **Không**. |
| Phát token, xử lý refresh/revocation. | Authorization Server. | **Không**. |

**Phân biệt authentication và authorization:** Provider trả về authentication thành công **không có nghĩa** user/token được phép truy cập mọi endpoint.

## 2. Những API nên nhận diện đúng

| API | Package | Vai trò |
|---|---|---|
| `OpaqueTokenAuthenticationProvider` | `org.springframework.security.oauth2.server.resource.authentication` | Provider xác thực opaque Bearer token. |
| `BearerTokenAuthenticationToken` | `org.springframework.security.oauth2.server.resource.authentication` | Authentication request **chưa được xác minh**, chứa raw token. |
| `BearerTokenAuthentication` | `org.springframework.security.oauth2.server.resource.authentication` | Authentication thành công mặc định. |
| `OpaqueTokenIntrospector` | `org.springframework.security.oauth2.server.resource.introspection` | `introspect(String token)` trả `OAuth2AuthenticatedPrincipal` sau khi token hợp lệ. |
| `SpringOpaqueTokenIntrospector` | `org.springframework.security.oauth2.server.resource.introspection` | Adapter gọi AS introspection endpoint. |
| `OpaqueTokenAuthenticationConverter` | `org.springframework.security.oauth2.server.resource.introspection` | Chuyển token + principal đã xác minh thành `Authentication`. |
| `OAuth2AuthenticatedPrincipal` | `org.springframework.security.oauth2.core` | Principal với attributes và authorities. |
| `BearerTokenAuthenticationFilter` | `org.springframework.security.oauth2.server.resource.web.authentication` | Servlet filter khởi tạo luồng xác thực Bearer request. |
| `SecurityFilterChain` | `org.springframework.security.web` | Cấu hình HTTP authentication/authorization. |
| `JwtAuthenticationProvider` / `JwtDecoder` | Resource Server và JOSE/JWT APIs | Luồng **JWT**, không phải mặc định introspection opaque token. |

**Hai converter khác nhau:** `OpaqueTokenAuthenticationConverter` biến **kết quả introspection** thành `Authentication`. Trong Spring Security 7.x, `BearerTokenAuthenticationConverter` ở tầng **web** có nhiệm vụ biến **HTTP request** thành `BearerTokenAuthenticationToken`. Tên gần giống nhưng là hai extension point khác nhau; không thay thế lẫn nhau.

### Một nguyên tắc thiết kế

Không nên tự parse một opaque token như JWT, tạo authenticated principal từ nội dung chuỗi rồi bỏ qua AS. **Một chuỗi khó đoán không phải bằng chứng token đang active**, và cơ chế thu hồi sớm sẽ không hoạt động nếu RS chỉ kiểm format.

## 3. Luồng chi tiết từ HTTP tới SecurityContext

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant F as BearerTokenAuthenticationFilter
    participant M as ProviderManager
    participant P as OpaqueTokenAuthenticationProvider
    participant I as OpaqueTokenIntrospector
    participant AS as Authorization Server
    participant A as Authorization / API
    C->>F: GET /orders/42; Authorization: Bearer A
    F->>F: Tạo BearerTokenAuthenticationToken(A)
    F->>M: authenticate(request)
    M->>P: authenticate(BearerTokenAuthenticationToken)
    P->>I: introspect(A)
    I->>AS: POST /introspect với credential riêng của RS
    AS-->>I: active=true, scope, aud, sub, exp...
    I-->>P: OAuth2AuthenticatedPrincipal
    P->>P: Converter tạo BearerTokenAuthentication
    P-->>M: Authentication thành công
    M-->>F: Authentication thành công
    F->>F: Lưu Authentication vào SecurityContext
    F->>A: Tiếp tục filter chain
    A->>A: Kiểm scope, audience và quyền dữ liệu
    A-->>C: Response được phép
```

Nếu AS trả token inactive hoặc không thể xác minh, pipeline **không được** tạo authentication thành công và đi tiếp vào protected resource như một người dùng đã xác thực.

### Năm tình huống quan trọng

1. **Thiếu Bearer token:** route yêu cầu authentication thường từ chối bằng HTTP 401.
2. **AS trả `active: true`:** provider tạo `Authentication`; còn phải xét các luật authorization.
3. **AS trả `active: false`:** token bị từ chối, thường dẫn tới HTTP 401.
4. **Token active nhưng thiếu scope:** authentication đã có nhưng authorization không đạt, thường HTTP 403.
5. **AS timeout hoặc gặp HTTP 5xx:** không có kết luận token hợp lệ; **fail closed**. HTTP status cụ thể phụ thuộc exception handling, không mặc định mọi Spring Security version đều trả 503.

**HTTP 200 của introspection endpoint không đồng nghĩa token hợp lệ** nếu body là `{"active": false}`. `active` dạng Boolean mới là trường trạng thái theo RFC 7662.

## 4. Constructor, `supports` và `authenticate`

`OpaqueTokenAuthenticationProvider` triển khai `AuthenticationProvider` và là class `final`. Để tùy biến nên **compose** qua introspector/converter, không tạo subclass provider để ghi đè.

Constructor:

```java
import org.springframework.security.authentication.AuthenticationProvider;
import org.springframework.security.oauth2.server.resource.authentication.OpaqueTokenAuthenticationProvider;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

// introspector là bean/instance đã được cấu hình từ nguồn AS đáng tin.
AuthenticationProvider provider =
        new OpaqueTokenAuthenticationProvider(introspector);
```

**`supports(Class<?>)`** cho biết provider có thể xử lý `BearerTokenAuthenticationToken`, **không phải** bằng chứng token đã hợp lệ:

```java
var provider = new OpaqueTokenAuthenticationProvider(introspector);

boolean supported =
        provider.supports(BearerTokenAuthenticationToken.class); // true

boolean unsupported =
        provider.supports(UsernamePasswordAuthenticationToken.class); // false
```

Các tên class trong đoạn ngắn được giả định đã có import tương ứng. `supports(true)` chỉ cho biết **kiểu Authentication request** được hỗ trợ.

**`authenticate(Authentication)`** nhận request, lấy raw bearer token, gọi `introspector.introspect(token)`, sau đó ủy quyền converter tạo `Authentication`. Khi introspector phát tín hiệu token invalid, provider **không tự cho qua**.

```text
BearerTokenAuthenticationToken(raw token)
  -> OpaqueTokenIntrospector.introspect(raw token)
  -> OAuth2AuthenticatedPrincipal (nếu hợp lệ)
  -> OpaqueTokenAuthenticationConverter.convert(raw token, principal)
  -> BearerTokenAuthentication (mặc định)
```

## 5. AS introspection và các trạng thái token

Request điển hình từ RS tới AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-resource-server>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opa_RANDOM_ACCESS_TOKEN&token_type_hint=access_token
```

**Credential Basic là của RS để gọi introspection**, không phải mật khẩu của user và không phải raw bearer token đang được introspect. AS phải xác thực/phân quyền bên hỏi và không tiết lộ metadata token ngoài quyền.

Ví dụ token còn hoạt động:

```json
{
  "active": true,
  "client_id": "orders-mobile",
  "sub": "user-demo-123",
  "scope": "orders:read orders:write",
  "aud": ["api://orders"],
  "iat": 2000000000,
  "nbf": 2000000000,
  "exp": 2000000600
}
```

Ví dụ token expired/revoked/unknown:

```json
{
  "active": false
}
```

**RFC 7662 chỉ bắt buộc trường `active` dạng Boolean** trong một introspection response hợp lệ; các trường `scope`, `aud`, `exp`, `sub`, `client_id`... là tùy chọn theo RFC, nhưng một **hợp đồng RS–AS** có thể yêu cầu một số trường để thực thi authorization đúng.

**Không ép kiểu** `"active": "true"` thành `true` nếu schema response không hợp lệ. HTTP 401/500 hoặc timeout **không phải** một `active: false` đáng tin; đó là lỗi xác thực RS→AS hoặc lỗi hạ tầng.

### `scope` thành authorities

Theo RFC 7662, `scope` là **chuỗi phân cách bằng dấu cách**. Spring Security thông thường ánh xạ từng scope sang một `GrantedAuthority` có tiền tố `SCOPE_`:

```text
Introspection: "scope": "orders:read orders:write"

Authentication authorities:
  SCOPE_orders:read
  SCOPE_orders:write
```

Không dùng `String.contains("read")` để tự kiểm scope; phải so **đúng** tên quyền, tránh nhầm token có scope một API khác.

## 6. Authentication kết quả và principal

Sau introspection hợp lệ, Spring Security mặc định tạo `BearerTokenAuthentication`, trong đó:

- `getPrincipal()` thường là `OAuth2AuthenticatedPrincipal`.
- `getTokenAttributes()` cho phép truy cập thuộc tính token mà introspector đã trả.
- `getAuthorities()` chứa những quyền đã được ánh xạ từ scope và các authorities khác theo version/configuration.
- `SecurityContextHolder` lưu authentication trong request context thông qua filter chain, không phải bằng một lệnh Controller tự viết.

Ví dụ Controller đọc `sub` đã được AS cung cấp:

```java
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class SubjectController {

    @GetMapping("/me")
    String currentSubject(
            @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {
        String subject = principal.getAttribute("sub");
        return subject != null ? subject : "no-subject";
    }
}
```

**Mục đích duy nhất của ví dụ là minh họa đọc attribute**. API thực tế cần quyết định rõ nó có được phép trả `sub` hay không; không bao giờ trả raw token hoặc toàn bộ `principal.attributes` như một endpoint debug.

### Không mặc định `Authentication#getName()` là username

Trong cấu hình mặc định, tên authentication thường lấy từ `sub` khi có. `sub` có thể là pseudonym theo audience, internal user ID hoặc subject khác, **không nhất thiết là tên đăng nhập/email**. Với grant `client_credentials`, principal còn có thể đại diện cho Client thay vì một user.

### Lưu ý version 7.x

Theo reference hiện hành, một số nhánh Spring Security 7.x bổ sung authority authentication factor như **`FACTOR_BEARER`**. Vì vậy:

- Không viết test `authorities.size() == 2` chỉ vì có hai scope.
- Khi custom converter, không vô tình loại bỏ factor/authorities mà các security rules đang cần.
- Đối chiếu behavior của Spring Security version đang chạy; không dùng assumptions từ bài viết cũ.

## 7. Dependencies và cấu hình Spring Boot tối thiểu

Với Gradle:

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
}
```

Tương đương Maven:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
```

Không ép dependency version riêng trái với BOM Spring Boot tương ứng. 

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

Ví dụ giá trị (không phải secret thật):

```text
OAUTH_INTROSPECTION_URI=https://auth.example.test/oauth2/introspect
OAUTH_INTROSPECTION_CLIENT_ID=orders-rs
OAUTH_INTROSPECTION_CLIENT_SECRET=<managed-secret>
```

**Không commit secret thật** vào Git; nên cấp credential riêng của RS qua Secret Manager/KMS/runtime. Introspection endpoint cần HTTPS và RS phải được phân quyền để xem token metadata đúng phạm vi.

Nếu ứng dụng chưa có `OpaqueTokenIntrospector` bean, Spring Boot có thể cung cấp bean mặc định dựa vào properties. Tương tự, Boot có thể cấu hình filter chain mặc định khi ứng dụng không định nghĩa custom `SecurityFilterChain`. **Hãy viết rules cho các endpoint thực tế**, không dựa vào giả định “có starter là mọi route đều được bảo vệ đúng”.

## 8. `SecurityFilterChain` có kiểm scope rõ ràng

Một cấu hình Servlet API cho dịch vụ đơn hàng:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class OrdersSecurityConfiguration {

    @Bean
    SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        http
            .sessionManagement(s -> s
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

Đoạn code minh họa **một** `SecurityFilterChain`. Cần khai báo thêm các method `PUT`, `PATCH`, `DELETE`, route nội bộ và health endpoint theo yêu cầu thật; `anyRequest().denyAll()` tránh vô tình mở endpoint chưa được thiết kế.

**`hasAuthority("SCOPE_orders:read")` chỉ kiểm scope.** Với `GET /orders/42`, tầng nghiệp vụ còn phải kiểm subject/tenant có quyền đọc **order 42**. Một token active có scope đọc đơn hàng **không được phép đọc mọi đơn hàng của người khác**.

**CSRF:** API stateless xác thực qua Bearer header có threat model khác ứng dụng dùng cookie tự động gửi. Không sao chép `csrf.disable()` một cách mù quáng nếu browser session hoặc cookie cũng xác thực các request.

## 9. Tùy chỉnh `OpaqueTokenIntrospector` với bean

Để tự cấu hình client HTTP và kiểm metadata, nên khai báo một `OpaqueTokenIntrospector` bean hoặc truyền introspector vào DSL.

### Builder từ Spring Security 6.5

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
public class IntrospectionConfiguration {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String uri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String clientSecret) {

        return SpringOpaqueTokenIntrospector.withIntrospectionUri(uri)
                .clientId(clientId)
                .clientSecret(clientSecret)
                .build();
    }
}
```

`withIntrospectionUri(...)` được cung cấp từ **6.5**. Đối với 6.0–6.4, tham khảo API constructor/builder thực sự có trong version đó; không copy mã mới rồi tin rằng tất cả các nhánh đều giống nhau.

**Builder nhận `clientId` và `clientSecret` chưa URL-encode.** Đừng tự double-encode secret hoặc đưa credential RS vào query string của URI introspection.

### Một biến thể cấu hình qua DSL

```java
@Bean
SecurityFilterChain apiChain(
        HttpSecurity http,
        OpaqueTokenIntrospector introspector) throws Exception {
    http.authorizeHttpRequests(a -> a.anyRequest().authenticated())
        .oauth2ResourceServer(o -> o
            .opaqueToken(t -> t.introspector(introspector)));
    return http.build();
}
```

Các ví dụ `SecurityFilterChain` là **những lựa chọn độc lập**, không phải hướng dẫn tạo nhiều chain cùng match tất cả request trong một ứng dụng. Với nhiều chain, phải cấu hình matcher và thứ tự rõ ràng, test route nào thực sự được chọn.

## 10. Sử dụng provider trực tiếp trong `ProviderManager`

Phần lớn ứng dụng chỉ cần Resource Server DSL; **không cần tự tạo provider trong Controller**. Tuy nhiên, tạo thủ công có ích cho unit test hoặc integration adapter có `AuthenticationManager` tùy biến.

```java
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.ProviderManager;
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthenticationToken;
import org.springframework.security.oauth2.server.resource.authentication.OpaqueTokenAuthenticationProvider;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class ProviderExample {

    public static Authentication authenticate(
            OpaqueTokenIntrospector introspector, String rawToken) {

        OpaqueTokenAuthenticationProvider provider =
                new OpaqueTokenAuthenticationProvider(introspector);
        AuthenticationManager manager = new ProviderManager(provider);
        Authentication request =
                new BearerTokenAuthenticationToken(rawToken);

        return manager.authenticate(request);
    }
}
```

**Mã chỉ minh họa pipeline ở phạm vi phương thức.** Production không nên tạo `ProviderManager` mới mỗi HTTP request; hãy để Spring Security quản lý bean/filter/entry point. Nếu `authenticate` thất bại, API không được chuyển sang một principal “đã xác thực tạm”.

## 11. `OpaqueTokenAuthenticationConverter` để làm gì?

Sau khi introspector xác minh token hợp lệ, provider gọi `OpaqueTokenAuthenticationConverter` để tạo `Authentication`.

Giao diện:

```java
Authentication convert(
        String introspectedToken,
        OAuth2AuthenticatedPrincipal authenticatedPrincipal);
```

Provider có setter:

```java
OpaqueTokenAuthenticationProvider provider =
        new OpaqueTokenAuthenticationProvider(introspector);

provider.setAuthenticationConverter(customConverter);
```

`customConverter` ở ví dụ là một instance đã được định nghĩa thuộc `OpaqueTokenAuthenticationConverter`; đây là **mã minh họa API setter**, không phải class đầy đủ độc lập khi chưa khai báo biến.

| Khi cần tùy biến | Vị trí thích hợp | Lý do |
|---|---|---|
| Đổi cách tạo `Authentication` hoặc authorities sau introspection hợp lệ. | `OpaqueTokenAuthenticationConverter`. | Đây là nhiệm vụ của converter. |
| Kiểm audience/issuer/tenant theo token metadata. | Decorator của `OpaqueTokenIntrospector` hoặc policy đáng tin trước authorization. | Token không đúng miền phải **bị từ chối**, không chỉ đổi type. |
| Kiểm HTTP Bearer header, vị trí lấy token. | Servlet filter/request converter/resolver. | Không thuộc giai đoạn sau introspection. |
| Kiểm quyền trên một đơn hàng cụ thể. | Authorization manager, method security hoặc domain service. | Scope/principal thôi chưa đủ. |
| Cache kết quả introspection. | Wrapper introspector + cache được quản lý. | Có thể kiểm TTL, `no-store`, revocation và lỗi AS riêng. |

### Những nguy cơ của custom converter

- Không map `ROLE_ADMIN` hoặc quyền cao từ header/body do Client tự khai.
- Không ghi `introspectedToken` vào attributes/log; nó là raw bearer credential.
- Không quên scopes, issuer/tenant, principal hoặc authentication factors cần thiết.
- Không biến exception từ AS thành `Authentication` thành công.
- Kiểm kết quả converter theo **phiên bản Spring Security** đang chạy, nhất là khi có mô hình factors/MFA.

**Dùng converter cho business-specific principal là tùy chọn**, không phải bước bắt buộc của mọi Resource Server.

## 12. Tùy biến kiểm audience bằng introspector decorator

Giả sử AS phát token `aud=["api://payments"]`, nhưng request tới `orders-api`. Ngay cả khi `active:true`, token **không dành cho Resource Server này**.

Một decorator kiểm exact audience trước khi provider tạo authentication:

```java
import java.util.Collection;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AudienceCheckingIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String requiredAudience;

    public AudienceCheckingIntrospector(
            OpaqueTokenIntrospector delegate,
            String requiredAudience) {
        this.delegate = delegate;
        this.requiredAudience = requiredAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);
        Object audiences = principal.getAttribute("aud");

        boolean accepted = requiredAudience.equals(audiences)
                || (audiences instanceof Collection<?> values
                    && values.contains(requiredAudience));

        if (!accepted) {
            throw new BadOpaqueTokenException(
                    "Token audience does not match this resource");
        }
        return principal;
    }
}
```

**Đây là decorator dành cho RS có audience cố định**, giả định `aud` từ AS ở dạng chuỗi hoặc `Collection`. Production cần validate schema, issuer/tenant và các ràng buộc route khác; `aud` string chứa dấu cách/phẩy không được so substring. Không lấy `requiredAudience` từ input HTTP tùy ý của Client.

Đăng ký thay introspector bean ở mục 9:

```java
@Bean
OpaqueTokenIntrospector opaqueTokenIntrospector(
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
        String uri,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
        String clientId,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
        String clientSecret) {

    OpaqueTokenIntrospector base =
            SpringOpaqueTokenIntrospector.withIntrospectionUri(uri)
                    .clientId(clientId).clientSecret(clientSecret).build();

    return new AudienceCheckingIntrospector(base, "api://orders");
}
```

**Không thêm cả hai bean cùng tên vào cùng một configuration.** Ví dụ này **thay thế** bean đơn giản; các import Java được dùng tương tự mục 9. Với gateway xác minh nhiều API, audience policy phải căn cứ **route đích đã xác định đáng tin**, không dùng một global audience cho mọi backend.

### Vì sao throw `BadOpaqueTokenException`?

Audience không đúng nghĩa là token **không hợp lệ để dùng tại RS này**. `BadOpaqueTokenException` là kiểu exception Spring Security cho opaque token invalid. Đừng bắt mọi `OAuth2IntrospectionException` rồi biến thành token inactive, bởi lỗi timeout, TLS hoặc AS credential có thể là **lỗi xác minh hạ tầng**.

## 13. Kiểm expiration, issuer và trạng thái AS

Theo RFC 7662, `exp`/`nbf`/`iat` trong JSON có ý nghĩa Unix epoch giây. Nhưng các introspector trong Java có thể **chuẩn hóa kiểu attribute**, ví dụ thành kiểu thời gian; vì vậy hãy kiểm contract và Javadoc trước khi ép kiểu.

| Điều kiện | Rủi ro | Kiểm cần có |
|---|---|---|
| `active:false` | Token inactive, revoked, expired hoặc không nhận biết. | Từ chối token, không suy nguyên nhân nếu AS không tiết lộ. |
| `now >= exp` | Token đã hết hạn nếu không có leeway. | Không cấp quyền/cached success vượt `exp`. |
| `now < nbf` | Token chưa tới thời điểm có hiệu lực. | Không cho phép theo chính sách. |
| Sai `aud` | Token dành cho API khác. | Exact audience match. |
| Sai issuer/tenant | Token từ miền tin cậy khác. | Ràng buộc AS được cấu hình và context đã xác thực. |
| Grant hoặc Client đã bị vô hiệu | Token có thể inactive trước `exp`. | AS phản ánh trạng thái qua introspection. |
| Token không có `exp` nhưng RS cần hạn để cache | Thiếu cơ sở xác định TTL. | Hợp đồng AS/RS rõ hoặc không cache. |
| Metadata sai kiểu | Có thể ép kiểu nhầm, cấp quyền sai. | Validate schema, không cấp quyền theo phỏng đoán. |

**Không lấy `iat + TTL cấu hình giả định` thay cho expires_at có thẩm quyền**. Một token có thể bị thu hồi hoặc có TTL khác theo Client/scope/audience. RS không “gia hạn” token sau khi AS đã coi inactive.

### Revocation và cleanup

Token đã expired/revoked **vẫn có thể còn bản ghi trong database** để audit hoặc cleanup về sau. Bản ghi tồn tại không có nghĩa token `active`. Ngược lại, một token chưa tới `exp` nhưng AS đã revoke phải bị coi inactive khi trạng thái được nhìn thấy có thẩm quyền.

## 14. HTTP 401, 403 và lỗi phụ thuộc

| Tình huống | Ý nghĩa | Hành vi RS phù hợp |
|---|---|---|
| Thiếu Bearer token | Chưa có credential được chấp nhận. | 401 ở protected route. |
| Token không tồn tại, expired, revoked, inactive | Credential invalid. | Thường 401, Bearer `invalid_token`. |
| Token active nhưng sai audience | Không được cấp cho RS này. | Không cấp quyền; thông thường lỗi credential tại RS. |
| Token active, đúng aud, thiếu `orders:write` | Đã xác thực nhưng thiếu scope. | Thường 403, `insufficient_scope` nếu phù hợp. |
| Đúng scope nhưng sai ownership/tenant | Business authorization fail. | 403 hoặc 404 theo chính sách chống enumeration. |
| Introspection AS trả 401 vì credential RS sai | Lỗi giữa RS và AS. | Không cấp quyền; phân loại như dependency/configuration error. |
| AS timeout/5xx/schema hỏng | Không có bằng chứng xác thực đáng tin. | Fail closed; mã lỗi tùy cấu hình, có thể custom 503. |

Bearer challenge mẫu:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

**Không khẳng định Spring Security mặc định trả 503 cho mọi lỗi AS.** Exception mapping cụ thể phụ thuộc version/handler; test integration phải xác minh cả **không trả dữ liệu** và **HTTP status đúng API contract**.

### Không gộp mọi lỗi vào `invalid_token`

Nếu AS bị outage, RS không biết token đang active hay inactive. Trả “token expired” trong mọi trường hợp khiến Client refresh/re-login sai và che khuất sự cố hạ tầng. Nhưng **phân biệt lỗi** không được biến thành **cho phép request**; fail closed vẫn bắt buộc khi thiếu bằng chứng mới hoặc cache còn hạn được phép.

## 15. Caching introspection và độ trễ thu hồi

AS là dependency trên đường request. Nếu introspect từng request, latency và tải AS có thể tăng. Caching có thể hữu ích, **nhưng không nên giả định `OpaqueTokenAuthenticationProvider` tự cung cấp positive caching theo SLA của ứng dụng**. Thường cần wrapper introspector hoặc hạ tầng tương đương.

Ví dụ:

```text
T0:    AS phát A, exp=T0+600
T0+10: RS introspect A -> active=true
T0+20: AS revoke A
T0+21: RS có thể còn positive cache A
T0+N:  TTL hết hoặc invalidation tới -> RS thấy active=false
```

Một positive cache hợp lệ theo chính sách vẫn có thể tạo **độ trễ nhận biết revocation**. Nếu SLA thu hồi 5 giây nhưng cache 60 giây không có invalidation, hệ thống không đáp ứng SLA.

### TTL dương cần được giới hạn

```text
remaining_token_lifetime = max(0, exp - now)
effective_positive_ttl = min(
    local_cache_ttl,
    AS_permitted_ttl,
    remaining_token_lifetime,
    revocation_freshness_budget
)

if introspection_response_has_no_store:
    do_not_cache()
```

Các giới hạn `AS_permitted_ttl`, `revocation_freshness_budget` là **policy/contract**, không phải field bắt buộc RFC 7662. Thiếu `exp` thì dùng TTL hữu hạn được AS/RS xác nhận hoặc không cache; **không coi token sống vô hạn**.

### Cache key cần chú ý

- Issuer/AS và tenant đáng tin.
- Token được đại diện bởi lookup tag an toàn, tránh log raw credential.
- Audience/RS hoặc quyền introspection caller khi AS lọc metadata theo bên hỏi.
- Token type/binding context nếu kiến trúc yêu cầu.

**Không chuyển metadata cache của `orders-api` thành quyền tại `payments-api`**. Ngay cả khi cache `active:true` hợp lệ, mỗi request vẫn phải kiểm scope, audience, object authorization và DPoP/mTLS proof nếu token ràng buộc người gửi.

## 16. Timeout, throughput và resiliency

Khi AS introspection chậm hoặc mất kết nối, xác thực opaque token bị ảnh hưởng. Thiết kế vận hành cần:

1. **Connect/read timeout hữu hạn** và connection pool capacity phù hợp.
2. **HTTPS, certificate validation và credential rotation** cho RS→AS.
3. **Circuit breaker/backoff có giới hạn**, tránh retry storm khi AS outage.
4. **Rate limit/bulkhead**, không để attacker ép RS introspect hàng loạt token ngẫu nhiên làm kiệt AS.
5. **Metric latency/5xx/timeout/cache hit**, dùng nhãn cardinality hữu hạn, không chứa raw token.
6. **Chính sách khi mất kết nối**: cache vẫn hợp lệ được phép hoặc từ chối; không tạo authenticated principal giả.
7. **Phân biệt liveness và readiness**, tránh outage AS khiến mọi RS tự restart vô hạn.

Spring Security các nhánh mới còn có `RestClientOpaqueTokenIntrospector` nếu muốn cấu hình `RestClient`; `SpringOpaqueTokenIntrospector` cũng là adapter được hỗ trợ. **Không giả định timeout mặc định đã phù hợp SLO** và không đưa RS client secret vào URL/query.

Ví dụ anti-pattern:

```text
try:
    introspect(token)
catch (any network error):
    return authenticatedPrincipal("system")  # SAI: FAIL OPEN
```

Nếu không thể kiểm token bằng nguồn đáng tin hoặc cache còn hạn được phép, **không cấp quyền**.

## 17. Sender-constrained tokens: những gì Provider không tự bảo đảm

`OpaqueTokenAuthenticationProvider` được thiết kế cho **opaque Bearer tokens**. Một response introspection có `cnf` không tự khiến provider xác minh được DPoP proof hoặc mTLS certificate binding cho **mỗi HTTP request**.

Ví dụ token gắn khóa:

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["api://orders"],
  "cnf": {
    "jkt": "JWK_THUMBPRINT_DEMO"
  }
}
```

Với **DPoP (RFC 9449)**, RS cần kiểm proof JWT có chữ ký bằng private key đúng, `htm`, `htu`, `ath`, `iat`, `jti`/nonce, và đối chiếu thumbprint proof key với `cnf.jkt` được AS ràng buộc. **`active:true` không chứng minh bên gửi có private key**.

Với **mTLS-bound access token (RFC 8705)**, RS phải xác minh thumbprint chứng chỉ Client TLS đã được xác thực khớp `cnf["x5t#S256"]` của token. Header tự khai `X-Client-Cert` từ Internet không phải bằng chứng TLS.

| Kiểm tra | Opaque Bearer pipeline mặc định | Cần bổ sung khi áp dụng |
|---|---|---|
| Introspection `active` | Có, qua introspector. | Phân quyền RS gọi AS, timeout và policy AS. |
| Scope authorities | Có theo mapping/default. | Exact scope và business authorization. |
| Audience/tenant theo route | Không nên mặc định luôn đúng. | Decorator/policy với audience tin cậy. |
| DPoP proof per request | **Không chỉ nhờ `cnf.jkt`**. | DPoP-aware middleware, `jti` anti-replay và key binding. |
| mTLS certificate binding | **Không chỉ nhờ `cnf["x5t#S256"]`**. | TLS identity, thumbprint verification tại RS/gateway. |
| Cache/revocation policy | Không tự broadcast revoke. | AS state, TTL/invalidation và SLA tests. |

**Không downgrade một token DPoP/mTLS-bound thành bearer token** khi proof/chứng chỉ thiếu. Nếu không thể xác minh binding theo policy, request phải bị từ chối.

## 18. Privacy, secrets và observability

Opaque token giúp tránh lộ claims trong **chuỗi credential**; nhưng `BearerTokenAuthentication`, principal và introspection response vẫn có thể chứa metadata nhạy cảm.

**Không log mặc định:**

- `Authorization` header và raw access/refresh token.
- Credential Basic và request body `token=...` tại introspection endpoint.
- Toàn bộ `Authentication`, `principal.getAttributes()`, username/email và mapping `sub` không cần thiết.
- Full URL chứa token, query nhạy cảm hoặc bearer token trong exception.

**Có thể log an toàn hơn:**

| Trường | Mục đích | Giới hạn |
|---|---|---|
| `request_id` ngẫu nhiên | Kết nối log của một request. | Không là user ID dài hạn. |
| Route/service ID | Phân loại endpoint. | Không cần raw token. |
| Kết quả authentication/authorization | Success/invalid/scope-denied/AS-error. | Không ghi secret hoặc PII trong message. |
| Introspection latency, timeout rate | SLO, capacity và lỗi phụ thuộc. | Metric labels không có token/user identifier. |
| Issuer/tenant đã được kiểm soát | Điều tra sai trust boundary. | Không công bố mapping nhạy cảm. |

AS có thể dùng **pseudonymous `sub`** thay username, nhưng RS vẫn phải kiểm object authorization. Một token Bearer bị lộ có thể bị dùng lại bất kể không đọc được username từ nó.

## 19. Unit test `OpaqueTokenAuthenticationProvider`

**Unit test** không cần gọi AS thật. Dùng một fake `OpaqueTokenIntrospector` trả `OAuth2AuthenticatedPrincipal` cho token trong fixture.

### Trường hợp hợp lệ

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.ProviderManager;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthentication;
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthenticationToken;
import org.springframework.security.oauth2.server.resource.authentication.OpaqueTokenAuthenticationProvider;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class OpaqueProviderTest {

    @Test
    void successCreatesBearerTokenAuthentication() {
        OpaqueTokenIntrospector fake = token -> {
            assertEquals("opa_DEMO", token);
            return new DefaultOAuth2AuthenticatedPrincipal(
                    "demo-user",
                    Map.of(
                        "sub", "demo-user",
                        "scope", List.of("orders:read"),
                        "aud", List.of("api://orders")),
                    List.of(new SimpleGrantedAuthority("SCOPE_orders:read")));
        };

        var provider = new OpaqueTokenAuthenticationProvider(fake);
        Authentication authenticated = new ProviderManager(provider).authenticate(
                new BearerTokenAuthenticationToken("opa_DEMO"));

        assertNotNull(authenticated);
        assertTrue(authenticated.isAuthenticated());
        assertInstanceOf(BearerTokenAuthentication.class, authenticated);
        assertEquals("demo-user", authenticated.getName());
        assertTrue(authenticated.getAuthorities().stream()
                .anyMatch(a -> "SCOPE_orders:read".equals(a.getAuthority())));
    }
}
```

**Không assert số lượng authorities chính xác bằng số scope**: Spring Security có thể bổ sung `FACTOR_BEARER` hoặc authorities khác tùy version. Hãy assert **quyền mong đợi có mặt** và quyền không được phép **không tự xuất hiện**.

### Trường hợp token inactive

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.ProviderManager;
import org.springframework.security.core.AuthenticationException;
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthenticationToken;
import org.springframework.security.oauth2.server.resource.authentication.OpaqueTokenAuthenticationProvider;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class InvalidOpaqueTokenTest {

    @Test
    void inactiveTokenIsNotAuthenticated() {
        OpaqueTokenIntrospector fake =
                token -> { throw new BadOpaqueTokenException("inactive token"); };
        var manager = new ProviderManager(
                new OpaqueTokenAuthenticationProvider(fake));

        assertThrows(AuthenticationException.class, () ->
                manager.authenticate(
                        new BearerTokenAuthenticationToken("opa_REVOKED")));
    }
}
```

Đây là test hành vi **provider + fake introspector**, không thay thế test HTTP. Cần kiểm chi tiết exception mapping trong phiên bản đang chạy. Không đưa token thật vào fixture hoặc trace.

### Kiểm `supports`

```java
assertTrue(provider.supports(BearerTokenAuthenticationToken.class));
assertFalse(provider.supports(UsernamePasswordAuthenticationToken.class));
```

Fragment trên giả định có `provider` và các import tương ứng. `supports` chỉ chứng minh **loại yêu cầu** được hỗ trợ, không chứng minh token đã được AS xác minh.

## 20. Integration test và fault injection

Một test Spring Boot/MockMvc hoặc HTTP-level với fake AS phải kiểm **SecurityFilterChain thực** và status/side effect, không chỉ trả về một `Authentication` object.

| Tình huống | Trạng thái AS/RS | Kỳ vọng |
|---|---|---|
| Token hợp lệ | `active:true`, đúng aud/scope/tenant. | GET được phép **nếu** quyền object hợp lệ. |
| Không có Authorization | Thiếu bearer token. | 401 ở protected route. |
| Token không tồn tại | Introspection HTTP 200, `active:false`. | Từ chối, thường 401. |
| Token expired hoặc revoked | AS trả inactive sau khi trạng thái cập nhật. | Không được cấp quyền. |
| Token còn hạn nhưng sai audience | `active:true`, `aud=api://payments`. | Audience decorator từ chối. |
| Thiếu scope | `orders:read` dùng cho POST cần `orders:write`. | 403; không side effect. |
| Đúng scope nhưng sai tenant/owner | Chủ thể không sở hữu tài nguyên. | Không trả dữ liệu. |
| Response `active` sai kiểu | `"active":"true"`. | Không xác thực thành công. |
| Credential introspection của RS sai | AS HTTP 401/403. | Fail closed, không nhầm với user token expired. |
| AS outage | HTTP 5xx/timeout/connection reset. | Không cấp quyền, phân loại lỗi hạ tầng. |
| Cache quá `exp` | Cache active bị stale. | Không dùng để cấp quyền token expired. |
| AS `Cache-Control: no-store` | Response cấm cache. | Wrapper tuân thủ policy. |
| Token DPoP-bound thiếu proof | Có `cnf.jkt` nhưng client chỉ gửi raw bearer. | Route sender-constrained từ chối. |
| Nhiều RS/tenant | Token/API khác audience. | Không chia sẻ cached principal trái policy. |
| Spring Security nâng version | Authorities/filter behavior thay đổi. | Tests vẫn bắt buộc scopes/factors và correct status. |

**Ngoài HTTP status, test không có side effect.** Một POST bị từ chối không được ghi thêm order, hoàn tiền hoặc gửi message/event nghiệp vụ trái phép. Test theo dõi số lần introspection, cache hit/miss và nội dung `WWW-Authenticate` mà không log raw token.

### Một bài test phải biết thời điểm quyết định

Token có thể còn hạn khi Client bắt đầu gửi request nhưng đã expired lúc AS/RS xác minh. Test nên điều khiển **fake clock** hoặc mốc xác minh rõ ràng, tránh dùng `sleep` rồi suy diễn không chính xác tại ranh giới `exp`.

## 21. Anti-pattern khi dùng provider

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Tưởng provider tự parse claims của chuỗi opaque token. | Không có nguồn xác minh tin cậy. | Hiểu vai trò `OpaqueTokenIntrospector`. |
| Dùng `supports=true` như bằng chứng token hợp lệ. | Bỏ qua authentication thật. | `supports` chỉ kiểm request type. |
| Tự tạo provider/manager trong mỗi Controller. | Bỏ Servlet filter và exception translation. | Dùng `SecurityFilterChain`. |
| Parse opaque token như JWT hoặc tự tin prefix. | Không kiểm trạng thái/hạn/thu hồi. | Introspection theo AS contract. |
| Khi AS lỗi thì tạo principal authenticated tạm. | Fail open. | Không cấp quyền khi thiếu bằng chứng hợp lệ. |
| Chỉ kiểm `active:true`, bỏ audience/tenant. | Token API A dùng ở API B. | Exact audience validation. |
| Kiểm scope qua substring `contains("read")`. | Có thể cấp quyền nhầm. | `SCOPE_...` exact authority match. |
| Có scope thì bỏ object-level authorization. | BOLA/IDOR, lộ dữ liệu user khác. | Tenant/ownership/ACL checks. |
| Đưa client secret của introspection vào URL. | Lộ credential RS. | Secret management + HTTPS Basic/auth riêng. |
| Log raw token, full `Authentication` hoặc introspection response. | Lộ bearer token/PII. | Redaction + audit có kiểm soát. |
| Cache active quá `exp` hoặc `no-store`. | Token hết hạn/thu hồi còn dùng được. | TTL, AS cache policy và revocation budget. |
| Tự dùng cache hết hạn khi AS timeout. | Mở đường replay token đã revoke. | Fail closed. |
| Nghĩ `cnf.jkt` tự khiến provider kiểm DPoP. | Bypass sender binding. | Proof validation tại RS/gateway. |
| Custom converter làm mất authority/factor. | Authorization/MFA sai. | Test output theo version thực. |
| Copy builder 6.5 vào Spring Security cũ hơn. | Lỗi compile. | Đối chiếu API/version. |
| Dùng Servlet provider trong WebFlux. | Sai mô hình reactive. | Dùng reactive introspector/config. |
| Chỉ test unit rồi khẳng định API an toàn. | Bỏ lỗi HTTP, proxy, cache và ownership. | Integration/end-to-end + fault injection. |

## 22. Checklist triển khai và ghi nhớ

1. **Chọn đúng stack**: Servlet dùng `OpaqueTokenAuthenticationProvider` và `OpaqueTokenIntrospector`; WebFlux dùng reactive APIs.
2. **Giữ version tương thích** qua Spring Boot BOM; builder introspector 6.5+, converter extension từ 5.8.
3. **Cấu hình `.oauth2ResourceServer(...opaqueToken(...))`** thay vì custom filter không cần thiết.
4. **Đặt introspection endpoint HTTPS**, credential riêng của RS, không hardcode secret.
5. **Nắm luồng**: Filter → AuthenticationManager → Provider → Introspector → Authentication → SecurityContext.
6. **Không coi `active:true` là đủ**: kiểm exact audience, tenant, scope, thời hạn, revocation và quyền nghiệp vụ.
7. **Hiểu mapping `scope` → `SCOPE_...`**, tránh kiểm substring.
8. **Dùng introspector decorator cho validation bắt buộc**, không đưa mọi policy vào converter.
9. **Custom converter cần giữ trust boundary và factors**, không tự tạo quyền admin hoặc bỏ metadata cần thiết.
10. **Giới hạn timeout và tải AS**, lỗi AS không tạo authenticated principal giả.
11. **Nếu có cache**, tôn trọng `no-store`, TTL hữu hạn, `exp` và SLA thu hồi.
12. **Nếu có DPoP/mTLS**, RS phải kiểm proof/chứng chỉ; provider opaque Bearer không thay thế sender-binding validation.
13. **Bảo vệ raw token và metadata** khỏi log, URL, analytics và debug dump.
14. **Test unit/provider, HTTP filters, AS integration và outage**, bao gồm audience, scope, expired/revoked và ownership.

**Ghi nhớ cốt lõi:** `OpaqueTokenAuthenticationProvider` là **authentication provider phía Spring Security Servlet Resource Server**, không phải Authorization Server và không phải JWT decoder. Nó **ủy quyền cho `OpaqueTokenIntrospector`** xác minh opaque bearer token theo trạng thái AS và chuyển kết quả thành Spring Security `Authentication`. API an toàn còn cần các luật **scope, audience, object authorization, expiration/revocation, cache, privacy, sender binding và fail-closed behavior** được thiết kế và kiểm thử có chủ đích.

### Tài liệu tiêu chuẩn và API

- [Spring Security — Opaque Token Resource Server (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security API — OpaqueTokenAuthenticationProvider](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/authentication/OpaqueTokenAuthenticationProvider.html)
- [Spring Security API — OpaqueTokenIntrospector](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html)
- [Spring Security API — OpaqueTokenAuthenticationConverter](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenAuthenticationConverter.html)
- [Spring Security — Resource Server (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/index.html)
- [Spring Security — OAuth2 Servlet Migration](https://docs.spring.io/spring-security/reference/migration/servlet/oauth2.html)
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
