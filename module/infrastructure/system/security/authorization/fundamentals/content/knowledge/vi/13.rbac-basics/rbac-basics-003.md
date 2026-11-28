# User gắn với role: quan hệ User–Role Assignment trong RBAC

Một ứng dụng quản lý dự án có hai người dùng: Lan thuộc nhóm biên tập, Minh phụ trách duyệt tài liệu. Lan cần tạo và chỉnh sửa bản nháp; Minh cần phê duyệt trước khi xuất bản. Thay vì lưu hàng chục quyền riêng lẻ vào từng tài khoản, hệ thống định nghĩa role `editor` và `approver`, gắn chúng với những permission tương ứng, rồi **gán role cho đúng user**.

Đó là ý tưởng trung tâm của **Role-Based Access Control (RBAC)**. Một user có thể được gán nhiều role; một role có thể được gán cho nhiều user. Tuy vậy, “user có role” chỉ là **một phần** của quyết định authorization: trong hệ thống nhiều tenant, còn phải kiểm tra role thuộc tenant nào, đang có hiệu lực không, action nào nằm trong role và object cụ thể có cho phép thao tác không.

Bài thuộc chương **RBAC nền tảng** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Chúng ta liên hệ mô hình **subject – action – resource – context**, phân biệt authentication với authorization, thực thi tại server, kiểm soát role theo tenant, kết hợp RBAC/ABAC và object-level authorization, cùng audit và kiểm thử các lỗ hổng truy cập.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích **user**, **role**, **permission**, **user–role assignment (UA)** và **permission–role assignment (PA)**.
- Biểu diễn quan hệ nhiều-nhiều giữa user và role bằng bảng nối; phân biệt role **được gán**, **còn hiệu lực**, **được kích hoạt trong session** và **quyền hiệu lực**.
- Thiết kế gán role theo **tenant principal**, không làm lẫn role của tenant A sang tenant B.
- Xác định những kiểm tra server cần thực hiện khi gán/thu hồi role, ngăn tự nâng quyền và lạm dụng API quản trị.
- Tránh coi RBAC là đủ cho mọi resource: kết hợp điều kiện owner, ACL, trạng thái, tenant và ABAC khi cần.
- Xây dựng schema SQL, pseudocode TypeScript và ma trận kiểm thử để chứng minh việc gắn role và thực thi permission đúng.

## 2. Phân biệt user, principal, role và permission

Một quyết định authorization cần biết **ai yêu cầu**, **đang muốn làm gì**, **trên tài nguyên nào** và **trong ngữ cảnh nào**. RBAC tổ chức các quyền thành role, từ đó giảm số lượng quan hệ cần quản lý.

| Khái niệm | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- |
| **User / account** | Tài khoản người dùng nào? | `user-17` đại diện cho Lan |
| **Principal** | Danh tính bảo mật nào đang thực hiện request? | `tp-A-17` là principal của Lan trong tenant A |
| **Role** | Nhóm trách nhiệm nghiệp vụ/quyền nào được gán? | `editor`, `approver`, `viewer` |
| **Permission** | Cho phép yêu cầu hành động nào trên loại/phạm vi tài nguyên nào? | `document:read`, `document:update` |
| **Assignment** | Ai được gán role nào, trong phạm vi nào? | `(tp-A-17, editor, tenant-A)` |
| **Session active roles** | Trong phiên hiện tại chủ thể kích hoạt role nào? | `{editor}` là tập con các role được gán |
| **Authorization decision** | Request này có được thực thi không? | Lan có thể sửa `doc-A-1` khi các điều kiện đều hợp lệ |

**Authentication** kiểm tra credential và xác lập identity; nó không tự cấp role. Ví dụ token hợp lệ cho `user-17` chỉ chứng minh danh tính đã được xác thực theo hợp đồng. Hệ thống vẫn phải tìm tenant principal đang hoạt động và quyền gắn với principal đó.

**Role không phải principal.** User là đối tượng được gán role; role biểu diễn trách nhiệm/nhóm permission. Cũng không nên dùng email như role hoặc như khóa duy nhất xác định user giữa các Identity Provider.

### Một ví dụ nhỏ

| User | Role được gán | Các permission từ role |
| --- | --- | --- |
| Lan | `editor` | `document:read`, `document:create`, `document:update` |
| Minh | `approver` | `document:read`, `document:approve` |
| Hoa | `viewer`, `exporter` | `document:read`, `document:export` |

Hoa có **hai role**. Hai role cùng cấp `document:read` cũng không có nghĩa user được “gấp đôi quyền”; permission hiệu lực thường được tính như một tập không trùng. Tuy nhiên, các quy tắc hạn chế như không được tự phê duyệt tài liệu hoặc không được xuất dữ liệu mật vẫn phải được kiểm tra độc lập.

## 3. Hai quan hệ cốt lõi: User–Role và Role–Permission

Mô hình RBAC nền tảng dùng hai quan hệ:

- **UA (User Assignment):** quan hệ gán user/principal vào role.
- **PA (Permission Assignment):** quan hệ gán permission vào role.

```mermaid
flowchart LR
    U1["Lan (user-17)"] -->|"UA"| E["editor"]
    U2["Hoa (user-31)"] -->|"UA"| V["viewer"]
    U2 -->|"UA"| X["exporter"]
    U3["Minh (user-24)"] -->|"UA"| A["approver"]
    E -->|"PA"| P1["document:read"]
    E -->|"PA"| P2["document:update"]
    V -->|"PA"| P1
    X -->|"PA"| P3["document:export"]
    A -->|"PA"| P1
    A -->|"PA"| P4["document:approve"]
```

Hình trên thể hiện **quan hệ nhiều-nhiều** ở cả hai phía:

1. Một user có thể có nhiều role, ví dụ `viewer` và `exporter`.
2. Một role có thể gắn với nhiều user, ví dụ mọi editor trong một project.
3. Một role có thể có nhiều permission.
4. Một permission có thể được gắn cho nhiều role, ví dụ `document:read` vừa nằm trong `viewer` vừa trong `editor`.

### Biểu diễn theo tập hợp

Cho:

```text
U = {Lan, Minh, Hoa}
R = {viewer, editor, approver, exporter}
P = {document:read, document:update,
     document:approve, document:export}

UA ⊆ U × R
PA ⊆ P × R
```

Trong ứng dụng multi-tenant, ta mở rộng định danh membership:

```text
UA_tenant ⊆ TenantPrincipals × Roles

Một assignment:
  tenant = tenant-A
  principal = tp-A-17
  role = editor-A
```

Một công thức khái quát cho **candidate permissions** của principal:

```text
AssignedRoles(principal, tenant) =
  { role | role assignment active cho principal trong tenant }

RolePermissions(role) =
  { permission | role định nghĩa permission đó }

CandidatePermissions(principal, tenant) =
  UNION(RolePermissions(role))
  với mỗi role thuộc AssignedRoles(principal, tenant)
```

**Candidate permissions chưa phải quyết định cuối cùng.** Trên mỗi request, PEP/PDP còn phải kiểm tra đúng action, tenant, object, state, các điều kiện ABAC, permission đang hoạt động, các rule hạn chế và nghĩa vụ bắt buộc.

## 4. Vì sao không gắn trực tiếp mọi permission vào user?

Giả sử hệ thống có 300 editor và mỗi editor cần 15 permission. Nếu cấp trực tiếp, đội quản trị có thể phải duy trì hàng nghìn quan hệ user–permission. RBAC tạo một nơi định nghĩa role `editor` và chỉ cần liên kết các principal đủ điều kiện với role đó.

| Gắn permission trực tiếp | Gắn role rồi role chứa permission |
| --- | --- |
| Dễ tạo danh sách quyền không nhất quán giữa các user cùng công việc | Tập quyền chung được định nghĩa ở role |
| Khó xử lý joiner/mover/leaver nếu có nhiều quyền rải rác | Có thể gán, thay hoặc thu hồi role theo chức năng |
| Dễ bỏ sót quyền khi đổi nhiệm vụ | Có thể rà soát role assignment theo chức danh |
| Đôi khi phù hợp ngoại lệ object rất cụ thể | Phù hợp với những trách nhiệm nghiệp vụ lặp lại |

RBAC vẫn có chi phí quản trị:

- Role quá rộng làm tăng đặc quyền; ví dụ `analyst` vô tình được thêm `billing:delete`.
- Quá nhiều role nhỏ có thể tạo **role explosion**, khó hiểu và khó review.
- Một số quyền có điều kiện owner, trạng thái, classification hoặc tenant; chỉ RBAC không diễn tả hết.
- Thay đổi permission của một role có thể tác động **tất cả user đang gắn role đó**.

Vì thế nên xây role theo **trách nhiệm có ý nghĩa**, áp dụng least privilege và phối hợp với ABAC/object-level policy khi cần, thay vì tạo role mới cho mọi tài liệu riêng lẻ.

## 5. Gán role không đồng nghĩa role đang có hiệu lực

Cần tách bốn trạng thái dễ bị nhầm:

| Lớp | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Assigned** | Có một quan hệ gán role được ghi nhận | Lan từng được gắn `editor` |
| **Eligible/current** | Assignment còn hiệu lực về trạng thái, thời gian, tenant và account | Assignment `ACTIVE`, chưa hết hạn, membership active |
| **Activated** | Nếu ứng dụng có cơ chế session role activation, role được chọn sử dụng trong phiên | Lan kích hoạt `editor` nhưng không kích hoạt `billing_admin` |
| **Effective permission** | Quyền được policy cho phép ở thời điểm/action/resource cụ thể | Lan được sửa tài liệu mình sở hữu đang `DRAFT` |

Trong mô hình RBAC có session, người dùng có thể **kích hoạt một tập con** của các role được gán. Không phải framework nào cũng triển khai explicit role activation; có hệ thống dùng tất cả role còn hiệu lực trong phiên. Khi hỗ trợ activation, phải bảo đảm:

```text
ActiveRoles(session) ⊆ AssignedRoles(principal)
```

Client có thể đề nghị kích hoạt role, nhưng server phải xác minh role đã được cấp và đủ điều kiện; không nhận `activeRole=admin` rồi coi user là admin.

### Tư cách account và membership

Assignment `ACTIVE` không có giá trị nếu:

- User/account đã bị `DISABLED`.
- Tenant principal đã bị `SUSPENDED` hoặc `REVOKED`.
- Role đã bị vô hiệu hóa.
- Assignment có thời hạn đã hết hiệu lực.
- Context yêu cầu điều kiện mạnh hơn (ví dụ step-up authentication cho action nhạy cảm).

Thời hạn và điều kiện động thường là **mở rộng ngoài RBAC lõi** hoặc kết hợp ABAC. Cần nêu rõ điều kiện nào thuộc mô hình RBAC cơ bản, điều kiện nào là policy bổ sung.

## 6. Gắn role theo tenant: cùng user, nhiều phạm vi

Một tài khoản có thể tham gia nhiều tổ chức. Ví dụ:

```text
Account: user-17 (Lan)

Tenant A:
  tenant principal: tp-A-17
  role assignments: [editor, project_member]

Tenant B:
  tenant principal: tp-B-17
  role assignments: [viewer]
```

Khi Lan gọi:

```http
PATCH /api/tenants/tenant-B/documents/doc-B-9
Authorization: Bearer <valid-access-token>
```

Server phải dùng **principal và role của tenant B**, không lấy `editor` của A. Tenant trong URL là **phạm vi được yêu cầu**, không phải bằng chứng membership. Việc role có tên giống nhau ở hai tenant cũng không khiến role assignment liên thông.

### Các ranh giới cần bảo vệ

1. **Authentication:** xác minh identity từ token/session; không suy role từ một `userId` trong body.
2. **Tenant principal lookup:** kiểm tra account/principal có tư cách thành viên hoạt động ở tenant đích.
3. **Role assignment lookup:** chỉ lấy assignment thuộc đúng `tenantId` và đúng principal.
4. **Resource lookup:** tài liệu phải thuộc đúng tenant, có ACL/owner phù hợp.
5. **Authorization:** action phải nằm trong permission hiệu lực và thỏa các ràng buộc.
6. **Enforcement:** kiểm tra ở server, không chỉ ẩn nút trên frontend.

**Không được dùng “role cao nhất mà user sở hữu ở bất kỳ tenant nào”.** Đây là lỗi cross-tenant privilege escalation rất nguy hiểm.

## 7. Ví dụ nghiệp vụ: Role giải quyết phần nào, policy giải quyết phần nào?

Giả sử ứng dụng có các role:

| Role trong tenant A | Permission được cấp | Giới hạn bổ sung |
| --- | --- | --- |
| `viewer` | `document:read` | Không xem object private ngoài ACL |
| `editor` | `document:read`, `document:create`, `document:update` | Chỉ sửa bản nháp được sở hữu/chia sẻ quyền sửa |
| `approver` | `document:read`, `document:approve` | Không tự phê duyệt tài liệu mình tạo |
| `exporter` | `document:export` | Chỉ export project và field được phép |
| `tenant_admin` | `member:invite`, `role:assign_limited` | Không tự gán role quyền hệ thống hoặc vượt phạm vi grantable |

Lan là `editor`, đồng thời tham gia project A1. Lan muốn sửa `doc-A1-5`:

```text
subject:
  tenantPrincipal = tp-A-17
  assigned roles = [editor]

action:
  document:update

resource:
  doc-A1-5, tenant A, project A1
  owner = user-17, state = DRAFT

context:
  membership active, policy version, request authentication

Decision = PERMIT chỉ khi:
  role cho phép action document:update;
  tenant của principal và resource khớp;
  project/object ACL hoặc owner cho phép;
  document đang ở state cho phép sửa;
  không có explicit deny/obligation cản trở.
```

Với cùng role, nếu tài liệu `PUBLISHED` hoặc thuộc tenant B, kết quả có thể là **DENY**. Không nên viết policy “editor được sửa mọi tài liệu” trừ khi đó thực sự là yêu cầu nghiệp vụ đã được thẩm định.

### RBAC không thay object-level authorization

```ts
// SAI: chỉ dựa vào role, không kiểm đúng tài liệu và tenant.
if (principal.roles.includes("editor")) {
  await documents.update(req.params.documentId, req.body);
}

// ĐÚNG HƯỚNG: role chỉ là một điều kiện của phép kiểm đầy đủ.
const permit =
  principal.tenantId === document.tenantId &&
  effectivePermissions.has("document:update") &&
  await policy.canEditSpecificDocument(principal, document);

if (!permit) throw new ForbiddenError();
```

Hàm `policy.canEditSpecificDocument` là hợp đồng minh họa, cần thực sự kiểm owner, ACL, state, classification và các ràng buộc liên quan. Chỉ dùng role làm tín hiệu UI hoặc mở route là không đủ để chống IDOR/BOLA.

## 8. Thiết kế schema SQL cho User–Role Assignment

Một schema có thể dùng bảng `tenant_principals` để đại diện cho user trong tenant và một bảng nối `role_assignments`. Ví dụ PostgreSQL:

```sql
-- Giả định accounts và tenants đã tồn tại trong hệ thống.
CREATE TABLE tenant_principals (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    account_id UUID NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('ACTIVE', 'SUSPENDED', 'REVOKED')),
    entitlement_version BIGINT NOT NULL DEFAULT 1,
    UNIQUE (tenant_id, id),
    UNIQUE (tenant_id, account_id)
);

CREATE TABLE roles (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    code TEXT NOT NULL,
    display_name TEXT NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('ACTIVE', 'DISABLED')),
    UNIQUE (tenant_id, id),
    UNIQUE (tenant_id, code)
);

CREATE TABLE role_permissions (
    tenant_id UUID NOT NULL,
    role_id UUID NOT NULL,
    permission_code TEXT NOT NULL,
    PRIMARY KEY (tenant_id, role_id, permission_code),
    FOREIGN KEY (tenant_id, role_id)
      REFERENCES roles (tenant_id, id)
);

CREATE TABLE role_assignments (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    principal_id UUID NOT NULL,
    role_id UUID NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('ACTIVE', 'REVOKED')),
    granted_by_principal_id UUID NOT NULL,
    valid_from TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    valid_until TIMESTAMPTZ,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (tenant_id, principal_id, role_id),
    CHECK (valid_until IS NULL OR valid_until > valid_from),
    FOREIGN KEY (tenant_id, principal_id)
      REFERENCES tenant_principals (tenant_id, id),
    FOREIGN KEY (tenant_id, role_id)
      REFERENCES roles (tenant_id, id),
    FOREIGN KEY (tenant_id, granted_by_principal_id)
      REFERENCES tenant_principals (tenant_id, id)
);
```

**Đây là mô hình minh họa:** các ràng buộc `FOREIGN KEY` và `UNIQUE` giúp chống assignment trỏ nhầm tenant, nhưng chưa thay PEP/PDP. Cần thêm khóa tới bảng `accounts`/`tenants`, index phù hợp, history/audit, dữ liệu trạng thái account và quy tắc thay đổi role cho ứng dụng thực.

Trong thiết kế này, `UNIQUE (tenant_id, principal_id, role_id)` duy trì **một bản ghi trạng thái hiện hành** cho từng cặp principal–role; lịch sử gán/thu hồi nên lưu ở **bảng audit bất biến**. Nếu cần nhiều chu kỳ assignment riêng biệt, hãy mô hình hóa lịch sử/interval thay vì xóa constraint một cách tùy tiện.

### Vì sao role nên có ID và code riêng?

Tên hiển thị như “Người biên tập” có thể đổi theo ngôn ngữ. `code="editor"` là định danh logic dùng trong policy; `id` phân biệt role tại tenant cụ thể. Tên `editor` trong A không tự tương đương role `editor` trong B nếu định nghĩa permission khác. Khi hỗ trợ template role toàn hệ thống, phải có cách ánh xạ/phiên bản rõ ràng chứ không bỏ qua tenant binding.

## 9. Truy vấn role và permission đúng phạm vi

Đầu tiên, tìm **những role đang hiệu lực** của tenant principal:

```sql
SELECT DISTINCT
    r.id AS role_id,
    r.code AS role_code
FROM tenant_principals AS tp
JOIN role_assignments AS ra
  ON ra.tenant_id = tp.tenant_id
 AND ra.principal_id = tp.id
JOIN roles AS r
  ON r.tenant_id = ra.tenant_id
 AND r.id = ra.role_id
WHERE tp.tenant_id = :tenant_id
  AND tp.id = :tenant_principal_id
  AND tp.status = 'ACTIVE'
  AND ra.status = 'ACTIVE'
  AND ra.valid_from <= CURRENT_TIMESTAMP
  AND (ra.valid_until IS NULL OR ra.valid_until > CURRENT_TIMESTAMP)
  AND r.status = 'ACTIVE';
```

Lưu ý: truy vấn trên giả định `tenant_principal_id` đã được **resolve từ identity đã xác thực**. Không được cho client gửi ID principal bất kỳ rồi tin mọi role trả về là của họ.

### Truy vấn candidate permissions

```sql
SELECT DISTINCT
    rp.permission_code
FROM tenant_principals AS tp
JOIN role_assignments AS ra
  ON ra.tenant_id = tp.tenant_id
 AND ra.principal_id = tp.id
JOIN roles AS r
  ON r.tenant_id = ra.tenant_id
 AND r.id = ra.role_id
JOIN role_permissions AS rp
  ON rp.tenant_id = r.tenant_id
 AND rp.role_id = r.id
WHERE tp.tenant_id = :tenant_id
  AND tp.id = :tenant_principal_id
  AND tp.status = 'ACTIVE'
  AND ra.status = 'ACTIVE'
  AND ra.valid_from <= CURRENT_TIMESTAMP
  AND (ra.valid_until IS NULL OR ra.valid_until > CURRENT_TIMESTAMP)
  AND r.status = 'ACTIVE';
```

Kết quả là tập permission ứng viên theo RBAC ở thời điểm truy vấn. **Không được coi đây là danh sách mọi object user được truy cập**. Ví dụ `document:read` có trong candidate permissions không nói `doc-private-9` được xem; PEP vẫn phải đánh giá ACL/object scope.

Nếu dùng role inheritance (senior role kế thừa permission của junior role), truy vấn cần mở rộng role hierarchy đúng ngữ nghĩa, kiểm tra vòng lặp/cấu hình và review các quyền hiệu lực mới. Bài này tập trung vào **user gắn với role** trực tiếp, chưa mặc định mọi hệ thống có role hierarchy.

## 10. Gán role phải là action có phân quyền riêng

Một API quản trị có thể là:

```http
POST /api/tenants/tenant-A/members/tp-A-17/role-assignments
Authorization: Bearer <admin-access-token>
Content-Type: application/json

{
  "roleCode": "editor",
  "reason": "Tham gia nhóm biên tập project A1"
}
```

**Không phải cứ có role admin là được gán bất kỳ role nào.** Tối thiểu kiểm tra:

1. Actor xác thực và có principal active ở tenant A.
2. Actor được phép thực hiện **`role:assign`** hoặc action quản trị tương đương trên tenant/target.
3. Role muốn gán thuộc **danh sách actor được phép cấp** (*grantable roles*); không gán role đặc quyền cao hơn qua API giới hạn.
4. Target principal thuộc **đúng tenant A**, đang có trạng thái cho phép gán.
5. Không tự gán role nguy hiểm hoặc vi phạm **separation of duties** theo policy.
6. Role tồn tại, active và phù hợp phạm vi nghiệp vụ.
7. Nếu cần approval, ticket hoặc thời hạn, không bỏ qua workflow.
8. Việc ghi assignment, audit và sự kiện thay đổi entitlement phải nhất quán.

### Ví dụ leo thang đặc quyền qua API

```http
POST /api/tenants/A/members/me/role-assignments

{"roleCode": "tenant_admin"}
```

Nếu backend chỉ kiểm “caller có đăng nhập” rồi insert assignment, mọi user có thể tự trở thành admin. **Đây là lỗ hổng authorization ở chức năng gán role**, dù việc kiểm `tenant_admin` ở các endpoint khác có thể chính xác.

Không cho user tự đặt `grantedBy` hoặc `tenantId` trong body để giả là quản trị viên. Những giá trị này phải xuất phát từ request principal đã được xác thực và dữ liệu server đã kiểm chứng.

## 11. TypeScript: xử lý role assignment an toàn

Ví dụ dùng service/repository giả lập; hàm kiểm quyền và transaction cần được hiện thực trong ứng dụng thực:

```ts
type AssignRoleInput = {
  roleCode: string;
  reason: string;
};

async function assignTenantRole(req: Request, res: Response) {
  const actor = requireAuthenticatedActor(req);
  const tenantId = parseTenantId(req.params.tenantId);
  const targetPrincipalId = parsePrincipalId(req.params.principalId);
  const input: AssignRoleInput = validateAssignRoleInput(req.body);

  const result = await db.transaction(async tx => {
    // Từ session/token đã xác thực, không lấy principal của actor từ body.
    const grantingPrincipal = await tx.principals.findActiveByActor({
      tenantId,
      actorId: actor.id
    });
    if (!grantingPrincipal) throw new ForbiddenError();

    const target = await tx.principals.findOneForUpdate({
      tenantId,
      id: targetPrincipalId
    });
    const role = await tx.roles.findActiveByCode({
      tenantId,
      code: input.roleCode
    });
    if (!target || !role) throw new NotFoundError();
    if (target.status !== "ACTIVE") throw new ForbiddenError();

    // Hai kiểm tra độc lập: có quyền quản trị action, và được cấp role này.
    const canAssign = await policy.can(grantingPrincipal, "role:assign", {
      tenantId,
      targetPrincipalId: target.id,
      roleId: role.id
    });
    const grantable = await roleGrants.canGrant({
      grantingPrincipal,
      target,
      role,
      tenantId
    });
    if (!canAssign || !grantable) throw new ForbiddenError();

    // SoD: không tự nâng quyền và tránh kết hợp role xung đột.
    await separationOfDuties.assertAssignmentAllowed({
      grantingPrincipal,
      target,
      newRole: role,
      tenantId,
      tx
    });

    const assignment = await tx.roleAssignments.activateIdempotently({
      tenantId,
      targetPrincipalId: target.id,
      roleId: role.id,
      grantedByPrincipalId: grantingPrincipal.id
    });

    await tx.principals.incrementEntitlementVersion({
      tenantId, principalId: target.id
    });

    // Audit/outbox nằm trong transaction, không gửi event fire-and-forget.
    await tx.auditEvents.insert({
      eventType: "role_assigned",
      actorId: actor.id,
      grantedByPrincipalId: grantingPrincipal.id,
      targetPrincipalId: target.id,
      roleId: role.id,
      tenantId,
      reason: input.reason
    });
    await tx.outbox.insert({
      eventType: "entitlements_changed",
      tenantId,
      principalId: target.id
    });
    return { roleCode: role.code, status: assignment.status };
  });

  return res.status(200).json(result);
}
```

**Các điểm cần hiện thực cẩn thận:**

- `policy.can` và `roleGrants.canGrant` phải được đánh giá từ **quyền hiện hành** của actor, không tin vai trò tự khai; bản thân `role:assign` không cấp quyền gán mọi role.
- `assertAssignmentAllowed` phải xử lý SoD theo role hiện có và việc nhiều request gán role chạy đồng thời. Chỉ đọc role rồi ghi mà không khóa/serializable phù hợp có thể tạo vi phạm.
- `activateIdempotently` nên xử lý trường hợp assignment đã active hoặc bị thu hồi trước đó theo policy; unique constraint giúp tránh duplicate nhưng chưa giải quyết mọi race condition.
- Việc increment entitlement version trong ví dụ diễn ra kể cả assignment không đổi. Một triển khai tối ưu chỉ tăng version và ghi audit thay đổi khi trạng thái entitlement **thực sự** thay đổi, hoặc ghi riêng event nỗ lực idempotent.
- Một role có quyền nhạy cảm có thể cần approval nhiều người hoặc MFA; PEP không được bỏ qua obligation bắt buộc.
- Event trong outbox cần một dispatcher retry bền vững để invalidation cache và đồng bộ hệ thống ngoài, không giả định transaction database bao gồm queue.

Code trên là **mẫu ý tưởng**, không phải thư viện hoàn chỉnh. Đặc biệt cần thêm kiểm soát chống CSRF nếu endpoint dùng cookie session, chống replay và rate limit phù hợp.

## 12. Thu hồi role và cập nhật quyền hiệu lực

Gán role là bước đầu; lifecycle còn cần **thu hồi**, **hết hạn**, **sửa định nghĩa role** và **xem xét định kỳ**.

Ví dụ:

```http
DELETE /api/tenants/tenant-A/members/tp-A-17/role-assignments/editor
Authorization: Bearer <authorized-manager-token>
```

Quy trình thu hồi:

1. Xác thực actor; resolve principal trong tenant.
2. Kiểm tra action `role:revoke` trên target và role cụ thể.
3. Kiểm tra ràng buộc: không tự thu hồi role cuối cần để giữ vận hành nếu policy có quy trình đặc biệt, không xóa role hệ thống trái thẩm quyền.
4. Cập nhật assignment có điều kiện trong transaction; ghi người thu hồi, lý do, thời điểm.
5. Tăng entitlement version, phát sự kiện invalidation, xử lý session/token/cache theo cam kết.
6. Xác minh quyền hiệu lực không còn được cấp qua **role hoặc nguồn khác** nếu mục tiêu là thu hồi một action cụ thể.

### Thu hồi một role chưa chắc thu hồi được permission

Hoa có cả `viewer` và `editor`, hai role đều chứa `document:read`. Nếu xóa `viewer`, Hoa vẫn có thể đọc qua `editor`. Nếu mục tiêu là “Hoa không được xem tài liệu project A1”, chỉ xóa một role có thể chưa đủ: cần review toàn bộ assignment, ACL, group, ABAC và resource scope liên quan.

**Không được sửa toàn bộ định nghĩa role chung để thu hồi quyền của riêng một user** nếu thay đổi đó sẽ ảnh hưởng hàng trăm người khác. Hãy chọn giữa thu hồi assignment, thay đổi scope/grant đối tượng hoặc điều chỉnh policy theo đúng mục tiêu.

### Role và token/caching

Token có claim `roles=["editor"]` được phát lúc 09:00 có thể còn hạn sau khi quản trị viên thu hồi role lúc 09:02. Nếu PEP chỉ tin claim cũ đến khi token hết hạn, thời điểm thu hồi có hiệu lực bị trì hoãn. Có thể dùng:

- Tra cứu role/membership hiện hành trong store đáng tin.
- Entitlement version/epoch và cơ chế kiểm tra, invalidation cache.
- Short-lived token và chiến lược revoke/session invalidation theo yêu cầu.
- Đánh giá lại quyền tại thời điểm job nền chạy hoặc tải artifact nhạy cảm.

Không có một kỹ thuật phù hợp cho mọi hệ thống. Cần xác định **SLA hiệu lực thu hồi** và kiểm thử bằng request thực tế sau khi gỡ role.

## 13. User có nhiều role: phép hợp, xung đột và SoD

Trong RBAC thuần túy không có hạn chế thêm, quyền ứng viên của user nhiều role thường được lấy bằng **hợp (union)** của permission từng role. Ví dụ:

```text
Roles(Hoa) = {viewer, exporter}
Permissions(viewer) = {document:read}
Permissions(exporter) = {document:export}

CandidatePermissions(Hoa) =
  {document:read, document:export}
```

Tuy nhiên, phép hợp đơn giản có thể nguy hiểm khi hai role có quyền xung đột. Ví dụ người **tạo lệnh thanh toán** không được tự mình **duyệt lệnh thanh toán**:

| Hạn chế SoD | Ví dụ | Cách thực thi |
| --- | --- | --- |
| **Static SoD** | Không được đồng thời giữ `payment_creator` và `payment_approver` | Kiểm tra ngay lúc gán role |
| **Dynamic SoD** | User có thể giữ cả hai role nhưng không kích hoạt đồng thời trong cùng phiên/hoạt động | Kiểm tra tại activation hoặc khi action |
| **Object-level SoD** | Approver không được duyệt chứng từ do chính họ tạo | Kiểm tra `resource.createdBy != subject.id` trong mỗi request |

Trong mô hình RBAC chuẩn, static/dynamic separation of duty là các ràng buộc của RBAC nâng cao; điều kiện tác giả chứng từ là ràng buộc nghiệp vụ theo object/context, cần enforcement riêng.

### Hai request đồng thời

Giả sử hai quản trị viên cùng lúc gán `payment_creator` và `payment_approver` cho Lan. Mỗi request đọc rằng role xung đột chưa tồn tại rồi cả hai insert thành công. Kết quả vi phạm static SoD dù từng handler đã “kiểm tra”.

Để ngăn race condition, có thể dùng transaction serialization, lock theo principal, constraint chuyên biệt hoặc một service cấp role bảo đảm nguyên tử. **SoD không an toàn nếu chỉ là một `SELECT` rồi `INSERT` không có cơ chế đồng thời phù hợp.**

## 14. Quyền quản trị role cũng cần policy RBAC/ABAC

Một số team tạo role `tenant_admin` rồi cho role này thay đổi mọi assignment trong tenant. Cách đó có thể vượt nhu cầu:

- Admin hỗ trợ có thể chỉ được gán `viewer` và `editor`.
- Security admin có thể xử lý `approver` nhưng cần review độc lập để tự cấp role.
- Owner project A1 chỉ được quản lý member/quyền trong A1, không chỉnh role toàn tenant.
- Không ai ở tenant A được thay role thuộc tenant B.

Có thể xây **grantable role matrix**:

| Vai trò người gán | Role được cấp trong cùng tenant | Điều kiện |
| --- | --- | --- |
| `team_lead` | `viewer`, `editor` | Chỉ project mình quản lý |
| `tenant_admin` | `viewer`, `editor`, `exporter` | Có quy trình phê duyệt cho exporter nếu cần |
| `security_admin` | Các role nhạy cảm theo policy | Ghi audit, MFA/approval/SoD |
| `viewer` | Không role nào | Không có quyền quản trị |

Bảng trên là **chính sách minh họa**, không phải quyền mặc định của mọi ứng dụng. Cần xác định `actor–action–targetPrincipal–targetRole–tenant–resourceScope–context` trong quyết định gán role.

### Không tạo đường bypass qua hàng loạt

Nếu hệ thống có API `POST /members/bulk-assign-roles`, import CSV hoặc đồng bộ HR, chúng cũng phải kiểm tra scope và grantable roles; không chỉ bảo vệ endpoint gán một role. Service sync có identity và quyền tối thiểu riêng, còn dữ liệu từ hệ thống ngoài cần được xác minh.

## 15. Role trong session và thực thi tại server

Sau khi xác định principal và role, request vẫn phải được kiểm tra trong đường thực thi:

```mermaid
flowchart TD
    A["HTTP request"] --> B["Authentication: identity hợp lệ"]
    B --> C["Resolve tenant principal active"]
    C --> D["Tải role assignment hiện hành và role activation nếu có"]
    D --> E["Tính candidate permissions"]
    E --> F["Tải resource đúng tenant + thuộc tính object/context"]
    F --> G{"PDP/PEP: đủ permission và policy?"}
    G -- "Không" --> X["DENY; không có tác dụng phụ"]
    G -- "Có" --> H{"Obligation + version/state còn đúng?"}
    H -- "Không" --> X
    H -- "Có" --> I["Thực thi có điều kiện tại server"]
    I --> J["Audit và response"]
```

Một ví dụ service kiểm tra quyền:

```ts
async function updateDocument(req: Request, res: Response) {
  const actor = requireAuthenticatedActor(req);
  const tenantId = parseTenantId(req.params.tenantId);
  const documentId = parseDocumentId(req.params.documentId);
  const input = validateDocumentUpdate(req.body);

  const principal = await tenantPrincipals.resolveActive({
    tenantId,
    actorId: actor.id
  });
  if (!principal) throw new ForbiddenError();

  const permissions = await rbac.getCurrentPermissions({
    tenantId,
    principalId: principal.id
  });
  if (!permissions.has("document:update")) {
    throw new ForbiddenError();
  }

  const document = await documents.findOne({ tenantId, documentId });
  if (!document) throw new NotFoundError();

  // Chính sách theo object/ABAC được kiểm tra riêng, cùng RBAC.
  const allowed = await policy.can(principal, "document:update", document);
  if (!allowed) throw new ForbiddenError();

  const updated = await documents.updateIfCurrent({
    tenantId,
    documentId,
    expectedVersion: document.version,
    expectedState: "DRAFT",
    fields: input
  });
  if (!updated) throw new ConflictError();

  await audit.recordDocumentUpdate({
    actorId: actor.id,
    tenantPrincipalId: principal.id,
    tenantId,
    documentId
  });
  return res.status(200).json({ id: updated.id, version: updated.version });
}
```

Đoạn mã là minh họa. Triển khai thật phải:

- Bảo đảm `policy.can` bao phủ owner/ACL và các điều kiện business; **không chỉ dựa vào quyền action**.
- Với state, owner, role hoặc grant có thể thay đổi trong lúc xử lý, dùng transaction/conditional update và chiến lược tái kiểm tra để chống **TOCTOU**. `expectedVersion`/`expectedState` một mình chưa bảo đảm membership vẫn hợp lệ.
- Thực thi obligations bắt buộc trước khi trả dữ liệu/commit theo hợp đồng.
- Xử lý PDP timeout, dữ liệu role store lỗi hoặc response sai bằng **fail closed**, không mặc định Allow.
- Dùng cùng quy tắc cho API list, search, export, download, GraphQL, worker và task nền.

## 16. Đánh giá và kiểm toán việc gán role

Đội bảo mật cần biết **ai đã cấp role, cho ai, trong tenant nào, vì sao, lúc nào, role chứa những permission nào và khi nào bị thu hồi**. Một event minh họa:

```json
{
  "eventType": "role_assignment_activated",
  "tenantId": "tenant-A",
  "actorPrincipalId": "tp-A-admin-1",
  "targetPrincipalId": "tp-A-17",
  "roleId": "role-A-editor",
  "roleCode": "editor",
  "reasonCode": "PROJECT_MEMBERSHIP_APPROVED",
  "assignmentVersion": 4,
  "policyVersion": "rbac-a-v12",
  "requestId": "req-e94"
}
```

Audit nên có các loại sự kiện:

| Sự kiện | Dùng để làm gì? |
| --- | --- |
| `role_assignment_requested` | Theo dõi yêu cầu gán và người khởi tạo |
| `role_assignment_approved` | Chứng minh đã qua quy trình phê duyệt |
| `role_assignment_activated` | Ghi thời điểm quyền thực sự được cấp |
| `role_assignment_revoked` | Ghi ai thu hồi và nguyên nhân |
| `role_permissions_changed` | Phát hiện thay đổi quyền ảnh hưởng toàn bộ người có role |
| `role_assignment_denied` | Phát hiện thử tự nâng quyền hoặc vượt tenant |
| `entitlements_reconciled` | Theo dõi đồng bộ/invalidation và kiểm tra quyền hiệu lực |

Không log raw access token, cookie, mật khẩu, dữ liệu riêng tư hoặc toàn bộ nội dung tài liệu trong event. Audit phải có quyền truy cập riêng, giữ tính toàn vẹn và thời hạn lưu phù hợp. Nếu ghi audit là nghĩa vụ bắt buộc, phải thiết kế outbox/transaction để không thầm bỏ qua khi storage lỗi.

### Review role theo vòng đời người dùng

Các mốc quan trọng:

1. **Joiner:** tạo principal/membership và gán role tối thiểu theo nhiệm vụ đã phê duyệt.
2. **Mover:** khi chuyển nhóm, gỡ role cũ trước hoặc đồng thời với việc cấp role mới theo policy.
3. **Leaver:** vô hiệu hóa principal/membership và thu hồi credential/grant theo yêu cầu.
4. **Periodic review:** reviewer xác nhận role vẫn cần, có phạm vi phù hợp và không tạo tổ hợp SoD xung đột.
5. **Role definition change:** khi thêm `document:export` vào `editor`, xem xét **tất cả editor đang có** vì quyền hiệu lực của họ tăng lên.

**Role assignment không phải một chứng chỉ được giữ mãi.** Quyền phải được review, cập nhật và thu hồi theo thay đổi nghiệp vụ.

## 17. Những lỗ hổng thường gặp khi gắn user với role

| Lỗ hổng | Tình huống | Cách phòng ngừa |
| --- | --- | --- |
| **Mass assignment** | Client gửi `roles=["admin"]` khi cập nhật profile | Không cho trường role trong endpoint profile tự phục vụ; API gán quyền riêng |
| **BFLA / thiếu quyền quản trị** | Viewer gọi trực tiếp API gán role | Server kiểm `role:assign` và grantable roles |
| **Self privilege escalation** | User gán `tenant_admin` cho chính mình | SoD/self-grant policy, approval độc lập |
| **Cross-tenant assignment** | Admin A gán role cho principal B | Tenant-bound lookup, composite FK, PEP |
| **Stale JWT roles** | Role bị thu hồi nhưng token vẫn mang role cũ | Entitlement freshness, invalidation, expiry |
| **Role name confusion** | `admin` ở tenant A bị dùng ở tenant B | Role có ID/tenant riêng, không lấy role toàn cục |
| **Object-level bypass** | Có `editor` nên sửa tài liệu private của user khác | ACL/owner/state check bên cạnh RBAC |
| **SoD violation** | Một user được gán đồng thời creator/approver | Static/dynamic SoD, concurrency control |
| **Overprivileged template** | `viewer` vô tình chứa `role:assign` sau cập nhật policy | Review PA và kiểm thử role definitions |
| **Role explosion** | Một role được tạo cho mỗi tài liệu, khó audit | Role theo chức năng, ACL/ABAC cho ngoại lệ |
| **Implicit admin fallback** | Không tìm thấy role thì gán `admin` để request chạy | Deny by default; lỗi cấu hình cần xử lý |
| **Inherited permission leak** | Gỡ một role nhưng quyền còn qua role khác | Verify effective permissions và provenance |
| **Confused deputy** | Worker có role cao thay user quyền thấp | Tách initiator/executor, delegated scope |
| **Unprotected bulk sync** | Import role assignment bỏ qua validation | Chính sách nhất quán cho mọi đường ghi |
| **TOCTOU** | Vai trò thay đổi giữa quyết định và commit | Transaction/conditional enforcement theo yêu cầu |
| **Unauthorized role disclosure** | User đọc danh sách role của người khác | Bảo vệ các endpoint list/audit/role assignment |

**Điểm quan trọng:** nhiều lỗi RBAC không nằm trong công thức UA/PA, mà ở **API quản lý assignment**, **nguồn identity**, **phạm vi tenant**, **kiểm tra object** hoặc **độ mới dữ liệu quyền**.

## 18. Ma trận kiểm thử User–Role Assignment

Thiết lập:

- Tenant A: Lan có `editor`, Minh có `viewer`, Hoa có `viewer` và `exporter`, quản trị viên An có `role:assign_limited`.
- Tenant B: Lan chỉ có `viewer`; user B khác không thuộc A.
- Trong A có `doc-A-draft` do Lan sở hữu và `doc-A-private` do Minh sở hữu; B có `doc-B-1`.
- Role `tenant_admin` không nằm trong danh sách An được gán nếu chính sách chỉ cho gán `viewer/editor`.

| Ca kiểm thử | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| Gán role hợp lệ | An gán `editor` cho member A theo grantable roles | Assignment active; audit, version và invalidation chính xác |
| Một user nhiều role | Hoa có `viewer + exporter` | Candidate permission là hợp; không trùng/nhân đôi quyền |
| Một role nhiều user | Lan và user khác cùng có `editor` | Hai assignment độc lập, PA dùng chung |
| Trùng assignment | Gán lại cùng role cho cùng principal | Idempotent hoặc lỗi có kiểm soát; không tạo hai quyền |
| User chưa xác thực | Gọi API gán role không có credential | `401`, không ghi assignment |
| Viewer gán role | Minh gọi trực tiếp `role:assign` | Từ chối, không tạo assignment |
| Admin tự nâng quyền | An gán `tenant_admin` cho chính mình | Từ chối theo self-grant/grantable policy |
| Gán role ngoài grantable | An gán `security_admin` | Từ chối dù An có `role:assign_limited` |
| Role không tồn tại | Gán code role giả | Không tự tạo role admin; response phù hợp |
| Target ngoài tenant | An thay principal ID thành user tenant B | Không gán, không lộ metadata B |
| Role ngoài tenant | An dùng role ID thuộc tenant B | Không gán quyền sai tenant |
| Membership bị suspended | Gán role cho principal tạm khóa | Không kích hoạt quyền trái chính sách |
| Account disabled | User token còn hạn, account đã disable | Không nhận principal có quyền |
| Role disabled | Assignment còn active nhưng role tắt | Không tạo permission hiệu lực |
| Assignment expired | `valid_until` đã qua | Không tính role trong permission hiện hành |
| Role activation giả | Client chọn `activeRole=admin` chưa được gán | Không kích hoạt admin |
| Object sai owner | Lan sửa tài liệu private của Minh | Từ chối dù có `editor` |
| State không hợp lệ | Lan sửa tài liệu `PUBLISHED` | Từ chối dù có `document:update` trong role |
| Tenant switching | Lan gọi update tenant B | Chỉ dùng role B, không dùng `editor` của A |
| Thu hồi role | Xóa `editor` của Lan | Request mới không còn quyền sửa theo SLA thu hồi |
| Quyền còn qua role khác | Gỡ `viewer` của Hoa nhưng giữ `editor` giả định | Quyền đọc còn; báo cáo phản ánh provenance |
| SoD đồng thời | Hai request cùng gán role xung đột | Không tồn tại trạng thái vi phạm SoD |
| Thay PA của role | Thêm `document:export` vào `viewer` | Kiểm thử phát hiện thay đổi quyền hàng loạt; phải có review |
| Cache cross-tenant | Có cache admin A, request tenant B | Không tái sử dụng role A |
| PDP/role store lỗi | Không thể xác minh assignment | Fail closed; không mặc định Permit |
| Bulk assignment | Import CSV chứa role/admin ngoài scope | Từ chối các mục trái quyền, không bỏ qua policy |
| Audit | Gán, thu hồi, từ chối, thay role definition | Có actor/target/tenant/role/event đúng và không chứa token |

### Bất biến có thể kiểm thử tự động

```text
Invariant 1:
  AssignedRole(user, role, tenant-A)
  không kéo theo AssignedRole(user, role, tenant-B).

Invariant 2:
  User/tenantPrincipal không active
  => không có role hiệu lực trong tenant ấy.

Invariant 3:
  Permission không thuộc các role active
  => không thể ALLOW chỉ dựa trên RBAC.

Invariant 4:
  Có permission ở role nhưng object/tenant/context trái policy
  => request vẫn DENY.

Invariant 5:
  Actor không có quyền cấp role đang yêu cầu
  => số assignment active không tăng vì request đó.
```

Đừng chỉ kiểm HTTP `200`/`403`: cần assert cả **bảng assignment, tập permission hiệu lực, dữ liệu tài nguyên, event outbox, cache và audit**. Một API trả `403` sau khi đã insert assignment là vẫn có lỗ hổng. Cũng nên kiểm tra worker, GraphQL resolver, endpoint bulk/import và các đường sync từ bên ngoài.

## 19. Checklist thiết kế User gắn với role

- Có phân biệt user/account, principal, tenant principal, role và permission không?
- Quan hệ **UA** và **PA** được thiết kế nhiều-nhiều với ràng buộc khóa rõ ràng chưa?
- Assignment, role và principal có cùng tenant, status và thời hạn hợp lệ không?
- User có nhiều role thì quyền được hợp đúng, role activation chỉ là tập con assignment không?
- Role được đặt tên theo trách nhiệm nghiệp vụ, không quá rộng và không tạo role explosion không?
- API gán/thu hồi role có PEP ở server và kiểm **grantable roles**, self-grant, SoD, target scope không?
- Role ID và tenant ID được lấy từ dữ liệu đáng tin, không dựa vào body tự khai không?
- Thay permission của role có được review vì ảnh hưởng nhiều user cùng lúc không?
- Quyền RBAC có được kết hợp với owner/ACL, tenant và ABAC/state tại mỗi request cần bảo vệ không?
- Thu hồi role có xử lý token/session/cache/worker theo yêu cầu hiệu lực không?
- Ghi DB và audit/outbox có transaction hoặc cơ chế bền vững và chống race condition không?
- Đã kiểm thử IDOR, cross-tenant, privilege escalation, SoD, stale role và đường quản trị bulk chưa?

## Tổng kết

**User gắn với role** là mắt xích đầu tiên của RBAC: quan hệ **User–Role Assignment (UA)** xác định principal nào mang role, còn **Permission–Role Assignment (PA)** xác định role bao gồm những permission gì. Một user có thể có nhiều role; một role có thể được dùng bởi nhiều user. Để áp dụng trong hệ thống thực, assignment phải gắn đúng **tenant principal**, còn hiệu lực và được quản lý bằng quy trình cấp/thu hồi có kiểm soát. Cuối cùng, việc user có role không thay thế authorization theo **subject – action – resource – context**: PEP vẫn phải kiểm **tenant, object, ABAC và policy** ngay tại server. Kết hợp đúng UA/PA, least privilege, SoD, quản lý vòng đời, audit và kiểm thử sẽ tạo nền tảng RBAC dễ quản trị mà không vô tình mở rộng đặc quyền.
