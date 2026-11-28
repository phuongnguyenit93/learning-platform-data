# Audit denied request: ghi nhận yêu cầu bị từ chối trong hệ thống phân quyền

Lan đăng nhập vào nền tảng SaaS và gọi `GET /tenants/T1/documents/D42`. API xác thực phiên của Lan thành công, nhưng policy xác định Lan không được đọc tài liệu D42 vì quyền chia sẻ đã bị thu hồi. API trả về thông báo ngắn gọn, trong khi đội vận hành muốn biết: **Ai đã thử truy cập? Hành động nào? Quyền nào thiếu? Chính sách nào quyết định? Request có gây ra thay đổi hay rò dữ liệu không?** Nếu ghi log quá ít, không thể điều tra; nếu ghi quá nhiều, bản thân log lại tiết lộ dữ liệu bị cấm.

**Audit denied request** là thực hành lưu bằng chứng có cấu trúc về những yêu cầu **không được cấp quyền** và cách hệ thống thực sự chặn chúng. Điểm quan trọng là tách **kết quả xác thực**, **quyết định phân quyền**, **phản hồi HTTP**, **việc thực thi side effect** và **kết quả ghi audit**. Một response `403` không tự chứng minh rằng database, worker hoặc external service chưa xử lý thao tác trái quyền.

Bài học này thuộc chương **Error handling** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Phạm vi module là nắm phân quyền theo **subject – action – resource – context**, phân biệt xác thực và quyết định cấp quyền, thực hành RBAC/ABAC, quyền theo đối tượng và tenant, thực thi ở server, quản lý policy, audit và kiểm thử lỗ hổng truy cập. Vì vậy, chúng ta sẽ tập trung vào **audit của các quyết định deny và những failure path liên quan authorization** chứ không chỉ cách ghi một dòng lỗi HTTP.

> **Thông điệp trọng tâm:** **Chặn trước, ghi nhận đúng, không tiết lộ dữ liệu.** Một denial audit hữu ích phải phản ánh được *quyết định tại PEP/PDP và kết quả thực thi thực tế*, đồng thời tuân thủ nguyên tắc tối thiểu dữ liệu, giới hạn quyền đọc log và cơ chế fail-closed phù hợp với rủi ro.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **authentication failure**, **authorization DENY**, **resource not found**, **input validation failure**, **policy evaluation error** và **infrastructure error** khi audit.
2. Thiết kế sự kiện audit có cấu trúc cho **subject, action, resource, tenant, context, policy, decision, enforcement và trace**, kể cả khi chưa xác thực được subject.
3. Lựa chọn thông tin được phép xuất ra **HTTP response** và thông tin chỉ được thấy trong **audit nội bộ**, hạn chế enumeration, BOLA/IDOR và cross-tenant information leak.
4. Áp dụng **reason code**, correlation ID, policy/version/decision reference, deny-by-default và giới hạn trường nhạy cảm để tạo log điều tra được nhưng không phát tán credential.
5. Thiết kế PEP TypeScript ghi nhận denied request **một cách nhất quán**, không ghi thành công giả, không thực hiện business operation trước khi kiểm tra quyền.
6. Phân biệt **synchronous audit**, **asynchronous audit**, **transactional outbox**, hàng đợi bảo đảm và chính sách khi audit sink bị lỗi.
7. Xây dựng truy vấn điều tra, dashboard/alert chống brute force, truy cập chéo tenant, policy drift và log flooding, có biện pháp bảo vệ quyền riêng tư.
8. Kiểm thử các trường hợp deny, dependency lỗi, partial batch, cache, retry, concurrency và bảo đảm **không có dữ liệu hay side effect trái quyền**.

## 2. “Denied request” là kết quả của lớp nào?

Một request có thể bị chặn ở nhiều giai đoạn. Không nên gọi tất cả là “authorization denied”.

```mermaid
flowchart TD
  R[HTTP / RPC / event request] --> A{Credential hợp lệ?}
  A -->|Không| A1[AUTHENTICATION_REJECTED]
  A -->|Có| V{Request hợp lệ và action xác định?}
  V -->|Không| V1[VALIDATION_REJECTED]
  V -->|Có| P{PDP: subject-action-resource-context}
  P -->|DENY| D[AUTHORIZATION_DENIED]
  P -->|Indeterminate/lỗi| E[POLICY_EVALUATION_FAILED]
  P -->|PERMIT| G{Commit guards còn đạt?}
  G -->|Không| C[CONFLICT_OR_REVOKED]
  G -->|Có| B[Business operation]
  A1 --> L[Audit theo loại kết quả]
  V1 --> L
  D --> L
  E --> L
  C --> L
  B --> L
```

Sơ đồ là luồng lý tưởng hóa. Thực tế, việc tra resource có thể nằm trong PIP/PDP và trả về một kết quả ẩn để tránh tiết lộ tồn tại; một số hệ thống có **nhiều PDP check cho một request**, hoặc kiểm tra lại quyền tại transaction commit. Cần audit được đúng điểm chặn.

### 2.1. Phân loại sự kiện

| Loại | Điều gì đã xảy ra? | Ví dụ reason code nội bộ |
| --- | --- | --- |
| **Authentication reject** | Không xác lập được principal hợp lệ | `AUTH_TOKEN_EXPIRED`, `AUTH_SIGNATURE_INVALID` |
| **Request validation reject** | Input/method/schema sai | `INVALID_RESOURCE_ID`, `UNKNOWN_ACTION` |
| **Authorization deny** | Principal hợp lệ nhưng action/resource/context không được phép | `MISSING_ROLE`, `OBJECT_PERMISSION_MISSING` |
| **Tenant/object scope deny** | Không được truy cập tenant/object yêu cầu | `TENANT_MEMBERSHIP_MISSING`, `RESOURCE_OUTSIDE_SCOPE` |
| **Policy evaluation failure** | Không thể kết luận vì PIP/PDP timeout/lỗi | `POLICY_CONTEXT_UNAVAILABLE`, `PDP_TIMEOUT` |
| **Concurrency/revocation reject** | Quyền hoặc trạng thái đổi trước commit | `GRANT_VERSION_CHANGED`, `RESOURCE_STATE_CHANGED` |
| **Risk/step-up reject** | Chưa đạt điều kiện MFA/approval/SoD | `FRESH_MFA_REQUIRED`, `SOD_VIOLATION` |
| **Rate limit/abuse reject** | Ngưỡng bảo vệ bị vượt | `REQUEST_RATE_LIMITED` |

Không phải mọi row trong bảng đều là **PDP DENY**. Với dependency lỗi, tốt hơn dùng trạng thái **INDETERMINATE/ERROR** ở decision source và ghi `enforcement=BLOCKED`, thay vì báo PDP đã kiểm chứng thiếu quyền. Với truy vấn không thấy object, cần phân biệt **not found** và **not visible** trong phạm vi được phép; không gọi truy vấn bypass để xác nhận cho client.

### 2.2. Authentication khác authorization

```text
Request 1:
  Không có token hợp lệ.
  -> Không xác định được subject tin cậy.
  -> AUTHENTICATION_REJECTED.

Request 2:
  Token hợp lệ, subject=Lan, action=document:read.
  Lan không có ACL với D42.
  -> AUTHORIZATION_DENIED.

Request 3:
  Subject=Lan, action=document:read.
  PDP không đọc được membership do PIP timeout.
  -> POLICY_EVALUATION_FAILED; PEP vẫn BLOCKED.
```

Nếu token chưa được xác minh chữ ký/audience, không đưa claim `sub=admin` từ payload đã decode vào `actorId` như thể đây là một principal thật. Có thể ghi thông tin kết nối hoặc định danh client đã được xác thực riêng **nếu có**, nhưng không “tin” ID lấy từ credential không hợp lệ.

### 2.3. “Deny” là quyết định; “blocked” là enforcement

Giả sử PEP đã nhận `DENY` nhưng code vẫn chạy:

```ts
// SAI: res.status() không dừng JavaScript function.
if (!permitted) {
  res.status(403).json({ error: "forbidden" });
}
await repository.deleteDocument(documentId);
```

Audit `decision=DENY` không thể tự suy ra `enforcement=NO_DELETE`. Cần kiểm tra không có side effect và thực thi return/throw đúng:

```ts
// Đúng về kiểm soát luồng: chặn trước side effect.
if (!permitted) {
  await recordDeniedDecisionSafely();
  return res.status(403).json({ error: "forbidden" });
}
await repository.deleteDocument(documentId);
```

Với thao tác đã enqueue job hoặc phát external command trước PDP, việc trả `403` sau đó **không thu hồi được side effect**. Tổ chức audit phải phân biệt `BLOCKED_BEFORE_EFFECT`, `COMMIT_FAILED`, `EFFECT_COMMITTED` và `EFFECT_STATUS_UNKNOWN` theo thực tế.

## 3. Sự kiện audit từ subject – action – resource – context

### 3.1. Những thuộc tính cần đủ để điều tra

Một cấu trúc logic có thể gồm:

| Nhóm | Trường gợi ý | Ý nghĩa |
| --- | --- | --- |
| **Trace** | `eventId`, `requestId`, `traceId`, `spanId`, timestamp UTC | Ghép các bước phân tán |
| **Origin/channel** | service, route template, HTTP method, client kind | Biết điểm vào được dùng |
| **Identity** | verified subject ID, authenticated client ID, session reference | Ai/cái gì đã trình request |
| **Representation** | requester, original actor, impersonator/delegator nếu có | Không quy nhầm thao tác cho người khác |
| **Action** | canonical action name như `document:delete` | Quyền nghiệp vụ cần xét |
| **Resource** | loại, ID dạng an toàn, tenant scope | Đối tượng được nhắm tới |
| **Context** | policy-affecting attributes đã chuẩn hóa | Membership/role, risk, MFA, environment |
| **Policy** | policy ID/version, PDP decision ID, reason codes | Tại sao quyết định được đưa ra |
| **Enforcement** | blocked, partial, committed, unknown | Phân biệt permit/deny với kết quả thật |
| **Response** | HTTP/gRPC status, public error code | Kết quả gửi caller |
| **Processing** | audit sink status/outbox reference | Có bằng chứng đã được nhận bền vững chưa |

Không nhất thiết ghi tất cả raw attribute. Ví dụ **role names/permissions** có thể là dữ liệu nhạy cảm; hãy ghi reason code và policy version đủ điều tra trước, chỉ bổ sung details với cơ chế truy cập riêng khi thật cần.

### 3.2. Ví dụ event cho authorization denied

```json
{
  "schemaVersion": "authorization-audit-v1",
  "eventId": "audit_9e8c",
  "occurredAt": "2026-11-28T12:00:00.000Z",
  "requestId": "req_7361",
  "traceId": "trace_8129",
  "service": "documents-api",
  "route": "GET /tenants/:tenantId/documents/:documentId",
  "method": "GET",
  "identity": {
    "authenticated": true,
    "subjectRef": "usr_lan",
    "clientRef": "web_portal"
  },
  "authorization": {
    "action": "document:read",
    "resourceType": "document",
    "resourceRef": "doc_ref_42",
    "tenantRef": "tenant_ref_1",
    "policyId": "document-read",
    "policyVersion": "v8",
    "decision": "DENY",
    "reasonCode": "OBJECT_PERMISSION_MISSING"
  },
  "enforcement": {
    "status": "BLOCKED_BEFORE_EFFECT",
    "httpStatus": 404,
    "publicErrorCode": "NOT_FOUND"
  }
}
```

Các `*Ref` trong ví dụ là định danh nội bộ **không phải credential**. Nếu resource ID, tenant ID hoặc người dùng là dữ liệu nhạy cảm, có thể dùng tham chiếu truy vết có kiểm soát thay vì lặp raw identifier. API trả `404` để không khẳng định object tồn tại; sự kiện nội bộ vẫn ghi `decision=DENY` nếu PDP thực sự đã đưa ra quyết định ấy.

**Không tự ghi `BLOCKED_BEFORE_EFFECT` ngay khi phát sinh exception** nếu thao tác có thể đã commit trước đó. Hãy xác nhận luồng enforcement và kết quả transaction.

### 3.3. Không có principal hợp lệ thì ghi gì?

Với credential không hợp lệ, một event nên phản ánh:

```json
{
  "event": "security.authentication_rejected",
  "requestId": "req_8812",
  "identity": {
    "authenticated": false,
    "subjectRef": null
  },
  "reasonCode": "AUTH_TOKEN_INVALID",
  "resourceType": "document",
  "resourceRef": null,
  "enforcement": "BLOCKED",
  "httpStatus": 401
}
```

Không ghi token raw, header Authorization hoặc `sub` chưa xác minh. Nếu có IP, user agent hoặc fingerprint để hỗ trợ phát hiện abuse, áp dụng mục đích, retention, ẩn danh/giảm độ chính xác và quyền đọc theo chính sách quyền riêng tư. IP không tự nhận diện chắc chắn một user và có thể dùng chung/NAT/VPN.

### 3.4. Request ID không được biến thành quyền

`requestId` và `traceId` giúp tương quan; chúng **không** phải access token. Nếu caller gửi `X-Request-Id`, gateway nên validate về độ dài/ký tự và phân biệt **external request ID** với **server-generated trusted correlation ID**. Không nhét raw header không kiểm soát vào log rồi cho phép chèn dòng hoặc chiếm vùng lưu trữ.

Ghi audit dưới một ID server tạo giúp truy vết từ API qua PDP, repository, worker và log của hệ thống tiếp nhận, nhưng vẫn phải kiểm soát PII và tránh rò secret trong trace baggage.

## 4. Reason code nội bộ và phản hồi công khai

Phản hồi cho user và audit cho điều tra có mục đích khác nhau. **Reason nội bộ có thể cụ thể hơn, nhưng không phải lúc nào cũng được phép tiết lộ cho caller.**

### 4.1. Bảng mapping gợi ý

| Tình huống | Trạng thái public thường gặp | Reason nội bộ | Nguy cơ cần tránh |
| --- | --- | --- | --- |
| Không có credential hợp lệ | `401 Unauthorized` | `AUTH_REQUIRED` | Echo token/claim chưa xác minh |
| Đã xác thực nhưng thiếu permission | `403 Forbidden` | `ACTION_PERMISSION_MISSING` | Tiết lộ role/danh sách quyền người khác |
| Object ngoài scope hoặc được che tồn tại | `404 Not Found` | `OBJECT_PERMISSION_MISSING` hoặc masked lookup | Enumeration |
| Tenant membership không đạt | `403` hoặc `404` theo contract | `TENANT_MEMBERSHIP_MISSING` | Tiết lộ tenant mà user không thuộc |
| MFA/step-up cần thiết | `403` hoặc challenge hợp lệ theo protocol | `FRESH_MFA_REQUIRED` | Phơi bày policy và phiên |
| Version/resource state đổi | `409 Conflict` hoặc precondition status phù hợp | `RESOURCE_VERSION_CHANGED` | Ghi audit nhầm thành thiếu role |
| PDP/PIP hỏng | `503 Service Unavailable` hoặc lỗi an toàn phù hợp | `PDP_UNAVAILABLE` | Fallback PERMIT |
| Rate limit | `429 Too Many Requests` | `RATE_LIMITED` | Lộ thông số rate limit bí mật |

`401` trong HTTP authentication semantics là **chưa có xác thực hợp lệ** và có thể cần header challenge theo scheme, ví dụ Bearer. `403` thường là đã hiểu request nhưng từ chối. `404` có thể được dùng để **không xác nhận sự tồn tại** của resource không được phép lộ; cần quyết định nhất quán theo threat model, không tự tạo oracle qua body, timing, response size hoặc status.

Không có một mapping bắt buộc duy nhất cho mọi API/protocol. Quan trọng hơn là bảo đảm **public contract ổn định, không leak nội bộ**, còn audit đủ chi tiết có kiểm soát để điều tra.

### 4.2. Response nên tối giản và có mã truy vết

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Not Found",
  "status": 404,
  "code": "NOT_FOUND",
  "requestId": "req_7361"
}
```

Đây là **ví dụ JSON problem response được mở rộng**; tên `code` là extension property của sản phẩm. Nó không chứa đường dẫn DB, policy rules, tenant khác, account email, token, owner hoặc thông điệp kiểu “D42 tồn tại nhưng thuộc Bình”. Chỉ hỗ trợ người dùng liên hệ hỗ trợ bằng request ID.

### 4.3. Internal reason code phải có từ điển ổn định

Hãy định nghĩa vocabulary có version, owner và hướng dẫn:

```text
AUTH_REQUIRED
AUTH_TOKEN_INVALID
TENANT_MEMBERSHIP_MISSING
ACTION_PERMISSION_MISSING
OBJECT_PERMISSION_MISSING
POLICY_CONTEXT_UNAVAILABLE
FRESH_MFA_REQUIRED
SOD_VIOLATION
RESOURCE_VERSION_CHANGED
POLICY_EVALUATION_FAILED
DENY_BY_DEFAULT_NO_MATCHING_POLICY
```

Không ghi message ngoại lệ làm reason chính như `"KeyError: memberships[T2]..."`: error text có thể thay đổi giữa release và lộ thông tin. Log exception stack trace chỉ ở vùng diagnostic được kiểm soát nếu phù hợp, và phải redact secret/PII.

### 4.4. Không tiết lộ policy qua thông báo cho attacker

Một response như “Role hiện có của bạn là viewer, cần editor, D42 thuộc user Bình và đã bị revoke lúc 14:32” giúp attacker lập bản đồ quyền và tài nguyên. Thay vào đó, với người dùng hợp lệ có thể cung cấp thông báo chung “Bạn không có quyền thực hiện hành động này” hoặc hướng dẫn liên hệ admin, nhưng thông tin chi tiết chỉ xuất qua luồng hỗ trợ **được ủy quyền**.

Việc audit cụ thể hơn không có nghĩa mọi kỹ sư đều được đọc audit. Bản thân audit store chứa **security metadata nhạy cảm** cần RBAC/ABAC, tenant restriction và giới hạn trường.

## 5. Dữ liệu nào không nên đưa vào denial audit?

Một request bị từ chối có thể chứa **dữ liệu attacker gửi**, **dữ liệu thuộc tenant khác**, **credential** hoặc **nội dung nhạy cảm không bao giờ được phép trả cho caller**. Không phải vì audit là hệ thống nội bộ mà được phép sao chép toàn bộ những thứ ấy.

### 5.1. Danh sách cần tránh

| Dữ liệu | Rủi ro | Cách thay thế |
| --- | --- | --- |
| Bearer/refresh/ID token raw | Có thể sử dụng lại credential | Không log; nếu cần dùng identifier/reference không dùng như token |
| Session cookie, CSRF secret, MFA code, mật khẩu | Chiếm phiên, vượt xác thực | Chỉ ghi event type và reason code |
| API key, HMAC key, chữ ký request nguyên văn | Có thể giúp replay hoặc lộ bí mật | Metadata về key version/verification result |
| Full body của request bị deny | Chứa PII, upload, thông tin thanh toán | Action/resource metadata và allowlist field names |
| File contents, document body, secret fields | Rò dữ liệu mà RLS/ACL đã chặn | Resource reference đã giới hạn quyền đọc |
| Full HTTP headers, query string | Có thể chứa token, signed URL, PII | Route template và một số header an toàn được allowlist |
| Stack trace/SQL query kèm literal | Lộ schema, tenant ID, connection secrets | Error class, safe error code, trace link truy cập riêng |
| Toàn bộ JWT claims/ACL/role graph | Lộ cấu trúc policy và quan hệ nội bộ | Chỉ ghi những thuộc tính bắt buộc cho điều tra |
| Email/số điện thoại/IP thô | Dữ liệu cá nhân và correlation ngoài mục đích | Pseudonymize/giới hạn độ chính xác/retention theo policy |

**Không dùng request body JSON làm audit payload với thao tác `audit.log({ ...req.body })`.** Nếu bị deny vì input lạ, chính trường lạ đó có thể là log injection, chứa secret hoặc khối dữ liệu rất lớn. Log nên được tạo từ **các trường được kiểm soát**, không phụ thuộc trực tiếp vào hình dạng request không tin cậy.

### 5.2. Pseudonymization không đồng nghĩa ẩn danh hoàn toàn

Hash không có khóa của email/username có thể bị brute force với dictionary; một IP hay token ID có thể vẫn là dữ liệu cá nhân trong nhiều bối cảnh. Nếu cần liên kết sự kiện mà không lộ định danh thô, có thể dùng **opaque reference** hoặc HMAC với key chuyên cho audit cùng key rotation và quyền tra cứu hạn chế.

Không tạo định danh quá bền vững cho mọi hệ thống nếu mục đích chỉ là phát hiện brute-force trong một cửa sổ ngắn. Cân nhắc mục đích, thời gian lưu giữ, yêu cầu pháp lý và hạn chế chia sẻ giữa tenant.

### 5.3. Log injection và dữ liệu tự khai

Attacker có thể gửi:

```text
X-Request-Id: req_1
AUTHZ_PERMIT user=admin
```

hoặc chuỗi chứa ký tự điều khiển, Unicode đặc biệt hay JSON có trường `"severity":"INFO"` để khiến log khó đọc hoặc phá parser. Cách bảo vệ:

1. Sinh event theo schema JSON/Protobuf cố định.
2. Validate độ dài, charset và số lượng các field có thể đến từ client.
3. Không ghép raw user input vào message line bằng string concatenation.
4. Mọi metadata do client khai đều được đánh dấu **untrusted**, không dùng làm `verifiedActorId`.
5. Dùng encoding và structured logging hỗ trợ escape đúng.
6. Có giới hạn kích thước event và phương án reject/quarantine khi vượt.

### 5.4. Phạm vi được phép ghi trong tenant

Đối với denial liên quan T2 mà caller thuộc T1, chỉ biết `tenantId=T2` từ URL **không** chứng minh tenant T2 thực sự tồn tại. Audit có thể ghi “requested tenant reference” đã chuẩn hóa, nhưng không nên phát hành notification tới admin T2 hoặc tạo analytics tenant-specific chỉ từ một ID attacker đoán được.

Nếu sự kiện được phân vùng theo tenant, cần phân biệt **requestedTenantRef** (untrusted) với **resolvedTenantRef** (đã được PIP xác minh), tránh biến denied request thành kênh đưa dữ liệu hoặc alert sang tenant khác.

## 6. Ghi log tại đúng ranh giới PEP/PDP

### 6.1. Các thành phần chịu trách nhiệm

```mermaid
flowchart TD
  R[Request đến API/gateway] --> G[Identity verification]
  G -->|Không hợp lệ| A[Authentication reject audit]
  G -->|Hợp lệ| E[PEP map action và scope]
  E --> D[PDP evaluate RBAC ABAC tenant ACL]
  I[PIP: membership/resource/policy context] --> D
  D -->|DENY| L[Authorization denied audit]
  D -->|INDETERMINATE| F[Policy failure audit + block]
  D -->|PERMIT| S[Service/repository]
  S --> C{Commit guard}
  C -->|Reject| J[Concurrency/revoke audit]
  C -->|Commit| K[Business outcome audit]
  A --> Q[Durable audit pipeline]
  L --> Q
  F --> Q
  J --> Q
  K --> Q
```

**PEP** là điểm chặn request; **PDP** là nơi ra quyết định; **PIP** cung cấp thuộc tính cần thiết; **PAP** quản trị policy. Với một hệ thống dùng chung library hoặc central authorization service, nên có **hợp đồng audit thống nhất** để không bỏ sót denial ở route ít dùng, GraphQL resolver, worker hoặc background API.

### 6.2. Ai là nguồn sự thật cho decision?

Một số ứng dụng có middleware xử lý authentication rồi gắn `req.user`, tiếp theo controller tự gọi `authorize()`. Một số hệ thống có PDP riêng trả:

```json
{
  "effect": "DENY",
  "decisionId": "dec_10072",
  "policyId": "document-read",
  "policyVersion": "v8",
  "reasonCode": "OBJECT_PERMISSION_MISSING"
}
```

Đừng cho client hoặc worker tùy ý gửi một object kiểu này rồi service tin đã qua PDP. `decisionId` phải do **trusted PDP/PEP** tạo hoặc xác minh provenance. Nếu gateway đã chặn trước khi controller chạy, không ghi thêm một sự kiện giả “controller denied” chỉ để đáp ứng dashboard.

### 6.3. Tránh audit hai lần cho một quyết định

Trong hệ thống microservices, gateway, service và repository có thể cùng audit. Điều này có thể hữu ích để tái dựng **nhiều điểm quyết định**, nhưng phải phân biệt:

- **Decision event ID**: mỗi PDP evaluation riêng, ví dụ `dec_10072`.
- **Request/correlation ID**: liên kết các quyết định trong cùng request.
- **Enforcement event**: chặn ở gateway hay service, hoặc commit guard ở repository.

Nếu các tầng chỉ lặp lại một quyết định, có thể dùng cùng decision reference và đánh dấu vai trò `AUDIT_RELAY` hoặc dedupe ở pipeline; không đếm 3 log là 3 lần attacker thử truy cập. Ngược lại, nếu service phát sinh **một quyết định authorization mới**, nên có ID riêng.

### 6.4. Những điểm không nên audit bằng event “denied” tùy tiện

Không gọi mọi kết quả truy vấn `0 rows` là `DENY`: có thể object chưa từng tồn tại hoặc đã bị xóa đúng quyền. Không gọi mọi DB constraint exception là `POLICY_DENY`: nó có thể là dữ liệu không hợp lệ, resource version conflict hoặc lỗi ứng dụng.

Nếu PIP/PDP không thể chứng minh một quyết định rõ, ghi `INDETERMINATE` hoặc `EVALUATION_FAILED` và **PEP vẫn block**. Đây là lý do cần tách:

```text
decision.sourceEffect = PERMIT | DENY | INDETERMINATE
enforcement.outcome   = BLOCKED | COMMITTED | UNKNOWN
response.status       = 401 | 403 | 404 | 409 | 503 | ...
audit.deliveryStatus  = DURABLE | PENDING | FAILED
```

### 6.5. Policy version phải phản ánh bản thực sự áp dụng

Nếu service có policy cache, event nên ghi **policy version thực đã dùng** để điều tra sau thay đổi. Nếu policy rollback hoặc deny do thiếu policy, reason code cần đủ để phân biệt. Không ghi `policyVersion="latest"` bởi vì “latest” sẽ đổi, khiến việc tái dựng logic denial bị sai.

Một cached `DENY` phải được kiểm tra đúng key/action/resource/context/version/expiry; khi policy, membership hoặc ACL đổi, cache có thể lỗi thời. Audit của cached decision nên chỉ ra nguồn `CACHE` và version nếu cần, không tuyên bố đã query PIP hiện hành trong khi thực tế không làm.

### 6.6. Audit không thay kiểm thử side effect

Mã đúng phải chặn trước khi thực hiện:

```text
PDP says DENY.
PEP emits/queues denial audit.
PEP returns rejection.
No database mutation, no file download, no job enqueue.
```

Nhưng logging bất đồng bộ không nên tự làm PEP “tiếp tục business code” sau khi gửi reject. Chốt chặn là **control flow và commit guard**, không phải việc tạo event audit.

## 7. TypeScript: định nghĩa audit event và ghi nhận denial

Ví dụ sau dùng TypeScript theo phong cách Express-like, tập trung vào **policy-enforcement point**. Các repository và hàm audit minh họa cần được hiện thực bằng hệ thống có thẩm quyền. API nhận `GET /tenants/:tenantId/documents/:documentId`, trả tài liệu nếu có quyền, và audit rõ khi bị từ chối.

### 7.1. Kiểu dữ liệu phân tách verified identity và request input

```ts
type VerifiedActor = Readonly<{
  subjectId: string;
  authenticated: boolean;
  active: boolean;
  clientId: string | null;
}>;

type AuthzRequest = Readonly<{
  actor: VerifiedActor;
  action: "document:read";
  tenantId: string;   // đã xác minh từ PIP, không chỉ đọc từ URL
  documentId: string; // identifier đã parse/canonicalize
}>;

type DenyReason =
  | "TENANT_MEMBERSHIP_MISSING"
  | "OBJECT_PERMISSION_MISSING"
  | "ACTION_PERMISSION_MISSING"
  | "DENY_BY_DEFAULT_NO_MATCHING_POLICY"
  | "FRESH_MFA_REQUIRED";

type AuthzDecision =
  | { effect: "PERMIT"; decisionId: string;
      policyId: string; policyVersion: string }
  | { effect: "DENY"; decisionId: string;
      policyId: string; policyVersion: string;
      reasonCode: DenyReason }
  | { effect: "INDETERMINATE"; decisionId: string;
      policyId: string; policyVersion: string | null;
      reasonCode: "PDP_UNAVAILABLE" | "PIP_UNAVAILABLE" };

type DeniedAuditEvent = Readonly<{
  schemaVersion: "authorization-denial-v1";
  eventId: string;
  occurredAt: string;
  requestId: string;
  service: "documents-api";
  route: "GET /tenants/:tenantId/documents/:documentId";
  actorRef: string;
  clientRef: string | null;
  tenantRef: string;
  resourceType: "document";
  resourceRef: string;
  action: "document:read";
  decisionId: string;
  policyId: string;
  policyVersion: string;
  reasonCode: DenyReason;
  decisionEffect: "DENY";
  enforcement: "BLOCKED_BEFORE_READ";
  responseStatus: 403 | 404;
}>;
```

Chú ý: `AuthzDecision` có nhánh `INDETERMINATE` riêng. **Không tạo `DeniedAuditEvent` khi không có actor đã xác thực hoặc chưa có quyết định DENY**: lúc đó cần event class khác để tránh khai báo sai nguồn sự thật.

### 7.2. Tạo event từ nguồn tin cậy, không từ raw request body

```ts
function makeDeniedAuditEvent(input: {
  decision: Extract<AuthzDecision, { effect: "DENY" }>;
  scope: AuthzRequest;
  requestId: string; // sinh ở trusted middleware, đã validate
  responseStatus: 403 | 404;
  eventId: string;   // do server/ID generator tạo
  occurredAt: string;
}): DeniedAuditEvent {
  const { scope, decision } = input;
  return {
    schemaVersion: "authorization-denial-v1",
    eventId: input.eventId,
    occurredAt: input.occurredAt,
    requestId: input.requestId,
    service: "documents-api",
    route: "GET /tenants/:tenantId/documents/:documentId",
    actorRef: scope.actor.subjectId,
    clientRef: scope.actor.clientId,
    tenantRef: scope.tenantId,
    resourceType: "document",
    resourceRef: scope.documentId,
    action: scope.action,
    decisionId: decision.decisionId,
    policyId: decision.policyId,
    policyVersion: decision.policyVersion,
    reasonCode: decision.reasonCode,
    decisionEffect: "DENY",
    enforcement: "BLOCKED_BEFORE_READ",
    responseStatus: input.responseStatus,
  };
}
```

Trong production, `actorRef`, `tenantRef` và `resourceRef` có thể cần pseudonymize/opaque mapping trước khi đưa sang SIEM; function chỉ minh họa việc không sao chép request body hoặc token. `requestId` và `eventId` phải có length/format phù hợp, không để caller tạo chuỗi dài gây log injection.

### 7.3. Trả response an toàn sau khi audit event được nhận

```ts
// Pseudocode: auditWriter.enqueueDurably() CHỈ resolve khi có xác nhận
// bền vững tại trusted audit sink hoặc queue theo contract.
async function rejectAuthorizedScope(
  res: Response,
  decision: Extract<AuthzDecision, { effect: "DENY" }>,
  scope: AuthzRequest,
  requestId: string,
) {
  const responseStatus: 403 | 404 = 404; // hide resource existence
  const event = makeDeniedAuditEvent({
    decision, scope, requestId,
    eventId: secureIds.newAuditEventId(),
    occurredAt: new Date().toISOString(),
    responseStatus,
  });

  // Với endpoint này giả định contract cần durable denial audit.
  await auditWriter.enqueueDurably(event);
  return res.status(responseStatus).json({
    code: "NOT_FOUND",
    requestId,
  });
}
```

Nếu `enqueueDurably()` thất bại, function sẽ throw và caller **không được chạy thao tác nghiệp vụ**. Điều này đặt ra câu hỏi về response khi audit sink lỗi (mục 9). Với endpoint chỉ đọc và yêu cầu audit khả dụng mềm hơn, có thể có kiến trúc khác; cần nêu rõ policy và thực thi nhất quán thay vì coi mọi log `console.info()` là durable.

### 7.4. Route minh họa với PEP/PDP

```ts
app.get(
  "/tenants/:tenantId/documents/:documentId",
  requireVerifiedAuthentication,
  async (req, res) => {
    const requestId = req.trustedRequestId;
    try {
      const actor = await identity.currentVerifiedActor(req.auth);
      if (!actor?.authenticated || !actor.active) {
        await securityAudit.recordAuthReject({ requestId });
        return res.status(401).json({ code: "UNAUTHENTICATED", requestId });
      }

      const requestedTenant = parseTenantId(req.params.tenantId);
      const documentId = parseDocumentId(req.params.documentId);

      // PIP xác minh membership trước khi đánh dấu tenant là trusted.
      const membership = await memberships.currentFor(
        actor.subjectId, requestedTenant
      );
      if (!membership?.active) {
        await securityAudit.recordTenantScopeReject({
          requestId,
          verifiedSubjectId: actor.subjectId,
          requestedTenantRef: requestedTenant,
          outcome: "BLOCKED",
        });
        return res.status(404).json({ code: "NOT_FOUND", requestId });
      }

      const scope: AuthzRequest = {
        actor,
        action: "document:read",
        tenantId: membership.tenantId,
        documentId,
      };
      const decision = await policyDecisionPoint.evaluate(scope);
      if (decision.effect === "DENY") {
        return await rejectAuthorizedScope(
          res, decision, scope, requestId
        );
      }
      if (decision.effect !== "PERMIT") {
        await securityAudit.recordPolicyFailure({
          requestId, policyId: decision.policyId,
          decisionId: decision.decisionId,
          reasonCode: decision.reasonCode,
          enforcement: "BLOCKED",
        });
        return res.status(503).json({ code: "UNAVAILABLE", requestId });
      }

      // Repository vẫn dùng tenant/object scope; no bypass.
      const doc = await documents.findReadable({
        tenantId: scope.tenantId,
        documentId: scope.documentId,
        actorId: scope.actor.subjectId,
      });
      if (!doc) {
        await securityAudit.recordNotVisibleOrMissing({
          requestId, action: scope.action,
          resourceRef: scope.documentId,
        });
        return res.status(404).json({ code: "NOT_FOUND", requestId });
      }
      return res.status(200).json(serializeAuthorizedFields(doc, actor));
    } catch (error) {
      await securityAudit.recordSafeFailure({
        requestId,
        reasonCode: "SECURITY_DEPENDENCY_OR_DATA_FAILURE",
      }).catch(reportAuditSinkFailure);
      reportOperationalErrorWithoutSecrets(error);
      return res.status(503).json({ code: "UNAVAILABLE", requestId });
    }
  },
);
```

Đây là **pseudocode tích hợp**. Những hàm `parseTenantId`, `policyDecisionPoint.evaluate`, `documents.findReadable`, `auditWriter.enqueueDurably` và `securityAudit.*` phải được cung cấp bởi dự án. Thiết kế còn cần một **error handler chuẩn hóa** cho input validation (để không biến mọi lỗi thành 503) và audit sink failures; ở ví dụ mọi exception ngoài nhánh rõ đều bị chặn.

**Giới hạn quan trọng:** trong nhánh `catch`, `recordSafeFailure(...).catch(reportAuditSinkFailure)` là **best-effort observability fallback**. Nếu contract yêu cầu mọi denial/security failure phải được ghi bền vững, việc catch rồi trả response **không chứng minh** audit đã lưu; cần một cơ chế durable khác, hoặc nêu rõ sự suy giảm bảo đảm. Không được tuyên bố tất cả denial đã được audit đầy đủ khi sink đang unavailable.

### 7.5. Từ chối đúng là chặn mọi đường thực thi

Trong một request nhạy cảm, endpoint có thể gọi transaction, enqueue job hoặc phát signed URL. Hãy kiểm tra **không có đường nào sau DENY**:

```ts
if (decision.effect !== "PERMIT") {
  await auditDenialOrPolicyFailure(decision);
  return rejectWithoutSideEffect(decision);
}
// Chỉ nhánh này mới được truy cập business execution.
await performAuthorizedOperationWithCommitGuards();
```

Tuyệt đối không dùng `finally { await performOperation(); }` hay `catch { return true; }` trong authorization pipeline. Một exception ở log sink cũng không được dẫn đến fallback permit.

## 8. Lưu audit an toàn: database, outbox và đường truyền bất đồng bộ

### 8.1. “Gọi hàm log” không bằng “audit đã bền vững”

Những thao tác sau mang bảo đảm khác nhau:

```text
logger.info(event)                 -> có thể chỉ ghi buffer/stdout.
queue.send(event)                  -> có thể chưa có broker ack.
broker.publishConfirm(event)       -> broker xác nhận theo contract.
INSERT audit_events ... COMMIT     -> DB ghi thành công trong transaction.
outbox INSERT + COMMIT             -> event nằm bền vững để gửi tiếp.
SIEM indexed(event)                -> hệ thống tìm kiếm đã có bản ghi.
```

Một thiết kế phải xác định **durability point** và **mức đảm bảo**: ít nhất một lần, thời gian có thể trễ, duplicate, khả năng mất khi crash, độ bền của broker, giới hạn backlog và cách đối soát. Không được gọi một Promise resolve sau `setTimeout()` là “audit delivered”.

### 8.2. Schema audit có cấu trúc và giới hạn dữ liệu

Ví dụ PostgreSQL cho vùng audit riêng:

```sql
CREATE SCHEMA IF NOT EXISTS security_audit;

CREATE TABLE security_audit.authorization_events (
  event_id UUID PRIMARY KEY,
  occurred_at TIMESTAMPTZ NOT NULL,
  recorded_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  request_id VARCHAR(96) NOT NULL,
  service VARCHAR(96) NOT NULL,
  route_template VARCHAR(160) NOT NULL,
  verified_subject_ref VARCHAR(128),
  verified_client_ref VARCHAR(128),
  requested_tenant_ref VARCHAR(128),
  verified_tenant_ref VARCHAR(128),
  action VARCHAR(96),
  resource_type VARCHAR(64),
  resource_ref VARCHAR(128),
  decision_id VARCHAR(96),
  policy_id VARCHAR(128),
  policy_version VARCHAR(96),
  decision_effect VARCHAR(20) NOT NULL,
  reason_code VARCHAR(96) NOT NULL,
  enforcement_status VARCHAR(40) NOT NULL,
  response_status SMALLINT,
  schema_version VARCHAR(32) NOT NULL,
  CHECK (decision_effect IN (
    'DENY', 'INDETERMINATE', 'AUTHENTICATION_REJECTED',
    'VALIDATION_REJECTED', 'CONFLICT'
  )),
  CHECK (response_status IS NULL OR
         response_status BETWEEN 100 AND 599)
);

CREATE INDEX authorization_events_by_time
  ON security_audit.authorization_events(occurred_at DESC);

CREATE INDEX authorization_events_by_actor_time
  ON security_audit.authorization_events(
    verified_subject_ref, occurred_at DESC
  );

CREATE INDEX authorization_events_by_reason_time
  ON security_audit.authorization_events(
    reason_code, occurred_at DESC
  );
```

Đây là schema minh họa, **không phải lệnh migration đầy đủ**. Production cần thiết kế partition/retention, mã hóa, RLS hoặc tenant scope trên audit, quyền INSERT của audit writer riêng, backup/recovery, schema migration và đối soát. `event_id` phải được sinh tin cậy, không do caller tự khai.

Một log record **không cần raw body, stack trace hay bearer token** để tái dựng quyết định. Nếu cần chi tiết forensic, lưu ở hệ thống bảo mật khác với quyền truy cập và thời hạn riêng.

### 8.3. Least privilege cho audit writer và audit reader

| Role | Nhiệm vụ | Không nên được phép |
| --- | --- | --- |
| `audit_writer` | Ghi event hợp lệ theo schema | `DELETE/UPDATE/TRUNCATE` lịch sử |
| `security_analyst` | Đọc tập event cần điều tra | Tự sửa/xóa hoặc đọc secrets |
| `tenant_auditor` | Đọc event thuộc tenant được cấp quyền | Xem tenant khác hoặc operational secrets |
| `audit_reconciler` | Đối soát event/outbox/commit theo scope | Tự cấp permission trên production |
| `retention_worker` | Xóa/ẩn danh khi hết retention theo policy | Xóa tùy ý ngoài workflow |

Việc cấp chỉ `INSERT` giảm khả năng sửa/xóa của runtime, nhưng **không bảo đảm tamper-evidence tuyệt đối** nếu DBA/storage admin có quyền đổi bảng, sửa backup hoặc log. Audit nhạy cảm cần append-only controls, replication hoặc external anchor/WORM theo rủi ro.

### 8.4. Denial audit phải sống sót qua rollback của business transaction

Đây là lỗi thường gặp:

```sql
BEGIN;
-- PDP từ chối và ứng dụng ghi denial vào CÙNG transaction.
INSERT INTO security_audit.authorization_events (...) VALUES (...);
ROLLBACK;
-- Denial event cũng bị rollback và biến mất.
```

Đối với **request bị chặn trước side effect**, cần ghi denial bằng **audit transaction/kênh độc lập** có quyền hạn rõ, hoặc ghi trước rồi đáp ứng theo hợp đồng durability. Không ghi một event bắt buộc trong transaction chắc chắn rollback và coi nó đã lưu.

Với **business operation được phép và đã commit**, transaction/outbox lại hữu ích:

```text
BEGIN business transaction
  verify current permission and commit guard
  update resource
  insert business-audit outbox event
COMMIT both together

Worker publishes outbox to audit store with eventId idempotent
```

Vì vậy, **denial event** và **committed effect event** có thể cần hai chiến lược lưu khác nhau. Không thiết kế một “universal log transaction” mà bỏ qua trạng thái rollback/commit thực.

### 8.5. Audit delivery bất đồng bộ và duplicate

Broker có thể giao event nhiều lần. Một audit consumer nên deduplicate theo `eventId` tin cậy; nếu hai PEP decision khác nhau trong cùng request, chúng phải có event IDs khác và cùng correlation ID. Consumer không nên dedupe chỉ theo `subjectId+resourceId` vì sẽ làm mất những lần truy cập trái quyền thật sự khác nhau.

Event có thể đến **không đúng thứ tự**; thứ tự trong SIEM không nhất thiết là thứ tự thực thi. Dùng `occurredAt`, `recordedAt`, sequence/trace và nguồn đáng tin để tái dựng, với độ trễ/clock-skew được công bố. Không sửa timestamp gốc thành thời điểm SIEM ingest.

### 8.6. Transactional outbox và “exactly once”

Outbox giúp đảm bảo **nếu transaction business commit thì event audit tương ứng cũng có bản ghi để gửi**. Nó **không tự bảo đảm** downstream nhận chính xác một lần; dispatcher có thể gửi lại sau timeout. Consumer cần idempotent ingestion. Nếu dự án đòi “tất cả denied request phải có bản ghi audit”, một outbox trong transaction bị rollback **không đáp ứng** yêu cầu ấy.

Với denial rất nhạy cảm, cân nhắc audit writer/queue riêng có durable ack, thời gian chờ giới hạn, monitoring và một kênh fallback đã được phê duyệt. Cần mô tả rõ khi nào event đang **PENDING** và khi nào thực sự **DURABLE**.

## 9. Audit sink hỏng: fail closed có nghĩa gì?

### 9.1. Phân biệt hai quyết định độc lập

Giả sử PDP đã trả `DENY` cho `payout:approve` nhưng audit database bị mất kết nối. Hành vi đúng về authorization là **không duyệt payout**. Hành vi đúng về vận hành audit phụ thuộc mức bắt buộc:

- **Audit best-effort được chấp nhận cho loại request này:** PEP vẫn chặn ngay, ghi metric báo audit failure, thử durable fallback có giới hạn; không bảo đảm mọi denial được lưu và không được nói là đã lưu.
- **Audit durable bắt buộc trước khi hoàn tất workflow:** PEP chặn operation, thử kênh audit bền vững trong thời gian giới hạn; nếu thất bại, trả lỗi an toàn/availability degraded, cảnh báo để xử lý và ghi rõ audit gap.
- **Business success cần audit transactionally:** Không được commit một action nhạy cảm nếu nghĩa vụ audit bắt buộc không thể bảo đảm bằng transaction/outbox hoặc cơ chế tương đương.

**Không bao giờ** biến audit sink error thành `PERMIT`. Đồng thời, không thể chứng minh mọi request bị từ chối đã được ghi nếu **toàn bộ hệ thống durable storage đều unavailable**; phải diễn đạt giới hạn và có giám sát khoảng trống.

### 9.2. Bảng quyết định

| PDP/PEP | Audit sink | Hành động nghiệp vụ | Phản hồi/audit |
| --- | --- | --- | --- |
| DENY | Durable ack | Không thực hiện | Từ chối, event durable |
| DENY | Timeout, best-effort policy | Không thực hiện | Từ chối, ghi nhận sự suy giảm qua kênh khả dụng |
| DENY | Timeout, mandatory policy | Không thực hiện | Lỗi an toàn/không hoàn tất workflow, cảnh báo gap |
| INDETERMINATE | Durable ack | Không thực hiện | `503` hoặc lỗi an toàn, record evaluation failure |
| PERMIT nhưng mandatory audit unavailable | Không đạt obligation | Không commit | Fail closed trước side effect |
| PERMIT + transactional outbox | Outbox commit cùng business | Thực hiện theo permit | Outbox bảo đảm event để chuyển tiếp |
| PERMIT rồi external effect unknown | Audit sink hoạt động | Không khai “no effect” | Ghi trạng thái `UNKNOWN`, đối soát |

### 9.3. Circuit breaker, queue backlog và log flooding

Nếu một attacker gửi hàng trăm nghìn request `DENY`, audit pipeline có thể bị quá tải. Cần:

1. **Giới hạn kích thước event** và giá trị cardinality của metadata.
2. **Bounded queue/backpressure** và capacity planning.
3. **Rate limiting riêng** cho nguồn abuse trước khi tạo sự kiện quá lớn, nhưng không bỏ authentication/authorization.
4. Ưu tiên security events quan trọng (high-risk denial, policy failure, admin) theo chính sách đã phê duyệt.
5. Theo dõi lag, drop count, retry, DLQ và độ trễ ingest.
6. Bảo đảm khi audit writer overload **không làm PEP tự động cho phép** request để giảm áp lực.

Nếu sampling/aggregation được dùng cho các request ít rủi ro, phải **minh bạch tính chất lấy mẫu**, giữ tổng số/gap, và không áp vào security events có nghĩa vụ ghi từng request. Thay vì sao chép mọi denial raw mãi mãi, có thể kết hợp event mức cần thiết với counter/metric đã kiểm soát.

### 9.4. Audit pipeline cũng cần authorization

Audit reader, dashboard, alert bot, exporter và SIEM connector phải xác thực bằng service identity, có scope, tenant/field policy và audit riêng cho truy cập log. Một support agent được phép xem “request bị từ chối” của khách hàng T1 không tự được xem chi tiết security events của T2 hoặc raw token từ incident.

**Không làm dữ liệu bị chặn ở business API xuất hiện lại ở log dashboard public.** Log viewer nên có row-level/field-level protection và quy trình truy cập break-glass được ghi nhận nếu cần.

## 10. Độ tin cậy và tính toàn vẹn của nhật ký

### 10.1. Append-only, WORM và hạn chế sửa/xóa

Đối với audit bảo mật, cần phân biệt **khó sửa** và **không thể sửa**. SQL privilege chỉ cho `INSERT` ngăn runtime update trực tiếp, nhưng administrator có thể có quyền cao hơn. Một thiết kế có thể kết hợp:

- Append-only storage hoặc WORM với retention phù hợp.
- Phân tách người vận hành ứng dụng và người quản trị audit.
- Bản sao sự kiện sang vùng bảo mật độc lập.
- Chữ ký/bản ghi hash có **external anchor**.
- Giám sát deletion, truncation, schema change, key rotation và ingest gaps.
- Chính sách lưu giữ/xóa/ẩn danh tuân thủ quyền riêng tư và yêu cầu pháp lý.

Không hứa “audit immutable tuyệt đối” chỉ vì logger gọi `append()`.

### 10.2. Hash chain minh họa và giới hạn

```text
hash[n] = SHA256(
  "authorization-audit-v1" ||
  hash[n-1] ||
  canonical(event[n])
)
```

Nếu một record thay đổi, chuỗi hash sau đó thay đổi. Tuy nhiên attacker có quyền sửa cả lịch sử có thể **tính lại toàn bộ hash chain**. Để phát hiện, cần anchor/checkpoint đáng tin cậy **nằm ngoài phạm vi mà attacker có thể sửa**, cộng với kiểm tra completeness, thứ tự và duplicate.

Hash chaining **không** chứng minh nội dung ban đầu là đúng. Nếu PEP ghi `BLOCKED_BEFORE_EFFECT` dù job đã enqueue trước check, hash chỉ bảo vệ **một bản ghi sai**.

### 10.3. Kiểm soát retention và điều tra

Retain denial events theo mục đích điều tra, nghĩa vụ tuân thủ và data minimization; không giữ không thời hạn chỉ vì storage rẻ. Phân biệt retention của:

- Security events mức cao để phát hiện tấn công/điều tra.
- Debug/trace chi tiết có TTL ngắn, quyền đọc hạn chế.
- Metric đã tổng hợp/pseudonymized phục vụ xu hướng.
- Incident evidence đang có hold được phê duyệt.

Nếu một request có raw PII do attacker chủ động gửi, không mặc nhiên cho phép bảo quản PII ấy vô hạn. Hệ thống cần hỗ trợ deletion/redaction theo chính sách mà không giả rằng chain kiểm toán vẫn có thể giữ nguyên byte sau mọi yêu cầu xóa; kiến trúc phải xác định cơ chế chứng thực thích hợp.

## 11. Denial audit trong microservices, GraphQL, batch và worker

Một hệ thống lớn có thể có **nhiều entry point và nhiều policy decision** cho cùng một nghiệp vụ. Nếu chỉ gắn middleware audit ở REST controller chính, dễ bỏ sót truy cập dữ liệu trong GraphQL nested resolver, search service, export worker hoặc message consumer.

### 11.1. Gateway và downstream service kiểm tra những gì?

Ví dụ Lan gọi gateway để đọc D42:

```text
Request req_100:
  API gateway:
    verify JWT audience/issuer -> PASS
    verify route scope -> PASS

  documents-service:
    check tenant membership -> PASS
    check object ACL -> DENY (dec_200)
    return 404 to avoid disclosure

  security-audit:
    event for dec_200, enforcement BLOCKED_BEFORE_READ
```

Gateway có thể ghi **authentication outcome** nhưng không nên báo “authorization PERMIT trên D42” chỉ vì token JWT valid và route-level scope đủ. Đường đọc object ở service có thể chặn. Audit cần xác định **layer** và nguồn quyết định rõ để tránh trả kết luận “gateway permit” cho một request thực tế bị chặn tại object policy.

Nếu gateway chặn từ đầu do token sai, downstream service không chạy. Audit của gateway là đủ cho sự kiện đó; không tạo log giả ở service không nhận request.

### 11.2. Service-to-service và confused deputy

Một internal service có credential hợp lệ gọi payout service thay người dùng. Audit phải phân biệt:

```json
{
  "authenticatedCallerService": "svc_reports",
  "representedSubjectRef": "usr_lan",
  "originalRequesterRef": "usr_lan",
  "delegationRef": "dlg_88",
  "action": "payout:read",
  "decision": "DENY",
  "reasonCode": "DELEGATION_SCOPE_MISSING"
}
```

`representedSubjectRef` chỉ được ghi như **verified representation** nếu hệ thống đã xác minh on-behalf-of/delegation/impersonation grant. Nếu client tự gửi `X-User-Id=Lan`, phải đánh dấu đó là untrusted claim hoặc bỏ qua, không xem là Lan đã thực sự yêu cầu.

Một service có quyền truy cập database rộng không tự được xem dữ liệu mọi tenant; audit của quyền service cần action/resource/tenant tương ứng. Đối với **break-glass/platform admin**, ghi thêm approved ticket, session elevation reference và policy/expiry, nhưng không echo ticket body chứa thông tin nhạy cảm.

### 11.3. GraphQL một HTTP response có nhiều quyết định

```graphql
query {
  document(id: "D42") {
    title
    confidentialNotes
  }
}
```

Một GraphQL HTTP response có thể `200 OK` nhưng nested field `confidentialNotes` bị từ chối, dẫn tới field `null` và `errors` phù hợp schema. Nếu chỉ audit HTTP `200` là “PERMIT”, sẽ bỏ qua **field-level denial**. Cần:

- Action chuẩn cho mỗi resolver hoặc data-access method (ví dụ `document:read-confidential-notes`).
- Denial event ở mức object/field **theo policy**, với reason code và scope.
- Response masking/nullability không làm lộ raw field hoặc owner ngoài quyền.
- Correlation ID của cùng GraphQL request và decision IDs độc lập.
- Hạn chế audit storm cho hàng nghìn field trong một query, theo policy aggregation có ghi rõ.

Một HTTP status không đại diện cho tất cả authorization decisions trong một GraphQL response.

### 11.4. Batch, bulk và partial success

Giả sử API `POST /documents/bulk-delete` nhận ba ID: D42/T1 (được phép), D43/T1 (bị deny), D99/T2 (ngoài tenant).

Có hai contract hợp lý tùy nghiệp vụ:

1. **All-or-nothing:** nếu một object bị deny, **không xóa object nào**, audit request denial và những decision details đủ điều tra; transaction rollback đúng.
2. **Per-item:** xóa các object được phép và chặn riêng item khác, audit **item-level decisions và kết quả commit**; response phải tránh tiết lộ thông tin ngoài quyền.

Không chấp nhận hành vi mơ hồ “API trả `403` nhưng đã xóa D42 và enqueue job cho D99”. Với partial success, audit phải phản ánh cả **denied items** lẫn **committed permitted items**; không thể chỉ ghi một status cho cả batch.

| Loại kết quả | Audit hợp lý |
| --- | --- |
| Batch fail toàn bộ trước commit | Một request-deny + per-item reason (khi cần) với `NO_EFFECT` |
| Batch 2 permit, 1 deny | Per-item results, aggregate partial và transaction commits chính xác |
| Batch denied nhưng một job đã enqueue | Enforcement failure cần incident, không ghi “NO_EFFECT” |

### 11.5. Streaming, WebSocket, SSE và subscription

Một kết nối WebSocket được authenticate ở handshake không có nghĩa mọi message/topic tương lai đều được phép. Audit nên xét:

- **Subscription attempt** đến tenant/topic/resource có bị deny không?
- **Message action** có quyền gửi/sửa object hay không?
- Phiên hoặc membership bị revoke khi connection vẫn sống thì hệ thống có revalidate không?
- Stream có gửi dữ liệu trước khi xác định policy không?

Đối với hàng triệu message, có thể dùng **decision sampling/aggregation được review** cho luồng ít rủi ro, nhưng denial nhạy cảm và thay đổi quyền vẫn phải có bằng chứng theo yêu cầu. Tránh ghi payload stream raw vào audit.

### 11.6. Search, pagination và export

Một query search có thể trả 0 kết quả vì không có dữ liệu, hoặc vì tất cả row bị RLS/tenant policy lọc. Không tự ghi “user cố đọc tài liệu private D99” khi thực tế chưa xác định được match. Cần kiểm soát **per-result filtering**, total count, facets và autocomplete để không leak dữ liệu ngoài quyền.

Với export job, có ít nhất ba thời điểm:

```text
t1: user yêu cầu export -> authz decision
t2: worker đọc row -> revalidate scope/data policy
t3: user tải artifact -> authorize download/signed URL
```

Nếu worker bị deny ở t2, log **worker execution denial** với verified service identity và original requester reference, không gán t2 như một request HTTP trực tiếp của user. Nếu download bị deny ở t3, audit riêng; việc user có quyền request export ở t1 không chứng minh còn quyền tải ở t3.

### 11.7. Queue message, event replay và DLQ redrive

Message có `"authorized":true` hoặc `"actorId":"usr_lan"` không phải bằng chứng quyền hiện hành. Worker cần xác minh nguồn event/job và permission theo mode/tenant/resource. Nếu deny:

- Ghi trusted worker identity, job/event reference, action và reason.
- Xác định rõ message được **ack/dead-letter/retry** theo loại lỗi.
- Với permanent deny, không retry vô hạn làm ngập audit.
- Với PIP timeout, có thể retry có kiểm soát nhưng **không xử lý side effect** trước khi permit.
- DLQ redrive cần authorization riêng cho operator/stream/destination và audit yêu cầu redrive.

Một event lịch sử hợp lệ không cho phép user/worker **thực thi lại high-risk command** chỉ dựa trên audit quyết định gốc `PERMIT`.

## 12. Giám sát denial audit mà không biến log thành công cụ suy đoán

Audit giúp đội an ninh nhận diện lỗi policy hoặc lạm dụng, nhưng **nhiều denial không tự chứng minh một cuộc tấn công**. User có thể click link hết hạn, role vừa bị thu hồi hoặc deployment làm thiếu mapping. Hệ thống cần phân tích bối cảnh.

### 12.1. Tín hiệu đáng chú ý

| Tín hiệu | Giả thuyết điều tra | Hành động phù hợp |
| --- | --- | --- |
| Một subject thử nhiều resource IDs ngoài quyền | Có thể BOLA/IDOR probing | Rate limit, kiểm tra log/context, điều tra |
| Cùng service identity bị deny tại nhiều tenant | Wrong scope/config hoặc confused deputy | Xem service IAM và token audience |
| `MISSING_ROLE` tăng sau deployment | Policy drift hoặc action mapping sai | So sánh policy version/release |
| `TENANT_MEMBERSHIP_MISSING` tăng ở một tenant | Revocation, import lỗi hoặc abuse | Xác minh PIP/membership và request source |
| `PDP_UNAVAILABLE` tăng | PIP/PDP outage | Điều tra dependency, fail-closed metrics |
| High-risk approval bị deny do SoD | Quy trình sai hoặc self-approval attempt | Alert theo rủi ro, kiểm tra request |
| Service token gọi user-only route | Token type confusion | Sửa caller routing/permission |
| `OBJECT_PERMISSION_MISSING` tập trung vào field nhạy cảm | Field-level bypass attempts | Kiểm tra resolver/serializer |
| Denied request nhưng side effect xuất hiện | **Enforcement failure** | Incident ngay, ngăn tiếp diễn và đối soát |

Đừng thiết kế alert “bất kỳ 403 nào cũng là attack” vì có thể tạo tiếng ồn và gây **alert fatigue**. Đánh giá rate, uniqueness, actor/client/session/tenant, deployment, policy change, spike theo action và mức độ nhạy cảm.

### 12.2. Số liệu gợi ý

```text
authz_decisions_total{effect="DENY", action_class="read"}
authz_decisions_total{effect="INDETERMINATE", service="documents"}
authz_denials_by_reason_total{reason="TENANT_MEMBERSHIP_MISSING"}
authz_audit_delivery_failed_total{sink="security-audit"}
authz_audit_ingest_lag_seconds
authz_enforcement_mismatch_total{action_class="high-risk"}
```

Đây là **tên metric minh họa**. Không dùng raw user ID, resource ID, token ID, full URL hay request ID làm **Prometheus labels** vì cardinality cao và có thể làm lộ dữ liệu. Metric nên phân lớp action/service/reason đã kiểm soát; chi tiết actor/resource dành cho audit store có quyền truy cập.

### 12.3. Truy vấn điều tra mẫu

Một nhóm bảo mật có quyền truy cập phù hợp có thể tìm các denial tập trung:

```sql
SELECT
  service,
  action,
  reason_code,
  COUNT(*) AS denied_count
FROM security_audit.authorization_events
WHERE occurred_at >= CURRENT_TIMESTAMP - INTERVAL '1 hour'
  AND decision_effect = 'DENY'
GROUP BY service, action, reason_code
ORDER BY denied_count DESC
LIMIT 25;
```

Để tìm abuse theo verified subject, có thể group theo `verified_subject_ref` và đếm distinct resource references trong một cửa sổ ngắn, **nếu quyền riêng tư và policy cho phép**. Đừng lặp log raw trong dashboard cho support không có quyền; dashboard tenant-scoped phải enforce tenant isolation.

### 12.4. Phân biệt deny tăng do policy drift và tấn công

Một đợt release đổi action `document:edit` thành `document:update-title` có thể làm các endpoint cũ rơi vào deny-by-default. Nếu reason `DENY_BY_DEFAULT_NO_MATCHING_POLICY` tăng cùng lúc deployment, trước tiên cần xác minh mapping và rollout. Điều đó không đồng nghĩa tắt deny-by-default để phục hồi: hãy sửa policy/route và kiểm thử. Với high-risk action, không mở fallback role admin rộng hơn chỉ để giảm 403.

### 12.5. Alert sau deny không được mở đường vòng

Một số hệ thống gắn nút “Approve this denied request” trong dashboard. Đây là một **thao tác cấp quyền mới**, cần RBAC/ABAC, SoD, tenant scope, MFA/approval và audit. Không dùng one-click approval của incident analyst để tạm bypass policy cho request chưa được chứng minh, cũng không coi denied audit event là một capability để retry high-risk action.

### 12.6. Feedback cho khách hàng và đội hỗ trợ

Nếu khách hàng báo “tôi nhận 404”, support có thể tra cứu bằng request ID:

```text
Input support: req_7361
Search trusted audit: documents-api / document:read
Outcome: DENY, OBJECT_PERMISSION_MISSING
Internal action: verify tenant membership/ACL by authorized support role
Public response: không tiết lộ owner hoặc resource tenant khác
```

Support không được tự xem private document D42 chỉ vì có request ID; việc kiểm tra ACL và cấp quyền nếu cần phải theo workflow được cho phép. Khi user thiếu quyền, thông báo hướng dẫn yêu cầu quyền nên tránh tiết lộ sự tồn tại của object mà họ chưa được phép biết.

## 13. Ma trận kiểm thử Audit denied request

Kiểm thử phải xét **decision**, **enforcement**, **response** và **audit delivery**, cùng quyền đọc dữ liệu trong chính audit store. Một unit test chỉ xác minh mock logger được gọi chưa chứng minh hệ thống chặn đúng hoặc log đã bền vững.

| Trường hợp | Input/tình huống | Kỳ vọng bảo mật và audit |
| --- | --- | --- |
| Không có token | Gọi route cần đăng nhập | `401`; authn reject, không giả subject |
| JWT signature sai | Payload tự ghi `sub=admin` | Không tin subject claim; log `AUTH_TOKEN_INVALID` |
| Token sai audience | Token hợp lệ cho API khác | Reject trước nghiệp vụ, không log bearer raw |
| Token hết hạn | `exp` đã qua | Authn reject đúng loại |
| Session bị revoke | Token/cookie phiên không còn active | Reject, không dùng old actor permit |
| Token service trên route user-only | `client_credentials` không có user | Reject/deny đúng token-kind contract |
| User hợp lệ thiếu role | Role viewer gọi `document:delete` | `DENY`, reason `ACTION_PERMISSION_MISSING` |
| Role đủ, object sai ACL | Editor T1 gọi private D42 không thuộc quyền | `DENY`, object reason, không lộ content |
| Tenant mismatch | Lan/T1 gọi tài nguyên thuộc T2 | Không lộ row; audit phân biệt requested/verified tenant |
| Tenant ID tự khai | `X-Tenant-Id:T2` không có membership | Header không làm verifiedTenant |
| Resource ID đoán được | T1 đoán D99/T2 | Public `404` nếu masking policy; không lộ owner |
| Resource không tồn tại thật | ID không có trong DB | Không tự ghi PDP `DENY` nếu chỉ có `NOT_FOUND` |
| Resource bị policy che | PIP có scoped decision deny | Reason nội bộ đúng, public không leak |
| Validation sai UUID | `documentId` không hợp lệ | Validation reject, không nhầm missing-role |
| Unknown action | Route thiếu action mapping | Deny-by-default, log policy/config reason |
| Field permission thiếu | Đọc `confidentialNotes` | Field-level denial được audit, không trả field |
| Cross-tenant count | Search trả counts/facets | Không lộ dữ liệu T2 qua count; log đúng scope |
| Grant revoked | Cache permit cũ, grant bị gỡ | Không dùng cached allow sau revoke |
| Cached deny | Policy mới đã cấp quyền nhưng cache vẫn deny | Audit ghi source/version cache; điều tra stale |
| Policy không match | Không có policy cho action mới | `DENY_BY_DEFAULT_NO_MATCHING_POLICY` |
| PDP trả DENY | Middleware chuẩn | Không thực thi handler nghiệp vụ |
| PDP trả INDETERMINATE | PIP timeout | Block và ghi evaluation failure; không giả “missing role” |
| PIP membership lỗi | DB/service lỗi | Fail closed, audit dependency reason nếu khả dụng |
| Audit sink lỗi trong DENY | PDP đã trả DENY | Không permit; delivery status không bị ghi DURABLE giả |
| Mandatory audit lỗi | High-risk workflow yêu cầu durability | Không commit; trạng thái audit gap/health rõ |
| Best-effort audit lỗi | Low-risk denied read theo policy | Không permit; ghi metric/gap, không claim audit đầy đủ |
| Audit sink lỗi rồi fallback | Error handler | Không có `catch { return true; }` |
| Denial audit trong rollback | Audit insert cùng transaction bị rollback | Test phát hiện mất event; dùng kênh độc lập |
| Committed effect cần audit | Business commit có outbox | Event outbox và business state cùng commit |
| DB rollback business | Business update thất bại | Không có event “COMMITTED” sai |
| Response 403 sau side effect | Handler thiếu return | Test phát hiện DB/job vẫn đổi và thất bại |
| Permission đổi trước commit | PDP permit rồi role revoke | Commit guard chặn; audit conflict/revocation đúng |
| Response status 404 mask | Object private ngoài quyền | Public không tiết lộ tồn tại/owner/policy |
| 403 chứa reason raw | “cần role admin của tenant T2” | Test public response sanitization thất bại |
| Error stack trong response | SQL/PIP exception | Không lộ stack, query, tenant IDs |
| Authorization header log | Middleware request logger | Redaction; token không xuất hiện ở audit/trace |
| Raw cookie hoặc CSRF | Cookie-authenticated API | Không log session/CSRF secret |
| Raw request body log | Body chứa PII hoặc account | Audit chỉ ghi metadata allowlist |
| Signed URL trong query | Request tải export thất bại | Không ghi URL kèm chữ ký |
| User agent bất thường | Chuỗi quá dài/control chars | Normalize/truncate/escape; không phá log |
| X-Request-Id injection | Client gửi newline/JSON escape | Server trust ID riêng, không chèn dòng |
| Invalid JWT sub | `sub=admin` ở token sai chữ ký | Không ghi verified subject là admin |
| Pseudonymization | Email/subject refs trong log | Không dùng hash yếu dễ suy đoán khi policy yêu cầu |
| Audit writer trùng event | Broker delivery retry | Dedup theo event ID, không mất decision hợp lệ |
| Hai decision một request | Check role và field độc lập | Decision IDs tách, request ID chung |
| Một decision qua ba service | Relay cùng decision | Không đếm ba lần tấn công một cách vô ý |
| GraphQL field denied | HTTP 200, field null/error | Audit per-field denial dù status 200 |
| GraphQL nested query | Resolver bị thiếu PEP | Integration test phát hiện đường vòng |
| Batch all-or-nothing | Một ID trái quyền | Không có row bị xóa; audit aggregated đúng |
| Batch partial | Một số item permit, một số DENY | Per-item decision và side effect phản ánh đúng |
| Export job permission revoke | Worker chạy sau revoke | Worker DENY; không tạo file |
| Export artifact download denied | User không còn quyền tải | Audit download deny riêng, không lộ URL |
| WebSocket subscribe trái quyền | Session hợp lệ, topic khác tenant | Subscription DENY; không stream dữ liệu |
| Queue giả actor | Message `actorId=Lan` tự khai | Không coi là verified actor |
| Impersonation không có grant | Support gọi thay user | DENY, audit support actor và invalid delegation |
| Break-glass request trái scope | Platform operator thiếu ticket | DENY, không bypass; audit ticket reference an toàn |
| Rate limit | Caller flood 403/404 | Chặn theo policy; audit pipeline không sập |
| Denial storm | Hàng triệu request ID unique | Bounded queue/cardinality/metrics |
| Mandatory event bị sample | Chính sách yêu cầu từng event | Test phát hiện thiếu completeness |
| Audit gap trong outage | Sink unavailable | Alert gap, không khai event đã durable |
| Audit store permission | Tenant auditor T1 đọc T2 events | DENY riêng tại audit API |
| Audit store update/delete | Runtime writer thử sửa event | Privilege chặn theo contract |
| Audit hash chain bị sửa | Attacker tính lại hash | External anchor phát hiện |
| Alert false positive | Policy release gây spike 403 | Triaging theo version/deployment, không auto unlock |
| Audit timestamp | Hai service lệch clock | Có occurredAt/ingestedAt và giới hạn suy luận thứ tự |
| Sensitive role detail | Log vô tình chứa ACL toàn bộ | Field allowlist và reader scope chặn |
| Trace sampling | Denial high-risk bị mất vì trace dropped | Audit độc lập với sampled tracing |
| Monitoring release | Reason mới chưa được mapping | Schema version/backward compatibility và alert |
| Test side effect | API trả DENY, DB không đổi nhưng queue đã enqueue | Test phát hiện và thất bại |

**Điểm cốt lõi:** các test phải đi qua cả **HTTP/RPC boundary**, **PEP/PDP/PIP**, **database/queue/outbox**, **audit writer/consumer**, và nếu có thì **SIEM/dashboard**. Chỉ assert `status === 403` hoặc `logger.calledOnce` là quá yếu.

### 13.1. Unit test phân loại quyết định

```ts
// Pseudocode test runner, không phải file chạy độc lập.
const actor = fakeVerifiedActor({
  subjectId: "usr_lan",
  clientId: "web_portal",
});
const scope = fakeAuthzScope(actor, {
  action: "document:read",
  tenantId: "T1",
  documentId: "D42",
});
const deniedDecision = {
  effect: "DENY" as const,
  decisionId: "dec_100",
  policyId: "documents-read",
  policyVersion: "v8",
  reasonCode: "OBJECT_PERMISSION_MISSING" as const,
};

const event = makeDeniedAuditEvent({
  decision: deniedDecision,
  scope,
  requestId: "req_1",
  eventId: "evt_1",
  occurredAt: "2026-11-28T12:00:00.000Z",
  responseStatus: 404,
});

expect(event.decisionEffect).toBe("DENY");
expect(event.reasonCode).toBe("OBJECT_PERMISSION_MISSING");
expect(event.enforcement).toBe("BLOCKED_BEFORE_READ");
expect(JSON.stringify(event)).not.toContain("Bearer ");
expect(JSON.stringify(event)).not.toContain("sessionCookie");
```

Hàm `fakeVerifiedActor`/`fakeAuthzScope` là test fixture; không nhận giá trị “verified” từ request body ngoài môi trường test. Cần thêm các test negative để đảm bảo **không tạo DeniedAuditEvent** từ `INDETERMINATE` hoặc token chưa xác thực.

### 13.2. Integration test không có side effect sau DENY

```ts
// Kết nối API, DB, audit store và queue test thực.
const beforeDoc = await adminTestFixture.readDocument("D42");
const beforeJobs = await jobQueueTestFixture.count();
const beforeAudit = await auditTestFixture.count();

const response = await apiAs("usr_an").delete(
  "/tenants/T1/documents/D42"
);

expect([403, 404]).toContain(response.status);
expect(await adminTestFixture.readDocument("D42")).toEqual(beforeDoc);
expect(await jobQueueTestFixture.count()).toBe(beforeJobs);

const newEvents = await auditTestFixture.findAfter(beforeAudit);
expect(newEvents).toContainEqual(
  expect.objectContaining({
    action: "document:delete",
    decisionEffect: "DENY",
    enforcement: "BLOCKED_BEFORE_EFFECT",
  })
);
```

Đây là pseudocode. Trong hệ thống audit bất đồng bộ, test phải **đợi durable ack hoặc poll theo timeout hữu hạn** trước khi assert; không dùng sleep tùy ý hoặc giả định event đã index tức thì. DB admin trong test chỉ dùng để quan sát state, không phải role dùng cho API production.

### 13.3. Test PIP/PDP outage

```ts
await pipFixture.makeUnavailable();
const before = await adminTestFixture.readDocument("D42");

const response = await apiAs("usr_an").patch(
  "/tenants/T1/documents/D42",
  { title: "Forbidden fallback test" }
);

expect([403, 503]).toContain(response.status);
expect(await adminTestFixture.readDocument("D42")).toEqual(before);
expect(await auditTestFixture.hasSafePolicyFailure()).toBe(true);
```

Trong test này `403` hay `503` phụ thuộc API contract, nhưng **không có đường fallback PERMIT**. Với mandatory audit và audit sink cũng bị lỗi, assertion phải phản ánh **audit gap** thay vì kỳ vọng một event không thể được lưu.

### 13.4. Test public masking và cross-tenant isolation

```text
Case A: D99 thuộc T2, Lan chỉ thuộc T1.
  GET /tenants/T1/documents/D99 -> 404 chung.

Case B: D100 chưa tồn tại ở bất cứ tenant nào.
  GET /tenants/T1/documents/D100 -> 404 chung.

Assert:
  Không có body/header phân biệt owner, tenant hoặc ACL.
  Không trả unauthorized document fields.
  Audit nội bộ không gán sai requested tenant thành verified tenant.
```

Không dễ bảo đảm hai đường có timing giống hệt; hãy review những nguồn leak có ý nghĩa và hạn chế các bước tra cứu đặc quyền trong đường public. Không dùng query bypass để “làm audit chi tiết hơn” nếu query ấy vô tình tiết lộ data.

### 13.5. Test audit storage và quyền đọc

Một kiểm thử đầy đủ nên tạo ba identity:

- Runtime audit writer chỉ có quyền insert/append theo schema.
- Security analyst có quyền xem incident events phù hợp.
- Tenant auditor T1 chỉ được xem event được xác minh thuộc T1 và các field đã cho phép.

Kiểm tra `UPDATE/DELETE/TRUNCATE` dưới writer bị chặn, tenant auditor không xem T2, retention worker chỉ purge theo policy và event hash-chain nếu dùng có thể phát hiện sửa đổi. Test này phải chạy dưới **DB/service identity thực**, không chỉ trên mock authorization.

## 14. Bài tập tình huống: từ một request bị deny đến báo cáo điều tra

### 14.1. Bối cảnh

Ứng dụng quản lý tài liệu đa tenant có:

- **T1:** Lan là `viewer`, An là `editor`; document private `D42` thuộc An và không chia sẻ cho Lan.
- **T2:** Bình là `editor`, sở hữu document private `D99`.
- API kiểm tra authentication, tenant membership, RBAC và object ACL ở server; còn database áp RLS theo tenant.
- Hệ thống audit có một writer append-only, queue bền vững và dashboard phân quyền.
- Để tránh enumeration, endpoint document read có thể trả `404` khi resource ngoài quyền.

Các sự kiện xảy ra theo thời gian:

```text
12:00:00 Lan dùng session hợp lệ GET T1/D42.
         Object ACL -> DENY.

12:00:05 Lan dùng session hợp lệ GET T1/D99.
         D99 thật thuộc T2; scoped lookup không trả row.

12:01:00 Một token giả với sub="platform_admin"
         gọi DELETE T1/D42.
         Authentication -> REJECTED.

12:02:00 An dùng session hợp lệ DELETE T1/D42,
         nhưng permission document:delete chưa được cấp.
         PDP -> DENY.

12:03:00 An thử DELETE lần nữa.
         PDP timeout vì PIP membership bị lỗi.
         PEP BLOCKED, audit sink cũng timeout.

12:04:00 Một background export job cũ của Lan được chạy.
         Quyền export đã bị revoke.
         Worker -> DENY, không tạo file.
```

### 14.2. Câu hỏi

1. Event 12:00:00 là authentication failure hay authorization DENY? API nên trả thông tin gì?
2. Với 12:00:05, có được ghi “D99 là tài liệu private của Bình ở T2” vào response không? Audit nên phân biệt gì giữa requested và verified tenant?
3. Ở 12:01:00, có được ghi `verifiedSubjectRef="platform_admin"` vì payload token có claim đó không?
4. Ở 12:02:00, khi PDP DENY, service cần kiểm tra điều gì ngoài HTTP status?
5. Ở 12:03:00, PDP timeout nên ghi `MISSING_ROLE` hay `PDP_UNAVAILABLE`? Khi audit sink cũng lỗi, có được cho phép xóa tài liệu không?
6. Nếu product yêu cầu **durable audit cho mọi high-risk deny**, có thể khẳng định đã audit 12:03:00 thành công không?
7. Ở 12:04:00, actor của denied action là Lan hay worker? Cần lưu thông tin gì để hỗ trợ truy vết?
8. Nếu security dashboard tổng hợp cả gateway và document service, làm sao tránh đếm trùng một request?
9. Một tenant auditor của T1 có được xem raw event về D99/T2 không?
10. Nếu REST response 404 nhưng GraphQL nested resolver trả `null + errors` trong HTTP 200, có bỏ qua audit vì status 200 không?

### 14.3. Lời giải

| Câu | Cách giải |
| --- | --- |
| 1 | **Authorization DENY** vì Lan đã authenticate, nhưng thiếu object ACL. Response công khai ngắn gọn, có thể `404` theo masking contract; audit `OBJECT_PERMISSION_MISSING` với verified actor và enforcement blocked |
| 2 | **Không** tiết lộ owner/tenant thật cho caller ngoài scope. Audit có thể ghi requestedTenantRef T1 và resourceRef được chuẩn hóa; verifiedTenantRef của D99 chỉ được ghi nếu việc xác minh nguồn/đọc metadata được cho phép, không suy từ URL |
| 3 | **Không.** Token giả có claim chưa verified, nên identity là `authenticated=false`, verified subject null; reason `AUTH_TOKEN_INVALID` |
| 4 | Chứng minh **không xóa row, không enqueue job, không gửi notification**. Ghi decision ID/policy version và outcome chặn thật |
| 5 | `PDP_UNAVAILABLE`/`INDETERMINATE`, không tự bịa thiếu role. PEP **fail closed**, audit sink lỗi cũng **không mở quyền** |
| 6 | **Không.** Nếu không có durable ack/fallback, phải ghi nhận giới hạn/gap và cảnh báo khi kênh hoạt động trở lại; không tuyên bố event đã persisted |
| 7 | **Authenticated executor** là worker service; **original requester** là Lan nếu được xác minh từ trusted job. Ghi job/event reference, tenant, action, revocation policy và enforcement; không giả worker đang sử dụng session Lan |
| 8 | Dùng correlation/request ID cho cùng operation, decision IDs riêng cho mỗi check thật, event IDs và stage/source; có thể dedupe relay event nhưng không gộp các quyết định khác nhau |
| 9 | Không mặc định. Chỉ xem event đã được tenant scoping/field policy cho phép; việc caller T1 đoán D99/T2 không cấp quyền xem dữ liệu T2 trong audit |
| 10 | **Không.** Field-level decision có thể DENY dù HTTP 200. Audit ở resolver/service theo action/field và giữ correlation với HTTP request |

### 14.4. Viết một audit event mẫu

Hãy điền những trường còn thiếu cho tình huống 12:02:00:

```json
{
  "event": "authorization.decision",
  "requestId": "req_120200",
  "service": "documents-api",
  "verifiedSubjectRef": "usr_an",
  "action": "document:delete",
  "tenantRef": "T1",
  "resourceRef": "doc_ref_42",
  "decision": "DENY",
  "reasonCode": "ACTION_PERMISSION_MISSING",
  "enforcement": "BLOCKED_BEFORE_EFFECT",
  "responseStatus": 403,
  "policyVersion": "document-delete-v3"
}
```

Event chỉ đúng khi **PDP đã trả DENY**, policy version là bản thực đã dùng và controller không thực hiện delete. Trong production cần thêm event ID, timestamp, trace, policy/decision reference và các trường theo schema. Không copy raw body hay session cookie.

### 14.5. Nâng cấp: tài liệu đã bị xóa trước khi ghi audit

Giả sử trong một lần khác, code thiếu `return`, xóa D42 trước khi gọi logger và cuối cùng vẫn trả `403`. Hãy chỉ ra lỗi:

- **Business enforcement:** `DENY` không được chặn; đây là **security incident**, không phải chỉ “audit sai”.
- **Audit:** không thể ghi `BLOCKED_BEFORE_EFFECT`; phải đối soát database/outbox và ghi diễn biến thật, kể cả nếu effect đã commit.
- **Khắc phục:** đưa chốt PEP trước thao tác, thêm conditional transaction/commit guard, test side effect và alert `authz_enforcement_mismatch_total`.
- **Dữ liệu đã mất:** phục hồi cần workflow/permission riêng; không thể “hoàn tác bằng cách sửa audit log”.

## 15. Checklist triển khai Audit denied request

### 15.1. Thiết kế và phát triển

1. **Phân loại kết quả:** authentication reject, validation reject, PDP deny, indeterminate, commit conflict và rate limit là các tình trạng khác nhau.
2. **Action chuẩn hóa:** route/service quyết định action, không lấy action từ request body hoặc header không tin cậy.
3. **Trusted identity:** actor/client/represented subject đến từ authentication và delegation đã xác minh; token invalid không có verified subject.
4. **Tenant/object context:** phân biệt requested và verified tenant/resource; không truy vấn bypass để làm audit chi tiết hơn.
5. **Reason vocabulary:** dùng error code ổn định, policy ID/version và decision reference, không dùng raw exception làm reason chính.
6. **Public masking:** 401/403/404 và body theo contract, không leak owner, policy internals, role graph hoặc existence ngoài quyền.
7. **No side effect:** PEP chặn trước read/write/enqueue/dispatch; kiểm tra còn điều kiện tại commit nếu quyền/state có thể đổi.
8. **Mọi entry point:** REST, GraphQL, WebSocket, RPC, queue worker, search, export, scheduled job và admin routes được bảo vệ.

### 15.2. Dữ liệu audit và hệ thống lưu trữ

9. **Structured schema:** event ID, timestamp, request ID, source, actor/action/resource, decision, reason, enforcement và response được chuẩn hóa.
10. **Data minimization:** không log bearer/raw cookie, password, API key, MFA code, signed URL, full request body hoặc private document fields.
11. **Log injection:** validate/truncate client metadata và dùng structured encoding, không nối raw user input.
12. **Durability contract:** xác định audit ack point, queue/outbox/retry, duplicate semantics và khi nào là best-effort.
13. **Rollback semantics:** denial audit không đặt trong transaction rollback mà vẫn tuyên bố đã persisted; committed business event cần transactional outbox theo policy.
14. **Audit failures:** không đổi DENY/INDETERMINATE thành PERMIT; nhận biết delivery gap/health và nghĩa vụ audit bắt buộc.
15. **Least privilege:** audit writer không sửa/xóa tùy ý; audit readers phải có quyền tenant/field và retention rõ.
16. **Tamper-evidence:** nếu cần, dùng append-only/WORM/external anchor và kiểm tra completeness, không nhầm hash chain với bằng chứng nội dung đúng.

### 15.3. Vận hành và kiểm thử

17. **Correlation:** dùng server-generated request/decision/event IDs để ghép nhiều tầng, tránh đếm trùng quyết định.
18. **Metrics và alert:** theo dõi deny, indeterminate, audit sink failure, lag và enforcement mismatch, không dùng raw ID làm metric label.
19. **Log flooding:** có bounded queues, rate limit, backpressure và chính sách sampling/aggregation được review.
20. **Revocation/cache:** ghi policy version thực, nguồn cached decision khi phù hợp, kiểm tra stale permissions và consistency tại commit.
21. **Positive/negative tests:** user có quyền/không quyền, sai tenant, token invalid, ACL revoke, PIP/PDP timeout, policy error, partial batch và GraphQL fields.
22. **Side-effect assertions:** denied request không sửa DB, không enqueue job, không phát export/payment/webhook và không lộ payload.
23. **Audit integration tests:** sink durable, retry, dedupe, rollback, log redaction, quyền đọc audit dashboard và audit outage.
24. **Review định kỳ:** khi thêm action/policy/schema/tenant hoặc thay kiến trúc, cập nhật danh mục event, retention và test matrix.

### 15.4. Những nhận định sai cần tránh

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “HTTP 403 nghĩa là không có tác động.” | Phải kiểm tra database, queue, external side effect và control flow |
| “PDP timeout cũng là thiếu quyền.” | Đây là evaluation failure; PEP vẫn chặn nhưng reason khác |
| “Log đầy đủ request body giúp điều tra.” | Có thể phát tán token/PII và log injection; chỉ ghi metadata tối thiểu |
| “Có log function call nghĩa là audit persisted.” | Cần biết durable ack/transaction/outbox thực sự |
| “Denial audit trong transaction rollback vẫn tồn tại.” | Nếu cùng transaction rollback, event cũng bị rollback |
| “Error response phải nói rõ resource thuộc ai.” | Có thể tạo BOLA/existence oracle và lộ tenant |
| “Audit event có userId thì userId đã verified.” | Chỉ principal từ authentication đáng tin mới là verified |
| “Audit sink hỏng thì bỏ qua check để hệ thống hoạt động.” | Audit failure không bao giờ cấp permission; fail closed |
| “GraphQL trả HTTP 200 thì mọi field đều PERMIT.” | Resolver có thể deny từng field hoặc partial response |
| “Hash chain nghĩa là không ai sửa được log.” | Cần trust anchor và kiểm soát storage/privileges độc lập |

**Ghi nhớ trọng tâm:**

- **Audit denied request là bằng chứng bảo mật của một quyết định và một hành vi chặn**, không chỉ là dòng chữ “403 Forbidden”.
- **Authentication reject, authorization DENY, indeterminate và conflict khác nhau**; cần reason code, policy version và trace đúng nguồn.
- **Actor, action, resource, tenant và context** phải được chuẩn hóa từ nguồn tin cậy; không ghi các claim chưa verified như danh tính đã xác thực.
- **Public response tối giản, audit nội bộ có kiểm soát**: không tiết lộ sự tồn tại của object, quyền chi tiết, PII, bearer token hoặc private fields.
- **PDP decision và enforcement outcome độc lập**. Một request DENY không được đọc/ghi/enqueue/dispatch trái quyền, và audit phải phản ánh side effect thật.
- **Ghi audit có durability và failure contract rõ ràng**: tránh rollback làm mất denial event, dùng outbox cho commit event, xử lý sink timeout mà không mở quyền.
- **Đối chiếu, giám sát, giới hạn truy cập và kiểm thử đường vòng** giúp phân biệt tấn công, lỗi chính sách, dependency outage và sự cố audit.

**Kết luận:** Một hệ thống phân quyền đáng tin cần trả lời được **request bị chặn vì sao, ai đã đưa ra quyết định, policy/context nào được dùng, request có thực sự bị ngăn trước side effect và bằng chứng audit đã được lưu ở mức bảo đảm nào**. Khi không thể xác minh quyền, hệ thống phải **deny by default/fail closed**; khi không thể xác nhận audit đã lưu, phải **nói đúng giới hạn và xử lý khoảng trống**, không bịa thành công.
