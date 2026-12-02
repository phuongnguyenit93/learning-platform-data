# Role review: Rà soát vai trò và quyền được cấp trong RBAC

## 1. Role review là gì?

Trong **Role-Based Access Control (RBAC)**, **role** là tập quyền gắn với một trách nhiệm hoặc chức năng nghiệp vụ, ví dụ `viewer`, `editor`, `finance_approver` hoặc `tenant_admin`. Người dùng được **gán role** trong một phạm vi xác định; hệ thống dùng role cùng các điều kiện khác để quyết định người đó được thực hiện action nào trên resource nào.

**Role review (rà soát vai trò)** là hoạt động có kiểm soát nhằm trả lời hai nhóm câu hỏi:

1. **Định nghĩa vai trò có còn phù hợp không?** Một role bao gồm những permission nào, có quyền quá rộng, quyền không còn sử dụng, quyền nhạy cảm hoặc kế thừa ngoài ý muốn không?
2. **Việc gán vai trò có còn hợp lệ không?** Ai đang sở hữu role đó, trong tenant/project nào, vì lý do công việc gì, được cấp từ khi nào, có cần giữ hoặc thu hồi không?

Ví dụ, trong ứng dụng SaaS, Bình từng là `editor` tại tenant `T1` để chỉnh sửa báo cáo. Sau khi chuyển sang nhóm kiểm toán, Bình chỉ cần quyền `viewer`. Nếu binding `editor@T1` vẫn tồn tại, Bình đang có quyền vượt nhu cầu dù mọi middleware RBAC đều hoạt động đúng theo cấu hình hiện tại. Role review giúp phát hiện và giải quyết việc đó.

Trong module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, role review bổ sung cho việc học **subject – action – resource – context**, RBAC/ABAC, phân quyền ở mức đối tượng và tenant, thực thi tại server, quản lý policy, kiểm toán và kiểm thử lỗ hổng truy cập. **Review không phải một lần kiểm tra giao diện; đó là quá trình xác minh và cải thiện trạng thái quyền thực tế của hệ thống.**

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **review định nghĩa role**, **review gán role** và **kiểm tra authorization trên từng request**.
2. Đọc ma trận role–permission và xác định quyền hiệu lực theo tenant, nhóm, kế thừa hoặc ngoại lệ.
3. Phát hiện quyền vượt nhu cầu, gán role đã lỗi thời, quyền nhạy cảm và xung đột nhiệm vụ (*Separation of Duties – SoD*).
4. Thiết kế quy trình role review có owner, reviewer, bằng chứng, quyết định, thời hạn và bước thực thi thu hồi.
5. Viết tiêu chí kiểm thử chứng minh việc sửa role hoặc thu hồi binding đã thay đổi **quyền thực thi ở server**, kể cả khi có cache, ACL hoặc policy bổ sung.

## 2. Phân biệt role review với các hoạt động liên quan

| Hoạt động | Câu hỏi trọng tâm | Kết quả |
| --- | --- | --- |
| **Role design / role engineering** | Nên có những vai trò nào cho nghiệp vụ? | Danh mục role, cấu trúc và permission dự kiến |
| **Role definition review** | Permission bên trong mỗi role có còn đúng? | Giữ, sửa, tách, gộp hoặc loại bỏ role |
| **Role assignment review / access certification** | Chủ thể nào còn cần role được gán? | Giữ, giảm, thu hồi, chuyển phạm vi hoặc yêu cầu xác minh |
| **Authorization decision** | Request này có được thực hiện trên object này không? | `PERMIT`, `DENY` hoặc kết quả đánh giá tương ứng |
| **Policy change management** | Thay đổi rule được kiểm thử, duyệt và phát hành thế nào? | Policy/version đã được phê duyệt, rollout và rollback |
| **Audit** | Ai đã thay đổi quyền, quyết định gì và khi nào? | Dấu vết truy vết và bằng chứng kiểm soát |

**Một role đã qua review không đồng nghĩa mọi request của người giữ role đều được phép.** Ví dụ, `editor` có `document:update-content` tại `T1` vẫn có thể bị từ chối sửa tài liệu không thuộc mình, tài liệu đã `published` hoặc thuộc `T2`.

Ngược lại, kết quả `DENY` của API không thay thế review role. Một role chưa từng được dùng trong ba tháng vẫn cần xem nó có còn phù hợp với công việc không, dù chưa ghi nhận truy cập bị cấm.

### Hai câu hỏi phải luôn đi cùng nhau

```text
ROLE DEFINITION:
  editor@tenant -> document:read, document:update-content

ROLE BINDING:
  user:u17 -> editor ở tenant:T1

EFFECTIVE AUTHORIZATION:
  can(u17, document:update-content, document:D42, context) ?
```

Định nghĩa role và binding chỉ là **đầu vào** cho authorization. Quyết định cuối còn có thể phụ thuộc resource ID, ownership, ACL, tenant, trạng thái, MFA và policy bổ sung.

## 3. Những thành phần cần rà soát trong mô hình RBAC

Một hệ thống có thể có các thực thể sau:

| Thành phần | Ví dụ | Câu hỏi khi review |
| --- | --- | --- |
| **Role definition** | `finance_approver` | Mục đích nghiệp vụ và owner còn rõ không? |
| **Permission** | `invoice:approve`, `invoice:export` | Action nào thực sự cần, action nào nhạy cảm? |
| **Role–permission mapping** | `finance_approver` → `invoice:approve` | Có quyền mới được thêm vào mà chưa review không? |
| **Subject–role binding** | `u17` → `finance_approver@T1` | Subject còn cần quyền tại `T1` không? |
| **Scope** | Tenant `T1`, project `P8`, global | Quyền có vượt phạm vi công việc không? |
| **Role hierarchy** | `lead` kế thừa `agent` | Quyền kế thừa có mở rộng vượt dự kiến không? |
| **Group/IdP mapping** | Nhóm IAM → role ứng dụng | Binding bắt nguồn từ đâu? Thu hồi ở nguồn nào? |
| **Temporal grant** | Role khẩn cấp đến hết ngày | Role có hết hạn đúng không? |
| **Constraint** | MFA, SoD, không truy cập chéo tenant | Có được enforcement đúng lúc không? |
| **Ownership và audit** | Role owner, approver, ticket cấp quyền | Ai chịu trách nhiệm giải thích và chứng nhận? |

Đặc biệt, **binding nên được hiểu như một quan hệ có phạm vi**:

```text
(subjectId, roleId, scopeType, scopeId, grantedBy, grantedAt, expiresAt)

Ví dụ:
  (u17, editor, tenant, T1, admin-T1, 2026-06-01, null)
```

Không được diễn giải binding `editor@T1` thành `editor` trên toàn hệ thống. Nếu role global thực sự tồn tại, nó phải là một loại scope riêng có chủ sở hữu và yêu cầu phê duyệt mạnh hơn.

### Role đang được gán khác quyền thực tế

Ví dụ role `analyst` trực tiếp có `report:read`, nhưng một nhóm `report-specialists` cấp thêm `report:export`. Nếu chỉ đọc bảng gán role chính, reviewer có thể bỏ sót quyền export hiệu lực. Bởi vậy, cần tính tới:

- Gán role trực tiếp, qua nhóm, SSO/IdP, đồng bộ SCIM hoặc qua vai trò kế thừa.
- ACL hoặc quan hệ chia sẻ riêng theo đối tượng, nếu hệ thống có kết hợp RBAC với ReBAC/ABAC.
- Quyền gắn trực tiếp cho tài khoản, đặc quyền của service account, cơ chế ủy nhiệm hoặc break-glass.
- Điều kiện policy có thể làm giảm phạm vi thực thi, như tenant, owner, trạng thái `draft` hoặc MFA.

Không phải nguồn nào cũng là một role binding trong RBAC thuần. **Báo cáo review cần ghi rõ quyền đến từ role, ACL, group hay policy khác**, thay vì gộp chúng một cách khiến người kiểm toán hiểu sai.

## 4. Khi nào nên tổ chức role review?

Không có một chu kỳ duy nhất phù hợp cho mọi hệ thống. Tần suất và độ sâu nên dựa trên độ nhạy của action, loại chủ thể và mức thay đổi của tổ chức.

| Tác nhân kích hoạt | Ví dụ | Điều cần kiểm tra |
| --- | --- | --- |
| **Định kỳ** | Rà soát quyền nhạy cảm theo lịch nội bộ | Quyền còn cần thiết, owner còn hợp lệ |
| **Thay đổi nhân sự** | Chuyển nhóm, nghỉ việc, hết hợp đồng | Thu hồi hoặc giảm role và các grant liên quan |
| **Thay đổi trách nhiệm** | Agent được chuyển thành auditor | Permission cũ có cần loại bỏ không? |
| **Thay đổi policy/role** | Role `editor` được thêm `document:export` | Những người đang giữ role có được hưởng quyền mới một cách hợp lệ không? |
| **Tạo/chia tách tenant** | Chuyển dữ liệu sang tenant mới | Scope binding có còn chính xác? |
| **Sự cố hoặc phát hiện bất thường** | Role được cấp hàng loạt, admin ngoài giờ | Đánh giá lại và xử lý cấp thiết |
| **Vai trò đặc quyền/khẩn cấp** | `platform_admin`, `break_glass` | Thời hạn, MFA, phê duyệt, kiểm toán sau sử dụng |
| **Tài khoản máy và tích hợp** | Job dùng service principal không còn cần thiết | Phạm vi, khóa/credential, owner kỹ thuật, thời hạn |

**Không chờ kỳ review định kỳ để xử lý nghỉ việc hoặc thu hồi khẩn cấp.** Cơ chế lifecycle identity (joiner–mover–leaver) và khóa tài khoản cần chủ động theo chính sách tổ chức; review định kỳ là lớp phát hiện bổ sung.

## 5. Chuẩn bị dữ liệu: tạo snapshot quyền có thể giải thích

Muốn reviewer quyết định chính xác, cần cho họ thấy **quyền thực tế** chứ không chỉ tên role. Một gói review tối thiểu nên có:

1. **Subject:** ID, loại tài khoản, bộ phận/chủ sở hữu, trạng thái còn hoạt động, thời hạn hợp đồng nếu áp dụng.
2. **Binding:** role, scope tenant/project, nguồn cấp, người cấp, ngày cấp, ngày hết hạn, lý do và ticket.
3. **Permission:** các action/resource type được cấp qua role, quyền thừa kế và độ nhạy.
4. **Dữ liệu hỗ trợ:** lần dùng cuối hoặc dữ liệu sử dụng được phép thu thập, thay đổi công việc, cảnh báo xung đột SoD.
5. **Điều kiện runtime:** giới hạn tenant/object, MFA, state, ACL, policy dùng để giảm hoặc bổ sung quyền.
6. **Phiên bản:** snapshot thời điểm nào, version policy/role nào, mapping group từ hệ thống nào.

Các trường nhạy cảm như danh sách tài nguyên riêng tư, dữ liệu nhân sự hoặc nội dung audit phải được **giới hạn cho reviewer có quyền**. Người duyệt role tại tenant `T1` không được nhìn thấy người dùng/role binding của tenant `T2` chỉ vì cùng một màn hình review.

### Tại sao phải có snapshot và độ tươi?

Giả sử reviewer mở chiến dịch review vào ngày `D1`, nhưng trước khi duyệt vào `D7`, role được bổ sung permission `export`. Nếu màn hình chỉ hiển thị tên role ở `D1`, quyết định “giữ role” có thể vô tình giữ **quyền mới** mà reviewer chưa từng xem.

Nên ghi **revision hoặc digest của định nghĩa role và binding**, hiển thị thay đổi phát sinh, và yêu cầu review lại khi phạm vi quyền thay đổi đáng kể. Chỉ ghi “approved” mà không biết reviewer đã xem tập quyền nào sẽ làm bằng chứng review yếu.

## 6. Review định nghĩa role: role có đang quá rộng?

### 6.1. Bắt đầu từ nhiệm vụ, không bắt đầu từ tên

Một role có tên `manager` không mặc nhiên cần mọi quyền quản trị. Role owner phải mô tả **nhiệm vụ được phép** và chứng minh từng permission hỗ trợ nhiệm vụ đó.

Ví dụ:

| Permission | `support_agent` | `support_lead` | Câu hỏi review |
| --- | --- | --- | --- |
| `ticket:read` | Có, ticket được phân công | Có, ticket cùng tenant | Scope theo object/tenant có rõ không? |
| `ticket:update-description` | Có, ticket đang `open` được phân công | Có, ticket cùng tenant khi `open` | Trường nhạy cảm có bị giới hạn? |
| `ticket:assign` | Không | Có | Người được phân công có phải thành viên tenant không? |
| `ticket:close` | Không | Có với điều kiện workflow | Có phê duyệt hoặc điều kiện state? |
| `ticket:export` | Không | Chưa có | Export là action nhạy cảm riêng hay bị gộp vào read? |
| `user:manage-role` | Không | Không | Có quyền leo thang đặc quyền qua role không? |

Một role có vài trăm permission không nhất thiết sai, nhưng cần chứng minh được **mối liên hệ giữa permission và nhiệm vụ**. Ngược lại, quá nhiều role nhỏ không có owner cũng làm tăng chi phí review và sai sót vận hành.

### 6.2. Rà soát role hierarchy

Trong RBAC có hierarchy, role cấp trên có thể kế thừa quyền của role cấp dưới. Ví dụ:

```mermaid
flowchart BT
    Viewer["viewer: ticket:read"] --> Agent["agent: update-description"]
    Agent --> Lead["lead: assign / close"]
    Lead --> Admin["tenant_admin: manage-settings"]
```

Sơ đồ là **mô hình minh họa**: mỗi role ở trên kế thừa quyền ở dưới theo quy ước đã chọn. Khi thêm `ticket:export` cho `viewer`, mọi role phía trên **có thể được hưởng quyền mới**. Review phải xét quyền **sau khi mở rộng kế thừa**, không chỉ permission gán trực tiếp. Kiến trúc có thể chọn hierarchy khác hoặc không dùng hierarchy; không tự suy luận từ tên role.

### 6.3. Tách, gộp và loại bỏ role

Một số tín hiệu:

- **Role quá rộng:** một nhóm cần `report:read` nhưng role đang có cả `report:export` và `report:delete`.
- **Role bị trùng:** hai role có cùng permission và cùng scope, khác tên nhưng không khác mục đích rõ ràng.
- **Role không còn owner:** không ai xác nhận tại sao permission vẫn tồn tại.
- **Role có quyền từ legacy service:** API đã ngừng nhưng permission chưa được quản lý.
- **Role explosion:** mỗi user được tạo role riêng, gây khó chứng nhận và thay đổi quyền nhất quán.

Hành động đề xuất có thể là tách `report_reader` và `report_exporter`, áp dụng quyền theo object/context qua policy bổ sung, gộp role trùng và loại bỏ role không dùng **sau khi đánh giá tác động**. Không xóa permission ngay khi đang phục vụ luồng nghiệp vụ thiết yếu mà chưa có kế hoạch chuyển đổi.

## 7. Review gán role: ai còn cần quyền?

Mỗi binding nên có một quyết định rõ ràng. Một bảng review có thể như sau:

| Subject | Role/scope | Lý do ban đầu | Quan sát hiện tại | Kết luận |
| --- | --- | --- | --- | --- |
| `u17` | `editor@T1` | Soạn báo cáo nhóm A | Đã chuyển sang bộ phận kiểm toán | Giảm xuống role đọc phù hợp sau xác minh |
| `u24` | `finance_approver@T1` | Duyệt hóa đơn | Vẫn là approver hợp lệ | Giữ, có xác nhận owner |
| `u31` | `tenant_admin@T2` | Xử lý sự cố ngắn hạn | Thời hạn cấp khẩn đã hết | Thu hồi hoặc hết hạn ngay theo policy |
| `svc-export` | `report_exporter@T1` | Job xuất báo cáo | Job còn hoạt động; owner rõ | Giữ với scope và credential kiểm soát |
| `u40` | `viewer@T1` | Truy cập một dự án | Không tìm được owner/yêu cầu hiện tại | Cần điều tra, có thời hạn chốt quyết định |

**Không sử dụng dữ liệu “lần truy cập cuối” như bằng chứng duy nhất để tự động thu hồi:** một tài khoản có quyền hiếm khi dùng nhưng vẫn cần cho nghiệp vụ mùa vụ, hoặc hệ thống log chưa đủ. Dữ liệu sử dụng là tín hiệu hỗ trợ reviewer, không thay thế xác nhận nhu cầu công việc và rủi ro.

### Các quyết định nên có trạng thái riêng

- **Retain / giữ:** xác nhận còn cần role với scope hiện tại, người xác nhận và bằng chứng.
- **Revoke / thu hồi:** gỡ role binding hoặc thu hẹp scope; kiểm tra hoàn tất ở nguồn có thẩm quyền.
- **Modify / giảm hoặc thay đổi:** thay role/permission/scope thành cấu hình đã được review.
- **Investigate / cần làm rõ:** yêu cầu xác minh owner hoặc nhu cầu trong một thời hạn; không coi “đã gửi email” là quyết định đã hoàn tất.
- **Escalate / nâng cấp kiểm tra:** quyền đặc biệt, role global, xung đột SoD hoặc thiếu người duyệt hợp lệ.

Quy trình nghiệp vụ có thể đặt tên trạng thái khác, nhưng **kết quả review và kết quả thực thi thay đổi là hai sự kiện riêng**. `REVOKE_APPROVED` không có nghĩa quyền thực tế đã bị thu hồi.

## 8. Separation of Duties (SoD) và các tổ hợp quyền nguy hiểm

**SoD** giúp giảm rủi ro một chủ thể tự hoàn thành những bước lẽ ra cần kiểm soát độc lập, ví dụ **tạo nhà cung cấp** và **duyệt thanh toán**.

| Tình huống | Xung đột | Hướng kiểm soát |
| --- | --- | --- |
| `vendor:create` + `payment:approve` | Có thể tự tạo đối tác rồi duyệt thanh toán | Tách role hoặc yêu cầu phê duyệt độc lập |
| `invoice:create` + `invoice:approve-own` | Tự duyệt hóa đơn do mình tạo | ABAC: không duyệt resource do mình tạo |
| `policy:edit` + `policy:publish` | Tự sửa và phát hành quy tắc cấp quyền | Tách author/approver/publisher cho thay đổi nhạy cảm |
| `user:grant-admin` + `audit:delete` | Nâng quyền và xóa dấu vết | Hạn chế hành động/khóa xóa log, tách quyền |
| `report:export` + quyền xem dữ liệu mật toàn tenant | Xuất dữ liệu vượt nhu cầu | Role chuyên biệt, MFA, hạn thời gian và audit |

**Static SoD** chặn việc cùng một subject được gán đồng thời những role hoặc permission xung đột. **Dynamic SoD** cho phép chủ thể mang nhiều vai trò nhưng ngăn các hành động trái ngược trong **cùng một quy trình, phiên hoặc resource**, ví dụ người lập hóa đơn không được duyệt chính hóa đơn đó.

Role review phải phân biệt:

1. **Xung đột ở tầng entitlement:** subject đang có cả hai role nguy hiểm không?
2. **Xung đột ở hành vi thực tế:** subject có thể hoàn thành cả hai bước trên cùng đối tượng không?
3. **Kiểm soát bù:** nếu không thể tách vai trò, có phê duyệt độc lập, giới hạn đối tượng, audit hoặc MFA phù hợp không?

Chỉ nhìn tên role `creator` và `approver` chưa đủ nếu quyền còn được gán qua group hoặc kế thừa. Cũng không nên kết luận hai quyền luôn nguy hiểm trong mọi nghiệp vụ: phải có **danh sách xung đột được owner và bảo mật phê duyệt**.

## 9. Độ nhạy của role, scope và quyền đặc biệt

Không phải mọi binding cần cùng một mức review. Chẳng hạn:

| Mức rủi ro minh họa | Đặc điểm | Cách review phù hợp |
| --- | --- | --- |
| **Thông thường** | `viewer@T1` trên dữ liệu nội bộ ít nhạy cảm | Owner xác nhận nhu cầu và scope |
| **Cao** | `report_exporter`, `invoice_approver`, role trên dữ liệu hạn chế | Reviewer hiểu nghiệp vụ và điều kiện MFA/SoD |
| **Rất cao** | `tenant_admin`, `policy_publisher`, `security_admin` | Phê duyệt độc lập, kiểm tra kỹ scope, thời hạn, audit |
| **Khẩn cấp** | `break_glass` có quyền rộng trong thời gian ngắn | Hạn dùng, giám sát sử dụng và review sau sự kiện |

Đây là ví dụ về **phân tầng theo rủi ro**, không phải chu kỳ hay cấp bậc bắt buộc cho mọi tổ chức. Nên quy định thời hạn chứng nhận, quy trình xử lý quá hạn và yêu cầu đối với từng loại quyền trong chính sách nội bộ.

### Bẫy “admin là admin”

`tenant_admin@T1` chỉ có thẩm quyền ở `T1` theo mô hình SaaS thông thường. Nếu cần quản trị đa tenant, hãy định nghĩa role/scope riêng có kiểm soát, thay vì triển khai một điều kiện:

```ts
// SAI: role đúng tên nhưng không ràng buộc tenant/resource/action.
if (subject.role === "admin") return true;
```

Ngay cả role rất cao cũng có thể cần policy bổ sung cho thao tác như `export-restricted`, `manage-policy`, `transfer-ownership` hoặc `delete-audit-record`.

## 10. Quy trình role review từ chuẩn bị đến xác nhận thu hồi

Một quy trình có thể chia thành các bước sau:

```mermaid
flowchart TD
    A["Xác định scope và owner"] --> B["Chụp snapshot role / binding / effective permissions"]
    B --> C["Phân loại theo rủi ro và SoD"]
    C --> D["Gửi bằng chứng cho reviewer được ủy quyền"]
    D --> E{"Quyết định review"}
    E -->|Giữ| F["Ghi lý do, phiên bản và thời hạn chứng nhận"]
    E -->|Giảm / thu hồi| G["Tạo thay đổi quyền được phê duyệt"]
    E -->|Chưa rõ| H["Điều tra và escalation theo deadline"]
    G --> I["Thực thi ở nguồn có thẩm quyền"]
    I --> J["Đọc lại quyền hiệu lực và xác minh PEP"]
    J --> K["Ghi audit + đóng finding"]
    F --> K
    H --> D
```

### Bước 1: Xác định phạm vi

Chọn tenant, hệ thống, tập role và nhóm chủ thể. Với hệ thống nhiều tenant, reviewer chỉ được thấy **tenant mình phụ trách**, trừ khi có quyền hợp lệ để review toàn nền tảng.

### Bước 2: Tạo snapshot được kiểm chứng

Gom role definition, permission trực tiếp/kế thừa, binding, nguồn group/IdP và các thuộc tính làm thay đổi quyền thực tế. Đánh dấu thời gian và phiên bản để reviewer biết chính xác mình đang xem gì.

### Bước 3: Đánh giá rủi ro và chọn reviewer

Role owner đánh giá permission; quản lý nghiệp vụ hoặc data owner xác nhận người nào còn cần role; đội bảo mật rà soát các quyền nhạy cảm hoặc SoD. **Không để một người tự chứng nhận quyền đặc biệt của chính mình** nếu chính sách yêu cầu tách trách nhiệm.

### Bước 4: Ghi quyết định có bằng chứng

Với mỗi binding, lưu quyết định, reviewer, lý do, thời điểm, version snapshot, thời hạn xử lý và ticket thay đổi. Quyết định hàng loạt chỉ hợp lý nếu reviewer nhìn rõ **tất cả binding và quyền** trong nhóm đó.

### Bước 5: Thực thi thay đổi ở nguồn sự thật

Nếu quyền được cấp từ nhóm IdP, cần thu hồi **tại nhóm đó** hoặc tại cơ chế liên kết hiệu lực; chỉ xóa bản sao trong ứng dụng có thể khiến đồng bộ kế tiếp cấp lại quyền. Nếu role được gán trực tiếp trong tenant, sửa binding tại kho có thẩm quyền theo quy trình kiểm soát.

### Bước 6: Xác minh hiệu lực và đóng finding

Đọc lại binding/quyền, kiểm tra cache và session theo yêu cầu thu hồi, thử các action quan trọng tại PEP và ghi kết quả. Không đóng finding chỉ vì một job revoke được xếp hàng nhưng chưa thực sự áp dụng.

### Bước 7: Theo dõi quá hạn và cải tiến

Các mục “cần điều tra”, tài khoản không rõ owner, role toàn cục và quyền đặc biệt không thể để tồn tại vô thời hạn. Quy trình cần deadline/escalation phù hợp và xử lý khẩn cấp độc lập với chiến dịch định kỳ.

## 11. Ví dụ xuyên suốt: review role của hệ thống ticket đa tenant

Giả sử một ứng dụng có các role `agent`, `lead`, `auditor`, `tenant_admin`. Ticket có `tenantId`, `assigneeId`, `status`, `classification`.

Quy tắc nghiệp vụ:

- `agent` được xem và sửa mô tả ticket `internal`, còn `open`, được phân công cho mình, trong tenant đã xác minh.
- `lead` được phân công ticket `open` cho user có membership hợp lệ trong cùng tenant; ticket `restricted` yêu cầu MFA.
- `auditor` đọc ticket trong tenant theo policy nhưng **không có** quyền sửa hoặc phân công.
- `tenant_admin` quản trị membership tại tenant của mình, không tự trở thành `platform_admin`.

### Snapshot trước review

| Subject | Binding tại snapshot | Công việc hiện tại | Finding |
| --- | --- | --- | --- |
| An | `agent@T1` | Hỗ trợ ticket của T1 | Phù hợp nếu chỉ có quyền đúng đối tượng |
| Bình | `lead@T1` | Đã chuyển sang kiểm toán T1 | Role có thể vượt nhu cầu; cần đổi sang `auditor@T1` |
| Chi | `tenant_admin@T1` | Còn là admin T1 | Giữ nếu owner xác nhận, MFA và audit đạt |
| Dũng | `agent@T1`, `agent@T2` | Chỉ làm cho T2 | Cần xác minh và có thể thu hồi `agent@T1` |
| `svc-sync` | `tenant_admin@T1` | Chỉ đồng bộ dữ liệu ticket | Quyền quản trị có thể quá rộng; thiết kế role service riêng |

### Kế hoạch xử lý

1. **Bình:** xác nhận chuyển việc; cấp role mới thích hợp theo quy trình và thu hồi `lead@T1`. Kiểm tra không còn `ticket:assign` qua group/ACL khác.
2. **Dũng:** nếu thực sự không còn nhiệm vụ ở T1, thu hồi binding ở đúng nguồn cấp; giữ `agent@T2`, tránh xóa toàn bộ role của người này.
3. **`svc-sync`:** đánh giá tập action thực sự cần; tạo role kỹ thuật hạn chế, chuyển job sang role mới, kiểm thử trước khi thu hồi quyền cũ.
4. **Chi:** rà soát định nghĩa `tenant_admin`; nếu role mới được bổ sung `ticket:export-restricted`, phải review lại tác động thay vì mặc định kế thừa quyền mới.

### Vì sao review role không được thay thế policy theo đối tượng?

Sau khi Bình được đổi sang `auditor@T1`, một request đọc ticket `K42` vẫn phải có:

```text
subject: Binh, membership auditor@T1 active
action: ticket:read
resource: K42 với tenantId/status/classification thật
context: activeTenantId=T1, MFA theo yêu cầu

PEP chỉ tiếp tục nếu PDP trả PERMIT cuối cùng hợp lệ.
```

**Không được cho phép** dựa trên thông tin “Bình đã qua role review”. Quyền role là điều kiện đầu vào; kiểm tra resource và context vẫn cần ở server.

## 12. Ví dụ TypeScript: phát hiện finding trong snapshot role

Đoạn mã dưới đây chỉ **phát hiện ứng viên cần review**, không tự cấp hay thu hồi quyền. Nó cho thấy tại sao role, scope, nguồn grant và SoD nên được biểu diễn tường minh.

```ts
type Role = "agent" | "lead" | "auditor" | "tenant_admin";
type Scope = { kind: "tenant"; tenantId: string };

type RoleBinding = {
  id: string;
  subjectId: string;
  role: Role;
  scope: Scope;
  active: boolean;
  source: "direct" | "idp-group";
  grantedAt: string;
  expiresAt: string | null;
};

type RoleDefinition = {
  name: Role;
  permissions: ReadonlySet<string>;
  revision: number;
};

type ReviewFinding = {
  bindingId: string;
  kind: "EXPIRED" | "INACTIVE" | "SENSITIVE_ROLE" | "ROLE_UNMAPPED";
  details: string;
};

const sensitiveRoles = new Set<Role>(["tenant_admin"]);

function inspectBindings(
  bindings: readonly RoleBinding[],
  definitions: ReadonlyMap<Role, RoleDefinition>,
  evaluatedAt: Date,
): ReviewFinding[] {
  const findings: ReviewFinding[] = [];

  for (const binding of bindings) {
    if (!binding.active) {
      findings.push({
        bindingId: binding.id,
        kind: "INACTIVE",
        details: "Binding không còn active; cần kiểm tra trạng thái đồng bộ",
      });
    }
    if (binding.expiresAt !== null) {
      const expiry = Date.parse(binding.expiresAt);
      // Timestamp sai cũng cần được xử lý ở lớp validate nguồn dữ liệu.
      if (!Number.isFinite(expiry)) {
        findings.push({
          bindingId: binding.id,
          kind: "ROLE_UNMAPPED",
          details: "Ngày hết hạn không hợp lệ; yêu cầu sửa dữ liệu",
        });
      } else if (expiry <= evaluatedAt.getTime()) {
        findings.push({
          bindingId: binding.id,
          kind: "EXPIRED",
          details: "Binding đã quá hạn, cần xác minh thu hồi thực tế",
        });
      }
    }
    if (!definitions.has(binding.role)) {
      findings.push({
        bindingId: binding.id,
        kind: "ROLE_UNMAPPED",
        details: "Không tìm thấy định nghĩa role ở snapshot",
      });
    }
    if (binding.active && sensitiveRoles.has(binding.role)) {
      findings.push({
        bindingId: binding.id,
        kind: "SENSITIVE_ROLE",
        details: "Role nhạy cảm cần reviewer có thẩm quyền chứng nhận",
      });
    }
  }
  return findings;
}
```

Trong một hệ thống sản xuất, `ROLE_UNMAPPED` nên được tách thành mã finding riêng cho schema/timestamp lỗi. Ví dụ trên gộp lại cho gọn. **Một finding là tín hiệu cần hành động hoặc xác minh**, không tự là quyết định `DENY` tại runtime. Dữ liệu role binding hết hạn hoặc không hợp lệ cũng phải được **PEP/PDP từ chối sử dụng khi cấp quyền**, chứ không chờ chiến dịch review phát hiện.

### Thử role–permission và quyền kế thừa

Nếu role definition có hierarchy, thuật toán review cần tính **tập permission hiệu lực** sau khi mở rộng kế thừa, rồi so sánh với *baseline* đã được nghiệp vụ chấp thuận. Không được tạo vòng kế thừa (`role A` kế thừa `B`, `B` kế thừa `A`) mà không phát hiện. Nếu có `deny` hoặc điều kiện ABAC, tập permission chỉ phản ánh **khả năng hành động tiềm năng**, chưa phải quyết định truy cập mọi đối tượng.

Ví dụ pseudocode:

```text
effectivePermissions(role) =
  directPermissions(role)
  UNION effectivePermissions(parentRole) theo hierarchy hợp lệ

finding khi:
  permission không thuộc baseline được duyệt
  OR role không có owner hợp lệ
  OR binding hết hạn / sai scope / không có nhu cầu
  OR effective permissions tạo SoD conflict

review finding -> quyết định -> thực thi -> xác minh quyền thật
```

## 13. Truy vấn minh họa để chuẩn bị dữ liệu review

Ví dụ SQL lấy binding và metadata role **trong một tenant đã được server xác minh**:

```sql
-- Ví dụ cơ sở dữ liệu tự thiết kế.
-- :verified_tenant_id không lấy trực tiếp từ header client.
SELECT
    rb.id AS binding_id,
    rb.user_id,
    rb.role_id,
    rb.tenant_id,
    rb.grant_source,
    rb.granted_at,
    rb.expires_at,
    rb.active,
    rd.revision AS role_revision,
    rd.owner_id AS role_owner_id
FROM role_bindings AS rb
JOIN role_definitions AS rd
  ON rd.id = rb.role_id
WHERE rb.tenant_id = :verified_tenant_id
ORDER BY rb.role_id, rb.user_id;
```

**Đây là truy vấn lập báo cáo review, không phải hàm kiểm tra quyền hoàn chỉnh.** Server phải xác minh reviewer được xem binding của tenant này. Truy vấn còn cần xử lý role bị thiếu định nghĩa (có thể dùng phép đối chiếu/outer join để phát hiện dữ liệu mồ côi), binding từ nhóm/IdP, hierarchy, trạng thái nhân sự và các quyền ACL nếu sản phẩm sử dụng.

Quan trọng hơn, khi reviewer phê duyệt thu hồi, hệ thống cần **áp dụng tại nguồn gốc** (`grant_source`) và sau đó kiểm chứng quyền hiệu lực. Không xóa chỉ bản ghi được đồng bộ rồi cho rằng kết quả đã vĩnh viễn.

## 14. Thực thi thay đổi role phải an toàn và có kiểm toán

Role review có thể dẫn đến **thay đổi quyền trực tiếp**. Chính thao tác approve/revoke này là một action nhạy cảm cần authorization riêng.

| Action quản trị | Điều kiện tối thiểu cần thiết |
| --- | --- |
| `role-review:view` | Reviewer có phạm vi được ủy quyền, không lộ dữ liệu tenant khác |
| `role-review:certify` | Reviewer đúng trách nhiệm và thấy snapshot/version cần duyệt |
| `role-binding:revoke` | Actor có quyền thu hồi trong scope; binding thật thuộc scope đó |
| `role-definition:update` | Actor có quyền quản trị policy, có review/version/diff theo rủi ro |
| `role-definition:publish` | Chỉ bản được duyệt, đúng digest và phạm vi phát hành |

### Thu hồi binding trong điều kiện concurrent update

Nếu reviewer duyệt thu hồi binding `b17` nhưng người khác đã sửa scope/role của binding đó sau snapshot, không nên thực thi “xóa theo ID” bất chấp mọi thay đổi. Một lệnh ghi có thể dùng **expected revision** và scope đã được xác minh:

```sql
UPDATE role_bindings
SET active = FALSE,
    revision = revision + 1
WHERE id = :binding_id
  AND tenant_id = :verified_tenant_id
  AND revision = :expected_revision
  AND active = TRUE
RETURNING id, user_id, role_id, tenant_id, revision;
```

Câu lệnh này **không tự thay thế authorization của người thao tác**; API phải xác minh người gọi có quyền thu hồi binding ấy. Nếu không cập nhật được bản ghi, cần tìm nguyên nhân conflict hoặc binding không còn hiệu lực, **không công bố thành công vô điều kiện**.

Khi thực thi nhiều thay đổi role, cần xác định transaction/all-or-nothing hay kết quả một phần, xử lý idempotency, nguồn IdP, cache và thời hạn thu hồi. Một role bị thu hồi có thể vẫn còn hiệu lực trong phiên/token cũ nếu kiến trúc xác thực và cache không có cơ chế cập nhật phù hợp.

## 15. Bằng chứng review, audit và chỉ số vận hành

Để review có thể kiểm toán, nên lưu **hai chuỗi bằng chứng**:

1. **Decision evidence:** reviewer nào, được ủy quyền cho scope nào, đã xem snapshot/role revision nào, quyết định gì, lý do và thời điểm.
2. **Remediation evidence:** job/ticket thay đổi nào, cập nhật tại nguồn có thẩm quyền thành công hay thất bại, thời gian nào, quyền hiệu lực sau thay đổi ra sao.

Ví dụ log nội bộ:

```json
{
  "event": "role_review.decision",
  "campaignId": "review-2026-Q4",
  "bindingId": "b17",
  "subjectId": "u17",
  "role": "lead",
  "scope": { "kind": "tenant", "id": "T1" },
  "roleRevision": 5,
  "decision": "REVOKE",
  "reviewerId": "manager-9",
  "reasonCode": "job-function-changed",
  "remediationStatus": "PENDING"
}
```

Mã log `PENDING` cho thấy **quyết định đã có nhưng thu hồi chưa được xác minh**. Khi xử lý xong cần có sự kiện kết quả khác để đóng vòng đời. Không ghi access token, bí mật IdP, nội dung tài liệu nhạy cảm hoặc toàn bộ dữ liệu nhân sự không cần thiết vào audit.

Các chỉ số nên phân biệt:

| Chỉ số | Ý nghĩa | Cảnh báo khi diễn giải |
| --- | --- | --- |
| % binding được review đúng hạn | Độ phủ chiến dịch | Không chứng minh quyền đã thực sự được sửa |
| % finding cần thu hồi | Tín hiệu quyền có thể vượt nhu cầu | Mẫu và phạm vi review khác nhau không so sánh trực tiếp |
| Thời gian từ quyết định đến revoke hiệu lực | Hiệu quả remediation | Phải đo ở **quyền hiệu lực**, không chỉ khi gửi lệnh |
| Số quyền đặc biệt chưa có owner | Rủi ro thiếu trách nhiệm | Cần ưu tiên theo mức nhạy cảm |
| Số SoD conflict chưa xử lý | Rủi ro phối hợp đặc quyền | Phân biệt conflict thật và ngoại lệ có kiểm soát |
| Thay đổi `DENY → PERMIT` ở role mới | Mức mở rộng quyền khi publish | Phải được review riêng, không suy từ tên role |

Đặc biệt, **“100% review completed” không đồng nghĩa “100% excess access removed”**: cần kiểm tra các finding đang chờ thu hồi, quyền gán qua nhiều nguồn và quyền còn hiệu lực do cache/session.

## 16. Ma trận kiểm thử role review và thu hồi

Kiểm thử cả **màn hình/quy trình review** lẫn **quyền truy cập thực tế sau remediation**.

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Reviewer T1 yêu cầu xem binding T2 | Bị từ chối; không lộ người dùng T2 |
| User thường gọi API `role-review:certify` | Bị chặn ở server |
| Reviewer tự duyệt quyền nhạy cảm của mình khi SoD yêu cầu độc lập | Bị từ chối hoặc chuyển cho approver khác |
| Reviewer duyệt binding từ snapshot cũ, role đã thêm quyền | Yêu cầu review lại hoặc cảnh báo khác biệt theo chính sách |
| Role không có owner hoặc permission không rõ mục đích | Tạo finding, không tự chứng nhận hợp lệ |
| Binding được gán qua IdP group | Thu hồi tại đúng nguồn; không bị đồng bộ cấp lại |
| Binding hết hạn nhưng session còn cache `PERMIT` | PEP/PDP từ chối ngoài giới hạn thu hồi đã định nghĩa |
| User giữ `editor@T2` nhưng bị thu hồi `editor@T1` | Không mất quyền hợp lệ ở T2; không còn quyền ở T1 |
| Role `lead` kế thừa quyền `agent` | Review hiển thị cả quyền kế thừa |
| Role hierarchy có chu trình hoặc định nghĩa lỗi | Không publish cấu trúc sai; cảnh báo lỗi |
| Subject có hai role tạo SoD conflict | Cảnh báo và xử lý theo rule được phê duyệt |
| Quyết định `REVOKE` nhưng job thực thi lỗi | Finding chưa đóng, có cảnh báo và lịch retry phù hợp |
| API revoke với binding ID khác tenant | Không thay đổi role binding khác tenant |
| Binding revision đổi trước khi revoke | Cập nhật có điều kiện không ghi đè thay đổi mới |
| Thu hồi role nhưng ACL khác vẫn cấp cùng permission | Báo cáo **quyền hiệu lực** phản ánh quyền vẫn còn từ ACL |
| Role definition được sửa, thêm quyền `export` | Review diff cho tất cả binding bị ảnh hưởng |
| Service account có role global thiếu owner | Escalation theo mức rủi ro, không mặc định giữ |
| API, GraphQL, tải file, job nền sử dụng quyền đã thu hồi | Enforcement không dùng entitlement stale ngoài chính sách |

### Bất biến cần chứng minh

```text
Review scope của tenant T1
  => Không xem/sửa binding chỉ thuộc tenant T2.

Binding đã được thu hồi ở nguồn có thẩm quyền
  => Không được dùng binding đó để tạo PERMIT mới
     ngoài giới hạn nhất quán/thu hồi đã được chấp thuận.

Quyết định review = REVOKE
  => Không đánh dấu remediation COMPLETED
     trước khi xác minh quyền hiệu lực.

Role definition thay đổi
  => Các binding bị ảnh hưởng phải được đánh giá tác động.
```

Có thể dùng test bảng, property-based testing và integration test với IAM/PIP, PDP, API thực tế, cache và hàng đợi. Chỉ kiểm tra DB role binding chưa đủ nếu token hoặc ACL vẫn cho phép thực thi action.

## 17. Những lỗi thường gặp khi rà soát role

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ liệt kê role name | Không thấy permission thực tế và kế thừa | Hiển thị effective permissions và nguồn grant |
| Giả định một role áp dụng global | Quyền vượt tenant/project | Luôn gắn binding với scope |
| Chỉ review role admin | Bỏ sót quyền nhạy cảm như export/approve | Phân loại theo action và rủi ro |
| Cho reviewer tự duyệt quyền đặc biệt của mình | Xung đột lợi ích | Áp SoD và approver độc lập khi cần |
| Chỉ nhìn lần đăng nhập cuối | Thu hồi nhầm quyền nghiệp vụ ít dùng | Kết hợp chứng cứ công việc, owner và rủi ro |
| Giữ binding không rõ owner vô thời hạn | Privilege creep | Deadline, escalation và xử lý tạm thời theo rủi ro |
| Xóa role tại bản sao ứng dụng | Đồng bộ IdP cấp lại | Thu hồi ở nguồn có thẩm quyền |
| Đánh dấu xong khi lệnh revoke vừa gửi | Quyền vẫn tồn tại | Xác minh ở nguồn, cache và enforcement |
| Sửa role definition không đánh giá người đang giữ | Mở quyền hàng loạt ngoài ý định | Phân tích diff `DENY → PERMIT` và review tác động |
| Nghĩ review thành công là đủ bảo vệ object | BOLA/IDOR ở API vẫn tồn tại | PEP luôn kiểm tra subject/action/resource/context |

## 18. Bài tập thực hành: role review trước đợt kiểm toán

Một ứng dụng quản lý chi phí có các role:

```text
expense_viewer:
  expense:read

expense_creator:
  expense:read, expense:create, expense:update-own-draft

finance_approver:
  expense:read, expense:approve

finance_admin:
  expense:read, expense:approve, expense:export, user:grant-role
```

Các binding tại snapshot:

| Subject | Role/scope | Thông tin công việc |
| --- | --- | --- |
| Lan | `finance_approver@T1` | Đang duyệt chi phí T1 |
| Minh | `finance_admin@T1` | Đã chuyển sang nhóm báo cáo |
| Hà | `expense_creator@T1`, `finance_approver@T1` | Tạo và phê duyệt chi phí |
| Phúc | `finance_admin@T2` | Admin kỹ thuật T2 có phê duyệt tạm thời |
| `svc-export` | `finance_admin@T1` | Chỉ cần xuất báo cáo cuối tháng |

**Nhiệm vụ:**

1. Xác định quyền nhạy cảm và role nào có nguy cơ chứa quá nhiều permission.
2. Nêu ít nhất ba finding cần reviewer xác nhận; không tự suy diễn người dùng đã mất quyền chỉ từ mô tả công việc.
3. Xác định cặp action có SoD conflict, và đề xuất cách cấm người tạo chi phí tự duyệt chính chi phí đó.
4. Thiết kế role riêng cho `svc-export` theo nguyên tắc ít đặc quyền nhất, kèm scope/TTL/owner.
5. Viết một bản ghi review cho binding của Minh gồm role revision, reviewer, quyết định, lý do, remediation status.
6. Thiết kế bước thu hồi từ IdP hoặc nguồn ứng dụng, và cách xác minh sau thu hồi qua API.
7. Lập ít nhất tám test: reviewer T1 xem binding T2, sửa role nhạy cảm, dữ liệu cache cũ, binding thay đổi revision, ACL còn quyền, role hierarchy, thiếu owner, job export.

**Gợi ý tự đối chiếu:** role `finance_admin` có cả `user:grant-role` nên không nên là quyền mặc định của job chỉ xuất báo cáo. Hà mang hai role có nguy cơ SoD, nhưng cấm tự duyệt chi phí còn cần **điều kiện tại resource** (`expense.createdBy != subject.id`). Minh cần xác minh trách nhiệm mới rồi mới quyết định giảm role. Phúc ở `T2` không được dùng quyền admin để truy cập `T1`. Review phải kết thúc bằng **quyền hiệu lực đúng**, không chỉ bằng dấu phê duyệt trên màn hình.

## 19. Checklist dành cho người thực hiện role review

- [ ] Mỗi role có mục đích nghiệp vụ, owner, scope và version rõ ràng.
- [ ] Danh sách permission trực tiếp **và kế thừa** đã được đối chiếu với nhu cầu.
- [ ] Binding từ direct, group/IdP, service account và ủy quyền có nguồn gốc rõ.
- [ ] Người review được phân quyền đúng tenant và không tự duyệt quyền nhạy cảm trái SoD.
- [ ] Role nhạy cảm, role global, quyền export/approve/manage-policy được đánh giá theo rủi ro.
- [ ] Các xung đột SoD và quyền tới resource của người khác được đánh giá đúng.
- [ ] Bản snapshot và revision phản ánh tập quyền người duyệt đã xem.
- [ ] Mỗi binding có quyết định **retain/revoke/modify/investigate** và bằng chứng.
- [ ] Quyết định thu hồi đã được thực thi tại **nguồn có thẩm quyền**.
- [ ] Quyền hiệu lực sau thay đổi, token/cache và đường API/job được xác minh.
- [ ] Tài khoản không owner, kết quả review quá hạn hoặc remediation thất bại có escalation.
- [ ] Audit phân biệt quyết định review, thay đổi quyền và kết quả thực thi.
- [ ] Những quyền theo tenant/object/field/context vẫn được enforcement tại server.

## 20. Ghi nhớ

**Role review là hoạt động kiểm tra lại cả role được định nghĩa lẫn việc role được gán có còn cần thiết và đúng phạm vi hay không.** Review tốt phải xuất phát từ nhiệm vụ nghiệp vụ, so sánh quyền hiệu lực với nguyên tắc ít đặc quyền nhất, kiểm tra kế thừa và xung đột nhiệm vụ, xác định owner/reviewer, lưu bằng chứng phê duyệt và **xác minh việc giảm/thu hồi quyền đã thực sự có hiệu lực**. Trong hệ thống đa tenant, review phải giữ ranh giới tenant, nhưng không thay thế kiểm tra authorization của từng request: PEP vẫn phải đánh giá **chủ thể – action – resource – context** tại server và chỉ thực thi khi có quyết định `PERMIT` cuối cùng hợp lệ.
