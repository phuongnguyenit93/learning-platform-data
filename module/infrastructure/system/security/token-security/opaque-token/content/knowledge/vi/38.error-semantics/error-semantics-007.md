# Access token đã quá thời hạn: ngữ nghĩa lỗi trong OAuth 2.0 opaque token

**Chương:** Error semantics  
**Mô-đun:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

Một **OAuth 2.0 access token đã quá thời hạn** không còn là bằng chứng hợp lệ để Client truy cập Resource Server (RS). Với **opaque access token**, RS thường không thể đọc chuỗi token để tự suy thời điểm hết hạn; RS hỏi Authorization Server (AS) qua **token introspection** theo **RFC 7662**, hoặc sử dụng một kết quả xác minh được phép lưu cache và còn hợp lệ. Khi credential không được chấp nhận, **ngữ nghĩa phản hồi HTTP/OAuth** phải đủ rõ để Client xử lý đúng, đồng thời không tiết lộ thông tin nhạy cảm hay nhầm sự cố AS với token hết hạn.

Mấu chốt của bài:

> **Token thực sự hết hiệu lực → protected API không cấp quyền; trong Bearer token HTTP API, lỗi credential thường được trả dưới dạng `401 Unauthorized` kèm `WWW-Authenticate: Bearer ... error="invalid_token"` theo RFC 6750. Nhưng `active:false` chỉ cho biết token không active theo AS, không bắt buộc tiết lộ nó hết hạn, bị revoke hay chưa từng tồn tại.**

Bài phân tích ranh giới **401/403/503/504**, phân biệt `invalid_token` với `insufficient_scope` và `invalid_grant`, cách Spring Security Servlet Resource Server xử lý bằng `OpaqueTokenIntrospector` và Bearer entry point, chính sách client refresh token, thời hạn/cache/clock skew, API Gateway, privacy/telemetry và test. Các ví dụ Java hướng tới **Spring Boot 3.x / Spring Security 6.x** (hoặc các phiên bản tương thích khác sau khi kiểm BOM); ví dụ HTTP sử dụng domain giả `example.test` và token giả không có giá trị thật.

## 1. Đặt lỗi token hết hạn vào đúng luồng OAuth 2.0

Ba thành phần có vai trò khác nhau:

| Vai trò | Ví dụ | Trách nhiệm khi access token đã quá hạn |
|---|---|---|
| **OAuth Client** | SPA, mobile app, backend client | Gửi access token; khi được báo credential không hợp lệ, xử lý bằng quy trình xin token mới nếu được phép. |
| **Resource Server (RS)** | `orders-api` | Không cho truy cập protected resource nếu token không active; gửi challenge/lỗi đúng hợp đồng HTTP. |
| **Authorization Server (AS)** | `auth.example.test` | Cấp token, xác định expiration/revocation, trả kết quả introspection; xử lý grant refresh nếu Client có refresh token hợp lệ. |

Đường đi:

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Orders Resource Server
    participant AS as Authorization Server
    C->>RS: GET /orders/42, Bearer A
    RS->>AS: POST /introspect, token=A
    AS-->>RS: HTTP 200, {"active":false}
    Note over RS: Không kết luận được riêng nguyên nhân "expired"
    RS-->>C: 401, WWW-Authenticate: Bearer error="invalid_token"
    opt Client được phép refresh và refresh token còn hợp lệ
        C->>AS: POST /token, grant_type=refresh_token
        AS-->>C: New access token B
        C->>RS: Retry request phù hợp bằng Bearer B
    end
```

**Resource Server không tự dùng refresh token để “sửa” credential của Client**. RS không biến token expired thành `active:true` và không tự cấp token mới. Refresh grant thuộc Client↔AS và yêu cầu quyền/credentials tương ứng.

### Phân biệt “token quá hạn” và “người dùng hết phiên”

- **Access token expired**: credential dành cho RS đã hết hiệu lực; không kết luận người dùng phải đăng nhập lại.
- **Refresh token còn hợp lệ**: OAuth Client có thể xin access token mới nếu grant và policy cho phép.
- **Refresh token expired/revoked/invalid**: Client có thể cần khởi tạo lại authorization flow, nhưng không suy rằng mọi token expired đều cần login.
- **User session hết hạn**: trạng thái phiên đăng nhập tại AS hoặc ứng dụng; có liên hệ nhưng không nhất thiết trùng `exp` của access token.
- **Access token bị revoke trước hạn**: RS cũng có thể thấy `active:false`, nhưng nguyên nhân không phải “quá thời hạn”.

## 2. Ngữ nghĩa chuẩn của `401` và `invalid_token`

**RFC 6750, Section 3.1** mô tả Bearer authentication error. `invalid_token` bao gồm access token đã hết hạn, bị revoke, malformed hoặc không hợp lệ vì lý do khác.

### Phản hồi khi access token expired

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token", error_description="The access token is invalid"
Cache-Control: no-store
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/invalid-access-token",
  "title": "Access token không hợp lệ",
  "status": 401
}
```

Đây là **ví dụ hợp đồng API**, không có nghĩa Spring Security tự trả JSON Problem Details như trên. `WWW-Authenticate` là cơ chế authentication challenge tiêu chuẩn; body tùy ứng dụng, có thể rỗng. `Cache-Control: no-store` là một **biện pháp phòng cache lỗi có context nhạy cảm**, không phải trường bắt buộc của mọi RFC 6750 response.

### Vì sao dùng `401`, không `403`?

Trong tình huống token expired, RS **không chấp nhận credential** để tạo authentication hợp lệ. Do đó `401 Unauthorized` với Bearer challenge phù hợp.

Trong tình huống token **đang active, audience hợp lệ**, nhưng không có `orders:write` để thực hiện hành động ghi, **`403 Forbidden`** thường phù hợp, và có thể dùng Bearer error `insufficient_scope`.

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:write"
```

**Không tự động thêm `scope` vào mọi 403:** chỉ công bố scope cần thiết khi phù hợp với hợp đồng/bảo mật; tránh vô tình tiết lộ capabilities nội bộ.

### HTTP status không đủ nếu thiếu challenge

Client có thể cần xác định lỗi là **Bearer credential invalid** hay một dạng 401 khác. Trong protected Bearer API, gửi `WWW-Authenticate: Bearer` đúng ngữ nghĩa giúp interoperable clients xử lý challenge và phân biệt trạng thái.

## 3. `active:false` của RFC 7662 không có nghĩa chắc chắn “expired”

RS có thể gửi:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RESOURCE_SERVER_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=opa_DEMO_TOKEN_A&token_type_hint=access_token
```

AS trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

Theo **RFC 7662**, `active` là Boolean bắt buộc trong introspection response hợp lệ. Với `active:false`, AS không bắt buộc tiết lộ lý do; token có thể:

- Đã hết hạn theo `exp`/lifetime.
- Đã bị revoke.
- Không tồn tại hoặc bị gửi sai AS.
- Chưa có hiệu lực theo `nbf` hoặc grant state.
- Không phải token mà RS được phép introspect.
- Không được AS tiết lộ thông tin cho bên introspection caller vì policy.

**RS biết rằng nó không được xác thực request bằng token đó**, nhưng **không biết chắc nguyên nhân “hết hạn”** chỉ từ body `{"active":false}`.

### Không lạm dụng HTTP 200 của introspection

```text
HTTP response from AS: 200 OK
Body: {"active":false}

Wrong interpretation:
    HTTP 200 -> token valid -> allow API

Correct:
    HTTP 200 -> introspection request processed
    active:false -> no valid token authentication
    -> reject protected API credential
```

### Lỗi tiêu chuẩn phía Client vẫn là `invalid_token`

RS có thể trả Bearer `invalid_token` cho Client dù không biết nguyên nhân inactive cụ thể, bởi `invalid_token` **bao gồm nhiều tình huống invalid credential**, không riêng token expired.

**Không nên tạo một mã lỗi API riêng `access_token_expired` và cam kết đó là nguyên nhân chính xác** nếu chỉ có `active:false`. Nếu tổ chức yêu cầu phân biệt expired/revoked, cần một **AS extension contract có thẩm quyền**, đánh giá privacy side channel và xử lý metadata tùy quyền, không tự suy từ chuỗi opaque token.

## 4. Expiration là thuộc tính lifecycle, không phải mô tả của chuỗi token

AS có thể trả response khi phát token:

```json
{
  "access_token": "opa_DEMO_TOKEN_A",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read",
  "refresh_token": "rf_DEMO_REFRESH_TOKEN"
}
```

**`expires_in`** trong token endpoint response là thời hạn tính bằng **giây** theo OAuth token response convention, không phải timestamp tuyệt đối. AS cũng có thể lưu `expires_at`/`exp` nội bộ, được chuyển thành metadata trong introspection:

```json
{
  "active": true,
  "sub": "usr_demo_42",
  "scope": "orders:read",
  "aud": ["api://orders"],
  "exp": 2000000600,
  "iat": 2000000000,
  "nbf": 2000000000
}
```

**`exp`, `iat` và `nbf` trong RFC 7662 response là timestamp Unix epoch seconds khi được trả**, nhưng các trường này không bắt buộc giống `active`. Thời điểm access token có hiệu lực là **quyết định dựa trên AS policy**, không phải một chữ số có thể đọc từ opaque token.

### Tại sao token string không được chứa logic “nhìn là biết expired”?

Nếu token là opaque, RS không được suy thời hạn từ prefix `opa_`, suffix dạng ngày, độ dài hoặc format dự đoán được. Dù AS dùng một cấu trúc opaque có mã hóa thông tin nội bộ, RS cũng chỉ nên dựa vào **hợp đồng xác minh được phê duyệt**, thường là introspection.

### Cùng `exp`, trạng thái có thể khác

| Trạng thái | `now` so với `exp` | AS có thể trả gì? |
|---|---|---|
| Token active bình thường. | `now < exp` | `active:true` nếu policy còn cho phép. |
| Token hết hạn. | `now >= exp` | `active:false`. |
| Token bị revoke sớm. | `now < exp` | `active:false`. |
| Token không thuộc quyền introspection caller. | Có thể chưa biết `exp`. | `active:false` mà không tiết lộ metadata. |
| AS timeout. | RS không biết trạng thái mới. | **Không có response đáng tin**; không được tự gán `active:false`. |

**Không mặc định `now < exp` có nghĩa active**; revoke hoặc grant/client policy có thể khiến token inactive trước `exp`.

## 5. Bảng phân biệt `401`, `403`, `400`, `503` và `504`

| Tình huống | Nguồn quyết định | Ngữ nghĩa API thường phù hợp |
|---|---|---|
| Không có Bearer credential ở protected route. | Authentication filter chưa nhận credential. | **401** + `WWW-Authenticate: Bearer ...`; không cần nói expired. |
| Token đã expired, AS trả inactive. | AS xác minh token không active. | **401** + `error="invalid_token"`. |
| Token revoked/unknown, AS trả inactive. | AS không công nhận credential. | **401** + `invalid_token`; không khẳng định expired. |
| Malformed Bearer header/token syntax. | Header parsing/RS policy. | **400 `invalid_request` hoặc lỗi client phù hợp** theo RFC 6750 và parser; không tự coi expired. |
| Token active nhưng thiếu scope. | Authorization logic. | **403** + `insufficient_scope` khi thích hợp. |
| Token active nhưng sai audience hoặc issuer. | Token không intended for this RS. | Không xác thực chấp nhận; thường xử lý như credential invalid theo policy, **không coi là thiếu scope**. |
| Token active nhưng sai owner/tenant của object. | Object-level authorization. | **403** hoặc **404** nếu API có policy che sự tồn tại tài nguyên; không biến thành expired. |
| AS introspection trả HTTP 401 cho RS client credentials. | AS từ chối RS caller, không phải user token. | **Fail closed**; cần phân loại dependency/config error, không gán expired. |
| AS timeout hoặc trả 5xx. | Không có quyết định active đáng tin. | **Fail closed**, có thể **503** theo custom handler; không mặc định framework tự trả 503. |
| Gateway hết thời gian chờ upstream. | Gateway/network deadline. | Gateway có thể trả **504**; không chứng minh access token invalid. |
| Refresh grant bị AS từ chối. | Token endpoint xử lý refresh token/grant. | **OAuth error `invalid_grant`** ở Client↔AS, không phải lỗi API `invalid_token`. |

**HTTP code phải do đúng tầng quyết định.** Không lấy HTTP 401 của AS introspection làm HTTP 401 `invalid_token` của Client một cách máy móc: AS có thể đang từ chối **credential của chính Resource Server**.

## 6. Những Bearer challenge theo RFC 6750 cần phân biệt

### A. Request không gửi token

```http
GET /orders/42 HTTP/1.1
Host: orders.example.test
```

Phản hồi có thể là:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
```

Khi **không có authentication information**, RFC 6750 khuyến cáo không kèm thông tin chi tiết về lỗi token. Đặc biệt **không được gọi là expired** khi chưa từng nhận token.

### B. Request có credential nhưng token invalid/expired

```http
GET /orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opa_EXPIRED_DEMO
```

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

### C. Client dùng hai cách gửi token đồng thời

```http
GET /orders/42?access_token=OPA_QUERY_DEMO HTTP/1.1
Host: orders.example.test
Authorization: Bearer opa_HEADER_DEMO
```

RFC 6750 **không cho dùng nhiều phương thức truyền Bearer trong cùng request**. Tùy parser/policy, đây có thể là `invalid_request`/400. **Không nên cho phép token qua query** trong API hiện đại vì nguy cơ logs, browser history, referrer và analytics; chỉ nhận `Authorization: Bearer` qua TLS.

### D. Token active nhưng không đủ scope

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:write"
```

Lỗi này là **authorization failure**, không nên khiến Client refresh token mù quáng. Client có thể phải khởi động flow yêu cầu consent/scope khác tùy policy, không thể tăng quyền chỉ bằng refresh token cũ.

## 7. Không đưa nguyên nhân nội bộ hoặc token vào error response

Phản hồi nên có **đủ thông tin cho Client chọn hành động**, nhưng không công bố:

- Raw access/refresh token, `Authorization` header hoặc token hash có thể dùng để correlate.
- Introspection client ID/secret, AS internal URI, stack trace/SQL/KeyStore details.
- `sub`, email, tenant, client metadata của token đã bị từ chối nếu không cần thiết.
- Số lần token từng được dùng, chính xác thời điểm bị revoke hoặc grant state đặc biệt nếu tạo token oracle.
- Lý do `active:false` mà AS không cho RS biết.

### `error_description` là tùy chọn

```http
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

Mô tả ngắn, không nhạy cảm có thể bổ sung:

```http
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token", error_description="Token is invalid"
```

**Không dùng `error_description="User usr_17 token revoked at ... by admin ..."`**. Header cần escape/quote đúng chuẩn; nếu dựng thủ công từ input Client có thể gây HTTP header injection. Tận dụng framework entry point/encoder thay vì nối chuỗi vô kiểm soát.

## 8. OAuth error code không được đổi nghĩa theo HTTP layer

Một hệ thống thường có nhiều endpoints cùng trả JSON lỗi:

| Endpoint | Tác nhân | Loại error |
|---|---|---|
| **Protected API `/orders`** | OAuth Client → RS | Bearer `invalid_token`, `insufficient_scope`, `invalid_request`; HTTP status liên quan. |
| **Introspection `/introspect`** | RS → AS | HTTP 200 + `active:false` cho token không active, hoặc HTTP error cho introspection caller/protocol. |
| **Token `/token` refresh grant** | OAuth Client → AS | `invalid_grant` khi refresh token/grant invalid; `invalid_client` khi Client auth sai. |
| **Token revocation `/revoke`** | OAuth Client/authorized caller → AS | RFC 7009 có thể trả success kể cả token đã invalid nhằm giảm thông tin tiết lộ. |

### Ví dụ refresh token invalid

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{"error":"invalid_grant"}
```

Đây là phản hồi **từ token endpoint** khi Client làm refresh grant, không phải thông điệp của Orders API về access token. **Không trả `invalid_grant` trực tiếp từ Resource Server** chỉ vì một access token không active.

### Token bị revoke cũng không phải 403

Nếu AS trả `active:false` do token đã bị revoke, credential hiện không được chấp nhận: **401 invalid_token** thường phù hợp. `403 insufficient_scope` chỉ có ý nghĩa sau khi token được xác thực nhưng thiếu quyền cụ thể.

## 9. Spring Security Servlet xử lý Bearer token ở đâu?

Luồng điển hình với opaque Resource Server:

```mermaid
flowchart TD
    A["HTTP Authorization: Bearer A"] --> B["BearerTokenAuthenticationFilter"]
    B --> C["BearerTokenAuthenticationToken"]
    C --> D["OpaqueTokenAuthenticationProvider"]
    D --> E["OpaqueTokenIntrospector.introspect(A)"]
    E --> F{"AS result"}
    F -->|"active=true"| G["OAuth2AuthenticatedPrincipal"]
    G --> H{"audience/scope/tenant/domain policy"}
    H -->|"allowed"| I["Controller/service"]
    H -->|"denied"| J["403 / policy response"]
    F -->|"active=false"| K["Invalid credential -> 401 Bearer challenge"]
    F -->|"AS error/timeout"| L["Fail closed; dependency error handling"]
```

**`BearerTokenAuthenticationFilter`** tìm credential Bearer theo `BearerTokenResolver`. **`OpaqueTokenAuthenticationProvider`** dùng `OpaqueTokenIntrospector` tạo principal khi AS đã công nhận token; sau đó filter chain/method security đánh giá quyền.

### Bộ ba trách nhiệm

1. **Introspector**: nói token được AS xác thực hay không (và cung cấp attributes).
2. **Authentication entry point**: gửi HTTP challenge khi không xác thực được.
3. **Access denied handler**: xử lý request đã xác thực nhưng không được cấp quyền.

Nếu custom hóa một tầng, không làm mất thông tin cần thiết ở hai tầng còn lại.

## 10. Cấu hình Spring Boot Resource Server với opaque token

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

**Đây là credential RS dùng để gọi AS introspection**, không phải refresh token hoặc `client_id` của người dùng. Secret phải được cấp qua Secret Manager/biến môi trường được bảo vệ, không ghi thật trong Git.

### Bộ lọc bảo vệ API

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersApiSecurity {

    @Bean
    SecurityFilterChain ordersApi(HttpSecurity http) throws Exception {
        http
            .sessionManagement(s -> s.sessionCreationPolicy(
                SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(opaque -> {}));
        return http.build();
    }
}
```

**`opaqueToken(opaque -> {})`** yêu cầu Spring Security dùng cấu hình opaque token với defaults từ bean/properties. Trong version phù hợp có thể dùng `Customizer.withDefaults()`. HTTP GET được kiểm `SCOPE_orders:read`; phương thức khác bị deny. Với API có browser cookies/session, CSRF cần threat model riêng; ví dụ không tự disable CSRF.

### Spring có tự trả 503 khi introspection timeout?

**Không thể khẳng định mọi phiên bản/cấu hình đều trả 503.** Exception từ HTTP introspection có thể được framework map qua authentication failure pipeline; nếu muốn có **503 Service Unavailable** phân biệt dependency failure với `invalid_token`, cần **exception taxonomy + handler** được test đúng stack. Không thay đổi mapping bằng cách catch mọi exception và trả principal thành công.

## 11. Entry point và AccessDeniedHandler trong Spring Security

Spring Security có các thành phần dành cho Bearer:

- `BearerTokenAuthenticationEntryPoint`: phát authentication challenge khi token không được chấp nhận, bao gồm Bearer `invalid_token` khi exception tương ứng.
- `BearerTokenAccessDeniedHandler`: xử lý access denied sau authentication, có thể phát `insufficient_scope` theo trạng thái authentication và framework policy.

### Cấu hình rõ các component

```java
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.server.resource.web.BearerTokenAuthenticationEntryPoint;
import org.springframework.security.oauth2.server.resource.web.access.BearerTokenAccessDeniedHandler;
import org.springframework.security.web.SecurityFilterChain;

@Bean
SecurityFilterChain apiWithBearerHandlers(HttpSecurity http)
        throws Exception {
    http
        .securityMatcher("/api/**")
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(opaque -> {})
            .authenticationEntryPoint(
                new BearerTokenAuthenticationEntryPoint())
            .accessDeniedHandler(
                new BearerTokenAccessDeniedHandler()));
    return http.build();
}
```

**Ví dụ này là một cấu hình độc lập thay thế filter chain ở mục 10**, không thêm hai `SecurityFilterChain` chồng lấn vào một ứng dụng mẫu. Mặc định Resource Server thường đã có Bearer handlers; cấu hình explicit giúp chỉ ra đúng extension points, không phải yêu cầu phải khai báo cả hai mỗi lần.

### Cần giữ exception đúng ngữ nghĩa

Khi AS trả `active:false`, introspector cần thông báo token invalid theo API Spring Security phù hợp. **Không tự tạo `AuthenticationException` bất kỳ rồi mong chắc chắn Bearer entry point phát `invalid_token`**; phải kiểm exception class/cause và contract của phiên bản đang dùng.

### Một sai lầm về `@ControllerAdvice`

Nhiều lỗi authentication phát sinh **trước Controller**, ở Servlet Filter chain. `@ControllerAdvice` thuần MVC **không chắc bắt được chúng**. Muốn tùy chỉnh body/status của Bearer authentication, hãy dùng **`AuthenticationEntryPoint`** hoặc failure handling tại Spring Security filter layer, đồng thời giữ `WWW-Authenticate` chuẩn.

## 12. Chính sách fail-closed khi không biết token đã hết hạn hay chưa

Một Resource Server có thể xử lý request:

```text
Client request with Bearer A
    |
    +-- AS returned active:true + trusted metadata
    |     -> check exp (when available), audience, scopes, tenant, owner
    |
    +-- AS returned active:false
    |     -> reject A; Bearer invalid_token
    |     -> do NOT claim certainly expired
    |
    +-- AS credentials invalid / HTTP 401
    |     -> AS dependency/RS configuration failure
    |     -> reject request; do NOT tell client "your token expired"
    |
    +-- AS timed out / 503 / TLS error
          -> no new trusted result
          -> reject unless permitted verified cache entry is still fresh
          -> dependency error, not proof of expired token
```

**Fail closed** nghĩa là không cấp quyền khi không có bằng chứng active còn hợp lệ. **Phân loại lỗi vận hành chính xác** là trách nhiệm khác: AS outage không nên được báo một cách sai lệch là token expired, vì sẽ khiến Client refresh hoặc login lặp lại vô ích.

### Phân biệt hai câu nói

- **“Resource Server chưa thể xác minh token”** — sự cố introspection/network, không phải kết luận token invalid.
- **“Authorization Server xác nhận token không active”** — một quyết định auth hợp lệ; RS từ chối credential.

Khi custom error mapping, không để exception khiến Spring Security **bỏ qua authorization**. Phải test rằng mọi protected Controller/service đều **không chạy** khi AS fail.

### AS HTTP 401 và Client HTTP 401 không cùng nghĩa

Nếu introspection caller `orders-rs` dùng secret sai, AS có thể trả:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="introspection"
```

Đó là lỗi **Resource Server xác thực với Authorization Server**, không phải Client access token đã expired. RS không được chuyển nguyên `WWW-Authenticate: Basic` từ AS sang Client hoặc tiết lộ RS client ID/secret.

## 13. Thời điểm hết hạn: `now >= exp` và clock skew

Giả sử AS trả introspection:

```json
{
  "active": true,
  "exp": 2000000600,
  "aud": ["api://orders"],
  "scope": "orders:read"
}
```

`exp` là Unix epoch seconds. Một chính sách phổ biến: token **không được chấp nhận tại thời điểm `now >= exp`**. Nhưng để tương tác chính xác, cần xét cách AS định nghĩa validity, time zone không liên quan epoch seconds, sự lệch đồng hồ giữa AS–RS, cache và độ trễ request.

### Tính thời gian bằng đúng loại đồng hồ

| Việc cần đo | Công cụ thời gian phù hợp |
|---|---|
| So `exp`/`nbf` với thời điểm hiện tại | **Wall clock đáng tin**, UTC/`Instant` (epoch). |
| Đo elapsed HTTP introspection timeout | **Monotonic clock**/deadline của HTTP client, ví dụ `System.nanoTime()` để đo duration. |
| Kiểm TTL cache local | Monotonic ticker/elapsed time + bounds theo `exp`. |
| Audit thời điểm từ chối | Clock chuẩn hóa của host, nhưng không dùng làm phép đo elapsed timeout. |

**Không coi timezone của user là một phần của `exp`**: epoch seconds là một mốc tuyệt đối. Lỗi DST/timezone thường xuất hiện khi cố parse timestamp thành local datetime rồi tính lại.

### Ví dụ boundary

```text
exp = 2000000600

now = 2000000599 -> token may be within exp window
now = 2000000600 -> token at expiration boundary
now = 2000000601 -> token past expiration

Other rules (revocation, nbf, audience) may still reject earlier.
```

**`now < exp` không tự chứng minh active**. Nếu AS trả inactive do revoke, mọi phép tính local về `exp` đều không được override AS. Với introspection metadata có `exp`, RS/cache vẫn cần bảo đảm **không dùng token rõ ràng đã quá hạn**.

### Clock-skew leeway có được phép không?

Một số hệ thống có **leeway có giới hạn** để bù chênh lệch đồng hồ, nhưng đó phải là **chính sách AS–RS rõ ràng**, không được tự cộng vài phút vào token khi thấy 401. Nếu hệ thống đòi revoke/expiry chính xác, nới leeway có thể vi phạm SLA. Kiểm clock drift/NTP và mốc boundary thay vì sửa lỗi bằng cách kéo dài quyền.

## 14. Introspection response `exp` có thể vắng mặt

RFC 7662 không bắt buộc field `exp`. Một AS có thể trả:

```json
{
  "active": true,
  "sub": "usr_demo_42",
  "aud": ["api://orders"],
  "scope": "orders:read"
}
```

**Điều này không nhất thiết vi phạm RFC 7662**, nhưng RS không thể từ response trên biết expiration timestamp để tự giới hạn cache bằng `exp`. Cần:

1. Tin AS `active:true` **cho request hiện tại** qua kênh đã xác thực.
2. Nếu lưu positive cache, có **cache-freshness contract rõ ràng** từ AS và local security policy; nếu không, **không cache** hoặc chỉ theo cơ chế được hợp đồng cho phép.
3. Không tự suy `exp = now + 1h` chỉ vì Client từng nhận `expires_in` ở thời điểm khác mà RS không xác minh được.
4. Không đồng nhất lifetime của refresh token và access token.
5. Nếu API bắt buộc nhận `exp` theo profile nội bộ, fail closed khi field thiếu/sai kiểu và sửa AS contract.

### Spring attributes có thể đã được chuẩn hóa kiểu

Adapter của Spring Security có thể chuyển `exp` từ epoch seconds thành `Instant` hoặc một kiểu biểu diễn metadata khác tùy version/implementation. Không hardcode:

```java
// ANTI-PATTERN: Giả định mọi introspector luôn trả Long.
Long exp = principal.getAttribute("exp");
```

Nên định nghĩa một **adapter/validator có type contract** và test với AS thực tế. Nếu bạn thêm custom AS introspector, kiểm `active` Boolean nghiêm ngặt, kiểm loại `exp`/`aud`/`scope` và không âm thầm bỏ các field sai schema.

## 15. Positive cache: token hết hạn không được “sống lại” do cache

Một RS có thể cache introspection response để giảm network latency, nhưng cached `active:true` chỉ là một **quyết định đã xác minh trong quá khứ**.

```text
T0: AS introspect(A) -> active=true, exp=T0+60s
T0+5: RS caches principal for at most 10s.
T0+10: Cache entry expires; next request re-introspects A.
T0+60: Token reaches expiration.
T0+61: RS must not accept A using any old active cache.
```

### Cách giới hạn TTL

```text
remaining_token_lifetime = max(0, exp - now - safety_margin)

positive_cache_ttl = min(
    locally_configured_ttl,
    AS_permitted_ttl,
    remaining_token_lifetime,
    revocation_freshness_budget
)

if AS_response_has_Cache_Control_no_store:
    do_not_cache()
```

Các giá trị `AS_permitted_ttl`/`revocation_freshness_budget` là **chính sách triển khai**, không phải JSON fields bắt buộc của RFC 7662. Nếu dùng positive cache mà response AS có `Cache-Control: no-store`, không nên lưu derived principal trái policy.

### Sai lầm: reset TTL trên mỗi hit

```text
expireAfterAccess(30 minutes) on active token metadata

Request every minute -> cache never expires
Even after token exp -> stale principal may be accepted
```

Với authentication cache, **không dùng sliding expiration để kéo dài thời gian tin kết quả vượt absolute validity deadline**. Cache có thể có lifecycle khác tùy implementation, nhưng phải tính `min(cache TTL, exp, revoke SLA)` cho từng entry.

### Cache hit vẫn phải kiểm authorization

```text
valid positive cache hit
  -> check freshness and exp
  -> validate trusted issuer/AS and audience
  -> enforce scopes
  -> verify tenant and object ownership
  -> validate DPoP/mTLS proof if token sender-constrained
  -> perform protected operation
```

Cache đã xác minh token active không đồng nghĩa **mọi quyền trên đối tượng vẫn còn**. Object ownership và role có thể đổi trước khi entry hết hạn.

## 16. Negative cache `active:false` không được gây lỗi “expired” giả

Một AS có thể trả inactive do expired, revoked, token chưa active, quyền RS không đủ hoặc issuance replication lag. Nếu RS lưu negative marker quá lâu:

```text
T0: AS primary issues token A.
T0+10ms: Client uses A.
T0+20ms: AS replica has not seen issuance -> active=false.
T0+25ms: RS negatively caches A for 5 minutes.
T0+100ms: AS replica catches up -> active=true.
T0+1min: Client is still denied because stale negative cache.
```

**Một latency replication nhỏ có thể biến thành hàng phút 401 sai** nếu negative cache bị đặt TTL vô căn cứ.

### Chỉ cache thật sự inactive khi AS cho phép

- Chỉ phân loại **HTTP 200 + strict Boolean `active:false`** là candidate.
- Không cache **AS timeout, HTTP 401 do RS credential, 429, 5xx hoặc malformed JSON** thành inactive.
- Tôn trọng `Cache-Control: no-store` và policy AS.
- TTL âm thường rất ngắn/zero; chỉ cache nếu AS–RS freshness contract rõ.
- Cache key có **issuer/AS, RS caller, audience, tenant/policy namespace** khi các giá trị ảnh hưởng kết luận.
- Không dùng raw token làm cache key/log dễ đọc; cân nhắc **HMAC keyed lookup** và quota/maximumSize.

**`active:false` không có nghĩa “được phép gửi lời nhắn expired chắc chắn đến Client”.** Client có thể nhận chuẩn `invalid_token` mà RS không cần biết chính xác nguyên nhân.

## 17. Token revoke trước hạn và token expired: giống lỗi API, khác vận hành

AS có thể revoke token A tại thời điểm `T0+10`, dù `exp=T0+600`.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant AS as Authorization Server
    C->>RS: Bearer A at T0+5
    RS->>AS: introspect(A)
    AS-->>RS: active=true
    AS->>AS: Revoke A at T0+10
    C->>RS: Bearer A at T0+12
    RS->>AS: introspect(A), if no permitted fresh cache
    AS-->>RS: active=false
    RS-->>C: 401 Bearer invalid_token
```

**Từ góc nhìn API**, revoked và expired đều có thể được báo bằng `invalid_token`. **Từ góc nhìn vận hành**:

- Expiration dự kiến theo token lifetime.
- Revocation có thể là phản ứng trước logout, credential leak, user disabled, tenant suspension.
- Một loạt token revoked đột ngột có thể là sự cố an ninh, không phải Client refresh bình thường.
- Positive cache có thể kéo dài thời gian token revoked còn được một RS chấp nhận tới TTL; đó là **revocation consistency/freshness window**.

### Không dùng token revocation endpoint làm probe expired

**RFC 7009** nói về thu hồi token, không phải endpoint kiểm hạn cho RS. Revocation endpoint có thể trả **success kể cả token đã invalid/unknown** nhằm tránh tiết lộ trạng thái; không dùng nó để phân biệt expired/revoked trong API runtime.

### Khi nào cần thu hồi refresh token?

Nếu token bị đánh cắp, rotate/revoke grant hoặc refresh token theo chính sách AS để ngăn tiếp tục xin access tokens. Nhưng RS thấy access token expired **không có quyền tự revoke toàn bộ phiên** hay yêu cầu logout nếu không có policy riêng.

## 18. OAuth Client xử lý 401 `invalid_token` thế nào?

Một Client được thiết kế đúng không nên retry cùng access token hết hạn vô hạn:

```text
GET protected API with access token A
    |
    +-- 200 success -> use response
    |
    +-- 401 with Bearer invalid_token
    |      |
    |      +-- Has refresh capability?
    |      |      +-- YES -> one controlled refresh attempt
    |      |      |         -> if successful, retry safe request once using B
    |      |      |         -> if invalid_grant, re-authorize as appropriate
    |      |      +-- NO  -> start proper OAuth authorization flow
    |      |
    |      +-- After retry still invalid -> stop, surface session state
    |
    +-- 403 insufficient_scope -> do not blindly refresh
    |
    +-- 503/504 AS dependency outage -> do not blindly refresh tokens
```

**Không phải mọi HTTP 401 từ bất kỳ website nào cũng là Bearer `invalid_token`.** Client cần xét API contract và `WWW-Authenticate` challenge của đúng origin/resource. Không parse `error_description` thành một máy trạng thái bằng câu chữ vì nó có thể thay đổi/ngôn ngữ khác.

### Retry request chỉ khi an toàn

Khi refresh được token B:

- **GET/idempotent operation** có thể retry có kiểm soát nếu request semantics cho phép.
- **POST thanh toán, đặt hàng, chuyển tiền** không được replay mù quáng chỉ vì nhận 401; có thể request đã qua một vài tầng hoặc timeout trước khi biết side effect.
- Với API hỗ trợ **Idempotency-Key**, có thể retry theo hợp đồng cùng key, kiểm duplicate handling và authorization.
- Nếu response ambiguous (timeout/network reset) không giả định request chắc chắn chưa chạy.

**Token refresh không giải quyết thiếu scope/owner/tenant**. Không tăng quyền chỉ vì access token được phát lại.

## 19. Pseudocode Client: refresh một lần và giới hạn retry

Ví dụ TypeScript **pseudocode ứng dụng Client đáng tin**, với `tokenStore` và `refreshAccessTokenSafely()` do hệ thống thực thi theo authorization grant/secret management:

```typescript
type ApiResult = {
  status: number;
  body: unknown;
  bearerInvalidToken: boolean; // Derived from a trusted challenge parser.
};

interface TokenStore {
  accessToken(): string;
  updateAccessToken(token: string): void;
}

declare const tokenStore: TokenStore;
declare function refreshAccessTokenSafely(): Promise<string>;
declare function callOrdersApi(accessToken: string): Promise<ApiResult>;

async function getOrdersWithOneRefresh(): Promise<ApiResult> {
  const first = await callOrdersApi(tokenStore.accessToken());
  if (first.status !== 401 || !first.bearerInvalidToken) {
    return first;
  }

  // A production client should share this promise across concurrent calls.
  const freshAccessToken = await refreshAccessTokenSafely();
  tokenStore.updateAccessToken(freshAccessToken);

  // GET is idempotent in the intended API contract; one retry only.
  return callOrdersApi(freshAccessToken);
}
```

**Không dùng đoạn code này làm bằng chứng có thể lưu refresh token trong `localStorage` an toàn**. Với browser apps, lựa chọn token handling phải theo OAuth Browser-Based Apps BCP và threat model; **Backend-for-Frontend (BFF)** giữ token phía server là một mô hình giảm exposure đáng xem xét.

### Không tự kiểm token opaque bằng cách decode

Client có thể nhận `expires_in` khi AS cấp token và dự đoán trước thời điểm cần refresh, nhưng không được base64-decode opaque token để lấy `exp`. Dự đoán **không thay** xử lý `401 invalid_token` vì token có thể bị revoke sớm.

### Parse Bearer challenge đúng

`WWW-Authenticate` có thể chứa **nhiều authentication schemes/challenges**, dấu phẩy trong quoted strings và escaped characters. Không tự dùng một regex `includes("invalid_token")` từ response bất kỳ làm bảo đảm bảo mật; dùng parser theo HTTP authentication grammar hoặc API client library đáng tin, đồng thời đối chiếu origin/status.

## 20. Refresh token endpoint: `invalid_grant` không đồng nghĩa access token `invalid_token`

Một Client có thể gọi:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <CONFIDENTIAL_CLIENT_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=rf_DEMO_REFRESH_TOKEN
```

Khi refresh grant hợp lệ:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "access_token": "opa_NEW_DEMO_TOKEN_B",
  "token_type": "Bearer",
  "expires_in": 600,
  "refresh_token": "rf_NEW_ROTATED_DEMO_TOKEN"
}
```

Khi refresh grant không hợp lệ:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{"error":"invalid_grant"}
```

**`invalid_grant`** là lỗi trong **OAuth token endpoint**: refresh token có thể expired, revoked, đã dùng (rotation/replay), sai Client binding hoặc grant invalid. Đây **không** phải Bearer challenge của Orders API.

### Refresh token rotation

Nếu AS bật **rotation**, một lần refresh có thể trả refresh token mới và làm token cũ không còn hợp lệ. Client phải **lưu rotation atomically**, tránh hai tab/threads cùng dùng refresh token cũ và bị AS coi là reuse/replay.

**Không dùng refresh token như access token** trong `Authorization: Bearer` tới Resource Server. Access token và refresh token có **audience/role/retention khác nhau**.

### Khi refresh token cũng expired

Client cần bắt đầu OAuth authorization flow phù hợp (ví dụ Authorization Code + PKCE), không tự đăng nhập lại bằng username/password hoặc gửi lại refresh token trong vòng lặp vô hạn. Cách xử lý UI/session phụ thuộc ứng dụng, nhưng RS **không tự quyết định** rằng 401 access token luôn yêu cầu user login.

## 21. Nhiều request 401 cùng lúc: refresh thundering herd

Một SPA có thể mở 20 HTTP calls cùng thời điểm token A vừa hết hạn. Nếu mỗi request nhận 401 rồi đều gọi refresh grant:

```text
20 API requests
  -> 20 x 401 invalid_token
  -> 20 refresh requests using the same refresh token R
  -> First rotation succeeds, 19 reuse attempts fail
  -> Client clears session or re-auth loops
```

### Single-flight refresh theo session

```typescript
let pendingRefresh: Promise<string> | null = null;

async function refreshOnce(): Promise<string> {
  if (pendingRefresh !== null) {
    return pendingRefresh;
  }

  pendingRefresh = refreshAccessTokenSafely();
  try {
    return await pendingRefresh;
  } finally {
    pendingRefresh = null;
  }
}
```

**Mẫu trên chỉ coalesce trong một JavaScript runtime**. Nhiều browser tabs/processes hoặc nhiều BFF nodes cần synchronization theo session/rotation state phù hợp; không dùng global promise cho mọi user. Đồng thời, mỗi API call phải kiểm **access token version** trước khi refresh: nếu một request khác đã nhận token B, có thể dùng B thay vì refresh thêm lần nữa.

### Giới hạn retry

- **Tối đa một refresh attempt mỗi invalid-token episode** theo client policy và token/session state.
- **Không retry vô hạn** khi AS trả `invalid_grant`, HTTP 429, 503 hoặc network timeout.
- **Không tự thêm permission** khi 403 insufficient_scope.
- Với non-idempotent writes, áp dụng idempotency/cancellation contract chặt chẽ.
- Không log hoặc hiển thị refresh token trong console/error telemetry.

## 22. Browser, BFF và bảo vệ refresh token

Nếu browser JavaScript trực tiếp nắm giữ access/refresh token, XSS hoặc extension độc hại có thể đọc credential tùy nơi lưu. Một **Backend-for-Frontend (BFF)** có thể giữ token và refresh secret ở server, cấp cho browser một session cookie với:

- `HttpOnly` để JS thông thường không đọc cookie.
- `Secure` khi truyền HTTPS.
- `SameSite` theo browser/navigation flows được thiết kế.
- CSRF protection cho state-changing requests nếu dùng cookie tự động gửi.
- Session rotation/fixation protection, TTL và logout/revoke policy.

### Flow BFF khi backend access token expired

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant F as Backend For Frontend
    participant AS as Authorization Server
    participant RS as Resource Server
    B->>F: GET /orders with secure session cookie
    F->>RS: Bearer access token A
    RS-->>F: 401 Bearer invalid_token
    F->>AS: Refresh grant with server-held credential
    AS-->>F: Access token B (+ rotated refresh token)
    F->>RS: Retry permitted GET with token B
    RS-->>F: 200 orders
    F-->>B: 200 orders
```

**Không bắt buộc mọi 401 phải đi qua refresh**: nếu lỗi do token bị revoke vì security incident hoặc refresh grant invalid, BFF phải dừng theo chính sách, xử lý session và không lặp.

### Query/path/fragment không phải nơi an toàn lưu token

Không trả token trong URL redirect, query, fragment hoặc error reporting để “khắc phục” lỗi expired. Browser history, Referer, analytics, logs và session recording có thể làm rò Bearer credential; dùng Authorization header qua TLS cho API calls và luồng OAuth chuẩn cho token issuance.

## 23. Gateway và proxy: giữ nguyên ngữ nghĩa authentication

Một request có thể đi qua nhiều tầng:

```text
Client -> Edge Gateway -> API Gateway -> Resource Server
                                             |
                                             v
                                        Introspection AS
```

Gateway cần phân biệt:

- **RS trả 401 Bearer invalid_token** vì token không active;
- **RS trả 403** vì authentication đã đạt nhưng authorization không đủ;
- **RS trả dependency error** khi AS không khả dụng;
- **Gateway tự trả 504** vì upstream vượt deadline;
- **Gateway đã xác thực token ở edge** và chuyển trusted identity assertion cho backend.

### Những thay đổi Gateway không nên làm

| Cấu hình lỗi | Hậu quả |
|---|---|
| Map mọi upstream 401 thành 403. | Client không biết credential invalid, không thể xử lý refresh phù hợp. |
| Map mọi upstream 403 thành 401. | Client refresh vô ích, có thể tự tạo request storm. |
| Map AS timeout thành 401 `invalid_token`. | Trộn outage với credential invalid, tạo refresh/login loop. |
| Strip `WWW-Authenticate` của RS mà không có hợp đồng thay thế. | Mất thông tin Bearer challenge để Client phân loại. |
| Forward `WWW-Authenticate: Basic` của AS introspection ra Client. | Tiết lộ tầng xác thực nội bộ, hiểu nhầm credential cần gửi. |
| Tự retry state-changing API sau 401/504. | Nguy cơ duplicate side effects nếu không có idempotency contract. |
| Cache 401 của user A và trả cho user B. | Sai cache isolation, rò dữ liệu lỗi. |

### Gateway xác thực token thay RS?

Nếu Gateway thực hiện introspection rồi forward identity:

```text
Gateway:
    verify active, audience, scope according to gateway policy
    -> signed/internal authenticated context
Backend:
    verify trusted gateway identity and assertions
    -> own tenant/object-level authorization
```

Backend **không được tin `X-Verified-User`/`X-Tenant` do Internet tự khai**. Gateway phải strip/overwrite incoming assertion headers, bảo vệ kênh Gateway→backend bằng mTLS/service identity hoặc signed assertions, và không để backend có đường bypass công khai.

**Audience `api://gateway` không tự cấp quyền ở mọi backend**. Trong hệ thống cần audience riêng, cân nhắc token exchange hoặc verified delegation profile, không bỏ kiểm audience.

## 24. HTTP caches và browser CORS đối với lỗi `401`

Một response 401 có thể đi qua CDN, proxy, browser và Client library. Cần tránh:

1. **Shared cache trả 401 của user/token này cho user/token khác**.
2. Body lỗi chứa thông tin nhạy cảm và bị cache hoặc analytics thu thập.
3. Cross-origin browser Client không thể đọc `WWW-Authenticate` vì thiếu CORS exposed headers.
4. Access token xuất hiện trong URL query để workaround browser header/CORS.

### Cache-Control cho phản hồi lỗi

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
Vary: Authorization
```

**`no-store`** là hướng an toàn cho API response liên quan credential, nhất là khi có body chứa context. `Vary: Authorization` không thay thế `no-store` nếu policy cấm cache. Không phụ thuộc vào “browser chắc không cache 401” như một bảo đảm.

### CORS khi JavaScript Client cần đọc challenge

Với **đúng origin được phép** và CORS policy phù hợp, server có thể expose:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: WWW-Authenticate
Vary: Origin
```

**Đây không phải header cần thêm vô điều kiện cho mọi API**. CORS không phải cơ chế authentication: vẫn cần verify token và scope. Với requests có credentials, cấu hình `Access-Control-Allow-Credentials`/origin phải tuân thủ browser rules; không dùng wildcard origin tùy tiện. Nếu frontend chạy cùng origin/BFF, có thể không cần expose header cross-origin.

### Không đưa mã lỗi vào query redirect có token

Sai:

```http
HTTP/1.1 302 Found
Location: https://app.example.test/login?access_token=opa_SECRET&reason=expired
```

Bearer token trong URL có nguy cơ rò qua logs/history/referrer. OAuth Client nên xử lý HTTP 401 trong application protocol, không tạo redirect chứa raw token.

## 25. Multi-tenant, issuer và audience: sai ngữ cảnh không phải hết hạn

Giả sử AS introspects:

```json
{
  "active": true,
  "iss": "https://auth.example.test/realms/acme",
  "tenant_id": "acme",
  "aud": ["api://orders"],
  "scope": "orders:read",
  "exp": 2000000600
}
```

Nếu Client gửi token Acme vào Payments API hoặc route Globex:

```text
Token is active != token is intended for every Resource Server.
Wrong issuer/audience/tenant -> reject according to resource policy.
Do not report "expired" merely because local validation rejected it.
```

### Những lỗi khác nhau cần tách

| Điều kiện | Ngữ nghĩa |
|---|---|
| Token expired/revoked/unknown ở AS. | Token không active, `invalid_token`. |
| Token active nhưng sai audience. | Credential không intended for RS này; không gọi là thiếu scope hay expired. |
| Token active, đúng audience, thiếu scope. | Authorization thất bại; `insufficient_scope`/403 thích hợp. |
| Token active, đủ scope nhưng sai tenant/owner. | Domain/object authorization thất bại; 403 hoặc 404 theo privacy policy. |
| Opaque token của issuer A bị gửi tới AS B. | Sai AS routing; không tự chuyển token sang nhiều AS để “tìm nơi active”. |

**Không giải mã opaque token để tìm `iss` như JWT.** Với multi-AS, lựa chọn endpoint introspection phải được quyết định từ **trusted resource/tenant registry** trước khi gửi raw token; sau đó kiểm issuer/tenant/audience metadata theo AS–RS contract.

### Cache lỗi sai ngữ cảnh

Một token `active:true` tại AS A nhưng sai audience ở RS B **không nên bị cache thành global `active:false`**. Nếu RS dùng chung negative cache theo raw token, nó có thể làm một token hợp lệ bị từ chối sai tại RS A.

## 26. DPoP và mTLS: proof invalid không phải token expired

Một access token opaque có thể là **Bearer** hoặc **sender-constrained**. Với DPoP theo RFC 9449, Client trình access token và proof JWT:

```http
GET /orders/42 HTTP/1.1
Host: orders.example.test
Authorization: DPoP opa_DPOP_DEMO_TOKEN
DPoP: <SIGNED_PROOF_JWT>
```

Một token đã quá hạn vẫn không được chấp nhận dù proof hợp lệ. Ngược lại, **proof thiếu/sai signature, `htm`/`htu`/`ath`, `jti`/nonce hoặc key binding** là lỗi sender proof, không chứng minh `exp` đã qua.

### Ma trận

| Token state | Sender proof | Hành vi RS |
|---|---|---|
| Token active, proof hợp lệ, đúng audience/scope. | Hợp lệ. | Có thể cho phép sau authorization. |
| Token expired, proof hợp lệ. | Hợp lệ. | **Deny** vì token không active. |
| Token active, proof sai. | Sai. | **Deny**, không tự quy thành expired. |
| AS timeout, proof hợp lệ. | Hợp lệ. | **Fail closed** nếu thiếu fresh cache được phép, proof không thay introspection. |

RFC 9449 còn định nghĩa các error codes/protocol handling liên quan DPoP như `invalid_dpop_proof` hoặc nonce challenge `use_dpop_nonce` theo endpoint/context. **Không ép mọi DPoP failure vào thông báo “expired”**; đánh giá profile và Spring integration cụ thể.

### mTLS certificate-bound access token

Với RFC 8705, RS kiểm certificate caller và đối chiếu thumbprint binding `cnf["x5t#S256"]` nếu token yêu cầu. Một certificate mismatch không phải dấu hiệu token expired. **Không dùng mTLS RS→AS introspection làm bằng chứng Client→RS đã sở hữu private key**; hai kênh xác thực khác nhau.

## 27. Telemetry: đo expired token mà không bịa nguyên nhân

Một monitoring dashboard thường muốn có “tỷ lệ token expired”. Với opaque token, **nếu RS chỉ thấy `active:false` thì không thể biết bao nhiêu phần trăm thực sự expired**. Chỉ nên dùng label `expired` khi có **bằng chứng đáng tin từ AS/contract hoặc timestamp đã xác minh**.

### Các metric gợi ý

| Metric | Labels hữu hạn gợi ý | Ý nghĩa |
|---|---|---|
| `resource_authentication_outcome_total` | `accepted, invalid_token, missing_token, dependency_error` | Authentication outcome tại RS. |
| `resource_authorization_outcome_total` | `allowed, insufficient_scope, tenant_denied, owner_denied` | Authorization sau authentication. |
| `introspection_outcome_total` | `active, inactive, timeout, as_http_error, protocol_error` | Kết quả gọi AS. |
| `introspection_duration_seconds` | `as_cluster, result` | Phân vị thời gian remote call. |
| `introspection_cache_hit_total` | `positive, negative` | Mức sử dụng cache. |
| `client_refresh_outcome_total` | `success, invalid_grant, throttled, dependency_error` | Kết quả refresh tại Client/BFF. |
| `auth_invalid_token_evidence_total` | `verified_expired, revoked_if_proven, unspecified_inactive` | Chỉ phân loại sâu khi AS thực sự có dữ liệu. |

**Tên metric là thiết kế minh họa**, không phải metric Spring Security mặc định. Không gắn raw token, `sub`, email, IP đầy đủ, tenant IDs với cardinality không kiểm soát hoặc request IDs làm metric labels.

### Một mẫu audit event đã redacted

```json
{
  "event": "resource_authentication_failed",
  "service": "orders-api",
  "reason": "as_inactive_unspecified",
  "http_status": 401,
  "bearer_error": "invalid_token",
  "as_cluster": "auth-primary",
  "request_id": "req-demo-4a7"
}
```

**`reason="as_inactive_unspecified"`** trung thực hơn `reason="expired"` khi AS chỉ trả `active:false`. Một user gặp 401 có thể không biết nội bộ RS phân loại reason thế nào; không cần đưa audit reason chi tiết vào Client response.

### Theo dõi dấu hiệu sự cố

- 401 `invalid_token` tăng trong khi AS issuance/refresh thành công bình thường: có thể liên quan clock/cache/token routing.
- AS 5xx/timeout tăng cùng user “đăng nhập lại liên tục”: có thể đã map outage sai thành 401 expired.
- Refresh `invalid_grant` tăng bất thường: có thể do refresh token rotation race hoặc grant revoke.
- Token `exp` trên RS sai lệch với AS: kiểm type mapping, NTP và cache policy.
- 403 bị map sang 401 sau Gateway deployment: Client có thể refresh storm.

### Không log toàn bộ `WWW-Authenticate` nếu đã nhúng input tùy ý

Log error type/route/trace ID là đủ; nếu ghi header challenge, cần sanitize và bảo đảm không có token/user data. Cũng không log POST form body `token=...` tới introspection AS.

## 28. Chiến lược kiểm thử error semantics theo từng tầng

Để chứng minh ứng dụng xử lý token expired đúng, không chỉ viết một unit test so `now >= exp`. Cần kiểm:

| Tầng | Điều test | Điều chưa được chứng minh |
|---|---|---|
| **Unit time policy** | `exp` boundary, clock skew/leeway, TTL. | AS thật trả gì khi token expired. |
| **Unit Bearer error classification** | Map inactive/insufficient scope/dependency đúng. | HTTP filter thực sự gửi `WWW-Authenticate`. |
| **HTTP AS adapter test** | `active:true/false`, malformed JSON, AS 401/503/timeout. | Protected Controller đã không chạy. |
| **Spring Security integration** | Bearer filter/provider/entry point, 401/403 và headers. | Gateway/CDN giữ nguyên response. |
| **Client/BFF integration** | Refresh một lần, rotation, invalid_grant, retry safe operations. | AS revocation propagation ở nhiều regions. |
| **Gateway/E2E/chaos** | CORS, forwarding headers, timeout 504, cache leakage. | Mọi type mapping/expiry policy khi thiếu fake clock. |

### Bộ assertions quan trọng

1. **`active:false` → không có `Authentication` thành công**, protected method không chạy.
2. **401 `invalid_token`** với challenge đúng cho token đã bị AS từ chối, không nhầm 403.
3. **Scope thiếu → 403**, không tự refresh.
4. **AS HTTP 401/timeout/503 → không tạo principal** và không cache thành expired.
5. **Cache positive không vượt `exp`**, không kéo dài trên mỗi hit.
6. **Client refresh token rotation không chạy song song** dùng refresh token cũ.
7. **Không có side effects** nghiệp vụ khi authentication fail, kể cả payment/refund POST.
8. **Không lộ raw access/refresh token hoặc RS secret** trong header, body, logs và trace.

## 29. Integration test Spring Security: AS trả `active:false` thì RS trả `401`

Để kiểm ngữ nghĩa thực tế, dùng **WireMock** làm fake introspection AS. Ví dụ có:

- Spring Boot starter Resource Server và Spring Security Test.
- WireMock trong test dependencies.
- `SecurityFilterChain` bảo vệ `GET /orders/**` như mục 10, hoặc một chain tương đương trong test application.
- AS URI/credential được override bằng Spring `@DynamicPropertySource`.

### JUnit + MockMvc + WireMock

```java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class ExpiredOpaqueTokenHttpTest {

    private static final WireMockServer AS =
            new WireMockServer(options().dynamicPort());

    static {
        AS.start();
    }

    @DynamicPropertySource
    static void introspectionConfiguration(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.introspection-uri",
            () -> AS.baseUrl() + "/introspect");
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-id",
            () -> "orders-rs-test");
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-secret",
            () -> "test-secret-not-production");
    }

    @BeforeEach
    void resetAs() {
        AS.resetAll();
    }

    @AfterAll
    static void stopAs() {
        AS.stop();
    }

    @Autowired
    MockMvc mvc;

    @Test
    void inactiveTokenProducesBearerInvalidTokenChallenge() throws Exception {
        AS.stubFor(post(urlEqualTo("/introspect"))
            .willReturn(okJson("{\"active\":false}")));

        mvc.perform(get("/orders/00000000-0000-0000-0000-000000000042")
                .header("Authorization", "Bearer opa_FAKE_EXPIRED"))
            .andExpect(status().isUnauthorized())
            .andExpect(header().string("WWW-Authenticate",
                    containsString("error=\"invalid_token\"")));

        AS.verify(1, postRequestedFor(urlEqualTo("/introspect")));
    }
}
```

**Ý nghĩa và giới hạn:** test chứng minh **AS nói token inactive** dẫn đến Bearer invalid-token challenge. Nó **không chứng minh token thực sự expired**, vì stub chỉ trả `active:false`; tên test minh họa case API ứng xử khi access token bị từ chối. Dùng endpoint HTTP localhost chỉ cho test, production dùng HTTPS/TLS. Khi ứng dụng tự tạo `OpaqueTokenIntrospector` bean, cần override **bean của ứng dụng** thay vì chỉ chỉnh properties nếu auto-config không được sử dụng. Nếu dự án có custom `AuthenticationEntryPoint`, assert body/challenge theo chính contract đó.

### Mở rộng test phân biệt 403 thiếu scope

Thay stub:

```java
AS.stubFor(post(urlEqualTo("/introspect"))
    .willReturn(okJson("""
        {
          "active": true,
          "scope": "profile:read",
          "sub": "usr_demo_42",
          "aud": ["api://orders"],
          "exp": 2000000600
        }
        """)));

mvc.perform(get("/orders/00000000-0000-0000-0000-000000000042")
        .header("Authorization", "Bearer opa_FAKE_ACTIVE_NO_SCOPE"))
   .andExpect(status().isForbidden());
```

Ở đây AS xác nhận token active, nhưng route yêu cầu `SCOPE_orders:read`. Test kỳ vọng **403**, không phải 401 expired. **Bổ sung** assert `WWW-Authenticate` theo đúng Spring Security version và access denied handler; không chỉ kiểm HTTP status.

**Lưu ý:** ví dụ `exp` là một timestamp giả có thể đã ở quá khứ/tương lai tùy ngày chạy test; dùng `exp` tương lai được tạo động hoặc bỏ field trong test chỉ tập trung scope để tránh phụ thuộc thời gian. **Không gắn kết quả 403 của test với cơ chế hết hạn**.

## 30. Unit test ranh giới `exp` bằng Clock cố định

Một test expiration boundary chỉ nên kiểm **hàm policy thời gian**, không giả làm nguồn active token của AS.

### Hàm kiểm hạn

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public final class AccessTokenExpiry {
    private AccessTokenExpiry() {}

    public static boolean isAtOrAfterExpiration(
            Instant expiresAt, Clock clock) {
        Objects.requireNonNull(expiresAt);
        Objects.requireNonNull(clock);
        return !Instant.now(clock).isBefore(expiresAt);
    }
}
```

### Test trước, đúng và sau mốc hết hạn

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class AccessTokenExpiryTest {

    private static final Instant EXP =
            Instant.parse("2030-01-01T00:10:00Z");

    @Test
    void tokenStillBeforeExpirationBoundary() {
        Clock clock = Clock.fixed(EXP.minusSeconds(1), ZoneOffset.UTC);
        assertFalse(AccessTokenExpiry.isAtOrAfterExpiration(EXP, clock));
    }

    @Test
    void tokenExpiresAtExactBoundary() {
        Clock clock = Clock.fixed(EXP, ZoneOffset.UTC);
        assertTrue(AccessTokenExpiry.isAtOrAfterExpiration(EXP, clock));
    }

    @Test
    void tokenIsExpiredAfterBoundary() {
        Clock clock = Clock.fixed(EXP.plusSeconds(1), ZoneOffset.UTC);
        assertTrue(AccessTokenExpiry.isAtOrAfterExpiration(EXP, clock));
    }
}
```

**Hàm trên thể hiện một policy không có leeway.** Nó **không thay thế AS introspection**: token có thể bị revoke trước `EXP`, và mỗi AS có thể định nghĩa clock-skew/validity policy riêng. Với positive cache, áp dụng deadline tuyệt đối trước khi reuse principal; không đọc `exp` theo kiểu `Long` cố định nếu adapter đưa `Instant`.

### Những test time/cache liên quan

- AS `active:false` dù `now < exp` → **deny**, không override bằng kiểm giờ local.
- Positive cache còn TTL nhưng `now >= exp` → **không cấp quyền**.
- Token `nbf` trong tương lai → không cấp quyền trước `nbf` theo AS/profile.
- Clock skew lớn giữa RS/AS → alert/giảm sai lệch, không kéo dài token tùy ý.
- Trường `exp` sai kiểu hoặc vắng mặt → xử lý theo AS–RS profile, không invent expiration.
- `Cache-Control: no-store` → không lưu metadata trái chính sách.
- Một token mới phát bị AS replica tạm `active:false` → không negative-cache quá lâu tạo false denial.

## 31. Test phía Client: một refresh, không lặp lại mãi

Các test Client/BFF bổ sung quan trọng:

| Tình huống | Client behavior mong đợi |
|---|---|
| GET nhận 200. | Không refresh. |
| GET nhận 401 Bearer `invalid_token`, refresh thành công. | Retry **một lần** với access token mới. |
| Retry token mới vẫn nhận 401. | Dừng retry, báo trạng thái auth cho ứng dụng. |
| GET nhận 403 `insufficient_scope`. | Không refresh tự động để “xin lại cùng quyền”. |
| GET nhận 503/504 do dependency. | Không coi là expired, xử lý backoff theo retry budget. |
| 20 GET cùng nhận 401 trong một phiên. | Một refresh-inflight per session, không 20 refresh grant calls. |
| Refresh grant trả `invalid_grant`. | Dừng refresh loop, chuyển sang authorization flow thích hợp. |
| AS bật refresh token rotation. | Lưu refresh token mới atomically; không reuse token cũ song song. |
| POST có side effects, auth failure/timeout. | Không replay vô điều kiện; cần idempotency contract. |
| Response không có/challenge sai Bearer. | Không tự suy là expired từ status 401 của một resource khác. |

### Pseudocode test state transitions

```text
Initial:
    accessToken = A
    refreshToken = R1
    state = AUTHORIZED

Event:
    API returns 401 Bearer invalid_token
    refresh(R1) -> returns accessToken B, refreshToken R2

Assertions:
    refresh called exactly once
    tokenStore.accessToken == B
    tokenStore.refreshToken == R2
    API GET retry uses B, not A
    retry count <= 1
    no raw R1/R2 appears in logs
```

**Không chạy test có refresh token production.** Các values là mock credentials; test end-to-end thực tế phải có AS test tenant và authorization policies riêng.

## 32. Ma trận kiểm thử ngữ nghĩa lỗi access token quá hạn

| ID | Điều kiện | Kỳ vọng |
|---|---|---|
| **E01** | Không có Bearer token ở protected route. | 401 Bearer challenge; không tự báo expired. |
| **E02** | Bearer token đã quá `exp` và AS trả inactive. | 401 `invalid_token`. |
| **E03** | AS trả `active:false` do revoke. | 401 `invalid_token`, không gán chắc chắn expired. |
| **E04** | AS trả `active:false` cho unknown token. | 401 `invalid_token`, không tiết lộ token có tồn tại. |
| **E05** | AS trả `active:false` do RS không được quyền biết token. | Deny, không kết luận revoke/expired. |
| **E06** | AS HTTP 200, `active:true`, đúng aud/scope/owner. | Request có thể thành công. |
| **E07** | AS HTTP 200, `active:true`, thiếu scope. | 403 `insufficient_scope` khi phù hợp. |
| **E08** | Token active nhưng sai audience. | Deny; không báo “scope thiếu” hoặc “expired” sai. |
| **E09** | Token active nhưng sai tenant/owner. | 403/404 theo policy, không cấp dữ liệu. |
| **E10** | Header Bearer malformed. | `invalid_request` hoặc parser failure phù hợp; không giả expired. |
| **E11** | Nhiều phương thức truyền token cùng request. | Không chấp nhận cách dùng trái RFC 6750. |
| **E12** | `WWW-Authenticate` thiếu ở 401 Bearer. | Test phát hiện contract violation. |
| **E13** | `error_description` chứa raw token. | Privacy test fail. |
| **E14** | AS `active:false` nhưng RS coi HTTP 200 là token active. | Test bắt fail-open. |
| **E15** | AS trả `"active":"false"` dạng string. | Protocol error, không authentication. |
| **E16** | AS response không có `active`. | Protocol error, không authentication. |
| **E17** | AS HTTP 401 vì RS client secret sai. | Fail closed, dependency/config error, không gọi user token expired. |
| **E18** | AS HTTP 429. | Fail closed theo policy; không negative-cache inactive. |
| **E19** | AS HTTP 503. | Fail closed; không tự phát `invalid_token` vì outage. |
| **E20** | AS DNS/TLS/connect/read timeout. | Không tạo principal; mapping lỗi dependency đúng. |
| **E21** | Gateway 504 trước khi RS hoàn thành. | Không suy token expired từ 504. |
| **E22** | HTTP GET token expires 1s sau issuance. | Test boundary có clock kiểm soát. |
| **E23** | `now = exp - 1s`; active vẫn còn. | Không false-expire chỉ do so sai dấu. |
| **E24** | `now = exp`. | Theo policy không leeway, token ở expiration boundary. |
| **E25** | `now = exp + 1s`. | Deny theo known expiration. |
| **E26** | `exp` missing trong introspection response. | Không invent TTL/expiry; follow AS contract. |
| **E27** | Spring trả `exp` dạng `Instant`, code cast `Long`. | Test bắt type mapping sai. |
| **E28** | Positive cache entry còn nhưng `now >= exp`. | Deny, cache không resurrect expired token. |
| **E29** | Positive cache `expireAfterAccess` kéo dài vô hạn. | Test bắt cache freshness violation. |
| **E30** | AS response `Cache-Control: no-store`. | Không cache response/derived principal trái policy. |
| **E31** | AS inactive bị negative-cache 10 phút, sau đó AS active. | Phát hiện false denial và TTL sai. |
| **E32** | AS timeout bị cache `active:false`. | Test fail; không cache dependency error. |
| **E33** | Revoked token và positive cache chưa invalidated. | Đo revoke→deny theo SLA. |
| **E34** | Client nhận 401 và refresh thành công. | Retry safe operation một lần với token mới. |
| **E35** | Client retry vẫn 401. | Dừng, không infinite refresh loop. |
| **E36** | Client nhận 403 insufficient_scope. | Không tự refresh cho cùng scope. |
| **E37** | Client nhận 503 AS outage. | Không tự refresh và gây thundering herd. |
| **E38** | Refresh grant trả `invalid_grant`. | Dừng refresh, re-authorize theo policy. |
| **E39** | 20 concurrent 401 cùng session. | Single-flight refresh, tránh rotation race. |
| **E40** | Refresh token rotation mất update atomic. | Test bắt reuse/race lỗi. |
| **E41** | POST payment bị retry sau timeout không idempotency. | Test phát hiện duplicate side effects. |
| **E42** | CORS không expose `WWW-Authenticate` khi cần. | Client không parse challenge; config đúng origin. |
| **E43** | Gateway đổi upstream 403 thành 401. | Test phát hiện sai error semantics. |
| **E44** | Gateway strip Bearer challenge. | Test phát hiện mất protocol information. |
| **E45** | Access token expired nhưng DPoP proof hợp lệ. | Deny vì token inactive. |
| **E46** | Token active nhưng DPoP proof sai/missing. | Deny theo sender proof; không gán expired. |
| **E47** | mTLS-bound token có cert thumbprint sai. | Deny; không biến thành expired reason. |
| **E48** | Metrics gắn mọi `active:false` là expired. | Test/observability review phát hiện thống kê sai. |
| **E49** | AS client secret xuất hiện trong exception response. | Security test phát hiện leak. |
| **E50** | Token nằm trong URL redirect/query/log khi 401. | Privacy/log test phát hiện leak. |
| **E51** | Tenant A token bị gửi nhầm AS của tenant B. | Test phát hiện wrong egress, không token fishing. |
| **E52** | 403 object-denial xảy ra sau DB update. | Test phát hiện side effect trước authorization. |

### Những test cần chạy trước mọi release

Ưu tiên **E02–E05, E07, E14–E21, E24–E25, E28, E30, E32–E40, E43–E47 và E49–E52**. Chúng bắt được bốn nhóm sự cố nguy hiểm: **fail-open**, **sai ngữ nghĩa HTTP/OAuth**, **refresh/retry storm** và **lộ credential hoặc tác động nghiệp vụ trái quyền**.

**Ma trận test mô tả yêu cầu; chưa chạy tests trong STEP viết tài liệu.** Khi triển khai, điều chỉnh assertion/handler theo Spring Security version, AS contract và Gateway thực tế.

## 33. Runbook: lượng `401 invalid_token` tăng bất thường

Một đợt tăng mạnh 401 có thể do token lifetime thật sự ngắn, nhưng cũng có thể do AS outage bị map sai, cache stale, clock skew, secret rotation hoặc deployment mới.

### Bước 1: Xác định chính xác lớp lỗi

```text
API response = 401 Bearer invalid_token?
    |
    +-- No header / malformed Bearer?
    +-- AS returned active:false?
    +-- AS introspection unavailable and incorrectly mapped?
    +-- Positive cache expired while AS policy changed?
    +-- Wrong audience/issuer/tenant?
    +-- Client refresh rotation race?
    +-- Gateway rewritten status/challenge?
```

**Không khẳng định “tất cả người dùng bị logout”** chỉ từ số lượng `invalid_token`. Kiểm audit/AS outcomes để xác định.

### Bước 2: Đối chiếu thời gian và AS state

- Token lifetime/`expires_in` có vừa thay đổi không?
- AS introspection trả `active:false` hay HTTP 401/5xx/timeout?
- NTP và clock skew giữa AS, RS, gateway và cache nodes?
- `exp` được adapter parse thành `Instant`/seconds đúng chưa?
- Positive cache TTL có vượt `exp`, hay negative cache stale quá lâu?
- Có token revocation/grant/client suspension bất thường?
- Có issuance replication lag giữa AS primary/replicas?

### Bước 3: Kiểm Client/BFF behavior

- Client có đang refresh nhiều lần song song không?
- Refresh token rotation có bị reuse do multi-tabs/multi-BFF nodes?
- Có 403 bị gateway chuyển thành 401 khiến Client refresh vô ích?
- Có 503/504 bị ghi thành `invalid_token` trong frontend analytics?
- Có POST nghiệp vụ bị retry không idempotency?
- Có token/secret xuất hiện trong console, URL, APM hoặc debug logs?

### Bước 4: Khắc phục không hạ chuẩn bảo mật

1. Nếu **token hết hạn thật**, để Client xin token mới theo flow được phép; không kéo dài `exp` local.
2. Nếu **AS outage**, sửa dependency/timeout/circuit/resilience; **không bỏ introspection** hoặc trả principal giả.
3. Nếu **negative cache stale**, giảm/tắt cache theo policy và introspect lại; không nhận token chưa được xác minh.
4. Nếu **clock skew**, đồng bộ clocks và test boundary thay vì cộng leeway tùy tiện.
5. Nếu **refresh storm**, dùng single-flight per session, rate limit và refresh rotation state chuẩn.
6. Nếu **Gateway làm mất challenge**, sửa mapping/forwarding, không thay `invalid_token` bằng một thông điệp tùy ý không có protocol.
7. Nếu **token bị revoke do security incident**, thực hiện incident response và revoke/rotate credentials cần thiết, không “cứu” token bằng cách accept stale positive cache.

### Bước 5: Xác minh hồi phục

- Token thật sự expired → 401 Bearer `invalid_token`.
- Token active đúng audience/scope/owner → request thành công.
- Token active thiếu scope → 403, không refresh storm.
- AS timeout → fail closed và có tín hiệu dependency phù hợp.
- Refresh grant invalid → Client dừng retry, re-authorization theo policy.
- Không còn raw bearer/refresh tokens trong logs, headers không cần thiết hoặc redirects.
- Revocation SLA và cache freshness trở lại ngưỡng đã cam kết.

## 34. Anti-pattern khi xử lý access token hết hạn

| Sai lầm | Hậu quả | Cách thay thế |
|---|---|---|
| AS trả `active:false` → gán nguyên nhân chắc chắn expired. | Sai kết luận revoke/unknown/permission. | Dùng Bearer `invalid_token`, giữ reason nội bộ `inactive_unspecified`. |
| AS HTTP 200 → cho token qua không xét `active`. | **Fail open**. | Kiểm `active` Boolean nghiêm ngặt. |
| AS HTTP 401 do RS secret sai → báo user token expired. | Che lỗi vận hành, refresh loop. | Phân biệt AS caller auth và Client token. |
| Dùng 403 cho token hết hạn. | Client không xử lý challenge đúng. | 401 Bearer `invalid_token` khi credential invalid. |
| Dùng 401 cho mọi thiếu scope/object permission. | Làm Client refresh vô ích, che authorization policy. | 403/404 phù hợp; `insufficient_scope` khi áp dụng. |
| AS outage → cho request protected qua. | Bypass authentication. | Fail closed, verified fresh cache chỉ khi policy cho phép. |
| AS outage → negative-cache token 10 phút. | Valid users bị 401 lâu sau AS hồi phục. | Không negative-cache network errors. |
| Dùng `exp` từ decoded opaque string. | Dữ liệu không đáng tin, lỗi format. | Introspection/AS provenance contract. |
| `now < exp` → tự coi token active. | Revoked/disabled token được chấp nhận. | Introspection active + local policy. |
| Positive cache không bound `exp`/revoke SLA. | Stale auth tiếp tục sau expiry/revoke. | Absolute TTL, invalidation, no-store. |
| `expireAfterAccess` cho auth cache không giới hạn. | Token sống mãi nếu được gọi thường xuyên. | Không reset absolute validity deadline. |
| Nới leeway vài phút vì clocks lệch. | Mở rộng quyền ngoài token lifetime. | Kiểm NTP/AS–RS policy rõ. |
| Client refresh trên mọi 401/403/5xx. | Retry/refresh storm, sai hành vi OAuth. | Parse Bearer challenge và phân loại lỗi. |
| Refresh token stored trong browser URL/local debug. | Credential leak qua history/XSS/logs. | Storage threat model, BFF khi phù hợp. |
| Nhiều tab refresh dùng cùng rotating token. | `invalid_grant`/replay detection sai. | Single-flight/atomic refresh state. |
| POST payment tự replay sau 401 hoặc 504. | Double charge/duplicate order. | Idempotency key và business retry contract. |
| Gateway strip `WWW-Authenticate`. | Mất Bearer semantics, Client khó phân loại. | Preserve đúng challenge/contract. |
| Forward AS `WWW-Authenticate: Basic` cho Client. | Lộ tầng internal auth; yêu cầu credential sai. | Error handler phân lớp. |
| Error body chứa raw token hoặc `sub` của invalid token. | Credential/PII leak, token oracle. | Sanitized errors, no-store, audit tách biệt. |
| DPoP/mTLS proof lỗi bị gán expired. | Chẩn đoán sai, Client refresh vô ích. | Kiểm proof/binding riêng. |
| Token sai audience/tenant bị gán expired. | Bỏ qua dấu hiệu cross-resource attack. | Exact issuer/audience/tenant validation, audit. |
| Unit test `@WithMockUser` dùng làm bằng chứng introspection. | Không test AS HTTP và Bearer challenge. | WireMock/real filter integration tests. |
| Tùy biến lỗi chỉ qua `@ControllerAdvice`. | Authentication xảy ra trước MVC, body/header không như kỳ vọng. | Spring Security entry point/failure handler. |

## 35. Checklist triển khai và câu hỏi tự kiểm tra

### Checklist trước production

1. **Token invalid/expired** tại protected Bearer resource được từ chối, thường **401 + `WWW-Authenticate: Bearer error="invalid_token"`**.
2. **Token active thiếu scope** được xử lý bằng authorization error, thường **403 `insufficient_scope`**, không ép refresh.
3. **Introspection `active:false`** được hiểu là token không active, **không suy chắc nguyên nhân expired**.
4. **AS HTTP errors/timeout** được phân loại là dependency issues, **không** biến thành user token invalid hoặc principal success.
5. **HTTP `WWW-Authenticate` challenge** được tạo/escape đúng framework, có realm/error phù hợp và không lộ PII.
6. **`error_description` tùy chọn và sanitized**, không có token, AS secret, subject, issuer nội bộ hoặc stack trace.
7. **Expiration boundary** tính đúng epoch seconds/Instant theo clock contract, kiểm `now = exp` và clock drift.
8. **Positive cache** không vượt `exp`/revocation freshness/`no-store`; không sliding TTL mở rộng credential validity.
9. **Negative cache** không lưu timeout/HTTP error hoặc sai scope/tenant như inactive, không kéo dài false denial do issuance lag.
10. **Client/BFF** phân loại Bearer 401, refresh đúng grant, stop-on-`invalid_grant` và không infinite retries.
11. **Refresh rotation** được cập nhật atomic, single-flight per session để giảm refresh storms.
12. **POST/retry** có idempotency/cancellation contract, không nhân side effects để “sửa” lỗi auth.
13. **Gateway/CDN** giữ đúng status/challenge, không cache credential-specific 401 sai người dùng.
14. **CORS** expose `WWW-Authenticate` khi browser cross-origin Client thực sự cần, với origin/credentials policy đúng.
15. **Issuer/audience/tenant** được kiểm independent; sai ngữ cảnh không gắn nhãn expired.
16. **DPoP/mTLS-bound token** vẫn phải kiểm sender possession từng request; proof failure không tự là expiry.
17. **Metrics** phân loại `inactive_unspecified` trừ khi có bằng chứng verified-expired, không ghi secrets/PII.
18. **Integration tests** chứng minh AS `active:false` → 401, thiếu scope → 403 và AS outage → fail closed.
19. **MockMvc opaque token fixture** được nhận diện là test authorization, không phải HTTP introspection test.
20. **Runbook** có bước kiểm AS, clock/cache, Gateway, Client refresh và revoke mà không nới security.

### Câu hỏi ôn tập

**1. Access token đã hết hạn nên trả 401 hay 403?**  
Với Bearer protected API, credential invalid/expired thường được từ chối bằng **401 `invalid_token`**. 403 phù hợp khi **đã xác thực** nhưng thiếu scope/quyền.

**2. AS trả HTTP 200 với `{"active":false}` có nghĩa token hợp lệ không?**  
Không. HTTP 200 chỉ cho thấy introspection request được xử lý; `active:false` nghĩa AS không công nhận token là active cho caller.

**3. `active:false` có chứng minh token expired không?**  
Không. Nó có thể do revoke, unknown, not-yet-valid hoặc introspection caller không được phép biết; dùng `invalid_token` mà không bịa nguyên nhân.

**4. AS HTTP 401 là bằng chứng user access token đã expired?**  
Không. AS có thể đang từ chối **credential của RS** ở introspection endpoint; cần phân loại dependency/configuration failure.

**5. AS outage nên trả Bearer `invalid_token` để Client refresh không?**  
Không nên tự chuyển một timeout thành credential invalid. RS phải fail closed nhưng nên giữ ngữ nghĩa lỗi hạ tầng theo API contract.

**6. Tại sao 403 insufficient_scope không nên kích hoạt refresh tự động?**  
Refresh thông thường không cấp thêm quyền ngoài grant/policy; Client có thể cần một authorization flow khác hoặc user không có quyền.

**7. `expires_in` khác `exp` thế nào?**  
`expires_in` là lifetime tính bằng giây tại token issuance response; `exp` là timestamp Unix epoch seconds khi AS introspection trả metadata đó. Opaque RS không tự đọc cả hai từ token string.

**8. Nếu cache giữ `active:true` sau `exp`, vì sao nguy hiểm?**  
RS có thể chấp nhận credential đã quá hạn; cache TTL phải bounded theo absolute expiration và revocation freshness policy.

**9. Vì sao 20 API requests nhận 401 cùng lúc không nên tạo 20 refresh requests?**  
Refresh-token rotation/replay policy có thể khiến các refresh chạy song song thất bại hoặc khóa grant; cần single-flight per session.

**10. Test `opaqueToken()` trong MockMvc có chứng minh `WWW-Authenticate` cho token expired không?**  
Không, helper đó tạo principal giả và thường bypass AS introspection. Cần HTTP fake AS + Spring Security filter integration test để chứng minh behavior thật.

**11. Token active nhưng sai audience có phải “token expired” không?**  
Không. Đây là token không intended for RS đó, phải từ chối theo resource policy và điều tra token routing, không gán sai expiry.

**12. Client nhận 401 khi POST thanh toán có thể tự replay ngay sau refresh?**  
Không nên replay vô điều kiện, vì phải xét idempotency và khả năng request đã thực hiện một phần ở upstream. Dùng contract nghiệp vụ an toàn.

**Ghi nhớ cốt lõi:** **Access token đã quá thời hạn là credential không còn được Resource Server chấp nhận.** Trong OAuth Bearer API, điều đó thường được thông báo bằng **`401 Unauthorized` và `WWW-Authenticate: Bearer error="invalid_token"`**; **403 `insufficient_scope`** dành cho authorization thiếu quyền. Với **opaque token**, `active:false` là kết luận không active, **không phải lời giải thích “chắc chắn hết hạn”**. RS phải **fail closed** khi không có bằng chứng hợp lệ; Client xử lý refresh có giới hạn và an toàn; AS outages, caching, clock skew, revocation, Gateway và sender binding phải được phân loại đúng để tránh **fail-open, refresh storms, stale authentication và rò credential**.

### Tài liệu tham khảo chính thức

- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111)
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457)
- [Spring Security — OAuth 2.0 Resource Server Opaque Tokens (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security API — OpaqueTokenIntrospector](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html)
- [Spring Security API — BearerTokenAuthenticationEntryPoint](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/BearerTokenAuthenticationEntryPoint.html)
- [Spring Security API — BearerTokenAccessDeniedHandler](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/access/BearerTokenAccessDeniedHandler.html)
- [Spring Security — MockMvc OAuth2 Test Support](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)



