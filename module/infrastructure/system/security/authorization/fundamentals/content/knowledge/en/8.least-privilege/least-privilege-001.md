# Minimum necessary permission: cấp đúng lượng quyền tối thiểu cần thiết

## Mục tiêu học tập

**Minimum necessary permission** là cách áp dụng nguyên tắc **least privilege** (đặc quyền tối thiểu): mỗi người dùng, tài khoản dịch vụ hoặc tiến trình chỉ được cấp **những quyền cần thiết để thực hiện nhiệm vụ được giao**, trong **phạm vi tài nguyên phù hợp** và **thời gian cần thiết**. Khi nhiệm vụ thay đổi hoặc kết thúc, quyền phải được điều chỉnh hay thu hồi.

Ví dụ, người chấm bài cần xem bài nộp và ghi điểm cho các khóa học mình phụ trách. Người đó **không vì thế được phép** xuất bảng điểm của toàn bộ tenant, sửa role của giảng viên khác, xóa khóa học hay đọc dữ liệu của tenant bên cạnh. Mỗi quyền phát sinh thêm đều mở rộng khả năng lạm dụng, thiệt hại khi tài khoản bị chiếm đoạt và phạm vi lỗi khi ứng dụng có lỗ hổng.

Sau khi học bài này, bạn có thể:

1. Giải thích “quyền tối thiểu cần thiết” và phân biệt với nguyên tắc **mặc định từ chối**, xác thực danh tính và phân tách nhiệm vụ.
2. Đánh giá quyền dựa trên **subject, action, resource, context**, thay vì chỉ hỏi “người dùng có role gì?”.
3. Thiết kế quyền tối thiểu theo **hành động, đối tượng, tenant, dữ liệu, điều kiện và thời hạn** bằng RBAC kết hợp ABAC.
4. Áp dụng giới hạn quyền tại server cho API, truy vấn danh sách, tác vụ nền và tài khoản dịch vụ.
5. Xây dựng quy trình cấp/thu hồi quyền, kiểm toán và kiểm thử để phát hiện cấp quyền quá rộng hoặc thiếu thực thi.

## 1. “Minimum necessary” có nghĩa là gì?

Nguyên tắc có thể diễn đạt thành câu hỏi:

> Với công việc **cụ thể đang được thực hiện**, chủ thể cần được phép **làm chính xác những hành động nào**, **với những tài nguyên nào**, **trong điều kiện và khoảng thời gian nào**?

Một permission thường được mô hình hóa bằng tập điều kiện:

```text
Permission = (action, resource scope, conditions)
Grant      = (subject/role, permission, validity, delegation rules)

authorize(subject, action, resource, context) -> Permit | Deny
```

Một số hệ thống dùng permission như chuỗi `course:update`, số khác định nghĩa permission có kèm scope hoặc policy. Dù cách biểu diễn khác nhau, câu hỏi trọng tâm vẫn là **quyền ấy cho phép tác động gì lên dữ liệu nào**.

Ví dụ cần cấp quyền cho trợ giảng An ở tenant A:

| Phương án cấp quyền | Đánh giá |
| --- | --- |
| `platform_admin` trên toàn hệ thống | Quá rộng: cho quyền vượt tenant và nhiệm vụ |
| `tenant_admin` của A | Vẫn quá rộng: có thể quản lý thành viên, cài đặt, role |
| `teacher` toàn bộ tenant A | Có thể quá rộng nếu An chỉ phụ trách một khóa học |
| `submission:read` và `submission:grade` ở `course-42` của tenant A | Phù hợp hơn với việc chấm bài, nếu đó đúng là công việc được giao |
| Cũng cấp `grades:export_all` và `membership:assign_role` | Không cần cho công việc chấm bài thông thường |

**Quyền tối thiểu không phải “càng ít quyền càng tốt bằng mọi giá”.** Một chính sách quá hẹp có thể khiến công việc hợp lệ không thực hiện được. Mục tiêu là **đủ quyền để hoàn thành nhiệm vụ được phê duyệt, nhưng không có khả năng thừa**.

### Vì sao cần nguyên tắc này?

- **Giảm phạm vi thiệt hại:** tài khoản trợ giảng bị chiếm đoạt chỉ tác động tới tài nguyên được giao thay vì toàn bộ tenant.
- **Giảm lỗi phân quyền:** một chức năng mới không vô tình kế thừa các quyền quản trị không liên quan.
- **Tăng khả năng kiểm toán:** dễ giải thích vì sao một vai trò cần permission nào.
- **Thuận lợi khi thu hồi:** có thể gỡ một quyền hoặc một phạm vi mà không phải khóa toàn bộ tài khoản.
- **Giảm quyền tồn dư:** người chuyển nhóm hoặc kết thúc dự án không giữ mãi đặc quyền từ nhiệm vụ cũ.

Đây là một nguyên tắc thiết kế, không phải bảo đảm rằng không còn lỗ hổng. Một permission nhỏ vẫn có thể bị lạm dụng nếu API thực thi sai, bỏ qua tenant hoặc trả quá nhiều trường dữ liệu.

## 2. Phân biệt least privilege với các khái niệm liên quan

| Khái niệm | Câu hỏi chính | Quan hệ với quyền tối thiểu |
| --- | --- | --- |
| **Authentication** | Ai đang gửi yêu cầu? | Xác minh danh tính, nhưng không quyết định được phép làm gì |
| **Authorization** | Subject có được thực hiện action trên resource trong context này không? | Là nơi chính sách quyền tối thiểu được đánh giá |
| **Least privilege** | Tập quyền được cấp và sử dụng có đúng mức cần thiết không? | Nguyên tắc thiết kế và vận hành quyền |
| **Deny by default** | Nếu không tìm thấy cho phép hợp lệ, hệ thống làm gì? | Từ chối mặc định giúp không tự mở quyền thiếu khai báo |
| **Separation of duties** | Những bước nhạy cảm nào phải được thực hiện bởi các chủ thể độc lập? | Ngăn một người đồng thời có các năng lực gây xung đột |
| **Need to know** | Chủ thể có cần biết dữ liệu cụ thể để làm việc không? | Là một tiêu chí quan trọng khi giới hạn quyền đọc |
| **Defense in depth** | Có những lớp bảo vệ nào khi một lớp sai? | PEP, transaction guard, row-level security, audit hỗ trợ quyền tối thiểu |

Ví dụ: yêu cầu MFA làm tăng mức bảo đảm **authentication** cho một admin action nhưng không thay thế kiểm tra `membership:assign_role`. Một người đã qua MFA vẫn không được tự cấp role toàn hệ thống nếu chính sách không cho phép. Tương tự, áp dụng `deny by default` giúp ngăn action mới tự được phép, nhưng vẫn phải bảo đảm các role đã cấp không quá rộng.

## 3. Sáu chiều cần thu hẹp của một permission

Một hệ thống chỉ quy định “role editor có action update” chưa chắc đã thực hiện least privilege. Để biết quyền thật sự nhỏ đến đâu, cần xét đồng thời nhiều chiều:

| Chiều giới hạn | Câu hỏi | Ví dụ giới hạn tối thiểu |
| --- | --- | --- |
| **Action** | Được làm thao tác nào? | `document:comment` thay vì `document:delete` |
| **Resource/object** | Được tác động tới đối tượng nào? | Chỉ `doc-42` hoặc tài liệu được phân công |
| **Tenant/namespace** | Được làm trong tổ chức/phạm vi nào? | Tenant A, không phải mọi tenant |
| **Dữ liệu/field** | Được nhìn thấy hoặc thay đổi trường nào? | Xem điểm tổng hợp, không xuất email và điểm từng học viên |
| **Context/điều kiện** | Khi nào yêu cầu hợp lệ? | Chỉ sửa bản nháp; MFA gần đây khi xuất dữ liệu nhạy cảm |
| **Thời hạn** | Quyền có hiệu lực bao lâu? | Trong kỳ đánh giá, hết hiệu lực sau ngày được phê duyệt |

Các chiều này **phải được đánh giá cùng nhau**. Quyền `course:update` chỉ với `course-42` có thể vẫn quá rộng nếu API cho sửa cả `ownerId` hoặc `status`. Quyền `grades:export` trong tenant A vẫn có thể quá rộng nếu không giới hạn khóa học mà người dùng phụ trách.

### Ví dụ: ba cấp độ cấp quyền

Giả sử trợ giảng cần nhập nhận xét cho bài nộp của khóa học `course-42`:

```text
Cấp quá rộng:
  { action: "*", resource: "*", tenant: "*" }

Ít rộng hơn nhưng chưa đạt:
  { action: "submission:*", resource: "tenant-A/*" }

Phù hợp với nhiệm vụ:
  { action: "submission:comment",
    resource: "course-42/submissions/*",
    tenant: "tenant-A",
    conditions: { assignedTeachingAssistant: true },
    expiresAt: "2027-01-31T23:59:59Z" }
```

Đây là một **mẫu policy minh họa**, không phải cú pháp chuẩn áp dụng được trực tiếp cho mọi policy engine. Trong thực tế, ngày hết hạn, membership, quan hệ phân công và phạm vi tài nguyên cần được quản lý bằng nguồn dữ liệu tin cậy.

## 4. Xác định quyền tối thiểu từ công việc thực tế

Hãy bắt đầu bằng **nhiệm vụ nghiệp vụ**, không bắt đầu bằng danh sách role có sẵn.

Ví dụ một nền tảng học tập nhiều tenant có các công việc:

| Công việc | Action cần thiết | Tài nguyên/phạm vi phù hợp | Quyền không cần kèm theo |
| --- | --- | --- | --- |
| Người học xem bài đã được cấp | `course:read`, `lesson:read` | Khóa học đã đăng ký và bài được phát hành | `course:update`, `student:export_all` |
| Trợ giảng nhận xét bài | `submission:read`, `submission:comment` | Bài nộp của lớp được giao | `submission:delete`, `membership:assign_role` |
| Giảng viên chấm điểm | `submission:read`, `submission:grade` | Khóa học được phân công, bài ở trạng thái hợp lệ | `grades:export_all`, `tenant:update_settings` |
| Người phụ trách xuất bản | `course:publish` | Khóa học trong tenant, đã được duyệt | `course:delete`, `policy:update` |
| Nhân viên học vụ xuất báo cáo | `report:export` | Dataset, khoảng thời gian và các cột được phép | `system:read_all`, `membership:assign_role` |
| Quản trị viên tenant mời thành viên | `membership:invite` | Tenant mình quản trị | `platform:manage_tenants`, `policy:publish_global` |

Việc đặt tên action theo cấu trúc `resource:verb` giúp trao đổi dễ hơn, nhưng chỉ có tác dụng khi được định nghĩa và dùng nhất quán ở tất cả đường thực thi.

### Tách action khi hậu quả khác nhau

Không nên mặc định rằng có `read` thì có `export`, có `update` thì có `publish` hoặc có `invite` thì có `assign_role`.

Ví dụ hành động `grades:read_summary` chỉ trả điểm trung bình của lớp; `grades:export_individual` trả danh sách điểm từng người. Hai quyền này khác hẳn nhau về phạm vi dữ liệu. Cũng vậy, `course:update_content` khác `course:change_owner` dù cả hai đều ghi dữ liệu.

Nên tách action khi có khác biệt về **nhóm người được phép, mức độ nhạy cảm, quy trình phê duyệt, phạm vi dữ liệu hoặc tác động nghiệp vụ**. Tránh chia action theo từng nút bấm thuần UI nếu chúng thật sự đại diện cùng một năng lực nghiệp vụ.

## 5. RBAC là nền, ABAC và quyền cấp đối tượng là bộ giới hạn

### 5.1. RBAC giới hạn tập action theo vai trò

**Role-Based Access Control (RBAC)** ánh xạ vai trò sang tập permission có ý nghĩa nghiệp vụ.

Ví dụ:

```yaml
roles:
  viewer:
    - course:read
  editor:
    - course:read
    - course:update
  publisher:
    - course:read
    - course:publish
  tenant_admin:
    - membership:invite
    - membership:assign_limited_role
```

Đây là cấu hình minh họa. Quyền `tenant_admin` được giới hạn ở hai action đã liệt kê, **không tự động bao gồm quyền global admin**. Các role khác nhau có thể cùng được cấp một action trong phạm vi khác nhau.

### 5.2. Role phải có phạm vi tenant

Với hệ thống nhiều tenant, An có thể là `editor` của tenant A nhưng chỉ là `viewer` của tenant B. Nếu ứng dụng lưu và kiểm tra đơn giản `isEditor = true` ở cấp toàn tài khoản, An có thể vô tình sửa khóa học tenant B.

Nên biểu diễn membership theo phạm vi:

```text
subject u-17:
  tenant-A -> roles: [editor]
  tenant-B -> roles: [viewer]
```

Khi kiểm tra `course:update` trên `course-42`, server xác minh khóa học thuộc tenant A và lấy role của **u-17 trong tenant A**. Không dùng role của tenant khác để cấp quyền.

### 5.3. ABAC giới hạn theo thuộc tính và ngữ cảnh

**Attribute-Based Access Control (ABAC)** bổ sung điều kiện từ subject, resource, action và context.

Ví dụ `course:update` chỉ được phép khi:

```text
subject thuộc tenant của course
AND subject có role editor trong tenant đó
AND course.ownerId == subject.id
AND course.status == "draft"
AND action == "course:update"
```

RBAC cho phép editor *có thể được xét* quyền cập nhật; ABAC ràng buộc việc cập nhật vào đúng **đối tượng, chủ sở hữu và trạng thái**. Thay một trong các điều kiện thành sai thì từ chối.

### 5.4. Quyền cấp đối tượng không thể thay thế bằng quyền của loại tài nguyên

Trong cùng tenant A, An sở hữu `doc-42` còn Bình sở hữu `doc-43`. Quyền `document:update` của An chưa đủ để sửa tài liệu của Bình nếu chính sách yêu cầu owner.

Các quan hệ như owner, collaborator, manager, reviewer hoặc thành viên một nhóm dự án cần được kiểm tra trên **resource thực tế**, bằng dữ liệu backend tin cậy. Thiếu bước này dễ gây **Broken Object Level Authorization (BOLA/IDOR)**: kẻ tấn công thay ID để truy cập đối tượng không được phép.

## 6. “Đúng mức” khi truy cập tài nguyên chưa có sẵn

Least privilege cũng áp dụng cho **tài nguyên logic/virtual resource** và các hành động tạo mới. Ví dụ giảng viên muốn tạo một khóa học, lúc đó chưa có `courseId`. Thay vì cấp quyền tạo mọi khóa học, hệ thống đánh giá:

```text
subject = giảng viên u-17, thuộc tenant A
action = course:create
resource = course_collection(tenant=A, department=dept-3)
context = { visibility: "private" }

Permit nếu u-17 được tạo trong dept-3 thuộc tenant A
```

Sau khi tạo, quyền được áp dụng theo resource vừa sinh ra, chẳng hạn chỉ được sửa nội dung ở trạng thái draft. **Quyền tạo không mặc nhiên cấp quyền xuất bản, chuyển sở hữu hoặc xóa tất cả đối tượng cùng loại.**

Với các báo cáo tổng hợp hoặc tập kết quả tìm kiếm, quyền gọi `report:export` hay `document:list` cũng phải được giới hạn **tập hàng, cột và tenant**. Quyết định cho phép gọi API không có nghĩa được xuất mọi bản ghi phía sau.

## 7. Ví dụ thực thi quyền tối thiểu tại server

Xét chính sách:

- `viewer` được đọc khóa học đã xuất bản trong tenant.
- `editor` được đọc khóa học trong phạm vi được giao và chỉ sửa **bản nháp mình sở hữu**.
- `publisher` được xuất bản khóa học **đã phê duyệt** trong tenant.
- Không role nào trong ví dụ tự có quyền gán role người khác, xuất điểm hay chuyển khóa học sang tenant khác.

### 7.1. PDP: hàm ra quyết định riêng

```ts
type Role = "viewer" | "editor" | "publisher";
type Action = "course:read" | "course:update" | "course:publish";

type Principal = {
  userId: string;
  tenantId: string; // Membership và tenant đã được backend xác minh.
  roles: ReadonlySet<Role>;
  assignedCourseIds: ReadonlySet<string>;
};

type Course = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "approved" | "published";
  version: number;
};

function canPerform(
  subject: Principal,
  action: Action,
  course: Course,
): boolean {
  if (subject.tenantId !== course.tenantId) return false;

  switch (action) {
    case "course:read":
      if (course.status === "published") {
        return subject.roles.has("viewer")
          || subject.roles.has("editor")
          || subject.roles.has("publisher");
      }
      return subject.roles.has("editor")
        && subject.assignedCourseIds.has(course.id);

    case "course:update":
      return subject.roles.has("editor")
        && course.ownerId === subject.userId
        && course.status === "draft";

    case "course:publish":
      return subject.roles.has("publisher")
        && course.status === "approved";

    default:
      return false;
  }
}
```

Hàm `canPerform` là **Policy Decision Point (PDP)** minh họa: nó chỉ đưa ra quyết định, không thay đổi dữ liệu. Role theo tenant và danh sách khóa học được giao phải đến từ nguồn tin cậy; không nhận các trường đó từ client để làm bằng chứng quyền.

Cách mô hình hóa trong ví dụ không phải một quy tắc phổ quát. Nếu ứng dụng muốn giảng viên xem mọi khóa học mình phụ trách, kể cả đã xuất bản, chính sách cần được viết rõ để phản ánh điều đó. **Least privilege phải phù hợp với nghiệp vụ đã phê duyệt**, không phải một bảng role ngẫu nhiên.

### 7.2. PEP: chặn trước khi thực thi và giữ scope

```ts
// Các interface repository/request/response/audit là giả định minh họa.
async function updateCourse(
  req: RequestContext,
  res: ResponseContext,
) {
  const subject: Principal = req.authenticatedPrincipal;
  const tenantId = req.trustedTenantContext.tenantId;

  const course = await courseRepository.findByIdAndTenant(
    req.params.courseId,
    tenantId,
  );
  if (!course) return res.sendStatus(404);

  if (!canPerform(subject, "course:update", course)) {
    await auditAuthorization({
      actorId: subject.userId,
      tenantId,
      action: "course:update",
      resourceId: course.id,
      decision: "Deny",
    });
    return res.sendStatus(403);
  }

  // Chỉ cho sửa title/description, không cho truyền ownerId,
  // tenantId, status, role hay các trường bảo mật khác.
  const patch = validateEditableCourseFields(req.body);

  // Repository PHẢI kiểm tra membership hiện tại, owner,
  // tenant, status và version ở thời điểm ghi trong một
  // transaction hoặc thao tác cập nhật có điều kiện tương đương.
  const outcome = await courseRepository.updateWithGuards({
    actorId: subject.userId,
    tenantId,
    courseId: course.id,
    expectedVersion: course.version,
    allowedAction: "course:update",
    patch,
  });

  if (outcome === "forbidden") return res.sendStatus(403);
  if (outcome === "conflict") return res.sendStatus(409);

  await auditAuthorization({
    actorId: subject.userId,
    tenantId,
    action: "course:update",
    resourceId: course.id,
    decision: "Permit",
    execution: "Applied",
  });
  return res.sendStatus(204);
}
```

Điểm quan trọng của ví dụ:

1. **Subject** được xác thực, tenant được xác minh; client không thể tự nhận mình là admin qua body.
2. **Action** gắn với handler: cập nhật là `course:update`, không cho client gửi `action="course:read"` để né kiểm tra.
3. **Resource** được tải đúng tenant, owner và trạng thái, bảo vệ ở cấp đối tượng.
4. **PEP (Policy Enforcement Point)** chỉ cho chạy khi PDP trả `Permit`.
5. **Payload** được giới hạn trường; quyền sửa nội dung không bao gồm quyền chuyển owner hay xuất bản.
6. **Điểm ghi** cần bảo vệ khi role/tài nguyên đổi giữa lúc kiểm tra và lúc cập nhật (TOCTOU).
7. **Audit** phân biệt quyết định cho phép với thao tác thực sự đã áp dụng.

Lưu ý: `updateWithGuards` là một **hợp đồng thực thi**, không phải bằng chứng an toàn chỉ vì tên hàm. Repository phải hiện thực kiểm tra trong transaction, dùng guard đáng tin cậy hoặc cơ chế khóa/phiên bản phù hợp. Nếu không kiểm tra lại role, trạng thái và tenant ở điểm ghi, một request đã được cho phép lúc trước vẫn có thể ghi khi quyền hoặc tài nguyên đã đổi.

### 7.3. Giới hạn cả truy vấn danh sách và cột dữ liệu

Nếu người dùng được gọi `course:list` trong tenant A, đừng trả mọi khóa học của mọi tenant rồi nhờ frontend ẩn bớt. Một truy vấn minh họa cho danh mục khóa học đã xuất bản:

```sql
SELECT id, title, published_at
FROM courses
WHERE tenant_id = :trusted_tenant_id
  AND status = 'published'
ORDER BY published_at DESC
LIMIT :page_size;
```

`:trusted_tenant_id` phải đến từ context đã xác minh, được truyền bằng parameter; không chắp chuỗi SQL tùy ý từ request. Những khóa học không công khai, các trường như ghi chú nội bộ hoặc danh sách học viên cần chính sách khác. Với người dùng được xem khóa học riêng theo owner/assignment, bộ lọc phải phản ánh chính xác quan hệ đó.

**Danh sách, tìm kiếm, tổng số, xuất CSV, GraphQL và API đọc từng ID phải cùng ranh giới quyền**. Chặn endpoint detail nhưng để list trả tài liệu private vẫn là vi phạm least privilege.

## 8. Least privilege cho service account và tác vụ nền

Nguyên tắc cũng áp dụng cho **non-human principal**: backend service, job theo lịch, hệ thống tích hợp, agent vận hành và tài khoản máy.

Ví dụ một job hằng đêm chỉ cần tạo thống kê ghi danh ở tenant A:

| Cách cấp quyền | Hệ quả |
| --- | --- |
| Dùng service account có quyền quản trị database mọi tenant | Quá rộng; một lỗi truy vấn có thể đọc hoặc xóa dữ liệu ngoài phạm vi |
| Cho job quyền `SELECT` toàn bộ bảng và nhận tenantId từ payload tùy ý | Rủi ro đọc chéo tenant nếu job bị lợi dụng |
| Service identity riêng, chỉ được đọc bảng/cột cần dùng, với ràng buộc tenant A hoặc scope đã ủy quyền | Thu hẹp ảnh hưởng của lộ credential hoặc lỗi lập trình |

Nên thiết kế:

- **Danh tính riêng theo workload:** tránh chia sẻ một credential global cho nhiều dịch vụ có nhiệm vụ khác nhau.
- **Quyền trên dữ liệu:** đọc đúng bảng, cột, hàng cần thiết; không cấp `DROP`/`DELETE` nếu chỉ tạo báo cáo.
- **Thời hạn/thu hồi:** credential hoặc token ngắn hạn khi khả thi, luân chuyển và thu hồi theo vòng đời job.
- **Nguồn ủy quyền:** nếu job làm thay người dùng, lưu actor, tenant, action và scope đã được xác minh; không tin boolean `isAuthorized=true` trong payload.
- **Kiểm tra tại worker:** khi chạy trễ, cân nhắc đánh giá lại quyền hoặc dùng ủy nhiệm giới hạn với thời hạn rõ ràng.
- **Đường download:** quyền tạo báo cáo không mặc nhiên cho phép bất kỳ ai có ID tải tệp được sinh ra.

Điều quan trọng là tránh **confused deputy**: dịch vụ có quyền mạnh bị người dùng quyền yếu lợi dụng để hành động ngoài thẩm quyền. PEP ở API và worker phải giữ cùng scope, kể cả khi job có quyền hạ tầng rộng hơn người yêu cầu.

## 9. Quyền tối thiểu về thời gian: JIT, tạm thời và thu hồi

Quyền được cấp đúng hôm nay có thể trở nên thừa vào ngày mai. Vì vậy, least privilege cần **quản lý vòng đời**, không chỉ xét permission lúc cấp lần đầu.

### Quyền có thời hạn

Khi An cần xuất báo cáo trong một tuần để kiểm tra dữ liệu, có thể cấp:

```text
subject   = user-17
action    = report:export
resource  = enrollment_summary@tenant-A
validFrom = 2026-11-28T00:00:00Z
expiresAt = 2026-12-05T00:00:00Z
reason    = "Đối soát ghi danh tuần này"
```

Ngày và phạm vi là ví dụ. Sau `expiresAt`, PDP/PEP phải thực sự từ chối action, không chỉ hiển thị “hết hạn” trên giao diện. Thời điểm so sánh nên lấy từ server và nhất quán với cách lưu timestamp, múi giờ và cách cache quyền.

### Just-in-time (JIT) access

**JIT** là mô hình cấp hoặc kích hoạt đặc quyền trong khoảng thời gian ngắn **khi nhiệm vụ phát sinh**, đôi khi đi kèm phê duyệt và xác thực mạnh. Ví dụ kỹ sư vận hành được nâng quyền xoay khóa trong 30 phút, sau đó quyền tự hết hạn. JIT giảm thời gian đặc quyền tồn tại thường trực nhưng vẫn cần hạn chế **action, tài nguyên và phạm vi**.

Một quyền JIT `platform:*` toàn hệ thống trong 30 phút vẫn quá rộng nếu công việc chỉ yêu cầu `system:rotate_specific_key`.

### Thu hồi khi thay đổi công việc

Các sự kiện nên kích hoạt xem lại quyền:

- Nhân viên đổi nhóm, rời dự án hoặc nghỉ việc.
- Giảng viên không còn phụ trách khóa học.
- Tenant membership bị gỡ hoặc vai trò thay đổi.
- Nhà cung cấp/integration hết hợp đồng.
- Service account không còn được dùng.
- Quyền tạm thời/JIT hết hạn hoặc yêu cầu hỗ trợ đã đóng.

**Role và permission đã bị thu hồi không nên tiếp tục có hiệu lực chỉ vì token hoặc cache còn cũ.** Cần có mô hình hết hạn, invalidation, kiểm tra membership hiện tại hoặc cơ chế tương đương phù hợp độ nhạy của action.

## 10. Admin action và nguyên tắc không tự nâng quyền

Hành động quản trị có khả năng thay đổi quyền nên cần một policy tối thiểu riêng.

Giả sử admin tenant A chỉ có trách nhiệm mời thành viên và gán role thấp hơn. Không nên cấp:

```text
membership:assign_any_role trên mọi tenant
policy:update_global
platform_admin:create
audit:delete
```

Thay vào đó, có thể cấp:

```text
membership:invite trên tenant A
membership:assign_role trên tenant A
  AND target thuộc tenant A
  AND newRole thuộc {viewer, editor}
  AND actor không được tự nâng quyền
  AND không được chỉnh sửa membership admin được bảo vệ
  AND MFA đủ mới (nếu policy yêu cầu)
```

Điều kiện chính sách phải được thực thi trên server với membership thực tế từ backend, không tin `targetTenantId` hoặc `newRole` chưa kiểm tra do client gửi.

Với thao tác rất nhạy cảm như `policy:publish_global`, có thể dùng **phê duyệt độc lập (two-person rule)** hoặc phân tách trách nhiệm: người đề xuất không tự phê duyệt chính đề xuất của mình. Trong sự cố, cơ chế `break-glass` có thể được dùng có kiểm soát với phạm vi, lý do, thời hạn và audit rõ ràng, không trở thành quyền thường trực.

## 11. Quy trình thiết kế và quản trị quyền tối thiểu

Một quy trình vận hành thực tế:

1. **Kiểm kê công việc và tác động:** ai làm nhiệm vụ nào, dữ liệu nhạy cảm ra sao, hành động nào có thể ảnh hưởng người khác.
2. **Liệt kê action có ý nghĩa nghiệp vụ:** tách `read`, `update`, `delete`, `publish`, `export`, `assign_role` khi hậu quả khác nhau.
3. **Xác định scope tối thiểu:** tenant, nhóm, khóa học, tài liệu, hàng/cột, đối tượng được phân công.
4. **Bổ sung điều kiện ABAC và thời hạn:** owner, trạng thái, MFA, phê duyệt, ngày hết hạn và quan hệ được ủy quyền.
5. **Gán role/permission và điểm thực thi:** chuẩn hóa qua PAP, kiểm tra tại PEP ở API/service/DB/worker, dùng PIP tin cậy.
6. **Đánh giá bằng ma trận tình huống:** cả trường hợp được phép lẫn cố tình vượt tenant, đổi ID, đổi action, giấu UI.
7. **Theo dõi và rà soát định kỳ:** audit những quyền được sử dụng, quyền ít dùng, quyền vượt trách nhiệm và yêu cầu hết hạn; thu hồi sau khi công việc hoàn tất.

### Một bản ghi quyền nên giải thích được “vì sao cần quyền này”

Một permission grant có thể lưu các trường:

| Trường | Mục đích |
| --- | --- |
| `subjectId` hoặc `roleId` | Xác định ai nhận quyền |
| `action` | Khả năng được cấp |
| `resourceScope`, `tenantId` | Phạm vi được phép |
| `conditions` | Owner, trạng thái, MFA, điều kiện phê duyệt |
| `validFrom` và `expiresAt` | Hiệu lực thời gian |
| `grantedBy`, `approvedBy` | Trách nhiệm cấp và phê duyệt khi cần |
| `reason`, `ticketId` | Lý do nghiệp vụ có thể đối soát |
| `policyVersion` | Chính sách được áp dụng |
| `revokedAt` | Trạng thái thu hồi |

Không bắt buộc lưu mọi trường trong cùng một bảng; mục tiêu là các quyết định quyền có thể giải thích, kiểm tra và thu hồi được.

### Cẩn trọng với quyền “không được sử dụng”

Một quyền không xuất hiện trong log một thời gian có thể là quyền dư, nhưng cũng có thể cần cho sự cố hiếm gặp. Số lần sử dụng là dữ kiện để **đánh giá lại**, không tự động là bằng chứng rằng quyền phải bị xóa. Cần đối chiếu với trách nhiệm nghiệp vụ, quy trình phê duyệt và kế hoạch khẩn cấp.

## 12. Các lỗi thường gặp khi áp dụng least privilege

### 12.1. Tất cả nhân viên cùng có role rộng

Để tránh hỗ trợ từng nhóm, hệ thống cấp `tenant_admin` cho toàn bộ giảng viên. Mọi người có khả năng gán role, mời người khác hoặc thay cấu hình dù chỉ cần sửa khóa học. Cần tách role theo nhiệm vụ và giới hạn scope.

### 12.2. Dùng wildcard để “đón đầu” tính năng tương lai

Policy `course:*` cho phép cả những action mới như `course:delete_all` nếu engine diễn giải wildcard bao trùm. Khi thêm chức năng mới, người dùng tự nhiên có thêm quyền dù chưa phê duyệt. Nên quản lý danh mục action rõ, hạn chế wildcard và đặt mặc định từ chối.

### 12.3. Có role hợp lệ nhưng sai tenant hoặc object

`editor` của A sửa tài liệu B do endpoint chỉ kiểm tra `role === "editor"`. Để giữ least privilege, phải xét resource cụ thể và membership trong tenant tương ứng.

### 12.4. Có quyền xem nhưng được sửa trường nhạy cảm

API `PATCH /courses/:id` cho phép người được sửa nội dung thay cả `ownerId` hoặc `status`. Dù action `course:update` được cấp đúng, **payload chưa được giới hạn**, tạo đường leo thang quyền. Cần whitelist field và action riêng cho xuất bản/chuyển chủ sở hữu.

### 12.5. Quyền tạo job được dùng để đọc toàn bộ dữ liệu

Người dùng được yêu cầu báo cáo tenant A, nhưng worker dùng credential đọc tất cả tenant. Cần truyền scope đã xác minh, áp giới hạn vào SQL/job và kiểm tra quyền khi tải file.

### 12.6. Quyền đã thu hồi nhưng cache/token vẫn cho phép

Role cũ còn hiệu lực quá lâu trong cache hoặc credential dài hạn. Với action nhạy cảm, cần thời gian sống phù hợp, cơ chế thu hồi và đánh giá lại tại điểm thực thi khi cần.

### 12.7. Kiểm tra quyền trên frontend

Frontend ẩn nút “Xuất dữ liệu” nhưng API vẫn trả CSV khi gọi trực tiếp. PEP phải hoạt động trên server; UI chỉ là hỗ trợ hiển thị.

### 12.8. Giảm quyền trên giấy tờ nhưng bỏ qua đường truy cập phụ

REST API kiểm tra quyền, còn GraphQL resolver, service nội bộ, webhook, batch endpoint hoặc job nền không kiểm tra. Least privilege đòi hỏi **mọi đường thực thi** có thể chạm dữ liệu phải giữ cùng giới hạn.

### 12.9. Coi xác thực mạnh là quyền quản trị

Người dùng hoàn thành MFA rồi được thực hiện `membership:assign_role` vì mã kiểm tra chỉ xem `mfaPassed`. MFA là bằng chứng xác thực, không thay permission và resource scope.

## 13. Audit và kiểm thử quyền tối thiểu

Audit nên giúp trả lời **ai đã yêu cầu action nào, trên tài nguyên và tenant nào, quyết định cấp quyền ra sao, và thao tác có thực sự thành công không**.

Ví dụ:

```json
{
  "timestamp": "2026-11-28T09:00:00Z",
  "actorId": "u-17",
  "tenantId": "tenant-A",
  "action": "course:update",
  "resourceType": "course",
  "resourceId": "course-42",
  "decision": "Deny",
  "reasonCode": "NOT_RESOURCE_OWNER",
  "policyVersion": "v7",
  "traceId": "req-abc123"
}
```

Log nên bảo vệ tính toàn vẹn, hạn chế quyền xem và thời gian lưu; không ghi access token, mật khẩu, khóa bí mật hoặc nội dung cá nhân không cần thiết. Nếu PDP trả `Permit` nhưng transaction bị xung đột, audit phải phân biệt **quyết định** với **kết quả thực thi**, không báo cập nhật thành công khi chưa ghi.

### 13.1. Ma trận kiểm thử theo subject–action–resource–context

Giả sử chính sách ở phần 7:

| Subject | Action | Resource/context | Quyết định kỳ vọng |
| --- | --- | --- | --- |
| Editor tenant A, đúng owner | `course:update` | Khóa học A ở trạng thái `draft` | `Permit` |
| Editor tenant A, không phải owner | `course:update` | Khóa học A ở trạng thái `draft` | `Deny` |
| Editor tenant A, đúng owner | `course:update` | Khóa học A đã `published` | `Deny` |
| Editor tenant A | `course:update` | Khóa học thuộc tenant B | `Deny` |
| Publisher tenant A | `course:publish` | Khóa học A đã `approved` | `Permit` |
| Publisher tenant A | `course:publish` | Khóa học A chưa được duyệt | `Deny` |
| Viewer tenant A | `course:update` | Khóa học A bất kỳ | `Deny` |
| Anonymous | `course:update` | Bất kỳ khóa học nào | `Deny` |
| Editor tenant A | `membership:assign_role` | Thành viên của tenant A | `Deny` |
| Người dùng vừa bị thu hồi role | `course:update` | Tài nguyên trước đây được phép | `Deny` theo quy tắc thu hồi |

### 13.2. Hai tầng kiểm thử khác nhau

**Unit/PDP test:** truyền các bộ subject–action–resource–context vào hàm policy, khẳng định kết quả chính xác. Kiểm tra trường hợp role thiếu, sai tenant, sai owner, trạng thái mới, permission hết hạn, policy không áp dụng và lỗi đánh giá.

**Integration/PEP test:** gửi request HTTP hoặc gọi job thực, kiểm tra **trạng thái database, file đầu ra, sự kiện, email và audit** sau khi request bị từ chối. Nếu chỉ assert status HTTP `403` nhưng database đã bị ghi trước đó, kiểm thử chưa chứng minh an toàn.

Ví dụ đặc tả:

```text
Given: editor u-17 thuộc tenant A, course-42 là bản nháp của u-17
When:  u-17 sửa title bằng PATCH /courses/course-42
Then:  request được phép và chỉ title thay đổi
And:   ownerId, tenantId, status giữ nguyên

Given: editor u-17 thuộc tenant A, course-43 thuộc tenant B
When:  u-17 PATCH /courses/course-43 và gửi tenantId=A trong body
Then:  API từ chối hoặc che giấu resource
And:   course-43 trong B không thay đổi

Given: editor u-17 thuộc tenant A, course-42 là bản nháp của u-17
When:  u-17 gửi thêm "status":"published" trong payload
Then:  request bị từ chối hoặc trường đó không được chấp nhận
And:   status course-42 vẫn là draft

Given: publisher u-20 không còn role publisher
When:  u-20 cố publish bằng token/cache role cũ
Then:  server từ chối theo quy tắc thu hồi đã xác định
And:   không phát sự kiện CoursePublished

Given: worker tạo báo cáo cho tenant A
When:  nguồn dữ liệu chứa cả bản ghi tenant A và tenant B
Then:  file kết quả chỉ có hàng/cột đã được cấp của tenant A
```

Đừng quên kiểm thử **quyền quá rộng** trong các hoạt động hàng loạt, export, bản ghi bị chia sẻ, cached policy, job chạy chậm và service account. Nên kiểm tra các action mới được thêm mặc định bị từ chối cho tới khi được phê duyệt theo role/scope.

## 14. Bài tập thực hành

Một nền tảng đào tạo có bốn vai trò: `student`, `teaching_assistant`, `teacher` và `tenant_admin`. Trợ giảng Mai được giao chấm nhận xét (không quyết định điểm cuối cùng) trong `course-42` thuộc tenant A trong hai tháng. Giảng viên Long chịu trách nhiệm phê duyệt điểm và xuất bản kết quả. Tenant admin có thể mời thành viên nhưng không được thay chính sách toàn hệ thống.

Hãy thực hiện:

1. Liệt kê tối đa những action Mai thật sự cần; giải thích vì sao không cấp `submission:grade_final`, `grades:export_all` hay `membership:assign_role`.
2. Biểu diễn grant của Mai với scope `tenant-A/course-42`, quan hệ được phân công, action cụ thể và ngày hết hạn.
3. Thiết kế RBAC cho Mai và Long, đồng thời dùng ABAC để giới hạn đúng khóa học, trạng thái bài nộp và thời gian hiệu lực.
4. Chỉ ra PEP trên API nhận xét, API chấm điểm, API xuất báo cáo, worker nền và câu truy vấn dữ liệu; bảo đảm không có đường vòng cho Mai.
5. Lập ít nhất sáu ca kiểm thử: đúng khóa học, sai khóa học, sai tenant, cố chấm điểm cuối cùng, permission hết hạn, trực tiếp gọi API export và trường hợp role bị thu hồi giữa hai bước xử lý.
6. Đề xuất một cách định kỳ rà soát grant, phát hiện quyền thừa và ghi audit quyết định/ thao tác thực tế.

**Câu hỏi tự đánh giá:** Nếu Mai chỉ có quyền `submission:comment` ở `course-42`, nhưng API cho phép Mai đổi `grade` của bài nộp bằng payload phụ, thiết kế còn thiếu gì? Thiếu **kiểm soát trường được ghi và tách action nghiệp vụ** tại PEP, dù bản ghi permission ban đầu đã khá hẹp.

## Ghi nhớ

**Minimum necessary permission** là cấp **đủ quyền để hoàn thành nhiệm vụ được giao và chỉ trong phạm vi cần thiết**: đúng action, đúng đối tượng, đúng tenant, đúng hàng/cột dữ liệu, đúng điều kiện và đúng thời hạn. RBAC xác định nhóm quyền cơ bản; ABAC và quan hệ trên từng resource thu hẹp quyết định. Xác thực, admin role, token hoặc UI không tự chứng minh quyền. Hệ thống phải thực thi policy ở server, giới hạn truy vấn và job, thu hồi quyền khi nhiệm vụ kết thúc, đồng thời kiểm thử được rằng **mọi thao tác trái quyền đều bị chặn trước khi làm thay đổi hoặc lộ dữ liệu**.
