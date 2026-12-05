# Token không hợp lệ trong OAuth 2.0 Opaque Access Token: ngữ nghĩa lỗi và cách xử lý an toàn

## 1. Một lỗi tưởng đơn giản: `invalid_token`

OAuth Client gọi Resource Server (RS):

```http
GET /api/documents/42 HTTP/1.1
Host: documents-api.example.com
Authorization: Bearer opq_SYNTHETIC_EXPIRED_TOKEN
```

RS gửi opaque access token đến Authorization Server (AS) qua introspection. AS trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

RS có thể trả cho Client:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="documents-api", error="invalid_token"
Cache-Control: no-store
```

**AS HTTP 200** chỉ cho biết HTTP introspection được xử lý thành công, **không khẳng định token active**. `active=false` là negative token-state result. **RS HTTP 401** là response ở hop khác: Client không cung cấp credential được RS chấp nhận.

Nếu AS bị timeout thay vì trả `active=false`, RS chưa thể biết token active hay inactive. Nếu token active nhưng không có scope `documents:write`, Client có thể nhận **403 insufficient_scope**, không phải 401 invalid_token. Nếu Authorization header malformed, request có thể nhận **400 invalid_request**.

Trộn các trường hợp trên có thể khiến Client refresh vô hạn, cache nhầm token active thành revoked, báo động sai và làm lộ trạng thái bảo mật nội bộ.

Bài này thuộc chương **Error semantics**, đề mục **Token không hợp lệ**, trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Mục tiêu module: hiểu opaque access token OAuth 2.0, phân biệt JWT, RS verification bằng introspection; quản lý scope, audience, expiry, revocation, caching và resilience.

> **Bất biến:** “Không xác minh được token” khác “AS xác nhận không active”. Không tạo authenticated principal từ AS timeout/protocol error; không hồi sinh token AS đã trả `active=false`; không nới scope/audience để né lỗi.

## 2. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt missing credential, malformed Bearer request, invalid token và insufficient scope.
2. Giải thích `active=false` trên AS HTTP 200 và `invalid_token`/401 trên RS.
3. Tạo/đọc `WWW-Authenticate: Bearer` đúng RFC 6750.
4. Chọn 400/401/403 và xử lý AS dependency errors mà không gán sai nguyên nhân.
5. Phân biệt token expired, revoked, unknown, wrong audience, wrong type, sender-proof failure.
6. Kiểm issuer, aud, expiry, scope, tenant và object policy độc lập.
7. Triển khai typed outcome thay vì catch-all exception rồi cache sai.
8. Thiết kế negative cache, revoked-token precedence và fail-closed.
9. Tích hợp Spring Security opaque introspection, bearer filter, authentication entry point.
10. Hướng dẫn Client refresh/retry đúng thời điểm và tránh refresh-token rotation race.
11. Thiết kế metrics, tracing, privacy-safe error response và operational runbook.
12. Kiểm thử toàn bộ luồng bằng raw Bearer token, mock AS và security negative cases.

Các ví dụ dùng **Java 17+, Spring Boot 3.x, Spring Security 6.x Servlet**. Behavior/constructor tùy phiên bản, nên phải compile/test trên exact dependency. Với WebFlux, dùng reactive equivalents.

## 3. Nhận diện đúng hai đường HTTP

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Resource Server
    participant I as Opaque Introspector
    participant AS as Authorization Server

    C->>RS: GET /api/documents Bearer T
    RS->>I: Verify T
    I->>AS: HTTPS POST /introspect token=T + RS caller auth
    AS-->>I: HTTP 200 JSON active=false
    I-->>RS: Verified inactive result
    RS-->>C: HTTP 401 Bearer invalid_token
```

| Hop | Status/response | Ngữ nghĩa |
|---|---|---|
| Client → RS | `401` | Không có valid authentication credentials cho API. |
| Client → RS | `403` | Đã xác thực nhưng không được phép làm hành động/resource này. |
| Client → RS | `400` | Bearer request sai cú pháp/transport theo protocol. |
| RS → AS | `200 {"active":false}` | AS xử lý introspection và xác nhận token không active. |
| RS → AS | `200 {"active":true}` | Token active theo AS, còn phải kiểm resource policy. |
| RS → AS | `401` | RS introspection caller credentials có thể sai, không chứng minh user token expired. |
| RS → AS | `403` | RS caller có thể không đủ introspection permission. |
| RS → AS | `429` | AS throttle, chưa có token-state result. |
| RS → AS | `5xx`/timeout | Dependency error, không phải `active=false`. |

Một RS có thể dùng **503** khi dependency không thể xác minh token theo custom availability policy. Tuy nhiên exception mapping của Spring Security/framework có thể khác; **không khẳng định built-in tự trả 503**.

## 4. Authentication, authorization và availability là ba loại quyết định

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| Authentication/token validation | Credential có được chấp nhận cho RS này không? | Missing token, expired, revoked, wrong audience. |
| Authorization | Credential đã xác minh được phép làm gì? | Insufficient scope, tenant mismatch, object ACL deny. |
| Availability/resilience | RS có lấy được bằng chứng xác minh không? | AS 429/5xx/timeout, caller auth misconfiguration, TLS failure. |

**Phản ví dụ:**

```java
// SAI: mọi lỗi bị biến thành confirmed revoked.
try {
    return introspector.introspect(token);
} catch (RuntimeException any) {
    throw new TokenRevokedException("revoked");
}
```

Lỗi mạng, lỗi JSON, AS caller secret và token inactive có remediation khác nhau.

### 4.1. Token có thể active nhưng không đủ quyền

`active=true` với `scope=documents:read` không đủ cho `POST /api/documents` cần write. Client nên hiểu đây là vấn đề authorization, không nhất thiết token cần refresh.

### 4.2. Token có thể active ở resource khác

Token `aud=billing-api` có thể còn active tại AS nhưng Documents RS phải từ chối. Wrong audience là invalid credential **đối với resource hiện tại**, không phải lý do để RS thêm Billing audience vào allowlist.

### 4.3. AS outage không cấp quyền

Nếu token chưa từng được xác minh hoặc cache snapshot không hợp lệ, RS phải fail closed. Timeout không tự mở route public và không tạo principal giả.

## 5. RFC 6750: các lỗi chuẩn khi dùng Bearer token

| Tình huống | Bearer error | HTTP status thông dụng | Điều quan trọng |
|---|---|---|---|
| Không gửi credentials đến protected API | Không kèm error code nếu request thiếu thông tin auth. | `401` | Gửi Bearer challenge. |
| Request chứa Bearer syntax/transport sai | `invalid_request` | `400` | Không phải AS confirmed inactive. |
| Token expired, revoked, malformed hoặc otherwise invalid | `invalid_token` | `401` | Không công bố chi tiết secret/token state. |
| Token active nhưng thiếu OAuth scope | `insufficient_scope` | `403` | Có thể gửi required scope nếu disclosure policy cho phép. |
| Token active, bị tenant/object policy deny | Không nhất thiết `insufficient_scope` | `403` hoặc safe `404` | Đừng giả vờ chỉ thiếu OAuth scope. |
| AS timeout, 429/5xx hoặc TLS trust failure | Không có error code Bearer chuẩn riêng cho AS outage. | Fail closed; custom availability mapping, ví dụ 503. | Không coi AS unavailable là `active=false`. |

RFC 6750 `3/`3.1 quy định Bearer challenges và ba error codes trên. HTTP 503 là lựa chọn implementation-level cho dependency failure, không phải Bearer error code do RFC 6750 thêm.

### 5.1. `401 Unauthorized` không có nghĩa thiếu role

Tên HTTP 401 dễ gây hiểu nhầm; ngữ nghĩa chính là credentials không được chấp nhận hoặc cần authentication challenge. HTTP 403 thường diễn đạt authenticated caller bị từ chối quyền.

### 5.2. Không công khai nguyên nhân AS nội bộ

AS có thể intentionally không tiết lộ token unknown, revoked hay expired. `invalid_token` không nhất thiết chỉ ra lý do nào; không tự trả “revoked by admin” nếu AS không xác minh điều đó.

### 5.3. Scope là upper bound

Token `documents:read` không tự thành `documents:write` nhờ role editor của user. Client có thể cần authorization/consent để xin scope mới; refresh không tự cấp quyền bổ sung.

## 6. `WWW-Authenticate: Bearer` và các auth-params

Một response:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="documents-api", error="invalid_token"
Cache-Control: no-store
```

Hoặc, nếu mô tả an toàn có ích:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="documents-api", error="invalid_token", error_description="The access token is invalid"
Cache-Control: no-store
```

Thiếu scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="documents-api", error="insufficient_scope", scope="documents:write"
```

Các trường có ý nghĩa:

- `realm`: protection space; không đặt tên tenant nhạy cảm hoặc raw subject.
- `error`: mã lỗi như `invalid_token`, `invalid_request`, `insufficient_scope`.
- `error_description`: giải thích ngắn, đã sanitize; không phản chiếu exception message.
- `error_uri`: liên kết tài liệu lỗi public, trusted; không chứa token trong query.
- `scope`: scopes yêu cầu, có thể gợi ý khi `insufficient_scope` nhưng phải xét disclosure.

### 6.1. Không phản hồi token/PII

```http
# PHẢN VÍ DỤ: làm lộ Bearer credential và user state
WWW-Authenticate: Bearer error="invalid_token",
  error_description="Token opq_abcdef user@example.com revoked on node-3"
```

Gateway/logs/APM/browser có thể ghi header response; không đưa token, principal, grant ID hoặc internal DB reason vào HTTP errors.

### 6.2. Đừng tự ghép challenge từ untrusted strings

Header syntax/quoting/escaping có quy tắc theo HTTP. Dùng framework handler hoặc safe fixed strings, tránh CRLF injection/response splitting và sai encoding.

## 7. Thiếu Bearer token: trả challenge, không đổ lỗi cho token

```http
GET /api/documents HTTP/1.1
Host: documents-api.example.com
```

Một response điển hình:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="documents-api"
```

RFC 6750 hướng dẫn không kèm `error` khi request thiếu authentication information; chưa có token nào được trình để gọi là `invalid_token`.

### 7.1. Client behavior

Client chưa có token thì thực hiện authorization flow hợp lệ; M2M dùng Client Credentials nếu được cấp. Không tự refresh token liên tục từ `401` không có context.

### 7.2. Public vs protected routes

Health endpoint được công bố public có thể trả 200 không cần token; nhưng cần `SecurityFilterChain` policy bảo đảm các APIs khác không vô tình public vì matcher sai.

## 8. Bearer request sai cú pháp và `invalid_request`

Các ví dụ sai:

```http
Authorization: Bearer
```

```http
Authorization: Bearer invalid token with spaces
```

```http
Authorization: Basic <BASIC_VALUE>
Authorization: Bearer <ACCESS_TOKEN>
```

Một Client có thể gửi Bearer token bằng nhiều phương thức trong cùng request hoặc tạo header thiếu token. Khi vi phạm Bearer usage protocol, RS có thể trả:

```http
HTTP/1.1 400 Bad Request
WWW-Authenticate: Bearer realm="documents-api", error="invalid_request"
Cache-Control: no-store
```

### 8.1. Header grammar không được giản lược bằng regex tùy tiện

RFC 6750 mô tả `b64token` và `Bearer` scheme. Phân biệt request malformed ở transport layer với opaque handle không tồn tại được AS đánh giá inactive. Dùng Bearer token resolver đã kiểm interoperability của framework.

### 8.2. Không biến malformed request thành AS load

Nếu header không có credential hợp lệ, có thể từ chối trước khi gọi introspection. Đừng gọi AS cho mỗi chuỗi vô nghĩa do bot gửi để tiêu hao AS connection pool.

### 8.3. Multiple credentials có thể tạo ambiguity

Nếu Client gửi Bearer cả trong Authorization header và form/query, hãy chặn ambiguity theo chính sách và RFC. Tránh chấp nhận một token ở gateway rồi service xác minh một token khác.

### 8.4. Header length và DoS

Giới hạn request-header size, body/query length, timeouts và request rate. Tuy nhiên không lộ raw token trong exception/body/log. Tránh echo nguyên header khi debug.

## 9. `invalid_token`: token không được chấp nhận làm Bearer credential

Theo RFC 6750, `invalid_token` bao gồm expired, revoked, malformed hoặc otherwise invalid token. Những nguyên nhân **có thể** dẫn tới 401 ở RS:

- AS xác nhận `active=false`.
- Token không tồn tại, bị revoke, đã `exp` hoặc grant bị vô hiệu.
- Token không được chấp nhận cho RS do audience/issuer/token kind mismatch.
- Token không đạt trusted metadata contract bắt buộc ở RS.
- Sender-constrained token có proof/certificate không hợp lệ (error semantics có thể theo DPoP/mTLS profile riêng).
- Có lỗi định dạng Bearer token được phân loại là invalid credential tại tầng validation thay vì malformed request.
- Một số security policies khác yêu cầu không chấp nhận credential.

### 9.1. `invalid_token` không nhất thiết tiết lộ nguyên nhân

Client có thể biết credential không được RS chấp nhận; không nhất thiết biết token revoked/expired/unknown. Đừng dùng error description làm oracle cho attacker dò token state.

### 9.2. Token invalid với một resource chưa chắc invalid globally

Token active dành cho Billing không được dùng ở Documents. RS không được đổi allowlist audience để né 401; AS cũng không nhất thiết đã revoke token cho Billing.

### 9.3. Đừng tạo user principal cho invalid credential

Không có bằng chứng token active và đúng context, RS không được chèn một Anonymous/Guest principal có quyền read vào protected handler chỉ để trả 200.

## 10. `insufficient_scope`: token có hiệu lực nhưng không có quyền thao tác

AS trả:

```json
{
  "active": true,
  "scope": "documents:read",
  "aud": "https://documents-api.example.com",
  "exp": 1893456000
}
```

Client gọi:

```http
POST /api/documents HTTP/1.1
Authorization: Bearer opq_SYNTHETIC_READ_ONLY
Content-Type: application/json

{"title":"Quarterly report"}
```

RS verified token nhưng `documents:write` không có. Response tham khảo:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="documents-api", error="insufficient_scope", scope="documents:write"
```

### 10.1. 403 không đồng nghĩa token đã hết hạn

Client không nên refresh liên tục rồi thử lại cùng scope/grant. Việc xin thêm quyền phải qua AS authorization/consent/grant policy thích hợp.

### 10.2. Scope trong challenge không bắt buộc phải lộ mọi quyền

RS có thể đưa gợi ý required scope theo RFC, nhưng cần hạn chế disclosure nếu scope cho admin, tenant secret hoặc resource existence. Không trả role graph/tenant grants trong lỗi.

### 10.3. Không gọi mọi 403 là `insufficient_scope`

Nếu scope đủ nhưng user không thuộc tenant hoặc object private, nguyên nhân là tenant/object authorization. Dùng 403 hoặc safe 404 theo policy, không giả rằng chỉ cần xin scope rộng hơn.

### 10.4. HTTP 401 vs 403 trong lifecycle

Một token expired và thiếu write: xử lý authentication invalid trước, không cần tiết lộ quyền write của endpoint cho credential không hợp lệ.

## 11. Cây quyết định error semantics

```mermaid
flowchart TD
    REQ[Protected API request] --> C{Có Bearer credential?}
    C -->|Không| N[401 Bearer challenge, thường không error]
    C -->|Có| B{Bearer usage syntax hợp lệ?}
    B -->|Không| IR[400 invalid_request]
    B -->|Có| V[Verify token at trusted AS or eligible snapshot]
    V --> O{Verification outcome?}
    O -->|Confirmed inactive / invalid for RS| IT[401 invalid_token]
    O -->|Unavailable / trust or protocol failure| OUT[Fail closed: safe error mapping]
    O -->|Verified active and correct resource| SC{Scope đủ?}
    SC -->|Không| IS[403 insufficient_scope]
    SC -->|Có| POL{Tenant / object / domain policy đủ?}
    POL -->|Không| D[403 or safe 404]
    POL -->|Có| OK[Authorize operation]
```

### 11.1. Kiểm theo thứ tự để tránh state leakage

Khi token invalid, không cần gọi object policy để nói record 42 có tồn tại hay không. Authentication trước, authorization sau; khi cần che object existence, trả lỗi nhất quán.

### 11.2. Status thuộc lớp xử lý

Cây là **semantic decision**, không hứa rằng Spring mặc định map dependency timeout thành 503. Trên production cần custom handler, framework configuration và integration tests.

### 11.3. Unknown/malformed token không được tự “repair”

Client gửi token có ký tự lạ hoặc thiếu prefix theo AS contract; RS không được tự thêm/chuẩn hóa rồi dùng với AS khác. Opaque token phải được đối xử như chuỗi credential nguyên trạng.

## 12. RFC 7662 `active=false`: negative token-state result, không phải HTTP error

RS gọi AS introspection:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <RS_CLIENT_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=opq_SYNTHETIC_TOKEN&token_type_hint=access_token
```

AS xử lý thành công có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

`active` là Boolean. Với AS trusted, kết quả trên đủ để **không chấp nhận token làm credential ở RS**. Nó không nhất thiết cung cấp nguyên nhân.

### 12.1. Những lý do có thể bị AS gộp thành inactive

| Lý do tiềm ẩn | Có thể khẳng định chỉ từ `active=false`? |
|---|---|
| Opaque handle không có trong token store. | Không. |
| Token expired. | Không. |
| Token revoked bởi user/admin/AS. | Không. |
| Grant/client/user state bị vô hiệu. | Không. |
| Token bị AS policy coi chưa valid. | Không. |
| Caller không được biết trạng thái token. | Có thể là lý do theo AS policy; RS không được đoán. |

**Kết luận duy nhất an toàn:** AS không xác nhận token active trong introspection context này.

### 12.2. `token_type_hint` chỉ là hint

`token_type_hint=access_token` có thể giúp AS lookup nhưng không chứng minh token thật là access token. RS phải kiểm token kind theo contract, không dùng refresh token/ID token tại API.

### 12.3. 200 không đồng nghĩa active

```java
// PHẢN VÍ DỤ: nhầm HTTP thành token state.
boolean active =
    introspectionHttpResponse.getStatusCode().value() == 200;
```

Đúng là parse JSON Boolean `active` và kiểm metadata của trusted AS. HTTP 200 kèm `active=false` phải deny.

### 12.4. Không tự tạo positive snapshot từ lỗi

Khi nhận response malformed, timeout hoặc AS credential failure, không được ghi cache active=true “để user không bị gián đoạn”.

## 13. Lý do cụ thể không active: expired, revoked, unknown, not yet valid

Các nhóm lý do có ý nghĩa vận hành:

### 13.1. Expired access token

Token hết hạn theo AS state hoặc `exp` metadata. RS không được dùng cached snapshot khi `now >= exp`. Client có thể refresh bằng đúng flow nếu được phép.

### 13.2. Revoked token

Token/grant đã bị AS thu hồi. RS phải ngừng chấp nhận khi có authoritative revoke; confirmed `active=false` thắng positive cache. Client không được tự “retry cùng token cho đến khi AS quên revoke”.

### 13.3. Unknown token

AS không nhận diện opaque handle. Có thể là random string, token của issuer khác hoặc token bị xóa khỏi store. Không thử lần lượt mọi AS endpoints do Client gợi ý; tránh token exfiltration.

### 13.4. Not-yet-valid/restricted token

Một số AS có validity start time hoặc policy khác. RS nên dựa vào AS verified state và metadata contract; không suy rằng mọi token có `nbf` như JWT.

### 13.5. User/client/grant disabled

AS có thể cho inactive nếu principal/client/grant bị vô hiệu, hoặc RS current tenant policy deny. Phải phân biệt token status và domain authorization ở các logs/audit nội bộ; không công khai trạng thái user hoặc tenant trong HTTP error.

## 14. Expiration và clock skew: ngăn chấp nhận token hết hạn

```text
Token exp:  2030-01-01T00:00:00Z
Request:    2030-01-01T00:00:00Z
Rule:       now >= exp -> invalid
```

### 14.1. Hạn token và cache TTL là hai deadlines

```text
snapshot.verified_at = 23:59:55Z
snapshot.cache_until = 23:59:58Z
token.exp            = 00:00:00Z

At 23:59:57Z: cached verification may be eligible.
At 23:59:58Z: cache expired -> cannot use snapshot.
At 00:00:00Z: token expired -> deny regardless of cache.
```

### 14.2. Hạn cache không được gia hạn khi AS timeout

```java
// PHẢN VÍ DỤ: sliding TTL trong dependency outage.
if (asTimedOut) {
    cache.setExpiration(rawToken, now.plusSeconds(60));
    return cache.get(rawToken);
}
```

Điều này có thể biến token đã expired/revoked thành quyền truy cập kéo dài vô hạn.

### 14.3. Clock synchronization và skew

Đồng hồ RS lệch làm expiry handling sai. Các môi trường có clock-skew tolerance cần policy được phê duyệt; không tự thêm “grace 5 phút” sau `exp` vì convenience. Với security-sensitive operation, hạn tuyệt đối và AS-authoritative state cần được ưu tiên.

### 14.4. Nếu introspection response không có `exp`

RFC 7662 không bắt buộc mọi AS trả `exp`. Nếu policy cached fallback cần expiry upper bound mà không có trusted contract khác, **không cache vô thời hạn**. Có thể vẫn verify online mỗi request; policy quyết định.

## 15. Revocation và `invalid_token` trong hệ thống nhiều RS

Một token có thể được revoked ở AS nhưng vẫn còn positive snapshot trong L1/L2 RS cache.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant AS as Authorization Server
    participant CA as Verified Cache

    C->>RS: Request Bearer T
    RS->>AS: Introspect T
    AS-->>RS: active=true
    RS->>CA: Cache verified active until fixed deadline
    C->>AS: Revoke T (authorized operation)
    AS->>AS: Commit revocation
    AS-->>C: Revocation response
    AS-->>RS: Revocation invalidation event if architecture supports
    RS->>CA: Tombstone/invalidate T
    C->>RS: Request Bearer T
    RS-->>C: 401 invalid_token once authoritative revoke visible
```

### 15.1. RFC 7009 revocation response và RS visibility

AS HTTP 200 từ revocation endpoint không tự chứng minh mọi RS đã ngừng chấp nhận ngay thời điểm đó. Đo **commit-to-last-RS-deny** theo internal revocation SLO, kể cả replication/caching.

### 15.2. Confirmed inactive không được fallback active cache

Nếu AS trusted vừa trả `active=false` cho T, phải invalidate positive cache và deny. Không “lấy bản cũ đã active hôm trước” để trả 200.

### 15.3. Known revoked tombstone thắng snapshot

Nếu có revocation ledger/version, cache lookup phải reject token đã known revoked dù TTL còn. Atomic version fencing cần ngăn một in-flight `active=true` response cũ repopulate cache sau revoke.

### 15.4. HTTP error không xác định nguyên nhân revoke

RS có thể trả `invalid_token`/401 cho token revoked, nhưng Client không nên nhận danh tính admin đã revoke, thời gian revoke, grant ID hoặc danh sách tổ chức liên quan.

## 16. Unknown và malformed opaque tokens: bảo vệ AS khỏi abuse

Một bot có thể gửi hàng triệu strings:

```text
opq_RANDOM_0001
opq_RANDOM_0002
opq_RANDOM_0003
...
```

Không có token store entry. Nếu RS gọi AS cho mọi chuỗi, AS dễ bị saturation.

### 16.1. Phân loại chính xác ở đâu?

- Header sai Bearer grammar → `invalid_request` ở RS parser.
- Header hợp lệ nhưng opaque handle unknown → trusted AS có thể `active=false` → `invalid_token` ở RS.
- AS timeout do flood → dependency error, **không** có kết luận token inactive.
- Client không authenticated → 401 challenge, không cần AS introspection.

### 16.2. Negative caching có giới hạn

Chỉ cache **confirmed inactive** từ trusted AS trong TTL/capacity bounded, vì random tokens có thể tạo rất nhiều negative entries. Không lưu raw token làm cache key hoặc metric label; HMAC protected digest theo trust context.

### 16.3. Request admission/rate limit

Giới hạn header size, per-IP/client/service rate theo threat model, concurrent AS introspections, retry budget, single-flight for repeated tokens. Đừng mặc định negative cache giải quyết unique-token spray.

### 16.4. Tránh token enumeration

Không trả response khác nhau quá chi tiết cho “token từng tồn tại nhưng revoked” so với “token chưa từng tồn tại”. Sự khác biệt latency cũng có thể là side channel; xem xét normalization/rate-limiting khi cần.

## 17. Token type confusion: access token, refresh token và ID token

Các token có mục đích khác nhau:

| Loại | Ai sử dụng | Có thể gửi làm Bearer access token tại RS? |
|---|---|---|
| **Access token** | Client gọi API/RS theo authorization grant. | Có, nếu đúng issuer/aud/type/validity/scope. |
| **Refresh token** | Client gửi AS token endpoint để xin access token mới. | **Không**. |
| **ID token** của OpenID Connect | Client xác thực thông tin identity (OIDC). | **Không** dùng thay OAuth access token tại API. |
| **Authorization code** | Client exchange tại AS token endpoint. | **Không**. |
| **DPoP proof JWT** | Chứng minh key possession theo RFC 9449. | Không phải access token. |

### 17.1. `token_type_hint` không phải validator

RS có thể gọi introspection với `token_type_hint=access_token`; AS có thể bỏ qua hint và vẫn trả response nếu nhận token loại khác. RS phải có **verified token kind contract**.

### 17.2. Nếu AS không cung cấp token kind rõ ràng

RS cần khả năng trusted inference qua AS endpoint/policy hoặc explicit issued-token registry; nếu không chứng minh token là access credential hợp lệ, reject thay vì chấp nhận một opaque string bất kỳ.

### 17.3. Không chấp nhận ID token vì có `sub`

`sub` trên ID token cho biết identity assertion cho Client, không tự là API authorization. Dùng ID token làm access token có thể dẫn tới token substitution và cross-audience errors.

### 17.4. Client refresh token không phải retry API

Khi access token `invalid_token`, Client có thể dùng refresh token tại AS nếu grant hợp lệ. **Không bao giờ gửi refresh token đến RS** để "sửa 401".

## 18. Sai issuer, audience và client binding

Token có thể `active=true` ở AS nhưng không được RS chấp nhận.

### 18.1. Audience mismatch

```json
{
  "active": true,
  "aud": "https://billing-api.example.com",
  "scope": "invoices:read",
  "exp": 1893456000
}
```

Documents RS chờ `https://documents-api.example.com`. Nó phải reject theo exact audience policy; không dùng `startsWith` hoặc suffix match.

### 18.2. Issuer trust mismatch

Nếu hệ thống có AS-A và AS-B, một token active dưới AS-A không được tự dùng ở RS chỉ tin AS-B. Cần trusted issuer registry và clear token routing, không thử mọi AS cho tới khi một nơi báo active.

### 18.3. Client binding và authorized caller

Một số APIs giới hạn OAuth Clients nào được gọi. `client_id` trong introspection metadata có thể được RS kiểm theo policy; không dùng Client ID string làm quyền nếu AS chưa xác nhận.

### 18.4. Scope mismatch vs audience mismatch

Wrong audience thường nên được coi là token không hợp lệ **cho RS này** (401), không phải 403 insufficient_scope. Token đúng audience nhưng thiếu `documents:write` mới là trường hợp điển hình cho 403 insufficient_scope.

### 18.5. Multi-issuer token routing có nguy cơ exfiltration

Nếu Client gửi `X-Issuer: https://attacker.example` và RS POST raw token tới URL đó, Bearer token và RS caller credentials có thể bị lộ. Không tin endpoint AS từ unverified header/token string.

## 19. Tenant, object ACL và “invalid token” không phải cùng lỗi

Một token đã được AS xác minh:

```json
{
  "active": true,
  "scope": "documents:read",
  "aud": "https://documents-api.example.com",
  "tenant_id": "alpha"
}
```

Client gọi `GET /api/tenants/beta/documents/42`. Token active và có read scope, nhưng chỉ cấp quyền cho Alpha. Đây là **tenant authorization deny**.

### 19.1. Tenant metadata là extension

`tenant_id` không bắt buộc theo RFC 7662; phải có AS/RS schema contract. Nếu RS yêu cầu tenant binding mà token thiếu, reject theo policy, không tự gán tenant mặc định.

### 19.2. 403 hay 404?

Với token active nhưng sai tenant/không được thấy resource, service có thể chọn 403 hoặc safe 404 nhằm tránh resource enumeration. Chọn consistent error semantics, không tiết lộ tenant tồn tại.

### 19.3. Object-level denial

User Alpha có `documents:read` nhưng document 42 thuộc team private; đây là ACL/domain deny, không nhất thiết là OAuth `insufficient_scope`. RS phải dùng tenant-scoped queries như `WHERE tenant_id=:verifiedTenant AND id=:id`.

### 19.4. Đừng refresh để chữa authorization

Một Client gặp 403 với valid token nhưng thiếu tenant membership không tự nhận quyền sau refresh. Cần entitlement/consent/governance change, không phải retry token endpoint.

## 20. DPoP, mTLS và sender-bound access token: ngữ nghĩa lỗi theo profile

Bearer token thuần có thể được sử dụng bởi ai giữ string. DPoP (RFC 9449) và mTLS-bound token (RFC 8705) ràng buộc access token với sender.

### 20.1. DPoP proof không hợp lệ

DPoP dùng HTTP header proof JWT và có thể dùng auth scheme `DPoP` thay `Bearer` cho access token bị ràng buộc DPoP. RS kiểm signature, key thumbprint, method/URI, `iat`/`jti`, `ath` và nonce/replay policy theo RFC 9449.

Các DPoP-specific error codes/challenges như `invalid_dpop_proof` hoặc `use_dpop_nonce` có semantics riêng theo RFC 9449. **Không áp dụng máy móc mọi header DPoP failure thành Bearer `invalid_token`**; phải thực hiện đúng DPoP profile được triển khai.

### 20.2. mTLS-bound token

RS kiểm certificate/key binding, verified TLS context và `cnf` metadata theo triển khai. Introspection `active=true` không tự miễn việc kiểm certificate ở request này.

### 20.3. Cache không thay current request proof

Nếu access token trạng thái được cache, DPoP proof ở request mới vẫn cần kiểm. Việc accept token chỉ từ cached `active=true` và bỏ proof có thể mở sender-binding bypass.

### 20.4. TLS termination tại gateway

RS chỉ tin certificate context/proof do trusted gateway truyền qua authenticated internal hops và đã strip spoofed Client headers. Không tin `X-Client-Cert` arbitrary từ Internet.

### 20.5. Không nâng quyền để “đỡ lỗi profile”

Thiếu DPoP nonce hoặc mTLS proof không được giải quyết bằng cách chấp nhận token như Bearer thường, trừ khi AS/RS đã cấp token phù hợp đúng profile; downgrade sẽ phá sender constraint.

## 21. AS introspection HTTP 401: lỗi RS caller, không phải user access token

Hai request độc lập:

```text
Client → RS:
    Authorization: Bearer T-user

RS → AS:
    Authorization: Basic RS_CLIENT_ID:RS_CLIENT_SECRET
    form token=T-user
```

Nếu AS trả `401 Unauthorized` cho request thứ hai, có thể là:

- RS client secret rotate nhưng RS vẫn dùng secret cũ.
- RS Client ID sai hoặc credential bị revoke.
- AS yêu cầu mTLS/private_key_jwt nhưng RS dùng Basic.
- AS gateway chặn caller hoặc authentication policy thay đổi.
- Proxy strip authorization header hoặc endpoint bị đổi.
- AS permission/introspection caller authorization không được đáp ứng.

**Không có cơ sở kết luận T-user expired, revoked hay unknown.** AS thậm chí chưa thể xử lý introspection token state vì RS caller authentication thất bại.

### 21.1. Phân biệt ba điểm nhìn

| Quan sát | Ý nghĩa |
|---|---|
| AS HTTP 401 trên `POST /introspect` | Authn/authz của RS caller gặp lỗi. |
| AS HTTP 200 `active=false` | Token state negative. |
| RS HTTP 401 `invalid_token` | Client credential không được RS chấp nhận cho API. |

### 21.2. Tác hại của mapping sai

Một implementation gộp AS HTTP 401 thành `active=false` có thể negative-cache hàng nghìn legitimate tokens. Sau khi RS secret được sửa, cache âm vẫn khiến user bị từ chối không đúng.

### 21.3. Remediation

Báo health/alert `AS_CALLER_AUTH_FAILURE`, kiểm secret manager, AS Client registration, truststore/mTLS, config deployment và credential rotation. **Fail closed** trong lúc chưa xác minh; không nới quyền hoặc gửi RS secret sang host khác.

### 21.4. HTTP response cho Client

Có thể dùng safe service-unavailable error theo application contract, tránh leak AS Client ID/secret và chi tiết security config. Trên Spring, actual response status phụ thuộc handler; test end-to-end.

## 22. AS 403, 429, 5xx, timeout và TLS errors: đừng giả làm `invalid_token`

### 22.1. AS 403 Forbidden

Thường ám chỉ RS caller không được phép introspect hoặc AS policy chặn access. Không có token active/inactive result. Fail closed, alert authorization/config; không negative-cache T-user.

### 22.2. AS 429 Too Many Requests

Rate limit/capacity signal. Có thể có `Retry-After`; Client-facing RS policy cần bounded retry/backoff/bulkhead, tránh retry storm. Không coi T-user invalid.

### 22.3. AS 500/502/503

AS gateway/handler/server failure: chưa có token state. Có thể dùng circuit breaker, deadline, single-flight và verified-cache fallback chỉ trong absolute TTL + route policy được security approve.

### 22.4. TCP/DNS timeout

Không suy expiry/revocation. Không thử một host do Client đưa ra để "verify thay" vì có thể rò raw token.

### 22.5. TLS hostname/certificate mismatch

Đây là **trust/integrity failure**, không phải transient AS 5xx thông thường. Không `trustAll`, không disable hostname verification, không downgrade HTTPS → HTTP. Với high-assurance policy, chặn automatic cached fallback cho integrity incidents.

### 22.6. AS HTTP 3xx redirect

Introspection client không nên tự gửi token/RS Client credential sang untrusted redirect host. Endpoint phải trong allowlist/trusted registry, giới hạn redirect.

## 23. AS response malformed: có HTTP 200 chưa đủ để tạo principal

Các ví dụ không hợp lệ:

```json
{"active":"true"}
```

```json
{"active":1}
```

```json
{"token_type":"Bearer","scope":"documents:read"}
```

```json
{"active":null}
```

Theo RFC 7662, `active` phải là Boolean và hiện diện trong response thành công. String `"true"`, number `1`, `null` hoặc missing không được coerce thành active.

### 23.1. Protocol error ≠ confirmed inactive

Không có verified `active=false`, nên không negative-cache token như revoked. Ghi `AS_PROTOCOL_ERROR`, fail closed; alert AS contract/version mismatch.

### 23.2. Metadata active=true nhưng không đạt RS policy

```json
{
  "active":true,
  "scope":"documents:read",
  "aud":"https://other-api.example.com"
}
```

RS phải reject wrong audience, dù AS response đúng schema. Phân loại internal `RESOURCE_CONTEXT_REJECTED` khác `AS_PROTOCOL_ERROR` để điều tra.

### 23.3. Giới hạn response size/depth

Không parse JSON introspection không giới hạn; giới hạn maximum response bytes, nesting, number of grants/scopes. Không log full response có PII và tenant memberships khi parser lỗi.

### 23.4. `exp` có thể thiếu

RFC 7662 không yêu cầu mọi AS trả `exp`. Nếu RS cần upper validity bound cho caching và không có trusted bound, không được tạo infinite positive cache.

## 24. Thiết kế typed outcomes trước khi map HTTP

Một thiết kế logic phân loại:

```java
// Application-specific model, KHÔNG phải API Spring chuẩn.
sealed interface VerificationOutcome
    permits VerifiedActive, ConfirmedInactive,
            TemporarilyUnavailable, TrustProtocolFailure,
            ResourceContextRejected {}

record VerifiedActive(VerifiedTokenContext context)
    implements VerificationOutcome {}

record ConfirmedInactive()
    implements VerificationOutcome {}

record TemporarilyUnavailable(String safeReasonClass)
    implements VerificationOutcome {}

record TrustProtocolFailure(String safeReasonClass)
    implements VerificationOutcome {}

record ResourceContextRejected(String safeReasonClass)
    implements VerificationOutcome {}
```

### 24.1. `ConfirmedInactive` chỉ từ authoritative AS

`HTTP 200 {"active":false}` qua trusted AS/protocol validation là một negative result. Timeout, malformed response hay caller HTTP 401 **không thể tạo** outcome này.

### 24.2. `VerifiedActive` phải chứa valid context

`VerifiedTokenContext` có thể gồm issuer alias, audience, token type, scope, subject/client identity, tenant binding, `exp`, verifiedAt, cacheNotAfter, revoke epoch theo AS/RS contract. Nó phải được tạo **sau** validation, không chỉ từ một parsed JSON flag.

### 24.3. `ResourceContextRejected` khác scope deny

Một token active ở AS nhưng dành cho resource khác không thể dùng làm credential ở RS này. Wrong audience/issuer/type mapping có thể thành RS `401 invalid_token`; insufficient scope với valid credential trở thành `403`.

### 24.4. `TemporarilyUnavailable` không thành principal

Khả năng gọi AS lỗi không đồng nghĩa tạo quyền tạm cho user. Fallback nếu được phép phải dùng **verified positive snapshot đã tồn tại**, đúng TTL/expiry/revoke/context/route tier; không có snapshot thì fail closed.

### 24.5. `TrustProtocolFailure` có thể cần cấm fallback

TLS mismatch, unknown redirect, AS JSON malformed hoặc credential misconfiguration không chắc an toàn để gọi là “mạng chậm”. Tùy threat model, fail closed và alert integrity/config, không tự downgrade.

## 25. Mapping outcome đến external response mà không lộ internals

| Internal outcome | API result tham khảo | Client có nên tự refresh? | Alert vận hành |
|---|---|---|---|
| Missing Bearer. | 401 + Bearer challenge, thường không error. | Không mặc định. | Tùy traffic. |
| Invalid Bearer usage syntax. | 400 `invalid_request`. | Không, sửa request. | Khi spike/abuse. |
| ConfirmedInactive. | 401 `invalid_token`. | Có thể refresh **một lần** nếu grant hỗ trợ; không chắc chữa được. | Theo rate/incident. |
| Wrong audience/issuer/token kind. | 401 `invalid_token` hoặc policy-safe deny. | Không lặp refresh cùng config. | Khi spike/config. |
| VerifiedActive thiếu scope. | 403 `insufficient_scope`. | Không, cần authorization/grant. | Có thể không. |
| VerifiedActive tenant/object ACL deny. | 403/safe 404. | Không. | Theo abuse. |
| TemporarilyUnavailable. | Fail closed; có thể 503 safe. | Không refresh storm. | SRE availability. |
| TrustProtocolFailure. | Fail closed safe response. | Không. | Security/config alert. |
| Known revocation tombstone. | 401 `invalid_token` khi token-state rejected. | Không retry revoked token. | Revoke/audit. |

### 25.1. Internal reason codes không nên thành public reason strings

Dùng các mã như `TOKEN_INACTIVE_CONFIRMED`, `AS_CALLER_AUTH_FAILURE`, `AS_TIMEOUT`, `RESOURCE_AUDIENCE_MISMATCH`, `TENANT_DENIED` trong restricted metrics/audit. Public body/challenge chỉ cần semantics an toàn.

### 25.2. 503 không phải lúc nào framework tự đưa ra

Spring authentication provider có thể chuyển exceptions theo version. Nếu yêu cầu client-specific 503, xây custom error translation được kiểm đúng position trong filter chain. Không chỉ đổi exception text thành “unavailable”.

## 26. Negative caching: chỉ lưu AS confirmed inactive

Một RS muốn tránh gọi AS lặp cho token bị từ chối có thể lưu negative cache:

```text
T -> confirmed inactive (from trusted AS)
  -> protected HMAC token digest key
  -> short fixed negative TTL
  -> future request denied without new AS call
```

### 26.1. Các trường hợp không được negative-cache như token inactive

- AS HTTP 401/403 RS caller credentials/permission.
- AS HTTP 429 throttling.
- AS 5xx/timeout/TLS failure.
- JSON malformed/`active` non-Boolean.
- Redis unavailable hoặc circuit breaker OPEN.
- Client bearer header malformed mà không có canonical token value.

### 26.2. Invalid state có thể thay đổi không?

Một token previously unknown có thể được phát hợp lệ trong hệ thống khác nếu issuer namespace/context bị đổi; negative cache phải partition theo trusted issuer/recipient/token type để không gây mix-up. Negative TTL và admission phải bounded.

### 26.3. Random token DoS

Bot gửi hàng triệu token khác nhau có thể khiến negative cache đầy dù hit ratio gần 0. Admission limit, max size, rate limits, HMAC digest keys và no raw-token logging.

### 26.4. Confirmed inactive thắng positive cache

Nếu cache có positive snapshot và trusted AS sau đó trả `active=false`, xóa/tombstone positive. Không “ưu tiên cached active vì response đầu tiên nhanh hơn”.

### 26.5. Negative cache không thay scope authorization

Một token active nhưng thiếu scope không nên bị negative-cache ở **token-state level** thành inactive; scope thay đổi theo operation và token vẫn có thể hợp lệ cho read route.

## 27. Token invalid trong AS outage: fail closed, không biến thành “bị revoke”

Giả sử một token chưa từng được RS introspect, AS bị timeout.

```text
RS cache: no verified positive snapshot for T
RS → AS: connect/read timeout
Trusted token state: UNKNOWN (not confirmed inactive)

Security decision:
    deny protected operation
    do not synthesize OAuth2AuthenticatedPrincipal
    do not negative-cache as active=false
    record AS_DEPENDENCY_UNAVAILABLE
    return safe failure according to API policy
```

### 27.1. Có thể fallback positive cache không?

Chỉ khi hệ thống có policy được review cho **verified positive snapshot còn hạn**:

- Snapshot được tạo từ AS `active=true` sau full metadata validation.
- `now` trước immutable `cacheNotAfter` và token expiry upper bound.
- Không có known revoke/tombstone.
- Trusted issuer/audience/token type/scope/tenant binding vẫn đúng.
- Request thuộc operation tier cho phép bounded cached evidence.
- Sender proof ở request hiện tại được kiểm nếu yêu cầu.
- Object/membership authorization vẫn chạy.

Nếu critical admin/payment endpoint yêu cầu fresh introspection, **không dùng cache fallback** dù snapshot còn hạn.

### 27.2. Không gia hạn TTL trong outage

```text
verifiedAt = 10:00:00
cacheNotAfter = 10:00:03

10:00:02 AS timeout -> can use verified snapshot for approved low-risk operation
10:00:04 AS still timeout -> deny; deadline cannot be reset
```

### 27.3. “Fail closed” không đồng nghĩa mọi response phải là 401

Security principle là **không permit** khi thiếu bằng chứng. API có thể diễn đạt availability bằng 503 nếu triển khai đúng; HTTP 401 có thể khiến Client refresh/login sai. Nhưng mã HTTP cuối còn phụ thuộc Spring handler/profile và security threat model.

### 27.4. Không chuyển sang một AS lạ

Không sử dụng URL từ token prefix, request header hoặc untrusted redirect để chọn backup AS. Opaque token và RS client credential có thể bị exfiltrate.

## 28. Client khi nhận `401 invalid_token`: retry có kiểm soát

Một Client phổ biến:

```text
Request with access token T
 -> RS 401 Bearer invalid_token
 -> inspect whether the request has already been refreshed/retried
 -> if grant/refresh credential is valid and policy permits:
      perform one coordinated refresh at AS
      retry once with NEW access token
 -> otherwise:
      remove invalid credential / request reauthorization
```

### 28.1. Không refresh mọi 401

Một 401 có thể xảy ra do missing token, wrong audience, AS dependency mapping bug, authorization server client configuration issue hoặc DPoP proof error. Client nên dùng **Bearer challenge/error semantics** và context, không chỉ check status code.

### 28.2. Single-flight refresh

Nếu 20 requests đồng thời nhận 401, không để 20 threads cùng dùng refresh token đã rotation. Single-flight per session/grant giúp tránh refresh-token reuse detection và các responses out-of-order.

### 28.3. Replay business action sau refresh

Tự động retry POST/transfer sau refresh có thể gây duplicate side effects nếu request đầu đã được xử lý một phần và response bị mất. Chỉ retry khi idempotency được thiết kế, với server-side idempotency key/transaction semantics; `Idempotency-Key` không phải authentication.

### 28.4. Giới hạn retry

Không tạo vòng lặp:

```text
RS 401 -> refresh -> RS 401 -> refresh -> RS 401 -> ...
```

Dùng maximum one refresh/retry theo request/workflow, circuit breaker cho AS outages và re-authentication khi cần.

### 28.5. Refresh token không thay API token

Client tuyệt đối không gửi refresh token tới RS trong `Authorization: Bearer` để vượt `invalid_token`. Refresh token chỉ tới AS token endpoint.

## 29. Client khi nhận `400 invalid_request`, `403 insufficient_scope`, `503 unavailable`

| API response | Client action nên cân nhắc | Không nên làm |
|---|---|---|
| `400 invalid_request` | Sửa Bearer transport/serialization, không lặp nguyên request. | Refresh token vô ích cho malformed header. |
| `401` thiếu auth challenge | Bắt đầu authorization/token acquisition nếu cần. | Diễn giải user token bị revoke khi chưa gửi token. |
| `401 invalid_token` | One bounded refresh/re-auth theo grant và challenge. | Loop refresh hoặc nâng quyền tự ý. |
| `403 insufficient_scope` | Xin authorization/consent phù hợp hoặc thông báo thiếu quyền. | Refresh cùng scope vô hạn. |
| `403` tenant/object deny | Thông báo permission denied theo product policy. | Đổi tenant header để thử qua. |
| `404` safe concealment | Không enumerate resource/tenant IDs. | Brute-force IDs để suy quyền. |
| `503` availability failure | Bounded backoff/retry theo idempotency/`Retry-After` nếu có. | Ép refresh hoặc bỏ token. |

### 29.1. OAuth Clients không nên dựa vào `error_description` tùy ý

`error_description` để con người đọc; machine logic nên dựa trên standardized `error` và status/profile, cộng internal retry policy. Không parse substrings “expired”, “revoked” trong free text.

### 29.2. Không tất cả errors đều nên hiển thị chi tiết

User-facing UX có thể nói “Phiên đã hết hiệu lực” hoặc “Không có quyền thực hiện thao tác” mà không lộ account, grant, tenant hoặc security diagnostics.

### 29.3. Với M2M Client Credentials

M2M Client có thể xin access token mới khi token cũ invalid, nhưng phải kiểm issuer/audience/scope configuration; nếu bị revoke vì compromise, lặp token issuance có thể bị policy chặn. Không gửi Client secret tới RS.

## 30. State machine gợi ý cho OAuth Client

```mermaid
stateDiagram-v2
    [*] --> CallAPI
    CallAPI --> Success: 2xx
    CallAPI --> NeedAuth: 401 missing credentials
    CallAPI --> Invalid: 401 invalid_token
    CallAPI --> FixRequest: 400 invalid_request
    CallAPI --> NeedPermission: 403 insufficient_scope
    CallAPI --> Forbidden: 403/404 policy deny
    CallAPI --> Unavailable: 503 dependency unavailable

    Invalid --> Refreshing: refresh allowed and not attempted yet
    Invalid --> NeedAuth: refresh forbidden/unavailable/rejected
    Refreshing --> CallAPI: one retry with new token
    Refreshing --> NeedAuth: refresh failed
    FixRequest --> [*]
    NeedPermission --> [*]
    Forbidden --> [*]
    Unavailable --> RetryLater: bounded safe retry
    RetryLater --> [*]
    Success --> [*]
    NeedAuth --> [*]
```

### 30.1. Refresh result có thể đến out-of-order

Nếu hai refresh operations chạy và access token/refresh token rotates, response cũ có thể overwrite mới. Dùng single-flight/atomic state update; không dùng refresh grace như bypass bảo mật.

### 30.2. Client không thể biết được tất cả AS state

Một 401 invalid_token không bảo đảm refresh thành công: grant có thể bị revoke, user logout, Client credential invalid, refresh family invalidated. Client cần graceful reauthorization.

## 31. Spring Boot opaque Resource Server: cấu hình nền tảng

Một ứng dụng Spring Boot Servlet thường cấu hình:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH2_INTROSPECTION_URI}
          client-id: ${OAUTH2_INTROSPECTION_CLIENT_ID}
          client-secret: ${OAUTH2_INTROSPECTION_CLIENT_SECRET}
```

Dependencies mẫu (Gradle Kotlin DSL):

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

### 31.1. Không tự động có cache

`spring.security.oauth2.resourceserver.opaquetoken.*` giúp cấu hình introspection nhưng **không tự đảm bảo** positive/negative cache, circuit breaker, AS failover policy, 503 error mapping hoặc tenant/audience custom validation.

### 31.2. Không hardcode Client secret

Secret phải được inject từ secret manager/config/environment với access controls và rotation. Tránh in giá trị secret qua Actuator/env/HTTP logs, test outputs hoặc stack traces.

### 31.3. AS URL phải fixed/trusted

Không lấy AS URI từ unverified Client/tenant header. RS phải validate HTTPS endpoint/certificates, redirects và caller authentication.

## 32. Spring Security filter chain: phân biệt authentication và scope authorization

Một policy Servlet Spring Security 6.x ví dụ:

```java
package example.docs.security;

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
    SecurityFilterChain apiSecurity(HttpSecurity http)
        throws Exception {
        http
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(s -> s
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS)
            )
            .authorizeHttpRequests(a -> a
                .requestMatchers(HttpMethod.GET, "/api/documents/**")
                    .hasAuthority("SCOPE_documents:read")
                .requestMatchers(HttpMethod.POST, "/api/documents/**")
                    .hasAuthority("SCOPE_documents:write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults())
            );
        return http.build();
    }
}
```

### 32.1. Bearer authentication xảy ra trước domain authorization

`BearerTokenAuthenticationFilter` xử lý Bearer credential, provider/introspector xác minh, sau đó authorization filters/method checks xem scope/role. Một token `active=false` không được lập principal rồi đi qua scope check.

### 32.2. Request matcher cần test exact routes

`/api/documents/**` patterns, servlet path, HTTP method, multi-chain `@Order` có thể tạo routes ngoài dự kiến. Test GET/POST/PUT/PATCH/DELETE/new API versions không token và wrong scope.

### 32.3. CSRF

`csrf.disable()` chỉ phù hợp API Bearer stateless không dùng browser cookie/session authorization. BFF/web apps dùng cookie có thể vẫn cần CSRF controls.

### 32.4. Role vs scope

Spring thường map OAuth scopes thành `SCOPE_...` authorities. `hasAuthority("SCOPE_documents:write")` không tương đương `hasRole("ADMIN")`; custom introspector authority mapping phải duy trì least privilege.

## 33. Spring Security Bearer error components: điểm nối

Các thành phần thường liên quan trong Servlet Resource Server:

| Thành phần | Nhiệm vụ |
|---|---|
| `BearerTokenAuthenticationFilter` | Trích Bearer token và thực hiện authentication qua AuthenticationManager. |
| `BearerTokenResolver`, ví dụ `DefaultBearerTokenResolver` | Đọc/validate cách Client truyền Bearer token. |
| `OpaqueTokenAuthenticationProvider` | Dùng `OpaqueTokenIntrospector` để tạo authenticated principal. |
| `OpaqueTokenIntrospector` | Gọi AS hoặc custom validation logic đối với opaque token. |
| `BearerTokenAuthenticationEntryPoint` | Tạo Bearer challenge khi authentication failure. |
| `BearerTokenAccessDeniedHandler` | Xử lý denied access, có thể phát insufficient_scope challenge. |
| `ExceptionTranslationFilter` | Dịch các security exceptions ở giai đoạn phù hợp của filter chain. |

### 33.1. Đừng hứa mapping 401/403 chỉ từ exception name

`BadOpaqueTokenException` và `OAuth2IntrospectionException` có thể được wrapper/provider xử lý khác theo Spring Security version. Cần test **HTTP status + WWW-Authenticate header thực tế**; không suy mọi loại exception đều tự thành đúng RFC error code.

### 33.2. Điều gì khiến filter không chạy?

Nếu test dùng mock authentication (ví dụ `spring-security-test` `opaqueToken()`), actual Bearer token filter/introspection có thể được bypass. Test status/error semantics thật phải gửi raw synthetic Bearer header qua full security chain.

### 33.3. Không dùng `permitAll` làm error fallback

Nếu AS outage mà team tắt `oauth2ResourceServer()` hoặc đổi `anyRequest().permitAll()`, protected API bị fail-open. An toàn là deny/availability error, không bỏ authentication.

## 34. Viết Bearer challenge an toàn trong Spring

Spring Security có các components `BearerTokenAuthenticationEntryPoint` và `BearerTokenAccessDeniedHandler`; nên ưu tiên framework khi cần chuẩn hóa Bearer header.

Cấu hình entry point/denied handler minh họa:

```java
package example.docs.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.server.resource.web.BearerTokenAuthenticationEntryPoint;
import org.springframework.security.oauth2.server.resource.web.access.BearerTokenAccessDeniedHandler;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class BearerErrorConfiguration {

    @Bean
    SecurityFilterChain bearerApi(HttpSecurity http)
        throws Exception {
        http
            .securityMatcher("/secured/**")
            .authorizeHttpRequests(a -> a
                .requestMatchers("/secured/admin/**")
                    .hasAuthority("SCOPE_admin:write")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .authenticationEntryPoint(
                    new BearerTokenAuthenticationEntryPoint()
                )
                .accessDeniedHandler(
                    new BearerTokenAccessDeniedHandler()
                )
                .opaqueToken(Customizer.withDefaults())
            );
        return http.build();
    }
}
```

### 34.1. Giới hạn và vị trí cấu hình

Snippet chỉ minh họa cách dùng entry point/denied handler trên một chain; không phải copy-paste toàn bộ ứng dụng. Các APIs/methods có thể khác theo Spring Security version; nếu có nhiều `SecurityFilterChain`, cần consistent fallback deny chain và matchers để tránh route gaps.

### 34.2. Realm và scope metadata

Nếu muốn realm/documentation codes, dùng supported framework configuration/verified tests. Không tự nhận giá trị `realm` từ Client headers/exception messages.

### 34.3. Body JSON có thể bổ sung nhưng không được mâu thuẫn

Một API có thể trả `application/problem+json` theo RFC 9457 khi thích hợp, nhưng nên giữ `WWW-Authenticate` challenge theo Bearer protocol và không mô tả revoked khi chỉ có AS timeout. Error body chỉ nên có code ổn định, correlation ID, generic message; không chứa raw token.

## 35. Custom introspector: validate resource metadata trước khi tạo principal

Khi AS trả `active=true`, RS vẫn có thể cần kiểm exact audience/type/issuer theo resource policy. Một decorator minh họa:

```java
package example.docs.security;

import java.util.Collection;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Configuration
class ResourceIntrospectorConfig {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String uri,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String secret
    ) {
        OpaqueTokenIntrospector delegate =
            new NimbusOpaqueTokenIntrospector(
                uri, clientId, secret
            );

        return rawToken -> {
            OAuth2AuthenticatedPrincipal principal =
                delegate.introspect(rawToken);

            if (!audienceMatches(
                principal.getAttribute("aud"),
                "https://documents-api.example.com"
            )) {
                throw new BadOpaqueTokenException(
                    "Token is not accepted by this resource"
                );
            }

            // Thêm verified issuer/type/expiry policy theo AS contract.
            // Không lấy issuer/audience cho phép từ Client header.
            return principal;
        };
    }

    private static boolean audienceMatches(
        Object actual, String expected
    ) {
        if (actual instanceof String s) {
            return expected.equals(s);
        }
        if (actual instanceof Collection<?> values) {
            return values.contains(expected);
        }
        return false;
    }
}
```

### 35.1. Code này chưa có đầy đủ security contract

- `NimbusOpaqueTokenIntrospector` constructor có thể deprecated/thay đổi theo version. Check exact Spring API.
- `aud` mapping có thể là String/Collection hoặc dạng khác; phải verify metadata format của AS.
- Kiểm issuer/type/expiry, tenant, sender constraint, revocation và cache TTL còn cần implementation.
- AS may omit `aud`/`exp`; nếu security contract cần mà không có, không tự cho phép.
- Error messages phải không leak token/principal.
- HTTP client timeouts/mTLS/redirect/body limits phải được cấu hình.
- Audience validation không thay scope/tenant/object authorization.

### 35.2. Đừng catch exception rồi cho phép

```java
// PHẢN VÍ DỤ — bypass.
try {
    return delegate.introspect(rawToken);
} catch (RuntimeException any) {
    return defaultAdminPrincipal();
}
```

Không bao giờ tạo principal/role từ việc AS đang lỗi.

## 36. AS outage và error mapping trong Spring: thiết kế riêng, không suy từ tên exception

Một công trình production cần tách:

1. **HTTP transport adapter:** phân loại AS `active=false`, AS 401 caller, 429/5xx/timeout, TLS trust error, malformed JSON.
2. **Token verification policy:** xác minh issuer/audience/exp/type và nguồn metadata.
3. **Authorization layer:** scope/tenant/object policy.
4. **Failure translator:** external HTTP response/status/challenge an toàn theo result.
5. **Telemetry:** internal reason classes, request correlation và AS dependency health.

### 36.1. Đặt failure handling đúng nơi

Lỗi authentication do `BearerTokenAuthenticationFilter` bắt có thể đi thẳng vào authentication failure handler/entry point, không nhất thiết qua Spring MVC `@ControllerAdvice`. Một `@ExceptionHandler` Controller không tự xử lý mọi AS introspection errors phát sinh trước controller.

### 36.2. Mapping 503 cần integration test

Nếu muốn AS outage trả 503 thay vì 401, cần một integration point phù hợp trong **authentication filter/provider failure path** hoặc một bounded middleware trước đó, đồng thời giữ Bearer semantics. Không coi `throw new OAuth2IntrospectionException("unavailable")` là đủ để HTTP 503 xuất hiện.

### 36.3. Tránh catch-all trong authentication entry point

Không sửa mọi `AuthenticationException` thành 503; vì invalid token vẫn cần authentication challenge, thiếu credentials vẫn 401. Tách typed errors và giữ test matrix.

### 36.4. Cẩn trọng `AuthenticationEntryPoint` tự viết

Nếu tự viết response, giữ header `WWW-Authenticate` cho 401 phù hợp, tránh double-commit response, check filters/matcher behavior, và không gửi reason internals trong JSON/body.

## 37. Kiểm thử error semantics cần ba lớp

### 37.1. Unit tests

Kiểm Bearer header parser, typed outcome classifier, error mapping và challenge builder. Dùng enum/fixed error classes, không gửi raw token qua test output.

### 37.2. HTTP integration tests

Khởi động Spring Boot với fake AS HTTPS/test endpoint hoặc mock HTTP client có kiểm transport. Gửi **raw synthetic `Authorization: Bearer T`** qua real security filter chain, assert:

- AS HTTP call đúng method/path/authentication/body form.
- AS HTTP 200 `active=false` dẫn đến RS rejection.
- AS HTTP 200 `active=true` và metadata đúng dẫn tới authn nhưng tiếp tục scope/tenant/object authorization.
- AS 401 caller, 429/503/timeout được phân loại là dependency/config failure, không confirmed inactive.
- RS HTTP status/challenge được ghi nhận đúng version/config.
- Controller và DB không thực thi khi authentication/authorization fail.

### 37.3. End-to-end and race tests

Phát token synthetic thật từ AS test environment, thực hiện introspection, revoke, cache expiry, token refresh/rotation, AS outage, multi-region invalidation. Kiểm response cuối cùng, side effects và privacy-safe telemetry.

### 37.4. Vì sao `spring-security-test` `opaqueToken()` chưa đủ?

Test helper có thể bypass actual introspection để inject principal; nó hữu ích để test authorization/controller, nhưng **không xác minh AS HTTP status, token parser, cache, TLS hay WWW-Authenticate từ real Bearer flow**. Phải có raw Bearer integration tests.

### 37.5. Fake clock thay `Thread.sleep`

Expiry/cache tests nên inject `Clock` hoặc fake monotonic scheduler. Test boundary `now==exp`, `now==cacheNotAfter` thay vì chờ thật nhiều giây gây flakiness.

## 38. Ma trận kiểm thử “Token không hợp lệ”: 80 tình huống

Mỗi trường hợp phải kiểm **outcome classification, client-facing HTTP response, `WWW-Authenticate` khi phù hợp, principal, AS call count, side effects, cache changes, logging**.

| # | Nhóm | Tình huống | Kỳ vọng |
|---|---|---|---|
| 1 | Bearer | Protected route không gửi Authorization. | 401 challenge, thường không error code. |
| 2 | Bearer | `Authorization: Bearer` thiếu token. | Reject malformed credential, không tạo principal. |
| 3 | Bearer | Bearer token có whitespace sai grammar. | 400 invalid_request theo policy/profile. |
| 4 | Bearer | Hai Bearer headers mâu thuẫn. | Reject ambiguous/malformed request. |
| 5 | Bearer | Header Bearer và form token đồng thời. | Reject invalid_request theo Bearer usage policy. |
| 6 | Bearer | Header quá dài. | Bounded reject, không log token. |
| 7 | Bearer | Public health route không token. | Phục vụ theo public policy, không mở protected APIs. |
| 8 | Bearer | Unsupported auth scheme tại Bearer API. | Challenge hoặc reject theo protocol, không false principal. |
| 9 | AS | AS HTTP 200 `active=false`. | RS 401 invalid_token, không use cache active. |
| 10 | AS | AS HTTP 200 `active=true` đầy đủ metadata. | Authn passes, tiếp tục authz. |
| 11 | AS | AS HTTP 200 `"active":"true"`. | Protocol failure; no positive cache. |
| 12 | AS | AS HTTP 200 `"active":1`. | Protocol failure. |
| 13 | AS | AS HTTP 200 thiếu `active`. | Protocol failure. |
| 14 | AS | AS HTTP 200 `"active":null`. | Protocol failure. |
| 15 | AS | AS trả oversized JSON. | Bounded parse failure; no principal. |
| 16 | AS | AS trả invalid content type/body. | Fail closed according to protocol contract. |
| 17 | AS | AS HTTP 401 RS Client secret cũ. | Caller-auth failure, không confirmed inactive. |
| 18 | AS | AS HTTP 403 RS caller thiếu quyền. | Dependency/config authorization failure. |
| 19 | AS | AS HTTP 429 throttling. | No inactive, bounded retry/backoff. |
| 20 | AS | AS HTTP 500/502/503. | No inactive, fail closed or approved fallback. |
| 21 | AS | Connect timeout. | No principal from unknown token. |
| 22 | AS | Read timeout. | Bounded deadline, no false revoked reason. |
| 23 | AS | TLS hostname mismatch. | Fail closed, không disable TLS. |
| 24 | AS | Untrusted redirect 307. | No token/secret forwarding. |
| 25 | AS | `token_type_hint=access_token` nhưng AS nhận refresh token. | Reject kind confusion. |
| 26 | Token | Opaque token unknown tại AS. | active=false → invalid_token; không enumerate. |
| 27 | Token | Opaque token revoked. | Reject, invalidate positive snapshot. |
| 28 | Token | Opaque token expired. | Reject, không kéo dài `exp`. |
| 29 | Token | `now==exp` boundary. | Reject expired. |
| 30 | Token | AS contract yêu cầu `exp` nhưng thiếu. | Reject/disable caching per policy. |
| 31 | Token | Token chưa hợp lệ theo AS policy. | Reject theo verified state. |
| 32 | Token | Token active đúng AS nhưng wrong audience. | RS credential rejected, không permit. |
| 33 | Token | Token active AS-A, RS chỉ trust AS-B. | Reject issuer mismatch. |
| 34 | Token | Active token Billing tại Documents. | Reject resource substitution. |
| 35 | Token | Refresh token dùng làm Bearer API. | Reject. |
| 36 | Token | ID token dùng làm Bearer API. | Reject. |
| 37 | Token | Token type metadata không được xác minh. | Do not assume access-token kind. |
| 38 | Token | AS `active=true` nhưng scope không đủ. | 403 insufficient_scope. |
| 39 | Token | AS active nhưng tenant mismatch. | 403 hoặc safe 404, không impersonate. |
| 40 | Token | AS active nhưng object ACL deny. | 403/safe 404; no data leak. |
| 41 | Header | Missing Bearer token challenge chứa `error=invalid_token`. | Test detect inappropriate challenge. |
| 42 | Header | 401 invalid_token thiếu `WWW-Authenticate`. | Challenge contract test failure. |
| 43 | Header | 403 insufficient_scope thiếu scope hint. | Optional, theo disclosure policy. |
| 44 | Header | `error_description` chứa raw bearer token. | Security redaction failure. |
| 45 | Header | Description chứa CRLF input. | Escape/reject injection. |
| 46 | Header | `error_uri` nhúng token trong query. | Security failure. |
| 47 | Header | JSON body nói revoked khi chỉ AS timeout. | Incorrect semantic mapping. |
| 48 | Header | AS HTTP 401 bị báo user invalid_token. | Test detect caller-auth misclassification. |
| 49 | Cache | Positive snapshot hết deadline. | Không usable, fail closed. |
| 50 | Cache | Positive snapshot token exp trước cache TTL. | Token expiry thắng. |
| 51 | Cache | AS active=false khi positive cache còn. | Invalidate/deny, no fallback. |
| 52 | Cache | Known revoked tombstone và cached active. | Tombstone wins. |
| 53 | Cache | In-flight active old version sau revoke. | Version/CAS fencing blocks stale write. |
| 54 | Cache | AS 429 bị negative-cache inactive. | Regression test detects bug. |
| 55 | Cache | AS 401 caller bị negative-cache inactive. | Regression test detects bug. |
| 56 | Cache | AS JSON malformed bị negative-cache. | Regression test detects bug. |
| 57 | Cache | Random invalid token spray. | Bounded negative-cache admission/memory. |
| 58 | Cache | Token string lưu trực tiếp làm Redis key. | Security review/test fails. |
| 59 | Cache | L1 promotion resets TTL. | Test fixed deadline invariant. |
| 60 | Cache | AS outage không có verified snapshot. | Protected request fails closed. |
| 61 | Client | 401 invalid_token và valid refresh grant. | At most one coordinated refresh/retry. |
| 62 | Client | 401 missing credentials. | Auth acquisition, no blind refresh loop. |
| 63 | Client | 403 insufficient_scope. | Permission/consent workflow, no refresh storm. |
| 64 | Client | 400 malformed header. | Fix request, no token refresh loop. |
| 65 | Client | RS safe 503 AS outage. | Bounded retry/idempotency, no auth bypass. |
| 66 | Client | 20 parallel 401 under refresh rotation. | Single-flight, no old refresh reuse. |
| 67 | Client | New token vẫn wrong audience. | Stop retry, fix AS/Client config. |
| 68 | Client | Refresh returns invalid_grant. | Stop, reauthorize; do not send refresh to RS. |
| 69 | Client | Retry POST after unknown completion. | No duplicate mutation without idempotency. |
| 70 | Client | Error description changed wording. | Machine behavior unchanged. |
| 71 | Bound | DPoP-bound token missing current proof. | Reject per DPoP profile. |
| 72 | Bound | DPoP nonce challenge. | Follow valid `use_dpop_nonce` semantics. |
| 73 | Bound | DPoP proof `jti` replay. | Reject proof, not cache token as globally revoked. |
| 74 | Bound | mTLS-bound token lacks expected cert. | Reject, no downgrade to Bearer. |
| 75 | Bound | Gateway forwards attacker `X-Client-Cert`. | Header ignored/stripped, binding fails. |
| 76 | Observability | Metric label includes raw token/sub. | Privacy/cardinality security failure. |
| 77 | Observability | AS HTTP 401/403 grouped with token inactive. | Classifier/metrics regression detected. |
| 78 | Observability | No revocation probes running, dashboard 0 failures. | Coverage alert, no false assurance. |
| 79 | E2E | Issue → verify → revoke → RS 401. | Timely deny in revocation SLO, no stale resurrection. |
| 80 | E2E | AS outage → recovery → correct token-state. | No fabricated negative cache or fail-open. |

### 38.1. Assertions tối thiểu với mỗi lỗi

- **Authentication principal:** có được tạo không? Nếu `active=false` hoặc AS unknown state, principal phải không tồn tại.
- **Status/header:** chính xác `WWW-Authenticate` và code theo profile/config cần kiểm.
- **Business side effects:** controller/database/payment/queue có chạy khi request bị deny không?
- **AS call count:** có retry không, gọi AS nào, có untrusted redirect không?
- **Cache:** có ghi positive/negative sai, extend TTL hoặc hồi sinh revoked token không?
- **Privacy:** raw Bearer, refresh token, RS secret, PII hoặc AS response full có lộ trong logs/metrics không?

### 38.2. Cần ít nhất một test “HTTP 200 AS + inactive”

Một test chỉ giả lập AS HTTP 401 không chứng minh xử lý token inactive đúng. **AS `HTTP 200 {"active":false}`** là trường hợp cốt lõi của RFC 7662.

### 38.3. Cần ít nhất một test “AS caller HTTP 401”

Nếu RS Client secret sai, response từ RS phải **không cáo buộc user token revoked**. Cần test config failure và recovery sau secret rotation.

### 38.4. Đừng chỉ test status code

Một RS có thể trả đúng 401 nhưng lỡ ghi business side effect trước khi filter chặn hoặc log token. Kiểm cả protected controller invocation, DB writes và security telemetry.

## 39. Case study A — AS HTTP 401 làm hàng nghìn token bị đánh dấu revoked

### 39.1. Bối cảnh

Authorization Server rotate `introspection-client-secret`. Một nhóm RS pods chưa nhận secret mới. Mọi call `POST /introspect` nhận AS HTTP 401.

### 39.2. Lỗi implementation

```java
// PHẢN VÍ DỤ: lấy status AS làm trạng thái token.
if (asResponse.statusCode() == 401) {
    negativeTokenCache.put(tokenKey, "revoked", ttl);
    throw new InvalidBearerTokenException("revoked");
}
```

Các access tokens hợp lệ bị negative-cache và Client liên tục refresh/login. Sau khi secret mới triển khai xong, RS vẫn deny do cache âm sai.

### 39.3. Root cause

Không phân biệt **AS caller authentication failure** và **AS active=false token state**. Error classifier thiếu typed outcomes.

### 39.4. Sửa

- Chỉ coi AS HTTP 200 `active=false` qua trusted schema là confirmed inactive.
- AS 401/403 → caller credentials/permissions/config failure, **không negative-cache tokens**.
- Fix secret rollout, AS Client auth profile, truststore, request headers.
- Fail closed trong outage, dùng approved verified-cache fallback nếu thật sự đủ policy.
- Alert distinct `AS_CALLER_AUTH_FAILURE` và kiểm recovery.

### 39.5. Bài học

**HTTP status từ AS không được dùng làm nguyên nhân `invalid_token` của Client khi chưa parse token-state result.**

## 40. Case study B — Token revoked được hồi sinh nhờ cache “cứ timeout là cộng TTL”

### 40.1. Bối cảnh

RS có positive introspection cache TTL 5 giây. Khi AS outage, code:

```text
if remoteTimeout:
    if any cached principal:
        cache.expiry = now + 5 minutes
        return cachedPrincipal
```

AS vừa revoke token T. Vì AS không còn liên lạc được, mỗi request tái tạo TTL và token bị revoked tiếp tục truy cập.

### 40.2. Tác động

RS có thể permit token beyond revocation SLO và token `exp`, trong khi metrics chỉ thấy “cache hit rate 99%”.

### 40.3. Sửa

- Cache only verified active snapshots.
- Immutable `cacheNotAfter` từ successful verification, clamp `exp` và revoke budget.
- Known revoke tombstones/version fencing thắng cache.
- Critical routes fresh-only.
- Synthetic revoke probes tới tất cả RS.
- Khi hết deadline, fail closed.

### 40.4. Bài học

**Outage không cho phép RS tự kéo dài thời hạn sống của access token.**

## 41. Case study C — Client refresh token mỗi khi nhận 403

### 41.1. Bối cảnh

SPA có token active scope `documents:read`, gọi POST cần `documents:write`. RS trả `403 insufficient_scope`. HTTP interceptor có rule “mọi 4xx đều refresh”.

### 41.2. Vấn đề

Client refresh/rotate refresh token nhiều lần nhưng grant không có write scope, gây refresh storm và refresh-token reuse risk nếu requests song song.

### 41.3. Sửa

- Chỉ xem xét refresh theo 401 invalid_token và grant policy, không mọi 4xx.
- 403 insufficient_scope → authorization/consent/permission workflow.
- 400 invalid_request → sửa request.
- 503 → bounded availability retry, không refresh.
- Single-flight và retry budget.

### 41.4. Bài học

**HTTP code + Bearer error giúp Client chọn remediation; 403 không có nghĩa access token expired.**

## 42. Case study D — Response chứa raw token và lý do “admin revoke”

### 42.1. Bối cảnh

Một developer debug token failure bằng cách trả:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token",
  error_description="opq_REAL_SECRET revoked by admin@example.com at 2026-..."
```

### 42.2. Tác động

HTTP response/error headers đi qua gateway logs, browser devtools, customer support tools. Raw Bearer credentials, staff identity và user/grant state bị rò.

### 42.3. Sửa

Dùng fixed sanitized `invalid_token` description hoặc chỉ error code, opaque request correlation ID không chứa token. Internal reason chỉ trong protected audit có quyền và retention rõ; quét log/APM để phát hiện rò từ trước, xử lý incident nếu cần.

### 42.4. Bài học

**Một lỗi xác thực phải cung cấp đủ semantics cho Client nhưng không được biến HTTP challenge thành kênh tiết lộ secrets.**

## 43. Case study E — JWT validation rule bị áp sai lên opaque token

### 43.1. Bối cảnh

Team chuyển từ JWT access token sang opaque, nhưng filter cũ vẫn cố split token theo `.` rồi decode base64 để đọc `exp`/`sub`. Với opaque handle mới, filter báo “malformed JWT” và trả 400 cho mọi request.

### 43.2. Root cause

Nhầm **token format** với **token validity**. Opaque token không nhất thiết có JWT segments; valid state chỉ từ AS introspection/trusted verified context.

### 43.3. Sửa

- Cấu hình `oauth2ResourceServer().opaqueToken(...)` thực sự.
- Không dùng JWT parser cho opaque string.
- AS introspection client authentication và metadata contract đúng.
- Tách JWT self-validation branch nếu phải hỗ trợ cả hai profiles, dựa trên **trusted explicit routing**, không sniff token ngẫu nhiên.
- Test token opaque chứa ký tự không có `.` vẫn được AS xác minh nếu format AS cho phép.

### 43.4. Bài học

**Không thể kết luận opaque token invalid chỉ vì nó không trông giống JWT.**

## 44. Case study F — Wrong audience bị báo thiếu scope và được cấp nhầm quyền

### 44.1. Bối cảnh

Billing token `aud=billing-api`, `scope=invoices:read`, được trình cho Documents API. RS không kiểm audience và chỉ xét scope, trả 403 insufficient_scope.

### 44.2. Vấn đề

OAuth Client nhận tín hiệu “chỉ thiếu documents:read” và team thêm scope vào Billing token để làm request chạy. Mặc dù scope mới xuất hiện, token vẫn không được intended for Documents; nguy cơ token substitution tăng.

### 44.3. Sửa

- Kiểm exact issuer/audience/token type/expiry **trước** business scope authorization.
- Token sai audience phải bị từ chối như invalid credential cho RS này.
- AS cấp đúng resource-targeted token theo RFC 8707/issuance policy.
- Test Billing→Documents negative cases.

### 44.4. Bài học

**Scope không sửa được wrong audience; cả hai là ranh giới độc lập.**

## 45. Case study G — DPoP token bị chấp nhận như Bearer để “giữ tương thích”

### 45.1. Bối cảnh

AS phát token DPoP-bound, nhưng một gateway cũ bỏ DPoP proof header. Backend thấy AS introspection active=true, cho qua bằng Bearer authentication.

### 45.2. Tác động

Sender constraint bị bỏ, attacker chỉ cần raw token string có thể replay. Đường lỗi DPoP không được phân loại theo profile.

### 45.3. Sửa

- Đánh dấu token sender-bound từ verified `cnf`/profile.
- Chỉ chấp nhận đúng auth scheme/proof/certificate theo RFC 9449/8705.
- Check DPoP proof mỗi request: key, URI, method, `ath`, `jti`, nonce/timestamp khi áp dụng.
- Strip spoofed proxy headers; không downgrade sang Bearer tự do.
- Cấu hình error handling theo DPoP profile, không tự ghép Bearer challenge sai.

### 45.4. Bài học

**Một token active chưa đủ nếu cách trình token không đáp ứng proof-of-possession policy.**

## 46. Runbook xử lý spike `invalid_token` ở production

### Bước 1 — Xác nhận spike nằm ở hop nào

Quan sát RS response status/`WWW-Authenticate`, AS outbound status và endpoint aliases riêng. **RS 401** khác **AS 401**. Không dựa vào tên metric `http_401_total` không phân lớp.

### Bước 2 — Kiểm lượng request có token và không token

Nếu spike do load balancer/gateway đột ngột strip Authorization header, RS trả `401` challenge không error code; không kết luận token user vừa revoked hàng loạt.

### Bước 3 — Phân biệt malformed Bearer usage

Xem `invalid_request`/400, duplicate headers, token length và Client release. Không dump raw Authorization header vào log/ticket.

### Bước 4 — Kiểm AS trusted introspection results

Tách:
- AS HTTP 200 `active=false` — confirmed inactive.
- AS HTTP 200 `active=true` nhưng resource policy reject.
- AS HTTP 401/403 caller auth/config.
- AS HTTP 429/5xx/timeout/TLS/protocol failure.
- AS JSON malformed.

### Bước 5 — Kiểm deployment/secret rotation

Nếu AS caller 401/403 tăng, kiểm RS Client ID/secret, mTLS certificate/truststore, AS introspection permission, config precedence, endpoint URI và rollout version. Không biến caller auth issue thành user token revoked.

### Bước 6 — Kiểm issuer/audience/token type

Một Client vừa đổi AS/resource indicator có thể gửi Billing token đến Documents. Kiểm trusted issuer alias, expected audience, type contract, scopes và grants; không nới audience để khắc phục.

### Bước 7 — Kiểm expiration và clock

Token lifetime/`exp`, RS node clocks, positive cache `cacheNotAfter`, AS replication. Nếu nhiều requests `now >= exp` mà vẫn accepted, đây là security bug cần ưu tiên.

### Bước 8 — Kiểm revocation/grant changes

AS có đợt global logout, tenant suspension, admin revoke hoặc refresh family reuse detection không? Dựa vào authoritative AS/IAM audit đã được bảo vệ, không dựa trên error description public.

### Bước 9 — Kiểm negative/positive cache

Negative cache có trộn AS timeout/401 thành `active=false`? Positive cache có revive revoked tokens, sliding TTL, L1 invalidation lag hoặc stale-write races không? Invalidate affected cache partitions theo incident policy.

### Bước 10 — Kiểm Client behavior

Có refresh storm, parallel rotation reuse, repeated retry POST, lỗi cache token selection, wrong audience/issuer không? Tạm giảm retries tại Client theo controlled release, không ép người dùng đăng nhập lại nếu chưa có lý do.

### Bước 11 — Chặn lan rộng mà không fail-open

Giữ filter và authz; dùng rate limit, circuit breaker, bounded transport retries, custom service-unavailable handling, verified cache fallback chỉ trong TTL/risk tier được phê duyệt. Không tắt TLS, không dùng `permitAll`, không chuyển tokens sang untrusted AS.

### Bước 12 — Khôi phục và xác minh

Dùng synthetic active/inactive/expired/revoked tokens và raw Bearer integration checks. Kiểm RS `401 invalid_token` khi AS `active=false`, `403 insufficient_scope` với active token thiếu scope, AS caller 401 phân loại đúng và Client refresh bounded.

### Bước 13 — Kiểm rò dữ liệu

Scan sanitized logs/APM/traces/headers cho raw tokens, Client secrets, full introspection JSON, subject/tenant PII. Nếu có lộ credentials, chạy incident response/revoke/rotate theo phạm vi.

### Bước 14 — Postmortem

Ghi root cause, phân biệt authentication vs authorization vs dependency failure, affected Clients/regions, revocation/expiry SLO, scope of exposure, tests và owners. Không dùng mô tả mơ hồ “token lỗi” thay cho kết luận có bằng chứng.

## 47. Observability: metric contract không trộn AS và RS lỗi

| Metric minh họa | Event boundary | Label hợp lý |
|---|---|---|
| `oauth.rs.authentication.result` | Mỗi protected request được kiểm authn. | `verified|missing|invalid|unavailable`. |
| `oauth.rs.bearer.request.error` | Bearer resolver/parser. | `missing|malformed|duplicate`. |
| `oauth.rs.authorization.result` | Scope/tenant/object policy. | `allow|insufficient_scope|policy_denied`. |
| `oauth.as.introspection.http.attempts` | Mỗi outbound POST thực. | Status class, trusted AS alias. |
| `oauth.as.introspection.result` | Typed AS token-state result. | `active|inactive|unavailable|protocol_error`. |
| `oauth.as.caller.auth.failure` | AS HTTP 401/403 caller credential failure. | Trusted AS alias, region. |
| `oauth.rs.cache.negative.hit` | Confirmed inactive snapshot reused. | Cache layer, region. |
| `oauth.rs.cache.positive.eligible` | Verified positive snapshot còn policy-valid. | Route tier, issuer alias. |
| `oauth.rs.token.revocation.probe.delay` | AS commit → last RS denial for synthetic T. | Region, route tier. |
| `oauth.rs.error.response.total` | Final response status/challenge. | Status + safe error code. |
| `oauth.client.refresh.attempts` | Client gọi AS refresh. | Reason class, application release. |

Các tên trên là **application metrics được đề xuất**, không phải các metrics mặc định Spring Security bảo đảm tự có.

### 47.1. Mẫu số phải rõ

Tỷ lệ `invalid_token`/protected requests khác AS `active=false`/introspection operations. Một RS có negative cache có thể trả rất nhiều 401 với ít AS calls, nên hai số không bằng nhau.

### 47.2. Low-cardinality labels

Dùng enums được allowlist và trusted AS alias, region, route tier. Không gắn raw token, HMAC token fingerprint, `sub`, email, Client secret, per-document ID, tenant ID arbitrary hoặc full URL query vào Prometheus labels.

### 47.3. Đo error rates nhưng không dùng metrics làm validation

Dù metrics exporter mất dữ liệu, RS vẫn phải kiểm token. “0 invalid tokens detected” có thể chỉ là instrumentation outage, không chứng minh security correctness.

### 47.4. Alert phân cấp

- **Security page:** confirmed expired/revoked/wrong audience token accepted, token/secret leaked, sender proof bypass.
- **Availability alert:** AS timeout/5xx/429 hoặc caller auth failure.
- **Client integration alert:** malformed Bearer header spike, wrong audience, infinite refresh.
- **Capacity/abuse:** random token spray, negative cache size/evictions, retry amplification.

### 47.5. Latency cũng là error semantics

Một 401 có thể tới sau AS retry 5 giây. Đo p50/p95/p99 của full authentication path và AS HTTP attempts, timeouts, pool acquisition; không hy sinh deadline chỉ để nhận một `active=false` cuối cùng.

## 48. Quyền riêng tư, tránh oracle và data minimization

### 48.1. Token là credential, không phải debug ID

Không đưa token raw/prefix/suffix vào response, exception message, access logs, Redis key, tracing span attributes hoặc customer support tickets. Token fingerprint bằng keyed HMAC có thể dùng restricted internal correlation khi thật cần, nhưng cũng là data nhạy cảm.

### 48.2. Không tạo token-state oracle

Nếu RS trả:

```text
T-unknown -> 401 "token was never issued"
T-revoked -> 401 "revoked by administrator at 09:30"
T-expired -> 401 "user session terminated for fraud"
```

thì attacker có thể suy presence/lifecycle của token, danh tính/thời điểm của user/grant. Với Client public, một `invalid_token` generic thường đủ.

### 48.3. AS introspection response có PII

`sub`, `username`, `client_id`, tenant grants, scopes có thể nhạy cảm. AS chỉ cấp metadata cần thiết cho authenticated/authorized RS caller. RS không trả full JSON introspection response trong API error.

### 48.4. Safe correlation ID

Có thể phát `X-Request-ID` server-generated hoặc trace ID đã được kiểm sanitize để support tìm restricted logs; không dùng raw token hoặc grant ID làm request ID.

### 48.5. HTTP error body và cache intermediaries

Các error responses của protected resources nên được kiểm `Cache-Control` phù hợp, nhất là nếu chứa user-related diagnostics. Không cho CDN cache một 401/403 chứa chi tiết tenant/user rồi trả nhầm cho caller khác.

### 48.6. Không tiết lộ permission graph

`scope` trong insufficient-scope challenge được RFC cho phép, nhưng không bắt buộc lộ full admin privilege list, internal tenant configuration hay security posture.

## 49. Checklist triển khai error semantics

1. Đã tách Client→RS và RS→AS HTTP statuses?
2. HTTP 200 AS `active=false` có bị hiểu sai thành active=true không?
3. AS 401 caller auth có bị gán nhầm user token invalid không?
4. AS 429/5xx/timeout có được phân loại unavailable, không inactive?
5. AS JSON `active` có bị ép kiểu String/Number thành Boolean không?
6. Missing credentials có Bearer challenge không kèm invalid_token bừa bãi?
7. Malformed Bearer usage có bị reject trước AS khi có thể?
8. `invalid_request`/400 có được tách khỏi invalid credential?
9. `invalid_token`/401 có được dùng cho credential không được RS chấp nhận?
10. `insufficient_scope`/403 có chỉ dùng khi token đã hợp lệ nhưng thiếu scope?
11. Wrong audience/issuer/token type có bị reject đúng resource trust policy?
12. Tenant/object deny có được kiểm riêng scope?
13. `WWW-Authenticate` header syntax/escaping được test?
14. `error_description` có tránh raw token/PII/internal secrets?
15. `error_uri` có trusted public URL và không chứa token?
16. Có xử lý response body không mâu thuẫn Bearer challenge?
17. Có tách authenticated but denied khỏi not authenticated?
18. Không tạo principal từ AS unavailable/protocol failure?
19. Không có `permitAll` như fallback AS outage?
20. Không negative-cache AS caller 401, 429/5xx/timeout?
21. Negative cache chỉ chứa confirmed inactive và bounded size/TTL?
22. Positive cache có deadline không vượt token `exp`/revoke budget?
23. Known revoke tombstone có override positive cache?
24. Có fencing để ngăn stale active write sau revoke?
25. Caching có partition theo trusted issuer/recipient/context?
26. Có tách AS TLS trust failure với temporary AS 5xx?
27. Không auto-follow untrusted redirects khi POST token to AS?
28. DPoP/mTLS sender-proof profile có được enforce mỗi request?
29. Không downgrade DPoP-bound token sang Bearer thường?
30. Client chỉ refresh/retry bounded khi 401 invalid_token phù hợp?
31. Client không tự refresh khi 403 insufficient_scope?
32. Client không gửi refresh token như access token tới RS?
33. Có single-flight cho refresh token rotation?
34. Client retries business writes có idempotency không?
35. M2M Client credential/token acquisition errors có policy riêng?
36. Spring Bearer filter/entry point/denied handler được test đúng version?
37. Có raw Bearer + fake AS integration tests, không chỉ `opaqueToken()` helper?
38. Có tests AS HTTP 200 inactive vs AS HTTP 401 caller?
39. Có tests no principal/no DB side effects on deny?
40. Có tests wrong audience/tenant/exp/scopes/DPoP?
41. Có metrics phân biệt authentication, authz và availability?
42. Metrics labels không chứa tokens/PII/high-cardinality identifiers?
43. Có SLO cho expiry, revoke-to-deny và AS dependency?
44. Có runbook/owner cho AS secret rotation, 429/5xx, client refresh storms?
45. Có security incident process cho token leakage/unauthorized acceptance?

## 50. Câu hỏi tự kiểm tra và đáp án

**1. Vì sao AS HTTP 200 có thể dẫn tới RS HTTP 401?**  
Vì AS HTTP 200 cho một introspection request xử lý thành công có thể chứa `{"active":false}`. RS không chấp nhận credential và trả 401 Bearer `invalid_token` cho OAuth Client.

**2. `active=false` có chứng minh token bị admin thu hồi không?**  
Không. Nó có thể là expired, unknown, revoked hoặc AS policy. Không suy lý do cụ thể chỉ từ Boolean.

**3. AS HTTP 401 trên introspection có chứng minh user access token invalid không?**  
Không; có thể RS Client credentials/permission sai. Đây là failure ở caller authentication.

**4. AS HTTP 429/503 có được negative-cache thành inactive không?**  
Không. AS chưa cung cấp token-state result.

**5. Token active với scope read nhưng API cần write trả lỗi nào?**  
Thông thường 403 `insufficient_scope` theo RFC 6750 cho Bearer-protected resource.

**6. Token active nhưng sai audience cho RS hiện tại có được dùng không?**  
Không. RS phải kiểm exact intended audience, dù AS active=true.

**7. Không gửi Bearer token tới protected API thì trả gì?**  
Thường 401 kèm Bearer challenge **không có `error`**, theo hướng dẫn RFC 6750 cho missing auth info.

**8. Authorization header sai Bearer grammar có phải AS đã revoke token không?**  
Không. Đây có thể là `invalid_request` tại RS request parser, trước AS.

**9. `HTTP 200 {"active":"true"}` có thể được ép kiểu thành active=true không?**  
Không. RFC 7662 `active` là Boolean, không phải String.

**10. RFC 7662 có bắt buộc `exp` trong mọi response không?**  
Không. Nếu cache cần upper validity bound mà AS không trả và không có contract đáng tin khác, không cache vô hạn.

**11. Token `exp` đúng bằng hiện tại thì sao?**  
`now >= exp` phải reject.

**12. Cache còn 10s nhưng token `exp` đã qua thì sao?**  
Token expiry thắng. Cached snapshot không làm sống lại credential.

**13. AS đã confirmed `active=false`, RS còn positive cache cũ?**  
Invalidate/tombstone và deny, không fallback active cache.

**14. `token_type_hint=access_token` có chứng minh đó là access token?**  
Không, chỉ là hint; token kind cần được xác minh theo AS/RS contract.

**15. Có thể dùng refresh token gửi trực tiếp vào Resource Server không?**  
Không. Refresh token chỉ dùng ở AS token endpoint theo đúng OAuth grant.

**16. ID token OIDC có thể dùng thay access token API nếu có `sub` không?**  
Không. ID token không phải OAuth access credential cho RS.

**17. Một token DPoP-bound có cached active state thì có phải kiểm proof mới không?**  
Có. Sender proof/current request binding phải được kiểm theo DPoP profile.

**18. RS cần trả `invalid_dpop_proof` hay `invalid_token`?**  
Theo DPoP profile/error condition cụ thể; không ép mọi DPoP error thành Bearer `invalid_token`.

**19. Vì sao mọi `401` không nên kích hoạt refresh?**  
Có thể missing header, wrong audience/config, caller auth misclassification hoặc profile error. Dùng Bearer challenge và bounded policy.

**20. Vì sao Client không refresh sau `403 insufficient_scope` theo mặc định?**  
Refresh same grant không tự mở rộng scope; cần authorization/consent/role policy.

**21. Tại sao refresh đồng thời gây rủi ro?**  
Refresh-token rotation có thể dẫn tới reuse detection khi nhiều requests dùng token cũ; dùng single-flight/atomic state.

**22. AS outage có được cấp quyền tạm bằng `permitAll` không?**  
Không. Fail closed hoặc verified cached fallback chỉ trong absolute TTL và operation policy đã approved.

**23. Vì sao 503 không tự xuất hiện khi ném `OAuth2IntrospectionException`?**  
HTTP error mapping phụ thuộc framework filter/entry-point/handler và version; cần custom integration/test đúng vị trí.

**24. Test `spring-security-test` `opaqueToken()` có chứng minh AS HTTP 200 inactive dẫn đến RS 401 không?**  
Không. Helper có thể inject authentication, bỏ qua HTTP introspection; cần raw Bearer integration với fake AS.

**25. Quy tắc ngữ nghĩa lỗi quan trọng nhất là gì?**  
**Chỉ gọi token invalid khi có bằng chứng credential không được chấp nhận; phân biệt rõ thiếu quyền và không thể xác minh, fail closed mà không bóp méo token-state result.**

## 51. Bài thực hành

### 51.1. Bài A — Phân biệt AS HTTP 200 inactive và AS HTTP 401 caller

Tạo mock AS:
- Với T-expired trả `HTTP 200 {"active":false}`.
- Với RS secret sai trả AS HTTP 401.

Gửi hai requests qua full Spring Security chain, kiểm RS public status/challenge và internal reason class khác nhau. Assert AS caller 401 **không** ghi negative inactive cache.

### 51.2. Bài B — Missing vs malformed credentials

Gửi protected API:
- Không có `Authorization`.
- `Authorization: Bearer` thiếu token.
- Duplicate credential headers.
- Raw token có malformed grammar.

Kiểm responses và Bearer challenges theo implementation/RFC, không có controller side effects.

### 51.3. Bài C — `invalid_token` vs `insufficient_scope`

AS trả active=true scope read cho token T-read. Gọi GET read và POST write; GET được permit khi object policy đạt, POST 403 insufficient_scope. AS active=false cho T-expired phải 401 invalid_token, không 403.

### 51.4. Bài D — Wrong issuer/audience

AS trả active=true nhưng aud Billing hoặc iss khác trusted AS. Documents RS phải reject. Không tăng scope hoặc chấp nhận issuer mới chỉ để tests pass.

### 51.5. Bài E — Token kind confusion

Dùng synthetic refresh token/ID token ở API. AS stub có thể trả response nhìn giống active token để phát hiện RS thiếu kind validation; must reject according to profile.

### 51.6. Bài F — Clock và expiry boundary

Dùng fake `Clock` để kiểm `now==exp`, `cacheNotAfter` và skew policy. Assert expired token không bao giờ accepted dù cache positive vẫn còn.

### 51.7. Bài G — Revocation race

Cho in-flight `active=true` version cũ về sau revoke tombstone mới. Test CAS/version fencing ngăn ghi stale positive, mọi RS deny trong SLO.

### 51.8. Bài H — AS HTTP 429/5xx/timeout

Mock AS lần lượt 429, 503, connect timeout. RS fail closed khi cache miss; không negative-cache như `active=false`; bounded retries, no token leakage.

### 51.9. Bài I — Client single-flight refresh

Mô phỏng 20 parallel 401 invalid_token, một refresh-token family có rotation. Bảo đảm chỉ một refresh operation, các requests chỉ dùng new access token sau atomic update, no infinite retry.

### 51.10. Bài J — 403 thiếu scope không làm refresh

Client gọi write với read token. RS trả `403 insufficient_scope`. Assert refresh API call count = 0 và UI chuyển sang permission/consent workflow.

### 51.11. Bài K — DPoP/mTLS binding

AS trả active=true cho sender-bound access token. Thử thiếu proof, wrong `ath`, replayed `jti` hoặc wrong certificate. RS deny theo profile; không fallback Bearer.

### 51.12. Bài L — Sanitized challenge/observability

Dùng synthetic token chứa marker độc đáo. Quét response headers/body, logs, traces, metrics/Redis keys để bảo đảm marker không xuất hiện; errors vẫn có correlation ID và low-cardinality reason classes.

## 52. Những hiểu nhầm thường gặp

| Hiểu nhầm | Điều đúng |
|---|---|
| “AS trả 200 nghĩa token active.” | Phải đọc Boolean `active` từ trusted JSON. |
| “AS 401 nghĩa user access token expired.” | Có thể RS caller secret/permission sai. |
| “Token bị AS timeout là invalid_token.” | Chưa có token-state result, fail closed vì unavailable. |
| “Token active nghĩa API action luôn được cho phép.” | Cần scope, tenant, object, sender policy. |
| “HTTP 401 là user thiếu role.” | 401 là authentication challenge; 403 thường là authorization deny. |
| “HTTP 403 nghĩa refresh token sẽ sửa được.” | Không tự tăng scopes/tenant entitlements. |
| “Thiếu Bearer token nên trả error=invalid_token.” | Thường challenge không có error code khi missing auth info. |
| “Mọi malformed header phải gửi AS check token.” | RS có thể reject `invalid_request` trước introspection. |
| “`active=false` chắc chắn là revoked by admin.” | Không suy được nguyên nhân nội bộ. |
| “JWT parser có thể đọc mọi OAuth access token.” | Opaque token không bắt buộc có JWT structure. |
| “`token_type_hint` chứng minh token kind.” | Hint không thay validation. |
| “ID token OIDC có `sub` thì gọi API được.” | ID token không phải access token cho RS. |
| “Sai audience chỉ thiếu scope.” | Audience là RS/resource boundary riêng. |
| “TTL cache có thể reset khi AS lỗi.” | Không kéo dài beyond immutable deadline/exp/revoke budget. |
| “Negative-cache 500 giúp giảm AS calls.” | 500 là dependency error, không confirmed inactive. |
| “Xóa Redis key sau revoke là đủ.” | In-flight stale active write có thể hồi sinh token. |
| “Có circuit breaker thì authentication vẫn an toàn tự động.” | Breaker chỉ giảm calls; không cấp principal. |
| “API trả 503 khi ném exception tên unavailable.” | Cần đúng filter/error translation và tests. |
| “Client nên refresh khi thấy bất kỳ 4xx.” | Sai; phân biệt 400/401/403. |
| “Thử refresh nhiều lần tốt hơn.” | Có thể gây retry storm/reuse detection. |
| “Có bearer token mới là có quyền vào mọi tenant.” | Scope/tenant/object policy vẫn phải kiểm. |
| “DPoP-bound access token dùng như Bearer thường được.” | Bỏ proof là downgrade sender constraint. |
| “Error description càng chi tiết càng hữu ích.” | Có thể làm lộ token/PII/grant state. |
| “Một test `opaqueToken()` chứng minh introspection HTTP status.” | Mock principal có thể bypass real token processing. |
| “Số invalid_token tăng chắc vì user tokens bị revoke.” | Có thể malformed Client release, AS caller config, wrong audience, cache bugs. |

## 53. Tài liệu tham khảo và giới hạn áp dụng

- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): `WWW-Authenticate`, `invalid_request`, `invalid_token`, `insufficient_scope` và HTTP response status guidance.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): AS HTTP introspection, Boolean `active`, optional token metadata, authenticated caller và privacy.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): grants, token endpoint, scope và Client/AS/RS roles.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation và propagation.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): current OAuth security recommendations, leakage, sender constraints và refresh protection.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): intended resource/audience separation.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT validation contrast with opaque access tokens.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): Client authentication/certificate-bound access token.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP proof error/nonce semantics, sender constraints và replay defenses.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): standard HTTP API problem details, supplementary to Bearer challenges where appropriate.
- [Spring Security Reference — Servlet Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `OpaqueTokenIntrospector` và opaque authentication.
- [Spring Security Reference — Servlet Bearer Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html): Bearer token processing/challenges.
- [Spring Security Reference — Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html): filters/`SecurityFilterChain`/`ExceptionTranslationFilter`.
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): authority/scope policy.
- [Spring Boot Reference — Spring Security](https://docs.spring.io/spring-boot/reference/web/spring-security.html): Boot auto-configuration and security integration.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): failure handling, login/auth controls.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege and policy denial.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): sensitive token/PII redaction and security audits.

Các code snippets, metric names, TTLs và status mapping dành cho availability là **mô hình minh họa**, không phải tính năng Spring tự có hoặc yêu cầu RFC bắt buộc ngoài phạm vi được mô tả. Cần kiểm tương thích với exact Spring Boot/Security version, AS profile và OAuth Client trước khi dùng production.

## 54. Kết luận: token không hợp lệ phải được diễn đạt đúng nghĩa

Đối với **opaque OAuth 2.0 access token**, Resource Server cần phân biệt bốn kết luận:

1. **Thiếu/sai cách trình token:** request chưa có credential hoặc Bearer usage malformed. Dùng `401` challenge không error code khi thiếu auth info, hoặc `400 invalid_request` cho lỗi request theo RFC 6750; không giả kết luận token revoked.
2. **Token thực sự không được chấp nhận:** AS trusted trả `active=false`, hoặc RS xác minh token sai issuer/audience/type/expiry/context. Dùng Bearer `401 invalid_token` phù hợp, không tiết lộ lý do nhạy cảm, không dùng cached allow để override.
3. **Token hợp lệ nhưng thiếu quyền:** scope, tenant, role hoặc object policy không cho phép. Dùng `403 insufficient_scope` khi thật sự thiếu scope; với tenant/object denial có thể `403`/safe `404` theo security policy.
4. **RS không thể xác minh token:** AS caller credentials lỗi, AS 429/5xx/timeout, TLS/protocol failure. **Fail closed**, không fabricate `active=false`, không tự mở quyền. Availability mapping (ví dụ `503`) cần triển khai và test rõ ràng.

**Error semantics đúng là một phần của security architecture, không chỉ là HTTP formatting.** Một ứng dụng tốt cho Client đủ tín hiệu để refresh/authorize/retry hợp lý, giúp operator phân biệt lỗi token với lỗi AS, và luôn bảo vệ scope, audience, expiration, revocation, caching cùng những dữ liệu nhạy cảm của người dùng.
