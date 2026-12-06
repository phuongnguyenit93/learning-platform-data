# Luồng từ Client đến Resource Server với opaque access token

## 1. Mục tiêu: theo dấu một request được bảo vệ từ đầu đến cuối

Một người dùng mở ứng dụng đặt hàng, đăng nhập, xem đơn hàng rồi gửi yêu cầu hủy đơn. Ứng dụng cần chứng minh với API rằng nó đang mang một access token hợp lệ, token được cấp cho đúng resource, có scope phù hợp và chưa bị thu hồi.

Với **opaque access token**, Client nhận một chuỗi token tham chiếu do Authorization Server (AS) quản lý. Client gửi chuỗi đó tới Resource Server (RS) trong HTTP Bearer header. RS không tự giải mã token để tin claims; nó xác minh trạng thái bằng introspection với AS, sau đó áp dụng authorization policy của API.

Bài **“Luồng từ client đến resource”** thuộc chương **“Tổng kết opaque token”** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Module giúp hiểu opaque access token trong OAuth 2.0, phân biệt với JWT và cách RS xác minh hiệu lực thông qua introspection; đồng thời thiết kế scope, audience, expiration, revocation, caching và resilience.

Sau bài này, người học có thể:

- Mô tả đúng vai trò Client, Resource Owner, Authorization Server và Resource Server.
- Theo dõi Authorization Code + PKCE từ đăng nhập đến gọi API.
- Giải thích vì sao opaque token phải được introspect.
- Phân biệt authentication, token validation và business authorization.
- Xác định nơi kiểm scope, audience, expiry, revocation và sender binding.
- Thiết kế cache, error handling, observability và test end-to-end.

## 2. Bốn vai trò trong OAuth 2.0

| Vai trò | Trách nhiệm trong luồng |
| --- | --- |
| Resource Owner | Người dùng hoặc chủ thể có quyền cho phép truy cập resource |
| Client | Ứng dụng xin access token và gửi token tới API |
| Authorization Server (AS) | Xác thực/ủy quyền theo grant, phát token, quản lý trạng thái và cung cấp introspection/revocation |
| Resource Server (RS) | Bảo vệ API, xác minh access token và quyết định request có được phép hay không |

Ví dụ:

- Người dùng là Resource Owner.
- orders-web là OAuth Client.
- https://auth.example.test là AS.
- https://orders.example.test là RS/audience.

Một AS và RS có thể do cùng tổ chức vận hành, nhưng vẫn là hai vai trò logic khác nhau. RS không được tin token chỉ vì Client gửi từ một domain quen thuộc.

## 3. Sơ đồ tổng thể: Client → AS → RS → resource

```mermaid
sequenceDiagram
    autonumber
    actor U as Resource Owner
    participant C as Client
    participant A as Authorization Server
    participant R as Resource Server
    participant D as Protected Data
    U->>C: Start sign-in
    C->>A: Authorization request + PKCE challenge
    A->>U: Authenticate and obtain consent
    U->>A: Approve requested access
    A-->>C: Authorization code
    C->>A: Code + PKCE verifier
    A-->>C: Opaque access token
    C->>R: API request + Bearer token
    R->>A: Introspect token (authenticated RS)
    A-->>R: active + permitted metadata
    R->>R: Validate audience, scope, time and policy
    R->>D: Read/update authorized resource
    D-->>R: Result
    R-->>C: Protected response
```

Đây là luồng logic. Một số chi tiết triển khai như consent, token exchange, gateway, cache hoặc sender-constraining có thể thay đổi theo hệ thống. Các điểm trust và trách nhiệm xác minh vẫn phải được xác định rõ.

## 4. Trình tự chính và nơi xảy ra mỗi quyết định

| Bước | Thành phần | Hành động | Điều cần bảo đảm |
| --- | --- | --- | --- |
| 1 | Client | Bắt đầu authorization request | Redirect URI và PKCE đúng |
| 2 | AS | Xác thực Resource Owner/consent | Chính sách đăng nhập và quyền cấp |
| 3 | Client + AS | Đổi authorization code | Code hợp lệ, đúng Client/redirect URI/PKCE |
| 4 | AS | Phát opaque access token | Scope, audience, lifetime và grant đúng |
| 5 | Client | Gửi Bearer token tới RS | TLS, đúng resource, không lộ token |
| 6 | RS | Extract token và introspect | RS authenticate với AS |
| 7 | AS | Trả trạng thái token | active phản ánh trạng thái có thẩm quyền |
| 8 | RS | Kiểm metadata và policy | Audience, scope, time, binding, tenant |
| 9 | RS | Thực thi business authorization | Object/tenant ownership và thao tác |
| 10 | RS | Trả response | Error semantics và không lộ credential |

Điểm quan trọng: **AS quyết định token có active hay không; RS quyết định token active đó có đủ quyền cho resource/action cụ thể không.**

## 5. Bước 1 — Client tạo Authorization Code + PKCE request

Với ứng dụng web/mobile public Client, Authorization Code + PKCE thường là lựa chọn phù hợp. Client tạo code_verifier ngẫu nhiên, tính code_challenge, lưu verifier trong giao dịch đăng nhập và chuyển browser tới AS.

Request minh họa:

```http
GET /authorize?
  response_type=code&
  client_id=orders-web&
  redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&
  scope=openid%20orders.read%20orders.write&
  state=<random-state>&
  code_challenge=<base64url-sha256-challenge>&
  code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
```

Đây là ví dụ đã xuống dòng để dễ đọc; request thật phải encode query đúng. openid thuộc OIDC khi Client cần authentication/ID token; API access vẫn dùng access token có audience/scope riêng.

Client phải kiểm tra state để chống login CSRF và ràng buộc callback với browser transaction. Dùng PKCE S256; không dùng plain verifier nếu không có lý do tương thích được duyệt.

## 6. Bước 2 — AS xác thực người dùng và áp dụng consent/policy

AS xác thực Resource Owner bằng cơ chế đăng nhập mà AS hỗ trợ. Sau đó AS đánh giá:

- Client được phép dùng grant type nào?
- Redirect URI có khớp chính xác đăng ký không?
- Scope yêu cầu có được phép cấp không?
- Resource/audience đích là gì?
- User, Client, tenant và grant có đang active không?
- Có cần consent hoặc step-up authentication không?

Client không thể tự cấp thêm scope bằng cách gửi scope=admin. AS chỉ phát quyền đã được policy cho phép.

## 7. Bước 3 — Client đổi authorization code lấy token

Client gửi authorization code tới token endpoint cùng code_verifier. Confidential Client còn phải authenticate theo phương thức được đăng ký; public Client không thể bảo vệ client secret như confidential Client.

Request minh họa:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
client_id=orders-web&
code=<authorization-code>&
redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&
code_verifier=<original-random-verifier>
```

AS kiểm code, Client, redirect URI, PKCE verifier và trạng thái grant. Authorization code là credential dùng một lần theo flow; không gửi code tới Resource Server.

## 8. Bước 4 — AS phát opaque access token

Response minh họa:

```json
{
  "access_token": "<opaque-random-reference>",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders.read orders.write",
  "refresh_token": "<refresh-token-if-issued>"
}
```

Đây là response minh họa. Việc có refresh token, scope trong response, lifetime và format phụ thuộc grant/policy/AS. Client coi access token là chuỗi credential; không tự decode hoặc tự sửa token.

AS cần:

- Sinh token có entropy cao bằng CSPRNG.
- Ràng buộc token với Client, grant, audience/resource, scope và expiry.
- Lưu token state an toàn để introspection/revocation.
- Bảo vệ token trong database, logs và backups.
- Phát refresh token chỉ khi grant/client policy cho phép.

## 9. Opaque token thực chất là gì?

Opaque/reference token là chuỗi định danh mà RS không thể tự xác minh bằng cách parse claims. Giá trị token có thể là chuỗi ngẫu nhiên hoặc một reference được thiết kế riêng; Client không cần biết cấu trúc nội bộ.

Ví dụ:

```text
access_token = "r4ndom-reference-value"
```

Chuỗi ví dụ trên không phải token thật. Không dựa vào độ dài, dấu chấm hoặc ký tự để suy ra token active. Không tự base64-decode hay parse token rồi cấp quyền.

**Opaque không đồng nghĩa token không có state.** AS thường lưu hoặc có thể tra cứu metadata như subject, client, grant, scope, audience, expiry và revoke status.

## 10. Bước 5 — Client gửi access token tới đúng API

Client gọi API qua TLS:

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer <opaque-access-token>
Accept: application/json
```

Các nguyên tắc:

- Dùng HTTPS/TLS; không gửi Bearer token qua HTTP thường.
- Gửi token trong Authorization header, không đặt trong URL/query string.
- Không gửi refresh token hoặc ID token tới API.
- Chỉ gửi access token tới resource/audience đã được cấp.
- Không log Authorization header ở Client, proxy, gateway hoặc RS.
- Không retry vô hạn bằng token đã bị từ chối.

Bearer token là credential: ai sở hữu bản sao token đều có thể dùng token, trừ khi có sender-constraining được thực thi đúng.

## 11. Bước 6 — RS trích xuất Bearer token

RS hoặc gateway nhận HTTP request, kiểm tra Bearer scheme và trích xuất token. Nếu header thiếu, malformed hoặc dùng scheme không được hỗ trợ, authentication không thành công.

Ví dụ:

```text
Authorization: Bearer abc123

scheme = Bearer
credential = abc123
```

Không đưa raw token vào exception message, access log, tracing span hoặc metric label. Nếu cần correlation, dùng request ID không chứa credential; token digest/reference chỉ dùng trong hệ thống nội bộ có kiểm soát.

## 12. Bước 7 — RS authenticate với introspection endpoint

RS gọi RFC 7662 Token Introspection endpoint của AS. RS là caller được phép introspect; Client cuối không được tự do dùng endpoint này để tra cứu token của người khác.

Request minh họa:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <orders-rs-client-credentials>

token=<url-encoded-opaque-access-token>
```

RS cần:

- Gọi đúng endpoint AS đã cấu hình tin cậy.
- Authenticate bằng credential dành cho RS.
- Dùng TLS và verify server certificate.
- Có timeout, connection pool, circuit breaker và bounded retry.
- Không log form body hoặc Authorization header.
- Phân biệt lỗi AS/caller credential với token inactive.

Introspection credential là credential riêng của RS; không dùng access token của user làm client authentication.

## 13. Bước 8 — AS trả introspection response

Response active minh họa:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "sub": "user-17",
  "client_id": "orders-web",
  "aud": ["https://orders.example.test"],
  "scope": "orders.read orders.write",
  "iat": 1796446800,
  "exp": 1796447700
}
```

Response inactive:

```json
{
  "active": false
}
```

Theo RFC 7662, active là boolean bắt buộc trong introspection response. Các metadata khác phụ thuộc AS, token và contract. Không giả định mọi AS luôn trả đủ iss, aud, exp hoặc custom claims nếu chưa thống nhất.

active=true có nghĩa AS coi token active theo policy tại thời điểm introspection. Nó **không tự chứng minh** token dành cho RS hiện tại, có scope đủ hoặc được phép thao tác trên object cụ thể.

## 14. Bước 9 — RS kiểm tra token state và metadata

Thứ tự kiểm tra khuyến nghị:

1. Introspection response hợp lệ và đến từ AS được tin cậy.
2. active == true.
3. Issuer/resource context khớp trust configuration nếu contract có metadata tương ứng.
4. Audience chứa resource hiện tại.
5. Expiry chưa qua theo clock policy; kiểm exp nếu contract yêu cầu/cung cấp.
6. Scope đủ cho endpoint/action.
7. Sender binding hợp lệ nếu token bị ràng buộc DPoP/mTLS.
8. Tenant/account/object/business authorization đạt.

Nếu active=false, reject token. Không dùng principal/cache cũ để thay response inactive. Nếu response malformed hoặc thiếu required metadata, xử lý theo contract và fail closed.

## 15. Bước 10 — Audience: token dành cho resource nào?

Audience giới hạn nơi token có thể được sử dụng. Ví dụ token có:

```json
{
  "active": true,
  "aud": ["https://orders.example.test"]
}
```

orders-api có thể chấp nhận audience này. billing-api phải reject nếu expected audience của nó là https://billing.example.test.

Không chấp nhận token chỉ vì:

- Cùng AS/issuer.
- Cùng subject.
- Cùng Client.
- Token đang active.
- Scope name trông tương tự.

Mỗi RS có expected audience cụ thể. Nếu AS hỗ trợ resource indicators hoặc audience parameter, Client yêu cầu resource theo contract; AS vẫn quyết định có cấp token cho resource đó hay không.

## 16. Bước 11 — Scope: token được phép làm gì?

Scope biểu diễn quyền đã được cấp cho Client/resource. Ví dụ:

```text
orders.read
orders.write
orders.cancel
```

Mapping minh họa:

| HTTP operation | Scope yêu cầu |
| --- | --- |
| GET /api/orders/** | orders.read |
| POST /api/orders/** | orders.write |
| POST /api/orders/*/cancel | orders.cancel |

Không suy rộng orders.read thành orders.write. Không coi admin role do Client tự gửi trong JSON/header là scope đã được AS cấp. Scope là một phần authorization; object ownership và tenant policy vẫn cần kiểm riêng.

## 17. Bước 12 — Authentication khác authorization

Hai câu hỏi riêng:

- **Authentication:** token có active, đúng issuer/resource, chưa hết hạn và sender hợp lệ không?
- **Authorization:** subject/client có scope, tenant membership và quyền thao tác lên resource cụ thể không?

Ví dụ:

```text
Token:
  active = true
  aud = orders-api
  scope = orders.read
  sub = user-17

Request:
  GET /api/orders/42

Token checks: PASS
Scope check: PASS
Tenant/object ownership: FAIL

Decision: DENY
```

Token hợp lệ không có nghĩa user được đọc mọi đơn hàng. RS phải kiểm ownership, tenant và policy nghiệp vụ trước khi trả dữ liệu.

## 18. Bearer token là credential cần bảo vệ

Với Bearer token, possession thường đủ để sử dụng token. Nếu attacker lấy được token từ browser storage, proxy log, crash dump, screenshot, URL hoặc thiết bị thất lạc, attacker có thể replay token cho tới khi token hết hạn hoặc bị chặn.

Các kiểm soát cần có:

- TLS trên toàn đường truyền, kể cả giữa gateway và RS.
- Không đưa token vào URL, query string, referrer, analytics hoặc telemetry.
- Redact Authorization header và introspection form body ở mọi logging layer.
- Giữ token trong memory hoặc secure storage phù hợp với loại Client.
- Dùng access token lifetime ngắn theo risk model.
- Đánh giá DPoP/mTLS nếu bearer replay risk cao.
- Revoke token/grant khi có logout hoặc compromise theo policy.

Opaque token không tự ngăn replay. Tên gọi opaque chỉ nói về cách RS nhìn thấy token, không phải cơ chế sender binding.

## 19. Bước 13 — Kiểm tra expiration

AS cấp token với thời hạn. Khi introspection contract trả exp, RS cần kiểm thời gian hiện tại trước khi chấp nhận principal:

```text
now < exp  -> token may still be time-valid
now >= exp -> token expired, reject
```

Ví dụ:

```text
issued_at = 10:00:00
expires_at = 10:15:00
request_at = 10:14:59 -> time-valid
request_at = 10:15:00 -> expired
```

Đây là ví dụ minh họa. Clock skew phải được giới hạn và đồng bộ NTP. Không tự kéo dài expiry chỉ vì AS timeout hoặc cache entry còn tồn tại.

RFC 7662 không bắt buộc mọi introspection response phải chứa exp; nếu RS cần exp để áp hard deadline, đó phải là AS–RS contract. Khi thiếu metadata bắt buộc, reject theo contract hoặc không cache positive result.

## 20. Bước 14 — Thu hồi access token

Khi người dùng logout thiết bị, quản trị viên disable phiên hoặc phát hiện credential bị lộ, Client/authorized component có thể gọi RFC 7009 Token Revocation endpoint.

Request minh họa:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-credentials>

token=<url-encoded-token>&token_type_hint=access_token
```

AS xác thực Client, tìm token trong phạm vi được phép và cập nhật trạng thái revoke. Nếu token không tồn tại hoặc đã inactive, response success theo semantics của RFC giúp tránh tiết lộ token existence.

Response HTTP 200 **không chứng minh** mọi RS đã nhận revoke, cache đã invalidated hoặc request đang chạy đã bị hủy. Nó là kết quả của revocation endpoint; enforcement phải được xác minh ở RS.

## 21. Bước 15 — Introspection sau revoke phải trả inactive

Sau khi AS commit revoke, introspection cho token đó cần trả:

```json
{
  "active": false
}
```

RS phải từ chối token inactive, không tái sử dụng cached principal cũ như thể AS vẫn trả active. Unknown, expired và revoked thường đều được biểu diễn bằng inactive; không cần tiết lộ lý do chi tiết cho caller.

Một token active nhưng sai audience hoặc thiếu scope cũng phải bị từ chối ở RS. Revocation, authentication và authorization là các lớp kiểm soát khác nhau.

## 22. Revoke token, grant hay refresh-token family?

Trước khi triển khai, xác định phạm vi:

| Phạm vi | Tình huống | Hành vi |
| --- | --- | --- |
| Access token | Một token bị lộ | Thu hồi token cụ thể |
| Refresh token | Refresh credential bị lộ | Thu hồi refresh credential; AS xử lý access token liên quan theo grant policy |
| Grant/session | Logout một thiết bị | Thu hồi các token thuộc session/grant đó |
| Client | Client credential compromise | Chặn issuance và xử lý grant/token thuộc Client |
| User/account | Tài khoản bị disable | Vô hiệu hóa authorization theo account policy |

Theo RFC 7009, khi revoke refresh token, AS SHOULD vô hiệu hóa access token dựa trên cùng authorization grant nếu AS hỗ trợ; khi revoke access token, AS MAY revoke refresh token tương ứng. Phải kiểm tra behavior thực tế của AS và ghi rõ contract.

Nếu chỉ revoke access token mà refresh token vẫn active, Client hoặc attacker có refresh token có thể xin access token mới. Vì vậy logout/session revocation cần xem xét grant và token family, không chỉ access token đang được gửi.

## 23. Spring Security 6: Resource Server opaque

Spring Security Resource Server có thể xử lý Bearer token và gọi introspection thông qua opaque token support.

Cấu hình properties minh họa:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-rs
          client-secret: secret-manager-injected-at-runtime
```

Secret phải được inject từ secret manager/workload identity, không commit vào repository. Production cần cấu hình TLS verification, timeout, connection pool, credential rotation và metrics.

Filter chain minh họa:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersResourceServerSecurity {
  @Bean
  SecurityFilterChain ordersApi(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/api/orders/**")
        .csrf(AbstractHttpConfigurer::disable)
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2.opaqueToken(
            org.springframework.security.config.Customizer.withDefaults()))
        .build();
  }
}
```

Đây là mẫu Servlet API cho stateless Bearer API không dựa vào browser cookie/session. Chỉ disable CSRF trong bối cảnh đó; nếu dùng cookie authentication, phải giữ và cấu hình CSRF phù hợp. Chain chỉ match orders path; ứng dụng cần fallback chain bảo vệ URL còn lại.

Spring Security dùng opaque token introspector để xác minh token. Scope được map thành authority theo converter/default behavior của phiên bản và cấu hình đang dùng; hãy kiểm bằng test, không giả định mọi custom AS response có cùng mapping.

## 24. OpaqueTokenIntrospector và thứ tự xác thực

Về mặt khái niệm, filter path gồm:

```text
HTTP Authorization header
  -> BearerTokenAuthenticationFilter
  -> BearerTokenAuthenticationToken
  -> OpaqueTokenAuthenticationProvider
  -> OpaqueTokenIntrospector
  -> OAuth2AuthenticatedPrincipal
  -> GrantedAuthorities
  -> AuthorizationFilter
  -> Controller / Service
```

Introspector phải delegate tới AS đã cấu hình tin cậy. Khi AS trả inactive, authentication thất bại. Khi AS timeout, RS không được tự tạo principal từ token string hoặc cached state vô hạn.

Custom introspector có thể bổ sung audience validation, required metadata, cache hoặc mapping. Mỗi custom behavior cần test; không bỏ issuer/resource trust chỉ vì token là opaque.

## 25. Bước 16 — Cache introspection có giới hạn

Positive cache lưu snapshot active=true. Nó giảm network call nhưng có thể giữ state cũ sau revoke.

Giới hạn TTL:

```text
positive_ttl =
  min(configured_max_ttl,
      token_expiry - now,
      approved_revocation_staleness_budget)
```

Ví dụ nếu revoke SLO là 5 giây thì positive cache TTL 60 giây không đáp ứng yêu cầu. TTL cũng phải xét replica lag, event propagation, invalidation processing và race của in-flight loader.

Không dùng expire-after-access để mỗi request kéo dài tuổi snapshot. Kiểm hard deadline và token expiry trên từng cache hit.

Nếu AS contract không có expiry mà RS cần giới hạn cache, hãy xác định maximum age theo contract/policy hoặc không cache positive. Không tự tạo expiry tùy ý.

## 26. Cache key phải đại diện cho token và trust context

Không dùng subject, username hoặc client_id làm cache key. Một subject có thể có nhiều token khác nhau về scope, audience, expiry và revoke state.

Một thiết kế tham khảo:

```text
cache_key = HMAC-SHA-256(
  secret,
  trusted_issuer_alias || trusted_resource_alias || raw_token
)
```

HMAC giúp không phải lưu raw token làm cache key. Nó không xác minh token active. Secret cần rotation và bảo vệ; issuer/resource alias lấy từ deployment trust configuration, không lấy từ header do Client tự đặt.

Không đưa raw token, digest hoặc subject vào metric labels. Nếu cần internal reference cho event invalidation, dùng identifier có purpose/retention rõ ràng.

## 27. Cache invalidation và race condition

Một introspection request có thể bắt đầu trước revoke, trả active=true muộn và ghi lại cache sau khi event đã xóa entry.

```mermaid
sequenceDiagram
    participant L as RS cache loader
    participant A as Authorization Server
    participant E as Revoke event consumer
    L->>A: Introspect T1
    Note over A: Reads active=true
    A-->>L: Delayed active=true response
    E->>L: Revoke event for T1
    E->>L: Write tombstone and invalidate
    L->>L: Loader attempts cache write
    Note over L: Reject old generation/fenced write
```

Chỉ gọi cache invalidate chưa đủ nếu loader đang chạy vẫn có thể ghi kết quả cũ. Cần:

- Tombstone/deny marker có precedence cao hơn positive entry.
- State version/generation hoặc fencing token.
- Consumer idempotent và kiểm ordering.
- Durable event delivery và replay/reconciliation.
- Hard TTL làm giới hạn cuối nếu invalidation bị chậm.

Event không chứa raw access token. Nếu dùng token reference extension giữa AS và RS, version hóa contract và giới hạn quyền truy cập.

## 28. Multi-pod và multi-region

Mỗi RS pod có thể giữ local cache riêng. Revoke event cần tới mọi instance, gateway và sidecar có thể chấp nhận token.

```text
AS commit revoke
  -> transactional outbox
  -> event broker
  -> RS pod 1: tombstone + cache invalidate
  -> RS pod 2: tombstone + cache invalidate
  -> RS pod 3: tombstone + cache invalidate
  -> gateway / sidecar / other region
```

Transactional outbox giúp không mất event trong khoảng giữa DB commit và publish. Consumer phải hỗ trợ duplicate, out-of-order, retry, dead-letter và replay.

Nếu event bus outage, cache chỉ được dùng trong hard TTL đã duyệt; hết TTL thì introspect lại hoặc fail closed. Đừng tuyên bố revoke SLO đạt nếu một region chưa được probe.

## 29. Bước 17 — Xử lý lỗi AS và dependency

| Tình huống | Hành vi RS |
| --- | --- |
| Introspection trả active=false | Reject token |
| Token expired | Reject token |
| Thiếu scope | Authentication có thể thành công, authorization trả 403 |
| Sai audience | Reject token |
| AS timeout, cache miss | Không tạo principal; fail closed |
| AS 5xx/429 | Bounded retry/circuit breaker; không giả thành active/inactive |
| Event consumer lag | Alert; không tuyên bố propagation đã hoàn tất |
| JWKS outage trong hệ thống opaque | Không liên quan trực tiếp tới introspection |

Invalid token thường trả 401. Thiếu scope thường trả 403. Dependency không thể xác minh có thể cần response 503 theo API contract. Không nói token expired nếu nguyên nhân thật là AS timeout.

**Fail closed không có nghĩa che giấu lỗi vận hành.** Logs/metrics nội bộ phải phân biệt inactive token, AS outage, RS credential error và malformed response mà không chứa raw credential.

## 30. Opaque và JWT trong cùng luồng

| Câu hỏi | Opaque/reference | JWT/self-contained |
| --- | --- | --- |
| RS xác minh bằng gì? | Introspection với AS | Signature + issuer/audience/time/profile validation |
| Cần remote call mỗi request? | Thường khi cache miss | Không nếu offline validation |
| Revocation | AS state có thể cập nhật; cache/event vẫn tạo lag | Offline token có thể còn hợp lệ tới exp nếu không có state bổ sung |
| Key operation | Introspection caller credential | Signing key, JWKS, rotation |
| Privacy | Token string không tự tiết lộ claims | JWS payload thường đọc được |
| Outage chính | AS/network/replica/cache | JWKS/key rotation; online state nếu cần revoke |

JWT là định dạng token, không phải synonym của OAuth access token. ID token không thay access token. Opaque token cũng không tự động an toàn hơn; cả hai đều cần issuer/resource trust, scope, lifetime và authorization policy.

## 31. Bước 18 — Sender-constrained token khi Bearer replay risk cao

DPoP (RFC 9449) hoặc mTLS-bound access token (RFC 8705) có thể ràng buộc token với key/certificate của Client. Khi đó RS/gateway kiểm sender proof hoặc certificate binding cùng token state.

Sender constraint giảm khả năng kẻ chỉ lấy được token có thể replay. Nó không thay thế:

- Introspection/active-state check.
- Expiration và revocation.
- Audience và scope validation.
- DPoP proof/replay/nonce checks hoặc mTLS certificate checks trên request.
- Tenant/object/business authorization.

Nếu key/certificate bị compromise, attacker có thể có khả năng tạo proof hợp lệ. Đừng cache một proof thành quyền dùng cho request sau.

## 32. Observability: đo cả token state lẫn request outcome

Metric gợi ý (tên do ứng dụng định nghĩa):

```text
oauth_rs_introspection_requests_total{resource_server, outcome}
oauth_rs_introspection_latency_seconds{resource_server}
oauth_rs_introspection_cache_total{resource_server, result}
oauth_rs_token_rejections_total{resource_server, reason_class}
oauth_rs_revocation_consumer_lag_seconds{resource_server, region}
oauth_rs_revocation_staleness_seconds{resource_server, region}
oauth_rs_new_accepts_after_revoke_total{resource_server, region}
```

Không dùng raw token, sub, email, session ID hoặc tenant ID động làm labels. Dùng label hữu hạn như resource profile, region và reason class.

Dashboard cần hiển thị:

- Introspection latency p50/p95/p99 và error rate.
- Cache hit/miss, positive entry age và invalidation count.
- AS availability, caller credential failures và circuit breaker state.
- Revoke event publish/consumer lag theo region.
- Synthetic probe cho token revoked trên mọi pod.
- 401 invalid_token tách khỏi 403 insufficient_scope và dependency-unavailable.
- Token expiry/revoke outcome và refresh failures ở dạng aggregate.

## 33. Revocation SLO: đo từ commit tới lần accept cuối

Định nghĩa:

```text
revocation_staleness =
  last successful NEW authentication at any in-scope RS
  - authoritative AS revocation commit time
```

Ví dụ SLO nội bộ:

```text
AS commit revoke:                12:00:00.000
Last RS pod accepts new request: 12:00:03.200
Observed staleness:              3.2 seconds
Approved SLO:                    <= 5 seconds
Result:                          PASS
```

Đây là ví dụ, không phải thời hạn do RFC quy định. SLO phải nêu rõ có áp dụng khi AS/broker/region lỗi không và có bao gồm transaction đã authenticate trước revoke hay chỉ request xác thực mới.

Không đo bằng HTTP 200 của revoke endpoint. Cần probe mọi pod/region/gateway và phát hiện telemetry missing riêng.

## 34. Test end-to-end: chứng minh token đi qua đúng trust path

| ID | Kịch bản | Kỳ vọng |
| --- | --- | --- |
| E01 | Authorization Code + PKCE hợp lệ | AS phát token theo policy |
| E02 | PKCE verifier sai | Token endpoint reject |
| E03 | Bearer token active, đúng aud/scope | API cho phép theo business policy |
| E04 | Token unknown/revoked | Introspection inactive, RS 401 |
| E05 | Token expired | RS reject |
| E06 | Audience sai | RS reject |
| E07 | Scope thiếu | 403 insufficient_scope |
| E08 | Subject không sở hữu object | Business authorization deny |
| E09 | AS timeout, cache miss | Không tạo principal |
| E10 | Positive cache gần hard TTL | Không vượt freshness budget |
| E11 | Revoke event đến trong lúc loader chạy | Không resurrect positive entry |
| E12 | Event duplicate/out-of-order | Consumer idempotent, version đúng |
| E13 | Pod không nhận event | Probe phát hiện, hard TTL/fallback bảo vệ |
| E14 | Refresh token của grant đã revoke | Không phát access token mới |
| E15 | Raw token xuất hiện trong log | Security test fail |

Test phải gửi Authorization header qua Spring Security filter chain thật. Không dùng mock principal thay thế nếu mục tiêu là kiểm Bearer extraction, introspection hoặc revocation.

## 35. Runbook ngắn: token đã revoke nhưng API vẫn trả dữ liệu

1. Xác định token/grant bằng internal reference; không yêu cầu raw token qua ticket.
2. Xác nhận AS authoritative revoke commit time và phạm vi revoke.
3. Probe từng RS pod, region, gateway và sidecar.
4. Kiểm replica lag, event outbox/consumer lag và dead-letter.
5. Kiểm positive cache age, hard TTL, tombstone và in-flight loader race.
6. Kiểm refresh token/grant family có phát token mới không.
7. Contain bằng revoke/tombstone/deny marker theo incident policy.
8. Đo last successful authentication và xác định SLO breach.
9. Xác minh token độc lập không bị ảnh hưởng.
10. Thêm regression test, lưu evidence và cập nhật runbook.

Nếu stale acceptance vượt security SLO, xử lý như security incident. Không chờ cache tự hết hạn khi có containment an toàn được phê duyệt.

## 36. Checklist khi review một request từ Client đến resource

| Câu hỏi | Bằng chứng |
| --- | --- |
| Client dùng đúng grant và PKCE? | Authorization/token endpoint tests |
| Token được cấp cho đúng resource? | Expected audience |
| Client gửi đúng loại credential? | Access token tới API; refresh token tới AS |
| Bearer token đi qua TLS? | TLS configuration/probe |
| RS authenticate với đúng AS? | Trusted introspection endpoint/RS credentials |
| Introspection response active? | RFC 7662 contract test |
| Issuer/audience/scope/time đúng? | Negative test vectors |
| Object/tenant authorization đạt? | Business policy tests |
| Revocation được truyền tới mọi instance? | Event/replica/cache SLO probe |
| AS outage xử lý thế nào? | Timeout/circuit/fail-closed tests |
| Token/claims có lộ trong logs? | Redaction scan |
| Có thể chứng minh request bị reject sau revoke? | End-to-end test evidence |

## 37. Câu hỏi tự kiểm tra

1. Bốn vai trò OAuth 2.0 tham gia vào luồng opaque token là gì?
2. Authorization Code + PKCE diễn ra trước hay sau API request?
3. Vì sao Client không cần hiểu cấu trúc opaque token?
4. Vì sao RS cần authenticate khi gọi introspection?
5. RFC 7662 yêu cầu trường nào trong response?
6. active=true có tự cấp quyền đọc mọi resource không?
7. Audience khác scope như thế nào?
8. Vì sao authentication và business authorization là hai bước riêng?
9. Vì sao access token không nên gửi trong URL?
10. HTTP 200 từ revocation endpoint chứng minh điều gì?
11. Vì sao positive cache có thể làm revoke bị trễ?
12. Cache TTL phải bị giới hạn bởi những mốc nào?
13. Vì sao refresh token cần được xem xét khi logout/revoke?
14. Khi AS timeout và cache miss, RS nên xử lý ra sao?
15. Opaque và JWT khác nhau về nguồn trạng thái như thế nào?
16. Vì sao JWT offline không tự biết token đã revoke?
17. DPoP/mTLS giảm replay nhưng không thay thế kiểm tra nào?
18. Revocation staleness được đo từ mốc nào đến mốc nào?
19. Vì sao cần probe từng pod thay vì một request qua load balancer?
20. Bằng chứng nào cho thấy request mới bằng token revoked đã bị chặn?

## 38. Bài tập: theo dấu một request và một lần revoke

Giả định:

```text
Client: orders-web
AS issuer: https://auth.lab.example
RS: orders-api
Audience: https://orders.lab.example
Scopes: orders.read, orders.cancel
Access token lifetime: 15 minutes
Positive cache maximum age: 3 seconds
Revocation SLO: 5 seconds in normal operation
RS replicas: 3 pods
```

**Nộp 8 đầu ra:**

1. Sequence diagram từ Authorization Code + PKCE đến protected API response.
2. Bộ HTTP request/response cho token endpoint và introspection.
3. Bảng validation order: active, issuer, audience, expiry, scope, sender, tenant/object.
4. Spring Security 6 filter-chain configuration và authority mapping.
5. Revocation sequence với outbox, event bus, tombstone và cache invalidation.
6. Failure matrix cho AS timeout, replica lag, broker outage và stale loader.
7. Test end-to-end trên cả ba pod, đo last successful authentication.
8. Dashboard/runbook chứng minh revoke SLO và không log credential.

### Tiêu chí PASS

- Không nhầm access token, refresh token và ID token.
- RS chỉ tin AS/introspection endpoint được cấu hình.
- Inactive, expired, wrong audience hoặc malformed response bị reject.
- Scope không bị nâng quyền; business authorization được kiểm riêng.
- Positive cache có hard TTL/expiry guard và invalidation an toàn.
- AS timeout không biến thành active=true.
- Revoke propagation được đo trên mọi instance.
- Không có raw token trong logs, metrics, traces hoặc event.

## 39. Những sai lầm thường gặp trong luồng end-to-end

1. Client tự parse opaque token rồi tin claims.
2. Dùng ID token thay access token.
3. Gửi refresh token tới Resource Server.
4. Không dùng PKCE cho public Client.
5. Gửi Bearer token qua HTTP hoặc query string.
6. Log Authorization header hoặc introspection request body.
7. Cho Client cuối gọi introspection endpoint không được phép.
8. RS dùng introspection credential của user thay credential riêng.
9. Tin active=true mà không kiểm audience.
10. Coi scope là quyền truy cập mọi object.
11. Không kiểm expiry vì AS đã trả active=true.
12. Coi HTTP 200 revoke là mọi RS đã chặn token.
13. Cache active=true quá lâu hoặc expire-after-access.
14. AS timeout thì fail open.
15. Invalidate một pod nhưng quên gateway/region khác.
16. Không chống late-loader resurrection.
17. Revoke access token nhưng quên refresh-token family.
18. Chỉ test service trực tiếp, bỏ qua Bearer filter chain.
19. Đo revoke endpoint latency thay vì commit-to-last-acceptance.
20. Tối ưu cache hit ratio bằng cách hy sinh revocation SLO.

## 40. Ghi nhớ

**Luồng opaque access token bắt đầu từ Client xin quyền tại AS và kết thúc khi RS xác minh token rồi áp dụng authorization policy lên resource.** Client dùng Authorization Code + PKCE để nhận access token; gửi token dưới dạng Bearer qua TLS tới đúng audience. RS trích xuất token, authenticate với AS và gọi RFC 7662 introspection. AS trả active cùng metadata theo contract; RS kiểm active, issuer/resource context, audience, expiry, scope, sender binding và business authorization trước khi xử lý request. RFC 7009 cho phép revoke, nhưng HTTP 200 không chứng minh mọi RS đã ngừng accept: positive cache, replica và event propagation phải có hard freshness bound, invalidation và kiểm thử. Refresh token/grant family cần được xử lý theo logout policy; AS timeout phải được phân biệt với token inactive và không được fail open. **Bằng chứng cuối cùng là request mới bằng token revoked bị reject trên mọi instance trong SLO đã duyệt, trong khi token độc lập và các quyền hợp lệ vẫn hoạt động.**
