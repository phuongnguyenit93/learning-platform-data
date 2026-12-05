# Request tới introspection trong OpaqueTokenIntrospector của Spring Security

Một **Spring Boot Resource Server** nhận request:

```http
GET /api/orders/ord-123 HTTP/1.1
Host: api.orders.example
Authorization: Bearer opq_8gKs2...EXAMPLE_ACCESS_TOKEN...
```

Nếu access token là **opaque token**, Resource Server (RS) thường **không tự giải mã hoặc tự xác minh chữ ký** từ chuỗi token. Thay vào đó, nó gọi **OAuth 2.0 Token Introspection endpoint** của Authorization Server (AS) để hỏi trạng thái và metadata của token. Trong Spring Security, thành phần trừu tượng đảm nhận việc này là **`OpaqueTokenIntrospector`**.

Bài **“Request tới introspection”** thuộc chương **OpaqueTokenIntrospector** của mô-đun **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Bài đi sâu vào chính **request HTTP từ RS tới AS**: khi nào request được tạo, endpoint chọn từ đâu, phương thức POST, kiểu dữ liệu `application/x-www-form-urlencoded`, tham số `token` và `token_type_hint`, xác thực caller, TLS, thời gian chờ, lỗi, bảo mật khi ghi log, caching và các kiểm thử cần có.

Bối cảnh là **OAuth 2.0 opaque access token**, phân biệt JWT, xác minh token qua **RFC 7662**, cùng yêu cầu quản lý scope, audience, expiration, revocation, cache và khả năng chịu lỗi. Các ví dụ Spring Boot nhắm tới **Spring Boot 3.x / Spring Security 6.x** theo phong cách lambda DSL. Khi dùng bản mới hơn, cần đối chiếu API và HTTP client của phiên bản thực tế; bài không giả định mọi implementation có cùng class hoặc cách tùy biến transport.

> **Nguyên tắc:** Request introspection mang theo **hai nhóm thông tin bảo mật khác nhau**: (1) chuỗi access token mà RS nhận từ client, và (2) credential mà chính RS dùng để xác thực với AS. Phải bảo vệ **cả hai**. Request HTTP thành công không tự chứng minh token active; RS chỉ có thể cấp quyền sau khi nhận và kiểm tra kết quả đáng tin cùng audience, scope và domain authorization.

## 1. Vì sao cần tạo request introspection?

Một opaque access token thường là một **reference hoặc giá trị không có định dạng claims có thể tự diễn giải ở RS**. Ví dụ:

```text
opq_f9G0mY3...random-looking-token...
```

RS nhìn chuỗi này không thể tự suy ra chắc chắn:

- Token do AS nào phát hành?
- Token có tồn tại và còn `active` hay không?
- Token đã hết hạn hoặc bị thu hồi chưa?
- Token có audience nào?
- Token có scope nào?
- Token liên quan subject/client nào?
- Có sender constraint như DPoP/mTLS không?
- Quyền trên order, tenant và đối tượng cụ thể còn hợp lệ không?

Một số thông tin AS cung cấp qua introspection; **quyền domain object** vẫn do RS kiểm tra bằng policy riêng.

### 1.1. So sánh với JWT access token

| Thuộc tính | Opaque access token + introspection | JWT access token xác minh cục bộ |
| --- | --- | --- |
| Dạng token RS cần đọc | Chuỗi opaque được gửi tới AS | JWT với header/payload/signature |
| Cơ chế xác minh chính | AS trả trạng thái và metadata | Verify chữ ký, issuer, audience, time và policy |
| Request tới AS cho mỗi token mới | Thường có khi không có cache hợp lệ | Không bắt buộc để verify nếu key đã có |
| Thu hồi trước hạn | AS có thể báo `active:false` khi RS introspect lại | Chỉ verify chữ ký offline không tự biết revoke |
| Nguy cơ availability | AS là dependency khi cache miss | JWKS/key rotation hoặc policy state có thể vẫn là dependency |
| Nguy cơ lộ token | Bearer opaque bị lộ vẫn có thể replay | Bearer JWT bị lộ vẫn có thể replay |
| Audience/scope/object policy | Vẫn phải kiểm tra | Vẫn phải kiểm tra |

Đừng đưa token opaque vào một JWT decoder chỉ để “tránh gọi AS”. Nếu AS cấp access token theo profile opaque, **RS phải dùng nguồn kiểm tra có thẩm quyền đã được kiến trúc thiết kế**.

## 2. Hai request HTTP khác nhau, hai chủ thể khác nhau

Luồng có hai hướng:

```text
REQUEST A: Client -> Resource Server
GET https://api.orders.example/api/orders/ord-123
Authorization: Bearer <OPAQUE_ACCESS_TOKEN_T>

REQUEST B: Resource Server -> Authorization Server
POST https://auth.example/oauth2/introspect
Authorization: Basic <RS_INTROSPECTION_CLIENT_CREDENTIALS>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN_T>
```

**Request A** do client/BFF gửi để truy cập Orders. **Request B** do chính RS tạo để hỏi AS về T.

### 2.1. Phân biệt credential

| Dữ liệu | Ai sở hữu? | Ý nghĩa |
| --- | --- | --- |
| `Authorization: Bearer T` ở Request A | OAuth client/BFF/token holder | Credential dùng để gọi API |
| `token=T` ở body Request B | RS chuyển tới AS | Token cần được AS introspect |
| `Authorization: Basic ...` ở Request B | RS, không phải browser client | RS tự xác thực với AS |
| `client_id` trong metadata token | OAuth client được cấp token | Không mặc nhiên bằng caller introspection |
| `scope`/`aud` trong metadata | AS | Thông tin quyền/ngữ cảnh RS cần kiểm tra |

**Không dùng Bearer token T làm password Basic của RS**, và cũng không trả credential introspection của RS xuống client để client tự gọi AS.

### 2.2. Sơ đồ end-to-end

```mermaid
sequenceDiagram
    autonumber
    participant CL as Client / BFF
    participant F as Spring Security Filter Chain
    participant I as OpaqueTokenIntrospector
    participant AS as Authorization Server
    participant D as Orders Domain Service

    CL->>F: GET /api/orders/ord-123<br/>Authorization: Bearer T
    F->>F: Trích xuất T từ request
    F->>I: introspect(T)
    I->>AS: HTTPS POST /introspect<br/>Basic RS identity; body token=T
    AS->>AS: Authenticate + authorize introspection caller
    AS->>AS: Tra token/grant/revocation state
    AS-->>I: HTTP 200 + JSON active, aud, scope, exp...
    I->>I: Xác minh active và metadata profile
    I-->>F: OAuth2AuthenticatedPrincipal hoặc lỗi
    F->>F: Authentication + GrantedAuthority
    F->>D: Principal đã xác minh
    D->>D: Kiểm tra owner/tenant/ACL
    D-->>CL: 200 hoặc từ chối
```

Ở đây `OpaqueTokenIntrospector` chỉ là **điểm trừu tượng của Spring Security**. Một triển khai có thể dùng HTTP client, timeout, certificate/mTLS và cache khác nhau; cần biết đường thực thi của ứng dụng thật.

## 3. RFC 7662 định nghĩa request introspection như thế nào?

**RFC 7662 — OAuth 2.0 Token Introspection** định nghĩa một endpoint để một protected resource hỏi AS về trạng thái và metadata của token.

Thông số request chuẩn:

| Thành phần | Yêu cầu |
| --- | --- |
| **HTTP method** | `POST` |
| **Endpoint** | URL introspection do AS cung cấp và RS tin cậy |
| **Content-Type** | `application/x-www-form-urlencoded` |
| **Body `token`** | **Bắt buộc**, chứa token cần introspect |
| **Body `token_type_hint`** | Tùy chọn, gợi ý loại token |
| **Client authentication** | Theo chính sách AS; endpoint phải được bảo vệ và caller được ủy quyền |
| **Transport** | TLS và xác thực đúng AS endpoint |
| **Response thành công** | JSON object có `active` |
| **Caching** | Phải cân nhắc tính hiện hành, expiration và revocation |

### 3.1. Ví dụ HTTP request hợp lệ

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Authorization: Basic <BASE64_OF_RS_CLIENT_AUTH>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_EXAMPLE_ACCESS_TOKEN&token_type_hint=access_token
```

**Đây là ví dụ khái niệm:** Giá trị Basic và token là placeholder, không phải credential chạy thực tế.

### 3.2. `token_type_hint` không bắt buộc

RFC 7662 cho phép:

```text
token_type_hint=access_token
token_type_hint=refresh_token
```

Hint giúp AS tối ưu tra cứu, nhưng:

- **Không bắt buộc** phải có trong mọi request.
- AS không được dựa vào hint như bằng chứng token đúng loại.
- Một AS có thể tra token bằng cách khác nếu hint sai/không hỗ trợ.
- RS vẫn phải dùng policy xác định **đây là access token dùng cho resource**, không được nhận refresh token làm access token.
- Không tự giả định implementation mặc định của Spring luôn gửi `token_type_hint`; kiểm tra HTTP contract nếu AS của bạn yêu cầu extension này.

Cấu hình phổ biến chỉ cần **`token` form parameter**.

## 4. Request phải dùng form encoding chuẩn

`application/x-www-form-urlencoded` là định dạng truyền **các cặp name/value trong body**, không phải JSON và không phải query URL.

Đúng:

```http
POST /oauth2/introspect HTTP/1.1
Content-Type: application/x-www-form-urlencoded

token=opq_EXAMPLE_TOKEN
```

Không đúng với giao thức RFC 7662 mặc định:

```http
POST /oauth2/introspect HTTP/1.1
Content-Type: application/json

{"token": "opq_EXAMPLE_TOKEN"}
```

AS tùy biến có thể hỗ trợ JSON nhưng đó là **hợp đồng mở rộng**, không phải wire format mặc định theo RFC.

### 4.1. Phải URL-encode token đúng cách

Opaque token có thể chứa các ký tự cần được mã hóa khi đặt vào form body:

```text
Original token (ví dụ giả):
  opq+section/2=abc&more

Form-encoded token parameter:
  token=opq%2Bsection%2F2%3Dabc%26more
```

Nếu dùng nối chuỗi trực tiếp:

```javascript
// PHẢN VÍ DỤ: không dùng cho raw opaque token.
const formBody = "token=" + token;
```

thì dấu `&` có thể bị hiểu là bắt đầu parameter mới, `+` có thể bị giải mã thành space và token gửi tới AS bị biến dạng. Hãy dùng **HTTP form encoder của framework/library**, không tự nối body thủ công.

### 4.2. Không gửi token trong URL

Sai:

```http
GET /oauth2/introspect?token=opq_SECRET HTTP/1.1
Host: auth.example
```

URL có thể bị ghi vào web server access logs, reverse proxy, browser history, monitoring và telemetry. RFC 7662 sử dụng **POST form body**. Tuy nhiên POST body vẫn phải được **redact trong HTTP logging và APM**; POST không tự bảo vệ token khỏi debug logs.

### 4.3. Cùng tên `Authorization` nhưng khác scheme

Hai lớp:

```text
Inbound:
  Authorization: Bearer <ACCESS_TOKEN>

Outbound introspection:
  Authorization: Basic <RS_CALLER_CREDENTIAL>
```

Không được forward header Authorization từ request client sang AS rồi hy vọng nó thay thế được RS client authentication. Một số hệ thống dùng mTLS hoặc private-key JWT thay Basic; trong trường hợp đó caller authentication vẫn là **trách nhiệm riêng của RS**.

## 5. HTTP Basic caller authentication

Với cấu hình thông dụng, Spring Boot Resource Server dùng:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example/oauth2/introspect
          client-id: orders-resource-server
          client-secret: ${ORDERS_INTROSPECTION_SECRET}
```

Các giá trị `client-id` và `client-secret` là credential **RS → AS**, khác token client metadata.

### 5.1. Tại sao AS yêu cầu credential?

AS cần xác nhận:

1. Bên gọi introspection là ai.
2. Bên gọi có được hỏi token loại/resource/issuer này không.
3. Bên gọi được nhận những metadata nào.
4. Rate limit/audit nào áp dụng cho caller đó.

Một RS có credential đúng nhưng **thiếu quyền introspection với token ngoài resource của nó** có thể bị từ chối theo AS policy.

### 5.2. Base64 của Basic không phải mã hóa bảo mật

```text
HTTP Basic header:
  Authorization: Basic <base64-representation>

Transport security:
  HTTPS with valid certificate and hostname
```

`Basic` dùng encoding, không giúp giữ bí mật nếu kênh không được bảo vệ. AS endpoint nên dùng HTTPS, verify TLS certificate và hostname; **không tắt TLS verification để “sửa” lỗi môi trường**.

### 5.3. Những phương thức khác

| Caller authentication | Đặc điểm | Cần chú ý |
| --- | --- | --- |
| `client_secret_basic` | Client secret qua Basic header | Thường tương ứng cấu hình Boot cơ bản |
| `client_secret_post` | Secret trong form body | Chỉ dùng nếu AS hỗ trợ/yêu cầu |
| `private_key_jwt` | JWT assertion do key riêng của RS ký | Cần key rotation, algorithm/audience đúng |
| mTLS | RS chứng minh certificate private key qua TLS | Cần TLS client config và cert lifecycle |
| Workload identity/extension | Cơ chế riêng của hệ thống | Cần hợp đồng rõ, không giả là RFC mặc định |

Nếu AS yêu cầu mTLS hoặc private-key JWT, **ba property `opaquetoken` có thể không đủ**; cần custom HTTP client/introspector tương thích profile. Không phải mọi phương thức auth được Spring Security opaque-token auto-config hỗ trợ chỉ bằng thay một property.

### 5.4. Không chia sẻ credential giữa các RS không cần thiết

```text
orders-resource-server -> AS introspection for Orders
billing-resource-server -> AS introspection for Billing
```

Tách caller ID/secret giúp giới hạn phạm vi khi một service bị compromise và giúp AS audit theo từng RS. Không dùng AS administrator credential chỉ để gọi introspection.

## 6. Cấu hình HTTP request trong Spring Boot Resource Server

Ví dụ Maven dependency:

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

Ví dụ `application.yml`:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example/oauth2/introspect
          client-id: orders-resource-server
          client-secret: ${ORDERS_INTROSPECTION_SECRET}
```

Điểm quan trọng:

- `introspection-uri` chỉ định **endpoint đã đăng ký**, không lấy từ URL do client tự khai.
- `client-id` là danh tính **Resource Server khi gọi AS**.
- `client-secret` cần đến từ environment/secret manager, không hardcode trong Git.
- Starter giúp Spring Security tích hợp Bearer Resource Server, nhưng không thay AS và không tự quản lý token state của AS.
- Nếu ứng dụng tự khai báo `OpaqueTokenIntrospector` bean custom, cần xác nhận bean đó thực sự dùng config/HTTP client phù hợp.

### 6.1. SecurityFilterChain tối thiểu

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

import static org.springframework.security.config.Customizer.withDefaults;

@Configuration
public class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            // Chỉ là ví dụ API stateless không dùng cookie auth;
            // với BFF/cookie phải đánh giá CSRF riêng.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(sm ->
                sm.sessionCreationPolicy(SessionCreationPolicy.STATELESS)
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(withDefaults())
            );

        return http.build();
    }
}
```

Spring Security thực hiện token extraction/authentication ở filter chain, rồi gọi `OpaqueTokenIntrospector` để xác minh token. **Không cần viết Controller gọi introspection thủ công cho từng request**.

### 6.2. Những property này không cấu hình audience đầy đủ

Ngay cả khi AS trả `active:true` và `scope=orders.read`, RS vẫn cần xem token có `aud` đúng Orders API không. Ví dụ này minh họa HTTP auth và scope ở route; phần audience check cần được tích hợp qua validation layer hoặc contract AS–RS đã kiểm chứng.

## 7. `OpaqueTokenIntrospector` được gọi khi nào?

Ở servlet Resource Server với opaque token support:

1. Request tới route bảo vệ đi qua Spring Security filter chain.
2. Bearer token được trích xuất từ `Authorization` theo resolver/configuration.
3. Authentication provider thực hiện token authentication qua introspector.
4. Introspector gửi request tới AS hoặc xử lý qua delegate/cache được cấu hình.
5. Khi AS trả thông tin hợp lệ, Spring Security tạo principal và authorities.
6. Route rule và method/domain policy quyết định truy cập.

### 7.1. Giao diện Java

Giao diện chính của Spring Security có dạng khái niệm:

```java
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
```

**Chữ ký thể hiện ý nghĩa của API**, không phải khẳng định đây là source code đầy đủ ở mọi phiên bản. Implementation có thể thực hiện HTTP POST, xác thực caller, parse response và ném exception khi token không hợp lệ hoặc dependency lỗi.

### 7.2. Input của introspector

`introspect(String token)` nhận **chuỗi token thực** (credential nhạy cảm), không nhận bearer scheme đã có prefix:

```text
Input expected:
  opq_T

Not the whole header:
  Authorization: Bearer opq_T
```

Bearer token resolver có trách nhiệm trích xuất token trước. Nếu viết custom introspector, **không log tham số token** và không dùng nó làm URL/path.

### 7.3. Output của introspector

Một `OAuth2AuthenticatedPrincipal` có thể chứa:

- `name` hoặc subject/identifier theo profile.
- `attributes`: metadata token đã được AS cung cấp.
- `authorities`: quyền được ánh xạ từ scope/claims theo chính sách.

Nếu introspector trả principal với `SCOPE_admin` do fallback tùy tiện khi AS lỗi, Spring Security có thể coi request đã được xác thực. **Điểm mở rộng này là trust boundary rất nhạy cảm**.

## 8. Từng bước xây dựng request introspection

Giả sử RS nhận:

```http
GET /api/orders/ord-123 HTTP/1.1
Host: api.orders.example
Authorization: Bearer opq_TEST_123
```

### Bước 1 — Trích xuất token

```text
rawToken = "opq_TEST_123"
```

**Không lấy raw token từ bất kỳ nơi nào tùy ý** như query/header custom khi route không cho phép. Một request có nhiều credential mâu thuẫn nên bị xử lý theo resolver policy rõ ràng.

### Bước 2 — Chọn AS endpoint đã được cấu hình

```text
configuredIntrospectionEndpoint:
  https://auth.example/oauth2/introspect
```

**Không** tin `X-Issuer-Url`, `introspection_url` hoặc prefix token do caller kiểm soát để tạo URL mới.

### Bước 3 — Chọn caller credential

```text
configuredIntrospectionCaller:
  client_id = orders-resource-server
  client_secret = securely loaded secret reference
```

Giữ secret trong server-side runtime. Việc chọn caller khác nhau theo issuer/resource phải dựa vào **trusted configuration**, không vào request tùy ý.

### Bước 4 — Tạo form body

```text
token=opq_TEST_123
```

Có thể thêm `token_type_hint=access_token` nếu hợp đồng/framework hỗ trợ; hint không bắt buộc theo RFC 7662.

### Bước 5 — Tạo client authentication

```text
Authorization: Basic <RS credential representation>
```

Nếu dùng Basic, library xử lý encoding/escaping đúng; không tự base64 ghép chuỗi có ký tự đặc biệt.

### Bước 6 — Gửi HTTPS POST

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Authorization: Basic <RS_CREDENTIALS>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_TEST_123
```

HTTP client có connect/read timeout, TLS hostname verification, bounded response, không forward credential theo redirect ngoài trust.

### Bước 7 — Đọc response và phân loại lỗi

- AS trả HTTP 200 và JSON `active:true`: tiếp tục kiểm tra metadata.
- AS trả HTTP 200 và `active:false`: token không hợp lệ cho truy cập.
- AS trả HTTP 401/403: RS caller authentication/authorization hoặc endpoint policy lỗi; không coi như successful introspection.
- AS timeout/5xx/TLS error: không có bằng chứng token mới; **không cấp quyền**.
- JSON thiếu `active` hoặc sai kiểu: response không đáp ứng hợp đồng.

### Bước 8 — Ánh xạ principal và authorization

Khi introspection metadata đã được xác minh:

- Check expected audience và token type.
- Parse scopes thành các phần tử quyền chính xác.
- Xác minh expiration và sender constraint nếu có.
- Tạo authenticated principal/authorities phù hợp.
- Kiểm tra owner/tenant/ACL trên chính object `ord-123`.

**Request introspection là một bước của xác thực, không phải toàn bộ authorization.**

## 9. Response introspection hợp lệ

AS có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "client_id": "dashboard-web",
  "sub": "user-42",
  "token_type": "Bearer",
  "scope": "orders.read orders.write",
  "aud": "https://api.orders.example",
  "exp": 1893456000
}
```

Theo RFC 7662, trường `active` là **bắt buộc** của response JSON thành công và phải là boolean. Các trường khác optional theo chuẩn, nhưng RS có thể yêu cầu chúng để cấp quyền.

### 9.1. `active: true` không đủ

```json
{
  "active": true,
  "aud": "https://api.billing.example",
  "scope": "orders.read"
}
```

Orders API phải từ chối token dành cho Billing, dù `active` và scope nhìn có vẻ thuận lợi.

### 9.2. `scope` không thay object authorization

```json
{
  "active": true,
  "sub": "user-42",
  "aud": "https://api.orders.example",
  "scope": "orders.read"
}
```

Token có thể đủ quyền gọi API đọc order, nhưng `ord-999` có thể thuộc tenant khác. Cần domain authorization:

```text
allowReadOrder =
    token.active
    AND aud == Orders
    AND scope includes exact "orders.read"
    AND principal has permission for orderId and tenant
```

### 9.3. `exp` là Unix timestamp seconds

```json
{
  "active": true,
  "exp": 1893456000
}
```

`exp` biểu diễn NumericDate/Unix seconds theo profile. Khi ứng dụng/custom cache kiểm tra, không nhầm **seconds** với **milliseconds**. Nếu `exp` không được AS cung cấp, chính sách cache/validation phải theo hợp đồng; không suy token có thời hạn vô hạn.

### 9.4. Ví dụ token không hoạt động

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

Đây là **introspection HTTP success với kết luận token inactive**, không phải lỗi kết nối. RS phải từ chối. Đừng viết `if (httpStatus == 200) allow()`.

## 10. Bảng phân loại response status và lỗi

| Kết quả AS → RS | Ý nghĩa | Hành vi ở RS |
| --- | --- | --- |
| HTTP 200 + `active:true` | Token đang hoạt động theo ngữ cảnh AS | Tiếp tục aud/scope/expiry/domain checks |
| HTTP 200 + `active:false` | Token không active | Không tạo authenticated principal |
| HTTP 200 + `active:"true"` | Sai kiểu dữ liệu | Fail closed |
| HTTP 200 thiếu `active` | Sai schema/hợp đồng | Fail closed |
| HTTP 400 | Request introspection sai tham số/form/contract | Không cấp quyền; cảnh báo tích hợp |
| HTTP 401 | Credential introspection caller sai/hết hạn | Không cấp quyền; điều tra RS→AS |
| HTTP 403 | Caller thiếu quyền introspect | Không cấp quyền; điều tra policy |
| HTTP 429 | AS rate limit | Backoff, không fail open |
| HTTP 500/503 | Dependency AS lỗi | Không cấp quyền nếu thiếu cache hợp lệ |
| Network timeout | Không có response xác minh mới | Bounded retry, fail closed |
| TLS certificate/hostname invalid | Endpoint không đáng tin | Từ chối, xử lý trust config |
| JSON quá lớn/không parse được | Bất thường response | Từ chối và giới hạn tài nguyên |
| Redirect tới host lạ | Rủi ro lộ token+credential | Không forward secret ngoài allowlist |

### 10.1. 401 có thể nằm ở hai kết nối

**AS trả 401 cho RS:**

```text
Orders RS --bad Basic secret--> AS /introspect
AS --> 401
```

Đây là lỗi **caller authentication** của RS. Không chứng minh token người dùng bị revoke.

**RS trả 401 cho client:**

```text
Client --Bearer revoked-token--> Orders RS
AS introspection active=false
Orders RS --> 401
```

Đây mới là token authentication failure theo API policy.

Không gom hai loại lỗi này vào một metric `invalid_token` duy nhất, vì vận hành sẽ không phân biệt được **AS credential rotation outage** với **user token thật sự hết hạn**.

### 10.2. Trả 503 khi AS outage

Nếu AS timeout và RS không có dữ liệu introspection còn hiệu lực, RS **không được cấp quyền**. Một API có thể chọn `503 Service Unavailable` với handler phân loại dependency failure để phản ánh sự cố; Spring Security mặc định có thể đưa exception vào nhánh auth failure, vì vậy cần thiết kế error mapping theo version/stack.

**Fail closed không có nghĩa mọi lỗi đều phải trả 401.** Không bao giờ convert AS outage thành principal hợp lệ để “giữ hệ thống chạy”.

## 11. Cơ chế `client_secret_basic` và encoding

Ở OAuth 2.0, khi dùng client password authentication, client ID và secret có các quy tắc encoding phù hợp trước khi gửi Basic header. Một HTTP client/library đã kiểm thử nên xử lý điều này.

### 11.1. Phản ví dụ ghép Base64 thủ công

```javascript
// PHẢN VÍ DỤ: mã tự ghép có thể sai với ký tự đặc biệt,
// và việc lưu string password trong log rất nguy hiểm.
const basic = base64(clientId + ":" + clientSecret);
```

Nếu `clientId` hoặc `clientSecret` có ký tự đặc biệt, tự ghép bằng string có thể không tuân thủ OAuth client-password encoding đúng. Hãy dùng thư viện client authentication được Spring/Spring Security/HTTP client hỗ trợ, **không tự triển khai Basic auth codec nếu không cần thiết**.

### 11.2. Không đưa secret vào body hoặc query chỉ để tiện debug

```text
POST /introspect?client_secret=SECRET    // SAI
GET /introspect?token=T                 // SAI
```

Với `client_secret_post`, secret ở form body có thể là cách AS yêu cầu, nhưng đó là **client authentication method riêng**. Dù dùng Basic hay body, phải bảo vệ TLS/logging và có secret lifecycle.

## 12. Cấu hình HTTP client cho request introspection

Một hệ thống production nên chủ động định nghĩa các thuộc tính vận hành:

| Mục | Mục đích | Điều cần kiểm thử |
| --- | --- | --- |
| **Connect timeout** | Không để request chờ kết nối vô hạn | AS host không phản hồi |
| **Read/response timeout** | Giới hạn thời gian chờ AS | AS trả chậm |
| **Connection pool** | Tránh mở kết nối vô hạn khi tải cao | Burst throughput |
| **Concurrency/bulkhead** | Bảo vệ worker/CPU/thread | AS degraded |
| **Retry** | Vượt qua lỗi tạm thời phù hợp | Không storm khi AS 5xx/429 |
| **Circuit breaker** | Ngăn dependency lỗi kéo sập RS | Không fallback ALLOW |
| **Maximum response size** | Ngăn phản hồi quá lớn | Malformed JSON |
| **TLS trust store** | Verify đúng AS identity | Cert/hostname invalid |
| **Redirect policy** | Không leak token/Basic header | Redirect tới host khác |
| **Observability** | Theo dõi latency/status | Không ghi raw credential |
| **Cache policy** | Giảm AS load | TTL, exp, revoke-to-deny |

Spring Boot **không bảo đảm một property chung `opaquetoken.timeout` áp dụng mọi transport version**. Nếu cần điều chỉnh timeout, hãy cấu hình HTTP client/`OpaqueTokenIntrospector` theo API đúng phiên bản và kiểm tra bằng contract tests.

### 12.1. Không retry mọi mã lỗi

- **AS 401** vì secret sai: retry nhiều lần bằng cùng credential thường không có lợi.
- **AS 403** vì caller không đủ quyền: cần sửa policy/registration.
- **AS 400** vì request sai: cần sửa code/config, không retry mù.
- **AS 429/5xx/timeout**: có thể retry có giới hạn với backoff/jitter, theo AS contract và latency budget.
- **HTTP 200 + active:false**: đó là kết luận token inactive, không tự retry để chuyển thành active.

Rate limit/single-flight có thể ngăn một lượng token ngẫu nhiên gây **introspection storm**. Tuy nhiên, cache negative results quá lâu có thể gây ảnh hưởng khi trạng thái/token lifecycle thay đổi; TTL cần được xác định theo AS semantics.

### 12.2. Tránh retry sang endpoint không đáng tin

Một phương án failover chỉ an toàn khi endpoint dự phòng **được cấu hình/được AS công nhận**, cùng tiêu chuẩn TLS, caller authentication và token issuer policy. Không forward raw token/Basic credentials tới URL từ response redirect hoặc request client.

### 12.3. Chống request amplification

Attacker có thể gửi liên tục các token ngẫu nhiên:

```text
random-token-1
random-token-2
random-token-3
...
```

Nếu mỗi token khiến RS POST introspection, AS có thể bị quá tải. Các biện pháp:

- Rate limit ở gateway/RS theo client/IP/route sau khi cân nhắc NAT.
- Giới hạn kích thước Bearer token.
- Concurrency cap cho introspection.
- Negative cache ngắn theo token fingerprint khi phù hợp.
- Circuit breaker và dependency backpressure.
- Không log token thô trong quá trình chặn.
- Không cho attacker kiểm soát cache cardinality vô hạn.

**Giới hạn tải không được trở thành bypass xác thực**.

## 13. Bảo mật khi request đi qua proxy và service mesh

Mạng thực có thể gồm:

```text
Spring RS -> Egress proxy -> AS gateway -> Authorization Server
```

Mỗi hop có thể xử lý metadata HTTP khác nhau. Cần biết:

1. TLS kết thúc ở đâu, những thành phần nào có thể thấy Basic header và form body?
2. Proxy có ghi access log `Authorization` hoặc request body không?
3. Có outbound redirect sang host khác không?
4. Có re-encryption/mTLS giữa gateway AS và AS backend không?
5. Egress proxy có thay `Host` hoặc TLS SNI khiến hostname verification lỗi không?
6. Retry ở proxy có phát lại request introspection trái latency/capacity policy không?
7. Các request có vượt qua network policy/egress allowlist không?

### 13.1. Header spoofing ở hướng inbound không được ảnh hưởng outbound

Client gửi:

```http
GET /api/orders HTTP/1.1
Host: api.orders.example
Authorization: Bearer opq_T
X-Introspection-Uri: https://attacker.example/steal
X-Forwarded-Host: attacker.example
```

**RS phải bỏ qua** những header này khi quyết định AS endpoint. Nếu custom adapter dùng chúng để xây dựng URL outbound, attacker có thể gây **SSRF và làm lộ raw token/secret**.

### 13.2. Multi-issuer là bài toán routing tin cậy

Một RS có thể tin AS-A và AS-B, nhưng opaque token không tự chứa issuer đáng tin có thể đọc offline. Nếu cần chọn introspector:

- Dùng **issuer registry/route config đã xác thực**.
- Không chọn hostname dựa trên một chuỗi chưa verify của token.
- Tách caller credentials theo AS.
- Tách cache namespace theo issuer/caller/resource.
- Áp audience validation tương ứng AS.
- Không gửi token của AS-A tới AS-B trừ khi có thiết kế trust rõ và quyền phù hợp.

## 14. Request và response có thể bị ghi log ở đâu?

Một request introspection chứa:

```http
Authorization: Basic <RS_SECRET_REPRESENTATION>

token=<OPAQUE_ACCESS_TOKEN>
```

Cả hai đều là dữ liệu nhạy cảm. Nếu log chúng, một hệ thống observability có thể trở thành nơi rò rỉ credential dù đường request chính dùng HTTPS.

### 14.1. Những dữ liệu cần redact

- Inbound `Authorization: Bearer ...`.
- Outbound `Authorization: Basic ...`.
- Form body `token=...`.
- `client_secret` khi dùng body authentication.
- Refresh token và session cookies nếu xuất hiện trong luồng liên quan.
- Full introspection response có `sub`/PII nếu không cần thiết.
- Private key/certificate secret cho mTLS/private_key_jwt.
- Credential trong exception stack trace, APM instrumentation và HTTP wire logs.

### 14.2. Thông tin có thể log

```json
{
  "operation": "oauth.introspection",
  "issuerAlias": "primary-as",
  "resource": "orders-api",
  "callerId": "orders-resource-server",
  "result": "INACTIVE",
  "latencyMs": 52,
  "httpStatus": 200,
  "cache": "MISS",
  "traceId": "trace-example"
}
```

Đây là **dữ liệu minh họa**. `callerId` có thể cũng là metadata nội bộ cần hạn quyền. Không dùng token/string proof làm label metric; nếu cần tương quan, dùng **fingerprint HMAC** có khóa bí mật nội bộ, không biến fingerprint thành credential mới.

### 14.3. Không tắt redaction khi AS lỗi

Một lỗi thường gặp là HTTP client/logging middleware chỉ ghi raw request khi status != 200. Điều này khiến **AS outage hoặc rotation lỗi** là thời điểm credential dễ bị lộ nhất. Kiểm thử **success path và error path**.

## 15. Caching request/response introspection

Không phải mọi request HTTP phải đi tới AS nếu RS có cache metadata hợp lệ theo chính sách. Nhưng cache thay đổi ngữ nghĩa thời gian của `active`.

### 15.1. Luồng có cache

```mermaid
flowchart TD
    A["RS nhận Bearer T"] --> D{"Authoritative deny marker?"}
    D -->|Có| X["DENY"]
    D -->|Không| B{"Metadata cache còn hạn,<br/>đúng issuer/resource context?"}
    B -->|Có| C["Dùng metadata cached"]
    B -->|Không| E["HTTPS POST /introspect"]
    E --> F{"AS response hợp lệ?"}
    F -->|Không| Y["DENY / dependency error"]
    F -->|Có| G{"active === true?"}
    G -->|Không| X
    G -->|Có| H["TTL theo max config/exp"]
    H --> I["Cache metadata với policy"]
    I --> C
    C --> J{"Đúng audience/scope/<br/>sender proof và domain quyền?"}
    J -->|Không| X
    J -->|Có| K["ALLOW"]
```

### 15.2. Cache key cần giữ đúng ngữ cảnh

Pseudocode:

```text
tokenFingerprint = HMAC(cacheFingerprintSecret, rawAccessToken)
cacheKey = (
    configuredIssuer,
    resourceOrIntrospectionCallerContext,
    tokenFingerprint
)
```

Không dùng token prefix, `sub` hoặc client ID làm cache key thay token. Hai token khác nhau có thể cùng user nhưng khác scope/audience/revocation status.

### 15.3. TTL không vượt expiration

Nếu AS trả `exp`:

```text
remaining = max(0, tokenExpUnixSeconds - nowUnixSeconds - skewMargin)
positiveTtl = min(configuredPositiveMaxTtl, remaining)
```

Nếu `exp` không có, dùng TTL hữu hạn được quy định theo AS–RS contract hoặc không cache cho endpoint nhạy cảm. `exp` optional theo RFC 7662; không suy là vô hạn.

### 15.4. Caching và revocation

AS có thể revoke T ngay sau khi RS nhận `active:true`. Nếu RS cache 30 giây không invalidation, token có thể tiếp tục được RS chấp nhận trong cửa sổ stale.

```mermaid
sequenceDiagram
    autonumber
    participant R as Spring RS
    participant C as Cache
    participant AS as Authorization Server
    participant SOC as Incident Controller
    R->>AS: Introspect T
    AS-->>R: active=true
    R->>C: Store metadata TTL 30s
    SOC->>AS: Revoke T
    AS->>AS: Commit T inactive
    R->>C: Lookup T
    C-->>R: Stale active=true nếu chưa invalidate
    AS-->>C: Trusted deny/invalidation event nếu có
    C->>C: Remove active, mark deny
    R->>AS: Revalidate after invalidation
    AS-->>R: active=false
```

**RFC 7009** mô tả token revocation endpoint, nhưng một HTTP 200 từ revoke **không bảo đảm mọi RS đã hết cache**. Cần policy TTL, invalidation, deny overlay và **revoke-to-deny SLO**.

### 15.5. Chống race khi response active cũ đến sau deny

```text
T0: RS POST introspection T; AS đọc active=true.
T1: AS revoke T.
T2: RS nhận event deny version=42.
T3: Introspection response active=true từ T0 tới RS.
```

Nếu cache setter ghi đè deny, token có thể “sống lại” trái policy. Khi có event/version đáng tin, bảo đảm **authoritative deny mới thắng stale allow cũ**, hỗ trợ idempotency và sự kiện đảo thứ tự.

## 16. Request introspection khi token đã bị revoke

Nếu RS không cache hoặc cache đã invalidated:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Authorization: Basic <RS_CREDENTIALS>
Content-Type: application/x-www-form-urlencoded

token=opq_REVOKED_EXAMPLE_TOKEN
```

AS trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

Resource Server **không tạo authenticated principal từ token này**.

### 16.1. Không tự sửa `active` trong ứng dụng

Sai:

```javascript
// PHẢN VÍ DỤ:
if (asTimeout) return { active: true, sub: "guest" };
```

Sai cả:

```javascript
// PHẢN VÍ DỤ:
if (httpStatus === 200) return { active: true };
```

Đúng là giữ **nghĩa `active` do AS trả** và không dùng dependency failure làm thành công.

### 16.2. Revoke một AT khác revoke RT/grant

- Revoke AT có thể làm AS trả `active:false` cho token đó.
- Revoke RT có thể không làm mọi AT liên quan inactive lập tức, tùy AS policy.
- Revoke grant/family có phạm vi khác; cần AS capability cụ thể.
- Xóa BFF session/cookie không mặc nhiên revoke AT ở AS.
- Chặn cached active tại RS là trách nhiệm kiến trúc riêng.

## 17. Custom `OpaqueTokenIntrospector`: kiểm tra policy sau request

Spring Security cho phép một decorator kiểm tra thêm metadata do delegate introspection đã xác minh. Ví dụ: API chỉ nhận token dành cho `https://api.orders.example`.

### 17.1. Audience validator

```java
import java.util.Collection;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class OrdersAudienceIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;

    public OrdersAudienceIntrospector(
            OpaqueTokenIntrospector delegate,
            String expectedAudience
    ) {
        this.delegate = delegate;
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // Delegate phải xác minh với AS đáng tin trước.
        OAuth2AuthenticatedPrincipal principal =
                delegate.introspect(token);

        Object aud = principal.getAttribute("aud");
        boolean matches = expectedAudience.equals(aud)
            || (aud instanceof Collection<?> values
                && values.contains(expectedAudience));

        if (!matches) {
            // Không log raw token.
            throw new BadOpaqueTokenException(
                "Access token not intended for this resource"
            );
        }

        return principal;
    }
}
```

**Giới hạn ví dụ:**

- Delegate phải thực sự gọi AS/nguồn xác minh đáng tin, không phải stub cho phép mọi token.
- Kiểm tra định dạng/kiểu `aud` dựa trên AS–RS contract. Một provider có thể normalize array/string khác nhau.
- Không dùng prefix match hostname hoặc substring.
- Code chưa xử lý đầy đủ issuer, token type, `cnf` và domain policy.
- Nếu thiếu audience bắt buộc, phải từ chối chứ không mặc định “mọi API”.

### 17.2. Thứ tự xử lý phù hợp

```text
Token T from untrusted client
  -> Delegate introspection (AS trusted)
  -> active check
  -> audience/issuer/type metadata policy
  -> scope authority mapping
  -> sender proof validation if applicable
  -> object/tenant policy
  -> ALLOW / DENY
```

Một decorator không nên biến AS 401/timeout thành principal hợp lệ chỉ vì không muốn endpoint trả lỗi.

### 17.3. Tương tác với `SecurityFilterChain`

Có thể gắn introspector được tạo sẵn:

```java
// Đoạn wiring minh họa; phải có bean OrdersAudienceIntrospector
// được xây từ một delegate HTTP introspection hợp lệ.
@Bean
SecurityFilterChain ordersChain(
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

Ví dụ này **không đặt cạnh SecurityFilterChain tối thiểu ở trên như hai chain trùng nhau**. Cần wiring đúng một chain/route rõ ràng, tránh circular bean dependency nếu decorator inject chính bean `OpaqueTokenIntrospector` mà nó đang tạo.

## 18. Nên tùy biến request HTTP trong trường hợp nào?

Không phải mọi thay đổi policy cần tự viết HTTP transport. Chỉ tùy biến khi có yêu cầu cụ thể như:

- AS yêu cầu `private_key_jwt` hoặc mTLS caller authentication.
- AS cần thêm form parameter hợp đồng riêng.
- Cần HTTP client timeout/bulkhead/proxy/trust store không có trong auto-config cơ bản.
- Cần chọn AS introspection endpoint đã đăng ký theo multi-issuer routing.
- Cần cache/introspection instrumentation an toàn.
- Cần kiểm tra signed introspection response theo profile.
- Cần response error classification đặc biệt.

**Không tự viết raw HTTP client chỉ để đổi `scope` thành `SCOPE_*`**; việc này thuộc layer ánh xạ principal/policy.

### 18.1. Pseudocode HTTP adapter

```text
function introspectOpaqueToken(rawToken, trustedRouteContext):
    issuer = trustedIssuerRegistry.forResource(trustedRouteContext)
    endpoint = issuer.configuredIntrospectionUri

    credential = secretManager.loadAuthorizedCallerCredential(
        issuer.introspectionCallerIdentity
    )

    request = HttpRequest(
        method = POST,
        url = endpoint,
        contentType = "application/x-www-form-urlencoded",
        accept = "application/json",
        body = formEncode({ "token": rawToken }),
        authentication = configuredClientAuth(credential),
        tlsVerification = REQUIRED,
        redirects = DISABLED_OR_STRICTLY_CONTROLLED,
        timeout = boundedTimeout
    )

    result = httpClient.execute(request)

    if result.transportFailure:
        throw DependencyUnavailableError

    if result.status is callerAuthError:
        throw IntrospectionCallerAuthenticationError

    if result.status != 200:
        throw IntrospectionProtocolError

    response = parseBoundedJson(result.body)

    if response.active is not exactly boolean true:
        throw InvalidOpaqueTokenError

    validateIssuerAudienceExpirationAndRequiredClaims(
        response, trustedRouteContext
    )

    return verifiedPrincipalAndAuthorities(response)
```

Đây là **pseudocode**, không phải Java/Spring API chuẩn. **Đừng bỏ qua** form encoding, TLS trust, caller authorization, response schema, token profile và cache/revocation. Các exception có thể cần map thành HTTP 401/403/503 theo gateway/Spring handler.

### 18.2. Điểm extension và phiên bản

Trong Spring Security, `OpaqueTokenIntrospector` là interface công khai tương đối ổn định để tổ chức validation. Nhưng implementation HTTP bên dưới, builder methods và các constructor transport tùy biến **có thể khác giữa Spring Security 6.x và các phiên bản mới**.

Chọn triển khai bằng cách:

1. Đọc BOM/version thực tế của dự án.
2. Kiểm tra tài liệu Spring Security đúng version.
3. Viết contract tests trên request HTTP AS nhận được.
4. Không tự copy mã nội bộ framework sang ứng dụng.
5. Không cập nhật dependency chỉ để dùng một API chưa được kiểm chứng.

## 19. Signed introspection response: khi AS hỗ trợ RFC 9701

**RFC 7662** định nghĩa JSON introspection response qua protected endpoint. Một AS có thể hỗ trợ **RFC 9701 — JWT Response for OAuth 2.0 Token Introspection**, trả thông tin dạng JWT có ký theo profile.

Lúc này, RS cần kiểm tra:

- JWT response được nhận từ đúng AS.
- Chữ ký hợp lệ với key/trust phù hợp.
- `iss` và **audience của JWT response** đúng RS/caller mong đợi.
- Thời gian, token type và nested metadata theo profile.
- **Audience của access token** vẫn đúng API đích.

**Hai audience khác nhau**:

```text
Introspection response JWT audience:
  "ai được nhận thông tin này?"

Access token audience:
  "API nào được token dùng để gọi?"
```

Verify chữ ký của response **không thay** `active`, `aud` của access token hoặc object authorization. **Không mặc định Spring opaque token support đã tự verify RFC 9701 response profile nếu chưa được cấu hình/thử nghiệm**.

## 20. DPoP/mTLS và request introspection

Opaque token có thể được gắn với holder key/certificate qua sender-constraining. Introspection response có thể cung cấp **confirmation metadata `cnf`**.

### 20.1. DPoP

Ví dụ metadata:

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "cnf": {
    "jkt": "BASE64URL_JWK_THUMBPRINT"
  }
}
```

RS cần xác minh DPoP proof trong **request client → RS**: chữ ký, public JWK thumbprint khớp `cnf.jkt`, `htm`/`htu`, `iat`/`jti`, `ath` và nonce nếu được yêu cầu theo **RFC 9449**.

**Introspection HTTP request RS → AS** với Basic caller authentication **không phải DPoP proof** của client. Dù AS trả `active:true` và `cnf.jkt`, RS vẫn phải verify proof của request hiện tại.

### 20.2. mTLS certificate-bound token

Ví dụ metadata:

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "cnf": {
    "x5t#S256": "BASE64URL_SHA256_DER_CLIENT_CERT"
  }
}
```

RS/gateway tin cậy cần so thumbprint client certificate **đã xác thực ở kết nối client→RS/gateway** với metadata.

**Chứng chỉ mTLS mà RS dùng để tự xác thực với AS introspection** có thể là **chứng chỉ khác** với certificate của client trình access token. Không nhầm hai trust boundaries:

```text
Client -> RS:
  holder certificate/proof for access token binding

RS -> AS:
  RS caller authentication for introspection
```

### 20.3. Không fallback sender-constrained token sang Bearer

Nếu API yêu cầu DPoP/mTLS, một response introspection active **không đủ** để cho qua request thiếu proof hoặc cert. Việc client chỉ gửi chuỗi token phải bị từ chối theo token profile.

## 21. Reactive WebFlux: request introspection vẫn là HTTP POST

Spring Security có reactive counterpart:

- `SecurityWebFilterChain` và `ServerHttpSecurity`.
- `ReactiveOpaqueTokenIntrospector`.
- HTTP client có thể thực hiện introspection không chặn event loop khi được cấu hình phù hợp.

Ví dụ cấu hình:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

import static org.springframework.security.config.Customizer.withDefaults;

@Configuration
public class ReactiveSecurityConfiguration {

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

**Lưu ý:**

- Đoạn reactive minh họa không có cấu hình CSRF riêng; phải quyết định theo loại API/cookie và contract thực tế.
- Nếu triển khai custom reactive introspector, không gọi blocking HTTP client trực tiếp trên event-loop.
- Cần timeout, backpressure, connection pool và bounded retries.
- Wire format RFC 7662 vẫn là **POST form-urlencoded với token**, và caller authentication vẫn là trách nhiệm RS.

## 22. Test request HTTP với mock AS

Một unit test chỉ giả lập `OpaqueTokenIntrospector` trả principal **không chứng minh** RS gửi HTTP introspection đúng. Muốn kiểm thử request, dùng **mock HTTP server hoặc AS test instance** với credential synthetic.

### 22.1. Test contract tối thiểu

AS mock phải xác nhận:

1. Request dùng `POST`.
2. URL/path đúng endpoint đã cấu hình.
3. Request có `Content-Type: application/x-www-form-urlencoded`.
4. Body có parameter `token` chính xác sau khi decode.
5. `token_type_hint` nếu có là tùy chọn và đúng contract.
6. Caller auth đúng phương thức/credential synthetic.
7. Không có token trong URL.
8. Request đi qua TLS khi kiểm thử tích hợp/trust.
9. Không forward credentials theo redirect host khác.
10. Timeout/error semantics được xử lý fail closed.

### 22.2. Test token chứa ký tự đặc biệt

```text
Synthetic token:
  opq+abc/def==&suffix

Expected decoded form field:
  token == "opq+abc/def==&suffix"

Not:
  token == "opq abc/def=="
  suffix == ""
```

Điểm kiểm thử là **form encoding**, không phải giá trị token có cấu trúc nào. Một token random thực có thể có charset khác; RS phải truyền nguyên vẹn.

### 22.3. Test AS response mẫu

AS mock trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "sub": "user-42",
  "scope": "orders.read",
  "aud": "https://api.orders.example",
  "exp": 1893456000
}
```

RS phải tiếp tục đúng route/tenant policy, không tự cho phép mọi resource chỉ vì token active.

### 22.4. Test AS caller secret sai

AS mock trả:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="introspection"
```

**Kỳ vọng:** RS không tạo principal hợp lệ; vận hành nhận diện đây là **introspection caller credential** hoặc integration error chứ không tự gán user token inactive.

### 22.5. Test revocation sau cache

AS lần đầu trả `active:true`, sau revoke trả `active:false`. Nếu RS cache active, đo thời điểm RS thực sự deny, không chỉ test AS database. Thử event order inversion và multi-replica propagation nếu có.

## 23. Ma trận kiểm thử toàn diện

| ID | Input/tình huống | Kết quả mong đợi |
| --- | --- | --- |
| 01 | Protected request không có Bearer token | 401/challenge theo policy |
| 02 | Bearer token ở header đúng scheme | Trích xuất token, introspect |
| 03 | Token chỉ có trong query `access_token` nhưng route cấm | Không mặc định nhận |
| 04 | Hai Bearer credentials mâu thuẫn | Từ chối theo resolver |
| 05 | Opaque token dài bất thường | Size guard/rate limit |
| 06 | AS URI do header client tự khai | RS không gửi token tới URL đó |
| 07 | AS URI có HTTP thay HTTPS ở prod | Security review/config chặn |
| 08 | Introspection HTTP method GET | Contract test phát hiện sai |
| 09 | Introspection HTTP method POST | Đúng theo RFC 7662 |
| 10 | Body JSON thay form-urlencoded | Contract test phát hiện sai |
| 11 | Body không có `token` | AS/contract từ chối |
| 12 | Body `token` chứa `+`, `&`, `=`, `/` | Encode/decode nguyên vẹn |
| 13 | `token_type_hint` bị thiếu | AS xử lý theo RFC/contract, không tự coi là lỗi bắt buộc |
| 14 | `token_type_hint` sai | Không biến hint thành proof |
| 15 | Basic caller credential đúng | AS xác thực RS |
| 16 | Basic caller credential sai | AS 401, RS fail closed |
| 17 | Client ID RS khác token `client_id` | Không coi là mismatch mặc định |
| 18 | Secret RS bị rotate nhưng pod cũ dùng A | Caller auth 401, alert cấu hình |
| 19 | AS yêu cầu mTLS, RS gửi Basic | Test phát hiện auth method mismatch |
| 20 | AS yêu cầu private_key_jwt, RS không ký assertion | Test phát hiện profile mismatch |
| 21 | Secret xuất hiện trong URL | Test chặn leakage |
| 22 | AS redirect tới attacker host | HTTP client không forward secret/token |
| 23 | AS TLS hostname sai | Không tin response |
| 24 | AS certificate chain invalid | Không tắt TLS verification |
| 25 | Egress proxy ghi Basic Authorization | Redaction test phát hiện |
| 26 | AS HTTP 200 + `active:true` | Tiếp tục metadata checks |
| 27 | AS HTTP 200 + `active:false` | RS từ chối token |
| 28 | AS HTTP 200 + `active:"true"` | Từ chối sai kiểu |
| 29 | AS HTTP 200 + `active:1` | Không ép kiểu thành true |
| 30 | AS HTTP 200 thiếu `active` | Từ chối |
| 31 | AS HTTP 200 + JSON hỏng | Từ chối |
| 32 | AS HTTP 200 + body quá lớn | Bounded response handling |
| 33 | AS HTTP 400 do malformed form | Lỗi tích hợp, không cấp quyền |
| 34 | AS HTTP 401 do caller secret | Không suy user token revoked |
| 35 | AS HTTP 403 do caller policy | Không nâng caller permission mặc định |
| 36 | AS HTTP 429 | Bounded backoff, không fail open |
| 37 | AS HTTP 503 | Không cấp quyền nếu không có metadata hợp lệ |
| 38 | AS timeout | Fail closed, dependency metrics |
| 39 | AS response chậm nhiều request | Bulkhead/timeout không làm cạn worker |
| 40 | Retry AS 401 vô hạn | Test phát hiện storm |
| 41 | Random token spraying | Rate limit/concurrency controls |
| 42 | Token active nhưng audience Billing gửi Orders | RS từ chối |
| 43 | Audience cùng prefix nhưng hostname khác | Exact match, từ chối |
| 44 | Scope `orders.readall` nhưng route đòi `orders.read` | Exact scope match, từ chối |
| 45 | Token có `orders.read` cho POST yêu cầu `orders.write` | 403 |
| 46 | Token có scope đúng nhưng tenant khác | Domain policy từ chối |
| 47 | Token hết `exp` nhưng cache active | Không kéo dài quá hạn |
| 48 | AS revokes token, response sau trả inactive | RS từ chối |
| 49 | Cached active sau revoke | Đo revoke-to-deny latency |
| 50 | Deny event đến trước introspection response cũ | Deny thắng stale allow |
| 51 | Multi-region RS chưa nhận invalidation | Phát hiện propagation gap |
| 52 | Cache key chỉ dựa token prefix | Test collision/cross-token contamination |
| 53 | Cache issuer A được dùng cho issuer B | Chặn dùng chéo trusted context |
| 54 | HTTP client follow redirect sang host lạ | Không leak secret/token |
| 55 | Introspection endpoint bị lấy từ request body | Không chọn URL từ attacker |
| 56 | Inbound Bearer header bị forward như Basic caller | Contract test phát hiện |
| 57 | Custom introspector bỏ `active` check | Negative test chặn |
| 58 | Custom introspector AS outage → admin principal | Fail-open test phát hiện |
| 59 | Custom introspector log raw token | Security test phát hiện |
| 60 | DPoP-bound token thiếu proof | Không downgrade sang Bearer |
| 61 | DPoP proof có `cnf.jkt` mismatch | Từ chối |
| 62 | DPoP proof replay `jti` | Từ chối theo policy |
| 63 | mTLS-bound token gửi cert khác | Từ chối binding mismatch |
| 64 | RS→AS mTLS cert bị nhầm với client→RS cert | Test phân biệt hai kết nối |
| 65 | Signed introspection response bị sửa | Reject theo RFC 9701 profile |
| 66 | Signed response đúng chữ ký nhưng wrong access-token audience | Vẫn từ chối |
| 67 | Spring MVC custom introspector gửi request blocking có timeout | Không treo worker vô hạn |
| 68 | WebFlux custom introspector blocking event-loop | Architecture/test phát hiện |
| 69 | Mock principal test pass nhưng HTTP Basic thực sai | Contract test bổ sung phát hiện |
| 70 | AS 401 sau secret rotation | Metric phân biệt dependency với invalid user token |
| 71 | Raw `Authorization` lọt APM khi exception | Redaction test chặn |
| 72 | Introspection response chứa PII không cần thiết | Data minimization/redaction |
| 73 | RS logs token fingerprint không có scope tenant context | Audit kiểm tra correlation đúng policy |
| 74 | Route admin/debug không đi qua SecurityFilterChain | Integration test phát hiện |
| 75 | Object authorization thay đổi nhưng token cache còn active | RS vẫn enforce domain policy |
| 76 | Client dùng RT thay AT nhưng AS trả metadata | Route policy không chấp nhận RT |
| 77 | AS outage, cache expired | RS không ALLOW |
| 78 | AS outage, cache còn hạn đúng context | Chỉ xử lý theo documented policy |
| 79 | Client đọc HTTP error chứa raw introspection secret | Không expose |
| 80 | AS HTTP 200 + active true, request từ unauthorized tenant | Deny object/tenant |

Chạy các test qua **Spring Security filter chain và mock AS HTTP thật**, với synthetic tokens. Không gửi access token/secret production tới công cụ kiểm thử public. Với proxy/multi-region, cần test đường ingress và mạng thực tế, không chỉ unit test validator.

## 24. Ví dụ test case theo cách nghĩ Given–When–Then

### Test A — Form encoding

```text
Given:
  raw token = "opq+abc/def==&suffix"
When:
  Spring RS introspects
Then:
  AS mock receives POST /oauth2/introspect
  Content-Type is application/x-www-form-urlencoded
  decoded token form value exactly matches raw token
  no token appears in URL
```

### Test B — Basic authentication

```text
Given:
  introspection caller ID = orders-resource-server
  secret = synthetic secret S
When:
  Spring RS introspects T
Then:
  AS receives caller auth for orders-resource-server
  AS rejects wrong secret
  test reports caller-auth failure, not inactive user token
```

### Test C — Token inactive

```text
Given:
  AS returns HTTP 200 {"active": false}
When:
  Client calls GET /api/orders/ord-123
Then:
  RS does not construct authenticated principal
  Protected resource is not returned
```

### Test D — Wrong audience

```text
Given:
  AS returns active=true
  aud=https://api.billing.example
  scope=orders.read
When:
  Client calls Orders API
Then:
  RS denies token despite valid introspection caller auth
```

### Test E — AS outage

```text
Given:
  AS timeout and no valid cached metadata
When:
  Client presents opaque token
Then:
  RS denies access or returns dependency error
  RS never fabricates active=true
```

### Test F — Revocation race

```text
Given:
  AS commits revoke(T)
  RS receives authenticated deny event v42
  old active=true introspection response arrives later
Then:
  RS remains DENY for T
```

### Test G — Token leakage

```text
Given:
  AS returns 401 during client-secret rotation
When:
  HTTP client logs error
Then:
  Basic credential and raw token are absent
  callerId and safe error code may be recorded
```

## 25. Runbook chẩn đoán request introspection lỗi

### 25.1. Client luôn nhận 401

Kiểm tra theo thứ tự:

1. RS có trích xuất đúng Bearer token không?
2. Endpoint AS/introspection URI có đúng không?
3. AS HTTP 200 `active:false` hay HTTP 401 caller auth?
4. Credential RS có đúng secret version và auth method không?
5. AS có trả metadata thiếu audience/scope bắt buộc?
6. Spring custom introspector có thay auto-config nhưng bỏ credential không?
7. Spring Security chain/route rule có deny request trước Controller không?
8. Domain policy có trả 403/404 dù token active không?

Đừng tắt `oauth2ResourceServer` hoặc bật `permitAll` để “sửa” lỗi.

### 25.2. AS trả 401 sau deployment/rotation

Khả năng: RS dùng client secret cũ, sai profile, custom HTTP client không gắn Basic header, secret manager chưa cập nhật, hoặc credential hết hạn. So secret version **qua metadata tham chiếu**, không in plaintext.

Kiểm tra mọi replicas/regions. Một pod còn dùng A trong khi AS đã disable A có thể làm request ngẫu nhiên 401 theo load balancer.

### 25.3. AS trả 200 nhưng ứng dụng vẫn từ chối

Cần xem **body**:

- `active:false`?
- `aud` sai resource?
- `scope` thiếu?
- `exp` hết hạn?
- Domain object khác tenant?
- DPoP/mTLS proof thiếu/không đúng?
- Response schema/type sai?

AS HTTP 200 chỉ là **giao tiếp introspection thành công**, không phải quyết định cuối cùng của RS.

### 25.4. Latency tăng mạnh khi AS chậm

- Đo introspection QPS/latency/error rate.
- Kiểm tra connection pool và timeout.
- Xem có token spraying gây AS load không.
- Xem caching TTL và invalidation có đúng policy không.
- Áp concurrency cap/backoff và scale AS nếu phù hợp.
- Không cache `active:true` vô hạn.
- Không bỏ token validation để đạt latency.

### 25.5. Token đã revoke vẫn dùng được

Có thể là:

- RS vẫn cache active.
- Invalidation event bị mất.
- Một region chưa cập nhật.
- Gateway/RS có đường bypass.
- AS không hỗ trợ revoke AT theo cách bạn giả định.
- Token khác cùng grant chưa bị revoke.
- Request dài đã được authorize trước khi revoke.

Đo **revoke-to-deny** trên mọi RS liên quan; không chỉ xem AS database hoặc revocation HTTP 200.

## 26. Checklist production cho request tới introspection

1. **Dùng POST `application/x-www-form-urlencoded`** theo RFC 7662.
2. **Có form parameter `token`** đúng giá trị; `token_type_hint` là optional.
3. **Dùng form encoder**; không nối token string thủ công.
4. **Không đưa token hoặc caller secret vào URL**.
5. **Endpoint AS lấy từ trusted configuration**, không từ request/header của client.
6. **Xác thực caller RS với AS** theo Basic/mTLS/private_key_jwt đúng profile.
7. **Tách RS introspection credential với OAuth client issuing credential**.
8. **Lưu client secret ở secret manager/env bảo vệ**, không commit Git.
9. **Bảo vệ TLS trust/hostname**, không tắt certificate verification.
10. **Không forward Basic/Bearer credential theo redirect tới host khác**.
11. **Áp egress controls và rate limits** để giảm SSRF/token spraying.
12. **Giới hạn connect/read timeout và response size**.
13. **Retry có giới hạn/backoff**, không retry 401/403 vô hạn.
14. **Phân biệt `active:false` với caller 401/403 và AS outage**.
15. **Không tạo authenticated principal nếu thiếu metadata tin cậy**.
16. **Kiểm tra audience đúng RS**, không dùng substring/prefix.
17. **Kiểm tra scope exact và expiration**, không cấp quyền khi thiếu field policy.
18. **Domain authorization với owner/tenant/ACL** bắt buộc sau token validation.
19. **DPoP/mTLS binding phải được verify ở request client→RS** nếu token yêu cầu.
20. **Cache metadata hữu hạn**, không vượt `exp` và theo trusted issuer/resource context.
21. **Có revocation-aware invalidation/deny overlay** khi SLO yêu cầu.
22. **Không để active response cũ ghi đè deny mới**.
23. **Không log raw token/Basic secret hoặc full introspection body** ở mọi hop.
24. **Tách môi trường/issuer/Resource Server caller credentials**, hạn quyền introspection.
25. **Custom introspector phải được contract-test với mock AS HTTP**, không chỉ mock principal.
26. **Test AS HTTP 401/403/429/5xx, timeout, malformed JSON**.
27. **WebFlux dùng transport non-blocking** nếu reactive.
28. **Kiểm tra HTTP client và Spring Security version thực tế**.
29. **Đo introspection latency/error, cache hit/miss và revoke-to-deny**.
30. **Có runbook rotation, AS outage và token leakage** không fail open.

**Kết luận:** Với **opaque access token**, `OpaqueTokenIntrospector` của Spring Security là cầu nối để Resource Server thực hiện một **request RFC 7662 tới Authorization Server**, thường qua **HTTPS POST**, body **`application/x-www-form-urlencoded`** chứa **`token`**, cùng caller authentication của chính RS. Đúng format HTTP là điều kiện cần, nhưng **chưa đủ**: AS phải xác thực/ủy quyền caller, RS phải xử lý `active` đúng kiểu, phân biệt lỗi 401/403/5xx và tiếp tục kiểm tra audience, scope, expiration, sender binding và object/tenant authorization. TLS, secret management, timeout, retry, redaction, caching và revocation-aware state quyết định liệu hệ thống an toàn trong điều kiện production hay chỉ chạy được happy path.

### Tài liệu chuẩn tham khảo

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** client authentication, confidential/public clients và access token.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** cách trình Bearer token tới Resource Server.
- **RFC 7662 — OAuth 2.0 Token Introspection:** request POST, `token`, optional `token_type_hint`, caller authorization và response `active`.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revoke access/refresh token và trạng thái sau thu hồi.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** resource/audience của token.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** mTLS client auth và binding.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender-constrained token và proof.
- **RFC 7638 — JSON Web Key (JWK) Thumbprint:** so public JWK thumbprint cho DPoP.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** hướng dẫn security cho token/grant.
- **RFC 9701 — OAuth 2.0 Token Introspection with JWT Response:** signed introspection response khi profile áp dụng.
- **Spring Security Reference — OAuth 2.0 Resource Server / Opaque Tokens:** `OpaqueTokenIntrospector`, servlet/reactive và integration.
- **Spring Boot Reference — OAuth 2.0 Resource Server Auto-configuration:** cấu hình `spring.security.oauth2.resourceserver.opaquetoken`.
- **OWASP Secrets Management Cheat Sheet:** secrets lifecycle và least privilege.
- **OWASP Logging Cheat Sheet:** không lộ token/credential trong logs và traces.
- **OWASP API Security Top 10:** domain object authorization và API security.
