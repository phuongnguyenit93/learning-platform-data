# Relationship-based access: phân quyền dựa trên quan hệ (ReBAC)

Trong một hệ thống quản lý tài liệu, Lan là chủ sở hữu tài liệu `doc-42`, Minh là thành viên nhóm `reviewers` đã được chia sẻ tài liệu, còn Hoa được phép xem tài liệu vì thuộc dự án chứa thư mục cha. Ba người cùng có quyền đọc nhưng **nguồn quyền không giống nhau**. Chỉ dùng role `viewer` ở cấp tenant rất khó biểu diễn sự khác biệt giữa “được chia sẻ chính tài liệu này”, “là thành viên nhóm được cấp quyền” và “kế thừa quyền qua thư mục”.

**Relationship-Based Access Control (ReBAC)** đánh giá quyền dựa trên **quan hệ giữa chủ thể và tài nguyên**, hoặc qua các thực thể trung gian như nhóm, dự án, thư mục và tổ chức. Thay vì chỉ hỏi “Lan có role `editor` không?”, hệ thống còn hỏi “Lan là `owner` của tài liệu này?”, “Minh thuộc nhóm có quan hệ `viewer` với tài liệu?”, hoặc “Hoa có quyền `view` trên thư mục cha của tài liệu?”.

Bài thuộc chương **Relationship-based** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Người học sẽ kết hợp ReBAC với mô hình **subject – action – resource – context**, RBAC, ABAC, quyền trên từng object, ranh giới tenant, thực thi ở server, quản lý chính sách, kiểm toán và kiểm thử các lỗ hổng truy cập.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt ReBAC, RBAC, ABAC và ACL; xác định khi nào quan hệ chủ thể–đối tượng là thành phần trọng tâm của quyết định cấp quyền.
- Biểu diễn quan hệ dưới dạng **đồ thị** hoặc **tuple `object#relation@subject`**, bao gồm membership của nhóm và quan hệ cha–con.
- Phân biệt **direct relationship**, **derived/inherited relationship**, **subject set (userset)** và **permission được suy từ quan hệ**.
- Thiết kế quy tắc hợp, giao và loại trừ quan hệ mà không vô tình mở quyền xuyên tenant hoặc vượt điều kiện ABAC.
- Phân quyền action như `document:read`, `document:update`, `document:share`, `role:assign` bằng cách phối hợp graph relation và chính sách nghiệp vụ.
- Mô hình hóa lưu trữ và truy vấn quan hệ bằng SQL; hiểu cách dùng authorization service/graph engine và giới hạn của từng cách.
- Xử lý grant/revoke, chia sẻ qua nhóm, inheritance, tính nhất quán của kết quả, cache, vòng lặp đồ thị và truy vấn collection.
- Xây PEP ở server chống BOLA/IDOR, confused deputy, TOCTOU, truy cập chéo tenant và cấp quyền không được ủy quyền.
- Thiết kế audit, kiểm thử regression và checklist vận hành ReBAC.

## 2. ReBAC trả lời câu hỏi gì?

RBAC thường hỏi: **“Principal này được gán role nào?”** ABAC hỏi: **“Các thuộc tính chủ thể, tài nguyên, hành động và ngữ cảnh có thỏa policy không?”** ReBAC tập trung vào: **“Giữa principal và tài nguyên có quan hệ nào, trực tiếp hay suy ra qua các quan hệ khác?”**

Ví dụ:

| Chủ thể | Tài nguyên | Quan hệ thực tế | Hệ quả theo policy minh họa |
| --- | --- | --- | --- |
| Lan | `doc-42` | `owner` | Có thể đọc và sửa nếu state/tenant phù hợp |
| Minh | `doc-42` | Thành viên `team-reviewers`; team được `viewer` | Được đọc qua nhóm |
| Hoa | `folder-F7` | Có quan hệ `viewer` với folder cha | Có thể đọc tài liệu con nếu policy cho inheritance |
| An | `tenant-A` | `tenant_admin` | Có thể quản trị membership, **không mặc định đọc mọi tài liệu private** |
| Bình | `doc-42` | Không có quan hệ đủ điều kiện | Không có cơ sở để Permit |

**Quan hệ không tự sinh ra quyền.** Việc tồn tại `document:D42#parent@folder:F7` chỉ cho biết D42 thuộc folder F7. Nó **không chứng minh** rằng viewer của folder tự động xem mọi document bên trong, trừ khi **policy định nghĩa cách suy quyền qua cạnh parent**.

### ReBAC không thay authentication

Authentication xác minh danh tính actor, chẳng hạn session/token tương ứng với `account-17`. Server sau đó resolve tenant principal `tp-A-17`. ReBAC dùng **principal đáng tin đã xác định** để truy vấn quan hệ trong graph. Không được nhận `principalId` từ body rồi tin rằng đó là actor đang đăng nhập.

### ReBAC không thay action authorization

Principal có quan hệ `viewer` với một object có thể được phép `document:read` nhưng không được `document:share` hay `document:delete`. Hệ thống vẫn cần ánh xạ rõ **action → permission/relation rule**.

## 3. Các thành phần cơ bản của mô hình quan hệ

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Subject/principal** | Danh tính thực hiện request | `principal:tp-A-17` |
| **Object/resource** | Tài nguyên được bảo vệ | `document:doc-A-42` |
| **Relation** | Loại quan hệ có tên | `owner`, `viewer`, `member`, `parent` |
| **Relationship tuple** | Một sự kiện về quan hệ trực tiếp | `document:doc-A-42#owner@principal:tp-A-17` |
| **Userset / subject set** | Tập principal xác định qua một quan hệ | Mọi `member` của `team:reviewers-A` |
| **Derived permission** | Tập subject được suy qua các quan hệ | `can_view = owner ∪ viewer` |
| **Relation rewrite** | Quy tắc kết hợp/đi qua các quan hệ | Viewer trực tiếp hoặc viewer của folder cha |
| **Caveat/condition** | Điều kiện thêm được kiểm theo context nếu hệ thống hỗ trợ | Grant chỉ hiệu lực tới thời điểm X |
| **Authorization decision** | Kết quả áp policy lên subject/action/object/context | Permit hoặc Deny theo hợp đồng |

Trong bài, cú pháp `object#relation@subject` là **ký pháp mô tả kiểu Zanzibar-like**. Nó giúp minh họa nhưng không có nghĩa mọi hệ thống hay thư viện sử dụng chính xác cùng format, loại đối tượng hoặc cách diễn giải.

### Ví dụ tuple trực tiếp

```text
document:doc-A-42#owner@principal:tp-A-17
document:doc-A-42#viewer@principal:tp-A-24
team:reviewers-A#member@principal:tp-A-31
```

Diễn giải:

- Principal `tp-A-17` là owner của `doc-A-42`.
- Principal `tp-A-24` được gán quan hệ viewer trực tiếp.
- Principal `tp-A-31` là member của nhóm reviewers-A.

Nếu có thêm:

```text
document:doc-A-42#viewer@team:reviewers-A#member
```

thì người có `team:reviewers-A#member` có thể trở thành viewer của doc-A-42 **theo schema/policy cho phép subject set**. Đây không phải việc gán một user mới vào doc; đó là **tham chiếu đến tập thành viên nhóm**, nên thay đổi membership nhóm có thể làm thay đổi quyền trên nhiều tài liệu cùng lúc.

## 4. Trực quan hóa đồ thị quan hệ

```mermaid
flowchart LR
    LAN["Principal Lan"] -->|"owner"| DOC["Document D42"]
    MINH["Principal Minh"] -->|"member"| TEAM["Team reviewers-A"]
    TEAM -->|"viewer userset"| DOC
    HOA["Principal Hoa"] -->|"viewer"| FOLDER["Folder F7"]
    DOC -->|"parent"| FOLDER
    FOLDER -->|"parent"| PROJECT["Project A1"]
    PROJECT -->|"belongs to"| TENANT["Tenant A"]
```

Các đường suy quyền khác nhau:

1. Lan → `owner` → Document: quan hệ trực tiếp.
2. Minh → `member` → Team → `viewer` → Document: quan hệ thông qua nhóm.
3. Hoa → `viewer` → Folder ← `parent` ← Document: **chỉ suy ra quyền xem Document nếu policy cho phép inheritance qua parent**.

Các cạnh này **có hướng và có tên**. Không được coi mọi cạnh là “quan hệ xã hội gần nhau” rồi Permit tùy ý. Ví dụ “Lan là creator” không tự đồng nghĩa “Lan là owner hiện tại”, hay “An là member của tenant” không tự đồng nghĩa “An được xem mọi dữ liệu mật”.

### Quan hệ có thể chứa resource khác principal

Một object có thể liên quan tới:

- Một **principal** trực tiếp.
- Một **team/group** và tập member.
- Một **project** được gán cho folder.
- Một **parent folder** làm nguồn kế thừa.
- Một **tenant** xác định ranh giới tổ chức.
- Một **resource owner** hoặc **reviewer**.

Đây là lý do ReBAC thường được triển khai theo graph hoặc relationship tuples thay vì chỉ lưu danh sách vai trò dạng chuỗi ở JWT.

## 5. Cách suy quyền từ quan hệ

Một policy tối thiểu cho tài liệu:

```text
document.can_view =
    document.owner
    UNION document.viewer

document.can_edit =
    document.owner
    UNION document.editor

document.can_share =
    document.owner
    (chỉ khi policy cho phép owner chia sẻ)
```

Phép **UNION** trả tập principal thuộc ít nhất một quan hệ. Có thể thêm inheritance:

```text
document.can_view =
    document.owner
    UNION document.viewer
    UNION document.parent_folder.can_view
```

Đây là **policy minh họa**, không mặc định phù hợp với tài liệu `RESTRICTED` hoặc folder private không cho kế thừa. Khi triển khai, phải quy định rõ viewer của parent có thực sự được xem child không.

### Phép giao (intersection)

Một user có thể được xem tài liệu khi **được cấp quan hệ viewer** và **là thành viên active của tenant**:

```text
document.can_view =
    (document.owner UNION document.viewer UNION inherited_viewers)
    INTERSECT active_members_of_document_tenant
```

Đây là điểm quan trọng cho SaaS nhiều tenant: một tuple viewer bị cấu hình sai không được làm membership tenant trở nên tùy chọn. Nếu sản phẩm có chia sẻ external/cross-tenant được phép, cần **quan hệ, phạm vi và policy tường minh riêng** thay vì bỏ hoàn toàn điều kiện tenant.

### Phép loại trừ (exclusion)

Ví dụ `can_view` loại những principal bị tạm khóa truy cập:

```text
document.can_view =
    allowed_readers
    EXCEPT blocked_readers
```

Không phải mọi engine ReBAC hỗ trợ **negative relation/deny** theo cách giống nhau. Quy tắc deny, rule kết hợp và precedence phải được định nghĩa trong schema/authorization service. Đừng tự đưa một cặp `#blocked` vào graph rồi giả định engine sẽ tự trừ nó khỏi `viewer`.

### Quyền theo action không nhất thiết một–một với relation

```text
document:read       -> check document.can_view
document:update     -> check document.can_edit
document:share      -> check document.can_share
document:approve    -> check document.can_approve
document:export     -> check document.can_export
```

Tên `can_view`, `can_edit`… là **permission logic** được tính từ relation. Action là thao tác nghiệp vụ mà PEP yêu cầu đánh giá. Một user có `can_view` không được mặc định có `can_export`, vì export có thể ảnh hưởng nhiều object và dữ liệu nhạy cảm.

## 6. So sánh ReBAC với RBAC, ABAC và ACL

| Mô hình | Cách đặt trọng tâm | Ví dụ | Điểm cần bổ sung |
| --- | --- | --- | --- |
| **RBAC** | Principal được gán role chứa permission | Lan là `editor` | Role không tự xác định object nào của Lan được sửa |
| **ABAC** | Điều kiện trên thuộc tính subject/action/resource/context | `state=DRAFT` và `clearance>=classification` | Quan hệ nhóm/cha–con có thể cần truy vấn phức tạp |
| **ACL** | Danh sách grant gắn với một object | D42 có viewer Minh | ACL trực tiếp khó thể hiện nhóm/lồng cấp nếu không mở rộng |
| **ReBAC** | Quan hệ trực tiếp và suy diễn giữa các đối tượng | Minh là member team được chia sẻ D42 | Cần schema quan hệ, graph evaluation, consistency và tenant boundary |

Không phải bốn mô hình loại trừ nhau. Nhiều hệ thống thực tế:

```text
RBAC: actor có permission document:read?
ReBAC: actor có quan hệ owner/viewer/member với doc?
ABAC: doc thuộc tenant nào, classification/state gì?
Context: session đang valid, cần MFA hoặc risk policy không?

Final Permit = thỏa tất cả các điều kiện bắt buộc.
```

### ACL và ReBAC có quan hệ thế nào?

ACL trên object là một **trường hợp gần ReBAC** nếu ta xem entry ACL là quan hệ giữa principal và object. ReBAC trở nên rõ nét khi quyền có thể **được suy qua nhiều quan hệ**: group membership, folder parent, organization membership hoặc phân cấp dự án. Không có lý do bắt buộc phải chuyển một ứng dụng ACL đơn giản sang graph engine nếu không có nhu cầu kế thừa hoặc quan hệ động phức tạp.

### Khi nào nên dùng ReBAC?

Phù hợp khi hệ thống có:

- Chia sẻ tài liệu đến **user/team** và thu hồi theo membership.
- Hierarchy tổ chức/dự án/thư mục với quyền kế thừa.
- Mô hình cộng tác với **owner, editor, viewer, commenter, reviewer** trên từng object.
- Nhiều quan hệ dẫn tới quyền trên cùng tài nguyên.
- Nhu cầu hỏi “**tại sao user có quyền?**” hoặc “**object nào user có thể xem?**”.
- Quyền thay đổi thường xuyên theo nhóm, project, relationships.

Nếu policy chỉ là “mọi viewer trong tenant đọc mọi bài public”, RBAC + ABAC có thể đơn giản hơn. Chọn mô hình theo tính phức tạp nghiệp vụ, không theo độ mới của công nghệ.

## 7. Thiết kế tên relation và permission có nghĩa ổn định

Trong graph, quan hệ quá chung như `related` hoặc `member` không có scope dễ gây nhầm:

| Object type | Direct relation | Ý nghĩa |
| --- | --- | --- |
| `tenant` | `member` | Principal là thành viên tenant này |
| `team` | `member` | Principal tham gia nhóm này |
| `project` | `viewer`, `editor` | Có thể xem/chỉnh sửa project theo policy |
| `folder` | `parent`, `viewer` | Folder có parent và viewer trực tiếp |
| `document` | `parent`, `owner`, `viewer`, `editor` | Quan hệ sở hữu/được chia sẻ/chỉnh sửa |
| `invoice` | `creator`, `approver` | Các vai trò đối với giao dịch cụ thể |

**Quan hệ và permission nên được tách về ngữ nghĩa:** `owner` là một fact về resource; `can_delete` là một quyết định có thể yêu cầu owner, retention, state và tenant. Không phải mọi owner được xóa tài liệu có legal hold.

### Phân biệt `creator` và `owner`

`created_by` thường là nguồn gốc bản ghi; `owner` là người chịu trách nhiệm hiện hành. Chuyển quyền sở hữu có thể thay đổi `owner` nhưng không được viết lại `created_by`. Nếu policy suy `can_edit` từ `creator`, user cũ có thể tiếp tục sửa sau khi chuyển owner trái ý định.

### Tên relation có scope rõ ràng

Một tuple `team:T9#member@principal:tp-A-17` cần bảo đảm T9 thuộc A và tp-A-17 là principal trong A. **Tên object giống nhau giữa tenant** không được làm trùng namespace; có thể dùng ID toàn cục hoặc định danh canonical ghép tenant. Hệ thống không thể chỉ tin một chuỗi do client gửi có tiền tố `tenant-A` mà bỏ kiểm nguồn DB.

## 8. Phân quyền theo tenant là biên trước khi duyệt graph

Một user có thể là owner tài liệu ở tenant A và member của một group ở tenant B. Không thể dùng quan hệ này để hợp quyền xuyên tenant nếu không có chính sách chia sẻ ngoài tenant.

```text
Request:
  actor = account-17
  tenant = tenant-B
  action = document:read
  resource = doc-B-9

Server resolve:
  tenantPrincipal = tp-B-17 (viewer tại B)

Không được thay tp-B-17 bằng tp-A-17
chỉ vì account-17 là owner ở tenant A.
```

### Ba ranh giới quan trọng

1. **Identity:** xác thực actor từ token/session/mTLS; ánh xạ issuer–subject vào principal đáng tin.
2. **Tenant membership:** chỉ sử dụng principal và group membership hợp lệ trong tenant đích, trừ mô hình external sharing đã được duyệt riêng.
3. **Object graph:** mọi cạnh được duyệt phải thuộc phạm vi được phép, không nhảy sang graph tenant khác bằng ID do client điều khiển.

### Chia sẻ cross-tenant có được không?

Có thể, nhưng cần **thiết kế thành tính năng**. Ví dụ external guest invite tạo một guest principal/relationship có scope document cụ thể, expiry, approval và audit. Đừng cho rằng vì có relation `viewer` trỏ sang principal tenant B nên mặc nhiên bỏ mọi hàng rào tenant. Policy phải phân biệt **member cùng tenant** với **external guest có quyền riêng** và giới hạn các action được phép.

## 9. Chia sẻ qua nhóm: một grant, nhiều principal

Giả sử `team:reviewers-A` có 10 thành viên, được chia sẻ 100 tài liệu. Nếu cấp viewer trực tiếp từng user–document, có thể cần 1.000 tuple. Dùng userset:

```text
team:reviewers-A#member@principal:tp-A-24
team:reviewers-A#member@principal:tp-A-31
...

document:D1#viewer@team:reviewers-A#member
document:D2#viewer@team:reviewers-A#member
...
```

Khi thêm một member vào team, người đó có thể được quyền xem nhiều tài liệu **theo tất cả quan hệ userset còn hiệu lực**. Khi thu hồi membership, quyền qua team cần biến mất theo **cam kết nhất quán và thu hồi** của authorization service.

### Bên cấp grant phải có quyền chia sẻ

Một attacker không được tự thêm:

```text
document:secret#viewer@team:my-team#member
```

Trước khi ghi tuple, server phải xác thực actor, kiểm `document:share` hoặc `permission:grant` trên **đúng document**, xác minh target team, tenant, grantable relation và policy. **Graph writer là bề mặt tấn công đặc quyền cao.** Nếu ai cũng ghi tuple thì policy dù đúng vẫn có thể bị vô hiệu hóa.

### Group membership cũng là hành động có quyền

Nếu quyền nhóm truyền đến hàng nghìn tài liệu, `team:add_member` có thể tương đương cấp một lượng quyền lớn. Cần phân quyền quản trị team, SoD, audit và đánh giá tác động trước khi thêm/sửa nhóm có đặc quyền cao.

## 10. Quan hệ cha–con và thừa kế quyền

Một mô hình:

```text
tenant:A
  project:P1
    folder:F7
      document:D42
```

Các tuple mô tả hierarchy:

```text
project:P1#tenant@tenant:A
folder:F7#parent@project:P1
document:D42#parent@folder:F7
```

**Chỉ có quan hệ parent chưa phải là quyền.** Phải quyết định những relation nào được truyền xuống:

| Quyền tại parent | Có kế thừa xuống child không? | Câu hỏi nghiệp vụ |
| --- | --- | --- |
| `can_view` | Có thể có | Viewer của folder được xem toàn bộ tài liệu con? |
| `can_edit` | Có thể giới hạn | Editor của project được sửa tài liệu private của user khác? |
| `can_share` | Thường nên tách | Người xem folder có được cấp quyền cho người khác? |
| `can_delete` | Thường cần kiểm state/retention | Owner của folder có được xóa tài liệu bị legal hold? |
| `can_manage_acl` | Quyền nhạy cảm riêng | Admin project có quyền đổi chia sẻ từng child? |

### Quy tắc suy diễn minh họa

```text
document.can_view =
    document.owner
    UNION document.direct_viewer
    UNION parent_folder.can_view

document.can_edit =
    document.owner
    UNION document.direct_editor

document.can_share =
    document.owner
    INTERSECT principals_with_share_permission
```

Thiết kế này cho thừa kế **view** nhưng không tự thừa kế **edit/share**. Nếu tài liệu có `confidential=true`, ABAC còn có thể buộc classification và clearance trước khi Permit.

### Chuyển parent và thay đổi quyền hiệu lực

Di chuyển D42 từ F7 (project P1) sang F9 (project P2) có thể **làm thay đổi tập viewer ngay lập tức**. Vì thế `document:move` hoặc `folder:reparent` là action bảo mật cần kiểm:

1. Ai có quyền di chuyển object?
2. Parent mới và cũ có thuộc tenant hợp lệ?
3. Di chuyển có làm lộ dữ liệu cho viewer của parent mới?
4. Có cần approval, nhãn phân loại hoặc thay ACL kế thừa?
5. Cần vô hiệu hóa cache và audit ảnh hưởng ra sao?

Không cho client sửa `parent_id` trong `document:update_content` thông thường rồi đổi quyền ngoài ý định.

## 11. Relation rewrites: hợp, giao, trừ và đi theo cạnh

Một schema quan hệ có thể diễn tả:

```text
owner        = direct owner of document
viewer       = direct viewer of document
team_viewer  = member of a team explicitly granted document viewer
inherited    = can_view of parent folder

candidate_viewers =
    owner UNION viewer UNION team_viewer UNION inherited

can_view =
    candidate_viewers
    INTERSECT allowed_tenant_members
    EXCEPT explicitly_blocked_principals
```

Đây là **DSL giải thích ý tưởng, không phải cú pháp của một engine cụ thể**.

### Tuple-to-userset traversal

Nếu D42 có parent F7, policy có thể “đi theo” relation `parent` đến F7 rồi lấy userset `can_view` của F7. Trong các công cụ theo kiểu Zanzibar, cơ chế suy qua quan hệ đôi khi được gọi là **tuple-to-userset** hoặc rewrite từ relation đến permission; chi tiết cú pháp và hỗ trợ phụ thuộc engine.

### Chống suy quyền ngoài ý định

Quan hệ `viewer` của project không nên tự động trở thành `can_share` của document. Nếu định nghĩa policy:

```text
can_share = parent->can_view
```

thì mọi viewer project có thể chia sẻ mọi tài liệu con. Đó là một thay đổi tăng quyền, cần security review. **Mỗi permission logic phải được kiểm tra tác động của từng relation rewrite**.

### Trường hợp condition/caveat

Một grant có thể có điều kiện:

```text
document:D42#viewer@principal:tp-A-24
  expires_at = 2026-12-31T00:00:00Z
```

Nếu engine hỗ trợ caveat theo thời gian, thời điểm phải đến từ nguồn tin cậy và được đánh giá lại khi grant hết hạn. Nếu không, server/tuple store phải tự quản lý validity. Không giả định hệ thống graph tự hiểu cột `expires_at` nếu schema/engine không khai báo.

## 12. Mô hình dữ liệu SQL cho quan hệ

Một hệ thống nhỏ có thể lưu quan hệ trong PostgreSQL thay vì dùng graph authorization engine chuyên dụng. Thiết kế minh họa:

```sql
CREATE TABLE tenant_principals (
    tenant_id UUID NOT NULL,
    principal_id UUID NOT NULL,
    account_id UUID NOT NULL,
    status TEXT NOT NULL CHECK
      (status IN ('ACTIVE', 'SUSPENDED', 'REVOKED')),
    PRIMARY KEY (tenant_id, principal_id)
);

CREATE TABLE resources (
    tenant_id UUID NOT NULL,
    id UUID NOT NULL,
    type TEXT NOT NULL CHECK (type IN ('PROJECT', 'FOLDER', 'DOCUMENT')),
    parent_id UUID,
    owner_principal_id UUID,
    state TEXT NOT NULL,
    classification_rank SMALLINT NOT NULL CHECK
      (classification_rank BETWEEN 0 AND 3),
    version BIGINT NOT NULL DEFAULT 1,
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, parent_id)
      REFERENCES resources (tenant_id, id),
    FOREIGN KEY (tenant_id, owner_principal_id)
      REFERENCES tenant_principals (tenant_id, principal_id)
);

CREATE TABLE teams (
    tenant_id UUID NOT NULL,
    id UUID NOT NULL,
    name TEXT NOT NULL,
    PRIMARY KEY (tenant_id, id)
);

CREATE TABLE team_memberships (
    tenant_id UUID NOT NULL,
    team_id UUID NOT NULL,
    principal_id UUID NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('ACTIVE', 'REVOKED')),
    PRIMARY KEY (tenant_id, team_id, principal_id),
    FOREIGN KEY (tenant_id, team_id)
      REFERENCES teams (tenant_id, id),
    FOREIGN KEY (tenant_id, principal_id)
      REFERENCES tenant_principals (tenant_id, principal_id)
);

CREATE TABLE relationship_grants (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    resource_id UUID NOT NULL,
    relation TEXT NOT NULL CHECK
      (relation IN ('viewer', 'editor', 'reviewer')),
    subject_kind TEXT NOT NULL CHECK
      (subject_kind IN ('PRINCIPAL', 'TEAM_MEMBERS')),
    subject_id UUID NOT NULL,
    status TEXT NOT NULL CHECK
      (status IN ('ACTIVE', 'REVOKED')),
    valid_until TIMESTAMPTZ,
    granted_by_principal_id UUID NOT NULL,
    FOREIGN KEY (tenant_id, resource_id)
      REFERENCES resources (tenant_id, id),
    FOREIGN KEY (tenant_id, granted_by_principal_id)
      REFERENCES tenant_principals (tenant_id, principal_id),
    UNIQUE (tenant_id, resource_id, relation, subject_kind, subject_id)
);
```

**Cảnh báo về schema giáo dục:**

- `relationship_grants.subject_id` là polymorphic: khi `subject_kind='PRINCIPAL'` nó chỉ principal; khi `TEAM_MEMBERS` nó chỉ team. SQL hiện tại **chưa có foreign key phân loại cho subject_id**, cần service validation, trigger hoặc tách bảng grant để bảo đảm không trỏ subject giả/khác tenant.
- Chưa mô hình hóa tenant table, role assignment, ownership history, grant approval, indexes, soft delete, source-of-truth và audit/outbox đầy đủ.
- `parent_id` composite foreign key chống trỏ cross-tenant, nhưng **không tự chống chu trình parent**, sai kiểu parent hoặc di chuyển trái quyền.
- Quan hệ `owner` ở đây được lưu trong `resources.owner_principal_id`; có thể chuyển sang tuple store thống nhất nếu có semantics và transaction phù hợp.
- `UNIQUE` đảm bảo một bản ghi hiện hành cho mỗi quan hệ, còn lịch sử grant/revoke cần bảng event bất biến.

Mục đích là làm rõ cách chuẩn hóa quan hệ và tenant binding, **không phải khuyến nghị copy nguyên schema vào production**.

## 13. Truy vấn direct grant và grant qua team

Đầu vào `:tenant_id`, `:principal_id` và `:resource_id` phải được lấy sau authentication/tenant-principal resolution. Một truy vấn kiểm grant `viewer` hoặc `editor` trực tiếp, hoặc qua team:

```sql
SELECT EXISTS (
  SELECT 1
  FROM relationship_grants AS g
  JOIN resources AS r
    ON r.tenant_id = g.tenant_id
   AND r.id = g.resource_id
  JOIN tenant_principals AS tp
    ON tp.tenant_id = g.tenant_id
   AND tp.principal_id = :principal_id
   AND tp.status = 'ACTIVE'
  WHERE g.tenant_id = :tenant_id
    AND g.resource_id = :resource_id
    AND g.status = 'ACTIVE'
    AND g.relation IN ('viewer', 'editor')
    AND (g.valid_until IS NULL OR g.valid_until > CURRENT_TIMESTAMP)
    AND (
      (g.subject_kind = 'PRINCIPAL' AND g.subject_id = tp.principal_id)
      OR (
        g.subject_kind = 'TEAM_MEMBERS'
        AND EXISTS (
          SELECT 1
          FROM team_memberships AS tm
          WHERE tm.tenant_id = g.tenant_id
            AND tm.team_id = g.subject_id
            AND tm.principal_id = tp.principal_id
            AND tm.status = 'ACTIVE'
        )
      )
    )
) AS has_direct_or_team_read_grant;
```

Truy vấn này **chỉ kiểm một thành phần** của quyết định. Nó không xét owner, inheritance, permission `document:read` theo RBAC, classification, project scope, legal hold hoặc deny rule. Đừng dùng kết quả Boolean này làm Permit cuối khi policy yêu cầu các điều kiện khác.

### Khi nào cần index?

Quan hệ thường được tra theo:

- `(tenant_id, resource_id, relation, status)` để tìm grant của object.
- `(tenant_id, subject_kind, subject_id)` để tìm object được chia sẻ cho một principal/team.
- `(tenant_id, team_id, principal_id, status)` để kiểm membership.
- `(tenant_id, parent_id)` để duyệt folder/project child.

Index cần phù hợp phân bố dữ liệu và query plan thực tế, tránh tạo quá nhiều index làm tăng chi phí ghi grant và revoke.

## 14. Duyệt quan hệ thừa kế bằng recursive CTE

Nếu folder/viewer được kế thừa xuống document, hệ thống cần đi từ document tới các parent hợp lệ **theo đúng tenant**. PostgreSQL hỗ trợ recursive CTE:

```sql
WITH RECURSIVE ancestors AS (
  SELECT
      r.tenant_id, r.id, r.parent_id,
      0 AS depth,
      ARRAY[r.id] AS path
  FROM resources AS r
  WHERE r.tenant_id = :tenant_id
    AND r.id = :document_id

  UNION ALL

  SELECT
      p.tenant_id, p.id, p.parent_id,
      a.depth + 1,
      a.path || p.id
  FROM ancestors AS a
  JOIN resources AS p
    ON p.tenant_id = a.tenant_id
   AND p.id = a.parent_id
  WHERE a.depth < :max_depth
    AND NOT (p.id = ANY(a.path))
)
SELECT tenant_id, id, depth
FROM ancestors
ORDER BY depth;
```

**Ví dụ truy vấn chỉ liệt kê ancestor**, không quyết định quyền. Muốn cho viewer của folder kế thừa xuống document, phải áp dụng policy trên **các ancestor được phép kế thừa**, rồi giao với membership/clearance/deny và permission action. Không phải mọi `parent` đều cho kế thừa, và không được dùng mọi ancestor làm “bằng chứng quyền” khi policy chỉ cho một số loại quan hệ.

### Giới hạn số bước và vòng lặp

`path` và `NOT (p.id = ANY(a.path))` chống duyệt lặp một ID trong đường hiện tại; `:max_depth` giới hạn tài nguyên. Tuy nhiên, **không được coi cơ chế chặn vòng lặp ở query là đã ngăn đồ thị hỏng**. Nên kiểm cycle và kiểu parent ngay lúc ghi/reparent; nếu đồ thị vượt depth budget mà quyền không thể xác định chắc chắn, trả trạng thái không đủ dữ liệu/fail closed thay vì giả định Permit.

Một hệ thống graph quan hệ tổng quát có thể có nhiều cạnh, không chỉ một `parent_id`. Khi dùng graph engine chuyên dụng, cần quản lý depth/complexity limits, cycle detection, query budget và kiểm soát cả relation rewrite.

## 15. Lược đồ ReBAC kiểu Zanzibar-like

Để xem cách định nghĩa permission, ta có thể dùng một **pseudo schema** (không phải syntax thực của một sản phẩm):

```text
type tenant
  relation active_member: principal

type team
  relation tenant: tenant
  relation member: principal

type project
  relation tenant: tenant
  relation viewer: principal | team#member
  permission eligible_view = viewer

type folder
  relation parent: project | folder
  relation viewer: principal | team#member
  permission eligible_view = viewer OR parent.eligible_view

type document
  relation parent: folder
  relation owner: principal
  relation viewer: principal | team#member
  relation editor: principal | team#member
  permission eligible_view = owner OR viewer OR editor OR parent.eligible_view
  permission eligible_edit = owner OR editor
```

**Giới hạn:** đây là cách viết giúp hiểu tư duy userset và traversal, không phải OpenFGA DSL, SpiceDB schema hay Google Zanzibar config hợp lệ. Production phải khai báo type restrictions, permission operators, parent typing, ngữ nghĩa membership, tổ hợp tenant, conditional relationships và đặc tính API đúng theo engine.

**Không được dùng riêng `eligible_view` làm Permit cuối**: cần giao với tenant membership active và các điều kiện ABAC/ACL bổ sung. Đặc biệt `parent.eligible_view` có thể chưa kiểm scope và classification của document con.

### Mapping sang action ở PEP

```text
document:read   -> check document.eligible_view + tenant/ABAC
document:update -> check document.eligible_edit + state/tenant/ABAC
document:share  -> check document.can_share + grantable relation
document:export -> check document.can_export + object collection/field policy
```

Việc có một graph permission tên `can_view` không nhất thiết có nghĩa mọi loại dữ liệu trả về trong `document:read` được phép. Field-level policy và nghĩa vụ redaction vẫn cần được thực thi.
## 16. Dùng relationship authorization service

Khi graph có nhiều loại object, relation phức tạp và số lượng tuple lớn, ứng dụng có thể dùng một authorization service chuyên quản lý quan hệ, chẳng hạn hệ thống có mô hình giống Zanzibar. Cách tách này có thể tập trung logic relation rewrite và cung cấp API như **Check**, **Expand**, **LookupResources/LookupSubjects** tùy sản phẩm và phiên bản.

| Khả năng | Câu hỏi ứng dụng cần trả lời | Lưu ý |
| --- | --- | --- |
| **Check** | `tp-A-17` có `can_view` trên `D42` không? | Chưa tự thay thế kiểm state/classification nếu policy đặt ở nơi khác |
| **Expand / explain** | Những quan hệ/tập principal nào dẫn tới quyền? | Không trả graph bí mật cho caller thiếu quyền |
| **Lookup resources** | Những document nào principal có `can_view`? | Cần tenant filter, business filter, pagination/consistency |
| **Lookup subjects** | Ai có `can_view` trên một document? | Là thao tác quản trị nhạy cảm; cần phân quyền riêng |
| **Write/delete relationships** | Tạo hoặc thu hồi grant viewer/team member | Phải kiểm người gọi có quyền thay đổi quan hệ |
| **Consistency token / revision** | Check dựa trên phiên bản graph nào? | Hợp đồng và tên gọi tùy engine; không giả định luôn nhất quán mạnh |

**Không phải mọi API hay engine đều cung cấp đủ các chức năng trên**. Khi chọn giải pháp, cần xác minh giới hạn về depth, caveat, userset, lookup pagination, consistency, capacity, tenant isolation, data residency và audit.

### Chỉ kiểm relation, chưa đủ dữ liệu nghiệp vụ

Một service graph có thể trả:

```json
{
  "resource": "document:doc-A-42",
  "permission": "can_view",
  "subject": "principal:tp-A-17",
  "allowed": true
}
```

Đây là **response minh họa**, không phải schema chuẩn. Nếu object bị `legal_hold`, `classification=RESTRICTED` hoặc membership tenant bị suspended, PEP/PDP cần kiểm thêm điều kiện mà graph chưa bao phủ. Một mô hình có thể đưa tenant membership vào graph; mô hình khác kiểm ở PIP. Điều cốt lõi là **quy tắc cuối cùng rõ ràng và nhất quán**.

### Graph revision không phải authorization vĩnh viễn

Nếu API trả consistency token để đọc một snapshot graph, token đó giúp điều khiển độ mới/quan hệ nhân quả theo contract. Nó không chứng minh object chưa bị chuyển tenant, user còn đăng nhập, ABAC vẫn hợp lệ hoặc permission chưa bị policy mới giới hạn. Đừng chuyển token đó cho client như một vé miễn kiểm quyền.

## 17. Cấp quan hệ là một hành động có phân quyền

Thao tác `document:share` không chỉ là thêm một hàng vào bảng grant. Nó tạo **đường đi mới trong graph**, có thể làm nhiều người được truy cập tài nguyên.

Ví dụ request:

```http
POST /api/tenants/tenant-A/documents/doc-A-42/shares
Authorization: Bearer <access-token-of-actor>
Content-Type: application/json

{
  "subjectType": "team",
  "subjectId": "reviewers-A",
  "relation": "viewer",
  "expiresAt": "2026-12-31T00:00:00Z"
}
```

Để thực hiện, server phải:

1. Xác thực actor, resolve tenant principal và kiểm tài khoản/membership active.
2. Load document `doc-A-42` từ nguồn tin cậy **theo tenant**, cùng state/classification/owner/version.
3. Kiểm actor có **`document:share` hoặc `permission:grant` trên đúng document**.
4. Kiểm actor được phép cấp relation `viewer` cho loại subject `team`, trong phạm vi và thời hạn yêu cầu.
5. Xác minh team thực sự tồn tại trong tenant A và không bị vô hiệu hóa.
6. Áp dụng ràng buộc dữ liệu nhạy cảm, external sharing, policy deny và separation of duties nếu cần.
7. Ghi thay đổi relation có điều kiện, audit, version/invalidation; bảo đảm không có race vượt quyền.
8. Cung cấp kết quả theo trạng thái commit thực tế, không trả `success` nếu graph write không thành công.

### Lỗ hổng “viewer tự thành admin”

Không an toàn:

```ts
// SAI: client yêu cầu bất kỳ relation nào và server ghi thẳng.
await graph.writeTuple({
  object: req.params.documentId,
  relation: req.body.relation,
  subject: req.body.subjectId
});
```

Caller có thể gửi `relation="owner"` hoặc `relation="can_manage_acl"` rồi tự nâng quyền, hoặc thêm group mình kiểm soát vào mọi tài liệu. **Grantable relation/subject type là một phần của chính sách, không phải input được tin mặc định.**

### Thay đổi team membership cũng cần đánh giá tác động

Người quản lý team có thể thêm thành viên vào `team:reviewers-A`, gián tiếp mở quyền tới hàng trăm document được chia sẻ cho team. Vì vậy, `team:add_member` cần policy theo scope, SoD, approval và audit phù hợp; **không thể xem quản lý nhóm là thao tác hồ sơ không liên quan security**.

## 18. TypeScript: kiểm quan hệ và ABAC tại PEP

Một ví dụ API đọc document:

```ts
type RelationDecision =
  | { kind: "ALLOWED"; revision?: string }
  | { kind: "DENIED" }
  | { kind: "INDETERMINATE"; reason: string };

async function readDocument(req: Request, res: Response) {
  const actor = await authentication.requireVerifiedActor(req);
  const tenantId = parseTenantId(req.params.tenantId);
  const documentId = parseDocumentId(req.params.documentId);

  const principal = await principals.findActiveTenantPrincipal({
    actorId: actor.id,
    tenantId
  });
  if (!principal) throw new ForbiddenError();

  // Nạp đúng object; không tin owner/state/tenant do body gửi.
  const resource = await documents.findOne({
    tenantId,
    documentId
  });
  if (!resource) throw new NotFoundError();

  // Kiểm action cấp function trước khi truy vấn quan hệ object.
  const hasAction = await permissions.hasCurrentAction({
    tenantId,
    principalId: principal.id,
    action: "document:read"
  });
  if (!hasAction) throw new ForbiddenError();

  let relationDecision: RelationDecision;
  try {
    const raw: unknown = await relationshipAuthz.check({
      subject: {
        type: "principal",
        id: principal.id,
        tenantId
      },
      resource: {
        type: "document",
        id: resource.id,
        tenantId: resource.tenantId
      },
      permission: "can_view"
    });
    relationDecision = parseVerifiedRelationDecision(raw);
  } catch (error) {
    await audit.recordDependencyError({
      actorId: actor.id,
      tenantId,
      action: "document:read",
      resourceId: documentId
    });
    throw new ServiceUnavailableError();
  }
  if (relationDecision.kind === "INDETERMINATE") {
    throw new ServiceUnavailableError();
  }
  if (relationDecision.kind !== "ALLOWED") {
    throw new ForbiddenError();
  }

  // Giới hạn ABAC/resource không được bỏ qua dù graph trả Allow.
  const abacDecision = await policy.evaluate({
    subject: {
      principalId: principal.id,
      tenantId,
      clearance: principal.clearance
    },
    action: "document:read",
    resource: {
      id: resource.id,
      tenantId: resource.tenantId,
      classification: resource.classification,
      state: resource.state,
      version: resource.version
    },
    context: { requestId: req.id }
  });
  if (!isVerifiedPermit(abacDecision)) throw new ForbiddenError();

  const result = await documents.readAuthorizedProjection({
    tenantId,
    documentId,
    principalId: principal.id,
    expectedVersion: resource.version,
    // Repository phải bảo vệ freshness/scope theo contract.
  });
  if (!result) throw new ConflictError();
  return res.status(200).json(result);
}
```

**Đây là pseudocode TypeScript có kiểu để minh họa các trust boundary**, không phải thư viện sẵn có. `parseVerifiedRelationDecision` phải validate runtime response từ service tin cậy; một Boolean hoặc JSON giả do client đưa không phải decision. `readAuthorizedProjection` phải áp field-level policy và consistency mà hệ thống cam kết, không chỉ kiểm `version` trên object.

### Giới hạn cần ghi nhớ

- Hai lần kiểm `hasCurrentAction` và `relationshipAuthz.check` chưa bảo đảm chúng thấy cùng một snapshot quyền; cần xử lý consistency/revocation theo SLA.
- Graph authorization và ABAC có thể được hợp nhất trong một PDP nếu engine hỗ trợ; không bắt buộc luôn gọi hai dịch vụ riêng.
- Nếu owner/ACL, tenant membership hoặc trạng thái thay đổi giữa evaluation và dữ liệu trả về, ứng dụng cần cơ chế read snapshot/version fencing hoặc re-evaluation theo mức nhạy cảm.
- Nếu `readAuthorizedProjection` trả object có trường bí mật ngoài quyền, graph check đúng cũng không cứu được **field-level leakage**.
- Token/session vẫn phải được xác thực; **ALLOWED** của graph không tự chứng minh actor hiện tại là principal trong câu truy vấn.

## 19. TypeScript: ghi grant an toàn và kiểm soát đồng thời

Với hệ thống **quan hệ và resource cùng nằm trong một database transaction**, một workflow có thể là:

```ts
type ShareInput = {
  subjectKind: "PRINCIPAL" | "TEAM_MEMBERS";
  subjectId: string;
  relation: "viewer" | "editor";
  expiresAt: Date | null;
};

async function shareDocument(req: Request, res: Response) {
  const actor = await authentication.requireVerifiedActor(req);
  const tenantId = parseTenantId(req.params.tenantId);
  const documentId = parseDocumentId(req.params.documentId);
  const input: ShareInput = validateShareInput(req.body);

  const granted = await db.transaction(async tx => {
    const actorPrincipal = await tx.principals.findActiveForUpdate({
      tenantId, actorId: actor.id
    });
    if (!actorPrincipal) throw new ForbiddenError();

    const document = await tx.documents.findForUpdate({
      tenantId, documentId
    });
    if (!document) throw new NotFoundError();

    // Kiểm target thật và đúng tenant; không tin subjectKind đơn lẻ.
    const recipient = await tx.subjects.resolveValid({
      tenantId,
      kind: input.subjectKind,
      id: input.subjectId
    });
    if (!recipient) throw new NotFoundError();

    const allowed = await tx.authorization.canGrantRelation({
      actorPrincipal,
      resource: document,
      relation: input.relation,
      recipient,
      expiresAt: input.expiresAt,
      action: "document:share"
    });
    if (!allowed) throw new ForbiddenError();

    // Kiểm version/entitlement và SoD trong cùng miền nhất quán.
    await tx.authorization.assertGrantConstraints({
      actorPrincipal, document, recipient, input
    });

    const result = await tx.relationshipGrants.upsertActive({
      tenantId,
      resourceId: document.id,
      subjectKind: input.subjectKind,
      subjectId: recipient.id,
      relation: input.relation,
      validUntil: input.expiresAt,
      grantedByPrincipalId: actorPrincipal.id
    });

    await tx.entitlements.bumpVersion({
      tenantId, resourceId: document.id
    });
    await tx.audit.insert({
      type: "relationship_granted",
      tenantId, actorPrincipalId: actorPrincipal.id,
      resourceId: document.id,
      targetSubjectId: recipient.id,
      relation: input.relation
    });
    await tx.outbox.insert({
      type: "relationship_changed",
      tenantId, resourceId: document.id
    });
    return result;
  });

  return res.status(200).json({
    relation: granted.relation,
    state: granted.status
  });
}
```

Điều kiện của ví dụ: **`tx.authorization.canGrantRelation` phải dùng dữ liệu transaction phù hợp và bảo vệ các bất biến cạnh tranh**, không chỉ gọi một authorization service ở snapshot cũ rồi ghi sau khi quyền cấp đã bị thu hồi. Nếu dùng service ReBAC **ngoài database**, transaction DB không bao trùm graph write: cần một protocol có consistency token, event/outbox, trạng thái pending/active, retry và reconciliation bảo đảm không báo “đã cấp quyền” trước khi graph thực sự đồng bộ.

### Không lạm dụng idempotency

Nếu relation đã có, gọi grant lại có thể là no-op. Tuy nhiên:

- Không nên kéo dài `valid_until` ngoài quyền actor được cấp.
- Không được đổi viewer thành editor chỉ vì tuple viewer đã tồn tại.
- Mỗi lần thay scope, expiry hoặc relation cần kiểm quyền hiện hành.
- Race condition giữa grant và revoke cần thứ tự phiên bản hoặc transaction bảo vệ.

**Idempotent write không đồng nghĩa được bypass authorization.**

## 20. Thu hồi quan hệ và quyền hiệu lực

Một thao tác `document:unshare` có thể xóa/revoke tuple viewer. Nhưng quyền của user có thể đến từ **nhiều đường trong graph**:

```text
Minh:
  document:D42#viewer@principal:Minh
  team:reviewers#member@principal:Minh
  document:D42#viewer@team:reviewers#member
```

Thu hồi direct viewer của Minh vẫn không loại được quyền đọc **qua team**. Đây là đặc tính bình thường của phép hợp quan hệ, không phải lỗi tính toán. Nếu mục tiêu nghiệp vụ là “Minh tuyệt đối không được xem D42”, có thể cần:

- Thu hồi các grant/đường dẫn dẫn tới quyền theo policy.
- Chuyển membership hoặc policy scope khi thích hợp.
- Áp quy tắc **explicit deny** có precedence đã được thiết kế/kiểm thử.
- Giải thích trước thay đổi bằng effective-access provenance.

Không tự thêm một deny tuple nếu graph engine không hỗ trợ hoặc làm thay đổi semantics không dự đoán được.

### Hiệu lực thu hồi

```text
t1: Minh có can_view D42 qua team.
t2: Admin thu hồi membership team.
t3: Authorization service replica vẫn có snapshot cũ.
t4: Minh gọi GET /documents/D42.
```

Nếu SLA yêu cầu thu hồi tức thời, **eventual consistency** không được âm thầm coi là đủ. Cần cơ chế đọc đúng revision/consistency mode, invalidation cache, hoặc chặn kết quả stale; nếu chỉ cam kết thời gian hữu hạn, phải làm rõ và kiểm thử. Token còn hạn, session mở và job nền cũng có thể giữ quyền cũ nếu không đánh giá lại.

### Đừng chỉ xóa relation trong một lớp

Nếu ứng dụng duy trì graph store và bảng ACL local, phải xác định source of truth. Thu hồi ở một nơi nhưng service khác đọc bản sao cũ là đường rò quyền. Event/outbox và reconciler nên giám sát drift, không đổi trạng thái thành “revoked hoàn toàn” trước khi các điểm enforcement thiết yếu đáp ứng hợp đồng.

## 21. Collection filtering với ReBAC

Kiểm một document:

```text
Check(principal, "can_view", document:D42)
```

Nhưng endpoint `GET /documents` muốn biết **tất cả document được phép xuất hiện**:

```text
LookupResources(principal, permission="can_view", type="document")
```

Graph engine có thể cung cấp LookupResources hoặc API tương đương. Để phục vụ một collection trong sản phẩm:

1. Kiểm principal có quyền gọi action `document:list` trong tenant/project.
2. Giới hạn lookup hoặc lọc kết quả theo **tenant và scope đã xác thực**.
3. Kết hợp với business filters, resource classification/state và field-level policy.
4. Áp pagination, count và search theo **tập được phép**, không trên toàn DB trước rồi lọc qua graph.
5. Nếu graph lookup dùng revision cũ, xử lý revocation/consistency theo SLA.
6. Không trả raw graph/owner/group membership của object ngoài quyền.

### Lỗi post-filter sau LIMIT

```ts
// SAI: phân trang trước rồi mới check quan hệ từng dòng.
const page = await documents.findMany({
  where: { tenantId },
  take: 20
});
const visible = [];
for (const doc of page) {
  if (await rebac.canView(principal.id, doc.id)) visible.push(doc);
}
return { items: visible, totalCount: await documents.count({ tenantId }) };
```

`totalCount` sẽ làm lộ số tài liệu toàn tenant, còn trang có thể trống giả. Đúng hơn là dùng query predicate/authorized-ID set hoặc cơ chế lookup/stream an toàn, áp sort và limit trên **authorized set** khi có thể. Nếu không thể hỗ trợ totalCount chính xác mà không lộ dữ liệu, hãy không trả count.

### Quyền discover khác quyền read

Trong sản phẩm phức tạp, `can_discover` có thể cho biết một tài liệu tồn tại mà không cho xem nội dung; `can_view` cho phép đọc các field cụ thể; `can_export` yêu cầu scope đặc biệt. Mapping và response phải tách:

| Permission logic | Hành vi |
| --- | --- |
| `can_discover` | Xuất hiện trong list dưới field projection tối thiểu |
| `can_view` | Xem nội dung được phép theo classification/ACL |
| `can_download` | Tải file gốc/đính kèm nếu được cấp |
| `can_export` | Xuất tập dữ liệu với kiểm hàng, cột, đích xuất |

Có quan hệ viewer **không tự cấp** quyền export. Worker export cũng cần xác thực service principal, initiator và áp scope tại thời điểm tạo artifact.

## 22. Ngăn chu trình, graph explosion và tấn công chi phí truy vấn

Graph quyền có thể chứa nhiều cạnh nối nhóm lồng nhau:

```text
team:A#member@team:B#member
team:B#member@team:C#member
team:C#member@team:A#member
```

Nếu schema cho nested teams mà không kiểm cycle hoặc giới hạn duyệt, engine có thể chạy quá nhiều bước. Còn có trường hợp không có cycle nhưng một group được gán tới hàng trăm nghìn document, gây bùng nổ truy vấn LookupResources.

Biện pháp:

- **Validation khi ghi** quan hệ theo type restrictions, tenant và quy tắc không tạo cycle cho hierarchy cần acyclic.
- **Cycle detection/visited-set** ở evaluation; semantics với recursion phải được định nghĩa rõ.
- **Depth/branch/fan-out limits** và ngân sách truy vấn có giám sát.
- **Deadline** cho Check/Lookup; lỗi quá ngân sách phải fail closed, không tự cấp Allow.
- **Index và batching** phù hợp; tránh N+1 Check trên từng item nếu có lookup/predicate chuẩn.
- **Rate limit, quotas và abuse detection** cho API grant/lookup, đặc biệt với caller có thể chọn resource lớn.
- **Dọn tuple vô hiệu** và quản lý expiry để graph không phình vô hạn.

### Cẩn thận khi áp giới hạn

Nếu dừng duyệt tại depth 10 và chưa tìm được đường quyền, hệ thống có thể **từ chối nhầm** một user được cấp quyền qua đường hợp lệ dài hơn. Đó là đánh đổi về tính khả dụng. Không được biến “hết budget” thành `PERMIT` hoặc khẳng định đã đánh giá đầy đủ. Trả `INDETERMINATE`/lỗi hợp đồng và có metrics, tối ưu schema nếu cần.

## 23. Consistency, cache và TOCTOU trong ReBAC

Các nguồn dữ liệu thường thay đổi độc lập:

```text
Role/membership: user bị khóa hoặc rời tenant.
Relationship graph: tài liệu bị unshare hoặc đổi owner.
Resource DB: tài liệu được move, đổi classification/state.
Policy/PAP: quy tắc inheritance hoặc can_share đổi version.
Session: token/revocation và step-up thay đổi.
```

Một `PERMIT` từng đúng có thể trở nên sai trước khi server gửi dữ liệu hoặc commit:

```text
t1: PEP check D42 can_edit -> ALLOWED.
t2: Admin revoke editor relation của Lan.
t3: D42 chuyển sang state PUBLISHED.
t4: API UPDATE D42 chỉ theo id -> ghi thành công.
```

Đây là TOCTOU. Các biện pháp tùy yêu cầu:

1. **Đọc một revision graph thích hợp** theo contract consistency.
2. **Version fence/recheck** tại điểm thực thi cho quan hệ và resource state quan trọng.
3. **Conditional write** theo tenant, resource version và điều kiện state/owner, cùng kiểm ACL/membership ở nguồn phù hợp.
4. Nếu DB và graph ngoài transaction khác nhau, dùng workflow bảo đảm causal ordering hoặc reconciliation với trạng thái pending.
5. Với các action có rủi ro cao, **không dùng cached Permit** mà không xác minh độ mới theo SLA.

### Cache key đúng phạm vi

Sai:

```text
cache["user-17:can_view"] = true
```

Key có thể cần:

```text
principal / tenant / resource-type / resource-id / permission
  / graphRevision / policyVersion / contextVersion
```

Đây chỉ là các chiều cần cân nhắc. Một cache quyền cũng có thể phụ thuộc vào membership revision, resource classification và session; key hoặc invalidation phải phản ánh **mọi đầu vào làm thay đổi quyết định**. Không dùng Permit của D42 để cho D43, hay role ở A để cho tenant B.

### Graph consistency token không được dùng sai

Một số hệ thống cung cấp revision token để client ghi quan hệ rồi đọc theo revision ít nhất bằng thay đổi vừa ghi, giảm tình huống “share xong nhưng chưa xem được”. Nhưng **read-after-write consistency** cho một thao tác không tự giải quyết mọi race và không thay quyền bảo vệ trên dữ liệu nguồn. Nên tài liệu hóa causal consistency cần thiết giữa graph và resource DB.

## 24. ReBAC ở nhiều service và tác vụ nền

Một API Gateway, Document Service, GraphQL Service và Export Worker có thể cùng cần check quyền.

```mermaid
flowchart TD
    C["Client / actor"] --> G["Gateway: authentication"]
    G --> API["Document API PEP"]
    API --> R["Resource DB / PIP"]
    API --> AUTH["ReBAC service / PDP"]
    API --> POLICY["ABAC / tenant policy"]
    API --> JOB["Authorized export request"]
    JOB --> W["Worker với service principal"]
    W --> AUTH
    W --> R
    W --> S["Private artifact storage"]
    S --> DL["Download PEP: kiểm lại quyền"]
```

**Không tin `X-User-Id` do một service không đáng tin tự đặt.** Gateway phải kiểm credential và backend phải xác thực nguồn proxy hoặc tự xác thực token, rồi chuyển principal/delegation đáng tin. Internal gRPC/queue cũng cần service identity, audience, scope và kiểm soát actor trên message.

### Confused deputy

Một worker `export-service` có thể có quyền database rộng vì cần xử lý job. Nếu viewer gửi message `export tenant B` và worker dùng quyền service mà không kiểm initiator, người gửi đã lợi dụng **đặc quyền của worker** để lấy dữ liệu trái quyền.

Thiết kế đúng:

- Worker xác thực **chính nó** bằng workload identity.
- Job có **initiator, tenant, action, resource scope** từ nguồn được bảo vệ.
- Worker kiểm quyền/delegation của initiator trong phạm vi đang thực hiện, không tin payload không xác thực.
- Query xuất dữ liệu chỉ lấy **authorized objects/fields**.
- Download artifact cũng cần policy, TTL và người nhận hợp lệ.

### Impersonation không phải quan hệ thông thường

Một nhân viên hỗ trợ không được tự tạo `owner` hoặc `member` để “đóng vai khách hàng”. Nếu có chức năng impersonation, cần action `identity:impersonate`, approval/SoD, giới hạn thời hạn, lý do và audit cả actor thực cùng effective principal. Không biến một direct tuple do support ghi thành chứng nhận khách hàng đã ủy quyền.

## 25. Audit, giải thích quyền và review quan hệ

Để trả lời “Vì sao Minh đọc được D42?”, hệ thống có thể truy dấu một **đường dẫn quyền**:

```text
principal:Minh
   -> team:reviewers-A#member
   -> document:D42#viewer@team:reviewers-A#member
   -> document:D42#can_view

Đồng thời:
   tenant membership active
   classification and field policy satisfied
```

Đường dẫn này rất có ích cho review, nhưng **cũng là metadata nhạy cảm**. User bình thường không nhất thiết được xem toàn bộ thành viên team, chủ sở hữu tài liệu bí mật hoặc cấu trúc ACL. API explain/expand phải có action riêng như `permission:inspect` với scope và audit.

### Audit event ví dụ

```json
{
  "eventType": "relationship_authorization_evaluated",
  "requestId": "req-A-842",
  "actorId": "account-24",
  "tenantPrincipalId": "tp-A-24",
  "tenantId": "tenant-A",
  "action": "document:read",
  "resourceType": "document",
  "resourceId": "doc-A-42",
  "graphPermission": "can_view",
  "relationshipSource": "team_membership",
  "graphRevision": "revision-821",
  "policyVersion": "documents-authz-v9",
  "decision": "PERMIT",
  "enforcementOutcome": "DATA_RELEASED"
}
```

Đây là **định dạng minh họa**. Không ghi token, session secret, toàn bộ graph, dữ liệu tài liệu hoặc PII không cần thiết. Audit nên phân biệt **Check result**, **ABAC decision** và **điều thật sự đã được thực thi**; event Permit không có nghĩa DB/API đã áp field filter.

### Event thay đổi quan hệ

| Event | Dữ liệu cần có theo policy audit |
| --- | --- |
| `relationship_granted` | Actor, object, relation, target, tenant, approval/expiry |
| `relationship_revoked` | Actor, target và lý do thu hồi |
| `team_member_added` | Actor, team và member, phạm vi quyền có thể ảnh hưởng |
| `team_member_removed` | Kết quả revoke/invalidation |
| `resource_reparented` | Parent cũ/mới và tác động quyền kế thừa |
| `relationship_policy_published` | Version và thay đổi relation rewrite |
| `authorization_denied` | Action/resource và reason code nội bộ |
| `graph_sync_failed` | Tuple/version chưa đồng bộ, cần reconciliation |

**Quyền hiệu lực** thường không thể suy chỉ từ một tuple. Review định kỳ cần xét inherited, group-based, owner, multiple paths và deny/ABAC để tránh kết luận sai rằng “đã xóa grant tức là user mất mọi quyền”.

## 26. Những lỗ hổng thường gặp khi triển khai ReBAC

| Lỗ hổng | Kịch bản | Cách phòng ngừa |
| --- | --- | --- |
| **BOLA/IDOR** | User thay `documentId` để truy cập object không có relation | Check đúng resource, tenant và action |
| **Cross-tenant graph traversal** | Relation trỏ sang team/principal tenant khác | Tenant binding, type restrictions, kiểm target |
| **Client-claimed principal** | Body có `principalId=admin` | Resolve principal từ authentication |
| **Unauthorized tuple write** | Viewer gọi share API để thêm bản thân vào owner | Kiểm `document:share` và grantable relation |
| **Group membership escalation** | User tự thêm mình vào privileged team | Kiểm `team:add_member` và impact/SoD |
| **Inheritance quá rộng** | Viewer của folder được suy thành editor của child | Review permission rewrites theo action |
| **Missing tenant membership** | Guest không hợp lệ có relation viewer | Giao với membership hoặc external-sharing policy |
| **Direct grant revoked, indirect grant remains** | User vẫn xem qua team hoặc parent | Tính toàn bộ effective-access paths |
| **Policy/graph revision stale** | Revoke xong vẫn Permit từ cache | Consistency SLA, invalidation, recheck |
| **TOCTOU** | Grant/owner/state đổi giữa check và commit | Conditional enforcement hoặc version fencing |
| **Unknown relation allowed** | Client gửi quan hệ tùy ý `super_owner` | Schema allowlist, fail closed |
| **Cycle / graph explosion** | Team A member của B, B member của A | Validate graph, recursion bounds, budget |
| **Deny semantics không rõ** | Allow qua một đường bất chấp deny rule | Xác định precedence/policy combination rõ |
| **Graph-only Permit** | Viewer relation vượt clearance `RESTRICTED` | Thêm ABAC/field/state policy |
| **Post-filter collection** | SQL phân trang trước rồi lọc graph | Query authorized set trước pagination/count |
| **Confused deputy** | Worker có quyền rộng thực thi task viewer | Authn worker, recheck initiator/scope |
| **Public link không kiểm soát** | Share link không hết hạn hoặc bị đoán | Link/token bảo vệ, scope/expiry/revocation |
| **Graph migration drift** | ACL DB bị thu hồi nhưng graph store còn tuple | Source-of-truth, sync, reconcile |
| **Exposure qua explain** | Caller hỏi toàn bộ viewer của document bí mật | Protect `permission:inspect` và minimize output |
| **Role substitution** | Có relation member tenant, được hiểu là system admin | Tách role/action và relation object |

## 27. Ma trận kiểm thử Relationship-based access

Tạo dữ liệu:

- Tenant A: Lan có principal `tp-A-17`, Minh `tp-A-24`, Hoa `tp-A-31`; tenant B có các principal khác.
- `document:D42` ở A, owner Lan; `team:reviewers-A` được cấp viewer trên D42; Minh là member.
- `folder:F7` là parent của D42; Hoa có viewer F7.
- `document:D43` ở A, private của người khác; `document:B9` ở B.
- Lan có action `document:read/update/share` trong A; Minh có `document:read`, không có share; Hoa có read nếu rule inheritance cho phép.
- Có thể mô phỏng membership disabled, graph replica stale, deadline, cycle, cache và resource state/classification.

| Ca | Tình huống | Kỳ vọng |
| --- | --- | --- |
| 1 | Lan đọc D42 bằng direct owner | Permit khi tenant/ABAC/action đều thỏa |
| 2 | Minh đọc D42 qua team membership | Permit nếu group userset active |
| 3 | Hoa đọc D42 qua folder inherited-viewer | Permit **chỉ** khi policy có inheritance |
| 4 | User không có đường relation đến D42 | Deny |
| 5 | Minh có viewer D42 nhưng gọi `document:share` | Deny, không thêm tuple |
| 6 | Lan có owner nhưng document `RESTRICTED` vượt clearance | Deny theo ABAC |
| 7 | Lan update tài liệu `PUBLISHED` | Deny theo state dù can_edit relation đúng |
| 8 | Principal thuộc tenant B dùng tuple/role A | Không được dùng quyền A |
| 9 | D42 và B9 có ID trùng phạm vi cục bộ | Không nhầm object/tenant |
| 10 | Tuple viewer trỏ principal không tồn tại | Reject/quarantine theo integrity policy |
| 11 | Tuple viewer trỏ team khác tenant | Reject, không traverse cross-tenant |
| 12 | Actor tự truyền `principalId=Lan` trong body | Bỏ qua khi xác định actor |
| 13 | Viewer cố gắn `owner` vào D42 | Deny, không tạo graph edge |
| 14 | Actor có share nhưng chỉ được grant viewer; gửi editor | Deny theo grantable relation |
| 15 | Actor thêm team mới không có quyền quản lý | Deny |
| 16 | Team membership của Minh bị revoke | Không còn đường qua team sau hiệu lực thu hồi |
| 17 | Direct viewer của Minh bị revoke, team viewer vẫn còn | Minh vẫn có can_view qua team, báo cáo provenance đúng |
| 18 | Revoke cả direct/team paths | Không còn quyền, trừ đường khác được phép |
| 19 | Tuple hết hạn `valid_until` | Không cho phép sau expiry |
| 20 | Đổi parent D42 sang folder không có viewer Hoa | Mất inherited access theo policy, invalidation đúng |
| 21 | Di chuyển D42 sang project khác | Không mở quyền ngoài dự kiến, phải có action move |
| 22 | Recursive CTE gặp chu trình parent | Không treo; không Permit khi không đánh giá đủ |
| 23 | Nested team graph vượt depth budget | Lỗi/indeterminate an toàn, không fail open |
| 24 | Graph check trả malformed response | Không thực thi |
| 25 | Graph service timeout | Fail closed cho action cần check |
| 26 | Graph trả Allow, PDP ABAC Deny | Không phát dữ liệu |
| 27 | PDP trả Allow, graph Deny | Không phát dữ liệu |
| 28 | Account/membership inactive nhưng relation còn | Không Permit |
| 29 | Graph replica stale sau revoke | Không trái SLA consistency/revocation |
| 30 | Cached Permit D42 được dùng cho D43 | Không được sử dụng lại |
| 31 | Cached Permit tenant A dùng ở B | Không được sử dụng lại |
| 32 | Kết quả LookupResources bao gồm object ngoài tenant | PEP lọc/chặn; không lộ metadata |
| 33 | List được phân trang trước Check | Test phát hiện empty-page/count leak |
| 34 | `can_view` cho phép đọc nội dung nhưng không `can_export` | Export bị từ chối |
| 35 | Export job bị trì hoãn sau revoke | Worker kiểm lại trước khi phát artifact |
| 36 | Graph relation thay đổi giữa Check và UPDATE | Commit được bảo vệ hoặc re-evaluate |
| 37 | Client tạo share link quá hạn mức | Không tạo link vượt policy |
| 38 | Support impersonation không có approval | Không mạo danh bằng tuple writer |
| 39 | Explain/expand graph bị gọi bởi viewer thường | Không lộ danh sách thành viên/ACL bí mật |
| 40 | Audit grant/revoke/Permit/Deny | Có actor, target, tenant, relation, revision/outcome đúng |
| 41 | Hai request grant/revoke chạy đồng thời | Kết quả nhất quán theo ordering/version policy |
| 42 | Graph sync từ DB thất bại | Không báo quyền mới đã active nếu chưa đồng bộ an toàn |
| 43 | Role admin tenant A được gán viewer D42 | Không suy thành admin hệ thống hoặc mọi object |
| 44 | Object field-level nhạy cảm dù can_view Allow | Redact/deny field theo policy |

### Bất biến có thể kiểm tự động

```text
Invariant 1:
  ReBAC ALLOWED nhưng TenantMembershipInvalid
  => FinalDecision != PERMIT.

Invariant 2:
  User không có action permission hoặc object relation hợp lệ
  => không thực thi protected action.

Invariant 3:
  Relation write không được caller cấp quyền
  => graph state / ACL / protected side effects không thay đổi.

Invariant 4:
  Direct tuple bị revoke nhưng còn path khác
  => effective access phải giải thích đúng nguồn quyền còn lại.

Invariant 5:
  Parent/team membership thay đổi
  => cached Check không được vượt consistency SLA.

Invariant 6:
  List/Search/Export chỉ được chứa authorized objects/fields
  và không lộ count/facet ngoài quyền.

Invariant 7:
  Hết depth budget, graph error hoặc PIP/PDP error
  => không giả định ALLOW.
```

Với mỗi test, cần kiểm không chỉ HTTP `200`/`403`, mà cả **DB row, relationship tuple, queue, artifact, cache, response fields và audit**. Một API trả lỗi sau khi tuple đã được thêm hoặc sau khi file đã được xuất vẫn là lỗi phân quyền.

## 28. Bài tập tình huống: chia sẻ theo team và kế thừa

Một team thiết kế quy tắc:

```text
document.can_view = owner OR direct_viewer OR parent.viewer
document.can_edit = owner OR parent.editor
```

Tài liệu D42 có `classification=RESTRICTED` và nằm trong folder F7. Minh là member của team có viewer D42; Hoa là viewer F7; An là admin của tenant B. Hãy trả lời:

1. **Minh có được đọc D42 không?** Chưa thể kết luận chỉ từ quan hệ. Phải kiểm Minh có `document:read`, là principal hợp lệ trong tenant của D42, clearance và ABAC thỏa không.
2. **Hoa có được đọc D42 không?** Chỉ khi `parent.viewer` thực sự được phép thừa kế; vẫn phải kiểm các điều kiện tenant/classification.
3. **An có được sửa D42 không?** Không chỉ vì là admin tenant B; principal và role tenant B không cấp quyền trên D42 tenant A.
4. **Minh có thể share D42 không?** Không nếu policy `can_share` không có đường cho Minh và actor thiếu action `document:share`.
5. **Nếu xóa direct viewer của Minh thì Minh mất quyền chứ?** Không hẳn; Minh có thể vẫn nhận quyền qua team hoặc parent.
6. **Nếu folder F7 đổi parent sang project khác?** Effective permissions có thể thay đổi; cần phân quyền action move, kiểm impact và invalidation.
7. **Nếu graph service lỗi?** Không dùng cached `ALLOWED` vô thời hạn hoặc bỏ graph check; fail closed theo SLA/hợp đồng.
8. **Nếu Minh bị suspended nhưng tuple viewer còn?** Không Permit khi account/membership không active.

Một policy tổng hợp đúng hướng:

```text
CanRead(principal, document, request) =
  Authenticated(principal)
  AND ActiveTenantPrincipal(principal, document.tenant)
  AND HasActionPermission(principal, "document:read")
  AND ReBACCheck(principal, "can_view", document)
  AND ClassificationAllowed(principal, document)
  AND ResourceStateAllowed(document, "document:read")
  AND RequiredContextConditionsSatisfied(request)
  AND NoApplicableBlockingPolicy
```

Đây là **mô hình tư duy**, không phải công thức bắt buộc cho mọi sản phẩm: một số hệ thống gom RBAC vào graph, hệ thống khác gom ABAC/risk vào PDP. Nhưng mỗi điều kiện bắt buộc phải có nơi kiểm chứng và **PEP chỉ thực thi nếu toàn bộ quyết định hợp lệ**.

## 29. Checklist triển khai Relationship-based access

- Đã phân biệt authentication, principal, action, resource, relation và derived permission chưa?
- Đã xác định relation nào là **fact** (`owner`, `member`, `parent`) và permission nào được **suy** (`can_view`, `can_edit`, `can_share`) chưa?
- Có schema object/subject type và allowlist relation, không chấp nhận tuple tùy ý từ client không?
- Tenant principal và mọi cạnh group/resource đã được ràng buộc đúng tenant hoặc external-sharing policy chưa?
- Đã mô tả rõ inheritance từ project/folder đến document; không tự kế thừa edit/share/delete ngoài chủ đích chưa?
- Các phép hợp/giao/trừ, deny precedence, caveat và condition có semantics được kiểm thử không?
- Có bảo vệ API **grant/revoke** và **team:add_member** như action thay đổi quyền đặc quyền không?
- Object owner, parent, classification, state và ACL có được lấy từ nguồn dữ liệu đáng tin không?
- Câu hỏi Check/Lookup có giới hạn depth, fan-out, timeout, consistency mode và fail-closed behavior không?
- RLS/SQL/graph predicate có cùng tenant scope và không bị bypass bởi service nội bộ không?
- Hệ thống có lưu revision/version, invalidation, reconciliation và SLA thu hồi quyền không?
- Graph store và resource DB có giao thức nhất quán khi grant/share/move/revoke hoặc read sau write không?
- Có phân biệt direct grant, group membership, inherited grant và effective-access provenance không?
- List/search/count/export có lọc authorized set trước phân trang, facet và xuất artifact không?
- Worker/queue/WebSocket/RPC có xác thực service principal, initiator và kiểm lại scope không?
- Metadata của graph, explain, list subjects và audit có được bảo vệ bởi policy riêng không?
- Các thay đổi schema/relation rewrites có owner, version, review tác động và migration không?
- Bộ test có bao phủ BOLA/IDOR, cross-tenant, unauthorized tuple write, cycles, stale cache, multiple access paths, TOCTOU và fail-closed không?

## Tổng kết

**Relationship-based access (ReBAC)** mô hình hóa quyền dựa trên **quan hệ trực tiếp hoặc suy diễn** giữa principal, nhóm, dự án, thư mục và tài nguyên: owner, member, viewer, editor hay quyền kế thừa qua parent. ReBAC đặc biệt phù hợp với chia sẻ tài liệu, cộng tác nhóm và phân cấp object, nhưng **một cạnh trong graph không tự cấp toàn bộ quyền nghiệp vụ**. Authorization an toàn vẫn phải kết hợp **authentication, action permission, tenant principal, ABAC/resource state, ACL, context và enforcement tại server**. Khi thiết kế rõ semantics của relation rewrites, bảo vệ write API, quản lý consistency/revocation, giới hạn traversal, lọc collection đúng quyền và kiểm thử cả side effect thực tế, ReBAC giúp cấp quyền linh hoạt mà vẫn giữ **least privilege, deny by default, object-level authorization và tenant isolation**.
