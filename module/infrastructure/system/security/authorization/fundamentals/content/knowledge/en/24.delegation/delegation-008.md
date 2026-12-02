# Delegation audit: kiểm toán vòng đời và việc sử dụng quyền ủy quyền

Một quản lý tài chính nghỉ phép và ủy quyền cho đồng nghiệp duyệt hóa đơn trong **ba ngày**, giới hạn **tenant T-ALPHA**, **project P-10** và số tiền không quá **10 triệu VND**. Hai ngày sau xuất hiện một lệnh duyệt hóa đơn mà người quản lý khẳng định mình không thực hiện. Nếu log chỉ ghi **approvedBy=U-29** hoặc **role=Approver**, đội vận hành có thể không trả lời được: Ai thực sự đăng nhập? Ai đã cấp ủy quyền? Quyền có còn hiệu lực? Hóa đơn thuộc tenant nào? PDP đã đánh giá chính sách nào? Lệnh duyệt có thật sự được ghi vào database hay chỉ được API chấp nhận?

**Delegation audit** là hoạt động ghi nhận, bảo vệ, liên kết và khai thác bằng chứng về **quá trình cấp, thay đổi, chấp nhận (nếu cần), sử dụng, từ chối, thu hồi và kết thúc ủy quyền**. Một bản ghi kiểm toán tốt cần phân biệt **người ủy quyền (delegator)**, **người nhận ủy quyền (delegate)**, **người thật hoặc workload đang thực thi (actual actor)**, **chủ thể được đại diện (effective/on-behalf-of subject)**, **phạm vi quyền** và **kết quả thực thi thực tế**.

**Nguyên tắc nền tảng:** Bản ghi audit chứng minh hệ thống đã ghi nhận một sự kiện; **audit không tự cấp quyền**. Mỗi request dùng delegation vẫn cần được **xác thực và phân quyền tại server**, đối chiếu subject – action – resource – context, tenant và quyền trên object. Cần liên kết audit với quyết định PEP/PDP và với thay đổi trạng thái thực tế để tránh log “cho phép” trong khi giao dịch không commit hoặc ngược lại.

Bài thuộc chương **Delegation** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**: nền tảng xác thực/phân quyền, RBAC và ABAC, object-level/tenant authorization, quản lý policy, kiểm toán và kiểm thử lỗ hổng truy cập.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **delegation audit** và vì sao ghi **userId/action** đơn thuần không đủ để điều tra hành động nhân danh người khác.
2. Phân biệt **delegator**, **delegate**, **actual actor**, **effective subject**, **target principal**, **workload** và người phê duyệt.
3. Thiết kế danh mục sự kiện: request/grant/accept/use/deny/revoke/expire/suspend/modify và các trạng thái thực thi.
4. Ghi chính xác **scope** theo tenant, action, resource, thời gian, mục đích, policy version và chứng cứ approval khi cần.
5. Liên kết **authentication context → authorization decision → enforcement outcome → domain side effect** bằng các ID tin cậy.
6. Dùng append-only audit/outbox, transaction, idempotency, ordering và bảo vệ toàn vẹn với giới hạn thực tế.
7. Không log token/secret hoặc payload nhạy cảm; áp dụng least privilege, retention, privacy và phân quyền đọc audit.
8. Theo dõi ủy quyền lồng nhau, impersonation, on-behalf-of, job nền, khóa API, revoke và attribute freshness.
9. Xây dựng ví dụ PostgreSQL, TypeScript, JSON, Mermaid và bộ kiểm thử đảm bảo **Deny không có side effect**.
10. Điều tra một sự kiện nghi ngờ mà không suy diễn quá mức từ log thiếu dữ liệu hoặc đồng hồ không đồng bộ.

## 2. Ôn lại: delegation là gì và audit nằm ở đâu?

**Delegation (ủy quyền)** là việc một chủ thể có thẩm quyền cấp hoặc cho phép chủ thể khác thực hiện **một tập hành động được giới hạn** theo hợp đồng, trong một khoảng thời gian hoặc điều kiện nhất định. Nó không có nghĩa người nhận trở thành người ủy quyền, được sao chép toàn bộ role hay được bỏ qua policy.

Một delegation grant ví dụ:

~~~text
delegationId: DEL-701
tenantId: T-ALPHA
delegator: U-17
delegate: U-29
allowedActions: [invoice:read, invoice:approve]
resourceScope: project P-10
maxAmountMinor: 10000000
validFrom: 2026-12-01T00:00:00Z
expiresAt: 2026-12-04T00:00:00Z
status: active
~~~

Khi U-29 gọi **invoice:approve** trên I-101 thuộc P-10, PDP vẫn phải xác minh grant này còn hiệu lực và đủ cụ thể; hóa đơn phải thuộc đúng tenant/project, số tiền đáp ứng hạn mức, người gọi không bị cấm tự duyệt, và **không có explicit Deny ưu tiên**.

**Delegation audit** trả lời thêm: grant DEL-701 được ai yêu cầu/cấp, đã qua approval gì, được dùng lúc nào, ai thực sự gọi, PDP quyết định ra sao, thay đổi dữ liệu có được commit không, đã bị thu hồi khi nào, và các sự kiện có đáng tin để điều tra không.

### 2.1. Delegation khác role assignment và impersonation

| Khái niệm | Bản chất | Cần ghi audit |
|---|---|---|
| **Role assignment** | Gán role/permission trong scope cho một principal | Ai gán, role nào, scope, thời hạn, approval, revoke |
| **Delegation grant** | Ủy quyền có phạm vi từ delegator tới delegate | Hai chủ thể, nguồn quyền, action/resource, thời gian, chain |
| **Impersonation** | Hành động thay mặt hoặc trong phiên giả lập của user khác | **Real actor** và **effective subject**, lý do, scope |
| **On-behalf-of (OBO)** | Workload thay mặt user đi qua nhiều service | User gốc, client/workload, audience, token exchange context, chain |
| **Share/ACL grant** | Cho principal quyền đối với object | Ai cấp share, object, quyền, tenant, thay đổi/revoke |
| **Audit event** | Bản ghi về hành động và kết quả | Không phải grant hoặc token có thể sử dụng |

Một hệ thống có thể vừa dùng delegation vừa có role assignment, share và OBO. Không gộp tất cả thành **role=Admin** trong log; điều đó làm mất đường giải thích vì sao một action được Permit.

### 2.2. Audit khác operational log

**Operational log** giúp chẩn đoán timeout, latency, exception, retry. **Security audit** cần cấu trúc có thể truy vấn và bảo vệ: danh tính, quyền, đối tượng, căn cứ quyết định, phiên bản policy, thay đổi và outcome. Không nên lấy toàn bộ log debug làm audit vì chứa secret, khó bảo đảm tính toàn vẹn và retention.

## 3. Tình huống xuyên suốt: kế toán và hai tenant

Giả sử nền tảng thanh toán SaaS có dữ liệu giả:

| Principal | Identity | Tenant, role | Diễn giải |
|---|---|---|---|
| U-17 / An | Human H-17 | FinanceManager T-ALPHA | Delegator |
| U-29 / Bình | Human H-29 | FinanceStaff T-ALPHA | Delegate |
| U-34 / Chi | Human H-34 | FinanceReviewer T-ALPHA | Approver độc lập nếu policy yêu cầu |
| U-70 / Dũng | Human H-70 | FinanceStaff T-BETA | Không thuộc grant T-ALPHA |
| W-9 / billing-worker | Workload | Job processor hạn chế | Thực thi job, không phải human thứ hai |

Tài nguyên:

| Invoice | Tenant | Project | AmountMinor | Creator | Status |
|---|---|---|---:|---|---|
| I-101 | T-ALPHA | P-10 | 5.000.000 | U-34 | pending |
| I-102 | T-ALPHA | P-10 | 15.000.000 | U-34 | pending |
| I-103 | T-ALPHA | P-20 | 3.000.000 | U-34 | pending |
| I-201 | T-BETA | P-90 | 2.000.000 | U-70 | pending |

Grant DEL-701 cho Bình: chỉ invoice:read/approve, chỉ P-10, tối đa 10.000.000 minor units, trong thời gian hiệu lực và khi hai principal vẫn đáp ứng policy.

| Sự kiện sử dụng | Quyết định giả định | Audit phải thể hiện |
|---|---|---|
| Bình duyệt I-101 | Có thể Permit | Actual actor U-29, delegator U-17, DEL-701, I-101, commit |
| Bình duyệt I-102 | Deny do vượt amount | Scope kiểm tra, reason, không có side effect |
| Bình duyệt I-103 | Deny do sai project | Resource thực P-20, không ghi sai là P-10 |
| Bình duyệt I-201 | Deny cross-tenant | T-ALPHA grant không áp dụng T-BETA |
| An tự duyệt I-101 qua session của Bình | Phụ thuộc actor identity, thường vi phạm SoD | Real actor khác effective identity phải được kiểm tra |
| Worker thực thi job của Bình sau revoke | Không tự Permit vì job đã queued | Job, delegated actor, revoke/version và outcome |

**Mục đích của audit không chỉ đếm lần sử dụng grant**. Nó phải chứng minh những yêu cầu bị từ chối **không biến thành ghi dữ liệu** và những thao tác đã thực hiện có căn cứ quyền hợp lệ tại thời điểm được định nghĩa.

## 4. Những câu hỏi một hệ thống audit phải trả lời được

Khi điều tra một thao tác nhân danh người khác, đội bảo mật cần xác định:

1. **Ai thực sự thực hiện request?** User thực, workload hay service đã xác thực?
2. **Nhân danh ai?** Có effective subject hoặc delegator nào được sử dụng để xét quyền?
3. **Ai cấp delegation?** Grant có thật, có permission grant, phê duyệt và evidence thích hợp?
4. **Grant cho phép điều gì?** Actions, object, tenant, mục đích, hạn mức và validity window?
5. **Quyền có còn hợp lệ không?** Grant status/version, membership, role, policy và revocation?
6. **Yêu cầu muốn làm gì?** Action, resourceType, resourceId và thuộc tính quan trọng?
7. **PDP/PEP đã quyết định gì?** Permit, Deny, NotApplicable, Indeterminate cùng reason?
8. **Điều gì thực sự xảy ra?** DB updated, job queued, file exported, provider called hay rollback?
9. **Có chain hoặc actor khác không?** Proxy, OBO token exchange, nested delegation, impersonation?
10. **Dấu vết có còn toàn vẹn?** Audit writer, commit, event ordering, hash/checkpoint và quyền truy cập?
11. **Có vi phạm dữ liệu riêng tư không?** Token, secret, nội dung hóa đơn có bị log quá mức?
12. **Có thể chứng minh không có side effect trái quyền?** Đối chiếu transaction, queue, ledger và output.

Một event đơn lẻ hiếm khi trả lời đủ. Thiết kế cần **correlation ID và resource identity nhất quán** giữa từng điểm.

## 5. Những danh tính phải phân biệt

Trong delegation, **actor** là từ rất dễ gây mơ hồ. Nên quy ước rõ trong schema.

| Trường | Ví dụ | Ý nghĩa |
|---|---|---|
| **authenticatedPrincipalId** | U-29 | Principal vượt qua AuthN tại entry point |
| **realActorId / realHumanId** | U-29 / H-29 | Người thực đang thao tác; hữu ích khi impersonation |
| **delegatorId** | U-17 | Người hoặc entity đã ủy quyền |
| **delegateId** | U-29 | Principal được cấp delegation |
| **effectiveSubjectId** | U-17 | Subject có ngữ nghĩa được đại diện, nếu mô hình policy cần |
| **requesterId** | U-29 | Ai tạo job/request; có thể khác executor |
| **executorWorkloadId** | W-9 | Workload thực thi bất đồng bộ |
| **approverId** | U-34 | Người duyệt delegation nếu cần |
| **targetPrincipalId** | U-70 | Người nhận role/quyền nếu action là cấp quyền |
| **tenantId** | T-ALPHA | Tenant đã xác minh áp dụng quyết định |

**Không phải hệ thống nào cũng có effectiveSubjectId=delegatorId.** Một số mô hình đánh giá quyền dựa trên grant được trao cho delegate, không giả làm delegator. Nếu dùng effective subject, cần ghi rõ semantic và bảo đảm log luôn có **real actor** để tránh quy hết hành động của delegate cho delegator.

### 5.1. Real actor và effective subject trong impersonation

Ví dụ nhân viên hỗ trợ H-34 impersonate U-17 trong một phiên có approval:

~~~text
realActorId: support-U-34
effectiveSubjectId: U-17
impersonationSessionId: IMP-901
authorizationSource: support-impersonation-grant
reasonCode: SUPPORT_CASE_SCOPED
~~~

Audit **không được chỉ ghi actor=U-17** rồi khiến hệ thống hiểu An tự thực hiện. Mọi thao tác qua phiên impersonation cần có scope, expiry, lý do, người phê duyệt và dấu vết khả năng thu hồi riêng.

### 5.2. Một người có nhiều tài khoản

Hai user IDs có thể thuộc cùng human identity. Với kiểm soát **two-person rule** hoặc chống self-approval, ghi **canonical humanId** khi được thu thập hợp lệ, dùng kiểm tra độc lập thật, không chỉ so hai user IDs. Không suy cùng người dựa trên email/IP một cách thiếu căn cứ.

### 5.3. Không tin client tự khai danh tính

Các trường JSON **delegatorId**, **realActorId**, **approvedBy**, **effectiveSubjectId** hoặc header **X-Acting-As** chưa được xác minh không phải chứng cứ quyền. Chúng có thể là request hint, nhưng identity dùng cho PDP và audit phải đến từ AuthN/token exchange/authorization service tin cậy.

## 6. Danh mục sự kiện Delegation audit

Nên có **event taxonomy** ổn định. Mỗi event phải phân biệt ý định, kết quả quyết định và hiệu quả thực tế.

| Event type minh họa | Thời điểm | Ý nghĩa |
|---|---|---|
| **DelegationRequested** | Có đề nghị cấp ủy quyền | Chưa có quyền dùng |
| **DelegationGrantAuthorized** | PDP cho phép cấp | Quyết định, chưa chắc grant đã commit |
| **DelegationGranted** | Record grant đã commit | Grant được tạo, có scope/version |
| **DelegationAccepted** | Delegate chấp nhận nếu policy yêu cầu | Không tự bỏ qua thời hạn/approval |
| **DelegationModified** | Thay scope/expiry theo workflow | Tăng version, không sửa lịch sử |
| **DelegationSuspended** | Tạm khóa grant | Không Permit trong thời gian suspend |
| **DelegationUseEvaluated** | PDP/PEP xét use | Có decision, chưa chắc side effect |
| **DelegationUsed** | Hành động đã thực thi theo định nghĩa | Gắn domain outcome và transaction |
| **DelegationUseDenied** | PEP chặn request | Reason, không có side effect |
| **DelegationRevoked** | Thu hồi có hiệu lực theo contract | Cần bảo vệ downstream cache/job |
| **DelegationExpired** | Hết cửa sổ hiệu lực, nếu có event | Hết hạn thường cũng được suy từ timestamp |
| **DelegationRejected/Cancelled** | Workflow bị từ chối/hủy | Không tạo quyền ngoài ý muốn |
| **DelegationChainEvaluated** | Có chuỗi delegate nhiều bước | Phải kiểm tra từng hop |
| **DelegationAuditFailure** | Không thể ghi/đẩy evidence | Sự cố vận hành cần xử lý riêng |

Đặt tên theo convention của tổ chức. Điều quan trọng hơn tên là **ngữ nghĩa không nhập nhằng**. Đặc biệt, **Granted không đồng nghĩa Used**, **Permit không đồng nghĩa Committed**, **Accepted không đồng nghĩa Authorized Forever**, và **Expired không luôn đòi scheduler tạo event**.

### 6.1. Sự kiện Expired có thể là trạng thái suy diễn

Grant có **expiresAt=12:00 UTC** hết hạn tự động khi thời gian hiện tại vượt ngưỡng. Hệ thống có thể không ghi event **DelegationExpired** đúng 12:00 mà evaluator vẫn phải Deny sau mốc đó. Audit expiry event nếu có chủ yếu giúp quan sát vòng đời; **không phụ thuộc scheduler chạy đúng giờ mới từ chối grant hết hạn**.

### 6.2. Không log “used” khi chỉ có request

Một PEP có thể ghi **DelegationUseEvaluated effect=Permit** trước khi handler UPDATE. Nếu UPDATE thất bại hoặc transaction rollback, cần **executionOutcome=FAILED/ROLLED_BACK**, không tạo kết luận “delegation đã được sử dụng thành công”. Nên định nghĩa event **DelegationUsed** chỉ cho hiệu quả đã commit hoặc có semantics riêng **ATTEMPTED/COMMITTED**.

## 7. Chuỗi sự kiện hoàn chỉnh của một grant

~~~mermaid
sequenceDiagram
    participant D as Delegator U-17
    participant API as API PEP
    participant PDP as PDP/PIP
    participant DB as Delegation + Invoice DB
    participant O as Audit Outbox
    participant U as Delegate U-29

    D->>API: Grant DEL-701 scope P-10
    API->>PDP: Check delegation:create
    PDP-->>API: Permit theo tenant/action/scope
    API->>DB: Transaction insert grant + outbox
    DB->>O: DelegationGranted
    API-->>D: Grant committed
    U->>API: Approve invoice I-101 using DEL-701
    API->>PDP: Check delegate/action/resource/status
    PDP-->>API: Permit / policyVersion
    API->>DB: Conditional update invoice
    DB->>O: DelegationUsed + domain change
    DB-->>API: Transaction committed
    API-->>U: Approval completed
    D->>API: Revoke DEL-701
    API->>PDP: Check delegation:revoke
    PDP-->>API: Permit
    API->>DB: Mark revoked + audit/outbox
    DB->>O: DelegationRevoked
~~~

**Audit và workflow đi cùng nhau**, nhưng mô hình này không có nghĩa mọi thao tác luôn nằm chung một database. Nếu có hệ thống ngoài DB như payment provider, phải ghi rõ trạng thái pending/confirmed và dùng idempotency/reconciliation.

### 7.1. Mạch sự kiện trong một transaction

Với hành động ghi nhạy cảm, ưu tiên:

1. Xác thực principal và lấy delegation context.
2. Đánh giá quyền sử dụng grant.
3. Kiểm tra object, tenant, action, hạn mức và state.
4. Ghi nghiệp vụ có điều kiện trong transaction.
5. Ghi audit/outbox **trong cùng transaction** nếu thuộc yêu cầu nhất quán.
6. Commit; chỉ sau commit mới publish event bên ngoài.
7. Worker audit collector gửi event với retry/deduplication.

Nếu bước 5 thất bại và audit là điều kiện bắt buộc, transaction phải rollback; không để DB đổi mà báo “audit không ghi được” rồi xem là giao dịch tuân thủ.

## 8. Schema audit event: những trường tối thiểu và hữu ích

Một event envelope có thể gồm:

| Nhóm | Trường | Mục đích |
|---|---|---|
| Identity | eventId, eventType, schemaVersion | Định danh, kiểu và phiên bản event |
| Time | occurredAt, recordedAt | Thời điểm xảy ra và được lưu |
| Correlation | requestId, traceId, jobId, causationId | Liên kết nhiều service |
| Actor | authenticatedPrincipalId, realActorId, actorType | Ai thực sự gọi |
| Delegation | delegationId, delegationVersion, delegatorId, delegateId | Bản ủy quyền cụ thể |
| Acting-as | effectiveSubjectId, chainId, impersonationId | Ngữ nghĩa đại diện/hop |
| Scope | verifiedTenantId, action, resourceType, resourceId | Quyền trên tài nguyên |
| Grant | scopeDigest, validFrom, expiresAt, grantStatus | Ràng buộc quyền |
| Decision | decisionId, effect, reasonCode, policyVersion | Vì sao Permit/Deny |
| Attributes | attributeVersions/freshness metadata | Căn cứ quan trọng |
| Enforcement | enforcementOutcome, domainTransactionId | Side effect thực |
| Approval | approvedBy, approvalId, approvalRevision | Chứng cứ cấp grant nhạy cảm |
| Security | assuranceLevel, clientId, workloadId | Context khi cần và được phép |
| Integrity | eventSequence, previousHash, eventHash | Bằng chứng toàn vẹn có giới hạn |

Một hệ thống không nhất thiết phải lưu mọi trường cho mọi event. **Bắt buộc phải đủ để tái lập logic quan trọng**, bảo vệ dữ liệu cá nhân và có schema/version rõ. Đừng sử dụng cùng một field **actorId** cho cả người ủy quyền, người nhận và executor.

### 8.1. Phân biệt ba loại thời gian

- **occurredAt:** Thời điểm domain/decision thực sự xảy ra theo nguồn tin cậy.
- **recordedAt:** Thời điểm audit storage ghi nhận.
- **publishedAt:** Thời điểm event được gửi thành công cho consumer, nếu có.

Chúng có thể khác nhau do outbox lag, retry hoặc xử lý bất đồng bộ. Không xếp thứ tự sự kiện trên nhiều hệ thống chỉ bằng timestamp nếu không có ordering guarantee; sử dụng **sequence/version** theo entity khi cần.

### 8.2. Resource và tenant phải lấy từ dữ liệu thật

Một request chứa **tenantId=T-BETA** không chứng minh user có authorized tenant T-BETA. Audit nên phân biệt **requestedTenant**, **verifiedTenant** và **resourceTenant** khi khác nhau, không ghi giả là cùng scope. Với object ngoài quyền, không trả resourceTenant/owner cho caller chỉ vì audit nội bộ đã biết.

### 8.3. Reason code và dữ liệu bổ trợ

Reason như **DELEGATION_EXPIRED**, **ACTION_OUT_OF_SCOPE**, **TENANT_MISMATCH**, **NO_DELEGATION_GRANT**, **REVOKED**, **PDP_UNAVAILABLE** giúp điều tra. Tránh gắn bản dump toàn bộ permission, token, PII hoặc policy secret vào mỗi event.

## 9. Ví dụ JSON: cấp và sử dụng delegation

**Sự kiện grant đã commit:**

~~~json
{
  "eventId": "AUD-701",
  "schemaVersion": 1,
  "eventType": "DelegationGranted",
  "occurredAt": "2026-12-01T00:00:00Z",
  "requestId": "req-701",
  "verifiedTenantId": "T-ALPHA",
  "authenticatedPrincipalId": "U-17",
  "realActorId": "U-17",
  "delegatorId": "U-17",
  "delegateId": "U-29",
  "delegationId": "DEL-701",
  "delegationVersion": 1,
  "scope": {
    "allowedActions": ["invoice:read", "invoice:approve"],
    "projectId": "P-10",
    "maxAmountMinor": 10000000
  },
  "validFrom": "2026-12-01T00:00:00Z",
  "expiresAt": "2026-12-04T00:00:00Z",
  "policyVersion": "v13",
  "decision": "Permit",
  "enforcementOutcome": "GRANT_COMMITTED"
}
~~~

**Sự kiện use đã commit:**

~~~json
{
  "eventId": "AUD-702",
  "schemaVersion": 1,
  "eventType": "DelegationUsed",
  "occurredAt": "2026-12-02T08:10:00Z",
  "requestId": "req-702",
  "decisionId": "dec-702",
  "verifiedTenantId": "T-ALPHA",
  "authenticatedPrincipalId": "U-29",
  "realActorId": "U-29",
  "delegatorId": "U-17",
  "delegateId": "U-29",
  "delegationId": "DEL-701",
  "delegationVersion": 1,
  "action": "invoice:approve",
  "resourceType": "Invoice",
  "resourceId": "I-101",
  "resourceVersionBefore": 4,
  "resourceVersionAfter": 5,
  "decision": "Permit",
  "policyVersion": "v13",
  "enforcementOutcome": "COMMITTED",
  "domainTransactionId": "tx-702"
}
~~~

**Sự kiện bị từ chối:**

~~~json
{
  "eventId": "AUD-703",
  "schemaVersion": 1,
  "eventType": "DelegationUseDenied",
  "occurredAt": "2026-12-02T08:11:00Z",
  "requestId": "req-703",
  "verifiedTenantId": "T-ALPHA",
  "realActorId": "U-29",
  "delegatorId": "U-17",
  "delegateId": "U-29",
  "delegationId": "DEL-701",
  "action": "invoice:approve",
  "resourceType": "Invoice",
  "resourceId": "I-102",
  "decision": "Deny",
  "reasonCode": "AMOUNT_OUT_OF_SCOPE",
  "enforcementOutcome": "BLOCKED",
  "policyVersion": "v13"
}
~~~

**Các bản ghi giả định**, không phải event của hệ thống thật. Grant trên minh họa tại thời điểm bắt đầu hiệu lực; nếu phải chờ acceptance thì **status phải là pending**, không được gọi **Granted active** khi chưa có bước bắt buộc.

### 9.1. Không ghi bản sao bearer token

Thay vì lưu **Authorization: Bearer ...**, có thể lưu **tokenId (jti) nếu được phép**, hash tham chiếu đến credential/token do server tính, keyId, issuer/audience và authentication context ở mức cần thiết. Hash token cũng có thể là dữ liệu nhạy cảm/có khả năng liên kết, nên cần retention và quyền đọc; không mặc định hash mọi token rồi log vô thời hạn.

## 10. Quản lý vòng đời delegation qua audit

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Active: Grant approved/committed
    Requested --> Rejected: Policy Deny/approval reject
    Active --> Active: Use/Denied use recorded
    Active --> Suspended: Suspend authorized
    Suspended --> Active: Resume authorized
    Active --> Revoked: Revoke committed
    Suspended --> Revoked: Revoke committed
    Active --> Expired: Time >= expiresAt
    Suspended --> Expired: Time >= expiresAt
    Revoked --> [*]
    Expired --> [*]
    Rejected --> [*]
~~~

**Đây là state machine học thuật**. Nếu có acceptance/dual approval trước khi active, cần thêm các trạng thái. Audit phải ghi **transition thực tế** và không tạo trạng thái mới chỉ vì client gửi **status=active**.

### 10.1. Khi sửa scope: tăng version hay cấp grant mới?

Một số hệ thống cho **DelegationModified v2**; hệ thống rủi ro cao có thể bắt revoke DEL-701 rồi cấp grant DEL-702. Dù cách nào, audit cần giữ phiên bản cũ, lý do, actor, approval mới và **không áp rộng scope từ v1 cho những use đã được xét v1**.

### 10.2. Revoke và thời điểm hiệu lực

Sự kiện **DelegationRevoked** nên mang timestamp/version có thẩm quyền, actor/reason và outcome commit. Sau revoke, các PEP/worker phải ngừng Permit trong **revocation latency contract**. Log “revoked” không chứng minh mọi cache đã invalidated; cần quan sát propagation và test.

### 10.3. Không xóa lịch sử khi grant kết thúc

Xóa record active grant có thể cần theo chính sách dữ liệu, nhưng **lịch sử audit** vẫn có thể phải giữ trong retention window để giải thích các action đã diễn ra. Giữ bằng chứng tối thiểu có kiểm soát, không dùng bảng audit như bảng cấp quyền runtime.

## 11. Authorization cho việc cấp, sử dụng và thu hồi

**Không phải mọi người có permission bất kỳ đều được ủy quyền permission ấy.** Policy cần giới hạn nguồn quyền, phạm vi và khả năng tái ủy quyền.

### 11.1. Cấp delegation

Một request cấp grant phải kiểm tra:

- Delegator đã xác thực, còn active, có permission **delegation:create** trong tenant.
- Delegator thực sự có quyền **được phép ủy quyền**, không chỉ có quyền sử dụng.
- Grant không vượt **delegable subset** của quyền gốc theo action/resource/tenant/hạn mức.
- Delegate đủ điều kiện theo policy, không thuộc tenant khác nếu không có sharing/delegation cross-tenant được chấp thuận.
- TTL không vượt max allowed; thời điểm validFrom/expiresAt hợp lệ.
- Nếu cần consent, approval hoặc step-up, phải hoàn thành trước active.
- SoD/deny và conflict-of-interest không bị bypass.

Audit grant phải giữ **sourcePermissionVersion**, grant scope/version và **chứng cứ approval** khi có. Nếu grant bị từ chối, có thể ghi event Deny nhưng không tạo active delegation.

### 11.2. Sử dụng delegation

Một request dùng grant cần kiểm tra đồng thời:

- Caller đúng **delegate** hoặc actor được đại diện theo hợp đồng.
- Grant chưa suspended/revoked/expired, có source binding đáng tin.
- Action và resource nằm trong scope, đúng tenant và thuộc tính ABAC.
- Delegator có còn căn cứ quyền cần thiết hay grant được thiết kế là snapshot có thời hạn theo policy.
- Không có explicit Deny, SoD hay owner/resource restriction mới.
- Policy và attributes đủ mới, quyết định được PEP thực thi đúng.
- Bất kỳ side effect nào chỉ xảy ra sau Permit.

**Audit không thay thế bất kỳ bước nào**. Một log “DEL-701 exists” không phải căn cứ cho Permit.

### 11.3. Thu hồi delegation

Ai được revoke? Có thể là delegator, delegate (từ chối/cancel), tenant owner hoặc security admin có quyền riêng. Cần kiểm tra **delegation:revoke** theo scope của grant; không cho một người tự thu hồi grant của tenant khác chỉ bằng ID.

Audit revoke lưu **realActor**, **reasonCode**, old/new status/version, sự kiện commit và hoạt động invalidation sau đó. Không coi API trả 200 nhưng DB không đổi là thành công.

## 12. Các trường identity/provenance cho chuỗi delegation

Một chuỗi có thể như sau:

~~~text
User U-17 --grants DEL-701--> User U-29
User U-29 --requests JOB-801--> report-worker W-9
W-9 --calls--> invoice-service
~~~

Tại invoice-service, cần biết:

- User gốc nào đã tạo quyền/ủy quyền?
- Ai thực sự gửi yêu cầu cuối cùng?
- Job được tạo ở tenant nào, action/resource nào?
- Workload có được phép xử lý loại job đó không?
- DEL-701 có cho phép tiếp tục qua job không, và có bị revoke không?
- Các hop có ràng buộc audience, expiry, delegation scope và provenance không?

### 12.1. Chained delegation không phải mở rộng quyền

Nếu policy cho phép A → B → C, scope hiệu lực ở mỗi hop phải **không rộng hơn scope hợp lệ của chuỗi**, đồng thời cần giới hạn độ sâu, thời hạn và nguy cơ privilege escalation. Không cấp C toàn bộ quyền của A chỉ vì chuỗi có một grant đầu.

**Bảng audit** có thể lưu **delegationChainId**, **parentDelegationId**, **depth** và tham chiếu từng hop. Tránh copy token hoặc thông tin nhạy cảm không cần vào event; giữ ID có thể truy vấn qua kho dữ liệu được bảo vệ.

### 12.2. Không đếm worker như một human reviewer

Với quy tắc two-person hoặc phê duyệt độc lập, W-9 là executor workload, **không phải người phê duyệt thứ hai**. Nếu delegation được dùng trong workflow có two-person rule, audit phải liên kết cả approval của các human reviewer độc lập, không dùng count của service principal.

### 12.3. OBO/token exchange

Trong kiến trúc dùng **on-behalf-of token** hoặc token exchange, token có thể chứa chuỗi chủ thể/actor tùy cơ chế và profile hệ thống. Cần xác minh issuer/audience, signature, expiry, scope và policy ở từng hop, không tin header actor tự khai. Audit lưu **provenance đã được xác minh**, không sao chép toàn bộ access token vào logs.

## 13. PostgreSQL: dữ liệu grant và append-only audit

Một lược đồ minh họa, đơn giản hóa các bảng IAM/tenants và policy engine:

~~~sql
CREATE TABLE delegations (
  tenant_id uuid NOT NULL,
  id uuid NOT NULL,
  delegator_user_id uuid NOT NULL,
  delegate_user_id uuid NOT NULL,
  allowed_actions text[] NOT NULL,
  resource_type text NOT NULL,
  resource_scope jsonb NOT NULL,
  scope_digest text NOT NULL,
  valid_from timestamptz NOT NULL,
  expires_at timestamptz NOT NULL,
  status text NOT NULL CHECK (
    status IN ('pending', 'active', 'suspended', 'revoked')
  ),
  version bigint NOT NULL DEFAULT 1,
  granted_by_user_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  revoked_at timestamptz,
  PRIMARY KEY (tenant_id, id),
  CHECK (expires_at > valid_from)
);

CREATE TABLE delegation_audit_events (
  event_id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL,
  delegation_id uuid,
  event_type text NOT NULL,
  event_schema_version integer NOT NULL,
  occurred_at timestamptz NOT NULL,
  recorded_at timestamptz NOT NULL DEFAULT now(),
  authenticated_principal_id text,
  real_actor_id text,
  delegator_user_id uuid,
  delegate_user_id uuid,
  effective_subject_id text,
  action_code text,
  resource_type text,
  resource_id text,
  request_id text,
  job_id text,
  decision_id text,
  decision_effect text,
  reason_code text,
  policy_version text,
  delegation_version bigint,
  enforcement_outcome text NOT NULL,
  domain_transaction_id text,
  event_payload jsonb NOT NULL DEFAULT '{}'::jsonb,
  FOREIGN KEY (tenant_id, delegation_id)
    REFERENCES delegations(tenant_id, id)
);

CREATE INDEX delegation_audit_by_grant
ON delegation_audit_events
  (tenant_id, delegation_id, occurred_at);

CREATE INDEX delegation_audit_by_request
ON delegation_audit_events (request_id, occurred_at);
~~~

**Hạn chế chủ ý của ví dụ:** Không phải SQL hoàn chỉnh cho production. Có thể có **event Deny** khi delegationId không tồn tại hoặc khác tenant nên delegation_id được cho phép NULL; không nên nối FK đến ID giả do caller gửi nếu chưa xác minh. Một số audit records phải được giữ sau khi grant active bị xóa; vì vậy thực tế có thể **không dùng FK cứng** đến bảng grant, hoặc dùng tombstone/retention phù hợp. Việc chọn FK có đánh đổi giữa tính toàn vẹn và lifecycle: phải thiết kế rõ để không làm mất audit lịch sử.

### 13.1. Không cho UPDATE/DELETE audit tùy ý

Một **append-only audit store** nên dùng database role hạn chế và API ghi sự kiện riêng:

- App domain có quyền INSERT qua giao diện đã kiểm soát, không được tùy ý sửa event cũ.
- Reader được cấp SELECT theo nhu cầu, tenant/scope và field policy.
- Archiver/retention service có quyền quản lý xóa theo quy trình riêng, có audit.
- Không dùng service account có superuser/BYPASSRLS rộng cho request thông thường.

**Append-only ở ứng dụng** chưa đồng nghĩa chống admin DB có quyền xóa; có thể bổ sung lưu trữ WORM/tamper-evident checkpoint bên ngoài và quyền quản trị tách biệt theo threat model.

### 13.2. Tenant scoping của audit

Audit chứa dữ liệu nhạy cảm về hoạt động quyền. Một TenantAuditor của T-ALPHA không được SELECT event T-BETA bằng eventId. Khi truy vấn cần **verifiedTenantId**, role **audit:read**, có thể thêm field restrictions cho IP/device/identities. Nếu có support cross-tenant, đó là chức năng tách biệt có approval và lý do.

### 13.3. Index và dữ liệu nhạy cảm

Index theo tenant, delegationId, occurredAt giúp điều tra chuỗi sự kiện; nhưng truy vấn cần phân trang, retention/partitioning và hạn mức để tránh audit trở thành nguồn rò rỉ. JSON event_payload không được chứa dữ liệu tùy tiện do client truyền không kiểm soát.

## 14. SQL: thay đổi grant và outbox trong cùng transaction

Khi revoke một grant, thao tác cập nhật và bản ghi sự kiện nghiệp vụ nên nhất quán.

~~~sql
BEGIN;

UPDATE delegations
SET status = 'revoked',
    revoked_at = now(),
    version = version + 1
WHERE tenant_id = :verified_tenant_id
  AND id = :delegation_id
  AND status IN ('active', 'suspended')
  AND version = :expected_grant_version
RETURNING tenant_id, id, version;

-- Nếu không đúng một row: không coi là revoke thành công mới.
-- Sau khi policy delegation:revoke đã Permit, tạo audit/outbox
-- trong CÙNG transaction với UPDATE.
INSERT INTO audit_outbox (
  event_id, tenant_id, aggregate_id, event_type, payload_json
) VALUES (
  :server_generated_event_id,
  :verified_tenant_id,
  :delegation_id,
  'DelegationRevoked',
  :server_generated_audit_payload
);

COMMIT;
~~~

Đây là **phác thảo giao dịch**. Code transaction phải kiểm tra số row UPDATE và quyết định **COMMIT/ROLLBACK**, không chạy insert + commit vô điều kiện. **audit_outbox** là bảng mô tả khái niệm; schema cụ thể có thể khác. Không lấy audit payload hoặc tenantId trực tiếp từ body chưa xác minh.

### 14.1. Revocation cần propagation

Sau commit, outbox publisher có thể gửi **DelegationRevoked(version=4)**. Mỗi PEP/PIP/cache dùng monotonic version và phải không giữ Permit cũ vượt revocation contract. **Sự kiện audit xác nhận commit revoke**, không chứng minh mọi worker nhận event đúng lúc; theo dõi consumer lag và kiểm thử.

### 14.2. Audit Deny không có domain transaction

Một use bị Deny không nên bắt đầu UPDATE. Có thể lưu **DelegationUseDenied** qua kênh audit độc lập (sau khi xác thực/kiểm tra hợp lệ) và ghi **enforcementOutcome=BLOCKED**. Nếu audit store không sẵn sàng, cần policy rõ: hành động nhạy cảm phải chặn hay có vùng đệm bền vững đã duyệt; không được biến lỗi audit thành Permit.

## 15. TypeScript: mô hình dữ liệu và helper phát audit

Mã dưới là ví dụ **hợp đồng giữa policy evaluator, enforcement và audit**, không phải thư viện production có thể sao chép nguyên xi.

~~~ts
type Effect = "Permit" | "Deny" | "Indeterminate";

type Principal = {
  userId: string;
  humanId: string;
  enabled: boolean;
  activeTenantId: string; // Đã được server xác minh
};

type Grant = {
  id: string;
  version: number;
  tenantId: string;
  delegatorId: string;
  delegateId: string;
  status: "active" | "suspended" | "revoked";
  allowedActions: ReadonlySet<string>;
  projectId: string;
  maxAmountMinor: number;
  validFromMs: number;
  expiresAtMs: number;
};

type InvoiceMeta = {
  id: string;
  tenantId: string;
  projectId: string;
  amountMinor: number;
  status: "pending" | "approved" | "paid";
  version: number;
};

type Decision = {
  effect: Effect;
  reasonCode: string;
  decisionId: string;
  policyVersion: string;
};

type AuditEvent = {
  eventId: string;
  eventType: string;
  requestId: string;
  occurredAt: string;
  verifiedTenantId: string;
  realActorId: string;
  delegationId: string | null;
  delegatorId: string | null;
  delegateId: string | null;
  action: string;
  resourceType: string;
  resourceId: string;
  decisionId: string | null;
  decision: Effect | null;
  reasonCode: string;
  policyVersion: string | null;
  enforcementOutcome: "BLOCKED" | "COMMITTED" | "ROLLED_BACK";
};

function safeAuditEvent(
  args: Omit<AuditEvent, "eventId" | "occurredAt">
): AuditEvent {
  return {
    ...args,
    eventId: identifiers.newAuditId(),
    occurredAt: clock.nowIso()
  };
}
~~~

### 15.1. Không lấy audit identity từ payload

**realActorId** phải đến từ principal đã AuthN; **delegationId** nên được resolve qua grant store theo tenant và actor; **resourceId/tenantId** từ resource metadata hoặc nguồn đã được kiểm tra. Hàm safeAuditEvent chỉ đóng khung event, không thực hiện xác minh; nếu caller truyền dữ liệu giả vào args, audit vẫn sai. Tầng service phải chịu trách nhiệm trust boundary.

### 15.2. Không ép Deny thành lỗi thành công

Một decision **Deny** hay **Indeterminate** có thể được ghi vào event với reason và outcome **BLOCKED**. Không phát **DelegationUsed(COMMITTED)** cho request bị từ chối.

## 16. TypeScript/Express: PEP sử dụng delegation và audit

Giả sử endpoint **POST /api/invoices/:id/approve**. Middleware **requireAuthentication** đã xác minh principal, không nhận identity từ request body. Request có thể chỉ ra delegationId dưới dạng selector; server **không tin selector là quyền**.

~~~ts
app.post(
  "/api/invoices/:id/approve",
  requireAuthentication,
  async (req, res) => {
    const actor = req.principal as Principal;
    const delegationId = String(req.body?.delegationId ?? "");
    const requestId = req.requestId; // Do edge/server sinh, được xác minh

    if (!/^DEL-[0-9]+$/.test(delegationId)) {
      return res.status(422).json({ code: "INVALID_DELEGATION" });
    }

    const tenantId = actor.activeTenantId;
    let grant: Grant | null;
    let invoice: InvoiceMeta | null;
    let decision: Decision;

    try {
      grant = await grants.findActiveWithinTenant({
        tenantId, delegationId
      });
      invoice = await invoices.findMetadataWithinTenant({
        tenantId, invoiceId: req.params.id
      });

      if (!grant || !invoice) {
        await audit.recordDeniedSafely({
          eventType: "DelegationUseDenied",
          requestId, actorId: actor.userId,
          tenantId, delegationId,
          action: "invoice:approve",
          resourceId: req.params.id,
          reasonCode: "NOT_FOUND_OR_NOT_AUTHORIZED"
        });
        return res.sendStatus(404);
      }

      decision = await policy.evaluateDelegatedAction({
        actor, grant, invoice,
        action: "invoice:approve",
        context: { tenantId, nowMs: clock.nowMs() }
      });
    } catch {
      // Không thể xác định Permit; cũng ghi telemetry lỗi audit nếu được.
      return res.status(503).json({ code: "AUTHZ_UNAVAILABLE" });
    }

    if (decision.effect !== "Permit") {
      try {
        await audit.recordDeniedSafely({
          eventType: "DelegationUseDenied",
          requestId, actorId: actor.userId,
          tenantId, delegationId,
          action: "invoice:approve",
          resourceId: invoice.id,
          reasonCode: decision.reasonCode,
          decisionId: decision.decisionId,
          policyVersion: decision.policyVersion
        });
      } catch {
        // Policy audit failure quyết định response/alert riêng.
      }
      if (decision.effect === "Deny") return res.sendStatus(403);
      return res.status(503).json({ code: "AUTHZ_UNAVAILABLE" });
    }

    try {
      const updated = await db.transaction(async tx => {
        const changed = await tx.invoices.approveIfCurrent({
          tenantId,
          invoiceId: invoice.id,
          expectedInvoiceVersion: invoice.version,
          expectedGrantVersion: grant.version,
          delegationId: grant.id,
          actorId: actor.userId
        });
        if (!changed) {
          throw new Error("INVOICE_OR_DELEGATION_CHANGED");
        }

        // Audit/outbox cùng transaction với thay đổi invoice.
        await tx.auditOutbox.insert({
          eventType: "DelegationUsed",
          requestId,
          actorId: actor.userId,
          delegatorId: grant.delegatorId,
          delegateId: grant.delegateId,
          delegationId: grant.id,
          delegationVersion: grant.version,
          action: "invoice:approve",
          tenantId,
          resourceType: "Invoice",
          resourceId: invoice.id,
          decisionId: decision.decisionId,
          policyVersion: decision.policyVersion,
          enforcementOutcome: "COMMITTED"
        });
        return true;
      });

      if (!updated) return res.sendStatus(409);
      return res.status(200).json({ approved: true });
    } catch {
      // Transaction rollback; không ghi DelegationUsed COMMITTED.
      return res.status(409).json({ code: "NOT_COMPLETED" });
    }
  }
);
~~~

**Lưu ý quan trọng:** Đây là mô hình minh họa, không phải handler production hoàn chỉnh. **approveIfCurrent** phải thật sự ràng buộc trạng thái invoice, tenant, version, quy tắc self-approval/amount và **grant validity/version** theo consistency contract; một điều kiện expectedGrantVersion được truyền vào hàm không có tác dụng bảo mật nếu repository bỏ qua. Nếu grant sống ở service khác DB invoice, transaction local **không khóa được grant từ xa**: cần revocation version fence/lease, reauthorization gần điểm ghi hoặc kiến trúc phù hợp.

**Phần audit Deny cũng cần quy định rõ:** Đoạn ví dụ không xử lý đủ lỗi của mọi nhánh log. Với action đòi audit bắt buộc, lỗi audit phải được phân loại và áp dụng fail-safe. Không nuốt lỗi audit rồi mặc nhiên cho phép action nhạy cảm, đặc biệt khi hệ thống không có vùng đệm bền vững.

### 16.1. Lỗi PIP không phải Deny do thiếu quyền

Trong audit, một exception do role store unavailable cần reason **AUTHZ_DEPENDENCY_UNAVAILABLE** và effect **Indeterminate**, không ghi **NO_PERMISSION** như thể có quyết định Deny chắc chắn. Nếu không thể ghi audit event, phải có telemetry/cảnh báo sự cố và cơ chế vận hành riêng.

### 16.2. Ngữ nghĩa 403, 404, 409

- **403/404:** Không đủ quyền hoặc che sự tồn tại resource ngoài phạm vi theo contract.
- **409:** Resource/grant state đã thay đổi hoặc thao tác không thể commit an toàn.
- **503:** PDP/PIP hoặc nguồn quyền không sẵn sàng, chưa có Permit.

Đừng chỉ dựa vào status để kết luận có side effect. Kiểm tra DB, outbox, queue và provider result.

## 17. Worker, queue và on-behalf-of audit

Một job có thể được tạo khi Bình còn quyền, nhưng thực thi sau khi An thu hồi DEL-701. Nếu log worker chỉ ghi **actor=billing-worker**, khó điều tra người dùng nào đã yêu cầu và grant nào được dùng.

Một **trusted job envelope** có thể lưu:

~~~json
{
  "jobId": "JOB-801",
  "jobType": "invoice-approval-batch",
  "requestedBy": "U-29",
  "delegatorId": "U-17",
  "delegationId": "DEL-701",
  "delegationVersion": 1,
  "verifiedTenantId": "T-ALPHA",
  "action": "invoice:approve",
  "resourceIds": ["I-101"],
  "requestedAt": "2026-12-02T08:00:00Z",
  "policyVersionAtSubmit": "v13"
}
~~~

**Hợp đồng của worker:**

1. Xác minh nguồn job, chữ ký/queue trust, integrity và identity workload.
2. Resolve tenant và resource từ dữ liệu đáng tin, không từ body chưa kiểm chứng.
3. Kiểm tra delegation hiện hành hoặc authorization snapshot có scope/expiry/revocation theo chính sách.
4. Re-evaluate từng resource/action trước thực thi khi cần.
5. Audit cả **requestedBy**, **executorWorkload**, delegation chain và kết quả thực.
6. Idempotency khi retry; không biến job bị Deny thành executed.
7. File/result/job status cũng có object-level authorization khi được xem/tải.

### 17.1. Job accepted khác job executed

API có thể trả **202 Accepted** sau khi tạo job. Audit event tương ứng là **DelegationJobSubmitted** hoặc **DelegationUseRequested**, không phải **DelegationUsed(COMMITTED)** cho toàn bộ hóa đơn. Khi worker thành công, tạo event execution riêng có **causationId=job submit event**.

### 17.2. Khi revoke trong lúc queue chờ

Một **DelegationRevoked** xảy ra sau submit nhưng trước execute. Worker phải xử lý theo policy revoke: thường là reauthorize và block, hoặc dùng delegation snapshot còn hiệu lực nếu chính sách cho phép. Không tự kết luận “job đã vào queue nên còn Permit”.

### 17.3. Batch job có nhiều item

Batch có thể có một item được phép, một item bị cấm. Audit cần nêu **executionMode=atomic/partial**, requestedCount/committedCount/deniedCount và outcome từng item hoặc tham chiếu bảng item audit được bảo vệ. Không ghi **COMMITTED 3** nếu chỉ 1 item thành công.

## 18. Các yêu cầu bảo mật của audit pipeline

Một pipeline audit thường có:

~~~mermaid
flowchart LR
    API["API / Worker / PEP"] --> PDP["PDP decision + reason"]
    PDP --> TX["Domain transaction"]
    TX --> OUT["Transactional Outbox"]
    OUT --> BUS["Event bus / collector"]
    BUS --> STORE["Protected audit store"]
    STORE --> QUERY["Audit query service"]
    QUERY --> AUD["Authorized auditor"]
    STORE --> ALERT["Security detection"]
~~~

Với các request Deny không có domain transaction, có thể có kênh audit riêng; phải xác định độ bền, bảo vệ integrity và hành vi nếu kênh đó unavailable.

### 18.1. Tamper evidence khác immutability tuyệt đối

Một event có thể được gắn **hash chain** hoặc ký ở một audit checkpoint. Ví dụ:

~~~text
eventHash[n] =
  SHA-256(
    canonical(event[n]) ||
    eventHash[n-1] ||
    partitionId ||
    sequenceNumber
  )
~~~

Thiết kế này **có thể giúp phát hiện sửa đổi trong chuỗi**, nhưng **không tự chống được** một quản trị viên có quyền xóa/sửa toàn bộ dữ liệu và tái tính hash. Muốn chống giả mạo tốt hơn cần checkpoint/ký bởi chủ thể độc lập, bảo vệ khóa, quyền quản trị tách biệt, lưu trữ append-only/WORM và cơ chế kiểm tra định kỳ.

### 18.2. Sequence/ordering

Sự kiện từ nhiều service và region có thể đến out of order. Với từng delegation, sử dụng **delegationVersion** hoặc event sequence có thứ tự khi thực sự được bảo đảm. Không suy thứ tự toàn hệ thống chỉ từ **occurredAt** nếu đồng hồ và network khác nhau.

### 18.3. At-least-once delivery

Outbox thường được publish/retry và event có thể xuất hiện nhiều lần. Collector phải **deduplicate theo eventId/aggregate/version** phù hợp, không tạo hai “use” chỉ vì nhận cùng event hai lần. Trên dashboard, thống kê phải tách **delivery attempts** khỏi **domain executions**.

### 18.4. Backpressure và mất audit

Audit collector có thể chậm hoặc unavailable. Cần giám sát backlog, last acknowledged event, retention outbox, retry budget và alert. Không xóa outbox trước khi có acknowledgement tin cậy theo contract. Khi dung lượng outbox đầy, có thể phải chặn các hành động yêu cầu audit bắt buộc; đưa ra quyết định dựa trên rủi ro và chính sách đã được phê duyệt.

## 19. Bảo vệ dữ liệu audit: bí mật, riêng tư và retention

Delegation audit có thể tiết lộ ai thao tác gì, người thay thế ai, tổ chức nào, đối tượng nào, đôi khi cả nguyên nhân nhạy cảm. Cần **data minimization** và field-level access control.

### 19.1. Không được log những dữ liệu nào?

Tránh ghi:

- Access token, refresh token, API key, session cookie, private key.
- Password, OTP, recovery code hoặc mã MFA.
- Thông tin ngân hàng đầy đủ, PII hoặc dữ liệu y tế không cần thiết.
- Toàn bộ payload hóa đơn/tài liệu nếu chỉ cần resourceId và digest.
- Token OBO được chuyển tiếp, signed URL còn hiệu lực.
- Header chứa secret hoặc raw HTTP request không qua redaction.
- Dữ liệu identity linking quá chi tiết nếu humanId đủ cho SoD audit.

Một số trường có thể cần lưu theo quy định nghiệp vụ; khi đó phải có lý do, encryption, retention và quyền đọc riêng, không “log tất cả để tiện debug”.

### 19.2. Phân quyền đọc audit

| Vai trò | Quyền nên có |
|---|---|
| TenantAuditor T-ALPHA | Đọc event trong tenant A và field được phép |
| SecurityInvestigator | Điều tra theo incident scope, có logging việc truy vấn |
| TenantUser | Có thể xem lịch sử delegation của chính mình với dữ liệu đã lọc |
| PlatformSupport | Chỉ xem audit cross-tenant khi có workflow hỗ trợ phù hợp |
| AuditWriter | Append event, không được sửa/xóa hoặc tùy ý đọc secret |
| RetentionService | Xóa/ẩn danh theo policy có approval và dấu vết |

**Audit API cũng có thể bị BOLA/field-level exposure.** GET /delegation-audit/:eventId phải kiểm tra tenant, action và quyền đọc của caller. Không trả full audit event chứa humanId, IP, device, role hoặc reason nội bộ cho mọi người có link.

### 19.3. Retention và xóa dữ liệu cá nhân

Giữ audit đủ cho điều tra, đối soát và nghĩa vụ áp dụng, nhưng không vô hạn nếu không cần. Chính sách có thể dùng retention theo loại event, tenant, sensitivity, legal hold và yêu cầu xóa/ẩn danh. Không nêu một số ngày mặc định cho mọi ngành; hãy dựa trên hợp đồng, quy định và threat model.

### 19.4. Bảo vệ audit khi export

Một bản CSV/PDF audit là **tài nguyên mới**. Người có quyền xem event không nhất thiết có quyền bulk-export toàn lịch sử. Cần action **audit:export**, row/field scope, watermark/correlation, file access, expiry, audit việc tải và kiểm tra dữ liệu trước khi phát hành.

## 20. Attribute freshness, revocation và policy drift

Dữ liệu dùng cho delegation có thể thay đổi:

- Delegator bị thu hồi quyền gốc hoặc rời tenant.
- Delegate bị khóa account.
- Delegation bị revoke/suspended.
- Resource chuyển owner, tenant, project hoặc classification.
- Policy mới cấm một action hoặc hạ hạn mức.
- Role assignment, consent hoặc approval hết hiệu lực.
- Identity binding phát hiện hai accounts thuộc một humanId.
- Job dùng cached grant version cũ.

### 20.1. Audit cần phiên bản nguồn

Ghi **delegationVersion**, **policyVersion**, **membershipVersion**, **resourceVersion**, timestamp/freshness của các thuộc tính quan trọng khi phù hợp. Khi điều tra, team cần biết PDP đã đánh giá trên dữ liệu nào, không chỉ biết **Permit**.

### 20.2. Freshness contract phải rõ

Ví dụ permission tiền bạc yêu cầu source membership/grant đủ mới và revoke có hiệu lực theo giới hạn ngắn. Nếu PIP cache quá cũ, PDP không trả Permit. Audit nên ghi **STALE_ATTRIBUTE** hoặc **MIN_POLICY_VERSION_NOT_MET**, không đánh đồng với **NO_GRANT**.

### 20.3. Event revoke không đủ để bảo đảm tức thời

Một event có thể đến chậm; nếu PEP vẫn dùng stale Permit trong khoảng đó, ghi audit đầy đủ chỉ giúp phát hiện sau sự cố. Cần control tại enforcement: recheck, version fence hoặc decision lease phù hợp.

## 21. Cách dùng audit để phát hiện hành vi bất thường

Security monitoring có thể đặt cảnh báo có điều kiện:

| Dấu hiệu | Ý nghĩa có thể | Cần xác minh |
|---|---|---|
| Nhiều Deny vì cross-tenant | ID bị thay hoặc UI chọn sai tenant | Actor, request context, scope |
| Delegate dùng grant sát lúc hết hạn | Có thể hợp lệ hoặc đáng ngờ | Time, resource, business context |
| Một grant được dùng cho rất nhiều object | Scope/batch vượt dự kiến | Limit, authorized item set |
| Delegation mới cấp quyền rộng bất thường | Có thể leo thang đặc quyền | Delegable subset, approval |
| Grant bị revoke nhưng sau đó vẫn có Permit/commit | Nguy cơ stale cache hoặc race | Version, timestamp, contract |
| Actor dùng nhiều account để nhận ủy quyền | Có thể lách SoD hoặc tài khoản hợp lệ | Canonical identity, lifecycle |
| Audit Granted không có domain grant | Lỗi pipeline/transaction | Outbox/DB consistency |
| Domain update không có matching audit | Bypass enforcement hoặc audit loss | Transaction log, service path |
| Job dùng delegationId của tenant khác | Scope mismatch | Job origin, PEP, queue |
| Worker xử lý sau policy change | Quyền có thể lỗi thời | Minimum version, reauth |
| Audit export lớn | Có thể phục vụ điều tra hoặc lộ dữ liệu | Approver, scope, file access |

**Cảnh báo không phải kết luận.** Có thể do nhân viên chuyển nhóm, lỗi UI, migration hoặc sự cố đồng bộ. Điều tra phải đối chiếu nguồn quyền, thời điểm và side effect, tránh cáo buộc chỉ từ pattern.

### 21.1. Metric nên đo

- Số grants mới, revoked, expired theo tenant/action.
- Số use Permit/Deny/Indeterminate theo grant/actor/resource.
- Tỷ lệ dùng delegation gần expiry hoặc sau revoke version.
- Độ trễ audit outbox và collector; event bị trùng/mất.
- Số request có realActor khác effectiveSubject.
- Tỷ lệ missing/stale identity hoặc policy attributes.
- Số job bị blocked sau revoke hoặc policy drift.
- Số delegation vượt thời hạn/maximum scope bị ngăn.
- Tỷ lệ domain side effect thiếu audit correlation.

Phải giới hạn cardinality của metric: không đưa thẳng userId, tokenId hoặc resourceId vào nhãn metric có cardinality vô hạn. Dữ liệu chi tiết nên nằm trong audit store/trace được bảo vệ.

## 22. Hướng dẫn điều tra một sự kiện DelegationUsed đáng ngờ

Giả sử audit nói **U-29** dùng DEL-701 để duyệt **I-101** lúc 08:10 UTC. Các bước kiểm tra có thể đi theo thứ tự:

1. **Bảo toàn bằng chứng:** Lưu event ID, log liên quan, trace, outbox, DB transaction reference; giới hạn người truy cập.
2. **Xác minh grant:** DEL-701 có tồn tại, có tenant/action/scope/expiry/version tương ứng và đã commit không?
3. **Xác minh actor:** Ai được AuthN, có impersonation/OBO/alternate account không? RealHumanId có đáng tin?
4. **Tái dựng timeline:** Granted → Accepted (nếu có) → UseEvaluated → Used → Revoked/Expired.
5. **Kiểm tra policy:** PDP đánh giá version nào, membership/role/SoD nào, có explicit Deny hoặc stale data không?
6. **Kiểm tra resource:** I-101 thuộc tenant/project nào, amount/status/version lúc thực thi, không dựa chỉ vào input.
7. **Đối soát side effect:** Invoice DB có update, job hay payment provider thực sự chuyển trạng thái không?
8. **Kiểm tra replay/duplicate:** Có cùng eventId/requestId/jobId/idempotency key nhiều lần không?
9. **Kiểm tra consistency:** Audit outbox và downstream consumer có lag, event đến sai thứ tự hoặc mất correlation không?
10. **Đánh giá mức độ ảnh hưởng:** Những object nào bị động tới, có tenant/field ngoài scope không?
11. **Ứng phó theo quy trình:** Thu hồi grant hoặc khóa account nếu có căn cứ; cô lập worker/job, bảo vệ evidence.
12. **Khắc phục và phòng ngừa:** Sửa PEP/PDP/permission, bổ sung test, monitor và chính sách retention.

**Cẩn trọng khi kết luận:** Nếu thiếu log thực thi, không mặc nhiên nói invoice chưa bị sửa; nếu chỉ có Permit, không mặc nhiên nói đã commit. Cần đối chiếu domain DB/ledger/outbox và nguồn authoritative.

## 23. Các sai lầm thường gặp trong Delegation audit

### Lỗi 1: Chỉ ghi effective user

~~~json
{ "actorId": "U-17", "action": "invoice:approve" }
~~~

Bình thực hiện thay An nhưng audit ghi An như người trực tiếp thao tác. **Sửa:** Ghi authenticated principal/real actor, delegator, delegate, effective subject và delegationId có ngữ nghĩa rõ.

### Lỗi 2: Ghi “DelegationUsed” ngay khi PDP trả Permit

Transaction sau đó rollback hoặc provider từ chối nhưng audit vẫn nói thành công. **Sửa:** Phân biệt **decision effect** với **enforcementOutcome**, có event commit tương ứng.

### Lỗi 3: Chỉ log “delegationId exists”

Một ID hợp lệ không cho phép mọi action/object. **Sửa:** Ghi scope, resource, tenant, policy decision và reason.

### Lỗi 4: Tin actor/delegator từ JSON

Client gửi actorId=TenantAdmin để log trông hợp lệ. **Sửa:** Danh tính từ AuthN và nguồn server; reject/audit input mâu thuẫn khi cần.

### Lỗi 5: Không ghi token issuer/audience provenance

OBO từ client khác được chấp nhận nhưng không thể truy nguồn, hoặc token sai audience. **Sửa:** Xác minh token exchange và ghi metadata được phép, không raw token.

### Lỗi 6: Log raw JWT và PII

Đội vận hành vô tình làm lộ secret khi tìm kiếm audit. **Sửa:** Data minimization, structured audit và redaction.

### Lỗi 7: Revoke không có event và propagation

Grant bị thu hồi nhưng cache Permit tiếp tục hoạt động, audit không cho biết bản revoke nào. **Sửa:** Version, outbox, monitoring và kiểm tra thời gian hiệu lực.

### Lỗi 8: Audit dữ liệu chéo tenant

TenantAuditor T-ALPHA đọc được event T-BETA bằng eventId. **Sửa:** Object-level và field-level policy ở audit query API.

### Lỗi 9: Sửa event cũ thay vì append event mới

Khi grant bị thay scope, hệ thống UPDATE bản audit Granted cũ. **Sửa:** Append **DelegationModified** với old/new version hoặc tham chiếu bảo vệ; không xóa lịch sử cần giữ.

### Lỗi 10: Dùng log debug làm bằng chứng duy nhất

Log có thể bị rotate, mất do sampling hoặc chứa chỉ một phần context. **Sửa:** Audit pipeline có durability, schema, retention và correlation riêng.

### Lỗi 11: Một event bị gửi hai lần được tính là hai lần sử dụng

Outbox retry nhưng dashboard đếm đôi. **Sửa:** Dedup theo eventId và phân biệt attempt với commit.

### Lỗi 12: Không có binding revision khi job chạy

Job được chấp thuận cho action/resource ban đầu, sau đó payload bị thay. **Sửa:** Digest/revision, integrity của job và reauthorization.

### Lỗi 13: Grant nằm trong tenant A nhưng resource thuộc tenant B

Audit chỉ ghi tenantId từ body, không nhận ra mismatch. **Sửa:** Audit verifiedTenantId và resourceTenantId từ source of truth, kiểm tra cross-tenant.

### Lỗi 14: Không kiểm tra actual executor

Một worker có service credential rộng xử lý mọi job và audit chỉ ghi requestedBy. **Sửa:** Ghi executorWorkloadId, jobId, delegated actor, delegation/policy state.

### Lỗi 15: Dùng audit event để khôi phục quyền runtime

Một consumer thấy DelegationGranted nhưng không xem Revoked mới hơn, rồi cấp Permit. **Sửa:** Authorization runtime phải dựa vào source policy authoritative/consistent version, không từ một event cũ.

### Lỗi 16: Gộp mọi lỗi thành NO_PERMISSION

PDP unavailable bị log Deny như người dùng cố tình truy cập sai. **Sửa:** Phân biệt **Deny**, **Indeterminate**, timeout và fail-safe enforcement.

### Lỗi 17: Token còn hạn được coi là grant còn hạn

Grant bị revoke hoặc membership thay đổi nhưng cached token/claim vẫn chứa permission. **Sửa:** Revoke/freshness contract và version fences; audit bối cảnh phiên bản.

### Lỗi 18: Không có cảnh báo khi audit sink hỏng

Domain actions vẫn chạy trong khi outbox đầy, không có evidence bắt buộc. **Sửa:** Theo dõi audit health, phân cấp hành động cần chặn và quy trình khôi phục.

## 24. Ma trận kiểm thử Delegation audit

Dùng dữ liệu giả DEL-701, tenant T-ALPHA, delegator U-17, delegate U-29, invoice I-101/I-102/I-103/I-201. Test phải xác nhận **audit event, authorization effect và trạng thái dữ liệu thực**, không chỉ status HTTP.

| # | Tình huống | Kết quả mong đợi |
|---|---|---|
| 1 | U-17 cấp grant hợp lệ cho U-29 trong T-ALPHA | Có DelegationGranted sau commit, đúng scope/version |
| 2 | Grant request bị PDP Deny | Không có active grant, ghi Deny theo contract |
| 3 | Grant được Permit nhưng DB insert rollback | Không có Granted COMMITTED |
| 4 | Client gửi delegatorId khác principal | Không giả mạo actor/delegator |
| 5 | Client gửi approvedBy hoặc isApproved=true | Không tự hợp thức hóa grant |
| 6 | U-17 không có quyền delegation:create | Deny và không tạo grant |
| 7 | Grant yêu cầu action vượt delegable subset | Deny, reason/action scope được ghi |
| 8 | Grant yêu cầu project T-BETA | Không grant cross-tenant trái quyền |
| 9 | Grant expiresAt vượt TTL tối đa | Reject theo policy, không active |
| 10 | Delegate chưa active membership | Không cấp/không dùng grant trái policy |
| 11 | Grant cần acceptance nhưng chưa được nhận | Không ghi grant active/used sớm |
| 12 | Grant cần approval độc lập nhưng chưa đủ | Không active, evidence được bảo vệ |
| 13 | U-29 dùng DEL-701 approve I-101 | Permit nếu đủ điều kiện; audit Use có actor/delegator |
| 14 | U-29 approve I-102 vượt amount | Deny, no side effect, reason phù hợp |
| 15 | U-29 approve I-103 sai project | Deny, resource scope đúng |
| 16 | U-29 approve I-201 tenant B | Deny, không lộ metadata B |
| 17 | U-70 dùng delegationId DEL-701 | Không dùng grant của delegate khác |
| 18 | Token của U-29 hợp lệ nhưng membership bị thu hồi | Không dùng stale claim vượt contract |
| 19 | Grant bị revoked trước request | Deny, có version/source phù hợp |
| 20 | Grant expired nhưng expiry scheduler chưa chạy | Vẫn Deny dựa trên time |
| 21 | Grant suspended | Deny cho use |
| 22 | Grant modified thu hẹp scope | Use phải tuân version mới |
| 23 | Policy mới thêm explicit Deny | Không dùng Permit cũ trái minimum version |
| 24 | Resource owner/project/status đổi sau metadata lookup | Check/update có điều kiện không sai |
| 25 | PDP unavailable lúc use | Indeterminate, không commit |
| 26 | PIP missing delegate identity | Không tự Permit, không ghi audit sai |
| 27 | Resource bị xóa sau Permit | Không ghi Used COMMITTED nếu update fail |
| 28 | API trả 403 nhưng DB invoice đã approved | Test FAIL: side effect trái phép |
| 29 | API trả 200 nhưng transaction rollback | Test FAIL: response/audit sai |
| 30 | Audit outbox bắt buộc lỗi | Transaction rollback theo policy |
| 31 | Audited Use có policyVersion và decisionId | Truy vết được căn cứ |
| 32 | Audit Used thiếu realActorId | Test FAIL hoặc đánh dấu integrity gap |
| 33 | Audit chỉ ghi delegator, không có delegate | Test FAIL khi use cần attribution |
| 34 | Impersonation support account thay user | Ghi real actor và effective subject |
| 35 | Delegated user có hai tài khoản cùng humanId | SoD/identity không bị bypass |
| 36 | Worker xử lý JOB-801 cho T-ALPHA | Có requestedBy, workload, job, grant scope |
| 37 | Worker dùng job bị sửa tenantId | Không xử lý trái scope |
| 38 | Job queued trước revoke, chạy sau revoke | Reauthorize/contract, không tự Permit |
| 39 | Worker nhận job chưa có grant hợp lệ | Không coi queue là authorization |
| 40 | Batch có item ngoài tenant | Không commit item cấm; audit count chính xác |
| 41 | GraphQL mutation bỏ qua REST PEP | Test phát hiện bypass |
| 42 | Internal API dùng workload credential rộng | Vẫn ràng buộc business delegation/scope |
| 43 | Một event outbox publish hai lần | Audit store deduplicate, không đếm use đôi |
| 44 | Audit event đến sai thứ tự sau revoke | Không khôi phục state/grant cũ |
| 45 | Timestamp từ region B lệch clock | Điều tra dùng version/order khi có |
| 46 | Revoke request không đủ permission | Không đổi grant; audit Deny phù hợp |
| 47 | Revoke commit thành công | Audit có actor, old/new version và outcome |
| 48 | Revoke UPDATE 0 row nhưng API báo success mới | Test FAIL |
| 49 | Grace period sau revoke vượt contract | Cảnh báo và test fail |
| 50 | TenantAuditor A GET event tenant B | Deny, không lộ audit payload |
| 51 | User thường export toàn audit | Không có quyền audit:export |
| 52 | Log chứa raw JWT/refresh token | Test FAIL: secret exposure |
| 53 | Log chứa account number đầy đủ không cần | Test FAIL hoặc yêu cầu redaction |
| 54 | Hash chain bị sửa một event | Verification phát hiện khi checkpoint bảo vệ |
| 55 | Administrator có thể xóa mọi checkpoint | Đánh giá threat model/permissions, không giả an toàn |
| 56 | Audit sink unavailable khi action bắt buộc audit | Fail-safe, không commit thiếu evidence |
| 57 | Collector lag tăng vượt SLO | Alert, không xóa outbox chưa ack |
| 58 | Điều tra tìm theo requestId/jobId | Liên kết decision và domain outcome |
| 59 | Use bị Deny nhưng reasonCode là NO_PERMISSION do PIP timeout | Test FAIL: phân loại sai |
| 60 | Gọi delegation audit với eventId hợp lệ nhưng sai tenant | Không truy cập cross-tenant |
| 61 | Cached Permit theo delegationId nhưng không actor | Test FAIL nếu cho actor khác dùng |
| 62 | Delegation A → B → C vượt max depth | Chặn và audit chain denial |
| 63 | Chain A → B → C mở action ngoài parent scope | Deny, không privilege expansion |
| 64 | Revoke parent delegation làm child invalid theo policy | Không dùng child trái grant chain |
| 65 | Audit Granted khác grant record trong DB | Reconciliation phát hiện mismatch |
| 66 | Audit Used COMMITTED nhưng không có domain transaction | Kiểm tra và cảnh báo inconsistency |
| 67 | Audit denial log tự chứa secret từ raw request | Test phát hiện và chặn |
| 68 | Job đã executed bị retry | Không sinh domain side effect lần hai |
| 69 | Token exchange ở service B sai audience | AuthN/authorization chặn, audit metadata an toàn |
| 70 | Actor đổi tenant selection giữa request | Context verified không bị trộn |
| 71 | SQL query audit thiếu tenant filter | Test phát hiện lộ event của B |
| 72 | Audit retention hết hạn với legal hold | Áp dụng retention/hold policy nhất quán |

### 24.1. Kiểm thử cả tính chính xác lẫn tính bảo mật của log

Một test tốt xác minh:

- Không tạo grant khi Deny/Indeterminate.
- Không tạo approval/side effect nếu action ngoài scope.
- Không có **DelegationUsed COMMITTED** khi DB update rollback.
- Grant Used phải có real actor, delegate, delegator, action/resource/tenant.
- Revoke event và downstream propagation có version/time traceable.
- Audit reader không truy cập event tenant khác.
- Không có token, secret, payload nhạy cảm trong event/log.
- Retry/delivery không làm đếm gấp đôi domain execution.

**HTTP 403 không chứng minh side effect đã bị chặn**; cần đọc trạng thái DB, outbox, queue và provider call trong test fixture.

## 25. Ví dụ integration test với dữ liệu giả

~~~ts
describe("Delegation audit", () => {
  it("records the delegate and delegator for a committed use", async () => {
    const res = await request(app)
      .post("/api/invoices/I-101/approve")
      .set("Authorization", "Bearer TEST_TOKEN_U29")
      .send({ delegationId: "DEL-701" });

    expect(res.status).toBe(200);
    const audit = await testDb.findAuditForInvoice("I-101");
    expect(audit.eventType).toBe("DelegationUsed");
    expect(audit.realActorId).toBe("U-29");
    expect(audit.delegatorId).toBe("U-17");
    expect(audit.delegationId).toBe("DEL-701");
    expect(audit.enforcementOutcome).toBe("COMMITTED");
  });

  it("blocks cross-tenant use and records no commit", async () => {
    const before = await testDb.getInvoice("T-BETA", "I-201");

    const res = await request(app)
      .post("/api/invoices/I-201/approve")
      .set("Authorization", "Bearer TEST_TOKEN_U29")
      .send({ delegationId: "DEL-701" });

    expect([403, 404]).toContain(res.status);
    expect(await testDb.getInvoice("T-BETA", "I-201")).toEqual(before);
    expect(
      await testDb.committedUses("DEL-701", "I-201")
    ).toBe(0);
  });

  it("does not write a committed-use audit after rollback", async () => {
    testFixture.forceInvoiceUpdateConflict("I-101");

    const res = await request(app)
      .post("/api/invoices/I-101/approve")
      .set("Authorization", "Bearer TEST_TOKEN_U29")
      .send({ delegationId: "DEL-701" });

    expect([409, 503]).toContain(res.status);
    expect(
      await testDb.committedUses("DEL-701", "I-101")
    ).toBe(0);
  });

  it("does not let a tenant auditor read another tenant event", async () => {
    const res = await request(app)
      .get("/api/delegation-audit/AUD-OF-T-BETA")
      .set("Authorization", "Bearer TEST_TOKEN_AUDITOR_ALPHA");

    expect([403, 404]).toContain(res.status);
    expect(res.text).not.toContain("PRIVATE_BETA_EVENT");
  });
});
~~~

Các TEST_TOKEN và ID là placeholder cho fixture cô lập. Test production cần xác minh thêm event outbox/collector có retry; không mặc định một event đã publish ngay khi response 200 nếu hệ thống dùng outbox bất đồng bộ.

## 26. Bài tập thực hành: điều tra quyền ủy quyền dùng sai

Một hệ thống quản lý hóa đơn có:

~~~text
DEL-701: U-17 -> U-29, T-ALPHA, P-10,
         invoice:approve <= 10.000.000, expiry 12:00 UTC.
I-101: T-ALPHA, P-10, amount 5.000.000.
I-201: T-BETA, P-90, amount 2.000.000.
~~~

Nhân viên vận hành xem được ba dòng log:

~~~json
[
  {
    "time": "11:55:00Z",
    "actor": "U-29",
    "action": "invoice:approve",
    "resourceId": "I-101",
    "status": "ALLOW"
  },
  {
    "time": "12:01:00Z",
    "actor": "U-29",
    "action": "invoice:approve",
    "resourceId": "I-101",
    "status": "ALLOW"
  },
  {
    "time": "12:03:00Z",
    "actor": "billing-worker",
    "action": "invoice:approve",
    "resourceId": "I-201",
    "status": "SUCCESS"
  }
]
~~~

**Yêu cầu:**

1. Vì sao ba dòng log không đủ kết luận ai đã được cấp quyền và action nào commit?
2. Với hành động 11:55, cần thêm ít nhất mười trường audit nào?
3. Hành động 12:01 có hợp lệ khi grant expiry lúc 12:00 không? Cần kiểm tra mốc thời gian và hợp đồng nào?
4. Worker lúc 12:03 có thể đang hành động thay ai? Làm sao xác minh job/tenant và không tự kết luận?
5. Những dữ liệu nào không nên ghi vào audit dù muốn điều tra nhanh?
6. Thiết kế JSON audit cho một **DelegationUseDenied** và một **DelegationUsed COMMITTED**.
7. Thiết kế xử lý grant revoke trước khi job chạy nhưng sau khi job được submit.
8. Nếu collector nhận một event hai lần, dashboard không đếm double use bằng cách nào?
9. Nếu log và domain DB không khớp, quy trình ứng phó và bảo toàn bằng chứng ra sao?
10. Viết ít nhất sáu test âm tính chứng minh delegation audit không làm lộ tenant B.

### Gợi ý trả lời

**1.** Log thiếu delegationId, delegator, verifiedTenant, decisionId/policy version, resource metadata và enforcementOutcome. **ALLOW** có thể chỉ là PDP Permit trước giao dịch; **SUCCESS** của worker có thể chỉ là job accepted hoặc domain commit.

**2.** eventId, schemaVersion, requestId, realActorId, delegateId, delegatorId, delegationId/version, action, resourceType/id, verifiedTenant, decision/effect, policyVersion, grant validity/freshness, transactionId, enforcementOutcome.

**3.** Nếu thực thi sau expiresAt và không có cơ chế snapshot/delegation lease được phê duyệt, phải Deny. Cần xem occurredAt thực tế, clock, job submittedAt/executedAt, policy và hiệu lực expiry, không suy từ log time duy nhất.

**4.** Worker là workload; phải kiểm tra jobId, source, requestedBy, delegation grant, tenant, resource tenant và output. I-201 thuộc T-BETA, không thể dùng DEL-701 của T-ALPHA chỉ vì job mang một string tenantId.

**5.** Bearer token, refresh token, secret, password/OTP, tài khoản ngân hàng đầy đủ, toàn bộ invoice và PII không cần.

**6.** Denied event có realActor U-29, DEL-701, effect Deny, reason DELEGATION_EXPIRED, BLOCKED, no transaction. Used event có đúng delegate/delegator, tenant, resource, policy, domainTransactionId và COMMITTED.

**7.** Worker phải re-authorize hoặc tuân theo snapshot có scope/expiry/revoke được định nghĩa. Thông thường revoke chặn execution mới; audit job blocked với reason phù hợp.

**8.** Mỗi logical event có eventId ổn định và collector idempotent; phân biệt outbox delivery attempt với domain execution.

**9.** Bảo toàn log/outbox/DB evidence, kiểm tra transaction và version, audit pipeline health; điều tra có kiểm soát, không sửa event cũ.

**10.** Test cross-tenant API, audit query BOLA, GraphQL, job tamper, replay, audit export, field-level leakage và không có side effect sau Deny.

## 27. Checklist triển khai Delegation audit

- [ ] Phân biệt delegation, role assignment, sharing, impersonation và OBO.
- [ ] Định nghĩa chính xác delegator, delegate, real actor, effective subject, executor.
- [ ] Ghi loại sự kiện và schemaVersion, không dùng event type mơ hồ.
- [ ] Audit grant/request/accept/modify/use/deny/revoke/expiry theo vòng đời thực.
- [ ] Không coi audit event là bằng chứng cấp quyền runtime.
- [ ] Grant scope có tenant, action, resource, điều kiện ABAC, thời hạn và version.
- [ ] Role/delegable subset và delegated privilege không vượt quyền gốc theo policy.
- [ ] AuthN/PEP/PDP/PIP kiểm tra actor, delegation và object trước mỗi use.
- [ ] Ghi decisionId/effect/reason/policyVersion, phân biệt Deny và Indeterminate.
- [ ] Phân biệt decision Permit với execution COMMITTED/ROLLED_BACK.
- [ ] Các thao tác nhạy cảm có audit/outbox trong cùng transaction khi bắt buộc.
- [ ] Không publish Granted/Used COMMITTED trước commit thật.
- [ ] Denial logging có kênh riêng an toàn và không chứa payload nhạy cảm.
- [ ] RequestId/traceId/jobId/causationId liên kết các service và provider.
- [ ] Dùng server-generated eventId và event dedup khi outbox retry.
- [ ] Tenant scope và resource tenant đến từ nguồn tin cậy, không lấy raw body.
- [ ] Revoke/expire/suspend có version và freshness contract rõ.
- [ ] Cache/jobbing/worker không tái dùng Permit quá hiệu lực.
- [ ] Nếu có delegation chains, lưu parent/chain ID, depth, effective scope.
- [ ] Impersonation giữ real actor; workload không bị tính như human checker.
- [ ] Audit store append-only, có least-privilege writer/reader/retention roles.
- [ ] Xem xét hash/checkpoint/WORM theo threat model, không tuyên bố chống giả mạo tuyệt đối.
- [ ] Audit query API có object/field/tenant authorization riêng.
- [ ] Không log token, password, raw signed URL, secret hay PII không cần.
- [ ] Retention, legal hold, data export và masking có policy rõ.
- [ ] Giám sát collector lag, outbox backlog, lost/duplicate events và version drift.
- [ ] Kiểm thử BOLA, Deny side effects, rollback, async worker, revoke, audit reader.
- [ ] Đối soát audit với domain DB, queue và provider; có runbook ứng phó sự cố.
- [ ] Các thay đổi schema/event/policy được review, version hóa và kiểm thử.

## Ghi nhớ

**Delegation audit phải kể lại đúng ai ủy quyền cho ai, ai thực sự hành động nhân danh ai, quyền được dùng trên action/resource/tenant nào, quyết định nào đã được đưa ra, và side effect có thật sự được commit hay không.** Không ghi một field actor mơ hồ; không coi Grant, Permit, JobSubmitted và Committed là một sự kiện. Hãy liên kết danh tính, delegation scope/version, policy/attribute freshness, request/decision/job/transaction IDs bằng audit có cấu trúc, bảo vệ toàn vẹn và quyền đọc.

Một audit trail tốt giúp phát hiện sai phạm, nhưng **không thay thế authorization tại PEP**. Với mỗi use, vẫn cần kiểm tra subject – action – resource – context, RBAC/ABAC, tenant/object scope, revoke/expiry, fail closed khi thiếu Permit, chống TOCTOU/replay và kiểm thử không có side effect trái quyền. Dữ liệu audit cần được ghi bền vững và tối thiểu, không để việc theo dõi delegation trở thành một nguồn rò rỉ secret hoặc thông tin của tenant khác.
