# Đọc Authorization header trong Bearer token filter của Spring Security

> **Chương:** Bearer token filter  
> **Bài học:** Đọc Authorization header  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Mục tiêu:** Hiểu chính xác cách HTTP request mang **OAuth 2.0 Bearer access token** trong **Authorization header**, cơ chế **BearerTokenAuthenticationFilter** và **DefaultBearerTokenResolver** của Spring Security, cách phân biệt **trích xuất credential** với **xác minh opaque token bằng introspection**, cách xử lý header thiếu, sai cú pháp, lặp, bị proxy biến đổi hoặc mang credential sai loại. Biết cấu hình, kiểm thử và bảo vệ đường nhận token mà không làm lộ token qua logs, URL hay hệ thống chẩn đoán.

## 1. “Đọc Authorization header” nghĩa là gì?

Trong kiến trúc **OAuth 2.0 Resource Server**, một Client gửi HTTP request đến API kèm credential để API nhận diện yêu cầu cần xác minh. Với Bearer token, cách truyền thông dụng và được khuyến nghị là **Authorization request header** theo [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750).

Ví dụ:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
~~~

Ở bước **đọc Authorization header**, hệ thống:

1. Tìm HTTP field tên **Authorization**.
2. Xác định request trình credential theo authentication scheme **Bearer**.
3. Trích chuỗi **access token** theo cú pháp được hỗ trợ.
4. Chuyển chuỗi đó cho thành phần **authentication** để xác minh.
5. Nếu không có Bearer credential hoặc có lỗi cú pháp, xử lý tương ứng theo filter chain và policy.

**Đọc header không đồng nghĩa token hợp lệ.** Kể cả chuỗi token giống định dạng, nó có thể đã hết hạn, bị revoke, sai audience, thiếu scope hoặc không do Authorization Server (AS) tin cậy cấp.

### 1.1. Hai bước không được nhập làm một

~~~text
Bước A — Credential extraction:
  HTTP Authorization header
       |
       v
  BearerTokenResolver
       |
       v
  raw access-token string

Bước B — Token authentication:
  raw access-token string
       |
       v
  OpaqueTokenIntrospector
       |
       v
  AS introspection + token validation
       |
       v
  OAuth2AuthenticatedPrincipal / Authentication
~~~

Một bug ở **bước A** có thể làm mất token hoặc chấp nhận cú pháp mơ hồ. Một bug ở **bước B** có thể làm token giả hoặc token sai quyền được tin cậy. Cả hai cần test riêng.

### 1.2. Ngữ cảnh bài học

Bài này tập trung vào **opaque access token** trong Spring Security. Token là chuỗi mà Resource Server không tự giải mã claims, nên sau khi filter đọc được token, RS thường dùng **OAuth 2.0 Token Introspection (RFC 7662)** để biết trạng thái và metadata.

Ngoài việc đọc đúng header, RS vẫn phải kiểm tra **active, token class, audience, scope, expiration, revocation, sender binding** khi hợp đồng/policy yêu cầu và kiểm tra quyền trên đối tượng nghiệp vụ.

## 2. Thành phần của Authorization header

Ví dụ:

~~~http
Authorization: Bearer qT8wF_4Xy.7s~9PL2-ExampleOpaqueValue
~~~

Có ba phần quan trọng:

| Thành phần | Ý nghĩa | Lưu ý |
|---|---|---|
| **Authorization** | Tên HTTP request field | HTTP field name không phân biệt chữ hoa/thường |
| **Bearer** | HTTP authentication scheme | Scheme không phân biệt chữ hoa/thường theo HTTP semantics |
| **qT8wF_4Xy...** | Chuỗi credential/token | **Phân biệt chữ hoa/thường**, phải giữ nguyên bytes/giá trị được gửi |

### 2.1. “Bearer” không mô tả format nội bộ

Các chuỗi:

~~~text
Authorization: Bearer v9K3f2G1h...
Authorization: Bearer eyJhbGciOi...eyJ9.signature
~~~

đều có thể sử dụng **Bearer** ở HTTP layer, nhưng token đầu có thể là **opaque access token**, còn token sau có thể là **JWT access token**. Header không quyết định RS dùng validation pipeline nào.

**Cấu hình Resource Server và hợp đồng với AS** quyết định token được introspect hay xác minh JWT chữ ký/claims.

### 2.2. “Bearer” nói gì về bảo mật?

Bearer token là credential mà người **nắm giữ** có thể trình để truy cập trong phạm vi token. Nếu bị sao chép nguyên vẹn, attacker có thể thử replay tại RS nhận token đó.

Cần bảo vệ bằng:

- HTTPS từ Client đến điểm kết thúc TLS tin cậy.
- Không ghi Authorization header vào logs/traces/dumps.
- Kiểm tra active/audience/scope/expiration.
- Token TTL ngắn và cơ chế revocation.
- Sender-constrained token khi nguy cơ replay yêu cầu.
- Giới hạn quyền và phạm vi API.

### 2.3. Một opaque token không được tự giải mã

Sai:

~~~java
// Không dùng đối với opaque token:
String[] parts = rawToken.split("\\.");
String claims = new String(
    Base64.getUrlDecoder().decode(parts[1])
);
~~~

Không có quy tắc opaque token phải gồm ba đoạn hay chứa payload đọc được. Kể cả JWT, decode payload không thay thế **signature/issuer/audience validation**.

## 3. Cú pháp Bearer của RFC 6750

[RFC 6750, Section 2.1](https://www.rfc-editor.org/rfc/rfc6750#section-2.1) mô tả dùng **Authorization request header**:

~~~text
Authorization: Bearer <access_token>
~~~

Phần credential sử dụng cú pháp **b64token** bao gồm những ký tự thông dụng như chữ, số và nhóm ký tự **- . _ ~ + /**, với dấu **=** có thể xuất hiện ở cuối theo grammar. Điều này **không** có nghĩa token bắt buộc được mã hóa Base64 hoặc JWT; đây là cú pháp truyền trên wire.

### 3.1. Header đúng theo profile thông dụng

~~~http
Authorization: Bearer abcDEF123-._~+/=
~~~

Chuỗi ở đây chỉ minh họa cú pháp và **không phải credential thật**.

### 3.2. Scheme khác casing

~~~http
Authorization: bearer ABCd9
Authorization: BEARER ABCd9
Authorization: Bearer ABCd9
~~~

Tên scheme HTTP không phân biệt hoa/thường; token **ABCd9** phải được giữ đúng nguyên trạng. Không tự **lowercase token**.

### 3.3. Header name khác casing

~~~http
Authorization: Bearer abc123
authorization: Bearer abc123
AUTHORIZATION: Bearer abc123
~~~

Với HTTP, field names không phân biệt chữ hoa/thường. Framework/Servlet container thường cung cấp phương thức truy xuất không phân biệt casing.

### 3.4. Khoảng trắng

Cú pháp RFC có yêu cầu tách scheme khỏi credential bằng space; trong thực tế các parser có thể nghiêm ngặt khác nhau về **số lượng khoảng trắng, tab, trailing spaces**. Dùng biểu diễn canonical:

~~~text
Bearer<SP>opaque-token
~~~

với đúng một ký tự space, không tự cho phép tabs/newlines hoặc chèn whitespace vào token. **Đừng tự viết parser chấp nhận mọi khoảng trắng** vì có thể tạo khác biệt giữa proxy và backend, đặc biệt khi headers được chuẩn hóa nhiều lần.

### 3.5. Access token không phải URL-encoded trong header

Sai:

~~~http
Authorization: Bearer abc%2Fdef%3D
~~~

Nếu token thực là chuỗi có dấu slash và equal:

~~~text
abc/def=
~~~

thì không được tự thay thành percent-encoded form trong Authorization. Một server/parser khác có thể so sánh giá trị đã thay đổi và token không còn khớp bản AS phát hành.

### 3.6. Không sửa token case/trim theo suy đoán

Token là chuỗi bí mật có thể case-sensitive và có định dạng riêng do AS cấp. **Không**:

- Lowercase/uppercase token.
- Tách token theo dấu chấm để đoán JWT.
- Cắt prefix hay suffix để làm ID.
- Thay dấu + bằng space theo logic form encoding.
- Decode Base64 khi không có hợp đồng.
- Đưa token vào URL khi request tới AS.
- Ghi token ra logs khi parser lỗi.

## 4. Spring Security: những lớp liên quan

Spring Security Servlet OAuth2 Resource Server có các vai trò tách biệt:

| Thành phần | Vai trò |
|---|---|
| **BearerTokenAuthenticationFilter** | Filter nhận request, đọc token qua resolver và chuyển sang authentication |
| **BearerTokenResolver** | Contract trích xuất token từ HttpServletRequest |
| **DefaultBearerTokenResolver** | Implementation mặc định đọc header Bearer và hỗ trợ cấu hình một số transport khác |
| **BearerTokenAuthenticationToken** | Authentication request mang credential chưa được xác minh |
| **AuthenticationManager** | Điều phối authentication |
| **OpaqueTokenAuthenticationProvider** | Gọi opaque introspector và tạo Authentication kết quả |
| **OpaqueTokenIntrospector** | Xác minh token với AS/nguồn có thẩm quyền và trả OAuth2AuthenticatedPrincipal |
| **BearerTokenAuthentication** | Authentication sau opaque validation thành công |
| **SecurityContext** | Lưu Authentication của request/execution context |
| **BearerTokenAuthenticationEntryPoint** | Tạo challenge khi authentication Bearer thất bại |
| **BearerTokenAccessDeniedHandler** | Xử lý các tình huống thiếu quyền đối với resource protected |

### 4.1. Import quan trọng

~~~java
import org.springframework.security.oauth2.server.resource.web.BearerTokenAuthenticationFilter;
import org.springframework.security.oauth2.server.resource.web.BearerTokenResolver;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthenticationToken;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
~~~

Không nhầm **BearerTokenAuthenticationFilter** với các filter form login hoặc OAuth2 Login callback: chúng tham gia các authentication flows khác nhau.

### 4.2. Một sơ đồ đầy đủ

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant F as BearerTokenAuthenticationFilter
    participant V as BearerTokenResolver
    participant M as AuthenticationManager
    participant P as OpaqueTokenAuthenticationProvider
    participant I as OpaqueTokenIntrospector
    participant A as Authorization Server
    participant S as SecurityContext
    participant R as Resource API

    C->>F: Authorization: Bearer opaque-token
    F->>V: resolve(HttpServletRequest)
    V-->>F: raw token / null / error
    F->>M: authenticate(BearerTokenAuthenticationToken)
    M->>P: Select appropriate provider
    P->>I: introspect(raw token)
    I->>A: POST /introspect + caller auth over TLS
    A-->>I: active, exp, scope, aud, sub...
    I-->>P: OAuth2AuthenticatedPrincipal
    P-->>M: BearerTokenAuthentication
    M-->>F: Authenticated result
    F->>S: Set Authentication
    F->>R: Continue filter chain
    R->>R: Scope + audience + tenant + owner checks
    R-->>C: HTTP response
~~~

Ở các phiên bản Spring Security khác nhau, chi tiết việc áp provider/manager và conversion có thể thay đổi, nhưng ranh giới **resolve → authenticate → authorize** giữ nguyên.

## 5. Ba kết quả khác nhau của BearerTokenResolver

Về mặt contract, một resolver nhận **HttpServletRequest** và trả:

~~~java
String resolve(HttpServletRequest request);
~~~

Các kết quả:

1. **Trả chuỗi token:** Có Bearer credential được nhận dạng; filter sẽ chuyển token cho authentication.
2. **Trả null:** Không phát hiện Bearer credential theo resolver/policy; filter thường tiếp tục chain mà không tự xác thực.
3. **Ném OAuth2AuthenticationException:** Credential presentation bị lỗi hoặc phương thức truyền không hợp lệ; filter xử lý authentication error.

### 5.1. Không có token ≠ token sai

~~~http
GET /public-info HTTP/1.1
Host: api.example.vn
~~~

Không có header thì resolver có thể trả **null**, để các filter khác và HTTP authorization rules quyết định.

Nếu endpoint là **permitAll()**, request có thể thành công mà không cần token. Nếu endpoint yêu cầu authentication, nó thường dẫn đến **401**, nhưng điều này phụ thuộc filter chain/security configuration.

### 5.2. Header không phải Bearer

~~~http
Authorization: Basic <CREDENTIAL>
~~~

Trong luồng chỉ bật Bearer Resource Server, DefaultBearerTokenResolver thường không coi Basic credential là Bearer token. Một filter khác có thể xử lý Basic nếu ứng dụng cấu hình. Nếu API chỉ chấp nhận Bearer ở protected route, request không được tự authenticated vì Basic string đã tồn tại.

### 5.3. Header Bearer sai định dạng

~~~http
Authorization: Bearer
~~~

Hoặc có nhiều phần không theo cú pháp:

~~~http
Authorization: Bearer abc def
~~~

Đây là lỗi trình Bearer credential, **khác** với trường hợp token đúng cú pháp nhưng AS trả active=false.

### 5.4. Token đúng cú pháp nhưng invalid

~~~http
Authorization: Bearer completelyMadeUpToken123
~~~

Resolver có thể trích token thành công; sau đó **OpaqueTokenIntrospector** hỏi AS và từ chối vì token không active.

**Parser hợp lệ không chứng minh authentication thành công.**

## 6. DefaultBearerTokenResolver: API và hành vi cốt lõi

Class:

~~~java
org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver
~~~

Đây là implementation tiêu chuẩn của **BearerTokenResolver** dùng trong Servlet Resource Server.

### 6.1. Cấu hình mặc định nên giữ

Thông thường:

- Đọc Bearer token từ **Authorization header**.
- **Không bật** query parameter transport mặc định.
- **Không bật** form-encoded body transport mặc định.

Đây là lựa chọn an toàn cho đa số REST APIs; access token không nên xuất hiện trong request URL hoặc body mà middleware có thể tự log.

### 6.2. Một bean minh họa

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.server.resource.web.BearerTokenResolver;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;

@Bean
BearerTokenResolver bearerTokenResolver() {
    DefaultBearerTokenResolver resolver = new DefaultBearerTokenResolver();

    resolver.setAllowUriQueryParameter(false);
    resolver.setAllowFormEncodedBodyParameter(false);

    return resolver;
}
~~~

Có thể không cần bean riêng vì Spring Security đã có resolver mặc định khi dùng resource server DSL. Ví dụ trên làm rõ lựa chọn truyền token.

### 6.3. Chỉnh tên header

DefaultBearerTokenResolver hỗ trợ phương thức **setBearerTokenHeaderName(String)** trong những integration đặc thù.

**Không tùy tiện đổi thành một header do Client tự khai** như X-Forwarded-Access-Token. Một Gateway không xóa/ghi đè header tương ứng có thể cho attacker tự bơm giá trị giả hoặc tạo mơ hồ về nguồn identity.

### 6.4. Đừng dựa vào implementation-specific regex để định nghĩa toàn hệ thống

HTTP RFC mô tả Bearer syntax; Spring Security có parser cụ thể ở phiên bản đang dùng. Khi Client/proxy/RS khác nhau về whitespace và duplicate headers, phải **test end-to-end trên đúng version**, không tự khẳng định mọi cú pháp trông gần đúng đều được chấp nhận.

## 7. Cấu hình Resource Server dùng opaque token

### 7.1. Maven dependencies

Ví dụ Spring Boot:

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

Dùng Spring Boot BOM để quản lý phiên bản Spring Security phù hợp.

### 7.2. application.yml

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.vn/oauth2/introspect
          client-id: orders-rs
          client-secret: REPLACE_WITH_RUNTIME_SECRET_REFERENCE
~~~

**Không commit secret thật.** Cần nạp credential theo secret manager/environment bảo vệ, xoay vòng và giới hạn quyền introspection caller tại AS.

### 7.3. SecurityFilterChain

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class SecurityConfiguration {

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

Spring Security sẽ bố trí resource server authentication, gồm **Bearer token extraction** và **opaque introspection**, nếu dependencies/properties/bean phù hợp.

### 7.4. Cấu hình resolver tường minh

~~~java
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;

@Bean
SecurityFilterChain apiSecurityWithResolver(HttpSecurity http)
        throws Exception {
    DefaultBearerTokenResolver resolver =
            new DefaultBearerTokenResolver();

    resolver.setAllowUriQueryParameter(false);
    resolver.setAllowFormEncodedBodyParameter(false);

    http
        .authorizeHttpRequests(authz -> authz
            .anyRequest().authenticated()
        )
        .oauth2ResourceServer(oauth2 -> oauth2
            .bearerTokenResolver(resolver)
            .opaqueToken(Customizer.withDefaults())
        );

    return http.build();
}
~~~

Đây là **một phương án thay thế** bean ở mục 7.3, không phải yêu cầu phải đăng ký cả hai SecurityFilterChain trên cùng route. Nếu nhiều chains, cần xác định matcher và thứ tự xử lý rõ ràng.

### 7.5. Không tắt CSRF theo thói quen

Với API chỉ nhận Bearer header (không cookie/session auth), đánh giá CSRF khác trình duyệt dùng cookies. Tuy vậy, đừng thêm **csrf.disable()** vào ví dụ chung rồi dùng cho web app có cookie-based authentication. Hãy quyết định theo threat model và endpoint thực tế.

## 8. Trình tự xử lý tại BearerTokenAuthenticationFilter

Một cách nhìn thực thi:

~~~text
doFilterInternal(request, response, filterChain):
  1. token = bearerTokenResolver.resolve(request)
  2. Nếu lỗi parsing -> authentication entry point xử lý.
  3. Nếu token == null -> filterChain.doFilter(...).
  4. Nếu token có giá trị:
       authenticationRequest = BearerTokenAuthenticationToken(token)
       authenticated = authenticationManager.authenticate(...)
       update SecurityContext với authenticated
       filterChain.doFilter(...)
  5. Nếu authentication thất bại -> không cho request qua như authenticated.
~~~

Đây là **pseudocode giải thích**, không chép chính xác source Spring. Filter implementation có thể lưu/khôi phục SecurityContext, xử lý exception details và RequestAuthenticationManagerResolver theo version.

### 8.1. Token chưa xác minh nằm trong Authentication request

**BearerTokenAuthenticationToken** chỉ thể hiện token được trình. Nó không mang chứng cứ active=true.

### 8.2. Sau authentication

Với opaque introspection, Spring thường tạo:

~~~java
org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthentication
~~~

Đối tượng này giữ principal đã xác minh (thường **OAuth2AuthenticatedPrincipal**) và GrantedAuthorities.

### 8.3. SecurityContext

Spring sử dụng SecurityContext cho ngữ cảnh authentication của request. Controller dùng **@AuthenticationPrincipal** để nhận principal; method security kiểm tra authorities. Không tự set SecurityContext từ header chưa tin cậy để bỏ qua introspection.

### 8.4. Filter không phải policy engine mọi tài nguyên

Ngay cả khi filter xác thực token đúng, API vẫn phải xét:

- Audience dành cho orders-api.
- Scope phù hợp với GET/POST.
- Expiration/revocation.
- Subject/client identity đúng loại.
- Tenant và object ownership.
- Sender proof nếu token bị ràng buộc DPoP/mTLS.

## 9. Đọc header ở lớp HTTP: những lỗi nhỏ nhưng nguy hiểm

### 9.1. Header name không phân biệt hoa/thường

~~~text
Authorization
authorization
AUTHORIZATION
~~~

Không tự viết:

~~~java
if (headerName.equals("Authorization")) { ... }
~~~

trên một danh sách tên có thể đổi casing mà không normalize.

### 9.2. Authentication scheme không phân biệt hoa/thường

~~~text
Bearer
BEARER
bearer
~~~

**Nhưng token value phải giữ nguyên case**; không lowercase cả header rồi đưa token tới introspector.

### 9.3. Header có khoảng trắng kỳ lạ

~~~text
Authorization: Bearer     token-value
Authorization: Bearer<TAB>token-value
Authorization: Bearer token-value<TAB>
~~~

Không tự trim/replace theo suy đoán. Test behavior của Spring resolver và proxy. Nếu muốn nghiêm ngặt, enforce canonical representation ở edge theo đúng policy, tránh hai thành phần xử lý khác nhau.

### 9.4. Header chỉ có “Bearer”

~~~text
Authorization: Bearer
~~~

Không có credential. Đừng biến chuỗi rỗng thành token và hỏi AS; tạo error phù hợp mà không echo input.

### 9.5. Header chứa nhiều token

~~~text
Authorization: Bearer tokenA, Bearer tokenB
~~~

Không phải biểu diễn đúng của một Bearer token. Không tự lấy “token đầu” hoặc “token cuối”. **Reject ambiguity** tại edge/API theo chính sách.

### 9.6. Lặp field Authorization

~~~http
Authorization: Bearer tokenA
Authorization: Bearer tokenB
~~~

Authorization là trường không được tùy tiện xử lý như danh sách comma-separated credentials. Một HTTP server/proxy có thể lấy giá trị đầu, cuối hoặc gộp khác nhau.

**Không tuyên bố mọi version Spring mặc định phát hiện mọi header lặp**: Servlet getHeader có thể trả một giá trị trong nhiều giá trị. Nếu có yêu cầu bảo mật cao, Gateway hoặc một validation boundary tin cậy cần kiểm tra duplicate Authorization headers và từ chối trước authentication.

### 9.7. Header quá dài hoặc bất thường

Một attacker có thể gửi Authorization hàng MB nhằm tạo áp lực parsing, proxy hoặc AS introspection. Cấu hình **request/header size limits tại web server/ingress** và reject malformed requests. Các giới hạn thực tế phải phù hợp token format/lifecycle mà AS phát hành.

Không ghi raw header vào log khi request bị quá dài.

### 9.8. Unicode/control characters

Authorization Bearer được định nghĩa trên HTTP syntax; nếu có CR/LF/control chars hoặc chuỗi Unicode tùy ý, request có thể bị reject ở HTTP parser trước Spring. Không tự làm decoding/normalization một cách “linh hoạt” làm khác nghĩa credential.

## 10. Những loại Authorization header không phải opaque Bearer

| Header | Cách hiểu ở Bearer Resource Server |
|---|---|
| Authorization: Bearer ABC | Bearer credential, cần introspect |
| Authorization: bearer ABC | Bearer credential theo scheme case-insensitive |
| Authorization: Basic ... | Không phải Bearer token |
| Authorization: Digest ... | Không phải Bearer token |
| Authorization: DPoP ABC | Scheme DPoP riêng, không phải Bearer |
| Authorization: Bearer | Thiếu token |
| Authorization: Bearer ABC DEF | Cú pháp không hợp lệ |
| Không có Authorization | Không trình Bearer credential |
| Authorization: Bearer <REFRESH_TOKEN> | Vẫn là chuỗi Bearer ở parser; phải bị từ chối ở token class/AS policy |
| Authorization: Bearer <JWT> | Có thể trích token, nhưng verification theo cấu hình opaque/JWT |

### 10.1. Refresh token không phải access token

Một token được truyền trong Bearer header không tự động trở thành access token. **RFC 7662 token_type_hint** cũng không chứng minh loại. AS/RS cần bảo đảm Resource API chỉ chấp nhận access token.

### 10.2. ID token không dành để truy cập API

OpenID Connect ID token dùng cho việc cung cấp thông tin xác thực Client/OIDC, không phải thay thế OAuth access token cho Resource Server. Nếu ai đặt ID token vào Bearer header, RS cần từ chối theo token profile/audience/class.

### 10.3. DPoP không thể coi là Bearer có một header phụ

~~~http
Authorization: DPoP <DPOP_BOUND_ACCESS_TOKEN>
DPoP: <SIGNED_PROOF_JWT>
~~~

Là scheme/token profile có yêu cầu key-binding và proof checking riêng. Không chỉ đổi **DPoP** thành **Bearer** rồi tiếp tục opaque introspection mà bỏ qua proof.

## 11. Header thiếu, malformed và status HTTP

### 11.1. Request không có Authorization

Nếu route protected và không có cơ chế authentication khác, thường:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer
~~~

Nếu route permitAll, request không có token vẫn có thể đi tiếp bình thường. **Trách nhiệm 401 nằm ở security policy/filter chain tổng thể**, không nhất thiết do resolver riêng tự sinh.

### 11.2. Bearer token invalid

Nếu resolver trích token thành công nhưng introspection xác định inactive:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
~~~

Đây là ví dụ theo Bearer error semantics, không phải khẳng định Spring luôn phát chính xác cùng header trong mọi cấu hình.

### 11.3. Request malformed/ambiguous

[RFC 6750, Section 3.1](https://www.rfc-editor.org/rfc/rfc6750#section-3.1) có error code **invalid_request** cho request thiếu tham số bắt buộc, có các tham số lặp hoặc dùng nhiều cách gửi token. **HTTP 400** thường được khuyến nghị cho invalid_request, nhưng kết quả cụ thể còn phụ thuộc parser/filter/entry point.

### 11.4. Token hợp lệ nhưng thiếu scope

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope"
~~~

Một số endpoint có thể thêm scope cần thiết trong challenge theo RFC và policy. Không đưa raw token hoặc metadata nội bộ nhạy cảm vào error_description.

### 11.5. Authorization Server timeout

AS mất kết nối không chứng minh token inactive. Resource Server phải **fail closed** khi không có valid cached verification. HTTP status 503 là một lựa chọn ứng dụng cho unavailable validation, **không phải status mặc định chắc chắn của mọi Spring Security version**; cần cấu hình error handling và integration test.

### 11.6. Không echo credential khi lỗi

Sai:

~~~json
{
  "error": "invalid_token",
  "presented_token": "<RAW_OPAQUE_TOKEN>"
}
~~~

HTTP response có thể bị Client, Browser hoặc APM ghi lại. Chỉ nên trả error code, safe description và request correlation ID.

## 12. WWW-Authenticate header: chiều phản hồi

**Authorization** là header **Client gửi tới RS**. **WWW-Authenticate** là header **RS gửi về Client** để mô tả authentication challenge.

~~~text
Request:
  Authorization: Bearer <OPAQUE_ACCESS_TOKEN>

Response:
  WWW-Authenticate: Bearer error="invalid_token"
~~~

Không nhầm hai hướng.

### 12.1. Mục đích challenge

Client có thể dựa vào **invalid_token** để biết nên thử lấy access token mới theo OAuth flow phù hợp. Nếu lỗi là **insufficient_scope**, refresh cùng grant có thể không tự tạo thêm quyền; Client cần authorization đúng scope/consent.

### 12.2. Tránh tiết lộ chi tiết xác minh

Một thông báo:

~~~text
WWW-Authenticate: Bearer error="invalid_token"
~~~

thường an toàn hơn việc công khai nội dung token, internal AS key, Client secret, tenant IDs hoặc nguyên JSON introspection response.

### 12.3. Không nhầm 401 với 403

- **401:** authentication không có hoặc token invalid theo profile.
- **403:** đã có identity hợp lệ nhưng thiếu quyền cho thao tác.
- **503/hạ tầng:** không thể xác minh vì AS outage, theo policy thực thi.

Cùng một request có thể có nhiều lý do; cần xác định nơi thất bại để tránh phản hồi 403 cho token chưa xác minh hoặc 401 do lỗi hệ thống AS.

## 13. Tại sao không nên đọc token từ URL hoặc form body?

[RFC 6750](https://www.rfc-editor.org/rfc/rfc6750) mô tả cách truyền Bearer token qua **Authorization header** (hướng ưu tiên), form-encoded body trong những điều kiện hạn chế và URI query parameter (không khuyến nghị).

### 13.1. Token trong query dễ bị rò rỉ

~~~http
GET /orders/123?access_token=<OPAQUE_ACCESS_TOKEN> HTTP/1.1
Host: api.example.vn
~~~

Nguy cơ:

- Access logs của reverse proxy, CDN, WAF tự ghi full URL.
- Browser history, bookmarks và links bị chia sẻ.
- Distributed tracing/APM ghi **url.full**.
- HTTP caches, analytics và một số đường Referrer.
- Support screenshots và error reports.

Đối với REST API mới, **dùng Bearer Authorization header trên HTTPS**, không đẩy access token vào query chỉ vì dễ thao tác.

### 13.2. Token trong form body

~~~http
POST /orders/query HTTP/1.1
Host: api.example.vn
Content-Type: application/x-www-form-urlencoded

access_token=<OPAQUE_ACCESS_TOKEN>&order_id=123
~~~

Body có thể bị HTTP debug logger, APM hoặc support bundle ghi lại. Form-based token transport không phải lựa chọn tổng quát cho GET/JSON API.

### 13.3. Spring cho phép cấu hình hai transport bổ sung

~~~java
DefaultBearerTokenResolver resolver =
    new DefaultBearerTokenResolver();

resolver.setAllowUriQueryParameter(false);
resolver.setAllowFormEncodedBodyParameter(false);
~~~

Hai lựa chọn này **mặc định không được bật** trong DefaultBearerTokenResolver thông thường. Nếu phải bật vì tương thích legacy, cần risk assessment và có kế hoạch loại bỏ.

### 13.4. Không dùng nhiều hơn một phương thức trong request

~~~http
POST /orders HTTP/1.1
Authorization: Bearer tokenA
Content-Type: application/x-www-form-urlencoded

access_token=tokenB
~~~

Client theo RFC 6750 **không được sử dụng nhiều cách truyền access token cùng lúc**. Nếu hai tầng đọc các giá trị khác nhau, có thể xảy ra credential confusion. Hãy từ chối request mơ hồ.

### 13.5. Đừng sáng tạo transport mới qua JSON

Không nên để Client tự trình:

~~~json
{"access_token": "<OPAQUE_ACCESS_TOKEN>", "order_id": "123"}
~~~

rồi viết custom parser bỏ qua Authorization. Làm vậy tăng nơi giữ secret, khó phối hợp proxy và tăng nguy cơ log body. Chỉ thay đổi transport khi có profile và bảo vệ riêng được kiểm chứng.

## 14. Khi nào cần custom BearerTokenResolver?

**BearerTokenResolver** là extension point để trích token từ HttpServletRequest. Không phải nơi thực hiện introspection, ánh xạ quyền hoặc tạo principal.

Trường hợp cần xem xét tùy chỉnh:

- Từ chối **duplicate Authorization headers** ở Servlet boundary.
- Có header transport nội bộ được một Gateway đã xác thực bảo đảm.
- Migration một kiểu transport legacy trong phạm vi nhỏ.
- Bổ sung validation an toàn trước parser theo hợp đồng API.

Nguyên tắc:

1. Không lấy raw token từ nguồn Client tùy ý.
2. Không cấp authenticated principal.
3. Không sửa token value bằng lowercasing/decoding/trim bất thường.
4. Không logging raw Authorization.
5. Không chấp nhận hai token khác nhau từ hai kênh.
6. Để **OpaqueTokenIntrospector** thực sự xác minh.
7. Có integration tests sau proxy và container.

### 14.1. Ví dụ: decorator chống header trùng

~~~java
import java.util.Collections;
import java.util.List;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.HttpHeaders;
import org.springframework.security.oauth2.core.OAuth2AuthenticationException;
import org.springframework.security.oauth2.server.resource.BearerTokenErrors;
import org.springframework.security.oauth2.server.resource.web.BearerTokenResolver;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;

public final class DuplicateRejectingBearerTokenResolver
        implements BearerTokenResolver {

    private final DefaultBearerTokenResolver delegate =
            new DefaultBearerTokenResolver();

    @Override
    public String resolve(HttpServletRequest request) {
        List<String> values = Collections.list(
            request.getHeaders(HttpHeaders.AUTHORIZATION)
        );

        if (values.size() > 1) {
            throw new OAuth2AuthenticationException(
                BearerTokenErrors.invalidRequest(
                    "Multiple Authorization headers are not allowed"
                )
            );
        }

        return delegate.resolve(request);
    }
}
~~~

**Ví dụ này dùng Jakarta Servlet/Spring Security versions thích hợp.** Nó chỉ thấy những giá trị Servlet container giữ lại. Nếu proxy gộp nhiều field thành một hoặc đã loại bớt field, Java không thể khôi phục chắc chắn request gốc. **Ingress/Gateway phải kiểm tra duplication** khi đó là ranh giới bảo mật.

### 14.2. Dùng resolver trong SecurityFilterChain

~~~java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    BearerTokenResolver resolver =
        new DuplicateRejectingBearerTokenResolver();

    http
        .authorizeHttpRequests(authz -> authz
            .anyRequest().authenticated()
        )
        .oauth2ResourceServer(oauth2 -> oauth2
            .bearerTokenResolver(resolver)
            .opaqueToken(Customizer.withDefaults())
        );

    return http.build();
}
~~~

Đoạn này là **lựa chọn thay thế** cho chain ở mục 7, không đăng ký hai security chains với cùng matcher mà chưa hiểu thứ tự áp dụng.

### 14.3. Combined Authorization fields

~~~http
Authorization: Bearer tokenA, Bearer tokenB
~~~

Không tự tách rồi dùng tokenA hoặc tokenB. Parser mặc định có thể từ chối cú pháp này, nhưng phải test toàn đường request vì proxy có thể xử lý khác nhau.

### 14.4. Không dùng resolver để nâng quyền

Anti-pattern:

~~~java
// SAI VỀ TRÁCH NHIỆM:
if ("admin".equals(request.getParameter("role"))) {
    SecurityContextHolder.getContext().setAuthentication(
        createAdminAuthentication()
    );
}
~~~

Resolver chỉ có trách nhiệm trả credential để bước authentication xác minh. Chưa có verified token thì không được tự xác lập danh tính/quyền.

## 15. Gateway, CDN, reverse proxy và forwarding Authorization

Một triển khai thực tế:

~~~mermaid
flowchart LR
    C["OAuth Client"] --> W["CDN / WAF"]
    W --> G["API Gateway"]
    G --> L["Load Balancer"]
    L --> R["Spring Resource Server"]
    R --> A["Authorization Server"]
~~~

Trung gian có thể forward, strip, rewrite, duplicate, merge hoặc log Authorization.

### 15.1. Forward token nguyên giá trị

Khi **RS** chịu trách nhiệm introspection, Gateway phải forward header có bảo vệ:

~~~text
Client -> Gateway:
  Authorization: Bearer AbC123xyz

Gateway -> RS:
  Authorization: Bearer AbC123xyz
~~~

Nếu Gateway loại Authorization, RS thấy **không có Bearer credential**, dù Client gửi đúng.

### 15.2. TLS termination không bảo vệ raw logs sau giải mã

TLS bảo vệ từng kết nối. Ở điểm terminate TLS, Gateway có thể đọc header. Nếu tiếp tục tới RS qua network nội bộ, phải cân nhắc TLS/mTLS và network policy. Không bật verbose header logging ở Gateway.

### 15.3. Gateway xác thực thay RS là mô hình khác

~~~text
Client -> Gateway introspects token
       -> Gateway gửi trusted actor context
       -> Backend áp trusted authorization
~~~

Muốn dùng thiết kế này phải bảo đảm:

- Không có đường public gọi backend bỏ qua Gateway.
- Identity context có integrity/authentication.
- Gateway strip/overwrite headers do Client gửi.
- Audience, expiration, scopes, revocation policy rõ.
- Backend không tin mù quáng X-Role/X-User-Id.
- Quyền domain/tenant vẫn được kiểm tra.

**Không bật custom resolver đọc X-Forwarded-User từ Client** như thay thế introspection.

### 15.4. Header replacement đặc biệt

Nếu hạ tầng buộc thay tên header, đảm bảo tên đó không thể do Client tự bơm, Gateway có xác thực và có test spoofing/direct-backend access. **setBearerTokenHeaderName** không tự cung cấp các bảo đảm trust boundary.

### 15.5. Proxy không được ghi raw token

Access logs chỉ nên có:

~~~text
method=GET route=/orders/{id} status=200
request_id=req-442a duration_ms=24
~~~

Không ghi Authorization, token prefix, introspection form body hay credential của RS gọi AS.

## 16. Ambiguous HTTP parsing: nhiều tầng xử lý khác nhau

### 16.1. Duplicate Authorization

Nếu Client gửi:

~~~http
Authorization: Bearer tokenA
Authorization: Bearer tokenB
~~~

một trung gian có thể lấy token đầu, token cuối hoặc gộp các dòng; backend có thể thấy giá trị khác. Đây là rủi ro **authentication interpretation mismatch**.

Không khẳng định Spring mặc định phát hiện mọi duplicate: một số Servlet containers trả về một giá trị qua **getHeader()**. Tại ingress đáng tin cậy nên **reject duplicate/conflicting Authorization**.

### 16.2. HTTP/1.1, HTTP/2 và reverse proxy

Một request có thể chuyển protocol và đổi biểu diễn header. Khi kiểm tra:

- Field names không phân biệt casing.
- Các trường single-value không được gộp tùy ý như list.
- Proxy phải thống nhất việc reject malformed values.
- Không cho hai proxy chọn hai token khác nhau.
- Không truyền identity qua untrusted forwarded headers.

### 16.3. Header size limits

Authorization quá lớn có thể gây memory/CPU pressure và flooding introspection endpoint nếu hàng loạt fake tokens được trình. Cần giới hạn HTTP header size ở web server/Gateway, per-client rate limits và AS timeout/concurrency caps.

Không log raw token khi request bị 400/431 vì quá kích thước.

### 16.4. Đừng tự “repair” malformed credentials

Ví dụ không nên tự biến:

~~~text
Bearer tokenA,tokenB
Bearer%20tokenA
Bearer<TAB>tokenA
~~~

thành một token tự chọn. Nếu Gateway và RS normalize khác nhau, có thể gây token confusion. Dùng parser chuẩn và fail closed.

### 16.5. Forwarded headers không là bằng chứng identity

X-Forwarded-For, X-Forwarded-Proto, Forwarded hoặc X-Forwarded-Host có ý nghĩa routing khi trusted proxy đã được cấu hình; chúng **không thay thế Authorization** hoặc chứng minh token được AS cấp.

## 17. Browser fetch, Authorization và CORS

Một Browser SPA có thể gọi API:

~~~javascript
const response = await fetch(
  "https://api.example.vn/orders/123",
  {
    method: "GET",
    headers: {
      Authorization: "Bearer " + accessToken,
      Accept: "application/json"
    }
  }
);
~~~

Đây chỉ là ví dụ truyền header. Việc lấy và lưu accessToken an toàn trong browser cần thiết kế OAuth Authorization Code + PKCE và phòng XSS riêng.

### 17.1. Authorization gây CORS preflight

Với cross-origin request, browser có thể gửi OPTIONS:

~~~http
OPTIONS /orders/123 HTTP/1.1
Origin: https://app.example.vn
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization
~~~

Preflight **không chứa Bearer token của request thật**. Nếu API bắt OPTIONS preflight phải introspect token, browser có thể báo CORS error trước khi request chính được gửi.

### 17.2. Mẫu CorsConfigurationSource cho Servlet

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Bean
CorsConfigurationSource corsConfigurationSource() {
    CorsConfiguration config = new CorsConfiguration();
    config.setAllowedOrigins(List.of("https://app.example.vn"));
    config.setAllowedMethods(List.of("GET", "POST"));
    config.setAllowedHeaders(List.of(
        "Authorization", "Content-Type", "Accept"
    ));

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/orders/**", config);
    return source;
}
~~~

Trong HttpSecurity:

~~~java
http
    .cors(Customizer.withDefaults())
    .authorizeHttpRequests(authz -> authz
        .anyRequest().authenticated()
    )
    .oauth2ResourceServer(oauth2 -> oauth2
        .opaqueToken(Customizer.withDefaults())
    );
~~~

Spring Security cần **CORS processing trước authentication** với source config phù hợp. Không tự yêu cầu Bearer token cho browser preflight. Cấu hình ví dụ cần điều chỉnh endpoints, methods, response headers và credentials policy của ứng dụng.

### 17.3. CORS không phải authorization

Cho phép origin hợp lệ không chứng minh user identity và không cấp OAuth scope. Request thật vẫn phải trình token và vượt qua introspection/audience/ownership checks.

### 17.4. CORS và cookies

Nếu ứng dụng dùng session cookies, phải xem xét **allowCredentials**, SameSite và CSRF protection. Đừng cấu hình allowed origins wildcard cho mọi credentialed browser requests khi không có đánh giá bảo mật.

## 18. Servlet và WebFlux: token extraction API khác nhau

**BearerTokenAuthenticationFilter** và **DefaultBearerTokenResolver** thuộc Servlet stack.

| Nội dung | Spring MVC/Servlet | Spring WebFlux/Reactive |
|---|---|---|
| Request | HttpServletRequest | ServerWebExchange |
| Token extraction | BearerTokenResolver | Reactive ServerAuthenticationConverter |
| Converter thường dùng | DefaultBearerTokenResolver | ServerBearerTokenAuthenticationConverter |
| Security DSL | HttpSecurity | ServerHttpSecurity |
| Security chain | SecurityFilterChain | SecurityWebFilterChain |
| Opaque validation | OpaqueTokenIntrospector | ReactiveOpaqueTokenIntrospector |
| Security context | SecurityContextHolder | Reactor Context |
| Test | MockMvc | WebTestClient |

### 18.1. Reactive converter

~~~java
org.springframework.security.oauth2.server.resource.web.server.authentication.ServerBearerTokenAuthenticationConverter
~~~

Nó thực hiện parsing token trong ngữ cảnh **ServerWebExchange**, không triển khai giao diện Servlet BearerTokenResolver.

### 18.2. Cấu hình WebFlux minh họa

~~~java
@Bean
SecurityWebFilterChain webFluxSecurity(ServerHttpSecurity http) {
    return http
        .authorizeExchange(authz -> authz
            .anyExchange().authenticated()
        )
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(Customizer.withDefaults())
        )
        .build();
}
~~~

Phải có **ReactiveOpaqueTokenIntrospector** phù hợp. Không gọi blocking introspector tùy tiện trên Reactor event loop.

### 18.3. SecurityContext propagation

Reactive chain sử dụng Reactor Context; không tự giả định ThreadLocal SecurityContextHolder truyền qua mọi scheduler. Đọc principal bằng reactive authentication APIs hoặc @AuthenticationPrincipal đúng setup.

## 19. Sau header parsing là opaque introspection

Một request được trích token:

~~~text
BearerTokenResolver.resolve(request) -> rawAccessToken
~~~

chưa xác nhận token valid. Resource Server tiếp tục với OpaqueTokenIntrospector.

### 19.1. Introspection request

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <RS_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

**Hai credential khác nhau:**

- Raw token Client trình để RS xác minh.
- Credential RS dùng để xác thực với AS introspection endpoint.

AS phải xác thực và phân quyền caller, không tiết lộ metadata token không thuộc phạm vi của RS.

### 19.2. AS response

~~~json
{
  "active": true,
  "sub": "user-42",
  "client_id": "order-web",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

RFC 7662 yêu cầu active, còn exp/aud/scope có thể tùy chọn. RS phải có hợp đồng bổ sung nếu policy yêu cầu metadata nhất định.

### 19.3. Principal sau validation

Một OpaqueTokenIntrospector tin cậy xác minh token và trả **OAuth2AuthenticatedPrincipal**. Spring có thể tạo **BearerTokenAuthentication**, trong đó authorities có **SCOPE_orders:read**.

### 19.4. Không đảo thứ tự

Sai:

~~~text
Read Authorization
  -> Tạo authenticated principal / admin role
  -> Kiểm tra token sau (hoặc bỏ luôn)
~~~

Đúng:

~~~text
Read Authorization
  -> Introspect / verify
  -> Kiểm required audience/expiry/class
  -> Tạo trusted principal
  -> Scope + domain authorization
~~~

## 20. Scope, audience, expiration và object-level authorization

### 20.1. Scope

Một token có **orders:read** không tự cấp quyền **orders:write**. Route HTTP GET/POST cần scope tương ứng. Với Spring:

~~~java
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
~~~

Cần bật method security hoặc dùng HTTP authorization rule tương ứng.

### 20.2. Audience

Một token dành cho payments-api không được dùng tại orders-api dù AS có thể trả active=true. Audience enforcement phải diễn ra theo AS–RS contract hoặc ở validation/policy layer đáng tin.

### 20.3. Expiration và revocation

- **exp**: hạn token.
- **revoke**: AS vô hiệu hóa token trước exp.
- **introspection cache**: có thể giữ active=true ngắn hạn, tạo revocation lag.

Không thể suy trạng thái này chỉ từ HTTP header.

### 20.4. Tenant và resource ownership

Một token đúng scope và audience không đương nhiên xem được mọi object. Cần:

~~~text
Access token verified
AND audience includes orders-api
AND scope includes orders:read
AND subject/client has access to orderId
AND tenant/ownership policy permits request
~~~

### 20.5. Client token không luôn đại diện user

Với client_credentials grant, principal có thể là workload/Client. Không tự coi principal.getName() là user ID nếu AS profile không nói vậy.

## 21. DPoP và mTLS: không được downgrade thành Bearer

### 21.1. DPoP sử dụng scheme riêng

~~~http
GET /orders/123 HTTP/1.1
Authorization: DPoP <DPOP_BOUND_ACCESS_TOKEN>
DPoP: <SIGNED_DPOP_PROOF>
~~~

**DefaultBearerTokenResolver mặc định dành cho Bearer scheme**, không tự chuyển thành DPoP proof validator.

Nếu token có **cnf.jkt** do AS trả, RS cần kiểm:

1. DPoP proof JWT signature/JWK/algorithm.
2. Public key thumbprint khớp cnf.jkt.
3. Method **htm** và URI **htu** đúng request.
4. **ath** gắn proof với access token.
5. **iat/jti/nonce** và replay checks.
6. Token active, exp, audience, scope.
7. Domain authorization.

Không chỉ đổi scheme **DPoP** thành **Bearer** rồi bỏ qua ràng buộc khóa.

### 21.2. mTLS-bound token

Nếu token chứa **cnf.x5t#S256**, RS phải xác minh Client certificate trên kết nối tin cậy và đối chiếu thumbprint. Header Bearer riêng lẻ không chứng minh được Client sở hữu private key tương ứng.

### 21.3. DPoP proof qua proxy

Giá trị htu phụ thuộc URI mà Client thực sự gọi. Khi Gateway đổi host/scheme/path, verifier cần trusted external URI reconstruction; không tin raw X-Forwarded-* do Client tự đặt.

### 21.4. Key compromise

DPoP/mTLS giảm giá trị của token bị lộ riêng lẻ nhưng không chống khi attacker có cả token và private key. Cần key rotation/token revocation theo incident policy.

## 22. Logging và telemetry: không in Authorization

### 22.1. Anti-pattern

~~~java
String rawAuth = request.getHeader("Authorization");
logger.info("Incoming authorization={}", rawAuth);
~~~

Hoặc:

~~~java
logger.warn("Invalid token {}", rawToken);
~~~

Có thể phát tán credential qua SIEM/APM/error logs/support exports.

### 22.2. Safe structured event

~~~json
{
  "event": "bearer_authentication_attempt",
  "request_id": "req-d15b",
  "service": "orders-api",
  "route_template": "/orders/{id}",
  "token_transport": "authorization_header",
  "auth_result": "invalid_token",
  "http_status": 401,
  "duration_ms": 17
}
~~~

Không có raw token, token prefix, cookies hay full headers.

### 22.3. Chỉ ghi thông tin đủ chẩn đoán

- Request ID/trace ID độc lập token.
- HTTP method và route template.
- Result category: absent, malformed, invalid, insufficient_scope, AS_unavailable.
- Introspection latency.
- Cache hit/miss.
- Policy version, resource identity an toàn.

### 22.4. Những sinks phải kiểm soát

- Proxy/WAF access logs.
- Spring DEBUG/TRACE và HTTP client wire logs.
- APM spans và exception reporters.
- Tracing baggage.
- CI test outputs.
- Browser HAR và support attachments.
- Crash dumps/heap snapshots.
- SIEM search query history, alerts, tickets.

**Không thấy token trên dashboard không chứng minh raw agent buffers và export API đã sạch.**

### 22.5. Không log token khi validation thất bại

Một token invalid ở orders-api do sai audience có thể vẫn valid ở payments-api. Lộ raw token qua 401 logs vẫn là sự cố.

### 22.6. Không lấy token làm correlation ID

Không dùng token/prefix làm trace_id, metric label hay raw Redis cache key. Nếu thật sự cần fingerprint, dùng HMAC với key riêng, RBAC và retention giới hạn.

## 23. Threat model cho bước đọc Authorization

| Mối đe dọa | Ví dụ | Kiểm soát |
|---|---|---|
| Credential theft | Gateway log Authorization | Redact tại nguồn, TLS, RBAC |
| Token replay | AT bị sao chép và gọi lại | Aud/scope/exp, revocation, sender constraint |
| Duplicate header ambiguity | Proxy và RS chọn token khác | Reject ở trusted ingress |
| Parser normalization mismatch | Proxy tự sửa whitespace | End-to-end canonicalization tests |
| Token class confusion | Refresh token trình như AT | AS/RS token-type policy |
| Audience confusion | payments-api AT đến orders-api | Enforce audience |
| Header spoofing | Client gửi X-Role | Strip/overwrite và authenticated Gateway |
| AS unavailable | Introspection timeout | Bounded verified cache, fail closed |
| DoS | Hàng loạt token giả rất dài | Header limit, rate limit, AS capacity |
| CORS preflight broken | OPTIONS thiếu token bị chặn | CORS trước authentication |
| DPoP bypass | DPoP token thành Bearer | Proof validation, reject downgrade |
| Filter chain bypass | Route match chain không protected | Review SecurityFilterChain matchers |
| Excessive transport | Token in query/body | Disable alternatives |
| Secret disclosure | Error echo token | Safe error categories |

### 23.1. Attack tree

~~~mermaid
flowchart TD
    A["Abuse Bearer authentication path"] --> B["Steal credential"]
    A --> C["Confuse parsing boundaries"]
    A --> D["Bypass verification"]
    A --> E["Exploit authorized-but-overbroad token"]
    B --> B1["Logs / HAR / APM"]
    B --> B2["Network / leaked token"]
    C --> C1["Duplicate Authorization"]
    C --> C2["Conflicting token transports"]
    C --> C3["Forwarded header spoofing"]
    D --> D1["Fake principal from resolver"]
    D --> D2["AS outage fail-open"]
    E --> E1["Wrong audience accepted"]
    E --> E2["Missing scope or owner checks"]
    E --> E3["Stale cache after revoke"]
~~~

### 23.2. Phòng vệ nhiều lớp

- Validate HTTP transport tại ingress.
- Dùng Spring parser/filters phù hợp version.
- AS introspection qua TLS hoặc JWT decoder theo contract.
- Enforce token class/audience/expiration.
- Scope + object-level authorization.
- Bảo vệ logs/dumps/error messages.
- DPoP/mTLS proof validation nếu token sender-constrained.
- Integration tests trên đường request thật.

## 24. Case study: 401 vì Gateway bỏ Authorization header

### 24.1. Kiến trúc

~~~text
Browser SPA:
  GET https://api.example.vn/orders/123
  Authorization: Bearer <OPAQUE_ACCESS_TOKEN>

Gateway:
  /orders/** -> orders-api

Spring Resource Server:
  BearerTokenAuthenticationFilter
  DefaultBearerTokenResolver
  OpaqueTokenIntrospector
~~~

### 24.2. Triệu chứng

Client thấy:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer
~~~

AS introspection metrics không có request mới.

### 24.3. Kiểm tra từng boundary

1. Browser network/request capture xác nhận Client có gửi header (không chia sẻ raw token).
2. CORS preflight đi qua đúng không?
3. Gateway có strip/overwrite Authorization không?
4. TLS termination và upstream proxy có giữ nguyên value không?
5. Spring resolver thấy null, token hay parsing exception?
6. SecurityFilterChain nào xử lý route?
7. Có request introspection tới AS không?
8. 401 do no credentials hay invalid credentials?

### 24.4. Kết quả giả định

~~~text
Client: Authorization Bearer <TOKEN>
Gateway: drops Authorization
RS: getHeader("Authorization") == null
DefaultBearerTokenResolver.resolve(...) == null
Route requires authentication -> 401
~~~

Đây là **missing credential tại RS**, không chứng minh token expired hoặc AS trả active=false.

### 24.5. Sửa đúng

- Gateway forward Authorization trên kênh tin cậy.
- Không log header trong Gateway/RS.
- Test integration qua Gateway thật/staging.
- Kiểm tra direct-backend bypass.
- Nếu dùng delegated authentication tại Gateway, phải thiết kế trusted actor context riêng.

### 24.6. Sửa sai cần tránh

Không bật token query parameter chỉ để né Gateway stripping. Nó tạo thêm rủi ro browser/proxy/URL logs. Sửa policy forwarding tại đúng boundary.

## 25. Unit test DefaultBearerTokenResolver

Unit test giúp xác minh cú pháp Bearer và behavior **token / null / error** mà không phải gọi AS.

Ví dụ JUnit 5 với **MockHttpServletRequest**:

~~~java
import jakarta.servlet.http.HttpServletRequest;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.oauth2.core.OAuth2AuthenticationException;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;

import static org.junit.jupiter.api.Assertions.*;

class BearerTokenResolverTest {

    private final DefaultBearerTokenResolver resolver =
            new DefaultBearerTokenResolver();

    @Test
    void extractsBearerTokenFromAuthorization() {
        MockHttpServletRequest request =
            new MockHttpServletRequest("GET", "/orders/123");
        request.addHeader(
            HttpHeaders.AUTHORIZATION,
            "Bearer ExampleOpaqueTokenABC_123"
        );

        assertEquals(
            "ExampleOpaqueTokenABC_123",
            resolver.resolve(request)
        );
    }

    @Test
    void returnsNullWhenAuthorizationIsMissing() {
        MockHttpServletRequest request =
            new MockHttpServletRequest("GET", "/orders/123");

        assertNull(resolver.resolve(request));
    }

    @Test
    void doesNotTreatBasicAsBearer() {
        MockHttpServletRequest request =
            new MockHttpServletRequest("GET", "/orders/123");
        request.addHeader(
            HttpHeaders.AUTHORIZATION,
            "Basic dXNlcjpwYXNzd29yZA=="
        );

        assertNull(resolver.resolve(request));
    }

    @Test
    void rejectsBearerWithoutToken() {
        MockHttpServletRequest request =
            new MockHttpServletRequest("GET", "/orders/123");
        request.addHeader(HttpHeaders.AUTHORIZATION, "Bearer");

        assertThrows(
            OAuth2AuthenticationException.class,
            () -> resolver.resolve(request)
        );
    }
}
~~~

**Lưu ý phiên bản:** Test hành vi parser cần chạy trên đúng dependency version; exception/error code cho những cú pháp malformed đặc biệt có thể khác khi thư viện thay đổi. Đừng suy rộng một case thành tất cả khoảng trắng hoặc các proxy.

### 25.1. Test header scheme casing

~~~java
@Test
void bearerSchemeIsCaseInsensitive() {
    MockHttpServletRequest request =
        new MockHttpServletRequest("GET", "/orders/123");

    request.addHeader(
        HttpHeaders.AUTHORIZATION,
        "bEaReR AbCdEf123"
    );

    assertEquals("AbCdEf123", resolver.resolve(request));
}
~~~

Token vẫn giữ **AbCdEf123**, không được lowercase thành abcdef123.

### 25.2. Test query transport mặc định bị tắt

~~~java
@Test
void queryTokenIsIgnoredByDefault() {
    MockHttpServletRequest request =
        new MockHttpServletRequest("GET", "/orders/123");
    request.setParameter("access_token", "queryToken123");

    assertNull(resolver.resolve(request));
}
~~~

Không đặt query raw token trong URL production để test; dùng dữ liệu giả không có quyền OAuth.

### 25.3. Test form body transport mặc định bị tắt

~~~java
@Test
void formTokenIsIgnoredByDefault() {
    MockHttpServletRequest request =
        new MockHttpServletRequest("POST", "/orders/query");
    request.setContentType("application/x-www-form-urlencoded");
    request.setParameter("access_token", "formToken123");

    assertNull(resolver.resolve(request));
}
~~~

Chỉ kiểm mặc định của resolver; với Servlet requests thật, form parsing còn phụ thuộc filter/container và content type.

### 25.4. Test custom resolver reject duplicate headers

~~~java
@Test
void rejectsDuplicatedAuthorizationHeaders() {
    MockHttpServletRequest request =
        new MockHttpServletRequest("GET", "/orders/123");
    request.addHeader(HttpHeaders.AUTHORIZATION, "Bearer first123");
    request.addHeader(HttpHeaders.AUTHORIZATION, "Bearer second456");

    BearerTokenResolver resolver =
        new DuplicateRejectingBearerTokenResolver();

    assertThrows(
        OAuth2AuthenticationException.class,
        () -> resolver.resolve(request)
    );
}
~~~

Đây là test Servlet-level; **không thay test qua Gateway** vì một proxy có thể biến duplicate fields trước khi chúng đến MockHttpServletRequest.

### 25.5. Test không sửa value

~~~text
Input:  Authorization: Bearer AbCd123
Output: AbCd123

Không được:
  abcd123
  AbCd
  URL-encoded hoặc Base64-decoded theo suy đoán
~~~

Nếu Client gửi giá trị đã bị đổi, token may không khớp lookup ở AS dù người dùng tưởng credentials đúng.

## 26. MockMvc: test helper khác test Authorization header thật

Spring Security Test có helper:

~~~java
SecurityMockMvcRequestPostProcessors.opaqueToken()
~~~

Helper này tiện cho tests về controller, principal và authorities, **nhưng có thể trực tiếp thiết lập test Authentication/SecurityContext**, không đi qua đường **DefaultBearerTokenResolver → OpaqueTokenIntrospector thật**.

### 26.1. Test helper không kiểm parser

~~~java
mvc.perform(get("/orders/123")
    .with(opaqueToken()
        .authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read")
        )
    ))
    .andExpect(status().isOk());
~~~

Test này xác minh route policy khi đã có test principal. Nó **không chứng minh** một HTTP Authorization header thật được đọc và introspect.

### 26.2. Test đúng đường đọc header

Muốn chứng minh filter thấy header, gửi request:

~~~java
mvc.perform(get("/test/me")
        .header(HttpHeaders.AUTHORIZATION,
                "Bearer TEST_ONLY_OPAQUE_TOKEN"))
    .andExpect(status().isOk());
~~~

Phải cấu hình **SecurityFilterChain thật** trong test và một **OpaqueTokenIntrospector test-only** trả verified-like principal cho đúng synthetic token.

### 26.3. Ví dụ test có mock introspector ở test context

Ví dụ dưới đây dành cho dự án hỗ trợ **@MockitoBean** của Spring Test mới. Các dòng Spring Boot cũ có thể dùng annotation/cách override khác. Test giả định đã có endpoint **GET /test/me** trả 200 nếu authenticated và cấu hình đúng SecurityFilterChain.

~~~java
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import static org.mockito.BDDMockito.given;
import static org.mockito.Mockito.verify;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class BearerHeaderIntegrationTest {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    OpaqueTokenIntrospector introspector;

    @Test
    void filterPassesExactBearerValueToIntrospector() throws Exception {
        given(introspector.introspect("TEST_ONLY_OPAQUE_TOKEN"))
            .willReturn(new DefaultOAuth2AuthenticatedPrincipal(
                "test-actor",
                Map.of("sub", "test-actor"),
                List.of(new SimpleGrantedAuthority("SCOPE_orders:read"))
            ));

        mvc.perform(get("/test/me")
                .header(
                    HttpHeaders.AUTHORIZATION,
                    "Bearer TEST_ONLY_OPAQUE_TOKEN"
                ))
            .andExpect(status().isOk());

        verify(introspector).introspect("TEST_ONLY_OPAQUE_TOKEN");
    }
}
~~~

**Quan trọng:** Đây là test filter + parser integration với **mock Introspector**. Nó không xác minh HTTP introspection tới AS hay token thực sự được cấp. Test AS thực/stub HTTP nằm ở lớp tiếp theo.

### 26.4. Test không có header

~~~java
@Test
void protectedRouteWithoutBearerIsUnauthorized() throws Exception {
    mvc.perform(get("/test/me"))
        .andExpect(status().isUnauthorized());
}
~~~

Nếu route được cấu hình permitAll thì không thể dùng kỳ vọng này. Test phải gắn với security policy thật.

### 26.5. Test Basic trong Bearer-only API

~~~java
@Test
void bearerOnlyApiDoesNotAcceptBasic() throws Exception {
    mvc.perform(get("/test/me")
            .header(HttpHeaders.AUTHORIZATION, "Basic dGVzdDp0ZXN0"))
        .andExpect(status().isUnauthorized());
}
~~~

Test đúng khi **không bật HTTP Basic hoặc cơ chế auth khác** cho route. Nếu cả Basic lẫn Bearer được cấu hình, kỳ vọng phải khác theo policy.

### 26.6. Test invalid token từ introspector

~~~java
@Test
void invalidOpaqueTokenIsRejected() throws Exception {
    given(introspector.introspect("INVALID_TEST_TOKEN"))
        .willThrow(new BadOpaqueTokenException("inactive"));

    mvc.perform(get("/test/me")
            .header(
                HttpHeaders.AUTHORIZATION,
                "Bearer INVALID_TEST_TOKEN"
            ))
        .andExpect(status().isUnauthorized());
}
~~~

Bổ sung import BadOpaqueTokenException và chỉ áp dụng trên test context. Không trả raw token hoặc full AS details trong error responses.

## 27. Kiểm thử HTTP introspection với AS stub

Test header extraction mới xác nhận parser có làm việc. Vẫn cần test Spring Resource Server thực sự **gửi đúng token tới AS**.

### 27.1. Một AS stub response active=true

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

Mốc exp trong ví dụ **cố định và chỉ minh họa**. Khi viết tests chạy lâu dài, tạo exp từ test Clock để tránh giá trị trở thành quá khứ.

### 27.2. Trường hợp active=false

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

Đường test cần xác nhận:

- BearerTokenResolver trích token.
- Introspector gửi request có token.
- AS trả active=false.
- Không tạo trusted principal.
- Protected route bị từ chối.
- Không log raw token.

### 27.3. Các lỗi AS khác nhau

| AS/HTTP result | Ý nghĩa | Kỳ vọng |
|---|---|---|
| 200 active=true | Token active tại AS | Kiểm tiếp audience/exp/scope |
| 200 active=false | Token inactive/không được AS tiết lộ | Không authenticates |
| 401/403 từ AS introspection | RS caller sai hoặc không đủ quyền | Không chấp nhận token, cảnh báo cấu hình |
| 500/timeout | AS/unavailable | Fail closed, phân loại hạ tầng |
| TLS certificate invalid | Endpoint không đáng tin | Dừng introspection |
| Malformed JSON | Không parse/verify tin cậy | Không tạo principal |
| Missing active | Response không đúng hợp đồng | Reject |
| Scope/aud/exp thiếu | Tùy AS–RS contract; nếu bắt buộc thì reject | Fail closed theo policy |

### 27.4. Đừng để stub AS luôn active=true

Nếu mock AS luôn trả thành công cho mọi token, test không kiểm sai audience, revoke hoặc unknown tokens. Nên có fixtures positive và negative cho từng policy.

### 27.5. Proxy integration tests quan trọng không kém

Test phải chạy qua Gateway/ingress khi kiểm:

- Authorization forward đúng.
- Duplicate header handling.
- HTTP/2 → HTTP/1.1 translation.
- CORS preflight.
- TLS termination/Backend TLS.
- Raw token không xuất hiện trong logs.

### 27.6. Chống test phát tán credential

Dùng **TEST_ONLY_...** synthetic tokens hoặc AS staging có quyền thấp. Không đưa access token production vào fixture, CI command, snapshot hay issue tracker.

## 28. Tình huống thứ hai: token đúng cú pháp nhưng sai audience

### 28.1. Request

~~~http
GET /orders/123 HTTP/1.1
Authorization: Bearer <TOKEN_FOR_PAYMENTS_API>
~~~

Resolver trả token string thành công. AS introspection có thể trả:

~~~json
{
  "active": true,
  "aud": ["payments-api"],
  "scope": "payments:read",
  "exp": 1893489300
}
~~~

### 28.2. Điều gì không được làm?

Không được lấy **active=true** làm điều kiện duy nhất để cho phép orders-api truy cập đơn hàng.

### 28.3. Xử lý đúng

- Resource audience validation từ AS caller context hoặc RS policy.
- Reject token không thuộc orders-api.
- Không ánh xạ scope payments:read thành orders:read.
- Không tạo trusted principal cho token sai resource theo policy.
- Không log raw token dù bị từ chối.

### 28.4. Bài học

**Bearer header parser chỉ biết credential được trình bằng cách nào**, không biết credential thuộc Resource API nào. Audience nằm ở **xác minh token/authorization**, không ở string parsing.

## 29. Tình huống thứ ba: 401 hay 403 khi scope thiếu?

### 29.1. Token valid

AS:

~~~json
{
  "active": true,
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"]
}
~~~

Client gọi:

~~~http
POST /orders HTTP/1.1
Authorization: Bearer <VALID_READ_ONLY_TOKEN>
Content-Type: application/json

{"item_id": "sku-123", "quantity": 1}
~~~

### 29.2. Filter thành công nhưng authorization thất bại

- Resolver đọc Bearer token.
- Introspector xác minh active=true.
- Principal có authority **SCOPE_orders:read**.
- Route/method policy yêu cầu **SCOPE_orders:write**.
- Trả **403** hoặc error tương ứng với insufficient_scope trong Bearer profile.

Không gọi đây là “không đọc được Authorization header” hay “token hết hạn”.

### 29.3. Nếu có đủ scope vẫn phải xét ownership

Một Client có orders:write có thể chỉ được sửa đơn hàng của chính họ/tenant. Domain policy kiểm object authorization độc lập.

### 29.4. Error description nên tối thiểu

Không phản hồi raw token, RS introspection credential, đầy đủ claims hay dữ liệu tenant nội bộ. Chỉ trả mã lỗi phù hợp và request ID.

## 30. Chẩn đoán sự cố theo từng lớp

Một bảng phân luồng debug:

| Hiện tượng | Khả năng | Bước kiểm tra an toàn |
|---|---|---|
| Browser báo CORS error | Preflight không được phép | OPTIONS, Origin, allowed headers/methods |
| 401, không có introspection call | Header mất/không được resolve | Gateway forwarding, filter chain |
| 401, AS trả active=false | Token invalid/revoked | Issuer, exp, token class; không log raw token |
| 401, malformed header | Bearer syntax không đúng | Parser/casing/whitespace, error code |
| 401, Client gửi Basic | API chỉ nhận Bearer | Client authentication scheme |
| 401, token qua query | Query disabled | Client dùng Authorization header |
| 401, token qua form body | Form token disabled | Client dùng Authorization header |
| 403, token active | Scope hoặc domain rule thiếu | Authorities, ownership/tenant |
| 500/503, AS timeout | Dependency unavailable | AS availability, timeout, circuit breaker |
| Authentication khác giữa Gateway và RS | Header/identity mismatch | Canonicalization, duplicated header policy |
| DPoP token bị reject | Sai scheme/proof/key binding | RFC 9449 validation, htu/htm/ath |
| mTLS token bị reject | Certificate không khớp | TLS client certificate/cnf checks |
| Sau revocation vẫn tạm được chấp nhận | Positive introspection cache stale | TTL, invalidation, budget |
| Login thành công nhưng API không được | Client token acquisition khác RS authz | Scope/audience/token_type |
| Controller không thấy principal | Filter chain/context mismatch | SecurityContext, MVC/WebFlux injection |

### 30.1. Những thông số logging an toàn

~~~text
request_id
trace_id
service_id
method
route_template
status_code
token_transport_present (boolean)
authentication_outcome
error_category
introspection_latency_ms
cache_hit
policy_version
~~~

Không log raw header, token prefix/suffix, complete request body hoặc full Authentication object.

### 30.2. Mô hình phân loại lỗi

~~~mermaid
flowchart TD
    A["HTTP request đến RS"] --> B{"Có Bearer header?"}
    B -->|"Không"| C["Không có Bearer principal"]
    C --> D{"Route yêu cầu auth?"}
    D -->|"Không"| E["Public request"]
    D -->|"Có"| F["401 challenge"]
    B -->|"Có"| G{"Parser hợp lệ?"}
    G -->|"Không"| H["Authentication error"]
    G -->|"Có"| I["AS introspection / verified cache"]
    I --> J{"Đã xác minh token?"}
    J -->|"Không: invalid"| K["401 invalid_token"]
    J -->|"Không: AS outage"| L["Fail closed / infrastructure response"]
    J -->|"Có"| M{"Aud, scope, domain checks?"}
    M -->|"Không"| N["Reject / 403 theo nguyên nhân"]
    M -->|"Có"| O["Allow operation"]
~~~

Sơ đồ rút gọn: sai audience có thể bị từ chối ở authentication boundary trước các kiểm tra scope; status cụ thể cần policy nhất quán.

### 30.3. Một lỗi Client không nhất thiết là lỗi AS

Nếu Header không đến RS, AS chưa hề được hỏi. Không dành thời gian tìm “AS token hết hạn” khi bước parsing/forwarding chưa thành công. Dùng metrics phân tầng để định vị.

## 31. Ma trận kiểm thử bảo vệ Bearer Authorization header

| Kịch bản | Kết quả mong đợi |
|---|---|
| Authorization: Bearer token hợp cú pháp | Resolver trích token nguyên giá trị |
| authorization tên field viết thường | Parser vẫn nhận |
| BEARER scheme hoa toàn bộ | Nhận scheme theo HTTP semantics |
| Token value hoa/thường lẫn lộn | Không thay case |
| Không có Authorization | Resolver trả null |
| Chỉ có Bearer không token | Parsing error |
| Authorization: Basic | Không bị coi là Bearer |
| Authorization: Digest | Không bị coi là Bearer |
| Authorization: DPoP | Không tự coi là Bearer |
| Authorization token có dấu -._~+/= | Parser xử lý theo supported grammar |
| Header token chứa khoảng trắng nội bộ | Reject malformed |
| Header token có CR/LF | HTTP parser reject hoặc security boundary từ chối |
| Header trùng hai giá trị | Reject tại trusted boundary |
| Proxy gộp hai Authorization fields | Reject combined malformed value |
| Gateway lấy token cuối, RS lấy đầu | Test phát hiện normalization mismatch |
| Header quá dài | Edge/server từ chối có giới hạn |
| Token ở URL query, không có header | Không accepted theo default |
| Token trong form body, không có header | Không accepted theo default |
| Header và query cùng có token | Reject/không chấp nhận kênh thứ hai theo policy |
| Client đưa token trong JSON body | Không tự lấy để authenticate |
| Opaque token có dấu chấm | Không tự coi là JWT |
| JWT token trong Bearer header | Verification path theo cấu hình RS |
| Refresh token trình như AT | AS/RS từ chối token class |
| ID token trình như AT | AS/RS từ chối profile |
| AS trả active=false | Không tạo principal |
| AS HTTP 401 vì RS credential sai | Không fail open |
| AS HTTP 500 hoặc timeout | Không tự xác thực token |
| AS TLS invalid | Không tin response |
| Token active nhưng aud sai | Reject |
| Token đúng aud nhưng scope thiếu | Deny protected operation |
| Token đúng scope nhưng tenant sai | Deny object access |
| Token vừa bị revoke nhưng cache cũ | Stale window trong budget |
| Cache key dùng raw token | Security review phải từ chối |
| DPoP token thiếu proof | Không downgrade Bearer |
| DPoP proof jti replay | Reject theo RFC 9449 |
| mTLS token sai Client certificate | Reject |
| CORS OPTIONS không Authorization | Preflight được xử lý theo CORS policy |
| Actual CORS request gửi Authorization | Đi qua Bearer filter |
| Gateway strip Authorization | 401 missing Bearer và alert config |
| Gateway spoofed X-User-Id | Không tạo trusted principal |
| WebFlux dùng Servlet resolver | Test/config review phát hiện |
| MockMvc opaqueToken helper | Test authz, không coi là parser test |
| MockMvc raw Authorization header | Resolver + Introspector mock được gọi |
| AS integration active=false | 401 và không có principal |
| Debug HTTP 401 | Không ghi raw token |
| Proxy access logs | Không ghi Authorization |
| Error reporter capture request | Không ghi credential |
| Browser HAR support export | Sanitize trước chia sẻ |
| SecurityFilterChain matcher trùng | Không bypass protected chain |
| Token-bearing request rate flood | Rate/concurrency/AS budget giới hạn |

### 31.1. Kiểm thử end-to-end nên có nhiều cấp

~~~text
Unit:
  DefaultBearerTokenResolver
  Strict custom resolver
  Malformed/duplicate headers

Spring integration:
  MockMvc + real SecurityFilterChain + raw header
  Mock introspector that verifies exact passed token

AS integration:
  Test AS/stub HTTP introspection
  Invalid, expired, revoked, wrong audience
  AS outage, RS credential invalid

Infrastructure:
  Gateway, load balancer, CORS
  HTTP/2 -> HTTP/1.1, duplicate header policy
  Log redaction and resource limits
~~~

### 31.2. Không dùng production secrets làm fixtures

Dùng test-only strings và AS staging tokens có quyền thấp. Không đưa access token thật vào CI logs, screenshots, fixtures, HTTP traffic captures hoặc test reports.

## 32. Checklist trước khi triển khai

- [ ] Hiểu Authorization là request header và WWW-Authenticate là response header.
- [ ] Dùng Bearer scheme với access token đúng cú pháp.
- [ ] Token value được giữ nguyên case và encoding.
- [ ] Không tự “repair” malformed Authorization.
- [ ] Spring Security dùng BearerTokenAuthenticationFilter và resolver chuẩn.
- [ ] Phân biệt resolve token với verify token.
- [ ] Có OpaqueTokenIntrospector/AS introspection đáng tin cậy.
- [ ] Client dùng Authorization header trên HTTPS, không dùng query.
- [ ] Form/query token transport bị tắt trừ khi có lý do chính đáng.
- [ ] Không nhận nhiều kênh mang access token trong cùng request.
- [ ] Duplicate Authorization được xử lý nhất quán tại ingress.
- [ ] Header size/rate/concurrency limits được cấu hình.
- [ ] Gateway forward header đúng nguyên giá trị khi RS tự introspect.
- [ ] Backend chỉ nhận trusted Gateway nếu dùng delegated auth.
- [ ] Không tin X-Role, X-User-Id do Client gửi.
- [ ] CORS preflight OPTIONS được xử lý không yêu cầu token không phù hợp.
- [ ] CORS allowedOrigins/methods/headers theo policy.
- [ ] Spring Security filter-chain matchers bảo vệ đúng endpoints.
- [ ] Không lẫn MVC Servlet resolver với WebFlux converter.
- [ ] Không dùng refresh/ID token như access token.
- [ ] AS xác thực và phân quyền introspection caller.
- [ ] Token class, audience và expiration được kiểm tra theo AS–RS contract.
- [ ] Scope được map thành authorities rồi kiểm tra theo route/action.
- [ ] Tenant/record ownership được kiểm tra ở domain layer.
- [ ] Cache active=true không vượt expiration/revocation budget.
- [ ] AS outage không làm hệ thống fail open.
- [ ] DPoP/mTLS sender constraints được kiểm tra đúng.
- [ ] Không hạ DPoP-bound token xuống Bearer khi thiếu proof.
- [ ] Không log raw Authorization, token, Client secret hoặc DPoP proof.
- [ ] Error responses không echo token và không lộ internal secrets.
- [ ] Unit test resolver có cases missing, Basic, malformed và case-insensitive.
- [ ] MockMvc test gửi raw Authorization qua filter chain.
- [ ] MockMvc opaqueToken() chỉ dùng để kiểm controller/authorities.
- [ ] AS integration tests có active=false, timeout, revoked, sai aud.
- [ ] Test qua proxy thật cho duplicate, forwarding và CORS.
- [ ] Xem Javadoc API đúng Spring Security BOM/version.

## 33. Câu hỏi ôn tập

1. Authorization header trong OAuth Bearer có cú pháp cơ bản nào?
2. Tên Authorization header có phân biệt hoa/thường không?
3. Authentication scheme Bearer có phân biệt hoa/thường không?
4. Token value có thể bị lower-case để tiện so sánh không?
5. Bearer header cho biết token là opaque hay JWT không?
6. Vì sao parser đọc được token chưa chứng minh token hợp lệ?
7. BearerTokenAuthenticationFilter thuộc bước nào của security pipeline?
8. DefaultBearerTokenResolver làm gì?
9. Khác biệt giữa resolver trả null và ném exception?
10. Header Basic có được coi là Bearer token không?
11. Vì sao duplicate Authorization headers nguy hiểm?
12. Có thể dựa vào getHeader để phát hiện tất cả duplicate headers không?
13. DefaultBearerTokenResolver mặc định có đọc query access_token không?
14. Vì sao query token nguy hiểm hơn Authorization header?
15. Khi có header và body tokens khác nhau, cần làm gì?
16. Token có dấu chấm có buộc phải đi qua JwtDecoder không?
17. Refresh token đặt trong Bearer header có tự thành access token không?
18. OpaqueTokenIntrospector làm gì sau bước resolve?
19. Introspection request có hai loại credential gì?
20. active=true có đủ cho mọi audience không?
21. Scope và domain ownership khác nhau ra sao?
22. Khi AS timeout, có được tự cấp principal không?
23. WWW-Authenticate khác Authorization như thế nào?
24. 401 invalid_token khác 403 insufficient_scope ra sao?
25. Vì sao browser preflight OPTIONS không cần tự mang Bearer token?
26. CORS allowed origin có chứng minh identity user không?
27. Gateway có thể khiến RS đọc thiếu Authorization bằng cách nào?
28. Nếu Gateway tự xác thực thì phải bảo vệ backend trust boundary ra sao?
29. WebFlux sử dụng converter nào thay cho DefaultBearerTokenResolver?
30. DPoP token có thể được xác minh chỉ bằng Bearer parser không?
31. Test MockMvc opaqueToken() có kiểm tra header parsing không?
32. Làm thế nào test đúng resolver và Introspector nhận raw token?
33. Vì sao logs khi 401 vẫn không được in Authorization?
34. Vì sao token hết hạn hoặc revoked vẫn có thể ảnh hưởng RS cache?
35. Những kiểm thử nào cần chạy qua Gateway/proxy thực?

**Ghi nhớ:** Trong Spring Security, **đọc Authorization header** là nhiệm vụ trích xuất Bearer credential bằng **BearerTokenAuthenticationFilter/BearerTokenResolver**, **không phải** bước chứng minh token hợp lệ. Với **opaque access token**, RS phải tiếp tục kiểm tra token bằng **OpaqueTokenIntrospector/Authorization Server**, sau đó xét **audience, expiration, revocation, scope, tenant và ownership**. Nên dùng **Authorization: Bearer ... qua HTTPS**, giữ nguyên token value, từ chối các biểu diễn header mơ hồ, không bật query/form transport khi không thật sự cần, bảo vệ Gateway/CORS và không log raw token. Đối với DPoP/mTLS-bound tokens, phải có sender-proof validation riêng. Test helper tạo principal không thay test filter đọc HTTP header thật.

## Tài liệu chính thức và tiêu chuẩn

- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Authorization Bearer, các phương thức truyền token, error code và WWW-Authenticate.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP field names, Authorization và WWW-Authenticate semantics.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active, token metadata và caller authentication.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth roles, access token, Client/RS/AS.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): vô hiệu hóa token trước expiration.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): hạn chế token theo Resource Server/audience.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP Authorization scheme và proof binding.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS-bound token và chứng thư.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): khuyến nghị bảo mật OAuth hiện đại.
- [Spring Security — Servlet OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): cấu hình introspection Resource Server.
- [Spring Security — BearerTokenAuthenticationFilter Java API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/authentication/BearerTokenAuthenticationFilter.html): filter Bearer authentication.
- [Spring Security — DefaultBearerTokenResolver Java API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/DefaultBearerTokenResolver.html): resolver và cấu hình header/query/form.
- [Spring Security — BearerTokenResolver Java API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/BearerTokenResolver.html): hợp đồng resolve(HttpServletRequest).
- [Spring Security — OpaqueTokenIntrospector Java API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): xác minh token và trả principal.
- [Spring Security — Testing OAuth 2.0 Resource Server](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): MockMvc opaqueToken() và test authorities.
- [Spring Security — Reactive OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): WebFlux and ReactiveOpaqueTokenIntrospector.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): không đưa credential vào logs/traces/diagnostics.

**Lưu ý phiên bản:** Cú pháp DSL, package Servlet dùng **jakarta.servlet** và các annotation test như **@MockitoBean** phụ thuộc Spring Boot/Spring Security/Spring Framework version. Ví dụ Java mang tính minh họa theo hệ Spring hiện đại; phải đối chiếu Javadoc và BOM thực tế trước khi copy vào production. Các test helper có thể bypass đường token extraction, nên test raw Authorization + SecurityFilterChain + HTTP introspection riêng là cần thiết.
