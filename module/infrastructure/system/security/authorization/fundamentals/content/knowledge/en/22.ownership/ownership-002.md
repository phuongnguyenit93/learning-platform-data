# Owner transfer: chuyển quyền sở hữu tài nguyên an toàn

Một tài liệu **D-101** thuộc tenant **T-ALPHA** đang do An quản lý. Khi An chuyển sang bộ phận khác, Bình được giao tiếp nhận tài liệu và trở thành chủ sở hữu mới. Nếu API chỉ nhận **newOwnerId=U-29** rồi cập nhật cột **owner_user_id**, nó có thể tạo ra nhiều vấn đề: An không có thẩm quyền chuyển, Bình chưa thuộc tenant, người dùng khác tự gán mình thành owner, quyền của An chưa bị thu hồi, hoặc thao tác ghi xảy ra sau khi chủ sở hữu đã thay đổi.

**Owner transfer (chuyển quyền sở hữu)** là thao tác thay đổi chủ thể hoặc thực thể được hệ thống công nhận là **owner của một tài nguyên**. Trong authorization, đây không phải một lần sửa trường thông thường: nó thay đổi một **quan hệ có thể được dùng để cấp quyền**. Vì thế phải kiểm tra đầy đủ **ai được đề xuất**, **ai được chấp thuận/chấp nhận**, **ai được trở thành owner**, **tài nguyên ở tenant nào**, **chính sách nào áp dụng**, và **quyền nào thay đổi sau khi chuyển**.

Bài thuộc chương **Ownership**, module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Nội dung kết nối owner transfer với mô hình phân quyền **subject – action – resource – context**, phân biệt AuthN với AuthZ, scoped RBAC, ABAC, quyền trên từng object và tenant, thực thi ở server, chính sách, kiểm toán và kiểm thử lỗ hổng truy cập.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Định nghĩa owner, ownership relation và owner transfer; phân biệt owner với creator, tenant và administrator.
2. Phân biệt **chuyển owner trong cùng tenant**, **chuyển tài nguyên sang tenant khác**, **ủy quyền tạm thời** và **thay đổi role**.
3. Định nghĩa các actor: người yêu cầu, chủ sở hữu hiện tại, người nhận, người phê duyệt và service thực thi.
4. Thiết kế permission và guardrail cho hành động **document:transfer_owner**, không mặc định owner có mọi quyền.
5. Quy định khi nào cần người nhận chấp thuận, khi nào cần approval độc lập, và cơ chế xử lý owner bị vô hiệu hóa.
6. Xây dựng workflow an toàn có version, expiry, tenant membership, transactional update và audit/outbox.
7. Phòng chống tự chiếm quyền sở hữu, IDOR/BOLA, mass assignment, TOCTOU, cache stale và chuyển owner chéo tenant.
8. Đánh giá tác động tới quyền đọc/ghi/ACL/chia sẻ của owner cũ và owner mới, cùng quan hệ parent–child.
9. Tạo ma trận kiểm thử cho trực tiếp API, concurrency, rollback, revoke, jobs, GraphQL và tình huống quản trị.

## 2. Owner là gì?

**Owner** là chủ thể hoặc thực thể mà hệ thống gắn với một resource bằng một **quan hệ sở hữu có ngữ nghĩa bảo mật/nghiệp vụ**. Trong SaaS, một document có thể có trường **ownerUserId**, một project có **ownerTeamId**, một tenant có **billingOwner** và một service có **technicalOwner**. Các loại owner này **không giống nhau** và không nên suy ra quyền của nhau.

Ví dụ:

~~~text
Document:
  id: D-101
  tenantId: T-ALPHA
  ownerUserId: U-17
  createdBy: U-34
  status: draft
  version: 7
~~~

- **ownerUserId=U-17**: An đang chịu trách nhiệm theo chính sách sở hữu tài liệu.
- **createdBy=U-34**: Người đã tạo bản ghi; thông tin lịch sử thường không đổi khi chuyển owner.
- **tenantId=T-ALPHA**: Tổ chức sở hữu/cách ly tài nguyên; không được thay chỉ vì đổi owner.
- **status/version**: Thuộc tính dùng xác định transfer có hợp lệ và bảo vệ cạnh tranh cập nhật.

### 2.1. Owner không phải creator

Creator mô tả **ai đã tạo**; owner mô tả **ai hiện chịu trách nhiệm hoặc có các quyền theo quan hệ owner**. Khi chuyển owner, thông thường chỉ **owner relation** thay đổi; lịch sử người tạo và audit không bị viết lại.

Nếu chính sách cấm tự phê duyệt tài liệu/hóa đơn do mình tạo, chuyển owner **không được phép xóa dấu vết creator để vượt separation of duties (SoD)**.

### 2.2. Owner không phải tenant

Một tài liệu của T-ALPHA được chuyển từ An sang Bình, cả hai là thành viên T-ALPHA. Tenant của tài liệu **vẫn là T-ALPHA**. Đổi **resource.tenantId** sang T-BETA là hoạt động **migration/ownership across tenants** có điều kiện, khóa ngoại, retention, key và chính sách khác; không phải owner transfer đơn giản.

### 2.3. Owner không tự là SuperAdmin

Một hệ thống có thể cho owner sửa title hoặc đề xuất share, nhưng không cho đổi classification, xóa audit, xuất mọi dữ liệu, sửa global policy hoặc chuyển ownership tùy ý. Quyền theo owner là **policy được định nghĩa**, không phải đặc quyền mặc định vô hạn.

Một role **TenantAdmin** cũng chỉ có quyền trong tenant và những action được policy cấp, không tự chuyển owner của mọi object hay mọi tenant.

## 3. Ví dụ xuyên suốt: hai tenant và một tài liệu

Dữ liệu mẫu giả định:

| Tài nguyên | Tenant | Owner | Creator | Project | Status | Version |
|---|---|---|---|---|---|---:|
| D-101 | T-ALPHA | U-17 (An) | U-34 | P-10 | draft | 7 |
| D-102 | T-ALPHA | U-29 (Bình) | U-29 | P-20 | approved | 3 |
| D-201 | T-BETA | U-70 (Dũng) | U-70 | P-90 | draft | 12 |

Principal:

| Người | Role/quan hệ | Phạm vi |
|---|---|---|
| U-17 (An) | DocumentOwner; permission transfer-own theo policy | T-ALPHA/P-10 |
| U-29 (Bình) | ProjectMember, đủ điều kiện nhận ownership | T-ALPHA/P-10 |
| U-34 (Chi) | TenantOwnershipManager có approval hạn chế | T-ALPHA |
| U-70 (Dũng) | DocumentOwner | T-BETA |
| ownership-worker | Thực thi transfer đã được ủy quyền | Job được giao và tenant đã xác minh |

Yêu cầu **An chuyển D-101 cho Bình** có thể được Permit nếu cả hai cùng tenant, Bình có membership active, D-101 ở trạng thái cho phép, policy cho owner đề xuất transfer và Bình đã chấp nhận theo quy trình.

Yêu cầu **An chuyển D-101 cho Dũng (T-BETA)** phải bị từ chối trong luồng transfer nội tenant; không thể hợp thức hóa bằng cách gửi **tenantId=T-BETA**. Nếu Chi có quyền quản lý ownership của T-ALPHA, cô ấy vẫn không trở thành GlobalAdmin và không được dùng quyền ấy để chuyển D-201 ở T-BETA.

### 3.1. Quyền trước và sau chuyển

| Khả năng | Trước khi chuyển D-101 | Sau khi chuyển hợp lệ |
|---|---|---|
| U-17 có quyền dựa trên owner | Có nếu policy cho phép | Không còn do owner relation |
| U-29 có quyền dựa trên owner | Chưa có | Có nếu role/policy và guardrail khác thỏa |
| U-17 còn quyền khác do share/project? | Có thể | Có thể vẫn có theo grant độc lập |
| createdBy | U-34 | Vẫn là U-34 |
| tenantId | T-ALPHA | Vẫn là T-ALPHA |
| resource version | 7 | Tăng theo cập nhật có kiểm soát |
| audit trail | Lịch sử cũ | Có thêm event transfer |

**Không đồng nhất việc mất quyền owner với việc mất mọi quyền.** Nếu An vẫn là ProjectViewer hoặc được share riêng, An có thể tiếp tục đọc theo grant độc lập. Muốn thu hồi tất cả quyền cần policy và các hành động revoke tương ứng.

## 4. Owner transfer là một action cần permission riêng

Hành động chuyển owner nên được mô hình hóa rõ, ví dụ:

~~~text
document:read
document:update
document:share
document:transfer_owner
document:transfer_owner:request
document:transfer_owner:accept
document:transfer_owner:approve
document:transfer_owner:cancel
~~~

Không phải hệ thống nào cũng cần tất cả permission tách biệt. Nhưng **document:update** thông thường không nên bao hàm tự động **document:transfer_owner**, vì thay owner là thay một đầu vào authorization.

### 4.1. Mô hình quyết định

~~~text
Subject:
  actor U-17, authenticated, enabled
Action:
  document:transfer_owner:request
Resource:
  Document D-101, tenant T-ALPHA, owner U-17, status draft, version 7
Context:
  active tenant T-ALPHA,
  target owner U-29,
  policy version v13,
  purpose = responsibility_handover,
  request timestamp,
  approval/consent state
Decision:
  Permit | Deny | Indeterminate
~~~

**newOwnerId** không phải một resource độc lập duy nhất; nó là **đối tượng đích của quan hệ mới**. Policy cần đánh giá quyền actor và **điều kiện hợp lệ của người nhận**. Đánh giá một phía rồi bỏ qua người nhận dễ tạo owner không truy cập được, sai tenant hoặc owner không đồng ý.

### 4.2. Hai lớp kiểm tra

1. **Function/action-level:** Caller có được yêu cầu/chấp thuận/thực thi transfer không?
2. **Object/relationship-level:** Caller có quyền với đúng D-101 và target U-29 trong tenant/scope, ở trạng thái hiện tại không?

Nếu một API chỉ kiểm tra người dùng có role Editor ở đâu đó mà không xét scope resource thì có thể gặp cả BFLA và BOLA.

## 5. Ai được quyền chuyển Owner?

Một hệ thống cần đặc tả actor theo **ngữ nghĩa nghiệp vụ**, không chỉ theo tên role.

| Actor | Quyền có thể có | Giới hạn thường cần |
|---|---|---|
| Owner hiện tại | Đề xuất chuyển tài nguyên mình đang sở hữu | Cần permission transfer-own, tenant, state, recipient phù hợp |
| Recipient (owner mới) | Chấp nhận/từ chối đề nghị | Chỉ đối với transfer đích danh cho mình |
| TenantOwnershipManager | Hỗ trợ chuyển khi owner rời tổ chức | Scope tenant, lý do, approval, không vượt chính sách |
| Approver độc lập | Duyệt transfer có rủi ro cao | Không tự phê duyệt theo SoD nếu policy cấm |
| System/workflow worker | Thực thi request đã duyệt | Job identity, expiry, version và scope |
| Global operator (nếu có) | Hỗ trợ theo workflow break-glass riêng | Quyền ngắn hạn, audit, mục đích và scope tối thiểu |

**Một owner đã mất membership tenant** có thể không còn quyền tự chuyển. Hệ thống nên có **admin recovery workflow** được kiểm soát, thay vì bỏ qua membership check cho mọi yêu cầu.

### 5.1. Tại sao recipient cần đủ điều kiện?

Một người nhận có thể:

- Chưa thuộc tenant hoặc đã bị suspended.
- Có membership nhưng không thuộc project có chứa resource.
- Chưa đủ clearance để chịu trách nhiệm cho tài liệu confidential.
- Là service account không được phép nhận owner của loại tài nguyên đó.
- Có role xung đột với nhiệm vụ hiện tại.
- Không chấp nhận nghĩa vụ liên quan retention, phê duyệt hoặc SLA.

Vì vậy, phải xác minh **recipient membership, trạng thái, loại principal, scope và chính sách tài nguyên**, không chỉ kiểm tra userId tồn tại.

### 5.2. Không phải mọi trường hợp đều cần consent

Một số workflow cho phép owner chủ động chuyển tài liệu nội bộ ngay. Các tài nguyên nhạy cảm, role privileged, tenant/account ownership hoặc trách nhiệm pháp lý có thể yêu cầu **recipient acceptance** và **dual approval**.

Các bước phụ thuộc yêu cầu sản phẩm; phải xác định rõ quy trình, không mặc định mọi transfer là tức thì hoặc mọi transfer đều cần cùng một mẫu phê duyệt.

## 6. Owner transfer khác Delegation, Share và Tenant migration

| Hành động | Điều gì thay đổi? | Quyền owner cũ | Tenant |
|---|---|---|---|
| **Owner transfer** | Quan hệ owner của resource | Mất quyền owner-derived sau khi commit | Thường giữ nguyên |
| **Share/ACL grant** | Thêm người được đọc/ghi | Owner không đổi | Giữ nguyên trừ sharing cross-tenant được kiểm soát |
| **Delegation** | Ủy quyền một số action trong thời hạn | Owner không đổi | Scope theo delegation |
| **Role assignment** | Grant role/permission cho principal | Owner resource không đổi | Assignment có scope |
| **Team ownership change** | Team owner của object thay đổi | Tùy policy team membership | Thường giữ nguyên |
| **Tenant migration** | Resource đổi tổ chức sở hữu | Cần xử lý toàn bộ mapping và quyền | **Đổi tenant**, workflow riêng |
| **Delete ownership** | Bỏ owner mà không thay thế | Có thể làm resource orphan | Cần policy orphan/retention |

**Đừng dùng transfer để giải quyết vấn đề chỉ cần sharing.** Nếu người mới cần cùng biên tập mà An vẫn chịu trách nhiệm, share/collaborator thường phù hợp hơn. Nếu An đi vắng một tuần, có thể cần delegation có expiry thay vì chuyển ownership vĩnh viễn.

### 6.1. Owner và legal/controller ownership

Một ứng dụng có thể có owner nghiệp vụ, người chịu trách nhiệm phê duyệt và chủ thể sở hữu dữ liệu theo hợp đồng pháp lý. Chúng là quan hệ khác nhau. **Đổi document.owner_user_id không chuyển quyền sở hữu pháp lý của dữ liệu giữa doanh nghiệp**, trừ khi có một workflow được định nghĩa tương ứng.

## 7. Policy cho Owner transfer trong cùng Tenant

Một policy minh họa, **không phải DSL chuẩn của mọi engine**:

~~~text
PERMIT document:transfer_owner IF
  actor.authenticated == true
  AND actor.enabled == true
  AND verifiedTenantId == document.tenantId
  AND actor has active membership in document.tenantId
  AND actor has transfer permission scoped to document
  AND (
    actor.id == document.ownerId
    OR actor has tenant:ownership:manage in document.tenantId
  )
  AND target.id != document.ownerId
  AND target is active member of document.tenantId
  AND target eligible for document.projectId/classification
  AND document.status is transferable
  AND document.legalHold does not forbid transfer
  AND required recipient consent/approval has been satisfied
  AND no higher-priority Deny applies
ELSE DO NOT PERMIT
~~~

Điều kiện **actor.id == document.ownerId** chỉ cho phép **owner được xét trong nhánh policy**, không tự thay thế permission. Nếu một API công khai cho mọi owner chuyển bất kỳ resource nào do mình sở hữu, phải viết rõ đó là chính sách đã được review.

### 7.1. Source of truth

- **actor.id** từ session/token được AuthN.
- **verifiedTenantId** từ tenant context được server xác minh.
- **document.tenantId/ownerId/status/version** từ database hoặc resource service đáng tin.
- **target.id, active membership, eligibility** từ IAM/membership/project policy.
- **approval/consent** từ record đã xác minh, không từ body boolean do caller gửi.
- **policy version/effect** từ PDP thực sự đang áp dụng.

Không tin các trường **currentOwnerId**, **tenantId**, **isApproved** hay **force** do client tự khai là sự thật.

### 7.2. Explicit Deny và giá trị thiếu

Nếu resource ở trạng thái locked hoặc có legal hold cấm transfer, một role TenantAdmin không được bỏ qua guardrail vì tên role rộng. Nếu PIP không lấy được membership của recipient, kết quả là **không có Permit đáng tin**; không suy “không biết bị cấm nên cho phép”.

## 8. Hai mô hình workflow: trực tiếp và có chấp nhận

### 8.1. Direct transfer

Luồng đơn giản phù hợp khi quyền và điều kiện đã đủ:

1. Actor gửi request transfer target.
2. Server AuthN, xác minh tenant, resource và quyền của actor.
3. Server kiểm tra recipient đủ điều kiện.
4. Kiểm tra trạng thái, version, SoD và guardrail.
5. Transaction cập nhật owner, version, audit/outbox.
6. Trả kết quả, invalidation cache và phát event sau commit.

Nên dùng trực tiếp khi nghiệp vụ cho phép **chuyển không cần consent**. Không dùng direct route như đường tắt cho tài nguyên bắt buộc nhận chấp thuận.

### 8.2. Transfer cần recipient acceptance

Nếu cần đồng ý, việc gửi request chỉ tạo một **transfer intent** chưa đổi owner.

~~~mermaid
stateDiagram-v2
    [*] --> Pending: Owner yêu cầu transfer
    Pending --> Accepted: Recipient đồng ý
    Pending --> Rejected: Recipient từ chối
    Pending --> Cancelled: Caller có quyền hủy
    Pending --> Expired: Quá hạn
    Accepted --> PendingApproval: Nếu policy cần phê duyệt
    Accepted --> Committed: Nếu không cần approval, re-authorize + commit
    PendingApproval --> Committed: Approver hợp lệ, re-authorize + commit
    PendingApproval --> Rejected: Approval bị từ chối
    Committed --> [*]
    Rejected --> [*]
    Cancelled --> [*]
    Expired --> [*]
~~~

Sơ đồ là mô hình minh họa; hệ thống có thể dùng trạng thái **approved** hoặc **executing** tách riêng. Quan trọng là **Pending không tạo quyền owner** và trạng thái **Committed chỉ xảy ra sau update thành công**.

### 8.3. Tại sao phải re-authorize khi Accept?

Giữa lúc yêu cầu và lúc recipient chấp nhận, có thể xảy ra:

- An mất permission transfer.
- Bình rời tenant hoặc project.
- D-101 bị đổi owner do yêu cầu khác.
- D-101 được khóa/archived.
- Policy thay đổi, thêm approval bắt buộc.
- Intent quá hạn hoặc đã bị hủy.

Do đó, **acceptance không phải bằng chứng vĩnh viễn rằng transfer vẫn hợp lệ**. Ngay trước commit, phải đánh giá lại policy và version/freshness phù hợp. Một token hoặc quyết định cũ chưa chắc còn hiệu lực.

### 8.4. Người nhận không thể “chấp nhận hộ”

API accept phải xác minh **recipient principal == intent.toOwnerId**, trừ một cơ chế đại diện có ủy quyền tường minh. Không dùng **recipientId** trong body để nói “tôi là người nhận” nếu AuthN khác.

## 9. Ma trận quyền cho các hành động của Workflow

| Bước | Action | Actor hợp lệ | Resource liên quan |
|---|---|---|---|
| Request | document:transfer_owner:request | Owner hoặc manager được cấp | Document và target user |
| View pending | document:transfer_owner:read_request | Các bên được policy cho xem | TransferIntent |
| Accept | document:transfer_owner:accept | Recipient hoặc delegate được cấp | TransferIntent đích danh |
| Reject | document:transfer_owner:reject | Recipient hoặc approver phù hợp | TransferIntent |
| Cancel | document:transfer_owner:cancel | Requester/owner/manager theo policy | Pending intent |
| Approve | document:transfer_owner:approve | Approver độc lập có scope | TransferIntent và Document |
| Commit | document:transfer_owner:execute | Worker/service được kiểm soát | Document và Intent |
| Audit review | audit:ownership:read | Auditor có permission riêng | AuditEvent trong scope |

Tài nguyên **TransferIntent** cũng cần object-level authorization. Một người có thể có quyền xem D-101 nhưng không được xem thông tin người nhận hoặc lý do transfer nhạy cảm, và ngược lại.

### 9.1. SoD cho transfer nhạy cảm

Nếu policy yêu cầu phê duyệt độc lập, actor không được tự request, accept và approve cùng một giao dịch chỉ bằng việc kích hoạt các role khác nhau. Kiểm tra **identity và relationship với intent**, không chỉ tên role.

### 9.2. Trường hợp recipient không tồn tại

Nếu recipientId không tồn tại, ngoài tenant hoặc suspended, server nên từ chối request trước khi làm owner thay đổi. Response công khai có thể dùng lỗi chung **RECIPIENT_NOT_ELIGIBLE** để tránh lộ danh tính người dùng tenant khác.

## 10. Luồng bảo mật từ yêu cầu đến cập nhật

~~~mermaid
sequenceDiagram
    participant A as Actor / Client
    participant API as API / PEP
    participant DB as Resource DB
    participant IAM as Membership PIP
    participant PDP as PDP / Policy
    participant O as Audit Outbox

    A->>API: POST transfer D-101 to U-29
    API->>API: Authenticate, resolve verified tenant
    API->>DB: Load D-101 + owner + version
    DB-->>API: owner U-17, tenant T-ALPHA, v7
    API->>IAM: Check actor/recipient membership + eligibility
    IAM-->>API: Verified scoped attributes
    API->>PDP: Check transfer_owner on D-101 to U-29
    PDP-->>API: Permit or Deny/Indeterminate
    alt Permit and required consents satisfied
        API->>DB: Transaction + conditional owner/version update
        DB->>O: Append audit/outbox in same transaction
        DB-->>API: Committed / Conflict
        API-->>A: Transfer result
    else Not Permit
        API-->>A: Denied or unavailable, no owner mutation
    end
~~~

**PEP** ở server bảo đảm không có write trước khi có Permit. **PDP** đánh giá policy, **PIP** cung cấp membership/owner/status/relationship, **PAP** quản lý phiên bản policy. Cùng một ứng dụng có thể chứa cả bốn trách nhiệm; tên thành phần không quan trọng bằng việc **không bỏ qua điểm kiểm tra**.

### 10.1. Chỉ thay owner khi đã đủ điều kiện

Chuyển owner không nên diễn ra ở bước **request** nếu quy trình yêu cầu acceptance. Pending intent phải được lưu như một đối tượng riêng, không cấp owner-derived quyền cho recipient trước commit.

### 10.2. Sự kiện sau commit

Event **DocumentOwnershipTransferred** có thể được phát qua transactional outbox sau khi commit. Consumers cập nhật cache/search/notification; event bị lặp phải được xử lý idempotent. Không gửi event “transfer thành công” trước khi database commit rồi để hệ thống khác cấp quyền theo thay đổi chưa xảy ra.

## 11. Mô hình dữ liệu SQL cho Owner transfer

Một schema PostgreSQL minh họa (các bảng audit/outbox bên dưới để ở mức khái niệm):

~~~sql
CREATE TABLE tenants (
  id uuid PRIMARY KEY,
  status text NOT NULL
    CHECK (status IN ('active', 'suspended', 'deleted'))
);

CREATE TABLE tenant_memberships (
  tenant_id uuid NOT NULL REFERENCES tenants(id),
  user_id uuid NOT NULL,
  active boolean NOT NULL DEFAULT true,
  membership_version bigint NOT NULL DEFAULT 1,
  PRIMARY KEY (tenant_id, user_id)
);

CREATE TABLE documents (
  tenant_id uuid NOT NULL REFERENCES tenants(id),
  id uuid NOT NULL,
  owner_user_id uuid NOT NULL,
  created_by_user_id uuid NOT NULL,
  project_id uuid NOT NULL,
  status text NOT NULL,
  version bigint NOT NULL DEFAULT 1,
  PRIMARY KEY (tenant_id, id),
  FOREIGN KEY (tenant_id, owner_user_id)
    REFERENCES tenant_memberships (tenant_id, user_id)
);

CREATE TABLE ownership_transfer_requests (
  tenant_id uuid NOT NULL,
  id uuid NOT NULL,
  document_id uuid NOT NULL,
  from_owner_user_id uuid NOT NULL,
  to_owner_user_id uuid NOT NULL,
  requested_by_user_id uuid NOT NULL,
  status text NOT NULL
    CHECK (status IN (
      'pending', 'accepted', 'pending_approval',
      'rejected', 'cancelled', 'expired', 'committed'
    )),
  expected_document_version bigint NOT NULL,
  expires_at timestamptz NOT NULL,
  requested_at timestamptz NOT NULL DEFAULT now(),
  accepted_at timestamptz,
  approved_by_user_id uuid,
  committed_at timestamptz,
  PRIMARY KEY (tenant_id, id),
  FOREIGN KEY (tenant_id, document_id)
    REFERENCES documents (tenant_id, id),
  FOREIGN KEY (tenant_id, to_owner_user_id)
    REFERENCES tenant_memberships (tenant_id, user_id)
);
~~~

### 11.1. Vì sao khóa ngoại chứa tenant_id?

Một recipient U-70 chỉ có membership T-BETA không thể trở thành owner của document T-ALPHA nếu hệ thống kiểm tra đúng cặp **(tenant_id, user_id)**. Composite FK giúp ngăn một số trường hợp dữ liệu liên kết sai tenant; nó vẫn **không chứng minh membership.active=true**, không kiểm tra clearance/SoD và không thực thi permission.

### 11.2. CreatedBy không được sửa theo owner

Trường **created_by_user_id** lưu sự kiện tạo object, khác với **owner_user_id**. Đừng cập nhật đồng loạt cả hai chỉ vì đổi owner. Nếu cần xóa user cũ theo chính sách dữ liệu cá nhân, phải xử lý lịch sử/nhân danh thông qua quy trình riêng thay vì tự xuyên tạc audit.

### 11.3. Tại sao lưu expected_document_version?

Một intent được lập khi D-101 ở version 7. Nếu owner hoặc status bị thay đổi trước khi accept, version có thể không còn khớp. Policy có thể yêu cầu người dùng yêu cầu lại hoặc thực hiện revalidation với các trường hợp thay đổi không ảnh hưởng. **Không âm thầm chấp nhận intent dựa trên owner đã lỗi thời.**

### 11.4. Ràng buộc một transfer Pending

Có thể chỉ cho một pending intent tại một thời điểm trên một document, hoặc cho nhiều intent nhưng chỉ một được commit. Nếu cần giới hạn một pending, dùng unique index/transaction theo **(tenant_id, document_id)** và status hợp lệ, kèm quy trình xử lý expired/cancelled. Dù có nhiều pending intent, điều kiện owner/version khi commit phải đảm bảo **chỉ một transfer hợp lệ thành công**.

### 11.5. Không để owner bị orphan

Một document có ownerUserId trỏ tới user vừa bị xóa vĩnh viễn có thể không thể được quản trị. Hãy có policy offboarding: chuyển owner sang một principal/team hợp lệ trước khi xóa, hoặc quy trình recovery có quyền và audit. Không mặc định null owner được Permit trong mọi action.

## 12. Transaction: cập nhật owner và audit nguyên tử

Với **direct transfer** trong cùng database, một phác thảo giao dịch:

~~~sql
BEGIN;

-- A. Transaction đã có authenticated actor và authorized tenant
--    từ service; không tin tenant_id do client tự khai.
SELECT id, owner_user_id, status, version
FROM documents
WHERE tenant_id = :verified_tenant_id
  AND id = :document_id
FOR UPDATE;

-- B. Kiểm tra role/permission actor, tenant membership của người nhận,
--    project eligibility, status và legal hold.
--    Nếu policy yêu cầu consent/approval, kiểm tra intent đã hoàn thành.
--    Nếu Deny/Indeterminate -> ROLLBACK, không UPDATE.

SELECT user_id, active, membership_version
FROM tenant_memberships
WHERE tenant_id = :verified_tenant_id
  AND user_id = :new_owner_user_id
FOR SHARE;

-- C. Chỉ update nếu vẫn đúng owner/version được kiểm tra.
UPDATE documents
SET owner_user_id = :new_owner_user_id,
    version = version + 1
WHERE tenant_id = :verified_tenant_id
  AND id = :document_id
  AND owner_user_id = :expected_old_owner_user_id
  AND version = :expected_version
  AND status = 'draft'
RETURNING tenant_id, id, owner_user_id, version;

-- D. Chỉ khi chính xác 1 row được cập nhật và policy còn hợp lệ:
--    INSERT ownership audit event và outbox event trong CÙNG transaction.
--    Nếu không có row hoặc audit/outbox lỗi: ROLLBACK.
--    Các bước COMMIT/ROLLBACK phải được code transaction điều phối.

COMMIT;
~~~

Đây là **phác thảo trình tự**, không phải SQL hoàn chỉnh có thể tự chạy vì các bước kiểm tra policy và điều kiện rollback nằm ở service/transaction. Phần **status='draft'** chỉ là policy ví dụ; production dùng điều kiện đã được phê duyệt. Nếu tài nguyên thuộc nhiều bảng và có liên kết cần cập nhật, phải xác định rõ tất cả thay đổi nào bắt buộc đồng bộ.

### 12.1. Tại sao cần kiểm tra số hàng update?

Nếu **UPDATE** trả 0 hàng, có thể owner đã đổi, version thay, document bị khóa hoặc ID ngoài scope. API **không báo thành công** và không ghi audit “owner transferred” khi row không đổi. Cân nhắc response 404/409 theo khả năng tiết lộ thông tin và hợp đồng.

### 12.2. Khóa document không tự khóa membership từ IAM khác

Row lock trên document bảo vệ concurrent update document trong database đó. Nếu IAM hoặc membership service ở hệ thống khác, việc recipient bị revoke có thể diễn ra giữa check và commit mà lock document không chặn được. Cần **freshness/consistency contract**, version fence, transaction chung nếu khả thi hoặc recheck gần điểm ghi, đặc biệt cho action nhạy cảm.

### 12.3. Thứ tự khóa và deadlock

Nếu transfer ảnh hưởng nhiều object/bảng, lấy khóa theo thứ tự ổn định, giữ transaction ngắn, giới hạn thời gian và thiết kế retry khi deadlock. Không gọi dịch vụ mạng từ xa trong transaction đang giữ nhiều row lock nếu có thể tránh; nhưng cũng không bỏ qua reauthorization. Cách tối ưu phụ thuộc kiến trúc và threat model.

## 13. TypeScript/Express: direct transfer có guardrail

Ví dụ minh họa sau dành cho trường hợp sản phẩm **cho phép direct owner transfer** khi actor được cấp quyền. Nếu nghiệp vụ bắt buộc recipient acceptance, endpoint này chỉ có thể dùng trong workflow đã đáp ứng acceptance hoặc phải thay bằng flow intent.

Giả định:

- **requireAuthentication** đã tạo principal tin cậy.
- **resolveAuthorizedTenantContext** kiểm tra membership của actor trong tenant.
- **db.transaction** cung cấp row locking, có rollback khi exception.
- **tx.memberships**, **tx.documents**, **tx.authorization** dùng nguồn tin cậy.
- **tx.auditOutbox** ghi audit và event trong cùng transaction.

~~~ts
type Principal = {
  id: string;
  enabled: boolean;
};

type TenantContext = {
  tenantId: string;
  principal: Principal;
};

type DocumentMeta = {
  id: string;
  tenantId: string;
  ownerUserId: string;
  createdByUserId: string;
  projectId: string;
  status: "draft" | "approved" | "archived";
  version: number;
};

type TransferResult =
  | { kind: "success"; documentId: string; newOwnerId: string }
  | { kind: "not_found" }
  | { kind: "denied" }
  | { kind: "conflict" }
  | { kind: "unavailable" };

function parseTransferInput(body: unknown):
  { newOwnerId: string; expectedVersion: number } | null {
  if (body === null || typeof body !== "object" ||
      Array.isArray(body)) return null;

  const b = body as Record<string, unknown>;
  const keys = Object.keys(b);
  if (keys.length !== 2 ||
      !keys.includes("newOwnerId") ||
      !keys.includes("expectedVersion")) return null;
  if (typeof b.newOwnerId !== "string" ||
      !/^U-[0-9]+$/.test(b.newOwnerId)) return null;
  if (typeof b.expectedVersion !== "number" ||
      !Number.isSafeInteger(b.expectedVersion) ||
      b.expectedVersion < 1) return null;

  return {
    newOwnerId: b.newOwnerId,
    expectedVersion: b.expectedVersion
  };
}

app.post(
  "/api/tenants/:tenantKey/documents/:id/transfer-owner",
  requireAuthentication,
  async (req, res) => {
    const input = parseTransferInput(req.body);
    if (!input) {
      return res.status(422).json({ code: "INVALID_TRANSFER_INPUT" });
    }

    const actor = req.principal as Principal;
    let ctx: TenantContext;
    try {
      ctx = await resolveAuthorizedTenantContext(
        actor, req.params.tenantKey
      );
    } catch {
      return res.status(503).json({ code: "TENANT_CONTEXT_UNAVAILABLE" });
    }
    if (!ctx) return res.sendStatus(404);

    let result: TransferResult;
    try {
      result = await db.transaction(async (tx): Promise<TransferResult> => {
        const document: DocumentMeta | null =
          await tx.documents.lockByIdWithinTenant({
            id: req.params.id,
            tenantId: ctx.tenantId
          });
        if (!document) return { kind: "not_found" };

        if (document.version !== input.expectedVersion) {
          return { kind: "conflict" };
        }
        if (document.ownerUserId === input.newOwnerId) {
          return { kind: "conflict" };
        }

        const recipient = await tx.memberships.getForUpdate({
          userId: input.newOwnerId,
          tenantId: ctx.tenantId
        });
        if (!recipient || !recipient.active) {
          return { kind: "denied" };
        }

        const decision = await tx.authorization.decide({
          subject: actor,
          action: "document:transfer_owner",
          resource: document,
          context: {
            tenantId: ctx.tenantId,
            recipientUserId: input.newOwnerId,
            recipientMembershipVersion: recipient.version
          }
        });
        if (decision.effect === "Deny") return { kind: "denied" };
        if (decision.effect !== "Permit") {
          return { kind: "unavailable" };
        }

        // Điều kiện nội bộ: cùng tenant, owner cũ và version phải khớp.
        const changed = await tx.documents.updateOwnerIfCurrent({
          tenantId: ctx.tenantId,
          id: document.id,
          expectedOwnerId: document.ownerUserId,
          expectedVersion: document.version,
          newOwnerId: input.newOwnerId,
          requiredStatus: "draft"
        });
        if (changed !== 1) {
          throw new Error("CONCURRENT_OWNER_CHANGE");
        }

        await tx.auditOutbox.recordOwnershipTransfer({
          tenantId: ctx.tenantId,
          documentId: document.id,
          oldOwnerId: document.ownerUserId,
          newOwnerId: input.newOwnerId,
          actorId: actor.id,
          policyVersion: decision.policyVersion
        });

        return {
          kind: "success",
          documentId: document.id,
          newOwnerId: input.newOwnerId
        };
      });
    } catch {
      // Transaction phải rollback nếu update/audit/outbox gặp lỗi.
      return res.status(503).json({ code: "TRANSFER_NOT_COMPLETED" });
    }

    if (result.kind === "not_found") return res.sendStatus(404);
    if (result.kind === "denied") return res.sendStatus(403);
    if (result.kind === "conflict") {
      return res.status(409).json({ code: "OWNER_OR_VERSION_CHANGED" });
    }
    if (result.kind !== "success") {
      return res.status(503).json({ code: "AUTHORIZATION_UNAVAILABLE" });
    }
    return res.status(200).json({
      documentId: result.documentId,
      newOwnerId: result.newOwnerId
    });
  }
);
~~~

**Đây là code giảng giải**, không phải production drop-in. Trong hiện thực thật, **resolveAuthorizedTenantContext** cần kết quả typed thay vì mọi exception là unavailable; **tx.authorization.decide** phải kiểm tra scoped RBAC, ABAC, actor permission, project eligibility, status, legal hold, required consent/approval, các explicit Deny và freshness. Dịch vụ membership cần đảm bảo version có ý nghĩa; **getForUpdate** chỉ khóa được dữ liệu nếu membership cùng database/transaction.

Ví dụ **requiredStatus=draft** là guardrail minh họa; không ngầm hiểu tài liệu approved luôn không được chuyển owner ở mọi hệ thống. Với conflict ở bước UPDATE, nên dùng typed error để trả 409; code cố tình đơn giản hóa mapping lỗi còn 503.

### 13.1. Không nhận oldOwnerId hay tenantId từ body

Hàm parseTransferInput chỉ chấp nhận **newOwnerId** và **expectedVersion**. Old owner, tenant và document state đến từ nguồn server. Nếu client gửi thêm **oldOwnerId**, **tenantId**, **isApproved** hoặc **force**, ví dụ này reject payload.

### 13.2. Audit phải ghi owner cũ từ record đã khóa

Không ghi owner cũ bằng giá trị client gửi. Nếu actor gửi oldOwnerId=U-17 trong lúc owner thực đã là U-29, audit sẽ gây hiểu nhầm. Ghi từ resource metadata trong cùng transaction.

### 13.3. Transfer thành công không có nghĩa mọi permission đều mở

Sau khi owner đổi, người nhận vẫn cần membership tenant, role/permission tương ứng và trạng thái resource đáp ứng policy để thực hiện action. Hệ thống không nên dùng chuyển owner để bypass classification hoặc quy định không tự duyệt.

## 14. Workflow có acceptance: xác minh intent và commit

Khi chính sách bắt buộc recipient đồng ý, API nên tạo **transfer request** thay vì đổi owner ngay:

~~~http
POST /api/tenants/T-ALPHA/documents/D-101/ownership-transfer-requests
Content-Type: application/json
Authorization: Bearer <TEST_TOKEN_U17>

{
  "toOwnerUserId": "U-29",
  "expectedDocumentVersion": 7
}
~~~

Sau khi policy request Permit, server lưu intent:

~~~json
{
  "transferId": "OT-701",
  "documentId": "D-101",
  "tenantId": "T-ALPHA",
  "fromOwnerUserId": "U-17",
  "toOwnerUserId": "U-29",
  "status": "pending",
  "expectedDocumentVersion": 7,
  "expiresAt": "2026-12-01T12:00:00Z"
}
~~~

Các ID và thời gian là **dữ liệu minh họa**, không phải yêu cầu từ một hệ thống thật.

### 14.1. Accept không nhận lại resource state từ client

~~~http
POST /api/tenants/T-ALPHA/ownership-transfers/OT-701/accept
Authorization: Bearer <TEST_TOKEN_U29>
~~~

Server phải lấy intent đã lưu, xác minh **U-29 chính là recipient**, tenant và version phù hợp, intent chưa expired/cancelled, actor/target còn đủ điều kiện. Nếu cần approval, accept chỉ chuyển sang **pending_approval**, không thay owner ngay.

### 14.2. Approve có điều kiện SoD

Khi approver ký duyệt, hệ thống kiểm tra scope và rule độc lập. Một policy có thể cấm requester hoặc recipient tự approve. Nếu approver không còn role hoặc đã rời tenant, không Permit dù intent được tạo lúc họ còn quyền.

### 14.3. Commit intent một lần

Khi đã đủ acceptance/approval, cần transaction:

1. Khóa intent và document theo tenant.
2. Xác minh intent còn ở trạng thái sẵn sàng.
3. Xác minh **document.ownerId == intent.fromOwnerUserId** và version phù hợp.
4. Recheck membership, resource policy và target eligibility.
5. Update owner bằng CAS/conditional update.
6. Đánh dấu intent **committed**; ghi audit/outbox trong cùng transaction.
7. Nếu có bất kỳ lỗi nào, rollback toàn bộ; không để intent committed trong khi owner chưa đổi.

Một intent đã committed được gọi lại cần xử lý idempotent theo hợp đồng, **không chuyển lại tài nguyên lần nữa**.

## 15. Transaction, TOCTOU và concurrent transfers

**TOCTOU (time-of-check to time-of-use)** là khoảng thời gian giữa lúc quyền/metadata được kiểm tra và lúc thay đổi được ghi.

### 15.1. Hai actor chuyển cùng một tài liệu

Giả sử D-101 ban đầu owner=U-17, version=7:

1. An yêu cầu chuyển cho Bình, dựa trên version 7.
2. Tenant manager đồng thời yêu cầu chuyển cho Chi, cũng dựa trên version 7.
3. Một giao dịch cập nhật trước, tăng version lên 8.
4. Giao dịch còn lại phải thấy version/owner không khớp và **không ghi đè**.

~~~mermaid
sequenceDiagram
    participant A as Transfer A: to U-29
    participant DB as Documents DB
    participant B as Transfer B: to U-34

    A->>DB: Read owner U-17, version 7
    B->>DB: Read owner U-17, version 7
    A->>DB: CAS owner U-17/v7 -> U-29/v8
    DB-->>A: 1 row updated
    B->>DB: CAS owner U-17/v7 -> U-34
    DB-->>B: 0 rows / conflict
~~~

Một cập nhật phiên bản có điều kiện ngăn **lost update** trên document. Nếu cần bảo đảm membership/approval cũng không đổi trước commit, phải xét transaction/lock/version trên những nguồn tương ứng.

### 15.2. Permission bị thu hồi giữa check và commit

Nếu An bị thu hồi permission transfer trong khi request đang chạy, kết quả phụ thuộc **revocation consistency contract**. Có thể yêu cầu đọc policy version hiện hành, recheck ở thời điểm commit hoặc dùng decision lease có expiry. Một transaction chỉ khóa document không bảo đảm IAM ở hệ thống khác đứng yên.

### 15.3. Resource đổi classification hoặc trạng thái

Nếu D-101 chuyển sang confidential hoặc locked trước commit, điều kiện mới có thể cấm transfer. Phải kiểm tra trạng thái tại điểm ghi hoặc dùng version fence; không trả success chỉ vì policy đã Permit trên status cũ.

### 15.4. Retry và idempotency

Client có thể timeout sau khi transaction commit. Retry cùng request **không được chuyển tài nguyên thêm lần nữa**. Có thể sử dụng idempotency key ràng buộc với actor, tenant, document, target, operation và payload hash, lưu kết quả, đặt thời hạn và so sánh request identity.

Không dùng key của user khác hoặc payload khác để trả kết quả ownership transfer; đó có thể là BOLA trên lịch sử job.

## 16. Quyền sau transfer: Owner-derived và Explicit ACL

Sự thay đổi quyền cần được thiết kế, không để phát sinh ngẫu nhiên từ code.

### 16.1. Owner-derived permissions

Nếu policy viết “người là owner hiện hành có thể update draft”, sau commit:

- Old owner không còn match điều kiện **subject.id == resource.ownerId**.
- New owner bắt đầu match điều kiện owner, **nếu** còn role permission, tenant membership và các guardrail khác.
- API có thể Deny request đang dùng cache owner cũ nếu freshness/version phù hợp.

Một grant dựa trên owner có thể được **tính động** thay vì phải ghi một bản ghi ACL mới. Điều đó giảm nguy cơ quên revoke, nhưng vẫn cần invalidation nếu owner được cache.

### 16.2. Explicit shares và collaborator

Sau transfer, các ACL đã cấp riêng có thể:

1. Giữ nguyên nếu chính sách xem chúng độc lập với owner.
2. Bị revoke/đánh giá lại nếu policy nói share do owner cũ cấp hết hiệu lực.
3. Chuyển sang approval của owner mới khi có workflow.

Không có lựa chọn chung cho mọi sản phẩm. Nếu policy yêu cầu revoke share, thực hiện thay đổi ACL và owner với tính nhất quán phù hợp; không để cửa sổ truy cập ngoài ý muốn.

### 16.3. Owner cũ không được giữ “owner permission” vô hạn

Một lỗi phổ biến là API chuyển owner thành công nhưng bảng **document_owners_history** hoặc cache ACL vẫn cho An quyền owner. Historical owner nên chỉ phục vụ audit; nếu chủ thể vẫn cần quyền đọc, phải có grant riêng rõ ràng. Không dùng **createdBy** làm thay thế owner sau transfer nếu policy nói quyền theo owner hiện hành.

### 16.4. Permission theo role không tự thay

Chuyển owner không tự gán cho Bình role TenantAdmin hay ProjectEditor. Nếu nghiệp vụ cần cấp thêm role hoặc membership, phải thực hiện workflow role assignment được phân quyền riêng; không coi owner transfer là đường tắt để tự nâng quyền.

## 17. Owner transfer và tenant isolation

Một lệnh đơn giản:

~~~json
{
  "documentId": "D-101",
  "newOwnerId": "U-70",
  "tenantId": "T-BETA"
}
~~~

không được chấp nhận bởi luồng chuyển owner nội tenant nếu U-70 chỉ thuộc T-BETA. Các kiểm tra cần có:

- **resource.tenantId == verifiedTenantId**.
- Actor có quyền transfer trong tenant đó.
- Recipient là member hợp lệ của **resource.tenantId**.
- Quan hệ project/classification/clearance phù hợp.
- API không sửa **resource.tenantId** như tác dụng phụ.
- FK/unique constraint và query không nối recipient của tenant B vào tài nguyên tenant A.

### 17.1. Owner có thể thuộc nhiều tenant

U-29 có thể là thành viên cả T-ALPHA và T-BETA. Điều đó không sai; owner relation vẫn phải gắn với **tenant của D-101**. Khi U-29 là owner của D-101 ở T-ALPHA, role Viewer ở T-BETA không tạo quyền sửa D-101.

### 17.2. Chuyển cả tài nguyên sang tenant khác

Nếu nhu cầu thật là di chuyển D-101 từ T-ALPHA sang T-BETA, cần quy trình **cross-tenant migration** riêng: ủy quyền từ bên sở hữu dữ liệu, mapping owner, project, sharing, child resources, storage keys, encryption, retention, index, billing, audit và cách xử lý dữ liệu bên nhận. Không chỉ update owner và tenantId bằng một PATCH thông thường.

### 17.3. TenantOwner transfer khác document owner transfer

Chuyển owner của **chính tenant**, tài khoản thanh toán hoặc quyền quản trị tổ chức có thể làm thay đổi quyền quản trị nhiều resource. Cần permission/approval/identity verification mạnh hơn, ngăn mất admin cuối cùng, khôi phục khi principal mất quyền và audit. Không tái sử dụng mù quáng endpoint **document:transfer_owner** cho tenant-level ownership.

## 18. Quan hệ parent–child, project, folder và file

Một document có thể nằm trong project/folder, kèm comment, attachment, task và export. Owner transfer của document có ảnh hưởng owner của các đối tượng con không?

| Đối tượng liên quan | Câu hỏi thiết kế |
|---|---|
| Project | Document có vẫn thuộc project hiện tại không? |
| Folder | Owner của folder có quyền quản lý document không? |
| Attachment | Quyền tải file theo owner document hay owner attachment riêng? |
| Comment | Creator/owner comment có bị đổi không? |
| ACL/share | Chia sẻ do owner cũ cấp còn hiệu lực không? |
| Task | Người chịu trách nhiệm task có đổi theo owner document không? |
| Search index | Owner metadata và visibility có được đồng bộ không? |
| Export job | File đã xuất trước transfer có còn được tải không? |
| Notification | Gửi cho owner cũ/mới như thế nào mà không tiết lộ dữ liệu? |

### 18.1. Không tự cập nhật mọi createdBy của child

Chuyển owner document không đồng nghĩa người khác đã viết comment hoặc tạo attachment. Giữ lịch sử creator; nếu có owner riêng ở child, policy phải quy định truyền quan hệ sở hữu hay giữ nguyên.

### 18.2. Quyền kế thừa từ parent

Nếu document kế thừa quyền đọc từ project, chuyển owner không nhất thiết đổi project membership. Sau transfer, policy vẫn có thể cho nhiều thành viên project đọc. Cần phân biệt **ownership-derived** với **project-derived** và **explicit ACL**.

### 18.3. Chuyển hàng loạt

Một folder chứa hàng nghìn tài liệu có thể yêu cầu transfer toàn bộ. Khi đó còn là **batch function**: quyền gọi batch, quyền trên từng document, atomic/partial semantics, hạn mức, job và idempotency. Không dùng Permit cho folder như Permit tự động cho tất cả file nếu từng file có owner/tenant/classification khác nhau.

## 19. Owner transfer trong GraphQL, API nội bộ và worker

REST chỉ là một đường truy cập. Nếu sản phẩm có GraphQL:

~~~graphql
mutation {
  transferDocumentOwnership(
    input: {
      documentId: "D-101"
      newOwnerUserId: "U-29"
      expectedVersion: 7
    }
  ) {
    documentId
    newOwnerUserId
  }
}
~~~

Resolver phải thực thi **cùng domain policy** như REST, không chỉ xác minh user có quyền gọi GraphQL endpoint. Input có thể dùng global node ID, alias, nested mutation; tất cả phải xác minh tenant/object/action/target.

### 19.1. Internal API không tự là trusted business actor

Service khác gọi **POST /internal/documents/transfer-owner** bằng workload credential không có nghĩa nó được quyền chuyển mọi document. Cần xác định service được ủy quyền cho workflow nào, tenant/job scope nào, principal nào yêu cầu và quyền của họ có được kiểm tra không.

### 19.2. Async transfer job

Một job được tạo lúc An còn quyền có thể chạy sau khi An rời tenant. Worker cần:

- Xác minh nguồn job và tính toàn vẹn của payload.
- Resolve tenant từ record server, không chỉ từ string trong queue.
- Kiểm tra trạng thái request, consent/approval, expiry.
- Re-authorize actor/delegation theo hợp đồng trước commit.
- Kiểm tra current owner và version của document.
- Xử lý retry/idempotency; audit actor và workload thực thi.
- Không tự chạy nếu PDP/PIP unavailable.

Một job pending không phải một quyết định Permit có hiệu lực vĩnh viễn.

### 19.3. Notification và webhooks

Sau transfer thành công, hệ thống có thể gửi notification/webhook. Payload phải được cấp quyền theo người nhận và tenant; không gửi nội dung confidential cho owner cũ nếu quyền của họ đã hết, chỉ để thông báo chuyển. Event consumer phải xác minh tenant/event version và tránh làm cache quyền quay lại trạng thái cũ khi event đến sai thứ tự.

## 20. Cache, search index và thay đổi quyền hiệu lực

OwnerId thường được cache trong PIP, API gateway, DataLoader, ORM, Redis, search index hoặc CDN. Nếu cache còn oldOwner=U-17 sau khi commit owner=U-29, một request của An có thể vẫn được Permit dựa trên quan hệ owner cũ.

### 20.1. Invalidate owner-derived permission

Sau commit, cần invalidation hoặc version fence cho:

- Resource metadata theo **(tenantId, resourceId)**.
- Decision cache theo **subject, action, resource, context, policyVersion**.
- Quan hệ owner trong ACL/ReBAC graph.
- Search index và list filter theo owner.
- Response cache/SSR của các principal bị ảnh hưởng.
- Job đang chờ có snapshot owner cũ.

**Cache key đúng vẫn không đủ nếu cache sống lâu hơn hợp đồng thu hồi quyền.** Cần TTL, event invalidation, monotonic version và reconciliation.

### 20.2. Owner version trong policy

Có thể dùng **resource.version** hoặc **ownershipVersion** tách riêng để ràng buộc policy decision. Một Permit trên D-101 v7 không được dùng tùy ý khi owner đã chuyển ở v8. Khi hệ thống có nhiều loại cập nhật, ownershipVersion riêng có thể giúp tránh invalidation không cần thiết; đây là lựa chọn kiến trúc tùy rủi ro.

### 20.3. Last-known-good và fail closed

Một PIP đã cache owner cũ không phải nguồn Permit đáng tin vô hạn khi DB/source unreachable. Với action nhạy cảm, cần policy về maximum attribute age và revoke latency. Khi không xác minh owner/membership đúng yêu cầu, **không cấp Permit**; có thể trả lỗi tạm thời thay vì âm thầm cho phép.

### 20.4. Event đến sai thứ tự

Event **OwnerChanged v8** có thể đến trước **OwnerChanged v7** ở consumer khác. Chỉ cập nhật cache với version mới hơn; không để event cũ đưa owner trở lại U-17.

## 21. HTTP status, thông báo và tránh tiết lộ thông tin

| Tình huống | Phản hồi gợi ý | Bất biến |
|---|---|---|
| Chưa xác thực | 401 hoặc challenge phù hợp | Không truy cập tài nguyên |
| Actor thiếu permission transfer | 403/404 theo policy | Owner không đổi |
| Document ID khác tenant | 404 hoặc 403 nhất quán | Không xác nhận dữ liệu ngoài scope |
| Recipient không hợp lệ | 403/422 chung theo hợp đồng | Không tiết lộ membership tenant khác |
| Pending intent cần acceptance | 202/201 cho intent, không báo owner đã chuyển | Resource.ownerId chưa đổi |
| Intent expired/cancelled | 409/410 hoặc error phù hợp | Không thể commit intent lỗi thời |
| Version/owner thay đổi | 409 Conflict | Không overwrite transfer khác |
| PDP/PIP unavailable | 503 hoặc lỗi an toàn | Không fail open |
| Transfer commit thành công | 200/204 | Owner và audit/outbox nhất quán |

Không có một bảng mã HTTP bắt buộc mọi sản phẩm áp dụng; hợp đồng API cần nhất quán, tránh để error body tiết lộ owner/tenant của resource không được phép.

### 21.1. Phân biệt Deny, Indeterminate và NotApplicable

**Deny** là policy từ chối khi có thông tin phù hợp; **Indeterminate** là không thể đánh giá, chẳng hạn PIP mất kết nối; **NotApplicable** là không có rule áp dụng. Chỉ một **Permit hợp lệ** mới cho ghi. Đừng ghi audit “user thiếu quyền” khi thật ra PDP đang unavailable.

### 21.2. Phản hồi không làm giả trạng thái

Nếu API chỉ tạo intent pending, không trả **ownerTransferred=true**. Nếu transaction update thất bại sau một lần retry, không báo success dựa trên request cũ. Client cần biết **request accepted** và **transfer committed** là hai sự kiện khác nhau.

## 22. Audit, điều tra và vận hành Owner transfer

Ownership change có thể ảnh hưởng quyền tương lai, nên cần audit mạnh hơn cập nhật một trường hiển thị.

| Trường | Ví dụ | Ý nghĩa |
|---|---|---|
| requestId/transferId | req-own-201 / OT-701 | Correlation |
| actorId/actorType | U-17 / user | Ai đề xuất/thực thi |
| resourceType/resourceId | Document / D-101 | Tài nguyên |
| verifiedTenantId | T-ALPHA | Scope do server xác minh |
| oldOwnerId | U-17 | Chủ sở hữu trước commit |
| newOwnerId | U-29 | Chủ sở hữu sau commit |
| action | document:transfer_owner | Quyết định cần quyền riêng |
| decision / reasonCode | Permit / OWNER_TRANSFER_ALLOWED | Kết quả policy |
| policyVersion | v13 | Quy tắc đã sử dụng |
| resourceVersionBefore/After | 7 / 8 | Phát hiện TOCTOU |
| intent status / consent / approver | accepted / U-29 / U-34 | Chứng cứ workflow |
| executionOutcome | committed / blocked / conflict | Side effect thực tế |
| timestamp | UTC theo nguồn tin cậy | Thời điểm |

Ví dụ event transfer đã commit:

~~~json
{
  "requestId": "req-own-201",
  "transferId": "OT-701",
  "actorId": "U-17",
  "action": "document:transfer_owner",
  "resourceType": "Document",
  "resourceId": "D-101",
  "verifiedTenantId": "T-ALPHA",
  "oldOwnerId": "U-17",
  "newOwnerId": "U-29",
  "policyVersion": "v13",
  "resourceVersionBefore": 7,
  "resourceVersionAfter": 8,
  "executionOutcome": "committed"
}
~~~

Không log access token, raw document content hay dữ liệu cá nhân không cần. Audit nội bộ phải được bảo vệ, có retention, khả năng truy vết thay đổi policy và event outbox, tránh cho owner mới xóa lịch sử owner cũ.

### 22.1. Metric và alert

- Số owner transfer theo tenant/resource type và actor role.
- Số request bị Deny do actor, recipient, tenant hoặc SoD.
- Số transfer xung đột owner/version; tỷ lệ retry.
- Số pending intent quá hạn hoặc kẹt approval.
- Độ trễ từ commit đến invalidation ở PIP/cache/search.
- Số quyết định Permit dùng owner version cũ ngoài freshness contract.
- Số resource orphan, owner suspended hoặc owner ngoài tenant.
- Số emergency override và approval thiếu chữ ký/xác minh.
- Số lần audit/outbox lỗi hoặc event consumer lag.

Một số lượng transfer tăng đột biến có thể do tái cơ cấu tổ chức hoặc hoạt động đáng ngờ. Cần đối chiếu ngữ cảnh, không tự kết luận hành vi tấn công chỉ từ metric.

## 23. Những lỗi triển khai thường gặp

### Lỗi 1: Coi owner transfer là PATCH thông thường

~~~ts
// SAI: client có thể tự sửa ownerUserId bằng body.
await db.documents.update(req.params.id, req.body);
~~~

**Sửa:** Field ownerId là trường bảo mật; tách action/endpoint hoặc workflow với permission riêng. API sửa title không được tự thay owner.

### Lỗi 2: Tin oldOwnerId và tenantId từ request

Client gửi owner cũ giả để vượt rule hoặc chọn tenant khác. **Sửa:** Lấy old owner, tenant và resource status từ DB; server xác minh active tenant.

### Lỗi 3: Có role Editor là được chuyển owner bất kỳ

Editor chỉ có quyền edit một project nhưng code không ràng buộc project/tenant. **Sửa:** Scoped RBAC và object-level policy trên đúng resource.

### Lỗi 4: User tự đặt mình làm owner

Một endpoint cho phép PATCH ownerUserId=actorId dù actor không có quyền transfer. **Sửa:** Chặn mass assignment và kiểm tra actor transfer action; không coi recipient == actor là Permit.

### Lỗi 5: Recipient không thuộc tenant

API chỉ kiểm tra target user tồn tại, khiến tenant A có owner U-70 thuộc B. **Sửa:** Membership active + composite FK + project/clearance eligibility.

### Lỗi 6: Pending intent đã cấp quyền owner mới

Người nhận chưa accept nhưng hệ thống đã thêm owner ACL. **Sửa:** Chỉ tạo quyền owner-derived sau commit; pending không tạo Permit.

### Lỗi 7: Accept thay người nhận bằng body

U-17 gọi endpoint accept với recipientId=U-29 và server tin body. **Sửa:** So recipient principal đã AuthN với intent.toOwnerId.

### Lỗi 8: Approval không thực sự độc lập

Requester vừa lập intent vừa dùng role khác tự approve trong workflow cấm. **Sửa:** So actor identity và SoD, không chỉ tên role.

### Lỗi 9: Hai transfer cạnh tranh ghi đè nhau

Không có version/CAS, transfer B overwrite transfer A. **Sửa:** Row lock, expected owner/version và conflict.

### Lỗi 10: Audit ghi trước commit rồi UPDATE thất bại

Log/event nói chuyển thành công nhưng DB vẫn owner cũ. **Sửa:** Transactional audit/outbox và chỉ phát event sau commit.

### Lỗi 11: Old owner vẫn có quyền theo cache

Cache/PIP graph chưa invalidated, U-17 vẫn có owner-derived Permit. **Sửa:** Version, invalidation và giới hạn stale Permit.

### Lỗi 12: Transfer vô tình đổi creator hoặc tenant

Code gán mọi field cho newOwner hoặc đổi tenant_id khi chuyển. **Sửa:** Chỉ thay owner relation đã định, giữ createdBy và tenantId.

### Lỗi 13: Đổi owner cha và tự động đổi owner mọi child

Một folder/project transfer làm thay owner comment/file không thuộc cùng quy tắc. **Sửa:** Đặc tả inheritance/cascade và quyền mỗi loại resource.

### Lỗi 14: Worker tin job và policy cũ

Job queue chứa ID target đã expired/revoked nhưng worker dùng credential rộng để commit. **Sửa:** Verify job, reauthorize, check intent expiry/status và version ở điểm thực thi.

### Lỗi 15: Dùng cùng endpoint cho tài liệu và TenantOwner

Chuyển owner cả tenant có hậu quả lớn hơn tài liệu thường. **Sửa:** Tách chức năng/approval và kiểm tra admin continuity, MFA/step-up khi cần.

### Lỗi 16: Không có quy trình khi owner rời công ty

Resource orphan hoặc một người đã bị khóa tiếp tục được coi là owner có toàn quyền. **Sửa:** Offboarding/recovery workflow được cấp quyền, audit và ownership reassignment.

## 24. Ma trận kiểm thử Owner transfer

Fixtures: D-101 thuộc T-ALPHA owner U-17, version=7, draft; D-102 thuộc T-ALPHA owner U-29, approved; D-201 thuộc T-BETA owner U-70, draft. U-17 có transfer-own theo policy tại P-10; U-29 là recipient hợp lệ tại T-ALPHA/P-10; U-34 là TenantOwnershipManager T-ALPHA; U-70 chỉ thuộc T-BETA. Một số ca thuộc mode direct, số khác thuộc mode acceptance; kỳ vọng phụ thuộc policy giả định được chỉ ra.

| # | Tình huống | Kết quả mong đợi |
|---|---|---|
| 1 | Caller chưa AuthN gửi transfer D-101 | Chặn, owner không đổi |
| 2 | U-17 direct transfer D-101 cho U-29 đúng policy | Permit và commit nếu mode direct |
| 3 | U-17 chỉ có document:update, thiếu transfer action | Deny |
| 4 | U-29 tự đặt owner D-101 thành U-29 | Deny khi không có transfer permission |
| 5 | U-17 gọi transfer D-102 của Bình | Deny nếu không có quyền trên D-102 |
| 6 | U-17 chuyển D-201 của T-BETA | Deny/404, không cross-tenant |
| 7 | Body gửi tenantId=T-BETA cho D-101 | Không đổi tenant resource |
| 8 | Body gửi oldOwnerId giả | Reject hoặc bỏ input, luôn kiểm tra DB |
| 9 | Header X-Role=GlobalAdmin | Không nâng quyền |
| 10 | Recipient ID không tồn tại | Không update, response không lộ nội bộ |
| 11 | Recipient U-70 không thuộc T-ALPHA | Deny |
| 12 | Recipient thuộc tenant nhưng membership suspended | Deny |
| 13 | Recipient trong tenant nhưng không đủ project eligibility | Deny |
| 14 | Recipient không có clearance cho confidential document | Deny |
| 15 | Target là user hiện tại (no-op transfer) | Xử lý conflict/no-op nhất quán |
| 16 | Actor disabled hoặc rời tenant | Không được transfer thường |
| 17 | TenantAdmin T-ALPHA transfer resource T-BETA | Deny |
| 18 | Document status không cho transfer | Deny |
| 19 | Document có legal hold cấm transfer | Deny |
| 20 | Actor có explicit Deny do policy | Không được override bằng role |
| 21 | PIP membership unavailable | Không fail open |
| 22 | PDP trả Indeterminate | Không thực thi update |
| 23 | Policy version của PDP cũ dưới minimum | Không chấp nhận Permit |
| 24 | Direct mode bị dùng cho loại resource bắt buộc consent | Chặn/cần intent, không bỏ qua consent |
| 25 | Tạo pending intent cho U-29 | Owner D-101 vẫn là U-17 |
| 26 | U-29 accept intent đích danh | Chỉ tiến trình đúng state, chưa commit nếu cần approval |
| 27 | U-70 thử accept intent của U-29 | Deny |
| 28 | U-17 giả body acceptedBy=U-29 | Không tự accept hộ |
| 29 | Recipient reject intent | Không đổi owner |
| 30 | Requester cancel pending theo quyền | Không đổi owner, không accept được nữa |
| 31 | Intent quá hạn | Không commit |
| 32 | Intent đã committed bị replay | Không chuyển lại; idempotent |
| 33 | Approval yêu cầu actor độc lập nhưng requester tự approve | Deny SoD |
| 34 | Approver mất role trước khi approve | Deny |
| 35 | Resource owner đã đổi sau khi tạo intent | Không commit intent cũ |
| 36 | Document version đổi sau kiểm tra | CAS/transaction chặn overwrite |
| 37 | Hai transfer đồng thời cùng version 7 | Chỉ một thành công, cái còn lại conflict |
| 38 | Recipient rời tenant trước commit | Không trở thành owner trái policy |
| 39 | Actor role bị revoke sau request trước commit | Theo revocation contract, không Permit cũ quá hạn |
| 40 | DB update thất bại sau đánh giá Permit | Không báo success |
| 41 | Audit/outbox bắt buộc lỗi | Transaction rollback, không committed giả |
| 42 | API trả 403 nhưng ownerUserId đã đổi | Test FAIL: side effect trái phép |
| 43 | Owner transfer thành công nhưng createdBy bị đổi | Test FAIL |
| 44 | Owner transfer thành công nhưng tenantId bị đổi | Test FAIL |
| 45 | Old owner không có grant độc lập thử quyền owner-derived | Deny sau commit |
| 46 | Old owner vẫn có explicit share hợp lệ | Quyền share còn theo policy, không auto Deny tất cả |
| 47 | New owner có quan hệ owner nhưng thiếu guardrail read | Không bỏ qua classification/role |
| 48 | Cache owner v7 trả Permit sau transfer v8 quá freshness | Test phát hiện và chặn |
| 49 | Event v7 đến sau event v8 | Consumer không revert owner |
| 50 | GraphQL mutation transfer bypass REST check | Test phát hiện bypass |
| 51 | Job đã queued nhưng actor bị revoke | Worker xử lý theo reauthorization contract |
| 52 | API GET ownership-transfer-intent với ID của tenant khác | Deny object-level |
| 53 | Transfer folder chứa child khác owner/classification | Không cascade trái policy |
| 54 | Transfer hàng loạt có một item không được phép | Atomic/partial đúng hợp đồng |
| 55 | Tenant owner transfer dùng quyền document transfer | Deny, chức năng riêng |
| 56 | Emergency reassignment không có reason/approval bắt buộc | Deny, audit đầy đủ |
| 57 | API trả Deny nhưng response lộ owner tenant khác | Test FAIL: data exposure |
| 58 | Audit event chuyển owner hợp lệ | Ghi actor, old/new owner, tenant, version và outcome |

### 24.1. Kiểm thử không chỉ bằng status code

Với mọi ca Deny hoặc không có Permit hợp lệ, cần kiểm tra:

- **ownerUserId** và **document.version** không đổi.
- Không có ACL, role assignment, notification, job hay file phát sinh trái phép.
- Không có event **OwnershipTransferred** được publish khi DB rollback.
- Pending intent không được đánh dấu committed nếu owner chưa đổi.
- Response không tiết lộ người nhận/owner hoặc tenant ngoài quyền.
- Cache owner và PDP decisions không phục vụ sai sau commit/revoke.
- Audit có outcome thật và không log secret hoặc nội dung tài liệu.

### 24.2. Ví dụ integration tests

~~~ts
describe("Owner transfer authorization", () => {
  it("does not allow self-takeover by a non-owner", async () => {
    const before = await testDb.getDocument("T-ALPHA", "D-101");
    const response = await request(app)
      .post("/api/tenants/T-ALPHA/documents/D-101/transfer-owner")
      .set("Authorization", "Bearer TEST_TOKEN_U29")
      .send({ newOwnerId: "U-29", expectedVersion: 7 });

    expect([403, 404]).toContain(response.status);
    const after = await testDb.getDocument("T-ALPHA", "D-101");
    expect(after.ownerUserId).toBe(before.ownerUserId);
    expect(after.version).toBe(before.version);
  });

  it("does not transfer to a recipient from another tenant", async () => {
    const before = await testDb.getDocument("T-ALPHA", "D-101");
    const response = await request(app)
      .post("/api/tenants/T-ALPHA/documents/D-101/transfer-owner")
      .set("Authorization", "Bearer TEST_TOKEN_U17")
      .send({ newOwnerId: "U-70", expectedVersion: 7 });

    expect([403, 422]).toContain(response.status);
    const after = await testDb.getDocument("T-ALPHA", "D-101");
    expect(after.ownerUserId).toBe(before.ownerUserId);
  });

  it("rejects stale version after another transfer", async () => {
    await testFixture.transfer("T-ALPHA", "D-101", "U-29", 7);

    const response = await request(app)
      .post("/api/tenants/T-ALPHA/documents/D-101/transfer-owner")
      .set("Authorization", "Bearer TEST_TOKEN_U17")
      .send({ newOwnerId: "U-34", expectedVersion: 7 });

    expect(response.status).toBe(409);
    expect(
      (await testDb.getDocument("T-ALPHA", "D-101")).ownerUserId
    ).toBe("U-29");
  });
});
~~~

Mã test là minh họa; credential **TEST_TOKEN_...** và fixture chỉ dùng trên môi trường kiểm thử được phép. Test concurrency phải đảm bảo fixture có policy/relationship hợp lệ và hai request thật sự cạnh tranh; nếu code trả 403 trước khi tới bước version check thì cần điều chỉnh assertion theo hợp đồng, nhưng **không được overwrite owner mới**.

## 25. Bài tập tình huống: chuyển owner một project

Một nền tảng quản lý dự án cho ProjectOwner chuyển project cho user khác. Project P-10 thuộc tenant T-ALPHA, owner U-17. Bình/U-29 là thành viên T-ALPHA nhưng chưa phải thành viên P-10. Ngoài ra P-10 chứa 100 tài liệu, một số được tạo bởi U-17, một số do U-34 tạo và một số có classification confidential.

API hiện tại:

~~~ts
app.patch(
  "/api/projects/:projectId",
  requireAuthentication,
  async (req, res) => {
    await projects.update(req.params.projectId, req.body);
    res.sendStatus(204);
  }
);
~~~

Client gửi:

~~~json
{
  "ownerUserId": "U-29",
  "tenantId": "T-ALPHA"
}
~~~

**Câu hỏi:**

1. Nêu ít nhất tám rủi ro của API trên.
2. Đề xuất quyền riêng để yêu cầu/chấp thuận chuyển owner project.
3. Có nên cho Bình làm owner nếu chưa thuộc P-10 không? Cần policy nào?
4. Các tài liệu con có tự đổi owner từ U-17 sang U-29 không? Vì sao?
5. Chuyển owner có được làm đổi creator của tài liệu con không?
6. Nếu U-17 bị thu hồi membership khi intent còn pending, xử lý ra sao?
7. Nếu transfer request A và B cùng dựa trên project version 9, điều gì phải xảy ra?
8. Nếu có worker sửa ACL và index sau commit, cần bảo vệ eventual consistency ra sao?
9. Viết ít nhất sáu ca test âm tính, trong đó có cross-tenant và mass assignment.

### Gợi ý lời giải

**1. Rủi ro:** Chỉ có AuthN; PATCH nhận toàn body; có thể tự đặt owner; không kiểm tra tenant/resource scope; người nhận không đủ điều kiện; cho đổi tenantId; không xem project status; không có consent/approval; không kiểm tra SoD; thiếu version/transaction/audit; có thể cascade nhầm quyền con.

**2. Permission:** Dùng **project:transfer_owner:request**, **project:transfer_owner:accept**, **project:transfer_owner:approve** hoặc một action transfer với scope/approval đã định. Không xem project:update là tương đương.

**3. Recipient eligibility:** Nếu chính sách yêu cầu owner phải là project member, cần thêm membership của Bình qua quy trình có quyền riêng hoặc chặn transfer. Không tự gán membership/role cao qua owner transfer.

**4. Quyền con:** Không mặc định. Nếu document owner độc lập, không đổi; nếu quyền được kế thừa từ project owner, quan hệ owner mới có thể ảnh hưởng authorization động. Cần review toàn bộ object graph.

**5. Creator:** Không thay createdBy. Đó là lịch sử bất biến phục vụ audit/SoD.

**6. Pending:** Reauthorize tại accept/commit; nếu actor mất quyền ngoài policy cho phép, intent không được tự chuyển thành commit. Có thể dùng admin recovery có approval.

**7. Concurrency:** Chỉ một transaction update version 9 thành 10; request còn lại conflict và không overwrite.

**8. Eventual consistency:** Transactional outbox, event version monotonic, invalidation cache, max stale permission age và giám sát propagation. Với dữ liệu nhạy cảm, PEP phải chặn Permit dựa trên owner metadata cũ ngoài contract.

**9. Tests:** Người không phải owner tự sửa ownerUserId; owner chuyển user tenant khác; PATCH tenantId; recipient suspended; intent thiếu consent; approve cùng actor; stale version; policy timeout; cascade sai; audit/outbox fail; DB owner đổi sau 403.

## 26. Checklist triển khai Owner transfer an toàn

- [ ] Định nghĩa owner của từng resource type, phân biệt owner, creator và tenant.
- [ ] Không coi owner là SuperAdmin hay cho owner transfer qua PATCH thông thường.
- [ ] Có action/permission riêng cho request, accept, approve và execute theo workflow.
- [ ] Actor đã AuthN và có scoped role/permission trong verified tenant.
- [ ] Resource được lấy theo tenant từ nguồn server, không tin ID/owner/tenant do client khai.
- [ ] Recipient có membership active, đủ project/classification/role eligibility.
- [ ] Rõ ràng khi nào cần consent, approval, SoD, step-up và emergency override.
- [ ] Pending intent không tạo quyền owner mới; có expiry, cancel và audit.
- [ ] Mọi bước accept/approve/commit xác minh principal và scope tương ứng.
- [ ] Reauthorize và kiểm tra version/freshness gần thời điểm commit.
- [ ] Dùng CAS/conditional update/transaction để tránh hai transfer overwrite nhau.
- [ ] Owner, intent, audit và outbox có tính nhất quán trong transaction cần thiết.
- [ ] Không tự sửa createdBy, tenantId hoặc ACL/role ngoài chính sách đã định.
- [ ] Quyền owner-derived của owner cũ hết hiệu lực sau commit theo freshness contract.
- [ ] Explicit share/role còn hiệu lực được xử lý riêng, không nhầm owner với mọi quyền.
- [ ] Parent–child, attachment, file, folder và project inheritance được đặc tả.
- [ ] Cross-tenant migration là workflow khác, không phải owner transfer nội tenant.
- [ ] TenantOwner/account ownership có điều kiện riêng, không tái dùng document permission.
- [ ] GraphQL, API nội bộ, worker, batch và webhook áp dụng cùng domain policy.
- [ ] Cache/relationship graph/search index dùng version và invalidation đúng scope.
- [ ] Retry/idempotency không gây chuyển lặp hoặc lộ transfer intent của người khác.
- [ ] PDP/PIP unavailable hoặc dữ liệu thiếu không làm fail open.
- [ ] Audit ghi actor, old/new owner, resource, tenant, approval, version và outcome.
- [ ] Test self-takeover, target ngoài tenant, recipient suspended, policy Deny, stale owner.
- [ ] Test rollback, concurrency, partial side effect, event order và permission revoke.
- [ ] Test response, DB, ACL, queue, file, cache và audit; không chỉ HTTP status.

## Ghi nhớ

**Owner transfer thay đổi quan hệ sở hữu, nên cũng thay đổi cơ sở cho các quyết định authorization về sau.** Chuyển owner không đồng nghĩa đổi creator, tenant, role hay toàn bộ ACL. Hệ thống phải đánh giá **subject – action – resource – context**, permission chuyển owner, tư cách người nhận, trạng thái tài nguyên và yêu cầu consent/approval/SoD trong đúng tenant. Chỉ commit khi có **Permit hợp lệ và điều kiện đồng thời vẫn thỏa**, cập nhật owner cùng audit/outbox có kiểm soát và vô hiệu hóa quyền owner-derived lỗi thời. Phân biệt direct transfer, workflow pending và tenant migration; kiểm thử quyền, TOCTOU, cross-tenant, side effect và cache để không biến chức năng bàn giao tài nguyên thành đường leo thang đặc quyền.
