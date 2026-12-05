# Introspection URI trong cấu hình Spring Boot Resource Server

## Mục tiêu học tập

Sau bài **“Introspection URI”** thuộc chương **Spring Boot configuration**, bạn có thể:

- Giải thích **introspection URI** là gì, nó dẫn đến endpoint nào của **Authorization Server (AS)** và tại sao **Resource Server (RS)** dùng endpoint đó khi nhận **opaque access token**.
- Phân biệt chính xác **introspection URI**, **issuer URI**, **authorization endpoint**, **token endpoint**, **revocation endpoint** và **JWKS URI**.
- Cấu hình `spring.security.oauth2.resourceserver.opaquetoken.introspection-uri` cùng credential riêng của RS trong Spring Boot và biết khi nào cần cấu hình `SecurityFilterChain` rõ ràng.
- Mô tả **RFC 7662 Token Introspection**: request `POST`, tham số `token`, xác thực caller, response `active`, `scope`, `aud`, `exp`, và trạng thái revoked.
- Bảo vệ URI và kết nối AS bằng **HTTPS, xác minh TLS, cấu hình đáng tin, giới hạn egress, chống SSRF/redirect**, và tránh gửi Bearer token tới endpoint do Client chỉ định.
- Phân biệt **credential introspection của RS** với **client secret của ứng dụng xin token**; vận hành secrets an toàn trong local, staging và production.
- Kiểm tra **active, audience, scope, expiry và quyền trên object**; hiểu rằng introspection URI đúng mới là điều kiện nền tảng, không tự bảo đảm toàn bộ authorization.
- Xử lý **HTTP 401 do RS caller authentication sai**, `active:false`, AS timeout/5xx, caching và độ trễ thu hồi mà không **fail open**.
- Viết cấu hình, kịch bản kiểm thử AS stub, ma trận sự cố, checklist triển khai và runbook vận hành.

> **Phạm vi phiên bản:** Bài dùng cấu hình properties và DSL tiêu biểu của **Spring Boot 3.x / Spring Security 6.x**. Các major version tương lai có thể đổi API/constructor hoặc hành vi auto-configuration; hãy đối chiếu tài liệu **đúng phiên bản đang triển khai**. Ví dụ `https://auth.example.test` và các giá trị token/secret là **giả lập**, không phải endpoint có thể gọi thật.

## 1. Introspection URI là gì?

**Introspection URI** là địa chỉ endpoint mà RS dùng để gửi **opaque access token** tới AS hoặc dịch vụ xác minh token được AS tin cậy, nhằm hỏi trạng thái và metadata cần cho quyết định truy cập.

Ví dụ:

~~~text
https://auth.example.test/oauth2/introspect
~~~

Trong ứng dụng Spring Boot, trường cấu hình thường dùng là:

~~~properties
spring.security.oauth2.resourceserver.opaquetoken.introspection-uri=https://auth.example.test/oauth2/introspect
~~~

Địa chỉ này **không phải** URI của API nghiệp vụ, không phải chuỗi token, không phải URL redirect của Client và không mặc nhiên là issuer URL. Nó là **đích HTTP mà RS chủ động gọi theo cấu hình bảo mật**.

### 1.1. Bối cảnh OAuth 2.0 opaque access token

Một Client nhận opaque access token từ AS:

~~~json
{
  "access_token": "<OPAQUE_TOKEN_GIA_LAP>",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
~~~

Sau đó Client gọi Resource Server:

~~~http
GET /api/orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer <OPAQUE_TOKEN_GIA_LAP>
~~~

RS **không nên suy quyền bằng cách phân tích chuỗi opaque token**. Thay vào đó, RS dùng introspection URI để truy vấn trạng thái token từ AS theo [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662).

### 1.2. Thông tin RS mong nhận được

Nếu AS coi token đang active và caller có quyền biết metadata:

~~~json
{
  "active": true,
  "client_id": "shopping-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "iss": "https://auth.example.test",
  "exp": 1893492600,
  "token_type": "Bearer"
}
~~~

Nếu token inactive, AS có thể trả:

~~~json
{"active": false}
~~~

**`active` là trường Boolean bắt buộc trong response theo RFC 7662; các metadata khác là tùy chọn.** Spring Security phải nhận response từ endpoint **tin cậy**, rồi ứng dụng vẫn cần kiểm tra **audience, scope và quyền dữ liệu** theo hợp đồng AS–RS.

### 1.3. Không có đường dẫn URI cố định cho mọi Authorization Server

RFC 7662 định nghĩa **protocol introspection**, không bắt buộc mọi AS đặt endpoint ở `/oauth2/introspect`. Tùy nhà cung cấp/hệ thống có thể là:

~~~text
https://auth.example.test/oauth2/introspect
https://identity.example.test/connect/introspect
https://login.example.test/realms/example/protocol/openid-connect/token/introspect
~~~

Đây chỉ là **hình dạng URL minh họa**, không phải hướng dẫn dùng một vendor cụ thể. Không tự ghép `issuer-uri + "/introspect"` rồi coi đường dẫn chắc chắn đúng. Cần lấy endpoint từ tài liệu AS, metadata đáng tin hoặc cấu hình được nhà cung cấp xác nhận.

## 2. Vai trò của URI trong đường xác thực token

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant T as AS Token Store
    participant RS as Spring Boot Resource Server
    participant D as Orders Database

    C->>AS: Token request theo grant và Client policy
    AS->>T: Lưu token state, scope, audience, expiry
    AS-->>C: Opaque access token
    C->>RS: GET /api/orders/123 + Authorization Bearer
    RS->>AS: POST introspection URI + token và RS authentication
    AS->>T: Lookup token và revocation status
    T-->>AS: Active, exp, aud, scope theo policy
    AS-->>RS: Introspection response qua HTTPS
    RS->>RS: Kiểm tra active, audience, scope, expiry
    RS->>D: Kiểm tra subject/tenant có quyền đọc order 123
    D-->>RS: Dữ liệu được phép
    RS-->>C: API response
~~~

Có **ba nhóm đường truyền** riêng:

1. **Client → AS token endpoint:** Client xin access token mới.
2. **Client → RS business API:** Client trình access token để truy cập tài nguyên.
3. **RS → AS introspection URI:** RS xác minh token, không yêu cầu Client tự nói token có hiệu lực hay không.

### 2.1. Trust boundary của introspection

RS thường chuyển tới AS hai loại dữ liệu nhạy cảm:

- **Raw access token** mà Client vừa trình.
- **RS introspection credential** (ví dụ client-id/client-secret riêng của RS) nếu AS yêu cầu.

Do vậy URI không phải chỉ là “một cấu hình HTTP thông thường”. Nếu bị đổi sang endpoint của attacker, RS có nguy cơ **rò cả access token và credential introspection**.

**Endpoint phải lấy từ nguồn cấu hình được kiểm soát; không xây URI từ Host header, X-Introspection-URL, query parameter, token prefix hoặc input của Client.**

### 2.2. Spring Security thực hiện vai trò gì?

Trong ứng dụng Servlet Spring Security cấu hình opaque token, đường xử lý khái niệm là:

~~~text
HTTP Bearer request
  -> SecurityFilterChain
  -> BearerTokenAuthenticationFilter
  -> AuthenticationManager / OpaqueTokenAuthenticationProvider
  -> OpaqueTokenIntrospector
  -> AS introspection URI (HTTP client tin cậy)
  -> OpaqueTokenAuthentication / GrantedAuthorities
  -> authorizeHttpRequests + method/business authorization
~~~

Tên lớp và chi tiết implementation phụ thuộc phiên bản. Điều quan trọng là **introspection URI chỉ phục vụ khâu xác minh token với AS**; các quy tắc route/object vẫn được định nghĩa trong Resource Server.

## 3. Phân biệt introspection URI với những URI khác

Một trong các lỗi cấu hình phổ biến là điền đúng tên miền AS nhưng **sai loại endpoint**.

| Địa chỉ | Chức năng | Bên thường gọi | Có dùng làm `opaquetoken.introspection-uri` không? |
|---|---|---|---|
| **Issuer URI** | Định danh AS/issuer, ví dụ `https://auth.example.test`. | Client/RS theo profile. | **Không tự thay thế introspection endpoint.** |
| **Authorization endpoint** | Điểm bắt đầu user authorization flow. | Browser/Client. | **Không.** |
| **Token endpoint** | Đổi code, refresh token, client credentials để cấp token. | OAuth Client. | **Không.** |
| **Introspection endpoint** | Trả trạng thái token theo RFC 7662. | RS/introspection caller đã được ủy quyền. | **Có, đúng endpoint này.** |
| **Revocation endpoint** | Yêu cầu thu hồi token theo RFC 7009. | Client/caller được phép. | **Không.** |
| **JWKS URI** | Công bố public keys phục vụ xác minh chữ ký JWT/JWS. | JWT verifier. | **Không.** |
| **Business API base URL** | Truy cập orders, payments... | Client. | **Không.** |

### 3.1. `issuer-uri` dùng cho JWT có giống introspection URI không?

Ví dụ cấu hình JWT Resource Server:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://auth.example.test
~~~

Cấu hình opaque token lại dùng:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-rs
          client-secret: ${INTROSPECTION_CLIENT_SECRET}
~~~

**Hai nhánh cấu hình phục vụ hai chiến lược xác minh khác nhau.** Không chuyển `jwt.issuer-uri` sang `opaquetoken.introspection-uri` rồi kỳ vọng Spring tự tìm endpoint từ issuer. Cũng không đưa **JWKS URI** vào cấu hình introspection.

### 3.2. RFC 8414 và khám phá metadata AS

Trong môi trường hỗ trợ [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414), tài liệu metadata AS có thể cung cấp:

~~~json
{
  "issuer": "https://auth.example.test",
  "token_endpoint": "https://auth.example.test/oauth2/token",
  "introspection_endpoint": "https://auth.example.test/oauth2/introspect",
  "introspection_endpoint_auth_methods_supported": [
    "client_secret_basic"
  ]
}
~~~

Đây là **metadata minh họa**. Không phải AS nào cũng công bố trường này; các trường trong metadata có điều kiện/tính tùy chọn theo chuẩn. Ngay cả khi thấy metadata, RS vẫn phải:

1. Tin **issuer và metadata source** đã được phê duyệt.
2. Kiểm tra HTTPS/TLS và tính nhất quán issuer theo profile.
3. Xác nhận endpoint và phương thức caller authentication phù hợp.
4. Không cho Client request tự chỉ định metadata URL tùy tiện.
5. Đưa URI cuối cùng vào cấu hình/registry được quản trị, có audit và kiểm thử.

**Spring Boot opaque-token configuration không nên được mặc định hiểu là tự discovery introspection URI từ issuer**. Nếu cần discovery động, đó là thiết kế riêng phải được kiểm tra SSRF, cache metadata, trust và cập nhật an toàn.

### 3.3. Không nhầm với JWT parser

Một opaque token có thể chứa dấu chấm, chữ số hoặc trông giống JWT vì provider dùng định dạng nội bộ. **Không tự đổi chế độ xác minh dựa trên hình dạng token string.** Hợp đồng AS–RS quyết định sử dụng introspection hay local JWT verification.

## 4. Cấu hình tối thiểu trong Spring Boot

Trong ứng dụng Spring Boot dùng Spring Security, cần dependency Resource Server thích hợp, ví dụ Maven:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
~~~

Tùy BOM/phiên bản, có thể cần các module security cụ thể; hãy dùng **dependency management chính thức** thay vì tự ghép phiên bản không tương thích.

### 4.1. Cấu hình `application.yml`

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-rs
          client-secret: ${OAUTH_RS_INTROSPECTION_SECRET}
~~~

Ba giá trị có ý nghĩa khác nhau:

| Property | Ý nghĩa | Quy tắc bảo vệ |
|---|---|---|
| **introspection-uri** | Địa chỉ AS endpoint nhận RFC 7662 introspection request. | HTTPS, endpoint/issuer tin cậy, không đến từ untrusted request. |
| **client-id** | Danh tính RS/caller introspection đã đăng ký với AS. | Đúng môi trường, đúng quyền; ID không nhất thiết là bí mật. |
| **client-secret** | Credential dùng để caller introspection được AS xác thực. | Không hardcode; inject từ secret manager/runtime. |

**Không đưa Client secret của shopping-web vào đây.** Đối tượng dùng property này là **Resource Server** đang hỏi AS, không phải OAuth Client phía người dùng.

### 4.2. Cấu hình tương đương trong `application.properties`

~~~properties
spring.security.oauth2.resourceserver.opaquetoken.introspection-uri=https://auth.example.test/oauth2/introspect
spring.security.oauth2.resourceserver.opaquetoken.client-id=orders-rs
spring.security.oauth2.resourceserver.opaquetoken.client-secret=${OAUTH_RS_INTROSPECTION_SECRET}
~~~

Tên property và cấu trúc YAML/phẳng tương đương nhau theo cách bind của Spring Boot. **Đừng cấu hình cả hai nguồn khác nhau rồi không kiểm tra giá trị cuối cùng**; cần hiểu precedence của config sources.

### 4.3. Biến môi trường

Spring Boot có cơ chế relaxed binding, nhưng cách rõ nhất khi dùng property file là sử dụng **placeholder secret**:

~~~text
OAUTH_RS_INTROSPECTION_SECRET=<gia-tri-duoc-secret-manager-cung-cap>
~~~

Biến môi trường không tự an toàn tuyệt đối: có thể lộ qua process dump, diagnostics hoặc deployment console nếu phân quyền kém. Trong production, cấp secret trực tiếp từ secret manager/secret injection mechanism được quản trị; **không đưa giá trị thật vào tài liệu, log, Git hoặc CI output**.

### 4.4. Ví dụ cấu hình không an toàn

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: http://auth.internal/introspect
          client-id: orders-rs
          client-secret: my-production-secret-in-git
~~~

Hai lỗi cần nhận diện:

- **HTTP plaintext** có thể làm lộ access token và RS credential trên đường truyền; production phải có cơ chế bảo mật kênh tương đương yêu cầu TLS, ưu tiên HTTPS được xác minh.
- **Hardcoded secret** trong source/config có thể lan sang Git, image, artifacts, support bundle hoặc backup.

Không coi tên miền `internal` là lý do bỏ TLS/cert validation.

## 5. Cấu hình SecurityFilterChain để bảo vệ API

Một `application.yml` đúng chưa tự mô tả **quyền theo endpoint**. Cần cấu hình Spring Security để nhận Bearer access token và áp dụng scope.

Ví dụ Java DSL tiêu biểu cho Servlet Spring Security 6.x:

~~~java
package example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .csrf(csrf -> csrf.disable()) // Chỉ với API thuần Bearer, không dựa cookie
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/*/cancel")
                    .hasAuthority("SCOPE_orders:cancel")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(Customizer.withDefaults()));

        return http.build();
    }
}
~~~

**Giải thích:**

- `oauth2ResourceServer().opaqueToken()` bật pipeline nhận Bearer token và introspection theo cấu hình.
- `hasAuthority("SCOPE_orders:read")` yêu cầu authority được map từ scope của introspection response.
- `STATELESS` phù hợp API không dùng HTTP session làm nguồn xác thực chính.
- `anyRequest().denyAll()` giảm nguy cơ endpoint mới bị mở mặc định.
- Tắt CSRF **chỉ phù hợp khi endpoint không chấp nhận credential tự động gửi bởi browser** như cookie/session. Với BFF/hybrid app cần thiết kế CSRF riêng.

**Lưu ý:** Thứ tự request matcher và cách so path khác nhau theo phiên bản/cấu hình; cần integration test **POST /api/orders/123/cancel** và các biến thể route thật. Không suy từ việc cấu hình introspection URI rằng các route đã được bảo vệ đúng.

### 5.1. Spring Security tạo authority như thế nào?

Với introspection response:

~~~json
{
  "active": true,
  "scope": "orders:read orders:cancel",
  "aud": ["orders-api"]
}
~~~

Một cấu hình opaque-token tiêu biểu của Spring Security ánh xạ thành:

~~~text
SCOPE_orders:read
SCOPE_orders:cancel
~~~

Nó **không tự tạo ROLE_ADMIN** hoặc quyền xem mọi đơn hàng. Spring Security route authorization là một lớp; tầng service vẫn cần kiểm tra **user/tenant/object**.

### 5.2. Nếu custom SecurityFilterChain thay auto-config

Khi ứng dụng tự khai báo `SecurityFilterChain`, không giả định Spring Boot vẫn tự tạo tất cả mặc định security như trước. Hãy bật `oauth2ResourceServer(...opaqueToken(...))` **tường minh**, test cả các route không match, các filter chain khác và endpoint quản trị/actuator.

### 5.3. Phân biệt Servlet và WebFlux

Spring Security hỗ trợ hai stack khác nhau:

- **Servlet / Spring MVC:** `HttpSecurity`, `SecurityFilterChain`, `OpaqueTokenIntrospector`.
- **Reactive / WebFlux:** `ServerHttpSecurity`, `SecurityWebFilterChain`, `ReactiveOpaqueTokenIntrospector` và HTTP client tương ứng.

**Không trộn class/API Servlet với WebFlux** khi cấu hình. Khái niệm introspection URI vẫn giống nhau, nhưng cách dựng HTTP client, timeout và context khác nhau.

## 6. RFC 7662: request đến introspection URI thực sự chứa gì?

Một HTTP request minh họa:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RS_CREDENTIAL_DA_DUOC_BAO_VE>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

Đây là hình dạng thường gặp; AS có thể hỗ trợ/đòi **cơ chế caller authentication khác** theo hợp đồng.

### 6.1. `token` và `token_type_hint`

| Field | Ý nghĩa |
|---|---|
| **token** | Raw token RS muốn hỏi trạng thái; tham số bắt buộc của RFC 7662 introspection request. |
| **token_type_hint** | Gợi ý loại token, có thể giúp AS lookup; tùy chọn, không phải chứng cứ xác minh type. |

Token có thể được gửi dưới dạng form-urlencoded; không viết raw token ra URL/query string vì dễ bị ghi trong access logs, browser history, reverse proxy logs.

### 6.2. Caller authentication

RS cần được AS cho phép introspect để tránh endpoint trở thành **token-state oracle** cho mọi người. Với cấu hình Boot `client-id/client-secret`, cách xác thực điển hình là **HTTP Basic client authentication** qua TLS.

Một số AS dùng:

- **mTLS client authentication**.
- **private_key_jwt / signed Client assertion**.
- **Bearer token riêng để gọi introspection**.
- Các cơ chế khác theo chính sách AS.

**Nếu AS đòi phương thức không được auto-configuration hỗ trợ, cần triển khai custom OpaqueTokenIntrospector/HTTP client phù hợp**. Không “chữa” bằng cách đưa secret lên query hoặc bỏ xác thực endpoint.

### 6.3. Response active

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "client_id": "shopping-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "iss": "https://auth.example.test",
  "exp": 1893492600,
  "token_type": "Bearer"
}
~~~

**`active: true` chỉ là thông tin token đang được AS coi là active cho caller/điều kiện hiện tại.** Nó không thay:

- Audience restriction của orders-api.
- Scope của endpoint đang gọi.
- Sender binding nếu token là mTLS/DPoP-bound.
- Quyền trên object và tenant.
- Các policy riêng của nghiệp vụ (ví dụ trạng thái đơn hàng).

### 6.4. Response inactive

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

RFC 7662 cho phép AS trả `active:false` khi token không tồn tại, hết hạn, bị revoke hoặc caller không có quyền biết metadata. Trong trường hợp này RS không nhận token.

**HTTP 200 không đồng nghĩa token active.** Phải kiểm tra trường `active` Boolean. Response thiếu `active` hoặc có `"active": "true"` dạng chuỗi **không đúng schema tin cậy**.

### 6.5. Lỗi introspection không phải inactive

| Trả về từ AS/HTTP client | Được phép kết luận |
|---|---|
| HTTP 200, JSON `{"active":false}` | Token inactive theo AS/caller. |
| HTTP 200, JSON `{"active":true}` và metadata hợp lệ | Qua bước active; vẫn cần audience/scope/policy. |
| HTTP 401/403 do RS credential sai | **RS caller không được xác thực/ủy quyền**; chưa có kết luận token. |
| Timeout, TLS handshake error, 429/5xx | AS/đường xác minh đang lỗi; **unverifiable**. |
| HTTP 200 nhưng JSON hỏng/thiếu active/sai type | Response không đáng tin; không cấp quyền. |
| HTTP redirect tới host khác | Cần policy chặn/kiểm tra; không tự forward raw token/secret. |

Khi không có kết quả tin cậy còn hạn, RS phải **fail closed**. Cần phân loại lỗi availability khác invalid token để không kích hoạt Client refresh/login loop sai nguyên nhân.

## 7. Introspection URI và cấu hình theo môi trường

Một tổ chức thường có **local, test, staging, production**. Mỗi môi trường có issuer, client registration, token DB và credential riêng.

### 7.1. Ví dụ profile configuration

`application.yml` chỉ khai báo những phần chung:

~~~yaml
spring:
  application:
    name: orders-api
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH_INTROSPECTION_URI}
          client-id: ${OAUTH_INTROSPECTION_CLIENT_ID}
          client-secret: ${OAUTH_RS_INTROSPECTION_SECRET}

security:
  expected-audience: ${OAUTH_EXPECTED_AUDIENCE}
~~~

Môi trường production cung cấp các giá trị từ deployment/secret infrastructure:

~~~text
OAUTH_INTROSPECTION_URI=https://auth.example.test/oauth2/introspect
OAUTH_INTROSPECTION_CLIENT_ID=orders-rs-prod
OAUTH_EXPECTED_AUDIENCE=orders-api-production
OAUTH_RS_INTROSPECTION_SECRET=<PROTECTED_SECRET_NOT_IN_GIT>
~~~

Môi trường staging dùng endpoint, Client registration và audience **tách biệt**. Không sao chép credential production vào dev chỉ để “đỡ tạo tài khoản”.

### 7.2. Thứ tự ưu tiên cấu hình (property sources)

Spring Boot có nhiều nguồn cấu hình như:

- `application.yml` / `application.properties`.
- Profile-specific configuration.
- Environment variables và command-line arguments.
- Secret manager/config server hoặc cơ chế injection khác.

**Giá trị cuối cùng là kết quả precedence của các nguồn thực tế.** Một biến môi trường hoặc startup argument ngoài dự kiến có thể ghi đè URI đúng trong YAML. Cần kiểm tra **cấu hình hiệu lực sau khi bind** theo cách **không in credential**.

### 7.3. Không công khai toàn bộ Actuator /env

Endpoint /actuator/env, /configprops hoặc debug endpoint có thể hiển thị cấu hình ứng dụng. Dù Spring Boot thường có các cơ chế sanitize thông tin nhạy cảm theo phiên bản, **đừng dựa duy nhất vào masking mặc định**:

- Hạn quyền truy cập Actuator.
- Không export client-secret ra log/trace/metrics.
- Khi hiển thị introspection URI để chẩn đoán, chỉ hiển thị host/path đã phê duyệt và không kèm userinfo/secret/query.
- Không nhúng credential trong URL theo dạng `https://user:password@host/path`.

### 7.4. Fail fast khi cấu hình không hợp lệ

Với production, nên kiểm tra khi startup/deployment:

- Introspection URI được cung cấp, là URI tuyệt đối.
- Scheme HTTPS; host/path nằm trong allowlist đáng tin.
- Không chứa username/password trong URL, query chứa secret hoặc fragment.
- Client ID không rỗng và đúng AS registration.
- Credential được cung cấp an toàn; không in ra error message.
- Expected audience có giá trị đúng môi trường.
- Health/readiness probe cho thấy cấu hình ứng dụng sẵn sàng mà không phát tán token test.

**Startup validation không chứng minh AS luôn sẵn sàng**. Probe thực tế phải được thiết kế để không ghi credential/token vào logs và không khiến AS bị spam request.

## 8. Cấu hình URI là một trust anchor, không phải dữ liệu người gọi

### 8.1. SSRF và credential exfiltration

Mẫu sai nghiêm trọng:

~~~java
// ANTIPATTERN: Client quyết định địa chỉ mà server sẽ gửi token đến.
String url = request.getHeader("X-Introspection-URI");
httpClient.post(url, rawBearerToken, rsSecret);
~~~

Nếu attacker chỉ định `https://attacker.example/collect`, RS có thể chuyển raw token và credential RS ra ngoài. Đây là **Server-Side Request Forgery (SSRF) kết hợp credential exfiltration**, không phải lỗi mạng đơn thuần.

**Mẫu đúng:** Lấy URI từ cấu hình bảo mật server-side đáng tin, không từ HTTP request/tenant string chưa được xác minh.

### 8.2. Nguy cơ redirect

Nếu introspection endpoint trả HTTP 302/307 sang host khác, một HTTP client có thể tự theo redirect tùy cấu hình. Với request chứa Authorization Basic và raw token, **đi theo redirect không kiểm soát** có nguy cơ gửi credential sang host khác.

Thiết kế an toàn thường:

- Không cho tự động follow cross-host redirects trên introspection POST.
- Xem redirect không nằm trong hợp đồng AS như một lỗi cấu hình hoặc sự cố.
- Nếu cần đổi endpoint, cập nhật config tin cậy có review/rollout.
- Test cả HTTP client/proxy/redirect policy thực tế; đừng dựa vào giả định tất cả client xử lý redirect giống nhau.

### 8.3. DNS, TLS và egress

| Rủi ro | Kiểm soát |
|---|---|
| DNS bị thao túng/AS hostname trỏ IP trái phép | Dùng hostname tin cậy, DNS policy, network egress controls. |
| Chứng chỉ AS sai hostname/hết hạn | Xác minh TLS chain và hostname; fail closed. |
| Bypass certificate validation vì “AS nội bộ” | **Không làm**; dùng CA/trust store chính thức. |
| Proxy ghi Basic credential hoặc token body | TLS phù hợp, redaction, hạn quyền proxy logs. |
| Egress rộng tới Internet | Chỉ cho RS gọi AS/collector đã phê duyệt khi khả thi. |
| URI có userinfo/query/fragment không mong đợi | Validate/reject; không nhúng secret vào URL. |
| AS mới trong staging bị dùng nhầm ở production | Issuer/resource env separation, deployment validation, integration tests. |

**HTTPS là điều kiện quan trọng nhưng không đủ**: nếu cấu hình trỏ tới một HTTPS endpoint của attacker, TLS vẫn “hợp lệ” nhưng token sẽ bị gửi sai đích. Cần **trust của đích** và **tính toàn vẹn của config**.

## 9. Introspection URI đúng vẫn chưa bảo đảm token hợp lệ cho API

Cấu hình `introspection-uri` cho biết **nơi hỏi AS**. Nó không tự định nghĩa API này được nhận token cho audience nào.

Giả sử AS trả:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["payments-api"]
}
~~~

Nếu API `orders-api` chỉ nhìn `active:true` và `SCOPE_orders:read`, token dành cho payments-api có thể bị chấp nhận sai đích. Đó là **cross-resource token substitution**.

### 9.1. Các lớp validation khác nhau

| Bước | Câu hỏi | Cơ chế |
|---|---|---|
| AS trust | Kết quả đến từ introspection endpoint/issuer đã được phê duyệt? | Trusted URI, TLS, caller authentication. |
| Token active | AS có công nhận token cho caller? | `active` Boolean của RFC 7662. |
| Audience | Token dành cho orders-api? | `aud` hoặc bằng chứng resource-binding tin cậy khác. |
| Scope | Token có `orders:read` cho GET? | SCOPE_ authorities/route policy. |
| Time/state | Token chưa hết hạn/revoked, không dùng cache stale? | AS state, `exp`, TTL và policy. |
| Sender binding | Token DPoP/mTLS-bound có proof hợp lệ? | RFC 8705/9449 khi áp dụng. |
| Object/tenant | Chủ thể được xem đơn 123? | Business authorization của RS. |

**Mỗi RS cần xác minh audience của chính mình**. Không lấy expected audience từ header `X-Audience` của Client, không so prefix/wildcard mơ hồ.

### 9.2. Scope có đủ cũng không thay audience

~~~text
Token O:
    active = true
    aud = ["payments-api"]
    scope = "orders:read"

RS = orders-api:
    REQUIRED aud = orders-api
    => DENY, dù scope text chứa "orders:read".
~~~

Scope xác định **hành động**; audience xác định **tài nguyên đích**. Chúng là các ranh giới độc lập.

### 9.3. Missing `aud` phải được xử lý theo contract

RFC 7662 không bắt buộc AS trả `aud` trong mọi response. Nếu ứng dụng yêu cầu audience restriction:

- Ưu tiên cấu hình AS trả audience đã cấp cho RS caller.
- Hoặc dùng cơ chế resource/issuer partitioning khác đã được thiết kế rõ và đáng tin.
- Nếu không có bằng chứng tương đương, **từ chối** thay vì mặc định “token dùng cho mọi API”.

Một Client có thể yêu cầu resource bằng [RFC 8707](https://www.rfc-editor.org/rfc/rfc8707) nếu AS hỗ trợ, nhưng **AS quyết định audience thực cấp**; RS không tin Client tự khai đã yêu cầu đúng resource.

## 10. Tùy biến OpaqueTokenIntrospector để enforce audience

Cấu hình tối giản của Spring Security giúp xác thực Bearer token bằng introspection, nhưng **ứng dụng không được giả định audience đúng tự động được enforce theo tên của API**. Nên có một **lớp kiểm tra audience** trên metadata trả về từ AS tin cậy.

### 10.1. Ví dụ decorator cho Servlet Spring Security 6.x

~~~java
package example.orders.security;

import java.util.Collection;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Configuration
public class OpaqueIntrospectionConfiguration {

    @Bean
    OpaqueTokenIntrospector audienceCheckingIntrospector(
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String introspectionUri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String rsClientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String rsSecret,
            @Value("${security.expected-audience}")
            String expectedAudience) {

        OpaqueTokenIntrospector delegate =
            new NimbusOpaqueTokenIntrospector(
                introspectionUri, rsClientId, rsSecret);

        return token -> {
            OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);
            Object rawAud = principal.getAttribute("aud");

            boolean accepted = expectedAudience.equals(rawAud)
                || (rawAud instanceof Collection<?>
                    && ((Collection<?>) rawAud).contains(expectedAudience));

            if (!accepted) {
                throw new BadOpaqueTokenException("Token audience is not accepted");
            }
            return principal;
        };
    }
}
~~~

Cấu hình thêm:

~~~yaml
security:
  expected-audience: orders-api
~~~

**Tại sao ví dụ này quan trọng?**

1. **delegate.introspect(token)** truy vấn AS theo URI và credential của RS.
2. Chỉ khi delegate cung cấp **principal đã được xác minh** mới xem xét metadata audience.
3. So sánh audience bằng **exact equality**, không dùng `startsWith`, substring hoặc wildcard.
4. Trường `aud` thiếu hoặc không phải kiểu hợp lệ → không match → **reject**.
5. **expectedAudience** đến từ cấu hình server, **không phải header do Client gửi**.
6. Exception không chứa raw token hoặc secret.

**Giới hạn của ví dụ:** Đây là hướng dẫn theo API Spring Security 6.x, không phải đoạn code bảo đảm tương thích mọi version. Production cần kiểm tra contract dữ liệu `aud` mà AS trả, kiểm thử token type, issuer và temporal constraints, đồng thời sử dụng implementation/constructor đúng version.

### 10.2. Gắn bean introspector vào SecurityFilterChain

Nếu Spring Boot tự nhận bean **OpaqueTokenIntrospector** trong stack đang dùng, bean có thể được dùng cho cấu hình opaque token. Để dễ hiểu và tránh cấu hình mơ hồ, có thể gắn tường minh:

~~~java
@Bean
SecurityFilterChain apiSecurity(
        HttpSecurity http,
        OpaqueTokenIntrospector audienceCheckingIntrospector)
        throws Exception {

    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(opaque ->
                opaque.introspector(audienceCheckingIntrospector)));

    return http.build();
}
~~~

Đây là **biến thể thay thế** method `apiSecurity` ở mục 5, **không được dán thêm thành SecurityFilterChain thứ hai cùng match mọi request**. Trong dự án thực tế, hãy gộp matcher, CSRF/session policy, role/scope rules và custom introspector vào **một cấu hình có thứ tự rõ ràng**.

### 10.3. Nếu AS hỗ trợ multi-audience

Một token có:

~~~json
{"active": true, "aud": ["orders-api", "inventory-api"], "scope": "orders:read"}
~~~

có thể qua bước audience của orders-api nếu chính sách AS cho phép token đa tài nguyên. Nhưng **mọi RS vẫn kiểm tra scope, quyền dữ liệu riêng**. Multi-audience tăng số nơi token có thể bị replay nếu lộ, nên chỉ dùng khi có nhu cầu rõ.

### 10.4. Không dùng audience từ URL request

Mẫu sai:

~~~text
expectedAudience = request.headers["X-Audience"]
expectedAudience = request.parameters["audience"]
expectedAudience = request.host
~~~

Một Client có thể cố gửi token dành cho payments-api rồi đặt `X-Audience: payments-api` để hợp thức hóa request ở orders-api. **RS phải so với audience mà AS/kiến trúc đã ấn định cho chính RS**.

## 11. Phương thức xác thực caller tại introspection endpoint

Hai hệ thống có cùng introspection URI nhưng khác **caller authentication method** có thể hoạt động hoàn toàn khác.

### 11.1. Client secret Basic theo cấu hình phổ biến

Khi RS có `client-id` và `client-secret`, HTTP client có thể dùng **Basic authentication** với AS:

~~~http
Authorization: Basic <BASE64_CUA_RS_CLIENT_ID_VA_SECRET>
~~~

**Base64 không phải mã hóa bảo mật**. Credential phải được bảo vệ bởi TLS, lưu trong secret manager và không ghi log.

### 11.2. Các lựa chọn khác

| Phương thức | Cơ chế | Khi cần chú ý |
|---|---|---|
| **client_secret_basic** | RS gửi client_id/secret qua HTTP Basic với AS. | Thường được cấu hình trực tiếp bằng Boot properties. |
| **client_secret_post** | RS gửi client credential trong form body nếu AS cho phép. | Body chứa secret; phải tắt capture logs/traces và kiểm tra hỗ trợ của HTTP client. |
| **private_key_jwt** | RS ký Client assertion bằng khóa riêng. | Key management/rotation, audience assertion, exp/jti, AS policy. |
| **mTLS** | RS xác thực bằng chứng chỉ TLS Client. | Key/cert lifecycle, TLS termination và binding. |
| **Bearer caller credential** | Token riêng dùng để gọi introspection. | Token này có audience/quyền/TTL riêng, không nhầm access token ứng dụng. |

**Không mặc định ba Boot properties `introspection-uri`, `client-id`, `client-secret` hỗ trợ mọi phương thức trên.** Với mTLS/private_key_jwt hoặc các profile đặc thù, cần custom HTTP client/Introspector theo version, được test với AS.

### 11.3. AS có thể giới hạn metadata theo caller

Ví dụ orders-rs chỉ được AS xác minh token dành cho orders-api; payments-rs được xác minh token payments-api. AS có thể trả:

~~~json
{"active": false}
~~~

khi một caller không có quyền biết token thuộc miền khác. Điều đó không thay nghĩa của `active:false` theo caller, nhưng giúp giảm tiết lộ metadata `sub`, `client_id`, `scope` của API khác.

**Một RS credential bị lộ không nên có quyền tra cứu mọi token của cả tổ chức.** Hạn quyền introspection caller, phân tách tenant/API, audit và rate limit.

### 11.4. Xoay credential introspection

Nếu AS vô hiệu secret cũ nhưng RS chưa nạp secret mới, tất cả request cần introspection có thể lỗi, dù access token của Client vẫn active.

Các bước an toàn:

1. Kiểm kê mọi RS instance/region và gateway dùng credential cũ.
2. Cấp credential mới ở AS theo policy.
3. Phân phối qua secret manager, canary trước rồi rolling deploy.
4. Kiểm thử một token active và một token inactive qua introspection.
5. Kiểm tra `aud`/`scope`/metadata vẫn đúng caller policy.
6. Vô hiệu credential cũ (ngay nếu nghi bị lộ; sau overlap ngắn nếu planned rotation và AS hỗ trợ).
7. Theo dõi AS 401/403 introspection caller errors, RS 503/401 và cache freshness.

**Đổi RS introspection secret không tự thu hồi access token của Client.** Khi có compromise, cần đánh giá riêng các token/grant có thể bị lạm dụng.

## 12. Timeout và circuit breaker cho URI introspection

Opaque token introspection bổ sung một phụ thuộc mạng vào đường xử lý API. Cần dự trù thời gian, retry và hiệu năng thay vì để HTTP client chờ vô hạn.

### 12.1. Mô hình latency

~~~text
T_API =
    T_gateway
  + T_bearer_extraction
  + T_introspection_or_cache
  + T_route_authorization
  + T_business_authorization
  + T_database_and_business
~~~

Một introspection mất 30 ms có thể là phần lớn latency của API vốn chỉ xử lý vài ms. **Số liệu phải đo thực tế** theo service/region, có phân biệt cache hit/miss và AS p95/p99.

### 12.2. Những timeout cần có

- **Connection timeout:** giới hạn thời gian kết nối đến AS.
- **Read/response timeout:** giới hạn chờ AS trả kết quả.
- **Request deadline:** tổng ngân sách của request API; không để introspection ăn hết.
- **Connection pool timeout/size:** tránh thread pool RS bị giữ khi AS chậm.
- **DNS/TLS timeout:** cần được theo dõi theo client/network stack.

**Cách cấu hình timeout phụ thuộc HTTP client bên trong OpaqueTokenIntrospector và phiên bản Spring.** Không giả định `spring.security.oauth2.resourceserver.opaquetoken.introspection-uri` tự cấu hình timeout, pool hoặc retry.

### 12.3. Custom HTTP client theo phiên bản

Ở các bản Spring Security có constructor/builder hỗ trợ `RestOperations` hoặc `RestClient`, bạn có thể tạo HTTP client với timeout, TLS, redirect policy và connection pooling, rồi đưa vào Introspector. Nhưng API cụ thể có thể khác giữa phiên bản; cần tra đúng Javadoc của dependency đang dùng.

Mã giả kiến trúc:

~~~text
trustedUri = readValidatedConfig("introspection-uri")
client = buildHttpClient(
    connectTimeout = bounded,
    readTimeout = bounded,
    redirectPolicy = rejectUnexpectedCrossHostRedirects,
    TLS = verifyServerCertificateAndHostname,
    maxConnections = bounded
)

introspector = createOpaqueTokenIntrospector(
    uri = trustedUri,
    auth = introspectionCallerCredentialsFromSecretManager,
    httpClient = client
)
~~~

Đây **không phải Java API đầy đủ**, mà là yêu cầu để hiện thực theo version hiện hành. Điều quan trọng là **không để đường HTTP fallback sang URL/token validation không đáng tin**.

### 12.4. Retry phải có ngân sách

Một số lỗi mạng/5xx có thể retry có giới hạn với backoff/jitter, nhưng cần tránh:

- Retry vô hạn một `active:false` (đây là kết quả hợp lệ, không phải outage).
- Retry hàng loạt khi AS rate limit 429 và làm quá tải thêm.
- Retry bằng cách đổi URI sang host khác do request cung cấp.
- Retry POST introspection với logging body/Basic credential.
- Retry timeout mà không có overall deadline.
- Giải quyết AS outage bằng **permitAll** hoặc bỏ introspection.

### 12.5. Circuit breaker và fail closed

~~~mermaid
flowchart TD
    A["RS nhận opaque token"] --> B{"Có cache tin cậy còn TTL và đúng ngữ cảnh?"}
    B -->|"Có"| C["Validate metadata, audience, scope, expiry, object"]
    B -->|"Không"| D{"Circuit/AS sẵn sàng gọi?"}
    D -->|"Không"| E["Fail closed; dependency unavailable"]
    D -->|"Có"| F["POST trusted introspection URI"]
    F --> G{"Kết quả có đáng tin?"}
    G -->|"active=true"| C
    G -->|"active=false"| H["Từ chối invalid_token"]
    G -->|"Timeout, 401 caller, 5xx, schema lỗi"| E
    C --> I{"Mọi policy đạt?"}
    I -->|"Có"| J["Cho phép business request"]
    I -->|"Không"| K["401/403 tùy lý do"]
~~~

Nếu AS không sẵn sàng, RS **không tự giả định token active**. Một cache đã xác minh còn hạn có thể được dùng theo policy; ngoài phạm vi đó cần từ chối an toàn.

## 13. Caching introspection: tiết kiệm AS nhưng kéo dài cửa sổ revoke

### 13.1. Vì sao cache là quyết định security?

Nếu mỗi request đều gọi AS, RS có thể nhận biết trạng thái revoke khá nhanh nhưng phải trả chi phí network/AS DB. Nếu cache `active:true`, RS giảm latency và tải nhưng có thể tiếp tục chấp nhận token vừa bị thu hồi.

**Không giả định Spring Security opaque-token mode tự có một positive introspection cache tiêu chuẩn với TTL đúng yêu cầu**. Nếu muốn cache, phải xác minh behavior của implementation đang dùng hoặc chủ động triển khai với contract rõ.

### 13.2. Giới hạn TTL theo `exp`

Giả sử AS trả:

~~~json
{"active": true, "scope": "orders:read", "aud": ["orders-api"], "exp": 1893492600}
~~~

Khi đó:

~~~text
remainingLifetime = max(0, expUnixSeconds - nowUnixSeconds)
positiveCacheTTL = min(maxConfiguredTTL, remainingLifetime)
~~~

Nếu AS không trả `exp`, chính sách positive cache vẫn cần TTL **hữu hạn** và được phê duyệt. Không bao giờ kéo dài token sau `exp` chỉ vì AS đang outage.

### 13.3. Ví dụ revocation lag

~~~text
10:00:00  RS introspect Token A; active=true; cache 30 giây.
10:00:05  AS revoke Token A.
10:00:12  RS có thể còn cache active.
10:00:30  RS cache hết hạn; introspect lại; AS trả active=false.
~~~

Trong ví dụ giản lược, AS revoke ở giây thứ 5 còn tạo tối đa gần **25 giây** chấp nhận do RS cache trước đó. Thực tế cần tính:

- AS database/replica propagation.
- Cache nội bộ của AS/introspection service.
- Gateway và RS cache nhiều instance.
- Event invalidation và retry.
- Request đã vượt lớp auth khi AS vừa revoke.

**Revocation SLO phải đo toàn tuyến**, không chỉ lấy TTL của một RS.

### 13.4. Cache key theo đúng caller/issuer

Một cache chia sẻ global chỉ theo raw token có thể lẫn metadata giữa các RS:

~~~text
orders-rs introspect Token O -> active=true, aud=orders-api
payments-rs đọc cùng cache entry -> bị đánh lừa nếu bỏ audience
~~~

Khi AS trả metadata khác nhau theo caller, cache nên có ngữ cảnh:

~~~text
cacheNamespace = (trustedIssuer, rsCallerIdentity, tenantContext, tokenType)
cacheKey = HMAC(cacheKeySecret, opaqueToken)
cacheValue = trustedIntrospectionMetadataWithTTL
~~~

Mẫu trên là **khái niệm**. Không ghi raw token vào cache key hiển thị trong logs/metrics, và luôn đánh giá audience/scope/authorization theo policy hiện hành.

### 13.5. Negative cache cũng cần cân nhắc

Cache `active:false` có thể làm giảm tải AS khi bị token guessing, nhưng đồng thời có thể khiến token vừa cấp bị từ chối tạm thời nếu AS read replicas chưa đồng bộ. Cần chính sách TTL âm riêng, thời gian phát hành, consistency và anti-enumeration. **Không cache lỗi AS timeout/401 caller như `active:false`** nếu không có kết quả RFC 7662 tương ứng.

## 14. Multi-environment và multi-issuer: chọn URI đúng miền tin cậy

### 14.1. Tách production và staging

| Môi trường | Trusted introspection URI | Expected audience | RS caller |
|---|---|---|---|
| **Staging** | `https://auth-staging.example.test/oauth2/introspect` | `orders-api-staging` | `orders-rs-staging` |
| **Production** | `https://auth.example.test/oauth2/introspect` | `orders-api-production` | `orders-rs-prod` |

**Không nhận token staging tại production** chỉ vì hai hệ thống có cùng scope `orders:read`. Cần kiểm tra issuer/trust boundary, audience và nguồn metadata.

### 14.2. Một API có nhiều tenant/AS

Một số API hợp pháp nhận token từ nhiều AS/tenant. Khi đó chỉ một URI chung có thể không đủ. Nhưng **không được lấy trực tiếp địa chỉ AS từ token do Client trình**, vì opaque token không được dùng làm nguồn chọn URL tùy ý và có thể gây SSRF/token exfiltration.

Mô hình đúng hơn:

1. Đăng ký danh sách AS/tenant được tin cậy ở server.
2. Ánh xạ route/hostname tenant **được chứng thực** hoặc binding đáng tin sang cấu hình AS.
3. Chọn đúng introspection URI **từ registry allowlist**, không từ dữ liệu Client chưa xác minh.
4. Dùng credential RS riêng cho từng AS và policy audience/scope tương ứng.
5. Không chia sẻ positive cache chéo issuer/tenant/caller.
6. Test token của AS A không được chấp nhận theo cấu hình AS B.
7. Có quy trình thêm/xóa issuer và rotate keys/creds với change control.

### 14.3. Gateway không thay thế audience

Khi gateway nhận `https://api.example.test/orders/**` và chuyển đến orders-api, việc client kết nối cùng gateway hostname không cho phép token của payments-api đi qua orders-api.

Nếu gateway xác minh thay backend:

- Gateway phải xác định audience theo **route/backend thực**.
- Metadata chuyển tới backend phải có tính toàn vẹn và xác thực.
- Phải chặn direct-backend bypass hoặc có kiểm tra tương đương.
- Backend vẫn làm object/tenant authorization.

**Không coi `X-Verified-Audience` hoặc `X-User` do Client tự gửi là chứng cứ tin cậy**.

### 14.4. Không forward opaque token sai audience giữa microservices

Nếu orders-api cần gọi payments-api, **không forward nguyên Bearer token chỉ có aud=orders-api** rồi hy vọng payments-api chấp nhận. Cần token mới đúng audience, thông qua grant/policy AS, hoặc token exchange/on-behalf-of khi AS hỗ trợ và việc delegation được phê duyệt.

**URI introspection đúng không thể làm một token sai audience trở thành hợp lệ**. Nó chỉ giúp hỏi AS về ràng buộc thật của token.

## 15. Logging, tracing và dữ liệu nhạy cảm khi gọi introspection URI

HTTP client dành cho introspection có thể là một nguồn lộ credential lớn nếu bật debug.

### 15.1. Dữ liệu tuyệt đối không ghi nguyên văn

- `Authorization: Bearer <raw token>` từ Client tới RS.
- `Authorization: Basic ...` hoặc Client assertion của RS tới AS.
- Form body `token=<raw opaque access token>`.
- Response body chứa `sub`, `client_id`, scope/audience/tenant khi không cần.
- HTTP client request/response dumps, retry exception có header/body.
- Query string nếu lỡ đặt token trong URL.
- Raw cache key có token và secrets từ configuration properties.
- Actuator /env hoặc config dump tiết lộ client-secret.

### 15.2. Trace attributes an toàn hơn

~~~text
span.name = "POST /oauth2/introspect"
http.request.method = "POST"
http.route = "/oauth2/introspect"
http.response.status_code = 200
security.introspection.outcome = "active"
security.introspection.latency_bucket = "10-50ms"
security.dependency = "authorization-server"
~~~

Các attribute `security.*` là **custom fields minh họa**, không phải convention bắt buộc. Dùng route template, error class, latency; không đính kèm token, secret hay full metadata.

### 15.3. Dữ liệu quan sát cần cho vận hành

| Metric/event | Mục đích |
|---|---|
| Introspection request rate theo RS/env | Phát hiện lưu lượng tăng bất thường. |
| Introspection p50/p95/p99 latency | Quan sát phụ thuộc AS. |
| Active/inactive counts | Hiểu failure pattern, không tiết lộ raw token. |
| AS 401/403 caller authentication failures | Phát hiện RS credential/config sai. |
| AS 429/5xx/timeouts | Phát hiện AS quá tải/outage. |
| Cache hit/miss và TTL distribution | Đo hiệu năng và freshness. |
| Wrong-audience rejection | Phát hiện token dùng sai API hoặc cache sai. |
| Revocation propagation lag | Đo AS/RS nhận biết trạng thái revoked. |
| Configured URI identity/hostname approved | Phát hiện cấu hình nhầm môi trường, không log secret. |

Không dùng giá trị Bearer token hoặc subject thô làm **metric label** vì vừa lộ credential vừa gây **high-cardinality**.

## 16. Xử lý HTTP lỗi tại Resource Server đúng ngữ nghĩa

Một bảng phân loại giúp tránh việc token Client bị “đăng nhập lại vô hạn” khi lỗi thực sự là AS outage:

| Trường hợp | RS có bằng chứng gì? | Hành vi thường phù hợp |
|---|---|---|
| Không có Bearer token trên protected route | Thiếu credential. | **401** Bearer challenge. |
| Introspection HTTP 200, `active:false` | Token inactive theo AS/caller. | **401 invalid_token**. |
| `active:true`, audience không đúng RS | Token không hợp lệ tại RS này. | **401 invalid_token** thường phù hợp. |
| Audience đúng, thiếu scope endpoint | Token chưa được cấp thao tác. | **403 insufficient_scope**. |
| Scope đủ nhưng object/tenant không được phép | Không đủ quyền dữ liệu. | **403/404** theo business policy. |
| AS timeout/5xx, không có cache hợp lệ | Chưa xác minh được token. | **Fail closed**, có thể trả **503**. |
| AS 401 vì RS credential sai | RS không được AS xác thực. | **Fail closed**; xử lý cấu hình/secret; không quy user sai token. |
| AS trả JSON thiếu `active` hoặc sai kiểu | Response không hợp đồng. | Không cấp quyền; cảnh báo dependency/schema. |
| AS TLS/certificate không tin cậy | Chưa xác minh được AS. | Fail closed, khắc phục TLS/trust store. |

Ví dụ `401 invalid_token`:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

Ví dụ `403 insufficient_scope`:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:cancel"
Cache-Control: no-store
~~~

Ví dụ `503` khi AS không sẵn sàng:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Cache-Control: no-store

{"error":"authorization_dependency_unavailable"}
~~~

**503 body là quy ước API minh họa**, không bắt buộc của RFC 7662. Trong từng phiên bản Spring Security, exception translation mặc định có thể xử lý lỗi introspection khác nhau; muốn phân biệt 503/401 phải **thiết kế exception classification/handler và kiểm thử thực tế**. Điều không thay đổi là **không được fail open**.

## 17. Case study: URI introspection nhầm endpoint và môi trường

### 17.1. Bối cảnh

Một hệ thống đơn hàng:

- **AS production:** `https://auth.example.test`.
- **AS staging:** `https://auth-staging.example.test`.
- **RS Spring Boot:** `orders-api`.
- **Expected audience:** `orders-api-production`.
- **Credential introspection:** `orders-rs-prod`, lưu trong secret manager.
- **Opaque Bearer token:** sống 10 phút, scope `orders:read`.
- **Gateway:** chuyển request đến orders-api; không thay quyền AS.
- **Cache nếu có:** TTL dương tối đa 15 giây theo giả định.

AS công bố:

~~~text
issuer                = https://auth.example.test
authorization_endpoint = https://auth.example.test/oauth2/authorize
token_endpoint         = https://auth.example.test/oauth2/token
introspection_endpoint = https://auth.example.test/oauth2/introspect
revocation_endpoint    = https://auth.example.test/oauth2/revoke
~~~

Đây là **cấu hình giả lập của case study**, không phải endpoint bắt buộc của mọi AS.

### 17.2. Lỗi A: dùng token endpoint thay introspection endpoint

Cấu hình sai:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/token
~~~

Khi orders-api nhận Bearer token, Spring gửi request với form `token=...` tới **token endpoint**, nơi thường mong `grant_type` và tham số cấp token. AS có thể trả 400, 401, 404 hoặc body không phải introspection response, tùy implementation.

**Không được chuyển lỗi thành `active:true`.** Cách khắc phục là xác minh đúng URL introspection từ metadata/tài liệu AS và kiểm thử response RFC 7662.

### 17.3. Lỗi B: dùng issuer URI làm introspection URI

Cấu hình sai:

~~~properties
spring.security.oauth2.resourceserver.opaquetoken.introspection-uri=https://auth.example.test
~~~

AS root có thể trả HTML, redirect hoặc 404, không có `active` Boolean. **URI nhìn hợp lệ và dùng HTTPS nhưng sai chức năng**. Không cố đọc HTML/redirect để suy token state.

### 17.4. Lỗi C: production gọi AS staging

Cấu hình sai:

~~~text
introspection-uri = https://auth-staging.example.test/oauth2/introspect
client-id = orders-rs-staging
expected-audience = orders-api-production
~~~

Kết quả có thể:

- AS staging không biết token production → `active:false`.
- Credential caller không khớp → 401.
- Cấu hình staging và production dùng nhầm registration → nguy cơ cross-environment nếu không phân tách audience/issuer.

**Hành động:** Kiểm tra cấu hình hiệu lực trên runtime, không in client-secret; đối chiếu issuer, host, client-id và expected audience với deployment manifest được phê duyệt.

### 17.5. Lỗi D: AS đổi endpoint nhưng RS bị giữ cấu hình cũ

Trong planned migration, AS có thể chuyển `/oauth2/introspect` sang `/oauth2/v2/introspect` theo hợp đồng nội bộ. Nếu một RS pod dùng URI mới, một pod còn URI cũ, API có thể phát sinh lỗi **không đồng đều theo instance**.

Runbook:

1. Ghi nhận phiên bản config/deployment của từng instance.
2. Xác minh AS hỗ trợ URI cũ mới theo kế hoạch cutover; không tự follow redirect.
3. Canary RS với **token test** active/inactive qua endpoint mới.
4. Rollout các vùng/instance; theo dõi 401 caller/5xx/timeouts.
5. Vô hiệu URI cũ sau khi xác nhận không còn caller.
6. Kiểm tra rollback có rủi ro gửi credential sang endpoint cũ hay không.

### 17.6. Lỗi E: token vẫn active nhưng RS báo 401 vì credentials introspection

Nếu AS trả HTTP 401 cho RS:

~~~text
AS introspection caller auth:
    client_id = orders-rs-prod
    client_secret = stale_secret

=> Unauthorized caller; NOT a definitive statement about Bearer token.
~~~

**Đừng yêu cầu tất cả người dùng đăng nhập lại** khi nguyên nhân là RS credential hết hiệu lực. Khôi phục đúng RS secret hoặc cơ chế auth đã đăng ký, giữ fail closed khi không có cache hợp lệ.

### 17.7. Kết quả mong muốn sau sửa

Với token O đúng audience/scope:

~~~text
GET /api/orders/123 + Token O
    -> RS POST đúng introspection URI production
    -> AS caller authentication thành công
    -> active=true, aud=orders-api-production, scope=orders:read
    -> service kiểm tra user/tenant/order
    -> 200 nếu đủ quyền
~~~

Với token P cấp riêng cho payments-api:

~~~text
GET /api/orders/123 + Token P
    -> active=true có thể được AS xác nhận
    -> aud=payments-api-production
    -> orders-api REJECT vì wrong audience
~~~

**Điểm học quan trọng:** URI đúng cho phép RS hỏi **đúng nguồn thẩm quyền**, nhưng chỉ **audience/scope/object policy** mới quyết định request cụ thể có được chấp nhận.

## 18. Kiểm thử Spring Boot configuration theo hai cấp

### 18.1. MockMvc: kiểm tra route và scope, chưa chứng minh URI

Trong Spring Security Test có helper `opaqueToken()` phục vụ kiểm tra authorization mà không nhất thiết gửi HTTP introspection thật.

Ví dụ Servlet MockMvc giả lập authority:

~~~java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void requiresOrdersReadAuthority() throws Exception {
    mvc.perform(get("/api/orders/123")
            .with(opaqueToken().authorities(
                new SimpleGrantedAuthority("SCOPE_payments:read"))))
        .andExpect(status().isForbidden());
}
~~~

Đoạn code minh họa nằm trong test class có `MockMvc mvc`, import JUnit và fixture phù hợp. **Không dùng test helper làm bằng chứng rằng URI introspection được gọi đúng**; helper có thể bỏ qua HTTP introspector và cả custom audience check.

### 18.2. Integration test với AS stub

Dùng WireMock, MockWebServer hoặc mock HTTP server có địa chỉ cố định trong test để:

1. Khởi động RS cùng `SecurityFilterChain` thật.
2. Cấu hình introspection URI trỏ **AS stub** do test kiểm soát.
3. Stub endpoint `POST /oauth2/introspect`.
4. Kiểm tra request có form field `token` và caller auth đúng hợp đồng.
5. Trả các JSON `active:true`/`false`, audience/scope/time khác nhau.
6. Gửi Bearer request vào RS qua HTTP/MockMvc **không dùng `opaqueToken()` mock authentication**.
7. Assert response HTTP của RS và số lần AS stub được gọi.
8. Đảm bảo không ghi raw token/RS credential vào logs/traces.

Một response mock active:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "scope": "orders:read",
  "aud": ["orders-api-production"],
  "sub": "user-test",
  "exp": 1893492600
}
~~~

Thời gian exp **chỉ minh họa**; trong test thực hãy dùng clock cố định hoặc tạo exp đủ tương lai so với thời điểm chạy để không bị flaky.

### 18.3. Sơ đồ integration test

~~~mermaid
sequenceDiagram
    autonumber
    participant T as Integration Test
    participant RS as Spring Boot orders-api
    participant AS as Mock AS Introspection
    T->>RS: GET /api/orders/123 + Bearer testTokenA
    RS->>AS: POST /introspect + testTokenA + test RS credential
    AS-->>RS: active=true, aud=orders-api-production, scope=orders:read
    RS-->>T: 200 nếu business fixture cho phép
    T->>RS: GET /api/orders/123 + Bearer testTokenB
    RS->>AS: POST /introspect + testTokenB
    AS-->>RS: active=true, aud=payments-api-production, scope=orders:read
    RS-->>T: 401 invalid_token / deny wrong audience
    T->>RS: GET /api/orders/123 + Bearer testTokenC
    RS->>AS: POST /introspect + testTokenC
    AS-->>RS: HTTP 200, active=false
    RS-->>T: 401 invalid_token
~~~

**Không dùng Basic secret production trong test**; test nên dùng fake credential đăng ký ở mock AS. Xác minh request headers trong AS stub nhưng **không in chúng vào test report**.

### 18.4. Tests khi thay đổi URI

| Đầu vào giả lập | Kỳ vọng |
|---|---|
| URI đúng, AS trả active:true và đúng audience/scope | Qua token/route policy, còn business authorization. |
| URI là issuer root | AS stub không trả đúng schema → fail closed, cảnh báo. |
| URI là token endpoint | Không có valid RFC 7662 response → fail closed. |
| URI trỏ AS staging | Token production không được chấp nhận dưới policy production. |
| URI bị đổi sang host không allowlist | Startup validation/deployment policy từ chối. |
| AS 302 sang domain ngoài | HTTP client không được gửi token/secret sang domain ngoài. |
| TLS certificate không hợp lệ | Không bỏ hostname verification; fail closed. |
| AS timeout | Không allow; phân loại dependency failure. |
| AS trả 401 do caller secret sai | Không coi token Client inactive; cảnh báo RS auth. |
| HTTP 200, `active:false` | Từ chối token. |
| HTTP 200, `active:"true"` | Schema sai → không cho phép. |
| HTTP 200, thiếu `active` | Schema sai → không cho phép. |
| Active=true nhưng audience khác | Từ chối tại RS. |
| Active=true, đúng audience nhưng thiếu scope | 403 insufficient_scope. |
| Đúng audience/scope nhưng object khác tenant | 403/404 theo business policy. |

### 18.5. Test URI/HTTP client mà không cần cấp token thật

Một số kiểm thử có thể dùng **placeholder token vô hại** với AS stub: stub được cấu hình trả dữ liệu theo placeholder, không liên quan AS production. Với test thực tích hợp AS thật ở staging, phải dùng token test quyền tối thiểu, lifetime ngắn và được phê duyệt.

**Không thử token production lên endpoint chưa xác minh hoặc endpoint của nhà cung cấp lạ.**

## 19. Ma trận kiểm thử toàn diện cho Introspection URI

| ID | Kịch bản | Mong đợi |
|---|---|---|
| **V01** | Không có property `introspection-uri` khi opaque mode yêu cầu. | Startup/config kiểm tra và fail an toàn; không lặng lẽ bỏ xác thực. |
| **V02** | URI thiếu scheme/host. | Bị từ chối bởi config validation/binder. |
| **V03** | URI dùng HTTP plaintext production. | Bị policy/deployment kiểm tra từ chối. |
| **V04** | URI trỏ đúng AS introspection path. | RS gọi endpoint theo RFC 7662. |
| **V05** | URI là `issuer-uri` root. | Không diễn giải HTML/redirect như token active. |
| **V06** | URI là token endpoint. | Không coi lỗi token grant là introspection success. |
| **V07** | URI là revocation endpoint. | Không gửi token nhầm để revoke; test chặn/sai schema. |
| **V08** | URI là JWKS endpoint. | Không parse key JSON như introspection response. |
| **V09** | URI được lấy từ `X-Introspection-URL` do Client gửi. | Thiết kế từ chối, URI đến từ config tin cậy. |
| **V10** | URI chứa `user:secret@host`. | Không cho phép userinfo hoặc credential trong URL. |
| **V11** | URI trỏ hostname không trong allowlist. | Không gửi raw token/RS credential. |
| **V12** | AS redirect cross-host. | Không tự follow redirect mang credential. |
| **V13** | TLS cert sai hostname. | Handshake/validation thất bại; fail closed. |
| **V14** | TLS handshake bị lỗi. | Không tự fallback HTTP plaintext. |
| **V15** | DNS của AS resolve IP không được phép. | Network/egress policy chặn khi có cấu hình. |
| **V16** | AS trả active=true và đúng aud/scope. | Qua validation, tiếp tục quyền object. |
| **V17** | AS trả active=false HTTP 200. | 401 invalid_token. |
| **V18** | AS trả active="true" dạng chuỗi. | Reject schema. |
| **V19** | AS trả 200 với response thiếu active. | Reject schema. |
| **V20** | AS trả active=true nhưng thiếu aud, RS yêu cầu aud. | Từ chối hoặc kiểm tra nguồn ràng buộc tin cậy tương đương. |
| **V21** | AS trả aud=payments-api cho orders-api. | Reject wrong audience. |
| **V22** | AS trả đúng aud nhưng thiếu orders:read. | 403 insufficient_scope. |
| **V23** | Subject không được xem order/tenant. | 403/404 theo policy. |
| **V24** | AS trả 401 caller do RS secret sai. | Fail closed và cảnh báo config, không gán token inactive. |
| **V25** | AS trả 403 caller authorization. | Không bỏ introspection; xử lý dependency. |
| **V26** | AS trả 429/5xx. | Retry có giới hạn nếu policy cho phép; fail closed khi không có evidence. |
| **V27** | AS timeout/downtime. | Bounded timeouts/circuit breaker, không permitAll. |
| **V28** | Cache active vượt `exp`. | RS từ chối token expired. |
| **V29** | AS revoke token trong lúc RS có cache. | Đo propagation lag và giới hạn theo SLO. |
| **V30** | AS trả active=false rồi token được cấp sau khi replica đồng bộ. | Negative cache không giữ denial quá lâu ngoài policy. |
| **V31** | RS staging cấu hình nhầm AS production. | Deployment/env policy báo lỗi, không lộ secret production sang staging. |
| **V32** | Hai RS dùng chung global cache theo raw token. | Test chặn cross-caller/issuer metadata confusion. |
| **V33** | RS caller credential bị rotate, một pod còn dùng secret cũ. | Pod fail closed; phát hiện bằng 401 metrics, sửa rollout. |
| **V34** | HTTP tracing bật capture Authorization/body. | Không xuất raw token/RS credential sang APM. |
| **V35** | Config URI bị override qua environment ngoài dự kiến. | Kiểm tra effective config/allowlist; không gửi token nhầm AS. |
| **V36** | MockMvc opaqueToken() test pass nhưng URI sai. | Bổ sung integration test AS stub để phát hiện. |
| **V37** | Gateway chấp nhận token đúng issuer nhưng sai audience backend. | Backend/gateway từ chối cross-resource token. |
| **V38** | API có nhiều issuer và Client trình token issuer không đăng ký. | Không chọn arbitrary endpoint từ token/header; từ chối. |
| **V39** | RS token nhận là refresh token thay vì access token. | AS/RS policy từ chối token type không phù hợp. |
| **V40** | Introspection status bị lỗi nhưng Spring exception handler trả 401 chung. | Hành vi fail closed; test phân loại outage/invalid token theo yêu cầu sản phẩm. |

### 19.1. Cách xác nhận một integration test thật sự gọi URI

Một test muốn khẳng định property `introspection-uri` hoạt động phải có ít nhất:

- Một HTTP request Bearer tới RS thông qua filter chain.
- Một AS stub nhận `POST` ở đúng path cấu hình.
- Verification số lần stub được gọi và request method/content type.
- Verification caller authentication đúng phương thức AS mong đợi.
- Response RFC 7662 có tác động đến quyết định RS.
- Kịch bản AS trả lỗi/timeout dẫn tới failure an toàn.

Nếu test chỉ mock principal/Authentication hoặc dùng `opaqueToken()` test helper thì **chưa chứng minh đường HTTP thực tế và URI đang cấu hình**.

### 19.2. Kịch bản kiểm thử xung đột property sources

Ví dụ:

~~~text
application.yml:
    introspection-uri = https://auth.example.test/oauth2/introspect

deployment environment:
    SPRING_SECURITY_OAUTH2_RESOURCESERVER_OPAQUETOKEN_INTROSPECTION_URI =
        https://auth-staging.example.test/oauth2/introspect
~~~

Trong môi trường có relaxed binding, biến môi trường có thể ghi đè giá trị YAML. **Không nên học thuộc thứ tự precedence từ ví dụ giản lược**; hãy kiểm tra Spring Boot config sources/version và kiểm thử effective config ở deployment thực.

## 20. Runbook kiểm tra sự cố introspection URI

Khi một loạt API bắt đầu trả 401/503 sau deployment, nên phân biệt **lỗi URI**, **lỗi credential RS**, **token thực sự không hợp lệ** và **AS outage**.

### 20.1. Quy trình điều tra

1. **Xác định phạm vi:** production/staging, RS instance, region, route, thời điểm bắt đầu lỗi.
2. **Kiểm tra deployment/config version:** URI hiệu lực, client-id, expected audience và profile, không tiết lộ secret.
3. **Xác nhận host/path đúng:** so endpoint với AS metadata/tài liệu đã phê duyệt.
4. **Xác nhận TLS/DNS/egress:** cert chain, hostname, network route, proxy và redirect policy.
5. **Phân loại response AS:** `active:false` hay 401 caller, 429, 5xx, timeout, sai schema.
6. **Kiểm tra caller auth method:** Basic/mTLS/private_key_jwt thực tế có khớp AS registration?
7. **Kiểm tra data contract:** scope, aud, exp, issuer, token type, caller visibility.
8. **Kiểm tra RS cache:** TTL, expiration, invalidation, khác biệt giữa pods/regions.
9. **Kiểm tra logs/traces đã redact:** không in token, secret hoặc full introspection body.
10. **Khôi phục an toàn:** sửa URI/credential có change control, canary một pod trước khi rollout.
11. **Kiểm thử regression:** active token đúng đích, inactive, wrong audience, missing scope và AS outage.
12. **Hậu kiểm:** audit thay đổi config, quyền secret, runbook và alert thresholds.

### 20.2. Bảng phân biệt nhanh

| Quan sát | Gợi ý nguyên nhân | Việc nên làm |
|---|---|---|
| 404/405 trên request introspection | Sai path, nhầm endpoint hoặc method. | So metadata AS; sửa config URI. |
| AS trả HTML/redirect | Dùng root/login page thay introspection. | Không parse HTML; chọn đúng endpoint. |
| AS 401 hàng loạt ngay sau secret rotation | RS caller credential cũ/sai auth method. | Kiểm tra secret manager/rollout, không refresh token Client hàng loạt. |
| AS 200 active:false cho mọi token production | URI trỏ nhầm AS/env, grant bị revoke hoặc AS lookup lỗi logic. | Đối chiếu issuer/env, token store/AS audit. |
| Lỗi TLS mới xuất hiện | Cert/hostname/trust store thay đổi. | Khôi phục certificate/trust đúng, không bypass TLS. |
| Chỉ một vùng lỗi | Pod config drift, DNS, network policy, secret version. | So config version từng vùng, canary và route. |
| API latency tăng | Introspection RTT/AS capacity/cache misses. | Đo p95/p99, pooling, cache TTL phù hợp. |
| Cache đã hết mà AS down | Không có evidence mới. | Fail closed; khôi phục AS HA, không permitAll. |
| 401 wrong audience khi Client chuyển API | Client xin token sai resource, RS audience mapping chưa đúng. | Sửa token request/policy AS, không nới RS để nhận mọi audience. |
| 403 insufficient_scope | AS không cấp scope route. | Kiểm tra authorization/grant, không thay URI tùy tiện. |

### 20.3. Khi URI bị đổi sang endpoint không tin cậy

Đây có thể là **sự cố rò credential**, không chỉ downtime:

- Dừng đường gửi raw token/RS credential đến endpoint sai.
- Xác định thời gian cấu hình bị sai, những instance và lượng request bị ảnh hưởng.
- Đánh giá **raw access tokens đã được gửi**, scope/audience/lifetime và token still active.
- Rotate/revoke **RS introspection credential** nếu có khả năng đã bị lộ.
- Đánh giá access token/grant bị lộ để revoke khi cần và đo cache lag.
- Kiểm tra HTTP proxy, logs/traces, exporter, vendor và backup có bản sao.
- Lưu audit theo ID/correlation mà **không sao chép raw token/secret** vào incident report.
- Khôi phục URI được phê duyệt với cơ chế review/change control.

**Đặt URI dưới quyền quản lý cấu hình an ninh** sẽ giúp phân biệt sai sót triển khai với hành vi chiếm quyền thay đổi đường gửi credential.

## 21. Checklist cấu hình Introspection URI

### 21.1. Trước khi triển khai

- [ ] Xác định rõ RS nào được bảo vệ (ví dụ orders-api), issuer/AS nào là nguồn thẩm quyền.
- [ ] AS cung cấp **introspection endpoint thật** theo RFC 7662; không suy URL từ token/issuer bằng cách nối chuỗi mù.
- [ ] Ghi rõ endpoint được lấy từ metadata AS hoặc tài liệu/contract đã phê duyệt.
- [ ] Cấu hình `spring.security.oauth2.resourceserver.opaquetoken.introspection-uri` đúng host/path.
- [ ] Không nhầm với `jwt.issuer-uri`, JWKS, token endpoint, revocation endpoint hoặc API business.
- [ ] URI là HTTPS, không chứa secret, query lạ, fragment hoặc userinfo.
- [ ] AS certificate/hostname/CA được xác minh; không tắt TLS validation.
- [ ] Network egress chỉ tới AS/proxy tin cậy khi kiến trúc cho phép.
- [ ] HTTP client introspection không tự follow cross-host redirect có credential.
- [ ] Chọn đúng **caller authentication method** AS hỗ trợ.
- [ ] `client-id`/credential thuộc RS/introspection caller, không dùng secret của public Client.
- [ ] Secrets được inject từ nguồn bí mật được quản lý và không in ra logs/traces.
- [ ] Environment/profile không dùng nhầm AS hoặc secret production trong staging.
- [ ] Expected audience của API được định nghĩa rõ, tách khỏi Client request.
- [ ] Scope mapping và quyền trên object/tenant được định nghĩa riêng.

### 21.2. Khi chạy ứng dụng

- [ ] SecurityFilterChain bật `oauth2ResourceServer(...opaqueToken(...))`.
- [ ] Route matchers bảo vệ đủ API và có fallback deny phù hợp.
- [ ] `active` từ AS phải là Boolean true và response có schema tin cậy.
- [ ] Token sai audience bị từ chối, dù active=true và scope trùng tên.
- [ ] Token thiếu scope bị từ chối ở endpoint yêu cầu.
- [ ] Domain layer xác minh quyền object/tenant.
- [ ] Token hết hạn/thu hồi bị từ chối theo policy, không dựa vào cache stale.
- [ ] DPoP/mTLS proof được xác minh riêng nếu API dùng sender-constrained token.
- [ ] Connection/read/request timeout hữu hạn.
- [ ] Retry có giới hạn và circuit breaker không làm fail open.
- [ ] Cache (nếu có) có TTL hữu hạn, không vượt `exp`, đúng issuer/RS caller.
- [ ] AS 401 do credential RS sai được phân biệt với token inactive.
- [ ] 401 invalid_token, 403 insufficient_scope và dependency failure được test rõ.
- [ ] Không xuất raw token/RS credential qua logs, APM, exception, actuator.
- [ ] Theo dõi latency/error metrics AS và revocation propagation SLO.

### 21.3. Sau rollout hoặc thay đổi URI

- [ ] Canary một instance với **token test**, kiểm tra active và inactive cases.
- [ ] Kiểm tra AS stub/integration tests đã xác nhận URI đúng path thực.
- [ ] Kiểm tra wrong-audience token vẫn bị từ chối.
- [ ] Kiểm tra config version/URI identity giữa pods và regions.
- [ ] Theo dõi AS 401/403 caller, 429, 5xx, timeout và API 401/403/503.
- [ ] Gỡ secret/endpoint cũ theo kế hoạch rotation, không kéo overlap vô hạn.
- [ ] Kiểm tra các exporter/log không ghi Basic header hoặc raw token form.
- [ ] Nếu URI từng sai host, đánh giá credential/token đã có thể bị gửi ra ngoài.
- [ ] Cập nhật runbook, owner, danh mục AS và lịch kiểm tra định kỳ.

## 22. Những hiểu nhầm thường gặp

| Hiểu nhầm | Cách hiểu đúng |
|---|---|
| “Introspection URI là địa chỉ issuer.” | Issuer định danh AS; URI introspection là endpoint HTTP truy vấn trạng thái token. |
| “URI nào thuộc auth.example.test cũng dùng được.” | Chỉ endpoint thực hiện RFC 7662 theo hợp đồng AS mới phù hợp. |
| “RFC 7662 bắt buộc `/oauth2/introspect`.” | RFC 7662 **không ấn định path chung** cho mọi AS. |
| “Spring tự tìm introspection URI từ JWT issuer-uri.” | Không nên mặc định như vậy; cấu hình đúng nhánh opaque token. |
| “JWKS URI có thể xác minh opaque token.” | JWKS phục vụ khóa công khai; opaque introspection là cơ chế khác. |
| “Client gửi X-Introspection-URL để RS biết hỏi ai.” | Không tin endpoint do Client cung cấp; nguy cơ SSRF/rò credential. |
| “Chỉ dùng HTTPS là endpoint chắc đáng tin.” | HTTPS xác nhận kênh/hostname, còn phải tin **đích cấu hình** và bảo vệ config integrity. |
| “URI có redirect thì cứ follow cho tiện.” | Cross-host redirect có thể làm lộ Basic credential và raw token. |
| “AS nội bộ dùng HTTP là đủ.” | Token và credential vẫn cần được bảo vệ khi truyền; không bỏ TLS tùy tiện. |
| “client-secret trong opaque config là secret của shopping-web.” | Đây thường là credential **RS introspection caller**. |
| “Client ID là secret phải giấu tuyệt đối.” | Client ID là định danh; secret/private key mới cần bảo vệ bí mật. |
| “Cấu hình URI đúng thì tất cả Bearer requests đều an toàn.” | Còn active, audience, scope, expiry, binding và quyền dữ liệu. |
| “Spring tự kiểm tra đúng audience của API từ application name.” | Phải có policy/validation audience rõ ràng và test. |
| “active=true cho phép dùng token ở mọi Resource Server.” | Token có thể chỉ dành cho audience cụ thể. |
| “scope orders:read chứng minh token dành cho orders-api.” | Scope và audience là hai trục độc lập. |
| “HTTP 200 introspection nghĩa token active.” | Phải đọc Boolean `active`, có thể false. |
| “AS HTTP 401 nghĩa access token bị revoke.” | Có thể credential introspection của RS sai. |
| “Timeout thì coi token inactive.” | Đó là **chưa xác minh được**; cần xử lý lỗi phụ thuộc. |
| “Timeout thì tạm allow để giữ uptime.” | Fail open phá ranh giới bảo mật; cần cache còn hạn hoặc fail closed. |
| “Spring Security mặc định có cache introspection phù hợp mọi hệ thống.” | Phải kiểm tra implementation; thiết kế TTL, expiry và revocation SLO rõ. |
| “Cache active cứ dùng mãi nếu AS down.” | Cache phải hữu hạn, không vượt token expiration. |
| “Đổi client secret RS làm access token Client inactive.” | Token state do AS quản lý riêng; secret rotation không tự revoke access token. |
| “Thêm OAuth resource-server dependency đã bảo vệ mọi route.” | Cần kiểm tra SecurityFilterChain, auto-config và matchers thực tế. |
| “MockMvc opaqueToken() đã test URI đúng.” | Helper có thể không gọi HTTP AS; cần integration test với stub. |
| “CORS allowlist thay thế token validation.” | CORS là browser policy, không phải audience/scope authorization. |
| “URI bị đổi sang host lạ chỉ gây lỗi availability.” | Có thể làm **lộ raw token và RS credential**. |

## 23. Câu hỏi tự kiểm tra

1. **Introspection URI** là gì, và Resource Server sử dụng nó vào giai đoạn nào của yêu cầu API?
2. Vì sao opaque access token không thể được xác minh đầy đủ chỉ bằng cách đọc chuỗi trong Authorization header?
3. Phân biệt issuer URI, token endpoint, introspection endpoint, revocation endpoint và JWKS URI.
4. RFC 7662 có bắt buộc endpoint phải tên `/oauth2/introspect` không? Vì sao?
5. Trong Spring Boot, property nào cấu hình URI introspection cho opaque token?
6. Các trường `client-id` và `client-secret` trong cấu hình opaque token thuộc về ai?
7. Vì sao public Client/SPA không nên giữ credential để tự gọi introspection thay RS?
8. Cấu hình `jwt.issuer-uri` có tự thay `opaquetoken.introspection-uri` không?
9. Một introspection request theo RFC 7662 dùng HTTP method nào và form field nào?
10. AS trả HTTP 200 với `active:false`: RS phải làm gì?
11. Khi AS trả 401 vì credential RS sai, có thể kết luận access token của người dùng đã bị thu hồi không?
12. Nếu AS trả `active:true` nhưng `aud=["payments-api"]` cho orders-api, RS phải xử lý ra sao?
13. Scope và audience khác nhau thế nào trong quyết định quyền truy cập?
14. Nếu AS không trả `aud` mà API yêu cầu audience, nên thiết kế bằng chứng nào?
15. Vì sao `startsWith("orders-api")` có thể gây lỗi bảo mật cho production/staging?
16. Trong Java Spring Security 6.x, `OpaqueTokenIntrospector` làm gì và custom decorator hỗ trợ policy nào?
17. Vì sao không lấy expectedAudience từ Host/X-Audience header do Client tự gửi?
18. URI được cấu hình bằng HTTPS nhưng trỏ tới host của attacker: TLS có ngăn lộ token không?
19. Tại sao introspection HTTP client cần kiểm soát redirects và egress?
20. Khi thay AS certificate hoặc DNS, Resource Server cần làm gì để vừa an toàn vừa phục hồi nhanh?
21. Phân biệt client_secret_basic với mTLS/private_key_jwt ở introspection endpoint.
22. Vì sao secret rotation phải được kiểm thử ở tất cả các RS instances/regions?
23. Một API có nhiều issuer phải chọn introspection URI thế nào để tránh SSRF/token substitution?
24. Token active đúng scope nhưng sai object tenant: tại sao SecurityFilterChain chưa đủ?
25. Vì sao caching introspection giảm latency nhưng có thể làm revoke chậm đến RS?
26. RS cache active 30 giây; AS revoke sau 5 giây. Trong ví dụ giản lược cửa sổ rủi ro còn bao lâu?
27. Khi `exp` có trong introspection response, cache TTL phải bị giới hạn thế nào?
28. `active:false` và HTTP 503 AS outage có phải cùng một trạng thái không?
29. Khi đổi URI dẫn tới lỗi cho toàn API, nên phân loại dấu hiệu HTTP nào trước khi yêu cầu người dùng đăng nhập lại?
30. Test `opaqueToken()` của MockMvc không chứng minh điều gì về URI introspection thực?
31. Hãy thiết kế AS stub test cho bốn trường hợp: đúng token, wrong audience, inactive và caller credential sai.
32. Nếu phát hiện production từng gửi token tới introspection host không đáng tin, các loại credential và bản sao nào cần đánh giá?
33. CORS và CSRF liên quan thế nào tới Spring Boot API dùng Bearer-only token?
34. Hãy thiết kế checklist để đưa một introspection URI mới lên production mà không làm lộ secret và không chấp nhận token sai audience.
35. Nếu một service chuyển từ Spring MVC sang WebFlux, những thành phần xác minh token và HTTP client nào cần được đánh giá lại?

**Ghi nhớ:** Trong **Spring Boot Resource Server dùng opaque access token**, cấu hình **`spring.security.oauth2.resourceserver.opaquetoken.introspection-uri`** quyết định **AS endpoint đáng tin** mà RS gửi token tới để xác minh qua **RFC 7662**. URI phải đúng endpoint, đúng môi trường, qua HTTPS đã xác minh và không lấy từ input Client. Hai property **`client-id`/`client-secret`** thường định danh **RS introspection caller**, không phải Client đang dùng API. Kết quả `active:true` còn phải được ràng buộc **audience, scope, expiry, sender proof và quyền object/tenant**; lỗi AS/credential phải **fail closed**, không được biến thành token active. Cần kiểm thử bằng **AS stub qua filter chain thật**, giám sát độ trễ/thu hồi/cache và bảo vệ raw token/secret khỏi logs/traces.

## Tài liệu tham khảo

- [Spring Security Reference — OAuth 2.0 Resource Server, Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security Reference — OAuth 2.0 Resource Server, Bearer Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html)
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security Reference — Testing OAuth 2.0 Resource Servers](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [Spring Boot Reference — Security and OAuth 2.0 Resource Server](https://docs.spring.io/spring-boot/reference/web/spring-security.html)
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
