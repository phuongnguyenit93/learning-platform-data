# Xử lý inactive token trong OpaqueTokenIntrospector của Spring Security

## 1. Tình huống: một opaque access token bị từ chối

Giả sử ứng dụng **Tasks API** đang chạy bằng Spring Boot và Spring Security, được cấu hình như **OAuth 2.0 Resource Server (RS)**. Một Client gọi API:

```http
GET /api/tasks/42 HTTP/1.1
Host: tasks-api.example.com
Authorization: Bearer opq_DEMO_ACCESS_TOKEN
```

RS không thể tự đọc quyền từ chuỗi opaque token. Nó gửi token tới **Authorization Server (AS)** qua **introspection endpoint** theo RFC 7662:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <rs-client-credential>
Content-Type: application/x-www-form-urlencoded

token=opq_DEMO_ACCESS_TOKEN&token_type_hint=access_token
```

AS trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": false
}
```

Điều này có nghĩa **AS không xác nhận token đang hoạt động đối với bên introspect**, theo policy của AS. RS phải **không cấp một authenticated principal** cho request dựa trên token ấy và **không cho request vào business API**. Với Spring Security, `OpaqueTokenIntrospector` là ranh giới chuyển kết quả xác minh thành một principal hoặc lỗi xác thực.

Trường hợp này dễ bị xử lý sai theo ba cách:

1. Thấy HTTP 200 từ `/introspect` và coi là xác thực thành công, dù JSON ghi `active=false`.
2. Thấy `active=false` rồi khẳng định chắc chắn “token bị thu hồi”, trong khi nó có thể hết hạn, không tồn tại, không đúng loại hoặc AS không tiết lộ thông tin cho caller.
3. Gộp **AS timeout/HTTP 5xx hoặc credential introspection RS sai** thành “token inactive”, khiến vận hành không phát hiện AS lỗi — hoặc tệ hơn, bỏ qua xác thực khi AS không sẵn sàng.

**Đây là bài học về xử lý token không được AS xác nhận hoạt động**, không phải bài hướng dẫn “đổi false thành true”.

Bài thuộc chương **OpaqueTokenIntrospector**, đề mục **Xử lý inactive token**, trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Module nghiên cứu opaque access token của OAuth 2.0, so sánh JWT, xác minh bằng introspection, quản lý scope/audience/expiration/revocation, caching và khả năng chịu lỗi.

> **Nguyên tắc bảo mật:** Chỉ cấp quyền từ **bằng chứng token hợp lệ và đủ quyền**. `active=false` → từ chối; không xác minh được do AS lỗi → cũng không cấp quyền, nhưng phải ghi nhận là **dependency/verification failure**, không phải kết luận token đã revoked.

## 2. Mục tiêu học tập

Sau khi học, người đọc có thể:

1. Giải thích ý nghĩa chính xác của `active` trong RFC 7662.
2. Phân biệt **inactive**, **active nhưng sai audience/scope** và **không xác minh được vì lỗi hạ tầng**.
3. Hiểu vị trí `OpaqueTokenIntrospector` trong Spring Security Servlet Resource Server.
4. Cấu hình Spring Boot 3.x / Spring Security 6.x để từ chối opaque token inactive.
5. Phân biệt lỗi token như `BadOpaqueTokenException` với lỗi không thể hoàn thành introspection ở mức thiết kế.
6. Biết khi nào trả `401`, `403` hoặc cân nhắc `503` qua custom error handling.
7. Thiết kế custom introspector/decorator **không cấp principal giả** khi AS trả `active=false`.
8. Quản lý positive/negative cache, revocation SLO và chống stale data.
9. Đảm bảo validation issuer, audience, token type, expiration, scope, tenant và object permissions.
10. Kiểm thử tình huống inactive, malformed response, lỗi RS credential, AS outage và token bị thu hồi.
11. Ghi telemetry/forensic an toàn, tránh lộ bearer token.
12. Có runbook xử lý các sự cố authentication liên quan introspection.

**Phạm vi phiên bản minh họa:** Spring Boot 3.x, Spring Security 6.x, ứng dụng **Servlet/MVC**. Tên lớp/constructor có thể được thay thế hoặc deprecated trong các phiên bản mới; hãy đối chiếu tài liệu của đúng phiên bản dự án trước khi copy code. Với WebFlux, dùng reactive counterpart và `SecurityWebFilterChain` thay vì nguyên cấu hình `HttpSecurity`.

## 3. Phân biệt bốn câu hỏi độc lập

Một quyết định bảo vệ API thường phải trả lời **bốn câu hỏi khác nhau**:

| Câu hỏi | Ví dụ | Cơ chế |
|---|---|---|
| **Có credential không?** | Header `Authorization: Bearer T` tồn tại? | Bearer token resolver/filter. |
| **Token có hợp lệ về trạng thái không?** | AS trả `active=true`? | `OpaqueTokenIntrospector`/AS. |
| **Token có quyền đối với API này không?** | Đúng issuer, audience, scope, loại token, expiry? | Verified metadata + resource policy. |
| **Chủ thể có quyền đối với đối tượng này không?** | User 42 được xem `task-88` của tenant A? | Domain authorization/BOLA protection. |

**`active=true`** chỉ trả lời một phần câu hỏi thứ hai, theo chính sách AS và caller. **`active=false`** khiến request không vượt qua bước xác thực. Còn `active=true` **không** cho phép bỏ qua audience, scope và object-level authorization.

### 3.1. Ví dụ token active nhưng không được phép

```json
{
  "active": true,
  "aud": "https://billing-api.example.com",
  "scope": "billing:read",
  "sub": "user-42"
}
```

Nếu Tasks API nhận token này, **Tasks vẫn phải từ chối** vì sai audience. Từ chối đó không nhất thiết có nghĩa AS ghi token inactive.

### 3.2. Ví dụ token active, audience đúng nhưng scope thiếu

```json
{
  "active": true,
  "aud": "https://tasks-api.example.com",
  "scope": "tasks:read",
  "sub": "user-42"
}
```

Nếu gọi `DELETE /api/tasks/42` cần `tasks:delete`, request thường nhận **403 insufficient_scope**. Không sửa code bằng cách ghi đè `active=false` cho mọi lỗi authorization.

## 4. `active` của RFC 7662 có nghĩa gì?

Theo **RFC 7662**, introspection response có trường `active` kiểu **Boolean**, chỉ ra AS có xem token đang hoạt động hay không.

Ví dụ active:

```json
{
  "active": true,
  "scope": "tasks:read",
  "client_id": "tasks-web",
  "sub": "user-42",
  "token_type": "Bearer",
  "exp": 1893456000,
  "iss": "https://auth.example.com",
  "aud": "https://tasks-api.example.com"
}
```

Ví dụ inactive:

```json
{
  "active": false
}
```

**Không suy từ HTTP status 200 rằng token active.** HTTP 200 chỉ có nghĩa AS xử lý thành công **request introspection** ở mức HTTP/protocol; kết quả xác minh token nằm ở **JSON field**.

### 4.1. Vì sao AS thường chỉ trả `active=false`?

Để tránh tiết lộ quá mức về token hoặc chủ thể, AS có thể không cho caller biết token:

- Chưa từng tồn tại.
- Đã hết hạn.
- Đã bị thu hồi.
- Chưa đến thời điểm hợp lệ.
- Không được cấp cho Client/issuer/resource liên quan.
- Không có loại token hoặc grant phù hợp.
- Không thuộc phạm vi thông tin introspection caller được phép xem.

Vì vậy **`active=false` không mang một `reason` chuẩn buộc AS phải trả cho RS**. Các hệ thống có thể có audit nội bộ chứa reason code theo quyền, nhưng không nên trả chi tiết nhạy cảm cho mọi caller.

### 4.2. Inactive khác "không đủ scope"

Một token vẫn có thể `active=true` nhưng thiếu scope cần thiết. Lúc đó trạng thái token **không phải inactive**; lỗi nằm ở **authorization**.

### 4.3. Inactive khác "AS không trả lời"

HTTP 500, timeout, TLS failure hoặc malformed response không chứng minh token inactive. RS không có kết quả xác minh đáng tin và phải **fail closed** nếu không có cache đã xác minh còn hợp lệ theo policy.

### 4.4. Token type hint không quyết định validity

`token_type_hint=access_token` trong request chỉ là **gợi ý** giúp AS tra cứu; không phải bằng chứng token thực sự là access token. AS/RS phải ngăn refresh token hoặc ID token bị dùng để gọi API sai mục đích.

## 5. Bảng quyết định cốt lõi

| Kết quả introspection/validation | Có authenticated principal? | Request bảo vệ được phép? | Nhóm outcome |
|---|---|---|---|
| AS 200, JSON `{"active":false}` | **Không**. | **Không**. | `INACTIVE_TOKEN` |
| AS 200, `active=true`, metadata hợp lệ. | Có, sau các kiểm tra cần thiết. | Còn phụ thuộc scope/audience/object. | `ACTIVE_VALIDATED` |
| AS 200, `active=true` nhưng audience khác RS. | Không nên chấp nhận cho RS này. | **Không**. | `WRONG_AUDIENCE` |
| AS 200, active true, audience đúng nhưng scope thiếu. | Có thể authenticated. | **Không** cho operation. | `INSUFFICIENT_SCOPE` |
| AS 200, `active` vắng hoặc string `"false"`. | **Không** nếu contract/schema không đạt. | **Không**. | `MALFORMED_RESPONSE` |
| AS HTTP 401 vì RS client credentials sai. | **Không thể xác minh**. | **Không**, trừ verified cache còn hạn theo policy. | `INTROSPECTION_CALLER_AUTH_ERROR` |
| AS HTTP 403 vì RS không có quyền introspect. | **Không thể xác minh**. | **Không**. | `INTROSPECTION_CALLER_FORBIDDEN` |
| AS HTTP 500/timeout. | **Không thể xác minh**. | **Không**, trừ verified cache còn hạn. | `INTROSPECTION_DEPENDENCY_ERROR` |
| TLS certificate/hostname failure. | **Không thể xác minh**. | **Không**. | `INTROSPECTION_TRANSPORT_UNTRUSTED` |
| Cached `active=true` quá `exp`. | Không còn bằng chứng hợp lệ. | **Không**. | `EXPIRED_CACHE_ENTRY` |
| Token active nhưng principal không có quyền object. | Có thể authenticated. | **Không**. | `OBJECT_PERMISSION_DENIED` |

Trong telemetry, có thể gom các nhóm để giảm cardinality, nhưng phải giữ khác biệt **token không hợp lệ** và **service xác minh bị lỗi**.

## 6. Bộ máy Spring Security xử lý bearer token

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant BF as BearerTokenAuthenticationFilter
    participant AP as OpaqueTokenAuthenticationProvider
    participant INT as OpaqueTokenIntrospector
    participant AS as Authorization Server
    participant AUTHZ as AuthorizationFilter
    participant API as Tasks API
    C->>BF: GET /api/tasks/42, Authorization: Bearer T
    BF->>AP: Authentication request(T)
    AP->>INT: introspect(T)
    INT->>AS: POST /introspect(T), authenticated RS
    alt AS returns active=false
        AS-->>INT: HTTP 200 {"active":false}
        INT-->>AP: Authentication failure / invalid token
        AP-->>BF: Authentication unsuccessful
        BF-->>C: 401 / Bearer challenge
    else AS returns active=true
        AS-->>INT: active + allowed metadata
        INT-->>AP: OAuth2AuthenticatedPrincipal
        AP-->>BF: Authenticated OAuth2 token
        BF->>AUTHZ: Principal + authorities
        alt Enough scopes / route permission
            AUTHZ->>API: Forward request
        else Insufficient scopes
            AUTHZ-->>C: 403
        end
    else AS unavailable / protocol error
        AS-->>INT: Timeout / 5xx / malformed
        INT-->>BF: Verification failure
        BF-->>C: Fail closed (HTTP mapping configurable)
    end
```

Đây là **sơ đồ luồng logic**; Spring Security còn các filters về context, exception translation, header handling và nhiều chức năng khác. Tên exception và cách map status cuối cùng tùy phiên bản/configuration. **Không tự khẳng định default 503** hoặc default negative cache.

### 6.1. `BearerTokenAuthenticationFilter`

Nhận Bearer credential từ request theo resolver, gửi đến authentication manager. Nó không tự giải nghĩa opaque token hay quyết định quyền trên từng task.

### 6.2. `OpaqueTokenAuthenticationProvider`

Tích hợp opaque introspector, chuyển `OAuth2AuthenticatedPrincipal` thành authenticated token và authorities. Khi introspector từ chối token, provider không được tạo principal "anonymous but authenticated".

### 6.3. `OpaqueTokenIntrospector`

Contract chính:

```java
OAuth2AuthenticatedPrincipal introspect(String token);
```

Bên gọi nhận **principal đã xác thực** hoặc một **authentication/introspection exception**. Nó không có contract "trả `null` nghĩa là cho qua" hay "trả principal rỗng cho `active=false`".

### 6.4. `SecurityFilterChain` và `AuthorizationFilter`

`SecurityFilterChain` quyết định filters và request authorization. Những request phải được match bởi chain có `oauth2ResourceServer().opaqueToken()`. Filter chain không được bypass vì app thêm route ngoài `/api/**` mà thiếu fallback.

## 7. Cấu hình Spring Boot để xử lý inactive an toàn

Ví dụ `application.yml`:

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

Ví dụ environment (các giá trị mang tính minh họa):

```text
OAUTH2_INTROSPECTION_URI=https://auth.example.com/oauth2/introspect
OAUTH2_INTROSPECTION_CLIENT_ID=tasks-rs
OAUTH2_INTROSPECTION_CLIENT_SECRET=<secret-from-secure-store>
```

Đây là những **Spring Boot built-in opaque resource-server properties** thường dùng trong Boot 3.x. Chúng tạo cấu hình cho việc introspect, không phải authorization policy hoàn chỉnh.

### 7.1. Dependencies

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

**Resource Server** khác **Authorization Server**: app này không cấp opaque token; AS làm việc đó.

### 7.2. URI introspection phải cố định theo trust policy

Không lấy `introspection-uri` từ request header/query/claims chưa xác minh. Nếu Client chọn host tùy ý, RS có thể gửi **raw bearer token** đến server của attacker (token exfiltration/SSRF).

### 7.3. Credential của RS khác token của Client

`client-id`/`client-secret` dưới `opaquetoken` là credential **RS gọi AS introspection**, không phải Bearer access token đang được kiểm. AS HTTP 401 có thể do credential này sai, không chứng minh access token inactive.

### 7.4. Bí mật không nằm trong Git

Dùng secret manager, Kubernetes Secret/configtree hoặc cơ chế secret injection được kiểm soát. Khi rotate credential cần rollout/reload đúng cách, không bật `permitAll` để tránh 401.

## 8. SecurityFilterChain: bảo vệ routes bằng introspection

Một cấu hình Servlet API minh họa:

```java
package example.tasks.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ApiSecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            // Phù hợp API thuần Bearer và không dùng browser cookie auth.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS)
            )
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
            );
        return http.build();
    }
}
```

Ví dụ này cố ý có **default deny**. Nếu một request gửi `active=false`, authentication không thành công trước khi scope/ownership cho phép request.

**Giới hạn:** Chỉ tắt CSRF khi API dùng Bearer-only authentication và không dựa vào cookies tự gắn của browser; với BFF/session cookie cần chính sách CSRF riêng. `permitAll` là authorization rule, không luôn ngăn filter Bearer xử lý một header token sai khi header ấy được gửi tới route công khai.

### 8.1. Vì sao không dùng `anyRequest().permitAll()` để chữa lỗi inactive?

Vì điều đó vô hiệu hóa ranh giới bảo mật của API. Token hết hạn/thu hồi phải bị từ chối, không phải là lý do mở access.

### 8.2. Vì sao `anyRequest().authenticated()` chưa chắc đủ?

Rule này chỉ yêu cầu authenticated principal; chưa chứng minh đủ **scope**, đúng audience và quyền đối tượng cho từng operation. Có thể là lớp chung nếu có authorization chi tiết khác, nhưng không nên coi là chính sách đầy đủ.

### 8.3. Multiple filter chains

Nếu API chain chỉ match `/api/**`, nên có fallback chain **deny** routes còn lại, tránh endpoint mới không được bảo vệ. `@Order` sắp xếp chains; first matching chain được chọn, không cộng rules của nhiều chains.

## 9. Inactive response ở Spring: không tạo principal thành công

`OpaqueTokenIntrospector` chuẩn của Spring Security, khi nhận introspection response cho token không active, được kỳ vọng **từ chối token** bằng cơ chế exception của resource-server authentication. Nó không được trả authenticated `OAuth2AuthenticatedPrincipal` cho `active=false`.

Trong các phiên bản Spring Security 6.x, có thể gặp các lớp như:

- `NimbusOpaqueTokenIntrospector` (implementation truyền thống; tùy phiên bản có API thay thế).
- `SpringOpaqueTokenIntrospector` (implementation ở các phiên bản có hỗ trợ).
- `BadOpaqueTokenException` khi opaque token không được AS chấp nhận.
- `OAuth2IntrospectionException` cho vấn đề introspection/protocol tùy implementation.
- `OAuth2AuthenticationException` trong authentication processing.

**Tên/type exception cụ thể và inheritance có thể khác theo implementation/version.** Không nên xây security logic chỉ dựa vào chuỗi `ex.getMessage()` hay kiểu exception không được bảo đảm bởi phiên bản bạn triển khai.

### 9.1. Những gì developer không nên làm

```java
// PHẢN VÍ DỤ - KHÔNG ĐƯỢC DÙNG
return token -> {
    try {
        return delegate.introspect(token);
    }
    catch (Exception ignored) {
        return fakePrincipalWithAdminAuthority();
    }
};
```

Đây là **fail open**: token inactive, token sai, AS outage hoặc credential RS lỗi đều có thể nhận quyền không được xác minh.

### 9.2. Không trả `null` như thành công

```java
// PHẢN VÍ DỤ - KHÔNG ĐƯỢC DÙNG
return token -> {
    try {
        return delegate.introspect(token);
    }
    catch (RuntimeException ex) {
        return null;
    }
};
```

Không dựa vào `null` hoặc empty principal làm tín hiệu invalid token. Các filter phía sau có thể báo lỗi khó kiểm soát hoặc tạo logic "anonymous fallback" không mong muốn. Hãy **propagate authentication failure** theo contract.

### 9.3. Không ép `active=false` thành quyền thấp

Một lỗi khác là tạo principal giả có `SCOPE_public` khi AS trả inactive rồi cho endpoint nhạy cảm chạy. Nếu route thực sự công khai, xử lý bằng security policy công khai; đừng biến invalid bearer token thành một authenticated principal.

## 10. Các tình huống khiến AS trả `active=false`

Mỗi tình huống có thể dẫn tới cùng JSON, nhưng nguyên nhân nội bộ khác nhau:

| Trường hợp | Ví dụ AS state | RS có cần biết nguyên nhân đầy đủ không? |
|---|---|---|
| Token không tồn tại. | Lookup không tìm thấy token digest. | Không; chỉ cần reject. |
| Token bị revoked. | `revoked_at` đã commit. | Không thường xuyên; security audit tại AS giữ reason theo quyền. |
| Token đã hết hạn. | `now >= expires_at`. | Có thể dùng `exp`/policy nhưng không suy mọi inactive là expired. |
| Token chưa hợp lệ. | `nbf` hoặc activation policy. | Không cần trả chi tiết về bearer presenter. |
| Grant/Client bị disabled. | Parent grant không còn quyền. | RS thường chỉ cần reject; operator cần audit nội bộ. |
| Token sai loại. | Refresh token gửi tới RS access-token check. | Reject; tránh token-type confusion. |
| Token không thuộc caller policy. | Tasks RS hỏi token dành riêng cho Billing. | Có thể trả inactive để hạn chế metadata leakage. |
| AS không muốn tiết lộ thông tin. | Caller có quyền endpoint nhưng không được biết token cụ thể. | Không nên nhận được subject/audience của token ngoài quyền. |
| Token corrupt hoặc không qua định dạng handle. | Integrity/format không hợp lệ. | Reject, không log token string. |

### 10.1. Không tiết lộ token existence oracle

Nếu một introspection endpoint phân biệt “token thuộc user X nhưng revoked lúc ...” với “token không có”, bên có credential RS bị lộ có thể dò token/metadata. RFC 7662 cho phép AS giảm thông tin khi token không active hoặc caller không được biết.

### 10.2. Vì sao cần audit AS riêng?

AS có nguồn dữ liệu có thẩm quyền để điều tra lý do thật (expiration/revocation, Client disabled, grant policy). Audit chi tiết cần phân quyền, retention và không ghi raw token. RS không phải nơi sao chép toàn bộ lịch sử trạng thái token.

## 11. Sơ đồ trạng thái token tại AS

```mermaid
stateDiagram-v2
    [*] --> ISSUED
    ISSUED --> ACTIVE: Bắt đầu hiệu lực theo policy
    ISSUED --> INACTIVE: Chưa active / grant invalid
    ACTIVE --> EXPIRED: Hết hạn
    ACTIVE --> REVOKED: Revoke token/grant/session
    ACTIVE --> INACTIVE: Client/subject policy vô hiệu
    INACTIVE --> [*]: Dọn trạng thái theo policy
    EXPIRED --> [*]: Giữ tombstone / purge
    REVOKED --> [*]: Giữ tombstone / purge
```

**Đây là mô hình minh họa**, không phải mọi AS có chính xác các states này. Phần quan trọng: **AS xác định trạng thái**, RS chỉ nhận xác nhận đã được phép. Với cùng token đã revoked/expired, không được vô tình **hồi sinh** sau cache race hoặc backup restore.

### 11.1. Expiration khác revocation

- **Expiration:** deadline của token đã đến, thường theo `exp` hoặc server state.
- **Revocation:** token/grant bị vô hiệu trước thời hạn dự kiến.
- **Inactive:** kết quả introspection tối giản, có thể bao quát cả hai hoặc các lý do khác.

### 11.2. State có thể bị thay đổi trong lúc introspection

AS multi-node, token DB replication, caches và concurrent revoke có thể khiến các câu trả lời ở hai thời điểm khác nhau. Thiết kế cần authoritative state, version, bounded staleness và đo propagation.

## 12. Response malformed: `active` phải là Boolean

Các response sau **không** chứng minh token active:

```json
{
  "active": "true"
}
```

```json
{
  "active": 1
}
```

```json
{
  "scope": "tasks:read"
}
```

```json
{
  "active": null
}
```

Một parser an toàn phải dựa vào response schema/contract, không viết `Boolean.valueOf(anyString)`, JS truthiness hoặc suy rằng HTTP 200 luôn là thành công.

### 12.1. Vì sao không ép kiểu lỏng lẻo?

Nếu logic xử lý `"false"` dạng string là truthy ở một ngôn ngữ hoặc framework, một token inactive có thể bị nhận nhầm. Với Spring introspector, hãy giữ quy tắc JSON/protocol strictness của thư viện và kiểm thử invalid response.

### 12.2. Không được mặc định thiếu `active` là true

Nếu AS có bug trả JSON thiếu `active`, đó là **protocol contract failure**, không phải lý do cho qua. Tùy implementation có thể ném exception khác nhau; điểm chung là request không được cho phép.

### 12.3. Invalid content type và non-JSON body

HTML 502 từ proxy, plain text exception hoặc empty body không phải introspection response hợp lệ. Đây có thể là dependency failure; telemetry nên giữ khác biệt với token `active=false` đã được AS trả đúng.

## 13. Java custom introspector: decorator giữ bất biến inactive

Một custom `OpaqueTokenIntrospector` có thể bổ sung audience checking. Ví dụ theo các API thường gặp trong **Spring Security 6.x**:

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
class OpaqueIntrospectionConfig {

    private static final String TASKS_AUDIENCE =
        "https://tasks-api.example.com";

    @Bean
    OpaqueTokenIntrospector introspector(
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String uri,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String clientSecret
    ) {
        OpaqueTokenIntrospector delegate =
            new NimbusOpaqueTokenIntrospector(uri, clientId, clientSecret);

        // Inactive token: delegate.introspect() KHÔNG trả principal thành công.
        return token -> {
            OAuth2AuthenticatedPrincipal principal =
                delegate.introspect(token);

            if (!containsExactAudience(
                principal.getAttribute("aud"),
                TASKS_AUDIENCE
            )) {
                throw new BadOpaqueTokenException(
                    "Token not accepted by this resource"
                );
            }

            return principal;
        };
    }

    private static boolean containsExactAudience(
        Object aud, String expected
    ) {
        if (aud instanceof String audString) {
            return expected.equals(audString);
        }
        if (aud instanceof Collection<?> audValues) {
            return audValues.contains(expected);
        }
        return false;
    }
}
```

### 13.1. Ý nghĩa của decorator

1. `delegate.introspect(token)` **phải thành công** trước khi decorator có principal.
2. Khi AS trả inactive, delegate sẽ từ chối theo implementation; decorator **không tự tạo principal thay thế**.
3. Sau đó kiểm **audience chính xác** theo expected resource ID.
4. Nếu audience sai/missing, từ chối dù token có thể active ở resource khác.
5. Không log raw `token` hoặc full introspection response.

### 13.2. Phạm vi của ví dụ

Đoạn trên chỉ minh họa **inactive propagation + audience validation**; chưa phải production-ready validation toàn diện. Cần thêm policy cho trusted issuer, token type, expiration, tenant, sender binding, cache, timeouts, error classification và observability theo contract.

`NimbusOpaqueTokenIntrospector`/constructor có thể bị deprecate hoặc được thay bằng implementation/builder mới ở version khác. Với **Spring Security 6.x theo phiên bản dự án**, hãy kiểm API đã khóa trước khi triển khai. Mục tiêu học là giữ nguyên **security invariant** chứ không gắn chặt vào tên implementation.

### 13.3. Đừng bắt toàn bộ exception rồi cấp quyền

Không thêm:

```java
// PHẢN VÍ DỤ - KHÔNG ĐƯỢC DÙNG
catch (Exception ex) {
    return authenticated("guest", "SCOPE_tasks:read");
}
```

Nếu muốn tùy biến HTTP status cho dependency failure, thực hiện ở exception translation/error handling có chủ đích, **không** biến failure thành authenticated principal.

### 13.4. Nếu một ứng dụng bảo vệ nhiều audiences

Không nên hardcode `TASKS_AUDIENCE` cho tất cả endpoint của một ứng dụng có cả Tasks và Billing, trừ khi policy đó là chính xác cho cả scope chain. Có thể dùng introspector/authorization manager theo chain, route hoặc tách RS applications với expected audience phù hợp.

## 14. Giả mã xử lý từ khi nhận Bearer đến khi cho phép API

```text
function authenticateAndAuthorize(request, routePolicy):

    token = extractBearerFromAllowedTransport(request)
    if token is missing or malformed:
        return AUTHENTICATION_DENIED_401

    result = introspectAtTrustedAS(token, authenticatedResourceServer)

    if result.kind == TOKEN_INACTIVE:
        return AUTHENTICATION_DENIED_401

    if result.kind == DEPENDENCY_OR_PROTOCOL_FAILURE:
        cached = findVerifiedUnexpiredPositiveCache(token, routePolicy)
        if cached is absent:
            return VERIFICATION_UNAVAILABLE_FAIL_CLOSED
        result = cached

    if result.kind != TOKEN_ACTIVE_VERIFIED:
        return AUTHENTICATION_DENIED

    if result.tokenType not allowed for resource:
        return INVALID_TOKEN_401

    if result.issuer not trustedFor(routePolicy):
        return INVALID_TOKEN_401

    if not exactAudienceAllowed(result.audience, routePolicy.expectedAudience):
        return INVALID_TOKEN_401

    if result.expiry evidence invalid or now >= result.expiry:
        return INVALID_TOKEN_401

    if token is sender constrained and proof is invalid:
        return INVALID_TOKEN_401

    if requiredScope not in parsed(result.scope):
        return INSUFFICIENT_SCOPE_403

    if not canActOnObject(result.subject, request.object, request.tenant):
        return OBJECT_AUTHORIZATION_DENIED

    return PERMIT
```

Đây là **pseudocode kiến trúc**. Một Spring Security implementation cần wiring các bước vào token authentication, authority/HTTP/method authorization và business service. Không phải tất cả metadata là trường bắt buộc trong RFC 7662; nếu RS yêu cầu thông tin nào, nó phải có **contract và cơ chế xác minh đáng tin**.

## 15. Bản đồ lỗi: HTTP 401, 403 và 503

### 15.1. HTTP 401 — Authentication/token failure

Thông thường khi:

- Request không có Bearer token ở protected route.
- Bearer token bị malformed.
- Introspection trả `active=false`.
- Token bị từ chối vì sai audience/issuer/type/expiry theo policy.
- Token sender-bound không có proof hợp lệ.

Ví dụ:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
```

Đây là **mẫu cho invalid token**, không phải header bắt buộc của mọi lỗi. Theo RFC 6750, khi request hoàn toàn thiếu credential, challenge có thể chỉ là `WWW-Authenticate: Bearer` mà không cần thêm `error`.

### 15.2. HTTP 403 — Token hợp lệ nhưng thiếu quyền

Ví dụ token active, đúng Tasks audience, nhưng chỉ có `tasks:read` khi gọi DELETE:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope",
                  scope="tasks:delete"
```

Đây là ví dụ challenge theo RFC 6750; `scope` trong response cần được đánh giá tránh tiết lộ policy nhạy cảm. Domain object-level denial có thể dùng `403` hoặc safe `404` tùy chính sách.

### 15.3. HTTP 503 — Không thể xác minh do dependency outage

Khi AS timeout/5xx và RS **không có positive cache còn hợp lệ**, không nên nói "token inactive". `503 Service Unavailable` có thể phù hợp nếu API muốn Client hiểu đây là **dịch vụ xác minh tạm không khả dụng**.

**Không giả định Spring Security mặc định luôn map introspection timeout thành 503**. Tùy exception translation, default response có thể khác; nếu cần 503 thì cấu hình handler/mapping rõ, test integration và **giữ fail closed**.

### 15.4. Tại sao không nên trả lỗi chi tiết?

Một người chỉ có chuỗi token bị đánh cắp không được biết:

- Token thuộc `user@example.com`.
- Token revoked bởi ai và vào lúc nào.
- Token còn bao lâu theo internal session policy.
- Client secret/AS URI nội bộ.
- Tenant khác có sử dụng token nào.

Nên trả lỗi công khai tối thiểu, giữ diagnostic reason trong protected audit.

## 16. Xử lý `active=false` trong production: ba trách nhiệm

### 16.1. Authentication layer

Từ chối tạo authenticated principal. Không fallback `anonymous` nhưng vẫn cho qua protected route; anonymous request chỉ được permit tại route được **công khai có chủ đích**.

### 16.2. Transport/API layer

Trả error contract phù hợp, không phản chiếu raw token vào body/header/location. Không redirect Bearer API sang login web HTML vô tình thay vì 401 nếu contract là API.

### 16.3. Observability layer

Tăng counter cho **token validation inactive** mà không lưu raw token hoặc kết luận sai rằng tất cả đều revoked.

Ví dụ log an toàn:

```json
{
  "event": "oauth2.opaque_token_validation",
  "request_id": "req-test-017",
  "service": "tasks-api",
  "route_template": "/api/tasks/{id}",
  "issuer_partition": "auth-main",
  "decision": "DENY",
  "outcome_class": "INACTIVE_TOKEN",
  "http_status": 401
}
```

Không ghi `token`, Authorization header, Basic introspection credential hoặc full `sub`/PII không cần thiết.

## 17. Đừng trộn `active=false` với lỗi Client authentication của RS

AS introspection endpoint là một **protected endpoint**. Theo RFC 7662, AS cần xác thực và ủy quyền resource servers/callers truy vấn token.

Một RS có credential sai:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <bad-client-credential>
Content-Type: application/x-www-form-urlencoded

token=opq_DEMO_ACCESS_TOKEN
```

AS có thể trả:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="introspection"
```

Đây là **lỗi RS gọi AS**, không phải HTTP 401 do Tasks RS trả cho OAuth Client. AS chưa xác minh token ở cấp có thể tin.

### 17.1. Vì sao phân loại quan trọng?

Nếu mỗi request đến Tasks API làm AS HTTP 401 vì RS secret đã bị rotate, toàn bộ khách hàng có thể thất bại. Dashboard chỉ ghi “invalid token spike” sẽ gây điều tra sai hướng, yêu cầu user đăng nhập lại không cần thiết và che khuất root cause.

### 17.2. Biện pháp

- Secret manager và rotation có kế hoạch.
- Startup/rollout smoke tests introspection với synthetic tokens.
- Separate metric `introspection_caller_auth_failure`.
- Alert theo Client ID/issuer/region, không theo raw token.
- Không tự bật anonymous access trong lúc sửa secret.
- Giữ audit của AS cho caller auth attempts theo quyền.

### 17.3. Có thể AS trả `active=false` vì caller thiếu quyền với token không?

Có thể theo chính sách introspection/metadata disclosure. **Nhưng caller chưa được xác thực/ủy quyền dùng endpoint** khác với **caller đã được phép dùng endpoint nhưng không được biết trạng thái một token cụ thể**. Hai tình huống này không nên bị gộp hoàn toàn trong internal monitoring.

## 18. Sai schema, không có `active` và token-existence oracle

Một số AS implementation tự viết có thể trả:

```json
{
  "valid": false,
  "status": "REVOKED",
  "subject_email": "person@example.com"
}
```

Đó **không phải response tối thiểu đúng contract RFC 7662** khi RS trông đợi `active`. Nếu server muốn extension metadata, vẫn phải bảo vệ bằng caller authorization và không làm thay đổi nghĩa của `active`.

### 18.1. Vì sao không dùng `status == REVOKED` để xác thực?

Vì AS có thể thêm/relabel trạng thái nội bộ, policy thay đổi hoặc extension không được tất cả RS hiểu. RS nên tiêu thụ response theo contract đã thống nhất, không biến arbitrary string thành bằng chứng token active.

### 18.2. Lỗi schema trong Spring

Spring introspector có thể ném exception parsing/validation; cụ thể tùy thư viện/version. **Không bắt JSON parse error rồi thử cho phép request dựa vào HTTP 200**.

### 18.3. Thông báo cho developer/AS team

Ghi correlation ID, AS endpoint identity, HTTP status, content type và sanitized reason class. Tránh in full body khi response có token metadata hoặc PII.

## 19. Positive cache: chỉ dùng bằng chứng còn hiệu lực

Một RS có thể cache `active=true` để giảm latency:

```text
10:00:00  Introspect T -> active=true, exp=10:05:00.
10:00:01  RS lưu verified result trong 5 giây.
10:00:03  Request tiếp theo của T dùng cache còn hiệu lực.
10:00:05  Cache hết hạn, RS hỏi AS lại.
```

Caching này có đánh đổi: nếu AS revoke ở 10:00:02, RS có thể chưa biết cho tới 10:00:05 hoặc thời điểm invalidation khác.

### 19.1. TTL cần giới hạn

```text
effectivePositiveTTL <= min(
    configuredTTL,
    remainingTokenLifetime,
    acceptableRevocationStaleness
)
```

Đây là **nguyên tắc chính sách**, không phải công thức bắt buộc của RFC. Nếu implementation dùng event invalidation/version, phải kiểm race và consistency.

### 19.2. Không gọi expired positive cache là "still verified"

Khi AS timeout ở 10:01 nhưng RS chỉ có entry hết hạn từ 10:00, không dùng nó để cấp quyền. Hệ thống phải **fail closed** hoặc áp một exception policy đã được threat-model rõ (không khuyến nghị tự ý dùng stale token vì uptime).

### 19.3. Cache key nên có gì?

Một ý tưởng:

```text
cacheKey = HMAC_SHA256(
    cacheKeySecret,
    trustedIssuer + "|" +
    authenticatedRecipient + "|" +
    tokenType + "|" +
    rawAccessToken
)
```

Đừng lưu raw token làm Redis key hoặc metric label. Nếu cùng token có metadata projection khác nhau cho các RS, cache key phải phản ánh **issuer/caller/recipient/tenant trust context** để ngăn leakage và token substitution.

### 19.4. Cache value chỉ chứa cần thiết

Lưu metadata tối thiểu: active/expiry/audience/scope và principal identifier cần domain authorization. Tránh lưu full introspection response với email, device history hoặc refresh family lineage khi không cần.

## 20. Negative cache: có nên cache `active=false`?

**Có thể**, nhưng cần cân nhắc. Negative caching giúp giảm lặp introspection của cùng token không hợp lệ, đặc biệt trước abuse hoặc burst requests, nhưng cũng có rủi ro.

### 20.1. Chỉ negative-cache kết luận có thẩm quyền

```text
AS HTTP 200 {"active":false}
  -> có thể negative-cache ngắn, bounded, theo policy

AS timeout / 5xx / 401 introspection caller / malformed JSON
  -> KHÔNG cache như confirmed inactive
```

Nếu cache lỗi AS như `active=false` trong 10 phút, sau khi AS phục hồi các token hợp lệ có thể tiếp tục bị từ chối; monitoring cũng sai và gây logins/retries không cần thiết.

### 20.2. TTL negative và cardinality

Attacker có thể gửi hàng triệu token rác khác nhau. Nếu mọi random token đều tạo cache entry, attacker biến negative cache thành memory/Redis DoS.

Giảm rủi ro bằng:

- Rate limiting/token-size limits trước introspection.
- Negative TTL ngắn theo policy.
- Bounded cache size/admission controls.
- Không lưu raw token keys.
- Phân vùng issuer/tenant/caller nếu cần.
- Chống per-token metric labels có cardinality cao.

### 20.3. Nguy cơ false negative do eventual consistency

Một AS multi-region vừa phát token nhưng replica introspection chưa thấy record có thể tạm trả `active=false` nếu state replication không nhất quán. RS nên **tuân kết quả hiện có** (deny), nhưng hệ thống AS cần sửa source-of-truth/consistency, không "cho qua token mới" từ cảm tính.

Negative cache quá dài có thể kéo dài lỗi này. Dựa vào AS architecture và issuance/introspection consistency SLO để chọn TTL.

### 20.4. Token đã inactive có thể trở lại active không?

Trong thiết kế revocation an toàn, token đã thực sự revoked/expired không nên được hồi sinh. Tuy nhiên, một `active=false` có thể do caller policy, replication bug hoặc race. Không dùng giả định "mọi false vĩnh viễn" để cache vô thời hạn; phải giữ contract và bounded retention.

## 21. Cache race: token bị revoke nhưng `active=true` cũ quay lại

Một kịch bản nguy hiểm:

```text
T0: RS cache miss, bắt đầu introspection T.
T1: AS DB commit revoke(T), version=8.
T2: Event invalidation đến RS, xóa cache(T).
T3: Introspection T bắt đầu tại T0 trả active=true/version=7.
T4: RS ghi active=true cũ vào cache.
```

Nếu chỉ `DEL cache` không đủ, token đã revoke có thể được chấp nhận thêm sau invalidation. Thiết kế cần version/epoch/tombstone, fencing/CAS hoặc kiểm soát stale writes tương đương.

### 21.1. Thời điểm nào được dùng cache?

Một cached `active=true` chỉ là bằng chứng còn chấp nhận được **theo policy TTL và trạng thái invalidation**. Khi có revoke event đã biết, không được ghi lại entry version cũ như mới.

### 21.2. Thu hồi gia đình refresh token

AS có thể revoke refresh family/grant sau reuse. Nếu access tokens đã phát còn active tại RS cache, chính sách phải định rõ có cascade invalidate hay để hết hạn tự nhiên. Đừng nói “revoke refresh family” tự chặn mọi access token ngay lập tức.

### 21.3. Multi-region

Replication delay, clock skew và cache độc lập từng region có thể khiến hai RS nhìn trạng thái khác nhau. Cần **end-to-end revocation SLO** đo từ AS commit đến các RS từ chối theo chính sách.

## 22. Xử lý inactive token sau user logout

Khi user logout:

1. Client xóa local session/credentials theo kiến trúc.
2. AS có thể revoke token/grant/session theo policy.
3. Introspection sau khi authoritative state cập nhật có thể trả `active=false`.
4. RS phải từ chối token khi nhận kết quả inactive.
5. RS positive cache có thể làm phát sinh cửa sổ tiếp tục chấp nhận nếu chưa invalidate.

**Không đánh đồng logout UI với revocation thực sự**. Một SPA xóa token khỏi local memory mà AS vẫn giữ token active thì bearer token đã bị sao chép trước đó vẫn có thể dùng.

### 22.1. Logout có làm mọi token của mọi thiết bị inactive không?

Tùy chính sách: logout một phiên, một refresh family, toàn bộ grants của user hoặc tất cả Clients. Cần mô tả scope rõ trong API/admin UI, tránh hứa toàn cục khi chỉ revoke một access token.

### 22.2. Cần xem tác động tới Refresh Token

Nếu refresh token vẫn còn hợp lệ và attacker có nó, họ có thể xin access token mới dù access token cũ đã inactive. Incident response phải đánh giá **token family/grant** chứ không chỉ một opaque access token.

## 23. Inactive token do expiration

Access token thường có lifetime ngắn. AS xác định token inactive khi quá deadline theo contract.

Ví dụ:

```text
issued_at  = 10:00:00
expires_at = 10:05:00

10:04:59  token có thể active theo policy
10:05:00  expired, introspection active=false
```

### 23.1. RS có cần kiểm `exp` khi AS đã kiểm active?

Nên có **contract rõ** về metadata và không để cache kéo dài token quá hạn. Nếu AS trả `exp`, RS có thể kiểm deadline và ràng buộc TTL. Nếu AS không trả trường đó (RFC 7662 cho phép metadata tùy chọn), RS cần một cơ chế **maximum validity** tin cậy theo policy thay vì cache `active=true` vô hạn.

### 23.2. Clock skew

AS/RS ở các vùng có đồng hồ khác nhau. Không tự thêm grace vô hạn cho expired token. Chính sách clock tolerance phải được định lượng, nhất quán với AS và không vượt security budget.

### 23.3. Refresh token khác access token

Refresh token đã hết hạn/rotated không được đưa đến RS để thay access token. Nếu AS introspection trả active false cho refresh token được trình như access token, RS reject; không thử dùng nó tại `/token` thay mặt Client.

## 24. Inactive token do revocation

Một admin/user/policy có thể revoke token trước thời hạn. Về mặt AS:

```text
Before revoke:
    introspect(T) -> active=true

AS commits revoke(T) at time R

After authoritative state reflected:
    introspect(T) -> active=false
```

### 24.1. Không suy nguyên nhân từ response

RS thấy `active=false` không nên trả "Admin revoked your device" ra public API. Cần bảo vệ privacy.

### 24.2. Điều tra lý do revocation

Security operator có thể tra AS audit theo credential identity **với quyền phù hợp**, correlation ID và token HMAC fingerprint, không sử dụng raw token trong ticket/chat.

### 24.3. Revocation SLO

Ví dụ yêu cầu sản phẩm: mọi RS từ chối token bị revoke trong tối đa 5 giây từ **AS authoritative commit**. Đây là con số minh họa; không phải RFC default. Test thực tế phải có multi-node, AS cache, RS cache, network/event propagation.

## 25. Inactive token do wrong audience hoặc token confusion

Token active ở AS có thể **không dùng được tại một RS cụ thể**.

Một AS có thể trả:

```json
{
  "active": true,
  "aud": "https://billing-api.example.com",
  "scope": "billing:read"
}
```

Tasks API không được chấp nhận. AS cũng có thể chọn trả `active=false` cho một caller Tasks không được xem token Billing tùy policy. RS không nên suy từ false rằng token "không tồn tại" ở AS; chỉ biết nó **không được xác nhận có thể sử dụng**.

### 25.1. Token type confusion

- **Access token:** RS dùng để kiểm quyền API.
- **Refresh token:** trình tại token endpoint của AS.
- **ID token:** dùng theo OpenID Connect để xác thực danh tính tại Client, không mặc nhiên là access token cho RS.

AS/RS phải có contract về token type. Nếu chỉ kiểm `active=true` mà AS chấp nhận nhiều loại token, có thể có lỗ hổng token substitution.

### 25.2. Multi-AS/issuer confusion

Không gửi raw token đi thử hàng loạt introspection endpoints theo domain do Client chỉ định. Chọn AS bằng **trust registry và context đã xác minh**. Nếu issuer chưa xác định được đáng tin, không tự hợp thức hóa token từ một AS bất kỳ trả active true.

### 25.3. Sender-constrained token

Token ràng buộc DPoP/mTLS không thể được chấp nhận chỉ dựa trên `active=true`; AS/RS phải kiểm key/cert proof tương ứng. Nếu thiếu proof, RS từ chối, nhưng không gọi việc đó là "AS báo inactive" nếu AS thực tế trả active true.

## 26. Mục đích của `scope` khi token active

Nếu AS trả:

```json
{
  "active": true,
  "aud": "https://tasks-api.example.com",
  "scope": "tasks:read"
}
```

và Spring tạo `GrantedAuthority` `SCOPE_tasks:read`:

- `GET /api/tasks` có thể được phép theo HTTP authorization rule.
- `DELETE /api/tasks/42` cần `SCOPE_tasks:delete` → thường `403`.
- `GET /api/tasks/task-owned-by-another-user` vẫn cần domain policy, có thể `403`/safe `404`.

**Không dùng `scope.contains("tasks:read")`**: scope `tasks:read-all` không đồng nghĩa `tasks:read`. So sánh token scope names chính xác và áp các rules đã được review.

### 26.1. `scope` không chứng minh user identity

Client Credentials flow có thể cấp token đại diện cho service; `sub` có thể không có hoặc không phải user. Object-level authorization cần biết principal type/binding, không tự tin rằng `client_id` là người dùng.

## 27. Không dùng IP/User-Agent làm bằng chứng active

Một token bị lộ có thể được trình từ IP lạ, nhưng:

- IP thay đổi do NAT/VPN/mobile network.
- User-Agent có thể giả mạo.
- Cùng IP có thể có nhiều người dùng.
- Attacker có thể dùng cùng proxy/thiết bị đã bị compromise.

Introspection `active` phải đến từ AS đáng tin, không được "override inactive" vì request đến từ corporate IP. Anomaly detection có thể giúp triage/revoke nhưng không thay token validity.

## 28. Metrics cho inactive token và dependency errors

Một bảng metric an toàn:

| Metric đề xuất | Khi nào tăng | Nhằm phát hiện |
|---|---|---|
| `opaque_token_introspection_total{result="active"}` | AS trả active, metadata được verify. | Lưu lượng xác minh hợp lệ. |
| `opaque_token_introspection_total{result="inactive"}` | AS trả `active=false`. | Unknown/expired/revoked/rejected token load. |
| `opaque_token_introspection_total{result="caller_auth_error"}` | AS HTTP 401/403 do RS credential. | Secret rotation/permission issues. |
| `opaque_token_introspection_total{result="dependency_error"}` | Timeout/TLS/5xx. | AS/network outage. |
| `opaque_token_introspection_total{result="protocol_error"}` | Response sai schema/content-type. | Integration regression. |
| `resource_server_authentication_failed_total{reason_class}` | RS không authenticated. | Phân bố auth failures. |
| `resource_server_authorization_denied_total{rule_class}` | Active nhưng thiếu scope/object quyền. | Policy violations. |
| `introspection_latency_seconds{issuer_partition}` | End-to-end AS request. | p95/p99 và latency risk. |
| `introspection_cache_total{result}` | Hit/miss/expired/invalidated. | Cache performance và stale usage. |
| `revocation_effective_delay_seconds{region}` | AS commit → RS reject. | Revoke SLO. |

**Không dùng raw token, token fingerprint, `sub`, email, IP hoặc Client secret làm metric label.** Metric labels cardinality cao có thể gây DoS, privacy leakage và làm monitoring khó vận hành.

### 28.1. Log outcome class khác reason nội bộ

RS nên log `INACTIVE_TOKEN`, còn AS audit theo quyền có thể log `EXPIRED` hoặc `REVOKED_BY_ADMIN`. Không bắt RS lưu lý do AS không công bố.

### 28.2. Không ghi raw token để debug

`Authorization: Bearer` là credential. Dù opaque không đọc được claims, chuỗi vẫn có thể bị dùng lại. Nếu cần correlation forensic, dùng **HMAC fingerprint với khóa server-side bảo vệ**, retention và access control phù hợp.

```text
fingerprint = HMAC_SHA256(
    secureForensicKey,
    tokenType + "|" + trustedIssuer + "|" + rawToken
)
```

Fingerprint vẫn có thể liên kết các request, nên không công khai trong analytics chung. Không dùng hash đơn giản của secret ở nơi không cần khi một HMAC protected scheme phù hợp.

## 29. Khả năng chịu lỗi: AS outage không biến token thành active

Đôi khi hệ thống bị áp lực availability: nếu AS không phản hồi, developer muốn:

```text
if introspection unavailable:
    assume token valid for next 30 minutes
```

Đó là **fail open** nếu chưa có một bằng chứng hợp lệ và policy được phê duyệt. Với token bị mất/revoked, attacker có thể lợi dụng outage để gọi API.

### 29.1. Circuit breaker và bulkhead

Dùng timeout, bounded connection pool, rate limit, circuit breaker để tránh cascading failure. Nhưng circuit breaker **không cấp quyền**; nó chỉ ngăn tiếp tục gọi dependency đang lỗi. Khi circuit open, RS:

- Có verified positive-cache entry còn hạn đúng resource policy → có thể dùng theo budget đã phê duyệt.
- Không có entry hợp lệ → **deny** và trả lỗi dịch vụ phù hợp.

### 29.2. Retry đúng mức

Không retry vô hạn trên mọi user request, không gửi raw token đến endpoint thay thế chưa xác minh. Đối với AS HTTP 401 do secret sai, retry liên tục không giúp, còn có thể khóa Client hoặc làm tăng tải.

### 29.3. Negative cache trong outage

**Không ghi `active=false` vào negative cache khi network timeout.** Việc đó làm request hợp lệ tiếp tục lỗi sau AS phục hồi và làm sai monitoring.

### 29.4. Degraded mode có thể cần thiết nhưng không được fail open

Một hệ thống có thể tạm đóng chức năng nhạy cảm, chỉ cho public health/status routes theo policy khi AS outage. Không mở protected operations chỉ để giữ tỷ lệ HTTP 200.

## 30. Lỗ hổng khi introspection response bị cache/share sai

Nếu gateway/introspection proxy hoặc Redis share cache giữa Tasks và Billing:

```text
Token T:
  aud=Billing
  active=true

Billing caches response for T.

Tasks accidentally uses same cache key T,
receives Billing's active=true without audience check.
```

Đây là lỗi **cache mix-up và audience validation**. Dù kết quả active true có nguồn AS, nó không cho phép Tasks dùng token sai audience.

### 30.1. Cách giảm rủi ro

- Cache key có issuer, authenticated recipient và token HMAC digest.
- Cache value chỉ chứa metadata được phép cho recipient đó.
- RS kiểm exact audience trong mọi authorization path.
- Không cho cached authenticated principal được dùng xuyên tenant/issuer.
- Có regression tests cho wrong audience, invalidation và multi-AS setup.

### 30.2. Không tin header forwarded identity từ Client

Nếu gateway introspect token rồi gắn `X-Verified-Subject`, backend chỉ tin header qua authenticated/trusted hop, sau khi gateway strip các headers do Client tự gửi. Không thay inactive validation bằng header do Internet gửi.

## 31. Xử lý người dùng khi token inactive: không lặp refresh vô hạn

Một OAuth Client có thể nhận `401 invalid_token` từ RS và thử lấy access token mới bằng refresh token nếu Client thuộc grant phù hợp.

### 31.1. Luồng hợp lý

```mermaid
flowchart TD
    A[Client gọi API] --> B{RS trả gì?}
    B -->|2xx| C[Hoàn thành]
    B -->|401 invalid_token| D{Client có thể refresh hợp lệ?}
    D -->|Có| E[Thực hiện refresh theo policy, single-flight]
    D -->|Không| F[Reauthorization / đăng nhập lại]
    E --> G{AS chấp nhận refresh?}
    G -->|Có, token mới| H[Retry request hợp lý tối đa theo budget]
    G -->|invalid_grant / family revoked| F
    B -->|403 insufficient_scope| I[Không tự refresh để tăng scope]
    B -->|503 dependency outage| J[Backoff / retry sau, không refresh storm]
    H --> A
```

### 31.2. Không retry mãi với cùng inactive token

Nếu T đã expired/revoked và Client lặp GET 100 lần cùng T, AS nhận 100 introspection queries hoặc RS negative cache bị tải. Client nên làm refresh/reauthorize hoặc dừng theo policy.

### 31.3. 403 không phải “phải refresh”

Token active thiếu scope có thể cần authorization/consent mới, role change hoặc policy correction. Refresh cùng grant thường không tự cấp quyền cao hơn. Client không nên biến mọi 403 thành refresh loop.

### 31.4. Phân biệt 503

Khi RS không xác minh được token vì AS outage, refresh tại AS có thể cũng lỗi và tạo retry storm. Client nên backoff, tôn trọng `Retry-After` khi contract cung cấp và không làm mất request idempotency.

## 32. Nhiều requests đồng thời dùng cùng inactive token

Khi một web/mobile Client có nhiều HTTP calls concurrent lúc access token hết hạn, tất cả có thể nhận 401. Nếu mỗi call đồng thời refresh, có thể tạo:

- Refresh token rotation race.
- Reuse detection ngoài ý muốn.
- Token family revocation theo policy.
- Lưu access token mới bị ghi đè sai trong storage.
- Nhiều retries làm tăng tải AS.

**Single-flight refresh** hoặc cơ chế điều phối refresh ở Client/BFF thường cần để giảm race. Đây là **Client-side token lifecycle** liên quan cách xử lý 401, không phải tính năng của RS introspector.

### 32.1. Retry after refresh phải có giới hạn

Một request chỉ nên retry theo budget/idempotency thích hợp. Với POST/DELETE tác động nghiệp vụ, cần xem idempotency key/operation state; không tự retry nhiều lần chỉ vì có access token mới.

### 32.2. Refresh token reuse không nhất thiết chứng minh attacker

AS có thể thấy consumed refresh token được trình lại do lost response/concurrent refresh; vẫn phải xử lý theo rotation policy, nhưng điều tra nên phân biệt attack evidence và client bug.

## 33. Phân biệt lỗi khi test Spring MVC

Một test `MockMvc` với `opaqueToken()` có thể inject authenticated principal:

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

@Test
void getTasksReadWithInjectedPrincipal() throws Exception {
    mvc.perform(get("/api/tasks/me").with(opaqueToken()))
       .andExpect(status().isOk());
}
```

Đoạn code là **test method minh họa**, cần test class, `MockMvc`, endpoint và imports phù hợp. Nó xác minh một phần HTTP authorization **bằng principal giả lập**, **không chứng minh AS thật được gọi hoặc inactive token bị từ chối**.

### 33.1. Vì sao `@WithMockUser` cũng không đủ?

`@WithMockUser` bỏ qua Bearer token parsing và AS introspection. Có thể hữu ích để test method security, nhưng không thay integration test opaque token.

### 33.2. Cần test HTTP integration với mock AS

Một mock server (WireMock/MockWebServer hoặc tương đương) chạy test-only introspection endpoint:

```text
Test request:
    GET /api/tasks/me
    Authorization: Bearer synthetic-token-T

Mock AS:
    POST /oauth2/introspect
    HTTP 200 {"active":false}

Expectation:
    API rejects request
    Controller is not called
    AS introspection request was made with RS credentials
    No raw token appears in application logs
```

### 33.3. Không dùng production token trong test

Dùng synthetic tokens chỉ có ý nghĩa ở môi trường test, không commit secret AS production và không đưa raw bearer thật vào CI logs.

## 34. Unit test cho decorator `OpaqueTokenIntrospector`

Kiểm wrapper được định nghĩa ở mục 13 bằng delegate giả lập:

### 34.1. Delegate throw invalid

```text
Given:
    delegate.introspect(T) throws token-invalid exception

When:
    decoratingIntrospector.introspect(T)

Then:
    no principal is returned
    exception is propagated or mapped to invalid-token failure
    metrics report inactive/rejected
    raw T is never logged
```

### 34.2. Delegate throw AS outage

```text
Given:
    delegate.introspect(T) throws network/protocol introspection exception

When:
    decoratingIntrospector.introspect(T)

Then:
    no principal is returned
    no fallback authenticated principal is created
    metrics classify dependency/protocol failure
    HTTP error policy is tested separately
```

### 34.3. Delegate active nhưng wrong audience

```text
Given:
    principal aud="https://billing-api.example.com"
    expected aud="https://tasks-api.example.com"

Then:
    introspector rejects principal
    no Tasks-scoped authenticated principal is established
```

### 34.4. Delegate active, correct audience

```text
Given:
    principal aud="https://tasks-api.example.com"
    scope="tasks:read"

Then:
    principal may be returned to Spring AuthenticationProvider
    downstream route and object authorization still run
```

### 34.5. Null, malformed metadata

Trường `aud` null/sai kiểu không được coi match mặc định. Nếu issuer/token type/exp là bắt buộc theo contract, test null/wrong type/invalid cũng phải reject.

## 35. Integration test suite cho HTTP introspection endpoint

Một bộ test có thể thiết lập AS stub trả từng trường hợp:

| Case | AS response | Kỳ vọng tại RS |
|---|---|---|
| INACTIVE | HTTP 200, `{"active":false}` | Deny, thường 401. |
| ACTIVE | HTTP 200, `active=true`, đúng aud/scope | Có thể allow sau policy. |
| WRONG_AUD | HTTP 200, active true, aud Billing | Deny tại Tasks. |
| WRONG_SCOPE | HTTP 200, active true, scope không đủ | 403. |
| MISSING_ACTIVE | HTTP 200, không có `active` | Deny, schema failure. |
| STRING_ACTIVE | HTTP 200, `"active":"true"` | Deny nếu schema strict. |
| HTTP_401_CALLER | AS 401 vì RS credential | Fail closed, dependency caller-auth error. |
| HTTP_403_CALLER | AS 403 vì RS không được phép | Fail closed, no token-state claim. |
| HTTP_500 | AS 500 | Fail closed; status theo explicit mapping. |
| TIMEOUT | AS chậm vượt timeout | Fail closed; không negative-cache như inactive. |
| TLS_FAILURE | Certificate/hostname không tin cậy | Fail closed; không disable verification. |
| HTML_502 | Gateway trả HTML 502 | Fail closed; protocol/dependency error. |
| AS_RECOVERS | AS timeout rồi active true sau hồi phục | Không bị negative-cache lỗi timeout. |
| REVOKED | AS active true rồi false sau revoke commit | RS deny trong propagation SLO. |

Cần verify **mã HTTP của RS**, **có/không có controller side effect**, **AS request count**, **caller authentication**, **cache behavior** và **không lộ raw token**.

## 36. Test matrix đầy đủ: 64 tình huống inactive token

| # | Đầu vào / tình huống | Kết quả cần kiểm |
|---|---|---|
| 1 | Không có Authorization header trên protected API. | 401/challenge phù hợp, controller không chạy. |
| 2 | Header Bearer rỗng. | Reject malformed/invalid token. |
| 3 | Header Bearer chứa token ngẫu nhiên. | Introspection inactive hoặc parser reject, không permit. |
| 4 | AS trả HTTP 200 `active=false` Boolean. | 401 invalid token theo contract. |
| 5 | AS trả HTTP 200 `active=true` Boolean + đúng metadata. | Qua token validation, tiếp tục authz. |
| 6 | HTTP 200 với `active="false"` string. | Không coi Boolean hợp lệ. |
| 7 | HTTP 200 với `active="true"` string. | Không coi verified true nếu schema strict. |
| 8 | HTTP 200 với `active=0`. | Reject malformed. |
| 9 | HTTP 200 thiếu `active`. | Reject/malformed, không default true. |
| 10 | HTTP 200 với `active=null`. | Reject/malformed. |
| 11 | HTTP 200 với JSON array thay object. | Reject invalid introspection schema. |
| 12 | HTTP 200 có content type/body không hợp lệ. | Fail closed, log safe protocol class. |
| 13 | HTTP 200 trả HTML login page. | Không tạo authenticated principal. |
| 14 | HTTP 200 active false, AS có secret reason revoked. | RS chỉ báo invalid token, không lộ reason. |
| 15 | HTTP 200 active false do expired. | RS reject, không đoán revoked. |
| 16 | HTTP 200 active false do unknown token. | RS reject, không tiết lộ token existence. |
| 17 | HTTP 200 active false do caller không có quyền token. | RS reject, không đòi profile ngoài quyền. |
| 18 | AS HTTP 401 do RS client secret sai. | Dependency caller-auth failure, fail closed. |
| 19 | AS HTTP 403 do RS permission thiếu. | Fail closed, không coi credential bearer sai đã được xác minh. |
| 20 | AS HTTP 500. | Fail closed; metric dependency error. |
| 21 | AS HTTP 502/503 từ proxy. | Fail closed; phân loại unavailable. |
| 22 | AS connection refused. | Fail closed; không tự tìm AS attacker. |
| 23 | AS timeout. | Fail closed hoặc verified cache còn hạn theo policy. |
| 24 | AS TLS cert invalid. | Fail closed; không trust-all. |
| 25 | AS hostname mismatch. | Fail closed; không disable hostname verify. |
| 26 | AS endpoint được Client chỉ định động. | Không chấp nhận/không gửi raw token đến host tùy ý. |
| 27 | AS trả active true nhưng aud Billing. | Tasks reject wrong audience. |
| 28 | AS trả active true nhưng aud null theo contract cần aud. | Reject hoặc explicit trusted binding khác. |
| 29 | aud là mảng chứa đúng Tasks. | Match chính xác theo multi-aud policy. |
| 30 | aud có prefix URL giả `.attacker.test`. | Reject, không startsWith. |
| 31 | AS active true nhưng issuer sai. | Reject theo issuer/trust policy. |
| 32 | AS active true nhưng token type refresh. | Reject tại RS. |
| 33 | JWT ID token gửi tới opaque RS. | Không chấp nhận do hình thức/active không đủ. |
| 34 | AS active true, scope thiếu `tasks:delete`. | DELETE 403. |
| 35 | Scope `tasks:read-all`, required `tasks:read`. | Không match substring. |
| 36 | Scope đúng, object thuộc user khác. | Business authorization deny. |
| 37 | Scope đúng, tenant khác. | Object/tenant authorization deny. |
| 38 | Token expired nhưng RS cache active còn hạn giả. | Reject vì `exp`. |
| 39 | AS revoke T, RS cache positive. | Đo revoke propagation SLO. |
| 40 | Negative cache lưu AS `active=false` ngắn hạn. | Không permit, TTL/cardinality đúng. |
| 41 | Timeout bị code map `active=false` trong cache. | Test phải fail; phân biệt dependency. |
| 42 | Negative cache chứa hàng triệu random tokens. | Bounded size/rate limit, không DoS. |
| 43 | Positive cache entry hết TTL, AS timeout. | Không dùng stale để cấp quyền. |
| 44 | Invalidate cache rồi stale write active true. | Version/tombstone chống hồi sinh. |
| 45 | AS DB replica stale sau revoke. | Convergence/authoritative consistency đạt SLO. |
| 46 | AS trả false ngay sau issuance vì replica chưa thấy token. | RS deny theo hiện tại, AS consistency bug được theo dõi. |
| 47 | Wrong issuer token hit same cache key. | Cache partition ngăn metadata mixing. |
| 48 | Tasks cached metadata được Billing dùng. | Recipient/audience isolation, reject. |
| 49 | Same token Bearer được dùng nhiều GET hợp lệ. | Không tự coi là malicious replay. |
| 50 | Refresh token consumed bị Client retry. | AS xử lý reuse; RS không nhận refresh token. |
| 51 | AS caller secret rotate giữa request. | Không fail open; alert caller auth failure. |
| 52 | AS health outage, staff tạm bật permitAll. | Deployment/security test chặn bypass. |
| 53 | Proxy bỏ Authorization header. | API deny, không lấy token từ URL query để chữa. |
| 54 | Token được gửi qua query `?access_token=...`. | Không bật query transport fallback tùy tiện. |
| 55 | Gateway giả `X-Verified-Subject`. | Backend tin chỉ trusted context, không client headers. |
| 56 | Client refresh lặp vô hạn sau 401. | Client single-flight/limited retry. |
| 57 | Client refresh sau 403. | Không tự tăng scope, không refresh storm. |
| 58 | Client refresh storm khi RS 503. | Backoff/dependency error handling. |
| 59 | Endpoint public có invalid Bearer header. | Test đúng filter-chain behavior, không mặc định permit. |
| 60 | Route mới không match security chain. | Fallback/default-deny chặn. |
| 61 | Test `opaqueToken()` mock pass nhưng AS inactive real. | Integration test bắt lỗi. |
| 62 | Application log ghi raw `Authorization`. | Redaction test fail cho đến khi sửa. |
| 63 | Introspection response chứa email/PII không cần. | Không trả/log/retention quá mức. |
| 64 | Synthetic e2e issue → active → revoke → inactive. | RS deny đúng, SLO đo được trên tất cả nodes. |

### 36.1. Phân tầng test

- **Unit test:** decorator propagate invalid/infra exception, không cấp principal giả.
- **Web security test:** matcher/order, `hasAuthority`, 401/403, object policy.
- **Integration test:** Spring thật gọi mock AS, nhận `active=false`/timeout/401/schema failures.
- **E2E test:** AS token issuance → RS accepted → revoke → RS rejected trong SLO; kiểm multi-region/cache.
- **Security/observability test:** logs không chứa raw token, secret hoặc PII không cần.

### 36.2. Test outcome nào không nên gom?

`active=false` là token state signal; `wrong_audience` là resource policy; `AS_401` là RS credential/config; `timeout` là dependency; `insufficient_scope` là authorization. Nếu metrics/alerts gom tất cả vào “401 token revoked”, operation khó tìm nguyên nhân.

## 37. Case study A — Access token đã hết hạn, Client retry sai

### 37.1. Bối cảnh

Mobile Client lưu opaque access token T. Sau expiry, app đồng thời gọi 20 endpoints.

### 37.2. Hiện tượng

AS trả `active=false`. RS trả 401 cho protected routes. Mobile app retry với cùng T 5 lần trên mỗi request, tạo spike introspection.

### 37.3. Root cause

Client không kiểm/token refresh coordinator sai; `401` được xử lý bằng retry không thay token.

### 37.4. Sửa

- RS vẫn reject inactive; không cấp grace tùy tiện.
- Client điều phối refresh single-flight, có retry budget.
- Nếu refresh token bị expired/revoked, reauthorization.
- Rate-limit abusive retries và dùng negative cache bounded nếu phù hợp.
- Monitoring phân biệt inactive spike với AS timeout.

### 37.5. Bài học

**Inactive token không cần được làm "hợp lệ lại" tại RS** để sửa lỗi Client. Sửa token lifecycle ở đúng role.

## 38. Case study B — RS introspection client secret hết hiệu lực

### 38.1. Bối cảnh

AS rotate secret cho `tasks-rs` nhưng pod RS chưa reload config.

### 38.2. Hiện tượng

AS trả HTTP 401 cho tất cả `POST /introspect`. API protected fail xác minh hàng loạt.

### 38.3. Sai lầm điều tra

Dashboard của team chỉ đếm `invalid_token_total` và kết luận “toàn bộ user tokens revoked”.

### 38.4. Xử lý đúng

- Phân biệt **AS HTTP 401 caller auth** với **RS HTTP 401 invalid token**.
- Kiểm config source/provenance và rollout secret đúng.
- RS tiếp tục fail closed, không `permitAll`.
- Thực hiện synthetic introspection test và đo recovery.
- Không log Basic auth secret hoặc raw bearer token.

### 38.5. Bài học

Một response `active=false` **không xuất hiện**; lỗi ở **RS identity khi gọi introspection**, nên remediate khác hẳn token revocation.

## 39. Case study C — Sai audience, token vẫn active

### 39.1. Bối cảnh

AS cấp token T với:

```json
{
  "active": true,
  "aud": "https://billing-api.example.com",
  "scope": "billing:read"
}
```

Attacker gửi T tới Tasks RS.

### 39.2. Lỗ hổng

Tasks RS cấu hình `authenticated()` và `active=true`, không kiểm audience. Nếu route authorization thiếu hoặc policy sai, token Billing có thể bị sử dụng trái intended resource.

### 39.3. Xử lý đúng

Bổ sung **exact audience validation** trong verified introspector/authorization policy. Spring `OpaqueTokenIntrospector` mặc định không nên bị giả định luôn tự enforced expected audience cho mọi resource. Kiểm multi-audience theo contract.

### 39.4. Bài học

**Token active ở AS** và **token được phép dùng tại RS hiện tại** là hai điều kiện khác nhau.

## 40. Case study D — AS outage bị cache như inactive

### 40.1. Bối cảnh

Một custom introspector có code:

```text
catch every network error:
    negativeCache.put(T, "inactive", ttl=15min)
    throw invalid_token
```

AS outage 30 giây. Sau khi AS phục hồi, RS tiếp tục từ chối nhiều token hợp lệ trong 15 phút.

### 40.2. Hậu quả

- UX lỗi kéo dài hơn outage thực.
- Monitoring báo token revoked sai.
- Client cố refresh/login lại, tăng tải AS.
- Một số operator có thể bị cám dỗ tắt auth để phục hồi.

### 40.3. Sửa

Cache confirmed `active=false` theo TTL bounded; **không cache dependency error như inactive**. Có timeout, circuit breaker, alert và explicit 503 mapping nếu contract cần. Fail closed trong outage, nhưng không bịa token state.

## 41. Case study E — Revoke token và stale positive cache

### 41.1. Bối cảnh

Token bị lộ, admin revoke lúc 10:00:04. RS có cached `active=true` đến 10:00:12 và invalidation event bị trễ.

### 41.2. Hậu quả

Bearer token bị đánh cắp có thể được RS chấp nhận sau AS commit, trong cửa sổ TTL/propagation.

### 41.3. Đánh giá

Nếu revocation SLO cam kết 5 giây, hệ thống vi phạm khi RS còn nhận token sau 10:00:09. Không đủ để nói “AS đã ghi revoked rồi” mà không đo RS decisions.

### 41.4. Sửa

Bounded TTL, event invalidation có version/tombstone, AS authoritative consistency và integration/load tests đo **commit → deny** trên các RS nodes/regions. Với action rất nhạy cảm, có thể cần online check hơn là cache dài.

## 42. Runbook: đột nhiên tăng `401 invalid_token`

### Bước 1 — Xác định outcome thật

RS có nhận AS `HTTP 200 {"active":false}` không, hay chỉ đang nhìn 401 do dependency authentication? Không kết luận từ HTTP status trả cho Client một mình.

### Bước 2 — Chia nhóm lỗi

- Inactive confirmed.
- Malformed token/response.
- Wrong audience/issuer/type.
- Missing scope/object authorization.
- AS caller-auth failures.
- Timeout/TLS/5xx.

### Bước 3 — Xem thay đổi gần đây

- AS deploy/revocation policy.
- RS introspection URI/secret rotation.
- New ConfigData/profile/env overrides.
- TTL/cache invalidation configuration.
- Time drift/replication/network changes.
- Client token storage/refresh regression.

### Bước 4 — Giữ nguyên fail-closed protection

Không tắt Spring Security, không đổi `permitAll`, không bypass introspection cho token cache miss. Dùng incident traffic controls, backoff và rollout/rollback theo quy trình.

### Bước 5 — Kiểm authoritative AS state

Security operator được phép kiểm token/grant qua **secure admin tooling**, correlation ID hoặc protected HMAC fingerprint, không đẩy raw token vào ticket.

### Bước 6 — Chạy synthetic probes

Dùng test token ở môi trường/tenant được cấp phép để kiểm active=true, active=false, wrong aud và AS outage. Không dùng production bearer token trong monitoring public.

### Bước 7 — Kiểm AS caller identity

Nếu AS 401/403, verify RS Client ID/secret/certificate, truststore, permissions và rotation history.

### Bước 8 — Kiểm cache/replication

So sánh DB commit/revoke timestamp, AS cache, RS cache TTL, region và invalidation event. Đánh giá SLO.

### Bước 9 — Khôi phục

Sửa root cause theo role: Client refresh bug, AS state, secret injection, network/TLS, audience policy hoặc cache consistency. Không “hồi sinh” token đã revoke để chữa UX.

### Bước 10 — Postmortem

Ghi impact, detection gap, false-positive cache, privacy/exposure, decision timeline, tests cần thêm và owner cho từng remediation.

## 43. Checklist code review dành riêng cho inactive token

1. AS introspection response có kiểm `active` đúng kiểu Boolean?
2. `active=false` có làm introspector từ chối, không trả principal không?
3. Có phân biệt HTTP 200 inactive với AS HTTP 401/403/5xx/timeout?
4. Có ai đang bắt mọi exception rồi trả authenticated principal mặc định?
5. Có code nào return `null`/empty principal cho invalid token không?
6. Có xử lý malformed JSON/content type theo fail closed?
7. AS introspection URI là trusted HTTPS endpoint cố định?
8. RS caller credential được bảo vệ/rotate đúng cách?
9. Custom SecurityFilterChain có bật `oauth2ResourceServer().opaqueToken()` đúng API routes?
10. Có fallback deny hoặc matcher coverage tests?
11. Cách hiển thị lỗi public có tiết lộ token owner/revocation reason không?
12. `401`, `403` và dependency errors có contract nhất quán?
13. Token active có được kiểm expected audience chính xác?
14. Có issuer/trust domain binding và token type policy?
15. Expiry/`nbf`/lifetime được kiểm theo contract và cache không kéo dài?
16. Sender-bound token có proof/mTLS cert verification khi cần?
17. Scope authority mapping có dùng `SCOPE_` và exact match?
18. Domain object/tenant authorization vẫn chạy?
19. Positive cache có TTL/issuer/recipient partition và invalidate theo revoke SLO?
20. Negative cache chỉ lưu **confirmed inactive**, không lưu outage như inactive?
21. Negative cache có size limit, rate limiting và không raw token keys?
22. AS multi-node/replica có thể trả false tạm thời sau issuance không?
23. Stale positive read có thể ghi đè revoke tombstone không?
24. Metrics có tách `inactive` với `caller_auth_error`/`dependency_error` không?
25. Logs/traces có chứa raw Bearer token, Basic credentials hoặc PII không?
26. MockMvc tests có được bổ sung HTTP mock-AS integration tests không?
27. Có E2E kiểm issue → active → revoke → inactive theo SLO không?
28. Client có single-flight refresh/backoff để tránh retry storms không?
29. Public health routes có auth behavior được test rõ khi kèm token sai không?
30. Mỗi giả định về API/class Spring version có được kiểm trên dependency version đã khóa không?

## 44. Những hiểu lầm phổ biến

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| “Introspection trả HTTP 200 là token hợp lệ.” | Phải kiểm JSON `active`; HTTP 200 có thể chứa `active=false`. |
| “`active=false` luôn nghĩa token bị admin revoke.” | Có thể expired, unknown, wrong type, grant invalid hoặc không tiết lộ trạng thái. |
| “AS timeout đồng nghĩa token inactive.” | Không có bằng chứng token state; là verification/dependency failure. |
| “AS HTTP 401 là user token bị sai.” | Có thể RS introspection Client authentication thất bại. |
| “Spring `OpaqueTokenIntrospector` trả null cho inactive.” | Contract thành công trả principal; invalid phải thất bại, không tự coi null là safe default. |
| “Bắt exception rồi cấp anonymous principal sẽ tốt cho UX.” | Nếu route protected vẫn cho qua thì fail-open vulnerability. |
| “Opaque token không thể bị đánh cắp vì không đọc được claims.” | Bearer opaque token vẫn có thể dùng lại nếu raw token lộ. |
| “Token active thì mọi resource được phép.” | Còn issuer, audience, scope, token type, expiration và object policy. |
| “Wrong audience nghĩa AS token inactive.” | Token có thể active ở AS nhưng không hợp lệ cho RS hiện tại. |
| “Scope thiếu nên 401 invalid_token.” | Active token thiếu scope thường là 403 insufficient_scope. |
| “Mọi 401 đều phải refresh token.” | Có thể wrong audience/issuer/Client config; refresh loop có thể gây sự cố. |
| “403 thì cứ refresh để lấy scope cao hơn.” | Refresh cùng grant không tự nâng quyền; cần authorization policy đúng. |
| “Negative-cache mọi lỗi introspection.” | Chỉ negative-cache authoritative inactive nếu policy cho phép; outage không phải inactive. |
| “Không cần TTL cho negative cache.” | Có thể kéo dài false negatives hoặc DoS memory. |
| “Revocation AS tức thì cho mọi RS.” | RS/AS caches và replication có staleness; phải đo SLO. |
| “Positive cache entry trước revoke vẫn đúng mãi.” | Chỉ hợp lệ trong TTL/consistency policy; không kéo dài hết hạn. |
| “Chỉ xóa cache key là đủ.” | In-flight stale write có thể ghi lại active true, cần version/tombstone. |
| “API Gateway kiểm token rồi backend tin mọi verified header.” | Backend cần trusted channel và header sanitization. |
| “`opaqueToken()` của MockMvc kiểm introspection thật.” | Test helper mô phỏng authentication; cần test HTTP với mock AS riêng. |
| “Dùng `@WithMockUser` chứng minh Bearer resolver chạy.” | Không; nó bỏ qua Bearer transport và AS integration. |
| “Ghi raw token trong logs sẽ giúp debug.” | Là credential; dùng request ID/outcome/HMAC fingerprint có quyền. |
| “AS lỗi thì tắt TLS verification cho nhanh.” | Làm mất trust channel, có thể gây token exfiltration. |
| “Token invalid nên response public có thể nêu email người sở hữu.” | Không; tránh metadata/token-existence leaks. |

## 45. Câu hỏi tự kiểm tra

**1.** AS trả HTTP 200 với `{"active":false}`. RS có thể tạo authenticated principal không?  
**Trả lời:** Không. HTTP 200 là thành công của introspection request, còn token bị AS từ chối.

**2.** Có thể kết luận token bị revoke chỉ từ `active=false` không?  
**Trả lời:** Không. Token có thể expired, unknown, wrong type, grant invalid hoặc AS hạn chế tiết lộ với caller.

**3.** AS trả HTTP 401 vì introspection client secret của RS sai. Có phải bearer token inactive không?  
**Trả lời:** Chưa được xác minh; đây là lỗi caller authentication của RS đối với AS, phải fail closed.

**4.** AS timeout, RS không có positive cache còn hợp lệ. Nên làm gì?  
**Trả lời:** Fail closed, trả lỗi dịch vụ phù hợp theo contract và không bịa kết luận token revoked.

**5.** JSON `{"active":"true"}` có đủ để xác thực không?  
**Trả lời:** Không. `active` phải theo Boolean schema; response sai kiểu là protocol failure.

**6.** `OpaqueTokenIntrospector` trả principal cho token inactive có nguy cơ gì?  
**Trả lời:** Bypass authentication; token không hợp lệ có thể được đưa vào security context như đã xác thực.

**7.** Token active đúng scope nhưng audience Billing được gửi tới Tasks. Xử lý?  
**Trả lời:** Tasks từ chối vì sai audience; active tại AS không cấp quyền cross-resource.

**8.** Token active đúng audience, scope `tasks:read` gọi DELETE. Trả status nào điển hình?  
**Trả lời:** 403 `insufficient_scope`, không tự gán token inactive.

**9.** Bearer token được dùng 15 lần trong 5 phút có luôn là malicious replay không?  
**Trả lời:** Không. Bearer access token có thể dùng nhiều lần hợp lệ trong lifetime.

**10.** Positive cache cho token active cần giới hạn bởi gì?  
**Trả lời:** Remaining expiration, cache policy và revocation staleness SLO; thêm invalidation/version khi phù hợp.

**11.** Có thể negative-cache AS timeout như inactive không?  
**Trả lời:** Không. Timeout là lỗi xác minh, không phải authoritative negative token result.

**12.** Vì sao negative cache cần bounded cardinality?  
**Trả lời:** Attacker có thể gửi rất nhiều token giả làm cạn memory/Redis.

**13.** AS revoke rồi RS vẫn có cache active trong 5 giây. Hệ thống có sai chắc chắn không?  
**Trả lời:** Phụ thuộc revoke SLO/policy; phải đo thực tế và giảm TTL/invalidation nếu vi phạm yêu cầu.

**14.** Vì sao chỉ `DEL` cache lúc revoke chưa đủ?  
**Trả lời:** In-flight introspection/read cũ có thể ghi lại active=true; cần version/tombstone/CAS hoặc biện pháp tương đương.

**15.** `401` của Tasks RS có giống `401` của AS introspection endpoint không?  
**Trả lời:** Không. Tasks 401 là response tới OAuth Client; AS 401 có thể là lỗi xác thực RS khi gọi introspection.

**16.** Có nên gửi raw token đến một introspection URL do request chỉ định không?  
**Trả lời:** Không. Đó là nguy cơ token exfiltration/SSRF; phải dùng trusted AS configuration.

**17.** Một unit test `opaqueToken()` cho HTTP 200 có chứng minh server xử lý `active=false` đúng không?  
**Trả lời:** Không; cần integration test với AS mock trả active=false và gửi raw Bearer token.

**18.** Khi Client gặp 401 vì expired token, có nên retry vô hạn cùng token không?  
**Trả lời:** Không; Client cần refresh/reauthorize đúng grant và giới hạn retry, tránh refresh rotation race.

**19.** Nếu Client gặp 503 introspection outage, có nên làm mới token hàng trăm lần?  
**Trả lời:** Không. Phải backoff, tôn trọng retry budget và phân biệt dependency outage với invalid token.

**20.** Có thể in `token.substring(0,8)` vào logs để debug không?  
**Trả lời:** Tránh in bất kỳ raw token segment nào khi không có lý do bảo mật đã review; dùng protected fingerprint hoặc request ID.

**21.** RS có thể dùng Client ID làm user ID để kiểm quyền object không?  
**Trả lời:** Không. `client_id` là OAuth Client metadata; subject có thể là user/service tùy grant, cần domain identity mapping.

**22.** `active=false` có làm AS xóa token record ngay không?  
**Trả lời:** Không nhất thiết. AS có thể cần revoked/consumed tombstones và audit để ngăn replay/restore; retention là policy riêng.

**23.** Vì sao protected route không được fallback anonymous khi introspection lỗi?  
**Trả lời:** Vì chưa xác minh token, cho phép anonymous truy cập sẽ là fail-open; public routes phải do security policy quy định riêng.

**24.** Nếu response trả `active=true` nhưng `exp` đã qua, RS có nên chấp nhận không?  
**Trả lời:** Không theo contract yêu cầu expiration; đây là inconsistency, RS phải không kéo dài token quá hạn và cần điều tra AS behavior.

**25.** Điều quan trọng nhất khi thiết kế xử lý inactive token trong Spring Security?  
**Trả lời:** **Deny chính xác khi AS xác nhận inactive, phân loại khác biệt với lỗi xác minh, không tạo principal trong mọi failure, kiểm audience/scope/object policy và bảo đảm cache/revocation không làm token hết hạn/thu hồi được cấp quyền trở lại.**

## 46. Bài thực hành

### 46.1. Bài A — AS trả inactive

Dựng Spring Boot RS với `application.yml` opaque resource server. Dùng mock AS:

```text
POST /oauth2/introspect -> HTTP 200 {"active":false}
```

Gửi Bearer test token tới `GET /api/tasks/me`. Assert controller không chạy và API trả 401 theo contract.

### 46.2. Bài B — Chuyển từ inactive sang dependency error

Đổi mock AS từ `active=false` sang HTTP 500, timeout, HTTP 401 caller authentication. Assert request vẫn bị từ chối nhưng telemetry outcome **khác** `INACTIVE_TOKEN`.

### 46.3. Bài C — Audience và scope

Cho AS trả `active=true` với aud Billing/scope Tasks. RS Tasks phải reject aud. Sau đó aud Tasks nhưng thiếu `tasks:read` thì route GET bị 403. Chứng minh hai authorization layers riêng biệt.

### 46.4. Bài D — Cache đúng cách

Tạo một decorator cache có bounded TTL, protected key digest và recipient partition. Test negative cache chỉ lưu confirmed `active=false`, còn timeout không trở thành negative token state.

### 46.5. Bài E — Revocation SLO

Phát synthetic token, gọi RS để cache `active=true`, revoke tại AS rồi đo thời điểm RS deny trên nhiều nodes. Thử stale in-flight write xảy ra sau invalidation; verify version/tombstone/epoch xử lý đúng.

### 46.6. Bài F — Client retry

Tạo Client giả lập có 20 concurrent GET calls và expired access token. Implement single-flight refresh và retry budget; bảo đảm chỉ một refresh thay vì 20 requests đồng thời và không lặp vô hạn.

## 47. Tài liệu tham khảo

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): trường `active`, thông tin token, AS caller authorization và cân nhắc disclosure.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): `Authorization: Bearer`, HTTP `401/403`, `invalid_token` và `insufficient_scope`.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): vai trò AS/Client/RS, grants, access/refresh tokens và Client authentication.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi token và ảnh hưởng tới các token/grants liên quan.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): thực hành an toàn Bearer/refresh tokens, sender constraints, token leakage/threat mitigation.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): audience/resource scoping giúp ngăn token substitution.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-bound access/refresh tokens, proof validation và replay protection.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS sender binding/client authentication.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT resource-server validation so với opaque/introspection.
- [Spring Security Reference — Servlet OAuth 2.0 Resource Server, Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection, principals, scopes và custom introspection.
- [Spring Security Reference — Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html): `FilterChainProxy`/`SecurityFilterChain` và authentication flow.
- [Spring Security Reference — Bearer Token Authentication](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html): Bearer token transport/extraction.
- [Spring Security Reference — Servlet Testing](https://docs.spring.io/spring-security/reference/servlet/test/index.html): MockMvc testing và OAuth2 resource server tests.
- [Spring Boot Reference — Spring Security](https://docs.spring.io/spring-boot/reference/web/spring-security.html): Resource Server auto-configuration và integration theo Boot version.

**Kết luận:** **Xử lý inactive token** trong `OpaqueTokenIntrospector` không phải việc chuyển mọi lỗi thành một Boolean `false`. Khi AS trả **HTTP 200 với `active=false`**, RS phải **từ chối xác thực token và không tạo authenticated principal**. Khi AS timeout, trả HTTP 5xx, caller credential sai hoặc response không đúng schema, RS cũng **không được cấp quyền**, nhưng cần phân loại là **verification/dependency failure** để tránh giả kết luận token revoked và không làm sai cache. Chỉ khi có **verified evidence còn hiệu lực**, đúng issuer/audience/token type/expiry và đủ scope/object/tenant permissions, request mới được đi tiếp. Kết hợp **fail closed, log an toàn, positive/negative cache đúng ranh giới, revocation SLO, integration tests với mock AS và xử lý Client 401/403/503 có giới hạn** để bảo vệ opaque access token suốt vòng đời.
