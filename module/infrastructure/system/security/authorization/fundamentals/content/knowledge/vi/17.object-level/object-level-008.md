# Nested resource authorization: phân quyền cho tài nguyên lồng nhau

Ứng dụng quản lý dự án có đường dẫn:

```http
PATCH /tenants/A/projects/P-10/tasks/T-17/comments/C-99
```

Lan là thành viên dự án P-10 trong tenant A, có vai trò contributor và được sửa **bình luận do mình tạo**. Nhưng C-99 thực tế thuộc task T-99 trong P-20, và do Minh viết. Nếu backend chỉ lấy `commentId=C-99` rồi kiểm tra “Lan có role contributor”, Lan có thể sửa dữ liệu ngoài phạm vi dù URL trông như đang ở P-10/T-17.

Đây là một trường hợp điển hình của **Broken Object Level Authorization (BOLA)**, thường gặp dưới dạng **IDOR**: người gọi thay ID hoặc quan hệ trong request để thao tác trên một đối tượng cụ thể mà họ không được phép. Đường dẫn dài, ID ngẫu nhiên và việc đã đăng nhập không tự ngăn được lỗi.

**Nested resource authorization** là việc đánh giá quyền đối với **tài nguyên con** trong quan hệ với các **tài nguyên cha**, gồm tính hợp lệ của chuỗi liên kết, quyền của chủ thể theo phạm vi và quyền của **action thực** trên đối tượng đích. Bài học đặt trong nền tảng `SECURITY_AUTHORIZATION_FUNDAMENTALS`: phân quyền phải xét **subject–action–resource–context**, kết hợp RBAC, ABAC, quyền cấp đối tượng và tenant, đồng thời được thực thi ở **server**.

## 1. Tài nguyên lồng nhau là gì?

Một mô hình dữ liệu thường có cấu trúc:

```mermaid
flowchart TD
    T["Tenant A"] --> P["Project P-10"]
    P --> K["Task T-17"]
    K --> C["Comment C-42"]
    K --> F["Attachment F-7"]
    T --> P2["Project P-20"]
    P2 --> O["Task T-99"]
    U["Lan: project contributor"] -. "Membership ở P-10" .-> P
    A["Policy: comment.update"] -. "Kiểm tra owner và trạng thái" .-> C
```

Tùy sản phẩm, tài nguyên có thể gồm:

- `tenant → project → task → comment`;
- `organization → department → document → attachment`;
- `customer → order → line item`;
- `account → invoice → approval record`;
- `workspace → folder → file → file version`;
- `repository → issue → discussion → reaction`.

Tài nguyên con thường lưu một **khóa ngoại tới cha**: `comment.taskId`, `task.projectId`, `project.tenantId`. Vì vậy một comment không được xác định đầy đủ bởi đường dẫn mà client khai báo; phải tra cứu **quan hệ thật của comment trong database**.

### Các cấp kiểm tra khác nhau

| Câu hỏi | Ví dụ cần xác minh |
| --- | --- |
| **Danh tính** | Ai đang gọi API? Lan hay một worker thực hiện thay Lan? |
| **Action** | `comment.read`, `comment.update`, `comment.delete` hay `comment.create`? |
| **Tenant** | Project P-10 thực sự thuộc tenant A không? Lan có membership hợp lệ trong A không? |
| **Quan hệ cha–con** | T-17 thực sự thuộc P-10? C-42 thực sự thuộc T-17? |
| **Quyền trên cha** | Lan có thể truy cập task T-17 theo chính sách dự án/task không? |
| **Quyền trên con** | Lan có được **sửa C-42** không, hay chỉ được đọc? |
| **Ngữ cảnh** | Comment đã bị khóa/xóa chưa? Task đang mở hay đóng? Quyền vừa bị thu hồi không? |

Các điều kiện thường được kết hợp, nhưng **chính sách của sản phẩm quyết định chính xác quyền nào phải có trên cha**. Một tài liệu được chia sẻ trực tiếp có thể đọc được dù người nhận không được liệt kê nội dung thư mục cha. Ngược lại, nếu bình luận mang dữ liệu riêng tư của task, việc chỉ có quyền trên comment ID không được tự bỏ qua ranh giới của task.

## 2. Không nhầm quan hệ dữ liệu với quyền truy cập

Xét ba bản ghi:

```json
{
  "project": { "id": "P-10", "tenantId": "A" },
  "task": { "id": "T-17", "projectId": "P-10" },
  "comment": {
    "id": "C-42",
    "taskId": "T-17",
    "authorId": "user-binh",
    "visibility": "private"
  }
}
```

Lan thuộc P-10, vì vậy chuỗi tài nguyên **có thể hợp lệ**, nhưng Lan chưa chắc được xem hoặc sửa bình luận riêng tư của Bình.

Phân biệt ba nhận định:

1. **Quan hệ hợp lệ:** C-42 nằm trong T-17, T-17 nằm trong P-10, P-10 thuộc A.
2. **Quyền trên cha:** Lan được tham gia P-10 và xem T-17.
3. **Quyền trên con cho action:** Lan được đọc hoặc cập nhật **C-42 cụ thể** theo chính sách comment.

Chỉ bước (1) không đủ cho Permit. Bước (2) cũng không tự dẫn đến (3).

### Quyền có được kế thừa từ cha sang con?

Một số hệ thống **kế thừa quyền** từ thư mục hoặc dự án. Hệ thống khác cho phép đối tượng con có ACL riêng, quyền chia sẻ trực tiếp hoặc rule hạn chế.

| Mô hình | Ví dụ | Điều phải quy định rõ |
| --- | --- | --- |
| **Kế thừa đầy đủ theo chính sách** | Viewer của P-10 được đọc tất cả task công khai và comment của dự án | Có loại trừ dữ liệu riêng tư, restricted hoặc đã xóa không? |
| **Kế thừa có điều kiện** | Contributor của P-10 được tạo comment khi task đang mở | Có được sửa comment của người khác không? |
| **Quyền riêng trên con** | C-42 chỉ tác giả và moderator được đọc | Cha cho quyền đọc không được làm mất ràng buộc riêng |
| **Chia sẻ trực tiếp một con** | File F-7 được cấp grant đọc riêng | Grant có vượt ranh giới tenant hoặc yêu cầu an toàn khác không? |
| **Kế thừa bị chặn** | Folder bí mật không nhận quyền đọc chung từ workspace | Cần kiểm tra đặc tính “break inheritance” tường minh |

**Không có một quy tắc phổ quát rằng “được đọc cha thì được đọc mọi con” hoặc “phải có quyền đọc cha trước mọi hành động trên con”.** Hãy nêu hợp đồng nghiệp vụ và biến nó thành policy kiểm thử được. Nhưng dù có chia sẻ trực tiếp, ràng buộc tenant và quan hệ đối tượng vẫn cần được đánh giá.

## 3. Các lỗi BOLA/IDOR đặc trưng với nested resource

### Lỗi 1: chỉ dùng ID của con, bỏ qua đường dẫn cha

```ts
// SAI: resource ID có thể thuộc project/task khác.
router.patch("/projects/:projectId/tasks/:taskId/comments/:commentId",
  requireLogin,
  async (req) => {
    if (req.user.role !== "contributor") return forbidden();
    return db.comments.update({
      where: { id: req.params.commentId },
      set: { text: req.body.text },
    });
  });
```

Request thay `commentId` thành một ID của task khác có thể cập nhật trái quyền. Ngay cả khi role contributor hợp lệ ở P-10, **role đó không thể được áp cho mọi comment**.

### Lỗi 2: tin cha do client tự khai

```json
{
  "commentId": "C-42",
  "taskId": "T-17",
  "projectId": "P-10",
  "tenantId": "A"
}
```

Nếu C-42 thật sự thuộc T-99/P-20, các trường body không làm nó trở thành comment của T-17. Tương tự, `/tenants/A/...` trong URL **không chứng minh** user có membership tenant A.

### Lỗi 3: kiểm tra cha rồi bỏ qua quyền riêng của con

Một moderator hoặc project member có quyền xem task nhưng chưa chắc được **sửa comment do người khác tạo**. Nếu policy cho author sửa trong 15 phút sau khi tạo, phải kiểm tra `comment.authorId` và `comment.createdAtMs` từ database. Nếu chỉ kiểm tra `task.read` rồi cho `comment.update`, hệ thống bỏ qua quyền con.

### Lỗi 4: chỉ bảo vệ endpoint chi tiết

`GET /comments/C-42` có thể an toàn, nhưng `GET /tasks/T-17/comments`, GraphQL nested resolver `task.comments`, `/tasks/:id/export` hoặc search có thể trả cả comment riêng tư.

**Nested authorization phải áp dụng trên mọi đường trả dữ liệu hoặc gây tác động**, không chỉ trên một route được chọn.

### Lỗi 5: dùng ID khó đoán như cơ chế cấp quyền

UUID ngẫu nhiên làm khó đoán ID, nhưng ID vẫn có thể bị lộ qua email, trang danh sách, link chia sẻ, lịch sử trình duyệt hoặc log. Quyền phải được kiểm tra **mỗi lần truy cập**, không dựa vào khả năng đoán ID.

## 4. Mô hình quyết định theo chuỗi quan hệ

Một cách mô tả rõ cho action trên comment:

```text
PERMIT khi:
  subject đã xác thực
  AND subject có membership hợp lệ trong tenant của project
  AND project.tenantId == subject.tenantId
  AND task.projectId == project.id
  AND comment.taskId == task.id (nếu thao tác trên comment tồn tại)
  AND role tại project cho phép action tương ứng
  AND subject đủ quyền truy cập task theo policy
  AND điều kiện riêng trên comment cho phép action
  AND trạng thái/thời hạn/độ nhạy cảm phù hợp
  AND không có rule DENY bắt buộc

Nếu thiếu quan hệ hoặc căn cứ cho phép => không thực hiện action.
```

**Subject** là người dùng/service đã được xác thực. **Action** phải do handler xác định theo thao tác thực, không do client tự ghi `action=comment.read` khi đang gửi `PATCH`. **Resource** là comment hoặc parent task cụ thể; **Context** có thể gồm membership dự án, quyền task, trạng thái, thời gian server và bằng chứng ủy quyền.

| Yêu cầu | Role | Quan hệ | Kết quả theo policy minh họa |
| --- | --- | --- | --- |
| Lan đọc comment công khai trong task được phép xem | viewer P-10 | Đúng P-10/T-17/C-10 | ALLOW |
| Lan cập nhật comment do Bình tạo | contributor P-10 | Đúng chuỗi nhưng sai author | **DENY** |
| Lan cập nhật comment của mình trong 15 phút | contributor P-10 | Đúng chuỗi, task mở | ALLOW |
| Lan cập nhật comment của mình sau 15 phút | contributor P-10 | Đúng chuỗi nhưng quá hạn | **DENY** |
| Lan đọc comment riêng tư của Bình | contributor P-10 | Có quyền task nhưng không có quyền comment | **DENY** |
| Moderator P-10 xóa comment vi phạm | moderator P-10 | Đúng chuỗi và quyền `comment.delete` | ALLOW |
| Lan truy cập C-99 bằng URL sai task | contributor P-10 | C-99 thực tế thuộc T-99/P-20 | **Không thực thi** |
| Lan truy cập comment ở tenant B | contributor tenant A | Cross-tenant | **DENY** |

Policy minh họa cho phép moderator đọc comment riêng tư để kiểm duyệt. Trong một sản phẩm có chính sách riêng tư chặt hơn, moderator cũng có thể bị hạn chế và chỉ có đường truy cập được kiểm soát cho trường hợp điều tra.

## 5. Truy vấn dữ liệu phải ràng buộc chuỗi cha–con

Ví dụ này giả định các bảng:

```text
projects(id, tenant_id, state)
tasks(id, project_id, visibility, state)
comments(id, task_id, author_id, visibility, state, version)
project_memberships(user_id, project_id, role, active)
task_read_grants(user_id, task_id, revoked)
```

Một truy vấn **chỉ theo comment ID**:

```sql
-- KHÔNG ĐỦ: chỉ chứng minh comment tồn tại.
SELECT *
FROM comments
WHERE id = :commentId;
```

Truy vấn ràng buộc **đường quan hệ thật**:

```sql
-- Lấy đúng comment C thuộc task T, project P và tenant đã chọn.
-- Đây mới là bước xác thực đường quan hệ, CHƯA phải toàn bộ authz.
SELECT
  c.id AS comment_id,
  c.task_id,
  c.author_id,
  c.visibility AS comment_visibility,
  c.state AS comment_state,
  c.version AS comment_version,
  t.id AS task_id,
  t.visibility AS task_visibility,
  t.state AS task_state,
  p.id AS project_id,
  p.tenant_id,
  p.state AS project_state
FROM comments AS c
JOIN tasks AS t ON t.id = c.task_id
JOIN projects AS p ON p.id = t.project_id
WHERE c.id = :commentId
  AND c.task_id = :taskId
  AND t.id = :taskId
  AND t.project_id = :projectId
  AND p.id = :projectId
  AND p.tenant_id = :tenantId;
```

Nếu client cố gắn C-42 vào task T-17 trong khi quan hệ thật khác, truy vấn **không trả bản ghi**. Nhưng một kết quả khớp vẫn **chưa phải ALLOW**: tiếp tục kiểm tra membership của principal, quyền action trên task/comment, trạng thái và điều kiện nghiệp vụ.

### Không dùng `OR` nới lỏng ranh giới

Đoạn điều kiện dạng:

```sql
-- SAI: nhánh OR có thể bỏ qua giới hạn đường cha.
WHERE c.id = :commentId
  AND p.tenant_id = :tenantId
  OR c.author_id = :currentUserId;
```

có thể làm lọt comment ngoài tenant vì nhánh `OR` thứ hai không bị ràng buộc như ý. Cần thiết kế điều kiện đầy đủ, dấu ngoặc đúng và kiểm thử dữ liệu chéo tenant. **Quyền sở hữu comment không tự thay thế tenant isolation**.

### Query theo chuỗi hay nạp rồi kiểm tra?

Có hai cách triển khai thường gặp:

1. **Scoped query:** join/filter ở database để chỉ nạp những tài nguyên khớp chuỗi quan hệ, membership và phần policy có thể biểu diễn bằng SQL.
2. **Load then authorize:** nạp resource và các ancestor từ nguồn đáng tin, sau đó PDP kiểm tra toàn bộ quan hệ và quyền. Phải tránh trả dữ liệu hoặc tạo tác động phụ **trước khi** PEP quyết định.

Một hệ thống có thể kết hợp hai cách: scoped query loại bỏ sai tenant/parent, rồi policy engine kiểm tra ACL, role, trạng thái hoặc ngữ cảnh phức tạp. Khi dùng database Row-Level Security, chính sách cấp DB là lớp phòng vệ bổ sung, không bảo đảm tự động mọi action nghiệp vụ hoặc luồng file/worker đã đúng.

## 6. TypeScript: chính sách độc lập framework cho comment lồng trong task

Ví dụ sau chọn quy tắc nghiệp vụ rõ ràng:

- `project_viewer` được đọc các comment có visibility `members` trong task được phép đọc.
- `project_contributor` được đọc và tạo comment, chỉ được **sửa comment của mình trong 15 phút** khi task mở.
- `project_moderator` được đọc, tạo và xóa comment trong project, có thể xem comment `private` để kiểm duyệt.
- Comment `private` chỉ tác giả hoặc moderator được đọc; contributor không tự đọc của người khác.
- Task `private` chỉ người có quyền task cụ thể hoặc moderator được thao tác.
- Mọi action phải khớp đúng chuỗi tenant → project → task → comment; project phải còn hoạt động.
- Tạo comment là action trên **task cha chưa có comment ID**; sửa/xóa/đọc yêu cầu comment tồn tại và thuộc task đích.
- Client không được quyết định membership, vai trò, người tạo, thời điểm tạo hoặc quyền trên task.

### 6.1. Khai báo kiểu và ma trận permission

```ts
type CommentAction =
  | "comment.read"
  | "comment.create"
  | "comment.update"
  | "comment.delete";

type ProjectRole =
  | "project_viewer"
  | "project_contributor"
  | "project_moderator";

type Membership = {
  userId: string;
  tenantId: string;
  projectId: string;
  role: ProjectRole;
  active: boolean;
};

type Project = {
  id: string;
  tenantId: string;
  state: "active" | "archived";
};

type Task = {
  id: string;
  projectId: string;
  visibility: "members" | "private";
  state: "open" | "closed";
};

type Comment = {
  id: string;
  taskId: string;
  authorId: string;
  visibility: "members" | "private";
  state: "active" | "deleted";
  createdAtMs: number;
  version: number;
};

type VerifiedTaskAccess = {
  taskId: string;
  userId: string;
  canReadPrivateTask: boolean;
};

type Decision =
  | { effect: "ALLOW"; reason: "POLICY_MATCHED" }
  | { effect: "DENY"; reason: string };

const ROLE_ACTIONS: Record<ProjectRole, ReadonlySet<CommentAction>> = {
  project_viewer: new Set(["comment.read"]),
  project_contributor: new Set([
    "comment.read", "comment.create", "comment.update",
  ]),
  project_moderator: new Set([
    "comment.read", "comment.create", "comment.delete",
  ]),
};

const EDIT_WINDOW_MS = 15 * 60 * 1000;

function deny(reason: string): Decision {
  return { effect: "DENY", reason };
}
```

Đây là policy riêng cho ví dụ. Nhiều sản phẩm cho moderator sửa comment, cho contributor xóa comment của mình hoặc cho xem comment private theo ACL; những ngoại lệ đó phải được **định nghĩa tường minh**, không suy tự động từ tên role.

### 6.2. Hàm quyết định trên toàn chuỗi

```ts
function authorizeComment(input: {
  actorId: string;
  membership: Membership | null;
  project: Project | null;
  task: Task | null;
  comment: Comment | null; // null hợp lệ duy nhất khi create
  taskAccess: VerifiedTaskAccess | null;
  action: CommentAction;
  nowMs: number;
  requestedVisibility?: "members" | "private";
}): Decision {
  const {
    actorId, membership, project, task, comment,
    taskAccess, action, nowMs, requestedVisibility,
  } = input;

  if (!membership || !membership.active || !project || !task) {
    return deny("SCOPE_OR_MEMBERSHIP_UNAVAILABLE");
  }
  if (membership.userId !== actorId ||
      membership.tenantId !== project.tenantId ||
      membership.projectId !== project.id ||
      task.projectId !== project.id) {
    return deny("TENANT_OR_PARENT_RELATION_MISMATCH");
  }

  if (project.state !== "active") {
    return deny("PROJECT_NOT_ACTIVE");
  }
  if (ROLE_ACTIONS[membership.role]?.has(action) !== true) {
    return deny("ACTION_NOT_GRANTED");
  }

  // Với task private, membership project chưa đủ để thao tác.
  if (task.visibility === "private" &&
      membership.role !== "project_moderator") {
    const hasTaskAccess =
      taskAccess?.taskId === task.id &&
      taskAccess.userId === actorId &&
      taskAccess.canReadPrivateTask === true;
    if (!hasTaskAccess) return deny("TASK_ACCESS_DENIED");
  }

  if (!Number.isSafeInteger(nowMs) || nowMs <= 0) {
    return deny("INVALID_TRUSTED_TIME");
  }

  if (action === "comment.create") {
    if (comment !== null) return deny("CREATE_TARGET_MUST_BE_PARENT");
    if (task.state !== "open") return deny("TASK_NOT_OPEN");

    if (requestedVisibility !== "members" &&
        requestedVisibility !== "private") {
      return deny("INVALID_COMMENT_VISIBILITY");
    }
    if (requestedVisibility === "private" &&
        membership.role !== "project_moderator") {
      return deny("PRIVATE_COMMENT_CREATE_DENIED");
    }
    return { effect: "ALLOW", reason: "POLICY_MATCHED" };
  }

  // Mọi thao tác trên comment đã có phải xác minh quan hệ với task.
  if (!comment || comment.taskId !== task.id) {
    return deny("COMMENT_PARENT_MISMATCH");
  }
  if (comment.state !== "active") {
    return deny("COMMENT_NOT_ACTIVE");
  }

  if (action === "comment.read") {
    if (comment.visibility === "private" &&
        comment.authorId !== actorId &&
        membership.role !== "project_moderator") {
      return deny("COMMENT_VISIBILITY_DENIED");
    }
    return { effect: "ALLOW", reason: "POLICY_MATCHED" };
  }

  if (action === "comment.update") {
    if (task.state !== "open") return deny("TASK_NOT_OPEN");
    if (comment.authorId !== actorId) {
      return deny("NOT_COMMENT_AUTHOR");
    }
    if (!Number.isSafeInteger(comment.createdAtMs) ||
        nowMs < comment.createdAtMs ||
        nowMs - comment.createdAtMs > EDIT_WINDOW_MS) {
      return deny("EDIT_WINDOW_EXPIRED");
    }
    return { effect: "ALLOW", reason: "POLICY_MATCHED" };
  }

  // Chỉ moderator có "comment.delete" theo role matrix.
  if (action === "comment.delete") {
    return { effect: "ALLOW", reason: "POLICY_MATCHED" };
  }

  return deny("UNKNOWN_ACTION"); // Bảo vệ khi có action mới.
}
```

**Vì sao phải kiểm tra cả task và comment?** Một user có role contributor ở P-10, nhưng comment C-42 của task khác không được phép sửa. Chỉ kiểm tra `comment.authorId` cũng có thể thiếu an toàn nếu comment đã được chuyển sang tenant/project khác hoặc tài khoản bị loại khỏi project.

**Vì sao comment private có hai lớp?** Người có quyền trên task chưa chắc được xem lời bình riêng của người khác. Policy kiểm tra visibility của task rồi đến visibility của comment. Đối với comment public thuộc task private, policy ví dụ vẫn yêu cầu quyền task trước khi đọc comment.

**Giới hạn mô hình:** `taskAccess` phải do server tính cho **đúng actor và task**, không được lấy từ `req.body.canReadPrivateTask`. Kiểu `CommentAction` chỉ bảo vệ khi code tuân type; input runtime vẫn cần parse/mapping theo route. Nếu quyền private task cần thêm hạn dùng, purpose hay clearance, bổ sung rule ABAC tại đây.

## 7. PEP: endpoint phải nạp parent và child từ nguồn tin cậy

Ví dụ API cập nhật comment:

```http
PATCH /tenants/A/projects/P-10/tasks/T-17/comments/C-42
Content-Type: application/json

{ "text": "Nội dung chỉnh sửa" }
```

Một handler an toàn phải lấy **actor** từ phiên xác thực, nạp **chuỗi ancestor–child thật**, kiểm tra quyền `comment.update` và chỉ cập nhật trường được phép.

```ts
// Pseudocode TypeScript độc lập framework/ORM.
async function updateNestedComment(request: Request) {
  const principal = await authenticate(request);
  if (!principal) return unauthorized();

  // Cho cập nhật duy nhất nội dung, không cho sửa author/parent/tenant.
  const newText = parseAndValidateCommentText(request.body);
  if (!newText) return badRequest();

  try {
    return await db.transaction(async (tx) => {
      // Query ràng buộc comment -> task -> project -> tenant từ DB.
      const chain = await tx.comments.loadChainForUpdate({
        commentId: request.params.commentId,
        taskId: request.params.taskId,
        projectId: request.params.projectId,
        tenantId: request.params.tenantId,
      });
      if (!chain) return notFound();

      const membership = await tx.projectMemberships.findActive({
        userId: principal.id,
        tenantId: chain.project.tenantId,
        projectId: chain.project.id,
      });
      if (!membership) return forbidden();

      const taskAccess = await tx.taskAccess.loadVerified({
        userId: principal.id,
        taskId: chain.task.id,
        tenantId: chain.project.tenantId,
      });

      const decision = authorizeComment({
        actorId: principal.id,
        membership,
        project: chain.project,
        task: chain.task,
        comment: chain.comment,
        taskAccess,
        action: "comment.update", // Server cố định action thực.
        nowMs: Date.now(),
      });
      if (decision.effect !== "ALLOW") return forbidden();

      const updatedCount = await tx.comments.updateConditionally({
        id: chain.comment.id,
        taskId: chain.task.id,
        expectedVersion: chain.comment.version,
        expectedState: "active",
        text: newText,
      });
      if (updatedCount !== 1) {
        // Rollback hoặc kết thúc giao dịch không ghi thay đổi.
        return conflict();
      }

      await tx.audit.insert({
        actorId: principal.id,
        action: "comment.update",
        tenantId: chain.project.tenantId,
        projectId: chain.project.id,
        taskId: chain.task.id,
        commentId: chain.comment.id,
        result: "SUCCESS",
      });

      return ok({ commentId: chain.comment.id });
    });
  } catch (error) {
    await recordOperationalFailureSafely(error);
    return serviceUnavailable(); // Không biến lỗi thành Permit.
  }
}
```

Các helper `loadChainForUpdate`, `loadVerified`, `updateConditionally` và `db.transaction` là **pseudocode**, không phải API chính thức của một ORM. Một triển khai thực tế cần đảm bảo:

- `loadChainForUpdate` chỉ thành công khi toàn bộ khóa cha–con khớp, không ghép project từ URL với comment ID không liên quan.
- `membership` được nạp từ kho quyền có thẩm quyền; không chấp nhận role do client gửi.
- Quy tắc edit window, trạng thái task/comment và ACL được đánh giá trên dữ liệu nhất quán.
- Transaction/khóa/version phù hợp phải ngăn quyền hoặc quan hệ thay đổi **trước commit** nếu chính sách yêu cầu quyền còn hiệu lực tại mốc đó. Chỉ kiểm tra version của comment không tự xử lý thu hồi membership đồng thời.
- Khi update trả `0` do conflict, không ghi audit “SUCCESS”. Các nghĩa vụ audit bắt buộc phải có mức bảo đảm nhất quán với thao tác.
- Không cho cập nhật `taskId`, `authorId`, `tenantId`, `visibility` bằng endpoint update text. Những action thay quan hệ hoặc privacy phải có chính sách riêng.

### Tại sao không chỉ kiểm tra project ở đầu route?

Một số middleware kiểm tra `memberOfProject(projectId)` rồi cho mọi handler bên dưới chạy. Điều này **không đủ** cho `comment.update`, vì membership không cho biết comment thuộc task nào, có private không và người viết là ai. Middleware cha hữu ích để loại yêu cầu sớm, nhưng **PEP ở hành động con** vẫn phải kiểm tra điều kiện riêng.

## 8. Xử lý create: comment chưa có ID vẫn cần authorization

Khi tạo comment:

```http
POST /tenants/A/projects/P-10/tasks/T-17/comments
```

Chưa có comment để nạp từ database. **Resource đích của authorization** lúc này là task/collection sẽ chứa comment, cùng **thuộc tính comment dự định tạo**.

Quy trình:

1. Xác thực subject, xác minh membership trong tenant/project.
2. Nạp task thực, xác minh `task.projectId` và project.tenantId theo URL.
3. Kiểm tra action `comment.create` và quyền viết trên task cụ thể.
4. Kiểm tra task đang mở, visibility yêu cầu có được phép không, nội dung hợp lệ.
5. Trong transaction, tạo comment với `taskId` từ **task đã xác minh**, `authorId` từ principal, `createdAt` từ server, tenant suy ra từ parent.
6. Ghi audit/outbox nếu cần, chỉ trả ID mới sau khi tạo thành công.

```ts
// Không cho client quyết định parent hoặc author bằng JSON body.
const draft = {
  taskId: verifiedTask.id,
  authorId: authenticatedPrincipal.id,
  visibility: validatedVisibility,
  text: validatedText,
  createdAtMs: trustedNowMs,
};
```

**Không dùng** `req.body.taskId` hay `req.body.authorId` để gán parent/owner, ngay cả khi URL cũng có taskId. Nếu tạo comment riêng tư chỉ dành cho moderator, `requestedVisibility="private"` phải được policy xác nhận **trước khi insert**.

### Parent bị đổi hoặc xóa trong lúc tạo

Nếu task bị đóng hoặc xóa giữa kiểm tra và insert, ứng dụng cần bảo đảm thao tác thất bại hoặc được đánh giá lại theo contract. Foreign key bảo vệ tính tồn tại của parent nhưng **không tự bảo vệ** trạng thái `task.state=open` hoặc quyền actor. Dùng transaction, khóa hoặc điều kiện ghi nhất quán.

## 9. List, search, count và nested expansion

Một endpoint list có thể là đường rò rỉ lớn hơn endpoint chi tiết:

```http
GET /tenants/A/projects/P-10/tasks/T-17/comments
```

Ngay cả khi người dùng được đọc task, không thể tự suy ra họ được đọc **mọi comment** của task: có thể có comment private, pending moderation, deleted hoặc có nhãn nhạy cảm.

### Lọc quyền ngay ở truy vấn

SQL minh họa theo chính sách ở mục 6:

```sql
-- Giả định người gọi đã được xác thực.
-- :userId là principal đã xác minh; IDs trong URL vẫn cần ràng buộc.
SELECT c.id, c.task_id, c.author_id, c.visibility, c.text
FROM comments AS c
JOIN tasks AS t ON t.id = c.task_id
JOIN projects AS p ON p.id = t.project_id
JOIN project_memberships AS m
  ON m.project_id = p.id AND m.user_id = :userId
WHERE p.tenant_id = :verifiedTenantId
  AND p.id = :projectId
  AND p.state = 'active'
  AND t.id = :taskId
  AND t.project_id = p.id
  AND m.active = TRUE
  AND m.role IN ('project_viewer', 'project_contributor',
                 'project_moderator')
  AND c.state = 'active'
  AND (
    t.visibility = 'members'
    OR m.role = 'project_moderator'
    OR EXISTS (
      SELECT 1
      FROM task_read_grants AS g
      WHERE g.user_id = :userId
        AND g.task_id = t.id
        AND g.revoked = FALSE
    )
  )
  AND (
    c.visibility = 'members'
    OR c.author_id = :userId
    OR m.role = 'project_moderator'
  )
ORDER BY c.id
LIMIT :pageSize;
```

Truy vấn trên là **minh họa**, không thay thế toàn bộ policy: thực tế cần xét expiration của grant, giới hạn phân trang, trạng thái block, field masking, action `comment.read` và tính nhất quán phiên bản chính sách. Nếu quyền task có thuộc tính khác ngoài `task_read_grants`, điều kiện SQL phải được mở rộng tương ứng.

**Đừng lọc trên frontend.** Nếu database trả tất cả comment rồi trình duyệt ẩn comment private, dữ liệu đã rời server và đã bị lộ.

### Đếm, phân trang và metadata cũng là dữ liệu

Ngay cả khi không trả nội dung comment, các thành phần sau có thể tiết lộ thông tin:

- `COUNT(*)` tổng comment gồm cả private;
- số trang và cursor có thể suy ra số bản ghi ẩn;
- tên tác giả, snippet, thumbnail, thời điểm sửa/xóa;
- response lỗi tiết lộ một comment bí mật có tồn tại;
- kết quả search/autocomplete trên các comment chưa được phép đọc;
- file export, PDF, thông báo và cache chứa nội dung comment private.

Phạm vi dữ liệu dùng để **đếm, sắp xếp và phân trang** cần tương thích với tập bản ghi đã được cấp quyền. Chỉ che cột `text` không đủ nếu metadata cũng nhạy cảm.

## 10. Nested GraphQL, resolver và API gián tiếp

GraphQL có thể yêu cầu nhiều tầng trong một query:

```graphql
query {
  project(id: "P-10") {
    tasks {
      id
      comments {
        id
        authorId
        text
      }
    }
  }
}
```

Một resolver `project` được bảo vệ không tự làm các resolver `tasks` và `comments` an toàn, đặc biệt khi:

- nested resolver nhận ID khác hoặc nạp batch từ cache/DataLoader;
- comment có ACL/visibility riêng;
- field `text` có mức nhạy cảm khác metadata;
- có query trực tiếp `comment(id: "C-42")` bỏ qua đường cha;
- DataLoader được dùng chung xuyên request/tenant và trả cache của actor khác.

Nên kiểm tra policy ở lớp truy xuất hoặc resolver tương ứng **với từng tập resource**; đặt key cache gồm các yếu tố scope/authorization cần thiết, hoặc chỉ cache dữ liệu gốc phía server rồi **luôn lọc quyền trước khi trả**.

REST, GraphQL, RPC, WebSocket và background job phải có cùng ranh giới authorization cho action thực. Chặn trong một framework controller không bảo vệ tự động đường gọi khác đến cùng hàm dữ liệu.

## 11. Attachment, file và signed URL là resource con

Xét:

```text
Tenant A -> Project P-10 -> Task T-17
                            -> Attachment F-7
```

Một file có thể lưu ở object storage với key ngẫu nhiên. Nếu `GET /attachments/F-7/download` cấp signed URL cho bất cứ người nào biết ID file, bảo vệ của task đã bị bỏ qua.

Kiểm soát cần có:

1. Nạp attachment thật và quan hệ `attachment.taskId`.
2. Kiểm tra task/project/tenant mà attachment thuộc về.
3. Kiểm tra quyền `attachment.download` hoặc `task.attachment.read` theo chính sách (không tự suy từ `task.read` nếu mức rủi ro khác).
4. Xem xét classification/virus scan/state của file, thời hạn/đối tượng được phép dùng URL.
5. Chỉ cấp link hoặc stream file **sau khi Permit** và obligations bắt buộc hoàn tất.

Với link đã phát, cần thiết kế expiry/revocation và scope; một URL tải tồn tại lâu có thể tiếp tục được sử dụng sau khi membership bị thu hồi. Nếu yêu cầu bảo mật cần thu hồi tức thời, signed URL đơn thuần có thể chưa đủ; cần cơ chế kiểm tra tại đường tải hoặc thời hạn rất ngắn và quy trình thu hồi phù hợp.

### File đính kèm trong export bulk

Export một task có thể kéo theo comment và attachment. Quyền `task.read` không tự động cho phép đưa **mọi file và private comment** vào CSV/ZIP. Bộ tạo export phải kiểm tra đúng tập child resource và action export của từng loại dữ liệu, kể cả job chạy sau khi request gốc kết thúc.

## 12. Di chuyển, đổi parent, share và delete cascade

Nested authorization khó hơn khi **quan hệ cha–con được phép thay đổi**.

### Reparent/move là action riêng

Giả sử người dùng muốn chuyển task T-17 từ P-10 sang P-20:

```http
POST /tasks/T-17/move
Content-Type: application/json

{ "targetProjectId": "P-20" }
```

Không được coi đây chỉ là `task.update` đơn giản rồi cho thay `projectId` trong database. Cần kiểm tra:

- **Source:** actor có quyền `task.move_out` trên T-17/P-10 không?
- **Target:** actor có quyền `task.move_in` vào P-20 không?
- **Tenant:** chuyển cross-tenant có được phép không? Có cần quy trình đặc biệt không?
- **Descendants:** comments, attachments, ACL, grant và classification có phải thay đổi hoặc bị thu hồi không?
- **Atomicity:** chuỗi liên kết sau move phải nhất quán, không để một phần dữ liệu thuộc tenant cũ và phần khác thuộc tenant mới.

Một grant đọc comment cũ có thể không còn hợp lệ sau khi task chuyển parent. Cache quyền, link chia sẻ và audit phải phản ánh chuyển đổi theo chính sách.

### Xóa parent và tác động lên child

Quyền `project.delete` có thể kéo theo xóa tasks, comments và attachments. Cần xác định **action xóa cha có bao gồm cascade không**, có cần xác nhận/approval bổ sung, và có đối tượng nào được giữ lại theo chính sách lưu trữ. Không thực hiện xóa cascade chỉ vì database có cấu hình `ON DELETE CASCADE` mà không đánh giá tác động nghiệp vụ.

### Chia sẻ một child

Chia sẻ file F-7 trực tiếp cho người dùng ngoài dự án không nhất thiết phải cấp quyền xem toàn bộ task. Nhưng cũng không được tùy tiện bỏ tenant boundary. Policy phải quy định rõ **grant nào**, phạm vi child nào, thời hạn, quyền downstream nào, và người nhận có được xem metadata/ancestor hay không.

## 13. Đồng thời, transaction và deny by default

Một request có thể trải qua:

```text
T1: Lan được phép cập nhật C-42 ở T-17/P-10.
T2: Admin chuyển T-17 sang P-20 hoặc thu hồi membership của Lan.
T3: Request T1 cập nhật C-42 theo dữ liệu quyền cũ.
```

Nếu chính sách yêu cầu quyền còn hợp lệ **khi commit**, chỉ kiểm tra ban đầu rồi ghi không điều kiện là chưa đủ.

Các cơ chế phù hợp tùy kho dữ liệu:

- Transaction với mức nhất quán phù hợp; khóa những bản ghi quan hệ cần bảo vệ.
- Version cho comment, task, project hoặc dữ liệu membership/ACL nếu chúng có thể thay đổi.
- Câu lệnh `UPDATE ... WHERE` ràng buộc ID, trạng thái và version.
- Re-evaluate authorization trong cùng phạm vi transaction nếu cần.
- Transactional outbox cho event thay đổi và audit phải đi cùng commit.
- Retry có idempotency và đánh giá lại quyền sau conflict, không dùng Permit đã cũ.

**Deny by default / fail closed:** nếu không tải được ancestor, membership, ACL hoặc policy service lỗi, không coi dữ liệu thiếu là công khai. Phản hồi có thể là `404`, `403` hoặc lỗi vận hành như `503` tùy nguyên nhân, nhưng **không được thực thi action**.

### Chọn 403 hay 404

- `401 Unauthorized` (theo HTTP semantics) thường dùng khi chưa xác thực hợp lệ.
- `403 Forbidden` phù hợp khi đã xác thực nhưng thiếu quyền.
- `404 Not Found` có thể dùng cho ID không tồn tại, sai chuỗi quan hệ hoặc để tránh tiết lộ sự tồn tại của resource ngoài quyền, theo hợp đồng API.
- `409 Conflict` phù hợp khi version/trạng thái đổi và yêu cầu không thể áp dụng.
- `503 Service Unavailable` hoặc lỗi tương đương khi nguồn đánh giá quyền không khả dụng.

Đừng dùng khác biệt giữa `403` và `404` để tiết lộ “comment tồn tại nhưng bạn không được phép đọc” nếu chính sách cần che giấu sự tồn tại. Trên mọi mã lỗi, response cũng không được lộ nội dung, author hoặc metadata ngoài quyền.

## 14. Kiểm thử nested authorization: thay đổi một ID mỗi lần

Một bộ test BOLA tốt cần **hai tenant, nhiều project, nhiều task và nhiều comment**; nếu chỉ test admin đọc dữ liệu của chính mình sẽ bỏ qua lỗi lồng nhau.

Fixture minh họa:

```text
Tenant A
  P-10: Lan = contributor, Bình = contributor,
        Mai = moderator
    T-17: open, members
      C-41: author Lan, members, vừa tạo
      C-42: author Bình, private, vừa tạo
      C-43: author Lan, members, tạo 30 phút trước
    T-18: private, Lan không có task grant
      C-44: author Bình, members
  P-20: Lan không có membership
    T-99: open, members
      C-99: author Minh, members

Tenant B
  P-30
    T-30
      C-30
```

| Ca | Yêu cầu | Kỳ vọng |
| --- | --- | --- |
| 1 | Lan đọc C-41 theo P-10/T-17 | **ALLOW** |
| 2 | Lan sửa C-41 trong 15 phút | **ALLOW** nếu task còn mở |
| 3 | Lan sửa C-43 sau 30 phút | **DENY** do hết edit window |
| 4 | Lan đọc C-42 private của Bình | **DENY** |
| 5 | Mai là moderator P-10 đọc C-42 private | **ALLOW** theo policy ví dụ |
| 6 | Lan cập nhật C-42 do Bình tạo | **DENY** |
| 7 | Lan xóa C-41 dù là author nhưng role không có delete | **DENY** theo role matrix |
| 8 | Mai xóa C-42 thuộc P-10/T-17 | **ALLOW** theo chính sách moderator |
| 9 | Lan sửa C-41 nhưng đổi `taskId` trên URL sang T-99 | **Không cập nhật** vì sai chuỗi |
| 10 | Lan sửa C-99/P-20 với role contributor của P-10 | **DENY** |
| 11 | Lan đọc C-30 tenant B | **DENY** |
| 12 | Lan đọc C-44 thuộc task private không có grant | **DENY** |
| 13 | Lan tạo comment mới ở T-17, visibility members | **ALLOW** nếu input hợp lệ |
| 14 | Lan tạo comment mới ở T-17, visibility private | **DENY** nếu chỉ moderator được tạo private |
| 15 | Viewer P-10 cố tạo comment | **DENY** |
| 16 | Task T-17 chuyển sang closed rồi Lan sửa/tạo | **DENY** |
| 17 | Client gửi `authorId=Lan` trong body sửa C-42 | **Không tăng quyền** |
| 18 | Client gửi `tenantId=A` nhưng comment thực tế ở B | **DENY** |
| 19 | API list comments T-17 cho Lan | Không lộ C-42 private của Bình |
| 20 | `COUNT(*)` hoặc pagination T-17 | Không lộ số lượng private trái policy |
| 21 | GraphQL `task.comments` trả C-42 private cho Lan | Phải bị lọc hoặc từ chối |
| 22 | API file attachment của T-18 private | Không cấp signed URL khi thiếu quyền |
| 23 | Hai request update C-41 cùng version | Không ghi đè trái điều kiện |
| 24 | Quyền Lan bị thu hồi trước commit | Không commit trái chính sách nhất quán |
| 25 | Task T-17 chuyển sang P-20 khi update đang xử lý | Không cập nhật với scope cũ nếu không còn hợp lệ |
| 26 | PDP/database membership timeout | Fail closed, không cập nhật hay trả dữ liệu |
| 27 | Batch delete gồm C-41 và C-99 | Không xóa C-99 ngoài scope |
| 28 | Worker export task kéo theo comment private | Không đưa comment ngoài quyền vào file |
| 29 | Resource đã soft-delete | Không trả hay cập nhật như bản đang active |
| 30 | Client thử ID không tồn tại và ID ngoài quyền | Phản hồi không tạo oracle tiết lộ resource nếu chính sách yêu cầu |

### Test API minh họa

```ts
test("đổi parent ID trong URL không cho sửa child khác scope", async () => {
  const response = await api.patch(
    "/tenants/A/projects/P-10/tasks/T-17/comments/C-99",
  ).asUser("user-lan").withBody({ text: "new text" });

  expect(response.status).not.toBe(200);
  expect(await comments.textOf("C-99")).not.toBe("new text");
});

test("không được sửa comment của người khác trong cùng task", async () => {
  const response = await api.patch(
    "/tenants/A/projects/P-10/tasks/T-17/comments/C-42",
  ).asUser("user-lan").withBody({ text: "changed" });

  expect(response.status).toBe(403);
  expect(await comments.textOf("C-42")).not.toBe("changed");
});

test("list không lộ comment private ngoài quyền", async () => {
  const response = await api.get(
    "/tenants/A/projects/P-10/tasks/T-17/comments",
  ).asUser("user-lan");

  expect(response.status).toBe(200);
  expect(response.body).not.toContain("C-42");
});
```

Đây là pseudocode kiểm thử; fixture, helper và status cụ thể phụ thuộc API. Với request bị từ chối, hãy kiểm tra **database, response, cache, file, outbox và audit** để chắc chắn không có tác động phụ ngoài quyền.

## 15. Audit và phát hiện truy cập trái phép theo chuỗi resource

Audit event nên cho phép điều tra **chính xác chủ thể đã yêu cầu hành động nào trên tài nguyên thuộc chuỗi cha nào**.

```json
{
  "actorId": "user-lan",
  "tenantId": "A",
  "action": "comment.update",
  "resourceType": "comment",
  "resourceId": "C-42",
  "claimedProjectId": "P-10",
  "claimedTaskId": "T-17",
  "verifiedProjectId": "P-10",
  "verifiedTaskId": "T-17",
  "decision": "DENY",
  "reasonCode": "NOT_COMMENT_AUTHOR",
  "policyVersion": "nested-access-v4",
  "correlationId": "req-642"
}
```

Chỉ ghi `verifiedProjectId`/`verifiedTaskId` khi chúng đã được xác minh bằng dữ liệu tin cậy; nếu đường URL sai chuỗi, không được tự coi ID client gửi là thông tin đã xác thực. Cũng cần cân nhắc **không ghi ID resource nhạy cảm ngoài quyền** vào kênh log mà nhiều người xem được.

Audit có thể hỗ trợ phát hiện các dấu hiệu:

- Một chủ thể thử nhiều comment ID hoặc đổi `taskId`/`projectId` liên tục.
- Request Deny do `TENANT_OR_PARENT_RELATION_MISMATCH` tăng đột biến.
- Một role cố gọi `comment.delete`, `attachment.download` hay `task.move` ngoài thẩm quyền.
- Các bản ghi bị chỉnh sửa mà không có audit action tương ứng.
- Cache/list/search trả dữ liệu ngoài phạm vi theo các kiểm thử hồi quy.

Ghi audit **không thay thế PEP**: log lại một lần dữ liệu đã bị đọc lộ không sửa được hậu quả. Audit cũng là dữ liệu nhạy cảm và phải có chính sách truy cập/retention riêng.

## 16. Bài tập tình huống

Một nền tảng chăm sóc khách hàng có cấu trúc:

```text
tenant -> customer -> ticket -> internal_note
```

Chính sách:

- Agent thuộc tenant A được đọc ticket do mình phụ trách.
- `ticket.read` không tự cho quyền đọc mọi `internal_note`.
- Note `public` có thể đọc khi có quyền ticket; note `supervisor_only` chỉ supervisor được đọc.
- Agent được tạo note `public` trên ticket đang mở.
- Agent được sửa note của mình trong 10 phút; supervisor có quyền `note.delete` riêng.
- Không action nào được vượt tenant hoặc liên kết sai customer/ticket/note.
- Tất cả thao tác được kiểm tra ở server; hệ thống fail closed khi thiếu dữ liệu quyền.

Dữ liệu:

| Đối tượng | Quan hệ |
| --- | --- |
| An | Agent tenant A, phụ trách ticket TK-10 |
| Bình | Agent tenant A, phụ trách TK-20 |
| Mai | Supervisor tenant A |
| TK-10 | Customer CU-1, tenant A |
| TK-20 | Customer CU-2, tenant A |
| TK-30 | Customer CU-3, tenant B |
| N-10 | Note public, do An tạo, thuộc TK-10 |
| N-11 | Note supervisor_only, do Mai tạo, thuộc TK-10 |
| N-20 | Note public, do Bình tạo, thuộc TK-20 |

**Hãy quyết định:**

| Hành động | Kết quả kỳ vọng |
| --- | --- |
| An đọc N-10 qua CU-1/TK-10 | **ALLOW** nếu quyền ticket hợp lệ |
| An đọc N-11 qua CU-1/TK-10 | **DENY** vì note supervisor_only |
| An cập nhật N-20 bằng URL gắn sai vào TK-10 | **Không thực thi** do sai quan hệ cha–con |
| An cập nhật N-10 sau 20 phút | **DENY** vì quá thời gian |
| An tạo note public trên TK-10 đang mở | **ALLOW** |
| An tạo note trên TK-20 do Bình phụ trách | **DENY** nếu không có quyền trên ticket |
| Mai xóa N-11 trong tenant A | **ALLOW** nếu có quyền supervisor và điều kiện khác đúng |
| Mai gọi note thuộc tenant B bằng role supervisor tenant A | **DENY** |
| An gọi API list của TK-10 | **Không được nhận N-11** |
| Worker export ticket TK-10 kèm internal notes | Chỉ xuất những note được phép theo action export và policy |
| API không xác minh được note.ticketId vì database lỗi | **Không thực thi**, xử lý lỗi vận hành phù hợp |

**Câu hỏi nâng cao:** Nếu quản trị viên di chuyển TK-10 từ customer CU-1 sang CU-2, một link cũ tới N-10 còn được sử dụng không?

**Gợi ý:** Phải nạp lại quan hệ hiện tại và kiểm tra quyền ở **đường cha mới**. Link cũ không tự hợp lệ chỉ vì từng được cấp phép. Cần rà soát grant, cache, audit và thời điểm hiệu lực của việc chuyển để tránh truy cập dựa trên scope đã cũ.

## Ghi nhớ

**Nested resource authorization** yêu cầu kiểm tra **đúng chuỗi quan hệ cha–con** và **quyền trên action cùng đối tượng đích**, không chỉ ID của child hay role trên một parent. Đường URL nhiều cấp không phải bằng chứng quan hệ; phải nạp project/task/comment (hoặc cấu trúc tương tự) từ nguồn đáng tin và áp chính sách RBAC, ABAC, tenant isolation, ownership/ACL cùng trạng thái resource. Các đường **create, read, update, delete, list, search, attachment, export, GraphQL, worker và move** đều có thể gây BOLA/IDOR nếu bỏ kiểm tra. Thực thi ở server, deny by default, xử lý đồng thời nhất quán, kiểm thử nhiều ID/scope/tenant và ghi audit có kiểm soát là những phần không thể thiếu.
