# Kiểm tra object tenant — Chặn truy cập chéo tenant tại từng đối tượng

Trong học phần **SECURITY_AUTHORIZATION_FUNDAMENTALS**, một quyết định phân quyền cần xét **chủ thể (subject), hành động (action), tài nguyên (resource) và ngữ cảnh (context)**. Sau khi người dùng đăng nhập, hệ thống vẫn phải xác định **tài nguyên cụ thể thuộc tenant nào** và kiểm tra người dùng có quyền thực hiện đúng hành động trên tài nguyên đó hay không. Đây là nội dung cốt lõi của bài **Kiểm tra object tenant**, thuộc chương **Object-level**.

Một hệ thống SaaS nhiều tổ chức thường lưu cùng loại đối tượng — tài liệu, hóa đơn, đơn hàng, dự án — cho nhiều **tenant**. Nếu chỉ kiểm tra “đã đăng nhập” hoặc “có role editor” rồi dùng ID đối tượng từ URL để đọc/ghi, người dùng tenant A có thể truy cập dữ liệu tenant B. Lỗ hổng này thường thuộc nhóm **Broken Object Level Authorization (BOLA)**, hay được minh họa bằng kỹ thuật **IDOR (Insecure Direct Object Reference)**.

> **Quy tắc trung tâm:** Tenant của object phải được xác định từ **nguồn dữ liệu có thẩm quyền ở server**. Tenant do client chọn chỉ là dữ liệu yêu cầu, **không phải bằng chứng cấp quyền**. Một thao tác chỉ được phép khi **identity, tenant, action, object và các điều kiện chính sách** đều được xác minh phù hợp.

## 1. Object tenant là gì?

**Object tenant** là tổ chức hoặc phạm vi thuê bao có quyền quản lý đối tượng theo mô hình dữ liệu của ứng dụng. Ví dụ:

| Object | ID | Tenant thực tế | Chủ sở hữu/quan hệ | Ý nghĩa |
| --- | --- | --- | --- | --- |
| Tài liệu dự án | `doc_17` | `org_a` | Project `p_1` trong org_a | Tài liệu thuộc phạm vi org_a |
| Hóa đơn | `inv_27` | `org_a` | Đơn hàng `ord_5` thuộc org_a | Chỉ actor được phép trong org_a mới thao tác theo policy |
| Hợp đồng | `contract_8` | `org_b` | Owner là `usr_90` của org_b | Actor org_a không được truy cập mặc định |
| Tài liệu được chia sẻ | `doc_shared_4` | `org_b` | Grant hợp lệ cho user từ org_a | Ngoại lệ phải được cấp và kiểm tra riêng |

Đối với resource riêng tư, tenant thường được lưu ở trường như `documents.tenant_id` hoặc suy ra qua quan hệ có ràng buộc như `document.project.tenant_id`. Nếu ứng dụng cho phép object dùng chung hoặc object thuộc nền tảng, **phải định nghĩa tường minh** ý nghĩa của tenant/scope — không coi `tenant_id = null` là “ai cũng được xem”.

### Ba tenant dễ bị nhầm

1. **Tenant đang chọn trong UI:** ví dụ dropdown “Đang làm việc tại org_a”. Người dùng có thể thay đổi hoặc giả mạo input này.
2. **Tenant mà actor có membership:** một người dùng có thể thuộc org_a **và** org_b, với vai trò khác nhau ở từng nơi.
3. **Tenant thật của object:** xác định từ nguồn server đáng tin. Đây là cơ sở để chọn membership và policy đúng phạm vi.

Ví dụ, Alice có `editor@org_a` và `viewer@org_b`. Khi cập nhật tài liệu thật của org_b, không được lấy role `editor@org_a` chỉ vì client gửi `tenantId=org_a`. Phải dùng membership **tại org_b** và kiểm tra quyền `document:update` trên **object cụ thể**.

## 2. Xác thực thành công không chứng minh quyền trên object

Các điều kiện sau **không tự tạo ra quyền**:

- Access token/JWT hợp lệ: chứng minh thông tin danh tính theo cơ chế đã xác minh, không chứng minh quyền trên mọi resource.
- Role `admin` hoặc `editor`: cần xét **phạm vi role assignment**, không chỉ tên role.
- Object ID khó đoán hoặc dạng UUID: ID vẫn có thể bị lộ qua URL, log, lịch sử duyệt hoặc chia sẻ.
- CORS hoặc nút bị ẩn ở frontend: người dùng vẫn có thể gửi request trực tiếp tới API.
- Client chọn tenant đúng: người dùng có thể sửa đường dẫn, payload hoặc header.
- Tài nguyên cùng loại với tài nguyên đã được cấp phép: `document:read` trên `doc_17` không đồng nghĩa có quyền đọc `doc_18`.

Phân biệt rõ:

```text
Authentication:
  Request này đến từ principal usr_alice đã được xác minh?

Authorization:
  Principal usr_alice có document:update trên doc_17
  thuộc tenant org_a ở thời điểm hiện tại không?

Enforcement:
  Server có chặn mọi nhánh thực thi nếu kết quả không Permit?
```

## 3. Mô hình quyết định: subject – action – resource – context

Một yêu cầu đọc tài liệu cần ít nhất:

```json
{
  "subject": {
    "id": "usr_alice",
    "accountStatus": "active"
  },
  "action": "document:read",
  "resource": {
    "id": "doc_17",
    "tenantId": "org_a",
    "ownerId": "usr_bob",
    "state": "active"
  },
  "context": {
    "requestId": "req_501",
    "serverTime": "2026-11-28T08:00:00Z"
  }
}
```

Ví dụ JSON chỉ minh họa **cấu trúc đầu vào đã được server chuẩn hóa**; không gửi toàn bộ object này từ trình duyệt rồi tin các trường `resource.tenantId` hoặc `ownerId`. Những thuộc tính đó phải do repository/PIP có thẩm quyền cung cấp.

Một chính sách tối thiểu cho object riêng tư thường cần:

1. Actor đã xác thực, tài khoản còn hiệu lực.
2. Object tồn tại và có tenant/scope hợp lệ.
3. Actor có membership hiệu lực trong **tenant thật của object**, trừ khi có nhánh chia sẻ xuyên tenant được phê duyệt tường minh.
4. Membership/role cho phép **loại action** được yêu cầu.
5. Quyền trên **object cụ thể** được chứng minh, ví dụ owner, ACL, nhóm hoặc quan hệ kế thừa; hoặc policy thực sự có quyền rộng theo tenant.
6. Các điều kiện ABAC như trạng thái object, phân loại dữ liệu, mức xác thực và ngữ cảnh đều thỏa.
7. Không có rule từ chối có hiệu lực theo thuật toán kết hợp chính sách.

Tất cả phải được kiểm tra **tại server**. Nếu hệ thống không thể xác định tenant hay lấy ACL/membership đầy đủ, không được tạo `Permit` từ các giá trị mặc định thuận lợi.

## 4. Luồng kiểm tra object tenant tại PEP

```mermaid
flowchart TD
    A[Client gọi GET /documents/:id] --> B[PEP xác thực principal]
    B -->|Không xác thực| C[401 và dừng]
    B --> D[Parse ID và action]
    D --> E[Tải object từ repository có thẩm quyền]
    E -->|Không tồn tại| F[404 an toàn]
    E -->|Lỗi / tenant không rõ| G[Không cấp quyền]
    E --> H[Đọc tenant thật của object]
    H --> I[PIP tải membership, ACL, quan hệ và context]
    I --> J{Dữ liệu bắt buộc đủ và hợp lệ?}
    J -->|Không| G
    J -->|Có| K[PDP kiểm tra subject, action, object, tenant]
    K -->|Permit| L[PEP kiểm tra nghĩa vụ và thực thi]
    K -->|Deny / NotApplicable / Indeterminate| G
    L --> M[Trả dữ liệu được phép, ghi outcome]
    G --> N[Response lỗi không lộ dữ liệu trái quyền]
```

Các vai trò:

- **PEP (Policy Enforcement Point):** route/middleware/service thực sự chặn truy cập và chỉ tiến hành khi có `Permit`.
- **PDP (Policy Decision Point):** tính quyết định theo chính sách RBAC, ABAC, ACL hoặc ReBAC. Với engine nhiều giá trị, có thể trả `Deny`, `NotApplicable` hoặc `Indeterminate`.
- **PIP (Policy Information Point):** cung cấp object tenant, membership, ACL, quan hệ project/folder, trạng thái và dữ liệu ngữ cảnh từ nguồn tin cậy.
- **PAP (Policy Administration Point):** quản lý các chính sách/phiên bản và các ngoại lệ cho chia sẻ, tài nguyên nền tảng hay thao tác quản trị.

**Không thể thực thi đúng nếu object tenant chỉ được kiểm tra ở frontend.** API đọc, cập nhật, xóa, chia sẻ, tải file, export và background job đều cần điểm kiểm tra phù hợp.

## 5. Hai cách truy vấn object và tenant an toàn

### Cách A — Tải object theo ID, dùng tenant thật để đánh giá

Hợp lý khi API có dạng `GET /documents/{documentId}` và ID là duy nhất toàn hệ thống:

```text
1. Xác thực actor.
2. Repository tải document theo documentId từ DB tin cậy.
3. Không trả object cho client lúc này.
4. Lấy document.tenantId từ bản ghi đã kiểm tra.
5. Tải membership/ACL của actor tại chính document.tenantId.
6. PDP đánh giá document:read trên object cụ thể.
7. Chỉ nếu Permit mới trả DTO chứa các field được phép.
```

Ưu điểm: lấy **tenant thật** trực tiếp từ object. Điểm cần bảo vệ: bước tải nội bộ có thể truy xuất document của tenant khác, nên log, exception, response, trace và mọi nhánh trước authorization **không được xuất dữ liệu đó cho caller**.

### Cách B — Truy vấn có ràng buộc tenant đã xác minh

Hợp lý khi API định danh rõ tenant, như `GET /tenants/{tenantId}/documents/{documentId}`, **sau khi** xác minh actor có quyền sử dụng tenant đó cho action thích hợp:

```sql
-- :authorized_tenant_id phải được xác minh ở SERVER,
-- không lấy nguyên request.params.tenantId làm quyền.
SELECT id, tenant_id, owner_id, state, authz_version
FROM documents
WHERE id = :document_id
  AND tenant_id = :authorized_tenant_id;
```

Truy vấn này giúp giảm nguy cơ đọc nhầm row ngoài tenant. Tuy nhiên **ràng buộc tenant vẫn chưa đủ**: phải đánh giá quyền action trên object, ACL, trạng thái và các điều kiện policy khác.

Nếu `tenantId` nằm trong URL, nó là **tham số chọn phạm vi**. Server cần đối chiếu membership/scope có thẩm quyền rồi mới sử dụng như `authorized_tenant_id`. Không chấp nhận lập luận “người dùng chọn org_b nên chắc chắn có quyền trong org_b”.

### ID duy nhất toàn cục hay ID chỉ duy nhất trong tenant?

Nếu ID là duy nhất toàn cục, `documentId` có thể định danh đúng một object; vẫn phải kiểm tra tenant. Nếu ID chỉ duy nhất **trong từng tenant**, khóa logic phải là cặp `(tenant_id, document_id)`. Không được tải `WHERE id = :id LIMIT 1` rồi nhận nhầm bản ghi tenant đầu tiên.

```sql
-- Mẫu thích hợp cho ID chỉ duy nhất trong tenant:
SELECT id, tenant_id, title
FROM documents
WHERE tenant_id = :authorized_tenant_id
  AND id = :document_id;
```

Chỉ sau khi xác minh membership và chính sách theo tenant mới có thể dùng tham số tenant ở đây. Những ràng buộc như `UNIQUE (tenant_id, id)` và khóa ngoại cùng tenant hỗ trợ bảo vệ tính nhất quán dữ liệu.

## 6. RBAC, ACL và ABAC phải cùng tôn trọng tenant của object

Một ứng dụng dùng các role `viewer`, `editor`, `tenant_admin` có thể xây quy tắc minh họa:

| Điều kiện | `document:read` | `document:update` | `document:share` |
| --- | --- | --- | --- |
| Có membership hiệu lực trong tenant thật | Bắt buộc cho luồng nội bộ | Bắt buộc | Bắt buộc |
| Role cho phép loại action | Viewer/editor/admin | Editor/admin | Admin |
| Có quyền trên chính object | Owner hoặc ACL allow | Owner hoặc ACL update | Owner hoặc ACL share |
| Object có trạng thái hợp lệ | Bắt buộc | Bắt buộc | Bắt buộc |
| Bị explicit deny theo policy | Không Permit | Không Permit | Không Permit |

**Bảng chỉ là chính sách minh họa.** Một sản phẩm có thể có `tenant_admin` được xem mọi document thuộc tenant, hoặc có các object `restricted` yêu cầu quyền hẹp hơn. Nhưng quyền rộng và ngoại lệ phải được khai báo tường minh, không được xuất hiện do bỏ qua kiểm tra object tenant.

### Object permission không phải quyền tenant toàn cục

Một grant:

```json
{
  "granteeId": "usr_alice",
  "action": "document:read",
  "resourceType": "document",
  "resourceId": "doc_17",
  "resourceTenantId": "org_a",
  "expiresAt": "2026-12-01T00:00:00Z"
}
```

Chỉ cho action và object mà grant định nghĩa, trong phạm vi được xác minh. Nó không cho đọc `doc_18` cùng tenant, không cho sửa `doc_17`, cũng không tạo membership trong `org_b`.

### ABAC vẫn là điều kiện bổ sung

Đối với tài liệu `restricted`, policy có thể yêu cầu MFA mới hoặc clearance đủ cao. Actor có membership đúng tenant và ACL allow vẫn bị từ chối nếu điều kiện bắt buộc chưa đáp ứng. Ngược lại, MFA hợp lệ hay làm việc trên mạng nội bộ **không thay thế** membership/object permission.

## 7. Ví dụ TypeScript: hàm quyết định trên object tenant thật

Chính sách ví dụ dưới đây:

- Principal được xác thực trước, tài khoản đang `active`.
- Object có `tenantId` hợp lệ, trạng thái `active`.
- Actor phải có membership `active` trong đúng tenant đó.
- Role giới hạn **loại action**: `viewer` chỉ đọc; `editor` đọc/cập nhật; `tenant_admin` đọc/cập nhật/chia sẻ.
- Để được hành động trên object, actor phải là owner hoặc có ACL `allow` áp dụng cho action.
- ACL `deny` hiệu lực trên object/action thắng ACL allow và quyền owner theo chính sách minh họa.
- Không có ACL đầy đủ hoặc PIP lỗi thì không `Permit`. Chia sẻ xuyên tenant là **luồng riêng** không nằm trong hàm này.

### Các kiểu dữ liệu minh họa

```ts
type Action =
  | "document:read"
  | "document:update"
  | "document:share";

type Role = "viewer" | "editor" | "tenant_admin";
type Effect = "Permit" | "Deny" | "Indeterminate";

type Principal = {
  id: string;
  status: "active" | "disabled";
};

type DocumentRecord = {
  id: string;
  tenantId: string;
  ownerId: string;
  state: "active" | "archived";
  authzVersion: number;
};

type Membership = {
  userId: string;
  tenantId: string;
  role: Role;
  active: boolean;
  authzVersion: number;
};

type Grant = {
  granteeId: string;
  resourceId: string;
  tenantId: string;
  action: Action;
  effect: "allow" | "deny";
  revoked: boolean;
  expiresAtMs: number | null;
};

type Lookup<T> =
  | { kind: "found"; value: T }
  | { kind: "not_found" }
  | { kind: "unavailable" };

type AclSnapshot =
  | { kind: "complete"; entries: readonly Grant[] }
  | { kind: "unavailable" };

type Decision =
  | { effect: "Permit"; reason: "OBJECT_PERMISSION_GRANTED" }
  | { effect: "Deny"; reason: "INACTIVE" | "TENANT_MISMATCH" |
      "ROLE_NOT_ALLOWED" | "EXPLICIT_DENY" | "NO_OBJECT_PERMISSION" }
  | { effect: "Indeterminate"; reason: "TRUSTED_DATA_UNAVAILABLE" };

const ROLE_ACTIONS: Record<Role, ReadonlySet<Action>> = {
  viewer: new Set(["document:read"]),
  editor: new Set(["document:read", "document:update"]),
  tenant_admin: new Set([
    "document:read", "document:update", "document:share"
  ]),
};
```

Đoạn code này **giả định lớp repository đã xác minh kiểu dữ liệu runtime**: không chấp nhận `tenantId` rỗng, role lạ, principal giả, version sai hoặc `kind:"complete"` khi ACL chỉ tải được một phần. TypeScript type annotation không tự biến dữ liệu từ JSON/DB thành thuộc tính đáng tin. Dữ liệu chưa xác minh phải bị chặn **trước** khi gọi hàm policy.

### Đánh giá actor – action – document – tenant

```ts
function decideObjectAction(
  actor: Principal,
  action: Action,
  document: DocumentRecord,
  membership: Lookup<Membership>,
  acl: AclSnapshot,
  nowMs: number
): Decision {
  if (actor.status !== "active" || document.state !== "active") {
    return { effect: "Deny", reason: "INACTIVE" };
  }

  if (membership.kind === "unavailable") {
    return { effect: "Indeterminate", reason: "TRUSTED_DATA_UNAVAILABLE" };
  }
  if (membership.kind === "not_found") {
    return { effect: "Deny", reason: "TENANT_MISMATCH" };
  }

  const assigned = membership.value;
  if (
    !assigned.active ||
    assigned.userId !== actor.id ||
    assigned.tenantId !== document.tenantId
  ) {
    return { effect: "Deny", reason: "TENANT_MISMATCH" };
  }

  // Role là trần action, không tự cấp quyền trên mọi document.
  if (!ROLE_ACTIONS[assigned.role].has(action)) {
    return { effect: "Deny", reason: "ROLE_NOT_ALLOWED" };
  }

  // ACL phải là snapshot đầy đủ tại resource và tenant thật.
  if (acl.kind !== "complete") {
    return { effect: "Indeterminate", reason: "TRUSTED_DATA_UNAVAILABLE" };
  }
  if (acl.entries.some(
    g => g.tenantId !== document.tenantId || g.resourceId !== document.id
  )) {
    return { effect: "Indeterminate", reason: "TRUSTED_DATA_UNAVAILABLE" };
  }

  const applicable = acl.entries.filter(g =>
    g.granteeId === actor.id &&
    g.action === action &&
    !g.revoked &&
    (g.expiresAtMs === null || nowMs < g.expiresAtMs)
  );

  if (applicable.some(g => g.effect === "deny")) {
    return { effect: "Deny", reason: "EXPLICIT_DENY" };
  }

  const isOwner = document.ownerId === actor.id;
  const hasAllow = applicable.some(g => g.effect === "allow");
  if (isOwner || hasAllow) {
    return { effect: "Permit", reason: "OBJECT_PERMISSION_GRANTED" };
  }
  return { effect: "Deny", reason: "NO_OBJECT_PERMISSION" };
}
```

**Tại sao phải so cả `assigned.tenantId` và `document.tenantId`?** Vì Alice có thể có membership ở nhiều tenant với role khác nhau. Lấy nhầm membership `editor@org_a` để đánh giá object của `org_b` sẽ mở quyền sai phạm vi. Cũng không được chỉ kiểm tra `user_id` của membership mà bỏ qua tenant.

**Tại sao kiểm tra cả ACL tenant và object ID?** Một grant cho `doc_17` ở org_a không áp dụng cho `doc_17` ở org_b nếu ID chỉ duy nhất theo tenant. Việc validate snapshot giúp phát hiện dữ liệu quan hệ sai phạm vi; không tiếp tục bằng một danh sách lẫn dữ liệu tenant.

**Giới hạn của ví dụ:** ACL trên chỉ xử lý **grant trực tiếp cho user**, chưa xử lý group, ReBAC, quyền kế thừa, clearance hoặc ngoại lệ chia sẻ. Nếu policy sản phẩm dùng các quan hệ này, phải tải và đánh giá **đầy đủ**, thay vì giả vờ mô hình trên đã hoàn chỉnh. Một snapshot ACL `complete` chỉ có ý nghĩa khi PIP đảm bảo đã xét mọi quan hệ liên quan tới chính sách đang dùng.

### Một số tình huống dự kiến

| Principal – object | Action | Kết quả trong policy ví dụ |
| --- | --- | --- |
| Alice là owner `doc_17` ở org_a, role editor | `update` | `Permit` nếu không có deny |
| Bob có role editor ở org_a nhưng không owner/grant `doc_17` | `update` | `Deny` |
| Alice có role viewer ở org_b, tài liệu nằm trong org_b, ACL allow update | `update` | `Deny` do trần role |
| Admin org_a yêu cầu document thuộc org_b | `read` | `Deny` sai tenant |
| Owner org_a nhưng tài liệu `archived` | `read` | `Deny` theo điều kiện state |
| Owner có ACL explicit deny cùng action | `read` | `Deny` theo deny-overrides minh họa |
| Membership PIP không truy cập được | `read` | `Indeterminate`; PEP không thực thi |
| User tenant A có grant đọc document tenant B được gửi tùy ý | `read` | Không đi qua hàm nội bộ; chỉ qua luồng sharing rõ ràng |

## 8. Tích hợp tại server: route phải lấy đúng tenant của document

Ví dụ endpoint `GET /documents/:documentId` dưới đây giả định **document ID duy nhất toàn hệ thống**. Nếu ID chỉ duy nhất trong tenant, phải dùng cặp `(tenant_id, document_id)` và kiểm tra tenant scope theo cách B ở mục 5, không gọi `loadById` không có phạm vi. Các hàm repository/PDP/audit là **điểm tích hợp giả mã**; triển khai thực tế phụ thuộc framework và persistence layer.

```ts
async function getDocument(request: Request, reply: Reply) {
  const requestId = createServerRequestId();
  const actor = await authenticateRequest(request);
  if (!actor) {
    return reply.status(401).send({ error: "UNAUTHENTICATED", requestId });
  }

  const documentId = parseDocumentId(request.params.documentId);
  if (!documentId) {
    return reply.status(404).send({ error: "NOT_FOUND", requestId });
  }

  // Không lấy document.tenantId từ client.
  let document: DocumentRecord | null;
  try {
    document = await documents.loadByIdFromTrustedStore(documentId);
  } catch {
    return reply.status(503).send({ error: "ACCESS_UNAVAILABLE", requestId });
  }

  if (!document) {
    return reply.status(404).send({ error: "NOT_FOUND", requestId });
  }

  let membership: Lookup<Membership>;
  let acl: AclSnapshot;
  try {
    membership = await memberships.loadForUserAndTenant(
      actor.id, document.tenantId
    ); // Lookup<Membership>: phân biệt not_found và unavailable.
    acl = await grants.loadCompleteUserAcl(
      document.tenantId, document.id
    ); // AclSnapshot: chỉ complete khi truy vấn đầy đủ.
  } catch {
    // PIP lỗi: không tự suy ra membership hay ACL allow.
    return reply.status(503).send({ error: "ACCESS_UNAVAILABLE", requestId });
  }

  const decision = decideObjectAction(
    actor, "document:read", document, membership, acl, Date.now()
  );

  await auditAuthorization({
    requestId, actorId: actor.id, action: "document:read",
    resourceId: document.id, tenantId: document.tenantId,
    effect: decision.effect, reasonCode: decision.reason
  });

  if (decision.effect === "Indeterminate") {
    return reply.status(503).send({ error: "ACCESS_UNAVAILABLE", requestId });
  }
  if (decision.effect !== "Permit") {
    // Với API private này, che giấu sự tồn tại của tài liệu bị deny.
    return reply.status(404).send({ error: "NOT_FOUND", requestId });
  }

  reply.header("Cache-Control", "no-store");
  return reply.status(200).send({
    data: { id: document.id, tenantId: document.tenantId },
    requestId
  });
}
```

Trong ứng dụng thực tế, `memberships.loadForUserAndTenant` và `grants.loadCompleteUserAcl` phải **phân biệt không có bản ghi với truy vấn hỏng**; khi nguồn ném exception hoặc báo `unavailable`, handler đều không thực thi. Cần tránh biến sự cố PIP thành danh sách quyền rỗng rồi vô tình kích hoạt nhánh `Permit`. Audit lỗi hạ tầng cũng cần tuân thủ chính sách bảo mật, không lộ thông tin tenant qua response.

**Quan trọng:** Ví dụ chỉ trả ID và tenantId để minh họa projection; một API thật phải kiểm tra quyền xem **từng field** trước khi trả dữ liệu. Nếu việc công bố tenantId là thông tin nhạy cảm, không đưa trường đó vào response cho quyền `document:read`. Phản hồi lỗi nên trung tính và không chứa owner, ACL, role hoặc tenant của đối tượng bị chặn.

### Có nên trả 403 hay 404?

`403 Forbidden` thích hợp khi caller đã được phép biết đối tượng tồn tại nhưng không được thực hiện action. Với object riêng tư, `404 Not Found` cho cả ID không tồn tại và ID tồn tại nhưng không đủ quyền có thể hạn chế **object enumeration**. Cần thống nhất status, body, header và xem xét khác biệt về timing/cache; chỉ đổi status chưa đảm bảo chống dò tuyệt đối.

## 9. Ràng buộc tenant trong database: defense in depth

Thực thi policy tại PEP là lớp chính. Cơ sở dữ liệu có thể bổ sung rào chắn để một truy vấn viết sai khó đọc/ghi chéo tenant hơn.

### Truy vấn có tenant filter

```sql
SELECT id, tenant_id, title
FROM documents
WHERE id = :document_id
  AND tenant_id = :verified_tenant_id;
```

`verified_tenant_id` phải được xác minh bằng membership/scope và quan hệ object, không dùng một header tự khai. Tenant filter **không thay thế** ACL/role. Một actor trong cùng org_a vẫn có thể không được đọc mọi tài liệu org_a.

### Composite foreign key cho resource cha–con

Giả sử document tham chiếu project. Nếu chỉ ràng buộc `documents.project_id -> projects.id` mà không kiểm tra tenant, một document org_a có thể tham chiếu project org_b do bug ghi dữ liệu.

```sql
-- Ví dụ PostgreSQL, minh họa cấu trúc ràng buộc.
CREATE TABLE projects (
  tenant_id uuid NOT NULL,
  id uuid NOT NULL,
  PRIMARY KEY (tenant_id, id)
);

CREATE TABLE documents (
  tenant_id uuid NOT NULL,
  id uuid NOT NULL,
  project_id uuid NOT NULL,
  title text NOT NULL,
  PRIMARY KEY (tenant_id, id),
  FOREIGN KEY (tenant_id, project_id)
    REFERENCES projects (tenant_id, id)
);
```

Khóa ngoại tổ hợp giúp **không thể** tạo document ở tenant A trỏ project của tenant B trong mô hình này, nếu dữ liệu và constraint được duy trì đúng. Với các quan hệ owner/group/ACL khác cũng cần thiết kế invariant tương ứng. Không tắt constraint để “khắc phục” lỗi phân quyền trong production mà không đánh giá hậu quả.

### Row-Level Security (RLS) là lớp bảo vệ bổ sung

Với PostgreSQL, RLS có thể lọc bản ghi theo tenant do session DB **được ứng dụng tin cậy đặt**:

```sql
-- Ví dụ ý tưởng; cần thiết kế role/transaction/connection pool.
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;

CREATE POLICY documents_tenant_policy ON documents
  USING (
    tenant_id = NULLIF(
      current_setting('app.tenant_id', true), ''
    )::uuid
  )
  WITH CHECK (
    tenant_id = NULLIF(
      current_setting('app.tenant_id', true), ''
    )::uuid
  );
```

Khi triển khai, service phải xác minh membership/scope trước khi đặt `app.tenant_id`; dùng `SET LOCAL`/cấu hình theo transaction có kiểm soát để không **rò tenant context giữa các request** trong connection pool. Thiếu setting sẽ không khớp tenant hợp lệ; giá trị sai cú pháp có thể gây lỗi an toàn.

**Không coi RLS là toàn bộ authorization**: policy trên chỉ bảo vệ tenant, **chưa** chứng minh owner/ACL, action và điều kiện ABAC. Người sở hữu bảng, role có `BYPASSRLS` hoặc tài khoản đặc quyền có thể không chịu cùng hạn chế RLS trong một số cấu hình; cần kiểm soát DB role, cân nhắc `FORCE ROW LEVEL SECURITY` theo kiến trúc và kiểm thử bằng đúng role ứng dụng.

## 10. Update/delete và điều kiện thay đổi đồng thời (TOCTOU)

Đối với thao tác ghi, bước “đã kiểm tra tenant/object” và bước “ghi xuống DB” có thể cách nhau vài mili giây. Trong khoảng đó, object có thể chuyển tenant, owner đổi, role bị thu hồi hoặc ACL bị sửa.

**Không nên** làm:

```ts
const document = await documents.findById(request.params.id);
if (document && canEdit(currentUser, document)) {
  await documents.updateById(document.id, request.body);
}
```

Nếu `updateById` chỉ cập nhật bằng ID, không kiểm tra tenant/version/permission còn hợp lệ, có thể xuất hiện **time-of-check to time-of-use (TOCTOU)**. Đặc biệt khi ID không duy nhất toàn cục, `UPDATE ... WHERE id = ?` là thiếu khóa tenant.

Một hướng an toàn hơn:

```sql
-- Minh họa cập nhật có điều kiện. Chưa bao gồm toàn bộ ACL/ReBAC.
UPDATE documents AS d
SET title = :validated_title,
    version = d.version + 1
WHERE d.id = :document_id
  AND d.tenant_id = :verified_tenant_id
  AND d.version = :expected_version
  AND d.state = 'active'
  AND EXISTS (
    SELECT 1 FROM tenant_memberships AS m
    WHERE m.tenant_id = d.tenant_id
      AND m.user_id = :authenticated_user_id
      AND m.active = true
      AND m.role IN ('editor', 'tenant_admin')
  )
RETURNING d.id, d.version;
```

**Quan trọng:** Query này chỉ minh họa cách ràng buộc tenant, membership và version; **chưa** kiểm tra quyền trên object, explicit deny, hết hạn grant, MFA hoặc tính nhất quán với thay đổi membership đồng thời. Với action nhạy cảm, cần transaction/locking hoặc các guard/version/consistency token bao trùm **toàn bộ dữ liệu ảnh hưởng quyền**, không chỉ version của document.

Nếu cập nhật không trả bản ghi, phải phân biệt lỗi nghiệp vụ theo chính sách response (ví dụ `404` để che giấu, `409`/`412` khi actor được phép biết conflict). Không coi “không cập nhật được” là lý do để thử lại bằng truy vấn bỏ tenant filter.

## 11. Quan hệ cha–con và đối tượng có tenant suy ra

Không phải object nào cũng có `tenantId` trực tiếp. Có thể là:

```text
org_a (tenant)
  project p_1
    folder f_5
      document doc_17
        comment comment_9
        attachment attachment_3
```

Khi caller yêu cầu `GET /comments/comment_9`, service phải xác định comment **thuộc document nào**, document thuộc project/tenant nào, rồi mới xét quyền đọc comment theo policy. Không mặc định comment thuộc “tenant đang chọn” chỉ vì chính nó không có `tenantId`.

### Nested route có hai ID từ client

Ví dụ `GET /projects/p_1/documents/doc_17`. Cần xác minh **document thật sự thuộc project p_1**, không chỉ:

1. Kiểm tra Alice có quyền trên `p_1`.
2. Tải `doc_17` riêng bằng ID.
3. Trả document mà không kiểm tra `document.projectId === p_1`.

Kẻ tấn công có thể chọn một project được phép và ghép với document của project/tenant khác.

```sql
-- Khớp cả quan hệ object-parent và tenant.
SELECT d.id, d.tenant_id, d.title
FROM documents AS d
JOIN projects AS p
  ON p.id = d.project_id
 AND p.tenant_id = d.tenant_id
WHERE p.id = :project_id
  AND d.id = :document_id
  AND d.tenant_id = :authorized_tenant_id;
```

Với quan hệ đa cấp, phải có ràng buộc tương đương cho folder, attachment, comment hoặc invoice line. Nếu dữ liệu cha–con mâu thuẫn tenant, đây là **lỗi tính toàn vẹn**; không tự “chọn một tenant” thuận lợi cho phép truy cập.

### Resource thuộc nhiều tenant hoặc scope dùng chung

Một số sản phẩm thật sự có object dùng chung. Lúc đó mô hình có thể là **owner tenant** cộng các quan hệ grant, hoặc tập scope được phép. Cần định nghĩa:

- Tenant nào quản lý/vận hành object?
- Actor nào có thể đọc, sửa, chia sẻ, thu hồi?
- Thuộc tính/field nào được công bố cho tenant nhận chia sẻ?
- Việc chuyển owner tenant, hết hạn chia sẻ hoặc thu hồi được áp dụng ra sao?

**Không** chỉ đặt `tenant_id = null` và bỏ qua kiểm tra tenant; cũng không suy “cùng liên kết chia sẻ” là quyền cập nhật hoặc xóa.

## 12. Chia sẻ xuyên tenant và service account

### Ngoại lệ cross-tenant phải có policy riêng

Ví dụ nhân viên org_a được chia sẻ **quyền đọc** hợp đồng của org_b:

```text
resource.ownerTenant = org_b
grantee = user:alice (org_a)
permission = contract:read
scope = contract_8
validUntil = time-limited
issuer = actor có quyền share của org_b
```

Luồng đọc cần xác minh **grant còn hiệu lực, issuer đủ thẩm quyền lúc cấp, phạm vi resource đúng, action đúng, grantee đúng và các ràng buộc ABAC khác**. Không coi grant chia sẻ là membership toàn tenant B. Chia sẻ phải có chính sách chống leo thang quyền khi actor muốn cấp `contract:update` hoặc cấp cho nhóm/cả tenant.

### Service-to-service không được “siêu quyền” theo mặc định

Một background worker hoặc service account cũng là **principal** có scope. Chẳng hạn export worker chỉ nên đọc object thuộc tenant/job đã được xác minh; một header `X-Tenant-Id` do caller tự gửi không tự cấp service quyền đọc tenant đó.

Nếu một service chạy thay mặt người dùng (**delegation/on-behalf-of**), cần biểu diễn cả workload identity lẫn actor/subject được đại diện. Quyền workload và quyền người dùng phải được kết hợp theo chính sách rõ ràng, không dùng đặc quyền rộng của service để bỏ qua đối tượng.

## 13. Query danh sách, tìm kiếm, cache và response

### List/search/count cũng phải lọc theo object tenant

Đối với `GET /documents`:

- Xác định các tenant mà actor có quyền sử dụng và policy tương ứng.
- Lọc tập tài liệu theo tenant và điều kiện quyền trên từng object **trước khi tính pagination/aggregate**.
- Không trả `total`, facet, gợi ý tìm kiếm, metadata hoặc sort key của object ngoài phạm vi.
- Kiểm soát quyền theo field: `document:read-summary` không tự cấp `document:read-content`, `export` hay xem ACL.

Truy vấn có `WHERE tenant_id = :trustedTenant` chỉ thu hẹp phạm vi **tenant**, nhưng vẫn có thể lộ tài liệu riêng tư của đồng nghiệp trong cùng tổ chức nếu policy yêu cầu ACL. Cần kết hợp authorization-aware filtering đúng với rule ứng dụng.

### Cache phải có khóa và thời hạn gắn với tenant/object

Một cache `canRead(user, docId)` không đủ nếu ID lặp lại giữa tenant hoặc quyền bị thay đổi. Những yếu tố thường phải được phản ánh:

```text
principal + action + resourceType + resourceId
+ objectTenant + policyVersion
+ membership/ACL/relationshipRevision
+ context bắt buộc + expiry/TTL
```

Không nhất thiết nhét mọi attribute nhạy cảm vào cache key; có thể dùng digest/version phù hợp. Khi role bị thu hồi, document chuyển tenant, parent thay đổi hoặc share link hết hạn, phải vô hiệu hóa/revalidate theo cam kết độ trễ thu hồi. Một `Permit` từng đúng ở org_a không thể dùng lại cho org_b.

### Response che giấu thông tin

Với resource riêng tư, khi actor không được biết sự tồn tại, API có thể trả cùng `404 NOT_FOUND` cho cả ID không tồn tại và ID thuộc tenant khác. Tránh lộ owner, tên tenant, ACL, classification hoặc lý do chi tiết trong response. Header, validator như `ETag`, kích thước file, `HEAD`, `Range` và lỗi phân trang cũng có thể làm lộ sự tồn tại.

Response dữ liệu được phép nên dùng **DTO/serializer allowlist**, không trả nguyên entity DB chứa `tenantInternalSettings`, `shares`, `ownerEmail` hoặc field nhạy cảm khác nếu action chưa cho phép.

## 14. Kiểm toán và giám sát truy cập sai tenant

Audit có thể giúp phân biệt bug, cấu hình sai và hành vi dò ID:

| Trường audit nội bộ | Mục đích |
| --- | --- |
| `requestId`, `actorId`, `principalType` | Tương quan truy cập theo actor |
| `action`, `resourceType`, `resourceId` | Xác định thao tác và object |
| `resourceTenantId`, `tenantScopeUsed` nếu an toàn để ghi | Phát hiện mismatch tenant |
| `decisionEffect`, `reasonCode` | Phân biệt `Deny`, `Indeterminate`, sai tenant hoặc thiếu ACL |
| `policyVersion`, `membershipVersion`, `aclVersion` | Giải thích quyết định và độ tươi |
| `enforcement`, `businessOutcome` | Biết thao tác đã bị chặn hay DB đã commit |

Không đưa chi tiết audit nội bộ ra response cho actor không đủ quyền. Không ghi access token, cookie, secret, toàn bộ document, nội dung hợp đồng hoặc dữ liệu cá nhân không cần thiết vào log.

Theo dõi tỷ lệ request bị chặn do `TENANT_MISMATCH`, nhiều ID khác nhau từ một actor, thay đổi đột ngột sau deploy, lỗi truy vấn không có tenant filter và sự kiện service account đọc ngoài scope. Những chỉ số này hỗ trợ phát hiện rủi ro, **không thay thế enforcement**.

## 15. Lỗi phổ biến và cách khắc phục

| Sai lầm | Ví dụ | Hậu quả / hướng sửa |
| --- | --- | --- |
| Tin tenant trong URL/body | `request.body.tenantId` dùng thẳng cho quyền | Kiểm tra membership và tenant thật từ DB |
| Chỉ kiểm tra role | `editor` cập nhật mọi document | Ràng buộc role với tenant và ACL object |
| Dùng role ở tenant khác | `admin@org_a` được xem object org_b | Chọn membership của **object tenant** |
| Bỏ tenant ở truy vấn | `SELECT * FROM documents WHERE id=?` | Dùng tenant filter khi phù hợp, enforce policy trước egress |
| ID lặp giữa tenant | `id=17` trả row của tenant đầu tiên | Dùng khóa kép `(tenant_id,id)` và index/constraint |
| Sai quan hệ nested route | Project A được phép + document B | So cả parent ID, tenant và object permission |
| Tenant object `null` → public | Dữ liệu thiếu scope được coi là công khai | Quy tắc scope explicit; thiếu → không `Permit` |
| Grant share mở toàn tenant | Một link chỉ đọc thành quyền editor | Kiểm tra grantee/action/resource/expiry |
| Service account có quyền chung | Worker xuất dữ liệu mọi tenant | Workload scope, delegation và job scope rõ |
| Cache `Permit` không có tenant | Quyền doc A bị dùng cho doc B | Key/version/TTL gắn đúng tenant và resource |
| Đổi tenant sau kiểm tra | Object chuyển tenant trước lúc update | Transaction/guard bao trùm state và quyền |
| RLS đặt context từ client | `SET app.tenant_id` theo header chưa tin | Chỉ đặt bằng nguồn server đã kiểm tra, transaction-local |
| Chỉ bảo vệ GET | Export/download/batch không kiểm tra | Enforce trên mọi action và điểm thực thi |
| Response lỗi lộ owner/tenant | `403: thuộc org_secret` | Thông điệp tối giản, audit riêng |

## 16. Ma trận kiểm thử object tenant

Hãy chuẩn bị ít nhất hai tenant và các đối tượng khác nhau: `org_a` với `doc_a1`/`doc_a2`; `org_b` với `doc_b1`; người dùng Alice có `editor@org_a`, `viewer@org_b`; Bob có `editor@org_b`. Một số quyền ACL chỉ được gán trên từng document.

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Alice đọc `doc_a1` khi có grant/owner hợp lệ | `Permit` theo chính sách |
| Alice sửa `doc_a1`, role editor và có quyền object | `Permit` nếu mọi điều kiện khác đủ |
| Alice sửa `doc_a2` cùng tenant nhưng không có grant/owner | `Deny` |
| Alice dùng role `editor@org_a` để sửa `doc_b1` | `Deny` — tenant object là org_b |
| Alice có `viewer@org_b` và grant update `doc_b1` | `Deny` nếu role đặt trần update |
| Bob org_b gửi `tenantId=org_a` để đọc `doc_a1` | Không cấp quyền từ giá trị client |
| Client gửi `isAdmin=true` hoặc tự đổi role | Không ảnh hưởng thuộc tính server đáng tin |
| Actor đổi `documentId` liên tục để dò tài liệu | Không lộ dữ liệu; phản hồi che giấu phù hợp |
| ID 17 tồn tại ở hai tenant trong schema composite | Truy vấn trả đúng `(tenant_id,17)`; không trộn object |
| Document có `tenant_id=null` do dữ liệu hỏng | Không `Permit`; xử lý như dữ liệu không hợp lệ |
| Membership org_b không tồn tại có xác nhận từ DB | `Deny`, khác với lỗi truy vấn |
| DB/PIP timeout khi tải membership/ACL | `Indeterminate`/lỗi an toàn, không `Permit` |
| Role/ACL bị thu hồi sau khi cache `Permit` | Không dùng quyết định cũ vượt cam kết thu hồi |
| Document chuyển từ org_a sang org_b | Quyền/ACL/cache cũ được tính lại theo policy |
| Document org_a tham chiếu project org_b | Ràng buộc dữ liệu chặn hoặc hệ thống không cấp quyền |
| Nested route có project hợp lệ nhưng document từ tenant khác | Không trả document; xác minh quan hệ thật |
| Comment/attachment thiếu tenant trực tiếp | Xác minh tenant qua parent chain đáng tin |
| `GET /documents` có 100 document nhiều tenant | `items`, `total`, facet chỉ phản ánh quyền được phép |
| `HEAD` hoặc `Range` trên file tenant khác | Không lộ metadata/byte trái quyền |
| User được cấp read cross-tenant trên đúng một document | Chỉ `read` theo grant; không thành membership toàn tenant |
| Grant share hết hạn/được revoke | Không còn `Permit` theo độ trễ thu hồi định trước |
| Background worker xử lý job tenant A nhưng nhận ID tenant B | Không đọc/ghi B, audit mismatch |
| Object ACL đổi giữa `Permit` và commit | Guard/recheck chặn side effect trái quyền |
| API REST bảo vệ nhưng GraphQL/export không kiểm tra | Test phải phát hiện đường bypass |
| RLS không có app tenant context trong phiên DB | Không trả row ngoài scope; fail closed |
| Connection pool tái sử dụng kết nối từ tenant A sang B | Không để context RLS của A rò sang request B |
| Audit cross-tenant được đọc bởi admin org_a | Không trả log org_b nếu không có quyền đặc biệt |

### Bài tập tình huống

**Tình huống A — Đổi ID trong cùng tenant.** Lan có `editor@org_a`, được cập nhật `doc_a1`. API chỉ kiểm tra `editor` rồi Lan thay URL sang `doc_a2` của đồng nghiệp. Vì sao vẫn là lỗi dù tenant không đổi?

**Trả lời:** Kiểm tra tenant mới chỉ xác minh **ranh giới tổ chức**, chưa chứng minh quyền trên **object cụ thể**. Phải kiểm tra owner/ACL/quan hệ hoặc quyền rộng được policy cho phép tường minh.

**Tình huống B — Mượn role của tenant khác.** Lan là `admin@org_a` và `viewer@org_b`. Khi sửa `doc_b1`, server thấy Lan “có role admin” ở đâu đó. Có được `Permit` không?

**Trả lời:** Không. Phải lấy role assignment **trong tenant của `doc_b1`**, tức org_b; sau đó kiểm tra action và object permission.

**Tình huống C — Ghép parent hợp lệ với child sai.** User được xem project `p_a` trong org_a nhưng request `GET /projects/p_a/documents/doc_b`, với `doc_b` thuộc org_b. Nếu code chỉ kiểm tra project `p_a`, có an toàn không?

**Trả lời:** Không. Phải xác minh tài liệu thật thuộc project/tenant đã kiểm tra và actor có quyền trên chính document.

**Tình huống D — RLS thay thế toàn bộ policy?** Database lọc `tenant_id` qua RLS. Một user org_a dùng cùng token xem tài liệu riêng tư của đồng nghiệp org_a. RLS đã đủ chưa?

**Trả lời:** Chưa. RLS chỉ bảo vệ điều kiện tenant của policy ví dụ; cần thêm quyền theo object, action, ACL hoặc quan hệ và các điều kiện ngữ cảnh.

**Tình huống E — Link chia sẻ xuyên tenant.** Alice ở org_a được cấp `contract:read` trên `contract_8` của org_b. Có thể cho Alice `contract:update` hoặc đọc mọi hợp đồng org_b không?

**Trả lời:** Không. Grant phải được ràng buộc với đúng actor/action/resource/expiry. Chia sẻ một object không tạo quyền toàn tenant hoặc mở rộng action.

**Tình huống F — Xóa tenant filter khi lỗi.** Khi truy vấn `WHERE id=? AND tenant_id=?` không có kết quả, code fallback `WHERE id=?` để “tìm tài liệu”. Rủi ro?

**Trả lời:** Đã bỏ ràng buộc phân quyền quan trọng; object tenant khác có thể bị trả về. Nếu cần tìm nguyên nhân nội bộ, thực hiện qua kênh vận hành có quyền riêng, không dùng fallback để trả data cho caller.

## 17. Checklist trước khi triển khai

- [ ] Tenant thật của object được lấy từ repository/PIP có thẩm quyền, không dựa vào UI/body/header?
- [ ] Membership/role được tải **theo object tenant**, không dùng role toàn cục hoặc role ở tenant khác?
- [ ] Action có tên rõ và được kiểm tra riêng trên từng object?
- [ ] Owner, ACL, ReBAC, ABAC và explicit deny được đánh giá đầy đủ theo chính sách?
- [ ] ID chỉ duy nhất theo tenant được truy vấn bằng khóa kép `(tenant_id,id)`?
- [ ] Route nested kiểm tra quan hệ parent–child và tenant xuyên toàn chuỗi?
- [ ] Object có scope chung hoặc chia sẻ xuyên tenant có policy riêng, không suy public từ null?
- [ ] Query đọc/ghi có tenant filter khi phù hợp; DB có constraint/RLS bổ sung và được kiểm thử?
- [ ] Mọi lỗi PIP/membership/ACL đều fail closed, không dùng default mở quyền?
- [ ] Transaction/guard bảo vệ trước thay đổi object tenant, role, ACL giữa check và commit?
- [ ] Decision/response cache phản ánh principal, action, object, tenant, policy và phiên bản quyền?
- [ ] List/search/count, download, export, GraphQL, job và service-to-service đều enforce tương đương?
- [ ] Response lỗi không lộ sự tồn tại/tenant/owner ngoài quyền; audit đủ điều tra nhưng không log secret?
- [ ] Negative test có thay object ID, tenant, parent ID, role và thử đồng thời/thu hồi/cache?

## 18. Kết luận

**Kiểm tra object tenant** là một bước không thể thiếu của phân quyền **cấp đối tượng** trong hệ thống nhiều tenant. Một tài nguyên chỉ được truy cập khi server xác định **tenant thật** của nó, đối chiếu principal với membership và quyền **trong đúng tenant**, kiểm tra action và quyền **trên chính object**, rồi thực thi theo chính sách RBAC/ABAC/ACL/ReBAC đã định.

Đừng nhầm tenant đang chọn ở UI, tenant có trong token hoặc role “admin” ở một tổ chức khác với **quyền trên object**. Hãy dùng query/constraint/RLS làm lớp bảo vệ bổ sung, xác minh quan hệ cha–con, ràng buộc giao dịch chống TOCTOU, quản lý cache và thu hồi, đồng thời kiểm thử BOLA/IDOR cả **trong cùng tenant** và **chéo tenant**. Khi thiếu bằng chứng đáng tin, **không cấp quyền**; khi có ngoại lệ chia sẻ, hãy định nghĩa ngoại lệ tường minh và kiểm toán được.
