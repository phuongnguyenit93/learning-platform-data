# Đặt kiểm soát phê duyệt cho tự động hóa có thể thay đổi hệ thống

Tự động hóa incident response có thể giảm thời gian thao tác và tránh lỗi thủ công, nhưng nhiều hành động của nó tạo side effect trực tiếp: restart workload, đổi traffic routing, tắt feature flag, scale capacity, pause queue, sửa configuration, revoke credential hoặc chạy data recovery. Một workflow chạy đúng code vẫn có thể gây sự cố nếu chọn sai environment, scope quá rộng, dùng dữ liệu cũ hoặc thực hiện hành động vượt quyền. Vì vậy, approval phải là một phần của thiết kế automation, gắn với rủi ro và nội dung thao tác cụ thể.

Bài thuộc chương **Công cụ và tự động hóa** của module **DEVOPS_INCIDENT_MANAGEMENT**. Bài hướng dẫn thiết kế kiểm soát phê duyệt cho automation có thể thay đổi hệ thống. Nội dung bao gồm phân loại mức rủi ro; approval matrix; policy-as-code; xác thực danh tính và thẩm quyền approver; separation of duties; approval có scope và thời hạn; preview/diff; ràng buộc approval với payload; revalidation trước execute; idempotency/replay protection; execution guardrails; break-glass; audit; xử lý lỗi; kiểm thử và metrics.

> **Nguyên tắc:** Approval là sự đồng ý có chủ đích đối với một hành động, target, scope, thời điểm và phiên bản nội dung xác định. Không xem việc mở ticket, nhấn nút chung chung hoặc có người trong channel là approval. Nếu hành động thay đổi sau khi duyệt, trạng thái, quyền hạn hoặc điều kiện môi trường thay đổi, phải kiểm tra lại trước khi thực thi.

Các mức rủi ro, role, ngưỡng và cấu hình trong bài là ví dụ đào tạo. Áp dụng policy, change management, security, privacy, data recovery và risk acceptance authority của tổ chức. Không tự tạo ngưỡng production hoặc suy diễn thẩm quyền từ chức danh chung.

## 1. Vì sao automation cần approval control?

Automation có thể thực hiện nhanh hơn con người, nhưng tốc độ cũng làm sai sót lan rộng nhanh hơn. Một lỗi mapping có thể restart nhầm service; một rule sai có thể tắt feature cho mọi tenant; một retry có thể tạo duplicate transaction; một bot có quyền admin có thể sửa resource ngoài incident scope.

Approval control giúp:

- Đảm bảo hành động đúng mục tiêu và đúng incident;
- Xác minh người yêu cầu và người phê duyệt có thẩm quyền;
- Giới hạn target, environment, tenant, region và số lượng resource;
- Cho approver xem trước tác động và nội dung sẽ chạy;
- Ngăn thay đổi payload sau approval;
- Yêu cầu nhiều người xác nhận với thao tác rủi ro cao;
- Ghi lại quyết định, evidence, actor và kết quả;
- Bảo đảm có stop, expiry, rollback hoặc compensation path.

Approval không thay thế testing, authorization, change control hay runtime guardrails. Đây là một lớp trong defense-in-depth.

## 2. Xác định automation nào có side effect

Phân biệt theo hành động thực tế, không theo tên workflow. Một workflow tên “health check” có thể chứa bước restart; một workflow “incident helper” có thể gửi thông báo ra khách hàng hoặc sửa production config.

| Nhóm hành động | Ví dụ | Side effect |
|---|---|---|
| **Read-only** | Đọc metrics, lấy deployment history, tổng hợp log | Không thay đổi trạng thái hệ thống |
| **Draft-only** | Tạo bản nháp status update hoặc runbook suggestion | Tạo nội dung chưa phát hành |
| **Bounded reversible** | Restart một instance đã drain, bật/tắt feature flag theo cohort | Thay đổi có phạm vi và có thể đảo ngược |
| **Operational change** | Scale workload, shift traffic, pause/resume consumer | Có thể ảnh hưởng availability/capacity |
| **Destructive/data change** | Xóa queue, restore database, replay event, sửa ledger | Có thể mất hoặc thay đổi dữ liệu |
| **Security/access change** | Revoke credential, thay policy, cô lập tenant | Có thể ảnh hưởng access hoặc evidence |
| **External communication** | Gửi thông báo customer/regulator/partner | Tác động ngoài hệ thống nội bộ, có thể không thu hồi |

Một workflow có nhiều bước phải được đánh giá theo bước có rủi ro cao nhất và theo tổ hợp side effect. Không phân loại toàn bộ workflow là read-only chỉ vì bước đầu tiên chỉ đọc dữ liệu.

## 3. Phân loại mức rủi ro

Có thể dùng bốn mức làm khung ban đầu:

| Mức | Đặc điểm | Kiểm soát điển hình |
|---|---|---|
| **R0 — Read-only** | Không mutation, không external send | Authorization đọc, audit theo policy |
| **R1 — Low/bounded** | Tác động nhỏ, reversible, scope hẹp, blast radius thấp | Policy auto-approval hoặc một approver được ủy quyền |
| **R2 — Significant** | Thay đổi production có thể ảnh hưởng một service/region/nhóm tenant | Human approval, preview, change reference, validation |
| **R3 — High/critical** | Destructive, data/security-sensitive, cross-region, broad access hoặc khó đảo ngược | Dual control/multiple approvals, explicit scope, specialist authority, strong audit |

Đây là mô hình minh họa. Tổ chức có thể dùng risk score hoặc nhiều tier hơn. Mức rủi ro cần xét cả impact, likelihood, reversibility, scope, sensitivity, uncertainty và khả năng phát hiện/khôi phục.

### 3.1. Các yếu tố tăng risk

- Production hoặc environment có dữ liệu thật;
- Nhiều tenant/region/service bị tác động;
- Thao tác destructive hoặc khó đảo ngược;
- Thay đổi database, identity, security policy hoặc payment state;
- Tác động tới customer/regulatory communication;
- Thiếu observability hoặc rollback path;
- Thông tin target/scope không chắc chắn;
- Hành động chạy đồng thời hoặc trên nhiều resource;
- Có thể tạo duplicate side effect khi retry.

### 3.2. Không chỉ dựa vào severity incident

Incident SEV1 không có nghĩa mọi action đều cần cùng loại approval; một thao tác read-only vẫn là read-only. Ngược lại, action destructive trong incident SEV3 vẫn cần kiểm soát cao. Incident severity và automation action risk là hai thuộc tính khác nhau.

## 4. Lập approval matrix theo action và scope

Approval matrix xác định ai được yêu cầu, ai được duyệt, ai thực thi và khi nào cần nhiều approver.

| Action | Scope | Approval mẫu | Kiểm soát bổ sung |
|---|---|---|---|
| Tạo draft incident update | Internal draft | Communications role hoặc policy auto | Không publish |
| Restart một replica đã drain | Một instance | On-call/service operator | Health check, max one-at-a-time |
| Tắt feature flag | Một cohort | Service owner/IC theo policy | Flag scope, expiry, verify |
| Shift traffic | Một region/cohort | IC + service/platform approver | Capacity, canary, stop threshold |
| Pause queue consumer | Queue cụ thể | Operations lead | Backlog/age monitoring |
| Xóa/replay queue | Data domain | Data owner + designated approver | Snapshot, dedupe, dry-run |
| Restore database | Production dataset | Recovery authority + dual control | Recovery point, RPO/RTO, validation |
| Revoke credential | Identity/security scope | Security authority hoặc emergency policy | Preserve evidence, replacement path |
| Customer/regulatory notice | External audience | Authorized comms/legal/business role | Content/version/audience approval |

Matrix thật phải chỉ rõ role, scope, backup approver, escalation path, time window và policy version. Không hard-code tên cá nhân khi on-call rotation thay đổi.

## 5. Approval không đồng nghĩa authorization

Hai câu hỏi cần được trả lời riêng:

- **Authorization:** identity này có quyền gọi API hoặc thay đổi resource này không?
- **Approval:** hành động cụ thể này đã được người có thẩm quyền cho phép chưa?

Một service account có permission không có nghĩa mọi mutation đều được duyệt. Một người quản lý đã nhấn approve cũng không có nghĩa executor được cấp quyền truy cập resource. Cần kiểm tra cả hai trước khi chạy.

Authorization nên được thực thi tại API/resource boundary. Approval service không được dùng như cách cấp quyền rộng hoặc thay thế IAM.

## 6. Xác minh danh tính và thẩm quyền approver

### 6.1. Xác thực identity

Approval phải gắn với identity đã xác thực qua hệ thống danh tính được tổ chức tin cậy. Ghi actor ID, role/entitlement, authentication context và timestamp. Không chấp nhận tên hiển thị, comment tự do hoặc message trong chat làm bằng chứng duy nhất.

### 6.2. Kiểm tra authority theo resource

Approver cần thẩm quyền phù hợp với:

- Service/environment;
- Tenant/region/data domain;
- Loại hành động;
- Risk tier;
- Change window;
- Security/privacy/business scope.

Một người có quyền approve restart service A không tự động có quyền approve restore database B hoặc gửi thông báo pháp lý.

### 6.3. Delegation và backup approver

Nếu delegate được phép, ghi ai ủy quyền, scope, thời hạn và policy. Không dùng tài khoản chung. Khi approver chính không sẵn sàng, route tới backup role được định nghĩa; không tự hạ mức kiểm soát chỉ để tránh chờ.

## 7. Separation of duties

Với hành động có rủi ro đáng kể, tách người yêu cầu, người phê duyệt và người thực thi khi có thể.

| Vai trò | Trách nhiệm |
|---|---|
| **Requester** | Nêu mục tiêu, scope, evidence và lý do |
| **Reviewer/approver** | Đánh giá risk, authority, preview và điều kiện |
| **Executor** | Thực thi đúng payload được duyệt |
| **Verifier** | Kiểm tra kết quả và side effects |
| **Risk owner** | Theo dõi residual risk và chấp nhận trong thẩm quyền |

Một người có thể giữ nhiều vai trò với action low-risk theo policy. Với destructive/security-sensitive action, yêu cầu độc lập rõ ràng hơn. Không để automation tự tạo request, tự approve và tự execute cùng một mutation chỉ vì workflow technically cho phép.

## 8. Approval phải gắn với hành động cụ thể

Một approval record cần xác định:

- Request ID và incident/change reference;
- Action type và operation;
- Target resource IDs;
- Environment, region, tenant và scope;
- Payload/parameters hoặc immutable digest;
- Expected effect và blast radius;
- Risk tier;
- Preconditions và stop conditions;
- Rollback/compensation plan;
- Requested execution window;
- Requester, approver, executor role;
- Policy version và approval expiry.

Câu “Approved” không có context không đủ. Approver cần biết chính xác hành động nào được duyệt, ở đâu, trong phạm vi nào và tới khi nào.

## 9. Preview, dry-run và impact analysis

Trước approval, automation nên tạo preview dễ đọc:

- Resource hiện tại và target;
- Trạng thái trước/sau dự kiến;
- Các field/config sẽ thay đổi;
- Số lượng resource/tenant/region;
- Dependency và downstream effects;
- Lệnh/API operation dự kiến;
- Data side effects;
- Guardrails và stop conditions;
- Rollback/compensation;
- Warnings, unknowns và missing telemetry.

Dry-run chỉ hữu ích nếu nó mô phỏng đúng semantics. Nếu API dry-run không bao gồm side effects của provider, cần ghi giới hạn. Approver không nên suy luận “không có diff” đồng nghĩa không có tác động.

### 9.1. Diff cần có context

Với config update, hiển thị diff trước/sau. Với traffic shift, hiển thị tỷ lệ hiện tại/target và capacity. Với queue replay, hiển thị count, time range, dedupe strategy và target consumer. Với access change, hiển thị principal, permission và duration.

## 10. Ràng buộc approval với payload đã duyệt

Đây là kiểm soát chống thay đổi giữa lúc approve và execute (time-of-check/time-of-use).

1. Tạo request và normalize payload;
2. Tạo immutable preview/version hoặc cryptographic digest;
3. Approver xem đúng preview đó;
4. Lưu approval cùng request ID, payload digest, target và policy version;
5. Trước execute, tính lại digest và kiểm tra target/state;
6. Nếu payload, scope, target hoặc policy thay đổi, invalidate approval và yêu cầu review lại.

Không cho phép thay một tham số quan trọng sau approval rồi tiếp tục dùng approval cũ. Việc thay đổi format không liên quan có thể được canonicalize, nhưng semantics của action phải giữ nguyên.

## 11. Approval lifecycle

Một state machine tham khảo:

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Validating
    Validating --> Rejected: Policy or precheck fails
    Validating --> PendingApproval: Valid request
    PendingApproval --> Approved: Authorized approver accepts
    PendingApproval --> Rejected: Approver rejects
    PendingApproval --> Expired: Deadline passes
    Approved --> Revalidating: Execution requested
    Revalidating --> Executing: Payload and state still match
    Revalidating --> PendingApproval: Material change
    Revalidating --> Cancelled: Preconditions fail
    Executing --> Succeeded
    Executing --> Failed
    Executing --> PartiallySucceeded
    Approved --> Cancelled: Request withdrawn
    Succeeded --> [*]
    Failed --> [*]
    PartiallySucceeded --> [*]
    Rejected --> [*]
    Expired --> [*]
```

State phải được lưu bền vững và transition có actor/time/reason. Không suy ra Approved từ việc request không bị phản hồi hoặc một timer hết hạn.

## 12. Approval có scope và thời hạn

Approval cần giới hạn theo:

- Một incident/request cụ thể;
- Một hoặc một tập target IDs đã xác định;
- Environment/region/tenant;
- Số lượng hoặc tỷ lệ resource tối đa;
- Action và parameters;
- Execution window;
- Một lần hoặc số lần thực hiện;
- Policy version;
- Điều kiện invalidation.

Ví dụ approval cho canary 5% không cho phép tự mở rộng lên 100%. Nếu rollout cần mở rộng, workflow phải chạy decision gate và approval tương ứng theo policy.

### 12.1. Expiry

Khi approval hết hạn, không execute. Requester có thể tạo request mới hoặc xin gia hạn theo policy, nhưng phải revalidate target, risk, policy và current system state. Không tự gia hạn vô hạn.

### 12.2. Invalidation

Approval bị vô hiệu nếu payload/target thay đổi, incident state thay đổi đáng kể, risk tier tăng, approver mất authority, policy bị thu hồi, precondition không còn đúng hoặc execution window kết thúc.

## 13. Policy-as-code

Policy-as-code giúp áp dụng nhất quán action classification, authority, required approvals và runtime constraints.

Một policy có thể quyết định:

- Action có được phép tự động chạy không;
- Risk tier dựa trên environment, scope và reversibility;
- Role nào được approve;
- Có cần dual control không;
- Required preview/evidence;
- Expiry và execution window;
- Guardrails/limits;
- Break-glass eligibility;
- Audit và notification requirements.

Policy cần owner, version, review, test và change control. Không để mỗi automation tự định nghĩa quy tắc approval riêng mà không có governance chung.

### 13.1. Ví dụ policy YAML

```yaml
policy_id: incident-automation-approval-v1
version: 1
owner: reliability-governance

defaults:
  mutation_requires_authorization: true
  approval_binding: payload_digest
  approval_expiry_minutes: 30
  revalidate_before_execute: true
  audit_all_transitions: true

rules:
  - match:
      action: read_metrics
      environment: any
    risk: R0
    approval: none
    execution: allowed

  - match:
      action: restart_replica
      environment: production
      max_targets: 1
    risk: R1
    approval:
      mode: delegated_policy
      role: service-operator
    guardrails:
      require_drained_target: true
      max_concurrency: 1
      health_check_after: true

  - match:
      action: shift_traffic
      environment: production
    risk: R2
    approval:
      mode: human
      roles:
        - incident-commander
        - service-owner
      min_approvals: 1
    guardrails:
      max_scope: approved_cohort
      revalidate_capacity: true
      stop_on_guardrail_breach: true

  - match:
      action: restore_database
      environment: production
    risk: R3
    approval:
      mode: dual_control
      roles:
        - data-recovery-authority
        - incident-commander
      min_approvals: 2
    guardrails:
      require_verified_recovery_point: true
      require_restore_plan: true
      require_data_validation: true

controls:
  deny_if_no_matching_rule: true
  deny_if_approver_is_requester_for_R3: true
  invalidate_on_payload_change: true
```

Đây là cấu hình minh họa, không phải policy production. Schema thật cần validate role, scope, action names, expiry, precedence và fail behavior.

## 14. Thực thi có guardrails

Approval không đủ để bảo đảm execution an toàn. Ngay trước và trong khi chạy, cần:

- Revalidate incident/request state;
- Kiểm tra resource ownership và current version;
- Kiểm tra authorization của executor;
- Kiểm tra payload digest;
- Giới hạn concurrency, rate và batch size;
- Dùng canary/cohort nếu có thể;
- Kiểm tra quota/capacity;
- Dừng khi telemetry stale hoặc guardrail fail;
- Ghi progress và partial success;
- Chặn bước tiếp theo khi state không rõ.

Guardrails nên được thực thi ở execution service/API, không chỉ là hướng dẫn trong approval UI.

## 15. Idempotency, duplicate request và replay protection

Approval có thể bị submit nhiều lần hoặc webhook được gửi lại. Mỗi request/action cần idempotency key và unique execution record.

- Duplicate approval event không tạo thêm execution;
- Retry sau timeout phải query execution state trước;
- Một approval không được dùng cho action khác;
- Request đã succeeded không được chạy lại nếu không có explicit re-execution policy;
- Replay event cũ phải bị chặn bằng event ID/sequence/version;
- Partial success phải ghi rõ target đã thay đổi và target còn lại.

Idempotency không có nghĩa mọi hành động đều an toàn để retry. Với non-idempotent operation, cần reconciliation hoặc compensation.

## 16. Concurrency và race conditions

Hai request có thể cùng được duyệt trên cùng resource. Trước execute cần lock/lease hoặc compare-and-set theo resource version. Nếu state thay đổi từ sau preview, dừng và tạo preview mới.

Ví dụ: hai automation cùng giảm capacity; một automation khác vừa shift traffic; một người vừa disable flag thủ công; hoặc incident vừa chuyển sang resolved. Approval cũ không nên cho phép mutation trên state mới mà chưa được đánh giá.

## 17. Break-glass và emergency approval

Trong incident nghiêm trọng, thời gian chờ approval thông thường có thể làm tăng impact. Break-glass là một đường xử lý ngoại lệ được thiết kế trước, không phải bỏ toàn bộ kiểm soát.

Cần xác định:

- Những action nào đủ điều kiện;
- Trigger và người có quyền kích hoạt;
- Identity đặc biệt và scope tối thiểu;
- Thời hạn quyền;
- Dual control nếu khả thi;
- Notification tới IC/security/change authority;
- Audit đầy đủ trước/trong/sau hành động;
- Review bắt buộc sau khi sự cố ổn định;
- Điều kiện revoke access.

Không dùng break-glass để bỏ qua security control, che giấu hành động hoặc hợp thức hóa mutation ngoài scope. Nếu không thể có approver thứ hai ngay lập tức, policy phải nói rõ ngoại lệ, điều kiện và hậu kiểm.

## 18. Tự động approval có được không?

Có thể cho phép policy auto-approval đối với action low-risk, bounded, reversible và có precondition/guardrail rõ. Ví dụ restart một replica đã drain trong giới hạn concurrency có thể được policy cho phép.

Auto-approval cần:

- Action allowlist;
- Target/scope giới hạn;
- Risk tier tối đa;
- Policy version được phê duyệt;
- Executor identity riêng;
- Revalidation và runtime guardrails;
- Rate/concurrency limit;
- Audit và notification;
- Kill switch cho automation;
- Test và periodic review.

Không auto-approve chỉ vì action lặp lại nhiều lần. Tần suất cao không chứng minh risk thấp. Nếu environment, scope, data classification hoặc uncertainty thay đổi, rule phải đánh giá lại.

## 19. Audit trail và evidence

Ghi lại ít nhất:

- Request ID, incident/change ID;
- Action type, target, scope;
- Payload digest và preview reference;
- Risk tier và policy version;
- Requester, approver, executor, verifier;
- Approval/rejection reason;
- Authentication/authority context;
- Timestamps, expiry và execution window;
- Preconditions/revalidation results;
- Execution events, API response references;
- Partial/success/failure outcome;
- Rollback/compensation actions;
- Notifications và post-action review.

Audit nên append-only hoặc có kiểm soát chống sửa/xóa. Hạn chế lưu secrets và dữ liệu cá nhân; lưu reference an toàn tới evidence thay vì sao chép payload nhạy cảm.

## 20. Failure handling

| Failure | Rủi ro | Hành động |
|---|---|---|
| Approval service unavailable | Không xác định được quyền duyệt | Fail closed cho mutation cần approval; dùng emergency policy nếu đủ điều kiện |
| Identity provider unavailable | Không xác thực actor | Không chấp nhận approval không xác minh |
| Policy engine lỗi | Không phân loại/authorize được | Deny hoặc pause mutation |
| Payload thay đổi sau approve | Approval không còn đúng | Invalidate và yêu cầu approve lại |
| Approval hết hạn | Thực thi ngoài thời gian cho phép | Expire, revalidate và xin mới |
| Duplicate webhook | Execute lặp | Idempotency key và execution registry |
| Resource state thay đổi | Preview stale | Revalidate, regenerate diff |
| Approver mất authority | Quyết định không hợp lệ | Kiểm tra entitlement tại execution |
| Partial execution | Một phần resource đã đổi | Dừng phần còn lại, reconcile và quyết định tiếp |
| Audit sink lỗi | Thiếu evidence | Buffer bền vững; hạn chế action nhạy cảm theo policy |
| Executor permission thiếu | Mutation bị từ chối | Không mượn token người khác; route IAM owner |

Không mặc định retry mọi lỗi. Lỗi transient có thể retry theo budget; lỗi authority, policy, payload mismatch hoặc precondition phải dừng và xử lý nguyên nhân.

## 21. Runbook xử lý một approval request

1. Xác nhận incident/change reference và requester identity.
2. Xác định action, target, environment và scope.
3. Đọc risk classification và policy version.
4. Kiểm tra preconditions, dependency và current state.
5. Tạo preview/diff cùng expected impact và rollback path.
6. Xác định approver role và separation-of-duties requirement.
7. Gửi approval request gắn với payload digest và expiry.
8. Lưu decision, actor, reason và timestamp.
9. Trước execute, revalidate authority, payload, target, state và window.
10. Execute qua identity có quyền tối thiểu.
11. Theo dõi guardrails và stop conditions.
12. Verify technical/business/data outcome.
13. Ghi audit, notify owner và tạo follow-up nếu cần.
14. Revoke temporary permission và đóng request theo state machine.

### 21.1. Điều kiện dừng

Dừng trước execution nếu target mơ hồ, preview thiếu, payload digest mismatch, approver không đủ quyền, request hết hạn, risk tier tăng, telemetry stale, resource state thay đổi hoặc rollback/compensation path không sẵn sàng theo policy.

## 22. Mẫu approval request

```markdown
# Approval Request — INC-2026-042

- Request ID:
- Incident / change reference:
- Action:
- Risk tier:
- Environment / region / tenant:
- Target resource IDs:
- Requested execution window:
- Requester / team:

## Purpose and expected outcome
- Objective:
- Current state:
- Expected state:
- Customer/service impact:

## Preview
- Exact operations:
- Parameters/diff:
- Payload digest:
- Resource count / blast radius:
- Dependencies:
- Unknowns/warnings:

## Safety
- Preconditions:
- Stop conditions:
- Guardrails:
- Rollback/compensation:
- Validation plan:

## Approval
- Required role(s):
- Required approval count:
- Separation-of-duties check:
- Expiry:
- Policy version:

## Decision
- Approved / Rejected / Expired:
- Approver identity:
- Decision time:
- Rationale:
```

## 23. Mẫu execution record

JSON minh họa:

```json
{
  "request_id": "APR-2026-0042",
  "incident_id": "INC-2026-042",
  "action": "shift_traffic",
  "risk_tier": "R2",
  "environment": "production",
  "scope": {
    "service": "checkout-api",
    "region": "ap-southeast",
    "cohort": "canary"
  },
  "payload_digest": "sha256:example-digest",
  "policy_version": "incident-automation-approval-v1",
  "approval": {
    "state": "APPROVED",
    "approver_role": "incident-commander",
    "approver_id": "user-reference",
    "approved_at": "2026-12-01T10:30:00Z",
    "expires_at": "2026-12-01T11:00:00Z"
  },
  "execution": {
    "state": "PENDING_REVALIDATION",
    "idempotency_key": "INC-2026-042:APR-2026-0042",
    "max_scope": "approved-canary-cohort"
  }
}
```

Payload thực cần schema validation, identity reference đáng tin cậy, digest được tính trên canonical payload và không chứa secret. Ví dụ không cấp quyền hoặc chứng minh một approval thật.

## 24. Kiểm thử approval controls

### 24.1. Policy tests

- Read-only action không bị yêu cầu approval mutation không cần thiết;
- Production mutation chọn đúng risk tier;
- Destructive action yêu cầu đúng authority/dual control;
- Requester không tự approve khi policy cấm;
- Scope rộng hơn policy bị deny;
- Approval hết hạn hoặc policy revoked không execute;
- Break-glass chỉ hoạt động với trigger/role hợp lệ.

### 24.2. Integration tests

- Preview khớp payload thực thi;
- Thay payload sau approve làm invalidation;
- Authority được recheck trước execution;
- Duplicate approval event không tạo duplicate action;
- State change giữa approval và execute làm request pause;
- Partial execution được reconcile;
- Audit có đầy đủ actor, policy, digest và outcome;
- Executor chỉ có permission cần thiết.

### 24.3. Failure injection

Thử approval API timeout, identity provider outage, stale resource version, policy update giữa hai bước, event replay, lock contention, approver entitlement revoked, audit sink unavailable và execution timeout sau partial success.

## 25. Metrics đánh giá approval governance

| Metric | Ý nghĩa | Cách diễn giải |
|---|---|---|
| **Approval coverage** | Tỷ lệ mutation đi qua control theo policy | Không tính read-only không cần approval |
| **Unauthorized mutation attempts** | Lần action bị chặn do thiếu quyền/approval | Phân tích policy gap và misuse |
| **Approval latency** | Thời gian từ request tới decision | Theo risk tier, không khuyến khích approve vội |
| **Stale approval rejection** | Approval bị vô hiệu do payload/state/policy đổi | Kiểm tra preview/revalidation |
| **Separation-of-duties compliance** | Tỷ lệ request tuân thủ role separation | Theo action class |
| **Break-glass usage/review** | Số lần và chất lượng hậu kiểm | Tìm pattern lạm dụng hoặc gap |
| **Duplicate execution rate** | Action lặp do retry/replay | Kiểm tra idempotency |
| **Policy denial rate** | Request bị deny theo policy | Phân loại deny hợp lệ và policy sai |
| **Audit completeness** | Tỷ lệ execution có đầy đủ evidence | Hỗ trợ investigation |
| **Post-action validation coverage** | Tỷ lệ mutation có outcome verification | Không dùng API success thay thế |

Không tối ưu approval latency bằng cách bỏ bớt review cần thiết. Mục tiêu là kiểm soát đúng rủi ro mà vẫn cho phép action hợp lệ diễn ra kịp thời.

## 26. Tám tình huống luyện tập

### Tình huống A — Payload đổi sau approval

**Quan sát:** Approver duyệt shift 5% traffic, workflow sau đó đổi target thành 50%.

**Xử lý:** Digest mismatch làm approval invalid; tạo preview mới, tính lại risk và xin approval đúng scope.

### Tình huống B — Requester tự approve

**Quan sát:** Người tạo request cũng có role approver và tự bấm approve cho restore production database.

**Xử lý:** Áp separation of duties/dual control; từ chối decision không hợp lệ, route tới recovery authority độc lập.

### Tình huống C — Approval hết hạn khi queue đang chờ

**Quan sát:** Request được duyệt nhưng execution worker chỉ chạy sau expiry.

**Xử lý:** Không execute; revalidate state, tạo request/approval mới theo policy.

### Tình huống D — Identity provider không khả dụng

**Quan sát:** Bot không thể xác minh approver identity.

**Xử lý:** Fail closed cho mutation thường; chỉ dùng break-glass đã định nghĩa nếu trigger và authority hợp lệ.

### Tình huống E — Hai automation thay đổi cùng resource

**Quan sát:** Một workflow scale down trong khi workflow khác shift traffic vào cùng pool.

**Xử lý:** Resource lock/version check, revalidate capacity và state; dừng request stale.

### Tình huống F — Restart low-risk bị policy nâng thành R2

**Quan sát:** Một replica restart bình thường, nhưng instance hiện giữ state chưa drain.

**Xử lý:** Risk reclassification theo runtime state; yêu cầu drain/precondition hoặc approval bổ sung.

### Tình huống G — Break-glass không có hậu kiểm

**Quan sát:** Credential emergency được dùng nhưng không có review hoặc revoke.

**Xử lý:** Kích hoạt post-action review, ghi evidence, xác định residual risk, rotate/revoke access và sửa control gap.

### Tình huống H — API timeout sau partial execution

**Quan sát:** Một số target đã đổi nhưng executor không nhận được response hoàn chỉnh.

**Xử lý:** Query execution registry/resource state, không retry mù; reconcile target-by-target và quyết định tiếp theo theo approval scope.

## 27. Diễn tập và postmortem

### 27.1. Sáu bài tabletop

**Bài tập A — Approval theo risk tier.** Nhóm phân loại read-only, reversible và destructive actions, chọn approver/dual control phù hợp.

**Bài tập B — Preview và payload binding.** Nhóm thay đổi một tham số sau approval và xác định vì sao phải invalidate.

**Bài tập C — Stale approval.** Nhóm xử lý expiry, policy version mới và resource state đã thay đổi.

**Bài tập D — Break-glass.** Nhóm kích hoạt emergency path, kiểm tra scope, audit, notification và hậu kiểm.

**Bài tập E — Partial execution.** Nhóm xử lý timeout, idempotency và reconciliation mà không nhân đôi side effect.

**Bài tập F — Separation of duties.** Nhóm phân vai requester, approver, executor và verifier trong action rủi ro cao.

### 27.2. Câu hỏi postmortem

- Automation có được phân loại theo side effect thực tế?
- Risk tier có xét scope, reversibility, sensitivity và uncertainty?
- Approval matrix có owner và authority rõ?
- Approver có xem đúng preview, diff và payload?
- Approval có gắn với target, scope, digest và expiry?
- Revalidation có chạy ngay trước execution?
- Requester/approver/executor có separation phù hợp?
- IAM authorization có được kiểm tra độc lập?
- Retry/replay/concurrency có thể tạo duplicate không?
- Break-glass có trigger, expiry và hậu kiểm?
- Audit có actor, evidence, policy version và outcome?
- Runbook/metrics có phát hiện stale approval và unsafe continuation?

Hành động cải tiến cần owner, deadline và acceptance criteria: action inventory, risk matrix, approval policy, payload binding, revalidation service, role/authority registry, execution guardrails, audit retention, break-glass review và tabletop định kỳ. Tập trung cải tiến control và thiết kế workflow, không quy lỗi cho cá nhân.

## 28. Checklist triển khai

- [ ] Inventory ghi nhận mọi automation có side effect.
- [ ] Read-only, draft-only và mutation được phân biệt rõ.
- [ ] Risk tier xét impact, scope, reversibility, sensitivity và uncertainty.
- [ ] Approval matrix có action, role, scope, authority và backup route.
- [ ] Approval tách biệt authorization của executor.
- [ ] Identity approver được xác thực và kiểm tra authority theo resource.
- [ ] Separation of duties áp dụng cho action rủi ro phù hợp.
- [ ] Preview/dry-run thể hiện target, diff, impact và side effects.
- [ ] Approval gắn request ID, payload digest, target, scope, policy version và expiry.
- [ ] Payload/target/policy change làm invalidation và reapproval.
- [ ] Approval lifecycle có state machine, actor, timestamp và reason.
- [ ] Execution revalidates identity, authority, state, digest và preconditions.
- [ ] Concurrency/rate/batch limits và stop conditions được thực thi runtime.
- [ ] Idempotency/replay protection ngăn duplicate execution.
- [ ] Partial success có reconciliation path.
- [ ] Break-glass có trigger, identity, scope, expiry, audit và post-review.
- [ ] Auto-approval chỉ dành cho allowlisted bounded low-risk actions.
- [ ] Audit trail có evidence và không lưu secret/PII không cần thiết.
- [ ] Failure của identity/policy/approval không làm mutation vượt kiểm soát.
- [ ] Có policy tests, integration tests và failure injection.
- [ ] Metrics đo approval coverage, stale approvals, duplicate execution và audit completeness.
- [ ] Findings từ incident/tabletop có owner và được verify.

**Ghi nhớ:** Approval cho automation phải kiểm soát chính xác hành động sẽ chạy, người có quyền cho phép, phạm vi tác động và thời điểm thực thi. Kết hợp risk tier, preview, separation of duties, payload binding, revalidation, runtime guardrails và audit. Khi request hoặc trạng thái hệ thống thay đổi sau approval, dừng và xin quyết định mới; không tái sử dụng sự đồng ý cũ cho một hành động khác.
