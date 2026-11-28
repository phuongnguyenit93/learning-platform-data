# Permission naming — Đặt tên quyền rõ nghĩa, nhất quán và an toàn

> **Chương:** Permission model  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS`  
> **Chủ đề:** Thiết kế **tên permission** để diễn đạt chính xác hành động nghiệp vụ được cấp quyền, hỗ trợ RBAC/ABAC, bảo vệ đối tượng và tenant, thực thi tại server và quản trị chính sách dài hạn.

Một ứng dụng có quyền `document.write`. Khi phát triển tính năng, quyền này được tái sử dụng cho sửa tiêu đề, đổi chủ sở hữu, chia sẻ công khai và xuất bản nội dung. Hệ quả là một biên tập viên vốn chỉ cần sửa bản nháp có thể sử dụng các thao tác rủi ro cao mà hệ thống chưa từng cấp riêng.

Nguyên nhân không chỉ nằm ở mã thực thi, mà còn ở **mô hình đặt tên quyền quá mơ hồ**. Nếu permission không cho biết đang bảo vệ hành động gì, trên loại tài nguyên nào, nhóm phát triển khó viết policy nhất quán, khó rà soát quyền tối thiểu và khó kiểm thử khi bổ sung chức năng mới.

**Permission naming** là việc xây dựng quy ước tên có ý nghĩa, ổn định, phân biệt được các hành động cần bảo vệ. Chẳng hạn:

~~~text
document.readContent
document.updateTitle
document.updateContent
document.approve
document.shareExternal
document.delete
document.exportBulk
~~~

Những tên này **không tự cấp quyền**: chúng là định danh của khả năng yêu cầu một action. Quyết định cuối vẫn phụ thuộc vào **subject, action, resource, context** và policy hiện hành.

Sau bài học, bạn có thể:

- Phân biệt **tên permission**, **role**, **action**, **scope**, **resource identifier** và kết quả `PERMIT`/`DENY`.
- Thiết kế quy ước `resource.action` hoặc `domain.resource.action` phù hợp với nghiệp vụ.
- Chọn mức độ chi tiết của permission để tránh quyền `manage`, `write` hoặc wildcard quá rộng.
- Xây dựng registry permission ổn định; ánh xạ API/field/job tới đúng permission.
- Quản lý tên permission khi rename, tách, hợp nhất, deprecate hoặc thêm action mới mà không tăng quyền ngầm.
- Viết ví dụ TypeScript/SQL và test ngăn nhầm permission, bỏ sót kiểm tra tenant và BOLA/IDOR.

## 1. Permission name là gì, và không phải là gì?

**Permission name** là một **định danh ổn định** mà hệ thống dùng để nhắc đến quyền thực hiện một thao tác đã được định nghĩa.

Ví dụ:

~~~text
permission = document.updateContent
~~~

Tên này có thể được:

- Gắn vào role trong RBAC.
- Ghi trong policy ABAC như một action cần đánh giá.
- Gắn trực tiếp với user/resource trong ACL hoặc relationship policy.
- Sử dụng ở PEP để yêu cầu PDP quyết định.
- Ghi trong audit log để giải thích người dùng đã yêu cầu hành động nào.

Nhưng nó **không mô tả đầy đủ quyết định cấp quyền**. `document.updateContent` không cho biết người nào được sửa, tài liệu nào, thuộc tenant nào, đang khóa hay không.

| Khái niệm | Ví dụ | Ý nghĩa |
|---|---|---|
| **Permission name** | `document.updateContent` | Định danh năng lực được policy quản lý |
| **Action** | “Cập nhật nội dung tài liệu” | Hành vi nghiệp vụ mà API thực sự thực hiện |
| **Role** | `editor` | Nhóm permission được quản lý theo vai trò |
| **Role assignment** | `u17 -> editor@t1` | Ai có vai trò nào và trong phạm vi nào |
| **Resource** | `doc42`, tenant `t1` | Đối tượng cụ thể cần kiểm tra |
| **Context** | `owner=u17`, `locked=false` | Các điều kiện trong thời điểm yêu cầu |
| **Decision** | `PERMIT` hoặc `DENY` | Kết quả đánh giá chính sách trên yêu cầu cụ thể |

**Authentication** xác nhận `subject.id=u17`. Permission name và role giúp **authorization** xác định người đó có thể yêu cầu hành động nào. PEP phải đánh giá tiếp resource và context ở server; permission name không thay thế bước này.

### Quyền không phải tên của một nút giao diện

Một nút “Sửa” có thể thực hiện nhiều action khác nhau. Cũng có thể nhiều màn hình, REST route hoặc GraphQL mutation cùng gọi một action. Permission nên gắn với **ngữ nghĩa bảo mật của nghiệp vụ**, không phụ thuộc vị trí nút trong UI.

## 2. Một quy ước tên permission dễ đọc

Một quy ước thường dùng là:

~~~text
<resource>.<action>
~~~

Khi hệ thống có nhiều bounded context hoặc loại resource trùng tên:

~~~text
<domain>.<resource>.<action>
~~~

Các dấu chấm phân tách thành phần tên, **không mặc nhiên là cơ chế kế thừa**. Ví dụ `document.read` không đồng nghĩa `document.readContent` hay `document.readAll`, trừ khi policy định nghĩa rõ quan hệ đó.

Ví dụ:

| Tên | Diễn giải |
|---|---|
| `document.readSummary` | Đọc thông tin tóm tắt tài liệu |
| `document.readContent` | Đọc nội dung tài liệu |
| `document.updateTitle` | Chỉ cập nhật tiêu đề |
| `document.updateContent` | Cập nhật nội dung |
| `document.approve` | Phê duyệt theo quy trình |
| `document.shareExternal` | Cấp quyền chia sẻ cho người ngoài |
| `document.delete` | Xóa tài liệu |
| `report.exportBulk` | Xuất nhiều báo cáo/tập dữ liệu |
| `tenant.membership.invite` | Mời thành viên vào tenant |
| `tenant.membership.changeRole` | Thay role của thành viên |
| `billing.invoice.refund` | Hoàn tiền hóa đơn/thanh toán theo nghiệp vụ |

Không có một dấu phân cách bắt buộc cho mọi hệ thống. Một số sản phẩm dùng `document:read`, `DOCUMENT_READ` hoặc URI. Chọn **một chuẩn chính**, document ngữ nghĩa, áp dụng nhất quán trong registry, policy, code, DB và audit.

### Quy tắc gợi ý

1. **Resource là danh từ nghiệp vụ**: `document`, `report`, `membership`, `invoice`.
2. **Action là động từ hoặc động từ + đối tượng**: `read`, `approve`, `changeRole`, `exportBulk`.
3. Dùng **tên loại tài nguyên**, không đưa ID resource cụ thể vào permission name.
4. Dùng kiểu chữ nhất quán; ví dụ danh từ tiếng Anh số ít, các thành phần action theo camelCase.
5. Tên mang **ý nghĩa quyền**, không chứa vai trò được cấp, HTTP method hoặc trạng thái cho phép.
6. Tên đã công bố là một **hợp đồng bảo mật**: thay đổi ngữ nghĩa cần review và migration.
7. **Deny by default** với tên không đăng ký hoặc action chưa có policy.

Một registry có thể dùng tên đa tầng `tenant.membership.changeRole`, trong khi ứng dụng nhỏ chỉ cần `membership.changeRole`. Hai kiểu đều hợp lý nếu được quy định và không trùng nghĩa.

## 3. Những tên quyền tốt và những tên quyền dễ gây hiểu nhầm

| Tên mơ hồ hoặc rủi ro | Vì sao chưa tốt | Tên/thiết kế phù hợp hơn |
|---|---|---|
| `write` | Không biết write lên resource nào | `document.updateContent` |
| `document.manage` | Có thể bao gồm update, delete, share, export | Tách từng action nghiệp vụ |
| `document.all` | Không biết phạm vi và quyền mới có tự mở không | Grant tường minh từng permission |
| `admin` | Tên role, không phải hành động nghiệp vụ | `tenant.membership.changeRole` hoặc action quản trị rõ |
| `isOwner` | Thuộc tính/điều kiện, không phải action | `document.updateContent` + điều kiện owner |
| `document.read.doc42` | Đưa ID tài nguyên vào tên permission | `document.readContent` + resource `doc42` tại request |
| `tenantA.document.read` | Hard-code tenant trong định danh permission | `document.readContent` + assignment `tenant=t1` |
| `canChangeStuff` | Không thể audit hoặc kiểm thử chính xác | `document.changeOwner`, `document.updateTitle` |
| `POST_/documents/:id` | Tên gắn với HTTP transport/URL | `document.updateContent` hoặc action thực |
| `document.readOrDelete` | Gộp hai mức rủi ro khác nhau | `document.readContent` và `document.delete` |
| `report.export_v2` | Số phiên bản trong tên nhưng không giải thích ngữ nghĩa | Giữ tên ổn định; version policy/schema riêng |
| `hasMfa` | Điều kiện ngữ cảnh, không phải permission | `payment.refund` + điều kiện MFA |
| `document:permission:write:other` | Ngữ nghĩa không rõ, khó chuẩn hóa | Quy định cấu trúc tên và mô tả hành vi |

Tên riêng lẻ có thể có ngoại lệ nghiệp vụ, nhưng ngoại lệ phải có **định nghĩa rõ**, không dựa trên việc các lập trình viên tự diễn giải khác nhau.

### Không nhầm tên permission với kết quả

`document.delete` là tên quyền cần kiểm tra, không phải “được xóa”. Một người có role gắn permission này vẫn có thể nhận `DENY` nếu tài liệu nằm ở tenant khác, thuộc giai đoạn giữ lại bắt buộc hoặc quy trình chưa cho phép xóa.

## 4. Chọn độ chi tiết: từ CRUD đến action nghiệp vụ

Các tên CRUD như `create`, `read`, `update`, `delete` hữu ích khi các hành động có phạm vi rõ. Nhưng CRUD thường **chưa đủ** cho các chức năng có mức nhạy cảm khác nhau.

Ví dụ:

~~~text
document.readSummary
document.readContent
document.updateTitle
document.updateContent
document.changeOwner
document.approve
document.publish
document.shareExternal
document.exportBulk
document.delete
~~~

Nếu chỉ có `document.read` và `document.write`, khó cấp quyền riêng cho người chỉ cần xem metadata hoặc chỉ được cập nhật tiêu đề.

**Khi nào nên tách permission?**

- Hậu quả khác biệt: sửa nháp khác phê duyệt, xuất bản hoặc xóa.
- Dữ liệu khác biệt: đọc metadata khác đọc trường chứa thông tin cá nhân.
- Phạm vi khác biệt: xem một bản ghi khác export hàng nghìn bản ghi.
- Người chịu trách nhiệm khác biệt: tác giả, reviewer, auditor, người quản trị.
- Điều kiện khác biệt: publish cần tài liệu đã review; shareExternal cần chính sách chia sẻ ngoài tổ chức.
- Kiểm toán/phê duyệt khác biệt: refund, transfer hoặc thay quyền phải được theo dõi kỹ hơn.
- Cần cấp/thu hồi độc lập: nhóm người dùng cần action A nhưng không cần B.

**Khi nào không nên tách quá nhỏ?**

Nếu hai thao tác chỉ là những cách trình bày cùng một action, không có khác biệt thực về dữ liệu, nghĩa vụ, phạm vi hoặc rủi ro, có thể cùng dùng một permission. Ví dụ nút “Lưu” ở desktop và mobile cùng gọi `document.updateTitle` có thể dùng chung action.

**Tiêu chí lựa chọn không phải số lượng permission ít nhất**, mà là quyền tối thiểu có thể quản trị, giải thích và kiểm thử được.

## 5. Ví dụ thiết kế permission catalog cho nền tảng SaaS

Giả sử ứng dụng hỗ trợ tài liệu, báo cáo, thành viên tenant và hóa đơn:

| Resource | Permission | Hành vi được bảo vệ | Ghi chú phạm vi |
|---|---|---|---|
| Tài liệu | `document.list` | Liệt kê tài liệu được phép nhìn thấy | Lọc list/search theo resource |
| Tài liệu | `document.readSummary` | Xem tên, thời điểm tạo, mô tả tóm tắt | Không bao gồm nội dung bí mật |
| Tài liệu | `document.readContent` | Xem nội dung được phép | Phụ thuộc visibility, owner, tenant |
| Tài liệu | `document.updateTitle` | Đổi tiêu đề | Giới hạn trường cập nhật |
| Tài liệu | `document.updateContent` | Sửa nội dung | Có thể chỉ cho owner khi draft |
| Tài liệu | `document.approve` | Phê duyệt bản được giao | Có thể cấm tự duyệt |
| Tài liệu | `document.shareExternal` | Tạo quyền chia sẻ cho người ngoài | Cần chính sách riêng |
| Tài liệu | `document.delete` | Xóa tài liệu | Không suy từ update |
| Tài liệu | `document.downloadAttachment` | Tải tệp đính kèm | Không suy từ readSummary |
| Báo cáo | `report.read` | Xem một báo cáo | Phụ thuộc loại báo cáo |
| Báo cáo | `report.exportBulk` | Xuất nhiều báo cáo | Cần lọc bản ghi/trường |
| Tenant | `tenant.membership.invite` | Mời người vào tenant | Phụ thuộc tenant đang quản trị |
| Tenant | `tenant.membership.changeRole` | Thay role thành viên | Kiểm soát tự nâng quyền |
| Hóa đơn | `invoice.submit` | Gửi hóa đơn vào quy trình duyệt | Người tạo, trạng thái draft |
| Hóa đơn | `invoice.approve` | Phê duyệt hóa đơn được giao | Reviewer khác người tạo |
| Hóa đơn | `invoice.refund` | Hoàn tiền theo quy trình | Yêu cầu kiểm soát chặt |

**Permission catalog** nên bao gồm cả phần giải thích của mỗi tên. Một định danh kiểu `report.exportBulk` nếu không có mô tả phạm vi và dữ liệu đầu ra vẫn có thể bị hiểu sai thành “được xuất tất cả báo cáo trong mọi tenant”.

### Vai trò và permission độc lập

Ví dụ ma trận RBAC:

| Role trong tenant | `document.readContent` | `document.updateContent` | `document.approve` | `report.exportBulk` |
|---|:---:|:---:|:---:|:---:|
| `viewer` | Có điều kiện | Không | Không | Không |
| `editor` | Có điều kiện | Chỉ tài liệu được giao/owner | Không | Không |
| `reviewer` | Có điều kiện | Không mặc định | Với tài liệu được phân công | Không |
| `auditor` | Có điều kiện | Không | Không | Khi có grant/scope phù hợp |
| `tenant_admin` | Theo chính sách truy cập dữ liệu | Không mặc định | Không mặc định | Không mặc định |

“Có điều kiện” có nghĩa **được xem xét cấp quyền** chứ chưa phải `PERMIT` cuối cùng. Ngay cả tenant admin cũng không tự có quyền truy cập mọi dữ liệu nhạy cảm chỉ vì có thể quản lý thành viên.

## 6. Đừng đưa tenant, user ID hoặc resource ID vào tên

Một tên permission mô tả **loại năng lực**. Còn **phạm vi cấp quyền** được quản lý riêng:

~~~text
Permission:
  document.updateContent

Role:
  editor

Role assignment:
  subject=u17
  role=editor
  tenant=t1
  project=p1

Resource:
  document doc42
  tenant=t1
  project=p1
  owner=u17
  status=draft
~~~

Khi đánh giá:

~~~text
ALLOW nếu:
  subject u17 hợp lệ
  AND membership/assignment editor@t1/p1 còn hiệu lực
  AND role có document.updateContent
  AND doc42 thực sự thuộc t1/p1
  AND doc42.ownerId = u17
  AND doc42.status = draft
  AND doc42.locked = false
~~~

Không tạo hàng nghìn permission khác nhau như `document.updateContent.doc42`, `document.updateContent.doc43` cho từng ID. Điều đó khiến quản trị khó mở rộng và biến permission catalog thành danh sách bản ghi tài nguyên.

Để cấp quyền theo đối tượng, lưu **grant/ACL riêng**:

~~~text
grant:
  subject=u17
  permission=document.readContent
  resourceType=document
  resourceId=doc43
  tenantId=t1
  expiresAt=...
~~~

Tương tự, khi có **ReBAC**, quan hệ như `memberOf(group-7)` hoặc `groupCanRead(doc43)` là dữ kiện dùng trong policy; permission name không cần chứa ID của mọi cạnh quan hệ.

### Scope không phải suffix ngẫu hứng

Tên `document.readOwn` và `document.readAny` có thể có ích **nếu hệ thống coi đây là hai quyền nghiệp vụ độc lập**, nhưng cần định nghĩa cẩn thận: “Own” là owner theo DB nào? “Any” là mọi tài liệu của tenant hay mọi tenant? Một cách khác là giữ `document.readContent` và mô tả scope/condition riêng trong policy.

Cả hai mô hình đều có thể được dùng; điều quan trọng là **không để hậu tố tên thay thế việc kiểm tra owner/tenant ở server**.

## 7. Quy ước động từ, thì và tính ổn định ngữ nghĩa

Một permission nên đặt theo **hành động yêu cầu**, không phải theo danh từ chỉ trạng thái:

| Nên cân nhắc | Thay vì | Vì sao |
|---|---|---|
| `document.approve` | `document.approved` | Quyền thực hiện hành động, không phải cờ trạng thái |
| `membership.changeRole` | `membership.isAdmin` | Action thay role khác điều kiện role hiện tại |
| `invoice.refund` | `invoice.refunded` | Hành động khác trạng thái sau thực thi |
| `document.shareExternal` | `document.isPublic` | Chia sẻ và tình trạng public không đồng nghĩa |
| `document.readContent` | `document.content` | Tên có động từ rõ ràng |
| `report.exportBulk` | `report.canExport` | Không biến tên quyền thành kết quả boolean |

Một số tổ chức quy định động từ ở đầu như `read.document`. Nếu toàn hệ thống nhất quán, cách này vẫn có thể vận hành. Tuy nhiên, đặt resource trước có lợi khi nhóm các action theo loại tài nguyên trong catalog và audit.

### Tránh đổi tên vì lý do trình bày

Nếu UI đổi chữ “Duyệt” thành “Phê chuẩn”, không nhất thiết đổi permission `document.approve`. Tên permission là **khóa kỹ thuật và hợp đồng chính sách**; nhãn đa ngôn ngữ hiển thị cho người quản trị nên nằm ở metadata riêng.

Mẫu catalog:

~~~yaml
name: document.approve
description: Cho phép phê duyệt tài liệu đã qua kiểm tra theo quy trình
resourceType: document
action: approve
sensitivity: high
ownerTeam: document-workflow
default: DENY
~~~

Đây là schema **minh họa**, không phải metadata của bài học. Không nên tạo tên mới chỉ vì nhóm sản phẩm đổi câu chữ hiển thị.

## 8. Permission name và HTTP route phải được ánh xạ tường minh

HTTP method là cách truyền request; không phải tên quyền.

| Giao diện | Action nghiệp vụ | Permission kiểm tra |
|---|---|---|
| `GET /tenants/:t/documents` | Liệt kê tài liệu | `document.list` |
| `GET /tenants/:t/documents/:id` | Xem nội dung | `document.readContent` |
| `GET /tenants/:t/documents/:id/summary` | Xem tóm tắt | `document.readSummary` |
| `PATCH /tenants/:t/documents/:id/title` | Đổi tiêu đề | `document.updateTitle` |
| `PATCH /tenants/:t/documents/:id/content` | Đổi nội dung | `document.updateContent` |
| `POST /tenants/:t/documents/:id/approve` | Duyệt | `document.approve` |
| `POST /tenants/:t/documents/:id/share-external` | Chia sẻ ra ngoài | `document.shareExternal` |
| `POST /tenants/:t/reports/export` | Xuất báo cáo | `report.exportBulk` |
| `DELETE /tenants/:t/documents/:id` | Xóa | `document.delete` |
| `PATCH /tenants/:t/memberships/:id/role` | Thay role thành viên | `tenant.membership.changeRole` |

`POST` cho export có ý nghĩa **đọc và trích xuất dữ liệu**, trong khi `POST` cho approve làm **thay đổi trạng thái nghiệp vụ**. Cả hai cần permission khác nhau.

**API mới phải khai báo permission ngay khi thiết kế.** Nếu sau này thêm route publish, không được mặc nhiên dùng `document.updateContent` chỉ vì đều là thao tác ghi.

### Endpoint PATCH dùng chung nhiều field

Một endpoint như `PATCH /documents/:id` có thể cho phép sửa `title`, `content`, `ownerId` và `visibility`. Nếu middleware chỉ kiểm tra `document.updateTitle` rồi lấy toàn bộ body để cập nhật, người dùng có thể đổi owner hoặc bật chia sẻ trái phép.

Có thể:

- Tách endpoint theo action; hoặc
- Ánh xạ từng trường thay đổi sang **tập permission bắt buộc** và kiểm tra tất cả trước khi ghi.

Nếu không thể xác định một field thuộc action hợp lệ, **từ chối thay đổi field đó** theo allowlist, không dùng quyền gần giống nhất để cho qua.

## 9. Quyền đọc, liệt kê, tìm kiếm, download và export không giống nhau

Một nhóm quyền dễ bị đặt tên quá rộng là quyền đọc:

~~~text
document.list
document.search
document.readSummary
document.readContent
document.downloadAttachment
report.exportBulk
~~~

Những action này có điểm khác:

- **List/search** có thể làm lộ ID, tên, count, facet hoặc snippet dù không trả toàn bộ nội dung.
- **ReadSummary** có thể chỉ trả metadata đã được phép.
- **ReadContent** mở nội dung một đối tượng.
- **DownloadAttachment** có thể phát hành URL ký hoặc truyền file với thời hạn riêng.
- **ExportBulk** có thể gom hàng nghìn bản ghi, nhiều trường và tạo file lưu lâu.

Không phải hệ thống nào cũng cần permission riêng cho `list` và `search`; nhưng nếu chính sách/độ nhạy khác, tách chúng giúp kiểm soát tốt hơn. Quyền xem một tài liệu **không suy ra** quyền export toàn bộ tenant.

Nếu API dùng `document.readContent` cho nhiều trường đầu ra, PEP phải áp điều kiện **field-level authorization hoặc projection** nếu có dữ liệu nhạy cảm hơn phần còn lại.

## 10. Wildcard, permission group và nguy cơ tự tăng quyền

Giả sử role `editor` được cấp:

~~~text
document.*
~~~

Khi hệ thống mới có `document.readContent` và `document.updateContent`, wildcard có thể trông thuận tiện. Nhưng nếu bổ sung `document.delete` và `document.shareExternal`, cùng wildcard có thể tự động cấp hai action mới.

**Đây là rủi ro permission drift**: quyền của người dùng tăng mà không thay đổi role assignment.

Các phương án:

1. **Permission tường minh:** lưu tập như `document.readContent`, `document.updateContent`.
2. **Permission group tường minh:** nhóm `document_editor_capabilities` gồm danh sách đã review; khi thêm thành viên phải tạo diff và phê duyệt.
3. **Wildcard có kiểm soát:** chỉ dành cho vai trò rất đặc biệt, với policy rõ, cảnh báo và review mỗi khi catalog thay đổi.

Không nên triển khai kiểm tra quyền dạng:

~~~ts
// SAI: prefix-match có thể cấp cả action tương lai.
function hasPermissionUnsafe(grants: string[], requested: string) {
  return grants.some(grant =>
    grant.endsWith("*")
      ? requested.startsWith(grant.slice(0, -1))
      : requested === grant
  );
}
~~~

Nếu muốn cho phép một scope rộng, phải xác định đúng **ngữ nghĩa và điều kiện** của scope, không để mọi chuỗi cùng tiền tố tự thành quyền.

### Không suy quyền từ tên

`document.updateContent` và `document.delete` bắt đầu cùng tiền tố nhưng **không có quan hệ cấp quyền tự động**. `report.read` không tự cho phép `report.exportBulk`. Nếu hệ thống có quan hệ permission implication như `manage -> read`, quan hệ đó phải được khai báo rõ và kiểm thử; **đừng dùng `startsWith` hoặc `includes` trên tên để suy quyền**.

## 11. Xây dựng registry tên permission có kiểu bằng TypeScript

Ví dụ tạo catalog **nguồn duy nhất** để hạn chế lỗi gõ chuỗi và tránh action lạ được cấp ngầm:

~~~ts
const PERMISSIONS = {
  DOCUMENT_LIST: "document.list",
  DOCUMENT_READ_SUMMARY: "document.readSummary",
  DOCUMENT_READ_CONTENT: "document.readContent",
  DOCUMENT_UPDATE_TITLE: "document.updateTitle",
  DOCUMENT_UPDATE_CONTENT: "document.updateContent",
  DOCUMENT_APPROVE: "document.approve",
  DOCUMENT_SHARE_EXTERNAL: "document.shareExternal",
  DOCUMENT_DELETE: "document.delete",
  DOCUMENT_DOWNLOAD_ATTACHMENT: "document.downloadAttachment",
  REPORT_READ: "report.read",
  REPORT_EXPORT_BULK: "report.exportBulk",
  MEMBERSHIP_INVITE: "tenant.membership.invite",
  MEMBERSHIP_CHANGE_ROLE: "tenant.membership.changeRole"
} as const;

type Permission = typeof PERMISSIONS[keyof typeof PERMISSIONS];

const ALL_PERMISSION_NAMES = new Set<string>(
  Object.values(PERMISSIONS)
);

function parsePermissionName(value: unknown): Permission | null {
  if (typeof value !== "string") return null;
  if (!ALL_PERMISSION_NAMES.has(value)) return null;
  return value as Permission;
}
~~~

**Tại sao cần cả runtime validation?** TypeScript bảo vệ giá trị ở lúc biên dịch, không ngăn API/DB đưa vào chuỗi bất kỳ. Nếu nhận `document.administrateEverything` mà registry không biết, hệ thống **không được gán mặc định một permission có quyền cao**.

Ví dụ metadata để code review:

~~~ts
type PermissionDefinition = {
  name: Permission;
  resourceType: "document" | "report" | "membership";
  description: string;
  sensitivity: "normal" | "high";
};

const PERMISSION_CATALOG: PermissionDefinition[] = [
  {
    name: PERMISSIONS.DOCUMENT_UPDATE_TITLE,
    resourceType: "document",
    description: "Đổi tiêu đề tài liệu theo policy",
    sensitivity: "normal"
  },
  {
    name: PERMISSIONS.DOCUMENT_APPROVE,
    resourceType: "document",
    description: "Phê duyệt tài liệu được phân công",
    sensitivity: "high"
  },
  {
    name: PERMISSIONS.MEMBERSHIP_CHANGE_ROLE,
    resourceType: "membership",
    description: "Thay vai trò thành viên trong tenant",
    sensitivity: "high"
  }
];
~~~

Một catalog đầy đủ cần có entry cho **mọi** permission được hỗ trợ và được kiểm tra bằng test. Đoạn trên chỉ lấy ba mục để minh họa metadata.

### Quy định cú pháp tên

Có thể kiểm định tên theo quy ước. Ví dụ hỗ trợ hai hoặc ba thành phần ngăn bởi dấu chấm và action camelCase:

~~~ts
const PERMISSION_NAME_PATTERN =
  /^[a-z][A-Za-z0-9]*(?:\.[a-z][A-Za-z0-9]*){1,2}$/;

function hasValidNameSyntax(value: string): boolean {
  return PERMISSION_NAME_PATTERN.test(value);
}
~~~

**Cú pháp hợp lệ chưa phải permission hợp lệ**. `document.deleteAll` có thể khớp regex nhưng nếu không được registry công bố thì vẫn không có quyền. Cần kiểm tra **cả cú pháp lẫn membership trong registry**, và nên dựa vào registry trong quyết định an toàn.

## 12. Policy evaluation: tên quyền là điều kiện cần, chưa đủ

Giả sử tenant `t1` có `u17` là editor, tài liệu `doc42` do `u17` sở hữu, chưa khóa. Với permission `document.updateTitle`, PDP cần kiểm tra:

~~~text
PERMIT nếu:
  authenticatedSubject.id = u17
  AND account.active = true
  AND membership.userId = u17
  AND membership.tenantId = doc42.tenantId
  AND membership.active = true
  AND rolePermissions(editor) có document.updateTitle
  AND doc42.ownerId = u17
  AND doc42.status = draft
  AND doc42.locked = false

Ngược lại: DENY.
~~~

Vai trò và permission có thể đến từ RBAC; điều kiện owner/locked là ABAC hoặc object-level; tenant scope ngăn quyền ở tổ chức này bị dùng tại tổ chức khác.

### Ví dụ TypeScript đánh giá quyết định

~~~ts
type Role = "viewer" | "editor" | "reviewer" | "tenant_admin";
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
  status: "draft" | "submitted" | "approved";
  locked: boolean;
};

type Decision = {
  effect: "PERMIT" | "DENY";
  reason: string;
};

const ROLE_PERMISSIONS: Record<Role, ReadonlySet<Permission>> = {
  viewer: new Set([
    PERMISSIONS.DOCUMENT_READ_SUMMARY,
    PERMISSIONS.DOCUMENT_READ_CONTENT
  ]),
  editor: new Set([
    PERMISSIONS.DOCUMENT_READ_CONTENT,
    PERMISSIONS.DOCUMENT_UPDATE_TITLE,
    PERMISSIONS.DOCUMENT_UPDATE_CONTENT
  ]),
  reviewer: new Set([
    PERMISSIONS.DOCUMENT_READ_CONTENT,
    PERMISSIONS.DOCUMENT_APPROVE
  ]),
  tenant_admin: new Set([
    PERMISSIONS.MEMBERSHIP_INVITE,
    PERMISSIONS.MEMBERSHIP_CHANGE_ROLE
  ])
};

function decideDocumentTitleUpdate(
  subject: Subject,
  membership: Membership | null,
  document: Document,
  requestedTenantId: string
): Decision {
  if (subject.suspended) {
    return { effect: "DENY", reason: "ACCOUNT_SUSPENDED" };
  }
  if (!membership?.active || membership.userId !== subject.id) {
    return { effect: "DENY", reason: "NO_ACTIVE_MEMBERSHIP" };
  }
  if (
    membership.tenantId !== requestedTenantId ||
    document.tenantId !== requestedTenantId
  ) {
    return { effect: "DENY", reason: "TENANT_MISMATCH" };
  }
  const hasGrant = ROLE_PERMISSIONS[membership.role]?.has(
    PERMISSIONS.DOCUMENT_UPDATE_TITLE
  ) === true;
  if (!hasGrant) {
    return { effect: "DENY", reason: "PERMISSION_NOT_GRANTED" };
  }
  if (document.ownerId !== subject.id ||
      document.status !== "draft" ||
      document.locked) {
    return { effect: "DENY", reason: "RESOURCE_NOT_WRITABLE" };
  }
  return { effect: "PERMIT", reason: "OWNER_DRAFT_TITLE_UPDATE" };
}
~~~

Đây là policy minh họa, không phải quy tắc bắt buộc cho mọi doanh nghiệp. Nếu tenant admin được phép sửa tiêu đề, phải **cấp action và điều kiện đó tường minh**. Không tự coi role admin có tất cả permission.

**Giá trị `membership.role`, `document.ownerId` và `document.locked` phải do server tải từ nguồn có thẩm quyền.** Nếu client tự gửi `role=editor` hoặc `ownerId=u17`, policy không được dùng chúng làm căn cứ.

### Đường kiểm tra quyền phải rõ ràng

~~~mermaid
flowchart TD
    A[Client yêu cầu đổi title] --> B[PEP xác định document.updateTitle]
    B --> C[Authentication lấy subject]
    C --> D[PIP tải membership và document theo tenant]
    D --> E[PDP kiểm registry permission + role grants + ABAC]
    E --> F{PERMIT cuối cùng?}
    F -- Không --> G[PEP chặn]
    F -- Có --> H[PEP chỉ nhận trường title]
    H --> I[DB cập nhật có điều kiện]
    I --> J[Audit outcome]
    G --> J
~~~

## 13. Khi một request tác động nhiều permission

Đôi khi một endpoint cần kiểm tra **nhiều hành động**:

~~~json
{
  "title": "Tên mới",
  "ownerId": "u18",
  "visibility": "public"
}
~~~

Nếu đây là một PATCH tổng quát, thay đổi trên có thể đòi:

~~~text
document.updateTitle
document.changeOwner
document.shareExternal
~~~

**Không được** kiểm tra `document.updateTitle` rồi ghi toàn bộ body. Có hai lựa chọn an toàn:

1. **Endpoint chuyên biệt theo action:** `PATCH /documents/:id/title` chỉ nhận `title`.
2. **Endpoint tổng quát có field-to-permission map:** xác định các trường thay đổi, yêu cầu đầy đủ các permission tương ứng, và từ chối field không được hỗ trợ.

Cách ánh xạ:

~~~ts
const FIELD_PERMISSION = {
  title: PERMISSIONS.DOCUMENT_UPDATE_TITLE,
  content: PERMISSIONS.DOCUMENT_UPDATE_CONTENT,
  // ownerId và visibility cần action riêng được định nghĩa trong registry.
} as const;

function unknownFieldIsForbidden(field: string): boolean {
  return !(field in FIELD_PERMISSION);
}
~~~

Đoạn code chỉ minh họa tư tưởng, không phải bộ kiểm tra PATCH đầy đủ. Production phải so sánh những field thực sự thay đổi, validate schema, kiểm tenant/object/field-level policy và thực thi atomically khi nghiệp vụ yêu cầu. Với field nhạy cảm chưa được hỗ trợ, **từ chối**, không mặc định dùng `document.updateContent`.

## 14. Lưu permission catalog, role grants và scope trong database

Có thể tách ba loại dữ liệu:

~~~text
permissions(permission_key, resource_type, action, description, status)
role_permissions(role_key, permission_key)
user_role_assignments(user_id, tenant_id, role_key, active, expires_at)
documents(id, tenant_id, owner_id, status, locked, ...)
~~~

Thiết kế khuyến nghị:

- `permission_key` là **định danh duy nhất**, có unique constraint.
- `role_permissions` tham chiếu khóa permission có tồn tại; không cho ghi chuỗi permission bất kỳ.
- `user_role_assignments` ràng buộc user với đúng tenant và role đang hiệu lực.
- `documents.tenant_id` và các thuộc tính resource được lấy từ dữ liệu thực.
- Quyền sửa `permissions` hoặc `role_permissions` là quyền quản trị nhạy cảm, không cho user tự ghi trực tiếp.

Ví dụ SQL tra permission tiềm năng theo role:

~~~sql
-- $1: userId từ phiên đã xác thực
-- $2: tenantId đã parse
-- $3: tên permission hợp lệ từ registry server
SELECT EXISTS (
  SELECT 1
  FROM user_role_assignments AS a
  JOIN role_permissions AS rp
    ON rp.role_key = a.role_key
  JOIN permissions AS p
    ON p.permission_key = rp.permission_key
  WHERE a.user_id = $1
    AND a.tenant_id = $2
    AND a.active = TRUE
    AND (a.expires_at IS NULL OR a.expires_at > CURRENT_TIMESTAMP)
    AND p.permission_key = $3
    AND p.status = 'active'
) AS has_permission;
~~~

Kết quả `has_permission=true` chỉ là **một điều kiện**. Nó không chứng minh người gọi được sửa bất kỳ tài liệu nào, vì truy vấn chưa xét tenant của tài liệu, owner, trạng thái khóa và các ràng buộc nghiệp vụ.

### Truy vấn bảo vệ action khi ghi

Giả sử yêu cầu đổi tiêu đề, câu SQL cần kiểm tra quyền và điều kiện tài liệu ngay lúc cập nhật:

~~~sql
-- $1: title mới đã validate
-- $2: documentId từ route đã parse
-- $3: tenantId từ route đã parse
-- $4: actorId từ phiên đã xác thực
UPDATE documents AS d
SET title = $1
WHERE d.id = $2
  AND d.tenant_id = $3
  AND d.owner_id = $4
  AND d.status = 'draft'
  AND d.locked = FALSE
  AND EXISTS (
    SELECT 1
    FROM user_role_assignments AS a
    JOIN role_permissions AS rp
      ON rp.role_key = a.role_key
    JOIN permissions AS p
      ON p.permission_key = rp.permission_key
    JOIN users AS u
      ON u.id = a.user_id
    WHERE a.user_id = $4
      AND a.tenant_id = d.tenant_id
      AND a.active = TRUE
      AND (a.expires_at IS NULL OR a.expires_at > CURRENT_TIMESTAMP)
      AND u.suspended = FALSE
      AND p.permission_key = 'document.updateTitle'
      AND p.status = 'active'
  )
RETURNING d.id;
~~~

Trong SQL, `'document.updateTitle'` phải là **permission đã được registry định nghĩa**, không phải chuỗi do client tự chọn. Câu lệnh chỉ sửa `title`, tránh mass assignment.

Với cập nhật role/permission và dữ liệu ở các giao dịch đồng thời, cần thiết kế transaction isolation, locking hoặc cơ chế đồng bộ phù hợp nếu yêu cầu thu hồi quyền có hiệu lực tức thời. Guard ngay tại thời điểm ghi giảm rủi ro **TOCTOU**, không tự giải quyết mọi vấn đề nhất quán phân tán.

## 15. Tên permission, OAuth scope và service account

Trong API sử dụng OAuth, access token có thể chứa scope:

~~~text
documents.read
documents.write
~~~

**OAuth scope không nhất thiết là permission nghiệp vụ nội bộ.** Scope có thể giới hạn hành động một client được yêu cầu, nhưng chưa xác nhận user có quyền trên `doc42` ở tenant `t1`.

Có thể ánh xạ:

~~~text
Token/client scope: documents.write
Internal permission: document.updateTitle
Resource/ABAC: owner=u17, tenant=t1, status=draft
Final decision: PERMIT hoặc DENY
~~~

Nếu hệ thống chọn dùng tên permission giống OAuth scope, vẫn phải **định nghĩa hợp đồng và phạm vi riêng** cho từng lớp. Không tự coi scope `documents.write` cho phép `document.delete` hoặc `document.changeOwner`.

### Service account

Dịch vụ `search-indexer` có thể cần `document.readForIndex` trên tài liệu được phép lập chỉ mục, nhưng không cần `document.shareExternal` hoặc `document.delete`. Đặt tên permission dịch vụ theo **mục đích thật** và scope chặt để tránh tài khoản máy có quyền quá rộng.

Khi service hành động thay người dùng, cần kiểm soát:

- Service identity và quyền thực hiện loại thao tác.
- Actor gốc/ủy quyền hợp lệ và resource scope.
- Tenant, thời hạn và điều kiện nghiệp vụ.
- Không sử dụng đặc quyền mạnh của service làm cách vượt qua quyền của user (**confused deputy**).

Không nên tạo tên kiểu `system.superAdminEverything` như một lối tắt, trừ khi đó là khả năng quản trị đặc biệt được thiết kế riêng với bảo vệ tương xứng.

## 16. Versioning và đổi tên permission không làm mở quyền

Tên permission có thể xuất hiện trong role assignments, token, policy, DB, cache, test, audit và API. Việc đổi tên vì thế là **migration bảo mật**, không chỉ refactor chuỗi.

Giả sử hệ thống đang dùng:

~~~text
document.write
~~~

và muốn thay bằng:

~~~text
document.updateTitle
document.updateContent
document.changeOwner
~~~

Không nên tự đổi mọi `document.write` thành **cả ba permission mới**. Điều đó có thể làm tăng quyền ngoài mục đích ban đầu.

Một lộ trình an toàn:

1. **Phân tích ngữ nghĩa cũ:** `document.write` thực sự cho phép những gì, ở route nào?
2. **Định nghĩa các permission mới** với hợp đồng rõ ràng; mặc định DENY.
3. **Lập bảng tương thích có kiểm soát:** role nào thực sự cần updateTitle, updateContent, changeOwner.
4. **Review delta quyền:** kiểm tra role và service có nhận thêm action mới không.
5. **Triển khai PEP kiểm đúng action mới** trên mọi endpoint tương ứng.
6. **Migration grants tường minh:** thêm từng permission cho đúng role và tenant/scope.
7. **Có giai đoạn tương thích nếu cần**, nhưng không duy trì alias “legacy write -> mọi action mới” vô thời hạn.
8. **Audit/version hóa** thời điểm policy thay đổi; test hồi quy trước và sau deploy.
9. **Thu hồi permission cũ** khi không còn sử dụng; kiểm tra cache, token và job tồn dư.

### Rename thuần túy hay thay đổi ngữ nghĩa?

| Thay đổi | Ví dụ | Cách xử lý |
|---|---|---|
| **Đổi tên không đổi ngữ nghĩa** | `doc.read` -> `document.readContent` cùng phạm vi chính xác | Có thể mapping một–một, migration kiểm thử |
| **Tách một quyền rộng** | `document.write` -> updateTitle + updateContent + changeOwner | Không cấp tất cả tự động; review từng role |
| **Hợp nhất các quyền** | `document.readTitle` + `document.readSummary` thành một action mới | Kiểm rằng tập dữ liệu mới không rộng hơn quyền cũ |
| **Thêm action** | `document.shareExternal` | Mặc định DENY với role cũ |
| **Thay đổi phạm vi** | read theo owner thành read cả tenant | Đây là thay đổi bảo mật, cần policy mới, review và test |

Không đưa `v2` vào tên chỉ để chỉ một policy revision; hãy lưu **policyVersion** tách biệt nếu cùng ngữ nghĩa. Nếu hành động mới có **ngữ nghĩa bảo mật khác**, tạo permission mới là hợp lý, thay vì âm thầm giữ tên cũ nhưng đổi phạm vi.

### Alias nguy hiểm

Một alias phục vụ tương thích có thể vô tình duy trì quyền rộng:

~~~text
legacy.document.write -> document.*
~~~

Cần tránh ánh xạ “một quyền cũ sang mọi quyền tương lai”. Nếu bắt buộc có alias, dùng **bản đồ được review, giới hạn thời gian và version**, và kiểm tra không cấp thêm action nhạy cảm.

## 17. Quản lý quyền tạo/chỉnh sửa catalog và quyền cấp grant

Permission naming liên quan trực tiếp đến **quản trị chính sách**:

- Ai được tạo tên mới?
- Ai duyệt nội dung mô tả và phân loại nhạy cảm?
- Ai được thêm permission vào role?
- Ai có quyền cấp role cho user trong tenant?
- Ai được khai báo wildcard hoặc quy tắc suy quyền?
- Ai được đổi permission mapping ở endpoint?
- Ai có quyền đổi alias/compatibility mapping?

Một user có quyền sửa nội dung tài liệu **không được tự đăng ký `document.delete` rồi gán cho mình**. Một tenant admin cũng không nhất thiết có quyền sửa hệ thống catalog toàn cục.

Trong kiến trúc **PAP/PEP/PDP/PIP**:

- **PAP** quản lý catalog, role–permission mapping, policy version và quy trình duyệt.
- **PEP** ánh xạ request thành permission/action cần kiểm tra ở server.
- **PIP** lấy role, membership, resource, owner/tenant và context đáng tin.
- **PDP** đánh giá policy, trả quyết định cuối.
- **Audit** ghi request, action/permission, policy version, kết quả quyết định và kết quả thực thi.

Sơ đồ:

~~~mermaid
flowchart TD
    A[Request từ user hoặc service] --> B[PEP chọn permission canonical]
    B --> C[PIP tải role membership resource context]
    D[PAP cung cấp catalog và policy version] --> E[PDP đánh giá]
    C --> E
    E --> F{PERMIT cuối cùng?}
    F -- Không --> G[PEP từ chối]
    F -- Có --> H[PEP thực thi đúng action]
    H --> I[Data layer kiểm điều kiện]
    G --> J[Audit]
    I --> J
~~~

Chính sách quản trị **role grants** và **permission catalog** cũng phải có kiểm tra quyền riêng; đây là cách ngăn **privilege escalation qua self-grant**.

## 18. Kiểm thử permission naming và thực thi end-to-end

**Naming test** giúp phát hiện lỗi cấu hình. **Authorization test** chứng minh permission được áp đúng resource/action/tenant tại server.

| Ca kiểm thử | Kết quả mong đợi |
|---|---|
| Tất cả permission names đúng quy ước cú pháp | PASS hoặc báo tên sai rõ ràng |
| Catalog có tên trùng hoặc mô tả xung đột | FAIL trước deploy |
| API dùng tên permission không tồn tại trong registry | FAIL build/test hoặc DENY runtime |
| Role `editor` có `document.updateTitle` nhưng không có `document.delete` | Delete bị DENY |
| Action mới `document.shareExternal` chưa cấp cho role nào | DENY mặc định |
| Registry hỗ trợ alias cũ | Không ánh xạ sang action mới ngoài phạm vi được duyệt |
| `document.readContent` bị dùng cho export toàn tenant | Bị phát hiện là mapping không đúng |
| Client gửi `permission=document.delete` trong body | Không thay đổi action server đã xác định |
| Client gửi `ownerId=u17` để xin quyền | Không làm tăng quyền |
| Editor tenant t1 sửa tài liệu t2 | DENY dù có tên permission đúng |
| Editor t1 sửa tài liệu không thuộc mình | DENY theo object-level |
| Editor t1 sửa tài liệu đang khóa | DENY theo ABAC |
| Nút UI bị ẩn nhưng API được gọi trực tiếp | PEP vẫn chặn đúng quyền |
| Endpoint PATCH nhiều field | Chặn field ngoài permission cho phép |
| Batch/export chứa bản ghi không có quyền | Không trả hoặc thay đổi dữ liệu trái quyền |
| Tái sử dụng ALLOW cached của action khác | Không cấp quyền |
| Cập nhật role/permission rồi thu hồi | Cache hết hiệu lực theo thiết kế |
| Quyết định `PERMIT` nhưng DB không ghi được | Audit không ghi thao tác thành công giả |
| Policy engine/PIP không khả dụng | Không fail-open |

### Unit test catalog bằng Jest

~~~ts
test("permission catalog không trùng tên", () => {
  const names = Object.values(PERMISSIONS);
  expect(new Set(names).size).toBe(names.length);
});

test("permission names có cú pháp đã thống nhất", () => {
  for (const value of Object.values(PERMISSIONS)) {
    expect(hasValidNameSyntax(value)).toBe(true);
  }
});

test("unknown permission không tự hợp lệ", () => {
  expect(parsePermissionName("document.unknownAction")).toBeNull();
  expect(parsePermissionName("document.*")).toBeNull();
});

test("role editor không có delete", () => {
  expect(
    ROLE_PERMISSIONS.editor.has(PERMISSIONS.DOCUMENT_DELETE)
  ).toBe(false);
});

test("permission updateTitle không cấp exportBulk", () => {
  expect(
    ROLE_PERMISSIONS.editor.has(PERMISSIONS.REPORT_EXPORT_BULK)
  ).toBe(false);
});
~~~

### Unit test quyết định theo object/tenant

~~~ts
const u17: Subject = { id: "u17", suspended: false };
const memberT1: Membership = {
  userId: "u17",
  tenantId: "t1",
  role: "editor",
  active: true
};
const doc42: Document = {
  id: "doc42",
  tenantId: "t1",
  ownerId: "u17",
  status: "draft",
  locked: false
};

expect(decideDocumentTitleUpdate(
  u17, memberT1, doc42, "t1"
).effect).toBe("PERMIT");

expect(decideDocumentTitleUpdate(
  u17, memberT1, { ...doc42, ownerId: "u18" }, "t1"
).effect).toBe("DENY");

expect(decideDocumentTitleUpdate(
  u17, memberT1, { ...doc42, tenantId: "t2" }, "t1"
).effect).toBe("DENY");

expect(decideDocumentTitleUpdate(
  u17, memberT1, { ...doc42, locked: true }, "t1"
).effect).toBe("DENY");
~~~

**Bài test catalog không thay thế test API.** Cần gọi endpoint thật, thay ID resource, tenant, body và field; xác minh status/response/DB, kể cả đường GraphQL, job, export và cache. Với yêu cầu bị từ chối, phải kiểm tra **không có tác động trái phép** xảy ra.

## 19. Bài tập thiết kế permission naming cho sản phẩm

Một hệ thống quản lý hợp đồng có các chức năng:

~~~text
Xem danh sách hợp đồng
Đọc nội dung hợp đồng
Sửa tiêu đề
Sửa điều khoản
Gửi hợp đồng đi duyệt
Phê duyệt hợp đồng được giao
Gửi link hợp đồng cho đối tác ngoài tenant
Tải file PDF của một hợp đồng
Xuất hàng loạt hợp đồng
Xóa hợp đồng
Quản lý role thành viên
~~~

Giả sử có bốn role `viewer`, `drafter`, `approver` và `tenant_admin`, tất cả đều được gán **theo tenant**.

**Câu hỏi:**

1. Hãy đề xuất ít nhất tám tên permission theo một quy ước thống nhất.
2. Tại sao không nên dùng mỗi `contract.read` và `contract.write`?
3. `drafter` cần sửa tiêu đề và điều khoản của hợp đồng mình soạn. Có nên cấp `contract.approve` không?
4. Một `approver` được quyền duyệt hợp đồng được giao. Có tự được quyền xóa hợp đồng không?
5. Permission `contract.downloadPdf` có tự đồng nghĩa `contract.exportBulk` không?
6. Nếu `tenant_admin` chỉ quản lý thành viên, permission nào cần được cấp thay vì `contract.manage`?
7. Người dùng `u17` có `contract.updateClause` trong tenant A. Tên permission đó có dùng được ở tenant B không, và kết quả authorization nên thế nào?
8. Một PATCH sửa `title` kèm `ownerId`. Hệ thống cần kiểm tra tên quyền và dữ liệu cập nhật ra sao?
9. Legacy permission `contract.manage` đang được gán cho `drafter`. Khi tách thành quyền mới, có nên tự gán cả approve/delete/export không?
10. Nếu permission mới `contract.shareExternal` được thêm vào registry sau rollout, các role cũ có nên được cấp theo wildcard không?
11. Audit nên ghi những gì khi một tài liệu bị từ chối vì người dùng không phải owner?
12. Trong kiểm thử, tại sao cần thay resource ID và tenant dù tên permission đã được kiểm tra đúng?

**Đáp án gợi ý:**

1. Ví dụ `contract.list`, `contract.readContent`, `contract.updateTitle`, `contract.updateClause`, `contract.submitForApproval`, `contract.approve`, `contract.shareExternal`, `contract.downloadPdf`, `contract.exportBulk`, `contract.delete` và `tenant.membership.changeRole`.
2. Vì đọc danh sách, tải file, xuất hàng loạt, sửa điều khoản, phê duyệt và xóa khác nhau về rủi ro và điều kiện.
3. **Không.** Soạn và phê duyệt là trách nhiệm khác nhau, có thể cần separation of duties.
4. **Không.** Permission approve không suy ra delete.
5. **Không.** Download một file và export hàng loạt có scope/hệ quả khác nhau.
6. `tenant.membership.invite` và `tenant.membership.changeRole` với điều kiện quản trị phù hợp.
7. Tên permission là loại năng lực có thể tái sử dụng, nhưng **assignment ở tenant A không cấp quyền tại B**; PDP phải từ chối nếu không có grant B hợp lệ.
8. Kiểm quyền cập nhật title; `ownerId` cần action riêng hoặc phải bị từ chối; chỉ ghi các trường được phép.
9. **Không.** Cần review quyền hiệu lực thực tế của role cũ và migration có chủ đích cho từng action mới.
10. **Không.** Action mới mặc định bị từ chối cho đến khi cấp tường minh.
11. Actor, action canonical, resource ID, tenant, policy version, decision/reason và enforcement outcome khi cần; không ghi token hoặc nội dung hợp đồng.
12. Vì tên permission đúng chỉ chứng minh action đã được nhận diện; vẫn có thể bị lỗ hổng BOLA/IDOR hoặc truy cập chéo tenant nếu PEP thiếu kiểm tra đối tượng.

### Câu hỏi tự kiểm tra

**Permission name có phải quyết định ALLOW không?** Không. Nó là định danh quyền/hành động cần kiểm tra; PDP mới quyết định từ subject, resource và context.

**Có nên đưa `tenantId` vào permission name không?** Thường không; tenant là scope của assignment/request. Nếu một hệ thống có ngoại lệ, phải giải thích rõ và tránh nhân bản catalog theo dữ liệu.

**Có thể dùng `startsWith("document.")` để cấp mọi action document không?** Không, vì action mới có thể tự được cấp mà chưa qua review.

**Đổi tên permission có đơn giản là find-and-replace không?** Không. Đây có thể là thay đổi hợp đồng bảo mật liên quan role, DB, policy, API, cache và token.

**Đã có `document.readContent` thì mặc nhiên có `document.exportBulk`?** Không. Phải có policy rõ cho export và scope dữ liệu.

## 20. Checklist quy ước Permission naming

- [ ] Đã thống nhất `resource.action` hoặc `domain.resource.action`, kiểu chữ và cách phân tách từ.
- [ ] Mỗi permission có mô tả nghiệp vụ, loại resource, độ nhạy và owner quản trị rõ ràng.
- [ ] Tên không chứa user ID, tenant ID, resource ID, tên role hoặc chi tiết HTTP route trừ khi là một chủ đích được review.
- [ ] Action được tách đủ để thực thi least privilege: read, update, approve, share, delete, export khi cần.
- [ ] Không có permission `manage`/`*` quá rộng ngoài chính sách đặc biệt đã duyệt.
- [ ] Permission registry có unique names, cú pháp và validation tại runtime; unknown action bị từ chối.
- [ ] Role–permission mapping và các permission implication đều được khai báo, không suy từ tiền tố chuỗi.
- [ ] API, GraphQL, job, batch và thao tác data layer đều ánh xạ đúng permission nghiệp vụ.
- [ ] Permission assignment có scope tenant/project/object rõ ràng và thuộc tính lấy từ server tin cậy.
- [ ] Phân quyền theo field khi một request có thể thay đổi nhiều nhóm dữ liệu.
- [ ] Quyền mới mặc định DENY; rename/tách/hợp nhất permission có migration và review delta quyền.
- [ ] Cache, policy version và alias cũ có cơ chế thu hồi/đồng bộ, không làm sống lại quyền đã bỏ.
- [ ] Audit lưu action canonical, decision và kết quả thực thi mà không lộ dữ liệu nhạy cảm.
- [ ] Test catalog, role grants, unknown permission, BOLA/IDOR, tenant isolation, ABAC, export và đường bypass.
- [ ] Quyền sửa permission catalog và cấp grant cũng được bảo vệ khỏi tự nâng quyền.

**Điểm ghi nhớ:** **Tên permission phải diễn đạt rõ *loại tài nguyên* và *hành động nghiệp vụ được bảo vệ*, nhưng không thay thế phạm vi và điều kiện cấp quyền.** Một permission model tốt dùng tên ổn định, nhất quán, đủ chi tiết để cấp quyền tối thiểu; deny by default với action mới; áp dụng đúng subject, resource, tenant và context tại server; đồng thời quản lý migration, audit và kiểm thử để tên quyền không trở thành lối tắt vượt phân quyền.
