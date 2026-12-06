# Response error nhất quán cho OAuth 2.0 opaque token trong Spring Security

> **Chương:** Error semantics  
> **Bài học:** Response error nhất quán  
> **Bối cảnh:** OAuth 2.0 opaque access token, RFC 7662 Token Introspection, Spring Security Resource Server, Authorization Server, API Gateway và HTTP clients.  
> **Mục tiêu:** Thiết kế hợp đồng lỗi nhất quán trên **HTTP status, `WWW-Authenticate`, Bearer error code, JSON body, retry và telemetry**; phân biệt token invalid với upstream introspection failure; chống lộ thông tin và bảo đảm fail closed.

## 1. Response error nhất quán là gì?

**Nhất quán** không phải trả cùng status cho mọi thất bại. Nó là cam kết: **cùng loại lỗi có cùng ý nghĩa và hướng xử lý** trên mọi endpoint, API version, gateway và Resource Server.

Ví dụ:

```text
Client sends Bearer T
Resource Server introspects T against Authorization Server (AS)
AS returns active=true, active=false, or an upstream failure
RS applies audience, scope, tenant and owner/ACL
RS returns protected data or a meaningful error
```

Nếu một revoked token khiến Orders trả `401`, Billing trả `403`, Profile trả `500` còn gateway trả `200 {"success":false}`, clients không thể quyết định có nên refresh, login, xin scope mới hay retry.

Hợp đồng lỗi phải nhất quán ở:

- HTTP status.
- `WWW-Authenticate` và Bearer `error` theo RFC 6750.
- Response body machine-readable, tối thiểu và có version.
- Client recovery action.
- Internal error category và trace ID.
- Chính sách che giấu thông tin về token, user, tenant, tài nguyên.
- Security invariant: **không cấp principal có quyền khi không có xác minh hợp lệ**.

## 2. Phân biệt ba tầng HTTP và authorization

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth client
    participant RS as Resource Server
    participant AS as Authorization Server
    participant P as Domain policy

    C->>RS: GET /orders with Bearer T
    RS->>AS: POST /introspect (RS caller credential, T)
    AS-->>RS: HTTP 200 active true/false, or HTTP error
    alt Token authenticated and active
        RS->>P: Scope, audience, tenant, owner check
        P-->>RS: ALLOW or DENY
        RS-->>C: Business data or 403/404
    else Token unusable
        RS-->>C: 401 Bearer invalid_token
    else AS unavailable
        RS-->>C: Fail closed; service error contract
    end
```

Ba thứ khác nhau:

1. **AS → RS introspection response**: HTTP 200 `active:false`, 401 caller credential, timeout, 429, 5xx.
2. **RS → OAuth client resource response**: 400, 401, 403, 404, 429, 5xx.
3. **Domain authorization**: token active nhưng không có scope hoặc không được đọc order/tenant.

**Không chuyển status upstream sang public client bằng cách sao chép mù quáng.** HTTP 401 từ AS có thể là secret của RS sai, không phải user token invalid.

## 3. RFC 6750 là chuẩn cho HTTP Bearer errors

[RFC 6750 `3](https://www.rfc-editor.org/rfc/rfc6750.html#section-3) định nghĩa `WWW-Authenticate` cho protected resources. [`3.1](https://www.rfc-editor.org/rfc/rfc6750.html#section-3.1) định nghĩa ba error codes:

| Bearer error | Ý nghĩa | HTTP status RFC khuyến nghị |
| --- | --- | --- |
| `invalid_request` | Bearer request malformed, dùng nhiều token methods hoặc tham số sai | `400 Bad Request` |
| `invalid_token` | Access token expired, revoked, malformed hoặc không hợp lệ | `401 Unauthorized` |
| `insufficient_scope` | Token hợp lệ nhưng thiếu privilege cho resource/action | `403 Forbidden` |

Status mapping ở bảng là **SHOULD**, không phải MUST cho mọi triển khai. RFC còn cho phép một số status khác tùy tình huống.

Khi một protected request **không có credentials**, RFC 6750 yêu cầu challenge `WWW-Authenticate` và khuyến nghị **không** cung cấp error code/chi tiết lỗi:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
```

Header này là protocol element, không phải tùy chọn trang trí chỉ để frontend đọc.

## 4. Ý nghĩa của `WWW-Authenticate`

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
```

Các tham số:

- `realm`: protection space; optional, không lặp.
- `error`: Bearer error code.
- `error_description`: mô tả bổ sung; optional, phải redacted.
- `error_uri`: tham chiếu tài liệu lỗi; optional, URI hợp lệ.
- `scope`: danh sách scope cần thiết dạng space-delimited khi phù hợp; optional và có nguy cơ tiết lộ permission model nếu dùng thiếu kiểm soát.

Không đưa `raw token`, email, AS credential, issuer secret, stack trace hay full introspection response vào header.

**Client OAuth có thể đọc Bearer challenge mà không đọc JSON body.** Vì vậy một Problem Details body không được dùng để thay hoàn toàn `WWW-Authenticate`.

## 5. Không có Bearer token khác revoked token

**Không có token:**

```http
GET /api/orders/A-101 HTTP/1.1
Host: api.example.com
```

Response:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Cache-Control: no-store
```

**Revoked token:**

```http
GET /api/orders/A-101 HTTP/1.1
Authorization: Bearer <revoked-T>
```

Response:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Cache-Control: no-store
```

Client không có token có thể bắt đầu authorization. Client có token invalid có thể xin token mới theo flow của nó, không được tự retry vô hạn.

Không trả public `error_description` phân biệt quá chi tiết “token này tồn tại”, “đã revoke lúc 10:02”, “subject=alice” vì có thể tạo token-existence oracle.

## 6. Token hết hạn, token sai audience và token unknown

```text
expired
revoked
unknown
malformed
issued by untrusted AS
wrong resource audience
not visible to this RS introspection caller
```

đều có thể được phân loại thành **token unusable for this API** trong public response, nếu đó là chính sách validation. Với Bearer resource access, `401 invalid_token` là mapping hợp lý khi chưa có principal hợp lệ.

Phải cẩn trọng:

- `aud` không dành cho Orders không phải chỉ “thiếu một scope”.
- `active:false` theo RFC 7662 có thể có lý do được AS cố ý ẩn.
- `client_id` của OAuth client không thay `sub` người dùng.
- Không đưa raw `aud`, `sub` hay token ID vào public error message.
- Không dùng một token của Billing ở Orders chỉ vì cùng AS.

**Lý do nội bộ có thể chi tiết hơn public reason**, nhưng không được làm leak token metadata.

## 7. RFC 7662: HTTP 200 có thể nghĩa token inactive

AS trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

Theo [RFC 7662 `2.2](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2), đây là **kết quả introspection hợp lệ** khi token inactive, unknown hoặc caller không có quyền xem token này.

Hệ quả cho RS:

- Không tạo authenticated principal.
- Không retry chỉ vì `active:false`.
- Không tính là AS dependency outage.
- Không suy cụ thể token đã revoked toàn cục.
- Có thể trả client `401 invalid_token` theo Bearer contract.
- Không log chi tiết token nếu AS không cung cấp.
- `active` bắt buộc kiểu Boolean; `"true"` là String không được chấp nhận như true.

**Introspection request thành công (HTTP 200) không có nghĩa access token hợp lệ.**

## 8. HTTP 401 từ AS khác HTTP 401 từ Resource Server

RS gọi:

```http
POST /oauth/introspect HTTP/1.1
Authorization: Basic <resource-server-introspection-credential>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>
```

AS trả:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="introspection"
```

Có thể là RS dùng sai Basic credential hoặc credential đã rotate. Nó **không** chứng minh user Bearer token expired.

Response nhất quán:

1. **Fail closed**: không cấp Authentication cho token.
2. Ghi internal category `as_caller_auth_failure`/`integration_credential_failure`.
3. Phát alert/runbook cho team vận hành.
4. Public HTTP có thể là `5xx`/`503` generic theo API contract, **nếu mapping đã được triển khai**.
5. Không nói “please refresh your access token” như cách xử lý mặc định.
6. Không chuyển nguyên upstream `WWW-Authenticate: Basic` cho OAuth client.

AS HTTP 403 cũng không giống domain HTTP 403 khi user không có quyền đọc order.

## 9. AS 429/503/timeout không phải kết luận token invalid

Một số upstream errors:

```text
AS HTTP 429
AS HTTP 500/502/503/504
DNS/connect/read timeout
TLS trust/hostname error
Malformed response
Bulkhead rejected
Circuit breaker OPEN
```

khiến RS **chưa có bằng chứng token đang usable**.

Không được:

```java
catch (Exception asFailure) {
    return fallbackPrincipalWithReadAuthority();
}
```

Đó là **fail open**, ngay cả khi chỉ thêm scope read.

Một API có thể định nghĩa:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store
Retry-After: 3
```

Đây là **ví dụ policy**, không phải Spring Security tự phát như thế. Chỉ gửi `Retry-After` nếu có cơ sở ước lượng; `502`/`504` có thể thích hợp tại gateway tùy failure taxonomy. Nếu có cache introspection đã xác minh và còn hiệu lực theo risk/revocation budget, reuse chỉ khi được phê duyệt; expired cache không cho phép bypass.

## 10. Không gắn nhãn AS outage thành `invalid_token` một cách mù quáng

Nếu RS trả:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
```

khi AS chỉ bị timeout, clients có thể:

- Refresh token đồng loạt.
- Log out user.
- Tạo refresh storm lên AS vốn đã lỗi.
- Mất trạng thái session.
- Che mất sự cố caller credentials.
- Tạo sai dashboard “invalid tokens tăng”.

Thực tế Spring Security mapping tùy phiên bản, exception và filter configuration; **không được giả định mặc định mọi AS outage thành `503`**.

Nếu muốn external `503`, phải có error classification và response handling ở **đúng authentication/filter boundary**, test bằng HTTP stub thật. Một `@ControllerAdvice` đơn thuần có thể không bắt lỗi xảy ra trong `BearerTokenAuthenticationFilter`.

## 11. Token active nhưng scope thiếu: `403 insufficient_scope`

AS xác minh:

```json
{
  "active": true,
  "sub": "orders-user-42",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"]
}
```

Client gọi:

```http
POST /api/orders/A-101/cancel HTTP/1.1
Authorization: Bearer <valid-read-token>
```

Endpoint cần `orders:cancel`. Response:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope"
Cache-Control: no-store
```

Có thể thêm `scope="orders:cancel"` nếu thông tin required scope được phép công bố. Không nên công khai toàn bộ role/permission map.

`403` nghĩa token được chấp nhận nhưng quyền không đủ cho thao tác; refresh **cùng grant** thường không giúp.

## 12. Không phải mọi `403` đều là OAuth `insufficient_scope`

Spring Security `BearerTokenAccessDeniedHandler` chỉ sử dụng semantics `insufficient_scope` khi có cơ sở tin request có OAuth2 Authentication hợp lệ; nếu không nó có thể chỉ thông báo scheme/realm.

Một `403` có thể đến từ:

- CSRF.
- Domain tenant/owner ACL.
- Business policy.
- Endpoint yêu cầu role riêng.
- API Gateway WAF.
- Scope/authority thiếu.

**Không ép mọi 403 có `error="insufficient_scope"`**. Test xác nhận denial do đúng layer và có đúng header policy; một 403 do CSRF không chứng minh quyền OAuth được kiểm đúng.

## 13. `invalid_request` dành cho Bearer transport sai

Ví dụ client gửi nhiều phương thức truyền token:

```http
GET /api/orders HTTP/1.1
Authorization: Bearer T1
Content-Type: application/x-www-form-urlencoded

access_token=T2
```

Nếu request sử dụng đồng thời nhiều Bearer transport methods, RFC 6750 mô tả đó là malformed request. Response thường:

```http
HTTP/1.1 400 Bad Request
WWW-Authenticate: Bearer realm="orders", error="invalid_request"
```

**Khác body validation**:

```json
{"quantity":-1}
```

là lỗi dữ liệu nghiệp vụ, có thể `400`/`422` theo API contract nhưng không phải OAuth Bearer `invalid_request`.

Không gộp `invalid_request` với JSON parser error chỉ vì cùng `400`.

## 14. Ma trận HTTP status và hành động client

| Nguyên nhân | HTTP public thường dùng | Bearer semantics | Client nên làm |
| --- | --- | --- | --- |
| Không có token | 401 | `Bearer` challenge không cần error | Đăng nhập/lấy token |
| Token expired/revoked | 401 | `invalid_token` | Có thể xin token mới |
| Bearer transport malformed | 400 | `invalid_request` | Sửa request |
| Token active, thiếu scope | 403 | `insufficient_scope` khi phù hợp | Xin grant phù hợp, không refresh loop |
| Token active, sai tenant/owner | 403 hoặc 404 | Domain policy | Dừng/đổi resource |
| JSON/body không hợp lệ | 400/422 | Không phải Bearer error | Sửa payload |
| Resource không tồn tại | 404 | Không cần auth error | Sửa target |
| Client vượt quota RS | 429 | Không chứng minh token invalid | Backoff |
| AS introspection unavailable | 5xx theo policy | Không giả `invalid_token` | Retry có budget |
| AS caller credentials sai | 5xx generic theo policy | Không forward AS Basic | Báo vận hành |
| RS code bug | 500 | Internal error | Alert |
| Gateway không thể gọi downstream | 502/503/504 theo gateway policy | Không suy token invalid | Backoff theo idempotency |

Các status là **khuyến nghị thiết kế**, không phải một mapping mặc định bảo đảm cho mọi Spring Security version.

## 15. Một error contract nên trả lời điều gì?

Một response error hữu ích cần cho phép xác định:

1. Client không có token, hay token không thể dùng?
2. Token hợp lệ nhưng thiếu scope hoặc business entitlement?
3. Quyền bị từ chối do audience/tenant/owner?
4. Hạ tầng AS/RS đang không thể quyết định?
5. Client có thể tự sửa request không?
6. Client có nên retry hay xin token mới?
7. Có identifier để đội vận hành tìm event không?
8. Có lộ thông tin về identity, token hoặc resource không?

Không đủ nếu chỉ trả `{"error":"ERROR"}`. Nhưng cũng không nên trả stack trace và full introspection response.

**Response nhất quán là response giúp client hành động đúng mà không cung cấp attacker kiến thức nhạy cảm.**

## 16. RFC 9457 Problem Details

[RFC 9457](https://www.rfc-editor.org/rfc/rfc9457.html) định nghĩa body `application/problem+json`:

| Field | Semantics |
| --- | --- |
| `type` | URI của problem type; identifier chính, mặc định `about:blank` |
| `title` | Tên lỗi ngắn, ổn định trừ localization |
| `status` | HTTP status; nếu có phải khớp status line do origin tạo |
| `detail` | Giải thích cho occurrence; **không parse business logic từ text** |
| `instance` | URI reference định danh occurrence |
| Extensions | `code`/`trace_id` theo schema ứng dụng |

Ví dụ:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://errors.example.com/auth/insufficient-scope",
  "title": "Forbidden",
  "status": 403,
  "detail": "This operation is not permitted.",
  "instance": "urn:request:8e9b14",
  "code": "AUTH_INSUFFICIENT_SCOPE",
  "trace_id": "8e9b14"
}
```

`errors.example.com` chỉ là hostname minh họa. Extensions không phải trường chuẩn bắt buộc.

## 17. Problem Details không thay thế `WWW-Authenticate`

Sai:

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/problem+json

{"status":401,"code":"AUTH_INVALID_TOKEN"}
```

Nếu đó là một Bearer protected resource thiếu valid credentials, RFC 6750 yêu cầu `WWW-Authenticate`.

Hình dạng đúng:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://errors.example.com/auth/invalid-token",
  "title": "Unauthorized",
  "status": 401,
  "detail": "The request could not be authenticated.",
  "code": "AUTH_INVALID_TOKEN",
  "trace_id": "req-72ae"
}
```

**Header mang OAuth/Bearer protocol semantics; body mang application error semantics.** Body là tùy chọn nếu chỉ cần challenge.

## 18. `type`, `code` và versioning

Không gắn client logic với Java exception class:

```json
{
  "code": "OAuth2IntrospectionException",
  "message": "org.springframework.web.client..."
}
```

Định nghĩa semantic codes:

```text
AUTH_REQUIRED
AUTH_INVALID_TOKEN
AUTH_INVALID_BEARER_REQUEST
AUTH_INSUFFICIENT_SCOPE
AUTH_RESOURCE_FORBIDDEN
AUTH_RESOURCE_HIDDEN
AUTH_INTROSPECTION_UNAVAILABLE
AUTH_INTROSPECTION_PROTOCOL_FAILURE
AUTH_RATE_LIMITED
AUTH_INTERNAL_ERROR
```

Code nên ổn định qua Spring Security upgrades, localization hoặc thay HTTP client. Một số exception classes có thể cùng một public code.

Nên document `type` URI ổn định, các required/optional fields và compatibility rules. Không dùng public `type` để chứa hostname nội bộ, token ID hoặc exception metadata.

## 19. HTTP status line phải khớp `status` trong body

Sai:

```http
HTTP/1.1 200 OK
Content-Type: application/problem+json

{"status":401,"code":"AUTH_INVALID_TOKEN"}
```

Sai:

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/problem+json

{"status":503,"code":"AUTH_INTROSPECTION_UNAVAILABLE"}
```

RFC 9457 yêu cầu `status` trong body, nếu có, khớp response status do origin tạo. HTTP clients/proxies vẫn dựa trên status line và headers.

Mismatched semantics gây:

- Frontend login/refresh loop sai.
- Proxy/CDN caching sai.
- SLI/alerts sai.
- SDK coi lỗi là thành công.
- Retry storm hoặc không retry khi cần.
- Khó điều tra incident.

**Không trả HTTP 200 với body báo lỗi authentication** vì “frontend chỉ đọc JSON”.

## 20. Mẫu public body tối thiểu

```json
{
  "type": "https://errors.example.com/auth/invalid-token",
  "title": "Unauthorized",
  "status": 401,
  "detail": "The request could not be authenticated.",
  "instance": "urn:request:8e9b14",
  "code": "AUTH_INVALID_TOKEN",
  "trace_id": "8e9b14"
}
```

Giữ ít fields:

- `code`: key cho ứng dụng, không theo exception name.
- `trace_id`: identifier tìm internal logs.
- `type`: URI problem type theo RFC 9457.
- `detail`: nội dung an toàn, có thể localize.
- `retryable` nếu dùng: phải nhất quán với retry policy, không hứa retry cho token invalid.

Không đưa `sub`, `client_secret`, `aud`, raw token, internal AS URL hoặc stacktrace vào public body.

## 21. `instance` và query-string leakage

Không dùng nguyên request URL làm `instance` nếu URL có query chứa:

```text
/callback?code=<authorization-code>&state=<secret>
/api/orders?access_token=<bearer>
```

Thay bằng:

```text
instance = urn:request:8e9b14
trace_id = 8e9b14
```

Trace ID phải được kiểm độ dài, ký tự và trust provenance nếu client/gateway có thể gửi `X-Request-ID`. Không cho client dùng trace ID như một authorization key để đọc private log.

Có thể dùng sanitized URI path nếu policy cho phép, nhưng không phản chiếu raw query, credentials hoặc tenant IDs không cần thiết.

## 22. Không trả error detail tiết lộ token/subject

Ví dụ **không an toàn**:

```json
{
  "error": "invalid_token",
  "error_description": "Token T-782 was revoked for alice@example.com at 12:02 by auth-prod, tenant-7"
}
```

Nên chỉ trả:

```json
{
  "type": "https://errors.example.com/auth/invalid-token",
  "title": "Unauthorized",
  "status": 401,
  "detail": "The request could not be authenticated.",
  "code": "AUTH_INVALID_TOKEN"
}
```

Internal telemetry có thể giữ `failure_reason=revoked` hoặc `wrong_audience` nếu hệ thống có quyền truy cập, retention, privacy classification và redaction. Public response không cần nêu AS token existence hoặc subject.

**Error-message consistency không có nghĩa public details phải chi tiết như internal audit.**

## 23. Domain `403` vs `404` và che giấu resource existence

Một token active cho Orders, Alice hỏi order của Bob.

Có thể dùng:

- `403`: resource tồn tại nhưng caller không được phép.
- `404`: cố ý không xác nhận resource tồn tại (anti-enumeration).

Chọn theo endpoint policy và document nhất quán:

1. Không rò owner/tenant qua error body.
2. Không lộ tồn tại resource qua response shape hoặc timing dễ phân biệt.
3. Internal audit vẫn biết `forbidden_masked` vs `actually_not_found`.
4. Không nhầm 404 do security policy với 404 do route thiếu.
5. Không trả cached private body sau một denial.
6. Kiểm ACL ở domain layer trước mọi side effect.

`404` masking là domain security policy, **không thay thế issuer/audience/AS token validation**.

## 24. Sai audience không phải thiếu scope

AS trả:

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"]
}
```

Billing không được cho qua vì token có scope “read” na ná. Với policy “token wrong audience is unusable for this RS”, Billing có thể trả `401 invalid_token`. Với token **đúng Billing audience** nhưng thiếu `billing:invoice:read`, `403 insufficient_scope` mới là semantics thông thường.

Client cần làm khác:

- Wrong audience: xin access token dành cho đúng `resource`/API.
- Insufficient scope: xin grant/permission thích hợp.

Không trả danh sách đầy đủ token audiences cho caller ngoài trust boundary.

## 25. Tenant, owner, principal kind là authorization

```text
User token tenant-A -> request tenant-B.
Machine client_credentials token -> user-only endpoint.
Alice -> Bob's order.
Expired support role -> admin endpoint.
```

Nếu token active, đúng issuer/audience nhưng business policy chặn, đây thường là **authorization failure**, không phải AS đã xác nhận `active:false`.

Dùng `403`/`404` theo domain policy và privacy threat model. Trường hợp token tenant-bound A được đưa tới API tenant-B có thể fail từ authentication contract, cần test status phù hợp.

**Không tự dùng `401 invalid_token` cho mọi missing membership**, cũng không dùng `403` khi chưa có bằng chứng token hợp lệ.

## 26. CSRF, CORS, body validation và gateway WAF khác Bearer failure

Cùng HTTP `403` có thể đến từ:

- CSRF checks.
- Browser CORS handling.
- OAuth scope/authority.
- Domain ACL.
- WAF/security gateway.
- API route policy.

CORS preflight `OPTIONS` có thể bị browser chặn trước khi real request đến controller. JSON validation error `400` khác `invalid_request` của Bearer token.

Test chỉ assert `403` hoặc `400` không đủ chứng minh đúng OAuth error semantics. Cần kiểm **security chain đã chạy, AS stub đã/không được gọi, đúng headers/body và không có private data**.

## 27. Public taxonomy phải độc lập Java exception classes

Spring Security có thể sử dụng `BearerTokenAuthenticationException`, `BadOpaqueTokenException` hoặc `OAuth2IntrospectionException` tùy version/tầng.

Không trả nguyên:

```json
{
  "code": "OAuth2IntrospectionException",
  "detail": "org.springframework.web.client.ResourceAccessException..."
}
```

Thay bằng category ổn định:

```text
INVALID_BEARER_REQUEST
INVALID_TOKEN
INSUFFICIENT_SCOPE
RESOURCE_ACCESS_DENIED
UPSTREAM_INTROSPECTION_UNAVAILABLE
UPSTREAM_CLIENT_AUTH_FAILURE
UPSTREAM_PROTOCOL_FAILURE
RATE_LIMITED_BY_RESOURCE_SERVER
INTERNAL_FAILURE
```

Một category có thể map từ nhiều exception classes. Trong chiều ngược lại, **không** catch rộng mọi exception rồi coi hết là `INVALID_TOKEN`, vì timeout và active:false có nghĩa khác nhau.

## 28. Spring Security đặt Bearer error ở đâu?

Luồng Servlet Resource Server:

```mermaid
flowchart TD
    REQ[Inbound HTTP request] --> FILTER[BearerTokenAuthenticationFilter]
    FILTER --> RESOLVER[BearerTokenResolver]
    RESOLVER --> AM[AuthenticationManager]
    AM --> PROVIDER[OpaqueTokenAuthenticationProvider]
    PROVIDER --> INTRO[OpaqueTokenIntrospector]
    INTRO --> AS[AS RFC 7662]
    AM -->|Authentication failure| EP[AuthenticationEntryPoint]
    PROVIDER -->|Success| SEC[SecurityContext]
    SEC --> AUTHZ[AuthorizationFilter or Method Security]
    AUTHZ -->|Access denied| AD[AccessDeniedHandler]
    AUTHZ -->|Granted| CTRL[Controller and domain service]
    EP --> OUT[HTTP error response]
    AD --> OUT
```

Các điểm mở rộng:

- `BearerTokenAuthenticationEntryPoint`: chuẩn Bearer challenge khi authentication không thành công.
- `BearerTokenAccessDeniedHandler`: handling `AccessDeniedException` theo RFC 6750 khi có OAuth2 Authentication.
- `OpaqueTokenIntrospector`: trả `OAuth2AuthenticatedPrincipal` **chỉ** khi AS xác nhận token active; không phải nơi nên ghi trực tiếp HTTP error body.
- `AuthorizationFilter`/method security: kiểm authority/scope và quyền domain.
- `@ControllerAdvice`: xử lý các lỗi trong MVC controller/domain, **không thay thế mặc định handlers ở security filter chain**.

Vì vậy một bộ chuẩn hóa response chỉ ở `@RestControllerAdvice` có thể bỏ sót tất cả đường lỗi Bearer token trước controller.

## 29. `BearerTokenAuthenticationEntryPoint` giữ protocol semantics

Theo Spring Security Javadoc, `BearerTokenAuthenticationEntryPoint` dùng thông tin trong `BearerTokenError` để đặt HTTP status và `WWW-Authenticate`.

Nó phù hợp khi:

- Request chưa authenticated.
- Bearer token bị provider/filter từ chối.
- Resolver xác định Bearer request malformed và cung cấp phù hợp error metadata.

Không nên viết một entry point tùy biến trả:

```java
response.sendError(401, "Unauthorized");
```

rồi quên `WWW-Authenticate`.

Nếu bắt buộc custom body RFC 9457, hãy **ủy quyền phần Bearer challenge cho entry point chuẩn** hoặc tạo header bằng parser/formatter tuân RFC 6750 đã được test. Không sao chép chuỗi error từ một upstream AS response chưa được redacted.

## 30. `BearerTokenAccessDeniedHandler` và mối quan hệ với scope

`BearerTokenAccessDeniedHandler` là handler chuẩn ở Servlet Resource Server cho access denial. Nó cố gắng dùng Bearer `insufficient_scope` khi biết request có OAuth2 Authentication hợp lệ.

Ví dụ:

```text
Authentication = BearerTokenAuthentication, token active
Granted = SCOPE_orders:read
Endpoint requires SCOPE_orders:write
-> AccessDeniedException
-> BearerTokenAccessDeniedHandler
-> 403, potentially insufficient_scope Bearer challenge
```

Nhưng một domain service cũng có thể ném `AccessDeniedException` do owner/tenant. Nếu handler hiển thị `insufficient_scope` thì đó có thể là **một xấp xỉ**, không mô tả chính xác ACL. Để giữ hợp đồng phân biệt scope và owner, cần custom authorization error categories ở lớp domain hoặc error policy phù hợp.

Không tự cố lộ `required_scope` cho tất cả owner denies; có thể giúp attacker enumerate business policy.

## 31. Cấu hình Spring Security Resource Server cơ bản

Một cấu hình Servlet-style:

```java
@Configuration(proxyBeanMethods = false)
@EnableWebSecurity
class OrdersSecurityConfiguration {

    @Bean
    SecurityFilterChain ordersApi(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/api/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults())
            );
        return http.build();
    }
}
```

Để ví dụ compile cần imports từ `org.springframework.security.*` và đúng Spring Security BOM. `securityMatcher("/api/**")` chỉ áp chain này cho routes khớp; ngoài phạm vi cần fallback chain riêng.

Cấu hình này **không tự tạo RFC 9457 JSON body**, nhưng giữ pipeline Bearer authentication. Nếu muốn custom entry point/denied handler, phải khai báo tại **đúng Resource Server/security chain** và kiểm không bị chain rộng hơn match trước.

## 32. Tùy biến Bearer entry point mà không mất header

Một cách thiết kế là **bọc handler chuẩn, rồi thêm body an toàn**, thay vì thay toàn bộ semantics:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.LinkedHashMap;
import java.util.Map;
import org.springframework.security.core.AuthenticationException;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.security.oauth2.server.resource.web.BearerTokenAuthenticationEntryPoint;

final class ProblemBearerEntryPoint implements AuthenticationEntryPoint {
    private final BearerTokenAuthenticationEntryPoint bearer =
        new BearerTokenAuthenticationEntryPoint();
    private final ObjectMapper mapper;

    ProblemBearerEntryPoint(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    @Override
    public void commence(
        HttpServletRequest request,
        HttpServletResponse response,
        AuthenticationException exception
    ) throws IOException, ServletException {

        bearer.commence(request, response, exception);
        if (response.isCommitted()) {
            return;
        }

        int status = response.getStatus();
        String code = status == 400
            ? "AUTH_INVALID_BEARER_REQUEST"
            : "AUTH_REQUIRED_OR_INVALID_TOKEN";

        response.setHeader("Cache-Control", "no-store");
        response.setContentType("application/problem+json");

        Map<String, Object> body = new LinkedHashMap<>();
        body.put("type", "https://errors.example.com/auth/bearer");
        body.put("title", status == 400 ? "Bad Request" : "Unauthorized");
        body.put("status", status);
        body.put("detail", "Authentication could not be completed.");
        body.put("code", code);
        mapper.writeValue(response.getOutputStream(), body);
    }
}
```

Mã trên là minh họa cơ chế ở Servlet; cần bổ sung imports phù hợp và tests đảm bảo error code trong body **phù hợp chính xác `BearerTokenError`** (missing credentials vs `invalid_token` vs `invalid_request`). Dùng generic `AUTH_REQUIRED_OR_INVALID_TOKEN` sẽ không đạt contract chi tiết nếu API đòi phân biệt hai trường hợp; mục tiếp theo chỉ cách phân loại tốt hơn.

Quan trọng nhất: delegate chuẩn tạo Bearer challenge, body chỉ được thêm sau đó và không ghi nếu response đã committed.

## 33. Phân loại entry-point error code từ `BearerTokenError`

Spring Security có `BearerTokenAuthenticationException` với thông tin `BearerTokenError`. Có thể xác định code:

```java
static String classifyBearerAuthentication(
        AuthenticationException error) {

    if (error instanceof BearerTokenAuthenticationException bearer) {
        String oauthCode = bearer.getError().getErrorCode();
        return switch (oauthCode) {
            case "invalid_request" -> "AUTH_INVALID_BEARER_REQUEST";
            case "invalid_token" -> "AUTH_INVALID_TOKEN";
            default -> "AUTH_REQUIRED";
        };
    }

    return "AUTH_REQUIRED";
}
```

Imports tương ứng:

```java
import org.springframework.security.core.AuthenticationException;
import org.springframework.security.oauth2.server.resource.InvalidBearerTokenException;
import org.springframework.security.oauth2.server.resource.BearerTokenAuthenticationException;
```

`InvalidBearerTokenException` thường là một subtype liên quan `invalid_token` và có thể được filter/entry point xử lý qua Bearer error. **Kiểm chính xác package/API theo Spring Security BOM**.

Không dùng `exception.getMessage()` làm public code hoặc phản chiếu raw message vào response. `BearerTokenError` có mô tả có thể chứa dữ liệu không thích hợp để công bố theo privacy policy.

Thay logic `status == 400 ? ...` của ví dụ mục 32 bằng classification này nếu cần phân biệt lỗi token. **Test cả header và body cùng một request**, không chỉ unit test hàm switch.

## 34. Chỉ thay JSON body không đủ để xử lý AS outage

Một lớp `ProblemBearerEntryPoint` chỉ biết `AuthenticationException` mà nó nhận được. Nếu một `OAuth2IntrospectionException` do timeout không được translate/carry đúng reason, handler có thể trả generic `401`.

Muốn thực thi policy `503 AUTH_INTROSPECTION_UNAVAILABLE` cần:

1. Classifier ở HTTP client hoặc wrapper `OpaqueTokenIntrospector` phân biệt `active:false` với timeout/503/401 AS.
2. Giữ kết quả **invalid vs unavailable** khác nhau trong internal error model.
3. Translate ở security/filter boundary hoặc một error handler bao được lỗi đó.
4. Không đưa network failure thành principal.
5. Phát status/body/challenge theo public contract.
6. Verify với HTTP AS stub và real Bearer filter.

**Không giả định ném `ResponseStatusException(503)` bên trong introspector sẽ tự qua `@ControllerAdvice`**, vì introspection diễn ra trước MVC controller.

Mọi custom filter/error adapter phải tránh duplicate response write khi body đã committed và không dùng filter exception catch-all làm mất Spring Security semantics.

## 35. Mẫu phân loại lỗi nội bộ trước khi chuyển sang HTTP

Một internal taxonomy:

```text
TokenRejected(reason = inactive | malformed | wrong_audience)
BearerRequestMalformed
VerifiedButInsufficientScope
VerifiedButDomainDenied
ASCallerAuthenticationFailure
ASTemporaryRateLimit
ASTransientHttpFailure
ASNetworkTimeout
ASTlsTrustFailure
ASProtocolMalformed
LocalCapacityRejected
UnhandledApplicationFailure
```

Nó giúp response mapper không phụ thuộc Java class cụ thể. Ví dụ policies:

| Internal category | Public semantic | Telemetry |
| --- | --- | --- |
| TokenRejected | `401 invalid_token` | `token_rejected`, không báo AS down |
| BearerRequestMalformed | `400 invalid_request` | `bearer_request_invalid` |
| VerifiedButInsufficientScope | `403 insufficient_scope` | `authz_scope_denied` |
| VerifiedButDomainDenied | `403`/`404` | `authz_domain_denied` |
| ASCallerAuthenticationFailure | generic `5xx` | `as_caller_auth_failed` + alert |
| ASTransientHttpFailure | generic `503` policy | `as_http_5xx` |
| ASNetworkTimeout | generic `503`/`504` policy | `as_timeout` |
| ASProtocolMalformed | generic `502`/`5xx` policy | `as_protocol_invalid` |
| LocalCapacityRejected | `503` or local rate-limit policy | `bulkhead_rejected` |
| UnhandledApplicationFailure | `500` | `internal_failure` |

Các tên category là **schema ứng dụng**, không phải Java exception chuẩn. Mapping public chọn theo API contract, không hứa Spring tự dùng nó.

## 36. Ví dụ HTTP client classifier: protocol vs dependency

```text
Upstream HTTP 200, body {"active":true}
  -> continue claim/audience validation.

Upstream HTTP 200, body {"active":false}
  -> TokenRejected, not dependency outage.

Upstream HTTP 200, body {"active":"true"}
  -> ASProtocolMalformed, fail closed.

Upstream HTTP 401 (RS client secret invalid)
  -> ASCallerAuthenticationFailure, fail closed.

Upstream HTTP 429 / 503
  -> ASTemporaryRateLimit / ASTransientHttpFailure.

Connect/read timeout
  -> ASNetworkTimeout.

TLS hostname mismatch
  -> ASTlsTrustFailure; never disable certificate verification.
```

Nếu dùng `SpringOpaqueTokenIntrospector`/`RestClientOpaqueTokenIntrospector` làm delegate, cần xem chính xác cách thư viện wrap exceptions trong **version dự án**. Không đánh dấu mọi `OAuth2IntrospectionException` là retryable, cũng không gộp mọi exception thành `BadOpaqueTokenException`.

Test phải chứng minh phân loại đúng từ **wire response**, không chỉ từ fake exception do unit test ném ra.

## 37. `429` của AS không phải `429` của client

AS trả `429` vì **RS gọi introspection quá nhiều**, không nhất thiết người dùng vừa vượt quota Orders API.

Nếu RS forward `429` và `Retry-After` của AS nguyên trạng, client có thể nghĩ bản thân bị rate limit, trong khi lỗi nằm ở architecture capacity/retry storm.

Phân biệt:

| Rate limit | Ai vượt quota? | Public response |
| --- | --- | --- |
| RS/API per-client quota | Client request rate | `429` phù hợp, `Retry-After` nếu có |
| AS introspection caller quota | RS/cluster calls tới AS | Thường dependency `503` hoặc policy riêng |
| WAF/gateway rate limit | IP/tenant/client ở edge | Edge `429` với source/quota được xác minh |
| OAuth token endpoint rate limit | OAuth client đang xin token | AS/token endpoint contract riêng |

Một API có thể chọn `429` khi dependency rate limited nếu contract rõ, nhưng **không nên làm vậy mù quáng**. Client action phải được thiết kế và test để không tạo retry storm.

## 38. `Retry-After` phải có ý nghĩa và nhất quán

Ví dụ:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 3
Cache-Control: no-store
Content-Type: application/problem+json
```

`Retry-After` có thể là delay seconds hoặc HTTP-date theo HTTP semantics. Không được gửi giá trị âm, số ngẫu nhiên do user input hoặc deadline không có cơ sở.

Client còn phải biết:

- Request có idempotent không?
- POST có idempotency key và server-side dedup không?
- Token còn hợp lệ và cần được xác minh lại không?
- Retry budget có đủ không?
- Retry có khuếch đại tải AS không?
- Backoff/jitter có giới hạn không?
- Deadline total của caller còn bao lâu?

**`Retry-After` không biến một non-idempotent payment POST thành an toàn để lặp vô hạn.** Nó chỉ đưa thông tin chờ thử lại khi retry thực sự phù hợp.

## 39. Contract cho client khi nhận 401, 403 và 503

Một client SDK có thể dùng quyết định:

```text
HTTP 401 + Bearer invalid_token:
  -> reacquire token once if configured
  -> retry operation at most once under safety budget
  -> if still 401, stop and ask user to authenticate

HTTP 401 + Bearer challenge only:
  -> start authentication if unauthenticated

HTTP 403 + insufficient_scope:
  -> do not refresh same grant repeatedly
  -> show authorization/permission workflow

HTTP 403/404 domain denial:
  -> stop; do not retry with same identity expecting success

HTTP 503 dependency:
  -> bounded retry/backoff if safe/idempotent
  -> do not erase user session or leak token

HTTP 429:
  -> respect Retry-After/rate budget according to API contract
```

**Không để SDK tự động retry mọi 4xx hoặc 5xx**. Một mobile client offline/foreground resume có thể tích lũy nhiều failed requests; retry policy phải giảm tải thay vì nhân lên.

## 40. Cache error response có thể gây rủi ro

Một `401 invalid_token` không nên được shared proxy cache rồi trả cho một request có token khác. Một `403` domain denial có thể tiết lộ tenant/owner information nếu key sai.

Với error responses nhạy cảm:

```http
Cache-Control: no-store
```

thường là lựa chọn an toàn.

Cần test:

- CDN không cache `401` theo URL mà bỏ Authorization context.
- Reverse proxy không trả body/WWW-Authenticate từ issuer/RS khác.
- Negative introspection cache `active:false` partition theo AS caller/issuer/resource.
- Positive introspection cache không làm revoked token usable ngoài TTL/`exp`.
- AS outage + expired cache không trở thành `200`.
- Gateway không thay `503` bằng fallback `200 {"error":...}`.
- Client không nhớ `401` của token cũ rồi áp cho token mới.

**Cache token state và HTTP error body cache không có cùng trust/key contract.**

## 41. Nhiều API phải dùng cùng taxonomy nhưng đúng audience

Orders, Billing và Profile có thể thống nhất:

```text
AUTH_REQUIRED
AUTH_INVALID_TOKEN
AUTH_INSUFFICIENT_SCOPE
AUTH_RESOURCE_FORBIDDEN
AUTH_INTROSPECTION_UNAVAILABLE
```

Nhưng mỗi API vẫn phải kiểm:

- Đúng issuer, audience và introspection caller credentials.
- Scope của riêng API.
- Tenant/owner/ACL của riêng domain.
- Bearer challenge với realm/resource policy thích hợp.
- Body codes/correlation ID nhất quán.
- Gateway routing đúng chain.

Một token Orders gửi Billing có thể là `401 invalid_token` do wrong audience; không nên được chuyển thành `403 insufficient_scope` chỉ để làm giống response Orders khi thiếu `orders:write`.

**Nhất quán về nghĩa, không cưỡng ép hai sự kiện bảo mật khác nhau thành cùng lỗi.**

## 42. API Gateway có thể làm méo status, challenge và body

Một gateway có thể:

- Thay tất cả upstream 401 bằng login redirect `302`.
- Bỏ `WWW-Authenticate`.
- Thay `403` bằng `200 {"ok":false}`.
- Retry `POST` tự động sau `503`.
- Tự tạo `401` vì WAF/quota/invalid route.
- Inject error body có service ID, AS hostname, raw query.
- Merge nhiều `WWW-Authenticate` headers sai cách.

Cần contract end-to-end:

```text
Client -> Gateway -> Orders RS -> AS
                -> Billing RS -> AS
```

Test ở **cổng public cuối cùng**, không chỉ `MockMvc` gọi controller trực tiếp. Nếu gateway là resource server/PDP, phải có policy riêng đối với AS outages, Bearer challenge, scope, tenant và downstream errors.

Không để edge proxy xóa dấu vết HTTP protocol auth để “đồng nhất JSON”.

## 43. Multi-tenant: response lỗi cũng có thể là kênh rò dữ liệu

Ví dụ Alice thuộc tenant A cố đoán order `B-201` của tenant B.

Hai responses nguy hiểm:

```json
{"status":403,"detail":"Order B-201 exists in tenant B but Alice has no access"}
```

```json
{"status":404,"detail":"Order B-201 has been deleted by Bob"}
```

Nên có error detail tối thiểu:

```json
{
  "type": "https://errors.example.com/resources/not-found",
  "title": "Not Found",
  "status": 404,
  "detail": "The requested resource is unavailable.",
  "code": "RESOURCE_NOT_FOUND"
}
```

Khi tổ chức chọn conceal-existence policy, **404 phải nhất quán** cho nonexistent và forbidden-masked trong public surface, còn audit được phân biệt ở kênh nội bộ có quyền.

Đừng suy token inactive từ việc caller không còn là member của tenant nếu AS vẫn active; đó là domain authorization policy trừ khi token tenant-bound contract quy định khác.

## 44. Error log và metrics phải đủ nhưng không lộ credentials

Ví dụ internal event:

```json
{
  "event": "resource_access_denied",
  "api": "orders",
  "result": "authz_domain_denied",
  "http_status": 403,
  "correlation_id": "req-4a2e",
  "security_policy": "orders-owner-v3"
}
```

Không log:

```text
Authorization: Bearer <raw token>
Authorization: Basic <RS client secret>
token=<form-urlencoded raw token>
full introspection response with sub, username, email
stacktrace and internal connection string in public body
```

Metrics minh họa:

```text
http_auth_rejections_total{reason="invalid_token"}
http_auth_rejections_total{reason="missing_token"}
http_authz_denials_total{reason="insufficient_scope"}
http_authz_denials_total{reason="domain_acl"}
introspection_failures_total{reason="as_caller_401"}
introspection_failures_total{reason="as_timeout"}
introspection_failures_total{reason="as_http_503"}
api_errors_total{code="AUTH_INTROSPECTION_UNAVAILABLE"}
```

Các metrics là **tên do ứng dụng thiết kế**, không tự có trong Spring. Không gắn `token`, `sub`, email hoặc raw tenant IDs làm high-cardinality labels thiếu policy.

## 45. `@ControllerAdvice` phù hợp lỗi nào?

Spring Framework hỗ trợ `ProblemDetail`, `ErrorResponse` và `ResponseEntityExceptionHandler` cho MVC exception handling.

Ví dụ **lỗi nghiệp vụ trong controller/service**:

```java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.http.ProblemDetail;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class OrdersDomainProblemHandler {

    @ExceptionHandler(OrderPermissionDenied.class)
    ResponseEntity<ProblemDetail> deny(OrderPermissionDenied exception) {
        ProblemDetail body = ProblemDetail.forStatus(HttpStatus.FORBIDDEN);
        body.setType(URI.create(
            "https://errors.example.com/resources/forbidden"));
        body.setTitle("Forbidden");
        body.setDetail("This operation is not permitted.");
        body.setProperty("code", "AUTH_RESOURCE_FORBIDDEN");
        return ResponseEntity.status(HttpStatus.FORBIDDEN).body(body);
    }
}

// Application exception defined elsewhere:
final class OrderPermissionDenied extends RuntimeException { }
```

Đây là ví dụ API shape, cần Spring Framework version/BOM tương thích. Đối với domain 403, service vẫn phải thực thi owner/tenant/ACL trước write side effect.

**`@RestControllerAdvice` không phải điểm duy nhất cho OAuth Resource Server errors**: lỗi token có thể xảy ra từ `BearerTokenAuthenticationFilter` trước khi controller chạy. Cần kết hợp với Spring Security entry point/access denied handler.

## 46. Tùy biến access-denied body mà không phá `WWW-Authenticate`

Một wrapper `AccessDeniedHandler` có thể dùng handler chuẩn để đặt Bearer status/challenge, rồi viết body an toàn:

```java
final class ProblemBearerDeniedHandler implements AccessDeniedHandler {
    private final BearerTokenAccessDeniedHandler bearer =
        new BearerTokenAccessDeniedHandler();

    private final ObjectMapper mapper;

    ProblemBearerDeniedHandler(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    @Override
    public void handle(
        HttpServletRequest request,
        HttpServletResponse response,
        AccessDeniedException exception
    ) throws IOException, ServletException {

        bearer.handle(request, response, exception);
        if (response.isCommitted()) {
            return;
        }

        int status = response.getStatus();
        response.setHeader("Cache-Control", "no-store");
        response.setContentType("application/problem+json");

        Map<String, Object> body = new LinkedHashMap<>();
        body.put("type", "https://errors.example.com/auth/forbidden");
        body.put("title", "Forbidden");
        body.put("status", status);
        body.put("detail", "The operation is not permitted.");
        body.put("code", "AUTH_RESOURCE_FORBIDDEN");

        mapper.writeValue(response.getOutputStream(), body);
    }
}
```

Cần imports `AccessDeniedHandler`, `BearerTokenAccessDeniedHandler`, `AccessDeniedException`, servlet types, Jackson và `java.util`. Đây là **sample structure**, chưa phân biệt `insufficient_scope` và domain ACL trong body; production contract cần category signal đáng tin nếu phải phân biệt hai loại.

Không gắn `AUTH_INSUFFICIENT_SCOPE` chỉ vì handler chuẩn đã trả `403`; authorization source có thể là owner/tenant, CSRF hoặc method policy khác. Kiểm body/header khi exception xảy ra từ **đúng source**.

## 47. Gắn handlers vào đúng `SecurityFilterChain`

Với các beans `entryPoint` và `deniedHandler` ở các mục trước:

```java
@Bean
SecurityFilterChain apiSecurity(
        HttpSecurity http,
        AuthenticationEntryPoint entryPoint,
        AccessDeniedHandler deniedHandler) throws Exception {

    http
        .securityMatcher("/api/**")
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .anyRequest().denyAll()
        )
        .oauth2ResourceServer(oauth2 -> oauth2
            .authenticationEntryPoint(entryPoint)
            .accessDeniedHandler(deniedHandler)
            .opaqueToken(Customizer.withDefaults())
        );

    return http.build();
}
```

Thêm đúng imports Spring Security và cấu hình injection khi triển khai. `oauth2ResourceServer` cho phép tùy biến entry point và access denied handler; dùng cùng `AuthenticationManager`/`OpaqueTokenIntrospector` thực tế để không tách đôi code paths.

Nếu có nhiều `SecurityFilterChain`, **first matching chain wins**. Một chain `/api/**` rộng đứng trước `/api/billing/**` có thể làm Billing dùng handler/token validation của Orders. Cần fallback deny-all cho routes ngoài các chains được kiểm soát.

**Không bật đồng thời custom filter tự đọc Bearer và Resource Server filter** nếu chưa có thiết kế tránh duplicate authentication/response write.

## 48. Servlet và WebFlux có error hooks khác nhau

| Servlet MVC | WebFlux |
| --- | --- |
| `HttpSecurity` | `ServerHttpSecurity` |
| `SecurityFilterChain` | `SecurityWebFilterChain` |
| `OpaqueTokenIntrospector` | `ReactiveOpaqueTokenIntrospector` |
| `BearerTokenAuthenticationEntryPoint` | Reactive `ServerAuthenticationEntryPoint` |
| `BearerTokenAccessDeniedHandler` | Reactive `ServerAccessDeniedHandler` |
| `HttpServletResponse` | `ServerWebExchange` |
| `MockMvc` | `WebTestClient` |

Trong reactive pipeline:

- Tránh `onErrorResume` tạo một `OAuth2AuthenticatedPrincipal` mặc định khi AS down.
- Dùng `Mono.error` hoặc một cache đã xác minh và còn hạn theo contract.
- Phân biệt `onErrorMap` cho timeout/protocol failure với token rejected.
- Không block event loop để ghi JSON/body.
- Phải xử lý cancellation và không ghi response hai lần sau commit.
- Reactor SecurityContext phải tách theo subscriber/request.

**Không sao chép Servlet handler sử dụng `HttpServletResponse` trực tiếp sang WebFlux**. Nhưng response contract về HTTP status, Bearer challenge và Problem Details vẫn nên tương thích.

## 49. Error contract trong OpenAPI

Một OpenAPI excerpt để mô tả reusable errors:

```yaml
components:
  schemas:
    ApiProblem:
      type: object
      required: [type, title, status, code]
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
          format: int32
        detail:
          type: string
        instance:
          type: string
          format: uri-reference
        code:
          type: string
        trace_id:
          type: string
  responses:
    Unauthorized:
      description: Missing or unusable OAuth2 Bearer access token
      headers:
        WWW-Authenticate:
          description: Bearer challenge per RFC 6750
          schema:
            type: string
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/ApiProblem'
    Forbidden:
      description: Authenticated principal lacks permission
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/ApiProblem'
    IntrospectionUnavailable:
      description: Token cannot currently be verified
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/ApiProblem'
```

Đây là **trích đoạn** OpenAPI, không phải tài liệu đầy đủ. Mọi `$ref` chỉ liên kết local schema. Với `Forbidden`, nên document khi nào `WWW-Authenticate` có `insufficient_scope`. Với `IntrospectionUnavailable`, phải document actual status như `503` theo policy.

Mô tả OpenAPI **không tự tạo security filtering**. Test consumer contract phải so response thực với spec, gồm status, headers và schema.

## 50. Test pyramid cho error semantics

```mermaid
flowchart BT
    U[Unit: classification and safe error model]
    U --> P[Provider/integration: introspector exception mapping]
    P --> W[HTTP AS stub: RFC 7662 status and body]
    W --> M[MockMvc/WebTestClient: actual bearer filter chain]
    M --> G[Gateway E2E: public status header JSON]
    G --> C[Client contract tests: refresh retry and logout]
```

Một bộ test đủ tốt:

1. **Unit taxonomy:** reason → status/code/challenge profile; không dựa message text.
2. **HTTP contract AS:** `active:true/false`, 401 caller credential, 429/5xx, malformed body.
3. **Resource Server integration:** raw `Authorization: Bearer T` đi qua filter.
4. **Authorization integration:** đúng scope, thiếu scope, tenant/owner deny, CSRF distinguish.
5. **Gateway E2E:** status/header/body không bị sửa sai.
6. **Client SDK tests:** 401 refresh một lần, 403 không retry, 503 có backoff.
7. **Security/privacy tests:** không raw token, AS secret, PII trong error surfaces.
8. **Load/chaos:** AS outage không gây đồng loạt logout/refresh storm.

`opaqueToken()` của Spring Security Test tạo sẵn Authentication và **không gọi AS introspection**, nên chỉ đủ kiểm authorization sau xác thực.

## 51. Unit test bảng phân loại

Một bảng thuần logic:

```text
AS active=false
  -> TOKEN_REJECTED
  -> public 401 / invalid_token

AS caller 401
  -> AS_CALLER_AUTH_FAILURE
  -> public 5xx per documented policy, no Basic challenge forwarded

AS timeout
  -> AS_UNAVAILABLE
  -> public 503 policy

Valid token + missing SCOPE_orders:write
  -> INSUFFICIENT_SCOPE
  -> public 403, Bearer challenge when appropriate

Valid token + order owned by another user
  -> DOMAIN_DENIED
  -> public 403/404
```

Test assertions:

- Không case nào chuyển `AS_UNAVAILABLE` thành `TokenRejected` mà không có logic policy chứng minh.
- Không case nào tạo principal khi chưa xác minh.
- Public error code không là Java exception class.
- `status` trong Problem Details khớp HTTP.
- Token/PII không xuất hiện trong public `detail`.
- `retryable` (nếu tồn tại) khớp recovery contract.
- Không có null/blank type/code và không duplicate headers.

Đây là unit mapping test; nó **không** chứng minh HTTP filter đang dùng đúng mapper. Cần thêm integration tests.

## 52. MockMvc: không có token phải có Bearer challenge

Một test:

```java
@SpringBootTest
@AutoConfigureMockMvc
class OrdersErrorContractIT {

    @Autowired MockMvc mvc;

    @Test
    void missingTokenReturnsBearerChallenge() throws Exception {
        mvc.perform(get("/api/orders/A-101"))
            .andExpect(status().isUnauthorized())
            .andExpect(header().string(
                HttpHeaders.WWW_AUTHENTICATE,
                startsWith("Bearer")
            ));
    }
}
```

Cần imports JUnit, Spring MVC test, Hamcrest matcher, `HttpHeaders` và test fixtures. Cấu hình `GET /api/orders/A-101` thực sự phải là protected route, không bị controller/static handler/gateway biến thành một `404`.

Nếu dùng custom Problem Details body, assert thêm:

```java
.andExpect(content().contentTypeCompatibleWith(
    "application/problem+json"))
.andExpect(jsonPath("$.status").value(401))
```

Không bắt body phải tồn tại nếu chọn RFC6750 challenge-only policy. Đừng nhầm challenge-only response hợp lệ với bug thiếu JSON.

## 53. MockMvc: invalid token phải đi qua introspector

Ví dụ:

```java
@Test
void revokedTokenReturnsInvalidTokenWithoutProtectedData()
        throws Exception {

    mvc.perform(get("/api/orders/A-101")
            .header("Authorization", "Bearer revoked-test-T"))
        .andExpect(status().isUnauthorized())
        .andExpect(header().string(
            HttpHeaders.WWW_AUTHENTICATE,
            containsString("invalid_token")
        ));

    // Verify AS stub returned {"active":false}.
    // Verify service/repository did not expose protected order data.
}
```

**Không dùng `.with(opaqueToken())`**: helper đó inject Authentication và không introspect `revoked-test-T`.

Để test thật, HTTP AS stub phải nhận POST introspection và trả `active:false`. Nếu bean `OpaqueTokenIntrospector` bị mock, test chỉ kiểm exception integration, không kiểm wire semantics RFC 7662.

Nếu public body bật, assert `code=AUTH_INVALID_TOKEN` và không có raw T.

## 54. MockMvc: thiếu scope là `403`, không phải `401`

AS stub trả:

```json
{
  "active": true,
  "sub": "alice",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"]
}
```

Request:

```http
POST /api/orders/A-101/cancel HTTP/1.1
Authorization: Bearer valid-read-only-T
```

Expected:

- Đúng security filter và principal được tạo.
- `POST` cần `SCOPE_orders:cancel` nhưng chỉ có `SCOPE_orders:read`.
- HTTP `403`.
- Bearer challenge `insufficient_scope` nếu handler/policy áp dụng.
- Không có side effect cancel order.
- Body `AUTH_INSUFFICIENT_SCOPE` nếu contract đã cấu hình mapper phân biệt.
- Không đưa request vào domain handler nếu HTTP authorization chặn trước.

**CSRF lưu ý:** với Servlet apps dùng session/cookie có thể cần CSRF token cho POST. Test phải cô lập CSRF denial khỏi thiếu OAuth scope, hoặc dùng CSRF policy phù hợp stateless Bearer-only API. Một test nhận 403 do CSRF **không** chứng minh scope kiểm đúng.

## 55. WireMock: `active:false` vs AS 401 credential vs AS timeout

Một AS stub test suite:

| Stub response | Expected internal category | Expected external behavior |
| --- | --- | --- |
| `HTTP 200 {"active":true,...}` | Token validated | Continue authorization |
| `HTTP 200 {"active":false}` | TokenRejected | `401 invalid_token` |
| `HTTP 200 {"active":"true"}` | ASProtocolMalformed | Fail closed, not authenticated |
| `HTTP 401 Basic challenge` | ASCallerAuthFailure | Fail closed, no Basic challenge to user |
| `HTTP 403` | ASCallerPolicyFailure | Fail closed and alert |
| `HTTP 429 Retry-After` | ASRateLimited | Retry within budget or fail closed |
| `HTTP 503` | ASTransientFailure | No protected data; service response contract |
| Read/connect timeout | ASNetworkFailure | Deadline bounded; no authenticated principal |
| Malformed JSON/truncated body | ASProtocolMalformed | No principal; internal protocol alert |
| Wrong `aud` with active true | TokenWrongAudience | Deny under audience policy |
| Wrong `scope` with valid audience | Authorization deny | `403` when required scope missing |

Cần assert **actual AS call count** và HTTP form/credentials chứ không chỉ client status. `200 active:false` không phải infrastructure failure và không nên trigger retry. AS 401 caller secret sai cũng không thể sửa bằng user token refresh.

## 56. Không gửi nguyên lỗi AS ra public HTTP

Một anti-pattern:

```text
RS receives from AS:
  HTTP/1.1 401 Unauthorized
  WWW-Authenticate: Basic realm="internal-auth-service"
  Body: invalid_client: billing-secret-rotation-key-2026

RS forwards same headers/body to external OAuth client.
```

Rủi ro:

- Client bị yêu cầu Basic authentication sai.
- Tên AS và registration leaks.
- Phơi bày secret identifier, stack trace, internal URLs.
- SDK ghi nhầm user token invalid.
- Kết nối client thậm chí có thể thử gửi credential mới tới endpoint sai.

Cách đúng: **dịch internal error category thành generic public service error**, giữ internal correlation ID và alert. Upstream response body/headers phải được sanitize, không được dùng như thông điệp đáng tin.

Đối với RS `401` Bearer challenge, đó là **challenge của RS**, không phải sao chép header `WWW-Authenticate` từ AS.

## 57. DPoP và mTLS-bound tokens có semantics mở rộng

Một Resource Server có thể hỗ trợ token sender-constrained:

- DPoP (RFC 9449): cần kiểm DPoP proof/JWT, key binding, `htm`, `htu`, `ath`, `jti`, freshness và nonce khi áp dụng.
- mTLS (RFC 8705): kiểm certificate được xác thực và thumbprint binding với token.
- Một cached introspection `active:true` **không** bỏ kiểm proof/certificate cho request hiện tại.

Khi thiết kế errors:

- Token active nhưng missing/wrong sender proof phải bị từ chối.
- DPoP có error/challenge semantics riêng, gồm `invalid_dpop_proof` hoặc `use_dpop_nonce` ở những flow thích hợp; không dùng `insufficient_scope` cho lỗi bằng chứng sở hữu khóa.
- Không phản chiếu raw proof JWT, thumbprint, certificate hoặc nonce không cần thiết trong Problem Details.
- Client retry nonce phải theo RFC 9449 và budget, tránh replay vô hạn.
- API chỉ Bearer không được tự coi rằng có `cnf` trong introspection nghĩa sender binding đã enforced.

**Protocol profile cụ thể quyết định WWW-Authenticate/DPoP headers**; test theo profile đã triển khai, không áp một Bearer-only template cho mọi sender-bound flow.

## 58. GraphQL, batch endpoints và lỗi theo từng item

Không phải mọi failure nằm ở top-level HTTP:

```text
POST /graphql
  Query references Orders and Billing data.

POST /bulk/orders
  50 requested modifications, some denied by ACL.
```

GraphQL và batch APIs có thể định nghĩa error **ở cấp item/field**. Dù vậy:

- **Authentication failure** cho request chứa Bearer invalid vẫn phải theo top-level HTTP/Bearer contract khi gateway/RS không chấp nhận request.
- Không trả `200` với private data từ một field đã bị denied.
- Per-item errors không được chứa tenant/owner metadata của item caller không được phép nhìn.
- Partial success/atomicity phải được định nghĩa rõ trước khi write.
- Retry entire batch có thể lặp side effects; cần idempotency.
- Error codes có thể dùng cùng taxonomy nhưng thêm path/item index **không tiết lộ resource existence**.
- Audit và transaction outcome phải kiểm được.

**Đồng nhất hóa mọi errors thành HTTP 200 chỉ vì GraphQL supports errors array** không được dùng để bypass authentication semantics của Resource Server.

## 59. Ma trận 64 tình huống kiểm thử response error

| # | Tình huống | Kỳ vọng bắt buộc |
| --- | --- | --- |
| 1 | Không có Authorization header | 401 + Bearer challenge |
| 2 | Không có Bearer token nhưng có Basic header | Không tự authenticated Bearer |
| 3 | Bearer token malformed | 400/401 theo RFC/policy, không data |
| 4 | Hai Bearer token transport methods | `invalid_request` theo resolver |
| 5 | Token expired | 401 `invalid_token` |
| 6 | Token revoked | 401 `invalid_token` |
| 7 | Token unknown | 401 `invalid_token` |
| 8 | Token sai issuer | Deny, không lộ issuer nội bộ |
| 9 | Token sai audience | Deny theo API contract |
| 10 | AS HTTP 200 `active:false` | Không principal; không AS outage metric |
| 11 | AS HTTP 200 `active:true` đúng metadata | Continue scope/domain authorization |
| 12 | AS HTTP 200 thiếu `active` | Fail closed, protocol category |
| 13 | AS HTTP 200 `active:"true"` | Reject malformed |
| 14 | AS HTTP 200 malformed JSON | Không principal, internal alert |
| 15 | AS HTTP 401 caller secret sai | Không gắn `invalid_token` cho user một cách mù quáng |
| 16 | AS HTTP 403 caller policy | Fail closed, không forward AS body |
| 17 | AS HTTP 429 | Bounded retry/fail closed |
| 18 | AS HTTP 500 | Fail closed, no data |
| 19 | AS HTTP 503 | Fail closed, public dependency response policy |
| 20 | AS connect timeout | Không principal, latency bounded |
| 21 | AS read timeout | Không principal, no indefinite wait |
| 22 | AS TLS hostname mismatch | Reject trust, không bỏ TLS |
| 23 | Circuit breaker OPEN | No unverified principal |
| 24 | Bulkhead full | No unverified principal |
| 25 | Cached positive còn hiệu lực | Chỉ reuse theo freshness/revocation contract |
| 26 | Cached positive hết TTL | AS down => fail closed |
| 27 | Cached `active:true` quá `exp` | Không reuse |
| 28 | Negative cache `active:false` từ caller A | Không gán cho caller B ngoài policy |
| 29 | Valid read token gọi POST write | 403 `insufficient_scope` khi phù hợp |
| 30 | Valid token, scope đúng, wrong tenant | 403/404 theo policy |
| 31 | Valid token, wrong owner | 403/404 và không data |
| 32 | Valid machine token vào user-only endpoint | Deny principal-kind policy |
| 33 | CSRF token thiếu | Không dán nhãn OAuth scope failure sai |
| 34 | CORS OPTIONS failure | Không dán nhãn `invalid_token` sai |
| 35 | JSON payload invalid | 400/422 domain validation, không `invalid_request` Bearer |
| 36 | User vượt RS quota | 429 theo quota, không coi AS token invalid |
| 37 | AS quota `429` | Không forward client quota label mù quáng |
| 38 | Gateway AS timeout mapping | Không đổi 503 thành 401 token invalid |
| 39 | Gateway bỏ `WWW-Authenticate` trên 401 | Test phải phát hiện |
| 40 | Gateway biến 401 thành 302 login HTML | Không trên machine API trừ contract riêng |
| 41 | Gateway đổi 403 thành 200 error JSON | Test phải phát hiện |
| 42 | RFC 9457 body `status=401` nhưng HTTP 200 | Test fail |
| 43 | RFC 9457 body `status=503` nhưng HTTP 401 | Test fail |
| 44 | Problem type URI đổi theo message text | Test semantic stability |
| 45 | Body lộ raw bearer token | Test fail/redact |
| 46 | Body lộ AS Basic credential | Test fail |
| 47 | Body lộ username/email/sub | Test privacy policy |
| 48 | Header `error_description` có CRLF | Sanitize, no response splitting |
| 49 | Header missing realm vs required contract | Test header policy |
| 50 | Header duplicate Bearer challenge fields | Test syntax compatibility |
| 51 | Missing token challenge có internal error code | Test minimal-information policy |
| 52 | Insufficient scope challenge liệt kê private scopes | Enforce disclosure policy |
| 53 | 403 domain owner bị đánh nhãn `insufficient_scope` | Test source-aware classification |
| 54 | 404 masked owner vs nonexistent | Same public disclosure policy |
| 55 | Orders/Billing wrong-audience consistency | Both deny, correct resource policy |
| 56 | API version mới uses different error schema | Consumer contract detects |
| 57 | Multiple SecurityFilterChain ordering bug | Detect wrong handler/realm |
| 58 | Error response cache shared across Bearer tokens | Prevent cross-user leak |
| 59 | Client auto-refresh loop on AS 503 | Prevent |
| 60 | Client repeats payment POST on Retry-After | Idempotency required |
| 61 | WebFlux `onErrorResume` returns principal | Security test fail |
| 62 | DPoP missing proof with cached token | Reject, correct profile errors |
| 63 | Multi-tenant denial exposes hidden order existence | Privacy test fail |
| 64 | Valid token + authorized resource | 2xx, no accidental error mapping |

Một bộ test **chỉ kiểm HTTP status** chưa đủ. Với các ca quan trọng cần assert Bearer challenge, Problem Details body, absence of protected data, side effects, AS calls và internal error classification.

## 60. SLO và alerting cho error semantics

Một dashboard theo category có thể theo dõi:

```text
http_errors_total{api="orders", status="401", code="AUTH_INVALID_TOKEN"}
http_errors_total{api="orders", status="403", code="AUTH_INSUFFICIENT_SCOPE"}
http_errors_total{api="orders", status="503", code="AUTH_INTROSPECTION_UNAVAILABLE"}

oauth_introspection_results_total{result="active"}
oauth_introspection_results_total{result="inactive"}
oauth_introspection_failures_total{reason="caller_auth_401"}
oauth_introspection_failures_total{reason="timeout"}
oauth_introspection_failures_total{reason="http_503"}

oauth_introspection_latency_seconds_bucket{api="orders"}
oauth_introspection_retry_attempts_total{api="orders"}
```

Đây là **metric names minh họa**. Quan trọng:

- Spike `invalid_token` không nhất thiết do AS down.
- Spike `as_caller_auth_401` gợi ý secret rotation/config issue.
- Spike `timeout`/`503` gợi ý dependency outage.
- Spike `insufficient_scope` có thể do rollout endpoint scope policy.
- Spike domain `403/404` có thể là enumeration attempt hoặc policy change.
- 0 protected data responses khi token chưa được xác minh là invariant, không chỉ SLI.
- Không dùng raw token/sub/email làm labels.

Trong incident, correlation ID và internal categories giúp tìm nguyên nhân mà không lộ credential cho client.

## 61. Migration từ body lỗi cũ sang Problem Details

Một API cũ:

```http
HTTP/1.1 200 OK

{"success":false,"message":"invalid token"}
```

Muốn chuẩn hóa:

1. **Chốt taxonomy**: `invalid_token` vs `insufficient_scope` vs `as_unavailable`.
2. Ghi nhận tất cả consumers đang parse `success`/`message`/status.
3. Định nghĩa OpenAPI và Bearer challenge contract.
4. Chọn đường migration: API version mới hoặc compatibility window được công bố.
5. Cập nhật SDK/client xử lý HTTP status đúng, idempotent retry.
6. Nối Spring Security entry point/denied handler đúng.
7. Migrate `@ControllerAdvice` cho domain errors riêng.
8. Test gateway/proxy giữ header/status.
9. Canary rollout và metrics phân loại lỗi trước/sau.
10. Không cho phép fallback auth fail-open để giữ frontend cũ hoạt động.

**Đổi HTTP 200 sang 401/403 có thể là breaking change cho clients**, nhưng giữ sai semantics lâu dài cũng gây rủi ro lớn. Cần migration có kế hoạch, không giải bằng cách giữ cả hai status không nhất quán.

## 62. Checklist trước khi đưa vào production

### OAuth/Bearer protocol

- [ ] Missing token → 401 với `WWW-Authenticate: Bearer`.
- [ ] Token unusable/expired/revoked → deny; `invalid_token` theo contract.
- [ ] Malformed Bearer request → phân biệt `invalid_request`.
- [ ] Valid token thiếu scope → `403 insufficient_scope` khi phù hợp.
- [ ] Domain tenant/owner deny không bị coi là AS token invalid.
- [ ] `active:false` từ AS HTTP 200 là token rejection, không là AS outage.
- [ ] AS 401 caller credential được phân loại riêng.
- [ ] AS 429/5xx/timeout/TLS failure không tạo principal thành công.
- [ ] Header Bearer challenge không bị gateway/controller body writer làm mất.
- [ ] Không forward Basic challenge từ introspection AS tới OAuth client.

### HTTP body và privacy

- [ ] Nếu dùng RFC 9457, `Content-Type: application/problem+json` đúng.
- [ ] Body `status` khớp HTTP status.
- [ ] `type`/`code` ổn định; client không parse `detail`.
- [ ] `detail` không lộ raw token, secret, issuer endpoint, user/tenant/owner metadata.
- [ ] `instance` không phản chiếu query secrets.
- [ ] Error response nhạy cảm dùng cache controls phù hợp.
- [ ] Trace ID an toàn, có thể tìm internal logs, không làm credential.
- [ ] `404` conceal-existence policy có test và audit tách biệt.
- [ ] Không sử dụng `200 {"success":false}` cho Bearer auth failures.

### Spring và integration

- [ ] `BearerTokenAuthenticationEntryPoint` semantics được giữ khi custom.
- [ ] `BearerTokenAccessDeniedHandler` dùng đúng source permission.
- [ ] `@ControllerAdvice` không bị coi là thay thế filter-level OAuth errors.
- [ ] Có classifier upstream token-invalid vs AS unavailable.
- [ ] Nếu map AS outage sang 503, đã test ở actual filter boundary.
- [ ] Các `SecurityFilterChain`/`@Order`/`securityMatcher` đúng API.
- [ ] Servlet/WebFlux handler phù hợp stack thực tế.
- [ ] CSRF/CORS/domain validation errors không trộn OAuth codes.
- [ ] Gateway/proxy không thay status/header sai.
- [ ] Client SDK có bounded refresh/retry và safe POST handling.

### Tests và SRE

- [ ] Unit error taxonomy/HTTP mapping.
- [ ] WireMock AS `active:true/false`, caller 401, 429, 503, timeout, malformed.
- [ ] MockMvc raw Bearer kiểm full pipeline.
- [ ] Không dùng `opaqueToken()` để kết luận introspection đã chạy.
- [ ] Test 401/403 headers cùng JSON body, không chỉ status.
- [ ] Test tenant/owner/ACL, no side effects khi bị deny.
- [ ] Test privacy/redaction trên log, header, body, metrics.
- [ ] Contract tests với OpenAPI và SDK.
- [ ] Staging fault injection AS outage, rate limiting và gateway rewriting.
- [ ] Dashboard/alert phân biệt invalid token, insufficient scope, AS caller credentials và AS availability.

## 63. Câu hỏi tự kiểm tra

**1. Error nhất quán có phải mọi lỗi trả cùng một status không?**  
Không. Phải dùng status đúng **nguyên nhân** và giữ nghĩa ổn định.

**2. RFC nào định nghĩa `invalid_token`, `invalid_request`, `insufficient_scope`?**  
RFC 6750, Bearer Token Usage.

**3. Không có Bearer token thì challenge thế nào?**  
Thông thường `401` + `WWW-Authenticate: Bearer`, không nhất thiết có error code.

**4. Token revoked được AS trả bằng HTTP 200 có nghĩa hợp lệ không?**  
Không. `{"active":false}` là kết quả introspection thành công nhưng token unusable.

**5. AS trả HTTP 401 cho RS client secret sai có phải user token hết hạn không?**  
Không. Đây là lỗi caller authentication giữa RS và AS.

**6. Vì sao không luôn map AS timeout thành `invalid_token`?**  
Client có thể refresh/logout sai và gây refresh storm; không có bằng chứng token invalid.

**7. Khi nào nên trả `403 insufficient_scope`?**  
Khi có authenticated OAuth Bearer principal hợp lệ nhưng thiếu privileges cần thiết.

**8. Audience sai là thiếu scope không?**  
Không. Token sai recipient cần bị từ chối theo audience validation contract.

**9. Tại sao `WWW-Authenticate` quan trọng dù đã có JSON body?**  
Nó là Bearer HTTP protocol challenge, được RFC 6750 yêu cầu trong các protected authentication failures.

**10. RFC 9457 thêm gì?**  
Một JSON error format với `type`, `title`, `status`, `detail`, `instance` và extensions.

**11. `status` trong Problem Details có thể khác HTTP status line không?**  
Origin phải phát chúng đồng nhất nếu body có `status`.

**12. `error_description` nên chứa user email, token ID, secret không?**  
Không, tránh token-existence oracle và credential/PII disclosure.

**13. `@ControllerAdvice` có tự xử lý mọi Bearer filter errors không?**  
Không. Lỗi có thể xảy ra trước controller; cần authentication entry point/access-denied handler.

**14. Nếu thiếu scope nhưng request bị CSRF chặn trước, test `403` đã đủ chưa?**  
Chưa. Cần chứng minh denial thật sự đến từ scope check.

**15. Khi nào dùng `404` thay vì domain `403`?**  
Theo conceal-existence/anti-enumeration policy được xác định, nhất quán và audit riêng.

**16. AS `429` có nên forward ngay thành client `429` không?**  
Không mặc định; AS caller quota khác API client quota, cần policy mapping.

**17. Tại sao không tự retry mọi `503` POST?**  
Có thể lặp side effects; cần idempotency, deadline và retry budget.

**18. Một `opaqueToken()` MockMvc test có chứng minh RFC 7662 HTTP semantics không?**  
Không, nó inject Authentication, bỏ qua AS introspection.

**19. Test nào mạnh nhất cho error contract?**  
Mock AS HTTP responses và gửi raw Bearer qua filter/gateway, assert status, Bearer header, body, no data và reason telemetry.

**20. Quy tắc cốt lõi của response error nhất quán là gì?**  
**Phân biệt token không hợp lệ, không đủ quyền và hạ tầng không thể xác minh; giữ RFC Bearer headers, HTTP status và JSON body tương thích; không bao giờ fail open hoặc tiết lộ token/PII.**

## 64. Tài liệu tham khảo

- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): `WWW-Authenticate`, `invalid_request`, `invalid_token`, `insufficient_scope` và HTTP status recommendations.
- [RFC 6750 `3 — WWW-Authenticate](https://www.rfc-editor.org/rfc/rfc6750.html#section-3): Bearer challenge syntax và tham số.
- [RFC 6750 `3.1 — Bearer Error Codes](https://www.rfc-editor.org/rfc/rfc6750.html#section-3.1): lỗi request/token/scope.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): `active`, AS caller authorization, token state và errors.
- [RFC 7662 `2.2 — Introspection Response](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2): HTTP 200 với `active:false`.
- [RFC 7662 `2.3 — Introspection Error Response](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.3): AS trả HTTP 401 khi RS caller credentials sai.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html): JSON schema `type/title/status/detail/instance` và security considerations.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): HTTP status, `WWW-Authenticate`, `Retry-After`.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700.html): audience restriction, token confidentiality, replay.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449.html): sender-constrained token và DPoP challenge/nonce errors.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication](https://www.rfc-editor.org/rfc/rfc8705.html): certificate-bound access tokens.
- [Spring Security — Servlet OAuth2 Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/): Bearer authentication entry point/filter flow.
- [Spring Security — Servlet Opaque Token Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `OpaqueTokenAuthenticationProvider` và introspection.
- [Spring Security — BearerTokenAuthenticationEntryPoint Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/BearerTokenAuthenticationEntryPoint.html): Bearer challenge behavior.
- [Spring Security — BearerTokenAccessDeniedHandler Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/access/BearerTokenAccessDeniedHandler.html): insufficient scope semantics.
- [Spring Framework — Error Responses](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-rest-exceptions.html): `ProblemDetail`, `ErrorResponse`, `ResponseEntityExceptionHandler`.
- [Spring Security — MockMvc OAuth2 Tests](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `opaqueToken()` test support và giới hạn.
- [OWASP REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): input/authentication/error hardening.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): deny by default, domain/tenant owner authorization.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): PII/credential redaction trong logs.

> **Ghi nhớ:** **Response error nhất quán cho opaque token phải tách rõ ba sự thật:** (1) **token không usable**: theo RFC 7662, AS có thể trả HTTP 200 `active:false` và RS thường trả `401 invalid_token`; (2) **token đã xác thực nhưng thiếu quyền**: thường `403 insufficient_scope` hoặc `403/404` theo domain ACL; (3) **RS không thể xác minh vì AS lỗi/timeout/credential sai**: fail closed, không nói dối client rằng token revoked. Giữ `WWW-Authenticate: Bearer` theo RFC 6750, dùng `application/problem+json` theo RFC 9457 nếu cần body, luôn đồng nhất HTTP status và body `status`. Spring Security cần entry point/access denied handler **ở security filter boundary**, không chỉ `@ControllerAdvice`; API Gateway và SDK không được xóa challenge, refresh loop hay retry non-idempotent requests bừa bãi. **Không có error response nào được tạo principal có quyền khi bằng chứng token không đủ, và không error message nào được lộ bearer token hoặc dữ liệu nhạy cảm.**


