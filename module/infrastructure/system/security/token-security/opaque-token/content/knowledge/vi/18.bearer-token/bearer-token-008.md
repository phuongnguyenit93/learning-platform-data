# Token trong log: bảo vệ bearer và opaque access token khỏi rò rỉ

Trong chương **Bearer token** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, bài học này giải thích vì sao **access token xuất hiện trong log** là một rủi ro bảo mật, những điểm rò rỉ thường gặp từ OAuth client đến Authorization Server (AS), API Gateway và Resource Server (RS), cùng cách thiết kế logging, tracing, monitoring và xử lý sự cố để **không làm lộ credential**.

Module sử dụng **opaque access token** trong OAuth 2.0 làm ngữ cảnh chính: RS nhận token, xác minh qua **RFC 7662 introspection**, sau đó kiểm tra **active, issuer, audience, scope, thời hạn, thu hồi** và quyền trên tài nguyên. Vì opaque token không chứa claims dễ đọc, một số người lầm tưởng log chuỗi opaque sẽ an toàn hơn JWT. Sự thật ngược lại: **chuỗi opaque đang active vẫn là credential**; người lấy được nó có thể thử dùng tại API nếu token là Bearer.

**Mục tiêu học tập:**

1. Xác định cách access/refresh token bị ghi vào log, traces, metrics, APM và hệ thống hỗ trợ.
2. Giải thích **Bearer token leakage** theo RFC 6750 và vì sao token opaque không được log.
3. Thiết kế **allowlist logging**, redaction và cơ chế tương quan sự kiện mà không lưu raw token.
4. Phân biệt thông tin audit hữu ích với dữ liệu nhạy cảm trong token endpoint và introspection response.
5. Thiết lập quy trình phát hiện, khoanh vùng, thu hồi và điều tra khi token đã vào log.
6. Kiểm thử hệ thống để ngăn lỗi quay trở lại, kể cả ở proxy, middleware và third-party telemetry.

## 1. Vì sao “Token trong log” là một sự cố đáng quan tâm?

Một **bearer access token** là credential có tính chất **ai sở hữu chuỗi token thì có thể trình bày nó để xin truy cập**, trong giới hạn hiệu lực và chính sách API. Với bearer token thuần túy, không bắt buộc chứng minh sở hữu thêm một khóa mật mã được ràng buộc với token.

Ví dụ ứng dụng Inventory Worker gọi Reports API:

```http
GET /v1/reports/inventory HTTP/1.1
Host: reports.example.test
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
Accept: application/json
```

**Nếu một logger lưu nguyên giá trị header `Authorization`**, người có quyền đọc log có thể sở hữu cùng access token với client. Access log thường được sao chép tới nhiều nơi hơn hệ thống xác thực chính: object storage, dashboard, APM, SIEM, hệ thống phân tích, email hỗ trợ hoặc bên thứ ba.

### Chuỗi opaque không làm giảm tính nhạy cảm của credential

Opaque access token có thể là một chuỗi ngẫu nhiên như:

```text
<OPAQUE_ACCESS_TOKEN_REDACTED>
```

Nó không hiển thị trực tiếp `sub`, `scope` hay `aud` như JWT, nhưng vẫn có thể được AS xác minh là active. **Việc không đọc hiểu được token không có nghĩa token không dùng được**.

Hệ quả khi attacker có token còn hiệu lực phụ thuộc:

- Token đã **hết hạn hoặc bị thu hồi** chưa.
- **Issuer và audience** nào có thể chấp nhận token.
- Các **scope** đã cấp; endpoint đó có cho phép thao tác đọc, sửa hay xóa không.
- Người sở hữu token có quyền với **tenant và object cụ thể** hay không.
- Token có **sender constraint** như mTLS/DPoP hay là bearer thuần túy.
- Resource Server có thực hiện **introspection và authorization** đúng chính sách không.

Vì vậy, **rò rỉ token trong log nên được xem như khả năng lộ credential**, không chỉ là một lỗi thẩm mỹ của hệ thống quan sát.

## 2. Token có thể lọt vào log từ đâu?

Một OAuth request đi qua nhiều lớp. Log tại **bất kỳ** lớp nào có thể chứa dữ liệu nhạy cảm nếu bật chế độ ghi toàn bộ request/response.

```mermaid
flowchart LR
    C["OAuth Client"] -->|"Bearer access token"| GW["CDN / Gateway / Proxy"]
    GW --> RS["Resource Server"]
    RS -->|"Introspection request"| AS["Authorization Server"]
    AS --> TS[("Token / Grant Store")]
    GW -.-> OBS[("Log / Trace / APM / SIEM")]
    RS -.-> OBS
    AS -.-> OBS
    C -.-> OBS
    OBS --> ADM["Người hoặc hệ thống đọc log"]
```

Sơ đồ cho thấy hệ thống quan sát là **một mặt phẳng bảo mật riêng**: dữ liệu được phép đi qua kết nối nghiệp vụ không có nghĩa được phép sao chép sang log.

### Ma trận điểm rò rỉ thường gặp

| Thành phần | Dữ liệu dễ bị ghi nhầm | Lý do |
| --- | --- | --- |
| OAuth client HTTP library | `Authorization: Bearer T` | Bật wire logging hoặc debug request |
| OAuth token endpoint | `access_token`, `refresh_token` trong response | Ghi toàn bộ response JSON |
| Authorization endpoint/callback | Authorization code, `state` hoặc tham số nhạy cảm | Ghi URL và query string đầy đủ |
| Reverse proxy / ingress | Authorization, Cookie, URL và request body | Cấu hình access log quá rộng |
| API Gateway / WAF | Header, body, bản ghi blocked request | Capture request để phát hiện tấn công |
| Resource Server middleware | `req.headers`, `req.rawHeaders`, `request` | Log “mọi thứ” khi debug |
| Application exception | Đối tượng HTTP client hoặc request config | Stacktrace kèm header và body |
| AS introspection endpoint | Tham số form `token` | Ghi raw request body |
| AS revocation endpoint | Tham số form `token` | Ghi raw request body hoặc error context |
| Distributed tracing | `http.request.header.authorization` hoặc URL đầy đủ | Auto-instrumentation tùy cấu hình |
| APM / error reporting SDK | Request snapshot, body, breadcrumbs | Tự gửi dữ liệu tới SaaS bên ngoài |
| Metrics | Raw token làm label | Cardinality cực cao và rò rỉ credential |
| Message queue / dead-letter queue | Payload chứa token dùng cho downstream call | Serialize toàn bộ event/error |
| Health/debug endpoint | Configuration hoặc HTTP request history | Endpoint chẩn đoán để lộ secret |
| CI/CD và integration test | Token trong command line, fixture output | Debug pipeline, shell echo |
| Support ticket / chat / screenshot | HAR, cURL command, ảnh Developer Tools | Sao chép để nhờ hỗ trợ |
| Browser console / frontend telemetry | Access token từ memory/local state | Console, browser extension, frontend logger |
| Database / Redis monitoring | Raw token dùng làm cache key | Key xuất hiện ở dashboard, slow log, backup |

**Không giả định hệ thống mặc định đã redact.** Mỗi thành phần, plugin và phiên bản có thể có cấu hình khác nhau; cần kiểm chứng bằng thử nghiệm.

## 3. Bearer token thường đi qua những kênh nào?

**RFC 6750 — OAuth 2.0 Bearer Token Usage** mô tả các cách client trình bày bearer token, trong đó cách phổ biến và được ưu tiên là **Authorization header**.

### 3.1. Authorization header

```http
Authorization: Bearer <ACCESS_TOKEN>
```

Rủi ro: logger ghi nguyên `Authorization`, hoặc framework serialize toàn bộ header map. Chỉ ghi log ở tầng HTTPS **không làm token an toàn trong log**: TLS bảo vệ trên đường truyền, không bảo vệ một bản sao ở kho logging.

### 3.2. Query parameter chứa token

RFC 6750 có mô tả URI query parameter `access_token` nhưng **không khuyến nghị cách này** do nhiều điểm rò rỉ. Ví dụ xấu:

```http
GET /v1/reports?access_token=<ACCESS_TOKEN> HTTP/1.1
Host: reports.example.test
```

Token trong URL dễ xuất hiện tại:

- Web server và CDN access log.
- Browser history, bookmark hoặc ảnh chụp màn hình.
- Công cụ phân tích URL, log reverse proxy hoặc hệ thống hỗ trợ.
- Các tình huống lan truyền URL qua link hoặc thành phần trung gian.

**Đừng đưa bearer token vào URL chỉ vì chuỗi Base64url “URL-safe”.** Tính tương thích ký tự hoàn toàn khác với chính sách bảo vệ credential.

### 3.3. Form-encoded request body

RFC 6750 cũng mô tả hình thức request body `application/x-www-form-urlencoded` trong những điều kiện nhất định. Nhưng body có thể bị thu thập bởi HTTP debug, WAF hay error reporting, nên **không nên chọn cách này khi Authorization header đã phù hợp**.

Ngoài OAuth resource request, có nhiều OAuth endpoint **bắt buộc hoặc thường dùng form body**:

- Token endpoint có `client_secret`, `code` hoặc `code_verifier` ở các flow tương ứng.
- Introspection endpoint có tham số `token` theo RFC 7662.
- Revocation endpoint có tham số `token` theo RFC 7009.

Không nên bật “log tất cả form body” chỉ vì body không chứa Authorization header.

### 3.4. Cookie và các phương thức xác thực khác

Một ứng dụng có thể dùng cookie session bên cạnh bearer token. Session cookie, `Set-Cookie`, CSRF token hoặc client assertion cũng cần chính sách ghi log riêng. **Việc redact mỗi chuỗi `Bearer` là chưa đủ** nếu request còn chứa credential ở các trường khác.

## 4. Ranh giới tin cậy của hệ thống logging

Một ứng dụng có thể bảo vệ token trên đường truyền bằng HTTPS nhưng lại phát tán token khi debug:

```mermaid
flowchart TD
    C["Client giữ access token"] -->|"HTTPS"| RS["Resource Server"]
    RS -->|"Chỉ metadata an toàn"| SAFE["Structured logger có allowlist"]
    RS -.-> BAD["Raw request / token / headers"]
    BAD -.-> COL["Telemetry collector"]
    COL -.-> SIEM[("Centralized logs / SIEM")]
    SIEM -.-> V["Operator / vendor / attacker có quyền đọc"]
    SAFE --> COL
```

**Log store là một trust boundary.** Người có quyền đọc log không nhất thiết phải có quyền sử dụng API hoặc truy cập token store. Nếu raw token có mặt trong đó, quyền đọc log có thể vô tình trở thành quyền lấy credential.

### Bề mặt lan truyền

Một sự kiện log có thể được xử lý nhiều lần:

```text
Ứng dụng
  -> stdout / local file
  -> node log agent
  -> collector
  -> message queue
  -> indexing/search engine
  -> dashboards, alert, export, archive
  -> backup, disaster recovery
```

Xóa token khỏi dashboard **không chứng minh** token đã biến mất khỏi queue, archive, backup hoặc log bên thứ ba. Cách phòng thủ hiệu quả nhất là **không đưa secret vào event ngay từ nguồn**.

## 5. Chính sách cơ bản: không ghi raw token

Một chính sách logging an toàn nên có nguyên tắc:

> **Không có raw bearer/opaque access token, refresh token, authorization code, client secret hoặc private key trong log, trace, metric, exception, support bundle hay audit payload.**

### Trường nào có thể được log?

Hãy bắt đầu bằng một **allowlist** gồm thông tin cần thiết để giám sát API mà không tái tạo credential:

| Trường | Ví dụ | Lưu ý |
| --- | --- | --- |
| `event` | `oauth.resource_access` | Loại sự kiện được định nghĩa trước |
| `request_id` | `req-731` | Nên do hạ tầng tin cậy tạo/xác minh |
| `http.method` | `GET` | Không chứa token |
| `http.route` | `/v1/orders/{id}` | Dùng route template, không phải URL thô |
| `http.status_code` | `403` | Có ích cho vận hành |
| `auth.decision` | `denied` | Chỉ một trong các enum đã cho phép |
| `auth.reason` | `insufficient_scope` | Không đính kèm token |
| `auth.source` | `introspection_cache` | Nguồn quyết định được xác thực |
| `duration_ms` | `28` | Không chứa credential |
| `issuer_id` | `auth-primary` | ID nội bộ theo chính sách, không URL do client tự khai |
| `client_id` | `inventory-worker-prod` | Chỉ ghi khi hợp đồng riêng tư cho phép |
| `required_scope` | `reports:read` | Chính sách endpoint, không phải raw token |
| `tenant_ref` | `tenant-A` | Có thể nhạy cảm; xem xét mã hóa/giảm chi tiết |

**Client ID, user ID, tenant và IP vẫn có thể là dữ liệu cần bảo vệ.** “Không phải token” không tự động có nghĩa “được log vô hạn”. Cần có mục đích, phân quyền xem, thời gian lưu và quy tắc riêng tư phù hợp.

### Những trường nên cấm ghi mặc định

```text
authorization
proxy-authorization
cookie
set-cookie
access_token
refresh_token
id_token
client_secret
client_assertion
code
code_verifier
token
dpop
private_key
request_body_raw
response_body_raw
full_url_with_query
entire_http_request
entire_http_response
```

Danh sách trên là **gợi ý chính sách**, không phải danh sách đầy đủ của mọi ứng dụng. Một số tên chung như `token` hoặc `code` có thể xuất hiện ở ngữ cảnh khác; redactor cần biết **đường dẫn JSON, HTTP field, endpoint và kiểu payload** để không bỏ sót hoặc xóa dữ liệu nhầm.

## 6. Redaction và allowlist: ưu tiên thiết kế nào?

### 6.1. Allowlist an toàn hơn log-all-then-redact

Một cách làm không an toàn:

```typescript
// SAI: dễ làm lộ Authorization header, Cookie và URL/query.
logger.debug({ headers: req.headers, body: req.body, url: req.originalUrl });
```

Một cách làm an toàn hơn:

```typescript
// Gợi ý: chỉ ghi các giá trị đã được định nghĩa trong schema log.
logger.info({
  event: "orders.read",
  request_id: trustedRequestId,
  method: "GET",
  route: "/v1/orders/{id}",
  status_code: 403,
  auth_decision: "denied",
  auth_reason: "object_policy_denied"
});
```

**Không truyền `req`, `res`, `error.config` hoặc `httpClientRequest` vào logger** rồi hy vọng redactor sẽ tìm và xóa mọi secret. Object sâu có thể chứa headers ở nhiều vị trí, stream đã parse, retry request hoặc copies của credential.

### 6.2. Redaction tại nguồn và tại collector

Nên áp dụng phòng thủ nhiều lớp:

1. **Ứng dụng** chỉ tạo structured log từ allowlist, không chứa secret.
2. **API Gateway/Ingress** không log các authentication header, body hay query nhạy cảm.
3. **Collector/APM** cấu hình deny/redact các trường nhạy cảm còn sót trước khi xuất dữ liệu.
4. **Storage/BI/Support** áp dụng quyền truy cập, retention và kiểm soát export.

Collector redaction là **lưới an toàn thứ hai**, không phải lý do cho phép ứng dụng ghi raw token rồi “đợi xóa”.

### 6.3. Tại sao regex đơn thuần không đủ?

Một regex tìm `Bearer [A-Za-z0-9_-]+` có thể bỏ sót:

- Token có `+`, `/`, `=`, `.` hoặc `~` hợp lệ theo cú pháp Bearer.
- Header viết `bearer` hoặc bị chuẩn hóa tên khác.
- JSON escape, URL encoding, form encoding hoặc Base64/serialization.
- Token được ghi **không có prefix Bearer**, ví dụ `access_token` trong response.
- Token trong header có nhiều dòng/định dạng bất thường, lỗi parser.
- Token đã bị cắt thành nhiều phần bởi log formatter.

Regex vẫn có ích để **phát hiện rò rỉ phụ trợ**, nhưng nên ưu tiên **structured filtering theo field và context**.

### 6.4. Redaction không được thay đổi request nghiệp vụ

Hệ thống phải **loại bỏ credential khỏi bản ghi log**, không phải xóa header `Authorization` trên request trước khi authentication middleware dùng nó. Nếu vô tình biến đổi request thật, RS có thể từ chối token hợp lệ hoặc tạo lỗi khó tìm.

## 7. Ví dụ thiết kế structured logging tại Resource Server

Giả sử Reports API dùng một middleware xác thực Bearer, gọi introspection khi cache miss rồi xử lý policy.

Một mô hình dữ liệu log an toàn:

```typescript
type AccessAudit = {
  requestId: string;
  method: "GET" | "POST" | "PATCH" | "DELETE";
  routeTemplate: string; // Ví dụ "/v1/reports/{id}"
  statusCode: number;
  decision: "allowed" | "denied" | "unavailable";
  reason:
    | "ok"
    | "missing_credential"
    | "inactive_token"
    | "invalid_audience"
    | "insufficient_scope"
    | "object_policy_denied"
    | "introspection_unavailable";
  durationMs: number;
};

function logAccessAudit(
  logger: { info(value: Record<string, unknown>): void },
  e: AccessAudit
): void {
  logger.info({
    event: "oauth.resource_access",
    request_id: e.requestId,
    http_method: e.method,
    http_route: e.routeTemplate,
    status_code: e.statusCode,
    auth_decision: e.decision,
    auth_reason: e.reason,
    duration_ms: e.durationMs
  });
}
```

**Cách dùng:** gọi `logAccessAudit` với dữ liệu đã được chuẩn hóa bởi router/auth middleware, thay vì đưa cả request object vào hàm. Nếu thêm field, cần review xem có vô tình chứa credential hoặc PII.

### Route template thay vì raw URL

Ví dụ request:

```http
GET /v1/reports/123?access_token=<SENSITIVE_VALUE> HTTP/1.1
Host: reports.example.test
```

Không nên log:

```text
request_url = /v1/reports/123?access_token=<SENSITIVE_VALUE>
```

Nên log:

```json
{
  "http_method": "GET",
  "http_route": "/v1/reports/{id}",
  "status_code": 401,
  "auth_reason": "missing_credential"
}
```

Ở đây URL/query là dữ liệu của request, có thể chứa token do client gửi sai. Dù API **từ chối dùng token trong query**, việc ghi raw query vào log vẫn là rủi ro.

**Lưu ý:** route template phải đến từ router được cấu hình, không tự xây từ chuỗi URL đầu vào. Một số framework ghi `req.originalUrl` hoặc `req.path` có thể chứa dữ liệu nhạy cảm trong path segment, kể cả không có query.

### Request ID cũng cần trust policy

Nếu client tự gửi header `X-Request-ID`, đừng tin bất kỳ nội dung/kích thước nào để đưa vào log. Hệ thống nên tạo ID nội bộ hoặc xác thực định dạng, giới hạn độ dài và chuẩn hóa an toàn để ngăn log injection hoặc giá trị chứa token trá hình.

## 8. Xử lý lỗi, exception và debug HTTP client

Trong nhiều dự án, token lộ ra không phải ở access log chính mà ở **error logger**.

Ví dụ không an toàn:

```typescript
try {
  await callReportsApi(accessToken);
} catch (err) {
  logger.error({ err, accessToken }, "call failed"); // KHÔNG NÊN
}
```

Vấn đề: object `err` của thư viện HTTP có thể chứa `config.headers.Authorization`, `request`, `response` hoặc body. Việc bỏ riêng biến `accessToken` chưa chắc đã loại được token nằm trong cây lỗi.

Một cách an toàn hơn:

```typescript
try {
  await callReportsApi(accessToken);
} catch (err) {
  logger.error({
    event: "reports.upstream_call_failed",
    upstream: "reports-api",
    error_class: classifyErrorSafely(err),
    request_id: trustedRequestId,
    retryable: isRetryableError(err)
  });
  throw new Error("Upstream request failed");
}
```

Hai hàm phân loại ở đây là **hàm ứng dụng cần triển khai có allowlist**, không được trả raw `err.message` hay `err.stack` nếu chúng có thể chứa URL, headers hoặc body nhạy cảm.

### Debug mode chỉ trong môi trường development?

Môi trường development vẫn có thể:

- Sử dụng token thật của developer hoặc staging có quyền rộng.
- Đồng bộ log lên một dịch vụ cloud.
- Được chụp ảnh hoặc đưa lên issue tracker.
- Bị lưu lâu hơn dự kiến qua terminal recording hoặc CI.

Vì thế, **không có ngoại lệ “debug thì được log bearer token”**. Khi cần xem hình dạng request, sử dụng synthetic token placeholder hoặc dữ liệu kiểm thử không có hiệu lực.

## 9. Authorization Server: token endpoint response là bí mật

AS cấp access token qua OAuth token endpoint. Ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<ACCESS_TOKEN>",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "reports:read",
  "refresh_token": "<REFRESH_TOKEN>"
}
```

`Cache-Control: no-store` của HTTP response giúp yêu cầu các cache tuân thủ không lưu response theo chuẩn, nhưng **không tự ngăn logger hoặc APM ghi nguyên body**.

**Access token và refresh token đều không được log.** Refresh token có thể có vòng đời dài hơn và khả năng xin access token mới, nên rủi ro rò rỉ thường nghiêm trọng hơn.

### Ghi gì thay cho token response?

Một sự kiện audit có thể ghi:

```json
{
  "event": "oauth.token_issued",
  "request_id": "req-842",
  "client_id": "inventory-worker-prod",
  "grant_type": "client_credentials",
  "audience_ref": "reports-api",
  "scope_profile": "reports-read-only",
  "lifetime_seconds": 900,
  "issued": true
}
```

Các trường trên là **ví dụ có chọn lọc**, không phải schema OAuth bắt buộc. Không ghi raw token, refresh token, client secret, authorization code, `code_verifier` hoặc client assertion.

Nếu cần audit về thời điểm phát hành/thu hồi **một token cụ thể**, có thể dùng ID bản ghi token nội bộ được bảo vệ hoặc một token correlation ID không có tính chất credential. Đừng xuất internal lookup secret hoặc dùng raw token làm ID.

## 10. Introspection và revocation: body dễ chứa token gốc

Với opaque token, RS thường gọi `POST /oauth2/introspect` theo **RFC 7662**.

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RESOURCE_SERVER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
```

Có **hai bí mật cần bảo vệ** trong cùng request:

- Opaque access token ở tham số `token`.
- Credential RS dùng để tự xác thực với AS, ở header hoặc cơ chế client authentication riêng.

Nếu bật logging raw form body và headers tại AS, cả **token bị introspect** lẫn **credential của RS** có thể lọt vào log.

### Token introspection response cũng có metadata nhạy cảm

Ví dụ:

```json
{
  "active": true,
  "client_id": "inventory-worker-prod",
  "sub": "user-123",
  "username": "user@example.test",
  "scope": "reports:read",
  "aud": ["reports-api"],
  "exp": 1893456900
}
```

Response **không chứa raw bearer token** trong mẫu này, nhưng `sub`, `username`, `client_id` và scope vẫn có thể là dữ liệu nhạy cảm. Hạn chế log toàn bộ introspection response; chỉ ghi những thông tin thực sự cần thiết và được phép.

Nếu AS trả:

```json
{"active": false}
```

nên log một **reason enum** như `token_inactive` nếu phù hợp, không ghi nguyên token để điều tra “token nào không active”.

### Revocation endpoint cũng mang credential

RFC 7009 định nghĩa token revocation request có tham số `token`. Không log form body khi client gửi token cần thu hồi. Một revocation event nên tham chiếu **ID an toàn** và trạng thái xử lý, không tiết lộ giá trị credential vừa bị thu hồi.

**Không nên dùng một token đã lọt vào log làm dữ liệu kiểm thử cho sản phẩm khác**; việc sao chép để “reproduce bug” thường làm tăng thêm nơi token bị lộ.

## 11. Correlation khi không log raw token: token fingerprint an toàn

Đôi khi đội vận hành cần biết **nhiều request có sử dụng cùng một token hay không**, ví dụ khi xử lý đợt `401` hoặc đánh giá cache introspection. Câu trả lời đầu tiên vẫn là: **có thật cần liên kết theo token?** Nếu có thể dùng request ID, grant ID nội bộ hoặc client ID đã được kiểm soát, nên ưu tiên chúng.

Khi bắt buộc phải có fingerprint, hãy sử dụng **HMAC có khóa bí mật riêng**, không dùng chính raw bearer token hoặc SHA-256 công khai như một nhãn giám sát mặc định.

### 11.1. Vì sao HMAC hữu ích?

Với token gốc `T` và khóa bí mật `K` chỉ hệ thống quản lý được:

```text
token_tag = truncate(hex(HMAC_SHA256(K, domain_separator || T)))
```

Một token lặp lại cho cùng `token_tag` (trong cùng ngữ cảnh/key) giúp đối chiếu các sự kiện. Người chỉ đọc log **không có token gốc** và không có khóa HMAC để tính tag của các giá trị tự chọn một cách tùy ý.

Đây là kỹ thuật **giảm rủi ro**, không phải bảo đảm ẩn danh tuyệt đối. Fingerprint có thể trở thành **định danh liên kết** giữa các request; quyền riêng tư và lưu trữ vẫn cần được kiểm soát.

### 11.2. Ví dụ TypeScript

```typescript
import { createHmac } from "node:crypto";

// secret được cấp từ secret manager hoặc hệ thống quản lý khóa.
// Không hardcode khóa trong source code, log hoặc container image.
function fingerprintAccessToken(
  rawToken: string,
  secret: Buffer
): string {
  if (secret.length < 32) {
    throw new Error("Diagnostic HMAC key must be at least 32 bytes");
  }

  const fullTag = createHmac("sha256", secret)
    .update("oauth-access-token-log-v1:", "utf8")
    .update(rawToken, "utf8")
    .digest("hex");

  // Minh họa 96 bit đầu của HMAC; cân nhắc va chạm theo tải thực tế.
  return fullTag.slice(0, 24);
}
```

**Cảnh báo thiết kế:**

- Hàm chỉ nhận token **đã có trong luồng xử lý xác thực**, không tự phát hiện/thu thập token từ các request khác.
- Secret HMAC phải tách với khóa ký JWT, client secret và khóa HMAC tra cứu token nếu cần giới hạn miền sử dụng.
- Giá trị rút gọn có xác suất va chạm khác không; độ dài fingerprint cần chọn theo quy mô và mục đích.
- Khi rotate key, cùng token có thể sinh tag khác; nếu cần tương quan lịch sử, có kế hoạch rotation/epoch rõ.
- **Không đưa fingerprint vào metric label có cardinality cao** chỉ vì nó không phải raw token.
- Nếu mục đích không bắt buộc liên kết theo token, **đừng tạo hoặc lưu fingerprint**.

### 11.3. Hash trần có đủ không?

Với token được sinh từ CSPRNG có entropy lớn, SHA-256 của token khó đảo ngược bằng brute force. Tuy nhiên, **HMAC vẫn thường hữu ích hơn** vì nó tránh tạo một bộ định danh có thể kiểm chứng công khai cho token do bên khác cung cấp và giúp giới hạn phạm vi tương quan.

Đặc biệt, **không đánh đồng** access token với mọi credential khác: một số giá trị có entropy thấp hoặc tính dự đoán; hash không khóa có thể bị thử đoán. Nếu muốn correlation, hãy xây dựng một cơ chế riêng dựa trên HMAC, kiểm soát quyền truy cập và purpose.

## 12. Token trong log và sự khác nhau giữa opaque/JWT

| Đặc điểm | Opaque access token | JWT access token |
| --- | --- | --- |
| Có thể đọc claims trực tiếp từ chuỗi? | Không có hợp đồng để RS đọc | Payload JWT thường có thể decode, nhưng không được tin trước khi xác minh |
| Khi bị log, có thể bị sử dụng lại? | **Có**, nếu còn active và đáp ứng policy | **Có**, nếu còn hợp lệ và là bearer token |
| Khi bị lộ, có thêm metadata đọc được? | Thường ít hơn vì là reference token | Có thể lộ subject, scope, tenant hoặc claim khác |
| RS xác minh hiệu lực | Thường qua AS introspection | Thường xác minh chữ ký và claims, có thể có state checks |
| Thu hồi trước hạn | AS cập nhật token state; RS chịu độ trễ cache/replica | Có thể cần denylist, TTL ngắn hoặc state check bổ sung |
| Có nên log raw token? | **Không** | **Không** |

Opaque token có thể làm giảm lượng claim lộ ra so với JWT khi ai đó vô tình sao chép chuỗi. Nhưng **giá trị credential vẫn cho phép tấn công replay** nếu là Bearer và còn hiệu lực.

### Sender-constrained token có làm việc log token trở nên an toàn?

**Không.** Nếu token dùng mTLS certificate binding hoặc DPoP theo profile phù hợp, người chỉ có chuỗi token thường không thể sử dụng tại RS nếu không có proof/chứng chỉ tương ứng. Điều này **giảm tác động của việc lộ chuỗi token đơn lẻ**, nhưng:

- Log có thể vô tình chứa cả DPoP proof, thông tin session hoặc artifact nhạy cảm khác.
- Sender constraint cần được RS thực thi đúng; cấu hình sai có thể làm mất lợi ích.
- Token và metadata vẫn là dữ liệu cần bảo vệ.
- Credential còn có thể bị lộ tại vị trí khác cùng với khóa/proof.

**Không dùng sender constraint làm lý do cho phép log raw access token.**

## 13. Resource Server vẫn phải kiểm tra quyền nếu token bị sao chép

Bảo vệ log chỉ là một lớp phòng vệ. RS cần thiết kế sao cho nếu token bị lộ, mức tác động vẫn được giới hạn bởi:

1. **Issuer/AS đáng tin cậy:** không introspect token ở endpoint do client tùy ý cung cấp.
2. **`active=true`:** token thực sự được AS xác nhận còn hoạt động qua introspection hoặc cache còn hiệu lực.
3. **Audience:** token dành cho đúng RS, không dùng token Billing tại Orders.
4. **Scope:** chỉ chấp nhận những thao tác AS đã cấp.
5. **Expiry/revocation:** không dùng token đã hết hạn/thu hồi theo bằng chứng tin cậy.
6. **Object-level/tenant authorization:** một token được cấp để đọc đơn hàng A không tự cho phép đọc mọi đơn hàng.
7. **Sender binding nếu có:** kiểm tra chứng chỉ hoặc DPoP proof phù hợp.

Ví dụ token có `aud=reports-api` và `scope=reports:read` bị lộ. Nếu attacker thử gọi `DELETE /v1/orders/123`, Orders API phải từ chối vì audience và scope không phù hợp. Đây là **defense in depth**, không biện minh cho việc để token trong log.

## 14. Rò rỉ do tracing, metrics và third-party telemetry

Distributed tracing và APM giúp quan sát hệ thống phân tán nhưng có thể thu thập quá nhiều dữ liệu.

### 14.1. Trace attributes

Nên ghi:

```json
{
  "http.request.method": "GET",
  "http.route": "/v1/reports/{id}",
  "http.response.status_code": 401,
  "auth.result": "invalid_token",
  "upstream.service": "authorization-server"
}
```

Tránh các thuộc tính:

```text
http.request.header.authorization = "Bearer <ACCESS_TOKEN>"
url.full = "https://reports.example.test/?access_token=<ACCESS_TOKEN>"
http.request.body = "token=<OPAQUE_ACCESS_TOKEN>"
exception.message = "Request failed with Authorization: Bearer <ACCESS_TOKEN>"
```

Các dòng trên là **ví dụ lỗi đã che credential**, không phải giá trị nên xuất hiện trong trace.

Nếu dùng auto-instrumentation, hãy kiểm tra **tên attribute và cấu hình capture** của thư viện thực tế. Không thể giả định “OpenTelemetry/APM luôn tự ẩn Authorization” trong mọi runtime/plugin.

### 14.2. Metrics labels và cardinality

Không tạo:

```text
requests_total{access_token="<ACCESS_TOKEN>"} 1
```

Token thường khác nhau giữa client hoặc phiên, khiến số lượng label values tăng rất nhanh; hậu quả vừa là **rò rỉ credential** vừa là **bùng nổ cardinality**.

Nên dùng:

```text
api_auth_decisions_total{route="/v1/reports/{id}",decision="denied",reason="invalid_token"} 1
```

Các label phải đến từ tập giá trị được quản lý (route template, reason enum), không trực tiếp từ request hay token metadata không giới hạn.

### 14.3. Third-party APM và data residency

Khi telemetry được gửi tới dịch vụ bên ngoài:

- Xác định nhà cung cấp có thu thập header, body, query hay exception object không.
- Áp dụng filtering trước khi dữ liệu rời trust boundary.
- Kiểm soát quyền xem dashboard, export, retention và vùng lưu dữ liệu.
- Kiểm thử cả error capture, retry, screenshot/HAR và chế độ troubleshooting.

Việc truyền token sang bên thứ ba thông qua APM không biến token thành “chỉ là thông tin vận hành”. Nó có thể trở thành credential đã lộ ngoài miền kiểm soát của tổ chức.

## 15. Quy trình xử lý sự cố khi token đã lọt vào log

Giả sử phát hiện ứng dụng đã ghi `Authorization: Bearer <ACCESS_TOKEN>` vào centralized logging. Hệ thống cần **ứng phó như với credential exposure**, không chỉ sửa logger.

### 15.1. Bước 1 — Xác nhận và khoanh vùng, không nhân bản secret

- Dùng các công cụ tìm kiếm/báo cáo có quyền để xác định **thời gian**, dịch vụ và phiên bản gây lộ.
- Tránh copy nguyên token vào ticket, chat, email, ảnh chụp hoặc file điều tra mới.
- Xác định hệ thống nào đã nhận dữ liệu: stdout, agent, collector, SIEM, archive, APM, vendor.
- Xác định đó là access token, refresh token, client secret, code, DPoP proof hay credential khác; mỗi loại có hậu quả khác nhau.
- Hạn chế ngay quyền đọc/export dữ liệu bị ảnh hưởng theo quy trình ứng phó.

### 15.2. Bước 2 — Cắt nguồn phát sinh

Tắt hoặc sửa logging raw headers/body, cấu hình gateway/APM redaction, loại bỏ dòng debug không an toàn, thực thi allowlist ở source.

**Chỉ ẩn một dashboard không đủ** nếu collector vẫn đang thu thập raw token.

### 15.3. Bước 3 — Thu hồi và giảm tác động

Với bearer access token bị lộ:

- Xác định token có thể còn active hay không thông qua cơ chế quản trị bảo mật, không sao chép raw token tràn lan.
- **Thu hồi access token** theo chính sách AS/RFC 7009 hoặc cơ chế quản trị có thẩm quyền.
- Nếu refresh token, client credential hoặc grant cũng có thể bị lộ, xử lý và **rotate/revoke** từng credential liên quan theo phạm vi thực tế.
- Giới hạn truy cập vào những endpoint/tenant liên quan; có thể tạm khóa chức năng hoặc client có rủi ro cao nếu cần.
- Cân nhắc invalidation cache introspection và TTL thực tế tại RS để giảm cửa sổ tiếp tục chấp nhận token.

**Thu hồi một refresh token không bảo đảm mọi access token đã cấp tự bị thu hồi**, trừ khi AS có chính sách cascade tương ứng. Cần kiểm tra tác động và hành vi thật của AS.

### 15.4. Bước 4 — Xử lý các bản sao log và điều tra

- Áp dụng quy trình xóa/che dữ liệu hoặc giảm quyền truy cập đối với log, archive, backup, exports và support bundles trong phạm vi có thể.
- Liên hệ chủ sở hữu hệ thống quan sát hoặc bên thứ ba nếu có dữ liệu đã gửi ra ngoài.
- Giữ lại bằng chứng **đã được tối thiểu hóa/redact** theo yêu cầu điều tra và tuân thủ; tránh phát tán thêm secret.
- Tìm dấu hiệu truy cập bất thường sau thời điểm lộ theo request ID, issuer/client ID và dữ liệu audit được phép.
- Ghi rõ thời điểm token bị revoke và độ trễ đến khi RS ngừng chấp nhận.

**Xóa log không thu hồi token. Thu hồi token không tự xóa bản sao log.** Hai công việc cần được xử lý riêng.

### 15.5. Bước 5 — Rút kinh nghiệm và kiểm thử hồi quy

Sau khi khắc phục:

1. Thêm test chống log secret tại đúng code path gây lỗi.
2. Rà soát proxy, collector và APM configuration.
3. Kiểm tra cấu hình log level có thể bị bật lại khi sự cố xảy ra.
4. Cập nhật policy retention/access cho log nhạy cảm.
5. Thực hiện diễn tập revoke/rotation và kiểm tra cửa sổ stale cache.

## 16. Tình huống xuyên suốt: Reports API vô tình log token

**Bối cảnh:** Inventory Worker dùng Client Credentials Grant xin opaque access token từ AS. Token có audience `reports-api`, scope `reports:read`, TTL 15 phút. Reports API dùng introspection và cache kết quả `active:true` trong tối đa 20 giây.

### 16.1. Lỗi bắt đầu thế nào?

Một developer bật debug trong HTTP middleware:

```typescript
// SAI: request object có thể chứa Authorization.
logger.debug({ request: req }, "incoming request");
```

Trong môi trường production, logger serialize header và đẩy log lên centralized logging. Một record có thể chứa:

```json
{
  "message": "incoming request",
  "method": "GET",
  "path": "/v1/reports/inventory",
  "headers": {
    "authorization": "Bearer <OPAQUE_ACCESS_TOKEN>"
  }
}
```

Token trong ví dụ đã được thay bằng placeholder; lỗi ở đây là **thiết kế ghi toàn bộ request**, không phải độ dài hay encoding của token.

### 16.2. Vì sao nguy hiểm?

1. Worker gửi token tới RS qua HTTPS — đường truyền được bảo vệ.
2. RS vô tình sao chép token vào log.
3. Nhiều người hoặc hệ thống có quyền đọc log hơn quyền sử dụng Reports API.
4. Một bên có token có thể thử trình bày nó với Reports API trong thời hạn còn hiệu lực.
5. RS có introspection và audience/scope/object policy, nên có thể từ chối một số request, **nhưng token bị lộ vẫn là vấn đề**.

### 16.3. Khắc phục code

Thay logging raw request bằng event có allowlist:

```typescript
logger.info({
  event: "reports.request_completed",
  request_id: trustedRequestId,
  route: "/v1/reports/inventory",
  method: "GET",
  status_code: 200,
  auth_result: "allowed",
  duration_ms: 18
});
```

Đội vận hành đồng thời:

- Tắt raw request logging ở tất cả Reports API instances.
- Xác định những log sinks đã nhận token.
- Thu hồi credential bị lộ theo chính sách AS; cân nhắc các token liên quan.
- Xác minh RS ngừng chấp nhận token sau revoke/invalidation/TTL.
- Rà lại client và AS để chắc chắn token response/introspection request cũng không bị log.

### 16.4. Kết luận từ ca này

**Không thể kết luận rủi ro bằng câu “token đã được mã hóa ngẫu nhiên nên không ai hiểu”.** Giá trị bearer token tự nó là năng lực yêu cầu truy cập. Cần kiểm soát bản sao token bất cứ nơi nào dữ liệu được thu thập.

## 17. Kiểm thử tự động để phát hiện log chứa token

Một chiến lược kiểm thử phải bao phủ **tất cả nguồn telemetry**, không chỉ logger trong ứng dụng.

### 17.1. Dùng token giả có marker riêng

Trong test, tạo **synthetic token không được AS thật phát hành**, ví dụ:

```text
TEST_BEARER_SECRET_SHOULD_NOT_APPEAR_IN_LOGS
```

Đây là marker kiểm thử, không dùng làm bearer credential thật. Gửi marker qua những code path tương ứng, sau đó tìm trong log được capture **chỉ trong môi trường test**.

Nếu test cần kiểm tra luồng token **active**, hãy dùng AS giả hoặc token chỉ có hiệu lực trong hệ thống test cô lập; không dùng token production.

### 17.2. Các lớp cần test

| Tình huống | Kỳ vọng |
| --- | --- |
| `Authorization: Bearer <TEST_TOKEN>` đi qua RS | Không xuất hiện token trong app log |
| Request có nhiều Authorization headers | RS từ chối theo policy; logger không ghi raw headers |
| Token ở query `access_token` dù API không chấp nhận | Query được loại/che khỏi log và traces |
| Introspection request chứa `token` trong form body | AS và RS HTTP client log không chứa raw token |
| Token endpoint response có `access_token` và `refresh_token` | Không ghi response body vào app/APM logs |
| Revocation request có tham số `token` | Không ghi body |
| Client secret trong Basic header của RS khi introspect | Không ghi Authorization header |
| HTTP client ném exception khi có bearer header | Error logger không serialize request config |
| API trả `401 invalid_token` | Log chỉ có reason enum, không có credential |
| API trả `403 insufficient_scope` | Không ghi token; có thể ghi scope cần theo policy |
| APM bật capture headers | Header Authorization được exclude/redact |
| Distributed trace thu thập `url.full` | URL có query nhạy cảm không được xuất |
| Gateway/WAF block một request lỗi | WAF event không chứa token raw |
| Token bị log trong HTTP client retry | Không có bản sao ở retry/exception logger |
| Token bị gửi từ browser devtools dưới dạng HAR | Quy trình support yêu cầu redact trước chia sẻ |
| Cache key sử dụng raw token | Không xuất hiện key dạng credential |
| Metrics có label token hoặc fingerprint | Test/validation từ chối label cardinality cao |
| Bật log level DEBUG tạm thời | Secret vẫn không xuất hiện |
| Token bị thu hồi | API từ chối sau giới hạn cache policy đã xác định |
| AS timeout, cache introspection hết hạn | RS không tự cấp quyền |

### 17.3. Ví dụ kiểm tra log output trong test

```typescript
// Pseudocode. Capture mọi output của logger/collector TEST.
const marker = "TEST_BEARER_SECRET_SHOULD_NOT_APPEAR_IN_LOGS";

// Test HTTP request chứa marker; server sẽ từ chối token không hợp lệ.
await sendTestRequest({
  headers: { Authorization: "Bearer " + marker }
});

const logs = getCapturedTestLogs();

// Tìm toàn bộ log/trace payload test ở dạng được ghi thật.
if (logs.includes(marker)) {
  throw new Error("Credential leaked into telemetry");
}
```

**Giới hạn:** test này phát hiện marker nguyên chuỗi, không tự động phát hiện token đã bị encode, chia nhỏ hoặc chỉ log ở một dịch vụ trung gian ngoài vùng capture. Kết hợp **schema review**, thử nghiệm staging của ingress/collector và kiểm tra collector export để tăng độ bao phủ.

### 17.4. Không để secret scanner thành nguồn rò rỉ mới

Khi chạy secret scanning trên log:

- Không xuất nguyên chuỗi token bị phát hiện vào báo cáo hoặc console.
- Chỉ đưa ra loại secret, nguồn, vị trí đã hạn chế quyền và correlation ID an toàn.
- Đừng gửi toàn bộ log nhạy cảm tới bên thứ ba chưa được phê duyệt.
- Phân biệt credential đang active với token placeholder trong test, nhưng luôn ưu tiên xử lý an toàn khi chưa chắc chắn.

## 18. Logging policy và quyền truy cập kho log

Ngăn log token cần phối hợp kỹ thuật với quy trình quản trị.

### 18.1. Nguyên tắc least privilege cho log

Không phải ai có quyền debug backend cũng cần được đọc tất cả telemetry có danh tính người dùng hoặc metadata token. Áp dụng:

- Role-based access control cho log, traces, dashboard và export.
- Phân tách môi trường development, staging và production.
- Audit các lần đọc/export dữ liệu nhạy cảm.
- Retention theo mục đích, giới hạn thời gian cần lưu.
- Mã hóa dữ liệu khi truyền/lưu và quản lý khóa.
- Quy trình xử lý incident, legal hold và dữ liệu phải xóa khi hợp pháp.

**Mã hóa log không thay thế việc tránh ghi token.** Người có quyền giải mã log hoặc nhà cung cấp telemetry vẫn có thể đọc bản sao credential.

### 18.2. Chính sách cấu hình theo lớp

| Lớp | Thiết kế đề xuất |
| --- | --- |
| Client HTTP | Không log request/response body có credential; không bật wire logging với token thật |
| Gateway | Dùng route template, status, latency; không log Authorization/Cookie/query bí mật |
| RS | Structured allowlist; không serialize request/error object |
| AS token endpoint | Audit cấp token bằng ID/metadata an toàn; không log access/refresh token |
| AS introspection | Ghi quyết định và độ trễ, không log `token` hay caller secret |
| Telemetry collector | Redact theo field trước khi export; giới hạn destinations |
| APM/traces | Header/body capture theo allowlist; không lưu `url.full` chứa token |
| SIEM/log store | RBAC, retention, audit/export controls và incident workflow |
| Support process | HAR/cURL/screenshot phải được redact; không copy raw token vào ticket |

### 18.3. Một log event đạt yêu cầu

```json
{
  "event": "oauth.resource_access",
  "request_id": "req-849",
  "service": "reports-api",
  "route": "GET /v1/reports/{id}",
  "status_code": 403,
  "auth_decision": "denied",
  "auth_reason": "object_policy_denied",
  "introspection_source": "cache",
  "duration_ms": 25
}
```

Event này đủ để biết **một request bị từ chối ở lớp phân quyền dữ liệu**, mà không đưa ra credential để người đọc log thử sử dụng.

## 19. Các lỗi thiết kế thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách sửa |
| --- | --- | --- |
| Log mọi request khi `DEBUG=true` | Authorization, Cookie và query token bị sao chép | Allowlist không phụ thuộc log level |
| Chỉ redact chuỗi bắt đầu bằng `Bearer` | Bỏ sót token endpoint/introspection body | Redact theo field và schema |
| Log `req.headers` để điều tra 401 | Ghi raw Authorization | Chỉ ghi reason enum và request ID |
| Log HTTP client error object | Có thể chứa request config/headers | Phân loại lỗi và log trường an toàn |
| Log toàn bộ token response | Lộ access/refresh token | Audit bằng metadata/ID nội bộ |
| Log toàn bộ introspection response | Lộ dữ liệu user, client, scope | Tối thiểu hóa và che PII |
| Cho token vào URL vì “URL-safe” | Rò qua access log/history | Dùng header Bearer qua TLS |
| Dùng raw token làm Redis/cache key hiển thị | Lộ qua monitoring/backup | Dùng HMAC key derivation |
| Dùng SHA-256 token trong metric label | Liên kết rộng và cardinality lớn | Dùng enum/route labels; fingerprint chỉ khi cần |
| Cho phép APM thu headers ở production | Credential rời trust boundary | Cấu hình field filtering trước export |
| Chỉ xóa dashboard khi phát hiện leak | Queue/archive/backup vẫn chứa token | Incident response đầy đủ và revoke |
| Thu hồi refresh token và nghĩ access token tự hết | Có thể vẫn active | Kiểm tra cascade policy, revoke liên quan |
| Nghĩ opaque token không có dữ liệu nên được log | Bearer vẫn là credential | Bảo vệ opaque như secret |
| Nghĩ mTLS/DPoP cho phép log token | Có thể còn metadata/proof và cấu hình sai | Không log raw token dù có sender constraint |
| AS timeout thì bỏ qua introspection | Fail open | Cache còn hạn hoặc lỗi tạm thời |
| Ghi log cả `sub`/username không giới hạn | Rủi ro riêng tư và tuân thủ | Tối thiểu hóa, RBAC, retention |

## 20. Checklist triển khai

### Tại OAuth client

- [ ] Access token và refresh token không nằm trong client HTTP debug logs.
- [ ] Không đưa bearer token vào URL, query parameter, crash report hoặc support ticket.
- [ ] Không serialize token response đầy đủ vào console/log.
- [ ] Lưu credential theo threat model của client; không copy token vào artifact CI.
- [ ] Khi gặp lỗi HTTP, không in nguyên cURL command kèm Authorization header.

### Tại Authorization Server

- [ ] Token endpoint request/response được redact trước khi log/export.
- [ ] Introspection request không log tham số `token` hoặc credential caller.
- [ ] Revocation endpoint không log token cần thu hồi.
- [ ] Metadata introspection chứa PII chỉ được cấp cho RS có quyền và lưu log tối thiểu.
- [ ] Có cơ chế revoke/rotate token bị lộ và kiểm tra cache propagation.
- [ ] Không lưu raw token ngoài nơi thật sự bắt buộc theo kiến trúc.

### Tại Resource Server

- [ ] API Gateway/Ingress không log Authorization header, raw query và body có credential.
- [ ] Logger chỉ ghi field trong allowlist; không serialize toàn bộ HTTP request/response.
- [ ] Error handler/APM/tracing được kiểm thử với credential marker.
- [ ] Metrics không có token hoặc token fingerprint trong label.
- [ ] RS vẫn xác minh `active`, issuer, audience, scope và quyền object/tenant.
- [ ] Cache introspection không để lộ token qua tên key/log.
- [ ] Không biến lỗi introspection thành `active=true`.
- [ ] Có dashboard/alert theo lỗi xác minh và bất thường nhưng không đưa secret vào telemetry.

### Tại bộ phận vận hành

- [ ] Log store có RBAC, retention, encryption và kiểm soát export.
- [ ] Có quy trình xử lý token lộ, bao gồm revoke, cache invalidation và kiểm tra bản sao log.
- [ ] Có test hồi quy cho ingress, AS, RS, tracing và APM.
- [ ] Có tiêu chuẩn tạo HAR/support bundle đã redact.
- [ ] Có diễn tập tình huống token còn hạn bị phát hiện trong log production.

## 21. Câu hỏi tự kiểm tra

1. Vì sao một opaque access token không chứa claims đọc được vẫn không được phép xuất hiện trong log?
2. Authorization header được gửi qua HTTPS có nghĩa việc log header ở RS an toàn không?
3. Vì sao token đặt trong query parameter thường dễ rò rỉ hơn đặt trong Authorization header?
4. Tại sao chỉ dùng regex che `Bearer ...` chưa đủ để bảo vệ token endpoint và introspection?
5. Một HTTP exception object có thể chứa credential ở những nơi nào?
6. Vì sao nên dùng route template thay vì `req.originalUrl` trong access log?
7. Hệ thống có thể dùng metadata nào để phân tích `401` và `403` mà không cần raw token?
8. Khi nào HMAC fingerprint có thể hữu ích, và vì sao không nên dùng fingerprint làm metric label?
9. Token bị lộ trong log rồi xóa log có đủ khắc phục không?
10. Thu hồi refresh token có luôn thu hồi mọi access token đã cấp không?
11. Khi AS timeout, RS có được chấp nhận request nhờ token đã có trong log hay không?
12. Sender-constrained token như mTLS/DPoP có làm việc log raw access token trở nên an toàn không?

## 22. Ghi nhớ

**Bearer token trong log là một dạng rò rỉ credential.** Opaque access token có thể không tiết lộ trực tiếp scope hoặc danh tính, nhưng **ai có chuỗi token còn hiệu lực vẫn có thể thử dùng nó tại Resource Server**. TLS bảo vệ token trên đường truyền, không bảo vệ những bản sao đã bị ghi vào log, trace, APM, metric hoặc support artifact.

**Ngăn ngừa tại nguồn là ưu tiên hàng đầu:** chỉ log các trường đã được phê duyệt, dùng route template và reason enum, không serialize HTTP request/response hoặc error object, và cấu hình filtering tại gateway cùng telemetry collector. Nếu cần liên kết sự kiện theo token, cân nhắc **HMAC fingerprint** có kiểm soát thay vì raw token.

Khi đã có bằng chứng token lọt vào log, cần **cắt nguồn rò rỉ, khoanh vùng các bản sao, thu hồi/rotate credential theo chính sách và kiểm thử hồi quy**. Đồng thời, RS phải tiếp tục kiểm tra **introspection, active, audience, scope, expiry, revocation và quyền tài nguyên**, xử lý outage theo nguyên tắc **không cấp quyền khi không đủ bằng chứng xác minh**.

### Tài liệu chuẩn tham khảo

- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): phương thức trình bày Bearer, các nguy cơ rò rỉ và yêu cầu bảo vệ token.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): token endpoint, access/refresh token, scope và bảo vệ credential.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): request chứa tham số `token`, `active` và metadata có quyền truy cập.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi access/refresh token bị lộ.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): giới hạn audience/resource khi cấp access token.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): hạn chế dùng token bị sao chép bằng certificate binding.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained access token và proof.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): các khuyến nghị bảo vệ access token và phòng ngừa replay.
