# Update action trong Authorization

## 1. Update action là gì?

Trong hệ thống **authorization (phân quyền)**, **update action** là hành động **thay đổi trạng thái hoặc dữ liệu của một tài nguyên đã tồn tại**. Ví dụ: sửa tiêu đề tài liệu, cập nhật người phụ trách công việc, thay đổi địa chỉ giao hàng hoặc chỉnh sửa cấu hình của một tenant.

Một yêu cầu cập nhật không chỉ hỏi *"người dùng này có quyền sửa hay không?"* mà cần hỏi đầy đủ:

> **Chủ thể nào** muốn **thay đổi những gì**, trên **đối tượng nào**, từ **trạng thái hiện tại** sang **trạng thái mới**, trong **ngữ cảnh nào**?

Ví dụ, Bình có vai trò `editor` trong tenant `T1`. Bình được sửa phần nội dung của tài liệu nháp `D12` mà mình sở hữu, nhưng chưa chắc được sửa tài liệu đã phát hành, đổi chủ sở hữu, hạ mức bảo mật hay sửa tài liệu của tenant `T2`.

Trong module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, update action giúp kết nối mô hình **subject – action – resource – context** với RBAC, ABAC, phân quyền mức đối tượng và tenant, đồng thời yêu cầu kiểm soát ngay tại server, quản lý policy, kiểm toán và kiểm thử các lỗ hổng truy cập.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt quyền cập nhật với quyền đọc, tạo, xóa và với các thao tác nghiệp vụ đặc biệt.
2. Xác định đối tượng, trường dữ liệu và quá trình chuyển trạng thái mà policy phải kiểm tra trước khi cập nhật.
3. Viết policy cập nhật kết hợp role, tenant, quyền trên từng đối tượng và các thuộc tính hiện tại.
4. Thực thi quyền cập nhật tại server, giới hạn trường được phép sửa và ngăn thay đổi trái phép qua request body.
5. Kiểm thử các lỗi như **BOLA/IDOR**, **mass assignment**, leo thang đặc quyền, lỗi phân quyền ở mức trường và **TOCTOU**.

## 2. Một yêu cầu update gồm những gì?

Giả sử API nhận:

```http
PATCH /api/tenants/T1/documents/D12
Content-Type: application/json

{
  "title": "Hướng dẫn vận hành mới",
  "body": "Nội dung đã chỉnh sửa"
}
```

Mô hình kiểm tra quyền:

```text
decision = authorize(
  subject,       // người đã xác thực + membership / role
  action,        // document:update-content
  resource,      // document D12 với dữ liệu gốc đáng tin cậy
  proposedChange,// tập trường và giá trị dự kiến thay đổi
  context        // tenant, MFA, phiên, thời điểm, ...
)
```

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Subject** | Ai đang sửa? Họ có membership hiệu lực ở đâu? | `user:Binh`, role `editor` tại `T1` |
| **Action** | Thực sự muốn làm thao tác gì? | `document:update-content` |
| **Resource** | Sửa đối tượng cụ thể nào? Trạng thái trước cập nhật là gì? | `D12`, thuộc `T1`, `ownerId=Binh`, `status=draft` |
| **Proposed change** | Những trường nào sẽ được đổi, sang giá trị nào? | `title`, `body`; không có `ownerId` |
| **Context** | Điều kiện phiên hoặc nghiệp vụ nào có hiệu lực? | Tenant đang làm việc được xác minh, phiên hợp lệ |
| **Policy** | Điều kiện nào cho phép hoặc từ chối? | `editor` được sửa nội dung bản nháp do mình sở hữu, cùng tenant |

`Proposed change` có thể được coi là **thuộc tính của action**, **ngữ cảnh yêu cầu** hoặc **trạng thái dự kiến của resource**, tùy cách thiết kế engine. Điều quan trọng là policy có thể đánh giá được **trường bị sửa** và **ảnh hưởng của giá trị mới**, chứ không chỉ biết rằng request dùng phương thức `PATCH`.

### Phân biệt HTTP method và authorization action

| API/HTTP | Hành động quyền nên cân nhắc | Vì sao? |
| --- | --- | --- |
| `GET /documents/D12` | `document:read` | Chỉ truy cập dữ liệu; không cấp quyền sửa |
| `PATCH /documents/D12` để đổi `title` | `document:update-content` | Chỉnh sửa dữ liệu thông thường |
| `PATCH /documents/D12` để đổi `ownerId` | `document:transfer-ownership` | Chuyển quyền kiểm soát đối tượng, rủi ro cao hơn |
| `PATCH /documents/D12` để đổi `classification` | `document:change-classification` | Có thể làm lộ hoặc hạn chế dữ liệu nhạy cảm |
| `POST /documents/D12/publish` | `document:publish` | Thay đổi trạng thái nghiệp vụ với điều kiện riêng |
| `DELETE /documents/D12` | `document:delete` | Hậu quả và điều kiện khác với sửa nội dung |

Phương thức `PUT`, `PATCH` hoặc `POST` **không tự quyết định permission**. Một API có thể dùng `PATCH` cho nhiều thay đổi có mức nhạy cảm rất khác nhau. Việc gộp chúng vào một quyền `update` rộng có thể khiến người được sửa nội dung đồng thời được đổi chủ sở hữu hoặc hạ mức bảo mật. Vì thế, **đặt tên action theo ý nghĩa nghiệp vụ và mức quyền cần thiết**, thay vì chỉ theo HTTP method.

## 3. Các lớp điều kiện cần kiểm tra trước khi cập nhật

### 3.1. Xác thực và quyền của chủ thể

Server phải xác minh phiên/token, xác định `subjectId` đáng tin cậy và tải role hoặc entitlement còn hiệu lực ở phạm vi phù hợp. **Authentication** chỉ chứng minh phiên hợp lệ; **authorization** mới quyết định chủ thể có thể sửa resource cụ thể.

Quyền `document:update-content` thường được cấp qua role (`editor`, `admin`), ACL, nhóm, quan hệ `owner` hoặc sự kết hợp của chúng. Role tại tenant `T1` không có hiệu lực mặc định ở `T2`.

### 3.2. Đúng đối tượng và đúng tenant

Đối tượng phải được tra cứu từ dữ liệu đáng tin cậy. Nếu request chứa `documentId=D12` hoặc `tenantId=T1`, các chuỗi này là **tham số chọn đối tượng/phạm vi**, không phải bằng chứng cấp quyền.

Hai điều kiện cần được xem xét riêng:

1. Membership của subject có hiệu lực tại tenant đang làm việc đã được server xác minh.
2. Resource thực sự thuộc tenant đó và các quan hệ cha/con được dùng trong policy là hợp lệ.

Chỉ kiểm tra role mà không kiểm tra ID đối tượng có thể gây **Broken Object Level Authorization (BOLA/IDOR)**: người dùng thay `D12` bằng ID của tài liệu khác rồi sửa nội dung ngoài quyền.

### 3.3. Trạng thái hiện tại và chuyển trạng thái

Quyền update có thể phụ thuộc vào `status`, `lock`, `version`, `classification`, `assigneeId`, `ownerId` hoặc quy trình phê duyệt.

Ví dụ:

```text
ALLOW document:update-content KHI:
  membership đang có hiệu lực tại tenant đã xác minh
  AND document.tenantId == activeTenantId
  AND (
    role == admin
    OR (role == editor AND document.ownerId == subject.id)
  )
  AND document.status == draft
  AND proposedChange chỉ gồm [title, body]

MẶC ĐỊNH: DENY
```

Nếu tài liệu đã `published` hoặc `archived`, có thể cần hành động khác như `document:create-revision` thay vì cho sửa trực tiếp. Nếu thao tác đổi trạng thái từ `draft` sang `published`, hãy viết quy tắc riêng cho **chuyển trạng thái hợp lệ** và chủ thể được phép phê duyệt. Không cho phép client tự đổi trường `status` bằng một lệnh cập nhật nội dung thông thường.

### 3.4. Trường được phép sửa và giá trị mới

Hai người cùng có quyền `document:update-content` có thể có giới hạn trường khác nhau. Chẳng hạn, `editor` được sửa `title` và `body`; `admin` có thể cập nhật thêm metadata, nhưng việc đổi `classification`, `ownerId` hoặc `tenantId` vẫn cần policy và action cụ thể.

Chính sách cần trả lời cả hai câu:

- **Field-level authorization:** chủ thể có được sửa trường này không?
- **Value / transition authorization:** giá trị mới có được phép không và chuyển đổi từ trạng thái cũ có hợp lệ không?

Ví dụ, người dùng được đổi `assigneeId` không có nghĩa họ được phân công sang một user thuộc tenant khác. Người được đổi `classification` có thể chỉ được tăng mức bảo mật; việc hạ từ `restricted` xuống `public` cần phê duyệt khác.

## 4. RBAC, ABAC, ACL và quyền ở cấp trường cho update

| Cách kiểm tra | Dữ kiện cần có | Quy tắc update minh họa |
| --- | --- | --- |
| **RBAC** | Role của subject theo scope | `editor` có `document:update-content` |
| **ABAC** | Thuộc tính subject, resource, context | Chỉ sửa khi `document.status=draft` và phiên đạt mức bảo đảm cần thiết |
| **ACL** | Quyền gán trực tiếp theo đối tượng | `(subjectId, documentId, write)` đang có hiệu lực |
| **ReBAC** | Quan hệ subject – resource | Chủ sở hữu hoặc cộng tác viên có quan hệ `can_edit` |
| **Tenant isolation** | Membership và tenant thực của resource | `membership.tenantId = document.tenantId = activeTenantId` |
| **Field-level policy** | Danh sách trường và giá trị dự định sửa | `editor` chỉ sửa `title`, `body`; đổi `ownerId` cần quyền khác |

Các cơ chế này bổ sung cho nhau. Chính sách vừa có thể yêu cầu `editor` (RBAC), vừa yêu cầu `ownerId` phù hợp (thuộc tính/quan hệ), tài liệu còn `draft` (ABAC), nằm trong tenant của người dùng và tập trường cập nhật không vượt phạm vi được phép.

**Quyền đã được cấp (entitlement)** như role `editor` chỉ là một đầu vào. **Quyết định authorization** phải được tính theo yêu cầu update đang xảy ra, tài nguyên hiện tại và ngữ cảnh. Có entitlement không tự động cho phép sửa mọi resource.

## 5. Ví dụ nghiệp vụ: sửa tài liệu trong SaaS đa tenant

Giả sử có hai tenant `T1` và `T2`. Tài liệu có các thuộc tính `id`, `tenantId`, `ownerId`, `status`, `classification`, `title`, `body`, `version`.

Quy định nghiệp vụ của **ví dụ minh họa**:

1. Người dùng phải có membership còn hiệu lực tại tenant đang làm việc.
2. Tài liệu phải thuộc chính tenant đó.
3. Chỉ `editor` sở hữu tài liệu hoặc `admin` của tenant được sửa **`title` và `body`** khi tài liệu ở trạng thái `draft`.
4. Đổi `ownerId`, `tenantId`, `classification` hoặc `status` không thuộc `document:update-content`; phải có action riêng và quy trình riêng.
5. Khi cập nhật, phải kiểm tra phiên bản/trạng thái để tránh ghi đè một phiên bản đã thay đổi.

| Chủ thể | Resource / thay đổi dự kiến | Kết quả | Giải thích |
| --- | --- | --- | --- |
| Bình: `editor` ở `T1` | Tài liệu nháp của Bình ở `T1`; đổi `title` | `ALLOW` | Role, owner, trạng thái và trường đều hợp lệ |
| Bình: `editor` ở `T1` | Tài liệu nháp của An ở `T1`; đổi `body` | `DENY` | Không phải owner |
| Bình: `editor` ở `T1` | Tài liệu nháp của Bình ở `T2`; đổi `title` | `DENY` | Vi phạm ranh giới tenant |
| An: `admin` ở `T1` | Tài liệu nháp người khác ở `T1`; đổi `body` | `ALLOW` | Admin trong đúng tenant được sửa nội dung |
| An: `admin` ở `T1` | Tài liệu `published` ở `T1`; đổi `title` | `DENY` | Không cho sửa trực tiếp tài liệu đã phát hành |
| Bình: `editor` ở `T1` | Tài liệu của Bình ở `T1`; đổi `ownerId` | `DENY` | Trường này đòi action khác |
| An: `admin` ở `T1` | Tài liệu nháp ở `T1`; đổi `classification` qua API sửa nội dung | `DENY` | Phải dùng quy tắc riêng để thay đổi phân loại |
| An: `admin` ở `T1` | Tài liệu nháp ở `T1`; phiên bản đã lỗi thời | Xung đột, không ghi đè | Quyền có thể hợp lệ nhưng precondition ghi không còn đúng |

Trường hợp cuối cần phân biệt: **authorization cho phép** không có nghĩa **lệnh ghi chắc chắn thành công**. Lệnh cập nhật còn phải tuân thủ ràng buộc dữ liệu, phiên bản và trạng thái thực tế tại thời điểm ghi.

## 6. Thiết kế điểm thực thi update ở server

Hệ thống có thể tách **Policy Decision Point (PDP)** – nơi đánh giá chính sách – và **Policy Enforcement Point (PEP)** – nơi bắt buộc thực thi quyết định. Trong ứng dụng nhỏ, cả hai có thể nằm trong cùng service; điều quan trọng là không có đường cập nhật nào bỏ qua PEP.

```mermaid
flowchart TD
    A["Client gửi ID + nội dung cập nhật"] --> B["PEP: xác thực phiên và tenant"]
    B --> C["Parse/validate payload theo action"]
    C --> D["Tải membership và resource từ server"]
    D --> E["PDP đánh giá subject + action + resource + changes + context"]
    E --> F{"Quyết định ALLOW?"}
    F -->|Không| G["Từ chối, không ghi dữ liệu"]
    F -->|Có| H["Ghi có ràng buộc tenant, trạng thái, version"]
    H --> I{"Điều kiện ghi còn đúng?"}
    I -->|Không| J["409 Conflict / xử lý thử lại phù hợp"]
    I -->|Có| K["Lưu cập nhật thành công"]
    G --> L["Log quyết định / kết quả phù hợp"]
    J --> L
    K --> L
```

### 6.1. Hàm policy thuần (TypeScript)

Mã dưới đây mô hình hóa **quyết định** đối với `document:update-content` và chỉ chấp nhận tập trường `title`, `body`. Việc xác thực, truy vấn database và cập nhật được thực hiện bên ngoài hàm:

```ts
type Role = "viewer" | "editor" | "admin";

type Membership = {
  tenantId: string;
  role: Role;
  active: boolean;
};

type DocumentRecord = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "published" | "archived";
  version: number;
};

type ContentPatch = {
  title?: string;
  body?: string;
};

type UpdateDecision = {
  effect: "ALLOW" | "DENY";
  reason: string;
};

function authorizeContentUpdate(input: {
  subjectId: string;
  activeTenantId: string;
  membership: Membership | null;
  resource: DocumentRecord | null;
  patch: ContentPatch;
}): UpdateDecision {
  const { subjectId, activeTenantId, membership, resource, patch } = input;
  const deny = (reason: string): UpdateDecision => ({ effect: "DENY", reason });

  if (!membership?.active || !resource) return deny("missing-access-data");
  if (
    membership.tenantId !== activeTenantId ||
    resource.tenantId !== activeTenantId
  ) return deny("tenant-mismatch");
  if (resource.status !== "draft") return deny("document-not-draft");

  const mayEdit = membership.role === "admin" ||
    (membership.role === "editor" && resource.ownerId === subjectId);
  if (!mayEdit) return deny("insufficient-permission");

  // Kiểm tra phòng vệ; API còn phải xác thực kiểu/giá trị thực tế.
  const keys = Object.keys(patch);
  if (
    keys.length === 0 ||
    keys.some((key) => key !== "title" && key !== "body")
  ) return deny("disallowed-update-field");

  return { effect: "ALLOW", reason: "update-content-permitted" };
}
```

**Lưu ý:** `ContentPatch` là kiểu TypeScript chỉ hỗ trợ lúc biên dịch; một client độc hại vẫn có thể gửi JSON chứa các trường bổ sung. Server phải **parse, kiểm tra kiểu, giới hạn trường và giá trị ở runtime** trước khi truyền dữ liệu vào policy và trước khi ghi vào database.

### 6.2. Parse payload theo danh sách trường được phép

Ví dụ hàm kiểm tra dữ liệu đầu vào dưới đây từ chối payload có trường lạ; không tự trải toàn bộ JSON đầu vào vào đối tượng lưu trữ:

```ts
function parseContentPatch(raw: unknown): ContentPatch {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) {
    throw new ValidationError("Body must be an object");
  }

  const data = raw as Record<string, unknown>;
  const keys = Object.keys(data);
  if (
    keys.length === 0 ||
    keys.some((key) => key !== "title" && key !== "body")
  ) {
    throw new ValidationError("Unsupported update field");
  }

  const patch: ContentPatch = {};
  if ("title" in data) {
    if (typeof data.title !== "string" || data.title.length === 0 || data.title.length > 200) {
      throw new ValidationError("Invalid title");
    }
    patch.title = data.title;
  }
  if ("body" in data) {
    if (typeof data.body !== "string" || data.body.length > 100_000) {
      throw new ValidationError("Invalid body");
    }
    patch.body = data.body;
  }
  return patch;
}
```

Đây là ví dụ tối giản; triển khai thực tế còn phải tính đến chuẩn hóa chuỗi, giới hạn kích thước request, cấu trúc JSON lồng nhau, kiểm tra logic nghiệp vụ và lớp bảo vệ khi hiển thị nội dung. Không dựa vào việc frontend đã ẩn các trường nhạy cảm.

### 6.3. Điểm kiểm tra quyền trong API

Các hàm truy cập dữ liệu dưới đây là **giao diện minh họa**, không phải thư viện có sẵn:

```ts
async function updateDocumentContent(request: Request, documentId: string) {
  const session = await requireValidSession(request);
  const activeTenantId = await resolveVerifiedTenant(session);
  const patch = parseContentPatch(await request.json());

  const membership = await loadMembership(session.userId, activeTenantId);
  const resource = await findDocumentInTenant(documentId, activeTenantId);
  const decision = authorizeContentUpdate({
    subjectId: session.userId,
    activeTenantId,
    membership,
    resource,
    patch,
  });

  await auditAuthorization({
    subjectId: session.userId,
    action: "document:update-content",
    tenantId: activeTenantId,
    resourceId: documentId,
    decision: decision.effect,
    reasonCode: decision.reason,
    policyVersion: "content-update-v1",
  });

  if (decision.effect !== "ALLOW" || !resource) {
    throw new ForbiddenError();
  }

  // Hàm ghi phải kiểm tra lại các điều kiện DB ở cùng thời điểm cập nhật.
  const updated = await updateDraftDocumentWithVersion({
    tenantId: activeTenantId,
    documentId: resource.id,
    expectedVersion: resource.version,
    patch,
  });

  if (!updated) throw new ConflictError("Document has changed");
  await auditDocumentChanged({
    subjectId: session.userId,
    tenantId: activeTenantId,
    documentId: resource.id,
    newVersion: updated.version,
  });

  return toAuthorizedDocumentView(updated);
}
```

Việc tìm đối tượng trong phạm vi tenant và kiểm tra tenant tại policy tạo hai lớp bảo vệ. Hàm `updateDraftDocumentWithVersion` còn phải cập nhật theo `tenantId`, `id`, `status=draft`, `version=expectedVersion`; nếu hệ thống cần bảo đảm việc thu hồi quyền có hiệu lực ngay trong lúc ghi, phải thiết kế cơ chế kiểm tra membership/quyền trong cùng phạm vi nhất quán với thao tác cập nhật, thay vì chỉ dùng snapshot cũ.

`toAuthorizedDocumentView` cũng cần áp dụng quyền **đọc các trường** trước khi trả kết quả; quyền sửa một trường không đồng nghĩa được xem mọi trường khác của resource.

### 6.4. Ràng buộc điều kiện ở database

Ví dụ SQL thể hiện nguyên tắc kiểm tra tại thời điểm ghi, sử dụng **tham số bind** và bản ghi đã được xác thực:

```sql
UPDATE documents
SET title = COALESCE(:new_title, title),
    body = COALESCE(:new_body, body),
    version = version + 1
WHERE id = :document_id
  AND tenant_id = :verified_tenant_id
  AND status = 'draft'
  AND version = :expected_version
RETURNING id, tenant_id, owner_id, status, version;
```

Ví dụ này giả định `null` nghĩa là **không thay đổi**; vì thế nếu nghiệp vụ cho phép xóa giá trị bằng `null`, cần thiết kế cơ chế nhận biết *trường không xuất hiện* khác với *trường được đặt thành null*, thay vì sử dụng `COALESCE`. Tham số `:verified_tenant_id` phải do server xác minh, không lấy trực tiếp từ JSON. Mệnh đề `version` giúp phát hiện cập nhật đồng thời, nhưng không thay thế việc kiểm tra policy.

Đối với hệ thống có yêu cầu ngăn thu hồi quyền trong lúc giao dịch, có thể bổ sung kiểm tra quyền trong transaction, ràng buộc dữ liệu hoặc cơ chế đồng bộ thích hợp. Không tự giả định rằng việc kiểm tra quyền trước một thao tác bất đồng bộ sẽ bảo đảm quyền còn hiệu lực ở lúc ghi.

## 7. Các kiểu update đặc biệt và vì sao nên tách action

| Update nghiệp vụ | Action đề xuất | Điều kiện ngoài quyền sửa nội dung |
| --- | --- | --- |
| Sửa tiêu đề/nội dung | `document:update-content` | Đúng owner/role, tenant, `status=draft`, trường được phép |
| Đổi owner | `document:transfer-ownership` | Người thực hiện có quyền chuyển; chủ mới hợp lệ trong phạm vi cho phép |
| Đổi phân loại dữ liệu | `document:change-classification` | Quyền quản trị dữ liệu, MFA/phê duyệt khi cần; kiểm tra giá trị mới |
| Gửi phê duyệt | `document:submit-review` | Chuyển từ `draft` sang `in-review` hợp lệ theo workflow |
| Phát hành | `document:publish` | Chỉ role được phép, tài liệu đủ điều kiện và đã phê duyệt |
| Khóa tài liệu | `document:lock` | Quyền quản lý, kiểm tra trạng thái hiện tại |
| Thay đổi quyền chia sẻ | `document:manage-access` | Không tự cấp cho mình quyền cao hơn hoặc chia sẻ ngoài chính sách |
| Cập nhật cấu hình tenant | `tenant-settings:update` | Chỉ admin của tenant đúng phạm vi, có thể cần MFA |

Tách action giúp **nguyên tắc ít đặc quyền nhất (least privilege)** rõ ràng hơn. Các hành động nhạy cảm có thể cần policy đặc biệt, xác thực mạnh, phê duyệt, nhật ký riêng hoặc cơ chế bảo đảm tính nhất quán cao hơn.

### Update trên resource cha/con

Giả sử người dùng cập nhật task `K5` trong project `P9`:

```text
PATCH /tenants/T1/projects/P9/tasks/K5
```

Server phải xác minh `K5` thực sự thuộc `P9` và cả hai thuộc phạm vi được phép. Không được tin chuỗi `P9` trong URL rồi áp quyền của project ấy cho bất kỳ task nào có ID `K5`. Nếu task di chuyển sang project khác, điều kiện phân quyền theo cha phải được đánh giá theo quan hệ hiện tại.

### Update hàng loạt

Với `PATCH /tasks/bulk-update`, từng phần tử có thể thuộc owner, project, tenant hoặc trạng thái khác nhau. Không được kiểm tra quyền trên phần tử đầu tiên rồi cập nhật tất cả. Policy phải được đánh giá với **từng resource và từng thay đổi**; hệ thống phải định nghĩa rõ giao dịch **toàn bộ thành công hoặc thất bại**, hay **cho phép một phần**, đồng thời bảo đảm không cập nhật bất kỳ resource bị từ chối nào.

## 8. Các lỗ hổng phổ biến quanh update action

| Lỗ hổng/sai lầm | Biểu hiện | Cách phòng tránh |
| --- | --- | --- |
| **BOLA/IDOR** | Thay `documentId` để sửa tài liệu của người khác | Kiểm tra resource instance, owner/ACL và tenant trên server |
| **Broken Function Level Authorization** | Người dùng thường gọi endpoint cập nhật của admin | Bảo vệ action/endpoint theo role và policy, không chỉ ẩn nút UI |
| **Mass assignment / overposting** | Thêm `isAdmin`, `ownerId` hoặc `tenantId` trong JSON để thay đổi quyền/phạm vi | Parse payload theo allowlist, tách action cho trường nhạy cảm |
| **Field-level authorization thiếu** | Có quyền sửa tiêu đề nhưng đổi được `classification` | Kiểm tra tập trường và giá trị mới; giới hạn trường ghi trong DB |
| **Truy cập chéo tenant** | Role `editor` ở `T1` sửa resource `T2` | Ràng buộc tenant tại membership, truy vấn và policy |
| **Chuyển trạng thái trái phép** | Gửi `status=published` qua API sửa nội dung | Workflow action riêng với kiểm tra trạng thái cũ/mới |
| **TOCTOU / race condition** | Tài liệu bị khóa hoặc đổi owner sau lúc kiểm tra, trước lúc ghi | Transaction, điều kiện cập nhật, version và kiểm tra lại khi cần |
| **Stale entitlement/cache** | Người đã bị thu hồi quyền vẫn dùng role cũ để sửa | Đồng bộ thu hồi, kiểm tra quyền đáng tin cậy, TTL/invalidation phù hợp |
| **Kiểm tra frontend thay server** | Ẩn nút sửa, nhưng gọi API trực tiếp vẫn sửa được | Server phải đóng vai trò PEP cho mọi đường ghi |
| **Không kiểm soát đường cập nhật phụ** | Import, background job, webhook, GraphQL mutation bỏ qua policy | Thiết kế policy và service guard chung, kiểm thử mọi điểm ghi |

**CSRF** cũng cần xét nếu API dùng cookie tự động gửi từ trình duyệt: request cập nhật có thể bị kích hoạt từ một trang khác nếu thiếu các biện pháp CSRF phù hợp. Kiểm tra authorization theo người dùng vẫn cần thiết, nhưng **không tự thay thế** cơ chế chống CSRF. Tương tự, validation dữ liệu không tự thay thế authorization.

## 9. Quản lý policy, kiểm toán và thông báo lỗi

Policy update nên có **ID, phiên bản, chủ sở hữu và quy tắc mặc định từ chối**. Khi thay đổi quyền (ví dụ cho phép `editor` sửa tài liệu `in-review`), cần review và kiểm thử tác động tới các tenant, vai trò và trạng thái khác. Không dùng `ALLOW` chung cho mọi action vì dễ vô hiệu hóa các rào chắn ở cấp đối tượng và trường.

Nên phân biệt **hai loại sự kiện**:

- **Authorization decision:** subject, action, resource ID/type, tenant, policy version, `ALLOW`/`DENY`, mã lý do phù hợp, thời điểm.
- **Mutation outcome:** thao tác ghi thành công hay thất bại, ID/version trước và sau, các tên trường đã đổi, người thực hiện và mã tương quan để đối chiếu với quyết định quyền.

Ví dụ nhật ký nội bộ (không chứa nội dung trường nhạy cảm):

```json
{
  "event": "document.update",
  "subjectId": "u17",
  "tenantId": "T1",
  "resourceId": "D12",
  "action": "document:update-content",
  "policyVersion": "content-update-v1",
  "authorizationDecision": "ALLOW",
  "mutationResult": "SUCCESS",
  "changedFields": ["title", "body"],
  "oldVersion": 7,
  "newVersion": 8
}
```

Không ghi access token, mật khẩu, toàn bộ nội dung tài liệu hoặc thông tin cá nhân không cần thiết vào log. Mã lý do chi tiết như `tenant-mismatch` nên được lưu nội bộ và không nhất thiết đưa cho client, vì có thể làm lộ sự tồn tại hoặc phạm vi tài nguyên.

Với HTTP API, trường hợp chưa xác thực hợp lệ thường được xử lý bằng `401`; đã xác thực nhưng thiếu quyền bằng `403`; tài nguyên không tồn tại hoặc cần che giấu sự tồn tại có thể dùng `404` theo hợp đồng API; lỗi **version conflict** sau khi kiểm tra quyền thường phù hợp với `409`. Trạng thái `409` không phải chứng cứ bị từ chối authorization. Cách phản hồi phải thống nhất giữa API và tránh tiết lộ thông tin qua thông báo lỗi.

## 10. Kiểm thử update action

Từ chính sách ví dụ ở phần 5, bộ kiểm thử nên có cả trường hợp `ALLOW` và `DENY`, đồng thời chạy qua API thực tế để chắc chắn PEP được gọi:

| Trường hợp | Dữ kiện đầu vào | Kỳ vọng |
| --- | --- | --- |
| Editor cập nhật hợp lệ | `editor` sở hữu tài liệu `draft` ở tenant của mình, chỉ sửa `title` | `ALLOW`, cập nhật thành công |
| Admin sửa tài liệu cùng tenant | `admin`, tài liệu `draft` do người khác sở hữu | `ALLOW` cho `title/body` |
| Viewer thử sửa | `viewer`, tài liệu `draft` | `DENY`, dữ liệu không đổi |
| Editor sửa tài liệu người khác | `editor`, `ownerId` khác subject | `DENY`, dữ liệu không đổi |
| Editor đổi ID của tenant khác | URL chứa ID tài liệu thuộc `T2`, subject chỉ ở `T1` | `DENY`/`404`, không có cập nhật chéo tenant |
| Membership hết hiệu lực | Role `editor` nhưng `active=false` | `DENY` |
| Tài liệu đã phát hành | Subject hợp lệ, `status=published` | `DENY` cho `update-content` |
| Cố đổi owner | Payload chứa `ownerId` | Bị từ chối ở validation, không ghi owner |
| Cố đổi tenant hoặc phân loại | Payload có `tenantId` hoặc `classification` | Bị từ chối ở validation |
| Cố đổi status | Payload có `status=published` | Bị từ chối ở validation; workflow riêng |
| Payload không đúng kiểu | `title` là object, mảng, quá dài hoặc payload rỗng | Validation từ chối |
| Ghi đồng thời | Tài liệu đổi `version` sau khi policy cho phép | Không ghi đè im lặng; báo conflict |
| Tài liệu khóa khi đang cập nhật | `status` đổi khỏi `draft` ngay trước `UPDATE` | Điều kiện ghi không khớp; không cập nhật |
| Cập nhật hàng loạt | Nhiều ID, một số không có quyền | Không có resource bị cấm nào bị sửa |
| API khác/worker nền | Mutation qua GraphQL, import, job hoặc endpoint khác | Quy tắc bảo vệ vẫn được thực thi |

### Kiểm thử một bất biến bảo mật

Một bất biến mạnh là:

```text
Với mọi subject chỉ có membership tại T1,
với mọi resource thuộc T2,
với mọi đề nghị update và mọi action cập nhật,
quyết định cuối cùng không được ALLOW,
trừ khi có chính sách chia sẻ liên tenant tường minh và hợp lệ.
```

Có thể dùng kiểm thử bảng dữ liệu hoặc *property-based testing* để sinh nhiều kết hợp role, resource, trạng thái và tập trường. Ngoài việc xác minh mã phản hồi, hãy **đọc lại dữ liệu** để chắc chắn những yêu cầu bị từ chối không gây thay đổi, kể cả các trường chỉ thay đổi ngầm như `updatedAt`, `ownerId` hoặc `version`.

## 11. Bài tập vận dụng: cập nhật ticket hỗ trợ khách hàng

Một hệ thống hỗ trợ khách hàng có các tài nguyên `ticket` với thuộc tính:

```text
ticket = {
  id, tenantId, assigneeId, status,
  priority, description, containsSensitiveData, version
}
```

Các vai trò: `agent`, `lead`, `auditor`. Nghiệp vụ yêu cầu:

1. `agent` được sửa **`description`** của ticket được phân công cho mình, trong cùng tenant, khi `status=open`.
2. `lead` được sửa **`priority`** và phân công lại `assigneeId` của ticket cùng tenant; người nhận phải là thành viên hợp lệ của tenant.
3. `auditor` chỉ được đọc, không được cập nhật.
4. Ticket đã `closed` không được sửa trực tiếp; việc mở lại cần action và policy riêng.
5. Mọi thao tác cập nhật dữ liệu nhạy cảm phải đáp ứng điều kiện MFA nếu chính sách yêu cầu.

**Yêu cầu thực hành:**

- Định nghĩa các action riêng như `ticket:update-description`, `ticket:change-priority`, `ticket:assign`, `ticket:reopen`.
- Viết quy tắc `ALLOW`/`DENY` theo role, tenant, `assigneeId`, `status`, tập trường, giá trị mới và MFA.
- Thiết kế API handler với bước xác thực, tải ticket/membership từ server, gọi policy, ghi có điều kiện `tenantId + id + status + version` và log kết quả.
- Tạo ít nhất tám ca kiểm thử, gồm BOLA/IDOR, mass assignment `assigneeId`, người nhận ngoài tenant, ticket đóng, phiên bản cũ và thiếu MFA.

**Gợi ý tự đối chiếu:** quyền sửa `description` của `agent` không đồng nghĩa quyền đổi `assigneeId`; việc `lead` được phân công ticket không đồng nghĩa được chọn bất kỳ người nhận nào; status `closed` phải chặn các action update thông thường; mọi đường ghi đều cần kiểm tra resource và tập trường tại server.

## 12. Ghi nhớ

**Update action là quyền thay đổi một resource cụ thể**, với điều kiện về **chủ thể, hành động nghiệp vụ, phạm vi tenant, dữ liệu hiện tại, trường/giá trị dự kiến sửa và ngữ cảnh truy cập**. Quyền `update` chung không nên vô tình bao gồm thao tác nhạy cảm như đổi owner, phân loại hoặc cấp quyền. Hệ thống an toàn cần kiểm tra policy ở server, chỉ nhận các trường cho phép, ghi dữ liệu có điều kiện để tránh race condition và kiểm thử cả những đường cập nhật trực tiếp bỏ qua giao diện.
