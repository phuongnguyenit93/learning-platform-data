# Permission theo data field: phân quyền đến từng trường dữ liệu

## Mục tiêu học tập

Một người dùng được phép xem hồ sơ học viên **không có nghĩa** người đó được phép xem mọi thuộc tính của hồ sơ. Tương tự, quyền sửa một bản ghi **không đồng nghĩa** được thay đổi mọi trường, đặc biệt là `tenantId`, `ownerId`, `role`, điểm số, ghi chú nội bộ hoặc trạng thái phê duyệt.

**Permission theo data field** (field-level authorization) là việc kiểm soát **ai được đọc, ghi, tìm kiếm hoặc sử dụng từng trường dữ liệu**, trên **đúng đối tượng** và trong **đúng ngữ cảnh**. Đây là lớp phân quyền tinh hơn quyền ở cấp API hoặc bản ghi, giúp thực hiện nguyên tắc **least privilege** trong hệ thống dữ liệu chứa cả thông tin phổ thông lẫn dữ liệu nhạy cảm.

Bài học thuộc chương **Permission model** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`, tập trung vào mô hình **subject–action–resource–context**, RBAC, ABAC, quyền cấp đối tượng và tenant, thực thi tại server, kiểm toán và kiểm thử lỗ hổng truy cập.

Sau bài này, bạn có thể:

1. Phân biệt **field-level authorization** với quyền cấp action, object, tenant và kiểm soát trường ở mức giao diện.
2. Thiết kế các quyền **đọc và ghi riêng** cho từng trường; xử lý dữ liệu nhạy cảm, field dẫn xuất và nested field.
3. Thực thi **projection/serializer an toàn** khi trả response và **input allowlist** khi nhận dữ liệu sửa.
4. Kết hợp field permission với RBAC, ABAC, owner, course assignment, trạng thái nghiệp vụ và tenant.
5. Phòng tránh **excessive data exposure, mass assignment, BOLA/IDOR, lọc/truy vấn làm lộ dữ liệu và sai sót trong GraphQL/export**.
6. Viết và kiểm thử PEP/PDP đảm bảo người dùng không đọc hoặc thay đổi những field ngoài thẩm quyền.

## 1. Vấn đề: được truy cập bản ghi nhưng không được truy cập mọi field

Giả sử nền tảng đào tạo lưu một bản ghi kết quả học tập:

```json
{
  "id": "enrollment-42",
  "tenantId": "tenant-A",
  "courseId": "course-7",
  "studentId": "student-17",
  "displayName": "Nguyễn An",
  "email": "an@example.test",
  "grade": 8.5,
  "gradePublished": false,
  "internalReviewerNote": "Cần kiểm tra lại bài cuối kỳ",
  "version": 3
}
```

Có nhiều người cần cùng bản ghi này nhưng với **những phần dữ liệu khác nhau**:

| Chủ thể | Nhu cầu hợp lệ | Không mặc nhiên được phép |
| --- | --- | --- |
| Học viên sở hữu bản ghi | Xem khóa học, tên của mình, email của mình và điểm **sau khi công bố** | Xem ghi chú nội bộ, xem điểm chưa phát hành, sửa điểm |
| Giảng viên được phân công | Xem thông tin cần thiết để chấm và nhập điểm khi kỳ chấm còn mở | Đọc mọi email cá nhân, đổi `tenantId`, chuyển quyền sở hữu |
| Nhân viên hỗ trợ có vụ việc được giao | Xem định danh và thông tin liên hệ đã che bớt nếu nghiệp vụ cho phép | Xem điểm/ghi chú nội bộ hoặc email đầy đủ theo mặc định |
| Quản trị viên tenant | Quản lý membership và cài đặt của tenant | Không tự động xem ghi chú chấm bài hay sửa điểm mọi học viên |
| Service tạo thống kê | Đọc các trường cần cho phép tính báo cáo của tenant | Truy cập toàn bộ cột có dữ liệu cá nhân không cần thiết |

Nếu backend chỉ kiểm tra `enrollment:read` rồi trả nguyên bản ghi JSON, học viên có thể thấy `internalReviewerNote` hoặc điểm chưa công bố. Quyền cấp đối tượng **có thể đúng**, nhưng **quyền cấp trường vẫn sai**.

Ngược lại, nếu backend kiểm tra `enrollment:update` rồi dùng body client làm các cột cập nhật, người dùng có thể gửi thêm `grade`, `gradePublished` hoặc `tenantId` dù chỉ được phép đổi một thông tin cá nhân.

**Kết luận:** phải kiểm tra cả **được truy cập bản ghi nào** lẫn **được thao tác trường nào** trong bản ghi đó.

## 2. Phân biệt action, object, tenant, row và field

Có thể hình dung authorization nhiều tầng:

```mermaid
flowchart TD
    A[Request từ subject] --> B[Action: read, update, export, grade]
    B --> C[Resource: bản ghi hoặc collection cụ thể]
    C --> D[Tenant/row scope: bản ghi nào được truy cập]
    D --> E[Field scope: được đọc hoặc ghi những trường nào]
    E --> F[Context: trạng thái, owner, mục đích, thời hạn]
    F --> G[PEP thực thi đúng phạm vi]
```

| Phạm vi kiểm soát | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Action-level** | Có quyền yêu cầu loại thao tác này không? | `enrollment:read` so với `enrollment:grade` |
| **Object-level** | Có quyền với bản ghi cụ thể không? | Chỉ học viên `student-17` xem bản ghi của mình |
| **Tenant-level** | Chủ thể được dùng quyền ở tổ chức nào? | Giảng viên tenant A không đọc điểm tenant B |
| **Row-level** | Những hàng nào trong danh sách được phép? | Chỉ bài nộp của course được phân công |
| **Field-level** | Những thuộc tính nào có thể đọc/ghi/sử dụng? | Được đọc `displayName`, không đọc `internalReviewerNote` |
| **Context/ABAC** | Điều kiện nghiệp vụ nào phải đúng? | Chỉ xem `grade` sau khi `gradePublished=true` |

Các phạm vi này **không loại trừ nhau**. Một request cần vượt qua tất cả kiểm tra liên quan để hoàn thành. Nếu thiếu quyền truy cập bản ghi, không nên cho đọc một field chỉ vì field có vẻ không nhạy cảm. Nếu bản ghi được phép nhưng field không được phép, không được trả field đó.

### Field permission có phải quyền đọc hoặc ghi của database?

Không hoàn toàn. Database có thể cấp `SELECT` trên một cột cho tài khoản dịch vụ, nhưng quyền ứng dụng cần quyết định **người dùng cuối nào**, với **resource và ngữ cảnh nào**, được xem cột đó. Một database account dùng chung cho backend thường có quyền hạ tầng lớn hơn người dùng.

Có thể dùng column grants, security view, row-level security hoặc truy vấn projection làm lớp phòng vệ bổ sung; chúng **không tự thay thế** chính sách nghiệp vụ ở application layer.

## 3. Thiết kế quyền theo field: tách đọc, ghi và công bố

Một trường dữ liệu có thể cần các action khác nhau:

| Field | Đọc | Ghi/sửa | Đặc điểm |
| --- | --- | --- | --- |
| `displayName` | Học viên sở hữu; giảng viên được giao | Quy trình cập nhật profile riêng | Thường ít nhạy cảm hơn điểm và ghi chú |
| `email` | Học viên xem email của chính mình | Chỉ qua quy trình thay email có xác minh | Là dữ liệu liên hệ; không mặc định hiển thị toàn bộ |
| `grade` | Giảng viên được phân công; học viên **sau công bố** | Chỉ giảng viên được giao trong kỳ chấm | Quyền đọc và ghi có điều kiện khác nhau |
| `gradePublished` | Có thể dùng để xác định trạng thái phản hồi | Chỉ action `grade:publish` được cấp | Thay đổi thời điểm thông tin trở nên hiển thị |
| `internalReviewerNote` | Người chấm được phân công nếu được nghiệp vụ cho phép | Action riêng nếu cần | Không trả cho học viên |
| `tenantId` | Có thể dùng nội bộ để định scope | Không sửa qua endpoint cập nhật thông thường | Quyết định biên giới tổ chức |
| `studentId` | Có thể dùng làm định danh ở response phù hợp | Không cho client tự thay ownership | Có thể liên quan phân quyền cấp đối tượng |
| `role` hoặc `isAdmin` ở bản ghi tài khoản | Chỉ người/công cụ phù hợp | Chỉ action quản trị quyền chuyên biệt | Không bao giờ sửa như field profile thông thường |

Phân biệt rõ:

- **Read field:** được quan sát giá trị.
- **Write field:** được thay đổi giá trị; có thể còn điều kiện trạng thái và quy trình.
- **Reveal/publish field:** làm thông tin sẵn có trở nên hiển thị cho nhóm người khác; đây thường là **action riêng**.
- **Search/filter/order by field:** sử dụng giá trị trường làm điều kiện lọc, sắp xếp hoặc tổng hợp; có thể làm lộ thông tin dù không trả giá trị gốc.
- **Export field:** đưa dữ liệu ra file, API tải hoặc tích hợp; không nhất thiết có cùng quyền với xem giao diện.

Nên đặt quyền theo ý nghĩa nghiệp vụ, không chỉ tạo một role `canReadAllColumns` hay một action tổng quát `update` cho mọi thuộc tính.

## 4. Hai cách mô hình hóa quyền cấp trường

### 4.1. Permission theo action và field path

Có thể sử dụng cú pháp riêng của ứng dụng:

```text
enrollment:read_field:displayName
enrollment:read_field:email
enrollment:read_field:grade
enrollment:update_field:grade
enrollment:read_field:internalReviewerNote
enrollment:publish_grade
```

Mỗi permission có thể có thêm điều kiện ABAC, ví dụ `grade` chỉ được đọc khi `gradePublished=true` với học viên. Cú pháp trên là **ví dụ**, không phải tiêu chuẩn bắt buộc. Ứng dụng có thể thay bằng một cấu trúc policy khai báo field list, resource kind và operation.

Ưu điểm: quyền rõ từng trường, dễ audit. Nhược điểm: với mô hình dữ liệu có hàng trăm trường, số permission có thể bùng nổ; cần cách nhóm field theo nghiệp vụ hoặc classification.

### 4.2. Quyết định gồm tập field được phép

Một PDP có thể trả chính sách dạng:

```json
{
  "effect": "Permit",
  "resourceScope": {
    "tenantId": "tenant-A",
    "courseIds": ["course-7"]
  },
  "allowedReadFields": ["id", "displayName", "grade"],
  "allowedWriteFields": [],
  "obligations": ["audit_sensitive_read"]
}
```

Đây là **hợp đồng minh họa**. PEP cần xác minh kết quả đúng subject/action/resource, sau đó **áp projection** đúng các field được đọc. Nếu không biết cách thực thi một obligation bắt buộc, ví dụ audit dữ liệu nhạy cảm, không nên trả toàn bộ object rồi bỏ qua điều kiện.

Quan trọng: một `Permit` cho object không có nghĩa tất cả field đều được `Permit`. Phải định nghĩa hành vi khi field không nằm trong policy, và mặc định không cho phép field ngoài allowlist.

### Nhóm field theo classification

Đối với schema lớn, có thể tạo nhóm:

| Nhóm | Ví dụ field | Chính sách đọc |
| --- | --- | --- |
| `public_profile` | `displayName`, `publicAvatar` | Theo quy tắc công khai/được chia sẻ |
| `account_contact` | `email`, `phone` | Owner hoặc bộ phận có nhu cầu được cấp |
| `academic_result` | `grade`, `feedback` | Người học sau công bố, giáo viên trong lớp |
| `internal_review` | `internalReviewerNote` | Hội đồng/người chấm được phân công |
| `security_metadata` | `tenantId`, `roleAssignments`, `secretRef` | Chỉ hệ thống/quản trị đúng phạm vi, theo action riêng |

Phân nhóm giúp quản trị nhưng không nên trở thành giấy phép trả toàn bộ nhóm nếu một field mới được thêm mà chưa được xét duyệt. Khi schema thay đổi, cần cập nhật và kiểm thử chính sách classification.

## 5. RBAC, ABAC và quan hệ đối tượng trong quyền cấp trường

RBAC cung cấp nhóm quyền ban đầu, nhưng nhiều field cần điều kiện phụ thuộc vào **ai là người sở hữu**, **thuộc tenant/course nào** và **trạng thái dữ liệu**.

Ví dụ:

```text
Permit enrollment:read_field:grade khi:
  actor thuộc cùng tenant với enrollment
  AND (
    actor là học viên sở hữu enrollment
      AND enrollment.gradePublished == true
    OR actor là teacher đang được phân công vào course
  )
```

Một policy cho ghi điểm:

```text
Permit enrollment:update_field:grade khi:
  actor có role teacher trong tenant của enrollment
  AND actor được phân công chấm course của enrollment
  AND gradingWindowOpen == true
  AND enrollment.status cho phép chấm
  AND giá trị điểm hợp lệ theo quy tắc môn học
```

| Thành phần | Dữ liệu đáng tin | Ý nghĩa |
| --- | --- | --- |
| **Subject** | `userId`, tenant membership, role teacher/student | Xác định người yêu cầu |
| **Action** | `enrollment:read_field:grade` hoặc `enrollment:update_field:grade` | Phân biệt đọc và ghi chính xác |
| **Resource** | Enrollment có `tenantId`, `courseId`, `studentId`, `gradePublished` | Quyền cấp đối tượng và trạng thái |
| **Context** | Course assignment, grading window, MFA nếu cần | Ràng buộc theo quan hệ và thời điểm |

**Không tin thuộc tính do client tự nhận** như `isOwner=true`, `role=teacher`, `gradePublished=true` hoặc `tenantId` trong body. Phải lấy từ session/membership đã xác minh, database và nguồn context tin cậy.

### Tenant admin không tự nhiên được đọc mọi field

Quản trị viên tenant có thể quản lý thành viên và cấu hình tổ chức, nhưng điều đó **không mặc nhiên cấp quyền xem điểm, ghi chú đánh giá, email hay dữ liệu nhạy cảm của toàn bộ người học**. Ngay cả role senior trong RBAC hierarchy vẫn cần action và scope field phù hợp.

Với dữ liệu đặc biệt nhạy cảm, quyền đọc có thể yêu cầu purpose, case ID, MFA gần đây hoặc phê duyệt; những điều kiện đó phải được định nghĩa và xác minh ở server, không dùng một cờ do người dùng tự gửi.

## 6. Đọc field an toàn: projection thay vì trả model nguyên vẹn

Sai lầm phổ biến là dùng một phép kiểm tra object-level rồi trả nguyên dữ liệu:

```ts
// Nguy hiểm: có quyền đọc enrollment không có nghĩa
// được đọc mọi field trong object.
if (await canReadEnrollment(actor, enrollment)) {
  return res.json(enrollment);
}
```

Nếu model về sau thêm `internalReviewerNote` hoặc `emailVerificationToken`, endpoint này có thể vô tình công khai trường mới mà không cần sửa code controller.

**Cách an toàn** là tạo response DTO/serializer từ các field đã được cho phép:

```ts
type EnrollmentPublicView = {
  id: string;
  displayName: string;
  grade?: number | null;
};

function serializePublicView(enrollment: Enrollment): EnrollmentPublicView {
  return {
    id: enrollment.id,
    displayName: enrollment.displayName,
  };
}
```

Ví dụ chỉ minh họa tư duy allowlist. Trong thực tế, serializer phải lựa chọn field dựa trên **PDP + resource/context**, chứ không chỉ cố định một view cho mọi role.

### Omit field, trả null hay trả giá trị đã mask?

Có nhiều hành vi hợp lệ, nhưng cần định nghĩa rõ API contract.

| Cách xử lý | Ưu điểm | Lưu ý bảo mật và ứng dụng |
| --- | --- | --- |
| **Không đưa field vào response** | Rõ rằng field không thuộc dữ liệu được cấp | Client cần hiểu sự khác nhau giữa field bị bỏ và field không tồn tại |
| **Trả `null`** | Schema cố định, phù hợp một số client | Phải phân biệt `null` thật với “không có quyền” nếu nghiệp vụ cần; có thể làm lộ trạng thái |
| **Trả giá trị đã che** | Hỗ trợ UI nghiệp vụ như liên hệ hỗ trợ | Mask không bảo đảm ẩn danh; phần hiện ra vẫn là dữ liệu có thể nhạy cảm |
| **Báo lỗi trường bị cấm** | Thích hợp với truy vấn yêu cầu field cụ thể | Có thể làm cả request lỗi; cần xử lý nhất quán và tránh leak từ thông báo |

Ví dụ `email` được che thành `a***@example.test` vẫn tiết lộ một phần định danh/liên hệ. Việc cung cấp bản mask phải có **permission riêng hoặc policy cho phép xem bản mask**, không được coi dữ liệu đã mask luôn là công khai.

Đừng nhầm `grade: null` (chưa có điểm) với `grade` bị ẩn do điểm chưa công bố. Nếu cần phân biệt, có thể cung cấp trạng thái hiển thị có policy riêng, chẳng hạn `gradeAvailable: false`; cần xem việc để lộ trạng thái này có phù hợp hay không.

## 7. Ví dụ TypeScript: trả đúng field theo quyền hiện hành

Giả định hệ thống có policy minh họa:

- Học viên `student` được đọc bản ghi học tập **của mình** và email của mình; chỉ đọc điểm sau khi `gradePublished=true`.
- Giảng viên `teacher` được phân công vào khóa học có thể đọc tên học viên, điểm (kể cả chưa công bố) và ghi chú nội bộ; **không mặc nhiên** đọc email.
- Người không thuộc tenant hoặc không có quyền trên enrollment không được đọc object.
- Role `tenant_admin` không tự thêm quyền đọc dữ liệu học tập trong ví dụ.

### 7.1. Các kiểu dữ liệu và policy cấp trường

```ts
type Role = "student" | "teacher" | "tenant_admin";

type Principal = {
  userId: string;
  tenantId: string;              // Membership đã được xác minh.
  roles: ReadonlySet<Role>;      // Role ở đúng tenant, không phải toàn account.
  assignedCourseIds: ReadonlySet<string>;
};

type Enrollment = {
  id: string;
  tenantId: string;
  courseId: string;
  studentId: string;
  displayName: string;
  email: string;
  grade: number | null;
  gradePublished: boolean;
  internalReviewerNote: string | null;
  version: number;
};

type ReadableField =
  | "id"
  | "displayName"
  | "email"
  | "grade"
  | "internalReviewerNote";

function canReadEnrollment(
  actor: Principal,
  record: Enrollment,
): boolean {
  if (actor.tenantId !== record.tenantId) return false;

  const isSelf =
    actor.roles.has("student") &&
    actor.userId === record.studentId;

  const isAssignedTeacher =
    actor.roles.has("teacher") &&
    actor.assignedCourseIds.has(record.courseId);

  return isSelf || isAssignedTeacher;
}

function canReadField(
  actor: Principal,
  record: Enrollment,
  field: ReadableField,
): boolean {
  if (!canReadEnrollment(actor, record)) return false;

  const isSelf =
    actor.roles.has("student") &&
    actor.userId === record.studentId;

  const isAssignedTeacher =
    actor.roles.has("teacher") &&
    actor.assignedCourseIds.has(record.courseId);

  switch (field) {
    case "id":
    case "displayName":
      return true;

    case "email":
      return isSelf;

    case "grade":
      return isAssignedTeacher ||
        (isSelf && record.gradePublished);

    case "internalReviewerNote":
      return isAssignedTeacher;

    default:
      return false;
  }
}
```

Điều kiện `canReadEnrollment` là **object-level authorization**. Hàm `canReadField` thu hẹp tiếp theo field. Ví dụ role teacher ở tenant A nhưng không được phân công `course-7` sẽ không có quyền trên enrollment đó. Học viên chỉ đọc điểm khi đã công bố.

Các hàm trên là **PDP minh họa**; trong thực tế phải lấy dữ liệu vai trò/phân công từ nguồn tin cậy, xác minh hiệu lực session và thời hạn assignment. Việc một học viên không có role `student` trong tenant dù `studentId` khớp nên được xử lý theo chính sách nghiệp vụ, không tự giả định quyền.

### 7.2. Serializer không làm lộ trường mới

```ts
type EnrollmentResponse = {
  id: string;
  displayName: string;
  email?: string;
  grade?: number | null;
  internalReviewerNote?: string | null;
};

function serializeEnrollment(
  actor: Principal,
  record: Enrollment,
): EnrollmentResponse {
  if (!canReadEnrollment(actor, record)) {
    throw new Error("ENROLLMENT_ACCESS_DENIED");
  }

  const output: EnrollmentResponse = {
    id: record.id,
    displayName: record.displayName,
  };

  // Caller vẫn cần kiểm tra quyền object trước; serializer
  // kiểm tra lần nữa và áp quyền tại từng field.
  if (canReadField(actor, record, "email")) {
    output.email = record.email;
  }

  if (canReadField(actor, record, "grade")) {
    output.grade = record.grade;
  }

  if (canReadField(actor, record, "internalReviewerNote")) {
    output.internalReviewerNote = record.internalReviewerNote;
  }

  return output;
}
```

Hàm cố ý **không dùng** `{...record}`, `Object.assign(output, record)` hoặc trả nguyên entity ORM. Do đó thêm một cột mới vào database **không tự khiến API trả cột đó**.

### 7.3. PEP tại endpoint đọc

```ts
// Các interface repository, req/res và audit là giả định minh họa.
async function getEnrollment(
  req: RequestContext,
  res: ResponseContext,
) {
  const actor: Principal = req.authenticatedPrincipal;
  const record = await enrollments.findByIdAndTenant(
    req.params.enrollmentId,
    req.trustedTenantContext.tenantId,
  );
  if (!record) return res.sendStatus(404);

  if (!canReadEnrollment(actor, record)) {
    await auditDeniedRead(actor, record.id);
    return res.sendStatus(403);
  }

  // PEP: dữ liệu đi qua serializer kiểm soát từng field.
  const response = serializeEnrollment(actor, record);
  await auditAllowedRead(actor, record.id);
  return res.json(response);
}
```

Đối với tài nguyên tenant khác, việc trả `404` ở bước tải giúp tránh xác nhận sự tồn tại tùy thiết kế. PEP vẫn phải áp field permission; không thể chỉ thấy bản ghi đúng tenant là trả toàn bộ.

**Lưu ý triển khai:** `serializeEnrollment` giả định các thuộc tính dùng để quyết định đã được tải đầy đủ, đúng thời điểm, từ nguồn đáng tin cậy. Nếu thiếu `gradePublished` hoặc không lấy được assignment, **không được mặc định cho đọc `grade`**. Với field nhạy cảm, cần xác định cache/thu hồi quyền và kiểm tra lại khi trả dữ liệu nếu trạng thái quyền có thể thay đổi.

## 8. Ghi field an toàn: input allowlist và chống mass assignment

Với request cập nhật, rủi ro khác với đọc. Một người có thể được phép sửa `displayName` nhưng cố gửi:

```http
PATCH /api/enrollments/enrollment-42
Content-Type: application/json

{
  "displayName": "Tên mới",
  "grade": 10,
  "gradePublished": true,
  "tenantId": "tenant-B",
  "studentId": "attacker",
  "internalReviewerNote": "Đã duyệt"
}
```

Nếu backend cập nhật trực tiếp từ body:

```ts
// Sai: mass assignment / overposting.
await enrollmentRepository.updateById(req.params.id, req.body);
```

thì quyền sửa một field có thể bị biến thành quyền sửa điểm, công bố điểm, chuyển tenant hoặc thay chủ sở hữu.

### Một số quy tắc bắt buộc

1. **Không dùng entity ORM làm schema request:** dùng DTO/validation tường minh.
2. **Từ chối hoặc bỏ qua có chủ đích field không cho phép**, không âm thầm persist.
3. **Tách action nhạy cảm:** `enrollment:update_profile`, `enrollment:grade`, `grade:publish` và `membership:assign_role` không nên chung một quyền “update mọi field”.
4. **Kiểm tra field được ghi trên server**, kết hợp role, owner, trạng thái resource, tenant và context.
5. **Không cho client sửa field bất biến** như `tenantId`, `studentId` hoặc field bảo mật qua endpoint thông thường.
6. **Giữ điều kiện khi commit:** kiểm tra role/resource/trạng thái hiện hành tại transaction ghi, tránh TOCTOU.

Chọn **reject field lạ** thường rõ và dễ kiểm thử hơn việc lặng lẽ bỏ qua, nhất là với các thao tác nhạy cảm. Nếu sản phẩm cần tương thích API cũ và chọn bỏ qua, phải bảo đảm log/test cho thấy field đó không được lưu và client không hiểu nhầm nó đã được cập nhật.

### Tránh tách mỗi field thành một “permission string” mà quên nghiệp vụ

Quyền `enrollment:update_field:grade` vẫn cần giới hạn điểm hợp lệ, course assignment, thời hạn chấm, trạng thái bài nộp và quyền xuất bản điểm. Field permission giải quyết **có được thay field không**; validation nghiệp vụ giải quyết **giá trị thay đổi có hợp lệ không**.

## 9. Ví dụ TypeScript: endpoint ghi điểm chỉ nhận đúng field

Giả sử giáo viên được phân công vào course có quyền ghi điểm khi cửa sổ chấm còn mở. Điểm từ 0 đến 10, không có quyền công bố điểm hay sửa ghi chú nội bộ thông qua endpoint này.

### 9.1. Xác định action và validation

```ts
type GradePatch = { grade: number };

function parseGradePatch(body: unknown): GradePatch | null {
  if (typeof body !== "object" || body === null || Array.isArray(body)) {
    return null;
  }

  const entries = Object.entries(body);
  // Chỉ cho một field grade; reject field lạ/đặc quyền.
  if (entries.length !== 1 || entries[0][0] !== "grade") {
    return null;
  }

  const grade = entries[0][1];
  if (
    typeof grade !== "number" ||
    !Number.isFinite(grade) ||
    grade < 0 ||
    grade > 10
  ) {
    return null;
  }
  return { grade };
}

type GradeContext = {
  gradingWindowOpen: boolean; // Backend xác minh, không lấy từ body.
};

function canWriteGrade(
  actor: Principal,
  record: Enrollment,
  ctx: GradeContext,
): boolean {
  return (
    actor.tenantId === record.tenantId &&
    actor.roles.has("teacher") &&
    actor.assignedCourseIds.has(record.courseId) &&
    ctx.gradingWindowOpen
  );
}
```

Ở đây `action` nghiệp vụ là `enrollment:grade` và **field có thể ghi** chỉ gồm `grade`. Parse phải loại bỏ `gradePublished`, `tenantId`, `studentId`, `internalReviewerNote` và mọi field chưa được khai báo.

Nếu hệ thống dùng điểm chữ hoặc thang điểm khác, validation phải phản ánh chính sách thật; `0..10` chỉ là ví dụ.

### 9.2. PEP và thao tác ghi có guard

```ts
async function gradeEnrollment(
  req: RequestContext,
  res: ResponseContext,
) {
  const actor: Principal = req.authenticatedPrincipal;
  const tenantId = req.trustedTenantContext.tenantId;

  const patch = parseGradePatch(req.body);
  if (!patch) return res.sendStatus(400);

  const record = await enrollments.findByIdAndTenant(
    req.params.enrollmentId,
    tenantId,
  );
  if (!record) return res.sendStatus(404);

  const context = await gradingPolicyContext.loadTrusted(
    record.courseId,
    tenantId,
  );

  // Fail closed nếu không thể xác minh context.
  if (!context) return res.sendStatus(503);

  if (!canWriteGrade(actor, record, context)) {
    await auditGradeDecision(actor, record.id, "Deny");
    return res.sendStatus(403);
  }

  // Hàm dưới PHẢI kiểm tra lại trong transaction:
  // actor vẫn là teacher ở đúng tenant, vẫn được phân công,
  // grading window còn mở và version chưa thay đổi.
  const outcome = await enrollments.gradeWithGuards({
    actorId: actor.userId,
    tenantId,
    courseId: record.courseId,
    enrollmentId: record.id,
    expectedVersion: record.version,
    grade: patch.grade,
    requiredAction: "enrollment:grade",
  });

  if (outcome === "forbidden") return res.sendStatus(403);
  if (outcome === "conflict") return res.sendStatus(409);
  if (outcome !== "updated") return res.sendStatus(503);

  await auditGradeDecision(actor, record.id, "Applied");
  return res.sendStatus(204);
}
```

**Hợp đồng quan trọng:** tên `gradeWithGuards` không bảo đảm an toàn nếu bên trong không tái kiểm tra các điều kiện khi commit. Nếu role teacher bị thu hồi hoặc kỳ chấm kết thúc sau bước `canWriteGrade` nhưng trước khi cập nhật, thao tác ghi phải tôn trọng thời điểm hiệu lực và cơ chế nhất quán đã được xác định.

Nếu một lần ghi điểm cần phát sự kiện, nên đảm bảo **chỉ phát sau khi transaction hợp lệ** hoặc dùng transactional outbox để không báo “đã chấm” khi cập nhật bị từ chối. Audit nên phân biệt `Permit` trước đó với kết quả `Applied`/`Conflict`.

### Vì sao không chỉ kiểm tra tên field?

Ngay cả khi body chỉ có `{"grade": 10}`, user vẫn có thể không có quyền chấm bài của khóa học khác. Bởi vậy kiểm tra field **không thay thế** object/tenant authorization. Ngược lại, quyền `enrollment:grade` hợp lệ cũng không cho phép thay `gradePublished` hay email; hai lớp phải áp đồng thời.

## 10. SQL, view, ORM và field projection

Không nên dựa hoàn toàn vào việc “lấy tất cả cột rồi mới nhớ lọc”. Trong một số hệ thống, nên giới hạn dữ liệu **ngay tại truy vấn**.

Ví dụ query cấp người học, khi quyền xem thông tin cơ bản đã được xác minh:

```sql
SELECT id, display_name
FROM enrollments
WHERE id = :enrollment_id
  AND tenant_id = :trusted_tenant_id
  AND student_id = :authenticated_user_id;
```

Ví dụ query lấy điểm sau công bố:

```sql
SELECT id, display_name, grade
FROM enrollments
WHERE id = :enrollment_id
  AND tenant_id = :trusted_tenant_id
  AND student_id = :authenticated_user_id
  AND grade_published = TRUE;
```

Hai truy vấn trên phản ánh **hai đường đọc riêng**, không có nghĩa cứ query thứ hai trả 0 hàng là bản ghi không tồn tại. Server nên thiết kế response để không lộ dữ liệu và đảm bảo API contract nhất quán.

### Các biện pháp hỗ trợ ở tầng dữ liệu

- **Column projection:** chỉ lấy cột cần và được phép cho use case, giảm rủi ro log/cache nhầm.
- **Security views:** công bố những cột đã được xét duyệt cho workload cụ thể.
- **Column-level grants:** giới hạn quyền của database user khi kiến trúc hỗ trợ.
- **Row-Level Security (RLS):** chặn truy cập hàng ngoài tenant/owner theo database policy.
- **ORM select/projection:** cấu hình truy vấn rõ ràng, tránh load toàn entity rồi serialize mặc định.
- **Tách bảng nhạy cảm:** dữ liệu như secret, ghi chú riêng hoặc hồ sơ đặc biệt nhạy cảm có thể đặt ở bảng/service với quyền riêng.

**RLS thường bảo vệ hàng, không tự quyết định trường nào được phép trả ra.** Cần kết hợp kiểm soát cột/serializer. Tương tự, column grant của service account không thay thế authorization theo user cuối khi backend phục vụ nhiều người dùng qua một danh tính DB.

### Truy vấn ghi chỉ chạm field được phép

Ví dụ minh họa:

```sql
UPDATE enrollments
SET grade = :new_grade,
    version = version + 1
WHERE id = :enrollment_id
  AND tenant_id = :trusted_tenant_id
  AND course_id = :authorized_course_id
  AND version = :expected_version;
```

Câu SQL chỉ chạm cột `grade` nên không thể vô tình ghi `grade_published` hoặc `tenant_id` bằng payload. Tuy nhiên, **nó chưa kiểm tra đầy đủ role teacher, assignment và grading window**. Các điều kiện đó phải được xác minh trong transaction hoặc cơ chế thực thi nhất quán. Không được coi việc có câu `WHERE tenant_id` là đã hoàn tất mọi kiểm tra quyền.

## 11. Field permission cho GraphQL, JSON lồng nhau và API linh hoạt

### 11.1. GraphQL: client chọn field không có nghĩa được đọc field

Một GraphQL query có thể yêu cầu:

```graphql
query EnrollmentDetail($id: ID!) {
  enrollment(id: $id) {
    id
    displayName
    email
    grade
    internalReviewerNote
  }
}
```

Frontend chỉ hiện `id` và `displayName` không ngăn user gửi query có thêm field nhạy cảm. Resolver hoặc service phải xác minh **quyền trên từng field nhạy cảm** và object/tenant.

Thiết kế có thể dùng resolver-level guards, schema directives được triển khai đúng, authorization trong domain service hoặc projection dựa trên chính sách. Không nên tin rằng field có trong schema đồng nghĩa mọi client được phép truy vấn.

Một hệ thống GraphQL cần định nghĩa rõ hành vi **field bị cấm**: trả lỗi, `null` theo schema hoặc bỏ dữ liệu theo contract. Cần kiểm tra cả nested resolver, DataLoader, caching và introspection/schema exposure theo yêu cầu bảo mật. Introspection giúp biết cấu trúc schema, **không tự cấp quyền đọc giá trị field**.

### 11.2. JSON lồng nhau và mảng

Ví dụ một hồ sơ có cấu trúc:

```json
{
  "profile": {
    "name": "Nguyễn An",
    "contact": {
      "email": "an@example.test",
      "phone": "000-000"
    }
  },
  "grades": [
    {"courseId": "course-7", "score": 8.5}
  ]
}
```

Quyền `profile:read` hoặc `profile:update` có thể quá rộng nếu không phân biệt `profile.contact.email`, `profile.contact.phone` và `grades[*].score`. Field path nên có ngữ nghĩa nhất quán, tránh việc wildcard `profile.*` vô tình bao gồm trường mới như `profile.security.recoveryCodes`.

Với mảng, quyền đọc `grades[*].score` còn cần kiểm tra **từng phần tử theo khóa học/tenant**. Một permission field không hợp lệ nếu phần tử thứ hai thuộc resource khác mà người dùng không được đọc.

### 11.3. PATCH phức tạp và JSON Patch

Với JSON Patch, client có thể gửi:

```json
[
  {"op": "replace", "path": "/displayName", "value": "Tên mới"},
  {"op": "replace", "path": "/gradePublished", "value": true}
]
```

PEP phải validate **mỗi operation và mỗi path**, bao gồm move/copy/remove nếu API hỗ trợ, không chỉ kiểm tra rằng request dùng phương thức PATCH. Đường dẫn chứa ký tự escape, alias, mảng chỉ số và nested key cần được chuẩn hóa trước khi đối chiếu allowlist. Nếu một operation không hợp lệ, không được cập nhật phần còn lại một cách ngoài hợp đồng.

## 12. Dữ liệu dẫn xuất, tìm kiếm, lọc và các kênh rò rỉ gián tiếp

Một trường không xuất hiện trong response vẫn có thể bị suy ra qua **lọc, sắp xếp, phân trang, thống kê, thông báo lỗi hoặc cache**.

### 12.1. Filter/sort theo field bị cấm

Giả sử học viên không được xem điểm trước khi công bố. API không trả `grade` nhưng cho request:

```http
GET /api/enrollments?gradeMin=9
```

Nếu kết quả hiển thị bản ghi của chính người dùng, họ có thể suy ra điểm có lớn hơn hoặc bằng 9. Tương tự, sắp xếp theo điểm hoặc tìm kiếm “ghi chú có từ khóa X” có thể rò rỉ thông tin dù giá trị field không được trả.

**Quyền dùng field trong predicate** cũng phải được xét. Có thể cấm lọc/sort theo field nhạy cảm, chỉ cho thống kê ngưỡng phù hợp hoặc cung cấp output đã được tổng hợp đủ an toàn theo chính sách dữ liệu.

### 12.2. Count, aggregate và dashboard

Các trường như `COUNT(*)`, `AVG(grade)`, phân nhóm theo khoa hoặc thống kê có thể tiết lộ dữ liệu nếu nhóm quá nhỏ hoặc có cách truy vấn nhiều lần để suy ra giá trị cá nhân. **Được xem dashboard không tự cấp quyền đọc mọi số liệu cá nhân**.

Nên phân biệt action `grade:read_individual`, `grade:read_aggregate` và `grade:export_all`. Giới hạn row, nhóm, filter và mức chi tiết theo nhu cầu nghiệp vụ.

### 12.3. Field dẫn xuất cũng cần quyền

Một thuộc tính như `isAtRisk` hoặc `ranking` có thể được tính từ điểm chưa công bố. Dù không trả `grade`, trả `isAtRisk=true` có thể làm lộ thông tin nhạy cảm. Cần phân loại và cấp quyền trên **nghĩa thông tin** của field dẫn xuất, không chỉ trên cột gốc.

### 12.4. Error, audit và telemetry

Không trả `internalReviewerNote` trong JSON nhưng lại ghi toàn bộ record vào log ứng dụng, traces, event bus hoặc thông báo lỗi có thể làm dữ liệu xuất hiện ở những nơi có người xem khác. Cần field-level filtering ở **mọi đường dữ liệu đi ra**, không chỉ response HTTP.

## 13. Masking, redaction và encryption không thay thế authorization

Ba biện pháp thường đi kèm field permission:

| Biện pháp | Mục đích | Điều nó **không** tự giải quyết |
| --- | --- | --- |
| **Masking** | Che bớt giá trị như email/số điện thoại | Phần còn lại có thể vẫn nhạy cảm; không quyết định ai được xem |
| **Redaction** | Loại bỏ/ẩn thông tin bị cấm khỏi output | Không bảo vệ nếu output khác vẫn chứa giá trị |
| **Encryption** | Bảo vệ dữ liệu khi lưu hoặc truyền nếu dùng đúng | Người có đường giải mã vẫn cần authorization theo field/resource |

Một nhân viên hỗ trợ có thể được phép xem email đã mask để xác nhận cuộc gọi nhưng không được đọc email đầy đủ. Khi đó cần hai quyền/đường output có thể kiểm tra, không dựa vào giả định “mask rồi thì ai cũng xem được”.

Giá trị được mã hóa có thể xuất hiện trong database nhưng không có nghĩa đưa ciphertext ra API luôn an toàn. Metadata, khả năng đối chiếu bản mã, khóa và cơ chế giải mã vẫn cần chính sách riêng.

Nếu ứng dụng hỗ trợ field decryption cho một vai trò đặc biệt, nên xem **giải mã/xem plaintext** như một hành động có điều kiện mạnh (mục đích, MFA, audit) thay vì mặc định bất kỳ người nào có `record:read` được giải mã.

## 14. Quyền field trong báo cáo, export, batch và tác vụ nền

Một endpoint `report:export` có thể nhận danh sách cột cần xuất:

```json
{
  "tenantId": "tenant-A",
  "courseIds": ["course-7"],
  "columns": ["displayName", "email", "grade"]
}
```

Không được dùng danh sách `columns` do client cung cấp làm bằng chứng được phép export. Server phải:

1. Xác minh subject và tenant.
2. Xác định action `report:export`, dataset/collection và phạm vi hàng.
3. So sánh từng cột yêu cầu với **allowed export fields** của chủ thể trong context.
4. Áp ràng buộc nguồn dữ liệu, trạng thái công bố, phân công khóa học và quyền riêng tư.
5. Từ chối hoặc giới hạn cột theo API contract, không âm thầm xuất field nhạy cảm.
6. Gắn job với actor, tenant, scope, field list đã duyệt, policy/approval và thời hạn phù hợp.
7. Worker thực thi đúng scope, kiểm tra ủy nhiệm hiện hành hoặc capability giới hạn và bảo vệ file tạo ra bằng action `report:download` riêng.

Quyền đọc một trường trong giao diện **không nhất thiết** cho phép xuất hàng loạt trường đó. Export dễ làm tăng phạm vi truy xuất và khả năng chia sẻ dữ liệu ngoài hệ thống, nên policy có thể yêu cầu điều kiện bổ sung.

### Worker có service account rộng quyền

Service account đôi khi có quyền đọc mọi cột ở tầng DB để vận hành, nhưng không được sử dụng nó để bỏ qua quyền user cuối. Worker nhận `isAuthorized=true` trong payload chưa đủ; cần xác minh phạm vi ủy nhiệm và chặn cột/tài nguyên ngoài quyền, tránh lỗi **confused deputy**.

### Kiểm tra file kết quả

Ngay cả khi file được tạo đúng, endpoint download phải kiểm tra người tải, tenant, owner/capability và trạng thái quyền. File không nên được đặt ở URL đoán được hoặc public storage vô tình cho phép người khác truy cập. Nếu dùng signed URL, cần quản lý TTL, phạm vi, khả năng thu hồi và cache theo độ nhạy dữ liệu.

## 15. Các lỗi bảo mật thường gặp

### 15.1. Excessive data exposure

Controller trả nguyên object sau khi xác minh role viewer. Response chứa `internalReviewerNote`, `email` hoặc field mới thêm trong DB. **Khắc phục:** serializer/projection allowlist theo quyền và test các field không được phép xuất hiện.

### 15.2. Mass assignment / overposting

Endpoint `PATCH /profile` nhận toàn bộ body, người dùng thêm `isAdmin=true` hoặc `tenantId=B`. **Khắc phục:** schema runtime chỉ cho field được phép, action quản trị riêng và guard khi ghi.

### 15.3. Field permission có nhưng bỏ qua tenant/object

User được quyền đọc field `grade` của một học viên trong course phụ trách, nhưng API cho đổi enrollment ID của tenant B. **Khắc phục:** field check phải đi cùng object-level và tenant check; đây có thể là BOLA/IDOR.

### 15.4. Nhầm quyền đọc với quyền ghi

Người được đọc `grade` cũng được sửa `grade` vì middleware chỉ kiểm tra `canAccessGrade`. **Khắc phục:** action đọc, ghi, công bố và export phải được phân biệt.

### 15.5. Quyền của client/UI thay cho server

Frontend ẩn cột email hoặc vô hiệu hóa input điểm, nhưng REST/GraphQL vẫn trả và cập nhật field qua request tự tạo. **Khắc phục:** PEP tại backend, resolver, serializer và repository.

### 15.6. Nested field bị bỏ sót

DTO top-level được lọc, nhưng object lồng nhau như `user.profile.contacts` hoặc `course.students[*].email` vẫn bị trả nguyên. **Khắc phục:** policy/serializer cho nested schema và từng phần tử resource.

### 15.7. Masking sai mục đích

Support agent được xem email đã che, nhưng response cùng lúc chứa `emailHash` hoặc liên kết tra cứu để tái dựng email. **Khắc phục:** review toàn bộ các trường liên quan và đường tiết lộ gián tiếp, không xem masking là quyền công khai.

### 15.8. Policy cache không gắn field/action/context

Một `Permit` cho `enrollment:read_field:displayName` bị dùng lại cho `grade`; hoặc policy của tenant A bị áp vào tenant B. **Khắc phục:** cache key và invalidation phải xét subject/action/field/resource/tenant/conditions/policy version.

### 15.9. Schema mới làm lộ dữ liệu

Thêm cột `medicalAccommodationNote` (ví dụ dữ liệu rất nhạy cảm) vào entity, serializer tự động trả mọi property. **Khắc phục:** policy-review khi thêm field, deny-by-default với field mới và test snapshot/contract ở các endpoint.

### 15.10. Kiểm tra trước nhưng không giữ guard lúc ghi

Teacher còn quyền chấm khi PDP trả Permit, sau đó bị thu hồi phân công trước transaction ghi. **Khắc phục:** revalidate hoặc guard nhất quán ở điểm commit, xử lý TOCTOU, không dùng role cache cũ ngoài cam kết thu hồi.

## 16. Audit và kiểm tra quyền hiệu lực cấp trường

Audit nên giúp trả lời **ai đã yêu cầu đọc hoặc thay đổi trường nào**, trên đối tượng/tenant nào, theo policy nào và thao tác có thực sự xảy ra không.

Ví dụ một bản ghi cập nhật điểm:

```json
{
  "timestamp": "2026-11-28T09:00:00Z",
  "actorId": "teacher-9",
  "tenantId": "tenant-A",
  "resourceType": "enrollment",
  "resourceId": "enrollment-42",
  "action": "enrollment:grade",
  "affectedFields": ["grade"],
  "authorizationDecision": "Permit",
  "executionOutcome": "Applied",
  "policyVersion": "field-policy-v6",
  "traceId": "req-abc123"
}
```

Đây là dữ liệu minh họa. **Không nên log nguyên giá trị grade, email hoặc private note** nếu không cần thiết và không có quyền/biện pháp bảo vệ tương ứng. Đối với các thao tác nhạy cảm, có thể cần lưu thay đổi giá trị trong kho audit chuyên biệt có kiểm soát và chính sách giữ dữ liệu, thay vì đưa payload đầy đủ vào log ứng dụng phổ thông.

Phân biệt:

- **Authorization decision:** `Permit`, `Deny` hoặc không thể xác minh.
- **Effective field scope:** trường nào được phép thao tác.
- **Execution outcome:** `Applied`, `Conflict`, `Rejected` hoặc thất bại.
- **Policy/source:** phiên bản policy, membership, role và context phù hợp.

Một quyết định `Permit` không đồng nghĩa transaction đã commit; nếu version thay đổi, audit cần phản ánh xung đột, không báo thành công.

## 17. Kiểm thử field-level permission theo ma trận

Giả định policy phần 7–9, giảng viên được phân công `course-7` ở tenant A và học viên An sở hữu `enrollment-42`. Điểm chưa công bố.

| Subject | Action/field | Resource/context | Kỳ vọng |
| --- | --- | --- | --- |
| An, student tenant A | Đọc `displayName` | Enrollment của An | `Permit` |
| An, student tenant A | Đọc `email` | Enrollment của An | `Permit` |
| An, student tenant A | Đọc `grade` | `gradePublished=false` | `Deny` hoặc field bị ẩn |
| An, student tenant A | Đọc `grade` | `gradePublished=true` | `Permit` |
| An, student tenant A | Đọc `internalReviewerNote` | Enrollment của An | `Deny` |
| Teacher được giao course | Đọc `grade` | Enrollment trong course được phân công | `Permit` |
| Teacher được giao course | Đọc `email` | Cùng enrollment | `Deny` theo policy ví dụ |
| Teacher không được giao course | Đọc `grade` | Enrollment cùng tenant, course khác | `Deny` |
| Teacher được giao course | Ghi `grade` | Cửa sổ chấm đang mở | `Permit` nếu payload hợp lệ |
| Teacher được giao course | Ghi `gradePublished` | Endpoint `enrollment:grade` | `Deny`/schema reject |
| Teacher được giao course | Ghi `tenantId` | Cùng endpoint | `Deny`/schema reject |
| Teacher tenant A | Đọc/ghi `grade` | Enrollment tenant B | `Deny` |
| Tenant admin A | Đọc `internalReviewerNote` | Không có permission riêng | `Deny` |
| Anonymous | Đọc bất kỳ enrollment riêng tư | Bất kỳ | Không được truy cập |
| Role teacher vừa bị thu hồi | Ghi `grade` | Token/decision cache cũ | Từ chối theo hiệu lực thu hồi |

### 17.1. Unit test cho PDP/serializer và schema

```ts
expect(canReadField(student, unpublishedOwnRecord, "grade"))
  .toBe(false);

expect(canReadField(student, publishedOwnRecord, "grade"))
  .toBe(true);

expect(canReadField(assignedTeacher, record, "internalReviewerNote"))
  .toBe(true);

expect(canReadField(assignedTeacher, record, "email"))
  .toBe(false);

expect(parseGradePatch({ grade: 8.5 })).toEqual({ grade: 8.5 });
expect(parseGradePatch({ grade: 8.5, gradePublished: true }))
  .toBeNull();

expect(parseGradePatch({ grade: 999 })).toBeNull();
```

Các biến `student`, `assignedTeacher` và `record` là fixture của test; cần kiểm tra thêm membership tenant, assignment và trạng thái dữ liệu. Test cả `undefined`/`null`, field mới, field nested và các kiểu JSON bất thường.

### 17.2. Integration test cho PEP

```text
Given: An là học viên tenant A, grade chưa công bố
When:  An GET /enrollments/enrollment-42
Then:  response chứa id/displayName/email đã được phép
And:   không có grade hoặc internalReviewerNote
And:   không rò qua nested object, log hoặc cache người dùng khác

Given: Teacher của course-7 trong A, kỳ chấm còn mở
When:  Teacher PATCH /enrollments/enrollment-42/grade với {"grade":8.5}
Then:  chỉ grade thay đổi trong database
And:   tenantId, studentId, gradePublished, internalReviewerNote giữ nguyên

Given: Teacher gửi thêm gradePublished=true cùng payload grade
When:  Gọi endpoint grade
Then:  request bị reject hoặc field bị xử lý theo contract không được lưu
And:   gradePublished vẫn không đổi

Given: Teacher của tenant A đoán ID enrollment thuộc tenant B
When:  Teacher gọi API đọc hoặc ghi điểm
Then:  API từ chối/che giấu object
And:   không trả field hay thay đổi bản ghi tenant B

Given: Teacher bị thu hồi assignment ngay trước transaction ghi
When:  Request đã từng được Permit cố commit grade
Then:  guard không cho ghi trái quyền
And:   không phát event GradeUpdated

Given: GraphQL query chọn cả internalReviewerNote dù UI không hiện
When:  Học viên gửi query
Then:  resolver không tiết lộ field nhạy cảm
```

### 17.3. Kiểm thử các đường rò rỉ gián tiếp

Ngoài unit và API thông thường, nên kiểm tra:

1. **Filter/sort:** người không được đọc điểm không thể suy ra điểm chưa công bố qua `gradeMin` hoặc sắp xếp theo điểm.
2. **Aggregate:** báo cáo nhóm nhỏ, count, dashboard và export không làm lộ giá trị cá nhân ngoài quyền.
3. **Cache:** response của teacher không bị tái dùng cho student; khóa cache cần xét subject, role/tenant, policy và field scope.
4. **Batch:** mọi phần tử và field trong bulk request đều được đánh giá đúng, không chỉ phần tử đầu.
5. **Schema evolution:** thêm field nhạy cảm mới vào entity không tự xuất hiện trong REST/GraphQL/CSV.
6. **Job nền:** worker dùng đúng tenant/field list đã được duyệt, kể cả khi service account có quyền DB rộng.
7. **Error/log/event:** không có private field trong stack trace, telemetry, webhooks hoặc message gửi nhầm đối tượng.
8. **Thu hồi quyền:** role/assignment mất hiệu lực được tôn trọng tại serialization và transaction ghi.
9. **PDP/PIP lỗi:** thiếu chính sách hoặc thuộc tính thiết yếu thì không tự trả đầy đủ field hoặc cho ghi.
10. **Field alias/nested:** JSON Patch path, GraphQL alias và nested key không vượt allowlist.

**Tiêu chí thành công:** test không chỉ so HTTP status; còn phải kiểm tra chính xác **những field xuất hiện trong response**, **những cột thật sự thay đổi**, dữ liệu trên file export và mọi side effect.

## 18. Bài tập thực hành

Một nền tảng học tập có các trường:

```text
Enrollment:
  id, tenantId, courseId, studentId,
  displayName, email,
  grade, gradePublished,
  internalReviewerNote, version
```

Các vai trò:

- `student`: xem dữ liệu cơ bản của chính mình, email của mình và điểm sau công bố.
- `teacher`: được giao khóa học, chấm điểm khi kỳ chấm đang mở, xem thông tin cần thiết để đánh giá.
- `support_agent`: chỉ xem bản thông tin liên hệ được che theo vụ việc được giao.
- `tenant_admin`: quản lý membership/cài đặt tenant, không mặc định đọc điểm hoặc ghi chú nội bộ.

Hãy làm các bước:

1. **Lập ma trận quyền:** với từng field, ghi rõ role nào được đọc/ghi, điều kiện owner/assignment, tenant, trạng thái công bố và thời hạn.
2. **Thiết kế action catalog:** `enrollment:read`, `enrollment:read_field:grade`, `enrollment:grade`, `grade:publish`, `report:export` và `report:download`; chỉ rõ vì sao một action `enrollment:update` tổng quát có thể nguy hiểm.
3. **Thiết kế response DTO:** student không được thấy `internalReviewerNote`; teacher không tự động nhận email; support chỉ nhận email đã mask khi có vụ việc hợp lệ.
4. **Thiết kế PATCH an toàn:** chỉ nhận `grade` ở endpoint chấm; bác bỏ `gradePublished`, `tenantId`, `studentId` và field chưa khai báo.
5. **Bảo vệ truy vấn:** thêm row/tenant filter, field projection và chính sách export riêng; kiểm tra GraphQL nested field, filter và aggregate.
6. **Viết kiểm thử:** ít nhất tám ca gồm điểm chưa công bố, sai tenant, teacher chưa được giao, mass assignment, GraphQL, export CSV, token role cũ và race condition tại transaction ghi.
7. **Audit:** thiết kế record phân biệt actor, resource, field được truy cập/sửa, decision, policy version và outcome mà không log nguyên dữ liệu nhạy cảm.

**Tự đánh giá:** Một giảng viên được phép đọc bản ghi enrollment của course mình phụ trách, nhưng API trả luôn `email` và `internalReviewerNote` dù hai field đó không có trong nhu cầu được duyệt. Lỗi nằm ở đâu? **Object-level authorization đã được thực hiện nhưng field-level enforcement bị thiếu**. Server cần projection/serializer kiểm tra field và giới hạn truy vấn/output theo chính sách, không chỉ ẩn cột trên giao diện.

## Ghi nhớ

**Permission theo data field** là kiểm soát chính xác **ai được đọc, ghi, công bố, tìm kiếm hoặc xuất từng trường dữ liệu** trên một resource cụ thể. Quyền cấp trường không thay thế quyền theo action, object hoặc tenant: chúng phải phối hợp trong quyết định **subject–action–resource–context**. RBAC đưa ra tập quyền cơ bản, ABAC và quan hệ owner/assignment thu hẹp phạm vi; PEP tại server phải áp **response allowlist/projection**, **input allowlist** và **guard khi ghi**, đồng thời bảo vệ GraphQL, nested JSON, báo cáo, cache, log và job nền. Chỉ khi kiểm thử chứng minh **field trái quyền không bị trả ra hoặc ghi vào dữ liệu** thì cơ chế phân quyền theo trường mới thực sự có hiệu lực.
