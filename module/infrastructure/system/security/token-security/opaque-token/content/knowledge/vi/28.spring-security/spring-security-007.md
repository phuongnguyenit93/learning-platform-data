# OAuth2AuthenticatedPrincipal trong Spring Security và Resource Server dùng opaque token

> **Chương:** Spring Security  
> **Chủ đề:** OAuth2AuthenticatedPrincipal  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Mục tiêu:** Hiểu đúng vai trò của interface **OAuth2AuthenticatedPrincipal** trong Spring Security, cách nó được tạo từ **opaque access token introspection**, cách đọc **name, attributes, authorities**, dùng trong **BearerTokenAuthentication, SecurityContext, Controller và method security**, cũng như cách xây dựng/customize **DefaultOAuth2AuthenticatedPrincipal** mà không làm yếu kiểm tra **active, audience, scope, expiration, revocation, sender constraint** và tính an toàn khi cache. Nội dung hướng tới Spring Security 6.x–7.x với ví dụ Java Servlet Resource Server, có phân biệt Reactive/WebFlux và thay đổi API giữa phiên bản.

## 1. OAuth2AuthenticatedPrincipal là gì?

**OAuth2AuthenticatedPrincipal** là interface của Spring Security mô tả **principal đã được xác thực gắn với một OAuth 2.0 token**. Nó cung cấp thông tin về principal và các quyền để các thành phần của ứng dụng đưa ra quyết định ủy quyền.

Tên đầy đủ:

~~~java
org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal
~~~

Trong cấu hình **OAuth 2.0 Resource Server sử dụng opaque token**, luồng điển hình là:

~~~text
HTTP request:
  Authorization: Bearer <OPAQUE_ACCESS_TOKEN>

Spring Security:
  đọc Bearer token
  -> gọi OpaqueTokenIntrospector
  -> introspect/verify token qua Authorization Server
  -> nhận OAuth2AuthenticatedPrincipal
  -> tạo Authentication, thường BearerTokenAuthentication
  -> đặt Authentication vào SecurityContext
  -> áp authority và chính sách quyền
  -> Controller/Service đọc principal theo nhu cầu
~~~

**Điểm quan trọng nhất:** principal **không phải chuỗi access token**, không phải Authorization Server, và **không tự xác minh token**. Nó là **kết quả đã được xác minh và ánh xạ** mà ứng dụng sử dụng sau quá trình authentication. <small>Khái niệm này khác hẳn JWT payload được Client tự gửi mà chưa kiểm tra chữ ký.</small>

### 1.1. Ví dụ ngắn

Giả sử AS trả introspection:

~~~json
{
  "active": true,
  "sub": "user-42",
  "client_id": "order-web",
  "scope": "orders:read orders:write",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

Sau khi kiểm tra token theo hợp đồng an toàn, Spring Security có thể tạo một **OAuth2AuthenticatedPrincipal** biểu diễn:

~~~text
name:        user-42
attributes:  sub=user-42, client_id=order-web,
             scope, aud, exp, ...
authorities: SCOPE_orders:read, SCOPE_orders:write
~~~

Tại Controller:

~~~java
@GetMapping("/whoami")
Map<String, Object> whoami(
        @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {
    return Map.of("subject", principal.getName());
}
~~~

Ví dụ cố ý trả về **một field tối thiểu**; không trả nguyên principal hoặc token attributes ra phía Client.

## 2. Hợp đồng interface: ba loại thông tin

Theo Java API của Spring Security, interface này mở rộng **AuthenticatedPrincipal** và có các phương thức chính:

~~~java
// Diễn giải chữ ký API, không phải định nghĩa source đầy đủ.
public interface OAuth2AuthenticatedPrincipal extends AuthenticatedPrincipal {
    Map<String, Object> getAttributes();
    Collection<? extends GrantedAuthority> getAuthorities();

    default <A> A getAttribute(String name) {
        // Truy xuất thuộc tính được ánh xạ.
        return null; // PSEUDOCODE: thực tế đọc từ getAttributes()
    }

    // Kế thừa từ AuthenticatedPrincipal:
    // String getName();
}
~~~

Bốn cách đọc:

| API | Giá trị | Dùng để làm gì? |
|---|---|---|
| **getName()** | String tên principal đã ánh xạ | Nhận diện subject ở mức ứng dụng |
| **getAttributes()** | Map String → Object | Đọc claims/metadata đã được Introspector xác minh |
| **getAttribute(name)** | Generic value theo key, có thể null | Đọc một claim như sub, client_id |
| **getAuthorities()** | Collection GrantedAuthority | Biểu diễn quyền đã được chuẩn hóa để Spring authorization kiểm tra |

**Đây là interface dữ liệu**, không có phương thức **introspect**, **revoke**, **validateSignature**, **validateAudience** hoặc **refreshToken**.

### 2.1. Các import

~~~java
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
~~~

Không nhầm package **oauth2.core** với **oauth2.server.resource.introspection**, nơi định nghĩa OpaqueTokenIntrospector.

### 2.2. Vì sao interface dùng Map<String, Object>?

Một introspection response có thể chứa:

- **sub**: subject (thường String).
- **client_id**: OAuth Client ID.
- **scope**: chuỗi scope trong RFC response; thư viện có thể normalize thành collection.
- **aud**: audience, có thể String hoặc danh sách tùy response/mapper.
- **exp/iat/nbf**: mốc thời gian dưới dạng Number/Instant tùy lớp ánh xạ.
- **cnf**: confirmation metadata khi dùng sender-constrained token.
- **Custom claims**: tenant_id, roles... khi AS và RS có hợp đồng tin cậy.

Map cho phép mở rộng, nhưng **không bảo đảm mọi key tồn tại hoặc có đúng Java type bạn suy đoán**. Vì vậy cần validate schema và dùng accessor có kiểm soát.

## 3. Phân biệt principal, raw token, Authentication và SecurityContext

| Khái niệm | Ví dụ lớp/đối tượng | Trách nhiệm |
|---|---|---|
| **Raw opaque access token** | Chuỗi trong HTTP Authorization | Credential được Client trình |
| **OpaqueTokenIntrospector** | Interface có introspect(String token) | Xác minh token, trả principal hoặc thất bại |
| **OAuth2AuthenticatedPrincipal** | Interface đã học | Chứa name, attributes, authorities |
| **DefaultOAuth2AuthenticatedPrincipal** | Lớp triển khai phổ biến | Đóng gói các giá trị principal |
| **BearerTokenAuthentication** | Authentication kết quả Resource Server opaque | Giữ principal, authorities, token context |
| **SecurityContext** | SecurityContextHolder | Giữ Authentication của ngữ cảnh yêu cầu |
| **AuthorizationManager/method security** | hasAuthority, hasScope, policy domain | Quyết định thao tác có được phép không |

### 3.1. Principal không phải Authentication

Một **Authentication** có thêm:

~~~text
getPrincipal()
getAuthorities()
getCredentials()
getDetails()
isAuthenticated()
getName()
~~~

**OAuth2AuthenticatedPrincipal** chỉ là giá trị phía sau **Authentication#getPrincipal()** trong luồng tương ứng. Không được cast toàn bộ Authentication thành OAuth2AuthenticatedPrincipal.

### 3.2. Principal không mặc định là OAuth2User

**OAuth2User** và **OidcUser** là các interface có quan hệ với OAuth2AuthenticatedPrincipal, thường gặp trong OAuth2 Login/OIDC. Nhưng **Resource Server xử lý opaque token** không mặc định trả **DefaultOAuth2User** hoặc **OidcUser**.

Không viết:

~~~java
// Sai giả định nếu đang dùng Resource Server opaque token:
DefaultOAuth2User user =
        (DefaultOAuth2User) authentication.getPrincipal();
~~~

Thay bằng contract:

~~~java
OAuth2AuthenticatedPrincipal principal =
        (OAuth2AuthenticatedPrincipal) authentication.getPrincipal();
~~~

Hoặc tốt hơn, dùng **@AuthenticationPrincipal** để Spring inject nếu đúng authentication type.

### 3.3. Principal không phải Jwt

Trong Resource Server cấu hình **JWT**, một Authentication có thể là **JwtAuthenticationToken**, principal điển hình là **Jwt**. Với **opaque introspection**, Authentication mặc định là **BearerTokenAuthentication**, principal là **OAuth2AuthenticatedPrincipal**.

| Cơ chế | Thành phần xác minh | Principal mặc định |
|---|---|---|
| JWT resource server | JwtDecoder/validators | Jwt |
| Opaque resource server | OpaqueTokenIntrospector | OAuth2AuthenticatedPrincipal |
| OAuth2 Login | OAuth2UserService | OAuth2User |
| OpenID Connect Login | OidcUserService | OidcUser |

Một JWT access token có thể **được xử lý qua introspection** nếu ứng dụng chọn opaque-token path, nhưng đừng hiểu rằng “token chứa dấu chấm thì principal là Jwt”. **Cấu hình xác minh quyết định pipeline**, không phải chỉ hình thức chuỗi.

## 4. Luồng tạo principal từ introspection

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant F as Spring Security Filter
    participant I as OpaqueTokenIntrospector
    participant A as Authorization Server
    participant S as SecurityContext
    participant R as Controller / Service

    C->>F: Authorization: Bearer opaque-token
    F->>I: introspect(rawToken)
    I->>A: HTTPS introspection + RS authentication
    A-->>I: active, sub, scope, aud, exp...
    I->>I: Token verified; map claims/authorities
    I-->>F: OAuth2AuthenticatedPrincipal
    F->>S: BearerTokenAuthentication
    F->>R: Tiếp tục filter chain
    R->>S: Đọc Authentication/principal
    S-->>R: Principal và authorities
    R->>R: Scope + ownership/tenant policy
    R-->>C: HTTP response khi được phép
~~~

Trong thực tế, provider/converter/filters có thể khác theo phiên bản Spring Security hoặc custom configuration; sơ đồ trên minh họa **trách nhiệm**.

### 4.1. AS là nguồn của active

[OAuth 2.0 Token Introspection — RFC 7662](https://www.rfc-editor.org/rfc/rfc7662) mô tả endpoint trả trạng thái token:

~~~json
{
  "active": true,
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

Khi AS trả **active=false**, introspector không được phát sinh một principal được tin cậy từ raw token đó.

### 4.2. Khi introspection thất bại

Ví dụ:

- Token không tồn tại hoặc bị revoke.
- Token hết hạn theo policy AS.
- Introspection caller không được xác thực.
- AS trả HTTP 500 hoặc timeout.
- TLS connection tới AS không đáng tin.

Những trường hợp này **không đồng nghĩa**. Library có thể ném exception khác nhau; vận hành phải phân biệt **token invalid** với **AS infrastructure unavailable**. Không được tự tạo principal có quyền khi không xác minh được token.

### 4.3. token_type_hint không phải bằng chứng

Một introspection request có thể gửi:

~~~text
token_type_hint=access_token
~~~

Đây chỉ là gợi ý theo RFC 7662. Không được xem hint đó là xác minh loại credential. AS/RS phải bảo đảm đang kiểm tra một **access token** hợp lệ cho Resource API, không phải refresh token/authorization code.

## 5. Cấu hình Spring Boot Resource Server với opaque token

Ví dụ cấu hình bằng **Spring Boot properties**:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.vn/oauth2/introspect
          client-id: orders-rs-introspection
          client-secret: REPLACE_WITH_SECURE_SECRET_REFERENCE
~~~

**Không commit client-secret thật.** Giá trị minh họa phải được cung cấp an toàn qua environment/secret manager và cơ chế cấu hình thích hợp. AS phải xác thực **orders-rs-introspection** và giới hạn nó chỉ được hỏi token thuộc phạm vi cần thiết.

### 5.1. SecurityFilterChain

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class SecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(authorize -> authorize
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

Khi properties phù hợp và phụ thuộc được cài, Spring Boot có thể tự cấu hình **OpaqueTokenIntrospector**. Đây là **mẫu Servlet Resource Server**. Không dùng cùng code cho WebFlux mà không thay SecurityWebFilterChain và ReactiveOpaqueTokenIntrospector.

### 5.2. Các dependencies

Đối với Spring Boot, thành phần thường dùng:

~~~xml
<!-- Maven dependencies minh họa, versions do Spring Boot BOM quản lý. -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-security</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
~~~

Không hardcode một version không khớp Spring Boot/Spring Security. Kiểm tra tương thích API theo BOM của dự án.

### 5.3. Đừng cấu hình JWT và opaque tùy ý

JWT decoder và opaque introspection có đường xác minh riêng. Hãy chọn theo hợp đồng AS/RS, token issuer/audience và threat model. Không tự “nếu parse JWT được thì tin claims” vì raw access token có thể bị giả hoặc chứa nội dung không được xác minh.

### 5.4. Không tùy tiện tắt CSRF

Một API chỉ dùng Bearer header, không dựa vào cookies, có đánh giá CSRF riêng; đừng copy một ví dụ cấu hình tắt CSRF vào ứng dụng web có session/cookie mà không hiểu rủi ro. Nội dung bài tập trung principal, không cung cấp cớ hạ cấu hình bảo vệ HTTP.

## 6. OpaqueTokenIntrospector: nơi thực sự xác minh token

Interface:

~~~java
package org.springframework.security.oauth2.server.resource.introspection;

public interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
~~~

**Đây là dạng chữ ký rút gọn.** Contract nói: nếu phương thức trả một principal, token đã được xác minh hợp lệ theo implementation/policy; nếu không, phải báo thất bại phù hợp.

### 6.1. Cấu hình bằng builder SpringOpaqueTokenIntrospector

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Bean
OpaqueTokenIntrospector tokenIntrospector() {
    return SpringOpaqueTokenIntrospector
        .withIntrospectionUri("https://auth.example.vn/oauth2/introspect")
        .clientId("orders-rs-introspection")
        .clientSecret(loadFromSecretManager())
        .build();
}
~~~

**Đây là đoạn minh họa bên trong lớp @Configuration**, với phương thức app-defined **loadFromSecretManager()** cần được triển khai qua cơ chế cấu hình thực tế. Builder API có trong Spring Security hiện hành; các constructors và classes khác có thể được đánh dấu deprecated giữa các dòng phiên bản.

### 6.2. Không trả principal vô điều kiện

Anti-pattern nghiêm trọng:

~~~java
@Bean
OpaqueTokenIntrospector introspector() {
    return token -> new DefaultOAuth2AuthenticatedPrincipal(
        "any-user",
        Map.of("sub", "any-user"),
        List.of(new SimpleGrantedAuthority("SCOPE_admin"))
    );
}
~~~

**Nếu áp dụng trong production, bất cứ chuỗi token nào cũng được ứng dụng coi là đã xác thực với quyền admin**, vì custom introspector tự cam kết token hợp lệ mà không xác minh với AS.

Không dùng mock code như thế ngoài phạm vi unit tests được cô lập.

### 6.3. Tùy chỉnh cần delegate

Một custom introspector thường:

1. Gọi delegate đáng tin để introspect/verify.
2. Nhận principal đã có metadata tin cậy.
3. Kiểm tra chính sách bổ sung: issuer/AS, audience, exp, client/tenant nếu hợp đồng yêu cầu.
4. Ánh xạ authorities từ attributes **đã được kiểm chứng**.
5. Trả principal mới hoặc ném exception nếu policy không đạt.

**Custom principal mapping không được bypass kết quả inactive hoặc lỗi upstream.**

## 7. Từ response của AS thành attributes

Một response RFC minh họa:

~~~json
{
  "active": true,
  "sub": "user-42",
  "client_id": "order-web",
  "scope": "orders:read orders:write",
  "aud": ["orders-api"],
  "iss": "https://auth.example.vn",
  "exp": 1893489300
}
~~~

Spring OAuth2 opaque support ánh xạ metadata thành principal attributes và authorities. Một số giá trị có thể được normalize sang Java types của Spring Security, **không nhất thiết giữ nguyên kiểu JSON raw**.

### 7.1. Không nhầm active với attribute nên dùng trong app

**active=true** là quyết định introspection của AS, không có nghĩa mọi Resource API có thể tin token cho **mọi audience/scope**. Nếu RS bắt buộc token có aud hoặc exp, phải kiểm tra bằng policy bổ sung hoặc hợp đồng AS.

### 7.2. Scope có thể được normalize

RFC response dùng chuỗi scope phân tách khoảng trắng:

~~~json
{"scope": "orders:read orders:write"}
~~~

Trong principal do Spring tạo, thư viện có thể biểu diễn scope như **Collection<String>**. Đừng ép kiểu luôn thành String, hoặc luôn cast thành List<String> khi bạn thay introspector bằng custom implementation khác.

### 7.3. exp có thể không phải Long

Trong Spring claim conversion, time claims có thể ở dạng **Instant**. Nếu bạn nhận raw JSON từ service riêng, có thể là **Number** (Unix epoch seconds). Nên normalize tại biên ánh xạ và thống nhất type cho ứng dụng.

### 7.4. Không lộ toàn bộ attributes qua REST

Sai:

~~~java
@GetMapping("/me")
Map<String, Object> me(@AuthenticationPrincipal OAuth2AuthenticatedPrincipal p) {
    return p.getAttributes();
}
~~~

Điều này có thể làm lộ thông tin không cần thiết như client_id, tenant, internal claims, exp, cnf hoặc thông tin người dùng khác. DTO trả ra chỉ nên gồm fields thực sự cần.

## 8. getName(): tên principal không luôn bằng user ID

**getName()** trả chuỗi định danh được triển khai trong principal. Với opaque Resource Server mặc định, Spring thường lấy **sub** làm name nếu AS trả sub; custom mapping có thể chọn một name khác.

~~~java
String name = principal.getName();
~~~

### 8.1. Sub, client_id và subject

**sub** mô tả subject của token theo issuer context. Một token trong **client_credentials** grant có thể đại diện workload Client, không nhất thiết có user end-user.

Nếu một API bắt buộc có người dùng cuối:

- Xác định policy chỉ nhận **delegated/user token**.
- Kiểm tra token/grant class và các metadata được AS đảm bảo.
- Không mặc định mọi principal name là ID user thuộc database của ứng dụng.

### 8.2. Name không là duy nhất xuyên issuer

Nếu hệ thống nhận token từ nhiều AS:

~~~text
Issuer A / sub=user-42
Issuer B / sub=user-42
~~~

Hai subject strings bằng nhau **không chứng minh cùng một người**. Identity mapping cần nguồn issuer/trust domain phù hợp. Với opaque token, issuer thường đến từ introspection endpoint được cấu hình hoặc metadata được AS tin cậy, không tự tin một trường Client gửi.

### 8.3. GetName không là quyền thao tác

Dù principal.getName() hợp lệ, vẫn phải kiểm tra scope, audience, tenant và quyền trên object. Một tên hợp lệ không cho phép đọc mọi bản ghi.

### 8.4. Name có thể được đặt tường minh

~~~java
Map<String, Object> attributes =
    Map.of("account_id", "acct-17", "client_id", "internal-service");

Collection<GrantedAuthority> authorities =
    List.of(new SimpleGrantedAuthority("SCOPE_orders:read"));

OAuth2AuthenticatedPrincipal principal =
    new DefaultOAuth2AuthenticatedPrincipal(
        "internal-service/account-17",
        attributes,
        authorities
    );
~~~

Đoạn code **chỉ mô tả xây dựng principal từ dữ liệu đã tin cậy**. Nó không xác minh token. Không dùng tên do HTTP request tự khai làm trusted principal name.

## 9. getAttributes() và getAttribute(): đọc claim an toàn

~~~java
Map<String, Object> attrs = principal.getAttributes();

Object subjectValue = principal.getAttribute("sub");
Object audienceValue = principal.getAttribute("aud");
Object scopeValue = principal.getAttribute("scope");
~~~

### 9.1. Generic accessor không kiểm tra runtime type giúp bạn

Đoạn sau có thể gây **ClassCastException** nếu mapper trả Number/List:

~~~java
String scope = principal.getAttribute("scope"); // không đảm bảo String
~~~

Nên dùng:

~~~java
Object rawSub = principal.getAttribute("sub");

if (!(rawSub instanceof String sub) || sub.isBlank()) {
    throw new IllegalStateException("Trusted principal has no valid sub");
}

// Dùng sub sau validation.
~~~

### 9.2. Các trường cần policy rõ

| Attribute | Ví dụ | Kiểm tra |
|---|---|---|
| sub | user-42 | Có thực sự là user principal khi API cần user? |
| client_id | order-web | Client có được phép dùng resource này? |
| scope | orders:read orders:write | Đã ánh xạ thành authorities được kiểm chứng? |
| aud | orders-api | Có chứa audience RS? |
| exp | Unix epoch hoặc Instant | Token còn hạn theo policy? |
| iss | AS identifier | Chỉ tin từ AS đã xác thực và hợp đồng? |
| cnf | jkt/x5t#S256 | Nếu sender bound, proof có đúng key/cert? |
| tenant_id | tenant-a | Có nguồn đáng tin và match object ownership? |

### 9.3. Null, thiếu trường và schema evolution

RFC 7662 yêu cầu **active**, còn nhiều metadata khác là tùy chọn. Một AS mới có thể thay cách phát aud/scope hoặc bỏ custom field; code không nên:

~~~java
principal.getAttribute("tenant_id").toString()
~~~

khi trường có thể null. Tùy policy, nếu tenant metadata bắt buộc mà thiếu, **từ chối truy cập**, không gán tenant mặc định với quyền rộng.

## 10. getAuthorities(): scope trở thành quyền của Spring

Spring Security opaque token mặc định ánh xạ scope thành authorities với tiền tố **SCOPE_**.

Ví dụ AS:

~~~json
{"active": true, "scope": "orders:read orders:write"}
~~~

Authorities dự kiến có:

~~~text
SCOPE_orders:read
SCOPE_orders:write
~~~

Một số phiên bản Spring Security có thể bổ sung authority xác định yếu tố authentication như **FACTOR_BEARER**. Không dùng giả định rằng toàn bộ collection **chỉ** có các SCOPE_ authorities; kiểm tra tập cần thiết thay vì assert chính xác số phần tử khi không cần.

### 10.1. Authority khác attribute

- **scope** trong metadata thể hiện quyền OAuth do AS cấp.
- **GrantedAuthority** là biểu diễn đã chuẩn hóa để Spring method/HTTP authorization dùng.
- **getAuthorities()** không tự xác định một bản ghi dữ liệu có thuộc subject/tenant không.

### 10.2. Không dùng hasRole cho SCOPE_ một cách tùy tiện

~~~java
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
~~~

Đây là cách kiểm tra chính xác authority.

~~~java
@PreAuthorize("hasRole('orders:read')")
~~~

Không tương đương: **hasRole** thường xử lý tiền tố ROLE_, không phải SCOPE_. Khi muốn kiểm tra OAuth scopes, dùng **hasAuthority('SCOPE_...')** hoặc API hasScope phù hợp phiên bản.

### 10.3. Case-sensitive

~~~text
SCOPE_orders:read
SCOPE_ORDERS:READ
~~~

Thông thường là hai strings khác nhau. Không tự lower-case scope names nếu AS/client contract không định nghĩa như vậy.

### 10.4. Không lấy roles từ header của Client

Sai:

~~~text
X-Role: ROLE_ADMIN
~~~

Một raw header do Client gửi không được biến thành authority. Custom mapping chỉ dùng claims **đã xác minh** từ AS và policy nội bộ có thẩm quyền.

## 11. BearerTokenAuthentication và SecurityContext

Sau authentication thành công trong Servlet opaque flow, Spring Security thường tạo **BearerTokenAuthentication**. Nó chứa principal và authorities, và được đưa vào **SecurityContextHolder**.

~~~java
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

Authentication authentication =
    SecurityContextHolder.getContext().getAuthentication();

if (authentication != null &&
        authentication.getPrincipal() instanceof OAuth2AuthenticatedPrincipal p) {
    String name = p.getName();
    // Không log token hoặc cả attributes map.
}
~~~

### 11.1. Nên dùng dependency injection ở controller

Thay vì đọc SecurityContextHolder mọi nơi, controller có thể nhận:

~~~java
@GetMapping("/orders")
ResponseEntity<?> orders(
    @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {
    return ResponseEntity.ok(Map.of("subject", principal.getName()));
}
~~~

Nhưng với **service methods**, nên chuyển identity/permission context đã chuẩn hóa thay vì truyền toàn bộ Spring Security object xuyên mọi layer.

### 11.2. Principal có thể không phải OAuth2AuthenticatedPrincipal

Nếu ứng dụng có nhiều security filter chains hoặc cũng dùng form login, Authentication#getPrincipal có thể là loại khác. Không cast mù quáng. Sử dụng đúng method/controller endpoint trong đường cấu hình OAuth Resource Server.

### 11.3. Đừng log Authentication.toString()

Authentication có thể chứa thông tin token/attributes. Đừng log toàn bộ object, credentials hoặc principal map. Ghi safe request ID, auth outcome và error reason code.

### 11.4. Thread và request boundaries

SecurityContextHolder điển hình gắn với request/thread context theo Spring Security. Với @Async, task executors hoặc Reactive, propagation cần cơ chế chuyên biệt. Không cache principal trong static/global variable và không giả định thread-local tự lan qua mọi worker thread.

## 12. @AuthenticationPrincipal trong REST Controller

Một endpoint đọc principal:

~~~java
import java.util.Map;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class AccountController {

    @GetMapping("/me")
    Map<String, Object> currentUser(
            @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {

        Object rawSub = principal.getAttribute("sub");

        if (!(rawSub instanceof String sub)) {
            throw new IllegalStateException("User token expected");
        }

        return Map.of("subject", sub);
    }
}
~~~

**Đây không phải mã authorization hoàn chỉnh.** Nếu cần phân biệt Client-only token và user token, hãy kiểm tra grant/profile qua chính sách tin cậy trước khi truy cập domain data. Ngoài ra có thể dùng DTO thay Map khi xây API production.

### 12.1. @AuthenticationPrincipal có cần gọi introspection lại không?

Không. Nó đọc principal đã được authentication filter đưa vào SecurityContext của request. Thường **không** gọi AS mỗi lần một method nhận principal.

### 12.2. Có thể dùng BearerTokenAuthentication trực tiếp

~~~java
@GetMapping("/diagnostic-subject")
Map<String, Object> subject(BearerTokenAuthentication authentication) {
    return Map.of("name", authentication.getName());
}
~~~

Nhớ import:

~~~java
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthentication;
~~~

Không trả **authentication.getToken()** hoặc token attributes đầy đủ ra API response.

### 12.3. Chỉ trả về field đã duyệt

Không trả raw principal:

~~~java
@GetMapping("/debug")
OAuth2AuthenticatedPrincipal debug(
    @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {
    return principal; // Tránh: có thể làm lộ toàn bộ claims/authorities.
}
~~~

Nên dùng safe DTO hoặc chỉ trả subject/display fields hợp lệ, tùy quyền người gọi.

## 13. @PreAuthorize và method security

Nếu controller hoặc service có yêu cầu scope, cấu hình method security:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {
}
~~~

Ví dụ:

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
class OrdersService {

    @PreAuthorize("hasAuthority('SCOPE_orders:read')")
    public OrderSummary getOrder(String orderId, String requester) {
        // PSEUDOCODE:
        // repository phải đảm bảo resource ownership/tenant policy.
        return repositoryGetOrderAfterDomainCheck(orderId, requester);
    }
}
~~~

### 13.1. Scope không đồng nghĩa object authorization

Một token có **SCOPE_orders:read** không nhất thiết được đọc **mọi** order. Cần:

~~~text
Authenticated principal
AND token audience includes orders-api
AND token scope includes orders:read
AND order belongs to subject/tenant or delegated authority
AND other domain policy
~~~

Không chỉ dùng **@PreAuthorize("isAuthenticated()")** cho API đa tenant có dữ liệu riêng tư.

### 13.2. HTTP authorization thay vì method security

Có thể bảo vệ route bằng SecurityFilterChain:

~~~java
@Bean
SecurityFilterChain ordersSecurity(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(authorize -> authorize
            .requestMatchers("/orders/**")
            .hasAuthority("SCOPE_orders:read")
            .anyRequest().authenticated()
        )
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(Customizer.withDefaults())
        );
    return http.build();
}
~~~

Ví dụ chỉ cho phép scope đọc; hệ thống thực tế cần tách HTTP methods, endpoints đọc/ghi và service-level ownership check. Không cấu hình một rule read chung cho cả **POST /orders/** nếu post đòi write scope.

### 13.3. Authorization decisions cần một nguồn đáng tin

Một principal có đủ authority không có nghĩa bạn có thể bỏ qua kiểm tra audience hoặc expiration. Các kiểm tra bắt buộc phải được thực thi trong introspector/validation layer hoặc một enforcement boundary đáng tin trước khi method được chạy.

## 14. DefaultOAuth2AuthenticatedPrincipal: tạo principal bằng dữ liệu đã xác minh

Lớp:

~~~java
org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal
~~~

Là một implementation phổ biến đóng gói **name + attributes + authorities**.

### 14.1. Ví dụ dựng principal

~~~java
import java.time.Instant;
import java.util.Collection;
import java.util.List;
import java.util.Map;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

Map<String, Object> attributes = Map.of(
    "sub", "user-42",
    "client_id", "order-web",
    "aud", List.of("orders-api"),
    "exp", Instant.parse("2030-01-01T09:15:00Z")
);

Collection<GrantedAuthority> authorities =
    List.of(new SimpleGrantedAuthority("SCOPE_orders:read"));

OAuth2AuthenticatedPrincipal principal =
    new DefaultOAuth2AuthenticatedPrincipal(
        "user-42",
        attributes,
        authorities
    );
~~~

**Đây là ví dụ tạo object sau validation hoặc trong test.** Không dùng trực tiếp ở endpoint nhận token để tự nhận mọi token là hợp lệ.

### 14.2. Constructor có thể không nhận name

Một overload nhận attributes và authorities nhưng không truyền name tường minh; implementation có thể suy name từ attributes theo quy tắc của nó. Nếu hệ thống cần name cụ thể, **hãy truyền tên đã được xác minh** để tránh giả định không đúng.

### 14.3. Không dùng class này làm token store

DefaultOAuth2AuthenticatedPrincipal là **snapshot metadata** cho request/Authentication; nó không quản lý revocation, expiration storage, token lookup, cache hay HTTP introspection.

### 14.4. Không sửa attributes của principal để “nâng scope”

Nếu một service biến principal đã xác minh thành object khác có thêm **SCOPE_admin** do dữ liệu do user khai, quyền bị nâng không có căn cứ. Việc mở rộng authorities phải dựa trên verified AS claims và policy nội bộ được tin cậy.

## 15. Custom OpaqueTokenIntrospector: thêm policy và authorities

Một yêu cầu phổ biến là kiểm tra **audience/expiration** rồi ánh xạ quyền được AS cấp. Sau đây là **mẫu khung minh họa** tránh việc lấy authority từ input không tin cậy.

### 15.1. Lớp decorator

~~~java
import java.time.Instant;
import java.util.ArrayList;
import java.util.Collection;
import java.util.Map;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class OrdersPolicyIntrospector implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;

    public OrdersPolicyIntrospector(OpaqueTokenIntrospector delegate) {
        this.delegate = delegate;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String rawToken) {
        // Delegate phải thực hiện token verification thật.
        OAuth2AuthenticatedPrincipal verified = delegate.introspect(rawToken);

        Map<String, Object> attributes = verified.getAttributes();

        Object aud = attributes.get("aud");
        boolean audienceMatches =
                "orders-api".equals(aud)
                || (aud instanceof Collection<?> list
                    && list.contains("orders-api"));

        if (!audienceMatches) {
            throw new BadOpaqueTokenException("Wrong token audience");
        }

        Object exp = attributes.get("exp");
        Instant expiry = null;

        if (exp instanceof Instant instant) {
            expiry = instant;
        }
        else if (exp instanceof Number seconds) {
            expiry = Instant.ofEpochSecond(seconds.longValue());
        }

        // Đây là policy của orders-api, trong khi RFC 7662
        // không yêu cầu AS luôn trả exp/aud.
        if (expiry == null || !Instant.now().isBefore(expiry)) {
            throw new BadOpaqueTokenException("Token expired or missing exp");
        }

        Collection<GrantedAuthority> authorities =
                new ArrayList<>(verified.getAuthorities());

        // Chỉ giữ quyền do delegate và AS đã cấp.
        // Không tự thêm ROLE_ADMIN từ request/body/header.
        return new DefaultOAuth2AuthenticatedPrincipal(
                verified.getName(), attributes, authorities
        );
    }
}
~~~

**Cảnh báo triển khai:** code này là ví dụ minh họa, chưa xử lý mọi edge case của claim typing, tối ưu clock injection, tenant, issuer, permission changes hoặc sender constraint. Trong production, dùng clock cấu hình được, validation schema đầy đủ và tests.

### 15.2. Đăng ký bean

~~~java
@Bean
OpaqueTokenIntrospector ordersIntrospector() {
    OpaqueTokenIntrospector delegate =
        SpringOpaqueTokenIntrospector
            .withIntrospectionUri("https://auth.example.vn/oauth2/introspect")
            .clientId("orders-rs-introspection")
            .clientSecret(loadFromSecretManager())
            .build();

    return new OrdersPolicyIntrospector(delegate);
}
~~~

Các method **loadFromSecretManager()** và việc khai báo Bean/container chỉ minh họa, cần cấu hình thật. Không tạo một OpaqueTokenIntrospector bean khác cùng nhiệm vụ mà vô tình bỏ lớp OrdersPolicyIntrospector.

### 15.3. Vì sao không tự kiểm tra token string?

~~~java
// ANTI-PATTERN:
if (rawToken.length() > 30) {
    return somePrincipalWithAuthorities();
}
~~~

Độ dài token không chứng minh AS đã cấp token đó hoặc nó còn active. **OpaqueTokenIntrospector phải dùng nguồn trạng thái tin cậy**.

### 15.4. Những ràng buộc dễ quên

- Token class phải là **access token**, không phải refresh token.
- Audience phải dành cho RS; scope phải đủ cho route/action.
- Expiration đã qua phải bị từ chối.
- AS có thể revoke token trước expiration.
- Nếu sender-constrained (DPoP/mTLS), validation cần kiểm tra key/cert proof ở mỗi request.
- Multi-tenant resource ownership phải được thực thi ở domain layer.
- Nếu AS không trả metadata mà policy RS require, cần từ chối hoặc thỏa thuận hợp đồng bổ sung.

## 16. Ranh giới tin cậy: ai được phép tạo principal?

**OAuth2AuthenticatedPrincipal là dữ liệu mà ứng dụng sẽ tin để phân quyền.** Vì vậy, chỉ những thành phần đã xác minh identity/token theo hợp đồng mới được tạo principal dùng trong SecurityContext.

~~~mermaid
flowchart TD
    A["Client trình opaque AT"] --> B["Bearer token filter"]
    B --> C["OpaqueTokenIntrospector"]
    C --> D["AS introspection / token store"]
    D --> E{"Token valid, caller authorized?"}
    E -->|"Không"| F["Authentication failure"]
    E -->|"Có"| G["Verified attributes"]
    G --> H{"RS policy: token class, aud, exp?"}
    H -->|"Không"| F
    H -->|"Có"| I["OAuth2AuthenticatedPrincipal"]
    I --> J["BearerTokenAuthentication"]
    J --> K["Method/HTTP và domain authorization"]
~~~

### 16.1. Không xây principal từ request body/header

Sai:

~~~java
// ANTI-PATTERN: không dùng trong production.
String sub = request.getHeader("X-Subject");
String scope = request.getHeader("X-Scope");

OAuth2AuthenticatedPrincipal principal =
    new DefaultOAuth2AuthenticatedPrincipal(
        sub,
        Map.of("sub", sub),
        List.of(new SimpleGrantedAuthority(scope))
    );
~~~

Kẻ tấn công có thể gửi X-Scope: SCOPE_admin. Nếu ứng dụng tạo principal được tin từ header như vậy, hệ thống phân quyền bị phá.

### 16.2. Proxy-authenticated context chỉ được tin tại boundary rõ

Gateway đôi khi đã xác thực token và truyền context qua kênh nội bộ. Khi đó RS phải biết:

- Gateway đã xác minh token/proof đầy đủ hay chưa?
- Backend có thể bị gọi trực tiếp bỏ qua Gateway không?
- Gateway có xóa/ghi đè headers do Client gửi không?
- Kênh Gateway–RS có integrity và authentication không?
- Audience/tenant/route policy được thực thi ở đâu?
- Revocation/cache delay được kiểm soát thế nào?

Nếu thiếu những điều kiện đó, **không đọc X-Authenticated-User rồi tự tạo principal**.

### 16.3. Principal từ test khác principal production

Trong unit test, có thể dựng DefaultOAuth2AuthenticatedPrincipal giả. Trong production, đối tượng này phải là **kết quả xác thực hợp lệ**, không phải một lối tắt.

## 17. Scope, role và domain permissions không phải một

### 17.1. Ba tầng quyền

~~~text
OAuth scope:
  SCOPE_orders:read

Internal application role:
  ROLE_ORDERS_SUPPORT

Domain permission:
  mayReadOrder(principal, orderId, tenantId)
~~~

Scope gắn với token, role thường thuộc chính sách ứng dụng, còn domain permission là quyền trên đối tượng cụ thể. Một Client có SCOPE_orders:read không mặc nhiên là hỗ trợ viên được đọc mọi order.

### 17.2. Không map role từ header hoặc profile người dùng tùy ý

Sai:

~~~text
X-Role: ROLE_ADMIN
~~~

Hoặc từ custom attribute do Client có thể tự sửa mà AS không bảo đảm. Muốn ánh xạ roles cần xác định:

- AS có thẩm quyền cấp role không?
- Role thuộc đúng service/tenant không?
- Claims đã được xác minh và không thể bị Client tự đổi?
- Có policy service độc lập làm nguồn quyền?
- Role change/revocation được phản ánh lúc nào?

### 17.3. Custom authority mapping có thể dựa policy riêng

~~~java
Collection<GrantedAuthority> authorities =
    new ArrayList<>(verified.getAuthorities());

if (trustedPolicyService.isOrdersSupportAgent(
        verified.getName(),
        trustedIssuerContext,
        trustedTenantContext)) {
    authorities.add(new SimpleGrantedAuthority("ROLE_ORDERS_SUPPORT"));
}
~~~

Đây là pseudocode cho kết quả **sau** AS validation. TrustedIssuerContext và trustedTenantContext cần từ dữ liệu/connection đã xác minh, không lấy tùy ý từ HTTP request.

### 17.4. Principal không tự cập nhật khi policy đổi

Một principal thường là snapshot cho một request/authentication. Nếu AS revoke scope hoặc role, principal đã cache có thể cũ. Chính sách cache/invalidation cần nằm trong ngân sách revocation.

## 18. Audience và expiration không thể suy từ principal tồn tại

Spring Security opaque Resource Server tiêu chuẩn xác minh qua introspection và ánh xạ scope. **Không nên suy rằng mọi integration đều tự động thực thi đủ audience, token class, tenant, ownership và chính sách expiration bổ sung.**

### 18.1. Audience

Một token:

~~~json
{"active": true, "aud": ["payments-api"]}
~~~

không được dùng tại orders-api chỉ vì AS trả active=true. RS phải yêu cầu aud dành cho chính nó nếu đó là policy.

### 18.2. Expiration

RFC 7662 cho phép exp là metadata tùy chọn. Nếu RS yêu cầu exp để quyết định quyền/cache, đặt hợp đồng bắt buộc với AS hoặc một bảo đảm xác minh tương đương.

Không viết:

~~~java
// ANTI-PATTERN: kéo dài thời gian token thiếu exp.
Instant exp = principal.getAttribute("exp");
if (exp == null) {
    exp = Instant.now().plusSeconds(86400);
}
~~~

### 18.3. Token-class confusion

Một raw refresh token không được dùng như access token tại Resource Server. Theo RFC 7662, token_type_hint=access_token chỉ là gợi ý, không là bằng chứng. AS/RS phải bảo đảm credential class phù hợp.

### 18.4. Domain authorization

Một principal có:

~~~json
{
  "sub": "user-42",
  "tenant_id": "tenant-a",
  "scope": "orders:read"
}
~~~

không được đọc một order thuộc tenant-b chỉ vì scope có mặt. Domain service cần kiểm tra ownership/tenant trên resource thực.

### 18.5. Bảng trách nhiệm

| Điều kiện | Nơi thực thi tin cậy |
|---|---|
| Token thực sự do AS cấp | AS và OpaqueTokenIntrospector |
| active, revocation | AS và độ tươi introspection/cache |
| Access token class | AS contract/RS policy |
| Expiration | AS và policy RS |
| Audience cho Resource Server | RS/AS contract |
| Scope cho route/action | HTTP/method authorization |
| Subject và tenant ownership | Domain service/data boundary |
| Sender proof DPoP/mTLS | Validator theo token profile |

**Principal mang kết quả đã được kiểm chứng, không tự thực thi mọi dòng trong bảng.**

## 19. Caching principal và introspection: hiệu năng đổi lấy freshness

Một opaque access token thường dẫn tới network call đến AS. RS có thể cache **verified principal/introspection metadata**, nhưng phải hiểu revocation lag.

### 19.1. Trình tự

~~~text
09:00  AT-1 được xác minh: active=true; principal=P1.
09:00  RS cache P1 với TTL ngắn.
09:01  AS revoke AT-1.
09:01  RS cache có thể còn P1 tới khi TTL hết.
09:02  RS introspect lại, token inactive.
~~~

Đây là ví dụ logic; thực tế các mốc phụ thuộc TTL/invalidation.

### 19.2. TTL tích cực

~~~text
remaining = token_expiry - now

cache_ttl = max(
    0,
    min(
        policy_max_positive_ttl,
        remaining - safety_margin
    )
)
~~~

Không cache active=true vượt exp. Nếu thiếu exp trong introspection theo hợp đồng cho phép, phải có chiến lược khác với giới hạn độ tươi được chấp thuận.

### 19.3. Cache key an toàn

~~~text
HMAC(cache_secret, raw_access_token)
  + trusted_issuer_id
  + resource_audience
  + policy_version_or_tenant_context
~~~

Ghép dữ liệu không nhập nhằng. Không để raw token xuất hiện dưới dạng Redis key, metric label hoặc logs. Cache entry cho orders-api không tự hợp lệ tại payments-api.

### 19.4. Cache only verified principal

Không positive-cache khi:

- AS trả active=false.
- Token sai aud/exp/class.
- AS timeout hoặc introspection caller credential không hợp lệ.
- Metadata thiếu theo policy.
- AS returned body không đáng tin qua TLS.

### 19.5. Sender proof vẫn phải kiểm tra từng request

Khi token ràng buộc DPoP/mTLS, cache introspection metadata không cho phép bỏ qua key/cert proof trên request kế tiếp. **Introspection cache khác DPoP replay cache và business idempotency store**.

## 20. DPoP/mTLS: giới hạn của OAuth2AuthenticatedPrincipal

Principal có thể mang metadata cnf.jkt hoặc cnf.x5t#S256 từ AS, nhưng **chỉ có cnf trong Map không đồng nghĩa RS đã xác minh proof sở hữu khóa**.

### 20.1. DPoP-bound opaque token

Một HTTP request DPoP:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: DPoP <OPAQUE_ACCESS_TOKEN>
DPoP: <SIGNED_DPOP_PROOF_JWT>
~~~

RS cần kiểm tra:

1. Token còn active, đúng class/exp/audience/scope.
2. Chữ ký DPoP proof và JWT profile hợp lệ.
3. Public JWK thumbprint khớp cnf.jkt do AS cấp.
4. htm/htu đúng method và trusted external request URI.
5. ath đúng raw access token đang trình.
6. iat, jti, nonce và replay store theo RFC 9449.
7. Quyền trên dữ liệu/tenant.

**Cấu hình opaqueToken(Customizer.withDefaults()) là luồng Bearer token introspection. Nó không tự tương đương một hệ thống DPoP đầy đủ.** DPoP cần request resolver, proof validation, binding/replay check và token endpoint support đúng profile, hoặc thư viện/framework chuyên dụng được kiểm chứng.

### 20.2. mTLS certificate-bound token

Với mTLS-bound token, RS phải xác minh chứng thư Client được trình trên kết nối tin cậy và so với cnf.x5t#S256. Một Map có thumbprint chưa chứng minh TLS Client certificate thực sự đúng.

### 20.3. Không downgrade sender constraint

Token đã ràng buộc DPoP/mTLS nhưng request thiếu hoặc sai proof không được tự nhận theo Bearer scheme chỉ vì AS trả active=true.

### 20.4. Private key compromise

Nếu attacker chiếm cả token và private key, họ có thể tạo proof hợp lệ. Principal không có cơ chế tự phát hiện key compromise; cần revocation, key rotation và anomaly detection.

## 21. Xử lý lỗi 401, 403 và outage

| Tình huống | Ý nghĩa | Hành vi phù hợp |
|---|---|---|
| Thiếu token ở protected resource | Chưa xác thực | 401 challenge |
| Token active=false | Credential invalid | 401 invalid_token |
| Token quá exp | Credential invalid | 401 invalid_token |
| Token sai aud | Token không dành cho RS | Từ chối ở boundary xác thực |
| Token đúng nhưng thiếu scope | Không đủ quyền thao tác | 403 insufficient_scope theo Bearer profile |
| Token đúng nhưng object sai tenant | Domain forbidden | 403/deny theo policy |
| AS timeout/5xx | Chưa xác minh được | Fail closed và phân loại lỗi hạ tầng |
| Introspection caller sai credential | RS không được phép hỏi AS | Lỗi tích hợp/định danh RS |
| DPoP proof invalid | Sender authentication thất bại | Error/challenge theo RFC 9449 |

### 21.1. Không coi AS timeout là user token đã revoke

Nếu catch mọi exception rồi ném BadOpaqueTokenException, metrics và UX hiểu sai thành credential invalid. Một AS outage không tự chứng minh token của người dùng đã hết hạn. Cần phân loại lỗi và xử lý hạ tầng riêng, **không tạo principal giả**.

### 21.2. Không hứa Spring tự trả 503

Một API có thể quyết định trả 503 cho unavailable validation, nhưng **Spring Security không mặc định map mọi introspection exception thành 503**. Cần cấu hình exception handling/AuthenticationEntryPoint phù hợp phiên bản và test HTTP behavior. Không được biến lỗi thành authentication success.

### 21.3. Logging an toàn

Sai:

~~~java
logger.error("introspection failed for token={}", rawToken);
~~~

Tốt hơn:

~~~text
service=orders-api
event=token_validation_unavailable
issuer_id=trusted-as
reason=timeout
request_id=req-...
~~~

Không ghi token, DPoP proof, Client secret, request body hay toàn bộ principal attributes.

## 22. Servlet và Reactive/WebFlux: cùng principal, pipeline khác

Interface OAuth2AuthenticatedPrincipal có thể được dùng cả trong MVC lẫn WebFlux, nhưng API xác minh và security context khác nhau.

| Hạng mục | MVC / Servlet | WebFlux / Reactive |
|---|---|---|
| Introspector | OpaqueTokenIntrospector | ReactiveOpaqueTokenIntrospector |
| Kết quả | OAuth2AuthenticatedPrincipal | Mono<OAuth2AuthenticatedPrincipal> |
| HTTP security | SecurityFilterChain | SecurityWebFilterChain |
| Configurator | HttpSecurity | ServerHttpSecurity |
| Controller principal | @AuthenticationPrincipal | @AuthenticationPrincipal |
| Context | SecurityContextHolder | ReactiveSecurityContextHolder / Reactor Context |
| Test | MockMvc opaqueToken() | WebTestClient mockOpaqueToken() theo phiên bản |

### 22.1. Reactive contract

~~~java
public interface ReactiveOpaqueTokenIntrospector {
    Mono<OAuth2AuthenticatedPrincipal> introspect(String token);
}
~~~

Đây là chữ ký rút gọn. Trong reactive execution không dùng blocking introspector rồi .block() tùy ý trên event loop. Cần ReactiveOpaqueTokenIntrospector và HTTP client phù hợp.

### 22.2. WebFlux controller

~~~java
@GetMapping("/reactive/me")
Mono<Map<String, String>> current(
        @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {
    return Mono.just(Map.of("name", principal.getName()));
}
~~~

Tùy filter chain, security annotation và method security, cần cấu hình reactive authorization đúng. Không giả định thread-local context hoạt động y hệt Servlet.

### 22.3. Tránh làm mất context

Với Reactor pipelines, @Async hoặc task executor, propagation phải được thiết kế theo framework. Không lưu OAuth2AuthenticatedPrincipal vào static/global variable rồi chia sẻ xuyên request.

## 23. Kiểm thử principal với Spring Security MockMvc opaqueToken()

Spring Security Test cung cấp **SecurityMockMvcRequestPostProcessors.opaqueToken()** để thiết lập một **BearerTokenAuthentication giả lập** trong test, với **OAuth2AuthenticatedPrincipal** và authorities. Điều này giúp test controller/method authorization mà không cần Authorization Server thật.

### 23.1. Cài phụ thuộc test

~~~xml
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
~~~

Giữ versions do Spring Boot dependency management/BOM quản lý. Với MockMvc cần bật Spring Security integration trong test setup.

### 23.2. Test @AuthenticationPrincipal

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

// Trong một class test có MockMvc mvc và cấu hình Security FilterChain.
@Test
void readsAuthenticatedPrincipal() throws Exception {
    mvc.perform(get("/me").with(
            opaqueToken().attributes(attrs -> attrs.put("sub", "user-42"))
        ))
        .andExpect(status().isOk());
}
~~~

Method trên giả định endpoint /me đã được implement và cho phép principal test hợp lệ. Không tự hiểu rằng opaqueToken() đã kiểm tra AS hoặc token thật.

### 23.3. Test đủ scope

~~~java
@Test
void readOrderWithScope() throws Exception {
    mvc.perform(get("/orders/123")
            .with(opaqueToken().authorities(
                new SimpleGrantedAuthority("SCOPE_orders:read")
            )))
        .andExpect(status().isOk());
}
~~~

Test giả định domain data và ownership permissions được setup phù hợp. Nếu controller thực tế yêu cầu tenant hoặc order ownership, phải mock đúng domain boundary.

### 23.4. Test thiếu scope

~~~java
@Test
void cannotReadWithoutScope() throws Exception {
    mvc.perform(get("/orders/123")
            .with(opaqueToken().authorities(
                new SimpleGrantedAuthority("SCOPE_profile:read")
            )))
        .andExpect(status().isForbidden());
}
~~~

Nếu route chỉ cấu hình authenticated() mà không có authority rule, test có thể trả 200. Điều này cho thấy **cấu hình HTTP/method security chưa đủ**.

### 23.5. Test custom principal/name

~~~java
Map<String, Object> attributes = Map.of(
    "sub", "user-42",
    "tenant_id", "tenant-a"
);

Collection<GrantedAuthority> authorities =
    List.of(new SimpleGrantedAuthority("SCOPE_orders:read"));

OAuth2AuthenticatedPrincipal principal =
    new DefaultOAuth2AuthenticatedPrincipal(
        "user-42",
        attributes,
        authorities
    );

mvc.perform(get("/orders/123")
        .with(opaqueToken().principal(principal)));
~~~

Hữu ích để kiểm tra controller đọc **getName()**, custom attributes và authorities theo hợp đồng.

### 23.6. Giới hạn của test helper

**opaqueToken() chỉ thiết lập SecurityContext giả**, không gọi introspection endpoint, không xác minh TLS, Client credential, active, expiration, audience hoặc token revocation. Cần thêm unit tests cho introspector và integration tests với AS.

**Không dùng implementation test trả principal vô điều kiện trong production bean.**

## 24. Unit tests cho custom OpaqueTokenIntrospector

Có thể stub delegate chỉ trong **unit tests** để kiểm tra policy của lớp OrdersPolicyIntrospector ở mục 15.

### 24.1. Reject sai audience

~~~java
@Test
void rejectsWrongAudience() {
    OpaqueTokenIntrospector delegate = token ->
        new DefaultOAuth2AuthenticatedPrincipal(
            "user-42",
            Map.of(
                "sub", "user-42",
                "aud", List.of("payments-api"),
                "exp", Instant.now().plusSeconds(300)
            ),
            List.of(new SimpleGrantedAuthority("SCOPE_orders:read"))
        );

    OrdersPolicyIntrospector subject =
        new OrdersPolicyIntrospector(delegate);

    assertThrows(
        BadOpaqueTokenException.class,
        () -> subject.introspect("TEST_ONLY_FAKE_TOKEN")
    );
}
~~~

Đây là **test fake**, không có AS verification thực.

### 24.2. Reject token expired

~~~java
@Test
void rejectsExpiredToken() {
    OpaqueTokenIntrospector delegate = token ->
        new DefaultOAuth2AuthenticatedPrincipal(
            "user-42",
            Map.of(
                "aud", List.of("orders-api"),
                "exp", Instant.now().minusSeconds(10)
            ),
            List.of(new SimpleGrantedAuthority("SCOPE_orders:read"))
        );

    OrdersPolicyIntrospector subject =
        new OrdersPolicyIntrospector(delegate);

    assertThrows(
        BadOpaqueTokenException.class,
        () -> subject.introspect("TEST_ONLY_EXPIRED_TOKEN")
    );
}
~~~

### 24.3. Không tự tạo principal khi delegate từ chối

~~~java
@Test
void propagatesTokenValidationFailure() {
    OpaqueTokenIntrospector delegate = token -> {
        throw new BadOpaqueTokenException("invalid token");
    };

    OrdersPolicyIntrospector subject =
        new OrdersPolicyIntrospector(delegate);

    assertThrows(
        BadOpaqueTokenException.class,
        () -> subject.introspect("TEST_ONLY_INVALID_TOKEN")
    );
}
~~~

### 24.4. Test clock boundary bằng fake Clock

Trong production, thay Instant.now() trong policy decorator bằng **Clock** được inject để test xác định:

~~~text
now = exp - 1 ns  -> chưa expired theo điều kiện thời gian.
now = exp         -> expired.
now > exp         -> expired.
~~~

Ví dụ ở mục 15 dùng clock thực để minh họa ngắn gọn; production implementation nên tách clock và error mapping.

### 24.5. Kiểm tra claim schema

Test cả:

~~~text
aud = "orders-api"
aud = ["orders-api", "other-api"]
aud = null
aud = 12345 (invalid)

exp = Instant
exp = Unix epoch seconds
exp = null
exp = "not-a-timestamp" (invalid)

scope = String hoặc Collection tùy mapper
~~~

Không dùng toString() để biến một cấu trúc type sai thành quyền hợp lệ.

## 25. Integration tests: cần kiểm tra AS và HTTP boundary thật

MockMvc opaqueToken() tiện nhưng **không đủ** để chứng minh xác minh opaque token thật an toàn. Một bộ integration tests cần bao phủ:

1. RS có thể gọi introspection endpoint qua HTTPS đúng trust.
2. RS Client credential được xác thực đúng.
3. AS trả active=true với scope, aud, exp hợp lệ.
4. AS trả active=false.
5. Token sai audience, token class và scope.
6. Token bị revoke trước exp.
7. AS trả metadata thiếu/khác kiểu.
8. AS trả 401/403 do RS caller identity.
9. AS trả 500 hoặc timeout.
10. Cache có TTL đúng và không giữ active vượt exp.
11. Positive cache stale được giới hạn theo revocation policy.
12. Sender-constrained access token không bị fallback.
13. Các nhánh lỗi không log raw token hoặc Client secret.

### 25.1. Stub AS

Một HTTP stub có thể mô phỏng:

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

**Đừng dùng mốc exp cố định này để chạy test sau thời điểm nó đã qua.** Test nên tính exp từ test clock hoặc inject fake clock tương ứng.

### 25.2. Không dùng stub active=true cho mọi input

Nếu mock AS luôn trả active=true, test có thể che mất hành vi từ chối token unknown, revoked hoặc malformed. Phải có positive và negative fixtures.

### 25.3. Đo telemetry an toàn

- Introspection latency và availability.
- Authentication reject reason categories.
- Audience/scope mismatch.
- Cache hit, expiry và revocation propagation.
- Caller authentication failures.
- DPoP/mTLS proof failures nếu profile được dùng.

Không log raw token, introspection request body, secret hoặc toàn bộ principal attributes.

## 26. Availability và vòng đời principal

### 26.1. AS outage

~~~text
Token được trình
 -> AS introspection unavailable
 -> Không có verified cached state còn hạn
 -> Không có trusted OAuth2AuthenticatedPrincipal
 -> Fail closed
~~~

Một hệ thống có thể dùng positive cache ngắn, nhưng phải chấp nhận revocation lag theo threat model.

### 26.2. Negative caching

Cache invalid result có thể giảm tải nhưng cần chú ý:

- Không coi AS outage là token chắc chắn invalid.
- Không negative-cache quá lâu gây false reject.
- Không dùng raw token làm cache key.
- Chống attacker làm đầy cache bằng hàng triệu token ngẫu nhiên.
- Namespace theo issuer/audience/policy.

### 26.3. Thundering herd

Nhiều requests cùng token có thể đồng thời gọi AS; single-flight hoặc cache ngắn giúp giảm introspection load. Tuy nhiên, một request sau revocation không được dùng result quá TTL.

### 26.4. Không xem principal là session vĩnh viễn

Một principal được tạo lúc token còn active không tự cập nhật khi token expired/revoked. Không lưu nó vào global cache không giới hạn hoặc dùng trong job hàng giờ mà không có reauthorization policy.

### 26.5. Long-running requests

Một request bắt đầu trước exp và commit sau exp cần policy rõ cho API nhạy cảm: có thể recheck trước commit hoặc yêu cầu reauthentication theo threat model. OAuth không định nghĩa một quy tắc duy nhất cho mọi HTTP stream/job.

## 27. Thiết kế domain: principal thành ActorContext tối thiểu

~~~mermaid
flowchart TD
    A["Verified OAuth2AuthenticatedPrincipal"] --> B["Extract trusted subject/tenant/scope"]
    B --> C["Build ActorContext"]
    C --> D["OrdersAuthorizationService"]
    D --> E{"Actor allowed to read order?"}
    E -->|"Không"| F["403/deny"]
    E -->|"Có"| G["Read authorized order"]
~~~

### 27.1. Không truyền full principal xuống repository

Một domain abstraction:

~~~java
record ActorContext(
    String trustedIssuerId,
    String subject,
    String tenantId
) {}

OrderSummary getAuthorizedOrder(
    String orderId,
    ActorContext actor
);
~~~

**ActorContext phải được tạo từ verified claims và trusted policy**; không lấy actor fields tùy ý từ request body.

### 27.2. Giảm coupling framework

- HTTP/security boundary nhận principal.
- Adapter chuẩn hóa subject, Client identity và tenant.
- Domain service áp ownership và permission.
- Repository truy cập dữ liệu trong boundary chính xác.
- Không để mọi business method phải đọc SecurityContextHolder.
- Không chuyển raw access token cho database.

### 27.3. Client-only token

Token cấp theo client_credentials thường đại diện Client/workload, không phải người dùng cuối. API cần delegated user access phải xác minh grant/profile, không tự coi principal.getName() là user ID.

## 28. Case study: orders-api sử dụng OAuth2AuthenticatedPrincipal

### 28.1. Thiết kế

~~~text
Authorization Server: auth.example.vn
Resource Server:      orders-api
Framework:            Spring Security Servlet Resource Server
Token format:         opaque
Authorization scheme: Bearer
Audience:             orders-api
Scope:                orders:read, orders:write
Principal name:       sub nếu AS contract bảo đảm
~~~

### 28.2. Request

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
~~~

AS introspection:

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

Sau xác minh, principal có thể biểu diễn:

~~~text
name = user-42
attributes.aud = ["orders-api"]
authorities include SCOPE_orders:read
~~~

Service tiếp tục kiểm tra order 123 thuộc subject/tenant có quyền.

### 28.3. Sai audience

AS có thể trả active=true cho token thuộc payments-api. **RS phải từ chối** nếu aud không có orders-api, thay vì chỉ dựa vào việc principal được tạo.

### 28.4. Sai scope

Nếu token chỉ có SCOPE_orders:read nhưng gọi POST /orders, policy phải yêu cầu scope viết tương ứng. Chỉ dùng authenticated() không tự bảo vệ quyền thao tác.

### 28.5. Revocation

Sau khi AS revoke, introspection mới phải không tạo principal. Cache có thể tồn tại ngắn hạn theo policy; phải giới hạn delay và hỗ trợ invalidation khi cần.

### 28.6. AS timeout

Không có verified cache hợp lệ thì không tự tạo principal. Phân loại lỗi availability, không thông báo sai rằng credential user chắc chắn expired.

### 28.7. DPoP-bound token

Nếu AS cấp DPoP-bound token với cnf.jkt, cấu hình Bearer introspection đơn thuần không đủ proof-of-possession. RS cần tích hợp DPoP validation thực sự.

## 29. Sai lầm phổ biến

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Cast principal thành DefaultOAuth2User | Sai type trong opaque flow | OAuth2AuthenticatedPrincipal |
| Cast Authentication thành principal | Nhầm abstraction | authentication.getPrincipal() |
| Coi getName là user ID xuyên issuer/grant | Nhầm client_credentials hoặc subject collision | Context issuer/grant |
| Return toàn getAttributes() qua REST | Lộ metadata | DTO field allowlist |
| Cast getAttribute("scope") luôn String | ClassCastException | Type normalize |
| Cast exp luôn Long | Sai khi Spring chuyển Instant | Verify type |
| Attribute thiếu thì cấp quyền mặc định | Privilege escalation | Reject required missing claims |
| Dùng getName làm ownership proof | IDOR/BOLA | Domain authorization |
| Chỉ authenticated() trên mọi route | Scope không được enforce | HTTP/method rules |
| Dùng hasRole cho SCOPE_ | Sai ROLE_ prefix | hasAuthority |
| Map ROLE_ADMIN từ Client header | Privilege escalation | Trusted AS/policy |
| Custom introspector trả principal mọi token | Bypass verification | Delegate thật |
| active=true nhưng bỏ audience check | Cross-resource token reuse | aud validation |
| Cache principal lâu không kiểm tra exp | Revoked/expired token được dùng | Bounded TTL |
| Raw token làm cache key | Token leakage | HMAC digest + context |
| DPoP token xử lý như Bearer | Bỏ proof ownership | RFC 9449 enforcement |
| AS timeout thì fail open | Unauthorized access | Fail closed |
| AS timeout chuyển thành BadOpaqueTokenException | Sai vận hành/UX | Phân loại failure |
| Test chỉ dùng opaqueToken() | Không verify AS | Integration tests |
| Log Authentication.toString() | Metadata/credentials leakage | Safe event schema |
| Dùng ThreadLocal trong reactive flow | Context propagation sai | Reactor Context |

## 30. Ma trận kiểm thử token → principal → authorization

| Tình huống | Kết quả mong đợi |
|---|---|
| AS active=true, còn hạn, aud đúng | Principal sau policy validation |
| AS active=false | Không có trusted principal |
| Token đã expired | Reject |
| Token sai audience | Reject |
| Token thuộc credential class khác AT | Reject |
| RS introspection credential sai | Fail closed, log lỗi hạ tầng an toàn |
| AS HTTP 500/timeout | Không tạo principal giả |
| AS TLS endpoint không đáng tin | Không nhận metadata |
| Thiếu exp khi RS require exp | Reject |
| Thiếu aud khi RS require aud | Reject |
| Scope orders:read | Có authority SCOPE_orders:read |
| Scope có schema khác | Normalize/validate có kiểm soát |
| Token read gọi route write | Deny |
| Token đúng scope nhưng khác tenant | Deny |
| Token đúng scope nhưng không sở hữu object | Deny |
| Principal constructor 3 tham số | Name/attributes/authorities đúng |
| Unknown attribute | Không nâng quyền |
| Name khác sub theo policy | Actor identity mapping đúng |
| JWT vs opaque authentication path | Kiểm tra đúng principal type |
| Custom introspector không delegate | Tests/security review phát hiện |
| Policy decorator aud/exp | Unit tests PASS |
| Now = exp | Reject |
| Positive cache entry quá exp | Không sử dụng |
| AS revoke giữa TTL | Delay trong budget, sau đó reject |
| Cache key thiếu audience | Test phát hiện cross-resource reuse |
| DPoP token thiếu proof | Không downgrade Bearer |
| DPoP proof jti replay | Reject |
| mTLS-bound token sai certificate | Reject |
| MVC @AuthenticationPrincipal đúng filter chain | Inject đúng principal |
| Test login flow khác opaque | Không cast sai type |
| @PreAuthorize không bật method security | Test phát hiện thiếu guard |
| MockMvc opaqueToken() đủ authority | Cho vào route nếu policy cho phép |
| MockMvc opaqueToken() thiếu authority | 403 |
| MockMvc opaqueToken() không gọi AS | Có test tích hợp bổ sung |
| WebFlux dùng blocking Introspector | Review và thay reactive |
| Whole principal bị ghi log | Safe logging tests chặn |
| AS outage không cache | Không fail open |

### 30.1. Test negative authorization end-to-end

~~~text
Given:
  T1 do AS test cấp cho orders-api.
  T2 có audience payments-api.
  T3 đã revoked.

When:
  Gọi orders-api bằng T1, T2, T3.

Then:
  T1 chỉ qua scope/ownership checks phù hợp.
  T2 bị từ chối sai audience.
  T3 bị từ chối inactive.
~~~

Test này phải kiểm tra AS/RS interaction, không chỉ chèn SecurityContext giả.

## 31. Checklist triển khai

- [ ] Biết package và contract OAuth2AuthenticatedPrincipal.
- [ ] Phân biệt raw token, Introspector, principal, Authentication, SecurityContext.
- [ ] Opaque Resource Server cấu hình đúng AS introspection URI và caller credential.
- [ ] Không hardcode secret trong source hoặc logs.
- [ ] AS introspection dùng HTTPS có endpoint verification.
- [ ] Introspector chỉ trả principal sau khi token verified.
- [ ] Custom Introspector không trả principal cho mọi chuỗi token.
- [ ] Có chính sách token class, active, exp, aud, revocation.
- [ ] Required metadata thiếu/type sai phải fail closed.
- [ ] getName không mặc định là user DB ID mọi grant/issuer.
- [ ] getAttribute được kiểm tra null/type.
- [ ] Authorities chỉ ánh xạ từ nguồn tin cậy.
- [ ] SCOPE_ authority được kiểm tra bằng hasAuthority.
- [ ] HTTP/method security bảo vệ scope theo route/action.
- [ ] Domain layer còn kiểm tra tenant, ownership và permission.
- [ ] Không trả nguyên attributes hay principal qua debug endpoint.
- [ ] Không log Authentication/Client secret/raw token.
- [ ] Positive cache TTL không vượt exp/revocation budget.
- [ ] Cache key phân tách issuer, audience, policy; không dùng raw token.
- [ ] Sender-constrained token được xác minh proof đúng profile.
- [ ] Không coi opaqueToken() mặc định là full DPoP support.
- [ ] AS unavailable không làm hệ thống fail open.
- [ ] Phân biệt infrastructure error với token invalid.
- [ ] Security context propagation đúng Servlet/Reactive model.
- [ ] Có MockMvc opaqueToken() tests cho controller/authorities.
- [ ] Có unit tests cho custom Introspector aud/exp/mapping.
- [ ] Có integration tests cho AS timeout, invalid, revoked, TLS, credentials.
- [ ] Test mốc exp và claim normalization.
- [ ] Kiểm tra Spring Security API/BOM trước khi copy builder/snippets.

## 32. Câu hỏi ôn tập

1. OAuth2AuthenticatedPrincipal nằm trong package nào?
2. Nó mở rộng interface nào?
3. getName, getAttributes, getAttribute và getAuthorities khác nhau thế nào?
4. Principal có tự gọi AS introspection không?
5. OpaqueTokenIntrospector có chữ ký trả về gì?
6. Nếu introspector trả principal với quyền admin cho mọi token, hậu quả nào?
7. Authentication khác BearerTokenAuthentication và principal thế nào?
8. Principal mặc định của JWT khác opaque Resource Server ra sao?
9. Vì sao không cast opaque principal thành OAuth2User/OidcUser?
10. Vì sao getName không mặc nhiên là user DB ID?
11. Tại sao issuer và sub cần xét cùng nhau?
12. getAttribute("scope") có chắc là String không?
13. Tại sao exp có thể là Instant thay vì Long?
14. active=true có đủ bảo vệ API đúng audience chưa?
15. Scope được Spring ánh xạ thành GrantedAuthority thế nào?
16. hasAuthority và hasRole khác nhau thế nào với SCOPE_?
17. SCOPE_orders:read có cho xem mọi order không?
18. @AuthenticationPrincipal nhận dữ liệu ở giai đoạn nào?
19. Có nên trả cả getAttributes() qua REST không?
20. Tại sao custom introspector phải delegate tới verifier thật?
21. Tại sao không map ROLE_ADMIN từ Client header?
22. RFC 7662 có bắt buộc exp/aud không?
23. Nếu AS thiếu exp nhưng RS require, cần xử lý gì?
24. Principal được cache có tự biết AS revoke token không?
25. Cache TTL cần giới hạn theo exp thế nào?
26. Vì sao DPoP token cần thêm key binding proof?
27. AS timeout khác active=false như thế nào?
28. MockMvc opaqueToken() kiểm tra được gì, bỏ qua gì?
29. WebFlux yêu cầu ReactiveOpaqueTokenIntrospector vì sao?
30. Vì sao cần domain ownership checks ngoài scope?
31. Một Client-only token có thể được coi là user token không?
32. Các negative tests nào cần có trước khi deploy?

**Ghi nhớ:** **OAuth2AuthenticatedPrincipal là mô hình dữ liệu principal đã được xác thực**, không phải raw token và không phải bộ phận tự kiểm tra token. Với Spring Security opaque Resource Server, **OpaqueTokenIntrospector** xác minh token qua AS rồi trả principal; Spring tạo **BearerTokenAuthentication** trong SecurityContext. Ứng dụng dùng getName/getAttributes/getAuthorities và scope/authority checks cùng domain authorization. **Tạo DefaultOAuth2AuthenticatedPrincipal không đồng nghĩa token hợp lệ**: bắt buộc có nguồn xác minh, active/token class/exp/audience, revocation policy, scope và sender proof nếu cần. Caching/custom mappings và fail-closed behavior phải được kiểm thử riêng.

## Tài liệu chính thức và tiêu chuẩn

- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): cấu hình introspection, authorities, principal và BearerTokenAuthentication.
- [Spring Security — OAuth2AuthenticatedPrincipal Java API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/core/OAuth2AuthenticatedPrincipal.html): contract principal.
- [Spring Security — DefaultOAuth2AuthenticatedPrincipal Java API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/core/DefaultOAuth2AuthenticatedPrincipal.html): constructors và accessors.
- [Spring Security — OpaqueTokenIntrospector Java API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): introspect(String token).
- [Spring Security — SpringOpaqueTokenIntrospector Java API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.html): builder và introspection implementation.
- [Spring Security — Testing OAuth 2.0](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): MockMvc opaqueToken() và custom principal/authorities.
- [Spring Security — Reactive Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): ReactiveOpaqueTokenIntrospector và WebFlux.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active, scope, exp, aud và caller authorization.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access token, grants và Client/RS roles.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer Authorization và error semantics.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoke trước expiration.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): audience/resource restrictions.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof key binding, jti và nonce.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS-bound tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): bảo mật OAuth hiện đại.

**Lưu ý phiên bản:** Cú pháp SpringOpaqueTokenIntrospector.withIntrospectionUri(...).clientId(...).clientSecret(...).build() thuộc builder API của các phiên bản Spring Security mới (từ nhánh 6.5 trở đi); các nhánh cũ có thể dùng constructors/APIs khác. Với dự án thực tế, luôn kiểm tra Java API và BOM của phiên bản đang chạy thay vì giả định mọi ví dụ từ 6.x đến 7.x giống nhau.
