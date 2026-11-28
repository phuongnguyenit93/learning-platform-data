# Role assignment: gán vai trò trong mô hình RBAC

Một hệ thống quản lý dự án có hai người cùng làm việc ở tenant A: Lan phụ trách dự án P-10, Minh phụ trách dự án P-20. Cả hai đều là **editor**, nhưng Lan không nên được sửa tài liệu của P-20. Trong khi đó, người quản lý P-10 muốn mời Bình vào dự án với quyền chỉ đọc trong bảy ngày. Hệ thống cần giải quyết hai việc khác nhau:

1. **Gán vai trò cho Bình** ở đúng phạm vi P-10, có thời hạn và do người có thẩm quyền thực hiện.
2. **Kiểm tra vai trò của Bình tại thời điểm sử dụng quyền**, kết hợp với tài nguyên và các điều kiện hiện tại.

Đó là nội dung của **role assignment** (gán vai trò), một mối quan hệ cốt lõi trong mô hình **Role-Based Access Control (RBAC)**. Gán vai trò không chỉ là lưu một chuỗi `"editor"` vào bảng người dùng. Một thiết kế an toàn phải xét rõ **chủ thể nhận vai trò, vai trò nào được cấp, phạm vi áp dụng, người cấp, thời hạn, điều kiện, trạng thái và cách thu hồi**.

## 1. Role assignment nằm ở đâu trong RBAC?

Trong RBAC, quyền (*permission*) thường mô tả khả năng thực hiện **action** trên một loại hoặc phạm vi **resource**. **Role** gom các quyền phục vụ một chức năng công việc. **Role assignment** gắn một hoặc nhiều role với một chủ thể (*subject/principal*).

```mermaid
flowchart LR
    U["Subject: Bình"] -->|User–Role Assignment| R["Role: project_viewer"]
    R -->|Role–Permission Assignment| P["Permission: document.read"]
    P --> A["Authorization tại request"]
    C["Context: tenant A, project P-10, resource D-17"] --> A
    A --> D{"ALLOW hay DENY?"}
```

Có hai quan hệ cần phân biệt:

| Quan hệ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **User/Subject–Role Assignment (UA)** | Chủ thể được gán vai trò nào | Bình → `project_viewer` tại P-10 |
| **Role–Permission Assignment (PA)** | Vai trò mang những quyền nào | `project_viewer` → `document.read` |

Khi Bình gửi `GET /documents/D-17`, hệ thống không được chỉ kiểm tra UA hoặc PA riêng lẻ. Quyết định cuối cùng phải kiểm tra **subject–action–resource–context**:

```text
authenticate(Bình)                         => Bình là ai?
assignedRoles(Bình, tenant-A, project-P10) => project_viewer
permissions(project_viewer)                => document.read
resource(D-17)                              => tenant-A, project-P10
additionalPolicy(Bình, D-17, context)       => hợp lệ?
authorize(Bình, document.read, D-17, ...)  => ALLOW hoặc DENY
```

**Authentication** chứng minh danh tính người gọi; **role assignment** là dữ liệu cấp quyền; **authorization** là quyết định ở request cụ thể. Một user đã đăng nhập và có role hợp lệ vẫn có thể bị Deny trên tài liệu thuộc tenant khác hoặc ngoài phạm vi role được gán.

### Role khác permission như thế nào?

| Role | Permission | Điểm cần nhớ |
| --- | --- | --- |
| `project_viewer` | `document.read` | Vai trò diễn đạt chức năng, permission diễn đạt hành động |
| `project_editor` | `document.read`, `document.update` | Editor không tự có quyền `document.share` |
| `project_owner` | `document.read`, `document.update`, `document.share` | Quyền owner vẫn bị giới hạn ở project/tenant tương ứng |
| `finance_approver` | `invoice.approve` theo hạn mức | Có quyền action chưa đủ; cần xét invoice cụ thể, số tiền, trạng thái |

Các tên role và permission trong bảng là **ví dụ**, không phải bộ quyền bắt buộc. Chính sách thực tế do sản phẩm định nghĩa và cần quản trị phiên bản.

## 2. Assignment cần mang thông tin gì?

Nếu chỉ lưu:

```json
{ "userId": "user-binh", "role": "editor" }
```

thì không thể biết role áp dụng cho tenant nào, dự án nào, còn hiệu lực không, được cấp bởi ai hoặc khi nào phải xem xét lại. Trong ứng dụng có nhiều tenant hoặc nhiều phạm vi, một bản ghi assignment có thể gồm:

```json
{
  "assignmentId": "ra-501",
  "principalType": "user",
  "principalId": "user-binh",
  "role": "project_viewer",
  "tenantId": "tenant-A",
  "scopeType": "project",
  "scopeId": "P-10",
  "status": "active",
  "validFrom": "2026-11-28T03:00:00Z",
  "expiresAt": "2026-12-05T03:00:00Z",
  "assignedBy": "user-mai",
  "approvalRequestId": "AR-91",
  "version": 1
}
```

**Các trường quan trọng:**

- **Principal:** người dùng hoặc service được gán role. Cần định danh đã được kiểm chứng, không dựa vào tên hiển thị.
- **Role:** tên/mã vai trò thuộc danh mục role hợp lệ; không tự tạo quyền bằng chuỗi bất kỳ client gửi.
- **Scope:** phạm vi tổ chức, tenant, project, nhóm hoặc tài nguyên mà role có hiệu lực.
- **Status:** `pending`, `active`, `revoked` hoặc trạng thái tương đương theo vòng đời sản phẩm.
- **Time window:** thời điểm bắt đầu và kết thúc, nếu role tạm thời.
- **Provenance:** ai cấp, dựa trên yêu cầu hoặc approval nào, phiên bản chính sách nào.
- **Version:** hỗ trợ kiểm soát thay đổi cạnh tranh và truy vết.

Tùy hệ thống, assignment có thể được tính từ **membership của nhóm**, **binding với role**, dữ liệu IAM/IdP hoặc bảng ACL thay vì một JSON duy nhất. Điều quan trọng là **mỗi role hiệu lực có nguồn gốc và scope có thể xác minh**.

## 3. Scope của role: tenant, project, tài nguyên

Cùng role có thể tạo hiệu lực khác nhau ở từng phạm vi:

| User | Role | Tenant | Project | Quyền minh họa |
| --- | --- | --- | --- | --- |
| Lan | `project_editor` | A | P-10 | Đọc/sửa tài liệu đủ điều kiện của P-10 |
| Minh | `project_editor` | A | P-20 | Đọc/sửa tài liệu đủ điều kiện của P-20 |
| Bình | `project_viewer` | A | P-10 | Chỉ đọc tài liệu đủ điều kiện của P-10 |
| Lan | `project_viewer` | B | P-30 | Chỉ đọc tài liệu đủ điều kiện của P-30, nếu có membership B |

Không nên dùng một trường `users.globalRole = "editor"` nếu vai trò phải gắn với dự án hoặc tenant. Nếu user là editor tại A và viewer tại B, API phải **nạp role theo tenant của resource đang xét**, không lấy role cao nhất ở một tenant khác.

### Project role có quyền với mọi đối tượng trong project không?

Điều đó phụ thuộc chính sách nghiệp vụ:

- Nếu `project_viewer` được định nghĩa là được đọc **mọi tài liệu của P-10**, assignment có thể đủ cho những tài liệu đáp ứng điều kiện ABAC khác.
- Nếu P-10 có tài liệu riêng tư, nhãn `restricted` hoặc chia sẻ theo đối tượng, phải kiểm tra **ACL/ownership/classification** bổ sung.
- Nếu một tài liệu được di chuyển sang project khác, quyền dựa trên project cũ không nên tiếp tục cho phép truy cập theo dữ liệu cũ.

**Không suy role → toàn bộ resource cùng loại.** RBAC cung cấp lớp quyền theo vai trò, nhưng thường cần **object-level authorization**, **tenant isolation** và **ABAC** để quyết định chính xác trên từng resource.

### Tránh nhầm scope của URL với scope đã xác minh

Request như `GET /tenants/A/projects/P-10/documents/D-17` chứa các ID do client chọn. Backend phải xác minh:

1. Người gọi có membership hợp lệ trong tenant A.
2. P-10 thực sự thuộc tenant A.
3. D-17 thực sự thuộc P-10 và tenant A.
4. Assignment hiệu lực của người gọi áp dụng cho **P-10 cụ thể**.
5. Action được role cho phép và điều kiện khác của D-17 hợp lệ.

Đổi `projectId` trong URL không được trở thành cách sử dụng role của người khác.

## 4. Assignment, activation và nhiều role cùng lúc

Một chủ thể có thể được **gán nhiều role**. Ví dụ Lan có `project_editor` ở P-10 và `project_viewer` ở P-20. Khi làm việc với P-20, hệ thống không được lấy `project_editor` từ P-10 để cho phép sửa.

Ngoài ra, trong một số triển khai RBAC, **role được gán** và **role đang được kích hoạt trong phiên** là hai khái niệm khác nhau:

- **Assigned roles:** các vai trò mà chủ thể đã được hệ thống cấp.
- **Active roles:** tập con vai trò được sử dụng trong phiên/ngữ cảnh hiện tại, nếu hệ thống hỗ trợ kích hoạt role.
- **Effective permissions:** những permission còn hiệu lực sau khi xét scope, role đang kích hoạt, quy tắc từ chối và điều kiện resource/context.

Ví dụ chuyên viên vừa có role `requester` vừa có role `approver` do đặc thù công việc. Một hệ thống có thể yêu cầu chọn ngữ cảnh đang làm hoặc cấm dùng hai role xung đột trong cùng giao dịch. **Không phải mọi framework đều hỗ trợ role activation**; nếu sản phẩm không có, không được giả định role chỉ hiệu lực sau một thao tác kích hoạt tưởng tượng.

### Role hierarchy và điều kiện ràng buộc

Một hệ thống có thể định nghĩa `project_owner` kế thừa permission của `project_editor`, và `project_editor` kế thừa `project_viewer`. Đây là *role hierarchy* theo chính sách, khác với việc **gán role** cho user.

```text
Role hierarchy (minh họa):
project_owner  => quyền của project_editor + document.share
project_editor => quyền của project_viewer + document.update
project_viewer => document.read
```

Kế thừa permission **không có nghĩa bỏ qua scope**, deny rule hoặc SoD. Nếu một người có role owner ở P-10, họ không tự có role owner ở P-20 hay tenant B.

**Static Separation of Duties (SSoD)** có thể cấm một chủ thể được gán cùng lúc hai role xung đột. **Dynamic Separation of Duties (DSoD)** có thể cho phép giữ nhiều role nhưng không được sử dụng chúng cùng lúc hoặc cho hai bước xung đột của **cùng giao dịch**.

Ví dụ: người tạo yêu cầu thanh toán không được đồng thời phê duyệt yêu cầu đó; tùy mô hình, có thể áp bằng kiểm tra actor từng bước thay vì cấm tuyệt đối hai role trên toàn hệ thống.

## 5. Ai được phép gán role?

**Role assignment là một action nhạy cảm.** Việc người dùng có role `project_owner` hoặc `tenant_admin` không có nghĩa họ được gán bất kỳ role nào, cho bất kỳ principal nào, ở bất kỳ scope nào.

Một yêu cầu gán role phải được authorization riêng:

```text
authorize(
  subject = Mai,
  action = "role.assign",
  resource = {
    targetPrincipal: Bình,
    role: "project_viewer",
    scope: "tenant-A / project-P10"
  },
  context = {
    requestedDuration: "7 ngày",
    approval: "AR-91",
    currentAssignment: ...
  }
) -> ALLOW | DENY
```

Các điều kiện tối thiểu thường gồm:

| Điều kiện | Câu hỏi cần trả lời |
| --- | --- |
| **Danh tính actor** | Ai trực tiếp gửi yêu cầu cấp? Có phiên hợp lệ không? |
| **Thẩm quyền gán role** | Actor có permission `role.assign` tại đúng scope không? |
| **Grantable roles** | Actor được cấp role **nào** cho người khác? |
| **Target principal** | Người được cấp có tồn tại, còn hoạt động và thuộc đúng tenant không? |
| **Scope** | Project/tenant thuộc phạm vi actor quản lý không? |
| **Self-assignment** | Có cấm actor tự nâng role của mình không? |
| **SoD / approval** | Role nhạy cảm có yêu cầu phê duyệt độc lập không? |
| **Time bound** | Hạn dùng có đúng chính sách, tránh cấp quyền vĩnh viễn ngoài nhu cầu không? |
| **State/version** | Assignment/approval có bị sửa trong khi đang xử lý không? |

Một quản lý P-10 có thể được phép cấp `project_viewer` và `project_editor` trong P-10, nhưng **không** được cấp `project_owner` cho chính mình, cấp role trên P-20 hoặc tạo `tenant_admin`.

### Quyền sử dụng khác quyền được phép gán

Phải phân biệt:

- `document.update`: actor **được sửa tài liệu** theo scope.
- `role.assign`: actor **được gán vai trò** cho người khác theo scope.
- `role.revoke`: actor **được thu hồi vai trò** theo scope.
- `role.definition.update`: actor **được sửa permission cấu thành một role**; thường nhạy cảm hơn việc gán role đã được định nghĩa.

Nếu có quyền `document.update` nhưng được phép đổi bảng user-role tùy ý, người dùng có thể tự nâng đặc quyền. Đây là lỗi **privilege escalation** ở chính đường quản trị phân quyền.

## 6. Ví dụ TypeScript: đánh giá role được gán khi truy cập tài nguyên

Xét ứng dụng tài liệu nhiều tenant. Mỗi binding nối **principal–role–tenant–project** với thời hạn và trạng thái. Code dưới đây là ví dụ **PDP tại server**, không thay thế việc xác thực token hoặc tải dữ liệu tin cậy.

```ts
type Action = "document.read" | "document.update" | "document.share";
type Role = "project_viewer" | "project_editor" | "project_owner";

type Membership = {
  userId: string;
  tenantId: string;
  active: boolean;
};

type RoleBinding = {
  principalId: string;
  tenantId: string;
  projectId: string;
  role: Role;
  status: "active" | "revoked";
  validFromMs: number;
  expiresAtMs: number | null;
};

type DocumentResource = {
  id: string;
  tenantId: string;
  projectId: string;
  state: "draft" | "locked";
  classification: "internal" | "restricted";
};

type Decision = { effect: "ALLOW" | "DENY"; reason: string };

const rolePermissions: Record<Role, ReadonlySet<Action>> = {
  project_viewer: new Set(["document.read"]),
  project_editor: new Set(["document.read", "document.update"]),
  project_owner: new Set([
    "document.read", "document.update", "document.share",
  ]),
};

function deny(reason: string): Decision {
  return { effect: "DENY", reason };
}

function authorizeDocument(input: {
  member: Membership | null;
  bindings: readonly RoleBinding[];
  document: DocumentResource | null;
  action: Action;
  nowMs: number;
  objectAccessVerified: boolean;
}): Decision {
  const { member, bindings, document, action, nowMs,
    objectAccessVerified } = input;

  if (!member || !member.active || !document) {
    return deny("MEMBERSHIP_OR_RESOURCE_INVALID");
  }
  if (member.tenantId !== document.tenantId) {
    return deny("TENANT_MISMATCH");
  }
  // Giả định chính sách cần quyền bổ sung ở cấp document.
  if (!objectAccessVerified) return deny("OBJECT_ACCESS_DENIED");

  const hasRolePermission = bindings.some((binding) =>
    binding.principalId === member.userId &&
    binding.tenantId === document.tenantId &&
    binding.projectId === document.projectId &&
    binding.status === "active" &&
    Number.isSafeInteger(binding.validFromMs) &&
    binding.validFromMs <= nowMs &&
    (binding.expiresAtMs === null ||
      (Number.isSafeInteger(binding.expiresAtMs) &&
       nowMs < binding.expiresAtMs)) &&
    rolePermissions[binding.role]?.has(action) === true
  );

  if (!hasRolePermission) return deny("ROLE_NOT_ASSIGNED_FOR_SCOPE");

  if (action === "document.update" && document.state !== "draft") {
    return deny("DOCUMENT_NOT_EDITABLE");
  }
  if (action === "document.share" &&
      document.classification === "restricted") {
    return deny("SHARE_RESTRICTED");
  }
  return { effect: "ALLOW", reason: "ROLE_AND_SCOPE_VALID" };
}
```

Điểm đáng chú ý:

1. Dữ liệu binding được nạp ở server; client không được gửi `role=project_owner` rồi yêu cầu server tin ngay.
2. Binding phải khớp **principal, tenant và project** của resource.
3. Role đã `revoked`, chưa đến thời điểm hiệu lực hoặc hết hạn không còn quyền.
4. **Cùng role nhưng khác project** không cho phép vượt phạm vi.
5. Role cho phép action vẫn cần các điều kiện ABAC về trạng thái và classification.
6. `objectAccessVerified` là kết quả kiểm tra đối tượng từ nguồn đáng tin (ví dụ ACL/ownership), **không phải flag boolean client tự khai**.

Trong ví dụ, nếu nghiệp vụ định nghĩa project role đã bao phủ toàn bộ tài liệu không có hạn chế riêng, có thể thiết kế chính sách object-level tương ứng; không bỏ kiểm tra chỉ vì đoạn code minh họa đang dùng một flag.

Đối với code thật, hành động từ HTTP phải qua mapping và validation runtime trước khi thành `Action`; TypeScript type **không chặn client gửi action lạ**.

## 7. Ví dụ TypeScript: kiểm soát hành động gán role

Giả sử một `project_owner` chỉ được cấp `project_viewer` hoặc `project_editor` tại project mà họ đang quản lý, tối đa bảy ngày, và không được tự cấp vai trò cho mình. Quyền `project_owner`/role quản trị cao hơn cần quy trình riêng với phê duyệt độc lập.

```ts
type AssignableRole = "project_viewer" | "project_editor";

type Project = {
  id: string;
  tenantId: string;
  active: boolean;
};

type AssignmentRequest = {
  targetUserId: string;
  role: AssignableRole;
  expiresAtMs: number;
};

const MAX_ASSIGNMENT_MS = 7 * 24 * 60 * 60 * 1000;

function authorizeRoleAssignment(input: {
  actor: Membership | null;
  target: Membership | null;
  project: Project | null;
  actorBindings: readonly RoleBinding[];
  request: AssignmentRequest;
  nowMs: number;
}): Decision {
  const { actor, target, project, actorBindings,
    request, nowMs } = input;

  if (!actor || !actor.active || !target || !target.active ||
      !project || !project.active) {
    return deny("MEMBERSHIP_OR_PROJECT_INVALID");
  }
  if (actor.tenantId !== project.tenantId ||
      target.tenantId !== project.tenantId ||
      target.userId !== request.targetUserId) {
    return deny("TARGET_OR_TENANT_MISMATCH");
  }

  if (actor.userId === target.userId) {
    return deny("SELF_ASSIGNMENT_FORBIDDEN");
  }

  // Kiểm tra runtime dù request.role đã có type hẹp.
  if (request.role !== "project_viewer" &&
      request.role !== "project_editor") {
    return deny("ROLE_NOT_GRANTABLE");
  }

  if (!Number.isSafeInteger(nowMs) ||
      !Number.isSafeInteger(request.expiresAtMs) ||
      request.expiresAtMs <= nowMs ||
      request.expiresAtMs - nowMs > MAX_ASSIGNMENT_MS) {
    return deny("INVALID_EXPIRY");
  }

  // Quyền quản trị được gán đúng P-10 mới cấp được role tại P-10.
  const canManageProject = actorBindings.some((binding) =>
    binding.principalId === actor.userId &&
    binding.tenantId === project.tenantId &&
    binding.projectId === project.id &&
    binding.role === "project_owner" &&
    binding.status === "active" &&
    binding.validFromMs <= nowMs &&
    (binding.expiresAtMs === null ||
      nowMs < binding.expiresAtMs)
  );

  if (!canManageProject) return deny("ACTOR_CANNOT_ASSIGN_ROLE");
  return { effect: "ALLOW", reason: "ASSIGNMENT_POLICY_MATCHED" };
}
```

**Đây là chính sách ví dụ:** giới hạn bảy ngày và cấm tự gán tuyệt đối do tình huống học quy định, không phải chuẩn chung của mọi hệ thống. Trong sản phẩm thực, có thể cho cấp role thường xuyên hoặc role quản trị với một luồng phê duyệt khác. Không được bỏ hạn chế mặc định chỉ vì tên role là `admin`.

### Endpoint phải xác minh dữ liệu và ghi grant có kiểm soát

```ts
async function assignProjectRole(request: Request) {
  const principal = await authenticate(request); // 401 khi không hợp lệ
  if (!principal) return unauthorized();
  const role = parseAssignableRole(request.body.role);
  if (!role) return badRequest(); // Chỉ viewer/editor theo API này.
  const targetUserId = parseTargetUserId(request.body.targetUserId);
  if (!targetUserId) return badRequest();

  return db.transaction(async (tx) => {
    // Dữ liệu về project và quyền gán role đến từ server.
    const project = await tx.projects.findForUpdate(
      request.params.projectId,
    );
    if (!project) return notFound();

    const [actor, target, actorBindings] =
      await loadVerifiedAssignmentContext(tx, {
        actorId: principal.id,
        targetUserId,
        tenantId: project.tenantId,
        projectId: project.id,
      });

    const requested: AssignmentRequest = {
      targetUserId,
      role,
      expiresAtMs: parseExpiryMs(request.body.expiresAt),
    };
    const nowMs = Date.now();
    const decision = authorizeRoleAssignment({
      actor,
      target,
      project,
      actorBindings,
      request: requested,
      nowMs,
    });
    if (decision.effect !== "ALLOW") return forbidden();

    // Chặn duplicate theo khóa tenant–project–user–role;
    // cần ràng buộc unique/idempotency ở database.
    const assignment = await tx.roleBindings.createUnique({
      principalId: target!.userId,
      tenantId: project.tenantId,
      projectId: project.id,
      role,
      status: "active",
      validFromMs: nowMs,
      expiresAtMs: requested.expiresAtMs,
      assignedBy: principal.id,
    });

    // Audit + outbox trong cùng transaction với assignment.
    await tx.audit.insert({
      actorId: principal.id,
      action: "role.assign",
      targetUserId: target!.userId,
      role,
      tenantId: project.tenantId,
      projectId: project.id,
      assignmentId: assignment.id,
    });
    await tx.outbox.insert({
      kind: "role.assigned",
      assignmentId: assignment.id,
    });
    return created({ assignmentId: assignment.id });
  });
}
```

Đây là **pseudocode**, không phải API hoàn chỉnh của một ORM. `parseAssignableRole`, `parseTargetUserId` và `parseExpiryMs` là các bước kiểm tra đầu vào tại runtime; `loadVerifiedAssignmentContext` phải truy vấn membership/role binding đáng tin. Database cần ràng buộc **không có hai bản cấp active trùng nhau** (hoặc quy tắc hợp nhất phù hợp) và xử lý retry có idempotency.

Việc đánh giá quyền và ghi phải nhất quán trước thay đổi đồng thời. Nếu actor bị thu hồi `project_owner` hoặc target bị vô hiệu hóa ngay trong quá trình cấp, chỉ khóa bản ghi project không đủ. Cần chiến lược transaction, khóa/version dữ liệu quyền hoặc đánh giá lại phù hợp với mức độ nhất quán yêu cầu.

**Quan trọng:** tạo role assignment không được tự động cấp quyền rộng hơn role đã định nghĩa. Nếu muốn thay `rolePermissions`, đó là action **quản trị định nghĩa role** riêng, thường yêu cầu kiểm soát và phê duyệt cao hơn.

## 8. Vòng đời của role assignment

Gán role không phải công việc thực hiện một lần rồi quên. Vòng đời có thể bao gồm:

```mermaid
stateDiagram-v2
    [*] --> requested: yêu cầu gán role
    requested --> rejected: không được duyệt
    requested --> approved: được phê duyệt khi cần
    approved --> active: gán role có kiểm soát
    active --> expired: hết hạn
    active --> revoked: thu hồi
    active --> active: review / gia hạn hợp lệ
    rejected --> [*]
    expired --> [*]
    revoked --> [*]
```

Các tổ chức có thể cấp tự động khi onboarding hoặc đồng bộ nhóm từ IdP, vì vậy không phải role nào cũng có bước người duyệt thủ công. Nhưng **nguồn cấp, logic mapping và phạm vi vẫn cần kiểm soát và audit**.

| Thời điểm | Điều cần kiểm soát |
| --- | --- |
| **Onboarding** | Role mặc định theo vị trí/công việc, tenant và nhóm thực sự cần thiết |
| **Assignment** | Actor có quyền cấp role này trên đúng scope; target còn hợp lệ |
| **Activation/use** | Kiểm tra trạng thái assignment, thời hạn và ngữ cảnh khi request tới |
| **Role change** | Hạ/đổi role không để sót quyền từ binding cũ |
| **Project transfer** | Chuyển nhóm/dự án phải rà soát quyền ở phạm vi cũ |
| **Offboarding** | Vô hiệu hóa membership, thu hồi role, token và quyền liên quan theo policy |
| **Expiration/review** | Role tạm hết hạn; vai trò lâu dài có người chịu trách nhiệm xác nhận |
| **Revocation** | Dừng quyền tại điểm thực thi, xử lý cache và job đang chạy |
| **Audit** | Ghi actor, target, role, scope, lý do, approval, thay đổi và kết quả |

### Role assignment từ nhóm danh tính

Hệ thống có thể đồng bộ nhóm từ nhà cung cấp danh tính (*Identity Provider*, IdP) qua cơ chế provisioning hoặc mapping: “thành viên nhóm Support-P10 → `project_viewer` của P-10”.

Điều này thuận tiện nhưng tạo thêm điểm cần kiểm soát:

- Ai được thêm user vào nhóm và ai được sửa mapping nhóm–role?
- Mapping có giới hạn tenant/project đúng không?
- Khi user ra khỏi nhóm, quyền có bị thu hồi và cập nhật cache kịp không?
- Nếu đồng bộ lỗi, hệ thống có tiếp tục dùng quyền cũ quá hạn không?
- Nếu user thuộc nhiều nhóm, các quyền xung đột và SoD được xử lý thế nào?

**Dữ liệu từ IdP không tự giải quyết object-level authorization.** Token có nhóm `project_editors` không chứng minh được người dùng có quyền sửa một document bất kỳ nếu sản phẩm còn giới hạn theo owner/classification.

## 9. Những lỗi bảo mật thường gặp khi gán role

| Lỗi | Hậu quả | Cách phòng ngừa |
| --- | --- | --- |
| Tin `role` hoặc `tenantId` do client gửi | Giả mạo vai trò hoặc vượt tenant | Nạp scope/role assignment từ server |
| User có quyền đọc nhưng được gọi `role.assign` | Tự chia sẻ hoặc nâng quyền cho người khác | Permission cấp role tách riêng khỏi action nghiệp vụ |
| Manager ở P-10 gán role tại P-20 | Vượt quyền ngang theo resource | Kiểm tra scope actor và project đích |
| Admin tenant A gán role tenant B | Cross-tenant escalation | Đối chiếu tenant của actor, target và resource |
| Cho người dùng tự cấp `project_owner` | Vertical privilege escalation | Grantable-role allowlist, approval và SoD |
| Một trường role toàn cục cho mọi tenant | Quyền của tenant này bị áp sang tenant khác | Binding theo membership/scope |
| Gán role không có thời hạn trong tác vụ tạm | Quyền tồn đọng | Expiry/JIT, review và thu hồi |
| Role bị thu hồi nhưng cache/token còn quyền cũ | Tiếp tục sử dụng quyền đã mất | Version/invalidating, TTL, đánh giá lại khi cần |
| Mapping nhóm IdP sang quyền quá rộng | Thêm nhóm dẫn đến quyền quản trị không dự kiến | Phân quyền quản trị mapping và kiểm thử |
| Role hierarchy tự động bỏ qua Deny | Role cao hơn vượt chính sách resource | Giữ deny rule, ABAC và tenant isolation |
| Chỉ kiểm tra role ở frontend | Client gọi API trực tiếp để vượt quyền | PEP tại server trên mọi điểm vào |
| API bulk gán role kiểm tra phần tử đầu tiên | Tạo assignment ngoài thẩm quyền | Kiểm tra từng target/scope, dùng transaction |
| Retry tạo bản cấp trùng | Khó thu hồi và audit sai | Unique constraint, idempotency |
| Policy service lỗi nhưng vẫn gán role | Lỗi biến thành quyền | Fail closed, phân biệt DENY và lỗi đánh giá |
| Log chứa token hoặc thông tin bí mật | Audit trở thành nguồn rò rỉ | Chỉ ghi metadata an toàn, phân quyền audit |

## 10. Kiểm thử role assignment và quyền sau khi gán

Một bộ kiểm thử tốt phải bao phủ **hành động gán role** và **hành động sử dụng role**. Chỉ kiểm tra rằng dropdown hiển thị đúng role hoặc bản ghi đã được insert là chưa đủ.

Giả sử:

```text
Tenant A:
  P-10: Mai = project_owner; Lan = project_editor;
        Bình = project_viewer
  P-20: Minh = project_owner; Lan không có role

Tenant B:
  P-30: Hà = project_owner

D-10 thuộc P-10, tenant A
D-20 thuộc P-20, tenant A
D-30 thuộc P-30, tenant B
```

| Ca | Yêu cầu | Kỳ vọng |
| --- | --- | --- |
| 1 | Mai cấp `project_viewer` cho user hợp lệ tại P-10 | ALLOW nếu đúng chính sách |
| 2 | Mai cấp `project_owner` bằng API chỉ cho viewer/editor | DENY |
| 3 | Mai tự cấp một role tại P-10 theo policy cấm tự gán | DENY |
| 4 | Mai cấp `project_editor` ở P-20 | DENY vì ngoài scope |
| 5 | Mai cấp bất kỳ role nào tại P-30 tenant B | DENY |
| 6 | User thường không có quyền `role.assign` gọi API gán role | DENY |
| 7 | Target không thuộc tenant A hoặc không còn active | DENY |
| 8 | Assignment thiếu hạn dùng, thời hạn sai hoặc vượt 7 ngày | DENY trong policy ví dụ |
| 9 | Lan cập nhật D-10 thuộc P-10, object ACL cho phép | ALLOW nếu trạng thái hợp lệ |
| 10 | Lan cập nhật D-20 thuộc P-20 | DENY dù có cùng role editor ở P-10 |
| 11 | Bình cập nhật D-10 | DENY vì viewer chỉ có read |
| 12 | Bình đọc D-10 nhưng thiếu ACL của đối tượng | DENY theo policy object-level |
| 13 | Bình có role P-10 đã hết hạn | DENY |
| 14 | Binding Bình bị revoked, API vẫn đọc cache cũ | Phải DENY theo mô hình thu hồi đã cam kết |
| 15 | Hai request gán cùng role đồng thời | Không tạo hai assignment active trùng |
| 16 | Audit/outbox bắt buộc thất bại trong transaction | Không commit assignment thành công |
| 17 | Đổi mapping nhóm từ viewer sang owner | Phải yêu cầu thẩm quyền và kiểm thử thay đổi quyền |
| 18 | Job nền dùng role cũ sau khi thành viên rời project | Không thực thi ngoài quyền còn hiệu lực |
| 19 | Actor role hợp lệ nhưng PDP/DB membership timeout | Không biến lỗi thành Permit |
| 20 | Gán nhiều role xung đột theo quy tắc SoD | DENY hoặc chặn activation theo chính sách |

Với test DENY khi gán role, cần xác nhận **không có assignment mới, không phát outbox thành công, không đổi quyền trên những request tiếp theo**. Với test sử dụng role, kiểm tra cả data trả về, bản ghi đã thay đổi và đường truy cập REST, GraphQL, export, file download hoặc worker nếu chúng thực hiện cùng action.

### Audit assignment

Ví dụ một bản ghi audit sau khi gán role thành công:

```json
{
  "eventType": "ROLE_ASSIGNED",
  "actorId": "user-mai",
  "targetPrincipalId": "user-binh",
  "action": "role.assign",
  "role": "project_viewer",
  "tenantId": "tenant-A",
  "scopeType": "project",
  "scopeId": "P-10",
  "assignmentId": "ra-501",
  "expiresAt": "2026-12-05T03:00:00Z",
  "result": "SUCCESS",
  "policyVersion": "rbac-v3",
  "correlationId": "req-811"
}
```

Audit nên ghi cả nỗ lực bị từ chối và việc thu hồi/sửa assignment khi phù hợp. Nhưng **đừng ghi token, mật khẩu, khóa bí mật hay nội dung tài liệu**. Dữ liệu audit phải được phân quyền đọc riêng; không mặc định project owner được xem toàn bộ nhật ký bảo mật của tenant.

## 11. Bài tập tình huống

Một nền tảng có quy tắc:

1. `team_lead` của một dự án chỉ được gán `viewer` hoặc `editor` cho nhân viên thuộc **cùng tenant và dự án**.
2. `viewer` có `task.read`; `editor` có `task.read` và `task.update`.
3. `team_lead` không được tự cấp role `tenant_admin` và không được thay role ngoài phạm vi dự án.
4. Assignment tạm có thời hạn không quá 14 ngày; khi user rời dự án, quyền ngừng hiệu lực.
5. Một task `restricted` cần thêm quyền cấp đối tượng dù người dùng có role `editor`.

Dữ liệu:

| Người | Vai trò và phạm vi |
| --- | --- |
| An | `team_lead` tại P-1, tenant A |
| Bình | Nhân viên tenant A, thành viên P-1 |
| Chi | Nhân viên tenant A, thuộc P-2 |
| Dũng | Nhân viên tenant B |

**Xác định kết quả:**

| Hành động | Kết quả |
| --- | --- |
| An cấp `viewer` cho Bình ở P-1 trong 7 ngày | **ALLOW**, nếu mọi điều kiện khác hợp lệ |
| An cấp `editor` cho Bình ở P-1 trong 20 ngày | **DENY**, vượt thời hạn 14 ngày |
| An tự cấp `tenant_admin` | **DENY**, ngoài danh mục role được cấp |
| An cấp `editor` cho Chi tại P-2 | **DENY**, An không quản lý P-2 |
| An cấp role cho Dũng ở tenant B | **DENY**, sai tenant |
| Bình sau khi được cấp viewer đọc task T-11 ở P-1 | **ALLOW** nếu task và điều kiện khác hợp lệ |
| Bình dùng viewer để sửa T-11 | **DENY**, thiếu `task.update` |
| Bình được nâng editor nhưng sửa task restricted không có quyền đối tượng | **DENY**, thiếu điều kiện bổ sung |
| Bình rời P-1 rồi tiếp tục gọi task API | **DENY** theo chính sách membership/thu hồi |

**Câu hỏi mở:** Nếu An đi nghỉ và ủy quyền cho một service tự động thêm thành viên vào P-1, service có nên dùng tài khoản global admin để gán mọi role?

**Gợi ý:** Không. Cần xác thực service/actor, kiểm tra grant ủy quyền có phạm vi P-1, action `role.assign` và danh mục role cho phép; giới hạn thời hạn, ngăn vượt tenant, kiểm tra SoD và audit cả actor lẫn người được đại diện. Không để service account trở thành đường vòng bỏ qua kiểm tra role assignment.

## Ghi nhớ

**Role assignment** là việc gán một hoặc nhiều role cho chủ thể **trong phạm vi được định nghĩa**, còn **role–permission assignment** xác định mỗi role mang quyền nào. Mỗi request vẫn phải xét subject, action, resource và context; có role hợp lệ không đồng nghĩa được truy cập mọi đối tượng, mọi tenant hoặc thực hiện mọi action. Gán, thay đổi và thu hồi role đều là hành động nhạy cảm cần **authorization tại server**, giới hạn role có thể cấp, phạm vi, thời hạn, điều kiện SoD, tính nhất quán và audit. Thiết kế RBAC an toàn phải kết hợp role assignment với quyền đối tượng, ABAC, tenant isolation và nguyên tắc **least privilege / deny by default**.
