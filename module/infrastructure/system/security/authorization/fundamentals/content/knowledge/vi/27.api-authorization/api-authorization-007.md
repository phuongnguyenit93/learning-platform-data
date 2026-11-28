# Property-level API check: kiểm tra quyền ở mức thuộc tính API

## Mục tiêu học tập

Trong một nền tảng đào tạo đa tenant, API có thể trả về một đối tượng khóa học gồm `title`, `description`, `status`, `ownerId`, `internalNotes` và `tenantId`. Một học viên đủ quyền xem khóa học **không mặc nhiên được đọc ghi chú nội bộ của giảng viên**. Một biên tập viên được sửa tiêu đề **không mặc nhiên được thay owner, tenant, trạng thái xuất bản hoặc thông tin học viên**.

**Property-level API check** là việc kiểm tra authorization ở **từng thuộc tính (property/field)** của dữ liệu API, cho cả **đọc (read/disclosure)** và **ghi (create/update/patch)**, trong ngữ cảnh chủ thể, hành động, đối tượng và điều kiện nghiệp vụ. Nó bổ sung cho authentication, quyền cấp chức năng, quyền trên object và tenant isolation; không thay thế các kiểm tra đó.

Bài thuộc chương **API authorization** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Trọng tâm module là nắm mô hình **subject–action–resource–context**, phân biệt xác thực và quyết định cấp quyền, ứng dụng RBAC/ABAC, quyền cấp đối tượng/tenant, thực thi ở server, quản trị policy, kiểm toán và kiểm thử lỗ hổng truy cập.

Sau bài học, bạn có thể:

1. Phân biệt **object-level**, **function-level** và **property-level authorization**, bao gồm tình huống BOLA, BFLA và Broken Object Property Level Authorization (BOPLA).
2. Xác định trường nào **được phép đọc**, **được phép tạo**, **được phép sửa** hoặc **chỉ server được kiểm soát**, thay vì áp một cờ `canAccessObject` cho mọi property.
3. Thiết kế ma trận quyền theo property kết hợp **RBAC, ABAC, ownership/ReBAC, tenant, trạng thái và mục đích**.
4. Bảo vệ REST `POST/PUT/PATCH/GET`, sparse fieldsets, nested JSON, JSON Patch, GraphQL resolvers, search, export và worker.
5. Viết **DTO allowlist**, response projection và PDP/PEP minh họa bằng TypeScript, không tin `ownerId`/`tenantId`/`isAdmin` do client gửi.
6. Dùng database/transaction guards và chính sách field-level để ngăn **mass assignment, excessive data exposure, TOCTOU** và side effect trước Deny.
7. Quản lý catalog phân loại field, policy version, audit và bộ kiểm thử tích cực/tiêu cực cho từng hướng read/write.

## 1. Vấn đề: quyền truy cập object chưa đủ để đọc mọi trường

Giả sử đối tượng course trong tenant A:

```json
{
  "id": "course-42",
  "tenantId": "tenant-A",
  "title": "Nền tảng lập trình",
  "description": "Khóa học nhập môn",
  "status": "draft",
  "ownerId": "user-An",
  "internalNotes": "Đợi hội đồng duyệt",
  "reviewScore": 63,
  "publishedAt": null
}
```

Một người học Bình có thể có `course:read` để xem tiêu đề và mô tả khóa học đã được công bố, nhưng không được đọc `internalNotes` và `reviewScore`. Biên tập viên Hoa có thể sửa `title` trong bản nháp được giao, nhưng không được tự đổi `ownerId` hoặc đặt `status="published"`.

Nếu backend trả nguyên row hoặc ghi nguyên payload:

```ts
// SAI: kiểm tra read trên object rồi serialize mọi property.
if (await canReadCourse(user, course)) {
  return res.json(courseFromDatabase);
}

// SAI: có update permission rồi ghi toàn bộ field client gửi.
if (await canUpdateCourse(user, course)) {
  await courseRepo.update(course.id, req.body);
}
```

thì API có thể bị khai thác theo hai hướng khác nhau: **lộ dữ liệu ngoài quyền đọc** hoặc **thay đổi property ngoài quyền ghi**.

### Hai câu hỏi độc lập

- **Read:** Actor có được **nhìn thấy** property `internalNotes` của course 42 không?
- **Write:** Actor có được **thay đổi** property `internalNotes` trên course 42 không?

Một actor được đọc không nhất thiết được sửa; được sửa một property cũng không cho phép sửa tất cả property khác. Hãy diễn đạt quyền rõ theo **action + property + resource + context**, không chỉ một role string.

## 2. Phân biệt BOLA, BFLA và BOPLA

Những lỗ hổng này có thể xảy ra đồng thời nhưng kiểm soát khác nhau.

| Mức | Câu hỏi bị bỏ sót | Ví dụ |
| --- | --- | --- |
| **Authentication** | Người gọi là ai? | Request không có session vẫn vào API riêng tư |
| **BOLA/IDOR — object-level** | Người gọi được truy cập **course-42** không? | Viewer khóa A đổi ID sang course thuộc B |
| **BFLA — function-level** | Người gọi được thực hiện **course:publish** không? | Viewer gọi trực tiếp endpoint publish |
| **BOPLA — property-level** | Người gọi được **đọc/ghi field cụ thể** không? | Viewer thấy `internalNotes` hoặc editor tự gán `ownerId` |
| **Tenant isolation** | Resource/field thuộc tenant nào? | Cột email tenant B lọt vào report tenant A |
| **Business workflow** | Điều kiện hiện tại đã đủ chưa? | Publisher sửa `status` dù chưa được phê duyệt |

**BOPLA** được dùng để mô tả những lỗi authorization ở thuộc tính đối tượng API, gồm các dạng thường được gọi là **excessive data exposure** (trả quá nhiều dữ liệu) và **mass assignment** (ghi thuộc tính không được phép). Dù framework có serializer hoặc DTO, cần xác minh **quyền riêng của từng field** chứ không chỉ tên kiểu dữ liệu.

### Một object được phép đọc vẫn có thể có field bị cấm

```text
User Bình: active viewer tenant A, được đọc course-42.
Policy:
  title, description -> Permit
  internalNotes      -> Deny
  reviewScore        -> Deny

GET /courses/course-42:
  chỉ trả thuộc tính được phép.
```

Ngược lại, field `ownerId` có thể tồn tại trong mọi course nhưng không được thay qua API sửa nội dung. Đây là **write authorization** khác read policy.

## 3. Threat model cho thuộc tính API

Một attacker có tài khoản hợp lệ thường không cần phá login. Họ có thể:

1. Thử thêm `"role":"admin"`, `"ownerId":"attacker"` hoặc `"tenantId":"tenant-B"` trong body khi tạo/sửa object.
2. Thay `"status":"published"` trên endpoint chỉ cho sửa nội dung.
3. Yêu cầu GraphQL field `internalNotes` hoặc nested `students.email` mà UI chưa hiển thị.
4. Gửi `PATCH` với nested property như `settings.billing.canExportAll=true`.
5. Sử dụng `PUT` thay `PATCH` để tác động field bị bỏ khỏi body qua replace semantics.
6. Dùng JSON Patch path `/ownerId`, `/members/0/role` hoặc JSON Merge Patch để xóa giá trị bằng `null`.
7. Gửi tên field alias, kiểu dữ liệu bất thường, phần tử array hay key đặc biệt để né allowlist.
8. Yêu cầu `fields=internalNotes`, `include=privateGrade`, `expand=owner.sessions` hoặc lọc/sort theo field nhạy cảm.
9. Dùng response của API legacy/export/worker để nhận cột mà REST đã ẩn.
10. Tái sử dụng cache response của giảng viên cho học viên.
11. Lợi dụng quyền tenant A để đọc hoặc sửa thuộc tính trên object tenant B.
12. Giữ một request đang chạy sau khi role/ownership bị thu hồi, hoặc sau khi trạng thái resource chuyển từ draft sang published.

**Mô hình đe dọa phải xét cả response và side effects**. API trả 403 nhưng đã enqueue tác vụ sửa status là vẫn vi phạm.

## 4. Mô hình quyết định property-aware

Một quyết định không chỉ là `allow(actor, "course:update", course)`. Nó cần biết **tập field mà thao tác thật sự đọc hoặc ghi**.

```text
subject:
  userId: user-Hoa
  activeTenantMembership: tenant-A
  rolesAtTenant: [content_editor]
  directCourseRelations: [editor]

action:
  course:update_content

resource:
  id: course-42
  tenantId: tenant-A
  status: draft
  ownerId: user-An
  version: 9

context:
  requestedWriteFields: [title, internalNotes]
  currentPolicyVersion: field-policy-v3
  tenantContextVerified: true
```

Với policy ví dụ, Hoa có thể sửa `title` nhưng **không được sửa `internalNotes`** nếu không có quyền reviewer/owner. Vì request đề nghị sửa cả hai, toàn bộ thao tác **bị từ chối**, không áp mỗi phần được phép một cách âm thầm.

### Biểu thức khái niệm

```text
Permit write(F) khi:
  object-level permission đúng cho resource
  AND function-level permission đúng action
  AND tenant binding hợp lệ
  AND với MỌI field f trong F:
        fieldWritePolicy(subject, action, resource, f, context)
        == Permit
  AND workflow/transaction obligations có thể bảo đảm
```

Đối với read, API có thể:

- **Project only permitted fields:** server chọn tập thuộc tính được phép để trả.
- **Reject explicit forbidden fields:** nếu client dùng sparse fieldset yêu cầu `internalNotes` trái quyền thì Deny/403 hoặc 404 theo contract.
- **Mask/redact có chủ đích:** với field cần giữ cấu trúc nhưng không thể tiết lộ giá trị; phải có semantics rõ.

Không để client tự chọn cách filter bằng UI, vì dữ liệu không được phép **không nên đi qua ranh giới API**.

## 5. Ma trận field-level quyền đọc và ghi

Giả sử policy của ứng dụng học tập có các role/quan hệ:

- **Viewer:** đọc metadata được phép trên course mình có quyền.
- **Editor:** sửa nội dung bản nháp của course được phân công hoặc có relation editor.
- **Publisher:** có action công bố riêng, sau khi approval hợp lệ.
- **Course owner:** có một số quyền nội dung/quản trị cụ thể, không tự là quyền global.
- **Academic reviewer:** có thể đọc/ghi ghi chú nội bộ trong course được phân công.

| Property | Viewer đọc | Editor đọc | Editor sửa ở draft | Owner/Reviewer đọc | Owner/Reviewer sửa | Ai quản trị giá trị |
| --- | --- | --- | --- | --- | --- | --- |
| `id` | Có | Có | Không | Có | Không | Server tạo |
| `title` | Có nếu object visible | Có | Có | Có | Có ở draft | Content command |
| `description` | Có nếu visible | Có | Có | Có | Có ở draft | Content command |
| `status` | Có theo scope | Có | Không | Có | Không qua content PATCH | Publish workflow |
| `ownerId` | Không mặc định | Theo policy | Không | Theo policy | Không qua content PATCH | Ownership workflow |
| `tenantId` | Chỉ khi cần/phù hợp | Có thể | Không | Theo scope | Không | Parent/tenant binding |
| `internalNotes` | Không | Không mặc định | Không | Có nếu được phân công | Có nếu được phép, draft | Reviewer command/field policy |
| `reviewScore` | Không | Không mặc định | Không | Có thể chỉ read | Không qua content PATCH | Review workflow |
| `publishedAt` | Có thể khi published | Có | Không | Có | Không | Server tại publish |
| `studentEmails` | Không mặc định | Không mặc định | Không | Không mặc định | Không | Enrollment/privacy policy riêng |

**Đây là policy minh họa, không phải quy tắc chung cho mọi trường học.** Điểm quan trọng là mỗi property có **đường cấp quyền read và write riêng**. Tenant admin không mặc nhiên được xem dữ liệu riêng tư học viên; owner không mặc nhiên được sửa mọi field.

### Những property có ý nghĩa quyền cao

Các trường `role`, `permissions`, `isAdmin`, `ownerId`, `tenantId`, `approvedBy`, `status`, `publishedAt`, `billingPlan` và `secretHash` thường liên quan đến quyền hoặc workflow. Không đưa chúng vào DTO cập nhật nội dung chỉ vì ORM có cùng tên cột.

## 6. Read authorization khác write authorization

Một API thường có nhiều trạng thái field:

| Phân loại | Đọc | Ghi | Ví dụ |
| --- | --- | --- | --- |
| Public | Có thể công khai | Qua command có quyền | Tiêu đề course đã published |
| Tenant-visible | Member tenant hợp lệ | Thường giới hạn | Mã lớp nội bộ |
| Role-restricted | Role/relation cụ thể | Có thể khác role đọc | Internal notes |
| Owner-only | Owner/resource relation được xác minh | Có thể cần approval | Dữ liệu owner metadata |
| Server-managed | Có thể đọc theo policy | **Không nhận client write trực tiếp** | ID, timestamps, audit fields |
| Secret | Không serialize raw | Đổi qua luồng bảo mật riêng | API key, password hash |
| Derived/computed | Chỉ trả nếu được phép | Không ghi trực tiếp | Score aggregate, enrollment count |

Một actor có `field:read` không suy ra `field:write`; người có quyền ghi không mặc nhiên được đọc một secret raw. Ví dụ UI cho phép **đổi API key** thông qua cơ chế rotation mà không bao giờ cho đọc lại key cũ.

### Read-once secrets

Một số hệ thống chỉ hiển thị secret **một lần khi phát hành**. Cần policy và delivery riêng, không dùng endpoint `GET /settings` trả lại secret. Trong hệ thống đào tạo, token mời hoặc mã truy cập lớp học cũng có thể thuộc kiểu dữ liệu nhạy cảm này.

## 7. Kiểm tra object và tenant trước khi xét field

Không được đánh giá field dựa trên resource do client tự mô tả:

```http
PATCH /api/tenants/tenant-A/courses/course-99
Content-Type: application/json

{
  "tenantId": "tenant-A",
  "title": "Tiêu đề mới"
}
```

Nếu repository nói `course-99.tenantId=tenant-B`, quyền editor của tenant A không được áp cho course 99. Mỗi quyết định property-level phải gắn với **đúng resource và tenant authoritative**.

### Context đáng tin

| Thuộc tính | Nguồn quyết định |
| --- | --- |
| Authenticated user ID | Session/token qua authentication |
| Tenant của resource | Backend resource repository |
| Membership/role theo tenant | IAM/membership PIP, có trạng thái/expiry |
| Course owner, editor/reviewer relation | Source-of-truth resource/relationship |
| Course status/approval | Workflow repository hiện hành |
| Requested fields | Parser server từ payload/field selector |
| Policy field-level | PAP/policy version |
| Time/expiry | Server time đáng tin |

Không so `req.body.tenantId == req.params.tenantId` rồi kết luận hợp lệ. Cả hai đều có thể do client cung cấp. Cũng không dùng role `editor` tại tenant B để sửa thuộc tính course tenant A.

### Object permission là điều kiện tiên quyết

Nếu một actor không có `course:read` trên course 42, họ không nên được đọc `title` chỉ vì policy của property title là tenant-visible nhưng tenant membership không được xác minh. Thứ tự logic là **resource/tenant eligibility → action entitlement → field rules → execution**.

## 8. Đọc field trong API response: tránh excessive data exposure

Một lỗi điển hình:

```ts
const course = await courseRepo.findById(courseId);
if (await canReadCourse(actor, course)) {
  return res.json(course); // SAI: có thể trả internalNotes, reviewScore.
}
```

Hoặc dùng ORM/serializer với `include: { students: true, grades: true }` rồi frontend tự ẩn một vài field. Dữ liệu đã **đến client** vẫn là disclosure dù UI không render.

### Response projection an toàn

```json
{
  "id": "course-42",
  "title": "Nền tảng lập trình",
  "description": "Khóa học nhập môn",
  "status": "draft"
}
```

Chỉ serialize những property đã được server quyết định cho phép. Tránh:

- Spread toàn bộ database object (`{...course}`).
- Gọi `toJSON()` mặc định trên entity nhiều field.
- Trả GraphQL type có nested resolvers không kiểm tra quyền.
- Dựa vào `@JsonIgnore` hoặc một decorator chung mà không test mọi route.
- Serialize error object chứa request body hoặc database record.
- Trả trường nhạy cảm qua headers, pagination metadata hoặc debug response.

### Omit khác null, mask và lỗi

Khi không được phép đọc một property:

- **Omit:** không có key trong response; thường phù hợp data minimization.
- **Null:** key có mặt và giá trị null — có thể gây nhầm giữa không có dữ liệu và không có quyền.
- **Mask:** trả giá trị che bớt theo policy, ví dụ mã học viên đã rút gọn.
- **Deny request:** khi client yêu cầu tường minh một field trái quyền; tránh tạo response sai mong đợi.

Hãy thống nhất contract. Đừng trả giá trị thật ở một endpoint nhưng `null` ở endpoint khác.

## 9. Ghi field trong API request: tránh mass assignment

Endpoint:

```http
PATCH /api/tenants/tenant-A/courses/course-42/content
Authorization: Bearer <editor-token>
Content-Type: application/json

{
  "title": "Chương trình mới",
  "ownerId": "user:attacker",
  "tenantId": "tenant-B",
  "status": "published",
  "internalNotes": "Tự duyệt"
}
```

Nếu server gọi `repository.update(id, req.body)`, ORM có thể cập nhật cả property đặc quyền. **Ẩn input trong UI không chặn được request thủ công**.

### Không cho silent ignore trong write nhạy cảm

Với endpoint `course:update_content`, cách dễ kiểm toán là:

1. Parse body theo schema **chỉ chấp nhận** `title` và `description`.
2. Nếu xuất hiện key `ownerId`, `tenantId`, `status`, `internalNotes` hoặc bất kỳ unknown key nào: **reject toàn bộ request**.
3. Chỉ sau đó giải quyết quyền actor/resource/action.
4. Update đúng các column được phép, không dùng spread object tùy ý.

Một số API có thể chọn ignore unknown fields theo contract; nhưng với field có ý nghĩa bảo mật, **reject rõ ràng** thường giảm lỗi, tránh client tưởng đã cập nhật và tạo audit không chính xác.

### Status, owner và tenant cần command riêng

Đừng cho `PATCH /content` cập nhật:

- `status`: phải đi qua `course:publish`, `course:archive` hoặc workflow riêng.
- `ownerId`: phải đi qua quyền ownership transfer/approval.
- `tenantId`: phải đi qua quy trình move tenant có source/destination authorization.
- `role`: phải đi qua membership role assignment với delegation ceiling.

## 10. Create: quyền property cũng áp dụng trước khi có resource

Trong `POST /courses`, object chưa tồn tại. Không thể kiểm tra `course.ownerId` từ database của course mới; phải xét **parent/collection/virtual resource**.

```text
Request:
  POST /tenants/tenant-A/departments/department-2/courses
  {"title":"Khóa mới","ownerId":"user:An","tenantId":"tenant-B"}

Authoritative parent:
  department-2 thuộc tenant-A

Policy:
  activeMember(actor, tenant-A)
  AND course:create trên collection của tenant-A
  AND input field chỉ gồm những trường cho phép
  AND tenantId do server gán từ parent
  AND ownerId do policy/giao dịch cấp quyền định nghĩa
```

Một endpoint create có thể cho actor chọn `title`, `description`, nhưng **không cho chọn bất kỳ tenant/owner/status nào**. Nếu sản phẩm cho chỉ định owner khác, phải kiểm tra `course:assign_initial_owner` riêng cùng target membership và tenant.

### Server defaults không được client ghi đè

```ts
// SAI nếu spread req.body ở cuối:
const course = {
  tenantId: verifiedTenantId,
  ownerId: actor.id,
  status: "draft",
  ...req.body, // client có thể ghi đè các giá trị trusted.
};
```

Mặc định server phải được tạo **sau khi validate allowlist**, hoặc set rõ từng key mà client không được override.

## 11. PUT, PATCH, JSON Merge Patch và JSON Patch

Các HTTP update mechanisms có semantics khác nhau; policy phải xét **tác động thực tế lên property**.

| Cơ chế | Ý nghĩa thường gặp | Rủi ro field-level |
| --- | --- | --- |
| `PUT` | Thay thế representation theo API contract | Key bị bỏ đi có thể bị reset |
| `PATCH` custom JSON | Sửa một phần theo schema riêng | Unknown fields, nested mass assignment |
| JSON Merge Patch | `null` thường biểu thị xóa field | Xóa property bắt buộc/đặc quyền |
| JSON Patch | Mảng operations `add/remove/replace/move/copy/test` | Path sâu như `/ownerId`, move/copy vượt field |
| GraphQL mutation | Các field input định nghĩa trong schema | Input chứa property mà role không được sửa |
| gRPC/Protobuf update mask | Chọn field update theo `FieldMask` | Mask cho phép nested/sensitive field |

**Không thể kiểm tra chỉ top-level key** nếu API cho phép path sâu, `move`/`copy` hoặc nested objects.

### JSON Patch ví dụ

```json
[
  {"op":"replace","path":"/title","value":"Bài mới"},
  {"op":"replace","path":"/ownerId","value":"attacker"},
  {"op":"remove","path":"/settings/reviewRequirements"},
  {"op":"copy","from":"/internalNotes","path":"/description"}
]
```

Đường `/ownerId` bị cấm ghi; `/settings/reviewRequirements` là nested governance property; `copy` có thể làm **lộ internalNotes** vào một property công khai. Policy phải xét **đường nguồn và đích**, quyền đọc source, quyền ghi destination và kết quả dữ liệu sau thao tác.

### Không normalize path thiếu kiểm soát

JSON Pointer có escaping như `~0`, `~1`; URI decoding, Unicode normalization và array indices còn tạo nhiều trường hợp. Nếu API hỗ trợ JSON Patch:

- Dùng parser chuẩn/có test, không ghép chuỗi path thủ công.
- Canonicalize và validate op/path/from theo schema.
- Áp property-level permission cho **mọi op** trước side effect.
- Chặn các path quản trị không được phép, kể cả nested.
- Kiểm tra atomicity và không cho partial application khi một operation bị Deny.
- Dùng version/ETag nếu cần chống lost update.

Nếu không cần JSON Patch tổng quát, một DTO riêng với action hẹp thường dễ bảo vệ hơn.

## 12. Nested JSON, array và quyền ở đường dẫn sâu

Một API có thể nhận:

```json
{
  "settings": {
    "display": {"theme": "light"},
    "review": {"requiresApproval": false},
    "roles": [{"userId": "user:An", "role": "admin"}]
  }
}
```

Actor chỉ được đổi `settings.display.theme` không được đổi `review.requiresApproval` hoặc `roles[*].role`.

### Property path phải là phần của policy

```text
course.settings.display.theme    -> user preference có thể update
course.settings.review.*         -> reviewer/admin governance action
course.settings.roles[*].role    -> membership:assign_role
course.settings.roles[*].userId  -> target membership identity
```

Không dùng `"settings" in allowedFields` rồi cho phép update mọi nội dung bên trong. Với nested JSON, nên:

- Định nghĩa schema đệ quy và allowlist **từng đường dẫn**.
- Gắn mỗi field với action/property classification.
- Validate các phần tử array, nhất là ID/role và row ownership.
- Chống `__proto__`/prototype-pollution và tên key lạ ở nơi merge object.
- Không copy sâu input không tin cậy vào domain entity.
- Xét cross-field invariants: hai field riêng lẻ được phép không nhất thiết tạo ra một tổ hợp trạng thái hợp lệ.

### Array item cũng là resource

Ví dụ `course.students[5].grade`. Một actor được đọc `course.students` không tự được đọc điểm của **mọi học viên**. Mỗi enrollment có ID, tenant, owner/teacher assignment và field permission riêng. Index `5` chỉ là vị trí, không phải một authorization principal/resource ID ổn định.

## 13. Sparse fieldsets, include, expand và client-driven projection

Nhiều REST API cho phép:

```http
GET /courses/course-42?fields=id,title,internalNotes
GET /courses/course-42?include=enrollments
GET /courses/course-42?expand=owner.permissions
```

Đây là **yêu cầu field** từ client, không phải cấp quyền. Server phải:

1. Validate tên field và limit số lượng/độ sâu.
2. Giải quyết quyền đọc course trong tenant.
3. Kiểm tra read policy cho **từng requested field**.
4. Với nested object, kiểm tra permission của **nested resource và field**.
5. Chỉ serialize kết quả được phép.
6. Thống nhất hành vi khi field bị cấm: 403 hoặc loại bỏ theo contract, không âm thầm lộ.

### Field selection có thể dẫn đến “bypass” chỉ vì UI không yêu cầu

Một frontend mặc định chỉ yêu cầu `id,title` có thể khiến lỗi không bị phát hiện. Kiểm thử bảo mật phải **chủ động yêu cầu field nhạy cảm** qua query selection và khẳng định API chặn đúng, kể cả khi UI chưa có tính năng hiển thị chúng.

### Cấp quyền theo response shape

Nếu API cho phép `include=members.roles`, quyền đọc roles phải xét **quan hệ người dùng–membership–tenant**, không thể dùng một `course:read` cho cả nhánh cây response.

## 14. GraphQL: selection set không phải permission

GraphQL cho client quyền chọn field trong một query, ví dụ:

```graphql
query CourseDetail {
  course(id: "course-42") {
    id
    title
    internalNotes
    owner {
      email
      roles
    }
    students {
      email
      grade
    }
  }
}
```

Nếu resolver cấp course bằng một check object-level rồi trả GraphQL object chứa mọi field, child resolvers hoặc default field resolver có thể **tiết lộ property nhạy cảm**.

### Cần guard ở đâu?

- Root resolver: kiểm tra quyền truy cập course object và tenant.
- Field resolver: kiểm tra quyền đọc `internalNotes`, `owner.email`, `roles`, `students.grade`.
- Nested list: chỉ trả rows actor được xem, không chỉ lọc field.
- Mutation input: validate field được phép thay và kiểm tra action.
- DataLoader/cache: không chia cache value đã được serialize cho principal/tenant khác.
- Alias/fragment: tên field được yêu cầu vẫn có cùng policy, dù client đặt alias.

```graphql
query {
  a: course(id: "course-42") {
    title
    secret: internalNotes
  }
}
```

Đổi alias `secret` không làm field `internalNotes` được phép đọc. Kiểm soát phải dựa trên **schema field identity**, không dựa vào alias string.

### Không dựa vào GraphQL introspection being disabled

Tắt introspection hoặc giấu field khỏi UI không thay quyền. Client đã biết schema có thể gọi trực tiếp field nếu resolver không bảo vệ. **Property-level authorization thực hiện tại server**, không phải security through obscurity.

## 15. Search/filter/sort và metadata cũng có thể tiết lộ property

Giả sử viewer không được đọc `reviewScore` nhưng API cho phép:

```http
GET /courses?sort=reviewScore
GET /courses?filter[reviewScore][gt]=90
GET /courses?aggregate=avg(reviewScore)
```

Ngay cả khi response không chứa `reviewScore`, kết quả lọc/sắp xếp/count/aggregate có thể tiết lộ thông tin nhạy cảm qua thứ tự hoặc sự tồn tại.

**Property-level read policy phải xem cả việc sử dụng field trong query**, không chỉ việc serialize.

### Ma trận thao tác trên field

| Operation | Cần kiểm soát? | Ví dụ |
| --- | --- | --- |
| Select/serialize | Có | `fields=internalNotes` |
| Filter | Có | `reviewScore > 90` |
| Sort | Có | `sort=privateRank` |
| Group/aggregate | Có | `avg(privateScore)` |
| Export | Có | CSV chứa email nội bộ |
| Search highlight | Có | Snippet từ private notes |
| Error messages | Có | Validation trả giá trị hiện tại |
| Cache/ETag | Có | Key/tag làm lộ trạng thái field |

Có những sản phẩm cho phép filter theo field dù không cho xem giá trị trực tiếp; đó phải là **policy chủ đích sau khi xét inference risk**, không phải vì backend không serialize field.

## 16. Export, download, batch và worker phải dùng cùng field policy

Một actor được đọc metadata course không tự được xuất toàn bộ dữ liệu kèm ghi chú và điểm.

| Đường vào | Rủi ro property-level | Kiểm soát |
| --- | --- | --- |
| REST GET | Trả row với internal fields | Response projection |
| Export CSV/XLSX | Thêm cột bí mật ngoài quyền | Column allowlist + row scope |
| Report PDF | Template đưa field nội bộ | Policy ở report generator |
| GraphQL | Nested field resolver thiếu guard | Field-level resolver |
| Batch update | Một item sửa field cấm | Per-object + per-field decision |
| Queue worker | Payload `isAuthorized=true` giả | Re-evaluate/delegation + field scope |
| WebSocket | Event chứa property nhạy cảm | Subscriber-specific projection |
| Search index | Index chứa field không được xem | Query/field isolation |
| Webhook | Payload lộ dữ liệu nội bộ | Recipient/action/field allowlist |
| Admin CLI | Bỏ qua DTO dùng API | Domain guard, audit |

### Export không đơn thuần là GET lớn hơn

Một export có thể tạo bản sao lưu trữ lâu dài, gửi qua email hoặc signed URL. Ngoài permission đọc từng field, có thể cần action `report:export`, mục đích, giới hạn dòng/column, thời hạn lưu trữ và authorization ở download.

### Batch phải có ngữ nghĩa nhất quán

Nếu trong 100 record có một record thiếu quyền trên `internalNotes`, xác định trước **all-or-nothing** hay **per-item result**. Không thực hiện 99 bản ghi rồi mới trả 403 cho cả batch mà không giải thích/audit. Trường hợp atomic batch phải bảo đảm rollback toàn bộ side effects.

## 17. Mô hình PEP/PDP/PIP/PAP cho property-level check

```mermaid
flowchart TD
    C[Client yêu cầu GET/PATCH với field set] --> A[Authentication]
    A --> E[PEP: route/domain service]
    E --> P[PIP: resource tenant/status, membership, relations]
    P --> D[PDP: action + object + field + context]
    D -->|Permit read fields| S[Authorized serializer/projection]
    D -->|Permit write fields| W[Scoped transaction guard]
    D -->|Deny/unknown/error| X[Không trả hoặc ghi dữ liệu trái quyền]
    S --> R[Response chỉ gồm field được phép]
    W --> DB[DB + outbox có kiểm soát]
    PAP[PAP: field catalog, policy versions] -.-> D
```

- **PIP:** tải role theo tenant, owner/assignment, trạng thái, classification, consent, data purpose và policy attributes.
- **PDP:** quyết định actor có được đọc/ghi **từng field** trên object/action cụ thể không.
- **PEP:** kiểm tra request, chỉ thực thi/serialize sau quyết định hợp lệ; với write phải có transaction guard.
- **PAP:** quản lý canonical property catalog, permission mapping, policy-combining, phiên bản, rollback, review.

### Quyết định không chỉ là boolean tổng

PDP có thể trả:

```text
Read decision:
  effect=Permit
  allowedProperties={id,title,description,status}
  obligations={redact?...}

Write decision:
  effect=Permit
  allowedWriteProperties={title,description}
  constraints={course.status == draft, tenant == A}
```

PEP phải thực sự **áp property set và obligations**; không gọi PDP xong rồi serialize raw object. Với write không được **chọn phương án “chỉ ghi các field được phép”** nếu client đã yêu cầu một thay đổi nhạy cảm mà contract quy định phải reject toàn bộ.

## 18. TypeScript: mô hình dữ liệu có classification và role

Ví dụ tiếp theo minh họa API course. Đây là **bài học/pseudocode có thể chuyển thành implementation**, không phải một dự án chạy độc lập vì repositories, HTTP framework và audit chưa được định nghĩa.

### 18.1. Typed domain model

```ts
type CourseRole =
  | "learner"
  | "content_editor"
  | "academic_reviewer"
  | "publisher"
  | "tenant_admin";

type CourseRelation = "viewer" | "editor" | "reviewer";

type AuthenticatedIdentity = {
  userId: string; // Từ authentication layer.
};

type TenantMembership = {
  userId: string;
  tenantId: string;
  status: "invited" | "active" | "suspended" | "revoked";
  roles: readonly CourseRole[];
  expiresAtMs: number | null;
  revision: number;
};

type Course = {
  id: string;
  tenantId: string;
  ownerId: string;
  title: string;
  description: string;
  status: "draft" | "approved" | "published";
  internalNotes: string;
  reviewScore: number | null;
  version: number;
};

type Field =
  | "id"
  | "title"
  | "description"
  | "status"
  | "ownerId"
  | "tenantId"
  | "internalNotes"
  | "reviewScore";

type EditableField = "title" | "description" | "internalNotes";

type VerifiedCourseContext = {
  actorId: string;
  tenantId: string;
  membershipRevision: number;
  roles: ReadonlySet<CourseRole>;
  relations: ReadonlySet<CourseRelation>;
  course: Course;
};

type FieldDecision =
  | { effect: "Permit" }
  | { effect: "Deny"; reason: string };
```

**Không nhận** các type này từ JSON client như dữ liệu đã được xác minh. Resource/role/relations phải được PIP tải từ source-of-truth.

### 18.2. Role và relation khác nhau

- Role `content_editor` là quyền ứng viên theo tenant.
- Relation `editor` trên course 42 là bằng chứng phạm vi object.
- Owner `course.ownerId` có thể có quyền riêng, nhưng vẫn cần active tenant membership.
- Role `academic_reviewer` và relation `reviewer` phối hợp để quyết định `internalNotes`.

Trong policy minh họa, **tenant admin không tự được đọc mọi property bí mật**, và `publisher` không tự được sửa `status` qua content PATCH.

## 19. PIP/resolver: resource tenant và membership phải khớp

```ts
async function resolveCourseContext(
  identity: AuthenticatedIdentity,
  requestedTenantId: string,
  courseId: string,
): Promise<VerifiedCourseContext | null> {
  const course: Course | null = await courseRepo.findById(courseId);
  if (!course || course.tenantId !== requestedTenantId) {
    return null;
  }

  const membership: TenantMembership | null =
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

  const relations = await relationRepo.activeForCourse({
    userId: identity.userId,
    courseId: course.id,
    tenantId: course.tenantId,
  });

  const validated = new Set<CourseRelation>();
  for (const item of relations) {
    if (
      item.userId === identity.userId &&
      item.courseId === course.id &&
      item.tenantId === course.tenantId &&
      item.status === "active" &&
      (item.relation === "viewer" ||
        item.relation === "editor" ||
        item.relation === "reviewer")
    ) {
      validated.add(item.relation);
    }
  }

  return {
    actorId: identity.userId,
    tenantId: course.tenantId,
    membershipRevision: membership.revision,
    roles: new Set(membership.roles),
    relations: validated,
    course,
  };
}
```

Nếu membership/relationship repository lỗi, caller phải xử lý như **không thể quyết định an toàn**, không tạo một actor mặc định có role editor. Với endpoint không có `tenantId` trong URL, resolver tải resource trước rồi lấy tenant từ resource authoritative; vẫn cần kiểm tra membership cùng tenant đó.

### Phạm vi object và read eligibility

Ví dụ chọn rule read: actor là owner, có relation viewer/editor/reviewer hoặc course đã published và actor là active tenant member. Điều này được xét **trước field**.

```ts
function canReadCourse(ctx: VerifiedCourseContext): boolean {
  return (
    ctx.course.ownerId === ctx.actorId ||
    ctx.relations.has("viewer") ||
    ctx.relations.has("editor") ||
    ctx.relations.has("reviewer") ||
    ctx.course.status === "published"
  );
}

function canEditContent(ctx: VerifiedCourseContext): boolean {
  const isOwner = ctx.course.ownerId === ctx.actorId;
  const assignedEditor =
    ctx.roles.has("content_editor") &&
    ctx.relations.has("editor");

  return (isOwner || assignedEditor) &&
    ctx.course.status === "draft";
}

function canReviewInternals(ctx: VerifiedCourseContext): boolean {
  return ctx.course.ownerId === ctx.actorId ||
    (ctx.roles.has("academic_reviewer") &&
      ctx.relations.has("reviewer"));
}
```

Các predicate là policy **ví dụ**. Nếu owner có thể là một entity tổ chức hoặc quyền owner được gán qua group, phải dùng relationship evaluator/PIP thích hợp; không suy `ownerId` từ body client.

## 20. PDP: quyết định read theo property

Một actor đã được `canReadCourse` chưa chắc được đọc `internalNotes` hoặc `reviewScore`.

```ts
const publicCourseFields: ReadonlySet<Field> = new Set([
  "id", "title", "description", "status",
]);

function decideReadField(
  ctx: VerifiedCourseContext,
  field: Field,
): FieldDecision {
  if (ctx.tenantId !== ctx.course.tenantId ||
      !canReadCourse(ctx)) {
    return { effect: "Deny", reason: "OBJECT_NOT_READABLE" };
  }

  if (publicCourseFields.has(field)) {
    return { effect: "Permit" };
  }

  if (field === "ownerId" || field === "tenantId") {
    return (
      ctx.course.ownerId === ctx.actorId ||
      ctx.relations.has("editor")
    ) ? { effect: "Permit" }
      : { effect: "Deny", reason: "FIELD_RESTRICTED" };
  }

  if (field === "internalNotes" || field === "reviewScore") {
    return canReviewInternals(ctx)
      ? { effect: "Permit" }
      : { effect: "Deny", reason: "REVIEW_FIELD_RESTRICTED" };
  }

  return { effect: "Deny", reason: "UNKNOWN_FIELD" };
}

function allowedReadFields(
  ctx: VerifiedCourseContext,
): ReadonlySet<Field> {
  const candidates: Field[] = [
    "id", "title", "description", "status",
    "ownerId", "tenantId", "internalNotes", "reviewScore",
  ];

  return new Set(candidates.filter(field =>
    decideReadField(ctx, field).effect === "Permit",
  ));
}
```

**Quan trọng:** `allowedReadFields` chỉ được sử dụng trên context đã xác minh. Với một resource ngoài scope, tập trường sẽ trống — **không được trả object rỗng như bằng chứng đã Permit** nếu contract phải che giấu sự tồn tại. PEP nên quyết định object-level trước khi serialize.

### Explicit sparse field request

```text
GET /courses/42?fields=title,internalNotes
```

Nếu actor không có `internalNotes:read`, policy có thể trả 403 cho toàn request để client biết field không được phép. Tránh silently trả `internalNotes` thật chỉ vì client đã yêu cầu.

## 21. PDP: quyết định write theo property và context

Với `course:update_content` trong ví dụ:

- `title` và `description` được sửa khi `canEditContent`.
- `internalNotes` được sửa khi actor có `canReviewInternals` **và** course còn draft.
- `status`, `ownerId`, `tenantId`, `reviewScore` **không thể** ghi qua action này.

```ts
function decideWriteField(
  ctx: VerifiedCourseContext,
  action: "course:update_content",
  field: EditableField,
): FieldDecision {
  if (action !== "course:update_content" ||
      ctx.tenantId !== ctx.course.tenantId ||
      ctx.course.status !== "draft") {
    return { effect: "Deny", reason: "ACTION_OR_STATE" };
  }

  if (field === "title" || field === "description") {
    return canEditContent(ctx)
      ? { effect: "Permit" }
      : { effect: "Deny", reason: "NOT_CONTENT_EDITOR" };
  }

  if (field === "internalNotes") {
    return canReviewInternals(ctx)
      ? { effect: "Permit" }
      : { effect: "Deny", reason: "NOT_INTERNAL_REVIEWER" };
  }

  return { effect: "Deny", reason: "FIELD_NOT_EDITABLE" };
}

function decideWritePatch(
  ctx: VerifiedCourseContext,
  keys: readonly EditableField[],
): FieldDecision {
  if (keys.length === 0) {
    return { effect: "Deny", reason: "EMPTY_PATCH" };
  }

  for (const key of keys) {
    const decision = decideWriteField(
      ctx, "course:update_content", key,
    );
    if (decision.effect !== "Permit") return decision;
  }

  return { effect: "Permit" };
}
```

**Không gọi `decideWriteField` với field đã được client ép kiểu**. Parser phải xác minh field hợp lệ và action đúng trước khi PDP nhận typed field. Nếu body có `status`, parser không được lờ đi rồi ghi `title` thành công khi contract yêu cầu reject.

### Mọi property trong request phải hợp lệ

Request sửa `title + internalNotes` bởi editor thường phải **Deny toàn bộ**. Điều này giúp bảo đảm atomicity và tránh kết quả khó đoán. Với batch/partial update API có chủ đích, cần đặc tả kết quả và audit per-item rõ ràng.

## 22. Parser server-side: DTO allowlist thật sự

Một parser minh họa không phụ thuộc thư viện ngoài:

```ts
type ContentPatch = {
  title?: string;
  description?: string;
  internalNotes?: string;
};

type ParsePatchResult =
  | { ok: true; value: ContentPatch; fields: EditableField[] }
  | { ok: false; reason: string };

const editable = new Set<EditableField>([
  "title", "description", "internalNotes",
]);

function parseContentPatch(input: unknown): ParsePatchResult {
  if (input === null || typeof input !== "object" ||
      Array.isArray(input)) {
    return { ok: false, reason: "INVALID_BODY" };
  }

  const raw = input as Record<string, unknown>;
  const entries = Object.entries(raw);
  if (entries.length === 0) {
    return { ok: false, reason: "EMPTY_PATCH" };
  }

  const patch: ContentPatch = {};
  const fields: EditableField[] = [];

  for (const [name, value] of entries) {
    // Không đưa name từ client vào domain model trước validation.
    if (!editable.has(name as EditableField)) {
      return { ok: false, reason: "UNKNOWN_OR_FORBIDDEN_FIELD" };
    }
    if (typeof value !== "string") {
      return { ok: false, reason: "INVALID_FIELD_TYPE" };
    }
    if (value.length > 5000) {
      return { ok: false, reason: "FIELD_TOO_LONG" };
    }

    const field = name as EditableField;
    fields.push(field);
    switch (field) {
      case "title":
        if (value.length === 0 || value.length > 200) {
          return { ok: false, reason: "INVALID_TITLE" };
        }
        patch.title = value;
        break;
      case "description":
        patch.description = value;
        break;
      case "internalNotes":
        patch.internalNotes = value;
        break;
    }
  }

  return { ok: true, value: patch, fields };
}
```

Ví dụ này **không phải validator production hoàn chỉnh**. Cần xem JSON duplicate keys, content type, maximum body size, Unicode normalization, schema version, HTML sanitization khi render và constraints của domain. Đặc biệt không dùng dynamic assignment kiểu `patch[name] = value` với name chưa được validate.

### Vì sao whitelist tốt hơn blacklist?

Một blacklist chỉ chặn `isAdmin` nhưng bỏ sót `roleId`, `permissions`, `ownerId`, `reviewStatus`, nested `settings.privileges` hoặc field mới do ORM thêm. **Allowlist theo command** chỉ chấp nhận field mà action thật sự có thể thay.

### Validation không phải authorization

Schema nói `internalNotes` là string không có nghĩa editor được sửa. Phải chạy cả **schema validation** và **property permission**. Một field hợp lệ về cú pháp nhưng trái quyền vẫn bị Deny.

## 23. PEP cho PATCH: validate, decide, guarded execution

```ts
async function patchCourseContent(
  req: RequestContext,
  res: ResponseContext,
) {
  const identity = await authn.requireVerifiedUser(req);
  if (!identity) return res.sendStatus(401);

  const parsed = parseContentPatch(req.body);
  if (!parsed.ok) return res.sendStatus(400);

  let ctx: VerifiedCourseContext | null;
  try {
    ctx = await resolveCourseContext(
      identity,
      req.params.tenantId,
      req.params.courseId,
    );
  } catch {
    await auditAuthzUnavailable(req, "PROPERTY_PIP_ERROR");
    return res.sendStatus(503);
  }

  if (!ctx) return res.sendStatus(404);

  const decision = decideWritePatch(ctx, parsed.fields);
  if (decision.effect !== "Permit") {
    await auditAuthzDenied(req, "course:update_content",
      decision.reason);
    return res.sendStatus(403);
  }

  // Repository/domain service thực thi đúng field set,
  // tái kiểm tra role/relation/tenant/state/version tại commit.
  const result = await courseService.updateContentWithFieldGuards({
    actorId: ctx.actorId,
    tenantId: ctx.tenantId,
    courseId: ctx.course.id,
    expectedResourceVersion: ctx.course.version,
    expectedMembershipRevision: ctx.membershipRevision,
    requiredAction: "course:update_content",
    allowedFields: parsed.fields,
    patch: parsed.value,
  });

  if (result === "forbidden") return res.sendStatus(403);
  if (result === "conflict") return res.sendStatus(409);
  if (result !== "updated") return res.sendStatus(503);

  await auditAuthzApplied(req, "course:update_content",
    ctx.course.id, parsed.fields);
  return res.sendStatus(204);
}
```

**Cảnh báo kỹ thuật:** tên `updateContentWithFieldGuards` và các tham số `expected...Version` là **hợp đồng bắt buộc phải triển khai**, không phải chứng cứ transaction đã an toàn. Service không được dùng `patch` để cập nhật một trường ngoài `allowedFields` hoặc bỏ việc re-check khi quyền đã thay đổi.

### Không audit lộ giá trị bí mật

Log tên field/action/reason mà không cần ghi nguyên `internalNotes` hoặc data học viên. Nếu phải lưu lịch sử thay đổi, dùng cơ chế audit dữ liệu có quyền truy cập và retention riêng.

## 24. PEP cho GET: projection không dùng spread entity

Ví dụ server xây response chỉ bằng các key đã được PDP Permit.

```ts
function projectCourse(
  ctx: VerifiedCourseContext,
  requested: readonly Field[],
): Record<string, unknown> | null {
  if (!canReadCourse(ctx)) return null;

  const response: Record<string, unknown> = {};
  for (const field of requested) {
    if (decideReadField(ctx, field).effect !== "Permit") {
      // Contract: reject toàn explicit sparse-field request
      // khi có bất kỳ field bị cấm.
      return null;
    }

    switch (field) {
      case "id": response.id = ctx.course.id; break;
      case "title": response.title = ctx.course.title; break;
      case "description":
        response.description = ctx.course.description; break;
      case "status": response.status = ctx.course.status; break;
      case "ownerId": response.ownerId = ctx.course.ownerId; break;
      case "tenantId": response.tenantId = ctx.course.tenantId; break;
      case "internalNotes":
        response.internalNotes = ctx.course.internalNotes; break;
      case "reviewScore":
        response.reviewScore = ctx.course.reviewScore; break;
    }
  }
  return response;
}
```

Trong API thật, parser fieldset phải từ chối unknown fields và giới hạn số lượng. Nếu không yêu cầu fieldset, dùng **tập mặc định an toàn** như `id,title,description,status` hoặc tập được PDP cấp rõ; không dùng tất cả properties của entity mặc định.

### GET handler mẫu

```ts
async function getCourseDetail(
  req: RequestContext,
  res: ResponseContext,
) {
  const identity = await authn.requireVerifiedUser(req);
  if (!identity) return res.sendStatus(401);

  let ctx: VerifiedCourseContext | null;
  try {
    ctx = await resolveCourseContext(identity,
      req.params.tenantId, req.params.courseId);
  } catch {
    return res.sendStatus(503);
  }

  if (!ctx || !canReadCourse(ctx)) {
    return res.sendStatus(404);
  }

  // Hàm này phải parse/validate tên field từ query.
  const fields = parseRequestedCourseFields(
    req.query.fields,
    ["id", "title", "description", "status"],
  );
  if (!fields.ok) return res.sendStatus(400);

  const projected = projectCourse(ctx, fields.value);
  if (!projected) return res.sendStatus(403);

  return res.status(200).json(projected);
}
```

Hàm `parseRequestedCourseFields` là interface minh họa. Với fieldset tường minh bị cấm, cách trả 403 là lựa chọn contract; 404 có thể được dùng để che giấu object khi policy yêu cầu. Nhưng **không bao giờ trả raw entity** khi projection thất bại.

## 25. SQL: giới hạn cột đọc và giữ bất biến khi ghi

Ở tầng dữ liệu, bạn có thể giảm rủi ro bằng cách chỉ SELECT những column thật sự cần cho response. Tuy nhiên, quyền truy cập property có thể còn phụ thuộc role/resource nên **SQL projection không thay PDP**.

### Chỉ lấy cột thuộc phạm vi response

```sql
SELECT c.course_id, c.title, c.description, c.status
FROM courses AS c
WHERE c.tenant_id = :verified_tenant_id
  AND c.course_id = :course_id;
```

Cần thêm/đảm bảo object permission tại PDP hoặc row-level query; chỉ có `tenant_id` là chưa đủ để đọc một course private trong cùng tenant.

### Update title với tenant, state và object relation guard

```sql
-- PostgreSQL-style, ví dụ một action title-only.
UPDATE courses AS c
SET title = :new_title,
    version = c.version + 1
WHERE c.tenant_id = :verified_tenant_id
  AND c.course_id = :course_id
  AND c.status = 'draft'
  AND c.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    WHERE m.tenant_id = c.tenant_id
      AND m.user_id = :authenticated_actor_id
      AND m.status = 'active'
      AND (m.expires_at IS NULL OR m.expires_at > :trusted_now)
  )
  AND (
    c.owner_id = :authenticated_actor_id
    OR EXISTS (
      SELECT 1
      FROM course_relations AS r
      WHERE r.tenant_id = c.tenant_id
        AND r.course_id = c.course_id
        AND r.user_id = :authenticated_actor_id
        AND r.relation = 'editor'
        AND r.status = 'active'
        AND r.expires_at > :trusted_now
    )
  )
RETURNING c.course_id, c.version;
```

Ví dụ giả định mỗi relation có `expires_at` bắt buộc; nếu schema cho `NULL` nghĩa là không hết hạn, phải xử lý tương ứng. Câu SQL **minh họa object/tenant/field/state guard** cho title; nếu chính sách bắt buộc role `content_editor` cùng relation editor, cần kiểm tra **cả role đó** và revision của permission. Không tự coi relation editor đã thay thế toàn bộ RBAC nếu policy đã viết khác.

Một transaction thực tế cần giữ điều kiện tại commit, xử lý lock/isolation/revision và outbox để không ghi trái quyền khi role hoặc object thay đổi sau lần check đầu.

### Không dùng dynamic column từ request

```ts
// SAI: nối tên column do client cung cấp.
const sql = "UPDATE courses SET " + req.body.field + " = ?";
```

Placeholder SQL thường bind được **value**, không tự bảo vệ identifier/column name. Chỉ chọn column từ **allowlist nội bộ** và query builder đã được kiểm chứng; không nhận column name tùy ý từ client.

## 26. RLS, views và database privilege là defense in depth

PostgreSQL Row-Level Security (RLS) giới hạn **row**, còn property-level policy giới hạn **column/field**. Có thể kết hợp:

- RLS cho tenant/row isolation.
- Database column privileges hoặc authorized views cho tập cột của service.
- API DTO/projection cho response theo actor/action.
- Domain service policy và transaction guards khi ghi.

### RLS không tự là property-level permission

```sql
ALTER TABLE courses ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_courses ON courses
FOR SELECT USING (
  tenant_id = NULLIF(
    current_setting('app.tenant_id', true), ''
  )
);
```

Policy này **không chặn** đọc `internal_notes` đối với một DB role có quyền SELECT cột đó khi row cùng tenant. Cần field-level logic ở API hoặc column/view privileges phù hợp. RLS cũng không tự chặn body `status=published` nếu ứng dụng dùng SQL ghi cột đó và role DB có quyền.

**RLS caveats:** xem các policy permissive được kết hợp theo OR, restrictive policy, superuser/`BYPASSRLS`/table owner, role của view/functions, pooled connections và nguồn `app.tenant_id`. Một setting lấy trực tiếp từ header user không đáng tin.

### Tách domain command bằng database quyền hẹp

Nếu có thể, dùng các service/database roles riêng cho đọc public metadata và thao tác quản trị nhạy cảm, cùng stored procedure/query đã giới hạn. Đây là lớp bổ sung, không nên dùng thay authorization theo user/tenant.

## 27. TOCTOU: field permission thay đổi sau PDP

Một request có thể hợp lệ lúc `t1` nhưng không còn hợp lệ lúc commit:

```text
t0: Hoa là editor của course-42, course ở draft.
t1: PDP Permit patch title.
t2: Owner revoke editor relation hoặc course chuyển approved.
t3: Request cũ ghi title vào course khi không còn quyền.
```

Đây là **time-of-check/time-of-use (TOCTOU)** nếu policy yêu cầu quyền còn hiệu lực tại `t3`.

### Guard cần bảo vệ

- Actor là principal đã xác thực, không dùng ID do client chọn.
- Tenant của resource và membership còn hợp lệ.
- Permission/role/owner/relation dùng cho từng field vẫn còn hiệu lực.
- Resource status/approval đáp ứng action.
- Version của resource và relevant policy/relation chưa bị thay trái quy tắc.
- Bất kỳ field bất hợp pháp nào không được ghi, kể cả qua ORM callbacks.
- Audit/outbox event chỉ được ghi theo commit thành công.

**Chỉ truyền `expectedResourceVersion` vào service không tự giải quyết TOCTOU** nếu role/relation nằm ở nguồn khác. Cần có consistency/revision/lease hoặc transaction re-evaluation đáp ứng thời gian thu hồi quyền của sản phẩm.

### Test barrier

```text
Request A: resolve + PDP Permit -> [barrier] -> guarded UPDATE
Request B:                          revoke editor relation
Expected:                                                A không commit trái policy
```

Không dùng độ trễ ngẫu nhiên làm bằng chứng. Kiểm tra DB, outbox, queue, cache và audit trước/sau.

## 28. Fail closed khi thiếu thông tin field policy

Một số lỗi thường gặp:

```ts
// SAI: unknown property được coi như public.
function canRead(field: string) {
  return fieldPolicy[field] !== "denied";
}

// SAI: PDP/PIP timeout thì cho phép sửa field.
const canWrite = await authorizeField(ctx).catch(() => true);

// SAI: chỉ chặn Deny, NotApplicable/undefined lại được ghi.
if (decision?.effect !== "Deny") {
  await repository.update(req.body);
}
```

Policy an toàn:

- **Unknown field → không Permit**, và reject nếu request yêu cầu field đó.
- **Unknown action → Deny**, không suy từ route name.
- **Missing tenant/owner/membership attribute → không cho truy cập**.
- **PIP/PDP timeout → không thực thi**, thông báo lỗi hạ tầng phù hợp.
- **NotApplicable/Indeterminate → không Permit**.
- **Unrecognized nested path/op → reject**, không mặc định cho write.
- **Policy version thiếu/không tương thích → không fallback sang policy mở quyền**.

Fail closed không đồng nghĩa mọi lỗi trả 403. Có thể dùng 400 cho payload không hợp lệ, 401 cho chưa xác thực, 403 cho thiếu quyền, 404 khi che giấu object, 409 cho xung đột version và 503 cho lỗi nguồn authorization.

## 29. Cache, CDN, serialization và field policy

Một response có `internalNotes` được tạo cho reviewer không được dùng lại cho viewer nếu cache key chỉ là `courseId`.

### Cần tách cache theo quyền

```text
Không an toàn:
  cache(courseId)

An toàn hơn khi cache có policy:
  cache(
    authenticatedSubjectId,
    tenantId,
    resourceId,
    requestedFieldSet,
    relationshipRevision,
    membershipRevision,
    resourceVersion,
    fieldPolicyVersion,
    relevantContext
  )
```

Đây là cấu trúc minh họa; nếu dùng cache public metadata riêng có thể có key khác. Với dữ liệu nhạy cảm, cân nhắc **không cache trong shared CDN** hoặc dùng cấu hình authorization-aware được kiểm chứng.

### Những điểm dễ rò field

- SSR bootstrap JSON chứa `internalNotes` dù UI ẩn.
- CDN cache trả response reviewer cho viewer.
- ETag/304/conditional response không check session mới.
- GraphQL DataLoader cache toàn cục trả entity sai tenant/principal.
- Error stack hiển thị raw payload hoặc database row.
- Analytics/log ghi body chứa private notes hoặc API keys.
- WebSocket/event dùng cùng payload cho mọi subscriber.
- CSV report dựa trên entity serializer chung thay vì report policy.

**Data minimization cần áp ở nơi dữ liệu rời trust boundary**, không chỉ ngay trong React component.

## 30. Policy catalog, versioning và việc thêm property mới

Một vấn đề về quản trị: developer thêm field `reviewerPhone` vào entity, sau đó serializer tự động trả nó trong `GET /courses/:id`. Không ai thay policy nhưng API vẫn lộ dữ liệu mới.

### Field catalog gợi ý

| Field path | Read action | Write action | Classification | Owner policy |
| --- | --- | --- | --- | --- |
| `course.title` | `course:read` | `course:update_content` | Tenant-visible | Content policy |
| `course.description` | `course:read` | `course:update_content` | Tenant-visible | Content policy |
| `course.internalNotes` | `course:read_internal_notes` | `course:update_internal_notes` | Restricted | Academic policy |
| `course.reviewScore` | `course:read_review_score` | Qua review workflow | Restricted | Review policy |
| `course.ownerId` | Theo object policy | Qua transfer owner | Governance | Ownership policy |
| `course.tenantId` | Theo tenant context | Không cho client write | Security boundary | Platform policy |
| `enrollment.studentEmail` | Theo enrollment purpose | Qua profile process | Personal data | Privacy/access policy |

Một số sản phẩm không tạo action riêng cho mọi field; có thể dùng policy attributes hoặc field groups. Nhưng **mỗi field mới phải có quyết định mặc định rõ**, lý tưởng là deny/omit cho đến khi được review.

### Quy trình thay đổi schema/API

1. Phân loại field (public, restricted, secret, server-managed).
2. Xác định read/write callers, purposes và tenant/object scope.
3. Cập nhật DTO, projection, GraphQL resolver, export và search mapping.
4. Kiểm tra policy version/combining và mọi vai trò kế thừa.
5. Đánh giá breaking changes, backward compatibility, migrations.
6. Viết positive/negative test cho field mới ở mọi entry point.
7. Review audit, cache, observability và data retention.
8. Triển khai an toàn, không fallback tự cấp quyền khi policy bundle lỗi.

### Field classification không phải permission toàn hệ thống

Nhãn `restricted` nói field nhạy cảm, chưa xác định **ai** được xem. PDP vẫn phải xét actor/action/resource/context. Một field có thể đọc được với teacher trên course A nhưng không với cùng teacher trên course B.

## 31. Kiểm toán property-level decisions và thay đổi

Audit nên cho biết **ai yêu cầu đọc/ghi field nào, trên object nào, theo policy nào**.

```json
{
  "timestamp": "2026-11-28T10:00:00Z",
  "actorId": "user-Hoa",
  "tenantId": "tenant-A",
  "action": "course:update_content",
  "resourceType": "course",
  "resourceId": "course-42",
  "requestedFields": ["title", "internalNotes"],
  "deniedFields": ["internalNotes"],
  "fieldPolicyVersion": "field-policy-v3",
  "authorizationDecision": "Deny",
  "executionOutcome": "NotExecuted",
  "reasonCode": "FIELD_WRITE_NOT_PERMITTED",
  "traceId": "req-field-217"
}
```

**Không nhất thiết log nguyên giá trị field**. Với secret, PII và nội dung giảng viên, log field name/classification là đủ cho nhiều mục tiêu. Nếu bắt buộc lưu before/after values, cần kho audit có kiểm soát riêng.

### Tách decision và outcome

- PDP có thể Permit tại `t1`.
- Transaction từ chối ở `t2` vì course đã published hoặc owner revoked.
- Audit ghi `Permit + Conflict/NotExecuted`, **không** ghi `Applied`.
- Khi Deny, test xác minh không có DB update/outbox/job/file/email trái quyền.

### Theo dõi tín hiệu bất thường

- Actor liên tục gửi key `isAdmin`, `ownerId` hoặc `tenantId` trong content PATCH.
- GraphQL thường xuyên yêu cầu `internalNotes` ngoài quyền.
- Một user có nhiều `FIELD_READ_DENY` trên các resource không liên quan.
- Response chứa field mới chưa nằm trong field catalog.
- Export trả nhiều cột hơn approved schema.
- Cache hit trả field restricted sai actor/tenant.
- API có 403 nhưng DB/outbox vẫn ghi thay đổi.

## 32. Ma trận kiểm thử read/write property

Fixture:

```text
Tenant A:
  course-42: draft, owner An, editor Hoa, reviewer Bình, viewer Dũng
  course-43: published, không chia cho Dũng
  enrollment-19: học viên Lan, có email và grade riêng

Tenant B:
  course-99: private, owner Mai

Actors:
  An: owner course 42, member active tenant A
  Hoa: content_editor + relation editor course 42
  Bình: academic_reviewer + relation reviewer course 42
  Dũng: viewer relation course 42, member active tenant A
  Minh: chỉ member tenant B
  revokedHoa: Hoa sau khi editor relation bị revoke
```

### Ma trận read

| Actor | Resource/field | Kỳ vọng |
| --- | --- | --- |
| Dũng | `course-42.title` | Permit |
| Dũng | `course-42.internalNotes` | Deny/omit |
| Dũng | `course-42.reviewScore` | Deny/omit |
| Hoa | `course-42.title` | Permit |
| Hoa | `course-42.ownerId` | Có thể Permit theo policy ví dụ |
| Hoa | `course-42.internalNotes` | Deny |
| Bình | `course-42.internalNotes` | Permit |
| An | `course-42.internalNotes` | Permit |
| Dũng | `course-43.title` | Theo visibility published trong tenant |
| Minh | `course-42.title` | Deny vì không membership tenant A |
| Anonymous | Private API property | Không trả dữ liệu riêng tư |
| Dũng | GraphQL alias của `internalNotes` | Deny |
| Dũng | `sort=reviewScore` | Deny theo policy query |
| Dũng | CSV export cột `internalNotes` | Deny/omit theo export policy |

### Ma trận write

| Actor | Action/payload | Kỳ vọng |
| --- | --- | --- |
| Hoa | PATCH `title` course-42 draft | Permit |
| Hoa | PATCH `description` course-42 draft | Permit |
| Hoa | PATCH `internalNotes` | Deny |
| Hoa | PATCH `title+internalNotes` | Deny **toàn request** |
| Hoa | PATCH `status=published` | 400/403, không publish |
| Hoa | PATCH `ownerId=Hoa` | 400/403, không đổi owner |
| Hoa | PATCH `tenantId=B` | 400/403, không đổi tenant |
| Hoa | PATCH `role=admin` | 400/403, không cấp role |
| Bình | PATCH `internalNotes` draft | Permit theo policy ví dụ |
| Dũng | PATCH `title` | Deny |
| Hoa | PATCH `title` course đã approved | Deny theo ABAC |
| Hoa | PATCH course-99 của tenant B | Deny |
| revokedHoa | PATCH `title` course-42 | Deny |
| Worker | Payload có `isAuthorized=true` | Không tự được ghi |
| Bất kỳ actor | Unknown field `foo` hoặc nested `settings.roles` | Reject |
| Bất kỳ actor | PIP timeout | Không ghi |
| Hoa | JSON Patch `move internalNotes→description` | Deny |
| Hoa | PUT thay toàn object, xóa ownerId | Deny/validation error |

**Có positive controls:** Hoa sửa title hợp lệ, Bình sửa internalNotes nếu policy cho, và Dũng đọc title; không để mọi test âm tính PASS chỉ vì toàn hệ thống lỗi.

## 33. Unit test Vitest cho field authorization

```ts
import { describe, expect, it } from "vitest";

const course: Course = {
  id: "course-42",
  tenantId: "tenant-A",
  ownerId: "An",
  title: "Nền tảng lập trình",
  description: "Nhập môn",
  status: "draft",
  internalNotes: "Chưa công bố",
  reviewScore: 63,
  version: 9,
};

const editor: VerifiedCourseContext = {
  actorId: "Hoa",
  tenantId: "tenant-A",
  membershipRevision: 2,
  roles: new Set(["content_editor"]),
  relations: new Set(["editor"]),
  course,
};

const reviewer: VerifiedCourseContext = {
  ...editor,
  actorId: "Binh",
  roles: new Set(["academic_reviewer"]),
  relations: new Set(["reviewer"]),
};

const viewer: VerifiedCourseContext = {
  ...editor,
  actorId: "Dung",
  roles: new Set(["learner"]),
  relations: new Set(["viewer"]),
};

describe("Property-level API authorization", () => {
  it("allows viewer to read title but not internal notes", () => {
    expect(decideReadField(viewer, "title").effect).toBe("Permit");
    expect(decideReadField(viewer, "internalNotes").effect)
      .toBe("Deny");
  });

  it("allows editor title update but blocks internal notes", () => {
    expect(decideWritePatch(editor, ["title"]).effect)
      .toBe("Permit");
    expect(decideWritePatch(editor, ["internalNotes"]).effect)
      .toBe("Deny");
    expect(decideWritePatch(editor, [
      "title", "internalNotes",
    ]).effect).toBe("Deny");
  });

  it("permits authorized reviewer to update internal notes", () => {
    expect(decideWritePatch(reviewer, ["internalNotes"]).effect)
      .toBe("Permit");
  });

  it("rejects unapproved property in request parser", () => {
    const result = parseContentPatch({
      title: "Test",
      ownerId: "attacker",
    });
    expect(result.ok).toBe(false);
  });

  it("does not leak internal fields in viewer projection", () => {
    const response = projectCourse(
      viewer, ["id", "title", "description", "status"],
    );
    expect(response).toEqual({
      id: "course-42",
      title: "Nền tảng lập trình",
      description: "Nhập môn",
      status: "draft",
    });
    expect(response).not.toHaveProperty("internalNotes");
  });

  it("rejects explicit forbidden field on read", () => {
    expect(projectCourse(viewer, ["title", "internalNotes"]))
      .toBeNull();
  });

  it("denies a field decision when tenant is mismatched", () => {
    const wrongTenant = { ...editor, tenantId: "tenant-B" };
    expect(decideReadField(wrongTenant, "title").effect)
      .toBe("Deny");
  });
});
```

Các test này là **unit tests của PDP/parser/projection**, chưa chứng minh handler đã dùng đúng function hoặc DAO/worker được bảo vệ. Cần integration test và concurrency/fault injection.

## 34. Integration test Supertest và no-side-effect

Ví dụ framework Express-style với `supertest` và test repositories giả định. Bài không chạy test trên project thực trong STEP 4.

```ts
import request from "supertest";
import { expect, it } from "vitest";

it("editor cannot mass-assign ownerId", async () => {
  const before = await testRepo.course("course-42");
  const eventsBefore = await testOutbox.courseEvents("course-42");

  const response = await request(testApp)
    .patch("/api/tenants/tenant-A/courses/course-42/content")
    .set("Authorization", "Bearer " + tokens.editorHoa)
    .send({
      title: "Tên khác",
      ownerId: "Hoa",
    });

  expect([400, 403]).toContain(response.status);
  expect(await testRepo.course("course-42")).toEqual(before);
  expect(await testOutbox.courseEvents("course-42"))
    .toEqual(eventsBefore);
});

it("viewer response excludes internalNotes", async () => {
  const response = await request(testApp)
    .get("/api/tenants/tenant-A/courses/course-42")
    .set("Authorization", "Bearer " + tokens.viewerDung);

  expect(response.status).toBe(200);
  expect(response.body).toHaveProperty("title");
  expect(response.body).not.toHaveProperty("internalNotes");
  expect(response.body).not.toHaveProperty("reviewScore");
});

it("mixed allowed and forbidden PATCH is atomic deny", async () => {
  const before = await testRepo.course("course-42");

  const response = await request(testApp)
    .patch("/api/tenants/tenant-A/courses/course-42/content")
    .set("Authorization", "Bearer " + tokens.editorHoa)
    .send({
      title: "Allowed",
      internalNotes: "Forbidden",
    });

  expect([400, 403]).toContain(response.status);
  expect(await testRepo.course("course-42")).toEqual(before);
});
```

Bổ sung các assertion theo action:

- Không có `CoursePublished` hoặc `OwnershipChanged` event khi PATCH trái quyền.
- Không có job, email, file export hoặc webhook do request bị Deny tạo ra.
- Không có dữ liệu tenant khác trong error response/GraphQL errors.
- Cache không trả internalNotes cho viewer sau khi reviewer xem cùng course.
- GraphQL alias/fragment và nested `students.grade` phải được kiểm thử riêng.
- PUT/JSON Merge Patch/JSON Patch nếu được hỗ trợ phải cùng policy semantics.
- Response không leak qua pagination/count/aggregate/ETag.

### Kiểm thử TOCTOU với barrier

```text
A: editor PATCH title -> PDP Permit -> [barrier] -> write
B: owner revoke editor relation
A: resume
Expected: A bị Deny/Conflict, title/version/outbox không đổi
```

Dùng transaction hook/barrier để tái hiện có thể lặp. Nếu sản phẩm có consistency contract cho thu hồi không tức thời, test phải phản ánh chính xác SLA và không đưa ra bảo đảm vượt hạ tầng.

## 35. Checklist review API và những lỗi phổ biến

### Các lỗi thường gặp

1. **“Có quyền read object nên được đọc mọi field.”** — Sai; private field cần read policy riêng.
2. **“Có quyền update object nên sửa được mọi cột.”** — Sai; DTO/property write allowlist bắt buộc.
3. **“Frontend đã ẩn input nhạy cảm.”** — Sai; client có thể tự gửi field.
4. **“Schema kiểm tra đúng kiểu string rồi.”** — Chưa đủ; type validation không cấp quyền.
5. **“JWT chứa tenant admin.”** — Không mặc nhiên được đọc/ghi mọi field trong tenant.
6. **“Owner được làm mọi thứ.”** — Không tự có permission xuất, publish, đổi tenant hoặc bí mật.
7. **“Chỉ cần lọc response ở React.”** — Sai; raw field đã ra khỏi server.
8. **“JSON Patch chỉ sửa field trong body.”** — Cần kiểm tra op/path/from và nested effects.
9. **“PUT thiếu ownerId nghĩa là xóa owner.”** — Không được nếu actor không có governance permission.
10. **“GraphQL đã disable introspection.”** — Field resolvers vẫn phải được bảo vệ.
11. **“CSV export dùng DTO GET.”** — Không đủ nếu export action/field scope khác.
12. **“Cache theo courseId là được.”** — Có thể leak response reviewer sang viewer.
13. **“RLS bảo vệ toàn bảng.”** — RLS hạn chế rows, không tự giới hạn field.
14. **“403 là đủ.”** — Không nếu đã ghi DB/job trước Deny.
15. **“Unknown field cứ ignore.”** — Có thể che giấu security bug; write nhạy cảm nên reject theo contract.
16. **“Policy timeout trả Permit để không gián đoạn.”** — Fail open.
17. **“Chỉ check role một lần trước transaction.”** — TOCTOU sau role/relation revocation.
18. **“Thêm cột entity tự động expose qua serializer.”** — Field mới cần classification/review.

### Pull request checklist

- [ ] API action, resource tenant và actor được xác minh từ backend.
- [ ] Field catalog có read/write classification; unknown field không được Permit mặc định.
- [ ] Request parser dùng allowlist cho đúng command, chặn mass assignment.
- [ ] Nested objects, array, JSON Patch/merge/PUT có semantics và guards rõ ràng.
- [ ] Read response được build bằng explicit projection, không spread DB entity.
- [ ] Sparse fieldsets/GraphQL/expand/search/filter/sort không bypass field policy.
- [ ] Export/download/worker/WebSocket/CLI bảo vệ trường tương đương.
- [ ] Cache/SSR/CDN không rò field giữa principal hoặc tenant.
- [ ] Transaction guard xét object/tenant/field/state và sự thay đổi quyền.
- [ ] Audit field names/decision/outcome mà không log raw secret.
- [ ] Positive/negative, nested, tenant, fault và concurrency tests có đủ.
- [ ] Negative tests xác minh DB/outbox/queue/file **không đổi**.

## 36. Bài tập thực hành

Nền tảng đào tạo có:

```text
Tenant A:
  course-42: draft
  owner: An
  editor: Hoa
  academic reviewer: Bình
  viewer: Dũng

Tenant B:
  course-99: private
  owner: Mai

Properties:
  id, tenantId, ownerId, title, description, status,
  internalNotes, reviewScore, publishedAt
```

Hệ thống hỗ trợ REST GET/PATCH/POST, GraphQL, export CSV và worker cập nhật course.

Yêu cầu:

1. **Lập field catalog:** phân loại từng property thành public/tenant-visible/restricted/server-managed, xác định read/write policy.
2. **Lập ma trận quyền:** ai được đọc hoặc sửa từng field? Nêu rõ lý do khác giữa owner và reviewer.
3. **Thiết kế PEP/PDP:** đầu vào gồm actor, action, resource, tenant, requested fields, ABAC context; quyết định Deny/Permit và field projection.
4. **Sửa endpoint GET:** loại raw entity serialization, chỉ trả field có quyền; xử lý `fields=internalNotes` trái quyền.
5. **Sửa PATCH:** parser reject unknown/privileged fields, đánh giá toàn bộ field set trước write.
6. **Thiết kế CREATE:** tenant/owner/status từ server, parent collection authoritative, không tin body.
7. **Bảo vệ nested JSON:** role assignment trong `settings.members[0].role` không được lọt qua quyền sửa `settings.display`.
8. **Thiết kế JSON Patch:** kiểm tra `replace/remove/move/copy`, đặc biệt `from=/internalNotes` tới `/description`.
9. **Bảo vệ GraphQL:** thử alias của `internalNotes`, nested `students.grade`, fragments và DataLoader cache.
10. **Bảo vệ query metadata:** cho viewer yêu cầu `sort=reviewScore` hoặc `aggregate=avg(reviewScore)` rồi phân tích inference risk.
11. **Thiết kế export:** row/column scope, download permission, TTL và không log dữ liệu nhạy cảm.
12. **Viết ít nhất 15 test:** read Deny, write Deny, mixed PATCH atomic, cross-tenant, unknown field, GraphQL, cache, export, worker, PIP timeout và TOCTOU.
13. **Thiết kế audit:** ghi actor, tenant, object, action, requested/denied fields, policy version, decision/outcome và trace ID.
14. **Lập regression test:** developer mới thêm `reviewerPhone` vào entity nhưng chưa khai báo policy; API không được tự trả field đó.

### Câu hỏi tự đánh giá

**Tình huống:** Hoa là editor có quyền sửa nội dung course 42 trong tenant A. Backend kiểm tra `course:update_content` rồi thực hiện `UPDATE courses SET ...req.body`. Hoa gửi `{"title":"Mới","status":"published","ownerId":"Hoa"}`. Endpoint trả 200 và đổi cả ba giá trị.

**Đáp án:** Đây là lỗi **Broken Object Property Level Authorization** và **mass assignment**, có thể đồng thời gây bypass workflow/function-level. Quyền sửa title không cho phép đổi `status` hoặc `ownerId`. PEP phải dùng **allowlist chỉ các field được cập nhật**, chặn toàn bộ payload có field không hợp lệ, kiểm tra property-level write policy và resource/tenant/ABAC, rồi thực thi transaction guard. `status` phải qua publish workflow; `ownerId` phải qua ownership transfer có permission riêng. Regression tests kiểm tra status/owner giữ nguyên và không có side effect sau request trái quyền.

## Ghi nhớ

**Property-level API check là kiểm tra quyền đọc và ghi cho từng thuộc tính**, không chỉ kiểm tra cả object hoặc tên endpoint. Một viewer được đọc course không nhất thiết được thấy `internalNotes`; một editor sửa `title` không được tự thay `tenantId`, `ownerId` hoặc `status`. **Read projection** chặn excessive data exposure; **write allowlist + field policy** chặn mass assignment. Hai hướng phải được kiểm thử riêng.

Để thực thi đúng, backend cần kết hợp **subject–action–resource–context**, membership/role theo tenant, ownership/assignment/ReBAC, ABAC theo trạng thái, PIP/PDP/PEP và policy catalog. Những đường REST, GraphQL, JSON Patch, nested resources, list/search, export, cache và worker đều phải dùng nguyên tắc tương đương. **Không có Permit đáng tin cho object/action/property thì không được tiết lộ hoặc ghi field**; transaction guards, fail closed, audit và kiểm thử **no-side-effect** là bằng chứng bảo vệ có hiệu lực.
