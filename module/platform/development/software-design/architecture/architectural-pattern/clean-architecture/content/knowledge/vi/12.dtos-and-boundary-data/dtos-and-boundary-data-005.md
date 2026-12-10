# Xác định vị trí ánh xạ giữa DTO, Value Object, entity và view model

## 1. Một tính năng, nhiều hình dạng dữ liệu

Trong một nền tảng học tập, người học nhấn **Đăng ký khóa học**. Trên đường đi, cùng một ý định nghiệp vụ có thể xuất hiện dưới nhiều hình dạng:

1. Trình duyệt gửi JSON như `{"courseId":"course-9"}`.
2. HTTP controller xác định người học đang đăng nhập và tạo một **command** cho use case.
3. Use case chuyển ID thô thành **Value Object**, tra cứu khóa học và áp dụng quy tắc.
4. **Entity** biểu diễn một lượt đăng ký có danh tính, trạng thái và hành vi riêng.
5. Adapter database chuyển entity thành các cột như `student_id`, `course_id`, `status_code`, `created_at`.
6. Use case trả một **response DTO** mô tả kết quả đăng ký.
7. Presenter chuyển DTO thành **view model** phù hợp với API, giao diện hoặc CLI.

Nếu gửi thẳng JSON đến ORM rồi trả lại chính object ORM cho trình duyệt, ban đầu ta có thể viết ít code. Nhưng giao diện sẽ biết tên cột, domain sẽ phụ thuộc cách lưu trữ, và thay đổi bảng dữ liệu có thể kéo theo thay đổi hợp đồng công khai. Một số trường nội bộ, như phiên bản đồng thời hoặc thông tin kiểm toán, còn có nguy cơ bị lộ.

Trong **Clean Architecture**, việc ánh xạ dữ liệu không đơn thuần là chuyển tên trường. Nó xác định **ai sở hữu ý nghĩa, ai kiểm tra tính hợp lệ, ai được phép nhìn thấy dữ liệu nào và thay đổi công nghệ ảnh hưởng đến đâu**.

Bài học thuộc chương **DTO và dữ liệu biên**, tập trung đúng câu hỏi: **nên ánh xạ giữa DTO, Value Object, entity và view model ở vị trí nào?**

Sau bài học, bạn có thể:

- Phân biệt wire DTO, application command/result, domain value object/entity, persistence record và view model.
- Đặt từng phép ánh xạ tại đúng inbound adapter, application boundary, persistence adapter hoặc presenter.
- Ngăn kiểu HTTP, ORM, SDK và thành phần UI đi ngược Dependency Rule.
- Bảo vệ invariant, quyền truy cập, dữ liệu nhạy cảm và tính nhất quán khi chuyển đổi.
- Viết test cho mapper, use case, presenter và ranh giới kiến trúc.
- Tái cấu trúc hệ thống đang truyền trực tiếp entity/ORM record xuyên nhiều tầng.

Những quy tắc đăng ký dùng trong ví dụ là giả định minh họa, không phải chính sách mặc định của mọi nền tảng học tập.

## 2. Tên gọi giống nhau nhưng trách nhiệm khác nhau

**DTO (Data Transfer Object)** là đối tượng dữ liệu dùng để mang thông tin qua một ranh giới. DTO thường không chứa hành vi nghiệp vụ phức tạp. Tuy nhiên, cụm từ “DTO” được dùng cho nhiều ranh giới khác nhau, nên cần nói rõ **DTO của ai**.

| Loại dữ liệu | Mục tiêu | Ví dụ | Vị trí thường sở hữu |
| --- | --- | --- | --- |
| **HTTP / wire request DTO** | Biểu diễn input theo giao thức công khai | JSON có `courseId` | Inbound adapter / API contract |
| **Application command / input DTO** | Biểu diễn yêu cầu thực hiện một use case | `SubmitEnrollmentCommand` | Application |
| **Value Object** | Biểu diễn giá trị miền có ngữ nghĩa và invariant | `CourseId`, `Money`, `EnrollmentWindow` | Domain |
| **Entity** | Biểu diễn đối tượng có danh tính và hành vi vòng đời | `Enrollment`, `Course` | Domain |
| **Persistence record / ORM model** | Biểu diễn cách lưu và đọc dữ liệu | `enrollment_id`, `created_at`, `version` | Outbound persistence adapter |
| **Application response DTO** | Mô tả kết quả use case độc lập kênh | `EnrollmentReceipt`, `created`, `conflict` | Application |
| **View model / API response** | Cung cấp đúng dữ liệu cho UI hoặc client | `submittedAt` dạng ISO, `message` | Presenter / outbound presentation adapter |
| **Integration message DTO** | Giao tiếp với dịch vụ khác theo schema/version | `EnrollmentCreatedV1` | Message adapter / hợp đồng tích hợp |

Không nên coi một kiểu `EnrollmentDto` duy nhất là hợp đồng của mọi tầng. “DTO” không bảo đảm kiểu đó tự động an toàn khi đi qua domain, database và giao diện.

### 2.1. Value Object không chỉ là DTO có constructor

Value Object như `CourseId` có điều kiện tạo và quy tắc bình đẳng theo giá trị. Hai `CourseId` cùng mã được xem là cùng giá trị miền. Nó có thể chứa method như `equals()`, nhưng không nên biết JSON HTTP hay Prisma.

### 2.2. Entity không phải record của database

Entity `Enrollment` có danh tính, trạng thái, invariant và những hành vi như `approve()` hoặc `cancel()`. Một bản ghi `enrollments` của database có thể có cùng tên nhưng mang thêm cột kỹ thuật, lazy relations và cơ chế quản lý transaction. Hai đối tượng ấy không nhất thiết là cùng một class.

### 2.3. View model không nhất thiết là toàn bộ domain model

Màn hình “Đăng ký thành công” có thể chỉ cần mã đăng ký, tên khóa học, ngày gửi và thông điệp. Nó không cần toàn bộ dữ liệu nội bộ của Enrollment, càng không cần các field dùng cho kiểm soát đồng thời hoặc xác thực.

## 3. Sơ đồ luồng ánh xạ và hướng phụ thuộc

~~~mermaid
flowchart LR
    HTTP["HTTP / CLI / Message<br/>Inbound Adapter"] -->|"parse + map"| CMD["Application<br/>Command DTO"]
    CMD --> UC["SubmitEnrollment<br/>Use Case"]
    UC -->|"tạo / dùng"| VO["Value Object<br/>CourseId, StudentId"]
    UC -->|"gọi hành vi"| ENTITY["Domain Entity<br/>Course, Enrollment"]
    UC -->|"gọi interface"| PORT["Repository / Registrar<br/>Outbound Port"]
    DBAD["Persistence Adapter"] -.->|"implements"| PORT
    DBAD <-->|"map entity ↔ row"| DB[("Database / ORM")]
    UC -->|"result DTO"| RESULT["Application Result"]
    RESULT -->|"presenter map"| VIEW["View Model<br/>JSON / CLI / UI"]
~~~

**Mũi tên luồng dữ liệu** không luôn trùng với **mũi tên phụ thuộc mã nguồn**. Dữ liệu trả về từ database đi vào ứng dụng, nhưng code ở application vẫn **không được import** adapter PostgreSQL. Adapter phụ thuộc interface ở vùng trong.

Có thể ghi nhớ ba câu:

1. **Vào hệ thống:** adapter hiểu giao thức và chuyển sang dữ liệu có nghĩa với use case.
2. **Trong lõi:** application điều phối; domain sở hữu giá trị, bất biến và hành vi nghiệp vụ.
3. **Ra hệ thống:** adapter và presenter chuyển dữ liệu có nghĩa của ứng dụng thành định dạng mà bên ngoài yêu cầu.

Tại mọi ranh giới, bên **gần nguồn dữ liệu kỹ thuật** thường thực hiện chuyển đổi ra/vào định dạng kỹ thuật. Không ép entity/domain biết các trường như `req.body`, `@Column`, `JSON.stringify` hay HTTP status.

## 4. Bảng quyết định: ánh xạ ở đâu?

| Phép ánh xạ | Chủ thể phù hợp | Vì sao? |
| --- | --- | --- |
| HTTP body → dữ liệu đã parse | **Inbound HTTP adapter** | Biết JSON, route, HTTP schema và lỗi 400 |
| Identity xác thực → actor trong command | **Inbound adapter**, use case kiểm tra quyền | Không tin actor do client tự khai |
| Input DTO → Value Object | **Use case hoặc adapter sát boundary**, factory miền kiểm invariant | Giữ validation miền tập trung |
| Value Object + dữ kiện → entity mới | **Factory/entity của domain** được use case gọi | Không tạo entity ở trạng thái sai |
| Database row → entity | **Persistence mapper trong outbound adapter**, dùng factory/restore của domain | ORM/schema không lan vào domain |
| Entity → DB insert/update values | **Persistence mapper trong adapter** | Domain không biết tên cột/transaction |
| Entity → application response DTO | **Application mapper/use case** | Chọn dữ kiện nghiệp vụ cần công bố |
| Application DTO → HTTP/API view model | **Presenter/HTTP adapter** | Chọn schema, định dạng ngày, status code, localization |
| Application DTO → CLI text | **CLI presenter** | Kênh có cách trình bày khác |
| Domain event → message schema versioned | **Message adapter / integration mapper** | Giữ schema broker độc lập domain |
| Query read model → view DTO | **Query adapter + presenter**, khi không cần domain transition | Tránh tải aggregate quá mức, vẫn kiểm quyền |

**Không phải lúc nào cũng cần một class mapper riêng.** Một phép chuyển ba trường có thể nằm trong private function của adapter. Mapper đáng được tách ra khi có nhiều nhánh, schema phức tạp, được dùng lại hợp lý hoặc cần contract test riêng.

## 5. Quy tắc đầu tiên: dữ liệu bên ngoài chưa đáng tin

`type HttpEnrollBody = { courseId: string }` là **mô tả tĩnh** trong TypeScript. Dữ liệu từ `JSON.parse()`, HTTP request hoặc database vẫn có thể là `null`, số, chuỗi rỗng hoặc object không đúng cấu trúc.

Không an toàn:

~~~typescript
type HttpEnrollBody = { courseId: string };

// Chỉ ép kiểu, không thực hiện kiểm tra runtime.
const body = JSON.parse(rawJson) as HttpEnrollBody;
const courseId = body.courseId.toLowerCase();
~~~

Nếu body là `{"courseId": 42}`, thao tác trên có thể lỗi ở runtime. Việc JavaScript cho phép ép kiểu không có nghĩa dữ liệu đã hợp lệ.

### 5.1. Phân biệt ba lớp validation

| Lớp | Kiểm tra gì? | Ví dụ |
| --- | --- | --- |
| **Transport / structural validation** | Body là object? Field đúng kiểu? Schema có bắt buộc field này không? | `courseId` phải là chuỗi |
| **Domain value validation** | Giá trị đó có ý nghĩa hợp lệ trong miền? | Mã khóa học theo quy tắc `CourseId` |
| **Business authorization / policy** | Actor có quyền và trạng thái hiện tại cho phép làm việc không? | Người học chỉ tự đăng ký; khóa học đã công bố |

Không thay điều kiện nghiệp vụ bằng một regex ở controller. Cũng không buộc domain nhận toàn bộ Express request chỉ để kiểm tra một ID.

### 5.2. Chuẩn hóa chỉ khi miền cho phép

Ví dụ, trim và chuyển mã khóa học về chữ thường chỉ hợp lý nếu ID được xác nhận **không phân biệt hoa–thường**. Nếu ID phân biệt chữ hoa thì phép lowercase làm thay đổi danh tính. Việc mapper “tiện tay sửa dữ liệu” có thể tạo lỗi nghiệp vụ rất khó phát hiện.

**Nguyên tắc:** adapter xác minh hình dạng và giao thức; factory value object bảo vệ ngữ nghĩa; use case/domain policy bảo vệ quyền và quy tắc hành động.

## 6. Inbound mapper: HTTP request → application command

Giả sử API nhận:

~~~json
{
  "courseId": "course-9"
}
~~~

Không lấy `studentId` do client tự khai làm chủ thể đăng ký nếu đây là luồng **người học tự đăng ký**. Actor phải đến từ token/session đã được xác thực bởi inbound adapter.

### 6.1. Định nghĩa wire input và application command riêng

~~~typescript
// application/enrollment/submit-contracts.ts
export type SubmitEnrollmentCommand = Readonly<{
  actorStudentId: string;
  courseId: string;
}>;

// adapters/http/enroll-http-types.ts
export type HttpEnrollBody = Readonly<{
  courseId: string;
}>;
~~~

Hai kiểu có thể giống về số lượng field, nhưng chúng có **nguồn tin cậy và lý do thay đổi khác nhau**. API có thể đổi tên field thành `course_id` trong một phiên bản mới; command phía trong không nhất thiết phải đổi.

### 6.2. Kiểm tra runtime ở adapter

~~~typescript
// adapters/http/parse-enroll-body.ts
type ParsedBody =
  | { ok: true; value: { courseId: string } }
  | { ok: false; code: "INVALID_REQUEST" };

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" &&
    value !== null &&
    !Array.isArray(value);
}

export function parseEnrollBody(raw: unknown): ParsedBody {
  if (!isRecord(raw)) return { ok: false, code: "INVALID_REQUEST" };

  if (typeof raw.courseId !== "string" || raw.courseId.trim() === "") {
    return { ok: false, code: "INVALID_REQUEST" };
  }

  return {
    ok: true,
    value: { courseId: raw.courseId }
  };
}
~~~

Mapper không tự kiểm tra Course có tồn tại hay còn mở. Đó là nghiệp vụ cần dữ kiện miền, nằm ở use case và domain policy.

### 6.3. Gắn actor tin cậy vào command

~~~typescript
// adapters/http/submit-enrollment-controller.ts
import type { SubmitEnrollmentCommand } from
  "../../application/enrollment/submit-contracts";

type RequestContext = Readonly<{
  body: unknown;
  authenticatedStudentId: string | null;
}>;

export function mapHttpToCommand(
  context: RequestContext
):
  | { ok: true; command: SubmitEnrollmentCommand }
  | { ok: false; code: "UNAUTHENTICATED" | "INVALID_REQUEST" } {
  if (!context.authenticatedStudentId) {
    return { ok: false, code: "UNAUTHENTICATED" };
  }

  const parsed = parseEnrollBody(context.body);
  if (!parsed.ok) return { ok: false, code: "INVALID_REQUEST" };

  return {
    ok: true,
    command: {
      actorStudentId: context.authenticatedStudentId,
      courseId: parsed.value.courseId
    }
  };
}
~~~

`authenticatedStudentId` chỉ đáng tin khi middleware/adapter đã xác minh token và kiểm tra đối tượng có phiên hợp lệ. Kiểu dữ liệu không thể tự chứng minh một chuỗi thực sự đã được xác thực. Use case có thể cần thêm authorization policy khi cho phép đăng ký hộ.

**Vị trí ánh xạ:** function trên nằm ở **HTTP adapter** vì nó biết những thông tin chỉ HTTP boundary có: body và identity từ authentication.

## 7. Application command → Value Object

Đối với miền, `"course-9"` không chỉ là một string ngẫu nhiên: nó là mã khóa học có quy tắc riêng. Value object có thể chặn dữ liệu rỗng và định dạng sai ngay khi tạo.

~~~typescript
// domain/identifiers.ts
export class InvalidIdentifier extends Error {
  constructor(public readonly code: string) {
    super(code);
  }
}

export class CourseId {
  private constructor(public readonly value: string) {
    if (!/^course-[a-z0-9]{1,24}$/.test(value)) {
      throw new InvalidIdentifier("INVALID_COURSE_ID");
    }
    Object.freeze(this);
  }

  static from(raw: unknown): CourseId {
    if (typeof raw !== "string") {
      throw new InvalidIdentifier("INVALID_COURSE_ID");
    }
    return new CourseId(raw);
  }

  equals(other: CourseId): boolean {
    return this.value === other.value;
  }
}

export class StudentId {
  private constructor(public readonly value: string) {
    if (!/^student-[a-z0-9]{1,24}$/.test(value)) {
      throw new InvalidIdentifier("INVALID_STUDENT_ID");
    }
    Object.freeze(this);
  }

  static from(raw: unknown): StudentId {
    if (typeof raw !== "string") {
      throw new InvalidIdentifier("INVALID_STUDENT_ID");
    }
    return new StudentId(raw);
  }

  equals(other: StudentId): boolean {
    return this.value === other.value;
  }
}
~~~

Định dạng trong ví dụ là **quy ước giả định của miền**; hệ thống thật có thể dùng UUID hoặc định dạng khác. Không nên tự suy luận regex từ tên bảng.

Use case có thể gọi:

~~~typescript
const studentId = StudentId.from(command.actorStudentId);
const courseId = CourseId.from(command.courseId);
~~~

Từ thời điểm này, domain và outbound port nhận các khái niệm có nghĩa thay vì chuỗi chưa được xác minh.

### Factory thuộc domain; ai gọi factory?

Có hai lựa chọn thông dụng:

**Phương án A — HTTP adapter tạo Value Object:** controller parse JSON, gọi `CourseId.from` rồi đưa `CourseId` vào command. Điểm mạnh là use case nhận dữ liệu miền hợp lệ. Đổi lại, mọi entry point phải biết cách tạo VO, và HTTP boundary phải xử lý domain error.

**Phương án B — use case tạo Value Object:** controller chỉ parse cấu trúc, command chứa string; use case gọi factory. Điểm mạnh là nhiều adapter dùng cùng quy trình kiểm tra miền. Trong bài, các ví dụ chính dùng **phương án B**.

Cả hai đều có thể tuân thủ Dependency Rule vì adapter/application được phép phụ thuộc domain. Điều không được làm là để domain import HTTP DTO, request parser hoặc ORM.

## 8. Entity: không được khôi phục bằng cách gán field tùy ý

Một lượt đăng ký có **danh tính** và **vòng đời**. Entity phải bảo vệ invariant khi tạo và khi khôi phục dữ liệu đã lưu.

~~~typescript
// domain/enrollment.ts
import { CourseId, StudentId } from "./identifiers";

export type EnrollmentStatus = "PENDING" | "ACTIVE" | "CANCELLED";

export type EnrollmentSnapshot = Readonly<{
  id: string;
  studentId: string;
  courseId: string;
  status: EnrollmentStatus;
  submittedAtMs: number;
}>;

export class EnrollmentRuleError extends Error {
  constructor(public readonly code: string) {
    super(code);
  }
}

function validInstant(value: unknown): value is number {
  return typeof value === "number" &&
    Number.isSafeInteger(value) &&
    value >= 0 &&
    value <= 8_640_000_000_000_000;
}

export class Enrollment {
  #status: EnrollmentStatus;

  private constructor(
    public readonly id: string,
    public readonly studentId: StudentId,
    public readonly courseId: CourseId,
    public readonly submittedAtMs: number,
    status: EnrollmentStatus
  ) {
    if (!/^enr-[a-z0-9]{1,32}$/.test(id)) {
      throw new EnrollmentRuleError("INVALID_ENROLLMENT_ID");
    }
    if (!validInstant(submittedAtMs)) {
      throw new EnrollmentRuleError("INVALID_SUBMITTED_AT");
    }
    if (!["PENDING", "ACTIVE", "CANCELLED"].includes(status)) {
      throw new EnrollmentRuleError("INVALID_STATUS");
    }
    this.#status = status;
    Object.freeze(this);
  }

  static submit(input: {
    id: string;
    studentId: StudentId;
    courseId: CourseId;
    submittedAtMs: number;
  }): Enrollment {
    return new Enrollment(
      input.id, input.studentId, input.courseId,
      input.submittedAtMs, "PENDING"
    );
  }

  static restore(snapshot: EnrollmentSnapshot): Enrollment {
    return new Enrollment(
      snapshot.id,
      StudentId.from(snapshot.studentId),
      CourseId.from(snapshot.courseId),
      snapshot.submittedAtMs,
      snapshot.status
    );
  }

  get status(): EnrollmentStatus {
    return this.#status;
  }

  approve(): void {
    if (this.#status !== "PENDING") {
      throw new EnrollmentRuleError("APPROVAL_NOT_ALLOWED");
    }
    this.#status = "ACTIVE";
  }

  toSnapshot(): EnrollmentSnapshot {
    return {
      id: this.id,
      studentId: this.studentId.value,
      courseId: this.courseId.value,
      status: this.#status,
      submittedAtMs: this.submittedAtMs
    };
  }
}
~~~

Các điểm quan trọng:

- `submit()` chỉ tạo đăng ký mới ở trạng thái `PENDING`.
- `restore()` đi qua constructor bảo vệ invariant, không cho ORM tùy ý điền private state.
- `approve()` thực thi guard chuyển trạng thái.
- `toSnapshot()` trả **dữ liệu thuần** để mapper lưu trữ có thể sử dụng; nó không trả trực tiếp một object ORM.
- `#status` là private field ở runtime, còn `Object.freeze(this)` hạn chế gán lại các public identity field. Domain vẫn có thể thay private field bằng hành vi hợp lệ.

**Giới hạn minh họa:** `restore(snapshot: EnrollmentSnapshot)` vẫn cần input đã được **parse và kiểm tra kiểu ở runtime** từ adapter. Chỉ ép một JSON `as EnrollmentSnapshot` là không đủ. Constructor đã kiểm tra trạng thái, timestamp và ID nhưng hệ thống thực tế có thể có thêm invariant liên quan nhiều trường.

### Vì sao không truyền entity trực tiếp cho giao diện?

Entity có các method, private field, invariant và có thể chứa dữ liệu không cần công bố. Nếu serialize tùy tiện, JSON có thể bị mất method, thiếu trường private, phụ thuộc cấu trúc class hoặc tiết lộ quá nhiều dữ kiện. Tạo **application response DTO** rồi ánh xạ qua presenter cho phép kiểm soát chính xác dữ liệu được trả.

## 9. Persistence record khác domain snapshot

Database có thể lưu một bản ghi như sau:

~~~text
enrollments
------------
enrollment_id       = "enr-42"
student_id          = "student-7"
course_id           = "course-9"
status_code         = "PENDING"
submitted_at        = 2026-12-10T09:30:00.000Z
row_version         = 5
created_by_job      = NULL
~~~

Cấu trúc này phục vụ lưu trữ:

- Tên trường dạng `snake_case` theo schema database.
- `submitted_at` là timestamp do driver trả ở dạng `Date`.
- `row_version` hỗ trợ optimistic concurrency.
- `created_by_job` là metadata hạ tầng/kiểm toán.

Entity không cần có trường `row_version` nếu version chỉ là phương tiện kiểm soát ghi. Application có thể nhận version như metadata của kết quả repository: `{ entity, version }`.

### 9.1. Vị trí mapper: bên trong persistence adapter

~~~mermaid
flowchart LR
    APP["Application<br/>EnrollmentRepository Port"] -->|"load / save"| AD["Persistence Adapter"]
    AD --> ROW["DB Row / ORM Model"]
    ROW -->|"map + validate"| SNAP["EnrollmentSnapshot"]
    SNAP -->|"Enrollment.restore"| ENT["Domain Enrollment"]
    ENT -->|"toSnapshot"| SNAP
    SNAP -->|"map columns"| ROW
~~~

**Không đặt** `fromPrismaEnrollment()` trong entity nếu việc đó buộc domain import kiểu Prisma. Ngược lại, `PostgresEnrollmentMapper` ở adapter được phép import `Enrollment` vì dependency hướng **từ ngoài vào trong**.

### 9.2. Mapper đọc: row → entity

~~~typescript
// adapters/persistence/enrollment-mapper.ts
import {
  Enrollment,
  EnrollmentStatus
} from "../../domain/enrollment";

type EnrollmentRow = Readonly<{
  enrollment_id: unknown;
  student_id: unknown;
  course_id: unknown;
  status_code: unknown;
  submitted_at: unknown;
  row_version: unknown;
}>;

function requiredString(value: unknown): string {
  if (typeof value !== "string") {
    throw new Error("INVALID_ENROLLMENT_ROW");
  }
  return value;
}

function parseStatus(value: unknown): EnrollmentStatus {
  if (
    value !== "PENDING" &&
    value !== "ACTIVE" &&
    value !== "CANCELLED"
  ) {
    throw new Error("INVALID_ENROLLMENT_ROW_STATUS");
  }
  return value;
}

function parseDate(value: unknown): number {
  if (!(value instanceof Date)) {
    throw new Error("INVALID_ENROLLMENT_ROW_TIME");
  }
  const ms = value.getTime();
  if (!Number.isSafeInteger(ms) || ms < 0) {
    throw new Error("INVALID_ENROLLMENT_ROW_TIME");
  }
  return ms;
}

export function enrollmentFromRow(
  row: EnrollmentRow
): { entity: Enrollment; version: number } {
  if (
    typeof row.row_version !== "number" ||
    !Number.isSafeInteger(row.row_version) ||
    row.row_version < 0
  ) {
    throw new Error("INVALID_ROW_VERSION");
  }

  const entity = Enrollment.restore({
    id: requiredString(row.enrollment_id),
    studentId: requiredString(row.student_id),
    courseId: requiredString(row.course_id),
    status: parseStatus(row.status_code),
    submittedAtMs: parseDate(row.submitted_at)
  });

  return { entity, version: row.row_version };
}
~~~

Đây là một **adapter cụ thể** giả định driver trả timestamp dưới dạng `Date`. Driver khác có thể trả chuỗi ISO hoặc số; mapper của adapter đó sẽ thay đổi. Entity không cần biết về sự khác biệt.

Nếu bản ghi trong DB sai invariant, mapper phải báo lỗi được phân loại để xử lý dữ liệu hỏng, thay vì bịa ra `studentId` hoặc `status` hợp lệ. Không phải dữ liệu trong database mặc nhiên là đáng tin hơn dữ liệu HTTP.

### 9.3. Mapper ghi: entity → persistence values

~~~typescript
// adapters/persistence/enrollment-mapper.ts (tiếp theo)
export function enrollmentToInsertValues(entity: Enrollment) {
  const data = entity.toSnapshot();

  return {
    enrollment_id: data.id,
    student_id: data.studentId,
    course_id: data.courseId,
    status_code: data.status,
    submitted_at: new Date(data.submittedAtMs)
  };
}
~~~

Adapter quyết định chuyển milliseconds thành `Date` và đặt tên cột; domain chỉ công bố một snapshot có ngữ nghĩa. `row_version` không được tùy tiện gán từ client; khi ghi cập nhật, adapter thực hiện version check theo hợp đồng repository.

### 9.4. Đừng biến mapper thành nơi quyết định nghiệp vụ

Mapper chỉ ánh xạ representation và xác minh dữ liệu có thể khôi phục. Nó không nên:

- Tự động chuyển `PENDING` thành `ACTIVE` vì nhìn thấy một cột nào đó.
- Cấp chứng nhận nếu trạng thái tiến độ đạt 100%.
- Gửi email sau khi map entity.
- “Chữa” dữ liệu hỏng bằng cách giả tạo giá trị bắt buộc.

Quyết định nghiệp vụ thuộc entity/domain policy và use case. Mapper chỉ tạo điều kiện để chúng được sử dụng đúng.

## 10. Application command, use case và các port

Trong Clean Architecture, use case nhận command, tải đối tượng miền thông qua port, yêu cầu domain ra quyết định rồi điều phối ghi qua port khác.

Ở ví dụ này, `Course` là entity có policy kiểm tra được phép đăng ký tại một thời điểm:

~~~typescript
// domain/course.ts
import { CourseId } from "./identifiers";

export type CourseStatus = "DRAFT" | "PUBLISHED" | "ARCHIVED";

export class Course {
  private constructor(
    public readonly id: CourseId,
    public readonly status: CourseStatus,
    public readonly closesAtMs: number
  ) {}

  static restore(raw: {
    id: string;
    status: CourseStatus;
    closesAtMs: number;
  }): Course {
    if (!["DRAFT", "PUBLISHED", "ARCHIVED"].includes(raw.status)) {
      throw new Error("INVALID_COURSE_STATUS");
    }
    if (!Number.isSafeInteger(raw.closesAtMs) || raw.closesAtMs < 0) {
      throw new Error("INVALID_COURSE_DEADLINE");
    }

    const course = new Course(
      CourseId.from(raw.id), raw.status, raw.closesAtMs
    );
    Object.freeze(course);
    return course;
  }

  availabilityAt(nowMs: number):
    | { kind: "open" }
    | { kind: "closed"; reason: "NOT_PUBLISHED" | "DEADLINE_PASSED" } {
    if (!Number.isSafeInteger(nowMs) || nowMs < 0) {
      throw new Error("INVALID_NOW");
    }
    if (this.status !== "PUBLISHED") {
      return { kind: "closed", reason: "NOT_PUBLISHED" };
    }
    if (nowMs > this.closesAtMs) {
      return { kind: "closed", reason: "DEADLINE_PASSED" };
    }
    return { kind: "open" };
  }
}
~~~

### 10.1. Hợp đồng application

~~~typescript
// application/enrollment/submit-contracts.ts
import type { EnrollmentStatus } from "../../domain/enrollment";

export type SubmitEnrollmentCommand = Readonly<{
  actorStudentId: string;
  courseId: string;
}>;

export type EnrollmentReceipt = Readonly<{
  enrollmentId: string;
  courseId: string;
  status: EnrollmentStatus;
  submittedAtMs: number;
}>;

export type SubmitEnrollmentResult =
  | { kind: "created"; receipt: EnrollmentReceipt }
  | { kind: "already-enrolled"; receipt: EnrollmentReceipt }
  | { kind: "course-not-found" }
  | {
      kind: "course-unavailable";
      reason: "NOT_PUBLISHED" | "DEADLINE_PASSED";
    }
  | { kind: "conflict"; reason: "COURSE_CHANGED" };
~~~

`EnrollmentReceipt` là **application output DTO**. Nó mang dữ liệu đã chọn để trả kết quả, không chứa method `approve()` hoặc một record database. Ở đây output DTO cố ý dùng `submittedAtMs` dưới dạng số; presenter mới chọn biểu diễn ISO phù hợp HTTP.

### 10.2. Port theo nhu cầu ứng dụng

~~~typescript
// application/enrollment/ports.ts
import type { Course } from "../../domain/course";
import type { CourseId } from "../../domain/identifiers";
import type { Enrollment } from "../../domain/enrollment";

export interface CourseReader {
  getById(id: CourseId): Promise<
    { course: Course; revision: number } | null
  >;
}

export interface Clock {
  nowMs(): number;
}

export interface EnrollmentIdSource {
  next(): string; // Adapter sinh mã đúng quy tắc domain.
}

export type RegistrationOutcome =
  | { kind: "created"; entity: Enrollment }
  | { kind: "already-enrolled"; entity: Enrollment }
  | { kind: "course-changed" };

export interface EnrollmentRegistrar {
  registerOnce(input: {
    entity: Enrollment;
    expectedCourseRevision: number;
  }): Promise<RegistrationOutcome>;
}
~~~

`registerOnce` cần được adapter triển khai **nguyên tử** theo quy tắc không trùng và kiểm tra revision thích hợp. Tên method không tự tạo bảo đảm; phải có integration test.

`EnrollmentIdSource` là port cho khả năng sinh ID, vì việc sinh UUID/ngẫu nhiên hay lấy từ hệ thống ngoài không phải điều kiện bắt buộc của entity. Việc sinh một ID mới rồi trả `already-enrolled` là chấp nhận được: ID chưa dùng bị bỏ qua, không gây thay đổi nghiệp vụ.

### 10.3. Mapper entity → receipt thuộc application

~~~typescript
// application/enrollment/receipt-mapper.ts
import type { Enrollment } from "../../domain/enrollment";
import type { EnrollmentReceipt } from "./submit-contracts";

export function toEnrollmentReceipt(
  entity: Enrollment
): EnrollmentReceipt {
  const snapshot = entity.toSnapshot();

  return {
    enrollmentId: snapshot.id,
    courseId: snapshot.courseId,
    status: snapshot.status,
    submittedAtMs: snapshot.submittedAtMs
  };
}
~~~

Đây là một mapper **application → application result**: nó quyết định công bố đúng bốn dữ kiện có ý nghĩa. Không quyết định tên trường JSON, múi giờ hiển thị, HTTP status hay nội dung thông báo.

## 11. Ví dụ use case không chạm HTTP hay ORM

~~~typescript
// application/enrollment/submit-enrollment.ts
import { CourseId, StudentId } from "../../domain/identifiers";
import { Enrollment } from "../../domain/enrollment";
import type {
  SubmitEnrollmentCommand,
  SubmitEnrollmentResult
} from "./submit-contracts";
import type {
  Clock, CourseReader, EnrollmentIdSource, EnrollmentRegistrar
} from "./ports";
import { toEnrollmentReceipt } from "./receipt-mapper";

export class SubmitEnrollment {
  constructor(
    private readonly courses: CourseReader,
    private readonly registrations: EnrollmentRegistrar,
    private readonly ids: EnrollmentIdSource,
    private readonly clock: Clock
  ) {}

  async execute(
    command: SubmitEnrollmentCommand
  ): Promise<SubmitEnrollmentResult> {
    // Factory chặn giá trị không hợp lệ, bất kể command đến từ kênh nào.
    const studentId = StudentId.from(command.actorStudentId);
    const courseId = CourseId.from(command.courseId);

    const loaded = await this.courses.getById(courseId);
    if (!loaded) return { kind: "course-not-found" };

    const nowMs = this.clock.nowMs();
    const availability = loaded.course.availabilityAt(nowMs);

    if (availability.kind === "closed") {
      return {
        kind: "course-unavailable",
        reason: availability.reason
      };
    }

    const enrollment = Enrollment.submit({
      id: this.ids.next(),
      studentId,
      courseId,
      submittedAtMs: nowMs
    });

    const saved = await this.registrations.registerOnce({
      entity: enrollment,
      expectedCourseRevision: loaded.revision
    });

    switch (saved.kind) {
      case "created":
        return {
          kind: "created",
          receipt: toEnrollmentReceipt(saved.entity)
        };

      case "already-enrolled":
        return {
          kind: "already-enrolled",
          receipt: toEnrollmentReceipt(saved.entity)
        };

      case "course-changed":
        return {
          kind: "conflict",
          reason: "COURSE_CHANGED"
        };
    }
  }
}
~~~

Dòng dữ liệu trong use case:

- **Đầu vào:** `SubmitEnrollmentCommand` là command thuần, không phải Express request.
- **Giá trị:** `StudentId` và `CourseId` được tạo qua factory domain.
- **Quyết định:** `Course.availabilityAt(nowMs)` xác minh chính sách khóa học.
- **Thay đổi:** `Enrollment.submit` tạo entity hợp lệ; `EnrollmentRegistrar` được yêu cầu ghi đúng hợp đồng.
- **Đầu ra:** `EnrollmentReceipt` có những giá trị thực sự cần cho kết quả nghiệp vụ.

Không có `PrismaClient`, `req.body`, `res.status` hay mapper database ở trong use case.

### 11.1. Các bảo đảm chưa có chỉ nhờ code trên

Ví dụ minh họa không tự bảo đảm rằng **khóa học vẫn mở tại thời điểm commit** nếu thời gian trôi qua. Nếu nghiệp vụ yêu cầu điều đó, port/adapter phải tái kiểm tra thời điểm hoặc dùng transaction/điểm quyết định thích hợp.

`expectedCourseRevision` chỉ có tác dụng nếu adapter thực sự kiểm tra revision một cách nhất quán với thao tác tạo đăng ký. Nếu Course ở dịch vụ khác, một transaction SQL cục bộ trên Enrollment chưa giải quyết được race condition xuyên dịch vụ.

### 11.2. Không đưa error HTTP vào domain

`StudentId.from(...)` có thể ném `InvalidIdentifier`; controller/presenter chuyển thành lỗi client phù hợp. Domain không cần dùng `BadRequestException` của framework. Lỗi database do adapter ném cũng không được giả thành `course-unavailable`.

## 12. Application result → view model ở Presenter

Dữ liệu trả cho UI cần có định dạng, tên trường và đôi khi nội dung theo ngôn ngữ người dùng. Đó là trách nhiệm của **presenter/output adapter**, không phải domain.

### 12.1. API view model riêng

~~~typescript
// adapters/http/enrollment-response.ts
export type EnrollmentHttpView = Readonly<{
  enrollmentId: string;
  courseId: string;
  status: "pending" | "active" | "cancelled";
  submittedAt: string; // ISO 8601 UTC
}>;

export type HttpReply = Readonly<{
  status: number;
  body: Record<string, unknown>;
}>;

function toHttpStatus(
  status: "PENDING" | "ACTIVE" | "CANCELLED"
): EnrollmentHttpView["status"] {
  switch (status) {
    case "PENDING": return "pending";
    case "ACTIVE": return "active";
    case "CANCELLED": return "cancelled";
  }
}

function toHttpView(
  receipt: EnrollmentReceipt
): EnrollmentHttpView {
  return {
    enrollmentId: receipt.enrollmentId,
    courseId: receipt.courseId,
    status: toHttpStatus(receipt.status),
    submittedAt: new Date(receipt.submittedAtMs).toISOString()
  };
}
~~~

Ứng dụng có thể tiếp tục dùng `PENDING`, còn API public dùng `pending`. Nếu một phiên bản API đổi tên trường hoặc định dạng, presenter có thể đổi mà không yêu cầu sửa entity.

`new Date(ms).toISOString()` chỉ an toàn khi domain đã bảo đảm timestamp hữu hạn, nằm trong phạm vi biểu diễn của JavaScript Date. Factory `Enrollment` ở phần trước có ràng buộc này.

### 12.2. Presenter ánh xạ outcome sang response

~~~typescript
// adapters/http/enrollment-response.ts (tiếp theo)
import type {
  EnrollmentReceipt,
  SubmitEnrollmentResult
} from "../../application/enrollment/submit-contracts";

export function presentEnrollmentResult(
  result: SubmitEnrollmentResult
): HttpReply {
  switch (result.kind) {
    case "created":
      return {
        status: 201,
        body: {
          outcome: "created",
          enrollment: toHttpView(result.receipt)
        }
      };

    case "already-enrolled":
      return {
        status: 200,
        body: {
          outcome: "already-enrolled",
          enrollment: toHttpView(result.receipt)
        }
      };

    case "course-not-found":
      return {
        status: 404,
        body: { code: "COURSE_NOT_FOUND" }
      };

    case "course-unavailable":
      return {
        status: 409,
        body: {
          code: "COURSE_UNAVAILABLE",
          reason: result.reason
        }
      };

    case "conflict":
      return {
        status: 409,
        body: { code: "COURSE_CHANGED" }
      };
  }
}
~~~

**Các mã 200/201/404/409 chỉ là lựa chọn của HTTP adapter trong ví dụ**, không phải bất biến miền. Trong một hệ thống nhiều quyền, việc phân biệt “không có” và “không được phép xem” có thể gây lộ thông tin; presenter/use case phải tuân thủ chính sách công khai đã xác nhận.

### 12.3. View model phục vụ nhu cầu hiển thị, không phải lưu trữ

Một view model web có thể chứa:

~~~typescript
type EnrollmentCardView = Readonly<{
  title: string;
  statusLabel: string;
  actionEnabled: boolean;
  dateLabel: string;
}>;
~~~

Các trường `statusLabel` và `dateLabel` có thể phụ thuộc locale; `actionEnabled` chỉ nên là **gợi ý hiển thị**. Server vẫn phải kiểm tra quyền và trạng thái tại use case khi nhận lệnh thật. Không để việc nút “Phê duyệt” bị ẩn trở thành cơ chế phân quyền duy nhất.

## 13. Kết nối controller: xử lý giao thức ở ngoài, use case ở trong

~~~typescript
// adapters/http/enrollment-controller.ts (phác họa)
import type { SubmitEnrollment } from
  "../../application/enrollment/submit-enrollment";

type HttpRequest = Readonly<{
  body: unknown;
  authenticatedStudentId: string | null;
}>;

export async function postEnrollment(
  req: HttpRequest,
  useCase: Pick<SubmitEnrollment, "execute">
): Promise<HttpReply> {
  if (!req.authenticatedStudentId) {
    return { status: 401, body: { code: "UNAUTHENTICATED" } };
  }

  const parsed = parseEnrollBody(req.body);
  if (!parsed.ok) {
    return { status: 400, body: { code: "INVALID_REQUEST" } };
  }

  const result = await useCase.execute({
    actorStudentId: req.authenticatedStudentId,
    courseId: parsed.value.courseId
  });

  return presentEnrollmentResult(result);
}
~~~

Trong dự án thực, import `parseEnrollBody`, `presentEnrollmentResult` và `HttpReply` từ các module adapter tương ứng; phần trên minh họa **trình tự ánh xạ**, không phải một file có toàn bộ import.

Ngoài luồng thành công, controller/error handler cần chuyển lỗi domain dự kiến thành response có nghĩa và để lỗi hạ tầng được ghi nhận đúng. Không nên dùng:

~~~typescript
try {
  // ...
} catch {
  return { status: 409, body: { code: "COURSE_CLOSED" } };
}
~~~

Cách này có thể báo sai “khóa học đóng” khi database timeout hoặc có bug. **Business rejection**, **invalid input** và **infrastructure failure** là các tình huống khác nhau.

## 14. End-to-end: ai chịu trách nhiệm tại từng điểm?

~~~mermaid
sequenceDiagram
    actor Student as Người học
    participant HTTP as HTTP Adapter
    participant UC as SubmitEnrollment
    participant Domain as Domain
    participant CR as CourseReader Port
    participant DB as Persistence Adapter
    participant ER as EnrollmentRegistrar Port
    participant Presenter as HTTP Presenter

    Student->>HTTP: POST JSON courseId
    HTTP->>HTTP: Parse body + lấy actor đã xác thực
    HTTP->>UC: SubmitEnrollmentCommand
    UC->>Domain: StudentId.from, CourseId.from
    UC->>CR: getById(CourseId)
    CR->>DB: Gọi implementation
    DB-->>CR: Course entity + revision
    CR-->>UC: Course + revision
    UC->>Domain: availabilityAt(nowMs)
    Domain-->>UC: open
    UC->>Domain: Enrollment.submit(...)
    UC->>ER: registerOnce(entity, expectedRevision)
    ER->>DB: Gọi implementation
    DB->>DB: Transaction + uniqueness/version
    DB-->>ER: created + Enrollment
    ER-->>UC: RegistrationOutcome
    UC->>UC: Entity -> EnrollmentReceipt
    UC-->>HTTP: SubmitEnrollmentResult
    HTTP->>Presenter: present(result)
    Presenter-->>HTTP: HTTP status + JSON view
    HTTP-->>Student: 201 / response
~~~

Đây là sơ đồ tương tác khái quát: trên thực tế, port là interface, nên việc một lời gọi port được adapter hiện thực không nhất thiết tạo thêm một bước runtime tách biệt. Sơ đồ nhấn mạnh **quyền sở hữu hợp đồng và phép ánh xạ**, không phải kiến trúc phân tán bắt buộc.

## 15. Input Port và Output Port liên quan đến mapper ra sao?

Trong các biến thể của Clean Architecture, thuật ngữ output port có thể chỉ:

- **Outbound gateway port:** interface mà use case gọi để yêu cầu lưu/đọc/gọi dịch vụ bên ngoài.
- **Presentation output boundary:** interface mà interactor gọi để đưa response model cho presenter.

Hai cách gọi này không đồng nhất, nên cần đặt tên rõ khi thiết kế.

### 15.1. Input port

~~~typescript
export interface SubmitEnrollmentInputPort {
  execute(command: SubmitEnrollmentCommand):
    Promise<SubmitEnrollmentResult>;
}
~~~

HTTP adapter và CLI adapter được phép gọi interface này. Command/result thuộc application; không phải kiểu Express.

### 15.2. Outbound gateway port

~~~typescript
export interface EnrollmentRegistrar {
  registerOnce(input: {
    entity: Enrollment;
    expectedCourseRevision: number;
  }): Promise<RegistrationOutcome>;
}
~~~

Adapter persistence hiện thực interface. Mapper entity ↔ row nằm ở adapter, không nằm ở port hoặc domain.

### 15.3. Presentation output boundary

~~~typescript
export interface EnrollmentOutputBoundary {
  present(result: SubmitEnrollmentResult): void;
}
~~~

Trong mô hình interactor–presenter, use case gọi output boundary qua interface phía trong; presenter bên ngoài ánh xạ result sang view model. Một phương án khác là `execute()` trả trực tiếp `SubmitEnrollmentResult` cho caller và caller gọi presenter.

**Cả hai hợp lệ.** Không cần tạo một interface presenter chỉ để thỏa sơ đồ. Chọn mẫu rõ trách nhiệm, giữ direction phụ thuộc và kiểm thử được.

## 16. Khi nào query được ánh xạ thẳng thành read model?

Một màn hình danh sách khóa học có thể cần 20 bản ghi với tên, số bài và trạng thái hiển thị. Nếu không thực hiện thay đổi trạng thái hoặc quyết định dựa trên invariant của mỗi entity, việc tải 20 aggregate đầy đủ chỉ để chuyển thành JSON có thể lãng phí.

Một cách làm hợp lý là **read-model projection**:

~~~typescript
// application/course-queries.ts
export type CourseListItem = Readonly<{
  courseId: string;
  title: string;
  lessonsCount: number;
  isPublished: boolean;
}>;

export interface CourseListQuery {
  listVisibleTo(studentId: string): Promise<readonly CourseListItem[]>;
}
~~~

Adapter query có thể sử dụng SQL projection:

~~~sql
SELECT
  c.course_id,
  c.title,
  COUNT(l.lesson_id) AS lessons_count,
  c.status = 'PUBLISHED' AS is_published
FROM courses c
LEFT JOIN lessons l ON l.course_id = c.course_id
GROUP BY c.course_id, c.title, c.status;
~~~

SQL trên **chỉ minh họa projection**, chưa thực hiện lọc quyền của người dùng. Trong ứng dụng thật, adapter/query phải áp dụng **đúng chính sách xem dữ liệu**; không trả tất cả khóa học cho mọi người chỉ vì truy vấn đọc bỏ qua aggregate.

### Lợi ích và giới hạn

- Đối với **query**, ánh xạ row → application read DTO → view model có thể bỏ qua domain entity khi không cần hành vi miền.
- Đối với **command ghi**, không lấy read DTO rồi update thẳng database để vượt qua invariant entity/domain.
- Projection vẫn cần parse kiểu, xử lý null, quyền và contract test.
- Nếu query phải quyết định nghiệp vụ phức tạp, có thể cần domain policy hoặc dữ kiện đã được xác minh; “chỉ đọc” không tự động miễn trừ mọi quy tắc.

Cách tách read model và write model ở mức vừa đủ thường được gọi là **CQRS nhẹ**; không bắt buộc triển khai event sourcing hoặc hai database riêng.

## 17. Null, thiếu field và PATCH: ánh xạ đúng ngữ nghĩa

Một điểm dễ gây lỗi là coi ba trường hợp **thiếu field**, **null** và **chuỗi rỗng** như nhau.

Giả sử giao diện cho cập nhật hồ sơ học viên với một trường `displayName`:

| Input HTTP | Ý nghĩa *có thể* được chọn | Hậu quả nếu ánh xạ sai |
| --- | --- | --- |
| Không có `displayName` | Không thay đổi tên hiện tại | Gán null ngoài ý muốn |
| `{"displayName": null}` | Xóa tên nếu chính sách cho phép | Tưởng là không gửi field |
| `{"displayName": ""}` | Chuỗi rỗng, có thể bị từ chối | Tự hiểu là xóa |
| `{"displayName": "Mai"}` | Đặt tên mới | Ghi giá trị |

**Ý nghĩa cụ thể phải được quy định trong API và nghiệp vụ**; bảng không phải một tiêu chuẩn bắt buộc cho mọi sản phẩm.

Một kiểu input theo semantics PATCH có thể là:

~~~typescript
export type DisplayNameChange =
  | { kind: "unchanged" }
  | { kind: "clear" }
  | { kind: "set"; value: string };

export function parseDisplayNamePatch(
  body: unknown
): DisplayNameChange {
  if (
    typeof body !== "object" ||
    body === null ||
    Array.isArray(body)
  ) {
    throw new Error("INVALID_PATCH");
  }

  const raw = body as Record<string, unknown>;

  if (!Object.prototype.hasOwnProperty.call(raw, "displayName")) {
    return { kind: "unchanged" };
  }

  if (raw.displayName === null) return { kind: "clear" };

  if (
    typeof raw.displayName === "string" &&
    raw.displayName.trim().length > 0
  ) {
    return { kind: "set", value: raw.displayName };
  }

  throw new Error("INVALID_DISPLAY_NAME");
}
~~~

Việc chuyển `clear` thành hành vi được phép hay bị từ chối thuộc use case/domain theo chính sách hồ sơ. Mục tiêu của mapper là **không làm mất ý nghĩa của input ở boundary**.

Đừng viết `const name = body.displayName || existingName` nếu `""`, `null`, `0` hoặc các giá trị falsy khác có ý nghĩa riêng trong hợp đồng.

## 18. Mapper phải chú ý đơn vị, thời gian và độ chính xác

### 18.1. Thời gian

Một hệ thống có thể dùng:

- HTTP response: chuỗi ISO 8601 UTC.
- Application DTO: timestamp milliseconds.
- Domain: value object `EnrollmentWindow` hoặc thời điểm tuyệt đối.
- Database: kiểu `TIMESTAMPTZ`/`Date` theo driver.

Không được nhầm **seconds** với **milliseconds**:

~~~typescript
const seconds = 1_800_000_000;
const milliseconds = seconds * 1000;

// Có kiểm tra đơn vị từ hợp đồng trước khi tạo Date.
const submittedAtIso = new Date(milliseconds).toISOString();
~~~

Không suy đơn vị bằng cách đếm chữ số. Hợp đồng phải nói rõ đơn vị. Nếu người dùng nhập ngày/giờ địa phương, adapter cần biết timezone; domain chỉ nên nhận một mốc thời gian hoặc giá trị lịch có ngữ nghĩa rõ.

### 18.2. Tiền tệ

Gửi `100000` mà không nói VND, cent hay USD dễ gây lỗi. Một `Money` value object có thể dùng số nguyên theo đơn vị nhỏ nhất và currency code. Presenter định dạng theo locale; persistence lưu số và currency riêng.

~~~typescript
type TuitionDto = Readonly<{
  minorUnits: number;
  currency: "VND" | "USD";
}>;

// HTTP presenter mới quyết định cách in "100.000 ₫" hoặc "$100.00".
~~~

Không để `parseFloat("100.000 ₫")` hoặc phép làm tròn tùy tiện trong entity quyết định số tiền nghiệp vụ.

### 18.3. ID

`StudentId` và `CourseId` đều có thể là chuỗi ở ngoài nhưng mang **ngữ nghĩa khác nhau**. Factory của VO giúp ngăn nhầm input hoặc lẫn khóa ngoại khi gọi port. Đổi tên cột ở database không được đổi nội dung ID nếu miền không đổi.

### 18.4. Enum/trạng thái

API có thể dùng `"pending"` còn domain dùng `"PENDING"`. Ánh xạ một cách tường minh và **từ chối giá trị lạ** ở cửa vào thay vì ngầm gán trạng thái mặc định. Khi thêm enum mới, cần cập nhật đầy đủ mapper, presenter, schema và test.

## 19. Bảo mật dữ liệu và chống mass assignment

Một lỗi phổ biến:

~~~typescript
// Không an toàn: body chứa gì cũng được chuyển thẳng vào lệnh ghi.
await prisma.enrollment.create({ data: req.body });
~~~

Client có thể thêm các field mà API không dự định cho phép sửa: `status`, `approvedBy`, `isAdmin`, `rowVersion` hoặc `createdAt`. Đây là rủi ro **mass assignment**.

Thay vào đó, inbound mapper cần **allowlist** các field hợp lệ, command chứa đúng dữ kiện mà use case cho phép, và entity có hành vi bảo vệ invariant.

~~~typescript
const command = {
  actorStudentId: authenticatedStudentId,
  courseId: parsed.value.courseId
};
// Không lấy status, approvedBy hay id từ body HTTP.
~~~

Ở chiều trả dữ liệu, cũng phải dùng allowlist:

~~~typescript
const responseBody = {
  enrollmentId: receipt.enrollmentId,
  status: receipt.status
};
// Không serialize toàn bộ entity hoặc record có thông tin nội bộ.
~~~

### Quyền kiểm tra ở đâu?

- **Authentication adapter:** xác định actor thực từ token/session.
- **Application/use case:** xác minh actor có quyền thực hiện mục tiêu.
- **Domain:** bảo vệ chuyển đổi, invariant, chính sách cần dữ kiện miền.
- **Query adapter:** lọc dữ liệu theo phạm vi được quyền xem.
- **Presenter:** ẩn thông tin nhạy cảm và trình bày theo hợp đồng công khai.

**Ẩn nút trên UI không phải bảo mật.** Dù view model có `canApprove: false`, server vẫn phải kiểm tra quyền khi nhận command phê duyệt.

## 20. Schema thay đổi: versioning và khả năng tương thích

Ranh giới có thể thay đổi độc lập:

1. **API v1 → v2:** đổi tên `courseId` thành `course_id`, thêm field mới.
2. **Domain:** thay đổi chính sách đăng ký hoặc bổ sung trạng thái.
3. **Database:** đổi tên cột, thay kiểu dữ liệu, tách bảng.
4. **Message:** thêm phiên bản `EnrollmentCreatedV2` cho consumer.
5. **UI:** đổi cách hiển thị ngày hoặc trạng thái theo locale.

Nếu mọi tầng dùng chung một class DTO, thay đổi ở một phía có thể lan sang tất cả.

### Ví dụ API version adapter

~~~typescript
type EnrollV1 = { courseId: string };
type EnrollV2 = { course_id: string };

function v1ToCommand(body: EnrollV1, actorId: string) {
  return {
    actorStudentId: actorId,
    courseId: body.courseId
  };
}

function v2ToCommand(body: EnrollV2, actorId: string) {
  return {
    actorStudentId: actorId,
    courseId: body.course_id
  };
}
~~~

Hai mapper ở boundary cùng tạo **một command nghiệp vụ**. Trong thực tế vẫn cần parse/validate runtime trước khi gọi các hàm trên.

### Migration database

Nếu cột `submitted_at` đổi từ string sang timestamp chuẩn, adapter mapper và migration có thể phải đổi; domain vẫn giữ `submittedAtMs` nếu ý nghĩa không thay đổi. Khi dữ liệu cũ không thỏa invariant mới, phải có **kế hoạch migration/khắc phục dữ liệu rõ ràng**, không tự sửa tùy ý trong getter của entity.

### Message schema versioning

~~~json
{
  "eventType": "EnrollmentCreated",
  "schemaVersion": 1,
  "eventId": "evt-42",
  "data": {
    "enrollmentId": "enr-42",
    "studentId": "student-7",
    "courseId": "course-9"
  }
}
~~~

Đây là **integration message DTO**, không phải entity `Enrollment`. Message adapter quyết định schema và version. Nếu cần outbox, việc ghi event cần phát cùng transaction nghiệp vụ phải được adapter bảo đảm; consumer phải xử lý khả năng message được giao lặp.

Không giả định schema `v2` có thể thay `v1` ngay lập tức nếu consumer chưa nâng cấp. Khả năng tương thích là một phần của hợp đồng ranh giới.

## 21. Concurrency và transaction: mapper không làm thay repository

Một entity và mapper có thể hoàn toàn đúng nhưng hệ thống vẫn sai khi hai request đồng thời tạo đăng ký.

~~~text
Request A: tìm chưa có đăng ký
Request B: tìm chưa có đăng ký
Request A: insert thành công
Request B: insert thành công (nếu không có constraint)
~~~

**Mapper chỉ chuyển representation.** Nó không bảo vệ được invariant “mỗi cặp người học–khóa học có một đăng ký”. Adapter repository/transaction phải thực hiện thao tác nguyên tử và constraint phù hợp.

### 21.1. Thể hiện concurrency qua port

~~~typescript
type RegisterOutcome =
  | { kind: "created"; entity: Enrollment }
  | { kind: "already-enrolled"; entity: Enrollment }
  | { kind: "course-changed" };

interface EnrollmentRegistrar {
  registerOnce(input: {
    entity: Enrollment;
    expectedCourseRevision: number;
  }): Promise<RegisterOutcome>;
}
~~~

Use case chỉ yêu cầu **hợp đồng**. Adapter có thể dùng unique constraint, conditional insert và optimistic locking. Nếu có thao tác cập nhật trạng thái, adapter có thể lưu `UPDATE ... WHERE version = expectedVersion`, trả conflict khi không còn khớp.

### 21.2. Business uniqueness khác idempotency của request

Unique key `(student_id, course_id)` phù hợp **chỉ nếu sản phẩm không cho nhiều lần đăng ký cùng cặp**. Nếu cho đăng ký nhiều kỳ, cần thêm `offeringId`/`attemptId` hoặc quy tắc “một đăng ký đang hoạt động” đã được xác nhận.

Một request bị timeout sau khi commit có thể được gửi lại. Idempotency key, unique business key và khả năng tìm lại kết quả cũ là các cơ chế khác nhau; mapper không nên tự quyết định rằng mọi request lặp đều hợp lệ hay bất hợp lệ.

### 21.3. Version metadata nên ở đâu?

Nếu `row_version` chỉ để phát hiện lost update, repository có thể trả:

~~~typescript
type LoadedEnrollment = Readonly<{
  entity: Enrollment;
  version: number;
}>;
~~~

Không cần đưa version vào domain entity trừ khi nó mang ý nghĩa nghiệp vụ riêng. Adapter/port xác định cách dùng version khi lưu.

**Tách ranh giới dữ liệu không làm giảm yêu cầu nhất quán**: chính sách miền đúng và thao tác commit đúng đều cần thiết.

## 22. Kiểm thử phép ánh xạ ở từng ranh giới

Một điểm mạnh của thiết kế tách DTO/VO/entity/view model là có thể viết test **đúng nơi xảy ra lỗi**.

### 22.1. Test parse HTTP input

~~~typescript
import { strict as assert } from "node:assert";
import { parseEnrollBody } from "../adapters/http/parse-enroll-body";

assert.deepEqual(
  parseEnrollBody({ courseId: "course-9" }),
  { ok: true, value: { courseId: "course-9" } }
);

for (const bad of [
  null,
  [],
  {},
  { courseId: 9 },
  { courseId: "" }
]) {
  assert.deepEqual(
    parseEnrollBody(bad),
    { ok: false, code: "INVALID_REQUEST" }
  );
}
~~~

Test này chỉ xác nhận **hình dạng giao thức**, không giả vờ chứng minh khóa học đã tồn tại.

### 22.2. Test Value Object

~~~typescript
import { CourseId, StudentId } from "../domain/identifiers";

const course = CourseId.from("course-9");
assert.equal(course.value, "course-9");
assert.equal(course.equals(CourseId.from("course-9")), true);

assert.throws(() => CourseId.from("student-9"));
assert.throws(() => StudentId.from("course-9"));
assert.throws(() => CourseId.from(null));
~~~

Test này xác nhận **ý nghĩa ID miền**, không cần HTTP server hoặc database.

### 22.3. Test khôi phục entity từ row

~~~typescript
import { enrollmentFromRow } from
  "../adapters/persistence/enrollment-mapper";

const mapped = enrollmentFromRow({
  enrollment_id: "enr-42",
  student_id: "student-7",
  course_id: "course-9",
  status_code: "PENDING",
  submitted_at: new Date("2026-12-10T09:30:00.000Z"),
  row_version: 5
});

assert.equal(mapped.entity.status, "PENDING");
assert.equal(mapped.entity.courseId.value, "course-9");
assert.equal(mapped.version, 5);

assert.throws(() => enrollmentFromRow({
  enrollment_id: "enr-42",
  student_id: "student-7",
  course_id: "course-9",
  status_code: "UNKNOWN",
  submitted_at: new Date("2026-12-10T09:30:00.000Z"),
  row_version: 5
}));
~~~

Test này kiểm tra mapper adapter **không bỏ qua trạng thái lạ**. Có thể bổ sung test timestamp `Invalid Date`, version âm, ID sai và cột bị thiếu.

### 22.4. Test use case với fake port

~~~typescript
import { Course } from "../domain/course";
import { SubmitEnrollment } from
  "../application/enrollment/submit-enrollment";

const calls: string[] = [];

const useCase = new SubmitEnrollment(
  {
    async getById(id) {
      calls.push("read-course");
      return {
        course: Course.restore({
          id: id.value,
          status: "PUBLISHED",
          closesAtMs: 2000
        }),
        revision: 8
      };
    }
  },
  {
    async registerOnce(input) {
      calls.push("register");
      assert.equal(input.expectedCourseRevision, 8);
      return {
        kind: "created",
        entity: input.entity
      };
    }
  },
  { next: () => "enr-42" },
  { nowMs: () => 1000 }
);

const outcome = await useCase.execute({
  actorStudentId: "student-7",
  courseId: "course-9"
});

assert.deepEqual(outcome, {
  kind: "created",
  receipt: {
    enrollmentId: "enr-42",
    courseId: "course-9",
    status: "PENDING",
    submittedAtMs: 1000
  }
});
assert.deepEqual(calls, ["read-course", "register"]);
~~~

Test này chứng minh **use case điều phối đúng và trả application DTO**, không phụ thuộc Express hay Prisma. Một test riêng nên xác nhận khóa học `DRAFT` không gọi `registerOnce`.

### 22.5. Test presenter mapping

~~~typescript
import { presentEnrollmentResult } from
  "../adapters/http/enrollment-response";

const response = presentEnrollmentResult({
  kind: "created",
  receipt: {
    enrollmentId: "enr-42",
    courseId: "course-9",
    status: "PENDING",
    submittedAtMs: 1000
  }
});

assert.deepEqual(response, {
  status: 201,
  body: {
    outcome: "created",
    enrollment: {
      enrollmentId: "enr-42",
      courseId: "course-9",
      status: "pending",
      submittedAt: "1970-01-01T00:00:01.000Z"
    }
  }
});
~~~

Test presenter không cần tạo entity. Nó kiểm tra đúng **API shape**, tên trường, chuyển trạng thái và định dạng thời điểm.

### 22.6. Test gì bằng database thật?

| Điều cần chứng minh | Loại test |
| --- | --- |
| HTTP body parse đúng | Inbound mapper unit test |
| VO ngăn mã sai | Domain unit test |
| Entity restore và guard đúng | Domain/mapper unit test |
| Use case gọi port đúng thứ tự | Use case test với fake |
| Presenter không lộ field nội bộ | Presenter snapshot/contract test |
| DB converter đọc/ghi đúng kiểu timestamp, enum | Integration test adapter |
| Unique constraint ngăn hai insert đồng thời | Database concurrency integration test |
| Optimistic version check phát hiện stale write | Repository contract/integration test |
| Application/domain không import ORM/HTTP | Architecture test/import rule |
| API public tương thích phiên bản | API contract test |

Fake port không chứng minh transaction của database. Ngược lại, integration test insert thành công không chứng minh controller không lộ trường nhạy cảm. Tách ranh giới giúp định nghĩa đúng trách nhiệm của mỗi phép thử.

## 23. Các anti-pattern ánh xạ thường gặp

| Anti-pattern | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| `req.body as DomainEntity` | Bỏ qua validation và guard | Parse request, command, factory miền |
| API nhận thẳng `Prisma.CreateInput` | Client có thể gửi field nội bộ | DTO allowlist theo intent |
| ORM model được trả nguyên cho frontend | Phụ thuộc schema và nguy cơ lộ dữ liệu | Application result + presenter view model |
| Entity import `Express.Request` | Domain bị trói giao thức | HTTP adapter ánh xạ vào command |
| Domain import `Prisma.Enrollment` | Dependency Rule bị đảo | Persistence mapper ở adapter |
| Controller tự đổi `PENDING → ACTIVE` | Vượt domain transition guard | Use case gọi `Enrollment.approve()` |
| Mapper tự đặt `status = ACTIVE` vì một field khác | Logic nghiệp vụ bị ẩn ở mapping | Domain policy/behavior có tên |
| Đổi `null` thành `undefined` vô điều kiện | Mất semantics PATCH/clear | Parse riêng các trường hợp absent/null/value |
| Lưu money bằng số thực không đơn vị | Sai lệch tiền tệ | Money VO + minor units + currency |
| Chuyển ISO date không rõ timezone | Đăng ký sai thời điểm | Contract thời gian rõ, presenter định dạng |
| `save(entity)` trả `boolean` cho mọi kết quả | Không biết trùng, conflict hay lỗi | Port có outcome có nghĩa |
| Dùng DTO của UI làm input domain | Thay UI gây đổi chính sách | Application command riêng |
| Query read model dùng để cập nhật DB | Dễ bỏ qua invariant entity | Command qua use case/domain |
| Bỏ qua unknown enum từ DB | Dữ liệu hỏng đi vào domain | Strict mapper + migration |
| Ép kiểu `as ValueObject` | Compiler tin nhưng runtime không validate | Factory runtime |
| Đưa toàn bộ entity vào event payload | Coupling và lộ schema nội bộ | Message DTO versioned |
| Gán `req.user` từ JSON body | Client mạo danh actor | Identity từ trust boundary |
| Cho mapper nắm database transaction và domain policy lẫn lộn | Trách nhiệm khó test | Mapper chuyển representation; adapter bảo đảm consistency |

**Không nhất thiết loại bỏ mọi DTO “trùng trường”.** Sự khác biệt có ý nghĩa là **quyền sở hữu hợp đồng và lý do thay đổi độc lập**. Nếu hai DTO có cùng ba thuộc tính nhưng một bên là API v1 và một bên là application command, việc tách chúng vẫn có thể giúp hệ thống ổn định.

## 24. Cách refactor khi hệ thống đang truyền một model xuyên mọi tầng

Giả sử dự án hiện có flow:

~~~text
Express Request
  -> Prisma Enrollment Model
  -> EnrollmentService.update(fields)
  -> Prisma save()
  -> JSON.stringify(prismaEnrollment)
~~~

Kế hoạch thay đổi từng bước:

1. **Lập bản đồ dữ liệu đang đi qua từng boundary.** Ghi rõ input từ đâu, output cho ai, field nào chỉ phục vụ database/UI.
2. **Phân loại quy tắc đang bị ẩn.** Định dạng ID, chuyển trạng thái, quyền, uniqueness và lỗi kỹ thuật là những trách nhiệm khác nhau.
3. **Tạo application command/result trước.** Định nghĩa `SubmitEnrollmentCommand` và `SubmitEnrollmentResult` mà không import framework.
4. **Thêm inbound mapper.** Parse body thành command, actor đến từ authentication; giữ API cũ hoạt động.
5. **Tạo Value Object và entity factory.** Chuyển kiểm tra invariant về miền, không cho setter công khai bỏ qua guard.
6. **Tạo port phía application.** Định nghĩa `CourseReader`/`EnrollmentRegistrar` theo nhu cầu, không sao chép API của ORM.
7. **Tách persistence mapper.** Ánh xạ row/ORM → entity qua restore; entity → values để ghi; giữ transaction ở adapter.
8. **Tạo receipt và presenter.** Trả đúng dữ kiện nghiệp vụ; định dạng ngày/trạng thái và HTTP code trong presenter.
9. **Tạo test cho mỗi phép ánh xạ.** Bao gồm input sai, row hỏng, quyền, field không được công bố và concurrency thật.
10. **Kiểm tra hướng import.** Domain/application không phụ thuộc adapter, ORM hoặc HTTP framework.
11. **Giữ tương thích công khai.** Khi cần đổi API/schema, dùng adapter versioned hoặc migration có kiểm soát.
12. **Gỡ đường đi cũ sau khi so sánh hành vi.** Không để hai cách ghi (ORM trực tiếp và domain use case) tồn tại song song ngoài ý muốn.

Kết quả mong muốn không phải “nhiều class hơn”, mà là **thay giao diện hoặc database không bắt hệ thống viết lại chính sách**, và mọi đường tạo/cập nhật entity đều bảo vệ được invariant.

## 25. Bài tập thực hành

### Bài 1 — Đặt mapper vào đúng tầng

Một hàm `mapEnrollmentToHttpResponse(entity)` nằm trong `domain/enrollment.ts` và import `Express.Response`.

**Yêu cầu:** Chỉ ra hướng phụ thuộc sai và đề xuất vị trí đúng.

**Gợi ý:** Đặt ở HTTP presenter/adapter. Nếu cần chuyển entity thành result DTO, thực hiện ở application; presenter chịu trách nhiệm HTTP.

### Bài 2 — Dữ liệu DB có kiểu sai

Repository trả `status_code = "DONE"` nhưng domain chỉ có `PENDING`, `ACTIVE`, `CANCELLED`.

**Gợi ý:** Mapper phải báo trạng thái không hợp lệ; không tự chuyển `DONE` thành `ACTIVE` khi chưa có migration hoặc quy tắc tương thích được xác nhận.

### Bài 3 — Phân biệt command và view

Frontend muốn thêm `statusLabel = "Đang chờ duyệt"` và `canCancel = true` vào card đăng ký. Có nên thêm cả hai vào entity không?

**Gợi ý:** `statusLabel` thuộc view model/localization; `canCancel` là gợi ý UI cần được tính từ thông tin quyền/trạng thái đã tin cậy. Domain giữ chính sách hủy thực; server vẫn kiểm tra lại khi nhận lệnh.

### Bài 4 — Mã người học do client gửi

Body chứa `{"studentId":"student-8","courseId":"course-9"}`, nhưng token xác thực là `student-7`.

**Gợi ý:** Nếu use case tự phục vụ, không lấy studentId tùy ý từ body. Adapter tạo command với actor đã xác minh; use case áp dụng chính sách của người học hoặc phân quyền đăng ký hộ.

### Bài 5 — DTO cho PATCH

API muốn: thiếu `displayName` nghĩa là giữ nguyên; `null` nghĩa là xóa; chuỗi không rỗng nghĩa là cập nhật.

**Gợi ý:** Dùng một union như `unchanged | clear | set(value)`, không dùng `body.displayName || oldValue`.

### Bài 6 — Chuyển đổi tiền tệ

CSDL lưu `fee_minor_units = 150000`, `currency = "VND"`. Presenter phải hiển thị theo locale của người dùng.

**Gợi ý:** Adapter chuyển cột sang Money VO; application giữ số tiền và đơn vị; presenter format. Không dùng chuỗi đã format làm số tiền trong domain.

### Bài 7 — Query không qua aggregate

Trang tìm kiếm có 50 khóa học và chỉ cần tên, số bài, trạng thái. Có nhất thiết tạo 50 `Course` entity không?

**Gợi ý:** Không nếu chỉ hiển thị dữ liệu đã được lọc quyền và không thực hiện hành vi domain. Dùng query projection → read DTO → view model. Command vẫn cần bảo vệ invariant khi ghi.

### Bài 8 — Dữ liệu đồng thời

Hai request cùng tạo đăng ký, mapper entity ↔ row đều đúng nhưng database tạo hai dòng. Sai ở đâu?

**Gợi ý:** Mapper không chịu trách nhiệm uniqueness. Port/adapter ghi phải bảo đảm thao tác nguyên tử cùng constraint/transaction; có integration test cạnh tranh.

### Bài 9 — Version API

REST v1 trả `submittedAtMs`, REST v2 trả `submittedAt` ISO. Có cần sửa entity không?

**Gợi ý:** Không nếu ý nghĩa domain không đổi. Duy trì application receipt có mốc thời gian rõ; hai presenter/version adapter chuyển theo hợp đồng.

### Bài 10 — Đảo chiều dependency

`domain/Enrollment.ts` import `application/SubmitEnrollmentDto` để tạo entity.

**Gợi ý:** Domain đang phụ thuộc lớp ngoài. Entity factory nhận VO/dữ kiện miền; application ánh xạ command thành dữ kiện miền trước khi gọi factory.

## 26. Checklist review ranh giới dữ liệu

Trước khi merge một thay đổi có DTO hoặc mapper mới, kiểm tra:

- **Nguồn dữ liệu:** Kiểu ở đây thuộc HTTP, message, application, domain hay persistence?
- **Chủ sở hữu:** Mapper nằm ở phía biết representation kỹ thuật hay phía có chính sách nghiệp vụ?
- **Dependency Rule:** Có import từ domain/application sang adapter/ORM/framework không?
- **Ý nghĩa:** Cùng tên field nhưng đơn vị, thời điểm, enum hoặc phạm vi quyền có khác nhau không?
- **Validation:** Dữ liệu `unknown` đã được parse runtime ở cửa vào chưa?
- **Invariant:** Entity/value object có được tạo bằng factory/restore bảo vệ quy tắc không?
- **Authorization:** Actor có đến từ nguồn xác thực? Có kiểm tra quyền ở use case?
- **Allowlist:** Input chỉ cho sửa field được phép và output chỉ công bố field cần thiết?
- **Null/PATCH:** Phân biệt absent, null và giá trị rõ ràng chưa?
- **Time/Money:** Có quy ước UTC/ISO, milliseconds/seconds và minor units/currency?
- **Concurrency:** Adapter có bảo đảm transaction, uniqueness hoặc version check theo hợp đồng?
- **Idempotency:** Retry không bị hiểu nhầm là một lần tạo mới hoặc một giao dịch chưa hoàn tất?
- **Compatibility:** Khi đổi API/message/database, mapping đã version/migration phù hợp chưa?
- **Kiểm thử:** Có unit test mapper, use case, presenter; integration test repository; architecture test imports?

Không cần tạo mapper class cho mọi phép đổi kiểu đơn giản. Nhưng **mỗi lần qua boundary phải có một chủ thể rõ ràng chịu trách nhiệm giữ nguyên ý nghĩa**.

## 27. Ghi nhớ

**DTO chuyển dữ liệu qua ranh giới; Value Object bảo vệ ngữ nghĩa của giá trị; entity bảo vệ danh tính và hành vi; view model trình bày dữ liệu theo nhu cầu người sử dụng.** Chúng có thể chứa các trường tương tự nhưng không đồng nhất về trách nhiệm.

Trong Clean Architecture:

- **Inbound adapter** parse giao thức và ánh xạ request sang application command.
- **Use case/application** chuyển command thành dữ kiện miền, điều phối entity/VO qua port và tạo response DTO có ý nghĩa nghiệp vụ.
- **Domain** sở hữu invariant và hành vi, không import HTTP/ORM.
- **Persistence adapter** ánh xạ database record ↔ domain entity, đồng thời thực hiện transaction/constraint theo hợp đồng.
- **Presenter/output adapter** ánh xạ application result sang view model, HTTP/CLI hoặc schema tích hợp.

Thiết kế đúng vị trí ánh xạ giúp **thay giao diện, database hoặc framework mà không viết lại chính sách nghiệp vụ**, đồng thời giảm rủi ro dữ liệu sai, mất semantics, lộ thông tin và bypass domain invariant.
