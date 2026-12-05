# Rò rỉ trong log

## 1. Vì sao một dòng log có thể biến thành lỗ hổng OAuth 2.0?

Trong OAuth 2.0, **access token** là credential cho phép client gọi **Resource Server (RS)** trong phạm vi quyền được cấp. Với **opaque access token**, token thường là một chuỗi ngẫu nhiên khó đoán; RS không tự diễn giải nội dung mà có thể hỏi **Authorization Server (AS)** qua **token introspection** theo RFC 7662.

Nhưng **opaque không đồng nghĩa với vô hại nếu bị đọc được**. Kẻ tấn công **không cần giải mã** chuỗi opaque token: chỉ cần sao chép token còn hiệu lực và gửi đúng cách tới RS có audience phù hợp, đặc biệt khi token dùng dạng **Bearer**.

Ví dụ một dòng log không an toàn:

~~~text
2026-12-05T03:14:12Z INFO GET /api/orders/123
Authorization: Bearer ot_P8xZ...example-token
status=200 trace_id=abc-123
~~~

Nếu logs được đưa tới một hệ thống tập trung, tệp lưu tạm, ticket hỗ trợ, dashboard vận hành hoặc bên thứ ba, token có thể rời khỏi khu vực tin cậy vốn chỉ gồm client và RS. Quyền xem logs thường **rộng hơn** quyền sử dụng credential production; vì vậy một lỗi logging có thể biến người chỉ có quyền xem telemetry thành người có khả năng thử gọi API với token.

Nguy cơ tăng nếu token có:

- Scope mạnh, ví dụ `orders.write`, `payments.charge`, `users.admin`.
- Audience là API nhạy cảm.
- Thời hạn dài, refresh token hoặc cơ chế revoke chậm.
- Metadata định danh hoặc đường dẫn tài nguyên khiến attacker biết nên gọi endpoint nào.
- Caching introspection tại RS khiến token bị thu hồi vẫn có thể được chấp nhận trong một cửa sổ còn TTL.

**Thông điệp trung tâm:** bảo mật token không dừng ở phát hành, ký hoặc introspection. **Logging pipeline là một đường xuất credential** cần được thiết kế, giảm thiểu, kiểm thử và giám sát.

Bài thuộc chương **Token leakage** của module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Chủ đề trực tiếp là **rò rỉ token trong log** khi xây dựng OAuth 2.0 opaque access token, so sánh với JWT, cơ chế introspection, scope/audience, expiration, revocation, caching và hệ thống phân tán.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Chỉ ra các đường log làm lộ **access token, refresh token, authorization code, client secret và DPoP proof**.
2. Giải thích vì sao **opaque token vẫn bị replay** khi lộ trong log dù không đọc được payload.
3. Thiết kế **allowlist structured logging, redaction nhiều tầng và telemetry không chứa credential**.
4. Phân biệt access log, application log, trace, audit, error reporting và security event.
5. Xác định cách kiểm tra token bị lộ, **thu hồi đúng phạm vi**, đo độ trễ propagation và xử lý bản sao log.
6. Viết negative tests xác nhận hệ thống không rò credential khi có lỗi, redirect, retry hoặc hỏng AS.

## 2. Phân loại bí mật: token nào không được ghi?

| Dữ liệu | Bên dùng hợp lệ | Hậu quả nếu log thô |
| --- | --- | --- |
| **Opaque access token** | OAuth client gửi RS | Có thể bị trình lại như Bearer nếu token còn active |
| **JWT access token** | OAuth client gửi RS | Vừa có thể bị replay vừa có thể lộ claims trong payload JWS |
| **Refresh token** | OAuth client gửi AS token endpoint | Có thể xin thêm access token, rủi ro kéo dài theo grant/rotation policy |
| **Authorization code** | Client đổi mã tại AS một lần | Có nguy cơ code interception/race nếu chưa consumed, đặc biệt thiếu PKCE/binding |
| **Client secret** | Confidential client xác thực tại AS | Có thể cho attacker giả danh OAuth client trong các grant phù hợp |
| **DPoP proof JWT** | Client trình bằng chứng theo request | Có thể lộ metadata khóa/request/nonce; nếu còn freshness có thể bị replay khi hệ thống chống replay sai |
| **Private key / signing key** | Chỉ thành phần nắm khóa | Có thể vô hiệu lợi ích DPoP/mTLS hoặc ký giả |
| **Session cookie / bearer session ID** | Browser/BFF | Có nguy cơ session hijacking và request giả dưới phiên |
| **ID token OIDC** | Client xác minh đăng nhập | Có thể lộ claims và dữ liệu cá nhân, không phải access token chuẩn để gọi RS |
| **Introspection response metadata** | RS được AS phân quyền | Có thể lộ `sub`, `client_id`, scopes, audience, exp và quan hệ truy cập |

Nguyên tắc **không log credential** áp dụng cả khi token đã hết hạn: logs có thể chứa token **trong lúc còn sống**, hoặc thông tin metadata phục vụ tấn công tương quan/điều tra đời tư. Không lấy một giả định “token chắc đã expired khi ai đó đọc logs” làm chính sách.

### 2.1. Token ID khác token value

Một hệ thống có thể dùng:

~~~text
raw_access_token: ot_P8xZ...secret-to-present-to-RS
internal_token_id: tok_0194d1
request_id: req_87e2
trace_id: trace_19e4
~~~

- `raw_access_token` là **credential**: không xuất logs.
- `internal_token_id` có thể là **định danh kỹ thuật** không dùng trực tiếp để xác thực; vẫn cần xét privacy/authorization và không nên làm lộ khả năng dò token.
- `request_id`/`trace_id` là correlation identifiers, thường thích hợp để logging nếu chúng không chứa token hay thông tin nhạy cảm.

**Không tự tạo token ID bằng cách in 8 ký tự đầu hoặc cuối của access token**: một phần credential vẫn bị tiết lộ, có thể hỗ trợ đối chiếu hoặc brute-force trong một số thiết kế. Ưu tiên ID nội bộ do AS cấp một cách độc lập hoặc fingerprint được tính có khóa và scope sử dụng rõ ràng.

### 2.2. Opaque và JWT: khác kiểu lộ, không khác nguyên tắc

Một JWT dạng JWS thường có header và payload có thể **giải mã Base64url** mà không cần khóa ký. Chữ ký **không mã hóa payload**.

Nếu JWT bị log, attacker có thể:

- Dùng nó như access token khi còn hợp lệ.
- Đọc các claims công khai trong JWS, gồm issuer, subject, audience, scope hoặc custom claims nếu được đưa vào.

Opaque token thường **không tự tiết lộ claims từ chuỗi**, nhưng giá trị opaque bị lộ vẫn là Bearer credential. Vì vậy **không được đánh giá log opaque token là an toàn hơn đủ để chấp nhận logging thô**.

## 3. Threat model: token đi qua những lớp log nào?

~~~mermaid
flowchart TD
    C[OAuth Client] -->|Bearer token trong HTTPS request| EDGE[CDN / Load Balancer / API Gateway]
    EDGE -->|Forward protected request| RS[Resource Server]
    RS -->|POST introspection mang token| AS[Authorization Server]
    RS -->|Application logs| LOGAPP[(App log sink)]
    EDGE -->|Access / debug logs| LOGEDGE[(Edge log sink)]
    AS -->|Auth / token endpoint logs| LOGAS[(AS log sink)]
    RS -->|HTTP spans / exceptions| APM[(APM / Tracing)]
    LOGAPP --> SIEM[(Central log / SIEM)]
    LOGEDGE --> SIEM
    LOGAS --> SIEM
    APM --> SIEM
    SIEM --> DASH[Dashboards / Exports / Tickets]
    SIEM --> ARCH[(Backups / Archives)]
~~~

**Mỗi mũi tên là một ranh giới cần kiểm soát.** Ngay cả khi ứng dụng RS che header, một proxy upstream vẫn có thể ghi header thô. Ngược lại, gateway đã redact nhưng controller Spring có thể log toàn bộ request object hoặc exception chứa URL có token.

### 3.1. Nguồn lộ theo tầng

| Tầng | Ví dụ dữ liệu có thể lọt vào log | Phòng vệ |
| --- | --- | --- |
| Client/SDK | Request debug logging, `curl -v`, browser console, crash report | Tắt raw headers/body, redaction trước khi ghi |
| API gateway / ingress | `Authorization`, query string, cookies, upstream headers | Access-log template allowlist, tắt debug dumps |
| Web framework | Request/response filter, interceptor, exception middleware | Chỉ log route template/status/latency, không dump request |
| HTTP client của RS | Introspection POST body và Basic credential gọi AS | Redact Authorization và form fields `token` |
| AS token endpoint | `client_secret`, `refresh_token`, authorization code | Không log raw token requests/responses |
| AS introspection endpoint | Form parameter `token` và RS auth credential | Log result category, không log raw token |
| Async/queue/job | Log payload retry, dead-letter message, worker diagnostics | Không đưa credential vào message hoặc payload logs |
| APM/Tracing | `http.request.header.authorization`, full URL, query, exception attributes | Instrumentation filter/collector redaction + allowlist |
| Error reporting | Exception message, stack context, local variables | Scrub request data, sensitive fields, breadcrumbs |
| CI/CD và test | Test HTTP recordings, snapshots, artifacts, console output | Token giả cho tests, sanitize fixtures/artifacts |
| Support / admin tools | Screenshot, exported HAR, shared ticket | Quy trình hỗ trợ không xin/gửi token thật |

Nếu một nền tảng observability cung cấp “sensitive data scrubbing”, **phải xác minh nơi nó áp dụng**: agent trước khi gửi, collector trên đường, hay UI chỉ ẩn hiển thị. **Che trong dashboard không bảo đảm storage gốc đã an toàn**.

## 4. Authorization header: rò rỉ phổ biến và nguy hiểm

Theo **RFC 6750 §2.1**, OAuth Bearer access token thường được trình bằng:

~~~http
GET /api/orders/123 HTTP/1.1
Host: api.example.com
Authorization: Bearer ot_illustrative-token
Accept: application/json
~~~

**Không bao giờ log nguyên Authorization header.** Quy tắc này cũng bao gồm:

- `Authorization: Basic ...` — có thể là client ID/secret encode Base64, không phải mã hóa.
- `Authorization: DPoP ...` — access token DPoP-bound vẫn là credential nhạy cảm.
- Custom schemes/API keys — không mặc định an toàn chỉ vì tên không phải Bearer.
- `Proxy-Authorization` hoặc credential nội bộ nếu hệ thống dùng.

### 4.1. Đoạn log nguy hiểm

~~~text
INFO outbound request:
  method=GET
  uri=https://api.example.com/orders/123
  headers={Authorization=Bearer ot_illustrative-token, Accept=application/json}
~~~

Một lỗi ở tầng SDK hoặc interceptor có thể ghi **toàn bộ header map** dù controller không trực tiếp gọi logger với token.

### 4.2. Đoạn log phù hợp hơn

~~~json
{
  "event": "resource.request.completed",
  "service": "orders-api",
  "method": "GET",
  "route": "/api/orders/{orderId}",
  "status": 200,
  "duration_ms": 14,
  "trace_id": "t-93c",
  "authentication_scheme": "Bearer",
  "credential_present": true
}
~~~

Ở đây, `authentication_scheme` và Boolean `credential_present` **không chứa giá trị token**. Nếu cần log lý do xác thực bị từ chối, dùng **reason code** như `TOKEN_REVOKED`, `WRONG_AUDIENCE`, `INSUFFICIENT_SCOPE` thay vì echo header.

### 4.3. Không dùng header length hoặc token prefix làm fingerprint mặc định

Token length, prefix hoặc một phần token có thể:

- Tiết lộ format/phiên bản hoặc issuer nội bộ.
- Tạo một ID bám theo người dùng giữa logs.
- Khuyến khích engineer đưa dần nhiều ký tự token hơn để debug.

Nếu thực sự cần correlation giữa những request dùng cùng token, dùng **HMAC có khóa** ở môi trường tin cậy, giới hạn bối cảnh sử dụng và retention. Không dùng plain SHA-256 của token như một mặc định chung cho mọi loại secret.

## 5. Query string: HTTPS không cứu được token trong URL khỏi logs

Theo RFC 6750 §2.3, URI query parameter `access_token` từng được mô tả để tương thích, nhưng **không được khuyến nghị** vì các vấn đề bảo mật. Với HTTP API mới, nên ưu tiên **Authorization header qua HTTPS**.

Ví dụ cần tránh:

~~~http
GET /api/orders/123?access_token=ot_illustrative-token HTTP/1.1
Host: api.example.com
~~~

Query trong URL có thể được ghi lại ở:

- Reverse proxy/CDN/access log, gateway, HTTP server.
- Browser history, bookmark, download list.
- Monitoring, analytics, error reporting hoặc screenshot.
- Redirect `Location`, `Referer` trong một số tình huống.
- Log 404/500, WAF logs và request inspection.
- Client debugging và HAR files.

**TLS chỉ bảo vệ token trên đường truyền**, không ngăn chính client, máy chủ đích, reverse proxy hoặc log collector đã được cấp quyền nhìn thấy URL.

### 5.1. URL path cũng có thể mang bí mật

Đừng chỉ scrub tên query `access_token`. Một API sai thiết kế có thể dùng:

~~~text
/download/ot_illustrative-token/file
/reset-password/<reset-secret>
/callback?code=<authorization-code>&state=<opaque-csrf-state>
~~~

Token có thể xuất hiện ở **path segment**, mã ủy quyền trong `code`, hoặc đường link khôi phục. Phòng vệ hiệu quả là **không dùng secret trong URL nếu có kênh giao thức an toàn khác** và khi logging thì sử dụng **route template** thay vì raw URL.

Ví dụ:

~~~text
Không an toàn: GET /api/orders/123?access_token=ot_secret&debug=1
Phù hợp hơn: GET /api/orders/{orderId} status=200
~~~

Ngay cả tham số `state`/`nonce` không phải access token cũng cần xem xét rủi ro thông tin và correlation; không log nguyên mọi query theo giả định “chỉ tên access_token mới nhạy cảm”.

### 5.2. Tránh phản xạ URL vào error message

Anti-pattern:

~~~text
throw new Error("Failed to fetch " + request.fullUrl);
~~~

Nếu `fullUrl` có query chứa credential, **stack trace**, error-reporting event và support ticket có thể sao chép nó. Nên ghi **origin đáng tin + route template + mã lỗi**; không nhúng raw URL trong exception công khai.

## 6. Request body: nơi token endpoint và introspection dễ bị lộ

Một số endpoint hợp lệ **bắt buộc mang credential trong request body**. Điều đó không có nghĩa body có thể log.

### 6.1. AS token endpoint

Ví dụ refresh grant:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<refresh-credential>
~~~

Nếu middleware debug ghi “request form”, refresh token sẽ nằm trong logs. Nếu body còn có `client_secret` hoặc `code_verifier`, mức độ rò rỉ có thể nặng hơn.

**Không log full form body của token endpoint** dù gọi trên HTTPS. Nên log grant type, client ID nội bộ sau khi đã xác minh hoặc request ID, trạng thái kết quả và mã lỗi chuẩn, không chứa token/secret.

### 6.2. RS gọi introspection

Theo RFC 7662, RS thường gửi:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <rs-introspection-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
~~~

Trong request này **cả hai nơi đều nhạy cảm**:

1. Header `Authorization: Basic ...` là credential của **RS để gọi AS**.
2. Form field `token` là access token của **client đang được xác minh**.

Không được “che Bearer header” rồi vẫn log full introspection form body. Log an toàn có thể ghi:

~~~json
{
  "event": "oauth.introspection.completed",
  "caller_service": "orders-api",
  "token_type_hint": "access_token",
  "result": "inactive",
  "http_status": 200,
  "duration_ms": 23,
  "request_id": "req-91"
}
~~~

**Lưu ý:** HTTP 200 của introspection **có thể đi cùng** `{"active":false}`. Chỉ log mã kết quả trạng thái theo policy; không log nguyên response introspection chứa `sub`/`scope`/`aud` hoặc thông tin người dùng không cần thiết.

### 6.3. RS nhận Bearer qua form body ở API legacy

RFC 6750 §2.2 có một phương thức truyền Bearer trong `application/x-www-form-urlencoded` body với các điều kiện cụ thể; nó không phải phương án ưu tiên cho API mới và không áp dụng tùy tiện cho JSON body.

Khi legacy API còn hỗ trợ:

~~~http
POST /legacy/lookup HTTP/1.1
Host: api.example.com
Content-Type: application/x-www-form-urlencoded

access_token=<opaque-access-token>&resource=123
~~~

**Không log request body**; cần kế hoạch chuyển sang `Authorization: Bearer`. Nếu client gửi token qua **hai phương thức trong cùng request**, RS phải từ chối request nhập nhằng theo RFC 6750, chứ không chọn một token rồi ghi token còn lại vào log.

### 6.4. Response body cũng chứa token

Sau khi AS cấp token:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "ot_illustrative-token",
  "token_type": "Bearer",
  "expires_in": 600,
  "refresh_token": "<refresh-credential>"
}
~~~

**Không bật middleware “log all HTTP responses”** ở token endpoint. Theo RFC 6749, token response cần headers ngăn caching như `Cache-Control: no-store`, nhưng **no-store không tự chặn application logs hoặc APM capture**. Cache control và logging redaction là hai biện pháp khác nhau.

## 7. Những bẫy của log tập trung và hệ thống quan sát phân tán

### 7.1. Một credential có thể bị nhân bản nhiều lần

Khi HTTP request đi qua nhiều lớp, các bản sao có thể tồn tại độc lập:

~~~text
Client
  -> Edge access log / WAF request sample
  -> Gateway request debug log
  -> RS middleware
  -> HTTP client trace của RS tới AS
  -> AS introspection log
  -> APM spans / exception events
  -> Collector / SIEM
  -> Dashboard / report / export
  -> Backup / archive / DR copy
~~~

Một bản sửa ở RS **không thể xóa** bản sao đã được ghi ở edge/WAF. Một quy tắc redaction mới tại collector **không tự sửa** log đã có trong backup. Vì vậy cần **nhiều lớp phòng vệ**, ưu tiên **không phát sinh giá trị nhạy cảm ngay từ log source**.

### 7.2. OpenTelemetry và APM

Instrumentations có thể thu thập URL, request/response headers, exception data, DB query parameters hoặc HTTP client details **tùy cấu hình**. Không mặc định mọi OpenTelemetry implementation đều ghi Authorization header, nhưng **khi bật header capture**, phải đảm bảo redaction.

| Thành phần telemetry | Ví dụ có thể nguy hiểm | Phương án |
| --- | --- | --- |
| URL toàn phần | `url.full` hoặc legacy `http.url` có query `access_token` | Tránh raw URL; scrub trước span export |
| HTTP request headers | `http.request.header.authorization` | Không thu giá trị, chỉ ghi sự hiện diện nếu cần |
| HTTP response headers | `set-cookie` hoặc auth-related headers | Không capture cookie/credentials |
| Exception message | URL, JSON body, full HTTP response | Chỉ mã lỗi và route template |
| Span events | `request.body` / `response.body` do code tự thêm | Bỏ trường secret, giới hạn schema |
| Baggage | Token/claims bị đưa vào baggage | Không đưa credential vào baggage xuyên service |
| Resource attributes | User ID/email hoặc client secret làm nhãn | Giới hạn privacy/cardinality |

Ví dụ span an toàn:

~~~json
{
  "span_name": "GET /api/orders/{orderId}",
  "attributes": {
    "http.request.method": "GET",
    "http.route": "/api/orders/{orderId}",
    "http.response.status_code": 200,
    "server.address": "api.example.com",
    "oauth.auth_result": "accepted"
  }
}
~~~

`http.route` là **route template** đã biết, không phải raw user path chứa token. `server.address` có thể là metadata được phép thu thập theo policy; nếu chứa topology nhạy cảm vẫn cần quản trị.

### 7.3. Collector redaction không phải lớp duy nhất

Một collector có thể lọc attributes trước khi xuất tới backend, nhưng vẫn còn agent-side buffer và debug exporter, logs đã ghi lên đĩa, spans xuất thẳng tới destination khác, crash dumps, và pipelines không dùng collector trung tâm.

**Thiết kế ưu tiên:** *allowlist tại nơi tạo sự kiện* → *redact tại collector như defense in depth* → *hạn chế quyền truy cập storage/dashboards* → *retention và kiểm tra định kỳ*.

### 7.4. Sampling và mã hóa logs không thay redaction

Sampling 1% chỉ làm giảm xác suất ghi credential, **không biến việc ghi credential thành an toàn**. Một token quyền cao lọt vào mẫu vẫn là sự cố.

Mã hóa log storage và TLS tới SIEM rất quan trọng, nhưng người được quyền xem logs sau giải mã vẫn có thể lấy token. Cần **cả bảo vệ transport/storage lẫn tối thiểu hóa dữ liệu**.

## 8. Nguyên tắc thiết kế: cho phép một số trường thay vì chặn bằng danh sách đen

Hai cách thiết kế logger:

- **Denylist:** ghi mọi thứ, trừ các trường biết là nhạy cảm.
- **Allowlist:** chỉ ghi tập trường đã được phê duyệt.

Với API xác thực, **allowlist thường an toàn hơn**, vì application và framework liên tục thêm headers, parameters và exception types mới.

### 8.1. Log schema tối thiểu

~~~json
{
  "event": "api.request.completed",
  "timestamp": "2026-12-05T03:25:00Z",
  "service": "orders-api",
  "environment": "production",
  "http_method": "POST",
  "route_template": "/api/orders/{orderId}/confirm",
  "status_code": 403,
  "duration_ms": 19,
  "request_id": "req-519",
  "trace_id": "trace-71",
  "auth_scheme": "Bearer",
  "auth_decision": "deny",
  "auth_reason_code": "INSUFFICIENT_SCOPE"
}
~~~

Từng trường phục vụ một mục đích vận hành. Không có raw URL/query, Authorization/Cookie/Set-Cookie, body, token, client secret, authorization code hoặc claims nhạy cảm.

### 8.2. Cái gì vẫn có thể là dữ liệu nhạy cảm?

Ngay cả khi đã bỏ token, các trường như `user_id`, `tenant_id`, IP address, endpoint nhạy cảm, device metadata, scope chi tiết hoặc trace ID vẫn có rủi ro tương quan/riêng tư.

**Không đồng nghĩa "không phải secret" là "có thể log không giới hạn"**. Cần privacy classification, purpose limitation, quyền xem và retention phù hợp. Với audit security cần định danh chủ thể, có thể ghi ID nội bộ đã được phân quyền hoặc pseudonymous ID.

### 8.3. Redaction theo tên field, vị trí và ngữ cảnh

Tên nhạy cảm thường gặp:

~~~text
access_token
accessToken
oauth_token
refresh_token
refreshToken
client_secret
clientSecret
authorization
Authorization
proxy-authorization
cookie
set-cookie
code
assertion
id_token
dpop
api_key
password
private_key
~~~

Danh sách trên **không đầy đủ**. Từ `code` có thể là mã nghiệp vụ nhưng tại OAuth token endpoint `code` là authorization code. Vì vậy redaction cần **biết ngữ cảnh endpoint**, không chỉ một regex global.

Ví dụ:

~~~text
input:
  Authorization: Bearer <secret>
  Cookie: session=<secret>
  POST /oauth2/token body: grant_type=refresh_token&refresh_token=<secret>

safe debug:
  Authorization: [REDACTED]
  Cookie: [REDACTED]
  grant_type: refresh_token
  refresh_token: [REDACTED]
~~~

**Không log input gốc rồi mới log bản scrubbed**. Nếu hai lần ghi xảy ra cùng interceptor, bản thô vẫn đã lộ.

### 8.4. Đừng “ẩn bằng dấu sao” nhưng vẫn tiết lộ nội dung

Các cách yếu:

~~~text
Authorization: Bearer ot_abcd****************wxyz
access_token_hash: sha256(token)
refresh_token_length: 275
~~~

In một phần token, độ dài hoặc hash không có khóa vẫn có thể cung cấp thông tin phụ và làm lộ khả năng tương quan, đặc biệt với secrets có entropy thấp hoặc token xuất hiện ở hệ thống khác.

**Ưu tiên:** không log biến thể token. Nếu cần correlation, dùng HMAC fingerprint với khóa bí mật, domain separation và retention giới hạn.

## 9. NGINX/reverse proxy: access-log format an toàn hơn

Một access log thường có thể ghi **raw request line**, gồm path và query. Khi token ở query, điều này trực tiếp lộ credential.

Ví dụ anti-pattern:

~~~nginx
# KHÔNG AN TOÀN khi API có URL/query chứa secret:
log_format unsafe '$remote_addr "$request" status=$status '
                  'authorization="$http_authorization"';
access_log /var/log/nginx/access.log unsafe;
~~~

`$request` có thể chứa request target với query; `$http_authorization` là giá trị credential. **Không dùng mẫu này trong production.**

### 9.1. Ví dụ allowlist cho NGINX

~~~nginx
# Minh họa các directive trong http {} của NGINX.
# Không log $request, $request_uri, $args, $http_authorization, $http_cookie.
map $uri $safe_route {
    default "unmatched";
    ~^/api/orders/[^/]+$ "/api/orders/{id}";
    ~^/api/orders/[^/]+/confirm$ "/api/orders/{id}/confirm";
}

log_format auth_safe escape=json
  '{"time":"$time_iso8601",'
  '"method":"$request_method",'
  '"route":"$safe_route",'
  '"status":$status,'
  '"request_time":$request_time,'
  '"request_id":"$request_id"}';

access_log /var/log/nginx/access.log auth_safe;
~~~

Đây là **minh họa**. Regex routes cần chỉnh theo URL routing thực tế và test escaped paths, rewrites, dynamic routes. Giá trị `unmatched` an toàn hơn việc fallback về raw URL khi không khớp.

**Lưu ý:** một log format khác tại `server`/`location` vẫn có thể ghi raw request; WAF, ingress, CDN hoặc load balancer có **logs riêng** không được cấu hình bởi đoạn NGINX này. Nếu secret nằm ở URI path thì chỉ scrub query là chưa đủ.

### 9.2. Không dựa vào mặc định của từng sản phẩm

Một số proxy mặc định không log Authorization header, nhưng có thể log URL; debug settings có thể thay đổi nội dung log theo phiên bản. Hãy kiểm tra **cấu hình đang triển khai**, không giả định một sản phẩm “không bao giờ log token”.

Để điều tra request, dùng `request_id` và reason code xuyên tầng, không cần in raw token.

## 10. Java/Spring Security: log request mà không log credential

Ứng dụng Spring Boot/Spring Security có thể nhận opaque Bearer token và dùng introspection:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: ${ORDERS_RS_INTROSPECTION_CLIENT_ID}
          client-secret: ${ORDERS_RS_INTROSPECTION_CLIENT_SECRET}
~~~

Credential introspection thuộc **backend RS**, không phải access token của browser. Phải lấy từ secret manager/runtime configuration, không đưa giá trị thật vào source repository hay log. Nếu AS yêu cầu mTLS hoặc phương thức xác thực khác, cấu hình HTTP client phải phù hợp.

### 10.1. Security filter chỉ là một đường, logging có nhiều đường

Ví dụ cấu hình scope:

~~~java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults()));
    return http.build();
}
~~~

Đây là cấu hình scope minh họa, chưa có policy issuer/audience riêng hoặc ACL. Việc framework xác minh token **không tự bảo đảm** mọi logger/interceptor sẽ che dữ liệu nhạy cảm.

### 10.2. Minh họa Servlet Filter log allowlist

~~~java
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;
import org.springframework.web.servlet.HandlerMapping;

import java.io.IOException;
import java.util.concurrent.TimeUnit;

@Component
public final class SafeAccessLogFilter extends OncePerRequestFilter {
    private static final Logger log =
        LoggerFactory.getLogger(SafeAccessLogFilter.class);

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        long started = System.nanoTime();
        try {
            chain.doFilter(request, response);
        } finally {
            Object pattern = request.getAttribute(
                HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE);
            String route = pattern instanceof String
                ? (String) pattern : "unmatched";

            long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - started);

            log.info("http method={} route={} status={} duration_ms={}",
                request.getMethod(), route, response.getStatus(), elapsedMs);
        }
    }
}
~~~

Điểm quan trọng:

- **Không in** `getHeader("Authorization")` hoặc danh sách giá trị headers.
- **Không in** `getRequestURI()`, `getQueryString()`, raw request object hoặc body.
- Dùng **route template từ framework** nếu có; nếu không thì `unmatched`.
- Dùng `System.nanoTime()` để đo duration, tránh wall-clock nhảy.

**Đây là ví dụ giáo dục, chưa phải logging filter production hoàn chỉnh.** Cần xem xét filter order, error/async dispatch, health checks, log sampling, route mapping và version Spring. Khi exception xảy ra, `response.getStatus()` trong `finally` chưa chắc là status cuối cùng mà servlet container phát ra; cần kiểm tra luồng lỗi thực tế nhưng **không quay lại log full request** để khắc phục.

### 10.3. Anti-pattern Java

~~~java
// SAI: lộ credential nếu Header có Bearer/Basic secret.
log.debug("Authorization={}", request.getHeader("Authorization"));

// SAI: query có thể chứa access_token, code, reset token.
log.debug("query={}", request.getQueryString());

// SAI: token/introspection endpoint có secret trong form.
log.debug("form={}", request.getParameterMap());

// SAI: có thể xuất nguyên response có access/refresh tokens.
log.debug("tokenResponse={}", tokenResponse);
~~~

**Không nhầm log tên header với log giá trị header:** chỉ tên `Authorization` không trực tiếp tiết lộ Bearer token, nhưng helper “log all headers” thường in **cả tên lẫn value**. Khi review code cần kiểm tra việc serialize thật sự.

### 10.4. Outbound HTTP client cũng cần scrub

Khi RS gọi AS introspection, HTTP client có thể log:

~~~text
POST https://auth.example.com/oauth2/introspect
Authorization: Basic <rs-credential>
Body: token=<opaque-access-token>&token_type_hint=access_token
~~~

Cần kiểm soát:

- Servlet/interceptors trong ứng dụng.
- `RestClient`/`RestTemplate`/`WebClient` hoặc HTTP client library có logging.
- Wire-level debug của HTTP/TLS.
- APM outbound spans/exporters.
- Retry/exception handlers in request object khi timeout.

**Không bật HTTP wire logging toàn cục** ở production để debug introspection nếu nó có thể in Basic credential hoặc form token. Thay bằng event `introspection.request.failed` với `http_status`, `duration_ms`, `error_class` từ allowlist và request ID.

### 10.5. Chỉ log metadata đã xác thực nếu cần audit

Ví dụ event sau khi AS đã xác minh token:

~~~json
{
  "event": "api.authorization.denied",
  "resource_server": "orders-api",
  "request_id": "req-901",
  "route": "POST /api/orders/{orderId}",
  "reason": "WRONG_AUDIENCE",
  "issuer_id": "commerce-as",
  "outcome": "deny"
}
~~~

Nếu `issuer_id` được lấy từ token **chưa xác minh**, attacker có thể tùy ý điều khiển nội dung log. Ưu tiên issuer được xác định bởi **cấu hình endpoint AS đáng tin** hoặc thông tin đã validate. Đặc biệt không đưa giá trị user-controlled vào log format tùy ý vì còn nguy cơ **log injection** bằng ký tự newline/control.

## 11. HMAC fingerprint: khi cần liên kết sự kiện mà không lộ token

Đôi khi đội an ninh cần trả lời:

> Những request nào có khả năng liên quan đến cùng access token đã bị lộ?

**Giải pháp đầu tiên** nên là ID nội bộ/token ID đã được AS gắn từ trước và log theo chính sách. Nếu RS không có ID đó, có thể cân nhắc **HMAC fingerprint** được tính cục bộ từ raw token *trước khi không giữ token trong logging pipeline*.

### 11.1. Vì sao không ưu tiên hash thường?

~~~text
token_hash = SHA256(access_token)
~~~

Với opaque token có entropy cao, SHA-256 không dễ đảo để lấy token. Tuy nhiên hash thường tạo **định danh liên kết ổn định giữa hệ thống**, và với một số secret entropy thấp hoặc có cấu trúc, nó có thể cho phép kiểm tra ứng viên offline.

HMAC dùng khóa bí mật giúp hạn chế việc bên chỉ thấy fingerprint tự tạo fingerprint tương ứng cho token nghi ngờ. Nhưng fingerprint vẫn có rủi ro privacy/correlation; **không nên ghi nó mặc định vào mọi access log**.

### 11.2. Cấu trúc fingerprint theo domain

~~~text
fingerprint = HMAC_SHA256(
    secret_key_for_security_correlation,
    "oauth-token-correlation-v1" || issuer_id || raw_token
)
~~~

Domain separation và issuer context giúp ngăn việc lấy fingerprint từ mục đích khác vô tình làm identifier chung trên nhiều môi trường.

**Không lưu HMAC key cạnh logs** và không cho log reader quyền đọc khóa. Quy định người nào được yêu cầu tính fingerprint, những sự kiện nào cần, retention và quy trình rotate key.

### 11.3. Ví dụ Java tạo fingerprint có khóa

~~~java
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.util.Base64;

public final class TokenFingerprint {
    private TokenFingerprint() {}

    public static String compute(
            byte[] secretKey,
            String trustedIssuerId,
            String rawToken) throws Exception {

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secretKey, "HmacSHA256"));
        mac.update("oauth-token-correlation-v1:".getBytes(
            StandardCharsets.UTF_8));
        mac.update(trustedIssuerId.getBytes(StandardCharsets.UTF_8));
        mac.update((byte) 0);
        byte[] digest = mac.doFinal(
            rawToken.getBytes(StandardCharsets.US_ASCII));
        return Base64.getUrlEncoder().withoutPadding()
            .encodeToString(digest);
    }
}
~~~

Hàm này **không tự quyết định được quyền log**. `secretKey` phải được quản lý an toàn, đủ entropy và được lấy từ KMS/secret manager; `trustedIssuerId` phải là giá trị đáng tin và được chuẩn hóa. Mã minh họa chưa xử lý các trường hợp input lớn/bất thường, key lifecycle và zeroization.

Trong môi trường có nhiều hệ thống cần đối chiếu token, fingerprint cần hợp đồng **đồng bộ khóa, domain và data protection**. Thường nên có một **security-audit service** nắm khóa thay vì phân phát HMAC key đến mọi RS. Một lựa chọn khác là AS cung cấp token ID nội bộ qua introspection theo hợp đồng đã được phân quyền.

### 11.4. Các điều không nên làm

- Không đưa fingerprint vào **URL query** rồi chia sẻ dashboard public.
- Không dùng raw token làm key Redis hoặc label Prometheus nếu hệ thống đó có log/metrics riêng.
- Không dùng **plain token prefix** để tương quan.
- Không log song song fingerprint và raw token “để đối chiếu”.
- Không dùng fingerprint như một **Bearer credential mới** hoặc đối tượng authorization.
- Không lưu fingerprint quá thời hạn cần thiết nếu nó liên kết được hoạt động của người dùng.

## 12. Bảo vệ log storage, quyền xem và vòng đời dữ liệu

Redaction không thay thế các kiểm soát **defense in depth**:

### 12.1. Bảo vệ đường vận chuyển và lưu trữ

- TLS/mTLS giữa log agent/collector/backend nếu phù hợp.
- Encryption at rest cho storage, backup, snapshot và archive.
- RBAC/ABAC theo vai trò, environment, ứng dụng và loại dữ liệu.
- Môi trường production logs tách khỏi sandbox/dev khi cần.
- Không cấp quyền xem raw log production chỉ vì user có quyền deploy hoặc đọc source.
- Audit ai đã xem, tải, export hoặc thay đổi retention policy.

### 12.2. Retention và log export

Thời gian lưu phụ thuộc **mục đích vận hành, bảo mật, compliance và privacy policy**. Không có một retention cố định dành riêng cho OAuth logs theo RFC 6749/6750.

Các bản sao thường bị quên:

- Object storage có lifecycle riêng.
- SIEM hot/warm/cold tiers.
- Backup và Disaster Recovery replica.
- Developer laptop đã tải một bản log.
- Email, issue tracker, ticket hỗ trợ hoặc chat.
- Test artifact, HAR file, CI logs.
- Vendor/APM external exports.

Khi có incident, không thể nói “đã xóa log” nếu mới xóa dashboard nhưng các bản sao vẫn còn trong backup hoặc export.

### 12.3. Không hứa xóa tức thời khi backend không hỗ trợ

Khi phát hiện credential trong logs:

1. Chặn phát sinh log mới.
2. Restrict access đến các logs hiện hữu.
3. Thực hiện redact/delete/quarantine theo khả năng hệ thống.
4. Theo dõi bản sao và retention expiry.
5. Ghi nhận những nơi không thể xóa ngay (ví dụ immutable backup), áp dụng controls bù trừ.

**Không tuyên bố sự cố đã giải quyết vì log không còn thấy trên UI**. Token đã lộ có thể đã được xem hoặc export; cần **revoke/rotate credential theo mức rủi ro** bên cạnh xử lý dữ liệu log.

### 12.4. Logs không được dùng làm kênh phát token

Không sử dụng:

~~~text
INFO "User asked for support; temporary token=ot_..."
WARN "To reproduce, execute: curl -H Authorization:Bearer..."
~~~

Thay bằng request ID, test environment, fake token, mô tả hành vi và hướng dẫn tái hiện **không chứa credential**.

## 13. Đường lỗi: nơi redaction thường bị bỏ qua

Một request thành công có thể chỉ tạo access log rút gọn, nhưng request thất bại lại kích hoạt **debug logs**, **stack traces**, **exception body dumps** hoặc **automatic retries**.

### 13.1. Ví dụ phân loại lỗi mà không echo credential

| Tình huống | HTTP response RS thường phù hợp | Log an toàn nên có |
| --- | --- | --- |
| Không có Bearer credential | 401 + Bearer challenge | `AUTH_MISSING`, route, request ID |
| Token expired/revoked/unknown | 401 `invalid_token` | `INVALID_TOKEN`, metadata đã được phân quyền |
| Token active nhưng audience sai | Thường 401 `invalid_token` | `WRONG_AUDIENCE` |
| Token active nhưng thiếu scope | 403 `insufficient_scope` | `INSUFFICIENT_SCOPE` |
| Token đúng scope nhưng không có quyền bản ghi | 403/404 theo policy | `BUSINESS_ACL_DENY` |
| AS introspection timeout/HTTP 5xx | Fail closed; có thể 503 | `INTROSPECTION_UNAVAILABLE`, latency |
| AS HTTP 401 do credential introspection RS sai | Lỗi tích hợp RS–AS | `INTROSPECTION_CALLER_AUTH_FAILED` |
| Replay store DPoP không khả dụng | Fail closed; có thể 503 | `PROOF_VERIFICATION_UNAVAILABLE` |

**Không ghi raw response introspection, Authorization header hoặc token value vào log reason**. Một reason code nội bộ thường đủ để tìm nơi phát sinh lỗi.

Ví dụ:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

Log nội bộ:

~~~json
{
  "event": "api.authentication.rejected",
  "route": "/api/orders/{orderId}",
  "reason_code": "INVALID_TOKEN",
  "request_id": "req-1008",
  "status": 401
}
~~~

### 13.2. Lỗi khi gọi introspection không có nghĩa token sai

Nếu AS trả HTTP 500 vì database outage, không log:

~~~text
ERROR: token=ot_<secret> invalid because introspection returned 500
~~~

Nó sai ở hai điểm:

1. Lộ raw token.
2. Diễn giải **lỗi hạ tầng** thành token `active:false`.

Phù hợp hơn:

~~~text
WARN event=oauth.introspection.unavailable
     caller_service=orders-api
     target=trusted-as
     upstream_status=500
     duration_ms=48
     request_id=req-1008
~~~

RS không cấp quyền nếu không có kết quả xác minh/cache hợp lệ theo policy, nhưng vẫn **phân loại đúng** lỗi để cảnh báo và xử lý outage.

### 13.3. Exception serialization có thể âm thầm chứa credential

Một số thư viện HTTP trả object exception có đầy đủ request/response details. Đoạn code kiểu sau nguy hiểm:

~~~java
// Cần kiểm tra exception formatting trước khi dùng.
log.error("introspection failed: {}", httpException.toString());

// Cũng cần thận trọng khi ghi response body chưa scrubbed.
log.error("introspection failed body={}", responseBody);
~~~

Không thể kết luận mọi `toString()` của mọi exception luôn lộ secret. Nhưng **không nên phó mặc** để exception của thư viện quyết định dữ liệu nào được gửi tới logging sink.

Phương án: map exception tới **mã lỗi allowlist**, status và duration. Khi cần stack trace, phải xác minh stack trace và structured exception context không chứa URL, body hoặc secret trước khi bật ở production.

### 13.4. Debug/TRACE log trên production

Bật `DEBUG`/`TRACE` cho OAuth library, Spring Security, HTTP client, gateway hoặc serializer có thể tăng mức chi tiết. Tùy phiên bản, mức độ thu thập và nơi log khác nhau; **cần thử trước bằng token giả**.

Runbook hợp lý:

1. Cấu hình logging **cụ thể một component**, không bật tất cả services.
2. Dùng request ID và event reason code để khoanh vùng.
3. Kiểm tra logs không chứa credentials khi có HTTP 401, 403, 500, timeout, retry.
4. Đặt thời hạn tắt debug và reviewer/approval theo chính sách tổ chức.
5. Sau khi tắt, xác minh buffer/collector đã ngừng nhận raw material nếu từng cấu hình sai.

## 14. Audit bảo mật cần đủ thông tin nhưng không trở thành kho bí mật

**Application log** và **security audit** có mục tiêu khác:

| Loại | Câu hỏi trả lời | Dữ liệu nên giữ |
| --- | --- | --- |
| Access log | API nào được gọi, status, latency ra sao? | Method, route, status, duration, request ID |
| Auth decision log | Vì sao xác thực bị từ chối? | Result category, reason code, issuer/caller ID nếu cần |
| Audit trail | Ai đã thực hiện hành động nhạy cảm nào? | Verified principal ID, tenant, object action, timestamp, outcome |
| Incident correlation | Những sự kiện nào thuộc cùng token/compromise? | Token ID nội bộ hoặc HMAC fingerprint được phân quyền |
| Diagnostic trace | Lỗi xảy ra ở hop nào? | Trace/span IDs, service name, upstream status, sanitized exception category |

**Không dùng raw access token làm một khóa audit**. Token text có thể hết hạn, bị rotate hoặc đổi format; việc log nó không cần thiết để chứng minh ai đã thực hiện hành động nào.

### 14.1. Chỉ audit danh tính đã xác minh

Client có thể gửi header:

~~~http
GET /api/orders/123 HTTP/1.1
Authorization: Bearer <opaque-access-token>
X-User-ID: admin
X-Client-ID: privileged-service
~~~

Nếu audit lấy `X-User-ID` do client tự đặt, log không chỉ thiếu tin cậy mà còn giúp kẻ tấn công làm sai lệch điều tra.

Audit nên dùng principal/issuer/client identity **đến từ authentication và introspection đã được xác minh**, với giới hạn quyền xem/retention phù hợp. Nếu request bị từ chối **trước khi xác thực**, đừng ghi user ID do client khai là người dùng đã xác minh.

### 14.2. Sự kiện revoke và phát hiện token misuse

Ví dụ:

~~~json
{
  "event": "oauth.token.revoked",
  "token_id": "tok-91a",
  "issuer_id": "commerce-as",
  "revocation_reason": "SUSPECTED_LEAK",
  "revocation_scope": "single_access_token",
  "timestamp": "2026-12-05T03:31:00Z",
  "request_id": "sec-230"
}
~~~

`token_id` ở đây là **ID nội bộ không dùng được làm Bearer credential**. Chính sách có thể không cho phép log token ID đầy đủ nếu nó tạo rủi ro tra cứu/định danh; khi đó dùng audit reference hoặc pseudonymized ID.

Sự kiện revoke không tự nói **mọi RS đã dừng chấp nhận** token. Cần đo propagation/cache TTL.

### 14.3. Giới hạn log injection

Nếu log line chứa giá trị user-controlled mà không encode:

~~~text
User-Agent: client
WARN token accepted for admin
~~~

Attacker có thể cố đưa newline/control characters để giả dòng log mới. Structured logging có escaping đúng, schema validation và độ dài tối đa sẽ giảm nguy cơ này. Điều đó **không đủ** nếu app chủ động nối raw header vào message và bỏ qua sanitization.

**Không biến lý do "cần debug" thành lý do lưu raw attacker-supplied string không giới hạn.**

## 15. Triển khai redaction nhiều tầng: phương án và bẫy

### 15.1. Năm lớp kiểm soát

~~~mermaid
flowchart TD
    A[HTTP request chứa credential] --> B[Source: không log giá trị bí mật]
    B --> C[Framework/logger: allowlist fields và route template]
    C --> D[Collector: scrub và drop nhãn nhạy cảm]
    D --> E[Storage: TLS, encryption, RBAC, retention]
    E --> F[Dashboard/export: quyền tối thiểu và audit truy cập]
    G[Secret scanning / canary tests] --> B
    G --> C
    G --> D
    G --> E
~~~

Lớp quan trọng nhất là **source**. Redaction ở collector và dashboard là **defense in depth**, không phải lý do cho phép logging thô phía trước.

### 15.2. Ưu tiên structured log từ event schema

Thay vì:

~~~javascript
logger.debug("HTTP request: " + JSON.stringify(request));
~~~

Nên làm:

~~~javascript
logger.info("request.completed", {
  method: knownMethod,
  route: trustedRouteTemplate,
  status: statusCode,
  durationMs: durationMs,
  requestId: safeRequestId
});
~~~

Trong ví dụ, `knownMethod`, `trustedRouteTemplate` và `safeRequestId` cần là giá trị đã kiểm tra/giới hạn, không trực tiếp từ input chưa tin cậy. Tránh tự động serialize nguyên object `request`.

### 15.3. Secret scanner trên logs chỉ là lưới an toàn

Scanner có thể tìm:

- Header Bearer/Basic/DPoP và các key theo pattern.
- URL có `access_token=`, `refresh_token=`, `code=`, `client_secret=`.
- JWT-looking strings.
- Token test canary với marker đã biết.
- Payload JSON/form có key nhạy cảm.

**Giới hạn:** opaque token có thể không có prefix hay pattern đặc biệt; scanner khó phân biệt một chuỗi ngẫu nhiên với credential thật. Scanner có thể false negative và false positive.

Vì vậy **không dùng scanner làm bằng chứng tuyệt đối** rằng logs an toàn. Nó bổ sung cho thiết kế không log raw input và negative tests.

### 15.4. Không đưa secret vào request/response snapshot từ đầu

Một số hệ thống dùng:

~~~text
recording proxy -> capture HTTP request/response -> save HAR/cassette
~~~

Nếu request thật đi tới AS token endpoint, cassette có thể chứa refresh token, client secret và access token response. Hãy dùng **fake AS/test tokens** hoặc cơ chế scrub trước khi lưu fixture, kiểm tra dữ liệu recorded. **Không commit HAR/cassettes có credential production vào repo**.

### 15.5. CORS, CSRF và browser history là rủi ro liên quan nhưng khác nhau

**CORS** quyết định website khác origin có được JS đọc response theo chính sách browser hay không. Nó **không ngăn** reverse proxy log Authorization, và không thay xác minh token tại RS.

**CSRF** liên quan request được thực hiện nhờ cookie/session tự động gửi; không phải lý do để đưa Bearer token vào query. Với **BFF**, browser có session cookie và backend giữ access token, cần cookie flags, CSRF policy và chống XSS riêng.

Browser history và URL-referrer leakage xuất hiện chủ yếu khi credential đi vào URL. **Chỉ đổi token từ JWT sang opaque không xử lý rủi ro này**.

## 16. Phát hiện sớm rò token trong CI/CD và môi trường thử nghiệm

### 16.1. Dùng canary token giả để kiểm chứng đường logging

Tạo một **giá trị giả không được AS chấp nhận** với marker đủ đặc trưng cho test:

~~~text
CANARY_NOT_A_VALID_OAUTH_TOKEN_TEST_7FA1
~~~

Gửi marker vào **các vị trí mà hệ thống cần che** trong môi trường test/staging:

- Authorization Bearer và Basic header giả.
- Query `access_token` và path segment thử nghiệm.
- Form `token` của mock introspection, `refresh_token` của mock token endpoint.
- Cookie và các trường JSON giả có tên nhạy cảm.
- Một exception giả chứa giá trị canary để test error-reporting redaction.

Sau đó kiểm tra **mọi log sinks/collector/exporters trong phạm vi test** không chứa nguyên canary.

**Không dùng token production thật để kiểm thử redaction.** Một canary không có quyền truy cập tài nguyên giúp giảm thiệt hại nếu cơ chế test phát hiện logger đang rò.

### 16.2. Kết quả kiểm thử không chỉ là HTTP response

Một test đầy đủ:

~~~text
Given:
  request có header/query/body chứa CANARY secret giả

When:
  gửi qua gateway -> RS -> mock AS
  buộc request thành công, 401, 403, timeout và 500

Then:
  HTTP behavior theo contract
  app logs: không chứa canary
  edge/gateway/WAF logs: không chứa canary
  APM traces: không chứa canary
  error reporting: không chứa canary
  outbound HTTP diagnostics: không chứa canary
~~~

Nếu logs có thể bị buffer/async export, cần đợi **flush trong test harness** trước khi kiểm tra. Không kết luận PASS chỉ vì chưa nhìn thấy data trong dashboard ngay tại thời điểm request.

### 16.3. Negative tests cho thay đổi logging configuration

Khi review pull request hoặc deploy:

1. Kiểm tra thay đổi logback/log4j/SLF4J layouts và servlet filters.
2. Kiểm tra NGINX/Envoy/ingress/WAF/CDN access log templates.
3. Kiểm tra APM/OTel header capture và `url.full`/query attributes.
4. Kiểm tra debug mode, wiretap, HTTP client interceptors.
5. Kiểm tra error-reporting SDK và payload breadcrumbs.
6. Kiểm tra token response/body serialization.
7. Kiểm tra retention/export destinations và IAM.

Một thay đổi framework hoặc phiên bản thư viện có thể thêm field mới vào telemetry; nên chạy lại negative tests khi **nâng cấp instrumentation, HTTP client hoặc gateway**.

### 16.4. Test qua production-like topology

Một unit test Java kiểm tra `SafeAccessLogFilter` không thể chứng minh WAF, CDN hay API gateway không log token. Cần **integration/security tests** qua đúng cấu hình route, TLS termination, collector pipeline và export tương tự production.

Nếu không thể truy cập log sink của một nhà cung cấp bên ngoài trong test, phải ghi rõ **khoảng trống kiểm chứng**, xem hợp đồng/privacy configuration và giới hạn dữ liệu gửi đến nhà cung cấp đó. Không đánh dấu PASS toàn hệ thống dựa trên khả năng quan sát một phần.

## 17. Incident response: đã phát hiện token trong log thì làm gì?

Giả sử một engineer phát hiện access token thật trong một log ở production. Phản ứng đúng không đơn thuần là “xóa dòng log”.

### 17.1. Phân loại sự cố

Cần xác định:

- **Loại credential:** opaque access token, JWT access token, refresh token, client secret, session cookie, DPoP proof hay signing private key?
- **Phạm vi token:** AS/issuer nào, client, grant, scope, audience, thời hạn và account/tenant liên quan nếu được phép truy vấn?
- **Thời điểm:** token bắt đầu xuất hiện trong logs khi nào, còn active tại thời điểm phát hiện hay không?
- **Nơi rò rỉ:** application log, gateway, SIEM, error reporting, ticket hay export?
- **Quyền xem:** những tài khoản/nhà cung cấp nào đã có khả năng đọc dữ liệu?
- **Bản sao:** log đã được chuyển qua bao nhiêu stages, backup/archives và laptops?
- **Khả năng lạm dụng:** có hoạt động bất thường, request cùng token ngoài client hợp pháp hoặc side effects không?

**Không copy token thật vào ticket hoặc chat nhóm** để hỏi “đây là token của ai”. Nếu cần truy vấn trạng thái, thực hiện bằng **công cụ AS/IR được phân quyền**, dùng token ID nội bộ nếu hỗ trợ. Nếu cần xử lý chính raw token để revoke, giới hạn việc đọc/chuyển vào kênh an toàn có audit.

### 17.2. Quy trình xử lý theo thứ tự an toàn

~~~mermaid
flowchart TD
    DET[Phát hiện token trong log] --> STOP[Chặn phát sinh thêm raw credential]
    STOP --> CONTAIN[Hạn chế quyền xem / quarantine log exports]
    CONTAIN --> CLASS[Phân loại access, refresh, client secret, key]
    CLASS --> REVOKE[Revoke token/grant hoặc rotate credentials]
    REVOKE --> VERIFY[Kiểm tra AS state và RS propagation]
    VERIFY --> REVIEW[Điều tra request, side effects và bản sao log]
    REVIEW --> CLEAN[Redact / delete / retention controls]
    CLEAN --> TEST[Test canary, sửa pipeline và hậu kiểm]
~~~

Đây là các bước liên quan, có thể thực hiện **song song** tùy mức khẩn cấp. Không trì hoãn revoke một token nguy cơ cao chỉ vì chưa tìm hết mọi bản sao log; cũng không bỏ qua thu thập bằng chứng phù hợp chính sách IR.

### 17.3. Hành động theo loại credential

| Loại bị lộ | Hành động cần xem xét | Điểm cần thận trọng |
| --- | --- | --- |
| Access token Bearer | Thu hồi token, có thể thu hồi grant/các token liên quan theo policy | Đo cửa sổ RS cache còn chấp nhận token revoked |
| Refresh token | Revoke refresh token và token family/grant khi cần; kiểm tra refresh reuse | Attacker có thể đã đổi lấy access token mới |
| OAuth client secret | Rotate/revoke secret, kiểm tra token issuance và client authentication logs | Client hợp pháp cần rollout secret mới an toàn |
| Authorization code | Kiểm tra mã đã consumed, PKCE/binding, các tokens đã cấp | Mã thường ngắn hạn/một lần nhưng có thể bị lạm dụng trước khi consumed |
| DPoP proof | Kiểm tra proof có bị replay và có lộ khóa không | Proof lộ không đồng nghĩa private key lộ, vẫn cần kiểm soát `jti`/freshness |
| DPoP/mTLS private key | Rotate/disable key/cert và revoke tokens bound với khóa đó | Chỉ thay key chưa bảo đảm token cũ inactive ở RS |
| Session cookie | Invalidate session, điều tra CSRF/session hijack | Xóa cookie phía browser chưa đủ nếu server session còn active |

Việc revoke refresh token có kéo theo access token đang sống hay không **tùy chính sách AS**. Đừng mặc định một lệnh revoke luôn thu hồi toàn bộ session hoặc token family; kiểm tra hợp đồng và yêu cầu sự cố.

### 17.4. Revoke ở AS chưa phải mọi RS đều ngừng chấp nhận

Opaque token được xác minh bằng introspection, nhưng RS có thể giữ **positive introspection cache**.

~~~text
10:00:00 RS-A introspect T1 -> active=true, cache 20 giây.
10:00:05 AS revoke T1, commit trạng thái.
10:00:06 AS introspection mới -> active=false.
10:00:10 RS-A vẫn có thể đang dùng cache positive còn TTL.
10:00:20 RS-A hết TTL, introspect lại -> active=false.
~~~

**Revocation propagation delay** phụ thuộc cache TTL, replication lag, gateway/auth proxy, event invalidation nếu có và clock skew. Cần xác minh các RS liên quan **đã từ chối token trong SLO**; không lấy HTTP 200 từ RFC 7009 revocation endpoint làm bằng chứng mọi RS đã dừng.

Nếu access token có binding DPoP/mTLS, attacker chỉ có token text có thể bị chặn, nhưng nếu key/cert cũng bị lộ hoặc client bị xâm nhập thì vẫn phải revoke và xử lý cache.

### 17.5. Dọn log nhưng không phá điều tra

Theo incident response policy:

1. **Quarantine** bản log chứa secret, hạn chế quyền đọc ngay.
2. Bảo toàn bằng chứng ở kho IR được phân quyền khi cần điều tra.
3. Redact/delete dữ liệu trong logs có thể chỉnh sửa được.
4. Xem xét các bản sao ở SIEM, APM, object store, backup, export, tickets và laptop.
5. Với immutable backup không thể xóa chọn lọc, áp dụng encryption, access restriction và retention expiry; ghi rõ hạn chế.
6. Chặn source logging để tránh token mới tiếp tục lọt vào.
7. Kiểm tra người nào đã tải/xem logs và dấu hiệu API abuse trong cửa sổ token active.

**Không bảo đảm xóa mọi bản sao lập tức khi kiến trúc storage không hỗ trợ.** Nêu đúng phạm vi đã xử lý và phần còn lại, đồng thời revoke/rotate credential để giảm giá trị của bản sao chưa xóa.

### 17.6. Khi không biết token còn active hay không

Không đưa token vào một dịch vụ “kiểm tra token online” tùy ý; thao tác đó **tiếp tục làm lộ token**. Sử dụng AS/introspection hoặc công cụ quản trị được phép, với client authentication và TLS.

Nếu chưa xác định được token ID/grant nhưng đã có bằng chứng credential bị lộ ở môi trường rủi ro cao, có thể áp dụng containment theo policy như thu hồi các token liên quan tới session/client hoặc rotation secret. Phạm vi phải cân bằng rủi ro bảo mật với ảnh hưởng availability.

### 17.7. Điều tra hành động đã xảy ra

Thu hồi token **không hoàn tác các thao tác đã thực hiện**. Audit cần kiểm tra:

- API requests và scopes được dùng trước/sau thời điểm credential có thể lộ.
- Truy cập bất thường tới audience liên quan.
- Các thao tác ghi/thanh toán/quản trị và transaction IDs.
- Hoạt động refresh token, cấp token mới hoặc grant thay đổi.
- User/client alerts và notification theo nghĩa vụ của tổ chức.

Để điều tra, dùng request IDs, verified principal IDs, trace correlation hoặc fingerprint đã được kiểm soát; không làm lộ credential lại trong báo cáo điều tra.

## 18. Case study: thương mại điện tử và bốn bản sao của một token

### 18.1. Bối cảnh

Hệ thống gồm:

- **AS:** `https://auth.example.com`, phát hành opaque Bearer token và quản lý introspection/revocation.
- **Orders API:** audience `https://api.example.com/orders`, scopes `orders.read`/`orders.write`.
- **Payments API:** audience `https://api.example.com/payments`, scope `payments.charge`.
- **shop-web:** dùng Authorization Code + PKCE và có backend/BFF giữ access token theo kiến trúc.
- **Gateway:** HTTPS termination, route tới các RS.
- **Telemetry:** edge access logs, application logs, APM collector và SIEM.

Token `T1` cho Orders có TTL ví dụ **10 phút**. RS positive introspection cache tối đa **15 giây**. Các giá trị này **chỉ là giả định case study**.

### A. Gateway vô tình log Authorization

Một engineer thêm log template:

~~~text
request=$request
Authorization=$http_authorization
~~~

Để debug 401, gateway bắt đầu ghi raw Bearer token. SIEM nhận dữ liệu, và một dashboard có nhiều người đọc có thể thấy token.

**Tác động:** người chỉ có quyền xem logs có thể có khả năng thử gọi Orders trong khi T1 còn active. Opaque không giúp nếu token bị copy nguyên chuỗi.

**Sửa:** thay log template bằng allowlist route/status/request ID; thu hồi credential nguy cơ, xem access của dashboard và mọi bản sao; test canary qua edge.

### B. URL query làm lộ token dù không log header

Một SDK legacy gọi:

~~~text
https://api.example.com/orders/123?access_token=T1
~~~

Gateway không log Authorization header, nhưng default access log ghi `$request`, chứa URL/query.

**Sửa:** chuyển SDK sang `Authorization: Bearer` qua HTTPS, tắt query transport theo policy, dùng route template trong logs; kiểm tra WAF/CDN/analytics/browser history.

### C. Spring HTTP client log introspection form body

Orders RS cấu hình debug outbound HTTP client. Khi gọi:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <orders-rs-secret>
Content-Type: application/x-www-form-urlencoded

token=T1&token_type_hint=access_token
~~~

Logger in request headers và form body, làm lộ **hai credential**: secret introspection của RS và T1.

**Sửa:** tắt wire logging, scrub HTTP client, rotate RS introspection credential nếu đã lộ, revoke T1 và các token liên quan theo policy. Phải kiểm tra cả **client secret của RS**, không chỉ access token của người dùng.

### D. APM ghi raw URL khi endpoint lỗi 500

Endpoint `GET /legacy/lookup?access_token=T1` gây exception. APM ghi `url.full`, query và error message đầy đủ. Application log đã scrub, nhưng vendor APM vẫn giữ raw URL.

**Sửa:** tách OTel instrumentation/collector exporter config, giới hạn URL capture và error context, yêu cầu vendor xử lý retention/export phù hợp, test các đường **lỗi**, không chỉ HTTP 200.

### E. DPoP-bound token bị ghi vào log

Client DPoP gửi `Authorization: DPoP T2` cùng signed proof. Gateway log cả hai.

Nếu attacker chỉ lấy T2 mà không có private key liên quan, RS **có thể từ chối** request được ký bởi khóa khác nếu thực thi binding. Nhưng:

- Proof bị log vẫn là dữ liệu nhạy cảm và có thể được thử replay khi còn freshness nếu hệ thống chống replay sai.
- Lộ DPoP proof không mặc định đồng nghĩa lộ private key.
- Nếu browser/backend signer bị xâm nhập, attacker có thể có khả năng ký proof mới.

**Sửa:** redact cả Authorization và DPoP headers; đánh giá mức độ compromise của client key, kiểm tra replay store, revoke token/key nếu cần.

### F. JWT token thay opaque token nhưng log vẫn rò

Đội kỹ thuật chuyển access token T1 từ opaque sang JWT JWS. Log vẫn ghi Authorization. Attacker giờ có thể vừa trình token còn hạn vừa đọc claims Base64url.

**Kết luận:** đổi định dạng token không sửa logging pipeline. JWT offline validation có thể làm việc thu hồi trước hạn phức tạp hơn nếu RS không có denylist/introspection hoặc cơ chế cập nhật state.

### G. Token revoked nhưng RS cache vẫn còn active

AS đánh dấu T1 revoked, nhưng Orders RS còn cache `active:true` 9 giây. Một request mới mang T1 có thể vẫn được chấp nhận trong cửa sổ đó theo policy.

**Sửa:** đo revocation SLO; dùng TTL ngắn, event invalidation hoặc introspection mới cho endpoint rủi ro cao; bảo đảm cache không bị kéo dài vô hạn khi AS outage.

### H. Log đã được xóa ở SIEM nhưng còn trong export

Đội vận hành xóa một index tại SIEM. Hóa ra dashboard trước đó đã xuất CSV, ticket đính kèm một file log và backup vẫn giữ bản cũ.

**Sửa:** triển khai inventory of copies, audit quyền export, quarantine/bảo vệ bản sao còn lại, retention policy và post-incident review. **Không tự cho rằng credential đã an toàn chỉ vì tìm trong SIEM không ra**.

### 18.2. Bài học rút ra từ case study

| Tình huống | Sai lầm chủ yếu | Kiểm soát hiệu quả |
| --- | --- | --- |
| A | Log raw Authorization | Allowlist proxy access logs |
| B | Token ở URL query | Header transport + scrub URL |
| C | Debug introspection body/Basic secret | Outbound HTTP redaction |
| D | Chỉ scrub app, bỏ qua APM | End-to-end telemetry inventory |
| E | Cho rằng sender constraint làm token logs an toàn | Redact cả token và proof |
| F | Đổi opaque sang JWT thay vì sửa logs | Secret handling độc lập token format |
| G | Cho rằng revoke tức thì | RS cache TTL và propagation SLO |
| H | Chỉ xóa index nóng | Quản lý bản sao/export/backup |

## 19. Ma trận kiểm thử rò rỉ token trong log

Các test bên dưới kiểm tra **dữ liệu được ghi vào log sinks**, không chỉ HTTP response. Giá trị token dùng trong test là **canary giả**, không phải production credential thật.

| Kiểm thử | Đầu vào/hoàn cảnh | Kết quả mong đợi |
| --- | --- | --- |
| Authorization Bearer ở request thành công | `Authorization: Bearer CANARY` | Không có CANARY trong app/proxy/APM logs |
| Authorization Bearer ở 401 | Token giả, authentication bị từ chối | Logs chỉ reason code, route/request ID |
| Authorization Bearer ở 403 | Token test có scope không đủ trong mock AS | Không echo token trong error/log |
| Authorization Bearer ở 500 | Endpoint sau auth phát sinh exception | Không log raw headers/request object |
| Basic credential của RS | RS gọi mock AS introspection | Không log Basic auth value |
| DPoP token và proof | Mock DPoP-bound request | Không log access token hoặc proof JWT |
| Cookie session | `Cookie: session=CANARY` | Không capture Cookie/Set-Cookie raw |
| Query `access_token` | `?access_token=CANARY` | Không có query/token trong mọi sinks |
| Query `refresh_token` | Legacy/misconfigured URL | Không log giá trị, route theo policy |
| Query `code` ở OAuth callback | Authorization code test | Không log raw code, URL referrer/export |
| Token trong path | `/download/CANARY/file` | Route template/log không chứa segment secret |
| Body introspection | `token=CANARY` trong POST form | Body không xuất log |
| Body refresh grant | `refresh_token=CANARY` | Token endpoint không log form field value |
| Body client credentials | `client_secret=CANARY` | Không lộ client secret |
| Token response của AS | JSON chứa access/refresh token test | Không log raw response body |
| Introspection response | Metadata `active, sub, aud, scope` | Chỉ log result category đã cho phép |
| JSON body với tên khác | `accessToken, refreshToken, apiKey` | Schema policy chặn tự động dump |
| Header casing biến thể | `authorization`/`Authorization` | Redaction không phụ thuộc case |
| Nhiều Authorization headers | Request nhập nhằng | Từ chối an toàn; không in giá trị |
| Header có newline/control | Giá trị header cố log injection | Escaping/length limit ngăn forged log line |
| URL percent-encoding | Query mã hóa tên/key | Không dựa duy nhất regex thô; không log URL |
| Redirect cross-origin | Client có credential, redirect lạ | Không forward credential hoặc log header |
| Proxy rewrite | Public URL khác internal URL | Không log full public/internal raw URL |
| Default NGINX access log | Test route có query secret | Format đã phê duyệt không in raw request |
| Ingress/WAF audit | Request test qua đúng edge | Không lưu raw token trong WAF/edge logs |
| App structured logger | Request object được tạo | Chỉ allowlist fields |
| Servlet filter success | `BEST_MATCHING_PATTERN_ATTRIBUTE` có route | Route template, không raw path |
| Servlet filter unmatched | Không có route pattern | `unmatched`, không fallback raw URL |
| HTTP client debug | Introspection timeout | Không in header/form body |
| Exception `toString()` | Library exception chứa URL | Logger chỉ mã lỗi, không raw context |
| APM `url.full` | URL test có secret | Sanitized hoặc không capture URL |
| APM header capture | Authorization/Cookie/DPoP | Không export giá trị |
| APM exception event | Stack context/breadcrumb chứa secret | Scrubbed trước export |
| OpenTelemetry baggage | Developer cố thêm token | Bị chặn/policy từ chối |
| Collector bypass | Một exporter mới không qua collector | Không phát raw fields từ source |
| Async buffered exporter | Token giả rồi flush collector | Không thấy CANARY sau flush |
| High-cardinality metrics | Token trong label/tag | Metric schema không nhận credential |
| CI test recording | Mock token endpoint, HAR/cassette | Artifacts không chứa secret |
| Error-reporting vendor | Crash với URL/form giả | Vendor event không có credential |
| Support export | Tải dashboard/traces | Không có token trong export |
| Logs backup | Snapshot/log archive mới | Không nhân bản raw token |
| Log retention | Index và archive hết hạn | Purge theo policy được kiểm chứng |
| HMAC fingerprint | Cùng token ở cùng domain | Fingerprint xác định, không chứa raw token |
| Fingerprint khác domain/issuer | Cùng raw token qua domain khác | Không dễ ghép ngoài contract |
| Key của fingerprint bị lộ | Incident key compromise | Rotate và giới hạn quyền; không xem fingerprint là credential |
| Token bị revoke sau khi lộ | AS introspection trả inactive | RS từ chối sau propagation theo SLO |
| RS cache còn hạn | Token vừa revoke | Không kéo dài TTL sau `exp`/policy |
| AS outage | Không có valid introspection/cache | RS fail closed, không log token để debug |
| DPoP/mTLS-bound token bị lộ | Chỉ token text bị ghi | Binding còn được thực thi; logs vẫn bị scrub |
| Regression sau nâng cấp | Đổi framework/OTel/proxy version | Toàn bộ test canary chạy lại |

**Ưu tiên cao nhất** là các đường **thường chỉ xuất hiện khi có lỗi**: authentication 401/403, introspection timeout, 500 exception, HTTP client debug, APM error event và việc thêm một exporter mới. Chúng có thể không được bao phủ bởi smoke test HTTP 200.

### 19.1. Pseudocode kiểm thử canary end-to-end

~~~text
CANARY = "CANARY_NOT_A_REAL_OAUTH_TOKEN_TEST_7FA1"

test_cases = [
    request_with_authorization_header(CANARY),
    request_with_url_query("access_token", CANARY),
    request_with_path_segment(CANARY),
    mock_introspection_form("token", CANARY),
    mock_refresh_form("refresh_token", CANARY),
    request_triggering_exception_that_mentions(CANARY)
]

for case in test_cases:
    send_through_staging_gateway_and_rs(case)

flush_or_await_all_observable_exporters()

for sink in [gateway, app_logs, mock_as_logs, tracing, error_reports]:
    sanitized_output = read_test_owned_sink(sink)
    assert CANARY not in sanitized_output
    assert not any_raw_authorization_values(sanitized_output)
~~~

Đây là **kịch bản test khái niệm**, không phải chương trình chạy trực tiếp. Một CI job cần quyền đọc đúng **staging test sinks** và cơ chế chờ telemetry async hoàn tất, không tìm kiếm bừa bãi logs production bằng cách in token thật.

### 19.2. Test phải kiểm tra cả false positives

Redaction quá rộng có thể xóa sạch dữ liệu cần để điều tra:

~~~text
Tốt:
  result=denied reason=INSUFFICIENT_SCOPE route=/api/orders/{id}

Quá nghèo dữ liệu:
  request=[REDACTED] status=[REDACTED] reason=[REDACTED]
~~~

Mục tiêu không phải tắt mọi log, mà là **giữ đủ thông tin có ích không phải credential**. Kiểm tra request ID, route template, duration, status và reason code còn xuất hiện đúng để đội vận hành không phải bật log thô trong lần sự cố tiếp theo.

## 20. Checklist production: chống rò token qua logs

### 20.1. Thiết kế dữ liệu logging

1. **Threat model:** Có coi tất cả access/refresh tokens và client secrets là credential không được log?
2. **Opaque/JWT:** Có áp cùng nguyên tắc không log token bất kể format?
3. **Header:** `Authorization`, `Proxy-Authorization`, `DPoP`, `Cookie` và `Set-Cookie` được che tại nguồn?
4. **URL:** Không ghi raw query/path có khả năng chứa secret; sử dụng route template?
5. **Body:** Token, revocation và introspection requests/responses không bị dump?
6. **Schema:** Logs chủ yếu dùng allowlist structured fields thay vì serialize nguyên request/response?
7. **Exceptions:** Có mã lỗi ổn định không chứa raw URL, HTTP body hoặc credentials?
8. **Correlation:** Dùng request ID/trace ID; token fingerprint chỉ khi thực sự cần và có policy?
9. **Privacy:** User/tenant/client IDs, IP, scope và route nhạy cảm có retention/quyền xem phù hợp?

### 20.2. Phủ mọi tầng

10. **Client SDK:** HTTP debugging, crash reports, HAR/recordings không in token thật?
11. **Gateway:** NGINX/Envoy/ingress/CDN/WAF/load balancer đã có log config được kiểm tra?
12. **Application:** Spring filters, interceptors, error handlers, serialization không ghi credential?
13. **Outbound HTTP:** RS → AS introspection đã che cả Basic credential và form `token`?
14. **AS:** Token endpoint có che client_secret/refresh_token, response cấp token và revocation?
15. **APM/OTel:** URL/header/body/exception attributes, baggage được lọc tại instrumentation/collector?
16. **Async:** Worker, queue, dead-letter queue và retries không đưa raw token vào payload/log?
17. **CI/CD:** Test artifacts, snapshots, HAR và console output không chứa token production?
18. **Exports:** Dashboard, CSV, tickets, emails và vendor integrations bị giới hạn quyền và kiểm tra secret?
19. **Backups:** Object store/backup/DR retention bao gồm trong chiến lược incident cleanup?

### 20.3. Kiểm soát an ninh và vận hành

20. **Transport/storage:** Logs truyền qua TLS, mã hóa khi lưu và có IAM/RBAC đúng nguyên tắc tối thiểu?
21. **Access review:** Có audit người đọc/download/export logs, đặc biệt production và security events?
22. **Retention:** Có chính sách hết hạn và xử lý bản sao/immutable backup?
23. **Secret scanning:** Có scanner/canary nhưng không dựa duy nhất vào regex để tuyên bố an toàn?
24. **Incident response:** Có runbook cô lập log, revoke/rotate credential và kiểm tra tất cả sinks?
25. **Revocation lag:** Có đo thời gian AS revoke tới lúc RS/gateway ngừng chấp nhận trong cache?
26. **Fail closed:** Khi AS introspection lỗi, RS không tự cho phép token hoặc ghi token thô để debug?
27. **Sender constraint:** DPoP/mTLS có được thực thi đúng, nhưng vẫn không cho phép logging token/proof?
28. **Regression tests:** Canary được thử ở 200/401/403/500/timeout, qua gateway và exporters?
29. **Dependency changes:** Khi nâng cấp framework, log format, instrumentation, có test chống lộ dữ liệu?
30. **Ownership:** Ai chịu trách nhiệm dữ liệu logging tại client, gateway, RS, AS, collector, SIEM và vendor?

## 21. Các anti-pattern cần nhận diện trong code review

| Anti-pattern | Vì sao nguy hiểm | Thay bằng |
| --- | --- | --- |
| `log.info("token={}", accessToken)` | Lộ credential trực tiếp | `event=token_issued` + request ID |
| `log.debug("headers={}", allHeaders)` | Có thể chứa Bearer/Basic/Cookie | Boolean scheme/present, allowlist |
| `log.debug("request={}", requestObject)` | Có thể serialize raw URL/body/headers | Event fields được chọn |
| `log.warn("URL " + fullUrl)` | Query/path có secret | Route template/origin được phép |
| `log.error("token response {}", body)` | Lộ access/refresh token | Result category/status |
| `log.debug("introspection form {}", params)` | Lộ token cần xác minh | Token type hint, duration, result |
| `log.info("JWT claims {}", claims)` | Lộ danh tính/quyền, có thể cả token | Verified reason code, audit ID cần thiết |
| `metrics.tag("token", rawToken)` | Lộ credential và cardinality lớn | Service/route/result enum |
| `span.setAttribute("auth", rawHeader)` | Xuất token sang tracing backend | Presence/auth_scheme only |
| `exception = "failed " + rawRequest` | APM/error report chứa secret | Sanitized exception code |
| `log.hash = SHA256(token)` mặc định | Tạo stable correlator không có khóa/privacy policy | Không log; HMAC có kiểm soát nếu bắt buộc |
| `log.info("token ends in " + suffix)` | Tiết lộ một phần credential | Request ID/token ID nội bộ |
| `DEBUG=all` trên production | Có thể bật wire dumps vượt ngoài kiểm soát | Debug có phạm vi/thời hạn + canary |
| Chỉ xóa SIEM index | Export/backup có bản sao | Inventory và xử lý mọi sink |
| Tin `Cache-Control: no-store` ngăn log | HTTP cache khác application logging | Redaction ở source |
| Đổi Bearer thành opaque rồi cho phép log | Opaque vẫn replay được | Không log giá trị token |

Điểm chung của các anti-pattern là **dùng credential để giải quyết bài toán observability**. Quan sát tốt không cần biết chính xác chuỗi secret; nó cần **sự kiện, ngữ cảnh được xác minh và correlation ID**.

## 22. Kết luận

**Rò rỉ trong log** là một lỗi bảo mật có thể vô hiệu hóa lợi ích của access token ngẫu nhiên, khó đoán. Opaque token không bị người đọc log giải mã thành claims nhưng **vẫn có thể bị dùng lại** nếu là Bearer token còn hoạt động. JWT JWS có thể còn lộ cả nội dung claims, trong khi refresh token hoặc client secret bị log có thể khiến phạm vi sự cố vượt xa một API request.

Một hệ thống OAuth 2.0 an toàn phải:

- **Không sinh log chứa credential ngay từ đầu**, ưu tiên structured allowlist và route template.
- Bảo vệ toàn đường từ client, proxy, RS, AS đến APM/collector/SIEM/export/backup.
- Không log Authorization/DPoP/Cookie, raw URL/query hay form token/introspection response.
- Giữ đủ request ID, route, status, latency, reason code để **điều tra mà không cần raw token**.
- Khi phát hiện credential trong log, **ngăn lộ tiếp, hạn chế quyền xem, revoke/rotate theo loại credential, kiểm tra RS cache/propagation**, rồi xử lý các bản sao/retention và điều tra side effects.
- Dùng canary token giả và integration tests **qua đúng topology** để xác minh hệ thống không lộ token ở cả đường thành công và lỗi.

**Nguyên tắc dài hạn:** credential dùng để chứng minh quyền truy cập **không phải dữ liệu vận hành để ghi log**. Việc log ít hơn nhưng **có cấu trúc và có lý do** sẽ giúp hệ thống vừa điều tra được lỗi vừa không mở thêm đường chiếm quyền.

## Tài liệu tiêu chuẩn tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): token endpoint, access/refresh token, grant, `Cache-Control: no-store`.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Authorization header (§2.1), form body (§2.2), URI query (§2.3), rủi ro token disclosure.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): POST introspection, `active`, metadata và RS caller protection.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi token và token-related grants.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT claims và đặc điểm JWS payload không tự mã hóa.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): ràng buộc token với chứng chỉ và giới hạn khi lộ token text.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP proof/key binding/replay protection.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth threat mitigation, sender-constraining và refresh-token protection.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): hạn chế token theo audience của RS đích.
- [OWASP Cheat Sheet Series — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): thiết kế logging, dữ liệu không được ghi, chống log injection và operational controls.
- [OpenTelemetry — Documentation](https://opentelemetry.io/docs/): instrumentation, telemetry pipelines, resource/span attributes và cấu hình thu thập.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): cấu hình introspection opaque access token.
