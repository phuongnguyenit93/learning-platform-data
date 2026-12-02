# Form action authorization: kiểm soát quyền khi gửi biểu mẫu web

## Mục tiêu học tập

Khi người dùng nhấn **Lưu**, **Gửi duyệt**, **Phê duyệt** hoặc **Xóa** trên trang web, trình duyệt thường gửi một biểu mẫu (*HTML form*) hoặc một request tương đương do JavaScript tạo ra. Thuộc tính HTML `action` cho biết **đích gửi request**, còn `method` cho biết **phương thức HTTP**. Không thuộc tính nào tự xác nhận người gửi **được phép thực hiện hành động nghiệp vụ**.

**Form action authorization** là việc server xác minh **chủ thể nào được thực thi hành động nào, trên đối tượng nào, trong ngữ cảnh nào**, mỗi khi biểu mẫu được gửi. Không thể coi một nút bị ẩn, trường hidden, URL action ít người biết, CSRF token hợp lệ hoặc validation chạy ở browser là quyết định phân quyền.

Bài thuộc chương **Web authorization** trong module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Nội dung gắn với mục tiêu module: phân biệt **authentication** và authorization theo **subject–action–resource–context**, thực hành RBAC, ABAC, quyền theo đối tượng và tenant, thực thi ở server, quản trị chính sách, kiểm toán và kiểm thử các lỗ hổng truy cập.

Học xong, bạn có thể:

1. Phân biệt **HTML form action** với **canonical business action** và quyết định cấp quyền.
2. Thiết kế server-side PEP/PDP/PIP cho các form tạo, sửa, phê duyệt, từ chối, xóa và upload.
3. Giải thích **authentication, authorization, CSRF và validation** là các kiểm soát liên quan nhưng **không thay thế nhau**.
4. Ngăn lạm dụng `formaction`, `formmethod`, hidden inputs, `intent`, method override, mass assignment và nested object ID.
5. Áp RBAC/ABAC, ownership/ReBAC và tenant isolation theo từng form submission.
6. Giữ kiểm tra quyền đến **điểm commit** bằng transaction guards, version, idempotency và fail closed.
7. Kiểm thử UI và direct HTTP requests, phân biệt response từ chối với **thực sự không có side effect**.

## 1. Form action là gì, authorization là gì?

Một biểu mẫu HTML thông thường:

```html
<form action="/courses/course-42/content" method="post">
  <label>
    Tiêu đề
    <input name="title" value="Nhập môn lập trình">
  </label>
  <button type="submit">Lưu bản nháp</button>
</form>
```

Khi nhấn nút, browser gửi dữ liệu tới đường dẫn trong `action`, theo `method` đã khai báo. **HTML không biết người dùng có quyền cập nhật khóa học hay không.**

```text
<form action="...">    -> Chỉ định nơi gửi request
method="post"          -> Chỉ định HTTP method
<button>               -> Cơ chế kích hoạt gửi form
<input name="title">    -> Dữ liệu do browser/client gửi

Server:
  authentication      -> Ai đang gọi?
  authorization       -> Có được course:update_content trên course-42 không?
  validation          -> title hợp lệ về kiểu, độ dài, nghiệp vụ?
  execution guard     -> Quyền, trạng thái và version còn đúng khi commit?
```

Một client có thể bỏ qua form và gửi HTTP request trực tiếp bằng công cụ kiểm thử, script hoặc phần mềm khác. Vì vậy **nơi đáng tin để cấp quyền là backend**, không phải giao diện HTML.

### Ví dụ lỗ hổng

Một học viên được mở trang thông tin khóa học nhưng không thấy nút “Phê duyệt”. Tuy nhiên, người này biết endpoint:

```http
POST /api/tenants/tenant-A/courses/course-42/publication-requests/review-77/approve
Cookie: session=<session-cua-hoc-vien>
```

Nếu server chỉ yêu cầu đã đăng nhập rồi cập nhật `status="approved"`, đó là lỗi **Broken Function Level Authorization (BFLA)** dù giao diện không có nút.

## 2. Kịch bản xuyên suốt: sửa khóa học và phê duyệt xuất bản

Xét tenant A:

```text
course-42:
  tenantId = tenant-A
  status = draft
  version = 12

An:
  editor được phân công course-42

Bình:
  academic_reviewer được phân công course-42

Dũng:
  viewer course-42, không có quyền edit/approve

publication-request rev-77:
  courseId = course-42
  tenantId = tenant-A
  proposedBy = An
  status = pending
  courseVersionAtSubmission = 12
```

Hệ thống cần ba thao tác khác nhau:

| Form | Canonical action server | Chủ thể được phép theo ví dụ |
| --- | --- | --- |
| Lưu bản nháp | `course:update_content` | Editor được phân công, course còn draft |
| Phê duyệt đề nghị xuất bản | `course:approve_publication` | Reviewer hợp lệ, **khác người đề xuất**, request pending |
| Từ chối đề nghị xuất bản | `course:reject_publication` | Reviewer hợp lệ, request pending |
| Xuất bản thực tế | `course:publish` | Publisher/worker theo workflow riêng và approval còn hiệu lực |

**Phê duyệt không đồng nghĩa thực thi xuất bản**. Một biểu mẫu mang nhãn “Phê duyệt” không nên gọi trực tiếp `course:publish` trừ khi đó thực sự là action được policy và workflow thiết kế cho phép.

### Bất biến bảo mật

```text
Nếu actor thiếu một Permit đáng tin cho canonical action
trên resource/tenant/context đã xác minh:
  KHÔNG sửa course/proposal
  KHÔNG tạo event/job/email/file nghiệp vụ trái quyền
  KHÔNG tiết lộ dữ liệu ngoài scope
```

Một HTTP `403` được trả **sau khi** đã ghi database không đáp ứng bất biến này.

## 3. Threat model: những gì người dùng có thể thay đổi

Dữ liệu từ browser là **input không đáng tin** kể cả khi được render từ server trước đó.

Một user có thể:

- Dùng Developer Tools để bật nút `disabled` hoặc hiện phần form bị `hidden`.
- Thay `action` sang endpoint quản trị; thêm `formaction` trên submit button.
- Thay `method`, gửi `POST`/`PATCH` trực tiếp hoặc dùng method override.
- Sửa hidden inputs `courseId`, `tenantId`, `ownerId`, `role`, `approvedBy`, `intent`.
- Thêm property không có trên UI như `status=published` hoặc `isAdmin=true`.
- Gửi form submit trước khi client-side validation hoàn tất.
- Gửi lại request cũ khi tài nguyên đã đổi trạng thái hoặc quyền đã bị thu hồi.
- Đổi object ID sang course của người khác trong cùng tenant hoặc tenant khác.
- Gửi nhiều request cùng lúc để khai thác race condition.
- Gửi trực tiếp tới endpoint v1, AJAX/JSON, GraphQL hoặc worker không đi qua UI.
- Dùng cookie của người khác qua CSRF nếu hệ thống thiếu CSRF defense.
- Truyền dữ liệu form của một hành động vào endpoint của hành động khác.

**Threat model không chỉ có attacker chưa đăng nhập.** Một user hợp lệ với quyền thấp là nguồn kiểm thử quan trọng.

## 4. Authentication, authorization, CSRF và validation: bốn câu hỏi riêng

| Cơ chế | Trả lời câu hỏi | Không thay thế |
| --- | --- | --- |
| **Authentication** | Ai đang tạo request? | Người đó được sửa course nào |
| **Authorization** | Actor có quyền thực thi action trên resource/context này? | Form được gửi từ trang nào |
| **CSRF protection** | Request dùng credential dạng ambient (như cookie) có nguồn/ý định hợp lệ theo cơ chế CSRF không? | Quyền nghiệp vụ actor |
| **Input validation** | Dữ liệu có đúng schema/giới hạn/ngữ nghĩa không? | Actor có quyền cập nhật dữ liệu đó |

Ví dụ một POST có **session hợp lệ, CSRF token hợp lệ và title hợp lệ** vẫn bị **Deny** nếu actor chỉ là viewer.

Ngược lại, một editor có quyền sửa course nhưng request cross-site lạm dụng cookie vẫn phải vượt qua CSRF protection để thao tác được chấp nhận. **Có quyền không làm CSRF tự biến mất**.

### Hai kiểm thử phải độc lập

```text
Test A — Authorization:
  Dũng gửi POST hợp lệ, có CSRF token của chính Dũng,
  nhưng không có course:update_content.
  -> Deny.

Test B — CSRF:
  An có quyền course:update_content,
  nhưng request dùng cookie thiếu CSRF proof cần thiết.
  -> Reject.
```

Đừng chỉ kiểm thử “thiếu CSRF token” rồi cho rằng quyền update đã được bảo vệ.

## 5. Mô hình subject–action–resource–context cho form

Đối với `POST /courses/course-42/content`:

```text
subject:
  actualActorId = user:An
  activeTenantMembership = tenant-A
  rolesAtTenant = [content_editor]
  courseRelation = editor

action:
  course:update_content (do server xác định)

resource:
  id = course-42
  tenantId = tenant-A
  status = draft
  version = 12

context:
  requestedWriteFields = [title, description]
  requestAuthnFreshness = đáp ứng yêu cầu
  policyVersion = course-authz-v4
  serverTime = thời gian tin cậy
```

PDP xét actor/action/resource/context; PEP thực thi kết quả, không chỉ hiển thị/ẩn form.

### Đối với approval form

```text
subject = user:Binh
action = course:approve_publication
resource = publication request rev-77, course-42, tenant-A
context:
  review status = pending
  proposedBy = user:An
  course status/version = phù hợp đề nghị
  reviewer assignment active
  actor != proposedBy
```

Nếu client đổi `proposedBy` trong hidden input từ Bình sang An, PDP vẫn phải dùng **giá trị từ proposal store**.

## 6. RBAC, ABAC, ReBAC, ownership và tenant cùng tham gia

Không đủ khi chỉ có `isLoggedIn()` hay `hasRole("editor")` toàn account.

| Lớp policy | Minh họa |
| --- | --- |
| RBAC | User có `content_editor` hoặc `academic_reviewer` trong đúng tenant |
| ReBAC/object relation | User được phân công `editor` hoặc `reviewer` trên **course-42** |
| ABAC | Course còn `draft` để edit; review còn `pending` để approve |
| Ownership | Owner có các quyền **được định nghĩa rõ** trên course, không mặc định mọi quyền |
| Tenant isolation | Resource và membership thuộc cùng tenant authoritative |
| SoD | Người đề xuất không tự phê duyệt đề nghị của mình |
| Field-level | Edit title/description nhưng không sửa tenant/owner/status |
| Context | Session đủ độ tin cậy, token/approval còn hiệu lực, thời hạn và version |

### Tenant admin không mặc nhiên là reviewer mọi course

Một tenant admin có thể quản lý membership nhưng không được đọc mọi ghi chú nội bộ hoặc approve đề nghị do chính mình tạo nếu policy nghiệp vụ cấm. **Tên role không thay permission cho một action cụ thể**.

### Cùng tenant vẫn có BOLA

An có quyền sửa course 42 không đồng nghĩa được sửa course 43 dù cả hai cùng tenant A. Phải kiểm tra quan hệ editor/owner trên **object được gọi**.

## 7. HTML hiển thị quyền là UX, không phải enforcement

Giao diện nên giúp user biết mình có thể làm gì:

```html
<!-- Chỉ render khi view model server cho biết có thể lưu.
     Điều này không thay POST authorization. -->
<form action="/api/tenants/tenant-A/courses/course-42/content"
      method="post">
  <label for="title">Tiêu đề</label>
  <input id="title" name="title" required maxlength="200">
  <input type="hidden" name="_csrf" value="SERVER_ISSUED_TOKEN">
  <button type="submit">Lưu bản nháp</button>
</form>
```

Một ứng dụng khác có thể giữ nút disabled cùng thông báo vì sao không có quyền. Cả hai đều là **presentation**.

### Ẩn/disabled không bảo vệ endpoint

```html
<button type="submit" disabled>Phê duyệt</button>
```

User có thể bỏ disabled hoặc tự gửi request. Thậm chí một trang mà **không render form** vẫn không an toàn nếu endpoint tiếp tục nhận request trái quyền.

### Permission snapshot cấp cho frontend có thể lỗi thời

Một API có thể trả `canApprove=true` để UI hiển thị nút. Sau đó reviewer bị revoke. Khi submit, backend phải **đánh giá lại** quyền tại thời điểm request và trước commit theo consistency policy, không tin snapshot của UI.

## 8. Thuộc tính action/method không phải danh tính của business action

```html
<form action="/api/courses/course-42/approve" method="post">
  ...
</form>
```

`action` là đường dẫn HTTP, không phải policy decision. Một URL có chữ `approve` cũng không chứng minh caller có `course:approve_publication`.

Phân biệt:

```text
HTML form action URL:
  /api/tenants/A/courses/42/publication-requests/77/approve

Canonical business action:
  course:approve_publication

Trusted resource:
  proposal 77 -> course 42 -> tenant A

Actual actor:
  session principal, không phải input hidden

Enforcement:
  server route/domain service -> PEP/PDP -> guarded write
```

**Server tự mapping route/command tới canonical action**, không nhận action name tự chọn từ client như bằng chứng.

### Endpoint aliases và legacy routes

Nếu `POST /v1/course/42/set-status` cũng có thể approve/publish, nó phải đi qua cùng domain guard với endpoint mới. Đổi URL khó đoán, đổi tên button hoặc thêm middleware chỉ ở v2 không bảo vệ các entry point khác.

## 9. Nhiều nút submit, formaction và formmethod

Một HTML form có thể chứa nhiều submit buttons:

```html
<form action="/courses/course-42/save" method="post">
  <input name="title" value="Khóa học mới">

  <button type="submit" name="intent" value="save">
    Lưu bản nháp
  </button>

  <button
    type="submit"
    name="intent"
    value="submit-review"
    formaction="/courses/course-42/submit-review"
    formmethod="post">
    Gửi duyệt
  </button>
</form>
```

Thuộc tính `formaction`/`formmethod` trên submitter có thể ghi đè action/method của form. Client có thể tự gửi đến **bất kỳ endpoint mà họ biết**, không cần thực sự có nút.

### Quy tắc server

- Endpoint `/save` phải map tới `course:update_content`.
- Endpoint `/submit-review` phải map tới `course:request_publication_review`.
- Không xử lý `intent=approve` trên endpoint lưu nháp để thực hiện approval.
- Nếu thiết kế một endpoint nhận `intent`, server chỉ chấp nhận **enum các command được định nghĩa** rồi đánh giá authorization riêng **cho đúng command đã chọn**, không coi intent là quyền.
- Server không tin `formaction`, `formmethod`, labels hoặc thứ tự nút có thể chứng minh actor.

### Một lỗi dễ gặp

```ts
// SAI: kiểm tra một quyền "edit" rồi thực hiện mọi intent.
if (await canEditCourse(actor, course)) {
  if (req.body.intent === "approve") {
    await approvePublication(course.id);
  } else {
    await updateDraft(course.id, req.body);
  }
}
```

Nếu có nhiều business actions, mỗi nhánh phải có **canonical action và policy riêng**; thậm chí tốt hơn là routes/commands riêng để audit và bảo trì.

## 10. Hidden inputs không chứng minh quyền

Form có thể có:

```html
<input type="hidden" name="tenantId" value="tenant-A">
<input type="hidden" name="courseId" value="course-42">
<input type="hidden" name="ownerId" value="user-An">
<input type="hidden" name="role" value="academic_reviewer">
<input type="hidden" name="approved" value="true">
```

**Tất cả đều sửa được từ client**. Hidden nghĩa là không hiển thị thông thường, không có nghĩa bí mật hoặc được ký.

| Input | Có thể dùng làm | Không được dùng làm |
| --- | --- | --- |
| `courseId` | Selector để tìm object cần kiểm tra | Bằng chứng actor được sửa object |
| `tenantId` | Requested tenant scope | Bằng chứng object thuộc tenant đó |
| `ownerId` | Dữ liệu đề nghị trong quy trình transfer | Quyền owner hiện hành |
| `role` | Lựa chọn role để đề nghị cấp | Role đang có của actor |
| `approved` | Dữ liệu hiển thị/ý định từ client | Approval evidence đã xác minh |
| `userId` | Target user đề nghị | Danh tính actual actor |
| `_csrf` | CSRF proof do server cấp/kiểm tra | Permission trên course |
| `version` | Optimistic concurrency precondition | Version authoritative trong DB |

### Server phải tải thuộc tính nguồn từ PIP

Không để hidden `ownerId`, `tenantId` hoặc `isAdmin` đi thẳng vào PDP làm bằng chứng người dùng có quyền.

## 11. HTTP semantics: GET không được làm mutation nhạy cảm

Một form HTML có thể dùng `method="get"` hoặc `method="post"`. Trình duyệt không hỗ trợ trực tiếp mọi method trong HTML form truyền thống; ứng dụng có thể dùng AJAX hoặc method override cho `PATCH/PUT/DELETE`.

**GET nên chỉ truy xuất dữ liệu, không gây thay đổi nghiệp vụ nhạy cảm.** Ví dụ:

```html
<!-- SAI: mở link hoặc preview có thể kích hoạt xóa. -->
<a href="/courses/course-42/delete?confirm=true">Xóa khóa học</a>
```

Một crawler, link preview hoặc browser prefetch có thể truy cập GET. Bảo vệ bằng CSRF chỉ là một phần; thiết kế phải không dùng GET làm hành động xóa, cấp role hoặc duyệt.

### Các route minh họa

| HTTP endpoint | Canonical action | Form/UX |
| --- | --- | --- |
| `GET /courses/42/edit` | `course:read_edit_form` hoặc kiểm tra quyền đọc dữ liệu form | Render form với field đúng quyền |
| `POST /courses/42/content` | `course:update_content` | Lưu bản nháp |
| `POST /courses/42/reviews/77/approve` | `course:approve_publication` | Phê duyệt |
| `POST /courses/42/reviews/77/reject` | `course:reject_publication` | Từ chối |
| `POST /courses/42/archive` | `course:archive` | Lưu trữ |
| `GET /courses/42` | `course:read` | Trang sau redirect |

Phương thức/URL giúp định tuyến và xác định command; quyền vẫn phải xét trên actor/resource/context. **Một POST không tự an toàn hơn GET nếu thiếu authorization/CSRF.**

## 12. Method override và các đường vào bất ngờ

Một số framework hỗ trợ:

```http
POST /courses/course-42
Content-Type: application/x-www-form-urlencoded

_method=DELETE&reason=test
```

hoặc header `X-HTTP-Method-Override`. Nếu middleware authorization chạy dựa trên method **trước override** nhưng router thực thi `DELETE` **sau override**, có thể tạo bypass.

### Bất biến khi method override được hỗ trợ

1. Quy tắc override được áp ở bước được kiểm soát, trước mapping canonical action.
2. Chỉ cho method/route được thiết kế; không nhận override tùy ý.
3. CSRF và authorization xét **business action thật sự được thực thi**.
4. Không có một bản route bảo vệ POST nhưng DELETE alias bỏ guard.
5. Kiểm thử trực tiếp POST, method override, AJAX PATCH/DELETE và legacy routes.

Nếu không có nhu cầu hỗ trợ method override, **tắt tính năng** để giảm bề mặt tấn công. Đừng dựa vào việc UI không render input `_method`.

## 13. Form parsing, validation và mass assignment

Với `application/x-www-form-urlencoded`, `multipart/form-data` hoặc JSON, parser backend phải xác định chính xác những property nào action được phép nhận.

Ví dụ payload trái quyền:

```http
POST /api/tenants/tenant-A/courses/course-42/content
Content-Type: application/x-www-form-urlencoded

title=Khóa học mới&status=published&ownerId=attacker
```

Một editor được đổi `title` không được đổi `status` hoặc `ownerId`. Không làm:

```ts
// SAI: ghi mọi property có trong form.
await courseRepo.update(courseId, req.body);
```

### DTO allowlist theo command

```text
course:update_content accepts:
  title?: string
  description?: string
  expectedVersion?: integer (chỉ dùng concurrency precondition)
  _csrf: token (CSRF middleware xử lý, không ghi domain)

course:approve_publication accepts:
  optional reviewer comment theo policy
  _csrf: token
  không nhận approvedBy/role/tenant/status từ client
```

Không “lọc đi một số field nguy hiểm” kiểu blacklist; field mới sau này có thể vô tình được ghi. Dùng **allowlist** và từ chối unknown fields trong form nhạy cảm.

### Duplicate parameters và nested keys

```text
role=viewer&role=admin
ownerId=An&ownerId=attacker
settings[roles][0]=admin
__proto__[isAdmin]=true
```

Nếu validation đọc **giá trị đầu** nhưng ORM ghi **giá trị cuối**, hoặc parser cho nested object tự động, authorization/validation có thể kiểm tra dữ liệu khác thực tế. Cần thống nhất parser semantics, reject duplicate keys nếu schema không cho array, giới hạn độ sâu/body size và tránh prototype-pollution khi merge object.

## 14. CSRF defense là điều kiện bổ sung, không phải authorization

Khi cookie tự được gửi theo request, website bên ngoài có thể cố khiến browser của người có quyền gửi một state-changing request. **Cross-Site Request Forgery (CSRF)** cần được xử lý cho các hành động dựa trên ambient credentials.

Các kiểm soát phổ biến, tùy kiến trúc:

- Anti-CSRF token có tính không đoán được, bind với session hoặc cơ chế signed double-submit triển khai đúng.
- Kiểm tra `Origin` và/hoặc `Referer` theo allowlist tin cậy khi phù hợp.
- Session cookie với `Secure`, `HttpOnly` và `SameSite` thích hợp; không dùng mỗi SameSite thay cơ chế CSRF khi threat model yêu cầu nhiều lớp.
- Chặn state-changing GET và các content-type/cross-origin flow không phù hợp.
- Với AJAX, header CSRF chỉ được chấp nhận khi server verify; header name có mặt không tự là chứng cứ.
- Chú ý subdomain tin cậy, XSS và browser compatibility; CSRF token không giải quyết XSS cùng origin.

### Hai mẫu form

```html
<form action="/courses/course-42/content" method="post">
  <input type="hidden" name="_csrf"
         value="TOKEN_DUOC_SERVER_CAP_CHO_SESSION">
  <label for="course-title">Tiêu đề</label>
  <input id="course-title" name="title">
  <button type="submit">Lưu</button>
</form>
```

`_csrf` phải được middleware xác thực như anti-CSRF token; **nó không chứng minh** user có quyền update course.

### Kiểm tra độc lập

```text
1. Verify session + CSRF proof.
2. Load resource/tenant/role/assignment từ nguồn đáng tin.
3. PDP quyết định canonical action.
4. Validate field và business state.
5. Domain transaction guard + commit.
```

Thứ tự validation và lookup có thể điều chỉnh vì performance và chống rò tồn tại, nhưng **không được ghi hoặc tiết lộ dữ liệu trái quyền** trong bất kỳ nhánh nào.

## 15. Tạo mới resource: form create cần quyền trên parent

Với `POST /tenants/tenant-A/departments/department-2/courses`, course chưa tồn tại nên không thể kiểm tra owner của course mới.

```text
Virtual resource/collection:
  tenant-A/department-2/courses

Canonical action:
  course:create

Policy:
  authenticated actor
  AND membership active tenant-A
  AND actor có course:create trên department-2
  AND department-2 thực sự thuộc tenant-A
  AND input fields thuộc create allowlist
  AND ownership/tenant/status được gán theo policy server
```

Payload nguy hiểm:

```json
{
  "title": "Khóa mới",
  "tenantId": "tenant-B",
  "ownerId": "attacker",
  "status": "published"
}
```

Nếu client được chọn owner ban đầu, phải có **action chỉ định owner** hoặc ràng buộc target membership phù hợp; không tự suy mọi creator có quyền chọn bất kỳ owner/tenant.

### Gán thuộc tính server sau parsing

```ts
// Minh họa ý tưởng: body đã được parse allowlist.
const draft = {
  tenantId: verifiedParent.tenantId,
  departmentId: verifiedParent.id,
  ownerId: authenticatedActor.id,
  status: "draft" as const,
  title: parsed.title,
  description: parsed.description,
};
```

Không spread toàn bộ `req.body` sau các field do server tạo, vì có thể ghi đè `tenantId` và `ownerId`.

## 16. Nested form resource: parent ID không thay quyền trên object con

Một biểu mẫu chấm bài:

```http
POST /tenants/tenant-A/courses/course-42/submissions/submission-19/review
```

Backend có thể kiểm tra actor là reviewer của course 42, nhưng `submission-19` thực tế thuộc course 99. Nếu chỉ tin course ID trên URL, có BOLA/IDOR.

**Phải kiểm tra quan hệ từ source-of-truth:**

```text
submission.courseId == course.id
submission.tenantId == course.tenantId
course.tenantId == authorizedTenantId
actor có review action trên submission/course đúng scope
payload chỉ ghi field được phép review
```

Hidden `submissionId`, `studentId` hoặc `tenantId` vẫn là input chọn mục tiêu, không có thẩm quyền.

### Form có nhiều danh sách đối tượng

Các checkbox dạng `selectedIds[]=...` trong bulk form phải được kiểm tra **từng object**, không chỉ một object mẫu. Nếu policy all-or-nothing, gặp object trái quyền phải rollback toàn batch; nếu hỗ trợ partial results, phải định nghĩa và audit từng item.

## 17. PIP/PDP/PEP/PAP trong luồng form

```mermaid
sequenceDiagram
    participant B as Browser
    participant R as Server route / PEP
    participant P as PIP / Repositories
    participant D as PDP
    participant DB as Transactional DB
    B->>R: POST form action + session + CSRF
    R->>R: Authn + CSRF + strict parsing
    R->>P: Load course, request, membership, relations
    P-->>R: Trusted attributes
    R->>D: Decide canonical action
    D-->>R: Permit / Deny / NotApplicable / Indeterminate
    alt Valid Permit
        R->>DB: Recheck guards + commit + outbox
        DB-->>R: Applied / Conflict
    else No Permit
        R-->>B: Deny, no business side effects
    end
    R-->>B: Result / safe redirect
```

- **PIP (Policy Information Point):** cung cấp role, membership, owner, assignment, tenant, state, approval, version từ backend.
- **PDP (Policy Decision Point):** quyết định cho action được server xác định, trên đúng object/context.
- **PEP (Policy Enforcement Point):** thực thi Deny/Permit tại route/domain service và chống side effect.
- **PAP (Policy Administration Point):** quản trị action catalog, role permissions, SoD, workflow rules, versions/rollback.

Một framework chỉ có `requireLogin` middleware chưa bảo đảm có PEP cho từng business action.

## 18. TypeScript: hợp đồng dữ liệu dùng trong ví dụ

Ví dụ sau dùng TypeScript theo phong cách HTTP server và repository giả định. **Đây là mã giảng dạy**: các interface như `courseRepo`, `authn`, `approvalRepo` và `tx` phải được cài đặt bằng framework thực tế, không tự hoạt động khi sao chép nguyên đoạn.

### Principal, course và publication request

```ts
type Role =
  | "viewer"
  | "content_editor"
  | "academic_reviewer"
  | "publisher";

type CourseRelation = "viewer" | "editor" | "reviewer";

type VerifiedIdentity = {
  userId: string; // Đến từ authentication, không từ req.body.
};

type Membership = {
  userId: string;
  tenantId: string;
  roles: readonly Role[];
  status: "active" | "suspended" | "revoked";
  revision: number;
  expiresAtMs: number | null;
};

type Course = {
  id: string;
  tenantId: string;
  status: "draft" | "review_pending" | "approved" | "published";
  ownerId: string;
  title: string;
  description: string;
  version: number;
};

type PublicationRequest = {
  id: string;
  tenantId: string;
  courseId: string;
  proposedById: string;
  status: "pending" | "approved" | "rejected" | "revoked";
  courseVersionAtSubmission: number;
  revision: number;
  expiresAtMs: number | null;
};

type VerifiedContext = {
  actorId: string;
  tenantId: string;
  roles: ReadonlySet<Role>;
  relations: ReadonlySet<CourseRelation>;
  membershipRevision: number;
  course: Course;
  publicationRequest: PublicationRequest | null;
};

type Decision =
  | { effect: "Permit" }
  | { effect: "Deny"; reason: string };
```

Lưu ý: các type chứa từ `Verified` thể hiện **hợp đồng trust boundary**, không tự xác minh runtime. Không xây `VerifiedContext` bằng cách cast `req.body as VerifiedContext`.

## 19. PIP resolver: lấy tenant, membership và relation từ nguồn đáng tin

```ts
async function loadCourseContext(
  identity: VerifiedIdentity,
  requestedTenantId: string,
  courseId: string,
  requestId?: string,
): Promise<VerifiedContext | null> {
  const course: Course | null =
    await courseRepo.findById(courseId);

  if (!course || course.tenantId !== requestedTenantId) {
    return null;
  }

  const membership: Membership | null =
    await membershipRepo.findCurrent(
      identity.userId, course.tenantId,
    );

  const now = Date.now();
  if (
    !membership ||
    membership.userId !== identity.userId ||
    membership.tenantId !== course.tenantId ||
    membership.status !== "active" ||
    (membership.expiresAtMs !== null &&
      membership.expiresAtMs <= now)
  ) {
    return null;
  }

  const [relationRows, publicationRequest] = await Promise.all([
    relationRepo.activeForCourse({
      tenantId: course.tenantId,
      courseId: course.id,
      userId: identity.userId,
    }),
    requestId
      ? publicationRequestRepo.findById(requestId)
      : Promise.resolve(null),
  ]);

  const relations = new Set<CourseRelation>();
  for (const item of relationRows) {
    if (
      item.userId === identity.userId &&
      item.tenantId === course.tenantId &&
      item.courseId === course.id &&
      item.status === "active" &&
      (item.relation === "viewer" ||
        item.relation === "editor" ||
        item.relation === "reviewer")
    ) {
      relations.add(item.relation);
    }
  }

  if (
    requestId &&
    (!publicationRequest ||
      publicationRequest.id !== requestId ||
      publicationRequest.tenantId !== course.tenantId ||
      publicationRequest.courseId !== course.id)
  ) {
    return null;
  }

  return {
    actorId: identity.userId,
    tenantId: course.tenantId,
    roles: new Set(membership.roles),
    relations,
    membershipRevision: membership.revision,
    course,
    publicationRequest,
  };
}
```

Các kết quả repository phải có nguồn tin cậy; PIP lỗi là **thiếu khả năng quyết định an toàn**, không có nghĩa actor được mặc định quyền. Việc tải nhiều nguồn trong Promise.all cũng có thể thấy snapshot khác thời điểm: cần **transaction/version guards** tại commit.

### Phân biệt không tồn tại với PIP không khả dụng

Một course không tìm thấy hoặc nằm ngoài scope có thể trả 404 theo visibility policy. Nếu membership service timeout, nên báo lỗi hạ tầng thích hợp (ví dụ 503), không tự coi user là admin.

## 20. PDP: policy cho thao tác sửa và phê duyệt

Với policy minh họa:

- Sửa bản nháp: actor là owner hoặc vừa có role `content_editor` vừa có relation `editor`; course `draft`.
- Phê duyệt yêu cầu xuất bản: actor có role `academic_reviewer` và relation `reviewer`; proposal đang `pending`, course `review_pending`, version đúng, actor khác proposer và proposal chưa hết hạn.
- Từ chối cũng phải có action riêng; không tự suy `approve` và `reject` là một quyền.

```ts
function decideCourseFormAction(
  ctx: VerifiedContext,
  action:
    | "course:update_content"
    | "course:approve_publication"
    | "course:reject_publication",
  nowMs: number,
): Decision {
  if (ctx.tenantId !== ctx.course.tenantId) {
    return { effect: "Deny", reason: "TENANT_MISMATCH" };
  }

  if (action === "course:update_content") {
    const isOwner = ctx.course.ownerId === ctx.actorId;
    const assignedEditor =
      ctx.roles.has("content_editor") &&
      ctx.relations.has("editor");

    if (
      (isOwner || assignedEditor) &&
      ctx.course.status === "draft"
    ) return { effect: "Permit" };

    return { effect: "Deny", reason: "NOT_EDITOR_OR_DRAFT" };
  }

  const proposal = ctx.publicationRequest;
  if (
    !proposal ||
    proposal.tenantId !== ctx.course.tenantId ||
    proposal.courseId !== ctx.course.id ||
    proposal.status !== "pending" ||
    ctx.course.status !== "review_pending" ||
    ctx.course.version !== proposal.courseVersionAtSubmission ||
    (proposal.expiresAtMs !== null &&
      nowMs >= proposal.expiresAtMs)
  ) {
    return { effect: "Deny", reason: "REQUEST_NOT_APPLICABLE" };
  }

  if (
    !ctx.roles.has("academic_reviewer") ||
    !ctx.relations.has("reviewer") ||
    ctx.actorId === proposal.proposedById
  ) {
    return { effect: "Deny", reason: "REVIEWER_OR_SOD_DENIED" };
  }

  if (
    action === "course:approve_publication" ||
    action === "course:reject_publication"
  ) return { effect: "Permit" };

  return { effect: "Deny", reason: "UNKNOWN_ACTION" };
}
```

**Đây là policy ví dụ.** Có tổ chức cho owner sửa nội dung, nhưng không thể tự duyệt đề nghị của mình; có tổ chức yêu cầu hai approver hoặc phân tách approval/execution. Cần mô tả SoD và quorum cụ thể trong PAP.

### Vì sao `publicationRequest` phải authoritative?

Một input `<input name="proposedById">` có thể bị user chỉnh sửa. `proposedById` dùng để kiểm tra SoD phải lấy từ **đề nghị được lưu trong workflow store**.

## 21. Parser: strict form schema và field allowlist

Ví dụ parser nhận dữ liệu của action `course:update_content`; CSRF token đã được middleware xử lý trước đó, không đưa vào domain model.

```ts
type ContentPatch = {
  title?: string;
  description?: string;
};

type Parsed =
  | { ok: true; patch: ContentPatch; expectedVersion: number }
  | { ok: false; reason: string };

function parseContentForm(input: unknown): Parsed {
  if (!input || typeof input !== "object" ||
      Array.isArray(input)) {
    return { ok: false, reason: "BAD_FORM" };
  }

  const raw = input as Record<string, unknown>;
  const allowed = new Set([
    "title", "description", "expectedVersion",
  ]);

  if (Object.keys(raw).some(key => !allowed.has(key))) {
    return { ok: false, reason: "UNKNOWN_FIELD" };
  }

  if (
    (raw.title === undefined &&
      raw.description === undefined) ||
    (raw.title !== undefined &&
      (typeof raw.title !== "string" ||
        raw.title.length === 0 ||
        raw.title.length > 200)) ||
    (raw.description !== undefined &&
      (typeof raw.description !== "string" ||
        raw.description.length > 5000))
  ) {
    return { ok: false, reason: "BAD_CONTENT" };
  }

  // Form data truyền string; không dùng Number(" ") vì thành 0.
  if (
    typeof raw.expectedVersion !== "string" ||
    !/^(0|[1-9][0-9]*)$/.test(raw.expectedVersion)
  ) {
    return { ok: false, reason: "BAD_VERSION" };
  }

  const version = Number(raw.expectedVersion);
  if (!Number.isSafeInteger(version)) {
    return { ok: false, reason: "BAD_VERSION" };
  }

  return {
    ok: true,
    expectedVersion: version,
    patch: {
      ...(raw.title !== undefined
        ? { title: raw.title as string }
        : {}),
      ...(raw.description !== undefined
        ? { description: raw.description as string }
        : {}),
    },
  };
}
```

Với form HTML có `_csrf` trong body, middleware cần **đọc và xác minh token, sau đó truyền body domain đã loại trường transport này**, hoặc parser có một allowlist riêng cho `_csrf` rồi tuyệt đối không lưu field đó vào resource. Đừng để parser reject mọi request hợp lệ chỉ vì token còn trong body.

### Chú ý duplicate keys

Đoạn parser giả định body đã được **chuẩn hóa và kiểm soát duplicate keys** ở HTTP parsing layer. Với `title=A&title=B`, một số framework trả array hoặc chỉ lấy first/last. Cần **reject ambiguity** cho scalar fields, giới hạn body size và xử lý multipart riêng.

## 22. PEP handler cho form lưu bản nháp

```ts
async function saveDraftForm(
  req: RequestContext,
  res: ResponseContext,
) {
  const actor = await authn.requireVerifiedUser(req);
  if (!actor) return res.sendStatus(401);

  // Middleware CSRF đã verify session-bound proof.
  // Body ở đây đã bỏ _csrf, chuẩn hóa scalar fields.
  const parsed = parseContentForm(req.domainFormBody);
  if (!parsed.ok) return res.sendStatus(400);

  let ctx: VerifiedContext | null;
  try {
    ctx = await loadCourseContext(
      actor, req.params.tenantId, req.params.courseId,
    );
  } catch {
    await auditAuthorizationUnavailable(req);
    return res.sendStatus(503);
  }

  if (!ctx) return res.sendStatus(404);

  const decision = decideCourseFormAction(
    ctx, "course:update_content", Date.now(),
  );

  if (decision.effect !== "Permit") {
    await auditDenied(req, "course:update_content",
      decision.reason);
    return res.sendStatus(403);
  }

  if (parsed.expectedVersion !== ctx.course.version) {
    return res.sendStatus(409);
  }

  // Hợp đồng: domain service tái kiểm tra tenant, relation/role,
  // draft state, version và field allowlist ngay khi commit.
  const result = await courseService.updateDraftWithGuards({
    actorId: ctx.actorId,
    courseId: ctx.course.id,
    tenantId: ctx.tenantId,
    expectedCourseVersion: parsed.expectedVersion,
    expectedMembershipRevision: ctx.membershipRevision,
    requiredAction: "course:update_content",
    patch: parsed.patch,
  });

  if (result === "forbidden") return res.sendStatus(403);
  if (result === "conflict") return res.sendStatus(409);
  if (result !== "updated") return res.sendStatus(503);

  await auditApplied(req, "course:update_content", ctx.course.id);

  // Post/Redirect/Get khi dùng form truyền thống.
  return res.redirect(303,
    "/tenants/" + encodeURIComponent(ctx.tenantId) +
    "/courses/" + encodeURIComponent(ctx.course.id));
}
```

Các hàm service/audit/request context là **interfaces minh họa**. Việc có tên `updateDraftWithGuards` và truyền version **không tự chứng minh transaction an toàn**. Implementation phải thực sự kiểm tra hành động, quyền, field và state ở điểm ghi theo consistency contract.

### Redirect không thay authorization

Sau POST thành công, `303 See Other` giúp browser chuyển sang GET và giảm nguy cơ bấm Refresh gửi lại form. Endpoint GET vẫn phải có read authorization; không để response redirect trở thành đường lộ dữ liệu ngoài scope.

## 23. PEP cho form phê duyệt: action riêng, proposal binding và SoD

Một form phê duyệt không nên gửi `approvedById`/`role` hay trạng thái từ client như thẩm quyền:

```html
<form
  action="/api/tenants/tenant-A/courses/course-42/publication-requests/rev-77/approve"
  method="post">
  <input type="hidden" name="_csrf"
         value="SERVER_ISSUED_TOKEN">
  <label for="comment">Nhận xét duyệt</label>
  <textarea id="comment" name="comment" maxlength="1000"></textarea>
  <button type="submit">Phê duyệt đề nghị</button>
</form>
```

Server xác định:

```text
actual approver = authenticated session
canonical action = course:approve_publication
proposal target = rev-77 từ repository
course + tenant = source-of-truth
policy = reviewer + SoD + pending + version + TTL
```

### Handler minh họa

```ts
async function approvePublicationForm(
  req: RequestContext,
  res: ResponseContext,
) {
  const actor = await authn.requireVerifiedUser(req);
  if (!actor) return res.sendStatus(401);

  // Middleware CSRF/strict body parser xử lý phần transport;
  // chỉ nhận comment theo schema, không nhận approvedBy/status.
  const comment = parseApprovalComment(req.domainFormBody);
  if (!comment.ok) return res.sendStatus(400);

  let ctx: VerifiedContext | null;
  try {
    ctx = await loadCourseContext(
      actor,
      req.params.tenantId,
      req.params.courseId,
      req.params.reviewId,
    );
  } catch {
    await auditAuthorizationUnavailable(req);
    return res.sendStatus(503);
  }

  if (!ctx || !ctx.publicationRequest) {
    return res.sendStatus(404);
  }

  const decision = decideCourseFormAction(
    ctx, "course:approve_publication", Date.now(),
  );
  if (decision.effect !== "Permit") {
    await auditDenied(req, "course:approve_publication",
      decision.reason);
    return res.sendStatus(403);
  }

  // Phải tái kiểm tra role/reviewer relation, proposer != actor,
  // resource/tenant/status/expiry/version tại commit.
  const result = await publicationService.approveWithGuards({
    approverId: ctx.actorId,
    tenantId: ctx.tenantId,
    courseId: ctx.course.id,
    reviewId: ctx.publicationRequest.id,
    expectedReviewRevision: ctx.publicationRequest.revision,
    expectedCourseVersion: ctx.course.version,
    requiredAction: "course:approve_publication",
    comment: comment.value,
  });

  if (result === "forbidden") return res.sendStatus(403);
  if (result === "conflict") return res.sendStatus(409);
  if (result !== "approved") return res.sendStatus(503);

  await auditApplied(req, "course:approve_publication",
    ctx.publicationRequest.id);
  return res.redirect(303,
    "/tenants/" + encodeURIComponent(ctx.tenantId) +
    "/courses/" + encodeURIComponent(ctx.course.id) +
    "/publication-requests");
}
```

**Approval không đồng nghĩa publish.** Nếu có worker xuất bản sau khi duyệt, worker/domain service cần action `course:publish` và kiểm tra approval còn hiệu lực trong scope.

## 24. SQL và transaction guards: không cho request cũ vượt quyền

Một `POST` có thể Permit ở thời điểm `t1` rồi bị thu hồi quyền ở `t2` trước khi ghi ở `t3`. Đây là **TOCTOU — time-of-check/time-of-use**.

### Guard cho sửa draft

```sql
-- PostgreSQL-style: minh họa phần điều kiện khóa học.
UPDATE courses AS c
SET title = :new_title,
    version = version + 1
WHERE c.tenant_id = :verified_tenant_id
  AND c.course_id = :course_id
  AND c.status = 'draft'
  AND c.version = :expected_version
RETURNING c.course_id, c.version;
```

Query này **chưa kiểm tra** editor role, relation, membership hay field set. Không được xem nó là toàn bộ authorization chỉ vì có tenant/status/version.

### Đưa quyền liên quan vào kiểm tra tại ghi

```sql
-- Ví dụ giản lược; schema thực tế phải ràng buộc
-- relation, expiry, role và tenant đúng cách.
UPDATE courses AS c
SET title = :new_title,
    version = version + 1
WHERE c.tenant_id = :verified_tenant_id
  AND c.course_id = :course_id
  AND c.status = 'draft'
  AND c.version = :expected_version
  AND EXISTS (
    SELECT 1 FROM tenant_memberships AS m
    WHERE m.tenant_id = c.tenant_id
      AND m.user_id = :authenticated_actor_id
      AND m.status = 'active'
  )
  AND EXISTS (
    SELECT 1 FROM course_relations AS r
    WHERE r.tenant_id = c.tenant_id
      AND r.course_id = c.course_id
      AND r.user_id = :authenticated_actor_id
      AND r.relation = 'editor'
      AND r.status = 'active'
  );
```

Nếu policy yêu cầu **cả role `content_editor` và relation editor**, SQL minh họa còn cần role check hoặc một guard trong transaction. **Không được tự nới policy** khi chuyển PDP sang SQL.

### Approval transaction

```text
BEGIN TRANSACTION
  Lock publication request rev-77
  Lock course-42/approval state phù hợp
  Load current authenticated reviewer membership và relation
  Check request/course/tenant, status pending/review_pending
  Check course version == request.courseVersionAtSubmission
  Check requester != approver, expiry/quorum/policy
  If not Permit: ROLLBACK
  Else:
    UPDATE publication request status=approved, revision+1
    INSERT immutable approval evidence
    INSERT audit/outbox event tương ứng
COMMIT
```

Nếu role/membership nằm ở service khác DB, transaction SQL đơn lẻ không thể khóa chúng. Cần thiết kế **revocation consistency** qua revision/lease, kiểm tra lại hoặc kiến trúc tương đương; không hứa chặn revoke tức thì nếu hệ thống không hỗ trợ.

## 25. CSRF token, form replay và idempotency khác nhau

**CSRF token** bảo vệ một loại request forgery. Nó không mặc định có nghĩa “request chỉ chạy một lần”. Browser có thể double-click nút submit, retry mạng hoặc mở nhiều tab.

### Ví dụ nghiệp vụ dễ bị replay

Form `POST /courses/42/publish` có thể:

- Enqueue nhiều job xuất bản.
- Gửi nhiều email.
- Trừ quota nhiều lần.
- Tạo nhiều approval records khi click lặp.

### Cơ chế kiểm soát

1. **One-time workflow state:** `pending → approved` chỉ xảy ra đúng một lần theo policy.
2. **Idempotency key** bind session/actor, tenant, canonical action, resource, payload hoặc proposal version theo contract.
3. **Database uniqueness/conditional update:** chống xử lý double submit song song.
4. **Transactional outbox:** side effects phát sau commit hợp lệ.
5. **Response replay policy:** cùng key và cùng payload có thể trả kết quả cũ, nhưng không cho một actor khác dùng key để vượt quyền nhìn dữ liệu.
6. **Client disable button while sending:** giảm double-click, nhưng không thay các guard server.

```text
csrf proof:
  request đến từ ngữ cảnh được phép sử dụng session

idempotency proof:
  cùng nghiệp vụ không thực hiện trùng

authorization proof:
  actor có quyền action/resource/context hiện hành
```

Ba điều kiện này **không đồng nghĩa**.

## 26. Post/Redirect/Get và trạng thái sau submit

Với form truyền thống:

```text
Browser POST /content
  -> server authenticate + CSRF + authorize + write
  -> 303 See Other /courses/course-42
  -> Browser GET trang kết quả
```

Ưu điểm: giảm re-submission khi refresh, URL sau thao tác là trang GET, UX rõ hơn. Nhưng:

- 303 không thay idempotency/transaction guards.
- GET sau redirect phải có **read authorization riêng**.
- Không cho tham số `returnUrl` client chọn bất kỳ địa chỉ ngoài; tránh **open redirect** và rò dữ liệu.
- Flash message/notification không được chứa dữ liệu nhạy cảm từ form.
- Sau POST lỗi 403/409, không hiển thị success banner giả.
- Nếu form chứa secret, không phản chiếu toàn bộ body trong URL query sau redirect.

### Đừng tự “thành công” trên client

Nếu server trả Deny/Conflict/timeout, UI không được cập nhật state như đã được lưu chỉ vì nút bấm bị click. Optimistic UI phải rollback hoặc revalidate, đặc biệt với approve/delete.

## 27. Multi-step forms và workflow escalation

Một wizard thường có các bước:

```text
Bước 1: Nhập nội dung course
Bước 2: Xác nhận thông tin
Bước 3: Gửi duyệt
Bước 4: Reviewer phê duyệt
Bước 5: Publisher xuất bản
```

**Đi qua bước 1–2 trong UI không chứng minh được phép gọi bước 3–5.**

Một attacker có thể POST thẳng bước cuối hoặc thay workflow status. Server phải kiểm tra:

- Actor được phép làm **action của bước hiện tại** không?
- Workflow đang ở đúng trạng thái trước action không?
- Proposal/approval, actor/tenant/resource binding có khớp không?
- Các bước bắt buộc đã xảy ra qua nguồn đáng tin không?
- Có vi phạm Separation of Duties (maker ≠ checker) không?
- Thời hạn/phiên bản và policy migration còn hợp lệ không?

### Không tin step number từ form

```html
<input type="hidden" name="currentStep" value="5">
```

Đó là dữ liệu hiển thị, không phải **proof bước 4 đã được duyệt**. Nếu cần workflow state, hãy lấy từ server repository.

### Resume link

Một link resume wizard dài/ngẫu nhiên có thể chứa state identifier; nó không tự cấp quyền trên proposal. Nếu dùng một bearer capability cho resume, phải thiết kế token có scope/TTL/revocation và rõ ràng khác resource ID thông thường.

## 28. SSR, SPA, React Server Actions và hành động không qua form HTML

Một framework có thể gọi “server action”, “form action”, “loader/action”, “mutation” hoặc “command handler”. **Tên gọi framework không làm quyền tự an toàn**.

| Kiến trúc | Điểm cần bảo vệ |
| --- | --- |
| Server-rendered HTML | Form POST handler + session, CSRF, authorization |
| SPA fetch/AJAX | API mutation với actor/action/resource/tenant |
| React/Next server action | Function có thể bị gọi qua request phải tự enforce quyền |
| GraphQL mutation | Resolver/domain service guard, input allowlist |
| WebSocket command | Authorization trên mỗi command, không chỉ lúc connect |
| gRPC/RPC | Workload authn + user delegation + domain action |
| Background job | Actor/capability/approval còn hiệu lực theo policy |
| Legacy form endpoints | Không bypass action guard mới |

### Không tin “form chỉ render cho admin”

Ngay cả khi server-rendered form action không xuất hiện trong HTML cho viewer, endpoint có thể bị gọi trực tiếp. Tương tự, một server action chỉ được import trong component admin **không chứng minh mọi invocation của function là từ admin**.

### Trust boundary thực thi

```text
UI/HTML/SPA:
  Hiển thị action dựa trên permission snapshot cho UX

Server route/function/domain service:
  Authentication + CSRF khi phù hợp
  Trusted resource/tenant
  Canonical action
  Authorization + validation + execution guards
```

Nếu action handler nhận user ID trong argument, không dùng ID đó thay `authenticatedSession.userId`.

## 29. File upload, multipart forms và form nhận dữ liệu lớn

Form upload:

```html
<form action="/courses/course-42/materials"
      method="post"
      enctype="multipart/form-data">
  <input type="file" name="material">
  <input type="hidden" name="_csrf" value="SERVER_TOKEN">
  <button type="submit">Tải lên tài liệu</button>
</form>
```

Server cần:

1. Authentication + CSRF protection thích hợp.
2. Permission `course:upload_material` trên course đúng tenant.
3. Kiểm tra quota, content type/actual content, size, filename, extension, malware scan theo threat model.
4. Nếu upload direct-to-storage, **authorization trước khi phát hành upload capability**, scope vào object key, method và TTL.
5. Không chấp nhận `tenantId`, `storageKey`, `ownerId` client tự chỉ định tùy ý.
6. File chưa được kiểm tra/approve ở trạng thái quarantine, không tự công bố.
7. Gắn metadata đúng resource/tenant trong transaction, xử lý cleanup object nếu DB rollback.
8. Audit actor và result, không log file contents tùy ý.

### Tài nguyên trước và sau khi upload

Để giảm chi phí, server có thể xác minh quyền **trước khi nhận body lớn** nếu kiến trúc cho phép. Nhưng sau khi upload tạm, vẫn phải bảo vệ bước **attach/publish** vào course theo resource/current policy; một upload token cũ không là giấy phép publish vô hạn.

## 30. Bulk forms: quyền từng item và toàn thao tác

Một form quản trị có các checkbox:

```html
<form action="/courses/bulk-archive" method="post">
  <input type="checkbox" name="courseIds" value="course-42">
  <input type="checkbox" name="courseIds" value="course-99">
  <button type="submit">Lưu trữ mục đã chọn</button>
</form>
```

Nếu actor được archive course 42 nhưng không có quyền trên course 99, backend phải kiểm tra **từng object ID**, không lấy quyền của item đầu làm quyền cho toàn batch.

### Chọn semantics

- **All-or-nothing:** nếu bất kỳ item nào Deny hoặc state invalid, không archive mục nào; transaction/compensating mechanism phù hợp.
- **Per-item:** chỉ thực hiện mục hợp lệ và trả kết quả riêng cho mỗi mục; audit chính xác và không nói chung “đã thành công” với các mục bị từ chối.

Không được trả 403 cho toàn batch sau khi đã archive một số mục mà không có contract hỗ trợ partial results. Phải bảo vệ số lượng, duplicate IDs, loại object, tenant mix và TOCTOU.

## 31. Browser validation và accessibility: UX tốt nhưng phải có server validation

Các thuộc tính HTML:

```html
<input name="title" required minlength="3" maxlength="200">
<input name="expectedVersion" type="hidden" value="12">
<button type="submit">Lưu</button>
```

giúp browser hướng dẫn, nhưng user có thể gửi request không qua browser. Server kiểm tra type, size, allowed fields, constraint nghiệp vụ và permission.

### Cung cấp thông báo từ chối rõ nghĩa

- **401:** chưa đăng nhập/hết phiên, yêu cầu xác thực.
- **403:** có danh tính nhưng thiếu quyền cho action.
- **404:** che giấu resource ngoài scope theo policy.
- **409:** proposal/resource/version đã thay đổi; nên reload.
- **400/422:** payload sai cú pháp/validation; contract tùy ứng dụng.
- **503:** PIP/PDP không sẵn sàng, không thể xác minh quyền.

Thông báo không nên tiết lộ object, owner hoặc dữ liệu tenant khác. Không cho người dùng hiểu “đã lưu” khi thực tế đã bị Deny.

### Accessibility trong form action

- Dùng `<button type="submit">` thực sự cho thao tác gửi.
- Labels và error messages gắn với field qua `for`/`id` hoặc `aria-describedby` phù hợp.
- Dùng focus và live region hợp lý khi submit/validation lỗi.
- Nút disable là trạng thái UX, có giải thích khi thiếu quyền; không là enforcement.
- Confirmation cho destructive actions không thay kiểm tra server.
- Không khiến user vô tình thực hiện hành động khác vì nhiều nút cùng tên hoặc keyboard Enter gửi submitter mặc định.

## 32. Cache, session, authorization snapshot và policy rollout

Một trang edit có thể render lúc 10:00 khi An có permission, nhưng đến 10:05 An bị remove khỏi nhóm editor. Không thể dùng việc An **đã xem form trước đó** làm bằng chứng quyền khi submit lúc 10:10.

### Những nguồn stale state

- Permission flags trong frontend store/localStorage.
- Server-side rendered HTML từ cache chung.
- JWT chứa role cũ nhưng chưa có revocation strategy.
- PDP decision cache không có tenant/resource/action/version.
- Approval/proposal đã expire hoặc bị thu hồi.
- BFCached form chứa hidden version cũ.
- Multiple tabs cùng sửa object với version khác nhau.
- Policy rollout khiến node A và B dùng rule khác nhau.

### Quy tắc

- Trước state-changing action, backend dùng authority/context còn hiệu lực theo policy.
- Authorization cache key cần actor, tenant, action, resource, relevant context và policy/relationship revisions khi cần.
- Không cache HTML form chứa dữ liệu nhạy cảm cho nhiều principal bằng URL path chung.
- Với state-sensitive forms, dùng optimistic version/concurrency guard và yêu cầu reload khi conflict.
- Định nghĩa policy version và rule xử lý in-flight requests khi policy thay đổi.

**Biết URL cũ hoặc giữ form cũ không giữ lại permission đã bị thu hồi.**

## 33. Fail closed: lỗi nguồn quyền không được thành quyền ghi

Một số code patterns cần tránh:

```ts
// SAI: PIP timeout thì coi như được phép.
const allowed = await policyEngine.can(actor, action, resource)
  .catch(() => true);

// SAI: chỉ Deny bị chặn, undefined/NotApplicable đi tiếp.
if (decision?.effect !== "Deny") {
  await courseRepo.updateFromForm(req.body);
}

// SAI: không có membership thì dùng role mặc định admin.
const role = membership?.role ?? "admin";
```

Chỉ thực hiện khi PDP trả **Permit hợp lệ** và các nghĩa vụ/guards được đáp ứng.

| Trường hợp | Hành vi an toàn |
| --- | --- |
| Chưa authentication | Không xử lý state change |
| CSRF proof thiếu/sai | Reject nếu request thuộc phạm vi cần CSRF |
| Không có course/tenant binding | Không dùng client field làm mặc định |
| Role/relation bị revoke | Deny |
| Proposal đã approved/rejected | Không approve lần nữa trái workflow |
| PIP/PDP timeout | Không thực thi, lỗi hạ tầng phù hợp |
| NotApplicable/Indeterminate | Không suy Permit |
| Form unknown action/field | Reject hoặc Deny theo contract |
| Version mismatch | Conflict; không ghi đè |
| Audit obligation bắt buộc thất bại | Xử lý theo policy, không claim thành công |
| Worker job thiếu delegation | Không sử dụng quyền service account để bypass |

Fail closed không bắt buộc mọi lỗi phải trả HTTP `403`; điều cốt lõi là **không xảy ra business side effect trái quyền**.

## 34. Audit form submissions và phân biệt decision/outcome

Audit nên trả lời:

- Ai **thực sự** submit form?
- Action nghiệp vụ là gì, dù route/form label có tên khác?
- Resource và tenant nào được xác minh?
- Role/relation/policy version nào được dùng?
- Request/proposal/approval/version nào được áp?
- PDP Permit/Deny/Indeterminate hay lỗi nào?
- Transaction **Applied, Conflict hay NotExecuted**?
- Có worker/ủy nhiệm nào tiếp tục thao tác?

Mẫu:

```json
{
  "timestamp": "2026-11-28T10:30:00Z",
  "actorId": "user:An",
  "tenantId": "tenant-A",
  "action": "course:update_content",
  "resourceType": "course",
  "resourceId": "course-42",
  "requestedFields": ["title"],
  "resourceVersion": 12,
  "policyVersion": "course-authz-v4",
  "authorizationDecision": "Permit",
  "executionOutcome": "Conflict",
  "reasonCode": "EDITOR_REVOKED_BEFORE_COMMIT",
  "traceId": "req-form-217"
}
```

**Permit ở t1 không đồng nghĩa Applied ở t3.** Không ghi “Lưu thành công” hoặc gửi success email khi transaction bị rollback.

### Không log dữ liệu form không cần thiết

Không ghi raw CSRF token, session cookies, passwords, private notes, bài nộp học viên hoặc payment details. Với field nhạy cảm, ghi tên field và reason code trong log chung; lưu before/after values chỉ trong audit store có kiểm soát khi cần.

## 35. Test matrix: cùng endpoint, khác principal và context

Fixture:

```text
tenant A:
  course-42: draft, editor An, viewer Dũng
  course-43: review_pending, reviewer Bình
  publication request rev-77: course-43, proposedBy An, pending

tenant B:
  course-99: draft, editor Minh

Actors:
  An: content_editor tenant A, relation editor course-42
  Bình: academic_reviewer tenant A, reviewer relation course-43
  Dũng: viewer tenant A, no edit/review
  Minh: editor tenant B, no membership A
  revokedAn: An sau khi bị gỡ editor relation
```

### Ma trận xác thực và authorization

| Người gửi | Form/action | Trạng thái hoặc payload | Kỳ vọng |
| --- | --- | --- | --- |
| An | Save course-42 | title hợp lệ, draft | Permit |
| Dũng | Save course-42 | Có session và CSRF hợp lệ | Deny |
| Minh | Save course-42 | Có role editor ở tenant B | Deny |
| Anonymous | Save course-42 | Không đăng nhập | 401 |
| An | Save course-99 | ID course tenant B | Deny/404 |
| An | Save course-42 | status=published thêm vào body | 400/403 |
| An | Save course-42 | ownerId=An thêm vào body | 400/403 |
| An | Save course-42 | expectedVersion stale | 409/no write |
| revokedAn | Save course-42 | Form cũ, bookmark cũ | Deny |
| Bình | Approve rev-77 | Đúng course/tenant, khác proposer | Permit |
| An | Approve rev-77 | An là proposer | Deny |
| Dũng | Approve rev-77 | Không role reviewer | Deny |
| Bình | Approve rev-77 | Proposal ID/course khác | Deny |
| Bình | Approve rev-77 | Proposal đã approved | Deny/Conflict |
| Bình | Approve rev-77 | Hidden approvedBy giả | Không tin client |
| An | POST override DELETE | Thử route khác | Policy action thật phải chặn |
| An | Missing CSRF token | Cookie auth session | Reject theo CSRF policy |
| Editor | PIP timeout | Không giải được membership | Không ghi |
| Worker | Dùng job isAuthorized=true | Không có delegation | Không thực thi |
| User bất kỳ | GET xóa course | State-changing GET | Không xảy ra mutation |

Đối với mỗi ca âm tính, kiểm tra DB/outbox/job/email/file không đổi ngoài audit Deny hợp lệ.

**No-side-effect assertion (bất biến không có tác dụng phụ trái quyền):** chụp trạng thái course, proposal, approval, outbox, queue và test email sink trước khi gửi form; sau khi nhận Deny/Conflict, so sánh lại để chứng minh không có thao tác nghiệp vụ ngoài quyền đã commit. Audit về sự kiện từ chối được phép ghi, nhưng không được phát sự kiện thành công hoặc tạo background job có thể tiếp tục gây thay đổi. Với side effects bất đồng bộ, cần dùng test sink và đồng bộ test runner phù hợp thay vì chỉ đọc database ngay sau HTTP response.

## 36. Unit test Vitest cho PDP và parser

Ví dụ dùng các function trong bài:

```ts
import { describe, expect, it } from "vitest";

const course: Course = {
  id: "course-42",
  tenantId: "tenant-A",
  status: "draft",
  ownerId: "owner-other",
  title: "Khóa học",
  description: "Nội dung",
  version: 12,
};

const editor: VerifiedContext = {
  actorId: "An",
  tenantId: "tenant-A",
  roles: new Set(["content_editor"]),
  relations: new Set(["editor"]),
  membershipRevision: 5,
  course,
  publicationRequest: null,
};

describe("Form action authorization", () => {
  it("permits editor to save draft", () => {
    expect(decideCourseFormAction(
      editor, "course:update_content", Date.now(),
    ).effect).toBe("Permit");
  });

  it("denies viewer even when form URL and CSRF are valid", () => {
    const viewer: VerifiedContext = {
      ...editor,
      actorId: "Dung",
      roles: new Set(["viewer"]),
      relations: new Set(["viewer"]),
    };

    expect(decideCourseFormAction(
      viewer, "course:update_content", Date.now(),
    ).effect).toBe("Deny");
  });

  it("denies editing a non-draft course", () => {
    const published: VerifiedContext = {
      ...editor,
      course: { ...course, status: "published" },
    };
    expect(decideCourseFormAction(
      published, "course:update_content", Date.now(),
    ).effect).toBe("Deny");
  });

  it("rejects hidden mass-assignment field", () => {
    const parsed = parseContentForm({
      title: "Hợp lệ",
      expectedVersion: "12",
      ownerId: "attacker",
    });
    expect(parsed.ok).toBe(false);
  });

  it("rejects ambiguous version and empty payload", () => {
    expect(parseContentForm({
      title: "OK",
      expectedVersion: "12.0",
    }).ok).toBe(false);

    expect(parseContentForm({
      expectedVersion: "12",
    }).ok).toBe(false);
  });

  it("blocks self-approval even if actor has reviewer role", () => {
    const reviewCtx: VerifiedContext = {
      ...editor,
      roles: new Set(["academic_reviewer"]),
      relations: new Set(["reviewer"]),
      course: {
        ...course,
        status: "review_pending",
      },
      publicationRequest: {
        id: "rev-77",
        tenantId: "tenant-A",
        courseId: "course-42",
        proposedById: "An",
        status: "pending",
        courseVersionAtSubmission: 12,
        revision: 1,
        expiresAtMs: null,
      },
    };
    expect(decideCourseFormAction(
      reviewCtx, "course:approve_publication", Date.now(),
    ).effect).toBe("Deny");
  });
});
```

Unit test chỉ kiểm tra **policy pure function và parser với fixture**; không chứng minh thực tế router đã gọi PEP đúng, CSRF middleware đã chạy hoặc transaction guard đã triển khai.

## 37. Integration test Supertest: direct POST và side effects

Các ví dụ dùng test helpers của dự án giả định. Mục tiêu là **đi qua đường HTTP thật** và đo cả kết quả lưu trữ.

```ts
import request from "supertest";
import { expect, it } from "vitest";

it("viewer cannot submit edit form even with valid CSRF", async () => {
  const beforeCourse = await testRepo.course("course-42");
  const beforeEvents =
    await testOutbox.eventsFor("course-42");

  // Fixture authn và CSRF được server test phát hành,
  // không tự giả quyền viewer là editor.
  const res = await request(testApp)
    .post("/api/tenants/tenant-A/courses/course-42/content")
    .set("Cookie", tokens.viewerSessionCookie)
    .type("form")
    .send({
      _csrf: tokens.viewerCsrf,
      title: "Sửa trái quyền",
      expectedVersion: "12",
    });

  expect([403, 404]).toContain(res.status);
  expect(await testRepo.course("course-42"))
    .toEqual(beforeCourse);
  expect(await testOutbox.eventsFor("course-42"))
    .toEqual(beforeEvents);
});

it("editor cannot mass-assign status using the same form", async () => {
  const before = await testRepo.course("course-42");

  const res = await request(testApp)
    .post("/api/tenants/tenant-A/courses/course-42/content")
    .set("Cookie", tokens.editorSessionCookie)
    .type("form")
    .send({
      _csrf: tokens.editorCsrf,
      title: "Tên mới",
      status: "published",
      expectedVersion: "12",
    });

  expect([400, 403]).toContain(res.status);
  expect(await testRepo.course("course-42")).toEqual(before);
});

it("authorized editor can update draft once", async () => {
  const res = await request(testApp)
    .post("/api/tenants/tenant-A/courses/course-42/content")
    .set("Cookie", tokens.editorSessionCookie)
    .type("form")
    .send({
      _csrf: tokens.editorCsrf,
      title: "Tiêu đề hợp lệ",
      expectedVersion: "12",
    });

  expect(res.status).toBe(303);
  expect((await testRepo.course("course-42")).title)
    .toBe("Tiêu đề hợp lệ");
});
```

Giữa các test cần **reset fixtures** để version luôn đúng. Không nên assert positive test sau khi một test đã sửa course mà không reset.

### Ca tích hợp phải bổ sung

```text
- Bình reviewer: approve rev-77 hợp lệ -> 303 và evidence đúng.
- An proposer có reviewer role: approve chính rev-77 -> Deny, no outbox.
- Rev-77 course-43 nhưng URL trỏ course-42 -> Deny/404.
- Form nội dung thêm role=admin, tenantId=B -> 400/403.
- POST _method=DELETE trên route thiếu quyền -> không xóa.
- Thiếu/sai CSRF với cookie session -> không ghi.
- Hai submit đồng thời cùng version -> tối đa một commit nếu contract.
- PIP hoặc approval service lỗi -> không publish/approve.
- Worker nhận message chỉ có isAuthorized=true -> không thực thi.
```

## 38. E2E Playwright: UI đúng và server vẫn bảo vệ

Một E2E test có thể xác nhận nút hiển thị đúng theo role, nhưng **phải có integration test gửi request trực tiếp** để phát hiện bypass.

```ts
import { test, expect } from "@playwright/test";

test("viewer does not see approval action", async ({ page }) => {
  await signInAs(page, "Dung");
  await page.goto(
    "/tenants/tenant-A/courses/course-43/publication-requests",
  );

  await expect(page.getByRole("button", {
    name: "Phê duyệt đề nghị",
  })).toHaveCount(0);
});

test("editor sees save and can submit a valid draft", async ({
  page,
}) => {
  await signInAs(page, "An");
  await page.goto("/tenants/tenant-A/courses/course-42/edit");

  await page.getByLabel("Tiêu đề").fill("Tiêu đề mới");
  await page.getByRole("button", {
    name: "Lưu bản nháp",
  }).click();

  await expect(page).toHaveURL(/\/courses\/course-42$/);
  await expect(page.getByText("Tiêu đề mới")).toBeVisible();
});
```

### Không biến E2E UI test thành bằng chứng authorization

Ngay cả khi Dũng không thấy nút, hãy dùng Supertest/cURL/HTTP client với session của Dũng để gửi **chính POST approve**. Kỳ vọng server Deny và không thay proposal/outbox.

### Form tampering ở browser

Có thể thử thay `formaction`, `formmethod` và hidden fields bằng Developer Tools trong môi trường test được phép. Nhưng integration test gọi endpoint trực tiếp thường nhanh, ổn định hơn và không phụ thuộc cách UI render.

## 39. Concurrency tests: revoke giữa Permit và commit

Một test TOCTOU có thể dùng barrier/hook:

```text
t0: An là editor course-42, draft version 12.
t1: An POST form hợp lệ; PDP Permit.
t2: Test giữ request trước DB write.
t3: Admin revoke editor relation của An.
t4: Cho request tiếp tục.
Expected: nếu policy yêu cầu quyền hiện hành tại commit,
          request không ghi trái quyền.
```

Cần đo:

- Title/description và version course không đổi.
- Editor relation đã revoke theo thao tác riêng.
- Không có `CourseUpdated` event/job/email trái quyền.
- Audit có quyết định và outcome rõ, ví dụ `Permit + Conflict`.
- Không có một phiên bản PATCH/GraphQL khác bypass guard.

**Không dùng `sleep(100)` để may rủi tái hiện race.** Nếu permission nằm ở nguồn phân tán, kiểm thử consistency/revocation theo SLA mà hệ thống thực sự cam kết.

## 40. Checklist review form action authorization

### Các lỗi thường gặp

1. **Ẩn nút là đủ.** — Không, API vẫn phải enforce.
2. **Session hợp lệ nghĩa là có quyền.** — Không, phải có action/object/tenant.
3. **CSRF token hợp lệ nghĩa là có quyền.** — Không, đó là control khác.
4. **Hidden input là dữ liệu trusted.** — Không, client sửa được.
5. **formaction/formmethod cố định trong HTML.** — Không, user có thể gửi HTTP bất kỳ.
6. **Một role “editor” cho mọi thao tác form.** — Không, approve/delete/publish cần quyền riêng.
7. **GET /delete có confirm query.** — Không, GET không dành cho mutation.
8. **Parser có schema hợp lệ nên có quyền.** — Không, field validation khác authorization.
9. **Chỉ xét course ID ở URL.** — Không, phải xác minh tenant/assignment/parent-child.
10. **POST về route v2 bảo vệ, v1 không quan trọng.** — Không, v1 vẫn là entry point.
11. **Worker nội bộ tin isAuthorized=true.** — Không, phải có delegation/policy.
12. **Form cũ vẫn được lưu vì từng render khi có quyền.** — Không, recheck.
13. **Một 403 chứng minh không có side effect.** — Không nếu DB/outbox đã thay đổi.
14. **Có một người duyệt thì đủ dù là proposer.** — Không nếu SoD cấm self-approval.
15. **Client disable nút khi submit chống được double execution.** — Không, cần idempotency.
16. **Chỉ check role trước transaction.** — Có thể TOCTOU khi role revoked.

### Pull request checklist

- [ ] Mapping endpoint → canonical action được server định nghĩa.
- [ ] Authentication principal và tenant membership được xác minh.
- [ ] Form CSRF defense phù hợp kiểu credentials.
- [ ] Resource/parent/nested object IDs được tải từ nguồn authoritative.
- [ ] RBAC/ABAC/ReBAC/ownership/SoD xét trên đúng action.
- [ ] Hidden fields, `intent`, `formaction`, method override không quyết định quyền.
- [ ] Strict parser/DTO allowlist, duplicate key và nested field policy.
- [ ] GET không có state-changing side effects.
- [ ] Transaction guard giữ quyền/state/version đến commit theo policy.
- [ ] Idempotency, PRG, outbox và retry semantics rõ.
- [ ] REST/SPA/server actions/GraphQL/RPC/worker có enforcement tương đương.
- [ ] Error, redirect, cache và audit không tiết lộ dữ liệu khác tenant.
- [ ] Unit/integration/E2E tests có positive + negative controls.
- [ ] Negative tests kiểm tra DB/outbox/queue/file/email không đổi.

## 41. Bài tập thực hành

Một ứng dụng quản lý khóa học có:

```text
tenant A:
  course-42: draft, owner khác, editor An, viewer Dũng
  course-43: review_pending, version 12
  proposal rev-77: course-43, proposedBy An, pending
  Bình: academic_reviewer + relation reviewer course-43

tenant B:
  course-99: draft, editor Minh

Các forms:
  POST /courses/:id/content
  POST /courses/:id/publication-requests/:reviewId/approve
  POST /courses/:id/publication-requests/:reviewId/reject
  POST /courses/:id/materials
  POST /courses/bulk-archive
```

Hãy làm:

1. **Phân tích form action:** nêu vai trò của `action`, `method`, `formaction`, `formmethod`, hidden fields và lý do không cái nào tự là authorization.
2. **Lập canonical action catalog** cho save, approve, reject, upload, archive. Xác định server mapping và những route alias cần guard.
3. **Lập ma trận actor–action–resource–context** cho An, Bình, Dũng, Minh, gồm tenant và assignment.
4. **Viết policy RBAC/ABAC/ReBAC** cho edit draft và approval; ngăn An tự approve đề nghị do mình tạo.
5. **Thiết kế PIP** tải course/tenant/proposal/membership/relation authoritative, không tin role/owner từ hidden input.
6. **Viết DTO parser** reject `status`, `ownerId`, `tenantId`, `isAdmin` và duplicate scalar fields trên content form.
7. **Thiết kế CSRF** cho cookie-authenticated POST; chứng minh CSRF không thay authorization.
8. **Xử lý multi-button form:** nút lưu và gửi duyệt phải map hai action khác nhau, dù dùng chung một UI.
9. **Thiết kế transaction guard** chống editor bị revoke hoặc course đổi trạng thái sau PDP Permit.
10. **Thiết kế PRG/idempotency** để không xử lý lặp khi double submit và retry.
11. **Bảo vệ upload/bulk archive** bằng authorization trước khi commit/attach, scope từng file và từng course.
12. **Viết ít nhất 15 ca test**: hợp lệ, thiếu role, tự duyệt, cross-tenant, hidden tampering, method override, thiếu CSRF, PIP timeout, stale form, bulk và concurrency.
13. **Audit:** ghi authenticated actor, canonical action, resource/tenant/proposal, policy version, decision và execution outcome.
14. **Regression test:** một route GraphQL/server action mới gọi domain service thẳng; phải kiểm tra không bypass PEP.

### Câu hỏi tự đánh giá

**Tình huống:** Dũng là viewer, nhưng ứng dụng chỉ ẩn nút “Phê duyệt” trên UI. Backend nhận `POST /courses/43/reviews/77/approve` và kiểm tra session + CSRF token hợp lệ, rồi lấy `approvedById` từ hidden field và đặt `status="approved"`. Dũng tự gửi request, thay `approvedById="Bình"` và được 200.

**Đáp án:** Đây là lỗi **Broken Function Level Authorization** và giả mạo approval/identity. Ẩn nút, CSRF token và hidden field không chứng minh Dũng có `course:approve_publication`; `approvedById` phải lấy từ authenticated session, còn proposer/tenant/resource phải lấy từ repository. PEP phải gọi policy reviewer/assignment/SoD, chặn Dũng trước khi ghi; transaction kiểm tra lại workflow và version. Regression test phải xác minh `status` vẫn pending và không có approval event sau POST trái quyền.

## Ghi nhớ

**Form action authorization được thực thi bởi server, không bởi HTML.** Thuộc tính `action`, `method`, `formaction`, `formmethod`, hidden inputs, labels, nút disabled, client-side validation hoặc CSRF token **không chứng minh permission nghiệp vụ**. Server phải quyết định canonical action từ command/route, xác thực actor, tải object/tenant/relations authoritative, đánh giá **RBAC/ABAC/ReBAC/ownership/SoD** và kiểm tra field được ghi.

**Authentication, CSRF, validation và authorization là các lớp riêng**: thiếu một lớp có thể vẫn tạo lỗ hổng. Với thao tác nhạy cảm, giữ điều kiện tại transaction/commit, dùng idempotency/PRG/outbox đúng ngữ nghĩa, fail closed khi PIP/PDP lỗi và audit actor–action–resource–outcome. Một form bị từ chối chỉ thực sự an toàn khi **không có side effect trái quyền**, kể cả qua REST, GraphQL, server action, worker và API legacy.
