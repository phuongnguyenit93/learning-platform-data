# Rò rỉ trong exception: ngăn OAuth token lọt qua log, error response và crash report

Trong hệ thống OAuth 2.0, **opaque access token** thường là một chuỗi bí mật ngẫu nhiên được Authorization Server (AS) phát hành để client gọi **Resource Server (RS)**. Metadata về scope, audience, thời hạn và trạng thái thu hồi được AS lưu ở phía server; RS có thể kiểm tra token bằng **introspection** theo RFC 7662. Khi token có dạng **Bearer**, bất kỳ ai lấy được chuỗi token còn hiệu lực đều có thể thử dùng lại nó tại API phù hợp, nếu không có sender constraint bổ sung.

Nhiều đội ngũ đã bảo vệ token trong database, TLS và HTTP header nhưng lại bỏ sót một đường rò đáng kể: **exception và hệ thống xử lý lỗi**. Một request thất bại có thể khiến HTTP client, framework, middleware, proxy hoặc công cụ quan sát tạo **error object** chứa URL, headers, request body, response body hoặc nested `cause`. Nếu ứng dụng log toàn bộ exception, trả thông điệp lỗi cho người dùng, đính request vào ticket hay gửi crash report tới dịch vụ giám sát, **credential có thể rời khỏi ranh giới bảo mật ban đầu**.

Chủ đề **“Rò rỉ trong exception”** thuộc chương **Token leakage** của mô-đun `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Bài học giải thích **token đi vào exception như thế nào**, khác biệt giữa stack trace và attached request context, cách phân loại lỗi OAuth mà **không tiết lộ bí mật**, thiết kế error envelope và structured logging theo allowlist, chống lộ ở nhiều tầng, xử lý sự cố bằng revocation/introspection, đồng thời kiểm thử cả nhánh thất bại trong hệ thống phân tán.

> **Nguyên tắc xuyên suốt:** Exception là dữ liệu đầu vào **chưa được phân loại an toàn**, không phải một trường log vô hại. Chỉ ghi những trường **được cho phép rõ ràng**, không serialize cả error/request/response rồi hy vọng bộ lọc sẽ xóa hết secret.

## 1. Exception leakage là gì?

**Exception leakage** xảy ra khi đường xử lý lỗi vô tình làm lộ credential hoặc metadata nhạy cảm sang nơi không được phép nhận: log tập trung, console, APM, trace, error response, crash dump, ticket hỗ trợ, email cảnh báo, hoặc hệ thống bên thứ ba.

Ví dụ, một backend gọi introspection bằng HTTP:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
```

Nếu token endpoint hoặc introspection timeout, HTTP client có thể ném exception mang thông tin request. Một lỗi không an toàn là:

```text
ERROR Request failed: {
  "url": "https://auth.example.test/oauth2/introspect",
  "headers": {
    "Authorization": "Basic <resource-server-credentials>"
  },
  "body": "token=<opaque-access-token>&token_type_hint=access_token"
}
```

Thông điệp trên có **hai loại credential khác nhau**: credential RS dùng xác thực với AS và access token đang được introspect. Chỉ cần một exception được gửi ra log có quyền đọc rộng, hệ thống đã tạo ra một bản sao bí mật ngoài đường request ban đầu.

### 1.1. Rò rỉ không nhất thiết là người dùng nhìn thấy lỗi

Một ứng dụng có thể trả cho client đúng `503 Service Unavailable` nhưng **vẫn log raw token** trong console. Ngược lại, ứng dụng có thể không log token nhưng lại trả nguyên exception message trong JSON response.

**Phải kiểm soát đồng thời ba ranh giới:**

1. **Lỗi nội bộ:** message, stack, cause, locals, HTTP request/response object.
2. **Telemetry:** logger, traces, APM, crash report, error alert, audit export.
3. **Lỗi công khai:** status code, `WWW-Authenticate`, JSON error body, support correlation ID.

Chặn rò tại một ranh giới **không chứng minh** hai ranh giới còn lại an toàn.

### 1.2. Opaque token không được coi là vô hại vì không có claims

| Token / credential | Nếu nằm trong exception | Rủi ro |
|---|---|---|
| **Opaque Bearer AT** | Lộ nguyên chuỗi dùng gọi API | Có thể bị replay đến khi hết hạn hoặc bị thu hồi |
| **JWT Bearer AT** | Lộ token có payload/claims | Có thể bị replay; còn có nguy cơ lộ claims đọc được |
| **Refresh token** | Lộ credential của refresh grant | Có thể xin AT mới nếu các điều kiện client/grant/sender cho phép |
| **Client secret** | Lộ credential confidential client | Có thể xác thực client và xin token mới theo grant/quyền client |
| **Authorization code + PKCE verifier** | Lộ dữ liệu flow đang thực hiện | Có thể ảnh hưởng khả năng redeem code trong cửa sổ ngắn nếu điều kiện khác đáp ứng |
| **DPoP proof/private key** | Lộ proof hoặc khả năng ký | Có thể tạo/replay proof tùy mức chiếm quyền và kiểm tra `jti`/nonce |
| **mTLS private key/certificate** | Lộ private key hay dữ liệu chứng thư | Có thể ảnh hưởng client authentication/token binding |

**Log một RT hoặc client secret thường có tác động vòng đời dài hơn log một AT ngắn hạn.** Nhưng AT ngắn hạn vẫn có thể cho phép đọc dữ liệu nhạy cảm ngay trong vài giây còn sống.

## 2. Dòng chảy rò rỉ: lỗi kỹ thuật biến thành nguồn credential

```mermaid
flowchart TD
    C[Client / BFF mang AT hoặc RT] --> H[HTTP library / SDK]
    H --> S[AS token endpoint hoặc introspection]
    H --> E{Timeout / 401 / 5xx / parse error?}
    E --> O[Exception object + request config / response context]
    O --> L[Logger error, serialize, stack, cause]
    O --> R[Error middleware / JSON response]
    O --> A[APM / trace / crash reporter]
    L --> T[(Log store / SIEM)]
    A --> T
    R --> U[Caller / support export]
    T --> V{Ai có quyền đọc?}
    V --> W[Credential bị sao chép / có nguy cơ replay]
```

Các bước là **mô hình khả năng**, không mặc định mọi thư viện đều tự đưa token vào exception. Phụ thuộc phiên bản và cấu hình, exception có thể chỉ chứa message/status, hoặc kèm `request`, `config`, `response`, `cause`. Điều nguy hiểm là **ứng dụng không kiểm kê cấu trúc error object trước khi serialize**.

### 2.1. Các nguồn lỗi có thể kéo theo credential

| Nguồn exception | Dữ liệu có thể bị đính kèm | Tình huống đáng kiểm tra |
|---|---|---|
| HTTP client timeout | Request URL, request config, headers, body | RS gọi introspection chứa bearer AT trong form body |
| HTTP 401/403 từ upstream | Response body, request headers, client auth config | AS từ chối confidential client |
| Network/TLS error | Host, URL, connection options, certificate context | Token request lỗi đường truyền |
| Validation/parsing error | Raw body/value bị coi là không hợp lệ | Middleware báo “invalid token: <raw>” |
| Serialization exception | Object được serialize và nội dung một số field | Error serializer nhận request/response có secret |
| Retry/circuit-breaker wrapper | Nested `cause` hoặc attempt history | Client retry và log mọi lần request |
| Framework global handler | Exception message/stack và request context | Trả debug error body cho client |
| Gateway/proxy error handler | Request line/header snapshot | 502/504 khi AS/RS gặp lỗi |
| APM/crash reporter | Local variables, breadcrumbs, headers/body khi bật capture | Crash export qua nhà cung cấp telemetry |
| Job queue/DLQ | Exception object hoặc failed-job payload | RT/client secret bị lưu trong dead-letter message |

**Không có quy tắc “chỉ lỗi 500 mới nguy hiểm”.** Lỗi 400 từ validation, 401 ở token endpoint, HTTP 429, timeout và parse error đều có thể khiến code đưa raw credential vào message hoặc context.

## 3. Năm kiểu lập trình khiến exception lộ token

### 3.1. Gắn raw token vào message khi ném lỗi

```typescript
// SAI: message tự mang credential.
throw new Error("Invalid access token: " + accessToken);
```

Nếu message đi vào log hoặc response, token bị lộ **ngay cả khi logger không ghi request headers**.

Thay bằng mã lỗi ổn định:

```typescript
// ĐÚNG HƯỚNG: không có bearer token trong message.
throw new Error("INVALID_ACCESS_TOKEN");
```

Tình trạng token nên được ghi bằng **mã phân loại**, không kèm nguyên credential.

### 3.2. Serialize cả exception hoặc HTTP client config

```typescript
// SAI: cấu trúc error tùy thư viện có thể chứa headers/body.
logger.error({ error });
logger.error(JSON.stringify(error));
logger.error({ request: error.config, response: error.response });
```

Với một số HTTP client, `error.config` có thể mang `Authorization`, `data` hoặc URL chứa token. Tương tự, `error.response` có thể mang dữ liệu mà AS hoặc upstream đã gửi. **Không suy cấu trúc của `error` từ tên thư viện, hãy kiểm tra phiên bản và đường xử lý thật bằng test**.

### 3.3. Log toàn bộ request khi xảy ra lỗi

```typescript
// SAI: request object có thể chứa Authorization, cookie và body.
try {
  await handleRequest(req);
} catch (error) {
  logger.error({ req, error });
  throw error;
}
```

Ngay cả khi `error.message` không có token, trường `req.headers.authorization` hoặc `req.body.refresh_token` có thể làm credential bị ghi ở dạng không mong muốn.

### 3.4. Trả nguyên exception cho caller

```json
{
  "status": 500,
  "message": "Introspection failed: Authorization=Basic <credential>; token=<opaque-AT>",
  "stack": "<internal-stack-trace>"
}
```

Public API không nên trả raw exception message/stack. Ngoài credential, response có thể tiết lộ endpoint nội bộ, thư viện, đường dẫn file hoặc cấu hình. Client chỉ cần **public error code, HTTP status và correlation ID**.

### 3.5. Chỉ lọc một chuỗi `Bearer` cố định

Ví dụ chỉ thay `"Bearer "` bằng `"[redacted] "` nhưng vẫn giữ token phía sau, hoặc chỉ regex một header trong khi **RT nằm trong form body**.

Các trường bí mật có thể xuất hiện dưới dạng:

- `Authorization: Bearer <token>`.
- `Authorization: Basic <client-credentials>`.
- `token=<opaque-access-token>` tại introspection/revocation.
- `refresh_token=<opaque-refresh-token>` tại token endpoint.
- `client_secret=<secret>` trong form body nếu profile cho phép.
- Query parameter `access_token=...` do một client tích hợp sai.
- Nested `config.headers.authorization` hoặc `request.body.token`.
- Giá trị URL-encoded, JSON-escaped, nhiều cách viết hoa/thường.

**Dùng allowlist trường để log**, redaction nhiều lớp chỉ là hàng rào bổ sung, không phải chiến lược duy nhất.

## 4. Stack trace không đồng nghĩa secret-safe

Nhiều runtime mặc định chỉ in **tên lỗi, message và stack frames**, không in toàn bộ biến cục bộ. Nhưng **điều đó không bảo đảm stack trace luôn an toàn**:

1. Developer tự nhúng token vào exception message.
2. Framework/agent có tùy chọn capture locals hoặc context.
3. Exception wrapper gắn request/response/cause chứa token.
4. Logger serialize cả error object chứ không chỉ stack string.
5. Error monitoring đính breadcrumbs, HTTP headers, query và form body.
6. Debugger/crash dump lưu heap/stack memory có thể chứa credential.

Vì vậy không phát biểu “mọi stack trace đều chứa token”, cũng không phát biểu “chỉ cần log stack trace thì luôn an toàn”. **Đánh giá chính xác dữ liệu nào được runtime/logger/agent thu thập trong từng môi trường và phiên bản**.

### 4.1. Nested cause và suppression

```text
TokenValidationException: Token introspection failed
  caused by HttpClientException: Request POST /introspect failed
    config.headers.Authorization=<client-credential>
    config.data=token=<opaque-token>
```

Thông điệp minh họa cho thấy **top-level error có thể an toàn**, nhưng `cause` bên dưới thì không. Nếu handler gọi `logger.error("failed", exception)`, formatter có thể in toàn bộ cause chain tùy thư viện.

**Không giữ nguyên raw exception chứa credential trong structured log chỉ vì wrapper message đã được sửa.** Có thể giữ cause nội bộ cho logic/retry trong vùng đáng tin, nhưng log phải dựa trên đối tượng đã được phân loại an toàn.

### 4.2. Mức log `DEBUG` không miễn kiểm soát

Một log DEBUG bật trong sự cố hoặc môi trường staging có thể được forward sang cùng log collector production. Debug mode, profiling và HTTP wire logging cần chính sách riêng:

- Mặc định **không capture headers/body** ở tuyến OAuth.
- Có cơ chế bật/tắt có phê duyệt, phạm vi hẹp, thời gian hữu hạn và audit.
- Khi cần chẩn đoán, dùng **test credential** hoặc các trường thống kê không nhạy cảm.
- Không khuyến khích “bật full wire logging rồi gửi HAR” khi chưa có pipeline redaction.

## 5. Điểm nguy hiểm ở token endpoint

Token endpoint xử lý credential giá trị cao:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=refresh_token&refresh_token=<opaque-refresh-token>
```

Nếu gặp lỗi `invalid_grant`, `invalid_client` hoặc timeout, hệ thống **không cần** ghi nguyên RT/client credentials để giải thích lỗi.

### 5.1. Bảng điều cần và không cần log

| Trường | Có thể log không? | Ghi chú |
|---|---|---|
| `grant_type` | Có, khi phù hợp | Ví dụ `refresh_token` hoặc `client_credentials` |
| `client_id` | Có hạn chế theo policy | Tránh lộ hoặc tạo label cardinality lớn nếu không cần |
| `error_code` | Có | `invalid_grant`, `invalid_client`, `server_error`, v.v. |
| `http_status` | Có | Thông tin trạng thái kỹ thuật |
| `request_id` | Có | Giá trị correlation do hệ thống tạo; không chứa secret |
| `refresh_token` | **Không** | Credential dài hạn, có thể bị dùng để xin AT |
| `access_token` | **Không** | Bearer credential |
| `client_secret` | **Không** | Credential client |
| `Authorization` header | **Không** | Có thể chứa Basic, Bearer hoặc DPoP token |
| `code` và `code_verifier` | **Không** | Dữ liệu nhạy cảm của authorization code flow |
| `DPoP` proof | **Không ghi nguyên** | Có thể chứa thông tin key/proof dùng lại nếu hệ thống lỗi |
| `client_certificate_private_key` | **Không** | Private material |
| Token fingerprint/HMAC | Có kiểm soát | Chỉ khi cần correlation, bảo vệ HMAC key và quyền đọc |

### 5.2. Token refresh timeout có kết quả không chắc chắn

Nếu refresh token rotation đang dùng, AS có thể đã tiêu thụ RT1 và cấp RT2 **trước khi response mất vì timeout**. Nếu client ghi exception chứa RT1 và HTTP request config, có **hai sự cố song song**:

1. Cửa sổ RT replay/rotation recovery chưa được xử lý.
2. RT1 hoặc client secret bị rò qua exception log.

Không retry RT1 vô hạn chỉ vì lỗi timeout; AS có thể xem đó là reuse và thu hồi RT family theo policy. Cần một chiến lược recovery tương thích AS, không mở rộng lifetime của RT qua log hoặc retry.

## 6. Điểm nguy hiểm ở introspection

RS gửi token của client đến AS để xác minh:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <rs-introspection-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
```

Exception từ HTTP client có thể chứa **hai bí mật ở hai vị trí khác nhau**: credential RS tại header và opaque AT trong body. Nếu logger chỉ che `Authorization`, nó có thể vẫn lộ `token` trong form body. Nếu logger chỉ che `token`, nó có thể vẫn lộ credential RS.

### 6.1. Phân loại lỗi introspection đúng giao thức

| Kết quả AS | Ý nghĩa | RS nên làm gì | Log an toàn |
|---|---|---|---|
| HTTP 200, `{"active":true}` | Token active tại thời điểm AS đánh giá | Tiếp tục kiểm tra scope, aud, exp, binding, quyền object | `introspection_active=true`, latency, request ID |
| HTTP 200, `{"active":false}` | Token inactive/không được công bố trạng thái | Từ chối token, thường 401 | `reason_category=inactive`, không log token |
| HTTP 401 từ introspection | Caller RS có thể chưa được AS xác thực | Lỗi tích hợp/credential RS, **không** suy token user revoked | `reason_category=caller_auth_failed` |
| HTTP 429 | Giới hạn tốc độ introspection | Áp backoff, cache còn hạn hoặc fail closed | `upstream_status=429`, retry hint nếu an toàn |
| HTTP 5xx/timeout | Không có kết quả token mới | Không tự chấp nhận; xử lý cache còn hạn hoặc 503 | `reason_category=upstream_unavailable` |
| Malformed JSON/schema | Không thể tin response | Từ chối an toàn, đánh dấu integration error | `reason_category=invalid_introspection_response` |

**Không biến mọi exception thành `active:false`.** Timeout không phải kết luận rằng token thật sự inactive. Fail closed nghĩa **không cấp quyền khi thiếu xác minh**, nhưng phải phân biệt lỗi token với lỗi dịch vụ.

### 6.2. Đừng phản chiếu raw response của AS

Một AS bị lỗi hoặc trả response bất thường có thể chứa metadata nhạy cảm (ví dụ `sub`, `client_id`, `scope`) hoặc thậm chí giá trị không mong đợi do cấu hình sai. RS không nên đưa nguyên `response.data` vào public error hay telemetry. **Trả mã lỗi đã chuẩn hóa**, log chiều dài/trạng thái/correlation khi có nhu cầu.

## 7. Điểm nguy hiểm ở Resource Server và API gateway

Một RS có thể ném exception tại:

- Parser `Authorization`/Bearer token.
- Middleware authentication/authorization.
- Introspection client hoặc cache.
- Object-level authorization, tenant checks.
- API gateway route, WAF, service mesh hoặc proxy.
- Business handler vốn không liên quan token, nhưng logger đính toàn bộ request.

Ví dụ: lỗi database tại `GET /orders/123` xảy ra **sau khi middleware đã xác minh token**. Exception database **không liên quan OAuth**, nhưng global handler log `req.headers` có thể lộ AT. Vì vậy, **kiểm soát rò rỉ token không được giới hạn trong code của authentication middleware**.

### 7.1. Lỗi parsing credential không cần nhắc lại chuỗi sai

Không an toàn:

```text
Invalid Authorization header: Bearer <opaque-token>
```

An toàn hơn:

```text
AUTH_HEADER_MALFORMED request_id=req-123 route=/orders/:id
```

Parser cần giới hạn độ dài, xử lý một credential duy nhất theo hợp đồng HTTP và từ chối header nhập nhằng. **Đừng nhúng raw header vào exception message** để “giúp QA xem sai ở đâu”.

### 7.2. Không log toàn bộ request trên mọi HTTP 500

Một pattern nguy hiểm là global filter/middleware log `req` và `res` mỗi khi có lỗi 500. Token đã đi qua gateway, API và middleware có thể được giữ trong object đó. Thiết kế logger nên chấp nhận **route template, method, status, error code, duration và request ID**, không nhận cả request object.

### 7.3. Gateway và TLS termination

TLS không ngăn gateway đọc token sau khi giải mã. Một ingress lỗi 502/504 có thể ghi request headers vào diagnostic output nếu bật debug. Cần:

- Redact `Authorization`, `Cookie` và headers chứa proof theo policy.
- Không capture token request/introspection body.
- Tách internal service identity context khỏi header do Internet client tự đặt.
- Hạn quyền vào access logs, error logs, APM và support exports.
- Kiểm tra đường bypass gateway để backend không tự tin forwarded headers thiếu xác thực.

## 8. Lỗi trả ra công khai: error envelope phải tối thiểu

Public error response chỉ nên cung cấp thông tin client có thể sử dụng một cách an toàn:

```json
{
  "code": "AUTH_SERVICE_UNAVAILABLE",
  "message": "Unable to verify credentials at this time.",
  "request_id": "req-123"
}
```

Không trả:

- `exception.message` nếu chưa phân loại.
- `exception.stack`, `cause` hoặc nested HTTP request config.
- Raw Bearer header, RT, client secret, DPoP proof.
- Nội dung Redis key, hostname/password nội bộ hoặc token fingerprint nếu không cần.
- Raw AS introspection response chứa subject/client metadata.

**Mã lỗi công khai không nhất thiết giống mã lỗi nội bộ.** Ví dụ `AUTH_SERVICE_UNAVAILABLE` có thể gom nhiều lỗi AS timeout/TLS/connection pool; thông tin debug nội bộ nên đi qua audit an toàn theo request ID.

### 8.1. Khi nào dùng 401, 403 và 503?

| Phân loại | HTTP response minh họa | Điều kiện |
|---|---|---|
| Missing/invalid access token | `401 Unauthorized` và `WWW-Authenticate` theo RFC 6750 | RS xác định token thiếu hoặc không được chấp nhận |
| Token active nhưng thiếu scope | `403 Forbidden` và `insufficient_scope` khi phù hợp | Authorization không đủ |
| Introspection AS không khả dụng, không có cache còn hạn | `503 Service Unavailable` | RS **không có kết quả xác minh mới** |
| Lỗi nội bộ ứng dụng | `500 Internal Server Error` với public code chung | Không gửi raw exception |
| Token endpoint `invalid_grant` | Lỗi OAuth tại AS token endpoint | RT/grant bị từ chối, không tiết lộ RT |
| Revocation endpoint nhận token không tồn tại | HTTP 200 theo RFC 7009 cho request hợp lệ | Không lộ token existence |

Không dùng `401 invalid_token` như thông báo chung cho mọi lỗi hạ tầng, và không dùng `503` để che việc đã xác định token `active:false`.

### 8.2. `WWW-Authenticate` cũng là bề mặt rò rỉ

Đúng hướng:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Không an toàn:

```http
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token", error_description="Rejected token <opaque-secret>"
```

Trường `error_description` và các message do developer tạo **không được phản chiếu raw credential hoặc thông tin bảo mật nội bộ**. Giữ code/description ổn định, không tiết lộ phân biệt “token không tồn tại” và “token vừa bị revoke” nếu điều đó không cần thiết hoặc tạo lộ trạng thái.

## 9. Thiết kế error object nội bộ có thể log an toàn

Thay vì dùng exception tùy ý làm đơn vị telemetry, hệ thống có thể tạo một **bản ghi sự kiện lỗi** với schema allowlist. Nó chỉ chứa **thông tin cần cho vận hành**, không chứa request hoặc token raw.

```json
{
  "event_type": "auth.introspection_failure",
  "request_id": "req-123",
  "route_template": "/orders/:id",
  "component": "orders-api",
  "reason_code": "UPSTREAM_TIMEOUT",
  "upstream_service": "authorization-server",
  "http_status": 503,
  "duration_ms": 1250,
  "trace_id": "trace-456"
}
```

Các thuộc tính trên là **mẫu nội bộ**, không phải cấu trúc RFC. `route_template` không có query string; `component` và `reason_code` nên nằm trong tập giá trị được kiểm soát. `request_id`/`trace_id` chỉ được dùng khi chắc chắn không được lấy từ token, header chứa secret hoặc dữ liệu do attacker cố đưa vào để gây log injection.

### 9.1. Allowlist và denylist khác nhau

**Denylist/redaction:** ghi object rồi xóa các key quen thuộc như `authorization`, `password` và `refresh_token`. Cách này hữu ích làm tầng phòng vệ, nhưng có thể bỏ sót:

- Biến tên khác như `tokenValue`, `credentials`, `requestConfig`.
- Giá trị secret đã được encode hoặc nhúng vào message.
- Nested object, array, cause chain, key viết hoa/thường khác nhau.
- Exception từ thư viện mới chứa field chưa biết.

**Allowlist:** ngay từ đầu chỉ xây object gồm `request_id`, `error_code`, `route_template`, `duration_ms` và số liệu kỹ thuật được duyệt. **Không serialize nguồn chứa credential để tạo log**, do đó giảm mạnh khả năng lộ bí mật qua một field lạ.

Chiến lược phòng thủ mạnh:

```text
Sensitive source data
    -> classifier / approved error mapping
    -> allowlisted safe event
    -> secondary secret redaction at log/collector
    -> access controls / retention
```

**Redaction ở collector không thay thế loại trừ secret tại nguồn**, bởi token có thể đã qua stdout, agent hoặc transport trước khi bị xóa.

### 9.2. Không lấy nguyên `error.message`

Ngay cả khi thông điệp hiện tại nhìn có vẻ an toàn, phiên bản library tiếp theo hoặc upstream có thể bắt đầu đưa URL/request vào message. Nên ánh xạ **loại lỗi đã biết → reason code cố định**, không dùng message bất kỳ làm metric label hoặc public response.

## 10. TypeScript/Node.js: HTTP client exception an toàn

Một số HTTP client cung cấp error object có thể chứa `config`, `request` và `response`. Ví dụ sau dùng **Axios** để minh họa một trường hợp thường gặp. Cấu trúc cụ thể phụ thuộc phiên bản; **không được giả định mọi thư viện đều có cùng field**.

### 10.1. Antipattern: log nguyên Axios error

```typescript
import axios from "axios";

async function introspectUnsafe(accessToken: string) {
  try {
    return await axios.post(
      "https://auth.example.test/oauth2/introspect",
      new URLSearchParams({ token: accessToken }),
      {
        headers: {
          Authorization: "Basic <rs-credentials>",
          "Content-Type": "application/x-www-form-urlencoded"
        },
        timeout: 2000
      }
    );
  } catch (error) {
    // KHÔNG ĐƯỢC:
    console.error(error);
    // KHÔNG ĐƯỢC:
    console.error(JSON.stringify(error));
    throw error;
  }
}
```

**Vì sao sai?** Tùy phiên bản và cách logger/serializer hoạt động, exception có thể tham chiếu đến `config.headers.Authorization` và `config.data` chứa form `token`. Không nên in `error.config`, `error.request` hoặc body để “chẩn đoán nhanh”.

### 10.2. Mẫu wrapper: ánh xạ lỗi thành code cố định

```typescript
import axios from "axios";

type SafeFailureCode =
  | "AS_TIMEOUT"
  | "AS_CALLER_AUTH_FAILED"
  | "AS_RATE_LIMITED"
  | "AS_UNAVAILABLE"
  | "AS_BAD_RESPONSE";

class SafeUpstreamError extends Error {
  constructor(
    readonly code: SafeFailureCode,
    readonly httpStatus: number
  ) {
    super(code); // Message cố định, không chứa URL/token/config.
    this.name = "SafeUpstreamError";
  }
}

function mapIntrospectionError(error: unknown): SafeUpstreamError {
  if (!axios.isAxiosError(error)) {
    return new SafeUpstreamError("AS_BAD_RESPONSE", 503);
  }

  // Chỉ đọc các field hẹp đã lựa chọn, KHÔNG log toàn bộ error.
  if (error.code === "ECONNABORTED" || error.code === "ETIMEDOUT") {
    return new SafeUpstreamError("AS_TIMEOUT", 503);
  }

  const status = error.response?.status;
  if (status === 401) {
    return new SafeUpstreamError("AS_CALLER_AUTH_FAILED", 503);
  }
  if (status === 429) {
    return new SafeUpstreamError("AS_RATE_LIMITED", 503);
  }
  return new SafeUpstreamError("AS_UNAVAILABLE", 503);
}

async function introspectWithSafeFailure(
  accessToken: string,
  encodedRsBasicCredential: string
) {
  try {
    const body = new URLSearchParams({
      token: accessToken,
      token_type_hint: "access_token"
    });

    const response = await axios.post(
      "https://auth.example.test/oauth2/introspect",
      body,
      {
        headers: {
          Authorization: "Basic " + encodedRsBasicCredential,
          "Content-Type": "application/x-www-form-urlencoded",
          Accept: "application/json"
        },
        timeout: 2000
      }
    );
    return response.data; // Chưa phải authorization decision.
  } catch (error: unknown) {
    // Mọi thông tin HTTP config, body, headers nằm ngoài safe error.
    throw mapIntrospectionError(error);
  }
}
```

Điều quan trọng khi tích hợp:

- `encodedRsBasicCredential` đến từ secret manager; ví dụ **không** hard-code credential thật.
- `response.data` phải được **validate schema** trước khi dùng (`active` boolean, fields phục vụ policy). Không chỉ tin response có HTTP 200.
- Khi có **cache introspection**, xử lý token theo TTL/`exp` và policy fail-closed; wrapper trên chỉ chuẩn hóa lỗi kỹ thuật.
- Không cố biến `AS_CALLER_AUTH_FAILED` thành bằng chứng **user AT** không hợp lệ; đó thường là credential RS với AS bị lỗi.
- Có thể giữ nguyên **mã phân loại của lỗi** cho metrics; không giữ raw message/stack/config trong bản ghi log.
- Nếu chính AS/HTTP client bị compromise, kiểm soát đầu vào và validation còn phải chặt hơn.

### 10.3. Handler cho public API

```typescript
type PublicError = {
  code: string;
  message: string;
  request_id: string;
};

function publicErrorFor(
  error: unknown,
  requestId: string
): { status: number; body: PublicError } {
  if (error instanceof SafeUpstreamError) {
    return {
      status: error.httpStatus,
      body: {
        code: "AUTH_SERVICE_UNAVAILABLE",
        message: "Unable to verify credentials at this time.",
        request_id: requestId
      }
    };
  }
  return {
    status: 500,
    body: {
      code: "INTERNAL_ERROR",
      message: "Request could not be completed.",
      request_id: requestId
    }
  };
}

// Controller/global handler:
// 1. Map error sang publicErrorFor(error, verifiedRequestId).
// 2. Log CHỈ error category, status, route template và request ID.
// 3. Trả body đã map, không trả error/message/stack raw.
```

Đây là **mẫu cấu trúc**, chưa phải Express/Fastify/NestJS middleware production. Khi dùng framework thật, cần kiểm tra cả **default error handler**, nơi có thể tự động log exception hoặc trả stack trong môi trường development.

## 11. Java/Spring: không để throwable và HTTP request trở thành log payload

Trong Java, một logger với placeholder throwable có thể in stack trace và cause chain:

```java
// Không an toàn nếu exception/cause đã nhúng Authorization hoặc RT.
log.error("Introspection failed", exception);
```

Điều đó **không có nghĩa mọi Throwable đều chứa token**. Rủi ro phụ thuộc cách exception được tạo, HTTP client và formatter. Nhưng nếu không kiểm soát được nội dung cause chain, không nên đưa Throwable nguyên vẹn vào log chia sẻ.

### 11.1. Lỗi domain không mang request object

```java
public final class IntrospectionUnavailableException
        extends RuntimeException {

    public IntrospectionUnavailableException() {
        super("INTROSPECTION_UNAVAILABLE");
    }
}
```

Ở tầng gọi HTTP, phân loại timeout/HTTP 401/HTTP 429/5xx rồi ánh xạ thành domain error có **mã cố định**. Không nối `accessToken`, `authorizationHeader` hoặc `responseBody` vào message.

### 11.2. Global exception handler theo allowlist

```java
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class SafeApiExceptionHandler {

    @ExceptionHandler(IntrospectionUnavailableException.class)
    public ResponseEntity<Map<String, String>> handleIntrospectionFailure(
            IntrospectionUnavailableException ex) {

        // Log allowlisted event ở tầng request context đã kiểm chứng:
        // code=INTROSPECTION_UNAVAILABLE, request_id, route template.
        // KHÔNG log ex / ex.getCause() / raw request headers.
        return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE)
                .body(Map.of(
                        "code", "AUTH_SERVICE_UNAVAILABLE",
                        "message", "Credential verification temporarily unavailable"));
    }
}
```

Mẫu này minh họa Spring ứng dụng phù hợp version có `@RestControllerAdvice`. Trong ứng dụng thực, cần thêm correlation ID đáng tin, chính sách error response chung, và kiểm soát mọi exception khác. **Không chỉ xử lý một loại exception rồi mặc định các nhánh còn lại an toàn**.

### 11.3. Cẩn thận exception từ HTTP client và validation

Một `RestClientResponseException` hoặc exception của HTTP stack có thể cung cấp response body, status và message; nó **không nhất thiết chứa request token theo mặc định**. Rủi ro xuất hiện khi developer gọi các getter hoặc formatter rồi log/echo body/config. Cần:

- Log `status.value()`, dependency name và error code, không log raw response.
- Không dùng exception `toString()` chưa được kiểm tra như một message được chấp thuận.
- Không format `request`/`HttpHeaders` trong validation error.
- Duy trì kiểm tra an toàn với phiên bản Spring/HTTP client thực tế.

## 12. Python: logging exception và request context

Python có các cách logging tiện lợi nhưng cần xem exception message chứa gì:

```python
try:
    ...
except Exception:
    logger.exception("Request failed")  # Cần audit trước khi dùng.
```

`logger.exception` thường ghi traceback cùng exception type/message; **nó không mặc nhiên đổ mọi local variable ra log**. Tuy vậy, nếu message chứa URL có token hoặc code/agent thu capture locals, credential có thể lộ. Không mặc định traceback nào cũng an toàn.

### 12.1. Mẫu introspection catch theo loại, không ghi token

```python
import requests

class IntrospectionUnavailable(RuntimeError):
    def __init__(self):
        super().__init__("INTROSPECTION_UNAVAILABLE")

def introspect_safely(
    session: requests.Session,
    endpoint: str,
    access_token: str,
    rs_basic_credential: str,
    logger,
    request_id: str,
):
    try:
        response = session.post(
            endpoint,  # Địa chỉ AS allowlisted, không lấy từ request user.
            headers={
                "Authorization": "Basic " + rs_basic_credential,
                "Accept": "application/json",
            },
            data={
                "token": access_token,
                "token_type_hint": "access_token",
            },
            timeout=(1.0, 2.0),
            allow_redirects=False,
        )
    except requests.RequestException:
        # Không log exception/raw request, chỉ dùng trường allowlisted.
        logger.warning(
            "auth_dependency_failure",
            extra={
                "event_code": "INTROSPECTION_TRANSPORT_ERROR",
                "request_id": request_id,
                "dependency": "authorization-server",
            },
        )
        raise IntrospectionUnavailable() from None

    if response.status_code != 200:
        logger.warning(
            "auth_dependency_failure",
            extra={
                "event_code": "INTROSPECTION_NON_200",
                "request_id": request_id,
                "upstream_status": response.status_code,
            },
        )
        raise IntrospectionUnavailable()

    try:
        payload = response.json()
    except ValueError:
        raise IntrospectionUnavailable() from None

    if not isinstance(payload, dict) or type(payload.get("active")) is not bool:
        raise IntrospectionUnavailable()

    return payload  # RS vẫn cần xác minh aud/scope/exp/PoP/quyền.
```

Đây là ví dụ cấu trúc với `requests`, **chưa phải client production**: cần phân biệt lỗi caller auth 401, 429/rate limit, response size limits, TLS trust, circuit breaker, schema/metadata và cache chính xác. `request_id` do hạ tầng tạo và kiểm soát; đừng dùng raw header/tên file của người dùng làm ID.

### 12.2. `raise ... from None` có vai trò giới hạn

Trong Python, `raise SafeException() from None` có thể **ẩn việc hiển thị context exception trước đó trong traceback mặc định**, giúp tránh in message của thư viện HTTP không được kiểm duyệt khi exception mới bị log. Nhưng:

- Nó **không xóa** secret đã nằm trong memory, log trước đó, agent khác hoặc `__context__`.
- Nó **không thay** chính sách logging/telemetry.
- Không nên nuốt mọi exception nếu gây mất khả năng xác định lỗi nghiêm trọng; cần reason code và correlation rõ.

**Không biến `from None` thành cách duy nhất để “bảo vệ token”**.

## 13. APM, tracing và crash reporting: cấu hình từ nguồn

Một số công cụ observability có thể thu thập:

- HTTP request/response headers.
- URL và query parameters.
- Body/form fields.
- Exception message/stack/cause.
- User/session/request context do developer gắn.
- Breadcrumbs từ HTTP client.
- Local variables hoặc memory snapshot khi bật debug.

**Tính năng cụ thể phụ thuộc sản phẩm, cấu hình, runtime và phiên bản**. Không có cơ sở nói mọi APM mặc định lưu `Authorization`; cũng không nên giả định bất kỳ APM nào đã ẩn token mà chưa test.

### 13.1. Thứ tự cấu hình phòng thủ

1. **Không gửi dữ liệu nhạy cảm vào telemetry SDK:** tạo safe event riêng.
2. **Tắt capture request/response bodies** tại token endpoint/introspection và API authentication path, trừ khi được thiết kế redaction có kiểm thử.
3. **Mask headers** `Authorization`, `Cookie`, `Set-Cookie`, `DPoP` và headers credential nội bộ.
4. **Sanitize URL/query** trước khi ghi ở proxy, SDK và trace.
5. **Sanitize exception message, custom context, breadcrumbs** bằng allowlist; không gọi `captureException(error)` vô điều kiện trên error object có thể mang token.
6. **Phân quyền telemetry**, encryption, retention, region/data residency và quyền export.
7. **Kiểm thử lỗi thật** và xác minh bản ghi cuối ở UI/export của collector, không chỉ cấu hình source code.

### 13.2. Trace attributes an toàn

Có thể dùng:

```text
http.request.method    = POST
http.route             = /oauth2/introspect
http.response.status_code = 503
peer.service           = authorization-server
error.type             = AS_TIMEOUT
trace.id               = <nonsecret-correlation-id>
```

Không đính:

```text
http.request.header.authorization = Bearer <opaque-token>
http.request.body = token=<opaque-token>
exception.message = Failed with token <opaque-token>
request.config.headers = <all-headers>
```

**Một route template không có query** an toàn hơn full raw URL. Nếu dùng trace baggage hoặc custom span attributes, cũng phải kiểm soát secret injection và quyền đọc.

## 14. Exception leak qua hàng đợi, job và dead-letter queue

Trong hệ thống bất đồng bộ, một worker có thể dùng OAuth token để gọi API rồi thất bại. Queue framework có thể lưu lại:

```json
{
  "job_type": "sync_orders",
  "payload": {
    "access_token": "<opaque-AT>",
    "orders_batch_id": "batch-123"
  },
  "last_error": "HTTP request failed"
}
```

Ngay cả khi `last_error` vô hại, **failed-job payload** đã mang token tới queue, retry store và DLQ. Khi handler thêm `error.requestConfig` vào failed event, rủi ro tăng.

### 14.1. Thiết kế an toàn hơn

- Job chứa **work item ID** hoặc server-side session reference có phân quyền, không chứa AT/RT raw.
- Worker lấy credential từ **protected token manager** khi thực thi, với TTL và audience phù hợp.
- DLQ chỉ lưu `job_type`, `work_item_id`, `attempt_count`, `error_code`, timestamp/correlation.
- Nếu một operation cần token delegation, xác định rõ grant/token exchange thay vì forward raw token xuyên queue.
- Hạn quyền queue viewers, retention và export.
- Khi job retry, không gửi AT đã hết hạn; không replay transaction nghiệp vụ không idempotent.

**Queue cũng là một kho dữ liệu**, không phải vùng tự động an toàn chỉ vì nó nằm trong mạng nội bộ.

## 15. Error reporting bên phía client: SDK, console và support ticket

Client cũng có exception:

- Browser DevTools console/warnings.
- Mobile crash reporter hoặc debug log.
- Desktop app diagnostic bundles.
- HTTP SDK error object.
- Web error boundary, toast hoặc dialog.
- “Copy error details” và “Send diagnostic report” cho support.

Một SPA nhận lỗi refresh token có thể hiển thị nguyên response/config qua `JSON.stringify(error)`. Điều này không chỉ cho user thấy kỹ thuật nội bộ, mà còn có thể đưa token vào **clipboard, screenshot, support chat hoặc browser extension**.

### 15.1. Public client chỉ cần thông điệp hữu ích

Ví dụ khi AS tạm không khả dụng:

```text
Không thể xác minh phiên làm việc lúc này.
Vui lòng thử lại sau.
Mã yêu cầu: req-123
```

Không:

```text
Refresh failed with refresh_token=<RT> client_secret=<secret>
```

Nếu token/grant thật sự bị revoke, có thể yêu cầu đăng nhập/cấp quyền lại theo chính sách. Nếu chỉ timeout/503, **không mặc định kết luận session bị đánh cắp và xóa mọi credential**.

### 15.2. HAR và tài liệu lỗi

Một HAR hoặc cURL command chẩn đoán có thể chứa `Authorization`, cookies và body token endpoint. Trước khi xuất:

1. Xác định những request nhạy cảm, đặc biệt `/token`, `/introspect`, `/revoke`.
2. Mask hoàn toàn credential, không chỉ vài ký tự giữa chuỗi.
3. Đảm bảo URL/query và response body không lộ token.
4. Không yêu cầu người dùng gửi raw OAuth credential để “reproduce”.
5. Giới hạn quyền đọc, retention và chia sẻ support attachments.

Nếu một HAR chứa token thật đã bị gửi ra kênh không đáng tin, hãy xử lý như **credential exposure**, không chỉ xóa file rồi coi sự cố đã kết thúc.

## 16. Khi exception đã làm lộ token: đánh giá blast radius

Một log error chứa raw credential cần được xem là **bằng chứng có thể dẫn đến token theft**, nhưng mức nguy cơ còn phụ thuộc credential nào bị lộ, ai có quyền đọc, token còn hiệu lực không và có sender constraint hay không.

| Credential bị lộ trong exception | Nguy cơ chính | Biện pháp khoanh vùng |
|---|---|---|
| Một opaque Bearer AT | Người đọc log có thể replay trong TTL nếu token active và đúng quyền | Revoke AT, kiểm tra scope/audience/RS cache, ngăn log tiếp tục phát tán |
| JWT Bearer AT | Có thể replay và lộ claims đọc được | Token denylist/epoch hoặc thu hồi theo architecture; kiểm tra audience/scope |
| RT | Có thể xin AT mới nếu RT và grant/sender còn hợp lệ | Revoke RT family/grant theo policy, kiểm tra rotation/reuse |
| Client secret | Có thể xác thực confidential client, xin AT mới | Disable/rotate secret, xem issuance history và AT/grant liên quan |
| DPoP-bound AT nhưng không có key | Raw token riêng có thể không đủ để replay | Revoke/điều tra theo policy, xác minh có proof/key bị lộ thêm không |
| AT và DPoP private key | Attacker có thể tạo proof nếu key thực sự dùng được | Revoke token/RT/grant và rotate key |
| mTLS-bound AT và client private key | Sender constraint có thể bị vượt qua | Revoke token, thay certificate/key và kiểm tra trust |
| Request body introspection | Có thể lộ AT client **và** credential RS với AS nếu error context còn headers | Revoke AT; rotate RS credential nếu bị lộ |
| Public error response có token | Credential có thể đến user, proxy, CDN, support và người đọc response ngoài ý muốn | Vá response handler, revoke credential và kiểm kê bản sao |

**Không có quy tắc “opaque AT bị lộ là vô hại vì chỉ sống 10 phút”.** Với scope nhạy cảm, 10 phút có thể đủ để gây thiệt hại. Đồng thời, **lộ DPoP-bound AT riêng lẻ** không có nghĩa attacker đã lấy được private key; cần điều tra chính xác thay vì suy diễn.

### 16.1. Scope, audience và quyền object giới hạn hậu quả

Giả sử AT1 được AS cấp với:

```json
{
  "active": true,
  "client_id": "orders-portal",
  "sub": "employee-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1800000000
}
```

Nếu token bị lộ qua exception log:

- **Orders API** có thể bị gọi bằng AT1 khi token active, vì bearer không chứng minh sender.
- **Payments API** phải từ chối vì `aud` không khớp, trừ khi AS thật sự cấp audience đó.
- Endpoint ghi đơn hàng phải từ chối nếu cần `orders:write`.
- Đọc đơn hàng tenant khác phải bị chặn bởi object/tenant authorization.
- Sau khi revoke, introspection mới phải trả `active:false` hoặc cơ chế trạng thái tương đương.

**Một RS sai audience/scope check có thể làm sự cố log lộ token nặng hơn**. Phòng ngừa leakage và giới hạn quyền phải được đánh giá cùng nhau.

## 17. RFC 7009: thu hồi sau khi phát hiện exception leak

Khi xác nhận token bị lộ, không chờ token tự hết hạn nếu chính sách incident yêu cầu containment sớm.

Một confidential client có thể yêu cầu thu hồi RT tại AS:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded

token=<refresh-token-to-revoke>&token_type_hint=refresh_token
```

Theo RFC 7009:

- `token_type_hint` chỉ là **gợi ý**.
- Request cần xác thực client và phân quyền phù hợp.
- Với request hợp lệ, AS trả HTTP **200** kể cả khi token không tồn tại hoặc đã bị thu hồi.
- Thu hồi RT có thể liên quan AT từ cùng authorization grant theo đặc tả/chính sách; **không tự suy tất cả AT đã inactive nếu chưa xác minh**.

### 17.1. Đừng log chính request revocation

Đây là một nghịch lý dễ mắc: trong quá trình ứng cứu token leak, hệ thống có thể bật debug để gọi revocation endpoint và **làm lộ chính token cần thu hồi thêm lần nữa**.

```text
Incident handler -> revoke(token)
  -> HTTP 503
  -> logger.error(error.request.body)  # Lại tạo bản sao raw token.
```

Đường revocation cũng phải có **safe logging, no-store policy và retry có kiểm soát** như token/introspection endpoint.

### 17.2. Revoke token không thay thế xử lý nguồn rò

Nếu ứng dụng vẫn ghi nguyên `Authorization` ở mỗi lỗi 500, sau khi revoke AT1, AT2 mới của client **sẽ lại lọt vào log**. Vì vậy trình tự incident phải đồng thời:

1. Chặn/cô lập đường ghi secret mới.
2. Revoke credential bị ảnh hưởng theo phạm vi.
3. Kiểm chứng RS từ chối.
4. Kiểm kê và giảm quyền các bản sao cũ.
5. Vá logging/telemetry và kiểm thử regression.

**Containment phải dừng cả “đường lộ” lẫn “khả năng dùng credential đã lộ”.**

## 18. Introspection cache khiến việc thu hồi không tức thì

Opaque token có thể được AS làm `active:false` ngay sau khi update token store. Nhưng RS/gateway có thể đang giữ **positive introspection cache**:

```mermaid
sequenceDiagram
    autonumber
    participant X as Bên có raw bearer token từ exception log
    participant R as Resource Server
    participant C as Positive Introspection Cache
    participant A as Authorization Server
    X->>R: Bearer AT1 trước incident
    R->>A: Introspect AT1
    A-->>R: active=true, exp, aud, scope
    R->>C: Cache positive trong TTL hợp lệ
    Note over A: Security team revoke AT1
    X->>R: Dùng lại AT1
    R->>C: Cache hit active=true (có thể còn TTL)
    Note over R: Đường cache có thể trì hoãn chặn
    R->>A: Introspection mới sau TTL/invalidation
    A-->>R: active=false
    R-->>X: 401 invalid_token
```

TTL dương nên bị giới hạn bởi chính expiry của AT:

```text
positive_cache_ttl =
    min(configured_cache_ttl, max(0, token_exp - now))
```

| AT còn đến `exp` | Cache policy | TTL dương tối đa minh họa |
|---|---|---|
| 300 giây | 15 giây | 15 giây |
| 8 giây | 15 giây | 8 giây |
| 0 giây | 15 giây | 0 giây |

Nếu AS không trả `exp` (đây là trường tùy chọn ở RFC 7662), RS cần contract/TTL có kiểm soát; không tự cache vô hạn. Khi có push invalidation phải bảo vệ sự kiện bằng authentication/revision và vẫn giữ TTL fallback.

### 18.1. Revocation-to-denial SLO

**Revocation-to-denial latency** đo thời gian từ mốc incident/policy được định nghĩa đến khi API ngừng chấp nhận credential cũ. Số đo gồm:

- Thời gian risk event được xác nhận và lệnh revoke được phê duyệt.
- Token/grant store commit và durability.
- Replication lag giữa AS instances/region.
- Thời gian invalidation hoặc TTL cache RS/gateway.
- Request đã qua checkpoint authorization trước khi revoke.

Không tuyên bố “đã xử lý xong token leak” chỉ vì revocation endpoint trả 200. **Cần bằng chứng API thật từ chối token trong SLO đã công bố**, không để exception bị lộ tiếp trong quá trình kiểm thử.

## 19. Khi AS hoặc hệ log không khả dụng

### 19.1. AS introspection outage

Một RS có thể có positive cache còn hạn theo policy. Nếu AS timeout:

- Có cache dương **chưa hết TTL**: hệ thống có thể sử dụng theo policy, vẫn kiểm tra `exp`/scope/audience/PoP.
- Không có cache hợp lệ: **fail closed**, trả lỗi dịch vụ thích hợp như 503.
- Không tự chuyển timeout thành `active:true` hoặc dùng cached metadata quá hạn.
- Không tự kết luận token bị đánh cắp chỉ vì AS gặp lỗi.

**Chính exception gây outage cũng không được log raw token.**

### 19.2. Log collector outage

Nếu logger/collector lỗi, ứng dụng có thể chuyển sang stdout, local spool hoặc dead-letter buffer. Đây là đường rò tiềm năng:

```text
Production logger -> remote collector unavailable
                 -> local fallback file
                 -> unreviewed debug output
```

Không được tự động chuyển sang **ghi toàn bộ HTTP request** để “đảm bảo có dữ liệu điều tra”. Safe event schema phải được dùng cho **mọi sink**, kể cả fallback. Hạn quyền trên local spool và retention như log tập trung.

### 19.3. Fail closed mà không làm mất phân loại lỗi

Không có bằng chứng token active mới thì RS không được cấp quyền tùy tiện. Nhưng hệ thống vẫn phải phân biệt:

```text
HTTP 200 {"active":false} -> token inactive -> 401 khi phù hợp.
HTTP 5xx / timeout       -> không có trạng thái mới -> 503 nếu không có cache hợp lệ.
HTTP 401 tại introspect  -> RS caller auth lỗi -> integration/service error.
```

Nếu gộp mọi trường hợp thành `invalid_token`, client có thể liên tục refresh/relogin, làm AS quá tải thêm và che lấp nguyên nhân outage. Nếu gộp mọi trường hợp thành `503`, hệ thống lại có thể không chặn credential đã được xác nhận revoked.

## 20. Tình huống thực tế 1: Axios timeout làm lộ opaque AT

Orders API dùng Axios để introspect token. AS tạm chậm, timeout sau 2 giây. Code trong catch ghi `JSON.stringify(error)`, và phiên bản thư viện/serializer đang sử dụng bao gồm một phần request config.

### 20.1. Chuỗi sự cố

```text
Client gửi Bearer AT1 tới Orders API
  -> Orders API gửi POST /introspect, token=AT1
  -> AS timeout
  -> HTTP client ném exception kèm config chứa form body
  -> logger serialize exception/config
  -> APM thu sự kiện lỗi
  -> Đội vận hành phát hiện AT1 xuất hiện trong log
```

Kẻ có quyền đọc log **có thể** lấy AT1 và thử dùng nếu token còn active. Không cần hiểu nội dung của AT1 vì nó là **Bearer opaque token**.

### 20.2. Khắc phục theo nhiều lớp

| Lớp | Khắc phục |
|---|---|
| HTTP client | Catch lỗi và ánh xạ sang `AS_TIMEOUT`; không log config/request/body |
| Application logger | Chỉ ghi `request_id`, `error_code`, `duration_ms`, route template |
| APM | Chặn request body/introspection `token` và raw exception context |
| AS / token store | Revoke AT1 sau khi xác nhận exposure, nếu policy yêu cầu |
| RS cache | Invalidate hoặc chờ TTL bị giới hạn theo revocation SLO |
| Security operations | Giới hạn bản sao log, kiểm tra ai đã truy cập, theo dõi dấu hiệu reuse |
| QA | Test timeout và kiểm tra bản ghi **cuối cùng tại collector**, không chỉ stdout |

**Không khắc phục chỉ bằng việc bớt log ở Axios catch**, bởi global exception handler hoặc APM agent vẫn có thể thu object khi lỗi bị ném tiếp.

## 21. Tình huống thực tế 2: lỗi nghiệp vụ làm rò Authorization header

Một endpoint `POST /orders` đã qua authentication. Khi ghi database, service gặp constraint violation:

```typescript
try {
  await orderRepository.save(order);
} catch (error) {
  // SAI: lỗi DB không liên quan token nhưng log cả req.
  logger.error({ error, req });
  throw error;
}
```

Điểm đáng nhớ: **exception ban đầu không cần chứa token**. Chính việc đính `req` vào logger đã đưa `Authorization` vào đường rò.

Sửa theo hướng:

```typescript
try {
  await orderRepository.save(order);
} catch (_error) {
  logger.error({
    eventCode: "ORDER_PERSISTENCE_FAILED",
    requestId: verifiedRequestId,
    routeTemplate: "/orders",
    operation: "create_order"
  });
  throw new Error("ORDER_PERSISTENCE_FAILED");
}
```

Mẫu mới phải được tích hợp với error handler chung và xử lý lỗi DB đúng nghiệp vụ. **Không dùng raw body hoặc SQL query chứa thông tin nhạy cảm** làm nguồn log khác.

## 22. Tình huống thực tế 3: exception của refresh flow đưa RT vào mobile crash report

Một mobile client giữ RT trong secure storage. Khi token endpoint trả 503, code tạo exception:

```text
RefreshFailedException(
    "refresh_token=<RT>; url=https://auth.example.test/oauth2/token"
)
```

Crash reporter gửi exception message lên hệ thống giám sát. Secure storage đã bảo vệ RT trên thiết bị, nhưng **developer vừa sao chép RT ra message**, vượt khỏi cơ chế bảo vệ ban đầu.

Khắc phục:

1. Không nhúng RT vào exception/string interpolation.
2. Dùng error code `REFRESH_TEMPORARILY_UNAVAILABLE`.
3. Tắt/loại trừ capture request body và local variables nhạy cảm.
4. Đo `duration_ms`, token endpoint status và request ID.
5. Kiểm tra retry/backoff và rotation response-lost case.
6. Nếu RT thật đã bị lộ lên dịch vụ ngoài phạm vi tin cậy, cân nhắc revoke RT family và cấp quyền lại theo policy.

**Secure keystore không giúp gì khi ứng dụng chủ động in credential ra exception message.**

## 23. Tình huống thực tế 4: debug response leak từ introspection

Một RS khi nhận JSON parse error trả:

```json
{
  "error": "Unexpected token in introspection response",
  "debug": {
    "request": {
      "token": "<opaque-AT>"
    },
    "response": "<raw-upstream-body>"
  }
}
```

Lỗi này có thể đưa AT và metadata AS đến public client. Response thường còn đi qua reverse proxy/access log và support tools, nên phạm vi nhân bản tăng.

Sửa bằng cách:

- Không attach raw introspection request/response vào public error.
- Trả 503 với public error code và request ID khi AS response không thể kiểm tra đáng tin.
- Log reason `INTROSPECTION_RESPONSE_INVALID` và trạng thái kỹ thuật được duyệt.
- Giới hạn response size/schema và có kiểm thử malformed JSON.
- Điều tra liệu chính AS có gửi secret bất thường hay chỉ RS phản chiếu request.

**Public error response là một ngõ ra dữ liệu; phải được kiểm soát như log sink.**

## 24. Incident response khi token đã lọt vào exception hoặc log

Một quy trình hiệu quả cần **chặn rò mới, vô hiệu credential cũ và xác minh đường API đã chặn**, thay vì chỉ xóa một entry log.

### 24.1. Bước 1: xác thực bằng chứng và tránh lộ thêm

- Xác định nguồn log/exception, phiên bản service, thời điểm bắt đầu và kết thúc exposure.
- Liên kết credential bằng fingerprint hoặc cơ chế an toàn, không copy/paste raw token vào ticket.
- Kiểm kê các sink đã nhận: stdout, log collector, APM, trace, crash reporter, DLQ, support export.
- Hạn quyền truy cập sự kiện nhạy cảm; không tự phát tán bản sao dưới danh nghĩa “điều tra”.
- Ưu tiên **tắt/bảo vệ nguồn capture** để credential mới không tiếp tục bị log.

### 24.2. Bước 2: chọn phạm vi thu hồi

| Bằng chứng | Phạm vi thu hồi có thể phù hợp |
|---|---|
| Chỉ một AT bị ghi nguyên, RT/client secret chưa lộ | Revoke AT, kiểm tra cache, scope/audience và nguồn log |
| RT bị ghi vào crash/error report | Revoke RT family/grant theo policy, theo dõi reuse |
| Client secret trong stack/local capture | Disable/rotate client secret, xem AT/grant đã được phát hành |
| AT DPoP-bound nhưng private key không lộ | Đánh giá sender constraint và chính sách thu hồi, không tự suy đã mất khóa |
| AT/RT và private key đều có dấu hiệu lộ | Revoke token/grant liên quan, rotate key/cert và điều tra client compromise |
| Exception log chứa token của nhiều người dùng | Có thể cần bulk revoke theo grant/client/epoch, hỗ trợ reauthorization |

**Phạm vi phải dựa vào bằng chứng**, tránh vừa thu hồi quá hẹp (attacker vẫn xin AT mới), vừa thu hồi quá rộng chỉ từ một tín hiệu chưa xác minh.

### 24.3. Bước 3: commit, propagate và kiểm chứng

```text
EXPOSURE_CONFIRMED
  -> LOG_SOURCE_CONTAINED
  -> REVOCATION_APPROVED
  -> REVOCATION_COMMITTED_IN_AS
  -> CACHE_INVALIDATION_DISPATCHED
  -> RS_DENIAL_VERIFIED
  -> ROOT_CAUSE_FIXED_AND_TESTED
```

Không coi `CACHE_INVALIDATION_DISPATCHED` đồng nghĩa mọi consumer đã xử lý sự kiện. Một RS/region còn positive cache có thể tiếp tục cho qua token trong TTL; cần kiểm chứng bằng **canary/test credential** và đường API thật theo SLO, không phát tán raw credential sản xuất trong quá trình test.

### 24.4. Bước 4: xử lý bản sao log đã tạo

- Xác định ai có quyền và lịch sử đã truy cập log, export hay ticket.
- Hạn chế quyền/chia sẻ, áp retention/deletion theo chính sách và khả năng hệ thống.
- Cập nhật redaction ở nguồn và trong collector.
- Theo dõi việc credential cũ có bị thử dùng sau revoke không.
- Ghi postmortem và kiểm thử regression tại mọi sink.

**Không hứa rằng xóa một log entry làm biến mất mọi bản sao**: log có thể đã được index, replica, sao lưu, đưa vào alert hoặc tải về. Vì thế **revocation là biện pháp thiết yếu** khi bearer token thật đã lộ.

## 25. Xử lý credential đã revoke và tránh hồi sinh sau restore

Một opaque token store có thể:

- Xóa token record.
- Đổi `status` sang `REVOKED`.
- Lưu tombstone theo fingerprint.
- Dùng grant/client **security epoch** để vô hiệu hàng loạt AT trước sự cố.

Nếu restore token store từ backup **trước lúc revoke**, token cũ có thể hiện lại với `ACTIVE` nếu thiếu revocation log/epoch bền vững. Điều này đặc biệt nguy hiểm khi sự cố bắt nguồn từ **exception log đã từng lộ token**.

```text
10:00  Backup: AT1 ACTIVE
10:05  AT1 bị ghi vào exception log
10:07  AS revoke AT1
10:15  Restore backup từ 10:00
10:16  Nếu không có tombstone/epoch, AT1 có nguy cơ ACTIVE trở lại
```

**Recovery phải bảo toàn trạng thái vô hiệu hóa**, hoặc có cách khóa các token bị ảnh hưởng trước khi mở lại introspection. Không chỉ nhìn token expiry mà bỏ qua credential đã bị incident revoke.

## 26. Ma trận kiểm thử chống rò token qua exception

Một bộ test tốt không chỉ chạy nhánh thành công. Nó phải **ép các tầng hệ thống ném lỗi** rồi kiểm tra **những bản ghi cuối cùng** được gửi đến tất cả nơi có thể đọc: API response, stdout/stderr, application logs, gateway logs, distributed traces, APM, DLQ, crash reporter và support export.

| Test case | Input/điều kiện | Kỳ vọng |
|---|---|---|
| Access token trong message | Validator nhận AT thử nghiệm không hợp lệ | Exception/public error **không** in raw token |
| Nested `cause` | HTTP client ném lỗi chứa request config | Logger không serialize `cause` có credential |
| Axios error `config.headers` | RS gọi introspection rồi timeout | Không log Basic credential của RS |
| Axios error `config.data` | Body introspection chứa `token=AT1` | Không log AT1 qua JSON serialization |
| HTTP 401 từ introspection | Caller RS không được AS xác thực | Phân loại integration error, không in credential |
| HTTP 429/5xx | AS rate-limit hoặc không khả dụng | Safe error code/status, không log request/response raw |
| Malformed introspection JSON | AS trả payload lỗi | Không echo raw body/metadata vào client/log |
| Token endpoint `invalid_grant` | RT không còn hợp lệ | Không log RT, client secret hoặc full request |
| Token endpoint timeout sau rotation | AS có thể đã tiêu thụ RT1 | Không retry RT1 vô hạn; exception không mang RT |
| Validation lỗi header | `Authorization` có giá trị dài/malformed | Log mã lỗi thay raw header |
| Duplicate Authorization header | HTTP request nhập nhằng | RS từ chối an toàn, error handler không dump request |
| Lỗi database sau authentication | Business handler ném exception | Global handler không log `req.headers.authorization` |
| Global error response | Unhandled exception nội bộ | Không có message/stack/config raw trong response |
| Debug error mode | Bật cấu hình development có kiểm soát | Không expose credential dù in stack |
| Logger fallback khi collector lỗi | Chuyển sang stdout/local spool | Safe schema vẫn được sử dụng |
| APM captureException | Exception có config chứa AT/RT | Agent không gửi raw credential |
| Tracing custom attributes | Developer gắn request object vào span | Policy test chặn raw headers/body |
| Middleware breadcrumb | HTTP call trước lỗi chứa AT | Breadcrumb không chứa token |
| Crash reporter capture locals | Mobile error lúc refresh | Không export RT/private key |
| Failed job / DLQ | OAuth call lỗi trong worker | Job payload/error không chứa AT/RT raw |
| HAR support export | Request `/oauth2/token` | Token/secret được redact trước chia sẻ |
| URL query token | Client tích hợp cũ gửi `access_token=...` | Không đưa query raw vào log và chuyển sang header |
| Redirect khác origin | HTTP client nhận 302 | Không forward credential đến untrusted origin |
| Encoded credential | Token thử nghiệm trong URL-encoded form | Scanner và allowlist ngăn secret lọt qua alternate encoding |
| Mixed-case header | `aUtHoRiZaTiOn` | Logger/redactor xử lý đúng case |
| JSON nested secret | `request.config.headers.Authorization` | Không serialize nested object |
| Token trong array/cause chain | `errors[0].request.body` | Không log toàn bộ object graph |
| Lỗi long string/line break | Credential thử nghiệm có ký tự dễ gây log injection | Không ghi raw; không cho log bị giả dòng sự kiện |
| DPoP-bound AT | Leak chỉ AT, không có key | Không tự cho phép Bearer fallback; kiểm tra proof |
| DPoP proof trong exception | HTTP library ném lỗi request DPoP | Proof không bị ghi raw |
| mTLS certificate context | TLS error được capture | Không có private key/certificate material nhạy cảm |
| AS introspection active false | Token test đã revoke | RS từ chối; không lộ lý do nội bộ |
| RS positive cache sau revoke | Cache active còn TTL | Đo độ trễ và invalidation theo policy |
| Introspection timeout không cache | RS không có kết quả xác minh | Fail closed, thường 503, không in token |
| HMAC token fingerprint | Telemetry cần correlation | Không dùng raw token làm metric label |
| Store restore trước revoke | Restore snapshot cũ | Token đã revoke không hồi sinh theo policy |
| Client credentials secret rotation | Secret cũ bị retire | Không xin AT mới, exception không log secret |
| Test CI pipeline | Unit/integration test có fake token | Không xuất fake token trong test report/CI logs ngoài trường hợp kiểm thử kiểm soát |
| Support ticket | Error report đính kèm request ID | Không cần gửi raw token để đội hỗ trợ điều tra |

### 26.1. Test từ đầu tới cuối, không chỉ assert logger API

Một logger có thể tạo safe event ở source nhưng **agent APM tự thu request header** qua instrumentation khác. Một application logger test đạt không chứng minh collector đạt.

Quy trình gợi ý:

1. Tạo **fake token có marker riêng** và **không có quyền production**.
2. Kích hoạt một exception có chủ đích ở từng tầng được kiểm thử.
3. Chờ/thu tất cả output của môi trường kiểm thử: HTTP response, gateway log, app log, trace, APM, crash report, DLQ.
4. Tìm marker nguyên văn, dạng URL-encoded và những dạng biểu diễn được hệ thống cho phép.
5. Xác nhận error code, request ID, latency và dấu vết chẩn đoán **vẫn đủ dùng**.
6. Nếu marker lọt bất kỳ sink ngoài phạm vi cho phép, test thất bại.

### 26.2. Pseudocode kiểm thử bằng sentinel

```typescript
// Dùng chuỗi giả, không dùng OAuth token thật.
const fakeAccessToken = "FAKE_AT_SENTINEL_NOT_A_REAL_SECRET_123";
const fakeRefreshToken = "FAKE_RT_SENTINEL_NOT_A_REAL_SECRET_456";

async function verifyNoTokenLeakage(): Promise<void> {
  await simulateIntrospectionTimeout(fakeAccessToken);
  await simulateRefreshFailure(fakeRefreshToken);

  const sinkPayloads = await readApprovedTestSinkOutputs([
    "public-http-response",
    "app-logs",
    "gateway-logs",
    "trace-collector",
    "apm-events",
    "dlq"
  ]);

  const forbidden = [
    fakeAccessToken,
    fakeRefreshToken,
    encodeURIComponent(fakeAccessToken),
    encodeURIComponent(fakeRefreshToken)
  ];

  for (const payload of sinkPayloads) {
    for (const marker of forbidden) {
      if (payload.includes(marker)) {
        throw new Error("TOKEN_LEAKAGE_TEST_FAILED");
      }
    }
  }
}

// simulateIntrospectionTimeout / readApprovedTestSinkOutputs
// là test harness giả định, cần triển khai trong môi trường thử nghiệm.
```

**Không dùng thuật toán scanner hoặc một sentinel test làm bằng chứng tuyệt đối**: một secret có thể bị split, hash/encode khác, chuyển qua buffer, bị đính ở exception mới hoặc log không được thu bởi test. Test này là **một lớp xác minh** để bổ sung code review, telemetry configuration review và threat modeling.

### 26.3. Test các điểm phân biệt trạng thái OAuth

Ngoài việc không lộ token, cần xác minh behavior vẫn đúng:

```text
AS response 200 active=false   -> RS deny credential.
AS response 401 to RS          -> RS dependency/caller auth failure.
AS timeout + valid cache      -> follow bounded cache policy.
AS timeout + expired cache    -> RS fail closed, not allow.
AT active + wrong audience    -> deny, even if exception path is safe.
AT active + insufficient scope -> deny, normally 403 when appropriate.
AT revoked                    -> deny within revocation SLO.
```

**Không vá leakage bằng cách bỏ introspection, bỏ scope/audience validation hoặc cho phép token khi AS lỗi.** Khắc phục logging phải giữ nguyên, hoặc nâng cao, các ràng buộc bảo mật.

## 27. Quan sát vận hành mà không tạo bản sao bí mật

Đội ngũ vận hành vẫn cần biết lỗi nào đang làm người dùng thất bại. Dùng **error taxonomy** và **correlation** thay vì raw token.

| Metric / event | Câu hỏi | Dữ liệu an toàn nên dùng |
|---|---|---|
| `introspection_upstream_timeout_count` | AS timeout bao nhiêu lần? | Service, status, reason code, environment |
| `invalid_access_token_count` | Có bao nhiêu token bị AS đánh giá inactive? | Route template, issuer ID đáng tin, error code |
| `auth_caller_unauthorized_count` | RS credential với AS bị lỗi? | RS service ID, deployment version |
| `token_endpoint_invalid_grant_count` | RT/grant đang bị từ chối nhiều? | Grant type, client ID theo policy, error code |
| `http_client_exception_count` | Library nào gây nhiều lỗi? | Dependency, error family, status |
| `error_payload_redaction_failures` | Có sink nào chứa sentinel hoặc secret marker? | Count và vị trí sink, không kèm nguyên secret |
| `apm_sensitive_capture_policy_violations` | APM có đang thu header/body nhạy cảm? | Policy violation ID |
| `exception_to_public_response_leak_count` | Có raw message/stack lọt client không? | Safe code và môi trường bị ảnh hưởng |
| `revocation_to_denial_latency` | Token đã lộ được chặn trong bao lâu? | Incident ID, RS/region, latency |
| `refresh_token_reuse_detected` | Có RT replay sau sự cố không? | Family ID đã bảo vệ, event code |
| `client_credential_rotation_success` | Đã thay secret bị lộ chưa? | Credential version và trạng thái rollout |
| `log_access_anomaly` | Có truy vấn/export log bất thường sau exposure? | Identity đã xác minh, audit event |

### 27.1. Không dùng raw token làm metric label

```text
# KHÔNG NÊN
oauth_auth_error{access_token="<opaque-token>",error="timeout"} 1

# ĐÚNG HƯỚNG
oauth_auth_error{component="orders-api",reason="AS_TIMEOUT"} 1
```

Metric label có thể được index, lưu lâu, nhân bản và hiển thị cho nhiều người hơn ứng dụng chính. **Không dùng raw AT/RT, email cá nhân hoặc client secret làm label**.

### 27.2. Trace và log cùng correlation ID

Một response:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Cache-Control: no-store

{"code":"AUTH_SERVICE_UNAVAILABLE","request_id":"req-123"}
```

Log tương ứng:

```json
{
  "request_id": "req-123",
  "service": "orders-api",
  "route_template": "/orders/:id",
  "error_code": "AS_TIMEOUT",
  "upstream_service": "authorization-server",
  "duration_ms": 1500
}
```

Đội hỗ trợ có thể tra `req-123` để tìm dependency/latency/error code **mà không phải yêu cầu người dùng gửi token**. Correlation ID cần được tạo/kiểm soát hợp lệ, không chứa secret và không cho attacker chèn log trực tiếp qua ID tùy ý.

## 28. Phương pháp review exception path trong kiến trúc

Một buổi threat-model review có thể đi theo câu hỏi:

### 28.1. Dữ liệu vào exception từ đâu?

- Token endpoint nhận RT/client secret ở đâu?
- Introspection client giữ AT và RS credential trong object nào?
- Có thư viện nào giữ request config/response object trong exception không?
- Request middleware có thêm `req`, `res` hoặc user claims vào error context không?
- Có debug flag nào bật request capture khi lỗi không?

### 28.2. Exception đi qua những sink nào?

- App logger, global handler, process uncaught exception handler?
- Gateway/access log và service mesh?
- APM/trace, crash reporter, profiling, memory dump?
- Job queue, DLQ, retry history?
- HTTP response, browser toast, diagnostic bundle, support export?
- Alert webhook, email, chat bot và ticket?

### 28.3. Ai được phép đọc các sink?

- Developer/ops/support nào có quyền đọc log?
- Vendor telemetry có nhận request payload không?
- Log có cross-region replication, backup, retention quá dài không?
- Có audit ai đã export dữ liệu trong cửa sổ incident không?

### 28.4. Nếu một token đã rò, hệ thống có thể chặn nhanh không?

- AS có revoke opaque AT không?
- RS positive cache có TTL/chính sách invalidation phù hợp?
- Có nhiều AS instance/region đọc replica cũ?
- Có RT family/secret còn có thể xin token mới?
- Có đường cấp credential mới sau khi rotation/revoke không?
- Có test chứng minh RS từ chối token sau incident không?

Những câu hỏi này liên kết **token leakage** với **scope, audience, expiration, revocation, caching và fault tolerance**, thay vì chỉ xem đây là bài toán format log.

## 29. Các hiểu lầm thường gặp

**“Chỉ exception message mới nguy hiểm; stack trace không có token.”** Không luôn đúng. Developer có thể nhúng token vào message, wrapper/cause/context/agent có thể mang request hoặc locals.

**“Mọi stack trace chắc chắn chứa local variables.”** Cũng sai. Nhiều runtime mặc định không dump locals; cần kiểm tra cơ chế capture cụ thể và phiên bản thư viện.

**“Opaque token không chứa claims nên ghi vào log cũng không sao.”** Sai. Bearer opaque token vẫn là credential có thể bị replay.

**“Dùng HTTPS là đủ; log có token không còn quan trọng.”** Sai. Log là kênh sau TLS termination và có thể có quyền đọc/retention rất khác.

**“Chỉ cần xóa `Authorization` là hết rò token.”** Sai. Introspection và refresh thường mang token trong `application/x-www-form-urlencoded` body; client SDK có thể gắn token trong config.

**“Chỉ cần redact ở log collector.”** Không đủ. Raw token có thể đã qua stdout, agent, transport, local spool hoặc error response trước khi đến collector.

**“Logger tự serialize exception thì chắc đã ẩn secret.”** Không thể giả định. Cần kiểm tra serializer, cấu trúc error và bản ghi cuối qua test.

**“Lỗi 500 của database không liên quan OAuth, không thể lộ access token.”** Sai. Handler log toàn bộ `req` có thể đưa Bearer header vào log bất kỳ lỗi nào.

**“HTTP 401 từ introspection nghĩa token của user đã bị revoke.”** Sai. Nó thường liên quan xác thực caller RS; token inactive được biểu diễn bằng HTTP 200 và `active:false` theo RFC 7662.

**“AS timeout thì có thể tự chấp nhận token để tránh lỗi 503.”** Sai. Khi không có kết quả xác minh còn hạn, phải fail closed.

**“Mọi lỗi auth đều nên trả 401 để client refresh.”** Sai. 403 do thiếu scope và 503 do AS unavailable phải được phân biệt để tránh retry/relogin storm.

**“HTTP 200 từ revocation endpoint chứng minh mọi RS đã chặn token.”** Sai. Cache, replica và request in-flight có thể làm chậm việc từ chối.

**“Xóa log là xong incident.”** Không đủ. Token có thể đã được export/index/backup; cần revoke credential và xử lý nguồn lộ.

**“Chỉ AT bị lộ nên phải revoke mọi session của mọi user ngay.”** Không mặc nhiên. Chọn blast radius dựa vào bằng chứng; mở rộng khi RT/client key hoặc account compromise cũng được xác nhận.

**“Đổi client secret sẽ tự vô hiệu tất cả AT đã phát hành.”** Không mặc nhiên; phải xác nhận chính sách AS và có revoke AT/grant khi cần.

**“DPoP làm token trong exception hoàn toàn vô hại.”** Không tuyệt đối. Nếu private key/capability ký cũng bị compromise, sender constraint có thể không đủ.

**“BFF/HttpOnly giải quyết toàn bộ XSS và credential theft.”** Không đúng. Nó giảm AT/RT trực tiếp trong browser nhưng vẫn cần CSRF, XSS, session và object authorization.

**“Chỉ bật debug log trong vài phút không có rủi ro.”** Một exception trong khoảng ngắn vẫn có thể mang credential còn active; log có thể được lưu lâu hơn token và sao chép sang nhiều sink.

**“HMAC fingerprint là access token an toàn để đưa vào mọi dashboard.”** Fingerprint không phải raw token, nhưng vẫn có thể là identifier nhạy cảm và tăng khả năng liên kết hành vi; cần hạn quyền và policy retention.

**“Một test không tìm thấy marker nghĩa không thể rò token.”** Không bảo đảm. Còn trường hợp biến thể encode, branch chưa test, agent instrumentation và sản phẩm mới.

## 30. Checklist triển khai chống rò rỉ trong exception

1. **Kiểm kê credential**: opaque AT/RT, client secret, authorization code/PKCE verifier, DPoP key/proof và mTLS private key.
2. **Vẽ đường lỗi end-to-end** từ client → gateway → RS → AS/token store → telemetry.
3. **Cấm nhúng credential vào exception message** bằng string interpolation hoặc concatenation.
4. **Không serialize error/request/response object trực tiếp**; chỉ đọc field kỹ thuật đã cho phép.
5. **Kiểm tra nested `cause`/suppressed errors** trước khi log Throwable/error.
6. **Structured log theo allowlist**, dùng error code/route template/request ID/status/duration.
7. **Phòng vệ nhiều lớp bằng redaction**, bao gồm header, form body, JSON, URL/query và custom error context.
8. **Kiểm soát global error handler** không trả raw stack/message/config cho caller.
9. **Cấu hình token endpoint** không log RT, client secret, authorization code hoặc verifier.
10. **Cấu hình introspection client** không log bearer AT trong body hoặc RS credential trong Authorization header.
11. **Cấu hình gateway/proxy** không capture raw Authorization/cookies hoặc DPoP proof.
12. **Kiểm tra APM/trace/crash reporter** có thu request body, locals, breadcrumbs hay nested exception không.
13. **Kiểm tra queue/DLQ/fallback logs** không lưu AT/RT vào failed job payload hoặc error.
14. **Hạn chế HAR/support export**, không yêu cầu người dùng gửi raw OAuth credential.
15. **Bảo vệ storage/retention/quyền đọc telemetry** và kiểm toán truy cập/export.
16. **Dùng CSPRNG sinh opaque token đủ entropy**, không suy secret từ ID/timestamp.
17. **Giới hạn scope/audience/TTL** để giảm tác động nếu AT bị đánh cắp.
18. **RS tiếp tục kiểm tra `active`/`aud`/`scope`/`exp`**, token type/sender proof và quyền tenant/object.
19. **Không coi 401 introspection như inactive token** và không coi timeout như active token.
20. **Phân biệt 401, 403, 503** và OAuth `invalid_grant`/`invalid_client` đúng endpoint.
21. **Positive cache giới hạn bởi `exp`**, TTL/epoch/invalidation phù hợp revocation SLO.
22. **Bảo vệ RT rotation/sender constraint** và xử lý timeout recovery không replay mù quáng.
23. **Có quy trình revoke khi credential lộ**: AT, RT family, grant, client key hoặc session theo bằng chứng.
24. **Không làm hồi sinh credential đã revoke** khi restore backup hoặc re-enable client.
25. **Tạo test sentinel trong môi trường an toàn**, inject exception ở nhiều lớp và xác minh tất cả sink.
26. **Theo dõi metric rò dữ liệu không chứa raw token** và chứng minh nguồn log đã được sửa.
27. **Có runbook incident** kiểm kê bản sao, chặn nguồn lộ, revoke, verify RS denial và khôi phục.
28. **Không thay lỗi 500 bằng debug dump** khi cần điều tra production; dùng request ID và safe event.

## 31. Kết luận

**Rò rỉ trong exception** là một biến thể nguy hiểm của **token leakage** vì dữ liệu đi qua **đường lỗi** thường được sao chép nhiều hơn bình thường: từ HTTP client request config vào exception, từ exception vào logger, từ logger vào APM/log collector, từ global error handler vào response, hoặc từ crash report vào support ticket. Với **opaque Bearer access token**, việc chuỗi token không chứa claims **không khiến nó an toàn để ghi ra log**. Người lấy được chuỗi còn hiệu lực có thể thử sử dụng lại credential, và RT/client secret bị lộ có thể làm sự cố kéo dài.

Thiết kế an toàn đòi hỏi **không đưa secret vào exception ngay từ nguồn**, dùng **error code ổn định và structured log theo allowlist**, chặn raw headers/body/cause/context ở mọi sink, giữ public error response tối thiểu, và kiểm thử thực tế cả timeout/401/5xx/malformed-response. Khi token đã bị lộ, cần **ngăn nguồn phát tán, thu hồi theo đúng phạm vi, kiểm tra introspection/cache và đo revocation-to-denial tại Resource Server**. Chỉ khi cả **đường thông tin nhạy cảm** và **khả năng dùng credential cũ** đều được kiểm soát, hệ thống mới thực sự xử lý được rủi ro exception leakage.

**Tài liệu chuẩn tham khảo:** RFC 6749 (OAuth 2.0 Authorization Framework và token endpoint); **RFC 6750 (Bearer Token Usage, `Authorization` và `WWW-Authenticate`)**; **RFC 7009 (Token Revocation)**; **RFC 7662 (OAuth 2.0 Token Introspection)**; RFC 8693 (OAuth 2.0 Token Exchange); RFC 8705 (mTLS certificate-bound access token); RFC 8707 (Resource Indicators); RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens); RFC 9449 (DPoP); **RFC 9700 (OAuth 2.0 Security Best Current Practice)**; RFC 9110 (HTTP Semantics). Đối với framework và APM cụ thể, đối chiếu thêm tài liệu chính thức của **phiên bản thư viện đang triển khai**, nhất là khả năng capture request/response và exception serialization.
