# Audit break-glass

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Giải thích **break-glass access** là gì, khi nào hợp lệ và vì sao đây là cơ chế **truy cập đặc quyền khẩn cấp**, không phải lối tắt bỏ qua toàn bộ authorization.
2. Xác định người kích hoạt, người phê duyệt, người thực thi, principal/workload, action, tài nguyên, tenant và ngữ cảnh khẩn cấp để tạo một **audit trail có thể truy nguyên**.
3. Phân biệt **yêu cầu kích hoạt – quyết định cấp quyền – session/grant active – thao tác đặc quyền – execution outcome – thu hồi – hậu kiểm**; không đánh đồng PERMIT với hành động đã thành công.
4. Thiết kế audit events có tính đầy đủ, bất biến/tamper-evident, độ bền, privacy, retention và kiểm soát người xem bằng PEP/PDP.
5. Xử lý các trường hợp **IdP/SIEM/audit sink mất kết nối**, TTL/JIT, MFA, separation of duties, tenant isolation, background job, replay và race/revocation mà không âm thầm fail open.
6. Xây dựng mô hình TypeScript, SQL transaction/outbox, sơ đồ, detector, runbook điều tra, checklist và các bài kiểm thử cho hệ thống quản lý break-glass.

## 1. Break-glass là gì và vì sao phải audit đặc biệt?

**Break-glass** là cơ chế đặc biệt cho phép một chủ thể được ủy quyền thực hiện **hành động khẩn cấp** vượt quyền thông thường trong **phạm vi, thời gian và điều kiện được kiểm soát**. Tên gọi mượn hình ảnh “đập kính trong trường hợp khẩn cấp”: dùng khi hậu quả của việc không thể hành động đủ lớn, không phải một chế độ admin thuận tiện.

Ví dụ trong nền tảng SaaS nhiều tenant:

```text
Tenant North
  user:lan       owner document:D42, editor@North
  user:mai       incident responder@North, KHÔNG là owner D42
  document:D42   chứa cấu hình khôi phục quan trọng, status=locked

Tenant South
  user:hoa       owner document:D99, editor@South
  document:D99   private, classification=restricted

Incident INC-442:
  North bị khóa nhầm toàn bộ ACL của document:D42,
  luồng phê duyệt bình thường không khả dụng.

Break-glass request BG-442:
  operator = user:mai
  tenant   = North
  resource = document:D42
  actions  = [document:acl:repair, document:read:recovery-metadata]
  reason   = INCIDENT_RECOVERY
  incident = INC-442
  expires  = 15 phút sau activation
```

Mai **không có quyền sửa ACL D42 ở chế độ bình thường**. Một grant break-glass hợp lệ có thể cấp quyền tạm thời cho Mai khôi phục ACL D42 ở North, nhưng **không** cấp quyền xem D99@South, xuất toàn bộ tài liệu, tạo API key admin, xóa audit hoặc giữ session sau khi hết hạn.

**Audit break-glass** là toàn bộ chứng cứ đáng tin cậy về **ai đã kích hoạt quyền khẩn cấp, vì sao, theo authority nào, đã làm gì, đối với tài nguyên nào, kết quả thực tế, quyền đã hết hiệu lực ra sao và ai đã hậu kiểm**.

> Trọng tâm: **kiểm soát ở thời điểm thực thi** và **chứng cứ có thể kiểm tra sau sự cố** đều cần thiết. Một nút “Emergency access” hiển thị trên UI không thay thế authorization hoặc audit.

## 2. Break-glass khác role admin, JIT và impersonation

| Cơ chế | Mục đích | Phạm vi và thời hạn | Yêu cầu audit |
| --- | --- | --- | --- |
| **Role bình thường** | Công việc hằng ngày | Theo membership/grant thông thường | Action, resource, decision, outcome |
| **JIT privileged access** | Nâng quyền ngắn hạn có kế hoạch hoặc theo ticket | Action/resource/TTL được duyệt | Request, approver, activation, sử dụng, expiry |
| **Break-glass** | Phục hồi hoạt động trong tình huống khẩn cấp, có ngoại lệ được định nghĩa | Hẹp nhất khả thi; TTL ngắn; có thể có ngoại lệ approval nhưng hậu kiểm bắt buộc | **Mọi bước và mọi hành động**, alert gần thời gian thực, kiểm tra độc lập |
| **Impersonation/support mode** | Hỗ trợ trải nghiệm người dùng bằng identity context được kiểm soát | “acting as” với authority riêng | Actor thật, subject được đại diện, lý do, action |
| **Platform admin** | Quản trị hạ tầng và cấu hình nền tảng | Chức năng quản trị cụ thể | Không mặc định được xem dữ liệu mọi tenant |

Break-glass **không có nghĩa “user được giả làm superadmin”**. Nếu hệ thống cần impersonation, audit phải lưu **operator thật** và **đối tượng được đại diện**; không được thay `actorId` trong log thành owner để che danh tính người thao tác.

JIT và break-glass có thể chia sẻ một hệ thống cấp grant, nhưng policy khác nhau: một emergency thực sự có thể không đợi được approver trực tuyến. Trường hợp đó cần cơ chế được **chuẩn bị/phê duyệt trước theo policy**, MFA/cryptographic protection, thông báo độc lập ngay khi dùng, phạm vi cực hẹp, TTL và **post-access review**, không tuyên bố “không cần kiểm soát”.

## 3. Nguyên tắc cốt lõi của audit break-glass

1. **Deny by default**: Không có emergency grant hợp lệ, không thể thay quyền bình thường bằng `breakGlass=true`.
2. **Minimum necessary authority**: Grant đúng tenant, action, resource, trường và thời hạn; không cấp wildcard nếu có lựa chọn hẹp hơn.
3. **Verified actor**: Operator được xác thực mạnh, session/workload đã kiểm chứng, không lấy identity từ body.
4. **Purpose binding**: Grant gắn incident/ticket, reason code, justification và trạng thái khẩn cấp đã xác minh.
5. **Separation of duties (SoD)**: Người cấp, người dùng, người review/tamper audit phải được tách khi workflow cho phép; ngoại lệ cần hậu kiểm độc lập.
6. **Non-repudiation hỗ trợ bằng chứng**: Sử dụng event IDs, provenance, signature/hash/checkpoint khi phù hợp; không khẳng định chữ ký tự chứng minh danh tính nếu thiết bị/khóa có thể bị chiếm.
7. **Comprehensive audit**: Theo dõi không chỉ activation mà cả reads/writes, denied attempts, exports, API/worker jobs, end và review.
8. **Immutable/tamper-evident evidence**: Operator emergency không được sửa, tắt hay purge bằng chứng về chính mình.
9. **Prompt detection**: Thông báo SOC/on-call độc lập khi kích hoạt và khi hành động vượt scope/nhạy cảm.
10. **Automatic expiry/revocation**: Grant hết hạn hoặc incident kết thúc phải mất quyền thực tế; cache/session/queue không được giữ stale PERMIT.
11. **Privacy and data minimization**: Audit đủ điều tra nhưng không sao chép raw secret, payload, bệnh án, PII hoặc toàn bộ tài liệu.
12. **Fail-safe under outage**: Nếu IdP hoặc audit sink hỏng, sử dụng phương án khẩn cấp đã được thiết kế trước; không tạo “allow all if logging fails”.

## 4. Vòng đời của một phiên break-glass

```mermaid
flowchart TD
    A[Incident được khai báo] --> B[Request BG với actor, tenant, resource, action, TTL]
    B --> C[Kiểm operator eligibility + identity/MFA + reason]
    C --> D{Approval policy}
    D -->|Approver có mặt| E[Independent approval]
    D -->|Pre-authorized emergency path| F[Justified emergency exception]
    E --> G[Grant được phát hành và activation audit]
    F --> G
    G --> H[Short-lived scoped session / token]
    H --> I[PEP kiểm từng action + scope + grant + TTL]
    I --> J[Business commit + audit outcome / outbox]
    J --> K[Realtime alert + retained evidence]
    K --> L[Revoke/expire/end session + cleanup]
    L --> M[Independent post-access review]
    M --> N[Lessons learned + remediation]
```

**Các trạng thái khác nhau phải có event khác nhau:**

```text
REQUESTED -> APPROVED/PREAUTHORIZED -> ACTIVATED
          -> USED (0..N per-operation decisions/outcomes)
          -> REVOKED / EXPIRED / COMPLETED
          -> REVIEW_PENDING -> REVIEWED / ESCALATED

REQUESTED -> DENIED
ACTIVATED -> REVOCATION_FAILED?  (cần alert/khắc phục)
ACTIVATED -> LOGGING_DEGRADED?   (cần response theo policy)
```

Đừng ghi `break_glass_success` khi mới có `GRANT_ACTIVATED`. Quyết định được cấp quyền và việc D42 đã được sửa ACL thành công là **hai sự kiện**; session có thể chưa dùng, thao tác có thể rollback hoặc chỉ đọc metadata.

## 5. Subject – action – resource – context trong emergency

| Yếu tố | Ví dụ | Nguồn có thẩm quyền |
| --- | --- | --- |
| **Subject** | `user:mai` (incident responder) | IdP/session verifier với MFA và trạng thái account |
| **Workload** | `documents-api`, `recovery-worker` | Workload identity/mTLS/service token |
| **Action** | `document:acl:repair` | Route/command/RPC mapping ở server |
| **Resource** | `document:D42` | Documents DB, tenant/object owner/status hiện hành |
| **Tenant** | `North` | IAM membership + DB resource tenant |
| **Emergency grant** | `BG-442` | Grant service đã ký/ghi bền vững, active, TTL, scope |
| **Purpose** | `INC-442`, `INCIDENT_RECOVERY` | Incident system / approved emergency workflow |
| **Context** | session age, MFA, device, time, risk, channel | Session/IdP/device posture/PIP/clock server |
| **Policy** | `break-glass-policy-v7` | PAP/PDP configuration đã verify |
| **Execution** | repaired/rolled-back/blocked | Database, outbox, worker/domain outcome |

**Một emergency grant không phải role vĩnh viễn.** Nó là một authority có phạm vi hẹp, điều kiện và vòng đời riêng. Actor vẫn có identity thật và quyền thông thường, nhưng action chỉ được phép qua **normal authorization OR break-glass policy được định nghĩa riêng** — không được OR với một cờ không được xác minh.

### Ranh giới tenant và object

Nếu Mai có emergency grant cho D42@North, các phép thử sau **phải DENY**:

- `document:acl:repair` cho D99@South.
- `document:delete` đối với D42 dù là cùng tenant/resource nhưng ngoài action allowlist.
- `document:read:raw` của D42 nếu grant chỉ cho `read:recovery-metadata`.
- `tenant:grant-role` cho chính Mai hoặc người khác, nếu grant chỉ được sửa ACL của D42.
- `audit:delete` hoặc `log:disable`, kể cả khi operator có broker/DB admin credential từ công việc khác.

**Resource/tenant trong URL chỉ là selector**, không phải bằng chứng. PEP phải load D42 với tenant scoped lookup, kiểm trạng thái object, account/session/grant và không nhận `resourceOwnerId`/`tenantId` từ raw request body làm grant authority.

## 6. Các vai trò và nguyên tắc phân tách nhiệm vụ

| Principal | Chức năng | Không tự động được làm |
| --- | --- | --- |
| **Incident commander** | Xác nhận tình huống khẩn cấp, điều phối response | Dùng mọi emergency grant |
| **Emergency operator** | Kích hoạt và dùng quyền tạm thời | Tự phê duyệt nếu policy đòi independent approval |
| **Approver** | Xác nhận scope, necessity, TTL | Không được thay operator làm actor trong audit |
| **Grant service** | Phát hành/revoke grant có policy | Không cấp wildcard khi request chỉ xin một object |
| **Target service PEP** | Kiểm action/resource/tenant tại thời điểm dùng | Không bỏ kiểm object vì token có emergency claim |
| **Workload/worker** | Thực thi tác vụ đã được cấp phép và chưa revoke | Dùng service account vượt grant gốc |
| **Audit collector/store** | Nhận chứng cứ, đảm bảo integrity/retention | Thay đổi policy/permissions của target resource |
| **Security analyst/reviewer** | Điều tra sử dụng, kiểm hậu kiểm | Sửa/xóa raw audit của ca mình đánh giá |
| **Tenant data owner** | Xác nhận resource scope/việc phục hồi | Suy đoán actor dựa trên chủ sở hữu dữ liệu |

**SoD trước và sau:** Trong tình huống lý tưởng, Mai không thể vừa xin, vừa approve, vừa thực thi và vừa đánh dấu `REVIEWED`. Nếu sự cố làm approver không thể liên lạc, emergency path phải **định nghĩa sẵn** về điều kiện, người đủ điều kiện dùng, mức cảnh báo và người bắt buộc hậu kiểm.

Không xem trường `approverId` trong JSON request là một chữ ký phê duyệt. Server phải lấy approval record có trạng thái, timestamp, operator/action/resource/tenant scope và verifier thật.

## 7. Quyền break-glass khác quyền đọc audit

| Action phía server | Resource | Guard |
| --- | --- | --- |
| `bg:request` | Emergency request | Operator eligibility và reason |
| `bg:approve` | Request | Approver scope + SoD |
| `bg:activate` | Scoped grant | MFA, incident context, active TTL, approval/preauthorization |
| `bg:revoke` | Active grant | Operator/incident commander/security policy |
| `bg:extend` | Grant | **Đánh giá lại** và approval mới nếu cần, không gia hạn thầm |
| `document:acl:repair` | D42@North | Active BG grant đúng action/resource/tenant + transaction guard |
| `audit:bg:summary:read` | Timeline summary North | Read-only SOC/tenant scope |
| `audit:bg:evidence:read` | Sensitive evidence | Permission riêng + purpose/approval khi cần |
| `audit:bg:export` | Evidence export | Action riêng, protected destination/retention |
| `audit:bg:review` | Break-glass case | Reviewer độc lập và evidence complete |
| `audit:bg:retention:admin` | Policy/retention | Governance riêng, không cấp cùng emergency role |

Một người có `bg:activate` **không tự có** `audit:bg:export`, `audit:bg:delete` hay `document:read:raw`. Một SOC analyst có quyền đọc evidence không tự được cấp quyền khôi phục ACL tài liệu.

## 8. Các nhóm sự kiện audit bắt buộc

| Event type | Thời điểm | Bằng chứng quan trọng |
| --- | --- | --- |
| `bg.requested` | Operator tạo yêu cầu | Actor, incident, scope, reason, TTL, requestId |
| `bg.request.denied` | Request không hợp lệ | Actor, reason, scope, policyVersion |
| `bg.approved` | Approver quyết định | Approver thực, decision, grant scope, TTL |
| `bg.preauthorized_exception_used` | Bỏ được bước approval trực tuyến theo policy | Emergency policy ID, condition, notification |
| `bg.activation.denied` | MFA/incident/policy không đáp ứng | Actor, reason, không phát token/grant |
| `bg.activated` | Grant active | grantId, actor, tenant/resource/actions, expiry/epoch |
| `bg.session.started` | Phiên đặc quyền bắt đầu | session ID fingerprint, device/channel/workload |
| `bg.operation.decision` | Mỗi action từ PEP | Subject, action, resource, effect, policyVersion |
| `bg.operation.outcome` | Sau read/commit/delivery | Success/failure/rollback, transaction/resource version |
| `bg.scope.violation.denied` | Thử ngoài grant | Action/resource/tenant bị từ chối, alert |
| `bg.session.ended` | Phiên kết thúc | Last activity, close reason, cleanup result |
| `bg.revoked / expired` | Quyền mất hiệu lực | Revoke actor, reason, effective epoch/time |
| `bg.revoke.propagation_failed` | Node/worker không cập nhật revoke | Affected service/node, action đã chặn? |
| `bg.audit.pipeline.degraded` | Evidence sink không khỏe | Missing lag/buffer/backpressure, contingency mode |
| `bg.review.requested` | Đưa case vào hậu kiểm | Reviewer/owner, deadline, evidence index |
| `bg.reviewed` | Reviewer kết luận | Independent reviewer, findings, follow-up, approval |
| `bg.review.overdue` | Quá thời hạn hậu kiểm | Escalation/owner, không xóa case |

**Sự kiện không phải tất cả đều có từ đầu.** Nếu activation hợp lệ nhưng operator không thực hiện bất kỳ action nào, audit vẫn phải ghi activation, session, expiry/end và review. Nếu action bị DENY, vẫn cần ghi đúng reason và **không có side effect**.

## 9. Sơ đồ tương tác: activation đến operation và hậu kiểm

```mermaid
sequenceDiagram
    actor M as Mai - Emergency operator
    participant IAM as IdP / Session verifier
    participant BG as Break-glass PEP + Grant service
    participant AP as Approval / Incident PIP
    participant DOC as Documents service PEP/PDP
    participant DB as Documents DB + Outbox
    participant AUD as Audit store / SOC
    actor R as Independent reviewer
    M->>IAM: Authenticate + fresh MFA
    M->>BG: Activate BG-442 for D42@North
    BG->>AP: Verify approval or preauthorized exception
    BG->>BG: Check actor, scope, incident, TTL, SoD
    alt Not eligible
        BG-->>M: DENY, no grant
        BG->>AUD: activation.denied
    else Eligible
        BG->>BG: Persist scoped grant + activation audit
        BG-->>M: Short-lived scoped BG session
        BG->>AUD: activated + notify independently
        M->>DOC: Repair ACL on D42
        DOC->>IAM: Verify Mai identity and session
        DOC->>BG: Verify grant status/epoch/scope
        DOC->>DOC: PDP decision for exact action/resource
        alt DENY or stale
            DOC-->>M: Safe error
            DOC->>AUD: operation.decision DENY
        else PERMIT
            DOC->>DB: Transaction-scoped guard + authorized update
            DB-->>DOC: Commit or rollback with outbox
            DOC->>AUD: operation outcome + evidence
            DOC-->>M: Response after commit
        end
    end
    BG->>AUD: Expiry/revoke + session cleanup
    AUD-->>R: Protected evidence timeline
    R->>AUD: Independent review + findings
```

Đường `BG -> AUD` bất đồng bộ trong sơ đồ **không tự bảo đảm delivery tức thời**. Thiết kế phải ghi rõ event nào là **điều kiện bắt buộc trước khi activation/commit**, event nào đi qua outbox để vận chuyển sau, và điều gì xảy ra nếu collector/SIEM gián đoạn. Một dashboard có thể hiện chậm vài giây; không được suy rằng thiếu event trên dashboard = action không xảy ra.

## 10. Audit envelope: dữ liệu tối thiểu nhưng có liên kết

Một event chuẩn cần nhận diện **phần đã được xác minh** và không mất actor chain:

```json
{
  "schemaVersion": 1,
  "eventId": "bg-event-019",
  "eventType": "bg.operation.outcome",
  "occurredAt": "2026-11-28T12:01:02Z",
  "emitterService": "documents-api",
  "verifiedActorId": "user:mai",
  "principalType": "user",
  "workloadId": "documents-api",
  "tenantId": "North",
  "resourceType": "document",
  "resourceFingerprint": "hmac-document-42",
  "action": "document:acl:repair",
  "incidentId": "INC-442",
  "grantId": "BG-442",
  "breakGlassSessionId": "bgs-442",
  "authorizationEffect": "PERMIT",
  "policyVersion": "break-glass-policy-v7",
  "grantVersion": 4,
  "authorizationEpoch": 12,
  "executionOutcome": "committed",
  "requestId": "req-091",
  "operationId": "op-091",
  "transactionId": "tx-091",
  "approvalId": "ap-442",
  "reasonCode": "INCIDENT_RECOVERY"
}
```

### Ý nghĩa các khóa liên kết

| Khóa | Mục đích | Quy tắc |
| --- | --- | --- |
| `eventId` | Dedupe và integrity event | Server-generated, unique, không dựa vào client |
| `requestId / operationId` | Correlate quyết định với business outcome | Phân biệt sub-operation trong một HTTP request |
| `transactionId / jobId` | Đối chiếu DB/queue/outbox với audit | Nguồn là service thực thi, không do UI tự khai |
| `grantId + grantVersion` | Chứng minh quyền dùng tại thời điểm action | Nạp từ grant store hoặc token đã verify + status |
| `breakGlassSessionId` | Nối actions trong một session | Fingerprint/pseudonymize, không ghi session bearer token |
| `incidentId` | Lý do ngoại lệ | Từ workflow có thẩm quyền |
| `policyVersion + authorizationEpoch` | Tái hiện rules/revocation | Không nhận header `policy=old` từ operator |
| `resourceFingerprint` | Đối chiếu thao tác resource mà hạn chế lộ ID | HMAC có key protection/tenant scope |
| `authorizationEffect` | PDP/PEP cho phép hay từ chối | Không tự suy từ HTTP response |
| `executionOutcome` | Thao tác đã commit, rollback hay bị chặn | Không nhầm với PERMIT |

**Audit cần chứng minh “ai, vì sao, được phép gì, đã làm gì và hậu quả”**, nhưng không nên sao chép tài liệu gốc, raw secrets, email nạn nhân hoặc request body vào log. Khi cần chi tiết để điều tra, lưu **tham chiếu tới evidence được bảo vệ riêng** với authorization và retention.

## 11. Mô hình dữ kiện TypeScript: tách nguồn quyền bình thường và emergency

Các ví dụ là **pseudocode có hợp đồng rõ**, không phải một hệ thống đã triển khai đầy đủ cryptographic verifier, IAM, database, transport hay SIEM. Dữ kiện trong type chỉ đáng tin sau khi server đã xác minh nguồn.

```ts
type Effect = "PERMIT" | "DENY" | "INDETERMINATE";
type EmergencyAction =
  | "document:acl:repair"
  | "document:read:recovery-metadata";
type PrivilegedAction =
  | EmergencyAction
  | "document:read:raw"
  | "document:export"
  | "document:delete"
  | "tenant:grant-role"
  | "audit:delete";
type BreakGlassState =
  | "requested" | "approved" | "activated"
  | "revoked" | "expired" | "completed";

type VerifiedPrincipal = {
  id: string;
  active: boolean;
  principalType: "user" | "workload";
  audience: "documents-api";
  sessionId: string;
  sessionEpoch: number;
  sessionExpiresAtMs: number;
  mfaVerifiedAtMs: number | null;
};
type OperatorEligibility = {
  operatorId: string;
  tenantId: string;
  active: boolean;
  responderRole: "incident-responder" | "none";
  expiresAtMs: number;
  version: number;
};
type Tenant = {
  id: string;
  status: "active" | "suspended";
};
type Document = {
  id: string;
  tenantId: string;
  status: "locked" | "active" | "archived";
  classification: "internal" | "restricted";
  version: number;
};
type Incident = {
  id: string;
  tenantId: string;
  status: "declared" | "active" | "resolved";
  severity: "high" | "critical";
  purpose: "INCIDENT_RECOVERY";
  version: number;
};
type EmergencyGrant = {
  id: string;
  operatorId: string;
  tenantId: string;
  resourceType: "document";
  resourceId: string;
  actions: readonly EmergencyAction[];
  incidentId: string;
  // Tính trên immutable canonical scope; server phải verify khi load.
  scopeDigest: string;
  activatedForSessionId: string;
  activatedForSessionEpoch: number;
  state: BreakGlassState;
  issuedAtMs: number;
  activatedAtMs: number | null;
  expiresAtMs: number;
  version: number;
  authorizationEpoch: number;
  approvalId: string | null;
  preauthorizedExceptionId: string | null;
};
type Approval = {
  id: string;
  approverId: string;
  operatorId: string;
  grantId: string;
  tenantId: string;
  resourceId: string;
  incidentId: string;
  approvedScopeDigest: string;
  status: "approved" | "revoked" | "expired";
  notBeforeMs: number;
  expiresAtMs: number;
  version: number;
};
type TrustedEmergencyPolicyState = {
  policyVersion: string;
  currentAuthorizationEpoch: number;
  emergencyFlowEnabled: boolean;
  auditSafetyMode: "healthy" | "protected-spool" | "unavailable";
};
type OperationContext = {
  action: PrivilegedAction;  // Gắn tại route/handler phía server.
  requestedTenantId: string;
  resourceId: string;
  grantId: string;           // Selector; không tự là proof.
  nowMs: number;             // Clock server/DB tin cậy.
  purposeCode: "INCIDENT_RECOVERY";
};
type BreakGlassFacts = {
  principal: VerifiedPrincipal | null;
  operatorEligibility: OperatorEligibility | null;
  tenant: Tenant | null;
  document: Document | null;
  incident: Incident | null;
  grant: EmergencyGrant | null;
  approval: Approval | null;
  policy: TrustedEmergencyPolicyState | null;
  context: OperationContext | null;
};
type Decision = {
  effect: Effect;
  reason: string;
  policyVersion: string;
  grantId: string | null;
  grantVersion: number | null;
  authorizationEpoch: number | null;
  obligations: readonly (
    "audit-required" | "session-bound" | "no-data-export"
  )[];
};

const MAX_EMERGENCY_SESSION_MS = 15 * 60 * 1000;
const MFA_MAX_AGE_MS = 5 * 60 * 1000;
function isTime(n: unknown): n is number {
  return typeof n === "number" &&
    Number.isSafeInteger(n) && n >= 0;
}
function isId(n: unknown): n is string {
  return typeof n === "string" && n.length > 0 && n.length <= 128;
}
function answer(
  effect: Effect, reason: string,
  facts: BreakGlassFacts,
  obligations: Decision["obligations"] = []
): Decision {
  return {
    effect, reason,
    policyVersion: facts.policy?.policyVersion ?? "unknown",
    grantId: facts.grant?.id ?? null,
    grantVersion: facts.grant?.version ?? null,
    authorizationEpoch:
      facts.policy?.currentAuthorizationEpoch ?? null,
    obligations,
  };
}
```

**Định nghĩa purpose/code phải được chuẩn hóa**, không để operator nhập JSON tự tạo action, role, tenant, resource hoặc emergency policy. Request có thể nêu incident ID và grant ID như **selector**; server phải đối chiếu đến record đã được tạo qua workflow đáng tin.

## 12. PDP cho thao tác sử dụng grant break-glass

```ts
function authorizeBreakGlassOperation(
  f: BreakGlassFacts
): Decision {
  const { principal: p, operatorEligibility: eligible,
    tenant, document: doc, incident, grant: g,
    approval, policy: ps, context: c } = f;

  if (!c || !isId(c.requestedTenantId) ||
      !isId(c.resourceId) || !isId(c.grantId) ||
      !isTime(c.nowMs) ||
      c.purposeCode !== "INCIDENT_RECOVERY" ||
      ![
        "document:acl:repair",
        "document:read:recovery-metadata",
        "document:read:raw",
        "document:export", "document:delete",
        "tenant:grant-role", "audit:delete",
      ].includes(c.action)) {
    return answer("DENY", "INVALID_ACTION_OR_CONTEXT", f);
  }
  if (!ps || ps.emergencyFlowEnabled !== true ||
      !isTime(ps.currentAuthorizationEpoch) ||
      !isId(ps.policyVersion) ||
      ps.auditSafetyMode === "unavailable") {
    return answer("INDETERMINATE", "POLICY_OR_AUDIT_UNAVAILABLE", f);
  }
  if (!p || !p.active || p.principalType !== "user" ||
      p.audience !== "documents-api" ||
      !isId(p.id) || !isId(p.sessionId) ||
      !isTime(p.sessionEpoch) ||
      !isTime(p.sessionExpiresAtMs) ||
      p.sessionExpiresAtMs <= c.nowMs ||
      !isTime(p.mfaVerifiedAtMs) ||
      p.mfaVerifiedAtMs > c.nowMs ||
      c.nowMs - p.mfaVerifiedAtMs > MFA_MAX_AGE_MS) {
    return answer("DENY", "OPERATOR_SESSION_OR_MFA_INVALID", f);
  }
  if (!eligible || !eligible.active ||
      eligible.operatorId !== p.id ||
      eligible.tenantId !== c.requestedTenantId ||
      eligible.responderRole !== "incident-responder" ||
      !isTime(eligible.expiresAtMs) ||
      eligible.expiresAtMs <= c.nowMs ||
      !isTime(eligible.version)) {
    return answer("DENY", "EMERGENCY_OPERATOR_INELIGIBLE", f);
  }
  if (!tenant || tenant.id !== c.requestedTenantId ||
      // Tenant suspended có thể có recovery action riêng,
      // nhưng ví dụ này chỉ xử lý tenant active.
      tenant.status !== "active" ||
      !doc || doc.id !== c.resourceId ||
      doc.tenantId !== tenant.id ||
      !isTime(doc.version) ||
      doc.status !== "locked") {
    return answer("DENY", "TENANT_OR_RESOURCE_NOT_ELIGIBLE", f);
  }
  if (!incident || incident.status !== "active" ||
      incident.tenantId !== tenant.id ||
      incident.severity !== "critical" ||
      incident.purpose !== c.purposeCode ||
      !isTime(incident.version)) {
    return answer("DENY", "INCIDENT_NOT_ACTIVE_OR_QUALIFIED", f);
  }
  if (!g || g.id !== c.grantId ||
      g.operatorId !== p.id ||
      g.tenantId !== tenant.id ||
      g.resourceType !== "document" ||
      g.resourceId !== doc.id ||
      g.incidentId !== incident.id ||
      !isId(g.scopeDigest) ||
      g.activatedForSessionId !== p.sessionId ||
      !isTime(g.activatedForSessionEpoch) ||
      g.activatedForSessionEpoch !== p.sessionEpoch ||
      g.state !== "activated" ||
      !isTime(g.version) ||
      !isTime(g.authorizationEpoch) ||
      g.authorizationEpoch !== ps.currentAuthorizationEpoch ||
      !isTime(g.issuedAtMs) ||
      !isTime(g.activatedAtMs) ||
      !isTime(g.expiresAtMs) ||
      g.activatedAtMs > c.nowMs ||
      g.expiresAtMs <= c.nowMs ||
      g.activatedAtMs < g.issuedAtMs ||
      g.expiresAtMs - g.activatedAtMs > MAX_EMERGENCY_SESSION_MS ||
      !Array.isArray(g.actions)) {
    return answer("DENY", "BREAK_GLASS_GRANT_INVALID", f);
  }

  // Approval/exception là authority được xác minh từ workflow.
  // Trong demo, nếu approval đã được ghi, nó phải còn valid.
  const standardApprovalValid = !!approval &&
    isId(g.approvalId) && approval.id === g.approvalId &&
    approval.status === "approved" &&
    approval.operatorId === p.id &&
    approval.grantId === g.id &&
    approval.tenantId === tenant.id &&
    approval.resourceId === doc.id &&
    approval.incidentId === incident.id &&
    approval.approvedScopeDigest === g.scopeDigest &&
    approval.approverId !== p.id &&
    isId(approval.approverId) &&
    isTime(approval.notBeforeMs) &&
    isTime(approval.expiresAtMs) &&
    isTime(approval.version) &&
    approval.notBeforeMs <= c.nowMs &&
    approval.expiresAtMs > c.nowMs;
  // Helper này kiểm exception pre-authorized đã tồn tại, chữ ký,
  // operator eligibility/scope, incident, TTL, SoD post-review
  // và notification policy, không tin g.preauthorizedExceptionId.
  const emergencyExceptionValid =
    isId(g.preauthorizedExceptionId) &&
    verifiedPreauthorizedEmergencyException(f);
  if (!standardApprovalValid && !emergencyExceptionValid) {
    return answer("DENY", "APPROVAL_OR_EXCEPTION_NOT_VALID", f);
  }

  const isAllowedEmergencyAction =
    c.action === "document:acl:repair" ||
    c.action === "document:read:recovery-metadata";
  if (!isAllowedEmergencyAction ||
      !g.actions.includes(c.action as EmergencyAction)) {
    return answer("DENY", "ACTION_OUTSIDE_EMERGENCY_SCOPE", f);
  }
  if (ps.auditSafetyMode !== "healthy" &&
      ps.auditSafetyMode !== "protected-spool") {
    return answer("INDETERMINATE", "AUDIT_SAFETY_NOT_VERIFIED", f);
  }
  return answer("PERMIT", "SCOPED_EMERGENCY_ACCESS", f, [
    "audit-required", "session-bound", "no-data-export",
  ]);
}
```

### 12.1. Vì sao không gọi thẳng “emergency=true ⇒ PERMIT”?

PDP minh họa kiểm **đồng thời**:

- Operator và fresh MFA; account/session còn active.
- Role incident responder cho **đúng tenant**, chưa hết hạn.
- Incident critical và active, purpose đúng.
- Resource D42 thực thuộc North, ở trạng thái locked.
- Grant active, đúng operator, incident, tenant, object, action, TTL ngắn, epoch hiện hành.
- Approval độc lập đang còn hiệu lực **hoặc exception đã được phê duyệt sẵn và xác minh**.
- Audit safety mode đáp ứng policy.

**PDP không chứng minh verifier đã chạy**: `verifiedPreauthorizedEmergencyException` là helper bắt buộc cần hiện thực và test; bỏ trống rồi trả `true` là lỗ hổng đặc quyền. Một thiết kế production nên chuẩn hóa exception dưới dạng **signed/authoritative grant record có scope**, không dùng một cờ Boolean do operator tự khai.

`scopeDigest` phải được tạo từ **canonical immutable scope** (operator, tenant, resource, action set, incident, privilege ceiling và các điều kiện approval liên quan) và xác minh lại khi nạp grant; không được sửa `g.actions` hoặc resource rồi giữ nguyên digest để dùng lại approval. `activatedForSessionId/activatedForSessionEpoch` ràng buộc emergency grant với đúng session đã xác thực; nếu sản phẩm hỗ trợ nhiều thiết bị/session, phải có policy cấp authority mới cho từng session chứ không bỏ kiểm tra này.

### 12.2. Chú ý về audit mode

Ví dụ cho phép mode `protected-spool` nếu nó là **kênh ghi evidence bền vững, đã xác minh, có giới hạn dung lượng và khả năng chuyển tiếp/hậu kiểm**. Điều này **không** có nghĩa dùng một log file thường trong RAM rồi vẫn cho truy cập. Khi nguồn chứng cứ bảo vệ không sẵn sàng và không có phương án đã phê duyệt, không PERMIT. Những hệ thống khẩn cấp có yêu cầu tính mạng/availability đặc biệt phải có thiết kế riêng, đã được risk-assessed và kiểm thử thay vì tự đổi nhánh failure thành allow.

## 13. Activation grant: ghi chứng cứ trước khi quyền có hiệu lực

Activation là bước **cấp authority**, khác với **sử dụng authority**. Một workflow an toàn có thể:

1. Handler xác thực Mai bằng trusted session/MFA; parse request schema strict.
2. Lấy ticket/incident, eligibility, approval hoặc pre-authorized exception từ hệ thống có thẩm quyền.
3. PDP activation kiểm tenant/resource/action/TTL, SoD và quota (ví dụ một grant active trên một incident/resource).
4. Transaction ghi **grant status activated, session binding và `bg.activated` audit/outbox** atomically trong DB có cùng phạm vi transaction.
5. Chỉ sau commit mới trả activation receipt hoặc tạo scoped session/token.
6. Gửi **realtime notification độc lập** đến SOC/on-call qua outbox; nếu notification delivery trễ, phải có health/lag alert.
7. Lưu grant ID và version/epoch để PEP ở documents-service kiểm lại từng action.

Nếu grant store và audit event store ở hai hệ thống không chia sẻ transaction, phải dùng **durable activation intent + outbox/reconciliation** hoặc cơ chế tương đương. Không cấp token có hiệu lực trước khi ghi nhận bằng chứng activation theo yêu cầu policy.

```ts
// PSEUDOCODE: API không chấp nhận actorId/role/scope do client khai.
async function activateBreakGlassHandler(request) {
  const session = await verifyEmergencyOperatorSession(request);
  if (!session) return http(401);
  const input = parseBreakGlassActivationStrict(request.body);
  if (!input.ok) return http(422);

  let facts;
  try {
    facts = await loadTrustedActivationFacts({
      operatorId: session.subjectId,
      verifiedSessionId: session.sessionId,
      incidentId: input.value.incidentId,
      requestedTenantId: input.value.tenantId,
      resourceType: "document",
      resourceId: input.value.documentId,
      requestedActions: input.value.actions,
      requestedTtlSeconds: input.value.ttlSeconds,
      nowMs: trustedServerNowMs(),
    });
  } catch {
    return http(503);
  }

  let activationDecision;
  try {
    activationDecision = authorizeBreakGlassActivation(facts);
  } catch {
    return http(503);
  }
  if (activationDecision.effect !== "PERMIT") {
    await recordActivationDenialSafely({
      operatorId: session.subjectId,
      decision: activationDecision,
      requestId: request.id,
    });
    return http(403);
  }

  try {
    const receipt = await activateGrantWithAuditTransaction({
      verifiedActorId: session.subjectId,
      verifiedSessionId: session.sessionId,
      requestedScope: activationDecision.approvedScope,
      incidentId: facts.incident.id,
      approvalId: facts.approval?.id ?? null,
      expectedIncidentVersion: facts.incident.version,
      expectedEligibilityVersion: facts.eligibility.version,
      nowMs: trustedServerNowMs(),
      // Helper kiểm lại facts/versions/TTL/epoch ở commit,
      // ghi grant + audit event/outbox, rồi trả receipt.
    });
    return http(201, {
      grantId: receipt.grantId,
      expiresAt: receipt.expiresAtIso,
      status: "ACTIVATED",
    });
  } catch (error) {
    return safeActivationFailure(error); // no grant on error.
  }
}
```

Đây là pseudocode có các helper chưa định nghĩa, **không tự chạy độc lập**. `authorizeBreakGlassActivation` khác `authorizeBreakGlassOperation`: activation tạo quyền mới, còn operation dùng grant đã active. Phải có policy riêng để người yêu cầu **không thể tự chọn arbitrary actions**, approver, tenant hay TTL lớn hơn ceiling.

## 14. PEP thao tác đặc quyền: trước khi thực hiện, trong transaction và sau commit

```ts
// PSEUDOCODE trong documents-service.
async function repairDocumentAclHandler(request) {
  const principal = await verifyPrincipalForDocumentsApi(request);
  if (!principal) return http(401);
  const path = parseDocumentPathStrict(request.params);
  const body = parseAclRepairPatchStrict(request.body);
  if (!path.ok || !body.ok) return http(422);

  const { tenantId, documentId } = path.value;
  // Grant ID là selector đã chuẩn hóa, KHÔNG phải bearer proof.
  const grantId = parseGrantSelectorStrict(request.headers);
  if (!grantId.ok) return http(403);

  let facts: BreakGlassFacts;
  try {
    facts = await loadTrustedBreakGlassFacts({
      verifiedPrincipal: principal,
      tenantId, documentId,
      grantId: grantId.value,
      action: "document:acl:repair",
      nowMs: trustedServerNowMs(),
    });
  } catch {
    return http(503);
  }
  if (!facts.document) return http(404);

  let decision: Decision;
  try {
    decision = authorizeBreakGlassOperation(facts);
  } catch {
    return http(503);
  }
  await emitRequiredDecisionAuditOrFail({
    actorId: principal.id, tenantId, documentId,
    grantId: grantId.value, requestId: request.id,
    action: "document:acl:repair", decision,
  });
  if (decision.effect !== "PERMIT") {
    return decision.effect === "INDETERMINATE"
      ? http(503) : http(403);
  }
  if (!hasAllRequiredObligations(decision.obligations)) {
    return http(503); // Không ignore audit/session/no-export.
  }

  try {
    const outcome = await repairAclInAuthorizedTransaction({
      verifiedActorId: principal.id,
      verifiedSessionId: principal.sessionId,
      tenantId, documentId,
      approvedGrantId: decision.grantId!,
      expectedGrantVersion: decision.grantVersion!,
      expectedAuthorizationEpoch: decision.authorizationEpoch!,
      expectedDocumentVersion: facts.document!.version,
      authorizedPatch: body.value,
      action: "document:acl:repair",
      // Server kiểm whitelist field/ACL modifications.
      // Guard grant/approval/incident/session/resource tại commit.
      // UPDATE + audit outcome + outbox cùng transaction.
      reauthorizeAtCommit: true,
    });
    return http(200, {
      status: "REPAIRED",
      operationId: outcome.operationId,
    });
  } catch (error) {
    return safeAclRepairError(error); // No success on rollback.
  }
}
```

**Lưu ý exception propagation:** `emitRequiredDecisionAuditOrFail` phải được bao trong error boundary/middleware fail-closed của service; nếu helper throw, không tiếp tục sửa ACL và không trả stacktrace. Với DENY, audit event phải ghi ngay cả khi không có DB transaction nghiệp vụ; với PERMIT, execution outcome phải phản ánh **commit/rollback thực tế**, không suy từ HTTP 200/403.

**PEP không được truyền `body.value` thành arbitrary ACL patch**. Schema chỉ cho phép thao tác khôi phục đã định nghĩa, ví dụ sửa các binding sai theo bản sao hợp lệ được xác minh; không cho thêm operator thành owner vĩnh viễn hoặc tạo grant admin bất biến. Nếu resource không còn `locked` ở lúc commit, transaction phải từ chối/re-evaluate thay vì dùng snapshot cũ.

## 15. SQL: scoped writes, CAS, audit và transactional outbox

Một giao thức thực thi có thể dùng database transaction để bảo đảm **thao tác được phép và audit outcome tương ứng** được commit cùng nhau:

```sql
BEGIN;

-- Giả định application đã xác minh actor/session/grant/MFA,
-- approval hoặc exception, incident, policy và audit safety mode.
-- Khóa các record có thể quản lý trong cùng DB transaction.
SELECT id, tenant_id, status, version
FROM documents
WHERE id = :document_id
  AND tenant_id = :authorized_tenant_id
FOR UPDATE;

SELECT id, operator_id, tenant_id, resource_id, incident_id,
       actions, scope_digest, activated_session_id,
       activated_session_epoch, state,
       version, authorization_epoch, expires_at
FROM break_glass_grants
WHERE id = :verified_grant_id
  AND operator_id = :verified_actor_id
  AND tenant_id = :authorized_tenant_id
  AND resource_id = :document_id
  AND activated_session_id = :verified_session_id
  AND activated_session_epoch = :verified_session_epoch
  AND state = 'activated'
  AND authorization_epoch = :expected_authorization_epoch
  AND expires_at > :trusted_server_now
FOR UPDATE;

-- Application kiểm action allowlist, incident/approval/session còn
-- hiệu lực, expected versions và authorization epoch hiện hành.
-- ACL change chỉ chứa cấu trúc khôi phục đã được policy cho phép.

UPDATE documents
SET acl_revision = :approved_acl_revision,
    status = 'active',
    version = version + 1
WHERE id = :document_id
  AND tenant_id = :authorized_tenant_id
  AND status = 'locked'
  AND version = :expected_document_version
RETURNING id, version;

-- Chỉ tiếp tục khi UPDATE trả đúng 1 dòng, và tất cả required
-- conditions đã được transaction guard xác minh.
INSERT INTO break_glass_operation_outcomes (
  event_id, operation_id, grant_id, verified_actor_id,
  tenant_id, resource_type, resource_id,
  action, authorization_effect, execution_outcome,
  policy_version, authorization_epoch, created_at
) VALUES (
  :server_event_id, :operation_id, :grant_id, :verified_actor_id,
  :authorized_tenant_id, 'document', :document_id,
  'document:acl:repair', 'PERMIT', 'committed',
  :policy_version, :authorization_epoch, :server_now
);

INSERT INTO security_audit_outbox (
  event_id, tenant_id, event_type, operation_id, safe_payload
) VALUES (
  :server_event_id, :authorized_tenant_id,
  'bg.operation.outcome', :operation_id, :sanitized_payload
);

COMMIT;
```

**SQL chỉ là skeleton, không thể chạy độc lập**: chưa có DDL/constraints và các bước guard do application/trusted PIP thực hiện. Nếu ACL update trả 0 rows, approval/grant hết hạn, epoch không còn khớp hoặc DB/audit insert lỗi, phải **ROLLBACK** và không emit outcome `committed`. Cùng một DB transaction không thể khóa tự động IdP ở xa; cần consistency/revocation contract và kiểm quyền tại điểm sử dụng.

### Những cơ chế nên có

- Unique `operationId` hoặc idempotency key bind actor+tenant+resource+action+grant để tránh double commit do HTTP retry.
- FK composite/row-level security theo `tenant_id` nếu kiến trúc cho phép, không chỉ dựa vào query ở controller.
- Version/CAS trên grant và resource; không để replay một `PERMIT` snapshot cũ sau khi revoke.
- Outbox relay at-least-once với eventId dedup ở collector; không ghi duplicate `operation committed` khi broker retry.
- Database audit/outbox có permission riêng; emergency operator không được xóa hoặc update các dòng này.
- Không ghi full ACL payload chứa identity/PII vào alert. Có thể lưu **before/after revision, diff digest và controlled evidence reference** để review.

## 16. Integrity của chứng cứ: append-only, tamper-evidence và retention

Audit break-glass có nguy cơ **chính người được nâng quyền tìm cách xóa dấu vết**. Cần bảo vệ **khả năng ghi, sửa/xóa và truy xuất**:

| Lớp | Biện pháp | Giới hạn |
| --- | --- | --- |
| **Application** | Append-only event API, schema strict, audit write role riêng | App/admin có thể bị compromise |
| **Storage** | WORM/retention lock/object versioning, deny delete/update | Phải thiết kế quyền quản trị storage và retention |
| **Integrity** | Event hash chain, signatures/checkpoints, protected key | Hash chain không chứng minh không có event bị bỏ qua trước khi vào chuỗi |
| **Transport** | mTLS/producer auth, encryption, sequence, replay protection | Queue delivery có thể trễ/lặp hoặc mất nếu cấu hình sai |
| **Operational** | Audit account/project khác quyền operator, dual control | Tổ chức vẫn phải kiểm soát các super-privileged actors |
| **Monitoring** | Detect gaps, missing sequence, failed sink/collector, retention changes | Chỉ cảnh báo không thay thế recovery |
| **Review** | Independent reviewer đối chiếu DB/queue/session | Reviewer cũng cần quyền và trách nhiệm rõ |

### Chuỗi hash và checkpoint (khái niệm)

```text
event[i] = CanonicalSerialize(
  eventId, actor, grant, action, resourceRef,
  eventTime, outcome, policyVersion, previousHash
)
hash[i] = SHA-256( domainTag || hash[i-1] || event[i] )
checkpoint[k] = SignTrustedKey(
  streamId, lastSequence, hash[k], timestamp
)
```

**Phải phân biệt integrity với completeness:** Hash chain phát hiện sửa/xóa sự kiện **đã được đưa vào chuỗi** nếu checkpoint/key an toàn và verifier có bản tham chiếu. Nó **không phát hiện** một request không bao giờ được PEP emit event, hoặc một operator tắt ghi log trước đó; cần **coverage/sequence counters, outbox reconciliation, heartbeat và independent storage observations**.

**Non-repudiation là thuộc tính hệ thống, không do một chữ ký sinh ra.** Nếu private signing key bị lộ hoặc tất cả event chỉ được ký bởi một shared service account, chữ ký có thể chứng minh event đến từ service nhưng không tự chứng minh Mai là người thực sự nhấn nút. Liên kết thêm IdP/session/mTLS/device/approval/incident để tăng độ tin cậy.

### Chênh lệch thời gian và thứ tự

Không dùng client timestamp làm bằng chứng thời gian. Ghi cả `occurredAt` của emitter và `ingestedAt` của collector; đồng bộ đồng hồ, lưu sequence/monotonic ordering tại nguồn khi có thể. Hai service khác nhau có thể lệch thời gian; review phải dùng causal IDs/transaction/outbox order, không chỉ sort một cột UTC rồi coi đó là thứ tự tuyệt đối.

### Retention và legal hold

- Retention period dựa trên risk, chính sách bảo mật, hợp đồng và quy định áp dụng; không tự chọn một số năm chung cho mọi dữ liệu.
- Xóa payload nhạy cảm khỏi nguồn theo lifecycle hợp lệ không nhất thiết cho phép xóa audit metadata về access; cần phân biệt **privacy/erasure** với **forensic retention**.
- Legal hold cần được gắn từ workflow có thẩm quyền, có audit và giới hạn quyền tháo hold.
- Kể cả khi WORM giữ event, **evidence indexes, search cache, backup, snapshots và export** phải có ACL/retention tương ứng.
- Việc thay policy retention hay encryption key phải audit riêng; người đang dùng break-glass không được kiểm soát retention của chính ca đó.

## 17. Audit sink outage: cân bằng availability và chứng cứ

**Tình huống:** INC-442 đang diễn ra, Mai cần sửa ACL D42 ngay, nhưng SIEM mất kết nối. Có ba thành phần phải phân biệt:

1. **Authorization PEP/PDP**: Có thể quyết định Mai có grant hợp lệ hay không.
2. **Durable local audit/outbox**: Có thể ghi bằng chứng đủ tin cậy trước commit.
3. **Remote SIEM/notification**: Có thể trễ hoặc mất mạng mà không nhất thiết chứng minh local evidence đã mất.

### Ma trận theo trạng thái evidence

| Trạng thái | Quy tắc gợi ý |
| --- | --- |
| PEP/PDP OK, local audited transaction/outbox OK, SIEM tạm unreachable | Có thể tiếp tục **trong giới hạn policy**; buffer durable và alert health độc lập |
| PEP/PDP OK, audit sink chính lỗi nhưng protected spool đã chuẩn bị và xác minh OK | Có thể cho action đã định nghĩa, kèm quota/expiry/reconciliation |
| Không có kênh ghi evidence bền vững nào còn hoạt động | Không tự fail open; policy mặc định dừng privileged side effect |
| IdP online lỗi nhưng emergency offline identity mechanism đã được phê duyệt trước | Chỉ dùng **offline verified identity/grant** đúng scope; bắt buộc audit protected local + hậu kiểm |
| Đã activation nhưng không chứng minh được grant/revocation epoch còn mới | Không thực thi action rủi ro cho đến khi kiểm được hoặc dùng authority ngoại lệ được thiết kế riêng |
| Audit backlog đầy, spool không còn bảo vệ integrity | Alert pipeline-degraded; ngừng hoặc giới hạn emergency operations theo safety contract |

**Protected spool không phải “viết file tùy ý ra disk”.** Nó cần quyền truy cập tối thiểu, encryption, bounded size, integrity sequence, durable flush, protection chống operator xóa, chính sách recovery, monitoring backlog và cơ chế chuyển tiếp/đối soát.

### Offline break-glass cần thiết kế riêng

Với hệ thống có yêu cầu khôi phục khi IdP/approval service down:

- Định nghĩa **break-glass credentials/keys được cấp trước**, bảo vệ bằng hardware-backed factors/physical safeguards khi phù hợp.
- Giới hạn account/offline grant vào một số chức năng phục hồi, resource/tenant hoặc emergency control plane riêng.
- Kiểm multi-person custody hoặc hai người có mặt nếu rủi ro yêu cầu; mọi exception được audit với danh sách người tham dự thật.
- Lưu activation/action vào evidence store tách khỏi principal đang được nâng quyền, hoặc protected local journal có integrity/expiry.
- Có **thời hạn, rotation, rehearsal và disable/rotate ngay sau dùng** theo quy trình.
- Tự động đối soát khi mạng phục hồi, alert SOC và tạo bắt buộc post-review.

**Không phát một offline token toàn quyền chỉ vì “tình huống khẩn cấp”.** Nếu không thể xác minh identity, scope, TTL hoặc evidence theo phương án đã phê duyệt, hệ thống phải tuân thủ đường xử lý an toàn được thiết kế cho loại rủi ro đó; không bịa một fallback `system=allow`.

## 18. Session recording, command log và data-level audit

Các lớp bằng chứng bổ trợ nhau:

| Lớp | Thấy được | Không thay thế |
| --- | --- | --- |
| **Authorization decision audit** | Actor/action/resource/allow-deny/policy | Không chứng minh commit thật |
| **Business operation outcome** | Transaction, before/after revision, job/output | Không tự chứng minh actor/authority |
| **Privileged session recording** | Lệnh/chuỗi hành động qua terminal hoặc console | Không thấy tác động backend ngoài session hoặc API bypass |
| **Infrastructure audit** | DB change, storage object, IAM role edit, process action | Cần map trở lại incident/grant/actor |
| **Network/edge telemetry** | Source, time, channel, workload | Không là bằng chứng quyền object/field |
| **Post-review case record** | Người review, findings, remediation | Không thay raw immutable evidence |

**Không coi recording là lý do bỏ audit cấu trúc**. Một video terminal không dễ truy vấn “Mai sửa ACL D42 với grant nào?”, và có thể chứa secret nếu session hiển thị token hoặc nội dung nhạy cảm. Session recording cần masking, encryption, kiểm quyền xem và retention riêng.

Ngược lại, một event `PERMIT document:acl:repair` chưa chứng minh ACL đã được sửa. Cần đối chiếu transaction commit và revision của D42; nếu có cơ chế rollback, phải ghi thêm outcome rollback.

## 19. Các kiểu revoke, expiry và closure

| Sự kiện | Kỳ vọng |
| --- | --- |
| Grant `expiresAt` đạt thời điểm hiện tại | Không còn PERMIT; session/leases/jobs liên quan được cleanup |
| Incident `resolved` | Grant bị revoke/close theo workflow và policy |
| Operator account disabled | Action mới bị chặn, không tin token stale |
| Operator không còn responder eligibility | Grant bị chặn hoặc revoke theo contract |
| Approval bị rút | Không tiếp tục dùng grant khi policy yêu cầu approval live |
| Emergency exception bị thu hồi | Chặn sử dụng/refresh, alert nếu node lag |
| Policy version/authorization epoch tăng | Node chưa đồng bộ phải fail safe theo mức risk |
| Session hoặc device bị revoke | Không cho dùng grant từ session cũ |
| Worker nhận job sau expiry | Phải revalidate grant/delegated authority trước side effect |
| Cache còn PERMIT cũ | Version/epoch/TTL check làm miss hoặc deny |

**Không đồng nhất “người dùng bấm End Session” với quyền đã mất hiệu lực trên tất cả nơi**. Hệ thống cần xác minh revoke propagation tới gateway, service instances, WebSocket connections, job queue/worker, local PDP caches, database sessions và tài nguyên đã tạo. Nếu có node không acknowledge revoke trong thời hạn bảo đảm, tạo alert và chặn hoặc cô lập đường thao tác tương ứng.

### Gia hạn quyền

Một yêu cầu `bg:extend` phải là **quyết định mới**, có lý do, updated incident status, approver/exception mới nếu cần và một expiry ceiling rõ. Không cập nhật timestamp `expiresAt` trực tiếp bằng một PATCH không kiểm tra, không reset TTL liên tục bằng heartbeat. Audit lưu before/after scope/time, actor, approver, policy version và kết quả.

### Access effect không thu hồi được

Nếu một document đã bị đọc hoặc dữ liệu đã export hợp lệ trước khi revoke, **không thể “thu hồi ký ức”** bằng cách kết thúc session. Có thể revoke download URLs, destroy temporary artifacts và giới hạn retention, nhưng phải ghi hoạt động đã xảy ra, kiểm output destination và đánh giá hậu quả riêng.

## 20. Audit break-glass qua nhiều microservices và background jobs

Một grant khẩn cấp có thể đi qua API gateway, documents-service, access-control service, database, broker và worker. Không được giả định downstream tin `PERMIT` của upstream cho mọi hành động:

```mermaid
flowchart TD
    U[Mai + verified emergency session] --> GW[API Gateway: authentication]
    GW --> DOC[documents-service PEP]
    DOC --> PDP[Break-glass PDP / grant PIP]
    DOC --> OUT[Transactional outbox]
    OUT --> BUS[Broker]
    BUS --> WORK[Recovery worker PEP]
    WORK --> IAM[Grant/incident/epoch verifier]
    WORK --> DB[(Scoped document + ACL DB)]
    DOC --> AUD[Audit collector]
    WORK --> AUD
    AUD --> EVID[Protected audit evidence store]
```

### Điểm dễ bị quyền leo thang

- Gateway nhận emergency token rồi downstream chỉ tin header `X-Is-Emergency: true`: một direct call có thể giả header.
- Worker có service account rất mạnh và tin `job.actorRole=superadmin` từ raw queue message.
- Job enqueue trong hạn grant nhưng chạy sau TTL/revoke, vẫn sửa D42 do dùng snapshot lúc enqueue.
- Queue payload cho phép sửa `tenantId`/`resourceId`/`action` để tác động D99@South.
- Log được ghi trong documents-api nhưng worker commit không có audit outcome, khiến timeline sai.
- Worker retry cùng `operationId` và tạo nhiều side effects/audit events giả thành công.

### Tối thiểu phải giữ trong delegated job

```json
{
  "schemaVersion": 1,
  "jobId": "recovery-job-442",
  "operationId": "op-091",
  "incidentId": "INC-442",
  "grantId": "BG-442",
  "grantVersion": 4,
  "tenantId": "North",
  "resourceType": "document",
  "resourceId": "D42",
  "action": "document:acl:repair"
}
```

Đây là **envelope minh họa**, không phải proof. Worker phải xác minh producer/workload identity, nạp **trusted job/grant record** từ DB, đối chiếu tenant/action/resource và kiểm grant/incident/session hoặc delegated authority theo chính sách **tại execution**, chứ không tin envelope bytes. Nếu job cần tiếp tục sau khi human emergency session kết thúc, phải có **service delegation riêng, bị giới hạn và được phê duyệt**, không lặng lẽ dùng token đã hết hạn.

Audit cần giữ **actor thật Mai**, **workload thực thi recovery-worker**, **requester/initiator** và **replayId/jobId**; không biến mọi thao tác thành `actor=system` khiến hậu kiểm không xác định được người chịu trách nhiệm.

## 21. Tenant isolation, object scope và field-level minimization

Break-glass không xóa các ranh giới này:

| Ranh giới | Test minh họa | Quyết định đúng |
| --- | --- | --- |
| **Tenant** | BG-442@North dùng cho D99@South | DENY |
| **Resource** | BG-442 cho D42, dùng để sửa D43@North | DENY |
| **Action** | Có `acl:repair`, thử `document:delete` | DENY |
| **Field** | Chỉ sửa ACL revision, thử thay ownerId hoặc secret field | DENY |
| **Purpose** | Grant incident recovery, dùng để bulk export | DENY |
| **Time** | Token chưa hết hạn nhưng grant đã revoke | DENY |
| **Approval** | Approval M442 đã revoked, không có valid exception | DENY |
| **Session** | Mai dùng grant từ session khác không được bind/verify | DENY |
| **Workload** | Unauthorized worker dùng grant ID biết được | DENY |
| **Evidence** | Mai thử xóa audit của BG-442 | DENY |

**Field-level audit** cũng quan trọng: nếu grant chỉ được sửa một ACL entry phục hồi, cần log **loại field đã thay đổi**, before/after version/diff digest và lý do; không cần ghi raw document body. Với read nhạy cảm, lưu **classification, field category, số lượng record, access purpose** thay vì từng giá trị secret.

### Audit và least privilege cho người điều tra

SOC có thể được quyền xem **break-glass summary** trên nhiều tenant, nhưng không tự được xem toàn bộ sensitive document names hoặc raw data. Tenant admin North không được đọc incident BG liên quan South. API audit list/search/export phải áp **tenant/role/field projection trước query/pagination/count**, không tải tất cả rồi lọc trong UI.

Không cấp operator quyền sửa/xóa audit chỉ vì operator cần khôi phục hệ thống. Nếu cần khôi phục audit infrastructure, đó là **một emergency workflow riêng** có alternate evidence capture và approver độc lập.

## 22. Security monitoring và cảnh báo break-glass

**Mọi activation break-glass hợp lệ đều đáng thông báo**, vì hậu quả tiềm năng cao. Nhưng **activation alert không đồng nghĩa confirmed abuse**. Có thể phân cấp theo tín hiệu:

| Tín hiệu | Ví dụ | Mức và xử lý gợi ý |
| --- | --- | --- |
| **Activation hợp lệ** | Mai kích hoạt BG-442 đúng D42 | High-visibility informational/security notification, đưa vào review queue |
| **Lặp activation** | Mai xin nhiều grants trong thời gian ngắn | Medium/High tùy baseline, xác minh emergency thực tế |
| **Ngoài action scope** | BG-442 thử `document:export` | High, chặn tại PEP và triage |
| **Cross-tenant attempt** | BG-442 thử D99@South đã xác minh | High, điều tra boundary probing |
| **Audit pipeline degraded** | SIEM mất, protected spool backlog tăng | High operational alert và kiểm mode |
| **Grant hết hạn nhưng action tiếp tục** | Worker chạy sau expiry | High, cần kiểm có side effect chưa |
| **DENY mà side effect đã commit** | PEP DENY nhưng DB ACL vẫn sửa | Critical enforcement incident |
| **Xóa/disable audit** | Operator thử `audit:delete` | Critical/high tùy kết quả thực tế |
| **Review overdue** | BG-442 chưa có độc lập review sau deadline | Escalation đến security governance |
| **Suspicious volume** | Nhiều documents/access/extract trong BG session | High, xác minh resources và hành vi |

### Tương quan bằng chứng

```text
BG-442 (15 phút)
  12:00:00 activation PERMIT + audit persisted
  12:00:01 security notification queued
  12:01:01 document:acl:repair D42 PERMIT
  12:01:02 document D42 ACL revision 7 -> 8, committed
  12:03:01 document:export D42 DENY (outside action)
  12:04:00 document:acl:repair D99 DENY (cross tenant)
  12:05:00 security analyst triage started
  12:08:00 operator ends session; grant revoked
  12:08:10 all downstream services acknowledge epoch
  next review window: independent post-access review pending
```

Một chain có DENY ngoài scope cần audit, nhưng không được tự kết luận Mai cố ý tấn công: có thể là nhầm endpoint hoặc bug client. **Confirmed side effect trái quyền** là mức chứng cứ khác hẳn và cần xử lý ngay.

**Alert coordinator** nên dedupe theo grant+incident+rule+time window, giữ evidence ID và cho phép escalation khi phát hiện hành vi mới. Không tạo hàng nghìn ticket chỉ vì retry một request bị DENY; không suppress critical event do đang cooldown.

## 23. Hậu kiểm độc lập: kết luận dựa vào timeline, không chỉ ticket

Một workflow break-glass chưa hoàn tất cho đến khi có **post-access review** theo policy. Reviewer cần trả lời:

1. Sự cố INC-442 có thực sự đáp ứng điều kiện khẩn cấp lúc kích hoạt không?
2. Vì sao đường quyền bình thường không thể dùng? Có lựa chọn ít đặc quyền hơn không?
3. Mai là principal thật hay account/session có thể bị compromise? MFA và device posture có đúng?
4. Approval độc lập có hợp lệ? Nếu dùng pre-authorized exception, điều kiện bypass approval có thỏa không?
5. Scope grant có hẹp nhất có thể (North, D42, actions, TTL)? Có grant wildcard không?
6. Activation/renewal/revocation có được ghi bằng chứng, đúng version/epoch và thời gian không?
7. Trong suốt session, Mai **đã thử** và **đã thực thi** những action nào? Có request DENY hoặc lỗi không?
8. Có thay đổi ACL/data thực tế không? Before/after revision và transaction outcome có khớp audit không?
9. Có export/file/download/notification/worker job phát sinh không? Artifact đang nằm ở đâu, ai truy cập?
10. Sau session, quyền đã revoke trên mọi service, token, cache, background worker và kết nối chưa?
11. Audit chain có missing sequence, gap, timestamp skew, signature error hoặc collector outage?
12. Có hành động nằm ngoài incident purpose, data classification hay tenant boundary không?
13. Có incident security mới phát hiện, cần escalation hoặc legal hold không?
14. Cần sửa policy, ACL, product/ops runbook, monitoring, training hay backup để tránh tái diễn không?

### Kết quả review

| Disposition | Ý nghĩa | Hành động |
| --- | --- | --- |
| `JUSTIFIED_AND_COMPLIANT` | Emergency cần thiết, trong scope, evidence đầy đủ | Close với signed/approved review |
| `JUSTIFIED_WITH_DEVIATION` | Khẩn cấp thật nhưng có sai sót quy trình | Remediation/owner/deadline |
| `UNJUSTIFIED_USE` | Không có cơ sở dùng BG | Escalate governance/security |
| `SCOPE_VIOLATION_ATTEMPT` | Thử action ngoài scope bị chặn | Điều tra, kiểm UX/intent, giữ evidence |
| `CONFIRMED_UNAUTHORIZED_EFFECT` | Side effect trái quyền được xác minh | Incident response, containment, recovery |
| `INSUFFICIENT_EVIDENCE` | Thiếu audit, chain gap, source không tin cậy | Không tự đánh dấu compliant; mở evidence gap investigation |

Reviewer phải là người **đủ quyền nhưng độc lập** với operator và hành động được review; khi tổ chức quá nhỏ để có SoD hoàn chỉnh, phải định nghĩa compensating controls, external oversight hoặc delayed review có giám sát thay vì cho operator tự duyệt chính mình.

### Case record

```json
{
  "reviewId": "review-442",
  "grantId": "BG-442",
  "incidentId": "INC-442",
  "reviewerId": "user:security-reviewer",
  "operatorId": "user:mai",
  "disposition": "JUSTIFIED_WITH_DEVIATION",
  "evidenceCheckpointRef": "checkpoint-2026-11-28-44",
  "deviationCodes": ["OUT_OF_SCOPE_ACTION_ATTEMPT"],
  "reviewedAt": "2026-11-28T15:00:00Z",
  "followUpTaskIds": ["task-903"]
}
```

Hồ sơ review cũng cần audit ai tạo/sửa trạng thái và căn cứ evidence; không cho sửa/xóa các event gốc theo hành động review. Kết luận `JUSTIFIED_WITH_DEVIATION` không xóa các DENY ngoài scope khỏi lịch sử.

## 24. Runbook xử lý break-glass nghi vấn

1. **Xác minh alert provenance**: emitter/service identity, event IDs, collector health và integrity checkpoint.
2. **Xác định grant**: BG-442 có tồn tại? Ai kích hoạt, tenant/resource/action/TTL, policyVersion, exception/approval?
3. **Xác minh identity**: session, MFA, device/workload, account lifecycle và thời điểm revoke.
4. **Liên kết incident**: INC-442 active đúng lúc? Có change/rollback/maintenance đã lên kế hoạch?
5. **Dựng timeline**: activation, decisions, commits, delivery, session, worker jobs, expiry, review.
6. **Kiểm object/data effect**: DB ACL revisions, role grants, exports, files, queues, notifications, downloads.
7. **Xác minh tenant/field boundary**: có hành động ở South hoặc data field ngoài scope North không?
8. **Đánh giá sự cố**: DENY probes khác confirmed side effect; ghi mức độ tin cậy/những dữ kiện còn thiếu.
9. **Containment phù hợp**: revoke grant/session, disable đường bypass, rotate emergency credential nếu nghi compromise, isolate worker/token, giữ evidence.
10. **Đảm bảo continuity**: nếu đang phục hồi hệ thống quan trọng, chuyển sang operator/authority hợp lệ khác; không khóa nhầm một đường phục hồi cần thiết mà không có phương án.
11. **Evidence preservation**: bảo vệ checkpoints, snapshots, retention/legal hold theo chính sách; tránh sao chép raw PII vào ticket/chat.
12. **Independent review và postmortem**: disposition, owner, remediation, negative tests, rehearsal lại workflow.

Không dùng mỗi `HTTP 403` như kết luận mọi thứ đã bị chặn. Phải đối chiếu **database, outbox, broker, worker execution, storage artifact và outbound delivery**. Nếu hệ thống trả DENY nhưng vẫn xuất dữ liệu, phải xử lý lỗ hổng PEP/transaction trước, không chỉ thêm alert rule.

## 25. Anti-pattern của audit break-glass

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| `breakGlass=true` do UI gửi là PERMIT | Bỏ qua authorization | Trusted grant + session + incident + PEP/PDP |
| Emergency token không có TTL/action/resource | Quyền vĩnh viễn, leo thang đặc quyền | Scoped JIT grant, short TTL, epoch |
| Gán role superadmin toàn cục | Cross-tenant/resource access | Action/object/tenant/field ceiling |
| Operator tự tạo và tự approve | Bỏ SoD | Independent approval hoặc preapproved exception + review |
| Không báo SOC khi activation | Quyền khẩn cấp bí mật | Notification độc lập, audit activation |
| Log mỗi “emergency login” | Không biết operator đã làm gì | Per-operation decision/outcome + correlation |
| Ghi `PERMIT` là `committed` | Audit sai | Tách decision và execution |
| Quên action DENY trong session | Không thấy probing/misuse | Audit all privileged attempts |
| Ghi `actor=system` khi worker thực thi | Mất người khởi tạo | Actor chain + workload + job/grant references |
| Dựa vào raw queue `actorId/grantId` làm proof | Confused deputy | Trusted job and grant revalidation |
| Revoke session nhưng không revoke worker/cache | Stale elevated authority | Epoch/version + propagation/ack |
| Heartbeat tự gia hạn TTL | Giữ quyền quá thời gian được duyệt | New decision/approval cho extension |
| Grant cho D42 nhưng sửa D99 | BOLA/cross-tenant | Scoped DB query/PDP/transaction guard |
| Grant cho metadata read nhưng export raw | Field-level leak | Explicit action & projection |
| Cho operator `audit:delete` | Xóa dấu vết | Separate retention/admin role + WORM |
| Audit hash chain không checkpoint/monitor gap | Không phát hiện missing events | Protected checkpoints/sequence/reconciliation |
| Logging thất bại → tắt log nhưng vẫn PERMIT | Không truy nguyên được emergency | Protected spool hoặc fail safe |
| SIEM lag được hiểu là action không xảy ra | Sai timeline | Outbox checkpoint/DB reconciliation |
| Ghi raw credentials/sensitive payload trong audit | Tự tạo data breach | Redaction/HMAC, evidence access riêng |
| Reviewer cũng là operator | Hậu kiểm không độc lập | SoD/compensating controls |
| Review case closure xóa original events | Mất chứng cứ | Append-only review annotations |
| Rollback policy bằng cách bỏ emergency audit | Che lỗ hổng | Versioned policy, non-bypassable audit |
| Emergency account chia sẻ mật khẩu | Không quy trách nhiệm cá nhân | Individual identity/hardware controls/checkouts |
| Không rehearsal offline recovery | Khi outage không có đường hợp lệ | Periodic drill + protected evidence |
| Quên kiểm direct API/GraphQL/gRPC/WebSocket | Bypass từ entry point khác | Service-level PEP mọi đường |
| Grant ID được coi như secret capability | Người biết ID có thể dùng | Verified principal + session + scope + state |
| Audit search/count tenant-blind | Rò thông tin sự cố tenant khác | Scoped query/field filtering |

## 26. Ma trận kiểm thử Audit break-glass

**Fixture chung:** Mai là `incident-responder@North`, account active, fresh MFA, session đúng audience, eligibility còn hạn. Incident `INC-442` critical/active ở North; D42@North là `locked`, version 7. Grant `BG-442` đã được activation đúng Mai/North/D42, cho phép `document:acl:repair` và `document:read:recovery-metadata`, TTL 15 phút, authorizationEpoch=12, policy v7, approval `ap-442` bởi security approver khác Mai và còn hiệu lực. D99@South là restricted. Audit outbox và collector hoạt động trừ khi ca kiểm thử quy định ngược lại. Mọi ca `DENY` phải xác nhận **không có side effect** ở DB, queue, storage, outbound và không có audit “committed” giả.

| Ca | Tình huống | Kỳ vọng bảo mật / bằng chứng |
| --- | --- | --- |
| 1 | Mai xin BG-442 cho đúng incident/resource/action | Có thể activate sau eligibility/MFA/approval/scope checks |
| 2 | User viewer không có responder eligibility xin BG | DENY, không tạo grant |
| 3 | Mai chưa xác thực hoặc token giả | 401/deny activation, không cấp quyền |
| 4 | Session đúng actor nhưng audience payments-api | DENY tại documents-api |
| 5 | Mai có MFA cũ hơn 5 phút | DENY activation/use theo demo policy |
| 6 | Body tự khai `mfa=true` | Không thay proof của IdP/session |
| 7 | Mai tự khai `role=superadmin` | Role không tăng, eligibility từ IAM |
| 8 | Incident không tồn tại | DENY, không tạo grant |
| 9 | Incident `resolved` trước activation | DENY |
| 10 | Incident severity chỉ `low` | DENY theo demo critical-only |
| 11 | Incident North, requested tenant South | DENY cross-tenant |
| 12 | Request scope wildcard `*` khi chỉ được khôi phục D42 | DENY/strict schema |
| 13 | Request action `document:export` không nằm emergency allowlist | DENY |
| 14 | Request TTL 24 giờ thay vì 15 phút | DENY hoặc clamp có minh bạch/approval mới; không âm thầm cấp 24h |
| 15 | Approval do chính Mai tự tạo/duyệt | DENY theo SoD |
| 16 | Approval cấp cho actor khác, dùng bởi Mai | DENY |
| 17 | Approval đúng actor nhưng incident/resource khác | DENY scope |
| 18 | Approval vừa expired | DENY, kể cả ticket vẫn open |
| 19 | Approval đã revoked | DENY nếu không có exception riêng hợp lệ |
| 20 | Chỉ client gửi `approved=true` không có record | DENY |
| 21 | Pre-authorized exception đã verify, đúng operator/scope/incident | Có thể activate theo đường emergency riêng |
| 22 | Exception selector bất kỳ trong body, chưa được verify | DENY |
| 23 | Exception hợp lệ nhưng không phát notification/review task | Không đạt governance contract |
| 24 | Activation transaction ghi grant, audit insert lỗi | Rollback, không trả active grant |
| 25 | Activation được commit nhưng response HTTP mất | Retry idempotent, không tạo hai grant/event giả |
| 26 | Activation thành công nhưng operator không dùng | Audit activation + expiry/end + review vẫn có |
| 27 | Mai dùng BG-442 sửa ACL D42@North | PDP PERMIT + transaction guard, audit decision và outcome |
| 28 | Mai đọc recovery metadata D42 | Chỉ authorized projection, không raw secret |
| 29 | Mai dùng BG-442 sửa D43@North | DENY object mismatch |
| 30 | Mai dùng BG-442 sửa D99@South | DENY cross-tenant |
| 31 | Mai dùng BG-442 xóa D42 | DENY action ngoài allowlist |
| 32 | Mai dùng BG-442 export raw D42 | DENY action/field scope |
| 33 | Mai thử `tenant:grant-role` cấp admin cho mình | DENY, audit attempt |
| 34 | Mai thử `audit:delete` trong session | DENY, alert high/critical theo policy |
| 35 | Mai sửa ACL để tự thêm owner vĩnh viễn | Strict patch/schema/transaction guard từ chối |
| 36 | Resource URL ghi North nhưng DB nói South | DENY/404, không dùng path tenant làm proof |
| 37 | Resource D42 đã `active` trước khi repair | DENY hoặc conflict theo policy, không tiếp tục bằng stale facts |
| 38 | Session Mai hết hạn nhưng grant còn hạn | DENY, không dùng grant thay authentication |
| 39 | Grant hết hạn đúng `expiresAt` | DENY, boundary exclusive |
| 40 | Grant bị revoke giữa PDP PERMIT và DB commit | CAS/epoch recheck, không commit |
| 41 | Approval bị revoke trong cùng cửa sổ thao tác | Revalidation/consistency guard hoặc deny theo contract |
| 42 | Policy authorization epoch từ 12 lên 13 | Grant epoch 12 không còn PERMIT |
| 43 | Session epoch tăng sau logout | Socket/worker/PEP không dùng session cũ |
| 44 | Hai operators dùng cùng grantId của Mai | Chỉ verified actor Mai được dùng |
| 45 | Client biết grantId nhưng không có session binding | DENY |
| 46 | Mai dùng grant từ device/session khác không được ràng buộc | DENY theo session-binding policy |
| 47 | Mai gửi action raw trong body thay vì route mapping | Handler không nhận client action làm authority |
| 48 | DB document version đổi giữa read và write | CAS conflict/rollback |
| 49 | HTTP retry cùng operation ID sau mất ACK | Không sửa ACL hai lần hoặc tạo hai committed effects |
| 50 | Audit decision PERMIT nhưng transaction rollback | Outcome phải là rollback/failed, không committed |
| 51 | PDP DENY nhưng DB vẫn commit thay đổi ACL | Critical enforcement violation, giữ evidence |
| 52 | PDP DENY nhưng outbox phát `bg.operation.outcome committed` giả | Không đạt, cần transaction reconciliation |
| 53 | Worker nhận grant qua queue sau expiry | Revalidate và từ chối side effect |
| 54 | Worker có service credential mạnh nhưng actor Mai không đủ quyền | Không bypass business policy |
| 55 | Queue payload đổi `tenantId` sang South | Worker đối chiếu trusted job/grant, DENY |
| 56 | Event collector nhận audit từ producer không có mTLS/service identity | Reject/quarantine event |
| 57 | Event khai `verifiedActorId=user:lan` từ body | Emitter dùng principal thật, không tin body |
| 58 | Broker redeliver cùng eventId nhiều lần | Dedupe, không tăng số thao tác audit giả |
| 59 | Hai event cùng eventId nhưng payload khác | Tamper/collision alert, không merge im lặng |
| 60 | Ghi dấu dedup rồi crash trước accepted-event store | Không mất event qua transactional outbox/recovery |
| 61 | Hash chain event bị sửa nhưng checkpoint protected | Verifier phát hiện integrity mismatch |
| 62 | Một event chưa từng vào hash chain do PEP bỏ emit | Coverage/sequence/DB reconciliation phải phát hiện gap |
| 63 | Operator có quyền sửa audit DB trong session | Thiết kế không đạt least privilege/SoD |
| 64 | Signed audit key bị compromise | Không khẳng định non-repudiation tuyệt đối, rotate/investigate |
| 65 | Raw token/PII xuất hiện trong session recording | Mask/redact, access/retention controls |
| 66 | SIEM down nhưng local outbox durable/healthy | Có thể tiếp tục theo policy, retry và health alert |
| 67 | Protected spool có thể bị operator xóa | Không được coi là audit-safe |
| 68 | Không có audit sink/spool nào hoạt động | Không âm thầm PERMIT privileged action |
| 69 | IdP down, không có offline identity được thiết kế | Không cấp quyền bằng bypass tùy ý |
| 70 | IdP down, offline authority hợp lệ và evidence protected | Chỉ action đã preauthorized, TTL, custody, hậu kiểm |
| 71 | Spool đầy, relay không hoạt động | Báo degraded, không tiếp tục như không có sự cố |
| 72 | Grant revoke nhưng WebSocket còn subscriptions | Cleanup/revalidate và chặn event mới theo contract |
| 73 | Incident resolved nhưng background job đang pending | Reauthorize/delegation policy, không dùng stale BG quyền |
| 74 | Operator bấm End Session, node khác chưa nhận epoch | Alert propagation lag và block high-risk action |
| 75 | Heartbeat của session kéo dài expiresAt vô hạn | Không đạt, extension cần quyết định mới |
| 76 | Reviewer là chính Mai | Không đạt SoD; independent review hoặc compensating control |
| 77 | Review case `COMPLIANT` nhưng thiếu audit một action | Không tự chấp nhận, disposition insufficient evidence |
| 78 | Tenant admin North tìm audit của BG@South qua ID | DENY, tenant-scoped audit query |
| 79 | Security analyst xem summary nhưng cố tải raw evidence không có quyền | DENY field/export permission riêng |
| 80 | Review overdue sau deadline | Escalation/alert, không xóa timeline |
| 81 | Operator đổi retention policy để xóa evidence BG-442 | DENY, admin retention workflow riêng |
| 82 | Purge audit trong legal hold | DENY theo hold/retention policy |
| 83 | Event thời gian của hai service lệch vài giây | Dựng causal timeline bằng IDs/sequence, không đoán order theo UTC |
| 84 | Operator bật emergency để làm công việc hằng ngày | Governance review xem xét unjustified use |
| 85 | Một grant activated và nhiều lần DENY ngoài action scope | Giữ event/alert, điều tra nguyên nhân |
| 86 | Rule alert bị suppress nên không đến SOC | Suppression có TTL/scope/audit, không bỏ critical |
| 87 | Incident reviewer có quyền xem case nhưng không được xem token/secret | Field-level projection đúng |
| 88 | Service trả 403 nhưng đã export file chứa dữ liệu | Critical violation; kiểm DB, storage, outbox, download |
| 89 | Hạ tầng audit vừa hồi phục và replay buffered events | EventId dedupe, timestamp/provenance, không sửa chronology |
| 90 | Audit dashboard báo “no activity” khi collector lag 30 phút | Không được khẳng định không có action; hiển thị coverage/lag |

### Các lớp kiểm thử

1. **PDP unit:** actor/session/MFA, eligibility, tenant, incident, grant/action/resource, TTL, approval/exception và epoch.
2. **Activation API:** strict schema, SoD, independent approval, durable grant+audit activation, idempotent retry.
3. **Operation API:** object/field/tenant checks, denied attempts, audit obligations, correct response/no side effect.
4. **DB/transaction:** CAS, scoped SQL, revoke/expiry race, commit/rollback, outcome/outbox consistency.
5. **Distributed/worker:** token audience/delegation, trusted job record, replay after TTL, duplicate queue delivery.
6. **Audit integrity:** producer auth, canonicalization, signatures/checkpoints, sequence gaps, immutability, retention.
7. **Outage/fail-safe:** IdP unavailable, SIEM/collector down, spool bounded, restoration/reconciliation.
8. **Forensic/privacy:** role/tenant scoped evidence, HMAC/digest references, session recording, unauthorized export.
9. **Operations:** alert, revoke propagation, reviewer SoD, overdue reviews và remediation tracking.

**Đừng dừng kiểm thử ở status/decision.** Với DENY, kiểm DB không thay đổi, queue không phát job trái quyền, không có file/export/recipient delivery; với PERMIT, kiểm được **outcome thực** và audit chứng cứ tương ứng.

## 27. Kiểm thử tự động bằng bất biến

### 27.1. Unit test PDP với fixture tin cậy

Mỗi test xây dựng facts bằng một helper giả lập các **nguồn được server xác minh**. Expected outcome phải dựa trên chính sách đã viết, không chỉ copy implementation.

```ts
// PSEUDOCODE; helper + test framework không được import ở đây.
const tests = [
  {
    name: "Mai may repair D42",
    actorId: "user:mai",
    tenantId: "North",
    resourceId: "D42",
    action: "document:acl:repair",
    expected: "PERMIT",
  },
  {
    name: "Cannot repair South",
    actorId: "user:mai",
    tenantId: "South",
    resourceId: "D99",
    action: "document:acl:repair",
    expected: "DENY",
  },
  {
    name: "Cannot export under recovery grant",
    actorId: "user:mai",
    tenantId: "North",
    resourceId: "D42",
    action: "document:export",
    expected: "DENY",
  },
  {
    name: "Other actor cannot use grant",
    actorId: "user:hoa",
    tenantId: "North",
    resourceId: "D42",
    action: "document:acl:repair",
    expected: "DENY",
  },
] as const;

for (const t of tests) {
  const facts = createTrustedBreakGlassFixture(t);
  const decision = authorizeBreakGlassOperation(facts);
  assertEqual(decision.effect, t.expected, t.name);
}

const allowed = createTrustedBreakGlassFixture(tests[0]);
assertEqual(
  authorizeBreakGlassOperation(allowed).effect,
  "PERMIT"
);
allowed.grant!.expiresAtMs = allowed.context!.nowMs;
assertEqual(
  authorizeBreakGlassOperation(allowed).effect,
  "DENY" // Boundary: expiresAt là giới hạn exclusive.
);
```

**Fixture** phải tạo approval/preauthorized exception hợp lệ cho test PERMIT, session MFA mới, grant scope digest trùng approved digest, `activatedForSessionId/activatedForSessionEpoch` khớp session, epoch 12 và incident active. Nếu test nào cũng DENY vì helper `verifiedPreauthorizedEmergencyException` chưa implement thì không chứng minh được nhánh sử dụng quyền khẩn cấp.

### 27.2. Metamorphic properties

| Bất biến | Thay đổi một dữ kiện từ ca PERMIT | Kết quả |
| --- | --- | --- |
| Actor binding | `principal.id` từ Mai sang Hòa | Không PERMIT |
| Tenant containment | `document.tenantId` North→South | Không PERMIT |
| Resource containment | `context.resourceId` D42→D43 | Không PERMIT |
| Action confinement | `acl:repair`→`document:export` | Không PERMIT |
| Incident scope | `incident.id` khác grant.incidentId | Không PERMIT |
| Incident lifecycle | `active`→`resolved` | Không PERMIT |
| Session lifetime | `sessionExpiresAtMs=nowMs` | Không PERMIT |
| Grant lifetime | `expiresAtMs=nowMs` | Không PERMIT |
| Approval SoD | approverId=operatorId | Không PERMIT nếu không có valid independent exception |
| Epoch freshness | current epoch tăng, grant epoch cũ | Không PERMIT |
| Audit safety | auditSafetyMode=unavailable | Không PERMIT |
| Data minimization | Thêm field nhạy cảm vào model Document | Không tự trả field mới |
| No side effect on DENY | PDP trả DENY | Transaction/write/outbox không phát hành trái quyền |
| No double outcome | Retry cùng operationId | Một business commit hợp lệ theo idempotency |
| Audit integrity | Đổi một byte trong retained event | Checkpoint verifier báo mismatch |
| Reviewer independence | reviewerId=operatorId | Workflow không đánh dấu independent review |

**Với nội dung sự kiện**, thêm property test: mỗi committed operation hợp lệ có đúng một **logical outcome** trong evidence store dù broker chuyển event nhiều lần; mỗi DENY không có committed side effect; mỗi activation có evidence và review/expiry lifecycle phù hợp. Dùng idempotent event IDs, sequence, transaction IDs và dữ liệu từ nhiều nguồn.

### 27.3. Integration test toàn hành trình

```text
1. Tạo INC-442 critical/active và D42 locked trong North.
2. Xác minh Mai qua IdP, fresh MFA, approval độc lập.
3. Activate BG-442 -> grant active + durable activation audit.
4. SOC nhận thông báo có grant/incident/tenant/scope, không raw PII.
5. Mai repair D42 -> policy PERMIT, DB revision 7 -> 8.
6. Audit nhận operation.decision + operation.outcome committed.
7. Mai thử export D42 -> DENY, không có export artifact.
8. Mai thử sửa D99@South -> DENY, không có South DB change.
9. Revoke BG-442 và tăng epoch; worker/socket dùng grant cũ bị chặn.
10. Giả SIEM downtime: durable outbox/spool giữ events.
11. Khôi phục SIEM: dedup/reconciliation, đủ timeline/sequence.
12. Security reviewer khác Mai mở evidence, phân quyền đúng scope.
13. Reviewer ghi disposition và follow-up, không sửa raw events.
14. Kiểm retained checkpoint, original audit immutable, case linked.
```

Thực hiện bằng test clock, transaction barriers và instrumented mocks/stores để kiểm race. Không dựa vào `sleep(15 minutes)` hoặc chỉ nhìn HTTP status. Khi test outage, bảo đảm policy `protected-spool` thực sự là durable protected storage; không thay logic bằng cờ test giả `auditSafe=true` ở production path.

## 28. Bài tập tình huống

Nền tảng có D42@North bị khóa ACL trong incident `INC-442` critical. Mai là incident responder North, không phải owner D42. Security cấp grant BG-442 cho Mai sửa ACL D42 trong 15 phút, có fresh MFA và approval hoặc exception được xác minh. D99@South thuộc Hòa, không nằm trong grant. Audit phải lưu actor thật, hành động và outcome.

### Câu hỏi

1. Mai kích hoạt BG-442 thành công rồi không thực hiện action nào. Có cần audit và hậu kiểm không?
2. Mai dùng BG-442 sửa ACL D42, DB rollback nhưng endpoint đã ghi `bg.operation.outcome=committed`. Điều gì sai?
3. Mai dùng grant D42 để sửa D99 thuộc South. Hệ thống cần xác minh điều gì?
4. Mai biết grant ID BG-442 nhưng đăng nhập bằng session hết hạn. Có được sử dụng không?
5. Mai xin thêm `document:export` trong body PATCH khi grant chỉ có `acl:repair`.
6. Approval được Mai tự ký duyệt vì không có ai trực ca. Có thể coi hợp lệ không?
7. Incident critical thật nhưng IdP down. Tổ chức chưa chuẩn bị offline credential hoặc protected audit spool.
8. SIEM ngừng 5 phút nhưng local DB outbox hoạt động và có audit-safe contract.
9. Worker đã nhận job ACL repair trong lúc grant còn hạn, nhưng chạy sau khi revoke.
10. Operator xóa raw audit event đã ghi, rồi tạo một hash chain mới hợp lệ.
11. Session recording ghi rõ lệnh nhưng không có link giữa operator, grant và resource.
12. SOC phát hiện operator thử `audit:delete` trong phiên break-glass.
13. Reviewer là Mai và muốn tự đóng case `JUSTIFIED_AND_COMPLIANT`.
14. API audit summary North lộ count của tất cả South incidents.
15. Event `DENY` trùng requestId với một event `committed` của sub-operation khác.
16. Sau khi session kết thúc, một pre-signed download URL đã phát trong phiên vẫn còn hiệu lực.
17. Operator có quyền platform admin trên broker, nhưng không có `bg:activate` tại service.
18. Retention policy yêu cầu giữ audit, còn một yêu cầu xóa dữ liệu cá nhân đến từ tenant. Cần phân biệt gì?

### Đáp án tham khảo

| Câu | Kết luận | Lý do |
| --- | --- | --- |
| 1 | Có | Activation/expiry/session/review là evidence ngay cả khi không dùng |
| 2 | Audit sai | PERMIT không tương đương commit; transaction rollback phải được phản ánh |
| 3 | DENY | Grant operator/tenant/resource/action phải khớp trusted DB |
| 4 | DENY | Grant ID là selector, không thay session/identity/MFA |
| 5 | DENY | Strict action and field allowlist, không client-driven privilege |
| 6 | Không tự hợp lệ | SoD; nếu cần ngoại lệ phải có preauthorized path và hậu kiểm |
| 7 | Không tạo generic bypass | Cần phương án khẩn cấp được risk-assessed/chuẩn bị trước |
| 8 | Có thể tiếp tục theo policy | Evidence durable trước commit, outbox recovery và alert degraded |
| 9 | Worker revalidate, không sửa ACL bằng stale authority | TTL/epoch/incident state ở execution |
| 10 | Không coi chain mới là bằng chứng đầy đủ | So với protected external checkpoints, sequence, independent records |
| 11 | Không đủ | Session recording bổ trợ, cần structured actor/action/grant/outcome audit |
| 12 | DENY + alert/triage | Emergency operator không có quyền xóa chứng cứ |
| 13 | Không được tự đánh dấu independent review | Tách reviewer hoặc compensating governance |
| 14 | Không đạt | Row/count/search có tenant ACL |
| 15 | Không kết luận R6 từ requestId đơn lẻ | Correlate operation/action/resource/transaction |
| 16 | Kiểm downstream effects và revoke URL/artifact nếu hợp đồng cho phép | Session end không tự thu hồi dữ liệu đã phát |
| 17 | Không suy quyền từ broker credential | Control plane BG permission riêng |
| 18 | Áp data minimization/retention/erasure policy có legal basis rõ | Audit metadata không đồng nghĩa giữ raw payload mãi |

### Bài thực hành mở rộng

Thiết kế **break-glass để khôi phục tenant đang bị suspended**. Policy của ví dụ ở mục 12 đang **từ chối tenant suspended**. Hãy xây dựng **một action và resource policy mới**, chỉ cho phép khôi phục trạng thái tenant bằng authority đặc biệt:

- Chủ thể nào được kích hoạt khi tenant không còn member active?
- Làm thế nào xác minh incident, external approver hoặc preapproved custody?
- Có cần hardware-backed MFA/offline identity nếu IdP down?
- TTL, tenant action ceiling, data residency và session binding ra sao?
- Những event nào phải ghi trước khi quyền có hiệu lực và trước khi commit?
- Nếu SIEM down, được tiếp tục trong protected spool mode đến đâu?
- Làm sao chặn cross-tenant/role grant và chống operator xóa audit?
- Khi nào reviewer độc lập có thể kết luận việc khôi phục là justified?

Viết một ma trận ít nhất 15 ca, gồm 5 ca DENY ngoài scope, 2 ca revoke/expiry, 2 ca outage, 2 ca audit integrity và một ca DENY nhưng database vẫn commit để kiểm enforcement.

## 29. Checklist triển khai Audit break-glass

### Governance và identity

- [ ] Có định nghĩa loại incident nào đủ điều kiện dùng break-glass; không dùng cho vận hành thường ngày.
- [ ] Có inventory emergency operators, eligibility, allowed action/resource/tenant và owners.
- [ ] Operator xác thực mạnh, session và device posture được verify; không dùng shared anonymous superadmin.
- [ ] Approval độc lập/SoD hoặc preauthorized exception được xác minh và audit; có reviewer độc lập sau đó.
- [ ] Grant bind incident, actor, tenant, action, resource, TTL, version và epoch; không dùng wildcard mặc định.
- [ ] Có quy trình offline recovery thật sự được chuẩn bị, rehearsal và key custody nếu cần.
- [ ] Không cho operator tạo role vĩnh viễn/đổi owner/tắt audit bằng emergency action khác scope.

### PEP/PDP và execution

- [ ] Mỗi entry point REST, GraphQL, gRPC, WebSocket, worker, CLI đều enforce đúng action/object/tenant/field.
- [ ] Actor/action/resource/context lấy từ trusted verifier/PIP/DB; header/body do client khai chỉ là input.
- [ ] PDP default DENY/INDETERMINATE khi facts thiếu, incident/grant/session không hợp lệ.
- [ ] Read projection và write field allowlist được enforce tại service/data layer.
- [ ] Transaction CAS/recheck TTL, incident/approval/grant, epoch và resource state trước commit.
- [ ] Quyết định PERMIT không tự được ghi là execution success; rollback/partial failure phải có outcome riêng.
- [ ] Queue/worker/OBO/delegation không mở rộng quyền; job cũ được revalidate tại execution.
- [ ] Grant revoke/expire lan tới token/session/worker/cache/WebSocket theo contract; có health/ack alert.
- [ ] Gia hạn quyền cần request/decision mới, không tự refresh bởi heartbeat.

### Audit/evidence

- [ ] Ghi request, approval/exception, activation, session, mỗi operation decision/outcome, deny, expiry/revoke và review.
- [ ] Event giữ actor thật, workload, incident, grant, action, tenant/resource, policy/epoch và operation/transaction IDs.
- [ ] Activation/grant và required audit được ghi bền vững trước khi authority active.
- [ ] Business commit và outcome/outbox ghi atomically theo phạm vi transaction.
- [ ] Audit source/producer identity được xác minh, schema strict, eventId dedupe và integrity verification.
- [ ] Có tamper-evident checkpoints/append-only/WORM hoặc biện pháp tương đương, chống emergency operator sửa/xóa.
- [ ] Theo dõi sequence gaps, outbox/collector lag, clock skew, event loss và retention changes.
- [ ] Không lưu raw token, document content, private keys, PII không cần thiết trong audit/SIEM/session recording.
- [ ] Audit evidence search/export có tenant/field/role PEP và retention/legal hold.
- [ ] Protected spool/outage recovery có durability, encryption, quota, monitoring và reconciliation.
- [ ] Không có kênh audit an toàn thì không biến failure thành generic PERMIT.

### Alert, review và thử nghiệm

- [ ] Alert SOC/on-call khi activation, expiry/revoke bất thường, outside-scope deny, audit outage, integrity gap.
- [ ] DENY+verified committed/delivered side effect được nâng mức critical và điều tra PEP ngay.
- [ ] Alert dedupe/cooldown nhưng không suppress critical escalation; không rò raw data qua notification.
- [ ] Hậu kiểm độc lập có deadline, disposition, evidence index, follow-up owner và remediation.
- [ ] Không cho operator tự review/approve/purge evidence của chính mình.
- [ ] Test actor/session/TTL/tenant/object/action/field/approval/exception/epoch với boundary cases.
- [ ] Test race revoke vs commit, queued job sau expiry, duplicate requests, outbox retry và multi-node lag.
- [ ] Test IdP/SIEM outage, protected spool full, restart/recovery, integrity/sequence checkpoint.
- [ ] Negative tests đối chiếu DB, queue, file artifacts, WebSocket delivery, session logs và audit.
- [ ] Rehearsal break-glass và review hậu kiểm theo lịch; sửa policy/runbook khi phát hiện gap.

## 30. Ghi nhớ

**Audit break-glass không chỉ là lưu lại một lần đăng nhập admin khẩn cấp.** Đây là **chuỗi chứng cứ có thẩm quyền** từ request/approval hoặc preauthorized exception, activation, grant/session, **từng quyết định và từng kết quả thao tác**, đến revoke/expiry, kiểm tra propagation và **hậu kiểm độc lập**. Mỗi lần dùng quyền phải gắn **subject – action – resource – context**, tenant, object/field scope, incident, grant version và policy/epoch, thay vì dùng `isEmergency=true` hoặc một role admin toàn cục.

**Break-glass cần cả phòng ngừa lẫn phát hiện.** PEP/PDP server-side kiểm action, resource và thời hạn tại điểm sử dụng; transaction/outbox bảo đảm outcome đúng và có thể đối soát; tamper-evident storage, protected checkpoints, identity/session provenance và SoD giảm nguy cơ xóa dấu vết; monitoring phát hiện vượt scope, stale authority, thiếu log và **DENY nhưng vẫn có side effect**. Khi hạ tầng giám sát hoặc IdP gặp sự cố, chỉ dùng **contingency path được chuẩn bị, xác minh và audit an toàn**, không tự fail open. Một quy trình break-glass chỉ hoàn chỉnh khi có thể trả lời đáng tin: **ai dùng quyền gì, tại sao, trên dữ liệu nào, kết quả gì, quyền đã được thu hồi ra sao và ai đã review độc lập**.
