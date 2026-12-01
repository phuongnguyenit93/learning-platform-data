# Privileged access review

## 1. Tình huống mở đầu: tài khoản không mang tên “admin” vẫn có quyền đặc biệt

Một nền tảng học trực tuyến vận hành nhiều dịch vụ: Spring Boot, PostgreSQL, object storage, hệ thống log, CI/CD và một cụm Kubernetes. Bảng `learner_profiles` chứa email, thông tin liên hệ; `assessment_results` chứa điểm học viên; `verification_documents` lưu chứng từ; `support_tickets` có nội dung tự do có thể nhạy cảm.

Đội bảo mật tiến hành rà soát và thấy:

- Nhân viên hỗ trợ được thêm vào nhóm `support-operators`; nhóm này lại là thành viên của `platform-maintainers`, vốn có thể tải snapshot dữ liệu production.
- Một developer đã chuyển đội nhưng tài khoản cloud vẫn có quyền giả định role cho phép tạo database export.
- Tài khoản `reporting-job` chỉ cần báo cáo tổng hợp nhưng secret của job có quyền đọc toàn bộ hồ sơ và ghi dữ liệu ra bucket bên ngoài.
- Role `readonly-auditor` nhìn như chỉ đọc, nhưng có thể truy cập bản backup chứa dữ liệu đã bị xóa ở nguồn.
- Tài khoản `break-glass-admin` hợp lệ cho sự cố nhưng đang đăng nhập lâu dài, không có lần review gần đây.
- Một token CI được lưu trong hệ thống automation vẫn có quyền thay đổi IAM policy dù pipeline không còn sử dụng.

Việc tìm kiếm tất cả username chứa chuỗi `admin` sẽ **bỏ sót nhiều đường đặc quyền**. Việc chỉ đếm số người thuộc một nhóm cũng không chứng minh ai có thể **đọc, xuất, sao chép, sửa, xóa hoặc cấp quyền** trên dữ liệu nhạy cảm.

**Privileged access review** là hoạt động xác định, đánh giá, xác nhận và xử lý các quyền có khả năng tác động lớn đến hệ thống, tài sản dữ liệu hoặc cơ chế bảo vệ, dựa trên **quyền hiệu lực thực tế, mục đích công việc, phạm vi, thời hạn và trách nhiệm**. Kết quả không chỉ là phê duyệt hay thu hồi một role; còn cần kiểm tra các đường cấp quyền gián tiếp, thông tin xác thực, phiên đang hoạt động, bản sao và bằng chứng hiệu lực sau thay đổi.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, bài **Privileged access review** thuộc chương **Access control**. Nội dung tập trung vào việc kết nối đặc quyền với **kiểm kê, nhãn nhạy cảm, mục đích xử lý, chia sẻ tối thiểu, masking, retention/xóa và bảo vệ log, backup, dữ liệu thử** trong toàn bộ vòng đời dữ liệu.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **privileged access**, regular access, privileged identity, effective permission và khả năng **escalate hoặc delegate** quyền.
2. Kiểm kê quyền trực tiếp/gián tiếp qua identity, groups, service accounts, roles, trust policies, resource policies và token.
3. Gắn quyền với **data classification, purpose, actor, action, row/field scope, destination và thời hạn**.
4. Thiết kế review có **owner, reviewer độc lập phù hợp, evidence, quyết định, expiry, remediation và verification**.
5. Áp dụng nguyên tắc **least privilege, separation of duties (SoD), just-in-time (JIT), just-enough administration (JEA), PAM/PIM và break-glass** đúng ngữ cảnh.
6. Rà soát đặc quyền của **human và non-human identities** trên cloud IAM, database, Kubernetes, CI/CD, SaaS và hệ thống ứng dụng.
7. Xử lý thay đổi công việc, tài khoản không chủ, quyền dormant, quyền khẩn cấp và sự cố cấp quyền rộng.
8. Viết ví dụ SQL/Java/YAML, bộ kiểm thử truy cập tích cực và tiêu cực, cùng checklist kiểm chứng.

## 2. Privileged access khác access thông thường ở điểm nào?

### 2.1. Đặc quyền được xác định theo **khả năng và tác động**

Một quyền được xem là đặc quyền khi cho phép thao tác có ảnh hưởng đáng kể tới **confidentiality, integrity, availability hoặc cơ chế điều khiển**, ví dụ:

- Đọc/tải hàng loạt dữ liệu cá nhân hoặc hồ sơ nhạy cảm.
- Tạo backup/snapshot/export hay gán đường chia sẻ public.
- Sửa/xóa điểm số, lịch sử audit, dữ liệu retention hoặc chứng cứ.
- Thay IAM/ACL, role assignments, trust relationships hoặc kiểm soát bảo mật.
- Đọc secret, private keys, access tokens hay credentials.
- Triển khai code vào production, thay pipeline, image hoặc policy.
- Tắt logging, kiểm soát chống lạm dụng hoặc cấu hình phòng vệ.
- Impersonate user/service, giả định role hoặc tạo thông tin xác thực mới.
- Khôi phục dữ liệu từ backup, kể cả dữ liệu đã xóa theo chính sách.

Người không có role tên “administrator” vẫn có thể sở hữu quyền đặc biệt. Ngược lại, một role mang tên `admin` trong sandbox giả lập không đương nhiên nguy hiểm ngang quyền điều khiển production.

### 2.2. Quyền đọc cũng có thể là quyền đặc biệt

Một role `READ_ONLY` trên cơ sở dữ liệu chứa bảng `learners`, `grades` và `verification_documents` có thể gây tác động lớn nếu cho phép tải toàn bộ dữ liệu. “Không được UPDATE” chỉ giảm nguy cơ sửa, **không giải quyết nguy cơ lộ dữ liệu**.

Phải đánh giá thêm:

| Quyền | Rủi ro điển hình | Câu hỏi review |
| --- | --- | --- |
| `SELECT` dữ liệu cá nhân | Tập trung/thu thập ngoài mục đích | Cần bảng, cột, hàng nào? |
| `EXPORT` hoặc backup read | Tạo bản sao ngoài hệ thống chính | File, nơi nhận, TTL, log và quyền? |
| `UPDATE` điểm | Thay đổi tính đúng kết quả | Ai được sửa và ai phê duyệt? |
| `DELETE` hồ sơ | Mất dữ liệu/chứng cứ hoặc phá nghĩa vụ lưu | Có policy, hold và audit không? |
| `GRANT` role | Mở quyền cho người khác, kể cả chính mình | Có separation of duties không? |
| `IMPERSONATE` | Truy cập dưới danh tính khác | Phạm vi, ticket và ghi nhận chủ thể? |
| `READ_SECRET` | Có thể dẫn đến truy cập hệ thống khác | Secret thuộc service nào, scope/rotation ra sao? |
| `MANAGE_LOGGING` | Che dấu hành vi hoặc thay evidence | Có reviewer độc lập và hệ thống audit tách biệt? |

### 2.3. Vai trò khác quyền hiệu lực

| Khái niệm | Ý nghĩa |
| --- | --- |
| **Identity/principal** | Con người, workload, service hoặc hệ thống có thể được cấp quyền |
| **Role/group** | Tập danh tính hoặc tập quyền, tùy nền tảng |
| **Entitlement** | Quyền cụ thể với resource/action |
| **Direct grant** | Quyền gán trực tiếp |
| **Inherited grant** | Quyền có do nhóm, parent scope hoặc hệ thống kế thừa |
| **Assumable/delegated privilege** | Quyền có thể được kích hoạt thông qua trust/delegation |
| **Effective permission** | Quyền thực tế sau khi xét nhiều policy, deny, điều kiện, context |
| **Active session/token** | Thông tin xác thực hoặc phiên đang cho phép thực hiện hành động |
| **Privileged capability** | Khả năng nhạy cảm, kể cả quyền leo thang hoặc sửa policy |

Một review chỉ nhìn role assignments mà không xét **effective path** có thể bỏ sót role được giả định qua chain, resource policy cho bên ngoài, group lồng nhau hoặc quyền cấp token.

### 2.4. Rà soát “ai có thể làm gì ở đâu” thay vì “ai là admin”

Ví dụ câu hỏi:

> “Principal nào, kể cả service và CI runner, có thể đọc toàn bộ điểm trong production hoặc tạo bản export từ nguồn đó, bằng đường quyền trực tiếp hay gián tiếp, trong thời gian nào và với mục đích nào?”

Câu hỏi này có thể dẫn đến các quyền trên DB, object storage, backup, roles, network access, secret manager và export pipeline — rộng hơn tên một role.

## 3. Kết nối privileged access review với data minimization

### 3.1. Least privilege không chỉ là bớt menu trên UI

Một reviewer cần xác minh quyền theo:

- **Subject:** user, service principal, workload, vendor hay third party.
- **Purpose:** vận hành, hỗ trợ, chấm điểm, điều tra sự cố, thống kê, bảo trì.
- **Action:** read, mutate, export, share, delete, grant, restore, impersonate.
- **Resource:** dataset, table, bucket, cluster, project, environment, backup, dashboard.
- **Rows/fields:** tenant, course, learner ownership, nhãn cột.
- **Destination:** nơi dữ liệu có thể đi, ví dụ export bucket, dashboard, partner.
- **Context:** thời điểm, ticket, approval, device, network, session.
- **Duration:** permanent, time-bound, session-bound hay JIT.

Không đủ nếu đặt tất cả vào một biến `isAdmin` rồi bỏ qua purpose, scope và dữ liệu dẫn xuất.

### 3.2. Quyền đọc rộng có thể phá data minimization

Một job thống kê chỉ cần `course_id`, `completed`, `learner_ref` để đếm người hoàn thành. Nếu service credential có thể đọc `email`, `phone`, `identity_document_ref` và `support_notes` thì:

1. Truy vấn hiện tại có thể chọn ít cột nhưng **khả năng truy cập thừa vẫn tồn tại**.
2. Một bug, thay đổi query hoặc credential leak có thể mở quyền tới toàn bộ dữ liệu.
3. Sự cố debug có thể dùng `SELECT *` và sao chép bản ghi thô.
4. Data export hoặc backup có thể vượt khỏi phạm vi purpose.

Review phải phối hợp **source IAM/DB grants** với **purpose–field contract**, không chỉ kiểm tra DTO trả về API.

### 3.3. Phân loại dữ liệu ảnh hưởng mức độ ưu tiên review

| Nhãn tham khảo | Dữ liệu ví dụ | Trọng tâm review |
| --- | --- | --- |
| `PUBLIC` | Catalog khóa đã được duyệt | Integrity, quyền publish/modify và đổi trạng thái |
| `INTERNAL` | Vận hành, cấu hình nội bộ | Không mở quyền rộng ngoài nhu cầu |
| `CONFIDENTIAL` | Điểm, liên hệ, nội dung ticket | Read/export theo purpose, tenant, field, thời hạn |
| `RESTRICTED` | Secret, hồ sơ xác minh nhạy cảm, khóa ký | JIT, tách nhiệm vụ, xác thực mạnh, audit và giới hạn bản sao |
| `UNKNOWN/UNVERIFIED` | Dataset chưa kiểm kê | Không cấp quyền đặc biệt theo giả định an toàn |

Taxonomy là ví dụ; tổ chức phải dùng nhãn/policy thực tế. Dữ liệu đã masking có thể vẫn có giá trị liên kết; một người được xem bảng masked không tự được cấp quyền xem raw.

### 3.4. Privileged access và retention/xóa

Quyền `DELETE` hoặc `RESTORE_BACKUP` có thể ảnh hưởng tới nghĩa vụ giữ/xóa. Reviewer cần xác định:

- Ai có thể tạo ngoại lệ giữ dữ liệu hoặc bỏ retention job?
- Ai có thể xóa dữ liệu thuộc hold?
- Ai có thể khôi phục backup chứa bản đã xóa?
- Ai được thay `expires_at`, `retention_policy_ref`, `legal_hold`?
- Ai có thể truy cập log/audit hoặc vô hiệu hóa audit?

**Khả năng thay điều kiện retention chính là đặc quyền cần review**, không chỉ quyền đọc payload.

## 4. Phạm vi review: con người, máy và đường quyền gián tiếp

### 4.1. Human identities

- Nhân sự platform/SRE, DBA, security, support, data engineer.
- Người có quyền phát hành nội dung, thay kết quả học tập hoặc truy cập hồ sơ.
- Nhà thầu, đối tác, nhân viên tạm thời hoặc tài khoản external guest.
- Người đang nghỉ/chuyển vai trò, tài khoản dormant hoặc owner đã rời công ty.
- Tài khoản emergency/break-glass.

Không cho rằng một người chỉ có một danh tính: có thể có account cá nhân, cloud role, admin account, VPN identity và database principal khác nhau.

### 4.2. Non-human identities

- Service accounts, Kubernetes workloads và CI/CD bots.
- Application credentials, OAuth clients, API keys.
- Cloud workload identities có thể assume roles.
- Batch ETL, job Scheduler, backup agent, data sync.
- Monitoring/security scanners, RPA và integration users.
- Secrets manager readers, deploy keys, automation tokens.

Một bot không nghỉ việc như con người nhưng vẫn **có owner, purpose và lifecycle**. Khi ứng dụng dừng, không để credential còn quyền vô thời hạn.

### 4.3. Quyền qua đường indirect và shadow admin

Ví dụ:

```mermaid
flowchart LR
    D["Developer account"]
    G["Nested IAM group"]
    CI["CI pipeline editing"]
    ROLE["Production deploy role"]
    APP["Runtime service account"]
    DB[("Sensitive DB")]
    B[("Backup objects")]
    D --> G --> ROLE
    D --> CI --> ROLE
    ROLE --> APP
    APP --> DB
    ROLE --> B
```

Developer có thể không thuộc nhóm `DB_ADMIN` nhưng quyền sửa pipeline/role trust cho phép thay code hoặc nhận identity có quyền cao. Reviewer cần phát hiện **đường tạo hoặc leo thang quyền**, không chỉ danh sách grant trực tiếp.

### 4.4. Các nguồn phát sinh quyền

| Nguồn | Ví dụ | Review thực tế |
| --- | --- | --- |
| Identity provider | User, group, nested group, SSO | Membership, group owner, guest, deprovisioning |
| Cloud IAM | Role/policy/trust/resource policy | Assume path, deny, scope, cross-account access |
| Database | Grants, roles, owner, superuser | Bảng/schema, inheritance, RLS bypass, export |
| Kubernetes | Role/ClusterRole, binding, service accounts | Namespace vs cluster, secret read, impersonate |
| CI/CD | Tokens, runner, deploy identity, protected environments | Ai có thể sửa pipeline, inject secret, deploy |
| Secret manager | Read/rotate/write keys | Secret cấp khả năng gì ở downstream? |
| SaaS admin | Workspace owner, export, retention controls | Guest, bulk export, eDiscovery, audit |
| Object storage | Bucket/object policy, signed URL | Public access, list/read/write, versions/backups |
| Application | Custom roles, admin endpoints, feature flags | Actor/action/tenant/field kiểm tra server-side |
| PAM/PIM | Eligible/active assignment, approval | Activation, expiry, session và audit |

Không một nền tảng IAM duy nhất chứa toàn bộ bề mặt đặc quyền. **Inventory và đối soát nguồn** là phần của review, không phải giả định “đã lấy danh sách IdP là đủ”.

## 5. Hiểu effective access đúng cách

### 5.1. Quyền nhìn thấy trên UI không đủ

Một role có thể:

- Được cấp qua nhiều nhóm.
- Bị giới hạn bởi policy condition, deny hoặc scope.
- Chỉ kích hoạt khi có approval/JIT.
- Có khả năng delegate sang role khác.
- Có quyền trên resource qua policy riêng.
- Được dùng bởi token tồn tại dù quyền gốc vừa thay.
- Bị ảnh hưởng bởi resource ownership hoặc administrative bypass.

Do đó danh sách `roles = ["viewer"]` hoặc `roles = ["admin"]` chỉ là **dữ liệu đầu vào**, không phải toàn bộ effective permission.

### 5.2. Mô hình quyền truy cập có điều kiện

Đối với một request:

```text
principal P
  + identity / group / role / trust / active grants
  + action A
  + resource R (tenant, dataset, field, environment)
  + context C (purpose, ticket, time, session, device)
  + explicit denies and policy boundaries
  = effective authorization decision
```

Thứ tự precedence của allow/deny, permission boundaries, session policies hoặc resource policies **phụ thuộc nền tảng**. Không dùng phép union đơn giản mọi quyền như mô hình thực thi trên tất cả cloud/Kubernetes/DB.

### 5.3. Effective privilege có thể là khả năng chiếm quyền khác

Ví dụ actor không đọc được `verification_documents` trực tiếp nhưng có thể:

1. Sửa secret của một service có quyền đọc.
2. Chạy job dưới service account đó.
3. Tạo snapshot từ database và tải qua bucket.

Kết quả: actor có **đường đạt quyền đọc dữ liệu**, dù direct DB ACL không có tên actor. Đây là rủi ro privilege escalation/indirect access cần đưa vào review.

### 5.4. Rà soát theo đồ thị quyền

```mermaid
flowchart TD
    A["Principal human/service"]
    G["Group / team"]
    R["Role / resource policy"]
    T["Assume/delegate/impersonate"]
    P["Effective capability"]
    D[("Sensitive data / system")]
    A --> G --> R --> P --> D
    A --> T --> P
    A --> R
```

Một công cụ có thể tính reachability trong graph để hỗ trợ review nhưng phải xem các điều kiện thực thi (deny, MFA, session policy, time, environment). **Tìm được đường lý thuyết không đồng nghĩa đường đó khả dụng trong mọi ngữ cảnh**, và không tìm thấy đường không bảo đảm chắc chắn không có đường khác ngoài inventory.

### 5.5. Đừng cấp quyền rộng chỉ để xem logs của review

Đội compliance có thể cần xem **ai có quyền gì và đã review ra sao** mà không cần truy cập tất cả email, điểm, hồ sơ hoặc raw secrets. Một data product review với opaque refs, role, scope, decision và evidence đủ cho nhiều tác vụ audit.

## 6. Thiết kế một chiến dịch privileged access review

### 6.1. Khi nào cần review?

- **Định kỳ:** theo lịch phù hợp rủi ro và quy định của tổ chức.
- **Joiner/mover/leaver:** onboarding, chuyển bộ phận, kết thúc hợp đồng.
- **On-demand:** trước/sau nâng quyền, thêm service, thay production scope.
- **Triggered:** phát hiện role mới, dormant account, public exposure, secret leak, policy drift.
- **After incident:** rà soát hiệu lực quyền, credentials và nguyên nhân leo thang.
- **Before sensitive operations:** migration/backup/restore, chấm lại điểm, sửa retention.

Không mặc định chu kỳ “30/90 ngày” là quy định pháp lý chung; **tần suất theo tác động và nghĩa vụ**, trong khi thay đổi rủi ro cao có thể cần review ngay thay vì chờ chu kỳ.

### 6.2. Các giai đoạn end-to-end

```mermaid
flowchart TD
    A["Define scope, labels, critical actions"]
    B["Enumerate human and non-human principals"]
    C["Resolve effective grants, trust and escalation paths"]
    D["Match owner, purpose, task and required scope"]
    E{"Justified and still needed?"}
    F["APPROVE with bounded scope and next review"]
    G["REDUCE / REVOKE / JIT / INVESTIGATE"]
    H["Execute remediation in authoritative system"]
    I["Recompute effective access; test denied paths"]
    J["Record evidence and residual risks"]
    K["Monitor drift, next trigger and overdue"]
    A --> B --> C --> D --> E
    E -->|"Có"| F --> J
    E -->|"Không / chưa rõ"| G --> H --> I --> J
    J --> K
```

**Review complete không đồng nghĩa remediation complete.** Một reviewer đánh dấu `REVOKE` nhưng hệ thống vẫn có token/role active thì quyền chưa được thu hồi thực tế.

### 6.3. P0 — Chốt đối tượng và phạm vi

Cần xác định rõ:

- Môi trường: production, staging, backup, disaster recovery.
- Hệ thống: cloud, database, cluster, CI, secret store, SaaS.
- Tài sản/nhãn: bảng điểm, hồ sơ nhạy cảm, authentication data, audit logs.
- Actions: read/export/write/delete/restore/grant/impersonate/disable-control.
- Actor classes: human, workload, vendor, emergency.
- Decision deadline và owner của chiến dịch.

Một campaign “review tất cả admin” quá mơ hồ sẽ bỏ sót cả quyền nguy hiểm không mang tên admin và quyền đã được cấp cho identity chết.

### 6.4. P1 — Thu thập snapshot quyền và bằng chứng

Đầu vào nên có:

1. Principal IDs ổn định, trạng thái account và owner.
2. Direct grants, nested groups, active/eligible PIM assignments.
3. Resource policies, trust/assume/delegation paths.
4. Secret credentials và token **metadata** (owner, created/last used/expiry), không raw value.
5. Privileged sessions/activations trong kỳ cần đánh giá.
6. Resource labels, data categories, row/field/export scope.
7. Ticket/purpose, quyền thực sự cần và căn cứ.
8. Policy version, snapshot time, nguồn và giới hạn quan sát.

Snapshot là bằng chứng tại **một thời điểm**; IAM có thể thay đổi ngay sau đó, nên cần cơ chế delta/drift và revalidate khi hành động.

### 6.5. P2 — So sánh với quyền cần có

Ví dụ:

| Principal | Quyền hiện tại | Nhu cầu thật | Quyết định minh họa |
| --- | --- | --- | --- |
| Giảng viên khóa C-07 | Chỉnh mọi điểm toàn tenant | Chấm/sửa điểm khóa C-07 theo workflow | `REDUCE_SCOPE` |
| Báo cáo thống kê | Đọc mọi cột `learner_profiles` | Aggregate kết quả theo khóa/kỳ | `REVOKE_WIDE_READ`, dùng projection |
| SRE trực ca | Admin production vĩnh viễn | Break-fix khi có incident | `JIT_TIME_BOXED` |
| Security response bot | Đọc log an ninh có kiểm soát | Phát hiện cảnh báo và điều tra có quyền | `APPROVE_SCOPED` |
| CI deploy token | Sửa IAM và đọc secrets toàn account | Deploy một service ở môi trường xác định | `RESTRICT_DEPLOY_SCOPE` |
| Tài khoản nhân sự đã nghỉ | Role cloud còn tồn tại | Không còn purpose | `REVOKE_AND_VERIFY` |
| Backup operator | Tải mọi snapshot prod | Thực hiện backup/restore theo quy trình | `SEPARATE_DUTIES_AND_JIT` |

Quyết định phải gắn **resource/action cụ thể**, không chỉ ghi “approve user”.

### 6.6. P3 — Quyết định trên từng entitlement

Các trạng thái thường cần:

```text
APPROVE_SCOPED
REDUCE_SCOPE
REVOKE
REPLACE_WITH_JIT
TIME_BOUND_EXTENSION
INVESTIGATE_EFFECTIVE_ACCESS
REQUIRE_OWNER_REASSIGNMENT
BLOCKED_BY_POLICY_CONFLICT
```

Nếu reviewer không biết owner/purpose, **không tự approve bằng im lặng**. Có thể áp quy tắc hạn chế tạm, điều tra owner, escalate hoặc chặn quyền mới theo mức rủi ro.

### 6.7. P4 — Remediation và verification

Khi thu quyền:

- Sửa nguồn quyền có thẩm quyền (IdP/IAM/DB/application).
- Kiểm tra nested/inherited group và role trust.
- Vô hiệu hóa hoặc rotate credentials/tokens liên quan nếu cần.
- Kiểm tra active sessions và quyền cached theo semantics nền tảng.
- Kiểm tra khả năng assume role hoặc impersonation còn tồn tại không.
- Kiểm tra backup, export/bucket và bản sao mà quyền cũ đã tạo.
- Thử các hành động phải bị deny bằng identity/test fixture được phép.
- Ghi evidence gồm scope, thời gian, phương pháp và phần chưa xác minh.

**Không lấy thao tác “Remove membership succeeded” làm bằng chứng duy nhất** nếu có grants gián tiếp khác.

## 7. Chủ sở hữu và trách nhiệm review

### 7.1. Ma trận vai trò

| Vai trò | Trách nhiệm | Không được tự mặc định |
| --- | --- | --- |
| Business/data owner | Xác nhận purpose, scope dữ liệu và nhu cầu thực | Phê duyệt đặc quyền hạ tầng không hiểu tác động |
| System/IAM owner | Xác minh grant, resource scope, trust và kỹ thuật | Quyết định mục đích xử lý PII thay data owner |
| Identity governance | Campaign, trạng thái principal, JML, evidence | Dùng bảng IdP thay toàn bộ effective access |
| Security/PAM team | Risk, JIT/PIM, SoD, break-glass, monitoring | Tự đọc toàn raw PII để làm review |
| Privacy/compliance theo phạm vi | Kiểm tra nghĩa vụ, labels, chia sẻ và retention | Dùng vai trò để bypass authorization |
| Manager | Xác nhận công việc và membership còn cần | Approve role không hiểu quyền nó cấp |
| Privileged operator | Giải trình purpose, ticket, sử dụng quyền | Tự review quyền của mình |
| Automation owner | Chịu trách nhiệm service account/secret/CI job | Để token “không ai dùng” sống mãi |
| Reviewer/auditor | Kiểm tra evidence, decision, remediation | Coi click “Approved” là đủ để kết thúc |

### 7.2. Separation of duties cho quyền đặc biệt

Tách trách nhiệm khi phù hợp:

- Người **đề nghị** nâng quyền khác người **duyệt**.
- Người **sửa production score** khác người **phê duyệt thay đổi nhạy cảm**.
- Người **tạo retention hold** khác người **xóa evidence**.
- Người **thay IAM policy** không tự vô hiệu hóa toàn hệ thống audit.
- Người **phát hành public data** không tự gắn nhãn mọi dữ liệu nguồn thành PUBLIC.

SoD không nhất thiết đòi nhiều nhân viên với mọi thao tác nhỏ; tổ chức nhỏ có thể dùng kiểm soát bù trừ, nhưng phải ghi rõ trách nhiệm, dấu vết và review độc lập tương xứng rủi ro.

### 7.3. Reviewer không được tự chứng nhận đặc quyền của mình

Một DBA có thể hiểu quyền database hơn manager, nhưng không nên chỉ dựa trên tự xác nhận “tôi vẫn cần superuser”. Kết hợp **system owner** (tác động kỹ thuật), **business/data owner** (mục đích), và reviewer độc lập/risk policy khi đặc quyền cao.

### 7.4. Trạng thái thiếu owner

Khi một principal hoặc grant không có owner:

1. Xác minh identity/role còn được sử dụng hợp lệ không.
2. Tìm owner qua inventory/deploy/CMDB/trusted workflow.
3. Hạn chế quyền mới hoặc kích hoạt theo rủi ro.
4. Tạo case `REQUIRES_OWNER_REVIEW`, deadline/escalation.
5. Không mặc nhiên kéo dài quyền vĩnh viễn chỉ vì thiếu người ký.

## 8. IAM review không thay authorization của ứng dụng

### 8.1. Hạ tầng và nghiệp vụ có ranh giới khác nhau

Một user được cấp quyền đăng nhập ứng dụng nhưng chưa chắc được xem học viên của mọi lớp. Một service có quyền đọc bucket có thể vẫn bị cấm dùng dữ liệu ngoài purpose. Các lớp cần phối hợp:

```text
Authentication/identity
  -> privilege to call system/API
  -> action/role/purpose authorization
  -> tenant/record/field scope
  -> output/export/destination obligations
  -> audit, retention and revocation
```

Review đặc quyền cần kiểm tra **quyền điều khiển lớp enforce**, bởi ai sửa middleware/rules có thể mở quyền dù application RBAC hiện tại chặt.

### 8.2. RBAC, ABAC và ReBAC

| Mô hình | Đặc điểm | Lưu ý khi review |
| --- | --- | --- |
| **RBAC** | Quyền qua role | Role có quá rộng hoặc thừa nhiệm vụ không? |
| **ABAC** | Quyết định theo thuộc tính actor/resource/context | Ai có thể sửa thuộc tính như tenant, label, purpose? |
| **ReBAC** | Quan hệ actor–resource, ví dụ giảng viên được phân công khóa | Quan hệ có đúng, còn hiệu lực, bị giả mạo không? |
| **Policy-based access** | Quy tắc tập trung/điều kiện động | Version, default deny, policy owner, exceptions |

Một actor sở hữu role `TEACHER` chưa đủ để đọc toàn bộ bảng điểm. Cần kiểm tra `assignedCourseIds` từ nguồn tin cậy và bảo vệ resource scope trong service/query. **Review role membership không thay kiểm thử BOLA/BOPLA** trên API.

### 8.3. Nguy cơ elevated role với thông tin nhạy cảm

Một feature “view as learner” cho nhân viên hỗ trợ có thể hợp lệ khi xử lý ticket nhưng rủi ro khi:

- Không cần ticket/purpose.
- Có thể giả danh bất cứ người học nào.
- Thay đổi điểm hoặc tải hồ sơ mà không audit.
- Session impersonation không có timeout.
- Log ghi tên người bị impersonate nhưng không ghi người thật thực hiện.

Reviewer cần quyết định có cần impersonation hay chỉ cần **read-only diagnostic view đã masking**, và buộc người thao tác được ghi nhận chính xác.

## 9. PAM, PIM, JIT, JEA và break-glass

### 9.1. PAM và PIM

- **Privileged Access Management (PAM):** nhóm thực hành/công cụ quản lý truy cập đặc biệt như vaulting, checkout credentials, session brokerage, audit/monitoring.
- **Privileged Identity Management (PIM):** quản lý eligible/active privileged roles, kích hoạt có điều kiện, approval và expiry.
- **Just-in-time (JIT):** cấp/kích hoạt quyền khi có nhu cầu trong thời gian giới hạn.
- **Just-enough administration (JEA):** giới hạn khả năng thao tác chỉ đủ cho nhiệm vụ, thay vì admin toàn diện.

Các thuật ngữ có thể khác theo sản phẩm; **không coi mua một công cụ PAM là hoàn thành governance** nếu chưa kiểm soát các service token, API keys, cloud trusts hoặc dữ liệu thực.

### 9.2. Permanent admin và JIT

| Cách cấp | Ưu điểm | Rủi ro/điều kiện |
| --- | --- | --- |
| Permanent admin | Có sẵn khi xử lý vận hành | Cửa sổ lạm dụng dài, khó justify nếu ít dùng |
| Eligible role + JIT activation | Giảm thời gian active privilege | Phải quản lý người duyệt, activation và sessions |
| Task-specific service identity | Giảm phạm vi automation | Phải có owner, rotation, lifecycle và drift |
| Delegated operation | Không cho user direct access tới raw data | Service kiểm tra purpose/action và audit |
| Break-glass | Khả năng phục hồi trong sự cố khẩn cấp | Có bảo quản, kiểm tra, giám sát và review sau sử dụng |

JIT giảm thời gian quyền active nhưng không tự loại bỏ rủi ro của **eligible assignment** hoặc khả năng self-activate do policy sai. Reviewer cần xét cả hai.

### 9.3. Luồng JIT minh họa

```mermaid
sequenceDiagram
    participant U as Operator
    participant P as PAM/PIM
    participant A as Authorized approver
    participant R as Resource control plane
    participant L as Protected audit
    U->>P: Request scoped role + ticket + duration
    P->>P: Check eligibility, identity, policy/SoD
    P->>A: Approval when required
    A-->>P: Approve limited scope
    P->>R: Activate limited privilege
    R-->>U: Scoped, time-bound session
    U->>R: Perform task
    R-->>L: Operation metadata / security events
    P->>R: Expire or revoke privilege
    P->>L: Activation and closure evidence
```

Đây là luồng khái niệm. Nếu role có quyền truy cập raw dữ liệu, session recording cần bảo vệ khỏi vô tình lưu secret/PII trong video hoặc log của PAM; không lưu full credentials trong ticket approval.

### 9.4. Break-glass được quản lý như ngoại lệ đặc biệt

Cần kiểm tra:

- Danh tính khẩn cấp có được biết và inventory đầy đủ không?
- Credential có được bảo vệ và không dùng cho vận hành thường ngày không?
- Có xác thực/kiểm soát thích hợp, bảo đảm khả dụng theo kế hoạch khẩn cấp?
- Mọi activation có trigger cảnh báo và audit không?
- Sau sử dụng có post-incident review, rotation/reseal và khắc phục đường quyền không?
- Có test định kỳ về khả năng truy cập **trong tình huống hợp lệ** mà không lộ credential ra nơi rộng?
- Có owner và phương án khi người phụ trách không sẵn sàng?

Không làm yếu break-glass tới mức **không thể dùng khi cần khôi phục**; cũng không dùng lý do dự phòng để cấp rộng cho nhiều tài khoản thường trực.

### 9.5. Revoke JIT và active sessions

Khi quyền hết hạn, có thể cần xử lý:

- Role activation state.
- Cloud credentials đã phát hành trong phiên.
- Database sessions và connection pools.
- Kubeconfig/token, service account token.
- Cached authorization và signed URLs.
- Secret đã được đọc/copied trong phiên.

Semantics thu hồi khác nhau theo provider; **hết activation không chứng minh mọi credential và bản export vừa tạo đã vô hiệu**. Cần test và ghi giới hạn.

## 10. Non-human identities: service accounts, jobs và CI/CD tokens

### 10.1. Vì sao đây là vùng review quan trọng?

Một hệ thống có thể có ít nhân viên vận hành nhưng hàng trăm workload identities. Một service account:

- Chạy 24/7 với permissions ít được xem lại.
- Có token/secret ở nhiều môi trường.
- Được dùng trong background jobs không có user session.
- Có thể được một CI runner hoặc app khác giả định.
- Bị bỏ quên sau khi module đã dừng.
- Được thêm quyền rộng tạm để khắc phục lỗi rồi không thu hồi.

Review phải bao gồm **principal ownership, workload purpose, credential scope, grant provenance, rotation/expiry, nơi thực thi và khả năng bị lạm dụng**.

### 10.2. Mẫu câu hỏi cho service account

| Câu hỏi | Mục tiêu |
| --- | --- |
| Service account thuộc owner/team nào? | Tránh orphan principal |
| Workload hiện đang chạy và ở môi trường nào? | Loại account không còn purpose |
| Job thực sự cần action và resource gì? | Least privilege |
| Có thể đọc field nhạy cảm hoặc tạo export không? | Data minimization và egress control |
| Credential nằm ở đâu và có bản sao không? | Giảm khả năng rò secret |
| Có thể sửa IAM/role/policy hoặc cấp token mới không? | Ngăn self-escalation |
| Có cross-account/tenant trust không? | Đánh giá boundary và resource policy |
| Có dùng shared account cho nhiều app không? | Phân tách trách nhiệm/audit |
| Có long-lived key không? | Ưu tiên identity ngắn hạn khi nền tảng hỗ trợ |
| Token có còn trong CI cache/log/artifact không? | Kiểm tra copy và lifecycle |
| Quyền đã được dùng hợp lệ gần đây? | Tín hiệu hỗ trợ review, không đủ để approve |

**Không dùng “last used = null” như bằng chứng chắc chắn credential an toàn để xóa**: telemetry có thể thiếu, provider log không phủ mọi đường, hoặc job chỉ chạy theo tháng. Cần kiểm chứng owner và cấu hình triển khai.

### 10.3. Ví dụ tách quyền báo cáo thống kê

Tài khoản `analytics-reporting-job` chỉ cần:

- Đọc kết quả học tập trong tenant/kỳ được phép.
- Sử dụng một tập cột tối thiểu cho thống kê.
- Ghi báo cáo tổng hợp vào kho đích đã phê duyệt.
- Ghi audit metadata an toàn về job.

Không cần:

- `SELECT *` hồ sơ cá nhân, authentication secrets hoặc chứng từ.
- Tạo public bucket hoặc sửa IAM.
- Đọc backup production không thuộc nhiệm vụ.
- Xuất payload ra URL do caller tùy ý chỉ định.
- Giữ raw rows sau khi hoàn tất aggregate.

Nếu cần debug, triển khai luồng hỗ trợ riêng theo ticket/quyền, **không cấp vĩnh viễn full DB read cho service account**.

### 10.4. Workload identity thay vì static credential khi phù hợp

Các nền tảng có thể cung cấp managed/workload identity và credential ngắn hạn. Đây thường là cách giảm rủi ro key tĩnh, nhưng vẫn phải review:

- Trust condition nào cho phép workload giả định identity?
- Pod/service/runner nào có thể sử dụng principal?
- Resource policy có mở rộng sang tenant/account khác không?
- Người sửa deployment có thể đánh cắp hoặc lạm dụng quyền không?
- Có audit actor/workload tới hành động cuối cùng không?

**Credential ngắn hạn không sửa được permission scope sai**. Nếu một workload identity có quyền admin toàn cloud, token ngắn hạn vẫn rất nguy hiểm khi bị dùng sai.

### 10.5. Secret rotation và revoke sau review

Khi phát hiện shared/unused secret:

1. Xác minh ứng dụng và owner thực.
2. Tạo kế hoạch migration/rotation không gián đoạn dịch vụ hợp lệ.
3. Thu hẹp quyền và thay credential.
4. Kiểm tra các phiên và copies cũ trong vùng kiểm soát.
5. Xác minh token cũ không thực hiện được hành động bị cấm.
6. Ghi việc hoàn thành, kiểm tra log không chứa raw key.

Không tự rotate credential production tùy tiện khi chưa biết consumer nào dùng; cũng không giữ key lộ vô thời hạn chỉ vì có nguy cơ downtime. Chọn ứng phó theo mức độ sự cố.

## 11. Cloud IAM: inventory quyền trực tiếp, trust và resource policies

### 11.1. Quyền hiệu lực có nhiều lớp

Ở cloud, review cần xét khi phù hợp:

- Identity-based policies và role assignments.
- Resource-based policies và ACL.
- Trust/assume-role policies.
- Organization-level guardrails và explicit denies.
- Permissions boundaries và session policies.
- Federation/OIDC workload trust.
- Nested group membership và inherited folder/project scopes.
- Service-linked roles hoặc managed identities.
- Key/secret access.
- Export/snapshot/bucket/object-level permissions.

Cấu trúc và cách tính permission hiệu lực khác giữa AWS, Azure, GCP và các provider. Không dùng một rule kết hợp duy nhất để kết luận effective access trong mọi nền tảng.

### 11.2. Scope phải sát resource thật

Một role “storage reader” có thể đọc:

- Chỉ thư mục `public-course-catalog`.
- Toàn bucket dữ liệu báo cáo.
- Bản snapshot chứa hồ sơ đã xóa.
- Tất cả storage trong một account/project.

Tên role có thể giống nhau nhưng **resource scope làm thay đổi rủi ro rất lớn**. Review cần cụ thể hóa project, bucket, prefix, dataset, environment và khả năng list/read/export.

### 11.3. Quyền tạo resource có thể gián tiếp mở dữ liệu

Một actor không có `READ_BUCKET` nhưng có thể:

- Sửa bucket policy thành public.
- Thay IAM role hoặc gắn role cho workload do mình kiểm soát.
- Chạy instance/Job với identity có quyền cao.
- Tạo snapshot/restore vào vùng mình truy cập.
- Sửa function/CI code đọc và gửi dữ liệu.

Do đó, review “ai có thể đọc dataset” phải xét **quyền cấu hình và khả năng gán quyền** quanh dataset.

### 11.4. Cross-account và guest

Đừng bỏ qua:

- External principals trong trust policies.
- Vendor/partner accounts.
- Guest identities còn tồn tại sau dự án.
- Credentials được chia sẻ qua tổ chức.
- Multi-tenant boundary và role resource scopes.

Một partner được cấp quyền xem số liệu tổng hợp không tự có quyền truy xuất raw table hoặc backup. Cần review các grants theo hợp đồng, audience và expiration.

### 11.5. Kiểm chứng bằng nguồn có thẩm quyền

Đối với cloud IAM, có thể cần kết hợp policy inventory và mô phỏng/kiểm thử authorized actions để kiểm chứng hiệu lực. Một policy linter phát hiện “Action:*” là tín hiệu quan trọng, nhưng không đủ để tính toàn bộ permission nếu tồn tại explicit denies/conditions. Ngược lại, không có wildcard không bảo đảm an toàn vì tập actions nhỏ vẫn có thể cho leo thang đặc quyền.

## 12. Database: superuser, grants, owner, RLS và exports

### 12.1. Quyền DB có thể vượt khỏi ứng dụng

Một Spring Boot service có logic ABAC/row filtering chặt, nhưng DBA hoặc reporting role truy vấn database trực tiếp có thể bỏ qua business authorization nếu không có lớp enforcement tương ứng.

Rà soát:

- Superuser/admin và role có thể thay schema/role.
- Owner quyền trên schema/table/view.
- Role membership và inheritance.
- `SELECT` / `INSERT` / `UPDATE` / `DELETE` / `TRUNCATE`.
- Quyền tạo functions/procedures và extensions.
- Quyền replication, backup, COPY/export.
- Row-level security và quyền bypass nếu DBMS hỗ trợ.
- Các view/definer rights hoặc dynamic SQL.
- Kết nối từ maintenance jobs/BI tools và credential vault.

**RLS và ứng dụng authorization là các lớp bảo vệ có thể bổ sung**, không mặc nhiên thay thế nhau; cần xem DBMS, role của owner, bypass và đường kết nối thực tế.

### 12.2. Đếm grants chưa nói hết quyền

Ví dụ SQL PostgreSQL lấy các grant được hệ thống hiển thị cho role/tables theo schema:

```sql
-- PostgreSQL minh họa: inventory trực tiếp ở tầng catalog.
SELECT
    grantee,
    table_schema,
    table_name,
    privilege_type,
    is_grantable
FROM information_schema.role_table_grants
WHERE table_schema = 'learning'
ORDER BY grantee, table_name, privilege_type;
```

**Giới hạn:** view này không phải bộ tính toàn bộ effective permissions. Nó có thể phụ thuộc quyền của người đang chạy truy vấn, không mô tả hết role hierarchy, ownership, superuser, RLS semantics, functions hoặc các đường gián tiếp. Không kết luận “không có dòng => chắc chắn không có quyền”.

### 12.3. Quyền owner và bypass có thể nguy hiểm

Một role `course_owner` có thể sở hữu object database dù không có dòng `GRANT SELECT` như cách reviewer mong đợi. Tùy DBMS, quyền ownership và superuser có hành vi đặc biệt với RLS hoặc grants. Cần xem quyền **thực tế của DB version/cấu hình**, không chỉ một bảng báo cáo.

### 12.4. Review quyền theo bảng và cột

| Principal | Quyền trên nguồn | Purpose đúng | Hướng giảm |
| --- | --- | --- | --- |
| `learning-api` | CRUD một số bảng nghiệp vụ | Phục vụ request hợp lệ | Hạn schema và kiểm tra tenant trong service |
| `completion-report-job` | Read toàn bộ hồ sơ và điểm | Đếm hoàn thành | View/query aggregate, role read ít cột |
| `support-agent-db` | Read bảng có chứng từ | Tra cứu ticket | Dùng hỗ trợ API đã masking thay DB |
| `db-migration-runner` | DDL toàn DB | Migration theo release | JIT/CI deploy, scope và review |
| `backup-reader` | Read snapshots | DR/restore có kiểm soát | Tách nhiệm vụ, protected restore |

Việc chọn cột tại query có thể giảm dữ liệu xử lý, nhưng để **giới hạn khả năng**, cần quyền/view/DB governance phù hợp.

### 12.5. SQL minh họa kiểm tra cấp quyền đến role

Nếu ứng dụng lưu inventory các quyền đã thu thập từ nguồn có thẩm quyền:

```sql
-- Bảng entitlement_inventory là dataset do tổ chức thiết kế.
SELECT
    principal_ref,
    resource_ref,
    action_name,
    effective_scope,
    grant_source,
    last_reviewed_at
FROM entitlement_inventory
WHERE environment = 'production'
  AND resource_label IN ('CONFIDENTIAL', 'RESTRICTED')
  AND action_name IN (
      'READ_RAW',
      'EXPORT',
      'ALTER_ACCESS',
      'RESTORE_BACKUP',
      'DELETE_RECORDS'
  )
ORDER BY principal_ref, resource_ref, action_name;
```

Đây là **schema inventory giả lập**, không phải bảng hệ thống PostgreSQL có sẵn. Các entitlement phải được xây dựng từ nhiều nguồn và được kiểm chứng, không tự điền theo tên role.

## 13. Kubernetes và cluster-level privilege

### 13.1. Namespace và cluster scope

Trong Kubernetes:

- `Role` và `RoleBinding` thường áp quyền trong namespace.
- `ClusterRole` có thể định nghĩa quyền dùng ở cluster scope hoặc được bind vào namespace.
- `ClusterRoleBinding` có thể cấp quyền rộng hơn.
- Service accounts là principals cho workload.
- Quyền đọc `secrets` hoặc tạo privileged pods có thể mở đường chiếm quyền khác.
- Quyền sửa deployments/daemonsets/exec vào pods có thể truy cập environment variables, volumes hoặc tokens.

Các hệ quả chính xác tùy Kubernetes version, admission policies, workloads và cấu hình runtime.

### 13.2. Kiểm kê quyền nguy hiểm

| Capability | Vì sao cần review? |
| --- | --- |
| `get/list/watch secrets` | Có thể đọc credentials gắn với workload |
| `create pods` hoặc sửa pod specs | Có thể chạy code với service account/volumes |
| `exec` vào pod production | Có thể truy cập dữ liệu và token runtime |
| `impersonate` | Có thể thực hiện hành động dưới principal khác |
| `bind/escalate` RBAC | Có thể mở thêm quyền |
| `update rolebindings` | Cấp quyền cho actors khác |
| `create clusterrolebindings` | Mở quyền cluster scope |
| Quyền sửa admission/audit settings | Thay biện pháp bảo vệ |

Không kết luận tất cả quyền trên đều luôn khai thác được đến superuser; cần đánh giá điều kiện thực thi, các policy chặn và nơi secret được sử dụng. Nhưng chúng đáng được đưa vào **risk-based review**.

### 13.3. Role YAML minh họa quyền hẹp

```yaml
# Ví dụ mô tả quyền đọc ConfigMap trong namespace,
# không phải giải pháp đầy đủ cho workload.
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: learning-config-reader
  namespace: learning-prod
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["public-runtime-config"]
    verbs: ["get"]
```

Role này **chưa cấp quyền cho principal** cho đến khi có RoleBinding phù hợp; `configmaps` vẫn có thể chứa dữ liệu nhạy cảm nếu tổ chức dùng sai. Không đưa secrets vào ConfigMap rồi dùng tên “public” để tự hạ nhãn.

### 13.4. Kiểm chứng RBAC

Các lệnh quản trị Kubernetes có thể kiểm tra quyền theo actor:

```text
kubectl auth can-i get secrets -n learning-prod
kubectl auth can-i create pods -n learning-prod
```

Đây là ví dụ lệnh kiểm tra **quyền của current identity/context**; không chạy trực tiếp trên production ngoài phạm vi được phép. Nó không thay kiểm tra điều kiện admission, credential reachability hoặc quyền gián tiếp. Nếu sử dụng tính năng impersonation để kiểm thử user khác, chỉ làm trong môi trường và với danh tính được ủy quyền.

### 13.5. Kubeconfig và cluster credentials

Một file kubeconfig có thể chứa token/certificate hoặc đường dẫn tới credential, và có thể mở quyền rộng dù UI không thể hiện. Review phải xét:

- Người giữ và nơi lưu.
- Context/cluster mục tiêu.
- Credential lifetime/rotation.
- Khả năng truy cập qua CI runner/bastion.
- User và service account mapping.

Không đưa kubeconfig, token hoặc certificate material vào ticket review hay log có nhiều người xem.

## 14. CI/CD và infrastructure-as-code là đường đặc quyền

### 14.1. Quyền sửa pipeline có thể ngang quyền production

Một người không có role production admin nhưng có thể sửa workflow triển khai và kích hoạt runner được cấp quyền production. Khi đó họ có thể thực hiện code thay mặt role đặc biệt.

Review cần:

- Ai sửa main/release branches và pipeline definitions?
- Có protected environments và approvals phù hợp không?
- Secrets có được cấp cho untrusted pull requests hoặc forks không?
- Runner có quyền truy cập network, cluster, storage nào?
- Deploy role trust có ràng buộc source repository/branch/workflow không?
- Artifact/image có integrity và provenance phù hợp?
- Ai có thể thay Terraform/IaC để mở IAM hoặc bucket?

### 14.2. Phân biệt build, deploy và IAM administration

Một thiết kế có thể tách:

```text
BUILD_ROLE
  -> read source / build artifact (không prod secrets)

DEPLOY_ROLE
  -> deploy approved image to specified environment

MIGRATION_ROLE
  -> run approved migrations on scoped DB

IAM_ADMIN_ROLE
  -> change identity/policies under separate review
```

Không cấp `IAM_ADMIN_ROLE` thường trực cho mọi deploy job nếu pipeline chỉ cần thay một workload cụ thể. Cần cân nhắc quyền thực tế mà deployment cho phép gián tiếp.

### 14.3. Token CI lưu trong log và artifacts

Nếu token có quyền cao lộ trong output CI hoặc file build, review không chỉ thu quyền cho account người tạo token; cần xác định các bản sao credential, xoay/vô hiệu hóa theo sự cố, kiểm tra hoạt động nghi vấn và ngăn tái phát bằng masking/secret management phù hợp.

### 14.4. Hạn theo pipeline và môi trường

Một CI token chỉ dùng staging không nên mặc nhiên có quyền production. Một repo thử nghiệm không nên có trust policy chấp nhận wildcard subject để assume production role. Reviewer cần xem cả **identity issuer, audience/subject conditions, branch/environment và resource scope** theo semantics provider.

## 15. Quyền trên backup, snapshots, logs và retention

### 15.1. Read-only backup có thể là quyền truy cập raw data mạnh

Một snapshot có thể chứa:

- Dữ liệu trước khi masking hoặc xóa.
- Cột nhạy cảm không có trong data product báo cáo.
- Credentials hoặc cấu hình cũ.
- Dữ liệu của nhiều tenant trong cùng backup.

Người có quyền restore/tải backup có thể đạt quyền dữ liệu rộng hơn người dùng ứng dụng. Review backup access cần chi tiết **who can list/read/restore/export snapshots, where restore goes, who approves and how restore is verified**.

### 15.2. Xóa và hold cần SoD

Người sửa `retention_policy` và tạo `legal_hold` có thể kéo dài việc giữ dữ liệu hoặc ngăn xóa. Người có quyền xóa audit có thể làm suy yếu khả năng giải trình. Quyền các hành động này phải được review cùng các kiểm soát:

- Owner/purpose/approval.
- Scope theo dataset/record/field.
- Thời hạn của exception/hold.
- Event log bất biến tương xứng.
- Cơ chế xác minh và kiểm tra restore.

### 15.3. Giới hạn quyền đọc log

Nhiều log chứa IP, user references, search terms, tokens lộ nhầm hoặc metadata cá nhân. Reviewer có quyền đọc log không đồng nghĩa phải được đọc raw security evidence của toàn bộ tổ chức. Có thể tách:

- SRE xem chỉ số vận hành.
- Security responder xem phần audit cần cho điều tra.
- Audit reviewer xem metadata và quyết định.
- Domain owner xem kết quả quality/incident của dataset mình.

Một người chỉ cần báo cáo `privileged_session_count` không nên phải nhận toàn video recording chứa nội dung nhạy cảm.

### 15.4. Retention của bằng chứng review

Review artifact, session recordings và access logs cũng là dữ liệu có lifecycle. Cần:

- Policy và owner.
- Phân loại.
- Quyền xem/export.
- Retention/preservation hold nếu áp dụng.
- Hạn chế ghi raw data không cần.
- Kế hoạch xóa đúng hạn và kiểm tra backup.

Không giữ toàn bộ session recordings mãi mãi chỉ vì mục đích audit chung không giới hạn.

## 16. Review theo rủi ro thay vì approve hàng loạt

### 16.1. Các yếu tố rủi ro

| Yếu tố | Tại sao quan trọng? |
| --- | --- |
| **Capability severity** | Quyền có thể thay policy, export all, delete, impersonate? |
| **Data sensitivity** | Dữ liệu PUBLIC, CONFIDENTIAL hay RESTRICTED? |
| **Resource breadth** | Một record, một tenant, toàn production hay multi-account? |
| **Time/exposure** | Permanent, JIT, expired nhưng token còn hiệu lực? |
| **Identity assurance** | Human MFA/managed identity hay shared password/key? |
| **Privilege path** | Direct grant hay trust/CI/secret/escalation? |
| **Environment** | Sandbox synthetic so với production chứa PII |
| **Delegation capability** | Actor có thể tự gán hoặc tạo role khác? |
| **Access usage** | Có activity bình thường, bất thường hay không quan sát được? |
| **Approvals/evidence** | Có owner, purpose, ticket, review trace? |
| **SoD/conflicts** | Một actor có thể đề nghị, phê duyệt và thực thi cùng hành động? |
| **Data destinations** | Có export sang bucket/public link/third party? |

Không dùng một công thức số điểm đơn giản để tự approve quyền. Có thể tính risk score phục vụ ưu tiên, nhưng policy/authority vẫn phải kiểm tra từng action quan trọng.

### 16.2. Ma trận review ví dụ

| Rủi ro | Ví dụ | Tần suất/cách review định hướng |
| --- | --- | --- |
| Rất cao | Khả năng đổi IAM, đọc secret, bypass RLS, restore prod | Review khi thay đổi và các chu kỳ phù hợp mức độ, JIT/SoD |
| Cao | Export raw learner dataset hoặc truy cập nhiều tenant | Owner + security/data policy review, scope rõ |
| Trung bình | Read-only diagnostic view đã masking cho support | Review theo role/assignment và purpose |
| Thấp hơn | Read public course catalog có kiểm soát | Quản trị role/identity theo nhu cầu, integrity của nội dung |

Các nhãn rủi ro chỉ để minh họa. Thực tế mức tác động còn tùy khả năng khai thác, kiểm soát bù trừ, phạm vi và bối cảnh tổ chức.

### 16.3. Dùng activity như tín hiệu, không dùng như quyết định duy nhất

- Không dùng quyền lâu → có thể thu hẹp, nhưng cần hỏi owner vì job theo năm.
- Dùng quyền thường xuyên → chưa chứng minh quyền đó **hợp lệ hoặc cần thiết**.
- Không thấy log → có thể telemetry thiếu hoặc đường ngoài inventory.
- Một lần truy cập nhạy cảm → cần xem purpose/approval, không tự suy đoán ác ý.

Trọng tâm là **business justification + effective permission + policy + evidence**, không chỉ số lần sử dụng.

## 17. Bộ dữ liệu review và schema minh họa

### 17.1. Inventory một entitlement

```yaml
privileged_entitlement:
  entitlement_ref: ENT-2026-047
  principal_ref: svc-course-completion-report
  principal_type: WORKLOAD
  owner_ref: learning-reporting-owner
  environment: production
  resource_ref: learning-assessment-dataset
  resource_classification: CONFIDENTIAL
  actions:
    - READ_APPROVED_COLUMNS
    - EXECUTE_SCOPED_AGGREGATION
  current_effective_scope:
    tenants: ["authorized_tenant_only"]
    rows: "approved_courses_and_periods"
    columns:
      - course_id
      - term_id
      - learner_ref
      - completed
      - finalized
  purpose_ref: completion_summary_reporting
  direct_grant_source_ref: workload-role-binding
  indirect_paths_reviewed:
    - cloud_workload_identity
    - service_account_grants
    - database_role_mapping
  credential_mode: MANAGED_SHORT_LIVED
  grant_type: PERSISTENT_SCOPED
  granted_by_ref: privileged-access-workflow
  last_review_ref: PREV-2026-021
  next_review_trigger: policy_or_purpose_change
  disposition_policy_ref: privileged-access-lifecycle
```

Đây là mẫu dữ liệu để học, không phải cấu hình IAM có thể copy/paste triển khai. `current_effective_scope` cần được **kiểm chứng ở hệ thống nguồn**; danh sách cột trong YAML không tự hạn quyền database.

### 17.2. Mẫu phiếu review

```yaml
privileged_access_review:
  review_ref: PREV-2026-022
  campaign_ref: prod-sensitive-data-access-review
  principal_ref: svc-course-completion-report
  entitlement_ref: ENT-2026-047
  captured_at: "2026-11-30T02:00:00Z"
  snapshot_ref: iam-db-rights-snapshot-20261130
  principal_owner_ref: learning-reporting-owner
  data_owner_ref: assessment-data-owner
  policy_ref: privileged-access-standard-v3
  business_purpose_ref: completion_summary_reporting
  sensitivity: CONFIDENTIAL
  reviewed_actions:
    - READ_RAW
    - EXPORT
    - MODIFY_ACCESS
  evidence_refs:
    - approved-purpose-column-contract-v2
    - effective-role-path-analysis-20261130
  findings:
    - "historical credential still has broad profile read"
  decision: REDUCE_SCOPE_AND_ROTATE_CREDENTIAL
  assigned_remediation_owner_ref: platform-iam-owner
  remediation_due_ref: approved-risk-deadline
  verification_required:
    - entitlement_recomputed
    - forbidden_field_query_denied
    - stale_credentials_disabled
    - target_report_still_functional
  state: REMEDIATION_PENDING
```

Mẫu này tách **finding/decision** khỏi **đã xử lý**. Không tự đổi `state: COMPLETED` lúc reviewer mới ký duyệt; phải có kết quả kỹ thuật sau thay đổi.

### 17.3. Kết quả audit tối thiểu

```json
{
  "eventType": "privileged_entitlement_remediation_verified",
  "reviewRef": "PREV-2026-022",
  "principalRef": "svc-course-completion-report",
  "entitlementRef": "ENT-2026-047",
  "policyVersion": "privileged-access-standard-v3",
  "decision": "REDUCE_SCOPE",
  "verification": {
    "forbiddenRawRead": "DENIED",
    "approvedAggregate": "ALLOWED",
    "staleCredential": "DISABLED"
  },
  "result": "VERIFIED_IN_SCOPE",
  "verifiedAt": "2026-11-30T06:00:00Z"
}
```

Mọi giá trị là minh họa. Audit cần gắn identities, timestamps và bằng chứng đáng tin; không đưa raw credentials, bảng điểm, session tokens hoặc ảnh chụp hồ sơ vào event.

## 18. SQL: đối soát inventory, review overdue và quyền không có owner

### 18.1. Một lược đồ quản trị tối giản

```sql
-- PostgreSQL minh họa cho repository quản trị; không phải IAM engine.
CREATE TABLE privileged_entitlement_inventory (
    entitlement_ref     VARCHAR(120) PRIMARY KEY,
    principal_ref       VARCHAR(120) NOT NULL,
    principal_type      VARCHAR(30) NOT NULL,
    owner_ref           VARCHAR(120),
    resource_ref        VARCHAR(160) NOT NULL,
    resource_label      VARCHAR(30) NOT NULL,
    action_name         VARCHAR(80) NOT NULL,
    grant_source        VARCHAR(160) NOT NULL,
    effective_scope     JSONB NOT NULL,
    policy_ref          VARCHAR(120) NOT NULL,
    last_snapshot_at    TIMESTAMPTZ NOT NULL,
    version             BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE privileged_access_reviews (
    review_ref          VARCHAR(120) PRIMARY KEY,
    entitlement_ref     VARCHAR(120) NOT NULL
        REFERENCES privileged_entitlement_inventory(entitlement_ref),
    reviewer_ref        VARCHAR(120) NOT NULL,
    decision            VARCHAR(80) NOT NULL,
    review_state        VARCHAR(60) NOT NULL,
    reviewed_at         TIMESTAMPTZ,
    remediation_due_at  TIMESTAMPTZ,
    verified_at         TIMESTAMPTZ,
    policy_version      VARCHAR(80) NOT NULL
);
```

Schema cố ý đơn giản: nếu một entitlement có nhiều actions/sources hoặc một principal có nhiều review campaign, hệ thống thật nên chuẩn hóa thành bảng riêng, thêm tenant, constraint, indexes, access control và versioned evidence. **Không tự nhập `effective_scope` từ lời khai client**.

### 18.2. Phát hiện principal thiếu owner

```sql
SELECT
    principal_ref,
    principal_type,
    COUNT(*) AS entitlement_count
FROM privileged_entitlement_inventory
WHERE owner_ref IS NULL OR TRIM(owner_ref) = ''
GROUP BY principal_ref, principal_type
ORDER BY entitlement_count DESC;
```

Truy vấn chỉ kiểm tra metadata đã inventory, không chứng minh đó là toàn bộ principal thực tế. Cần đối chiếu nguồn IdP/cloud/DB/CI để phát hiện account không được nhập vào registry.

### 18.3. Tìm review đã quyết định revoke nhưng chưa verified

```sql
SELECT
    r.review_ref,
    e.principal_ref,
    e.resource_ref,
    e.action_name,
    r.decision,
    r.review_state,
    r.remediation_due_at
FROM privileged_access_reviews AS r
JOIN privileged_entitlement_inventory AS e
  ON e.entitlement_ref = r.entitlement_ref
WHERE r.decision IN ('REVOKE', 'REDUCE_SCOPE')
  AND r.verified_at IS NULL
  AND r.review_state IN (
      'REMEDIATION_PENDING',
      'VERIFICATION_PENDING',
      'REMEDIATION_PARTIAL'
  )
ORDER BY r.remediation_due_at NULLS FIRST;
```

Danh sách này hữu ích cho queue/overdue, nhưng không thay kiểm tra quyền hiệu lực bên cloud/DB. Nếu hệ thống IAM đã được sửa ngoài registry, cần **reconciliation** thay vì ghi completed theo cảm giác.

### 18.4. Tìm grants rủi ro cao chưa có review hiện hành

```sql
SELECT
    e.entitlement_ref,
    e.principal_ref,
    e.resource_ref,
    e.action_name,
    e.last_snapshot_at
FROM privileged_entitlement_inventory AS e
WHERE e.resource_label IN ('CONFIDENTIAL', 'RESTRICTED')
  AND e.action_name IN (
      'READ_RAW',
      'EXPORT_ALL',
      'GRANT_PRIVILEGE',
      'RESTORE_BACKUP',
      'DELETE_AUDIT'
  )
  AND NOT EXISTS (
      SELECT 1
      FROM privileged_access_reviews AS r
      WHERE r.entitlement_ref = e.entitlement_ref
        AND r.review_state = 'VERIFIED_COMPLETE'
        AND r.reviewed_at >= :approved_review_window_start
  );
```

Tham số `approved_review_window_start` là đầu kỳ review được quản trị cho loại quyền này, không phải “mọi quyền đều phải review 90 ngày”. Lệnh này đánh dấu **candidate cần kiểm tra**, không tự kết luận người giữ quyền vi phạm.

## 19. Spring Boot: phân quyền đúng lớp và review đặc quyền

### 19.1. Anti-pattern: chỉ dùng biến `isAdmin`

```java
// Không dùng làm authorization duy nhất cho dữ liệu nhạy cảm.
if (currentUser.isAdmin()) {
    return learnerRepository.findAll();
}
```

Đoạn này trộn quyền quản trị với quyền đọc mọi hồ sơ. Một người có quyền cấu hình khóa học không nhất thiết có purpose xem email của toàn bộ học viên. Nó cũng không kiểm tra tenant, đối tượng, action, export hay log.

### 19.2. Kiểm tra action và scope ở service

Giả sử một endpoint cho phép giảng viên xem kết quả của khóa được phân công:

```java
package com.example.learning.grades;

import java.util.List;
import org.springframework.security.core.Authentication;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class GradeQueryService {
    private final GradeQueryRepository grades;

    public GradeQueryService(GradeQueryRepository grades) {
        this.grades = grades;
    }

    @PreAuthorize("@courseAccess.canViewGrade(authentication, #courseId)")
    public List<GradeSummaryView> listGrades(
            String courseId,
            Authentication authentication) {
        return grades.findAuthorizedGradeSummaries(
                courseId,
                authentication.getName()
        );
    }
}
```

Code là **fragment minh họa**, cần `GradeQueryRepository`, `GradeSummaryView` và bean `courseAccess` do dự án triển khai. Giả định Spring Method Security được bật, role/course assignment được xác minh từ nguồn đáng tin và repository còn thực thi tenant/row scope phù hợp.

Điểm quan trọng: `@PreAuthorize` không tự giải quyết mọi vấn đề nếu repository trả toàn entity hoặc mapper xuất các field bị cấm. Authorization phải đồng bộ giữa **action, record scope, column projection, output và export**.

### 19.3. Phê duyệt nâng quyền không phải API update role thông thường

Ví dụ một request cấp tạm quyền:

```java
package com.example.learning.security;

import java.time.Duration;

public record PrivilegedGrantRequest(
        String principalRef,
        String resourceRef,
        String actionRef,
        String purposeRef,
        String ticketRef,
        Duration requestedDuration
) {}
```

Các trường là **tham số đề nghị**, không phải dữ kiện đã được duyệt. Server phải lấy thông tin identity, approver, owner, role map và chính sách từ nguồn tin cậy; không để caller gửi `approvedBy="admin"` hoặc `policyPassed=true`.

### 19.4. Pseudocode review grant

```text
function requestPrivilegedGrant(actor, request):
    subject = identityRegistry.resolve(request.principalRef)
    resource = assetCatalog.resolve(request.resourceRef)
    action = policyRegistry.resolveAction(request.actionRef)
    if any missing:
        return DENY_OR_REVIEW

    if not actor.canRequestPrivilegedGrant(subject, resource):
        return DENY
    if not purposeIsAuthorized(request.purposeRef, resource):
        return DENY
    if not requestedScopeIsMinimized(action, resource, request):
        return REDUCE_SCOPE

    risk = classifyPrivilegeRisk(
        subject, resource, action,
        effectivePaths(subject), availableEscalationPaths(subject)
    )
    if not satisfiesSoDAndApprovalPolicy(actor, subject, risk):
        return PENDING_INDEPENDENT_APPROVAL

    decision = saveImmutableOrProtectedDecision(
        subject, action, resource, purpose, boundedDuration, approver
    )
    return PREPARE_TIME_BOUND_ACTIVATION(decision)

function activateApprovedGrant(decisionRef, trustedContext):
    decision = loadTrustedApprovedDecision(decisionRef)
    if not revalidatePolicyAndIdentity(decision, trustedContext):
        return DENY
    grant = grantMinimizedPrivilege(decision)
    auditActivationMetadata(grant)
    scheduleExpiryAndVerification(grant)
    return ACTIVE_TIME_BOUND_GRANT
```

Thực thi thực tế phải xử lý concurrency, principal impersonation, activation eligibility, MFA/identity assurance khi phù hợp, callback từ provider, refresh of effective grants, timeouts và compensating actions. **Không coi pseudocode này là authorization engine hoàn chỉnh**.

### 19.5. Java evaluator dùng metadata và Clock

```java
package com.example.learning.security;

import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public final class PrivilegedGrantEligibility {
    private final Clock clock;
    private final TrustedAuthorizationPolicies policies;
    private final EntitlementEvidenceGateway evidence;

    public PrivilegedGrantEligibility(
            Clock clock,
            TrustedAuthorizationPolicies policies,
            EntitlementEvidenceGateway evidence) {
        this.clock = Objects.requireNonNull(clock);
        this.policies = Objects.requireNonNull(policies);
        this.evidence = Objects.requireNonNull(evidence);
    }

    public boolean mayActivate(ApprovedGrant grant) {
        Instant now = Instant.now(clock);
        return grant != null
                && now.isBefore(grant.expiresAt())
                && evidence.principalIsActive(grant.principalRef())
                && policies.approvalStillValid(grant, now)
                && policies.separationOfDutiesSatisfied(grant)
                && policies.resourceClassificationAllows(grant)
                && evidence.requestedScopeIsMinimized(grant);
    }
}
```

`ApprovedGrant`, `TrustedAuthorizationPolicies` và `EntitlementEvidenceGateway` là **application interfaces/types cần triển khai**. Phương thức này là kiểm tra điều kiện trước activation, không tự cấp quyền hoặc loại bỏ race condition giữa check và grant. Quyết định phải được xác minh/đồng bộ tại ranh giới thực thi thật.

### 19.6. Không cấp quyền quá rộng khi xử lý incident

Một incident ticket không tự cấp quyền đọc **mọi thông tin người học**. Có thể yêu cầu operator truy cập:

- Logs/anonymized metrics trước.
- Debug view đã masking.
- Chỉ record/dataset chịu ảnh hưởng.
- JIT privileged session theo thời hạn.
- Raw data khi thật sự cần và có authority phù hợp.

Ưu tiên **phép xử lý được ủy quyền** hoặc data product tối thiểu thay truy cập raw DB trực tiếp.

## 20. Review approval: giải quyết vòng đời từ request tới quyền hiệu lực

### 20.1. State machine đề xuất

```mermaid
flowchart TD
    R["REQUESTED"]
    C["EVIDENCE_COLLECTING"]
    A{"Approver decision"}
    D["DENIED"]
    B["APPROVED_SCOPED"]
    P["PROVISIONING"]
    X["ACTIVE"]
    E["EXPIRING / REVOKING"]
    V["VERIFYING_EFFECTIVE_ACCESS"]
    F["VERIFIED_CLOSED"]
    Q["REMEDIATION_REQUIRED"]
    R --> C --> A
    A -->|"Deny"| D
    A -->|"Approve"| B --> P --> X --> E --> V
    V -->|"Pass"| F
    V -->|"Fail"| Q --> E
```

Không mọi grant cần state `ACTIVE` dài hạn; JIT có thể activation rất ngắn. Trạng thái phải phản ánh provider thực tế: `PENDING_PROPAGATION` nếu quyền chưa có hiệu lực, `PARTIAL_REVOKE` nếu còn token/đường access.

### 20.2. Phê duyệt có điều kiện

Ví dụ:

| Quyết định | Điều kiện |
| --- | --- |
| Approve scoped read | Chỉ table/view cột được phép, tenant và purpose cụ thể |
| Approve JIT backup restore | Chỉ snapshot/đích restore, thời hạn và reviewer |
| Reduce role | Thay permanent admin bằng quyền deploy đúng service |
| Deny public export | Purpose chỉ cần báo cáo aggregate |
| Investigate | Chưa biết owner, nested groups hoặc trust path |
| Revoke orphan account | Đã xác minh không còn dependency hợp lệ |
| Break-glass retention | Đặc quyền khẩn cấp cần kiểm tra readiness/incident review |

Không nên ghi `APPROVED_FOREVER` cho quyền rủi ro cao mà không có trigger review; trường hợp được cấp persistent scope vẫn phải có owner và điều kiện đánh giá lại.

### 20.3. Không tự chấp thuận bằng “reviewer = requester”

Một request có thể được tạo bởi chính operator; cần policy SoD kiểm tra reviewer, người yêu cầu và owner/beneficiary. Trường hợp một người đội nhỏ giữ hai vai trò nên yêu cầu control bù trừ rõ, không lặng lẽ coi việc tự duyệt là đáp ứng kiểm soát.

### 20.4. Job bất đồng bộ và race condition

Tại thời điểm approval, principal còn làm việc; trước activation, HR/IdP đã vô hiệu hóa account. Nếu job cấp role dựa trên approval cũ, có thể tạo orphan grant.

Tương tự, nhãn dataset có thể đổi từ `INTERNAL` sang `RESTRICTED` trước khi cấp. Do đó:

- Bind approval với principal/resource/version/scope.
- Revalidate entitlement và account status ngay trước khi grant.
- Có TTL và action revoke khi JML/policy thay đổi.
- Phát hiện grant đã được cấp ngoài workflow.
- Không để job lỗi tự fallback sang role rộng hơn.

### 20.5. Gia hạn role

Gia hạn cần **purpose còn hiệu lực, scope tối thiểu và kiểm tra chính sách hiện tại**. Không chỉ kéo `expires_at` thêm một chu kỳ từ dữ liệu cũ; cần review role trust, owner và thay đổi dữ liệu/đường access kể từ lần cấp trước.

## 21. Revoke và verification: kiểm tra mọi đường còn hiệu lực

### 21.1. Chỉ xóa direct grant có thể chưa đủ

Ví dụ một nhân viên bị rút khỏi nhóm `support-admin` nhưng:

- Vẫn thuộc nhóm lồng nhau `platform-maintainers`.
- Có cloud role được cấp trực tiếp.
- Token/CLI session đã phát hành vẫn đang dùng trong hạn.
- Có API key riêng không gắn với account IdP.
- CI runner hoặc service account chung vẫn do người đó kiểm soát.
- Có bản export đã tải.

Review chỉ `Remove group membership` thì **chưa chứng minh quyền đọc dữ liệu đã bị loại bỏ**.

### 21.2. Verification checklist theo lớp

| Lớp | Test hoặc kiểm tra |
| --- | --- |
| IdP | User/group/guest/trust relationships đã cập nhật |
| Cloud IAM | Effective permission deny theo role/policy hiện hành |
| Database | Grant, role membership, ownership, RLS/bypass/backup path |
| Kubernetes | Role/ClusterRoleBinding, service account, credential usage |
| CI/CD | Branch/workflow/runner/token không còn quyền deploy/secret thừa |
| Secrets | Token/key cũ được disable/revoke/rotate khi cần |
| Sessions | Active sessions/cached grants được xử lý theo provider |
| Application | Admin route, export, bulk read và impersonate bị từ chối |
| Data copies | Snapshot/export/public link đã tạo không bị bỏ quên |
| Logs/audit | Decision và evidence có scope, không raw token/PII |

### 21.3. Thử cả positive và negative

**Negative:** principal bị thu hồi không đọc `verification_documents`, không tạo export, không assume production role, không sửa IAM policy.

**Positive:** service vẫn thực hiện công việc hợp lệ — ví dụ báo cáo thống kê vẫn tạo được `completed_count` trong scope đã duyệt; giảng viên vẫn chấm lớp được phân công. Nếu chỉ có negative tests mà job hợp lệ bị hỏng, remediation chưa hoàn chỉnh.

### 21.4. Chú ý propagation và consistency

Quyền mới có thể cần thời gian lan truyền giữa IdP, IAM, database, cache hoặc token sessions. Review phải ghi:

- Lúc gửi lệnh revoke.
- Lúc hệ thống xác nhận state.
- Lúc kiểm thử deny thực tế.
- Những loại session/token không thể rút tức thời theo platform.
- Hạn xử lý rủi ro còn lại và biện pháp bù trừ.

Không hứa quyền biến mất ngay ở mọi hệ thống chỉ vì API revoke trả success.

### 21.5. Không tước dữ liệu đã tải khỏi người nhận bằng IAM

Một actor có thể đã tạo bản CSV trước khi bị thu quyền. IAM revoke bảo vệ **truy cập tiếp theo** nhưng không tự xóa bản đã tải, copy ở đối tác hoặc preview/search index. Nếu review phát hiện export ngoài purpose, phải mở **data incident/retention workflow** riêng theo phạm vi kiểm soát.

## 22. Incident response với đặc quyền bị lạm dụng hoặc cấu hình sai

### 22.1. Dấu hiệu cần ưu tiên

- Một principal có thể đọc dữ liệu nhạy cảm nhưng không có business owner.
- Service account xuất dữ liệu tới destination chưa được duyệt.
- Role hoặc policy được thay ngoài change workflow.
- Break-glass activation không gắn incident hoặc không có audit.
- Token CI có quyền production xuất hiện trong public logs/repository.
- Một account vừa chuyển đội vẫn có quyền sửa IAM hoặc điểm.
- Grant mới cho phép bypass retention, xóa audit hoặc restore dữ liệu đã xóa.
- Có dấu hiệu privilege escalation qua trust, pipeline hoặc credential.

### 22.2. Quy trình response

```mermaid
flowchart TD
    DETECT["Detect unexpected privileged capability"]
    LIMIT["Contain: restrict/disable paths safely"]
    EVID["Preserve minimal protected evidence"]
    MAP["Map identities, sessions, role paths, affected data"]
    IMPACT["Assess access vs observed reads/exports"]
    FIX["Revoke/rotate/restrict; repair trust and policy"]
    COPY["Assess copies, partner exports, backups, index"]
    TEST["Verify deny + legitimate positive paths"]
    CLOSE["Root cause, audit, owner and regression tests"]
    DETECT --> LIMIT --> EVID --> MAP --> IMPACT --> FIX --> COPY --> TEST --> CLOSE
```

Containment và evidence preservation có thể chạy song song. Khi đang có đường rò nghiêm trọng, không trì hoãn việc chặn phát tán chỉ để hoàn tất phiếu review định kỳ. Ngược lại, không xóa dữ liệu có preservation obligation mà không xét thẩm quyền.

### 22.3. Khả năng truy cập khác truy cập đã xảy ra

- **Capability:** principal có thể đọc dataset theo đường nào đó.
- **Observed use:** có log/traces của hành động được ghi nhận.
- **Confirmed data transfer:** có chứng cứ nội dung đã được chuyển/tải.
- **Unknown scope:** log thiếu hoặc bản sao ngoài kiểm soát.

Không suy luận “có quyền” đồng nghĩa “đã tải toàn bộ database”; cũng không suy luận “không thấy log” đồng nghĩa “chưa từng đọc”. Báo cáo phải nêu mức xác minh và lỗ hổng quan sát.

### 22.4. Không tự chia sẻ raw data để điều tra

Incident responder có thể dùng:

- Identity refs, role paths, access event timestamps.
- Query templates, object refs, resource scopes.
- Aggregated counts, destination names và audit evidence.
- Truy cập record cụ thể chỉ khi cần và được ủy quyền.

Không gửi nguyên bảng học viên, token hoặc session recording chứa PII qua kênh chat/ticket rộng để làm bằng chứng.

### 22.5. Post-incident review

Một sự cố quyền phải dẫn tới:

1. Cập nhật inventory/owner/privileged capability graph.
2. Sửa IAM/resource/trust/data policies.
3. Thay credential, nâng assurance hoặc tách duty khi phù hợp.
4. Bổ sung regression tests và drift detection.
5. Đánh giá bản sao/raw data đã phát tán.
6. Cập nhật risk-based review cadence/trigger.
7. Xác minh remediation không phá nghiệp vụ hợp lệ.

Không kết thúc chỉ bằng hành động “reset password” khi nguyên nhân là role/resource policy quá rộng.

## 23. Sự liên hệ với privacy, sharing và retention

### 23.1. Quyền đặc biệt có thể tạo dữ liệu thừa

Một quyền `EXPORT_ALL` trên hệ thống học tập có thể làm phát sinh:

- CSV chứa email, phone, điểm, hồ sơ xác minh.
- File tạm trong object storage/desktop.
- Preview và search index của bản xuất.
- Logs/telemetry của hành động tải.
- Backup của data lake chứa bản export.

Vì vậy, review nên ưu tiên **giới hạn cả khả năng export lẫn nơi nhận**, không chỉ dựa vào UI masking hoặc nhãn bảo mật.

### 23.2. Phân tách quyền hỗ trợ

Nhân viên hỗ trợ có thể cần:

- Xem ticket được phân công.
- Xem trạng thái nộp bài, mã lỗi an toàn.
- Yêu cầu một luồng điều tra khi case cần raw evidence.

Không nhất thiết cần:

- Xem chứng từ của mọi học viên.
- Đọc password hash, reset token hoặc secrets.
- Sửa điểm không có phê duyệt.
- Tải tất cả dữ liệu theo tenant.
- Bỏ retention hold hoặc audit log.

Sự phân tách này vừa bảo vệ dữ liệu vừa hỗ trợ trách nhiệm giải trình.

### 23.3. Quyền sửa label cũng là đặc quyền

Nếu một actor có thể đổi nhãn `RESTRICTED` thành `PUBLIC` rồi xuất bản file, việc kiểm tra danh sách ai có `READ_RESTRICTED` là **chưa đầy đủ**. Cần review quyền:

- `CHANGE_CLASSIFICATION`.
- `APPROVE_PUBLICATION`.
- `SHARE_EXTERNAL`.
- `OVERRIDE_DLP`.
- `GRANT_FIELD_ACCESS`.
- `MODIFY_RETENTION_POLICY`.
- `BYPASS_APPROVAL`.

Những quyền điều khiển **chính sách bảo vệ dữ liệu** có thể có tác động tương đương đọc raw data.

### 23.4. Ai có quyền xem dữ liệu sau khi hết purpose?

Role phục vụ incident có thể được phép truy cập một bản audit đang preservation hold, nhưng không vì vậy được đọc toàn bộ dữ liệu người học đã hết purpose. Review phải kiểm tra **phạm vi của hold/căn cứ, quyền riêng trên evidence, lịch review và retention**, tránh mở quyền admin rộng do “cần điều tra”.

### 23.5. Least privilege không nhất thiết làm giảm mọi copies đã tạo

Giảm quyền hôm nay ngăn việc tạo bản mới, nhưng cần review lifecycle của các bản sao trước đó nếu chứa dữ liệu vượt purpose. **Access review và data inventory/retention review là hai công việc phối hợp**, không thể thay nhau.

## 24. Case study: từ một tài khoản báo cáo tới quyền toàn production

### 24.1. Bối cảnh kỹ thuật

Nền tảng học tập có:

- `learning-api`: Spring Boot service xử lý đăng ký và tài khoản.
- `assessment-service`: chấm và lưu điểm.
- `verification-service`: tài liệu xác minh hạn chế.
- `reporting-job`: tổng hợp tiến độ/hoàn thành theo khóa.
- PostgreSQL database chứa các bảng nghiệp vụ.
- Cloud object storage cho attachments/exports/backups.
- Kubernetes cluster và CI/CD pipelines.
- Secret manager, IdP và monitoring platform.

Data classification:

| Dataset | Label minh họa | Nhu cầu truy cập |
| --- | --- | --- |
| `public_course_catalog` | PUBLIC | Công khai nội dung đã duyệt |
| `learner_profiles` | CONFIDENTIAL | Chỉ service/use case cần |
| `assessment_results` | CONFIDENTIAL | Điểm theo lớp và thống kê được phép |
| `verification_documents` | RESTRICTED | Đường xử lý chuyên trách |
| `authentication_tokens` | RESTRICTED | Không vào reporting hoặc support analytics |
| `operational_logs` | INTERNAL/CONFIDENTIAL theo nội dung | Vận hành và điều tra có scope |
| `backup_snapshots` | Theo nội dung nguồn | Restore có quy trình |

### 24.2. Nhóm phát hiện quyền thực tế

Review phát hiện:

1. `svc-reporting` có quyền database `SELECT` trên toàn `learner_profiles` và `assessment_results`, dù code chỉ dùng cột đếm.
2. Credential cũ của `svc-reporting` tồn tại trong CI variable và một secret Kubernetes.
3. Role production deployment cho phép sửa secret của workload khác.
4. Team `learning-support` có quyền tải backup thông qua group lồng nhau.
5. User đã chuyển khỏi platform team vẫn có eligible admin role.
6. `break-glass-admin` không có evidence lần kiểm tra gần đây; không rõ session/token cũ còn hay không.

### 24.3. Quyền cần cho job

Purpose được phê duyệt: “Tính số học viên hoàn thành theo khóa và kỳ trong tenant được phép”.

Contract:

```yaml
reporting_access_contract:
  service_ref: svc-reporting
  purpose_ref: count_completed_learners_by_course
  source_ref: assessment-results
  required_processing_columns:
    - tenant_id
    - course_id
    - term_id
    - learner_ref
    - completed
    - finalized
  output_columns:
    - course_id
    - period
    - completed_count
  disallowed_source_columns:
    - learner_email
    - phone
    - identity_document_ref
    - password_hash
    - support_notes
  allowed_destinations:
    - approved_summary_store
  runtime_identity: trusted_workload_identity
  export_raw_data: false
  retention_ref: reporting-intermediate-lifecycle
```

Đây là **hợp đồng thiết kế**, không phải policy IAM tự chạy. Bảng source thực tế có thể dùng cấu trúc khác; phải tạo role/view/query và kiểm tra row/tenant scope thật để enforcement.

### 24.4. Remediation theo từng đường

| Finding | Quyết định | Cách xác minh |
| --- | --- | --- |
| `svc-reporting` đọc profile rộng | `REDUCE_TO_SCOPED_QUERY/VIEW` | Raw profile query bị deny, report aggregate vẫn chạy |
| Long-lived CI credential | `ROTATE_OR_REMOVE` theo migration plan | Key cũ không còn dùng; CI không log secret |
| Deploy role sửa secrets rộng | `RESTRICT_DEPLOY_AND_SECRET_SCOPE` | Job không đọc secret khác, deploy hợp lệ vẫn pass |
| Support được tải backup | `REVOKE_INDIRECT_GRANT` | Kiểm tra nested group, trust và test đường backup |
| Former platform user còn eligible admin | `REVIEW_AND_REVOKE` | PIM eligibility/activation và các principal khác |
| Break-glass không evidence | `CONTROLLED_READINESS_REVIEW` | Test theo phương án khẩn cấp, audit và owner |

### 24.5. Ví dụ SQL aggregate tối thiểu

```sql
SELECT r.course_id,
       COUNT(DISTINCT r.learner_ref) AS completed_count
FROM assessment_results AS r
WHERE r.tenant_id = :verified_tenant_id
  AND r.term_id = :approved_term_id
  AND r.course_id IN (:server_authorized_course_ids)
  AND r.completed = TRUE
  AND r.finalized = TRUE
GROUP BY r.course_id;
```

Khi có nhiều attempts/kết quả hiệu lực, cần định nghĩa rõ “một học viên đã hoàn thành” để không đếm sai. Query minh họa không tự làm DB quyền hẹp; principal phải được cấp quyền phù hợp, có thể thông qua read-only view/service aggregation hoặc cơ chế riêng.

### 24.6. Tách người chấm và người cấp quyền

Một giảng viên có thể cập nhật điểm ở lớp được phân công. Một platform admin không nên tự sửa `score` khi xử lý quyền mà không có workflow nghiệp vụ. Một người có quyền `GRANT_TEACHER_ROLE` không nên tự cấp quyền chấm điểm cho chính mình mà không qua policy.

Đây là vấn đề **separation of duties**, không chỉ kiểm tra role hay dữ liệu.

### 24.7. Kiểm tra output và artifact sau remediation

Đội thực hiện:

1. Kiểm tra source query và output fields.
2. Xác minh không có email/phone/secret trong job logs.
3. Kiểm tra cache/checkpoint/tables của ETL.
4. Rà soát bucket đích và quyền export/partner.
5. Kiểm tra báo cáo vẫn đúng với synthetic data.
6. Xác minh tokens cũ không còn tác dụng theo semantics.
7. Review backups/exports đã được tạo trước khi giảm quyền, nếu nằm trong phạm vi có rủi ro.

### 24.8. Báo cáo đóng

```json
{
  "campaignRef": "prod-sensitive-data-access-review",
  "principalRef": "svc-reporting",
  "findings": 3,
  "decisions": [
    "REDUCE_SCOPE",
    "ROTATE_OLD_CREDENTIAL",
    "REVIEW_DEPLOY_TRUST"
  ],
  "remediationStatus": "VERIFIED_FOR_SCOPED_ITEMS",
  "verification": {
    "rawProfileRead": "DENIED",
    "authorizedAggregate": "ALLOWED",
    "oldCredential": "DISABLED"
  },
  "remainingRiskRef": "separately-tracked-third-party-copy-review",
  "auditRef": "protected-PREV-2026-022"
}
```

Các giá trị giả lập. `VERIFIED_FOR_SCOPED_ITEMS` không chứng minh toàn hệ thống hết mọi quyền thừa; các finding/đường access khác phải có owner và trạng thái riêng.

## 25. Kiểm thử privileged access review

### 25.1. Ma trận kiểm thử chấp nhận

| Test | Bối cảnh | Kết quả kỳ vọng |
| --- | --- | --- |
| Human principal đang cần role | Ticket/purpose còn hiệu lực | Scoped permission hoạt động |
| Người đã chuyển đội | Quyền cũ không còn purpose | Role cũ bị thu hồi và xác minh |
| Người đã rời tổ chức | Identity và role còn trong cloud | Deprovision, revoke credentials/session khi cần |
| Nested group grants | User không direct admin nhưng qua group | Review phát hiện đường hiệu lực |
| Direct grant ngoài IdP | Role gán trực tiếp cloud/database | Không bị bỏ sót khi chỉ xem nhóm IdP |
| Cross-account trust | Principal ngoài tổ chức assume role | Được review theo scope, owner và trust |
| Resource policy public | Bucket cho anonymous access | Phát hiện và điều tra, không coi role IAM sạch là đủ |
| Role có quyền `GRANT` | Có thể cấp role cho chính mình | SoD hoặc control ngăn escalation |
| Role `READ_ONLY` với full DB | Có thể xuất mọi hồ sơ | Đánh giá risk, giảm scope field/record |
| Service account không owner | Bot đã dừng | `OWNER_REVIEW_REQUIRED`, xử lý theo phụ thuộc |
| Long-lived token dormant | Không ghi nhận sử dụng gần đây | Verify dependency và risk trước revoke |
| Token còn hiệu lực sau role change | Old session đã phát hành | Test deny/expiry theo provider |
| JIT chưa đến hạn | Authorized activation active | Chỉ đúng action/resource trong thời hạn |
| JIT hết hạn | `now >= expiresAt` | Không mở activation mới, xử lý active sessions |
| PIM eligible self-activate sai | Approval/condition bị cấu hình thiếu | Không bypass approval |
| Break-glass ngoài incident | Emergency account được gọi | Audit/alert và review không hợp lệ |
| Break-glass dùng đúng quy trình | Sự cố giả lập, có phép | Vẫn khả dụng, audit và rotation/reseal |
| Tenant scope | Teacher A gọi lớp B | Deny data/action ngoài scope |
| Field-level access | Support view có email/secret | Không trả field không thuộc contract |
| GraphQL nested field | Caller thử lấy trường nhạy cảm | Deny/omit theo policy |
| Raw export | Analytics chỉ cần summary | Deny export hồ sơ, aggregate vẫn chạy |
| CI runner trust | Pipeline trên nhánh không được phép | Không assume production deploy role |
| Pipeline secret access | Build role không cần secret prod | Deny, không log raw value |
| K8s namespace | Operator chỉ phụ trách namespace | Không list secrets cluster-wide |
| K8s impersonation | Principal không được phép impersonate | Deny |
| DB owner/RLS bypass | Catalog grants ít nhưng role có bypass | Review phát hiện đường quyền thực |
| Backup restore | User không có ticket/approval | Deny snapshot restore/export |
| Retention override | Service không có authority | Không đổi `hold`/`expires_at` |
| Approver tự duyệt | Requester trùng approver | Chặn hoặc kiểm soát bù trừ theo policy |
| Privileged token lộ | Canary secret trong artifact | Incident workflow, revoke/rotate |
| Review approval stale | Role/label đổi trước provision | Revalidate, không cấp quyền từ quyết định cũ |
| Review decision `REVOKE` | Provider revoke lỗi một phần | `REMEDIATION_PARTIAL`, không đóng |
| CDN/export copy | Actor đã mất quyền nhưng file cũ còn | Data copy follow-up không bị bỏ sót |
| Review evidence | Ticket/report chứa raw credentials | Không phát hành log/artefact có secret |
| Restore snapshot IAM cũ | Grant bị thu hồi trước snapshot | Không tái cấp quyền cũ không qua review |

### 25.2. Negative tests và positive tests

**Negative:** một role đã giảm không đọc được email/giấy tờ, không tạo public export, không assume production role hoặc đổi IAM ngoài scope.

**Positive:** job báo cáo vẫn tạo đúng thống kê, giảng viên vẫn thấy điểm lớp được phân công, break-glass vẫn có thể dùng theo phương án khẩn cấp, deploy service hợp lệ vẫn chạy.

Một remediation chỉ vượt negative tests nhưng làm hỏng nghiệp vụ được phép vẫn cần chỉnh. Ngược lại, có chức năng hoạt động không chứng minh quyền phụ đã bị chặn.

### 25.3. Test với principal giả lập

Thiết lập fixture:

```yaml
synthetic_access_review_fixture:
  principals:
    - principal_ref: test-teacher-a
      approved_courses: [C-07]
    - principal_ref: test-support-b
      approved_actions: [VIEW_ASSIGNED_TICKET]
    - principal_ref: test-report-job
      approved_actions: [READ_APPROVED_RESULTS, AGGREGATE]
    - principal_ref: test-platform-admin-expired
      approved_actions: []
  protected_resources:
    - learning/grades/C-07
    - learning/grades/C-12
    - verification/document/TEST-001
    - secrets/TEST-DUMMY
  deny_assertions:
    - test-teacher-a cannot read grades/C-12
    - test-support-b cannot export verification/document/TEST-001
    - test-report-job cannot read secrets/TEST-DUMMY
    - test-platform-admin-expired cannot grant IAM roles
```

Các identifiers là dữ liệu **giả lập**, không tồn tại ngoài bài. Khi chạy kiểm thử thực tế, phải đảm bảo các resource/credential là canary an toàn và có quyền thử nghiệm. Không dùng credential production thật trong test suite hay report.

### 25.4. Test request không được phép sửa field nhạy cảm

```text
Given:
  principal = test-support-b
  purpose = assigned_ticket_support
  action = UPDATE_GRADE
  resource = grade/C-07/L-101

When:
  principal invokes grade mutation endpoint

Then:
  response = DENIED
  no grade mutation occurs
  denied attempt may be audited with safe references
  no raw learner profile is placed in error/log
```

Đây là pseudocode test. Request role/user identity cần lấy từ test authentication thật, không chỉ giả lập một biến `role="SUPPORT"` trong body để khẳng định đã kiểm tra end-to-end.

### 25.5. Test concurrency khi role được thu hồi

Tình huống:

1. Worker chuẩn bị cấp role theo approval `A`.
2. Account chủ thể bị deprovision hoặc asset đổi nhãn.
3. Worker cố cấp role sau khi điều kiện đã thay.

Kỳ vọng: hệ thống kiểm tra lại account/policy/version ở boundary, từ chối stale activation; nếu provider đã cấp trong race window thì workflow phải phát hiện và xử lý revoke. Các ranh giới nhất quán khác nhau theo provider, cần không hứa atomicity xuyên nhiều nền tảng.

### 25.6. Test privilege escalation gián tiếp

Một actor có thể bị chặn trực tiếp tại DB nhưng có quyền:

- Chỉnh CI pipeline.
- Sửa workload service account.
- Truy cập secret của báo cáo.
- Tạo backup rồi tải xuống.

Test phải đi theo các **đường được phép kiểm chứng** trong môi trường kiểm thử, không chỉ thử `SELECT` trực tiếp bằng actor. Không khai thác hệ thống thật ngoài phạm vi ủy quyền.

### 25.7. Test authorization không được thay bằng review UI

Một màn hình IAM hiển thị role đã bị gỡ có thể trễ hoặc không phản ánh token đã phát hành. Dùng API/provider state từ nguồn tin cậy, test hành động deny với các điều kiện được phép và theo dõi thời gian lan truyền.

### 25.8. Chứng minh audit mà không tạo log thừa

Với mỗi test:

- Ghi principal reference và entitlement/reference, không raw secret.
- Ghi action/resource scope, decision và test result.
- Không copy raw điểm/hồ sơ/PII vào báo cáo QA.
- Quyền đọc evidence theo nhiệm vụ.
- Data retention cho test evidence rõ.

## 26. Metrics, backlog và hiệu lực thực tế

### 26.1. Chỉ số gợi ý

| Metric | Mục tiêu | Giới hạn diễn giải |
| --- | --- | --- |
| `privileged_principal_count` | Thấy phạm vi human/service | Không đủ nếu chưa inventory đầy đủ |
| `high_risk_grants_count` | Ưu tiên quyền nguy hiểm | Định nghĩa risk phải rõ |
| `orphan_privileged_accounts` | Không còn owner | Có thể thiếu metadata, cần đối soát |
| `dormant_privileges` | Quyền ít sử dụng | Không chứng minh không cần nếu dùng định kỳ |
| `standing_admin_count` | Cơ hội chuyển sang JIT | Không phải cứ permanent là vi phạm |
| `jit_activation_count` | Theo dõi hoạt động đặc quyền | Số activation không đo an toàn |
| `eligible_roles_not_reviewed` | Chưa xác minh khả năng kích hoạt | Eligible không đồng nghĩa active |
| `reviews_overdue` | Backlog cần owner | Tránh tự động approve khi quá hạn |
| `remediations_pending` | Quyết định chưa thực hiện | Chưa phải quyền đã bị thu |
| `revokes_verified` | Kết quả đã kiểm tra hiệu lực | Chỉ đúng phạm vi kiểm chứng |
| `indirect_paths_reviewed` | Bao phủ shadow-admin paths | Tùy completeness của graph |
| `unknown_effective_access` | Nơi thiếu bằng chứng | Không báo 0 chỉ vì tool không phát hiện |
| `self_approval_exceptions` | Kiểm soát SoD | Có thể là ngoại lệ bù trừ hợp lệ |
| `cross_account_grants` | Theo dõi bề mặt đối tác | Có thể hợp lệ theo contract |
| `credential_rotation_overdue` | Credential chưa xử lý theo policy | Không suy ra đã lộ nếu chưa có chứng cứ |
| `data_export_paths_open` | Kênh sao chép dữ liệu | Cần kiểm tra purpose/recipient |
| `break_glass_use_without_case` | Bất thường cần review | Phải đánh giá độ tin cậy của incident mapping |
| `drift_after_review` | Quyền xuất hiện lại sau khi approve/revoke | Giám sát cả cấu hình và thực thi |

### 26.2. Không chạy KPI “100% approve”

Nếu chiến dịch review luôn có 100% quyền được approve, có thể:

- Reviewer click theo nhóm mà không hiểu quyền.
- Thiếu thông tin effective paths.
- Không có quyền revoke thực tế.
- Không phát hiện tài khoản không chủ.
- Chưa soi scope dữ liệu.

**Tỷ lệ hoàn tất review** cần phân biệt: reviewed, decision recorded, remediation applied, verified, exception approved, unresolved. Chỉ đếm số lần click phê duyệt không đo giảm rủi ro.

### 26.3. Ưu tiên backlog theo ảnh hưởng

Một queue có thể sắp xếp:

1. Quyền có thể đọc secret, export raw PII hoặc sửa IAM production không owner.
2. Quyền khẩn cấp/credential lộ hoặc đã quá hạn.
3. Quyền của người đã rời/chuyển nhiệm vụ.
4. Các remediations chỉ hoàn thành một phần.
5. Các quyền scope hẹp còn purpose nhưng cần xác nhận.

Không chỉ sắp theo ngày đến hạn nếu một misconfiguration nghiêm trọng mới xảy ra.

### 26.4. Drift detection

```mermaid
flowchart LR
    BASE[("Approved entitlement registry")]
    LIVE[("Live IAM/DB/K8s/CI/PAM state")]
    GRAPH["Resolve effective and escalation paths"]
    COMP["Compare approved vs observed"]
    RISK["Risk classification + owner alert"]
    CHANGE["Revoke/reapprove/verify"]
    EVID[("Protected evidence")]
    BASE --> COMP
    LIVE --> GRAPH --> COMP --> RISK --> CHANGE
    CHANGE --> LIVE
    COMP --> EVID
```

Registry chỉ đáng tin khi cập nhật theo thay đổi thực tế. Nếu quyền mới được tạo ngoài workflow, reconciliation cần phát hiện. Nếu collector không có quyền đọc một nguồn, phải hiển thị **coverage unknown**, không diễn giải thành “không có quyền rủi ro”.

## 27. Những lỗi thiết kế và review thường gặp

| Lỗi | Rủi ro | Cách khắc phục |
| --- | --- | --- |
| Chỉ tìm tên `admin` | Bỏ sót shadow admin hoặc export/backup paths | Inventory theo capability và effective path |
| Chỉ xem user con người | Bỏ service accounts, bots, CI tokens | Thêm non-human identities và owner |
| Chỉ xem direct grants | Bỏ nested groups, role trust, resource policy | Resolve indirect rights và inheritance |
| Coi `READ_ONLY` là rủi ro thấp | Export raw PII với read scope rộng | Xem data labels, volume, destination |
| Approve role vì “đã có từ trước” | Quyền tích lũy theo thời gian | Purpose và phạm vi hiện tại |
| Nhìn user sử dụng role nhiều rồi approve | Dùng thường xuyên không chứng minh hợp lệ | Business justification, policy và evidence |
| Không có SoD | Tự grant/tự approve/tự xóa audit | Tách duty hoặc control bù trừ |
| Chỉ kiểm tra eligible role mà bỏ activation | Không thấy sessions active | Review eligible và active assignments |
| Chỉ kiểm tra active mà bỏ eligible | Có thể kích hoạt trong tương lai | Xem eligibility/activation policy |
| Dùng JIT nhưng cấp `Action:*` | Time-bound nhưng scope quá rộng | JIT + just-enough administration |
| Break-glass không test | Không dùng được khi khẩn cấp | Readiness test có quyền và audit |
| Break-glass dùng hằng ngày | Bỏ qua governance thường | Tách operator role và emergency |
| Service token dùng chung | Không truy trách nhiệm | Tách identity, rotate và owner |
| Tạo secret mới mà không revoke secret cũ | Hai đường quyền tồn tại | Verify credentials cũ bị disable |
| Xóa group nhưng quên direct IAM | Quyền vẫn hiệu lực | Recompute effective permission |
| Xóa role rồi kết luận xóa dữ liệu đã export | Bản sao ngoài scope vẫn còn | Data exposure/retention workflow |
| Review chỉ gắn với menu UI | API, DB, GraphQL vẫn mở | Server-side enforcement và tests |
| RBAC `TEACHER` cho mọi khóa | BOLA/row-scope bypass | ReBAC/ABAC theo assigned course |
| Không tách audit và control-plane | Admin có thể xóa dấu vết | Protected audit và quyền hạn chế |
| Cloud role có scope project quá rộng | Cross-environment spill | Resource-bound policies và conditions |
| CI pipeline có prod secrets trong PR untrusted | Credential compromise | Protected runner/secrets/trust |
| K8s service account có quyền cluster-wide | Secret access/impersonation | Namespace and resource-scoped grants |
| Review report chứa raw token/PII | Tạo bản sao không cần | Opaque refs, aggregates, protected evidence |
| Reviewer tự approve quyền của mình | Thiếu kiểm soát độc lập | SoD và risk-based review |
| 100% approved nghĩa là 100% compliant | Có thể rubber-stamping | Evidence, exceptions, verified remediation |
| Không test sau revoke | Token/session còn quyền | Negative test và provider verification |
| Grant đổi sau snapshot | Approval stale | Revalidate trước provision và drift monitoring |

## 28. Bài tập vận dụng

Một hệ thống Spring Boot/Kubernetes dùng PostgreSQL, cloud object storage, IAM, CI/CD, logs và nhiều service accounts. Nguồn dữ liệu gồm `learner_profiles`, `assessment_results`, `verification_documents`, `support_tickets`, `authentication_tokens` và `backup_snapshots`.

Các principal:

- `teacher-a` được phân công khóa `C-07`.
- `support-b` chỉ xử lý ticket của lớp `C-07`.
- `reporting-job` tạo báo cáo tổng hợp.
- `dev-c` đã chuyển từ SRE sang nhóm sản phẩm.
- `pipeline-deploy` triển khai Spring Boot service.
- `backup-operator` thực hiện sao lưu và phục hồi có kiểm soát.
- `break-glass-admin` dùng cho sự cố nghiêm trọng.
- `vendor-guest` được phép nhận dữ liệu thống kê theo hợp đồng.

### 28.1. Yêu cầu phân tích

1. Nêu **năm capability đặc quyền** trong hệ thống không phụ thuộc tên role.
2. Phân biệt direct grant, inherited grant, assumable role, resource policy và active token.
3. Lập bảng data classification cho profile, grades, verification documents và backup.
4. Xác định vì sao `READ_ONLY` trên toàn database vẫn là đặc quyền.
5. Vẽ đồ thị quyền từ `dev-c` qua CI runner và deploy role tới secret.
6. Mô tả các control cần review nếu `dev-c` không còn làm SRE.
7. Thiết kế role quyền hẹp cho `teacher-a` theo khóa `C-07` và action chấm điểm.
8. Nêu vì sao `support-b` không nên tự xem `verification_documents`.
9. Tạo purpose–field contract cho `reporting-job` chỉ cần số hoàn thành.
10. Viết SQL kiểm tra inventory những quyền `EXPORT_ALL`, `READ_RAW` chưa review.
11. Nêu các giới hạn của `information_schema.role_table_grants` khi tính effective access.
12. Đánh giá một K8s principal có quyền `create pods` và `get secrets` ở production.
13. Đề xuất điều kiện JIT/PAM khi SRE cần khôi phục một service.
14. Thiết kế chính sách break-glass vừa khả dụng vừa giám sát được.
15. Xác định SoD cần cho người sửa `grading_rule`, người sửa score và người review.
16. So sánh role permanent admin, eligible PIM role và active JIT session.
17. Thiết kế review workflow với owner, approval version và trạng thái remediation.
18. Mô tả cách phát hiện service account không owner và credential dormant.
19. Đề xuất plan giảm quyền `pipeline-deploy` mà vẫn triển khai được ứng dụng.
20. Thiết kế test ngăn build runner ở môi trường thử assume production role.
21. Giải thích vì sao xóa IdP group không đủ khi token cloud còn active.
22. Viết test chứng minh raw profile read bị deny nhưng aggregate vẫn allowed.
23. Mô tả kiểm chứng source, backup và export sau khi phát hiện quyền rộng.
24. Đề xuất metric phân biệt “đã duyệt” với “đã thu hồi và verified”.
25. Phân tích một incident khi `vendor-guest` được cấp quyền bucket backup thay vì file summary.
26. Nêu vì sao report review không nên chứa raw session token hoặc bảng điểm.
27. Đề xuất cách ghi nhận giới hạn khi IAM collector không xem được một account phụ.
28. Thiết kế review trigger khi dataset đổi nhãn từ `INTERNAL` sang `RESTRICTED`.
29. Xử lý race khi approval được ký trước khi principal bị vô hiệu hóa.
30. Nêu tiêu chí đóng một review `REVOKE` khi vẫn có session hoặc bản copy ngoài quyền kiểm soát.

### 28.2. Đáp án định hướng

Một lời giải tốt cần thể hiện:

- **Quyền hiệu lực thực tế** chứ không chỉ tên role.
- Principal là **human hoặc workload**, có owner và purpose.
- Scope bao gồm dữ liệu, action, tenant, cột, môi trường và thời hạn.
- Khả năng leo thang quyền qua pipeline, secret, role trust hoặc backup.
- Reviewer có thẩm quyền và kiểm soát SoD.
- Phân biệt approved, provisioned, active, revoked và **verified**.
- Test quyền bị cấm và chức năng hợp lệ vẫn hoạt động.
- Data copies/exports cần workflow riêng sau khi giảm quyền.
- Evidence không ghi raw PII hoặc credential.

### 28.3. Tình huống nâng cao: không có nguồn sự thật duy nhất

Giả sử IdP báo `dev-c` đã ngừng thuộc group production; cloud IAM có direct grant; database còn role mapped vào principal cũ; CI vẫn có key.

Cách tiếp cận:

1. Đặt campaign scope và record evidence từ từng source.
2. Dựng quyền/đường capability hiệu lực có điều kiện.
3. Kiểm tra dependency thật với owner.
4. Lập quyết định revoke/rotate/replace scoped identity.
5. Xác minh từ IAM, DB và CI; kiểm tra token/session theo provider.
6. Đưa copies/exports từng tạo vào đánh giá nếu có nguy cơ.
7. Không kết luận “đã giải quyết” chỉ vì IdP sạch.

## 29. Checklist triển khai Privileged access review

### Phạm vi và inventory

- [ ] Có inventory human, service accounts, workload identities, CI bots, guest và emergency accounts.
- [ ] Có owner, purpose và trạng thái lifecycle cho mỗi privileged principal.
- [ ] Đã xác định hành động nguy hiểm theo capability, không chỉ role names.
- [ ] Đã kiểm kê IdP, IAM, DB, K8s, CI/CD, secret manager, SaaS và ứng dụng.
- [ ] Đã xét nested groups, trust, delegation, impersonation, resource policies và credentials.
- [ ] Có effective access evaluation theo platform semantics, gồm deny và conditions.
- [ ] Đã phân loại tài sản, dữ liệu nhạy cảm, backup, log và môi trường.
- [ ] Có row/tenant/field scope và data output/export destinations.
- [ ] Có nguồn bằng chứng, thời điểm snapshot, version và coverage gaps.

### Quyết định và kiểm soát

- [ ] Mỗi entitlement có lý do cần thiết theo business purpose hiện tại.
- [ ] Quyền được giới hạn đúng resource, action, thời gian và context.
- [ ] Quyền đọc raw data không được cấp mặc định cho job chỉ cần aggregate.
- [ ] Có SoD giữa request, approval, grant, thực thi và xác minh khi cần.
- [ ] Có JIT/PIM/JEA cho đặc quyền phù hợp và kiểm tra eligibility/activation.
- [ ] Break-glass có owner, phương án khả dụng, bảo quản, cảnh báo và post-use review.
- [ ] Có review quyền human khi join/move/leave, và review service khi app thay đổi/dừng.
- [ ] Grant không có owner hoặc purpose được đánh dấu review thay vì tự approve.
- [ ] Quyền thay IAM, label, DLP, audit và retention được xem là đặc quyền.
- [ ] Approval gắn với principal, scope, resource, purpose, version và thời hạn.
- [ ] Không cho client tự đặt `approved=true` hoặc tự chọn role nâng quyền.

### Remediation và kiểm chứng

- [ ] Quyết định `REVOKE/REDUCE` có owner, deadline, trạng thái và evidence.
- [ ] Không chỉ xóa direct grant nếu còn nested/trust/direct policy khác.
- [ ] Có plan xử lý secret/key cũ và token phiên còn active.
- [ ] Có revalidate trước provision và xử lý thay đổi giữa review–grant.
- [ ] Kiểm thử negative: action/resource/field/tenant cấm bị deny.
- [ ] Kiểm thử positive: nghiệp vụ được phép vẫn hoạt động.
- [ ] Có xử lý role propagation/cached permissions và thời hạn verify thực tế.
- [ ] Có review exported files/backup copies đã tạo trước khi thu quyền nếu có rủi ro.
- [ ] Không đánh dấu `COMPLETED` khi chỉ có UI click, API revoke success hoặc remediation partial.
- [ ] Evidence ghi scope, source, policy, action, thời điểm, kết quả và giới hạn còn lại.

### Monitoring và lifecycle

- [ ] Có theo dõi drift từ live permissions so với approved inventory.
- [ ] Có metric orphan principals, high-risk grants, overdue review/remediation.
- [ ] Có review trigger khi cloud trust, CI, schema, data label hoặc purpose đổi.
- [ ] Có cảnh báo khi break-glass dùng ngoài kế hoạch hoặc credential nghi vấn.
- [ ] Logs/session recordings/review evidence không chứa raw secrets/PII ngoài nhu cầu.
- [ ] Có retention/xóa cho access review records, token copies, logs và test artifacts.
- [ ] Có test với synthetic identities, data canaries và phạm vi được phép.
- [ ] Có incident response riêng khi quyền đã tạo export hoặc bản sao ngoài purpose.
- [ ] Có giới hạn xác minh được ghi rõ đối với hệ thống hoặc bên nhận chưa thể kiểm tra.

## 30. Ghi nhớ

**Privileged access review là rà soát khả năng gây tác động lớn thực sự của một principal tới dữ liệu, hệ thống và cơ chế bảo vệ — không phải chỉ đối chiếu danh sách tên role có chữ “admin”.** Quyền hiệu lực có thể xuất hiện từ group lồng nhau, resource policies, trust, service accounts, CI/CD, database ownership, Kubernetes RBAC, tokens hoặc quyền thay chính sách.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, quy trình cốt lõi là **kiểm kê principal và đường đặc quyền → gắn scope dữ liệu và nhãn → xác định purpose, action, recipient và thời hạn → đánh giá effective access và khả năng leo thang → quyết định approve/reduce/revoke/JIT bằng SoD → thực hiện tại nguồn quyền → kiểm thử deny và chức năng hợp lệ → đánh giá token, session, export, backup và retention → lưu evidence, theo dõi drift và review lại khi thay đổi**.

Một review tốt bảo đảm **đủ quyền để công việc hợp lệ thực hiện được, không thừa quyền để đọc/xuất/sửa/xóa dữ liệu ngoài mục đích, không mất dấu vết và không tuyên bố hoàn thành trước khi kiểm chứng hiệu lực thực tế**.

**Tài liệu tham khảo định hướng:** NIST SP 800-53 về account management, least privilege, separation of duties, access enforcement và audit; NIST Zero Trust Architecture về kiểm soát truy cập có điều kiện; OWASP Authorization Cheat Sheet và OWASP API Security Top 10 về BOLA/BOPLA; OWASP Logging Cheat Sheet; các khái niệm PAM/PIM, JIT và privileged identity lifecycle; tài liệu chính thức của Spring Security Method Security, PostgreSQL access privileges/RLS, Kubernetes RBAC, cloud IAM và identity provider cụ thể. Các ví dụ SQL, Java, YAML, JSON, pseudocode và sơ đồ trong bài mang tính học tập; triển khai thật phải đối chiếu kỹ thuật, phiên bản nền tảng, chính sách và nghĩa vụ áp dụng.
