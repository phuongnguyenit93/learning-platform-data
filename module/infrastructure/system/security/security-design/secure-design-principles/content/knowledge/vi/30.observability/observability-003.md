# Log quyết định authorization

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao **log quyết định authorization** là một phần của *security observability*, nhưng **không thay thế** việc thực thi quyền tại Policy Enforcement Point (PEP).
2. Phân biệt **authentication, authorization decision, enforcement, business execution outcome và audit evidence**; biết sự khác biệt giữa `ALLOW`, `DENY`, `NOT_APPLICABLE`, `INDETERMINATE` và lỗi kỹ thuật.
3. Thiết kế event log có **verified actor/workload, action, tenant, resource scope, policy/decision version, reason code, request/command ID, decision point, timestamps và enforcement outcome**, tránh tin metadata do client tự khai.
4. Xác định điểm phát log đúng trong kiến trúc **API Gateway, resource service, PDP/PEP, queue worker, service mesh và asynchronous jobs**; phòng tránh bỏ sót hoặc ghi quyết định sai.
5. Kết hợp **structured logging, distributed tracing, metrics, alerts, sampling policy và bảo vệ tính toàn vẹn audit** để điều tra truy cập sai quyền mà không làm lộ token, nội dung tài liệu hoặc chính policy nhạy cảm.
6. Thiết kế **fail-secure**, giới hạn chi phí log, retention, quyền đọc log và tình huống log sink gặp lỗi, dựa trên mức quan trọng của quyết định.
7. Viết ví dụ TypeScript/SQL, truy vấn phát hiện bất thường, test DENY/ALLOW/cross-tenant/TOCTOU và một Architecture Decision Record (ADR) phù hợp hệ thống đa tenant.

## 1. Tình huống: request trả 403 nhưng không biết ai từ chối

Một nền tảng SaaS lưu tài liệu của nhiều tenant có API:

```http
GET /api/tenants/tenant-A/documents/doc-91/download HTTP/1.1
Host: api.example.invalid
Authorization: Bearer <ACCESS_TOKEN>
X-Request-Id: req-901
```

User báo không tải được tài liệu. Trong access log chỉ có:

```text
2026-12-03T04:00:00Z GET /download 403 18ms
```

Kỹ sư không biết:

- User đã được **xác thực** bằng session/workload identity nào?
- Gateway hay Documents API đã đưa ra `DENY`?
- Từ chối do thiếu `document.download`, sai tenant, tài liệu đã bị thu hồi chia sẻ, policy engine timeout hay resource không tồn tại?
- Quyết định dựa trên **policy version** và dữ liệu thuộc tính nào?
- Có bị truy cập trực tiếp vào backend để tránh Gateway không?
- Liệu có một request tương tự đã được **ALLOW** ở nơi khác hay không?

Một team khác sửa nhanh bằng cách thêm:

```ts
console.log("DENY", req.headers.authorization, req.body);
```

Log mới chứa **raw bearer token và payload nhạy cảm** nhưng vẫn thiếu actor đã xác minh, resource owner, decision source và outcome. Tình trạng observability chưa tốt hơn tương xứng với rủi ro bảo mật được tạo ra.

> **Nguyên tắc:** Log authorization phải mô tả **ai, trong ngữ cảnh nào, yêu cầu hành động gì trên tài nguyên nào, policy nào quyết định, PEP đã thực thi ra sao, và việc thực thi cuối cùng có xảy ra không** — đồng thời chỉ ghi dữ liệu tối thiểu cần cho điều tra.

## 2. Authorization decision log là gì?

**Authorization decision log** là sự kiện có cấu trúc do một điểm quyết định/thực thi quyền đáng tin phát ra, ghi lại việc một *principal* được phép hay bị từ chối thực hiện một **action trên resource dưới context cụ thể**.

Nó phục vụ:

- **Security investigation:** phát hiện thử truy cập chéo tenant, leo thang quyền, bypass policy, thay đổi bất thường.
- **Debug đúng quyền:** xác định permission, policy version, điều kiện state hoặc thuộc tính thiếu.
- **Audit và compliance:** cung cấp dấu vết ai đã được/không được cấp quyền theo tiêu chí có kiểm chứng.
- **Policy change management:** so sánh quyết định trước/sau rollout, phát hiện drift hoặc deny tăng.
- **Least privilege review:** nhận diện unused grants, overly broad permissions và quyền bị lạm dụng.
- **Incident response:** truy dấu lệnh đã `ALLOW` trước khi dữ liệu thật sự bị xuất/chia sẻ.
- **Availability/operations:** phát hiện PDP timeout, downstream unavailable hoặc lỗi propagation làm hệ thống từ chối hàng loạt.

### 2.1. Những gì log không tự làm được

Một log `"decision":"DENY"` **không ngăn** side effect nếu handler vẫn chạy tiếp. Một log `"decision":"ALLOW"` **không chứng minh** transaction đã commit. Một access log `403` không chứng minh authz policy đã được kiểm đúng trên từng document.

**Logging là observability**. **PEP** phải cưỡng chế quyết định. **Business service** phải bảo vệ tài nguyên và trạng thái. **Audit pipeline** phải lưu được bằng chứng theo yêu cầu. Các trách nhiệm liên quan nhưng không thay nhau.

### 2.2. Phân biệt các loại event

| Loại event | Câu hỏi được trả lời | Ví dụ |
| --- | --- | --- |
| Authentication | Caller đã xác thực theo bằng chứng nào? | `AUTHENTICATED user-17` |
| Authorization decision | Caller có quyền trên resource/action không? | `DENY document.download` |
| Enforcement | PEP đã chặn/cho qua đúng quyết định không? | `ENFORCED_DENY` |
| Business operation | Tác động nghiệp vụ đã xảy ra? | `EXPORT_SUCCEEDED` |
| Provider outcome | Dependency bên ngoài đã chạy không? | `PAYMENT_CONFIRMED` |
| Security audit | Event đã được lưu/đóng dấu có thể kiểm chứng? | `SEALED checkpoint-901` |
| Diagnostic trace | Request/latency/call graph thế nào? | `PDP duration=12ms` |

Để điều tra đầy đủ, có thể cần **liên kết** nhiều sự kiện bằng `requestId`, `commandId`, `decisionId` và `jobId`.

## 3. PEP, PDP, PIP, PAP và nơi nên phát log

### 3.1. Các thành phần

Trong kiến trúc authorization dựa trên policy:

- **PEP — Policy Enforcement Point:** chặn hoặc cho phép hành động ở endpoint/service/gateway/worker; **nơi thực thi**.
- **PDP — Policy Decision Point:** đánh giá principal, action, resource, context và trả kết quả kèm lý do/obligations theo contract.
- **PIP — Policy Information Point:** cung cấp thuộc tính như membership, relationship, document owner, risk context, resource state.
- **PAP — Policy Administration Point:** quản lý và xuất bản policy, kiểm version và rollout.
- **Audit/telemetry pipeline:** ghi **decision, enforcement, errors, policy changes** và bằng chứng kiểm chứng.

```mermaid
flowchart LR
    C["Client / user / workload"]
    G["Gateway<br/>AuthN + coarse policy"]
    PEP["Documents API<br/>Resource PEP"]
    PDP["PDP<br/>Policy evaluation"]
    PIP[("PIP<br/>membership + ACL + attributes")]
    DOC[("Document DB")]
    LOG["Structured decision emitter"]
    AUD[("Security audit sink")]
    TRACE["Tracing + metrics"]

    C -->|"Request"| G
    G --> PEP
    PEP -->|"Actor, action, resource, context"| PDP
    PDP -->|"Lookup trusted attributes"| PIP
    PDP -->|"Decision + reason + policy version"| PEP
    PEP -->|"ALLOW -> scoped operation"| DOC
    PEP -. "Decision + enforcement" .-> LOG
    PDP -. "Evaluation diagnostics (safe)" .-> LOG
    LOG --> AUD
    LOG --> TRACE
```

### 3.2. Không chỉ log ở Gateway

Gateway có thể xác minh token và kiểm quyền gọi `GET /documents/{id}`, nhưng **resource-level authorization** thường cần Documents API truy vấn document owner, share ACL, tenant và trạng thái hiện tại.

Nếu Documents API có endpoint nội bộ, background job hoặc gRPC bị gọi **không qua Gateway**, chỉ có gateway log sẽ bỏ sót. Phải log tại **điểm quyết định thực tế** và nơi PEP áp dụng quyết định.

### 3.3. Có nên log ở PDP hay ở PEP?

| Nơi phát log | Biết điều gì | Giới hạn |
| --- | --- | --- |
| **PDP** | Input thuộc tính, policy version, decision, evaluation errors | Không biết chắc PEP có chặn hay business đã commit |
| **PEP** | Requested action/resource, decision được nhận, **enforcement**, request context | Có thể thiếu evaluation details nếu PDP không trả safe reason |
| **Business service** | Mutation/result thật, transaction/job outcome | Không tự biết mọi DENY ở các lớp trước |
| **Audit collector** | Event receipt/persistence, provenance | Không thể biến một event giả thành sự thật nghiệp vụ |

Thường nên có **một event chuẩn cho mỗi decision/enforcement instance** tại PEP, có `decisionId` từ PDP hoặc do PEP sinh theo protocol; PDP có diagnostic riêng, cả hai có correlation. Đừng đếm PDP evaluation và PEP enforcement như hai **authorization attempts** độc lập khi thực chất chỉ là một.

### 3.4. PDP có thể được gọi nhiều lần trong một request

Một trang xem danh sách gọi `canList` rồi mỗi item gọi `canRead`, sau đó user tải file gọi `canDownload`. Đây là **các decisions khác nhau**, không nên ghi một dòng tổng quát `ALLOW_ALL`.

Nếu hệ thống sử dụng batch evaluation, log cần giữ **số item, decision set/summary và bằng chứng** theo privacy policy. Một `ALLOW` cho query container không ngầm cấp quyền mọi item.

## 4. Các kết quả authorization phải phân biệt rõ

### 4.1. Không gộp tất cả thành boolean

Tùy policy engine, evaluation có thể trả:

- `PERMIT/ALLOW`: policy quyết định cho phép operation theo context.
- `DENY`: policy từ chối, thường vì rule rõ ràng hoặc default deny.
- `NOT_APPLICABLE`: không có rule phù hợp theo semantics của engine.
- `INDETERMINATE`: không thể đưa ra kết luận đáng tin (lỗi attribute, parser, timeout, invalid policy).

Không phải policy engine nào cũng hỗ trợ bốn trạng thái trên với đúng tên; đây là **mô hình khái niệm**, cần map từ sản phẩm thực dùng. Ví dụ một hàm `boolean can()` có thể che dấu `NOT_APPLICABLE` nếu adapter không bảo toàn reason.

### 4.2. Default deny và fail secure

```text
if policy_result == PERMIT
   AND obligations are satisfied
   AND contextual preconditions hold:
       PEP may execute permitted action
else:
       PEP must not execute sensitive action
```

Những trường hợp `NOT_APPLICABLE`/`INDETERMINATE` thường được PEP **chặn theo deny-by-default**, nhưng log nên giữ **raw policy evaluation result và final enforcement**, để phân biệt thiếu quyền với outage PDP.

### 4.3. Ma trận ý nghĩa

| Evaluation | Enforcement | Audit reason | Điều cần xử lý |
| --- | --- | --- | --- |
| `PERMIT` | `ALLOW` | `POLICY_PERMIT` | Có thể tiếp tục sau kiểm preconditions |
| `DENY` | `DENY` | `INSUFFICIENT_PERMISSION` | Điều tra ACL/role/scope |
| `NOT_APPLICABLE` | `DENY` | `NO_MATCHING_POLICY` | Kiểm policy coverage/default deny |
| `INDETERMINATE` | `DENY` | `ATTRIBUTE_LOOKUP_FAILED` | Alert availability/config drift |
| `PERMIT` nhưng obligation lỗi | `DENY` | `OBLIGATION_UNSATISFIED` | Kiểm MFA/approval/data condition |
| `PERMIT` nhưng resource đã đổi state | `DENY` | `STALE_RESOURCE_VERSION` | Chống TOCTOU, re-evaluate |
| `DENY` nhưng side effect xảy ra | **VIOLATION** | `ENFORCEMENT_BYPASS` | Incident, kiểm PEP bypass |

**Lưu ý:** Một lỗi xác thực (không có principal hợp lệ) thường được ghi ở **authentication boundary** và PEP có thể không gọi PDP. Không gán một actor có quyền chỉ từ raw JWT chưa được verify.

### 4.4. Public response không cần tiết lộ policy chi tiết

API có thể trả `403 Forbidden` hoặc `404 Not Found` theo chính sách tránh lộ sự tồn tại resource. **Internal reason code** như `TENANT_MISMATCH` chỉ có trong telemetry bảo vệ, không phản chiếu trực tiếp rule path, group membership hoặc dữ liệu nhạy cảm cho caller.

## 5. Data model: một decision event có những gì?

### 5.1. JSON mẫu

```json
{
  "schemaVersion": 1,
  "eventType": "authorization.decision",
  "eventId": "evt-9f31",
  "decisionId": "dec-7134",
  "requestId": "req-901",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "occurredAt": "2026-12-03T04:00:04.320Z",
  "sourceService": "documents-api-prod",
  "pepId": "documents-api.resource-authorization",
  "pdpId": "central-policy-v2",
  "actor": {"type": "user", "id": "user-17"},
  "executor": {"type": "workload", "id": "documents-api-prod"},
  "tenantId": "tenant-A",
  "action": "document.download",
  "resource": {"type": "document", "id": "doc-91"},
  "policy": {"id": "document-access", "version": "2026-12-03.4"},
  "evaluation": "DENY",
  "enforcement": "DENY",
  "reasonCode": "TENANT_MISMATCH",
  "decisionLatencyMs": 12,
  "correlation": {"commandId": "cmd-901"},
  "result": {"outcome": "NOT_EXECUTED"}
}
```

Đây là **event hợp đồng minh họa**, chưa phải wire format của một công cụ observability cụ thể. Giá trị actor/tenant/resource phải lấy từ **verified source**, không từ request body hoặc header không đáng tin.

### 5.2. Trường cần và không cần

| Field | Tác dụng | Nguồn đáng tin |
| --- | --- | --- |
| `eventId/decisionId` | Dedupe/correlation từng evaluation | Emitter hoặc PDP/PEP theo contract |
| `requestId/traceId` | Nối access log, trace và business events | Ingress trusted hoặc generated mới |
| `occurredAt` | Thời điểm decision được ghi | Server clock được giám sát |
| `sourceService/pepId` | Biết nơi **cưỡng chế** | Workload runtime identity/config |
| `pdpId` | Xác định policy engine chịu trách nhiệm | Trusted client configuration |
| `actor/executor` | Ai yêu cầu và workload nào chạy | Verified session/job grant/workload identity |
| `tenantId` | Phạm vi security và reporting | Membership + resource owner |
| `action` | Function/operation cụ thể | Server-defined permission enum |
| `resource.type/id` | Resource bị kiểm | Server lookup/scoped identifier |
| `policy.id/version` | Decision dựa rule version nào | PDP signed/configured policy metadata |
| `evaluation` | Raw result của policy | PDP result đã xác thực |
| `enforcement` | PEP có thực thi chặn đúng không | PEP code path |
| `reasonCode` | Debug/phân loại không lộ policy nhạy cảm | Allowlisted, versioned reason codes |
| `decisionLatencyMs` | PDP health/availability | Measured instrumentation |
| `result.outcome` | Operation thực tế đã diễn ra? | Business execution/transaction status |

### 5.3. Chỉ ghi ít thông tin cần thiết

Thông thường **không** ghi:

- Raw `Authorization` header, access/refresh tokens, cookie, API keys, passwords.
- JWT đầy đủ hoặc `id_token` chỉ để “dễ xác minh sau”.
- Nội dung tài liệu/bảng thanh toán/file payload.
- Toàn bộ ACL/group membership hay policy rules nếu chứa thông tin nhạy cảm.
- Request body/query string chứa PII, signed URLs.
- Thuộc tính nhạy cảm người dùng không cần cho phép điều tra.

Một `reasonCode=TENANT_MISMATCH` và references đủ cho nhiều tình huống; không nhất thiết ghi toàn bộ cấu trúc nhóm, vai trò, risk features hoặc secrets đã được PDP xử lý.

## 6. AuthN context: actor phải có bằng chứng xác thực

### 6.1. Không tin user do caller tự khai

Phản ví dụ:

```ts
// KHÔNG AN TOÀN: actorId do HTTP header client gửi.
securityLogger.info({
  actorId: req.headers["x-user-id"],
  action: "document.download",
  decision: "DENY"
});
```

Client có thể tự đặt `X-User-Id: platform-admin`, làm log **quy kết sai**. Backend phải chỉ dùng verified principal từ authentication middleware hoặc trusted identity propagation đã chống spoofing.

### 6.2. Tách actor và executor cho job async

```text
actor/user        = user-17 (initiator)
approver          = manager-12 (nếu có)
executor/workload = export-worker-prod
jobId             = job-337
resource          = tenant-A/doc-91
action            = document.export
```

Log `actor=system` khiến người điều tra mất initiator. Log mỗi actor user cũng thiếu workload được cấp quyền nào đã xử lý. Nếu worker chạy muộn và grant đã hết hiệu lực, cần **decision tại execution**, không tự kế thừa ALLOW lúc enqueue.

### 6.3. Anonymous và unauthenticated requests

Khi xác thực thất bại, log có thể ghi:

```json
{
  "eventType": "authentication.rejected",
  "principalState": "UNVERIFIED",
  "actionAttempted": "document.download",
  "reasonCode": "INVALID_CREDENTIAL",
  "enforcement": "DENY"
}
```

Không suy actor từ một JWT đã parse nhưng **chưa verify signature, issuer, audience và expiry**. Có thể lưu một opaque fingerprint đã được thiết kế/đánh giá riêng nếu cần phát hiện credential abuse, nhưng không ghi nguyên bearer token.

## 7. Resource, tenant và action phải được ràng buộc chính xác

### 7.1. Một path ID không chứng minh resource owner

Request `/tenants/tenant-A/documents/doc-91` chứa `tenant-A` trong URL nhưng document thực có thể thuộc tenant B. Nếu log chỉ phản chiếu URL, hệ thống có thể ghi `tenantId=tenant-A` ngay cả khi đó là tài nguyên B.

Điểm kiểm quyền cần resolve **server-side resource identity/owner** và log được tách:

- `requestedTenantId` (input, nếu cần và an toàn);
- `verifiedActorTenantId` (từ session/grant);
- `resourceOwnerTenantId` (từ data source);
- `decisionResourceScope` (từ policy).

Không dùng requested tenant trong aggregation security như thể đã xác minh.

### 7.2. Function và resource authorization là hai lớp

Một actor có role cho `document.download` ở tenant A không tự có quyền trên mọi document ở tenant A. Log nên thể hiện decision scope:

```text
function-level: document.download = ALLOW
resource-level:  tenant-A/doc-91   = DENY (SHARE_REVOKED)
final PEP:      DENY
```

Nếu chỉ log function-level ALLOW, incident response có thể hiểu sai rằng download đã được cho phép. Hãy ghi **effective final decision** và liên kết sub-decisions khi cần.

### 7.3. Canonical action names

Sử dụng taxonomy có version như:

```text
document.read
document.download
document.export-bulk
document.share
document.delete
tenant.role.assign
security.audit.export
```

Không dùng một action chung `access` cho mọi việc. Tránh ghi tên endpoint ở UI làm permission vì các đường REST/GraphQL/queue/gRPC có thể cùng thực hiện một **domain action**.

## 8. Policy version, evaluation input và reason code

Một `DENY` hôm nay có thể là `ALLOW` hôm qua vì role, ACL, tài nguyên hoặc policy thay đổi. Log muốn hỗ trợ điều tra phải cho biết **quyết định dựa vào phiên bản nào**, nhưng tránh ghi bản sao mọi dữ liệu nhạy cảm PDP đã nhìn.

### 8.1. Những “version” khác nhau

| Version | Mục đích | Câu hỏi có thể trả lời |
| --- | --- | --- |
| `policyVersion` | Snapshot của rules/policy bundle | Rule set đã publish khi quyết định? |
| `policyEngineVersion` | Version của evaluator/runtime | Có bug/cách diễn giải khác? |
| `membershipVersion` | Phiên bản user/group membership | User có nhóm nào tại thời điểm kiểm? |
| `resourceVersion` | Version/ETag của document/order | Tài nguyên đã đổi sau quyết định? |
| `approvalVersion` | Phê duyệt hoặc delegated grant | Approval còn hiệu lực? |
| `schemaVersion` | Hợp đồng event log | Cần parse/verify theo định dạng nào? |
| `featureFlagVersion` | Rollout decision logic | Canary/staging dùng rules nào? |

Không phải mọi hệ thống đều có version cho mọi resource; chỉ ghi những giá trị **thực sự có nguồn đáng tin**. Không bịa `policyVersion="latest"` rồi coi nó đủ để tái hiện quyết định.

### 8.2. Policy version khác trạng thái thuộc tính

Một policy bundle có thể không đổi nhưng user bị remove khỏi group giữa hai request. Vậy log `policyVersion=42` **không đủ** để giải thích kết quả nếu không có cách đối chiếu membership/ACL snapshots hoặc versioned attribute references.

Nếu lưu snapshot attribute, phải đánh giá **PII/role exposure và retention**. Có thể dùng:

- Snapshot ID/version có thể truy lại trong nguồn bảo vệ.
- Digest của approved evaluation context theo canonical schema (không xem là anonymization).
- Safe set of evaluated flags, ví dụ `membershipValid=false`.
- Reference tới immutable approval/role-change events.

### 8.3. Reason codes được chuẩn hóa

Ví dụ taxonomy có version:

```text
POLICY_PERMIT
INSUFFICIENT_PERMISSION
TENANT_MISMATCH
RESOURCE_NOT_OWNED
SHARE_REVOKED
REQUIRES_STEP_UP_AUTH
MISSING_APPROVAL
AUTHENTICATED_PRINCIPAL_UNKNOWN_TO_TENANT
POLICY_NOT_APPLICABLE
POLICY_EVALUATION_TIMEOUT
POLICY_BUNDLE_INVALID
ATTRIBUTE_SOURCE_UNAVAILABLE
STALE_RESOURCE_VERSION
OBLIGATION_UNSATISFIED
WORKLOAD_IDENTITY_NOT_ALLOWED
JOB_GRANT_EXPIRED
```

Reason codes phải là **enum có hợp đồng**, không phải chuỗi exception chứa SQL, stack trace, raw policy predicates, secrets hoặc danh sách members. Có thể dùng nhóm công khai (`ACCESS_DENIED`) cho API response và reason chi tiết hơn trong audit sink đã phân quyền.

### 8.4. Nguyên nhân chính và nhiều điều kiện lỗi

Một user vừa không thuộc tenant vừa thiếu MFA. Engine có thể trả một reason chính theo thứ tự evaluation; điều đó **không chứng minh** mọi điều kiện khác đều hợp lệ. Log có thể thêm danh sách `failedConstraintCodes` đã được allowlist, nếu có bằng chứng và an toàn.

Không xây dashboard giả định **mọi DENY có đúng một nguyên nhân**. Cần hiểu decision semantics của PDP, deny-overrides/permit-overrides hoặc cách kết hợp policy thực tế.

## 9. Phân biệt “quyết định” với “việc quyền đã được thực thi”

### 9.1. Sơ đồ thời gian thực

```mermaid
sequenceDiagram
    participant U as User
    participant G as Gateway
    participant S as Documents API (PEP)
    participant P as PDP
    participant D as Documents DB
    participant L as Security Log Pipeline

    U->>G: GET /documents/doc-91/download
    G->>G: Verify identity
    G->>S: Forward verified context
    S->>P: Evaluate user-17, download, doc-91
    P-->>S: DENY + policyVersion + reason
    S->>L: DecisionEvent(DENY, ENFORCED_DENY)
    S-->>U: 403 / 404 per response policy
    Note over S,D: Không đọc nội dung file khi DENY
```

Ở luồng ALLOW, PEP vẫn có thể thất bại sau đó do I/O, transaction rollback, revoke hoặc data state change; khi ấy cần một **business outcome event riêng**.

### 9.2. Khuyến nghị event lifecycle

```text
request received
  -> authenticated principal known
  -> policy evaluation finished (PERMIT/DENY/...)
  -> enforcement applied (ALLOW/DENY)
  -> operation attempted (nếu ALLOW)
  -> business operation committed/failed/unknown
```

Không gửi `outcome=COMMITTED` ở bước `evaluation=PERMIT`. Không ghi `DENY` nhưng vẫn thực hiện operation do code tiếp tục.

### 9.3. Logging bị lỗi không được đổi quyết định

Một bug nguy hiểm:

```ts
// PHẢN VÍ DỤ: exception của logger làm mã đi nhầm vào allow path.
try {
  const decision = await pdp.evaluate(input);
  await logger.write(decision);
} catch {
  return executeSensitiveOperation();
}
```

**PDP failure** phải được phân loại riêng với **logger failure**; cả hai không được biến thành permission. Việc log lỗi có thể làm action dừng khi policy yêu cầu mandatory audit, nhưng **không bao giờ được làm DENY thành ALLOW**.

## 10. TOCTOU: đã ALLOW rồi nhưng quyền hoặc resource thay đổi

**Time-of-check to time-of-use (TOCTOU)** xảy ra khi trạng thái được kiểm lúc T0 không còn đúng lúc thực thi T1.

### 10.1. Ví dụ tài liệu bị thu hồi chia sẻ

```text
T0  user-17 có quyền download doc-91
T1  PDP trả PERMIT, resourceVersion=8
T2  owner revoke quyền share, resourceVersion=9
T3  API lấy bytes doc-91 không kiểm lại điều kiện
```

Log `PERMIT policyVersion=42` không đảm bảo download ở T3 hợp lệ. Cần:

- Bind decision với **resource version/grant version** và giới hạn TTL.
- Khi state nhạy cảm đổi, re-evaluate hoặc dùng conditional operation phù hợp.
- Với streaming/long-running operation, quyết định semantics revoke-in-flight.
- Ghi rõ `evaluationAt` và `executionAt`/outcome khác nhau.

### 10.2. Một access grant có thể được “đóng băng” hợp lệ?

Một job đã được phê duyệt có thể dùng **delegated capability ngắn hạn** để hoàn tất dù user đang offline, nếu policy nghiệp vụ cho phép. Khi ấy log phải ghi:

```text
actor=user-17
executor=export-worker-prod
authorizationMode=APPROVED_JOB_GRANT
grantId=grant-901
grantIssuer=job-service-prod
grantAudience=document-data-api-prod
grantExpiresAt=...
policyVersion=...
resourceScope=tenant-A/doc-91
```

Không dùng event ALLOW cũ như **capability vĩnh viễn**. Quy tắc thu hồi, trạng thái job và giới hạn quyền phải được thực thi riêng.

### 10.3. Log optimistic lock failure

Nếu operation từ chối do `expectedVersion=8` khác `actualVersion=9`, có thể ghi `reasonCode=STALE_RESOURCE_VERSION`. Chỉ ghi version references cần cho điều tra; không log toàn bộ document để “chứng minh” version.

### 10.4. PEP coverage là bằng chứng riêng

Một API route không gọi PDP vì bug sẽ **không có decision log**, nhưng việc thiếu log không tự báo lỗi nếu chẳng ai kiểm coverage. Cần route inventory, policy enforcement tests, access-log-to-decision reconciliation và alert khi có **business side effect không có quyết định phù hợp**.

## 11. Authorization caching và consistency

Một cache `can(user-17, doc-91, download)=true` tăng hiệu năng nhưng có thể làm quyền bị revoke **chậm có hiệu lực**. Logging phải giúp xác định request nào dùng **quyết định mới** và request nào dùng **cache**.

### 11.1. Cache metadata nên ghi

```json
{
  "eventType": "authorization.decision",
  "action": "document.download",
  "evaluation": "PERMIT",
  "enforcement": "ALLOW",
  "decisionSource": "CACHE",
  "cachedDecisionId": "dec-7134",
  "cacheAgeMs": 3100,
  "policyVersion": "2026-12-03.4",
  "membershipVersion": 91,
  "resourceVersion": 8
}
```

Đây là thông tin tham khảo; **không lưu raw token hoặc policy input đầy đủ** trong cache event. Policy cache key cần phân biệt verified principal, tenant, action, resource, relevant attributes và version.

### 11.2. Cache hit không phải quyền độc lập

Nếu kiểm cache trước khi resolve resource tenant/ACL, một key chỉ theo `docId` có thể trả `ALLOW` từ user A cho user B. Log có thể ghi `decisionSource=CACHE` nhưng lỗi bảo mật vẫn xảy ra. Cần **correct cache scope** và invalidation/revocation semantics.

### 11.3. TTL không là bảo đảm revoke tức thì

Một `cacheTtl=60s` nghĩa là quyết định có thể cũ tới giới hạn được thiết kế, trừ khi có invalidation chắc chắn. Với actions nhạy cảm như export-bulk/admin grant, có thể cần re-evaluation hoặc authoritative data lookup thay vì cache rộng.

### 11.4. Policy version trên nhiều nodes

Khi rollout, node A dùng policy v41, node B dùng v42. Cùng actor/action/resource có thể nhận kết quả khác. Log version + deployment/feature flag giúp phát hiện **policy drift**; không chỉ xem tổng tỷ lệ DENY.

## 12. Hệ thống nhiều service và identity propagation

### 12.1. Một request có thể có nhiều PEP

```text
Browser
  -> Gateway PEP:       action = api.documents.invoke, ALLOW
  -> Documents API PEP: action = document.download, ALLOW
  -> Storage Service:   action = object.read, ALLOW
  -> Download Gateway:  action = signed-url.issue, ALLOW
```

Một downstream DENY không mâu thuẫn việc Gateway đã ALLOW: chúng kiểm **các chính sách khác nhau**. Điều cần phát hiện là **downstream đã cho phép hành động vượt resource scope** hoặc thiếu decision/enforcement.

### 12.2. User identity đi qua service boundary thế nào?

Gateway có thể truyền claims trong một **trusted context**, token có audience phù hợp hoặc một service-to-service request đã ký; backend xác minh nguồn và không tin headers client tự khai như `X-Verified-User`.

Log cần phân biệt:

- End-user actor (principal khởi tạo).
- Service caller/executor (workload identity từ mTLS/token).
- Delegation source/grant (nếu có).
- Data resource owner tenant.

Một mTLS certificate xác nhận workload peer **không tự cấp** mọi hành động trên mọi tenant.

### 12.3. Trace context không tự là bảo mật

W3C trace context như `traceparent` chủ yếu phục vụ correlation. Nếu client tự chọn `traceId` hoặc gắn `baggage` tùy ý, không được coi thông tin đó là actor, tenant, role hay proof.

Tại ingress:

1. Validate trace context format và giới hạn chiều dài.
2. Có thể tạo trace ID mới và link tới external trace theo policy.
3. Không chấp nhận privileged metadata từ client baggage.
4. Giới hạn high-cardinality baggage/labels và dữ liệu riêng tư.
5. Đảm bảo logs tương ứng **server-verified principal** dù client cố spoof tracing headers.

### 12.4. Missing PEP logs trong microservice

Nếu Gateway ghi `ALLOW` còn Worker không phát bất kỳ event nào khi thực thi job, hệ thống có thể bỏ qua một **lỗ hổng execution-time authorization**. Dùng service inventory và **negative integration tests** để xác định từng ingress/call path cần PEP và emit event.

## 13. Asynchronous jobs, queues và callback workflows

### 13.1. Hai thời điểm cần kiểm quyền

Một user khởi tạo report lúc T0, worker xử lý lúc T1. Phân biệt:

| Thời điểm | Quyết định | Event nên ghi |
| --- | --- | --- |
| Request/enqueue T0 | Có quyền yêu cầu job? | `report.generate REQUEST_ALLOW/DENY` |
| Execution T1 | Workload/job grant được dùng tài nguyên? | `document.read-for-report ALLOW/DENY` |
| Provider/downstream T2 | Có quyền gửi dữ liệu sang provider? | `provider.submit-data ALLOW/DENY` |
| Download T3 | Người nhận có quyền xem output? | `report.download ALLOW/DENY` |

Không gộp cả bốn vào một `"report allowed"`. Đặc biệt nếu approval/user membership thay đổi, các quyết định sau có semantics riêng.

### 13.2. Queue event chứa actor tự khai chưa đủ

```json
{
  "eventType": "report.generate",
  "jobId": "job-901",
  "actorId": "admin",
  "tenantId": "tenant-A",
  "isApproved": true
}
```

Đây chỉ là input từ message; worker phải xác minh producer/workload identity và job/grant trong nguồn có thẩm quyền. Nếu không, attacker có quyền publish vào topic có thể tạo report ngoài quyền rồi khiến log **gán nhầm actor**.

### 13.3. Retry và dedup của event logs

Một job có thể được delivery ba lần bởi broker. Mỗi attempt có `attemptId`; business command có `commandId` ổn định. Log:

```text
commandId=cmd-901
jobId=job-901
attemptId=attempt-1 -> AUTHZ_ALLOW, EXECUTION_TIMEOUT
attemptId=attempt-2 -> AUTHZ_ALLOW, EXECUTION_SUCCEEDED
attemptId=attempt-3 -> DUPLICATE_REJECTED / NO_NEW_EFFECT
```

Không tự đếm ba authorization attempts thành ba business effects. Audit giúp điều tra **attempt count vs actual outcomes**.

### 13.4. Webhooks và event signatures

Một webhook đến qua HTTPS có thể được gửi bởi bất kỳ bên nào nếu endpoint public. Nếu dùng webhook message để cấp quyền/cập nhật trạng thái, cần verify provider signature/MAC, timestamp/replay ID theo contract; log **signature verification result** và action decisions **không log raw signing secret**.

## 14. Phân biệt authorization error với hệ thống không khả dụng

### 14.1. PDP outage có thể gây DENY hàng loạt

Nếu PDP timeout, fail securely thường khiến PEP từ chối hành động nhạy cảm. Nhưng nếu mọi lỗi được ghi `INSUFFICIENT_PERMISSION`, đội vận hành sẽ tưởng roles sai rồi **nới quyền** thay vì sửa PDP.

Ví dụ phân biệt:

```json
{
  "eventType": "authorization.decision",
  "evaluation": "INDETERMINATE",
  "enforcement": "DENY",
  "reasonCode": "POLICY_EVALUATION_TIMEOUT",
  "sourceService": "documents-api-prod",
  "pdpId": "central-policy-v2",
  "decisionLatencyMs": 500,
  "outcome": "NOT_EXECUTED"
}
```

### 14.2. Alert theo nguyên nhân

| Tình huống | Tín hiệu đáng báo động | Phản ứng phù hợp |
| --- | --- | --- |
| DENY do sai tenant tăng | Tỷ lệ `TENANT_MISMATCH` từ nhiều actors/resources | Tìm probing/cross-tenant attempts |
| DENY sau policy rollout | Version v43 có deny spike so v42 | Review rollout, regression tests |
| `INDETERMINATE` tăng | Timeouts/attribute lookup errors | Kiểm PDP/PIP health, fail-secure |
| ALLOW cho admin action tăng bất thường | Privilege changes ngoài lịch/phê duyệt | Security review và business state |
| Same resource bị thử nhiều lần | Brute force/ID enumeration pattern | Rate limit/abuse detection + authz tests |
| ALLOW nhưng downstream `403` tăng | Propagation mismatch/policy drift | Kiểm workload grants và scope |
| Business effect không có PEP event | Logging/authorization bypass | Security incident/coverage investigation |
| `DENY` nhưng operation commit | Enforcement violation | Urgent containment/investigation |

Không tự suy mọi DENY là tấn công. User hợp lệ có thể gặp tài nguyên hết share hoặc policy mới; cần so với usage patterns, resource context và SLO.

### 14.3. Tính sẵn sàng cũng là yêu cầu bảo mật

Nếu audit/log collector lỗi làm tất cả requests bị deny, có thể dẫn đến outage. Cần phân loại **mandatory security audit** và **diagnostic telemetry**:

- Diagnostic logs/traces có thể có queue/backpressure/drop có kiểm soát theo policy.
- Mandatory security decisions/events có thể cần durable outbox, reserved capacity, strict receipt hoặc fail-secure cho hành động rủi ro cao.
- Không nhận log sink lỗi như lý do để cho ALLOW mới mà không có policy.

**Logging failure policy cần được quyết định theo threat model**, không hard-code `catch { allow(); }`.

## 15. TypeScript: enforce trước, log decision đúng ngữ cảnh

Đoạn code sau là **pseudocode TypeScript có kiểu**, minh họa cách tách verified principal, PDP evaluation, enforcement và audit emitter. Không phải thư viện đầy đủ để copy chạy ngay.

### 15.1. Type contract của authorization

```ts
type VerifiedPrincipal = Readonly<{
  kind: "user" | "workload";
  subjectId: string;
  tenantId: string;
  authMethod: "session" | "oauth" | "mtls-workload";
}>;

type ResourceRef = Readonly<{
  kind: "document";
  id: string;
  ownerTenantId: string;
  version: number;
}>;

type AuthzAction =
  | "document.read"
  | "document.download"
  | "document.export-bulk"
  | "document.share";

type PdpEvaluation =
  | "PERMIT"
  | "DENY"
  | "NOT_APPLICABLE"
  | "INDETERMINATE";

type PdpResult = Readonly<{
  decisionId: string;
  evaluation: PdpEvaluation;
  reasonCode: string;     // validated allowlisted enum in production
  policyId: string;
  policyVersion: string;
  requiredObligations: readonly string[];
}>;

type EnforcementResult = Readonly<{
  action: AuthzAction;
  resource: ResourceRef;
  decision: PdpResult;
  enforced: "ALLOW" | "DENY";
  decisionLatencyMs: number;
}>;
```

**Lưu ý:** `authMethod` là metadata đến từ authentication middleware đã kiểm chứng; không lấy từ query/body hoặc JWT chỉ mới parse. Trong production, dùng type/constructor bảo vệ để code nhận verified context, nhưng **TypeScript type không thay runtime validation**.

### 15.2. Hàm quyết định và log

```ts
async function enforceDocumentAccess(args: {
  principal: VerifiedPrincipal;
  resource: ResourceRef;
  action: AuthzAction;
  requestId: string;
}): Promise<EnforcementResult> {
  const start = performance.now();

  // PDP không phải nguồn tin duy nhất; phải kiểm response provenance,
  // policy/version và identity của endpoint PDP theo deployment.
  let decision: PdpResult;
  try {
    decision = await policyClient.evaluate({
      subject: args.principal,
      resource: args.resource,
      action: args.action
    });
  } catch {
    // Chuyển lỗi PDP sang INDETERMINATE; không giả là ALLOW.
    decision = {
      decisionId: newDecisionId(),
      evaluation: "INDETERMINATE",
      reasonCode: "POLICY_EVALUATION_UNAVAILABLE",
      policyId: "document-access",
      policyVersion: "UNKNOWN",
      requiredObligations: []
    };
  }

  const obligationsSatisfied =
    decision.evaluation === "PERMIT" &&
    await obligationsVerifier.verifyBounded(
      args.principal,
      args.resource,
      decision.requiredObligations
    ).catch(() => false);

  const enforced =
    decision.evaluation === "PERMIT" && obligationsSatisfied
      ? "ALLOW"
      : "DENY";

  const result: EnforcementResult = {
    action: args.action,
    resource: args.resource,
    decision,
    enforced,
    decisionLatencyMs: Math.max(0, performance.now() - start)
  };

  await mandatorySecurityAudit.recordDecision({
    requestId: args.requestId,
    principal: args.principal,
    result
  });

  if (enforced !== "ALLOW") {
    throw new AuthorizationDeniedError(
      safePublicErrorCode(decision, obligationsSatisfied)
    );
  }
  return result;
}
```

### 15.3. Giới hạn của ví dụ

1. `mandatorySecurityAudit.recordDecision()` cần có **failure policy** rõ. Nếu trả lỗi, caller không được tự chạy tiếp side effect nhạy cảm trong catch. Nếu dùng durable outbox, implementation cần transaction/receipt semantics tương ứng.
2. `obligationsVerifier` được gọi khi `PERMIT`; một obligation không đạt thì **final enforcement DENY**. Event schema cần ghi thêm `OBLIGATION_UNSATISFIED` nếu đây là nguyên nhân chặn thật, thay vì chỉ giữ `POLICY_PERMIT`.
3. `policyClient.evaluate()` có thể trả dữ liệu sai định dạng; production phải validate **PDP response schema, signed/trusted transport, enum và policy identity**, không tin object bất kỳ.
4. Tính `decisionLatencyMs` trong ví dụ gồm cả obligation check; nếu cần đo riêng PDP latency, đặt các mốc timing riêng.
5. `requestId` phải được sinh/chuẩn hóa ở trusted ingress, không coi raw client header là bằng chứng.
6. Resource lookup/version phải được **ràng buộc với operation**; không để TOCTOU giữa `enforceDocumentAccess` và đọc/ghi dữ liệu.
7. Đây là ví dụ về **authorization + logging**; còn cần retry, timeout, request-size limits, data validation và exception mapping ở tầng HTTP.

### 15.4. Gọi tại service sở hữu tài nguyên

```ts
async function downloadDocument(
  req: AuthenticatedRequest
): Promise<DownloadResult> {
  const principal = req.verifiedPrincipal;
  const document = await documentRepo.findScoped(
    req.params.documentId,
    principal.tenantId
  );

  if (!document) {
    // Không tiết lộ resource thuộc tenant nào ra response/log công khai.
    await authzAudit.recordResourceResolutionDenied({
      principal,
      action: "document.download",
      requestedResourceType: "document",
      requestId: req.trustedRequestId,
      reasonCode: "RESOURCE_NOT_VISIBLE"
    });
    throw new NotFoundError();
  }

  const authz = await enforceDocumentAccess({
    principal,
    resource: {
      kind: "document",
      id: document.id,
      ownerTenantId: document.ownerTenantId,
      version: document.version
    },
    action: "document.download",
    requestId: req.trustedRequestId
  });

  // Phải xác nhận decision vẫn áp dụng lên resource/version hiện hành
  // theo DB/transaction/conditional-read contract.
  const output = await documentStorage.readIfVersionAuthorized({
    documentId: document.id,
    expectedVersion: authz.resource.version,
    principal
  });

  await businessAudit.recordOutcomeBounded({
    commandType: "document.download",
    documentId: document.id,
    actorId: principal.subjectId,
    outcome: "DELIVERED_TO_HTTP_HANDLER",
    requestId: req.trustedRequestId
  });
  return output;
}
```

**Không diễn giải `DELIVERED_TO_HTTP_HANDLER` là người dùng đã nhận hết bytes**. Một streaming response có thể bị ngắt; muốn ghi download completion phải có tiêu chí network/output riêng. Khi `documentRepo.findScoped` trả null, có thể không biết là resource không tồn tại hay sai quyền; log `RESOURCE_NOT_VISIBLE` thay vì tự đoán `TENANT_MISMATCH`.

### 15.5. Không để logger tự chứa logic cấp quyền

```ts
// PHẢN VÍ DỤ: kiểm quyền chỉ để ghi log, sau đó vẫn thực thi.
const canRead = await policyClient.canRead(user, document);
logger.info({ canRead });
return storage.read(document.id); // Không enforce canRead!
```

Lệnh gọi quyết định phải được **cưỡng chế** hoặc đi qua một API thống nhất trả dữ liệu chỉ khi đủ quyền; log chỉ phản ánh kết quả. Điều này cần được kiểm bằng negative tests, không suy từ sự có mặt của `logger.info`.

## 16. Audit log chính xác dưới lỗi, retry và concurrency

### 16.1. Event ID vs decision ID vs request ID

| ID | Identity của | Khi retry |
| --- | --- | --- |
| `requestId` | Một HTTP/request attempt | Có thể thay đổi giữa attempts |
| `traceId` | Một distributed trace | Có thể chung trong một trace, không tự tin cậy |
| `decisionId` | Một evaluation instance/result | New decision khi re-evaluate; cached decision có source ref |
| `eventId` | Một logical emitted log event | Giữ ổn định khi publisher retry cùng event |
| `commandId` | Một business intent | Có thể giữ ổn định xuyên HTTP retries |
| `jobId` | Một async job | Giữ qua worker redelivery |
| `attemptId` | Một lần xử lý job/consumer | Mới cho từng attempt |

Không dùng một `traceId` từ client làm khóa dedup toàn bộ audit: attacker có thể gửi lại trace ID và làm **mất event thật** nếu collector bỏ những events cùng trace.

### 16.2. At-least-once delivery của log

Một audit emitter gửi event, collector ghi thành công nhưng ACK mất. Emitter retry. Nếu dùng `eventId` ổn định cho **chính một event**, collector có thể dedup trong verified producer namespace.

```text
same verified producer + same eventId + same digest
  → duplicate delivery, không tạo event logic mới

same verified producer + same eventId + different digest
  → INTEGRITY/PROTOCOL CONFLICT, alert
```

Không bỏ mọi events cùng action/resource/timestamp; hai lần deny thật có thể cùng xuất hiện trong một mili giây.

### 16.3. Multiple policy checks cùng request

Một request có ba policy checks (`function.read`, `document.read`, `share.valid`) có thể có ba `decisionId`. Để audit dễ hiểu:

- Phân biệt `checkType`, `action` và `resource`.
- Ghi **final enforcement** liên kết các sub-decisions nếu cần.
- Không nhân đôi số requests trên dashboard bằng cách đếm mọi PDP call.
- Với batch checks, ghi count, scoped outcome và per-item details ở nguồn phù hợp để điều tra.

### 16.4. Sự kiện sau side effect

Nếu DB commit nhưng emitter crash trước khi ghi event, access log có thể không đủ. Với những business actions yêu cầu audit chắc chắn, dùng **transactional outbox** cùng business change hoặc cơ chế receipt/protocol phù hợp.

### 16.5. Không gộp outcome với quyết định

`authorization.decision (PERMIT)` và `business.document.deleted (COMMITTED)` là hai sự kiện khác nhau, thường từ hai thời điểm. Tương quan theo `commandId` hoặc `decisionId`; không tự sửa event PERMIT thành COMMITTED rồi phá **append-only audit history**.

## 17. Structured logs, OpenTelemetry và quy ước tên trường

Structured logs giúp truy vấn thống nhất giữa services và giảm khả năng parser phải đoán chuỗi văn bản.

### 17.1. Chọn JSON schema có version

```json
{
  "timestamp": "2026-12-03T04:00:04.320Z",
  "severity": "WARN",
  "eventType": "authorization.decision",
  "schemaVersion": 1,
  "serviceName": "documents-api",
  "serviceEnvironment": "prod",
  "actorKind": "user",
  "action": "document.download",
  "resourceKind": "document",
  "evaluation": "DENY",
  "enforcement": "DENY",
  "reasonCode": "INSUFFICIENT_PERMISSION",
  "policyVersion": "2026-12-03.4",
  "decisionLatencyMs": 12
}
```

Trong production có thể thêm event IDs, tenant/resource references tùy **retention/privacy**. Severity `WARN` trong ví dụ là một lựa chọn, không phải chuẩn bắt buộc; một DENY hợp lệ có thể phổ biến và không nên tạo hàng triệu cảnh báo WARN.

### 17.2. Logs, spans, metrics là ba góc nhìn

| Tín hiệu | Nên chứa | Không nên chứa |
| --- | --- | --- |
| **Log event** | Decision/enforcement/reason/policy IDs, correlation | Raw token, full policy input, document body |
| **Trace span** | `authorization.evaluate` duration, status, safe attributes | Credentials, actor PII trong mọi span |
| **Metric** | Decision counts by action/evaluation/reason family, latency histogram | userId, eventId, requestId, resourceId làm labels |

OpenTelemetry cung cấp data model và các conventions có thể tiến hóa theo version. **Không giả định các attribute names minh họa trong bài là official stable semantic conventions**; định nghĩa schema nội bộ và map sang instrumentation/library thực dùng với review.

### 17.3. Instrumentation pattern

```text
Span: authorization.evaluate
  attr: authz.action = "document.download"
  attr: authz.policy_id = "document-access"
  attr: authz.evaluation = "DENY"
  attr: authz.reason_family = "RESOURCE_SCOPE"
  attr: authz.pdp_latency_ms = 12

Metric: authorization_decisions_total{
  service="documents-api",
  action="document.download",
  evaluation="DENY",
  reason_family="RESOURCE_SCOPE"
}
```

Đây là **cú pháp minh họa**, không phải tên trường bắt buộc hay một SDK hợp lệ. Các giá trị label nên từ **tập enum có cardinality giới hạn** và phù hợp privacy policy.

### 17.4. Không gửi raw actor IDs vào metric labels

Với một triệu users, label `userId` tạo một triệu time series; hệ thống metrics có thể quá tải và lộ metadata nhạy cảm. Lưu actor/resource references vào audit log được phân quyền; metrics dùng service, action, result, reason family, environment và tier đã chuẩn hóa.

### 17.5. Khi hệ thống tracing chỉ sample một số requests

Một trace bị drop không nên kéo theo **mất mandatory authorization audit event**. Có thể liên kết theo trace ID khi trace còn tồn tại; absence of trace **không được xem là absence of decision**.

## 18. Sampling và retention: điều gì phải luôn ghi?

### 18.1. Không phải mọi event cùng mức rủi ro

| Loại decision | Ví dụ | Chính sách gợi ý |
| --- | --- | --- |
| Privilege change | `tenant.role.assign ALLOW` | Mandatory audit có độ bền cao |
| Bulk sensitive export | `document.export-bulk ALLOW` | Mandatory + outcome correlation |
| Security config/secret use | `kms.key.use`, policy change | Mandatory theo threat model |
| Repeated malicious DENY | Hàng nghìn probes trên một path | Bounded security event pipeline + counters, không âm thầm mất coverage đã cam kết |
| High-volume read ALLOW | Xem các document thường | Sampling/aggregation có chủ đích nếu policy cho phép |
| PDP diagnostic detail | Evaluation trace hoặc rule explanation | Chỉ trong môi trường/phiên điều tra được kiểm soát |
| Admin DENY | `audit.export DENY` | Giữ mức bảo vệ cao vì có tín hiệu privilege probing |

Không dùng cùng sampling rate cho mọi event. Tần suất và retention phải được quyết định theo **nguy cơ, quy định và năng lực lưu trữ**.

### 18.2. Sampling có thể tạo khoảng mù

Nếu chọn ngẫu nhiên 1% ALLOW events, không thể dùng tập đó để kết luận **mọi lần tải dữ liệu** đều được audit. Cần ghi rõ:

- **Coverage đã cam kết**: loại events mandatory nào 100%?
- **Sampling decision** ở nguồn đáng tin hay telemetry backend?
- **Aggregation** có loss of detail nào?
- **When to unsample**: sự cố, policy change, suspicious patterns (theo policy)?
- **Storage retention** có giữ đủ để điều tra trong cửa sổ mong muốn?

Không tăng sampling đến 100% bằng cách ghi raw PII/tokens; **giữ nội dung tối thiểu** vẫn cần.

### 18.3. Log flood và availability

Attacker gửi 100.000 requests DENY để gây log storage flood. Cần:

1. Bounded input/event size.
2. Rate/volume controls ở anonymous edge.
3. Partitioned ingestion quota cho classes mandatory.
4. Durable queue/backpressure và retention.
5. Metrics/aggregates cho high-volume repeated failures theo policy.
6. Health/sequence/drop counters và alert khi mất coverage.

**Không để logger thiếu capacity trở thành đường fail-open** cho privileged actions. Nếu không thể ghi mandatory event, cần failure behavior rõ theo risk tier.

## 19. Privacy-by-design cho authorization observability

### 19.1. Log càng nhiều không đồng nghĩa càng an toàn

Một policy evaluation có thể dùng nhóm, địa chỉ, device posture, vị trí, risk score hoặc thông tin nhạy cảm khác. Không nên sao chép toàn bộ **policy evaluation input** vào log cho mọi request.

Thay vào đó:

- Log **effective decision** và safe reason codes.
- Log references/versions thay raw attributes.
- Chỉ giữ per-resource ID khi cần điều tra và access control tương xứng.
- Tách security audit (retention dài theo policy) khỏi debug traces (retention ngắn hơn).
- Gắn classification cho event fields và áp dụng schema allowlist.

### 19.2. Tránh log raw JWT, ngay cả khi “đã mã hóa đường truyền”

Bearer token đi qua HTTPS nhưng nếu nằm trong logs/APM, những người đọc log có thể dùng nó để giả danh trong thời hạn hiệu lực. **TLS bảo vệ hop**, không bảo vệ plaintext đã được log.

Nếu cần correlation cho token, cân nhắc một **non-reversible, keyed fingerprint** do security design phê duyệt và có rotation/retention phù hợp; không coi hash đơn giản của dữ liệu miền nhỏ là ẩn danh hoàn toàn. Không dùng fingerprint như authorization credential.

### 19.3. Có nên log actor ID và resource ID?

Có thể cần cho điều tra BOLA, nhưng thông tin đó vẫn có thể là **dữ liệu cá nhân hoặc nhạy cảm nội bộ**. Một số môi trường có thể:

- Lưu opaque IDs kèm quyền đọc giới hạn.
- Truy vấn theo tenant/case qua hệ thống phân quyền.
- Redact ở dashboard công khai.
- Chỉ cho security analyst dùng khả năng resolve tới identity thật.
- Áp dụng retention và deletion/erasure workflow theo policy đã được đánh giá.

Không giả định pseudonymous ID luôn đủ để coi log không chứa dữ liệu cá nhân.

### 19.4. Không ghi cả policy rule tree

Một reason là `ROLE_MISSING` thường đủ để debug. Nếu log toàn bộ policy predicates, nội bộ roles, protected resources và risk inputs, kẻ có quyền log-read có thể suy ngược cơ chế phòng vệ. Khi cần detailed evaluation trace, cung cấp qua **authorized debugging session** với TTL và audit truy cập.

### 19.5. Secret detection tại source

Hãy dùng schema allowlist để emitter chỉ nhận các field được phê duyệt. Tránh generic `logger.info({...req})`. Bổ sung test scan output từ fixture chứa:

```text
Authorization: Bearer secret-test-token
Cookie: session=secret-test-cookie
https://download.example.invalid/file?token=secret-signed-url
```

Đảm bảo những giá trị trên **không xuất hiện** trong audit event/trace/metrics; tránh in chính secrets vào CI logs khi test thất bại.

## 20. Chống giả mạo và sửa/xóa decision log

Nếu caller có thể tạo event `ALLOW` tùy ý, hoặc service RCE có quyền xóa mọi log của chính mình, việc điều tra sẽ bị yếu đi.

### 20.1. Least privilege cho log pipeline

```text
documents-api-prod:
  -> can submit approved authorization events
  -> cannot UPDATE/DELETE sealed audit history
  -> cannot modify security retention/IAM/signing key policy

audit-collector:
  -> verifies producer workload identity
  -> validates event schema and bounded size
  -> appends to protected store

security-verifier:
  -> read/verify protected events/checkpoints
  -> cannot rewrite history
```

### 20.2. Audit event và tamper evidence

Protected audit có thể dùng **append-only store, WORM retention, hash chain, signed checkpoints và external anchor** theo rủi ro. Chúng giúp phát hiện sửa/xóa/rollback **sau khi event đã được nhận và seal**, nhưng không tự chứng minh application đã tạo đủ mọi event.

Để phát hiện thiếu quyết định:

- Đối chiếu **access requests và business operations** với expected PEP events.
- Kiểm route/handler coverage, including GraphQL/queue/CLI paths.
- Giám sát producer heartbeats, sequence gaps và audit outbox lag.
- So control-plane logs/policy changes với authorization events.
- Test **DENY** không side effect và **ALLOW** được bảo vệ từ điểm thực thi thật.

### 20.3. Không tin trace export như sealed audit

Tracing backend có thể sample/drop traces hoặc thay retention. Nếu cần chứng cứ không thể sửa tùy tiện, hãy đưa **mandatory decision events** tới một audit sink có retention/integrity controls, rồi dùng trace để điều tra sâu thêm. Không tuyên bố trace 100% là audit bất biến khi hạ tầng không bảo đảm.

### 20.4. Quyền đọc log cũng cần audit

Vì authz logs có thể cho biết actor/tenant/resource và policy failures, người truy vấn hoặc export logs nên có `security.audit.read/export` permission, pagination/cost controls, approval khi cần và **audit access to evidence**. Một tenant admin không mặc nhiên được xem logs của toàn platform.

## 21. Lưu trữ decision events để điều tra mà không mở quyền sửa

Một thiết kế điển hình tách **event ingestion**, **protected archive**, **query index** và **security analytics**.

```mermaid
flowchart TB
    API["Business PEP / AuthN boundary"]
    OUT[("Mandatory audit outbox")]
    PUB["Authenticated publisher"]
    COL["Security collector<br/>schema + provenance + dedup"]
    ARCH[("Protected audit archive<br/>append / WORM if needed")]
    IDX[("Search index / data warehouse<br/>derived projection")]
    VERIFIED["Read-only verifier<br/>check integrity + coverage"]
    ALERT["Security alerts"]
    DASH["Authorized investigation UI"]

    API -->|"Commit audit intent"| OUT
    OUT --> PUB
    PUB --> COL
    COL --> ARCH
    ARCH --> IDX
    ARCH --> VERIFIED
    IDX --> DASH
    VERIFIED -. "Mismatch / gaps" .-> ALERT
    IDX -. "Behavioral detections" .-> ALERT
```

### 21.1. Search index không nhất thiết là nguồn chứng cứ

Index có thể bị rebuild, document mappings có thể đổi, dữ liệu có thể được materialize theo projection. Khi cần chứng minh một event tồn tại và không bị sửa, phải truy từ **protected archive và integrity evidence** thay vì chỉ tin một dòng trong dashboard.

### 21.2. Có cần relational table?

Relational database có thể lưu quyết định với indexes/partitioning tốt. Nhưng cần:

- Quyền **append** cho service/collector, không để business role `UPDATE/DELETE` đã seal.
- Dedupe theo verified producer + event identity.
- Retention/partition cleanup theo policy có owner; không tự xóa evidence mandatory.
- Index cho `occurredAt, service, action, enforcement, reason family` và các trường cần điều tra.
- **Query rate/row limits**, tenant filter và phân quyền audit readers.
- Bản sao/anchor độc lập nếu threat model gồm DB administrator sửa history.

### 21.3. SQL schema minh họa

```sql
CREATE TABLE security_authorization_events (
  event_id             text PRIMARY KEY,
  schema_version       integer NOT NULL,
  source_service       text NOT NULL,
  pep_id               text NOT NULL,
  decision_id          text NOT NULL,
  occurred_at          timestamptz NOT NULL,
  received_at          timestamptz NOT NULL DEFAULT now(),
  actor_kind           text,
  actor_ref            text,
  executor_ref         text NOT NULL,
  tenant_ref           text,
  action               text NOT NULL,
  resource_kind        text NOT NULL,
  resource_ref         text,
  policy_id            text,
  policy_version       text,
  evaluation           text NOT NULL,
  enforcement          text NOT NULL,
  reason_code          text NOT NULL,
  request_id           text,
  command_id           text,
  decision_latency_ms  integer CHECK (decision_latency_ms >= 0),
  event_digest         bytea NOT NULL
);

CREATE INDEX authz_events_action_time_idx
  ON security_authorization_events (action, occurred_at DESC);

CREATE INDEX authz_events_tenant_time_idx
  ON security_authorization_events (tenant_ref, occurred_at DESC);

CREATE INDEX authz_events_enforcement_time_idx
  ON security_authorization_events (enforcement, occurred_at DESC);
```

**Giới hạn của ví dụ:** Đây là schema **đơn giản**, không có đầy đủ CHECK enums, producer namespace, partition policy, row-level access, confidential field protection hay signature/verification. `event_id` chỉ được xem unique toàn cục nếu generator/protocol bảo đảm; nhiều producer có thể cần composite identity. DDL không tự áp đặt append-only hoặc WORM.

### 21.4. Tách writer và reader

```sql
-- Ví dụ policy cho dedicated audit roles, giả định roles đã được tạo.
REVOKE ALL ON security_authorization_events FROM PUBLIC;
GRANT INSERT ON security_authorization_events TO audit_ingest_writer;
GRANT SELECT ON security_authorization_events TO audit_verifier_reader;
```

Ngoài lệnh trên, kiểm **schema privileges, existing grants, table ownership, role inheritance, views, triggers, superuser/admin và CI migration privileges**. Nếu application vẫn là owner của bảng thì GRANT riêng lẻ không đủ bảo vệ chống RCE.

### 21.5. Export điều tra là một tác vụ nhạy cảm

Một export `all denied decisions last 30 days` có thể cho biết identifiers/tenant activity. Cần **purpose/case, approval, max rows, output policy, access audit và retention**, không để người dùng bất kỳ tự export toàn bộ log vì chức năng chỉ đọc.

## 22. Truy vấn an toàn để phát hiện bất thường

Các truy vấn bên dưới minh họa phân tích một kho sự kiện theo schema mục 21. Chỉ chạy trong **môi trường dữ liệu đã được phép xem**, không sao chép raw actor/resource identifiers sang một dashboard công khai.

### 22.1. Xu hướng DENY theo action và reason

```sql
SELECT
    action,
    reason_code,
    date_trunc('hour', occurred_at) AS hour_bucket,
    count(*) AS denied_events
FROM security_authorization_events
WHERE enforcement = 'DENY'
  AND occurred_at >= :from_timestamp
  AND occurred_at < :to_timestamp
GROUP BY action, reason_code, date_trunc('hour', occurred_at)
ORDER BY hour_bucket DESC, denied_events DESC
LIMIT 500;
```

**Ý nghĩa:** Một spike `TENANT_MISMATCH` có thể chỉ cross-tenant probing hoặc client bug; cần xác minh nguồn, traffic baseline và các ALLOW liên quan. Một spike `POLICY_EVALUATION_TIMEOUT` thường cho thấy vấn đề vận hành PDP/PIP.

### 22.2. Phát hiện nhiều DENY trên cùng actor/action

```sql
SELECT
    actor_ref,
    action,
    count(*) AS denied_count
FROM security_authorization_events
WHERE enforcement = 'DENY'
  AND actor_ref IS NOT NULL
  AND occurred_at >= :window_start
  AND occurred_at < :window_end
GROUP BY actor_ref, action
HAVING count(*) >= :threshold
ORDER BY denied_count DESC
LIMIT 100;
```

**Lưu ý:** Ngưỡng chỉ là **detection heuristic**, không chứng minh malicious intent. Repeated DENY có thể do tích hợp lỗi hoặc user gặp permission mới. Actor IDs có thể là dữ liệu nhạy cảm; kết quả chỉ hiển thị trong công cụ phân quyền và có audit.

### 22.3. So sánh rollout policy versions

```sql
SELECT
    policy_version,
    action,
    evaluation,
    count(*) AS decisions
FROM security_authorization_events
WHERE policy_id = 'document-access'
  AND occurred_at >= :rollout_start
  AND occurred_at < :rollout_end
GROUP BY policy_version, action, evaluation
ORDER BY policy_version, action, evaluation;
```

Thấy số DENY cao hơn ở v43 chưa đủ kết luận regression nếu v43 phục vụ nhóm users khác hoặc traffic volume khác. Cần **traffic cohort/feature flags và authorized samples**, tránh dùng toàn bộ dữ liệu production làm experiment không kiểm soát.

### 22.4. Correlation đến business outcome

Một truy vấn tìm `PERMIT` nhưng thao tác lại thất bại cần join với business event theo `commandId` hoặc `requestId`; nhưng thiếu outcome row có thể do **async lag**, sampling hoặc dropped event. Hãy phân loại `UNCONFIRMED` thay vì tự gán `FAIL`.

Ngược lại, side effect được commit **không có PEP event** trong cửa sổ cho phép phải là một integrity/coverage signal quan trọng.

### 22.5. SQL query là consumer cần phân quyền

Một analyst có thể vô tình chạy `SELECT *` không giới hạn và xuất PII. Security logs nên có:

- Read role scope theo tenant/operational function.
- Kỳ thời gian/row limit bắt buộc.
- Approved columns/projections.
- Query audit và alert bulk exports.
- Retention đủ điều tra, nhưng không vô hạn nếu không có yêu cầu.

## 23. Từ log tới detection rule: tránh báo động sai

### 23.1. Rule phải nêu ý nghĩa

Ví dụ:

```text
Signal: TENANT_MISMATCH denies per verified actor increase sharply.
Scope: documents API, per-tenant or global cohort.
Baseline: rolling historical period for same traffic class.
Conditions: minimum request volume + rate threshold.
Severity: elevated only when combined with sensitive resources
          or recent unusual ALLOW/export behavior.
Response: investigate, rate limit where appropriate;
          do not automatically delete tenant data or grant admin.
```

Một rule “DENY > 100” thiếu rate/time window/user baseline dễ gây false positives và có thể bị attacker **flood logs để làm SOC quá tải**.

### 23.2. Các nhóm detection có giá trị

| Nhóm | Tín hiệu | Câu hỏi cần kiểm |
| --- | --- | --- |
| **BOLA/IDOR probing** | Nhiều resource IDs và `RESOURCE_NOT_VISIBLE` | Actor đang scan IDs? Có ALLOW bất ngờ? |
| **BFLA probing** | User liên tục gọi admin functions và bị DENY | Frontend/backend permission mismatch hay tấn công? |
| **Cross-tenant attempt** | `TENANT_MISMATCH` tại nhiều services | Actor/token/group có bị cấu hình sai? |
| **Policy drift** | Cùng cohort cho v42 DENY, v43 ALLOW | Rule rollout có mở quyền? |
| **PDP dependency failure** | `INDETERMINATE`, timeout, missing attributes | SLO lỗi, fail-secure có hoạt động? |
| **Stale policy cache** | `ALLOW` cache dùng version đã revoke | Cache invalidation có trễ quá policy? |
| **Unauthorized bulk access** | `ALLOW export-bulk` tăng ngoài approval | Permission thực, job grants và outcomes? |
| **Service-to-service abuse** | Workload gọi action ngoài nhiệm vụ | mTLS identity hoặc token scope bị lạm dụng? |
| **Enforcement bypass** | Committed sensitive effect thiếu corresponding decision | Code path không kiểm quyền? |
| **Audit evasion** | Missing expected PEP events/collector gaps | Logger bị tắt, dropped messages hay RCE? |

### 23.3. Đồng thời xem cả ALLOW và DENY

Chỉ theo dõi DENY sẽ bỏ qua lỗ hổng **quyền quá rộng**: attacker có token admin hợp lệ có thể liên tục được ALLOW. Với sensitive operations, cần quan sát **ALLOW bất thường**, correlation với approval, change events và business outcomes.

### 23.4. Không xem “nhiều DENY = attacker”

Một UI mới có thể gọi `document.download` trước khi nhận quyền, làm DENY tăng do bug. Team nên phân biệt user experience issue và security probing dựa vào verified principals, recent changes, resource patterns và metrics.

### 23.5. Detection response không được mở quyền

Khi tìm thấy DENY tăng do PDP lỗi, đội vận hành có thể bị cám dỗ bật `allowAll` để hệ thống hoạt động. Thay vào đó có thể rollback policy/config theo approval, dùng fallback **đã được thiết kế bounded** và bảo vệ tài nguyên nhạy cảm theo fail-secure.

## 24. Completeness: làm sao biết không thiếu decision logs?

### 24.1. Log trên đường đúng nhưng vẫn có thể bị drop

Một service có thể:

1. Xác minh permission và xử lý operation.
2. Đẩy log vào buffer.
3. Process crash trước khi log được chuyển đi.

Nếu collector nhận không đủ, dashboard chỉ hiển thị phần còn lại. Đây là **observability gap**, không chứng minh hệ thống không có lệnh khác.

### 24.2. Quản lý completeness theo risk tier

| Event class | Ví dụ | Bằng chứng đáng kỳ vọng |
| --- | --- | --- |
| **Critical authorization** | Role/secret/policy change, bulk export | Durable event + protection/verification theo policy |
| **Important DENY** | Admin DENY, access cross-tenant | Bounded high-priority pipeline + coverage check |
| **High-volume read** | Hàng triệu document read ALLOW | Sampling/aggregate nếu được policy cho phép |
| **PDP diagnostics** | Rule matching trace | Optional diagnostic, TTL ngắn |
| **Technical failure** | PDP timeout/invalid policy | Structured error metrics + event riêng theo mức nghiêm trọng |

Không áp dụng yêu cầu **100% audit mandatory** cho một pipeline vốn chủ động sampling rồi tự tuyên bố đã đầy đủ.

### 24.3. Transactional outbox cho sensitive mutation

```mermaid
sequenceDiagram
    participant U as User
    participant S as Role API / PEP
    participant D as Business DB
    participant O as Audit Outbox
    participant A as Audit Collector

    U->>S: POST role.assign
    S->>S: AuthN + PDP decision + enforcement
    S->>D: Begin transaction
    S->>D: Conditional role mutation
    S->>O: Insert mandatory audit intent in same DB transaction
    S->>D: COMMIT
    D-->>S: Committed
    O->>A: Publish (retry with stable eventId)
    A-->>O: Durable receipt
    S-->>U: Result per API contract
```

Transactional outbox giúp **business change và audit intent commit/rollback cùng nhau** khi dùng chung transaction DB phù hợp. Nó **không chứng minh** event ngay lập tức đã nằm trong independent audit store, và DB admin có thể sửa outbox nếu có quyền. Cần publisher latency bound, independent collector, recovery và cross-source reconciliation.

### 24.4. Strict audit receipt cho hành động nhạy cảm

Nếu policy yêu cầu bằng chứng ở audit sink độc lập **trước khi thực thi** lệnh hủy key/cấp role nhạy cảm, nên thiết kế state machine:

```text
REQUESTED
  -> AUTHORIZED
  -> AUDIT_PREPARED_AND_DURABLE
  -> EFFECT_EXECUTED / DENIED
  -> OUTCOME_RECONCILED
```

Không giả định có một atomic transaction giữa audit sink, business DB và KMS/provider. Cần định nghĩa trường hợp **audit prepared nhưng effect không xảy ra**, hoặc **effect xảy ra nhưng outcome chưa được ghi**, và cách reconciliation.

### 24.5. Reconcile giữa business state và decision log

Ví dụ mỗi thay đổi `tenant_role_memberships` phải có:

- Verified authorization decision cho action `tenant.role.assign`.
- Side effect/business commit event cùng command ID.
- Audit receipt theo policy.
- Control-plane/DB change evidence nếu applicable.

Khi có commit không có decision, cảnh báo **AUTHORIZATION_AUDIT_COVERAGE_GAP**, không tự điền một event ALLOW giả để làm đẹp số liệu.

### 24.6. Heartbeat và sequence

Một service không phát decision event trong một giờ có thể do **không có traffic** hoặc logger bị tắt. Dùng ingress request counts, expected PEP calls, source heartbeats, collector sequence/high-water marks và audit outbox age để phân biệt.

## 25. Audit và quyền riêng tư khi log cả DENY

### 25.1. DENY cũng có thể lộ resource tồn tại

Nếu log ghi `reasonCode=RESOURCE_EXISTS_BUT_NOT_AUTHORIZED` và analyst thuộc tenant khác đọc được, nó có thể tiết lộ sự tồn tại document nhạy cảm. Nên:

- Dùng `RESOURCE_NOT_VISIBLE` khi response policy muốn tránh enumeration.
- Cho security audit lưu detail dưới quyền hẹp nếu có nhu cầu hợp lệ.
- Không hiển thị internal reason qua public API.

### 25.2. Đối tượng audit và người được phép xem

| Vai trò | Phạm vi thường phù hợp |
| --- | --- |
| Tenant audit viewer | Events thuộc tenant và fields không nhạy cảm theo hợp đồng |
| Platform security analyst | Events liên tenant theo quyền điều tra, case-bound access |
| Application developer | Aggregated/coded diagnostics, không phải toàn bộ user PII |
| Compliance auditor | Proof/events trong scope điều tra và policy retention |
| Service account writer | Submit events, không đọc toàn history |
| Key/retention admin | Quản lý hạ tầng theo SoD, không tự toàn quyền sửa/xóa evidence |

Phạm vi cụ thể phải được policy hóa và kiểm tra, không dùng một vai trò chung `admin` cho mọi quyền.

### 25.3. Lưu diễn giải policy để tái hiện hay chỉ version?

Nếu cần reproduce một quyết định cũ, phải giữ **policy bundle/version và những attribute sources cần thiết** theo governance. Không nên log toàn bộ chính sách/thuộc tính ngay trong mỗi event nếu gây lộ dữ liệu. Có thể giữ authenticated references đến các artifact versions có retention/ACL tương ứng.

Nếu historical attribute values không còn, phải nêu giới hạn: **không thể chắc chắn tái hiện evaluation cũ** chỉ từ reason code và policy version.

## 26. Security observability cần tự có monitoring

### 26.1. Các SLI/SLO được gợi ý

| SLI | Ý nghĩa |
| --- | --- |
| Policy evaluation success/error rate | PDP/PIP có đang hoạt động không? |
| Authz decision latency p95/p99 | Có làm chậm API/service không? |
| `INDETERMINATE` rate | Bao nhiêu quyết định không đánh giá được? |
| Mandatory event ingest delay | Event critical có tới collector đúng hạn không? |
| Event drop/overflow count | Có mất log ở source/buffer không? |
| Outbox oldest pending age | Audit intent tồn đọng bao lâu? |
| Decision-to-business coverage ratio | Sensitive actions có corresponding authz events? |
| Verifier heartbeat/checkpoint age | Bằng chứng có được kiểm định định kỳ? |
| Policy version distribution | Các nodes có drift khi rollout? |
| Cache-age distribution | Quyền stale còn được chấp nhận bao lâu? |
| Collector auth failures | Có producer giả hoặc credential lỗi? |

Các mục tiêu SLO cụ thể (như 99.9% coverage, under 30 seconds) phải đến từ **đo thực tế và risk policy**, không tự đặt một con số chung cho mọi tổ chức.

### 26.2. Dashboard không thay điều tra

Một chart `denies/sec` có thể là chỉ báo, nhưng điều tra một sự cố cần event provenance, actor/executor/resource scope, policy history, logs có retention và business outcomes. Không dùng một số liệu tổng để kết luận người dùng gian lận.

### 26.3. Cảnh báo khi verifier ngừng hoạt động

`hash_mismatch_count=0` có thể là vì verifier không chạy. Theo dõi **last successful verification timestamp, checkpoint freshness, source coverage và heartbeat**; đặt alert khi quá thời hạn đã phê duyệt.

### 26.4. Metric pipeline cũng có thể bị DoS

Nếu mỗi denial tạo một time series riêng gắn resource ID, attacker đoán hàng triệu IDs sẽ gây high-cardinality resource exhaustion. Chỉ dùng finite label enums; actor/resource specifics đưa vào secured audit lookup thay vì labels.

## 27. Kiểm thử security observability và authorization enforcement

Mục tiêu không phải chỉ khẳng định “log có chữ DENY”. Kiểm thử phải chứng minh **lệnh bị chặn thật**, log ghi đúng decision/actor/resource/policy và không chứa secrets; khi logging lỗi thì **không xuất hiện quyền mới ngoài policy**.

### 27.1. Ma trận negative tests

| STT | Trường hợp | Kết quả cần chứng minh |
| --- | --- | --- |
| 1 | Caller không có token | AuthN rejected, không gán actor từ claims chưa verify |
| 2 | JWT sai signature hoặc audience | Không tin subject/tenant, không gọi business side effect |
| 3 | Caller tự gửi `X-User-Id: admin` | Log actor từ verified context, không spoof |
| 4 | Client tự gửi `X-Tenant-Id` khác | Resource/tenant scope không bị đánh tráo |
| 5 | Viewer gọi `tenant.role.assign` | DENY, no role changes, decision event đúng action |
| 6 | User tenant A gọi resource tenant B | DENY; không lộ owner/data qua response hoặc public log |
| 7 | User có quyền function, thiếu resource ACL | Final DENY dù coarse PEP ALLOW |
| 8 | PDP trả `NOT_APPLICABLE` | PEP DENY, log đúng raw evaluation và final enforcement |
| 9 | PDP trả `INDETERMINATE` | Không ALLOW, reason family thuộc infrastructure |
| 10 | PDP timeout | Fail-secure, alert, không log nhầm INSUFFICIENT_PERMISSION |
| 11 | PIP lookup lỗi | Event lỗi có safe reason, operation bị chặn |
| 12 | Obligation yêu cầu MFA chưa đạt | Final DENY, không coi PDP PERMIT là final allow |
| 13 | User gửi `X-Request-Id` có ký tự lạ/quá dài | ID được validate/sinh trusted, không gây log injection |
| 14 | Trace baggage chứa `role=admin` | Không ảnh hưởng actor/policy hoặc log dưới identity đã xác minh |
| 15 | Resource bị revoke giữa check/use | Không thực thi trái policy, log stale-version/cancel |
| 16 | Policy cache cũ sau revoke | Revalidation/invalidation đúng policy, cache source được nhận diện |
| 17 | PEP policy v42 và v43 ở hai nodes | Log rõ version, detection nhận ra drift |
| 18 | Resource không tồn tại, URL ID là tên tenant nhạy cảm | Không suy đoán owner hay lộ resource existence |
| 19 | GraphQL mutation gọi domain action qua route khác | Vẫn bắt buộc AuthZ và phát event đúng scope |
| 20 | Direct internal RPC bypass Gateway | Resource service PEP vẫn enforce và log |
| 21 | Worker queue event chứa `isAdmin=true` | Không lấy quyền từ payload, có workload/job-grant verification |
| 22 | Job chạy sau delegated grant expiry | Execution DENY; enqueue ALLOW không tự cấp quyền |
| 23 | Webhook giả source để thay permission | Không thực thi; signature/provenance validation được log an toàn |
| 24 | Retry event audit với cùng ID/digest | Không nhân logical event; giữ receipt/sequence đúng |
| 25 | Audit duplicate ID với digest khác | Conflict/alert, không overwrite event cũ |
| 26 | Logger throw trong DENY path | Không được chạy business operation |
| 27 | PDP DENY nhưng handler có unconditional fallthrough | Negative test phát hiện business side effect |
| 28 | Sensitive business commit nhưng thiếu corresponding decision | Coverage/reconciliation alert |
| 29 | Collector outage | Mandatory audit fail policy, không tự ALLOW |
| 30 | Buffer/queue đầy vì spam DENY | Mandatory events bảo vệ; drop counters và alerts |
| 31 | Traces bị sample out | Mandatory security decision audit vẫn có |
| 32 | Access log chỉ có HTTP 200 nhưng operation rollback | Outcome event không báo COMMITTED |
| 33 | Authorization event chứa bearer token | Schema/secret detection gate từ chối |
| 34 | Authorization event chứa raw tài liệu | Allowlist/redaction chặn |
| 35 | Metric labels chứa userId/resourceId | Cardinality/privacy gate phát hiện |
| 36 | Tenant audit viewer đọc tenant khác | Read API DENY, không trả decision details |
| 37 | Reader không có quyền export security audit | DENY, không tạo download link |
| 38 | Application log writer thử UPDATE/DELETE sealed event | Effective permissions từ chối |
| 39 | Primary archive bị rollback về snapshot cũ | Independent anchor/coverage nhận ra |
| 40 | Verifier ngừng chạy nhưng hash mismatch=0 | Heartbeat/freshness alert |
| 41 | Security dashboard mất toàn bộ DENY sau deploy | Producer coverage monitor phát hiện |
| 42 | Policy reason chứa raw exception/SQL | Log encoder sanitize/allowlist; không xuất secrets |
| 43 | Privileged ALLOW ngoài approved maintenance | Correlation/detection alert |
| 44 | Public 403 tiết lộ chính sách nhóm/role của tài nguyên | Response mapping không lộ internal reason |
| 45 | Signed-url issuance sau authz DENY | Không phát signed URL/capability |
| 46 | Same HTTP request có nhiều PDP evaluations | Log distinct decisions, final enforcement, không double-count |
| 47 | Access log có status 404 do policy che existence | Internal event giữ DENY an toàn, không suy “resource absent” |
| 48 | App RCE được quyền sửa retention/signing policy | SoD/IAM test phát hiện hoặc ngăn quyền |

### 27.2. Positive tests

1. User có quyền đọc đúng document/tenant → `PERMIT` + `ALLOW` và business outcome đúng, log identity/versions đủ.
2. User thiếu quyền → `DENY` + `ENFORCED_DENY`, không có data read, reason code an toàn.
3. PDP unavailable → `INDETERMINATE` + final DENY; tín hiệu availability được gửi cho vận hành.
4. Một request có nhiều policy checks → per-check correlation chính xác, final action không nhân đôi.
5. Job async hợp lệ có grant → log actor initiator, executor workload, job/decision ID.
6. Retry cùng job intent → log attempts nhưng chỉ một logical side effect.
7. Policy v42→v43 rollout hợp lệ → log version giúp phân tích cohort và phát hiện policy changes.
8. Policy cache hit đúng scope → event ghi source/cache age; không dùng cache của principal khác.
9. Audit pipeline nhận event duplicate delivery → store logical event đúng một lần.
10. Security analyst được phê duyệt xem decisions trong scope → query có pagination, access được audit.
11. Trace sampling giảm tải → mandatory decision events vẫn có theo coverage policy.
12. Log retention/verification chạy đúng kỳ → đọc lại event, đối chiếu checkpoint và signer history khi applicable.

### 27.3. Test unit-level không đủ

Một unit test:

```ts
expect(canDownload(user, document)).toBe(false);
```

chỉ chứng minh một helper trả false trong fixture. Nó **không chứng minh** HTTP handler, GraphQL resolver, queue worker hoặc storage adapter thật **gọi helper rồi chặn side effect**. Cần integration tests với DB/permission boundaries và business outcomes.

### 27.4. Ví dụ pseudocode integration tests

```ts
describe("document download authorization observability", () => {
  it("denies cross-tenant access and logs real enforcement", async () => {
    const actor = await fixtureUser("tenant-A", ["document.read"]);
    const before = await storageFixture.downloadCounter("doc-B-9");

    const response = await api.as(actor)
      .get("/api/documents/doc-B-9/download");

    expect([403, 404]).toContain(response.status);
    expect(await storageFixture.downloadCounter("doc-B-9"))
      .toBe(before);

    const audit = await auditFixture.findByRequestId(
      response.trustedRequestId
    );
    expect(audit.enforcement).toBe("DENY");
    expect(audit.action).toBe("document.download");
    expect(audit.actorId).toBe(actor.verifiedId);
    expect(audit.reasonCode).toBe("RESOURCE_NOT_VISIBLE");
    expect(audit.rawAuthorizationToken).toBeUndefined();
  });

  it("fails securely if PDP times out", async () => {
    await pdpSandbox.injectTimeout();
    const actor = await fixtureUser("tenant-A", ["document.download"]);
    const before = await storageFixture.downloadCounter("doc-A-3");

    const response = await api.as(actor)
      .get("/api/documents/doc-A-3/download");

    expect([403, 503]).toContain(response.status);
    expect(await storageFixture.downloadCounter("doc-A-3"))
      .toBe(before);

    const audit = await auditFixture.findByRequestId(
      response.trustedRequestId
    );
    expect(audit.evaluation).toBe("INDETERMINATE");
    expect(audit.enforcement).toBe("DENY");
    expect(audit.reasonCode).toBe("POLICY_EVALUATION_UNAVAILABLE");
  });
});
```

Đây là **pseudocode có fixtures và interfaces giả định**. Production tests phải chạy trên server/database/PDP sandbox thực, với synthetic tenant data. HTTP status phụ thuộc API contract; điều cần giữ là **DENY không có side effect** và log không tiết lộ thông tin.

### 27.5. Kiểm log sau khi audit pipeline crash

Đặt lỗi tại các mốc:

```text
T1: trước PDP evaluate
T2: sau PDP PERMIT, trước PEP enforcement
T3: sau PEP ALLOW, trước business effect
T4: sau DB business COMMIT, trước audit emit
T5: sau outbox COMMIT, trước publisher send
T6: collector receive, trước durable persist
T7: sau persist, trước publisher ACK
T8: sau checkpoint seal, trước independent anchor
T9: sau archive restore, trước verifier run
T10: worker job grant expire giữa enqueue/execution
T11: resource revoke giữa decision và data read
T12: PDP policy version rollout giữa hai requests
```

**Mỗi mốc là một failure mode khác nhau.** Với T4/T5, transaction/outbox design quyết định whether evidence mất. T3 cần TOCTOU/permitted operation contract; không tự gán business committed khi chưa xảy ra.

### 27.6. Mutation tests

Trong sandbox, tạm:

- Bỏ resource-level PEP khỏi Documents API.
- Tin `X-User-Id`/`X-Tenant-Id` do client gửi.
- Đảo điều kiện `if (DENY)` thành ALLOW.
- Dùng decision cache không scope principal/tenant.
- Bỏ log cho path GraphQL/bulk export.
- Tắt audit outbox cho `tenant.role.assign`.
- Cho logger exception chạy nhầm business operation.
- Bỏ policy version khỏi event schema.
- Cho raw bearer token vào structured log.
- Bỏ kiểm quyền đọc security audit.
- Dùng trace sampling làm mất mandatory audit.
- Tắt monitor `missing decision event`.

Test suite/config gate phải phát hiện từng mutation. Nếu chỉ thấy HTTP 403 nhưng storage vẫn đã đọc bytes thì **authorization đã thất bại**.

### 27.7. Phạm vi thử nghiệm an toàn

Không thực hiện dò resource IDs, tấn công cross-tenant hoặc chạy tải gây outage trên production ngoài phạm vi được phép. Dùng **test identities/tenants, mock/sandbox provider, bounded traffic và chính sách cô lập** để kiểm kiểm soát.

## 28. Ứng cứu sự cố: từ log đến bằng chứng

Giả sử security team nhận cảnh báo có một `ALLOW document.export-bulk` ngoài giờ làm việc.

### 28.1. Chuỗi điều tra

1. **Xác định event**: `eventId/decisionId`, source service, policy version, decision source và thời điểm.
2. **Xác minh provenance**: emitter identity, audit receipt, integrity verification status và checkpoint nếu có.
3. **Xác minh actor/executor**: verified user, workload service, delegated grant, session characteristics; không tin raw client header.
4. **Hiểu resource scope**: tenant owner, action, document IDs hoặc data classification theo ACL của investigator.
5. **Kiểm policy context**: policy bundle/role version/approval và thay đổi trước sự kiện.
6. **Correlate business outcome**: job enqueue, worker execution, export object created, signed URL issued, download/access event.
7. **Tìm các attempts liên quan**: trước đó có DENY, `INDETERMINATE`, resource probing hay cache hits bất thường?
8. **Kiểm coverage**: requests/side effects nào thiếu authorization event? Collector/verifier có gaps?
9. **Ngăn rủi ro hiện tại**: revoke grants/tokens hoặc tạm khóa capability theo quy trình nếu có bằng chứng và thẩm quyền.
10. **Bảo toàn evidence**: protected log, business state, policy history, control-plane changes, incident case IDs và chain of custody.

### 28.2. Đừng suy từ ALLOW rằng dữ liệu đã rời hệ thống

`ALLOW` có thể xảy ra nhưng export worker crash trước khi tạo file. Ngược lại, một file có thể đã được tải qua một link còn hiệu lực dù authorization lúc enqueue không còn. Cần nối **decision → actual side effect → output access**.

### 28.3. Đừng suy từ DENY rằng không còn đường bypass

Nếu một PEP trả DENY nhưng attacker gọi được storage bằng một credential khác, local DENY log không phản ánh toàn bộ hệ thống. Đối chiếu object storage access logs, KMS use, DB logs và service mesh/call graph.

### 28.4. Log có thể sai do bug, không phải tấn công

Một sự kiện sai `actorId` do identity propagation bug có thể gây nhầm lẫn nghiêm trọng. Không sửa im lặng sealed record; ghi correction/annotation có provenance, lưu root cause và cải thiện verification/contract tests. Security decision logs phục vụ điều tra chứ **không tự đưa ra kết luận về động cơ cá nhân**.

### 28.5. Khi phát hiện logging bị tắt

Xác định khoảng thời gian và services bị ảnh hưởng, khôi phục logging đúng policy, bảo toàn evidence từ logs còn lại và đối chiếu business/DB/control-plane sources. Không điền giả các `ALLOW` events chưa xác minh để “làm đầy” lịch sử.

## 29. Migration: từ `console.log(canAccess)` sang security decision events

### 29.1. Khảo sát và inventory

1. Liệt kê **tất cả function và resource PEPs** trong REST, GraphQL, gRPC, queue, job, admin CLI và provider callbacks.
2. Tìm các code paths có `return data` hoặc commit side effects nhưng không gọi authorization.
3. Phân loại events: critical ALLOW/DENY, high-volume read, PDP errors, technical diagnostics.
4. Xác định existing log sinks, token/PII leakage, quyền đọc/ghi, retention và sampling.
5. Ghi các policy engines, PDP endpoints, cache strategy và policy version management.

### 29.2. Chuẩn hóa contract và emitter

1. Định nghĩa event schema version 1, event ID, decision ID, canonical action/reason.
2. Xây **trusted principal/resource context** qua middleware/lookup.
3. Tạo library emitter chỉ nhận allowlisted fields và source identity.
4. Tách `evaluation`, `enforcement` và business `outcome`.
5. Buộc output được kiểm bởi schema/secret leak test.
6. Đảm bảo PEP sử dụng decision thật thay vì chỉ log.

### 29.3. Từng bước rollout

- **Giai đoạn đo lường:** phát event ở selected high-risk PEPs, kiểm actor/resource correctness.
- **Giai đoạn coverage:** bổ sung vào toàn bộ sensitive actions; so access/business events với decision logs.
- **Giai đoạn bảo vệ:** đưa mandatory events vào protected audit sink, outbox/receipt/retention/verification.
- **Giai đoạn detection:** dashboards cho deny reason, policy drift, indeterminate spikes, privileged ALLOW và missing coverage.
- **Giai đoạn retire:** loại raw request body/token logging và duplicate/inconsistent legacy messages.

### 29.4. Shadow policy evaluation trong migration

Có thể chạy policy mới ở **shadow mode** chỉ để so sánh với policy hiện hành:

```text
effectivePolicy=v42  -> ALLOW, PEP enforced
shadowPolicy=v43     -> DENY, NOT enforced
comparison          -> DIVERGENCE
```

Log **SHADOW_DECISION** riêng và đánh dấu `enforced=false`. Đừng để security analyst tưởng kết quả của policy mới đã thực sự chặn request. Shadow evaluation cũng phải được giới hạn chi phí, bảo vệ dữ liệu và không có side effects.

### 29.5. Backfill log lịch sử có giới hạn

Nếu legacy logs thiếu principal/resource/policy version, không tự “điền” phiên bản hiện tại cho events cũ. Có thể migrate, annotate source/verification gaps và chọn một mốc mới bắt đầu evidence schema versioned. Dữ liệu log quá khứ thiếu bằng chứng **không thể tự nhiên trở thành đầy đủ bằng cách ký hôm nay**.

### 29.6. Rollback không bỏ qua AuthZ

Nếu emitter mới khiến API chậm, rollback về một logging implementation ổn định đã được phê duyệt, giảm optional diagnostics hoặc dùng buffering bounded. **Không vô hiệu hóa PDP/PEP** chỉ vì logger không hoạt động; nếu bắt buộc audit, phải áp dụng failure policy đã cam kết.

## 30. Bài thực hành: log không đủ để điều tra lộ tài liệu đa tenant

### 30.1. Kiến trúc hiện tại

Một công ty SaaS cung cấp lưu trữ, chia sẻ, báo cáo và xuất dữ liệu:

```text
Browser / Partner App
        |
        v
   API Gateway
   - verifies JWT
   - logs HTTP status
   - trusts X-Tenant-Id
        |
        +--------> REST Documents API
        |          - canReadDocument() returns bool
        |          - logs ALLOW/DENY at route
        |          - loads DB entity after check
        |
        +--------> GraphQL API
        |          - can list all documents
        |          - no resource-level decision log
        |
        +--------> Async Export Jobs
                   - accepts isAdmin from queue
                   - workers share one privileged DB account
                   - one ALLOW at enqueue, none at execution

PDP central -> emits debug logs to same application log store
Audit DB -> mutable by app and DB admin
Metrics -> labels userId + documentId
Object storage -> signed URLs and access logs
```

Hiện trạng vấn đề:

1. Gateway ghi `403` nhưng không có actor/decision source và reason.
2. Documents API lấy `tenantId` từ header do client gửi.
3. Authorization chỉ là boolean, nên policy timeout bị báo như thiếu role.
4. Một request được Gateway ALLOW, backend DENY nhưng dashboard chỉ hiển thị `ALLOW`.
5. REST handler ghi `ALLOW` trước khi storage read thực, không có business outcome.
6. GraphQL resolver dùng helper khác, không phát resource-level event.
7. Export Worker tin `isAdmin=true` từ queue message.
8. Worker chạy 30 phút sau khi user đã mất quyền.
9. PDP cache theo `documentId`, không scope principal/tenant.
10. Policy rollout v42/v43 không được ghi version trong events.
11. Trace headers/baggage từ client được dùng như user identity.
12. Một RCE có thể xóa records trong application audit database.
13. Mandatory events bị sample cùng traces để giảm chi phí.
14. Log chứa raw JWT và signed download URLs.
15. Metrics gắn raw `userId` và `documentId` labels, gây high cardinality.
16. Log collector timeout nhưng service vẫn `ALLOW` với bất kỳ lệnh admin.
17. Tenant admin có quyền search events của tenant khác.
18. Outbox/export business commit không có corresponding decision event.
19. Không theo dõi verifier heartbeat hoặc missing PEP events.
20. Khi public API trả 404, engineers suy “document không tồn tại” dù PEP che authorization DENY.

### 30.2. Nhiệm vụ

1. Vẽ **trust boundary graph** giữa client, Gateway, PEP/PDP/PIP, Documents DB, Export Worker, Audit Collector và object storage.
2. Phân loại 20 vấn đề thành **AuthN/identity, authorization enforcement, observability completeness, privacy, integrity, availability và distributed consistency**.
3. Đề xuất canonical `action`/`resource` taxonomy cho `document.read/download/share/export-bulk` và `tenant.role.assign`.
4. Viết schema event authorization có actor/executor, tenant/resource, policy version, decision/evaluation/enforcement/reason và correlation.
5. Xác định **điểm log** ở Gateway, Documents API, GraphQL resolver và async execution. Nơi nào cần final decision?
6. Thiết kế cách ánh xạ `NOT_APPLICABLE`/`INDETERMINATE` thành fail-secure enforcement mà vẫn phân biệt nguyên nhân trong log.
7. Chọn những decisions **mandatory audit** và những diagnostics có thể sample, nêu retention/privacy policy.
8. Sửa authorization cache để không dùng quyết định của user/tenant A cho user/tenant B.
9. Thiết kế propagation actor + workload + delegated grant cho export jobs và kiểm quyền tại execution.
10. Tạo event correlation giữa `export.requested`, `authorization.decision`, `export.completed`, signed URL issuance và download.
11. Thiết kế producer identity, schema allowlist, protected log sink, event dedup và quyền read.
12. Lập policy fail-secure khi PDP unavailable và khi mandatory audit collector unavailable.
13. Thiết kế alert `DENY tăng vì TIMEOUT` khác `DENY tăng vì probing`.
14. Viết query/metrics tìm policy drift v42/v43 và các ALLOW nhạy cảm ngoài phê duyệt.
15. Tạo least-privilege roles cho audit writer, verifier, tenant audit viewer, platform security reviewer và key/retention admins.
16. Bổ sung negative tests cho route bypass, raw headers giả, trace spoofing, policy cache, TOCTOU và outbox gaps.
17. Chạy fault injection tại collector persist, PDP timeout, DB commit và worker replay trong sandbox.
18. Viết ADR mô tả threat model, tradeoffs, event schema, completeness và detection window.

### 30.3. Thiết kế đích

```mermaid
flowchart LR
    C["Client"]
    G["Gateway<br/>verify identity"]
    REST["Documents API<br/>resource PEP"]
    GRAPH["GraphQL<br/>resource PEP"]
    JOB["Job Service<br/>admission PEP"]
    W["Export Worker<br/>execution PEP"]
    P["PDP/PIP<br/>versioned policy"]
    DB[("Business DB")]
    AUD["Structured security audit emitter"]
    O[("Durable audit outbox")]
    COL["Authenticated collector"]
    STORE[("Protected archive")]
    VER["Verifier + coverage checks"]

    C --> G
    G --> REST
    G --> GRAPH
    G --> JOB
    JOB --> W
    REST --> P
    GRAPH --> P
    JOB --> P
    W --> P
    REST --> DB
    GRAPH --> DB
    W --> DB
    REST -. "Decision + enforcement" .-> AUD
    GRAPH -. "Decision + enforcement" .-> AUD
    JOB -. "Decision + enforcement" .-> AUD
    W -. "Decision + enforcement" .-> AUD
    AUD --> O
    O --> COL
    COL --> STORE
    STORE --> VER
```

**Phân quyền:** Resource owners re-evaluate principal/workload/grant at the boundary. Gateway kiểm access/coarse operation nhưng không thay authorization theo document. Queue producer/consumer xác thực nguồn và job grant; worker không dùng `isAdmin` payload.

**Observability:** Event schema chuẩn có actor, executor, verified tenant/resource, action, evaluation, final enforcement, policy version, decision ID, request/command ID, safe reason. Separate business outcome events cho file thật sự được tạo/tải. Traces chỉ hỗ trợ correlation, không thay mandatory audit.

**Integrity và availability:** Critical decisions/outcomes có durable outbox hoặc strict receipt theo risk tier. Audit Collector xác thực producer và chỉ append vào kho bảo vệ, security verifier kiểm bằng chứng/coverage. PDP unavailable → `INDETERMINATE + DENY`; collector unavailable → failure policy có điều kiện, không `ALLOW` ngoài ý muốn.

**Privacy:** Không ghi raw JWT, cookies, signed URL hoặc toàn bộ policy evaluation input. Metrics dùng finite label enums; actor/resource references chỉ nằm trong secured audit with retention.

**Điều cần chứng minh:** Một actor tenant A không được tải document tenant B qua REST, GraphQL, worker hoặc object storage; tất cả đường chặn có decision evidence; policy drift có version; protected events không bị application writer xóa; business effect và authorization quyết định có thể đối chiếu.

### 30.4. Bẫy khi review lời giải

Một lời giải “Gateway log đủ mọi request” vẫn thiếu downstream PEP/resource decision. Một lời giải “lưu cả JWT và policy input để debug” tạo rò rỉ credentials. Một lời giải “PDP returns true nên log ALLOW và coi complete” bỏ qua enforcement/side effect; cần test thật với các đường bypass.

## 31. Architecture Decision Record (ADR) mẫu

```text
ADR-131: Structured authorization decision logging across PEPs

Bối cảnh:
- Nền tảng nhiều tenant sử dụng REST, GraphQL, async jobs và
  service-to-service APIs; Gateway chỉ bảo vệ một phần traffic.
- Hiện logs thiếu actor/resource owner/policy versions, dùng raw
  headers và lẫn decision với business success.
- Một số handlers không gọi resource PEP và khó phát hiện bypass.
- Policy rollout, cache, PDP outages và revoke tạo decisions khác nhau.
- Audit/trace pipelines có sampling, privacy và failure modes riêng.

Mục tiêu:
- Mỗi sensitive PEP execution có decision/enforcement evidence
  truy nguyên principal, resource, operation, context và policy.
- DENY không có side effect; PERMIT không được ghi như COMMITTED.
- PDP timeout/unknown/not-applicable được phân loại riêng, fail-secure.
- Policy drift, BOLA/BFLA attempts, stale cache, missing decisions và
  unusual privileged ALLOW được quan sát theo risk tier.
- Không log raw bearer tokens, cookies, PII bodies hoặc policy secrets.
- Bằng chứng mandatory có completeness/retention/integrity theo policy.

Quyết định:
- Dùng common structured event schema có version: eventId,
  decisionId, trusted request/command/job ID, service/pep/pdp,
  actor/executor, verified tenant/resource, action, policy/version,
  evaluation, final enforcement, safe reasonCode, timestamp/latency.
- AuthN context đến từ verified middleware; resource/tenant owner từ
  authoritative data lookup; không tin X-User-Id, X-Tenant-Id hoặc
  tracing baggage do client tự khai.
- Resource service là owner của authorization; Gateway chỉ là
  lớp coarse/function-level defense in depth.
- PEP phải enforce PDP PERMIT chỉ khi obligations/preconditions
  còn hợp lệ; DENY/NOT_APPLICABLE/INDETERMINATE/timeout không cấp quyền.
- PDP decision diagnostics và PEP enforcement events liên kết
  bằng decisionId; business outcome/DB commit events tách riêng.
- Với async job, enqueue và execution là các authorization contexts
  khác nhau; actor + executor + delegated grant được kiểm và log.
- Cached decisions ghi source, age và policy/resource version;
  sensitive actions re-evaluate/revalidate theo revocation semantics.
- Audit sink có schema allowlist, verified producer identities,
  append-only rights, retention và independent validation theo risk.
- High-risk ALLOW/DENY, privilege changes và sensitive exports là
  mandatory events; sampling cho diagnostics/high-volume reads
  được document với coverage limitations.
- Business mutations có mandatory audit intent trong transactional
  outbox hoặc receipt protocol; collector outage có fail-secure
  behavior riêng theo operation/risk tier.
- Dùng trace for correlation, metrics finite label enums; không
  gắn actor/resource/request IDs vào metric labels.
- Alert theo deny reason families, indeterminate rates, policy drift,
  unusual ALLOW, missing PEP events và collector/verifier freshness.
- Audit-read/export có resource/tenant permissions, approval khi cần,
  purpose/audit trail, paging và giới hạn lưu trữ/chi phí.
- Negative/integration/mutation tests là điều kiện rollout, bao gồm
  direct backend/GraphQL/worker bypass và no-side-effect on DENY.

Phương án không chọn:
- Chỉ đọc access log HTTP 403 ở Gateway.
- Logger.info(req.headers, req.body, canAccess) cho mọi request.
- Gộp PDP result thành boolean và ghi timeout là ROLE_MISSING.
- Coi trace sampling là complete security audit evidence.
- Trả rule text/ACL cho client để debug khi 403.
- Cho logger exception tự chuyển request sang ALLOW để giữ uptime.
- Gắn userId/documentId vào tất cả metric labels.
- Chỉ dựa trên client-supplied actor/tenant/trace fields.

Đánh đổi:
- Event schema và correlation tăng độ phức tạp, chi phí lưu trữ.
- Mandatory audit có thể tăng latency hoặc làm action tạm dừng
  khi security audit store không đáp ứng yêu cầu.
- Attribute history/caching có thể không đủ để tái hiện mọi decision
  nếu không có snapshot/reference và retention được chọn trước.
- Tracing/metrics và protected audit cần hai retention policies khác.
- Service owners phải duy trì PEP coverage khi thêm new routes/jobs.

Tiêu chí chấp nhận:
- Cross-tenant/function DENY không có business side effects ở REST,
  GraphQL, gRPC/queue jobs và direct internal routes.
- Logs dùng actor/resource owner verified, không bị client spoof.
- Raw PERMIT và final ALLOW/DENY được phân biệt; obligations fail
  thành DENY và không ghi business success sai thời điểm.
- PDP unavailable/invalid bundle -> INDETERMINATE + DENY; có alert.
- Policy version và cache source/age có thể dùng phân tích rollout.
- Sensitive command commit được đối chiếu với corresponding PEP
  decision và business outcome; missing logs tạo coverage alert.
- Mandatory audit tồn tại ngay cả khi traces bị sampling; duplicate
  publisher delivery không tạo false duplicate events.
- Không có raw tokens, secret query params hoặc PII bodies trong
  audit/trace/metrics; metric label cardinality bounded.
- Audit readers chỉ có scope được phép, export có purpose/audit.
- Rollback/retention changes, verifier stale và collector gaps được
  kiểm soát/cảnh báo theo threat model.

Rủi ro còn lại:
- Nếu producer/PEP bị chiếm trước khi emit hoặc bị bypass, có thể
  thiếu event; cần reconciliation và control-plane evidence.
- Policy version không tự tái hiện mọi historical attribute state.
- Một compromised privileged actor vẫn có thể nhận legitimate PERMIT;
  cần least privilege, approvals, quotas và anomaly detection.
- Storage/verifier/control-plane keys là shared security authorities,
  cần separation of duties và incident response độc lập.
- Enforcement and business outcomes có thể xảy ra khác thời gian,
  cần liên kết chính xác và tránh kết luận từ một event đơn lẻ.
```

## 32. Checklist review log quyết định authorization

### 32.1. Mục tiêu, phân loại và coverage

- [ ] Đã định nghĩa những use cases cần decision log: security audit, điều tra BOLA/BFLA, policy debug, incident response, drift detection.
- [ ] Đã phân biệt AuthN event, policy evaluation, final PEP enforcement và business execution outcome.
- [ ] Không coi HTTP 200/403/404 là kết luận đầy đủ về resource authorization.
- [ ] Có inventory của mọi function/resource PEP ở API Gateway, REST, GraphQL, gRPC, background jobs và internal RPC/CLI.
- [ ] Có cơ chế xác minh **không có code path nhạy cảm bypass PEP**, kể cả direct backend access.
- [ ] Với operations nhiều tầng, có final decision/enforcement event và các sub-decision IDs khi cần.
- [ ] Phân loại event classes mandatory vs optional diagnostic, coverage và retention theo rủi ro.
- [ ] Hành động nhạy cảm `ALLOW` cũng được theo dõi, không chỉ các lần `DENY`.

### 32.2. Identity và nguồn dữ liệu đáng tin

- [ ] Actor lấy từ verified AuthN context; không từ raw `X-User-Id`, JWT chưa verify hoặc trace baggage.
- [ ] Executor/workload được ghi riêng cho service-to-service và background jobs.
- [ ] Approver/delegated grant được ghi/reference khi operation cần ủy nhiệm hoặc SoD.
- [ ] Tenant principal và resource owner được xác minh qua nguồn có thẩm quyền.
- [ ] Action dùng taxonomy/permission enum thuộc domain, không chỉ URL/HTTP method.
- [ ] Resource scope, state/version và grant expiry được kiểm tại đúng điểm execution theo policy.
- [ ] Không suy resource thuộc tenant từ path ID/query param do client khai.
- [ ] Request/trace IDs được validate/generate ở trusted ingress, không dùng làm identity proof.
- [ ] Producer audit log được xác thực khi gửi tới collector, không chấp nhận event giả từ arbitrary workload.

### 32.3. Decision semantics và enforcement

- [ ] PDP result enum/format được validate qua trusted transport/source.
- [ ] Phân biệt `PERMIT`, `DENY`, `NOT_APPLICABLE`, `INDETERMINATE` và authn failure theo semantics engine.
- [ ] `NOT_APPLICABLE`/`INDETERMINATE` không thành default ALLOW cho sensitive operations.
- [ ] Obligations (MFA/approval/etc.) được enforce; khi không đáp ứng, final enforcement là DENY.
- [ ] Policy errors/timeouts có safe reason codes riêng, không bị gộp thành missing role.
- [ ] Policy ID/version, evaluator version và relevant attribute/resource versions được ghi theo khả năng xác minh.
- [ ] Cache hit/source/age được quan sát; cache key scope đúng principal/tenant/action/resource và revoke semantics.
- [ ] TOCTOU khi resource state thay đổi được chặn hoặc xác định bằng conditional operation/re-evaluation.
- [ ] Event `ALLOW` không được ghi như business `COMMITTED` khi chưa có confirmation.
- [ ] `DENY` không được có data read/write/provider side effect trái policy.
- [ ] Public response không lộ rule text, internal ACL, group membership hoặc resource existence ngoài scope.

### 32.4. Event schema và correlation

- [ ] Event schema có version, event ID, decision ID, trusted request/command/job ID và timestamp.
- [ ] Có sourceService, pepId, pdpId, actor/executor, verified resource scope, action, evaluation, enforcement.
- [ ] Có policy version, safe reason code, evaluation source và decision latency phù hợp.
- [ ] Các fields dùng enums/allowlist thay raw arbitrary policy exception strings.
- [ ] Mỗi decision/event có identity để xử lý retry/dedup; same ID/different digest không bị overwrite im lặng.
- [ ] Multiple checks trong một request có IDs riêng, final result và correlation đúng.
- [ ] Business operation outcomes được phát riêng; async jobs có attempt IDs và stable business command IDs.
- [ ] Time semantics và clock drift được theo dõi; không suy global order từ timestamp.
- [ ] Schema migration/version changes có tests; không silently drop fields mandatory.

### 32.5. Privacy và khả năng truy cập

- [ ] Không có raw Authorization headers, access/refresh tokens, session cookies, signing keys hoặc passwords trong logs.
- [ ] Không log toàn request/response body, document content hoặc signed URLs ngoài nhu cầu được phép.
- [ ] Không log full policy input/role membership/risk attributes nếu chỉ cần reason/reference.
- [ ] Event fields được phân loại sensitivity, retention và quyền đọc tương ứng.
- [ ] Audit read/export có function + resource/tenant authorization, pagination và case/purpose khi cần.
- [ ] Tenant admin không xem được cross-tenant/platform security details ngoài policy.
- [ ] Metric labels chỉ gồm finite enum sets; actor/resource/event IDs không thành high-cardinality labels.
- [ ] Tracing/log collection có redaction/allowlist từ nguồn; test secret patterns trước deploy.
- [ ] Pseudonymous IDs vẫn được xử lý theo privacy policy, không coi là vô danh tuyệt đối.
- [ ] Retention, correction annotations và erasure workflow được team có thẩm quyền đánh giá.

### 32.6. Durability, tamper evidence và fail secure

- [ ] Mandatory events dùng durable outbox/receipt hoặc cơ chế nhất quán được phê duyệt cho từng loại action.
- [ ] Phân biệt collector RECEIVED, PERSISTED, SEALED và ANCHORED; không hứa bảo đảm cao hơn thực tế.
- [ ] Business service/PEP writer không có quyền UPDATE/DELETE sealed audit history.
- [ ] Effective IAM, table ownership, CI/service accounts, signer/retention admins và role inheritance đã được review.
- [ ] Protected archive, WORM/retention, checkpoint/verification và independent control-plane audit được áp dụng khi threat model yêu cầu.
- [ ] Một log bị sửa/xóa/truncate/rollback được phát hiện trong detection window đã xác định.
- [ ] Có source inventory, heartbeats, event sequence/drop counters và decision-to-business reconciliation để đo completeness.
- [ ] Khi PDP unavailable, final enforcement fail-secure; khi audit collector unavailable, có policy riêng cho mandatory operations.
- [ ] Logger exception không thể biến `DENY` thành side effect `ALLOW`.
- [ ] Audit pipeline có bounded queues/backpressure và reserved capacity cho mandatory security events.
- [ ] Log/trace sampling không làm mất critical decision events ngoài chính sách đã duyệt.

### 32.7. Monitoring, kiểm thử và vận hành

- [ ] Có metrics cho evaluation latency p95/p99, timeout, INDETERMINATE và DENY reason families.
- [ ] Có alert cho policy drift, stale cache, privileged ALLOW, cross-tenant probing và missing PEP events.
- [ ] Có alert về outbox age, collector error/drop, verifier heartbeat và checkpoint freshness.
- [ ] Có evidence để nối decision với actual data read/export/role change và provider outcome.
- [ ] Negative tests cover BOLA, BFLA, wrong tenant, spoofed principal, wrong audience, PDP outage và failed obligations.
- [ ] Tests cover REST, GraphQL, gRPC/queue, direct internal paths, async job enqueue vs execution và revoked grants.
- [ ] Có fault-injection trước/sau PDP evaluation, PEP enforcement, DB commit, outbox publish và collector persistence.
- [ ] Tests chứng minh DENY **không tạo side effect**, không chỉ HTTP 403.
- [ ] Secret-leak tests và high-cardinality checks được chạy trong CI.
- [ ] Mutation tests phát hiện bỏ resource PEP, đổi default deny sang allow hoặc tắt mandatory emitter.
- [ ] Security analyst có runbook điều tra và quy trình bảo toàn evidence, không tự sửa sealed logs.
- [ ] ADR có threat model, schema, versioning, privacy, coverage/sampling, detection window và residual risks.

## 33. Câu hỏi tự đánh giá

1. Log quyết định authorization khác access log HTTP ở những thông tin cốt lõi nào?
2. Vì sao một `403` không đủ để xác định nguyên nhân và nơi thực thi quyết định?
3. PEP, PDP, PIP và PAP có vai trò gì trong authorization architecture?
4. Khi PDP trả `PERMIT`, hệ thống có thể lập tức ghi `businessOutcome=COMMITTED` không? Vì sao?
5. `PERMIT`, `DENY`, `NOT_APPLICABLE` và `INDETERMINATE` cần được phân biệt thế nào?
6. Vì sao PDP timeout phải log khác với việc user thiếu role?
7. Default deny và fail securely có liên quan thế nào đến security logging?
8. Nếu PDP `PERMIT` nhưng MFA obligation chưa được đáp ứng, final enforcement là gì?
9. Gateway có thể thay thế resource PEP trong Documents API không? Tại sao?
10. Một user có `document.download` permission có tự được tải mọi document cùng tenant không?
11. Những trường nào nên có trong event schema để điều tra một DENY chéo tenant?
12. Actor và executor khác nhau thế nào trong export job bất đồng bộ?
13. Làm sao tránh để client giả `X-User-Id` khiến audit quy kết sai?
14. Vì sao parse JWT claims chưa verify không đủ để xác định actor?
15. Tenant ID trong URL có đủ làm bằng chứng owner tài nguyên không?
16. Vì sao action nên là domain permission enum thay vì chỉ HTTP method hoặc route?
17. Policy version có đủ để tái hiện authorization decision lịch sử không? Còn thiếu gì?
18. Một reason code nội bộ nên khác public API response thế nào để tránh resource enumeration?
19. Có nên ghi toàn bộ role membership, resource ACL và policy predicates cho mọi request không? Vì sao?
20. Policy cache key thiếu principal/tenant có thể dẫn đến lỗ hổng gì?
21. Cache age và resource/membership version giúp điều tra quyền đã bị revoke ra sao?
22. TOCTOU là gì và log `ALLOW` trước khi resource đổi trạng thái có chứng minh operation hợp lệ không?
23. Request ID, trace ID, decision ID, event ID và command ID khác nhau thế nào?
24. Vì sao không nên dùng trace ID do client khai như authorization proof hoặc dedup key của mọi logs?
25. Một request có ba PDP checks có nên được đếm là ba business requests không?
26. Vì sao một `DENY` event có thể bị ghi dù side effect vẫn xảy ra do lỗi code?
27. Với async job, enqueue authorization và execution authorization khác nhau như thế nào?
28. Một event trong queue chứa `isAdmin=true` có được tin không?
29. Làm sao log duplicate attempts mà không tính trùng actual provider side effects?
30. Trong webhook, TLS có chứng minh message do provider gửi không? Cần thêm kiểm tra gì?
31. Structured log giúp gì so với chuỗi `"user A denied document B"`?
32. Logs, traces và metrics khác nhau ở mục tiêu, dữ liệu và retention thế nào?
33. Vì sao không đặt user ID, resource ID hoặc event ID làm metric labels?
34. Khi tracing chỉ lấy mẫu 1%, điều gì cần giữ để mandatory audit vẫn đầy đủ?
35. Các trường nào trong JWT, session cookie hoặc signed URL không được đưa vào authorization log?
36. Có thể giữ actor/resource IDs trong security audit không, và cần điều kiện truy cập nào?
37. Sự khác biệt giữa debug log và protected audit log có integrity verification là gì?
38. Một hash chain hoặc WORM store có tự phát hiện business action chưa từng được log không?
39. Transactional outbox giúp tránh cửa sổ nào giữa business commit và audit event?
40. Vì sao outbox committed không đồng nghĩa audit event đã được anchored độc lập?
41. Khi collector timeout hoặc mất ACK, event retry cần dùng identity nào?
42. Làm sao phát hiện một GraphQL resolver hoặc CLI route đã bypass PEP và không ghi decision event?
43. Các tín hiệu nào giúp phân biệt `DENY` tăng vì cross-tenant probing với PDP timeout?
44. Tại sao cần theo dõi cả privileged ALLOW events chứ không chỉ DENY?
45. Một policy rollout có DENY rate tăng liệu luôn là bug không? Cần thêm những dữ liệu nào?
46. Khi authorization log có `PERMIT` nhưng object access log cho thấy không hề đọc file, kết luận gì là hợp lý?
47. Khi business side effect tồn tại nhưng không tìm được authorization event, nên xử lý và điều tra thế nào?
48. Đâu là bằng chứng giúp security team kiểm actor, executor, policy version và business outcome của một export?
49. Khi verifier không chạy và `integrity_mismatch=0`, vì sao dashboard không chứng minh log an toàn?
50. Mỗi lần debug authorization, làm sao giữ privacy và không tiết lộ các điều kiện policy nhạy cảm cho client?
51. Negative integration test nào chứng minh một `DENY` thực sự không đọc/chia sẻ dữ liệu?
52. Vì sao chỉ test hàm `canAccess()` trả false không chứng minh route đã được bảo vệ?
53. Khi sửa một audit event sai do bug, vì sao cần correction/annotation thay vì overwrite evidence?
54. ADR về authorization decision logging cần ghi những chính sách sampling, retention, fail-secure và provenance nào?

**Ghi nhớ:** **Log quyết định authorization** phải phản ánh một **quyết định đã được đánh giá và cưỡng chế tại đúng ranh giới quyền**, không phải chỉ HTTP status hoặc dòng debug. Ghi **verified actor/executor, action, scoped resource/tenant, policy version, evaluation, final enforcement, reason code và correlation**; phân biệt PERMIT với operation COMMITTED, DENY với INDETERMINATE, quyết định tại enqueue với execution. **Không tin client headers/trace baggage, không ghi raw credentials hoặc dữ liệu nhạy cảm**, và không để logging lỗi làm hệ thống fail-open. Kết hợp protected audit, metrics có cardinality giới hạn, tracing, source completeness checks và negative tests ở runtime để bảo đảm người có quyền mới thực sự được hành động — và các sự cố quyền có thể được điều tra bằng bằng chứng đáng tin.
