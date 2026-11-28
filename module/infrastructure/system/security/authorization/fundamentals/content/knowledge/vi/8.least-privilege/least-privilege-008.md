# Least privilege theo action — Chỉ cấp quyền cho thao tác thực sự cần thiết

> **Chương:** Least privilege  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS`  
> **Chủ đề:** Áp dụng **nguyên tắc quyền tối thiểu (Principle of Least Privilege)** ở cấp **action**: mỗi chủ thể chỉ được thực hiện đúng thao tác nghiệp vụ cần cho công việc, trên đúng tài nguyên, trong đúng phạm vi và điều kiện.

Một nhân viên chỉ cần sửa nội dung tài liệu của mình không nên mặc nhiên có quyền **xóa tài liệu**, **đổi chủ sở hữu**, **chia sẻ công khai** hoặc **xuất dữ liệu hàng loạt**. Những thao tác đó có độ nhạy và hệ quả khác nhau. Nếu hệ thống gom tất cả thành một quyền `document.manage`, việc cấp quyền để “sửa một tiêu đề” có thể vô tình mở thêm nhiều khả năng nguy hiểm.

**Least privilege theo action** là cách thiết kế và thực thi quyền dựa trên **từng hành động nghiệp vụ cụ thể**. Nó đi cùng các chiều khác của authorization: **subject** (ai yêu cầu), **resource** (đối tượng nào), **context** (điều kiện gì) và **decision** (cho phép hay từ chối). Việc chia nhỏ action không tự bảo đảm an toàn; hệ thống còn phải áp dụng đúng quyền tại server, kiểm tra tenant và đối tượng cụ thể, quản lý chính sách, audit và kiểm thử những đường truy cập có thể vượt quyền.

Sau bài học, người học có thể:

- Giải thích vì sao cấp quyền theo action giúp giảm rủi ro từ quyền quá rộng.
- Tách một tính năng thành những action có **ngữ nghĩa nghiệp vụ và mức rủi ro riêng**.
- Thiết kế ma trận role–action kết hợp RBAC, ABAC, quyền đối tượng và tenant scope.
- Triển khai kiểm tra quyền ở server cho **đúng action**, tránh suy luận quyền từ HTTP method, từ UI hoặc từ một action khác.
- Kiểm thử tình huống leo thang quyền theo chức năng, truy cập trái phép theo đối tượng, cấp quyền tạm thời và quyền bị thu hồi.

## 1. Least privilege ở cấp action nghĩa là gì?

Nguyên tắc quyền tối thiểu nói rằng chủ thể chỉ nên có **những quyền cần thiết để thực hiện nhiệm vụ được giao**, trong thời gian và phạm vi cần thiết. Khi áp dụng ở cấp action, ta hỏi:

> **Chủ thể này có thực sự cần thực hiện hành động cụ thể này hay không, đối với loại tài nguyên và đối tượng nào?**

Ví dụ trong ứng dụng quản lý tài liệu:

| Nhiệm vụ | Action tối thiểu có thể cần | Quyền không tự động cần |
|---|---|---|
| Xem danh mục tài liệu được chia sẻ | `document.list`, `document.readSummary` | `document.readContent`, `document.export` |
| Đọc nội dung một tài liệu | `document.readContent` | `document.updateContent`, `document.delete` |
| Đổi tiêu đề tài liệu mình đang soạn | `document.updateTitle` | `document.updatePermissions`, `document.publish` |
| Chỉnh sửa nội dung bản nháp của mình | `document.updateContent` | `document.approve`, `document.share` |
| Duyệt bản đã trình ký | `document.approve` theo phân công | `document.updateContent`, `document.delete` |
| Tải một tệp được phép xem | `attachment.download` hoặc `document.download` | `document.exportBulk` |
| Xuất báo cáo dữ liệu | `report.export` có phạm vi dữ liệu rõ ràng | `document.delete` hoặc quyền xem mọi trường nhạy cảm |
| Quản lý thành viên tenant | `membership.invite` hoặc `membership.changeRole` | `document.readPrivate` trên mọi tài liệu |

**Quyền tối thiểu không đồng nghĩa mọi tổ chức phải tạo hàng trăm action.** Chia nhỏ khi có khác biệt thực chất về độ nhạy, hậu quả, đối tượng, trách nhiệm phê duyệt hoặc mức kiểm toán. Hệ thống càng phức tạp càng cần quy ước đặt tên và quản lý chính sách nhất quán để không tạo “rừng quyền” khó hiểu.

### Các chiều của quyền tối thiểu

| Chiều | Câu hỏi | Ví dụ |
|---|---|---|
| **Action** | Được làm thao tác nào? | Chỉ `document.updateTitle` |
| **Resource** | Trên tài nguyên nào? | Chỉ `doc-42` thuộc dự án được giao |
| **Tenant** | Trong tổ chức nào? | Chỉ `t1`; không suy ra quyền ở `t2` |
| **Field/data** | Được xem hoặc sửa trường nào? | Đổi `title` nhưng không được sửa `ownerId` |
| **Context** | Trong điều kiện nào? | Bản nháp, chưa khóa, chưa quá hạn |
| **Time** | Được dùng quyền trong bao lâu? | Quyền export chỉ trong phiên công việc đã duyệt |
| **Delegation** | Có được chuyển quyền cho người khác không? | Được đọc không đồng nghĩa được chia sẻ |

Least privilege theo action là **một thành phần** của mô hình này, không thay thế các điều kiện còn lại.

## 2. Định nghĩa action theo nghiệp vụ, tránh đồng nhất với HTTP method

Một action phải biểu đạt được **ý nghĩa bảo mật của việc người gọi muốn làm**. Các HTTP method như `GET`, `POST`, `PATCH`, `DELETE` chỉ là cách truyền yêu cầu qua giao thức.

| API ví dụ | HTTP method | Action cần kiểm tra |
|---|---|---|
| `GET /documents/:id` | GET | `document.readContent` |
| `GET /documents/:id/summary` | GET | `document.readSummary` |
| `PATCH /documents/:id/title` | PATCH | `document.updateTitle` |
| `PATCH /documents/:id/content` | PATCH | `document.updateContent` |
| `POST /documents/:id/approve` | POST | `document.approve` |
| `POST /documents/:id/share` | POST | `document.share` |
| `POST /reports/export` | POST | `report.export` |
| `DELETE /documents/:id` | DELETE | `document.delete` |
| `PATCH /memberships/:id/role` | PATCH | `membership.changeRole` |

Lưu ý `POST /reports/export` về mặt nghiệp vụ **đọc và xuất nhiều bản ghi**, mặc dù dùng POST. Một endpoint `PATCH` có thể thực hiện các hành động rất khác nhau: đổi tiêu đề, thay owner, điều chỉnh quyền chia sẻ hoặc chuyển trạng thái duyệt. Nếu tất cả đều dùng chung “quyền PATCH”, rất dễ cấp quyền quá rộng.

**Action do server định nghĩa.** Client có thể yêu cầu một endpoint hay một thao tác, nhưng không được tự gửi `action=admin` hoặc `permission=all` để khiến backend coi là đã có quyền.

### Mức độ chi tiết nên dừng ở đâu?

Một action nên được tách riêng khi có ít nhất một trong những khác biệt sau:

1. **Tác động khác nhau:** đọc dữ liệu khác xóa hoặc phát hành.
2. **Người chịu trách nhiệm khác nhau:** tác giả soạn, người duyệt phê duyệt.
3. **Dữ liệu nhạy cảm khác nhau:** đọc tóm tắt khác đọc lương, số định danh hoặc nội dung bí mật.
4. **Yêu cầu kiểm soát khác nhau:** export cần xét mục đích, hạn mức hoặc phê duyệt.
5. **Hệ quả ngoài hệ thống khác nhau:** gửi email cho khách hàng, chuyển tiền, công khai đường dẫn.
6. **Điều kiện và nhật ký khác nhau:** thay quyền có thể yêu cầu MFA và audit chặt hơn sửa tiêu đề.

Không cần tạo action riêng cho mỗi phím bấm giao diện nếu chúng cùng thao tác nghiệp vụ, cùng điều kiện và cùng rủi ro. Mục tiêu là **đủ rõ để cấp ít quyền**, đồng thời dễ kiểm thử và vận hành.

## 3. Vì sao quyền chung `manage` dễ gây lỗi?

Xét một hệ thống đơn giản ban đầu chỉ có:

~~~text
document.view
document.manage
~~~

Role `editor` được cấp `document.manage` vì cần sửa bài. Khi sản phẩm bổ sung nút **Xóa**, **Chia sẻ ra ngoài tenant** và **Xuất hàng loạt**, lập trình viên có thể tái dùng quyền `manage` cho cả ba thao tác. Thế là mọi editor bỗng có thêm quyền chưa từng được cân nhắc.

Hậu quả có thể gồm:

- Người có quyền sửa nội dung tự xóa tài liệu đã duyệt.
- Người xem nội bộ tạo đường chia sẻ công khai ra bên ngoài.
- Người được phép đọc một tài liệu xuất cả kho dữ liệu.
- Người quản lý thành viên tự nâng role của mình lên mức cao hơn.
- Một service account chỉ cần đọc kết quả đồng bộ lại có thể ghi/xóa tài nguyên.

Một cách cải thiện là **tách các action theo mục đích**:

~~~text
document.readSummary
document.readContent
document.updateTitle
document.updateContent
document.approve
document.share
document.delete
document.export

membership.invite
membership.changeRole
~~~

Khi thêm tính năng mới, nó có **action mới**, chính sách cấp quyền rõ ràng, kiểm thử và quyết định cấp quyền chủ đích. Những role cũ **không tự nhận thêm quyền** chỉ vì tính năng mới được triển khai.

Nguyên tắc hữu ích: **thêm action phải đi kèm quyết định ai được phép làm**, không suy từ một quyền chung quá rộng.

## 4. Ma trận quyền theo action: phân biệt nhu cầu từng vai trò

Ví dụ nền tảng tài liệu có các vai trò ở **từng tenant**:

- **Reader:** đọc nội dung được chia sẻ theo chính sách.
- **Author:** đọc và sửa **bản nháp do chính mình sở hữu**.
- **Reviewer:** đọc tài liệu được giao duyệt và **phê duyệt bản trình ký mà mình không phải tác giả**.
- **Tenant admin:** quản lý thành viên trong tenant; không mặc nhiên đọc tài liệu private, xuất dữ liệu hay sửa nội dung thay tác giả.

Bảng dưới mô tả **quyền tiềm năng của role**. Một ô “Có điều kiện” vẫn cần kiểm tra đúng resource, tenant, owner, trạng thái, assignment và ngữ cảnh.

| Action | Reader | Author | Reviewer | Tenant admin |
|---|:---:|:---:|:---:|:---:|
| `document.readSummary` | Có điều kiện | Có điều kiện | Có điều kiện | Có điều kiện |
| `document.readContent` | Có điều kiện | Có điều kiện | Có điều kiện | Có điều kiện |
| `document.updateTitle` | Không | Nếu owner và draft | Không | Không mặc định |
| `document.updateContent` | Không | Nếu owner và draft | Không | Không mặc định |
| `document.approve` | Không | Không | Nếu được phân công, không tự duyệt | Không mặc định |
| `document.share` | Cần quyền cấp riêng | Cần quyền cấp riêng | Cần quyền cấp riêng | Cần quyền cấp riêng |
| `document.export` | Cần quyền cấp riêng | Cần quyền cấp riêng | Cần quyền cấp riêng | Cần quyền cấp riêng |
| `document.delete` | Cần quyền cấp riêng | Cần quyền cấp riêng | Cần quyền cấp riêng | Cần quyền cấp riêng |
| `membership.changeRole` | Không | Không | Không | Theo policy quản trị |

Đây là **chính sách ví dụ**, không phải ma trận bắt buộc cho mọi sản phẩm. Điểm học thuật quan trọng là: **admin không nhất thiết có mọi quyền trên dữ liệu**. Role quản trị membership và quyền đọc dữ liệu riêng tư là hai trách nhiệm có thể tách biệt.

### Phân quyền theo tenant và từng đối tượng

Giả sử `u17` là `author` ở tenant `t1`, nhưng chỉ là `reader` ở `t2`:

~~~text
doc-42: tenant=t1; owner=u17; status=draft; visibility=team
doc-43: tenant=t1; owner=u18; status=draft; visibility=private
doc-44: tenant=t2; owner=u20; status=draft; visibility=team
doc-45: tenant=t1; owner=u17; status=submitted; visibility=team
~~~

| Yêu cầu | Kết quả | Vì sao |
|---|---|---|
| `u17` cập nhật tiêu đề `doc-42` | `ALLOW` | Author t1, owner và tài liệu draft |
| `u17` cập nhật nội dung `doc-43` | `DENY` | Không phải owner |
| `u17` cập nhật `doc-45` | `DENY` | Bản đã trình duyệt, không còn draft |
| `u17` cập nhật `doc-44` | `DENY` | Ở t2 chỉ là reader |
| `u17` xóa `doc-42` | `DENY` | Quyền update không bao gồm delete |
| `u17` xuất `doc-42` | `DENY` nếu không có quyền export riêng | Quyền đọc không bao gồm export |

RBAC xác định **vai trò nào có thể yêu cầu action**; ABAC thêm điều kiện **`ownerId`, `status`, `visibility`**; chính sách theo từng đối tượng và tenant bảo đảm quyền đúng phạm vi. Một role hoặc token hợp lệ đơn lẻ là chưa đủ.

## 5. Viết chính sách theo subject, action, resource và context

Mô hình cơ bản:

~~~text
decision = evaluate(subject, action, resource, context, policy)
decision ∈ {ALLOW, DENY}
~~~

Đối với `document.updateContent`:

~~~text
ALLOW khi:
  subject đã xác thực và tài khoản hoạt động
  AND membership còn hiệu lực trong tenant của document
  AND role = author của tenant đó
  AND document.ownerId = subject.id
  AND document.status = draft
  AND document không bị khóa
  AND policy hiện hành không có điều kiện chặn khác
Ngược lại: DENY
~~~

Đối với `document.approve`, chính sách lại khác:

~~~text
ALLOW khi:
  subject có membership hợp lệ trong cùng tenant
  AND role = reviewer
  AND document.status = submitted
  AND document.assignedReviewerId = subject.id
  AND document.ownerId != subject.id
  AND tài liệu chưa bị khóa bởi điều kiện đặc thù
Ngược lại: DENY
~~~

Hai action có thể cùng cần đọc tài liệu nhưng **không thể tái sử dụng vô điều kiện cùng một quyền cập nhật**. Việc ngăn tác giả tự duyệt tài liệu của mình là ví dụ của **separation of duties** (phân tách nhiệm vụ). Cơ chế này bổ sung cho least privilege: hạn chế trường hợp một người tự thực hiện mọi bước nhạy cảm.

**Default deny:** action chưa được khai báo hoặc chưa có quy tắc cấp quyền thì từ chối. Không được coi trạng thái “policy không áp dụng” hoặc “PDP bị lỗi” là một `ALLOW` ngầm.

## 6. Quyền cấp riêng, tạm thời và theo phạm vi cho action nhạy cảm

Một số action chỉ xuất hiện thỉnh thoảng, như:

- `document.export` để phục vụ kiểm toán.
- `document.share` cho đối tác bên ngoài.
- `document.delete` khi hoàn tất thời hạn lưu trữ.
- `membership.changeRole` trong một quy trình quản trị được phê duyệt.

Nếu gán vĩnh viễn tất cả những quyền này vào role phổ biến, hệ thống sẽ có nhiều quyền không cần dùng phần lớn thời gian. Có thể thiết kế **grant có thời hạn và phạm vi**:

~~~json
{
  "subjectId": "u19",
  "tenantId": "t1",
  "resourceType": "document",
  "resourceId": "doc-42",
  "action": "document.export",
  "validUntil": "2026-11-29T10:00:00Z",
  "revoked": false,
  "approvalId": "approval-719"
}
~~~

Grant cần được tạo từ quy trình được bảo vệ, có nguồn đáng tin, không lấy trực tiếp từ request của chính người đang xin cấp quyền. Policy phải kiểm tra **đúng action, đúng subject, đúng resource, đúng tenant, còn hiệu lực và chưa thu hồi**.

Nếu hành động làm việc trên **một tập tài nguyên** như export hàng nghìn tài liệu, một grant cho `doc-42` không thể được diễn giải thành quyền export toàn tenant. Phải định nghĩa phạm vi tập dữ liệu, lọc từng bản ghi/trường và điều kiện phê duyệt tương ứng.

Với nghiệp vụ nhạy cảm, quyền có thể cần thêm MFA, xác minh lý do, phê duyệt bởi người thứ hai, hạn mức hoặc xác nhận lại ngay trước thao tác. Các bước này phải là **điều kiện được server thực thi**, không chỉ một checkbox hiển thị.

## 7. Triển khai policy theo action bằng TypeScript

Ví dụ dưới đây là một bộ quyết định đơn giản. Nó dùng bốn role ở mục 4 và các action trên tài liệu. Dữ liệu về user, membership, document và grant phải được **lấy từ nguồn tin cậy ở server**, không được tin từ body client.

~~~ts
type Role = "reader" | "author" | "reviewer" | "tenant_admin";
type DocumentAction =
  | "document.readSummary"
  | "document.readContent"
  | "document.updateTitle"
  | "document.updateContent"
  | "document.approve"
  | "document.share"
  | "document.export"
  | "document.delete";

type Subject = { id: string; suspended: boolean };
type Membership = {
  userId: string;
  tenantId: string;
  role: Role;
  active: boolean;
};
type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  visibility: "team" | "private";
  status: "draft" | "submitted" | "approved" | "archived";
  locked: boolean;
  assignedReviewerId: string | null;
};
type ScopedGrant = {
  subjectId: string;
  tenantId: string;
  resourceId: string;
  action: "document.share" | "document.export" | "document.delete";
  expiresAtMs: number;
  revoked: boolean;
};
type Context = {
  tenantId: string; // Tenant được chọn, đã kiểm tra định dạng
  nowMs: number;    // Đồng hồ đáng tin phía server
  grants: ScopedGrant[];
};
type Decision = {
  effect: "ALLOW" | "DENY";
  reason: string;
};

const allow = (reason: string): Decision => ({ effect: "ALLOW", reason });
const deny = (reason: string): Decision => ({ effect: "DENY", reason });

function canReadDocument(
  user: Subject,
  document: Document,
  membership: Membership
): boolean {
  // Một người được phân công duyệt chỉ có phạm vi đọc phục vụ duyệt.
  const assignedReviewer =
    membership.role === "reviewer" &&
    document.assignedReviewerId === user.id &&
    document.status === "submitted";

  return document.visibility === "team" ||
    document.ownerId === user.id ||
    assignedReviewer;
}

function hasScopedGrant(
  user: Subject,
  document: Document,
  action: ScopedGrant["action"],
  context: Context
): boolean {
  return context.grants.some(grant =>
    grant.subjectId === user.id &&
    grant.tenantId === document.tenantId &&
    grant.resourceId === document.id &&
    grant.action === action &&
    !grant.revoked &&
    grant.expiresAtMs > context.nowMs
  );
}

function decideDocumentAction(
  user: Subject,
  membership: Membership | null,
  document: Document,
  action: DocumentAction,
  context: Context
): Decision {
  // Điều kiện bắt buộc đứng trước mọi nhánh ALLOW.
  if (user.suspended) return deny("ACCOUNT_SUSPENDED");
  if (!membership?.active || membership.userId !== user.id) {
    return deny("NO_ACTIVE_MEMBERSHIP");
  }
  if (
    membership.tenantId !== context.tenantId ||
    document.tenantId !== context.tenantId
  ) {
    return deny("TENANT_MISMATCH");
  }

  switch (action) {
    case "document.readSummary":
    case "document.readContent":
      return canReadDocument(user, document, membership)
        ? allow("READ_GRANTED") : deny("READ_NOT_GRANTED");

    case "document.updateTitle":
    case "document.updateContent":
      return membership.role === "author" &&
        document.ownerId === user.id &&
        document.status === "draft" &&
        !document.locked
        ? allow("OWNER_DRAFT_UPDATE") : deny("UPDATE_NOT_GRANTED");

    case "document.approve":
      return membership.role === "reviewer" &&
        document.status === "submitted" &&
        document.assignedReviewerId === user.id &&
        document.ownerId !== user.id &&
        !document.locked
        ? allow("ASSIGNED_REVIEWER_APPROVE") : deny("APPROVE_NOT_GRANTED");

    case "document.share":
    case "document.export":
      return canReadDocument(user, document, membership) &&
        hasScopedGrant(user, document, action, context)
        ? allow("SCOPED_GRANT") : deny("SCOPED_GRANT_REQUIRED");

    case "document.delete":
      return document.status === "archived" &&
        !document.locked &&
        hasScopedGrant(user, document, action, context)
        ? allow("AUTHORIZED_ARCHIVED_DELETE") : deny("DELETE_NOT_GRANTED");

    default:
      return deny("UNKNOWN_ACTION");
  }
}
~~~

**Điểm cần hiểu từ đoạn mã:**

1. Mỗi action có **nhánh riêng**. Không có quy tắc “có update thì có delete”.
2. `updateTitle` và `updateContent` có chung điều kiện nghiệp vụ trong ví dụ, nhưng vẫn là **hai quyền khác nhau** để tiện cấp, thu hồi và kiểm toán. Nếu cần cấp một quyền nhưng không cấp quyền còn lại, phải tách điều kiện từng nhánh tương ứng.
3. Role `tenant_admin` không tự được sửa nội dung, xóa hoặc export.
4. `document.export` và `document.share` cần **grant cụ thể cho action và resource**, ngay cả khi người dùng có quyền đọc tài liệu.
5. `document.approve` đòi hỏi reviewer được phân công và không được tự duyệt tài liệu mình tạo.
6. Tất cả nhánh `ALLOW` đều yêu cầu membership và tenant hợp lệ, bảo vệ các thao tác khỏi truy cập chéo tổ chức.

Đây là **policy minh họa**. Khi đưa vào dự án thực tế, có thể cần quyền đọc theo field, trạng thái hạn chế riêng, hạn mức export, phê duyệt nhiều cấp và thu hồi grant ngay khi thay đổi trạng thái đối tượng.

### Phải phân biệt quyền logic và field được phép sửa

Ngay cả khi action là `document.updateTitle`, server vẫn phải **chỉ chấp nhận trường `title`** và không sử dụng toàn bộ request body để cập nhật bản ghi.

~~~ts
// Sai: ai sửa được title cũng có thể truyền ownerId, tenantId, approved.
await repository.update(documentId, request.body);

// Đúng hướng: endpoint chỉ nhận và ghi trường được phép.
const title = validateTitle(request.body.title);
await repository.updateTitleWithGuard({ tenantId, documentId, actorId, title });
~~~

Nếu API dùng một endpoint chung `PATCH /documents/:id`, backend phải xác định **những trường nào thực sự thay đổi** và kiểm tra quyền tương ứng với từng nhóm trường; không cấp `document.updateTitle` rồi cho phép mọi thuộc tính được chỉnh.

## 8. PEP thực thi quyền theo action tại server

Việc ẩn nút **Xóa**, **Chia sẻ** hay **Duyệt** trên UI giúp người dùng không nhầm thao tác, nhưng không chặn được việc gọi trực tiếp API. **Policy Enforcement Point (PEP)** phải kiểm tra quyền trên server; **Policy Decision Point (PDP)** đánh giá policy; các thuộc tính tenant, role, owner và trạng thái tài liệu cần đến từ nguồn tin cậy như **PIP**.

~~~mermaid
flowchart TD
    A[Client yêu cầu hành động nghiệp vụ] --> B[Authentication xác định subject]
    B --> C[PEP ánh xạ route thành action]
    C --> D[Tải membership và resource theo tenant]
    D --> E[PDP đánh giá subject action resource context]
    E --> F{ALLOW đúng action?}
    F -- Không --> G[PEP từ chối]
    F -- Có --> H[PEP validate trường và thực thi điều kiện]
    H --> I[Thao tác dữ liệu hoặc quy trình]
    I --> J[Audit quyết định và kết quả]
    G --> J
~~~

Ví dụ endpoint chuyên biệt cho `document.updateTitle`:

~~~ts
async function patchDocumentTitle(request: Request) {
  const actor = request.authenticatedUser;
  if (!actor) return http(401);

  const tenantId = parseTenantId(request.params.tenantId);
  const documentId = parseDocumentId(request.params.documentId);
  if (!tenantId || !documentId) return http(400);

  const membership = await memberships.findForUser(actor.id, tenantId);
  const resource = await documents.findByIdAndTenant(documentId, tenantId);
  if (!membership || !resource) return http(404);

  const decision = decideDocumentAction(
    actor, membership, resource, "document.updateTitle",
    { tenantId, nowMs: Date.now(), grants: [] }
  );
  if (decision.effect !== "ALLOW") return http(403);

  const title = validateTitle(request.body.title);

  // Repository phải bảo vệ lại điều kiện owner/tenant/status khi ghi.
  const updated = await documents.updateTitleWithGuard({
    actorId: actor.id, tenantId, documentId, title
  });

  return updated ? http(204) : http(409);
}
~~~

`parse...`, `findForUser` và `findByIdAndTenant` là các bước kiểm tra/tải dữ liệu phía server; những giá trị như `role`, `ownerId`, `status` không lấy từ body người dùng. Mỗi endpoint cần ánh xạ **đúng action**; sao chép middleware `document.readContent` cho endpoint export hoặc delete sẽ tạo lỗ hổng nếu quên kiểm quyền riêng.

Mã `401` thường dùng khi chưa xác thực hợp lệ; `403` khi đã xác thực nhưng không đủ quyền; `404` có thể dùng khi không muốn tiết lộ sự tồn tại của đối tượng ngoài phạm vi. Cách ánh xạ cần nhất quán với hợp đồng API.

## 9. Bảo vệ quyền theo action ngay ở thời điểm ghi

Một kiểm tra quyền trước lệnh cập nhật **không tự bảo đảm** điều kiện vẫn đúng khi dữ liệu được ghi. Ví dụ author được `ALLOW` sửa tiêu đề lúc tài liệu còn `draft`, nhưng quy trình duyệt chuyển tài liệu thành `submitted` ngay trước thao tác ghi. Nếu repository cập nhật không điều kiện, quyền đã bị dùng quá thời điểm hợp lệ: lỗi **TOCTOU (time of check to time of use)**.

Ví dụ SQL PostgreSQL minh họa điều kiện ghi cho **đúng action `document.updateTitle`**:

~~~sql
-- $1: title mới đã validate
-- $2: documentId từ route đã parse
-- $3: tenantId từ route đã parse
-- $4: actorId từ phiên xác thực
UPDATE documents AS d
SET title = $1
WHERE d.id = $2
  AND d.tenant_id = $3
  AND d.status = 'draft'
  AND d.locked = FALSE
  AND d.owner_id = $4
  AND EXISTS (
    SELECT 1
    FROM memberships AS m
    JOIN users AS u ON u.id = m.user_id
    WHERE m.tenant_id = d.tenant_id
      AND m.user_id = $4
      AND m.role = 'author'
      AND m.active = TRUE
      AND u.suspended = FALSE
  )
RETURNING d.id;
~~~

Nếu các điều kiện không còn đúng, câu lệnh không cập nhật bản ghi. Với yêu cầu bảo đảm việc thu hồi quyền có hiệu lực ngay cả khi giao dịch đồng thời, cần xem xét isolation level, locking hoặc đồng bộ phù hợp; một lần kiểm tra trước đó không giải quyết mọi tình huống đua.

**Nguyên tắc quan trọng:** quyền `document.updateTitle` chỉ được áp dụng cho việc cập nhật `title`. Thao tác đổi owner, trạng thái duyệt hoặc quyền chia sẻ cần action, điều kiện và lệnh ghi riêng.

## 10. Khi một thao tác có nhiều hiệu ứng thì phải kiểm những quyền nào?

Một thao tác nghiệp vụ có thể gồm nhiều phần:

- `document.publish` có thể đổi trạng thái, cấp URL công khai và kích hoạt gửi thông báo.
- `project.archive` có thể làm mất quyền sửa nhiều tài liệu con.
- `report.export` có thể đọc hàng nghìn bản ghi, nhiều trường dữ liệu và tạo file download.
- `membership.changeRole` có thể cho người khác quyền truy cập những đối tượng nhạy cảm.

Không nên vì người gọi có một quyền hẹp mà tự mở rộng sang các tác động khác. Có hai mô hình thiết kế hợp lý:

1. **Action tổng hợp có policy riêng:** ví dụ `document.publish` chỉ cho phép khi người gọi có vai trò xuất bản và các bước/phê duyệt bắt buộc. Backend thực thi các hiệu ứng được mô tả trong hợp đồng của action đó.
2. **Kết hợp nhiều quyền:** ví dụ xuất báo cáo yêu cầu `report.export` và quyền đọc các bản ghi/trường đưa vào báo cáo.

Lựa chọn phải rõ ràng, nhất quán và có test. **Không phải cứ nội bộ có ba lời gọi hàm thì tự động cần ba quyền client riêng**; nhưng mọi hiệu ứng nhạy cảm phải được bảo vệ bởi một chính sách có ý nghĩa nghiệp vụ, không bị “đi kèm miễn phí”.

### Trường hợp export

Nếu user được quyền `document.readContent` trên `doc-42`, không nên suy ra họ được:

~~~text
POST /reports/export
{ "tenantId": "t1", "includeAll": true }
~~~

Một policy an toàn cho export có thể yêu cầu:

- Grant `report.export` đang hiệu lực cho tenant, loại báo cáo và mục đích được phép.
- Tập bản ghi trong export chỉ gồm những tài nguyên người gọi có quyền đọc.
- Các trường nhạy cảm chỉ xuất nếu có quyền trường tương ứng.
- Có giới hạn số lượng, thời hạn sử dụng và audit khi phù hợp.
- File kết quả có chính sách truy cập riêng; link tải không tồn tại vĩnh viễn.

Một `ALLOW` cho thao tác export không trở thành quyền “đọc toàn bộ database”.

## 11. Least privilege cho service account và quyền ủy quyền

Chủ thể không chỉ là con người. Một job hoặc service gọi API cũng cần quyền tối thiểu theo action.

Ví dụ:

| Service | Nhiệm vụ | Quyền cần | Quyền không cần |
|---|---|---|---|
| `indexer` | Đọc tài liệu được phép index | `document.readForIndex` theo phạm vi | `document.delete`, `membership.changeRole` |
| `notifier` | Gửi thông báo về tài liệu đã duyệt | `document.readNotificationMetadata` | `document.readSensitive`, `document.export` |
| `backup-reader` | Đọc nguồn sao lưu được phân quyền | `backup.read` trên tập đã xác định | `document.publish`, `membership.manage` |
| `export-worker` | Tạo file theo job đã duyệt | `report.export.execute` trong scope job | Export tùy ý cho mọi tenant |

Quyền service cần ràng buộc danh tính máy, tenant, action, loại resource và thời hạn hiệu lực. Một API token có scope rất rộng chỉ vì “service chạy trong nội bộ” là rủi ro nghiêm trọng.

Nếu một backend **hành động thay mặt người dùng**, cần xác định hai lớp thẩm quyền:

- Service có được phép **thực hiện loại thao tác đó** không?
- Người dùng gốc hoặc yêu cầu ủy quyền có được phép thao tác **trên tài nguyên cụ thể đó** không?

Thực thi chỉ dựa trên đặc quyền mạnh của service mà bỏ qua quyền của người dùng gốc có thể tạo vấn đề **confused deputy**. Cơ chế delegation phải rõ phạm vi, không cho service tự mở rộng quyền chỉ vì nó có khả năng kỹ thuật gọi DB.

### Action trong OAuth scope và policy nghiệp vụ

Scope trong access token có thể giới hạn những action client được yêu cầu, ví dụ `documents.read` hoặc `documents.write`. Tuy nhiên, một scope `documents.write` rộng **không tự chứng minh** người dùng được sửa `doc-42` trong `t1`. Backend vẫn cần kiểm tra role, owner, tenant và context.

Có thể xem **quyền có hiệu lực** là giao của các giới hạn liên quan: phạm vi token/client, quyền người dùng/dịch vụ, đối tượng và policy. Chỉ có scope hợp lệ chưa đủ để bỏ qua authorization ở mức object.

## 12. Quản trị action: vòng đời quyền và kiểm toán

Least privilege cần được duy trì khi sản phẩm và tổ chức thay đổi. Tối thiểu cần một quy trình:

1. **Đặt tên action rõ và ổn định:** `document.updateTitle`, `document.approve`; tránh lạm dụng `*` hay `manageAll`.
2. **Gắn owner nghiệp vụ cho chính sách:** ai chịu trách nhiệm việc action đó cần quyền gì?
3. **Cấp quyền qua vai trò hoặc grant có kiểm soát:** người cấp phải có quyền cấp, và không tự vượt quyền qua API grant.
4. **Review định kỳ:** role nào đang có action không còn dùng; service account nào có scope quá rộng.
5. **Thu hồi khi không còn cần:** theo sự kiện rời nhóm, chuyển vai trò, hết hạn task hoặc kết thúc hợp đồng.
6. **Version policy và test hồi quy:** thêm action mới không tự thừa hưởng quyền cũ ngoài chủ đích.
7. **Audit truy cập nhạy cảm:** ghi ai yêu cầu action gì, trên resource nào, tenant nào, quyết định gì và thực thi thành công hay không.

Ví dụ audit record:

~~~json
{
  "timestamp": "2026-11-28T10:00:00Z",
  "requestId": "req-91f4",
  "subjectId": "u17",
  "tenantId": "t1",
  "action": "document.delete",
  "resourceType": "document",
  "resourceId": "doc-42",
  "decision": "DENY",
  "reasonCode": "SCOPED_GRANT_REQUIRED",
  "policyVersion": "documents.v4",
  "enforcementResult": "BLOCKED"
}
~~~

`decision=ALLOW` và `enforcementResult=COMPLETED` không phải hai trường đồng nghĩa. Quyết định có thể cho phép ở thời điểm kiểm tra nhưng thao tác bị chặn tại DB vì trạng thái vừa đổi. Nhật ký cần giúp phân biệt hai tình huống này.

Không ghi access token, mật khẩu, nội dung tài liệu nhạy cảm hoặc toàn bộ payload chỉ để có log quyền. Quản lý quyền đọc log, thời hạn lưu và lý do hiển thị cho client theo chính sách bảo vệ thông tin.

## 13. Các lỗi điển hình khi không áp dụng least privilege theo action

| Lỗi | Hệ quả | Biện pháp |
|---|---|---|
| Chỉ có quyền `document.manage` | Sửa tài liệu vô tình cho phép share/delete/export | Tách action theo nghiệp vụ |
| Dùng `HTTP method = permission` | `PATCH` đổi title và đổi owner bị coi như nhau | Ánh xạ route/field sang action cụ thể |
| Role admin có `*` toàn hệ thống | Quản trị tenant A có thể truy cập tenant B | Role gắn tenant, scope cụ thể và điều kiện chặn |
| Có update suy ra delete | Author có thể xóa bản đã duyệt | Không suy quyền giữa các action nếu policy không định nghĩa |
| Client tự gửi `permission=approve` | Người không phải reviewer vẫn duyệt | Server kiểm tra actor/assignment |
| Dùng chung endpoint PATCH không kiểm field | Được sửa title nhưng sửa cả `ownerId` | Validation và field allowlist/authorization |
| Quyền export cho mọi reader | Lộ dữ liệu qua báo cáo hàng loạt | Quyền export riêng, lọc từng bản ghi/trường |
| Quyền vĩnh viễn cho tác vụ ngắn | Người đã xong việc vẫn tiếp tục quyền nhạy cảm | Grant có hạn, thu hồi và audit |
| Kiểm tra quyền chỉ ở UI | Gọi API trực tiếp bỏ qua kiểm tra | PEP thực thi ở server |
| Service dùng quyền hệ thống thay mặt user | User có thể khiến service làm vượt quyền | Kiểm tra ủy quyền theo actor gốc và scope |
| Cache quyết định quá rộng | Dùng `ALLOW` của action/resource khác | Khóa cache và invalidation theo action, resource, tenant, policy |
| Policy engine lỗi nhưng cho qua | Cấp quyền trái phép khi nguồn không khả dụng | **Fail closed** và thông báo lỗi phù hợp |

Một số lỗi thuộc nhóm **Broken Function Level Authorization** (thao tác cao hơn quyền user) hoặc **Broken Object Level Authorization** (đúng chức năng nhưng sai đối tượng). Least privilege theo action ngăn loại đầu tiên; kiểm tra resource và tenant giúp ngăn loại thứ hai. Cần cả hai.

## 14. Kiểm thử action bằng cặp tình huống đối lập

Chuẩn bị ít nhất hai tenant và nhiều chủ thể để kiểm thử:

~~~text
Tenant t1:
  u17: author
  u18: author
  u19: reviewer
  u21: tenant_admin
  doc-42: owner=u17, draft
  doc-43: owner=u18, draft
  doc-45: owner=u17, submitted, assignedReviewer=u19

Tenant t2:
  u17: reader
  u20: tenant_admin
  doc-44: owner=u20, draft
~~~

| Tình huống | Kết quả mong đợi |
|---|---|
| `u17` cập nhật title `doc-42` | `ALLOW` nếu document chưa khóa |
| `u17` cập nhật content `doc-43` | `DENY` vì không sở hữu |
| `u17` cập nhật title `doc-45` | `DENY` vì đã submitted |
| `u17` approve `doc-45` | `DENY` vì không phải reviewer được phân công |
| `u19` approve `doc-45` | `ALLOW` nếu điều kiện khác hợp lệ |
| Reviewer là owner của tài liệu đang submitted | `DENY` nếu policy cấm tự duyệt |
| `u21` thay role thành viên khác trong t1 | Chỉ `ALLOW` khi mọi điều kiện quản trị, chống tự leo thang đều thỏa |
| `u21` sửa nội dung `doc-42` | `DENY` nếu không có role author/owner phù hợp |
| `u17` cập nhật `doc-44` tại t2 | `DENY` vì role reader ở t2 |
| `u17` export `doc-42` không có grant | `DENY` |
| `u17` được grant export đúng `doc-42` | `ALLOW` export đối tượng đó nếu còn quyền đọc và grant còn hiệu lực |
| Dùng grant export của `doc-42` để export `doc-43` | `DENY` |
| Dùng grant của tenant t1 tại t2 | `DENY` |
| Grant hết hạn hoặc bị thu hồi | `DENY` |
| Client gửi role=admin, ownerId=u17 trong body | Không tăng quyền |
| Đổi action URL từ updateTitle sang delete | Không suy ra quyền, mặc định từ chối |
| Resource bị khóa hoặc grant thu hồi trước ghi | Không thực thi trái phép |
| Thao tác gọi qua GraphQL, batch hoặc job nền | Cùng chính sách action và resource được áp dụng |

Kiểm tra ở hai tầng:

**Unit test policy** cho các tổ hợp `subject/action/resource/context`; xác minh kết quả khác nhau khi chỉ đổi action, status, owner hoặc tenant.

**Integration/API test** trực tiếp gọi endpoint thực; xác minh PEP ánh xạ đúng action, dữ liệu trả về hoặc thay đổi trong DB đúng phạm vi, không dùng field client để cấp quyền và không bỏ qua quyền trên các đường gọi phụ.

Ví dụ unit test:

~~~ts
const actor = { id: "u17", suspended: false };
const membership = {
  userId: "u17",
  tenantId: "t1",
  role: "author" as const,
  active: true
};
const document = {
  id: "doc-42",
  tenantId: "t1",
  ownerId: "u17",
  visibility: "team" as const,
  status: "draft" as const,
  locked: false,
  assignedReviewerId: null
};
const context = { tenantId: "t1", nowMs: Date.now(), grants: [] };

expect(decideDocumentAction(
  actor, membership, document, "document.updateTitle", context
).effect).toBe("ALLOW");

expect(decideDocumentAction(
  actor, membership, document, "document.delete", context
).effect).toBe("DENY");

expect(decideDocumentAction(
  actor, membership, document, "document.export", context
).effect).toBe("DENY");
~~~

Các test trên minh họa việc **cùng subject/resource nhưng action khác sẽ có kết quả khác**. Kiểm thử hệ thống đầy đủ cần bổ sung kiểm tra chống BOLA/IDOR bằng cách thay ID tài liệu và tenant, cũng như tình huống thu hồi quyền trước thời điểm thực thi.

## 15. Bài tập thực hành: thiết kế action đủ nhỏ

Bạn đang thiết kế ứng dụng quản lý hợp đồng. Một nhân viên `contract_editor` cần soạn nội dung hợp đồng; một người `reviewer` cần duyệt; quản trị viên tenant cần mời thành viên. Hệ thống còn có tính năng xuất hợp đồng PDF, gửi link cho đối tác và xóa hợp đồng.

Hãy trả lời:

1. Tại sao một quyền `contract.manage` cấp cho editor lại nguy hiểm?
2. Tối thiểu nên tách những action nào để phân biệt soạn, duyệt, chia sẻ, export và xóa?
3. Reviewer có `contract.approve` trên hợp đồng được giao. Họ có tự động được `contract.updateContent` không?
4. Editor của tenant A có `contract.updateContent` đối với hợp đồng của mình. Họ có sửa được hợp đồng cùng ID trong tenant B không?
5. Editor được quyền thay `title` nhưng gửi body có `approved=true`, `ownerId` và `shareToPublic=true`. API phải làm gì?
6. Người dùng có quyền `contract.readContent` muốn export toàn bộ hợp đồng một tenant. Cần thêm kiểm tra gì?
7. Một quyền `contract.share` được cấp đến cuối ngày và đã hết hạn. PEP có nên chấp nhận chỉ vì cache còn `ALLOW` từ buổi sáng?
8. Người tạo hợp đồng cũng được phân công làm reviewer và muốn tự duyệt. Điều kiện bảo vệ nào nên tồn tại?
9. Một service chạy dưới danh tính hệ thống có quyền export, nhưng người dùng gọi service chỉ có quyền đọc một hợp đồng. Export toàn tenant có được phép không?
10. Một chức năng `contract.publish` mới được thêm vào sản phẩm. Có nên tự gán vào quyền `contract.updateContent` cũ không?

**Đáp án gợi ý:**

1. Vì một quyền quá rộng có thể bao gồm cả duyệt, chia sẻ, export và xóa ngoài nhu cầu soạn nội dung.
2. Có thể gồm `contract.readContent`, `contract.updateTitle`, `contract.updateContent`, `contract.approve`, `contract.share`, `contract.export`, `contract.delete`; bổ sung action khi có khác biệt nghiệp vụ.
3. **Không.** Quyền duyệt và quyền sửa có trách nhiệm, điều kiện khác nhau.
4. **Không.** Quyền phải gắn tenant và đúng tài nguyên.
5. Chỉ nhận các trường thuộc action đã được cấp; từ chối hoặc loại bỏ những field vượt quyền theo hợp đồng API, và không ghi chúng xuống DB.
6. Kiểm tra action export riêng, scope tenant/tập tài nguyên, quyền đọc từng bản ghi/trường, hạn mức và phê duyệt khi cần.
7. **Không.** Cần tuân thủ thời hạn của grant và cơ chế thu hồi/cache.
8. Điều kiện **separation of duties**: người phê duyệt không được là tác giả khi policy yêu cầu; kiểm tra bằng ID đáng tin cậy.
9. **Không tự động.** Service phải kiểm tra phạm vi ủy quyền của actor gốc và chính sách export thực tế.
10. **Không.** Cần action `contract.publish` và policy/kiểm thử riêng theo hệ quả của thao tác.

### Câu hỏi tự kiểm tra

**Có phải cứ có quyền write thì có quyền delete?** Không. Hệ thống phải định nghĩa rõ quyền theo từng action; suy luận này có thể tạo đặc quyền quá rộng.

**Vì sao admin không nhất thiết được export mọi dữ liệu?** Quản trị membership và truy cập dữ liệu nhạy cảm là hai trách nhiệm khác nhau. Nhu cầu công việc quyết định quyền tối thiểu.

**Một quyền được cấp cho action có đủ để thực thi ngay không?** Chưa. Phải kiểm tra resource, tenant, trạng thái, quan hệ và các điều kiện ngữ cảnh.

**Ẩn nút trên UI có ngăn user tự gọi API không?** Không. Enforcement phải ở server.

**Thêm action mới nên làm gì với các role cũ?** Mặc định không cấp; đánh giá nhu cầu, cập nhật chính sách có chủ đích rồi kiểm thử hồi quy.

**Điểm ghi nhớ:** **Least privilege theo action** đòi hỏi mỗi quyền biểu diễn một **thao tác nghiệp vụ rõ ràng**, được cấp cho đúng chủ thể, đúng tài nguyên, tenant, thời điểm và điều kiện. Hệ thống cần tách các thao tác nhạy cảm, **không tự suy quyền giữa các action**, kiểm soát field/hiệu ứng ở server, thu hồi quyền khi không còn cần và kiểm thử cả chức năng lẫn đối tượng.
