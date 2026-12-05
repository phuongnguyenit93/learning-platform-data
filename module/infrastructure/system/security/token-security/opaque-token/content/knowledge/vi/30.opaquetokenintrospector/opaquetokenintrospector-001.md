# OpaqueTokenIntrospector là gì trong Spring Security?

> **Chương:** OpaqueTokenIntrospector  
> **Bài học:** OpaqueTokenIntrospector là gì  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Mục tiêu:** Hiểu giao diện **OpaqueTokenIntrospector** trong Spring Security Resource Server, vai trò trong xác minh **opaque access token** bằng **OAuth 2.0 Token Introspection (RFC 7662)**, cách sử dụng các metadata như **active, scope, audience, exp**, chuyển đổi thành **OAuth2AuthenticatedPrincipal/GrantedAuthority**, cấu hình Spring Boot và phân biệt lỗi token với sự cố Authorization Server. Sau bài học, có thể giải thích ranh giới trách nhiệm giữa Authorization Server, introspector, authentication filter, authorization policy, cache và downstream API; triển khai, mở rộng và kiểm thử mà không làm suy yếu bảo mật.

## 1. Định nghĩa ngắn gọn

**OpaqueTokenIntrospector** là một **interface của Spring Security** dùng trong OAuth 2.0 Resource Server để **kiểm tra một access token thông qua cơ chế introspection**, rồi trả về đối tượng **OAuth2AuthenticatedPrincipal** nếu quá trình xác minh thành công.

Đường dẫn lớp:

~~~java
org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector
~~~

Hợp đồng trọng tâm:

~~~java
public interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
~~~

Đây là chữ ký **rút gọn để học**, bỏ qua imports và tài liệu Javadoc; không phải bản chép đầy đủ source framework.

- **Đầu vào:** chuỗi token do Resource Server nhận từ Client.
- **Xử lý:** implementation kiểm tra token với nguồn có thẩm quyền và ánh xạ kết quả tin cậy. Implementation phổ biến gọi endpoint introspection của Authorization Server (AS).
- **Đầu ra thành công:** một **OAuth2AuthenticatedPrincipal** mang tên, attributes và authorities.
- **Đầu ra thất bại:** exception tương ứng; không được tự tạo principal có quyền nếu token invalid hoặc chưa xác minh được.

Nói đơn giản:

> OpaqueTokenIntrospector trả lời câu hỏi: “Sau khi xác minh token đang được trình, principal đáng tin và những thông tin quyền có thể sử dụng cho request này là gì?”

**Không nhầm với đối tượng tự phát hành token, database token store hay controller nhận Authorization header.**

### 1.1. Ví dụ bối cảnh

Client gọi API:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
~~~

Resource Server **orders-api** không thể tự giải mã claims theo cách JWT vì token có thể chỉ là chuỗi ngẫu nhiên. Spring Security dùng OpaqueTokenIntrospector để hỏi AS:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <RESOURCE_SERVER_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>
~~~

AS trả ví dụ:

~~~json
{
  "active": true,
  "sub": "user-42",
  "client_id": "orders-web",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

Spring tạo principal chứa subject, metadata và authority tương ứng. Chỉ sau đó policy kiểm tra scope, ownership, tenant và route để quyết định đọc order 123 có được phép không.

### 1.2. Điều không được suy ra

Không được kết luận:

- Token hợp lệ chỉ vì là một chuỗi dài hoặc có độ ngẫu nhiên cao.
- Token có quyền ở mọi API chỉ vì AS trả **active=true**.
- Spring tự xác minh mọi **audience, token class, tenant và domain rule** chỉ vì đã cấu hình opaque token.
- OpaqueTokenIntrospector tự revoke hoặc refresh token.
- Tạo **DefaultOAuth2AuthenticatedPrincipal** thủ công đồng nghĩa token đã được AS cấp.
- Introspection thất bại do timeout đồng nghĩa token của user đã hết hạn.

## 2. Tại sao Resource Server dùng opaque token cần introspector?

**Opaque access token** thường không mang định dạng mà Resource Server được phép tự giải mã hoặc kiểm tra signature. AS giữ trạng thái và metadata có thẩm quyền, như token tồn tại, còn hoạt động, hạn sử dụng và phạm vi.

Một ví dụ token minh họa:

~~~text
nqK3z9wQ4Vc1P7Yx8hD0sR5M...opaque...
~~~

Token không nhất thiết là JWT dạng ba đoạn header.payload.signature. Muốn xác minh token này, RS cần giao tiếp với AS hoặc nguồn trạng thái đáng tin được AS ủy quyền.

### 2.1. Opaque vs JWT

| Thuộc tính | Opaque access token + introspection | JWT access token + local validation |
|---|---|---|
| Hình thức token | Chuỗi không cần có claims giải mã được | JWT có header/payload/signature |
| Ai cấp trạng thái? | AS/authoritative token state | AS phát hành token đã ký |
| Cách RS xác minh phổ biến | Gọi introspection để kiểm tra trạng thái | Kiểm chữ ký, issuer, exp, aud, claims |
| Revocation sớm | Có thể phản ánh ở lần introspection mới | Cần cơ chế bổ sung nếu muốn revoke ngay |
| Network dependency | Thường cần AS hoặc verified cache | Có thể xác minh offline với keys đã tin |
| Failure mode | AS timeout/introspection unavailable | Key rotation/JWKS/config/signature errors |
| Đối tượng Spring | OpaqueTokenIntrospector | JwtDecoder/validators |

**JWT vẫn có thể được kiểm tra qua introspection** nếu kiến trúc chọn luồng này. Việc một chuỗi trông giống JWT không buộc phải dùng JwtDecoder; quan trọng là hợp đồng xác minh mà AS và RS áp dụng.

### 2.2. Vì sao không tự kiểm tra format?

Một đoạn mã sai:

~~~java
// KHÔNG DÙNG: token trông hợp lệ không chứng minh AS đã cấp.
if (token != null && token.length() > 32) {
    return buildAuthenticatedPrincipal("user-42");
}
~~~

Một chuỗi attacker tự sinh cũng có thể dài hơn 32 ký tự. Interface yêu cầu implementation phải **thực sự xác minh**, không phải đoán.

### 2.3. Khi nào token đã hết hạn?

AS có thể xác định token đã hết hạn/revoked. RS có thể cần thêm **exp** để giới hạn cache TTL và re-check thời hạn. Không lấy việc principal đã được tạo từ trước làm bằng chứng token còn active vô hạn.

## 3. Vị trí của OpaqueTokenIntrospector trong kiến trúc

~~~mermaid
flowchart LR
    C["OAuth Client"] -->|"Bearer opaque token"| G["Gateway / TLS"]
    G --> R["Spring Resource Server"]
    R --> F["Bearer token authentication filter"]
    F --> I["OpaqueTokenIntrospector"]
    I -->|"HTTPS + RS auth"| A["Authorization Server"]
    A --> T[("Token state")]
    A -->|"active, scope, aud, exp"| I
    I --> P["OAuth2AuthenticatedPrincipal"]
    P --> X["BearerTokenAuthentication"]
    X --> S["SecurityContext"]
    S --> Z["Controller + domain authz"]
    Z --> D[("Orders data")]
~~~

Đọc từ trái qua phải:

1. Client lấy access token qua một OAuth grant phù hợp.
2. Client trình token đến Resource API bằng Authorization header.
3. Spring Security xác định request đang mang Bearer credential.
4. Authentication provider gọi **OpaqueTokenIntrospector.introspect(rawToken)**.
5. Implementation liên lạc AS hoặc dùng nguồn dữ liệu/token status tin cậy.
6. Nếu thành công, principal được tạo từ metadata đã xác minh.
7. Framework tạo **BearerTokenAuthentication** và lưu trong SecurityContext.
8. HTTP authorization, method security và domain service dùng principal/authorities để quyết định quyền.

### 3.1. Introspector nằm ở bước authentication

**Authentication** trả lời token/principal có được tin hay không. **Authorization** trả lời principal này có được làm hành động cụ thể hay không.

OpaqueTokenIntrospector nằm phía authentication, nhưng có thể thực hiện **policy gates** cần thiết trước khi tạo principal, chẳng hạn buộc đúng audience. Sau đó route/service tiếp tục xét scope và object-level permissions.

### 3.2. Introspector không thay AuthorizationManager

Một token active với scope orders:read chưa chắc được xem một order của người khác. Domain authorization phải xác minh đối tượng/tenant.

### 3.3. AS và RS cần hợp đồng rõ

Cần thống nhất:

- AS nào được tin cậy?
- Introspection endpoint và phương thức xác thực RS caller?
- Metadata nào AS trả?
- AS có bảo đảm chỉ access token được coi active cho RS không?
- Audience có bắt buộc và dạng gì?
- Hạn exp được bảo đảm/chuẩn hóa thế nào?
- Scope do AS cấp có tiền tố nào khi map thành GrantedAuthority?
- Token có sender constraint DPoP/mTLS không?
- TTL cache và revocation budget là bao nhiêu?

Không thể suy đầy đủ những chính sách này chỉ từ tên interface.

## 4. Hai interface lõi và những lớp liên quan

| Thành phần | Package chính | Nhiệm vụ |
|---|---|---|
| **OpaqueTokenIntrospector** | oauth2.server.resource.introspection | Contract introspect token |
| **OAuth2AuthenticatedPrincipal** | oauth2.core | Principal name/attributes/authorities |
| **DefaultOAuth2AuthenticatedPrincipal** | oauth2.core | Implementation đóng gói principal |
| **SpringOpaqueTokenIntrospector** | oauth2.server.resource.introspection | Implementation HTTP introspection của Spring |
| **BearerTokenAuthentication** | oauth2.server.resource.authentication | Authentication object từ Bearer opaque flow |
| **BearerTokenAuthenticationFilter** | oauth2.server.resource.web.authentication | Trích xuất token và mở authentication flow |
| **BearerTokenResolver** | oauth2.server.resource.web | Trích xuất Bearer credential từ request |
| **SecurityFilterChain** | web/config | Cấu hình security cho Servlet API |
| **ReactiveOpaqueTokenIntrospector** | oauth2.server.resource.introspection | Contract introspection kiểu Reactor |
| **JwtDecoder** | oauth2.jwt | Xác minh JWT, không phải opaque introspector |

### 4.1. OpaqueTokenIntrospector chỉ có một nhiệm vụ chính

~~~java
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

public interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
~~~

Nếu implementation không xác minh được token, **không được trả principal hợp lệ giả**. Nó phải báo lỗi phù hợp.

### 4.2. OAuth2AuthenticatedPrincipal chứa gì?

~~~java
String name = principal.getName();
Map<String, Object> attributes = principal.getAttributes();
Collection<? extends GrantedAuthority> authorities = principal.getAuthorities();

Object audience = principal.getAttribute("aud");
~~~

- **getName():** tên của principal theo mapper/AS profile.
- **getAttributes():** metadata đã được ánh xạ từ nguồn tin cậy.
- **getAuthorities():** quyền Spring dùng để authorization.
- **getAttribute():** accessor một field, có thể null và type tùy mapper.

### 4.3. Authentication khác Principal

Một **BearerTokenAuthentication** bao gồm principal và thông tin Authentication của Spring. Trong Servlet Resource Server opaque flow, **Authentication#getPrincipal()** thường là **OAuth2AuthenticatedPrincipal**, không phải Jwt.

Không ép cast sang **OAuth2User**, **OidcUser** hoặc **Jwt** chỉ vì ứng dụng có dùng OAuth2.

### 4.4. Tên lớp và API có thể thay đổi theo phiên bản

Những ví dụ bên dưới sử dụng Spring Security 6.x hiện đại (đặc biệt 6.5+) và cần đối chiếu với dependency BOM của dự án. Các API cũ như **NimbusOpaqueTokenIntrospector** và cách khởi tạo có thể khác. Không trộn hướng dẫn Spring Security 5.x với 7.x một cách máy móc.

## 5. Introspection theo RFC 7662

[RFC 7662](https://www.rfc-editor.org/rfc/rfc7662) mô tả cách một protected resource có thể hỏi AS về **trạng thái và metadata** của token.

### 5.1. Request

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <INTROSPECTION_CALLER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

- **token:** chuỗi token cần kiểm tra.
- **token_type_hint:** chỉ là hint giúp AS tra cứu, **không** chứng minh loại credential.
- **Authorization:** credential của RS/introspection caller; **không** phải access token của end user.
- **HTTPS:** bảo vệ token và caller credential khỏi nghe lén trên đường truyền.

Ví dụ dùng Basic Client Authentication là một profile thường gặp; AS có thể yêu cầu hình thức xác thực introspection caller khác theo thỏa thuận.

### 5.2. Response active=true

~~~json
{
  "active": true,
  "scope": "orders:read orders:write",
  "client_id": "order-web",
  "sub": "user-42",
  "aud": ["orders-api"],
  "iss": "https://auth.example.vn",
  "exp": 1893489300,
  "iat": 1893488400
}
~~~

**active=true** có nghĩa AS xác nhận token đang active trong ngữ cảnh introspection đó. Nó **không tự cấp quyền ở mọi Resource Server**.

### 5.3. Response active=false

~~~json
{
  "active": false
}
~~~

AS có thể trả false nếu token không tồn tại, inactive, không thuộc phạm vi cho phép của introspection caller hoặc vì những lý do AS không tiết lộ. RS không nên ghi raw token để “debug” active=false.

### 5.4. Trường metadata và độ bắt buộc

| Trường | Vai trò | Lưu ý |
|---|---|---|
| **active** | Trạng thái của token | Trường trọng tâm/bắt buộc của response |
| **scope** | Phạm vi OAuth | Có thể vắng; thường chuỗi cách nhau khoảng trắng |
| **client_id** | Client được AS ghi nhận | Có thể vắng hoặc không phải user identity |
| **sub** | Subject của token | Có thể là user hoặc thực thể khác |
| **aud** | Resource/audience | Có thể vắng; RS nên có hợp đồng yêu cầu nếu cần |
| **iss** | Token issuer | Có thể vắng trong profile |
| **exp** | Hết hạn theo Unix time seconds | Có thể vắng; cần contract để cache an toàn |
| **iat/nbf** | Thời điểm phát hành/chưa có hiệu lực | Tùy profile |
| **token_type** | OAuth token usage type | Không luôn có, và không chứng minh loại credential |
| **cnf** | Sender confirmation metadata theo profile | Extension từ các tiêu chuẩn liên quan |

**Không tự xem tất cả các trường là bắt buộc của RFC 7662.** Tính bắt buộc bổ sung do hợp đồng AS/RS và policy.

### 5.5. Introspection caller cũng phải được phân quyền

Một RS có credential introspection không đồng nghĩa được xem metadata mọi token của tổ chức. AS phải **xác thực và phân quyền caller**, giới hạn audience/resource/tenant và metadata được tiết lộ. Điều này đặc biệt quan trọng khi một RS bị chiếm quyền.

### 5.6. RFC 7662 không định nghĩa Refresh Flow

Introspection chỉ hỏi trạng thái. Nó không cấp access token mới, không cấp refresh token và không đồng nghĩa với **RFC 7009 token revocation**. Tách riêng nghiệp vụ cấp/thu hồi token khỏi validation.

## 6. Bước chuyển từ introspection response thành principal

Một opaque introspector điển hình xử lý:

~~~text
AS introspection response
  -> kiểm tra active và response có thể tin
  -> chuẩn hóa fields theo Spring
  -> lấy name (thường từ sub)
  -> xây attributes Map<String, Object>
  -> ánh xạ scope thành GrantedAuthority
  -> OAuth2AuthenticatedPrincipal
~~~

### 6.1. Scope → GrantedAuthority

AS có thể trả:

~~~json
{
  "active": true,
  "scope": "orders:read orders:write",
  "sub": "user-42"
}
~~~

Spring Resource Server opaque token thường ánh xạ scope thành authorities:

~~~text
SCOPE_orders:read
SCOPE_orders:write
~~~

Với Spring Security có những thay đổi giữa phiên bản, collection authorities có thể chứa thêm authority đại diện yếu tố xác thực; không nên assert rằng **chỉ** có hai SCOPE_ entries nếu policy chỉ cần kiểm tra sự hiện diện của quyền cụ thể.

### 6.2. Name thường đến từ sub

~~~java
String name = principal.getName();
~~~

Đừng mặc định mọi name là ID user:

- Với token theo **client_credentials**, principal có thể đại diện Client/workload.
- Trong hệ nhiều AS, cùng sub string không có nghĩa cùng danh tính.
- Custom introspector có thể đặt name từ một field đã xác minh khác.

### 6.3. Claim types

Dữ liệu JSON:

~~~json
{"exp": 1893489300, "aud": ["orders-api"]}
~~~

có thể được Spring converter biểu diễn exp dưới dạng **Instant**, aud là List hoặc một type được normalize. Custom code phải validate types và xử lý null.

Sai:

~~~java
Long exp = principal.getAttribute("exp");  // có thể không phải Long
~~~

Tốt hơn:

~~~java
Object expValue = principal.getAttribute("exp");
if (expValue instanceof Instant expiration) {
    // Policy expiration với Clock thích hợp.
} else if (expValue instanceof Number unixSeconds) {
    // Chuẩn hóa Unix epoch seconds.
} else {
    // Từ chối nếu policy RS yêu cầu exp.
}
~~~

### 6.4. Principal là snapshot, không phải token state store

Sau khi AS revoke token, principal đã cache không tự thay đổi. Cần giới hạn thời gian cache và nhận biết revocation theo chính sách.

## 7. Cấu hình Spring Boot Resource Server sử dụng opaque token

Một dự án Spring Boot Servlet REST API có thể sử dụng cấu hình application.yml:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.vn/oauth2/introspect
          client-id: orders-rs
          client-secret: REPLACE_WITH_RUNTIME_SECRET
~~~

**Giá trị secret chỉ là placeholder.** Không đưa Client secret thật vào Git, docs, logs hoặc ví dụ chia sẻ. Dùng secret manager/environment/config injection được bảo vệ theo hạ tầng.

### 7.1. Dependencies Maven

~~~xml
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
~~~

Để Spring Boot BOM quản lý versions. Không chọn phiên bản ngẫu nhiên gây lệch Spring Framework/Security API.

### 7.2. Cấu hình SecurityFilterChain

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(authz -> authz
                .requestMatchers("/actuator/health").permitAll()
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults())
            );

        return http.build();
    }
}
~~~

Đây là cấu hình minh họa **authentication** cho API; production cần thêm policy theo scope, audience, domain, API method, CORS/CSRF theo bối cảnh và bảo vệ Actuator.

### 7.3. Auto-configuration

Khi có đúng dependencies và properties và không override bằng bean/DSL khác, Spring Boot có thể tự tạo introspector để Spring Security gọi endpoint AS.

Nếu ứng dụng tự đăng ký bean **OpaqueTokenIntrospector**, cần xác minh Spring dùng đúng bean đó và không bỏ qua policy decorators theo cách cấu hình thực tế.

### 7.4. Không đặt secret trong source

~~~java
// ANTI-PATTERN:
.clientSecret("production-secret-written-in-code")
~~~

Không dùng thật. Nếu dùng secret manager, phải hạn chế quyền và kiểm soát vòng đời rotate.

### 7.5. Lưu ý CSRF

Một REST API chỉ dùng Authorization Bearer header thường có đánh giá CSRF khác ứng dụng cookie-based. **Không tự copy cấu hình disable CSRF** từ một ví dụ tối giản vào ứng dụng có session/cookie; quyết định dựa trên mô hình tấn công của API.

## 8. Java DSL: chỉ định OpaqueTokenIntrospector rõ ràng

Ngoài properties, có thể tạo bean Spring.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
class IntrospectionConfiguration {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
            IntrospectionSettings settings) {

        return SpringOpaqueTokenIntrospector
            .withIntrospectionUri(settings.introspectionUri())
            .clientId(settings.clientId())
            .clientSecret(settings.clientSecret())
            .build();
    }
}
~~~

**IntrospectionSettings là abstraction ứng dụng minh họa**, cần triển khai bằng properties/secret manager. Mẫu builder này áp dụng với Spring Security versions có hỗ trợ builder; ở phiên bản cũ, hãy tham khảo API phù hợp thay vì cố ép compile.

### 8.1. Vì sao dùng SpringOpaqueTokenIntrospector?

Implementation này cung cấp nền tảng gọi introspection endpoint, xác thực caller, xử lý HTTP response và tạo principal theo Spring. Bạn không cần tự viết một HTTP client mới chỉ để POST token nếu mặc định đã đáp ứng integration.

### 8.2. Khi nào cần custom?

- Kiểm tra audience mà AS không tự enforce theo audience của RS.
- Bắt buộc metadata exp/token class/issuer theo policy.
- Ánh xạ custom roles/authorities từ verified metadata.
- Điều chỉnh network timeouts/HTTP client phù hợp version.
- Bổ sung telemetry an toàn hoặc caching giới hạn.
- Hỗ trợ hợp đồng đặc biệt với AS được kiểm chứng.

Nhưng custom implementation không được tự biến **raw input token** thành authenticated principal mà bỏ qua authoritative verification.

### 8.3. Có nên dùng NimbusOpaqueTokenIntrospector?

Một số dự án và tài liệu Spring Security cũ dùng **NimbusOpaqueTokenIntrospector**. Dòng API hiện hành cũng có **SpringOpaqueTokenIntrospector**; constructors, builders và trạng thái deprecated có thể thay đổi theo phiên bản. Không chọn class theo lời khuyên cũ nếu không đối chiếu BOM/Javadoc của dự án.

## 9. Luồng Spring Authentication cụ thể

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant F as BearerTokenAuthenticationFilter
    participant M as AuthenticationManager/Provider
    participant I as OpaqueTokenIntrospector
    participant A as AS Introspection Endpoint
    participant S as SecurityContext
    participant B as Business API

    C->>F: Authorization Bearer AT
    F->>M: BearerTokenAuthenticationToken
    M->>I: introspect(rawAT)
    I->>A: POST token + caller auth qua TLS
    A-->>I: active, scope, sub, aud, exp
    I-->>M: OAuth2AuthenticatedPrincipal
    M-->>F: BearerTokenAuthentication
    F->>S: set Authentication
    F->>B: Continue chain
    B->>S: @AuthenticationPrincipal / Authentication
    B->>B: Authorize route + object
    B-->>C: Response
~~~

### 9.1. BearerTokenAuthenticationToken là request credential

Trước khi xác minh, Spring sử dụng một Authentication request/token object chứa raw access token. Không được coi nó là principal đã xác thực.

### 9.2. BearerTokenAuthentication là kết quả

Sau khi introspector thành công, provider tạo **BearerTokenAuthentication** từ OAuth2AuthenticatedPrincipal và authorities. Đây là Authentication object được framework đặt vào SecurityContext của request.

### 9.3. SecurityContext không tự xác minh token

SecurityContext chỉ giữ trạng thái authentication của execution context. Nếu bạn tự set SecurityContext bằng principal do Client tự khai, framework có thể tin dữ liệu sai.

### 9.4. OpaqueTokenIntrospector không chạy ở mọi đoạn code đọc principal

Khi Controller nhận @AuthenticationPrincipal, Spring đọc kết quả từ SecurityContext; nó không gửi request introspection mới cho mỗi lần gọi getName() hay getAttribute().

## 10. Đọc principal ở Controller và Service

### 10.1. Controller nhận @AuthenticationPrincipal

~~~java
import java.util.Map;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class WhoAmIController {

    @GetMapping("/whoami")
    Map<String, Object> whoami(
            @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {
        return Map.of("name", principal.getName());
    }
}
~~~

Endpoint này chỉ nên dùng sau khi security chain bảo vệ request; cần cân nhắc principal.getName() có thể không phải user identity tùy grant.

### 10.2. Bảo vệ scope ở method security

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {}
~~~

Ở service:

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
class OrderQueryService {

    @PreAuthorize("hasAuthority('SCOPE_orders:read')")
    public OrderDto readOrder(
            String orderId,
            TrustedActorContext actor) {
        return authorizedOrderRepository.read(orderId, actor);
    }
}
~~~

**TrustedActorContext/authorizedOrderRepository là lớp ứng dụng minh họa**, cần triển khai ownership/tenant checks. Hãy phân biệt scope permission và domain authorization.

### 10.3. getAuthorities() khác getAttributes()

- **getAuthorities():** danh sách quyền để Spring kiểm tra.
- **getAttributes():** Map metadata được introspector ánh xạ, cần kiểm tra type/trust.
- **getName():** định danh principal theo mapping.

Không dùng attributes map của user profile do Client tự gửi làm GrantedAuthorities.

### 10.4. Tránh return toàn bộ attributes

Không triển khai endpoint debug trả nguyên principal.getAttributes() vào HTTP response: metadata có thể chứa thông tin subject, roles, tenant, exp, cnf hoặc dữ liệu nội bộ.

Chỉ trả DTO/fields được phép theo domain policy và privacy rules.

## 11. HTTP 401 và 403 liên hệ gì với introspector?

| Tình huống | Authentication hay authorization? | Kết quả thường phù hợp |
|---|---|---|
| Không gửi access token cho route protected | Authentication | HTTP 401 |
| Token unknown hoặc revoked | Authentication | 401 invalid_token |
| Token expired | Authentication | 401 invalid_token |
| Token active nhưng sai audience | Authentication/RS audience policy | Từ chối trước quyền route |
| Token có scope không đủ | Authorization | 403 insufficient_scope |
| Token đúng scope nhưng sai tenant/owner | Domain authorization | 403 hoặc deny policy |
| AS timeout, không có cache hợp lệ | Dependency unavailable | Fail closed; phản hồi hạ tầng theo mapping |
| Introspection caller credential sai | Lỗi xác thực giữa RS và AS | Không tạo principal; điều tra cấu hình/identity |
| DPoP/mTLS proof không hợp lệ | Sender verification | Từ chối theo profile tương ứng |

### 11.1. active=false khác lỗi HTTP của AS

- **HTTP 200 + active=false**: AS không xác nhận token đang active.
- **HTTP 401/403 ở introspection endpoint**: RS caller không đủ quyền.
- **HTTP 500/timeout**: AS hoặc đường kết nối không cho kết luận trạng thái mới.

Không biến timeout thành **active=true** để duy trì availability. Không tự hiểu AS 401 là end-user token expired.

### 11.2. Spring mặc định không luôn trả 503

Về mặt thiết kế, có thể chọn HTTP 503 khi xác minh token không khả dụng; **không nên khẳng định mọi exception của Spring Security tự map 503**. Cần cấu hình exception handling phù hợp và có integration test theo phiên bản.

### 11.3. Không in raw token trong log lỗi

Sai:

~~~java
log.warn("Could not introspect token {}", rawToken);
~~~

Thay bằng:

~~~text
event=token_introspection_failed
service=orders-api
reason=as_timeout
request_id=req-...
latency_ms=...
~~~

Không log Authorization, raw token, Client secret hoặc nguyên introspection body.

## 12. Những giới hạn mặc định cần nhận thức

Cấu hình introspection thành công không đồng nghĩa đã có mọi lớp bảo vệ:

| Yêu cầu | Tự được bảo đảm chỉ bằng OpaqueTokenIntrospector? |
|---|---|
| Hỏi AS về trạng thái token | Implementation HTTP đúng: thường có |
| AS Caller authentication | Cần cấu hình credential/hợp đồng |
| active=false bị từ chối | Introspector chuẩn: có |
| Scope → SCOPE_ authorities | Mapping chuẩn: thường có |
| Audience của từng RS được kiểm tra | Cần kiểm chứng policy/hợp đồng |
| Resource ownership/tenant isolation | Không; domain authorization |
| Token class chắc chắn là access token | Cần AS/RS contract |
| DPoP proof jti/htu/ath/cnf được kiểm tra | Không phải hệ quả của Bearer opaque mặc định |
| mTLS token–certificate binding | Cần profile validation |
| Token revocation tức thời qua cache | Không; cache TTL/invalidation policy |
| Retry, timeouts, circuit breaker an toàn | Cần cấu hình theo môi trường |
| Secrets trong logs được redacted | Cần observability controls |
| AS outage được xử lý fail closed | Không tạo principal; HTTP mapping riêng |
| Quản lý refresh token của Client | Không; chức năng khác |

**Tách rõ “token đã được xác minh bởi nguồn có thẩm quyền” và “request được phép tác động dữ liệu này”.** Cả hai đều cần thiết.

## 13. Custom OpaqueTokenIntrospector: nguyên tắc decorator

Khi Resource Server cần policy bổ sung, hướng an toàn là **bọc một introspector đã được cấu hình để kiểm tra AS thật** bằng lớp decorator. Decorator nhận principal đã xác minh, kiểm tra thêm audience/metadata, rồi trả về principal hoặc từ chối.

~~~text
Raw access token
    |
    v
Trusted SpringOpaqueTokenIntrospector
    |   gọi AS, xác minh active, ánh xạ principal
    v
OrdersPolicyIntrospector
    |   kiểm tra audience, exp, metadata bắt buộc
    v
OAuth2AuthenticatedPrincipal
    |   method/security/domain policy
    v
Resource access
~~~

### 13.1. Đừng thay delegate bằng giả lập

Một anti-pattern:

~~~java
@Bean
OpaqueTokenIntrospector unsafeIntrospector() {
    return token -> new DefaultOAuth2AuthenticatedPrincipal(
        "anyone",
        Map.of("sub", "anyone"),
        List.of(new SimpleGrantedAuthority("SCOPE_orders:read"))
    );
}
~~~

Nếu bean này được dùng trong production, **bất kỳ chuỗi token nào** cũng thành principal đã xác thực với quyền đọc. Chỉ dùng fake introspector trong unit tests được cô lập.

### 13.2. Decorator nên làm gì?

- Gọi delegate đã được cấu hình với AS tin cậy.
- Không nuốt exception khi delegate báo invalid/unavailable.
- Kiểm tra **aud** thuộc RS nếu AS contract yêu cầu.
- Kiểm tra **exp** và kiểu metadata nếu policy cần.
- Ánh xạ authorities từ claims đã được xác minh.
- Không tự nâng quyền từ HTTP headers, request body, query.
- Không ghi raw access token vào log.
- Không tạo cache entry nếu token/policy invalid.

### 13.3. Những gì decorator thường không làm

- Không xin refresh token.
- Không phát hành access token thay AS.
- Không thay AS token status.
- Không bảo đảm DPoP chỉ bằng cách thấy cnf.jkt.
- Không quyết định mọi row-level permissions cho domain.

## 14. Ví dụ Java: decorator kiểm tra aud và exp

Mẫu sau giả định Spring Security hiện đại, Java 17+, AS trả **aud** và **exp**, và một delegate đã kiểm tra token. Để test deterministically, inject **Clock**.

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.Collection;
import java.util.Map;
import java.util.Objects;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AudienceAndExpiryIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final Clock clock;
    private final String requiredAudience;

    public AudienceAndExpiryIntrospector(
            OpaqueTokenIntrospector delegate,
            Clock clock,
            String requiredAudience) {
        this.delegate = Objects.requireNonNull(delegate);
        this.clock = Objects.requireNonNull(clock);
        this.requiredAudience = Objects.requireNonNull(requiredAudience);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // Quan trọng: delegate phải xác minh token qua AS/nguồn tin cậy.
        OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);

        Map<String, Object> attrs = principal.getAttributes();

        if (!matchesAudience(attrs.get("aud"), requiredAudience)) {
            throw new BadOpaqueTokenException("Token audience is not allowed");
        }

        Instant expiration = parseExpiration(attrs.get("exp"));
        if (expiration == null ||
                !Instant.now(clock).isBefore(expiration)) {
            throw new BadOpaqueTokenException(
                "Token missing or expired according to RS policy"
            );
        }

        // Trả principal của delegate; không tự cấp thêm quyền.
        return principal;
    }

    private static boolean matchesAudience(
            Object rawAudience,
            String required) {
        if (rawAudience instanceof String audience) {
            return required.equals(audience);
        }
        if (rawAudience instanceof Collection<?> audiences) {
            return audiences.stream()
                    .anyMatch(item -> required.equals(item));
        }
        return false;
    }

    private static Instant parseExpiration(Object rawExp) {
        if (rawExp instanceof Instant instant) {
            return instant;
        }
        if (rawExp instanceof Number numeric) {
            return Instant.ofEpochSecond(numeric.longValue());
        }
        return null;
    }
}
~~~

### 14.1. Contract của mã mẫu

Đây là **policy mẫu**, không phải quy tắc RFC 7662 bắt buộc tất cả introspection responses phải có aud/exp. Nếu AS không trả hai trường đó, bạn cần **thỏa thuận AS–RS contract** hoặc thiết kế validation khác phù hợp. Trong ví dụ này, thiếu trường sẽ bị từ chối.

### 14.2. Tại sao inject Clock?

Một test có thể cố định thời gian:

~~~text
exp > now   -> token chưa hết hạn.
exp = now   -> token hết hạn.
exp < now   -> token hết hạn.
~~~

Dùng Instant.now() nằm sâu trong class khiến test biên exp khó ổn định và phụ thuộc thời gian chạy.

### 14.3. Đừng chuyển AS timeout thành BadOpaqueTokenException

Decorator ở trên **không** bắt lỗi của delegate. Nhờ vậy, lỗi kết nối/AS unavailable không bị cố tình đánh đồng với token invalid. HTTP status mapping cho outage là trách nhiệm của layer xử lý lỗi được cấu hình riêng.

### 14.4. Cẩn thận với exp bị tràn/kiểu sai

Mã ngắn sử dụng Instant.ofEpochSecond với Number và không xử lý mọi dữ liệu xấu; production nên:

- Giới hạn dữ liệu số hợp lệ theo range.
- Kiểm soát epoch seconds vs milliseconds.
- Từ chối NaN/Infinity hoặc floating types nếu không phù hợp.
- Không chấp nhận chuỗi tùy ý bằng toString().
- Kiểm tra skew/leeway theo policy rõ.

Một ứng dụng không nên cấp thêm 24 giờ cho exp thiếu hoặc không parse được.

### 14.5. Thêm token class check ở đâu?

Nếu AS cung cấp extension đã chuẩn hóa thể hiện **credential class** (ví dụ token_use=access), decorator có thể yêu cầu nó bằng policy riêng. Nhưng **token_use không phải trường chuẩn bắt buộc trong RFC 7662** và không có ý nghĩa nếu Client tự gửi. Tốt nhất AS bảo đảm introspection caller của resource chỉ nhận access token hợp lệ cho đúng resource.

## 15. Đăng ký decorator thành bean Spring

Ví dụ một bean với AS endpoint và credential do configuration/secret manager cung cấp:

~~~java
import java.time.Clock;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
class OpaqueTokenConfiguration {

    @Bean
    Clock securityClock() {
        return Clock.systemUTC();
    }

    @Bean
    OpaqueTokenIntrospector audienceAwareIntrospector(
            IntrospectionSettings settings,
            Clock securityClock) {

        OpaqueTokenIntrospector delegate =
            SpringOpaqueTokenIntrospector
                .withIntrospectionUri(settings.introspectionUri())
                .clientId(settings.clientId())
                .clientSecret(settings.clientSecret())
                .build();

        return new AudienceAndExpiryIntrospector(
            delegate,
            securityClock,
            "orders-api"
        );
    }
}
~~~

### 15.1. IntrospectionSettings là lớp ứng dụng

Đây là một interface/record do dự án tự định nghĩa, không phải class Spring Security có sẵn:

~~~java
// Ví dụ record dự án:
record IntrospectionSettings(
    String introspectionUri,
    String clientId,
    String clientSecret
) {}
~~~

Khi xây thật cần ánh xạ từ configuration, secret manager và xử lý rotation. Đừng chép record vào production mà không có binding và validation.

### 15.2. Chỉ có một đường validation đáng tin

Nếu dự án khai báo nhiều OpaqueTokenIntrospector beans, cần kiểm tra Spring Security chọn đúng bean hay explicit DSL. Một bean mới vô tình thay bean decorator có thể làm mất audience check.

### 15.3. An toàn khi thay đổi configuration

Thay đổi AS endpoint, client ID hoặc scope của introspection caller cần security review. Không cho Client chọn URI introspection bằng request query/header, vì sẽ dẫn đến SSRF hoặc tin AS giả mạo.

### 15.4. Không ghi secret ra logs lúc startup

Không log toàn bộ environment/settings object nếu chứa clientSecret. Redact ở diagnostics và giới hạn quyền đọc configuration.

## 16. Custom authority mapping

Khi AS trả scope:

~~~json
{
  "active": true,
  "scope": "orders:read orders:write"
}
~~~

Spring thường ánh xạ thành:

~~~text
SCOPE_orders:read
SCOPE_orders:write
~~~

Một yêu cầu nâng cao có thể là thêm **ROLE_ORDER_SUPPORT** khi có policy nội bộ đáng tin, nhưng đây là logic ứng dụng, không phải mặc định của RFC.

### 16.1. Chỉ thêm quyền từ nguồn có thẩm quyền

~~~java
@Override
public OAuth2AuthenticatedPrincipal introspect(String token) {
    OAuth2AuthenticatedPrincipal verified = delegate.introspect(token);

    Collection<GrantedAuthority> authorities =
        new ArrayList<>(verified.getAuthorities());

    if (trustedRolePolicy.grantsOrderSupport(verified)) {
        authorities.add(
            new SimpleGrantedAuthority("ROLE_ORDER_SUPPORT")
        );
    }

    return new DefaultOAuth2AuthenticatedPrincipal(
        verified.getName(),
        verified.getAttributes(),
        authorities
    );
}
~~~

Đây là **đoạn minh họa của một decorator khác**, không phải toàn bộ class Java tự chạy. Tham chiếu trustedRolePolicy phải là hệ thống policy được bảo vệ và không cho Client tự ghi role.

### 16.2. Role khác scope

- **SCOPE_orders:read**: authority tương ứng scope OAuth đã cấp.
- **ROLE_ORDER_SUPPORT**: quyền ứng dụng tự định nghĩa.
- **Order ownership**: điều kiện dữ liệu/tenant trong business service.

Đừng tự đồng nhất SCOPE_orders:read với ROLE_ADMIN.

### 16.3. Đừng tin role từ HTTP header

~~~http
X-Role: ROLE_ADMIN
~~~

Header này do Client có thể tự gửi. Nó không là bằng chứng đủ để tạo GrantedAuthority.

### 16.4. Những claim bổ sung cần được tin cậy

Với các trường custom như roles, tenant_id, organization_id:

- AS có phát hành/kiểm tra trường này không?
- Caller nào được phép thấy trường?
- Có match audience của RS không?
- Dữ liệu có thể bị thay đổi bởi Client không?
- Khi role thay đổi có cần kiểm tra lại ngay không?
- Map claims thành authorities có đúng naming convention không?

## 17. SecurityFilterChain và kiểm tra authorities theo route

Authentication bằng opaque token mới là **điều kiện đầu tiên**. Cần phân quyền cho từng route hoặc method.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Bean
SecurityFilterChain ordersApi(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(authz -> authz
            .requestMatchers(org.springframework.http.HttpMethod.GET,
                    "/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .requestMatchers(org.springframework.http.HttpMethod.POST,
                    "/orders/**")
                .hasAuthority("SCOPE_orders:write")
            .anyRequest().authenticated()
        )
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(Customizer.withDefaults())
        );
    return http.build();
}
~~~

Đây là ví dụ minh họa trong class cấu hình đã có imports khác phù hợp; production cần xử lý PUT/PATCH/DELETE, admin routes và domain policy.

### 17.1. hasAuthority khác hasRole

Để kiểm tra OAuth scope Spring ánh xạ:

~~~java
.hasAuthority("SCOPE_orders:read")
~~~

Không tự thay bằng hasRole("orders:read"), vì hasRole có quy ước ROLE_ trong nhiều configuration.

### 17.2. Route có scope nhưng không có ownership

Một user có orders:read không mặc nhiên được đọc order của user khác. Domain service vẫn cần check:

~~~text
token active
AND audience includes orders-api
AND authorities include SCOPE_orders:read
AND subject/tenant permitted for target order
~~~

Nếu không, có nguy cơ BOLA/IDOR dù introspector hoạt động đúng.

### 17.3. Method security

~~~java
@Configuration
@EnableMethodSecurity
class MethodSecurityConfig {}

@Service
class OrdersService {

    @PreAuthorize("hasAuthority('SCOPE_orders:read')")
    public OrderDto readOrder(String orderId, TrustedActor actor) {
        return repository.readAuthorized(orderId, actor);
    }
}
~~~

Các lớp TrustedActor và repository minh họa logic domain, không phải Spring built-in.

### 17.4. Nếu chỉ có authenticated()

~~~java
.anyRequest().authenticated()
~~~

Cấu hình này bảo đảm request có Authentication đã được chấp nhận, **không tự bảo đảm** scope viết cho POST hoặc tenant owner. Cần thêm rules.

## 18. Audience: AS active không nhất thiết đủ cho mọi RS

Giả sử AS phát token:

~~~json
{
  "active": true,
  "aud": ["payments-api"],
  "scope": "payments:read"
}
~~~

Nếu **orders-api** gọi introspection và AS trả active=true mà RS chỉ kiểm active, token có thể bị dùng sai resource.

### 18.1. Audience restriction

RS phải bảo đảm token có audience phù hợp:

~~~text
required_audience = "orders-api"

if audience does not include required_audience:
    deny
~~~

Hợp đồng có thể là AS không trả active=true cho caller không thuộc token aud, hoặc RS kiểm aud được trả. Nên có **điều kiện rõ ràng và test**.

### 18.2. Resource indicators

[RFC 8707](https://www.rfc-editor.org/rfc/rfc8707) hỗ trợ Client chỉ định resource trong request cấp token khi AS áp dụng. Đây là một cách giảm token multi-audience quá rộng.

### 18.3. Nhiều audience

~~~json
{"aud": ["orders-api", "payments-api"]}
~~~

Token có thể được trình tới cả hai nếu scopes/policy cho phép. Nếu token lộ ở orders-api, phạm vi replay tiềm năng lớn hơn token chỉ có orders-api.

### 18.4. Không lấy aud từ Client header

~~~text
X-Token-Audience: orders-api
~~~

Một field tùy ý từ HTTP request không sửa audience thực của token. Validation phải dựa trên metadata đã xác minh và AS contract.

## 19. Expiration, not-before và active state

Introspection response có thể có:

~~~json
{
  "active": true,
  "exp": 1893489300,
  "iat": 1893488400,
  "nbf": 1893488400
}
~~~

### 19.1. Expiration

Token không hợp lệ từ thời điểm **now >= exp** theo chính sách thời gian; phải cân nhắc clock skew có quy tắc. Với opaque token, AS có thể đã kiểm exp khi quyết định active, nhưng RS/caching cần hợp đồng đủ chính xác.

### 19.2. Not-before

Nếu nbf được cung cấp và policy RS áp dụng, thời điểm trước nbf không được chấp nhận. AS active được kỳ vọng phản ánh trạng thái theo policy nhưng không bỏ qua contract kiểm tra thêm khi cần.

### 19.3. Revocation sớm

Token có exp xa trong tương lai vẫn có thể bị revoke ngay:

~~~text
t0: AS phát token có exp=t0+15min
t1: user logout / admin revoke token
t2: AS introspection trả active=false
~~~

Nếu RS positive-cache active=true từ t0, nó có thể tiếp tục chấp nhận trong giới hạn TTL. Đó là **revocation lag** cần đo và chấp nhận theo threat model.

### 19.4. Không tự suy TTL từ token length

Opaque token không nói thời hạn qua length hay prefix. Không đưa một giá trị exp giả chỉ để cache hoạt động.

## 20. Introspection cache: hiệu năng và rủi ro

Mỗi request opaque có thể cần kết nối mạng tới AS. Ở tải cao, các request introspection tăng latency, tài nguyên, và AS trở thành dependency của Resource API.

Cache có ích, nhưng phải giới hạn **scope của kết quả đã xác minh** và thời gian stale.

### 20.1. Positive cache

~~~text
First request:
  token -> AS -> active=true -> principal P1 -> cache

Next request within TTL:
  token -> verified cache P1 -> authorization

AS revokes token before TTL ends:
  cache P1 có thể stale cho tới TTL expiry/invalidation.
~~~

### 20.2. TTL có giới hạn

~~~text
remaining_seconds = token_expiry - now

positive_ttl = max(
    0,
    min(
        max_policy_ttl_seconds,
        remaining_seconds - safety_margin_seconds
    )
)
~~~

Không positive-cache vượt exp. Cần tính cả revocation-lag budget, policy updates và độ tin cậy của AS metadata.

### 20.3. Cache key không chứa raw token

Sai:

~~~text
redis-key: Bearer nqK3z9wQ4Vc1P7Yx8hD0sR...
~~~

Có thể dùng:

~~~text
HMAC-SHA256(cache_secret, raw_access_token)
 + trusted_issuer_id
 + resource_audience
 + policy_version
 + tenant_context_if_relevant
~~~

Ghép các thành phần bằng encoding không nhập nhằng. Key có namespace đủ để không áp response cho sai issuer/audience/tenant.

### 20.4. Cache entry được tạo sau policy

Không cache positive khi:

- AS trả active=false.
- Token class không phù hợp.
- Audience không dành cho RS.
- Exp hoặc metadata required không hợp lệ.
- Introspection request thất bại do AS outage/TLS error.
- Confirmation binding không thể được đáp ứng theo profile.

### 20.5. Cache claims không thay domain authorization

Dù cache trả principal có SCOPE_orders:read, RS vẫn phải kiểm tra ownership/tenant ở request hiện tại. Không cache quyết định authorization object-level vô hạn.

### 20.6. Không dùng cache để fail open

Khi AS mất kết nối:

- Có verified cached entry vẫn còn TTL theo policy: có thể dùng nếu threat model cho phép.
- Không có entry hợp lệ: fail closed, không tạo principal mới.
- Cache expired: không gia hạn chỉ vì AS đang lỗi.
- HTTP status hạ tầng cần xử lý riêng, không khẳng định AS đã trả inactive.

### 20.7. Thundering herd

Khi nhiều request cùng token đến một lúc, single-flight/collapsing requests có thể giảm load AS. Rate limit các token không tồn tại để chống attacker tạo nhiều cache misses và DoS AS.

## 21. Failure handling: invalid token vs AS unavailable

Một production introspector có hai nhóm thất bại lớn.

### 21.1. Credential invalid

~~~text
unknown token
expired token
revoked token
wrong token class
wrong audience according to RS policy
required metadata missing/invalid
~~~

Những trạng thái này không được tạo trusted principal.

### 21.2. Hạ tầng không khả dụng

~~~text
AS HTTP timeout
AS 5xx
TLS trust error
DNS/network failure
RS introspection credential rejected
rate limiting at AS
~~~

Đây là những sự cố không cho xác nhận token mới. Hệ thống **không được tự tạo principal có quyền**, nhưng nên giữ error classification chính xác để incident response không hiểu sai thành user token expired.

### 21.3. Hai loại exception thường gặp

- **BadOpaqueTokenException:** thường biểu diễn token không hợp lệ theo policy.
- **OAuth2IntrospectionException / OAuth2AuthenticationException** và exceptions ở HTTP layer tùy Spring version: có thể biểu diễn thất bại introspection hoặc authentication.

Không giả định mọi exception từ framework có đúng một loại across versions. Cần test với phiên bản dependency đang dùng.

### 21.4. Đừng catch-all rồi trả principal

Anti-pattern:

~~~java
try {
    return delegate.introspect(token);
}
catch (Exception ex) {
    return new DefaultOAuth2AuthenticatedPrincipal(
        "fallback-user",
        Map.of("sub", "fallback-user"),
        List.of(new SimpleGrantedAuthority("SCOPE_orders:read"))
    );
}
~~~

Lỗi này làm bất kỳ token không xác minh được đều có quyền — nghiêm trọng hơn outage.

### 21.5. Không tự chuyển mọi lỗi thành 401

Một AS outage không phải bằng chứng token invalid. Spring filter/error handlers mặc định có behavior tùy đường exception; nếu sản phẩm yêu cầu 503 cho validation unavailable, cần cấu hình đúng và integration test. Dù status là gì, **không được mở quyền khi chưa verify**.

## 22. Introspection caller authentication và secrets

Resource Server phải xác thực với AS introspection endpoint theo chính sách AS.

### 22.1. Hai credential khác nhau

~~~text
Bearer AT:
  Credential Client trình tới Resource Server.

RS introspection credential:
  Credential Resource Server trình tới Authorization Server.
~~~

Không gửi access token user làm credential xác thực RS caller nếu AS không quy định profile như vậy. Không dùng RS secret để gọi Resource API như end-user AT.

### 22.2. Least privilege

Một RS chỉ phục vụ orders-api nên có introspection identity riêng và chỉ được hỏi metadata token phù hợp, không cần quyền phát hành token hoặc quản trị AS.

### 22.3. TLS

Introspection phải dùng HTTPS và kiểm tra endpoint trust. Không tắt certificate verification để “sửa lỗi” handshake. Không cho Client chọn introspection URI qua header/query.

### 22.4. Credential rotation

Khi RS secret được rotate:

- AS phải vô hiệu hóa credential cũ theo lịch/incident.
- RS lấy credential mới qua secret/config pipeline.
- Test đã có quyền introspection đúng.
- Không log secret mới vào startup logs.
- Phát hiện introspection từ identity cũ bị từ chối.

### 22.5. Compromised RS

Nếu RS bị chiếm, attacker có thể lấy token đang đi qua và credential introspection trong process. AS cần authorization của caller và telemetry độc lập; principal mapping không thể biến một RS bị kiểm soát thành trust boundary an toàn.

## 23. Sender-constrained opaque token: DPoP và mTLS

**OpaqueTokenIntrospector không tự làm đầy đủ kiểm tra proof-of-possession** chỉ vì introspection response có metadata **cnf**.

### 23.1. DPoP

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: DPoP <OPAQUE_DPOP_BOUND_AT>
DPoP: <SIGNED_DPOP_PROOF_JWT>
~~~

Nếu AS trả confirmation:

~~~json
{
  "active": true,
  "aud": ["orders-api"],
  "cnf": {
    "jkt": "<JWK_THUMBPRINT>"
  }
}
~~~

RS phải xác minh thêm:

- DPoP proof signature, protected header, JWK và thuật toán hợp lệ.
- htm và htu trùng method/external URI đáng tin.
- ath khớp access token được trình.
- Thumbprint proof JWK khớp cnf.jkt do AS xác nhận.
- iat, jti, nonce/replay policy đúng.
- Scope, audience và domain authorization.

**Không coi cấu hình .opaqueToken(Customizer.withDefaults()) cho Bearer token là đã hỗ trợ đầy đủ DPoP scheme**. Cần request parsing và proof validator theo RFC 9449 được tích hợp đúng.

### 23.2. mTLS-bound access token

AS có thể trả:

~~~json
{
  "active": true,
  "cnf": {
    "x5t#S256": "<CERTIFICATE_THUMBPRINT>"
  }
}
~~~

RS cần đối chiếu certificate của Client trên kết nối tin cậy với thumbprint. Đọc cnf.x5t#S256 trong principal **chưa đủ chứng minh TLS Client certificate hợp lệ**.

### 23.3. Không hạ cấp về Bearer

Nếu AS phát token có sender binding mà Client không cung cấp proof/certificate hợp lệ, RS phải từ chối. Không bỏ qua binding chỉ vì AS nói active=true.

### 23.4. Cache và sender proof

Cache introspection metadata có thể giảm số lần gọi AS, nhưng proof DPoP mới vẫn phải được xác minh mỗi request; replay cache jti là state khác với introspection cache.

## 24. Servlet và Reactive/WebFlux: không dùng sai introspector

**OpaqueTokenIntrospector** là interface đồng bộ của Spring Security Servlet-style Resource Server.

Nếu ứng dụng dùng WebFlux/Reactor, dùng interface tương ứng:

~~~java
public interface ReactiveOpaqueTokenIntrospector {
    Mono<OAuth2AuthenticatedPrincipal> introspect(String token);
}
~~~

Chữ ký rút gọn, cần imports Reactor/Spring.

### 24.1. So sánh

| Vấn đề | Servlet / MVC | Reactive / WebFlux |
|---|---|---|
| Introspector | OpaqueTokenIntrospector | ReactiveOpaqueTokenIntrospector |
| Trả về | OAuth2AuthenticatedPrincipal | Mono<OAuth2AuthenticatedPrincipal> |
| Security chain | SecurityFilterChain | SecurityWebFilterChain |
| HTTP security | HttpSecurity | ServerHttpSecurity |
| Context | SecurityContextHolder | Reactor/ReactiveSecurityContextHolder |
| Token authz test | MockMvc opaqueToken() | WebTestClient mockOpaqueToken() |

### 24.2. Không gọi block() tùy tiện

Một implementation WebFlux dùng blocking HTTP client hoặc gọi .block() trên event loop có thể làm nghẽn tài nguyên và giảm throughput. Chọn reactive implementation và kiểm thử timeout/cancellation phù hợp.

### 24.3. Principal semantics tương tự

Trong WebFlux, dữ liệu principal vẫn gồm name, attributes và authorities; khác ở **cách xác minh và propagate security context**, không phải tự động có thêm quyền.

### 24.4. Không trộn SecurityContextHolder với Reactor Context

Thread-local context ở Servlet không tự truyền an toàn qua mọi reactive pipeline. Dùng các API reactive và test context propagation đúng.

## 25. Test ở Controller: MockMvc opaqueToken()

Spring Security Test cung cấp **SecurityMockMvcRequestPostProcessors.opaqueToken()**, dùng để thử controller/authorization mà **không cần gọi AS thật**.

### 25.1. Dependency

~~~xml
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
~~~

Cấu hình MockMvc cần tích hợp Spring Security filters và dependencies phù hợp.

### 25.2. Test principal injection

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

// Bên trong test class đã có MockMvc mvc.
@Test
void acceptsMockOpaquePrincipal() throws Exception {
    mvc.perform(get("/whoami")
            .with(opaqueToken()
                .attributes(attrs -> attrs.put("sub", "user-42"))))
       .andExpect(status().isOk());
}
~~~

Đoạn này giả sử route /whoami được bảo vệ phù hợp và controller đọc principal. Nó kiểm tra **SecurityContext handling/controller**, không xác nhận HTTP introspection.

### 25.3. Test scope

~~~java
@Test
void readsOrdersWithReadScope() throws Exception {
    mvc.perform(get("/orders/123")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read")
        )))
        .andExpect(status().isOk());
}
~~~

Để test đạt 200, setup dữ liệu/ownership mock tương ứng. Nếu domain policy từ chối, HTTP response có thể là 403; không bỏ domain guard chỉ để unit test xanh.

### 25.4. Test thiếu scope

~~~java
@Test
void deniesOrdersWithoutReadScope() throws Exception {
    mvc.perform(get("/orders/123")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_profile:read")
        )))
        .andExpect(status().isForbidden());
}
~~~

Nếu chỉ dùng authenticated() trong config, test có thể không bị từ chối, làm lộ lỗ hổng **thiếu scope authorization**.

### 25.5. Test custom principal

~~~java
Map<String, Object> attrs =
    Map.of("sub", "user-42", "tenant_id", "tenant-a");

OAuth2AuthenticatedPrincipal principal =
    new DefaultOAuth2AuthenticatedPrincipal(
        "user-42",
        attrs,
        List.of(new SimpleGrantedAuthority("SCOPE_orders:read"))
    );

mvc.perform(get("/orders/123")
    .with(opaqueToken().principal(principal)));
~~~

Đây là cách test logic đọc attributes/name từ principal. **Không dùng fake principal này làm implementation production của OpaqueTokenIntrospector.**

### 25.6. Giới hạn quan trọng

OpaqueToken() test helper **không**:

- Kết nối AS.
- Xác minh token có thật.
- Test introspection credential.
- Kiểm tra active=false.
- Kiểm exp/aud do AS trả.
- Phát hiện TLS misconfiguration.
- Kiểm revocation propagation.

Cần thêm unit/integration tests riêng.

## 26. Unit tests cho decorator aud/exp

Với lớp AudienceAndExpiryIntrospector ở mục 14, có thể dùng fixed Clock và một stub delegate trong **test-only code**.

### 26.1. Chuẩn bị fixed Clock

~~~java
Clock fixedClock = Clock.fixed(
    Instant.parse("2030-01-01T00:00:00Z"),
    ZoneOffset.UTC
);
~~~

Dùng thời gian cố định giúp test không phụ thuộc ngày chạy.

### 26.2. Trường hợp aud hợp lệ

~~~java
@Test
void acceptsExpectedAudience() {
    Clock fixed = Clock.fixed(
        Instant.parse("2030-01-01T00:00:00Z"),
        ZoneOffset.UTC
    );

    OpaqueTokenIntrospector delegate = rawToken ->
        new DefaultOAuth2AuthenticatedPrincipal(
            "user-42",
            Map.of(
                "sub", "user-42",
                "aud", List.of("orders-api"),
                "exp", Instant.parse("2030-01-01T00:05:00Z")
            ),
            List.of(new SimpleGrantedAuthority("SCOPE_orders:read"))
        );

    var introspector =
        new AudienceAndExpiryIntrospector(delegate, fixed, "orders-api");

    assertEquals("user-42", introspector.introspect("TEST_TOKEN").getName());
}
~~~

Test này không chứng minh delegate có kết nối AS. Nó **chỉ kiểm decorator khi delegate đã trả principal**.

### 26.3. Trường hợp aud sai

~~~java
@Test
void rejectsWrongAudience() {
    Clock fixed = Clock.fixed(
        Instant.parse("2030-01-01T00:00:00Z"),
        ZoneOffset.UTC
    );

    OpaqueTokenIntrospector delegate = rawToken ->
        new DefaultOAuth2AuthenticatedPrincipal(
            "user-42",
            Map.of(
                "aud", List.of("payments-api"),
                "exp", Instant.parse("2030-01-01T00:05:00Z")
            ),
            List.of()
        );

    var introspector =
        new AudienceAndExpiryIntrospector(delegate, fixed, "orders-api");

    assertThrows(BadOpaqueTokenException.class,
        () -> introspector.introspect("TEST_ONLY_OPAQUE_TOKEN"));
}
~~~

### 26.4. exp bằng thời gian hiện tại

~~~java
@Test
void rejectsAtExpirationBoundary() {
    Clock fixed = Clock.fixed(
        Instant.parse("2030-01-01T00:00:00Z"),
        ZoneOffset.UTC
    );

    OpaqueTokenIntrospector delegate = rawToken ->
        new DefaultOAuth2AuthenticatedPrincipal(
            "user-42",
            Map.of(
                "aud", "orders-api",
                "exp", Instant.parse("2030-01-01T00:00:00Z")
            ),
            List.of()
        );

    assertThrows(BadOpaqueTokenException.class,
        () -> new AudienceAndExpiryIntrospector(
                delegate, fixed, "orders-api"
            ).introspect("TEST_ONLY_OPAQUE_TOKEN"));
}
~~~

Các ví dụ cần imports JUnit, ZoneOffset, Clock, Map, List và các Spring types tương ứng; chúng có thể được đặt trong class test phù hợp.

### 26.5. Test delegate failure

~~~java
@Test
void propagatesDelegateRejection() {
    OpaqueTokenIntrospector delegate = token -> {
        throw new BadOpaqueTokenException("invalid token");
    };

    var introspector = new AudienceAndExpiryIntrospector(
        delegate, Clock.systemUTC(), "orders-api"
    );

    assertThrows(BadOpaqueTokenException.class,
        () -> introspector.introspect("TEST_BAD_TOKEN"));
}
~~~

Không được biến lỗi upstream thành principal fallback.

### 26.6. Test schema xấu

Cần thêm test:

~~~text
aud=null                      -> reject
aud=123                       -> reject
aud=["payments-api"]          -> reject
aud=["orders-api", "other"]    -> allow if policy accepts
exp=null                      -> reject
exp="not-a-date"              -> reject
exp=now                       -> reject
exp=Instant in future         -> allow if other checks pass
scope malformed               -> reject or map only under explicit AS contract
~~~

## 27. Integration tests: xác minh AS thật hoặc HTTP mock có kiểm soát

Một bài kiểm thử chỉ mock OpaqueTokenIntrospector không phát hiện lỗi config giữa Spring Security và AS. Cần kiểm tra đường HTTP introspection.

### 27.1. Tập trường hợp bắt buộc

1. Token do AS test cấp, còn active, đúng aud/scope.
2. Token không tồn tại.
3. Token hết hạn.
4. Token bị revoke.
5. Token thuộc resource khác.
6. Token thiếu metadata mà RS bắt buộc.
7. AS trả active=false.
8. AS trả 401/403 do RS caller credential không đúng.
9. AS trả 500, 429 hoặc timeout.
10. TLS certificate lỗi.
11. Response schema bất thường.
12. Cache hit/expiry và revocation lag.
13. Sender-constrained token thiếu proof.
14. Không log raw token/RS secret ở lỗi 4xx/5xx.

### 27.2. AS HTTP stub

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

**Mốc exp này chỉ minh họa.** Khi viết integration test chạy nhiều năm, tạo exp từ fake Clock/test time, tránh hardcode mốc đã trở thành quá khứ.

### 27.3. Test metadata contract

AS có thể không trả aud/exp theo RFC 7662 nếu contract chưa thỏa thuận. Nếu policy của RS yêu cầu, hãy test **missing fields fail closed**.

### 27.4. Test AS outage

Giả lập AS timeout và xác nhận:

- Không có trusted cache: request bị từ chối/không xử lý nghiệp vụ.
- Response/error code phân loại hạ tầng theo mapping thiết kế.
- Không tạo principal giả.
- Metrics ghi failure reason mà không chứa raw token.

### 27.5. Test revoke + cache

~~~mermaid
sequenceDiagram
    autonumber
    participant T as Test Client
    participant R as Resource Server
    participant C as Verified Cache
    participant A as Authorization Server

    T->>R: Call with active opaque AT
    R->>A: Introspect
    A-->>R: active=true; exp
    R->>C: Store bounded verified metadata
    A->>A: Revoke token
    T->>R: Call again
    R->>C: Read cached value if still valid by policy
    Note over R,C: Revocation lag may remain until TTL end
    T->>R: Call after cache TTL/invalidation
    R->>A: Introspect again
    A-->>R: active=false
    R-->>T: Reject
~~~

Đo **revocation-lag budget** thay vì tuyên bố token revoke ngay tức thì ở mọi RS cache.

## 28. Tình huống thực tế: orders-api

### 28.1. Bối cảnh

~~~text
Authorization Server:
  https://auth.example.vn

Resource Server:
  orders-api (Spring Security)

Opaque access token:
  Authorization: Bearer <AT>

Introspection caller:
  orders-rs with narrowly scoped credential

Required:
  aud includes orders-api
  token class is access token
  exp in future
  scope orders:read or orders:write depending on operation
~~~

### 28.2. Flow thành công

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
~~~

AS:

~~~json
{
  "active": true,
  "client_id": "order-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

**OpaqueTokenIntrospector** nhận kết quả xác minh, policy decorator kiểm tra aud/exp; principal chứa user-42 và authority SCOPE_orders:read. Domain service xác minh user-42 có quyền trên order 123.

### 28.3. Token sai audience

AS có thể trả active=true cho một token aud=payments-api nếu profile introspection chưa chặn. Decorator orders-api phải từ chối. Không chỉ dựa vào sự tồn tại của principal.

### 28.4. Token thiếu scope

Introspector tạo principal có authority SCOPE_profile:read. Nếu Client gọi GET /orders/123, HTTP/method security yêu cầu SCOPE_orders:read, nên từ chối.

### 28.5. Token đúng scope nhưng sai object

User-42 có SCOPE_orders:read nhưng order 123 thuộc user-99 ở tenant khác. Domain service từ chối. **Introspector không thay object-level authorization**.

### 28.6. Token bị revoke

AS trả active=false sau revoke. Khi cache còn stale, RS có thể tạm dùng verified result cũ trong TTL theo policy. Nếu yêu cầu revocation gần tức thì, cần cơ chế invalidation hoặc caching policy chặt hơn.

### 28.7. AS outage

Không có verified cache còn hạn → fail closed. Cần monitoring và AS HA; không tự tạo DefaultOAuth2AuthenticatedPrincipal để tránh lỗi.

### 28.8. DPoP-bound token

Một token DPoP với cnf.jkt không được xử lý bằng Bearer introspection thuần nếu thiếu proof verification. DPoP jti/iat/htm/htu/ath/key binding phải được kiểm tra theo RFC 9449.

## 29. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Hiểu introspector là nơi phát hành token | Nhầm vai trò AS/RS | Chỉ xác minh credential |
| Coi token dài/opaque là hợp lệ | Chấp nhận token giả | Dùng AS authoritative validation |
| Custom introspector trả principal mọi token | Bypass authentication hoàn toàn | Delegate tới AS |
| active=true nhưng bỏ aud | Token reuse cross-resource | Kiểm audience |
| Dùng token_type_hint làm chứng minh access token | Token class confusion | AS/RS credential-class contract |
| Coi getName là user ID mọi trường hợp | Nhầm client_credentials | Xác định actor type |
| Map ROLE_ADMIN từ user header | Privilege escalation | Trusted policy only |
| Chỉ authenticated() mọi routes | Scope không được enforce | HTTP/method authorization |
| Scope đủ nhưng không check ownership | BOLA/IDOR | Domain permissions |
| Cache principal quá exp | Token expired vẫn chấp nhận | Bounded TTL |
| Cache raw token dưới dạng key | Credential leakage | HMAC digest |
| Cache theo token không kèm audience | Cross-RS reuse của metadata | Namespace key theo policy |
| AS timeout được xem là active=true | Fail open | Fail closed |
| AS timeout thành token expired | Chẩn đoán sai | Phân loại lỗi |
| Dùng HTTP introspection không có TLS trust | Token/credential exposure | HTTPS validation |
| Cho Client tự chọn AS URI | SSRF và tin AS giả | Trusted configuration |
| Hardcode introspection secret | Credential leak | Secret manager |
| Log raw Authorization khi 401 | Token leakage | Safe structured events |
| DPoP có cnf nhưng không kiểm proof | Sender constraint bypass | RFC 9449 validator |
| mTLS có cnf nhưng không đối chiếu certificate | Sender constraint bypass | Verify certificate |
| Dùng blocking introspector trong WebFlux | Nghẽn reactive thread | Reactive implementation |
| Chỉ dùng MockMvc opaqueToken tests | Không kiểm HTTP introspection | AS integration tests |
| Dùng JWT decoder để parse opaque token | Chọn sai validation path | Chọn theo contract |
| Mặc định exp luôn Long | Claim type failure | Normalize Instant/Number |
| Coi principal là session vĩnh viễn | Revocation/expiry bypass | Revalidation policy |

## 30. Ma trận kiểm thử security và behavior

| Trường hợp | Kết quả mong đợi |
|---|---|
| Không có Authorization cho protected route | Từ chối xác thực |
| Token không tồn tại | Không có principal |
| Token active=false | Không có principal |
| Token active=true và đúng policy | Principal được tạo |
| Token expired | Reject |
| now = exp | Reject theo policy |
| Response thiếu aud khi RS require | Reject |
| Response aud của API khác | Reject |
| Response aud có orders-api | Có thể đi tiếp |
| Token thuộc class refresh | Không được dùng như access token |
| token_type_hint=access_token nhưng token RT | AS/RS không bị đánh lừa |
| Scope orders:read | Authority tương ứng |
| Scope thiếu | Deny protected operation |
| Scope đúng nhưng owner khác | Domain deny |
| Claim scope type lạ | Không map bừa thành quyền |
| Claim exp type sai | Reject hoặc normalize theo contract |
| Subject thiếu ở user-only route | Reject |
| Client-only token ở user-only route | Không tự coi là user |
| RS Client secret sai | AS từ chối caller; không tạo principal |
| AS HTTP 500 | Fail closed |
| AS timeout | Không tạo fallback principal |
| TLS certificate sai | Không trust introspection response |
| Token raw xuất hiện trong logs | Fail security test |
| Introspection response chứa extra PII | Không tự export toàn metadata |
| Có verified cache còn hạn | Dùng theo TTL policy |
| Cache vượt exp | Không chấp nhận |
| AS revoke trong cache TTL | Lag được giới hạn/đo |
| Cache key trùng khác issuer | Không reuse metadata sai |
| Cache key trùng khác resource | Không reuse sai audience |
| Multiple concurrent calls cùng token | Không gây tải AS quá mức |
| AS trả malformed JSON | Không tạo principal |
| AS trả HTTP 200 thiếu active | Reject theo contract |
| AS trả active="true" thay boolean | Reject/parse strict theo contract |
| DPoP token thiếu proof | Reject theo RFC 9449 profile |
| DPoP proof key không match cnf.jkt | Reject |
| DPoP jti replay | Reject |
| mTLS token sai Client certificate | Reject |
| MockMvc opaqueToken có scope | Test route authorization |
| MockMvc opaqueToken thiếu scope | 403 khi đúng policy |
| MockMvc opaqueToken không gọi AS | Có integration test bổ sung |
| Custom decorator không delegate | Security test phát hiện |
| Reactive path dùng blocking code | Review và khắc phục |
| Recovery sau AS outage | Revalidation hoạt động |
| Rotate introspection secret | Credential cũ bị chặn, credential mới hoạt động |

### 30.1. Boundary tests

Thực hiện với fixed Clock:

~~~text
exp = now - 1s     -> reject
exp = now          -> reject
exp = now + 1s     -> accept nếu điều kiện khác đúng

aud = "orders-api" -> allow theo contract
aud = ["orders-api"] -> allow
aud = ["payments-api"] -> reject
aud = null         -> reject nếu required
~~~

### 30.2. Test invalid vs unavailable

~~~text
AS: 200 active=false -> authentication invalid.
AS: 401 caller auth  -> introspection identity/config issue.
AS: 503 / timeout   -> AS unavailable.
RS: unknown token   -> không tạo trusted principal.
~~~

Không đánh đồng chúng trong alerts hoặc API error mapping.

## 31. Checklist triển khai OpaqueTokenIntrospector

- [ ] Hiểu OpaqueTokenIntrospector là contract **introspect(String) → principal**.
- [ ] Phân biệt AS phát hành token và RS xác minh token.
- [ ] Cấu hình endpoint introspection có HTTPS và endpoint verification.
- [ ] RS introspection credential riêng với quyền hạn chế.
- [ ] Không commit Client secret vào source/config public.
- [ ] Introspector chuẩn hoặc custom thực sự xác minh với nguồn tin cậy.
- [ ] Không tạo principal cho unknown/inactive token.
- [ ] Token class phải là access token theo AS/RS contract.
- [ ] Không tin token_type_hint là chứng minh credential class.
- [ ] Audience đúng RS được kiểm tra rõ.
- [ ] Expiration/nbf policy được xác định.
- [ ] Scope được map vào SCOPE_ authorities đúng.
- [ ] HTTP/method security kiểm tra scope theo route/action.
- [ ] Domain service kiểm tra subject, tenant, ownership và permissions.
- [ ] Không map authorities từ untrusted request headers/body.
- [ ] Không trả toàn bộ principal attributes ra REST API.
- [ ] Không log raw access token, Client secret hoặc introspection body.
- [ ] Cache positive entries có TTL giới hạn bởi exp/revocation budget.
- [ ] Cache key không chứa raw bearer token.
- [ ] Cache key phân tách issuer, audience và policy context.
- [ ] Cache không biến AS outage thành active=true.
- [ ] Có phân loại invalid token vs AS unavailable.
- [ ] Có retry/timeout/rate limit hợp lý cho introspection.
- [ ] Có AS capacity/SLO/circuit-breaker design.
- [ ] DPoP/mTLS sender constraint được kiểm tra ngoài việc chỉ đọc cnf.
- [ ] Không downgrade DPoP-bound token thành Bearer.
- [ ] WebFlux sử dụng ReactiveOpaqueTokenIntrospector phù hợp.
- [ ] MockMvc tests kiểm tra authorities/principal injection.
- [ ] Unit tests cho custom decorator và metadata validation.
- [ ] Integration tests cover AS 200/401/500/timeout, TLS và revocation.
- [ ] Test mốc exp, claim types và missing metadata.
- [ ] Xác nhận builder/constructor API đúng Spring Security version/BOM.

## 32. Câu hỏi ôn tập

1. OpaqueTokenIntrospector thuộc package nào trong Spring Security?
2. Chữ ký method introspect(String token) trả về gì?
3. Vì sao RS dùng opaque token thường cần AS introspection?
4. Opaque access token khác JWT access token trong validation ra sao?
5. OpaqueTokenIntrospector có phát hành hoặc revoke token không?
6. Interface có tự gọi HTTP hay implementation mới làm việc đó?
7. SpringOpaqueTokenIntrospector được dùng để làm gì?
8. OpaqueTokenIntrospector khác JwtDecoder thế nào?
9. AS trả active=true có bảo đảm token đúng audience của mọi API không?
10. Vì sao token_type_hint=access_token không phải bằng chứng loại credential?
11. Introspection request chứa những hai loại credential nào?
12. Vì sao AS phải giới hạn quyền của introspection caller?
13. Principal được tạo từ token khác gì raw access token?
14. OAuth2AuthenticatedPrincipal cho phép đọc name/attributes/authorities như thế nào?
15. Scope orders:read được biểu diễn thành GrantedAuthority ra sao?
16. Vì sao có principal.getName() không đồng nghĩa có end-user?
17. Vì sao getAttribute("exp") có thể không phải Long?
18. Một decorator an toàn phải gọi delegate theo thứ tự nào?
19. Nếu decorator tự trả principal cho mọi token, hậu quả gì?
20. Nếu AS không trả aud nhưng RS yêu cầu, nên làm gì?
21. Làm sao dùng hasAuthority để bảo vệ GET /orders?
22. Vì sao có SCOPE_orders:read vẫn chưa đủ đọc mọi order?
23. Introspection cache cải thiện gì và làm chậm revocation ra sao?
24. Vì sao raw token không nên làm Redis cache key?
25. Cache cần namespace theo issuer/audience/policy như thế nào?
26. AS timeout khác active=false về ngữ nghĩa ra sao?
27. Có được fail open nếu AS đang lỗi không?
28. DPoP token cần kiểm tra những chứng cứ gì ngoài active?
29. mTLS cnf.x5t#S256 trong metadata tự chứng minh certificate hợp lệ chưa?
30. Vì sao Servlet và WebFlux dùng introspector khác nhau?
31. MockMvc opaqueToken() test được điều gì và không test được điều gì?
32. Một integration test tốt cần kiểm thử những đường lỗi nào?
33. Khi rotate RS introspection credential, điều gì cần xác nhận?
34. Vì sao log raw Authorization trong 401 vẫn nguy hiểm?
35. Những kiểm soát nào ở AS, RS và domain layer cần phối hợp để bảo vệ dữ liệu?

**Ghi nhớ:** **OpaqueTokenIntrospector là cổng xác minh opaque access token của Spring Security Resource Server**. Nó nhận raw token, sử dụng nguồn tin cậy — thường là **OAuth 2.0 Introspection Endpoint của AS** — để xác minh trạng thái và ánh xạ metadata, rồi trả **OAuth2AuthenticatedPrincipal** hoặc thất bại. Spring tiếp tục tạo **BearerTokenAuthentication** và áp authorization. **Introspection không thay audience/scope/domain authorization**, không làm revocation vô hiệu hóa mọi cache lập tức, và không tự hỗ trợ DPoP/mTLS proof-of-possession khi chỉ cấu hình Bearer opaque. Tự viết introspector phải **delegate tới verifier thật, fail closed, bảo vệ secrets, giới hạn cache và test cả đường HTTP AS**, thay vì chỉ kiểm một chuỗi token hoặc tạo principal giả.

## Tài liệu tham khảo

- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): cấu hình Resource Server, introspection, principal và authorities.
- [Spring Security — OpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): giao diện introspect(String).
- [Spring Security — SpringOpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.html): implementation và builder.
- [Spring Security — OAuth2AuthenticatedPrincipal API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/core/OAuth2AuthenticatedPrincipal.html): getName, getAttributes, getAuthorities.
- [Spring Security — DefaultOAuth2AuthenticatedPrincipal API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/core/DefaultOAuth2AuthenticatedPrincipal.html): triển khai principal phổ biến.
- [Spring Security — MockMvc OAuth 2.0 Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): opaqueToken() test helper.
- [Spring Security — Reactive Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): ReactiveOpaqueTokenIntrospector và WebFlux.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): token active, caller authorization, request/response metadata.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): AS/RS/Client roles và token semantics.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): cách trình Bearer token và HTTP errors.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi token trước expiration.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): audience/resource restrictions.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender binding, proof validation, replay handling.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS certificate-bound tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): khuyến nghị bảo mật OAuth hiện đại.

**Ghi chú phiên bản:** Builder SpringOpaqueTokenIntrospector.withIntrospectionUri(...).clientId(...).clientSecret(...).build() và một số constructors thuộc các dòng Spring Security mới; các phiên bản cũ có thể sử dụng API khác. Luôn xem **Javadoc đúng phiên bản Spring Security được dự án dùng** trước khi sao chép code, nhất là khi chuyển giữa Spring Security 5.x, 6.x và 7.x.
