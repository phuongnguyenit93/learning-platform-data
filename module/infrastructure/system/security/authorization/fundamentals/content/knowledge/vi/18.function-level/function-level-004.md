# Role cần cho function — Xác định vai trò được phép gọi từng chức năng

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **function-level authorization** và xác định **role/permission cần có để thực hiện một function nghiệp vụ**; phân biệt với xác thực người dùng và phân quyền trên từng object.
2. Xây dựng ma trận **function → action/permission → role → phạm vi** theo nguyên tắc **least privilege**, không dùng role rộng hoặc chỉ kiểm tra giao diện.
3. Enforce quyền tại server khi gọi REST, GraphQL, gRPC, job nền hoặc service nội bộ; nhận diện **Broken Function Level Authorization (BFLA)**.
4. Kết hợp yêu cầu về role với **tenant, owner, trạng thái, hạn mức và separation of duties (SoD)**, không coi role là điều kiện duy nhất để trả Permit.
5. Viết code minh họa, câu truy vấn có kiểm soát và test chứng minh **không có action trái quyền** khi thiếu role hợp lệ, khi policy/PIP lỗi hoặc dữ liệu thay đổi đồng thời.

## 1. “Role cần cho function” nghĩa là gì?

Một **function** trong bài này là **chức năng nghiệp vụ được hệ thống cung cấp**, chẳng hạn xem tài liệu, sửa nội dung, phê duyệt thanh toán, mời thành viên hay cấp role. Nó có thể được gọi qua HTTP endpoint, GraphQL mutation, gRPC method, command handler hoặc tác vụ nền.

**Role cần cho function** mô tả **nhóm vai trò có khả năng được cấp permission để yêu cầu thực hiện chức năng ấy**. Đây là một phần của quyết định authorization, nhưng **không phải toàn bộ quyết định**.

Ví dụ trong SaaS nhiều tenant:

- `viewer` được phép yêu cầu `document.read`.
- `editor` được phép yêu cầu `document.read` và `document.update`.
- `approver` được phép yêu cầu `document.read` và `document.approve`.
- `tenant_admin` được phép yêu cầu `membership.invite` và `membership.grantRole` trong tenant được quản lý.

Role `editor` tại `T-A` **không tự cho sửa mọi tài liệu**. Nếu rule chỉ cho sửa tài liệu do mình sở hữu và đang `draft`, còn phải xác minh **owner, tenant và status**. Một user có thể vừa là editor tại `T-A`, vừa là viewer tại `T-B`; hai assignment không được trộn thành role toàn hệ thống.

### Authentication, function-level và object-level là ba lớp khác nhau

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Authentication** | Ai đang gọi request? | Session hợp lệ xác nhận actor là Minh |
| **Function-level authorization** | Actor có quyền yêu cầu function này không? | Role `editor` có permission `document.update` |
| **Object-level authorization** | Actor có quyền làm action đó trên object này không? | Minh là owner tài liệu `D-1` cùng tenant |
| **Context/ABAC** | Điều kiện nghiệp vụ hiện tại có cho phép không? | Tài liệu còn `draft`, step-up đạt |
| **Enforcement** | Có thực sự chặn thao tác không được phép? | API không chạy UPDATE khi không có Permit cuối |

Một API có thể kiểm tra đúng function-level nhưng vẫn mắc **BOLA/IDOR** nếu không kiểm tra object. Ngược lại, owner tài liệu vẫn không được gọi function `document.delete` nếu role của họ không có permission xóa.

### Tập trung vào action nghiệp vụ, không vào tên màn hình

~~~text
UI: "Quản lý tài liệu"  -> không phải một permission đủ rõ.

Actions:
  document.read
  document.updateContent
  document.approve
  document.delete
  document.share
  document.transferOwnership
  document.export

Mỗi action có thể yêu cầu role, scope và policy riêng.
~~~

Hai route cùng dùng HTTP `POST` có thể là hai chức năng rất khác nhau. Không nên quyết định role chỉ từ HTTP method hoặc việc nút có hiển thị trên UI.

## 2. BFLA — Khi function không được bảo vệ đúng

**Broken Function Level Authorization (BFLA)** xảy ra khi actor có thể gọi một chức năng vượt quyền của mình do API/service **thiếu hoặc thực thi sai kiểm tra authorization cấp function**.

Ví dụ ứng dụng có:

~~~text
GET    /documents/D-1              -> document.read
PATCH  /documents/D-1              -> document.updateContent
POST   /documents/D-1/approve      -> document.approve
POST   /tenants/T-A/members/invite  -> membership.invite
POST   /tenants/T-A/roles/grant     -> membership.grantRole
~~~

Một user có role `viewer` truy cập được endpoint `POST /documents/D-1/approve` do server chỉ kiểm tra `isAuthenticated`, hoặc vì middleware “mọi thành viên tenant đều được vào `/documents`”. Đó là một lỗi **function-level**: actor đã đi qua một function mà role/permission của họ không cho phép.

~~~ts
// SAI: đăng nhập không chứng minh quyền phê duyệt.
async function approveDocumentVulnerable(request: Request) {
  await requireAuthenticatedActor(request);
  return documentService.approve(request);
}
~~~

### Những đường tấn công thường gặp

| Tình huống | Lỗ hổng chính |
| --- | --- |
| Viewer gọi thẳng API approve | Không kiểm tra permission của function |
| API ẩn nút “Delete” nhưng server không chặn DELETE | Tin quyền ở UI/client |
| Endpoint admin được bảo vệ bằng prefix URL nhưng gRPC tương ứng bỏ check | Enforcement không đồng nhất giữa các đường vào |
| User sửa `role=admin` trong JSON rồi gọi function quản trị | Tin thuộc tính quyền do client tự khai |
| Role editor được dùng thay permission `document.share` | Cho rằng một role bao hàm các action không được đặc tả |
| API gọi service account có quyền cao để thực hiện mọi yêu cầu | *Confused deputy*: quyền kỹ thuật bị dùng thay quyền nghiệp vụ |
| Thêm endpoint mới không có policy và mặc định Allow | Vi phạm deny by default |
| Cùng tên role ở tenant khác nhưng handler không kiểm tenant | Role assignment sai phạm vi |

**BFLA và BOLA có thể xảy ra đồng thời.** Chẳng hạn một editor được gọi function update nhưng lại sửa được tài liệu người khác do không kiểm ownership. Kiểm thử phải bao phủ cả **cấp function** và **cấp object**.

## 3. Bắt đầu bằng danh mục function và permission

Đừng tạo role mới trước khi biết **function nào cần bảo vệ**, hệ quả của nó là gì và permission nào đại diện cho hành động đó.

Giả sử ứng dụng quản lý chứng từ, quy trình duyệt và thành viên tenant có các chức năng:

| Function nghiệp vụ | Permission/action chuẩn | Vai trò có thể có permission | Đối tượng và ràng buộc thêm |
| --- | --- | --- | --- |
| Xem tài liệu | `document.read` | viewer, editor, approver | Đúng tenant; chính sách visibility/classification |
| Sửa nội dung | `document.updateContent` | editor | Owner hoặc project grant, tài liệu draft |
| Duyệt tài liệu | `document.approve` | approver | Pending, không tự duyệt, đúng tenant |
| Xóa tài liệu | `document.delete` | role delete riêng nếu cần | Retention, legal hold, owner/approval |
| Chia sẻ tài liệu | `document.share` | role được ủy quyền share | Người nhận, scope grant, audit |
| Chuyển owner | `document.transferOwnership` | role transfer riêng | Owner mới hợp lệ, state, audit |
| Tải tệp | `attachment.download` | role có quyền tải riêng | File và tài liệu cha được phép |
| Xuất tập dữ liệu | `report.export` | role được phép export | Tập resource, chính sách thiết bị/step-up |
| Mời thành viên | `membership.invite` | tenant_admin | Tenant đang quản lý, địa chỉ đích hợp lệ |
| Gán role | `membership.grantRole` | tenant_admin có ủy quyền | Role được phép gán, đúng tenant, SoD |
| Thay đổi policy | `policy.publish` | policy_admin được duyệt | Review, version, approval, audit |

Danh sách role chỉ là **gợi ý của sản phẩm ví dụ**. Trong thực tế, một role có thể mang permission khác; mô hình phải được thống nhất bởi owner nghiệp vụ và bảo mật. Quan trọng là **không tự suy ra một permission từ tên role**, ví dụ “admin” không mặc nhiên được bỏ qua mọi ràng buộc.

### Quy trình xác định yêu cầu role cho một function

1. **Đặt tên action:** `document.approve` khác `document.updateContent`.
2. **Mô tả hậu quả:** approval làm thay đổi trạng thái, có thể kích hoạt thông báo hoặc thanh toán.
3. **Xác định role được phép yêu cầu:** chỉ `approver` hay có role khác được ủy quyền?
4. **Đặt scope:** tenant, project, resource, đơn vị hoặc thời hạn của assignment.
5. **Xác định điều kiện bổ sung:** trạng thái pending, hạn mức, người tạo khác người duyệt, step-up.
6. **Xác định điểm thực thi:** HTTP, GraphQL, command handler, worker và cả repository.
7. **Định nghĩa kết quả khi không đủ căn cứ:** không có explicit allow ⇒ không thực thi.
8. **Lập test:** cả role được phép nhưng resource/context không đủ và role không có permission.

## 4. Role, permission và assignment không phải cùng một thứ

Một thiết kế linh hoạt thường tách:

~~~mermaid
flowchart LR
    U["User / Subject"] -->|assignment theo tenant| R["Role"]
    R -->|mapping| P["Permission"]
    P -->|bảo vệ| F["Function/action"]
    O["Resource owner, state, tenant"] --> D["PDP / Policy"]
    C["Context, step-up, limits"] --> D
    U --> D
    F --> D
    D --> E["PEP / Server enforcement"]
~~~

**Role definition** (ví dụ `approver`) là tên của nhóm nhiệm vụ. **Role-permission mapping** nói role ấy có permission `document.approve`. **Role assignment** là bản ghi “Minh giữ role approver tại tenant T-A từ ngày...”. **Policy** quyết định chính xác khi nào function approve có thể thực thi.

Từ đó:

- Có permission `document.approve` trong role **không có nghĩa** được duyệt mọi tài liệu.
- Là owner `D-1` **không có nghĩa** có permission `document.approve`.
- Có role approver tại `T-A` **không có nghĩa** có role tại `T-B`.
- Một role được gán nhưng **suspended/expired** không được xem là có hiệu lực.

### Scope và role assignment

~~~text
User Minh:
  tenant T-A: editor
  tenant T-B: viewer

Function document.updateContent trên tài liệu D-3 thuộc T-B:
  Không Permit chỉ vì Minh là editor ở T-A.

Function document.read trên D-3:
  Có thể Permit nếu viewer tại T-B và policy resource/context đều đạt.
~~~

**Tenant phải lấy từ resource hoặc target nghiệp vụ được server xác minh.** Không dùng `tenantId` từ JSON body làm căn cứ để tìm role, vì client có thể đổi giá trị để đánh lừa PEP.

## 5. Role tối thiểu và phân tách nhiệm vụ

Một số function có tác động lớn, ví dụ `membership.grantRole`, `document.approve` và `policy.publish`. Chúng không nên tự động nằm trong role `editor` hoặc wildcard `manage_all`.

### Least privilege

**Least privilege** là chỉ cấp những permission cần thiết cho nhiệm vụ. Với `editor`, quyền sửa nội dung không tự bao gồm xóa, chuyển owner, mời thành viên hay export.

| Role | Permission định nghĩa trong ví dụ | Không tự có |
| --- | --- | --- |
| `viewer` | `document.read` | update, approve, share, delete |
| `editor` | `document.read`, `document.updateContent` | approve, transferOwnership, role.grant |
| `approver` | `document.read`, `document.approve` | updateContent, role.grant |
| `tenant_admin` | `membership.invite`, `membership.grantRole` | Duyệt tài liệu, đọc dữ liệu restricted |

Một vai trò quản trị thành viên **không mặc nhiên là chủ sở hữu mọi tài liệu**. Phân biệt người quản lý tenant với người phê duyệt nghiệp vụ.

### Separation of duties (SoD)

Với function `document.approve`, policy có thể yêu cầu:

~~~text
role grants document.approve
AND document.status == pending
AND document.createdBy != subject.id
AND activeMembership(subject, document.tenantId)
~~~

Điều kiện `createdBy != subject.id` là **dynamic SoD**: một người có permission duyệt nhưng **không được duyệt giao dịch mình tạo**.

**Static SoD** có thể cấm gán cùng lúc hai role xung đột trong cùng phạm vi, ví dụ người lập bảng lương và người kiểm tra bảng lương. Cần review cả role hierarchy để tránh một role con kế thừa permission phá vỡ SoD.

### Role hierarchy, multi-role và deny

Nếu `editor` kế thừa `viewer` thì có thể có thêm `document.read`, nhưng `approver` không nhất thiết kế thừa `editor`. Khi user có nhiều role, policy phải xác định cách tính permission hiệu lực và các ràng buộc cấm.

**Đừng dùng “user có ít nhất một role hợp lệ” để bỏ qua các constraint bắt buộc**. Một Permit RBAC không được ghi đè Deny của tenant isolation, SoD, legal hold hoặc policy hạn mức. Thuật toán kết hợp policy (*deny-overrides, first-applicable*...) phải được mô tả và kiểm thử theo engine đang dùng.

## 6. Chuỗi thực thi: từ route tới function-level decision

~~~mermaid
sequenceDiagram
    participant C as Client
    participant E as API / PEP
    participant I as Membership PIP
    participant R as Resource DB
    participant D as PDP
    C->>E: POST /documents/D-1/approve
    E->>E: Authenticate actor, map action=document.approve
    E->>R: Load D-1 và tenant thật
    R-->>E: tenant, creator, status, version
    E->>I: Load roles của actor tại tenant document
    I-->>E: Role assignments còn hiệu lực
    E->>D: subject + action + resource + context
    D-->>E: Permit / Deny / NotApplicable / Indeterminate
    alt Permit cuối cùng, obligations được đáp ứng
        E->>R: Update trạng thái có điều kiện trong transaction
        R-->>E: Success hoặc conflict
        E-->>C: Kết quả nghiệp vụ
    else Không có Permit hợp lệ
        E-->>C: Không thực thi function
    end
~~~

### Trách nhiệm từng bước

| Bước | Thiết kế cần có |
| --- | --- |
| **Authenticate actor** | Token/session được xác minh; không tin ID do request tự khai |
| **Map action** | Server xác định permission chuẩn từ route/command; không lấy từ body |
| **Load resource** | Resolve ID, owner, tenant, status, hạn mức từ nguồn tin cậy |
| **Load role assignments** | Theo đúng tenant/scope và trạng thái active/expiry |
| **Evaluate final policy** | RBAC + object-level + context + SoD + explicit deny |
| **Enforce** | Không thực thi trừ khi Permit cuối cùng đáng tin và obligations đạt |
| **Execute** | Trạng thái/version/tenant/role còn được bảo vệ ở thời điểm ghi |
| **Audit** | Tách quyết định authorization và kết quả thực thi |

Điểm kiểm tra quyền phải nằm **trước side effect** như update database, gửi webhook, tạo job hoặc phát signed URL.

## 7. SQL: cấu trúc role–permission và assignment theo tenant

Ví dụ lược đồ đơn giản cho một ứng dụng có role definition dùng chung:

~~~sql
CREATE TABLE roles (
    role_id TEXT PRIMARY KEY,
    description TEXT NOT NULL
);

CREATE TABLE permissions (
    permission_id TEXT PRIMARY KEY,
    description TEXT NOT NULL
);

CREATE TABLE role_permissions (
    role_id TEXT NOT NULL REFERENCES roles(role_id),
    permission_id TEXT NOT NULL REFERENCES permissions(permission_id),
    PRIMARY KEY (role_id, permission_id)
);

CREATE TABLE tenant_memberships (
    user_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('active', 'suspended')),
    PRIMARY KEY (user_id, tenant_id)
);

CREATE TABLE tenant_role_assignments (
    user_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    role_id TEXT NOT NULL REFERENCES roles(role_id),
    expires_at TIMESTAMP NULL,
    PRIMARY KEY (user_id, tenant_id, role_id),
    FOREIGN KEY (user_id, tenant_id)
        REFERENCES tenant_memberships(user_id, tenant_id)
);
~~~

Lược đồ là **mô hình minh họa**, chưa gồm constraint về role custom per tenant, lịch sử grant/revoke, audit và giao dịch. Việc sửa `role_permissions` và `tenant_role_assignments` phải qua policy quản trị quyền riêng; một user không được trực tiếp chèn row gán mình thành `tenant_admin`.

### Kiểm tra điều kiện role cho một function

~~~sql
SELECT 1
FROM tenant_memberships AS m
JOIN tenant_role_assignments AS a
  ON a.user_id = m.user_id
 AND a.tenant_id = m.tenant_id
JOIN role_permissions AS rp
  ON rp.role_id = a.role_id
WHERE m.user_id = :authenticated_actor_id
  AND m.tenant_id = :verified_resource_tenant_id
  AND m.status = 'active'
  AND (a.expires_at IS NULL OR a.expires_at > CURRENT_TIMESTAMP)
  AND rp.permission_id = :canonical_permission_id
LIMIT 1;
~~~

Kết quả tồn tại row **chỉ chứng minh role-level permission trong tenant**. Với function `document.approve` còn phải kiểm tra trạng thái pending, creator, role SoD và resource thật. Với `membership.grantRole` phải kiểm role được phép cấp, người nhận và phạm vi ủy quyền.

### Vì sao không dùng role toàn cục?

~~~sql
-- SAI VỀ PHẠM VI nếu chỉ hỏi user có role ở bất kỳ tenant nào:
SELECT 1
FROM tenant_role_assignments
WHERE user_id = :actor_id
  AND role_id = 'approver';
~~~

Truy vấn trên có thể trả đúng vì user là approver tại `T-A`, trong khi resource thuộc `T-B`. Cần ràng buộc **tenant được xác minh từ resource** và membership active/permission.

## 8. TypeScript: ánh xạ function thành action và kiểm RBAC

Đoạn code dưới đây minh họa **một policy đơn giản tại server**. Các role được định nghĩa chung, nhưng assignment gắn tenant; quyền cập nhật/duyệt còn phụ thuộc thuộc tính object.

~~~ts
type Role = "viewer" | "editor" | "approver" | "tenant_admin";

type FunctionAction =
  | "document.read"
  | "document.updateContent"
  | "document.approve"
  | "membership.invite"
  | "membership.grantRole";

type Subject = { id: string; authenticated: boolean };

type Membership = {
  userId: string;
  tenantId: string;
  status: "active" | "suspended";
  roles: readonly Role[];
  expiresAtMs: number | null;
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  createdBy: string;
  status: "draft" | "pending" | "approved";
  version: number;
};

type Decision =
  | { effect: "Permit"; ruleId: string }
  | { effect: "Deny"; reasonCode: string };

const ROLE_ACTIONS: Readonly<Record<Role, readonly FunctionAction[]>> = {
  viewer: ["document.read"],
  editor: ["document.read", "document.updateContent"],
  approver: ["document.read", "document.approve"],
  tenant_admin: ["membership.invite", "membership.grantRole"]
};

function roleHasFunctionPermission(
  membership: Membership,
  action: FunctionAction
): boolean {
  return membership.roles.some(role =>
    ROLE_ACTIONS[role]?.includes(action) === true
  );
}

function isActiveInTenant(
  actor: Subject,
  membership: Membership | null,
  tenantId: string,
  nowMs: number
): membership is Membership {
  return actor.authenticated &&
    membership !== null &&
    membership.userId === actor.id &&
    membership.tenantId === tenantId &&
    membership.status === "active" &&
    (membership.expiresAtMs === null ||
      membership.expiresAtMs > nowMs);
}

function decideDocumentFunction(input: {
  actor: Subject;
  action: string;
  document: Document;
  membership: Membership | null;
  nowMs: number;
}): Decision {
  const { actor, action, document, membership, nowMs } = input;
  const deny = (reasonCode: string): Decision => ({
    effect: "Deny", reasonCode
  });

  if (!isActiveInTenant(actor, membership, document.tenantId, nowMs)) {
    return deny("INVALID_TENANT_MEMBERSHIP");
  }

  // Chỉ cho phép action do function document hỗ trợ.
  if (action !== "document.read" &&
      action !== "document.updateContent" &&
      action !== "document.approve") {
    return deny("UNSUPPORTED_FUNCTION");
  }

  if (!roleHasFunctionPermission(membership, action)) {
    return deny("MISSING_FUNCTION_PERMISSION");
  }

  // Ví dụ quyền đọc nội dung normal; trong hệ thống có restricted
  // phải bổ sung classification/field-level constraints.
  if (action === "document.read") {
    return { effect: "Permit", ruleId: "read-in-tenant.v1" };
  }

  if (action === "document.updateContent") {
    if (document.ownerId !== actor.id) {
      return deny("NOT_DOCUMENT_OWNER");
    }
    if (document.status !== "draft") {
      return deny("NOT_DRAFT");
    }
    return { effect: "Permit", ruleId: "editor-update-owned-draft.v1" };
  }

  if (action === "document.approve") {
    if (document.status !== "pending") {
      return deny("NOT_PENDING");
    }
    if (document.createdBy === actor.id) {
      return deny("SELF_APPROVAL_FORBIDDEN");
    }
    return { effect: "Permit", ruleId: "approver-not-creator.v1" };
  }

  return deny("NO_EXPLICIT_ALLOW");
}
~~~

**Giới hạn của ví dụ:** role và document phải được nạp từ nguồn tin cậy và validate kiểu runtime; TypeScript không xác minh chữ ký token hoặc tính toàn vẹn của JSON. Không dùng trường `roles` do browser tự gửi. Rule đọc minh họa giả định mọi document trong ví dụ đều có thể được đọc nếu actor có permission; khi dữ liệu restricted/field-level tồn tại, cần thêm các điều kiện đó trước khi Permit.

### Không lấy action/role từ body để cho phép

~~~json
{
  "documentId": "D-1",
  "action": "document.read",
  "role": "tenant_admin",
  "status": "pending"
}
~~~

Body này có thể bị chỉnh. Server phải xác định action là `document.approve` từ route `POST /documents/:id/approve`, lấy actor từ authentication, document từ repository và role từ membership/PIP. Các trường trong request chỉ là **dữ liệu cần kiểm tra**, không phải bằng chứng cấp quyền.

## 9. Handler server-side cho function duyệt tài liệu

Một function duyệt có thể đổi trạng thái, phát thông báo hoặc kích hoạt quy trình khác. Kiểm tra role tại UI là không đủ; server handler phải dùng chính sách cuối cùng:

~~~ts
async function approveDocument(request: Request, documentId: string) {
  // auth/db/audit/response là API minh họa.
  const actor = await requireAuthenticatedSubject(request);

  let doc: Document | null;
  let membership: Membership | null;
  try {
    doc = await db.findDocument(documentId);
    if (!doc) return notFound();
    membership = await db.findTenantMembershipWithRoles(
      actor.id, doc.tenantId
    );
  } catch {
    // PIP hoặc DB lỗi không đồng nghĩa Permit.
    return serviceUnavailable();
  }

  const decision = decideDocumentFunction({
    actor: { id: actor.id, authenticated: true },
    action: "document.approve",
    document: doc,
    membership,
    nowMs: Date.now()
  });

  if (decision.effect !== "Permit") {
    await auditDeniedFunction(actor.id, "document.approve", doc.id);
    return forbidden();
  }

  // Ghi điều kiện + audit + outbox trong transaction khi cần.
  try {
    return await db.transaction(async tx => {
      const updated = await tx.approvePendingIfAuthorized({
        documentId: doc.id,
        verifiedTenantId: doc.tenantId,
        actorId: actor.id,
        expectedVersion: doc.version
      });

      if (!updated) return conflict();

      await tx.insertAudit({
        actorId: actor.id,
        action: "document.approve",
        resourceId: doc.id,
        tenantId: doc.tenantId,
        decision: "Permit",
        execution: "Succeeded"
      });
      await tx.insertOutbox({
        eventType: "document.approved",
        documentId: doc.id,
        tenantId: doc.tenantId
      });
      return ok({ id: doc.id, status: updated.status });
    });
  } catch {
    return serviceUnavailable();
  }
}
~~~

Handler là **pseudocode TypeScript có cấu trúc**, không chạy độc lập khi chưa có repository và framework. `approvePendingIfAuthorized` phải bảo vệ **tenant, role/permission còn hiệu lực, trạng thái pending, creator khác actor và version** theo cơ chế nhất quán đã chọn. Chỉ kiểm tra tại handler rồi gọi SQL UPDATE không điều kiện có thể tạo **TOCTOU**.

Nếu audit là obligation bắt buộc, cần bảo đảm nó được ghi nguyên tử trước khi commit thành công hoặc dùng cơ chế nhất quán tương đương. Nếu transaction đã commit nhưng response bị mất, không thể suy từ `503` rằng function chưa chạy; với các action quan trọng, cần đối chiếu và idempotency.

### SQL minh họa cho cập nhật có điều kiện

~~~sql
UPDATE documents AS d
SET status = 'approved',
    version = version + 1
WHERE d.id = :document_id
  AND d.tenant_id = :verified_tenant_id
  AND d.status = 'pending'
  AND d.created_by <> :authenticated_actor_id
  AND d.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    JOIN tenant_role_assignments AS a
      ON a.user_id = m.user_id AND a.tenant_id = m.tenant_id
    JOIN role_permissions AS rp
      ON rp.role_id = a.role_id
    WHERE m.user_id = :authenticated_actor_id
      AND m.tenant_id = d.tenant_id
      AND m.status = 'active'
      AND (a.expires_at IS NULL OR a.expires_at > CURRENT_TIMESTAMP)
      AND rp.permission_id = 'document.approve'
  )
RETURNING d.id, d.status, d.version;
~~~

Nếu 0 hàng được cập nhật, PEP **không được báo đã phê duyệt thành công**. Câu lệnh là minh họa: với concurrent role revocation hoặc policy ngoài database, cần transaction/isolation, lock hoặc versioning phù hợp. Nếu còn yêu cầu hạn mức, step-up hay legal hold, chúng phải được enforce trong policy và điểm ghi theo mô hình nhất quán tương ứng.

## 10. Function admin: quyền vào chức năng khác quyền cấp mọi role

Function `membership.grantRole` đặc biệt nhạy cảm vì **nó thay đổi quyền của người khác**. Một role `tenant_admin` có permission `membership.grantRole` vẫn không được mặc nhiên:

- cấp role trong tenant khác;
- cấp role `superadmin` hoặc `policy_admin`;
- tự gán thêm quyền vượt phạm vi ủy quyền;
- cấp quyền cho tài khoản đã bị khóa hoặc không thuộc tenant nếu policy cấm;
- thay thế bước phê duyệt cho role nhạy cảm.

### Policy cấp role có giới hạn

~~~text
PERMIT membership.grantRole WHEN
  authenticated(actor)
  AND activeTenantAdminAssignment(actor, targetTenant)
  AND roleGrants(actor, targetTenant, membership.grantRole)
  AND targetUser hợp lệ trong targetTenant
  AND requestedRole nằm trong tập grantableRoles(actor, targetTenant)
  AND requestedRole không vi phạm SoD
  AND approval/step-up đạt nếu role nhạy cảm

OTHERWISE: không thực thi.
~~~

**Đừng dùng “admin là ngoại lệ không cần policy”.** Nếu cần break-glass, phải có quy tắc riêng về người được cấp, thời hạn, lý do, phê duyệt và audit.

### Chặn role self-escalation

Khi API nhận JSON:

~~~json
{
  "targetUserId": "user-minh",
  "tenantId": "T-A",
  "roleId": "tenant_admin"
}
~~~

PEP phải lấy actor từ session, xác định tenant và subject đích theo dữ liệu đáng tin, kiểm tra role được phép gán và chỉ gọi repository sau Permit. Không tin `roleId` chỉ vì ID nằm trong danh mục vai trò: **role tồn tại** không có nghĩa **actor được phép cấp role đó**.

## 11. Function nội bộ, service account và background job

Một service có thể có account kỹ thuật có quyền đọc/ghi database rộng để xử lý tác vụ. Điều đó **không làm mọi người dùng gọi service đều có quyền tương ứng**.

### Mô hình confused deputy

~~~text
1. User viewer gọi API "export toàn bộ tài liệu".
2. API giao job cho service account có quyền database toàn hệ thống.
3. Worker xuất mọi tài liệu vì không giữ scope của actor.
4. User nhận file dữ liệu ngoài quyền.

Nguyên nhân: đặc quyền kỹ thuật của worker bị dùng
thay cho authorization của người yêu cầu.
~~~

Biện pháp:

1. API kiểm tra `report.export` cho actor và phạm vi tenant/resource trước khi nhận job.
2. Job lưu actor/effective subject, action, tenant, scope resource và phiên bản policy cần thiết.
3. Worker dùng policy/điều kiện database phù hợp để xử lý **chỉ** phần dữ liệu được phép.
4. Khi quyền bị thu hồi hoặc resource đổi trạng thái, áp quy tắc tái đánh giá đã định.
5. Tải file kết quả qua action riêng (ví dụ `export.download`) và kiểm tra người tải.

Một quyết định Permit cho function **create export job** không tự mở quyền **download** hay quyền xuất mọi resource sau đó.

### GraphQL và gRPC không được đi vòng

Nếu REST có middleware `requirePermission("document.approve")`, còn GraphQL mutation `approveDocument` gọi trực tiếp service mà bỏ policy, user vẫn có thể bypass. Nên enforce ở **command/service boundary dùng chung** hoặc bảo đảm tất cả entry point đều gọi PEP tương đương. Gateway có thể kiểm tra sơ bộ, nhưng service vẫn cần bảo vệ object/context và các caller nội bộ.

### Batch/bulk function

Với `document.bulkApprove`, không được lấy một Permit của tài liệu đầu tiên rồi áp cho cả batch. Có thể chọn:

| Chiến lược | Hợp đồng bảo mật |
| --- | --- |
| **All-or-nothing** | Mỗi phần tử phải có permission và đạt điều kiện object/SoD; nếu bất kỳ phần tử nào không hợp lệ thì không commit |
| **Partial success** | Kiểm tra từng phần tử và chỉ commit phần hợp lệ; không tiết lộ tên/ID của object không có quyền đọc |

Role requirement cho function bulk chỉ là một lớp; **mỗi resource trong tập** vẫn có thể cần quyết định object-level riêng.

## 12. Deny by default và fail closed ở function level

Một hệ thống cần xử lý rõ các trạng thái:

| Kết quả PDP | Nghĩa | Hành vi PEP |
| --- | --- | --- |
| **Permit** | Policy cuối cùng cho phép với đúng request | Có thể thực thi sau khi kiểm tra binding, freshness và obligations |
| **Deny** | Policy chủ động từ chối | Không chạy function |
| **NotApplicable** | Chưa có rule/permission phù hợp | Không chạy function nếu không có Permit cuối cùng |
| **Indeterminate** | Lỗi đánh giá/thiếu dữ liệu | Không chạy, ghi lỗi |
| **Timeout/invalid response** | Chưa có kết quả đáng tin | Không chạy, xử lý tạm thời theo hợp đồng |

Không dùng logic:

~~~ts
// SAI: lỗi policy biến thành cho phép.
try {
  return await pdp.check(request);
} catch {
  return true;
}
~~~

Một PEP an toàn phải **chỉ thực thi khi có Permit hợp lệ**. Quyết định phải khớp subject, action, resource, tenant, context và độ mới đã thiết kế; không được dùng một Permit của `document.read` cho `document.approve`.

### Khi function mới được bổ sung

Nếu team tạo `document.archive` mà permission catalog và policy chưa có action này, **mặc định Deny**. Sau review, mới thêm ID, mapping role, điều kiện resource và test. Không nên tự động kế thừa quyền `document.updateContent` vì “archive cũng là update”.

### HTTP phản hồi không phản ánh toàn bộ bảo mật

| Tình huống | Phản hồi tham khảo | Quan sát thực tế |
| --- | --- | --- |
| Chưa xác thực | `401` | Không thực thi |
| Thiếu permission function | `403` | Không thay đổi dữ liệu |
| Resource bị che sự tồn tại | `404` | Không lộ thông tin về object |
| PDP/PIP unavailable | `503` | Không thực thi khi không có Permit |
| Permit nhưng version/status đổi | `409` | Không commit trái điều kiện |
| Permit và hoàn thành | `200/204` | Kết quả, audit và side effect đúng |

Các mã chỉ minh họa, phụ thuộc hợp đồng API. **Một test chỉ kiểm HTTP 403 là chưa đủ**: API có thể đã phát event hoặc sửa database rồi mới trả lỗi.

## 13. Kiểm thử role cần cho từng function

### Ma trận dữ liệu mẫu

- Minh: `editor` active ở `T-A`; owner tài liệu `D-1`, creator `D-1`.
- Lan: `viewer` active ở `T-A`; owner `D-2`.
- Hoa: `approver` active ở `T-A`; không tạo `D-3`.
- Bình: `approver` active ở `T-B`.
- An: `tenant_admin` active ở `T-A`, được ủy quyền chỉ cấp `viewer` và `editor`.
- `D-1`: tenant `T-A`, owner Minh, creator Minh, `draft`.
- `D-2`: tenant `T-A`, owner Lan, creator Lan, `draft`.
- `D-3`: tenant `T-A`, owner Minh, creator Minh, `pending`.
- `D-4`: tenant `T-B`, owner Bình, creator Bình, `pending`.

| Request | Kết quả kỳ vọng | Căn cứ |
| --- | --- | --- |
| Minh update `D-1` | **Permit** | editor active, owner, draft |
| Lan update `D-2` | **Deny** | viewer không có permission update |
| Minh update `D-2` | **Deny** | role đúng nhưng không owner |
| Hoa approve `D-3` | **Permit** | approver active, pending, không phải creator |
| Minh approve `D-3` | **Deny** | editor không có permission approve |
| Bình approve `D-3` | **Deny** | approver thuộc tenant khác |
| Hoa approve `D-1` | **Deny** | tài liệu draft, không phải pending |
| Minh có thêm approver và tự approve `D-3` | **Deny** | dynamic SoD chặn creator tự duyệt |
| An mời thành viên tại `T-A` | **Có thể Permit** | đúng action/role; còn kiểm tra target và policy invite |
| An gán role `viewer` trong `T-A` | **Có thể Permit** | role thuộc danh sách có thể gán |
| An gán role `policy_admin` | **Deny** | ngoài phạm vi ủy quyền |
| An gán role ở `T-B` | **Deny** | tenant scope không hợp lệ |
| Viewer gọi trực tiếp API admin bằng URL | **Deny** | function-level permission thiếu |
| PDP timeout khi gọi approve | **Không thực thi** | fail closed |
| Permit approve nhưng document chuyển trạng thái trước commit | **Không commit** | conditional update/TOCTOU |

### Unit test TypeScript với `node:test`

Đoạn test giả định các kiểu và hàm `decideDocumentFunction` từ mục 8 được import hợp lệ:

~~~ts
import test from "node:test";
import assert from "node:assert/strict";

const now = 100_000;
const actor: Subject = { id: "hoa", authenticated: true };
const approver: Membership = {
  userId: "hoa",
  tenantId: "T-A",
  status: "active",
  roles: ["approver"],
  expiresAtMs: null
};
const pendingDoc: Document = {
  id: "D-3",
  tenantId: "T-A",
  ownerId: "minh",
  createdBy: "minh",
  status: "pending",
  version: 1
};

function evaluate(
  action: string,
  overrides: {
    document?: Document;
    membership?: Membership | null;
    actor?: Subject;
  } = {}
) {
  return decideDocumentFunction({
    actor: overrides.actor ?? actor,
    action,
    document: overrides.document ?? pendingDoc,
    membership: overrides.membership === undefined
      ? approver : overrides.membership,
    nowMs: now
  }).effect;
}

test("approver active có quyền gọi function approve đúng điều kiện", () => {
  assert.equal(evaluate("document.approve"), "Permit");
});

test("viewer không thể gọi function approve", () => {
  assert.equal(evaluate("document.approve", {
    membership: { ...approver, roles: ["viewer"] }
  }), "Deny");
});

test("approver khác tenant không được cấp quyền", () => {
  assert.equal(evaluate("document.approve", {
    membership: { ...approver, tenantId: "T-B" }
  }), "Deny");
});

test("approved hoặc creator tự duyệt đều Deny", () => {
  assert.equal(evaluate("document.approve", {
    document: { ...pendingDoc, status: "approved" }
  }), "Deny");
  assert.equal(evaluate("document.approve", {
    document: { ...pendingDoc, createdBy: "hoa" }
  }), "Deny");
});

test("suspended/expired role assignment không có hiệu lực", () => {
  assert.equal(evaluate("document.approve", {
    membership: { ...approver, status: "suspended" }
  }), "Deny");
  assert.equal(evaluate("document.approve", {
    membership: { ...approver, expiresAtMs: now - 1 }
  }), "Deny");
});

test("action mới chưa được định nghĩa phải Deny", () => {
  assert.equal(evaluate("document.archive"), "Deny");
  assert.equal(evaluate("membership.grantRole"), "Deny");
});
~~~

Unit test xác minh **hàm quyết định** chứ chưa chứng minh server/service gọi đúng PEP, transaction an toàn hoặc side effect không xảy ra. Cần thêm integration test với database, queue, API và log.

### Kiểm thử integration và fault injection

| Tình huống test | Cần xác minh ngoài mã HTTP |
| --- | --- |
| Viewer gọi POST approve | Không đổi status, không event, không audit “Succeeded” |
| User đổi URL sang tenant khác | Không thay đổi resource và không tiết lộ metadata |
| Caller sửa body `role=approver` | Không dùng giá trị role của client |
| REST kiểm role nhưng GraphQL/gRPC chưa check | Mọi entry point đều chặn tương đương |
| Membership/PDP timeout | Không dùng dữ liệu suy đoán, không side effect |
| Role bị thu hồi giữa check và commit | Có chính sách thu hồi và điều kiện ghi nhất quán |
| Document chuyển trạng thái giữa check và commit | Conditional update trả 0 hàng, không event |
| Bulk chứa tài liệu ngoài scope | Không commit phần trái quyền |
| Worker chạy quyền kỹ thuật rộng | Không xuất/thao tác ngoài scope actor |
| Cache Permit của action read dùng cho approve | Scope mismatch, không thực thi |

Kiểm thử negative đặc biệt cần có khi **thêm function mới**, đổi mapping role–permission hoặc thay role hierarchy.

## 14. Audit, monitoring và quản lý function-level policy

Audit không chỉ ghi “user được hay không” mà cần biết **function nào**, vì sao role có/không có permission, scope thuộc tenant nào và việc thực thi có thành công không.

~~~json
{
  "event": "authorization.function_check",
  "requestId": "req-401",
  "actorId": "user-minh",
  "action": "document.approve",
  "resourceId": "D-3",
  "tenantId": "T-A",
  "policyId": "document-approve.v2",
  "decision": "Deny",
  "reasonCode": "MISSING_FUNCTION_PERMISSION",
  "executionOutcome": "NotExecuted",
  "timestamp": "2026-11-28T10:00:00Z"
}
~~~

Đây là bản ghi minh họa. Với delegation hoặc impersonation, phải giữ riêng **actor thực** và **effective subject** cùng phạm vi ủy quyền. Không đưa reason nội bộ hoặc sự tồn tại tài nguyên trái quyền ra response công khai, và không log token/secret hoặc dữ liệu nhạy cảm không cần thiết.

Các metric hữu ích:

- Tỷ lệ Deny theo **action/function** và tenant, phát hiện lời gọi admin bất thường.
- Tần suất action không được nhận diện/không có policy.
- Số role assignment hết hạn, bị suspended hoặc bị thu hồi.
- Tỷ lệ PDP/PIP lỗi, độ trễ quyết định và số lần sai scope.
- Số chênh lệch quyết định giữa policy version trước/sau.
- **Số side effect được thực thi khi không có Permit hợp lệ phải bằng 0**.

### Thay đổi function hoặc mapping role phải được review

Quy trình quản trị:

1. Permission mới có ID, mô tả nghiệp vụ, mức nhạy cảm và owner chịu trách nhiệm.
2. Chọn role nào được yêu cầu action; role admin không tự nhận permission mới.
3. Định nghĩa tenant/object/context/SoD và obligations liên quan.
4. Phát hành policy qua review, versioning, test và rollout theo giai đoạn nếu cần.
5. Quản lý cache và token chứa quyền; quy tắc thu hồi phải phù hợp.
6. Sau deprecation, bảo đảm mọi đường REST, worker, gRPC, GraphQL không còn dùng permission cũ ngoài ý muốn.

**Role explosion** là dấu hiệu role bị trộn quá nhiều chiều như tenant, project, hạn mức và trạng thái. Khi nhiều function dùng chung logic, nên giữ **role ổn định cho nhiệm vụ**, gán role theo scope, dùng ABAC/ReBAC cho resource/context, thay vì tạo role `approver_project123_under10m_pending` cho mỗi tổ hợp.

## 15. Những sai lầm thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách thiết kế đúng |
| --- | --- | --- |
| Đăng nhập là đủ gọi function | Viewer gọi API quản trị | Kiểm permission theo action trên server |
| Dựa vào tên role trong JSON | Giả mạo approver/admin | Role từ membership PIP tin cậy |
| Chỉ ẩn chức năng ở UI | Gọi API trực tiếp bypass | Enforcement tại API/service |
| Middleware chung chỉ check path `/documents` | Approve/delete mở cho viewer | Ánh xạ từng route/command thành action chính xác |
| Role được gán ở tenant bất kỳ | Cross-tenant function access | Role assignment đúng tenant resource |
| Check `editor` nhưng không check owner | BOLA/IDOR ở function update | RBAC kết hợp object-level |
| Approver tự phê duyệt tài liệu mình tạo | Phá SoD | Rule `createdBy != actor.id` |
| Gán mọi function cho `admin` | Cấp thừa quyền | Role-permission và grantable-role scope |
| Không có rule action mới thì cho qua | Default allow | Explicit allow/deny by default |
| PDP/PIP lỗi thì fallback Allow | Fail-open | Không thực thi khi thiếu Permit |
| Worker dùng quyền DB thay quyền user | Confused deputy | Actor/tenant/resource scope trong job |
| Chỉ kiểm tra trước UPDATE | TOCTOU | Transaction, conditional write |
| Audit Permit như đã hoàn thành | Che giấu conflict/side effect | Tách authorization effect và execution outcome |
| Chỉ test unit policy | Không phát hiện đường API phụ bypass | Integration/e2e và fault injection |

## 16. Bài tập áp dụng: ai được gọi function phê duyệt?

Ứng dụng quản lý chi phí có các role `employee`, `manager`, `finance_approver` và `tenant_admin`. Yêu cầu:

- Employee tạo yêu cầu thanh toán trong dự án được tham gia.
- Manager duyệt yêu cầu `pending` của nhóm mình nhưng **không tự duyệt**.
- Finance approver xác nhận khoản đã qua bước quản lý, trong hạn mức theo loại tiền.
- Tenant admin mời thành viên, nhưng không tự được duyệt thanh toán.
- Mọi action chỉ có hiệu lực trong tenant mà actor có membership active.

### Nhiệm vụ

1. Liệt kê permission ID theo từng function thay vì dùng `expense.manage`.
2. Xây dựng ma trận role → permission tối thiểu.
3. Định nghĩa policy `expense.managerApprove`, nêu rõ tenant, nhóm, creator và trạng thái.
4. Nêu lý do `tenant_admin` không nên tự có `expense.financeApprove`.
5. Đề xuất ít nhất bảy ca kiểm thử (trong đó có lỗi PIP và role ở tenant khác).
6. Mô tả điều kiện tại điểm ghi chống TOCTOU và audit cần lưu.

### Gợi ý lời giải

| Action | Role điển hình | Điều kiện thêm |
| --- | --- | --- |
| `expense.create` | employee | Membership tenant và project hợp lệ |
| `expense.read` | employee, manager, finance_approver | Scope theo owner/team/tenant |
| `expense.submit` | employee | Owner, trạng thái draft |
| `expense.managerApprove` | manager | Cùng team, pending, không creator |
| `expense.financeApprove` | finance_approver | Manager-approved, amount trong limit, đúng tiền tệ |
| `membership.invite` | tenant_admin | Tenant quản lý và người nhận hợp lệ |

~~~text
PERMIT expense.managerApprove WHEN
  authenticated(subject)
  AND activeMembership(subject, expense.tenantId)
  AND roleGrants(subject, expense.tenantId, expense.managerApprove)
  AND managesTeam(subject, expense.teamId)
  AND expense.status == pending
  AND expense.createdBy != subject.id

OTHERWISE: không thực thi.
~~~

Test cần gồm: manager đúng team; employee không có permission; manager khác team; manager tự duyệt; manager tenant khác; trạng thái đã approved; membership suspended; PDP/PIP timeout; creator đổi hoặc trạng thái thay đổi trong khi xử lý; finance approver không có quyền managerApprove nếu chưa được cấp rõ.

Tại điểm ghi, cần kiểm soát ID, tenant, trạng thái, creator, team/quan hệ và version theo transaction/điều kiện nhất quán. Audit lưu actor, action, resource, tenant, policy/permission và **decision khác execution outcome**.

## 17. Checklist triển khai quyền role cho function

- [ ] Mỗi function nghiệp vụ có action/permission ID rõ nghĩa; tránh `manage_all` mơ hồ.
- [ ] Có ma trận role–permission được owner nghiệp vụ và security review.
- [ ] Role assignment có scope tenant và trạng thái active/expiry; không xem role là toàn cục.
- [ ] Authentication, function-level, object-level, context/ABAC được phân biệt rõ.
- [ ] Các function nhạy cảm (approve, delete, role.grant, export, policy.publish) có permission riêng.
- [ ] Không dùng tên function/client-supplied permission/role như bằng chứng cấp quyền.
- [ ] PEP ở server hoặc service boundary dùng chung, bao phủ REST, GraphQL, gRPC, CLI và worker.
- [ ] Role đúng không được bỏ qua owner, tenant, status, hạn mức và SoD.
- [ ] Không có explicit allow, PDP/PIP lỗi, role hết hạn hoặc response sai scope đều **không thực thi**.
- [ ] Với ghi dữ liệu, kiểm tra transaction/conditional update và chặn TOCTOU.
- [ ] Với bulk, job, export và tải tệp, áp scope đối tượng và quyền theo từng giai đoạn.
- [ ] Cấp/thay đổi role chính là function có policy riêng; không cho self-escalation.
- [ ] Test role không đủ, tenant khác, object khác, SoD, failure và side effect.
- [ ] Audit actor thật, effective subject nếu có, action, policy decision và execution outcome.
- [ ] Khi thêm action hoặc thay role-permission, có versioning, diff test, rollout và rollback an toàn.

## 18. Ghi nhớ

**Role cần cho function** là một điều kiện của authorization theo **hành động nghiệp vụ**, không phải bằng chứng rằng người gọi được phép tác động lên mọi resource. Một hệ thống vững phải **ánh xạ rõ function → permission**, gán role đúng tenant/scope, kiểm tra role còn hiệu lực, đồng thời xét **object ownership, trạng thái, context và separation of duties**. Các API, GraphQL mutation, gRPC method và worker đều phải đi qua **PEP ở server**; không có Permit cuối cùng hợp lệ thì **deny by default**, không thực thi. Kiểm thử BFLA cần xác minh không chỉ status code mà cả **dữ liệu, event và tác dụng phụ**: viewer không được gọi function admin, editor không tự phê duyệt và quyền ở tenant này không vượt sang tenant khác.
