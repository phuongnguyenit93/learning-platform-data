# Action grouping: phân nhóm hành động trong hệ thống phân quyền

Trong một hệ thống có hàng trăm API, việc cấp và kiểm tra từng quyền riêng lẻ dễ dẫn đến cấu hình rời rạc: người được sửa tài liệu nhưng không được mở bản xem trước; người chỉ cần xem báo cáo lại vô tình có quyền xuất toàn bộ dữ liệu. **Action grouping** (phân nhóm hành động) là cách tổ chức các hành động có quan hệ nghiệp vụ thành những tập được đặt tên, nhằm định nghĩa quyền nhất quán và quản lý việc cấp quyền dễ hơn.

**Phân nhóm không có nghĩa là tự động cho phép mọi thao tác.** Nhóm hành động xác định những *loại hành động* một role hoặc một grant có thể được cấp. Để cho phép một yêu cầu cụ thể, hệ thống còn phải kiểm tra **subject** (chủ thể đã xác thực), **resource** (đối tượng), **context/environment** (ngữ cảnh), chính sách cấp đối tượng và phạm vi tenant.

Đây là bài **Action grouping** trong chương **Action (bổ sung 2)** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Bài liên kết phân nhóm hành động với RBAC, ABAC, quyền cấp đối tượng và tenant, thực thi tại server, quản trị chính sách, kiểm toán và kiểm thử lỗ hổng truy cập.

> **Phạm vi thuật ngữ:** “Action grouping” ở đây là một mẫu thiết kế mô hình quyền trong ứng dụng; không có một danh sách nhóm hoặc cú pháp chuẩn chung bắt buộc cho mọi hệ thống. Mỗi sản phẩm cần định nghĩa chính xác tên nhóm, các hành động thành viên, phạm vi và ngữ nghĩa khi cấp quyền.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **action**, **permission**, **action group** và **role** trong một quyết định authorization.
2. Thiết kế nhóm hành động dựa trên nghiệp vụ, mức độ rủi ro và nguyên tắc **ít quyền nhất** (*least privilege*).
3. Giải thích ngữ nghĩa cấp quyền qua nhóm, cách xử lý nhiều nhóm, quyền trùng nhau và hành động chưa được khai báo.
4. Kết hợp nhóm hành động với quyền theo đối tượng, tenant, RBAC và ABAC trong API server.
5. Kiểm thử thay đổi cấu hình nhóm, thu hồi quyền, thao tác nhạy cảm, thao tác hàng loạt và các lỗ hổng vượt quyền.

## 2. Từ action đơn lẻ đến action group

### 2.1. Action trả lời câu hỏi “muốn làm gì?”

**Action** là thao tác nghiệp vụ mà chủ thể muốn thực hiện trên một tài nguyên. Ví dụ:

```text
document:read
document:preview
document:update
document:archive
document:export
document:share
invoice:approve
invoice:reject
member:invite
```

Một action phải có **ngữ nghĩa rõ ràng**. Chẳng hạn, `document:read` là đọc nội dung tài liệu, còn `document:export` là xuất hoặc tạo một bản sao có thể tải xuống; hai hành động có thể cần chính sách khác nhau dù cùng sử dụng dữ liệu tài liệu.

Action không đồng nghĩa với HTTP method. Một `POST /invoices/:id/approve` là hành động `invoice:approve`; `POST /reports/query` có thể chỉ đọc dữ liệu; một `GET /exports/:id/download` có thể đưa dữ liệu nhạy cảm ra ngoài hệ thống. Vì vậy, cần ánh xạ **route/operation → action nghiệp vụ** một cách tường minh.

### 2.2. Action group đặt tên cho tập hành động

Giả sử ứng dụng tài liệu định nghĩa:

| Action group | Các action thành viên | Ý định cấp quyền |
| --- | --- | --- |
| `document:view` | `document:read`, `document:preview` | Xem nội dung và bản xem trước |
| `document:edit` | `document:update`, `document:archive` | Chỉnh sửa và lưu trữ tài liệu |
| `document:distribute` | `document:export`, `document:share` | Tạo bản xuất hoặc chia sẻ tài liệu |
| `invoice:decide` | `invoice:approve`, `invoice:reject` | Ra quyết định trên hóa đơn |

Nhóm `document:view` là một **tên tập hợp**, không phải bằng chứng rằng mọi tài liệu đều được xem. Nó cũng không thể thay thế điều kiện “đúng tenant”, “tài liệu được chia sẻ” hoặc “người dùng có quyền trên bản ghi này”.

```mermaid
flowchart LR
    A[Role editor trong tenant T1] --> B[Action group document:view]
    A --> C[Action group document:edit]
    B --> D[document:read]
    B --> E[document:preview]
    C --> F[document:update]
    C --> G[document:archive]
    D --> H[Authorization với resource và context]
    E --> H
    F --> H
    G --> H
    H --> I{ALLOW hay DENY?}
```

### 2.3. Action, permission, group và role không phải cùng một thứ

| Khái niệm | Vai trò | Ví dụ |
| --- | --- | --- |
| **Action** | Hành vi đang được yêu cầu | `document:export` |
| **Permission/grant** | Quyền được cấp cho chủ thể/role trong phạm vi nào đó | Role `publisher` ở `T1` được cấp nhóm `document:distribute` |
| **Action group** | Tập các action có tên, giúp cấp/quản lý theo nhóm | `document:distribute` gồm `export`, `share` |
| **Role (RBAC)** | Tập quyền phù hợp với chức năng công việc | `viewer`, `editor`, `publisher` |
| **Policy (RBAC/ABAC)** | Quy tắc đánh giá yêu cầu cụ thể | Có nhóm phù hợp, đúng tenant, đúng tài liệu, đủ MFA |

Một role **có thể** được gán một hoặc nhiều action group, nhưng không nhất thiết phải dùng group; cũng có hệ thống gán permission trực tiếp. Việc chọn cách biểu diễn là quyết định thiết kế. **Group và role không phải là tên khác của nhau**: nhóm mô tả *những thao tác liên quan*, role mô tả *một chức năng/chủ thể công việc* được cấp những thao tác đó.

## 3. Nguyên tắc thiết kế nhóm hành động

### 3.1. Nhóm theo ý nghĩa nghiệp vụ, không chỉ theo CRUD

Tạo một nhóm `all:write` vì các endpoint đều sử dụng `POST`, `PUT`, `PATCH` hoặc `DELETE` có thể gộp các tác vụ khác mức độ nhạy cảm: sửa mô tả tài liệu, xóa vĩnh viễn, công bố ra ngoài hay chuyển tiền. Người cần sửa nội dung thường không cần khả năng xóa hoặc chia sẻ rộng.

Nên phân nhóm theo **ranh giới nghiệp vụ và độ rủi ro**:

- `document:view`: đọc và preview.
- `document:edit`: cập nhật thông tin, lưu trữ khi chính sách cho phép.
- `document:distribute`: xuất và chia sẻ, có thể cần kiểm tra MFA hoặc phân loại dữ liệu.
- `document:delete-permanently`: quyền riêng cho xóa vĩnh viễn, không tự gộp vào `document:edit`.
- `member:manage-role`: thay đổi vai trò thành viên, nên tách khỏi lời mời thông thường nếu mức rủi ro cao hơn.

Thành viên của mỗi nhóm phải được rà soát. Ngay cả ví dụ `document:distribute` cũng chỉ hợp lý khi `export` và `share` được kiểm soát và cấp cho cùng đối tượng công việc; nếu tổ chức phân biệt người được xuất với người được chia sẻ thì nên **tách hai nhóm**.

### 3.2. Đặt tên rõ domain và hành động

Ưu tiên tên dễ hiểu, ổn định, có namespace nghiệp vụ (`document`, `invoice`, `member`) thay vì `read`, `write`, `admin` chung cho toàn sản phẩm. Một nhóm như `invoice:decide` nên có danh sách thành viên cụ thể, thay vì sử dụng phép khớp tiền tố `invoice:*` và vô tình bao gồm thao tác mới `invoice:refund` được thêm sau này.

Nếu tên nhóm thay đổi, cần có kế hoạch migration grant và version policy. Không nên tái sử dụng một tên cũ cho tập action mới với ý nghĩa cấp quyền khác hẳn mà không rà soát những role đang sử dụng.

### 3.3. Mặc định từ chối hành động không biết

Khi API bổ sung `document:publish`, hành động đó không tự trở thành thành viên nhóm `document:edit` hay `document:distribute`. Hãy khai báo action mới, quyết định nhóm phù hợp sau khi đánh giá rủi ro và kiểm thử trước khi rollout.

**Deny by default**: một action không được đăng ký hoặc không nằm trong grant hợp lệ phải bị từ chối; không suy diễn quyền từ tên route, tiền tố chuỗi hoặc HTTP method.

### 3.4. Phân biệt “có một quyền” với “có tất cả quyền”

Với một action cụ thể, nếu grant từ **bất kỳ nhóm được cấp nào** có chứa action đó, chủ thể có thể vượt qua **bước kiểm tra khả năng hành động**. Các điều kiện còn lại vẫn bắt buộc đạt. Ví dụ:

```text
hasActionGrant(subject, action, tenant) =
    EXISTS group IN activeGrantedGroups(subject, tenant): action IN group.actions
```

Đây là ngữ nghĩa **hợp (union)** khi mở rộng nhiều nhóm đã cấp cho chủ thể: mỗi nhóm bổ sung các action được phép cân nhắc. Nó **không** có nghĩa “hễ một điều kiện policy cho phép thì bỏ qua mọi điều kiện khác”.

Ngược lại, thao tác tổng hợp như “xuất báo cáo rồi công bố công khai” có thể cần **cả** `report:export` **và** `report:publish`, kèm kiểm tra quyền trên từng tài nguyên. Đó là chính sách cho **một quy trình gồm nhiều hành động**, không phải một group đơn giản. Không dùng phép OR giữa các quyền khi nghiệp vụ đòi hỏi phép AND.

## 4. Phạm vi cấp quyền: tenant, object và context

Giả sử An là `editor` tại tenant `T1` và `viewer` tại tenant `T2`:

| Yêu cầu của An | Nhóm action từ role trong tenant | Kiểm tra đối tượng/ngữ cảnh | Quyết định |
| --- | --- | --- | --- |
| Đọc tài liệu chia sẻ nội bộ `T1` | `document:view` | Đúng tenant, tài liệu xem được | **ALLOW** |
| Sửa tài liệu của An tại `T1` | `document:edit` | Là chủ sở hữu, tài liệu chưa khóa | **ALLOW** |
| Sửa tài liệu của Bình tại `T1` | `document:edit` | Không phải chủ sở hữu | **DENY** |
| Sửa tài liệu của An tại `T2` | Chỉ `document:view` | Thiếu nhóm chỉnh sửa tại `T2` | **DENY** |
| Xem tài liệu thuộc `T3` | Không có membership tại `T3` | Sai tenant | **DENY** |
| Xuất tài liệu mật của An tại `T1` | Giả sử có `document:distribute` | Chính sách phân loại `restricted` cấm export | **DENY** |

Các trường `tenantId`, `ownerId`, `classification`, `locked` phải lấy từ nguồn **server tin cậy**; membership/role cần có phạm vi tenant và hiệu lực hiện tại. Client chỉ định `tenantId=T1` hoặc `ownerId=an` trong request không chứng minh rằng chủ thể được cấp quyền.

Với RBAC, action group có thể là tầng trung gian `role → groups → actions`. Với ABAC, quyết định tiếp tục xét các thuộc tính như `resource.ownerId`, `resource.tenantId`, `environment.mfaFresh` và trạng thái tài khoản. Như vậy, **có quyền hành động** là điều kiện cần trong chính sách minh họa, nhưng **chưa đủ** để được phép thao tác.

## 5. Ví dụ TypeScript: từ action group đến quyết định authorization

Ví dụ dưới đây minh họa thiết kế rõ ràng, dễ kiểm thử. Role được xác minh **theo tenant của tài nguyên**; các group có danh sách action cố định. Policy sau đó kiểm tra tài liệu cụ thể và điều kiện ngữ cảnh.

```ts
type Action =
  | "document:read"
  | "document:preview"
  | "document:update"
  | "document:archive"
  | "document:export"
  | "document:share";

type ActionGroup =
  | "document:view"
  | "document:edit"
  | "document:distribute";

type Role = "viewer" | "editor" | "publisher";

const ACTION_GROUPS: Record<ActionGroup, readonly Action[]> = {
  "document:view": ["document:read", "document:preview"],
  "document:edit": ["document:update", "document:archive"],
  "document:distribute": ["document:export", "document:share"],
};

const ROLE_GROUPS: Record<Role, readonly ActionGroup[]> = {
  viewer: ["document:view"],
  editor: ["document:view", "document:edit"],
  publisher: ["document:view", "document:distribute"],
};

type Membership = Readonly<{
  tenantId: string;
  role: Role;
  active: boolean;
}>;

type Subject = Readonly<{
  id: string;
  active: boolean;
  memberships: readonly Membership[]; // Tra từ nguồn phân quyền tin cậy
}>;

type Document = Readonly<{
  id: string;
  tenantId: string;
  ownerId: string;
  visibility: "tenant" | "private";
  classification: "standard" | "restricted";
  locked: boolean;
  archived: boolean;
}>;

type Context = Readonly<{
  mfaFresh: boolean; // Server xác minh từ phiên/IdP
}>;

type Decision =
  | { effect: "ALLOW" }
  | { effect: "DENY"; reason: string };

function authorizeDocument(
  subject: Subject | null,
  action: Action,
  resource: Document,
  context: Context,
): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });
  if (!subject || !subject.active) return deny("INVALID_SUBJECT");

  // Role của T1 không được dùng để cấp quyền trên tài nguyên T2.
  const membership = subject.memberships.find(
    item => item.active && item.tenantId === resource.tenantId,
  );
  if (!membership) return deny("NO_TENANT_MEMBERSHIP");

  // Kiểm tra khả năng hành động được cấp qua nhóm.
  const grantedGroups = ROLE_GROUPS[membership.role];
  if (!grantedGroups?.some(group => ACTION_GROUPS[group].includes(action))) {
    return deny("ACTION_NOT_GRANTED");
  }

  if (resource.archived) return deny("RESOURCE_ARCHIVED");
  const canRead = resource.visibility === "tenant" ||
    resource.ownerId === subject.id;
  if (!canRead) return deny("OBJECT_ACCESS_DENIED");

  if (action === "document:read" || action === "document:preview") {
    return { effect: "ALLOW" };
  }

  if (action === "document:update" || action === "document:archive") {
    if (resource.ownerId !== subject.id) return deny("NOT_OWNER");
    if (resource.locked) return deny("DOCUMENT_LOCKED");
    return { effect: "ALLOW" };
  }

  if (action === "document:export" || action === "document:share") {
    if (!context.mfaFresh) return deny("FRESH_MFA_REQUIRED");
    if (resource.classification === "restricted") {
      return deny("RESTRICTED_DISTRIBUTION");
    }
    // Chia sẻ còn yêu cầu sở hữu, trong khi export chỉ cần quyền đọc.
    if (action === "document:share" && resource.ownerId !== subject.id) {
      return deny("SHARE_REQUIRES_OWNER");
    }
    return { effect: "ALLOW" };
  }

  return deny("UNKNOWN_ACTION");
}
```

**Điểm quan trọng:** `ROLE_GROUPS` và `ACTION_GROUPS` chỉ quyết định chủ thể có được **cân nhắc thực hiện action** hay không. Chúng không cấp quyền đọc tài liệu riêng tư, không cho vượt tenant và không vượt qua yêu cầu MFA. Hai action cùng nhóm `document:distribute` vẫn có điều kiện khác nhau: `share` đòi hỏi chủ sở hữu, còn `export` có thể dành cho người đọc được tài liệu khi đáp ứng chính sách.

Ví dụ sử dụng:

```ts
const an: Subject = {
  id: "an",
  active: true,
  memberships: [
    { tenantId: "T1", role: "editor", active: true },
    { tenantId: "T2", role: "viewer", active: true },
  ],
};

const doc: Document = {
  id: "DOC-42",
  tenantId: "T1",
  ownerId: "an",
  visibility: "private",
  classification: "standard",
  locked: false,
  archived: false,
};

authorizeDocument(an, "document:update", doc, { mfaFresh: false });
// { effect: "ALLOW" }: editor của T1, sở hữu tài liệu, chưa khóa

authorizeDocument(an, "document:export", doc, { mfaFresh: true });
// { effect: "DENY", reason: "ACTION_NOT_GRANTED" }
// Role editor không có nhóm document:distribute.

authorizeDocument(an, "document:update", { ...doc, tenantId: "T2" },
  { mfaFresh: true });
// { effect: "DENY", reason: "ACTION_NOT_GRANTED" }
// An chỉ là viewer trong T2.
```

Mã TypeScript chỉ biểu diễn action được liệt kê trong union. Trong API thực tế, chuỗi action đến từ route, job hoặc message queue vẫn cần **được ánh xạ/validate theo allowlist ở ranh giới runtime**; type check lúc biên dịch không thay thế kiểm tra dữ liệu chạy thật.

### 5.1. Ánh xạ endpoint đến action tại server

Định nghĩa một action cố định cho từng thao tác nghiệp vụ, ví dụ:

| Endpoint | Action cần kiểm tra | Điểm chú ý |
| --- | --- | --- |
| `GET /documents/:id` | `document:read` | Quyền đọc theo đối tượng |
| `GET /documents/:id/preview` | `document:preview` | Preview cũng chứa thông tin được bảo vệ |
| `PATCH /documents/:id` | `document:update` | Owner, khóa tài liệu, kiểm soát cập nhật đồng thời |
| `POST /documents/:id/archive` | `document:archive` | Chuyển trạng thái có điều kiện |
| `POST /documents/:id/export` | `document:export` | MFA, phân loại dữ liệu, quyền trên bản xuất |
| `POST /documents/:id/share` | `document:share` | Chủ sở hữu và phạm vi chia sẻ |

Ví dụ mã giả xử lý API (middleware và repository là thành phần do ứng dụng cung cấp):

```ts
app.post("/documents/:id/export", requireAuthentication, async (req, res) => {
  const subject: Subject = req.auth.subject; // Đã xác minh phía server
  const document = await documents.findById(req.params.id);
  if (!document) return res.sendStatus(404);

  const decision = authorizeDocument(
    subject,
    "document:export", // Action cố định của endpoint
    document,
    { mfaFresh: req.auth.hasFreshVerifiedMfa },
  );
  auditAuthorizationDecision(subject, document, decision);
  if (decision.effect !== "ALLOW") return res.sendStatus(403);

  // Job tạo export tiếp tục phải giữ tenant và phạm vi dữ liệu đã được phép.
  return exportService.queueAuthorizedExport(subject, document, res);
});
```

Đây là **pseudocode kiến trúc**, chưa phải handler chạy độc lập. Phạm vi truy vấn tài nguyên nên được giới hạn bằng tenant từ principal/membership khi phù hợp. Nếu tài liệu không được phép hiện diện trong kết quả truy vấn hoặc việc tiết lộ sự tồn tại của nó là nhạy cảm, ứng dụng có thể trả `404` theo chính sách; điều này không làm thay đổi yêu cầu phải kiểm tra quyền.

Đặc biệt, API tạo export có thể sinh **derived resource** được tải ở endpoint khác. Lúc tải cần action/phạm vi tương ứng và kiểm tra quyền còn hiệu lực theo chính sách artifact; cấp quyền tạo file hôm nay không mặc nhiên cho phép tải file sau khi quyền bị thu hồi.

## 6. Nhóm hành động và quy trình có nhiều bước

### 6.1. Action group không tự đảm bảo đủ quyền cho workflow

Ví dụ một quy trình duyệt hóa đơn gồm `invoice:read`, `invoice:approve`, `payment:execute`. Việc tạo nhóm `invoice:decide` cho hai hành động `approve` và `reject` không cấp luôn `payment:execute`. Nếu workflow thực sự cần thực hiện cả ba bước, backend phải kiểm tra quyền/phân tách nhiệm vụ tương ứng **ở từng bước** và bảo vệ trạng thái giao dịch.

```mermaid
flowchart TD
    A[Người dùng yêu cầu duyệt hóa đơn] --> B{Có quyền invoice:approve?}
    B -->|Không| Z[DENY]
    B -->|Có| C{Đúng tenant, pending, không tự duyệt?}
    C -->|Không| Z
    C -->|Có| D[Thực hiện bước duyệt có điều kiện]
    D --> E[Workflow thanh toán]
    E --> F{Actor thanh toán có quyền payment:execute?}
    F -->|Không| G[Không thực hiện thanh toán]
    F -->|Có| H[Tiếp tục theo chính sách thanh toán]
```

Trong mô hình này, quyền thực thi thanh toán là một quyết định **độc lập**, có thể thuộc tài khoản dịch vụ hoặc người được ủy quyền hợp lệ. Không nên suy diễn rằng người đã duyệt tự động có khả năng chi tiền.

### 6.2. Thao tác hàng loạt cần kiểm tra từng tài nguyên

Một endpoint `POST /documents/bulk-archive` nhận nhiều ID không được bỏ qua kiểm tra đối tượng chỉ vì người gọi có nhóm `document:edit`. Với thao tác nguyên tử, có thể từ chối cả lô nếu một tài liệu không được phép; nếu nghiệp vụ cho phép thành công từng phần, phải trả kết quả cho từng ID mà không để lộ dữ liệu trái phép.

```text
1. Xác thực subject và membership theo tenant.
2. Ánh xạ thao tác bulk thành action document:archive.
3. Tải các tài nguyên trong phạm vi tenant đáng tin cậy.
4. Với MỖI tài liệu, kiểm tra action grant + owner + trạng thái.
5. Thực thi theo chính sách nguyên tử hoặc từng phần đã xác định;
   chặn race condition và ghi nhận kết quả phù hợp.
```

**Group cấp quyền hành động; nó không biến danh sách ID do client gửi thành một tập đối tượng được phép.**

## 7. Quản trị vòng đời nhóm và thay đổi chính sách

Action group là cấu hình có thể ảnh hưởng trực tiếp đến quyền của nhiều người. Thêm một action vào nhóm đang được cấp rộng rãi **có thể mở rộng quyền ngay lập tức** cho tất cả role sử dụng nhóm đó. Vì vậy:

1. **Kiểm kê:** lưu danh mục action, nhóm, role/grant sử dụng và phạm vi tenant; xác định owner của chính sách.
2. **Đánh giá thay đổi:** với action mới, xác định mức rủi ro, role hiện được cấp nhóm, dữ liệu bị ảnh hưởng và điều kiện ABAC cần thêm.
3. **Phiên bản hóa:** quản lý thay đổi nhóm/policy trong source/config có review và lịch sử; ghi `policyVersion` khi ra quyết định.
4. **Triển khai an toàn:** test trước ở môi trường kiểm thử, rollout có kiểm soát; tránh việc thêm action làm quyền mới xuất hiện ngoài dự kiến.
5. **Thu hồi và cập nhật:** khi role/group bị thay đổi, kiểm soát TTL của token/cache, cập nhật phiên membership và chiến lược invalidate kết quả quyền cũ.
6. **Từ chối mặc định:** nếu định nghĩa nhóm bị lỗi, thiếu hoặc xung đột, không giả định quyền được cấp.

Nếu hỗ trợ **nhóm lồng nhau**, phải có ngữ nghĩa mở rộng chính xác, phát hiện vòng lặp (`A → B → A`) và không để thay đổi ở nhóm con vô tình mở quyền quá rộng. Ở mô hình cơ bản, **danh sách action tường minh không lồng nhau** thường dễ review và kiểm thử hơn.

### 7.1. Quyền cho phép, quyền từ chối và ưu tiên chính sách

Trong ví dụ TypeScript, group chỉ tạo **các grant cho phép** và policy áp thêm điều kiện bắt buộc. Một số hệ thống còn hỗ trợ **explicit deny**, chẳng hạn người dùng bị chặn `document:export` dù role có nhóm `document:distribute`. Nếu dùng cả allow và deny, phải xác định rõ **thứ tự ưu tiên và cách kết hợp policy**; một cách thường dùng là explicit deny thắng allow và thiếu rule dẫn đến deny.

Không triển khai kiểu “bất kỳ group nào ALLOW thì bỏ qua rule DENY của ABAC”. Với những chính sách có điều kiện mâu thuẫn hoặc trạng thái không xác định, cần quyết định nhất quán và khả năng giải thích kết quả.

## 8. Audit và giám sát quyền qua nhóm

Khi điều tra một thao tác nhạy cảm, biết `subject.role = editor` thường chưa đủ. Hệ thống nên xác định **action cụ thể**, nhóm đã cấp quyền nền, đối tượng/tenant và policy đã xét.

```json
{
  "subjectId": "usr_lan",
  "tenantId": "T1",
  "resourceId": "DOC-42",
  "resourceType": "document",
  "action": "document:export",
  "matchedActionGroup": "document:distribute",
  "decision": "DENY",
  "reason": "RESTRICTED_DISTRIBUTION",
  "policyVersion": "documents-actions-v4"
}
```

Nếu yêu cầu bị từ chối trước khi khớp được nhóm, `matchedActionGroup` nên để trống hoặc không ghi, thay vì tạo ra thông tin không đúng. Audit cần lưu dấu vết phù hợp với mức nhạy cảm, nhưng tránh ghi token phiên, nội dung tài liệu và dữ liệu cá nhân không cần thiết; đồng thời phân quyền đọc log và giới hạn thời gian lưu trữ.

Nhật ký có thể giúp phát hiện người dùng gọi hàng loạt action nhạy cảm, cố truy cập vượt tenant, hoặc một bản deploy mới khiến tần suất `ALLOW document:export` tăng bất thường. Tuy nhiên, **audit chỉ hỗ trợ quan sát**; nó không thay thế điểm chặn quyền trong server.

## 9. Ma trận kiểm thử action grouping

Kiểm thử cần bao phủ cả **tập action trong nhóm**, **quy tắc cấp quyền** và **tài nguyên/ngữ cảnh của request**.

| Ca kiểm thử | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| Cấp đúng nhóm | Role `viewer` có `document:view`, đọc tài liệu tenant được chia sẻ | `ALLOW` |
| Không cấp nhóm sửa | `viewer` gọi `document:update` trên tài liệu của mình | `DENY` |
| Nhóm có nhiều action | `editor` gọi `document:preview` và `document:archive` trên tài liệu của mình chưa khóa | Action tương ứng được xét; `ALLOW` nếu các điều kiện đạt |
| Đổi tenant | `editor` ở `T1`, `viewer` ở `T2`, yêu cầu sửa tài liệu `T2` | `DENY` |
| Không có membership | Truy cập tài liệu tenant `T3` | `DENY` |
| Thiếu quyền cấp đối tượng | Có nhóm `document:edit` nhưng tài liệu thuộc người khác | `DENY` |
| Trạng thái ngăn thao tác | Tài liệu bị khóa, gọi `document:update` | `DENY` |
| Action phân phối nhạy cảm | `publisher` xuất tài liệu `restricted` | `DENY` |
| MFA chưa đủ | `publisher` chia sẻ tài liệu `standard` mà không có MFA mới | `DENY` |
| Đăng ký action mới | Thêm `document:publish` chưa gán vào nhóm/route policy | `DENY`, không tự thừa hưởng wildcard |
| Kiểm thử thay đổi group | Thêm `document:delete` vào một group đang dùng | Phát hiện thay đổi quyền ngoài dự kiến trong review/test |
| Thu hồi role | Chuyển `editor` thành `viewer` tại `T1` | Không được `document:update` trong các request sau khi thu hồi có hiệu lực |
| Body/header giả mạo | Client gửi `role=publisher` hay `action=document:share` | Server vẫn dùng role/route đáng tin cậy |
| Bulk operation | 10 tài liệu, một bản ghi ngoài quyền của chủ thể | Bản ghi bị cấm không được sửa; xử lý toàn bộ/partial theo policy |
| Phân phối qua đường khác | File export có endpoint download, CDN hoặc signed URL | Mọi đường truy cập đều tuân thủ chính sách liên quan |

Nên kết hợp **unit test** cho bảng nhóm/role và hàm authorization với **integration test** đi qua middleware, API, background job và storage. Kiểm thử trực tiếp endpoint thật còn phát hiện trường hợp một route quên ánh xạ action hoặc chỉ ẩn nút ở UI mà không chặn API. Sau mỗi thay đổi action/group, cần rà soát **những role hiện có sẽ được thừa hưởng hành động nào**, không chỉ test role mới.

### Bài tập tình huống

Ứng dụng đặt `document:view = {read, preview}`, `document:edit = {update, archive}`, `document:distribute = {export, share}`. Lan là `editor` ở `T1` và `viewer` ở `T2`. Tài liệu `A` do Lan sở hữu ở `T1`, đang mở; tài liệu `B` là tài liệu riêng tư của đồng nghiệp ở `T1`; tài liệu `C` do Lan sở hữu ở `T2`.

Xét bốn yêu cầu: (1) Lan cập nhật `A`; (2) Lan đọc `B`; (3) Lan xuất `A`; (4) Lan cập nhật `C`. Giả định các điều kiện môi trường đều đạt. Yêu cầu nào được phép và vì sao?

**Đáp án:** (1) **ALLOW** do có nhóm `document:edit` tại `T1` và là chủ sở hữu của `A`; (2) **DENY** dù có nhóm `document:view` vì `B` là tài liệu riêng tư của người khác; (3) **DENY** vì role `editor` trong ví dụ chưa được cấp `document:distribute`; (4) **DENY** vì tại `T2` Lan chỉ là `viewer`. Nhóm hành động quyết định quyền nền, còn object-level và tenant quyết định tính hợp lệ của yêu cầu cụ thể.

## 10. Ghi nhớ

- **Action grouping** đặt tên cho các tập action có ý nghĩa nghiệp vụ chung, giúp cấp quyền và quản lý thay đổi nhất quán hơn.
- **Action group không phải role** và không tự cấp quyền đối với mọi tài nguyên; authorization vẫn xét chủ thể, action, resource, context, chính sách cấp đối tượng và tenant.
- Các nhóm nên **tường minh, ổn định, theo nguyên tắc ít quyền nhất**. Không tự gộp action mới bằng wildcard hoặc theo HTTP method.
- Nhiều nhóm grant thường được mở rộng theo **hợp các action được cấp**; điều kiện ABAC, explicit deny và workflow nhiều bước phải được đánh giá riêng, theo quy tắc kết hợp rõ ràng.
- **Server** phải ánh xạ từng endpoint/job sang action cụ thể, kiểm tra quyền tại điểm thực thi và bảo vệ bulk operation, export và derived resource.
- Kiểm thử và audit phải thể hiện **action cụ thể, nhóm đã cấp, tenant, resource, policy version**; mọi thay đổi nhóm có thể ảnh hưởng đồng thời nhiều role nên phải được review và xác minh.
