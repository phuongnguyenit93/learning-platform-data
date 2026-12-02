# Permission theo resource — Phân quyền trên từng đối tượng tài nguyên

Trong học phần **SECURITY_AUTHORIZATION_FUNDAMENTALS**, phân quyền trả lời câu hỏi: **subject** nào được thực hiện **action** nào trên **resource** nào, dưới **context** nào? Bài học **Permission theo resource** trong chương **Permission model** tập trung vào việc mô hình hóa và thực thi quyền trên **một đối tượng cụ thể**, thay vì chỉ hỏi người dùng có một role hoặc quyền chức năng chung hay không.

Ví dụ, Lan có quyền `document:update` trên tài liệu `doc_17` không có nghĩa Lan được sửa `doc_18`; một `tenant_admin` của tổ chức A không tự nhiên có quyền trên tài nguyên của tổ chức B. Hệ thống phải kiểm tra đúng tài liệu, tenant, quan hệ sở hữu/ACL và trạng thái hiện tại ở **server**.

> **Ý chính:** Quyền theo resource là ràng buộc quyền vào **đối tượng hoặc tập đối tượng được xác định rõ**. Một lần xác thực thành công hay một role cấp tenant không tự động cho phép mọi thao tác trên mọi resource.

## 1. Permission, grant và quyết định trên resource

Cần phân biệt ba khái niệm:

| Khái niệm | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Permission (loại quyền)** | `document:read`, `document:update`, `document:share` | Hành động được đặt tên chuẩn, gắn với loại tài nguyên |
| **Grant / assignment (việc cấp quyền)** | Cho `user:lan` quyền `document:read` trên `document:17` | Bản ghi hoặc quan hệ chỉ rõ **ai** được làm gì **ở đâu** |
| **Authorization decision (quyết định)** | `Permit` cho Lan đọc `doc_17` lúc 10:00, sau khi xét tenant, trạng thái và policy | Kết quả đánh giá yêu cầu thực tế; có thể thay đổi khi dữ liệu/policy đổi |

Một mô hình khái niệm:

```text
Request:
  subject = user:lan
  action  = document:read
  resource = document:doc_17
  context = { tenant: org_a, time: server_time, authn: verified }

Grant:
  grantee = user:lan
  permission = document:read
  object = document:doc_17

Decision:
  evaluate(subject, action, resource, context, policy)
  => Permit | Deny | NotApplicable | Indeterminate
```

**Grant không đồng nghĩa quyết định.** Dù bản ghi grant còn trong DB, quyền vẫn có thể bị chặn khi tài khoản đã khóa, tài nguyên bị xóa/lưu trữ, membership tenant hết hạn, policy đổi hoặc điều kiện MFA không đáp ứng.

### Quyền theo loại tài nguyên khác quyền trên một đối tượng

- `document:read` là tên **action/permission** cho loại document.
- `document:read + resourceId=doc_17` là **yêu cầu truy cập cụ thể**.
- `tenant_admin@org_a` là một **role assignment có phạm vi**, có thể được policy cho phép thao tác trên một số tài liệu của org_a.
- `group:editors@folder_5 -> document:read` có thể tạo quyền **kế thừa** tới tài liệu con, nếu chính sách cho phép.

Không nên gộp các khái niệm đó thành một cờ `isAdmin` hoặc một boolean `canEdit` trên frontend.

## 2. Vì sao chỉ kiểm tra role chưa đủ?

Giả sử ứng dụng tài liệu có hai tenant và ba resource:

| Resource | Tenant thật | Owner | Quyền đặc biệt |
| --- | --- | --- | --- |
| `doc_17` — kế hoạch nhóm | `org_a` | Lan | Lan chia sẻ quyền đọc cho Minh |
| `doc_18` — báo cáo mật | `org_a` | Huy | Không có grant cho Minh |
| `doc_19` — hợp đồng | `org_b` | Mai | Chỉ thành viên org_b được truy cập |

Minh là `editor` trong org_a. Nếu API chỉ kiểm tra `role === "editor"` thì Minh có thể sửa cả `doc_18`, dù không có quyền trên tài liệu đó. Nếu backend chỉ kiểm tra `document.id` mà không đối chiếu tenant thật, một ID thuộc org_b cũng có thể bị truy cập.

Các lỗi này thường được gọi là **BOLA (Broken Object Level Authorization)** hoặc **IDOR (Insecure Direct Object Reference)**: caller đổi ID đối tượng để truy cập resource không thuộc phạm vi được phép. Khi dùng action quản trị vượt cấp còn có thể xuất hiện **BFLA (Broken Function Level Authorization)**.

Một cách hình dung:

```mermaid
flowchart LR
    U[Minh - editor tại org_a] --> P{Kiểm tra quyền}
    P -->|doc_17 có grant read| A[Permit read doc_17]
    P -->|doc_18 không có quan hệ quyền| B[Deny doc_18]
    P -->|doc_19 thuộc org_b| C[Deny doc_19]
```

Một role chỉ nên là **một đầu vào** của quyết định, bên cạnh action, resource, tenant, quan hệ và context. Nếu sản phẩm thực sự có một quyền rộng như `document:read-all@tenant`, quyền đó phải được mô hình hóa và kiểm soát **tường minh**, không phát sinh vô ý từ tên role.

## 3. Các cách biểu diễn permission theo resource

### 3.1. ACL — Access Control List

Mỗi resource có các bản ghi quyền cho user hoặc group:

```text
resource = doc_17 (tenant=org_a)
  owner: user:lan
  ACL:
    user:minh   -> document:read
    group:qa    -> document:read
    user:phuong -> document:update
```

ACL dễ hiểu với hệ thống tài liệu, thư mục và chia sẻ đối tượng. Tuy nhiên, số bản ghi có thể tăng lớn; phải quản lý **thu hồi, hiệu lực, group membership, chỉ mục truy vấn và quyền sửa ACL**.

### 3.2. RBAC có phạm vi resource

Role cho biết một tập permission, còn **role assignment** gắn với phạm vi:

```text
role: project_editor
  permissions: document:read, document:update

assignments:
  user:minh -> project_editor @ project_7
  user:mai  -> viewer         @ project_8
```

Nếu `doc_17` thuộc project_7, Minh có thể có quyền theo chính sách project. Nhưng **không** suy ra role tại project_7 áp dụng cho project_8, hay vai trò `editor` được áp dụng cho mọi tài liệu thuộc tenant.

### 3.3. ReBAC — Relationship-Based Access Control

Quyền đến từ quan hệ trong đồ thị:

```text
user:minh --member_of--> group:qa
group:qa --viewer_of--> folder:5
document:17 --child_of--> folder:5
```

Policy có thể nói người xem folder được đọc document con. Khi group, folder hoặc quan hệ parent thay đổi, quyền suy diễn trên document cũng thay đổi. Không thể chỉ kiểm tra ACL trực tiếp của document.

### 3.4. ABAC và kiểm tra ngữ cảnh

Một rule trên đối tượng có thể phụ thuộc thêm thuộc tính:

```text
Permit document:read khi:
  actor.accountStatus == active
  AND actor có membership hiệu lực tại resource.tenantId
  AND (actor là owner OR có grant phù hợp)
  AND resource.state == active
  AND resource.classification <= actor.clearance
```

`classification` và `clearance` là ví dụ có ý nghĩa tùy policy; không được coi việc thiếu thuộc tính là mức ít hạn chế hơn.

**Thực tế:** hệ thống thường kết hợp RBAC, ACL/ReBAC và ABAC. Không có mô hình nào tự xử lý đầy đủ các yêu cầu khác nếu thiếu chính sách liên kết.

## 4. Thiết kế tên action và phạm vi quyền rõ ràng

Một hệ thống tài liệu có thể dùng các action:

| Action | Tác động | Có được suy từ `read` không? |
| --- | --- | --- |
| `document:read-summary` | Xem metadata cho phép | Không mặc định |
| `document:read-content` | Đọc nội dung chi tiết | Không |
| `document:update` | Sửa nội dung | Không |
| `document:delete` | Xóa | Không |
| `document:share` | Tạo grant/lời mời | Không |
| `document:revoke-share` | Thu hồi grant | Không |
| `document:transfer-owner` | Đổi chủ sở hữu | Không |
| `document:export` | Tải hoặc xuất nội dung | Không |

Trong một policy cụ thể, `read-content` có thể bao gồm quyền xem summary; hoặc ngược lại, hai action hoàn toàn độc lập. **Phải khai báo quan hệ đó rõ ràng**, không để code suy luận bằng so sánh chuỗi gần giống.

### Quyền theo resource có thể giới hạn độ sâu

Ví dụ grant:

```json
{
  "grantee": { "kind": "user", "id": "usr_minh" },
  "action": "document:read-content",
  "scope": {
    "resourceType": "document",
    "resourceId": "doc_17",
    "tenantId": "org_a"
  },
  "validUntil": "2026-12-01T00:00:00Z"
}
```

Không coi grant đó là quyền đọc `doc_18`, đọc mọi tài liệu trong org_a hoặc sửa/chia sẻ `doc_17`. Trường `tenantId` là một phần định danh phạm vi, nhưng phải được **đối chiếu với tenant thật do server tải**, không tin nguyên payload do người dùng gửi.

## 5. Nguồn dữ liệu và cách tổ chức quan hệ quyền

Một lược đồ đơn giản:

```text
users
  id, account_status

tenant_memberships
  tenant_id, user_id, role, active, authz_version

documents
  id, tenant_id, owner_id, project_id, state,
  classification, authz_version

resource_grants
  id, tenant_id, resource_type, resource_id,
  principal_type, principal_id, action, effect,
  expires_at, revoked_at, grant_version
```

Đây là cấu trúc **minh họa**, không phải schema bắt buộc. Đối với ReBAC có kế thừa, hệ thống cần thêm bảng/đồ thị quan hệ và quy tắc truy vấn hiệu lực; với sản phẩm quy mô lớn có thể dùng một authorization service chuyên dụng.

**Những ràng buộc tối thiểu cần thiết:**

1. Mỗi grant tham chiếu chính xác **một phạm vi tài nguyên và tenant** (hoặc một phạm vi tập hợp đã định nghĩa rõ).
2. Người được cấp quyền có **principal type**; user và group ID không bị lẫn namespace.
3. `action` chỉ lấy từ tập hành động hợp lệ theo loại resource.
4. Trạng thái `revoked`, hết hạn hoặc bị vô hiệu hóa được diễn giải nhất quán.
5. Việc ghi grant phải kiểm tra quyền `share/grant` của actor và ngăn cấp vượt thẩm quyền.
6. Có cơ chế cập nhật `authz_version` hoặc invalidation khi grant/owner/tenant/quan hệ thay đổi.
7. Các ràng buộc và chỉ mục tránh grant trùng, tranh chấp ghi, dữ liệu mồ côi hoặc grant xuyên tenant sai chính sách.

**Danh sách grant rỗng** chỉ có ý nghĩa “không có quyền ACL bổ sung” nếu đây là kết quả tải **đầy đủ, đáng tin**. PIP timeout hoặc đọc thiếu một phần không được âm thầm chuyển thành danh sách rỗng rồi cho phép qua một nhánh khác.

## 6. Chính sách minh họa: vai trò đặt trần, ACL xác định đối tượng

Để thấy hai lớp kiểm tra, xét ứng dụng tài liệu nhiều tenant với quy định **giả định**:

1. Actor đã xác thực, account `active` và có membership `active` tại **tenant thật** của document.
2. Document ở trạng thái `active`; dữ liệu ACL và membership phải đủ mới.
3. Role tại tenant đặt **trần action**: `viewer` được `read`; `editor` được `read/update`; `tenant_admin` được `read/update/share`.
4. Role **không tự cấp quyền trên mọi document**. Để vượt qua cổng resource, actor phải là owner, có grant `allow` áp dụng cho action, hoặc (với document `internal`) có role `tenant_admin` và action `read/update`.
5. Grant `deny` hiệu lực trên resource/action **thắng** các grant allow và quyền owner/admin ngầm trong policy này.
6. Document `restricted` không được tự mở bởi role `tenant_admin`; cần owner hoặc grant `allow` phù hợp, không bị deny.
7. `document:share` là action riêng, chỉ dành cho role `tenant_admin` **và** owner hoặc người có grant share; **chưa** tự cho phép cấp grant tùy ý. Việc cấp grant phải được policy riêng kiểm tra loại quyền và người nhận.
8. Không chứng minh được các thuộc tính cần thiết → không `Permit`. Với PIP lỗi, có thể dùng `Indeterminate` để phân biệt với `Deny`.

Ma trận **trần role** minh họa:

| Tenant role | `read` | `update` | `share` |
| --- | :---: | :---: | :---: |
| `viewer` | Có thể | Không | Không |
| `editor` | Có thể | Có thể | Không |
| `tenant_admin` | Có thể | Có thể | Có thể |

Chữ “có thể” ở đây nghĩa là **phải vượt qua cả cổng resource và những điều kiện khác**. Một editor không tự sửa mọi document; một viewer là owner cũng không tự có quyền update trong policy ví dụ. Chính sách khác có thể cho owner thêm quyền mà không dựa trên role, nhưng phải được mô tả rõ trước khi triển khai.

### Thứ tự đánh giá quan trọng

```mermaid
flowchart TD
    A[Request: subject, action, document] --> B{Principal, tenant membership và resource hợp lệ?}
    B -->|Không / thiếu| X[Deny hoặc Indeterminate]
    B -->|Có| C{Role cho phép action?}
    C -->|Không| X
    C -->|Có| D{Có ACL deny hiệu lực?}
    D -->|Có| X
    D -->|Không| E{Owner / allow ACL / ngoại lệ admin internal?}
    E -->|Không| X
    E -->|Có| F[Permit có điều kiện]
```

Nếu policy engine có thuật toán kết hợp `deny-overrides`, cần kiểm tra ngữ nghĩa cụ thể của nó, nhất là với `Indeterminate` hoặc dữ liệu thiếu. Sơ đồ diễn giải chính sách ứng dụng minh họa, **không phải quy tắc bất biến của mọi công cụ RBAC/ABAC**.

## 7. Ví dụ TypeScript: đánh giá đúng document và tenant

Để code dễ kiểm chứng, sử dụng TypeScript và một hàm policy thuần, **không** tin client gán role, group, ACL hoặc tenant. Các dữ liệu được nạp và xác minh bởi server trước khi gọi hàm.

### Kiểu dữ liệu và giới hạn action

```ts
type Action = "document:read" | "document:update" | "document:share";
type TenantRole = "viewer" | "editor" | "tenant_admin";
type Effect = "Permit" | "Deny" | "Indeterminate";

type Actor = {
  id: string;
  accountStatus: "active" | "disabled";
};

type Membership = {
  tenantId: string;
  role: TenantRole;
  active: boolean;
  groupIds: readonly string[]; // membership nhóm từ server
  authzVersion: number;
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  state: "active" | "archived";
  classification: "internal" | "restricted";
  authzVersion: number;
};

type PrincipalRef =
  | { kind: "user"; id: string }
  | { kind: "group"; id: string };

type Grant = {
  resourceId: string;
  tenantId: string;
  principal: PrincipalRef;
  action: Action;
  effect: "allow" | "deny";
  revoked: boolean;
  expiresAtMs: number | null;
};

type AclSnapshot =
  | { kind: "complete"; entries: readonly Grant[] }
  | { kind: "unavailable" };

type Decision =
  | { effect: "Permit"; reason: "RESOURCE_ALLOWED" }
  | {
      effect: "Deny";
      reason: "INACTIVE" | "WRONG_TENANT" | "ROLE_CAP" |
              "EXPLICIT_DENY" | "NO_RESOURCE_PERMISSION";
    }
  | { effect: "Indeterminate"; reason: "ACL_UNAVAILABLE_OR_INVALID" };

const ROLE_ACTIONS: Record<TenantRole, ReadonlySet<Action>> = {
  viewer: new Set(["document:read"]),
  editor: new Set(["document:read", "document:update"]),
  tenant_admin: new Set([
    "document:read", "document:update", "document:share"
  ]),
};
```

Các kiểu TypeScript **không** tự validate dữ liệu runtime. Dữ liệu từ DB/PIP phải được kiểm tra enum, ID, trạng thái, version, hạn dùng và nguồn trước khi đưa vào `Actor`, `Membership`, `Document`, `AclSnapshot`. Trạng thái `kind: "complete"` phải do lớp tải ACL đáng tin đặt sau khi truy vấn hoàn tất; client không được tự gửi.

### Hàm policy theo resource

```ts
function decideDocumentAction(
  actor: Actor,
  membership: Membership | null,
  document: Document,
  action: Action,
  snapshot: AclSnapshot,
  nowMs: number
): Decision {
  if (actor.accountStatus !== "active" || document.state !== "active") {
    return { effect: "Deny", reason: "INACTIVE" };
  }

  // Phạm vi phải đến từ tenant thật của document và membership hiện hành.
  if (
    membership === null ||
    !membership.active ||
    membership.tenantId !== document.tenantId
  ) {
    return { effect: "Deny", reason: "WRONG_TENANT" };
  }

  // Role đặt trần action, nhưng KHÔNG tự tạo quyền trên mọi đối tượng.
  if (!ROLE_ACTIONS[membership.role].has(action)) {
    return { effect: "Deny", reason: "ROLE_CAP" };
  }

  if (snapshot.kind !== "complete") {
    return { effect: "Indeterminate", reason: "ACL_UNAVAILABLE_OR_INVALID" };
  }

  // Truy vấn ACL phải trả đúng tập quyền của một resource trong một tenant.
  if (snapshot.entries.some(
    (g) => g.resourceId !== document.id || g.tenantId !== document.tenantId
  )) {
    return { effect: "Indeterminate", reason: "ACL_UNAVAILABLE_OR_INVALID" };
  }

  const matchesActor = (g: Grant): boolean =>
    (g.principal.kind === "user" && g.principal.id === actor.id) ||
    (g.principal.kind === "group" &&
      membership.groupIds.includes(g.principal.id));

  const applicable = snapshot.entries.filter((g) =>
    !g.revoked &&
    g.action === action &&
    (g.expiresAtMs === null || nowMs < g.expiresAtMs) &&
    matchesActor(g)
  );

  // Ngữ nghĩa policy minh họa: explicit deny áp dụng trước.
  if (applicable.some((g) => g.effect === "deny")) {
    return { effect: "Deny", reason: "EXPLICIT_DENY" };
  }

  const isOwner = document.ownerId === actor.id;
  const hasAllow = applicable.some((g) => g.effect === "allow");
  const adminInternalReadOrUpdate =
    document.classification === "internal" &&
    membership.role === "tenant_admin" &&
    action !== "document:share";

  if (isOwner || hasAllow || adminInternalReadOrUpdate) {
    return { effect: "Permit", reason: "RESOURCE_ALLOWED" };
  }
  return { effect: "Deny", reason: "NO_RESOURCE_PERMISSION" };
}
```

Hàm cho thấy **hai lớp kiểm soát**: `ROLE_ACTIONS` chỉ quyết định actor *có thể yêu cầu loại hành động đó không*; `isOwner/hasAllow/adminInternalReadOrUpdate` mới xét *resource cụ thể*. `Deny` ở ACL có hiệu lực thắng mọi `allow` khác trong policy ví dụ. Không có grant phù hợp → **không cho phép mặc định**.

Lưu ý:

- `snapshot.entries` phải bao gồm **đầy đủ** bản ghi của user và group có thể ảnh hưởng đến quyết định, kể cả deny. Nếu PIP chỉ trả bản ghi allow và bỏ deny, code sẽ đưa ra kết quả sai.
- `groupIds` phải được tính từ membership/quan hệ nhóm đáng tin, có tính đến thay đổi và thu hồi. Không nhận `groupIds` từ client.
- `nowMs` là thời gian server; khi một grant hết hạn, không được tái sử dụng `Permit` cũ vượt thời hạn đó.
- Nếu `classification` thiếu hoặc `ownerId`/`membership` không hợp lệ, phải trả lỗi/không `Permit` **trước khi gọi hàm**; đừng cho giá trị mặc định thuận lợi.
- Quyền `share` **không đủ** để cấp bất kỳ action nào cho bất kỳ người nào. Endpoint tạo grant vẫn phải kiểm tra `requestedPermission`, `recipient`, phạm vi và chính sách chống cấp quyền vượt mức.

### Bảng kỳ vọng theo chính sách ví dụ

| Actor / resource | Action | Kết quả |
| --- | --- | --- |
| Editor org_a, owner `doc_17`, không có deny | `update` | `Permit` |
| Editor org_a, không owner/grant trên `doc_18` | `update` | `Deny` |
| Viewer org_a, có grant `update` trên `doc_17` | `update` | `Deny` vì trần role |
| Admin org_a, `internal`, không có ACL deny | `read` | `Permit` theo rule admin nội bộ |
| Admin org_a, `restricted`, không owner/grant | `read` | `Deny` |
| Admin org_a, có ACL deny trên `internal` | `read` | `Deny` do explicit deny |
| Admin org_b, request document thuộc org_a | `read` | `Deny` sai tenant |
| Owner có role editor muốn `share` | `share` | `Deny` vì trần role trong ví dụ |
| Admin org_a muốn share document người khác, không grant share | `share` | `Deny` |
| ACL/PIP không truy xuất được | Bất kỳ | `Indeterminate` hoặc lỗi an toàn, không `Permit` |

## 8. Tích hợp PEP: server phải tải đúng đối tượng rồi mới quyết định

Một route không thể an toàn chỉ vì đã đặt middleware `requireRole("editor")`. Phải tải resource thật và đánh giá quyền đối với **ID được yêu cầu**:

```ts
// Pseudocode: các hàm repo, authn và reply do ứng dụng triển khai.
async function updateDocument(request: Request, reply: Reply) {
  const principal = await authenticateRequest(request);
  if (!principal) return reply.status(401).send({ error: "UNAUTHENTICATED" });

  const documentId = parseDocumentId(request.params.documentId);
  const input = parseAllowedDocumentUpdateFields(request.body);
  if (!documentId || !input.ok) {
    return reply.status(400).send({ error: "INVALID_REQUEST" });
  }

  // Không dùng request.body.tenantId, request.body.role hay isOwner.
  const document = await documents.getById(documentId);
  if (!document) return reply.status(404).send({ error: "NOT_FOUND" });

  const membership = await memberships.getCurrent(
    principal.id, document.tenantId
  );
  const snapshot = await grants.loadCompleteSnapshot(
    document.tenantId, document.id
  );
  const decision = decideDocumentAction(
    principal, membership, document, "document:update",
    snapshot, Date.now()
  );
  await auditDecision(principal.id, document.id, decision);

  if (decision.effect !== "Permit") {
    // Chọn mã/response theo chính sách che giấu resource của API này.
    return reply.status(
      decision.effect === "Indeterminate" ? 503 : 404
    ).send({ error: "ACCESS_NOT_GRANTED" });
  }

  // Bước ghi phải bảo vệ trước thay đổi đồng thời của resource/quyền.
  const result = await documents.updateWithAuthorizationGuards({
    actorId: principal.id,
    tenantId: document.tenantId,
    documentId: document.id,
    expectedAuthzVersion: document.authzVersion,
    patch: input.value
  });
  if (!result.committed) {
    return reply.status(409).send({ error: "STATE_CHANGED" });
  }
  return reply.status(200).send({
    data: { id: result.document.id, title: result.document.title }
  });
}
```

**Đây là giả mã**, không phải endpoint TypeScript chạy độc lập. `updateWithAuthorizationGuards` phải **kiểm tra lại hoặc khóa nhất quán tất cả yếu tố quyền có thể đổi** (membership, ACL, owner, project, tenant, policy) theo yêu cầu hệ thống. Chỉ so sánh `document.authzVersion` không đủ nếu quyền bị thu hồi qua membership hoặc group mà version tài liệu không đổi.

### Các điều cần kiểm soát trong route

1. **Xác thực trước:** thông tin principal được tạo từ session/token đã kiểm tra, không từ user ID trong URL hoặc body.
2. **Tenant từ resource:** server tải tenant thật; thông tin client chọn chỉ là input yêu cầu.
3. **Deny by default:** `Deny`, `NotApplicable`, `Indeterminate` hoặc lỗi PIP không dẫn tới ghi dữ liệu.
4. **BOLA/IDOR:** đổi `documentId` sang ID người khác phải buộc đánh giá lại resource mới.
5. **Trả response tối thiểu:** kể cả khi update thành công, body chỉ chứa những field được phép công bố.
6. **Audit theo action/resource:** ghi lại quyết định và kết quả commit/rollback bằng mã lý do phù hợp; không log token hoặc toàn bộ nội dung tài liệu.

## 9. Permission trên collection, API list và truy vấn nhiều resource

Giả sử actor có quyền `document:list` trên org_a nhưng chỉ có quyền xem một số tài liệu. Nếu SQL lấy toàn bộ rồi gửi `total` đếm tất cả trước khi lọc ACL, hệ thống có thể **lộ metadata**. Nếu lọc ứng dụng sau `LIMIT/OFFSET`, việc phân trang cũng có thể sai và để lộ những chỗ trống.

### Tách ba câu hỏi

- Actor có được dùng **chức năng tìm kiếm/liệt kê** không?
- Từng item nào **hiển thị được** dựa trên resource permission?
- Những **field và aggregate** nào được phép công bố?

Với tập lớn, nên đưa tenant scope và điều kiện quyền vào truy vấn hoặc cơ chế authorization-aware filtering đủ tin cậy, sau đó mới tính `count`, sort, cursor và phân trang. Hình thức SQL khái niệm:

```sql
-- Minh họa ý tưởng, không phải chính sách ACL/deny đầy đủ.
SELECT d.id, d.title
FROM documents AS d
WHERE d.tenant_id = :trusted_tenant_id
  AND d.state = 'active'
  AND (
    d.owner_id = :authenticated_user_id
    OR EXISTS (
      SELECT 1 FROM resource_grants g
      WHERE g.resource_id = d.id
        AND g.tenant_id = d.tenant_id
        AND g.principal_id = :authenticated_user_id
        AND g.action = 'document:read'
        AND g.effect = 'allow'
        AND g.revoked_at IS NULL
    )
  );
```

**Không dùng nguyên truy vấn trên làm authorization production:** nó chưa xét deny-overrides, group grants, expiry, role cap, resource classification, policy version hoặc trạng thái membership. Cần áp dụng **đúng toàn bộ policy** cho tập kết quả, hoặc dùng cơ chế query rewriting/filtering đã được kiểm chứng với các ràng buộc đó.

Đối với `batch update/delete`, phải có chính sách: **all-or-nothing** hoặc **per-item**. Nếu trả chi tiết kết quả từng item, không được tiết lộ ID hoặc trạng thái của resource mà actor không có quyền biết.

## 10. Chia sẻ, ủy quyền và thu hồi quyền theo resource

Một resource permission thường có **vòng đời**:

```mermaid
stateDiagram-v2
    [*] --> Proposed
    Proposed --> Active: Cấp và kiểm tra policy
    Proposed --> Rejected: Không đủ quyền hoặc sai phạm vi
    Active --> Revoked: Thu hồi
    Active --> Expired: Đến hạn
    Active --> Suspended: Principal/resource tạm khóa
    Suspended --> Active: Khôi phục sau đánh giá lại
    Revoked --> [*]
    Expired --> [*]
    Rejected --> [*]
```

Các trạng thái và sự chuyển đổi là mô hình minh họa, không phải mọi ứng dụng phải lưu chính xác những tên này.

### Tạo grant không được làm leo thang quyền

Khi Lan cấp `document:update` cho Minh trên `doc_17`, endpoint phải kiểm tra:

1. Lan có quyền `document:share` hoặc `permission:grant` **trên chính `doc_17`** không?
2. Lan có được **cấp action `update`** hay chỉ được cấp `read`?
3. Minh là user/group hợp lệ, trong phạm vi tenant được phép, và có điều kiện chia sẻ xuyên tenant nếu sản phẩm hỗ trợ?
4. Tài liệu có phân loại nhạy cảm cấm chia sẻ hoặc yêu cầu phê duyệt không?
5. Grant có thời hạn, phạm vi và khả năng thu hồi thích hợp không?
6. Thao tác ghi có ngăn **race condition** và tăng version/invalidation cần thiết không?

**Quyền share không mặc nhiên là quyền chuyển owner, cấp admin hoặc phát sinh quyền rộng hơn của bản thân.** Chính sách delegation phải nêu rõ mức quyền được ủy quyền, người nhận và phạm vi.

### Thu hồi và độ trễ hiệu lực

Khi ACL bị xóa hoặc người dùng rời group, `Permit` đã cache có thể không còn hợp lệ. Cần xác định yêu cầu **độ trễ thu hồi**, dùng TTL/version/invalidation và kiểm tra nhất quán với các thao tác nhạy cảm. Với ACL kế thừa qua folder/project, việc di chuyển document hoặc thay quan hệ group cũng phải làm mất hiệu lực quyết định cũ.

Từ chối an toàn khi không tải được ACL/PIP không đồng nghĩa HTTP luôn `403`: ứng dụng có thể trả `503` cho lỗi phụ thuộc, nhưng **không thực thi action**.

## 11. Quan hệ owner, group, folder và quyền kế thừa

### Owner là một quan hệ, không phải “superuser”

Owner có thể có quyền đặc biệt theo policy; nhưng **không nhất thiết** được sửa ACL, xóa tài nguyên hoặc thay tenant. Nếu một hệ thống có role `owner` ở project, đó có thể là role theo scope, khác với trường `document.ownerId`. Cần định nghĩa riêng từng quan hệ.

### Group membership

Một grant cho `group:qa` có thể cho tất cả thành viên còn hiệu lực của nhóm đọc tài liệu. Đừng dùng danh sách nhóm do client tự gửi. Nếu một user bị xóa khỏi nhóm, mọi quyền suy ra theo nhóm phải hết hiệu lực trong giới hạn thời gian đã định.

### Folder/project inheritance

```text
tenant org_a
  project p_7
    folder f_5 -- group:qa được xem
      doc_17
      doc_18 -- explicit deny user:minh
```

Trong một policy `deny-overrides` minh họa, Minh thuộc QA có thể xem `doc_17`, nhưng không được xem `doc_18` vì explicit deny trên resource con. Sản phẩm có thể chọn quy tắc khác (như không hỗ trợ explicit deny); phải định nghĩa **nguyên tắc kế thừa, thứ tự ưu tiên, đường quan hệ và trường hợp xung đột** rõ ràng.

Đừng cho rằng chỉ vì `doc_17.parentId` không đổi thì quyền không đổi: membership của nhóm, ACL của folder hoặc tenant/project cũng có thể thay đổi.

## 12. Multi-tenant và bảo vệ ranh giới dữ liệu

Mỗi resource riêng tư trong SaaS thường thuộc một tenant xác định. Quyền `tenant_admin` ở org_a không tạo quyền trong org_b. Khi một tài liệu được **chuyển tenant**, phải xem xét lại:

- Owner, ACL, nhóm được cấp và các grant có còn hợp lệ trong tenant mới không?
- Những grant cũ có cần bị thu hồi, chuyển đổi hoặc phê duyệt lại?
- Decision cache và attribute cache có chứa kết quả với tenant cũ không?
- Background job, share link hoặc bản export cũ còn khả năng truy cập dữ liệu không?
- Audit có ghi rõ actor, resource, tenant trước/sau mà không lộ thông tin trái quyền không?

Một chia sẻ xuyên tenant **có chủ đích** phải dựa trên policy riêng (ví dụ invitation, recipient và mức quyền được chấp thuận). Không thể suy rằng do `resource.tenantId` vắng mặt nên không cần kiểm tra tenant.

**Ranh giới quan trọng:** ID đủ khó đoán không thay thế authorization. Dù document ID là UUID ngẫu nhiên, backend vẫn phải kiểm tra quyền trên đối tượng; lộ URL, log hoặc link chia sẻ có thể khiến ID được biết tới.

## 13. Sai lầm thường gặp khi triển khai permission theo resource

| Sai lầm | Ví dụ | Hậu quả / cách khắc phục |
| --- | --- | --- |
| Chỉ kiểm tra `isAuthenticated` | User đăng nhập đọc được tài liệu người khác | Kiểm tra action + resource + scope |
| Chỉ kiểm tra role toàn cục | `editor` sửa mọi tài liệu | Ràng buộc role theo tenant/project và ACL/quan hệ đối tượng |
| Tin `tenantId` từ client | Truy cập org_b bằng token org_a | Tải tenant thật của resource tại server |
| Dùng `ownerId ?? principal.id` | Tài liệu thiếu owner mặc định thành của caller | Thiếu attribute → không Permit |
| Bỏ qua deny khi gộp grant | Có allow qua group nhưng deny trực tiếp | Áp dụng combining policy đã định và tải đủ grant |
| `document:read` dùng cho `delete` | Quyền xem dẫn tới xóa | Action tách biệt, không suy rộng |
| ACL hết hạn vẫn còn quyền | `expiresAt` không được kiểm tra | So sánh thời gian server và version/cache |
| Chỉ chặn trên frontend | Ẩn nút share nhưng API không check | PEP kiểm tra tại server ở mọi đường gọi |
| Race giữa check và update | Quyền bị thu hồi rồi request vẫn ghi | Guard/transaction/version nhất quán |
| Cache key thiếu resource/tenant | `Permit` của doc A dùng cho doc B | Cache key đầy đủ; invalidation khi quyền đổi |
| Query list không lọc theo item | Lộ tổng số/metadata tenant khác | Authorization-aware filtering trước phân trang |
| Trả nguyên ORM entity | Lộ ACL, owner email, nhãn bảo mật | DTO allowlist và field-level authorization |
| Group ACL sai phạm vi | Group ID trùng ở hai tenant | Namespace rõ và validate tenant của group |

## 14. Ma trận kiểm thử quyền theo resource

Kiểm thử phải có cả **positive** và **negative** cases, nhất là các thay đổi ID và phạm vi:

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Lan owner `doc_17`, role editor, gọi `read/update` | `Permit` nếu không có deny và context hợp lệ |
| Minh editor org_a nhưng không có quan hệ/grant với `doc_18` | `Deny update` |
| Minh viewer có grant `update` trên `doc_17` | `Deny update` do role cap của policy ví dụ |
| Admin org_a đọc tài liệu `internal` ở org_a | Có thể `Permit` theo rule admin nếu không bị deny |
| Cùng admin đọc tài liệu `restricted` không owner/grant | `Deny` |
| Tồn tại direct deny và group allow cho cùng action | `Deny` theo deny-overrides ví dụ |
| Membership của user bị thu hồi | Không còn `Permit` sau mốc thu hồi quy định |
| Document chuyển org_a → org_b | Không dùng ACL/Permit tenant cũ trái chính sách |
| User đổi `doc_17` thành `doc_18` trong URL | Server kiểm tra độc lập trên resource mới |
| Actor đổi `action=read` thành `action=delete` | Không dùng quyền read cho delete |
| ACL snapshot chỉ tải một phần hoặc PIP timeout | `Indeterminate`/không cấp quyền |
| Grant hết hạn đúng mốc `expiresAtMs` | Không còn cho phép sau thời điểm hết hạn |
| Grant bị revoke nhưng cache có `Permit` | Cache không mở quyền quá giới hạn thu hồi |
| Group membership bị xóa | Mất quyền qua group theo độ trễ đã cam kết |
| Folder/project ACL hoặc quan hệ parent thay đổi | Quyền kế thừa được tính lại |
| Client gửi `isAdmin=true`, role/group/tenant giả | Không ảnh hưởng quyết định từ dữ liệu server |
| User tenant A truy cập resource tenant B | `Deny`, không lộ dữ liệu ngoài tenant |
| API `GET /documents` với list/count/facet | Chỉ phản ánh tập resource được phép |
| `share` hợp lệ nhưng yêu cầu cấp `delete` vượt thẩm quyền | Không tạo grant vượt quyền |
| Request ghi đồng thời với thay owner/ACL | Guard chặn ghi khi quyền không còn hợp lệ |
| Stream/download có resource permission không đủ | Không gửi byte trái quyền |
| Cùng đối tượng qua REST, GraphQL, job và RPC | Mọi điểm thực thi có policy tương đương |

### Bài tập tình huống

**Tình huống A.** Huy là editor của org_a. API `PATCH /documents/doc_18` chỉ kiểm tra role editor. Huy đổi ID thành tài liệu của người khác trong cùng tenant và sửa thành công. Lỗi nào?

**Trả lời:** **BOLA/IDOR** vì API không kiểm tra quyền `update` trên **resource cụ thể**. Role editor không mặc nhiên cho quyền sửa mọi document.

**Tình huống B.** Minh có grant `document:read` trên `doc_17`. Khi gọi `POST /documents/doc_17/shares`, API dùng lại kết quả `canRead=true`. Có an toàn không?

**Trả lời:** Không. `read` và `share` là action khác nhau. Cần kiểm tra quyền share riêng, mức quyền được cấp, người nhận, tenant, phân loại và điều kiện bổ sung.

**Tình huống C.** Một admin org_a muốn xem `doc_19` thuộc org_b. Admin có quyền rất cao ở org_a, vậy có được `Permit` không?

**Trả lời:** Không, trừ khi có policy chia sẻ xuyên tenant hoặc quyền platform đặc biệt được quy định tường minh. Quyền ở org_a không tự lan sang org_b.

**Tình huống D.** Người dùng được quyền đọc một folder do thuộc group QA. Khi bị xóa khỏi QA, hệ thống vẫn cho đọc tài liệu con trong 15 phút nhờ cache. Phải xem xét điều gì?

**Trả lời:** Cần rà soát chính sách độ trễ thu hồi, version của group membership/quan hệ kế thừa, cache key, invalidation và TTL. Nếu yêu cầu thu hồi nhanh hơn, đây là vi phạm dù quyền cũ từng hợp lệ.

**Tình huống E.** Document không có ACL trực tiếp, nhưng thuộc folder mà một nhóm có quyền đọc. Có thể kết luận không được đọc không?

**Trả lời:** Chưa đủ. Nếu policy cho phép quyền kế thừa, phải đánh giá các quan hệ hợp lệ tới folder và membership của nhóm. Ngược lại, nếu không có rule kế thừa thì ACL trực tiếp rỗng có thể dẫn đến không cấp quyền.

## 15. Checklist thiết kế

- [ ] Đã định danh **action** riêng cho read/update/share/delete/export/transfer-owner?
- [ ] Permission được ràng buộc với resource type, resource ID và tenant/project scope đáng tin?
- [ ] Role được dùng đúng phạm vi, không mặc định là quyền trên mọi đối tượng?
- [ ] ACL, owner và ReBAC inheritance có quy tắc hiệu lực, xung đột, expiry và thu hồi?
- [ ] Đã định nghĩa cách gộp allow/deny, xử lý dữ liệu thiếu và `Indeterminate`?
- [ ] PEP kiểm tra từng resource thật tại server, kể cả API gọi trực tiếp?
- [ ] Endpoint cấp grant kiểm tra ai được cấp quyền gì cho ai và có chống over-grant?
- [ ] List/search/count/pagination và DTO không tiết lộ dữ liệu ngoài quyền?
- [ ] Quyền trên resource được kiểm tra lại khi owner/tenant/ACL/group đổi?
- [ ] Decision cache có đúng key theo subject, action, resource, tenant, policy/version và context?
- [ ] Test BOLA/IDOR, cross-tenant, stale ACL, inheritance và race condition?
- [ ] Audit ghi actor, action, resource, tenant, policy version và outcome phù hợp, không lộ token/dữ liệu nhạy cảm?

## 16. Kết luận

**Permission theo resource là lời giải cho câu hỏi “được làm gì trên đối tượng nào?”** Nó biến những quyền trừu tượng như `document:update` thành quyết định có phạm vi, dựa trên **principal, role, owner/ACL, quan hệ, tenant, trạng thái và ngữ cảnh**. Quyền theo resource không thay thế RBAC/ABAC; ngược lại, nó phối hợp các mô hình đó để bảo vệ từng đối tượng.

Một triển khai an toàn cần phân biệt permission với grant và quyết định, dùng action tường minh, tải resource và tenant từ nguồn server tin cậy, mặc định không cấp quyền khi không đủ bằng chứng, kiểm tra ghi có tính nhất quán, bảo vệ thu hồi và cache, đồng thời kiểm thử đổi ID/tenant để phát hiện **BOLA/IDOR**. Làm được như vậy, hệ thống mới thực sự bảo đảm người dùng chỉ có thể truy cập **đúng tài nguyên đã được cấp phép**, thay vì tất cả tài nguyên có cùng loại hoặc cùng endpoint.
