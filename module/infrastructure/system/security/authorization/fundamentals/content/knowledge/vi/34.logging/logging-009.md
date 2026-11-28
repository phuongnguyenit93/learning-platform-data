# Không log secret: giữ khả năng kiểm toán phân quyền mà không làm lộ thông tin xác thực

Một ứng dụng SaaS cho phép Lan đăng nhập vào tenant `T1` rồi gọi API xem tài liệu. Một request bị từ chối vì thiếu quyền `document:read`, và developer bật debug bằng đoạn mã `logger.info({ req })`. Dashboard log ngay lập tức hiện đủ header `Authorization: Bearer ...`, cookie phiên và URL chứa mã mời thành viên. Dù API đã xử lý `403 Forbidden` đúng cách, **người đọc log hoặc một tài khoản log bị xâm nhập vẫn có thể lấy credential để gọi lại API dưới danh tính người dùng**.

Đây là lỗ hổng **secret exposure through logging**: dữ liệu xác thực, khóa, token hoặc capability bị ghi vào một hệ thống có vòng đời và quyền truy cập khác với hệ thống gốc. Log thường được gom sang agent, broker, kho tìm kiếm, SIEM, dashboard, backup và dịch vụ hỗ trợ; mỗi bản sao là thêm một bề mặt rủi ro. Mã hóa log ở trạng thái lưu trữ có ích nhưng **không biến việc ghi secret vào log thành an toàn**.

**Không log secret** không có nghĩa bỏ audit. Module `SECURITY_AUTHORIZATION_FUNDAMENTALS` dạy phân quyền theo **subject – action – resource – context**, RBAC/ABAC, quyền đối tượng và tenant, enforcement ở server, quản trị policy, kiểm toán và kiểm thử truy cập. Bài này chỉ ra cách ghi lại **quyết định PERMIT/DENY, hành động, phạm vi, chính sách và kết quả thực thi** để điều tra mà **không ghi credential hoặc dữ liệu nhạy cảm không cần thiết**.

> **Nguyên tắc:** Log **bằng chứng cần thiết để giải thích quyết định và side effect**, không log **bằng chứng có thể được dùng để đăng nhập, ký request, reset tài khoản, vượt MFA hoặc truy cập dữ liệu**. Ưu tiên **schema allowlist và ngữ cảnh đã xác minh** thay vì ghi nguyên request/response rồi hy vọng bộ lọc tìm hết mọi bí mật.

## 1. Mục tiêu học tập

Hoàn thành bài này, người học có thể:

1. Phân biệt **secret**, **credential**, **bearer capability**, **PII**, **security metadata** và **audit-safe reference**.
2. Nhận diện đường rò qua header, cookie, body, URL/query, exception, stack trace, SQL, HTTP client, trace baggage, message queue, worker và dashboard.
3. Thiết kế log phân quyền với **verified principal reference, action, resource/tenant scope, decision, policy version, reason code, enforcement và correlation ID** mà không lưu token.
4. So sánh **allowlist structured logging**, redaction theo đường dẫn, masking và token fingerprint; biết giới hạn của từng cách.
5. Áp dụng TypeScript với middleware/logger có **schema cố định**, tạo sự kiện audit ở server và test tự động rằng secret không xuất hiện trong bất kỳ sink nào.
6. Thiết kế permission/retention/encryption cho log pipeline, hạn chế rủi ro qua search, export, metrics, SIEM, support access và backup.
7. Xử lý đúng sự cố **đã log secret**: ngăn ghi tiếp, phân loại ảnh hưởng, thu hồi/rotate credential, điều tra bản sao, kiểm soát xóa/retention và lập bằng chứng.
8. Viết checklist và ma trận kiểm thử gắn với authorization, deny-by-default và fail-closed.

## 2. Secret là gì và khác PII như thế nào?

Một giá trị là **secret** nếu việc lộ nó có thể trực tiếp hoặc gián tiếp trao khả năng truy cập, ký một request, nhận quyền hoặc làm suy yếu cơ chế bảo mật. Nó có thể là credential lâu dài hoặc chỉ có hiệu lực trong vài phút. **PII** là dữ liệu về một cá nhân; secret và PII có thể giao nhau nhưng không hoàn toàn đồng nhất.

### 2.1. Phân loại để chọn cách log

| Loại | Ví dụ | Log thế nào? |
| --- | --- | --- |
| **Bearer credential** | Access token, refresh token, session cookie | **Không ghi nguyên giá trị** |
| **Authentication secret** | Password, passphrase, API key, OAuth client secret | **Không ghi**, kể cả khi request bị từ chối |
| **MFA/recovery secret** | TOTP seed, OTP, backup/recovery code | **Không ghi** |
| **Private key/crypto material** | Private key, KMS secret, signing key, HMAC secret | **Không ghi**, tránh cả dump cấu hình |
| **Capability URL/token** | Password reset link, magic login link, pre-signed download URL, invitation token | Không ghi URL/token raw; chỉ metadata an toàn |
| **Transient protocol proof** | OAuth authorization code, PKCE verifier, CSRF token, nonce có vai trò bảo mật, webhook signature | Không ghi raw; chỉ trạng thái kiểm tra hoặc reference an toàn |
| **Sensitive business data** | Số tài khoản ngân hàng, bí mật thương mại, nội dung tài liệu, dữ liệu sức khỏe | Không ghi nếu không thực sự cần và được cấp quyền riêng |
| **PII** | Email, số điện thoại, IP, địa chỉ, user ID | Minimize/pseudonymize, hạn chế truy cập/retention |
| **Authorization metadata** | Action, policy ID/version, PERMIT/DENY, safe reason | Thường có thể audit có cấu trúc và đúng scope |
| **Correlation metadata** | Server-generated request ID, trace ID, event ID | Có thể dùng nếu không phải credential và không chứa bí mật |

**Chú ý:** user ID hoặc tenant ID có thể là dữ liệu nhạy cảm dù không phải secret. Một ID ngẫu nhiên không tự là “an toàn để public”; nó có thể cho phép liên kết các sự kiện hoặc lộ thông tin của tenant. **Không chứa secret** là điều kiện cần, không thay nguyên tắc bảo vệ quyền riêng tư và field-level authorization của chính log.

### 2.2. Access token và refresh token

```http
GET /tenants/T1/documents/D42 HTTP/1.1
Authorization: Bearer eyJ...<redacted>
X-Request-Id: req_742
```

Bearer token có thể cho phép bất kỳ bên nào cầm token **gọi API trong phạm vi và thời hạn của nó**, tùy cơ chế ràng buộc token. Nếu log token rồi một analyst có quyền đọc log nhưng không có quyền đọc tài liệu của Lan, analyst có thể vượt sự phân tách quyền thông qua credential của Lan.

Refresh token thường có **vòng đời/rủi ro nghiêm trọng hơn** vì có thể đổi lấy access token mới. Không log dù đã mã hóa base64 hay “rút ngắn”; việc in một prefix dài không theo policy có thể tiết lộ thông tin hoặc giúp tương quan, và vẫn tạo thói quen nguy hiểm.

### 2.3. Session cookie, Set-Cookie và CSRF token

```http
Cookie: __Host-session=<redacted>; theme=dark
Set-Cookie: __Host-session=<redacted>; Secure; HttpOnly; Path=/
X-CSRF-Token: <redacted>
```

Nếu framework log **toàn bộ headers**, cả request `Cookie` và response `Set-Cookie` đều có thể lộ session. `HttpOnly` ngăn JavaScript đọc cookie trong browser, **không** ngăn backend middleware ghi cookie vào log.

CSRF token không luôn có giá trị/độ nhạy tương đương password, nhưng log nó có thể làm giảm hiệu lực bảo vệ trong một số thiết kế. Thực hành an toàn là **không ghi token raw**, chỉ ghi `csrfVerification=PASS/FAIL` hoặc reason code.

### 2.4. Signed URL và token trong đường dẫn

Một log access kiểu:

```text
GET /download/export-42?expires=...&signature=<redacted>
```

vẫn nguy hiểm nếu log raw đầy đủ chữ ký trước khi redaction, hoặc một middleware khác ghi `req.originalUrl`. Signed URL có thể là **bearer capability**: người biết URL dùng được cho tới khi hết hạn hoặc bị thu hồi theo thiết kế. Tương tự, link reset password, email verification, magic login và invitation có thể nằm trong **path segment**, không chỉ query.

**Ghi route template, không ghi raw URL:** `GET /downloads/:artifactId` hoặc `POST /auth/reset-password/confirm`. Nếu cần điều tra artifact, dùng reference nội bộ có quyền xem phù hợp, không log token của link.

### 2.5. OAuth, SSO và các bí mật “ngắn hạn”

Trong OAuth/OIDC:

- `authorization code` có thể đổi lấy token trong điều kiện protocol; không log.
- `client_secret`, `private_key_jwt` hoặc key dùng DPoP/mTLS theo profile cần bảo vệ.
- `PKCE code_verifier` là bí mật cần giữ khỏi log, query và trace; `code_challenge` công khai hơn nhưng cũng nên minimize.
- `state` và `nonce` có vai trò chống CSRF/replay, không nên ghi raw nếu có thể làm mất liên kết bảo mật.
- ID token chứa claims cá nhân, có thể là dữ liệu nhạy cảm; không log nguyên JWT để “xem user là ai”.

Để debug callback, dùng `provider`, `flowId` server-generated, `result=STATE_MISMATCH` hoặc `TOKEN_EXCHANGE_FAILED`; **không** chép nguyên redirect URL.

### 2.6. Hash có biến secret thành “được phép log” không?

Không mặc định. Ví dụ:

```text
sha256(secret)        // không phải credential gốc,
                      // nhưng có thể còn là correlator nhạy cảm.
base64(secret)        // chỉ encoding, KHÔNG phải che giấu.
secret.slice(-8)      // một phần secret vẫn có thể rủi ro.
```

Một hash không khóa của password, OTP, API key yếu hoặc token cấu trúc có entropy thấp có thể bị dò offline. Ngay cả fingerprint không thể đảo, việc ghi nó lâu dài có thể trở thành **identifier theo dõi liên hệ giữa phiên/tenant**. Chỉ dùng fingerprint khi có mục đích điều tra rõ, thuật toán và nguồn entropy phù hợp, key/correlation scope được bảo vệ, retention giới hạn và review quyền riêng tư.

**Phương án ưu tiên:** ghi ID của credential **được issuer cấp và tách khỏi secret**, ví dụ `credentialRecordId`/`keyId`/`sessionRecordRef` do hệ thống tin cậy tạo, thay vì tự băm toàn bộ secret tại mọi service.

## 3. Vì sao một log chứa secret có thể phá authorization?

Một hệ thống có thể kiểm tra RBAC/ABAC tại API rất chặt nhưng vô tình tạo một **đường truy cập ngoài policy** qua log.

### 3.1. Ví dụ threat model

```mermaid
flowchart TD
  U[Lan gọi API bằng token hợp lệ] --> A[API xác thực và kiểm tra quyền]
  A -->|DENY hoặc lỗi| L[Middleware log toàn bộ request]
  L --> S[Agent / collector / broker]
  S --> D[Log store / SIEM / dashboard / backup]
  D --> P[Account hỗ trợ có quyền xem log]
  P --> T[Token bị sao chép]
  T --> R[API nhận token như Lan nếu vẫn có hiệu lực]
```

Như vậy **người đọc log** có thể không có `document:read` nhưng lấy được token của người có quyền. Điều này biến audit/observability thành một **confused deputy / credential exfiltration path**; hệ thống phân quyền trên tài nguyên bị vượt bằng cách chiếm credential, không phải bằng API authorization trực tiếp.

### 3.2. “Chúng tôi chỉ log khi lỗi” vẫn nguy hiểm

Lỗi 401/403, 422, 500 hoặc timeout có thể xảy ra thường xuyên, và attacker có thể **cố ý tạo lỗi** bằng dữ liệu tùy ý. Nếu error middleware ghi `req`/`res` hoặc raw body để debug, attacker có thể đưa secret của nạn nhân, PII hoặc chuỗi bất thường vào log; đồng thời một secret thật trong header cũng bị sao chép.

Đặc biệt rủi ro trong:

- Authentication, login, refresh, reset password, magic link, invite acceptance.
- Admin/impersonation, break-glass, API key rotation, MFA enrollment.
- Payment, billing, export và data access nhạy cảm.
- Service-to-service gọi downstream bằng bearer token hoặc signed request.
- Exception handling, tracing và HTTP instrumentation tự động.

### 3.3. Quyền xem log không đồng nghĩa quyền đọc secret

Support, SRE, analyst hoặc vendor có thể được cấp quyền xem log để vận hành; họ không mặc nhiên có quyền **đăng nhập thay user** hoặc đọc dữ liệu tenant khác. Secret trong log biến quyền `logs:read` thành quyền trên **hàng loạt tài nguyên**, vượt ý định least privilege.

Tương tự, log có thể được xuất sang SaaS observability khác, chia sẻ với đối tác hỗ trợ hoặc nhân bản sang môi trường phát triển. Không dựa vào “log chỉ nội bộ” như một kiểm soát duy nhất.

### 3.4. Phòng vệ nhiều tầng và thứ tự ưu tiên

```text
1. Không tạo/log secret từ nguồn (allowlist fields).
2. Thư viện/middleware đã cấu hình bỏ các nguồn nhạy cảm.
3. Redaction tại collector để phòng lỗi từ producer.
4. Quyền đọc log, tenant/field restriction và retention.
5. Encryption in transit/at rest, audit người đọc/export log.
6. Detection + response khi secret vẫn lọt qua.
```

**Lớp 1 quan trọng nhất:** nếu service đã gửi secret sang stdout/collector, một filter ở SIEM có thể đến **quá muộn**; secret có thể còn trong container log, agent spool, message broker, retry buffer hoặc backup.

## 4. Thiết kế sự kiện audit phân quyền mà không cần secret

Một quyết định authorization thường có thể được điều tra bằng **metadata đã xác minh**:

```text
actor      = usr_lan (verified subject ref, không phải bearer token)
action     = document:read
resource   = doc_ref_42 (an toàn theo chính sách)
tenant     = tenant_ref_1 (scope được xác minh)
context    = policy-relevant flags, không raw claims/headers
policy     = document-read v12
decision   = DENY
reason     = OBJECT_PERMISSION_MISSING
enforcement= BLOCKED_BEFORE_READ
requestId  = req_742 (server-generated correlation reference)
```

### 4.1. Ví dụ event an toàn

```json
{
  "schemaVersion": "authz-audit-v1",
  "eventId": "audit_10027",
  "occurredAt": "2026-11-28T12:00:00.000Z",
  "requestId": "req_742",
  "traceId": "trace_119",
  "service": "documents-api",
  "routeTemplate": "GET /tenants/:tenantId/documents/:documentId",
  "verifiedSubjectRef": "usr_lan",
  "verifiedClientRef": "web_portal",
  "verifiedTenantRef": "tenant_ref_1",
  "resourceType": "document",
  "resourceRef": "doc_ref_42",
  "action": "document:read",
  "policyId": "document-read",
  "policyVersion": "v12",
  "decision": "DENY",
  "reasonCode": "OBJECT_PERMISSION_MISSING",
  "enforcement": "BLOCKED_BEFORE_READ",
  "responseStatus": 404,
  "credentialPresented": true,
  "authenticationResult": "VERIFIED"
}
```

Sự kiện **không chứa** `Authorization`, `Cookie`, `Set-Cookie`, access/refresh token, claim payload JWT, CSRF token, request body, raw URL hoặc signed link. Trường `credentialPresented=true` chỉ nói có credential, **không ghi nội dung**. `verifiedSubjectRef` chỉ được tạo khi authentication hoàn tất, không lấy từ JWT chưa xác minh.

Nếu không có subject đáng tin, ghi `verifiedSubjectRef=null` và phân loại **authentication rejected**. Không biến một payload JWT giả `sub=platform_admin` thành identity đã verified trong log.

### 4.2. Deny, indeterminate và enforcement là những thứ khác nhau

| Trạng thái | Ý nghĩa | Audit không cần secret |
| --- | --- | --- |
| `AUTHENTICATION_REJECTED` | Token/phiên không hợp lệ | Authn reason, route template, request ref |
| `DENY` | PDP xác định không có quyền | Action/tenant/resource/policy/reason đã chuẩn hóa |
| `INDETERMINATE` | PDP/PIP lỗi, không xác minh được quyền | Error class an toàn + PEP blocked |
| `PERMIT` | Policy cho phép theo điều kiện đã xét | Policy/version/decision ref; chưa mặc nhiên commit |
| `COMMIT_REJECTED` | Version/role/resource đổi trước commit | Consistency reason, state/effect outcome |
| `EFFECT_COMMITTED` | Side effect đã commit | Transaction/outbox ref; không chứa secret |

**Không gộp mọi HTTP `403` thành `DENY`**, cũng không gộp `PDP timeout` thành `MISSING_ROLE`; nếu PEP fail closed khi PIP lỗi, audit phải phản ánh **decision source không xác định** và **enforcement chặn**. Điều này giúp điều tra vừa chính xác vừa không phải lưu raw exception.

### 4.3. Policy reason code an toàn hơn raw error message

Thay vì:

```text
"JWT signature check failed for token eyJ..."
"SQL error for SELECT ... WHERE email='lan@example.test'"
"User Binh owns document D42 in tenant T2"
```

hãy dùng:

```text
AUTH_TOKEN_INVALID
POLICY_CONTEXT_UNAVAILABLE
OBJECT_PERMISSION_MISSING
TENANT_MEMBERSHIP_MISSING
FRESH_MFA_REQUIRED
DENY_BY_DEFAULT_NO_MATCHING_POLICY
```

Reason codes cần có **từ điển ổn định**, không encode principal/token/PII vào chuỗi. Response công khai chỉ đưa mã an toàn phù hợp contract, ví dụ `NOT_FOUND`, trong khi audit nội bộ lưu reason chuyên biệt với quyền đọc hạn chế.

### 4.4. Original actor, impersonation và delegation

Khi support sử dụng impersonation hoặc service thực hiện thay user, không ghi mọi người vào một trường `userId` và tuyệt đối không ghi access token “của user được đại diện”. Có thể ghi:

```json
{
  "authenticatedExecutorRef": "svc_support_proxy",
  "verifiedOperatorRef": "usr_support",
  "representedSubjectRef": "usr_lan",
  "delegationGrantRef": "dlg_42",
  "action": "document:read",
  "decision": "DENY",
  "reasonCode": "DELEGATION_SCOPE_MISSING"
}
```

**Representation phải được xác minh**, không lấy từ header `X-On-Behalf-Of` do client tùy ý đặt. Grant reference không được là raw bearer capability; nếu bản thân reference cấp quyền, phải dùng opaque audit ID khác.

### 4.5. Tránh ghi identity làm lộ tồn tại cross-tenant

Nếu Lan thuộc T1 đoán ID tài liệu T2, audit có thể cần ghi **requested resource reference**, nhưng không nên tự query bằng superuser chỉ để lấy owner thật và chép vào log. Tách requestedTenant (chưa verified) và verifiedTenant; giữ event trong vùng an ninh với row/field restrictions. Không phát notification tới admin T2 chỉ dựa vào ID attacker tự khai.

### 4.6. Những gì không ghi vẫn phải kiểm tra

**Không log secret không đồng nghĩa không kiểm tra credential**. Authentication vẫn phải validate signature/issuer/audience/expiry/revocation, CSRF middleware vẫn xác minh proof nếu cần, PDP vẫn kiểm tra RBAC/ABAC/ACL, worker vẫn kiểm tra grant/tenant/action. Chỉ **kết quả kiểm tra và reference an toàn** đi vào audit.

## 5. Bản đồ những điểm secret thường rơi vào log

Để xử lý tận gốc, phải kiểm kê **nguồn tạo log**, **đường đi** và **sink lưu trữ**, không chỉ tìm chuỗi `password=` trong một thư viện logger.

### 5.1. HTTP middleware và access log

Những mẫu code có rủi ro:

```ts
// SAI: req chứa cả headers/cookie/query/body có thể có secret.
logger.debug({ req }, "incoming request");

// SAI: URL đầy đủ có thể mang signed URL, magic link, OAuth code.
logger.info({ url: req.originalUrl, headers: req.headers });

// SAI: lỗi authorization vẫn mang credential.
logger.error({ request: req, error }, "authorization failed");
```

Thông tin thường đủ cho access log:

```json
{
  "method": "GET",
  "routeTemplate": "/tenants/:tenantId/documents/:documentId",
  "status": 403,
  "durationMs": 12,
  "requestId": "req_742",
  "service": "documents-api"
}
```

Đây là **route template đã resolve từ router**, không phải `req.path` nếu đường dẫn có magic token. Với route chưa match, tránh ghi nguyên path; dùng `UNMATCHED_ROUTE` và route class/entrypoint an toàn, hoặc áp chính sách riêng về dữ liệu trong URL.

### 5.2. Response và exception

```ts
// SAI: trả lỗi rồi log cả response/body.
logger.error({
  error,
  responseBody: upstreamResponse.data,
  config: upstreamRequest.config,
});
```

Một exception của HTTP client có thể giữ `config.headers.Authorization`, proxy credentials, URL đầy đủ, request body, response payload hay TLS metadata nhạy cảm. Nhiều thư viện mặc định serialize các trường này khi log `Error` hoặc nested object. **Không chỉ redact `error.message`**; phải kiểm soát cả `cause`, `stack`, serialized properties, framework error middleware và upstream debug level.

Thay bằng:

```ts
logger.error({
  event: "downstream.request_failed",
  requestId: trustedRequestId,
  downstreamService: "billing-api",
  operation: "payout-status-read",
  failureClass: "UPSTREAM_TIMEOUT",
  retryable: true,
});
```

Không serialize exception raw trong audit sink. Nếu cần stack trace để debug, cân nhắc một pipeline riêng với sanitizer đã kiểm chứng và quyền/retention chặt; stack có thể chứa URL, SQL literals và đường dẫn nội bộ.

### 5.3. SQL, ORM và database diagnostics

Một ORM có thể ghi câu SQL cùng các **bind parameters**:

```text
SELECT ... WHERE email = 'lan@example.test'
UPDATE credentials SET api_secret = 'actual-secret'
```

Truy vấn có tham số giúp chống SQL injection nhưng **không tự đảm bảo ORM logger sẽ không in bind values**. Cần cấu hình mức logging theo production và loại bỏ parameters chứa credentials/PII. Một số hệ thống có `log_statement` hoặc slow query logs ở DB/proxy; nếu query chứa literals thì **secret có thể chảy tới log máy chủ database**, không chỉ logger ứng dụng.

**Tốt hơn:** ghi `queryName="documents.findReadable"`, duration, row count (nếu được phép), safe failure code và statement identifier, thay vì in SQL có values. SQL exception có thể tiết lộ cấu trúc bảng, constraint names, khóa ngoại, nên không gửi nguyên về response hay security audit.

### 5.4. Authentication provider và lỗi OAuth/OIDC

Các đường sau dễ log nhầm secret:

- Callback URL chứa `code`/`state`, query debug của identity provider.
- Token exchange HTTP client log request body `client_secret` hoặc `code_verifier`.
- JWT verifier log nguyên compact JWT trong exception.
- Session service debug `Set-Cookie` hoặc token refresh response.
- MFA endpoint log OTP nhập sai để “debug người dùng”.

Audit-safe:

```text
flowRef: oauth_flow_812
provider: company-idp
stage: token-exchange
outcome: FAILED
reason: IDP_UNAVAILABLE
authenticatedSubjectRef: null
```

Chỉ ghi `authenticatedSubjectRef` sau khi identity đã được xác minh. `state`/`nonce` dùng trong protocol không cần được log để điều tra mỗi giao dịch; server có thể cấp một flow reference riêng.

### 5.5. Background jobs, queue, retry và dead-letter queue

Một queue message có thể chứa `webhookSecret`, `serviceToken`, `passwordResetLink` hoặc raw customer record. Logger thường ghi message khi retry:

```ts
// SAI: broker message chưa biết có những field nhạy cảm nào.
logger.warn({ message }, "job retry");
```

Thay bằng:

```json
{
  "event": "job.retry",
  "jobRef": "job_812",
  "workerService": "export-worker",
  "queue": "export-jobs",
  "attempt": 2,
  "reasonCode": "TEMPORARY_STORE_UNAVAILABLE",
  "tenantRef": "tenant_ref_1"
}
```

**Queue và DLQ bản thân cũng là kho dữ liệu cần bảo vệ.** Không nhầm “không log payload” với “có thể tùy ý đặt credential vào message”; secret nên được giữ trong secret manager và worker lấy qua workload identity khi cần. Nếu phải truyền secret qua queue theo một giao thức cụ thể, cần mã hóa, scope, TTL và quyền truy cập riêng; tránh sao chép nó vào retry diagnostics.

### 5.6. GraphQL, WebSocket và payload nhiều tầng

GraphQL error logging có thể ghi **toàn bộ query và variables**; variables có thể chứa password, OTP, token và dữ liệu cá nhân. WebSocket logging có thể in frame/message payload; stream subscribers có thể gửi signed capability hay tài liệu nhạy cảm.

Ghi thay:

- GraphQL operation name đã validate hoặc stable query ID, resolver/action class, outcome và request ID.
- WebSocket connection/session reference an toàn, message type đã allowlist, policy decision và tenant scope đã xác minh.
- Với nested field denial, action `document:read-confidential-notes` và reason code; **không log nội dung field bị chặn**.

Không đặt `query`/`variables`/`rawFrame` vào audit event chỉ vì HTTP status là 200; một GraphQL response có thể chứa field-level authorization error trong khi request tổng thể thành công.

### 5.7. Frontend, mobile và crash reporting

Client-side logs, browser console, mobile diagnostics và crash reports **không phải nơi đáng tin để lưu secret**. Các đoạn code rủi ro:

```ts
// SAI ngay cả trong môi trường có HTTPS.
console.debug("access token", accessToken);
console.log("login response", loginResponse);
captureException(error, { extra: { auth: authState } });
```

Trên mobile, log có thể lưu trong thiết bị, crash report hoặc logcat; trên web, console/browser extensions/support screenshot có thể nhìn thấy thông tin. Tắt debug logging trong bản phát hành không đủ nếu mã instrumentation vẫn gửi payload lên vendor telemetry.

Không ghi token trong analytics event, crash breadcrumbs, session replay hay URL của monitoring beacon. Chặn ở client và collector; tắt thu thập text input/password form, field chứa PII/credential trong session replay SDK.

### 5.8. Infrastructure, reverse proxy và vendor services

Ngay cả khi ứng dụng chỉ log metadata, reverse proxy/CDN/ingress/WAF/load balancer có thể ghi:

```text
request_uri
query_string
headers
response headers
upstream URL
request body sample
error page details
```

Cần kiểm tra cấu hình logging của **từng lớp**, bao gồm managed gateway, mesh, sidecar, APM agent, exception monitoring, edge analytics và collector. Đôi khi lỗi nằm ở access-log template của proxy, không phải code API.

## 6. Chiến lược phòng vệ: allowlist trước, redaction hỗ trợ

### 6.1. Vì sao denylist/regex không đủ?

Một số tên field nhạy cảm có thể là:

```text
password, pwd, passphrase, secret, api_key, apiKey,
client_secret, refreshToken, authorization, cookie,
set-cookie, sessionId, otp, recoveryCode, privateKey...
```

Denylist khó bao phủ alias, nested object, array, chuỗi JSON chứa JSON, error cause, URL path/query, base64 và field bất ngờ của SDK mới. Kẻ tấn công có thể cố đặt secret trong field tên `message` hoặc `note` để bypass pattern.

**Mô hình tốt hơn:** sự kiện audit được tạo từ **schema allowlist biết trước**; một field không nằm trong schema bị loại từ đầu. Redaction theo tên/path và detection trong collector chỉ là **lớp bổ sung** cho bug và third-party logs.

### 6.2. Đúng: xây event mới thay vì copy cả request

```ts
// ĐÚNG về hướng thiết kế.
const auditEvent = {
  event: "authorization.decision",
  requestId: trustedRequestId,
  verifiedSubjectRef: verifiedActor?.auditRef ?? null,
  action: "document:read",
  verifiedTenantRef: verifiedTenant.auditRef,
  policyVersion: decision.policyVersion,
  decision: decision.effect,
  reasonCode: decision.safeReasonCode,
};
await securityAudit.write(auditEvent);

// SAI: bất kỳ key nào trong req, token hoặc header đều đi vào log.
logger.info({ ...req, ...req.body, ...req.headers });
```

Trường `auditRef` phải là định danh do hệ thống tin cậy tạo, không chứa raw API key. `decision.safeReasonCode` nên thuộc enum do PDP/service định nghĩa, không lấy từ exception message do thư viện tạo.

### 6.3. Redaction theo path vẫn cần khi framework tự log

Ví dụ **lớp phòng vệ phụ** nếu dùng một logger hỗ trợ redact theo đường dẫn:

```ts
// Pseudocode cấu hình minh họa cho logger có redact paths.
const logger = createStructuredLogger({
  redact: {
    paths: [
      "req.headers.authorization",
      "req.headers.cookie",
      "res.headers.set-cookie",
      "req.body.password",
      "req.body.refreshToken",
      "req.body.client_secret",
      "error.config.headers.Authorization",
    ],
    censor: "[REDACTED]",
  },
});
```

**Đây không phải danh sách đầy đủ và không phải API được bảo đảm cho mọi logger.** Key/header có thể khác chữ hoa–thường, nested path/array, response object hoặc cách serializer ánh xạ. Đừng coi cấu hình trên cho phép dùng `logger.info(req)`. Ưu tiên không truyền đối tượng nhạy cảm vào logger ngay từ đầu và viết **regression tests cho serializer/framework version thật**.

### 6.4. Masking, truncation, hashing và suppression

| Kỹ thuật | Hợp lý khi | Rủi ro nếu dùng sai |
| --- | --- | --- |
| **Suppress/omit field** | Credential, key, password, token, body bí mật | Cần event metadata thay thế để điều tra |
| **Mask/redact field** | Lớp phòng vệ cho logger phụ, lỗi ngoài dự kiến | Đường dữ liệu khác có thể vẫn ghi raw |
| **Truncate value** | Client-provided user agent hay error label không nhạy cảm | Không biến raw token rút ngắn thành an toàn |
| **Hash** | ID có entropy đủ và mục đích hạn chế | Dictionary/correlation/PII leak |
| **Keyed HMAC fingerprint** | Cần liên kết sự kiện của một token ID/opaque value theo scope hẹp | Key/rotation/retention và chính fingerprint có thể nhạy cảm |
| **Opaque audit reference** | Có issuer/server quản lý credential record ID tách secret | Phải đảm bảo reference không được chấp nhận như capability |

Một **fingerprint** nên là ngoại lệ có threat model và review rõ, không phải default cho mọi `Authorization` header. Nếu ID của credential được thiết kế không thể dùng để xác thực, log `credentialRecordId` cùng action/outcome thường đơn giản và ít rủi ro hơn.

### 6.5. Tách audit/security log và debug log

Audit dùng để giải thích quyết định quyền và side effect; debug dùng để điều tra lỗi kỹ thuật, còn metric dùng để quan sát xu hướng. Mỗi loại có yêu cầu khác nhau:

| Luồng | Nội dung | Quyền/retention |
| --- | --- | --- |
| **Authorization audit** | Verified actor, action, policy, decision, reason, enforcement | Bảo vệ nghiêm, có thể retention theo compliance |
| **Application diagnostic** | Service, module, safe error class, duration, trace ref | Quyền theo nhóm vận hành, TTL ngắn hơn |
| **Metrics** | Counts/latency theo service/action class | Không có raw subject/token/resource ID làm label |
| **Security incident evidence** | Artifact đã kiểm soát/niêm phong phục vụ điều tra | Quyền đặc biệt, hold/expiry theo quy trình |

**Không kéo dài retention debug hoặc mở quyền đọc audit chỉ vì muốn tìm lỗi nhanh hơn.** Nếu một sự kiện cần forensic chi tiết hơn, sử dụng quy trình hỗ trợ có quyền truy cập riêng thay vì bật “log mọi thứ” toàn hệ thống.

## 7. TypeScript: tạo sự kiện authorization audit với schema cố định

Ví dụ dưới dùng TypeScript cho API tài liệu SaaS đa tenant. Ta mô hình hóa **verified context** từ authentication/PIP và **decision** từ PDP, sau đó tạo một object hoàn toàn mới theo schema. Hướng tiếp cận chính là **không bao giờ đưa `req` hoặc `Error` raw vào audit writer**.

### 7.1. Kiểu dữ liệu và reason codes có kiểm soát

```ts
type VerifiedPrincipal = Readonly<{
  subjectAuditRef: string;  // ID đã kiểm chứng, không phải access token
  clientAuditRef: string | null;
  active: boolean;
}>;

type VerifiedAuthzScope = Readonly<{
  principal: VerifiedPrincipal;
  action: "document:read" | "document:update" | "document:export";
  tenantAuditRef: string;   // chỉ từ trusted PIP/tenant resolver
  resourceType: "document";
  resourceAuditRef: string;
}>;

type SafeDenyReason =
  | "TENANT_MEMBERSHIP_MISSING"
  | "ACTION_PERMISSION_MISSING"
  | "OBJECT_PERMISSION_MISSING"
  | "DENY_BY_DEFAULT_NO_MATCHING_POLICY"
  | "FRESH_MFA_REQUIRED"
  | "SOD_VIOLATION";

type AuthzDecision =
  | {
      effect: "PERMIT";
      decisionRef: string;
      policyId: string;
      policyVersion: string;
    }
  | {
      effect: "DENY";
      decisionRef: string;
      policyId: string;
      policyVersion: string;
      reason: SafeDenyReason;
    }
  | {
      effect: "INDETERMINATE";
      decisionRef: string;
      policyId: string;
      policyVersion: string | null;
      reason: "PDP_UNAVAILABLE" | "PIP_UNAVAILABLE";
    };

type SafeAuditEvent = Readonly<{
  schemaVersion: "authz-audit-v1";
  eventId: string;
  occurredAt: string;
  requestRef: string;
  service: "documents-api";
  routeTemplate: string;
  principalRef: string | null;
  clientRef: string | null;
  action: string;
  tenantRef: string | null;
  resourceType: string | null;
  resourceRef: string | null;
  decision: "PERMIT" | "DENY" | "INDETERMINATE"
    | "AUTHENTICATION_REJECTED";
  reasonCode: string;
  policyId: string | null;
  policyVersion: string | null;
  decisionRef: string | null;
  enforcement: "BLOCKED" | "READ_SUCCEEDED"
    | "EFFECT_COMMITTED" | "NOT_YET_EXECUTED";
}>;
```

**TypeScript không phải runtime validation.** JS caller, deserialization và object spread vẫn có thể mang giá trị ngoài dự kiến. Production cần validate IDs, length, enum membership, charset, quyền đối với audit references và schema trước khi nhận vào sink. Không coi một string có tên `subjectAuditRef` tự nhiên là trusted.

### 7.2. Dùng builder allowlist, không generic serializer

```ts
function safeAuditRef(value: string): string {
  // Validation định dạng, KHÔNG chứng minh quyền/provenance của ID.
  if (!/^[a-zA-Z0-9:_-]{1,96}$/.test(value)) {
    throw new Error("INVALID_AUDIT_REFERENCE");
  }
  return value;
}

function buildAuthzAudit(input: {
  serverEventId: string;
  serverRequestRef: string;
  now: Date;
  verifiedScope: VerifiedAuthzScope;
  decision: AuthzDecision;
  routeTemplate: "GET /tenants/:tenantId/documents/:documentId"
    | "PATCH /tenants/:tenantId/documents/:documentId"
    | "POST /tenants/:tenantId/documents/export";
  enforcement: SafeAuditEvent["enforcement"];
}): SafeAuditEvent {
  const { verifiedScope: scope, decision } = input;
  // Chỉ xây các field trong schema, không spread input hoặc req.
  const event: SafeAuditEvent = {
    schemaVersion: "authz-audit-v1",
    eventId: safeAuditRef(input.serverEventId),
    occurredAt: input.now.toISOString(),
    requestRef: safeAuditRef(input.serverRequestRef),
    service: "documents-api",
    routeTemplate: input.routeTemplate,
    principalRef: safeAuditRef(scope.principal.subjectAuditRef),
    clientRef: scope.principal.clientAuditRef === null
      ? null
      : safeAuditRef(scope.principal.clientAuditRef),
    action: scope.action,
    tenantRef: safeAuditRef(scope.tenantAuditRef),
    resourceType: scope.resourceType,
    resourceRef: safeAuditRef(scope.resourceAuditRef),
    decision: decision.effect,
    reasonCode: decision.effect === "PERMIT"
      ? "POLICY_PERMIT"
      : decision.reason,
    policyId: safeAuditRef(decision.policyId),
    policyVersion: decision.policyVersion === null
      ? null
      : safeAuditRef(decision.policyVersion),
    decisionRef: safeAuditRef(decision.decisionRef),
    enforcement: input.enforcement,
  };
  return Object.freeze(event);
}
```

Các thông tin tên route/action thuộc **server-known enum**; khi thêm action phải cập nhật schema, test và policy. Chưa nên xây event `EFFECT_COMMITTED` ngay khi PDP trả PERMIT vì chưa có bằng chứng business transaction thành công. Denial nên được ghi `BLOCKED` **sau khi PEP thực sự chặn**; với side effect đã chạy trước deny phải báo sự cố, không khai “blocked”.

### 7.3. Đường xác thực lỗi có schema riêng, không decode JWT làm actor

```ts
type AuthFailureReason =
  | "AUTH_TOKEN_MISSING"
  | "AUTH_TOKEN_INVALID"
  | "AUTH_TOKEN_EXPIRED"
  | "SESSION_REVOKED";

function buildAuthFailureAudit(input: {
  serverEventId: string;
  serverRequestRef: string;
  reason: AuthFailureReason;
  now: Date;
}): SafeAuditEvent {
  return {
    schemaVersion: "authz-audit-v1",
    eventId: safeAuditRef(input.serverEventId),
    occurredAt: input.now.toISOString(),
    requestRef: safeAuditRef(input.serverRequestRef),
    service: "documents-api",
    routeTemplate: "AUTHENTICATED_API_ENTRYPOINT",
    principalRef: null,
    clientRef: null,
    action: "identity:authenticate",
    tenantRef: null,
    resourceType: null,
    resourceRef: null,
    decision: "AUTHENTICATION_REJECTED",
    reasonCode: input.reason,
    policyId: null,
    policyVersion: null,
    decisionRef: null,
    enforcement: "BLOCKED",
  };
}
```

**Không có token raw, JWT claims, email từ payload lỗi hoặc query/body trong event.** Nếu authentication layer xác minh client service độc lập dù user token lỗi, có thể thêm `verifiedClientRef` từ nguồn đó theo schema — không gán thông tin chưa được verify.

### 7.4. Audit writer không nhận tùy ý mọi object

```ts
interface AuthorizationAuditWriter {
  enqueueDurably(event: SafeAuditEvent): Promise<void>;
}

async function emitAuthorizationAudit(
  writer: AuthorizationAuditWriter,
  event: SafeAuditEvent,
): Promise<void> {
  // Serialization schema phải được kiểm tra runtime trước khi ingest.
  // Ví dụ API writer chỉ nhận SafeAuditEvent, không nhận Error/Request.
  await writer.enqueueDurably(event);
}

// Dùng:
const audit = buildAuthzAudit({
  serverEventId: secureIds.newAuditId(),
  serverRequestRef: req.trustedRequestRef,
  now: new Date(),
  verifiedScope,
  decision,
  routeTemplate: "GET /tenants/:tenantId/documents/:documentId",
  enforcement: decision.effect === "PERMIT"
    ? "NOT_YET_EXECUTED"
    : "BLOCKED",
});
await emitAuthorizationAudit(auditWriter, audit);
```

`secureIds`/`req.trustedRequestRef`/`auditWriter` là những thành phần minh họa. Nếu `verifiedScope` chưa có vì user bị chặn trước membership, **không** dựng giả object chứa tenant/client values tự khai. Dùng event authn/scope-rejection riêng, với `requestedTenantRef` được đánh dấu **untrusted** nếu cần.

### 7.5. Chống unknown fields tại ranh giới ingest

Một sink nhận JSON qua broker có thể bị gửi object độc hại, kể cả khi producer TypeScript chuẩn:

```json
{
  "eventId": "audit_10027",
  "requestRef": "req_742",
  "authorization": "Bearer secret-value",
  "cookie": "session-secret",
  "debugPayload": {"refreshToken": "secret-value"}
}
```

Một audit ingestion service an toàn phải **validate exact schema**, reject/quarantine unknown sensitive fields trước khi ghi vào search index, **không log raw rejected payload** để “debug schema violation”. Có thể ghi:

```json
{
  "event": "audit_event_rejected",
  "reasonCode": "SCHEMA_UNKNOWN_FIELD",
  "sourceService": "documents-api",
  "payloadSizeClass": "SMALL",
  "requestRef": "req_742"
}
```

Đừng đặt unknown key/value trực tiếp vào `reasonCode`; điều đó sẽ rò secret lần thứ hai.

### 7.6. Runtime validation là ranh giới quan trọng

Phần schema code trên minh họa một **builder mạnh** nhưng không ngăn một đoạn JavaScript khác cast object thành `SafeAuditEvent`. Vì vậy:

1. Logger API nên được ẩn sau module/service thống nhất.
2. Audit sink kiểm tra runtime exact keys, types và giới hạn.
3. Unknown fields phải bị từ chối, không tự truyền sang SIEM.
4. Chặn `logger.info(req)` bằng lint/code review và test regression.
5. Giữ security audit separate khỏi debug logging tùy ý.

Không ép tất cả lỗi kỹ thuật thành denial audit: như `PDP timeout` là `INDETERMINATE` còn `requestId` invalid trước authentication là validation/security metadata failure. **Nguồn và ý nghĩa event phải trung thực**, không phải chỉ schema hợp lệ.

## 8. API/PEP: vừa deny an toàn vừa không lộ secret

### 8.1. Luồng ở ranh giới server

```mermaid
flowchart TD
    A[Client gửi token và request] --> B[Authentication verifier]
    B -->|Invalid| I[Authn reject: không log token]
    B -->|Verified| C[PIP lấy tenant & resource context]
    C --> D[PDP RBAC/ABAC/ACL]
    D -->|DENY| E[PEP block, tạo safe denial event]
    D -->|INDETERMINATE| F[PEP fail closed, safe error class]
    D -->|PERMIT| G[Business handler]
    G --> H[DB/worker commit guards]
    H --> J[Audit effect thực, không raw response]
    I --> K[Durable safe audit pipeline]
    E --> K
    F --> K
    J --> K
```

Authentication/PDP có thể cần **đọc secret trong memory** để xác minh, nhưng logger không cần nhận bản sao. Với request sử dụng cookie browser, **CSRF verification** cho state-changing operation là một kiểm tra khác với RBAC/ABAC; audit chỉ ghi kết quả kiểm tra, không ghi raw CSRF token.

### 8.2. API handler TypeScript minh họa

```ts
// Pseudocode Express-like. Các service/helper chưa phải API chạy sẵn.
app.get(
  "/tenants/:tenantId/documents/:documentId",
  async (req, res) => {
    const requestRef = req.trustedRequestRef;
    // Authentication middleware nhận credential; KHÔNG log headers.
    const result = await authentication.verifyFromRequest(req);
    if (result.kind !== "VERIFIED") {
      const event = buildAuthFailureAudit({
        serverEventId: secureIds.newAuditId(),
        serverRequestRef: requestRef,
        reason: result.safeReason,
        now: new Date(),
      });
      await auditWriter.enqueueDurably(event);
      return res.status(401).json({
        code: "UNAUTHENTICATED", requestRef,
      });
    }

    const requestedTenant = parseTenantId(req.params.tenantId);
    const requestedResource = parseDocumentId(req.params.documentId);

    // Membership PIP xác minh tenant, không tin URL như quyền.
    const verifiedScope = await authorization.resolveReadableScope({
      actor: result.principal,
      requestedTenant,
      requestedResource,
      action: "document:read",
    });
    if (!verifiedScope) {
      await securityAudit.recordSafeScopeRejection({
        actorRef: result.principal.subjectAuditRef,
        requestRef,
        action: "document:read",
        routeTemplate: "GET /tenants/:tenantId/documents/:documentId",
        reasonCode: "TENANT_OR_RESOURCE_SCOPE_REJECTED",
      });
      return res.status(404).json({ code: "NOT_FOUND", requestRef });
    }

    const decision = await authorization.evaluate(verifiedScope);
    if (decision.effect !== "PERMIT") {
      const event = buildAuthzAudit({
        serverEventId: secureIds.newAuditId(),
        serverRequestRef: requestRef,
        now: new Date(),
        verifiedScope,
        decision,
        routeTemplate: "GET /tenants/:tenantId/documents/:documentId",
        enforcement: "BLOCKED",
      });
      await auditWriter.enqueueDurably(event);
      return res.status(
        decision.effect === "DENY" ? 404 : 503
      ).json({
        code: decision.effect === "DENY"
          ? "NOT_FOUND" : "UNAVAILABLE",
        requestRef,
      });
    }

    // Vẫn cần truy vấn đúng tenant/object và field serializer.
    const doc = await documents.findReadableWithinTenant(verifiedScope);
    if (!doc) {
      return res.status(404).json({ code: "NOT_FOUND", requestRef });
    }
    return res.status(200).json(
      serializeAuthorizedDocumentFields(doc, result.principal)
    );
  },
);
```

Các hàm `authentication.verifyFromRequest`, `authorization.resolveReadableScope` và `auditWriter.enqueueDurably` là pseudocode, cần triển khai và test. **Đừng dùng `console.error(req)` trong catch mặc định.** Bản production cần error boundary cho PIP/PDP/audit failures với deny/fail-closed và safe error codes, không cho exception làm request rơi vào branch permit hoặc lộ stack/token.

### 8.3. Đọc tài liệu thành công chưa có nghĩa được log nội dung

Ngay cả khi PDP trả PERMIT và API trả tài liệu cho user có quyền, logger **không được tự lưu toàn bộ response**. Quyền đọc D42 của Lan chỉ có hiệu lực trong scope API/resource, không đồng nghĩa nhóm vận hành log có quyền đọc D42. Nếu cần audit success:

```json
{
  "action": "document:read",
  "resourceRef": "doc_ref_42",
  "tenantRef": "tenant_ref_1",
  "decision": "PERMIT",
  "enforcement": "READ_SUCCEEDED",
  "requestRef": "req_742"
}
```

**Không có document body, download URL hay bytes trả về**.

### 8.4. Lỗi trước khi biết subject thì không log body “để biết ai”

Một API nhận malformed JWT hoặc access token:

```text
authentication.verify(token) -> INVALID_SIGNATURE
audit:
  authenticationResult = REJECTED
  reasonCode = AUTH_TOKEN_INVALID
  verifiedSubjectRef = null
  requestRef = server-generated
```

Không parse token payload rồi gắn `sub` vào `verifiedSubjectRef` trước khi xác thực. Một attacker có thể gửi token giả mang `sub=platform_admin` để gây sai attribution hoặc tạo alert vào tài khoản người khác.

### 8.5. Mandatory audit và audit sink failure

Nếu policy bắt buộc có durable audit trước khi thực hiện high-risk action, outage của audit sink phải **ngăn commit** theo workflow. Với denied request, dù audit writer lỗi, **PEP vẫn DENY**; tùy policy có thể trả lỗi an toàn và ghi nhận audit gap qua kênh khác. Không biến lỗi log thành grant:

```ts
// SAI: logging exception dẫn đến side effect trái quyền.
try {
  if (!allowed) await auditWriter.enqueueDurably(denialEvent);
} catch {
  allowed = true;
}
```

**Không thể tuyên bố mọi denial đã được lưu** khi tất cả durable sinks đang unavailable. Cần có failure contract, metric gap, alert, bounded retry và đối soát; không tạo log event `DURABLE` trước khi nhận ack bền vững.

## 9. Tracing, metrics, SQL, queue và log collector

### 9.1. Trace context không phải nơi truyền token

Distributed tracing giúp theo dõi một request qua gateway, auth service, PDP, DB và worker. Nhưng trace spans có thể bị gửi sang vendor observability và lưu lâu, nên các thuộc tính span cũng phải tuân thủ **không log secret**.

Những thông tin thường hữu ích:

```json
{
  "service.name": "documents-api",
  "http.request.method": "GET",
  "http.route": "/tenants/:tenantId/documents/:documentId",
  "http.response.status_code": 403,
  "authz.action": "document:read",
  "authz.decision": "DENY",
  "authz.reason_code": "OBJECT_PERMISSION_MISSING",
  "authz.policy_version": "v12"
}
```

Đây là **attribute names minh họa**; thuộc tính `authz.*` do ứng dụng tự định nghĩa theo convention nội bộ. Tránh:

```text
http.request.header.authorization
http.request.header.cookie
http.response.header.set-cookie
url.full (khi có token/query nhạy cảm)
http.request.body
exception.message (khi library có thể nhúng secret)
rpc.request.payload
db.query.parameter_values
```

Không có bảo đảm rằng mọi instrumentation tự động đã bật chế độ an toàn. Cần xem version SDK/exporter và cấu hình header/body capture thật, không chỉ code tự viết.

### 9.2. OpenTelemetry: đặt boundary trước khi export

```text
API/SDK instrumentation
    -> Span attributes / logs / events (đã giới hạn ở nguồn)
    -> Local exporter / collector processor (filter/redact bổ sung)
    -> Queue / vendor observability
    -> Search index / dashboard / alert / export
```

Collector filter có thể giúp chặn những field đã biết trước khi đi sang vendor, nhưng **không thay việc producer tránh tạo secret attributes**. Nếu secret đã nằm trong span memory, debug exporter hoặc agent spool, việc sanitize ở downstream không xóa được các bản sao trước đó.

Đừng đưa bearer token vào `baggage` hoặc custom trace header để “truyền user identity” giữa services. Baggage có thể bị propagate sang downstream, log hoặc external vendor. Nếu cần propagation identity, dùng protocol authentication/delegation được bảo vệ riêng và xác minh ở bên nhận.

### 9.3. Metrics: cardinality và bí mật

Một metric không nên mang:

```text
authorization_denied_total{
  token="Bearer ...",
  email="lan@example.test",
  resource_id="D42",
  session_id="session-secret"
}
```

Nó vừa có thể lộ secret/PII, vừa tạo **high cardinality** làm tăng chi phí và giảm hiệu năng. Ghi:

```text
authorization_decisions_total{
  service="documents-api",
  action_class="read",
  effect="DENY",
  reason="OBJECT_PERMISSION_MISSING"
}
```

Reason codes và action classes nên là **enum hữu hạn**. Muốn tra một request cụ thể, dùng audit store có RBAC/tenant scope và server-generated request ID; không dùng metric labels như một index thay thế audit.

### 9.4. DB bind values, prepared statements và driver logs

Các hệ thống SQL có nhiều điểm logging:

| Điểm | Nguy cơ | Cách quản lý |
| --- | --- | --- |
| ORM query logger | In tham số `email`, `api_key`, `password_hash` | Tắt values/raw query với dữ liệu nhạy cảm, dùng queryName |
| Driver exception | Error chứa SQL literal/connection URL | Map sang safe error class và trace ref |
| DB server slow query log | Có thể ghi statement chứa secret nếu literal | Dùng prepared statements, xem setting và query patterns |
| Query tracing/APM | Span ghi `db.statement` có bind values hoặc raw SQL | Giới hạn attributes theo policy |
| Migration logs | SQL tạo role/credential hoặc secrets | Không echo secret; dùng secret manager |
| Connection string diagnostics | URI chứa username/password | Chỉ log alias/cluster ID không chứa credentials |

Không ghi DSN raw vì `postgres://user:password@host/db` có thể chứa credential. TLS connection hoặc disk encryption không làm việc xuất DSN sang log trở nên chấp nhận được.

### 9.5. Consumer/producer logging nên dùng ID có integrity

Khi message broker gặp lỗi deserialization:

```text
BAD:
  "failed event: { entire raw payload, headers, authorization, ... }"

SAFE:
  event="messaging.decode_failed"
  source="invoice-events"
  messageRef="msg_812" (verified or server-generated)
  schemaVersion="invoice-v2"
  errorClass="SCHEMA_VALIDATION_FAILED"
  payloadSizeClass="MEDIUM"
```

Nếu messageRef lấy từ header do producer không đáng tin, cần đánh dấu `untrustedMessageRef` hoặc dùng ID do broker/gateway cấp. Đừng cho attacker chỉnh `tenantId` trong message rồi log thành verified tenant của job. Worker có thể lưu metadata payload integrity/producer authz check mà không ghi nguyên credential.

### 9.6. Audit writer và business transaction

Một transaction commit nghiệp vụ được phép có thể ghi **outbox event gồm metadata an toàn** trong cùng transaction để bảo đảm audit side effect. Với request bị DENY mà business transaction rollback, đừng đặt **denial audit bắt buộc** trong chính transaction bị rollback rồi khẳng định đã lưu.

```text
DENY before effect:
  PEP blocks
  -> safe denial event into independent durable audit channel

PERMIT and business commit:
  transaction writes data + safe audit outbox event atomically
  -> dispatcher sends event with idempotent eventId
```

Một outbox event có `payload` JSON **vẫn có thể chứa secret** nếu developer dùng `payload = req.body`. Outbox là cơ chế durability, không tự sanitizer. Chỉ đưa **schema audit-safe**, kiểm soát quyền đọc outbox/broker, retention và retry diagnostics.

### 9.7. Logging của hệ thống secret manager

Khi IAM/KMS/secret manager trả lỗi, không ghi `secretValue` hoặc tài liệu credential response. Các trường thường đủ:

```json
{
  "event": "secretmanager.access_failed",
  "service": "payout-worker",
  "secretRef": "payout-provider-key-v4",
  "operation": "READ_SECRET",
  "reasonCode": "PERMISSION_DENIED",
  "policyVersion": "iam-policy-v7",
  "requestRef": "req_742"
}
```

`secretRef` trong ví dụ là **logical alias được phân loại và cho phép ghi theo policy**; trong một số tổ chức ngay cả tên secret/path cũng nhạy cảm và cần thêm masking. Không ghi raw KMS ciphertext, secret JSON, private key hoặc key material kể cả khi lỗi permission.

## 10. Quyền truy cập, thời gian lưu giữ và hạ tầng log

### 10.1. Một log store cũng là tài nguyên cần authorization

Hãy áp mô hình:

```text
subject: security analyst / SRE / support / tenant auditor
action: logs:search | logs:read | logs:export | logs:delete
resource: audit event, index, export artifact
context: tenant, purpose, incident ticket, time, classification
```

Một support agent có quyền `logs:read-summary` không tự có quyền `logs:read-security-detail` hoặc xem event thuộc T2. Một platform admin cũng không mặc nhiên được lấy raw logs chứa mọi dữ liệu khách hàng ngoài break-glass workflow và kiểm toán.

### 10.2. Ma trận quyền tham khảo

| Vai trò | Cho phép | Cấm/giới hạn |
| --- | --- | --- |
| Application runtime | Append safe events qua writer | Search/delete/update event history |
| SRE on-call | Xem metrics, safe diagnostics theo service | Token/PII/raw payload, export hàng loạt |
| Security analyst | Query denied events theo incident/scope | Đọc ngoài phạm vi hoặc chia sẻ tùy ý |
| Tenant auditor | Chỉ xem audit summary/events đã scoped T1 | Tenant T2, platform-level secrets |
| Audit pipeline service | Ingest/index/retention theo hợp đồng | Tự quyết định bypass tenant policy |
| Compliance retention worker | Thực thi retention/redaction đã duyệt | Delete tự do hoặc tắt audit logging |
| Break-glass operator | Quyền khẩn cấp có ticket/MFA/time limit | Sử dụng không ghi audit hoặc không mục đích |

Việc **không ghi secret** giúp giảm hậu quả nếu reader bị xâm nhập, nhưng log vẫn chứa security metadata/PII có thể nhạy cảm. Dùng least privilege, MFA, purpose binding, time-bound access, tenant filters và audit cả thao tác `logs:export`.

### 10.3. RLS, field-level policy và search index

Nếu audit events nằm trong PostgreSQL, có thể sử dụng RLS theo tenant/role, nhưng phải lưu ý event có thể chứa **requested tenant untrusted**. Một attacker gửi URL `/tenants/T2` không được tự đưa event vào một tenant index mà T2 có thể xem như hoạt động thật của T2. Phân biệt verified tenant và requested tenant, điều chỉnh partition/ACL theo nguồn thẩm quyền.

Nếu dữ liệu được đồng bộ sang Elasticsearch/OpenSearch, SIEM hoặc warehouse, **RLS của database nguồn không tự áp ở các bản sao**. Index/search filter, export API, alert dashboard và data warehouse cũng cần enforcement riêng.

### 10.4. Retention phải có mục đích

Hãy tách:

- Security audit cần đủ thời gian theo nghĩa vụ vận hành/pháp lý, với schema an toàn và kiểm soát truy cập.
- Debug application logs có TTL thường ngắn hơn, vì chứa nhiều metadata dễ liên kết.
- Metrics đã tổng hợp phục vụ xu hướng không có token/PII.
- Incident evidence có hold/chain-of-custody riêng khi phát sinh sự cố.
- Backup, replicas, object storage, dead-letter và vendor exports có thời gian lưu riêng phải được kiểm kê.

Không giữ debug log “mãi mãi” để phòng trường hợp sau này cần tìm lỗi. Mọi tăng retention hoặc gửi log sang vendor khác phải được đánh giá quyền riêng tư, bảo mật, data residency và mục đích.

### 10.5. Transport, encryption và access auditing

Sử dụng TLS/mTLS hoặc kênh bảo vệ giữa producer–collector–broker–sink tùy kiến trúc; mã hóa at rest và quản lý key; hạn chế quyền vận hành collector/index. Nhưng **encryption không thay suppression**: người có quyền hợp lệ đọc dashboard hoặc exporter vẫn đọc được plaintext log sau giải mã.

Theo dõi ai tìm, xem, tải hoặc chia sẻ bản ghi security audit. Không ghi raw secret của người truy cập log vào chính audit access event; thay bằng authenticated operator reference, action, scope, ticket và outcome.

### 10.6. Data loss prevention và secret scanning

Có thể triển khai rule/detector cho những dạng dễ nhận biết:

```text
Authorization: Bearer ...
Cookie: ...
-----BEGIN PRIVATE KEY-----
client_secret=...
api_key=...
token trong URL dạng reset/verify/invite/download
```

**Không nên dựa hoàn toàn vào regex**: một secret có thể không có prefix, bị encode/cắt/chia hoặc nằm trong structured object; và false positive có thể cao. Secret scanning nên là **phát hiện và điều tra bổ sung**. Khi scanner phát hiện, **không tái xuất secret trong alert, ticket hoặc Slack**; báo loại, nguồn, event reference và mức độ nghiêm trọng.

### 10.7. Log pipeline bị lỗi thì sao?

Một logger hỏng không được dẫn tới:

```text
catch (err) { return PERMIT; }
logger.failed -> skip authentication/policy
logger.failed -> serialize entire req "for troubleshooting"
```

Với high-risk action mà durable audit là nghĩa vụ bắt buộc, không commit khi không bảo đảm audit theo contract. Với denial, PEP vẫn chặn dù sink lỗi; ghi metric/gap và dùng approved fallback nếu có. **Không thể khẳng định mọi denial đã được lưu** trong outage toàn bộ sink, nhưng không được đổi thất bại audit thành quyền.

## 11. Khi đã lỡ log secret: xử lý như một sự cố bảo mật

Nếu phát hiện access token, refresh token, session cookie, private key hoặc link reset password đã được ghi vào production log, **không chỉ xóa một dòng trong dashboard rồi kết luận đã an toàn**. Secret có thể tồn tại ở log agent, collector, queue, index, object storage, alert, ticket, export, backup hoặc bản cache của vendor.

### 11.1. Quy trình xử lý theo thứ tự ưu tiên

1. **Xác minh và khoanh vùng thông tin tối thiểu:** loại secret, nguồn ghi, cửa sổ thời gian, service/tenant bị ảnh hưởng, phạm vi đọc và những sink đã nhận dữ liệu. Tránh copy secret raw vào chat/ticket.

2. **Ngăn rò mới:** tắt serializer/raw header capture hoặc rollback cấu hình/đoạn code gây lộ. Nếu tiếp tục thu thập log, chuyển sang schema allowlist. Không làm gián đoạn các chốt authentication/authorization.

3. **Thu hồi/rotate credential có thể bị lộ:** ví dụ revoke refresh tokens, rotate API key/secret, invalidate session nếu có thể, rotate signing key theo quy trình; với access token không thể revoke tức thời, xem TTL/scope và biện pháp cô lập.

4. **Giảm quyền xem và ngăn lan truyền:** giới hạn truy cập index/export, tắt forwarding không cần thiết, kiểm soát bản sao và vendor sharing; đồng thời bảo toàn bằng chứng phục vụ điều tra theo chính sách.

5. **Đối soát truy cập và hành động trái phép:** dùng safe audit metadata, actor/session/credential record reference, thời gian phát sinh và dấu hiệu sử dụng bất thường. Không coi “chưa thấy login lạ” là bằng chứng chắc chắn không bị khai thác.

6. **Xử lý lưu trữ và thông báo:** xác định bản sao, retention, khả năng purge/reindex và nghĩa vụ tuân thủ/quyền riêng tư. Xóa/ẩn danh theo quy trình đã được phê duyệt mà không xóa bằng chứng điều tra trái chính sách.

7. **Phòng tái diễn:** thêm regression test, linter/code review, cấu hình logging/tracing an toàn, detector và kiểm tra lại quyền export/log dashboards.

Đây là trình tự **minh họa**; khi secret có thể bị dùng ngay để gây side effect nguy hiểm, **revoke/rotate và cô lập đường truy cập cần ưu tiên thực hiện khẩn cấp**, song song với xác minh nguồn leak.

### 11.2. Mức độ nghiêm trọng phụ thuộc loại secret và phạm vi

| Secret bị lộ | Rủi ro có thể xảy ra | Ứng phó ban đầu |
| --- | --- | --- |
| Active session cookie | Chiếm phiên nếu cookie còn dùng được | Invalidate/rotate session, kiểm tra session activity |
| Refresh token | Đổi lấy access token mới | Revoke token family/rotation theo thiết kế |
| Access token | Truy cập tài nguyên trong scope/thời hạn | Revoke nếu hỗ trợ, giới hạn lifetime, theo dõi abuse |
| API key dài hạn | Gọi API dưới service/client identity | Rotate, disable key cũ, kiểm tra quota/usage |
| OAuth authorization code | Có thể bị dùng trong flow hợp lệ khi còn hiệu lực | Điều tra flow; invalidate nếu provider hỗ trợ |
| Password reset/magic link | Chiếm tài khoản khi link còn hiệu lực | Vô hiệu token, yêu cầu phát hành lại |
| OTP/TOTP seed/recovery code | Giảm hoặc vượt yếu tố MFA tùy loại | Reset enrollment/recovery codes và tăng giám sát |
| Private signing key | Có thể forge token/signature | Rotate key và đánh giá tất cả token đã ký/issuer |
| Pre-signed export URL | Tải dữ liệu đến khi hết hiệu lực | Revoke artifact/grant, giới hạn download và kiểm tra access |

Không phải mọi API token bị log đều đã bị sử dụng, nhưng việc mất kiểm soát nó qua log là một **sự kiện cần đánh giá rủi ro nghiêm túc**. Đừng giữ nguyên credential chỉ vì biết rằng access token “sẽ tự hết hạn” nếu scope và mức độ truy cập có thể gây hậu quả lớn.

### 11.3. Vì sao “xóa ở SIEM” có thể không đủ?

```text
Application stdout
  -> node/container log file
  -> log agent buffer
  -> message broker/retry/DLQ
  -> central index + alert
  -> SIEM + search cache + snapshot/backup
  -> support export/ticket/notification
```

Secret có thể được đọc ở **bất kỳ điểm nào**, nên containment và removal phải xét các lớp này. Không có một lệnh `DELETE FROM logs` chung bảo đảm đã xóa mọi bản sao. Ngoài ra, một số hệ thống immutable/WORM không hỗ trợ xóa ngay; khi đó **credential revocation và access isolation** đặc biệt quan trọng.

### 11.4. Viết incident ticket không chứa chính secret

Ticket tốt:

```text
Incident: SECRET_EXPOSURE_IN_LOGS
Secret class: REFRESH_TOKEN
Affected service: auth-api
Observed window: 2026-11-28 10:00–10:15 UTC
Detected source: request error serializer
Affected sink refs: log-index-4 / broker-topic-2
Secret values: NOT COPIED
Revocation status: IN_PROGRESS
Containment status: header capture disabled
Follow-up: verify vendor copies / run regression tests
```

**Không** dán token/mật khẩu vào ticket, email, Slack, dashboard screenshot hoặc pull request nhằm “minh chứng lỗi”. Nếu thực sự cần vật chứng byte-level, dùng kho forensic hạn chế quyền và cách trao đổi an toàn được tổ chức phê duyệt.

### 11.5. Giữ audit chuẩn trong quá trình xoay khóa

Khi rotate key/token, audit vẫn cần ghi **ai yêu cầu rotate, actor/service nào thực hiện, credential record nào, trạng thái, policy, timestamp**. Không ghi giá trị key cũ hoặc mới, không ghi response từ secret manager. Với token đã bị revoke, safe audit references giúp điều tra mà không giữ raw token để so sánh.

## 12. Ma trận kiểm thử: bảo đảm secret không đi vào log

Một hệ thống chỉ kiểm thử formatter/logger ở unit level có thể bỏ sót proxy, APM, ORM, error handler, exporter hoặc vendor SDK. Cần kiểm thử **từ entry point đến sink**, với credential **giả, không có giá trị thực** và môi trường test được cô lập.

| Nhóm | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| Request headers | Có `Authorization: Bearer TEST_ONLY...` | Không xuất hiện ở app/collector/SIEM log |
| Request headers | Cookie phiên trong request | Không ghi raw `Cookie` |
| Response headers | Response login/refresh có `Set-Cookie` | Không ghi raw cookie |
| Authn deny | Token sai signature | `AUTH_TOKEN_INVALID`, không dump compact JWT |
| Authn deny | Token quá hạn | Log reason, không log token |
| Authn deny | JWT giả `sub=admin` | Không ghi `verifiedSubjectRef=admin` |
| Authn permit | JWT valid user Lan | Log safe subject ref, không log claims/body token |
| Password login | Body có password | Không log password từ request/validation/error |
| Password reset | Link có reset token trong query | Route template; không ghi raw URL |
| Magic login | Token nằm trong path segment | Route template, không ghi segment token |
| MFA verification | OTP sai | Log `MFA_VERIFICATION_FAILED`, không log OTP |
| MFA enrollment | TOTP seed/QR payload | Không log seed, OTP hoặc provisioning URI |
| Recovery codes | User tái tạo codes | Không log mã, chỉ event/outcome |
| API key creation | Response trả một lần raw key | Không log response body/key |
| API key verification | Key invalid | Không ghi prefix/hash/raw key không có policy |
| Client secret | OAuth token exchange error | Không log `client_secret` |
| OAuth callback | Redirect có `code`/`state` | Không log raw URL/query |
| PKCE | `code_verifier` trong token exchange | Không log verifier |
| OIDC | ID token chứa email/claims | Không log JWT hoặc toàn claims |
| CSRF | Token kiểm tra không hợp lệ | Log verification outcome, không raw token |
| Webhook | Signature header sai | Log signature status, không log signature secret |
| Signed URL | Export/download link thất bại | Không log chữ ký/query capability |
| GraphQL | Variables chứa password/OTP | Không ghi query variables/raw errors |
| GraphQL denied field | HTTP 200, nested field DENY | Audit action/reason, không log field value |
| WebSocket | Message chứa token | Chỉ log type/event ref |
| Mobile crash | Login state giữ token | SDK breadcrumbs/extra bị redact |
| Browser console | Debug auth response | Không log access/refresh token |
| Session replay SDK | Form login/MFA | Các field nhạy cảm không được capture |
| Reverse proxy | Access log request URI | Route template hoặc sanitized path, không query secret |
| CDN/WAF | Edge trace body/header capture | Không lưu token/raw signed URL |
| APM span | HTTP instrumentation tự động | Không có authorization/cookie/url.full nhạy cảm |
| Trace baggage | Client gửi credential trong baggage | Reject/strip; không propagate hoặc log |
| Exception | HTTP client error giữ request config | Chỉ safe error class, không raw config |
| Nested error cause | Error chain có token | Không serialize cause raw |
| ORM | Query update password/API key | Không log SQL bind values |
| DB server | Slow query với literal credential | Config/query pattern tránh log raw |
| Connection diagnostics | DSN chứa `user:pass@host` | Log cluster alias, không DSN |
| Queue retry | Message có payload nhạy cảm | Log jobRef/attempt/errorClass, không payload |
| DLQ console | Operator xem failed message | Quyền truy cập giới hạn; không expose secret |
| Worker | Job với embedded credential | Không log payload/context raw |
| Secret manager | Key read denied | Log logical ref + reason, không value |
| KMS | Signing/encryption failed | Không log key material/ciphertext |
| Unknown field | Body có `customToken` | Allowlist bỏ field ngay từ nguồn |
| Nested JSON | `metadata.auth.secret` nằm sâu | Unknown nested fields không lọt log |
| Array | Danh sách request chứa token ở item thứ 2 | Không log array raw |
| Alias/casing | `apiKey`/`API_KEY`/`X-Api-Key` | Không dựa duy nhất vào một denylist |
| Structured logger | Developer gọi `logger.info({req})` | Lint/test review phát hiện; không sản xuất |
| Third-party logger | SDK serialize request object | Test integration xem raw sink và cấu hình |
| Log injection | Header chứa newline và fake `PERMIT` | Escape/truncate; không tạo event giả |
| High-cardinality metric | Label là raw session/token/resource | Không tạo labels này |
| Reused request ID | Client tự đặt `X-Request-Id` độc hại | ID server trusted và chuẩn hóa |
| Tenant spoofing | Header `X-Tenant-Id:T2` | Không log như verifiedTenantRef |
| PDP deny | Resource ngoài ACL | Safe reason/policy/version, không secret/resource body |
| PDP timeout | Error chứa PIP URI/credential | `INDETERMINATE` và safe failure class |
| Audit sink reject | Unknown field `Authorization` | Quarantine/reject an toàn, không log rejected payload |
| Audit sink unavailable | Mandatory audit high-risk | Fail closed; không dump request để retry |
| Audit duplicate | Broker gửi event hai lần | Dedup theo event ID, không giữ raw payload |
| Search index | Audit event được index | Exact schema; không có credential field |
| Dashboard | Support chỉ được xem metadata | Không có raw log vượt field/tenant |
| Export | Analyst tải CSV từ logs | Permission + field policy, không secret |
| Alerts | Scanner tìm ra token-shaped data | Alert chỉ chứa event ref/class, không token |
| Retention | Log hết TTL | Purge theo policy, kiểm tra replicas/backups |
| Rotation | Một secret đã lộ và được rotate | Không ghi secret mới/cũ trong incident log |
| Cross-environment | Production logs được gửi sang staging | Bị chặn hoặc sanitized/scope có chủ đích |
| Policy release | Logger SDK cập nhật version | Regression test đối chiếu sink output |
| Load | Hàng nghìn 401/403 | Không tăng tỷ lệ secret capture hoặc log storm |
| Partial batch | Một item denied trong bulk | Audit kết quả, không log cả item payload |
| Impersonation | On-behalf-of user | Phân biệt actor/represented subject, không raw delegation token |
| Grant revoked | Request cũ bị deny | Log grant/version ref phù hợp, không access token |

### 12.1. Unit test với synthetic secrets

Đặt **marker giả không dùng trong production** vào request header/body, rồi kiểm tra **chuỗi đã serialize thực sự**:

```ts
// Pseudocode test runner. Các token này là chuỗi giả cho kiểm thử.
const synthetic = {
  authorization: "Bearer TEST_ONLY_NON_REAL_ACCESS_TOKEN_123",
  cookie: "__Host-session=TEST_ONLY_NON_REAL_COOKIE_456",
  password: "TEST_ONLY_NON_REAL_PASSWORD_789",
  refreshToken: "TEST_ONLY_NON_REAL_REFRESH_TOKEN_987",
  signedUrl: "/download/EXP-42?sig=TEST_ONLY_NON_REAL_SIG_654",
};

const safe = buildAuthzAudit({
  serverEventId: "audit_100",
  serverRequestRef: "req_742",
  now: new Date("2026-11-28T12:00:00.000Z"),
  verifiedScope: trustedTestScope,
  decision: trustedTestDecision,
  routeTemplate: "GET /tenants/:tenantId/documents/:documentId",
  enforcement: "BLOCKED",
});

const serialized = JSON.stringify(safe);
for (const value of Object.values(synthetic)) {
  expect(serialized).not.toContain(value);
}
expect(serialized).not.toContain("Authorization");
expect(serialized).not.toContain("Cookie");
expect(serialized).not.toContain("refreshToken");
expect(safe.action).toBe("document:read");
```

Ví dụ kiểm tra **builder allowlist**, không chứng minh middleware/proxy đã an toàn. Cần thêm test đi qua **logger serializer, HTTP instrumentation, collector, broker và search index**. Test phải dùng các giá trị **tổng hợp giả**; không đưa credential thật vào test fixture hoặc CI output.

### 12.2. Integration test qua toàn pipeline

```ts
// Pseudocode test chạy trong môi trường tích hợp cô lập.
const sentinel = "TEST_ONLY_SECRET_SENTINEL_Z9";

await apiTestClient.post("/auth/login", {
  username: "test@example.test",
  password: sentinel,
});
await apiTestClient.get("/tenants/T1/documents/D42", {
  headers: {
    Authorization: "Bearer " + sentinel,
    Cookie: "__Host-session=" + sentinel,
  },
});

// Đợi audit ingestion theo finite timeout/durable ack contract.
await testLogPipeline.waitForIngestion({ timeoutMs: 5_000 });

const captured = await testLogPipeline.readAllTestSinks({
  includeAppStdout: true,
  includeCollectorSpool: true,
  includeBroker: true,
  includeSearchIndex: true,
  includeTraceExport: true,
});

for (const sink of captured) {
  expect(sink.serialized).not.toContain(sentinel);
}
```

Các helper test là **minh họa**, không tồn tại sẵn. Một sink có thể không hỗ trợ đọc trong test; khi đó cần hướng kiểm chứng cấu hình hoặc chứng cứ kỹ thuật tương ứng, **không đánh dấu PASS chỉ vì chưa quan sát được**. Đây cũng là lý do không nên dựa vào kiểm tra một hệ thống downstream duy nhất.

### 12.3. Kiểm tra side effect và audit không sai sự thật

Với yêu cầu bị deny, ngoài việc không lộ secret, cần assert:

```ts
const beforeResource = await fixture.readDocument("D42");
const beforeJobs = await fixture.countExportJobs();

const response = await apiAs("usr_viewer").delete(
  "/tenants/T1/documents/D42"
);
expect([403, 404]).toContain(response.status);
expect(await fixture.readDocument("D42")).toEqual(beforeResource);
expect(await fixture.countExportJobs()).toBe(beforeJobs);

const denyAudit = await fixture.findAuditByRequest(response.body.requestRef);
expect(denyAudit.decision).toBe("DENY");
expect(denyAudit.enforcement).toBe("BLOCKED");
expect(JSON.stringify(denyAudit)).not.toContain("TEST_ONLY_SECRET");
```

Một API trả 403 **không đủ** nếu job đã được enqueue hoặc database đã commit trước khi PEP chặn. Log **không được ghi `BLOCKED` khi có side effect thực tế**; nếu mismatch, phải điều tra và sửa luồng enforcement.

### 12.4. Fault injection và regression suite

Giả lập các lỗi:

1. PDP/PIP timeout, response 503 nhưng HTTP client exception chứa request config.
2. Auth provider trả malformed JWT/token response và middleware muốn log object.
3. Collector offline, retries/DLQ nhận cùng audit event.
4. Logger SDK thay serializer/field capture sau upgrade.
5. Data-access layer ném SQL error có bind values.
6. Worker crash giữa retry, log message chưa parse.
7. GraphQL resolver deny nested field trong HTTP 200.
8. SIEM scanner phát hiện marker giả và phát alert/ticket.
9. User Agent/X-Request-Id chứa newline, Unicode/control chars.
10. Session replay/mobile crash SDK capture form input khi login/MFA.

Với mỗi ca, kiểm tra **không secret**, **quyết định authorization đúng**, **không side effect ngoài quyền**, **audit outcome chính xác**, **không log injection** và **không có kênh debug fallback ghi raw payload**.

## 13. Bài tập tình huống: API deny đúng nhưng log làm lộ quyền

### 13.1. Bối cảnh

Hệ thống SaaS đa tenant có:

- **T1:** Lan là editor, có quyền xem tài liệu D42.
- **T2:** Bình là viewer, không thuộc tenant T1.
- API dùng JWT access token và refresh token qua session flow.
- PEP kiểm tra `document:read` theo tenant, RBAC và ACL; request ngoài quyền bị deny.
- Log được gửi từ API container tới collector, broker, SIEM; support agent có quyền xem safe application logs.
- Một developer mới thêm:

```ts
app.use((req, res, next) => {
  logger.info({ headers: req.headers, url: req.originalUrl });
  next();
});

app.use((err, req, res, next) => {
  logger.error({ err, request: req });
  return res.status(500).json({ code: "INTERNAL_ERROR" });
});
```

Tình huống diễn ra:

```text
09:00:00 Lan GET T1/D42 với access token hợp lệ.
09:00:01 Request của Lan được log toàn bộ Authorization header.

09:01:00 Bình GET T1/D42 với token riêng, PDP DENY và trả 404.
09:01:01 Error handler log raw request của Bình.

09:02:00 Support user xem log dashboard để điều tra 404 của Bình.
09:02:30 Support user vô tình thấy token của Lan tại 09:00:01.

09:03:00 Một API refresh token flow bị lỗi; HTTP client exception
         chứa response/config, trong đó có refresh token.

09:04:00 Đội vận hành thêm SIEM regex để ẩn "Authorization".
         Nhưng container log, collector buffer và exception config
         vẫn đã chứa token trước khi SIEM redaction chạy.
```

### 13.2. Câu hỏi

1. PEP trả `404` cho Bình có chứng minh hệ thống an toàn không? Vì sao?
2. Token của Lan bị lộ trong log có thể ảnh hưởng đến RBAC/ABAC và tenant isolation thế nào?
3. Vì sao đặt regex ẩn `Authorization` tại SIEM lúc 09:04 chưa giải quyết toàn bộ sự cố?
4. Có nên log `JWT header.payload` không chứa signature để phục vụ debug?
5. Khi token invalid, có được ghi `sub` chưa verified vào `verifiedSubjectRef` không?
6. Dữ liệu nào đủ dùng để audit quyết định `document:read DENY` của Bình?
7. Tại sao `req.originalUrl` nguy hiểm dù không chứa body?
8. Nếu request của Bình bị deny nhưng trước đó controller đã enqueue export job, audit nên ghi `BLOCKED_BEFORE_EFFECT` không?
9. Khi token Lan đã có thể bị lộ, những biện pháp nào cần thực hiện ngoài xóa log?
10. Nếu auditor T2 có quyền xem security summary, có được xem token/correlation details của Lan/T1 không?

### 13.3. Đáp án

| Câu | Đáp án và giải thích |
| --- | --- |
| 1 | **Không.** API deny đúng ở một request nhưng token của Lan bị log có thể cho người đọc log gọi API như Lan nếu token còn hiệu lực; đây là credential exposure path |
| 2 | Người nắm bearer token hợp lệ có thể sử dụng quyền của Lan trong scope/time của token, vượt ý định cấp `logs:read` cho support; RLS/ACL vẫn có thể kiểm tra Lan nhưng không biết bearer token đã bị đánh cắp |
| 3 | Regex downstream chỉ xử lý một bản sao sau khi ứng dụng, container, agent/buffer và broker có thể đã giữ secret; chưa tính nested config, query/path, signed URL hay key khác |
| 4 | **Không mặc định.** Header/payload JWT chưa được verify có thể bị giả và chứa PII/claims nhạy cảm; nếu cần identity, dùng verified principal ref từ authn layer |
| 5 | **Không.** `sub` từ JWT signature invalid chỉ là dữ liệu attacker tự khai; phải ghi verified subject null, reason `AUTH_TOKEN_INVALID` |
| 6 | Safe request ID, route template, verified actor/client ref, verified tenant/resource ref khi được phép, action, policy ID/version, decision `DENY`, reason `OBJECT_PERMISSION_MISSING`, enforcement/status; không cần bearer token |
| 7 | `req.originalUrl` chứa raw path/query; reset/magic/invitation/signed URLs có thể chứa bearer capability trong cả path và query |
| 8 | **Không.** Đã enqueue job là side effect; cần ghi đúng outcome/mismatch và sửa PEP/transaction guard, không che sự cố bằng status 403/404 |
| 9 | Ngăn header capture, đánh giá/revoke/rotate token phù hợp, rà các bản sao/log readers, kiểm tra truy cập bất thường, giới hạn quyền SIEM và bổ sung regression tests |
| 10 | **Không.** Audit/log store phải có tenant/field-level authorization; quyền xem security summary không cấp quyền xem token hay dữ liệu tenant khác |

### 13.4. Viết lại middleware theo allowlist

Một thiết kế đơn giản hơn:

```ts
// Pseudocode, giả định router đã resolve được route template.
app.use((req, res, next) => {
  const started = monotonicClock.now();
  res.on("finish", () => {
    accessLogger.info({
      event: "http.request.completed",
      requestRef: req.trustedRequestRef,
      method: req.method,
      routeTemplate: safeRouteTemplateFromRouter(req),
      responseStatus: res.statusCode,
      durationMs: monotonicClock.sinceMs(started),
    });
  });
  next();
});

app.use((err, req, res, next) => {
  diagnosticLogger.error({
    event: "http.request.failed",
    requestRef: req.trustedRequestRef,
    routeTemplate: safeRouteTemplateFromRouter(req),
    errorClass: mapErrorToSafeClass(err),
  });
  return res.status(500).json({
    code: "INTERNAL_ERROR",
    requestRef: req.trustedRequestRef,
  });
});
```

Các helper `monotonicClock`, `safeRouteTemplateFromRouter`, `mapErrorToSafeClass` là pseudocode. Error handler cần tích hợp với framework và không vô tình gửi response thứ hai khi headers đã sent; với Express thực tế phải theo hợp đồng error middleware của phiên bản sử dụng. Quan trọng là **không đưa `req.headers`, `req.body`, `req.originalUrl` hoặc `err` raw vào logger**.

Hãy tự tạo test cho route login/refresh/OAuth callback để chứng minh middleware này không ghi credential, và test 401/403/404/500 đều không “debug thêm” raw payload.

### 13.5. Bài tập mở rộng: quyền cấp quản trị

Đổi action thành `role:assign`:

```text
Lan có quyền đề nghị cấp role editor cho An trong tenant T1.
Bình (reviewer) phải duyệt việc cấp role.
Endpoint sử dụng cookie session và CSRF token.
Một denied request cố đổi requestedRole=platform_admin.
```

Hãy quyết định trường nào cần audit:

- Verified requester/ref, reviewer/ref (nếu có), tenant, target subject ref, action, desired role class, policy version, SoD, reason và outcome.
- Không ghi raw session cookie, CSRF token, full invitation/password-reset link hay MFA code.
- Nếu desired role không được phép, audit `ROLE_CEILING_EXCEEDED` mà không tiết lộ token hoặc toàn bộ role graph của tenant.
- Nếu job bị deny ở worker, audit **worker identity** và trusted job ref riêng; không giả Bình đã chạy worker bằng session của mình.

Trong hệ thống sản phẩm cụ thể, **desired role** cũng có thể là security metadata nhạy cảm; chỉ ghi enum/role class phù hợp với quyền đọc audit, không đưa vào public error nếu làm lộ quyền.

## 14. Checklist triển khai Không log secret

### 14.1. Tại nguồn tạo log

1. **Inventory:** liệt kê các entry point và logger: HTTP, ORM, OAuth, session, queue, GraphQL, WebSocket, mobile, proxy, APM, SIEM.
2. **Schema allowlist:** tạo audit/access events mới từ các field được duyệt, không truyền raw request/response/error.
3. **Token suppression:** bỏ bearer/access/refresh token, cookies, password, OTP, recovery code, private key, client secret, webhook signing material.
4. **URL safety:** log route template, không raw URL/query/path segment có capability.
5. **Identity đúng nguồn:** verified subject từ authentication/IAM, không lấy `sub` từ token invalid.
6. **Decision metadata:** giữ action, resource/tenant ref, policy ID/version, reason code và enforcement outcome chính xác.
7. **Error safety:** không dump HTTP client config, exception causes, SQL literals/bind values hoặc stack trace chứa secret.
8. **Field-level privacy:** object/resource/tenant refs cũng có thể cần pseudonymize và scope để không lộ PII.

### 14.2. Tại instrumentation và pipeline

9. **HTTP/proxy logging:** disable raw header/body/query capture; kiểm tra `Cookie` và `Set-Cookie` ở mọi hướng.
10. **Tracing:** hạn chế span attributes, event, exception, baggage, SDK session replay; không propagate credential như telemetry.
11. **Metrics:** dùng enum low-cardinality, không dùng token/session/user/resource ID như labels.
12. **Collector redaction:** dùng như defense in depth, không coi là kiểm soát duy nhất.
13. **Schema enforcement:** reject unknown keys và nested payload tại audit sink mà không log raw rejected event.
14. **Least privilege:** writer append-only; reader/exporter có tenant/field/purpose authorization.
15. **Retention:** quy định TTL riêng cho audit, debug, trace, metrics, spool, broker, backup và vendor exports.
16. **Encryption:** TLS và at-rest encryption + key management; vẫn phải suppress credential từ nguồn.
17. **Durability:** audit DENY/COMMIT đi đúng kênh, outbox/retry/idempotency không lưu raw request, không tuyên bố durable trước ack.

### 14.3. Kiểm thử và phản ứng sự cố

18. **Test synthetic secrets:** dùng chuỗi giả, kiểm tra serialized output của nguồn lẫn các sink.
19. **Test lỗi:** 401/403/404/500, PDP/PIP timeout, OAuth token exchange, SQL error, queue retry và GraphQL nested field.
20. **Test nâng cấp:** SDK/logger/collector/proxy version mới không bật lại raw capture.
21. **Code review/lint:** phát hiện `console.log(token)`, `logger.info(req)`, `logger.error(err)` với dữ liệu nhạy cảm.
22. **Detection:** scanner rule/alerts báo class/event reference, không echo secret trong notification.
23. **Incident response:** khi đã lộ, ngăn ghi tiếp, revoke/rotate, kiểm soát bản sao, điều tra misuse, purge theo policy và regression tests.
24. **Side-effect audit:** PDP DENY phải chặn DB/job/external effect; logger không được đánh tráo kết quả enforcement.

### 14.4. Những nhận định sai thường gặp

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “Log là nội bộ, ghi token không sao.” | Log có nhiều reader, vendor và bản sao; token có thể trở thành quyền truy cập |
| “Đã mã hóa log at rest thì ghi secret được.” | Reader/dashboard giải mã vẫn thấy secret, và secret còn ở upstream buffers |
| “Hash JWT vào log thì đã an toàn.” | Fingerprint có thể nhạy cảm, liên kết phiên; chỉ dùng khi có threat model/policy |
| “Ẩn Authorization bằng regex là đủ.” | Cookie, Set-Cookie, URL, OAuth, nested error, mobile/proxy vẫn có thể rò |
| “Chỉ log khi 403/500 thì không nguy hiểm.” | Chính error path thường chứa token/req raw và attacker có thể kích hoạt |
| “Ghi JWT claims để biết user nào gọi.” | Token invalid có thể forge claims; dùng identity đã xác minh |
| “Không log secret tức là không ghi audit.” | Safe audit metadata vẫn giải thích actor/action/resource/policy/decision |
| “Một request được PERMIT thì có thể log response body.” | Quyền dữ liệu của user không chuyển sang người đọc log |
| “Trace baggage có thể mang access token tiện hơn.” | Baggage bị propagate và export; dùng auth protocol riêng |
| “Xóa một dòng SIEM đã xử lý hết sự cố.” | Secret có thể còn trong stdout, collector, broker, export và backup |
| “Audit writer lỗi thì bỏ qua authorization check.” | Logging outage không tạo quyền; fail closed theo contract |
| “Có log decision DENY là chắc chắn không có side effect.” | Phải kiểm tra PEP control flow, transaction và queue/outbox thực tế |

### 14.5. Ghi nhớ

- **Secret là dữ liệu có thể trao quyền hoặc làm suy yếu bảo vệ**, gồm token/cookie/khóa/OTP/recovery code và capability URLs. PII/security metadata cũng cần minimize dù không phải secret.
- **Đừng đưa raw request, response, exception, SQL params, queue payload hoặc trace baggage vào logger.** Chỉ log một schema sự kiện đã được review.
- **Allowlist ở nguồn** là bảo vệ chính; redaction ở serializer/collector, scanner, encryption và access control là những lớp hỗ trợ.
- **Audit authorization vẫn có thể đầy đủ** bằng verified actor/action/resource/tenant/policy/decision/reason/enforcement và request ID mà không có bearer token.
- **Tất cả bản sao log phải có quyền và retention phù hợp**: frontend crash, gateway, APM, broker, SIEM, dashboard, export, backup.
- **Nếu secret đã bị log, hãy xử lý như sự cố**: ngăn nguồn, thu hồi/rotate, đánh giá misuse và kiểm soát các bản sao, không chỉ xóa ở một dashboard.
- **Không biến lỗi logger thành PERMIT**, và không nhầm một event DENY với bằng chứng chắc chắn side effect đã bị chặn.

**Kết luận:** Một hệ thống phân quyền tốt vừa phải **ngăn yêu cầu trái quyền**, vừa phải **ghi được bằng chứng đúng** để kiểm tra và điều tra. Cách bảo vệ tốt nhất không phải “giấu token thật kỹ trong log” mà là **không đặt token vào log ngay từ đầu**, chỉ giữ những thông tin đã xác minh, tối thiểu và cần thiết cho audit.
