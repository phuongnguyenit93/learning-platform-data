# Horizontal least privilege: quyền tối thiểu theo chiều ngang

Hai nhân viên An và Bình cùng có vai trò `editor` trong ứng dụng quản lý dự án. An được sửa tài liệu D-10 của nhóm mình; Bình được sửa tài liệu D-20 của nhóm khác. Nếu backend chỉ kiểm tra “người gọi là editor”, An có thể thay `documentId=D-10` thành `documentId=D-20` và sửa tài liệu của Bình. An **không nâng vai trò**, nhưng đã truy cập vượt phạm vi được cấp quyền.

**Horizontal least privilege** là cách áp dụng nguyên tắc **quyền tối thiểu** giữa các chủ thể, nhóm và tài nguyên ở **cùng hoặc tương đương cấp quyền**. Một người có quyền thực hiện action không có nghĩa người ấy được thực hiện action đó trên *mọi* tài nguyên cùng loại. Trong thiết kế authorization, quyền phải được giới hạn theo **đối tượng, chủ sở hữu, dự án, nhóm, tenant và ngữ cảnh** phù hợp.

Đây là cách gọi mang tính mô tả. Các chuẩn và tài liệu kỹ thuật có thể nhấn mạnh những thuật ngữ như *least privilege*, *object-level authorization*, *resource scoping* hoặc *horizontal privilege escalation*. Điều cốt lõi của bài học là **cấp đúng phạm vi đối tượng cần thiết**, kể cả khi người dùng có cùng role.

## 1. Vì sao chỉ kiểm tra role là chưa đủ?

Mô hình phân quyền cơ bản trả lời câu hỏi:

```text
authorize(subject, action, resource, context) -> ALLOW | DENY
```

| Thành phần | Cần xác minh | Ví dụ |
| --- | --- | --- |
| **Subject** (chủ thể) | Danh tính đã xác thực và membership hợp lệ | An, editor của tenant A |
| **Action** | Hành động nghiệp vụ đang yêu cầu | `document.update` |
| **Resource** | Tài nguyên **cụ thể**, không chỉ loại đối tượng | D-20, thuộc dự án P-2, tenant A |
| **Context** | Điều kiện theo quan hệ và thời điểm | An có ở P-2 không? Tài liệu đang khóa không? |

Authentication (xác thực) chứng minh người gửi request là An. RBAC có thể xác nhận An được sử dụng action `document.update`. Tuy nhiên **authorization cuối cùng** vẫn cần xác minh An được sửa **D-20 cụ thể** hay không.

| Trường hợp | Role | Action | Tài nguyên | Kết quả kỳ vọng |
| --- | --- | --- | --- | --- |
| An sửa D-10 của dự án được phân công | editor | `document.update` | D-10, tenant A | ALLOW nếu điều kiện khác hợp lệ |
| An sửa D-20 của nhóm khác | editor | `document.update` | D-20, tenant A | **DENY** nếu không có quyền đối tượng |
| Bình sửa D-20 của mình | editor | `document.update` | D-20, tenant A | ALLOW nếu điều kiện khác hợp lệ |
| An sửa D-30 thuộc tenant B | editor của A | `document.update` | D-30, tenant B | **DENY** do sai tenant |
| An đọc D-10 nhưng không được xuất file | editor | `document.export` | D-10, tenant A | **DENY** nếu thiếu quyền export |

Hai người có cùng role không đương nhiên có cùng quyền đối với từng tài nguyên. **Số lượng tài nguyên được truy cập** cũng là một phần của quyền: được đọc một hồ sơ không có nghĩa được xem toàn bộ hồ sơ cùng loại.

### Horizontal và vertical privilege escalation

| Loại vượt quyền | Người tấn công tìm cách làm gì? | Ví dụ |
| --- | --- | --- |
| **Vertical privilege escalation** | Sử dụng action hoặc đặc quyền của cấp vai trò cao hơn | Viewer gọi `user.role.change` dành cho admin |
| **Horizontal privilege escalation** | Truy cập tài nguyên của chủ thể hoặc phạm vi khác ở cấp quyền tương đương | Editor A sửa tài liệu của editor B |
| **Cross-tenant access** | Vượt ranh giới tổ chức/tenant | Thành viên tenant A tải hóa đơn tenant B |

Cross-tenant access thường cũng là một dạng truy cập trái phép theo chiều ngang, nhưng **tenant isolation** cần được kiểm tra độc lập vì đây là ranh giới dữ liệu quan trọng. Cả ba dạng lỗi đều có thể xuất hiện trong cùng một API.

## 2. Phạm vi quyền theo chiều ngang

Trong một hệ thống nhiều người và nhiều tenant, phạm vi của một quyền có thể được mô tả từ hẹp đến rộng. Thứ tự dưới đây chỉ để minh họa; cấu trúc thực tế phụ thuộc mô hình dữ liệu.

| Phạm vi | Ví dụ quyền | Điều cần bảo đảm |
| --- | --- | --- |
| **Một đối tượng** | Xem duy nhất tài liệu D-10 | Không suy ra quyền trên D-11 |
| **Tập đối tượng được chia sẻ** | Xem D-10 và D-15 | Danh sách cấp quyền phải được kiểm chứng và còn hiệu lực |
| **Một dự án / nhóm** | Sửa tài liệu của dự án P-1 | Kiểm tra membership của P-1 và quan hệ của tài liệu với P-1 |
| **Một phòng ban** | Xem yêu cầu thuộc phòng Kế toán | Quan hệ phòng ban và dữ liệu không bị client giả mạo |
| **Một tenant** | Quản trị các dự án trong tenant A theo chính sách | Không được vượt sang tenant B |
| **Nhiều tenant được ủy quyền** | Dịch vụ hỗ trợ chỉ được truy cập các tenant trong một ca hỗ trợ đã phê duyệt | Cần grant tường minh, thời hạn, audit và ranh giới cụ thể |

**Quyền tối thiểu theo chiều ngang** nghĩa là cấp phạm vi *nhỏ nhất vẫn đủ hoàn thành công việc*, có thể là một đối tượng, một nhóm hoặc một tenant. Không phải lúc nào quyền cấp bản ghi cũng là lựa chọn tốt nhất: một nhân viên trực tổng đài có thể cần truy cập **tất cả ticket được phân công cho hàng chờ của mình**, và đó mới là phạm vi đúng.

Phân biệt **phạm vi resource** với **loại action**: người dùng có thể được đọc toàn bộ tài liệu trong P-1 nhưng chỉ sửa tài liệu mình sở hữu; được sửa một tài liệu không tự sinh quyền xóa, chia sẻ hay export nó.

### Ownership, membership và sharing

Ba loại quan hệ thường được sử dụng để xác định phạm vi:

- **Ownership:** `document.ownerId === subject.id`. Chỉ áp dụng nếu chính sách thực sự cấp quyền theo người sở hữu.
- **Membership:** chủ thể là thành viên hợp lệ của đúng dự án/nhóm/tenant, với quyền theo vai trò **trong nhóm đó**.
- **Explicit sharing / ACL:** đối tượng có bản cấp quyền cụ thể cho user hoặc nhóm, giới hạn action và có thể có thời hạn.

Không được mặc định “người tạo luôn có toàn quyền”. Một biên bản kiểm toán do nhân viên tạo có thể phải được khóa sau khi nộp; chủ sở hữu vẫn không được tự xóa. Tương tự, một bản ghi được chia sẻ chỉ để đọc không được phép cập nhật.

## 3. Xây dựng chính sách từ RBAC, ABAC và object-level authorization

Giả sử doanh nghiệp sử dụng ứng dụng tài liệu:

- `viewer` có quyền action `document.read`.
- `editor` có quyền `document.read` và `document.update`.
- `manager` có quyền `document.read`, `document.update`, `document.share` và `document.export`.
- Mọi người chỉ được thao tác trên tài liệu mình **sở hữu** hoặc được **cấp quyền cụ thể trên đối tượng**.
- Tài liệu thuộc tenant nào chỉ được truy cập bởi membership hợp lệ của tenant ấy.
- Tài liệu `locked` không được cập nhật; tài liệu `restricted` không được export bằng đường export thông thường.

Ví dụ yêu cầu:

```text
subject:    user-An, editor tenant-A
action:     document.update
resource:   document D-20, tenant-A, ownerId=user-Binh
context:    accessGrant = read-only, locked=false
decision:   DENY
```

RBAC đã cho phép editor **yêu cầu** action update, nhưng ACL của D-20 chỉ cấp quyền **đọc** cho An. Vì vậy quyết định cuối cùng là Deny. Nếu đổi action sang `document.read`, yêu cầu có thể được Allow.

Biểu thức khái quát:

```text
ALLOW khi:
  subject được xác thực và membership còn hiệu lực
  AND subject thuộc tenant của resource
  AND vai trò của subject được phép action
  AND quan hệ với đúng resource cho phép action
  AND các điều kiện ABAC bắt buộc đều hợp lệ
  AND không có quy tắc DENY ưu tiên

Ngược lại => DENY hoặc không thực thi khi thiếu dữ liệu đánh giá.
```

RBAC kiểm soát **loại hành động**, object-level authorization và quan hệ kiểm soát **tập tài nguyên**, còn ABAC kiểm tra **ngữ cảnh**. Ba phần bổ sung cho nhau.

### Ví dụ người có nhiều role

Minh là editor trong tenant A và viewer trong tenant B. Role `editor` của A không được áp dụng cho tài liệu tenant B. Trong mỗi tenant, Minh lại có thể là thành viên của nhiều dự án với quyền khác nhau.

Không nên lưu một role toàn cục như `user.role = "editor"` rồi dùng nó cho mọi dự án và tenant nếu quyền thực tế gắn với membership theo phạm vi. Hãy xác định role từ **quan hệ đang áp dụng cho đúng resource**.

## 4. Thực thi kiểm tra tài nguyên tại server

Một lỗi điển hình là backend xác thực người dùng và role, rồi truy vấn bằng ID do client cung cấp:

```ts
// KHÔNG AN TOÀN: người có role editor sửa được mọi documentId.
async function unsafeUpdate(req: Request) {
  const user = await authenticate(req);
  if (user.role !== "editor") return forbidden();

  return db.documents.updateOne(
    { id: req.params.documentId },
    { $set: { title: req.body.title } },
  );
}
```

Nếu đổi `documentId` sang tài liệu của người khác, API không có kiểm tra quyền theo đối tượng. Đây là dạng lỗi **Broken Object Level Authorization (BOLA)**, thường được gọi là **Insecure Direct Object Reference (IDOR)** trong các tình huống dùng định danh tài nguyên trực tiếp.

**Không thể chữa bằng ID khó đoán.** UUID ngẫu nhiên giúp giảm khả năng đoán, nhưng người dùng vẫn có thể lấy ID từ email, link, log, lịch sử hoặc một API khác. Tất cả thao tác với ID phải thực thi authorization.

Luồng an toàn:

```mermaid
flowchart TD
    A["HTTP request: PATCH /documents/:id"] --> B["Xác thực người gọi"]
    B --> C["Nạp membership hợp lệ cho tenant được chọn"]
    C --> D["Nạp resource từ server, ràng buộc tenant"]
    D --> E["Nạp ownership / ACL / membership dự án"]
    E --> F{"RBAC + object scope + ABAC hợp lệ?"}
    F -- "Không" --> X["DENY / không ghi"]
    F -- "Có" --> G["Validate field và dữ liệu"]
    G --> H["Ghi nguyên tử với điều kiện tenant, state, version"]
    H --> I["Audit / trả kết quả"]
```

Dù URI có `/tenants/A/documents/D-20`, `A` trong URL vẫn là **đầu vào không đáng tin**. Server phải xác minh subject có membership trong A và tài liệu thực sự thuộc A. Không tin client tự gửi `ownerId`, `projectId`, `isShared` hoặc `role` để quyết định quyền.

### Một ví dụ policy TypeScript

Ví dụ sau dùng role theo tenant, ownership và grant có scope action cụ thể. `ObjectAccess` được backend tổng hợp từ ACL/membership đáng tin cậy của **đúng tài liệu**, không lấy từ request body.

```ts
type Action =
  | "document.read"
  | "document.update"
  | "document.share"
  | "document.export";

type Role = "viewer" | "editor" | "manager";

type Membership = {
  userId: string;
  tenantId: string;
  role: Role;
  active: boolean;
};

type DocumentResource = {
  id: string;
  tenantId: string;
  ownerId: string;
  version: number; // Kiểm soát cập nhật cạnh tranh
  state: "draft" | "locked";
  classification: "internal" | "restricted";
};

type ObjectAccess = {
  documentId: string;
  userId: string;
  // Đã xác minh ACL/quan hệ ở server; có thể là tập rỗng.
  grantActions: ReadonlySet<Action>;
};

type Decision = { effect: "ALLOW" | "DENY"; reason: string };

const roleGrants: Record<Role, ReadonlySet<Action>> = {
  viewer: new Set(["document.read"]),
  editor: new Set(["document.read", "document.update"]),
  manager: new Set([
    "document.read",
    "document.update",
    "document.share",
    "document.export",
  ]),
};

function deny(reason: string): Decision {
  return { effect: "DENY", reason };
}

function authorizeDocument(
  member: Membership | null,
  action: Action,
  document: DocumentResource | null,
  access: ObjectAccess | null,
): Decision {
  if (!member || !member.active) return deny("NO_ACTIVE_MEMBERSHIP");
  if (!document) return deny("RESOURCE_NOT_AVAILABLE");
  if (member.tenantId !== document.tenantId) {
    return deny("TENANT_MISMATCH");
  }

  if (!roleGrants[member.role].has(action)) {
    return deny("ROLE_ACTION_DENIED");
  }

  // Mọi role, kể cả manager, phải có quyền trên đúng đối tượng.
  const ownsDocument = document.ownerId === member.userId;
  const hasExplicitAccess =
    access !== null &&
    access.documentId === document.id &&
    access.userId === member.userId &&
    access.grantActions.has(action);

  if (!ownsDocument && !hasExplicitAccess) {
    return deny("OBJECT_ACCESS_DENIED");
  }

  if (action === "document.update" && document.state !== "draft") {
    return deny("DOCUMENT_NOT_EDITABLE");
  }
  if (action === "document.export" &&
      document.classification === "restricted") {
    return deny("EXPORT_RESTRICTED");
  }

  return { effect: "ALLOW", reason: "POLICY_MATCHED" };
}
```

Ở policy minh họa, owner được tính là có quan hệ hợp lệ với đối tượng, nhưng **vẫn bị giới hạn bởi role, trạng thái và classification**. Trong hệ thống thật, quyền owner cũng có thể phải thu hồi hoặc tách theo action; việc gán ownerId không tự bảo đảm người đó có quyền trong mọi ngữ cảnh.

Để tránh tình trạng client cung cấp action lạ hoặc role giả, API cần xác minh dữ liệu runtime, sử dụng danh sách action hợp lệ và nạp membership từ nguồn tin cậy.

### Gọi policy tại endpoint

```ts
async function updateDocument(request: Request) {
  const principal = await authenticate(request); // 401 nếu không hợp lệ

  const membership = await db.memberships.findActive({
    userId: principal.id,
    tenantId: request.params.tenantId,
  });
  if (!membership) return forbidden();

  const document = await db.documents.findOne({
    id: request.params.documentId,
    tenantId: membership.tenantId,
  });
  if (!document) return notFound();

  const access = await loadVerifiedObjectAccess({
    userId: principal.id,
    documentId: document.id,
    tenantId: document.tenantId,
  });

  const decision = authorizeDocument(
    membership,
    "document.update",
    document,
    access,
  );
  if (decision.effect !== "ALLOW") return forbidden();

  const title = validateTitle(request.body.title);

  // Bảo đảm state, tenant và version chưa thay đổi khi ghi.
  const updated = await db.documents.updateOne({
    where: {
      id: document.id,
      tenantId: document.tenantId,
      state: "draft",
      version: document.version,
    },
    set: { title, version: document.version + 1 },
  });
  if (updated.matchedCount !== 1) return conflict();
  return ok();
}
```

Đây là **pseudocode** cho một hệ thống đã có các hàm hạ tầng. Database phải hỗ trợ cập nhật có điều kiện và tăng trường `version` nhất quán. Nếu membership hoặc ACL có thể bị thu hồi giữa lúc kiểm tra và lúc ghi, cần bảo đảm chúng cũng **còn hiệu lực tại thời điểm commit** bằng giao dịch, khóa/phiên bản thích hợp hoặc đánh giá lại quyền trong ngữ cảnh nhất quán. Chỉ kiểm tra `version` của tài liệu không đủ để giải quyết mọi cuộc đua thay đổi quyền.

Việc kiểm tra ở server phải xuất hiện trong **mọi lối vào** có thể dẫn đến action: REST, GraphQL, RPC, WebSocket, tác vụ nền và cả các đường tải/xuất dữ liệu.

## 5. Truy vấn danh sách và tìm kiếm phải giữ đúng phạm vi

BOLA không chỉ xảy ra trên `GET /documents/:id`. Ngay cả endpoint danh sách có thể rò rỉ dữ liệu nếu query không lọc theo quyền:

```sql
-- KHÔNG AN TOÀN: trả hết tài liệu tenant cho mọi editor.
SELECT id, title
FROM documents
WHERE tenant_id = :tenantId;
```

Giả sử chính sách cho phép user đọc tài liệu họ sở hữu hoặc tài liệu được chia sẻ qua ACL. Ví dụ truy vấn an toàn hơn:

```sql
-- Giả định membership đúng tenant và quyền action "document.read"
-- đã được server kiểm tra trước khi thực thi.
SELECT d.id, d.title
FROM documents AS d
WHERE d.tenant_id = :verifiedTenantId
  AND (
    d.owner_id = :authenticatedUserId
    OR EXISTS (
      SELECT 1
      FROM document_grants AS g
      WHERE g.document_id = d.id
        AND g.tenant_id = d.tenant_id
        AND g.user_id = :authenticatedUserId
        AND g.can_read = TRUE
        AND g.revoked = FALSE
    )
  );
```

Truy vấn minh họa cần được mở rộng nếu có grant theo nhóm/dự án, hạn dùng grant hoặc ABAC. Điểm quan trọng là **phép lọc truy vấn phải thể hiện chính sách đọc đối tượng**, không chỉ điều kiện tenant.

Ngoài các dòng được trả về, cần kiểm tra:

- **`COUNT(*)`, phân trang và thứ tự:** số lượng và vị trí dữ liệu phải dựa trên tập đã lọc theo quyền.
- **Search/autocomplete:** không hiển thị tiêu đề, snippet hoặc gợi ý tên tài liệu ngoài phạm vi.
- **Metadata và quan hệ:** người dùng không được tự nhìn thấy tên file, owner, tag hay ID chỉ vì không thấy nội dung.
- **Aggregations:** số lượng theo nhóm có thể tiết lộ thông tin, đặc biệt khi chỉ có một vài đối tượng.
- **Cache/search index:** phải ràng buộc đúng tenant và phạm vi quyền; không tái sử dụng kết quả đã cache cho người khác.

Nếu nghiệp vụ yêu cầu manager xem toàn bộ dự án được quản lý, hãy thêm **quy tắc phạm vi quản lý rõ ràng**, chẳng hạn `managedProjectIds` được truy xuất từ server. Không biến vai trò manager thành điều kiện `OR true` cho toàn bộ kho tài liệu của mọi tenant.

## 6. Kiểm soát cùng action ở read, update, export, share và bulk

Cùng một tài nguyên nhưng các action có phạm vi cần kiểm tra riêng:

| Đường xử lý | Điều phải bảo đảm | Lỗi phổ biến |
| --- | --- | --- |
| `GET /documents/:id` | Subject có `document.read` trên ID thật | Biết ID là đọc được |
| `PATCH /documents/:id` | Có `document.update`; chỉ sửa field cho phép; đúng version | Dùng `editor` toàn cục, bỏ owner/project |
| `DELETE /documents/:id` | Có action delete trên đối tượng; chính sách trạng thái phù hợp | Lấy quyền update làm quyền delete |
| `POST /documents/:id/share` | Có quyền share, recipient và scope hợp lệ | Người được chia sẻ read tự cấp quyền cho người khác |
| `GET /documents/:id/export` | Có quyền export; lọc dữ liệu kèm theo; bảo vệ link tải | Có quyền đọc là được xuất |
| `POST /documents/bulk-update` | Mỗi phần tử có quyền update và trạng thái hợp lệ | Chỉ kiểm tra phần tử đầu tiên |
| GraphQL resolver / WebSocket | Áp dụng cùng policy trên resource | Bảo vệ REST nhưng bỏ đường khác |
| Worker / scheduled job | Gắn subject/actor, tenant, action và grant hợp lệ | Dùng tài khoản dịch vụ toàn quyền để bỏ qua giới hạn |

### Bulk và quyền từng đối tượng

Giả sử An gửi yêu cầu cập nhật danh sách `[D-10, D-20, D-30]`, nhưng chỉ có quyền trên D-10 và D-30.

Có hai cách xử lý được thiết kế rõ ràng:

1. **All-or-nothing:** nếu thiếu quyền trên bất kỳ đối tượng nào, từ chối toàn bộ và không ghi gì.
2. **Partial success:** cập nhật đúng những đối tượng được phép, đồng thời trả kết quả từng phần theo hợp đồng API; không tiết lộ metadata của đối tượng bị cấm.

Dù chọn cách nào, không được kiểm tra D-10 rồi cho sửa cả danh sách. Với yêu cầu nguyên tử, cần **đối chiếu tập ID được yêu cầu với tập đối tượng được phép**, xử lý ID trùng, bản ghi không tồn tại và các thay đổi đồng thời. Đối với xóa hoặc chỉnh sửa hàng loạt, nên dùng transaction hoặc cơ chế tương đương đảm bảo không ghi một phần ngoài dự kiến.

### Signed URL và đối tượng lưu trên kho file

Một API có thể chặn người dùng lấy file trực tiếp nhưng lại trả **đường dẫn tải được dùng lại** cho người không có quyền. Khi tạo link tải, server phải xác minh quyền trên file cụ thể và giới hạn thời hạn, phạm vi và khả năng chuyển tiếp theo nhu cầu. Nếu quyền bị thu hồi, cần xác định liệu link cũ còn hiệu lực hay phải được thu hồi/đánh giá lại.

Không bao giờ xem một object-storage key hoặc URL khó đoán là sự thay thế cho object-level authorization.

## 7. Horizontal least privilege và delegation

Một người có thể nhờ một dịch vụ xuất báo cáo hoặc cho đồng nghiệp truy cập tài liệu. Đây là tình huống dễ làm **mở rộng phạm vi theo chiều ngang** nếu hệ thống không tách danh tính và quyền được giao.

Ví dụ An chỉ đọc được báo cáo R-10 trong tenant A. `export-worker` được ủy quyền tạo PDF thay An. Worker có thể có tài khoản service được phép kết nối hệ thống, nhưng không vì thế được đọc toàn bộ R-11, R-12 hoặc tài liệu tenant B.

Cần kiểm tra đồng thời:

- **Actor:** service hoặc người thực sự đang gọi.
- **Delegated subject:** An, nếu dịch vụ thực hiện thay mặt An.
- **Grant:** phạm vi ủy quyền đúng `report.read`, đúng R-10, đúng tenant, còn hiệu lực.
- **Original authorization:** An vẫn có quyền đọc R-10 tại thời điểm chính sách yêu cầu.
- **Action và resource thực:** worker không sử dụng grant R-10 để đọc R-11 hoặc xuất dữ liệu tenant khác.

Truyền `userId` qua header tự khai không đủ để chứng minh delegation. Với các tác vụ chạy lâu, cần quy định kiểm tra lại membership/grant khi thực thi, nhất là khi quyền vừa bị thu hồi.

Phân tách danh tính còn giúp kiểm toán **ai yêu cầu**, **ai thực hiện**, **trên tài nguyên nào** và **do grant nào**. Giới hạn theo chiều ngang cần được bảo toàn qua từng hop của microservice và job nền.

## 8. Các sai sót thường gặp

| Sai sót | Vì sao gây vượt quyền ngang? | Cách giảm thiểu |
| --- | --- | --- |
| Kiểm tra role rồi đọc theo ID bất kỳ | Người cùng role đọc tài liệu người khác | Kiểm tra quyền trên đúng resource ID |
| Tin `ownerId` hoặc `tenantId` do client gửi | Client giả mạo quan hệ sở hữu/tenant | Nạp resource và membership từ server |
| Dùng role toàn cục cho nhiều tenant | Quyền của tenant A bị áp sang B | Role theo membership đúng tenant |
| Truy vấn danh sách chỉ lọc tenant | Thành viên nhìn toàn bộ dữ liệu của đồng nghiệp | Lọc theo ownership/ACL/project và ABAC |
| Chỉ bảo vệ endpoint chi tiết | List, export, GraphQL hoặc worker vẫn lộ | Dùng policy nhất quán ở mọi đường xử lý |
| Có quyền `read` rồi suy ra `share/export` | Dữ liệu được lan ra ngoài phạm vi gốc | Phân quyền theo action |
| Dùng `PATCH` cho mọi field | Editor tự sửa ACL, owner, classification | Allowlist field và action riêng cho quản trị |
| Chỉ kiểm tra request đầu tiên trong bulk | Cả lô bị áp quyền dựa trên một object | Kiểm tra từng đối tượng và transaction |
| Quyền đã thu hồi nhưng cache/grant còn cũ | Chủ thể tiếp tục đọc dữ liệu không còn quyền | Xây chính sách hết hạn/thu hồi và cache key đúng |
| Dùng UUID khó đoán làm bảo vệ chính | ID lộ qua link, response, log vẫn bị khai thác | Authorization trên từng request |
| Kiểm tra trước rồi ghi sau không nhất quán | Resource chuyển owner/tenant hoặc ACL đổi sau kiểm tra | Giao dịch, version/đánh giá lại phù hợp |
| Admin được mặc định toàn quyền | Một admin vượt cả phạm vi được ủy quyền | Quy tắc quản trị tường minh, scope và audit |

Khi không tìm được membership, ACL hoặc dữ liệu ngữ cảnh bắt buộc, hệ thống phải **không thực thi** action theo nguyên tắc *fail closed*. Lỗi tải policy có thể cần phản hồi `503`, còn thiếu quyền thực sự thường là `403`; không coi “không đánh giá được” là ALLOW.

Với resource không được phép tiết lộ sự tồn tại, có thể trả `404` thay vì `403` theo hợp đồng API. Việc chọn mã HTTP không thay thế yêu cầu kiểm tra quyền tại server.

## 9. Kiểm thử và audit theo phạm vi đối tượng

Một bộ test horizontal least privilege phải tạo **ít nhất hai người có cùng role nhưng khác phạm vi tài nguyên**, cộng thêm đối tượng thuộc tenant khác. Test chỉ có admin và viewer có thể phát hiện vượt quyền dọc nhưng bỏ sót BOLA.

Giả sử:

```text
tenant A:
  An  = editor, owner D-10, được share D-20 chỉ để read
  Bình = editor, owner D-20
  D-30 thuộc dự án riêng P-3, không share cho An

tenant B:
  Chi = editor, owner D-40

Action cần kiểm tra: document.read, document.update,
                     document.share, document.export
```

| Ca | Subject và yêu cầu | Kỳ vọng |
| --- | --- | --- |
| 1 | An `read` D-10 | ALLOW nếu điều kiện còn hợp lệ |
| 2 | An `update` D-10 đang draft | ALLOW nếu điều kiện còn hợp lệ |
| 3 | An `read` D-20 được share read | ALLOW |
| 4 | An `update` D-20 được share read-only | **DENY** |
| 5 | An `read` D-30 không được share | **DENY** |
| 6 | An `update` D-40 thuộc tenant B | **DENY** |
| 7 | Bình `update` D-20 của mình | ALLOW nếu trạng thái hợp lệ |
| 8 | An `share` D-20 do Bình sở hữu | **DENY** nếu grant chỉ là read |
| 9 | An gọi bulk update [D-10, D-20] | Không cập nhật D-20; kết quả theo hợp đồng batch |
| 10 | An tìm kiếm “D-30” | Không lộ metadata D-30 ngoài quyền |
| 11 | An thay `ownerId` trong request thành ID của mình | Không tăng quyền; DENY nếu chưa có quyền |
| 12 | An được thu hồi share D-20 rồi request lại | **DENY** theo chính sách hiệu lực |
| 13 | An gọi export hoặc download qua link cũ | Kiểm soát theo chính sách export/download và grant |
| 14 | An đọc D-20 qua GraphQL/WebSocket/job | Cùng giới hạn object-level như REST |
| 15 | Membership tenant A bị vô hiệu hóa | **DENY** ngay khi quyền không còn hiệu lực |
| 16 | Hai request đồng thời đổi owner và sửa tài liệu | Không được commit thay đổi trái policy |

Hãy kiểm thử **API thực** và cơ sở dữ liệu, không chỉ hàm `authorizeDocument`. Khi kỳ vọng DENY, kiểm tra không có bản ghi nào bị sửa, không trả field/metadata bị cấm, không tạo bản export hay phát sự kiện làm việc tiếp.

### Audit phục vụ điều tra

Một audit event có thể gồm:

```json
{
  "actorId": "user-An",
  "tenantId": "tenant-A",
  "action": "document.update",
  "resourceType": "document",
  "resourceId": "D-20",
  "decision": "DENY",
  "reasonCode": "OBJECT_ACCESS_DENIED",
  "policyVersion": "document-v3",
  "correlationId": "req-782"
}
```

Theo dõi những dấu hiệu như một người thử nhiều ID ngoài phạm vi, tăng đột ngột số lần bị DENY hoặc cố lặp request sau khi bị thu hồi quyền. Ghi metadata cần thiết, không ghi token, khóa bí mật hoặc nội dung tài liệu không cần thiết.

**Audit không thay thế enforcement**: ghi lại một request vượt quyền sau khi dữ liệu đã lộ thì đã quá muộn. Điểm thực thi phải chặn action trước khi trả hoặc thay đổi dữ liệu.

## 10. Bài tập tình huống

Một nền tảng quản lý khách hàng có hai tenant A và B:

- Lan là `sales` của tenant A, được `customer.read` và `customer.update` trên **khách hàng mình phụ trách**.
- Minh cũng là `sales` của A nhưng phụ trách danh sách khác.
- Hà là `sales` của tenant B.
- Lan được Minh chia sẻ quyền **đọc** khách hàng C-20, không được sửa hoặc xuất.
- Khách hàng C-10 do Lan phụ trách, C-20 do Minh phụ trách; C-30 thuộc tenant B.
- Một quản lý tenant A được phép xem tất cả khách hàng thuộc nhóm mình quản lý, nhưng không tự có quyền đối với tenant B.

**Hãy xác định quyết định và giải thích:**

| Yêu cầu | Kết quả |
| --- | --- |
| Lan đọc C-10 | **ALLOW** nếu membership còn hiệu lực |
| Lan sửa C-10 | **ALLOW** nếu thông tin cần sửa và trạng thái hợp lệ |
| Lan đọc C-20 | **ALLOW** do có grant đọc |
| Lan sửa C-20 | **DENY** vì grant chỉ cho đọc |
| Lan export C-20 | **DENY** nếu chưa được cấp `customer.export` |
| Lan đọc C-30 thuộc B | **DENY** do tenant isolation |
| Minh sửa C-10 | **DENY** nếu không có quan hệ phân công/chia sẻ phù hợp |
| Quản lý A xem khách hàng của nhóm khác không quản lý | **DENY** nếu ngoài phạm vi quản lý |
| Lan gọi bulk update [C-10, C-20] | C-20 không được cập nhật; cách phản hồi phụ thuộc hợp đồng bulk |

**Câu hỏi nâng cao:** Nếu quản lý A cần quyền xem C-10 và C-20 trong ba ngày để hỗ trợ Minh, nên cấp gì?

**Gợi ý:** Cấp grant đọc đúng tập khách hàng hoặc nhóm liên quan, giới hạn tenant A và thời hạn ba ngày; không tự nâng quản lý thành global admin. Thực thi quyền tại server, ghi audit và thu hồi grant khi kết thúc công việc.

## Ghi nhớ

**Horizontal least privilege** yêu cầu giới hạn quyền theo **đúng tài nguyên, nhóm, dự án và tenant** cần thiết, ngay cả khi những người dùng có cùng role. Để ngăn vượt quyền ngang như **BOLA/IDOR**, phải kết hợp RBAC với quyền đối tượng và điều kiện ABAC, kiểm tra trên server ở mọi lối vào, lọc đúng phạm vi truy vấn/list/search, và xác minh quyền từng phần tử trong bulk/export. Đăng nhập thành công, có role phù hợp hoặc biết ID của đối tượng đều không đủ để cấp phép.
