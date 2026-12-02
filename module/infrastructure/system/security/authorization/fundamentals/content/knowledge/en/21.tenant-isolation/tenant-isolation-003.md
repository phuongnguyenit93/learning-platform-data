# Tenant-aware policy: thiết kế chính sách phân quyền nhận biết tenant

## Mục tiêu học tập

Trong ứng dụng **multi-tenant**, nhiều tổ chức cùng sử dụng một nền tảng nhưng phải được bảo vệ bởi **ranh giới truy cập độc lập**. Một người có role `admin` ở tenant A không mặc nhiên được đọc dữ liệu, gán role hoặc xuất báo cáo ở tenant B. Tương tự, một người được phép `course:publish` trên khóa học thuộc A không được dùng permission đó cho khóa học B chỉ bằng cách thay ID trong URL.

**Tenant-aware policy** là chính sách authorization **đánh giá quyền trong phạm vi tenant cụ thể**, gắn **subject–action–resource–context** với danh tính tenant, membership/role tại tenant đó, quan hệ với tài nguyên, điều kiện nghiệp vụ và các quy tắc chung không được nới lỏng. Chính sách này tạo cơ sở quyết định; cơ chế cách ly dữ liệu và PEP thực thi quyết định mới biến nó thành bảo vệ thực tế.

Bài thuộc chương **Tenant isolation** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Ta thực hành cách kết hợp RBAC, ABAC, quyền cấp đối tượng, tenant scope, policy management, kiểm toán và kiểm thử truy cập.

Sau bài này, bạn có thể:

1. Giải thích khác biệt giữa **tenant-aware authorization**, phân vùng dữ liệu vật lý và chỉ lọc tenant ở frontend.
2. Xây dựng policy có **membership và role theo tenant**, không gộp role toàn tài khoản.
3. Phân biệt **tenant được yêu cầu**, **tenant authoritative của resource** và **tenant membership có hiệu lực**.
4. Phối hợp chính sách cấp nền tảng, tenant, đối tượng và field mà không cho tenant tự nới lỏng ranh giới bắt buộc.
5. Thiết kế PIP/PDP/PEP, query guard, transaction guard, RLS và kiểm soát export/download.
6. Xử lý tạo mới, danh sách, tài nguyên ảo, group sharing, worker và trường hợp quản trị xuyên tenant.
7. Viết ma trận kiểm thử **cross-tenant BOLA/IDOR**, role leakage, cache sai khóa và các lỗi fail-open/TOCTOU.

## 1. Tenant là gì và “tenant-aware” nghĩa là gì?

**Tenant** là một đơn vị phân chia dữ liệu và quyền quản trị trong sản phẩm, có thể là doanh nghiệp, trường học, tổ chức hoặc workspace độc lập. Một tài khoản người dùng có thể thuộc **nhiều tenant**, mỗi tenant có role và tài nguyên khác nhau.

Ví dụ:

```text
User An (user-17)
  tenant-A: role publisher, phụ trách course-42
  tenant-B: role viewer
  tenant-C: không có membership

Course:
  course-42 -> tenant-A
  course-99 -> tenant-B
```

Nếu An gọi `course:publish` trên `course-42`, policy có thể trả `Permit` nếu khóa học được duyệt. Nhưng khi An đổi ID sang `course-99`, policy phải dùng **membership viewer tại tenant B**, không lấy role publisher của A.

**Tenant-aware** nghĩa là tenant là **ngữ cảnh bảo mật có ràng buộc**, không chỉ là một trường để lọc dữ liệu trong giao diện.

### Ba khái niệm dễ nhầm

| Khái niệm | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **Tenant identification** | Request/tài nguyên đang nói về tenant nào? | Path `/tenants/A/courses/42` hoặc resource.tenantId |
| **Tenant-aware authorization** | User có được thực hiện action trên resource của tenant đó không? | Role publisher **ở A**, course thuộc A, approved |
| **Tenant isolation** | Dữ liệu và hành động ở A có bị chặn khi user chỉ có quyền ở B không? | Query, API, cache, job, storage và DB không xuyên tenant |

Policy đúng mà query SQL quên lọc tenant vẫn có thể gây lộ dữ liệu; ngược lại, filter `tenant_id` đúng **không đủ** để cho publish nếu user thiếu action. Các tầng phải phối hợp.

### Tenant ID không phải credential

`X-Tenant-Id: tenant-A` hoặc đường dẫn `/tenants/tenant-A` thường là **định danh mục tiêu** do client lựa chọn. Giá trị này có thể hợp lệ về định dạng nhưng **không chứng minh** user là member của A hay tài nguyên thuộc A.

## 2. Threat model: những đường vượt ranh giới tenant

Giả sử một nền tảng chia sẻ database nhưng có dữ liệu riêng của nhiều trường học. Một user hợp lệ ở tenant A có thể cố:

1. Thay `courseId` thành ID của course tenant B.
2. Thay header hoặc path `tenantId` để yêu cầu B.
3. Gửi `tenantId=A` trong body trong khi resource thực tế thuộc B.
4. Dùng role `publisher` ở A để gọi action của B.
5. Dùng API list/search không lọc tenant để xem course hoặc enrollment của B.
6. Truy cập export/file của B bằng ID hoặc signed URL đoán được.
7. Dùng token/cache chứa role từ tenant cũ sau khi membership bị thu hồi.
8. Tạo/cập nhật record bằng payload chứa `tenantId` của B.
9. Gửi job queue trực tiếp với `isAuthorized=true` để worker dùng quyền hạ tầng đọc tenant khác.
10. Tận dụng API quản trị “global” có điều kiện kiểm tra quá rộng để gán role ở mọi tenant.

Một số tình huống là **Broken Object Level Authorization (BOLA/IDOR)**; một số là **Broken Function Level Authorization (BFLA)** hoặc mass assignment. Tenant-aware policy phải áp trên **đúng resource, action và nơi thực thi**, không chỉ trên một endpoint.

### Bất biến an toàn

> Nếu một chủ thể không có quyền hợp lệ đối với tài nguyên thuộc tenant T, thì request của chủ thể đó **không được trả dữ liệu hoặc gây tác động trái quyền trên tài nguyên của T**, kể cả khi user là thành viên hoặc admin của tenant khác.

Đây là nguyên tắc kiểm thử xuyên API, DB, queue, object storage và các đường quản trị.

## 3. Mô hình quyết định subject–action–resource–context theo tenant

Một authorization request có thể mô tả:

```text
subject:
  userId = user-17
  authenticated = true
  activeMembership = publisher@tenant-A

action:
  course:publish

resource:
  type = course
  id = course-42
  tenantId = tenant-A
  status = approved
  version = 12

context:
  requestedTenant = tenant-A
  isAssigned = true
  approvalValid = true
  policyVersion = platform-v5 + tenant-A-v9
```

Policy ví dụ:

```text
Permit course:publish khi:
  authentication đã được xác minh
  AND membership(subject, resource.tenantId) đang active
  AND publisher ∈ roles(subject, resource.tenantId)
  AND subject được phân công phụ trách resource
  AND resource.status == approved
  AND approval còn hiệu lực
  AND requestedTenant == resource.tenantId
Ngược lại: Deny hoặc không thể đánh giá an toàn
```

**Tenant của resource** là trục đối chiếu quan trọng. Tenant user chọn trong UI chỉ giúp định tuyến/hiển thị; chính sách phải tải và xác minh tenant từ nguồn có thẩm quyền của resource hoặc parent ở thao tác tạo.

| Thành phần | Thuộc tính tenant | Nguồn nên dùng |
| --- | --- | --- |
| Subject | Membership, role theo tenant | IAM/membership service được xác minh |
| Action | Namespace/canonical action | Route/command do server xác định |
| Resource | `tenantId` và owner/assignment | Resource repository có thẩm quyền |
| Context | Active/requested tenant, approval, policy version | Server + nguồn đã xác minh |
| PEP | Tenant scope của thao tác thật | Handler/service/DB guard |

Không nên gán `Permit` bằng cách so hai giá trị `tenantId` đều đến từ body, vì user có thể tự làm cho chúng bằng nhau.

## 4. Quy trình xác định tenant context đáng tin

**Một user có thể chuyển tenant trên giao diện**. Điều này chỉ có nghĩa “user muốn thao tác trong tenant đó”, không có nghĩa quyền từ tenant trước được mang sang.

Luồng tốt:

```mermaid
flowchart TD
    A[Request chọn tenant A, resource ID] --> B[Authn: xác minh session/credential]
    B --> C[Load resource từ source-of-truth]
    C --> D{Resource thuộc tenant mục tiêu?}
    D -->|Không| X[Từ chối/che giấu resource]
    D -->|Có| E[Load membership + role của actor tại tenant resource]
    E --> F{Membership đang active?}
    F -->|Không| X
    F -->|Có| G[PDP: action + object + ABAC + policy]
    G -->|Permit| H[PEP thực thi scope/guards]
    G -->|Khác Permit| X
```

### Ba tenant ID cần đối chiếu

| Biến | Định nghĩa | Có tự chứng minh quyền không? |
| --- | --- | --- |
| `requestedTenantId` | Tenant trên URL/header/selector | **Không** |
| `resourceTenantId` | Tenant được lưu ở source-of-truth của resource | Cần xác minh tính toàn vẹn nguồn |
| `membershipTenantId` | Tenant mà actor có membership được cấp | Chỉ hợp lệ khi membership current/active |

Điều kiện thông dụng là:

```text
requestedTenantId == resourceTenantId
AND membership(userId, resourceTenantId).status == active
AND action được cấp trong scope của resourceTenantId
```

Một số endpoint không có tenant trong URL, ví dụ `GET /courses/{id}`. Khi ấy resource tenant phải được **xác định từ backend** trước khi tải membership và xét quyền. Không được suy resource thuộc “tenant hiện tại” chỉ vì session đang có tenant A.

### Tenant header do gateway cung cấp

Nếu API gateway gắn thông tin tenant được xác minh, backend chỉ nên tin nó khi **gateway xóa/ghi đè mọi header trùng tên từ client**, kết nối nội bộ có bảo vệ, không có đường gọi trực tiếp bỏ qua gateway và semantics được thống nhất. Dù vậy, tenant của tài nguyên và membership hiện hành vẫn phải được đối chiếu.

## 5. Tenant-scoped RBAC: role không phải thuộc tính toàn tài khoản

Một lỗi thường gặp:

```ts
// SAI: role của bất kỳ tenant nào được cộng thành role toàn account.
const isPublisher = user.memberships.some(
  m => m.roles.includes("publisher")
);
if (isPublisher) publishCourse(courseId);
```

Nếu An là publisher ở tenant A và viewer ở B, đoạn code sẽ cho xuất bản course B khi thiếu object/tenant guards.

### Mô hình assignment đúng

```text
(userId, tenantId) -> roles

(user-17, tenant-A) -> {publisher}
(user-17, tenant-B) -> {viewer}
(user-17, tenant-C) -> {}
```

Đối với course thuộc B, chỉ sử dụng assignment `(user-17, tenant-B)`.

| Actor | Tenant resource | Role có hiệu lực trong tenant đó | `course:publish` |
| --- | --- | --- | --- |
| An | A | publisher | Có thể Permit nếu ABAC đủ |
| An | B | viewer | Deny |
| An | C | Không có membership | Deny |
| Bình, admin A | B | Không có membership B | Deny |
| Hoa, publisher B | B | publisher | Có thể Permit nếu ABAC đủ |

Một tên role `admin` ở hai tenant có thể giống nhau nhưng **scope khác nhau**. Role hierarchy cũng phải được giới hạn: role senior trong A kế thừa permission của junior **trong scope A**, không kéo quyền sang B.

### Role expiration và suspension

Membership đã `suspended`, `revoked` hoặc `expired` không được tính như active. Nếu JWT chứa role publisher nhưng membership đã bị thu hồi, nguồn role dùng cho authorization nhạy cảm phải tuân theo **cam kết hiệu lực hiện hành**, không mặc định tin claim lâu hạn.

## 6. Kết hợp RBAC, ABAC, ReBAC và ACL dưới ranh giới tenant

Tenant-aware policy không thay thế các mô hình phân quyền khác; nó **đặt giới hạn phạm vi** cho các mô hình đó.

| Mô hình | Quyết định gì? | Cần tenant-aware thế nào? |
| --- | --- | --- |
| **RBAC** | Role có action ứng viên nào? | Role assignment thuộc tenant của resource |
| **ABAC** | Thuộc tính owner, status, approval, thời gian có thỏa? | Lấy thuộc tính đúng resource/tenant, không body giả |
| **ReBAC** | User có relation editor/viewer qua group/course? | Quan hệ và graph scope trong tenant phù hợp |
| **ACL** | Resource chia sẻ cho principal/group nào? | ACL được xác minh, không dùng grant tenant khác |
| **Field-level** | Được đọc/ghi cột nào? | Không trả dữ liệu nhạy cảm ngoài scope tenant |
| **Function-level** | Được gọi publish/export/assign role? | Chức năng phải được cấp riêng ở tenant đích |

Ví dụ giảng viên có role teacher trong A nhưng không được phân công course 42; dù role ứng viên có `course:grade`, **quan hệ đối tượng** thiếu nên phải Deny.

### Membership tenant chưa đủ để chia sẻ mọi resource

`tenant-A#member@user:an` chỉ chứng minh An có quan hệ thành viên tại A theo policy. Nó không tự cho An đọc email học viên, sửa course 42 hay xuất toàn bộ báo cáo của A. Nếu một tài nguyên công khai cho mọi member đọc, hãy **viết rule tường minh** cho `course:read_member_visible`, không dùng chung rule cho mọi action.

### Group theo tenant

Một group `teachers` ở A và `teachers` ở B phải được định danh bằng namespace/ID tách biệt. Không được kết hợp group membership hai tenant chỉ vì trùng tên.

## 7. Chính sách nền tảng, chính sách tenant và policy kết hợp

Một sản phẩm có thể cho mỗi tenant tùy chỉnh cách quản lý khóa học. Nhưng tenant không được phép xóa **các bất biến cách ly của nền tảng**.

Ví dụ ba lớp:

1. **Platform invariants:** ranh giới tenant, xác thực, cấm vượt dữ liệu tổ chức, bảo vệ action quản trị, audit bắt buộc.
2. **Tenant policy:** role nội bộ, điều kiện phê duyệt, quyền editor/publisher, mức giới hạn export trong tenant.
3. **Resource/context policy:** owner, assignment, trạng thái khóa học, field classification, thời gian và phê duyệt cụ thể.

```text
Final Permit chỉ khi:
  PlatformBoundary == Permit
  AND TenantPolicy == Permit
  AND ResourceContextPolicy == Permit
  AND mandatoryObligations có thể được thực thi
```

Đây là **semantics policy minh họa**. Không phải mọi engine tự hỗ trợ biểu thức này; phải cấu hình policy-combining và nghĩa của `Deny`, `NotApplicable`, `Indeterminate` rõ ràng.

### Tenant policy không được mở rộng quyền nền tảng

Nếu tenant A tạo custom role `content_manager`, role ấy chỉ được ánh xạ đến những action mà nền tảng cho phép tenant quản trị. Một tenant admin không được tự viết rule:

```text
allow if tenantAdmin == true  // bỏ qua mọi resource.tenantId
```

rồi làm mất ranh giới với tenant B. Việc sửa policy là **admin action** cần kiểm soát: actor, tenant, phiên bản, phê duyệt và tập quyền hiệu lực sau thay đổi.

### Cách kết hợp sai gây mở quyền

```text
Platform policy: Deny vì actor tenant A, resource tenant B.
Tenant policy:   Permit vì actor là admin tại tenant A.
Combine:        chọn bất kỳ Permit -> Permit   (SAI)
```

Nếu nền tảng có điều kiện **bắt buộc** cách ly tenant, một Permit của tenant policy **không được ghi đè** Deny đó. Với các cơ chế combining khác nhau, cần test chính xác hành vi hơn là mặc định “deny overrides” luôn có sẵn.

## 8. Policy namespace và quyền quản trị của tenant

Các tổ chức có thể tạo role cùng tên như `editor`, `analyst` hoặc `manager` nhưng mapping khác nhau. Cần biểu diễn:

```text
tenant-A:role:editor -> {course:read, course:update_content}
tenant-B:role:editor -> {course:read}
platform:role:security_operator -> {security:incident_response}
```

Một key chỉ có `roleName=editor` dễ dẫn đến **role collision**. Khi dùng custom role, nên phân biệt tenant ID và policy version.

### Giới hạn ủy quyền (delegation ceiling)

Tenant admin có thể được gán quyền `membership:assign_role` nhưng chỉ cho phép cấp những role đích trong phạm vi được ủy quyền, không được:

- Gán `platform:security_operator` hoặc role toàn hệ thống.
- Tự tạo role có permission vượt phạm vi tenant A.
- Tạo role hierarchy kế thừa role global không hợp lệ.
- Gán role cho membership tenant B.
- Tự nâng quyền qua endpoint cập nhật profile hoặc mass assignment.

Quản trị tenant không mặc nhiên đồng nghĩa **đọc mọi dữ liệu cá nhân của tenant**. Các action như `grade:read_sensitive`, `report:export_all` và `support:impersonate` cần policy riêng.

### Tách quản trị tenant khỏi quản trị nền tảng

Một account có role `platform_admin` cũng cần mô hình quyền minh bạch. Không nên viết `if (isPlatformAdmin) return Permit` trước mọi check. Quyền vận hành đa tenant có thể được thực thi qua **action, mục đích, scope, thời hạn, phê duyệt và audit riêng**, không gộp vào quyền nghiệp vụ của từng tenant.

## 9. Resource binding: tenant của đối tượng mới là dữ kiện trung tâm

Một tài nguyên có thể có nhiều ID do client cung cấp. Điều cần bảo vệ không phải tính bí mật của ID mà là **đối chiếu ID với tenant và quyền của chủ thể**.

Ví dụ:

```text
Path: /tenants/tenant-A/courses/course-99
Client header: X-Tenant-Id: tenant-A
Body: {"tenantId": "tenant-A"}

Repository:
  course-99.tenantId = tenant-B
```

Policy phải xử lý theo repository: `course-99` thuộc B, nên **không được cho dùng quyền tenant A** để truy cập. Có thể trả `404` nếu API có chủ đích che giấu sự tồn tại tài nguyên của tenant khác.

### Không để client định nghĩa owner/tenant

Một endpoint sửa khóa học không được dùng:

```ts
// SAI: client được tự đổi thuộc tính tạo ra ranh giới quyền.
await courses.update(req.params.courseId, req.body);
```

Nếu body có `tenantId` hoặc `ownerId`, lỗi **mass assignment** có thể chuyển tài nguyên sang tenant khác hoặc tạo quyền owner giả. Dùng input allowlist cho field nội dung và action riêng, được phê duyệt, nếu sản phẩm thật có nghiệp vụ chuyển quyền sở hữu/chuyển tenant.

### Chuyển tenant của resource là action đặc biệt

Không nên cho `course:change_tenant` như một field update thông thường. Nếu hỗ trợ di chuyển dữ liệu giữa tenant, phải xác định ai được phép **ở cả bên nguồn và đích**, sự đồng ý/ủy quyền, tính toàn vẹn của quan hệ phụ thuộc, file/storage, audit, data retention và transaction/compensation. Không thể chỉ sửa một cột `tenant_id` rồi cho rằng mọi ACL/job/cache đã tự đổi.

## 10. Resource chưa tồn tại: create và virtual resource

Ở thao tác `course:create`, chưa có `course.tenantId` để tải từ database. Authorization phải dựa trên **parent/collection/virtual resource đã được xác minh**.

Ví dụ:

```text
subject: user-17
action:  course:create
resource:
  kind: course_collection
  tenantId: tenant-A    # parent từ route + membership đã xác minh
context:
  departmentId: dept-2  # thuộc tenant-A
  requestedFields: title, description
```

Policy:

```text
Permit course:create khi:
  membership(user, tenant-A) active
  AND role của user trong tenant-A cho phép course:create
  AND user có quyền trên collection/department ở tenant-A
  AND server sẽ tự gán tenantId=tenant-A
  AND các field đầu vào nằm trong allowlist
```

Không dùng `{"tenantId":"tenant-B"}` trong body để tạo course mới dưới B chỉ vì client có khả năng gửi JSON. Giá trị tenant lưu ở bản ghi phải gắn với **parent/tenant đã được xác minh**, không lấy từ một claim chưa được kiểm tra.

### Create không phải permission “cho mọi tenant”

Nếu user là editor tại A, quyền `course:create` ở A không cho phép tạo course ở B. Parent/department cũng cần có tenant ID authoritative để tránh chọn một department thuộc B nhưng lại khai tenant A.

## 11. List, search, collection và query scope

Đối với API `GET /courses`, không có một course đơn lẻ để kiểm tra. Policy phải trả **scope collection** hoặc query được giới hạn theo tenant và các điều kiện hàng/cột.

Ví dụ:

```sql
SELECT id, title, status
FROM courses
WHERE tenant_id = :verified_tenant_id
  AND status = 'published'
ORDER BY id
LIMIT :limit;
```

Biến `verified_tenant_id` phải đến từ một tenant context đã được xác minh, không dùng header client mà chưa kiểm tra membership. Nếu chỉ một số course được phép thấy, còn cần lọc theo owner/assignment hoặc relation.

### Bẫy kiểm tra quyền một lần rồi trả cả collection

```ts
// SAI: có role viewer ở A không có nghĩa lấy mọi course ở DB.
if (principal.roles.has("viewer")) {
  return db.courses.findMany({});
}
```

Ngay cả khi role viewer hợp lệ, query cần lọc tenant và row-level. Đối với field nhạy cảm như email học viên, điểm chưa công bố và ghi chú nội bộ, response còn phải giới hạn **field-level authorization**.

### Pagination, count và aggregate

Một endpoint `GET /courses?tenant=A` có thể lọc danh sách đúng nhưng trả `totalCount` của toàn database hoặc aggregate gồm tenant B. Cần áp scope cho:

- Dòng dữ liệu trả về.
- Count, sum, average và pagination metadata.
- Search, filter và sort có khả năng tiết lộ thuộc tính nhạy cảm.
- Cache key và các bản export tương ứng.

**Không coi aggregate là dữ liệu tự nhiên an toàn**: những nhóm nhỏ hoặc phép truy vấn lặp có thể khiến thông tin của tenant khác bị suy ra.

## 12. Data-layer defense-in-depth: SQL, khóa ngoại và RLS

Tenant-aware policy là quyết định nghiệp vụ; **cơ chế dữ liệu** là lớp bảo vệ bổ sung để query hay repository không vô tình truy xuất chéo tenant.

### 12.1. Truy vấn theo ID và tenant

```sql
SELECT id, tenant_id, status, version
FROM courses
WHERE id = :course_id
  AND tenant_id = :verified_tenant_id;
```

Đây là ví dụ tốt khi tenant đã được xác minh. Tuy vậy, không nên dùng kết quả “không có dòng” làm lý do bỏ qua hành động nếu repository khác tải course không lọc tenant và ghi trực tiếp.

Một pattern an toàn hơn là **resource service** chỉ expose thao tác tenant-scoped, thay vì mỗi controller tự nhớ thêm filter.

### 12.2. Khóa ngoại gắn tenant

Giả sử course thuộc tenant A, assignment phải trỏ đến member và course trong **cùng tenant**. Với schema hỗ trợ, có thể dùng khóa ngoại ghép theo `(tenant_id, course_id)` và `(tenant_id, user_id)` để tránh một assignment tenant A trỏ nhầm course của B.

```sql
-- Sơ đồ khái niệm: bảng tham chiếu phải có UNIQUE/PK phù hợp.
CREATE TABLE courses (
  tenant_id TEXT NOT NULL,
  course_id TEXT NOT NULL,
  title TEXT NOT NULL,
  PRIMARY KEY (tenant_id, course_id)
);

CREATE TABLE course_assignments (
  tenant_id TEXT NOT NULL,
  course_id TEXT NOT NULL,
  user_id TEXT NOT NULL,
  PRIMARY KEY (tenant_id, course_id, user_id),
  FOREIGN KEY (tenant_id, course_id)
    REFERENCES courses(tenant_id, course_id)
);
```

Ví dụ chưa có foreign key kiểm tra membership của user trong tenant; hệ thống production cần thiết kế đầy đủ constraints, cascade/revocation và business lifecycle.

### 12.3. PostgreSQL Row-Level Security (RLS)

RLS có thể chặn query truy cập hàng tenant khác ở tầng database. Ví dụ **minh họa PostgreSQL**:

```sql
ALTER TABLE courses ENABLE ROW LEVEL SECURITY;
ALTER TABLE courses FORCE ROW LEVEL SECURITY;

CREATE POLICY course_tenant_read ON courses
  FOR SELECT
  USING (
    tenant_id =
      NULLIF(current_setting('app.tenant_id', true), '')
  );

CREATE POLICY course_tenant_update ON courses
  FOR UPDATE
  USING (
    tenant_id =
      NULLIF(current_setting('app.tenant_id', true), '')
  )
  WITH CHECK (
    tenant_id =
      NULLIF(current_setting('app.tenant_id', true), '')
  );
```

Các policy trên giả định:

- Session/transaction DB có `app.tenant_id` **đã được server xác minh** và đặt an toàn, ví dụ bằng `SET LOCAL` trong transaction có kiểm soát.
- Application DB role không phải superuser, không có `BYPASSRLS`, và quyền của table owner/RLS đã được xem xét.
- Pooling không làm rò cấu hình tenant từ request trước sang request sau.
- Những lệnh/cấu trúc SQL thực tế đang được RLS áp như mong đợi.

**Lưu ý về policy combining trong PostgreSQL:** nhiều RLS policy *permissive* áp cho cùng một lệnh thường được kết hợp theo **OR**. Một policy khác cho phép rộng hơn có thể làm hàng tenant B vẫn vượt qua, dù policy tenant ở trên đúng. Cần rà soát **toàn bộ policy áp dụng, vai trò DB và cách kết hợp permissive/restrictive**, đồng thời kiểm thử bằng account ứng dụng thực tế. Khi muốn điều kiện tenant là bắt buộc, phải thiết kế cấu hình RLS bảo đảm nó không bị một policy permissive khác mở rộng.

**Điểm đặc biệt quan trọng:** một giá trị session setting tự đặt được bởi app DB role **không chứng minh membership người dùng cuối**. RLS với `app.tenant_id` chỉ an toàn nếu **tầng server kiểm soát dữ liệu đưa vào setting** và người dùng không thể tùy ý chạy SQL dưới tài khoản đó. Nếu ứng dụng có SQL injection, client có thể lợi dụng những khả năng của tài khoản DB; RLS không thay thế việc ngăn SQL injection và phân tách quyền database.

RLS cũng **không tự cấp function-level permission** như `course:publish` hay field-level restriction như `grade:read_private`. Nó là một lớp giới hạn hàng được phép truy cập.

## 13. TypeScript: mô hình tenant-aware policy

Ta minh họa hai action nhạy cảm:

- `course:publish`: publisher trong đúng tenant, được phân công course đã duyệt.
- `membership:assign_role`: tenant admin có quyền gán role thấp (`viewer` hoặc `editor`) cho membership **trong chính tenant**.

Đây là **policy ví dụ để học**, không phải chính sách của mọi sản phẩm. Các repository, request và audit là interface giả định; TypeScript type **không tự làm dữ liệu trở nên đáng tin**.

### 13.1. Kiểu dữ liệu và command

```ts
type TenantRole =
  | "viewer"
  | "editor"
  | "publisher"
  | "tenant_admin";

type VerifiedSession = {
  userId: string; // Chỉ authentication layer tạo sau xác minh.
};

type TenantMembership = {
  userId: string;
  tenantId: string;
  status: "invited" | "active" | "suspended" | "revoked";
  roles: readonly TenantRole[];
  expiresAtMs: number | null;
  revision: number;
};

type VerifiedActor = {
  userId: string;
  tenantId: string;
  roles: ReadonlySet<TenantRole>;
  membershipRevision: number;
  assignedCourseIds: ReadonlySet<string>;
};

type Course = {
  id: string;
  tenantId: string;
  status: "draft" | "approved" | "published";
  approvalValid: boolean;
  version: number;
};

type TargetMembership = {
  userId: string;
  tenantId: string;
  status: "active" | "suspended";
  version: number;
};

type TenantCommand =
  | { action: "course:publish"; resource: Course }
  | {
      action: "membership:assign_role";
      resource: TargetMembership;
      requestedRole: TenantRole;
    };

type Decision =
  | { effect: "Permit" }
  | { effect: "Deny"; reason: string };
```

`VerifiedSession` phải đến từ authentication; role theo tenant được tải từ membership source, không tin `roles` trong JSON body. `requestedRole` là **giá trị đề nghị** cần validation và xét delegation ceiling; việc có một string hợp lệ không đồng nghĩa được cấp role đó.

### 13.2. Tải actor theo tenant của tài nguyên

```ts
async function loadActorForTenant(
  session: VerifiedSession,
  tenantId: string,
): Promise<VerifiedActor | null> {
  const membership = await membershipRepo.findCurrent(
    session.userId,
    tenantId,
  );
  if (!membership) return null;

  const now = Date.now();
  if (
    membership.userId !== session.userId ||
    membership.tenantId !== tenantId ||
    membership.status !== "active" ||
    (membership.expiresAtMs !== null &&
      membership.expiresAtMs <= now)
  ) {
    return null;
  }

  // Assignment là dữ liệu server-side trong đúng tenant.
  const assignedCourseIds = await assignmentRepo
    .activeCourseIdsForUser(session.userId, tenantId);

  return {
    userId: session.userId,
    tenantId,
    roles: new Set(membership.roles),
    membershipRevision: membership.revision,
    assignedCourseIds: new Set(assignedCourseIds),
  };
}
```

Nếu membership source/PIP timeout, code gọi phải **xử lý lỗi kỹ thuật theo hướng fail closed**, không tạo membership publisher mặc định. Nếu assignment repository trả ID của tenant khác do dữ liệu hỏng, repository/PIP cần bảo đảm các bản ghi assignment đều gắn tenant đúng; không chấp nhận source mâu thuẫn.

### 13.3. PDP kiểm tra function + tenant + resource

```ts
function decideTenantCommand(
  actor: VerifiedActor,
  command: TenantCommand,
): Decision {
  if (command.resource.tenantId !== actor.tenantId) {
    return { effect: "Deny", reason: "CROSS_TENANT" };
  }

  switch (command.action) {
    case "course:publish": {
      const course = command.resource;
      const allowed =
        actor.roles.has("publisher") &&
        actor.assignedCourseIds.has(course.id) &&
        course.status === "approved" &&
        course.approvalValid;

      return allowed
        ? { effect: "Permit" }
        : { effect: "Deny", reason: "NOT_ELIGIBLE_TO_PUBLISH" };
    }

    case "membership:assign_role": {
      const allowedTargets: ReadonlySet<TenantRole> =
        new Set(["viewer", "editor"]);

      const allowed =
        actor.roles.has("tenant_admin") &&
        command.resource.status === "active" &&
        allowedTargets.has(command.requestedRole);

      return allowed
        ? { effect: "Permit" }
        : { effect: "Deny", reason: "ROLE_TARGET_NOT_DELEGABLE" };
    }

    default:
      return { effect: "Deny", reason: "UNKNOWN_ACTION" };
  }
}
```

PDP ở đây là pure function, giả định input do backend kiểm chứng. Nó không xử lý **global support exception**, content field permission hoặc gán role đa giá trị: các nghiệp vụ đó phải có policy và command riêng.

Bảo đảm chính sách nền tảng **không cho tenant tự nâng quyền** vẫn cần được áp tại tầng policy composition/tenant role definition. Trong sản phẩm có custom role, không chỉ kiểm tra tên `editor` mà cần kiểm tra **effective permissions** của role đích.

## 14. PEP tại API: phân biệt tenant được yêu cầu và tenant thực tế

Handler xuất bản minh họa:

```ts
async function publishCourse(
  req: RequestContext,
  res: ResponseContext,
) {
  const session = await authn.requireVerifiedSession(req);
  if (!session) return res.sendStatus(401);

  let course: Course | null;
  let actor: VerifiedActor | null;

  try {
    // Resource ID do client chọn chỉ là mục tiêu.
    course = await courseRepo.findById(req.params.courseId);
    if (!course) return res.sendStatus(404);

    // Tenant trên URL phải khớp tenant nguồn của resource.
    if (course.tenantId !== req.params.tenantId) {
      return res.sendStatus(404);
    }

    // Membership được giải quyết trong tenant của resource,
    // không dùng role của tenant khác trong session.
    actor = await loadActorForTenant(session, course.tenantId);
  } catch {
    await auditAuthzUnavailable(req, "TENANT_ATTRIBUTE_SOURCE_ERROR");
    return res.sendStatus(503);
  }

  if (!actor) return res.sendStatus(404);

  const decision = decideTenantCommand(actor, {
    action: "course:publish", // Server cố định action.
    resource: course,
  });

  if (decision.effect !== "Permit") {
    await auditAuthzDenied(req, "course:publish", course.id);
    return res.sendStatus(403);
  }

  // Hợp đồng bắt buộc: kiểm tra membership/role, assignment,
  // policy version, tenant, approval, status và version tại commit.
  const result = await courseRepo.publishWithTenantGuards({
    actorId: actor.userId,
    tenantId: course.tenantId,
    courseId: course.id,
    expectedVersion: course.version,
    expectedMembershipRevision: actor.membershipRevision,
    requiredAction: "course:publish",
  });

  if (result === "forbidden") return res.sendStatus(403);
  if (result === "conflict") return res.sendStatus(409);
  if (result !== "published") return res.sendStatus(503);

  await auditAuthzApplied(req, "course:publish", course.id);
  return res.sendStatus(204);
}
```

**Đọc mã đúng bản chất:** tên `publishWithTenantGuards` hoặc truyền `expectedMembershipRevision` **không phải bảo đảm tự động**. Repository/service phải **thực sự giữ các điều kiện authorization và business state tại commit**. Nếu role, approval hoặc assignment đổi giữa lần đầu kiểm tra và lúc ghi, thao tác không được commit trái chính sách hiệu lực.

Đối với API không có tenant trên URL, bỏ so sánh với `req.params.tenantId` và lấy tenant từ resource; vẫn phải tải membership trong **tenant đó**. Với thao tác create, lấy scope từ parent/collection như phần 10.

### Không bỏ qua lỗi không xác định

Không nên viết `if (decision.effect !== "Deny") publish()`. Chỉ một `Permit` hợp lệ mới được cho đi tiếp; `NotApplicable`, `Indeterminate` và lỗi PDP/PIP phải được xử lý không có side effect trái quyền.

## 15. Transaction guard, TOCTOU và thu hồi membership

Một policy tenant-aware đúng tại thời điểm `t1` có thể bị vô hiệu hóa bởi sự kiện ở `t2`:

```text
t0: An là publisher tenant A; course-42 approved, assigned.
t1: PDP trả Permit cho course:publish.
t2: Admin thu hồi publisher hoặc hủy approval.
t3: Request cũ cập nhật course.status=published.
```

Đây là lỗi **time-of-check/time-of-use (TOCTOU)** nếu authorization chỉ được kiểm tra trước transaction.

Một SQL guard trên resource:

```sql
UPDATE courses
SET status = 'published',
    version = version + 1
WHERE id = :course_id
  AND tenant_id = :verified_tenant_id
  AND status = 'approved'
  AND version = :expected_version;
```

Câu SQL này **chưa kiểm tra role, assignment và approval hiện hành**, chỉ giới hạn trạng thái/tenant/version của row. Nếu source role/approval nằm ở database khác, phải có hợp đồng **consistency, revision, transaction/lease hoặc tái xác minh** phù hợp. Không thể chỉ nói “đã check trước đó” nếu policy yêu cầu thu hồi có hiệu lực ngay.

### Trường hợp role/tenant bị thu hồi

Nếu user bị remove khỏi tenant A, những cache, JWT role claims, job chưa chạy và WebSocket còn mở phải tuân theo **cam kết thời gian thu hồi**. Chính sách cần định nghĩa:

- Thời điểm thu hồi có hiệu lực.
- Những action phải kiểm tra real-time hoặc revision.
- TTL/cache invalidation.
- Cách chặn thao tác đang ở giữa check và commit.
- Mục nào còn có thể đọc từ lịch sử theo hợp đồng.

Không nên hứa “thu hồi tức thì” khi hạ tầng cache đọc bản cũ một thời gian không kiểm soát.

## 16. Policy version, cache và rollout theo tenant

Một nền tảng có thể triển khai policy chung `platform-v5` và policy tenant A `tenant-A-v9`. Khi một tenant thay policy, những tenant khác không nên bị ảnh hưởng ngoài thay đổi nền tảng được công bố.

### Cache cần khóa đầy đủ

```text
Không an toàn:
  cache(userId, action)

An toàn hơn theo nội dung quyết định:
  cache(
    subjectId,
    tenantId,
    action,
    resourceKind,
    resourceId,
    resourceStateRevision,
    membershipRevision,
    platformPolicyVersion,
    tenantPolicyVersion,
    contextFingerprint
  )
```

Đây là ví dụ cấu trúc khóa, không có nghĩa mọi chính sách đều cần đúng từng field. **Bất kỳ thuộc tính nào ảnh hưởng kết quả đều phải được phản ánh hoặc invalidated**, bao gồm owner, approval, group relation và hạn hiệu lực.

Một `Permit` cache cho `course-42` ở tenant A không được tái dùng cho `course-99` ở B. Cache response của publisher cũng không được tái dùng cho viewer nếu chứa dữ liệu vượt quyền.

### Triển khai theo phiên bản

- So sánh effective permissions trước/sau policy change.
- Kiểm tra tenant customization không mở quyền vượt platform invariants.
- Có audit cho actor tạo, reviewer, thời điểm activate.
- Kiểm thử instance/worker nhận policy version đúng.
- Có chiến lược rollback **không vô tình phục hồi quyền đã bị thu hồi vì sự cố**.
- Xác định phản hồi khi PAP/PDP hoặc policy bundle gặp sự cố.

**Tenant policy không được tự “chọn” một phiên bản cũ cho phép rộng hơn** khi bản mới không khả dụng.

## 17. Truy cập xuyên tenant hợp lệ: ngoại lệ phải tường minh

Một số sản phẩm cho phép **chia sẻ tài liệu giữa hai tenant** hoặc một đội support thực hiện xử lý theo vụ việc. Đó không phải lý do bỏ qua tenant boundary.

### External collaboration

Một mô hình an toàn có thể dùng:

```text
share:
  ownerTenant = tenant-A
  guestPrincipal = user-17@tenant-B
  resource = document-42
  allowedActions = {document:read}
  expiresAt = ...
  revoked = false
```

PDP phải kiểm chứng **chứng cứ chia sẻ cụ thể**, action, resource, owner tenant, guest principal, thời hạn và việc thu hồi. Một link mời hoặc share token sai scope không được dùng để sửa/xóa tài nguyên.

### Platform support và break-glass

Nếu đội vận hành được phép truy cập tenant khác trong tình huống hỗ trợ hoặc khẩn cấp, nên có action/phạm vi riêng, ví dụ `support:read_ticket_scoped_data`, kèm:

- Operator/workload đã được xác thực mạnh.
- Ticket/case hợp lệ, mục đích và phạm vi tenant/resource.
- Thời hạn, mức quyền tối thiểu, approval khi chính sách yêu cầu.
- Audit truy cập và giám sát bất thường.
- Không tự biến support role thành tenant admin vĩnh viễn.

**Ngoại lệ là một policy được review**, không phải `if (isInternal) return true`.

## 18. Worker, job, queue và export/download

Tenant isolation có thể vỡ sau khi HTTP handler đã được bảo vệ.

Ví dụ một user yêu cầu xuất báo cáo tenant A, nhưng worker nhận:

```json
{
  "actorId": "user-17",
  "tenantId": "tenant-A",
  "dataset": "all-enrollments",
  "isAuthorized": true,
  "columns": ["studentId", "email", "grade"]
}
```

**Không tin** `isAuthorized=true` trong message. Worker chạy bằng service credential có thể truy cập nhiều tenant, nên dễ trở thành **confused deputy** nếu không giữ authorization của người yêu cầu.

### Kiểm tra ở các giai đoạn

| Giai đoạn | Kiểm tra |
| --- | --- |
| Enqueue `report:export` | Actor có quyền action, dataset, row/field scope trong tenant? |
| Worker bắt đầu | Job có ủy nhiệm tin cậy, scope, TTL và hiệu lực còn phù hợp? |
| SQL/ORM | Query chỉ lấy rows/columns thuộc tenant và assignment được cấp |
| Tạo file | File gắn tenant, owner, classification và retention |
| Download `report:download` | Người tải còn quyền với **file cụ thể**, hoặc capability đúng scope/thời hạn |
| Callback/webhook | Không gửi dữ liệu tenant A vào endpoint tenant B ngoài policy |

Nếu job được enqueue lúc user còn quyền nhưng thực thi sau khi membership bị thu hồi, hệ thống phải có một chính sách rõ: **đánh giá lại**, **ủy nhiệm có giới hạn** hoặc **hủy job**. Không mặc định tất cả job đều được chạy vô hạn bằng quyền tại lúc enqueue.

### Storage prefix không phải authorization

Một key như `tenant-A/reports/file-77.csv` giúp tổ chức dữ liệu nhưng không chứng minh ai được tải nó. Object storage permission, signed URL, download gateway và file ownership vẫn cần được thiết kế theo tenant và thời hạn.

## 19. Các điểm vào phải giữ cùng tenant-aware policy

| Đường vào | Rủi ro phổ biến | Yêu cầu bảo vệ |
| --- | --- | --- |
| REST GET/PATCH/POST | Header/path tenant giả, object ID bị đổi | Resolve tenant resource, member, action |
| GraphQL | Mutation/nested resolver bỏ tenant filter | Bảo vệ resolver và field/resource |
| WebSocket | Session role cũ sau khi chuyển tenant | Mỗi message nhạy cảm có context phù hợp |
| RPC nội bộ | Caller chỉ có service credential | Xác thực workload và ủy nhiệm user/action |
| Worker/queue | Message giả tenant, stale grant | Validate scope và trạng thái quyền |
| Batch API | Một item thuộc B trong batch A | Xét từng object hoặc all-or-nothing policy |
| CLI/support tool | Admin toàn hệ thống không giới hạn scope | Action và audit đặc thù |
| Search/index | Index chứa nhiều tenant, query quên filter | Tenant-aware search, metadata và cache |
| CDN/cache | Response private tái dùng cho tenant khác | Cache partition theo tenant/subject/scope |
| Export/download | File có ID đoán được | Quyền riêng cho file, TTL và owner tenant |

### GraphQL và DataLoader

Một GraphQL request có thể tải course theo ID thông qua DataLoader. Nếu cache của loader chỉ dùng `courseId` mà hệ thống có ID không toàn cục, hoặc context kiểm tra quyền không theo người yêu cầu, một resolver có thể tái dùng dữ liệu sai scope. Cần xem **identity of cached object**, key, request isolation và quyền ở resolver/domain.

### Batch

Nếu 10 resource được gửi để publish và có một course tenant B, kiểm tra chỉ item đầu tiên là sai. Quy định **all-or-nothing** hoặc **per-item** và chứng minh không object trái quyền nào bị thay đổi hoặc bị tiết lộ ngoài scope.

## 20. Audit tenant-aware decisions

Một audit record nên trả lời **actor nào, ở tenant nào, trên resource thuộc tenant nào**, dùng role/policy phiên bản nào, và thao tác thực tế ra sao.

```json
{
  "timestamp": "2026-11-28T09:30:00Z",
  "actorId": "user-17",
  "requestedTenantId": "tenant-A",
  "resourceTenantId": "tenant-B",
  "action": "course:publish",
  "resourceType": "course",
  "resourceId": "course-99",
  "membershipScope": "tenant-A:publisher",
  "platformPolicyVersion": "platform-v5",
  "tenantPolicyVersion": "tenant-B-v3",
  "authorizationDecision": "Deny",
  "reasonCode": "CROSS_TENANT",
  "executionOutcome": "NotExecuted",
  "traceId": "req-abc123"
}
```

Đây là ví dụ. Không nên log token, secret, nội dung học viên nhạy cảm hoặc toàn bộ payload. Việc ghi metadata tenant cũng cần giới hạn người xem và giữ dữ liệu theo chính sách.

### Quyết định khác kết quả thực thi

Một request có thể được PDP Permit nhưng transaction gặp `Conflict` do role bị thu hồi trước khi commit. Audit nên ghi **Permit + Conflict**, không ghi như Applied. Trường hợp PIP lỗi cần phân biệt lỗi hạ tầng với Deny thật sự thiếu quyền.

### Những tín hiệu cần giám sát

- Tăng số `CROSS_TENANT` hoặc request liên tục đổi object ID.
- Một account dùng role từ tenant A để gọi chức năng ở B.
- Worker export rows không khớp tenant đã duyệt.
- Cache hit lấy decision/response khác tenant.
- Policy tenant mới làm tăng effective permission bất thường.
- Tác dụng DB/event vẫn xảy ra sau khi authorization từ chối.
- Độ trễ thu hồi membership vượt cam kết.

## 21. Những lỗi thiết kế tenant-aware policy thường gặp

### 21.1. Tin tenant client lựa chọn như chứng cứ

`req.headers["x-tenant-id"]` được dùng trực tiếp cho RLS/query mà không kiểm tra membership. **Khắc phục:** coi tenant ID là mục tiêu; xác minh membership và resource tenant từ nguồn tin cậy.

### 21.2. Gộp role từ mọi tenant

Một user có publisher ở A và viewer ở B, code dùng `hasRole("publisher")` toàn account. **Khắc phục:** `hasRole(user, "publisher", resource.tenantId)` với membership active.

### 21.3. Chỉ filter UI

Frontend chỉ hiện course tenant A, nhưng API `GET /courses/99` trả course B. **Khắc phục:** PEP + repository/query scope tại server.

### 21.4. Object thuộc tenant B nhưng body khai A

PDP so `req.body.tenantId == req.params.tenantId` rồi Permit. **Khắc phục:** tenant của object từ repository authoritative.

### 21.5. Custom tenant policy ghi đè invariant chung

Tenant admin tạo rule `allow all` và engine kết hợp theo “any Permit wins”. **Khắc phục:** platform boundary mandatory, tenant rules chỉ được thu hẹp/mở trong ceiling đã phê duyệt.

### 21.6. Role hierarchy vượt namespace

Role `tenant-A:manager` được cho kế thừa role platform hoặc role tenant B qua cạnh nhầm. **Khắc phục:** validate graph/scope, kiểm tra effective-permission diff trước khi activate.

### 21.7. SQL chỉ kiểm tra role, không kiểm tra tenant

Một service thấy `publisher` và gọi `UPDATE courses SET status='published' WHERE id=?`. **Khắc phục:** cả policy và DB guard buộc tenant, version, state, action.

### 21.8. Tạo resource với tenantId từ body

Editor A gửi `{"tenantId":"tenant-B"}` trong create. **Khắc phục:** gắn tenant từ parent/collection đã xác minh; cấm sửa ranh giới qua DTO.

### 21.9. Cache không partition theo tenant

Cache `Permit(user, action)` từ tenant A được dùng cho resource B. **Khắc phục:** binding đầy đủ tenant/resource/policy/revision và invalidation.

### 21.10. Worker dùng service account làm đường vòng

API đã chặn export B nhưng queue nhận job có `tenantId=B`, worker đọc toàn DB. **Khắc phục:** xác minh ủy nhiệm tại worker và query scope/field restriction.

### 21.11. Tenant admin được cấp mọi role

Một admin A tự cấp `platform_admin` hoặc vai trò của B. **Khắc phục:** delegation ceiling, self-escalation checks và role target/namespace policy.

### 21.12. Chỉ test API status, bỏ qua side effect

API trả `403` nhưng job đã enqueue hoặc DB đã cập nhật B. **Khắc phục:** negative tests phải assert **không có row/event/file/job bị tác động trái quyền**.

## 22. Ma trận kiểm thử Tenant-aware policy

Fixture minh họa:

```text
User An:
  tenant-A -> publisher; assigned course-42
  tenant-B -> viewer
  tenant-C -> no membership

User Bình:
  tenant-A -> tenant_admin

Resources:
  course-42 -> tenant-A, approved, assigned to An
  course-43 -> tenant-A, draft, assigned to An
  course-99 -> tenant-B, approved
  member-21 -> tenant-A, viewer
  member-98 -> tenant-B, viewer
```

### 22.1. Kiểm thử quyết định

| Actor | Action | Resource/condition | Kỳ vọng |
| --- | --- | --- | --- |
| An | `course:publish` | Course 42, tenant A, approved/assigned | Có thể Permit |
| An | `course:publish` | Course 43, tenant A, draft | Deny |
| An | `course:publish` | Course 99, tenant B | Deny (role ở B chỉ viewer) |
| An | `course:publish` | Course ở tenant C | Deny (không membership) |
| Bình, admin A | `membership:assign_role` | Member 21 tenant A → viewer | Có thể Permit |
| Bình, admin A | `membership:assign_role` | Member 21 → platform admin | Deny |
| Bình, admin A | `membership:assign_role` | Member 98 tenant B | Deny |
| An, publisher A | `report:export_all` | Dataset A, không có action | Deny |
| User tenant A | `course:create` | Parent thuộc tenant B | Deny |
| An | `course:publish` | Course 42, publisher đã bị thu hồi | Deny theo hiệu lực |
| An | `course:publish` | PDP/PIP timeout | Không thực thi |
| Tenant custom policy A | Mở quyền đọc tenant B | Bất kỳ resource B | Bị platform invariant chặn |

### 22.2. Kiểm thử đường API thực

```text
Given: An publisher tenant A, viewer tenant B
When:  An POST /tenants/B/courses/course-99/publish
Then:  API từ chối hoặc che giấu course
And:   course-99 không đổi, không có CoursePublished

Given: An có publisher A, course-42 approved
When:  An POST /tenants/A/courses/course-42/publish
Then:  server tải membership publisher ở A
And:   nếu approval/assignment còn hợp lệ, course được publish

Given: Bình là tenant_admin A
When:  Bình PATCH role của member-98 thuộc tenant B
Then:  API từ chối/che giấu target
And:   membership B không đổi, không có RoleAssigned

Given: User A gọi GET /tenants/A/courses?filter=all
When:  collection được trả
Then:  không có course từ tenant B
And:   totalCount/pagination cũng áp scope A

Given: Role của An tại tenant A bị thu hồi trước commit
When:  request publish đã có Permit cũ cố ghi
Then:  guard từ chối hoặc conflict theo policy
And:   không có CoursePublished
```

### 22.3. Các ca fault/concurrency

1. JWT có role publisher cũ nhưng membership A đã revoked.
2. API khác nhau sử dụng policy version khác nhau.
3. Header tenant A nhưng resource repository nói tenant B.
4. Tenant policy trả Permit nhưng platform invariant trả Deny.
5. Resource repo/PIP timeout hoặc response thiếu tenant ID.
6. Cache Permit từ A bị tái dùng cho B.
7. Batch chứa course A và course B.
8. Worker dùng service account, job thiếu ủy nhiệm hợp lệ.
9. RLS context của connection pool bị rò từ request A sang B.
10. Thay course owner/tenant/approval giữa check và commit.
11. GraphQL nested resolver và search index không lọc tenant.
12. Export file A bị download bởi viewer B.
13. Tenant admin tạo role hierarchy hướng đến permission global.
14. Invitation tenant B còn pending nhưng client đã chọn tenant B.
15. Signed share/capability expired hoặc đã revoked.

**Kết quả âm tính phải kiểm tra dữ liệu và side effect thực tế**, không chỉ HTTP status.

## 23. Ví dụ kiểm thử TypeScript / Vitest

Các đoạn sau minh họa **unit test PDP**. Những biến actor/course là fixture đã được tạo theo hợp đồng nguồn dữ liệu; integration test cần kiểm tra resolver không nhận role/tenant trực tiếp từ client.

```ts
import { expect, it } from "vitest";

const actorA: VerifiedActor = {
  userId: "user-17",
  tenantId: "tenant-A",
  roles: new Set(["publisher"]),
  membershipRevision: 8,
  assignedCourseIds: new Set(["course-42"]),
};

const courseA: Course = {
  id: "course-42",
  tenantId: "tenant-A",
  status: "approved",
  approvalValid: true,
  version: 12,
};

const courseB: Course = {
  ...courseA,
  id: "course-99",
  tenantId: "tenant-B",
};

it("permits publisher only for assigned course in own tenant", () => {
  expect(decideTenantCommand(actorA, {
    action: "course:publish",
    resource: courseA,
  }).effect).toBe("Permit");

  expect(decideTenantCommand(actorA, {
    action: "course:publish",
    resource: courseB,
  }).effect).toBe("Deny");
});

it("does not treat tenant admin as global admin", () => {
  const tenantAdminA: VerifiedActor = {
    ...actorA,
    roles: new Set(["tenant_admin"]),
  };

  expect(decideTenantCommand(tenantAdminA, {
    action: "course:publish",
    resource: courseA,
  }).effect).toBe("Deny");

  expect(decideTenantCommand(tenantAdminA, {
    action: "membership:assign_role",
    resource: {
      userId: "user-98",
      tenantId: "tenant-B",
      status: "active",
      version: 2,
    },
    requestedRole: "viewer",
  }).effect).toBe("Deny");
});
```

### Integration test phải chứng minh no-side-effect

Một fixture REST có thể gửi request bằng token thật do test auth layer phát hành, rồi so sánh:

```text
before:
  course-99.status = approved
  course-99.version = 12
  outbox CoursePublished(course-99) = 0

action:
  POST /tenants/B/courses/course-99/publish
  session An có publisher ở A, viewer ở B

after:
  status/version giữ nguyên
  không có CoursePublished mới
  không có job/email/file ngoài quyền
  audit ghi Deny hoặc che giấu resource đúng contract
```

Kiểm thử RLS nên chạy bằng **database role thực của ứng dụng**, không dùng tài khoản superuser có thể bypass RLS; đồng thời cần mô phỏng reuse connection pool giữa tenant A và B.

## 24. Bài tập thực hành

Một nền tảng đào tạo đa tenant có ba tổ chức:

```text
Tenant A:
  user An: publisher, assigned course-42
  user Bình: tenant_admin
  course-42: approved

Tenant B:
  user An: viewer
  user Hoa: editor, assigned course-99
  course-99: draft

Tenant C:
  user An: no membership
```

Hệ thống có REST, GraphQL, worker export và database PostgreSQL với nhiều tenant trong cùng bảng.

Hãy làm:

1. **Viết bảng membership theo tenant**, nêu rõ `roleName` tại tenant nào và thời hạn của grant.
2. **Thiết kế PDP input** cho `course:publish` trên course 42 và 99; phân biệt tenant trong path, tenant của resource và membership.
3. **Viết policy RBAC + ABAC** cho `course:publish`, `course:update_content` và `membership:assign_role` với assignment, approval và role đích.
4. **Thiết kế policy layering**: đâu là bất biến nền tảng không thể bị tenant policy ghi đè? Tenant A được tùy chỉnh những rule nào?
5. **Thiết kế API create/list**: tạo course trong collection tenant A, lấy danh sách có row/field scope và pagination metadata theo tenant.
6. **Thiết kế RLS/query guard**: chứng minh database app role không bypass; connection pool không giữ setting tenant của request trước.
7. **Thiết kế worker export**: phạm vi tenant, dataset/field, ủy nhiệm, thời điểm thu hồi và quyền download.
8. **Viết ít nhất 12 test** gồm cross-tenant ID, thiếu membership, role sai tenant, header giả, tenant custom rule `allow all`, cache stale, role revocation, GraphQL, batch, RLS và TOCTOU.
9. **Mẫu audit**: actor, requested tenant, resource tenant, action, policy version, decision/outcome, trace ID và reason code không lộ dữ liệu nhạy cảm.
10. **Phân tích exception hợp lệ**: nếu một document được chia sẻ cho người dùng tenant khác, bạn cần thêm chứng cứ và giới hạn nào để Permit mà không phá tenant isolation?

### Tự đánh giá

**Tình huống:** An có role `publisher` ở tenant A và `viewer` ở tenant B. Endpoint `POST /tenants/B/courses/course-99/publish` lấy role publisher từ danh sách role toàn account của An, thấy path tenant B và body `{"tenantId":"B"}` cùng khớp nên cho publish course 99.

**Đáp án:** Đây là lỗi **tenant-aware authorization**: code dùng role của tenant khác và tin tenant ID client cung cấp thay vì kiểm tra **resource tenant** cùng **membership trong tenant B**. Role publisher ở A không cho phép publish B. PEP phải tải resource source-of-truth, xác minh membership viewer của An ở B, kiểm tra action và ABAC; kết quả `Deny` và không ghi vào course 99.

## Ghi nhớ

**Tenant-aware policy không phải chỉ thêm `WHERE tenant_id = ...` hoặc cờ “active tenant” trên giao diện.** Nó là việc gắn quyền với **tenant authoritative của tài nguyên**, **membership/role còn hiệu lực trong tenant đó**, **action nghiệp vụ cụ thể** và các **điều kiện resource/context**.

Một kiến trúc vững chắc kết hợp **platform invariants + tenant policy trong giới hạn cho phép + object/field scope**, thực thi bằng **PIP/PDP/PEP**, truy vấn và transaction guard ở server, cùng RLS/cấu trúc dữ liệu hỗ trợ. Admin của tenant A không tự thành admin của B; custom policy không được nới lỏng ranh giới nền tảng; JWT/header/cache/worker không tự là bằng chứng quyền. **Fail closed, versioning, kiểm toán và kiểm thử cross-tenant/no-side-effect** là những điều kiện giúp chứng minh tenant isolation được thực thi thực sự.
