# Action trong mô hình phân quyền

## Mục tiêu học tập

Trong một hệ thống có phân quyền, câu hỏi “người dùng này được làm gì?” chỉ có thể trả lời chính xác khi hệ thống định nghĩa rõ **action** (hành động). Cùng một tài liệu, một người có thể được xem nhưng không được sửa; được sửa bản nháp nhưng không được xuất bản; được tải một tệp đơn lẻ nhưng không được xuất toàn bộ dữ liệu. **Action là thao tác cụ thể mà một chủ thể yêu cầu thực hiện trên một tài nguyên**, thường được biểu diễn bằng một tên chuẩn dùng chung giữa ứng dụng và chính sách cấp quyền.

Sau bài học, bạn có thể:

1. Nhận diện action và phân biệt nó với chủ thể (subject), tài nguyên (resource), ngữ cảnh (context), vai trò (role) và quyền (permission).
2. Chọn độ chi tiết và quy ước tên action phù hợp với nghiệp vụ.
3. Ánh xạ các thao tác HTTP, giao diện, job nền và API nội bộ về các action nhất quán.
4. Đánh giá action cùng các ràng buộc RBAC, ABAC, quyền trên từng đối tượng và tenant.
5. Thực thi kiểm tra action trên server, kiểm toán và viết ca kiểm thử phòng chống vượt quyền.

## 1. Action nằm ở đâu trong quyết định authorization?

Mô hình nền tảng có thể mô tả một yêu cầu cấp quyền như sau:

```text
authorize(subject, action, resource, context) -> Permit | Deny
```

| Thành phần | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Subject** | Ai đang yêu cầu? | Người học `u-12`, người quản trị `u-20`, service account `svc-report` |
| **Action** | Muốn thực hiện thao tác gì? | `course:read`, `course:update`, `course:publish` |
| **Resource** | Trên đối tượng nào? | Khóa học `course-42` thuộc tenant A |
| **Context** | Trong điều kiện nào? | Khóa học đang ở trạng thái `draft`, phiên có MFA, thời điểm yêu cầu |
| **Decision** | Có được phép không? | `Permit` hoặc `Deny` |

Ví dụ: giảng viên An yêu cầu `course:update` đối với `course-42`. Nếu An có vai trò giảng viên ở tenant A, khóa học thuộc tenant A, An là chủ sở hữu và khóa học đang là bản nháp, chính sách có thể cho phép. Với **cùng An và cùng khóa học**, action `course:publish` vẫn có thể bị từ chối vì xuất bản cần quyền hoặc quy trình phê duyệt riêng.

Sự khác biệt đó cho thấy action là một chiều độc lập trong quyết định, không thể suy ra từ việc người dùng đã đăng nhập hoặc đã được cấp một role chung chung.

### Phân biệt với các khái niệm thường bị nhầm

| Khái niệm | Ý nghĩa | Quan hệ với action |
| --- | --- | --- |
| **Authentication** | Xác minh danh tính chủ thể | Xác thực trả lời “ai?”; không tự cấp quyền hành động |
| **Role** | Nhóm trách nhiệm hoặc năng lực, chẳng hạn `editor` | Một role có thể được gán nhiều action trong một phạm vi cụ thể |
| **Permission** | Quyền được cấp, thường ghép action với loại tài nguyên/phạm vi | Ví dụ `course:update` trên khóa học của chính mình |
| **Resource** | Đối tượng chịu tác động | `update` vô nghĩa nếu không biết cập nhật cái gì |
| **Context** | Điều kiện bổ sung khi đánh giá | `course:publish` có thể chỉ hợp lệ khi trạng thái là `approved` |
| **Access control** | Các cơ chế buộc quyết định được thực hiện | Server/API phải chặn nếu action không được phép |

**Action diễn tả thao tác được yêu cầu; permission diễn tả việc chủ thể được phép thực hiện thao tác đó trong phạm vi nào.** Ví dụ `document:delete` là tên hành động; quyền xóa tài liệu thuộc tenant A là một permission có phạm vi.

## 2. Một tài nguyên có nhiều action khác nhau

Lấy đối tượng tài liệu trong một nền tảng học tập làm ví dụ:

| Action | Ý nghĩa nghiệp vụ | Tác động hoặc rủi ro cần lưu ý |
| --- | --- | --- |
| `document:list` | Liệt kê tập tài liệu nhìn thấy được | Có thể rò rỉ sự tồn tại, tên, số lượng tài liệu |
| `document:read` | Đọc một tài liệu cụ thể | Rò rỉ nội dung nếu kiểm tra quyền trên object sai |
| `document:create` | Tạo tài liệu trong một không gian | Phải kiểm tra tenant và nơi được phép tạo |
| `document:update` | Sửa nội dung hoặc thuộc tính được phép | Phải kiểm tra owner, trạng thái, trường được sửa |
| `document:comment` | Bình luận mà không sửa nội dung gốc | Có thể cho phép rộng hơn quyền sửa |
| `document:publish` | Chuyển tài liệu sang trạng thái công bố | Tác động đến khả năng hiển thị và quy trình phê duyệt |
| `document:share` | Cấp quyền xem hoặc cộng tác cho người khác | Có thể mở rộng đối tượng được truy cập; cần kiểm tra phạm vi chia sẻ |
| `document:export` | Xuất hoặc tải một hay nhiều tài liệu theo định dạng khác | Có thể vượt giới hạn của việc xem từng tài liệu, đặc biệt với xuất hàng loạt |
| `document:delete` | Xóa tài liệu | Có tính phá hủy; có thể cần kiểm tra giữ lại dữ liệu và thao tác khôi phục |

Có thể thêm `document:restore`, `document:archive`, `document:transfer_ownership` hoặc `document:approve` nếu nghiệp vụ phân biệt các khả năng này. Không có một tập action chuẩn dùng được cho mọi hệ thống: action phải phản ánh **ý nghĩa và hậu quả của thao tác thực tế**.

Đặc biệt, không nên mặc định:

- Có `read` thì được `export`; xuất hàng loạt có thể cần chính sách chặt hơn.
- Có `update` thì được `publish`; xuất bản có thể yêu cầu phê duyệt.
- Có `create` thì được `delete` mọi đối tượng cùng loại.
- Có `share` thì được `assign_role` hoặc `grant_admin`; cấp quyền quản trị là một hành động nhạy cảm khác.
- Có `list` thì được `read` toàn bộ mục trong danh sách; ngược lại, kết quả danh sách phải được lọc theo chính sách.

Một chính sách có thể quy định quan hệ bao hàm giữa các action, nhưng quan hệ đó phải được **định nghĩa tường minh**, không suy luận chỉ từ tên gọi.

## 3. Độ chi tiết của action: rộng đến đâu là đủ?

Nếu định nghĩa action quá rộng như `manage`, người được cấp quyền dễ vô tình có thêm chức năng ngoài ý muốn. Nếu chia quá nhỏ theo từng nút bấm hoặc từng endpoint, chính sách trở nên khó đọc, khó kiểm toán và dễ sai khác.

Hãy chọn mức chi tiết dựa trên **sự khác biệt thực sự về quyền, mức nhạy cảm và hệ quả nghiệp vụ**.

| Mức | Ví dụ | Khi nào phù hợp? |
| --- | --- | --- |
| Quá rộng | `course:manage` dùng cho sửa, xóa, xuất bản, cấp quyền | Thường khó áp dụng nguyên tắc quyền tối thiểu |
| Theo khả năng nghiệp vụ | `course:read`, `course:update`, `course:publish`, `course:delete` | Điểm khởi đầu tốt cho phần lớn API |
| Theo thao tác nhạy cảm riêng | `course:update_content`, `course:change_visibility`, `course:transfer_owner` | Hợp lý khi các thao tác có điều kiện hoặc nhóm người thực hiện khác nhau |
| Quá sát triển khai | `click-save-button`, `call-controller-v2` | Dễ gắn chính sách với UI hoặc mã nguồn, khó tái sử dụng |

### Cách tự quyết định có cần tách action

Hãy hỏi:

1. Hai thao tác có thể được cấp cho **hai nhóm người khác nhau** không?
2. Một thao tác có hệ quả nhạy cảm hơn, như công bố, xóa, chuyển sở hữu hoặc cấp quyền cho người khác không?
3. Hai thao tác có yêu cầu **điều kiện phê duyệt/ngữ cảnh** khác nhau không?
4. Có cần thống kê, kiểm toán hoặc thu hồi quyền riêng cho một thao tác không?

Nếu câu trả lời là “có”, nên cân nhắc action riêng. Nếu các thao tác chỉ khác cách người dùng nhập dữ liệu nhưng cùng một quyền nghiệp vụ, có thể dùng chung action.

Ví dụ việc sửa tiêu đề và mô tả có thể đều là `course:update`, nhưng chuyển khóa học từ `draft` sang `published` nên là `course:publish`. Nếu chỉ kiểm tra `course:update` cho mọi `PATCH`, kẻ tấn công có thể thử đưa `status: published` vào body để vượt quy trình xuất bản. Vì vậy **action phải đi cùng kiểm soát các trường được phép ghi và chuyển trạng thái hợp lệ**.

## 4. Quy ước đặt tên và danh mục action

Đối với nhiều hệ thống, định dạng dễ quản lý là `resource:verb`:

```text
course:read
course:create
course:update
course:publish
course:delete
enrollment:approve
user:invite
membership:assign_role
report:export
```

Quy ước này chỉ là lựa chọn thiết kế; có hệ thống dùng `read:course`, `courses.publish`, enum hoặc action ID. Điều quan trọng là **nhất quán và có tài liệu giải thích nghĩa nghiệp vụ**.

Một danh mục action hữu ích nên có các thông tin:

| Trường mô tả | Ví dụ |
| --- | --- |
| Tên action | `course:publish` |
| Ý nghĩa | Chuyển khóa học đủ điều kiện sang trạng thái công bố |
| Loại resource | `course` |
| Phạm vi | Khóa học thuộc tenant nơi subject có membership phù hợp |
| Điều kiện chính sách | Vai trò `publisher`, trạng thái `approved` |
| Điểm thực thi | API publish, lệnh publish trong service, job nền nếu có |
| Audit | Ai xuất bản, khóa học nào, tenant nào, kết quả, thời điểm |

Trong code, nên quản lý tên action theo một tập được định nghĩa sẵn thay vì ghép chuỗi tự do ở nhiều nơi:

```ts
const ACTION = {
  COURSE_READ: "course:read",
  COURSE_UPDATE: "course:update",
  COURSE_PUBLISH: "course:publish",
  COURSE_DELETE: "course:delete",
  REPORT_EXPORT: "report:export",
  MEMBERSHIP_ASSIGN_ROLE: "membership:assign_role",
} as const;

type Action = (typeof ACTION)[keyof typeof ACTION];
```

Khi thêm hoặc thay tên action, cần cập nhật đồng bộ policy, điểm thực thi, kiểm thử, tài liệu cấp quyền và các bản ghi audit có liên quan. Đổi tên action mà bỏ sót một endpoint có thể khiến endpoint tự từ chối nhầm, hoặc nguy hiểm hơn là đi theo nhánh kiểm tra quá rộng.

Các mẫu như `course:*` hoặc `*` có thể hỗ trợ quản trị, nhưng cần chính sách sử dụng rất chặt chẽ. Một wildcard bao hàm cả `delete`, `publish`, `assign_role` thường vi phạm quyền tối thiểu nếu cấp cho role thường.

## 5. Action nghiệp vụ không phải là HTTP method

**HTTP method biểu thị thao tác của giao thức**, còn action biểu thị **ý nghĩa cấp quyền của nghiệp vụ**. Chúng liên quan nhưng không tương đương một-một.

| Ví dụ endpoint | HTTP method | Action nghiệp vụ có thể áp dụng |
| --- | --- | --- |
| `GET /courses` | GET | `course:list` |
| `GET /courses/{id}` | GET | `course:read` |
| `PATCH /courses/{id}` | PATCH | `course:update` |
| `POST /courses/{id}/publish` | POST | `course:publish` |
| `POST /reports/export` | POST | `report:export` |
| `POST /members/{id}/roles` | POST | `membership:assign_role` |
| `DELETE /courses/{id}` | DELETE | `course:delete` |

`POST` có thể là tạo mới, xác nhận, cấp quyền, xuất báo cáo hoặc chạy một quy trình. Cùng một HTTP method nhưng action khác nhau. Ngược lại, thao tác `report:export` có thể được kích hoạt qua HTTP, job nền hoặc CLI nội bộ: **chính sách vẫn phải kiểm tra cùng quyền nghiệp vụ**, theo danh tính thực sự của người yêu cầu hoặc quyền rõ ràng của service account.

### Action tại GraphQL, WebSocket và job nền

- **GraphQL:** Tên `query` không đảm bảo chỉ đọc; mỗi field/resolver và tài nguyên cần gắn action thích hợp. Một mutation có thể cần nhiều action cho các đối tượng bị ảnh hưởng.
- **WebSocket:** Kiểm tra khi kết nối không đủ nếu người dùng có thể gửi các lệnh khác nhau sau đó; cần kiểm tra action cho từng sự kiện nhạy cảm hoặc subscription cần thiết.
- **Job nền:** Không phải job nào cũng được coi là admin. Cần xác định job đang hành động thay người dùng, thay tenant hay bằng quyền riêng của service account; kiểm tra đúng action và phạm vi được giao.
- **Danh sách và tìm kiếm:** `list` hoặc `search` thường được thực thi bằng truy vấn **lọc toàn bộ kết quả** theo phạm vi quyền, không chỉ chạy một kiểm tra boolean trước khi trả tập dữ liệu.

### Ai quyết định action được yêu cầu?

Action nên xuất phát từ **đường thực thi tin cậy ở server**. Ví dụ handler `publishCourse` phải tự biết nó đang bảo vệ action `course:publish`; không nên tin tham số `action=course:read` do client gửi để bỏ qua kiểm tra xuất bản.

Client có thể hỏi server xem một action có được phép hay không để hiển thị UI, nhưng **server vẫn phải kiểm tra lại khi hành động thực sự diễn ra**. Quyền có thể thay đổi giữa lúc tải trang và lúc người dùng bấm nút.

## 6. Đánh giá action cùng RBAC, ABAC và tenant

Quyết định quyền không nên chỉ có dạng `role -> allowed actions`; với quyền trên tài nguyên cụ thể, thường cần nhiều điều kiện:

```text
Permit(subject, action, resource, context) khi:
  subject thuộc cùng tenant với resource
  AND subject được cấp action này trong tenant
  AND thỏa điều kiện theo object, trạng thái, owner, context
Ngược lại: Deny
```

Ví dụ chính sách cho hệ thống khóa học:

| Action | Vai trò có thể được xem xét | Điều kiện bắt buộc bổ sung |
| --- | --- | --- |
| `course:read` | `viewer`, `editor`, `publisher` | Cùng tenant; khóa học công khai trong tenant hoặc người dùng có quan hệ xem phù hợp |
| `course:update` | `editor` | Cùng tenant; sở hữu khóa học; trạng thái `draft` |
| `course:publish` | `publisher` | Cùng tenant; trạng thái `approved`; điều kiện phê duyệt hợp lệ |
| `course:delete` | `tenant_admin` | Cùng tenant; đúng chính sách lưu giữ và trạng thái cho phép |
| `membership:assign_role` | `tenant_admin` | Chỉ trong tenant được quản trị; không tự cấp global role hoặc role cao hơn quyền được ủy nhiệm |

Những action trên là **quy ước giả định của ví dụ**, không phải chính sách mặc định áp dụng cho mọi nền tảng.

### RBAC cho biết action có trong tập quyền nào

RBAC ánh xạ vai trò sang quyền, chẳng hạn `editor` có `course:update`. Nhưng role phải được xác định **theo đúng phạm vi**: `editor` tenant A không đồng nghĩa được sửa khóa học tenant B. Và ngay trong tenant A, action `course:update` có thể chỉ cho phép sửa khóa học do người đó sở hữu.

### ABAC bổ sung điều kiện theo thuộc tính

ABAC có thể xét `resource.status == "draft"`, `subject.department`, mức phân loại dữ liệu, trạng thái phê duyệt hoặc ngữ cảnh xác thực mạnh. Một action nhạy cảm như `membership:assign_role` có thể cần phiên vừa xác thực lại bằng MFA. Những thuộc tính này phải lấy từ nguồn tin cậy, không dựa vào `role`, `tenantId` hay `status` do client tự khai báo.

### Quyền cấp đối tượng giữ ranh giới cụ thể

Với `document:read`, cùng một tenant có thể chứa tài liệu chỉ owner được đọc, tài liệu chia sẻ cho nhóm và tài liệu mọi thành viên đều đọc được. Danh sách các action được gán cho role chỉ là một phần; hệ thống còn phải kiểm tra **quan hệ giữa subject với đúng resource**. Bỏ kiểm tra này có thể gây Broken Object Level Authorization (BOLA/IDOR).

## 7. Đưa action vào quy trình thực thi ở server

Một thiết kế hữu ích tách **đánh giá chính sách** khỏi **thực thi kết quả**:

```mermaid
flowchart TD
    A[Người dùng hoặc service yêu cầu thao tác] --> B[Server xác thực chủ thể]
    B --> C[Handler gán action nghiệp vụ]
    C --> D[Đọc resource và context tin cậy]
    D --> E[PDP: đánh giá subject/action/resource/context]
    E -->|Permit| F[PEP cho chạy thao tác có kiểm soát]
    E -->|Deny hoặc lỗi chính sách| G[PEP từ chối]
    F --> H[Áp dụng ràng buộc khi ghi và kiểm toán]
    G --> I[Phản hồi phù hợp và kiểm toán]
```

**PDP** (Policy Decision Point) trả kết quả cấp quyền. **PEP** (Policy Enforcement Point) nằm trên đường đi bắt buộc của thao tác: nó bảo đảm quyết định `Deny` thật sự ngăn truy cập. Hai vai trò có thể ở cùng một service hoặc tách thành các thành phần khác nhau.

Dưới đây là ví dụ TypeScript minh họa riêng action `course:update` và `course:publish`:

```ts
type CourseAction = "course:update" | "course:publish";
type CourseRole = "viewer" | "editor" | "publisher";

type Subject = {
  id: string;
  tenantId: string;                 // Đã xác minh membership ở backend.
  roles: ReadonlySet<CourseRole>;    // Nạp từ nguồn tin cậy.
};

type Course = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "approved" | "published";
  version: number;
};

// PDP: action có ý nghĩa nghiệp vụ độc lập với HTTP method.
function isAllowed(
  subject: Subject,
  action: CourseAction,
  course: Course,
): boolean {
  if (subject.tenantId !== course.tenantId) return false;

  switch (action) {
    case "course:update":
      return subject.roles.has("editor")
        && subject.id === course.ownerId
        && course.status === "draft";

    case "course:publish":
      return subject.roles.has("publisher")
        && course.status === "approved";

    default:
      return false; // Không cấp quyền cho action chưa được định nghĩa.
  }
}

// PEP: handler publish tự gán đúng action, không tin action từ body.
async function publishCourse(req: RequestContext, res: ResponseContext) {
  const subject = req.authenticatedSubject;
  const course = await courseRepository.findById(req.params.id);

  // Không để tài nguyên khác tenant lộ qua endpoint.
  if (!course || course.tenantId !== subject.tenantId) {
    return res.sendStatus(404);
  }

  if (!isAllowed(subject, "course:publish", course)) {
    await audit(subject, "course:publish", course.id, "deny");
    return res.sendStatus(403);
  }

  // Chốt chuyển trạng thái theo version/điều kiện trong transaction.
  const published = await courseRepository.publishIfApproved({
    courseId: course.id,
    tenantId: subject.tenantId,
    expectedVersion: course.version,
    actorId: subject.id,
  });
  if (!published) return res.sendStatus(409);

  await audit(subject, "course:publish", course.id, "permit");
  return res.sendStatus(204);
}
```

Các kiểu `RequestContext`, `ResponseContext`, repository và `audit` là giao diện giả định để minh họa, không phải thư viện chạy độc lập. Trong ứng dụng thực tế, `publishIfApproved` cần thực hiện điều kiện tenant, status và version ở thao tác ghi/transaction để tránh tài nguyên bị thay đổi giữa lúc kiểm tra và lúc ghi (*time of check/time of use*); tùy yêu cầu có thể cần kiểm tra lại hiệu lực quyền và phiên bản chính sách khi giao dịch kết thúc.

Điều cần chú ý:

- **Action là hằng số phía server:** `"course:publish"` gắn với nhánh xuất bản. Client không thể đổi thành `course:update` để né điều kiện.
- **Role và tenant là dữ liệu tin cậy:** token hoặc session phải được xác minh, membership có thể cần nạp lại khi thu hồi quyền.
- **Action không thay thế xác minh resource:** phải kiểm tra đúng đối tượng, tenant, chủ sở hữu, trạng thái và điều kiện khác.
- **Deny phải được chặn trước tác động:** không thực hiện chuyển trạng thái rồi mới trả `403`.
- **Phần ghi vẫn phải có guard:** nếu course đang `approved` chuyển thành trạng thái khác, thao tác publish không được đi qua chỉ vì được `Permit` trước đó.

## 8. Những lỗi thường gặp khi thiết kế action

### 8.1. Dùng một action cho mọi thao tác “chỉnh sửa”

API `PATCH /courses/{id}` chấp nhận cả `title`, `status` và `ownerId`, nhưng chỉ kiểm tra `course:update`. Người được sửa tiêu đề có thể tự xuất bản hoặc chuyển chủ sở hữu. Khắc phục bằng cách tách action nhạy cảm (`course:publish`, `course:transfer_owner`), xác thực payload và bảo vệ chuyển trạng thái ở service/database.

### 8.2. Kiểm tra role nhưng không biết action

Điều kiện `if (isAdmin) allow` xuất hiện rải rác khiến một `tenant_admin` có thể vô tình có toàn quyền xóa, xuất dữ liệu hoặc cấp vai trò cao hơn. Cần xác định **action cụ thể** và phạm vi nguồn lực mà role ấy quản lý.

### 8.3. Đồng nhất `GET` với mọi quyền đọc

`GET /reports/export?tenantId=B` có thể xuất hàng nghìn bản ghi, còn `GET /documents/{id}` chỉ xem một tài liệu. Nếu cả hai chỉ kiểm tra `read`, hệ thống có thể bỏ qua hạn chế xuất hàng loạt. Cần ánh xạ action theo nghiệp vụ thực sự.

### 8.4. Chỉ kiểm tra action ở UI

Nút “Xuất bản” bị ẩn với người thiếu quyền, nhưng API vẫn chấp nhận gọi trực tiếp. Action chỉ thực sự được bảo vệ khi **server xác minh** ở endpoint hoặc service mà mọi đường gọi phải đi qua.

### 8.5. Kiểm tra action mà bỏ qua tenant hoặc object

Một `editor` tenant A có `course:update` nhưng đoán ID khóa học tenant B. Nếu kiểm tra `editor` là đủ thì vẫn sửa được đối tượng trái phép. Cần đánh giá đủ subject–action–resource–context và lọc dữ liệu theo tenant.

### 8.6. Thiếu hành động nhạy cảm trong danh mục

Quy trình “mời người dùng” có thể gán luôn role quản trị mà chỉ kiểm tra `user:invite`. Nếu việc gán role đòi quyền riêng, cần kiểm tra `membership:assign_role` và giới hạn tập role được phép cấp. Khi một thao tác gồm nhiều bước, có thể cần **nhiều action** hoặc một action cấp cao được thiết kế bao hàm đủ các bước có chủ đích.

### 8.7. Lỗi đánh giá policy được coi là cho phép

Một action không khớp hoặc policy engine không khả dụng mà hệ thống mặc định `Permit` có thể gây vượt quyền. Thiết kế nên theo **deny by default/fail closed** với cơ chế xử lý lỗi rõ ràng; nếu có quyết định `NotApplicable` hay `Indeterminate`, phải định nghĩa cách kết hợp thành quyết định thực thi an toàn.

## 9. Kiểm toán hành động và quản lý chính sách

Danh mục action ổn định giúp kiểm toán nhất quán giữa các giao diện. Với các hành động quan trọng, một bản ghi kiểm toán có thể gồm:

```json
{
  "timestamp": "2026-06-01T09:30:00Z",
  "actorId": "u-12",
  "tenantId": "tenant-A",
  "action": "course:publish",
  "resourceType": "course",
  "resourceId": "course-42",
  "decision": "deny",
  "reasonCode": "COURSE_NOT_APPROVED",
  "policyVersion": "v3",
  "traceId": "req-abc123"
}
```

Thời điểm và định danh trong ví dụ là dữ liệu minh họa. Log audit nên bảo vệ khỏi sửa đổi trái phép và tránh chứa token, mật khẩu hoặc nội dung cá nhân không cần thiết. Khi action có nhiều ảnh hưởng, cần xác định rõ **đang log quyết định**, **kết quả thao tác**, hay cả hai: `Permit` không bảo đảm ghi dữ liệu đã thành công; một transaction có thể bị xung đột và trả `409`.

Việc thêm action mới thường kéo theo các quyết định vận hành: ai được cấp action đó, chính sách nào cho phép, có cần bước phê duyệt hay xác thực bổ sung, endpoint nào sử dụng, và các log/cảnh báo nào theo dõi lạm dụng. Quy tắc này nên được quản lý phiên bản, có người phê duyệt và được kiểm thử trước khi áp dụng.

## 10. Kiểm thử action và điểm thực thi

Để kiểm thử đúng, cần xem **action là đầu vào của quyết định** và xác minh **kết quả thực tế** sau khi API xử lý.

Giả sử chính sách của phần 6:

| Subject | Action | Resource/context | Kết quả mong đợi |
| --- | --- | --- | --- |
| Editor tenant A, owner | `course:update` | Khóa học tenant A, `draft` | `Permit` |
| Editor tenant A, owner | `course:publish` | Khóa học tenant A, `approved` | `Deny` vì không có role `publisher` |
| Publisher tenant A | `course:publish` | Khóa học tenant A, `approved` | `Permit` |
| Publisher tenant A | `course:publish` | Khóa học tenant A, `draft` | `Deny` vì trạng thái chưa hợp lệ |
| Publisher tenant A | `course:publish` | Khóa học tenant B, `approved` | `Deny` vì khác tenant |
| Viewer tenant A | `course:update` | Khóa học tenant A, `draft` | `Deny` |
| Editor tenant A, không phải owner | `course:update` | Khóa học tenant A, `draft` | `Deny` |
| Người dùng bất kỳ | Action không có trong danh mục | Khóa học bất kỳ | `Deny` |

**Tầng 1 — kiểm thử quyết định (PDP).** Với hàm `isAllowed`, truyền các bộ `subject/action/course` và kiểm tra kết quả mong đợi. Thêm ca thiếu thuộc tính, policy không áp dụng và role bị thu hồi. Nếu ngôn ngữ hỗ trợ enum/union, xác minh action không hợp lệ bị loại từ biên của hệ thống.

**Tầng 2 — kiểm thử thực thi (PEP).** Gửi yêu cầu HTTP thực đến `POST /courses/{id}/publish`, dùng session của `viewer` hoặc `editor`, thử ID tài nguyên của tenant khác, thay `action` trong body, thử xuất bản khóa học đang `draft`. Xác nhận yêu cầu bị từ chối, **trạng thái trong database không đổi** và không có tác dụng phụ như phát thông báo xuất bản. Không chỉ dựa vào mã phản hồi HTTP.

**Tầng 3 — các đường thay thế.** Nếu xuất bản cũng có thể đến từ WebSocket, GraphQL, job nền hay service nội bộ, cần kiểm tra chính sách `course:publish` được áp dụng nhất quán. Kiểm thử cả điều kiện cạnh tranh khi trạng thái đổi ngay trước thao tác ghi, và cơ chế thu hồi role/membership khi quyền đã được cache.

Ví dụ một đặc tả kiểm thử tích hợp ngắn:

```text
Given: editor tenant A, khóa học course-42 thuộc A ở trạng thái approved
When:  POST /courses/course-42/publish với session editor
Then:  API trả phản hồi từ chối phù hợp (ví dụ 403)
And:   course-42 vẫn có status = approved trong database
And:   không tạo sự kiện CoursePublished

Given: publisher tenant A, khóa học course-99 thuộc tenant B
When:  POST /courses/course-99/publish với session publisher tenant A
Then:  API từ chối hoặc che giấu tài nguyên (ví dụ 404)
And:   course-99 trong tenant B không thay đổi
```

## 11. Bài tập áp dụng

Một nền tảng có các vai trò `student`, `teacher`, `course_admin`. Hệ thống cho phép xem khóa học, sửa giáo trình, gửi bài kiểm tra, chấm điểm, xuất bảng điểm và thêm giáo viên vào khóa học.

Hãy thực hiện lần lượt:

1. Đề xuất một danh mục action theo định dạng `resource:verb`. Phân biệt rõ **nộp bài** (`submission:submit`) với **chấm bài** (`submission:grade`), **xem điểm** (`grade:read`) với **xuất bảng điểm** (`grade:export`).
2. Ghi điều kiện subject–action–resource–context của `submission:grade`: giáo viên có quyền chấm trong **khóa học/tenant liên quan**, bài nộp đã được ghi nhận và chưa bị khóa điểm.
3. Chỉ rõ PEP cần đặt ở endpoint nào, kể cả API tải xuống bảng điểm và tác vụ xuất báo cáo chạy nền.
4. Viết ít nhất một ca cho phép và ba ca từ chối: sai role, sai khóa học/tenant và trạng thái không hợp lệ. Mỗi ca phải kiểm tra rằng thao tác bị từ chối **không thay đổi dữ liệu**.

Gợi ý tự kiểm tra: nếu giáo viên có thể chấm bài ở khóa học A nhưng có thể sửa hoặc xuất điểm của khóa học B chỉ bằng cách thay ID, mô hình action hoặc phần enforcement của bạn đang thiếu ràng buộc cấp tài nguyên.

## Ghi nhớ

**Action là “làm gì” trong bộ tứ subject–action–resource–context.** Muốn phân quyền chính xác, action phải mang nghĩa nghiệp vụ rõ ràng, có mức chi tiết tương ứng với rủi ro và gắn với tài nguyên cụ thể. RBAC giúp biết vai trò nào có thể yêu cầu action; ABAC, quyền cấp đối tượng và ranh giới tenant quyết định thêm điều kiện của trường hợp cụ thể. Chỉ khi server thực thi được quyết định `Permit/Deny`, quản lý chính sách và kiểm toán được action, hệ thống mới thực sự kiểm soát quyền truy cập.
