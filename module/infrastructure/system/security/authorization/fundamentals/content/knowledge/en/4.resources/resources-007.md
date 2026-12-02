# Resource relationship — Quan hệ giữa các tài nguyên trong phân quyền

Trong học phần **SECURITY_AUTHORIZATION_FUNDAMENTALS**, quyết định phân quyền thường được biểu diễn qua bộ bốn **subject – action – resource – context**. Khi tài nguyên đứng độc lập, việc kiểm tra quyền có thể khá đơn giản. Nhưng hệ thống thực tế thường có **tài nguyên liên kết với tài nguyên khác**: tài liệu thuộc thư mục, thư mục thuộc dự án, dự án thuộc tenant; hóa đơn thuộc đơn hàng; một báo cáo tổng hợp dữ liệu từ nhiều nguồn.

Những liên kết này được gọi là **resource relationships** (quan hệ giữa các tài nguyên). Hiểu và kiểm tra đúng các quan hệ là điều kiện thiết yếu để triển khai quyền theo từng đối tượng, RBAC có phạm vi, ABAC, Relationship-Based Access Control (ReBAC) và kiểm soát truy cập đa tenant. Một sai sót trong kiểm tra quan hệ có thể biến yêu cầu hợp lệ đối với tài nguyên A thành quyền truy cập trái phép tài nguyên B.

## 1. Resource relationship là gì?

**Resource relationship** là một liên kết có kiểu và ý nghĩa xác định giữa hai hoặc nhiều tài nguyên. Ví dụ:

- Tài liệu `doc_17` **nằm trong** thư mục `folder_7`.
- Thư mục `folder_7` **thuộc** dự án `project_3`.
- Dự án `project_3` **thuộc** tenant `org_a`.
- Hóa đơn `invoice_8` **phát sinh từ** đơn hàng `order_12`.
- Bảng điều khiển `dashboard_5` **tham chiếu** nguồn dữ liệu `dataset_2`.

Một quan hệ thường được mô hình hóa bằng bộ dữ liệu:

```text
(sourceResource, relation, targetResource)

(document:doc_17, parent, folder:folder_7)
(folder:folder_7, project, project:project_3)
(project:project_3, tenant, tenant:org_a)
```

Từng quan hệ nói lên **một sự thật về cấu trúc tài nguyên**, nhưng không tự nói rằng chủ thể được đọc, sửa, xóa hoặc chia sẻ tài nguyên. **Chính sách phân quyền** mới quyết định quan hệ nào được sử dụng để suy ra quyền và với hành động nào.

Ví dụ: tài liệu có quan hệ `parent` với thư mục không có nghĩa là mọi người được đọc thư mục đều có quyền đọc tài liệu mật. Hệ thống phải quy định rõ tài liệu nào kế thừa quyền, quan hệ có được tin cậy hay không và các điều kiện ngoại lệ.

## 2. Những loại quan hệ tài nguyên thường gặp

| Quan hệ | Minh họa | Ý nghĩa nghiệp vụ | Lưu ý về phân quyền |
| --- | --- | --- | --- |
| **Sở hữu theo cấu trúc** (`belongs_to`, `tenant`) | Dự án thuộc tenant | Phạm vi quản trị và cô lập dữ liệu | Không dùng role tenant A cho tài nguyên tenant B |
| **Cha – con** (`parent`, `contains`) | Thư mục chứa tài liệu | Hình thành cây phân cấp | Quyền kế thừa chỉ tồn tại nếu policy định nghĩa |
| **Tham chiếu** (`references`, `linked_to`) | Báo cáo dùng dataset | Phụ thuộc dữ liệu hoặc liên kết nghiệp vụ | Quyền xem báo cáo không mặc nhiên cấp quyền xem dataset nguồn |
| **Nguồn gốc** (`derived_from`) | Hóa đơn phát sinh từ đơn hàng | Liên kết quy trình, kiểm tra tính nhất quán | Cần xem quyền thao tác trên cả hai nếu nghiệp vụ yêu cầu |
| **Thành phần** (`part_of`) | Dòng chi tiết thuộc hóa đơn | Đối tượng con có vòng đời gắn đối tượng cha | Phải xác minh ID đối tượng con thực sự thuộc cha được yêu cầu |
| **Liên kết chia sẻ** (`shared_with`) | Tài liệu chia sẻ cho dự án khác | Quyền truy cập qua cơ chế được phép | Phải có quy trình chia sẻ xuyên phạm vi được phê duyệt |

Nên dùng **tên quan hệ rõ ý nghĩa** thay vì một thuộc tính chung như `relatedId`, bởi hai loại liên kết có thể dẫn đến hai chính sách hoàn toàn khác nhau. Quan hệ `references` thường chỉ biểu đạt phụ thuộc; quan hệ `parent` có thể phục vụ suy diễn quyền trong phạm vi được kiểm soát.

### Quan hệ resource–resource và subject–resource

Trong hệ thống phân quyền theo quan hệ (**ReBAC**), hai nhóm liên kết cần được phân biệt:

1. **Resource–resource:** `doc_17 parent folder_7`, `folder_7 project project_3`. Những liên kết này xác định cấu trúc hoặc phạm vi của tài nguyên.
2. **Subject–resource:** `usr_42 owner doc_17`, `usr_51 viewer folder_7`, `group_finance editor project_3`. Những liên kết này biểu đạt vị trí của chủ thể đối với tài nguyên.

Khi ghép các liên kết bằng **quy tắc policy**, hệ thống có thể suy ra quyền trên một đối tượng. Tuy vậy, việc có một đường đi trong đồ thị **không đủ** để kết luận được phép; chỉ các đường đi và phép suy diễn mà policy công nhận mới có hiệu lực.

## 3. Mô hình quan hệ dưới dạng cây và đồ thị

Giả sử ứng dụng quản lý tài liệu có cấu trúc:

```mermaid
flowchart TD
    T[Tenant org_a] --> P[Project project_3]
    P --> F[Folder folder_7]
    F --> D1[Document doc_17 - internal]
    F --> D2[Document doc_18 - restricted]
    U[User usr_51] -->|viewer tại folder_7| F
    O[User usr_42] -->|owner của doc_18| D2
```

Đồ thị thể hiện rằng cả hai tài liệu thuộc cùng một nhánh tài nguyên. Nếu policy cho phép người xem thư mục kế thừa quyền đọc tài liệu thông thường, `usr_51` có thể đọc `doc_17`. Nhưng nếu tài liệu `restricted` **không** kế thừa quyền xem từ thư mục, `usr_51` không thể đọc `doc_18` chỉ bằng quan hệ `viewer` trên `folder_7`.

Đối với dữ liệu cây, một đối tượng có thể có một cha trực tiếp. Trong dữ liệu đồ thị, tài nguyên có thể liên quan tới nhiều cha hoặc nhiều tập hợp. Khi có **nhiều đường liên kết**, policy phải quy định rõ quyền được hợp nhất theo cách nào, có cho phép nhiều cha không, xử lý quan hệ vòng lặp ra sao và liệu một liên kết yếu có thể vô tình mở rộng quyền không.

### Đừng nhầm sự tồn tại của quan hệ với quyền kế thừa

Ví dụ `dataset_2` thuộc tenant A, còn `dashboard_5` của tenant B tham chiếu kết quả tổng hợp đã được xuất bản từ dataset đó. Điều này **không có nghĩa** thành viên tenant B được gọi API đọc trực tiếp `dataset_2`. Quyền xem dashboard có thể chỉ áp dụng cho **dữ liệu đã được phép xuất bản**. Nếu policy muốn hỗ trợ chia sẻ nguồn gốc, phải có một quy trình được định nghĩa và kiểm tra rõ ràng.

## 4. Quan hệ ảnh hưởng đến RBAC, ABAC và ReBAC thế nào?

### RBAC: vai trò phải được gán đúng phạm vi tài nguyên

Trong RBAC, subject được gán role như `project_viewer`, `editor`, `tenant_admin`. Nếu role có phạm vi dự án, hệ thống phải tìm ra tài nguyên có thuộc dự án đó không:

```text
allow read(document) when
    principal has role project_viewer at project_3
    AND document.parent.projectId == project_3
    AND document.tenantId == project_3.tenantId
```

Role `project_viewer` tại `project_3` không tự động có quyền trên dự án khác. Một role ở cấp tenant có thể áp dụng cho nhiều tài nguyên con **nếu policy chủ động định nghĩa phạm vi đó**.

### ABAC: quan hệ là nguồn thuộc tính tài nguyên

Trong ABAC, quan hệ có thể xác định thuộc tính dùng để so sánh:

```text
allow document:read when
    subject.tenantMembership(resource.tenantId).active
    AND resource.projectId is in subject.allowedProjectIds
    AND resource.classification <= subject.clearance
```

Nếu `projectId` được xác định qua thư mục cha, server phải đảm bảo liên kết thực sự tồn tại và thuộc tính không bị client sửa. Giá trị `tenantId` trong query parameter chỉ thể hiện tài nguyên **được yêu cầu**; không chứng minh quan hệ hay quyền.

### ReBAC: quyền từ đường quan hệ đã được policy chấp nhận

Trong ReBAC, chính sách có thể định nghĩa quan hệ `viewer`, `editor`, `owner` và cách suy diễn quyền từ tài nguyên cha. Một dạng biểu diễn khái niệm:

```text
document.can_read = document.owner
                  OR document.direct_viewer
                  OR (document.inherit_read AND document.parent.can_read)

folder.can_read   = folder.direct_viewer
                  OR folder.direct_editor
```

Đây là **giả mã**, không phải cú pháp một engine cụ thể. Quan hệ `document.parent` chỉ tạo quyền kế thừa khi tài liệu bật `inherit_read` và policy thừa nhận nhánh đó. Hệ thống vẫn cần kiểm tra phạm vi tenant, trạng thái chia sẻ và các điều kiện bắt buộc khác tại PEP.

ReBAC có thể triển khai bằng bảng quan hệ trong cơ sở dữ liệu, bằng một engine quan hệ chuyên dụng hoặc qua code policy. Lựa chọn công cụ không thay thế nhiệm vụ xác định **ngữ nghĩa từng cạnh và đường đi được phép**.

## 5. Kế thừa quyền từ tài nguyên cha: khi nào an toàn?

Các hệ thống lưu trữ tệp thường cho phép thư mục cấp một phần quyền cho tài liệu con. Nhưng cách kế thừa cần có **quy tắc được mô tả tường minh**:

| Tình huống | Quy tắc minh họa | Kết quả |
| --- | --- | --- |
| Tài liệu `internal` có `inheritRead = true` | Người có `viewer` ở thư mục cha được đọc | Cho phép nếu mọi điều kiện khác hợp lệ |
| Tài liệu `restricted` có `inheritRead = false` | Chỉ `owner` hoặc `direct_viewer` được đọc | Không suy ra quyền chỉ vì xem được thư mục |
| Người có quyền `folder:read` | Quyền xem **metadata của thư mục** | Không nhất thiết có quyền xem từng tài liệu con |
| Người có quyền `folder:manage` | Quản lý thư mục | Có được thay ACL của tài liệu con hay không phải do policy riêng quyết định |
| Tài liệu được chuyển sang thư mục khác | Quan hệ cha thay đổi | Phải đánh giá lại quyền kế thừa và ranh giới tenant |

Nếu ứng dụng hỗ trợ **explicit deny**, phải định nghĩa độ ưu tiên giữa `deny` và `allow` khi quyền được kết hợp từ nhiều cấp. Ví dụ một tài liệu có `deny` trực tiếp đối với nhóm nhạy cảm thì policy có thể yêu cầu deny thắng quyền đọc kế thừa, nhưng không nên tự động giả định mọi hệ thống áp dụng cùng một thuật toán.

Với tài nguyên có nhiều cha, các quyết định như **allow nếu bất kỳ cha nào cho phép**, **deny nếu bất kỳ cha nào từ chối**, hoặc **phải có quyền tại tất cả các cha** tạo ra mức bảo mật rất khác nhau. Quy tắc gộp quyền phải nằm trong chính sách được kiểm soát và được kiểm thử bằng ca nhiều cha.

## 6. Kiểm tra ranh giới tenant qua chuỗi quan hệ

Trong ứng dụng SaaS nhiều tenant, resource relationship thường xác định tenant sở hữu tài nguyên. Ví dụ:

```text
doc_17 --parent--> folder_7 --project--> project_3 --tenant--> org_a
```

Server phải bảo đảm liên kết **liên tục và nhất quán**. Những điều kiện cần kiểm tra có thể gồm:

- `document.folderId === folder.id`.
- `folder.projectId === project.id`.
- `document.tenantId`, `folder.tenantId` và `project.tenantId` đồng nhất (nếu hệ thống lưu trữ các trường này).
- Subject có membership hoặc quan hệ cấp quyền còn hiệu lực trong **tenant thực sự** sở hữu tài nguyên.
- Không có thao tác chỉnh quan hệ/parent để chuyển tài nguyên sang tenant khác trái chính sách.

Tại sao cần đối chiếu nhiều trường? Vì quan hệ có thể bị ghi sai do lỗi ứng dụng, dữ liệu cũ hoặc tác nhân cố tình thay `folderId`/`projectId`. Nếu policy chỉ kiểm tra một tenant ID từ request, khả năng đọc hoặc cập nhật sai đối tượng sẽ tăng lên.

Với liên kết chia sẻ xuyên tenant đã được thiết kế chủ động, hãy sử dụng một **cơ chế chia sẻ rõ ràng** có chủ thể cấp quyền, phạm vi, đối tượng nhận, thời hạn và khả năng thu hồi. Không coi một cạnh `linked_to` bất kỳ là bằng chứng chia sẻ dữ liệu.

## 7. Ví dụ TypeScript: kiểm tra quan hệ folder – document – project

Giả sử một API hỗ trợ `document:read`. Chính sách nghiệp vụ minh họa:

1. Chủ thể là user đã xác thực và có membership đang hoạt động tại tenant của tài liệu.
2. Tài liệu phải thuộc thư mục và dự án có quan hệ **hợp lệ, cùng tenant**.
3. `owner` hoặc người được thêm vào danh sách `directReaderIds` của tài liệu có thể đọc tài liệu.
4. Với tài liệu `internal` được bật `inheritRead`, người có quan hệ `viewer` tại thư mục cha được đọc kế thừa.
5. Với tài liệu `restricted`, ví dụ này **không cho phép kế thừa từ thư mục** dù `inheritRead` bị đặt sai; phải có quyền trực tiếp.
6. Không thỏa bất kỳ điều kiện nào thì mặc định từ chối. Quy tắc trên là **giả định của ví dụ**, không phải quyền mặc định của mọi sản phẩm.

```ts
type UserSubject = {
  id: string;
  activeTenantIds: readonly string[]; // nạp từ server, sau xác thực
};

type Project = {
  id: string;
  tenantId: string;
};

type Folder = {
  id: string;
  projectId: string;
  tenantId: string;
  viewerIds: readonly string[]; // nguồn ACL tin cậy
};

type Document = {
  id: string;
  folderId: string;
  tenantId: string;
  classification: "internal" | "restricted";
  inheritRead: boolean;
  ownerId: string;
  directReaderIds: readonly string[];
};

type Decision =
  | { allow: true; reason: "OWNER" | "DIRECT_READER" | "INHERITED_FOLDER" }
  | {
      allow: false;
      reason:
        | "BROKEN_RELATIONSHIP"
        | "NO_TENANT_MEMBERSHIP"
        | "NO_READ_PERMISSION";
    };

function canReadDocument(
  subject: UserSubject,
  document: Document,
  folder: Folder,
  project: Project
): Decision {
  // Xác minh chuỗi liên kết trên dữ liệu do server tải.
  if (
    document.folderId !== folder.id ||
    folder.projectId !== project.id ||
    document.tenantId !== folder.tenantId ||
    folder.tenantId !== project.tenantId
  ) {
    return { allow: false, reason: "BROKEN_RELATIONSHIP" };
  }

  if (!subject.activeTenantIds.includes(project.tenantId)) {
    return { allow: false, reason: "NO_TENANT_MEMBERSHIP" };
  }

  if (document.ownerId === subject.id) {
    return { allow: true, reason: "OWNER" };
  }
  if (document.directReaderIds.includes(subject.id)) {
    return { allow: true, reason: "DIRECT_READER" };
  }

  // Chỉ tài liệu internal được bật kế thừa mới dùng quyền của folder.
  if (
    document.classification === "internal" &&
    document.inheritRead &&
    folder.viewerIds.includes(subject.id)
  ) {
    return { allow: true, reason: "INHERITED_FOLDER" };
  }

  return { allow: false, reason: "NO_READ_PERMISSION" };
}
```

Ví dụ dùng ACL là mảng ID để dễ thấy đường kiểm tra. Trong hệ thống thật, quan hệ có thể được lưu tại bảng riêng hoặc dịch vụ quyền, hỗ trợ nhóm, ủy quyền, role theo phạm vi và kiểm tra thời hạn. Tài liệu cũng có thể có thêm trạng thái như `deleted`, `suspended`, `archived`; policy sản xuất phải xử lý các trạng thái đó khi chúng ảnh hưởng quyền truy cập.

### Từ policy đến endpoint ở server

Giả mã luồng `GET /documents/:documentId`:

```ts
const subject = await requireAuthenticatedSubject(request);
if (!subject) return reply.status(401).send({ error: "UNAUTHENTICATED" });

const document = await db.documents.findById(request.params.documentId);
if (!document) return reply.status(404).send({ error: "NOT_FOUND" });

const folder = await db.folders.findById(document.folderId);
const project = folder ? await db.projects.findById(folder.projectId) : null;
if (!folder || !project) {
  await recordInvalidResourceRelationship(document.id);
  return reply.status(403).send({ error: "ACCESS_DENIED" });
}

const decision = canReadDocument(subject, document, folder, project);
await auditAuthorization({
  subjectId: subject.id,
  action: "document:read",
  documentId: document.id,
  decision: decision.allow ? "Permit" : "Deny",
  reason: decision.reason,
});

if (!decision.allow) {
  return reply.status(403).send({ error: "ACCESS_DENIED" });
}

return reply.status(200).send({ document: projectPublicDocument(document) });
```

Các hàm `requireAuthenticatedSubject`, `db.*`, `recordInvalidResourceRelationship`, `auditAuthorization` và `projectPublicDocument` là **điểm tích hợp minh họa**, không phải hàm có sẵn. API thực tế nên có chiến lược phản hồi `403`/`404` nhất quán để tránh làm lộ tài nguyên hoặc tenant khác. Đặc biệt, không trả chi tiết tài nguyên hay quan hệ cho client **trước khi** quyết định cấp quyền hoàn tất.

Nếu thao tác **thay đổi dữ liệu** (di chuyển tài liệu, thay ACL, cập nhật tài nguyên con), phải tránh lỗi *time-of-check to time-of-use* (TOCTOU): quan hệ có thể thay đổi sau lúc đánh giá quyền nhưng trước lúc ghi. Hãy dùng giao dịch, điều kiện cập nhật có kiểm tra version/tenant hoặc cơ chế nhất quán phù hợp để bảo vệ bước thực thi.

## 8. Những thay đổi quan hệ cần xem là thao tác nhạy cảm

Resource relationship không chỉ được **đọc** trong lúc xét quyền; nhiều API còn cho phép **sửa liên kết**. Đây thường là vị trí phát sinh lỗ hổng truy cập:

| Thao tác | Nguy cơ | Kiểm tra cần thiết |
| --- | --- | --- |
| Chuyển tài liệu sang thư mục mới | Nhận quyền kế thừa ngoài dự kiến; vượt tenant | Quyền di chuyển, quyền vào thư mục đích, quy tắc tenant, tính nhất quán sau di chuyển |
| Thêm quan hệ viewer/editor | Tự cấp quyền hoặc mở rộng quyền qua nhóm | Ai được chia sẻ, cấp quyền gì, cho ai, ở phạm vi nào |
| Sửa `tenantId` hoặc `projectId` | Tài nguyên bị gán sai tenant, truy cập chéo | Chặn sửa trực tiếp nếu không có workflow chuyển tenant được phép |
| Liên kết báo cáo với dataset khác | Dò hoặc sử dụng dataset ngoài phạm vi | Kiểm tra quyền đọc nguồn và quyền cấu hình đối tượng đích |
| Xóa thư mục cha | Tài nguyên con mồ côi, quyền kế thừa không rõ | Chính sách cascade/reparent và vô hiệu hóa quyền kế thừa khi không xác định được cha |
| Chia sẻ tài nguyên ra ngoài tenant | Rò rỉ metadata hoặc dữ liệu | Cơ chế cấp quyền rõ ràng, kiểm tra người cấp và người nhận, audit và thu hồi |

Đặc biệt với **reparenting** (đổi cha), cần có câu trả lời rõ: ACL trực tiếp của đối tượng có được giữ lại không? Quyền kế thừa từ cha cũ bị thu hồi khi nào? Tài liệu mật có được chuyển vào thư mục công khai không? Chính sách phải kiểm tra cả **trạng thái trước và sau** của quan hệ.

## 9. Bảo đảm tính nhất quán và hiệu năng của đồ thị quan hệ

Đồ thị quyền có thể rất lớn. Việc đánh giá quyền bằng chuỗi quan hệ cần cân bằng tính đúng đắn và hiệu năng:

- **Ràng buộc dữ liệu:** Sử dụng khóa ngoại, chỉ mục, unique constraint hoặc kiểm tra miền dữ liệu để ngăn cạnh trỏ đến tài nguyên không tồn tại; thiết kế kiểm tra tenant tại bước ghi liên kết.
- **Tránh chu trình:** Nếu policy kỳ vọng cấu trúc cây, không cho phép `folder_A parent folder_B` đồng thời `folder_B parent folder_A`. Nếu có phép duyệt đồ thị, cần tập visited, giới hạn độ sâu và xử lý chu trình để tránh lặp vô hạn.
- **Quản lý nhiều cha:** Nếu tài nguyên có nhiều đường kế thừa, phải định nghĩa kết hợp kết quả. Không dùng thuật toán “gặp allow đầu tiên” khi policy yêu cầu xử lý deny ưu tiên.
- **Cache có quy tắc thu hồi:** Quyết định `Permit` hoặc kết quả duyệt tổ tiên có thể lỗi thời sau khi di chuyển resource, đổi membership hoặc thu hồi chia sẻ. Cache cần khóa đúng principal, action, resource, context và thời gian/phiên bản liên quan, với cơ chế vô hiệu hóa phù hợp.
- **Quan sát được:** Ghi mã lý do, policy version, các ID quan hệ đã xét khi cần và khi an toàn. Không ghi nội dung tài liệu hoặc token vào log chỉ để giải thích quyền.
- **Mặc định từ chối:** Quan hệ bị thiếu, mâu thuẫn, không tải được hoặc không rõ quyền nên được xử lý an toàn; không suy diễn “cha không tồn tại thì ai cũng có thể đọc”.

Với kiến trúc phân quyền tập trung, **PIP (Policy Information Point)** có thể cung cấp thông tin quan hệ từ kho dữ liệu; **PDP (Policy Decision Point)** áp dụng chính sách; **PEP (Policy Enforcement Point)** tại API thực thi kết quả. **PAP (Policy Administration Point)** quản lý thay đổi chính sách. Việc tách thành phần không làm giảm trách nhiệm kiểm chứng nguồn gốc dữ liệu quan hệ và xử lý thay đổi theo chính sách.

## 10. Lỗ hổng phổ biến liên quan đến resource relationship

### 10.1. Broken Object Level Authorization (BOLA/IDOR)

API trả chi tiết tài liệu chỉ bằng `GET /documents/{id}`, dựa vào xác thực mà không kiểm tra resource thuộc tenant/dự án/chủ sở hữu nào. Kẻ tấn công đoán hoặc thay `id` để truy cập tài liệu của người khác. **Giải pháp:** đánh giá quyền với **chính resource được tải**, bao gồm quan hệ cha và tenant.

### 10.2. Giả mạo quan hệ cha

API nhận `documentId` và `folderId` từ request, chỉ kiểm tra người dùng có quyền tại `folderId` do họ tự khai, rồi đọc `documentId` bất kỳ. Người gọi có thể ghép tài liệu của tenant B với folder được phép ở tenant A. **Giải pháp:** nạp `folderId` thật từ document trong DB và xác minh `document.folderId === folder.id`.

### 10.3. Kế thừa quyền quá rộng

Quy tắc “xem được folder thì xem được mọi con” làm lộ tài liệu có phân loại cao hoặc ngoại lệ chia sẻ. **Giải pháp:** mô hình `inheritRead`, phân loại tài liệu, explicit deny và policy về quyền kế thừa; kiểm thử từng trường hợp.

### 10.4. Rò rỉ dữ liệu qua quan hệ tham chiếu

Ứng dụng cho phép xem một dashboard công khai và vô tình trả cả ID, tên, đường dẫn hoặc nội dung dataset riêng tư được tham chiếu. **Giải pháp:** xác định dữ liệu xuất bản nào có thể lộ; kiểm tra quyền trên tài nguyên nguồn nếu API thực sự truy xuất nguồn.

### 10.5. Quyền cũ sau khi chuyển đối tượng

Một tài liệu được di chuyển khỏi thư mục A nhưng quyền đọc suy ra từ A vẫn tồn tại trong cache. **Giải pháp:** vô hiệu hóa quyền kế thừa cũ và cache quyết định theo các sự kiện thay đổi quan hệ, có nhất quán phù hợp độ nhạy dữ liệu.

## 11. Ma trận kiểm thử quan hệ tài nguyên

Thử nghiệm cần kết hợp các trường hợp được phép, bị từ chối và **biến đổi quan hệ**:

| Kịch bản | Kỳ vọng |
| --- | --- |
| Chủ thể là owner của tài liệu thuộc tenant mình, chuỗi quan hệ hợp lệ | `Permit` với thao tác đọc theo policy ví dụ |
| `viewer` ở folder, tài liệu `internal` bật kế thừa | `Permit` nếu membership tenant còn hiệu lực |
| `viewer` ở folder, tài liệu `internal` tắt kế thừa | `Deny` nếu không có quyền trực tiếp |
| `viewer` ở folder, tài liệu `restricted` | `Deny` nếu không có quyền trực tiếp |
| `directReader` của tài liệu `restricted`, cùng tenant | `Permit` theo ví dụ, không cần kế thừa |
| Chủ thể có quyền tại tenant A yêu cầu tài liệu tenant B | `Deny`, không rò rỉ metadata tenant B |
| Gửi `folderId` giả mạo từ request | Server chỉ dùng quan hệ thật từ DB, không cấp quyền theo ID giả |
| Tài liệu trỏ đến folder không tồn tại | Từ chối, ghi nhận bất thường dữ liệu phía server |
| Folder trỏ đến project khác tenant | Từ chối do quan hệ không nhất quán |
| Chuyển tài liệu từ folder A sang B | Quyền kế thừa từ A hết hiệu lực theo chính sách; đánh giá lại theo B |
| Tạo vòng lặp hoặc chuỗi cha quá sâu | Bộ duyệt không lặp vô hạn; không cấp quyền khi đánh giá không chắc chắn |
| Thu hồi membership/ACL sau khi có `Permit` được cache | Yêu cầu mới không tiếp tục dùng quyền cũ quá thời gian/điều kiện thu hồi đã thiết kế |
| Liên kết dashboard với dataset riêng tư khác tenant | Không tự cấp quyền đọc trực tiếp dataset |
| Thao tác cập nhật dữ liệu khi quan hệ thay đổi đồng thời | Có kiểm tra nhất quán, không ghi dựa trên quan hệ đã lỗi thời |

Một kỹ thuật kiểm thử quan trọng là **giữ nguyên subject và action, chỉ thay ID resource hoặc một cạnh quan hệ**. Ví dụ thay `doc_17` bằng một tài liệu khác cùng thư mục, khác thư mục, khác dự án hoặc khác tenant. Nếu API chỉ kiểm tra role chung hay chỉ tin đường dẫn do client khai, các ca này thường bộc lộ lỗ hổng.

### Câu hỏi tự đánh giá

**Câu 1.** `usr_51` có quyền xem thư mục `folder_7`, trong đó chứa tài liệu `restricted` không cho kế thừa. `usr_51` có được đọc tài liệu không?

**Trả lời:** Không, trừ khi người này có một quan hệ cấp quyền trực tiếp hoặc một nhánh chính sách khác cho phép. Quyền xem thư mục không tự vượt qua giới hạn phân loại của tài liệu.

**Câu 2.** Client truyền `folderId` thuộc tenant A và `documentId` thuộc tenant B. Nếu user có role editor tại A thì được phép đọc tài liệu ở B không?

**Trả lời:** Không. Server phải tải quan hệ thực tế từ tài liệu, đối chiếu tenant của toàn chuỗi và đánh giá quyền của user trong tenant của chính tài liệu.

**Câu 3.** Dashboard công khai liên kết đến dataset riêng tư. Người xem dashboard có mặc định được xem trực tiếp dataset không?

**Trả lời:** Không. Quan hệ tham chiếu mô tả nguồn dữ liệu, không tự cấp quyền đọc tài nguyên nguồn. API truy cập dataset cần một quyết định phân quyền riêng hoặc cơ chế chia sẻ được phê duyệt.

**Câu 4.** Tài liệu được chuyển từ folder có ACL rộng sang folder hạn chế nhưng cache quyền chưa cập nhật. Điều gì phải được xem xét?

**Trả lời:** Phải đánh giá thời điểm thu hồi kế thừa từ cha cũ, tính nhất quán của đổi cha và việc vô hiệu hóa cache/decision đã tính. Với thao tác nhạy cảm, cần kiểm soát khoảng thời gian mà quyền lỗi thời có thể còn được chấp nhận.

## 12. Nguyên tắc ghi nhớ

**Resource relationship mô tả mối liên hệ giữa các tài nguyên; quyền truy cập xuất hiện khi chính sách áp dụng ý nghĩa bảo mật cho những quan hệ đó.** Đừng đồng nhất `parent`, `references`, `belongs_to` hay `shared_with` với quyền đọc hoặc sửa nếu chưa có policy rõ ràng.

Trong hệ thống phân quyền an toàn, cần kiểm tra chuỗi quan hệ bằng dữ liệu **do server quản lý**, ràng buộc quyền vào **tenant và đối tượng thực tế**, xác định quy tắc kế thừa và ưu tiên deny, đồng thời bảo vệ thao tác thay đổi quan hệ khỏi leo thang quyền. Hãy mặc định từ chối khi quan hệ thiếu hoặc mâu thuẫn; kiểm toán các quyết định và kiểm thử những tình huống thay ID tài nguyên, chuyển cha, thu hồi quyền và truy cập chéo tenant.
