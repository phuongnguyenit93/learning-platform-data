# Resource owner: chủ sở hữu tài nguyên trong phân quyền

Lan tạo tài liệu `doc-A-42` tại tenant A. Ban đầu Lan là người sở hữu tài liệu và được chỉnh sửa bản nháp. Sau đó, tài liệu được chuyển cho Minh quản lý. Nếu backend tiếp tục cấp quyền sửa cho Lan chỉ vì `created_by=Lan`, hoặc cho Lan tự gửi `ownerId=Lan` để vượt kiểm tra, hệ thống đã nhầm **quan hệ sở hữu thực tế** với thông tin do người gọi tự khai. Ở chiều ngược lại, nếu cứ là owner thì được xóa hoặc xuất mọi dữ liệu, hệ thống có thể bỏ qua legal hold, phê duyệt và hạn chế bảo mật.

**Resource owner** là chủ thể hoặc thực thể được hệ thống xác định là **chủ sở hữu hiện hành của một tài nguyên**, theo quy tắc nghiệp vụ rõ ràng. Trong authorization, ownership có thể là **một điều kiện** để cho phép đọc, chỉnh sửa hoặc quản lý tài nguyên, nhưng nó **không tự động cấp toàn bộ hành động**. Quyết định cuối phải kết hợp **subject – action – resource – context**, permission theo role, ABAC, ACL/ReBAC, tenant, trạng thái tài nguyên và chính sách hạn chế.

Bài thuộc chương **Ownership** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Nội dung liên kết mô hình quyền trên object và tenant, thực thi tại server, quản trị chính sách, kiểm toán và các phép thử chống BOLA/IDOR, truy cập chéo tenant, mass assignment và tự nâng quyền qua thay đổi owner.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Định nghĩa resource owner và phân biệt **owner hiện tại**, **creator**, **data owner**, **assignee**, **custodian**, **approver** và principal có ACL.
- Xác định chủ sở hữu là **tenant principal**, user account, team hay tổ chức trong từng mô hình; tránh nhập nhằng ID hoặc quyền xuyên tenant.
- Thiết kế ownership như một quan hệ/thuộc tính có **nguồn dữ liệu có thẩm quyền**, không tin `ownerId` do client tự gửi.
- Kết hợp owner condition với permission theo action (RBAC), thuộc tính resource/context (ABAC), ACL và quan hệ ReBAC.
- Hiểu vì sao owner có thể có quyền `document:update` nhưng không mặc định có `document:publish`, `document:export` hay `document:delete`.
- Thiết kế quy trình gán owner lúc tạo, chuyển quyền sở hữu, chấp nhận chuyển, thu hồi và xử lý khi owner rời tổ chức.
- Bảo vệ ownership ở schema SQL, query object-scoped, PEP/PDP, concurrency, conditional update và transaction.
- Kiểm tra list/search/export, cache, background job, event, audit và bộ kiểm thử âm tính cho toàn vòng đời owner.

## 2. Resource owner là gì, và không phải là gì?

Ownership là một **quan hệ nghiệp vụ được hệ thống duy trì**, ví dụ:

```text
resource:
  type = document
  id = doc-A-42
  tenant = tenant-A

currentOwner:
  type = tenant_principal
  id = tp-A-17
```

Một chính sách có thể quy định owner được sửa **bản nháp do mình phụ trách**, nhưng vẫn phải có permission `document:update` và điều kiện state hợp lệ. Ownership là **bằng chứng về một quan hệ**, không phải kết quả `PERMIT`.

| Thuật ngữ | Ý nghĩa thường gặp | Có thể thay owner không? |
| --- | --- | --- |
| **Current owner** | Chủ thể hiện chịu trách nhiệm/quyền sở hữu object | Là đối tượng của transfer ownership |
| **Creator / created_by** | Người khởi tạo bản ghi | Thường không đổi dù owner đổi |
| **Data owner** | Người/đơn vị chịu trách nhiệm quản trị dữ liệu | Có thể khác owner thao tác; không mặc nhiên đọc mọi dữ liệu |
| **Custodian** | Bộ phận vận hành/lưu trữ dữ liệu | Có trách nhiệm kỹ thuật, không mặc nhiên có quyền nghiệp vụ |
| **Assignee** | Người được giao xử lý một công việc | Có thể đổi theo workflow, không hẳn là owner |
| **Approver** | Chủ thể có quyền phê duyệt bước nghiệp vụ | Có thể phải khác creator/owner theo SoD |
| **Collaborator** | Người có quyền qua ACL/share/group | Không đương nhiên có quyền chuyển owner |
| **Tenant admin** | Người quản trị tenant trong scope được cấp | Không mặc nhiên là owner của mọi object |

### Ví dụ owner khác creator

```text
document.created_by = tp-A-17 (Lan)
document.owner_id   = tp-A-24 (Minh)
document.updated_by = tp-A-31 (Hoa)
```

Nếu policy quy định “owner hiện tại được cập nhật bản nháp”, Minh có thể đáp ứng **điều kiện owner**, còn Lan không thể viện dẫn `created_by` để tiếp tục sửa, trừ khi Lan có **đường quyền hợp lệ khác** (ví dụ editor ACL hoặc vai trò project).

### Owner là ai về mặt pháp lý và nghiệp vụ?

Trong một số hệ thống, tài sản hoặc dữ liệu về pháp lý thuộc **tổ chức**, còn một user chỉ là “người phụ trách” trong ứng dụng. Do đó, cần ghi rõ liệu `owner` đang nói đến:

- **Người có quyền thao tác** ở cấp object.
- **Người chịu trách nhiệm công việc** (business owner).
- **Đơn vị sở hữu dữ liệu** theo quản trị dữ liệu.
- **Tổ chức/tenant sở hữu tài nguyên** theo hợp đồng.

Không gộp các khái niệm này vào một cột rồi suy ra quyền xóa dữ liệu. Ví dụ tenant A là chủ sở hữu dữ liệu theo tổ chức, nhưng `owner_principal_id=Minh` chỉ biểu thị người phụ trách tài liệu bên trong A.

## 3. Ownership trong mô hình subject – action – resource – context

```text
subject:
  actorId = account-17
  tenantPrincipalId = tp-A-17
  roles = [editor]
  status = ACTIVE

action:
  document:update

resource:
  id = doc-A-42
  tenantId = tenant-A
  ownerPrincipalId = tp-A-17
  state = DRAFT
  classification = INTERNAL

context:
  authenticatedTenant = tenant-A
  requestId = req-842
  policyVersion = doc-policy-v8
```

Một điều kiện đơn giản:

```text
OwnerMatch(subject, resource) =
  subject.tenantPrincipalId == resource.ownerPrincipalId
  AND subject.tenantId == resource.tenantId
```

Nhưng **OwnerMatch không phải Allow**. Chính sách sửa có thể là:

```text
CanUpdate(subject, document, context) =
  Authenticated(subject)
  AND ActiveMembership(subject, document.tenantId)
  AND HasPermission(subject, "document:update", document.tenantId)
  AND (IsOwner(subject, document) OR HasWriterGrant(subject, document))
  AND document.state == "DRAFT"
  AND document.legalHold == false
  AND ClassificationAllowed(subject, document)
  AND ContextRequirementsSatisfied(context)
  AND NoApplicableDeny
```

Đây là **mô hình tư duy**, không phải cú pháp chuẩn cho mọi PDP. Cách kết hợp deny, not applicable, obligations và policy exceptions phụ thuộc engine; PEP chỉ được thực thi khi có quyết định Permit hợp lệ và các nghĩa vụ bắt buộc đã được bảo đảm.

## 4. Owner relation có thể được biểu diễn thế nào?

Ba cách thông dụng:

| Cách biểu diễn | Minh họa | Phù hợp khi |
| --- | --- | --- |
| **Cột trực tiếp trên resource** | `documents.owner_principal_id` | Một owner hiện hành, query đơn giản, transaction cùng DB |
| **Relationship/ACL table** | `document_owners(tenant_id, document_id, principal_id)` | Có đồng sở hữu, lịch sử hoặc nhiều kiểu quan hệ |
| **ReBAC graph tuple** | `document:D42#owner@principal:tp-A-17` | Có usersets, parent/child, group/team và quyền suy qua đồ thị |

Không có cách nào luôn tốt nhất. Với tài liệu có **một owner duy nhất**, cột owner rõ ràng và composite foreign key có thể giảm nhập nhằng. Nếu business yêu cầu nhiều owner và quyền kế thừa, hãy định nghĩa semantics cho **primary owner**, co-owner và các quyền mà mỗi quan hệ đem lại.

### Owner là account hay tenant principal?

Trong SaaS đa tenant, một account có thể thuộc nhiều tenant với role khác nhau:

```text
account-17 (Lan)
  -> tenant-A / tp-A-17 / editor
  -> tenant-B / tp-B-17 / viewer
```

Nếu document tenant A lưu owner là `account-17` mà mọi service chỉ so account ID, có nguy cơ bỏ qua việc membership A đã bị thu hồi. Lưu `owner_principal_id=tp-A-17` theo tenant giúp gắn ownership vào **tư cách tổ chức cụ thể**. Dù vậy, vẫn phải kiểm principal active và quyền theo action; composite ID **không tự bảo đảm Permit**.

Nếu hệ thống chọn account ID làm owner để phục vụ nghiệp vụ, policy vẫn phải gắn account đó với membership hoặc external-sharing grant hợp lệ trong tenant của tài nguyên.

## 5. Ai có thể sở hữu một resource?

Một mô hình nên định nghĩa **kiểu owner** có thể được chấp nhận:

| Owner type | Ví dụ | Lưu ý thiết kế |
| --- | --- | --- |
| **Tenant principal** | Lan chịu trách nhiệm tài liệu D42 | Dễ gắn membership/role của tenant |
| **Team/group** | Nhóm Finance sở hữu báo cáo | Cần quy tắc quyền tập thể, thêm/xóa member |
| **Project/organization** | Project A1 giữ quyền sở hữu chung | Không tự cho mọi project member toàn quyền |
| **Service principal** | Bot quản lý artifact tự sinh | Xác thực workload, scope và audit executor |
| **System/governed owner** | Object chưa có owner cá nhân hợp lệ | Cần quy trình tiếp nhận và cấp lại người phụ trách |

Nếu schema chỉ có `owner_principal_id`, **không thể âm thầm nhét team ID** vào cùng cột nếu không có type discriminator và kiểm khóa ngoại. Một lựa chọn là mô hình owner relation với `owner_kind` được validate cùng bảng/graph tương ứng; lựa chọn khác là đặt một **service/tenant principal được quản trị** làm owner cho trường hợp không có cá nhân.

### Đồng sở hữu

Với nhiều owner:

```text
document:D42#owner@principal:tp-A-17
document:D42#owner@principal:tp-A-24
```

Phải quyết định rõ:

- Một owner có thể **tự thêm owner khác** không?
- Một owner có thể **loại owner cuối cùng** không?
- Có **primary owner** chịu trách nhiệm phê duyệt/chuyển quyền không?
- Owner có quyền độc lập hay một số thao tác cần **hai người phê duyệt**?
- Khi owner rời tenant, quyền được xử lý thế nào?

Không chỉ thay cột đơn thành bảng nhiều–nhiều rồi giả định permission sẽ giống hệt.

## 6. Owner không mặc định được làm mọi thứ

Một ma trận permission minh họa:

| Action | Owner có thể đủ điều kiện? | Điều kiện khác |
| --- | --- | --- |
| `document:read` | Thường có | Membership active, clearance, state, policy |
| `document:update` | Có thể | Permission update, bản nháp, không bị khóa |
| `document:comment` | Có thể | Comment permission, trạng thái/khả năng cộng tác |
| `document:share` | Chỉ nếu policy cho | Grantable relation, người nhận, tenant |
| `document:publish` | Không tự động | Publisher role, approval, state, obligations |
| `document:approve` | Có thể bị **cấm** nếu tự duyệt | Separation of duties |
| `document:delete` | Không tự động | Retention/legal hold, quyền xóa |
| `document:export` | Không tự động | Permission export, field/row/destination policy |
| `document:transfer_ownership` | Cần action riêng | Target active, impact/approval, audit |
| `document:manage_acl` | Cần xét riêng | Owner có thể bị hạn chế gán admin |

**Principle of least privilege:** cấp quyền theo hành động cần thiết, không dùng `if (isOwner) return allowEverything`.

### Legal hold và classification vẫn thắng owner

Nếu một document đang chịu `legal_hold=true`, ngay cả owner cũng có thể bị cấm xóa. Nếu `classification=RESTRICTED` vượt clearance của owner hiện tại, policy đọc có thể từ chối hoặc yêu cầu quy trình đặc biệt. Sở hữu object không làm dữ liệu hết nhạy cảm.

### SoD: creator, owner, approver

Trong workflow chứng từ:

```text
invoice.creator = Lan
invoice.owner = Minh
invoice.approver = Hoa
```

Một policy có thể cấm approver tự phê duyệt invoice do chính họ tạo hoặc chịu trách nhiệm. Nếu user chuyển ownership cho chính approver trước khi duyệt để né rule, chính sách cần tham chiếu **created_by hoặc lịch sử workflow phù hợp**, không chỉ owner hiện tại. **Owner không phải thay thế mọi thuộc tính trong SoD**.

## 7. Khác biệt giữa ownership, ACL và ReBAC

Ownership là một quan hệ có ý nghĩa đặc biệt nhưng vẫn có thể cùng tồn tại với nhiều đường quyền:

```mermaid
flowchart LR
    LAN["Lan / tp-A-17"] -->|"owner"| DOC["Document D42"]
    MINH["Minh / tp-A-24"] -->|"direct editor"| DOC
    HOA["Hoa / tp-A-31"] -->|"member"| TEAM["Team reviewers"]
    TEAM -->|"viewer userset"| DOC
    DOC -->|"parent"| FOLDER["Folder F7"]
    FOLDER -->|"in project"| PROJ["Project A1 / tenant A"]
```

ReBAC có thể biểu diễn `document:D42#owner@principal:tp-A-17` và suy `can_edit` từ owner hoặc editor. ACL cấp các quyền cụ thể cho Minh. ABAC giới hạn state, classification và legal hold. RBAC xác định actor có được sử dụng action `document:update` trong tenant/project hay không.

Một chính sách:

```text
candidate_editors = owner UNION direct_editor UNION eligible_project_editor
can_edit =
  candidate_editors
  INTERSECT active_tenant_principals
  INTERSECT principals_with_update_action
  subject_to resource_state_and_classification_policy
```

Đây là **pseudocode**, không phải cú pháp chính thức của graph engine. Nếu có explicit deny, phải định nghĩa rõ precedence. **Xóa owner relation** chưa chắc khiến một user mất quyền sửa nếu user còn grant editor qua ACL/team; kiểm quyền hiệu lực phải xét tất cả đường dẫn.

## 8. Nguồn có thẩm quyền cho owner

Một PDP có policy đúng vẫn có thể Permit sai nếu PEP gửi `ownerId` giả mạo.

Ví dụ nguy hiểm:

```http
PATCH /api/tenants/tenant-A/documents/doc-A-42
Authorization: Bearer <valid-token>
Content-Type: application/json

{
  "title": "Nội dung sửa",
  "ownerPrincipalId": "tp-A-attacker",
  "tenantId": "tenant-A",
  "state": "DRAFT"
}
```

Nếu backend kiểm `req.body.ownerPrincipalId === currentPrincipal.id` rồi cho phép sửa, attacker đã **tự khai mình là owner**. Server phải tải ownership từ resource repository/PIP tin cậy, không dùng body/header/query để chứng minh quan hệ.

| Dữ liệu | Nguồn đáng tin | Không được tự tin vào |
| --- | --- | --- |
| Actor identity | Session/token đã xác minh | `userId`/`actorId` trong body |
| Tenant principal | Membership/identity service | Role hoặc tenant tự khai |
| Current owner | Database/relationship store có quyền ghi kiểm soát | `ownerId` của request đang đọc/sửa |
| Creator | Bản ghi được set lúc tạo trên server | `createdBy` do client đưa |
| Resource tenant | Canonical resource store | Tenant path mà chưa kiểm object |
| State và classification | State machine/metadata store | `state=DRAFT`, `classification=PUBLIC` từ body |
| ACL/editor grant | Permission/relationship store | `canEdit=true` do frontend gửi |
| Grant target | Validated tenant principal/team registry | ID target không xác minh |

### Owner attribute chưa được tải thì sao?

Nếu policy **cần** owner để quyết định mà source of truth không trả được, không được suy `owner=currentUser` hay `owner=public`. Tùy PDP, đánh giá có thể là `Indeterminate`/`NotApplicable`; tại PEP, **không có Permit hợp lệ thì không thực thi**.

### Consistency giữa resource DB và graph store

Nếu owner được lưu ở DB nhưng service ReBAC có tuple copy:

```text
DB: owner = Minh
Graph: document#owner@Lan (chưa sync)
```

Hai nguồn cho kết quả khác nhau. Hệ thống phải xác định **source of truth**, thứ tự phát hành thay đổi, consistency/revision và cơ chế reconciliation. Không tùy ý chọn nguồn cho Permit thuận lợi nhất.

## 9. SQL schema: owner trong tenant và lịch sử thay đổi

Mô hình PostgreSQL rút gọn với **một owner hiện hành là tenant principal**:

```sql
CREATE TABLE tenants (
    id UUID PRIMARY KEY,
    status TEXT NOT NULL CHECK (status IN ('ACTIVE', 'SUSPENDED'))
);

CREATE TABLE accounts (
    id UUID PRIMARY KEY,
    status TEXT NOT NULL CHECK (status IN ('ACTIVE', 'DISABLED'))
);

CREATE TABLE tenant_principals (
    tenant_id UUID NOT NULL REFERENCES tenants(id),
    id UUID NOT NULL,
    account_id UUID NOT NULL REFERENCES accounts(id),
    status TEXT NOT NULL CHECK (
        status IN ('ACTIVE', 'SUSPENDED', 'REVOKED')
    ),
    entitlement_version BIGINT NOT NULL DEFAULT 1,
    PRIMARY KEY (tenant_id, id),
    UNIQUE (tenant_id, account_id)
);

CREATE TABLE projects (
    tenant_id UUID NOT NULL REFERENCES tenants(id),
    id UUID NOT NULL,
    PRIMARY KEY (tenant_id, id)
);

CREATE TABLE documents (
    tenant_id UUID NOT NULL,
    id UUID NOT NULL,
    project_id UUID NOT NULL,
    owner_principal_id UUID NOT NULL,
    created_by_principal_id UUID NOT NULL,
    state TEXT NOT NULL CHECK (
        state IN ('DRAFT', 'IN_REVIEW', 'APPROVED', 'PUBLISHED', 'ARCHIVED')
    ),
    classification_rank SMALLINT NOT NULL CHECK (
        classification_rank BETWEEN 0 AND 3
    ),
    legal_hold BOOLEAN NOT NULL DEFAULT FALSE,
    title TEXT NOT NULL,
    version BIGINT NOT NULL DEFAULT 1,
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, project_id)
      REFERENCES projects (tenant_id, id),
    FOREIGN KEY (tenant_id, owner_principal_id)
      REFERENCES tenant_principals (tenant_id, id),
    FOREIGN KEY (tenant_id, created_by_principal_id)
      REFERENCES tenant_principals (tenant_id, id)
);

CREATE TABLE ownership_events (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    document_id UUID NOT NULL,
    old_owner_principal_id UUID,
    new_owner_principal_id UUID NOT NULL,
    actor_principal_id UUID NOT NULL,
    reason_code TEXT NOT NULL,
    changed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    document_version BIGINT NOT NULL,
    FOREIGN KEY (tenant_id, document_id)
      REFERENCES documents (tenant_id, id),
    FOREIGN KEY (tenant_id, actor_principal_id)
      REFERENCES tenant_principals (tenant_id, id)
);
```

Đây là **schema giáo dục**, không phải thiết kế production hoàn chỉnh. Với soft delete, lịch sử, account bị xóa hoặc owner dạng team/tổ chức cần chiến lược FK và retention phù hợp. `ownership_events` có thể cần partition, idempotency key, immutable audit, nguồn approval và outbox. Quan trọng hơn hết:

- Composite FK `(tenant_id, owner_principal_id)` ngăn owner trỏ sang principal của tenant khác.
- `created_by_principal_id` lưu riêng, không bị thay đổi khi chuyển owner.
- `NOT NULL` owner buộc thiết kế trạng thái không owner hoặc system-owned có kiểm soát.
- FK bảo đảm owner principal **tồn tại**, không tự bảo đảm principal đó **active** hay đủ quyền.
- Không cấp trực tiếp quyền `UPDATE documents.owner_principal_id` cho client ứng dụng ngoài kiểm soát.

### Chống owner biến mất khi nhân viên rời tổ chức

Nếu muốn giữ historical owner ID sau khi principal bị revoke, **không nhất thiết phải xóa principal record**. Có thể giữ bản ghi ở trạng thái `REVOKED` theo chính sách bảo mật/dữ liệu, trong khi resource được chuyển cho owner mới hoặc service principal. Không được đồng nhất “xóa tài khoản đăng nhập” với “xóa mọi dấu vết ownership”.

## 10. Kiểm tra owner trực tiếp bằng SQL

Truy vấn đọc metadata đúng object theo tenant:

```sql
SELECT d.id, d.owner_principal_id, d.state,
       d.classification_rank, d.legal_hold, d.version
FROM documents AS d
JOIN tenant_principals AS tp
  ON tp.tenant_id = d.tenant_id
 AND tp.id = :resolved_principal_id
 AND tp.status = 'ACTIVE'
WHERE d.tenant_id = :effective_tenant_id
  AND d.id = :document_id;
```

Truy vấn trên **chỉ tải dữ liệu cần đánh giá**, chưa thực hiện authorization. PEP/PDP phải kiểm `document:read/update` và object policy trước khi phát metadata ra client hoặc ghi dữ liệu.

Một điều kiện owner đơn thuần:

```sql
SELECT EXISTS (
  SELECT 1
  FROM documents d
  JOIN tenant_principals tp
    ON tp.tenant_id = d.tenant_id
   AND tp.id = :resolved_principal_id
   AND tp.status = 'ACTIVE'
  WHERE d.tenant_id = :effective_tenant_id
    AND d.id = :document_id
    AND d.owner_principal_id = tp.id
) AS is_current_owner;
```

`is_current_owner=true` vẫn chưa nghĩa `CanUpdate=true`. Chủ thể có thể thiếu permission action, bị deny policy hoặc object có state/nhãn không phù hợp.

### Query tránh cross-tenant IDOR

Không an toàn:

```sql
-- SAI: bỏ tenant scope, có thể đọc nhầm object cùng ID.
SELECT owner_principal_id FROM documents WHERE id = :id;
```

Hướng đúng là luôn định danh object bằng cặp `tenant_id + document_id` hoặc một locator canonical rồi kiểm tenant trước khi sử dụng kết quả.

## 11. Tạo tài nguyên: ai được chọn owner ban đầu?

Một action `document:create` thường không có resource con đã tồn tại để kiểm owner, nên policy phải dựa vào **parent container** (tenant/project) và các thuộc tính đề xuất đã validate.

Quy trình:

1. Xác thực actor; resolve tenant principal active và scope project.
2. Kiểm `document:create` trong **đúng project/tenant**, không chỉ role toàn cục.
3. Xác định owner ban đầu theo **quy tắc server**:
   - Creator là owner ban đầu; hoặc
   - Project/team là owner theo chính sách; hoặc
   - Actor được phép chỉ định owner khác qua action/delegation cụ thể.
4. Xác minh owner target thuộc tenant/kiểu hợp lệ, active nếu policy yêu cầu.
5. Kiểm classification/default visibility/state/field values.
6. Ghi document, audit và outbox trong transaction phù hợp.
7. Không cho caller gắn owner thuộc tenant khác hay tự gắn role nhạy cảm qua create.

Ví dụ payload:

```json
{
  "projectId": "project-A1",
  "title": "Bản nháp hợp đồng",
  "initialOwnerId": "tp-A-24"
}
```

`initialOwnerId` chỉ là **yêu cầu** nếu endpoint hỗ trợ chức năng tạo thay người khác. Backend phải kiểm actor có quyền `document:create_for_other` hoặc policy tương đương; nếu không, bỏ/reject trường này và gán owner theo server. **Không mặc định cho phép “create” đồng nghĩa “được sở hữu hoặc cấp quyền cho bất kỳ user nào”.**

### Tạo bằng worker

Tài liệu do worker tạo có thể thuộc tenant/project hoặc một principal dịch vụ được quản trị, thay vì gán owner tùy ý theo ID của worker. Cần lưu initiator, executor và ownership semantics rõ; tránh worker có quyền rộng tự tạo tài liệu private trong tenant không được yêu cầu.

## 12. Chuyển owner là một hành động bảo mật

**Transfer ownership** có thể thay đổi người được quyền chỉnh sửa, chia sẻ, quản lý hoặc chịu trách nhiệm tài nguyên. Vì thế, nó cần action riêng, ví dụ `document:transfer_ownership`, chứ không chỉ `document:update`.

```mermaid
flowchart TD
    A["Actor yêu cầu chuyển owner"] --> B["Authentication + tenant principal"]
    B --> C["Load document + owner hiện tại + version"]
    C --> D{"Có transfer_ownership permission trên object?"}
    D -- "Không" --> X["DENY; không đổi owner"]
    D -- "Có" --> E["Validate target owner trong tenant"]
    E --> F["Check SoD/approval/acceptance/risk"]
    F --> G{"Điều kiện hiện tại thỏa?"}
    G -- "Không" --> X
    G -- "Có" --> H["Conditional update/transaction"]
    H --> I["Audit + bump version + invalidate cache/graph"]
    I --> J["Response trạng thái thực tế"]
```

### Ai được chuyển?

Một số policy hợp lệ:

- Owner hiện tại được chuyển cho principal active **trong cùng project**.
- Project manager được chuyển owner khi người phụ trách nghỉ việc.
- Tenant admin có quyền chuyển nhưng không được đọc nội dung.
- Chuyển một tài liệu `RESTRICTED` cần approval hoặc người nhận có clearance đủ.
- Một loại object đặc biệt không được chuyển owner sau khi ký/phê duyệt.

Không tồn tại quy tắc phổ quát “owner luôn được chuyển” hoặc “admin luôn được chuyển”. Phải có **policy theo action, resource type và context**.

### Tự chuyển cho mình có thể là lỗ hổng

Nếu controller nhận:

```http
PATCH /documents/doc-A-private
Content-Type: application/json

{"ownerPrincipalId":"tp-A-attacker"}
```

và cập nhật owner bằng quyền `document:update`, attacker có thể **chiếm quyền sở hữu** trước khi sửa hoặc đọc dữ liệu. Quy tắc: field `ownerPrincipalId` phải được loại khỏi update thường; thay đổi chỉ qua use case `transferOwnership` đã kiểm quyền.

## 13. Giao thức chuyển ownership: trực tiếp hay chờ chấp nhận?

Không phải lúc nào transfer nên có hiệu lực ngay. Có thể dùng:

| Mô hình | Trình tự | Khi nào phù hợp |
| --- | --- | --- |
| **Direct transfer** | Actor được quyền chuyển → đổi owner atomically | Quy trình nội bộ đơn giản |
| **Offer–accept** | Owner gửi đề nghị → target chấp nhận → chuyển owner | Trách nhiệm cần được người nhận đồng ý |
| **Admin reassignment** | Người quản trị chuyển khi owner không còn active | Offboarding và xử lý orphan |
| **Dual approval** | Transfer được đề xuất → reviewer phê duyệt → commit | Tài nguyên nhạy cảm hoặc SoD |

Với offer–accept:

```text
CurrentOwner = Lan
TransferRequest = {from: Lan, to: Minh, status: PENDING}

Minh accept:
  xác thực Minh là target trong tenant
  kiểm request chưa hết hạn / chưa bị hủy
  kiểm owner Lan vẫn là owner hiện hành
  kiểm document version/policy phù hợp
  chuyển owner atomically
  đánh dấu transfer request ACCEPTED
```

**Pending transfer chưa phải owner.** Minh không nên nhận mọi quyền owner chỉ vì có lời mời chưa chấp nhận, trừ khi chính sách quy định một grant tạm thời rõ ràng.

### Transfer request cũng cần chống replay

Một transfer offer có thể gồm `document_id`, `tenant_id`, `from_owner`, `to_owner`, `expires_at`, `version` và idempotency token. Khi accept, server kiểm lại mọi điều kiện; không nhận URL hoặc token cũ để chuyển một object đã đổi owner nhiều lần.

## 14. Conditional update chống TOCTOU

Tình huống:

```text
t1: Lan là owner D42, version 8.
t2: PDP trả Permit cho Lan chuyển owner sang Minh.
t3: Admin chuyển D42 sang Hoa, version 9.
t4: Lan gửi UPDATE chỉ theo document ID.
```

Nếu UPDATE ở `t4` không ràng buộc version/owner, Lan có thể ghi đè một chuyển giao mới dù Permit ở `t2` đã hết cơ sở.

SQL minh họa:

```sql
UPDATE documents
SET owner_principal_id = :new_owner_principal_id,
    version = version + 1
WHERE tenant_id = :effective_tenant_id
  AND id = :document_id
  AND owner_principal_id = :expected_old_owner_principal_id
  AND version = :expected_version
  AND state IN ('DRAFT', 'IN_REVIEW')
RETURNING id, owner_principal_id, version;
```

Chỉ commit khi câu lệnh thực sự cập nhật một dòng **và các kiểm tra target/actor/approval đã được bảo vệ trong cùng miền nhất quán**. Nếu không có dòng trả về, trả conflict/đánh giá lại; **không retry bỏ WHERE owner/version**.

**Giới hạn:** điều kiện trên chưa tự chứng minh actor có quyền chuyển, người nhận active, hoặc quyền không bị thu hồi ở bảng khác. Cần transaction, lock/version fencing, policy recheck hoặc quy trình nhất quán phù hợp. Khi PDP bên ngoài DB có latency cao, tránh giữ transaction/row lock lâu để chờ mạng; có thể kiểm sơ bộ trước rồi **revalidate các bất biến tại điểm commit**.

### Audit phải liên quan cùng commit

Nếu chuyển owner được commit nhưng event audit bắt buộc ghi thất bại, việc điều tra và đồng bộ cache/graph có thể sai lệch. Với các nghĩa vụ bắt buộc, nên ghi ownership event và transactional outbox **trong cùng transaction với thay đổi owner**, rồi dispatch an toàn.

## 15. TypeScript: PEP cho transfer ownership

Ví dụ code có kiểu nhưng dùng các interface minh họa:

```ts
type OwnerTransferDecision =
  | { effect: "PERMIT"; obligations?: unknown[] }
  | { effect: "DENY" | "NOT_APPLICABLE" | "INDETERMINATE" };

async function transferDocumentOwner(req: Request, res: Response) {
  const actor = requireAuthenticatedActor(req);
  const tenantId = parseTenantId(req.params.tenantId);
  const documentId = parseDocumentId(req.params.documentId);
  const input = validateTransferOwnerBody(req.body);

  const principal = await tenantPrincipals.findActive({
    actorId: actor.id, tenantId
  });
  if (!principal) throw new ForbiddenError();

  const document = await documents.findOne({ tenantId, documentId });
  if (!document) throw new NotFoundError();

  const target = await tenantPrincipals.findActiveById({
    tenantId, principalId: input.newOwnerPrincipalId
  });
  if (!target) throw new BadRequestError("Invalid target owner");

  let decision: OwnerTransferDecision;
  try {
    const raw: unknown = await pdp.evaluate({
      subject: {
        accountId: actor.id,
        tenantPrincipalId: principal.id,
        tenantId
      },
      action: "document:transfer_ownership",
      resource: {
        type: "document",
        id: document.id,
        tenantId: document.tenantId,
        ownerPrincipalId: document.ownerPrincipalId,
        projectId: document.projectId,
        classification: document.classification,
        state: document.state,
        version: document.version,
        targetOwnerPrincipalId: target.id
      },
      context: { requestId: req.id }
    });
    decision = parseValidatedTransferDecision(raw);
  } catch (error) {
    await audit.recordAuthorizationDependencyFailure({
      actorId: actor.id, tenantId, documentId
    });
    throw new ServiceUnavailableError();
  }

  if (decision.effect === "INDETERMINATE") {
    throw new ServiceUnavailableError();
  }
  if (decision.effect !== "PERMIT") throw new ForbiddenError();

  const obligations = validateRequiredObligations(decision.obligations);
  // Phải xử lý approval, MFA, audit/outbox theo hợp đồng.
  await obligationEnforcer.assertPrerequisites(obligations);

  const transferred = await ownershipService.transferIfAuthorized({
    tenantId,
    documentId,
    actorPrincipalId: principal.id,
    oldOwnerPrincipalId: document.ownerPrincipalId,
    newOwnerPrincipalId: target.id,
    expectedVersion: document.version,
    obligations,
    requestId: req.id
  });
  if (!transferred) throw new ConflictError();

  return res.status(200).json({
    documentId: transferred.id,
    ownerPrincipalId: transferred.ownerPrincipalId,
    version: transferred.version
  });
}
```

**Mã chỉ giải thích cấu trúc xử lý**, không phải hàm có sẵn. `ownershipService.transferIfAuthorized` **phải** revalidate các điều kiện cần bảo đảm ở commit (target active, actor grant/membership còn hiệu lực, version, approval, object scope), ghi event/outbox có tính nguyên tử và chặn race. `parseValidatedTransferDecision` phải chuyển format thực tế của PDP thành quyết định nội bộ tin cậy; ví dụ AuthZEN Authorization API 1.0 dùng Boolean `decision` ở response cơ bản chứ không tự có enum `effect` như trên.

### Vì sao transfer là resource-aware action?

Một admin A được chuyển D42 trong project A1 có thể **không được** chuyển D99 ngoài project, hoặc chuyển ownership cho một principal B. Policy phải nhận **actor, document hiện hành và target**; chỉ kiểm “actor có role admin” là chưa đủ.

## 16. Giao dịch chuyển owner và những ràng buộc cần giữ

Với trường hợp resource, owner/membership và audit nằm trong **cùng một PostgreSQL database**, có thể xây quy trình transaction ngắn, bảo đảm các ràng buộc chính tại thời điểm ghi.

```sql
BEGIN;

-- Khóa resource để ngăn hai transfer cùng ghi đè.
SELECT owner_principal_id, version, state
FROM documents
WHERE tenant_id = :tenant_id
  AND id = :document_id
FOR UPDATE;

-- Xác minh người nhận đang có tư cách hợp lệ trong đúng tenant.
SELECT id, status
FROM tenant_principals
WHERE tenant_id = :tenant_id
  AND id = :new_owner_id
FOR SHARE;

-- Trong transaction/service, kiểm actor grant, approval,
-- current owner, target status, SoD, state, classification.
-- Nếu điều kiện bắt buộc không được chứng minh: ROLLBACK.

UPDATE documents
SET owner_principal_id = :new_owner_id,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND id = :document_id
  AND owner_principal_id = :expected_owner_id
  AND version = :expected_version
RETURNING id, owner_principal_id, version;

-- Chỉ khi UPDATE thực sự thành công:
-- INSERT ownership_events + INSERT outbox trong cùng transaction.
COMMIT;
```

Đây là **phác thảo nhiều bước**, không phải script SQL tự chạy đầy đủ. Ứng dụng phải kiểm số dòng và dữ liệu trả về của `SELECT`/`UPDATE`, thực thi policy phù hợp và rollback nếu không thỏa. SQL không thể tự kiểm mọi policy được đặt trong service ReBAC/PDP ngoài DB.

### Khoảng trống nhất quán với policy bên ngoài

Nếu PDP quyết định ở `t1`, rồi actor mất quyền ở `t2` trước `COMMIT`, chỉ khóa document/target principal chưa chắc chặn được sự thay đổi role trong bảng khác. Hệ thống cần chọn một chiến lược có cơ sở:

- **Cùng miền dữ liệu:** recheck role/ACL/membership dưới transaction/lock phù hợp; dùng entitlement version.
- **Graph/PDP ngoài DB:** mang consistency token, version fence hoặc recheck ở mốc commit; quy định rõ giới hạn consistency/revocation.
- **Async approval:** không giữ transaction qua thời gian chờ người duyệt; ghi `PENDING` và đánh giá lại tại bước commit.
- **Distributed update:** dùng outbox, idempotency, reconcile hoặc trạng thái chuyển tiếp an toàn; không khẳng định “owner đã chuyển” khi một nguồn cần thiết chưa đồng bộ.

### Tránh deadlock khi khóa nhiều resource

Bulk transfer nhiều tài liệu có thể khóa theo **thứ tự canonical `(tenant_id, document_id)`** để giảm deadlock. Retry chỉ với điều kiện và idempotency được bảo vệ; không retry bằng cách bỏ validation hoặc dùng tài khoản DB quyền cao.

## 17. Ownership và vòng đời nhân sự: joiner, mover, leaver

Quan hệ owner thay đổi khi người phụ trách tham gia, chuyển nhóm hoặc rời tenant.

| Sự kiện | Tác động đến ownership | Điều kiện an toàn |
| --- | --- | --- |
| User mới vào tenant | Có thể được gán owner qua workflow | Membership active, scope và approval phù hợp |
| User chuyển project | Có thể cần reassign object | Không làm lộ dữ liệu project mới hoặc cũ |
| User bị tạm khóa | Owner relation có thể còn để audit | Không dùng owner relation để vượt trạng thái suspended |
| User rời tenant | Cần xử lý các tài nguyên do họ phụ trách | Không xóa lịch sử, không để object mất người chịu trách nhiệm |
| User quay lại | Có thể được phân công lại | Không tự phục hồi mọi grant đã bị thu hồi |
| Tenant bị đóng | Ownership vẫn phục vụ retention/audit | Chặn thao tác thông thường, xử lý theo chính sách |

### Chủ sở hữu không còn hoạt động

`document.owner_id=tp-A-17` trong khi `tp-A-17.status=REVOKED` **không nên tạo ra quyền truy cập**. Có thể cho tài liệu vào hàng đợi reassign:

```text
Document D42:
  ownerPrincipal = tp-A-17 (REVOKED)
  ownershipReviewState = NEEDS_REASSIGNMENT
  access = áp policy hiện hành, không mở quyền tự động
```

Một `tenant_admin` được cấp quyền `document:reassign_orphaned` có thể chọn owner mới theo scope, với audit và approval nếu cần. Không lấy “owner không hoạt động” làm cớ để bất kỳ editor nào tự nhận owner.

### Không chuyển owner đồng loạt mà không xét quyền

Nếu một user rời tenant và có 3.000 object, không nên chạy:

```sql
-- SAI nếu target và phạm vi chưa được kiểm và audit:
UPDATE documents
SET owner_principal_id = :whoever_requested
WHERE owner_principal_id = :departed_user;
```

Cần giới hạn tenant, loại tài nguyên, project, classification, legal hold và policy quản lý; batch theo phạm vi có approval, version, khả năng resume/retry và audit. Những object đặc biệt có thể cần quy trình riêng.

## 18. Ownership theo nhóm, dự án và quan hệ cha–con

Một thư mục thuộc project A1, còn tài liệu con do Minh phụ trách. **Owner của project hoặc folder không mặc nhiên là owner của mọi document con**.

```text
tenant-A
  project-A1 (businessOwner = Team Finance)
    folder-F7 (manager = Lan)
      document-D42 (resourceOwner = Minh)
```

Nếu business muốn quyền kế thừa:

```text
document.can_view =
  direct_owner UNION explicit_viewer UNION parent.can_view

document.can_edit =
  direct_owner UNION explicit_editor

document.can_transfer_ownership =
  principals_with_explicit_transfer_permission
```

Đây là **pseudocode policy**, không phải định nghĩa chuẩn. Quyền `can_view` qua parent là một lựa chọn nghiệp vụ; không tự suy `can_transfer_ownership` từ quyền owner của parent. Với tài liệu đặc biệt, có thể cấm kế thừa để giữ bí mật.

### Di chuyển resource có thể đổi quyền

Khi chuyển D42 từ project A1 sang A2, người quản lý A2 có thể có quyền kế thừa mới. Action `document:move` hoặc `document:change_project` cần kiểm:

- Actor được chuyển từ scope nguồn **và** đưa vào scope đích không?
- Owner hiện hành vẫn là principal hợp lệ trong tenant/project đích?
- Classification, residency, ACL kế thừa hoặc policy của parent mới có xung đột?
- Có cần hủy link chia sẻ, đồng bộ graph hoặc phê duyệt?
- Có làm lộ tài liệu cho thành viên project đích không?

Không cho `document:update_content` tùy ý sửa `project_id`/`parent_id` rồi làm thay đổi quyền một cách gián tiếp.

## 19. Ownership, quyền đọc và phạm vi dữ liệu trả về

Ngay cả khi owner được phép mở tài liệu, **field-level authorization** vẫn có thể hạn chế dữ liệu:

| Field | Owner được thấy? | Ví dụ lý do |
| --- | --- | --- |
| `title`, `state` | Có thể | Metadata phục vụ quản lý tài liệu |
| `body` | Có thể | Tùy classification và permission đọc |
| `owner_principal_id` | Có thể | Để hiển thị trách nhiệm |
| `created_by` | Có thể giới hạn | Thông tin về user khác |
| `personal_id`, `salary` | Không mặc định | Nhãn PII/nhân sự riêng |
| `internal_audit_notes` | Không mặc định | Chỉ auditor/compliance |
| `access_control_list` | Không mặc định | Cần permission inspect/manage ACL |

Nếu code trả `SELECT *` cho owner, có thể lộ trường bí mật không thuộc quyền đọc. Hãy chọn projection theo contract và áp redaction ở server, không gửi JSON đầy đủ rồi để frontend ẩn.

### Owner không bằng người nhận file export

Owner tài liệu D42 có thể được phép đọc **một** tài liệu, nhưng chưa chắc có quyền `document:export` toàn project hoặc tải artifact có thông tin của người khác. Với export, phải kiểm action, đối tượng/hàng, trường dữ liệu, nơi lưu, link tải và initiator scope.

## 20. Lọc collection theo owner và ACL

Một endpoint `GET /tenants/A/documents` có thể chỉ cho phép hiển thị những object mà actor sở hữu hoặc được chia sẻ. Danh sách phải được lọc **trước** pagination, COUNT và export.

### SQL minh họa lọc authorized set

```sql
SELECT d.id, d.title, d.state, d.owner_principal_id
FROM documents AS d
WHERE d.tenant_id = :effective_tenant_id
  AND d.classification_rank <= :verified_clearance_rank
  AND (
    d.owner_principal_id = :tenant_principal_id
    OR EXISTS (
      SELECT 1
      FROM document_acl a
      WHERE a.tenant_id = d.tenant_id
        AND a.document_id = d.id
        AND a.principal_id = :tenant_principal_id
        AND a.permission_code = 'document:read'
        AND a.status = 'ACTIVE'
        AND (a.valid_until IS NULL
             OR a.valid_until > CURRENT_TIMESTAMP)
    )
  )
  AND d.state <> 'ARCHIVED'
ORDER BY d.id
LIMIT :page_size;
```

Câu truy vấn là **mẫu thành phần**, không phải toàn bộ policy: cần kiểm principal/tenant membership active, permission `document:list` và phân quyền khám phá, deny rules, group/project grants, field policy, retention và các điều kiện ABAC khác theo thiết kế. Bảng `document_acl` là bảng minh họa; nếu sản phẩm không dùng ACL kiểu này, cần thay bằng nguồn quyền thật.

### Post-filtering sau LIMIT là lỗi thiết kế

Không an toàn:

```ts
// SAI: page toàn tenant rồi mới loại các object không được phép.
const page = await repo.findMany({
  where: { tenantId },
  limit: 20
});
const visible = page.filter(x => x.ownerPrincipalId === currentPrincipalId);
return {
  items: visible,
  totalCount: await repo.count({ tenantId })
};
```

Cách này có thể trả trang rỗng giả dù vẫn còn object hợp lệ ở trang sau, và `totalCount` lộ số lượng document ngoài quyền. Cần xây predicate tenant/owner/ACL/ABAC trước `LIMIT/OFFSET`; COUNT, facets, search suggestion và aggregation phải dựa trên tập được phép.

### Search index và RAG

Index có thể lưu `owner_id`, `tenant_id` và classification. Nhưng **metadata index có thể stale** sau chuyển owner/thu hồi ACL. Search phải giới hạn tenant và quyền theo snapshot/consistency phù hợp; không đưa chunk bí mật vào prompt hoặc log trước khi lọc. Một bản kết quả tìm kiếm đã được lọc ở UI vẫn có thể gây rò dữ liệu nếu search snippet/total hits được tạo từ object ngoài quyền.

## 21. Cache và tính nhất quán sau chuyển ownership

Một cached Permit theo owner có thể trở nên sai ngay khi ownership thay đổi:

```text
t1: Lan là owner D42; Cache["Lan:D42:update"] = PERMIT.
t2: Admin chuyển owner sang Minh.
t3: Lan dùng cached Permit cũ để update.
```

Nếu cache không có invalidation/freshness phù hợp, người đã mất quan hệ owner vẫn có thể sửa object.

Một cached authorization decision có thể cần khóa:

```text
tenantId + tenantPrincipalId + action + resourceId
  + ownerVersion + ACLVersion + membershipVersion
  + policyVersion + relevantContext
```

Đây là **các chiều key cần cân nhắc**, không phải công thức đủ cho mọi ứng dụng. Nếu owner nằm trong graph ngoài DB, có thể cần graph revision/consistency token. Cũng phải xét role, classification và state. **TTL/invalidation cần đáp ứng yêu cầu thu hồi quyền**, đặc biệt với hành động nhạy cảm.

### Ảnh hưởng lan truyền khi owner đổi

- Cached `can_edit` của owner cũ phải được vô hiệu hóa.
- Cached `can_share` và `can_manage_acl` có thể thay đổi.
- Kết quả list/search “My documents” cần cập nhật.
- Danh sách owner của project, báo cáo trách nhiệm và workflow notification có thể đổi.
- Background job đã queue có thể cần recheck owner/permission.
- Graph tuple/ACL mirror cần được đồng bộ theo source of truth.

**Không dùng một sự kiện invalidation thất lạc làm lý do giữ Allow vô thời hạn.** Có thể dùng version fencing, TTL ngắn, kiểm lại hoặc một chế độ đọc nhất quán hơn cho action có rủi ro cao.

## 22. Background job, service principal và owner

Một worker có thể chạy tác vụ export/delete/migrate với credential DB rộng. Nếu job yêu cầu thay một document đã đổi owner, **quyền của worker** và **quyền của initiator** phải được phân biệt:

```json
{
  "jobType": "document_export",
  "tenantId": "tenant-A",
  "documentId": "doc-A-42",
  "initiatorActorId": "account-17",
  "initiatorTenantPrincipalId": "tp-A-17",
  "requestedAction": "document:export",
  "policyVersion": "export-v7",
  "idempotencyKey": "export-A-42-012"
}
```

Payload là ví dụ, **không tự đáng tin nếu được client đặt trực tiếp vào queue**. API phải authenticate/authorize trước khi tạo job và lưu thông tin vào store được bảo vệ. Worker:

1. Xác thực service identity và quyền xử lý job type.
2. Tra job canonical/kiểm nguồn message, tenant và scope.
3. Tải owner hiện hành, ACL, classification và dữ liệu thực.
4. Kiểm lại permission initiator/ủy quyền theo SLA tại thời điểm phát dữ liệu.
5. Áp filter hàng/field, không dùng quyền worker để bypass quyền user.
6. Ghi audit và chỉ phát artifact qua endpoint tải có authorization/TTL thích hợp.

### Confused deputy

Nếu một viewer gửi job `{"tenantId":"B","documentId":"secret","requestedBy":"admin"}` và worker tin payload rồi xuất file bằng service admin, worker đã trở thành **confused deputy**. Owner không được suy từ `requestedBy` hoặc từ credential worker.

### Owner có thể là service nhưng vẫn cần policy

Nếu tài liệu được tạo tự động và owner là một service principal, user không được gọi API với `actor=service-owner` để chiếm quyền. Cần separate workload identity, owner relation, authorized executor và user delegation rõ ràng.

## 23. API tải, chia sẻ và ownership trong object storage

Một file đính kèm tài liệu có thể nằm ở:

```text
private-storage/tenants/tenant-A/documents/doc-A-42/attachment-v2.pdf
```

**Tenant prefix và đường dẫn chứa owner ID không tạo quyền tự động.** Khi phát signed URL:

- Resolve attachment ID từ metadata đáng tin theo tenant/document.
- Kiểm action `document:download` trên document/attachment.
- Kiểm owner/ACL/classification và session/context hiện hành.
- Server lấy storage key từ DB; không cho client tự chọn key ngoài scope.
- TTL và giới hạn người nhận phù hợp; lưu audit nếu cần.
- Xem xét revocation của URL đã phát: signed URL có thể còn dùng được tới khi hết hạn.

Một owner từng tải file trước khi chuyển ownership có thể vẫn giữ bản sao đã tải; authorization không thể thu hồi dữ liệu đã bị sao chép. Cần thiết kế quyền đọc, chia sẻ, đánh dấu và xuất dữ liệu với giả định này, thay vì hứa “revoke là mọi bản sao biến mất”.

## 24. Ownership, Row-Level Security và defense in depth

PostgreSQL RLS có thể thêm hàng rào theo tenant, ví dụ:

```sql
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE documents FORCE ROW LEVEL SECURITY;

CREATE POLICY document_tenant_boundary
ON documents
TO app_runtime
USING (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
)
WITH CHECK (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
);
```

**Đây chỉ là tenant policy**, chưa là owner policy. Actor trong tenant A vẫn có thể query document private của Minh nếu ứng dụng/DB không có object-level check phù hợp. Nếu thêm owner-based RLS, cần xác định:

- DB biết **principal đã xác thực** nào qua context server đáng tin?
- Owner là một đường grant hay có thêm ACL/team?
- Có explicit deny/classification/state không?
- Những API nào cần policy đọc/list khác policy update?
- Có DB role `BYPASSRLS`/superuser hoặc function `SECURITY DEFINER` đi vòng policy không?

Với connection pool, nếu dùng `set_config('app.tenant_id', ..., true)` và principal context tương tự, chỉ đặt từ **trusted tenant context trong cùng transaction**; không giữ session variable từ request A cho request B. RLS **không thay thế PEP/PDP**, đặc biệt cho `transfer_ownership`, `share` hoặc export qua worker.

## 25. Audit và giải thích đường quyền ownership

Một event thay đổi owner nên cho phép biết **ai làm, trên object nào, chuyển từ ai sang ai, vì sao và cuối cùng thao tác có được thực thi không**:

```json
{
  "eventType": "resource_ownership_transferred",
  "requestId": "req-842",
  "actorId": "account-31",
  "actorTenantPrincipalId": "tp-A-31",
  "tenantId": "tenant-A",
  "resourceType": "document",
  "resourceId": "doc-A-42",
  "previousOwnerPrincipalId": "tp-A-17",
  "newOwnerPrincipalId": "tp-A-24",
  "action": "document:transfer_ownership",
  "policyVersion": "ownership-v10",
  "resourceVersionAfter": 9,
  "approvalReference": "approval-71",
  "decision": "PERMIT",
  "enforcementOutcome": "COMMITTED"
}
```

Đây là **event nội bộ minh họa**. Không log raw JWT/session token, toàn bộ tài liệu, lý do bí mật hoặc dữ liệu cá nhân ngoài mục đích. Resource ID, người được chuyển và reason code cũng có thể nhạy cảm; giới hạn người được xem, retention và quyền xuất audit.

### Phân biệt decision và enforcement

- **Decision audit:** PDP trả Permit/Deny/Indeterminate cho đúng subject/action/resource/context.
- **Ownership mutation audit:** Cột owner/graph relation thực sự có thay đổi, version nào và kết quả commit.
- **Permission impact audit:** Những quyền hiệu lực của owner cũ/mới hoặc nhóm bị ảnh hưởng theo chính sách.
- **Policy change audit:** Ai sửa quy tắc owner được làm gì, thời điểm và phê duyệt nào.

Một dòng `decision=DENY` không có ý nghĩa bảo vệ nếu code đã đổi owner trước đó. Test cần kiểm **database, graph tuples, queue, cache và audit side effect**.

### Giải thích “vì sao user được phép?”

Khi Minh đọc D42, hệ thống có thể ghi nguồn quyền `OWNER` hoặc `ACL_EDITOR` hoặc `GROUP_VIEWER`. Tránh trả danh sách grant/owner nhạy cảm cho người dùng không có `permission:inspect`. Quyền đọc một object không mặc nhiên cấp quyền xem toàn bộ ACL và lịch sử ownership.

## 26. Những lỗ hổng thường gặp với resource owner

| Sai lầm | Kịch bản | Cách phòng ngừa |
| --- | --- | --- |
| **Tin ownerId do client khai** | Attacker gửi `ownerId=me` để update | Tải owner từ DB/PIP đáng tin |
| **Nhầm creator với owner** | Creator cũ vẫn được sửa sau transfer | Dùng current owner, lưu creator riêng |
| **Owner = superuser** | Owner xóa document chịu legal hold | Action-specific policy + state/retention |
| **BOLA/IDOR** | Đoán ID và thay owner/read object private | Tenant+object lookup, PEP/PDP đúng resource |
| **Cross-tenant ownership** | Gán owner tenant B cho doc A | Composite FK, validate target/tenant |
| **Account ID thay tenant principal** | Role/owner A dùng ở B | Resolve principal đúng tenant |
| **Mass assignment** | `PATCH /documents` chứa `ownerId` | Field allowlist; action transfer riêng |
| **Transfer thiếu quyền** | Viewer tự chuyển D42 thành của mình | `document:transfer_ownership` và object scope |
| **Transfer target không hợp lệ** | Owner mới bị revoke/khác tenant | Kiểm status, scope, project, clearance |
| **Approval/SoD bypass** | User tự chuyển để tự phê duyệt | Chính sách có creator/history và SoD |
| **Last-owner removal** | Co-owner xóa mọi owner còn lại | Constraint/approval giữ ownership hợp lệ |
| **Orphan tài nguyên** | Owner rời tenant, không có người phụ trách | Offboarding/reassignment workflow |
| **Stale owner cache** | Owner cũ tiếp tục dùng Permit | Entitlement/owner version, invalidation |
| **Transfer race/TOCTOU** | Hai actor chuyển owner đồng thời | Conditional update/transaction/recheck |
| **Graph/DB drift** | DB đổi owner nhưng tuple chưa sync | Source of truth, outbox, reconciliation |
| **List metadata leak** | Owner list lọc sau LIMIT, count toàn tenant | Authorized set trước pagination/count |
| **Worker confused deputy** | Viewer gửi job chạy dưới service admin | Check initiator/scope và service identity |
| **Signed URL leak** | Owner cũ dùng link dài hạn | TTL, download PEP/revocation design |
| **PDP fail-open** | Timeout được coi như owner hợp lệ | Chỉ Permit hợp lệ mới thực thi |
| **Hidden ownership change** | Admin/superuser đổi owner không audit | Bắt buộc audit và security review |

## 27. Ma trận kiểm thử Resource owner

Chuẩn bị:

- Tenant A: Lan (`tp-A-17`, editor), Minh (`tp-A-24`, viewer), Hoa (`tp-A-31`, approver), An (`tp-A-40`, tenant admin limited).
- Tenant B có `tp-B-17` là cùng account Lan nhưng role chỉ viewer, và tài liệu `doc-B-1`.
- `doc-A-1` owner Lan, creator Lan, `DRAFT`; `doc-A-2` creator Lan nhưng owner Minh, `DRAFT`; `doc-A-3` owner Lan nhưng `PUBLISHED`; `doc-A-4` owner Lan, `RESTRICTED`/legal hold.
- Minh có một ACL editor trên `doc-A-5` dù không là owner; một group có viewer quyền trên tài liệu khác.
- Mô phỏng PDP/PIP lỗi, race chuyển owner, member revoke, cache stale và export worker.

| Ca | Tình huống | Kỳ vọng |
| --- | --- | --- |
| 1 | Lan update `doc-A-1` đang DRAFT, đủ action | Permit nếu mọi điều kiện thỏa |
| 2 | Lan update `doc-A-2` sau khi ownership chuyển sang Minh | Không dùng `created_by` làm quyền |
| 3 | Minh update `doc-A-2` nhưng thiếu permission update | Deny dù là owner |
| 4 | Minh có action update và owner `doc-A-2` | Permit khi context/ABAC hợp lệ |
| 5 | Lan update `doc-A-3` `PUBLISHED` | Deny nếu policy chỉ cho DRAFT |
| 6 | Lan xóa `doc-A-4` có legal hold | Deny dù owner |
| 7 | Lan đọc `RESTRICTED` khi clearance không đủ | Deny, không trả field nhạy cảm |
| 8 | Lan dùng owner của tenant A trên object B | Deny, không dùng role/grant A |
| 9 | Account Lan là viewer tại B nhưng owner là `tp-A-17` tại A | Không suy ownership sang B |
| 10 | Client gửi `ownerPrincipalId=Lan` để sửa object của Minh | PEP dùng owner từ DB, Deny |
| 11 | Client gửi `createdBy=Lan` | Không ảnh hưởng current owner |
| 12 | PATCH update title chứa `ownerPrincipalId` | Reject/ignore field, không đổi owner |
| 13 | Viewer gọi `document:transfer_ownership` | Deny, owner không đổi |
| 14 | Owner được transfer theo policy sang principal A active | Thành công khi state/approval đúng |
| 15 | Actor có quyền transfer D1 nhưng chuyển D2 private | Deny object scope |
| 16 | Transfer owner tới principal tenant B | Reject, composite FK bảo vệ |
| 17 | Transfer tới principal A đã REVOKED | Deny, không tạo owner inactive theo policy |
| 18 | Transfer owner tới mình khi chưa sở hữu object | Không tự nhận owner |
| 19 | Transfer owner cho user khác nhưng target thiếu clearance | Deny hoặc approval theo chính sách |
| 20 | Owner chuyển nhưng document version đã đổi | Conflict/abort; không ghi đè |
| 21 | Hai transfer concurrent từ cùng owner/version | Không có lost update, chỉ một kết quả hợp lệ |
| 22 | Actor bị revoke trong lúc chờ approval | Recheck ở commit, không dùng Permit cũ |
| 23 | Offer–accept chưa được nhận | Owner cũ vẫn active theo policy, target không thành owner |
| 24 | Accept offer hết hạn hoặc bị hủy | Không chuyển |
| 25 | User khác target chấp nhận transfer | Không chuyển |
| 26 | Replay transfer acceptance sau khi owner đổi lần nữa | Không chuyển lần hai |
| 27 | Creator cố dùng `created_by` để tự phê duyệt | SoD không bị bypass |
| 28 | Co-owner cố xóa owner cuối cùng | Chặn theo ownership invariant |
| 29 | Owner rời tenant | Không Permit với principal revoked, workflow reassign |
| 30 | System/service owner | Không cho user giả actor service |
| 31 | Owner folder khác owner document child | Không tự suy owner cha là owner con |
| 32 | Chuyển project D42 làm thay đổi quyền kế thừa | Kiểm action move và quyền scope nguồn/đích |
| 33 | Minh không owner nhưng có ACL editor trên D5 | Quyền theo ACL được xét, không chặn chỉ vì khác owner |
| 34 | Xóa direct owner nhưng editor grant còn | Tính effective permissions đúng nhiều đường |
| 35 | List “My documents” sau transfer | Owner cũ/mới thấy kết quả tương ứng khi cache làm mới |
| 36 | List có object private ngoài quyền | Không lộ item, count hoặc search facet |
| 37 | Export cần action riêng | Owner chỉ có read không xuất file khi thiếu export |
| 38 | Field `personal_id` nhạy cảm | Không lộ trường chỉ vì actor là owner |
| 39 | Graph owner tuple stale sau DB transfer | Không sử dụng Allow vượt SLA nhất quán |
| 40 | Cached `canEdit` owner cũ | Không Permit sau thu hồi theo policy |
| 41 | Worker export khi owner/permission vừa đổi | Recheck initiator/scope trước tạo artifact |
| 42 | Client thay storage key sang file tenant B | Không phát signed URL |
| 43 | PDP timeout hoặc malformed response | Không chuyển/sửa/đọc resource trái quyền |
| 44 | PIP không trả owner bắt buộc | Không suy owner=currentUser để cho phép |
| 45 | Audit transfer | Ghi actor, old/new owner, tenant, resource, version, outcome |
| 46 | Transfer trả Deny | Không đổi DB, graph, ACL, queue hoặc outbox trái phép |
| 47 | Policy thay owner permission | Regression tests phát hiện tăng quyền từ read sang share/delete |
| 48 | Internal support tự chuyển ownership không approval | Deny theo quyền admin/break-glass riêng |

### Các bất biến nên kiểm bằng property-based testing

```text
Invariant 1:
  IsOwner(subject, resource)
  không kéo theo CanPerform(subject, ANY_ACTION, resource).

Invariant 2:
  resource.tenant != subject.effectiveTenant
  => không Permit theo tenant-isolation policy thông thường.

Invariant 3:
  ClientBody.ownerId != AuthoritativeResource.ownerId
  => decision không bị client body thay đổi.

Invariant 4:
  OwnershipTransfer không có action permission/grantable scope
  => document.owner không thay đổi.

Invariant 5:
  Resource owner/version thay đổi giữa evaluation và commit
  => write phải revalidate hoặc abort.

Invariant 6:
  created_by giữ nguyên qua ownership transfer,
  trừ một migration dữ liệu có policy được kiểm soát riêng.

Invariant 7:
  Owner inactive/revoked
  => owner relation không bypass membership/account policy.

Invariant 8:
  DENY/timeout/invalid decision
  => protected side effects và protected data release = 0.
```

Với mỗi test, cần kiểm cả **HTTP response, DB owner/created_by/version, relationship graph, queue/outbox, cache, file export, signed URL và audit**. Chỉ assert HTTP `403` chưa đủ nếu owner đã bị đổi trước khi backend trả lỗi.

## 28. Bài tập tình huống: chuyển owner qua update thông thường

Một đội phát triển có mã:

```ts
async function updateDocument(req, res) {
  const user = requireLogin(req);
  const document = await db.documents.findById(req.params.id);

  if (document.createdBy === user.id ||
      user.roles.includes("admin")) {
    await db.documents.update(document.id, req.body);
    return res.json({ success: true });
  }

  throw new ForbiddenError();
}
```

Hãy nhận diện:

1. **Dùng `createdBy` thay owner hiện hành:** creator cũ vẫn sửa sau transfer.
2. **Role admin không có scope:** admin tenant A có thể sửa object B.
3. **Tra object theo ID đơn lẻ:** thiếu tenant binding, dễ cross-tenant BOLA.
4. **Tin raw body khi cập nhật:** caller có thể sửa owner, tenant, classification, ACL.
5. **Không phân biệt action:** update title và transfer owner cần quyền khác nhau.
6. **Bỏ state và legal hold:** document đã publish/bị hold vẫn bị sửa.
7. **Không kiểm object ACL/ABAC:** collaborator hợp lệ có thể bị từ chối sai, principal khác có thể được phép sai.
8. **Không kiểm principal active:** token còn hạn của user rời tenant có thể được dùng.
9. **Không bảo vệ TOCTOU:** owner/state đổi sau phép kiểm nhưng trước write.
10. **Không có audit/version/outbox:** không truy được ai đã đổi ownership hoặc quyền.
11. **Không kiểm field-level:** update và response có thể lộ metadata nhạy cảm.

### Thiết kế thay thế

```text
PATCH /tenants/:tenantId/documents/:id
  -> document:update
  -> kiểm current owner/ACL, role, tenant, ABAC/state
  -> allowlist editable content fields
  -> conditional write theo version/tenant/state

POST /tenants/:tenantId/documents/:id/transfer-ownership
  -> document:transfer_ownership
  -> kiểm actor grantable, old owner, target active, SoD/approval
  -> atomic ownership update + audit/outbox
```

Hai đường này nên dùng **một chính sách được quản trị nhất quán**, nhưng có action khác nhau. Frontend có thể ẩn nút Transfer cho viewer; backend **vẫn phải tự kiểm quyền** trên mọi request.

## 29. Checklist thiết kế và vận hành Resource owner

- Đã định nghĩa **owner nghiệp vụ hiện tại** khác `created_by`, assignee, custodian, data owner và approver chưa?
- Owner là tenant principal, team hay tổ chức? ID và type có ràng buộc đúng tenant không?
- Có mô tả owner được thực hiện **những action nào**, thay vì `isOwner => allow all` không?
- RBAC action permission, ABAC classification/state, ACL/ReBAC và context có được kiểm **cùng ownership** không?
- Object/owner/tenant có được tải từ source of truth, không tin client gửi `ownerId`/`tenantId` không?
- Owner field có được bảo vệ bằng composite FK và validator nghiệp vụ (status/tenant/project) không?
- `created_by` có được giữ riêng và bất biến qua transfer theo policy không?
- Tạo resource có kiểm parent/project scope và chỉ định owner ban đầu theo quy tắc server không?
- Chức năng chuyển owner có action riêng, target validation, approval/acceptance/SoD và anti-replay không?
- Transfer có conditional update/transaction/version, audit và invalidation bền vững không?
- Có quy trình orphan/reassign khi owner rời tenant hoặc bị suspended không?
- Với nhiều owner, có quy tắc primary/last owner và điều kiện thêm/xóa owner không?
- ReBAC owner tuple/ACL mirror có source of truth, consistency token, outbox/reconciliation theo SLA không?
- List/search/COUNT/export có lọc đúng owner/ACL/tenant và field policy trước phân trang không?
- Cache `PERMIT` có chứa principal/tenant/action/resource/owner version và xử lý revoke không?
- Background job, storage signed URL, download PEP và service principal có đúng initiator/scope không?
- Audit có phân biệt decision, mutation commit, old/new owner, policy version và side effect không?
- Bài test đã gồm BOLA/IDOR, cross-tenant, mass assignment, owner race, stale cache, self-grant, orphan và PDP failure chưa?

## Tổng kết

**Resource owner** là một quan hệ/thuộc tính mô tả **chủ sở hữu hiện hành của đúng tài nguyên**, không phải người tạo ban đầu và cũng **không phải quyền toàn năng**. Trong authorization, owner giúp xác định một số đối tượng có thể được cấp quyền đọc/sửa/quản lý, nhưng quyết định cuối vẫn phải kết hợp **principal đúng tenant, action permission, ACL/ReBAC, ABAC, state, classification, context và những deny/obligations bắt buộc**. Hệ thống phải lấy ownership từ **nguồn dữ liệu đáng tin**, bảo vệ thay đổi owner bằng **action riêng, target validation, transaction/TOCTOU safeguards**, và xử lý quyền hiệu lực khi nhân sự chuyển việc, nhóm đổi thành viên hoặc dữ liệu chuyển owner. Khi kết hợp tenant-scoped schema, PEP ở server, cache/graph consistency, audit cùng negative tests có kiểm tra side effect, ta mới thực thi được **least privilege, deny by default và object-level authorization** mà không tạo đường tự nâng quyền qua ownership.
