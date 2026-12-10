# Tách binding, parsing và kiểm tra định dạng khỏi quyết định nghiệp vụ

## 1. Vì sao controller cần mỏng?

Trong Clean Architecture, **controller là inbound interface adapter**: nó tiếp nhận một giao thức bên ngoài như HTTP, CLI hoặc message, chuyển dữ liệu đó thành input mà use case hiểu, gọi input port và ánh xạ kết quả trở lại giao thức. Controller không phải nơi quyết định một yêu cầu có hợp lệ theo chính sách nghiệp vụ hay không.

Một request HTTP có thể chứa path parameter, query string, header, JSON body và thông tin người dùng đã được xác thực. Những giá trị này thường ở dạng chuỗi hoặc dữ liệu chưa đáng tin cậy. Trước khi chuyển vào use case, adapter phải:

- **Binding:** lấy đúng dữ liệu từ từng vị trí của giao thức và ghép chúng thành một input command.
- **Parsing:** chuyển representation bên ngoài thành kiểu dữ liệu mà ứng dụng có thể sử dụng.
- **Kiểm tra cấu trúc/định dạng:** xác nhận trường bắt buộc, kiểu, định dạng và giới hạn của hợp đồng request.

Các bước trên khác với **quyết định nghiệp vụ** như khóa học đã mở ghi danh chưa, học viên có đủ điều kiện hay không, còn chỗ không, hoặc học viên đã đăng ký trước đó chưa. Những quyết định đó phải được bảo vệ trong domain/use case để mọi kênh gọi đều tuân theo cùng một quy tắc.

Nếu controller vừa parse JSON, vừa truy vấn database, vừa kiểm tra quyền, vừa tính điều kiện nghiệp vụ, ứng dụng sẽ phụ thuộc vào HTTP và dễ có nhiều cách thực hiện cùng một chính sách. Một CLI command hoặc message consumer có thể vô tình bỏ qua điều kiện chỉ được kiểm tra ở controller.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **binding, parsing, validation định dạng, kiểm tra bất biến miền và quyết định nghiệp vụ**.
2. Thiết kế controller như một inbound adapter, phụ thuộc vào input port/use case thay vì ORM hoặc service hạ tầng.
3. Chuyển request thành command trung lập với giao thức, lấy danh tính từ principal đáng tin cậy.
4. Ánh xạ kết quả nghiệp vụ và lỗi sang HTTP response mà không đưa HTTP status vào core.
5. Kiểm thử controller, use case và các quy tắc nghiệp vụ ở đúng tầng.

## 2. Phân biệt các loại kiểm tra

Từ “validation” thường được dùng cho nhiều việc khác nhau. Nếu không phân loại, controller dễ trở thành nơi chứa tất cả điều kiện của ứng dụng.

| Loại công việc | Câu hỏi | Ví dụ | Vị trí phù hợp |
| --- | --- | --- | --- |
| **Binding** | Dữ liệu nằm ở đâu trong giao thức? | Lấy `courseId` từ path, `startDate` từ JSON, `learnerId` từ principal | Inbound adapter/controller |
| **Parsing** | Chuyển representation thành kiểu nào? | Chuỗi ISO thành `LocalDate`, chuỗi số thành kiểu tiền | Adapter và/hoặc factory của Value Object |
| **Kiểm tra cấu trúc/định dạng** | Request có đúng schema và format công bố không? | Body là object, `startDate` là chuỗi theo `YYYY-MM-DD`, field bắt buộc không rỗng | Inbound adapter/schema validator |
| **Bất biến miền** | Giá trị này có thể tồn tại hợp lệ trong miền không? | Ngày lịch có thật, tiền không âm, số học phần hoàn thành không vượt tổng số | Value Object/entity/domain |
| **Quyết định nghiệp vụ** | Tác vụ có được phép thực hiện theo chính sách hiện hành không? | Khóa học đã công bố, đang trong thời gian ghi danh, còn chỗ, học viên chưa đăng ký | Use case/domain service/entity |
| **Ràng buộc lưu trữ/concurrency** | Nhiều thao tác đồng thời có phá vỡ bất biến không? | Không tạo hai ghi danh cho cùng học viên/khóa học; không vượt sức chứa | Transaction, unique constraint, atomic update ở adapter; được use case yêu cầu qua port |

Ranh giới không có nghĩa là chỉ một tầng được phép kiểm tra một dữ liệu. Controller có thể từ chối chuỗi sai định dạng sớm; **core vẫn phải bảo vệ bất biến của chính nó**, vì use case có thể được gọi từ CLI, worker hoặc test mà không đi qua HTTP.

### 2.1. Ví dụ phân loại

Với endpoint:

~~~http
POST /courses/CLEAN-101/enrollments
Content-Type: application/json

{
  "startDate": "2026-12-15"
}
~~~

- `CLEAN-101` được bind từ path và kiểm tra không rỗng.
- `startDate` được bind từ body, kiểm tra là chuỗi có dạng ISO date.
- Giá trị ngày được parse thành `LocalDate` hợp lệ; `2026-02-30` không phải ngày lịch thực.
- Khóa học có đang mở ghi danh vào ngày đó hay không là **quyết định nghiệp vụ**.
- Học viên có còn chỗ, đã đăng ký trước đó hay có quyền ghi danh không cũng là **quyết định nghiệp vụ**.
- Hai request đồng thời tranh chỗ cuối phải được database/adapter xử lý bằng bảo đảm nguyên tử; một câu `if` trong controller không thể giải quyết cạnh tranh.

## 3. Controller là inbound adapter trong Dependency Rule

~~~mermaid
flowchart LR
  Client["HTTP client"] --> Framework["HTTP framework / body parser"]
  Framework --> Controller["EnrollmentController<br/>binding + parsing"]
  Controller -->|"RegisterEnrollmentCommand"| Port["RegisterEnrollmentInputPort<br/>interface ở application"]
  UseCase["RegisterEnrollmentUseCase"] -. "implements" .-> Port
  UseCase --> Domain["Course / LocalDate<br/>business policy"]
  UseCase --> Gateway["CourseReader / EnrollmentRegistrar<br/>outbound ports"]
  Adapter["Persistence adapters"] -. "implements" .-> Gateway
  Adapter --> DB[("Database")]
  Bootstrap["Composition root"] --> Controller
  Bootstrap --> UseCase
  Bootstrap --> Adapter
~~~

**Hướng gọi lúc chạy:** framework gọi controller; controller gọi input port; use case gọi domain policy và outbound port. **Hướng phụ thuộc mã nguồn:** controller import kiểu/port của application; adapter persistence import port do core sở hữu; core không import controller, framework hoặc adapter.

Controller có thể biết HTTP status, request header, JSON schema và cách đọc principal. Use case không nên biết `Request`, `Response`, `HttpStatus`, annotation của framework hay tên route.

### Những việc controller nên làm

- Đọc route parameter, query, header và body theo hợp đồng endpoint.
- Xử lý lỗi JSON parse, content type, body size hoặc request schema ở lớp giao thức.
- Parse dữ liệu và chuyển thành kiểu trung lập như command hoặc Value Object.
- Lấy actor/tenant từ context xác thực đáng tin cậy.
- Gọi input port đúng một lần theo ý nghĩa của request.
- Chuyển output hoặc lỗi ứng dụng sang status code, header và response body.

### Những việc controller không nên quyết định

- Khóa học đã công bố hay chưa.
- Thời hạn ghi danh đã mở hoặc đã đóng.
- Học viên có được đăng ký khóa học này không.
- Số chỗ còn lại có cho phép nhận thêm một ghi danh không.
- Một học viên đã có ghi danh hiệu lực chưa.
- Cách tính học phí, quyền lợi, hạn mức hoặc điểm tối thiểu.

Đây là những điều kiện phải được áp dụng nhất quán cho **mọi đầu vào** của use case, không chỉ HTTP.

## 4. Ví dụ xuyên suốt: đăng ký một khóa học

Nền tảng học tập cung cấp chức năng ghi danh. Các chính sách minh họa:

1. Khóa học phải ở trạng thái `published`.
2. Ngày yêu cầu phải nằm trong khoảng thời gian ghi danh, tính cả hai đầu.
3. Một học viên không được ghi danh trùng vào cùng khóa học.
4. Không được nhận quá sức chứa của khóa học.
5. Danh tính học viên lấy từ principal đã xác thực, không lấy từ body do client tự khai.

Endpoint:

~~~http
POST /courses/{courseId}/enrollments
~~~

Request body:

~~~json
{
  "startDate": "2026-12-15"
}
~~~

Nếu `startDate` không được gửi, use case sử dụng ngày hiện tại theo một **Clock port** để có thể kiểm thử ổn định. Quy tắc về ngày nằm trong thời gian ghi danh do domain/use case kiểm tra. Controller chỉ đảm bảo dữ liệu đầu vào có dạng và kiểu hợp lệ để chuyển tiếp.

## 5. Core: Value Object và hợp đồng use case

### 5.1. LocalDate bảo vệ giá trị ngày

Ngày lịch không nên được xử lý bằng chuỗi tùy ý ở mọi nơi. Một Value Object nhỏ có thể bảo vệ định dạng và ngày tháng thực:

File minh họa **src/core/domain/local-date.ts**:

~~~ts
export class InvalidLocalDateError extends Error {
  constructor() {
    super("INVALID_LOCAL_DATE");
  }
}

export class LocalDate {
  private constructor(readonly iso: string) {}

  static fromIso(value: string): LocalDate {
    const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
    if (!match) throw new InvalidLocalDateError();

    const year = Number(match[1]);
    const month = Number(match[2]);
    const day = Number(match[3]);
    const leap =
      year % 400 === 0 || (year % 4 === 0 && year % 100 !== 0);
    const daysInMonth = [
      31, leap ? 29 : 28, 31, 30, 31, 30,
      31, 31, 30, 31, 30, 31,
    ];

    if (
      year < 1 ||
      month < 1 ||
      month > 12 ||
      day < 1 ||
      day > daysInMonth[month - 1]
    ) {
      throw new InvalidLocalDateError();
    }
    return new LocalDate(value);
  }

  isBefore(other: LocalDate): boolean {
    return this.iso < other.iso;
  }

  isAfter(other: LocalDate): boolean {
    return this.iso > other.iso;
  }

  toString(): string {
    return this.iso;
  }
}
~~~

Với định dạng cố định `YYYY-MM-DD` và các giá trị đã hợp lệ, so sánh chuỗi theo thứ tự từ điển cũng cho thứ tự ngày. Không dùng cách này cho chuỗi ngày giờ có timezone hoặc format không chuẩn hóa.

**Phân định trách nhiệm:** controller có thể kiểm tra request field là chuỗi và có hình thức `YYYY-MM-DD`; factory `LocalDate.fromIso` bảo vệ giá trị ngày ở phía domain. Nếu một CLI hoặc message consumer gọi use case, nó cũng phải tạo được `LocalDate` hợp lệ trước khi gửi command.

### 5.2. Course và chính sách thời gian ghi danh

File minh họa **src/core/domain/course-registration-policy.ts**:

~~~ts
import type { LocalDate } from "./local-date";

export type Course = Readonly<{
  id: string;
  status: "draft" | "published";
  enrollmentOpensOn: LocalDate;
  enrollmentClosesOn: LocalDate;
}>;

export type RegistrationDecision =
  | { kind: "allowed" }
  | { kind: "rejected"; reason: "COURSE_NOT_PUBLISHED" }
  | { kind: "rejected"; reason: "OUTSIDE_ENROLLMENT_WINDOW" };

export function decideRegistrationWindow(
  course: Course,
  requestedDate: LocalDate,
): RegistrationDecision {
  if (course.status !== "published") {
    return { kind: "rejected", reason: "COURSE_NOT_PUBLISHED" };
  }
  if (
    requestedDate.isBefore(course.enrollmentOpensOn) ||
    requestedDate.isAfter(course.enrollmentClosesOn)
  ) {
    return {
      kind: "rejected",
      reason: "OUTSIDE_ENROLLMENT_WINDOW",
    };
  }
  return { kind: "allowed" };
}
~~~

Quyết định `published` và thời gian ghi danh là **chính sách miền**. Controller không cần tải khóa học hoặc biết ngày mở/đóng để tự quyết định. Việc lấy Course sẽ do use case thực hiện qua port.

### 5.3. Input port và outbound ports

File minh họa **src/core/application/register-enrollment.ts**:

~~~ts
import type { LocalDate } from "../domain/local-date";
import type { Course } from "../domain/course-registration-policy";

export type RegisterEnrollmentCommand = Readonly<{
  courseId: string;
  learnerId: string;
  requestedStartDate: LocalDate | null;
}>;

export type RegisterEnrollmentResult =
  | { kind: "registered"; enrollmentId: string }
  | { kind: "course_not_found" }
  | { kind: "course_not_published" }
  | { kind: "outside_enrollment_window" }
  | { kind: "already_registered" }
  | { kind: "course_full" };

// Input port: controller gọi hợp đồng này.
export interface RegisterEnrollmentInputPort {
  execute(
    command: RegisterEnrollmentCommand,
  ): Promise<RegisterEnrollmentResult>;
}

// Outbound port: use case cần đọc dữ liệu khóa học.
export interface CourseReader {
  findById(courseId: string): Promise<Course | null>;
}

export interface Clock {
  today(): LocalDate;
}

// Hợp đồng phải bảo vệ sức chứa và uniqueness một cách nguyên tử.
export interface EnrollmentRegistrar {
  registerIfSeatAvailable(input: {
    courseId: string;
    learnerId: string;
    requestedStartDate: LocalDate;
  }): Promise<
    | { kind: "created"; enrollmentId: string }
    | { kind: "already_registered" }
    | { kind: "course_full" }
  >;
}
~~~

Các kiểu trong command và result thuộc application, không phải HTTP. `learnerId` được controller lấy từ principal đã xác thực. `EnrollmentRegistrar` là port có một bảo đảm quan trọng: **tạo ghi danh và giữ chỗ phải được thực hiện nguyên tử**. Một adapter chỉ chạy hai lệnh ghi riêng biệt mà không transaction/constraint thì chưa đáp ứng hợp đồng này.

### 5.4. Use case thực hiện quyết định nghiệp vụ

Tiếp tục file **src/core/application/register-enrollment.ts**:

~~~ts
import { decideRegistrationWindow } from
  "../domain/course-registration-policy";

export class RegisterEnrollment implements RegisterEnrollmentInputPort {
  constructor(
    private readonly courses: CourseReader,
    private readonly registrar: EnrollmentRegistrar,
    private readonly clock: Clock,
  ) {}

  async execute(
    command: RegisterEnrollmentCommand,
  ): Promise<RegisterEnrollmentResult> {
    const course = await this.courses.findById(command.courseId);
    if (!course) return { kind: "course_not_found" };

    const requestedDate = command.requestedStartDate ?? this.clock.today();
    const decision = decideRegistrationWindow(course, requestedDate);
    if (decision.kind === "rejected") {
      if (decision.reason === "OUTSIDE_ENROLLMENT_WINDOW") {
        return { kind: "outside_enrollment_window" };
      }
      return { kind: "course_not_published" };
    }

    const result = await this.registrar.registerIfSeatAvailable({
      courseId: course.id,
      learnerId: command.learnerId,
      requestedStartDate: requestedDate,
    });
    if (result.kind === "created") {
      return {
        kind: "registered",
        enrollmentId: result.enrollmentId,
      };
    }
    return result;
  }
}
~~~

Use case thực hiện đúng thứ tự:

1. Đọc khóa học qua `CourseReader`.
2. Chọn ngày yêu cầu hoặc lấy ngày hiện tại qua `Clock`.
3. Gọi chính sách miền để kiểm tra trạng thái công bố và thời gian ghi danh.
4. Gọi port đăng ký có bảo đảm nguyên tử cho sức chứa và đăng ký trùng.
5. Trả kết quả ứng dụng, không biết HTTP status.

Nếu quy tắc cho phép đăng ký phụ thuộc thêm quyền học viên, trạng thái thanh toán hoặc điều kiện tiên quyết, use case/domain service cần nhận dữ kiện tương ứng và kiểm tra. **Không thêm những điều kiện đó vào controller chỉ vì request đi qua HTTP.**

### 5.5. Bảo vệ sức chứa khi có request đồng thời

Hợp đồng `registerIfSeatAvailable` cần được thực hiện bằng một transaction hoặc cơ chế atomic update tương đương. Một cách triển khai với database quan hệ có thể theo ý tưởng:

~~~sql
BEGIN;

-- Chỉ tăng số chỗ nếu vẫn còn chỗ tại thời điểm ghi.
UPDATE courses
SET confirmed_count = confirmed_count + 1
WHERE id = :course_id
  AND confirmed_count < capacity;

-- Nếu không có dòng nào được cập nhật, kiểm tra xem học viên
-- đã đăng ký hay khóa học đã hết chỗ; kết thúc không tạo ghi danh.

INSERT INTO enrollments(enrollment_id, course_id, learner_id, start_date)
VALUES (:enrollment_id, :course_id, :learner_id, :start_date);

COMMIT;
~~~

Đây là **pseudo-SQL** để minh họa tính nguyên tử, không phải script hoàn chỉnh cho mọi database. Adapter phải rollback nếu insert thất bại, dùng unique constraint cho cặp khóa học/học viên nếu quy tắc không cho đăng ký trùng, và phân biệt kết quả duplicate với full. Khi hai request tranh chỗ cuối, chỉ một transaction được tăng count thành công.

Nếu trạng thái `published`, cửa sổ ghi danh hoặc các điều kiện khác có thể thay đổi đồng thời với thao tác giữ chỗ, adapter còn phải kiểm tra phiên bản hoặc xác nhận các điều kiện đó trong cùng transaction. Ví dụ đơn giản ở trên chỉ tập trung vào **sức chứa và uniqueness**; không nên suy ra rằng kiểm tra Course trước đó tự động được bảo vệ trước mọi thay đổi đồng thời.

## 6. Controller: binding, parsing và chuyển command

Ví dụ dùng kiểu request trung lập framework để tập trung vào trách nhiệm adapter. Express, Fastify hoặc một framework khác có thể chuyển request thực sang cấu trúc này.

### 6.1. Định nghĩa request và kết quả parse

File minh họa **src/adapters/http/enrollment-controller.ts**:

~~~ts
import { LocalDate, InvalidLocalDateError } from
  "../../core/domain/local-date";
import type {
  RegisterEnrollmentCommand,
  RegisterEnrollmentInputPort,
  RegisterEnrollmentResult,
} from "../../core/application/register-enrollment";

export type HttpRequest = Readonly<{
  params: Readonly<{ courseId?: unknown }>;
  body: unknown;
  // Được authentication middleware thiết lập.
  principal?: Readonly<{ learnerId: string }>;
}>;

export type HttpResponse = Readonly<{
  status: number;
  body: unknown;
}>;

type ParseRequestResult =
  | { kind: "ok"; command: RegisterEnrollmentCommand }
  | { kind: "invalid"; response: HttpResponse };

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" &&
    value !== null &&
    !Array.isArray(value);
}
~~~

Controller import `LocalDate` để tạo một giá trị miền hợp lệ và import input port để gọi use case. Nó **không import Course entity implementation, repository adapter hoặc framework HTTP**.

### 6.2. Binding và kiểm tra cấu trúc request

Tiếp tục file **src/adapters/http/enrollment-controller.ts**:

~~~ts
function parseEnrollmentRequest(req: HttpRequest): ParseRequestResult {
  const learnerId = req.principal?.learnerId.trim();
  if (!learnerId) {
    return {
      kind: "invalid",
      response: { status: 401, body: { error: "UNAUTHENTICATED" } },
    };
  }

  // Binding: courseId đến từ route parameter.
  if (typeof req.params.courseId !== "string") {
    return {
      kind: "invalid",
      response: { status: 400, body: { error: "MISSING_COURSE_ID" } },
    };
  }
  const courseId = req.params.courseId.trim();
  if (!courseId) {
    return {
      kind: "invalid",
      response: { status: 400, body: { error: "MISSING_COURSE_ID" } },
    };
  }

  // Body parser của framework đã parse JSON trước khi handler chạy.
  const body = req.body === undefined ? {} : req.body;
  if (!isRecord(body)) {
    return {
      kind: "invalid",
      response: { status: 400, body: { error: "INVALID_BODY" } },
    };
  }

  // Binding và kiểm tra kiểu của trường startDate.
  const rawStartDate = body.startDate;
  if (rawStartDate !== undefined && typeof rawStartDate !== "string") {
    return {
      kind: "invalid",
      response: { status: 400, body: { error: "INVALID_START_DATE" } },
    };
  }

  let requestedStartDate: LocalDate | null = null;
  if (typeof rawStartDate === "string") {
    // Kiểm tra định dạng request trước khi tạo Value Object.
    if (!/^\d{4}-\d{2}-\d{2}$/.test(rawStartDate)) {
      return {
        kind: "invalid",
        response: { status: 400, body: { error: "INVALID_START_DATE" } },
      };
    }
    try {
      requestedStartDate = LocalDate.fromIso(rawStartDate);
    } catch (error) {
      if (error instanceof InvalidLocalDateError) {
        return {
          kind: "invalid",
          response: { status: 400, body: { error: "INVALID_START_DATE" } },
        };
      }
      throw error;
    }
  }

  return {
    kind: "ok",
    command: {
      courseId,
      learnerId,
      requestedStartDate,
    },
  };
}
~~~

Một số điểm quan trọng:

- **Không nhận `learnerId` từ body.** Danh tính phải đến từ middleware xác thực hoặc cơ chế tin cậy tương đương. Nếu client gửi trường đó, controller không được dùng nó để thay principal.
- Body parser xử lý cú pháp JSON. JSON sai, body quá lớn hoặc content type không phù hợp thường được xử lý bởi middleware/framework trước controller; adapter phải ánh xạ lỗi đó thành phản hồi phù hợp.
- `startDate` là trường tùy chọn. Nếu thiếu, command giữ `null` để use case chọn ngày từ Clock port.
- Regex chỉ kiểm tra **hình dạng chuỗi**. Factory Value Object kiểm tra ngày lịch thực, ví dụ từ chối `2026-02-30`.
- Controller không kiểm tra khóa học đã publish, thời gian ghi danh hay còn chỗ. Những điều kiện này cần dữ liệu và chính sách miền.

### 6.3. Ánh xạ kết quả use case thành HTTP

Tiếp tục file **src/adapters/http/enrollment-controller.ts**:

~~~ts
function resultToHttp(
  result: RegisterEnrollmentResult,
): HttpResponse {
  switch (result.kind) {
    case "registered":
      return {
        status: 201,
        body: { enrollment_id: result.enrollmentId, status: "registered" },
      };
    case "course_not_found":
      return { status: 404, body: { error: "COURSE_NOT_FOUND" } };
    case "course_not_published":
      return { status: 409, body: { error: "COURSE_NOT_PUBLISHED" } };
    case "outside_enrollment_window":
      return { status: 409, body: { error: "OUTSIDE_ENROLLMENT_WINDOW" } };
    case "already_registered":
      return { status: 409, body: { error: "ALREADY_REGISTERED" } };
    case "course_full":
      return { status: 409, body: { error: "COURSE_FULL" } };
    default: {
      const exhaustive: never = result;
      return exhaustive;
    }
  }
}

export class EnrollmentController {
  constructor(private readonly useCase: RegisterEnrollmentInputPort) {}

  async handle(req: HttpRequest): Promise<HttpResponse> {
    const parsed = parseEnrollmentRequest(req);
    if (parsed.kind === "invalid") return parsed.response;

    const result = await this.useCase.execute(parsed.command);
    return resultToHttp(result);
  }
}
~~~

Các mã HTTP trên là **lựa chọn của hợp đồng API minh họa**, không phải mã nghiệp vụ bắt buộc. Ví dụ này dùng 409 cho các xung đột với trạng thái khóa học/ghi danh hiện tại; một API khác có thể chọn 422 cho một số trường hợp. Core chỉ trả `course_full`, `already_registered` hoặc `outside_enrollment_window`.

Controller không bắt mọi exception rồi trả 400. Lỗi database timeout, mất kết nối hoặc lỗi không dự kiến phải đi tới **exception handler ở ranh giới HTTP**, nơi có thể ghi log có correlation ID và trả 5xx an toàn. Nếu biến mọi lỗi thành lỗi request, hệ thống sẽ che giấu sự cố vận hành.

## 7. Điều gì không nên đưa vào controller?

### 7.1. Không truy vấn repository để tự quyết định

~~~ts
// Cách làm không nên: controller vừa dùng ORM vừa quyết định nghiệp vụ.
async function badController(req: any, res: any) {
  const course = await prisma.course.findUnique({
    where: { id: req.params.courseId },
  });
  if (!course || course.status !== "published") {
    return res.status(404).json({ error: "COURSE_NOT_FOUND" });
  }
  if (course.confirmedCount >= course.capacity) {
    return res.status(409).json({ error: "COURSE_FULL" });
  }
  // Tiếp tục tạo enrollment và gửi response ngay tại đây...
}
~~~

Vấn đề:

- Controller phụ thuộc ORM và schema database.
- Chính sách `published` và sức chứa chỉ tồn tại trong HTTP path; CLI/worker có thể bỏ qua.
- Kiểm tra sức chứa rồi insert là **race condition**: hai request cùng đọc chỗ cuối và cả hai đều có thể được chấp nhận.
- Test cần database thật dù mục tiêu chỉ là xác nhận quy tắc nghiệp vụ.

### 7.2. Không biến validation thành một danh sách điều kiện duy nhất

~~~ts
// Tên gọi "validate" không cho biết điều kiện thuộc tầng nào.
if (body.startDate && body.startDate < course.enrollmentOpensOn) {
  return res.status(400).json({ error: "INVALID_START_DATE" });
}
~~~

Đoạn này đang so sánh ngày yêu cầu với dữ liệu khóa học và đưa ra quyết định dựa trên **cửa sổ ghi danh**. Đó là quy tắc nghiệp vụ, không phải format validation. Controller có thể kiểm tra chuỗi ngày có dạng đúng; use case/domain mới quyết định ngày đó có được phép đăng ký không.

### 7.3. Không dùng DTO transport làm input model của core

~~~ts
// Không nên để core biết framework HTTP.
import type { Request } from "express";

export class RegisterEnrollment {
  async execute(request: Request) {
    const courseId = request.params.courseId;
    // ...
  }
}
~~~

Use case nên nhận `RegisterEnrollmentCommand` với các trường cần thiết. Khi thay Express bằng Fastify, CLI hoặc message consumer, chỉ adapter thay đổi; chính sách ứng dụng giữ nguyên.

## 8. Binding, parsing và validation trong các framework

Các framework cung cấp cơ chế tiện lợi, nhưng cần phân biệt **công cụ** với **ranh giới kiến trúc**.

| Công nghệ | Cơ chế thường gặp | Cách giữ controller đúng trách nhiệm |
| --- | --- | --- |
| Express | `req.params`, `req.query`, `req.body`, middleware | Chuyển sang command thuần; không truyền `req` vào use case |
| Fastify | JSON schema, route schema, `request.params/body` | Dùng schema cho cấu trúc/format; gọi input port sau khi parse |
| NestJS | DTO class, `ValidationPipe`, decorators | DTO là transport contract; map sang application command |
| Spring MVC | `@PathVariable`, `@RequestBody`, Bean Validation | Controller chuyển request DTO sang command; không đưa JPA entity vào core |
| ASP.NET Core | Model binding, validation attributes, request DTO | Tách API request model khỏi domain/application model |

Ví dụ với NestJS, `@IsDateString()` có thể kiểm tra định dạng ISO ở request. Tuy nhiên, việc ngày nằm trong thời gian ghi danh và khóa học đang published vẫn là quyết định nghiệp vụ. Dùng annotation không tự biến controller DTO thành domain entity.

### 8.1. Validation schema là hàng rào đầu vào, không phải nguồn sự thật duy nhất

Schema validator có thể kiểm tra:

- Field bắt buộc, field tùy chọn và kiểu dữ liệu.
- Chuỗi có độ dài giới hạn, số nằm trong miền biểu diễn.
- Enum của giao thức, pattern và cấu trúc lồng nhau.
- Kích thước body, số phần tử trong array, giới hạn request.

Nhưng core vẫn phải tự bảo vệ các invariant quan trọng. Ví dụ một CLI gọi thẳng use case không đi qua JSON schema; một message cũ có thể mang dữ liệu sai; một adapter khác có thể có lỗi mapping. **Không được tin rằng chỉ vì request đã qua controller thì mọi trạng thái domain đều hợp lệ.**

## 9. Xác thực danh tính và quyết định quyền nghiệp vụ

Authentication và authorization có liên quan nhưng không đồng nghĩa:

- **Authentication:** xác minh ai đang gửi yêu cầu. Có thể được thực hiện ở middleware, gateway hoặc adapter bảo mật.
- **Binding principal:** lấy `learnerId`, `tenantId` hoặc actor context từ kết quả xác thực đáng tin cậy.
- **Authorization/policy:** quyết định actor có được thực hiện hành động với tài nguyên cụ thể hay không. Quy tắc cần bảo vệ nghiệp vụ phải được kiểm tra trong application/domain với ngữ cảnh tin cậy.

Ví dụ, middleware xác nhận người dùng có session hợp lệ và tạo `principal.learnerId`. Controller đưa ID đó vào command. Use case hoặc domain policy vẫn phải bảo đảm người học chỉ đăng ký trong phạm vi họ được phép, hoặc quản trị viên có đúng quyền khi ghi danh thay người khác.

**Không lấy actor ID từ body để thay principal.** Nếu endpoint cho phép quản trị viên thao tác thay học viên, đó phải là một use case/quyền được mô hình hóa rõ, có actor và subject tách biệt, có audit log phù hợp.

## 10. Xử lý lỗi theo tầng

Lỗi nên được phân loại để controller không phải đoán mọi trường hợp:

| Tình huống | Nơi phát hiện chủ yếu | Ví dụ phản hồi HTTP |
| --- | --- | --- |
| JSON không hợp lệ | Body parser/middleware | 400 |
| Thiếu courseId hoặc sai kiểu startDate | Controller/schema validator | 400 |
| Ngày lịch không tồn tại | Value Object/parser miền | 400 theo hợp đồng API |
| Không có principal hợp lệ | Authentication middleware/adapter | 401 |
| Course không tồn tại | Use case qua repository port | 404 |
| Course chưa công bố | Domain/use case | 409 |
| Ngoài thời gian ghi danh | Domain/use case | 409 hoặc 422 theo API contract |
| Học viên đã đăng ký | Use case qua kết quả port | 409 |
| Không còn chỗ | Use case nhận kết quả atomic registrar | 409 |
| Database timeout | Infrastructure adapter | 5xx có kiểm soát |
| Lỗi lập trình không dự kiến | Global exception handler | 500, có log và correlation ID |

Không nên đưa thông tin nội bộ như SQL, connection string, stack trace hoặc token vào response. Error code công khai cần ổn định và có tài liệu; thông điệp chi tiết phục vụ debug thuộc log có kiểm soát.

### 10.1. Lỗi nghiệp vụ không nhất thiết là exception

Các kết quả dự kiến như `course_full` hoặc `already_registered` có thể được biểu diễn bằng **discriminated union** như ví dụ. Lỗi hạ tầng hoặc trạng thái dữ liệu hỏng có thể dùng exception hoặc kiểu lỗi riêng tùy quy ước. Điều quan trọng là phân biệt:

- Kết quả nghiệp vụ có thể dự đoán.
- Request không hợp lệ theo hợp đồng giao thức.
- Lỗi kỹ thuật khiến hệ thống không thể hoàn thành.

Nếu use case trả `course_not_found`, controller có thể ánh xạ thành 404. Nếu database timeout, không được giả vờ trả 404.

## 11. Kiểm thử controller và use case riêng biệt

### 11.1. Test binding/parsing và việc không gọi use case khi request sai

File minh họa **test/enrollment-controller.test.ts** dùng Vitest:

~~~ts
import { describe, expect, it, vi } from "vitest";
import {
  EnrollmentController,
  type HttpRequest,
} from "../src/adapters/http/enrollment-controller";
import type {
  RegisterEnrollmentInputPort,
} from "../src/core/application/register-enrollment";

function makeRequest(overrides: Partial<HttpRequest> = {}): HttpRequest {
  return {
    params: { courseId: "CLEAN-101" },
    body: { startDate: "2026-12-15" },
    principal: { learnerId: "learner-7" },
    ...overrides,
  };
}

describe("EnrollmentController", () => {
  it("bind path, body và principal thành command", async () => {
    const execute = vi.fn(async () => ({
      kind: "registered" as const,
      enrollmentId: "enr-1",
    }));
    const useCase: RegisterEnrollmentInputPort = { execute };
    const controller = new EnrollmentController(useCase);

    const response = await controller.handle(makeRequest());

    expect(execute).toHaveBeenCalledWith({
      courseId: "CLEAN-101",
      learnerId: "learner-7",
      requestedStartDate: expect.objectContaining({
        iso: "2026-12-15",
      }),
    });
    expect(response).toEqual({
      status: 201,
      body: { enrollment_id: "enr-1", status: "registered" },
    });
  });

  it("từ chối date sai format trước khi gọi use case", async () => {
    const execute = vi.fn();
    const controller = new EnrollmentController({ execute });

    const response = await controller.handle(makeRequest({
      body: { startDate: "15/12/2026" },
    }));

    expect(response).toEqual({
      status: 400,
      body: { error: "INVALID_START_DATE" },
    });
    expect(execute).not.toHaveBeenCalled();
  });

  it("từ chối ngày không tồn tại trên lịch", async () => {
    const execute = vi.fn();
    const controller = new EnrollmentController({ execute });

    const response = await controller.handle(makeRequest({
      body: { startDate: "2026-02-30" },
    }));

    expect(response).toMatchObject({
      status: 400,
      body: { error: "INVALID_START_DATE" },
    });
    expect(execute).not.toHaveBeenCalled();
  });

  it("không dùng learnerId do client gửi trong body", async () => {
    const execute = vi.fn(async () => ({
      kind: "registered" as const,
      enrollmentId: "enr-1",
    }));
    const controller = new EnrollmentController({ execute });

    await controller.handle(makeRequest({
      body: {
        startDate: "2026-12-15",
        learnerId: "victim-learner",
      },
    }));

    expect(execute).toHaveBeenCalledWith(
      expect.objectContaining({ learnerId: "learner-7" }),
    );
  });

  it("ánh xạ kết quả course_full sang HTTP 409", async () => {
    const useCase: RegisterEnrollmentInputPort = {
      async execute() {
        return { kind: "course_full" };
      },
    };
    const response = await new EnrollmentController(useCase)
      .handle(makeRequest());

    expect(response).toEqual({
      status: 409,
      body: { error: "COURSE_FULL" },
    });
  });
});
~~~

Các test trên tập trung vào controller như adapter: **đọc đúng nguồn dữ liệu, từ chối request sai cấu trúc, không gọi use case khi parse thất bại, và ánh xạ output**. Chúng không kiểm tra database hoặc quy tắc thời gian ghi danh.

### 11.2. Test use case/domain với fake ports

Use case cần được kiểm tra mà không tạo HTTP request. Ví dụ dưới đây xác nhận khóa học chưa công bố bị từ chối trước khi yêu cầu giữ chỗ:

~~~ts
import { expect, it, vi } from "vitest";
import { LocalDate } from "../src/core/domain/local-date";
import { RegisterEnrollment } from
  "../src/core/application/register-enrollment";

it("từ chối course chưa published mà không giữ chỗ", async () => {
  const opens = LocalDate.fromIso("2026-12-01");
  const closes = LocalDate.fromIso("2026-12-31");
  const registrar = {
    registerIfSeatAvailable: vi.fn(),
  };
  const useCase = new RegisterEnrollment(
    {
      async findById() {
        return {
          id: "CLEAN-101",
          status: "draft" as const,
          enrollmentOpensOn: opens,
          enrollmentClosesOn: closes,
        };
      },
    },
    registrar,
    { today: () => LocalDate.fromIso("2026-12-15") },
  );

  const result = await useCase.execute({
    courseId: "CLEAN-101",
    learnerId: "learner-7",
    requestedStartDate: null,
  });

  expect(result).toEqual({ kind: "course_not_published" });
  expect(registrar.registerIfSeatAvailable).not.toHaveBeenCalled();
});

it("không gọi registrar khi ngày nằm ngoài cửa sổ ghi danh", async () => {
  const registrar = { registerIfSeatAvailable: vi.fn() };
  const useCase = new RegisterEnrollment(
    {
      async findById() {
        return {
          id: "CLEAN-101",
          status: "published" as const,
          enrollmentOpensOn: LocalDate.fromIso("2026-12-01"),
          enrollmentClosesOn: LocalDate.fromIso("2026-12-20"),
        };
      },
    },
    registrar,
    { today: () => LocalDate.fromIso("2026-12-15") },
  );

  const result = await useCase.execute({
    courseId: "CLEAN-101",
    learnerId: "learner-7",
    requestedStartDate: LocalDate.fromIso("2026-12-21"),
  });

  expect(result).toEqual({ kind: "outside_enrollment_window" });
  expect(registrar.registerIfSeatAvailable).not.toHaveBeenCalled();
});
~~~

Test use case chứng minh **quyết định nghiệp vụ** và thứ tự gọi port. Để kiểm tra tính đúng đắn khi nhiều request tranh chỗ cuối, cần integration test với database/adapter thật và hai transaction đồng thời; fake tuần tự không chứng minh được atomicity.

### 11.3. Những kiểm thử bổ sung

| Tầng | Các trường hợp nên kiểm tra |
| --- | --- |
| Request parser/controller | Thiếu path, body là array/null, sai kiểu, date sai format, principal thiếu, body quá lớn |
| Value Object | Năm nhuận, ngày cuối tháng, ngày không tồn tại, format không chuẩn |
| Domain/use case | Course draft, ngoài cửa sổ, không tìm thấy, actor không có quyền, dữ liệu trạng thái không hợp lệ |
| Outbound adapter | Unique constraint, conditional update, transaction rollback, lỗi DB |
| Integration/concurrency | Hai request tranh chỗ cuối, request lặp, hai request cùng học viên/khóa học |
| HTTP contract | Status, JSON field, error code, không lộ stack trace hoặc dữ liệu nội bộ |

## 12. Những lỗi thường gặp khi controller ôm quá nhiều trách nhiệm

| Dấu hiệu | Hệ quả | Cách sửa |
| --- | --- | --- |
| Controller truy vấn ORM và tự quyết định đủ điều kiện | Business rule chỉ được áp dụng qua HTTP | Chuyển quyết định sang use case/domain, truy cập dữ liệu qua port |
| Controller nhận `learnerId` từ body | Client có thể giả danh người khác | Lấy actor từ principal đã xác thực |
| Controller truyền nguyên `Request` vào use case | Core phụ thuộc framework | Tạo command trung lập với giao thức |
| Regex ngày tháng được dùng thay mọi validation | Chuỗi có hình thức đúng nhưng ngày không tồn tại | Parse sang Value Object kiểm tra lịch |
| Controller kiểm tra sức chứa rồi insert riêng | Race condition, có thể vượt capacity | Port có transaction/atomic update và unique constraint |
| Mọi lỗi đều bị catch và trả 400 | Lỗi DB/server bị hiểu nhầm là request sai | Phân loại lỗi, dùng global exception handler |
| Controller tính giá, giảm giá hoặc quyền lợi | Quy tắc bị lặp giữa HTTP, CLI và worker | Đưa vào domain service/use case |
| Controller tạo repository/client trực tiếp | Composition root bị phân tán | Inject input port; bootstrap lắp implementation |
| Dùng cùng một DTO cho JSON và domain entity | Lộ field nội bộ, thay schema kéo core đổi | Mapper tại adapter và output/input model rõ ràng |
| Controller có quá nhiều nhánh nghiệp vụ | Khó test và khó tái sử dụng use case | Giữ controller ở vai trò chuyển đổi và điều phối đầu vào |

## 13. Quy trình thiết kế controller mới

Khi xây một endpoint mới, hãy đi theo trình tự:

1. **Đọc hợp đồng giao thức:** route, query, header, body, response, mã lỗi, kích thước và giới hạn request.
2. **Liệt kê nguồn dữ liệu:** trường nào từ path, trường nào từ body, actor/tenant lấy từ principal nào; không tin dữ liệu định danh do client tự khai.
3. **Xác định schema và parsing:** kiểu bắt buộc/tùy chọn, format ngày/tiền/ID, null semantics, giới hạn chuỗi và array.
4. **Tạo input command trung lập:** chỉ chứa dữ kiện mà use case cần, không chứa object framework.
5. **Đưa quyết định nghiệp vụ vào core:** trạng thái khóa học, quyền, thời gian, hạn mức, điều kiện và bất biến.
6. **Thiết kế outbound port nếu cần I/O:** repository, gateway hoặc atomic registrar; nêu rõ bảo đảm của hợp đồng.
7. **Ánh xạ kết quả và lỗi:** application result sang HTTP response; không để HTTP status đi ngược vào domain.
8. **Kiểm thử từng tầng:** parser/controller, domain/use case, adapter contract và integration/concurrency theo rủi ro.
9. **Lắp ghép tại composition root:** framework route gọi controller; controller nhận input port; use case nhận outbound port.

### Checklist review

- Controller có chỉ biết protocol và input/output model không?
- Mọi dữ liệu đầu vào đã được bind từ đúng nguồn chưa?
- Có trường nào đang tin từ body nhưng phải lấy từ principal không?
- Parsing có kiểm tra kiểu và format trước khi gọi use case không?
- Value Object/domain có bảo vệ bất biến nếu use case được gọi từ kênh khác không?
- Điều kiện nghiệp vụ có bị lặp trong controller không?
- Có race condition giữa bước kiểm tra và ghi dữ liệu không?
- Lỗi request, lỗi nghiệp vụ và lỗi hạ tầng có được phân biệt không?
- Core có import framework hoặc adapter cụ thể không?
- Có test xác nhận controller không gọi use case khi request sai và use case không phụ thuộc HTTP không?

## 14. Câu hỏi vận dụng

1. Một request có `courseId` đúng format nhưng khóa học ở trạng thái `draft`. Đây là lỗi parsing hay quyết định nghiệp vụ? Vì sao?
2. Nếu `startDate` là chuỗi `2026-02-30`, controller nên xử lý ra sao? Vì sao chỉ kiểm tra regex là chưa đủ?
3. Vì sao controller không nên nhận `learnerId` từ body trong endpoint ghi danh?
4. Một endpoint kiểm tra `confirmedCount < capacity` rồi gọi insert. Vì sao điều kiện này vẫn có thể sai khi hai request chạy đồng thời?
5. Nếu database timeout, có nên trả 404 hoặc `COURSE_NOT_FOUND` không?
6. Khi chuyển endpoint từ HTTP sang message consumer, những quy tắc nào phải tiếp tục được áp dụng?

**Gợi ý:** (1) quyết định nghiệp vụ thuộc domain/use case; (2) parse qua Value Object kiểm tra ngày lịch; (3) tránh giả danh, actor lấy từ principal tin cậy; (4) hai request có thể cùng đọc một chỗ cuối, cần atomic update/transaction/constraint; (5) không, timeout là lỗi hạ tầng; (6) toàn bộ chính sách công bố, cửa sổ ghi danh, quyền, trùng lặp và sức chứa phải được use case/domain bảo vệ.

## 15. Kết luận

Controller trong Clean Architecture là **inbound adapter**, chịu trách nhiệm binding, parsing, kiểm tra cấu trúc/định dạng và chuyển dữ liệu sang input command. Nó lấy actor từ ngữ cảnh xác thực đáng tin cậy, gọi input port và chuyển kết quả ứng dụng thành response của giao thức. Controller không sở hữu quyết định khóa học có được ghi danh, học viên có đủ quyền, còn chỗ hay đã đăng ký hay chưa.

Khi tách rõ **validation đầu vào** khỏi **bất biến miền và quyết định nghiệp vụ**, cùng một use case có thể được gọi từ HTTP, CLI hoặc worker mà vẫn tuân thủ một bộ quy tắc. Các adapter có thể thay đổi theo framework và giao thức; entity, use case, boundary và chính sách ở vòng trong tiếp tục độc lập, dễ kiểm thử và dễ tái cấu trúc theo Dependency Rule.
