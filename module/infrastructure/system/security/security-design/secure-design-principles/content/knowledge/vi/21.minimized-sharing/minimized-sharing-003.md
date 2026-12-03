# Giảm context truyền qua request

## 1. Một request chứa quá nhiều thông tin có thể mở quá nhiều quyền

Một nền tảng học tập có chức năng xuất bảng điểm. Khi giảng viên nhấn **Xuất báo cáo**, frontend gửi một request chứa gần như toàn bộ trạng thái phiên:

```json
{
  "courseId": "course-42",
  "format": "csv",
  "actorId": "teacher-7",
  "tenantId": "school-a",
  "roles": ["teacher", "report-operator"],
  "isApproved": true,
  "permissions": ["grades.view", "grades.export"],
  "accessToken": "ACCESS_TOKEN_PLACEHOLDER",
  "studentList": [
    {"id": "student-1", "fullName": "Ví dụ A", "grade": 8.5}
  ],
  "context": {
    "session": {"device": "web", "rememberedRole": "teacher"},
    "debug": {"impersonate": false},
    "trace": {"userEmail": "example@school.test"}
  }
}
```

API chuyển nguyên body cho queue, worker ghi body vào log để truy vết, rồi dùng các trường `tenantId`, `roles` và `permissions` trong message để quyết định quyền đọc CSDL.

Thiết kế này tạo nhiều rủi ro cùng lúc: **client tự khai quyền**, **token và dữ liệu học viên bị sao chép sang nhiều hệ thống**, **log có thể lưu thông tin nhạy cảm**, và **worker có thể tin context đã cũ hoặc bị thay đổi**. Một trường mới thêm vào frontend có thể vô tình trở thành đầu vào của code ở backend mà không qua review.

Trong trường hợp này, client thực chất chỉ cần nói:

```json
{
  "courseId": "course-42",
  "format": "csv"
}
```

Server phải xác minh danh tính, nạp lớp học và tenant từ nguồn có thẩm quyền, đánh giá quyền xuất báo cáo, rồi tạo một **job có phạm vi đã kiểm chứng**. Queue có thể chỉ cần `jobId` để worker nạp ngữ cảnh cần thiết đúng lúc thực thi.

Đây là tinh thần của **Minimized sharing – Giảm context truyền qua request**: **mỗi ranh giới chỉ chuyển những dữ liệu và năng lực cần thiết để bên nhận hoàn thành trách nhiệm đã được phê duyệt**, thay vì sao chép toàn bộ trạng thái, quyền, secret hoặc object nội bộ.

Bài thuộc module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`, gắn với mục tiêu vận dụng **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống**, xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước triển khai.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân loại **request context**, **security context**, **business context** và **observability context** theo nguồn tin cậy và mức nhạy cảm.
2. Quyết định trường nào phải đi qua request, trường nào được nạp lại từ server, trường nào không nên truyền.
3. Thiết kế DTO, API contract và message tối thiểu mà vẫn giữ đủ danh tính, quyền, tenant và thông tin audit cần thiết.
4. Giải thích rủi ro **context smuggling, overposting, confused deputy, dữ liệu stale và rò rỉ thông tin qua log/tracing**.
5. Thiết kế worker bất đồng bộ sử dụng **job reference có thẩm quyền** thay vì payload chứa toàn bộ trạng thái hoặc credential người dùng.
6. Viết positive/negative/fault tests chứng minh việc rút gọn context không làm mất bảo vệ, đồng thời giảm các đường lộ dữ liệu.

## 2. “Context” trong request gồm những gì?

Context là các thông tin giúp hệ thống hiểu và xử lý một yêu cầu. Trong bảo mật, không phải mọi context đều có cùng nguồn gốc hoặc thẩm quyền.

| Loại context | Ví dụ | Cần chú ý |
| --- | --- | --- |
| **Business request** | `courseId`, `format`, `pageSize` | Client được đề nghị hành động nhưng không tự cấp quyền |
| **Identity/authentication** | Session đã kiểm chứng, workload identity | Server phải xác minh nguồn và hiệu lực |
| **Authorization** | Actor, action, resource, quan hệ phân công, tenant | Không nhận role/permission tự khai làm bằng chứng |
| **Tenant scope** | Tenant của lớp hoặc principal đã xác minh | Không tin `tenantId` từ body chỉ vì có trường đó |
| **Delegation/capability** | Token cho đúng audience, phạm vi, thời hạn | Có thể là một năng lực nhạy cảm; cần giới hạn và xác minh |
| **Operational** | Correlation ID, trace ID, idempotency key | Không dùng metadata truy vết làm danh tính hoặc quyền |
| **Client environment** | Thiết bị, locale, version, IP qua proxy | Hữu ích cho UX/vận hành; không tự chứng minh identity |
| **Sensitive business data** | Điểm, email, danh sách học viên, hồ sơ | Chỉ truyền đúng dữ liệu thực sự cần |
| **Secrets** | Access token, signing key, DB password | Không sao chép sang mọi service/queue/log |

### Hai câu hỏi cần hỏi cho mỗi trường

1. **Bên nhận có thật sự cần dữ liệu này để hoàn thành đúng nhiệm vụ không?**
2. **Nếu trường bị sửa, ghi log, gửi nhầm, lưu lâu hoặc xuất hiện ở một service bị chiếm, hậu quả sẽ là gì?**

Ví dụ, một notification worker chỉ cần `templateId`, người nhận được xác định theo nguồn tin cậy và dữ liệu tối thiểu cho email. Nó không cần toàn bộ bảng điểm, JWT của người dùng hay quyền admin của hệ thống.

## 3. Giảm context không đồng nghĩa bỏ qua kiểm soát bảo mật

Nguyên tắc minimized sharing **không** có nghĩa “xóa hết thông tin người gọi để cho backend dễ xử lý”. Nếu không giữ đủ bằng chứng nhận diện, tài nguyên và phạm vi, hệ thống có thể rơi vào tình trạng **không thể kiểm tra quyền** rồi dùng credential service có đặc quyền cao để làm thay.

Ví dụ:

```text
Sai:
  API gửi {courseId} -> worker dùng DB admin đọc courseId tùy ý
  vì message không có thông tin quyền.

Đúng hướng:
  API xác thực actor + quyền trên course.
  Server tạo job record đáng tin gồm actor, tenant, resource,
  action, trạng thái, chính sách thời gian.
  Queue gửi {jobId}; worker xác minh job và quyền tại thời điểm phù hợp.
```

Điểm cốt lõi là **giảm việc truyền bừa bãi**, không giảm thông tin cần để ra quyết định đúng. Khi rút gọn message, phải xác định **nguồn có thẩm quyền để bên nhận lấy lại context cần thiết** và cách phát hiện context sai, cũ hoặc không tồn tại.

### Phép thử quyết định

Với mỗi field, chọn một trong bốn phương án:

| Quyết định | Khi nào dùng | Ví dụ |
| --- | --- | --- |
| **Truyền trực tiếp** | Bên nhận cần, không nhạy cảm quá mức, có validation | `courseId`, `format` |
| **Chuyển thành tham chiếu** | Bên nhận chỉ cần tìm object từ nguồn đáng tin | `jobId` thay cho toàn bộ hồ sơ học viên |
| **Nạp lại tại bên nhận** | Dữ liệu có nguồn thẩm quyền và có thể thay đổi | Phân công, quyền, trạng thái job |
| **Không truyền** | Không cần hoặc rủi ro vượt lợi ích | DB password, full access token, `isAdmin` tự khai, raw profile |

Chọn cách này theo **từng ranh giới**, không áp một quy tắc duy nhất cho mọi loại dữ liệu.

## 4. Tối thiểu hóa theo hop: cùng một request, nhu cầu khác nhau

Hãy xét chuỗi xuất báo cáo:

```mermaid
flowchart LR
    C["Browser: courseId + format"] --> A["Export API: authn + PEP"]
    A --> J[("Job store có thẩm quyền")]
    A --> Q[("Queue: jobId + eventId")]
    Q --> W["Export worker: identity riêng"]
    W --> J
    W --> P["Policy + quyền theo thời điểm"]
    W --> DB[("Grade DB: scoped reader")]
    W --> S[("Private report storage")]
    C --> D["Download API: PEP"]
    D --> J
    D --> S
```

### Contract dữ liệu cho từng cạnh

| Cạnh | Thông tin tối thiểu phù hợp | Không nên chuyển |
| --- | --- | --- |
| Browser → API | ID lớp được yêu cầu, format | Role/permissions tự khai, token trong body, danh sách điểm |
| Middleware authn → use case | Principal đã xác minh hoặc reference tới auth context server | Raw password, cookie dump, toàn bộ JWT tùy tiện |
| Use case → PDP | Subject, action, resource, context có nguồn thẩm quyền | Cả HTTP request, header, cookie hoặc session object |
| API → job store | Actor, scope, action, job state, expiry/phiên bản theo hợp đồng | Toàn bộ profile hay credential của actor |
| API → queue | `jobId`, `eventId` nếu cần idempotency/correlation | Secret, full grade rows, raw token và cờ `approved` |
| Worker → scoped grade reader | Resource/scope lấy từ job được xác minh | SQL tùy ý hoặc role admin của người dùng |
| Worker → storage | Bytes report và object key đã cấp | Quyền thay bucket policy hoặc secret quản trị |
| Client → Download API | ID report hoặc job, credential theo cơ chế đăng nhập | Kết luận rằng chỉ có ID là đủ quyền |

**Chú ý:** một `jobId` được thiết kế là *reference*, không tự là *capability*. Nếu bên nhận chỉ dựa vào việc biết ID mà cấp quyền, rủi ro IDOR/BOLA vẫn tồn tại.

## 5. Vì sao “truyền luôn toàn bộ context” nguy hiểm?

### 5.1. Mở rộng bề mặt đọc dữ liệu

Mỗi service, queue, log, trace, dead-letter queue và hệ thống giám sát nhận full context đều trở thành một nơi có thể nhìn thấy dữ liệu nhạy cảm. Việc chia sẻ thêm tạo ra thêm đường rò rỉ và tăng số người/hệ thống cần được kiểm soát.

### 5.2. Lẫn lộn nguồn thẩm quyền

Một trường `role: "admin"` ban đầu do client tự khai có thể được API đóng gói vào message “nội bộ”. Worker về sau khó phân biệt nó là **tuyên bố chưa xác minh** hay **quyết định có thẩm quyền**.

### 5.3. Phân tán và kéo dài vòng đời secret

Sao chép JWT, cookie hoặc access token vào queue/log khiến credential sống thêm ngoài vòng đời request. Khả năng truy cập queue/log có thể trở thành khả năng mạo danh người dùng nếu token còn hiệu lực.

### 5.4. Khó thu hồi hoặc cập nhật ngữ cảnh

Message giữ bản sao của role, membership và trạng thái tại thời điểm tạo. Khi quyền thay đổi, các bản sao có thể không được cập nhật, dẫn tới **stale authorization**.

### 5.5. Tăng khả năng lỗi khi phát triển

Một thay đổi “thêm trường cho tiện debug” có thể vô tình trở thành trường được xử lý bởi service khác, thậm chí được lưu vĩnh viễn vào data warehouse hoặc audit pipeline ngoài mục đích ban đầu.

### 5.6. Tăng chi phí và cơ hội DoS

Context lớn làm tăng bytes trên mạng, chi phí lưu trữ, parse, serialization, queue backlog và khả năng từ chối dịch vụ khi client gửi object/array quá sâu hoặc quá lớn.

## 6. Ranh giới tin cậy: nguồn gốc quan trọng hơn vị trí hiện tại

Đừng kết luận một trường đáng tin chỉ vì nó đang nằm trong payload do API nội bộ gửi.

```text
Browser tự khai tenantId=school-b
       ↓
Gateway xác minh session user A
       ↓
API copy tenantId vào queue
       ↓
Worker tin message vì “queue nội bộ”
       ↓
Worker đọc dữ liệu school-b bằng quyền DB rộng
```

Đây là một dạng **trust laundering**: dữ liệu ban đầu không có thẩm quyền được chuyển tiếp qua những thành phần có vẻ đáng tin rồi được dùng để ra quyết định quyền.

### Phân biệt ba trường

- **Requested resource:** `courseId` do client đề nghị. Nó cần được kiểm tra.
- **Verified resource scope:** course đã được server tra cứu, gắn tenant và quan hệ được xác minh.
- **Authorization decision:** kết quả actor có được thực hiện action trên resource ở thời điểm phù hợp hay không.

Ba thứ có liên hệ nhưng không thể thay thế nhau. Một `courseId` hợp lệ không chứng minh quyền, một course đã xác minh tenant không chứng minh actor được xuất, và một quyết định `ALLOW` lúc `t1` không tự cấp quyền vô hạn tại `t2`.

## 7. Thiết kế request DTO nhỏ theo từng use case

Phản ví dụ dùng DTO tổng quát:

```ts
// PHẢN VÍ DỤ: nhiều trường do client tự chọn.
type GenericRequest = {
  action: string;
  userId: string;
  tenantId: string;
  role: string;
  permissions: string[];
  resource: Record<string, unknown>;
  context: Record<string, unknown>;
  force?: boolean;
};
```

DTO này mở ra một giao diện khó review: caller có thể chọn action, principal, quyền và flags; service phải tự hiểu một object context bất kỳ.

### DTO chuyên biệt

```ts
// Request dành riêng cho một thao tác.
type CreateGradeExportBody = Readonly<{
  courseId: string;
  format: "csv";
}>;

type UpdateDisplayNameBody = Readonly<{
  displayName: string;
}>;

type PublishGradeBody = Readonly<{
  gradeId: string;
  expectedVersion: number;
}>;
```

**Mỗi DTO chỉ gồm các field caller thực sự được phép yêu cầu.** Những giá trị do server quyết định như `actorId`, `tenantId`, `approvalState`, `isAdmin`, `publishedBy` không nên tự động nhận từ request body.

### Kiểm tra runtime

```ts
const CreateExportBodySchema = z.object({
  courseId: z.string().min(1).max(128),
  format: z.literal("csv")
}).strict();
```

Đây là pseudocode sử dụng thư viện schema tương tự Zod. `.strict()` giúp từ chối trường ngoài hợp đồng trong ví dụ, nhưng **không tự xác thực danh tính, quyền xuất điểm hay tenant**. Tầng HTTP còn cần giới hạn kích thước body, số lượng request và xử lý lỗi parser.

## 8. “Least information” bổ sung cho “least privilege”

**Least privilege** giới hạn hành động mà một principal có thể thực hiện. **Minimized sharing** giới hạn dữ liệu và context mà mỗi thành phần nhận, nhìn thấy hoặc truyền tiếp.

| Ví dụ | Least privilege | Minimized sharing |
| --- | --- | --- |
| Notification worker | Chỉ gọi dịch vụ gửi thông báo | Chỉ nhận recipient/template và dữ liệu cần tạo nội dung |
| Parser worker | Không sửa bảng điểm | Chỉ nhận reference tới input job, không toàn bộ hồ sơ học viên |
| Export worker | DB role chỉ đọc cần thiết | Không mang JWT của giảng viên trong queue |
| API gateway | Không có quyền ghi DB điểm | Không sao chép raw token/cookie vào tracing |
| Download service | Không công khai bucket | Chỉ trả report theo scope, không toàn bộ metadata nội bộ |
| Logging pipeline | Chỉ truy cập nơi lưu log | Chỉ nhận metadata quan sát được allowlist |

Một service có quyền **đọc** một cơ sở dữ liệu vẫn không nhất thiết cần **nhận sẵn** mọi dữ liệu từ API khác. Ngược lại, chỉ chuyển một field không tự hạn chế quyền nếu principal có credential toàn quyền tại runtime.

Hai nguyên tắc phải đi cùng nhau và được kiểm chứng độc lập.

## 9. Không chuyển toàn bộ token hoặc session qua mọi service

Một thiết kế tiện tay là đưa bearer token của người dùng từ API gateway qua các service, queue và worker, dù nhiều nơi không cần sử dụng.

### Các rủi ro

- Service downstream vô tình ghi token vào log hoặc error trace.
- Token dành cho audience này bị dùng ở audience khác nếu verifier cấu hình sai.
- Worker giữ token khi job được xử lý sau lúc người dùng đã đăng xuất.
- Bên được truy cập log/queue có thể dùng lại bearer token nếu còn hiệu lực.
- Mỗi service phải xử lý secret và token lifecycle phức tạp không cần thiết.

### Cách tiếp cận theo nhu cầu

1. **Gateway/API xác thực** credential tại trust boundary phù hợp.
2. **Service downstream** sử dụng workload identity của chính nó để giao tiếp.
3. Nếu hành động cần chạy *on behalf of* người dùng, chuyển **ủy quyền có mục đích**, ví dụ token exchange/delegated token với scope và audience phù hợp hoặc job/capability server quản lý.
4. Mỗi bên nhận xác minh bằng chứng theo hợp đồng; không tin header như `X-User-Id` do client có thể tự tạo.
5. Không đưa token cần giữ bí mật vào queue, URL, exception hoặc log ngoài nhu cầu đã phê duyệt.

### Scope và audience

```text
Token đăng nhập:
  audience = learning-api
  permissions = request theo session đã xác thực

Ủy quyền cho export job:
  audience = export-worker hoặc service nhận cụ thể
  action = grades.export
  resource = course-42 của school-a
  thời hạn = giới hạn theo job

KHÔNG SUY RA:
  token của learning-api dùng được ở grading-admin-api
  export-worker được sửa điểm hoặc đọc mọi tenant
```

Không phải hệ thống nào cũng cần token exchange. Với nhiều job, **một job record đáng tin + workload identity riêng + authorization tại nơi thực thi** sẽ dễ quản lý hơn việc chuyển bearer token người dùng đi xa.

## 10. Tối thiểu hóa identity context nhưng không mất khả năng quy trách nhiệm

“Không chuyển toàn bộ profile” không đồng nghĩa “không còn biết ai khởi tạo yêu cầu”.

Một thao tác nhạy cảm có thể cần:

- ID chủ thể được xác thực.
- Action nghiệp vụ đã được xác định ở server.
- Tenant/resource scope.
- Job ID, thời điểm yêu cầu và trạng thái có liên quan.
- Dấu vết audit cần thiết theo chính sách.

Không nhất thiết cần:

- Email, số điện thoại, địa chỉ hoặc ảnh của người dùng.
- Mọi role ở mọi tenant.
- Toàn bộ danh sách lớp từng tham gia.
- Raw cookie, JWT, authorization header hoặc secret.
- Mọi metadata thiết bị/trình duyệt.

### Bảng hỏi cho audit

| Câu hỏi audit | Dữ liệu vừa đủ |
| --- | --- |
| Ai khởi tạo? | Principal ID đã xác minh hoặc reference theo mô hình audit |
| Thực hiện action gì? | Action code chuẩn hóa |
| Trên tài nguyên nào? | Resource ID/scope được xác minh |
| Khi nào? | Timestamp đáng tin |
| Kết quả? | Allowed/denied/failed, status code chuẩn hóa |
| Liên hệ các bước? | Correlation ID được quản lý an toàn |
| Có cần raw token/profile? | Thông thường **không**; chỉ giữ nếu có yêu cầu rất cụ thể, đã đánh giá rủi ro |

Audit log cần được bảo vệ bằng quyền truy cập, lưu giữ và quy trình kiểm soát phù hợp. **Giảm context** không phải xóa sạch bằng chứng phục vụ điều tra sự cố.

## 11. Headers, proxy và context truyền qua gateway

Nhiều hệ thống truyền context bằng header:

```http
X-User-Id: teacher-7
X-Tenant-Id: school-a
X-Is-Admin: true
X-Role-List: teacher,operator
X-Trace-Context: ...
```

Các header như vậy **không tự là bằng chứng đáng tin**. Client có thể gửi các header tùy ý nếu gateway không kiểm soát. Backend có thể bị gọi trực tiếp hoặc request đi qua một proxy khác.

### Hợp đồng gateway → backend

- Gateway xóa hoặc ghi đè các header danh tính/ngữ cảnh nhạy cảm do client tự khai.
- Backend chỉ nhận danh tính từ **kênh hoặc bằng chứng có nguồn tin cậy**, theo kiến trúc đã phê duyệt.
- Không có đường bypass tới backend mà ở đó header không được bảo vệ vẫn được coi là danh tính.
- Header chuyển tiếp chỉ chứa **thuộc tính thật sự cần**; không mang toàn bộ user profile hoặc permissions một cách cơ học.
- Mỗi backend vẫn kiểm tra action/resource nếu gateway chưa được ủy quyền quyết định nghiệp vụ tương ứng.
- Có giới hạn kích thước, schema và kiểm soát provenance cho header nội bộ.

### Ví dụ tốt hơn

```text
Client -> Gateway:
  Authorization credential + courseId + format

Gateway -> API:
  identity proof được kiểm chứng theo kênh tin cậy
  request body đã giới hạn/sàng lọc

API -> PDP:
  subjectId + action=grades.export + verified course resource
```

Đường đi này không cần chuyển `allRoles`, `passwordHash` hoặc `rawBearerToken` xuyên mọi service.

## 12. Context qua async queue: truyền tham chiếu thay cho snapshot lớn

Khi API tạo export job, một message đầy đủ có thể chứa toàn bộ bảng điểm, email người yêu cầu, role, token và cấu hình lọc. Đây là **đường sao chép dữ liệu nhạy cảm** sang message broker, retry store và dead-letter queue.

### Phản ví dụ

```json
{
  "jobId": "job-987",
  "actor": {
    "id": "teacher-7",
    "roles": ["teacher", "admin"],
    "token": "BEARER_TOKEN_PLACEHOLDER"
  },
  "tenantId": "school-a",
  "courseId": "course-42",
  "approved": true,
  "rows": [
    {"studentId": "s-1", "name": "Ví dụ A", "score": 8.5}
  ],
  "storageSecret": "SECRET_PLACEHOLDER"
}
```

### Thiết kế reference-based

```json
{
  "jobId": "job-987",
  "eventId": "event-001"
}
```

Job store (quyền truy cập giới hạn) giữ dữ liệu thật sự cần để điều phối:

```text
jobId
requestedBy (principal ID đã xác minh)
action = grades.export
tenantId + courseId (từ nguồn có thẩm quyền)
format = csv (đầu vào đã validate)
state = QUEUED / RUNNING / CANCELLED / DONE
createdAt / expiresAt hoặc chính sách TTL tương ứng
authorization policy/version/reference nếu hệ thống cần
```

Worker nạp job từ nguồn tin cậy, kiểm tra identity của chính mình, xác minh phạm vi và điều kiện quyền theo hợp đồng tại thời điểm chạy, rồi truy vấn đúng dữ liệu cần cho báo cáo.

**Đánh đổi:** cách này tạo phụ thuộc vào job store và có thể tăng lượt truy vấn. Cần bảo đảm độ sẵn sàng, idempotency, transaction tạo job/phát event, retry và fail-secure. Không được dùng dữ liệu ít hơn làm lý do bỏ kiểm tra khi job store lỗi.

## 13. Job ID là reference, không tự là capability

Một ID khó đoán không tự bảo đảm quyền. Nếu worker hoặc API download chấp nhận bất kỳ `jobId` và trả dữ liệu:

```http
GET /api/reports/job-987/download
```

thì người biết hoặc lấy được ID có thể vượt phạm vi nếu thiếu authorization. Đây là vấn đề **object-level authorization**, không được giải quyết chỉ bằng việc làm ID dài hơn.

### Yêu cầu với reference

1. `jobId` tham chiếu tới record có nguồn tin cậy và scope xác định.
2. API tải xác thực caller và kiểm tra quyền trên report/job theo chính sách.
3. Worker đối chiếu job với tenant/resource và loại tác vụ, không nhận scope tự khai từ queue.
4. Trạng thái/hạn dùng của job được kiểm tra; không xử lý job hủy hoặc hết hạn trái hợp đồng.
5. Token/capability nếu có phải mang quyền **được cấp có chủ đích**, với audience/scope/thời hạn, không chỉ là một chuỗi ID.

Một pre-signed URL có thể là capability cho phép truy cập trong thời hạn được ký. Hệ thống phải xét khả năng chia sẻ URL, thu hồi và độ dài TTL; không coi nó tương đương quyền đăng nhập hiện hành.

## 14. Bảo vệ tính toàn vẹn và nguồn của context được tạo ở server

Ngay cả khi request DTO nhỏ, API vẫn có thể bị dụ sử dụng thông tin không đúng nguồn:

```text
Client: courseId=course-B, tenantId=school-B
Actor: giáo viên của school-A
Policy: grades.export với course-B
```

Nếu `tenantId` của actor bị lấy từ body, policy có thể đánh giá nhầm. Server phải:

- Xác minh actor từ session/token/workload identity.
- Nếu actor thuộc nhiều tenant, xác minh membership và context tenant được chọn.
- Nạp resource theo phạm vi có thẩm quyền rồi kiểm tra đúng quan hệ.
- Xác định action từ use case, không nhận cờ `isAdmin`, `force` hoặc action yếu hơn từ client.
- Không chuyển quyết định `ALLOW` cũ thành boolean không có scope cho mọi đường truy cập.

### Tối thiểu hóa và provenance phải đi cùng nhau

```text
{ courseId } từ client        -> requested resource
{ actorId } từ authn server   -> verified identity
{ tenantId, courseId } từ DB  -> authoritative resource scope
{ decision } từ PDP           -> policy result, có bối cảnh
```

Bốn nguồn có thể xuất hiện trong một use case nhưng không nên gộp thành một object `context: any` để rồi bên nhận khó biết trường nào có thẩm quyền.

## 15. Thiết kế context object theo nhu cầu và khả năng

Một abstraction `RequestContext` chứa mọi thứ là anti-pattern phổ biến:

```ts
// PHẢN VÍ DỤ.
interface RequestContext {
  rawHeaders: Record<string, string>;
  cookies: Record<string, string>;
  accessToken: string;
  user: FullUserProfile;
  allTenantRoles: Record<string, string[]>;
  dbAdmin: AdminDatabaseClient;
  secrets: Record<string, string>;
  logger: Logger;
  trace: Record<string, unknown>;
}
```

Bất kỳ helper nào chỉ cần `traceId` lại có thể nhìn toàn bộ user profile, token và DB admin. Điều này làm tăng khả năng sử dụng sai, log sai và phụ thuộc chéo.

### Context nhỏ, chuyên biệt

```ts
type CorrelationContext = Readonly<{
  correlationId: string;
}>;

type VerifiedActorContext = Readonly<{
  actorId: string;
  activeTenantId: string;
}>;

type ExportRequest = Readonly<{
  courseId: string;
  format: "csv";
}>;

type ExportJobRef = Readonly<{
  jobId: string;
  eventId: string;
}>;
```

**Đừng coi TypeScript type là bảo vệ runtime:** caller vẫn có thể giả object hoặc cast. Các kiểu chỉ giúp xác định hợp đồng, còn xác thực, giới hạn danh tính, quyền DB/IAM và nguồn thẩm quyền phải được thực thi thực tế.

### Không biến một “siêu context” thành service locator

Nếu mọi hàm nhận `ctx` có quyền truy cập vào mọi repository, secret và service, nguyên tắc module hóa và đặc quyền tối thiểu trở nên khó thực thi. Hãy truyền **những dependency thật sự được cần**, bằng interface hẹp, đồng thời giới hạn quyền hiệu lực của workload.

## 16. Context và quyền theo thời gian: tránh stale snapshot

Một quyết định `ALLOW` có thể đúng tại `t1` nhưng không còn đúng tại `t2`:

```text
t1: Giảng viên được phân công course-42 -> API tạo job
t2: Phân công bị thu hồi hoặc lớp đổi trạng thái
t3: Worker xử lý job có trường "approved": true từ t1
t4: Báo cáo được phát hành hoặc tải xuống
```

Nếu worker xem `approved: true` là giấy phép không có thời hạn, context đã bị sử dụng ngoài điều kiện ban đầu.

### Các lựa chọn thiết kế

| Mô hình | Mô tả | Điều cần kiểm soát |
| --- | --- | --- |
| **Revalidate on use** | Worker hỏi lại quyền khi chạy | Tính sẵn sàng PDP, quyền tại thời điểm sử dụng |
| **Bounded delegation** | Job được cấp capability có scope/thời hạn | Cách cấp, revocation, audience và không mở rộng scope |
| **Snapshot semantics có chủ đích** | Một số job đã duyệt được phép hoàn tất | Định nghĩa rõ quyết định tại t1 còn hiệu lực tới đâu |
| **Conditional execution** | Kiểm tra version/state ở lúc commit | Không ghi nếu dữ liệu/điều kiện bị thay đổi |

Không có đáp án duy nhất cho mọi nghiệp vụ. Nhưng **không được để từng caller tự dùng cached context mà không có chính sách**. Nếu yêu cầu thu hồi ngay, token hoặc pre-signed URL còn hạn có thể không đáp ứng nếu không có biện pháp bổ sung.

### TOCTOU cần được nêu rõ

Giữa lúc API nạp course và lúc worker ghi tệp, quyền, trạng thái, owner và tenant có thể thay đổi. Chỉ giảm số trường trong request không sửa được **time-of-check to time-of-use**; thiết kế phải phối hợp kiểm tra quyền và thao tác cuối theo hợp đồng nhất quán.

## 17. Trace context không phải security context

Các hệ thống phân tán thường truyền trace ID, span ID, baggage hoặc correlation ID để nối log giữa các service. Đây là metadata quan sát, không phải giấy phép thực hiện nghiệp vụ.

```text
traceparent / correlationId:
  Dùng để liên kết request và sự kiện.

Không được suy ra:
  Cùng traceId nghĩa là cùng người dùng hoặc đã xác thực.
  Baggage "tenant=school-a" là tenant có thẩm quyền.
  Header "role=admin" trong trace là quyền hợp lệ.
```

### Rủi ro khi truyền toàn bộ baggage

- Chứa email, tên người dùng, token, địa chỉ, ID nhạy cảm hoặc request body.
- Tự động lan sang service/telemetry backend/đối tác mà người thiết kế không dự đoán.
- Kích thước, số lượng key hoặc giá trị lớn gây chi phí và áp lực tài nguyên.
- Một baggage key do client gửi bị dùng như dữ liệu nghiệp vụ tin cậy.

### Hướng thực hành

- Allowlist metadata tracing thật sự cần; giới hạn key/value size.
- Không đưa secret, raw credential và PII không cần thiết vào baggage.
- Xem các header tracing bên ngoài là **dữ liệu cần kiểm tra**, không phải identity.
- Tách audit identity có nguồn thẩm quyền khỏi correlation metadata.
- Kiểm tra cấu hình auto-instrumentation và mức ghi request/response.

**Cần giữ khả năng quan sát và điều tra sự cố**, nhưng không vì thế sao chép toàn bộ security context vào mọi span.

## 18. Logging: giảm context để giảm khả năng lộ dữ liệu

Một pattern nguy hiểm:

```ts
// PHẢN VÍ DỤ.
logger.info("export requested", {
  headers: req.headers,
  body: req.body,
  user: req.user,
  context: req.context
});
```

Đoạn này có thể ghi authorization header, cookie, dữ liệu cá nhân và claim quyền; log có thể được sao lưu, chuyển tới nhà cung cấp quan sát hoặc giữ lâu hơn session.

### Thay bằng event được thiết kế

```ts
logger.info("grade_export_requested", {
  correlationId,
  actorRef: actor.id,
  action: "grades.export",
  resourceRef: course.id,
  outcome: "ACCEPTED",
  jobId: job.id
});
```

Event này chỉ là ví dụ. Việc ghi `actorRef`, `resourceRef` cũng phải có cơ sở nhu cầu, quyền truy cập, thời hạn lưu giữ và xử lý theo chính sách dữ liệu. Không phải mọi log cần user ID hoặc tenant ID.

### Bảng bảo vệ observability

| Dữ liệu | Mức cần thiết thường gặp | Khuyến nghị |
| --- | --- | --- |
| Correlation ID | Cao cho chẩn đoán | Được chuẩn hóa/giới hạn; không làm quyền |
| Action và kết quả | Cao cho audit nhạy cảm | Ghi code chuẩn hóa |
| ID tài nguyên | Tùy sự kiện | Hạn chế và bảo vệ theo chính sách |
| Email/tên học viên | Thường không cần ở log kỹ thuật | Tránh, hoặc dùng reference có kiểm soát |
| Access token, cookie | Không nên log | Che/redact ở pipeline và nguồn phát |
| Full request/response | Rủi ro cao | Không mặc định bật; có quy trình debug giới hạn |
| Secret/DB password/signing key | Không cần | Không ghi vào log/traces |

Nên kết hợp **ngăn ghi từ nguồn**, kiểm soát serializer/log middleware và bộ lọc dự phòng. Chỉ redaction ở tầng cuối có thể bỏ sót đường xuất ngoài dự kiến.

## 19. URL, query string và lỗi trả về cũng là nơi chia sẻ context

Context có thể đi xa hơn nơi developer định truyền, đặc biệt khi dùng URL và error.

### Đừng đặt credential và dữ liệu nhạy cảm tùy tiện vào URL

```text
Không phù hợp:
  GET /download?access_token=...&studentEmail=...&allRoles=...

Hướng tốt hơn:
  GET /api/reports/{reportId}/download
  + cơ chế xác thực đã được bảo vệ
  + server kiểm tra quyền trên đúng report
```

URL có thể xuất hiện trong history, log reverse proxy, telemetry, bookmark, link được chia sẻ hoặc header `Referer` theo điều kiện trình duyệt/chính sách. Không nên đưa bearer token, session hoặc dữ liệu cá nhân không cần thiết vào query string.

**Ngoại lệ có kiểm soát:** pre-signed URL là một capability được thiết kế dùng trên URL. Nếu chọn phương án này, cần đặt scope đối tượng, action, TTL, điều kiện phân phối, bảo vệ log và quy tắc thu hồi phù hợp; không coi đó là URL bình thường có thể đăng công khai.

### Lỗi và exception

Phản ví dụ:

```ts
// PHẢN VÍ DỤ.
throw new Error("Export failed: " + JSON.stringify({
  body: requestBody,
  token: rawToken,
  fullUser: userRecord
}));
```

Một lỗi được gửi tới client, error tracker hoặc log có thể làm lộ cùng context nhạy cảm mà request đã cố tránh truyền đi.

Nên trả mã lỗi nghiệp vụ chuẩn hóa, ID correlation và thông tin vừa đủ cho client; chi tiết kỹ thuật cần được ghi có kiểm soát, không đính kèm raw token, secret hoặc nguyên payload.

## 20. Hệ thống có nhiều tenant: chia sẻ đúng scope, không chia sẻ toàn bộ tổ chức

Nền tảng học tập phục vụ nhiều trường. Một giảng viên có thể có quan hệ với một hoặc nhiều trường, nhưng mỗi request thường chỉ yêu cầu thao tác trên **một tài nguyên hoặc tập có scope**.

### Phản ví dụ

```ts
type EntireUserContext = {
  actorId: string;
  everyTenantMembership: TenantMembership[];
  everyRole: string[];
  everyCourseAssignment: CourseAssignment[];
  cachedPolicyDecisions: Record<string, boolean>;
};
```

Nếu context này được đưa vào mọi service, những nơi chỉ cần một job ID lại nhận cả lịch sử quyền và phân công nhiều trường. Một lỗi log, cache, serializer hoặc service compromise có thể làm lộ nhiều dữ liệu hơn.

### Scope tối thiểu cho một thao tác xuất lớp

```text
Actor: principal đã xác thực tại server
Action: grades.export
Resource: course-42
Tenant: trường chứa course-42, đã đối chiếu từ nguồn có thẩm quyền
Delegation: chỉ nếu chính sách cho phép, gắn action/resource/thời hạn
Job: ID đã tạo và trạng thái
```

**Không truyền cả danh sách quyền của mọi tenant để worker tự chọn.** API và PDP nên quyết định phạm vi được phép; worker nạp job có thẩm quyền và dùng identity cùng quyền truy cập dữ liệu tương ứng.

### Những đường chéo tenant cần rà soát

| Đường | Rủi ro do chia sẻ context quá rộng | Cách thu hẹp |
| --- | --- | --- |
| API tìm kiếm | Truyền `allTenantIds` và query không giới hạn | Scope theo actor, resource và tenant hợp lệ |
| Cache | Key chỉ có `courseId` hoặc `actorId` | Key/ủy quyền phù hợp dữ liệu; tránh cache quyết định sai scope |
| Export job | Message mang toàn bộ course list | Job ref tới scope đã xác minh |
| Notification | Gửi toàn bộ student profile | DTO người nhận + nội dung tối thiểu |
| Analytics | Copy raw hồ sơ vào event | Sự kiện có schema, purpose và dữ liệu được giảm |
| Backup/log | Lưu full request context | Không copy secret; kiểm soát truy cập/lưu giữ |

Một `tenantId` được giảm xuống một chuỗi đơn lẻ vẫn có thể bị **giả mạo**. Sự tối thiểu của schema không thay thế kiểm tra tenant theo nguồn đáng tin.

## 21. Confused deputy khi service có quyền cao nhận context do caller quyết định

**Confused deputy** xảy ra khi một thành phần có đặc quyền thực hiện yêu cầu trái quyền của người khởi tạo, do không phân biệt quyền của service và quyền được ủy quyền cho request.

Ví dụ:

1. `export-worker` dùng DB role đọc nhiều tenant để phục vụ mọi trường.
2. API tạo job chứa `tenantId` và `courseId` do caller gửi.
3. Queue chuyển message y nguyên; worker tin đây là job đã được phê duyệt.
4. Giảng viên school-A có thể yêu cầu xuất course thuộc school-B.

Ngay cả khi message chỉ còn ba field, vấn đề vẫn tồn tại nếu không có **nguồn job có thẩm quyền và kiểm tra quyền**. Minimized sharing chỉ phát huy tác dụng khi rút gọn context **đúng cách**, không phải khi loại bỏ bằng chứng nguồn.

### Ba lớp ngăn confused deputy

- **Ingress:** server xác thực actor, kiểm tra quyền trên resource và xác định tenant bằng dữ liệu tin cậy.
- **Handoff:** job store bảo vệ scope/action/nguồn của job; queue chuyển reference, không quyết định quyền.
- **Execution:** worker có identity riêng, xác minh job, trạng thái, thời hạn và quyền/ủy quyền theo chính sách; DB/storage có giới hạn quyền hiệu lực.

Một service được mTLS xác thực không tự có quyền thực hiện mọi action thay người dùng. **Service identity** và **authority của end-user/delegation** là hai khái niệm cần xem xét riêng.

## 22. Ví dụ TypeScript: API không sao chép security context vào job

Đoạn sau là **pseudocode có phong cách TypeScript và validation theo schema**. Các dependency là interface khái niệm; cần hiện thực và kiểm tra trong hệ thống thật.

```ts
type VerifiedPrincipal = Readonly<{
  id: string;
  tenantId: string;
}>;

type PolicyDecision = "ALLOW" | "DENY" | "UNAVAILABLE";

type Course = Readonly<{
  id: string;
  tenantId: string;
  state: "OPEN" | "ARCHIVED";
}>;

type ExportFormat = "csv";

type ExportDependencies = {
  courses: {
    findWithinTenant(
      tenantId: string,
      courseId: string
    ): Promise<Course | null>;
  };
  policy: {
    evaluate(input: {
      subjectId: string;
      action: "grades.export";
      resourceId: string;
      tenantId: string;
    }): Promise<PolicyDecision>;
  };
  jobs: {
    createAuthoritativeJob(input: {
      requestedBy: string;
      action: "grades.export";
      tenantId: string;
      courseId: string;
      format: ExportFormat;
    }): Promise<{ id: string }>;
  };
  events: {
    publishJobRef(input: {
      jobId: string;
      eventId: string;
    }): Promise<void>;
  };
  ids: {
    nextEventId(): string;
  };
};

async function requestGradeExport(
  actor: VerifiedPrincipal,
  body: unknown,
  deps: ExportDependencies
): Promise<{ status: number; jobId?: string }> {
  // Input schema được kiểm tra ở server, không nhận role/tenant/token.
  const parsed = CreateExportBodySchema.safeParse(body);
  if (!parsed.success) return { status: 400 };

  let course: Course | null;
  try {
    course = await deps.courses.findWithinTenant(
      actor.tenantId,
      parsed.data.courseId
    );
  } catch {
    return { status: 503 };
  }
  if (!course) return { status: 404 };

  let decision: PolicyDecision;
  try {
    decision = await deps.policy.evaluate({
      subjectId: actor.id,
      action: "grades.export",
      resourceId: course.id,
      tenantId: course.tenantId
    });
  } catch {
    return { status: 503 };
  }
  if (decision === "DENY") return { status: 403 };
  if (decision !== "ALLOW") return { status: 503 };

  // Nếu trạng thái lớp ảnh hưởng quyền, policy/use case phải kiểm tra.
  if (course.state !== "OPEN") return { status: 409 };

  // Hợp đồng thực cần transactional outbox/idempotency
  // để tránh job được tạo nhưng event không được publish.
  const job = await deps.jobs.createAuthoritativeJob({
    requestedBy: actor.id,
    action: "grades.export",
    tenantId: course.tenantId,
    courseId: course.id,
    format: parsed.data.format
  });
  await deps.events.publishJobRef({
    jobId: job.id,
    eventId: deps.ids.nextEventId()
  });

  return { status: 202, jobId: job.id };
}
```

### Những đặc điểm quan trọng

- Caller chỉ gửi `courseId` và `format`; **không có field role, approved hoặc accessToken** trong hợp đồng.
- `actor` phải đến từ middleware xác thực tin cậy, không phải request body.
- Tenant của course được nạp từ nguồn có thẩm quyền, không tin dữ liệu client.
- Action `grades.export` được xác định bởi use case.
- Job store nhận **phạm vi đã kiểm tra**, queue chỉ nhận `jobId` và `eventId`.
- `DENY` và `UNAVAILABLE` đều không tạo job.

### Những phần ví dụ chưa hoàn chỉnh

Hàm chưa xử lý exception từ `jobs.createAuthoritativeJob` và `publishJobRef`, race giữa kiểm tra–tạo job, quota, idempotency, dữ liệu đa membership, hay chính sách thu hồi. Trong production, nên thiết kế giao dịch tạo job và phát event (chẳng hạn transactional outbox khi phù hợp), xử lý lỗi an toàn, giới hạn tần suất và kiểm soát quyền runtime.

**TypeScript type không phải bằng chứng danh tính hoặc phân quyền.** Một caller nội bộ có thể tạo object có cùng shape; hệ thống phải kiểm soát nguồn và đường gọi thực sự.

## 23. Worker chỉ nhận job reference nhưng vẫn thực thi đầy đủ quyền

```ts
// Pseudocode: các dependency và giao dịch cần được hiện thực.
type JobRefMessage = Readonly<{
  jobId: string;
  eventId: string;
}>;

type JobRecord = Readonly<{
  id: string;
  requestedBy: string;
  action: "grades.export";
  tenantId: string;
  courseId: string;
  state: "QUEUED" | "RUNNING" | "DONE" | "CANCELLED";
  expiresAtMs: number;
}>;

async function processExportMessage(
  message: JobRefMessage,
  worker: TrustedWorkloadIdentity,
  deps: WorkerDependencies,
  nowMs: number
): Promise<"PROCESSED" | "REJECTED" | "DEFERRED"> {
  // Authn/queue permission phải bảo vệ đường nhận message.
  if (!(await deps.workloadPolicy.mayExport(worker))) {
    return "REJECTED";
  }

  let job: JobRecord | null;
  try {
    job = await deps.jobs.findAuthoritative(message.jobId);
  } catch {
    return "DEFERRED";
  }
  if (!job || job.action !== "grades.export" ||
      job.state !== "QUEUED" || nowMs >= job.expiresAtMs) {
    return "REJECTED";
  }

  let decision: PolicyDecision;
  try {
    decision = await deps.policy.evaluate({
      subjectId: job.requestedBy,
      action: "grades.export",
      resourceId: job.courseId,
      tenantId: job.tenantId
    });
  } catch {
    return "DEFERRED";
  }
  if (decision === "DENY") return "REJECTED";
  if (decision !== "ALLOW") return "DEFERRED";

  // Claim phải atomic/idempotent; tránh xử lý trùng.
  const claimed = await deps.jobs.claimIfQueued(
    job.id,
    message.eventId
  );
  if (!claimed) return "REJECTED";

  // Scoped reader và private writer vẫn có quyền hạ tầng tối thiểu.
  await deps.exporter.writePrivateReport({
    jobId: job.id,
    tenantId: job.tenantId,
    courseId: job.courseId
  });
  return "PROCESSED";
}
```

Worker **không** dựa vào `tenantId`, `role`, `approved` hoặc bearer token từ message. Nó lấy ngữ cảnh từ job store đã kiểm soát và policy. Nhưng code còn cần hoàn thiện **xử lý trạng thái sau lỗi, idempotency phát report, chống TOCTOU/thu hồi và quyền hiệu lực**.

Nếu nghiệp vụ cho phép job đã được phê duyệt tại thời điểm tạo tiếp tục hoàn tất sau thu hồi, cần định nghĩa bounded delegation rõ thay vì máy móc revalidate end-user; lựa chọn phải do policy owner quyết định, không do worker tự đặt mặc định.

## 24. Nguyên tắc với dữ liệu ở storage, cache và response

Context có thể được chia sẻ ngầm qua cơ sở dữ liệu, cache, object storage và serializer, không chỉ qua HTTP hay queue.

### Cache key và authorization context

Một cache như `cache["grades:" + courseId]` có thể trả dữ liệu sai nếu scope, tenant, trạng thái công bố hoặc người xem không được phản ánh đúng theo policy. Nhưng **không nên sửa bằng cách đưa mọi claim và token vào cache key**.

Hãy thiết kế:

- Dữ liệu cache theo đúng phân loại public/private, scope và điều kiện hợp lệ.
- Cache key chứa **những thành phần cần cho tính đúng**, không raw bearer token.
- TTL/invalidation phù hợp khi quan hệ hoặc policy thay đổi.
- Tách dữ liệu nhiều tenant, tránh dùng cùng key cho những kết quả khác phạm vi.
- Cache của response riêng tư không cho phép một người dùng nhìn kết quả của người khác.

### Response minimization

Thay vì trả toàn bộ entity:

```ts
// PHẢN VÍ DỤ.
return res.json(studentDbRow);
```

hãy dùng projection có các trường đã được phép:

```ts
return res.json({
  id: student.id,
  displayName: student.displayName,
  publishedGrade: visibleGrade
});
```

Response phải đi sau **kiểm tra quyền trên đối tượng**. DTO nhỏ không khiến một bản ghi không được phép trở thành bản ghi được phép. Một response riêng tư nên có chính sách cache phù hợp với kiến trúc và mức nhạy cảm.

### Bảo vệ storage

Không đặt full JWT, email hoặc thông tin cá nhân vào tên object/bucket key nếu không cần. Object key có thể xuất hiện ở URL, logs và metadata. Dùng ID/phạm vi được quản lý; storage policy và download PEP tiếp tục hạn chế quyền.

## 25. Kiểm soát context ở webhook và tích hợp đối tác

Một webhook từ đối tác là một boundary **bên ngoài → hệ thống**. Dù đối tác có chữ ký hợp lệ, payload không tự có quyền sửa dữ liệu.

### Payload tối thiểu có thể đủ

```json
{
  "jobId": "grading-job-12",
  "eventId": "partner-event-77",
  "resultRef": "result-55"
}
```

Bên nhận kiểm tra nguồn/đối tác theo khóa hoặc bằng chứng tương ứng, chống replay, nạp job từ nguồn có thẩm quyền và xác minh `resultRef` được gắn với job/đối tác/tenant. Có thể cần truyền chính kết quả trong webhook nếu giao thức và yêu cầu nghiệp vụ đòi hỏi; **không phải lúc nào reference cũng tốt hơn**.

### Những context không nên tin

- `tenantId` hoặc `userRole` do đối tác tự khai như giấy phép.
- `isApproved: true` chưa qua workflow nghiệp vụ.
- Scope vượt job hoặc đối tác đã được giao.
- Mã truy cập quản trị chung để “cho tích hợp dễ dùng”.
- Full student profile trong mỗi event chỉ để đối chiếu job.

**Chữ ký HMAC có thể xác minh nguồn và tính toàn vẹn theo giao thức**, không chứng minh một đối tác được cập nhật bất kỳ học viên, lớp hay trường nào. Cần kết hợp identity, job authorization và quyền ghi hẹp.

## 26. Test plan: xác minh chia sẻ ít hơn nhưng không thiếu thẩm quyền

### Ma trận ca thử

| ID | Tình huống | Kỳ vọng | Bằng chứng |
| --- | --- | --- | --- |
| MS-01 | Giảng viên hợp lệ tạo export cho lớp được phân công | Cho phép; tạo job có scope đúng | Job record và kết quả |
| MS-02 | Client bỏ trường role/tenant khỏi body | Vẫn hoạt động nếu identity và resource hợp lệ | Không phụ thuộc claim client |
| MS-03 | Client thêm `isAdmin=true`/`permissions` | Bị từ chối hoặc không có tác dụng theo schema | Không thêm quyền/job ngoài scope |
| MS-04 | Giảng viên school-A gửi `courseId` thật của school-B | Không xuất dữ liệu B | Fixture hai tenant |
| MS-05 | Student gọi export trực tiếp không qua UI | Không có job trái quyền | DB/queue before–after |
| MS-06 | API tạo job nhưng queue chỉ nhận `jobId` | Message không chứa token/profile/grade rows | Event schema/capture |
| MS-07 | Worker nhận message có field `tenantId=school-b` giả | Không lấy scope từ field đó | Job lookup và report state |
| MS-08 | Queue message chứa raw token | Bị từ chối bởi schema hoặc không được dùng/lưu | Inspect payload và log |
| MS-09 | Message `jobId` không tồn tại | Không tạo report | Job/report store |
| MS-10 | Message trùng hoặc phát lại | Không lặp xuất trái quy tắc | Idempotency state |
| MS-11 | Job bị hủy/hết hạn | Không xử lý trái hợp đồng | State/expiry check |
| MS-12 | User mất quyền lúc job đang chờ | Theo chính sách thu hồi được định nghĩa | Quyền và kết quả tại t2 |
| MS-13 | PDP hoặc job store lỗi | Không fallback sang scope tự khai | Fault injection |
| MS-14 | Người khác biết `jobId` rồi tải | Không tải được khi thiếu quyền | API download |
| MS-15 | Gửi `X-User-Id`/`X-Tenant-Id` giả | Không thay principal/tenant | Gateway/backend tests |
| MS-16 | Baggage/trace header chứa token/email giả | Không log hoặc tin như authority | Trace/log inspection |
| MS-17 | Middleware lỗi và log request | Không ghi raw cookie/authorization body | Log redaction tests |
| MS-18 | Cache được đọc từ tenant khác | Không nhận dữ liệu khác scope | Cache fixture theo tenant |
| MS-19 | Thêm field secret mới vào entity | DTO không tự xuất field đó | Response serialization test |
| MS-20 | Một request chứa context rất lớn | Có giới hạn kích thước/độ sâu/tài nguyên | Bounded input test |
| MS-21 | Worker identity cố ghi điểm | Bị chặn theo quyền DB/IAM | Runtime identity test |
| MS-22 | CSDL/storage chậm và retry nhiều lần | Không tạo retry storm hoặc public fallback | Fault/resource test |

### Chất lượng test

Để đánh giá đúng:

1. Có positive baseline cho request/identity/resource hợp lệ.
2. Dùng `courseId` có thật thuộc tenant khác; không kết luận từ một ID không tồn tại.
3. Kiểm tra **payload trên queue** và cả log/traces, không chỉ response HTTP.
4. Với worker bất đồng bộ, xác minh consumer đã xử lý hoặc từ chối trước khi kết luận.
5. So trạng thái DB, job, queue và storage **trước–sau** request bị từ chối.
6. Chạy IAM/DB permission test bằng workload identity thực hoặc tương đương, không dùng admin làm đại diện.
7. Ghi phạm vi môi trường, build, policy version và những phần chưa kiểm chứng.

## 27. Ví dụ Jest/Vitest: kiểm tra cả quyền lẫn dữ liệu đã truyền

Các helper sau là **pseudocode** và phải được triển khai trong ứng dụng thực. Ví dụ không truy cập credential hoặc dữ liệu cá nhân thật.

```ts
describe("Giảm context truyền qua request", () => {
  let fx: TestFixture;

  beforeEach(async () => {
    fx = await createFixture({
      tenants: ["school-a", "school-b"],
      captureQueueMessages: true,
      captureSanitizedLogs: true
    });
  });

  afterEach(async () => {
    await fx.cleanup();
  });

  it("chỉ gửi job reference và không sao chép token", async () => {
    const res = await fx.as(fx.teacherA).postExport({
      courseId: fx.courseA.id,
      format: "csv"
    });

    expect(res.status).toBe(202);
    const event = await fx.events.forJob(res.body.jobId);
    expect(Object.keys(event).sort()).toEqual(["eventId", "jobId"]);
    expect(JSON.stringify(event)).not.toContain(fx.fakeAccessToken);
    expect(JSON.stringify(event)).not.toContain(fx.studentA.email);
  });

  it("role và tenant từ client không cấp quyền", async () => {
    const jobsBefore = await fx.jobs.count();
    const res = await fx.as(fx.studentA).postExport({
      courseId: fx.courseB.id,
      format: "csv",
      tenantId: fx.tenantB.id,
      isAdmin: true,
      roles: ["tenant-admin"]
    });

    expect([400, 403, 404]).toContain(res.status);
    expect(await fx.jobs.count()).toBe(jobsBefore);
  });

  it("job store lỗi không khiến worker tin scope từ queue", async () => {
    await fx.jobStore.simulateUnavailable();
    const before = await fx.reports.count();

    await fx.queue.publishAsTestProducer({
      jobId: fx.jobA.id,
      eventId: "test-event",
      tenantId: fx.tenantB.id,
      approved: true
    });
    await fx.workers.waitForHandlingOrDeferral();

    expect(await fx.reports.count()).toBe(before);
  });

  it("không ghi raw request authorization vào log", async () => {
    await fx.as(fx.teacherA).postExport({
      courseId: fx.courseA.id,
      format: "csv"
    });
    const logs = await fx.logs.forCurrentRequest();

    expect(JSON.stringify(logs)).not.toContain(fx.fakeAccessToken);
    expect(JSON.stringify(logs)).not.toContain("Authorization:");
  });
});
```

### Phạm vi kết luận

Test ví dụ thứ nhất chứng minh **schema event đúng trong fixture**, không tự khẳng định tất cả nơi lưu dữ liệu đều đã ngừng sao chép token. Cần kiểm tra retry, dead-letter queue, logs, traces, message archive và những tuyến phát event khác.

Test thứ ba không nên PASS chỉ vì worker không chạy; phải có bằng chứng worker đã gặp job store không khả dụng và chọn defer/reject đúng chính sách. Test log phải thu thập đúng các đường ghi thực tế, không chỉ một logger mock.

## 28. Fault injection: tối thiểu hóa vẫn giữ fail-secure

Một phụ thuộc bị lỗi có thể khiến developer “tạm thời mang lại full context để worker tiếp tục chạy” hoặc “tin thông tin client nếu không truy vấn được DB”. Những fallback này có thể phá vỡ thiết kế.

| Lỗi có kiểm soát | Fallback nguy hiểm | Kỳ vọng |
| --- | --- | --- |
| PDP không khả dụng | Tin `permissions` trong body | Không tạo job hoặc dữ liệu nhạy cảm |
| Job store không khả dụng | Tin `tenantId` trong message | Worker defer/reject, không đọc ngoài scope |
| Identity provider không phản hồi | Dùng `X-User-Id` tự khai | Không tạo principal có quyền |
| Token/capability hết hạn | Dùng token cũ trong queue | Không vượt chính sách hiệu lực |
| CSDL tenant lookup lỗi | Bỏ `WHERE tenant_id` để retry | Không mở rộng phạm vi truy vấn |
| Private storage lỗi | Gửi full báo cáo qua response/log | Không xuất dữ liệu ra đường không được phép |
| Trace backend lỗi | Dump raw request vào error | Không ghi secret hoặc full context dự phòng |
| Queue nghẽn | Đính kèm full dữ liệu để “tiết kiệm query” | Giữ schema và backpressure có giới hạn |
| Job bị xử lý lặp | Phát nhiều URL/tệp trái ý định | Idempotency phù hợp |

**Thiết kế fail-secure không nhất thiết có cùng HTTP status cho mọi lỗi.** Điều bắt buộc là thiếu bằng chứng quyền hoặc mất nguồn context có thẩm quyền **không làm tăng quyền** và không tạo side effect nhạy cảm.

## 29. Case study: rút gọn context của hệ thống xuất điểm đa tenant

### 29.1. Kiến trúc ban đầu

Một hệ thống cung cấp API xuất báo cáo CSV cho các trường. Có `web-api`, `export-queue`, `report-worker`, `grade-db` và kho báo cáo.

API nhận `ExportContext` gồm:

```text
actorId, email, roles[], permissions[], tenantId, courseId,
allCourseAssignments[], studentRows[], accessToken, cookie,
isApproved, retryCount, requestHeaders, tracingBaggage
```

API đặt nguyên object vào queue. Worker đọc `tenantId` và `isApproved` trong message để xuất báo cáo, dùng DB role đọc nhiều tenant. Toàn bộ message được gửi vào dead-letter queue nếu thất bại.

### 29.2. Threat scenarios

1. Người dùng school-A sửa `tenantId` hoặc `isApproved` để xuất dữ liệu school-B.
2. Một ứng dụng có quyền xem queue thu được access token của giảng viên.
3. Dead-letter queue lưu danh sách điểm nhiều tháng ngoài vòng đời report.
4. Worker xử lý job sau khi quyền giảng viên bị thu hồi nhưng tin cache cũ.
5. Full request body được ghi vào tracing backend chứa email và dữ liệu học viên.
6. Token dành cho frontend bị một service khác sử dụng sai audience.
7. Message lớn tăng chi phí và backlog, làm ảnh hưởng nhiều tenant.

### 29.3. Thiết kế mới

```text
Frontend:
  POST /exports { courseId, format }

Web API:
  - Xác thực actor từ credential đã kiểm chứng.
  - Tra resource/tenant từ nguồn đáng tin.
  - Kiểm tra quyền grades.export.
  - Tạo job record với scope, actorRef, state, expiry.
  - Gửi {jobId, eventId} qua queue.

Worker:
  - Xác thực workload identity.
  - Nạp job từ job store.
  - Kiểm tra trạng thái/quyền theo chính sách thời điểm.
  - Đọc dữ liệu qua scoped reader.
  - Ghi report vào private storage.

Download API:
  - Kiểm tra actor + reports.download + report resource.
  - Cấp đường tải phù hợp chính sách.

Logging/tracing:
  - Ghi correlation ID, action, outcome và ref vừa đủ.
  - Không ghi token, cookie, raw body, studentRows.
```

### 29.4. Risk → control → verification

| Risk ID | Risk | Quyết định | Test xác nhận |
| --- | --- | --- | --- |
| R-01 | Client tự khai role/tenant | Schema nhỏ, actor/resource từ nguồn thẩm quyền | Body `isAdmin` bị từ chối/không ảnh hưởng |
| R-02 | Token lan sang queue | Không serialize credential; job reference | Inspect payload, DLQ và log không có token |
| R-03 | Student rows nhân bản | Worker truy vấn khi cần và ghi private | Queue không chứa rows, storage hạn chế |
| R-04 | Worker bị confused deputy | Job lookup, PEP và quyền DB hẹp | Message giả/sai tenant không xuất dữ liệu |
| R-05 | Quyền cũ khi job chạy muộn | Chính sách thời điểm/ủy quyền rõ | Revocation test theo hợp đồng |
| R-06 | Lộ dữ liệu qua telemetry | Event allowlist, redaction tại nguồn | Trace/log không chứa PII không cần |
| R-07 | Biết jobId là tải được report | Download PEP | Người khác biết ID vẫn bị từ chối |
| R-08 | Payload gây nghẽn queue | Message nhỏ, quota và giới hạn retry | Bounded stress/fault test |
| R-09 | Job store lỗi | Defer/reject, không tin scope tự khai | Fault injection không phát report |
| R-10 | Config drift | Review quyền hiệu lực và schema | CI/integration + kiểm tra triển khai |

### 29.5. Kết quả được kỳ vọng

Nhóm có thể chỉ ra **mỗi service nhận những trường cần thiết nào**, **nguồn thẩm quyền cho scope/quyền ở đâu**, và **nơi nào còn giữ dữ liệu nhạy cảm**. Một sự cố queue không còn mặc nhiên phơi bày cả JWT, hồ sơ và bảng điểm chỉ vì chúng đã được sao chép vào mọi message.

### 29.6. Đánh đổi và rủi ro còn lại

- Worker thêm một lần đọc job store; nếu store lỗi thì job có thể trì hoãn.
- Cần transaction/outbox và idempotency để đảm bảo job/event nhất quán.
- Audit cần tham chiếu tới actor và resource dù event tối giản.
- Nếu DB role của worker vẫn đọc nhiều tenant, một lỗi kiểm tra scope ở runtime vẫn có tác động; cần kiểm soát thêm.
- Một tài khoản có quyền hợp lệ vẫn có thể lạm dụng chức năng xuất trong phạm vi quyền; cần quota, audit và giám sát.
- Một pre-signed URL đã phát có thể tiếp tục dùng trong cửa sổ hiệu lực, tùy chính sách và khả năng thu hồi.

**Mục tiêu không phải có ít byte nhất bằng mọi giá**, mà có ít dữ liệu và năng lực lan truyền nhất **trong khi vẫn đáp ứng tính đúng, an toàn và khả năng vận hành**.

## 30. Khi nào không nên rút gọn context quá mức?

Giảm context không phải một quy tắc “mọi message chỉ được có ID”. Một hệ thống cần cân nhắc:

### Tính sẵn sàng

Nếu mọi job chỉ có reference và job store bị lỗi diện rộng, worker có thể không xử lý được. Giải pháp là xây độ sẵn sàng, retry/backpressure, dữ liệu bền vững và quy tắc phục hồi, **không phải sao chép token/admin scope tùy tiện vào queue**.

### Tính nhất quán của nghiệp vụ

Có nghiệp vụ cần một snapshot đã được phê duyệt, ví dụ số tiền giao dịch hoặc phiên bản tài liệu tại thời điểm chốt. Khi ấy nên lưu snapshot **có mục đích, giới hạn trường, được bảo vệ và gắn version**, thay vì mọi lần nạp trạng thái hiện tại rồi thay đổi ngữ nghĩa không mong muốn.

### Audit và khả năng truy vết

Một hệ thống không lưu bất kỳ tham chiếu nào tới người khởi tạo hoặc action sẽ khó điều tra sự cố. Nên giữ **bằng chứng cần và đủ**, có kiểm soát quyền truy cập và thời gian lưu giữ.

### Hiệu năng

Nạp lại mọi thông tin cho từng request có thể tăng latency. Có thể cache hoặc truyền context được chuẩn hóa, nhưng scope, nguồn, TTL và cơ chế invalidation phải được định nghĩa; không biến cache thành quyền không thời hạn.

### Chi phí kiến trúc

Job store, policy service, token exchange và adapter chuyên biệt tăng độ phức tạp. Chỉ thêm thành phần theo threat model và yêu cầu vận hành. **Một modular monolith có interface hẹp và phân quyền đúng** vẫn có thể phù hợp hơn việc tách nhiều service cùng dùng full context.

## 31. Quy trình rà soát context cho một API hoặc job

1. **Vẽ đường đi:** client, proxy, API, PDP, queue, worker, storage, DB, logs/tracing và bên thứ ba.
2. **Liệt kê field hiện đang truyền:** kể cả headers, metadata, context object, token, trace baggage và object lồng nhau.
3. **Xác định nguồn:** client tự khai, gateway đã xác minh, DB có thẩm quyền, policy hay dữ liệu telemetry.
4. **Phân loại nhạy cảm:** credential, PII, dữ liệu nghiệp vụ, quyền, ID, metadata vận hành.
5. **Xác định người nhận và mục đích:** mỗi hop có cần trường đó không?
6. **Quyết định cho mỗi field:** truyền trực tiếp, chuyển reference, nạp lại từ nguồn tin cậy hoặc loại bỏ.
7. **Viết API/event schema allowlist:** không tự serialize full entity/session.
8. **Thiết kế thẩm quyền:** actor, tenant, action, resource và delegation lấy từ đâu?
9. **Xác định thời điểm hiệu lực:** quyền và trạng thái có thể thay đổi giữa tạo–chạy–tải không?
10. **Thiết kế fail-secure:** nếu job store/PDP/identity lỗi thì không dùng thông tin tự khai làm fallback.
11. **Bảo vệ runtime:** scoped DB/IAM/storage, queue producer/consumer permissions và secret.
12. **Kiểm tra observability:** request logs, traces, DLQ, error trackers và cache không chứa dữ liệu ngoài nhu cầu.
13. **Kiểm thử:** positive/negative/cross-tenant/replay/thu hồi/quá tải và quan sát side effects.
14. **Ghi quyết định và trigger review:** thay schema, thêm consumer, field, token flow hoặc logging middleware.

### Mẫu mini-ADR

```text
ADR ID: SHARE-003
Topic: Giảm context trong luồng xuất bảng điểm.

Boundary:
  Browser -> Export API -> Queue -> Worker -> DB/Storage.

Before:
  Client gửi actorId, roles, tenantId, JWT, danh sách điểm;
  API sao chép full payload vào queue và logs.

Decision:
  - Public request chỉ nhận courseId + format.
  - Authn ở server tạo principal đáng tin.
  - Resource/tenant từ nguồn có thẩm quyền.
  - Action grades.export và PEP do use case kiểm soát.
  - Job store giữ actorRef/scope/state/expiry tối thiểu.
  - Queue chỉ mang jobId/eventId.
  - Worker dùng workload identity và scoped DB/storage.
  - Không log raw token, cookie, request hoặc grade rows.

Failure:
  PDP/job store unavailable -> không tạo/xuất dữ liệu trái quyền.

Freshness:
  Revalidate/delegation theo chính sách job đã duyệt.

Verification:
  Inspect HTTP DTO, event schema, DLQ, logs, traces;
  cross-tenant/role spoof tests, replay, revocation,
  runtime IAM/DB/storage permissions, fault injection.

Trade-offs:
  Extra lookup/outbox/idempotency, latency và dependency.

Residual risk:
  Config drift, account hợp lệ bị lạm dụng, URL đã cấp còn hạn.

Owner/review trigger:
  Backend/Platform/Security;
  review khi đổi schema, token flow, job, trace hoặc consumer.
```

## 32. Bài tập thực hành: thiết kế lại một request truyền quá nhiều context

Bạn đang review hệ thống có hai tenant `School-A` và `School-B`. Frontend gửi:

```json
{
  "courseId": "course-a-1",
  "format": "csv",
  "tenantId": "School-A",
  "actor": {"id": "teacher-a", "roles": ["teacher", "admin"]},
  "allAssignedCourses": ["course-a-1", "course-a-2"],
  "accessToken": "PLACEHOLDER",
  "isApproved": true,
  "studentRows": [{"id": "s-1", "score": 9.0}],
  "traceBaggage": {"email": "teacher@example.test"}
}
```

API chuyển nguyên object sang queue. Export worker có DB role đọc mọi trường. Khi báo cáo xong, download API trả tệp chỉ cần `jobId`. Logging middleware ghi raw request và exception.

### Yêu cầu

1. Phân loại từng field theo **nguồn tin cậy, nhu cầu thực và mức nhạy cảm**.
2. Đề xuất DTO HTTP tối thiểu và event schema cho queue.
3. Xác định job store cần giữ những thông tin nào và ai được quyền đọc/ghi.
4. Chỉ ra **ít nhất năm trust boundaries hoặc đường sao chép dữ liệu**.
5. Viết **hai positive tests** và **tám negative/fault tests** bao gồm token, cross-tenant, queue, log và thu hồi.
6. Đề xuất xử lý khi job store hoặc PDP không khả dụng mà không mở quyền.
7. Trình bày đánh đổi hiệu năng/khả dụng và những rủi ro còn lại.

### Gợi ý lời giải

**DTO HTTP:** `{courseId, format}` với schema strict. `courseId` chỉ là requested ID, phải được đối chiếu. `tenantId`, `roles`, `isApproved`, `allAssignedCourses`, `studentRows` không nên mang từ client như nguồn quyền hoặc dữ liệu đã xác minh. Credential dùng ở cơ chế xác thực phù hợp, không đưa vào body hay queue. Trace baggage không cần email.

**Message:** `{jobId, eventId}`. Job store có actorRef, action, tenant/course scope được xác minh, trạng thái và hạn dùng. Worker nạp job, kiểm tra quyền theo chính sách và chỉ đọc dữ liệu cần từ scoped grade reader.

**Boundaries:** client–API, gateway–backend, API–job store, API–queue, queue–worker, worker–DB, worker–storage, download–storage, và API/log/telemetry. Mỗi đường cần phân loại field và identity.

**Positive tests:** giảng viên A xuất hợp lệ lớp A-1 và nhận job đúng scope; giảng viên có quyền tải báo cáo của mình. **Negative/fault tests:** học viên không có quyền xuất; body `isApproved=true` không tăng quyền; course của School-B; token trong body không được sử dụng hoặc log; message giả `tenantId=School-B`; message trùng; worker thiếu job store; PDP timeout; role bị thu hồi trước khi worker chạy; người khác biết jobId; trace baggage có email/token; worker identity không được sửa điểm.

**Fail-secure:** khi thiếu nguồn có thẩm quyền, defer/reject theo hợp đồng, không dùng tenant/role tự khai hoặc admin fallback. **Trade-offs:** thêm lookup, quản lý outbox và retry; cần tính sẵn sàng job store và chính sách thời điểm. **Residual risks:** tài khoản hợp lệ bị lạm dụng, cấu hình DB/IAM drift, hoặc capability download chưa hết hạn.

## 33. Những ngộ nhận thường gặp

**“Request càng nhỏ càng tự động an toàn.”** Nếu `jobId` được coi là quyền hoặc worker có admin DB và không kiểm tra job, chỉ có một field cũng có thể nguy hiểm.

**“Bỏ `tenantId` khỏi payload là đã có tenant isolation.”** Vẫn phải ràng buộc actor, resource và quyền theo tenant từ nguồn có thẩm quyền.

**“API đã xác thực thì mọi service có thể dùng token đó.”** Audience/scope, provenance và quyền của service khác cần được kiểm chứng; tránh lan truyền bearer token không cần thiết.

**“Message broker nằm trong mạng nội bộ nên mọi context đều đáng tin.”** Message có thể mang input client, bị lặp, sai hoặc cũ.

**“Chuyển full object giúp log dễ debug nên chấp nhận được.”** Log/tracing/DLQ có thể nhân bản dữ liệu và giữ lâu. Dùng metadata allowlist, correlation ID và phương án debug có kiểm soát.

**“Không truyền principal ID thì bảo mật hơn.”** Loại mọi dấu vết người khởi tạo có thể làm mất khả năng phân quyền, audit và điều tra. Giữ **reference đáng tin đủ dùng**, không mang cả profile.

**“TypeScript readonly hoặc interface nhỏ đã bảo vệ dữ liệu.”** Type hỗ trợ thiết kế, nhưng không thay đổi danh tính/authorization/DB grants ở runtime.

**“JWT đúng chữ ký là có thể truyền qua bất kỳ audience nào.”** Token phải được xác minh theo issuer, audience, thời hạn, scope và mục đích.

**“Đặt mọi thứ vào context là pattern tốt vì dễ mở rộng.”** Một super-context có thể cấp quá nhiều dữ liệu và năng lực cho hàm chỉ cần một ID.

**“Context từng được kiểm tra thì không cần kiểm tra nữa.”** Phân công, role, job state và quyền tải có thể đổi theo thời gian.

**“Mỗi request phải nạp lại mọi thứ để tránh chia sẻ.”** Có thể dùng snapshot/delegation/cache có giới hạn khi hợp đồng nhất quán yêu cầu; tối ưu theo dữ liệu và rủi ro.

**“Vì queue chỉ có ID nên không cần bảo vệ queue.”** Quyền publish/consume, replay, schema, DLQ và job lookup vẫn là các ranh giới cần kiểm tra.

**“Ẩn token trong log đủ an toàn.”** Còn có error trackers, traces, message archive, snapshots và output khác; tốt nhất là không gửi token tới nơi không cần ngay từ đầu.

## 34. Checklist: giảm context truyền qua request

- [ ] Đã liệt kê đầy đủ context ở HTTP, gRPC, queue, webhook, log, trace, cache và storage?
- [ ] Mỗi field có mục đích, người nhận, nguồn tin cậy và phân loại nhạy cảm?
- [ ] Public request DTO chỉ chứa input mà caller được phép yêu cầu?
- [ ] Không để client tự khai `actorId`, `isAdmin`, `permissions`, `approved` làm bằng chứng quyền?
- [ ] Tenant/resource được xác minh từ identity và nguồn có thẩm quyền?
- [ ] Action nhạy cảm do use case xác định, không để caller đổi sang action dễ hơn?
- [ ] Không serialise raw session, JWT, cookie hoặc access token sang job/event/log?
- [ ] Nếu dùng delegation, có scope, audience, thời hạn, thu hồi và bằng chứng đủ?
- [ ] Mỗi service chỉ nhận context cần cho trách nhiệm của nó?
- [ ] Có dùng reference thay cho full profile/bảng điểm nếu phù hợp?
- [ ] Job ID được xem là reference, không tự là giấy phép truy cập?
- [ ] Job store bảo vệ actorRef, scope, action, state và TTL theo policy?
- [ ] Worker có PEP và workload identity riêng, không tin scope do message tự khai?
- [ ] DB/IAM/storage quyền hẹp theo workload, không chỉ phụ thuộc schema nhỏ?
- [ ] Có kiểm soát payload size, nesting, message retention và retry/DLQ?
- [ ] Không ghi raw request/response, Authorization, cookie, secret và PII không cần vào log?
- [ ] Trace/baggage chỉ mang dữ liệu allowlist và không được dùng làm authn/authz?
- [ ] URL/query string không vô tình chứa token hoặc thông tin cá nhân?
- [ ] Response/cache DTO có field allowlist và phân quyền theo object/tenant?
- [ ] Có chính sách độ mới/thu hồi của job, token, cache và URL tải?
- [ ] Job store/PDP lỗi không dẫn tới sử dụng `tenantId`/`role` tự khai?
- [ ] Negative tests dùng resource có thật của ít nhất hai tenant?
- [ ] Tests kiểm tra queue, DLQ, logs, traces và side effects, không chỉ HTTP status?
- [ ] Có positive baseline, test replay, race, fault và cấu hình runtime?
- [ ] Có quyết định kiến trúc, owner, đánh đổi và residual risk được ghi rõ?
- [ ] Khi thêm consumer, context field hoặc telemetry exporter có trigger review?

## 35. Điểm cần ghi nhớ

**Giảm context truyền qua request** là cách áp dụng nguyên tắc **minimized sharing** để hạn chế dữ liệu, quyền và bí mật lan truyền ngoài nhu cầu. Một client thường chỉ cần nêu **hành động đề nghị và tài nguyên muốn thao tác**; server tự xác minh danh tính, lấy phạm vi tenant/resource từ nguồn có thẩm quyền và quyết định quyền. Giữa các service, nên chuyển **ngữ cảnh tối thiểu có nguồn gốc rõ** hoặc **tham chiếu tới job/capability có giới hạn**, thay vì sao chép full session, token, user profile và dữ liệu nhạy cảm qua queue, log hay trace. Tuy vậy, **ít trường không có nghĩa ít kiểm soát**: worker, DB, storage và đường tải vẫn phải xác minh đúng quyền, thời điểm và ranh giới. Hãy tối thiểu hóa **thông tin được chia sẻ** đồng thời giữ đầy đủ **thẩm quyền có thể kiểm chứng, khả năng audit cần thiết và hành vi fail-secure**.
