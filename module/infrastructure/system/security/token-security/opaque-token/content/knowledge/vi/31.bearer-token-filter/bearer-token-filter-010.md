# Phân tích filter failure khi xác thực Bearer token trong Spring Security

## 1. Khi nào một request thất bại tại Bearer token filter?

Giả sử Client gọi một **Resource Server (RS)** bảo vệ Tasks API bằng **Spring Security** và sử dụng **opaque access token**:

```http
GET /api/tasks/42 HTTP/1.1
Host: tasks-api.example.com
Authorization: Bearer opq_DEMO_ACCESS_TOKEN
```

Từ góc nhìn người gọi, hệ thống có thể trả **401**, **403**, **400**, **503** hoặc một response lỗi khác. Tuy nhiên, những response đó không luôn phát sinh ở cùng một bước. Một request có thể thất bại vì:

- Không có Bearer token ở endpoint bắt buộc xác thực.
- Header `Authorization` không đúng định dạng hoặc có nhiều nguồn credential xung đột.
- `BearerTokenAuthenticationFilter` lấy được token nhưng **AuthenticationManager** không xác thực thành công.
- `OpaqueTokenIntrospector` hỏi Authorization Server (AS), nhận `{"active":false}`.
- AS không thể trả response tin cậy do lỗi mạng, TLS, HTTP 5xx hoặc credential introspection của RS sai.
- Token active nhưng **issuer, audience, loại token hoặc thời hạn** không đạt policy của RS.
- Token đã được xác thực nhưng thiếu `SCOPE_tasks:read` hoặc không có quyền với `task-42`.
- Request khớp **SecurityFilterChain sai**, ví dụ chạy vào chain form login thay vì opaque Resource Server.
- Hạ tầng reverse proxy bỏ header `Authorization` hoặc ghi đè cấu hình đường đi.

Vì vậy **“filter failure” không đồng nghĩa “token sai”**. Phải xác định bước thất bại, bằng chứng ở bước đó và hành động khắc phục phù hợp.

Bài học thuộc chương **Bearer token filter**, đề mục **Phân tích filter failure**, trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Phạm vi module là hiểu opaque access token trong OAuth 2.0, phân biệt với JWT, xác minh hiệu lực bằng introspection, quản lý scope, audience, thời hạn, thu hồi, caching và khả năng chịu lỗi để xây dựng xác thực token an toàn.

> **Quy tắc cốt lõi:** Không được sửa failure bằng cách tắt authentication hoặc bỏ authorization. Cần **phân loại đúng lỗi**, giữ **fail closed** và kiểm chứng rằng không có request thiếu bằng chứng hợp lệ được đi vào business API.

## 2. Mục tiêu học tập và phạm vi

Sau bài này, người học có thể:

1. Mô tả đường đi request qua `FilterChainProxy`, `SecurityFilterChain`, `BearerTokenAuthenticationFilter`, authentication provider và authorization layer.
2. Phân biệt **missing token**, **malformed token transport**, **invalid/inactive token**, **AS dependency failure**, **insufficient scope** và **object-level denial**.
3. Hiểu `DefaultBearerTokenResolver` lấy credential từ đâu và các tình huống parse failure.
4. Giải thích sự khác nhau giữa `AuthenticationEntryPoint` và `AccessDeniedHandler` cùng vai trò của `ExceptionTranslationFilter`.
5. Giải thích HTTP `400`, `401`, `403` và lựa chọn `503` có kiểm soát theo RFC 6750 và contract ứng dụng.
6. Phân tích `active=false` trong introspection mà không suy ra chắc chắn expired/revoked.
7. Không đánh đồng AS HTTP 401 khi RS introspection credential sai với HTTP 401 Resource Server trả cho OAuth Client.
8. Phân tích thiếu/sai `aud`, `iss`, `scope`, `exp`, sender proof, tenant và object permission.
9. Cấu hình Spring Boot 3.x / Spring Security 6.x cho opaque Resource Server và thực hiện chẩn đoán không lộ raw token.
10. Thiết kế timeouts, limited retry, cache, revocation SLO và telemetry.
11. Viết MockMvc tests, integration tests với AS giả lập và negative tests cho chain matching.
12. Vận hành runbook điều tra lỗi filter mà không biến sự cố thành bypass security.

**Phạm vi phiên bản:** Ví dụ Java dành cho **Spring Boot 3.x / Spring Security 6.x, Servlet/MVC**, Java 17+. API, overload và tên exception có thể thay đổi hoặc bị deprecated ở các phiên bản Spring Security mới. **Reactive WebFlux** sử dụng `SecurityWebFilterChain` và filter chain reactive khác, không copy nguyên `HttpSecurity`.

## 3. Mô hình tổng quan: filter failure xảy ra ở đâu?

```mermaid
flowchart TD
    REQ[HTTP request] --> PROXY[Servlet container / reverse proxy]
    PROXY --> DFP[DelegatingFilterProxy]
    DFP --> FCP[FilterChainProxy]
    FCP --> CHAIN{Chọn SecurityFilterChain đầu tiên match}
    CHAIN -->|Không match chain nào| GAP[Nguy cơ endpoint không được Spring Security bảo vệ]
    CHAIN -->|API chain| BF[BearerTokenAuthenticationFilter]
    BF --> RESOLVE{Resolve Bearer token}
    RESOLVE -->|Lỗi cú pháp / nguồn xung đột| MAL[Authentication failure / invalid_request]
    RESOLVE -->|Không có token| AUTHZ[AuthorizationFilter]
    RESOLVE -->|Có token| MGR[AuthenticationManager]
    MGR --> PROVIDER[OpaqueTokenAuthenticationProvider]
    PROVIDER --> INT[OpaqueTokenIntrospector]
    INT --> AS[Authorization Server]
    AS -->|active=false| INACTIVE[Invalid token authentication failure]
    AS -->|Timeout / TLS / 5xx| DEP[Verification unavailable]
    AS -->|active=true| PRINC[Authenticated principal + authorities]
    PRINC --> AUTHZ
    AUTHZ -->|Missing authentication| E401[AuthenticationEntryPoint / 401]
    AUTHZ -->|Authenticated nhưng thiếu quyền| E403[AccessDeniedHandler / 403]
    AUTHZ -->|Rule đạt| API[Controller / business authorization]
    API -->|Sai tenant/object| BOLA[403 hoặc safe 404]
    API -->|Được phép| OK[Response nghiệp vụ]
```

Sơ đồ là **luồng logic** để phân loại. Thứ tự đầy đủ của mọi Spring filters, exception mapping và security context processing phụ thuộc framework version, chain và cấu hình ứng dụng.

### 3.1. Authentication và authorization không giống nhau

- **Authentication:** chứng minh credential/token được tin cậy theo contract.
- **HTTP authorization:** xác định request/method/path cần authority nào.
- **Business authorization:** xác định principal được đọc/sửa/xóa object nào trong tenant nào.

Một token được xác thực thành công vẫn có thể bị **403** vì không có quyền thao tác. Đó **không phải Bearer parsing failure**.

### 3.2. Quy ước khi ghi nhận lỗi

Trong bài, dùng các nhóm outcome:

```text
NO_TOKEN
MALFORMED_BEARER_REQUEST
INACTIVE_TOKEN
INTROSPECTION_CALLER_AUTH_FAILURE
INTROSPECTION_TRANSPORT_FAILURE
INTROSPECTION_PROTOCOL_FAILURE
WRONG_AUDIENCE_OR_ISSUER
INSUFFICIENT_SCOPE
OBJECT_AUTHORIZATION_DENIED
CHAIN_SELECTION_OR_CONFIGURATION_ERROR
```

Đây là **mã nội bộ gợi ý**, không phải danh sách error codes chuẩn Spring Security hoặc OAuth.

## 4. Đầu tiên: Resource Server đang làm gì với Bearer token?

Ba vai trò OAuth 2.0:

| Vai trò | Nhiệm vụ |
|---|---|
| **OAuth Client** | Nhận access token từ AS theo grant và trình token khi gọi API. |
| **Authorization Server** | Phát token, quản lý trạng thái, scope/audience/grant, introspection và revoke. |
| **Resource Server** | Nhận Bearer token, xác minh token rồi áp authorization trên dữ liệu/API của mình. |

Một **opaque access token** thông thường không chứa claims cho RS tự đọc. Spring Security RS dùng `OpaqueTokenIntrospector` để hỏi AS hoặc một nguồn có thẩm quyền theo contract:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <resource-server-client-credential>
Content-Type: application/x-www-form-urlencoded

token=opq_DEMO_ACCESS_TOKEN&token_type_hint=access_token
```

Nếu response thành công:

```json
{
  "active": true,
  "sub": "user-42",
  "client_id": "tasks-web",
  "aud": "https://tasks-api.example.com",
  "scope": "tasks:read",
  "exp": 1893456000,
  "token_type": "Bearer"
}
```

AS có thể trả metadata ít hơn/tùy chọn theo RFC 7662. **RS phải có contract** bảo đảm những bằng chứng cần thiết cho trust, audience, token type, expiry và authorization; thiếu bằng chứng bắt buộc thì không cho qua.

## 5. Bốn lớp lỗi cần tách khi điều tra

| Lớp | Điểm phát sinh | Dấu hiệu | Hướng tìm lỗi |
|---|---|---|---|
| **Transport/resolution** | Proxy và `BearerTokenResolver`. | Không thấy token; header malformed; `invalid_request`. | Kiểm request/header/cấu hình proxy mà không log credential. |
| **Token authentication** | `AuthenticationManager` và introspector. | `active=false`, token invalid, sai type/trust. | So sánh AS status/verified metadata/Client flow. |
| **Dependency/protocol** | RS gọi AS qua HTTPS. | AS 401/403 caller, 5xx, timeout, TLS, JSON invalid. | Kiểm RS credential, endpoint, network, AS health. |
| **Authorization** | `AuthorizationFilter`/method/business policy. | Token authenticated nhưng 403/safe 404. | Kiểm authorities, scope, audience, tenant/object. |

**Đừng suy lớp lỗi chỉ từ HTTP status Client nhìn thấy** vì custom error handlers, gateway và default chain có thể thay đổi response.

## 6. `SecurityFilterChain` và điểm chọn sai chain

`FilterChainProxy` chọn **SecurityFilterChain đầu tiên phù hợp request**. Nếu nhiều chain overlap, thứ tự `@Order` là một phần của security contract.

Ví dụ một API có `/api/**` dùng Bearer token, một fallback chain chỉ cho health GET và deny còn lại:

```java
@Configuration
class SecurityChains {

    @Bean
    @Order(1)
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        http.securityMatcher("/api/**")
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(s -> s.sessionCreationPolicy(
                SessionCreationPolicy.STATELESS
            ))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/tasks/**")
                    .hasAuthority("SCOPE_tasks:read")
                .requestMatchers(HttpMethod.DELETE, "/api/tasks/**")
                    .hasAuthority("SCOPE_tasks:delete")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults())
            );
        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain fallback(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/actuator/health")
                .permitAll()
            .anyRequest().denyAll()
        );
        return http.build();
    }
}
```

Các imports tương ứng đến từ `org.springframework.security.*`, `org.springframework.context.annotation.*`, `org.springframework.core.annotation.Order` và `org.springframework.http.HttpMethod`. Đây là **snippet của một class minh họa**. Nếu ứng dụng dùng cookie/session hoặc nhiều authentication modes, cần thiết kế CSRF/chain khác.

### 6.1. `securityMatcher` khác `requestMatchers`

- `securityMatcher("/api/**")`: chọn chain chứa Bearer filter.
- `requestMatchers(GET, "/api/tasks/**")`: rule authorization trong chain đã chọn.

Nếu request `/v2/tasks` không match chain `/api/**` và **không có fallback**, nó có thể đi ngoài Spring Security. Đây là failure **selection/bypass**, không phải AS introspection lỗi.

### 6.2. Fallback match quá sớm

Nếu fallback `/**` được `@Order(1)`, chain API đứng sau có thể không chạy. Nếu fallback bật form login, Client có thể thấy HTML redirect thay vì Bearer `401`; nếu fallback `permitAll`, route nguy hiểm có thể công khai.

### 6.3. Debug chain selection như thế nào?

- Kiểm danh sách chains và `@Order`.
- Gửi synthetic request không Bearer tới mọi protected routes.
- Thử các method khác nhau, trailing slash và versioned API paths.
- Bảo đảm một route mới không đi ngoài chain.
- Dùng Spring Security DEBUG **trong môi trường được kiểm soát** sau khi kiểm redaction; không log raw Authorization header.

## 7. `BearerTokenAuthenticationFilter` là gì?

Trong Servlet Resource Server, `BearerTokenAuthenticationFilter` xử lý authentication dựa trên Bearer credential. Về mặt logic nó:

1. Dùng một `BearerTokenResolver` tìm Bearer token trong HTTP request.
2. Nếu **không tìm được token**, thường chuyển tiếp filter chain, để authorization layer quyết định route có cần xác thực hay không.
3. Nếu có token, tạo authentication request và gọi `AuthenticationManager`.
4. Nếu xác thực thành công, đặt authenticated `Authentication` vào security context và tiếp tục.
5. Nếu parse/authentication thất bại, dùng authentication failure handling/entry point và không cho request đi tiếp như authenticated.

Không nên viết controller tự lấy `Authorization` rồi đặt `SecurityContextHolder` thủ công để né filter hoặc chấp nhận token chưa được AS xác minh.

### 7.1. Thiếu Bearer token không nhất thiết là parse error

Request:

```http
GET /api/tasks/42 HTTP/1.1
Host: tasks-api.example.com
```

Bearer filter không có token để authenticate. Protected route với `authenticated()`/`hasAuthority(...)` sẽ bị authorization từ chối, và entry point có thể tạo **401 Bearer challenge**.

### 7.2. Một public route cũng có thể gặp Bearer filter

`permitAll` ở authorization rule **không loại Bearer filter khỏi chain**. Nếu request public path có Bearer header invalid, filter vẫn có thể cố authenticate và trả error. Nếu muốn public health không xử lý bearer, có thể tách chain có matcher/path riêng.

### 7.3. Không phải mọi 403 đều đi qua Bearer filter failure

Với valid token nhưng scope thiếu, Bearer filter **đã hoàn thành** authentication. `AuthorizationFilter` hoặc method authorization mới quyết định 403. Phân loại sai sẽ làm metrics/root cause sai.

## 8. `DefaultBearerTokenResolver`: lấy token từ đâu?

Trong cấu hình thông thường, `DefaultBearerTokenResolver` tìm bearer credential trong header `Authorization`:

```http
Authorization: Bearer opq_DEMO_TOKEN
```

**RFC 6750** mô tả Bearer token trong Authorization header, form-encoded body và URI query với điều kiện; cách truyền được khuyến nghị là **Authorization header**. Không nên cho API mới nhận token trong URL query/path.

Một số phiên bản Spring Security hỗ trợ tùy biến resolver, ví dụ cho phép form parameter hoặc URI query parameter. **Đừng bật query support** chỉ để chữa lỗi CORS, browser API hoặc proxy thiếu header.

### 8.1. Header không chứa Bearer

```http
Authorization: Basic dXNlcjpwYXNz
```

Nếu API chỉ bật Bearer Resource Server authentication, resolver có thể coi request này là không có Bearer token; authorization rule của protected route sẽ từ chối. Không khẳng định mọi non-Bearer header đều sinh ngay `invalid_token`.

### 8.2. Header Bearer không đúng syntax

Ví dụ:

```http
Authorization: Bearer
```

```http
Authorization: Bearer "quoted-token"
```

```http
Authorization: Bearer token with spaces
```

Cần xem thực tế resolver/library version xử lý từng dạng. Token parsing phải theo Bearer token syntax và transport policy, không cho Client đưa arbitrary chuỗi qua rồi tự ghi nhận đã xác thực.

### 8.3. Multiple credential methods

Nếu request có nhiều nguồn truyền token (ví dụ Authorization header và `access_token` query/form khi server đã bật hỗ trợ), RFC 6750 cảnh báo không nên gửi nhiều phương thức trong một request; server phải có error policy rõ. Không tự chọn token nào "đẹp hơn" rồi cấp quyền.

### 8.4. Cần kiểm actual request đến RS

Một proxy có thể strip `Authorization` hoặc chuyển header sang backend field khác. Client tin đã gửi token nhưng RS thấy missing token. Cần trace **header presence/transport hop** bằng dữ liệu an toàn, không in raw token.

## 9. Nhóm failure A — Không có Bearer token

Ví dụ:

```http
GET /api/tasks/42 HTTP/1.1
Host: tasks-api.example.com
Accept: application/json
```

Kỳ vọng với protected route:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer
Cache-Control: no-store
```

Tuy nhiên **response thực tế tùy entry point/selected chain**. Nếu app trả 302 redirect login HTML, có thể request đã match form-login chain. Nếu app trả 200, có thể route không được bảo vệ hoặc test đã inject authentication giả.

### 9.1. Checklist nguyên nhân

- Frontend có thực sự gắn Bearer header?
- API gateway chuyển tiếp `Authorization` không?
- Header có bị CORS preflight hiểu nhầm không?
- Client đang gửi cookie nhưng API chỉ cấu hình Bearer?
- Route có nằm trong chain đúng không?
- Authorization rule có yêu cầu quyền hay bị `permitAll`?
- Test có dùng `@WithMockUser`/`opaqueToken()` làm request thành authenticated không?

### 9.2. Không dùng query token để chữa missing header

`GET /api/tasks?access_token=T` có nguy cơ leak URL trong logs/history/Referer/analytics. Sửa upstream header-forwarding/CORS hoặc chọn kiến trúc phù hợp, không mở đường phụ thiếu an toàn.

## 10. Nhóm failure B — Bearer request không hợp lệ

Ví dụ:

```http
GET /api/tasks HTTP/1.1
Host: tasks-api.example.com
Authorization: Bearer token with spaces
```

Đây có thể là **malformed transport**, không phải token đã được AS xác minh là inactive. Nếu resolver từ chối trước khi gọi AS, không có introspection request.

### 10.1. `invalid_request` khác `invalid_token`

Theo RFC 6750:

- `invalid_request`: request không đúng cách dùng Bearer credential, ví dụ malformed hoặc có nhiều phương thức truyền token.
- `invalid_token`: access token không hợp lệ, expired, revoked hoặc vì lý do khác không chấp nhận.
- `insufficient_scope`: request có credential hợp lệ nhưng thiếu quyền.

Status gợi ý của RFC:

| Bearer error | HTTP thường gặp | Ý nghĩa |
|---|---|---|
| `invalid_request` | **400 Bad Request** | Lỗi cú pháp/cách truyền token trong request. |
| `invalid_token` | **401 Unauthorized** | Token được trình nhưng không được chấp nhận. |
| `insufficient_scope` | **403 Forbidden** | Token hợp lệ nhưng không đủ scope. |

Không mọi request đều bắt buộc có `error` trong challenge. Khi **không có credential**, entry point có thể chỉ trả `WWW-Authenticate: Bearer`.

### 10.2. Header có token nhưng quá dài

Bearer token có thể dài; API gateway/web server có giới hạn header size. Nếu bị **431 Request Header Fields Too Large**, 400, 413 hay bị proxy chặn trước Spring, đó là HTTP edge failure, không nhất thiết là Spring introspector lỗi.

Cần đặt token-size/header-size policy hợp lý, đồng bộ proxy/RS, và không ghi token nguyên văn khi điều tra.

### 10.3. Header duplicate hoặc proxy merge

Một số hạ tầng có thể nhận nhiều header `Authorization` hoặc ghép chúng. Cần test theo servlet container/proxy behavior và policy reject ambiguity, không tự giả định một header được ưu tiên an toàn.

## 11. Nhóm failure C — Token được parse nhưng AS trả inactive

Introspection response:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": false
}
```

AS đã nhận và xử lý request introspection. RS **không được xác thực token này**.

`active=false` không khẳng định nguyên nhân cụ thể:

- Token chưa từng tồn tại hoặc không khớp reference.
- Token hết hạn hoặc chưa đến `nbf`.
- Token bị revoked hoặc grant/session/Client bị vô hiệu.
- Token thuộc loại khác hoặc AS không công bố metadata.
- Introspection caller không được biết token đó theo policy.

### 11.1. Sai lầm nghiêm trọng

```java
// PHẢN VÍ DỤ: đừng làm thế này
if (introspectionHttpStatus == 200) {
    return createAuthenticatedPrincipal();
}
```

HTTP status thành công của **request introspection** không phải Boolean về **token validity**.

### 11.2. Spring Security xử lý inactive như thế nào?

`OpaqueTokenIntrospector` implementation khi thấy token không active phải **không trả authenticated principal**; tùy implementation/version, có thể ném `BadOpaqueTokenException` hoặc authentication/introspection exception tương ứng.

Không return `null` hay một principal có "quyền guest" cho token invalid rồi để các protected routes tiếp tục chạy.

### 11.3. Inactive khác wrong audience

AS có thể trả `active=true` nhưng aud Billing. Tasks RS phải từ chối theo **audience policy**, ngay cả khi không có `active=false`. Đừng gộp “token không được dùng ở đây” thành “AS token revoked” trong audit.

## 12. Nhóm failure D — AS không thể xác minh token

Một số tình huống thường gặp:

```text
AS HTTP 401: RS introspection client-id/secret sai hoặc bị revoke
AS HTTP 403: RS caller không được phép introspect
AS HTTP 500: AS internal error
AS HTTP 502: Proxy đến AS lỗi
TLS handshake: certificate/hostname/truststore không hợp lệ
Connect timeout: không thiết lập kết nối kịp
Read timeout: không nhận response đúng hạn
Malformed JSON: AS/proxy trả dữ liệu sai contract
```

**Đây là lỗi dependency/protocol/caller authentication**, không phải `active=false` đã được AS trả đúng.

### 12.1. Hai HTTP 401 khác nhau

```mermaid
sequenceDiagram
    participant C as OAuth Client
    participant RS as Resource Server
    participant AS as Authorization Server
    C->>RS: Bearer access token T
    RS->>AS: POST /introspect(T), Basic RS credential
    AS-->>RS: 401 (RS introspection credential sai)
    Note over RS: Không có token-state result đáng tin
    RS-->>C: Authentication unavailable / fail closed
```

AS trả **401 cho RS** vì chính RS không được xác thực với introspection endpoint. RS không được nói “T chắc chắn expired”; nên alert cấu hình credential/rotation.

### 12.2. Lỗi TLS không được chữa bằng `trustAll`

Nếu AS certificate hết hạn hoặc hostname mismatch, sửa truststore/certificate/deployment. Tắt hostname verification để introspect cho qua có thể khiến raw token và RS secret bị gửi tới endpoint không tin cậy.

### 12.3. Timeout không được fail open

```text
BAD:
    if (AS_TIMEOUT) return PERMIT;

GOOD:
    if (verified_cache_entry_still_valid) use per explicit policy;
    else fail closed without authentication.
```

### 12.4. HTTP status cuối cùng không phải mặc định chung

Spring và custom exception handling có thể map infrastructure errors khác nhau (thậm chí 500 nếu exception không được xử lý). Nếu API muốn **503 Service Unavailable** cho AS outage, cần thiết kế **exception classification và handler** rõ ràng, giữ fail closed và kiểm integration.

Không tuyên bố "Spring mặc định trả 503 cho mọi introspection timeout".

## 13. Nhóm failure E — Token active nhưng sai issuer/audience/type/expiry

Ví dụ:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": "https://billing-api.example.com",
  "scope": "tasks:read",
  "sub": "user-42",
  "exp": 1893456000
}
```

Tasks RS chỉ nhận access token có audience `https://tasks-api.example.com` và trust context đúng. Nếu không so aud, có rủi ro **cross-resource token substitution/confused deputy**.

### 13.1. Kiểm aud chính xác

```text
Expected = https://tasks-api.example.com

Actual = https://tasks-api.example.com
  -> match

Actual = https://tasks-api.example.com.attacker.test
  -> no match

Actual = https://billing-api.example.com
  -> no match
```

Không dùng prefix/substring check.

### 13.2. Issuer trust

Với opaque token, issuer trust thường đến từ **introspection endpoint được RS cấu hình tin cậy**; một số AS trả thêm `iss`. RS phải có contract cho issuer/trust context, đặc biệt khi nhiều AS/tenant. Không chọn AS URI bằng header chưa xác minh.

### 13.3. Token type confusion

Refresh token và ID token không mặc nhiên là OAuth access token để RS dùng. AS/RS cần xác định đúng token type theo profile và đảm bảo không có một token active loại khác được chấp nhận nhầm.

### 13.4. Expiration/nbf

AS có thể xác minh thời hạn khi tính `active`; RS caching và policy vẫn phải bảo đảm không kéo dài token vượt `exp`. Nếu contract yêu cầu `exp` mà response thiếu/sai kiểu thì không mặc định token vô hạn.

### 13.5. Sender-constrained token

Nếu token ràng buộc DPoP/mTLS, chuỗi token **không đủ**. RS phải xác minh proof/key/certificate theo profile. **Spring opaque Bearer filter cơ bản không nên bị coi là tự động triển khai toàn bộ DPoP/mTLS proof validation** chỉ vì metadata có `cnf`.

## 14. Nhóm failure F — Token authenticated nhưng thiếu scope

Nếu AS trả:

```json
{
  "active": true,
  "aud": "https://tasks-api.example.com",
  "scope": "tasks:read",
  "sub": "user-42"
}
```

Mà request là:

```http
DELETE /api/tasks/42 HTTP/1.1
Authorization: Bearer opq_DEMO_ACCESS_TOKEN
```

Với rule `hasAuthority("SCOPE_tasks:delete")`, request bị từ chối thường bằng **403**. Bearer filter **không thất bại** ở bước authentication; `AuthorizationFilter` thất bại vì thiếu authority.

### 14.1. Scope so exact tên

`tasks:read-all` không bằng `tasks:read`. Không kiểm bằng `String.contains` hoặc prefix.

### 14.2. `SCOPE_` là GrantedAuthority

Theo mặc định opaque Resource Server support, scope `tasks:read` có thể được ánh xạ thành `SCOPE_tasks:read`. Đây là **Spring authority name**, không phải một phần của chuỗi scope gốc.

### 14.3. Authenticated không đồng nghĩa đủ quyền trên object

`GET /api/tasks/42` vẫn phải xác minh subject/user/tenant có quyền với task 42, kể cả khi token active và có `SCOPE_tasks:read`.

## 15. `AuthenticationEntryPoint` và `AccessDeniedHandler`

Hai thành phần thường bị nhầm khi chẩn đoán:

| Thành phần | Mục tiêu | Tình huống |
|---|---|---|
| `AuthenticationEntryPoint` | Khởi tạo phản hồi yêu cầu authentication phù hợp. | Request thiếu credential, invalid Bearer token, unauthenticated access. |
| `AccessDeniedHandler` | Xử lý request đã có authentication phù hợp nhưng thiếu authorization. | Token valid nhưng thiếu scope/role/permission. |
| `ExceptionTranslationFilter` | Bắt những security exceptions phù hợp ở downstream chain và quyết định entry point/denied handler. | Authorization failure từ các filters phía sau. |
| `BearerTokenAuthenticationFilter` | Xử lý credential và authentication; có failure handler/entry point cho lỗi tại chính nó. | Bearer parsing/token validation failure. |

### 15.1. Không mọi exception đi qua `ExceptionTranslationFilter`

`BearerTokenAuthenticationFilter` có thể xử lý `AuthenticationException` trong chính filter và gọi failure handler; network/runtime exception không phù hợp có thể propagate theo đường khác. Không đặt một `@ControllerAdvice` rồi giả định nó tự bắt được mọi exception trước MVC controller.

### 15.2. Vì sao 401 không luôn đến từ Bearer filter?

Nếu request **không có token**, Bearer filter có thể chỉ chuyển tiếp. Authorization layer về sau từ chối route protected, và `ExceptionTranslationFilter` chuyển sang entry point. Vì vậy stacktrace/metrics chỉ nhìn tên Bearer filter không đủ mô tả toàn bộ đường lỗi.

### 15.3. Vì sao 403 không luôn liên quan token?

CSRF filter, method security, business permission hay network gateway có thể tạo 403 theo chính sách. Nếu token thật sự authenticated, cần kiểm stage và origin của 403 trước khi debug introspection.

## 16. `BearerTokenAuthenticationEntryPoint` và Bearer challenge

Đối với OAuth 2.0 Bearer Resource Server, Spring Security hỗ trợ `BearerTokenAuthenticationEntryPoint` và `BearerTokenAccessDeniedHandler` để tạo semantics phù hợp RFC 6750.

Ví dụ thiếu authentication:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer
Cache-Control: no-store
```

Ví dụ token bị từ chối:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
```

Ví dụ scope không đủ:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope",
                  scope="tasks:delete"
```

`Cache-Control` trong các đoạn minh họa là một lựa chọn an toàn cho error body không nên cache; **không khẳng định mọi default Spring response đều tự thêm đúng header này**.

### 16.1. Đừng tiết lộ chi tiết trong error description

Tránh:

```json
{
  "error": "invalid_token",
  "subject_email": "person@example.com",
  "revoked_by": "security-admin@example.com",
  "client_secret": "secret-value"
}
```

Public response nên chứa chỉ dữ liệu cần cho Client xử lý, còn reason nội bộ thuộc protected audit.

### 16.2. Không đổi tất cả thành 200 JSON

`HTTP 200 {"success":false}` khi authentication failed làm gateway/clients/alerts khó hiểu và có thể phá semantics OAuth. Giữ status/challenge phù hợp.

### 16.3. Response từ gateway khác response từ Spring

Nếu ingress/WAF trả 401/403 trước khi request đến Servlet app, Spring filters **không chạy**. Cần correlation ID/hop logging để xác định bên nào tạo response.

## 17. Cấu hình tối thiểu trong `application.yml`

```yaml
spring:
  application:
    name: tasks-resource-server
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH2_INTROSPECTION_URI}
          client-id: ${OAUTH2_INTROSPECTION_CLIENT_ID}
          client-secret: ${OAUTH2_INTROSPECTION_CLIENT_SECRET}
```

Environment variables minh họa:

```text
OAUTH2_INTROSPECTION_URI=https://auth.example.com/oauth2/introspect
OAUTH2_INTROSPECTION_CLIENT_ID=tasks-rs
OAUTH2_INTROSPECTION_CLIENT_SECRET=<secret-in-secure-store>
```

Cấu hình này chỉ định **AS introspection URL và credential của RS**. Không tự biến Spring Security thành Authorization Server, không tự cấp access token, không tự kiểm object-level permissions.

### 17.1. Sai URI/secret tạo dependency failure

Nếu RS vô tình dùng URI staging hoặc credential cũ, tất cả valid tokens có thể bị từ chối. Cần inspect **effective configuration** an toàn, gồm ConfigData/profiles/environment precedence, không chỉ file `application.yml` đóng gói.

### 17.2. Không in secret trong logs

Không dump `Environment`/`@ConfigurationProperties` nguyên vẹn vì có thể chứa `client-secret`. Actuator env/configprops endpoints cần bảo vệ và giới hạn exposure.

## 18. Ví dụ `SecurityFilterChain` áp dụng Bearer challenge

Ví dụ đầy đủ về ý tưởng wiring:

```java
package example.tasks.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.server.resource.web.BearerTokenAuthenticationEntryPoint;
import org.springframework.security.oauth2.server.resource.web.access.BearerTokenAccessDeniedHandler;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ResourceServerSecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(s -> s.sessionCreationPolicy(
                SessionCreationPolicy.STATELESS
            ))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/actuator/health")
                    .permitAll()
                .requestMatchers(HttpMethod.GET, "/api/tasks/**")
                    .hasAuthority("SCOPE_tasks:read")
                .requestMatchers(HttpMethod.DELETE, "/api/tasks/**")
                    .hasAuthority("SCOPE_tasks:delete")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults())
                .authenticationEntryPoint(
                    new BearerTokenAuthenticationEntryPoint()
                )
                .accessDeniedHandler(
                    new BearerTokenAccessDeniedHandler()
                )
            );

        return http.build();
    }
}
```

**Chỉ dùng `csrf.disable()` với API thuần Bearer phù hợp threat model**. Nếu frontend dùng browser session cookie/BFF, CSRF phải được cấu hình lại theo chain. Import/API method availability phụ thuộc Spring Security version cụ thể, cần compile-test trong project.

### 18.1. Tại sao đặt explicit entry point/denied handler?

Để minh họa ranh giới 401/403 Bearer khi ứng dụng custom chains. Trong nhiều Spring Security Resource Server configurations, framework cũng đặt các handlers tương ứng mặc định. Không cần tạo thêm handler tùy tiện khi default đã phù hợp.

### 18.2. Không dùng `hasRole("tasks:read")` thay scope

`hasRole` thường thêm `ROLE_` prefix. Scope mapping theo convention `SCOPE_` cần `hasAuthority("SCOPE_tasks:read")` nếu app dùng default mapping.

### 18.3. Đừng mở quyền bằng `anyRequest().permitAll()`

Rule cuối nên deny hoặc một authenticated policy rõ ràng cùng authorization tầng sâu. Khi thêm endpoint mới, thiếu rule không nên khiến API công khai.

## 19. Custom `OpaqueTokenIntrospector` và validation failure

Một decorator có thể giữ contract: **AS xác thực trước, RS kiểm audience tiếp**. Ví dụ Spring Security 6.x sử dụng implementation thường gặp:

```java
package example.tasks.security;

import java.util.Collection;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Configuration
public class OpaqueValidationConfig {

    private static final String EXPECTED_AUD =
        "https://tasks-api.example.com";

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String uri,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String clientSecret
    ) {
        OpaqueTokenIntrospector delegate =
            new NimbusOpaqueTokenIntrospector(uri, clientId, clientSecret);

        return token -> {
            // Nếu AS trả inactive hoặc xảy ra authentication failure,
            // delegate phải không tạo principal thành công.
            OAuth2AuthenticatedPrincipal principal =
                delegate.introspect(token);

            if (!audienceMatches(
                principal.getAttribute("aud"),
                EXPECTED_AUD
            )) {
                throw new BadOpaqueTokenException(
                    "Token is not accepted for this resource"
                );
            }

            return principal;
        };
    }

    private static boolean audienceMatches(
        Object aud, String expected
    ) {
        if (aud instanceof String value) {
            return expected.equals(value);
        }
        if (aud instanceof Collection<?> values) {
            return values.contains(expected);
        }
        return false;
    }
}
```

### 19.1. Điều kiện code trên bảo vệ

- Chỉ xử lý metadata từ **delegate đã introspect**.
- Không coi `active=false` là principal hợp lệ.
- Không coi audience Billing là token Tasks.
- Không ghi raw token vào lỗi.
- Không tạo principal giả khi AS lỗi.

### 19.2. Giới hạn ví dụ

Nó chỉ thể hiện **audience check** và inactive propagation, chưa đầy đủ issuer/trust policy, expiration, token type, sender constraints, method/object authorization, retry/timeout/cache. Trong app thật cần xét tất cả.

`NimbusOpaqueTokenIntrospector` và overload constructor có thể bị deprecated hoặc thay thế trong Spring Security versions mới. Khi version khác, thay delegate theo API đúng phiên bản nhưng giữ security invariants.

### 19.3. Không bắt `Exception` để auto-allow

```java
// NGUY HIỂM: tuyệt đối không sử dụng
catch (Exception ignored) {
    return authenticatedPrincipalWith("SCOPE_tasks:delete");
}
```

Một token bị revoked hoặc AS outage sẽ được cấp quyền, chính là bypass bảo mật.

## 20. Diagnostic decision tree — trước khi đụng đến AS

```mermaid
flowchart TD
    S[API không trả expected response] --> A{Response do Spring hay edge phát?}
    A -->|Edge / WAF| EDGE[Kiểm edge rules, header forwarding, TLS]
    A -->|Spring| B{Request match chain nào?}
    B -->|Sai chain| MATCH[Sửa securityMatcher/@Order/fallback]
    B -->|Đúng API chain| C{Bearer token có được resolver tìm thấy?}
    C -->|Không có| NO[Kiểm Client Authorization header / proxy]
    C -->|Malformed| BAD[Kiểm syntax/multiple token methods]
    C -->|Có| D{Introspection được gọi?}
    D -->|Không| WIRE[Kiểm AuthenticationManager/wiring/cache]
    D -->|Có| E{AS trả gì?}
    E -->|active=false| INV[Confirmed inactive; Client/grant/token state]
    E -->|401/403/5xx/timeout| DEP[RS credential/TLS/network/AS incident]
    E -->|active=true| F{Audience/issuer/expiry đúng?}
    F -->|Không| AUD[Token policy mismatch]
    F -->|Có| G{Scope và object policy đủ?}
    G -->|Không| AUTHZ[HTTP 403/safe 404]
    G -->|Có| APP[Kiểm Controller/business error]
```

Một **cache hit hợp lệ** có thể làm RS không gọi AS cho request cụ thể; đó không tự là lỗi. Cần xác định cache có thực sự tồn tại và đang obey expiration/revocation policy.

### 20.1. Các câu hỏi đầu tiên

- HTTP status là bao nhiêu? Có `WWW-Authenticate` không?
- Response được tạo tại gateway hay RS?
- Route được chọn là `/api/**` hay fallback/form-login chain?
- Bearer token có mặt **ở backend** không, xét bằng presence flag không ghi giá trị?
- AS introspection được gọi không, hoặc cache hit?
- Outcome của AS là confirmed inactive, active, caller-auth error hay dependency error?
- Nếu active, lý do denied nằm ở aud, scope hay business object?

### 20.2. Bằng chứng không được thu thập

Không copy raw access/refresh token, Basic introspection credential hoặc full Authorization header vào Slack/ticket/AI logging/dashboard. Dùng synthetic token trong test hoặc HMAC fingerprint có khóa/được phân quyền nếu cần forensic.

## 21. Tách thông tin cho developer, operator và OAuth Client

| Đối tượng | Nên nhận | Không nên nhận |
|---|---|---|
| OAuth Client | HTTP status/challenge, correlation ID, safe error class. | Full introspection JSON, user identity bị từ chối, internal stacktrace. |
| Developer vận hành | Filter chain selected, stage, exception class đã sanitize, request ID. | Raw bearer/client secret trong logs. |
| SRE | AS status/latency, circuit breaker, cache hit ratio, dependency failures. | Tất cả token values hoặc từng user ID làm metric labels. |
| Security operator được phân quyền | Audit/quyền truy vết theo incident, fingerprint được bảo vệ. | Quyền đọc mọi secret mặc định vô hạn. |
| AS team | Caller ID, endpoint response class, issuer/tenant partition, controlled audit. | Log raw token rộng rãi chỉ để debug. |

**Tính riêng tư và bảo mật token còn quan trọng ngay khi request đã thất bại.** Một token `active=false` vẫn không nên xuất hiện trong logs: nguyên nhân inactive có thể là AS policy/replica mismatch, và credentials bị ghi log có thể bị lạm dụng ở hoàn cảnh khác.

## 22. Exception taxonomy trong Spring Security: đừng bắt theo chuỗi thông báo

Một số tên lớp thường xuất hiện ở các phiên bản Spring Security 6.x:

| Loại | Vai trò điển hình | Điều cần kiểm |
|---|---|---|
| `OAuth2AuthenticationException` | Authentication failure theo OAuth security contract. | Error code/context do nguồn tin cậy tạo. |
| `InvalidBearerTokenException` | Bearer token invalid theo resource-server authentication path. | Có thể được Spring provider/filter dùng, phụ thuộc version. |
| `BadOpaqueTokenException` | Opaque token bị từ chối khi introspection. | Không coi đó là AS transport failure. |
| `OAuth2IntrospectionException` | Lỗi introspection theo implementation. | Phân biệt protocol/dependency với inactive khi có dữ liệu đáng tin. |
| `AuthenticationException` | Spring authentication failure chung. | Entry point/failure handler có thể xử lý. |
| `AccessDeniedException` | Authorization không được cấp. | Có thể đến từ route/method policy, khác authentication. |
| `ServletException`/`IOException`/runtime errors | Lỗi xử lý request hoặc dependency khác. | Không mặc định map thành token invalid hoặc permit. |

**Lưu ý phiên bản:** Không nên coi mọi exception trong bảng đều xuất hiện ở mọi Spring Boot 3.x/Security 6.x deployment. Một implementation có thể wrap nguyên nhân hoặc chuyển thành exception khác. Khóa dependency version và viết integration tests cho **observable behavior**, thay vì xây logic dựa vào `ex.getMessage().contains("inactive")`.

### 22.1. Vì sao không dùng message string?

Messages không phải protocol machine-readable ổn định. Chúng có thể đổi theo framework version, AS vendor hoặc language, đồng thời vô tình chứa URI/token nếu logging sai. Mã lỗi có cấu trúc và causal chain đã sanitize đáng tin hơn.

### 22.2. `BadOpaqueTokenException` và outage không giống nhau

Nếu delegate xác định token invalid/inactive, authentication phải thất bại theo Bearer semantics. Nếu AS không thể truy cập, **không có bằng chứng token state**. Mọi nhánh đều fail closed, nhưng metrics, retry policy và HTTP mapping nên khác.

### 22.3. Không diễn giải mọi `AuthenticationException` là 401 mặc định

Nhiều authentication failures dẫn tới 401; nhưng malformed Bearer request có thể 400, và lỗi network ngoài handling có thể thành 500 nếu chưa được map. Quan trọng là xem **exception source + configured handler** và kiểm status trong test. Đừng tuyên bố chỉ từ tên exception rằng response chắc chắn là 401.

## 23. Ma trận HTTP semantics theo từng tầng

| Nguồn lỗi | Expected response ở API thường gặp | Có thể làm gì để xác minh |
|---|---|---|
| Không có token ở protected endpoint. | 401 với Bearer challenge. | Check selected chain và header presence. |
| Bearer request malformed hoặc dùng nhiều methods. | 400 `invalid_request` theo RFC 6750 khi áp dụng. | Kiểm resolver/error path. |
| Token được AS xác nhận inactive. | 401 `invalid_token`. | Kiểm AS response, không đoán revoked. |
| Token active nhưng RS policy từ chối vì sai aud/issuer/type. | 401 `invalid_token` hoặc contract được định nghĩa. | Kiểm trusted metadata và policy. |
| Token active đúng resource nhưng thiếu scope. | 403 `insufficient_scope`. | Kiểm authority mapping. |
| Token active đủ scope nhưng sai tenant/object. | 403 hoặc safe 404 theo domain policy. | Kiểm business authorization. |
| CSRF validation failure. | Thường 403 theo CSRF filter policy. | Kiểm cookie-based auth/CSRF config, không đổ lỗi introspection. |
| AS introspection caller credential bị từ chối. | Fail closed; custom error contract có thể dùng 503. | Kiểm RS credential/AS policy; HTTP mặc định tùy handler. |
| AS timeout/5xx/TLS. | Fail closed; có thể 503 nếu đã map rõ. | Kiểm dependency logs, circuit breaker, verified cache. |
| Edge/WAF chặn trước Spring. | Tùy edge (400/401/403/429/431/5xx). | Correlation IDs và gateway access metadata. |
| Controller ném business exception sau authentication. | Theo business contract. | Không quy thành Bearer filter failure. |

### 23.1. Một response có nhiều lớp "status"

Trong một request có introspection:

```text
OAuth Client  -> RS   GET /api/tasks Bearer T
RS            -> AS   POST /introspect T
AS            -> RS   HTTP 200 {"active":false}
RS            -> Client HTTP 401 invalid_token
```

`AS HTTP 200` **không** mâu thuẫn với `RS HTTP 401`. Đó là hai request HTTP khác nhau, phục vụ mục đích khác nhau.

### 23.2. Cũng có hai lớp 401

```text
OAuth Client -> RS  Authorization: Bearer T
RS           -> AS  Authorization: Basic <bad-RS-credential>
AS           -> RS  HTTP 401 (introspection caller unauthorized)
RS           -> Client  fail-closed response according to safe error mapping
```

Nếu telemetry chỉ có "status=401", người vận hành sẽ không biết **401 của RS hay AS**, dẫn tới xử lý nhầm token trạng thái với secret rotation.

## 24. Cấu hình handler: làm sao giữ Bearer semantics?

Với OAuth 2.0 Resource Server, Spring Security cung cấp các handlers như:

```java
new BearerTokenAuthenticationEntryPoint()
new BearerTokenAccessDeniedHandler()
```

Chúng giúp giữ semantics `WWW-Authenticate` và `invalid_token`/`insufficient_scope` khi được wire đúng.

### 24.1. Custom error body nên được thêm ở đâu?

Có thể áp dụng customization ở:

- `AuthenticationEntryPoint` cho authentication failures.
- `AccessDeniedHandler` cho authorization denial phù hợp.
- Một HTTP error mapping riêng cho dependency/runtime errors **không phải token invalid**.
- Error response format chung ở API gateway, nhưng phải giữ status/challenge nội bộ.

Không coi Spring MVC `@ControllerAdvice` là nơi bao trùm mọi security filter failure: request có thể bị từ chối **trước khi vào Controller**.

### 24.2. Đừng làm mất `WWW-Authenticate`

Một custom handler trả JSON nhưng bỏ Bearer challenge có thể làm OAuth Clients khó phân biệt missing/invalid token và insufficient scope. Nếu cần JSON chuẩn hóa, giữ header/safe error semantics thích hợp.

### 24.3. Không phản chiếu raw token qua error body

```json
{
  "error": "invalid_token",
  "message": "Access token is not accepted",
  "request_id": "req-demo-29"
}
```

Đây là error body **minh họa nội bộ**, không phải JSON schema bắt buộc của RFC 6750. Không thêm `token`, email chủ thể, secret nội bộ hoặc nguyên văn `Exception.getMessage()` khi không qua sanitation.

### 24.4. Tự tạo 503 cho AS outage cần kiểm chặt

Nếu muốn map dependency verification unavailable sang 503, hãy đảm bảo:

1. Không chuyển authenticated principal thành công khi outage.
2. Không đánh đồng confirmed `active=false` với outage.
3. Không để exception leak raw token/Client secret.
4. Không cho Client retry/refresh vô hạn.
5. Kiểm timeout, safe body, optional `Retry-After` và correlation ID.
6. Test cả khi cache có/không có verified entry còn hiệu lực.

**Không có một câu hình YAML chung mà tự động bảo đảm cả sáu điều trên.**

## 25. Connection timeouts: failure có thể được tạo bởi cấu hình mạng

Introspection thường nằm trên đường critical path khi opaque RS không cache. Nếu AS chậm, Spring có thể giữ kết nối/threads chờ quá lâu trừ khi HTTP client có timeout phù hợp.

Ví dụ cấu hình custom:

```yaml
app:
  security:
    opaque:
      expected-audience: "https://tasks-api.example.com"
      connect-timeout: 2s
      read-timeout: 3s
      max-verified-cache-ttl: 5s
```

**Những trường dưới `app.security.opaque` là custom**, không phải built-in property tự bật timeout/cache/audience validation. Chúng chỉ có hiệu lực khi code `@ConfigurationProperties`/HTTP client/decorator sử dụng.

### 25.1. Các mức timeout cần phân biệt

| Giới hạn | Ý nghĩa |
|---|---|
| Connect timeout | Thời gian tối đa cố tạo kết nối tới AS. |
| Read/response timeout | Thời gian chờ response sau khi kết nối. |
| Connection acquisition timeout | Chờ một connection từ pool. |
| Overall request budget | Tổng thời gian RS được phép tiêu trong authentication + business. |
| Retry budget | Số lần/thời gian thử lại có kiểm soát. |
| Circuit breaker/open interval | Hạn thêm lưu lượng vào dependency lỗi; **không cấp quyền**. |

### 25.2. Nguyên tắc retry an toàn

- Không retry `active=false`: đó là confirmed inactive, không phải transient failure.
- Không retry vô hạn HTTP 401 của introspection caller: secret/permission có thể sai.
- Với transient 5xx/timeout, chỉ retry nếu policy/latency budget cho phép, có backoff/jitter và bounded attempts.
- Không thử URL AS khác do Client cung cấp.
- Không bỏ qua TLS verification.
- Nếu không xác minh được và cache hợp lệ không có, fail closed.

### 25.3. AS dependency và hệ thống nhiều vùng

AS có thể trả 200 chậm từ region A nhưng region B đang hết hạn/ngắt mạng. Có thể tối ưu routing tới trusted AS instances, nhưng metadata/authn cần nhất quán; failover **không được làm raw token rơi vào issuer/trust domain khác**.

## 26. Phân loại lỗi bằng metrics, không log credential

Gợi ý metrics:

| Metric | Labels an toàn, giới hạn cardinality | Chỉ ra |
|---|---|---|
| `bearer_authn_requests_total` | `service, outcome_class` | Authentication success/failure. |
| `bearer_resolver_failures_total` | `reason_class` | Header malformed/ambiguous. |
| `opaque_introspection_total` | `issuer_partition, result` | AS active/inactive/infra outcome. |
| `opaque_introspection_latency_seconds` | `issuer_partition` | Latency p50/p95/p99. |
| `introspection_caller_auth_failure_total` | `issuer_partition` | Client secret/registration sai. |
| `bearer_authz_denied_total` | `route_template, permission_class` | Scope/method denial. |
| `business_object_denied_total` | `service, action` | Ownership/tenant denial. |
| `security_chain_mismatch_total` | `route_group` | Request match sai chain/fallback. |
| `positive_introspection_cache_hit_total` | `issuer_partition` | Caching behavior. |
| `revocation_effective_delay_seconds` | `region` | AS commit đến RS deny. |
| `oauth_response_status_total` | `emitter=RS/AS/edge, status_class` | Tách 401 AS với RS/edge. |

Không đặt **raw token, fingerprint, subject ID, email, IP, full path có user ID** làm metric labels. Chúng có cardinality cao và có thể lộ dữ liệu nhạy cảm.

### 26.1. Ví dụ log an toàn

```json
{
  "event": "oauth.resource_server_authentication",
  "request_id": "req-demo-29",
  "route_template": "/api/tasks/{taskId}",
  "http_method": "GET",
  "selected_chain": "api-chain",
  "bearer_present": true,
  "introspection_outcome": "CALLER_AUTH_FAILURE",
  "http_status_from_as": 401,
  "resource_server_decision": "DENY",
  "issuer_partition": "auth-main",
  "latency_ms": 38
}
```

**Không** có token, `Authorization` header, AS Basic credential, introspection response body hoặc email. Trong thực tế, nhiều fields có thể không có nếu request fail sớm; không bịa `introspection_outcome` nếu introspection chưa hề gọi.

### 26.2. Phân tách metrics theo stage

Một request thiếu token không cần gọi AS, nên không tăng `introspection_total{result="inactive"}`. Một request active thiếu scope tăng authorization denial, không nhất thiết là introspection failure.

### 26.3. HMAC fingerprint cho forensic

Nếu thực sự cần correlation token giữa các logs, có thể dùng HMAC keyed fingerprint lưu trong protected audit:

```text
token_fingerprint = HMAC_SHA256(
    auditKey,
    tokenKind + "|" + trustedIssuerPartition + "|" + rawToken
)
```

Fingerprint vẫn là **identifier có thể liên kết**, cần access control, retention và không đưa vào metrics công khai. Không log các ký tự đầu/cuối của raw token chỉ vì “opaque không giải mã được”.

## 27. Cache và filter failure: một request có thể không gọi AS

Một số triển khai dùng cached introspection. Không nên mặc định **Spring Security opaque resource server tự có một cache positive/negative với TTL phù hợp** khi chưa cài rõ.

### 27.1. Positive cache

```text
10:00:00 RS introspect T: active=true, exp=10:05.
10:00:01 RS cache verified metadata TTL=5s.
10:00:04 RS có thể dùng cache khi T được trình lại.
10:00:06 RS cần re-introspect nếu không có invalidation/sự kiện khác.
```

Lợi ích là latency và giảm tải AS; rủi ro là **revocation lag** và metadata của token có thể bị lộ trong cache.

### 27.2. Negative cache

```text
AS HTTP 200 {"active":false}
  -> có thể negative-cache bounded ngắn theo policy

AS timeout / AS HTTP 401 caller / malformed response
  -> KHÔNG coi là confirmed inactive để negative-cache
```

Nếu cache AS timeout thành "invalid token" 15 phút, user hợp lệ có thể tiếp tục bị 401 dù AS đã phục hồi; monitoring cũng sai.

### 27.3. Cache key partition

Không dùng raw token làm Redis key. Có thể HMAC bằng khóa được bảo vệ, kết hợp trusted issuer/recipient/tenant policy context. Nếu Tasks và Billing có metadata views khác nhau, không chia chung key chỉ vì token string trùng nhau.

### 27.4. TTL và token lifetime

```text
effectivePositiveTTL <= min(
    configuredCacheTTL,
    remainingTokenLifetime,
    revocationStalenessBudget
)
```

Đây là **guardrail thiết kế**. Nếu AS không trả `exp`, cần một maximum validity contract đáng tin và bounded TTL; không giữ `active=true` vô hạn.

### 27.5. Revocation race và stale write

```text
T0: RS bắt đầu introspection T.
T1: AS commit revoke(T).
T2: Invalidation event xóa RS cache(T).
T3: Kết quả cũ từ T0 (active=true) đến.
T4: RS ghi active=true vào cache sau invalidation.
```

Chỉ `DEL` cache có thể không đủ. Cần version/tombstone/CAS hoặc cơ chế fencing tương đương theo kiến trúc. **Không phát principal từ stale data ngoài policy**.

## 28. Sự khác nhau giữa expired và revoked token

AS có thể trả cùng `{"active":false}` cho cả hai:

| Nguyên nhân | Ý nghĩa | RS xử lý |
|---|---|---|
| Expired | Token hết hiệu lực theo thời gian. | Reject và Client refresh/reauthorize theo grant. |
| Revoked | Token/grant bị vô hiệu trước thời hạn. | Reject; incident/revocation policy quyết định action. |
| Unknown | AS không tìm thấy token hoặc không cho biết. | Reject, không tiết lộ existence oracle. |
| Wrong recipient/unauthorized introspection caller | Có thể bị AS hạn metadata. | Reject tại RS; phân biệt nếu AS caller endpoint auth thất bại. |

RS không cần toàn bộ lý do để **deny**. Security operator có thể dùng AS audit có quyền khi thực sự cần điều tra.

### 28.1. Logout không tự chứng minh token đã revoked

Nếu browser xóa token khỏi memory nhưng AS vẫn active, một bản token đã bị đánh cắp vẫn có thể hoạt động. Logout/grant revoke state phải được AS commit và RS thấy qua introspection/caching đúng.

### 28.2. Refresh token còn hiệu lực có thể cấp token mới

Nếu chỉ revoke một access token nhưng refresh token bị đánh cắp vẫn còn sống, attacker có thể refresh. Incident response cần đánh giá family/grant, không chỉ Bearer filter 401.

### 28.3. Cần đo revocation SLO

Một SLO ví dụ "mọi RS reject token đã revoke trong 5 giây" là **yêu cầu sản phẩm giả định**, không phải mặc định RFC/Spring. Phải đo từ AS authoritative revoke commit đến các RS thực sự deny, gồm cache/replica/invalidation/network.

## 29. AS outage: vì sao availability không được thắng xác thực?

Nếu AS introspection phụ thuộc network và không có cache, mọi request bảo vệ có thể phải đợi AS. Khi AS outage, người vận hành muốn tạm cho qua để giữ uptime. Điều đó nguy hiểm:

```text
BAD:
    if introspection fails:
        treat all bearer tokens as authenticated

GOOD:
    if verified positive entry still valid according to policy:
        may use bounded entry
    else:
        fail closed and surface dependency failure safely
```

### 29.1. Đường lỗi an toàn

- Không cấp `OAuth2AuthenticatedPrincipal` khi thiếu verified evidence.
- Không cho "anonymous" đi vào protected route.
- Không chuyển AS HTTP 5xx thành `active=false` trong negative cache.
- Không fallback vào issuer/AS chưa được trust.
- Không bỏ scope/audience/object checks khi dùng cache.
- Không bật `permitAll` vì SRE đang giải quyết sự cố.

### 29.2. Đo cascade risk

Nếu AS timeout 3 giây và có 500 concurrent requests, RS có thể cạn servlet threads. Cần connection pool, max in-flight, circuit breaker, timeouts, bounded retries, rate limiting và load shedding **nhưng vẫn fail closed**.

### 29.3. Public health route vẫn được phép?

Có thể tiếp tục cho một health endpoint thật sự public theo chain policy. Không đồng nghĩa toàn bộ API được phép. Đôi khi liveness không nên phụ thuộc một AS request, trong khi readiness hoặc traffic management cần xét khả năng phục vụ authenticated requests.

## 30. Reverse proxy, WAF và Kubernetes ingress

Một failure không nằm trong Spring code có thể bắt đầu **trước Servlet container**:

### 30.1. Header bị strip

```text
Client: Authorization: Bearer T
Gateway: không forward Authorization
RS: BearerTokenResolver không thấy token
RS: protected request -> 401
```

Đừng sửa bằng cách cho `?access_token=T`; sửa gateway header forwarding/trust boundary.

### 30.2. WAF chặn token pattern

Một WAF có thể chặn header quá dài hoặc một pattern giống malicious payload, dẫn tới `403` trước RS. RS introspection metrics không tăng vì request không đến Spring. Kiểm `X-Request-ID`/trace at edge, sanitized WAF rule name.

### 30.3. Path rewriting

Ingress rewrites `/api/v1/tasks` thành `/tasks` hoặc ngược lại. Nếu `securityMatcher("/api/**")` kiểm request path sau rewriting và không match, có thể chọn fallback sai hoặc đi ngoài Spring Security nếu cấu hình thiếu.

### 30.4. Forwarded identity header

Nếu gateway introspect và gắn `X-Verified-Subject`, RS chỉ được tin header qua authenticated trusted hop với header sanitization. Một Client Internet không được tự khai mình là authenticated bằng header này.

### 30.5. TLS termination

TLS ở edge bảo vệ network hop ngoài, nhưng edge có thể thấy Authorization header và request path/query sau giải mã. Cần không log raw bearer token và bảo vệ đường edge→RS.

## 31. CORS và CSRF tạo lỗi dễ nhầm với Bearer filter

### 31.1. CORS preflight thường không mang Bearer

Browser gửi:

```http
OPTIONS /api/tasks HTTP/1.1
Host: tasks-api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization
```

Preflight `OPTIONS` không chứa Bearer token như request GET thực. Nếu CORS chưa được xử lý đúng trong security chain, Client có thể thấy "CORS error" hoặc OPTIONS 401/403; **không có nghĩa token access GET đã inactive**.

### 31.2. Configure CORS đúng

Cần `CorsConfigurationSource` hoặc integration phù hợp và `http.cors(Customizer.withDefaults())` theo Servlet app. Allowlist origins, methods, request headers và credential policy; không dùng `anyRequest().permitAll()` để làm preflight pass.

### 31.3. CSRF không tự là Bearer token failure

Với REST API **chỉ dùng Authorization Bearer header và không dùng cookie credential browser tự gửi**, disable CSRF trên riêng API chain thường là lựa chọn hợp lý. Với BFF/session cookie, CSRF protection vẫn quan trọng. Một POST bị CSRF filter 403 có thể không hề gọi introspection theo đường bạn đang xem.

### 31.4. CORS không bảo vệ raw token khỏi cURL

CORS là browser cross-origin policy; người có Bearer token vẫn có thể gửi request server-to-server. Không dùng CORS như chứng minh token không thể bị lạm dụng.

## 32. Multi-tenant, nhiều issuers và audience

Một AS có thể phục vụ nhiều tenants; RS có thể trust nhiều issuers. Lỗi filter thường xảy ra khi cấu hình **trộn trust context**:

```text
issuer A: https://auth-a.example.com
issuer B: https://auth-b.example.com

Tasks RS tenant A
Billing RS tenant B
```

### 32.1. Token opaque không tự cho RS issuer đáng tin

Đừng lấy URL `/introspect` từ opaque token body, request `iss` header hoặc `tenant_id` query chưa được xác thực. Một request do attacker điều khiển có thể làm RS gửi raw access token tới host attacker (**SSRF/exfiltration**).

### 32.2. Cần issuer registry

- Trusted issuer/AS endpoints do deployment/admin quản lý.
- Client authentication credentials riêng cho từng RS/issuer.
- Routing tới AS dựa trên ngữ cảnh đủ tin cậy.
- Cache key có issuer/recipient/tenant namespace.
- Không gửi cùng raw token đến mọi AS "để thử xem ai nhận".
- Validate response issuer/audience policy và token type.

### 32.3. Tenant permission sau filter

Token có `tenant=A` và `scope=tasks:read` không thể đọc `task` của tenant B chỉ vì HTTP rule đạt. Cần business authorization xác nhận subject/tenant/object ownership.

### 32.4. Global subject ID không phải quyền

`sub` là principal identifier theo contract, không phải bằng chứng user sở hữu mọi object. Với Client Credentials grant, `sub` thậm chí có thể biểu diễn service hoặc vắng mặt.

## 33. Sender constraints: DPoP/mTLS không tự có trong Bearer filter cơ bản

Nếu AS cấp token DPoP-bound/mTLS-bound, Resource Server phải xác minh **ràng buộc người trình token** chứ không chỉ chuỗi token.

### 33.1. DPoP

Khi dùng DPoP, proof có các kiểm tra về signature, method, URI, issue time, unique `jti`, token hash `ath`, nonce nếu yêu cầu, và key thumbprint binding theo profile. Nếu thiếu/mismatch, request phải bị từ chối.

**Không tự suy rằng `.opaqueToken()` của Spring Security đã bật đủ DPoP verification** chỉ vì introspection response có `cnf.jkt`.

### 33.2. mTLS

Nếu access token ràng buộc certificate, RS cần kiểm TLS client certificate binding trong trust context. Một gateway terminate mTLS phải forward verified identity qua trusted authenticated hop; không tin client-supplied certificate header.

### 33.3. Phân loại failure

Token active nhưng sender proof invalid là **resource validation/authentication failure**, không được ghi "AS trả `active=false`" nếu thực tế AS trả active true.

## 34. Opaque và JWT: failure pipeline khác nhau

| Bước | Opaque access token | JWT access token |
|---|---|---|
| Token representation | Không tự suy claims từ chuỗi. | JWT thường chứa claims đọc được nếu JWS không mã hóa. |
| Verification | Introspection qua trusted AS/source. | Local signature/claims verification theo JWT decoder/validator. |
| AS unavailable | Có thể không xác minh được khi cache miss. | Local JWT verify có thể tiếp tục với valid keys/claims; key rotation/status policy riêng. |
| Invalid token | `active=false` hoặc error của introspector. | Signature/format/issuer/aud/exp invalid. |
| Revocation trước `exp` | AS status mới, cache lag có thể xảy ra. | Offline JWT cần blocklist/epoch/online check hoặc chờ hết hạn. |
| Authorization | Cần scope/audience/object/tenant. | Cũng cần như vậy. |
| Bearer leakage | Token bị lộ vẫn nguy hiểm. | Token bị lộ vẫn nguy hiểm. |

**Không chọn chế độ xác minh bằng cách thử parse token là JWT rồi fallback introspection nếu parse fail**, trừ một protocol/issuer routing rõ ràng đã được review; cơ chế tùy tiện có thể mở token confusion hoặc gửi credential sai nơi.

## 35. Client xử lý 401/403/503 như thế nào?

Không phải mọi filter failure đều có cùng hành động ở Client.

```mermaid
flowchart TD
    A[Client gọi protected API] --> B{HTTP response}
    B -->|2xx| OK[Hoàn thành]
    B -->|401 invalid_token| C{Có refresh grant phù hợp?}
    C -->|Có| RF[Refresh một lần có điều phối]
    C -->|Không| LOGIN[Reauthorization / sign-in]
    RF --> D{AS cấp access token mới?}
    D -->|Có| RETRY[Retry theo budget & idempotency]
    D -->|Không| LOGIN
    B -->|403 insufficient_scope| SCOPE[Không tự refresh để nâng quyền; kiểm consent/policy]
    B -->|503 dependency outage| BACKOFF[Backoff; không refresh storm]
    B -->|400 invalid_request| FIX[Chữa transport/header syntax]
    RETRY --> A
```

### 35.1. 401 không luôn nên refresh

Nếu token sai audience/issuer do Client gọi nhầm API, refresh cùng grant không chắc sửa được. Nếu token revoked vì security incident, refresh token cũng có thể bị vô hiệu. Không retry vô hạn.

### 35.2. 403 không luôn là token hết hạn

Một token đã authenticated nhưng thiếu `tasks:delete` không tự có scope mới khi refresh; có thể cần authorization mới hoặc domain role change.

### 35.3. 503 không nên kích hoạt refresh storm

AS outage có thể khiến cả RS introspection và Client token endpoint cùng lỗi. Client cần retry budget, backoff/jitter, respect `Retry-After` nếu contract có và tránh spam request.

### 35.4. Refresh rotation concurrency

Nếu 20 API calls đều nhận 401 cùng lúc và cùng refresh, refresh token rotation có thể gặp reuse/concurrent races. Dùng single-flight refresh/central coordinator phù hợp, không đổ lỗi mọi reuse cho attacker.

### 35.5. Mutation request retry có thể gây side effects

Với POST/DELETE, chỉ retry theo idempotency contract và trạng thái request; đừng tự gửi lặp hàng chục lần vì authentication failure.

## 36. Unit test `BearerTokenAuthenticationFilter` và HTTP authorization

Có thể dùng `spring-security-test` với MockMvc để kiểm HTTP authorization rules mà không cần AS thật.

### 36.1. Kiểm scope mapping với simulated opaque token

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class TasksRouteAuthorizationTest {

    @Autowired
    MockMvc mvc;

    @Test
    void readScopeAllowsGet() throws Exception {
        mvc.perform(get("/api/tasks/me")
                .with(opaqueToken().authorities(
                    new SimpleGrantedAuthority("SCOPE_tasks:read")
                )))
            .andExpect(status().isOk());
    }

    @Test
    void writeOnlyScopeDoesNotAllowGet() throws Exception {
        mvc.perform(get("/api/tasks/me")
                .with(opaqueToken().authorities(
                    new SimpleGrantedAuthority("SCOPE_tasks:write")
                )))
            .andExpect(status().isForbidden());
    }

    @Test
    void protectedRouteWithoutTokenReturns401() throws Exception {
        mvc.perform(get("/api/tasks/me"))
            .andExpect(status().isUnauthorized());
    }
}
```

Đoạn code cần một `GET /api/tasks/me` endpoint phù hợp trong test application, route không bị business exception, security chain đã cấu hình đúng và dependencies Spring Security Test.

**Quan trọng:** `opaqueToken()` **tiêm simulated principal vào MockMvc** để kiểm authorization. Nó **không chứng minh Bearer token parser hoặc HTTP introspection đã được gọi**.

### 36.2. Vì sao `@WithMockUser` không đủ?

`@WithMockUser` có thể hữu ích cho method security, nhưng không đại diện cho Bearer token acquisition từ HTTP request và không kiểm AS integration. Dùng test phù hợp từng layer.

## 37. Integration test với mock AS: kiểm filter thật

Để kiểm filter failure, gửi **raw synthetic Bearer token** tới RS và dùng một mock HTTP introspection endpoint (WireMock, MockWebServer hoặc tương đương).

### 37.1. Test case: `active=false`

```text
Given:
    RS introspection endpoint = test mock AS URL
    RS configured with test introspection client credential
    Mock AS returns HTTP 200 {"active":false}

When:
    GET /api/tasks/me
    Authorization: Bearer synthetic-bearer-T

Then:
    RS denies request (typically 401)
    Controller method is NOT called
    AS received authenticated POST introspection
    No raw token appears in application/AS test logs
```

### 37.2. Test case: active true, wrong audience

```text
Mock AS response:
    HTTP 200
    {"active":true,"aud":"https://billing-api.example.com",
     "scope":"tasks:read","sub":"user-test"}

Expected:
    Tasks RS denies because exact expected audience is absent
```

Test này quan trọng vì `active=true` của AS **không thay** resource binding.

### 37.3. Test case: AS caller credentials sai

```text
Mock AS returns HTTP 401 (Basic RS credentials rejected)

Expected:
    no authenticated principal
    controller NOT invoked
    outcome classified as introspection caller auth failure
    no raw secret/token in logs
    outward HTTP status according to explicit safe mapping
```

Không assert bắt buộc "AS 401 → RS 401" vì đó là hai lớp errors khác nhau. Tùy handler, map infra error có thể là 500/503; cần thiết kế contract rõ và kiểm theo yêu cầu.

### 37.4. Test case: AS timeout

```text
Mock AS delays response beyond configured read timeout.

Expected:
    bounded wait
    no authentication on cache miss
    circuit breaker/retry policy behaves as configured
    safe dependency failure response
    no negative-cache entry incorrectly marked confirmed inactive
```

### 37.5. Test lỗi header syntax thật

Gửi raw malformed `Authorization` header để kiểm resolver. Không dùng `opaqueToken()` test postprocessor vì helper bypass phần parsing cần test.

## 38. Ma trận kiểm thử filter failure: 72 trường hợp

Ma trận chia theo **stage**, để test không nhầm AS token state với HTTP transport/authorization.

| # | Stage | Tình huống | Kỳ vọng |
|---|---|---|---|
| 1 | Chain | Protected route match đúng API chain. | Bearer processing/authorization hoạt động. |
| 2 | Chain | Fallback `/**` có `@Order` trước API chain. | Test phát hiện selection sai. |
| 3 | Chain | Route `/v2/tasks` không match `/api/**`. | Fallback deny, không public. |
| 4 | Chain | Broad `permitAll("/api/**")` trước rule scope. | Negative test thất bại nếu request được permit. |
| 5 | Chain | Request HTTP method chưa khai báo. | Default deny. |
| 6 | Chain | Trailing slash/path normalization khác dự kiến. | Không bypass security matcher. |
| 7 | Chain | Reverse proxy rewrite route. | Policy áp đúng path tại RS. |
| 8 | Chain | Public health có token absent. | Permitted đúng route/method. |
| 9 | Chain | Public health có invalid Bearer header. | Kiểm behavior thực của Bearer filter trong chain. |
| 10 | Chain | Direct backend bypass gateway. | Network/auth boundaries chặn bypass. |
| 11 | Resolver | Không có Authorization header. | Protected route 401, không introspect. |
| 12 | Resolver | Header `Authorization: Basic ...`. | Không coi Basic như Bearer. |
| 13 | Resolver | Header `Authorization: Bearer` rỗng. | Reject theo parser/entrypoint. |
| 14 | Resolver | Header Bearer chứa whitespace không hợp lệ. | Reject malformed request/token. |
| 15 | Resolver | Duplicate Authorization headers. | Không chọn credential mơ hồ tùy tiện. |
| 16 | Resolver | Header Bearer có token rất dài. | Bound size; edge/RS reject an toàn. |
| 17 | Resolver | Client gửi token trong URL query. | Không bật query fallback; logs không chứa secret. |
| 18 | Resolver | Header Bearer và query `access_token` cùng tồn tại. | Transport policy xử lý rõ, không silent override. |
| 19 | Resolver | Proxy strip Authorization. | RS từ chối; không fail open. |
| 20 | Resolver | CORS preflight OPTIONS không có token. | CORS xử lý đúng, không public mọi methods. |
| 21 | AS | AS HTTP 200 `active=false`. | Token invalid, protected route denied. |
| 22 | AS | AS HTTP 200 `active=true`, metadata hợp lệ. | Tiếp tục resource authorization. |
| 23 | AS | AS HTTP 200 `"active":"true"`. | Reject malformed schema. |
| 24 | AS | AS HTTP 200 thiếu `active`. | Reject, không default true. |
| 25 | AS | AS trả HTML login page với HTTP 200. | Không authenticated principal. |
| 26 | AS | AS HTTP 401 vì RS secret sai. | Caller-auth dependency failure; fail closed. |
| 27 | AS | AS HTTP 403 vì RS không được phép. | Fail closed, không gán token inactive chắc chắn. |
| 28 | AS | AS HTTP 500. | Fail closed, classify dependency. |
| 29 | AS | AS HTTP 502 từ gateway. | Fail closed, classify dependency/protocol. |
| 30 | AS | TCP connect refused. | Fail closed, bounded timeout/retries. |
| 31 | AS | TLS cert expired. | Fail closed, không trust-all. |
| 32 | AS | TLS hostname mismatch. | Fail closed, không disable verification. |
| 33 | AS | AS connection/read timeout. | Fail closed, không negative-cache outage như inactive. |
| 34 | AS | AS returns malformed JSON. | Fail closed, protocol error. |
| 35 | AS | AS active false do unknown token. | Không lộ token existence details. |
| 36 | AS | AS active false do revoked token. | 401; monitor revocation SLO. |
| 37 | AS | AS active false do expired token. | 401; Client lifecycle handling. |
| 38 | AS | AS active false do caller policy. | Không trả user metadata. |
| 39 | Trust | Active token aud Billing được gửi Tasks. | Reject wrong audience. |
| 40 | Trust | Audience có prefix giả `.attacker.test`. | Exact match reject. |
| 41 | Trust | Audience missing theo contract bắt buộc. | Reject hoặc verified binding tương đương. |
| 42 | Trust | Issuer không thuộc trusted AS policy. | Reject. |
| 43 | Trust | Introspection endpoint lấy từ request header. | Block SSRF/exfiltration. |
| 44 | Trust | Access token từ issuer B thử AS-A. | Không gửi token tùy tiện/sai trust. |
| 45 | Trust | Refresh token dùng làm access token tại RS. | Reject token-type confusion. |
| 46 | Trust | ID token được trình cho Resource Server. | Không coi là access token. |
| 47 | Trust | Token exp đã qua, cache active. | Reject expired. |
| 48 | Trust | DPoP-bound token thiếu key proof. | Reject theo sender constraint. |
| 49 | Trust | mTLS-bound token thiếu certificate binding. | Reject theo profile. |
| 50 | Scope | Token có `tasks:read` gọi GET. | Authz có thể permit sau object policy. |
| 51 | Scope | Token chỉ có `tasks:read` gọi DELETE. | 403 insufficient_scope. |
| 52 | Scope | Scope `tasks:read-all` không phải `tasks:read`. | Không substring match. |
| 53 | Scope | Spring rule dùng `hasRole` nhầm thay authority. | Test phát hiện wrong mapping. |
| 54 | Object | Scope đúng nhưng task của tenant khác. | 403/safe 404, không leak data. |
| 55 | Object | Client Credentials token bị nhầm làm user. | Domain policy reject. |
| 56 | Cache | Verified positive entry còn TTL. | Có thể dùng nếu metadata/context policy đúng. |
| 57 | Cache | Expired positive entry và AS outage. | Không permit stale entry. |
| 58 | Cache | Positive TTL vượt token exp. | Test phát hiện kéo dài validity. |
| 59 | Cache | Positive TTL vượt revocation SLO. | SLO test fail. |
| 60 | Cache | Negative cache confirmed active false. | Bounded TTL/cardinality. |
| 61 | Cache | AS timeout bị negative-cache như false. | Test fail, phải tách dependency outcome. |
| 62 | Cache | Stale write active true sau revoke event. | Version/tombstone/fencing ngăn. |
| 63 | Cache | Cache key thiếu issuer/recipient. | Test isolation fail, không share metadata. |
| 64 | Cache | Flood random bearer tokens. | Rate limit/cache admission chống memory DoS. |
| 65 | Client | Client refresh 20 requests đồng thời. | Single-flight / no reuse storm. |
| 66 | Client | Client retry cùng inactive token vô hạn. | Bounded retries hoặc reauthorization. |
| 67 | Client | Client refresh sau 403 insufficient_scope. | Không tự tăng scope/refresh storm. |
| 68 | Client | Client refresh sau RS 503 AS outage. | Backoff, không spam AS. |
| 69 | Observability | Logs chứa raw Authorization/Basic credential. | Redaction/security test fail. |
| 70 | Observability | Error body lộ token owner/revocation reason. | Public response sanitized. |
| 71 | Test | MockMvc `opaqueToken()` pass nhưng AS trả inactive. | Bắt buộc integration test thực Bearer/introspection. |
| 72 | E2E | Issue → active → revoke → RS reject đa region. | Đạt expiration/revocation SLO, không bypass. |

### 38.1. Các assertions quan trọng hơn HTTP status

Một test đúng nên kiểm thêm:

- Controller có được gọi hoặc tạo side effect không.
- Chain nào match trước.
- Resolver có thực sự thấy Bearer header không.
- Introspection có được gọi, hoặc cache hit thật không.
- AS response/status class được phân loại đúng không.
- Principal và authorities có được tạo theo verified metadata không.
- Audience/tenant/object permission có bị bỏ qua không.
- Token và secret có bị ghi log không.

Chỉ assert `401` chưa đủ: 401 có thể đến từ gateway, caller credential sai hoặc Bearer token invalid.

### 38.2. Synthetic tokens để tránh tạo sự cố test

Dùng token giả:

```text
SYNTHETIC_BEARER_TOKEN_FOR_TEST_ONLY_001
```

Mock AS test có thể chấp nhận chuỗi này, nhưng production AS không được cấp quyền cho nó. Không dùng live token vào CI artifacts hoặc debugging screenshot.

## 39. Case study A — “Mọi token đều invalid” sau secret rotation

### 39.1. Bối cảnh

Một AS rotate credential của `tasks-rs`. Kubernetes pods cũ vẫn dùng secret đã thu hồi khi gọi introspection.

### 39.2. Triệu chứng

- RS protected API thất bại.
- AS logs cho thấy HTTP 401 với caller `tasks-rs`.
- Metrics của ứng dụng gắn nhầm tất cả vào `INVALID_TOKEN`.
- User bị yêu cầu login lại, nhưng token thật chưa chắc invalid.

### 39.3. Nguyên nhân gốc

**RS introspection caller authentication failure**, không phải `active=false` do token.

### 39.4. Khắc phục

- Kiểm secret source/rotation/rollout và thời điểm AS chuyển đổi.
- Không tắt filter hoặc cấp temporary guest quyền.
- Chạy synthetic introspection smoke test sau rollout.
- Tách metric `CALLER_AUTH_FAILURE` và confirmed inactive.
- Kiểm backups/logs không chứa old/new Client secret.

### 39.5. Bài học

**HTTP 401 của AS** và **HTTP 401 của RS** là hai vấn đề có thể hoàn toàn khác nhau.

## 40. Case study B — Gateway không forward Bearer header

### 40.1. Bối cảnh

Client có token hợp lệ nhưng một ingress mới không chuyển tiếp `Authorization`.

### 40.2. Triệu chứng

- Client trace thấy `Authorization: Bearer T` đã được gửi.
- RS metrics không có introspection call.
- Backend thấy header presence flag false.
- Protected route trả 401.

### 40.3. Root cause

**Credential transport bị mất** trước khi đến Bearer filter.

### 40.4. Sửa thiết kế

- Sửa ingress/proxy allowlist và auth header forwarding.
- Dùng HTTPS và không log raw header.
- Test direct vs ingress path với synthetic token.
- Không chuyển sang `?access_token=T` vì dễ bị lộ ở URL/access logs.

### 40.5. Bài học

Không nên debug AS token issuance khi **AS chưa từng được RS gọi**.

## 41. Case study C — Filter chain sai thứ tự trả 302 login

### 41.1. Bối cảnh

Ứng dụng vừa có browser login, vừa có REST API. Một fallback form-login chain `/**` đặt trước API chain.

### 41.2. Triệu chứng

Client gọi `/api/tasks` không token, thay vì `401 Bearer` lại nhận `302 Location: /login`; khi có token, opaque introspection không được gọi.

### 41.3. Nguyên nhân

`FilterChainProxy` chọn chain match đầu tiên; API chain không đến lượt.

### 41.4. Khắc phục

Sửa `securityMatcher`/`@Order` và dùng fallback default deny; tách session/CSRF cho browser routes. Thêm test xác nhận API selected chain/WWW-Authenticate challenge.

## 42. Case study D — Introspection active nhưng sai audience

### 42.1. Bối cảnh

Một Client gửi Billing token tới Tasks API. AS trả active true vì token hợp lệ cho Billing.

### 42.2. Lỗ hổng

RS chỉ kiểm `active=true` và một rule `authenticated()` chung, không kiểm audience.

### 42.3. Hậu quả

Nếu business authorization yếu, bearer token từ một resource có thể bị lạm dụng tại resource khác.

### 42.4. Sửa

Kiểm **exact audience** bằng trusted metadata trong introspector/authorization policy, scope và object/tenant. Mỗi resource có expected audience rõ, không sử dụng prefix so sánh.

### 42.5. Bài học

Một token có thể **active ở AS** nhưng **không hợp lệ cho API này**.

## 43. Case study E — Timeout bị negative-cache như token revoked

### 43.1. Bối cảnh

Một custom introspector có logic:

```text
catch all exceptions:
    negativeCache.put(token, "inactive", ttl=15min)
    return invalid_token
```

AS outage 25 giây, nhưng sau khi phục hồi, nhiều Client vẫn 401 tới 15 phút.

### 43.2. Tác động

- Lỗi kéo dài sau khi AS phục hồi.
- Dashboard kết luận sai “revocation spike”.
- Client refresh storm làm tăng tải AS.
- Operator có thể bị cám dỗ `permitAll` để giữ uptime.

### 43.3. Sửa

Chỉ negative-cache **confirmed inactive** từ AS theo TTL bounded; không negative-cache timeout/5xx/RS caller auth failure. Phân loại dependency events và thêm bounded retry/backoff.

## 44. Case study F — Revoke token nhưng stale cache ghi lại active

### 44.1. Bối cảnh

Token T bị lộ. AS revoke T lúc 10:00:04. RS đang introspect trước đó và một kết quả active=true cũ trả về sau invalidation.

### 44.2. Hậu quả

Một RS node lại cache `active=true`, tiếp tục nhận token bị thu hồi, khiến revocation SLO bị vi phạm.

### 44.3. Sửa

CAS/version/tombstone hoặc fencing cho cache writes, TTL bounded và authoritative AS state/replica consistency. Test nhiều nodes/regions và đo **commit → last RS denial**.

### 44.4. Bài học

Sửa lỗi filter không chỉ là đổi handler; **trạng thái xác minh được cache** cũng là security boundary.

## 45. Runbook — Điều tra một đợt tăng 401/403 tại Resource Server

### Bước 1 — Thu thông tin tối thiểu

Ghi thời gian, region, route template, request ID, HTTP status và issuer partition; **không yêu cầu người dùng gửi raw token vào ticket**.

### Bước 2 — Xác định response emitter

Kiểm edge/WAF/gateway có trả response trước Spring không. Dùng correlation ID để ghép gateway→RS→AS.

### Bước 3 — Kiểm filter chain selection

Xác minh API route match đúng `SecurityFilterChain`, `@Order`, `securityMatcher` và rule `authorizeHttpRequests`. Kiểm fallback deny.

### Bước 4 — Kiểm bearer presence/parser

Kiểm RS có thấy header hay không qua boolean presence flag; xác định malformed/multiple methods/header-size issues mà không log token.

### Bước 5 — Kiểm introspection status

Nếu có call đến AS, phân biệt chính xác:

```text
HTTP 200, active=false  -> confirmed inactive
HTTP 200, active=true   -> kiểm metadata/authorization tiếp
AS HTTP 401/403          -> caller authentication/authorization issue
AS 5xx/timeout/TLS       -> dependency/transport failure
JSON malformed           -> protocol/integration failure
```

### Bước 6 — Kiểm resource policy

Nếu token active, kiểm exact audience/issuer/token type/expiration, `SCOPE_` mapping và ownership/tenant authorization. Đừng gán mọi 403 cho Bearer parsing.

### Bước 7 — Kiểm cache và revoke lag

Xác định cache hit/miss, TTL, exp, invalidation, issuer/recipient isolation và AS revoke timeline. Test stale write race/replication delay khi có nghi vấn.

### Bước 8 — Kiểm thay đổi gần đây

Xem deployment revision, AS endpoint/secret rotation, ConfigData/profiles/env overrides, gateway header forwarding, security chain order và changes ở domain roles.

### Bước 9 — Khống chế an toàn

Nếu AS không thể xác minh và không có verified cache còn hạn, **fail closed**. Không tắt TLS verification, không chuyển query token, không đổi `anyRequest().permitAll()`. Áp rate limit/circuit breaker/roll back theo quy trình.

### Bước 10 — Xác minh khôi phục

Chạy synthetic requests: no token, inactive, active đúng scope/aud, wrong aud, missing scope, AS error. Kiểm controller side effects, metrics và Bearer challenge.

### Bước 11 — Đánh giá privacy/incident

Nếu có token/secret lọt logs hoặc URL, áp incident policy: hạn truy cập, revoke/rotate credential bị lộ, kiểm RS cache và vendor retention. Không khẳng định xóa hoàn toàn khỏi backups nếu chưa xác minh.

### Bước 12 — Postmortem

Ghi root cause theo **stage**, impact, timeline, controls không hoạt động, revocation SLO, test hồi quy và owner. Không trộn symptom HTTP 401 với nguyên nhân AS token revoked nếu không có bằng chứng.

## 46. Checklist review dành riêng cho Bearer token filter

1. Tất cả protected routes có match đúng Spring `SecurityFilterChain` không?
2. Có fallback deny cho request ngoài `securityMatcher` không?
3. `@Order` của multiple chains có chặn/che API chain không?
4. `BearerTokenAuthenticationFilter` được resource-server DSL cấu hình đúng không?
5. RS có chấp nhận Bearer token ở **Authorization header** theo policy không?
6. Có ngăn arbitrary token transport trong path/query không?
7. Malformed/multiple Bearer methods bị reject thay vì chọn tùy tiện không?
8. Gateway có forward header đúng qua TLS và không log raw value không?
9. Không token protected route có trả 401/challenge phù hợp không?
10. Token `active=false` có luôn bị reject mà không tạo principal không?
11. AS HTTP 401 caller auth có được phân loại khác inactive token không?
12. AS timeout/TLS/5xx có fail closed và bounded retries không?
13. Malformed introspection JSON có bị reject không?
14. Exception mapping có tránh `catch(Exception) → allow` không?
15. Entry point và access-denied handler có giữ 401/403 semantics không?
16. Có exact `aud` validation hoặc resource binding tương đương không?
17. Issuer/trust domain, type, `exp`, sender binding được kiểm theo contract không?
18. Scope được map `SCOPE_` và exact authorities không?
19. Business object/tenant authorization vẫn hoạt động không?
20. CORS preflight có được xử lý đúng mà không mở tất cả routes không?
21. CSRF được thiết kế theo Bearer-only vs cookie-based BFF không?
22. Positive cache TTL có tuân token expiry/revoke SLO không?
23. Negative cache chỉ nhận confirmed inactive, bounded cardinality không?
24. Cache keys có protected digest/issuer/recipient/tenant isolation không?
25. Invalidation có chống in-flight stale write sau revoke không?
26. Logs/metrics không chứa raw token, secret, PII và high-cardinality identifiers không?
27. Có phân biệt response do AS, RS và edge phát sinh không?
28. Có MockMvc authorization tests **và** integration tests qua mock AS không?
29. Có test multi-region AS revoke → RS reject đúng SLO không?
30. Có runbook sửa dependency/config mà không bật fail-open không?

## 47. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Sửa thế nào |
|---|---|---|
| “Mọi 401 đều do token bị revoke.” | Bỏ sót missing header, wrong chain, AS secret lỗi. | Tách stages và status source. |
| “HTTP 200 introspection nghĩa token active.” | Có thể cấp quyền cho `active=false`. | Kiểm Boolean `active`. |
| “AS timeout = active=false.” | Log/cache sai; Client retry vô ích. | Classify dependency failure. |
| “Token active thì có quyền với mọi API.” | Audience/scope/object bypass. | Issuer/aud/scope/object checks. |
| “No token là Bearer filter parse error.” | Debug nhầm stack. | Hiểu absence vs malformed. |
| “403 luôn do Bearer token parser.” | Bỏ sót CSRF, method/domain authorization. | Xác định stage thực. |
| “Rule `permitAll` loại Bearer filter.” | Invalid token trên public route có thể vẫn fail auth. | Tách chain nếu cần. |
| “Custom `@ControllerAdvice` bắt mọi security exception.” | Filter failures có thể xử lý trước MVC. | Custom entrypoint/handler đúng điểm. |
| “Dùng `hasRole` cho scope OAuth.” | Authority mapping sai. | `hasAuthority("SCOPE_...")`. |
| “Thêm YAML cache TTL là cache hoạt động.” | Không có implementation hoặc TTL sai. | Bind/wire/test cache decorator. |
| “Cache AS timeout thành invalid để giảm tải.” | Token hợp lệ tiếp tục bị 401 sau outage. | Only confirmed inactive for negative cache. |
| “Revoke AS lập tức ở mọi RS.” | Cache/replica staleness làm token sống thêm. | TTL/invalidation/SLO tests. |
| “Chỉ xóa Redis key khi revoke là đủ.” | Stale in-flight write có thể hồi sinh token. | Version/tombstone/CAS. |
| “Query Bearer chữa được CORS/header forwarding.” | URL token leakage và credential theft. | Fix transport/architecture. |
| “Bật DEBUG/TRACE là không có rủi ro.” | Secret/token leak trong logs/collector. | Redaction, allowlist, hạn quyền. |
| “DPoP-bound token chỉ cần `active=true`.” | Missing proof/key binding. | Validate sender constraints. |
| “MockMvc `opaqueToken()` chứng minh AS introspection.” | Test bỏ qua network/AS response. | Integration test với raw Bearer. |
| “Không có fallback chain vẫn an toàn.” | Routes ngoài matchers có thể không được bảo vệ. | Default deny/fallback. |
| “`sub` hoặc `client_id` đủ để kiểm quyền object.” | BOLA/tenant leakage. | Domain authorization. |
| “Xóa access token khỏi browser đã thu hồi token.” | AS vẫn có thể active. | AS revoke + RS propagation policy. |

## 48. Câu hỏi tự kiểm tra

**1.** Client gửi GET tới protected API không có Bearer token. `BearerTokenAuthenticationFilter` bắt buộc ném `invalid_token` ngay không?  
**Trả lời:** Không. Khi không tìm thấy Bearer token, filter thường chuyển tiếp; authorization của protected route dẫn đến authentication entry point/401.

**2.** `Authorization: Bearer token with spaces` có thể là loại lỗi gì?  
**Trả lời:** Malformed Bearer transport; có thể thành `invalid_request` hoặc token parsing/authentication failure tùy resolver/config. Kiểm resolver trước khi debug AS.

**3.** AS trả HTTP 200, body `{"active":false}`. Token có hợp lệ không?  
**Trả lời:** Không được AS xác nhận active; RS phải từ chối và không tạo authenticated principal.

**4.** `active=false` có chứng minh token bị admin revoke không?  
**Trả lời:** Không. Nó có thể unknown, expired, inactive theo grant/policy hoặc không được tiết lộ.

**5.** AS trả HTTP 401 cho RS introspection client. Điều đó chứng minh access token invalid không?  
**Trả lời:** Không. Có thể RS client-id/secret/permission sai; không có token-state evidence đáng tin.

**6.** Token active có `scope=tasks:read` nhưng DELETE cần `tasks:delete`. Thất bại ở đâu?  
**Trả lời:** Authorization layer, thường HTTP 403, không phải Bearer token parsing.

**7.** Token active đúng scope nhưng audience Billing gửi tới Tasks. Có được nhận không?  
**Trả lời:** Không. Tasks cần exact expected audience hoặc trusted resource binding tương đương.

**8.** Khi gateway xóa Authorization header, RS thường thấy gì?  
**Trả lời:** Không có Bearer token; protected route có thể 401 dù Client ban đầu đã gửi header.

**9.** `securityMatcher` và `requestMatchers` khác nhau thế nào?  
**Trả lời:** Cái đầu chọn filter chain; cái sau đặt authorization rules bên trong chain đã chọn.

**10.** Nếu fallback chain `/**` có thứ tự trước API chain, hậu quả?  
**Trả lời:** API chain có thể không được chọn; request chạy sai authentication policy hoặc bị redirect/deny nhầm.

**11.** Vì sao `AuthenticationEntryPoint` khác `AccessDeniedHandler`?  
**Trả lời:** Entry point phục vụ authentication requirement/failure; access denied handler xử lý authenticated request thiếu authorization theo policy.

**12.** Có phải mọi Spring filter exception đều do `ExceptionTranslationFilter` bắt?  
**Trả lời:** Không. Bearer filter có failure handling của chính nó; một số runtime/dependency errors đi đường khác.

**13.** Khi AS timeout và không có cached verified token state, RS có thể cho request chạy để giữ uptime không?  
**Trả lời:** Không. Phải fail closed.

**14.** AS HTTP 500 có nên negative-cache như `active=false` 10 phút?  
**Trả lời:** Không. Đó là dependency error, không phải confirmed token inactive.

**15.** Positive cache cần giới hạn bởi những yếu tố nào?  
**Trả lời:** Remaining `exp`, policy TTL và revocation staleness budget; còn phải xử lý invalidation races.

**16.** Vì sao xóa cache key khi revoke chưa đủ?  
**Trả lời:** In-flight introspection cũ có thể ghi lại active=true sau khi xóa; dùng version/tombstone/fencing.

**17.** Có nên log raw `Authorization` header để biết token sai gì không?  
**Trả lời:** Không. Raw Bearer token là credential; dùng outcome class, request ID, protected forensic fingerprint nếu thật sự cần.

**18.** CORS preflight OPTIONS bị 401 có chứng minh access token GET invalid không?  
**Trả lời:** Không. Preflight thường không mang Bearer token; cần kiểm CORS/filter order.

**19.** CSRF 403 trong browser app có nhất thiết là insufficient scope không?  
**Trả lời:** Không. CSRF là request forgery policy, khác OAuth scope authorization.

**20.** DPoP-bound access token được AS introspect active true thì có cần proof nữa không?  
**Trả lời:** Có. RS phải xác minh DPoP proof/key binding theo profile; tương tự với mTLS-bound token.

**21.** Test `opaqueToken()` trong MockMvc có chứng minh HTTP introspection thật không?  
**Trả lời:** Không. Helper tiêm authentication giả lập. Cần integration test với raw Bearer header và AS stub.

**22.** Client thấy 403 insufficient_scope có nên refresh 100 lần để lấy scope cao hơn?  
**Trả lời:** Không. Refresh cùng grant không tự tăng scope; cần authorization/policy đúng.

**23.** Client thấy 503 vì AS outage có nên refresh liên tục không?  
**Trả lời:** Không. Dùng backoff/retry budget, tránh gây thêm tải AS.

**24.** Trong một đợt tăng 401, dấu hiệu nào giúp phân biệt "header thiếu" với "AS trả inactive"?  
**Trả lời:** Bearer-present flag, filter stage và số introspection calls. Thiếu header thường không gọi AS; inactive có AS response chính thức.

**25.** Điều quan trọng nhất khi phân tích Bearer filter failure?  
**Trả lời:** **Xác định lỗi phát sinh ở transport/filter, AS token state, dependency, resource authorization hay business policy; giữ fail closed và không kết luận từ HTTP status đơn lẻ.**

## 49. Bài thực hành theo nhóm

### 49.1. Bài A — Điều tra 401 không có token

Cho RS có protected `GET /api/tasks/me`. Gửi request không header và một request có header bị proxy xóa. Xác minh AS không được gọi, Bearer challenge đúng và logs chỉ ghi presence flag.

### 49.2. Bài B — Malformed header vs inactive token

Gửi header `Bearer token with spaces`, so sánh với header hợp lệ chứa synthetic token mà mock AS trả `active=false`. Kiểm hai failure stages, AS request count và HTTP response.

### 49.3. Bài C — AS caller-auth failure

Cho mock AS trả HTTP 401 do RS credential sai. Assert controller không chạy, metrics nhóm `CALLER_AUTH_FAILURE` và không ai gán lỗi là "all tokens revoked".

### 49.4. Bài D — Authorization 403 sau authentication thành công

Mock AS trả `active=true`, aud Tasks, scope `tasks:read`. Gửi DELETE cần `tasks:delete`. Assert 403 và controller chưa thực thi side effect.

### 49.5. Bài E — Fail closed AS outage

Cho AS timeout/HTTP 500, cache miss; verify bounded latency, không principal, không fallback `permitAll`. Nếu thiết kế có cached positive result, test chính xác TTL/expiry.

### 49.6. Bài F — Revocation và stale writes

Issue synthetic token, introspect active, revoke tại AS, cho in-flight old active response về sau invalidation. Chứng minh cache version/tombstone ngăn stale result hồi sinh.

### 49.7. Bài G — Multi-chain matcher

Cố tình đặt fallback `/**` trước API chain rồi quan sát HTTP 302/403/401 khác expected. Sửa `@Order` và bổ sung regression test.

### 49.8. Bài H — Privacy-safe incident triage

Tạo security log với request ID, route, selected chain, AS status, outcome class và latency. Kiểm raw token/Client secret không xuất hiện trong log, traces, HAR đã chia sẻ hoặc dashboard.

## 50. Tài liệu tham khảo

- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Authorization header, Bearer `invalid_request`/`invalid_token`/`insufficient_scope`, status/challenge và rủi ro token trong URI.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, metadata, caller authentication/authorization và privacy/token-existence considerations.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Client/AS/RS, access/refresh tokens, grants và Client authentication.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token/grant revocation và quan hệ với trạng thái active.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): bearer leakage, sender constraint, refresh rotation và security considerations hiện đại.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience scoping giúp chống token substitution.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT validation và sự khác nhau với opaque introspection.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-bound access tokens và proof/replay validation.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS Client authentication/sender binding.
- [Spring Security Reference — Servlet OAuth2 Resource Server / Bearer Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html): bearer token extraction và customization.
- [Spring Security Reference — Servlet OAuth2 Resource Server / Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection, principal, authorities và custom introspector.
- [Spring Security Reference — Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html): `DelegatingFilterProxy`, `FilterChainProxy`, `SecurityFilterChain` và filter selection.
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): authorization matchers, fallback/default-deny.
- [Spring Security Reference — Exception Handling](https://docs.spring.io/spring-security/reference/servlet/architecture.html): `ExceptionTranslationFilter` và mối quan hệ authentication/authorization.
- [Spring Security Reference — Servlet Security Testing](https://docs.spring.io/spring-security/reference/servlet/test/index.html): MockMvc security tests và resource-server helpers.
- [Spring Boot Reference — Spring Security](https://docs.spring.io/spring-boot/reference/web/spring-security.html): resource-server auto-configuration và external configuration tương ứng version.

**Kết luận:** **Phân tích filter failure** trong hệ thống opaque OAuth 2.0 không dừng ở việc nhìn HTTP `401`/`403`. Phải lần theo **proxy → SecurityFilterChain → BearerTokenResolver → AuthenticationManager/OpaqueTokenIntrospector → AS → authorities → object authorization** để xác định đúng nguồn lỗi. `active=false` là **AS xác nhận token không hoạt động**; AS HTTP 401 vì RS credential sai, timeout/5xx hoặc response malformed là **không thể xác minh**; token active nhưng sai audience/scope/tenant là **validation/authorization denial**. Cách thiết kế an toàn là **fail closed**, giữ đúng Bearer error semantics, không để chain/matcher bypass, chống token leakage, giới hạn caching/revocation staleness và có **integration tests kiểm raw Bearer + introspection thực** cùng observability được phân quyền. Khi đó một request bị từ chối vừa bảo vệ dữ liệu, vừa cung cấp đủ bằng chứng để tìm đúng nguyên nhân mà không mở thêm lỗ hổng.
