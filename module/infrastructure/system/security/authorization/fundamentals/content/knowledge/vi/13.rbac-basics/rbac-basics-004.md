# Role hierarchy: kế thừa vai trò trong RBAC

## Mục tiêu học tập

Trong **Role-Based Access Control (RBAC)**, người dùng được gán vào các **role** (vai trò), còn role được gán các **permission** (quyền thực hiện hành động). Khi số lượng vai trò tăng lên, nhiều role có một phần trách nhiệm giống nhau: người biên tập cần quyền đọc, người xuất bản cũng cần quyền đọc, còn người quản lý nội dung có thể cần các quyền của cả hai.

**Role hierarchy** (phân cấp/kế thừa vai trò) giúp biểu diễn quan hệ đó mà không cần sao chép toàn bộ permission vào từng role. Tuy nhiên, thiết kế kế thừa sai có thể khiến role vô tình nhận quyền quản trị, vượt tenant hoặc vi phạm phân tách trách nhiệm.

Bài học này thuộc chương **RBAC nền tảng** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Ta sẽ nối role hierarchy với mô hình **subject–action–resource–context**, phân biệt authentication với quyết định cấp quyền, kết hợp ABAC/quyền theo đối tượng và tenant, thực thi tại server, quản trị chính sách, kiểm toán và kiểm thử.

Sau bài này, bạn có thể:

1. Giải thích **role senior/junior**, quyền trực tiếp, quyền kế thừa và **effective permissions**.
2. Đọc, thiết kế và kiểm tra một đồ thị kế thừa vai trò, kể cả trường hợp nhiều nhánh, đa kế thừa và vòng lặp.
3. Phân biệt **role hierarchy**, **role assignment**, **role activation**, phạm vi tenant và các ràng buộc ABAC.
4. Giới hạn quan hệ kế thừa theo **least privilege**, ngăn leo thang quyền và lỗi xung đột nhiệm vụ.
5. Xây dựng ví dụ PDP/PEP thực thi quyền hiệu lực ở server và kiểm thử các thay đổi role/policy.

## 1. Nhắc lại RBAC: user, role và permission

RBAC cơ bản tạo hai ánh xạ chính:

- **User Assignment (UA):** người dùng được gán những role nào.
- **Permission Assignment (PA):** mỗi role được gán những permission nào.

Một permission cần gắn với hành động và tài nguyên được bảo vệ. Trong ví dụ đơn giản, permission có thể là tên action như `course:read` hoặc `course:publish`; trong hệ thống thực tế, nó thường còn chịu giới hạn resource, tenant và điều kiện.

```text
User An ──[UA]──> Role course_editor ──[PA]──> course:update_content
User Bình ─[UA]──> Role course_viewer ──[PA]──> course:read
```

Nếu An vừa cần đọc khóa học vừa cần chỉnh sửa nội dung, cách thủ công là gán cả `course:read` và `course:update_content` cho `course_editor`. Việc này vẫn đúng, nhưng khi hàng chục role đều cần `course:read`, danh sách permission trùng lặp rất dễ bị bỏ sót khi cập nhật.

**Role hierarchy** cho phép định nghĩa rằng `course_editor` **kế thừa** `course_viewer`. Khi ấy, role editor tự có quyền đọc mà không cần lặp lại permission ở cấu hình của editor.

### Ba khái niệm quan trọng

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Direct permissions** | Quyền được gán trực tiếp cho role | `course_editor → course:update_content` |
| **Inherited permissions** | Quyền nhận được nhờ role kế thừa những role khác | `course_editor` nhận `course:read` từ `course_viewer` |
| **Effective permissions** | Tổng quyền trực tiếp và quyền kế thừa có hiệu lực | Editor có `course:read` và `course:update_content` |

Quyền hiệu lực qua role hierarchy mới là **khả năng ở cấp role**. Người dùng vẫn cần được phân quyền trên **đúng đối tượng, tenant và context** trước khi thực hiện hành động cụ thể. Có `course:update_content` trong effective permissions chưa chắc cho phép sửa mọi course.

## 2. Senior role và junior role: hướng kế thừa

Một quy ước phổ biến của hierarchical RBAC là:

> **Senior role** kế thừa permission của **junior role**.

Ví dụ:

```text
course_editor (senior)
      │ inherits
      ▼
course_viewer (junior)
      │ owns permission
      ▼
course:read
```

Nếu `course_editor` kế thừa `course_viewer`:

- Editor được hưởng permission đọc của viewer.
- Viewer **không** được hưởng permission chỉnh sửa riêng của editor.
- Khi thêm permission mới vào viewer, editor có thể tự động thừa hưởng permission đó.

Có thể ký hiệu `editor ≥ viewer`, hiểu là editor có quyền của viewer theo quan hệ phân cấp. **Chiều kế thừa phải được khai báo nhất quán**, vì một số thư viện dùng tên trường `parents`, `children` hoặc mũi tên biểu đồ khác nhau. Trong bài này, mũi tên `senior → junior` nghĩa là **senior inherits junior**.

### Ví dụ nhiều nhánh và đa kế thừa

```mermaid
flowchart TD
    M[course_manager] -->|inherits| E[course_editor]
    M -->|inherits| P[course_publisher]
    E -->|inherits| V[course_viewer]
    P -->|inherits| V
    A[tenant_admin]:::separate
    classDef separate fill:#f5f5f5,stroke:#888,color:#222
```

Các role và quyền trực tiếp:

| Role | Permission được gán trực tiếp | Role junior mà nó kế thừa |
| --- | --- | --- |
| `course_viewer` | `course:read` | Không có |
| `course_editor` | `course:update_content` | `course_viewer` |
| `course_publisher` | `course:publish` | `course_viewer` |
| `course_manager` | `course:archive` | `course_editor`, `course_publisher` |
| `tenant_admin` | `membership:invite`, `membership:assign_limited_role` | Không có trong ví dụ |

Kết quả effective permissions:

| Role | Effective permissions |
| --- | --- |
| `course_viewer` | `course:read` |
| `course_editor` | `course:read`, `course:update_content` |
| `course_publisher` | `course:read`, `course:publish` |
| `course_manager` | `course:read`, `course:update_content`, `course:publish`, `course:archive` |
| `tenant_admin` | `membership:invite`, `membership:assign_limited_role` |

Một khóa học có thể có nhiều người với vai trò khác nhau; permission trong bảng chỉ mô tả **loại action có thể được xét**. Các action như `course:publish` vẫn phải kiểm tra course đã được duyệt và nằm trong phạm vi mà người dùng được phân công.

### Điểm dễ nhầm

**Role “admin” không bắt buộc đứng trên tất cả role.** Trong ví dụ, `tenant_admin` chuyên quản lý membership. Nó không tự kế thừa `course_manager`, vì quản lý thành viên không đòi quyền sửa, xuất bản hoặc lưu trữ nội dung khóa học.

Tương tự, `course_editor` và `course_publisher` không nhất thiết hơn/kém nhau: một role sửa nội dung, role kia kiểm soát việc công bố. Chúng có thể là **hai nhánh không so sánh được** trong một partial order.

## 3. Role hierarchy là một quan hệ thứ tự bộ phận

Không phải mọi role đều nằm trên một thang tuyến tính như `level 1 < level 2 < level 3`. Trong hierarchical RBAC, cấu trúc phổ biến là **quan hệ thứ tự bộ phận (partial order)**: có role kế thừa nhau và có role độc lập.

Về mặt khái niệm, nếu ký hiệu `r₁ ≥ r₂` nghĩa là `r₁` kế thừa permission của `r₂`, ta mong muốn:

1. **Phản xạ:** một role có permission của chính nó.
2. **Bắc cầu:** nếu A kế thừa B và B kế thừa C thì A kế thừa C.
3. **Phản đối xứng:** nếu A ≥ B và B ≥ A thì đó không phải hai role phân cấp độc lập hợp lệ; cấu hình cần được chuẩn hóa hoặc từ chối.

Khi lưu quan hệ chỉ bằng **cạnh kế thừa trực tiếp**, cấu trúc nên là **đồ thị có hướng không chu trình (DAG)**. Không cần lưu cạnh A → C nếu đã có A → B → C, vì quan hệ bắc cầu cho phép suy ra. Tuy nhiên, nhiều hệ thống có thể lưu cạnh dư nếu quy trình cấu hình cho phép; điều quan trọng là ngữ nghĩa và tính toàn vẹn của graph.

### Công thức tính effective permissions

Gọi `DirectPerm(r)` là tập permission gán trực tiếp cho role `r`; `Juniors(r)` là tập role junior mà `r` kế thừa trực tiếp.

```text
EffectivePerm(r)
  = DirectPerm(r)
    ∪ EffectivePerm(junior_1)
    ∪ EffectivePerm(junior_2)
    ∪ ...

Ví dụ:
  DirectPerm(course_manager) = {course:archive}
  Juniors(course_manager)    = {course_editor, course_publisher}

  EffectivePerm(course_manager)
    = {course:archive, course:update_content,
       course:publish, course:read}
```

Dấu hợp `∪` cho biết quyền trùng nhau chỉ được tính một lần. Do cả editor và publisher đều kế thừa viewer, `course:read` vẫn chỉ xuất hiện một lần trong effective set.

**Các quyền có điều kiện** như “chỉ sửa bản nháp thuộc tenant mình” không thể được giải thích chỉ bằng phép hợp các chuỗi action. Hierarchy quyết định **role có quyền ứng viên nào**, còn PDP/ABAC phải kiểm tra điều kiện trên tài nguyên và ngữ cảnh thật.

## 4. Role inheritance khác với role assignment và activation

Ba thao tác khác nhau cần được phân biệt rõ.

### 4.1. Role assignment: gán role cho subject

Ví dụ:

```text
user-17 là course_manager của tenant A
user-17 là course_viewer của tenant B
```

Đây là **assignment theo tenant**. User không tự trở thành `course_manager` ở B chỉ vì có role đó ở A.

### 4.2. Role inheritance: role nhận permission từ role junior

Vì `course_manager` kế thừa `course_editor` và `course_publisher`, assignment `course_manager@tenant-A` có thể đem lại **effective actions** của cả hai nhánh trong tenant A (vẫn chịu policy điều kiện).

Role inheritance không tự tạo thêm một bản ghi assignment mới cho user, trừ khi thiết kế IAM chọn materialize các quan hệ kế thừa. Cần phân biệt **role được gán trực tiếp** và **role được suy ra khi tính quyền**.

### 4.3. Role activation: role nào đang hoạt động trong session?

Một số triển khai RBAC cho phép user có nhiều role nhưng chỉ **kích hoạt một tập role** trong một phiên hoặc tác vụ. Ví dụ user vừa là `course_editor` vừa là `course_publisher`, nhưng quy trình phê duyệt yêu cầu tách vai trò.

Cần phân biệt:

- **Assigned roles:** role mà hệ thống quản trị đã gán.
- **Available/inherited permissions:** quyền có thể nhận qua các role/graph theo policy.
- **Active roles:** vai trò được phép sử dụng trong session/operation nếu hệ thống có cơ chế kích hoạt.
- **Authorized action:** quyết định cuối cùng trên subject–action–resource–context cụ thể.

Ngữ nghĩa active role và kế thừa role có thể khác nhau giữa framework, vì vậy phải kiểm tra chính xác engine đang dùng. Không giả định rằng người dùng luôn được kích hoạt mọi role đã gán hoặc rằng tắt một nút UI đã vô hiệu hóa role.

## 5. Role hierarchy nên giúp least privilege, không phá nó

Một role senior thường có nhiều quyền hơn junior. Đó là đặc tính hữu ích nhưng cũng là **đường khuếch đại đặc quyền** nếu quy tắc kế thừa được thiết kế quá rộng.

### Thiết kế tốt

Role `course_editor` kế thừa `course_viewer`: người sửa nội dung thông thường cần đọc nội dung mình sửa.

Role `course_publisher` kế thừa `course_viewer`: người phê duyệt/xuất bản cần xem nội dung trước khi công bố.

Role `course_manager` kế thừa hai role trên: **chỉ nếu** nhiệm vụ người quản lý thật sự gồm cả biên tập và xuất bản, và quy trình nghiệp vụ cho phép kết hợp các trách nhiệm đó.

### Thiết kế dễ gây rủi ro

```text
platform_admin
   └── tenant_admin
         └── course_manager
               ├── course_editor
               └── course_publisher
```

Nếu tạo chuỗi kế thừa này một cách máy móc, có thể vô tình cho người quản trị tenant quyền đọc/sửa mọi nội dung, hoặc cho người quản trị toàn hệ thống khả năng truy cập dữ liệu cá nhân của mọi tenant.

**“Cấp quản lý cao” không đồng nghĩa “cần mọi permission nghiệp vụ”.** Quản trị hạ tầng, quản lý thành viên, bảo mật policy, duyệt nội dung và khai thác dữ liệu nên được phân quyền theo trách nhiệm thực tế.

### Hạn chế wildcard và role tổng quát

Một role có permission `course:*` có thể tự nhận cả action mới như `course:delete_all` khi phần mềm được nâng cấp. Nếu role senior kế thừa role chứa wildcard, phạm vi tác động càng rộng. Nên ưu tiên danh mục action được review rõ ràng, tự động kiểm thử các action mới và đặt mặc định từ chối khi chưa có policy cho phép.

## 6. Phân biệt hierarchy với ràng buộc tách nhiệm vụ (SoD)

**Separation of Duties (SoD)** ngăn một người tích lũy hoặc sử dụng những quyền xung đột trong một quy trình nhạy cảm.

Ví dụ:

- Người **đề xuất** chính sách có quyền `policy:propose`.
- Người **phê duyệt** có quyền `policy:approve`.
- Nghiệp vụ yêu cầu người đề xuất không được tự phê duyệt đề xuất của chính mình.

Nếu tạo role `policy_manager` kế thừa cả `policy_proposer` và `policy_approver`, người giữ role manager sẽ có cả hai action. **Hierarchy đơn thuần không áp ràng buộc SoD**.

Có hai nhóm ràng buộc phổ biến:

| Kiểu | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Static Separation of Duties (SSD)** | Không cho một subject được gán những tổ hợp role xung đột | Không gán đồng thời `policy_proposer` và `policy_approver` cho cùng người |
| **Dynamic Separation of Duties (DSD)** | Có thể được gán nhiều role nhưng không được kích hoạt/sử dụng tổ hợp xung đột trong cùng ngữ cảnh | User không được kích hoạt cả role đề xuất và duyệt trong cùng session/tác vụ |

Ngoài SSD/DSD, nhiều nghiệp vụ vẫn cần **ràng buộc quan hệ theo từng tài nguyên**: người duyệt không được duyệt **đề xuất do chính mình tạo**, dù có role `policy_approver`. Đây là điều kiện ABAC cần kiểm tra khi thực hiện action.

### Ràng buộc phải xét quyền kế thừa

Nếu role A kế thừa cả hai role bị coi là xung đột, việc chỉ kiểm tra *role được gán trực tiếp* sẽ bỏ sót vi phạm. Công cụ quản lý policy nên đánh giá **closure của role hierarchy** khi xét SSD/DSD, cấp role senior mới và thay đổi cạnh kế thừa.

Không nên sử dụng hierarchy để lách cơ chế người duyệt độc lập. Nếu công việc khẩn cấp cần ngoại lệ, hãy thiết kế quy trình phê duyệt đặc biệt, phạm vi, thời hạn và audit thay vì mở kế thừa vô điều kiện.

## 7. Kế thừa role không có nghĩa kế thừa quyền trên mọi đối tượng

Xét user An có role `course_editor` của tenant A và được phân công `course-42`. Role editor kế thừa viewer nên An có thể có action `course:read` và `course:update_content`. Tuy nhiên, điều đó **không** cho phép An sửa bất kỳ khóa học nào trong A, càng không được sửa khóa học tenant B.

Một quyết định vẫn cần đầy đủ:

```text
subject  = An, role course_editor tại tenant A
action   = course:update_content
resource = course-42 (tenant=A, owner=An, status=draft)
context  = tenant đã xác minh, thời điểm, phạm vi phân công
```

Policy ví dụ:

```text
Permit course:update_content khi:
  actor đã xác thực
  AND actor có effective permission course:update_content
      từ role của tenant đang xét
  AND actor.tenantId == course.tenantId
  AND course.status == draft
  AND (course.ownerId == actor.id
       OR actor được phân công biên tập course)
Ngược lại: Deny
```

Cùng role editor nhưng resource khác owner/chưa được phân công sẽ bị `Deny`. Đây là phần **ABAC/quan hệ đối tượng** bổ sung cho RBAC.

### RBAC và ABAC phối hợp thế nào?

| Câu hỏi | Thành phần trả lời |
| --- | --- |
| Vai trò nào có quyền ứng viên `course:update_content`? | Role–permission assignments và hierarchy |
| User có role ấy trong **tenant của course** không? | Membership/assignment theo tenant |
| Course có phải bản nháp không? | Resource attribute từ backend |
| User là owner hoặc được giao phụ trách không? | Quan hệ ở cấp đối tượng |
| MFA hoặc điều kiện đặc biệt có đủ không? | Context/ABAC nếu policy yêu cầu |
| Thao tác có thật sự bị chặn nếu không hợp lệ? | PEP ở server/điểm ghi |

**RBAC hierarchy không thay thế kiểm tra object-level authorization.** Nếu API chỉ hỏi `isEditor = true` rồi cho sửa `/courses/{id}` tùy ý, đó là nguy cơ **Broken Object Level Authorization (BOLA/IDOR)**.

## 8. Multi-tenant: ngăn kế thừa quyền xuyên phạm vi

Trong ứng dụng nhiều tổ chức, role thường có **scope**. Một người có thể giữ các role khác nhau ở mỗi tenant:

```text
user-17:
  tenant-A -> {course_manager}
  tenant-B -> {course_viewer}
  tenant-C -> {}
```

Khi truy cập course trong tenant B, hệ thống **chỉ sử dụng role được gán trong tenant B**. Không hợp lệ nếu cộng tất cả role ở mọi tenant rồi dùng tập quyền lớn nhất cho mọi resource.

### Hai cách cấu hình hierarchy

**Cách 1: Role definitions chung, assignment theo tenant**

Role `course_editor` có cùng ý nghĩa trong tất cả tenant, nhưng người dùng được gán theo từng tenant:

```text
hierarchy template (global definition):
  course_manager -> course_editor, course_publisher
  course_editor  -> course_viewer

assignment:
  u-17@tenant-A -> course_manager
  u-17@tenant-B -> course_viewer
```

Đây là cách tiện cho sản phẩm có chính sách role giống nhau trong mỗi tổ chức. Dù graph chung, **quyền thực thi vẫn được scope vào tenant của assignment**.

**Cách 2: Role definitions/hierarchy riêng theo tenant**

Tenant A có custom role và quy tắc kế thừa của riêng mình, tenant B có graph khác. Khi đó role key cần bao gồm tenant hoặc namespace rõ ràng để tránh trùng tên:

```text
tenant-A:content_lead -> tenant-A:course_editor
tenant-B:content_lead -> tenant-B:course_viewer
```

Cần xác minh graph và permission cùng thuộc namespace tương thích. Không cho tenant admin A chỉnh graph của tenant B.

### Global role nên được tách riêng

Một `platform_security_admin` có trách nhiệm vận hành đa tenant không nhất thiết được tự động đọc toàn bộ dữ liệu học viên trong mọi tenant. Quyền global là **phạm vi cấp quyền riêng** cần kiểm soát chặt, không nên suy ra từ role senior trong tenant.

Nếu có cơ chế impersonation hoặc hỗ trợ vận hành xuyên tenant, nên yêu cầu action tường minh, lý do, thời hạn, audit và nguyên tắc không mở quyền vượt nhiệm vụ.

## 9. Quản lý graph: tính đúng đắn, vòng lặp và thay đổi

### 9.1. Chu trình kế thừa là cấu hình không mong muốn

Ví dụ sai:

```text
course_editor -> course_viewer
course_viewer -> course_editor
```

Đây là **chu trình**. Một thuật toán duyệt đệ quy không có bảo vệ có thể lặp vô hạn. Quan trọng hơn, hai role vô tình trao đổi mọi permission cho nhau, khiến viewer nhận quyền editor.

Nên validate graph khi tạo/sửa hierarchy:

- Không được có role kế thừa chính nó bằng một cạnh trực tiếp.
- Không được có chu trình bắc cầu.
- Mỗi role tham chiếu phải tồn tại trong namespace chính xác.
- Không cho cạnh xuyên tenant hoặc từ tenant role tới global role nếu policy không cho.
- Cạnh mới không được tạo xung đột SoD hoặc làm phát sinh tập quyền vượt thẩm quyền người thay đổi.
- Chỉ policy editor có quyền phù hợp mới sửa được hierarchy.

### 9.2. Diamond inheritance không phải lỗi

```text
         course_manager
          /          \
 course_editor     course_publisher
          \          /
           course_viewer
```

Đây là dạng **diamond** hợp lệ: manager nhận `course:read` qua hai đường nhưng tập permission hợp nhất không tạo hai quyền khác nhau. Khi tính closure cần tránh duyệt lặp không cần thiết.

### 9.3. Thay đổi ở junior ảnh hưởng tới mọi senior

Nếu thêm `course:export_students` vào `course_viewer` thì **editor, publisher và manager** có thể đồng loạt có thêm permission export do kế thừa. Đây là thay đổi quyền rộng hơn việc sửa một role riêng lẻ.

Trước khi phát hành, nên kiểm tra **danh sách role senior và subject bị tác động**, mức nhạy cảm của permission và những tenant đang dùng role ấy. Với quyền nguy hiểm, nên cân nhắc gán vào role tách biệt thay vì role viewer chung.

### 9.4. Thêm cạnh kế thừa có thể là một thao tác cấp quyền lớn

Thêm `tenant_admin -> course_manager` không phải một thay đổi “chỉ để sắp xếp sơ đồ”. Nó có thể cấp `course:publish`, `course:archive` và `course:update_content` cho mọi tenant admin.

Vì vậy, **sửa hierarchy là admin action** cần được cấp quyền, review, audit và kiểm thử, không chỉ kiểm tra rằng người dùng có thể sửa một bảng cấu hình.

## 10. Mô hình dữ liệu và quản trị phiên bản

Một cách lưu trữ tương đối đơn giản gồm bốn loại dữ liệu:

| Bảng/khái niệm | Trường quan trọng | Vai trò |
| --- | --- | --- |
| `roles` | `role_id`, `scope_kind`, `tenant_id` (nếu áp dụng) | Định nghĩa role theo namespace |
| `role_permissions` | `role_id`, `action`, `resource_kind` | Permission trực tiếp |
| `role_inheritance` | `senior_role_id`, `junior_role_id` | Cạnh kế thừa |
| `user_role_assignments` | `user_id`, `tenant_id`, `role_id`, `valid_from`, `expires_at` | Gán role theo tenant và thời hạn |

Đây chỉ là sơ đồ khái niệm. Nhiều hệ thống còn có nhóm, phiên role active, ACL, policy conditions và metadata phiên bản.

Một phép tính hiệu lực ở mức khái niệm:

```text
1. Xác minh user có membership trong tenant của resource.
2. Lấy assigned roles còn hiệu lực trong tenant đó.
3. Tính closure của mỗi assigned role qua cạnh senior -> junior.
4. Hợp direct permissions của mọi role trong closure.
5. So khớp action với permission.
6. Đánh giá điều kiện resource/context của policy.
7. PEP chỉ thực thi nếu kết quả cuối cùng Permit hợp lệ.
```

Với số lượng role lớn, closure có thể được tính/cached. Nhưng cache cần ràng buộc **tenant, graph version, role assignments và thời hạn hiệu lực**. Khi policy hoặc grant thay đổi, phải có cơ chế invalidation hoặc đánh giá lại trước hành động nhạy cảm.

### Version và rollback

Một thay đổi cạnh hierarchy có thể ảnh hưởng hàng nghìn user. Nên quản lý:

- Bản policy/hierarchy đang hoạt động, bản nháp và trạng thái phê duyệt.
- Diff của **effective permissions trước/sau** khi đổi graph.
- Kiểm thử permission nhạy cảm và SoD trước khi publish.
- Cơ chế phát tán tới PDP, cache và các instance.
- Đường rollback về phiên bản đã được xác minh, tránh tái mở quyền đã thu hồi vì sự cố bảo mật.

Không nên coi “đã lưu cạnh hierarchy” là hoàn tất: phải xác minh mọi điểm thực thi đã nhận và sử dụng đúng graph theo cam kết hiệu lực.

## 11. TypeScript: tính quyền kế thừa an toàn

Ví dụ sau dùng role graph chung cho một danh mục role. **Assignment vẫn được scope theo tenant ở backend**. Cấu trúc senior → junior được khai báo bằng `inherits`.

### 11.1. Khai báo role và permission trực tiếp

```ts
type Role =
  | "course_viewer"
  | "course_editor"
  | "course_publisher"
  | "course_manager"
  | "tenant_admin";

type Action =
  | "course:read"
  | "course:update_content"
  | "course:publish"
  | "course:archive"
  | "membership:invite"
  | "membership:assign_limited_role";

const inherits: Record<Role, readonly Role[]> = {
  course_viewer: [],
  course_editor: ["course_viewer"],
  course_publisher: ["course_viewer"],
  course_manager: ["course_editor", "course_publisher"],
  // Admin quản lý membership không tự nhận quyền nghiệp vụ.
  tenant_admin: [],
};

const directPermissions: Record<Role, readonly Action[]> = {
  course_viewer: ["course:read"],
  course_editor: ["course:update_content"],
  course_publisher: ["course:publish"],
  course_manager: ["course:archive"],
  tenant_admin: [
    "membership:invite",
    "membership:assign_limited_role",
  ],
};
```

### 11.2. Mở rộng role closure và phát hiện chu trình

```ts
function expandRoles(assignedRoles: readonly Role[]): Set<Role> {
  const expanded = new Set<Role>();
  const visiting = new Set<Role>();

  function visit(role: Role): void {
    // Phải kiểm tra chu trình trước khi bỏ qua role đã duyệt.
    if (visiting.has(role)) {
      throw new Error("ROLE_HIERARCHY_CYCLE");
    }
    if (expanded.has(role)) return;

    visiting.add(role);
    for (const junior of inherits[role]) {
      visit(junior);
    }
    visiting.delete(role);
    expanded.add(role);
  }

  for (const assigned of assignedRoles) {
    visit(assigned);
  }
  return expanded;
}

function effectiveActions(assignedRoles: readonly Role[]): Set<Action> {
  const actions = new Set<Action>();

  for (const role of expandRoles(assignedRoles)) {
    for (const action of directPermissions[role]) {
      actions.add(action);
    }
  }

  return actions;
}
```

Hàm `expandRoles` dùng tập `visiting` để phát hiện chu trình và `expanded` để tránh tính lại nhánh đã duyệt. Khi chạy production, **graph phải được validate lúc PAP thay đổi chính sách**, không chỉ đợi phát hiện tại request. Nếu phát hiện cấu hình không hợp lệ, hệ thống không nên âm thầm bỏ qua cạnh hoặc cho phép mặc định; cần từ chối an toàn và cảnh báo.

Ví dụ sử dụng:

```ts
const managerActions = effectiveActions(["course_manager"]);
console.log([...managerActions].sort());
// Dự kiến:
// [
//   "course:archive",
//   "course:publish",
//   "course:read",
//   "course:update_content"
// ]

const adminActions = effectiveActions(["tenant_admin"]);
console.log(adminActions.has("course:publish")); // false
```

**Cẩn trọng:** `effectiveActions` nhận role **đã được kiểm chứng từ membership trong đúng tenant**. Nếu truyền role lấy trực tiếp từ `req.body.roles` hoặc JWT claim không còn hiệu lực, kết quả có thể bị lợi dụng.

## 12. Từ effective action đến quyết định trên resource thật

Tính tập action chỉ là bước đầu. PDP cần xét resource, tenant, owner, trạng thái và quan hệ phân công.

Giả sử người học/giảng viên có những thông tin đã xác minh:

```ts
type Principal = {
  kind: "authenticated";
  userId: string;
  tenantId: string;
  assignedRoles: readonly Role[];
  assignedCourseIds: ReadonlySet<string>;
};

type Course = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "approved" | "published" | "archived";
  approvalValid: boolean;
  version: number;
};

type Decision = { effect: "Permit" } | { effect: "Deny" };

function decideCourseAction(
  principal: Principal,
  action: Action,
  course: Course,
): Decision {
  // Không dùng role của tenant khác.
  if (principal.tenantId !== course.tenantId) {
    return { effect: "Deny" };
  }

  const effective = effectiveActions(principal.assignedRoles);
  if (!effective.has(action)) return { effect: "Deny" };

  const assigned = principal.assignedCourseIds.has(course.id);
  const isOwner = course.ownerId === principal.userId;

  switch (action) {
    case "course:read":
      return {
        effect:
          course.status === "published" || assigned || isOwner
            ? "Permit" : "Deny",
      };

    case "course:update_content":
      return {
        effect:
          course.status === "draft" && (assigned || isOwner)
            ? "Permit" : "Deny",
      };

    case "course:publish":
      return {
        effect:
          course.status === "approved" &&
          course.approvalValid &&
          assigned
            ? "Permit" : "Deny",
      };

    case "course:archive":
      return {
        effect:
          course.status === "published" && assigned
            ? "Permit" : "Deny",
      };

    // Các action membership cần policy trên membership/tenant,
    // không đánh giá bằng resource Course.
    default:
      return { effect: "Deny" };
  }
}
```

Hàm này minh họa **RBAC hierarchy + ABAC + tenant/object scope**. Trong thực tế, `assignedCourseIds` nên lấy từ nguồn quan hệ được xác minh, không từ body. Policy đọc course chưa được phát hành hoặc quyền archive có thể khác theo sản phẩm; các điều kiện trong ví dụ là quy tắc minh họa chứ không phải quy chuẩn.

**Một role senior không bỏ qua điều kiện của action kế thừa.** Ví dụ `course_manager` kế thừa `course:publish` từ `course_publisher`, nhưng vẫn chỉ được publish course đã duyệt và nằm trong phạm vi phân công. Hierarchy tạo **permission ứng viên**, không miễn trừ resource checks.

### Xử lý graph không hợp lệ

Ví dụ `expandRoles` ném lỗi nếu graph có chu trình. PEP không được bắt lỗi rồi mặc định cho phép. Policy service không đánh giá được quyền thì nên **fail closed**; đối với API có thể trả lỗi dịch vụ và ghi audit, không thực thi hành động.

Các hệ thống hỗ trợ `Permit`, `Deny`, `NotApplicable` hoặc `Indeterminate` cần chính sách kết hợp rõ: **không có Permit hợp lệ** không được xem như được phép.

## 13. PEP tại server và điểm ghi: không chỉ kiểm tra role một lần

Giả sử An giữ `course_manager` ở tenant A và gọi API xuất bản `course-42`. Server phải thực hiện:

1. Xác thực An và xác minh membership ở tenant A.
2. Lấy assigned roles trong **tenant A**, không gộp role từ tenant B.
3. Tính effective permissions qua graph đang có hiệu lực.
4. Xác định action từ handler: `course:publish`.
5. Tải course và các thuộc tính approval, status, tenant, assignment.
6. PDP quyết định có `Permit` không; PEP chặn trước khi ghi nếu không có Permit.
7. Tại thời điểm ghi, kiểm tra lại các bất biến quyền, trạng thái và version bằng transaction/guard.
8. Chỉ phát event `CoursePublished` sau khi cập nhật hợp lệ; ghi audit quyết định và kết quả.

Ví dụ rút gọn:

```ts
async function publishCourse(
  req: RequestContext,
  res: ResponseContext,
) {
  const subject = await principalRepository.loadForTenant(
    req.authenticatedUserId,
    req.trustedTenantContext.tenantId,
  );
  if (!subject) return res.sendStatus(403);

  const course = await courseRepository.findByIdAndTenant(
    req.params.courseId,
    subject.tenantId,
  );
  if (!course) return res.sendStatus(404);

  let decision: Decision;
  try {
    decision = decideCourseAction(subject, "course:publish", course);
  } catch {
    // Ví dụ graph hoặc PDP lỗi: không dùng fallback Allow.
    await auditAuthorizationFailure(req, "ROLE_GRAPH_INVALID");
    return res.sendStatus(503);
  }

  if (decision.effect !== "Permit") {
    await auditDenied(req, "course:publish", course.id);
    return res.sendStatus(403);
  }

  // Repository PHẢI xác minh lại membership/role hierarchy,
  // tenant, assignment, approval, status và version ngay tại
  // transaction ghi (hoặc cơ chế nhất quán tương đương).
  const result = await courseRepository.publishWithGuards({
    actorId: subject.userId,
    tenantId: subject.tenantId,
    courseId: course.id,
    expectedVersion: course.version,
    requiredAction: "course:publish",
  });

  if (result === "forbidden") return res.sendStatus(403);
  if (result === "conflict") return res.sendStatus(409);

  await auditApplied(req, "course:publish", course.id);
  return res.sendStatus(204);
}
```

Các interface/repository/audit chỉ minh họa, cần hiện thực thật. Một hàm có tên `publishWithGuards` **không an toàn chỉ vì tên gọi**: nó phải thực sự giữ điều kiện role hiện hành, graph version, tenant, assignment, approval và status khi commit. Nếu role được thu hồi hoặc approval bị hủy sau khi PDP cho phép, thao tác không được vượt quy tắc hiệu lực đã định.

### Phòng lỗi TOCTOU

```text
t0: An có role course_manager; course-42 approved.
t1: PDP Permit cho action course:publish.
t2: Admin thu hồi role hoặc hủy approval của course-42.
t3: Request cũ cập nhật course-42 thành published.
```

Đây là lỗi **time-of-check/time-of-use** nếu cập nhật ở `t3` không kiểm tra lại. Một SQL guard đơn giản có thể giới hạn một phần:

```sql
UPDATE courses
SET status = 'published',
    version = version + 1
WHERE id = :course_id
  AND tenant_id = :trusted_tenant_id
  AND status = 'approved'
  AND version = :expected_version;
```

Câu SQL chưa kiểm tra role, approval hoặc assignment; các điều kiện còn lại phải được thực thi ở cùng cơ chế nhất quán. Kiểm tra số hàng cập nhật và không phát event thành công khi transaction không áp dụng.

### Không mở toàn bộ dữ liệu vì có effective permission `read`

Quyền `course:read` không đương nhiên cho phép xem dữ liệu của mọi tenant, nội dung riêng tư, email học viên hoặc điểm cá nhân. Với API list/search, PEP và tầng truy vấn phải áp ràng buộc hàng/cột, không chỉ kiểm tra role một lần rồi trả toàn bộ database.

## 14. Role hierarchy và những thao tác quản trị đặc quyền

Việc tạo/sửa cạnh hierarchy cũng là **admin action**:

```text
role_hierarchy:add_edge
role_hierarchy:remove_edge
role_permissions:assign
role_permissions:revoke
role_assignment:grant
role_assignment:revoke
```

Một tenant admin có thể được phép gán role trong tenant mình nhưng không nhất thiết được phép sửa role hierarchy toàn hệ thống. Cần tách **quyền cấp role** khỏi **quyền thay đổi nội dung của role** và **quyền sửa quan hệ kế thừa**.

Ví dụ rủi ro:

- Người dùng có quyền gán `course_viewer`, nhưng được phép sửa cạnh để viewer kế thừa editor. Người này gián tiếp cấp quyền editor cho mọi viewer.
- Người dùng có quyền chỉnh role trong tenant A nhưng tạo cạnh sang role quản trị toàn hệ thống.
- Tenant admin được gán role senior có khả năng cấp chính role senior cho người khác, gây **tự nhân rộng đặc quyền**.
- Một người sửa trực tiếp permission ở role junior để toàn bộ role senior thừa hưởng khả năng export dữ liệu nhạy cảm.

### Quy tắc quản trị an toàn

- Chỉ người có quyền PAP phù hợp mới thay graph/permission.
- Kiểm tra **tác động quyền hiệu lực** sau khi thêm/xóa cạnh.
- Tôn trọng namespace/tenant, tránh gắn role khác phạm vi.
- Kiểm tra ràng buộc SoD và giới hạn ủy quyền (*delegation ceiling*).
- Không cho người quản trị tự tạo ra đặc quyền vượt thẩm quyền được ủy nhiệm.
- Yêu cầu phê duyệt độc lập/MFA cho thay đổi rủi ro cao khi chính sách yêu cầu.
- Audit actor, cạnh/permission thay đổi, các role/user bị ảnh hưởng, policy version và kết quả.

Cấp role senior cho một user có thể đồng nghĩa cấp **nhiều action kế thừa**. Vì vậy API gán role phải xét role đích và tập effective permissions, không chỉ kiểm tra tên role có nằm trong danh sách ký tự được phép.

## 15. Audit, cache và thu hồi quyền trong hierarchy

### Audit effective role theo cách có thể giải thích

Một quyết định có thể được ghi nhận:

```json
{
  "timestamp": "2026-11-28T09:30:00Z",
  "actorId": "user-17",
  "tenantId": "tenant-A",
  "action": "course:publish",
  "resourceType": "course",
  "resourceId": "course-42",
  "assignedRoles": ["course_manager"],
  "matchedRole": "course_publisher",
  "inheritedVia": ["course_manager", "course_publisher"],
  "policyVersion": "rbac-hierarchy-v4",
  "authorizationDecision": "Permit",
  "executionOutcome": "Applied",
  "traceId": "req-abc123"
}
```

Đây là bản ghi minh họa. Với hệ thống nhạy cảm, cần giới hạn dữ liệu trong log, kiểm soát ai được đọc, bảo vệ tính toàn vẹn và không ghi token/secret. Trường `matchedRole` hữu ích để giải thích tại sao user có quyền, nhưng không thay thế điều kiện object/tenant và audit kết quả thực tế.

### Cache effective permissions

Tính closure mỗi request có thể gây chi phí khi graph lớn. Cache được, nhưng khóa và thời gian hiệu lực cần xét ít nhất:

- **Role assignments theo tenant** của subject.
- **Phiên bản hierarchy graph** và permission mapping.
- Thời hạn grant và event thu hồi role.
- Nếu cache cả quyết định, thêm action, resource, context và các thuộc tính ảnh hưởng như owner/status.

Khi graph đổi, mọi cached effective permissions liên quan có thể trở nên sai. Một policy mới thu hồi quyền nhưng một instance còn cache cũ có thể tiếp tục cho `Permit`. Cần thiết kế invalidation/versioning, TTL phù hợp và cam kết hiệu lực đặc quyền rõ ràng.

### Thu hồi đúng nguồn

Nếu An được gán cả `course_manager` và `course_publisher`, gỡ role manager **không đồng nghĩa** An mất quyền publish, vì còn assignment publisher trực tiếp. Cần tính lại **tổng quyền hiệu lực** qua tất cả role còn hiệu lực.

Tương tự, nếu gỡ permission `course:publish` khỏi `course_manager` trong khi permission thực tế đến từ `course_publisher` được kế thừa, quyền vẫn còn. Phải sửa nguồn permission hoặc cạnh hierarchy phù hợp, có cân nhắc tới các user khác.

**Quyền đã thu hồi trên PAP chưa chắc đã hết hiệu lực ở mọi API/job/token/cache**. Phải theo dõi và kiểm thử đường thực thi thực tế.

## 16. Lỗ hổng thường gặp khi sử dụng role hierarchy

### 16.1. Đảo chiều kế thừa

Cấu hình cho `course_viewer` kế thừa `course_editor` thay vì editor kế thừa viewer. Viewer bất ngờ có quyền cập nhật. **Khắc phục:** chuẩn hóa ý nghĩa senior/junior, review graph bằng ma trận effective permissions.

### 16.2. Dùng role cao nhất như quyền toàn năng

Code kiểm tra `isAdmin` rồi cho mọi action, mọi tenant. Thực tế admin quản lý membership không mặc nhiên có quyền xem điểm hay tải toàn bộ tài liệu. **Khắc phục:** action cụ thể và scope tenant/object, không coi hierarchy là “superuser ladder”.

### 16.3. Gộp role xuyên tenant

An có manager ở A, viewer ở B; code cộng role thành một tập toàn tài khoản rồi cho An publish course B. **Khắc phục:** resolve membership và roles **trong tenant của resource**.

### 16.4. Bỏ qua điều kiện ABAC

Course manager thừa hưởng `course:publish`, handler cho publish mọi course dù chưa approved. **Khắc phục:** quyền kế thừa chỉ là điều kiện RBAC; PDP vẫn kiểm tra trạng thái/approval/assignment.

### 16.5. Chu trình hoặc tham chiếu role không hợp lệ

Graph editor → viewer → editor gây recursion hoặc quyền lan ngược. **Khắc phục:** validate DAG khi PAP lưu policy; fail closed khi không đánh giá được graph.

### 16.6. Phá SoD bằng role senior

Role manager kế thừa cả role proposer và approver; người giữ manager tự đề xuất rồi tự duyệt. **Khắc phục:** kiểm tra SoD trên effective roles, phân tách nhiệm vụ và ràng buộc người duyệt khác người đề xuất.

### 16.7. Thay junior role mà không đánh giá tác động

Thêm `report:export_all` vào viewer, làm editor/publisher/manager đều có quyền export qua kế thừa. **Khắc phục:** impact analysis, review permission diff và test hồi quy trước khi phát hành.

### 16.8. Cache role closure quá lâu

Đã gỡ cạnh kế thừa hoặc thu hồi role, nhưng PDP vẫn dùng closure cũ. **Khắc phục:** versioning, invalidation, kiểm tra hiệu lực hiện tại cho action nhạy cảm.

### 16.9. Chỉ bảo vệ UI

Giao diện ẩn nút archive của viewer, nhưng API `POST /courses/42/archive` chỉ kiểm tra người dùng đã đăng nhập. **Khắc phục:** PEP ở server đánh giá action và resource thực tế.

### 16.10. Service account hoặc job dùng role quá rộng

Worker nhận một boolean `isAuthorized=true` từ queue và tự xuất bản dù quyền người gửi đã mất. **Khắc phục:** kiểm tra ủy nhiệm, action, tenant và chính sách ở điểm thực thi; không dùng service account như đường vòng.

## 17. Ma trận kiểm thử hierarchy và quyền hiệu lực

Với graph ví dụ ở phần 2, trước hết kiểm tra **quyền ở cấp role**:

| Role được gán | `course:read` | `course:update_content` | `course:publish` | `course:archive` | `membership:invite` |
| --- | --- | --- | --- | --- | --- |
| `course_viewer` | Có | Không | Không | Không | Không |
| `course_editor` | Có | Có | Không | Không | Không |
| `course_publisher` | Có | Không | Có | Không | Không |
| `course_manager` | Có | Có | Có | Có | Không |
| `tenant_admin` | Không | Không | Không | Không | Có |

Sau đó kiểm tra **quyết định trên resource/context**:

| Subject | Action | Resource/context | Kỳ vọng |
| --- | --- | --- | --- |
| Editor tenant A, owner | `course:update_content` | Course A, `draft` | `Permit` |
| Editor tenant A, không owner/không assigned | `course:update_content` | Course A, `draft` | `Deny` |
| Manager tenant A, assigned | `course:publish` | Course A, `approved` và approval hợp lệ | `Permit` |
| Manager tenant A, assigned | `course:publish` | Course A, `draft` | `Deny` |
| Manager tenant A | `course:publish` | Course tenant B | `Deny` |
| Publisher tenant A | `course:update_content` | Course A, `draft` | `Deny` |
| Tenant admin A | `course:publish` | Course A bất kỳ | `Deny` theo graph ví dụ |
| Viewer tenant A | `course:archive` | Course A | `Deny` |
| User vừa bị thu hồi manager | `course:archive` | Course A | Từ chối theo cam kết hiệu lực thu hồi |

### 17.1. Unit test cho closure

Ví dụ bằng cú pháp gần TypeScript:

```ts
const manager = effectiveActions(["course_manager"]);
expect(manager.has("course:read")).toBe(true);
expect(manager.has("course:update_content")).toBe(true);
expect(manager.has("course:publish")).toBe(true);
expect(manager.has("course:archive")).toBe(true);

const editor = effectiveActions(["course_editor"]);
expect(editor.has("course:read")).toBe(true);
expect(editor.has("course:publish")).toBe(false);

const tenantAdmin = effectiveActions(["tenant_admin"]);
expect(tenantAdmin.has("membership:invite")).toBe(true);
expect(tenantAdmin.has("course:publish")).toBe(false);
```

Với kiểm tra chu trình, có thể tạo **bản graph thử nghiệm riêng trong test** để xác minh việc thêm cạnh ngược bị từ chối ở PAP hoặc engine load. Không sửa graph production để thử lỗi.

### 17.2. Integration test cho PDP/PEP

Test phải gửi request thật và kiểm tra **database, event, job, audit**, không chỉ HTTP status:

```text
Given: An là course_manager tại tenant A, assigned course-42, approved
When:  An POST /courses/course-42/publish
Then:  authorization thấy action kế thừa course:publish
And:   course-42 được publish nếu mọi điều kiện còn hợp lệ

Given: An là course_manager tại tenant A, chỉ viewer tại tenant B
When:  An POST /courses/course-99/publish (course-99 thuộc B)
Then:  API từ chối hoặc che giấu resource
And:   course-99 không bị thay đổi

Given: An là tenant_admin ở A, không có role nội dung
When:  An thử publish course-42
Then:  bị từ chối theo chính sách ví dụ
And:   không phát event CoursePublished

Given: một role junior được thêm action nhạy cảm
When:  policy trước/sau thay đổi được kiểm thử
Then:  liệt kê được toàn bộ role senior chịu tác động
And:   thay đổi cần review và không tự cho action mới khi chưa phê duyệt

Given: manager đã bị thu hồi và một cache PDP còn cũ
When:  An gọi archive sau thời điểm thu hồi có hiệu lực
Then:  PEP không dùng quyền đã hết hạn để cập nhật
And:   course giữ nguyên trạng thái
```

### 17.3. Các ca nên có trong pipeline policy

1. Không có chu trình, role tham chiếu hợp lệ, không có cạnh xuyên tenant trái quy tắc.
2. Hiệu lực bắc cầu đúng và các nhánh không so sánh được vẫn độc lập.
3. Diamond inheritance không nhân đôi permission hoặc lặp vô hạn.
4. SSD/DSD không bị vượt bởi role senior hoặc tổ hợp nhiều assignment.
5. Permission mới ở junior không vô tình cấp quyền nhạy cảm cho mọi senior.
6. Assignment gỡ ở một tenant không làm sai quyền của tenant khác.
7. Cache và policy rollout phản ánh thay đổi graph theo cam kết thời gian.
8. Nếu PDP/graph không thể đánh giá, PEP fail closed thay vì fallback Allow.
9. Khi role bị thu hồi giữa kiểm tra và ghi, transaction/guard không commit trái quyền.
10. Có test BOLA/IDOR bằng cách thay resource ID thuộc owner/tenant khác.

## 18. Bài tập thực hành

Một nền tảng đào tạo có những công việc:

- Người học xem khóa học công khai hoặc đã được cấp.
- Biên tập viên sửa nội dung bản nháp của khóa học được giao.
- Người xuất bản duyệt và công bố khóa học đã được phê duyệt.
- Trưởng nhóm nội dung điều phối việc chỉnh sửa và xuất bản ở các khóa học mình phụ trách.
- Quản trị viên tenant mời và gán role thấp trong tenant, không cần tự đọc hoặc sửa mọi nội dung khóa học.

Hãy thực hiện:

1. **Thiết kế role graph** gồm ít nhất `course_viewer`, `course_editor`, `course_publisher`, `course_manager` và `tenant_admin`. Đánh dấu hướng **senior → junior** và giải thích vì sao admin không nhất thiết kế thừa content manager.
2. **Lập bảng direct permissions và effective permissions** cho từng role. Thử thêm một permission nhạy cảm vào viewer và chỉ ra mọi role senior bị ảnh hưởng.
3. **Tạo chính sách theo subject–action–resource–context** cho cập nhật nội dung, xuất bản và mời thành viên, kèm tenant, owner/assignment, status, approval.
4. **Thêm ràng buộc SoD:** người tạo đề xuất xuất bản không được tự duyệt đề xuất của chính mình. Kiểm tra role senior có thể kế thừa các role xung đột hay không.
5. **Viết một hàm tính closure** phát hiện chu trình và một hàm quyết định dựa trên quyền hiệu lực + ABAC.
6. **Thiết kế kiểm thử**: đúng tenant, khác tenant, owner khác, course chưa duyệt, role viewer đột ngột có quyền publish, thay graph tạo chu trình, thu hồi role khi request đang chờ.
7. **Viết mẫu audit** thể hiện assigned role, nguồn permission kế thừa, resource, tenant, policy version, quyết định và kết quả thực thi.

**Tự đánh giá:** An là `course_manager` ở tenant A và `course_viewer` ở tenant B. Vì manager kế thừa publisher, An có được xuất bản course tenant B không? **Không**: role manager chỉ có trong tenant A. Kế thừa permission không mở rộng phạm vi assignment sang tenant khác, và quyết định cuối cùng vẫn cần xét trạng thái course và điều kiện nghiệp vụ.

## Ghi nhớ

**Role hierarchy cho phép role senior kế thừa permission của role junior**, qua quan hệ bắc cầu và có thể nhiều nhánh. Nó giảm lặp cấu hình RBAC nhưng **không tạo ra một “thang quyền admin toàn năng”**. Phải tách role quản trị với role nghiệp vụ khi nhiệm vụ khác nhau, validate đồ thị không có chu trình, đánh giá ảnh hưởng của quyền junior lên senior và bảo vệ ràng buộc SoD. Khi ra quyết định thật, hệ thống vẫn phải lấy **assignment ở đúng tenant**, tính effective permissions, kiểm tra ABAC/quyền cấp đối tượng theo **subject–action–resource–context** và thực thi bằng PEP tại server với guard, audit và kiểm thử.
