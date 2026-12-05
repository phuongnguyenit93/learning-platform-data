# Authorization server lỗi

## 1. Vấn đề: token không hợp lệ khác với AS không thể xác minh token

Trong OAuth 2.0, **Authorization Server (AS)** phát và quản lý access token; **Resource Server (RS)** nhận token khi client gọi API. Với **opaque access token**, RS thường cần gọi **token introspection endpoint** của AS theo RFC 7662 để kiểm trạng thái token và metadata như scope, audience, subject, thời hạn và thu hồi.

Khi AS gặp sự cố, hệ thống thường mắc một trong hai lỗi trái ngược:

1. **Fail open:** AS timeout nhưng RS cho phép request để “giữ availability”.
2. **Đánh đồng mọi lỗi với token invalid:** AS HTTP 401 vì **credentials introspection của RS** sai, nhưng API thông báo access token của user đã bị thu hồi và yêu cầu đăng nhập lại.

Lỗi thứ nhất phá bảo mật. Lỗi thứ hai che mất nguyên nhân sự cố và tạo retry/login storm. Cả hai cho thấy cần hiểu đúng **error semantics**.

~~~text
GET /api/orders/123
Authorization: Bearer opaque-T1

RS --> POST https://auth.example.com/oauth2/introspect
       token=opaque-T1
AS --> ???
~~~

Không phải mọi response của AS đều có cùng ý nghĩa:

| Kết quả AS | Đã xác minh token? | RS kết luận gì? |
| --- | --- | --- |
| HTTP 200 `{"active":true,...}`, metadata hợp lệ | Có, theo AS–RS contract | Tiếp tục issuer/audience/time/scope/ACL |
| HTTP 200 `{"active":false}` | Có, negative decision | Không cấp Authentication |
| HTTP 401 do RS client secret sai | **Không** | Lỗi caller authentication, không chứng minh user token invalid |
| HTTP 403 do RS không được introspect | **Không** | Lỗi caller authorization, không suy token revoked |
| HTTP 429 rate limit | **Không** | AS đang hạn chế traffic; load shedding |
| HTTP 5xx, TLS error, timeout | **Không** | Không có quyết định mới đáng tin; fail closed |
| HTTP 200 JSON sai schema | **Không** | Không tạo principal từ dữ liệu thiếu/sai kiểu |

**Quy tắc:** *Không xác minh được* không đồng nghĩa *token chắc chắn không hợp lệ*, nhưng **không đủ căn cứ để cấp quyền**.

### 1.1. Phạm vi

Bài **Authorization server lỗi** thuộc chương **Error semantics** của module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Trọng tâm là opaque access token, AS introspection RFC 7662 và cách RS xử lý lỗi:

- Lỗi **introspection endpoint** so với `active:false`.
- Lỗi lúc **client xin token** tại AS token/authorization endpoint so với lỗi RS xác minh token.
- Lỗi **authentication** so với thiếu scope/audience/ACL.
- Lỗi **upstream availability** so với HTTP status RS trả cho caller.
- Fail-closed, positive cache, timeouts, retries/circuit breaker, revocation và secret handling.

### 1.2. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân loại RFC 7662 result theo token decision, caller auth, protocol/schema, transport, rate limit và availability.
2. Phân biệt HTTP status AS → RS với status RS → client.
3. Thiết kế mapping 401/403/503 có kiểm soát, không gán sai nhãn revoked.
4. Quyết định khi nào positive introspection cache còn hạn được dùng và khi nào phải fail closed.
5. Thiết kế timeout, bounded retry/backoff, single-flight, circuit breaker, overload protection.
6. Không rò Bearer token, RS client secret hay principal metadata trong logs/traces/errors.
7. Áp dụng Spring Security `OpaqueTokenIntrospector` và error-classification contract.
8. Lập integration tests, fault-injection matrix, metrics và runbook AS incident.

## 2. Kiến trúc và điểm lỗi phát sinh

~~~mermaid
flowchart TD
    C["Client + opaque Bearer token"] -->|"Authorization: Bearer T1"| G["Gateway"]
    G --> F["RS BearerTokenAuthenticationFilter"]
    F --> I["OpaqueTokenIntrospector"]
    I -->|"TLS + RS caller authentication"| AS["AS introspection endpoint"]
    AS --> TS[("Token state / policy store")]
    AS -->|"HTTP response or network fault"| I
    I --> V{"Verified active, policy valid?"}
    V -->|Yes| Z["RS authorization: scope, audience, ACL"]
    V -->|No| D["Deny without principal"]
    Z --> B["Business action"]
    I -.-> CACHE[("Bounded verified positive cache")]
~~~

Chỉ rõ **request nào lỗi**, **ai là caller**, **đã có token decision đáng tin hay chưa**:

| Ranh giới | Caller | Đích | Credential | Lỗi điển hình |
| --- | --- | --- | --- | --- |
| Client → RS | Browser/mobile/service | Orders API | Bearer access token | Missing/invalid token, insufficient scope |
| RS → AS | Orders RS | Introspection endpoint | RS Basic/mTLS/private_key_jwt caller credential + token | Credential sai, AS timeout/429/5xx |
| AS → token store | AS | DB/token state | Internal service auth | Replication lag, stale revoke, DB outage |
| RS → cache | RS | Local/Redis | Token fingerprint + verified principal | Stale, context mismatch, cache outage |
| RS → business DB | Authenticated RS | Orders DB | DB workload identity | Tenant/ACL/transaction errors |

**RS introspection credential không phải OAuth access token của user.** AS HTTP 401 cho RS không chứng minh Bearer T1 đã expired/revoked.

### 2.1. Hai endpoints khác nhau

~~~text
Client -> RS:
  GET https://api.example.com/orders/123

RS -> AS:
  POST https://auth.example.com/oauth2/introspect
~~~

HTTP 401 ở đường RS → AS là **upstream status**. RS không tự động trả cùng status cho client; việc mapping dựa trên error class và API contract.

### 2.2. Nhiều AS endpoints, nhiều semantics

~~~text
/authorize           Authorization endpoint (front channel)
/token               Token endpoint (grant, refresh, exchange)
/oauth2/introspect   Introspection endpoint
/revoke              Revocation endpoint
/.well-known/...     Discovery metadata (nếu hỗ trợ)
~~~

Một lỗi `invalid_grant` từ token endpoint không phải introspection response `active:false`. Authorization endpoint không trả JSON introspection; không dùng chung parser/error mapper.

### 2.3. AS có nhiều replicas

~~~text
RS -> AS gateway -> AS replica A -> token store
                 -> AS replica B -> read replica
~~~

Token vừa revoked nhưng replica B có thể đồng bộ chậm; RS nhận `active:true` stale dù AS ở region A đã biết revoke. Đây là **consistency/propagation**, không phải AS timeout.

## 3. RFC 7662: `active:false` là negative result, không phải HTTP error

Introspection thành công về giao thức thường là HTTP 200 với JSON có Boolean `active`.

### 3.1. Active token vẫn cần authorization

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/orders"],
  "scope": "orders.read",
  "sub": "user-42",
  "exp": 1893456000
}
~~~

Khi AS trả `active:true`, RS tiếp tục kiểm:

- Expected trusted issuer `iss` (nếu contract yêu cầu).
- Exact expected audience `aud` của Orders.
- `exp`/`nbf` và đồng hồ UTC.
- Scope của route/action.
- Tenant/resource ownership/ACL và sender binding DPoP/mTLS nếu áp dụng.

Các trường ngoài `active` là **optional theo RFC 7662**, nhưng có thể **mandatory theo AS–RS contract**. Không tự bịa `aud` hoặc `tenant_id` nếu response thiếu.

### 3.2. Token inactive: HTTP thành công nhưng không xác thực

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

RS không cấp Authentication. AS có thể trả như vậy cho unknown, expired, revoked, không hợp lệ hoặc không được introspect trong context hiện tại.

**Không suy nguyên nhân “đã thu hồi” chỉ từ `active:false`**. AS có lý do privacy khi không phân biệt unknown và revoked tokens.

### 3.3. Các kết quả sai kiểu

~~~json
{"active":"false"}
~~~

~~~json
{"active":"true"}
~~~

~~~json
{}
~~~

~~~json
{"active":null}
~~~

Không tự ép chuỗi `"true"` thành Boolean để cho phép. Nếu parser/contract yêu cầu `active` Boolean, các responses trên đều phải **không cấp principal** và được báo schema/protocol error, không mặc định active.

### 3.4. HTTP khác 200 không phải token decision

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="as-introspection"
Content-Type: application/json

{"error":"invalid_client"}
~~~

RS authentication với AS thất bại; không phải `{"active":false}`. Tương tự HTTP 429/500/503/504 hoặc TLS failure không cung cấp quyết định token. Không parse body lạ của non-200 để cố lấy `active:true`.

### 3.5. HTTP 200 nhưng body ứng dụng sai chuẩn

~~~json
{"error":"temporarily_unavailable"}
~~~

Nếu AS/proxy trả body này với HTTP 200, vẫn **không có `active:Boolean`**. Không tạo principal; phân loại lỗi giao thức/schema và alert AS owner.

## 4. Error taxonomy: phân loại trước khi quyết định phản hồi

Một mô hình tối thiểu:

| Nhóm | Bằng chứng | Token state đã biết? | Hành động RS |
| --- | --- | --- | --- |
| `TOKEN_INACTIVE` | HTTP 200 + `active:false` | Negative decision | Không tạo principal |
| `TOKEN_POLICY_INVALID` | `active:true` nhưng issuer/aud/time sai | Không hợp lệ tại RS này | Không tạo principal |
| `INSUFFICIENT_SCOPE` | Authenticated token thiếu scope | Token-level authn OK, action không đủ quyền | 403 |
| `BUSINESS_FORBIDDEN` | Tenant/ACL deny | Authn OK, business authz không đủ | 403/404 theo contract |
| `AS_CALLER_AUTH_FAILED` | Upstream 401 `invalid_client` | **Unknown** | Alert credentials, fail closed |
| `AS_CALLER_FORBIDDEN` | Upstream 403 | **Unknown** | Kiểm caller registration, fail closed |
| `INTROSPECTION_BAD_REQUEST` | Upstream 400 | **Unknown** | Sửa request/schema, fail closed |
| `AS_RATE_LIMITED` | Upstream 429 | **Unknown** | Load shed, retry có giới hạn |
| `AS_UNAVAILABLE` | Upstream 5xx hoặc timeout | **Unknown** | Positive cache trong hạn hoặc fail closed |
| `AS_TLS_FAILURE` | Certificate/hostname/handshake failed | **Unknown** | Fail closed, alert TLS/trust |
| `INTROSPECTION_SCHEMA_ERROR` | 200 + malformed/missing `active` | **Unknown** | Fail closed, alert schema |
| `CACHE_CONTEXT_ERROR` | Entry sai issuer/aud/policy | Untrusted cache state | Invalidate/deny, investigate |

**Đừng rút gọn tất cả thành một `Boolean tokenValid`.** Giá trị false có thể che sự cố AS credential hoặc mạng và khiến hệ thống vận hành sai.

### 4.1. Error classification là dữ liệu nội bộ

~~~text
code: AS_CALLER_AUTH_FAILED
source: oauth-introspection
resource_server: orders-api
retryable: false until credentials corrected
token_decision: UNKNOWN
~~~

Không cần công bố mã nội bộ, RS client ID hay token metadata cho API caller. External HTTP status/body là contract **đã tối thiểu hóa**, khác log/metrics nội bộ.

### 4.2. Ba câu hỏi vận hành khác nhau

~~~text
AS timeout:
  Can we say token active? NO.
  Can we say token revoked? NO.
  Can we execute protected mutation? NO.

AS returns active=false:
  Is there trusted negative decision? YES.
  Can we authenticate? NO.
  Can the client refresh/re-authenticate? Depends on OAuth flow.

AS returns active=true but scope is missing:
  Is token potentially authenticated? YES, if all token policy checks pass.
  Can the caller perform this action? NO.
  Will user re-login necessarily fix it? NO.
~~~

### 4.3. Không nên có fallback “unknown → active”

Một implementation sai:

~~~java
try {
    return introspector.introspect(token);
} catch (Exception ex) {
    return lastPrincipalOrAnonymousWithAdminRights();
}
~~~

Đây là **fail open**. Ngay cả exception chỉ do network, không có thông tin xác minh thì không thể tạo principal mới. Positive cache chỉ được sử dụng nếu **trước đó đã xác minh** và vẫn còn hiệu lực theo TTL/policy; không được dùng một principal bất kỳ từ user/session trước.

## 5. HTTP status ở hai biên: AS → RS và RS → client

**Không chuyển tiếp status của AS sang RS một cách máy móc.**

| AS / RS nội bộ | Ý nghĩa | Gợi ý phản hồi RS cho client |
| --- | --- | --- |
| AS 200 `active:false` | Negative token decision | `401 Unauthorized` + Bearer `invalid_token` (RFC 6750) |
| AS 200 active=true, aud/iss/exp policy fail | Token không hợp lệ cho RS | Thường `401 invalid_token` |
| Authenticated token thiếu scope | Authorization thất bại | `403 Forbidden` + `insufficient_scope` nếu phù hợp |
| Authenticated token nhưng tenant/object ACL deny | Business authorization thất bại | `403` hoặc `404` theo anti-enumeration policy |
| AS 401 `invalid_client` | RS introspection caller sai credential | Thường `503`/5xx dependency error theo contract |
| AS 403 caller forbidden | RS không được phép introspect | `503`/5xx + alert configuration |
| AS 429 | Upstream overload | `503` hoặc `429` nếu RS chủ động rate-limit caller |
| AS 500/502/503/504 | Upstream availability problem | `503 Service Unavailable` theo contract |
| AS timeout/network | Không có verified decision | `503`/`504` theo architecture contract |
| AS 200 malformed schema | Không có verified decision | Fail closed, 5xx protocol/dependency |
| Client request thiếu token | Chưa xác thực | `401` Bearer challenge |

Đây là **mapping thiết kế gợi ý**, không phải RFC 7662 hay Spring Security bắt buộc dùng tất cả HTTP status này. `503/504` cần được triển khai/test ở RS/gateway. Framework mặc định có thể ánh xạ một số introspection exceptions thành 401 nếu không tùy biến.

### 5.1. Ví dụ 401 cho token inactive

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/invalid-token",
  "title": "Unauthorized",
  "status": 401
}
~~~

Body là API contract minh họa; RFC 6750 quy định Bearer challenge, không đòi đúng JSON body này. Không tiết lộ subject hoặc nguyên nhân AS ẩn sau `active:false`.

### 5.2. Ví dụ 403 thiếu scope

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.write"
Cache-Control: no-store
~~~

Chỉ đưa scope nếu tên này được phép công bố. Không public tenant/role policy nội bộ qua error detail.

### 5.3. Ví dụ 503 khi không xác minh được

~~~http
HTTP/1.1 503 Service Unavailable
Cache-Control: no-store
Content-Type: application/problem+json
Retry-After: 5

{
  "type": "https://api.example.com/problems/identity-verification-unavailable",
  "title": "Authentication service temporarily unavailable",
  "status": 503,
  "requestId": "req-abc"
}
~~~

`Retry-After` chỉ phát khi có căn cứ hướng client retry; không chọn số ngẫu nhiên cho mọi lỗi. POST charge/refund cần **idempotency contract** trước khi tự động retry. Không phát `WWW-Authenticate: Bearer error="invalid_token"` khi chỉ biết AS unavailable.

### 5.4. Vòng lặp do trả nhầm 401

~~~text
AS introspection caller secret expired
  -> AS returns 401 to RS
  -> RS mistakenly returns invalid_token to app
  -> app refreshes user token
  -> new token hits RS
  -> RS still gets AS 401
  -> refresh/re-login storm
~~~

Refresh user access token **không sửa được secret của RS**. Phải phân loại lỗi caller auth ở RS và alert vận hành.

## 6. Authorization endpoint và token endpoint: lỗi của AS khi cấp token

Không phải mọi câu hỏi “AS lỗi” đều liên quan introspection. Client có thể nhận OAuth error ngay lúc **xin access token**, trước khi gọi RS.

### 6.1. Authorization endpoint (front-channel)

Ví dụ user từ chối consent; với redirect URI đã xác minh, AS có thể trả redirect chứa:

~~~http
HTTP/1.1 302 Found
Location: https://shop.example.com/callback?error=access_denied&state=opaque-state
~~~

`state` từ request cần được AS/client xử lý đúng và client phải kiểm chống CSRF/correlation. **Nếu client_id hoặc redirect_uri không hợp lệ, AS không được tùy tiện redirect** tới URI do attacker khai để mang mã/token/error. Lỗi ở browser front-channel không giống lỗi API Bearer `invalid_token`.

### 6.2. Token endpoint

Một authorization code đã hết hạn hoặc đã dùng:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{"error":"invalid_grant"}
~~~

Một refresh token bị thu hồi cũng có thể dẫn đến `invalid_grant`, nhưng chính xác semantics do AS/grant policy quyết định. **Đừng map `invalid_grant` thành `active:false` của một opaque access token cụ thể**.

### 6.3. Token endpoint `invalid_client`

Nếu confidential OAuth client authentication thất bại, token endpoint có thể trả lỗi `invalid_client`, trong một số trường hợp HTTP 401 kèm challenge theo RFC 6749.

Đây là **credential của OAuth client xin token**, không phải nhất thiết credential của RS gọi introspection. Một hệ thống có thể có:

~~~text
OAuth client receiving token: shop-web
RS introspection caller: orders-rs-introspection
Backend token exchange client: orders-workload
~~~

Ba identities có thể dùng AS và credentials/policies khác nhau. Phải kiểm lỗi trên đúng role/endpoint.

### 6.4. Các OAuth error codes không đồng nghĩa AS outage

| OAuth error | Ví dụ ý nghĩa | Người cần sửa |
| --- | --- | --- |
| `invalid_request` | Thiếu/malformed parameter | Client/integration |
| `invalid_client` | OAuth client auth failed | Client secret/cert/registration |
| `invalid_grant` | Authorization code/refresh grant không hợp lệ | Grant lifecycle/client |
| `unauthorized_client` | Client không được dùng grant | AS registration/policy |
| `unsupported_grant_type` | AS không hỗ trợ grant | Protocol integration |
| `invalid_scope` | Scope không hợp lệ/vượt grant | Client request/policy |
| `temporarily_unavailable` | AS hiện không thể phục vụ theo context endpoint | Retry có giới hạn/operations |
| `server_error` | AS xử lý lỗi nội bộ | AS operations |

Mã trong bảng xuất hiện ở **authorization/token flows** theo chuẩn/profile tương ứng, không phải mọi mã đều được RFC 7662 yêu cầu cho introspection. Với resource indicators RFC 8707, AS cũng có thể dùng `invalid_target` khi resource được yêu cầu không phù hợp.

### 6.5. Khi AS lỗi sau khi client gửi refresh

Nếu timeout xảy ra **sau khi AS đã rotate refresh token**, client không biết response thành công hay không. Retry refresh theo cách không kiểm soát có thể kích hoạt reuse detection/token-family revocation theo AS policy. Đây là lý do client cần contract về idempotency, concurrency, one-time refresh và error recovery. **Không giả định timeout nghĩa AS chưa commit.**

## 7. Decision tree: xử lý theo bằng chứng tin cậy

~~~mermaid
flowchart TD
    S["Incoming opaque token"] --> C{"Verified positive cache hit, context and hard TTL valid?"}
    C -->|Yes| V["Verified principal within allowed freshness"]
    C -->|No| AS["Call trusted AS introspection"]
    AS --> H{"HTTP 200 + valid JSON active:Boolean?"}
    H -->|No| E{"Transport/HTTP/schema error?"}
    E -->|Yes| D["Unknown token state: fail closed or valid existing cache only"]
    H -->|Yes| A{"active == true?"}
    A -->|No| I["Token inactive: no principal / 401"]
    A -->|Yes| P{"issuer/audience/exp/contract valid?"}
    P -->|No| I
    P -->|Yes| V
    V --> SC{"Required scope?"}
    SC -->|No| F["403 insufficient_scope"]
    SC -->|Yes| ACL{"Tenant/object ACL?"}
    ACL -->|No| F
    ACL -->|Yes| OK["Execute business action"]
~~~

### 7.1. Quy tắc rõ ràng

~~~text
positive_decision = successfully_verified_active_token
                    AND trusted_issuer_and_audience
                    AND valid_time
                    AND current_policy_context

unknown_decision != positive_decision

if cannot_verify_and_no_allowed_unexpired_positive:
    DO NOT AUTHENTICATE
~~~

Cache hit chỉ hợp lệ khi entry đúng **RS caller / issuer / audience / policy / token fingerprint** và hard TTL. Nó không bỏ các kiểm tra DPoP/mTLS request proof, scope hay business ACL.

## 8. AS HTTP 401: xác thực RS introspection caller thất bại

Ví dụ Orders RS gọi AS bằng client registration:

~~~text
orders-rs-introspection
  -> client authentication with HTTP Basic or approved method
  -> /oauth2/introspect
  -> introspect opaque access token T1
~~~

Sau rotate secret, RS còn dùng secret cũ:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <orders-rs-credential>
Content-Type: application/x-www-form-urlencoded

token=opaque-T1&token_type_hint=access_token
~~~

AS:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="introspection"
~~~

### 8.1. Những nguyên nhân có thể

- Secret/certificate của **RS caller** hết hạn hoặc bị rotate một phần.
- RS dùng nhầm client ID của OAuth app `shop-web` thay cho `orders-rs-introspection`.
- Sai secret injection/secret mount, ký tự newline, Base64 hoặc environment configuration.
- mTLS client certificate không được AS tin hoặc gateway không chuyển certificate identity đúng.
- RS gọi nhầm AS environment/realm, registration không tồn tại.
- AS/proxy đang từ chối authentication vì policy/clock/truststore.
- Một số token-endpoint style caller methods bị cấu hình sai trên introspection endpoint.

### 8.2. Những điều KHÔNG thể kết luận từ 401 này

- Không thể nói opaque T1 đã bị revoke.
- Không thể nói user-42 phải đăng nhập lại.
- Không thể tự cấp quyền nhờ cùng issuer hoặc prefix token.
- Không được thử lần lượt mọi secret/credential không được phê duyệt.
- Không chuyển private AS authentication challenge/secret metadata nguyên vẹn cho browser.

### 8.3. Vận hành đúng

1. Alert `AS_CALLER_AUTH_FAILED` theo RS, AS issuer và region.
2. Kiểm credential source/rotation phase, AS client registration, audience/caller permission.
3. Dùng một synthetic token/caller health probe được phê duyệt để kiểm mà không lộ token thật.
4. Tránh retry hàng chục lần với **cùng sai secret**.
5. Giữ RS fail-closed cho cache miss; chỉ dùng positive cache còn hạn nếu risk policy cho phép.
6. Rotate/redeploy có kiểm soát, đo introspection recovery trên **từng pod/region**.

Một cache hit ratio cao có thể **che lỗi credential** tới khi entries hết TTL. Do đó monitor AS caller authentication riêng, không dựa vào API HTTP success toàn hệ thống.

## 9. AS HTTP 403: quyền introspect của caller không đủ

Một AS có thể xác thực RS caller thành công nhưng từ chối caller introspect token/resource cụ thể:

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/json

{"error":"insufficient_introspection_privilege"}
~~~

Response JSON là **extension minh họa**, không phải RFC 7662 yêu cầu mã lỗi này. Một AS khác có thể trả `active:false` để bảo vệ privacy nếu token không thuộc resource mà caller có quyền introspect.

### 9.1. Nguyên nhân

- Orders RS caller không được phép hỏi metadata token dành Payments.
- Client registration bị giảm introspection scope/permission.
- AS authorization policy thay đổi mà RS chưa đổi.
- mTLS workload principal đúng nhưng không thuộc allowlist.
- Gateway/WAF/policy chặn caller dù AS token store hoạt động.

### 9.2. Vì sao 403 upstream không là 403 downstream?

AS 403 có thể có nghĩa **RS không được hỏi AS**, không phải user thiếu `orders.write`. Nếu RS trả 403 `insufficient_scope` cho user, nó đánh tráo nguyên nhân.

| Đường | HTTP 403 | Chủ thể thiếu quyền |
| --- | --- | --- |
| AS → RS | Caller introspection bị từ chối | **RS credential/principal** |
| RS → Client | Token đã xác thực nhưng action bị cấm | **End user / OAuth client** |

Cần đo và log tách riêng. Một AS 403 do RS authorization sai có thể nên thành dependency error `503` theo external API contract; không có tiêu chuẩn bắt buộc một status duy nhất.

### 9.3. Caller-scoped token introspection

AS có thể trả:

~~~text
orders-rs introspects T_orders -> active=true, aud=Orders
payments-rs introspects T_orders -> active=false
~~~

Đây là **negative token decision theo caller context**. RS thấy `active:false` phải từ chối; không tự suy lại audience bằng cách gọi AS bằng credentials của RS khác.

## 10. Timeout, DNS, TLS và mạng: lỗi trước khi có token result

Kết nối tới AS có thể thất bại **trước khi RS nhận bất kỳ HTTP response nào**.

### 10.1. Nhóm lỗi transport

| Lỗi | Mô tả | Token state |
| --- | --- | --- |
| Connect timeout | TCP connection/route không kết nối kịp | Unknown |
| Read/response timeout | AS không gửi response trong deadline | Unknown |
| DNS failure | Không resolve AS hostname | Unknown |
| TLS certificate expired | Không xác minh được trust | Unknown |
| TLS hostname mismatch | Chứng chỉ không dành hostname AS | Unknown |
| Handshake failure | mTLS cipher/trust/cert issue | Unknown |
| Connection reset | Kết nối bị đóng khi đang trao đổi | Unknown |
| Proxy 502/504 | AS gateway/upstream unavailable | Unknown |
| Connection pool exhausted | Client của RS không còn connection slot | Unknown |

### 10.2. Không chữa TLS failure bằng cách tắt validation

Sai:

~~~text
disableHostnameVerification=true
trustAllCertificates=true
acceptAnyIntrospectionEndpoint=true
~~~

Thay vì vậy, kiểm AS hostname/truststore, certificate rotation, approved CA roots và TLS termination. Chấp nhận kết nối TLS không đáng tin có thể cho attacker **trả giả `active:true`** hoặc lấy RS credentials/token đang được introspect.

### 10.3. Timeout không chứng minh AS chưa xử lý

Một request introspection là thao tác đọc trạng thái, thường có thể retry trong budget khi gặp transient network issue. Nhưng timeout có thể xảy ra **sau khi AS đã xử lý và trả response nhưng mạng làm mất**.

Không tự suy:

~~~text
timeout => AS never saw request
timeout => token inactive
timeout => token active
~~~

Với các AS flows **có side effect** (token issuance/refresh/rotation/revocation), retry còn phức tạp hơn vì AS có thể đã commit. Phải dùng protocol/grant-specific retry rules.

### 10.4. Time budget theo request

Giả sử:
 
~~~text
Client request SLO            = 300 ms
RS business processing budget = 120 ms
Remaining authn budget        = 180 ms
AS connect timeout            = 50 ms
AS response timeout           = 120 ms
Total introspection budget    = 150 ms (illustrative)
~~~

Các số chỉ minh họa. Mục tiêu là AS call **không vượt request deadline**, các retries không nhân latency vô hạn. Timeouts phải phù hợp network RTT p95/p99 và behavior failover của AS.

### 10.5. External HTTP code nên ổn định

AS DNS failure hoặc TLS error thường thuộc dependency availability; RS có thể trả 503 theo contract, nhưng **không tiết lộ AS hostname, certificate serial hoặc credentials** trong response body. Log nội bộ phải sanitize, có correlation request ID.

## 11. AS HTTP 429: rate limiting và overload

AS có thể dùng 429 để hạn chế request introspection quá nhiều:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 2
Cache-Control: no-store
~~~

### 11.1. Tại sao AS bị quá tải?

- RS introspect mọi Bearer request, không có bounded positive cache.
- Hàng trăm pods cold-start cùng lúc sau deployment.
- Một token hết TTL và hàng nghìn concurrent requests cùng miss: **cache stampede**.
- Attacker gửi hàng triệu random tokens tạo introspection flood.
- Mỗi RS tự retry 3–5 lần khi AS 429: **retry storm**.
- Shared cache bị lỗi làm tỷ lệ miss tăng đột ngột.
- Gateway/AS DB replication hoặc connection pool đang nghẽn.

### 11.2. Xử lý 429 an toàn

- Tôn trọng `Retry-After` theo AS policy nếu hợp lệ, trong **remaining request budget**.
- Giảm concurrency/queue, rate-limit request từ client và bảo vệ AS caller quotas.
- Dùng **single-flight** cho nhiều requests cùng token trong một cache instance.
- Áp dụng jitter để tránh hàng loạt retries cùng lúc.
- Nếu không xác minh được, **không tạo Authentication**.
- Không tự gán token `active:false` hoặc revoked chỉ vì 429.

### 11.3. Khi nào RS trả 429 cho client?

Hai tình huống:

1. RS **chủ động áp rate limit với chính client**; trả 429 với contract/quota của RS.
2. AS 429 do internal dependency quá tải; RS có thể trả 503 để diễn đạt khả năng xác minh tạm thời unavailable, hoặc 429 nếu API contract thật sự dùng signal upstream throttling.

Không sao chép mù `Retry-After` từ AS sang client nếu retry nhiều người dùng làm AS nghẽn thêm. Phân biệt **upstream AS quota** và **API caller quota**.

## 12. AS HTTP 500/502/503/504: backend và proxy failure

### 12.1. Phân biệt lỗi khi AS vẫn trả HTTP

| Status AS | Ví dụ | Điều RS biết |
| --- | --- | --- |
| 500 | AS application exception | Chưa có verified token state |
| 502 | AS gateway không đọc được upstream | Chưa có verified state |
| 503 | AS token store/replica unavailable | Chưa có verified state |
| 504 | AS gateway timeout | Chưa có verified state |

**Không dùng status code như bằng chứng token state**. Một AS 503 có thể là sự cố tạm thời; token có thể vẫn active hoặc revoked. Cần chính sách xác minh trước khi cho phép.

### 12.2. Fail-open “tạm” gây rủi ro gì?

Sai:

~~~java
if (asStatus >= 500) {
    return principalFromRequestBodyOrPreviousUser();
}
~~~

Điều này cho attacker một cơ hội lợi dụng đúng lúc AS đang lỗi. Attack có thể được **chủ động gây ra** bằng high-volume random tokens, rồi tiếp tục dùng token expired/revoked trong chế độ fail open.

### 12.3. AS health không là token validation

Một endpoint AS health trả 200 không chứng minh từng token có quyền. Tương tự, token-state store có thể bị partition và trả dữ liệu stale trong khi AS process vẫn healthy. Cần đo **introspection success by caller/context**, độ trễ token revocation và quorum/replication consistency.

### 12.4. Region failover

Khi AS region A 503, RS failover tới region B phải bảo đảm:
 
- Region B là endpoint AS tin cậy, cùng issuer/registration/policy hoặc được cấu hình chấp nhận.
- Credential/cert and DNS pinning policy đúng.
- Token store/revocation state đã đồng bộ đủ SLO.
- Không gửi raw token hoặc RS secret tới một URL từ header/request.
- Không chuyển sang AS của tenant khác rồi nhận `active:true` không đúng issuer/audience.

Failover chỉ khôi phục availability khi **trust và consistency** còn đúng; không có “fallback AS nào trả 200 cũng được”.

### 12.5. 400/404 thường là integration bug, không phải outage ngẫu nhiên

AS 400 có thể do form body thiếu `token`, sai encoding, `token_type_hint` không được hỗ trợ hoặc payload vượt policy; 404 có thể vì RS gọi nhầm `/introspect` path/realm. Retry mãi không giúp. Log sanitized request shape, verify AS discovery/config và regression test endpoint path; không dump raw form body chứa access token.

## 13. Response schema lỗi: HTTP 200 không bảo đảm token đã được kiểm

Khi AS nâng cấp phiên bản hoặc một reverse proxy lỗi, RS có thể nhận HTTP 200 nhưng JSON không đúng hợp đồng. Đây không phải một ngoại lệ hiếm trong hệ thống phân tán.

### 13.1. Ví dụ schema sai

~~~json
{"active": true, "aud": 42, "exp": "tomorrow"}
~~~

~~~json
{"active": true, "aud": ["https://api.example.com/payments"]}
~~~

~~~json
{"active": true, "scope": ["orders.read", "orders.write"]}
~~~

Ba response cần được đánh giá theo **AS–RS contract**:

- `aud=42` sai nếu contract yêu cầu String/Array<String>.
- `exp="tomorrow"` sai nếu contract yêu cầu NumericDate hoặc `Instant` sau normalization.
- `aud=Payments` không hợp lệ cho Orders dù token active.
- `scope` trong RFC 7662 là space-delimited String; một AS extension có thể dùng array nhưng phải có converter rõ ràng. Không tự coi mọi array/object đều trusted authorities.

### 13.2. Parser chống coercion

Sai:

~~~java
boolean active = Boolean.parseBoolean(String.valueOf(json.get("active")));
String audience = json.get("aud").toString();
if (audience.contains("orders")) allow();
~~~

Phần thứ hai có thể cho qua `orders-admin` hoặc attacker-controlled substring. Nên dùng type checks và exact membership:
 
~~~text
active must be JSON Boolean true
aud must be String or homogeneous String array by contract
expectedAudience must match an element exactly
iss must match configured trusted issuer
exp must be a valid time in the future when required
~~~

### 13.3. Null, missing và extension claims

Nếu `tenant_id`, `roles` hoặc `cnf` không bắt buộc theo mọi token type, RS phải định nghĩa **profile nào** đòi chúng. Không chấp nhận token DPoP-bound như Bearer thuần chỉ vì `cnf` converter không nhận dạng. Với opaque token, RS không thể đọc claim từ token text để “bù” JSON thiếu.

### 13.4. AS trả HTML/redirect

Nếu AS gateway redirect RS tới trang login HTML, introspector không được follow redirect sang origin không được phê duyệt rồi gửi Basic credential/token. Response HTML 200 cũng không thể được parser ép thành active. Introspection là **backchannel server-to-server**, không phải browser login flow.

### 13.5. Giới hạn response body

AS hoặc proxy bị lỗi có thể trả response rất lớn, JSON sâu hoặc lặp keys. Client HTTP cần max response size, JSON depth, content type và memory limits. Nếu parser gặp duplicate `active` keys, cần semantics strict theo thư viện/contract; tránh “last wins” không được review.

## 14. Positive introspection cache khi AS lỗi: một ngoại lệ có điều kiện

Caching có thể giảm AS QPS và giúp RS xử lý **một số** requests trong AS outage, nhưng chỉ với quyết định token **đã được xác minh từ trước và chưa quá hạn**.

### 14.1. Khác biệt giữa cache hit và cache miss

~~~text
t0: RS introspects T1 -> active=true, aud=Orders, exp future.
t1: RS stores verified principal with hard TTL=10 seconds.
t2: AS outage begins.
t3: T1 request, cache entry still within hard TTL:
    may use under approved security policy.
t4: New token T2, cache MISS:
    cannot verify -> fail closed.
t5: T1 cache entry passes hard TTL:
    cannot reuse, even if AS remains down.
~~~

**Không tạo principal cho T2 chỉ vì T1 từng hợp lệ**, không áp cached principal vào request của user khác.

### 14.2. TTL tuyệt đối

RFC 7662 nêu rằng nếu introspection response có `exp`, RS **MUST NOT cache response quá thời điểm đó**. Một công thức policy:

\[
TTL_{\mathrm{effective}}
=\max(0,\min(TTL_{\mathrm{policy}},exp-now-\delta)).
\]

Trong đó `δ` là clock/latency safety margin, `TTL_policy` là giới hạn risk/SLO.

~~~text
policy positive TTL = 15s
token exp - now     = 8s
clock margin        = 2s
effective TTL       = 6s
~~~

Không làm sliding expiration gia hạn lifetime mỗi cache hit. Không cache response thiếu `exp` vô hạn; nếu AS contract yêu cầu `exp` mà thiếu, phải reject/alert.

### 14.3. Cache phải có context

~~~text
cache key = (
  trusted AS issuer,
  authenticated RS introspection caller,
  expected audience,
  trusted tenant or policy context when applicable,
  token validation policy version,
  HMAC_SHA256(fingerprint_key, raw_token)
)
~~~

Không dùng raw token làm Redis key, log field hoặc metric label. Nếu Orders cache T1 active thì Payments không được reuse cached decision đó vì AS caller/audience có thể tạo responses khác nhau.

### 14.4. Revocation SLO là giới hạn security, không chỉ cache TTL

~~~text
10:00:00  AS confirms active T1, RS caches until 10:00:10.
10:00:03  Security admin revokes T1.
10:00:04  AS fresh introspection returns active=false.
10:00:08  RS still has positive cached entry T1.
10:00:10  Entry expires, RS re-introspects -> inactive.
~~~

Nếu policy yêu cầu revoke nhìn thấy trong dưới 2 giây, TTL 10 giây **không đạt** trừ khi có invalidation đủ chắc chắn/fresh validation. Với Payments refund, admin permission change hoặc high-risk exports, có thể không cache hoặc TTL rất ngắn theo risk assessment.

### 14.5. Negative cache và upstream errors

| Kết quả | Cache thế nào? |
| --- | --- |
| Validated `active:true` | Có thể positive cache trong hard TTL |
| Validated `active:false` | Có thể negative cache rất ngắn nếu cần và bounded, tùy threat model |
| AS HTTP 401 `invalid_client` | **Không** cache thành inactive |
| AS 403 caller forbidden | **Không** cache thành inactive |
| AS 429/5xx/timeout/TLS | **Không** cache thành inactive |
| HTTP 200 schema malformed | **Không** cache thành valid hoặc inactive |
| Token đúng nhưng RS policy audience sai | Reject, không positive cache cho context đó |

Một triệu fake tokens khác nhau làm negative cache hit ratio gần zero, có thể gây memory/AS DoS. Rate-limit và AS-side protection là cần thiết; negative cache không thay abuse controls.

### 14.6. “Stale-if-error” không mặc nhiên an toàn

HTTP caches thường có khái niệm stale-while-revalidate/stale-if-error. **Không tự áp cơ chế này cho cached authentication decisions**. Dùng principal đã quá hard TTL sau AS outage làm revoked/expired token có thể tiếp tục hành động. Nếu một tổ chức định nghĩa policy đặc biệt, nó phải có explicit risk approval, hard upper bound và tests; không được âm thầm vượt RFC 7662 `exp`.

## 15. Resilience: timeout, backoff, circuit breaker, bulkhead

Resilience của RS cần giảm lỗi dây chuyền mà vẫn không vượt quyền xác thực.

### 15.1. Retry matrix theo loại lỗi

| Lỗi | Retry cùng request? | Lý do |
| --- | --- | --- |
| AS 200 `active:false` | **Không** | Đây là negative decision, retry không biến thành active |
| AS 200 valid active | Không cần | Đã có decision |
| AS 400 malformed request | **Không** | Cần sửa integration |
| AS 401 invalid RS caller credential | **Không** trừ khi vừa rotate và có recovery policy | Cùng secret sai vẫn sai |
| AS 403 caller forbidden | **Không** | Cần policy/registration fix |
| AS 429 | Có thể sau `Retry-After` trong budget | Respect overload limits |
| AS 500/502/503/504 | Có thể bounded retry nếu transient | Không nhân request storm |
| DNS/network reset | Có thể bounded retry | Không mất budget |
| TLS trust/hostname error | **Không** | Security configuration error |
| HTTP 200 schema error | **Không** tự động | Retry có thể che bug; alert contract |
| AS gateway redirect to unknown origin | **Không** | Không leak RS credentials |

### 15.2. Bounded retries và overall deadline

Một ví dụ policy:
 
~~~text
request deadline: 300ms
AS introspection budget: 150ms
attempt #1: connect <= 30ms, response <= 90ms
if transient failure and budget remains:
    one retry with small jitter
else:
    fail closed
~~~

Không cộng `attempt_1 timeout + retry timeout` vượt remaining API request deadline. Các số không là khuyến nghị cố định; đo AS p95/p99, network RTT và client SLO thật.

### 15.3. Jitter và thundering herd

Nếu 1.000 pods cùng retry AS sau 1 giây, AS vẫn quá tải. Randomized exponential backoff:
 
~~~text
delay = min(maxDelay, baseDelay * 2^attempt)
actualDelay = random(0, delay)
~~~

Chọn retry count/budget theo request type. Không retry authentication 10 lần chỉ vì API client gửi 10 requests song song. Dùng per-AS/per-RS concurrency caps và rate limits.

### 15.4. Single-flight

Một token T1 có hàng trăm concurrent RS requests khi cache hết TTL:
 
~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant K as Cache single-flight
    participant AS as Authorization Server
    A->>K: MISS T1
    K->>AS: Introspect T1
    B->>K: MISS T1
    Note over B,K: Await same in-flight request
    AS-->>K: Verified response
    K-->>A: Principal
    K-->>B: Principal
~~~

Single-flight trong một process **không** đảm bảo across pods. Với distributed cache, cần xét eviction, lock expiry, crash và AS capacity. Kết quả loader error không được đưa vào positive cache.

### 15.5. Circuit breaker không cấp quyền

Circuit breaker có thể ngăn gọi AS liên tục khi đang outage:
 
~~~text
CLOSED: send permitted introspection requests
OPEN: reject new introspection calls quickly
HALF_OPEN: allow bounded synthetic/fresh probes
~~~

Khi OPEN, **không trả active:true cho cache miss**. Nếu có positive cache vẫn hợp lệ, có thể dùng theo freshness policy; còn không thì fail closed và external dependency error. Khi breaker HALF_OPEN, chỉ probe qua caller creds/AS endpoint đáng tin; không thả toàn bộ pending requests cùng lúc.

### 15.6. Bulkhead và graceful degradation

RS có thể hạn chế max concurrent AS calls, queue depth và request rates. “Graceful degradation” trong authentication **không** có nghĩa cấp quyền khi chưa xác minh. Có thể degrade bằng:
 
- Từ chối request mới chưa thể xác minh.
- Tạm dừng write/export/refund nhạy cảm.
- Dùng verified positive cache chưa quá hạn cho các routes được policy phê duyệt.
- Đưa thông báo availability ngắn cho client, không lộ nội bộ.
- Phục hồi có rate limits, tránh retry burst sau AS restart.

## 16. Spring Security: đặt classification tại đúng tầng

### 16.1. Luồng Servlet opaque resource server

~~~text
HTTP Authorization: Bearer <opaque>
  -> BearerTokenAuthenticationFilter
  -> AuthenticationManager
  -> OpaqueTokenAuthenticationProvider
  -> OpaqueTokenIntrospector.introspect(String)
       -> Remote AS introspection
       -> mapped OAuth2AuthenticatedPrincipal
  -> authenticated BearerTokenAuthentication
  -> AuthorizationFilter / @PreAuthorize
  -> business method
~~~

**Đặt AS error detection gần tầng HTTP introspection**: tại đó mới biết AS response status, TLS/network exception, parse errors và authenticated caller. Khi exception đã được framework gộp thành generic authentication failure, việc map HTTP 503 vs 401 có thể mất thông tin.

### 16.2. Spring Boot properties minh họa

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: orders-rs-introspection
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}

# Application-specific policy; NOT automatic Spring Security properties.
app:
  security:
    expected-issuer: https://auth.example.com
    expected-audience: https://api.example.com/orders
    introspection:
      connect-timeout: 200ms
      response-timeout: 800ms
      positive-cache-ttl: 10s
      negative-cache-ttl: 0s
~~~

Hai timeout ở trên là ví dụ tùy chỉnh, **không phải** Spring Security tự bind vào HTTP client introspection. Code phải đọc/bind những properties riêng và cấu hình actual HTTP client, retry/circuit breaker/cache. Secret nên đến từ secret manager/environment, không commit vào repository.

### 16.3. Cấu hình cơ sở với introspector đáng tin

~~~java
@Configuration
class ResourceServerSecurity {
    @Bean
    SecurityFilterChain api(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/api/**")
            .sessionManagement(s -> s.sessionCreationPolicy(
                SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(a -> a
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(o ->
                o.opaqueToken(Customizer.withDefaults()));
        return http.build();
    }
}
~~~

Cần imports, đúng Spring Security version, fallback chain cho routes khác và CSRF/CORS/session policy theo API thật. Filter chain trên chỉ ràng buộc scope, **không tự tạo HTTP 503 cho AS error**, và vẫn cần issuer/audience validation + tenant ACL.

### 16.4. Không bắt mọi Exception rồi ném `BadOpaqueTokenException`

Một anti-pattern:

~~~java
@Override
public OAuth2AuthenticatedPrincipal introspect(String token) {
    try {
        return remoteIntrospector.introspect(token);
    } catch (Exception ex) {
        throw new BadOpaqueTokenException("Invalid token");
    }
}
~~~

Điều này **đánh đồng HTTP 401 của AS caller, timeout và malformed response thành token invalid**, khiến client refresh/login storm. Đồng thời mất signals để alert SRE.

### 16.5. Kết quả domain nội bộ nên có ba trạng thái

Thay vì `boolean isActive(token)`:

~~~java
enum IntrospectionOutcomeType {
    VERIFIED_ACTIVE,
    VERIFIED_INACTIVE,
    VERIFICATION_UNAVAILABLE
}

record VerificationFailure(
    String reasonCode,
    boolean retryable,
    Integer upstreamStatus) {}

// The HTTP adapter and framework translator must preserve the outcome.
~~~

Đây là **mô hình dữ liệu minh họa**, không phải một Spring Security API đã có sẵn. Với `VERIFICATION_UNAVAILABLE`, RS phải deny/authentication failure hoặc dùng verified positive cache trong hạn theo policy; không tạo principal.

### 16.6. Spring API versions và exception translation

Spring Security có các exceptions như `BadOpaqueTokenException` và `OAuth2IntrospectionException` trong introspection flow, nhưng phiên bản/implementation và custom HTTP client có thể khác cách biểu diễn AS 401/429/5xx/timeout.

Một chiến lược triển khai:

1. Tại **HTTP client gọi AS**, phân loại upstream status/transport/schema trước khi mất thông tin.
2. Quyết định `VerifiedActive`, `VerifiedInactive` hoặc `VerificationUnavailable(reason)`.
3. `OpaqueTokenIntrospector` chỉ trả verified principal khi success.
4. Mang exception/outcome type an toàn qua `AuthenticationManager`/custom filter hoặc failure handler.
5. Cấu hình `AuthenticationEntryPoint`/`AuthenticationFailureHandler` tùy phiên bản để map invalid token ra 401, AS unavailable ra 503.
6. **Chạy integration test HTTP thực tế**; đừng mặc định chỉ tạo custom exception thì Spring sẽ tự trả 503.

Không được gọi `setStatus(503)` sau khi request đã vào controller hoặc transaction side effects. Authentication cần fail **trước** business method.

## 17. Thiết kế error adapter có typed outcomes và HTTP mapping

Một backend đáng tin nên **giữ distinction** giữa đã xác minh được token và không xác minh được vì AS lỗi. Mẫu dưới đây là kiến trúc Java-style (pseudocode gần cú pháp Java), không gắn với exception constructors của một phiên bản Spring Security duy nhất.

### 17.1. Hợp đồng IntrospectionGateway

~~~java
sealed interface VerificationResult {
    record Active(VerifiedTokenPrincipal principal)
        implements VerificationResult {}
    record Inactive()
        implements VerificationResult {}
    record Unavailable(
        FailureCode code,
        Integer upstreamStatus,
        boolean retryable)
        implements VerificationResult {}
}

enum FailureCode {
    CALLER_AUTH_FAILED,
    CALLER_FORBIDDEN,
    BAD_INTROSPECTION_REQUEST,
    RATE_LIMITED,
    UPSTREAM_5XX,
    TIMEOUT,
    NETWORK,
    TLS_TRUST,
    MALFORMED_RESPONSE
}

interface IntrospectionGateway {
    VerificationResult verify(
        String rawAccessToken,
        TrustedResourceServerContext context);
}
~~~

`VerifiedTokenPrincipal` và `TrustedResourceServerContext` là types **cần được ứng dụng xây dựng/kiểm chứng**, không phải Spring built-in. Phải phân biệt `Inactive` với `Unavailable` và không dùng `null` cho cả hai.

### 17.2. Mapping upstream status tại HTTP boundary

~~~text
POST trusted AS /introspect with authenticated RS caller
    HTTP 200 with active Boolean false
        => Inactive

    HTTP 200 with active Boolean true,
    expected issuer/audience/exp/schema PASS
        => Active(verified principal)

    HTTP 200 with active true but wrong aud/iss/exp
        => Inactive or token-policy rejection at this RS

    HTTP 200 malformed / missing active
        => Unavailable(MALFORMED_RESPONSE, 200, false)

    HTTP 400
        => Unavailable(BAD_INTROSPECTION_REQUEST, 400, false)

    HTTP 401
        => Unavailable(CALLER_AUTH_FAILED, 401, false)

    HTTP 403
        => Unavailable(CALLER_FORBIDDEN, 403, false)

    HTTP 429
        => Unavailable(RATE_LIMITED, 429, true)

    HTTP 500..599
        => Unavailable(UPSTREAM_5XX, status, true within budget)

    DNS/connect/response timeout
        => Unavailable(TIMEOUT or NETWORK, null, conditional retry)

    TLS certificate/hostname failure
        => Unavailable(TLS_TRUST, null, false)
~~~

**Quan trọng:** HTTP client có thể nhận exceptions không kèm status (EOF, truncated chunk, malformed transfer encoding). Parser không được coi các failures đó là token inactive hoặc active.

### 17.3. Chuyển typed outcomes sang authentication

~~~text
if result is Active:
    return checked OAuth2AuthenticatedPrincipal

if result is Inactive:
    raise/return token-invalid outcome, mapped to 401 by RS

if result is Unavailable:
    no Authentication is created
    propagate safe dependency-failure classification
    map to external 5xx through configured RS error path
~~~

Spring `OpaqueTokenIntrospector` interface trả principal hoặc ném exception; nó không tự trả record theo ví dụ. Một adapter thực tế cần implement exception transport/handler phù hợp API Spring đang chạy. **Không in raw access token trong `Exception.getMessage()`** khi ghi `FailureCode`.

### 17.4. Lỗi của chính RS có thể không phải lỗi AS

Một NullPointerException trong authority mapper, invalid Spring bean wiring hoặc exhausted local thread pool có thể xảy ra trước/sau AS HTTP 200. Hãy phân loại `RS_INTERNAL_ERROR`/local exhaustion riêng; không gắn nhãn “AS is down” khi không có evidence. Nếu kết quả xác thực chưa đủ tin cậy, vẫn fail closed.

### 17.5. API response ổn định bất chấp AS failover

Khách hàng API không cần biết AS hiện đang ở region A hay B. Giữ một external error contract nhất quán và request correlation ID, còn log nội bộ có `upstream_error_class`, region, caller registration và retry budget.

## 18. Kiểm thử riêng ở ba tầng: parser, RS HTTP và AS integration

### 18.1. Unit tests cho classifier

Một bảng test cho parser/gateway:

| Input AS stub | Expected internal result |
| --- | --- |
| `200 {"active":true,...}` đúng schema và RS policy | `Active` |
| `200 {"active":false}` | `Inactive` |
| `200 {"active":"false"}` | `Unavailable(MALFORMED_RESPONSE)` |
| `200 {"active":"true"}` | `Unavailable(MALFORMED_RESPONSE)` |
| `200 {}` | `Unavailable(MALFORMED_RESPONSE)` |
| `200 {"active":null}` | `Unavailable(MALFORMED_RESPONSE)` |
| `200 {"active":true,"aud":42}` | Policy/schema reject, never active |
| `200 {"active":true,"exp":"tomorrow"}` | Policy/schema reject, never active |
| `200 {"active":true,"aud":Payments}` at Orders | Token policy invalid |
| `400 {"error":"invalid_request"}` | `BAD_INTROSPECTION_REQUEST` |
| `401 {"error":"invalid_client"}` | `CALLER_AUTH_FAILED` |
| `403` | `CALLER_FORBIDDEN` |
| `429` | `RATE_LIMITED` |
| `500/502/503/504` | `UPSTREAM_5XX` |
| DNS/connect timeout | `NETWORK/TIMEOUT` |
| TLS certificate error | `TLS_TRUST` |
| HTML 200/JSON parse error | `MALFORMED_RESPONSE` |

Dùng mock HTTP server và AS caller test credential; không cần token thật.

### 18.2. HTTP integration với Spring Security chain

Một test harness:

~~~text
@SpringBootTest + @AutoConfigureMockMvc
  -> actual BearerTokenAuthenticationFilter
  -> configured OpaqueTokenIntrospector
  -> WireMock/MockWebServer AS introspection
  -> AuthenticationFailureHandler/EntryPoint mapping
  -> controller & business side-effect spies
~~~

Tests cần verify:
 
- AS đã nhận authenticated form introspection đúng endpoint.
- Token `active:false` trả 401 cho client.
- AS upstream 401 không bị biến thành `invalid_token` của user nếu contract phân biệt 503.
- AS HTTP 429/5xx/timeout không trả 200.
- Khi RS không xác minh được, controller/service không chạy.
- Không có DB mutation, queue event hoặc payment/refund.
- Không leak RS Basic secret, raw token, introspection response trong body/logs.
- Đúng `WWW-Authenticate` theo external 401/403 contract.
 
### 18.3. HTTP test skeleton

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class IntrospectionErrorSemanticsIT {

    @Autowired MockMvc mvc;

    @Test
    void wrongTokenMustNotReachController() throws Exception {
        // Mock AS configured: synthetic-inactive -> HTTP 200 active=false.
        mvc.perform(get("/api/orders/123")
                .header("Authorization", "Bearer synthetic-inactive"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void callerCredentialFailureMustNotReportInvalidUserToken()
            throws Exception {
        // Mock AS configured to return HTTP 401 for RS caller auth.
        // Custom RS error mapping is required for this expectation.
        mvc.perform(get("/api/orders/123")
                .header("Authorization", "Bearer synthetic-active"))
            .andExpect(status().isServiceUnavailable());
    }

    @Test
    void activeTokenWithoutWriteScopeGetsForbidden()
            throws Exception {
        // Mock AS: active=true, aud=Orders, scope=orders.read, exp=future.
        mvc.perform(post("/api/orders")
                .header("Authorization", "Bearer synthetic-readonly")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"sku\":\"S1\",\"quantity\":1}"))
            .andExpect(status().isForbidden());
    }
}
~~~

Đây là **test skeleton**, không phải lớp Java có thể chạy độc lập: cần imports, mock AS fixtures, actual controller, SecurityFilterChain và custom 503 error translation. Kết quả khác nếu policy endpoint dùng 404/503 khác; phải test theo **contract được chọn và giải thích**.

### 18.4. Nguy cơ của `@WithMockUser`

Nếu test dùng:
 
~~~java
@WithMockUser(roles = "ADMIN")
~~~

thì HTTP test có thể bypass opaque token introspection, Active/Inactive handling và caller credentials. Nó hữu ích để test method authorization riêng, nhưng **không chứng minh AS error semantics**. Với full integration tests, gửi Bearer token qua filter và mock AS trả HTTP thật.

### 18.5. Case AS lỗi khi cache đã warm

~~~text
Given:
  RS previously verified T1 active and cached to t=10s.
  AS becomes unavailable at t=3s.

When:
  T1 request at t=7s (cache valid)
Then:
  May authenticate only if approved cache policy permits.

When:
  T1 request at t=11s (expired entry)
Then:
  Must not use stale principal; dependency error/fail closed.

When:
  T2 (never verified) arrives at t=7s
Then:
  Must not derive T2 permission from T1; fail closed.
~~~

Với Caffeine/Redis, kiểm TTL bằng fake clock/ticker và hard expiry, không chỉ `Thread.sleep`. Nếu policy khác nhau cho GET Orders và POST Refund, test từng risk class riêng.

### 18.6. Revocation race

~~~text
1. RS starts introspection T1, AS replica returns active=true later.
2. Security admin revokes T1; invalidation event delivered.
3. RS invalidates T1 cache.
4. Old active=true response arrives after event.
5. RS must not resurrect cached active=true from old response.
~~~

Nếu dùng event-driven invalidation, cần generation/version fencing hoặc revalidation thiết kế chắc chắn. Một cache tự viết chỉ gọi `cache.invalidate(key)` **chưa tự giải quyết** race này.

## 19. Những thử nghiệm failure injection cần có

### 19.1. Fault ở AS HTTP boundary

Tiêm lỗi (trong staging/sandbox được phê duyệt) bằng mock AS/proxy:
 
~~~text
200 active=false
200 missing active
200 malformed JSON
200 active=true wrong issuer or audience
400 invalid_request
401 invalid_client
403 forbidden caller
429 Retry-After
500, 502, 503, 504
connection reset before response
TLS cert failure
DNS failure
connect timeout
read timeout
slow response > request deadline
HTML login redirect
oversized JSON body
~~~

**Không cố ý gây outage production AS** để test resilience mà chưa có change/incident approval.

### 19.2. Fault ở cache

- Local cache miss; Redis down.
- Shared cache returns wrong-version/wrong-audience entry.
- Entry too old/past `exp`.
- Token fingerprint HMAC key rotated.
- Stampede 1.000 callers cùng token.
- One-time invalidation event bị mất, trễ, lặp hoặc out-of-order.
- AS replica stale sau revoke.

Cache failure không là lý do cho phép `active:true` giả. Khi không có trusted cache result còn hạn, đi AS hoặc fail closed.

### 19.3. Fault ở client/token acquisition

- OAuth authorization code expired/used twice.
- Refresh token rotated nhưng response lost.
- Client registration bị disable.
- Token endpoint HTTP 401 `invalid_client`.
- Consent `access_denied` tại authorization endpoint.
- AS `temporarily_unavailable`.
- Client retry code exchange không có idempotency/reuse safeguards.

Đây là **AS token issuance/grant** errors, cần client-facing OAuth protocol handling; không trộn với RS introspection decisions.

### 19.4. Fault ở business layer

Ngay cả khi đúng lỗi 401/403/503, request **không được**:
 
- Ghi payment charge/refund.
- Tạo order trái quyền.
- Enqueue event hoặc export job.
- Phát signed URL, email, webhook.
- Đọc/trả dữ liệu tenant khác.
 
Đây là acceptance criteria của security, không chỉ là mã HTTP.

## 20. Error semantics trong nhiều Resource Servers, tenants và sender binding

### 20.1. Cùng AS, nhiều RS callers

~~~text
AS issuer: https://auth.example.com

Orders RS:
  introspection caller = orders-rs
  expected audience = Orders

Payments RS:
  introspection caller = payments-rs
  expected audience = Payments
~~~

Nếu Orders credential hết hạn, Payments có thể vẫn hoạt động. Monitor AS caller authentication **theo RS**, không coi toàn bộ issuer down. Một introspection cache của Orders không được “cứu” Payments bằng cách reuse positive metadata của Orders; keys cần phân vùng issuer/caller/audience/policy.

### 20.2. Audience mismatch khác AS error

AS trả `active:true`, `aud=Orders`. Request tới Payments phải bị từ chối token-level policy, **không gọi đó là AS outage**. Nếu AS caller-aware trả `active:false` cho Payments, RS từ chối theo result mà không suy AS đang lỗi.

### 20.3. Tenant/role policy chưa xác minh được

Token active và aud đúng nhưng **membership DB hoặc policy engine unavailable**:

~~~text
Token authentication: verified.
Tenant authorization: unknown because membership source unavailable.
Protected business action: deny/fail closed, perhaps 503 by contract.
~~~

Không lấy default tenant hoặc global role chỉ vì AS token active. Cũng không trả `invalid_token` nếu thực tế token đúng mà tenant membership service đang down.

### 20.4. DPoP sender-constrained tokens

Với DPoP (RFC 9449), AS response có thể chứa:

~~~json
{
  "active": true,
  "cnf": {"jkt": "client-key-thumbprint"}
}
~~~

Để request được chấp nhận, RS còn phải verify DPoP proof signature, `htu`, `htm`, `iat`, `jti`, `ath` và nonce/replay requirements theo profile. Nếu AS timeout nhưng cached token state còn hạn, **không bỏ proof trên từng request**.

### 20.5. mTLS-bound tokens

Với RFC 8705, `cnf.x5t#S256` có thể ràng buộc token với client certificate. AS availability không liên quan chuyện RS phải so certificate binding của request. Cẩn thận gateway TLS termination, headers giả và peer identity propagation.

### 20.6. JWT so với opaque trong AS outage

| Điều kiện | Opaque introspection model | JWT offline verification model |
| --- | --- | --- |
| AS temporarily unavailable | New uncached tokens không xác minh được | RS có thể verify JWT offline nếu keys/trust cache còn hợp lệ |
| Issuer/audience/scope | RS validate verified introspection metadata | RS validate JWT signature/claims rồi policy |
| Revocation | Fresh AS state có thể thể hiện inactive; cache stale window | Offline JWT thường khó biết revoke trước expiry nếu thiếu cơ chế bổ sung |
| Key/cache | Cache positive token decision có hard TTL | JWT signature key/JWKS cache, khác token decision cache |
| Fail-open risk | Dùng stale/unverified principal | Accept unsigned/wrong-key/wrong-aud JWT |

Một JWT access token vẫn có thể được introspect; hai hướng không loại trừ nhau. Đừng chuyển sang offline JWT chỉ vì AS outage mà chưa đánh giá issuer/key management/revocation/SLO, cũng đừng parse opaque token như JWT.

## 21. Observability: phát hiện đúng AS outage thay vì đoán token revoked

Một hệ thống chỉ đo `api_401_total` sẽ không thể phân biệt: token invalid, RS introspection secret sai, AS network timeout hay application policy bug.

### 21.1. Structured audit minh họa

~~~json
{
  "event": "oauth.introspection_failure",
  "service": "orders-api",
  "as_id": "commerce-as",
  "caller_id": "orders-rs-introspection",
  "result": "UNAVAILABLE",
  "failure_code": "AS_CALLER_AUTH_FAILED",
  "upstream_status": 401,
  "request_id": "req-91",
  "policy_version": "orders-token-policy-v7"
}
~~~

Các trường là ví dụ. Logs chỉ nên có **định danh service/caller configuration không nhạy cảm** và reason code, không raw user token, Basic secret, cookie, DPoP proof, introspection response hoặc full PII.

### 21.2. Metrics gợi ý

| Metric | Trả lời câu hỏi |
| --- | --- |
| `introspection_attempts_total{rs,as}` | Mỗi RS gọi AS bao nhiêu lần? |
| `introspection_results_total{rs,result}` | Active/inactive/unknown tách biệt? |
| `introspection_upstream_status_total{rs,status}` | AS 401/403/429/5xx tăng ở RS nào? |
| `introspection_latency_seconds{rs,as}` | AS p50/p95/p99 thế nào? |
| `introspection_timeouts_total{rs,stage}` | Connect vs read timeout? |
| `introspection_tls_errors_total{rs}` | Truststore/cert rotation lỗi? |
| `introspection_schema_errors_total{rs}` | AS version/schema mismatch? |
| `introspection_caller_auth_failures_total{rs}` | RS client secret/cert hết hạn? |
| `introspection_retry_attempts_total{rs,reason}` | Retry storm? |
| `introspection_circuit_open_total{rs}` | Circuit breaker mở lúc nào? |
| `introspection_singleflight_waiters{rs}` | Cache stampede có xảy ra? |
| `introspection_cache_hits_total{rs}` | Cache giúp availability/QPS? |
| `introspection_cache_hard_expiry_rejects_total{rs}` | Stale principal đã bị từ chối? |
| `revocation_visibility_lag_seconds{rs}` | Revoke propagation đạt SLO? |
| `resource_server_dependency_503_total{rs}` | Client bị ảnh hưởng bao nhiêu? |
| `oauth_client_refresh_errors_total{flow,error}` | Client login/refresh storm? |

Đây là metric names **đề xuất**, không phải tất cả có sẵn trong Spring Security. Labels chỉ dùng service/AS category/reason/status; không dùng raw token, subject, email, tenant ID hoặc per-token fingerprint làm label để tránh PII và cardinality explosion.

### 21.3. AS health chỉ là một chỉ báo

Các probes:

~~~text
AS liveness: process up
AS readiness: token DB/policy dependencies accessible
AS caller auth: introspection credentials accepted?
AS token-state consistency: revoked token returns inactive across replicas?
RS authn integration: synthetic valid/invalid tokens handled correctly?
~~~

Không dùng production user tokens trong health checks. Nếu cần probes tích hợp, tạo synthetic registration/tokens với quyền thấp trong môi trường phê duyệt, hạn chế logs/retention.

### 21.4. Phân biệt warning và incident

| Triệu chứng | Diễn giải đầu tiên cần kiểm |
| --- | --- |
| Tất cả AS callers đồng loạt 503 | AS/global network/store issue |
| Chỉ Orders RS nhận upstream 401 | Orders credential/config rotation |
| Chỉ Payments RS nhận `active:false` | Audience/caller policy hoặc token population |
| Cache hit ratio cao nhưng AS 401 liên tục ở misses | Cached state che credential outage |
| 429 tăng cùng AS QPS và RPS | Stampede/retry storm/invalid-token flood |
| Token revoked vẫn được 200 sau vài giây | Cache TTL/invalidation/AS replication |
| Rất nhiều downstream `invalid_token` sau AS deploy | Có thể schema/caller auth bị map sai thành token invalid |
| Tỷ lệ login/refresh tăng nhưng AS caller error vẫn 401 | Client retry storm do wrong RS error mapping |

Không vội kết luận user accounts bị tấn công hoặc tokens revoked hàng loạt khi chưa có bằng chứng phân loại.

### 21.5. Client-facing correlation ID

Một response 503 có thể chứa `requestId` để helpdesk/SRE tra trace an toàn. Không để khách hàng dùng request ID để đọc logs/metadata của user khác. Hạn chế trace attributes và scrub `Authorization`/form `token`.

## 22. Case study: một AS phục vụ Orders, Payments và Reports

### 22.1. Bối cảnh

Hệ thống giả lập:

~~~text
Commerce AS
  issuer: https://auth.example.com
  introspection endpoint: /oauth2/introspect
  token state DB + read replicas

Orders RS
  caller: orders-rs-introspection
  expected audience: Orders
  scope: orders.read/orders.write
  positive cache: max 10s, subject to exp and policy

Payments RS
  caller: payments-rs-introspection
  expected audience: Payments
  scope: payments.read/payments.charge
  sensitive actions: fresh state / no-cache policy

Reports RS
  caller: reports-rs-introspection
  expected audience: Reports
  export job queue and signed files
~~~

`T_orders` là opaque access token dành Orders, còn hạn và được AS cấp cho `user-42`. Tất cả tokens/paths/timestamps bên dưới là dữ liệu giả lập.

### A. T_orders active, request đọc Orders

AS trả:

~~~json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/orders"],
  "scope": "orders.read",
  "sub": "user-42",
  "exp": 1893456000
}
~~~

Orders kiểm issuer/aud/exp/scope; sau đó business ACL kiểm order ID. Có thể trả 200 nếu tất cả điều kiện đạt. **AS khỏe + active không tự cho quyền mọi order**.

### B. AS trả `active:false` cho T_orders

HTTP 200 với `{"active":false}`. Orders không tạo Authentication; 401 `invalid_token` theo contract. Không khẳng định trong error body “token revoked”, vì AS có thể trả inactive vì unknown/expired/wrong caller.

### C. Orders introspection secret bị rotate

RS vẫn dùng secret cũ, AS trả 401 `invalid_client`. T_orders có thể vẫn active. Orders phải fail closed; một custom error mapping có thể trả 503, alert AS caller secret, không bảo user đăng nhập lại.

### D. Payments credential vẫn hợp lệ

Orders caller 401 nhưng Payments caller vẫn introspect bình thường. Không gắn `AS_DOWN_ALL` nếu sự cố chỉ một RS client. Monitor theo caller/region; không dùng Payments secret để introspect Orders nhằm bypass permissions.

### E. AS trả 403 cho Reports caller

Reports registration bị giảm introspection privilege. Đây là lỗi quyền **RS→AS**, không chứng minh user thiếu `reports.export`. Reports không xuất file, alert registration/policy drift; không gán `insufficient_scope` cho user dựa riêng vào upstream 403.

### F. AS có 429 khi nhiều pods khởi động

Một rolling deployment tạo 100 pods cold cache, tất cả introspect tokens cùng thời điểm. AS trả 429. Đội SRE giảm rollout concurrency, dùng single-flight, bounded retries và AS quotas; không cho qua token để giảm tải.

### G. AS connect timeout

Orders token mới chưa cache. RS không thể kiểm; fail closed và trả dependency unavailable theo API contract. Không parse opaque string để tự đoán issuer/tenant.

### H. AS timeout sau khi T_orders từng được cache

Cache entry verified `active:true` còn 4 giây trong hard TTL, đủ issuer/audience/context. Orders GET có thể dùng theo policy, vẫn kiểm business ACL. Sau hard expiry, chính token đó phải bị từ chối nếu AS chưa phục hồi.

### I. T_orders bị revoke ngay lúc AS outage

Cache Orders còn hạn 7 giây khi AS revoke; revocation event chưa tới RS. Token có thể vẫn được chấp nhận trong cửa sổ stale nếu policy cho phép. Đo revocation SLO và dùng no-cache/short TTL hoặc event invalidation cho rủi ro cao.

### J. T_orders gửi sang Payments

AS trả active=true nhưng `aud=Orders`, Payments expected `aud=Payments`. Payments 401 wrong audience, không gọi đó là AS outage. Nếu caller-aware AS trả inactive cho Payments, cũng phải từ chối.

### K. Token Payments đúng audience nhưng thiếu scope charge

AS active=true, `aud=Payments`, `scope=payments.read`. POST charge cần `payments.charge` nên trả 403. Không gửi refresh/login chỉ vì thiếu scope; đây là authorization policy issue.

### L. AS 200 với HTML login form

Reverse proxy chuyển introspection request sang trang đăng nhập. RS nhận HTML 200, phải coi là malformed protocol response; không parse chuỗi “logged in” thành active. Kiểm gateway rules và không tự follow redirect tới external origin.

### M. AS response có `"active":"true"`

Sau AS upgrade, serializer đổi Boolean thành String. Parser strict không cấp principal; alert contract regression. Không sửa bằng `Boolean.parseBoolean` trên untrusted schema mà không có AS–RS migration plan.

### N. AS response `active:true` với `aud` sai

AS default audience đổi thành Payments nhưng Orders vẫn nhận token của client cũ. RS phải từ chối dù AS healthy; sửa resource registration/issuance policy và regression test, không tắt audience validator.

### O. AS 503 nhưng một replica còn khỏe

Failover tới replica B chỉ an toàn nếu issuer, AS credentials, tenant policy và token state consistency đạt yêu cầu. Không load-balance tới untrusted AS có cùng hostname được attacker giả mạo.

### P. AS read replica trả stale `active:true`

Token revoked ở primary nhưng replica chưa đồng bộ. RS có thể cache stale result thêm vài giây. Đây là **consistency bug**, không phải lỗi network; test revocation propagation qua replicas và policy-bound cache.

### Q. Payment refund đang xử lý khi AS fail

Không cho refund hoàn tất trước khi authentication được quyết định. Nếu request chưa verified, không ghi charge/refund hay publish event. Nếu AS failure xảy ra **sau khi** transaction đã commit, HTTP retry cần idempotency key/transaction state; không mù quáng lặp payment.

### R. Báo cáo export 202 nhưng worker nhận sai tenant

Reports API có thể trả 202 rồi queue job; nếu token chưa xác minh do AS outage, không được enqueue export. Nếu đã xác minh, worker vẫn phải kiểm authorized tenant/job scope và signed file access; HTTP status thành công không tự chứng minh downstream isolation.

### S. T1 cache key chỉ theo raw token

Shared Redis dùng key T1 giữa Orders và Payments, làm Payments thấy active principal từ Orders. Sửa key context issuer/RS caller/audience/policy và HMAC token fingerprint; không dùng raw bearer làm key.

### T. DPoP-bound token được cache nhưng proof sai

RS có positive cached `active:true` cho token bound `cnf.jkt`. Request mới không có proof hoặc ký bằng khóa khác phải bị từ chối, dù AS outage và cache hit.

### U. AS 429 và client tự retry hàng loạt

API trả `invalid_token` cho upstream 429, mobile app làm refresh token liên tục. AS token endpoint cũng bị quá tải. Sửa external dependency error mapping, client backoff, budgets và thí nghiệm load/fault injection.

### V. AS client secret lỗi chỉ trong một region

Region A của Orders đã nhận secret S2, region B vẫn S1. Trước khi cache hết TTL, B có nhiều successes; sau đó B upstream 401. Alert/cache-miss synthetic probes phải chạy từng region; không coi global hit ratio là health.

### W. Client Credentials grant ở token endpoint bị 401

Orders workload xin token cho Inventory nhưng AS báo `invalid_client`. Đây là **client issuance credential failure**, không phải introspection error của Inventory RS. Inventory không chấp nhận một token Orders cũ sai audience để cứu workflow.

### X. OAuth refresh response lost

Client gửi refresh, AS rotate grant rồi response bị mất. Client retry refresh cũ có thể bị AS xem reuse, tùy policy. Cần xử lý grant state/retry rules, không gán tất cả thành “AS revoked user’s access token” và không leak refresh token vào logs.

### Y. TLS hostname mismatch khi gọi introspection

RS không được tắt hostname verification vì “production AS đang lỗi certificate”. Một MITM có thể giả `active:true` hoặc đánh cắp token/secret; fail closed, alert/truststore rotation có kiểm soát.

### Z. Kẻ tấn công flood unknown tokens

Nhiều token ngẫu nhiên khiến AS tăng QPS; negative cache không có ích khi không lặp. Dùng rate limit, AS quotas, bounded concurrency, monitoring và WAF/abuse controls; **không bật fail-open** trong lúc bị DoS.

### 22.2. Tổng kết case study

| Triệu chứng | Kết luận đúng |
| --- | --- |
| `active:false` với HTTP 200 | Negative token decision |
| AS 401/403 cho caller | RS↔AS credential/policy issue |
| AS 429 | Rate limiting; retry có giới hạn |
| AS 5xx/timeout/TLS | Unknown token state; fail closed |
| AS 200 malformed | Schema/protocol failure |
| Active token sai aud/issuer/time | Token không hợp lệ tại RS |
| Active token thiếu scope | Authorization deny |
| Active token đúng nhưng tenant ACL sai | Business deny |
| Positive cache còn hard TTL | Có thể dùng theo risk policy |
| Positive cache quá hard TTL | Không tiếp tục dùng khi outage |
| Payment/write transaction bị lỗi | Cần authn-before-side-effect và idempotency |
| Refresh/token issuance error | Theo grant/client semantics, không phải introspection |

## 23. Ma trận kiểm thử lỗi Authorization Server

Ma trận được chia thành các nhóm để mọi kiểm thử có thể assert cả **kết quả HTTP**, **internal failure classification** và **không có side effects được bảo vệ**. Tất cả token IDs trong ví dụ phải là synthetic; không dùng credentials thật.

| ID | Nhóm | Input / fault injection | Kỳ vọng |
| --- | --- | --- | --- |
| E01 | Positive | AS 200 `active:true`, aud/iss/exp/scope đúng | Authn + authorization theo policy |
| E02 | Negative | AS 200 `active:false` | 401 invalid_token, no principal |
| E03 | Negative | AS 200 `active:false` cho unknown token | Không phân biệt unknown với revoked công khai |
| E04 | Negative | AS 200 `active:false` cho revoked token | No principal/business action |
| E05 | Schema | AS 200 `{"active":"true"}` | Reject malformed Boolean |
| E06 | Schema | AS 200 `{"active":"false"}` | Không coi như token inactive hợp lệ |
| E07 | Schema | AS 200 `{"active":null}` | No principal, protocol error |
| E08 | Schema | AS 200 `{}` | No principal, protocol error |
| E09 | Schema | AS 200 invalid JSON | Parser fail closed |
| E10 | Schema | AS 200 HTML login | No Authentication, no redirect credential leak |
| E11 | Schema | AS 200 missing required aud | Reject under explicit-aud contract |
| E12 | Schema | AS 200 aud Number/Object | Reject wrong schema |
| E13 | Schema | AS 200 exp string `"tomorrow"` | Reject wrong time type |
| E14 | Schema | AS 200 scope wrong type | No unintended authorities |
| E15 | Schema | AS 200 duplicate active keys | Strict/contract behavior; never allow by ambiguity |
| E16 | Schema | AS 200 huge JSON body | Size/depth bound, fail closed |
| E17 | Token policy | `active:true` but aud Payments at Orders | Token-level reject |
| E18 | Token policy | `active:true` but issuer untrusted | Token-level reject |
| E19 | Token policy | `active:true` with exp=now | Expired reject |
| E20 | Token policy | `active:true` with exp before now | Expired reject |
| E21 | Token policy | `active:true` with nbf future | Not-yet-active reject |
| E22 | Token policy | `active:true` with missing required exp | Fail closed |
| E23 | Token policy | `active:true` with aud wildcard not approved | Reject |
| E24 | Token policy | aud substring collision | Exact audience equality |
| E25 | Scope | Active Orders token lacks orders.read | 403 insufficient_scope |
| E26 | Scope | Active read token used for POST write | 403, no mutation |
| E27 | ACL | Active/write token targets other tenant | 403/404, no data |
| E28 | ACL | Active/write token targets other user's object | Deny business ACL |
| E29 | Caller auth | AS 401 invalid RS Basic secret | AS_CALLER_AUTH_FAILED, not invalid user token |
| E30 | Caller auth | AS 401 after secret rotation | Alert correct RS pod/region |
| E31 | Caller auth | Wrong RS introspection client ID | Fail closed, no silent fallback |
| E32 | Caller auth | AS rejects mTLS client certificate | Fail closed, no bypass TLS |
| E33 | Caller auth | AS 401 stale client secret and valid user token | No refresh/login storm |
| E34 | Caller auth | One RS 401, other RS succeeds | Metrics separate caller identities |
| E35 | Caller policy | AS 403 caller forbidden | Caller policy issue, fail closed |
| E36 | Caller policy | AS caller-aware `active:false` for other audience | Negative decision, privacy preserved |
| E37 | AS request | AS 400 missing form token | Integration error, no retry storm |
| E38 | AS request | AS 400 bad content type | Fix integration, no token decision |
| E39 | AS request | AS 404 wrong introspection path | Fail closed + configuration alert |
| E40 | AS request | AS redirect to external login origin | No credential forwarding |
| E41 | Rate | AS 429 without Retry-After | Bounded backoff; unknown token state |
| E42 | Rate | AS 429 with valid Retry-After | Respect within request budget |
| E43 | Rate | AS 429 with invalid/huge Retry-After | Cap/ignore safely |
| E44 | Rate | AS 429 persistent after retries | Stop; fail closed |
| E45 | Rate | 1,000 concurrent same-token misses | Single-flight/bounded AS calls |
| E46 | Rate | 1M unique fake tokens | Cache memory/rate bounded |
| E47 | AS 5xx | AS 500 | No principal from unknown state |
| E48 | AS 5xx | AS 502 gateway | Fail closed, categorized |
| E49 | AS 5xx | AS 503 token DB down | Fail closed, alert dependency |
| E50 | AS 5xx | AS 504 gateway timeout | Fail closed, bounded retry |
| E51 | Transport | DNS failure | No principal, safe dependency error |
| E52 | Transport | Connect timeout | No principal, bounded retries |
| E53 | Transport | Read timeout | No principal, bounded retries |
| E54 | Transport | Connection reset mid-response | No partial-body allow |
| E55 | Transport | Truncated HTTP response | No partial-body allow |
| E56 | TLS | Certificate expired | TLS_TRUST, no trust-all workaround |
| E57 | TLS | Hostname mismatch | TLS_TRUST, no unsafe redirect |
| E58 | TLS | Untrusted CA | TLS_TRUST, fail closed |
| E59 | Deadline | AS response after API deadline | Cancel/deny; no late side effect |
| E60 | Deadline | Two retries exceed authn budget | Budget guard stops retries |
| E61 | Retry | AS 401 repeated with same credentials | No futile retry storm |
| E62 | Retry | AS 500 once then 200 active | Accept only freshly verified result |
| E63 | Retry | AS 500 once then 200 inactive | Deny token, not default active |
| E64 | Retry | AS 429 then persistent outage | Fail closed after bounded attempts |
| E65 | Circuit | Breaker OPEN on cache MISS | Fail closed |
| E66 | Circuit | Breaker HALF_OPEN | Limited probes, no allow-all |
| E67 | Cache | Verified positive T1 HIT within hard TTL | Allowed only per cache policy |
| E68 | Cache | New T2 during AS outage | No principal |
| E69 | Cache | Positive T1 past hard TTL | Cannot reuse stale |
| E70 | Cache | Cache TTL would exceed token exp | Clip TTL to exp-margin |
| E71 | Cache | Cache HIT with wrong RS audience | Reject/correct partition |
| E72 | Cache | Cache HIT with wrong issuer | Reject/correct partition |
| E73 | Cache | Shared Redis returns malicious principal | Validate integrity/context |
| E74 | Cache | Redis unavailable | Safe AS fallback or fail closed |
| E75 | Cache | AS 401 gets negative-cached | **Test must fail** |
| E76 | Cache | AS 503 gets positive-cached | **Test must fail** |
| E77 | Revocation | AS token revoked, cache valid | Measured stale window within SLO |
| E78 | Revocation | Invalidation races old active response | No stale resurrection |
| E79 | Revocation | AS replica lag across regions | Detect propagation risk |
| E80 | DPoP | Cache HIT but request missing proof | Deny sender-bound token |
| E81 | mTLS | Cache HIT but client cert differs | Deny sender-bound token |
| E82 | Multi-RS | Orders AS caller 401, Payments caller OK | Separate health/metrics |
| E83 | Tenant | Membership service down, token active | No tenant authorization fail-open |
| E84 | Response | Active false -> client 401 | Proper Bearer challenge |
| E85 | Response | Missing scope -> client 403 | Proper insufficient_scope |
| E86 | Response | AS credential failed -> client dependency error | No false invalid_token |
| E87 | Response | AS outage -> 503 contract | No user/token metadata leak |
| E88 | Side effect | Denied charge after AS outage | No DB/payment operation |
| E89 | Side effect | Denied export after AS outage | No queue/file emission |
| E90 | Log/privacy | AS failure exception includes raw token | Redaction test fails until fixed |
| E91 | Log/privacy | AS HTTP Basic secret captured in trace | Redaction test fails |
| E92 | OAuth token flow | Token endpoint invalid_grant | Client handles grant, not RS token state |
| E93 | OAuth token flow | Authorization endpoint access_denied | Valid redirect/state handling |
| E94 | OAuth token flow | Refresh rotation response lost | No unsafe blind replay assumption |
| E95 | Load | Rolling deploy cold caches | AS QPS stays within budget |
| E96 | Load | Client refresh storm after upstream 401 | Detected/avoided by mapping |
| E97 | Positive control | AS healthy, valid T1 | Authorized read succeeds |
| E98 | Positive control | AS healthy, valid T2 for Payments | Authorized payment path subject to ACL |

### 23.1. Positive controls chống “PASS giả”

Nếu tất cả requests trả 503 vì mock AS chưa chạy, negative tests dễ “pass” khi chỉ assert `status.is4xxClientError()`. Mỗi nhóm cần:

~~~text
valid token + AS healthy -> expected allowed action passes
invalid token + AS healthy -> 401
valid token + AS unavailable -> safe dependency error / approved cache
valid token + missing scope -> 403
~~~

Nhờ đó suite chứng minh **đúng phân loại**, không chỉ “request không thành công”.

### 23.2. Cần kiểm business side effects

Đối với Payments/Orders/Reports, mọi fault-injection case bị deny phải xác minh:
 
~~~text
no payment charged/refunded
no order or invoice mutated
no queue event or export job enqueued
no attachment/signed URL issued
no tenant data leaked
no raw access/refresh token in logs
~~~

Một API trả đúng HTTP 503 nhưng **refund đã commit và event đã phát** vẫn là lỗi nghiêm trọng. Với thao tác không idempotent, test cả client retries và idempotency key.

### 23.3. Tách test tiers

- **Unit:** Schema/classifier, TTL formula, retry decision, error code mapping.
- **Spring HTTP integration:** BearerTokenAuthenticationFilter/AuthenticationManager/Error handlers hoạt động thật.
- **AS integration:** Actual introspection client credentials/TLS/HTTP status và caller authorization.
- **Database/side-effect integration:** Không có protected action khi authn unknown/negative.
- **Load/chaos:** AS 429/5xx/latency, cold cache, network partition, AS failover.
- **Security regression:** wrong issuer/audience, credential leak, stale revoke, key/secret rotation.

Không cần cố gây lỗi AS production để chạy bộ thử nghiệm; ưu tiên mock server/staging AS có registrations và tokens tổng hợp.

## 24. Incident runbook: khi Authorization Server gặp lỗi

### 24.1. Trình tự triage

~~~text
1. Identify client symptoms:
   401 invalid_token? 403 insufficient_scope? 503/504 unavailable?
2. Classify source:
   RS request validation, AS introspection, AS token endpoint, network?
3. Compare AS HTTP status and actual protocol body:
   200 active=false vs 401 invalid_client vs 429/5xx/schema error.
4. Scope impact:
   one RS caller, one region, one API, or all AS replicas?
5. Check TLS/DNS/connectivity and AS caller auth registration/rotation.
6. Check AS token store, read replica lag and revocation propagation.
7. Check rate limiting, retry storm, cache hit/miss, circuit breaker.
8. Ensure fail-closed: no unverified principal, no sensitive mutations.
9. Apply approved recovery:
   rotate RS secret/cert, repair AS endpoint, restore capacity,
   slow rollout, adjust bounded retries, invalidate unsafe cache.
10. Validate using synthetic valid and inactive tokens across each RS.
11. Restore service gradually and monitor p95/p99 and error classes.
12. Document impact, security SLO deviations and postmortem follow-up.
~~~

### 24.2. Chọn hành động theo triệu chứng

| Symptom | Ưu tiên điều tra | Không nên làm |
| --- | --- | --- |
| AS 401 `invalid_client` chỉ ở Orders | Orders secret mount/registration/rotation | Bắt user đăng nhập lại liên tục |
| AS 403 caller forbidden | AS caller permission & audience policy | Dùng Payments caller credential ở Orders |
| AS 429 spike | AS QPS, cache stampede, retry storm | Tăng retry count vô hạn |
| AS 503 mọi regions | AS token store/replicas/capacity | Bật fail-open |
| TLS hostname mismatch | AS cert/truststore/proxy | Disable TLS validation |
| 200 malformed active String | AS serializer/schema version | Coerce JSON lỏng và cho qua |
| Revoked token vẫn accepted | Cache TTL, invalidation, AS replicas | Chỉ xem AS revoke endpoint trả 200 |
| All RS return 401 suddenly | Kiểm AS contract/RS error mapper | Kết luận tất cả user tokens bị revoked |

### 24.3. Phân biệt workaround an toàn và không an toàn

Có thể cân nhắc theo change/incident approval:
 
- Restore AS token store/caller auth credentials đúng trust contract.
- Giảm cold-start pods, dùng single-flight/rate limiting.
- Tăng AS capacity/HA trong giới hạn hạ tầng được duyệt.
- Giảm TTL hoặc tắt cache nếu phát hiện stale/permission leak.
- Cho một số **read-only low-risk** requests dùng verified positive cache chưa hết hard TTL nếu policy đã cho phép từ trước.
- Temporarily disable high-risk payments/export routes theo fail-closed.

**Không an toàn**:
 
- Cho phép mọi opaque token khi AS timeout.
- Cho phép access token đã expired vì AS unavailable.
- Tắt TLS hostname verification để “sửa” AS certificate.
- Dùng raw token prefix hoặc request header làm issuer/audience/tenant.
- Dùng exception message tự parse để suy `active:true`.
- Tạm cấp `ROLE_ADMIN` toàn hệ thống để bỏ qua authorization.
- Log tokens hoặc RS secrets để debug nhanh.

### 24.4. Recovery verification theo mọi RS caller

~~~text
Orders RS:
  synthetic active Orders token -> accepted if policy permits
  synthetic inactive token      -> denied
  Payments token                -> denied wrong audience
  Orders caller auth            -> AS 200 introspection, not upstream 401

Payments RS:
  synthetic active Payments token -> accepted if policy permits
  synthetic inactive token        -> denied
  Orders token                    -> denied wrong audience
  Payments caller auth            -> AS 200 introspection
~~~

Phải đo theo pods/regions sau rollout credential rotation. Một region có cached positives vẫn có thể che lỗi secret đến khi entries hết TTL.

### 24.5. Client incident communication

Đối với dependency outage, thông báo “dịch vụ xác thực tạm thời không khả dụng” giúp người dùng phân biệt với tài khoản bị khóa. Không công khai details như AS domain nội bộ, credential rotation status, token subject/tenant hoặc token validity khi không cần.

Đối với API clients, document retry semantics:
 
- Token invalid → client có thể xử lý theo OAuth refresh/re-authentication flow.
- Insufficient scope → cần grant/permission, không retry cùng token liên tục.
- Dependency unavailable → bounded exponential backoff, tôn trọng Retry-After khi có.
- Mutating requests → cần idempotency key hoặc trạng thái giao dịch authoritative để tránh duplicate effects.

### 24.6. Postmortem questions

Một postmortem tốt trả lời:

1. Lỗi thực sự đến từ AS process, AS token DB, RS client credential, gateway hay RS error mapper?
2. Có bao nhiêu requests bị chuyển sai từ AS 401 sang invalid-token 401?
3. Có user refresh/login storm hoặc token family reuse do ứng dụng retry không?
4. Có bất kỳ unverified/expired/revoked token được accepted do fail-open không?
5. Cache hard TTL và invalidation có đạt revocation SLO không?
6. Credential rotation và health probes đã bao phủ mọi pods/regions chưa?
7. Test nào cần thêm để tránh lặp lại?
8. Có exposure Bearer token/RS secret trong logs/traces/CI artifacts không?

## 25. Checklist production: xử lý đúng AS lỗi với opaque token

### 25.1. Giao thức và contract

1. **Introspection RFC 7662:** RS gửi token qua HTTPS tới trusted AS endpoint đúng?
2. **Caller authentication:** RS dùng registration/credential riêng, least privilege và rotate được?
3. **No confusion:** User Bearer token khác RS introspection Basic/mTLS credential?
4. **Boolean:** `active` chỉ chấp nhận JSON Boolean theo contract?
5. **Inactive:** HTTP 200 `active:false` là negative token result, không phải AS outage?
6. **Malformed:** HTTP 200 thiếu `active` không tạo principal?
7. **Non-200:** AS 401/403/429/5xx không bị parse thành token active?
8. **Issuer:** RS kiểm trusted issuer, không tin giá trị do user khai?
9. **Audience:** RS kiểm expected resource audience exact match?
10. **Expiration:** `exp/nbf` được parse đúng seconds/Instant và clock margin?
11. **Scope:** Token active chưa tự có authority mọi routes?
12. **Tenant/ACL:** Token đúng audience chưa tự có quyền object/tenant?
13. **Sender binding:** DPoP/mTLS proof vẫn kiểm mỗi request?
14. **Schema version:** AS/RS có contract và regression tests khi converter đổi?
15. **AS endpoints:** Token/authorize/revoke/introspect errors không bị trộn?

### 25.2. Lỗi AS upstream

16. **Caller 401:** Có code `AS_CALLER_AUTH_FAILED` hoặc tương đương?
17. **Caller 403:** Có phân biệt AS caller privilege với client thiếu scope?
18. **Bad request 400:** Không retry vô hạn yêu cầu introspection sai schema/form?
19. **Wrong path 404:** Có alert misconfiguration?
20. **Rate limit 429:** Respect retry budget và AS quotas?
21. **AS 500:** No principal created without verified decision?
22. **AS 502/503/504:** No fail-open; report dependency outage?
23. **DNS timeout:** Classification không bị coi revoked?
24. **Connect/read timeout:** Có deadline phân biệt stage và bounded retry?
25. **TLS:** Truststore, hostname verification, mTLS cert chain được enforce?
26. **Redirect:** HTTP client không follow tới untrusted origin với credentials?
27. **Unknown status/schema:** Fail closed và observability?
28. **Partial response:** Truncated JSON không được parse permissively?
29. **Response limits:** Có size/depth/content-type limits phù hợp?
30. **Privacy:** Không phân biệt invalid/revoked/unknown ngoài AS contract?

### 25.3. External HTTP semantics

31. **401:** Dùng cho token invalid/missing theo Bearer challenge?
32. **403:** Dùng khi authenticated token thiếu scope/action/ACL?
33. **AS 401 vs user 401:** Không copy mù status AS lên client?
34. **503:** Có contract riêng cho không thể xác minh token do AS unavailable?
35. **Framework:** Custom exception/handler path thực sự trả intended status?
36. **WWW-Authenticate:** Không trả `invalid_token` khi chỉ là AS outage?
37. **Error body:** Không chứa raw token, AS secret, full claims, internal URLs?
38. **Retry-After:** Chỉ phát khi có cơ sở và theo rate/dependency policy?
39. **Idempotency:** Mutating requests an toàn khi client retry sau 503?
40. **No side effects:** Authn unknown/negative không chạy controller/mutation?

### 25.4. Cache và revocation

41. **Positive only:** Principal cache chỉ lưu kết quả đã xác minh?
42. **Context:** Key có trusted issuer/RS caller/audience/policy?
43. **Fingerprint:** Cache key dùng HMAC token, không raw Bearer?
44. **Hard TTL:** Không vượt `exp` theo RFC 7662?
45. **No sliding:** Cache HIT không gia hạn quyền mãi?
46. **AS outage:** Cache miss không biến thành allow?
47. **Expired cache:** Không dùng stale positive trong outage?
48. **Negative cache:** AS 401/403/429/5xx không bị cache thành inactive?
49. **Revocation SLO:** Có đo propagation qua AS replicas/RS pods?
50. **Invalidation race:** Có chống old active response ghi đè revoke event?
51. **High risk:** Admin/refund/export có freshness/no-cache policy tương ứng?
52. **Cache privacy:** Redis/heap dumps/backup có access/retention controls?
53. **Cache outage:** Redis failure không gây fail-open?
54. **Policy generation:** Change scope/role mapping invalidate cached decisions?

### 25.5. Resilience và vận hành

55. **Timeout budget:** AS introspection không vượt API request deadline?
56. **Retry matrix:** 400/401/403/TLS không retry vô nghĩa?
57. **Retry jitter:** 429/5xx retry có giới hạn, không tạo storm?
58. **Single-flight:** Concurrent same-token misses không nhân AS calls vô hạn?
59. **Bulkhead:** Có cap concurrent AS calls/queue depth?
60. **Circuit breaker:** OPEN không tạo principal cho cache miss?
61. **AS HA:** Failover chỉ tới approved issuer/registration/trust endpoints?
62. **Caller monitoring:** 401/403 theo từng RS/region được alert?
63. **Cache metrics:** Hits/misses và hard expiry rejects có quan sát?
64. **AS metrics:** Latency p95/p99, upstream status, timeouts, schema failures?
65. **Recovery probes:** Synthetic valid + inactive tokens theo từng RS?
66. **Secret rotation:** Dual-phase rollout không phá một region?
67. **Incident runbook:** Có phân loại lỗi, containment, rollback và credential rotation?
68. **Client guidance:** Invalid token/insufficient scope/unavailable có retry guidance riêng?

### 25.6. Tests và release gates

69. **Parser tests:** Boolean/exp/aud/schema malformed bị reject?
70. **Integration:** Mock AS HTTP trả 200 active:false và client 401 đúng?
71. **Integration:** Upstream AS 401 không bị báo invalid-token cho user?
72. **Integration:** AS 429/5xx/timeout trả dependency error theo contract?
73. **Integration:** Token đúng nhưng thiếu scope trả 403?
74. **Integration:** AuthorizationFilter/method security vẫn chạy khi active=true?
75. **Security:** Wrong issuer/audience/tenant/DPoP cert binding không được bypass?
76. **Side effects:** Failed authn không có payment/order/queue mutation?
77. **Load:** Cold cache + concurrent misses không làm AS collapse?
78. **Chaos:** Region failover, AS replication lag, network partition được test?
79. **Revocation:** Cache stale window đo và không vượt security SLO?
80. **Privacy:** Error body/logs/traces không tiết lộ raw tokens và secrets?
81. **Positive controls:** Healthy AS + valid token thực sự thành công để tránh tests PASS giả?
82. **Change control:** AS client credentials/schema/Spring upgrade có regression suite?
83. **Code review:** Không có catch-all `return true`/convert every exception to `BadOpaqueTokenException`?
84. **Ownership:** Có AS/RS/SRE owners và cách liên lạc khi outage?
85. **Evidence:** Release report lưu loại faults đã mô phỏng, HTTP results và no-side-effects assertions?

### 25.7. Mức độ hoàn thiện gợi ý

| Cấp độ | Bằng chứng |
| --- | --- |
| Chưa đủ | Chỉ kiểm HTTP 200/401, hoặc catch Exception → invalid_token |
| Cơ bản | Phân biệt `active:false` với upstream AS failures |
| Tốt | Có authn/policy validation, typed error classes, mapping 401/403/503 |
| Mạnh | Có bounded retries/circuit breaker/cache hard TTL/revocation tests |
| Sẵn sàng vận hành | Có per-RS caller metrics, rotation runbook, failure injection và no-side-effects gates |

Các mức này là cách tổ chức bài học, không phải security certification framework.

## 26. Kết luận: lỗi của AS không được biến thành quyền xác thực giả

**Authorization Server có thể lỗi ở nhiều biên khác nhau**: caller credential, introspection schema, DNS/TLS, rate limit, token database, AS replicas, token endpoint hoặc refresh-token grant. Các lỗi đó không mang cùng ý nghĩa với `{"active":false}`, và càng không thể được xem là `active:true`.

Điểm cốt lõi cần nhớ:

1. **Tách ba trạng thái:** verified active, verified inactive và verification unavailable. Không ép mọi kết quả vào boolean rồi làm mất nguyên nhân.
2. **RFC 7662:** HTTP 200 + `active:Boolean` mới là token introspection result hợp lệ; `active:false` không xác nhận token active, nhưng không tiết lộ chính xác unknown/revoked/expired.
3. **Upstream 401 của AS là vấn đề RS caller:** không tự bảo người dùng refresh/re-login; cần kiểm client secret/cert, registration, rotation.
4. **Phân biệt error tiers:** token invalid thường HTTP 401 cho client; authenticated token thiếu scope thường 403; AS unavailable có thể được phản ánh bằng 503 theo API contract, với custom framework handling.
5. **Fail closed:** khi không có verified decision còn hạn, không cấp Authentication và không chạy business mutation.
6. **Positive cache chỉ trong hard TTL:** RFC 7662 không cho cache quá `exp` nếu có `exp`; revocation freshness/SLO có thể đòi TTL ngắn hoặc no-cache.
7. **Resilience không phải fail-open:** timeout, bounded retries, single-flight, rate limits và circuit breakers hạn chế cascading failure, nhưng không tự cấp quyền.
8. **Bảo vệ trust boundary:** issuer/audience/scope/time/tenant ACL và DPoP/mTLS sender binding vẫn được kiểm; multi-RS cache không dùng chung quyết định sai context.
9. **Giao tiếp lỗi đúng đối tượng:** AS operator cần biết caller 401/AS 503; OAuth client cần biết token invalid/scope thiếu/dependency tạm lỗi, mà không được xem nội bộ.
10. **Kiểm thử end to end:** mock AS returns, Spring Security filter chain, gateway, cache, revocation, business side effects và observability cần được chứng minh, không chỉ thông báo “HTTP 401”.

Tóm tắt logic:

~~~text
Bearer opaque token arrives at Resource Server
  -> existing verified positive cache hit within hard TTL?
       YES: check trusted issuer/audience/context + request proof
       NO: authenticated introspection with Authorization Server
            -> HTTP 200 active=true + valid required metadata:
                 verified principal, optional bounded cache
            -> HTTP 200 active=false:
                 reject invalid/inactive token (401)
            -> AS 401/403/429/5xx or timeout/TLS/schema failure:
                 token status UNKNOWN, no principal (dependency error)
  -> verified principal only:
       scope check (otherwise 403)
       tenant/object/business ACL (otherwise deny)
       perform authorized action
  -> sanitized audit, bounded retries and no credential leakage
~~~

**Câu hỏi cuối cùng trước mỗi quyết định cấp quyền không phải “AS có đang trả HTTP 200 hay không?”, mà là “RS đã có bằng chứng xác minh token đáng tin, còn hạn và đúng phạm vi hay chưa?”**. Nếu câu trả lời là không, hệ thống cần từ chối thao tác được bảo vệ và làm rõ **nguyên nhân lỗi**, thay vì chọn ngẫu nhiên giữa “token revoked” và “cho qua”.

## Tiêu chuẩn và tài liệu tham khảo

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, metadata, caller authentication/authorization, privacy và caching trade-offs.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Authorization Bearer header, 401 `invalid_token` và 403 `insufficient_scope` semantics.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Authorization/token endpoint error responses, `invalid_client`, `invalid_grant`, `temporarily_unavailable`.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation và propagation considerations.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience restriction và `invalid_target` error.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): token exchange grant, audience, resource và actor semantics.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS RS/client credentials và certificate-bound tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): request proof/key binding/replay protection.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): current OAuth security recommendations, token theft defenses and resource restriction.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): safe API error body contracts, `application/problem+json`.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP 401/403/429/503, retry considerations and status semantics.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): opaque introspection, configuration and custom introspector.
- [Spring Security — OpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): token introspection interface.
- [Spring Security — BearerTokenAuthenticationFilter API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/authentication/BearerTokenAuthenticationFilter.html): filter and failure handling extension points.
- [Spring Security — Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html): AuthenticationManager, filters, success/failure paths.
- [Spring Security — Testing](https://docs.spring.io/spring-security/reference/servlet/test/index.html): HTTP filter/method security integration tests.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): credentials, environment-specific properties and configuration boundaries.
- [OWASP API Security Top 10 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): token authentication không thay business object authorization.

