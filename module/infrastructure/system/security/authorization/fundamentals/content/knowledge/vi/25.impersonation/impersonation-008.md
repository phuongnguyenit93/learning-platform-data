# Audit actor và subject: ghi đúng người thao tác khi Impersonation

Trong một hệ thống SaaS, nhân viên hỗ trợ **U-S01** được phép mở phiên hỗ trợ để thao tác thay mặt khách hàng **U-C17**, nhằm tìm nguyên nhân tài liệu không hiển thị. Nếu hệ thống ghi audit chỉ với **userId=U-C17** vì giao diện đang ở chế độ “đăng nhập như khách hàng”, người điều tra có thể kết luận sai rằng khách hàng tự sửa tài liệu. Ngược lại, nếu chỉ ghi **actor=U-S01**, audit không cho biết nhân viên hỗ trợ đã hành động dưới ngữ cảnh quyền của khách hàng nào, trên tenant nào và theo phiên hỗ trợ nào.

**Audit actor và subject trong impersonation** là việc thu thập và liên kết bằng chứng đáng tin về **người/chủ thể thật sự thực hiện hành động** (**actor**), **chủ thể đang được đại diện** (**effective subject**), **quyền được sử dụng**, **phạm vi tenant/tài nguyên** và **kết quả thực thi**. Không được đồng nhất hai danh tính hay thay actor thật bằng subject giả lập trong audit.

**Nguyên tắc cốt lõi:** Impersonation **không biến người hỗ trợ thành khách hàng thật**, và không tự trao toàn bộ quyền của khách hàng cho người hỗ trợ. Mỗi request phải được xác thực, kiểm tra quyền trong ngữ cảnh impersonation và thực thi tại server. Audit phải phân biệt **yêu cầu**, **quyết định phân quyền** và **thay đổi dữ liệu đã commit**. Một sự kiện audit chỉ là bằng chứng hệ thống ghi nhận, **không tự là permission**.

Bài thuộc chương **Impersonation** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, áp dụng mô hình **subject – action – resource – context**, RBAC/ABAC, quyền cấp đối tượng và tenant, bảo vệ PEP/PDP/PIP/PAP, quản lý policy, kiểm toán và kiểm thử truy cập trái phép. Tất cả mã và ID trong bài là ví dụ minh họa, không mô tả một hệ thống đang vận hành.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **real actor**, **authenticated principal**, **effective subject**, **target account**, **human identity**, **executor workload** và người chấp thuận phiên.
2. Hiểu vì sao chỉ ghi một trường **userId** làm audit mơ hồ khi có impersonation, delegation và on-behalf-of (OBO).
3. Thiết kế audit cho **start, approve, use, deny, end, revoke, expire** và trường hợp phiên bị chiếm dụng.
4. Liên kết **actor – subject – impersonation session – tenant – resource – action – policy decision – execution outcome** bằng ID và phiên bản tin cậy.
5. Không cho client tự đặt **actorId**, **effectiveSubjectId**, **reason**, **approvedBy** hoặc **tenantId** để hợp thức hóa hành động.
6. Hiểu các mô hình quyết định quyền **actor-only, subject-only, policy riêng, intersection và constrained delegation**, và vì sao subject-only không an toàn khi dùng vô điều kiện.
7. Áp dụng audit có cấu trúc tại API, GraphQL, service-to-service, worker, cache, export và webhook.
8. Xây dựng bảng dữ liệu, transactional outbox, kiểm soát đọc audit, bảo vệ toàn vẹn và tránh log secret.
9. Tổ chức kiểm thử self-approval, khác tenant, thao tác sau revoke, race/TOCTOU và audit không khớp dữ liệu thực.
10. Dùng audit để điều tra mà không suy đoán actor thực chỉ từ IP, email, giao diện hoặc timestamp.

## 2. Các thuật ngữ không được đánh đồng

| Thuật ngữ | Ví dụ | Ý nghĩa |
|---|---|---|
| **Real actor** | U-S01 | Người thực sự đang thực hiện thao tác; nếu có impersonation, vẫn là U-S01 |
| **Authenticated principal** | U-S01 | Principal được xác thực ở entry point bằng session/token đáng tin |
| **Actor human identity** | H-S01 | Con người gắn với actor, dùng khi cần SoD và tài khoản phụ |
| **Effective subject** | U-C17 | Principal mà phiên đang đại diện cho một số thao tác |
| **Target account** | U-C17 | Tài khoản được chọn để hỗ trợ; chưa có nghĩa phiên đã được cấp phép |
| **Impersonation session** | IMP-701 | Bản ghi ủy quyền/phiên act-as cụ thể có scope, trạng thái, thời hạn |
| **Approver** | U-A09 | Người chấp thuận phiên nếu chính sách đòi approval |
| **Verified tenant** | T-ALPHA | Tenant được server xác minh cho hành động |
| **Resource owner** | U-C17 hoặc người khác | Quan hệ sở hữu của đối tượng, không mặc định bằng subject |
| **Executor workload** | W-3 | Service/worker thực thi job; không phải human actor lúc khởi tạo |
| **Delegator** | Chủ thể ủy quyền | Có thể tồn tại trong delegation; không đồng nhất với effective subject |
| **Requester** | U-S01 | Người gửi đề nghị mở phiên hoặc tạo job; có thể khác executor |

Ví dụ một yêu cầu hỗ trợ:

~~~text
Authenticated principal = U-S01
Real actor             = U-S01 (human H-S01)
Effective subject      = U-C17
Impersonation session  = IMP-701
Verified tenant        = T-ALPHA
Action                 = document:read
Resource               = D-101
Policy source          = support-impersonation-policy v7
~~~

Một audit event đúng **cần giữ cả U-S01 và U-C17** với tên trường khác nhau. Nếu không có impersonation, có thể **realActorId == effectiveSubjectId** hoặc không dùng effectiveSubjectId; schema phải thể hiện rõ ngữ nghĩa chứ không được tự suy từ việc trường bị thiếu.

### 2.1. “Subject” trong quyết định phân quyền không luôn là effective subject

Trong mô hình tổng quát, **subject** là chủ thể mà policy đánh giá. Khi impersonation, quyết định thường cần **cặp actor thật + effective subject**, cùng session và các giới hạn. Một implementation có thể biểu diễn chúng trong object **composite subject** thay vì lặng lẽ thay subject bằng user khách hàng.

Ví dụ:

~~~text
subject = {
  actor: U-S01,
  effectiveUser: U-C17,
  impersonationSessionId: IMP-701,
  actorAssurance: step-up-verified
}
action = document:read
resource = Document D-101
context = {
  tenant: T-ALPHA,
  purpose: support-case-901,
  policyVersion: v7
}
~~~

Policy có thể yêu cầu actor được hỗ trợ ở tenant và subject được phép xem D-101; sau đó còn giới hạn các action được phép trong IMP-701.

### 2.2. “Ai thực sự làm?” khác “Quyền của ai được xét?”

Trong một mô hình hỗ trợ, actor có thể làm những thao tác đọc hạn chế **dựa trên quyền của target**. Điều đó không có nghĩa actor mang danh tính target hoặc được ghi vào **createdBy/approvedBy** như thể target tự làm. Với thao tác ghi, domain model có thể cần trường riêng **performedByActorId** và **onBehalfOfSubjectId**; quy tắc kế toán/SoD phải được định nghĩa rõ.

### 2.3. Impersonation khác login bằng mật khẩu khách hàng

Một quy trình impersonation hợp lệ cần phiên được cấp phép và ghi vết. **Không yêu cầu khách hàng tiết lộ mật khẩu hoặc token**, không âm thầm thay browser session bằng credential khách hàng. Nếu người hỗ trợ biết mật khẩu khách hàng và đăng nhập trực tiếp, log AuthN thường chỉ thấy khách hàng, khiến việc quy trách nhiệm khó khăn và phá vỡ mô hình kiểm soát.

## 3. Tình huống ví dụ trong SaaS đa tenant

SaaS quản lý tài liệu có hai tenant:

| Principal | Role/quan hệ | Tenant |
|---|---|---|
| **U-S01 / H-S01** | SupportAgent có quyền hỗ trợ hạn chế | Phạm vi được phê duyệt, không có quyền global mặc định |
| **U-C17 / H-C17** | ProjectEditor, chủ hồ sơ cần hỗ trợ | T-ALPHA/P-10 |
| **U-C29 / H-C29** | ProjectViewer | T-ALPHA/P-20 |
| **U-C70 / H-C70** | TenantAdmin | T-BETA |
| **U-A09 / H-A09** | SupportApprover | Phạm vi chấp thuận phiên hỗ trợ |
| **W-3** | SupportJobWorker | Chỉ xử lý job hợp lệ |

Tài liệu:

| ID | Tenant | Project | Owner | Classification |
|---|---|---|---|---|
| D-101 | T-ALPHA | P-10 | U-C17 | internal |
| D-102 | T-ALPHA | P-20 | U-C29 | confidential |
| D-201 | T-BETA | P-90 | U-C70 | internal |

Phiên **IMP-701**:

~~~json
{
  "sessionId": "IMP-701",
  "actorUserId": "U-S01",
  "effectiveSubjectId": "U-C17",
  "verifiedTenantId": "T-ALPHA",
  "supportCaseId": "CASE-901",
  "allowedActions": ["document:read", "ui:inspect"],
  "resourceScope": { "projectId": "P-10" },
  "status": "active",
  "expiresAt": "2026-12-01T11:00:00Z",
  "policyVersion": "v7"
}
~~~

Các hành động:

| Request trong IMP-701 | Kỳ vọng | Dấu vết phải có |
|---|---|---|
| U-S01 xem D-101 | Có thể Permit | Actor U-S01, subject U-C17, action read, D-101, session IMP-701 |
| U-S01 sửa D-101 | Deny vì scope chỉ read/inspect | Deny không có UPDATE, reason ACTION_NOT_ALLOWED |
| U-S01 xem D-102 | Deny vì khác project/object scope | Không trả metadata D-102 nếu ngoài quyền |
| U-S01 xem D-201 | Deny cross-tenant | Source tenant và resource tenant đối chiếu tại server |
| U-S01 dùng IMP-701 sau expiry | Deny | EXPIRED với thời gian trusted |
| U-S01 bắt đầu phiên khác cho U-C70 khi chưa được cấp | Deny | Không tạo session active |
| W-3 xử lý job sau khi IMP-701 bị revoke | Không dùng cached Permit | Job, real requester, workload, session version, outcome |

**Được hỗ trợ U-C17** không có nghĩa được nhìn mọi tài liệu mà tenant T-ALPHA sở hữu. Object gate, field policy, trạng thái tài liệu và giới hạn hành động vẫn còn hiệu lực.

## 4. Vì sao audit chỉ ghi userId là sai?

Giả sử API trả:

~~~json
{
  "action": "document:update",
  "userId": "U-C17",
  "resourceId": "D-101",
  "result": "success"
}
~~~

Bản ghi này **không cho biết**:

- U-C17 có thực sự đăng nhập không?
- Có một agent nào impersonate U-C17?
- Session impersonation được cấp bởi ai, vì lý do nào?
- Quyền thao tác là quyền trực tiếp, quyền support hay một delegation?
- Quyết định chính sách nào được sử dụng?
- UPDATE có commit hay chỉ API trả HTTP 200?
- Tenant của resource có được xác minh không?

Nếu từ đó suy “khách hàng tự sửa D-101”, audit đang dẫn tới **quy trách nhiệm sai**.

Một schema cải thiện:

~~~json
{
  "actorUserId": "U-S01",
  "actorHumanId": "H-S01",
  "effectiveSubjectId": "U-C17",
  "impersonationSessionId": "IMP-701",
  "verifiedTenantId": "T-ALPHA",
  "action": "document:read",
  "resourceType": "Document",
  "resourceId": "D-101",
  "authorizationEffect": "Permit",
  "enforcementOutcome": "DATA_RETURNED"
}
~~~

Đây mới là **mô hình minh họa**. Với thao tác dữ liệu nhạy cảm, cần thêm policy/identity version, request/decision ID và chứng cứ session.

### 4.1. Không dùng subject làm khóa chính của việc quy trách nhiệm

Một audit search theo subject=U-C17 có thể liệt kê hoạt động thực hiện **bởi chính U-C17** lẫn **bởi các agent nhân danh U-C17**. API điều tra nên cho lọc riêng:

- Hoạt động **performedByActorId=U-S01**.
- Hoạt động **effectiveSubjectId=U-C17**.
- Hoạt động **underImpersonationSessionId=IMP-701**.
- Những hành động actor và subject khác nhau.
- Những thay đổi domain đã commit khác với request bị chặn.

### 4.2. “Hành động thay mặt” không được làm giả lịch sử người tạo

Một API nghiệp vụ có thể lưu **lastModifiedBy=U-C17** theo thiết kế lịch sử trước đó. Khi hỗ trợ bắt đầu impersonation, không nên âm thầm ghi như khách hàng tự sửa. Nên bổ sung **lastModifiedByActorId**, **onBehalfOfSubjectId**, audit correlation hoặc actor context tương đương. Quy định chính xác phụ thuộc domain, nhưng **dữ liệu chứng cứ không được đánh mất actor thật**.

## 5. Bộ câu hỏi kiểm toán cần trả lời

Một hệ thống có impersonation cần trả lời được các câu hỏi:

1. **Ai đã đề nghị** mở phiên, có phải principal đã AuthN?
2. **Ai phê duyệt** nếu chính sách yêu cầu, phê duyệt scope nào?
3. **Phiên impersonation nào** được mở, trạng thái và version ở thời điểm sử dụng?
4. **Vì sao cần hỗ trợ**? Có supportCaseId, mục đích và thời hạn hợp lệ không?
5. **Người thật đã thao tác** là ai, có impersonation/alternate account không?
6. **Effective subject** là ai, target có thuộc đúng tenant/đối tượng cần hỗ trợ không?
7. **Action/resource** thật được yêu cầu và thực thi là gì?
8. **PDP/PEP quyết định** Permit/Deny/Indeterminate dựa trên policy version nào?
9. **Điều kiện actor và subject** nào được áp dụng, có explicit Deny/SoD không?
10. **Có side effect thực**? DB, job, email, export, file, provider call đã xảy ra không?
11. **Phiên có bị revoke/expire** trước thao tác không? Revoke đã đến mọi PEP chưa?
12. **Actor có làm chéo tenant** hoặc vượt action/field được cấp không?
13. **Token/header có đáng tin** hay chỉ là client khai actor/subject?
14. **Audit có còn toàn vẹn**, có missing events, duplicate, out-of-order không?
15. **Người xem audit** có quyền xem danh tính/case/data nhạy cảm không?

Không nên kết luận “Permit nghĩa là đã sửa dữ liệu”; cần đối soát **authorization decision** với **enforcement outcome**.

## 6. Vòng đời impersonation và các sự kiện audit

Một phiên thường có giai đoạn đề nghị, chấp thuận, mở, dùng, kết thúc hoặc bị thu hồi.

| Sự kiện audit | Thời điểm | Nội dung tối thiểu |
|---|---|---|
| **ImpersonationRequested** | Actor đề nghị act-as | Actor, target, tenant selector, support case, scope đề nghị |
| **ImpersonationStartDenied** | Không thể mở phiên | Effect/reason, actor thật, no session active |
| **ImpersonationApproved** | Approver độc lập phê duyệt nếu bắt buộc | Approver, scope/revision, policy version |
| **ImpersonationStarted** | Session active đã commit | Actor, subject, tenant, allowed actions, expiry, session version |
| **ImpersonationUseEvaluated** | PEP/PDP xét action | Session ID, action/resource, decision và policy context |
| **ImpersonationUseDenied** | Request bị chặn | Reason, action/resource, no side effect |
| **ImpersonationActionCommitted** | Hành động ghi đã commit | Actor/subject, transaction, before/after version |
| **ImpersonationDataReturned** | Dữ liệu thực được trả theo hợp đồng | Resource/field set, response scope, không log nội dung |
| **ImpersonationJobSubmitted** | Job được enqueue | Requester, executor job context, chưa phải executed |
| **ImpersonationEnded** | Actor kết thúc phiên | Kết thúc có thẩm quyền, session version |
| **ImpersonationRevoked** | Admin/security/target thu hồi theo policy | Real actor thực hiện revoke, reason, hiệu lực |
| **ImpersonationExpired** | Đã quá deadline | Trạng thái suy từ thời gian, scheduler event là tùy chọn |
| **ImpersonationSuspended** | Khóa tạm thời | Scope, actor, reason, version |
| **ImpersonationSessionAnomaly** | Phát hiện truy cập đáng ngờ | Tín hiệu, correlation, không tự kết luận tấn công |

Tên event tùy convention; cần đảm bảo **semantics rõ và có phiên bản schema**. Event **Started** chỉ được dùng sau khi session active được lưu. Event **UseEvaluated Permit** không đồng nghĩa với **ActionCommitted**. Sự kiện **Expired** không bắt buộc phải có scheduler; PEP phải Deny ngay theo expiresAt dù chưa có job dọn dẹp.

### 6.1. Sơ đồ trạng thái

~~~mermaid
stateDiagram-v2
    [*] --> Requested: Agent xin mở phiên
    Requested --> PendingApproval: Nếu yêu cầu reviewer
    Requested --> Active: Policy cho phép trực tiếp
    PendingApproval --> Active: Approval hợp lệ + server commit
    Requested --> Denied: Thiếu quyền
    PendingApproval --> Denied: Reviewer từ chối
    Active --> Active: Request được quyết định/ghi audit
    Active --> Suspended: Security tạm khóa
    Suspended --> Active: Resume có thẩm quyền
    Active --> Ended: Agent kết thúc
    Active --> Revoked: Revoke khẩn
    Active --> Expired: Trusted time >= expiresAt
    Suspended --> Revoked: Revoke
    Suspended --> Expired: Hết hạn
    Denied --> [*]
    Ended --> [*]
    Revoked --> [*]
    Expired --> [*]
~~~

**Active** là điều kiện cần để xét quyền khi request tới, không phải lời hứa mọi action sẽ được Permit. **Ended/Revoked/Expired** phải làm vô hiệu hóa khả năng dùng session theo hợp đồng, kể cả nếu frontend chưa cập nhật.

### 6.2. Thay scope sau khi approve

Nếu agent yêu cầu ban đầu chỉ **read**, không được nâng lên **delete** bằng sửa body hoặc record đã active mà giữ approval cũ. Thay đổi đáng kể phải tạo **revision/scope digest mới** và được đánh giá lại. Audit ghi old/new version và actor duyệt thay đổi, không UPDATE đè sự kiện lịch sử.

## 7. Trình tự: chứng cứ từ lúc mở phiên đến hành động

~~~mermaid
sequenceDiagram
    participant A as Support agent U-S01
    participant UI as Support UI
    participant API as API / PEP
    participant IAM as IAM + Impersonation Store
    participant PDP as PDP
    participant DB as Resource Database
    participant O as Audit Outbox
    participant T as Target User U-C17

    A->>UI: Chọn case/target và xin act-as
    UI->>API: Start impersonation request
    API->>IAM: AuthN actor, verify target/tenant/session conditions
    API->>PDP: Check impersonation:start
    PDP-->>API: Permit hoặc Deny/Indeterminate
    alt Permit + approval/consent hoàn tất
      API->>IAM: Transaction tạo IMP-701 active
      IAM->>O: ImpersonationStarted
      API-->>UI: Session reference có scope/thời hạn
      A->>API: GET Document D-101 với session
      API->>IAM: Resolve actor + effective subject + session
      API->>PDP: Check support session + document:read
      PDP-->>API: Permit
      API->>DB: Read visibility/field-scoped D-101
      DB-->>API: Dữ liệu được phép
      API-->>UI: Response đã lọc
      API->>O: DataReturned/decision audit theo contract
    else Không đủ điều kiện
      API-->>UI: Block, không có session usable
    end
    T->>API: Yêu cầu revoke (nếu policy cho phép)
    API->>IAM: Revoke IMP-701 + version
    IAM->>O: ImpersonationRevoked
~~~

Sơ đồ giản lược: **DataReturned** phải phản ánh dữ liệu thực được phát hành, không chỉ khi PDP trả Permit. Một số hệ thống dùng audit request bắt buộc trước khi trả dữ liệu; khi đó phải có cơ chế ghi bền vững/ghi nhận trạng thái trả dữ liệu phù hợp, không suy từ event thời điểm trước rằng client đã nhận thành công.

## 8. Chính sách impersonation: actor và effective subject cùng tham gia

Bảo vệ impersonation đòi ít nhất hai quyết định:

1. **Có được mở phiên act-as với target này không?**
2. **Trong phiên đó, có được thực hiện action trên resource cụ thể không?**

### 8.1. Chính sách mở phiên

Một policy ví dụ:

~~~text
PERMIT impersonation:start IF
  actor authenticated and enabled
  AND actor has support:impersonate in verified tenant/support scope
  AND actor passed required step-up authentication
  AND target exists and is eligible for support in tenant
  AND support case is valid, assigned to actor and in scope
  AND requested allowedActions are within approved support policy
  AND purpose/consent/approval requirements are satisfied
  AND requested expiry <= maximum session duration
  AND no explicit Deny applies
ELSE DO NOT PERMIT
~~~

Nếu target là **GlobalAdmin**, **security operator**, **billing owner** hoặc tài khoản chứa dữ liệu đặc biệt, có thể cấm impersonation hoặc cần cơ chế khác có giám sát. Không có chính sách “SupportAgent được act-as mọi user” mặc định.

### 8.2. Chính sách sử dụng phiên

~~~text
PERMIT impersonation:use IF
  authenticated actor matches session.actorUserId
  AND session is active, not expired/revoked
  AND session effectiveSubject/tenant match verified context
  AND action/resource/field are within session scope
  AND actor still meets support eligibility and case assignment
  AND represented subject/object permissions meet configured model
  AND resource tenant/owner/status/classification pass policy
  AND no SoD, privileged-action or explicit Deny blocks operation
  AND policy and attributes meet freshness requirements
ELSE DO NOT PERMIT
~~~

Đừng chỉ kiểm tra **sessionId tồn tại**. Session phải thuộc đúng actor, target, tenant, action và trạng thái; ID bị đoán/lộ không được trở thành bearer quyền không giới hạn.

### 8.3. Các mô hình quyền có thể chọn

| Mô hình | Ý nghĩa | Cảnh báo |
|---|---|---|
| **Actor permission riêng** | Support có tập action cố định, object scoping rõ | Không coi quyền target là quyền support |
| **Constrained intersection** | Chỉ Permit khi actor/session và quyền effective subject đều cho phép | Cần định nghĩa cách xử lý Deny, field, object và context |
| **Delegated capabilities** | Session có capability được cấp cho task/scope | Capability phải ràng buộc actor, target, tenant, expiry, revoke |
| **Subject-only (không giới hạn)** | Dùng toàn bộ quyền target cho support | Thường nguy hiểm, có thể lạm dụng đặc quyền target |

Lựa chọn nào cũng phải có **policy tường minh**, không suy từ route hoặc UI. Một người hỗ trợ **không được tự động có quyền duyệt thanh toán, đọc secret, thay mật khẩu hoặc cấp role** chỉ vì target có các quyền ấy.

### 8.4. PEP, PDP, PIP, PAP

- **PEP:** API/GraphQL/domain service/worker thực thi Deny/Permit, ghi audit ở ranh giới.
- **PDP:** Đánh giá actor, target, session, action, tenant, object, field, trạng thái và policy.
- **PIP:** Cung cấp AuthN assurance, role assignment, support case, session state, resource metadata, membership.
- **PAP:** Quản trị policy support scope, approval, maximum duration, revoke và audit schema/requirements.

Lỗi PIP/PDP dẫn đến **Indeterminate**, không phải Permit mặc định. Audit cần phân biệt **NO_PERMISSION** với **AUTHZ_DEPENDENCY_UNAVAILABLE**.

## 9. Nguồn dữ liệu tin cậy của actor và subject

Một client có thể cố gửi:

~~~http
GET /api/documents/D-201 HTTP/1.1
Authorization: Bearer <TOKEN_SUPPORT_AGENT>
X-Actor-Id: U-C17
X-Impersonate-User: U-C70
X-Tenant-ID: T-BETA
X-Is-Approved: true
~~~

Các header này **không xác minh actor hoặc subject**. Server cần:

1. Xác thực credential của support agent bằng issuer/audience/signature/expiry/assurance phù hợp.
2. Resolve impersonation session từ cookie/session reference hoặc token có tính toàn vẹn được kiểm chứng.
3. Đối chiếu actor đã xác thực với actor đã được cấp phiên.
4. Đọc effectiveSubjectId và tenant scope từ record/session claim **có thẩm quyền**.
5. Kiểm tra active/revoked/expired và policy/identity version.
6. Resolve resource metadata trong tenant từ nguồn tin cậy.
7. Quyết định action theo policy impersonation và object/field.
8. Sinh audit event từ context **đã xác minh**, không từ raw header.

### 9.1. Session token có chữ ký vẫn cần kiểm tra revoke

Một token act-as có chữ ký hợp lệ có thể còn hạn nhưng phiên đã bị thu hồi. Nếu token tự chứa toàn bộ scope, cần cách kiểm tra version/revocation, TTL ngắn và freshness contract. Không mặc định claim “role=Admin” trong token của effective subject vẫn hợp lệ khi target đổi role.

### 9.2. Forwarded identity ở reverse proxy

Một proxy có thể thêm header **X-Authenticated-Actor** hoặc mTLS identity. Chỉ tin nếu proxy được cấu hình làm trust boundary, header client cùng tên đã bị loại bỏ/ghi đè, và backend xác minh kết nối/sự bảo vệ thích hợp. Khi không chắc nguồn, không dùng header làm căn cứ AuthN/AuthZ hoặc audit authoritative.

### 9.3. RequestId và traceId

RequestId do client tự gửi có thể hữu ích cho correlation nhưng **không phải khóa định danh đáng tin duy nhất**. Nên có server-generated unique request/event ID; nếu nhận client correlation ID, validate và ghi dưới trường riêng để tránh log injection hoặc trộn bằng chứng.

## 10. Schema event cho actor–subject audit

Một event minh họa:

| Nhóm | Trường | Ý nghĩa |
|---|---|---|
| Identity | eventId, eventType, schemaVersion | ID/type và phiên bản event |
| Timing | occurredAt, recordedAt, publishedAt | Thời gian hành động/lưu/phát |
| Correlation | requestId, traceId, causationId, jobId | Liên kết các bước |
| Authentication | authenticatedPrincipalId, actorHumanId, assurance | Ai thực sự AuthN |
| Acting-as | realActorId, effectiveSubjectId, impersonationSessionId | Định danh hai phía |
| Approval | requestedBy, approvedBy, approvalId, supportCaseId | Nguồn phê duyệt phiên |
| Scope | verifiedTenantId, action, resourceType, resourceId, fieldSet | Phạm vi đã kiểm tra |
| State | sessionStatus, sessionVersion, expiresAt | Phiên thực sự còn hợp lệ không |
| Decision | decisionId, effect, reasonCode, policyVersion | Kết quả PDP |
| Enforcement | enforcementOutcome, domainTransactionId, resourceVersion | Điều đã thực sự xảy ra |
| Provenance | workloadId, delegationChainId, tokenIssuerRef | Đường request/execute |
| Integrity | eventSequence, eventHash, checkpointId | Hỗ trợ phát hiện chỉnh sửa |

Một số trường có thể vắng mặt tùy loại event; ví dụ **ImpersonationStartDenied** có thể chưa có **impersonationSessionId**. Cần biểu đạt **unknown**, **not applicable** và **not yet created** thay vì ghi ID giả.

### 10.1. Không gộp realActor và effectiveSubject vào actorId duy nhất

Không nên dùng code:

~~~ts
// SAI: Thay actor audit bằng user đang được impersonate.
audit.actorId = req.impersonatedUser?.id ?? req.principal.id;
~~~

Đề xuất:

~~~ts
audit.realActorId = req.principal.id;
audit.effectiveSubjectId = trustedSession?.effectiveSubjectId ?? null;
audit.impersonationSessionId = trustedSession?.id ?? null;
~~~

Chỉ dùng **trustedSession** đã được xác minh. Nếu impersonation không tồn tại thì actor thật vẫn được ghi đúng.

### 10.2. Quyết định khác hiệu quả

| Decision | Enforcement outcome | Diễn giải |
|---|---|---|
| Permit | NOT_ATTEMPTED | Quyền có thể được cấp nhưng handler chưa thực thi |
| Permit | COMMITTED | Ghi dữ liệu đã commit hợp lệ |
| Permit | ROLLED_BACK | DB rollback hoặc side effect thất bại |
| Deny | BLOCKED | PEP ngăn trước side effect |
| Indeterminate | BLOCKED_UNAVAILABLE | Chặn vì không đánh giá được |
| Permit | DATA_RETURNED | Dữ liệu được phát hành theo contract |
| Permit | JOB_SUBMITTED | Chỉ tạo job, chưa thực thi job |
| Deny | COMMITTED | **Lỗi nghiêm trọng** nếu là cùng operation |

Một record “Permit” không chứng minh thao tác thực sự thành công. Một HTTP 200 cũng không đủ nếu transaction rollback hoặc background job chưa chạy.

## 11. JSON: mở phiên, đọc dữ liệu, chặn và kết thúc

**Sự kiện ImpersonationStarted** sau khi session active được commit:

~~~json
{
  "eventId": "AUD-IMP-701",
  "schemaVersion": 1,
  "eventType": "ImpersonationStarted",
  "occurredAt": "2026-12-01T09:00:00Z",
  "requestId": "req-901",
  "realActorId": "U-S01",
  "actorHumanId": "H-S01",
  "effectiveSubjectId": "U-C17",
  "impersonationSessionId": "IMP-701",
  "sessionVersion": 1,
  "verifiedTenantId": "T-ALPHA",
  "supportCaseId": "CASE-901",
  "approvedBy": "U-A09",
  "allowedActions": ["document:read", "ui:inspect"],
  "resourceScope": {"projectId": "P-10"},
  "expiresAt": "2026-12-01T11:00:00Z",
  "policyVersion": "v7",
  "authorizationEffect": "Permit",
  "enforcementOutcome": "SESSION_COMMITTED"
}
~~~

**Sự kiện đọc hợp lệ**:

~~~json
{
  "eventId": "AUD-IMP-702",
  "schemaVersion": 1,
  "eventType": "ImpersonationDataReturned",
  "occurredAt": "2026-12-01T09:05:00Z",
  "requestId": "req-902",
  "decisionId": "dec-902",
  "realActorId": "U-S01",
  "effectiveSubjectId": "U-C17",
  "impersonationSessionId": "IMP-701",
  "sessionVersion": 1,
  "verifiedTenantId": "T-ALPHA",
  "action": "document:read",
  "resourceType": "Document",
  "resourceId": "D-101",
  "authorizationEffect": "Permit",
  "policyVersion": "v7",
  "enforcementOutcome": "DATA_RETURNED"
}
~~~

**Sự kiện chặn thao tác ghi**:

~~~json
{
  "eventId": "AUD-IMP-703",
  "schemaVersion": 1,
  "eventType": "ImpersonationUseDenied",
  "occurredAt": "2026-12-01T09:06:00Z",
  "requestId": "req-903",
  "realActorId": "U-S01",
  "effectiveSubjectId": "U-C17",
  "impersonationSessionId": "IMP-701",
  "verifiedTenantId": "T-ALPHA",
  "action": "document:update",
  "resourceType": "Document",
  "resourceId": "D-101",
  "authorizationEffect": "Deny",
  "reasonCode": "ACTION_NOT_ALLOWED_BY_IMPERSONATION",
  "policyVersion": "v7",
  "enforcementOutcome": "BLOCKED"
}
~~~

**Sự kiện kết thúc phiên**:

~~~json
{
  "eventId": "AUD-IMP-704",
  "schemaVersion": 1,
  "eventType": "ImpersonationEnded",
  "occurredAt": "2026-12-01T09:30:00Z",
  "realActorId": "U-S01",
  "effectiveSubjectId": "U-C17",
  "impersonationSessionId": "IMP-701",
  "verifiedTenantId": "T-ALPHA",
  "sessionVersionBefore": 1,
  "sessionVersionAfter": 2,
  "reasonCode": "ACTOR_ENDED_SESSION",
  "enforcementOutcome": "SESSION_ENDED"
}
~~~

Các ID/timestamp là fixture giả. Không log raw session cookie, JWT, browser token, mật khẩu hoặc nội dung tài liệu trong event.

### 11.1. Chứng cứ của approvedBy

Trường **approvedBy=U-A09** phải lấy từ approval record có AuthN và scope hợp lệ, không phải giá trị client gửi. Nếu policy cần SoD, approver phải độc lập với actor và target theo điều kiện đã định.

### 11.2. Đọc dữ liệu có thể có thông tin nhạy cảm

**ImpersonationDataReturned** thường chỉ ghi resource, field classification/count và outcome, không ghi nội dung JSON trả về. Nếu cần chứng minh tập field được phát hành, có thể lưu fieldSet/digest ở kho audit có bảo vệ. Không serialize salary, secret hoặc nội dung riêng tư vào log mặc định.

## 12. PostgreSQL: dữ liệu session và append-only audit

Mô hình minh họa cho shared-database SaaS:

~~~sql
CREATE TABLE impersonation_sessions (
  tenant_id uuid NOT NULL,
  id uuid NOT NULL,
  real_actor_user_id uuid NOT NULL,
  effective_subject_user_id uuid NOT NULL,
  support_case_id text NOT NULL,
  status text NOT NULL CHECK (
    status IN ('pending', 'active', 'suspended', 'ended', 'revoked')
  ),
  allowed_actions text[] NOT NULL,
  resource_scope jsonb NOT NULL,
  scope_digest text NOT NULL,
  policy_version text NOT NULL,
  session_version bigint NOT NULL DEFAULT 1,
  started_at timestamptz,
  expires_at timestamptz NOT NULL,
  ended_at timestamptz,
  approved_by_user_id uuid,
  PRIMARY KEY (tenant_id, id),
  CHECK (real_actor_user_id <> effective_subject_user_id)
);

CREATE TABLE impersonation_audit_events (
  event_id uuid PRIMARY KEY,
  event_type text NOT NULL,
  schema_version integer NOT NULL,
  tenant_id uuid,
  impersonation_session_id uuid,
  request_id text,
  trace_id text,
  job_id text,
  occurred_at timestamptz NOT NULL,
  recorded_at timestamptz NOT NULL DEFAULT now(),
  authenticated_principal_id text,
  real_actor_user_id text,
  real_actor_human_id text,
  effective_subject_user_id text,
  executor_workload_id text,
  action_code text,
  resource_type text,
  resource_id text,
  decision_id text,
  decision_effect text,
  reason_code text,
  policy_version text,
  session_version bigint,
  enforcement_outcome text NOT NULL,
  domain_transaction_id text,
  event_payload jsonb NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX impersonation_audit_by_session
ON impersonation_audit_events
  (tenant_id, impersonation_session_id, occurred_at);

CREATE INDEX impersonation_audit_by_actor
ON impersonation_audit_events (real_actor_user_id, occurred_at);

CREATE INDEX impersonation_audit_by_subject
ON impersonation_audit_events (effective_subject_user_id, occurred_at);
~~~

**Chú ý thiết kế:** Đây là phác thảo. Dùng uuid cho identity trong SQL nhưng fixture dùng mã U-S01/IMP-701 để dễ đọc; khi triển khai phải ánh xạ sang UUID thật. Bảng audit cho **start denied** có thể không có session ID hoặc tenant xác minh, vì thế các trường này cho phép NULL; không dùng NULL để ngụy tạo đã kiểm tra thành công.

### 12.1. Bảo toàn tenant và membership

Trong schema production, actor/subject/approver thường cần FK hoặc association với tenant membership và bảo đảm active theo policy. **FK không chứng minh permission, trạng thái active hay thời hạn**. Trường session.tenant_id phải được xác minh, còn query resource phải giới hạn đúng tenant/project.

### 12.2. Unique active session và giới hạn cạnh tranh

Có thể giới hạn một active session cho cặp actor/target/case hoặc cho mỗi actor, nhưng giới hạn đó tùy sản phẩm. Dù cho nhiều phiên song song, mỗi request phải gắn **đúng sessionId**, action scope/version và current actor; không dùng “phiên gần đây nhất” theo subject để suy quyền.

### 12.3. Append-only và tính lịch sử

Không UPDATE bản ghi **ImpersonationStarted** thành **ImpersonationEnded**. Hãy lưu thêm event kết thúc và cập nhật state ở **session aggregate**. Audit nên có giao diện append riêng, role đọc/ghi tối thiểu. Nếu cần xóa dữ liệu theo retention hoặc privacy policy, thực hiện qua dịch vụ có quyền và audit riêng, không cho operator tự sửa lịch sử.

### 12.4. Audit record không tự chứng minh phiên active

PDP phải dùng trạng thái session **authoritative** cùng version/freshness, không tra một event Started cũ rồi cho phép. Một event Revoked có thể đã xảy ra nhưng consumer nhận trễ; hệ thống phải có revocation mechanism đủ mạnh cho action.

## 13. SQL: kết thúc phiên và audit/outbox nhất quán

Một workflow end/revoke nên cập nhật phiên và event thông qua transaction:

~~~sql
BEGIN;

UPDATE impersonation_sessions
SET status = 'ended',
    ended_at = now(),
    session_version = session_version + 1
WHERE tenant_id = :verified_tenant_id
  AND id = :impersonation_session_id
  AND real_actor_user_id = :verified_actor_user_id
  AND status = 'active'
  AND session_version = :expected_session_version
RETURNING id, session_version;

-- Chỉ khi UPDATE trả chính xác một row và PEP cho phép action end:
-- Tạo audit/outbox event bằng actor/subject/session lấy từ record thật.
INSERT INTO audit_outbox (
  event_id, tenant_id, aggregate_id, event_type, payload_json
) VALUES (
  :server_generated_event_id,
  :verified_tenant_id,
  :impersonation_session_id,
  'ImpersonationEnded',
  :server_generated_payload
);

-- Code transaction phải ROLLBACK nếu UPDATE không thành công
-- hoặc audit/outbox bắt buộc ghi thất bại.
COMMIT;
~~~

**Đây là SQL phác thảo, không phải kịch bản có thể tự chạy đúng toàn bộ điều kiện.** Quyết định COMMIT/ROLLBACK và kiểm tra số row do transaction controller thực thi. Không lấy real actor hoặc subject trong event từ request body. Tốt nhất đọc/lock session để có old/new version và subject đã xác minh ngay trong transaction.

### 13.1. Vì sao event sau commit quan trọng?

Nếu publish **ImpersonationEnded** trước khi transaction commit rồi DB rollback, downstream cache có thể chặn session hợp lệ sai trạng thái. Ngược lại, nếu DB kết thúc nhưng audit thất bại và event không có, có thể mất dấu khi điều tra. **Transactional outbox** trong cùng DB giúp ràng buộc commit của trạng thái và event cần thiết; publisher có thể bất đồng bộ và cần idempotency.

### 13.2. Không thể rollback dữ liệu đã đọc của client

Với read operation, một khi response nhạy cảm đã được phát hành, không thể “rollback” thông tin từ bộ nhớ client. Vì thế field/tenant authorization và policy impersonation phải được kiểm tra **trước khi phát hành**; audit và telemetry cần có cơ chế bền vững phù hợp. Không coi việc ghi audit sau response là biện pháp ngăn rò rỉ.

## 14. TypeScript: mô hình actor/subject audit có kiểu tường minh

Ví dụ TypeScript giữ actor và subject ở hai trường riêng:

~~~ts
type Effect = "Permit" | "Deny" | "Indeterminate";

type AuthenticatedActor = {
  userId: string;
  humanId: string;
  enabled: boolean;
  assuranceLevel: string;
};

type ImpersonationSession = {
  id: string;
  actorUserId: string;
  effectiveSubjectId: string;
  tenantId: string;
  status: "active" | "suspended" | "ended" | "revoked";
  allowedActions: readonly string[];
  projectId: string;
  supportCaseId: string;
  version: number;
  policyVersion: string;
  expiresAtMs: number;
};

type ResourceMeta = {
  id: string;
  tenantId: string;
  projectId: string;
  classification: string;
  version: number;
};

type Decision = {
  effect: Effect;
  decisionId: string;
  reasonCode: string;
  policyVersion: string;
};

type TrustedImpersonationContext = {
  realActor: AuthenticatedActor;
  effectiveSubjectId: string;
  verifiedTenantId: string;
  session: ImpersonationSession;
};

type AuditEvent = {
  eventId: string;
  eventType: string;
  requestId: string;
  realActorId: string;
  actorHumanId: string;
  effectiveSubjectId: string | null;
  impersonationSessionId: string | null;
  verifiedTenantId: string | null;
  action: string;
  resourceType: string | null;
  resourceId: string | null;
  decisionId: string | null;
  effect: Effect | null;
  reasonCode: string;
  policyVersion: string | null;
  enforcementOutcome: string;
};

function buildImpersonationAudit(
  input: Omit<AuditEvent, "eventId">
): AuditEvent {
  return { ...input, eventId: auditIds.newId() };
}
~~~

**buildImpersonationAudit không xác minh input**; nó chỉ chuẩn hóa cấu trúc. Chỉ service có trusted context đã đi qua AuthN/PEP mới được gọi builder với các trường authoritative. Không cho frontend ghi trực tiếp AuditEvent tùy ý thành bằng chứng.

### 14.1. Chống “actor confusion” bằng định danh rõ ràng

Không dùng hàm nghiệp vụ **executeAs(userId)** mà không truyền actor thật và authorization context, vì call site có thể thay userId bằng target rồi audit mất provenance. Một chữ ký có kiểm soát có thể là **executeWithinImpersonation(ctx: TrustedImpersonationContext, action, resource)**.

### 14.2. Server-generated eventId

EventId cần unique theo phạm vi được thiết kế và ổn định khi outbox retry. Nếu publisher gửi lại cùng một logical event, **không tạo eventId mới cho mỗi delivery**; consumer có thể deduplicate. RequestId giúp correlation nhưng không được dùng thay eventId nếu một request phát nhiều event.

## 15. TypeScript/Express: resolve impersonation context an toàn

Middleware minh họa:

~~~ts
async function resolveImpersonationContext(
  actor: AuthenticatedActor,
  sessionSelector: string,
  nowMs: number
): Promise<TrustedImpersonationContext | null> {
  if (!actor.enabled) return null;

  // sessionSelector chỉ là định danh do client đề nghị dùng.
  const session: ImpersonationSession | null =
    await impersonationStore.findById(sessionSelector);

  if (!session) return null;
  if (session.actorUserId !== actor.userId) return null;
  if (session.status !== "active") return null;
  if (nowMs >= session.expiresAtMs) return null;

  // Verify actor's tenant/case assignment và target eligibility từ PIP.
  const verified = await supportPolicy.verifySessionBindings({
    actorUserId: actor.userId,
    effectiveSubjectId: session.effectiveSubjectId,
    tenantId: session.tenantId,
    supportCaseId: session.supportCaseId,
    sessionVersion: session.version
  });
  if (!verified) return null;

  return {
    realActor: actor,
    effectiveSubjectId: session.effectiveSubjectId,
    verifiedTenantId: session.tenantId,
    session
  };
}
~~~

**Không nhận effectiveSubjectId từ body** trong hàm này: subject lấy từ session record. Nhưng một hàm return **null** có thể làm gộp Deny (session không hợp lệ) với Indeterminate (PIP lỗi). Ví dụ giả định PIP throw khi unavailable để caller phân biệt; production nên dùng typed result **Permit/Deny/Indeterminate** và reason code.

### 15.1. Kiểm tra actor thật ở mỗi request

Một attacker biết **IMP-701** không được dùng phiên của U-S01 bằng U-S99. Kiểm tra **session.actorUserId == AuthN actor** là cần; nếu dùng session token dạng bearer, vẫn cần binding/revocation và phòng chống đánh cắp token.

### 15.2. Hạn dùng và status

Frontend kết thúc session chỉ xóa UI state là chưa đủ. Backend phải cập nhật trạng thái phiên và mọi PEP/worker chặn request sau Ended/Revoked/Expired theo contract.

### 15.3. Case và scope không phải dữ liệu trang trí

**supportCaseId** có thể là điều kiện quyền thực tế: case đang assigned cho actor, được phê duyệt và còn mở. Nếu case đóng hoặc actor mất assignment, session có thể cần bị thu hồi. Audit phải ghi state/version của điều kiện quan trọng để giải thích vì sao còn Permit.

## 16. TypeScript/Express: action PEP và audit outcome

Ví dụ handler đọc tài liệu trong phiên support có hạn chế. **requireAuthentication** tạo actor thật, không thay actor bằng target.

~~~ts
app.get(
  "/api/support/impersonation/:sessionId/documents/:documentId",
  requireAuthentication,
  async (req, res) => {
    const actor = req.principal as AuthenticatedActor;
    const requestId = req.serverRequestId;
    let ctx: TrustedImpersonationContext | null;

    try {
      ctx = await resolveImpersonationContext(
        actor, req.params.sessionId, trustedClock.nowMs()
      );
    } catch {
      return res.status(503).json({ code: "IMPERSONATION_CONTEXT_UNAVAILABLE" });
    }
    if (!ctx) return res.sendStatus(404);

    const session = ctx.session;
    let resource: ResourceMeta | null;
    let decision: Decision;

    try {
      resource = await documentRepo.findMetadataWithinTenant({
        tenantId: ctx.verifiedTenantId,
        id: req.params.documentId
      });
      if (!resource) return res.sendStatus(404);

      decision = await authorization.decideImpersonatedAction({
        actor: ctx.realActor,
        effectiveSubjectId: ctx.effectiveSubjectId,
        session,
        action: "document:read",
        resource,
        context: { tenantId: ctx.verifiedTenantId }
      });
    } catch {
      return res.status(503).json({ code: "AUTHORIZATION_UNAVAILABLE" });
    }

    if (decision.effect !== "Permit") {
      await audit.recordAttemptSafely({
        eventType: "ImpersonationUseDenied",
        requestId,
        realActorId: actor.userId,
        effectiveSubjectId: ctx.effectiveSubjectId,
        impersonationSessionId: session.id,
        verifiedTenantId: ctx.verifiedTenantId,
        action: "document:read",
        resourceId: resource.id,
        effect: decision.effect,
        reasonCode: decision.reasonCode,
        policyVersion: decision.policyVersion,
        enforcementOutcome: "BLOCKED"
      });
      return decision.effect === "Deny"
        ? res.sendStatus(403)
        : res.status(503).json({ code: "AUTHORIZATION_UNAVAILABLE" });
    }

    // Recheck scope/resource-version/freshness nếu contract yêu cầu.
    const allowedProjection = await documentRepo.readSafeProjection({
      tenantId: ctx.verifiedTenantId,
      id: resource.id,
      expectedVersion: resource.version,
      allowedFields: ["id", "title"]
    });
    if (!allowedProjection) {
      return res.status(409).json({ code: "RESOURCE_CHANGED" });
    }

    // Với đọc dữ liệu nhạy cảm cần audit trước/phát bền vững theo policy.
    await audit.recordReadWithDurability({
      eventType: "ImpersonationDataReturned",
      requestId,
      realActorId: actor.userId,
      effectiveSubjectId: ctx.effectiveSubjectId,
      impersonationSessionId: session.id,
      verifiedTenantId: ctx.verifiedTenantId,
      action: "document:read",
      resourceId: resource.id,
      decisionId: decision.decisionId,
      policyVersion: decision.policyVersion,
      fieldSet: ["id", "title"]
    });
    return res.json(allowedProjection);
  }
);
~~~

**Ví dụ minh họa, không phải code production hoàn chỉnh.** Đoạn mã giả định **decideImpersonatedAction** kiểm tra cả actor, target, action, scope, object, tenant, field và các Deny bắt buộc. **recordReadWithDurability** cần fail-safe nếu audit bắt buộc không ghi được; server không được trả dữ liệu nhạy cảm khi audit commit bắt buộc thất bại. Cần xử lý error của phương thức audit và bảo đảm không tạo thông điệp sai “DataReturned” nếu response network fail; có thể ghi **DataReleaseAuthorized/ResponsePrepared** trước send và **ResponseCompleted/DeliveryUnknown** sau, theo semantics đã định.

### 16.1. Một ví dụ lỗi nghiêm trọng

~~~ts
// SAI: Thay req.principal bằng user đang được impersonate.
req.principal = await userRepo.findById(req.body.effectiveSubjectId);

// Sau đó log chỉ còn account của khách hàng.
audit.log({ actorId: req.principal.id, action: "document:read" });
~~~

Kết quả làm hỏng ranh giới AuthN/Audit và thường cho phép caller mạo danh user. Thay vì vậy, giữ **req.realActor** bất biến và **trusted impersonation context** riêng.

### 16.2. Deny logging cũng có thể lỗi

Một hệ thống thường muốn audit request bị Deny để phát hiện tấn công. Nhưng nếu audit sink unavailable, cần policy rõ hành vi fail-safe, hàng đợi bền vững hoặc alert; không mặc định nuốt lỗi và tuyên bố đã ghi event. **Deny vẫn phải chặn action** dù không lưu được audit.

### 16.3. Không cho read-only session thành write session

Nếu session IMP-701 chỉ cho read, một **POST/PATCH/DELETE** phải Deny dù target có role Editor. Endpoint GraphQL mutation, batch route và background worker cũng phải thực thi cùng rule, không chỉ handler đọc ở ví dụ.

## 17. Ghi dữ liệu: audit phải khớp transaction thật

Đối với action ghi, cần phân biệt:

1. **Authorization evaluated:** PDP có thể Permit/Deny/Indeterminate.
2. **Side effect attempted:** Handler thực hiện conditional write.
3. **Transaction committed:** DB đã ghi thay đổi.
4. **Event published:** Outbox được chuyển đến collector.
5. **External effect confirmed:** Nếu gọi provider ngoài DB, có bằng chứng riêng.

Với UPDATE document, nên ghi **ImpersonationActionCommitted** trong cùng transaction với thay đổi nếu audit là điều kiện bắt buộc:

~~~sql
BEGIN;

UPDATE documents
SET title = :validated_title,
    version = version + 1
WHERE tenant_id = :verified_tenant_id
  AND id = :document_id
  AND version = :expected_resource_version
RETURNING id, version;

-- Phải xác nhận action document:update được Permit tại thời điểm phù hợp;
-- session cho phép write, và expected session/policy version đủ mới.
-- Nếu 0 rows hoặc policy không còn hợp lệ: ROLLBACK.
INSERT INTO audit_outbox (
  event_id, tenant_id, aggregate_id, event_type, payload_json
) VALUES (
  :event_id,
  :verified_tenant_id,
  :document_id,
  'ImpersonationActionCommitted',
  :trusted_actor_subject_context
);

COMMIT;
~~~

**SQL là phác thảo**: cập nhật thật phải có điều kiện quyền phù hợp (owner/project/status/field) hoặc đã được bảo vệ bằng transaction/snapshot/version fence tương ứng, không chỉ WHERE tenant_id. Không được thực hiện UPDATE rồi mới kiểm tra quyền. Nếu audit/outbox bắt buộc lỗi, rollback cả hai. Không ghi COMMITTED khi transaction thất bại.

### 17.1. TOCTOU trên session

Session có thể bị revoke sau khi PEP kiểm tra mà trước khi UPDATE. **Khóa row document không khóa record session ở database khác.** Cần freshness contract, decision lease có giới hạn, version fence hoặc reauthorization gần điểm commit. Không xem approval mở phiên là Permit vĩnh viễn cho mọi request.

### 17.2. Domain action phải bảo toàn real actor

Nếu domain yêu cầu ghi **lastModifiedBy** theo actor thật, dùng U-S01; nếu yêu cầu cả represented user, lưu **lastModifiedOnBehalfOf=U-C17**. Nếu app giữ backward-compatible **lastModifiedBy=U-C17**, vẫn phải có audit actor thật đáng tin ở nơi có thể truy vết. Không ghi U-C17 là người thực sự thực hiện khi không đúng.

## 18. Propagation qua API Gateway và các microservices

Một HTTP request có thể đi:

~~~text
Browser -> API Gateway -> Support BFF -> Document Service -> Audit Collector
~~~

Service cuối phải phân biệt:

- **Transport caller:** BFF hoặc workload mTLS đã xác thực.
- **Origin real actor:** U-S01, người thao tác ban đầu.
- **Effective subject:** U-C17, chủ thể được đại diện.
- **Impersonation session:** IMP-701, phiên đã được cấp.
- **Verified tenant:** T-ALPHA.
- **Action/resource:** document:read trên D-101.

### 18.1. Không tin header X-User-Id truyền suốt hệ thống

Nếu BFF gửi **X-Effective-User: U-C17** nhưng document-service không xác minh nguồn, một client hoặc service bị chiếm quyền có thể giả header. Cần trusted service authentication, token exchange với issuer/audience/scope, signed internal assertion hoặc context propagation được bảo vệ và có expiry. Mỗi PEP phải xác minh những claim cần thiết, không dựa vào mạng nội bộ như trust tuyệt đối.

### 18.2. On-behalf-of và actor chain

Các profile token exchange có thể biểu diễn subject/actor theo cách khác nhau. Audit nên lưu **verified provenance chain** (origin actor, workload, effective subject, session reference) thay vì raw token. Không mặc định mọi token có subject U-C17 đều chứng minh request xuất phát từ U-C17.

### 18.3. Distributed tracing và dữ liệu nhạy cảm

TraceId giúp liên kết event, nhưng không đưa token, OTP, email cá nhân, tài liệu hoặc resource secret vào baggage/tracing headers. Span tags cần kiểm soát field/tenant sensitivity và số lượng nhãn; audit authoritative vẫn nằm trong store chuyên biệt.

### 18.4. Các điểm cần ghi audit

Không nhất thiết mỗi service sinh cùng một event **ActionCommitted** vì sẽ đếm trùng. Nên xác định:
- Entry PEP ghi request/decision hoặc tạo correlation.
- Domain service ghi side effect thực.
- Job worker ghi executor/outcome.
- Audit collector lưu bền vững, dedup và indexing.

## 19. Job nền và tài khoản workload

Agent có thể yêu cầu export qua impersonation, nhận HTTP 202, rồi một worker chạy sau 10 phút. Nếu audit chỉ ghi **actor=W-3** cho file export thì thiếu provenance.

Một job envelope từ server:

~~~json
{
  "jobId": "JOB-801",
  "jobType": "support-report",
  "requestedByActorId": "U-S01",
  "effectiveSubjectId": "U-C17",
  "impersonationSessionId": "IMP-701",
  "sessionVersionAtSubmit": 1,
  "verifiedTenantId": "T-ALPHA",
  "approvedAction": "report:export",
  "resourceScope": {"projectId": "P-10"},
  "submittedAt": "2026-12-01T09:10:00Z",
  "status": "queued"
}
~~~

Worker phải xác minh:

1. Job do service tin cậy tạo, không bị sửa scope.
2. **ExecutorWorkloadId** và quyền của worker đúng loại job.
3. Actor U-S01, effectiveSubject U-C17 và session còn phù hợp hoặc có delegation snapshot đã phê duyệt riêng.
4. Scope tenant/object/field của file export, cùng policy đặc thù export.
5. Quyền revoked/expired và minimum policy version theo hợp đồng.
6. Idempotency và kết quả thực; không tạo file trái phép khi job chỉ được submit.

### 19.1. Ended/revoked trước lúc worker chạy

Nếu IMP-701 đã Ended/Revoked, mặc định **không dùng nó để tiếp tục hành động mới**. Một sản phẩm có thể có **job authorization lease** độc lập được phê duyệt rõ, có scope, expiry/revoke riêng. Không tự suy “đã enqueue trước khi end nên được làm mọi thứ sau đó”.

### 19.2. Audit job cần phân biệt actor với executor

~~~json
{
  "eventType": "ImpersonationJobExecutionBlocked",
  "jobId": "JOB-801",
  "requestedByActorId": "U-S01",
  "effectiveSubjectId": "U-C17",
  "executorWorkloadId": "W-3",
  "impersonationSessionId": "IMP-701",
  "verifiedTenantId": "T-ALPHA",
  "reasonCode": "SESSION_REVOKED",
  "enforcementOutcome": "BLOCKED"
}
~~~

Không tính W-3 như một human reviewer hoặc như chủ tài khoản U-C17.

### 19.3. Result/download vẫn cần quyền

File tạo ra là tài nguyên nhạy cảm mới. **GET /jobs/JOB-801**, **GET /exports/X-1** và signed URL phải được phân quyền cho actor/requester/tenant/target và field scope tương ứng. Impersonation kết thúc không tự cho người hỗ trợ quyền tải file mãi mãi.

## 20. Phân tách nhiệm vụ và self-approval

Impersonation có thể phá quy tắc hai người nếu hệ thống so **effectiveSubjectId** thay vì người thật.

Giả sử U-S01 là người yêu cầu nâng role và dùng impersonation U-C17 để phê duyệt chính yêu cầu đó:

~~~text
Real actor requesting role = U-S01 (H-S01)
Real actor approving       = U-S01 (H-S01)
Effective subject on approval = U-C17
~~~

Hai subject IDs khác nhau **không tạo hai con người độc lập**. Với maker–checker, phải kiểm tra **realHumanId của requester và approver**, identity linking và conflict-of-interest; impersonation thường phải bị cấm trong hành động phê duyệt nhạy cảm nếu không có chính sách đặc biệt.

### 20.1. Một support agent có hai tài khoản

U-S01 và U-S99 có thể cùng humanId H-S01. Nếu mở hai session dưới hai tài khoản rồi approve qua một tài khoản thứ hai, cũng không đủ two-person rule nếu yêu cầu hai con người độc lập. Audit nên lưu human identity khi tin cậy và được phép, không suy từ email/IP.

### 20.2. Các hành động nên cấm hoặc tách workflow

Các chức năng thường rủi ro cao:
- Thay mật khẩu, phương thức MFA hoặc recovery của target.
- Gán GlobalAdmin, TenantOwner hoặc nâng privilege.
- Duyệt thanh toán/hoàn tiền hoặc chuyển tài khoản ngân hàng.
- Xuất toàn bộ dữ liệu cá nhân hoặc secret của target.
- Xóa audit, sửa policy hoặc tắt security controls.
- Chuyển quyền sở hữu tài sản quan trọng.

Nhiều sản phẩm chọn **read-only impersonation** và quy trình hỗ trợ riêng cho những thao tác trên. Nếu cho phép, phải có policy explicit, step-up, approval, giới hạn scope, giám sát và audit nâng cao. Không coi UI giống target là permission.

### 20.3. Audit approval phải phản ánh real actor

Nếu một approval được thực hiện qua impersonation, log phải chứa requester/approver **realActor/humanId** và effectiveSubject, session ID và policy. Không ghi đơn giản **approvedBy=U-C17** mà mất U-S01.

## 21. Cache, session revocation và stale identity

Các thành phần có thể cache subject U-C17, role, membership, session scope hoặc response; nếu cache chỉ theo **effectiveSubjectId**, dữ liệu rất dễ trộn giữa:

- Khách hàng đăng nhập thật.
- Support agent A impersonate khách hàng.
- Support agent B impersonate cùng khách hàng.
- Session impersonation đã revoke.
- Hai tenant khác nhau có resource ID tương tự.

### 21.1. Cache key cần mang context đúng

Một response cache có thể cần:

~~~text
realActorId + effectiveSubjectId + impersonationSessionId +
verifiedTenantId + resourceId + action + allowedFieldSet +
sessionVersion + policyVersion + relevantAttributeVersions
~~~

Ngay cả key đúng cũng không giải quyết toàn bộ: phải invalidation khi session bị end/revoke, TTL theo risk và không dùng cached Permit ngoài freshness contract. Với dữ liệu cực nhạy cảm nên hạn chế cache hoặc dùng **Cache-Control: private, no-store** nếu phù hợp.

### 21.2. Không chia sẻ session cookie giữa actor và subject

Sau khi chọn “View as customer”, không được thay credential actor bằng credential target rồi quên cách quay lại. Dùng session context riêng có giới hạn, hiển thị rõ banner và lưu audit; khi end phải xóa client context và vô hiệu hóa server session. Nếu browser dùng nhiều tab, tránh một tab switch khiến các tab khác ngầm dùng target mà không có xác minh.

### 21.3. Revocation propagation

Một event **ImpersonationRevoked v4** có thể đến trước **ImpersonationStarted v1** do queue out-of-order. Consumer không được khôi phục session active từ event cũ. Dùng monotonic version, source-of-truth query, invalidation/reconciliation và cảnh báo lag.

## 22. Audit pipeline: độ bền, toàn vẹn và chống giả

Một luồng audit có thể là:

~~~mermaid
flowchart LR
    REQ["HTTP / GraphQL / Job"] --> AUTH["AuthN + trusted actor"]
    AUTH --> CTX["Impersonation PEP / PDP"]
    CTX --> OP["Domain read/write"]
    OP --> OUT["Audit event / transactional outbox"]
    OUT --> BUS["Publisher / Collector"]
    BUS --> STORE["Protected audit store"]
    STORE --> DETECT["Detection / Investigation"]
    STORE --> QUERY["Audit query API with AuthZ"]
~~~

Với Deny không có domain transaction, dùng một kênh audit bảo vệ riêng; với write cần audit bắt buộc, outbox cùng transaction là phương án giảm mismatch.

### 22.1. Append-only không phải bảo đảm tuyệt đối

Audit service nên chỉ được **append** event; reader không được sửa/delete; retention service có quyền riêng. Nhưng DBA có đặc quyền cao vẫn có thể thay hoặc xóa dữ liệu. Nếu threat model yêu cầu chống giả mạo ở cấp quản trị, cân nhắc checkpoint độc lập, signed audit batches, WORM/immutable retention và phân tách trách nhiệm.

### 22.2. Hash chain và giới hạn của nó

~~~text
eventHash[n] = SHA-256(
  canonicalEvent[n] ||
  previousEventHash ||
  partitionId ||
  sequenceNumber
)
~~~

Hash chain giúp phát hiện thay đổi **khi có điểm gốc/checkpoint tin cậy**; một actor kiểm soát toàn bộ store có thể tái tính chain nếu không bảo vệ checkpoint/keys. Không tuyên bố “dùng hash chain là audit không thể sửa”.

### 22.3. At-least-once và deduplication

Outbox publisher có thể gửi lại event; collector phải dedup theo **stable eventId** (và aggregate/version nếu cần). Một event được deliver hai lần **không có nghĩa actor thực hiện hai hành động**. Ngược lại, hai action khác nhau cùng requestId vẫn cần hai eventIds.

### 22.4. Ordered events và clock skew

**occurredAt**, **recordedAt**, **publishedAt** có thể khác nhau. Nhiều region có clock lệch, vì vậy không kết luận thứ tự tuyệt đối chỉ bằng timestamp. Event sequence/sessionVersion và domain transaction refs có thể cung cấp thứ tự mạnh hơn theo aggregate.

### 22.5. Audit failure

Nếu audit bắt buộc mà outbox không ghi được, hành động nhạy cảm thường phải **fail closed/rollback** theo chính sách. Nếu audit collector lag sau khi outbox đã commit, domain action có thể đã hợp lệ và cần cơ chế retry/alert. Phải phân biệt **không tạo evidence**, **evidence đã ghi local**, **evidence đã xuất bản**, **evidence đã lưu ở audit store**.

## 23. Privacy, retention và quyền truy cập audit

Impersonation audit chứa danh tính khách hàng, support case, IP, device, project/tài liệu và lý do hỗ trợ. Nó có thể nhạy cảm ngay cả khi không ghi nội dung file.

### 23.1. Dữ liệu không nên log

Tránh lưu:
- Raw JWT, refresh token, session cookie, impersonation bearer token.
- Password/OTP/MFA recovery code, private key, API key.
- Full bank account, personal ID, thông tin sức khỏe hoặc payload không cần.
- Toàn bộ response JSON của khách hàng chỉ để debug.
- Signed URL còn hiệu lực hoặc secret trong GraphQL variables.
- Dữ liệu client header chưa kiểm chứng dưới tên trường authoritative.
- Raw support notes chứa PII nếu chỉ cần case ID, purpose code và reference.

Nếu cần field nhạy cảm cho điều tra, có thể lưu **tham chiếu, masked value, digest hoặc encrypted evidence** theo chính sách, kèm quyền đọc riêng và retention.

### 23.2. Phân quyền đọc audit

| Vai trò | Phạm vi thường được cân nhắc |
|---|---|
| **TenantAuditor** | Sự kiện của tenant mình, field được cấp |
| **SupportManager** | Phiên support do đội quản lý, có hạn chế dữ liệu target |
| **SecurityInvestigator** | Phạm vi incident cụ thể, lý do và giám sát truy vấn |
| **Target user** | Có thể được xem lịch sử ai đã truy cập tài khoản mình theo policy |
| **AuditWriter** | Append-only, không tùy ý đọc dữ liệu khách hàng |
| **RetentionService** | Thực thi retention/legal hold được phê duyệt |

Audit query API cũng phải áp dụng **object-level, field-level và tenant**. Không để người có eventId của T-BETA đọc event T-BETA bằng GET /audit/:eventId khi chỉ có scope T-ALPHA.

### 23.3. Trách nhiệm thông báo và tính minh bạch

Tùy hợp đồng và sản phẩm, người dùng có thể được thông báo “Support đã truy cập tài khoản của bạn”, có trang lịch sử phiên hoặc yêu cầu consent. Nếu vậy, notification phải dựa trên audit có ngữ nghĩa đúng, không tiết lộ danh tính nhân viên hoặc dữ liệu tenant khác ngoài policy. **Audit nội bộ, thông báo khách hàng và nghĩa vụ pháp lý là các bề mặt khác nhau**.

### 23.4. Retention và deletion

Không có một TTL audit phù hợp cho mọi tổ chức. Chọn theo nghĩa vụ áp dụng, phân loại dữ liệu, điều tra, legal hold và thời hạn sử dụng cần thiết. Nếu khách hàng xóa account, không tự xóa lịch sử audit đang bắt buộc giữ; có thể pseudonymize/redact theo policy và quy định phù hợp.

## 24. Điều tra hoạt động impersonation đáng ngờ

Ví dụ một sự kiện cho biết agent U-S01 đã duyệt I-101 dưới effectiveSubject U-C17. Điều tra theo trình tự:

1. **Bảo toàn evidence:** EventId, requestId, traceId, sessionId, outbox, DB transaction, provider/job logs; giới hạn người truy cập.
2. **Xác minh AuthN:** Actor thật U-S01, humanId, assurance, issuer/audience/token session có hợp lệ?
3. **Xác minh session:** IMP-701 thuộc actor/subject nào, tenant, case, allowed actions, expiry, status và version thời điểm đó?
4. **Xác minh approval:** Ai cho phép mở phiên, có SoD/consent/step-up bắt buộc không?
5. **Xác minh policy:** PDP đã dùng action/resource/tenant nào, policyVersion và attributeVersion có mới không?
6. **Xác minh resource:** I-101 thực thuộc tenant/project nào, ai owner, status/version và field nào bị tác động?
7. **Đối soát outcome:** Domain DB/ledger có commit không, worker/provider call có xảy ra không?
8. **Kiểm tra race:** Revoke hoặc role change có tới trước commit, nhưng event collector nhận trễ không?
9. **Kiểm tra đường bypass:** REST, GraphQL, internal API, batch, export và queue có chung enforcement không?
10. **Kiểm tra privacy:** Có dữ liệu nhạy cảm nào bị phát hành, cache hoặc log không?
11. **Đánh giá ảnh hưởng:** Các tài nguyên/tenant/field bị ảnh hưởng thực, không dựa hoàn toàn trên event lỗi.
12. **Ứng phó:** Revoke/lock session hoặc account theo mức độ và quy trình, thu hồi URL/file, bổ sung monitor/test và ghi incident.

**Không kết luận chỉ từ IP hoặc user agent**: IP dùng chung, NAT, VPN và thiết bị được dùng chung. Các tín hiệu hỗ trợ điều tra, không thay danh tính đã được xác thực. Nếu audit thiếu event, cũng không tự khẳng định không có side effect; phải đối soát source-of-truth.

### 24.1. Một timeline cần phân loại rõ

~~~text
09:00 ImpersonationStarted IMP-701 v1
09:05 DataReturned D-101 (Permitted)
09:06 UseDenied document:update D-101
09:10 ImpersonationJobSubmitted JOB-801
09:15 ImpersonationRevoked IMP-701 v2
09:20 JobExecutionBlocked JOB-801 (SESSION_REVOKED)
~~~

Timeline này cho thấy job đã **được gửi** lúc 09:10 không có nghĩa được **thực thi** trước revoke. Cần từng event có trạng thái chính xác.

## 25. Các lỗi triển khai phổ biến

### Lỗi 1: Thay actor bằng target

Code sửa **req.user=targetUser** rồi mọi log/permission dùng target. Kết quả vừa giả lịch sử, vừa có thể trao quyền vượt scope. **Sửa:** Giữ authenticated actor riêng và trusted impersonation context chứa effective subject.

### Lỗi 2: Ghi audit chỉ theo actor

Nếu chỉ ghi U-S01, team không biết U-C17 nào bị truy cập. **Sửa:** Ghi effectiveSubjectId, sessionId và tenant đã xác minh.

### Lỗi 3: Ghi audit chỉ theo effective subject

Nếu chỉ ghi U-C17, actor thật U-S01 bị che. **Sửa:** Ghi cả hai với tên trường rõ nghĩa.

### Lỗi 4: Tin X-Impersonate-User từ client

Client đổi target hoặc tenant rồi bypass support authorization. **Sửa:** Server resolve session, policy và membership, không coi header là bằng chứng quyền.

### Lỗi 5: Session ID tồn tại là Permit

Kẻ gọi biết IMP-701 có thể dùng mọi action. **Sửa:** Kiểm tra actor binding, trạng thái, action/resource/tenant, expiry và PEP.

### Lỗi 6: Chỉ ẩn nút trong UI

Support không thấy nút Delete nhưng gọi API DELETE trực tiếp. **Sửa:** Deny tại server tất cả đường truy cập, kể cả GraphQL/microservice/worker.

### Lỗi 7: Audit Started trước khi session active commit

DB thất bại nhưng event nói đã cấp phiên. **Sửa:** Transactional outbox và ngữ nghĩa event phân biệt decision với commit.

### Lỗi 8: Log ActionCommitted khi PDP vừa Permit

UPDATE sau đó rollback. **Sửa:** Event domain commit được ghi ở transaction hoặc dựa trên bằng chứng commit, không phải PDP decision.

### Lỗi 9: Dùng cached target roles như đặc quyền support

Support thừa hưởng quyền Admin của target. **Sửa:** Policy riêng/constrained intersection, cấm action nhạy cảm, revoke/freshness.

### Lỗi 10: SoD dựa trên effectiveSubjectId

U-S01 tự approve hành động do chính U-S01 đề nghị, thông qua target U-C17. **Sửa:** Kiểm tra realHumanId và conflict-of-interest.

### Lỗi 11: Worker chỉ ghi executor

Audit có W-3 nhưng không có requester U-S01, target U-C17 hoặc IMP-701. **Sửa:** Job provenance và audit correlation.

### Lỗi 12: Worker tin job queued trước revoke

Phiên bị Ended nhưng export vẫn chạy. **Sửa:** Reauthorize tại execute hoặc lease có revoke/expiry được phê duyệt.

### Lỗi 13: Cache theo effectiveSubjectId duy nhất

Response của khách hàng đăng nhập thật bị trả cho support agent hoặc ngược lại. **Sửa:** Partition theo actor/session/tenant/action/field/policy hoặc không cache.

### Lỗi 14: Audit API lộ sự kiện tenant khác

Một support agent đọc eventId của khách hàng khác. **Sửa:** Scope object/field/tenant trên audit query và export.

### Lỗi 15: Raw token trong audit

Log ngẫu nhiên trở thành kho credential. **Sửa:** Redaction và data minimization, phân quyền audit sink.

### Lỗi 16: Revoke chỉ xóa UI state

Backend session còn active và token vẫn được Permit. **Sửa:** Server-side session status/version/freshness và chặn sau revoke.

### Lỗi 17: Event đến sai thứ tự

ImpersonationStarted v1 đến sau Revoked v2 làm cache bật lại phiên. **Sửa:** Sequence/version monotonic và reconciliation.

### Lỗi 18: Hai account cùng humanId được tính hai người

Support agent tự mở và approve qua tài khoản phụ. **Sửa:** Identity linking tin cậy và SoD theo human.

### Lỗi 19: Phân loại mọi lỗi là “permission denied”

PDP timeout bị ghi như caller cố ý vượt quyền. **Sửa:** Ghi Deny vs Indeterminate/unavailable và enforcement outcome riêng.

### Lỗi 20: Quy kết từ log thiếu sự kiện

Không tìm thấy ActionCommitted rồi suy chắc chắn không có UPDATE. **Sửa:** Kiểm tra domain DB, outbox, provider và audit pipeline health.

## 26. Ma trận kiểm thử Audit actor và subject

Dữ liệu giả: U-S01/H-S01 là support actor, U-C17/H-C17 là target T-ALPHA, U-C70 thuộc T-BETA; IMP-701 active trong T-ALPHA/P-10 chỉ cho read/inspect. D-101 thuộc T-ALPHA/P-10; D-102 thuộc P-20; D-201 thuộc T-BETA/P-90. Test chỉ trên môi trường được phép.

| # | Tình huống | Kết quả mong đợi |
|---|---|---|
| 1 | Agent chưa AuthN xin start impersonation | Chặn, không active session |
| 2 | U-S01 xin start hợp lệ cho U-C17 | Started sau commit, ghi cả actor/subject |
| 3 | U-S01 thiếu support:impersonate | Deny, không cấp session |
| 4 | U-S01 chọn target U-C70 tenant B ngoài scope | Deny, không lộ dữ liệu |
| 5 | Request body khai realActorId=U-A09 | Không thay actor đã AuthN |
| 6 | Request body khai effectiveSubjectId rồi gửi sessionId khác | Server dùng subject từ session record |
| 7 | Body khai approvedBy hoặc isApproved=true | Không tự hợp thức hóa approval |
| 8 | Support case không thuộc agent | Không active session |
| 9 | Support case đã đóng | Không start/use nếu policy cấm |
| 10 | Target là privileged account bị policy cấm | Deny |
| 11 | Actor thiếu step-up bắt buộc | Deny |
| 12 | Approval required chưa hoàn tất | Pending, chưa active |
| 13 | Approval bởi chính requester khi SoD cấm | Deny |
| 14 | Session Started nhưng DB transaction rollback | Không có Started COMMITTED |
| 15 | Session ID đoán được nhưng actor khác | Deny, không use |
| 16 | Session active của U-S01 nhưng token U-S99 | Deny |
| 17 | U-S01 GET D-101 trong P-10 | Permit nếu object/field policy thỏa |
| 18 | Audit read D-101 | realActor=U-S01, effective=U-C17, IMP-701 |
| 19 | U-S01 PATCH D-101 với read-only session | Deny và DB không đổi |
| 20 | U-S01 GET D-102 thuộc P-20 | Deny, không trả metadata |
| 21 | U-S01 GET D-201 tenant B | Deny/404, không cross-tenant |
| 22 | Header X-Impersonate-User tự đổi U-C70 | Không đổi target trusted |
| 23 | Header X-Tenant-ID tự đổi T-BETA | Không mở scope |
| 24 | Body gửi isAdmin=true | Không tăng quyền |
| 25 | Actor có quyền support nhưng target thiếu document:read | Deny theo policy intersection đã chọn |
| 26 | Target có GlobalAdmin, actor chỉ có read-only support | Không tự có GlobalAdmin |
| 27 | Resource được xem nhưng field salary bị cấm | DTO không chứa salary |
| 28 | GraphQL alias/nested field nhạy cảm | Field authz vẫn áp dụng |
| 29 | GraphQL mutation bypass REST PEP | Test FAIL nếu side effect |
| 30 | Gọi internal API bằng workload credential | Vẫn kiểm tra acting-as policy/scope |
| 31 | Session hết hạn, scheduler chưa đánh dấu expired | PEP Deny dựa trên thời gian |
| 32 | Agent bấm End trên UI nhưng server không đổi state | Test FAIL |
| 33 | Session Ended nhưng request cũ dùng lại ID | Deny |
| 34 | Session Revoked trước request | Deny |
| 35 | Revoked sau PDP Permit nhưng trước update | Consistency/fence ngăn vượt contract |
| 36 | Target membership bị thu hồi | Không dùng cached target grant quá hạn |
| 37 | Actor mất support role | Deny theo freshness contract |
| 38 | Policy version mới cấm action | Không chấp nhận stale Permit |
| 39 | PDP/PIP unavailable khi start | Indeterminate/fail closed |
| 40 | PDP/PIP unavailable khi use | Không trả dữ liệu nhạy cảm trái contract |
| 41 | Decision Deny nhưng enforcementOutcome COMMITTED | Test FAIL: sai bảo mật |
| 42 | API trả 403 nhưng DB đã UPDATE | Test FAIL |
| 43 | Event ActionCommitted khi transaction rollback | Test FAIL |
| 44 | Event UseEvaluated Permit nhưng handler trả 409 conflict | Audit không được gọi commit |
| 45 | DataReturned log chứa nội dung tài liệu | Test FAIL: data minimization |
| 46 | Audit event chứa raw JWT/cookie | Test FAIL |
| 47 | Log có actor=U-C17 nhưng actual actor=U-S01 | Test FAIL: attribution |
| 48 | Audit thiếu effective subject trong session active | Test FAIL: thiếu provenance |
| 49 | Audit Started thiếu session scope/expiry | Không đủ căn cứ, schema test fail |
| 50 | Audit Deny do cross-tenant tiết lộ tên khách hàng B | Không leak qua public response |
| 51 | Audit query event T-BETA bởi TenantAuditor A | Deny |
| 52 | Audit export nhiều tenant bằng quyền tenant A | Deny |
| 53 | Cache theo U-C17 trả response cho support khác | Không reuse trái scope |
| 54 | Shared CDN cache response impersonation | Không lộ response sai actor/tenant |
| 55 | Hai tab browser chuyển target | Mỗi request giữ đúng actor/session binding |
| 56 | Start session v1 rồi revoke v2, event v1 đến sau | Không kích hoạt lại |
| 57 | Job submitted khi IMP-701 active, chạy sau revoke | Block/re-authorize theo contract |
| 58 | Job execution audit chỉ có W-3 | Test FAIL nếu mất requester/subject |
| 59 | Một outbox event publish hai lần | Dedup, không đếm đôi action |
| 60 | Hai actions trong một request, cùng requestId | EventIds riêng, không gộp |
| 61 | Network timeout sau DB commit | Audit/outbox và idempotency không báo commit giả |
| 62 | Audit outbox bắt buộc lỗi | Transaction rollback hoặc fail-safe |
| 63 | Collector lag sau outbox commit | Alert/retry, không xóa outbox sớm |
| 64 | Service B tin X-Actor do client chèn | AuthN/trust boundary chặn |
| 65 | OBO token sai audience | Không xem là verified provenance |
| 66 | Support agent self-approve qua subject khác | SoD theo realHumanId chặn |
| 67 | Support agent có hai user accounts cùng humanId | Không đếm thành hai người |
| 68 | Customer truy vấn lịch sử impersonation của mình | Chỉ thông tin được policy công bố |
| 69 | Support manager tìm audit theo actor | Trả phiên đúng scope và retention |
| 70 | Incident investigator tìm theo subject và session | Liên kết đầy đủ request/decision/outcome |
| 71 | Resource đổi tenant sau metadata read | Không trả dữ liệu cross-tenant |
| 72 | JSON response contains isTenantAdmin restricted | Không lộ field qua impersonation |
| 73 | Action tạo signed URL rồi session Ended | URL expiry/revoke đúng policy |
| 74 | Audit writer có UPDATE/DELETE trên log | Configuration test fail |
| 75 | Hash chain bị sửa event nhưng checkpoint bảo vệ | Verification phát hiện |
| 76 | Event timing lệch giữa region | Điều tra dùng version/causation, không suy bừa |
| 77 | Session token do client tái phát sau terminate | Không Permit nhờ revoke/version |
| 78 | Audit reason PIP timeout bị ghi NO_PERMISSION | Test FAIL: phân loại sai |
| 79 | API không có impersonation nhưng log effectiveSubject=actor | Schema/semantics vẫn nhất quán |
| 80 | Admin đổi support policy để tự mở privilege | PAP governance/audit riêng |
| 81 | Batch export với item thuộc tenant khác | Chỉ output item được phép hoặc atomic block |
| 82 | Impersonation support cố đổi tenantId resource | Không thực thi field update cấm |

### 26.1. Kiểm thử audit và domain outcome cùng lúc

Một test không đủ nếu chỉ assert HTTP 403/200. Hãy kiểm tra:

- Actor ID và subject ID trong audit **khác nhau đúng lúc** impersonation.
- Session ID, tenant, action, resource và policy version đúng.
- Dữ liệu response không có field ngoài quyền.
- UPDATE/DELETE/EXPORT/QUEUE không xảy ra khi Deny.
- Action đã commit có audit/outbox và correlation đáng tin.
- Job submitted chưa được ghi là job executed.
- Event dedup và state version không làm hồi sinh phiên revoked.
- Audit reader không vượt tenant, case hoặc field sensitivity.
- Audit payload không chứa token/cookie/PII không cần.

## 27. Ví dụ kiểm thử tích hợp

~~~ts
describe("Impersonation actor and subject audit", () => {
  it("attributes a read to the support actor, not the customer", async () => {
    const result = await request(app)
      .get("/api/support/impersonation/IMP-701/documents/D-101")
      .set("Authorization", "Bearer TEST_SUPPORT_U_S01");

    expect(result.status).toBe(200);
    const event = await testAudit.findByRequestResource("D-101");
    expect(event.realActorId).toBe("U-S01");
    expect(event.effectiveSubjectId).toBe("U-C17");
    expect(event.impersonationSessionId).toBe("IMP-701");
  });

  it("cannot write through a read-only impersonation", async () => {
    const before = await testDb.readDocument("T-ALPHA", "D-101");
    const result = await request(app)
      .patch("/api/support/impersonation/IMP-701/documents/D-101")
      .set("Authorization", "Bearer TEST_SUPPORT_U_S01")
      .send({ title: "forbidden" });

    expect([403, 404]).toContain(result.status);
    expect(await testDb.readDocument("T-ALPHA", "D-101")).toEqual(before);
    expect(await testAudit.committedUpdatesFor("D-101")).toBe(0);
  });

  it("rejects using another actor's impersonation session", async () => {
    const result = await request(app)
      .get("/api/support/impersonation/IMP-701/documents/D-101")
      .set("Authorization", "Bearer TEST_SUPPORT_U_S99");

    expect([403, 404]).toContain(result.status);
    expect(result.text).not.toContain("PRIVATE_DOCUMENT_CONTENT");
  });

  it("does not resume a revoked impersonation from stale cache", async () => {
    await testFixture.revokeImpersonation("IMP-701");

    const result = await request(app)
      .get("/api/support/impersonation/IMP-701/documents/D-101")
      .set("Authorization", "Bearer TEST_SUPPORT_U_S01");

    expect([403, 404]).toContain(result.status);
    expect(await testAudit.committedUpdatesFor("D-101")).toBe(0);
  });

  it("prevents a tenant auditor from reading another tenant's event", async () => {
    const result = await request(app)
      .get("/api/impersonation-audit/AUD-T-BETA-1")
      .set("Authorization", "Bearer TEST_AUDITOR_ALPHA");

    expect([403, 404]).toContain(result.status);
    expect(result.text).not.toContain("PRIVATE_T_BETA_AUDIT");
  });
});
~~~

**TEST_SUPPORT... và TEST_AUDITOR... là placeholders**; cần fixtures thật được phép trên môi trường test. Với hoạt động read, event audit có thể xuất hiện bất đồng bộ sau outbox publish; test cần đợi điều kiện theo contract hoặc kiểm tra outbox authoritative thay vì giả định collector đã nhận ngay sau HTTP response.

## 28. Bài tập thực hành: điều tra phiên hỗ trợ truy cập sai

Hệ thống có:
- **Support actor U-S01**, human H-S01, assigned CASE-901.
- **Effective subject U-C17**, thuộc T-ALPHA.
- **IMP-701** được cấp để đọc project P-10, không được update.
- **D-101** thuộc T-ALPHA/P-10; **D-201** thuộc T-BETA.
- Worker W-3 xử lý các export jobs khi được giao.

Các log hiện tại:

~~~json
[
  {
    "at": "09:00:00Z",
    "userId": "U-C17",
    "event": "login-as",
    "status": "success"
  },
  {
    "at": "09:05:00Z",
    "userId": "U-C17",
    "event": "document:update",
    "resourceId": "D-101",
    "status": "success"
  },
  {
    "at": "09:10:00Z",
    "userId": "W-3",
    "event": "export",
    "resourceId": "D-201",
    "status": "accepted"
  }
]
~~~

### 28.1. Câu hỏi

1. Tại sao **userId=U-C17** không chứng minh khách hàng đăng nhập hoặc tự sửa?
2. Bạn cần ít nhất **12 trường bổ sung** nào để điều tra event document:update?
3. Nếu IMP-701 chỉ cho read, event update “success” gợi ý những khả năng lỗi nào?
4. Làm sao kiểm tra hành động update thật sự commit, hay status chỉ là HTTP result?
5. Tại sao export D-201 của T-BETA có thể là cross-tenant violation?
6. Worker W-3 có phải actor con người đã yêu cầu export không?
7. Khi session revoked trước lúc worker chạy, hệ thống phải xử lý theo contract nào?
8. Đề xuất schema event cho Start, UseDenied và ActionCommitted.
9. Những dữ liệu nào cần redact khi xuất audit cho khách hàng?
10. Viết ít nhất tám integration tests bao gồm actor spoof, session hijack, audit BOLA và rollback.

### 28.2. Gợi ý đáp án

**1.** Trường userId đang mơ hồ và có thể là effectiveSubject, không phải authenticated actor. Cần realActorId và AuthN context từ nguồn tin cậy.

**2.** eventId, schemaVersion, realActorId, actorHumanId, effectiveSubjectId, sessionId/version, verifiedTenantId, supportCaseId, action, resourceType/resourceId, decisionId/effect, reasonCode, policyVersion, enforcementOutcome, transactionId, requestId.

**3.** Có thể API ghi bypass PEP, session bị nới scope trái phép, cache quyết định sai hoặc audit dùng nhầm “success” cho action chưa commit. Không kết luận ngay là sửa thành công khi chưa đối soát DB.

**4.** Dùng resource version before/after, domain transaction record/outbox, data change history và idempotency correlation.

**5.** Phiên chỉ ở T-ALPHA/P-10; D-201 thuộc T-BETA. Tenant/resource scope bắt buộc đối chiếu ở server cho mọi job/export.

**6.** W-3 chỉ là executor; audit cần requestedByActor U-S01, subject U-C17, impersonation session và jobId.

**7.** Thường re-authorize tại execute; nếu dùng lease độc lập phải có scope/expiry/revoke chính thức. Không tự cho phép vì queued trước.

**8.** Start event sau session commit; UseDenied có actor/subject/reason/BLOCKED; ActionCommitted có decision + transaction IDs và source resource.

**9.** Token, cookie, case private notes, địa chỉ/ID nhạy cảm và field ngoài quyền; subject có thể xem lịch sử phiên theo policy nhưng không mặc nhiên xem mọi investigation note.

**10.** Direct API PATCH, GraphQL mutation, forged headers, alternate actor, wrong tenant, stale cache/revoke, worker job forged, audit event cross-tenant, missing policy, audit outbox failure và no side effect.

## 29. Checklist triển khai Audit actor và subject

- [ ] Định nghĩa actor thật, authenticated principal, effective subject, target và executor tường minh.
- [ ] Giữ actor thật trong authentication context, không thay bằng target.
- [ ] Mỗi phiên impersonation có ID, actor binding, target, tenant, scope, purpose, expiry và version.
- [ ] Phân biệt start permission với quyền use cho từng action/resource/field.
- [ ] Có approval/consent/step-up/SoD cho phiên theo mức rủi ro đã thiết kế.
- [ ] Target privileged account/action nhạy cảm bị Deny hoặc dùng workflow riêng.
- [ ] Mọi request verify actor, session active, tenant/object scope và freshness.
- [ ] Actor và effective subject lấy từ nguồn server, không tin body/header tùy ý.
- [ ] Audit ghi event Start/Denied/Use/End/Revoke/Expire theo semantics rõ.
- [ ] Audit phân biệt Permit/Deny/Indeterminate và domain outcome.
- [ ] Event Started chỉ ghi sau session active commit.
- [ ] Event ActionCommitted chỉ ghi cho thay đổi đã commit.
- [ ] Có requestId, decisionId, sessionId, jobId, transactionId và policyVersion khi cần.
- [ ] Identity provenance trên API Gateway, OBO và microservice được bảo vệ.
- [ ] GraphQL, REST, internal API, CLI, batch, import/export và worker dùng cùng policy.
- [ ] Job background giữ requestedBy actor, effective subject, session và executor khác nhau.
- [ ] Revoke/expiry có hiệu lực tại PEP, không chỉ ở UI.
- [ ] Không dùng cache Permit/response ngoài context actor + subject + session + tenant.
- [ ] SoD dựa vào realHumanId, không bị bypass bởi impersonated userId.
- [ ] Audit schema có eventId/sequence/schemaVersion và các trường typed.
- [ ] Outbox/collector có retry, dedup, ordering và alert.
- [ ] Audit writer append-only, reader theo tenant/object/field, retention policy.
- [ ] Không log raw token, cookie, OTP, signed URL hoặc payload riêng tư không cần.
- [ ] Integrity controls theo threat model, không tuyên bố hash chain chống admin tuyệt đối.
- [ ] Có monitoring cho cross-tenant, denied write, privileged use, session revoke lag.
- [ ] Có runbook điều tra actor/subject/provenance/side effect.
- [ ] Kiểm thử actor spoof, target spoof, session misuse và stale identity.
- [ ] Kiểm thử GraphQL/internal bypass, job sau revoke, event delivery duplicate.
- [ ] Kiểm tra response, DB, queue, cache, file, provider và audit sau Deny.

## Ghi nhớ

**Audit actor và subject khi impersonation phải ghi được hai sự thật đồng thời: ai thực sự thao tác và họ đang hành động trong ngữ cảnh của ai.** **Real actor** không biến mất khi UI “View as” một tài khoản khác; **effective subject** không tự là một bằng chứng quyền. Để một request được thực thi, server cần xác minh session act-as, permission của actor, điều kiện của target, tenant/object/field scope, SoD, thời hạn, revoke và policy version.

Hãy thiết kế audit theo **request → decision → enforcement outcome**, phân biệt Started/Permit/Submitted với **Committed/DataReturned**; liên kết actor, subject, session, action, resource, tenant, request/decision/transaction/job ID qua event có cấu trúc. Giới hạn quyền đọc audit, không log secret và kiểm thử rằng **Deny không tạo side effect**, kể cả khi hệ thống có GraphQL, worker, OBO, cache hoặc session đã bị thu hồi.
