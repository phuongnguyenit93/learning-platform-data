# Resource collaborator: phân quyền dựa trên quan hệ cộng tác với tài nguyên

Trong ứng dụng quản lý tài liệu, Lan tạo tài liệu `DOC-42` của tenant `T1` và mời Bình cùng biên tập. Bình không nhất thiết phải có role `editor` cho **mọi tài liệu của tenant**; Bình chỉ cần quyền chỉnh sửa `DOC-42` sau khi quan hệ cộng tác được chấp nhận và có hiệu lực. Ngược lại, An được mời làm người xem nhưng chưa chấp nhận lời mời thì không nên tự động được truy cập tài liệu private.

**Resource collaborator** là một chủ thể có **quan hệ cộng tác được xác thực và còn hiệu lực với một tài nguyên cụ thể**, ví dụ `Bình --editor--> DOC-42`. Thay vì chỉ hỏi “Bình có role editor toàn tenant không?”, hệ thống hỏi **“Bình có quan hệ nào với DOC-42, quan hệ ấy cấp action gì và còn hợp lệ không?”**. Đây là một cách triển khai **Relationship-Based Access Control (ReBAC)**, thường phối hợp với RBAC và ABAC.

Bài thuộc chương **Relationship-based** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Nội dung vận dụng mô hình **subject – action – resource – context**, phân biệt xác thực và quyết định cấp quyền, chú trọng quyền cấp đối tượng, tenant, thực thi tại server, policy, kiểm toán và kiểm thử lỗ hổng truy cập.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **owner**, **collaborator**, **relation**, **permission/action** và phân biệt chúng với role toàn tenant.
2. Mô hình hóa các quan hệ trực tiếp và quan hệ kế thừa (qua project, folder, group), xác định rõ khi nào được phép kế thừa.
3. Xây dựng các quy tắc đọc, bình luận, sửa và chia sẻ tài nguyên với điều kiện membership, trạng thái, độ nhạy cảm và thời hạn.
4. Thiết kế vòng đời collaborator: mời, chấp nhận, nâng/hạ quyền, thu hồi, hết hạn, rời tenant và xóa tài nguyên.
5. Thực hành SQL, TypeScript/PDP và PEP API, hiểu rủi ro stale cache, TOCTOU, BOLA/IDOR và kiểm thử quyền đối tượng.

## 2. Resource collaborator thực chất là gì?

Một ứng dụng thường có ba loại quan hệ riêng biệt:

| Quan hệ | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Owner** | `Lan owner DOC-42` | Quan hệ sở hữu hoặc trách nhiệm chính do nghiệp vụ xác lập |
| **Collaborator** | `Bình editor DOC-42` | Một người được cộng tác trên tài nguyên, với các action cụ thể |
| **Tenant/project membership** | `Bình member T1`, `Bình member project A` | Người dùng thuộc một nhóm/phạm vi; không mặc nhiên có quyền với mọi tài nguyên private |

Trong mô hình minh họa, quan hệ collaborator có thể mang một nhãn vai trò **gắn với tài nguyên**:

```text
(subject: user/Bình, relation: editor, object: document/DOC-42)
(subject: user/An,   relation: viewer, object: document/DOC-42)
```

`editor` ở đây là **quan hệ trên DOC-42**, khác `editor` cấp tenant trong RBAC. Một người có thể là `viewer` của `DOC-42`, `editor` của `DOC-43` và không có quan hệ nào với `DOC-44` dù cả ba tài liệu cùng thuộc `T1`.

### 2.1. Collaborator không đồng nghĩa owner

Người sở hữu có thể được phép quản lý cộng tác viên, trong khi editor chỉ được sửa nội dung. Đừng suy diễn rằng editor tự có quyền `document:share`, `document:delete`, `document:transfer-owner` hay `member:assign-role`.

Ngay cả owner cũng không được vượt qua các quy tắc bắt buộc: tenant hợp lệ, tài khoản active, phân loại tài liệu, giữ lại pháp lý, hoặc policy ngăn thao tác khi tài liệu đã khóa. **Quan hệ sở hữu là một căn cứ cấp quyền, không phải giấy phép bỏ qua mọi policy.**

### 2.2. Collaborator khác RBAC và ABAC thế nào?

| Mô hình | Câu hỏi chủ yếu | Ví dụ |
| --- | --- | --- |
| **RBAC** | User có permission qua role nào, trong scope nào? | Bình có role `tenant_editor` ở `T1`? |
| **ABAC** | Các thuộc tính subject/action/resource/context có đáp ứng rule? | `status=draft`, tài liệu chưa khóa, MFA còn mới? |
| **ReBAC** | Có quan hệ hợp lệ nào nối user với object? | Bình có quan hệ `editor` trực tiếp với `DOC-42`? |

Các mô hình có thể **kết hợp** thay vì loại trừ nhau. Một chính sách ví dụ: chỉ thành viên `T1` được cộng tác; Bình phải có quan hệ `editor` trên `DOC-42`; tài liệu đang `draft`; và tài khoản của Bình chưa bị vô hiệu hóa. Một role quản trị tenant khác có thể được cấp quyền duyệt lời mời nhưng **không tự có quyền đọc nội dung tài liệu private**.

## 3. Biểu diễn quan hệ thành đồ thị phân quyền

Mô hình ReBAC thường xem chủ thể và tài nguyên như **nút**, mối quan hệ là **cạnh**. Với tài liệu private:

```mermaid
flowchart LR
    A[Lan] -->|owner| D[DOC-42 thuộc T1]
    B[Bình] -->|editor: active| D
    C[An] -.->|viewer: invited, chưa active| D
    B -->|member| T[Tenant T1]
    A -->|member| T
    D -->|belongs_to| T
    T2[Tenant T2] -.->|không phải scope| D
```

Đồ thị minh họa rằng **cạnh collaborator phải có hiệu lực** mới được xét. Một lời mời đang chờ không giống cạnh `viewer: active`. Ngoài ra, quan hệ membership đúng tenant vẫn là điều kiện cần trong policy ví dụ; có cạnh editor đến DOC-42 **không tự cho phép vượt tenant**.

### 3.1. Quan hệ trực tiếp

**Direct relationship** gắn một principal cụ thể với object:

```text
document:DOC-42#owner     @ user:lan
document:DOC-42#editor    @ user:binh
document:DOC-42#viewer    @ user:an      (invited, not active)
```

Cú pháp `object#relation @ subject` chỉ là cách biểu diễn minh họa. Quan hệ cần thêm metadata như tenant, trạng thái, hạn dùng, người cấp quyền và phiên bản. Một bảng “ai đã được mời” **không được đồng nhất** với một bảng “ai đang có quyền”.

### 3.2. Quan hệ gián tiếp và kế thừa

Ứng dụng có thể quyết định: thành viên nhóm biên tập của project `P1` được chỉnh sửa tài liệu thuộc `P1`, chẳng hạn:

```text
user/Bình -> member_of -> group/G-Editors
group/G-Editors -> editor_of -> project/P1
document/DOC-42 -> belongs_to -> project/P1
```

Về mặt logic, một đường quan hệ được cho phép có thể dẫn tới quyền `document:update`. Nhưng **không được tự suy ra kế thừa chỉ vì có đường đồ thị**. Policy phải nói rõ cạnh nào có ý nghĩa cấp quyền, số bước nào được phép, điều kiện tenant và ngoại lệ của tài liệu private. Ví dụ, `member_of_project` có thể cấp quyền đọc tài liệu công khai trong dự án nhưng **không cấp quyền trên mọi tài liệu riêng tư**.

**Cẩn trọng:** khi một document bị chuyển sang project khác, quyền kế thừa có thể đổi. Việc đổi `projectId`, `folderId`, `ownerId` hoặc quan hệ group là một thao tác nhạy cảm riêng, không phải field có thể sửa tự do bằng `document:update`.

### 3.3. Đường đi trong đồ thị không phải bằng chứng duy nhất

Một engine đồ thị có thể xác định `user:binh` là member của group được chia sẻ, nhưng PEP vẫn phải kiểm tra:

- User đã được xác thực và account còn active.
- Tenant của object và subject được xác minh, hoặc có quy trình guest/cross-tenant được phê duyệt riêng.
- Relation có trạng thái active, chưa hết hạn, không bị thu hồi; policy version còn hiệu lực.
- Action được relation cấp (read, comment, update, share...), không suy diễn từ nhãn bất kỳ.
- Object hiện còn tồn tại, không bị khóa/xóa, các rule ABAC/classification vẫn đạt.

## 4. Từ relation đến permission: định nghĩa rõ quyền của collaborator

Giả sử `DOC-42` là tài liệu private, có owner Lan. Sản phẩm định nghĩa ba quan hệ collaborator:

| Quan hệ trên document | `document:read` | `document:comment` | `document:update` | `document:share` |
| --- | --- | --- | --- | --- |
| `viewer` | Có | Không | Không | Không |
| `commenter` | Có | Có | Không | Không |
| `editor` | Có | Có | Có khi được phép sửa | Không |
| `owner` | Có | Có | Có khi được phép sửa | Có khi đủ điều kiện |

Đây là **permission map của ứng dụng minh họa**, không phải chuẩn bắt buộc. Một sản phẩm có thể có role `can-share` riêng hoặc người dùng chỉ được mời cộng tác viên qua luồng phê duyệt. Dù policy nào, **không cho editor tự động chuyển thành owner hay tự cấp quyền share** chỉ vì họ đang sửa được nội dung.

### 4.1. Tài liệu chia sẻ trong tenant và tài liệu private

Tài liệu `visibility=tenant` có thể cho mọi thành viên active trong tenant đọc **theo policy đã thiết kế**, ngay cả khi không có cạnh collaborator trực tiếp. Nhưng điều đó không tự cấp quyền bình luận, chỉnh sửa hoặc mời người khác. Với tài liệu `visibility=private`, chỉ owner, collaborator active hoặc nhánh quan hệ được policy phê duyệt mới được đọc.

| Người yêu cầu | Tài liệu | Quan hệ | Action | Kỳ vọng |
| --- | --- | --- | --- | --- |
| Bình ở `T1` | DOC-42 private, draft | `editor` active | `update` | **ALLOW** nếu object/context đạt |
| Bình ở `T1` | DOC-43 private | Không có | `read` | **DENY** |
| An ở `T1` | DOC-42 private | `viewer` invited | `read` | **DENY** cho tới khi lời mời active |
| An ở `T1` | DOC-42 private | `viewer` active | `read` | **ALLOW** |
| An ở `T1` | DOC-42 private | `viewer` active | `update` | **DENY** |
| Bình ở `T2` | DOC-42 thuộc `T1` | Cạnh editor lỗi thời | `update` | **DENY** vì scope tenant |
| Lan owner | DOC-42 đã archived | Owner | `update` | **DENY** theo chính sách trạng thái |

### 4.2. Quan hệ không thay thế ngữ cảnh

Ví dụ collaborator `editor` chỉ được sửa khi `status=draft` và `locked=false`; owner muốn mời người khác phải xác thực tăng cường gần đây; người không có clearance thích hợp không được đọc tài liệu `restricted` chỉ vì có cạnh editor. Đây là cách kết hợp **ReBAC cho quan hệ**, **ABAC cho trạng thái và ngữ cảnh**, và có thể **RBAC cho quyền quản trị lời mời**.

### 4.3. Quy tắc hợp nhất nhiều quan hệ

Nếu user có cả `viewer` và `editor` thông qua những nguồn cấp khác nhau, hệ thống phải quy định rõ cách tính quyền. Trong ví dụ trực tiếp ở bài này, có **một quan hệ hiện hành cho mỗi user–document**, nên không cần gộp vai trò. Với group/project inheritance, có thể dùng hợp các grant đã được phê duyệt nhưng **không được dùng một ALLOW để vượt qua tenant, classification hoặc DENY bắt buộc**.

Trường hợp có rule cấm tường minh (ví dụ `document:blocked-user`) cần định nghĩa thuật toán kết hợp như deny-overrides, không tùy tiện coi quan hệ editor luôn thắng.

## 5. Vòng đời quan hệ cộng tác

Một collaborator không chỉ có role; quan hệ còn có **trạng thái và thời hạn**. Ví dụ:

```text
ABSENT -> INVITED -> ACTIVE -> REVOKED
                     |           ^
                     +-> EXPIRED -+
INVITED -> DECLINED / EXPIRED
```

Đây là sơ đồ **ngữ nghĩa**; trong database có thể chỉ lưu `state` và `expiresAt`, còn `EXPIRED` được suy ra khi đọc. Điều quan trọng là **cạnh chưa active không được tính thành permission**.

### 5.1. Mời collaborator

Owner (hoặc chủ thể có action share được cấp rõ) yêu cầu mời một người vào tài liệu. Server phải:

1. Xác thực người mời, tải document từ repository và kiểm tra action `document:share`.
2. Kiểm tra tenant hoặc guest policy đối với người được mời; không tin `tenantId` do client tự khai.
3. Giới hạn role được mời (`viewer`, `commenter`, `editor`), không cho tùy ý đặt `owner` hoặc `admin`.
4. Kiểm tra trạng thái tài liệu, phân loại dữ liệu, giới hạn số collaborator và expiry hợp lệ.
5. Tạo **invitation** có định danh, trạng thái pending và audit; không tự kích hoạt quyền nếu chính sách yêu cầu người nhận chấp nhận.

### 5.2. Chấp nhận lời mời

Người nhận phải được xác minh đúng danh tính đã mời, kiểm tra lời mời chưa hết hạn/chưa thu hồi, và kiểm tra lại tenant/policy hiện hành. Không nhận `inviteeId` từ request body như bằng chứng mình là người nhận. Sau khi kiểm tra, chuyển trạng thái `INVITED → ACTIVE` bằng thao tác có điều kiện; không chấp nhận lại một invitation đã bị thu hồi qua request cũ.

### 5.3. Nâng, hạ và thu hồi quyền

Đổi `viewer → editor` là **mở rộng quyền** và phải có phê duyệt theo policy, kiểm thử tác động và audit. Đổi `editor → viewer` hoặc `ACTIVE → REVOKED` là **thu hẹp quyền**; các PDP, decision cache, token dựa trên relation và worker phải phản ánh thời điểm thu hồi đã cam kết.

**Thu hồi collaborator không có nghĩa hủy mọi quyền khác:** người đó có thể vẫn đọc tài liệu `visibility=tenant` hoặc có grant hợp lệ qua group/project. Cần kiểm kê **mọi đường cấp quyền** nếu mục tiêu là ngăn người đó truy cập hoàn toàn. Không tuyên bố “đã thu hồi” chỉ dựa trên việc xóa một cạnh nếu còn cạnh kế thừa khác.

### 5.4. Rời tenant, đổi owner và xóa tài nguyên

Khi collaborator rời tenant, cạnh ở document không được tiếp tục cấp quyền theo policy chỉ nội bộ tenant. Khi tài liệu đổi owner hoặc project, quyền cộng tác kế thừa phải được tính lại; không cho client tùy ý đổi `ownerId`/`projectId` để tạo đường cấp quyền mới. Khi tài liệu bị xóa/archived, áp dụng policy trạng thái, dọn cạnh không còn dùng và giữ lịch sử/audit theo quy định.

## 6. Mô hình dữ liệu SQL cho direct collaborators

Một schema minh họa sử dụng quan hệ active/pending/revoked và khóa ghép bảo đảm collaborator thuộc đúng tài liệu trong tenant. SQL dưới đây chỉ là mô hình; kiểu dữ liệu, migrations, ràng buộc khóa và luồng mời thực tế phải tùy database và hệ thống.

```sql
CREATE TABLE tenant_memberships (
  tenant_id VARCHAR(64) NOT NULL,
  user_id VARCHAR(64) NOT NULL,
  active BOOLEAN NOT NULL,
  PRIMARY KEY (tenant_id, user_id)
);

CREATE TABLE documents (
  tenant_id VARCHAR(64) NOT NULL,
  id VARCHAR(64) NOT NULL,
  owner_user_id VARCHAR(64) NOT NULL,
  visibility VARCHAR(16) NOT NULL,
  status VARCHAR(16) NOT NULL,
  version BIGINT NOT NULL,
  PRIMARY KEY (tenant_id, id)
);

CREATE TABLE document_collaborators (
  tenant_id VARCHAR(64) NOT NULL,
  document_id VARCHAR(64) NOT NULL,
  user_id VARCHAR(64) NOT NULL,
  relation VARCHAR(16) NOT NULL,
  state VARCHAR(16) NOT NULL,
  expires_at TIMESTAMP NULL,
  grant_version BIGINT NOT NULL,
  invited_by VARCHAR(64) NOT NULL,
  PRIMARY KEY (tenant_id, document_id, user_id),
  FOREIGN KEY (tenant_id, document_id)
    REFERENCES documents(tenant_id, id),
  FOREIGN KEY (tenant_id, user_id)
    REFERENCES tenant_memberships(tenant_id, user_id),
  CHECK (relation IN ('viewer', 'commenter', 'editor')),
  CHECK (state IN ('INVITED', 'ACTIVE', 'REVOKED'))
);
```

**Ý nghĩa ràng buộc:** khóa ngoại ghép `(tenant_id, document_id)` tránh một cạnh tự gán tới tài liệu tenant khác do lỗi dữ liệu. Khóa ngoại tới membership bảo đảm *tồn tại* bản ghi membership, nhưng **không chứng minh `active=true`**; điều kiện này vẫn phải được đánh giá tại authorization. Schema này lưu **một quan hệ hiện hành cho mỗi user–document**; lời mời nhiều lần và lịch sử phải được mô hình hóa bằng bảng lịch sử/audit hoặc invitation riêng nếu cần.

### 6.1. Truy vấn một direct relationship có hiệu lực

```sql
SELECT c.relation
FROM document_collaborators AS c
JOIN tenant_memberships AS m
  ON m.tenant_id = c.tenant_id AND m.user_id = c.user_id
WHERE c.tenant_id = :resource_tenant_id
  AND c.document_id = :resource_id
  AND c.user_id = :authenticated_user_id
  AND c.state = 'ACTIVE'
  AND m.active = TRUE
  AND (c.expires_at IS NULL OR c.expires_at > CURRENT_TIMESTAMP);
```

`resource_tenant_id` phải đến từ document đã xác minh hoặc truy vấn tìm trong scope đã xác thực; `authenticated_user_id` đến từ principal server đã xác thực. Không lấy từ `req.body.userId`. Kết quả chỉ trả **relation nền**, chưa thay thế kiểm tra document status, classification, action và policy deny khác.

### 6.2. Chống lỗi uniqueness và cập nhật cạnh

Nên dùng transaction/conditional update khi hai quản trị viên cùng thay đổi một collaborator. `grant_version` có thể dùng để từ chối ghi đè thay đổi mới bằng request cũ. Không áp dụng logic “upsert bằng mọi giá” khiến request mời cũ kích hoạt lại quan hệ đã revoked. Các sự kiện thay đổi quyền cần ghi actor, tài nguyên, old/new relation, tenant, version và trạng thái cuối.

## 7. Ví dụ TypeScript: quyết định quyền theo direct collaborator

Ví dụ sau áp dụng policy **không cho cộng tác xuyên tenant**. User phải active và còn membership ở tenant tài liệu. `owner` được lấy từ document, collaborator lấy từ quan hệ active được xác minh; còn `read/comment/update/share` có ràng buộc riêng.

### 7.1. Định nghĩa types và policy

```ts
type Action =
  | "document:read"
  | "document:comment"
  | "document:update"
  | "document:share";
type CollaboratorRole = "viewer" | "commenter" | "editor";

type Principal = Readonly<{
  id: string;
  active: boolean;
  activeTenantIds: readonly string[];
  restrictedClearance: boolean;
}>;

type Document = Readonly<{
  id: string;
  tenantId: string;
  ownerId: string;
  visibility: "private" | "tenant";
  classification: "standard" | "restricted";
  status: "draft" | "published" | "archived";
  locked: boolean;
  version: number;
}>;

type Collaboration = Readonly<{
  userId: string;
  documentId: string;
  tenantId: string;
  role: CollaboratorRole;
  state: "INVITED" | "ACTIVE" | "REVOKED";
  expiresAtMs: number | null;
}>;

type Context = Readonly<{
  nowMs: number;
  verifiedMfaAtMs: number | null;
}>;

type Decision =
  | { effect: "PERMIT"; basis: "owner" | "collaborator" | "tenant" }
  | { effect: "DENY"; reason: string };

const RELATION_PERMISSIONS: Readonly<
  Record<CollaboratorRole, readonly Action[]>
> = {
  viewer: ["document:read"],
  commenter: ["document:read", "document:comment"],
  editor: ["document:read", "document:comment", "document:update"],
};

function freshMfa(atMs: number | null, nowMs: number): boolean {
  return atMs !== null && Number.isFinite(atMs) &&
    Number.isFinite(nowMs) && atMs <= nowMs &&
    nowMs - atMs <= 10 * 60_000;
}

function authorizeDocument(
  subject: Principal | null,
  action: Action,
  resource: Document,
  relations: readonly Collaboration[],
  context: Context,
): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });
  const permit = (basis: "owner" | "collaborator" | "tenant"): Decision =>
    ({ effect: "PERMIT", basis });

  if (!subject?.active || !Number.isFinite(context.nowMs)) {
    return deny("INVALID_SUBJECT_OR_CLOCK");
  }
  if (!subject.activeTenantIds.includes(resource.tenantId)) {
    return deny("NO_ACTIVE_TENANT_MEMBERSHIP");
  }
  if (resource.status === "archived") return deny("DOCUMENT_ARCHIVED");
  if (resource.classification === "restricted" &&
      !subject.restrictedClearance) {
    return deny("CLASSIFICATION_NOT_ALLOWED");
  }

  const isOwner = subject.id === resource.ownerId;
  const activeRelations = relations.filter(r =>
    r.userId === subject.id &&
    r.documentId === resource.id &&
    r.tenantId === resource.tenantId &&
    r.state === "ACTIVE" &&
    (r.expiresAtMs === null ||
      (Number.isFinite(r.expiresAtMs) && context.nowMs < r.expiresAtMs))
  );
  const has = (required: Action): boolean =>
    activeRelations.some(r =>
      RELATION_PERMISSIONS[r.role]?.includes(required) === true
    );

  const tenantReadable = resource.visibility === "tenant";
  const canRead = isOwner || has("document:read") || tenantReadable;

  if (action === "document:read") {
    if (!canRead) return deny("READ_RELATION_MISSING");
    return permit(isOwner ? "owner" : has("document:read")
      ? "collaborator" : "tenant");
  }
  if (!canRead) return deny("OBJECT_ACCESS_DENIED");

  if (action === "document:comment") {
    if (!isOwner && !has("document:comment")) {
      return deny("COMMENT_RELATION_MISSING");
    }
    return permit(isOwner ? "owner" : "collaborator");
  }
  if (action === "document:update") {
    if (resource.status !== "draft" || resource.locked) {
      return deny("DOCUMENT_NOT_EDITABLE");
    }
    if (!isOwner && !has("document:update")) {
      return deny("UPDATE_RELATION_MISSING");
    }
    return permit(isOwner ? "owner" : "collaborator");
  }
  if (action === "document:share") {
    if (!isOwner) return deny("SHARE_RESERVED_FOR_OWNER");
    if (resource.locked) return deny("LOCKED_DOCUMENT_CANNOT_SHARE");
    if (!freshMfa(context.verifiedMfaAtMs, context.nowMs)) {
      return deny("FRESH_MFA_REQUIRED");
    }
    return permit("owner");
  }

  return deny("UNKNOWN_ACTION");
}
```

**Cách đọc code:** một cạnh collaborator chỉ được xét khi `state=ACTIVE`, đúng `subject`, đúng document/tenant và chưa hết hạn. Quyền `read` của tài liệu `visibility=tenant` **không tự** trở thành `comment` hoặc `update`. Owner cũng bị chặn khi tài liệu archived, thiếu clearance hoặc không đạt điều kiện share. Cạnh `editor` **không chứa** action share.

**Giới hạn:** đây là bộ đánh giá policy minh họa, chưa có group/project inheritance, deny rule nâng cao, legal hold, các workflow riêng hoặc tenant guest access. `relations` và `activeTenantIds` phải được **server tải và xác minh** từ nguồn hiện hành; nếu dữ liệu được đọc từ cache, cần bảo đảm cơ chế cập nhật/thu hồi phù hợp. TypeScript type không tự kiểm chứng dữ liệu runtime, nên phải validate schema, enum, quan hệ và trạng thái tại ranh giới I/O.

### 7.2. Ví dụ kết quả

```ts
const now = Date.parse("2026-11-28T03:00:00Z");
const binh: Principal = {
  id: "usr_binh", active: true,
  activeTenantIds: ["T1"], restrictedClearance: false,
};
const doc: Document = {
  id: "DOC-42", tenantId: "T1", ownerId: "usr_lan",
  visibility: "private", classification: "standard",
  status: "draft", locked: false, version: 12,
};
const collaborator: Collaboration = {
  userId: "usr_binh", documentId: "DOC-42", tenantId: "T1",
  role: "editor", state: "ACTIVE", expiresAtMs: null,
};
const env: Context = { nowMs: now, verifiedMfaAtMs: null };

authorizeDocument(binh, "document:update", doc, [collaborator], env);
// PERMIT: Bình là editor active trên DOC-42 và tài liệu còn draft.

authorizeDocument(binh, "document:share", doc, [collaborator], env);
// DENY: SHARE_RESERVED_FOR_OWNER.

authorizeDocument(binh, "document:update", doc,
  [{ ...collaborator, state: "INVITED" }], env);
// DENY: OBJECT_ACCESS_DENIED (lời mời chưa tạo quyền).

authorizeDocument(binh, "document:update",
  { ...doc, status: "published" }, [collaborator], env);
// DENY: DOCUMENT_NOT_EDITABLE.

authorizeDocument(binh, "document:read", { ...doc, tenantId: "T2" },
  [collaborator], env);
// DENY: NO_ACTIVE_TENANT_MEMBERSHIP.

authorizeDocument(binh, "document:update", doc,
  [{ ...collaborator, state: "REVOKED" }], env);
// DENY: OBJECT_ACCESS_DENIED.
```

Trong ví dụ, `Bình` có quyền trực tiếp trên **một tài liệu**, không có permission `document:update` toàn tenant. Khi cần cho phép editor tenant sửa mọi tài liệu, phải tạo một **nhánh policy được review riêng** và bảo đảm mọi điều kiện tenant/ABAC còn đúng, không lén suy diễn từ cạnh document.

## 8. Bảo vệ API thêm collaborator và API đọc/sửa tài liệu

### 8.1. API mời collaborator

API tạo quan hệ là một bề mặt nhạy cảm hơn thao tác đọc. Nếu editor được tự mời thêm bất kỳ người nào, họ có thể **mở rộng tập người có quyền truy cập** mà owner không hay biết.

```ts
// Pseudocode; dependencies từ server, không phải service chạy độc lập.
app.post("/tenants/:tenantId/documents/:id/collaborators", requireAuth,
  async (req, res) => {
    try {
      const actor = await directory.loadVerifiedPrincipal(req.auth.userId);
      const resource = await documents.findWithinTenant(
        req.params.tenantId, req.params.id,
      );
      if (!resource) return res.sendStatus(404);

      const relation = req.body?.role;
      if (!["viewer", "commenter", "editor"].includes(relation)) {
        return res.sendStatus(400);
      }
      const target = await directory.findActiveMember(
        resource.tenantId, req.body?.targetUserId,
      );
      if (!target || target.id === actor?.id) return res.sendStatus(400);

      const context = await identity.loadVerifiedContext(req.auth.sessionId);
      const decision = authorizeDocument(
        actor, "document:share", resource, [], context,
      );
      await audit.authorizationAttempt(actor?.id, resource.id, decision);
      if (decision.effect !== "PERMIT") return res.sendStatus(403);

      // Transaction: kiểm tra lại owner, document version, tenant và
      // trạng thái, tạo INVITED (không phải ACTIVE) với scope/expiry chuẩn.
      const invitation = await collaborators.inviteConditionally({
        tenantId: resource.tenantId,
        documentId: resource.id,
        targetUserId: target.id,
        relation,
        invitedBy: actor!.id,
        expectedDocumentVersion: resource.version,
      });
      if (!invitation) return res.sendStatus(409);
      return res.status(202).json({ invitationId: invitation.id });
    } catch (error) {
      reportPolicyDependencyFailure(error);
      return res.sendStatus(503);
    }
  });
```

**Đây là pseudocode tích hợp**: cần kiểm tra hình dạng request, giới hạn role và thời hạn, rate limit, idempotency, chống tạo invitation trùng và bảo vệ audit. `relation` ở runtime chỉ được dùng sau khi validate allowlist; repository phải thực sự ghi `INVITED`, không tự kích hoạt permission. Việc `findActiveMember()` trả user đúng tenant không tự cho phép mời người ấy vào tài liệu nhạy cảm; rule classification, consent và phê duyệt có thể cần bổ sung.

**Lưu ý consistency:** Nếu kiểm tra quyền thành công lúc `t1` nhưng owner/tenant/policy đổi trước khi invitation được lưu, hàm repository phải kiểm tra các bất biến với transaction/version fence hoặc từ chối. Nếu thao tác đã commit nhưng audit sau đó thất bại, mã lỗi không thể thay thế rollback; các hệ thống cần audit bắt buộc nên dùng transaction/outbox hoặc cơ chế bền vững tương đương.

### 8.2. API đọc/sửa phải kiểm tra trên từng tài nguyên

```ts
// Pseudocode cho PATCH tài liệu; validate patch fields và lưu có điều kiện.
app.patch("/tenants/:tenantId/documents/:id", requireAuth,
  async (req, res) => {
    const subject = await directory.loadVerifiedPrincipal(req.auth.userId);
    const resource = await documents.findWithinTenant(
      req.params.tenantId, req.params.id,
    );
    if (!resource) return res.sendStatus(404);

    const relations = await collaborators.currentRelations(
      resource.tenantId, resource.id, subject?.id,
    );
    const context = await identity.loadVerifiedContext(req.auth.sessionId);
    const decision = authorizeDocument(
      subject, "document:update", resource, relations, context,
    );
    await audit.authorizationAttempt(subject?.id, resource.id, decision);
    if (decision.effect !== "PERMIT") return res.sendStatus(403);

    // Chỉ ghi allowed fields và kiểm tra điều kiện tại commit.
    const changed = await documents.updateDraftConditionally({
      resource, expectedVersion: resource.version,
      patch: validateEditableDocumentFields(req.body),
      authorizationFence: await policy.currentFence(),
    });
    if (!changed) return res.sendStatus(409);
    return res.sendStatus(204);
  });
```

Đoạn này là **sơ đồ code**, không xử lý đầy đủ mọi lỗi mạng hoặc transaction. `validateEditableDocumentFields` phải chặn `tenantId`, `ownerId`, `projectId`, `acl`, `collaborators`, `status` nếu endpoint không có quyền thay đổi; tránh **mass assignment**. `authorizationFence` không tự chứng minh quyền nếu repository không kiểm chứng grant version và quan hệ tại mức nhất quán đã cam kết. PEP thực tế phải chặn khi không tải được PDP/PIP, không để exception vô tình đi tiếp tới lệnh ghi.

### 8.3. Bảo vệ endpoint chấp nhận lời mời

`POST /invitations/:id/accept` phải xác minh **người nhận của invitation là subject hiện tại**, invitation còn `INVITED`/chưa hết hạn/chưa thu hồi, subject có membership đúng tenant và resource còn cho phép chia sẻ. Một client không được đặt `acceptedBy` hoặc `targetUserId` tùy ý. Cập nhật nên là **compare-and-set** để lời mời bị thu hồi hoặc đã dùng không thể được phát lại thành active.

## 9. Quan hệ gián tiếp, nhóm và tenant inheritance

Với dữ liệu lớn, duy trì từng cạnh user–document có thể tốn công. Kế thừa qua group/project/folder giúp giảm số lượng grant nhưng cũng tạo những đường quyền khó thấy:

```text
user:binh --member--> group:team-A
group:team-A --editor--> project:P1
document:DOC-42 --parent--> project:P1

Nếu policy cho project editor kế thừa document:update:
  Bình có thể sửa DOC-42 (khi các điều kiện tenant/object/status đạt).
```

### 9.1. Không để đường quan hệ vượt ranh giới tenant

Một group `T1` không tự được trở thành editor trên project `T2` chỉ vì tên group trùng hoặc project tham chiếu nhầm. Mọi cạnh cần có tenant/scope hoặc quy tắc cross-tenant **được chủ động thiết kế**, chứ không dựa vào tên hiển thị. Nếu khách bên ngoài được mời, cần hệ thống guest membership hoặc capability có hạn rõ ràng, và phải xem đây là policy khác so với ví dụ nội bộ tenant.

### 9.2. Vòng lặp và độ sâu của graph traversal

Trong mô hình có group lồng group hoặc folder lồng folder, engine phải phát hiện vòng lặp, giới hạn độ sâu/thời gian hoặc dùng thuật toán có **visited set**, quota và semantics rõ. Khi không thể xác định một đường cấp quyền hợp lệ do timeout, không được coi lỗi đồ thị thành `ALLOW`. Không đưa toàn bộ graph quan hệ hoặc thông tin group private cho client chỉ để họ tự kết luận quyền.

### 9.3. Xóa một cạnh không bảo đảm hết quyền

Khi thu hồi cạnh direct `Bình --editor--> DOC-42`, Bình vẫn có thể được sửa thông qua `team-A --editor--> project:P1`, nếu policy cho kế thừa. Cần trả lời câu hỏi **“Bình còn những đường nào đến permission `document:update` trên DOC-42?”** thay vì chỉ kiểm tra một bản ghi collaborator. Đây là lý do audit hoặc công cụ explain decision nên hiển thị **nguồn grant** và version policy, với giới hạn để không lộ dữ liệu nhạy cảm.

## 10. Cache, revocation, consistency và audit

### 10.1. Decision cache cần xét quan hệ

Nếu cache `canRead[user] = true`, một permit trên `DOC-42` có thể bị dùng nhầm cho `DOC-43`. Key/scope cần chứa các yếu tố làm thay đổi quyết định như `subject`, `action`, `document`, `tenant`, quan hệ/ACL version, policy version và context. TTL hoặc invalidation phải phản ánh yêu cầu thu hồi. Quan hệ hết hạn **không được** tiếp tục cho phép chỉ vì permit được cache từ trước.

### 10.2. Revocation và TOCTOU

Một request PATCH có thể nhận PERMIT ở `t1`; đến `t2` owner thu hồi collaborator; ở `t3` worker mới ghi. Nếu hợp đồng nghiệp vụ yêu cầu thu hồi có hiệu lực trước `t3`, cần dùng transaction, version/epoch fence hoặc cơ chế đồng bộ phù hợp để không commit dựa trên grant lỗi thời.

**Không giả định xóa cạnh khỏi database làm mọi cache/PDP/token tự cập nhật tức thì.** Phải xác định cửa sổ staleness được chấp nhận, chiến lược invalidation, xử lý node offline và hành vi fail-closed khi không thể kiểm chứng phiên bản hiện hành.

### 10.3. Audit cần ghi đường quan hệ đã quyết định quyền

```json
{
  "event": "authorization.decision",
  "requestId": "req_842",
  "subjectId": "usr_binh",
  "tenantId": "T1",
  "resourceId": "DOC-42",
  "action": "document:update",
  "decision": "PERMIT",
  "basis": "collaborator:editor",
  "relationVersion": 15,
  "policyVersion": "doc-collaboration-v3"
}
```

Đây là **ví dụ log bổ sung metadata ngoài `Decision` tối giản** ở phần TypeScript; relation version phải được xác minh từ store, không tự tạo. Các sự kiện thay đổi nên ghi ai mời/nhận/nâng quyền/thu hồi, người và tài liệu bị ảnh hưởng, tenant, trạng thái trước/sau, thời điểm và kết quả commit. Không ghi access token, invitation secret, nội dung tài liệu hoặc giá trị nhạy cảm không cần thiết. Với group inheritance, có thể ghi **đường relation rút gọn** phục vụ giải thích và kiểm toán, nhưng phải kiểm soát quyền xem log.

## 11. Ma trận kiểm thử Resource collaborator

Test phải đi qua **authorization thực tế** và xác nhận **không có dữ liệu/side effect trái quyền**, không chỉ kiểm tra HTTP code. Những case sau bao gồm direct relation, tenant, ABAC, vòng đời và graph inheritance.

| Ca kiểm thử | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| Owner đọc tài liệu | Lan owner, tenant active, standard | **PERMIT** khi tài liệu hợp lệ |
| Editor đọc private | Bình editor active trên DOC-42 | **PERMIT** |
| Editor sửa draft | Bình editor active, DOC-42 draft, không khóa | **PERMIT** |
| Editor sửa published | Cùng relation, resource đã published | **DENY** |
| Editor mời người khác | Bình editor nhưng không phải owner | **DENY** `document:share` |
| Viewer đọc private | An viewer active đúng DOC-42 | **PERMIT** |
| Viewer sửa private | An viewer active | **DENY** |
| Commenter bình luận | Relation commenter active | **PERMIT** nếu policy trạng thái đạt |
| Commenter sửa | Relation commenter active | **DENY** |
| Invitation chưa chấp nhận | An invited, tài liệu private | **DENY** |
| Invitation đã bị hủy | State REVOKED trước accept | Không kích hoạt lại quyền |
| Relation hết hạn | `expiresAt <= now` | **DENY** nếu không còn đường quyền khác |
| Collaborator bị gỡ | Xóa/REVOKED relation | **DENY** khi không có grant khác |
| Collaborator rời tenant | Membership inactive | **DENY** dù cạnh còn |
| Cross-tenant | Relation T1, resource T2 | **DENY** |
| Giả user ID | Client gửi `userId` của editor khác | Không thay principal do server xác minh |
| Giả owner ID | Body PATCH sửa `ownerId` | **DENY**, không đổi quan hệ owner |
| Giả relation | Client gửi `relation=owner/admin` khi mời | **DENY** hoặc validation error |
| Tài liệu private khác | Bình editor DOC-42 nhưng đọc DOC-43 | **DENY** nếu không có grant khác |
| Tài liệu tenant-visible | Member T1 không có collaborator, read | **PERMIT** theo rule read tenant |
| Tài liệu restricted | User thiếu clearance dù là collaborator/owner | **DENY** |
| Owner share thiếu MFA | Owner có quan hệ hợp lệ nhưng MFA cũ | **DENY** theo policy share |
| Resource archived | Owner/editor muốn update | **DENY** |
| Role tăng từ viewer lên editor | Upgrade có quyền và trạng thái hợp lệ | Có thể update sau khi active/commit |
| Role bị hạ từ editor xuống viewer | Cache vẫn còn permit update | **DENY** sau khi revocation có hiệu lực |
| Thay đổi đồng thời | Role bị revoke trong lúc PATCH chờ commit | Fence/transaction chặn ghi trái quyền |
| Cạnh project inherited hợp lệ | Group member, project editor, doc cho kế thừa | **PERMIT** khi mọi điều kiện đạt |
| Cạnh inherited bị gỡ | Direct relation thiếu, group vẫn còn | Kết quả theo mọi đường cấp quyền còn hiệu lực |
| Vòng lặp group | Graph có cycle | Không đánh giá vô hạn, không tự PERMIT |
| PDP/PIP timeout | Không chứng minh được relation | **Fail closed**, không thực thi |
| Bulk nhiều document | User editor chỉ một số ID | Không sửa/đọc ID ngoài quyền |
| Export hoặc signed URL cũ | Quyền cộng tác bị thu hồi nhưng link còn hạn | Chính sách artifact/revocation phải được thực thi |
| Log và transaction | Commit quan hệ xảy ra, audit bắt buộc lỗi | Dùng thiết kế durable audit, không báo trạng thái sai |

**Unit test** kiểm tra relation-to-action map, expiry và điều kiện tenant/resource. **Integration test** phải thực thi qua REST/GraphQL, endpoint share/accept, storage, cache, worker, database và graph engine (nếu có). Với case bị từ chối, kiểm tra tài liệu không bị lộ, không bị sửa, invitation không trở thành active, và không phát sự kiện cấp quyền sai.

### Bài tập tình huống

Tenant `T1` có tài liệu private `DOC-42` ở trạng thái `draft`, owner Lan. Bình là collaborator `editor` active; An có invitation `viewer` chưa chấp nhận. Bình cũng là member nhóm `Team-A`, nhóm này có quan hệ editor với project chứa `DOC-42` nếu policy cho phép kế thừa. Lan hoàn thành MFA 2 phút trước. Sau đó Lan thu hồi relation editor trực tiếp của Bình.

**Câu hỏi:** Trước khi thu hồi, Bình có thể đọc, sửa và mời người khác vào `DOC-42` không? An có thể đọc khi chưa nhận lời mời không? Sau khi Lan thu hồi cạnh direct, Bình còn quyền sửa không? Điều gì xảy ra nếu Bình đã rời `T1`?

**Đáp án:** Trước thu hồi, Bình **được đọc/sửa** nếu điều kiện tenant, trạng thái và clearance đạt, nhưng **không được mời** vì share chỉ dành cho owner trong policy ví dụ. An **không được đọc** khi lời mời vẫn `INVITED`. Sau thu hồi, Bình **có thể còn quyền sửa qua cạnh group/project** nếu policy thực sự cho phép kế thừa và đường đó còn active; muốn cấm hoàn toàn phải xử lý mọi đường grant. Nếu Bình rời `T1`, cả direct relation và project inheritance **không cấp quyền** theo policy giới hạn trong tenant của bài này.

## 12. Ghi nhớ

- **Resource collaborator là quan hệ có phạm vi trên một tài nguyên cụ thể**: user có thể editor ở document A nhưng chỉ viewer hoặc không có quyền ở document B.
- **Owner, collaborator và tenant/project membership là những quan hệ khác nhau**. Không mặc định editor được share, transfer ownership hay quản lý role.
- **ReBAC có thể dùng cạnh trực tiếp hoặc kế thừa qua group/project/folder**, nhưng chỉ những đường đã được policy cho phép mới cấp permission; không vượt tenant và các rule ABAC bắt buộc.
- **Invitation chưa chấp nhận không phải quyền active**. Nâng/hạ/thu hồi/hết hạn quan hệ cần transaction, kiểm soát version, cache và audit.
- **PEP phải kiểm tra subject–action–resource–context tại server**. Không nhận `ownerId`, `tenantId`, relation hay permission client tự khai làm bằng chứng quyền.
- **Kiểm thử cả đường quyền và hệ quả thực tế**, kể cả IDOR/BOLA, graph inheritance, thu hồi, stale permit, TOCTOU, worker và tài nguyên dẫn xuất; khi không xác minh được quyền thì **deny by default/fail closed**.
