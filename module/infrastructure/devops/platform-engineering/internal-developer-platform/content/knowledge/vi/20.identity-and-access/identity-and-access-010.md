# Kiểm toán quyết định cấp quyền và thao tác đặc quyền

> **Chương:** Danh tính và quyền  
> **Module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM  
> **Bối cảnh:** Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua service catalog, template, self-service API và golden paths. Platform đưa ra nhiều quyết định authorization và thực hiện thao tác có đặc quyền trên cloud, Kubernetes, database, network, secrets, CI/CD và catalog. Mỗi quyết định cần có bằng chứng đủ để giải thích ai yêu cầu, ai hoặc thành phần nào thực thi, policy nào cho phép, tài nguyên nào bị tác động và kết quả thực tế ra sao.

## 1. Bài toán: có log thao tác nhưng không giải thích được vì sao quyền được cấp

Một developer yêu cầu mở quyền production deploy cho service invoice-api. Authorization service trả Allow, portal hiển thị thành công và adapter thực hiện thay đổi. Vài ngày sau, auditor hỏi:

- Ai là requester và ai đã approve?
- Người đó có thuộc owner team tại thời điểm quyết định không?
- Policy/rule version nào được đánh giá?
- Quyền được cấp cho principal nào, trên resource nào và trong bao lâu?
- Request có được thực thi đúng target đã duyệt không?
- Provider API thực sự đã thay đổi điều gì?
- Credential/session nào được dùng để thực hiện?
- Có thao tác nào vượt ngoài operation đã được cấp phép không?

Log hiện tại chỉ ghi `permission granted` và `role updated`. Không có policy input snapshot, decision ID, grant reference, provider request ID hoặc observed state. Đội platform không thể tái dựng quyết định, xác định actor hay chứng minh thay đổi nằm trong phạm vi được duyệt.

**Audit quyết định cấp quyền** cần ghi lại căn cứ, ngữ cảnh, kết quả và phiên bản policy tại thời điểm authorization. **Audit thao tác đặc quyền** cần nối quyết định đó với hành động thực tế trên hệ thống đích, credential/session và kết quả đã xác minh.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt audit authentication, authorization decision, grant lifecycle và provider action.
2. Xác định dữ liệu tối thiểu cần ghi cho Allow, Deny, Challenge, Pending và Error.
3. Thiết kế decision record có actor, subject, resource, action, context, policy version và reason.
4. Nối request, approval, delegation, operation, workload identity, credential session và provider event.
5. Kiểm toán JIT access, PAM, break-glass, impersonation và thao tác destructive.
6. Bảo vệ audit trail khỏi sửa/xóa, thiếu sự kiện, replay và giả mạo.
7. Thiết kế redaction, privacy, retention, access to audit và evidence export.
8. Xây dựng alert, reconciliation, threat model và test matrix cho privileged operations.
9. Đo audit coverage, decision quality và khả năng điều tra sự cố.

## 2. Audit trong IDP bao gồm những lớp nào?

Một hệ thống audit hoàn chỉnh cần bao phủ chuỗi từ yêu cầu tới kết quả. Mỗi lớp trả lời một câu hỏi khác nhau.

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| Authentication | Principal nào đã được xác thực? | User SSO, workload OIDC subject |
| Authorization | Action có được phép không? | Allow database.create trên target |
| Access grant | Quyền nào được cấp, cho ai, tới khi nào? | JIT grant production-read 30 phút |
| Approval | Ai duyệt và dựa trên evidence nào? | Service owner + incident commander |
| Execution | Adapter/workload nào thực hiện? | db-provisioner session |
| Provider audit | Backend nhận API call nào? | Cloud CreateDB request |
| Verification | Trạng thái thực tế sau thao tác? | DB private, encrypted, Ready |
| Governance | Có policy exception hay risk acceptance nào? | Exception có owner/expiry |

### Một log không thay thế toàn bộ audit

- Authentication log chứng minh một identity đã đăng nhập.
- Authorization log chứng minh policy engine đã quyết định.
- Grant log chứng minh quyền tạm thời được tạo, sửa hoặc thu hồi.
- Provider log chứng minh backend đã nhận API call.
- Application log giải thích luồng nghiệp vụ.
- Reconciliation record chứng minh desired và observed state khớp hoặc còn drift.

Cần correlation ID để liên kết các nguồn, nhưng vẫn phải giữ từng event độc lập và có nguồn phát rõ ràng.

## 3. Phân biệt decision, grant và privileged action

Ba khái niệm này thường bị trộn lẫn dẫn tới audit sai.

**Decision** là kết quả đánh giá một request tại một thời điểm. Ví dụ: policy cho phép service owner tạo staging database.

**Grant** là quyền hoặc delegation có vòng đời, phạm vi và chủ thể cụ thể. Ví dụ: cấp cho db-provisioner quyền create database trong billing staging cho operation op-271.

**Privileged action** là thao tác thực tế có side effect hoặc thay đổi quyền. Ví dụ: tạo database, thêm IAM binding, đọc secret value, xóa namespace hoặc thay policy.

Một decision Allow không có nghĩa provider action đã thành công. Một grant tồn tại không có nghĩa principal đã dùng grant. Một provider action thành công cũng không chứng minh authorization ban đầu đúng.

### Vòng đời liên kết

~~~mermaid
flowchart LR
    R["Access request"] --> D["Authorization decision"]
    D --> A["Approval / conditions"]
    A --> G["Grant issued"]
    G --> O["Operation created"]
    O --> C["Credential/session"]
    C --> P["Privileged provider action"]
    P --> V["Observed verification"]
    D --> L["Audit event chain"]
    G --> L
    O --> L
    C --> L
    P --> L
    V --> L
~~~

### Những trạng thái phải phân biệt

- Allowed: policy cho phép request.
- Denied: policy từ chối.
- Challenge/Step-up: cần xác thực hoặc điều kiện bổ sung.
- PendingApproval: cần reviewer.
- Granted: grant đã được tạo.
- Claimed/Executing: worker đã nhận operation.
- Succeeded: provider trả kết quả thành công.
- Verified: trạng thái thực tế đáp ứng postconditions.
- Failed/Partial: thao tác lỗi hoặc chỉ hoàn thành một phần.
- Revoked/Expired: grant hoặc credential không còn hiệu lực.

## 4. Audit decision record: ghi đủ ngữ cảnh để giải thích quyết định

Một decision record cần đủ thông tin để một người độc lập có thể hiểu vì sao policy engine trả Allow hoặc Deny. Không nên chỉ ghi `decision=true`.

### Các nhóm trường

| Nhóm | Trường gợi ý | Mục đích |
|---|---|---|
| Event identity | eventId, decisionId, schemaVersion | Nhận diện và version record |
| Time | occurredAt, receivedAt, evaluatedAt | Phân biệt thời gian nghiệp vụ và ingest |
| Actor | actorPrincipal, actorType, issuer | Ai gửi request |
| Subject | effectiveSubject, workloadSubject | Quyền đang được xét cho ai |
| Delegation | grantor, beneficiary, grantRef, chainRef | Quyền có được ủy quyền không |
| Request | action, resourceRef, operationRef | Hành động và target |
| Context | tenant, environment, source, device/workload attributes | Điều kiện đánh giá |
| Policy | policyId, version, bundleDigest, evaluatorVersion | Quy tắc nào đã chạy |
| Decision | outcome, reasonCodes, obligations | Kết quả và điều kiện |
| Approval | approvalRefs, reviewer principals | Evidence phê duyệt |
| Correlation | traceId, requestId, parentEventId | Nối các hệ thống |
| Integrity | producerId, sequence, signature/checksum | Nguồn và tính toàn vẹn |

### Ví dụ decision record

~~~json
{
  "schemaVersion": "1.0",
  "eventId": "evt-authz-271",
  "decisionId": "dec-271",
  "occurredAt": "2026-12-01T17:10:00Z",
  "actor": {
    "principal": "user://org/u-73",
    "type": "human"
  },
  "subject": {
    "principal": "worker://platform/db-provisioner",
    "type": "workload"
  },
  "action": "database.create",
  "resource": "database://billing/invoice-api/staging/orders",
  "context": {
    "tenant": "billing",
    "environment": "staging",
    "operationRef": "op-271"
  },
  "policy": {
    "id": "db-provisioning",
    "version": "v5",
    "bundleDigest": "sha256:example"
  },
  "decision": {
    "outcome": "ALLOW",
    "reasonCodes": ["OWNER_AUTHORIZED", "CAPABILITY_ALLOWED"],
    "obligations": ["USE_SCOPED_CREDENTIAL", "AUDIT_PROVIDER_CALL"]
  }
}
~~~

Dữ liệu trên là ví dụ minh họa. Không đưa email cá nhân, token hoặc secret vào record nếu stable principal reference và metadata đã đủ cho mục đích audit.

## 5. Actor, subject, beneficiary và effective principal

Một request có thể có nhiều vai trò danh tính:

- **Actor:** người hoặc workload trực tiếp gửi request.
- **Subject:** principal có quyền đang được đánh giá.
- **Beneficiary:** principal/resource nhận quyền.
- **Grantor:** authority cho phép ủy quyền.
- **Approver:** người hoặc policy authority xác nhận điều kiện.
- **Executor:** workload/adapter thực hiện hành động.
- **Provider principal:** identity mà cloud/Kubernetes/database nhìn thấy.

Ví dụ, developer yêu cầu platform tạo database; service owner approve; platform worker dùng workload identity gọi cloud API. Không ghi mọi hành động dưới một `platform-admin` vì sẽ mất attribution.

### Audit delegation chain

~~~text
actor = user://org/u-73
  -> request = req-271
  -> approver = user://org/service-owner-9
  -> grantor = authz://policy/db-provisioning-v5
  -> beneficiary = worker://platform/db-provisioner
  -> operation = op-271
  -> credential = sts-session/session-991
  -> providerPrincipal = cloud-role/db-staging-provisioner
  -> target = database://billing/invoice-api/staging/orders
~~~

### Không giả mạo actor bằng cách forward identity

Nếu platform thực thi thay developer, provider principal có thể là workload. Ghi developer là requester/initiator và workload là executor. Không gắn nhãn provider API call như thể developer trực tiếp gọi cloud nếu điều đó không đúng.

### Impersonation cần event riêng

Nếu administrator impersonate user để troubleshoot, audit phải ghi cả admin actor và impersonated subject, lý do, scope, thời điểm, approval và mọi action trong session. Không chỉ ghi subject bị impersonate.

## 6. Audit input và policy version

Để giải thích quyết định cũ, cần biết policy engine đã đánh giá dữ liệu nào và rule version nào. Chỉ giữ policy hiện tại là không đủ vì policy có thể đã thay đổi.

### Policy evidence

- Policy ID và version bất biến.
- Bundle digest hoặc commit/release reference.
- Evaluator/engine version.
- Input attributes đã dùng trong quyết định.
- Data source và version của ownership/membership/tenant mapping.
- Decision outcome, reason codes và obligations.
- Approval evidence và exception reference.
- Policy deployment time/effective window.

### Snapshot và data minimization

Không phải mọi input đều cần lưu nguyên văn. Ghi snapshot các thuộc tính thực sự ảnh hưởng quyết định, ví dụ `ownerTeam=billing`, `environment=production`, `mfaLevel=phishingResistant`, `grantExpiresAt`. Với dữ liệu nhạy cảm, lưu reference/version hoặc normalized assertion thay vì raw payload.

### Policy replay

Một số hệ thống muốn replay decision để điều tra. Replay phải sử dụng policy bundle và input snapshot lịch sử; chạy policy hiện tại trên dữ liệu hiện tại chỉ trả lời “nếu xét bây giờ thì sao”, không tái tạo quyết định trước đây.

## 7. Audit cho Allow, Deny, Step-up và policy error

Chỉ ghi Allow là một sai lầm. Deny và lỗi policy cũng là tín hiệu quan trọng để phát hiện probing, misconfiguration và false positive.

| Outcome | Điều cần ghi | Điều cần tránh |
|---|---|---|
| Allow | Action/resource, policy, obligations, grant reference | Chỉ ghi “success” |
| Deny | Reason code, policy, actor, target | Trả lộ rule nội bộ nhạy cảm cho requester |
| Step-up | Authentication requirement và kết quả | Ghi OTP, assertion hoặc secret |
| Pending approval | Reviewer/approval workflow và expiry | Tự coi request đã được phép |
| Policy error | Evaluator error, policy bundle, correlation | Fail open hoặc giấu lỗi |
| Indeterminate | Dependency unavailable/stale context | Ghi thành Deny/Allow giả |
| Override | Authority, reason, scope, expiry, evidence | Cho phép override không có actor |

### Fail closed nhưng audit đúng nguyên nhân

Nếu policy engine không truy cập được ownership registry, quyết định có thể là Indeterminate/Unavailable và request bị giữ lại. Không ghi Deny do user thiếu quyền nếu thực tế là dependency lỗi. Phân biệt security denial với system failure giúp vận hành đúng và không khuyến khích mở quyền để sửa outage.

## 8. Audit cho privileged action: trước, trong và sau thực thi

Privileged action cần nhiều mốc sự kiện hơn một log sau cùng.

### Pre-execution

- Request/decision/grant references.
- Actor, subject, executor và target.
- Action set/plan digest.
- Approval và policy version.
- Credential profile dự kiến.
- Precondition và resource generation.

### During execution

- Worker identity và lease/claim.
- Credential/session issuance reference và expiry.
- Provider endpoint/action/resource.
- Provider request ID và retry/idempotency key.
- Start/end time, attempt count và side-effect checkpoints.
- Cancel/revoke signal và actor gửi signal.

### Post-execution

- Provider response/status.
- Observed state và verification evidence.
- Drift/partial failure.
- Compensation/recovery action nếu có.
- Grant/session revoke/expiry.
- Final operation status và owner.

### Không coi provider success là Verified

Cloud API trả HTTP 200 có thể chỉ xác nhận request được chấp nhận. Cần observer đọc trạng thái thực tế và kiểm tra postconditions: encryption, private access, owner tags, backup, policy bindings hoặc resource lifecycle. Audit ghi riêng provider accepted và verified.

## 9. Kiểm toán thao tác đặc quyền theo risk tier

Không phải mọi action đều có mức rủi ro như nhau. Một thao tác read metadata khác với xóa database production hoặc sửa IAM trust policy.

| Risk tier | Ví dụ | Kiểm soát audit |
|---|---|---|
| Low | Catalog metadata read | Actor, resource, decision, request ID |
| Moderate | Tạo sandbox resource | Decision, operation, provider action, result |
| High | Production deploy, secret binding | Approval, grant, credential session, target, verification |
| Critical | IAM policy change, secret value export, destructive delete, break-glass | Step-up/dual control, detailed before/after, immutable evidence, alert tức thời |

### Phân loại dựa trên side effect

Risk tier cần xét:
- Environment và data classification.
- Resource criticality và blast radius.
- Có thay đổi identity/permission không.
- Có đọc secret hoặc dữ liệu nhạy cảm không.
- Có destructive/irreversible side effect không.
- Có shared dependency hoặc cross-tenant impact không.
- Có thể rollback/recover không.

### Audit depth tăng theo risk

Với critical action, ghi before/after state hoặc digest/reference của snapshot, approval chain, session ID, provider request ID, exact resource scope và verification. Không cần ghi toàn bộ payload nếu payload chứa secret; lưu redacted evidence có thể kiểm chứng.

## 10. JIT access và privileged access management

Just-in-Time (JIT) access cấp quyền đặc quyền trong một khoảng thời gian ngắn khi có nhu cầu cụ thể. PAM (Privileged Access Management) quản lý request, approval, credential/session, monitoring và thu hồi quyền đặc quyền.

### JIT lifecycle

1. Principal yêu cầu action/resource và thời lượng.
2. Policy xác minh eligibility, owner, risk tier và business justification.
3. Reviewer/approver phê duyệt theo separation of duties.
4. PAM/broker cấp grant hoặc credential ngắn hạn.
5. Session được gắn với requester, target và ticket/incident.
6. Hoạt động được audit/monitor trong thời gian sử dụng.
7. Grant/session hết hạn hoặc bị revoke.
8. Reconcile effective permissions và đóng request.

### JIT không phải quyền thường trực có expiry giả

Không cấp role admin rộng trong một giờ nếu người dùng chỉ cần restart một service. Hãy giới hạn action, resource, environment và thời gian. Nếu provider chỉ cấp role rộng, dùng proxy/PAM session với command allowlist, target isolation hoặc approval bổ sung và ghi residual risk.

### Session recording

Với thao tác tương tác nhạy cảm, có thể ghi command/event metadata hoặc session transcript theo policy. Phải thông báo, hạn chế người xem, redaction secret và tuân thủ privacy. Session recording không thay provider audit; nó giải thích hoạt động trong session, provider audit xác nhận backend side effects.

## 11. Break-glass và emergency override

Break-glass là quyền khẩn cấp dùng khi quy trình bình thường không thể đáp ứng incident. Nó cần audit nghiêm ngặt vì có thể vượt một số kiểm soát thông thường.

### Bằng chứng bắt buộc

- Incident/ticket reference và mức độ nghiêm trọng.
- Human actor và emergency workload identity nếu có.
- Reason và policy/guardrail được override.
- Exact resource, action, tenant và environment.
- Approval/dual control theo policy; trường hợp khẩn cấp không chờ được phải có hậu kiểm.
- Thời điểm bắt đầu/kết thúc và credential/session reference.
- Provider actions, before/after state và verification.
- Revoke/expiry evidence và post-incident review.

### Override không được xóa dấu vết

Không cho emergency admin sửa hoặc xóa audit event gốc. Ghi override như event mới, liên kết event bị override và nêu lý do. Nếu audit pipeline đang lỗi, phải có emergency evidence path append-only và reconcile sau khi hệ thống phục hồi.

### Cảnh báo tức thời

Break-glass, policy override, IAM trust change, audit configuration change và export secret cần alert tới security/on-call channel theo risk policy. Alert chứa event reference và context tối thiểu, không chứa secret hoặc raw token.


## 12. Impersonation, delegation và service-on-behalf-of

Platform có thể thực thi thay người dùng hoặc một service khác. Audit phải giữ được cả chuỗi authority thay vì ghi một principal duy nhất.

### Các mẫu cần phân biệt

| Mẫu | Actor | Subject/effective principal | Audit cần làm rõ |
|---|---|---|---|
| Direct user action | Developer | Developer | User gọi trực tiếp resource |
| Delegated action | Grantor/developer | Worker được ủy quyền | Grant và scope delegation |
| On-behalf-of | User initiator | Platform service/workload | User context và service executor |
| Impersonation | Administrator | User bị impersonate | Actor admin, target subject, approval |
| Workload-to-workload | Calling service | Receiving service | Hai workload IDs và service authorization |
| Break-glass | Emergency operator | Emergency role/session | Incident, override, expiry |

### Không thay actor trong audit

Nếu một API gateway forward user context, giữ original actor và ghi service hop riêng. Không để downstream service tin một header X-User do client tự gửi. User context phải được ký, xác thực hoặc lấy từ trusted token introspection; service identity vẫn được ghi là executor.

### Delegation chain có thể nhiều bước

Mỗi delegation link cần grant reference, grantor, beneficiary, audience, scope, expiry và parent link. Nếu chain bị cắt hoặc không thể xác minh, decision phải fail closed cho thao tác đặc quyền. Lưu chain reference và digest; không chỉ lưu tên role cuối cùng.

## 13. Before/after evidence cho thay đổi có đặc quyền

Một event role.updated không cho biết quyền đã được thêm, xóa hay thay đổi điều kiện. Audit cần biểu diễn trạng thái trước và sau theo cách có thể so sánh.

### Những trường hợp nên lưu diff

- IAM policy, role trust và permission boundary.
- Kubernetes RoleBinding/ClusterRoleBinding.
- Database grants, users và schema privileges.
- Secret ACL, access binding và rotation policy.
- Network security rules, route và private endpoint policy.
- Catalog owner, capability mapping và lifecycle state.
- CI/CD environment approval và deployment permissions.

### Diff record

~~~json
{
  "changeId": "chg-271",
  "targetRef": "iam://billing-staging/role/db-provisioner",
  "changeType": "POLICY_UPDATE",
  "before": {
    "policyVersion": "v4",
    "actionsDigest": "sha256:before"
  },
  "after": {
    "policyVersion": "v5",
    "actionsDigest": "sha256:after"
  },
  "initiatingDecisionRef": "dec-271",
  "providerRequestRef": "provider-req-882",
  "verifiedAt": "2026-12-01T17:12:00Z"
}
~~~

Với policy lớn hoặc dữ liệu nhạy cảm, lưu digest và immutable snapshot reference thay vì nhúng toàn bộ policy vào mọi event. Snapshot cần được lưu ở nơi có retention, access control và integrity phù hợp.

### Không dùng diff thay cho decision evidence

Before/after cho biết hệ thống thay đổi gì. Nó không giải thích ai có quyền yêu cầu thay đổi hoặc policy nào cho phép. Cần giữ liên kết tới decision, approval và operation.

## 14. Audit event schema và versioning

Event schema cần đủ ổn định để nhiều connector, adapter và SIEM có thể xử lý. Không nên để mỗi adapter tự nghĩ tên trường và semantics.

### Envelope chuẩn

~~~json
{
  "eventId": "evt-unique-271",
  "eventType": "PrivilegedActionCompleted",
  "schemaVersion": "1.0",
  "producer": "adapter://db-provisioner",
  "producerInstance": "worker-pool/platform-3",
  "sequence": 1842,
  "occurredAt": "2026-12-01T17:12:00Z",
  "ingestedAt": "2026-12-01T17:12:02Z",
  "tenantRef": "tenant://billing",
  "correlation": {
    "traceId": "trace-271",
    "requestId": "req-271",
    "operationId": "op-271",
    "parentEventId": "evt-authz-271"
  },
  "payload": {
    "decisionRef": "dec-271",
    "targetRef": "database://billing/invoice-api/staging/orders",
    "providerRequestRef": "provider-req-882",
    "result": "SUCCEEDED"
  }
}
~~~

### Schema governance

- Event type có định nghĩa và owner.
- Schema có version; thay đổi breaking phải tạo version mới.
- Field có type, semantics, cardinality và sensitivity classification.
- Consumer bỏ qua field mới không bắt buộc, nhưng không được diễn giải sai field cũ.
- Unknown event type phải được quarantine hoặc xử lý an toàn.
- Event producer ghi version và identity của chính nó.
- Schema registry hoặc contract tests kiểm tra compatibility.

### Không dùng free-text làm nguồn dữ liệu duy nhất

Reason text hữu ích cho con người, nhưng hệ thống cần stable reason codes như OWNER_MISMATCH, MFA_REQUIRED, GRANT_EXPIRED, POLICY_UNAVAILABLE. Tránh parser dựa vào câu tiếng Anh/Vietnamese có thể đổi theo UI.

## 15. Correlation: nối decision tới provider audit

Một quyết định authorization có thể dẫn tới nhiều sub-operations và provider API calls. Một provider event có thể không chứa request ID của portal. Cần thiết kế correlation xuyên suốt.

### Correlation graph

~~~mermaid
flowchart TD
    U["Human request req-271"] --> D["Decision dec-271"]
    D --> AP["Approval appr-19"]
    AP --> G["Grant grant-271"]
    G --> O["Operation op-271"]
    O --> W["Worker execution exec-88"]
    W --> C["Credential session sts-991"]
    C --> P1["Provider request cloud-882"]
    C --> P2["Provider request network-883"]
    P1 --> V["Verification verify-271"]
    P2 --> V
    V --> E["Audit evidence bundle"]
~~~

### Correlation fields

- request ID: định danh API request.
- decision ID: định danh policy evaluation.
- approval ID: approval workflow.
- grant ID: quyền/delegation được cấp.
- operation ID: nghiệp vụ cần thực hiện.
- execution/attempt ID: lần worker chạy.
- credential/session reference: provider session.
- provider request/resource ID: backend call.
- trace ID: distributed tracing.
- parent event ID: liên kết event chain.

### Không dựa duy nhất vào trace ID

Trace sampling có thể bỏ event; trace retention có thể ngắn hơn audit retention. Audit event phải tự chứa identity, action, resource và decision references tối thiểu. Trace ID chỉ là đường hỗ trợ điều tra.

### Propagate context có kiểm soát

Queue message có thể chứa correlation IDs và immutable operation reference, không chứa bearer token. Adapter lấy dữ liệu tin cậy từ operation store và credential broker. Không cho caller tự chọn parent event hoặc provider request ID để làm giả chain.

## 16. Tính toàn vẹn audit: append-only, hash chain và ký event

Audit trail chỉ có giá trị nếu có thể phát hiện sửa, xóa hoặc chèn event. Một database có quyền update/delete rộng cho cùng administrator đang bị audit sẽ không tạo bằng chứng độc lập.

### Các lớp bảo vệ

1. Append-only writer API; producer chỉ được append event.
2. Tách quyền ghi audit khỏi quyền quản trị IDP và provider.
3. Storage immutability/WORM hoặc retention lock cho evidence quan trọng.
4. Hash chain hoặc Merkle structure để phát hiện sửa/xóa/chèn.
5. Ký batch/checkpoint bằng key được quản lý riêng.
6. Replicate tới security account hoặc hệ thống lưu trữ độc lập.
7. Monitor sequence gaps, duplicate IDs và ingest lag.
8. Kiểm tra integrity định kỳ và lưu verification result.

### Hash chain minh họa

~~~text
eventHash[n] = SHA256(canonicalEvent[n])
chainHash[n] = SHA256(chainHash[n-1] || eventHash[n])
checkpoint[n] = Sign(auditSigningKey, chainHash[n])
~~~

Canonicalization phải xác định encoding, field ordering và representation trước khi hash. Nếu JSON được serialize khác nhau, hash khác dù nội dung logic giống nhau.

### Giới hạn

Hash chain phát hiện thay đổi nếu attacker không thể đồng thời sửa checkpoint/signing key và bản sao độc lập. Nó không ngăn event bị bỏ qua trước khi append. Cần sequence, producer heartbeat, independent provider logs và reconciliation để phát hiện missing events.

### Tách key và duty

Audit signing key không nằm trong cùng workload role có thể sửa policy hoặc xóa logs. Dùng KMS/HSM hoặc signing service với permission riêng, dual control cho rotation và audit cho mọi key administration.

## 17. Delivery guarantee, duplicate và missing event

Event pipeline có thể retry, reorder hoặc mất dữ liệu khi broker/provider lỗi. Audit design phải xác định delivery semantics và cách phát hiện gap.

### At-least-once và deduplication

At-least-once delivery thường phù hợp hơn cố đạt exactly-once xuyên nhiều hệ thống. Dùng event ID ổn định, idempotent sink và deduplication window. Không xóa duplicate evidence nếu duplicate itself có ý nghĩa; có thể ghi delivery metadata riêng.

### Outbox pattern

Khi transaction tạo operation hoặc grant, ghi audit/outbox event trong cùng transaction nếu datastore hỗ trợ. Publisher đọc outbox và gửi tới event bus; mark delivered sau ack. Điều này giảm tình trạng operation đã tạo nhưng audit event không được phát.

### Detect missing events

- Sequence theo producer hoặc partition.
- Expected event lifecycle: request → decision → grant → execution → result.
- Producer heartbeat và last-seen timestamp.
- Dead-letter queue và retry age.
- Reconcile operation store với audit store.
- So sánh provider CloudTrail/activity logs với internal action events.

Không tự suy ra missing event là không có action. Nếu provider log có action nhưng internal audit không có event tương ứng, tạo audit gap incident.

## 18. Audit storage, retention và legal hold

Audit cần đủ lâu để điều tra, kiểm toán, đáp ứng hợp đồng và quy định áp dụng. Retention không thể đặt một con số chung cho mọi loại event.

### Phân loại retention

| Loại evidence | Chính sách gợi ý |
|---|---|
| Authentication/session metadata | Theo risk và security retention policy |
| Authorization decisions | Đủ lâu để tái dựng quyền và audit access |
| Privileged action/provider evidence | Retention cao hơn cho critical actions |
| Break-glass/override | Retention dài và immutable theo policy |
| Debug/trace logs | Ngắn hơn audit; tránh nhúng dữ liệu nhạy cảm |
| Raw payload/secret material | Không lưu hoặc redact trước khi persist |
| Legal hold/incident evidence | Giữ theo yêu cầu hold được phê duyệt |

### Lifecycle của audit data

- Retention policy có owner, scope và version.
- Legal hold ngăn purge đúng đối tượng.
- Expiry/purge có audit riêng và evidence.
- Export phục vụ audit không được làm mất nguồn gốc và integrity metadata.
- Backup/replica cũng phải tuân retention và deletion policy.
- Quyền đọc audit tách khỏi quyền sửa policy hoặc quản trị platform.

### Data minimization

Không ghi password, private key, raw access token, full secret value hoặc dữ liệu HR nhạy cảm. Ghi stable principal ID, resource reference, reason code, token jti/session ID và digest nếu đủ. Với IP/device attributes, xác định mục đích, retention và quyền truy cập.

## 19. Quyền truy cập audit và separation of duties

Audit log chứa dữ liệu về con người, quyền, tài nguyên và hành động vận hành. Người đọc audit có thể có khả năng theo dõi hoạt động nhạy cảm; người quản trị audit có thể làm suy giảm bằng chứng.

### Vai trò gợi ý

| Vai trò | Quyền |
|---|---|
| Audit producer | Append event theo schema; không đọc/xóa event khác |
| Platform operator | Xem trạng thái vận hành cần thiết; không sửa audit history |
| Security analyst | Search/query evidence theo incident scope |
| Auditor | Read-only access tới evidence được cấp |
| Audit storage admin | Quản trị storage/retention; thao tác đều được audit độc lập |
| Key custodian | Quản lý signing key theo dual control |
| Privacy/data steward | Review retention, redaction và access policy |

### Kiểm soát truy cập audit

- RBAC/ABAC theo tenant, incident và data classification.
- Search/query được audit như một privileged action.
- Export cần purpose, scope, requester và expiry.
- Hạn chế bulk export và alert truy vấn bất thường.
- Không cho platform admin đơn phương xóa hoặc sửa audit evidence.
- Break-glass audit access phải có incident reference và hậu kiểm.

### Auditor independence

Người phê duyệt một thay đổi không nên là người duy nhất có quyền xóa bằng chứng của thay đổi đó. Với critical actions, tách requester, approver, executor, policy admin và audit storage admin theo khả năng tổ chức.

## 20. Redaction và bảo vệ dữ liệu nhạy cảm trong audit

Audit cần đủ ngữ cảnh để điều tra nhưng không được trở thành kho bí mật thứ hai.

### Phân loại field

| Field | Cách xử lý |
|---|---|
| Stable principal/resource IDs | Lưu theo access policy |
| Action, decision, reason code | Lưu rõ |
| Policy version/digest | Lưu rõ |
| Email/display name | Hạn chế hoặc pseudonymize khi không cần |
| IP/device metadata | Chỉ lưu theo purpose và retention |
| JWT/access token | Không lưu raw; dùng jti/hash/reference |
| Password/private key/secret value | Không ghi |
| Policy payload chứa secret | Redact trước persist, giữ digest/reference |
| SQL/query/body data | Chỉ lưu khi thật cần; ưu tiên summary/redaction |

### Redaction phải xảy ra trước sink

Nếu raw secret đã được gửi tới log aggregator rồi mới redact ở dashboard, secret vẫn tồn tại trong storage/index/replica. Redact tại producer/collector trước khi persist; test cả exception stack, tracing baggage và debug logs.

### Hữu ích mà không lộ bí mật

Có thể ghi:
- Secret reference/version, không ghi secret value.
- Token issuer, subject, audience, jti và expiry, không ghi bearer token.
- Policy digest và redacted diff, không ghi raw sensitive config.
- Query fingerprint và resource reference, không ghi dữ liệu row.
- Principal ID, không nhất thiết ghi display name.

## 21. Audit cho policy change và governance change

Thay đổi policy có thể làm nhiều quyết định sau đó Allow hoặc Deny khác trước. Policy admin action cần audit sâu như privileged infrastructure action.

### Những thay đổi cần ghi

- Policy create/update/delete và version.
- Role/permission mapping.
- Service ownership authority và group-to-role mapping.
- Credential broker execution profile/trust policy.
- Audit routing, retention, signing keys và storage policy.
- Exception/risk acceptance.
- Approval thresholds và separation-of-duties configuration.

### Change record

~~~yaml
apiVersion: platform.example.org/v1
kind: PolicyChange
metadata:
  changeId: policy-change-271
spec:
  policyRef: authz://production-deploy
  previousVersion: v8
  newVersion: v9
  changeDigest: sha256:example
  requestedBy: user://org/platform-engineer-3
  approvedBy:
    - user://org/security-reviewer-2
  reasonRef: ticket://SEC-271
  effectiveAt: "2026-12-01T18:00:00Z"
status:
  phase: Deployed
~~~

Đây là ví dụ contract. Policy change cần review/diff, test, approval và staged rollout. Audit phải nối deployment tới các decision event đã chạy bằng version mới.

### Tác động ngược

Khi phát hiện policy sai, cần xác định các decision/grant/operation đã phụ thuộc version đó. Có thể revoke grant, re-evaluate pending operation hoặc tạo remediation. Không sửa lịch sử decision cũ để giả như policy mới đã được dùng từ đầu.

## 22. Audit cho credential, workload identity và provider session

Một thao tác đặc quyền có thể được thực hiện bằng workload identity và credential tạm thời. Audit phải nối identity proof với provider session mà không lưu secret.

### Evidence cần có

- Workload subject, issuer/trust domain và attestation summary.
- Audience, token jti hoặc assertion reference.
- Broker decision và execution profile.
- Credential/session reference, issuedAt, expiresAt.
- Operation/grant/tenant/resource scope.
- Provider role/principal và request IDs.
- Renewal/revocation events.
- Provider-side action và verification result.

### Correlation ví dụ

~~~text
workloadSubject = spiffe://platform/ns/platform/sa/db-provisioner
  -> federationDecision = fed-271
  -> operation = op-271
  -> brokerDecision = cred-dec-271
  -> profile = db-staging-provisioner
  -> providerSession = sts-session-991
  -> providerRequest = cloud-req-882
  -> verifiedResource = database://billing/invoice-api/staging/orders
~~~

Không ghi raw OIDC assertion, SVID private key, STS secret key hoặc Authorization header. Nếu provider log không có custom session tags, dùng session name/correlation field theo provider support và giữ mapping nội bộ có integrity.

## 23. Threat model: audit trail có thể bị vô hiệu hóa như thế nào?

Audit pipeline là mục tiêu hấp dẫn vì nó chứa bằng chứng về quyền và thao tác đặc quyền. Attacker có thể tìm cách không tạo event, làm sai actor, sửa dữ liệu, xóa checkpoint hoặc làm ngập hệ thống để sự kiện quan trọng bị chìm.

| Rủi ro | Kịch bản | Kiểm soát |
|---|---|---|
| **Event omission** | Adapter thực hiện provider call nhưng không phát audit event | Outbox, provider log reconciliation, completion gate |
| **Event forgery** | Caller tự gửi event giả với actor/decision tùy ý | Producer identity, signed context, schema validation |
| **Actor spoofing** | Client gửi header user giả | Trusted token claims, gateway context signing |
| **Tampering** | Admin sửa hoặc xóa event cũ | WORM, hash chain, independent replica |
| **Checkpoint compromise** | Attacker lấy audit signing key | KMS/HSM, key separation, dual control |
| **Sequence gap** | Producer bỏ qua event hoặc reset sequence | Monotonic sequence, heartbeat, gap alert |
| **Replay/duplicate flood** | Event cũ được gửi lại để gây nhiễu | Event ID, dedup, rate limit, preserve replay evidence |
| **Log injection** | Payload chèn newline/JSON field gây hiểu sai | Structured logging, canonicalization, escaping |
| **Secret leakage** | Token/secret xuất hiện trong log | Redaction before sink, canary tests |
| **Retention bypass** | Admin rút ngắn retention hoặc xóa backup | Change audit, immutable retention lock |
| **Audit access abuse** | Analyst export hàng loạt dữ liệu nhạy cảm | Purpose-bound access, query audit, alert |
| **Policy version ambiguity** | Event không ghi version nên không replay được | Immutable bundle version/digest |
| **Correlation forgery** | Requester tự gắn parent/provider ID giả | Server-generated IDs, trusted operation store |
| **Provider/internal mismatch** | Cloud có action nhưng IDP không có event | Independent provider source reconciliation |
| **Clock manipulation** | Timestamp bị lệch để che thứ tự | Trusted time, sequence, occurredAt và ingestedAt |
| **Pipeline exhaustion** | Flood event làm mất/đẩy trễ critical audit | Priority queues, quotas, durable buffer, backpressure |

### Những bất biến cần bảo vệ

- Mọi privileged provider action phải có decision/operation reference hoặc được ghi là audit gap.
- Producer không được tự khai actor/approval mà không có trusted evidence.
- Không một platform administrator đơn lẻ có thể sửa policy, xóa audit và thay checkpoint.
- Event duplicate không làm thay đổi lịch sử hoặc tạo side effect lặp.
- Audit pipeline unavailable không khiến privileged action tiếp tục không kiểm soát.
- Raw credential và secret không xuất hiện trong audit storage.
- Mọi export, retention change và signing-key operation đều được audit độc lập.

## 24. Phát hiện bất thường và tích hợp SIEM

Audit không chỉ để đọc sau incident. Các event quan trọng cần được chuyển thành detection rule và alert có owner.

### Detection use cases

| Tín hiệu | Điều tra |
|---|---|
| Nhiều Deny trên cùng target | Credential probing hoặc permission misconfiguration |
| Allow ngoài giờ/region bất thường | Account compromise hoặc workflow bất thường |
| JIT grant liên tục được gia hạn | Privilege persistence |
| Break-glass không có incident | Emergency path misuse |
| Policy change ngay trước privileged action | Policy manipulation |
| IAM trust/permission mở rộng wildcard | Privilege escalation |
| Secret value read ngoài runtime path | Secret exfiltration |
| Provider action không có decision ID | Bypass authorization/audit |
| Audit sequence gap hoặc ingest lag tăng | Pipeline tampering/outage |
| Một actor approve và execute critical change | Separation-of-duties violation |
| Một workload assume role của tenant khác | Trust/tenant isolation failure |
| Audit query/export hàng loạt | Insider threat hoặc data exfiltration |
| Credential issuance sau revoke | Broker/cache consistency issue |
| Nhiều failed verification | Provider drift hoặc unauthorized side effect |

### Alert cần actionable

Một alert hữu ích nên có:
- Severity và detection rule/version.
- Event/decision/operation references.
- Actor, subject, target và environment.
- Reason codes và evidence pointers.
- Owner/on-call team và response SLA.
- Runbook và containment action được phép.
- Deduplication key để tránh alert storm.

Không gửi toàn bộ raw audit payload tới chat/email. Dùng reference có access control, redaction và retention phù hợp.

### SIEM integration

Đẩy event qua schema ổn định, có tenant, severity, producer, event time và correlation references. Mapping sang common event model cần giữ raw source reference và không làm mất semantics riêng như delegation chain, policy version hoặc provider session.

## 25. Điều tra sự cố bằng evidence chain

Khi có nghi vấn một developer hoặc workload thực hiện thao tác trái phép, điều tra phải bắt đầu từ resource/provider event hoặc alert rồi lần ngược tới decision và authority.

### Quy trình điều tra

1. Xác định resource, provider event ID và thời điểm.
2. Tìm internal action event bằng provider request/session reference.
3. Lấy operation, execution attempt, worker identity và credential session.
4. Truy decision ID, policy version, input snapshot, outcome và obligations.
5. Xác minh requester, approver, grantor, beneficiary và delegation chain.
6. Đối chiếu service ownership, membership và grant state tại thời điểm đó.
7. Kiểm tra before/after snapshot, observed state và compensation.
8. Tìm các action liên quan cùng actor, subject, session, target hoặc trace.
9. Đánh giá audit gap, event delay, duplicate hoặc integrity failure.
10. Ghi timeline, findings, confidence, residual uncertainty và containment.

### Timeline phải phân biệt các mốc thời gian

- occurredAt: event xảy ra tại producer.
- evaluatedAt: policy engine đưa ra quyết định.
- issuedAt: credential/grant được phát.
- providerAcceptedAt: backend chấp nhận request.
- verifiedAt: observer xác nhận postcondition.
- ingestedAt: audit platform nhận event.

Không sắp xếp chỉ theo ingest time; event có thể đến trễ hoặc clock lệch. Dùng sequence, provider request ID và causal links để dựng timeline.

### Evidence bundle

Một evidence bundle có thể chứa:
- Event manifest, schema versions và source references.
- Decision/policy snapshot và approval records.
- Grant/credential/session metadata.
- Provider logs và resource before/after snapshots.
- Hash/checkpoint/signature verification results.
- Timeline, query parameters và analyst actions.
- Residual gaps, missing provider support và chain-of-custody notes.

Bundle phải được export theo scope, có manifest/digest và audit riêng. Không sửa bản gốc khi chuẩn bị bản redacted cho người nhận.

## 26. Kiểm thử audit và privileged action

Test cần chứng minh event đúng, đầy đủ, liên kết được và không lộ dữ liệu nhạy cảm. Test log formatter đơn thuần là chưa đủ.

### Ma trận decision và attribution

| Case | Thử nghiệm | Kết quả mong đợi |
|---|---|---|
| A01 | Allow với policy version cụ thể | Decision record chứa version/digest và reason |
| A02 | Deny do owner mismatch | Có reason code, không lộ policy nội bộ |
| A03 | Policy engine unavailable | Indeterminate/blocked, không fail open |
| A04 | Step-up required | Ghi requirement/result, không ghi OTP |
| A05 | Delegated action | Actor, grantor, beneficiary và executor riêng |
| A06 | Impersonation | Admin actor và target subject được giữ |
| A07 | Stale group claim | Decision ghi data version/context đã dùng |
| A08 | Policy version đổi sau decision | Replay lịch sử dùng bundle/input snapshot cũ |
| A09 | Approval hết hạn | Không cấp grant hoặc thực thi |
| A10 | Requester bị revoke trước apply | Revalidation theo policy, event revoke được nối |

### Ma trận privileged execution và integrity

| Case | Thử nghiệm | Kết quả mong đợi |
|---|---|---|
| P01 | Provider action thành công | Provider request/session liên kết operation |
| P02 | Provider success nhưng verify fail | Succeeded khác Verified, ghi drift |
| P03 | Duplicate provider callback | Idempotent, không lặp side effect |
| P04 | Provider action không có decision | Audit gap alert và completion block |
| P05 | Break-glass | Incident, approval, scope, expiry và alert |
| P06 | Policy change | Before/after, reviewer, digest và effective time |
| P07 | Audit event bị sửa | Hash/checkpoint verification fail |
| P08 | Sequence bị thiếu | Gap detection và alert |
| P09 | Audit sink unavailable | Durable buffer/outbox; privileged flow theo fail policy |
| P10 | Secret trong exception/log | Redaction test fail |
| P11 | Bulk audit export | Purpose/access audit và alert |
| P12 | Retention lock thay đổi | Dual control và independent audit |
| P13 | Provider log không có correlation tag | Mapping fallback vẫn nối được bằng trusted references |
| P14 | Clock lệch | Timeline giữ occurredAt/ingestedAt và sequence |
| P15 | Event schema breaking | Consumer contract test fail trước rollout |
| P16 | SIEM mapping | Không mất tenant, actor, decision, severity và source ref |

### Kiểm thử end-to-end

Dùng sandbox provider:
1. Gửi access request hợp lệ.
2. Chạy policy và tạo decision record.
3. Thực hiện approval/JIT grant.
4. Claim operation và phát credential.
5. Thực hiện provider action.
6. Verify resource state.
7. Thu hồi grant/session.
8. Export evidence bundle và xác minh integrity.

Kết quả phải chứng minh một reviewer độc lập có thể trả lời ai yêu cầu, ai duyệt, policy nào cho phép, ai thực thi, resource nào đổi và thay đổi đã được xác minh chưa.

## 27. Lộ trình triển khai audit cho IDP

### Giai đoạn A — Chuẩn hóa sự kiện và inventory

- Inventory authorization points, privileged adapters, providers và audit sources.
- Phân loại action theo risk tier và data sensitivity.
- Định nghĩa event taxonomy, schema, reason codes và correlation IDs.
- Xác định owner cho producer, collector, storage, SIEM và signing keys.
- Ghi nhận các provider chưa hỗ trợ event/verification API.

**Đầu ra:** Audit event catalog và coverage matrix.

### Giai đoạn B — Instrument decision và grant

- Thêm decision records cho Allow/Deny/Step-up/Error.
- Ghi policy version, input snapshot tối thiểu và obligations.
- Nối requester, approver, grantor, beneficiary và executor.
- Ghi grant issue/renew/revoke/expire và JIT session.
- Thêm outbox/durable delivery và schema contract tests.

**Đầu ra:** Có thể giải thích vì sao một quyền được cấp hoặc từ chối.

### Giai đoạn C — Instrument privileged execution

- Ghi operation, worker, credential/session và provider request IDs.
- Thu thập before/after diff hoặc immutable snapshot references.
- Verify postconditions và ghi Verified riêng với provider Accepted.
- Tích hợp provider audit, SIEM detection và audit gap alert.
- Thêm break-glass, policy change và audit administration events.

**Đầu ra:** Nối quyết định authorization tới side effect thực tế.

### Giai đoạn D — Bảo vệ và vận hành evidence

- Tách audit writer, storage admin và signing key duties.
- Bật append-only/WORM, checkpoint/signature và independent replica.
- Thiết lập retention, legal hold, redaction và query access policy.
- Diễn tập tampering, missing event, broker outage và incident investigation.
- Đo coverage, integrity verification, detection latency và export quality.

**Đầu ra:** Audit trail có thể kiểm chứng và sử dụng trong điều tra/kiểm toán.

## 28. Developer experience: audit có thể giải thích mà không gây ma sát

Audit chủ yếu phục vụ security, platform operator và auditor, nhưng developer cũng cần hiểu vì sao một self-service request bị từ chối hoặc cần approval.

### Portal nên hiển thị

- Request/operation ID và trạng thái hiện tại.
- Outcome và reason code có thể công khai.
- Action/resource/environment được yêu cầu.
- Approval đang chờ ai hoặc điều kiện nào còn thiếu.
- Policy version/reference ở mức được phép hiển thị.
- Link tới audit detail nếu người xem có quyền.
- Cách sửa request hoặc tạo access request hợp lệ.

### Không hiển thị quá nhiều chi tiết nhạy cảm

Không đưa raw policy internals, identity risk signals, secret references nhạy cảm, audit evidence của tenant khác hoặc dữ liệu nhân sự. Có thể cung cấp reason code tổng quát cho requester và evidence chi tiết cho security/auditor.

### Tách feedback khỏi override

Nút “request review” hoặc “appeal decision” tạo workflow mới và audit event. Nó không tự thay đổi decision hoặc mở quyền. Nếu policy cần sửa, thực hiện policy change workflow có reviewer, test và version mới.

## 29. Tình huống thực hành: kiểm toán thay đổi IAM production

Một platform operator yêu cầu thêm quyền cho adapter database để triển khai một capability mới. Request nhắm tới IAM role production. Policy engine trả Allow vì operator thuộc platform-admin group; reviewer approve; adapter policy deployment thực hiện thay đổi. Sau đó SIEM phát hiện role mới có wildcard resource.

### Evidence cần thu thập

- Requester, service owner, approver và policy admin.
- Decision record, input snapshot và policy version.
- Group membership/version đã được dùng để quyết định.
- JIT grant, session, workload identity và credential profile.
- Policy diff trước/sau, provider request ID và role trust policy.
- Provider audit event và observed effective permissions.
- SIEM alert, reviewer actions và remediation.

### Cách điều tra

1. Tìm provider IAM change event và xác định role/resource.
2. Nối provider request tới adapter execution, operation và credential session.
3. Truy decision ID, policy version và group membership snapshot.
4. Kiểm tra reviewer có độc lập với requester/policy author không.
5. Đọc policy diff và xác định wildcard action/resource.
6. Kiểm tra effective permissions và trust relationship thực tế.
7. Xác định workload nào đã assume role sau thời điểm thay đổi.
8. Revoke/replace role hoặc policy theo incident plan; giữ snapshot gốc.
9. Re-evaluate các operation/grant phụ thuộc role này.
10. Ghi remediation decision, approver, verification và post-incident review.

### Kết quả mong đợi

Đội platform có thể xác định ai yêu cầu, ai duyệt, policy nào cho phép, adapter nào thực thi, credential nào được dùng và quyền thực tế đã thay đổi ra sao. Wildcard được xử lý bằng policy change có kiểm soát; audit history gốc vẫn nguyên vẹn. Các operation bị ảnh hưởng được xác định và đánh giá lại.

## 30. Checklist nghiệm thu: quyết định và thao tác đặc quyền có thể kiểm toán

- [ ] Authentication, authorization decision, grant, approval, execution, provider action và verification là các event riêng.
- [ ] Decision record có event/decision ID, time, actor, subject, action, resource, context, policy version, outcome và reason.
- [ ] Actor, subject, beneficiary, grantor, approver, executor và provider principal được phân biệt.
- [ ] Delegation/impersonation/OBO giữ nguyên chain và không giả mạo actor.
- [ ] Policy bundle/version/digest và input snapshot đủ để giải thích quyết định lịch sử.
- [ ] Allow, Deny, Step-up, Pending, Indeterminate và policy error có semantics riêng.
- [ ] Privileged actions được phân loại theo risk tier và side effect.
- [ ] JIT/PAM grants có scope, target, requester, approver, TTL, session và revoke evidence.
- [ ] Break-glass có incident, reason, approval/dual control, exact scope, expiry và post-review.
- [ ] Provider Accepted và Verified được ghi riêng; có before/after evidence cho critical changes.
- [ ] Policy/role/trust/retention/audit configuration changes có diff, approval và version.
- [ ] Event schema có owner, version, sensitivity classification và compatibility tests.
- [ ] Correlation nối request, decision, approval, grant, operation, execution, credential session, provider request và verification.
- [ ] Trace ID không phải bằng chứng audit duy nhất.
- [ ] Audit writer append-only; producer identity được xác thực.
- [ ] WORM/retention lock, hash/checkpoint/signature và independent replica bảo vệ integrity.
- [ ] Sequence gap, duplicate, ingest lag, missing event và provider/internal mismatch được phát hiện.
- [ ] Outbox/durable buffer và retry bảo đảm privileged action không mất audit evidence.
- [ ] Audit signing key tách khỏi platform admin và có dual control.
- [ ] Retention, legal hold, purge và backup có owner/version/audit.
- [ ] Audit query/export được authorization và audit riêng.
- [ ] Redaction xảy ra trước khi ghi sink; không lưu token, password, private key hoặc secret value.
- [ ] SIEM rules phát hiện break-glass, policy change, wildcard permission, audit gap và anomalous access.
- [ ] Evidence bundle có manifest, source references, integrity proof và chain-of-custody.
- [ ] Incident runbook dựng timeline bằng event time, sequence và causal references.
- [ ] Tests bao gồm decision, delegation, privileged action, integrity, missing event, privacy và SIEM.
- [ ] End-to-end test nối requester tới provider side effect và observed verification.
- [ ] Developer portal hiển thị reason code và approval state phù hợp quyền xem.
- [ ] Metrics theo dõi audit coverage, integrity, correlation, detection latency và investigation time.
- [ ] Có owner và roadmap xử lý provider chưa hỗ trợ revoke/audit/verification.

### Kết luận

**Kiểm toán quyết định cấp quyền và thao tác đặc quyền** giúp Internal Developer Platform giải thích được cả căn cứ authorization lẫn thay đổi thực tế mà platform thực hiện. Một dòng log thành công không đủ; cần bằng chứng nối actor, subject, policy, approval, grant, workload identity, credential session, provider action và observed result.

Một nền tảng có thể kiểm toán cần **decision record có version, audit event schema chuẩn, correlation xuyên suốt, before/after evidence, append-only storage, integrity checkpoint, delivery-gap detection, redaction, retention, separation of duties, SIEM detection và kiểm thử end-to-end**. Khi các bằng chứng được ghi ngay trong workflow, platform có thể hỗ trợ self-service nhanh mà vẫn điều tra được sự cố, phát hiện quyền vượt phạm vi và chứng minh thao tác đặc quyền đã được cho phép, thực thi và xác minh đúng cách.


