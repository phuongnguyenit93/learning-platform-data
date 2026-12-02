# Composite role — Vai trò tổng hợp trong RBAC

> **Chương:** RBAC nền tảng  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS`  
> **Trọng tâm:** Thiết kế **composite role** để tái sử dụng nhiều vai trò/quyền mà vẫn bảo đảm quyền tối thiểu, tách biệt nhiệm vụ, phạm vi tenant và đối tượng, kiểm soát chính sách ở server.

Một ứng dụng quản lý dự án có vai trò `document_editor` (đọc và sửa tài liệu dự án) và `report_viewer` (xem báo cáo dự án). Người phụ trách dự án thường cần **cả hai nhóm quyền**. Nếu tạo bản sao thủ công toàn bộ permission cho mỗi vai trò mới, chính sách dễ trùng lặp và lệch nhau khi thêm hoặc thu hồi quyền.

Một cách tổ chức là định nghĩa:

~~~text
project_lead (composite role)
  ├── document_editor
  └── report_viewer
~~~

Người dùng có `project_lead` được hưởng **các quyền thành phần được khai báo**, trong **phạm vi hợp lệ của assignment**, nhưng **không tự động được** `report.export`, `document.delete` hoặc quyền ở tenant khác. Đây là lợi ích chính và cũng là rủi ro lớn nhất của composite role: một thay đổi ở vai trò con có thể làm **mở rộng quyền hiệu lực** của nhiều người dùng mà không cần sửa từng assignment.

Trong RBAC (*Role-Based Access Control*), thuật ngữ **composite role** thường chỉ **vai trò được cấu thành từ các vai trò khác** hoặc một **role bundle** nhằm tái sử dụng chính sách. Cách đặt tên, quy tắc kế thừa và semantics cụ thể **phụ thuộc vào sản phẩm hoặc policy engine**; không nên mặc định mọi hệ thống RBAC đều có một định nghĩa composite role giống nhau.

Sau bài này, người học có thể:

- Phân biệt role đơn, composite role, role hierarchy và một user có nhiều role assignments.
- Tính **effective permissions** từ các role được ghép mà không bỏ qua tenant, project, object hoặc context.
- Hiểu rủi ro **permission amplification**, wildcard, chu trình kế thừa, privilege escalation và **separation of duties (SoD)**.
- Viết policy minh họa bằng TypeScript/SQL, từ role resolution đến quyết định `ALLOW`/`DENY` ở server.
- Thiết kế quy trình tạo, sửa, cấp, thu hồi và kiểm thử composite role an toàn.

## 1. Composite role là gì?

Composite role là **vai trò tổng hợp** với quyền hiệu lực được suy từ một hoặc nhiều vai trò thành phần. Thay vì gán từng permission độc lập, người quản trị gán một role ở mức nghiệp vụ.

Ví dụ:

~~~text
document_viewer   -> document.read
document_editor   -> document.read, document.update
report_viewer     -> report.read
report_exporter   -> report.read, report.export

project_lead      -> document_editor + report_viewer
~~~

Trong ví dụ này:

~~~text
effectivePermissions(project_lead) =
  { document.read, document.update, report.read }
~~~

**Không có `report.export`** vì `project_lead` không bao gồm `report_exporter`, và cũng không có chính sách cho phép export theo cách khác.

Composite role thường được biểu diễn bằng **quan hệ role → role**. Hệ thống có thể cho phép role tổng hợp có cả **permission trực tiếp** lẫn **vai trò thành phần**. Mục đích là tái sử dụng, làm rõ trách nhiệm và giảm lặp trong cấu hình RBAC.

**Composite role không phải là một cơ chế tự cấp mọi quyền.** Một user phải có assignment hợp lệ; một role phải có quan hệ thành phần được định nghĩa rõ; quyền tổng hợp vẫn cần qua kiểm tra đối tượng và ngữ cảnh ở PDP.

### Những khái niệm dễ nhầm

| Khái niệm | Ví dụ | Khác biệt chính |
|---|---|---|
| **Role đơn** | `report_viewer` | Tập permission trực tiếp |
| **Composite role** | `project_lead` bao gồm `document_editor` và `report_viewer` | Một role dùng lại nhiều role khác |
| **Nhiều role assignments** | User được gán riêng `document_editor` và `report_viewer` | User có nhiều assignment; không nhất thiết tồn tại role tổng hợp |
| **Role hierarchy** | `senior_editor` kế thừa `editor` | Quan hệ cấp bậc có thể mang ngữ nghĩa “role cao bao gồm quyền role thấp” |
| **Permission** | `document.update` | Khả năng yêu cầu một action cụ thể |
| **Policy condition** | `ownerId=user.id` và `locked=false` | Điều kiện cần để permission thực sự dẫn tới ALLOW |

Một composite role có thể được xây bằng cơ chế role hierarchy của engine, nhưng **role hierarchy là một mô hình quan hệ tổng quát hơn**, không nhất thiết là “gói nhiều vai trò” theo ngữ nghĩa sản phẩm. Khi review chính sách, phải xác định **hệ thống thực tế tính quyền bằng cách nào**, thay vì chỉ dựa vào tên role.

## 2. Biểu diễn composite role trong mô hình RBAC

Một RBAC cơ bản có thể có:

- `U`: tập subject (user/service).
- `R`: tập role.
- `P`: tập permission (thường gắn resource type + action).
- `UA`: quan hệ gán user–role trong một phạm vi.
- `PA`: quan hệ gán role–permission.
- `RC`: quan hệ composite role bao gồm role thành phần.

Với mô hình **hợp quyền (union)** thường gặp, tập quyền tiềm năng là:

~~~text
permissions(role) =
  directPermissions(role)
  UNION permissions(each included role)

effectivePermissions(user, scope) =
  UNION permissions(role)
  với mỗi assignment còn hiệu lực, đúng user và đúng scope
~~~

Sau đó, **quyết định cấp quyền thực tế** mới được tính bằng việc kiểm tra action và điều kiện:

~~~text
ALLOW(subject, action, resource, context)
  nếu:
    user/session hợp lệ
    AND membership còn hiệu lực
    AND resource thuộc tenant/phạm vi cho phép
    AND action có trong effectivePermissions hợp lệ
    AND các điều kiện object/ABAC/SoD bắt buộc đều thỏa
    AND không có quy tắc chặn có hiệu lực
  ngược lại: DENY
~~~

**Điểm đặc biệt:** Tổng hợp permission là một bước **tính quyền tiềm năng**, chưa phải quyết định cuối cùng `ALLOW`. Ví dụ, `document.update` có trong composite role nhưng owner không khớp hoặc tài liệu bị khóa thì vẫn phải `DENY`.

### Union có phải semantics bắt buộc?

Không. Một số hệ thống có các rule “phải đồng thời có role A và role B”, các điều kiện ưu tiên DENY, hoặc policy engine biểu diễn quyền bằng quan hệ phức tạp. Những trường hợp này là **điều kiện policy bổ sung**, không nhất thiết là composite role theo phép union đơn giản.

Hãy viết rõ:

- Role thành phần **đóng góp permission nào**?
- Quan hệ bao gồm role có được đệ quy không?
- Các giới hạn của mỗi role có được giữ nguyên không?
- Quy tắc DENY hoặc SoD được kết hợp theo thuật toán nào?
- Scope của composite có “lan” xuống các role con không và được định nghĩa chính xác thế nào?

Nếu engine chỉ cộng **tên permission** nhưng bỏ các điều kiện cũ gắn với role con, composite có thể làm lộ quyền ngoài ý muốn. Đây là lý do permission và policy constraint cần được mô hình hóa rõ.

## 3. Ví dụ xuyên suốt: composite role trong SaaS đa tenant

Nền tảng quản lý dự án hỗ trợ các action:

~~~text
document.read
document.update
document.delete
report.read
report.export
invoice.submit
invoice.approve
~~~

Các role:

| Role | Permission trực tiếp | Vai trò |
|---|---|---|
| `document_viewer` | `document.read` | Xem tài liệu |
| `document_editor` | `document.read`, `document.update` | Chỉnh sửa nội dung theo điều kiện |
| `report_viewer` | `report.read` | Xem báo cáo |
| `report_exporter` | `report.read`, `report.export` | Xuất dữ liệu báo cáo |
| `invoice_creator` | `invoice.submit` | Gửi hóa đơn để phê duyệt |
| `invoice_approver` | `invoice.approve` | Phê duyệt hóa đơn được phân công |
| `project_lead` | Không có permission trực tiếp | Gồm `document_editor` + `report_viewer` |
| `finance_operator` | Không có permission trực tiếp | Gồm `report_exporter` + `invoice_creator` |

Giả sử:

~~~text
Tenant t1 / Project p1:
  u17 = project_lead
  u18 = document_viewer
  u19 = invoice_approver

Tenant t1 / Project p2:
  u17 = document_viewer

Tenant t2 / Project p1:
  u17 = report_viewer

Resources:
  doc42: tenant=t1, project=p1, owner=u17, status=draft, locked=false
  doc43: tenant=t1, project=p1, owner=u18, status=draft, locked=false
  doc44: tenant=t1, project=p2, owner=u18, status=draft, locked=false
  rep10: tenant=t1, project=p1, classification=internal
  rep11: tenant=t2, project=p1, classification=internal
~~~

Các kết quả minh họa:

| Yêu cầu | Quyền tiềm năng | Decision cuối | Lý do |
|---|---|---|---|
| `u17` đọc `doc42` | Có `document.read` trong `project_lead` | `ALLOW` | Cùng tenant/project, role còn hiệu lực |
| `u17` sửa `doc42` | Có `document.update` | `ALLOW` | Owner và draft chưa khóa |
| `u17` sửa `doc43` | Có `document.update` | `DENY` | Không phải owner |
| `u17` đọc `rep10` | Có `report.read` | `ALLOW` | Thuộc project p1 của t1 |
| `u17` export `rep10` | Không có `report.export` | `DENY` | Composite không gồm exporter |
| `u17` sửa `doc44` | Assignment `document_viewer` ở p2 | `DENY` | Không có update trong p2 |
| `u17` đọc `rep11` | Có `report_viewer` tại t2/p1 | `ALLOW` | Scope đúng t2/p1 |
| `u17` sửa tài liệu t2/p1 | Không có `document.update` ở t2 | `DENY` | Không dùng quyền t1 để thao tác t2 |
| `u17` xóa `doc42` | Không có `document.delete` | `DENY` | Update không bao gồm delete |

Bảng cho thấy **tên role giống nhau không bảo đảm quyền ở mọi nơi**, và **permission hiện diện cũng chưa đủ** nếu object/context không thỏa.

## 4. Composite role khác role hierarchy và nhiều assignment ra sao?

Xét ba cách cho `u17` được đọc báo cáo và sửa tài liệu:

~~~text
A. Gán riêng nhiều role:
   u17 -> document_editor@t1/p1
   u17 -> report_viewer@t1/p1

B. Dùng composite:
   u17 -> project_lead@t1/p1
   project_lead -> document_editor + report_viewer

C. Dùng role hierarchy:
   senior_editor -> editor
   senior_editor có các permission cao hơn editor
~~~

Ở thời điểm hiện tại, A và B có thể tạo **cùng tập permission**, nhưng **khác quản trị**:

| Khía cạnh | Hai assignment riêng | Composite role |
|---|---|---|
| Cấp quyền cho user | Gán từng role | Gán một role tổng hợp |
| Thu hồi | Thu hồi từng assignment | Thu hồi composite có thể loại các quyền từ composite |
| Thay đổi tập quyền | Sửa role thành phần có thể ảnh hưởng người dùng được gán role đó | Sửa role thành phần cũng **lan sang các composite** tham chiếu |
| Giải thích quyền | Phải liệt kê assignment của user | Phải mở rộng được chuỗi role thành phần |
| Rủi ro | Nhiều assignment khó rà soát | Quyền kế thừa gián tiếp dễ bị bỏ sót |

Role hierarchy thường có quan hệ **senior/junior role**, và từng triển khai có thể dùng cơ chế đó để xây composite. Tuy nhiên, một role mang tên `project_lead` không mặc nhiên “cao cấp hơn” mọi role con về nghĩa tổ chức; nó chỉ chứa **các quyền được định nghĩa**.

### Thu hồi một composite role không phải lúc nào cũng thu hồi một quyền

Nếu `u17` vừa có:

~~~text
project_lead@t1/p1
report_viewer@t1/p1
~~~

và quản trị viên thu hồi `project_lead`, `u17` **vẫn còn** `report.read` qua assignment `report_viewer` độc lập. Hệ thống không thể kết luận một permission đã bị thu hồi chỉ vì một nguồn grant biến mất; phải xem **tất cả nguồn quyền hiệu lực còn lại**.

## 5. Scope của composite: tenant, project và resource

Một composite role phải đi kèm **phạm vi assignment** rõ ràng. Ví dụ:

~~~text
grant(user=u17, role=project_lead, tenant=t1, project=p1)
~~~

Nếu role bao gồm `document_editor` và `report_viewer`, các quyền kế thừa phải được sử dụng **trong scope t1/p1**, không lan sang mọi dự án trong t1, càng không lan sang tenant t2.

### Phạm vi theo cấp

| Scope | Ý nghĩa | Không suy ra |
|---|---|---|
| `tenant=t1, project=p1` | Quyền trên resource thuộc p1 của t1 | Project p2, tenant t2 |
| `tenant=t1, project=null` | Quyền toàn tenant t1 **nếu policy cho phép scope tenant** | Tất cả tenant |
| `resource=doc42` | Grant cấp đối tượng cho tài liệu doc42 | Mọi tài liệu cùng project |
| `organization-wide` | Chỉ dùng khi sản phẩm thiết kế scope toàn tổ chức rõ ràng | Tự động bypass kiểm tra tenant |

Điều kiện cơ bản:

~~~text
assignment.subjectId = subject.id
AND assignment.active = true
AND assignment.tenantId = resource.tenantId
AND (
  assignment.projectId IS NULL
  OR assignment.projectId = resource.projectId
)
~~~

Ở đây `projectId=null` có nghĩa **tenant-wide** *theo hợp đồng của hệ thống minh họa*. Không mặc định null là toàn tenant trong mọi hệ thống; null có thể có nghĩa chưa cấu hình, và nếu như vậy phải từ chối thay vì tự mở rộng quyền.

### Dữ liệu từ client không phải phạm vi quyền

Client có thể gửi `tenantId=t1` và `projectId=p1`, nhưng server phải đối chiếu:

- Tenant thực tế của resource từ database.
- Project thực tế của resource từ database.
- Scope assignment đang hoạt động của subject.
- Role đã được cấp trong đúng tenant/project.
- Các điều kiện ABAC và quan hệ owner/group.

Nếu chỉ dùng các ID trong route làm bằng chứng về scope, API rất dễ mắc BOLA/IDOR khi người gọi thay ID đối tượng.

## 6. Composite role và nguyên tắc quyền tối thiểu

Composite làm việc cấp quyền thuận tiện, nhưng **không phải cứ gom nhiều role là tốt**.

Ví dụ:

~~~text
project_lead:
  document_editor
  report_viewer
~~~

Có thể phù hợp vì người phụ trách dự án cần sửa tài liệu và xem báo cáo.

Nhưng:

~~~text
project_lead:
  document_editor
  report_exporter
  invoice_approver
  tenant_admin
~~~

có thể vượt nhu cầu thực tế, đặc biệt khi các role con mang quyền nhạy cảm như export hàng loạt, phê duyệt chi tiền hay quản lý user.

**Least privilege (quyền tối thiểu)** yêu cầu:

1. Composite chỉ bao gồm **những role cần cho công việc xác định**.
2. Mỗi role con chỉ chứa **những action cần thiết**.
3. Scope của assignment đủ hẹp theo tenant, project và khi cần theo resource.
4. Điều kiện owner/status/locked/approval/MFA vẫn được áp dụng sau khi hợp quyền.
5. Quyền mới không tự được mở cho role tổng hợp ngoài chủ đích.
6. Các quyền nhạy cảm có thể dùng grant có thời hạn và phê duyệt riêng thay vì kế thừa từ composite thường dùng.

Một composite role nên được review bằng **tập quyền hiệu lực sau mở rộng đệ quy**, không chỉ danh sách tên role thành phần.

### Không dùng một permission quá rộng

Nếu role con có `document.manage`, composite có thể vô tình cho thêm `document.delete`, `document.sharePublic` hoặc `document.export` khi sản phẩm mở rộng. Nên đặt tên action nghiệp vụ rõ:

~~~text
document.read
document.update
document.delete
document.share
report.read
report.export
~~~

Và phân quyền từng action riêng. Quyền `document.update` không tự cấp quyền delete hoặc share.

## 7. Quan hệ bao gồm role phải là một đồ thị có kiểm soát

Composite role có thể lồng nhau:

~~~mermaid
flowchart TD
    A[portfolio_lead] --> B[project_lead]
    A --> C[report_exporter]
    B --> D[document_editor]
    B --> E[report_viewer]
    D --> F[document.read]
    D --> G[document.update]
    E --> H[report.read]
    C --> I[report.export]
~~~

Đồ thị role cần tránh **chu trình**:

~~~text
role_A -> role_B
role_B -> role_C
role_C -> role_A   (chu trình không hợp lệ)
~~~

Nếu bộ giải quyền đệ quy không phát hiện chu trình, nó có thể lặp vô hạn hoặc làm sai logic hợp quyền.

Các quy tắc bảo vệ:

- **DAG:** đồ thị role → role nên là đồ thị có hướng không chu trình (directed acyclic graph).
- **Visited set:** tránh xử lý lặp khi một role xuất hiện qua nhiều đường khác nhau.
- **Cycle detection:** phát hiện role đang nằm trên ngăn xếp DFS.
- **Depth/size limit:** đặt giới hạn để tránh đồ thị bị cấu hình quá lớn hoặc gây từ chối dịch vụ.
- **Unknown role:** nếu hệ thống gặp role không được registry nhận diện, không được cấp quyền dựa trên giả định.
- **Versioned graph:** cập nhật quan hệ thành phần có thể thay đổi quyền của rất nhiều subject; cần review, audit và rollback.
- **Scope inheritance:** quan hệ role con không được tự nới rộng scope assignment của role cha.

Trong hệ thống lớn, có thể tính trước **transitive closure** để tăng tốc. Nhưng closure phải được cập nhật/phiên bản hóa đúng lúc role graph thay đổi, nếu không cache quyền có thể lỗi thời.

## 8. Xung đột role và Separation of Duties (SoD)

Hợp quyền theo union có thể làm một chủ thể có **hai quyền không được kết hợp trong cùng quy trình**.

Ví dụ tài chính:

~~~text
invoice_creator  -> invoice.submit
invoice_approver -> invoice.approve
~~~

Nếu tạo composite:

~~~text
invoice_operator ->
  invoice_creator
  invoice_approver
~~~

người dùng có thể vừa tạo vừa phê duyệt hóa đơn của mình. Đây là rủi ro **xung đột nhiệm vụ**, ngay cả khi mỗi role con riêng lẻ có vẻ hợp lý.

Có hai cách bảo vệ bổ trợ:

| Loại | Điều kiện | Ví dụ |
|---|---|---|
| **Static Separation of Duties (SSD)** | Cấm gán đồng thời một số role hoặc tạo composite chứa tổ hợp xung đột | Không cho `invoice_creator` và `invoice_approver` cùng hiệu lực nếu chính sách tổ chức yêu cầu |
| **Dynamic Separation of Duties (DSD)** | Có thể có các quyền nhưng cấm dùng kết hợp trong một tác vụ/đối tượng cụ thể | Người tạo hóa đơn không được phê duyệt **hóa đơn do chính mình tạo** |

### Ví dụ áp dụng DSD

~~~text
ALLOW invoice.approve nếu:
  actor thuộc tenant của invoice
  AND có action invoice.approve hợp lệ
  AND invoice.assignedApproverId = actor.id
  AND invoice.creatorId != actor.id
  AND invoice.status = submitted
~~~

Điều kiện `creatorId != actor.id` ngăn tự duyệt ngay cả khi người đó sở hữu cả hai permission. Nếu tổ chức cần SSD chặt, không chỉ dựa vào điều kiện DSD; cần chặn **lúc tạo composite, thêm role con hoặc cấp assignment**.

Một lỗi thường gặp là chỉ kiểm tra SoD khi gán hai role trực tiếp cho user, nhưng bỏ qua **role lồng nhau**. Kiểm soát phải xét toàn bộ các role/permission được suy ra sau mở rộng composite.

## 9. Quy tắc DENY và ABAC không được bị union ghi đè

Giả sử `project_lead` có quyền tiềm năng `document.update`. Tài liệu bị khóa có `locked=true`. Nếu một đoạn code đơn giản chỉ hỏi:

~~~ts
const allowed = effectivePermissions.has("document.update");
~~~

rồi cập nhật, thì mọi điều kiện nghiệp vụ có thể bị bỏ qua.

Chính sách an toàn phải kết hợp:

~~~text
hasPermission(user, document.update, scope)
AND document.tenantId = scope.tenantId
AND document.ownerId = user.id
AND document.status = draft
AND document.locked = false
AND account.active
AND membership.active
~~~

Khi có policy từ chối rõ ràng (ví dụ ràng buộc không cho sửa tài liệu đã khóa), bộ kết hợp chính sách phải giữ điều kiện đó. Không được lấy kết quả `ALLOW` từ một role khác làm lý do bỏ qua một **hard constraint**.

Một số policy engine có `deny-overrides`, `permit-overrides` hoặc `first-applicable`. Composite role không thay thế việc thiết kế thuật toán kết hợp đúng; đặc biệt nguy hiểm nếu `permit-overrides` cho phép quyền từ role con thắng mọi quy tắc từ chối bắt buộc.

**Ghi nhớ:** Phép union áp dụng cho **quyền tiềm năng** theo mô hình ví dụ, chứ không phải “OR toàn bộ kết quả cuối” bất kể quy tắc DENY/ABAC.

## 10. TypeScript: khai báo composite role và giải quyền đệ quy

Ví dụ dưới đây dùng **registry role do server quản lý**, không nhận danh sách thành phần role từ client. Để dễ học, registry nằm trong code; production có thể lấy từ kho chính sách đã được phê duyệt, kèm validation và version.

~~~ts
type Permission =
  | "document.read"
  | "document.update"
  | "document.delete"
  | "report.read"
  | "report.export"
  | "invoice.submit"
  | "invoice.approve";

type RoleKey =
  | "document_viewer"
  | "document_editor"
  | "report_viewer"
  | "report_exporter"
  | "invoice_creator"
  | "invoice_approver"
  | "project_lead"
  | "finance_operator";

type RoleDefinition = {
  directPermissions: Permission[];
  includes: RoleKey[];
};

const ROLE_DEFINITIONS: Record<RoleKey, RoleDefinition> = {
  document_viewer: {
    directPermissions: ["document.read"],
    includes: []
  },
  document_editor: {
    directPermissions: ["document.read", "document.update"],
    includes: []
  },
  report_viewer: {
    directPermissions: ["report.read"],
    includes: []
  },
  report_exporter: {
    directPermissions: ["report.read", "report.export"],
    includes: []
  },
  invoice_creator: {
    directPermissions: ["invoice.submit"],
    includes: []
  },
  invoice_approver: {
    directPermissions: ["invoice.approve"],
    includes: []
  },
  project_lead: {
    directPermissions: [],
    includes: ["document_editor", "report_viewer"]
  },
  finance_operator: {
    directPermissions: [],
    includes: ["report_exporter", "invoice_creator"]
  }
};

type Expansion =
  | { ok: true; permissions: Set<Permission>; roles: Set<RoleKey> }
  | { ok: false; reason: string };

function expandCompositeRoles(
  roots: RoleKey[],
  maxRoles = 64
): Expansion {
  const visited = new Set<RoleKey>();
  const visiting = new Set<RoleKey>();
  const permissions = new Set<Permission>();

  function visit(role: RoleKey): string | null {
    // Dữ liệu runtime có thể không tuân theo kiểu TypeScript.
    if (!Object.prototype.hasOwnProperty.call(ROLE_DEFINITIONS, role)) {
      return "UNKNOWN_ROLE";
    }
    if (visiting.has(role)) return "ROLE_CYCLE";
    if (visited.has(role)) return null;
    if (visited.size + visiting.size >= maxRoles) {
      return "ROLE_GRAPH_TOO_LARGE";
    }

    const definition = ROLE_DEFINITIONS[role];
    visiting.add(role);

    for (const child of definition.includes) {
      const error = visit(child);
      if (error) return error;
    }

    for (const permission of definition.directPermissions) {
      permissions.add(permission);
    }

    visiting.delete(role);
    visited.add(role);
    return null;
  }

  for (const root of roots) {
    const error = visit(root);
    if (error) return { ok: false, reason: error };
  }

  return { ok: true, permissions, roles: visited };
}
~~~

Ý nghĩa:

- `project_lead` sẽ mở rộng thành `document_editor` và `report_viewer`; quyền suy ra là `document.read`, `document.update`, `report.read`.
- Các role con có thể dùng lại ở nhiều composite; `visited` tránh tính trùng.
- `visiting` phát hiện một role xuất hiện lại trên **đường đệ quy đang đi**, tức chu trình.
- Unknown role hoặc đồ thị quá lớn trả lỗi; caller phải **DENY**, không lấy tập permission đã tính dở để cấp quyền.
- Không có wildcard hay default permission. Action mới không tự được phép cho composite.

### Một lưu ý kỹ thuật

Hàm trên là **mẫu code học tập**. Khi triển khai thực tế cần kiểm tra schema của toàn bộ định nghĩa role tại ranh giới dữ liệu, giới hạn độ sâu trước khi xử lý, xác thực permission hợp lệ, xử lý cấu hình bị sửa giữa lúc tính, và quản lý version. Với registry ở database, **không đọc graph từ các hàng tùy ý do client tạo** để cấp quyền.

## 11. Tính quyền theo assignment và đánh giá object/context

Việc mở rộng role chỉ nên sử dụng **những assignment thuộc đúng subject và scope**.

~~~ts
type Subject = { id: string; suspended: boolean };

type RoleAssignment = {
  userId: string;
  tenantId: string;
  projectId: string | null; // null = tenant-wide trong ví dụ này
  role: RoleKey;
  active: boolean;
  expiresAtMs: number | null;
};

type Resource =
  | {
      kind: "document";
      id: string;
      tenantId: string;
      projectId: string;
      ownerId: string;
      status: "draft" | "published";
      locked: boolean;
    }
  | {
      kind: "report";
      id: string;
      tenantId: string;
      projectId: string;
      classification: "internal" | "restricted";
    }
  | {
      kind: "invoice";
      id: string;
      tenantId: string;
      projectId: string;
      creatorId: string;
      assignedApproverId: string | null;
      status: "draft" | "submitted" | "approved";
    };

type Decision = {
  effect: "ALLOW" | "DENY";
  reasonCode: string;
};

const allow = (reasonCode: string): Decision =>
  ({ effect: "ALLOW", reasonCode });
const deny = (reasonCode: string): Decision =>
  ({ effect: "DENY", reasonCode });

function decideAccess(
  subject: Subject,
  assignments: RoleAssignment[],
  action: Permission,
  resource: Resource,
  requestedTenantId: string,
  nowMs: number
): Decision {
  if (subject.suspended) return deny("ACCOUNT_SUSPENDED");
  if (resource.tenantId !== requestedTenantId) {
    return deny("RESOURCE_TENANT_MISMATCH");
  }

  // Repository chỉ nên cung cấp assignments từ nguồn server tin cậy.
  const applicable = assignments.filter(a =>
    a.userId === subject.id &&
    a.tenantId === resource.tenantId &&
    (a.projectId === null || a.projectId === resource.projectId) &&
    a.active &&
    (a.expiresAtMs === null || a.expiresAtMs > nowMs)
  );

  if (applicable.length === 0) return deny("NO_ACTIVE_ROLE");
  const expansion = expandCompositeRoles(applicable.map(a => a.role));
  if (!expansion.ok) return deny("INVALID_ROLE_GRAPH");
  if (!expansion.permissions.has(action)) {
    return deny("PERMISSION_NOT_GRANTED");
  }

  // Quyền có trong composite vẫn cần policy cấp đối tượng/ABAC.
  if (resource.kind === "document") {
    if (action === "document.read") return allow("DOCUMENT_READ");
    if (action === "document.update") {
      return resource.ownerId === subject.id &&
        resource.status === "draft" &&
        !resource.locked
        ? allow("OWNER_DRAFT_UPDATE") : deny("DOCUMENT_NOT_WRITABLE");
    }
    return deny("ACTION_RESOURCE_MISMATCH");
  }

  if (resource.kind === "report") {
    if (action === "report.read") return allow("REPORT_READ");
    if (action === "report.export") {
      return resource.classification === "internal"
        ? allow("REPORT_EXPORT") : deny("RESTRICTED_REPORT");
    }
    return deny("ACTION_RESOURCE_MISMATCH");
  }

  if (resource.kind === "invoice") {
    if (action === "invoice.submit") {
      return resource.creatorId === subject.id &&
        resource.status === "draft"
        ? allow("CREATOR_SUBMIT") : deny("SUBMIT_NOT_ALLOWED");
    }
    if (action === "invoice.approve") {
      return resource.assignedApproverId === subject.id &&
        resource.creatorId !== subject.id &&
        resource.status === "submitted"
        ? allow("ASSIGNED_APPROVER") : deny("APPROVE_NOT_ALLOWED");
    }
  }

  return deny("ACTION_RESOURCE_MISMATCH");
}
~~~

**Phạm vi và kiểm soát trong ví dụ:**

1. `subject` do authentication xác định.
2. `assignments` chỉ do repository/membership service tin cậy cung cấp, **không lấy từ body**.
3. `requestedTenantId` từ route chỉ là yêu cầu; `resource.tenantId` phải được resolve ở server và đối chiếu.
4. Assignment có thời hạn, phạm vi tenant/project, user và trạng thái hiệu lực.
5. Permission được tính từ các role hợp lệ, sau đó PDP vẫn xét owner/status/lock/classification/SoD.
6. Chỉ những action phù hợp với loại resource mới có thể ALLOW; không dùng quyền invoice cho document.

Trong dự án thực tế, nếu thiết kế còn có **membership tenant bắt buộc** bên cạnh role assignments, cần kiểm tra membership từ nguồn tin cậy ở bước riêng hoặc cùng policy. Đoạn mã trên dùng assignment đang hoạt động như bằng chứng role trong scope; **không** tự suy ra rằng mọi ứng dụng đều có thể bỏ kiểm tra membership riêng.

### Thử composite trên hai tài nguyên

~~~ts
const subject = { id: "u17", suspended: false };

const assigned: RoleAssignment[] = [{
  userId: "u17",
  tenantId: "t1",
  projectId: "p1",
  role: "project_lead",
  active: true,
  expiresAtMs: null
}];

const document = {
  kind: "document" as const,
  id: "doc42",
  tenantId: "t1",
  projectId: "p1",
  ownerId: "u17",
  status: "draft" as const,
  locked: false
};

const report = {
  kind: "report" as const,
  id: "rep10",
  tenantId: "t1",
  projectId: "p1",
  classification: "internal" as const
};

expect(decideAccess(
  subject, assigned, "document.update", document, "t1", Date.now()
).effect).toBe("ALLOW");

expect(decideAccess(
  subject, assigned, "report.read", report, "t1", Date.now()
).effect).toBe("ALLOW");

expect(decideAccess(
  subject, assigned, "report.export", report, "t1", Date.now()
).effect).toBe("DENY");

expect(decideAccess(
  subject, assigned, "document.update",
  { ...document, projectId: "p2" }, "t1", Date.now()
).effect).toBe("DENY");
~~~

**Điểm cần hiểu:** Cùng một composite role có thể cho phép hành động trên một tài nguyên nhưng từ chối ở tài nguyên khác chỉ vì khác project, owner, trạng thái hoặc loại dữ liệu.

## 12. Lưu trữ composite role và xử lý truy vấn SQL

Một lược đồ RBAC minh họa:

~~~text
roles(role_key, role_version, ...)
role_permissions(role_key, action)
role_includes(parent_role_key, child_role_key)
user_role_assignments(user_id, tenant_id, project_id, role_key, active, expires_at)
tenant_memberships(user_id, tenant_id, active)
~~~

- `role_permissions` mô tả các action trực tiếp của role.
- `role_includes` mô tả cạnh composite → role thành phần.
- `user_role_assignments` gắn role với subject và **tenant/project scope**.
- `tenant_memberships` là nguồn trạng thái thành viên của tenant, nếu mô hình sản phẩm yêu cầu tách membership với role assignment.

### Cách query kiểm tra role trong scope

~~~sql
-- $1: userId từ phiên xác thực
-- $2: tenantId đã parse
-- $3: projectId thực của resource từ DB
SELECT a.role_key
FROM user_role_assignments AS a
JOIN tenant_memberships AS m
  ON m.user_id = a.user_id
 AND m.tenant_id = a.tenant_id
 AND m.active = TRUE
WHERE a.user_id = $1
  AND a.tenant_id = $2
  AND (a.project_id IS NULL OR a.project_id = $3)
  AND a.active = TRUE
  AND (a.expires_at IS NULL OR a.expires_at > CURRENT_TIMESTAMP);
~~~

**Lưu ý:** Query này chưa mở rộng role và chưa cấp ALLOW cho một action. Nó chỉ lấy assignment hợp lệ làm đầu vào PIP/PDP.

### Closure table để mở rộng composite

Có thể tính trước:

~~~text
role_closure(ancestor_role_key, descendant_role_key)
~~~

Bảng closure cần chứa cả đường **self** (mỗi role là descendant của chính nó), các role con trực tiếp và con gián tiếp.

~~~sql
-- $1 = userId, $2 = tenantId, $3 = projectId,
-- $4 = action cần xét, ví dụ 'document.update'
SELECT EXISTS (
  SELECT 1
  FROM user_role_assignments AS a
  JOIN tenant_memberships AS m
    ON m.user_id = a.user_id
   AND m.tenant_id = a.tenant_id
   AND m.active = TRUE
  JOIN role_closure AS rc
    ON rc.ancestor_role_key = a.role_key
  JOIN role_permissions AS rp
    ON rp.role_key = rc.descendant_role_key
  WHERE a.user_id = $1
    AND a.tenant_id = $2
    AND (a.project_id IS NULL OR a.project_id = $3)
    AND a.active = TRUE
    AND (a.expires_at IS NULL OR a.expires_at > CURRENT_TIMESTAMP)
    AND rp.action = $4
) AS has_permission;
~~~

Kết quả `has_permission=true` là **quyền tiềm năng**. Nó chưa kiểm tra owner, locked, status, classification hay SoD của resource. PEP/PDP phải tiếp tục áp các điều kiện đó.

**Với role graph thay đổi:** closure cần được cập nhật **nguyên tử hoặc theo phiên bản nhất quán** với định nghĩa role, tránh quyền cũ hoặc quyền mới nửa chừng. Cần giới hạn quyền ghi vào `role_includes` và `role_permissions` để ngăn tự thêm cạnh cấp quyền cao.

## 13. Bảo vệ việc cập nhật dữ liệu sau quyết định

Một điểm dễ sai: PDP trả `ALLOW` khi tài liệu còn `draft`, nhưng trước khi DB ghi, quy trình duyệt đã khóa tài liệu. Đó là tình huống **TOCTOU (time of check to time of use)**.

Đối với action `document.update` của ví dụ, repository có thể bảo vệ thêm bằng SQL có điều kiện:

~~~sql
-- $1: nội dung mới đã validate
-- $2: documentId
-- $3: tenantId
-- $4: actorId từ phiên xác thực
UPDATE documents AS d
SET content = $1
WHERE d.id = $2
  AND d.tenant_id = $3
  AND d.owner_id = $4
  AND d.status = 'draft'
  AND d.locked = FALSE
  AND EXISTS (
    SELECT 1
    FROM user_role_assignments AS a
    JOIN tenant_memberships AS m
      ON m.user_id = a.user_id
     AND m.tenant_id = a.tenant_id
     AND m.active = TRUE
    JOIN role_closure AS rc
      ON rc.ancestor_role_key = a.role_key
    JOIN role_permissions AS rp
      ON rp.role_key = rc.descendant_role_key
    WHERE a.user_id = $4
      AND a.tenant_id = d.tenant_id
      AND a.active = TRUE
      AND (a.project_id IS NULL OR a.project_id = d.project_id)
      AND (a.expires_at IS NULL OR a.expires_at > CURRENT_TIMESTAMP)
      AND rp.action = 'document.update'
  )
RETURNING d.id;
~~~

Câu SQL sử dụng tham số và bảo vệ lại điều kiện owner/tenant/project/status/role khi ghi. Cần bảo đảm **subject còn hoạt động** nếu đây là điều kiện bắt buộc (ví dụ bổ sung JOIN với bảng accounts/user status). Khi các giao dịch thay đổi membership/role đồng thời, cần chọn isolation, locking hoặc cơ chế đồng bộ phù hợp để đáp ứng yêu cầu thu hồi tức thời; một truy vấn có điều kiện không tự giải quyết mọi vấn đề về giao dịch đồng thời.

**Không được** dựa vào việc client có `project_lead` trong token rồi dùng một lệnh `UPDATE ... WHERE id = ?` không kiểm tra scope và trạng thái.

## 14. Quản lý composite role: cấp, sửa, thu hồi và thay đổi chính sách

Một composite role tồn tại trong **vòng đời quản trị**, không chỉ trong mã kiểm tra quyền.

### 14.1. Tạo composite

Trước khi tạo `project_lead`:

1. Xác định nhu cầu nghiệp vụ và người sở hữu role.
2. Liệt kê role thành phần và **effective permissions sau mở rộng đệ quy**.
3. Xác minh không chứa quyền nhạy cảm bất ngờ, không có chu trình.
4. Kiểm tra **SoD** và quyền tối thiểu.
5. Xác định scope tenant/project/resource khi gán.
6. Review, phê duyệt, version hóa và kiểm thử.
7. Chỉ sau đó mới cho phép cấp role.

### 14.2. Thêm role con vào composite

Giả sử:

~~~text
project_lead = document_editor + report_viewer
~~~

Sau đó muốn thêm `report_exporter`. Sự thay đổi này **không chỉ sửa một role**, mà còn cấp `report.export` cho mọi user có `project_lead` ở những scope tương ứng.

Nên tạo **diff quyền trước/sau**:

~~~text
Before:
  document.read, document.update, report.read

After:
  document.read, document.update, report.read, report.export

Newly granted:
  report.export
~~~

Đó là một thay đổi bảo mật, cần review như cấp grant mới. Nếu cần quyền export chỉ cho một nhóm nhỏ, nên dùng role/export grant riêng có hạn thay vì thêm vào composite phổ biến.

### 14.3. Thu hồi composite

Khi gỡ assignment `project_lead`, tính lại effective permissions từ mọi assignment còn hiệu lực. Đừng khẳng định một permission đã mất nếu user còn có `report_viewer` hoặc composite khác cũng cấp permission ấy.

Nếu role graph thay đổi, cache permissions/decision phải được invalidation theo version, subject/scope và các thuộc tính liên quan. Một ALLOW cache cũ không được kéo dài quyền ngoài chính sách thu hồi đã xác định.

### 14.4. Hạn chế privilege escalation khi chỉnh role graph

Quyền `role.assign` và `role.definition.update` thường **nhạy cảm hơn** quyền truy cập dữ liệu thông thường:

- Một người có thể tự thêm `report_exporter` vào `project_lead` mình đang sở hữu.
- Một người có thể tạo composite mới bao gồm `tenant_admin` rồi tự gán.
- Một người có thể thêm role con xuyên tenant hoặc scope rộng hơn.

**Quản trị role cũng cần authorization**: ai được tạo/sửa role, thêm cạnh, cấp assignment, duyệt thay đổi, thu hồi quyền; có cần phê duyệt thứ hai hoặc kiểm tra SoD không? Chỉ cho phép chỉnh role graph thông qua PAP/API quản trị đã được bảo vệ, không thông qua body tự do từ client.

## 15. Những lỗ hổng thường gặp với composite role

| Lỗi | Biểu hiện | Cách phòng tránh |
|---|---|---|
| **Privilege amplification** | Thêm permission vào role con làm mọi composite có thêm quyền | Diff quyền hiệu lực và review trước deploy |
| **Tenant scope leakage** | Role `project_lead@t1` được áp cho tài nguyên t2 | Assignment có tenant scope, kiểm tra resource tenant |
| **Project scope leakage** | Assignment p1 được dùng cập nhật tài liệu p2 | Ràng buộc project thực của resource |
| **Composite cycle** | A gồm B, B gồm A | Phát hiện chu trình lúc cấu hình và lúc resolve |
| **Unvalidated role input** | Client gửi tên composite bất kỳ rồi PDP tin | Registry/assignment từ server; validation runtime |
| **SoD bypass** | Composite chứa cả creator và approver | Kiểm tra SoD trên closure và trên từng transaction |
| **Wildcard drift** | Role con có `document.*`, action mới tự mở | Ưu tiên quyền tường minh và review wildcard |
| **Deny bypass** | Permission union được coi là ALLOW bất kể locked | Áp hard constraints và combining policy đúng |
| **Unsafe admin inheritance** | Tenant admin tự động đọc dữ liệu private hoặc toàn tenant khác | Tách admin role khỏi data role, giới hạn scope |
| **Stale effective-permission cache** | Role đã bị thu hồi nhưng cache vẫn ALLOW | Version, TTL/invalidation, tái kiểm tra action nhạy cảm |
| **Mass assignment** | Client gửi `role=admin` hoặc `ownerId` | Không nhận dữ kiện phân quyền từ request body |
| **Broken Object Level Authorization** | Biết ID tài liệu khác là sửa được | Kiểm tra owner/resource/tenant ở server |
| **Hidden transitive grants** | User được cấp quyền qua role lồng nhau mà không ai biết | Audit và công cụ giải thích grant path |
| **Race condition** | Quyền/resource đổi sau lúc PDP xét | Điều kiện ghi, transaction và thu hồi quyền phù hợp |

### “Giải thích tại sao được quyền” quan trọng hơn tên composite

Khi audit `u17` có `report.read`, nên có thể truy xuất đường cấp quyền:

~~~text
u17
  -> assignment project_lead@t1/p1
  -> included role report_viewer
  -> permission report.read
  -> resource rep10 tenant=t1 project=p1
  -> PDP ALLOW vì resource/scope hợp lệ
~~~

Một quyết định trên `rep11@t2/p1` có thể đến từ **assignment khác**. Việc giải thích theo **grant path** giúp xác định chính xác nguồn nào cần thu hồi.

## 16. Audit và kiểm thử composite role

Log quyết định phải phân biệt **permission được suy ra từ đâu** và **hành động thực thi có thành công hay không**.

Ví dụ audit rút gọn:

~~~json
{
  "timestamp": "2026-11-28T10:00:00Z",
  "requestId": "req-702",
  "actorId": "u17",
  "tenantId": "t1",
  "projectId": "p1",
  "action": "document.update",
  "resourceType": "document",
  "resourceId": "doc43",
  "assignedRole": "project_lead",
  "matchedRole": "document_editor",
  "policyVersion": "rbac.v3",
  "effect": "DENY",
  "reasonCode": "NOT_RESOURCE_OWNER",
  "enforcementResult": "BLOCKED"
}
~~~

Log chỉ nên ghi **dữ liệu cần thiết**; không ghi token, mật khẩu, nội dung tài liệu hoặc toàn bộ permission graph không cần thiết. Quyền đọc audit log cũng phải được quản lý theo tenant và vai trò. Nếu cần lưu grant path, giới hạn độ dài và nhạy cảm của dữ liệu.

### Kiểm thử quyền theo ma trận

| Test | Kết quả mong đợi |
|---|---|
| `project_lead` giải thành editor + viewer | Có `document.read`, `document.update`, `report.read` |
| `project_lead` yêu cầu `report.export` | `DENY`, không có permission |
| `project_lead@t1/p1` sửa tài liệu owner khác tại p1 | `DENY` theo object constraint |
| `project_lead@t1/p1` sửa tài liệu p2 | `DENY` theo project scope |
| `project_lead@t1/p1` đọc báo cáo t2/p1 | `DENY` nếu không có assignment t2 phù hợp |
| `project_lead` sửa tài liệu đang khóa | `DENY` theo ABAC |
| Thêm role con chứa export | Phát hiện quyền mới, review và test |
| Cấu hình chu trình A → B → A | Bị từ chối trước khi cấp quyền |
| Role con không tồn tại | Không `ALLOW`, báo lỗi cấu hình an toàn |
| Grant `project_lead` bị thu hồi | Tính lại quyền từ mọi assignment còn lại |
| User có assignment `report_viewer` độc lập | Vẫn có `report.read` sau khi thu hồi `project_lead` |
| Composite chứa creator và approver | Bị chặn ở SSD hoặc DSD tương ứng |
| Client tự gửi `role=project_lead` | Không làm tăng quyền |
| Membership hết hạn / account bị đình chỉ | Không `ALLOW` |
| Cache cũ sau thay role graph | Không kéo dài quyền quá thời hạn chính sách |
| Action mới `document.publish` | `DENY` cho composite nếu chưa được cấp rõ |
| REST/GraphQL/batch/export/worker | Mọi entry point thực thi đúng quyền trên từng resource |

**Unit test** cho hàm mở rộng role cần test role đơn, composite lồng nhau, role trùng đường, role lạ, chu trình và giới hạn kích thước. **Integration test** cần kiểm tra PEP/PDP thật, truy vấn theo tenant/project và thao tác ở database, kể cả lỗi cache và trạng thái thay đổi sau khi đánh giá.

### Test minh họa

~~~ts
const expanded = expandCompositeRoles(["project_lead"]);

expect(expanded.ok).toBe(true);
if (expanded.ok) {
  expect(expanded.permissions.has("document.read")).toBe(true);
  expect(expanded.permissions.has("document.update")).toBe(true);
  expect(expanded.permissions.has("report.read")).toBe(true);
  expect(expanded.permissions.has("report.export")).toBe(false);
  expect(expanded.permissions.has("document.delete")).toBe(false);
}
~~~

Bài test này chứng minh **tập quyền tiềm năng**. Nó **không** chứng minh một user cụ thể được phép sửa `doc42`; để kết luận phải kiểm tra tenant, project, owner, trạng thái và các hard constraints tại server.

## 17. Bài tập vận dụng

Dùng hệ thống ở mục 3. Giả sử `project_lead` gồm `document_editor` và `report_viewer`; `document_editor` có `document.read` và `document.update`; `report_viewer` có `report.read`. Quy tắc sửa tài liệu yêu cầu **owner, draft, chưa khóa**, trong đúng tenant và project.

1. `u17` được gán `project_lead@t1/p1`. Người đó có những quyền tiềm năng nào?
2. `u17` có được `report.export` trên `rep10@t1/p1` không?
3. `u17` có thể sửa `doc43@t1/p1` của `u18` không?
4. `u17` có thể sửa `doc44@t1/p2` nếu chỉ có `document_viewer` tại p2 không?
5. `u17` có thể dùng `project_lead@t1/p1` để sửa một tài liệu trong t2/p1 không?
6. Quản trị viên thêm `report_exporter` vào `project_lead`. Quyền hiệu lực thay đổi thế nào và ai cần review?
7. `u17` có `project_lead` và một assignment `report_viewer` độc lập. Thu hồi `project_lead` có chắc mất quyền xem báo cáo không?
8. `invoice_creator` và `invoice_approver` được ghép trong một composite. Có những biện pháp SoD nào?
9. Role graph chứa A → B → C → A. Bộ resolver phải làm gì?
10. Client gửi `role=tenant_admin` trong request body. Có được dùng giá trị này để cấp quyền không?
11. PDP có `document.update` từ composite nhưng tài liệu đã khóa. Decision nên là gì?
12. Vì sao có `report.read` trên một báo cáo không suy ra có quyền tải toàn bộ báo cáo của tenant?

**Đáp án và giải thích:**

1. `document.read`, `document.update` và `report.read` trong **scope t1/p1**.
2. **Không.** Composite không chứa permission export.
3. **Không.** Có permission update tiềm năng nhưng không thỏa owner.
4. **Không.** Assignment ở p2 chỉ cho phép đọc.
5. **Không.** Tenant khác; scope t1/p1 không áp dụng cho t2/p1.
6. Xuất hiện `report.export` cho người có composite; cần **diff quyền hiệu lực, review bảo mật/nghiệp vụ, cập nhật test và phê duyệt** trước rollout.
7. **Không chắc.** Assignment độc lập vẫn có thể cấp `report.read`.
8. **SSD** có thể cấm role kết hợp, **DSD** có thể cấm người tạo tự phê duyệt hóa đơn; nên kiểm cả đường role lồng nhau.
9. Phát hiện chu trình và **từ chối cấu hình/đánh giá an toàn**, không lặp vô hạn và không cấp quyền từ kết quả tính dở.
10. **Không.** Role assignments từ DB/hệ thống quản trị đáng tin cậy, không tự khai.
11. **DENY.** Hard constraint `locked=false` không được union của role ghi đè.
12. `report.read` và `report.export` là action khác nhau, còn có phạm vi tenant/project, tài nguyên và dữ liệu nhạy cảm phải kiểm riêng.

### Câu hỏi tự kiểm tra

**Composite role là phép union mọi quyết định cuối của role con?** Không. Phép union quyền tiềm năng là một mô hình phổ biến; quyết định cuối còn phụ thuộc scope, chính sách DENY/ABAC và các điều kiện của resource.

**Tại sao cần kiểm chu trình role graph?** Để tránh đệ quy vô hạn và cấu hình sai khiến quyền không thể xác định đáng tin cậy.

**Role cấp ở tenant A có tự dùng được ở tenant B?** Không. Phải có assignment hợp lệ ở đúng scope.

**Thu hồi composite đã đủ để chắc chắn thu hồi một permission?** Không. Permission có thể còn đến từ role hoặc composite khác.

**Chỉnh role con có phải thay đổi bảo mật?** Có. Những composite phụ thuộc có thể nhận hoặc mất quyền hiệu lực ngay khi role graph thay đổi.

## 18. Checklist xây dựng composite role an toàn

- [ ] Mỗi composite có mục đích nghiệp vụ và owner quản trị rõ ràng.
- [ ] Các role thành phần được liệt kê và **effective permissions** được mở rộng để review.
- [ ] Tên action cụ thể; tránh wildcard và quyền `manage` quá rộng.
- [ ] Đồ thị role không có chu trình, role lạ hay tầng lồng nhau vượt giới hạn.
- [ ] Role assignment ràng buộc đúng subject, tenant, project/resource và thời hạn.
- [ ] Role/assignment được quản trị tại server, không dùng dữ liệu tự khai của client.
- [ ] Các điều kiện ABAC, owner, trạng thái, lock và quan hệ ACL/ReBAC được xét sau bước hợp quyền.
- [ ] Role graph và assignments được kiểm tra **SoD**, kể cả quyền suy ra gián tiếp.
- [ ] Thêm role con hoặc permission có **diff quyền trước/sau**, review và test hồi quy.
- [ ] Quyền tạo/sửa/gán composite được bảo vệ trước privilege escalation và self-grant.
- [ ] PEP/PDP thực thi trên server cho đúng action, resource, tenant và context; deny by default.
- [ ] Cache quyền và closure có version/invalidation, xử lý đúng thu hồi quyền.
- [ ] Với thao tác ghi, data layer bảo vệ lại điều kiện quan trọng gần lúc thực thi.
- [ ] Audit có thể giải thích đường cấp quyền và phân biệt decision với enforcement outcome.
- [ ] Đã kiểm thử cả role đơn, role tổng hợp, hai tenant, hai project, SoD, chu trình, wildcard, action mới và endpoint bypass.

**Điểm ghi nhớ:** **Composite role giúp tái sử dụng những vai trò/quyền đã được định nghĩa, nhưng không được tự mở rộng phạm vi hay bỏ qua điều kiện bảo mật.** Một hệ thống RBAC an toàn tính quyền hiệu lực từ role graph **có kiểm soát**, giữ đúng tenant/project, áp dụng quyền tối thiểu và separation of duties, rồi để PDP quyết định trên **đúng subject – action – resource – context** và PEP thực thi tại server.
