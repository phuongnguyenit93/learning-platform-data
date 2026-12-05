# Mask token: che giấu OAuth credential trong log, trace và giao diện vận hành

**Mask token** là kỹ thuật **che, cắt bỏ hoặc thay thế giá trị token nhạy cảm** khi token có nguy cơ xuất hiện ở log, trace, thông báo lỗi, metric, giao diện hỗ trợ, ảnh chụp màn hình hay dữ liệu xuất báo cáo. Với **opaque access token trong OAuth 2.0**, chuỗi token thường không chứa claim đọc được, nhưng **bản thân chuỗi vẫn là credential có khả năng cấp quyền**. Vì vậy việc “không đọc hiểu được token” **không có nghĩa có thể ghi token nguyên văn**.

Bài **“Mask token”** thuộc chương **Token leakage** của module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Bài hướng dẫn phân biệt **masking, redaction, fingerprint, hashing, encryption và revocation**; xác định nơi token rò rỉ, bảo vệ `Authorization` header, OAuth token endpoint, introspection, cache, metrics và APM; xây dựng quy tắc ghi log an toàn, kiểm thử tự động và ứng phó khi token thực sự bị lộ. Các ví dụ gắn với **Resource Server (RS)** xác minh opaque token qua **Authorization Server (AS)** theo **RFC 7662**, đồng thời bảo vệ scope, audience, expiration, thu hồi và khả năng chịu lỗi.

> **Quy tắc mặc định:** **Không ghi access token, refresh token hoặc credential OAuth nguyên văn vào bất kỳ kênh quan sát nào.** Ưu tiên **không thu thập**; nếu không thể tránh một trường nhạy cảm ở cấu trúc trung gian, **redact hoàn toàn trước khi phát sinh log**. Chỉ hiển thị một phần token khi có nhu cầu nghiệp vụ đã được phê duyệt và không có phương án an toàn hơn. **Masking không thu hồi token đã bị rò và không bảo vệ token còn nằm nguyên trong bộ nhớ, mạng hoặc database.**

## 1. Vì sao opaque token vẫn phải được che?

Một opaque token có thể trông như:

```text
opq_7N4xQ...                 # ký hiệu minh họa, không phải credential thật
```

AS quản lý mapping từ token đến trạng thái/metadata: chủ thể, client, scope, audience, expiration, revocation và đôi khi sender binding. Khi client gọi API:

```http
GET /orders/42 HTTP/1.1
Host: api.example.com
Authorization: Bearer <opaque-access-token>
```

RS có thể chuyển token đến endpoint introspection đáng tin cậy để xác minh:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
```

**Token trong cả hai request là dữ liệu bảo mật**, dù ở dạng HTTP header hay form body. Nếu bộ ghi log chụp toàn bộ request, token có thể bị sao chép tới APM, kho log tập trung, hệ thống cảnh báo hoặc ticket hỗ trợ.

Một attacker có chuỗi **bearer** access token còn hiệu lực và đúng audience/scope có thể cố sử dụng token ở RS mà không cần giải mã nội dung. Khi token được **sender-constrained** theo mTLS/DPoP, attacker còn phải đáp ứng proof; nhưng **giá trị token vẫn nhạy cảm** và cần được bảo vệ, vì key/proof cũng có thể bị chiếm.

### Bốn nguyên tắc cần thuộc

1. **Opaque không đồng nghĩa không nhạy cảm.**
2. **Đã mask trong UI không đồng nghĩa raw token không bị lộ ở API/log.**
3. **Masking chỉ hạn chế nơi hiển thị/ghi nhận, không thay quyền truy cập và kiểm tra token.**
4. **Token đã bị lộ phải được đánh giá thu hồi**, không chỉ sửa dòng log.

## 2. Masking, redaction, fingerprint, hashing, encryption: khác gì nhau?

| Kỹ thuật | Kết quả điển hình | Mục tiêu chính | Có khôi phục token gốc? |
|---|---|---|---|
| **Redaction toàn phần** | `[REDACTED]` | Không tiết lộ giá trị vào log/response | Không từ dữ liệu đã redact |
| **Masking một phần** | `****…AB7q` | Hỗ trợ nhận biết/đối chiếu giới hạn | Không trực tiếp, nhưng lộ một phần giá trị |
| **Truncation** | Chỉ giữ tiền tố/hậu tố | Giảm độ dài hiển thị | Không trực tiếp; vẫn rò một phần |
| **Token fingerprint bằng HMAC** | Chuỗi định danh dẫn xuất có khóa | Correlation/lookup với rủi ro thấp hơn raw token | Không từ fingerprint nếu HMAC dùng đúng |
| **Hash SHA-256 không khóa** | Digest của token | Phát hiện trùng giá trị | Không trực tiếp; có thể bị thử đoán nếu token entropy thấp |
| **Mã hóa AEAD** | Ciphertext + nonce/tag/key version | Lưu trữ có thể giải mã có kiểm soát | **Có**, nếu giữ key/permission |
| **Tokenization** | Alias hoặc handle thay dữ liệu gốc | Tách bí mật khỏi hệ thống tiêu thụ | Có thể qua vault/mapping được cấp quyền |
| **Revocation** | Trạng thái token thành inactive | Cắt hiệu lực credential | Không phải phép che giá trị |

**Không dùng cụm “đã mã hóa rồi nên an toàn để log” làm quy tắc chung.** Ciphertext có thể chứa metadata nhạy cảm, có thể bị giải mã khi key rò, hoặc log vô tình ghi cả key/nonce/secret. Với log nghiệp vụ, **redaction/allowlist thường tốt hơn**.

### Redact trước hay mask một phần?

Ở server logs, tracing, crash dumps và error telemetry: **mặc định redact hoàn toàn**.

Ở giao diện quản trị cần xác định đúng credential: ưu tiên **credential ID/fingerprint nội bộ**. Chỉ khi thực sự cần đối chiếu một phần token theo quy trình hỗ trợ, cân nhắc hiển thị một đoạn ngắn với RBAC, audit, hạn mức và retention. **Giữ 4–8 ký tự cuối không phải cơ chế ẩn danh tuyệt đối**, đặc biệt khi token ngắn, có định dạng hoặc prefix mang thông tin.

## 3. Mục tiêu và phi mục tiêu của Mask token

### Mục tiêu

- Ngăn credential OAuth lọt vào log, metric, trace, báo lỗi và công cụ hỗ trợ.
- Ngăn việc **chụp nguyên HTTP request/response** làm phát tán Bearer/Basic header và token response body.
- Hỗ trợ correlation vận hành **mà không sử dụng token gốc**.
- Hạn chế bề mặt rò rỉ khi exception, retry, timeout hoặc dependency bị lỗi.
- Giữ được khả năng phát hiện introspection failure, token expired, revoked, scope mismatch và cache issues.
- Phân biệt dữ liệu người dùng có thể truy cập và dữ liệu chỉ operator/security được xem.

### Phi mục tiêu

- Masking **không mã hóa đường truyền**: vẫn cần HTTPS/TLS.
- Masking **không xác thực** người gửi request hoặc chống sử dụng token bị đánh cắp.
- Masking **không làm token bị thu hồi** tại AS.
- Masking **không giảm quyền scope/audience** của token đã phát hành.
- Masking **không thay thế** token lifetime, sender constraint, RBAC hoặc secret manager.
- Masking **không tự xóa dữ liệu đã lọt vào log trong quá khứ**.
- Masking **không đảm bảo chống lộ qua memory dump, browser extension, thiết bị bị xâm nhập hoặc network capture**.

**Thiết kế đúng cần kiểm soát toàn bộ vòng đời credential**, còn masking là một lớp **giảm khả năng lộ thông tin trong quá trình quan sát và vận hành**.

## 4. Các loại credential phải được đưa vào chính sách

| Tên trường/nguồn | Ví dụ ngữ cảnh | Mức bảo vệ |
|---|---|---|
| `access_token` | OAuth token response | Redact toàn phần |
| `refresh_token` | Token endpoint/BFF secure store | Redact toàn phần, ưu tiên không thu thập |
| `id_token` | OpenID Connect response | Không log raw JWT/claims không cần thiết |
| `Authorization: Bearer` | Client → RS | Redact giá trị |
| `Authorization: Basic` | RS → introspection; client → AS | Redact toàn bộ header hoặc credential |
| `client_secret` | Client credentials/token endpoint | Redact toàn phần |
| `client_assertion` | Private-key JWT client authentication | Redact toàn phần |
| `registration_access_token` | Dynamic client registration management | Redact toàn phần |
| `token` | RFC 7662 introspection, RFC 7009 revocation | Redact toàn phần nếu là token form value |
| `code` | Authorization code callback | Không log raw code; là credential ngắn hạn |
| `state` | OAuth redirect callback | Không log raw nếu dùng để chống CSRF/correlation bảo mật |
| `code_verifier` | PKCE token request | Redact toàn phần |
| `DPoP` | DPoP proof header | Không log raw proof; chứa chứng cứ/ngữ cảnh mật mã |
| `Cookie` / `Set-Cookie` | Browser/BFF session | Redact toàn phần |
| `X-API-Key` và biến thể | Các API phụ trợ | Redact |
| `x-client-cert` nếu chứa context | TLS gateway/ingress | Không log certificate/context tùy ý |

**Không phải mọi trường có chữ “token” đều là credential**, nhưng **không được loại một trường nhạy cảm khỏi chính sách chỉ vì tên khác `access_token`**. Hệ thống có thể dùng alias như `auth`, `bearer`, `rt`, `credential`, `secret` hoặc field do SDK tạo.

### Access token và refresh token khác nhau về hậu quả

**Access token** thường có thời hạn ngắn và audience/scope giới hạn. Nếu lộ khi còn hạn, kẻ giữ token có thể cố sử dụng nó theo quyền được cấp.

**Refresh token** được dùng tại AS để xin access token mới, thường sống lâu hơn và rủi ro cao. Nếu refresh token bị lộ, có thể phải thu hồi **refresh token family/grant** và đánh giá việc access token đã phát hành, tùy chính sách rotation/sender constraint. Vì vậy **đừng chỉ redact Bearer header mà bỏ quên `refresh_token` trong token response**.

## 5. Phân tích đường đi của token để tìm bề mặt rò rỉ

```mermaid
flowchart LR
    C["OAuth client / BFF"] -->|"POST /token"| AS["Authorization Server"]
    AS -->|"AT / RT response"| C
    C -->|"Authorization: Bearer AT"| G["API Gateway"]
    G -->|"Bearer AT"| RS["Resource Server"]
    RS -->|"POST /introspect token=AT"| AS
    AS -->|"active + scope + aud + exp"| RS
    C -.-> L[("Logs / APM / Trace")]
    G -.-> L
    RS -.-> L
    AS -.-> L
    RS -.-> K[("Cache / Retry / Dumps")]
    AS -.-> K
    L --> O["Support / SIEM / Alert"]
```

**Tuyến xử lý thật** (đường liền) phải nhận raw token tại những thành phần được cấp quyền, nếu không xác thực sẽ thất bại. **Tuyến quan sát** (đường nét đứt) nên chỉ nhận **metadata an toàn hoặc dữ liệu đã redact**.

### Những điểm dễ bị bỏ sót

1. Reverse proxy access log chứa `$request` hoặc full URL.
2. SDK HTTP client bật debug: request headers + form body.
3. HTTP 401 handler in toàn bộ `req` vào logger.
4. Exception ghi `JSON.stringify(response)` của token endpoint.
5. Introspection request `token=...` bị gửi vào tracing span attributes.
6. Gateway truyền nguyên authorization header tới monitoring agent.
7. Redis/DB error dump chứa raw cache key hoặc serialized session.
8. Browser console, React DevTools, Sentry frontend gửi state có token.
9. CI test failure hiển thị token response đầy đủ.
10. Support copy/paste token vào ticket, chat hoặc screenshot.
11. Retry queue/dead-letter queue lưu nguyên HTTP body.
12. Crash report/process memory snapshot lưu secret.

**Mask token phải được áp dụng ở nhiều lớp**, vì một pipeline log có thể **bypass** lớp ứng dụng.

## 6. Đừng nhầm “mask trong log” với “mask trên HTTP request thật”

Một API vẫn cần Bearer token thật để RS xác minh:

```http
Authorization: Bearer <access-token-that-client-actually-holds>
```

Nếu middleware thay giá trị này bằng `[REDACTED]` **trước khi thực hiện authentication**, RS sẽ không thể xác minh token gốc.

**Mẫu đúng:**

```text
incoming_request
  -> read Authorization header trong auth middleware
  -> validate token qua AS/cache tin cậy
  -> build safe audit object riêng
  -> logger receives [REDACTED] hoặc không nhận header
  -> business handler chỉ chạy khi auth/authorization đạt
```

**Mẫu sai:**

```text
request.headers.authorization = "[REDACTED]"
then introspect(request.headers.authorization)
```

Masking phải áp dụng ở **điểm ghi/hiển thị**, không phá nội dung credential cần dùng trong đường xác thực. Việc biến đổi request gốc còn có thể gây lỗi race khi các middleware chia sẻ object.

## 7. Nguyên tắc tối ưu: allowlist logging trước, scrubber sau

Nhiều đội bắt đầu bằng ý tưởng “log toàn bộ request rồi dùng regex xóa token”. Cách đó rủi ro vì token có thể xuất hiện trong field mới, stack trace hoặc chuỗi lồng nhau.

**Kiến trúc ưu tiên:**

1. **Không log HTTP body và headers theo mặc định.**
2. Tạo **structured audit event** chỉ chứa field đã được phê duyệt: request ID, route template, status code, outcome category, caller/service identity đã xác minh.
3. Chỉ dùng **sanitizer dự phòng** cho những object bắt buộc đi qua diagnostics.
4. Đặt kiểm soát thứ cấp ở collector/APM/SIEM; **không xem collector là lớp duy nhất**.
5. Kiểm thử tất cả điểm phát log trên happy path và failure path.

### Vì sao allowlist tốt hơn denylist?

| Chiến lược | Lợi điểm | Hạn chế |
|---|---|---|
| **Allowlist**: chỉ chọn field an toàn | Không cần đoán mọi tên secret mới | Cần thiết kế sự kiện, tránh log quá ít |
| Denylist field names | Dễ dùng khi đã có structured objects | Bỏ sót tên mới/lồng nhau/chuỗi không có key |
| Regex theo mẫu Bearer | Bắt một số chuỗi vô tình bị stringify | Không bao phủ mọi encoding/format/split line |
| Post-processing ở SIEM | Bảo vệ khi nguồn chưa sửa kịp | Secret đã đi qua agent/network/storage trung gian |
| Manual review | Có thể nhận ra trường hợp hiếm | Không đủ để bảo đảm khi traffic lớn |

**Không khẳng định regex có thể bảo đảm 100% credential được che** trong mọi format. Masking bằng mẫu nhận dạng là **defense in depth**, không phải biện pháp duy nhất.

## 8. HTTP request headers: redact toàn bộ trường nhạy cảm

Một log **không an toàn**:

```text
request_id=req-101 GET /orders/42
Authorization: Bearer <sensitive-opaque-token>
Cookie: __Host-session=<sensitive-session-id>
X-API-Key: <sensitive-api-key>
```

Log **nên có**:

```json
{
  "request_id": "req-101",
  "method": "GET",
  "route": "/orders/{id}",
  "status_code": 200,
  "auth_result": "validated",
  "duration_ms": 24
}
```

Nếu buộc phải log tên headers để chẩn đoán, **chỉ log header names hoặc boolean presence**:

```json
{
  "request_id": "req-101",
  "bearer_present": true,
  "authorization_header": "[REDACTED]",
  "cookie_header": "[REDACTED]"
}
```

**Đừng giữ tiền tố `Bearer ` rồi phần token đầu dài 32 ký tự** để “debug”. Đối với phần lớn log, chỉ cần biết header có hiện diện và parser outcome, không cần bất kỳ byte token nào.

### Header names không phân biệt hoa thường

Hệ thống HTTP phải xử lý các tên như `Authorization`, `authorization`, `AUTHORIZATION` theo quy tắc header tương ứng. Sanitizer chỉ mask đúng chữ hoa có thể bỏ sót token từ proxy/framework khác.

Tương tự, các credential có thể nằm trong `Proxy-Authorization`, `DPoP`, `X-Api-Key`, hoặc custom header đã được đội security xác nhận. Cần kiểm kê thực tế thay vì giả định một tên duy nhất.

## 9. OAuth token endpoint: response là một nguồn rò rỉ lớn

Một AS có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<opaque-access-token>",
  "token_type": "Bearer",
  "expires_in": 600,
  "refresh_token": "<refresh-token>",
  "scope": "orders:read"
}
```

**RFC 6749 yêu cầu các token response có cache-control chống lưu trữ không phù hợp**. Tuy vậy, HTTP `Cache-Control: no-store` không tự ngăn SDK/application logger chụp toàn bộ body.

**Ví dụ log nguy hiểm:**

```typescript
const response = await tokenHttpClient.post("/oauth2/token", form);
logger.debug({ response: response.data }, "token response"); // KHÔNG AN TOÀN
```

**Thay bằng sự kiện an toàn:**

```typescript
logger.info({
  event: "oauth_token_issued",
  client_id: authenticatedClientId,
  grant_type: validatedGrantType,
  scopes: approvedScopeNames,
  expires_in_seconds: validatedExpiresIn,
  has_refresh_token: typeof response.data.refresh_token === "string",
  request_id: serverRequestId
});
```

Đây là cấu trúc minh họa. Ngay cả metadata như `client_id`, scopes và `expires_in` cũng cần giới hạn truy cập theo chính sách dữ liệu và không nên log khi không cần.

**Không ghi raw `code_verifier`, `authorization_code` hoặc `client_assertion` của request đổi token** để debug lỗi `invalid_grant`/`invalid_client`.

## 10. Introspection request: trường có tên chung `token` vẫn là credential

Trong RFC 7662, token nằm ở body form-urlencoded:

```http
POST /oauth2/introspect HTTP/1.1
Authorization: Basic <rs-client-auth-secret>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
```

Ở đây có **hai loại credential riêng**:

- `token=...` là **access token đang được kiểm tra**.
- `Authorization: Basic ...` là **credential của RS đối với AS**.

Nếu introspection logs để lộ cả hai, attacker vừa có thể thử dùng token ở API, vừa có thể lạm dụng quyền introspect của RS.

### Audit introspection tốt

```json
{
  "event": "oauth.introspection.completed",
  "request_id": "req-c94e",
  "caller_rs": "orders-rs",
  "token_type_hint": "access_token",
  "outcome": "inactive",
  "duration_ms": 8
}
```

Với AS trả `{"active":false}`, đừng tự ghi `reason:"expired"` nếu hệ thống không có bằng chứng về nguyên nhân. Có thể phân loại **nội bộ** chi tiết hơn khi thật sự có trạng thái có thẩm quyền, nhưng tuyệt đối không cần raw token trong log.

### Response introspection cũng cần tối thiểu hóa

```json
{
  "active": true,
  "client_id": "orders-bff",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "exp": 1924992000
}
```

Dù response không có token gốc, nó có thể chứa **PII và metadata phân quyền**. Đừng log nguyên JSON introspection theo mặc định. Tạo event an toàn với `active`, caller, latency và lỗi đã phân loại; tránh lưu `sub`, `aud` nếu không có nhu cầu vận hành.

## 11. Revocation endpoint và logout: đừng để thao tác bảo mật tạo leak

Khi client gọi **RFC 7009 Token Revocation**:

```http
POST /oauth2/revoke HTTP/1.1
Authorization: Basic <client-auth-credential>
Content-Type: application/x-www-form-urlencoded

token=<sensitive-refresh-token>&token_type_hint=refresh_token
```

Nếu logger phát request body đầy đủ, **chính thao tác thu hồi credential bị nghi rò** lại tạo thêm bản sao token trong log.

### Quy tắc

- Trước khi gọi revoke: không log `token`, `refresh_token` hoặc `Authorization`.
- Sau khi gọi revoke: chỉ log **outcome**, thời gian, client/operation ID đã được cho phép.
- HTTP 200 từ revocation endpoint **không chứng minh** mọi RS đã loại cache `active:true`.
- Nếu revocation request timeout, không tự kết luận token đã thu hồi hay chưa; cần quy trình kiểm chứng an toàn.
- Logout BFF phải xóa/vô hiệu session theo chính sách; **không xuất refresh token** trong response logout.
- Incident ticket không nên chứa raw token để “chứng minh đã revoke”; dùng reference an toàn và audit ID.

## 12. URL và query string: vị trí dễ rò vào nhiều hệ thống

Token đi trong URL có thể bị sao chép sang **access logs, browser history, reverse proxy, Referer, analytics, monitoring, link previews và bookmark**.

**Tránh gửi access token kiểu:**

```http
GET /orders?access_token=<sensitive-access-token> HTTP/1.1
Host: api.example.com
```

**Ưu tiên:**

```http
GET /orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <sensitive-access-token>
```

RFC 6750 mô tả một số phương thức truyền Bearer token, nhưng phương thức **query parameter không được khuyến nghị** vì rủi ro lộ, và nên tránh khi có thể dùng Authorization header. Điều đó **không biến header thành an toàn để log**.

### Callback authorization code

```http
GET /callback?code=<authorization-code>&state=<oauth-state> HTTP/1.1
Host: bff.example.com
```

Dù chưa phải access token, `code` là credential ngắn hạn và `state` là dữ liệu phục vụ chống CSRF/correlation. **Không log nguyên query string** của callback OAuth.

### Cách log route an toàn

Thay vì:

```text
GET /callback?code=<secret>&state=<state> -> 302
```

hãy ghi:

```json
{
  "method": "GET",
  "route": "/callback",
  "status_code": 302,
  "oauth_flow_result": "authorization_code_received"
}
```

**Không chỉ xóa `access_token=` mà bỏ qua `token=`, `code=`, `id_token=` hoặc tham số tùy biến.** Với routes có callback nhạy cảm, mặc định **không log query** an toàn hơn blacklist từng tên.

## 13. Giảm rò rỉ ở reverse proxy, gateway và WAF

Một ứng dụng đã sanitize log có thể vẫn bị lộ tại **lớp đứng trước**.

### Các nguồn nguy hiểm

- Access log bao gồm nguyên `request line`, thường chứa query.
- Header logging ở chế độ debug.
- WAF ghi HTTP body khi kích hoạt rule.
- Gateway ghi outbound introspection request/response.
- Error page hoặc audit plugin đưa raw header vào report.
- TLS termination + sidecar capture tạo bản sao credential.

### Chính sách cấu hình nên có

1. **Không log Authorization/Cookie/DPoP/client assertions** ở ingress/egress.
2. Không log URL query đầy đủ trên routes OAuth hoặc các API nhạy cảm.
3. Chỉ log **method + route template** hoặc một normalized endpoint an toàn.
4. Cấu hình **body capture off** hoặc redact **trước khi xuất** ở token/introspection/revocation endpoints.
5. Hạn chế quyền bật chế độ debug trong production, có TTL phê duyệt và audit.
6. Test cả **success, 4xx, 5xx, timeout, rejected WAF request** vì các đường lỗi thường in nhiều dữ liệu hơn.
7. Kiểm tra các biến cấu hình của gateway thực tế; đừng sao chép một snippet từ framework khác rồi tin đã được che.

### Pseudocode policy ở gateway

```yaml
# Pseudocode cấu hình, KHÔNG phải cú pháp chạy trực tiếp cho một gateway.
logging_policy:
  request:
    include_route_template: true
    include_query_string: false
    include_request_body: false
    header_allowlist: ["x-request-id", "traceparent"]
  response:
    include_body: false
    header_denylist:
      - "set-cookie"
      - "authorization"
  sensitive_routes:
    - "/oauth2/token"
    - "/oauth2/introspect"
    - "/oauth2/revoke"
    - "/callback"
  emergency_debug:
    requires_approval: true
    expires_automatically: true
```

**Header allowlist phải do service/gateway định nghĩa, không tự ghi mọi header còn lại.** `traceparent` và request ID cũng có thể là input do client gửi; nên chuẩn hóa/giới hạn trước khi ghi.

## 14. Application logging: ghi kết quả xác thực, không ghi credential

Một RS cần biết **vì sao request bị từ chối**, nhưng không cần token nguyên văn.

### Ví dụ 401 an toàn

```json
{
  "event": "api.authentication.failed",
  "request_id": "req-82f6",
  "method": "GET",
  "route": "/orders/{id}",
  "http_status": 401,
  "reason": "verified_inactive",
  "introspection_source": "trusted-as",
  "duration_ms": 17
}
```

### Ví dụ 503 an toàn

```json
{
  "event": "api.authentication.unavailable",
  "request_id": "req-82f7",
  "route": "/orders/{id}",
  "http_status": 503,
  "reason": "introspection_timeout",
  "duration_ms": 1000
}
```

**Phải phân biệt `active:false` với timeout AS.** Nếu không xác minh được token, RS fail closed; nhưng log `expired` hoặc `revoked` khi không có kết luận là sai dữ liệu vận hành.

### Danh mục reason được kiểm soát

```text
missing_bearer
malformed_bearer
verified_inactive
expired_by_trusted_metadata
invalid_audience
insufficient_scope
sender_binding_mismatch
authorization_denied
introspection_timeout
introspection_protocol_error
introspection_caller_auth_error
```

Danh mục reason là **metadata kết quả**, không phải bản sao raw exception/error body. Thống nhất mã kết quả giúp dashboard điều tra mà không lưu token.

## 15. JavaScript/TypeScript: ví dụ logger allowlist tại Resource Server

Ví dụ dưới đây chỉ dùng **những giá trị server đã quyết định an toàn để ghi**. Không đưa `req`, `res`, raw introspection response hay token response vào logger.

```typescript
type AuthOutcome =
  | "validated"
  | "missing_bearer"
  | "malformed_bearer"
  | "verified_inactive"
  | "invalid_audience"
  | "insufficient_scope"
  | "introspection_timeout"
  | "introspection_protocol_error";

type AuditEvent = {
  requestId: string;
  method: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  routeId: string;           // Server-side route template, không phải raw URL.
  httpStatus: number;
  authOutcome: AuthOutcome;
  durationMs: number;
};

function writeAuthAudit(
  logger: { info: (data: Record<string, unknown>) => void },
  event: AuditEvent,
): void {
  logger.info({
    event: "api.auth.decision",
    request_id: event.requestId.slice(0, 128),
    http_method: event.method,
    route_id: event.routeId,
    http_status: event.httpStatus,
    auth_outcome: event.authOutcome,
    duration_ms: Math.max(0, event.durationMs),
  });
}

// Từ middleware auth thực tế:
// writeAuthAudit(logger, {
//   requestId: generatedServerRequestId,
//   method: "GET",
//   routeId: "/orders/{id}",
//   httpStatus: 401,
//   authOutcome: "verified_inactive",
//   durationMs: 17,
// });
```

**Thiết kế đáng chú ý:**

- `AuditEvent` **không có trường token**.
- `routeId` lấy từ định nghĩa route phía server, không từ `req.originalUrl`.
- `authOutcome` là **enum**, không là error.message tùy ý có thể chứa Bearer token.
- `requestId` nên do server sinh/validate; một request ID do client kiểm soát có thể chứa dữ liệu bất kỳ.
- Dù là typed TypeScript, runtime vẫn cần validate dữ liệu không tin cậy; type check không thay input validation.

### Anti-pattern tại middleware

```typescript
// KHÔNG AN TOÀN:
logger.error({ request: req, response: res, error }, "Auth failed");
logger.info({ headers: req.headers }, "Request");
logger.debug({ token }, "Introspect");    // token là raw bearer.
```

Khi nhận exception từ OAuth SDK, một số SDK giữ `config.headers.Authorization`, body hoặc token endpoint response trong object lỗi. **Không stringify toàn bộ exception**, hãy tạo error category và correlation ID theo allowlist.

## 16. Scrubber cấu trúc cho trường hợp bắt buộc giữ object chẩn đoán

**Allowlist là mặc định.** Nếu một framework bắt buộc cung cấp diagnostic object, có thể thêm **defense-in-depth scrubber**. Nó không thay được policy “không log request gốc”.

Ví dụ TypeScript đơn giản:

```typescript
const SECRET_FIELD_NAMES = new Set([
  "authorization", "proxy-authorization", "cookie", "set-cookie",
  "access_token", "refresh_token", "id_token", "client_secret",
  "client_assertion", "registration_access_token",
  "code_verifier", "code", "state", "token",
  "dpop", "x-api-key", "api_key", "password"
]);

const ALLOWED_DIAGNOSTIC_FIELDS = new Set([
  "request_id", "route_id", "method", "status_code",
  "outcome", "duration_ms", "service"
]);

function scrubDiagnosticObject(
  value: unknown,
  depth = 0,
  visited = new WeakSet<object>(),
): unknown {
  if (depth > 8) return "[OMITTED_DEPTH]";

  if (value === null || typeof value !== "object") {
    // Không giữ chuỗi tự do vì có thể chứa credential không có field name.
    if (typeof value === "string") return "[STRING_OMITTED]";
    return value;
  }

  if (visited.has(value)) return "[CIRCULAR]";
  visited.add(value);

  if (Array.isArray(value)) {
    return value.map((entry) =>
      scrubDiagnosticObject(entry, depth + 1, visited)
    );
  }

  const result: Record<string, unknown> = {};
  for (const [originalKey, item] of Object.entries(value)) {
    const key = originalKey.toLowerCase();
    if (SECRET_FIELD_NAMES.has(key)) {
      result[originalKey] = "[REDACTED]";
    } else if (ALLOWED_DIAGNOSTIC_FIELDS.has(key)) {
      // Giữ kiểu số/boolean, nhưng không ghi giá trị string chưa validate.
      result[originalKey] = scrubDiagnosticObject(
        item, depth + 1, visited
      );
    } else {
      result[originalKey] = "[OMITTED]";
    }
  }
  return result;
}
```

**Điểm yếu cố ý:** Ví dụ **không giữ chuỗi tự do**, kể cả các field allowlisted dạng string, vì một string chưa validate vẫn có thể chứa token. Muốn log method/route/outcome, hãy dùng **hàm tạo sự kiện an toàn ở mục 15**, không cố “nới” scrubber thành log cả object.

### Đừng nhầm tên field với nội dung

Một field `message` có thể chứa chuỗi:

```text
"POST failed; Authorization: Bearer <sensitive-token>"
```

Scrubber chỉ nhìn tên key sẽ **không nhận ra token ở bên trong**. Cách an toàn là **không log `message` tùy ý** hoặc dùng error codes đã kiểm soát; regex có thể là lớp bổ sung nhưng không thay allowlist.

## 17. Regex masking: công dụng và giới hạn

Một quy tắc regex có thể che một số pattern như `Bearer <value>` trong **log text** đã bị capture, nhưng có nhiều cách bypass:

- `authorization` và các biến thể chữ hoa/thường.
- Whitespace/tab/newline lạ hoặc header folding ở hệ thống cũ.
- URL encoding (`%20`, `%3D`), Base64/JSON escaped.
- Token nằm trong `token=...` không có chữ Bearer.
- JWT khác opaque token về cấu trúc; token có thể là string ngẫu nhiên không có prefix.
- Secret được tách thành nhiều field/log lines.
- Token chứa ký tự hợp lệ theo bearer syntax khác pattern đơn giản.
- Token bị in qua exception repr/SDK error object.

**Không cung cấp một “regex vạn năng” và khẳng định đã hết rò rỉ.** Trong production, hãy ưu tiên structured log allowlist và chặn raw capture ở ingress.

### Ví dụ regex defense-in-depth, không bảo đảm đầy đủ

```typescript
function redactKnownBearerPattern(line: string): string {
  return line.replace(
    /(\bAuthorization\s*:\s*Bearer\s+)[A-Za-z0-9\-._~+/=]+/gi,
    "$1[REDACTED]"
  );
}

redactKnownBearerPattern(
  "Authorization: Bearer example-token"
);
// "Authorization: Bearer [REDACTED]"
```

**Cảnh báo:** Hàm trên chỉ xử lý **một dạng chuỗi**. Nó không thay thế mask `refresh_token` trong JSON, mã hóa URL, Basic header hoặc secrets trong ngữ cảnh khác. Tuyệt đối không cho logger dùng hàm này như điều kiện duy nhất trước khi ghi request/response raw.

## 18. Giao diện hỗ trợ: ẩn mặc định, không cho copy credential

Một trang nội bộ có thể cần hỗ trợ: “Token nào vừa bị revoke?” Thay vì hiển thị nguyên token, dùng **token record ID**, fingerprint hoặc correlation reference.

### Giao diện đề xuất

```text
Token record: tok_rec_42f8
Token type: access_token
Issuer: auth.example.com
Client: orders-bff
Status: REVOKED
Expires at: 2026-12-05T11:00:00Z
Access token: [HIDDEN]
Fingerprint reference: fp_34c2...   # định danh vận hành không phải token
```

**Không lẫn định danh record với raw token**; một `token_id` được phát hành công khai và có thể dùng làm bearer token trong một hệ thống riêng vẫn cần che.

### Khi nào mới dùng partial masking?

Nếu quy trình hỗ trợ đã phê duyệt cần đối chiếu một token đang nằm trong thiết bị của khách hàng, có thể:

- Đối chiếu **fingerprint được tính ở hệ thống có quyền**, không yêu cầu khách hàng gửi raw token tới chat.
- Nếu hiển thị một phần, chỉ hiển thị **số lượng ký tự tối thiểu**, không có nút “Reveal full token” trên trang dùng chung.
- Bật RBAC, audit và timeout session admin.
- Tránh cho phép tìm kiếm token theo prefix/suffix vô hạn, vì có thể biến UI thành oracle.
- Không đưa snippet token vào URL, email thông báo hoặc analytics.

**Partial masking là một quyết định trải nghiệm/nghiệp vụ có rủi ro tồn dư**, không phải cách mặc định để làm log an toàn.

## 19. Correlation bằng HMAC fingerprint

Để biết “cùng một token đã bị dùng ở hai request nào?” mà không lưu raw token, hệ thống có thể tính **HMAC fingerprint** tại ranh giới tin cậy:

```text
fingerprint = HMAC_SHA256(correlation_key, opaque_token)
```

Sau đó dùng một **mã tham chiếu ngắn** do hệ thống quản lý thay vì token gốc. Cần tránh nhầm **truncated fingerprint** với bảo đảm collision-free.

### Ví dụ Node.js

```typescript
import { createHmac } from "node:crypto";

function internalTokenFingerprint(
  opaqueToken: string,
  correlationKey: Buffer
): string {
  if (opaqueToken.length === 0 || opaqueToken.length > 8192) {
    throw new Error("Invalid token length");
  }

  if (correlationKey.length < 32) {
    throw new Error("Correlation key policy not satisfied");
  }

  return createHmac("sha256", correlationKey)
    .update(opaqueToken, "utf8")
    .digest("hex");
}
```

Đây là ví dụ xử lý nội bộ; **không tự tạo/log correlation key**, và giá trị 8192 chỉ là giới hạn minh họa phải khớp định dạng token thật. **Không dùng chính fingerprint để cấp quyền** tại RS nếu contract không quy định; nó là dữ liệu correlation/lookup.

### Vì sao HMAC tốt hơn in vài ký tự token?

- Không tiết lộ trực tiếp prefix/suffix của token.
- Với key được bảo vệ, khó dùng fingerprint công khai để thử ứng viên token.
- Có thể correlation giữa các event trong phạm vi cùng key/purpose.

### Nhưng fingerprint không hoàn toàn vô hại

- Nó có thể cho phép **liên kết hoạt động** của cùng credential theo thời gian.
- Cần **domain separation** cho từng purpose/issuer/tenant khi thiết kế yêu cầu.
- Phải có key rotation, quyền sử dụng và retention.
- Nếu xuất full digest làm metric label có cardinality cao, hệ thống monitoring có thể quá tải.
- Nếu key bị lộ hoặc token entropy thấp, rủi ro thử đoán cần được đánh giá.
- Không đồng nhất HMAC **lookup key tại AS** và HMAC **correlation key tại RS** khi chưa đánh giá phân quyền và blast radius.

**HMAC fingerprint không phải encryption**, không giải mã được thành token bằng cách lấy một “khóa giải mã”.

## 20. Khả năng khôi phục token: mask không được làm hỏng token store

Một BFF có refresh token để xin access token mới. Refresh token **phải có sẵn ở dạng có thể sử dụng** khi gọi token endpoint; chỉ lưu `[REDACTED]` vào database sẽ khiến BFF không refresh được.

### Phân biệt dữ liệu

| Nhu cầu | Lưu gì? | Chú ý |
|---|---|---|
| AS lookup opaque reference token | Fingerprint HMAC hoặc index an toàn | Không cần raw token nếu thiết kế cho phép |
| BFF cần gửi refresh token về AS | Ciphertext có thể giải mã bằng key được quản lý | Không để plaintext trong logs/backup không kiểm soát |
| Vận hành muốn correlation | Token record ID/HMAC fingerprint | Không dùng raw token làm khóa tìm kiếm công khai |
| Giao diện hiển thị credential đã tạo | `[HIDDEN]` hoặc partial policy | Không tải raw token vào frontend không cần |
| Audit token revoked | Token record ID, timestamps, trạng thái | Không ghi raw credential |
| OAuth client cần gọi RS | Raw access token trong thành phần được phép sử dụng | Truyền qua TLS và không log |

**Đừng áp scrubber lên dữ liệu cần được lưu để ứng dụng vận hành.** Cần phân biệt **persistent secret storage có mã hóa và quyền** với **diagnostic output chỉ nên chứa dữ liệu đã che**.

### Cache token

Nếu RS cache introspection theo raw token, Redis key có thể trở thành bản sao credential trong memory dump/monitor. Cân nhắc HMAC fingerprint key và encryption/ACL, đồng thời tách issuer, RS identity, tenant, audience và policy context. Cache **không được kéo dài hiệu lực token**, dù đã che key.

## 21. OpenTelemetry, APM và distributed tracing

Một hệ thống có thể ghi `Authorization` ở app logger an toàn nhưng vẫn lộ qua **auto-instrumentation** hoặc exporter của tracing.

### Những thuộc tính rủi ro

- HTTP request/response header capture.
- `url.full`, `http.url` hoặc thuộc tính tương tự có **query string**.
- Request/response body capture của HTTP spans.
- `exception.message` chứa error object từ OAuth SDK.
- Custom span attribute `access_token`, `token`, `refresh_token`.
- Span links/baggage do caller gửi chứa dữ liệu tùy ý.
- Debug exporter ghi toàn bộ payload khi lỗi.

Tên attribute **thay đổi theo phiên bản semantic conventions và instrumentation**, do đó phải kiểm tra dữ liệu **thực sự xuất ra** thay vì chỉ bảo vệ một key cố định.

### Quy tắc

1. Không thu thập các trường credential ngay từ SDK/instrumentation.
2. Disable HTTP header/body capture hoặc allowlist riêng các field an toàn.
3. Không phát toàn bộ request URL trên OAuth callback; dùng route/template.
4. Không đặt token trong trace/span/baggage ID.
5. Dùng attributes processor ở collector làm **lớp cuối bổ sung**, không là duy nhất.
6. Bảo vệ quyền xem traces, sampling, data retention và external exporter.
7. Test traces của **cả HTTP 200, 401, 403, 500, timeout, retry, uncaught exception**.

### Cấu hình collector minh họa

```yaml
# Ví dụ mang tính nguyên tắc; key thực tế tùy SDK/phiên bản.
processors:
  attributes/drop_credentials:
    actions:
      - key: http.request.header.authorization
        action: delete
      - key: http.response.header.set_cookie
        action: delete
      - key: access_token
        action: delete
      - key: refresh_token
        action: delete
      - key: client_secret
        action: delete
```

Không triển khai snippet này rồi tuyên bố “đã xóa mọi token”: URL, error messages, custom attributes và bản ghi trước collector vẫn có thể mang credential. **Tại nguồn, không emit secret** là ranh giới quan trọng nhất.

## 22. Metrics và nhãn cardinality

**Metric labels không phải nơi lưu token**. Một token khác nhau cho mỗi request khiến số series tăng theo số token và có thể lộ dữ liệu qua dashboard/export.

**Sai:**

```text
oauth_token_validations_total{token="opq_actual_token"} 1
```

**Đúng hơn:**

```text
oauth_token_validations_total{service="orders-api",result="active"} 1284
oauth_token_validations_total{service="orders-api",result="inactive"} 47
oauth_introspection_errors_total{service="orders-api",reason="timeout"} 6
```

### Giữ labels có cardinality được kiểm soát

Có thể dùng `service`, `issuer_id` nội bộ, `result`, `http_status`, `grant_type` và `error_category` nếu policy cho phép. Không dùng raw `sub`, email, token, request ID hoặc full HMAC fingerprint làm nhãn có cardinality không giới hạn.

### Định nghĩa metric phải đúng

- `active:false` **không đồng nghĩa expired**.
- Timeout/503 AS là **unknown**, không phải token inactive.
- `403 insufficient_scope` khác `401 invalid_token`.
- Token revocation SLO không được suy từ một event HTTP 200 ở endpoint revoke.

**Một hệ thống log an toàn vẫn có thể vận hành đầy đủ** nếu định nghĩa audit/metrics theo kết quả xác minh thay vì raw secret.

## 23. Exception và retry: không serialize HTTP client object

Khi OAuth SDK gặp lỗi, một exception có thể chứa:

```text
error.config.headers.Authorization
error.config.data                 # có refresh_token
error.response.data               # có access_token/id_token
error.request.path                # có query
error.stack                       # đôi khi chứa request string
```

**Không log nguyên object exception** chỉ vì đối tượng có tên `error`.

### Ví dụ xử lý lỗi an toàn

```typescript
type DependencyKind =
  | "as_timeout"
  | "as_auth_error"
  | "as_5xx"
  | "as_protocol_error";

function reportAuthDependencyFailure(
  logger: { error: (e: Record<string, unknown>) => void },
  requestId: string,
  kind: DependencyKind,
  elapsedMs: number,
): void {
  logger.error({
    event: "oauth.introspection.unavailable",
    request_id: requestId,
    dependency: "authorization_server",
    failure_kind: kind,
    elapsed_ms: Math.max(0, elapsedMs)
  });
  // Không đưa error, request, headers, URL hoặc response.body vào log.
}
```

### Retry queue

Một hàng đợi retry chứa raw HTTP request có thể phải giữ Bearer token để gửi lại; đó là **credential storage**, không phải log. Nếu cần thiết phải dùng queue, áp encryption/TTL/access control, không xuất raw payload ra DLQ/dashboards. Với refresh token rotation, **retry sau khi AS đã commit có thể là replay**; không retry vô hạn bằng refresh token cũ.

## 24. Frontend, browser và ứng dụng di động

**Mask token trong UI không ngăn JavaScript, extension, debugger hoặc mã độc trên thiết bị đọc token** nếu token đã nằm trong runtime.

### Những bề mặt dễ rò

- Browser console: `console.log(session)`.
- Error monitoring: tự đính kèm Redux/React state có `access_token`.
- LocalStorage/SessionStorage chứa token và bị XSS truy cập.
- Deep link, query fragment và OAuth callback debug.
- Screenshot hoặc screen recording của developer tools.
- Mobile crash reports chứa HTTP request headers.
- Push notifications và analytics SDK chụp URL/PII.

### Kiến trúc BFF

Với web app, một **Backend-for-Frontend (BFF)** có thể giữ access/refresh token phía server và chỉ cấp browser **session cookie `HttpOnly`**, tránh đưa raw OAuth token vào JavaScript nếu mô hình phù hợp. Tuy vậy:

- Cookie session **vẫn là credential** cần redaction.
- BFF phải bảo vệ server-side storage, CSRF, XSS và session lifecycle.
- BFF log không được chứa raw tokens, đặc biệt khi refresh/logout.
- HTTP response không trả access/refresh token cho browser một cách không cần thiết.
- Đừng dùng BFF như lý do để bỏ kiểm tra scope/audience/expiry ở RS.

**Đừng khẳng định BFF loại bỏ mọi rò token.** Nó chỉ chuyển vị trí lưu và bề mặt rủi ro; vẫn cần kiểm soát server và dependency.

## 25. CI/CD, test snapshots và environment variables

Secret có thể lộ **trước khi production chạy** qua pipeline:

| Nguồn | Lỗi thường gặp | Cách xử lý |
|---|---|---|
| CI command tracing | `set -x` in curl/header/token | Tắt command echo khi dùng secret |
| Integration tests | Snapshot toàn `token response` | Assert field structure, không snapshot raw value |
| Build logs | `printenv` hoặc config dump | Secret injection an toàn, redaction |
| Unit test failures | In expected/actual token | Secret-safe matcher/reporting |
| HTTP mock cassette | Ghi raw `Authorization` và `refresh_token` | Sanitization trước khi lưu, chỉ dùng dummy fixtures |
| Container diagnostics | Dump process env hoặc request | Giới hạn/không dump secret |
| Support runbook | Copy raw token vào issue | Dùng token reference, audit ID |
| Error artifact | Lưu raw HTTP capture | Encryption, permission, retention và review |
| Git history | Test fixture vô tình chứa credential thật | Secret scanning, revoke và làm sạch theo quy trình |

**Không dùng token production cho lesson/demo/test**. Dùng placeholder hoặc credential test ngẫu nhiên có vòng đời ngắn và scope cực hẹp.

### Secret scanner phát hiện không phải xóa rủi ro

Khi scanner báo token bị commit, phải **thu hồi/xoay credential bị ảnh hưởng** trước; xóa token khỏi phiên bản hiện tại không xóa nó khỏi Git history, CI artifact, forks hoặc cache.

## 26. Mask trước khi gửi dữ liệu cho bên thứ ba

Một doanh nghiệp có thể đẩy log/trace tới SIEM, APM, chatbot support hoặc vendor analytics. Khi payload chứa credential, đó có thể là **rò ra ngoài ranh giới tin cậy**.

Quy trình nên có:

1. Xác định **data classification** của token/metadata.
2. Giảm thu thập ở **nguồn phát sinh**.
3. Redaction/allowlist trước khi đưa dữ liệu qua pipeline.
4. Đảm bảo exporter/collector không lưu bản gốc trong **debug buffer/queue**.
5. Cấu hình quyền truy cập, retention, encryption và audit cho vendor.
6. Kiểm thử thực tế với **synthetic secret canary** để xác minh token không xuất hiện ở destination.
7. Có hợp đồng ứng phó nếu xảy ra log/trace leak.

**Không cần hiển thị raw token cho một AI/support tool để chẩn đoán** các lỗi `invalid_token`/`insufficient_scope`. Dùng sanitized HTTP status, trace ID, caller/issuer và category đã xác minh.

## 27. Một chính sách classification theo nguy cơ

| Dữ liệu | Mức bảo vệ mặc định | Ví dụ hành động |
|---|---|---|
| Raw access token | Secret | Không log; dùng qua TLS, revoke nếu lộ |
| Raw refresh token | Secret nghiêm ngặt | Không log; lưu mã hóa/giới hạn quyền, revoke family khi cần |
| Raw client secret/private key | Secret nghiêm ngặt | Secret manager/HSM; không phát log |
| Authorization code/PKCE verifier | Secret ngắn hạn | Không log callback/form |
| Session cookie | Secret | Redact headers và lỗi |
| `cnf` thumbprint | Metadata bảo mật | Chỉ công bố theo nhu cầu, kiểm soát correlation |
| `sub`/email | PII/tùy chính sách | Tối thiểu hóa và phân quyền xem |
| Scope/audience/client_id | Metadata phân quyền | Có thể log nội bộ có chọn lọc |
| HMAC fingerprint | Correlation metadata | RBAC/retention, không dùng làm metric label lớn |
| Request ID/route template/status | Diagnostic metadata | Thường là lựa chọn an toàn hơn |
| `active`/error category | Auth outcome | Ghi theo enum, không suy nguyên nhân khi thiếu bằng chứng |

**Phân loại cụ thể phụ thuộc chính sách tổ chức**; bảng này cung cấp mặc định bảo thủ. Nếu token bị ràng buộc mTLS/DPoP, vẫn không nên hạ phân loại raw token thành “công khai”.

## 28. Khi cần mask một phần: quy tắc kỹ thuật tối thiểu

Một UI chuyên biệt có thể cho phép hiển thị **một đoạn cuối** để hỗ trợ đối chiếu, nhưng không dùng trên security logs mặc định.

Ví dụ hàm **chỉ dành cho UI có quyền**:

```typescript
function tokenSuffixForAuthorizedUi(
  rawToken: string,
  visibleSuffixLength = 4
): string {
  if (!Number.isInteger(visibleSuffixLength) ||
      visibleSuffixLength < 1 || visibleSuffixLength > 4) {
    throw new Error("Invalid suffix length");
  }

  // Token ngắn không được để lộ gần hết giá trị.
  if (rawToken.length < 32) return "[HIDDEN]";

  return "[HIDDEN]..." + rawToken.slice(-visibleSuffixLength);
}
```

**Giới hạn của ví dụ:** Nó **không** chứng minh UI/người dùng được phép xem token, không bảo vệ token trong runtime, không thể đảm bảo suffix không có ý nghĩa và không thay RBAC/audit. Chỉ gọi sau khi đã xác minh permission. Với high-risk credential, ưu tiên **không hiển thị ngay cả suffix**.

### Không cho phép reveal toàn phần theo thói quen

Một nút “show token” dùng trên trang vận hành chung làm tăng nguy cơ screen recording, copy/paste, browser extension và insider misuse. Nếu quy trình bắt buộc tiết lộ một secret mới **một lần duy nhất**, phải có luồng cấp secret riêng, xác thực mạnh và không ghi lại vào logs.

## 29. Test tự động: bảo đảm log không chứa raw token

**Kiểm thử bằng synthetic canary** giúp phát hiện đường phát log chưa che:

```text
ACCESS_TEST_CANARY = "test_access_token_canary_0123456789"
REFRESH_TEST_CANARY = "test_refresh_token_canary_9876543210"
CLIENT_SECRET_CANARY = "test_client_secret_canary_5555555555"
```

Những chuỗi này chỉ dùng trong **môi trường thử nghiệm**, không phải credential thật. Gửi chúng qua request/response giả lập ở các lớp có logging, sau đó tìm trong dữ liệu log/trace đã thu thập để chứng minh **không xuất hiện**.

### Ví dụ kiểm thử TypeScript

```typescript
test("audit event never includes bearer token", () => {
  const captured: unknown[] = [];
  const fakeLogger = {
    info: (obj: Record<string, unknown>) => captured.push(obj),
  };

  const secret = "test_access_token_canary_0123456789";
  const event = {
    requestId: "req-test",
    method: "GET" as const,
    routeId: "/orders/{id}",
    httpStatus: 401,
    authOutcome: "verified_inactive" as const,
    durationMs: 12,
  };

  // Middleware test dùng secret ở đường xác minh,
  // không đưa secret vào hàm audit allowlist.
  writeAuthAudit(fakeLogger, event);
  const serialized = JSON.stringify(captured);

  expect(serialized).not.toContain(secret);
  expect(serialized).not.toContain("Authorization");
  expect(serialized).not.toContain("refresh_token");
});
```

**Chưa đủ nếu chỉ test hàm logging riêng:** Cần chạy end-to-end để kiểm tra gateway, SDK, collector, error middleware, tracing và CI artifact. Có thể tồn tại một logger khác vẫn nhận raw request.

### Properties nên có

- Mọi log/trace xuất bản **không chứa canary strings** ở mọi dạng thường gặp.
- Không có trường `Authorization`, `Cookie`, `access_token`, `refresh_token` chứa plaintext.
- Dữ liệu audit vẫn có request ID, status và outcome category cần thiết.
- Khi sanitizer lỗi, hệ thống **không fallback log raw object**.
- Unit test cho circular object, nested arrays, mixed-case field names, unicode/escaped values và lỗi parse.

## 30. Ma trận kiểm thử Mask token — 64 trường hợp

| # | Tình huống | Kỳ vọng |
|---:|---|---|
| 1 | Request RS chứa `Authorization: Bearer T` | Log không chứa T |
| 2 | Header `authorization` chữ thường | Log không chứa T |
| 3 | Header `AUTHORIZATION` chữ hoa | Log không chứa T |
| 4 | Request chứa `Authorization: Basic credential` | Log không chứa credential |
| 5 | HTTP request có `Cookie` | Log không chứa session ID |
| 6 | HTTP response có `Set-Cookie` | Log không chứa session ID |
| 7 | Token endpoint trả `access_token` | Response logger che hoàn toàn |
| 8 | Token endpoint trả `refresh_token` | Response logger che hoàn toàn |
| 9 | Token endpoint trả `id_token` | Không log raw JWT |
| 10 | Client gửi `client_secret` | Không ghi body chứa secret |
| 11 | Client gửi `code_verifier` | Không ghi raw verifier |
| 12 | OAuth callback có `code` trong query | Chỉ ghi route, không log query |
| 13 | Callback có `state` | Không log state nếu nhạy cảm |
| 14 | Introspection request có `token=AT` | Không log AT |
| 15 | Introspection dùng RS Basic auth | Không log RS credential |
| 16 | Introspection response có `sub`/PII | Chỉ log metadata được phép |
| 17 | Revocation request có `token=RT` | Không log RT |
| 18 | Revocation timeout exception | Không log raw request body |
| 19 | AS trả `invalid_grant` | Audit enum, không log token |
| 20 | AS trả `invalid_client` | Không log client secret |
| 21 | RS trả 401 `invalid_token` | Log request ID và category, không raw token |
| 22 | RS trả 403 `insufficient_scope` | Không log token, phân biệt quyền |
| 23 | RS trả 503 do AS timeout | Không stringify HTTP client error object |
| 24 | HTTP client auto-debug bật | Token capture bị tắt/che |
| 25 | Reverse proxy ghi nguyên `$request` chứa query | Kiểm tra cấu hình để không lộ |
| 26 | WAF ghi form body khi chặn request | Credential được che trước export |
| 27 | Gateway ghi headers ở 5xx | Authorization/Cookie không có plaintext |
| 28 | Token nằm trong URL query `access_token` | Không log query và không sử dụng cách truyền đó |
| 29 | Token nằm trong query `token` | Không log query |
| 30 | Bearer token nằm trong error.message | Không ghi message tùy ý |
| 31 | Token nằm trong nested object `response.config` | Không stringify raw object |
| 32 | Token nằm trong array ở diagnostic payload | Scrubber/allowlist không để lộ |
| 33 | Secret field khác nhau chữ hoa/thường | Chính sách xử lý được |
| 34 | Trường secret có alias nội bộ `rt` | Tài liệu hóa/kiểm thử alias |
| 35 | Chuỗi token URL-encoded | Log không chứa secret dưới dạng encoded |
| 36 | Token dạng JSON escaped | Log không chứa bản sao escaped |
| 37 | Chuỗi Bearer bị chia thành nhiều log fields | Không log input chưa xác minh |
| 38 | Token đi vào OpenTelemetry span attributes | Không xuất raw token |
| 39 | Token nằm trong `url.full`/`http.url` | Route/span không log query |
| 40 | Token nằm trong tracing baggage | Không propagate/log |
| 41 | Collector xóa một header nhưng body vẫn raw | Test phát hiện policy chưa đủ |
| 42 | Debug exporter in toàn bộ span | Không có token raw |
| 43 | Token được gắn làm metric label | Test fail |
| 44 | HMAC fingerprint gắn metric label cardinality cao | Test policy phát hiện |
| 45 | Positive cache key dùng raw token và bị dump | Test phát hiện lưu secret |
| 46 | Cache dùng fingerprint có khóa và context | Không lộ raw token, không cross-issuer |
| 47 | BFF refresh token được mã hóa trong store | Không nhầm ciphertext với log plaintext |
| 48 | BFF refresh token bị logger ghi lúc decrypt | Test fail |
| 49 | Browser `console.log` session có token | Lint/security test phát hiện |
| 50 | Frontend error monitoring gửi app state | Không bao gồm token |
| 51 | Mobile crash report chứa Authorization | Capture/filter an toàn |
| 52 | CI bật command trace khi dùng client secret | Không in secret |
| 53 | Test snapshot chứa token endpoint response | Snapshot che secret |
| 54 | HTTP cassette ghi request headers | Sanitized trước khi lưu |
| 55 | Exception stack chứa URL callback với `code` | Không xuất raw callback URL |
| 56 | Support ticket có token do nhân viên copy/paste | Quy trình chặn/xóa, thu hồi khi cần |
| 57 | UI hiển thị masked suffix trên token ngắn | Trả `[HIDDEN]` toàn phần |
| 58 | UI nhân viên không có RBAC xin reveal token | Từ chối |
| 59 | Token bị log trước khi collector redact | Test phát hiện rò ở agent/upstream |
| 60 | AS token revoked nhưng RS cache `active:true` | Đo SLO thu hồi riêng, masking không xử lý |
| 61 | Token sender-constrained bị copy không có proof | RS từ chối; vẫn che token trong log |
| 62 | AS timeout, RS không có cache còn hạn | Fail closed, không dùng masking như auth |
| 63 | HMAC correlation key rotate | Fingerprints/key versions xử lý theo policy |
| 64 | Raw token phát hiện trong log đã lưu lâu | Incident playbook kích hoạt revoke và cleanup |

### Các ca âm tối thiểu trước release

**Bắt buộc thực thi thực tế** với token test:

- Token endpoint cấp **access + refresh token** rồi bị 500/timeout.
- RS introspection bị 401 (caller credential sai), 503 và malformed JSON.
- OAuth callback có `code` và `state`.
- Gateway/WAF chặn request có Bearer token.
- APM bật exception capture.
- API xảy ra lỗi nghiệp vụ sau khi đã xác thực token.
- BFF refresh token rồi ghi session.
- CI job chụp request/response vào test artifact.

**Ở mọi nơi, không còn canary token trong log/traces/artifacts.** Không chỉ chạy unit test cho một regex.

## 31. Incident response: phát hiện token thật đã bị lộ trong log

Giả sử đội vận hành phát hiện log aggregator chứa access token thật trong request header của Orders API.

### Bước 1 — Ngăn phát tán tiếp

1. Tắt đường **capture raw headers/body** gây rò, trong phạm vi kiểm soát.
2. Giới hạn truy cập log, APM, export và dashboard liên quan.
3. Không copy token sang ticket/chat/incident channel để giải thích lỗi.
4. Xác định pipeline còn lưu bản sao ở gateway, log agent, SIEM, archive, backup hay vendor hay không.
5. Nếu lộ ở CI, ngăn pipeline tiếp tục in secret và kiểm tra artifact/caches.

### Bước 2 — Đánh giá tác động

1. Xác định loại credential: access token, refresh token, client secret, session, assertion hay authorization code.
2. Xác định khoảng thời gian có thể bị lộ và người/ứng dụng có quyền đọc log.
3. Với access token, đánh giá `exp`, scope, audience, issuer, sender constraint và dấu hiệu replay.
4. Với refresh token, đánh giá grant, family rotation/reuse detection và token cấp sau đó.
5. Với RS introspection credential, đánh giá liệu attacker có thể dùng endpoint làm token oracle không.
6. Xác định dữ liệu PII/metadata introspection bị ghi cùng log hay không.

### Bước 3 — Thu hồi đúng đối tượng

- **Access token:** gọi revoke/policy tại AS theo RFC 7009 hoặc biện pháp phù hợp; kiểm chứng introspection `active:false` khi có quyền.
- **Refresh token:** thu hồi refresh token hoặc family/grant theo chính sách; lưu ý access token đã cấp có thể vẫn active nếu không cascade.
- **Client secret/private key:** xoay/vô hiệu credential và điều tra token/grants đã phát hành.
- **Session cookie:** vô hiệu phiên tại BFF, không chỉ xóa cookie browser.
- **Sender-constrained token:** nếu chỉ token bị lộ nhưng private key còn an toàn, rủi ro replay giảm; vẫn cần đánh giá/chính sách bảo mật.

**Masking không phải phương pháp thu hồi.** Một token đã bị log trước đó vẫn có thể dùng được cho đến khi nó hết hạn hoặc bị vô hiệu.

### Bước 4 — Xóa hoặc giới hạn bản sao

Dữ liệu log có thể nằm trong **immutable storage, backups, replicas, legal hold hoặc vendor export**. Cần chính sách retention/deletion phù hợp và ghi nhận những nơi không thể xóa ngay. **Không tuyên bố “token đã được xóa hoàn toàn” nếu chưa kiểm chứng phạm vi**.

### Bước 5 — Xác minh hết lỗ hổng

- Chạy test với canary mới trên toàn ingress→AS/RS→APM→SIEM.
- Kiểm tra logs/traces không còn raw token qua mọi failure path.
- Kiểm tra revocation propagation/cache TTL và AS/RS audit.
- Xem lại giới hạn quyền xem log, retention, on-call/support access.
- Đưa rule kiểm thử/alert vào CI và incident runbook.

## 32. Token đã bị leak: nguy cơ không giống nhau ở các ngữ cảnh

| Credential bị lộ | Bên tấn công có thể làm gì? | Ứng phó thường gặp |
|---|---|---|
| **Bearer access token** | Gọi RS trong giới hạn scope/aud/exp, nếu vẫn active | Revoke/expire, xác minh RS cache, điều tra replay |
| **mTLS-bound access token** | Chỉ dùng được nếu có proof từ cert/key tương ứng | Đánh giá tình trạng private key; revoke nếu cần |
| **DPoP-bound access token** | Cần proof key, method/URI/replay checks | Đánh giá key, revoke/reauth theo risk |
| **Refresh token** | Xin access token mới nếu grant/client binding còn hợp lệ | Revoke family/grant và xác minh token liên quan |
| **Client secret** | Giả mạo confidential client tại AS nếu biết thêm client identity và grant khả dụng | Rotate/disable, rà token issuance |
| **RS introspection credential** | Truy vấn token metadata trong phạm vi quyền RS, có thể DoS | Rotate/disable, kiểm tra token-level ACL và audit |
| **Session cookie** | Session hijacking nếu còn hiệu lực | Revoke session, đánh giá CSRF/XSS |
| **Authorization code/PKCE verifier** | Có thể tham gia đổi code trong cửa sổ grant nếu còn điều kiện khác | Chặn callback leak, đánh giá grant và session |

**Không suy rằng một access token đã expired thì mọi rủi ro log leak biến mất:** log còn có thể chứa refresh token, client secret, PII hoặc credential khác và dữ liệu vận hành nhạy cảm.

## 33. Threat model theo STRIDE cho thao tác mask token

| STRIDE | Rủi ro | Biện pháp |
|---|---|---|
| **Spoofing** | Attacker dùng token lộ ở log để mạo danh caller | Redaction nguồn + revocation + sender binding |
| **Tampering** | Attacker sửa diagnostic event để giấu leak | Audit integrity, RBAC, SIEM controls |
| **Repudiation** | Không chứng minh ai bật debug logging | Change approval và audit operator |
| **Information disclosure** | Log HTTP body chứa token/PII | Allowlists, scrubber dự phòng, no-body capture |
| **Denial of service** | HMAC fingerprint mỗi invalid token làm CPU quá tải | Giới hạn token length, rate limit, bounded work |
| **Elevation of privilege** | Credential RS introspection lộ, attacker truy vấn metadata không thuộc quyền | Caller authentication + token-level authorization |
| **Information disclosure** | Dashboard support có nút reveal credential | Ẩn mặc định, dùng token record ID/RBAC |
| **Tampering/EoP** | Lỗi logger sửa raw Authorization header rồi auth middleware đọc token đã sửa | Tách bản sao audit khỏi request gốc, test integration |

### Trust boundaries

**Đường truy cập:** Client → RS → AS: dùng credential thật trong kênh TLS và cơ chế xác minh.

**Đường vận hành:** App/Gateway/AS → Log Agent → Collector → SIEM/APM/Support: dùng **dữ liệu đã giảm thiểu**, không dùng raw token.

**Đường lưu trữ:** Token store/BFF session store: dùng **quyền truy cập và mã hóa phù hợp**, không phải ghi `[REDACTED]` vào dữ liệu nguồn rồi hy vọng ứng dụng vẫn chạy.

## 34. Checklist triển khai Mask token

### Thiết kế và policy

- [ ] Đã liệt kê access token, refresh token, ID token, client secret, assertion, authorization code, PKCE verifier, cookie và RS introspection credential.
- [ ] Có chính sách **không ghi raw credential** trên mọi dịch vụ, gateway, AS, RS và vendor.
- [ ] Ưu tiên structured logging allowlist; scrubber/regex chỉ là lớp dự phòng.
- [ ] Phân biệt mask/redact/fingerprint/encryption/revocation và mục đích từng phép.
- [ ] Không đánh đồng opaque token với dữ liệu vô hại.
- [ ] Không dùng UI partial masking làm bằng chứng token đã được bảo vệ.
- [ ] Có phân loại PII và metadata như `sub`, scope, audience, `cnf`.

### OAuth và HTTP

- [ ] Không log `Authorization`, `Cookie`, `Set-Cookie`, `DPoP` hoặc client assertion.
- [ ] Không log raw token request/response body từ token, introspection, revocation endpoints.
- [ ] Không log `code`/`state`/`code_verifier` trong callback/token request.
- [ ] Không dùng Bearer token ở URL query khi có thể tránh; không log raw query trên routes OAuth.
- [ ] Response token endpoint có `Cache-Control: no-store` và cache policy phù hợp.
- [ ] Sanitizer không sửa HTTP request gốc trước auth/introspection.
- [ ] RS vẫn xác minh `active`, issuer, audience, scope, exp, sender binding và ACL.
- [ ] AS timeout không tạo fail-open; mask không thay auth.

### Observability và storage

- [ ] Gateway/WAF access/error/debug logs được kiểm thử với canary.
- [ ] SDK HTTP, APM, OpenTelemetry instrumentation/collector/exporter không chứa raw token.
- [ ] Không log raw exception/request/response/config objects.
- [ ] Metrics dùng labels có cardinality hạn chế, không dùng token/fingerprint full làm label.
- [ ] Có correlation bằng request ID/token record ID/HMAC fingerprint khi thật sự cần.
- [ ] Cache keys không chứa raw bearer token dễ bị dump; token store được bảo vệ theo mục đích.
- [ ] KMS/secret manager bảo vệ key; không log key, token plaintext hoặc decrypt result.
- [ ] Support tickets, screenshots, dashboards và CI artifacts không nhận token gốc.
- [ ] Retention/backup/export được kiểm tra ở cả pipeline thứ cấp.

### Test và vận hành

- [ ] Test positive/negative qua 401, 403, 5xx, timeout, retry và callback.
- [ ] Test field-name case variants, nested objects, aliases, encoded values và error stack.
- [ ] Có canary synthetic không phải token production để tìm leak tại log/APM/SIEM.
- [ ] Không có bất kỳ canary nào trong pipeline output; nếu có thì release bị chặn theo policy.
- [ ] Có alert token-like secret detection/credential leak và hạn chế false positives.
- [ ] Khi leak xảy ra, playbook phân biệt access/refresh/RS credential và thực hiện revoke/rotate thích hợp.
- [ ] Biết các bản sao đã lưu ở immutable logs/backups/vendor; không tuyên bố đã xóa khi chưa xác minh.
- [ ] Có chủ sở hữu từng pipeline, trách nhiệm review và quy trình emergency debug có audit.

## 35. Câu hỏi tự kiểm tra

**1. Opaque token không có payload đọc được. Có thể log nguyên chuỗi không?**

Không. Nó vẫn có thể là bearer credential dùng gọi API. Việc không tự mô tả không giảm yêu cầu bảo mật của raw token.

**2. Redaction toàn phần khác masking một phần thế nào?**

Redaction loại toàn bộ giá trị credential khỏi log/response. Partial masking vẫn lộ một số ký tự; nó nên là ngoại lệ UI có quyền, không là mặc định trong server logs.

**3. Vì sao mask token tại HTTP middleware không nên thay đổi header `Authorization` của request gốc?**

Vì RS còn cần giá trị thật để introspect/xác minh. Chỉ mask trong **bản sao dành cho audit**, không sửa credential ở đường xác thực.

**4. Token endpoint trả `Cache-Control: no-store`. Có đủ để bảo vệ token khỏi logger không?**

Không. Cache directives không cấm application logger/HTTP debug SDK chụp body. Cần không log raw response và kiểm thử cả tầng gateway/APM.

**5. Vì sao introspection có thể làm lộ đồng thời hai credential?**

Vì form body chứa access token đang kiểm tra, còn `Authorization` header có thể chứa credential riêng của RS gọi AS.

**6. Có thể dùng một regex Bearer duy nhất để bảo vệ mọi token không?**

Không. Token còn ở JSON body, URL query, Basic header, cookie, escaped text, trace và custom field. Structured logging allowlist là mặc định tốt hơn.

**7. Hash SHA-256 của access token có giống mã hóa token không?**

Không. Hash/HMAC là phép dẫn xuất một chiều; mã hóa có thể giải mã bằng key. HMAC fingerprint giúp correlation và giảm lộ raw token, nhưng không thay token revocation.

**8. Vì sao HMAC fingerprint cũng cần RBAC/retention?**

Fingerprint có thể liên kết nhiều sự kiện của cùng token, tạo dữ liệu correlation nhạy cảm. Key rotation/quyền sử dụng cũng cần kiểm soát.

**9. Một UI hiển thị `****AB7q` có đảm bảo attacker không biết token không?**

Không. Đây chỉ là che một phần trong giao diện. Nếu browser/API vẫn nhận raw token ở response, hoặc log đã có raw token, UI mask không ngăn leak.

**10. Token bị lộ trong log sau đó bị xóa khỏi dashboard. Đã đủ xử lý sự cố chưa?**

Không. Cần kiểm tra token còn hiệu lực không, revoke/rotate phù hợp, kiểm kê bản sao log/APM/backup/vendor và chặn đường rò tiếp tục.

**11. AS trả `active:false` nhưng RS log reason `expired`. Có chính xác không?**

Không nếu chỉ dựa trên response đó. `active:false` có thể do revoke, token không tồn tại hoặc không đủ quyền introspect. Audit phải phản ánh điều đã được xác minh.

**12. Token mTLS-bound có thể không mask vì attacker cần private key không?**

Không. Nó vẫn là secret nhạy cảm; private key có thể bị xâm nhập. Sender constraint làm giảm rủi ro phát lại khi chỉ token bị lộ, không cho phép log raw token.

**13. Vì sao không đưa token hoặc fingerprint dài vào metric label?**

Vì token là credential nhạy cảm và mỗi giá trị riêng làm tăng cardinality, có thể làm quá tải hệ thống metric và tạo kênh correlation/leak.

**14. BFF cần dùng refresh token để gọi AS. Có thể chỉ lưu `[REDACTED]` trong BFF database không?**

Không. BFF cần khôi phục refresh token thật từ secret storage được bảo vệ để sử dụng. Redaction áp vào log/UI; persistent secret storage cần mã hóa và quyền phù hợp.

**15. Nếu RS không liên lạc được AS, việc mask token giúp có quyền cho phép request không?**

Không. Masking không tạo bằng chứng token active. RS phải fail closed khi thiếu thông tin xác minh còn hiệu lực và phân loại lỗi phụ thuộc.

## Ghi nhớ

**Mask token là kiểm soát chống rò rỉ trong quá trình quan sát và vận hành OAuth 2.0, không phải cơ chế xác thực hoặc thu hồi.** Với opaque access token, chuỗi token có thể trở thành quyền truy cập thực tế nếu bị sao chép. Do đó **không ghi nguyên `Authorization` header, `access_token`, `refresh_token`, introspection `token`, client secret, cookie hoặc OAuth callback code** vào logs/traces/metrics/support artifacts. Ưu tiên **không thu thập → allowlist structured event → redaction toàn phần → scrubber dự phòng**, và chỉ dùng partial masking khi có lý do nghiệp vụ rõ ràng.

**HMAC fingerprint** có thể giúp correlation/lookup mà không đưa raw token vào hệ thống quan sát, nhưng vẫn cần bảo vệ key và retention. **Mã hóa** dùng cho dữ liệu cần khôi phục; **redaction** dùng cho output không cần secret; **revocation** dùng để cắt hiệu lực khi credential bị lộ. Trong mọi trường hợp, RS vẫn kiểm tra **introspection `active`, issuer, audience, scope, expiration, sender constraint và ACL**. Khi AS lỗi, không dùng masking làm lý do fail-open. **Từ việc phát hiện leak tới khi chặn được token và kiểm soát mọi bản sao thứ cấp là một quy trình ứng phó sự cố riêng cần kiểm chứng.**

**Tài liệu tham khảo:** [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749); [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750); [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662); [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009); [RFC 8705 — Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705); [RFC 9449 — Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449); [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700); [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html); [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html).
