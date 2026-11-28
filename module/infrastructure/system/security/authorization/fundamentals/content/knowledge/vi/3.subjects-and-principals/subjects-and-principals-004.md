# Anonymous subject: chủ thể chưa xác thực trong phân quyền

## Mục tiêu học tập

Một người chưa đăng nhập vẫn có thể gửi yêu cầu đến server: xem trang giới thiệu, đọc khóa học công khai, tìm kiếm tài liệu hoặc bắt đầu đăng ký tài khoản. Vì thế, hệ thống **vẫn cần đánh giá quyền truy cập cho yêu cầu không có danh tính đã xác thực**. Khái niệm **anonymous subject** (chủ thể ẩn danh/chưa xác thực) giúp mô hình hóa tình huống này một cách tường minh.

Sau bài học, bạn có thể:

1. Giải thích anonymous subject là gì, và phân biệt với authenticated principal, guest account, tài khoản dịch vụ và chủ thể có định danh giả.
2. Đặt anonymous subject vào mô hình **subject–action–resource–context** để ra quyết định authorization.
3. Thiết kế chính sách truy cập công khai theo hành động, trạng thái đối tượng, phạm vi tenant và điều kiện ngữ cảnh.
4. Triển khai xử lý yêu cầu chưa đăng nhập ở server mà không vô tình bỏ qua kiểm tra quyền.
5. Kiểm thử các trường hợp thiếu thông tin xác thực, token không hợp lệ, đối tượng riêng tư, truy cập chéo tenant và lỗi rò rỉ dữ liệu.

## 1. Anonymous subject là gì?

Trong mô hình phân quyền, **subject** là thực thể yêu cầu thực hiện một hành động lên tài nguyên. **Principal** thường chỉ danh tính hoặc thực thể bảo mật mà hệ thống dùng để xác thực, gán quyền và truy vết thao tác. Tùy kiến trúc, hai từ này có thể được dùng gần nhau.

**Anonymous subject** biểu diễn yêu cầu mà hệ thống **chưa có danh tính chủ thể đã được xác thực**. Ví dụ người truy cập website chưa đăng nhập gửi:

```http
GET /api/courses/course-42
Host: academy.example
```

Server biết đang có một yêu cầu đọc khóa học, nhưng chưa biết đó là người dùng có tài khoản nào. Điều này **không đồng nghĩa yêu cầu không có quyền**. Chính sách có thể cho phép `course:read` khi khóa học đã xuất bản và được đặt công khai.

Ngược lại, cùng người truy cập đó không được tự động sửa khóa học, xem bài kiểm tra riêng tư hoặc liệt kê học viên chỉ vì trang web hỗ trợ truy cập ẩn danh.

### Một số khái niệm gần nhau nhưng khác nhau

| Khái niệm | Đã có danh tính được xác thực? | Ví dụ | Lưu ý |
| --- | --- | --- | --- |
| **Anonymous subject** | Chưa | Khách chưa đăng nhập xem danh mục khóa học công khai | Chỉ được phép các hành động mà chính sách dành cho truy cập ẩn danh |
| **Authenticated user principal** | Có | Người học `u-17` có session hợp lệ | Quyền còn phụ thuộc role, tenant, quan hệ với đối tượng và context |
| **Guest account** | Có thể có | Khách được cấp tài khoản tạm với ID riêng | Nếu đã được xác thực bằng cơ chế hợp lệ, đó là principal có danh tính và quyền giới hạn; không mặc nhiên là anonymous |
| **Pseudonymous subject** | Tùy cơ chế | Người dùng được nhận biết bằng định danh bí danh | “Không dùng tên thật” không có nghĩa “chưa xác thực” |
| **Service principal** | Thường có | `svc-reporting` dùng workload identity | Không coi service là anonymous chỉ vì không phải con người |
| **Capability bearer** | Có thể không xác thực danh tính cá nhân | Người sở hữu link chia sẻ có token hợp lệ | Quyền có thể đến từ token/chứng cứ sở hữu; cần đánh giá như một hình thức credential riêng |

Một cookie theo dõi lượt ghé thăm, địa chỉ IP hoặc browser fingerprint **không tự trở thành bằng chứng xác thực danh tính**. Chúng có thể hỗ trợ giới hạn tốc độ hoặc phát hiện lạm dụng, nhưng không nên dùng để suy ra người đó là chủ tài khoản nào.

## 2. Anonymous subject trong mô hình quyết định cấp quyền

Một quyết định authorization có thể viết:

```text
authorize(subject, action, resource, context) -> Permit | Deny
```

Với một lượt xem công khai:

| Thành phần | Giá trị minh họa |
| --- | --- |
| `subject` | `{ kind: "anonymous" }` |
| `action` | `course:read` |
| `resource` | `course-42`, tenant A, `visibility=public`, `status=published` |
| `context` | Phạm vi website/tenant đang phục vụ, thời điểm, điều kiện chia sẻ |
| `decision` | `Permit` nếu chính sách công khai đáp ứng đủ điều kiện |

Nếu đổi `action` thành `course:update`, quyết định chuyển thành `Deny`. Nếu vẫn là `course:read` nhưng tài nguyên trở thành `visibility=private` hoặc `status=draft`, kết quả cũng phải được xét lại.

Điểm quan trọng là: **không có phiên đăng nhập không có nghĩa là bỏ qua authorization**. Hệ thống cần một subject rõ ràng và áp dụng một chính sách rõ ràng.

### Authentication và authorization giải quyết hai câu hỏi khác nhau

**Authentication** trả lời “đã xác minh được danh tính ai?”. Với anonymous subject, câu trả lời là **chưa có danh tính đã xác thực**. **Authorization** vẫn phải trả lời “với chủ thể chưa xác thực này, hành động đang yêu cầu có được phép trên tài nguyên cụ thể không?”.

Hệ thống nên tránh suy luận:

- “Không có token” `=>` “bỏ qua middleware phân quyền”.
- “API công khai” `=>` “mọi phương thức và mọi đối tượng của API đều công khai”.
- “Đã thấy ID tài nguyên” `=>` “được phép xem nội dung”.
- “Không biết người gửi” `=>` “không cần kiểm toán hoặc giới hạn truy cập”.

**Nguyên tắc tốt:** cho phép ẩn danh bằng chính sách tường minh, với phạm vi hẹp và mặc định từ chối đối với những hành động chưa được khai báo.

## 3. Biểu diễn anonymous subject trong ứng dụng

Ở một số framework, principal của request thiếu đăng nhập được biểu diễn bằng `null` hoặc `undefined`. Việc này khả thi nhưng khiến logic kiểm tra quyền dễ rơi vào nhánh “nếu không có user thì bỏ qua”.

Một mô hình rõ ràng hơn là **kiểu dữ liệu có phân biệt trạng thái**:

```ts
type AnonymousSubject = {
  kind: "anonymous";
};

type AuthenticatedSubject = {
  kind: "authenticated";
  userId: string;
  memberships: ReadonlyArray<{
    tenantId: string;
    roles: ReadonlyArray<"member" | "editor">;
  }>;
};

type Subject = AnonymousSubject | AuthenticatedSubject;
```

Lợi ích là hàm cấp quyền luôn nhận được một `subject` hợp lệ: hoặc `anonymous`, hoặc `authenticated`. Khi chủ thể chưa xác thực, không có `userId`, `role` hay `tenantId` tự bịa.

Một số hệ thống RBAC biểu diễn người chưa đăng nhập bằng pseudo-role `anonymous` hoặc `public`. Cách này có thể phù hợp, miễn là pseudo-role ấy được gán **bởi server**, có ý nghĩa được tài liệu hóa và không được xem là thành viên tenant hay người dùng đã xác thực.

### Phân biệt “không cung cấp credential” và “credential không hợp lệ”

Hai trường hợp này không giống nhau:

1. **Không có credential:** Server có thể biểu diễn là `AnonymousSubject` trên endpoint cho phép truy cập tùy chọn đăng nhập.
2. **Có credential nhưng hết hạn, bị sửa hoặc không hợp lệ:** Server cần xử lý lỗi xác thực theo quy tắc đã định, thường là trả `401` và yêu cầu xác thực lại.

Đừng tự động hạ một yêu cầu mang token không hợp lệ thành anonymous rồi tiếp tục xử lý như thể không có vấn đề. Điều đó có thể che giấu lỗi phiên, gây trải nghiệm khó hiểu, và trong một số luồng tạo ra hành vi quyền không mong muốn. Nếu sản phẩm chủ ý cho phép fallback về nội dung công khai, cần nêu rõ chính sách, bảo đảm phản hồi chỉ chứa dữ liệu công khai và kiểm thử hành vi này.

### Anonymous session không đồng nghĩa authenticated session

Website có thể cấp cookie phiên tạm cho khách để lưu giỏ hàng hoặc tiến độ biểu mẫu. Cookie đó giúp liên kết những yêu cầu của cùng một phiên nhưng **chưa chứng minh danh tính tài khoản người dùng**. Chỉ khi có cơ chế xác thực phù hợp mới được nâng trạng thái principal sang `authenticated`. Khi đăng nhập, nên thay hoặc luân chuyển session ID để giảm nguy cơ session fixation.

## 4. “Public” phải được định nghĩa ở cấp hành động và tài nguyên

Một tài nguyên được truy cập công khai thường cần **nhiều điều kiện cùng đúng**. Ví dụ, chính sách đọc khóa học công khai:

```text
Permit anonymous course:read khi:
  course.status == "published"
  AND course.visibility == "public"
  AND course nằm trong phạm vi website/tenant được yêu cầu
  AND không có quy tắc giới hạn công khai bổ sung nào bị vi phạm

Ngược lại: Deny
```

Không nên dùng một cờ `isPublic` để tự động mở mọi hành động. “Xem công khai” khác với “sửa công khai”, “xuất toàn bộ dữ liệu”, “nhận xét ẩn danh” hoặc “chia sẻ quyền cho người khác”.

| Yêu cầu của anonymous subject | Điều kiện mẫu | Kết quả tham khảo |
| --- | --- | --- |
| Xem danh mục khóa học | Chỉ trả khóa học công khai đã xuất bản trong phạm vi cho phép | `Permit`, nhưng phải lọc kết quả |
| Đọc khóa học công khai đã xuất bản | Đúng resource, tenant và trạng thái | `Permit` |
| Đọc khóa học riêng tư | Không có quyền đọc công khai | `Deny` |
| Đọc khóa học còn là bản nháp | Chưa được xuất bản | `Deny` |
| Sửa hoặc xóa khóa học | Không được khai báo là hành động anonymous | `Deny` |
| Xem danh sách người học và điểm số | Dữ liệu riêng tư | `Deny` |
| Gửi biểu mẫu đăng ký tài khoản | Luồng đăng ký đang mở và qua các lớp bảo vệ phù hợp | Có thể `Permit` cho action `account:register` |
| Để lại bình luận ẩn danh | Chính sách riêng của sản phẩm, kiểm duyệt/giới hạn lạm dụng | Có thể cho phép nếu được thiết kế rõ |

Các quyết định trên là **chính sách minh họa**, không phải quy tắc bắt buộc cho mọi sản phẩm. Ví dụ, một thư viện công cộng có thể cho phép tải tệp mà không đăng nhập; hệ thống hồ sơ học sinh thì không.

### “Công khai trong tenant” và “công khai trên Internet” không giống nhau

Hệ thống nhiều tenant có thể có các mức hiển thị:

- `private`: chỉ chủ sở hữu hoặc người được phân quyền.
- `tenant_visible`: chỉ thành viên đã xác thực trong cùng tenant.
- `public`: khách chưa đăng nhập có thể xem, nhưng phạm vi công khai vẫn phải được định nghĩa rõ.

Từ `public` có thể có nghĩa “ai có URL của website tenant A đều xem được”, hoặc “mọi người trên Internet xem được qua danh mục chung”. Chính sách phải ghi rõ nghĩa nào đang được dùng. Tenant A không nên vô tình để lộ tài nguyên của tenant B vì truy vấn không lọc theo tenant.

Khi server nhận `tenantId` từ đường dẫn, tên miền hoặc header, nó cần ánh xạ và kiểm chứng nguồn đó theo cấu hình tin cậy. **Không xem `tenantId` do client gửi là bằng chứng thành viên tenant.** Với truy cập anonymous, không có membership để dựa vào; việc chọn phạm vi website và thuộc tính công khai của resource càng quan trọng.

### “Biết link” chưa chắc là “công khai”

Link chứa token truy cập một lần, mã mời hoặc signed URL có thể cho phép người **sở hữu token** xem tài nguyên mà không cần đăng nhập tài khoản. Đây là **quyền dựa trên capability/credential**, khác với chính sách mở cho **mọi anonymous subject**.

Ví dụ:

```text
GET /shared/document-42?token=<secret>
```

Server phải kiểm tra chữ ký hoặc khả năng tra cứu token, phạm vi tài nguyên, hành động được cấp, thời hạn và điều kiện thu hồi. Không nên gộp yêu cầu có token hợp lệ với `anonymous` thông thường, hoặc coi một ID ngẫu nhiên khó đoán là bằng chứng quyền nếu chính sách không chủ ý như vậy.

## 5. Thiết kế danh mục action cho người chưa đăng nhập

Action phải phản ánh **ý nghĩa nghiệp vụ**, không chỉ dựa trên HTTP method:

| Đường vào | Action đề xuất | Có thể dùng anonymous? |
| --- | --- | --- |
| `GET /catalog/courses` | `course:list_public` | Có, chỉ liệt kê nội dung hợp lệ |
| `GET /catalog/courses/{id}` | `course:read_public` hoặc `course:read` kèm điều kiện công khai | Có, với tài nguyên hợp lệ |
| `POST /accounts/register` | `account:register` | Có nếu hệ thống mở đăng ký |
| `POST /auth/login` | Luồng xác thực với giới hạn lạm dụng riêng | Có thể nhận request chưa xác thực; bản thân đăng nhập là quá trình authentication |
| `POST /courses/{id}/comments` | `comment:create` | Tùy chính sách, mặc định từ chối nếu chưa chủ ý mở |
| `PATCH /courses/{id}` | `course:update` | Không theo chính sách minh họa |
| `GET /reports/grades/export` | `grades:export` | Không |
| `POST /tenants/{id}/members` | `membership:invite` | Không theo chính sách minh họa |

Có hai cách đặt tên thường gặp:

1. Tách action như `course:read_public` khi đó là một khả năng nghiệp vụ độc lập.
2. Dùng chung `course:read`, rồi để chính sách xét `subject.kind` và các thuộc tính của resource.

Không có một lựa chọn đúng cho mọi hệ thống. Nếu dùng chung `course:read`, phải bảo đảm **resource và subject luôn được kiểm tra**; nếu tách `course:read_public`, không được để handler chỉ đổi tên action mà bỏ kiểm tra trạng thái/visibility.

Nên thống nhất danh mục action giữa REST API, GraphQL, server rendering, job xuất nội dung và các dịch vụ nội bộ. Ẩn liên kết “Đọc tiếp” trên giao diện chỉ là hỗ trợ trải nghiệm, không thể thay thế quyết định truy cập tại server.

## 6. Ví dụ triển khai ở server

Giả sử nền tảng có khóa học thuộc nhiều tenant. Khách chưa đăng nhập có thể đọc khóa học đã xuất bản và công khai. Thành viên được xác thực có thể đọc thêm khóa học trong tenant của họ; editor có thể sửa khóa học bản nháp do chính mình sở hữu.

Đoạn TypeScript sau minh họa **hàm đánh giá quyền (PDP)** với subject tường minh:

```ts
type Subject =
  | { kind: "anonymous" }
  | {
      kind: "authenticated";
      userId: string;
      memberships: ReadonlyArray<{
        tenantId: string;
        roles: ReadonlyArray<"member" | "editor">;
      }>;
    };

type Action = "course:read" | "course:update";

type Course = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "published";
  visibility: "public" | "tenant_visible" | "private";
  title: string;
};

type Context = { requestedTenantId: string };

function canPerform(
  subject: Subject,
  action: Action,
  course: Course,
  context: Context,
): boolean {
  // Tài nguyên phải nằm trong website/tenant đang phục vụ.
  if (course.tenantId !== context.requestedTenantId) return false;

  // Nhánh công khai: áp dụng cho cả khách và người đã đăng nhập.
  if (
    action === "course:read" &&
    course.status === "published" &&
    course.visibility === "public"
  ) {
    return true;
  }

  // Những trường hợp còn lại cần danh tính đã xác thực.
  if (subject.kind === "anonymous") return false;

  const membership = subject.memberships.find(
    (item) => item.tenantId === course.tenantId,
  );
  if (!membership) return false;

  if (action === "course:read") {
    // Đọc tài nguyên dành cho thành viên; tài nguyên "private"
    // chỉ chủ sở hữu được xem theo chính sách ví dụ.
    if (course.visibility === "private") {
      return subject.userId === course.ownerId;
    }
    return membership.roles.includes("member")
      || membership.roles.includes("editor");
  }

  if (action === "course:update") {
    return membership.roles.includes("editor")
      && course.ownerId === subject.userId
      && course.status === "draft";
  }

  return false;
}
```

Hàm trên có các đặc điểm:

- Anonymous subject **chỉ** được đọc khóa học thỏa chính sách công khai; không có quyền sửa.
- Một tài liệu `private` không thể được đọc chỉ nhờ biết ID.
- Membership trong tenant được dùng cho tài nguyên không công khai.
- Role, owner, tenant và trạng thái tài nguyên không được lấy từ dữ liệu client tự khai.
- Kết quả mặc định là `false` khi action không phù hợp hoặc không đáp ứng điều kiện.

Ở ứng dụng thực tế, cần định nghĩa thêm các action và policy cho tài nguyên `tenant_visible` cùng những nhóm quyền khác, tùy thiết kế sản phẩm. Ví dụ cố ý đơn giản để làm rõ **anonymous là một trạng thái của subject**; không có dữ liệu owner hay role đi kèm nó.

### Thực thi kết quả tại API (PEP)

Một handler server cần kiểm soát cả dữ liệu đầu vào và kết quả trả về:

```ts
// Các API minh họa: cần được cài đặt trong ứng dụng thực tế.
async function getCourse(req: RequestContext, res: ResponseContext) {
  // Không có credential -> { kind: "anonymous" }.
  // Credential không hợp lệ -> lỗi xác thực được xử lý thành 401.
  const subject: Subject = await resolveOptionalAuthentication(req);

  // Tenant lấy qua định tuyến/cấu hình đã kiểm chứng trên server.
  const requestedTenantId = resolveTrustedTenant(req);
  const course = await courseRepository.findById(req.params.id);

  // PEP: mọi request, kể cả anonymous, phải qua authorization.
  if (
    !course ||
    !canPerform(subject, "course:read", course, { requestedTenantId })
  ) {
    return res.sendStatus(404); // Không tiết lộ đối tượng riêng tư.
  }

  // Chỉ trả những trường được phép hiển thị ở ngữ cảnh này.
  return res.json(serializeVisibleCourse(course, subject));
}
```

**Lưu ý:** `resolveOptionalAuthentication`, `resolveTrustedTenant`, repository và serializer là giao diện minh họa. Trong triển khai thật, lớp xác thực phải xác minh chữ ký, thời hạn, audience/session và các ràng buộc tương ứng trước khi tạo principal có danh tính. Trường hợp cung cấp credential không hợp lệ cần được xử lý theo chính sách xác thực, thông thường là `401`; không được biến thành user hợp lệ chỉ bằng cách đọc payload token.

Tách vai trò giúp dễ kiểm toán:

| Trách nhiệm | Ví dụ |
| --- | --- |
| Authentication | Từ credential hợp lệ tạo `AuthenticatedSubject`, hoặc từ yêu cầu không có credential tạo `AnonymousSubject` |
| Policy Decision Point (PDP) | `canPerform(subject, "course:read", course, context)` |
| Policy Enforcement Point (PEP) | Handler dừng và không trả dữ liệu nếu quyết định bị từ chối |
| Policy Administration Point (PAP) | Nơi quản lý quy tắc hiển thị công khai, quyền member/editor, phiên bản policy |
| Policy Information Point (PIP) | Repository lưu `visibility`, `status`, tenant, owner, membership |
| Audit | Ghi action, phạm vi, quyết định và kết quả phù hợp mức nhạy cảm |

### Tài nguyên công khai cũng cần lọc ở cấp truy vấn

Với endpoint liệt kê, chỉ kiểm tra `course:list_public` một lần rồi trả **toàn bộ** bảng khóa học là sai. Truy vấn phải giới hạn tập kết quả:

```sql
SELECT id, title, description
FROM courses
WHERE tenant_id = :requested_tenant_id
  AND status = 'published'
  AND visibility = 'public'
ORDER BY published_at DESC
LIMIT :page_size;
```

`:requested_tenant_id` phải là giá trị đã được xác minh từ định tuyến/cấu hình tin cậy và được truyền bằng tham số truy vấn, không ghép trực tiếp chuỗi SQL. Các trường trả về cần là trường được phép công khai; việc lọc hàng không tự động bảo đảm mọi cột đều an toàn. Nếu có quyền xem chéo tenant theo chủ đích, chính sách và truy vấn phải diễn tả phạm vi đó tường minh.

## 7. Mã phản hồi HTTP và ranh giới truy cập

Khi một anonymous subject yêu cầu tài nguyên riêng tư, server có một số cách phản hồi phù hợp với thiết kế:

| Tình huống | Cách phản hồi thường gặp | Điều cần bảo đảm |
| --- | --- | --- |
| Không đăng nhập nhưng yêu cầu endpoint chỉ cho tài khoản | `401 Unauthorized` | Yêu cầu xác thực trước khi tiếp tục |
| Đã xác thực, nhưng không có action hoặc thiếu phạm vi | `403 Forbidden` | Không thực hiện thao tác trái quyền |
| Yêu cầu tài nguyên không tồn tại hoặc cần che giấu sự tồn tại | `404 Not Found` | Không lộ thông tin về đối tượng riêng tư qua phản hồi |
| Credential hết hạn hoặc không hợp lệ | Thường `401 Unauthorized` | Không biến credential hỏng thành quyền truy cập đã xác thực |
| Vượt ngưỡng gửi yêu cầu | `429 Too Many Requests` | Rate limit hỗ trợ chống lạm dụng, không thay thế authorization |

Tên chuẩn HTTP `401 Unauthorized` có thể gây nhầm lẫn: trên thực tế nó thường báo cần **authentication**; `403 Forbidden` thường báo hệ thống hiểu yêu cầu nhưng từ chối thực hiện vì quyền.

Có thể dùng `404` thay `403` để giảm khả năng liệt kê tài nguyên ở những API phù hợp. Tuy nhiên, việc chọn mã HTTP không đủ bảo vệ: **dữ liệu hoặc tác động trái phép phải thực sự bị chặn** trước khi gửi phản hồi.

## 8. Các lỗi bảo mật phổ biến với anonymous subject

### 8.1. Tự động bỏ qua kiểm tra quyền khi không có user

Ví dụ lỗi:

```ts
if (req.user) {
  await requirePermission(req.user, "document:read");
}
return sendDocument(req.params.id);
```

Ở đây người chưa đăng nhập **không chạy nhánh kiểm tra** nhưng vẫn nhận tài liệu. Cách đúng là luôn tạo subject tường minh, sau đó kiểm tra `subject + action + resource + context` và chỉ trả nội dung khi được phép.

### 8.2. Chỉ bảo vệ endpoint danh sách, quên endpoint chi tiết

Danh sách công khai lọc `visibility='public'`, nhưng `GET /documents/{id}` trả trực tiếp theo ID mà không kiểm tra. Người truy cập thử các ID liên tiếp có thể xem bản nháp hoặc tài liệu riêng tư. Đây là một dạng **Broken Object Level Authorization (BOLA/IDOR)**. Cả truy vấn danh sách lẫn truy cập từng đối tượng đều cần chính sách tương ứng.

### 8.3. Coi mọi tài nguyên trong một tenant là công khai

Website tenant A đăng một khóa học công khai, nhưng endpoint mở cả tài liệu nội bộ của tenant A vì chỉ xét `tenantId`. Điều kiện công khai phải được đánh giá ở **từng resource và từng action**, không suy ra từ sự tồn tại của trang công khai.

### 8.4. Token rỗng/hỏng bị coi như “đăng nhập thành công”

Middleware chỉ giải mã một phần token hoặc coi các giá trị header như `X-User-Id` là danh tính. Người dùng có thể giả mạo principal. Cần xác thực credential theo cơ chế chuẩn; anonymous subject không được nhận role/tenant membership do client khai báo.

### 8.5. Lẫn dữ liệu cá nhân vào phản hồi công khai

Một endpoint `course:read` có thể được phép hiển thị tiêu đề và giới thiệu, nhưng serializer trả kèm email giảng viên, ghi chú nội bộ, số điện thoại học viên hoặc cấu hình kiểm thử. **Quyền đọc đối tượng không mặc nhiên đồng nghĩa mọi trường dữ liệu đều công khai.** Cần giới hạn các trường hiển thị, hoặc áp dụng chính sách ở cấp trường nếu nghiệp vụ yêu cầu.

### 8.6. Cache làm lộ dữ liệu của người đã đăng nhập

Một endpoint vừa phục vụ anonymous vừa phục vụ thành viên có thể tạo phản hồi khác nhau theo principal. Nếu CDN hoặc cache chia sẻ lưu nội dung riêng tư của thành viên rồi trả cho khách ẩn danh, authorization ở origin vẫn chưa đủ. Cần thiết kế khóa cache/headers theo tenant và phạm vi quyền; phản hồi cá nhân hóa thường cần `Cache-Control: private` hoặc `no-store` tùy tính chất. Chỉ cho cache công khai các dữ liệu **thực sự giống nhau và an toàn cho mọi đối tượng nhận**.

### 8.7. Nhầm các cơ chế chống lạm dụng với authorization

Rate limiting, CAPTCHA, WAF, `robots.txt` hoặc CORS có vai trò riêng; không chứng minh anonymous được phép đọc tài nguyên. CORS chủ yếu điều chỉnh việc trình duyệt chia sẻ phản hồi qua các nguồn gốc, không phải cơ chế cấp quyền cho API trên Internet. Kẻ gửi HTTP trực tiếp vẫn cần bị kiểm tra authorization.

### 8.8. Cho phép thay đổi trạng thái thông qua “API công khai”

Endpoint đăng ký, gửi form hoặc bình luận có thể chủ động cho anonymous thực hiện thao tác ghi. Điều đó **không đồng nghĩa mọi thao tác POST đều được mở**. Phải giới hạn action, payload, mức độ ghi, kiểm tra đầu vào, chính sách chống spam và quy định cần thiết với phiên/cookie. Với thay đổi trạng thái sử dụng cookie, cần đánh giá CSRF và các biện pháp phù hợp.

## 9. Kiểm toán, giám sát và quyền riêng tư

Không có tài khoản đăng nhập không có nghĩa hệ thống không thể ghi nhận một sự kiện truy cập. Audit cho action nhạy cảm hoặc bị từ chối có thể lưu:

```json
{
  "timestamp": "2026-06-01T09:30:00Z",
  "subjectKind": "anonymous",
  "action": "course:read",
  "tenantId": "tenant-A",
  "resourceType": "course",
  "resourceId": "course-42",
  "decision": "deny",
  "reasonCode": "RESOURCE_NOT_PUBLIC",
  "policyVersion": "v4",
  "traceId": "req-xyz123"
}
```

Dữ liệu trong log là ví dụ. **Đừng tự tạo `userId` giả cho khách ẩn danh** rồi dùng nó như danh tính đã xác thực. Có thể dùng request ID hoặc session ID tạm để điều tra lỗi, nhưng phải phân biệt với danh tính người dùng. Nếu thu thập IP, user agent hoặc chỉ dấu chống lạm dụng, cần giới hạn mục đích, thời gian lưu và khả năng truy cập log theo chính sách bảo vệ dữ liệu.

Nên theo dõi số lượng từ chối truy cập đối tượng riêng tư, lượt đoán ID liên tiếp, khối lượng truy vấn bất thường, lỗi xác thực token và tỉ lệ lỗi theo tenant. **Audit và rate limit là lớp hỗ trợ**; chúng không sửa được một endpoint thiếu PEP.

Chính sách công khai cũng cần người sở hữu và quy trình thay đổi. Khi một khóa học chuyển từ `published/public` sang `private`, các API, cache, bản sao tìm kiếm và đường tải tệp cần phản ánh trạng thái mới theo yêu cầu thu hồi quyền của hệ thống.

## 10. Kiểm thử anonymous subject

Giả sử khóa học `course-42` thuộc tenant A và ứng dụng áp dụng chính sách ở phần 6:

| Subject | Action | Resource và ngữ cảnh | Kết quả kỳ vọng |
| --- | --- | --- | --- |
| Anonymous | `course:read` | Khóa học A, `published/public`, website tenant A | `Permit` |
| Anonymous | `course:read` | Khóa học A, `draft/public` | `Deny` |
| Anonymous | `course:read` | Khóa học A, `published/private` | `Deny` |
| Anonymous | `course:update` | Khóa học A, bất kỳ trạng thái | `Deny` |
| Anonymous | `course:read` | Khóa học tenant B khi đang phục vụ website A | `Deny` theo chính sách ví dụ |
| Thành viên hợp lệ tenant A | `course:read` | Khóa học A, `tenant_visible` | `Permit` |
| Thành viên hợp lệ tenant B | `course:read` | Khóa học A, `tenant_visible` | `Deny` |
| Credential đã hết hạn | `course:read` | Yêu cầu mang credential hỏng | Lỗi xác thực theo thiết kế, thường `401` |
| Anonymous | `course:list_public` | Danh sách có cả nội dung public/private | Chỉ trả các mục được phép công khai |

### Kiểm thử quyết định (PDP)

Tạo nhiều bộ `subject/action/resource/context` và gọi trực tiếp `canPerform`. Xác minh không có nhánh nào vô tình truy cập `subject.userId` khi subject là anonymous; kiểm tra chính sách mặc định từ chối khi resource ở tenant khác, chưa xuất bản hoặc không công khai.

### Kiểm thử API thực tế (PEP)

Gửi HTTP mà **không có cookie hoặc Authorization header**, thử đọc bản nháp và ID riêng tư, thử đổi `tenantId` trong query/header, gửi `PATCH` trực tiếp, thêm `role=editor` vào body. Xác minh dữ liệu không bị lộ, bản ghi không thay đổi và không phát sinh tác dụng phụ.

```text
Given: Không có phiên đăng nhập; course-42 thuộc tenant A, status=draft
When:  GET /api/courses/course-42
Then:  Không trả nội dung course-42; phản hồi từ chối/che giấu phù hợp

Given: Không có phiên đăng nhập; course-43 thuộc tenant A, published/public
When:  GET /api/courses/course-43
Then:  Trả đúng các trường được phép công khai
And:   Không có email riêng tư, ghi chú nội bộ hoặc danh sách học viên

Given: Không có phiên đăng nhập; course-43 là public
When:  PATCH /api/courses/course-43 với body { "role": "editor" }
Then:  Từ chối và trạng thái dữ liệu không thay đổi

Given: Không có phiên đăng nhập; danh mục gồm course-public và course-private
When:  GET /api/catalog/courses
Then:  Chỉ có course-public trong kết quả và thông tin phân trang phù hợp
```

Thêm kiểm thử **session/token không hợp lệ**, chuyển trạng thái từ public sang private, caching/CDN, GraphQL resolver, xuất tệp và những đường truy cập dữ liệu phụ khác. Nếu có action cho anonymous tạo dữ liệu, phải kiểm tra cả giới hạn tốc độ, payload, khả năng CSRF và sự tách biệt tenant theo nghiệp vụ.

### Một checklist ngắn cho code review

1. Endpoint đang nhận anonymous **có được mở có chủ đích** không? Action nào được phép?
2. Chủ thể anonymous được biểu diễn rõ ràng, và token không hợp lệ được xử lý đúng chứ?
3. Chính sách kiểm tra **action, object, visibility, status, tenant/context** ở nguồn dữ liệu tin cậy chứ?
4. Quyết định `Deny` có được áp dụng ở server trước khi đọc/trả dữ liệu hoặc ghi thay đổi không?
5. Danh sách, tìm kiếm, serializer, cache và URL tải tệp có cùng ranh giới công khai không?
6. Unit test và integration test đã chứng minh tài nguyên riêng tư **không bị lộ hoặc thay đổi** chưa?

## 11. Bài tập vận dụng

Một hệ thống cho phép khách chưa đăng nhập xem phần giới thiệu khóa học và tải tài liệu mẫu; người học đã đăng nhập có thể xem bài tập cá nhân; giảng viên có thể chấm điểm trong tenant của mình.

Hãy thiết kế:

1. Kiểu `Subject` tách `anonymous`, `authenticated` và nếu cần, credential dạng capability cho link chia sẻ.
2. Danh mục action `course:read`, `material:download_sample`, `assignment:read`, `submission:grade` cùng chính sách phân quyền cho từng loại.
3. Ma trận kiểm thử tối thiểu gồm khách xem bài giới thiệu, khách đoán ID bài tập riêng tư, khách gửi token hỏng, người học cố chấm bài, giảng viên thử chấm bài của tenant khác.
4. Điểm thực thi cho cả giao diện web, API tải tệp, endpoint xuất hàng loạt và tác vụ nền, kèm cách kiểm tra dữ liệu không bị trả về ngoài phạm vi.

**Tự kiểm tra:** nếu đổi ID hoặc bỏ header Authorization có thể giúp người truy cập xem tài liệu mà chính sách không cho phép, hệ thống đang có vấn đề ở quyết định cấp quyền, điểm thực thi, hoặc cả hai.

## Ghi nhớ

**Anonymous subject là chủ thể chưa có danh tính được xác thực, nhưng vẫn là đầu vào hợp lệ của hệ thống authorization.** Quyền truy cập công khai phải được khai báo tường minh theo **subject, action, resource và context**, trong đó trạng thái xuất bản, mức hiển thị và ranh giới tenant quyết định tài nguyên có thật sự mở cho khách hay không. RBAC, ABAC, quyền cấp đối tượng, quản lý chính sách, kiểm toán và kiểm thử vẫn cần áp dụng phù hợp. Mấu chốt là mọi đường truy cập qua server phải thực thi quyết định quyền, ngay cả khi người gửi chưa đăng nhập.
