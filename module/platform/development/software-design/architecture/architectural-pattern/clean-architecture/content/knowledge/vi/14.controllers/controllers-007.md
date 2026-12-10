# Tái sử dụng cùng use case qua REST controller, CLI và message consumer

## 1. Ba cửa vào, một hành động nghiệp vụ

Một nền tảng học tập cho phép người học **gửi đăng ký khóa học**. Yêu cầu có thể được kích hoạt bằng ba cơ chế:

- Web/mobile gửi HTTP `POST /courses/course-9/enrollments` tới REST controller.
- Người học đã xác thực chạy lệnh `learning enroll --student student-7 --course course-9` trong CLI.
- Một hệ thống nội bộ phát **command message** yêu cầu đăng ký theo một workflow đã được ủy quyền.

Trong cả ba trường hợp, nếu ý định là cùng một hành động **tự đăng ký**, nghiệp vụ phải bảo đảm: người học có quyền đăng ký cho chính mình; khóa học tồn tại và còn nhận đăng ký; không tạo trùng; dữ liệu đồng thời không làm hỏng invariant.

Nếu từng controller viết nghiệp vụ riêng, hệ thống dễ xuất hiện:

~~~text
REST:     xác thực + kiểm tra deadline + SQL INSERT + JSON
CLI:      kiểm tra deadline khác một chút + SQL INSERT + stdout
Consumer: tin message hợp lệ + SQL INSERT + ACK
~~~

Khi chính sách thay đổi, có thể REST từ chối đăng ký quá hạn nhưng CLI cho phép, hoặc broker giao message hai lần khiến có hai bản ghi. Trong **Clean Architecture**, ba kênh phải chuyển dữ liệu về **một input port và một use case dùng chung**, không sao chép chính sách ở từng kênh.

Bài học thuộc chương **Controller**, trong module dùng Clean Architecture để tách chính sách nghiệp vụ khỏi UI, cơ sở dữ liệu và framework theo **Dependency Rule**. Đây không phải quy tắc ép mọi loại message hoặc mọi tác nhân vào cùng use case: chỉ tái sử dụng khi mục tiêu, quyền và kết quả thực sự tương thích.

Mục tiêu:

1. Phân biệt input port, inbound adapter, use case, outbound port và presenter.
2. Xây một command/result độc lập với REST, CLI và broker.
3. Ánh xạ request, args và message đã xác minh vào cùng `SubmitEnrollment`.
4. Xử lý xác thực, phân quyền và validation đúng từng ranh giới.
5. Ánh xạ result thành HTTP status, CLI exit code và ACK/retry/dead-letter.
6. Phân biệt command message với domain event và kiểm soát redelivery/idempotency.
7. Kiểm thử use case một lần, cùng với các test chuyên biệt cho adapter.

Các mã định danh, điều kiện khóa học và quy tắc unique dưới đây là **giả định minh họa**, không mặc nhiên áp dụng cho mọi sản phẩm.

## 2. Controller là adapter, không phải use case

REST controller là một **inbound adapter** ở lớp Interface Adapters. CLI command handler và message consumer cũng có thể giữ vai trò inbound adapter, dù chúng không phải controller HTTP.

~~~mermaid
flowchart LR
    REST["REST Controller"] -->|"command"| UC["SubmitEnrollment<br/>Input Port / Use Case"]
    CLI["CLI Handler"] -->|"command"| UC
    MSG["Message Consumer"] -->|"command"| UC
    UC --> DOMAIN["Domain Policy"]
    UC --> R["CourseReader<br/>Outbound Port"]
    UC --> W["EnrollmentRegistrar<br/>Outbound Port"]
    PG["Persistence Adapters"] -.->|"implements"| R
    PG -.->|"implements"| W
    PG --> DB[("Database")]
    UC --> OUT["Application Result"]
    OUT --> HTTP["HTTP Presenter"]
    OUT --> TXT["CLI Formatter"]
    OUT --> ACK["Message Outcome + ACK Policy"]
~~~

- **Input port:** hợp đồng của use case cho phép bên ngoài yêu cầu thực hiện một mục tiêu.
- **Inbound adapter:** parse dữ liệu, xác minh actor từ kênh và gọi input port.
- **Use case:** điều phối nghiệp vụ, domain policy và các outbound ports.
- **Outbound port:** năng lực đọc/ghi/lấy thời gian mà use case cần, được mô tả bằng ngôn ngữ nghiệp vụ.
- **Outbound adapter:** hiện thực port qua database, API hoặc công nghệ khác.
- **Presenter:** biến application result thành định dạng của kênh.

Sơ đồ thể hiện tương tác khái quát. **Chiều phụ thuộc mã nguồn** phải hướng vào trong: REST/CLI/consumer có thể import hợp đồng application; application không import Express, `process.argv`, RabbitMQ hoặc Kafka SDK.

### Một quy tắc kiểm tra ranh giới

Nếu trong domain xuất hiện `if (channel === "queue") skipDeadline()` hoặc trong use case có `res.status(201)`, phần trong đã bị ảnh hưởng bởi cơ chế bên ngoài. Nếu các kênh thật sự cần chính sách khác nhau, hãy mô hình hóa khác biệt bằng **hành động hoặc policy có nghĩa**, không dùng tên kênh làm cờ bỏ qua nghiệp vụ.

## 3. Điều gì chung và điều gì khác nhau giữa ba kênh?

| Chiều so sánh | REST | CLI | Message consumer |
| --- | --- | --- | --- |
| Điểm kích hoạt | HTTP request | Terminal command | Broker delivery |
| Danh tính | JWT/session đã kiểm chứng | CLI login/credential đã kiểm chứng | Producer và actor binding đã xác minh |
| Input thô | URL, body JSON, headers | Flags, args | Payload, headers, schema/version |
| Output | HTTP status + JSON | Exit code + stdout/stderr | Outcome message, ACK/retry/DLQ |
| Gửi lại | Client retry | Người dùng chạy lại | Broker có thể redeliver tự động |
| Thời điểm | Thường gần lúc người dùng bấm | Thời điểm chạy command | Có thể xử lý trễ trong queue |
| Lỗi tạm | 5xx và chính sách retry | Exit khác 0 | Backoff/retry có giới hạn |
| Lỗi cố định | 4xx | Thông báo nhập liệu | Reject/quarantine/dead-letter |
| Semantics hoàn tất | Response cho request | Lệnh kết thúc | ACK là delivery được xử lý, không nhất thiết đăng ký thành công |

**Phần được tái sử dụng:** command, domain policy, quyền của hành động, logic của use case và application result. **Phần adapter giữ riêng:** cách xác minh actor, parse dữ liệu, trình bày result, timeout và chính sách delivery.

Không nên để REST controller gọi trực tiếp SQL trong khi CLI gọi use case: khi đó **một trong ba kênh đã vượt qua ranh giới**.

## 4. Chốt mục tiêu chung trước khi tái sử dụng

Giả sử sản phẩm xác nhận các quy tắc cho luồng tự phục vụ:

- Actor phải là **chính người học** được đăng ký. Đăng ký hộ bởi quản trị viên là một use case/policy khác.
- Khóa học phải tồn tại, có trạng thái `PUBLISHED`, chưa quá hạn.
- Mỗi cặp `studentId + courseId` chỉ có một lượt đăng ký trong phạm vi bài học.
- Nếu bản ghi đã tồn tại, gửi lại trả `already-enrolled` với ID gốc, **kể cả sau khi khóa học đóng**.
- Nếu trạng thái/phiên bản Course thay đổi giữa lúc kiểm tra và tạo mới, không ghi theo snapshot cũ.
- Email chào mừng không phải điều kiện để coi đăng ký đã commit.

Từ đó, một câu mô tả use case là:

> **SubmitEnrollment:** người học có danh tính đã xác thực yêu cầu hệ thống bảo đảm một lượt đăng ký hợp lệ cho khóa học theo chính sách tự phục vụ.

Bảng quyết định:

| Kịch bản | Có dùng cùng `SubmitEnrollment`? | Vì sao? |
| --- | --- | --- |
| Web của người học | Có | Cùng actor và ý định |
| CLI của người học đã xác thực | Có | Chỉ khác giao diện |
| Command được chuyển tiếp từ nguồn tin cậy đại diện đúng người học | Có, sau verification | Cùng mục tiêu |
| Event `EnrollmentCreated` thông báo đăng ký đã có | **Không** | Đây là sự thật đã xảy ra |
| Admin đăng ký hộ | Không mặc định | Actor và authorization khác |
| Batch job tự cấp đăng ký bắt buộc | Không mặc định | Chính sách và vòng đời có thể khác |
| Consumer gửi thư xác nhận | Không | Mục tiêu là thông báo, không phải đăng ký |

**Tái sử dụng chính sách khác tái sử dụng cả quy trình.** Hai use case khác nhau vẫn có thể dùng chung domain policy, nhưng không được giả mạo actor hoặc lách guard để buộc chúng thành một use case.

## 5. Input command và result dùng chung

~~~typescript
// application/enrollment/contracts.ts
export type SubmitEnrollmentCommand = Readonly<{
  actorStudentId: string;
  studentId: string;
  courseId: string;
}>;

export type SubmitEnrollmentResult =
  | { kind: "created"; enrollmentId: string }
  | { kind: "already-enrolled"; enrollmentId: string }
  | { kind: "course-not-found" }
  | { kind: "not-authorized" }
  | {
      kind: "course-unavailable";
      reason: "NOT_PUBLISHED" | "DEADLINE_PASSED";
    }
  | { kind: "conflict"; reason: "COURSE_CHANGED" };

export interface SubmitEnrollmentInputPort {
  execute(
    command: SubmitEnrollmentCommand
  ): Promise<SubmitEnrollmentResult>;
}
~~~

Tại sao dùng `actorStudentId` và `studentId` riêng? Để application có thể bảo vệ quy tắc **người học chỉ tự đăng ký**, bất kể command được đưa vào từ kênh nào. `actorStudentId` phải đến từ **nguồn xác thực**; client không được tự tuyên bố nó trong body/flags/payload chưa xác minh.

Không có `Express.Request`, `ProcessExitCode`, `BrokerMessage` hoặc `Prisma.Record` trong hợp đồng. Nếu business result trả `false`, caller không biết đang thiếu quyền, thiếu khóa học hay gặp xung đột; discriminated union giúp làm rõ.

Một cách tổ chức nhỏ có thể không cần interface riêng mà dùng class `SubmitEnrollment.execute` như input port. Interface hữu ích khi muốn công bố hợp đồng, thay thế implementation hoặc mock trong test; **không phải mọi method đều cần một interface vì hình thức**.

## 6. Value Object và domain policy không biết kênh gọi

### 6.1. ID được xác minh ở runtime

~~~typescript
// domain/identifiers.ts
export class InvalidDomainIdentifier extends Error {
  constructor(public readonly code: string) {
    super(code);
    this.name = "InvalidDomainIdentifier";
  }
}

export class StudentId {
  private constructor(public readonly value: string) {
    Object.freeze(this);
  }

  static from(raw: unknown): StudentId {
    if (
      typeof raw !== "string" ||
      !/^student-[a-z0-9]{1,24}$/.test(raw)
    ) {
      throw new InvalidDomainIdentifier("INVALID_STUDENT_ID");
    }
    return new StudentId(raw);
  }

  equals(other: StudentId): boolean {
    return this.value === other.value;
  }
}

export class CourseId {
  private constructor(public readonly value: string) {
    Object.freeze(this);
  }

  static from(raw: unknown): CourseId {
    if (
      typeof raw !== "string" ||
      !/^course-[a-z0-9]{1,24}$/.test(raw)
    ) {
      throw new InvalidDomainIdentifier("INVALID_COURSE_ID");
    }
    return new CourseId(raw);
  }
}
~~~

Regex ở đây là **quy ước ví dụ**; một miền dùng UUID hoặc phân biệt hoa–thường khác cần quy tắc khác. Không để REST tự lowercase còn CLI giữ nguyên nếu miền không cho phép chuẩn hóa như vậy.

### 6.2. Chính sách khóa học là phép quyết định thuần

~~~typescript
// domain/course-availability.ts
export type PublicationStatus =
  | "DRAFT"
  | "PUBLISHED"
  | "ARCHIVED";

export type CourseAvailabilityFacts = Readonly<{
  publicationStatus: PublicationStatus;
  enrollmentClosesAtMs: number;
}>;

export type EnrollmentAvailability =
  | { kind: "open" }
  | {
      kind: "closed";
      reason: "NOT_PUBLISHED" | "DEADLINE_PASSED";
    };

function validTime(raw: unknown): raw is number {
  return typeof raw === "number" &&
    Number.isSafeInteger(raw) &&
    raw >= 0 &&
    raw <= 8_640_000_000_000_000;
}

export function assessEnrollmentAvailability(
  facts: CourseAvailabilityFacts,
  evaluatedAtMs: number
): EnrollmentAvailability {
  if (
    !validTime(evaluatedAtMs) ||
    !validTime(facts.enrollmentClosesAtMs)
  ) {
    throw new Error("INVALID_COURSE_TIME");
  }

  if (facts.publicationStatus !== "PUBLISHED") {
    return { kind: "closed", reason: "NOT_PUBLISHED" };
  }

  // Minh họa: đúng tại deadline vẫn được phép.
  return evaluatedAtMs <= facts.enrollmentClosesAtMs
    ? { kind: "open" }
    : { kind: "closed", reason: "DEADLINE_PASSED" };
}
~~~

Hàm này không gọi `Date.now()`. Application lấy thời gian từ `Clock` port rồi truyền vào. Một message đến trễ có thể được xét theo **thời điểm xử lý**, không phải thời điểm producer gửi; lựa chọn đó phải được nêu trong hợp đồng nghiệp vụ.

## 7. Outbound ports mô tả yêu cầu, không sao chép SDK

~~~typescript
// application/enrollment/ports.ts
import type {
  CourseId,
  StudentId
} from "../../domain/identifiers";
import type {
  CourseAvailabilityFacts
} from "../../domain/course-availability";

export type CourseForEnrollment = Readonly<{
  id: CourseId;
  facts: CourseAvailabilityFacts;
  revision: number;
}>;

export interface CourseReader {
  findById(id: CourseId): Promise<CourseForEnrollment | null>;
}

export interface Clock {
  nowMs(): number;
}

export type RegistrationReceipt = Readonly<{
  enrollmentId: string;
}>;

export type RegistrationOutcome =
  | { kind: "created"; receipt: RegistrationReceipt }
  | { kind: "already-enrolled"; receipt: RegistrationReceipt }
  | { kind: "course-changed" };

export interface EnrollmentRegistrar {
  findExisting(
    studentId: StudentId,
    courseId: CourseId
  ): Promise<RegistrationReceipt | null>;

  registerOnce(input: {
    studentId: StudentId;
    courseId: CourseId;
    expectedCourseRevision: number;
    evaluatedAtMs: number;
  }): Promise<RegistrationOutcome>;
}
~~~

**Các bảo đảm thiết yếu của port:**

1. `findExisting` chỉ trả bản đã được commit; không được biến lỗi database thành `null`.
2. `registerOnce` thực thi uniqueness theo business key **một cách nguyên tử**, kể cả request đồng thời nhiều process.
3. `already-enrolled` trả **ID gốc**, không tạo bản ghi mới, không phát lại sự kiện tạo.
4. `course-changed` cho biết dữ kiện Course quan trọng đã khác snapshot; chỉ tăng version client-side để vượt guard là sai.
5. `evaluatedAtMs` xác định thời điểm use case đánh giá. Nếu nghiệp vụ yêu cầu điều kiện hợp lệ **tại commit**, phải bảo đảm thêm ở adapter/transaction theo một mốc thời gian tin cậy.
6. Khi ghi Enrollment và outbox event phải thành công cùng nhau, adapter cần transaction phù hợp.

`findExisting` trước kiểm tra điều kiện tạo mới giúp redelivery sau commit nhận ra bản đăng ký gốc dù Course sau đó đã đóng. Tuy nhiên, `registerOnce` vẫn phải bảo vệ race giữa lần đọc “chưa có” và lần chèn.

## 8. Use case duy nhất được cả ba adapter gọi

~~~typescript
// application/enrollment/submit-enrollment.ts
import {
  StudentId, CourseId
} from "../../domain/identifiers";
import {
  assessEnrollmentAvailability
} from "../../domain/course-availability";
import type {
  SubmitEnrollmentCommand,
  SubmitEnrollmentResult,
  SubmitEnrollmentInputPort
} from "./contracts";
import type {
  CourseReader, EnrollmentRegistrar, Clock
} from "./ports";

export class SubmitEnrollment implements SubmitEnrollmentInputPort {
  constructor(
    private readonly courses: CourseReader,
    private readonly registrations: EnrollmentRegistrar,
    private readonly clock: Clock
  ) {}

  async execute(
    command: SubmitEnrollmentCommand
  ): Promise<SubmitEnrollmentResult> {
    const actor = StudentId.from(command.actorStudentId);
    const student = StudentId.from(command.studentId);
    const courseId = CourseId.from(command.courseId);

    if (!actor.equals(student)) {
      return { kind: "not-authorized" };
    }

    // Gửi lại sau commit không được tạo trùng, kể cả Course đóng.
    const existing = await this.registrations.findExisting(
      student, courseId
    );
    if (existing) {
      return {
        kind: "already-enrolled",
        enrollmentId: existing.enrollmentId
      };
    }

    const course = await this.courses.findById(courseId);
    if (!course) {
      return { kind: "course-not-found" };
    }

    const evaluatedAtMs = this.clock.nowMs();
    const availability = assessEnrollmentAvailability(
      course.facts, evaluatedAtMs
    );

    if (availability.kind === "closed") {
      return {
        kind: "course-unavailable",
        reason: availability.reason
      };
    }

    const saved = await this.registrations.registerOnce({
      studentId: student,
      courseId,
      expectedCourseRevision: course.revision,
      evaluatedAtMs
    });

    switch (saved.kind) {
      case "created":
        return {
          kind: "created",
          enrollmentId: saved.receipt.enrollmentId
        };
      case "already-enrolled":
        return {
          kind: "already-enrolled",
          enrollmentId: saved.receipt.enrollmentId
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

Use case không nhận `HTTP request`, không in terminal, không ACK broker và không phụ thuộc câu SQL cụ thể. Tất cả kênh đi qua cùng các guard.

**Chú ý về quyền:** chính sách tự phục vụ ở đây so hai `StudentId`. Một kênh không thể bỏ qua kiểm tra này nếu gọi cùng input port, nhưng nó vẫn có thể giả mạo actor nếu inbound adapter không xác minh danh tính. Vì vậy ranh giới tin cậy phải được thực hiện tại mỗi kênh.

## 9. REST controller: parse HTTP và trình bày JSON

REST endpoint minh họa:

~~~http
POST /courses/course-9/enrollments
Authorization: Bearer <verified-token>
Content-Type: application/json

{"studentId":"student-7"}
~~~

`verified-token` chỉ là placeholder. REST middleware phải xác minh token rồi cung cấp actor qua một bối cảnh đáng tin cậy. Body không được dùng để tự định danh người gọi.

### 9.1. Runtime parse input

~~~typescript
// adapters/http/submit-enrollment-controller.ts
import type {
  SubmitEnrollmentInputPort,
  SubmitEnrollmentResult
} from "../../application/enrollment/contracts";
import {
  InvalidDomainIdentifier
} from "../../domain/identifiers";

type AuthenticatedRequest = Readonly<{
  params: Record<string, unknown>;
  body: unknown;
  authenticatedStudentId: string | null;
}>;

type HttpReply = Readonly<{
  status: number;
  body: Record<string, unknown>;
}>;

function isRecord(raw: unknown): raw is Record<string, unknown> {
  return typeof raw === "object" &&
    raw !== null &&
    !Array.isArray(raw);
}

function parseBody(raw: unknown):
  | { ok: true; studentId: string }
  | { ok: false } {
  if (
    !isRecord(raw) ||
    typeof raw.studentId !== "string" ||
    !raw.studentId.trim()
  ) {
    return { ok: false };
  }

  // Chỉ lấy field được API cho phép; không mass-assign status.
  return { ok: true, studentId: raw.studentId };
}
~~~

`req.body as SubmitEnrollmentCommand` không phải runtime validation. API adapter nên kiểm tra shape/kiểu, còn factory miền kiểm tra ID có nghĩa.

### 9.2. HTTP presenter

~~~typescript
// adapters/http/submit-enrollment-controller.ts (tiếp theo)
function present(result: SubmitEnrollmentResult): HttpReply {
  switch (result.kind) {
    case "created":
      return {
        status: 201,
        body: {
          outcome: "created",
          enrollmentId: result.enrollmentId
        }
      };
    case "already-enrolled":
      return {
        status: 200,
        body: {
          outcome: "already-enrolled",
          enrollmentId: result.enrollmentId
        }
      };
    case "course-not-found":
      return {
        status: 404,
        body: { code: "COURSE_NOT_FOUND" }
      };
    case "not-authorized":
      return {
        status: 403,
        body: { code: "NOT_AUTHORIZED" }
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

Các mã HTTP là lựa chọn của API minh họa; chúng không thuộc domain. Một API có thể chọn 422 cho điều kiện nghiệp vụ hoặc 404 thay 403 theo chính sách tránh tiết lộ thông tin.

### 9.3. HTTP controller gọi input port

~~~typescript
// adapters/http/submit-enrollment-controller.ts (tiếp theo)
export async function postEnrollment(
  req: AuthenticatedRequest,
  useCase: SubmitEnrollmentInputPort
): Promise<HttpReply> {
  if (!req.authenticatedStudentId) {
    return {
      status: 401,
      body: { code: "UNAUTHENTICATED" }
    };
  }

  const courseId = req.params.courseId;
  const body = parseBody(req.body);

  if (
    typeof courseId !== "string" ||
    !courseId.trim() ||
    !body.ok
  ) {
    return {
      status: 400,
      body: { code: "INVALID_REQUEST" }
    };
  }

  try {
    const result = await useCase.execute({
      actorStudentId: req.authenticatedStudentId,
      studentId: body.studentId,
      courseId
    });

    return present(result);
  } catch (error) {
    if (error instanceof InvalidDomainIdentifier) {
      return {
        status: 400,
        body: { code: error.code }
      };
    }
    throw error; // HTTP global handler phân loại lỗi ngoài dự kiến.
  }
}
~~~

Controller không đọc database, không trực tiếp gọi `EnrollmentRegistrar` và không tự áp dụng policy ngày hết hạn. Lỗi timeout của DB không được biến thành `course-not-found` chỉ vì tiện map HTTP.

## 10. CLI adapter: args và exit code nằm ngoài use case

Lệnh ví dụ:

~~~text
learning enroll --student student-7 --course course-9
~~~

CLI phải nhận actor từ **phiên đăng nhập CLI đã được xác minh**. Không hỗ trợ flag `--actorId` không xác thực để tự mạo danh một sinh viên khác.

~~~typescript
// adapters/cli/submit-enrollment-command.ts
import type {
  SubmitEnrollmentInputPort,
  SubmitEnrollmentResult
} from "../../application/enrollment/contracts";
import {
  InvalidDomainIdentifier
} from "../../domain/identifiers";

export type CliSession = Readonly<{
  authenticatedStudentId: string;
}>;

export type CliOutput = Readonly<{
  exitCode: number;
  stdout: string;
  stderr: string;
}>;

type ParsedFlags =
  | { ok: true; studentId: string; courseId: string }
  | { ok: false; message: string };

function parseFlags(args: readonly string[]): ParsedFlags {
  if (!args.length || args.length % 2 !== 0) {
    return { ok: false, message: "Thiếu tham số" };
  }

  const values = new Map<string, string>();

  for (let i = 0; i < args.length; i += 2) {
    const flag = args[i];
    const value = args[i + 1];

    if (
      (flag !== "--student" && flag !== "--course") ||
      !value ||
      values.has(flag)
    ) {
      return { ok: false, message: "Tham số không hợp lệ" };
    }

    values.set(flag, value);
  }

  const studentId = values.get("--student");
  const courseId = values.get("--course");

  return studentId && courseId
    ? { ok: true, studentId, courseId }
    : { ok: false, message: "Thiếu student/course" };
}
~~~

Đoạn parser chỉ minh họa boundary. Một công cụ thật có thể sử dụng CLI parsing library, nhưng thư viện đó **không được import vào use case**.

### 10.1. Chuyển result thành terminal output

~~~typescript
// adapters/cli/submit-enrollment-command.ts (tiếp theo)
function formatResult(result: SubmitEnrollmentResult): CliOutput {
  switch (result.kind) {
    case "created":
      return {
        exitCode: 0,
        stdout: "Đã tạo đăng ký: " + result.enrollmentId,
        stderr: ""
      };
    case "already-enrolled":
      return {
        exitCode: 0,
        stdout: "Đã đăng ký trước đó: " + result.enrollmentId,
        stderr: ""
      };
    case "course-not-found":
      return {
        exitCode: 4,
        stdout: "",
        stderr: "Không tìm thấy khóa học"
      };
    case "not-authorized":
      return {
        exitCode: 3,
        stdout: "",
        stderr: "Không có quyền đăng ký thay người khác"
      };
    case "course-unavailable":
      return {
        exitCode: 4,
        stdout: "",
        stderr: "Khóa học chưa nhận đăng ký: " + result.reason
      };
    case "conflict":
      return {
        exitCode: 5,
        stdout: "",
        stderr: "Dữ liệu thay đổi; hãy tải lại rồi thử lại"
      };
  }
}
~~~

### 10.2. CLI handler gọi cùng input port

~~~typescript
// adapters/cli/submit-enrollment-command.ts (tiếp theo)
export async function runEnrollCommand(
  args: readonly string[],
  session: CliSession,
  useCase: SubmitEnrollmentInputPort
): Promise<CliOutput> {
  if (!session.authenticatedStudentId) {
    return {
      exitCode: 3,
      stdout: "",
      stderr: "Bạn chưa đăng nhập"
    };
  }

  const parsed = parseFlags(args);
  if (!parsed.ok) {
    return {
      exitCode: 2,
      stdout: "",
      stderr: parsed.message
    };
  }

  try {
    return formatResult(await useCase.execute({
      actorStudentId: session.authenticatedStudentId,
      studentId: parsed.studentId,
      courseId: parsed.courseId
    }));
  } catch (error) {
    if (error instanceof InvalidDomainIdentifier) {
      return {
        exitCode: 2,
        stdout: "",
        stderr: error.code
      };
    }
    throw error;
  }
}
~~~

Entry point thực tế có thể gán `process.exitCode` và ghi ra stdout/stderr. Đây là chi tiết adapter/host, không thuộc use case.

## 11. Message consumer phải phân biệt command và event

**Command** yêu cầu hệ thống cố thực hiện một hành động:

~~~json
{
  "messageType": "SubmitEnrollmentRequested",
  "schemaVersion": 1,
  "messageId": "msg-41",
  "actorStudentId": "student-7",
  "studentId": "student-7",
  "courseId": "course-9"
}
~~~

**Domain event** mô tả một sự thật đã xảy ra:

~~~json
{
  "eventType": "EnrollmentCreated",
  "schemaVersion": 1,
  "eventId": "evt-42",
  "enrollmentId": "enr-42",
  "studentId": "student-7",
  "courseId": "course-9"
}
~~~

Không nhận `EnrollmentCreated` rồi gọi `SubmitEnrollment` để “dùng chung code”. Làm vậy là **thực hiện lại hành động đã xảy ra**, có thể sinh event lặp hoặc vòng lặp vô hạn. Event có thể kích hoạt một use case khác như gửi email hoặc cập nhật projection.

Message command còn phải có **nguồn tin cậy**. `actorStudentId` xuất hiện trong JSON không tự chứng minh người đó đã cho phép producer đăng ký thay họ. Cần verify nguồn phát, actor binding, quyền phát loại command và phiên bản schema.

## 12. Xác minh command message ở adapter

Một broker có thể hạn chế producer bằng ACL, nhưng quyền publish một topic chưa chắc chứng minh được actor trong payload. Consumer cần kiểm tra identity của producer và cơ chế ủy quyền/đại diện đã được xác nhận.

~~~typescript
// adapters/messaging/message-contracts.ts
export type VerifiedSubmitCommand = Readonly<{
  messageId: string;
  actorStudentId: string;
  studentId: string;
  courseId: string;
}>;

export type VerificationOutcome =
  | { ok: true; command: VerifiedSubmitCommand }
  | {
      ok: false;
      code:
        | "INVALID_MESSAGE"
        | "UNTRUSTED_PRODUCER"
        | "UNVERIFIED_ACTOR";
    };

export interface SubmitCommandVerifier {
  verify(
    payload: unknown,
    headers: Readonly<Record<string, string | undefined>>
  ): Promise<VerificationOutcome>;
}
~~~

Đây là **hợp đồng của một adapter verifier cần cài đặt thật**, không phải lời khẳng định rằng ép `payload as VerifiedSubmitCommand` là đủ. Tùy hạ tầng, implementation có thể cần broker identity, ACL, mTLS, chữ ký message hoặc một dịch vụ xác minh actor. Mục tiêu là **không chuyển lời tự khai thành quyền đã được cấp**.

Nếu message đến từ hệ thống tự động tự quyết định đăng ký người khác mà không có actor người học thực, nó **không thỏa chính sách tự phục vụ**. Khi đó phải thiết kế một use case/authorization policy khác, không bịa actorId để lách kiểm tra.

## 13. Biểu diễn delivery và outcome độc lập với broker SDK

REST gửi HTTP response; CLI in kết quả và thoát; consumer phải **quản lý vòng đời delivery**. Kafka, RabbitMQ và các dịch vụ queue khác nhau về commit offset, ACK/NACK và khả năng trì hoãn. Ví dụ dưới dùng interface adapter-level để minh họa semantics, không khẳng định broker thật nào có nguyên văn API này.

~~~typescript
// adapters/messaging/message-contracts.ts (tiếp theo)
export interface Delivery {
  readonly payload: unknown;
  readonly headers: Readonly<Record<string, string | undefined>>;

  ack(): Promise<void>;
  retryAfter(delayMs: number): Promise<void>;
  deadLetter(code: string): Promise<void>;
}

export type TerminalMessageOutcome =
  | { kind: "enrollment-ensured"; enrollmentId: string }
  | {
      kind: "rejected";
      reason:
        | "COURSE_NOT_FOUND"
        | "NOT_AUTHORIZED"
        | "COURSE_UNAVAILABLE";
    };

export interface OutcomePublisher {
  publishOnce(input: {
    messageId: string;
    outcome: TerminalMessageOutcome;
  }): Promise<void>;
}
~~~

`OutcomePublisher.publishOnce` là **cam kết cần được hiện thực và kiểm chứng**: xuất kết quả chỉ một lần về mặt logic theo `messageId`, xử lý lặp và không âm thầm ghi đè nếu cùng ID được dùng cho payload khác.

Ta cố ý chuẩn hóa `created` và `already-enrolled` thành `enrollment-ensured` khi trả kết quả theo kênh message: producer thường cần biết **người học đã có đăng ký**, chứ không phải vì lần xử lý hiện tại tình cờ INSERT thành công.

Nếu producer yêu cầu **phục hồi chính xác kết quả gốc của mọi command ID**, bao gồm cả các trường hợp từ chối, cần inbox/idempotency ledger bền vững. Chỉ dựa vào unique business key không đủ bảo đảm một command bị từ chối hôm qua sẽ luôn bị từ chối khi được giao lại ngày mai.

### Vì sao không truyền `Delivery` vào use case?

`Delivery.ack()` và `Delivery.retryAfter()` là giao thức của hạ tầng. Nếu use case phụ thuộc delivery, REST và CLI phải cung cấp một đối tượng broker giả để gọi cùng use case. Điều này phá mục tiêu tách chính sách và sẽ khiến test nghiệp vụ phải giả lập broker.

## 14. Message consumer gọi cùng use case nhưng sở hữu ACK/retry

### 14.1. Chuyển result thành outcome cho message

~~~typescript
// adapters/messaging/submit-enrollment-consumer.ts
import type {
  SubmitEnrollmentInputPort,
  SubmitEnrollmentResult
} from "../../application/enrollment/contracts";
import {
  InvalidDomainIdentifier
} from "../../domain/identifiers";
import type {
  Delivery,
  OutcomePublisher,
  SubmitCommandVerifier,
  TerminalMessageOutcome
} from "./message-contracts";

function toTerminalOutcome(
  result: Exclude<SubmitEnrollmentResult, { kind: "conflict" }>
): TerminalMessageOutcome {
  switch (result.kind) {
    case "created":
    case "already-enrolled":
      return {
        kind: "enrollment-ensured",
        enrollmentId: result.enrollmentId
      };
    case "course-not-found":
      return {
        kind: "rejected",
        reason: "COURSE_NOT_FOUND"
      };
    case "not-authorized":
      return {
        kind: "rejected",
        reason: "NOT_AUTHORIZED"
      };
    case "course-unavailable":
      return {
        kind: "rejected",
        reason: "COURSE_UNAVAILABLE"
      };
  }
}
~~~

Đây là **một contract minh họa**: `course-not-found` được xem là kết quả terminal khi dữ liệu Course nhất quán và không cần chờ projection. Trong hệ thống event-driven với eventual consistency, một Course có thể đã tồn tại nhưng chưa được đồng bộ đến consumer; lúc đó `course-not-found` có thể cần retry có giới hạn trước khi coi là terminal.

### 14.2. Chuẩn hóa lỗi hạ tầng tại port

~~~typescript
// application/ports/port-failure.ts
export class PortFailure extends Error {
  constructor(
    public readonly kind:
      | "TEMPORARILY_UNAVAILABLE"
      | "UNKNOWN_COMMIT_RESULT"
      | "PERMANENT_FAILURE"
  ) {
    super(kind);
    this.name = "PortFailure";
  }
}
~~~

`PortFailure` không chứa `PrismaError`, `AxiosError` hoặc mã lỗi database. Persistence adapter phân loại lỗi driver thành dạng phù hợp; application và consumer không phải biết công nghệ thật.

### 14.3. Consumer xử lý một delivery

~~~typescript
// adapters/messaging/submit-enrollment-consumer.ts (tiếp theo)
import { PortFailure } from "../../application/ports/port-failure";

export class SubmitEnrollmentConsumer {
  constructor(
    private readonly useCase: SubmitEnrollmentInputPort,
    private readonly verifier: SubmitCommandVerifier,
    private readonly outcomes: OutcomePublisher
  ) {}

  async handle(delivery: Delivery): Promise<void> {
    const verification = await this.verifier.verify(
      delivery.payload,
      delivery.headers
    );

    if (!verification.ok) {
      await delivery.deadLetter(verification.code);
      return;
    }

    const verified = verification.command;

    try {
      const result = await this.useCase.execute({
        actorStudentId: verified.actorStudentId,
        studentId: verified.studentId,
        courseId: verified.courseId
      });

      if (result.kind === "conflict") {
        // Lần sau phải chạy lại use case để tải facts mới.
        await delivery.retryAfter(2_000);
        return;
      }

      // Ghi/phát kết quả terminal trước khi ACK delivery.
      await this.outcomes.publishOnce({
        messageId: verified.messageId,
        outcome: toTerminalOutcome(result)
      });

      await delivery.ack();
    } catch (error) {
      if (error instanceof InvalidDomainIdentifier) {
        await delivery.deadLetter("INVALID_DOMAIN_ID");
        return;
      }

      if (
        error instanceof PortFailure &&
        error.kind !== "PERMANENT_FAILURE"
      ) {
        await delivery.retryAfter(2_000);
        return;
      }

      // Không ACK nếu kết quả chưa được xác định.
      // Runtime/worker quản lý lỗi lạ, retry budget và cảnh báo.
      throw error;
    }
  }
}
~~~

Một số điểm cần đọc thật kỹ:

1. **Verifier chạy trước use case.** Nếu nguồn hoặc actor không tin cậy, không gọi chính sách đăng ký.
2. **Kết quả nghiệp vụ được chuyển sang outcome theo giao thức message.** Không trả HTTP 201 hoặc CLI exit 0 từ consumer.
3. **Conflict được retry bằng một lượt xử lý mới**, để đọc Course mới và chạy lại domain policy; không đơn thuần tăng `expectedRevision` để vượt guard.
4. **publishOnce hoàn tất trước ACK.** Nếu ghi/phát outcome thất bại, message không được coi đã xử lý.
5. **ACK lỗi vẫn có thể gây giao lại** dù việc nghiệp vụ đã commit; persistence và outcome publication phải idempotent.
6. **Dữ liệu sai cố định không được retry vô hạn.** Các loại lỗi đó được xử lý riêng ở boundary.
7. `retryAfter(2_000)` chỉ là giá trị minh họa, chưa có exponential backoff, jitter hoặc giới hạn số lần retry.

Với Kafka, thao tác tương ứng có thể là commit offset sau khi xử lý; với queue khác là ACK/NACK. **Adapter phải chuyển semantics thật của broker vào wrapper**, không hứa điều broker không hỗ trợ. Trong hệ thống production, verifier lỗi hạ tầng cũng cần có quy tắc retry, còn lỗi xác thực hợp lệ nhưng thất bại nên được kiểm toán riêng.

## 15. ACK không đồng nghĩa business success

Một message có thể được xử lý **thành công ở mức delivery** dù nghiệp vụ từ chối yêu cầu.

| Kết quả use case/hạ tầng | REST presenter | CLI formatter | Message adapter |
| --- | --- | --- | --- |
| `created` | 201 | Exit 0 | Publish enrollment-ensured rồi ACK |
| `already-enrolled` | 200 | Exit 0 | Publish enrollment-ensured rồi ACK |
| `course-not-found` | 404 | Exit 4 | Terminal rejection hoặc bounded retry nếu eventual |
| `not-authorized` | 403 | Exit 3 | Ghi từ chối, audit; không retry vô hạn |
| `course-unavailable` | 409/422 | Exit 4 | Ghi rejection rồi ACK theo contract |
| `conflict` | 409 | Exit 5 | Retry có backoff và nạp lại dữ liệu |
| ID/schema sai | 400 | Exit 2 | Reject/quarantine/DLQ |
| DB timeout | 5xx | Exit lỗi kỹ thuật | Retry có giới hạn |
| Commit chưa rõ | Không kết luận thất bại ngay | Báo không xác định | Xác minh qua idempotency và retry |
| Message chưa được verify | Không áp dụng | Không áp dụng | DLQ/quarantine + security audit |

Không mặc định một lỗi dữ liệu là tạm thời chỉ vì nó đến từ message broker. Retry quá nhiều với message không thể sửa gây **poison-message loop** và có thể chặn queue. Ngược lại, trong hệ thống đồng bộ trễ, “chưa tìm thấy Course” có thể chỉ là dữ liệu projection chưa đến.

**ACK có nghĩa delivery đã được giải quyết theo quy trình**, không có nghĩa `Enrollment` nhất định đã tạo. Với business rejection, có thể publish outcome bị từ chối và ACK để producer biết hành động không được chấp nhận.

## 16. Luồng xử lý từ ba kênh đến cùng use case

~~~mermaid
sequenceDiagram
    actor Sender as Người dùng / Producer
    participant Adapter as REST / CLI / Consumer
    participant UC as SubmitEnrollment
    participant Repo as EnrollmentRegistrar
    participant Course as CourseReader + Domain
    participant DB as Database

    Sender->>Adapter: HTTP / args / message
    Adapter->>Adapter: Parse + verify actor
    Adapter->>UC: execute(SubmitEnrollmentCommand)
    UC->>Repo: findExisting(student, course)
    Repo->>DB: Query business key
    DB-->>UC: Chưa có
    UC->>Course: findById + assessAvailability
    Course-->>UC: Open + revision
    UC->>Repo: registerOnce(expectedRevision, evaluatedAtMs)
    Repo->>DB: Atomic insert + uniqueness
    DB-->>Repo: created + enrollmentId
    Repo-->>UC: RegistrationOutcome
    UC-->>Adapter: SubmitEnrollmentResult
    Adapter->>Adapter: HTTP / CLI / outcome + ACK
    Adapter-->>Sender: Kết quả đúng kênh
~~~

Port là interface; sơ đồ thể hiện tương tác logic, không nhất thiết mỗi mũi tên tương ứng một network request riêng. Khi dùng memory adapter trong test, không có network; khi dùng PostgreSQL, adapter điều khiển transaction thật.

**Bài kiểm tra tư duy:** bỏ REST controller và cắm CLI vào, use case và domain policy phải vẫn dùng được. Thêm message consumer có thể yêu cầu verifier, delivery policy và idempotency, nhưng không đòi use case biết broker SDK.

## 17. Idempotency khi broker giao cùng message nhiều lần

Nhiều hệ thống message cho phép giao lặp; ngay cả khi broker có cơ chế “exactly-once” trong một phạm vi cụ thể, không được suy ra các side effect **database + email + external API** cũng tự động exactly-once.

~~~text
T1: Consumer nhận msg-41.
T2: SubmitEnrollment tạo Enrollment enr-42 và DB commit.
T3: Outcome được ghi/phát thành công.
T4: Consumer mất kết nối trước khi broker nhận ACK.
T5: Broker giao lại msg-41.
T6: Use case findExisting -> already-enrolled enr-42.
T7: Outcome publisher phát hiện msg-41 đã được xử lý.
T8: Consumer ACK delivery.
~~~

Bảo đảm quan trọng:

- `EnrollmentRegistrar.registerOnce` không tạo trùng theo business key dù nhận nhiều request.
- `findExisting` cho phép retry sau commit trả ID bản gốc dù Course đã hết hạn.
- `OutcomePublisher.publishOnce` phải idempotent theo `messageId`, phát hiện khi một ID được tái sử dụng cho payload khác nếu hợp đồng yêu cầu.
- Side effect như gửi email chỉ phát khi có bản ghi **được tạo mới** và cần dedupe theo event ID.

### Bốn khóa không được trộn lẫn

| Loại khóa | Dùng để bảo vệ |
| --- | --- |
| Business key `studentId + courseId` | Không tạo nhiều đăng ký cho cùng cặp theo chính sách |
| `messageId` | Dedupe một thông điệp logic khi broker redeliver |
| `operationId` / idempotency key | Trả hiệu ứng/kết quả của **cùng lệnh** qua retry, kể cả lệnh bị từ chối |
| `eventId` | Dedupe sự kiện hậu giao dịch, chẳng hạn thông báo email |

Business uniqueness **không** thay thế một **operation-level idempotency ledger**. Ví dụ, command bị từ chối vì Course chưa tồn tại; ngày mai Course được tạo và command cũ được giao lại. Nếu bắt buộc kết quả của `messageId` phải giữ nguyên vĩnh viễn, cần lưu **kết quả terminal** theo operation ID, không chỉ tra Enrollment.

### Một inbox/result ledger cần những gì?

~~~text
command_id
actor_id
payload_fingerprint
state: PROCESSING | COMPLETED | REJECTED
result_snapshot
completed_at
~~~

Một bản ghi như vậy giúp phát hiện cùng ID nhưng payload khác và trả lại outcome gốc. Tuy nhiên, chỉ insert `PROCESSING` rồi gọi use case chưa đủ nếu crash giữa chừng. Cần định nghĩa transaction với tác dụng nghiệp vụ, ownership của công việc đang xử lý, timeout, retry và phục hồi.

Khi business commit và ghi inbox/outbox cùng database, có thể tổ chức một transaction duy nhất. Khi xử lý nhiều dịch vụ, cần một workflow có trạng thái phù hợp thay vì tuyên bố “exactly once” chỉ vì có một bảng inbox.

## 18. Outbox: tác dụng phụ không được phụ thuộc controller REST

Sau khi một Enrollment được tạo, có thể cần gửi email chào mừng. Nếu REST tự gọi email nhưng CLI và consumer không gọi, các kênh có side effect khác nhau dù cùng thực hiện một nghiệp vụ.

Một cách thiết kế tin cậy là **transactional outbox**:

~~~mermaid
sequenceDiagram
    participant UC as SubmitEnrollment
    participant DB as Database Transaction
    participant Relay as Outbox Relay
    participant Broker as Message Broker
    participant Email as Email Consumer

    UC->>DB: registerOnce
    DB->>DB: Insert Enrollment + Outbox Event
    DB-->>UC: Commit + Created
    Relay->>DB: Fetch undelivered event
    Relay->>Broker: Publish EnrollmentCreated
    Broker-->>Email: At-least-once delivery
    Email->>Email: Dedup eventId
    Email->>Email: Send notification
~~~

- Nếu transaction thất bại: không có event `EnrollmentCreated` cho bản ghi chưa commit.
- Nếu transaction commit nhưng broker đang lỗi: outbox vẫn có để relay tiếp tục.
- Nếu relay phát lại: consumer xử lý event idempotent theo `eventId`.
- `created` chỉ cam kết **đăng ký đã lưu**, không cam kết email đã gửi.

**Không đặt `sendWelcomeEmail` trong một inbound controller**. Notification là một công việc hậu giao dịch có thể được kích hoạt qua event, dùng chung bất kể REST, CLI hay message đã tạo đăng ký.

Một schema SQL minh họa:

~~~sql
CREATE TABLE enrollments (
  enrollment_id TEXT PRIMARY KEY,
  student_id TEXT NOT NULL,
  course_id TEXT NOT NULL,
  status TEXT NOT NULL,
  created_at_ms BIGINT NOT NULL,
  CONSTRAINT uq_student_course UNIQUE (student_id, course_id)
);
~~~

Unique constraint ở database bảo vệ concurrency xuyên các connection/process, còn `if (!exists) insert()` ở application **không tự bảo đảm** tính duy nhất. Nếu sản phẩm cho một người đăng ký nhiều kỳ, business key phải bổ sung kỳ học hoặc lượt đăng ký; unique constraint trên chỉ là chính sách minh họa.

## 19. Thời gian, phiên bản và message đến trễ

Cùng code use case không có nghĩa ba kênh **bắt đầu tại cùng thời điểm**:

- REST/CLI thường thực thi ngay sau thao tác người học.
- Message có thể nằm trong queue hàng phút hoặc hàng giờ.
- Clock giữa nhiều process có thể khác nhau nếu không có nguồn thời gian đáng tin cậy.

Một command được gửi lúc 09:59 nhưng consumer xử lý lúc 10:03 sẽ bị từ chối nếu deadline là 10:00 và chính sách tính theo **thời điểm thực thi**. Đó là semantics được ví dụ chọn; không phải lỗi của consumer.

### Ba mốc cần phân biệt

1. **Command-created time:** lúc producer tạo message; cần chứng minh nguồn timestamp đáng tin cậy.
2. **Evaluation time:** lúc use case kiểm tra domain policy qua `Clock`.
3. **Commit time:** lúc database ghi thành công và kết quả có hiệu lực.

Nếu nghiệp vụ muốn tính theo lúc nhận yêu cầu, adapter có thể chuyển một timestamp tin cậy theo hợp đồng; không lấy `sentAt` chưa xác minh từ JSON và coi là sự thật. Nếu nghiệp vụ yêu cầu tính tại commit, cần transaction/conditional write bảo vệ thời hạn đó.

**Version của Course** cũng phải phản ánh mọi dữ liệu làm thay đổi điều kiện đăng ký. Nếu sức chứa được giữ trong một dịch vụ khác, một version trên hàng Course có thể không đủ; phải thiết kế ranh giới nhất quán hoặc workflow bù trừ theo chính sách.

## 20. Lỗi hạ tầng khác business rejection

Các controller dễ làm sai bằng một khối `catch { return false }`, nhưng mất kết nối DB không đồng nghĩa khóa học đã đóng.

~~~typescript
// application/ports/port-failure.ts
export class PortFailure extends Error {
  constructor(
    public readonly kind:
      | "TEMPORARILY_UNAVAILABLE"
      | "UNKNOWN_COMMIT_RESULT"
      | "PERMANENT_FAILURE"
  ) {
    super(kind);
    this.name = "PortFailure";
  }
}
~~~

| Nhóm | Ví dụ | Hành vi đúng |
| --- | --- | --- |
| Business rejection | Course hết hạn | `course-unavailable` |
| Invalid input | `CourseId.from(42)` | Lỗi dữ kiện, xử lý ở boundary |
| Authorization | Actor khác student | `not-authorized` |
| Concurrency | Course revision đổi | `conflict`, đọc lại nếu retry |
| Infrastructure transient | DB timeout chưa commit | Retry/backoff phù hợp |
| Unknown commit | DB commit rồi mất response | Không đoán, xác minh/idempotent retry |
| Unexpected bug | Vi phạm assertion nội bộ | Ghi nhận và xử lý như lỗi, không ACK vô điều kiện |

**Lỗi commit chưa rõ** là lý do quan trọng để giữ `findExisting` và business uniqueness. Trong production, việc xác minh cũng cần cùng semantics khi dữ liệu xóa được hoặc khi một giao dịch ghi nhiều side effect.

Consumer không nên ném raw database error ra UI; REST adapter có global error handler, CLI adapter có handler cấp process, message adapter có retry/DLQ pipeline. Use case giữ được ý nghĩa nghiệp vụ nhất quán.

## 21. Kiểm thử use case chỉ một lần bằng fake port

Một lợi ích rõ nhất là unit tests của domain và use case **không nhân ba** theo REST, CLI và broker.

### 21.1. Happy path: use case gọi các port đúng thứ tự

~~~typescript
// tests/application/submit-enrollment.test.ts
import { strict as assert } from "node:assert";
import { SubmitEnrollment } from
  "../../application/enrollment/submit-enrollment";
import type {
  CourseReader,
  EnrollmentRegistrar
} from "../../application/enrollment/ports";

const calls: string[] = [];

const courses: CourseReader = {
  async findById(id) {
    calls.push("read-course");
    return {
      id,
      facts: {
        publicationStatus: "PUBLISHED",
        enrollmentClosesAtMs: 2000
      },
      revision: 7
    };
  }
};

const registrations: EnrollmentRegistrar = {
  async findExisting() {
    calls.push("find-existing");
    return null;
  },
  async registerOnce(input) {
    calls.push("register");
    assert.equal(input.studentId.value, "student-7");
    assert.equal(input.courseId.value, "course-9");
    assert.equal(input.expectedCourseRevision, 7);
    assert.equal(input.evaluatedAtMs, 1000);

    return {
      kind: "created",
      receipt: { enrollmentId: "enr-42" }
    };
  }
};

const useCase = new SubmitEnrollment(
  courses, registrations, { nowMs: () => 1000 }
);

const result = await useCase.execute({
  actorStudentId: "student-7",
  studentId: "student-7",
  courseId: "course-9"
});

assert.deepEqual(result, {
  kind: "created",
  enrollmentId: "enr-42"
});
assert.deepEqual(calls, [
  "find-existing", "read-course", "register"
]);
~~~

Unit test này không chạy HTTP server, CLI process, broker hoặc PostgreSQL. Nó kiểm tra **mục tiêu ứng dụng**, không kiểm tra công nghệ bên ngoài.

### 21.2. Authorization không được chỉ nằm trong REST

~~~typescript
let touchedPort = false;

const denyCase = new SubmitEnrollment(
  {
    async findById() {
      touchedPort = true;
      return null;
    }
  },
  {
    async findExisting() {
      touchedPort = true;
      return null;
    },
    async registerOnce() {
      touchedPort = true;
      throw new Error("Must not register");
    }
  },
  { nowMs: () => 1000 }
);

const denied = await denyCase.execute({
  actorStudentId: "student-7",
  studentId: "student-8",
  courseId: "course-9"
});

assert.deepEqual(denied, { kind: "not-authorized" });
assert.equal(touchedPort, false);
~~~

Cả ba adapter đều được bảo vệ bởi cùng domain/application guard. Tuy nhiên, đây chỉ là kiểm tra **hai ID bằng nhau**; nó không chứng minh REST JWT, CLI session hay message actor được xác thực. Những việc đó cần test riêng tại adapter.

### 21.3. Retry sau khi Course đóng

~~~typescript
const duplicateCase = new SubmitEnrollment(
  {
    async findById() {
      throw new Error("Should not read Course");
    }
  },
  {
    async findExisting() {
      return { enrollmentId: "enr-42" };
    },
    async registerOnce() {
      throw new Error("Should not create twice");
    }
  },
  { nowMs: () => 999_999 }
);

assert.deepEqual(
  await duplicateCase.execute({
    actorStudentId: "student-7",
    studentId: "student-7",
    courseId: "course-9"
  }),
  { kind: "already-enrolled", enrollmentId: "enr-42" }
);
~~~

Test này bảo vệ semantics rất quan trọng cho REST retry và message redelivery. Nếu sau này thay `findExisting` bằng check ở cuối, test sẽ chỉ ra việc request lặp bị đánh giá sai theo deadline mới.

## 22. Test REST và CLI chỉ tập trung vào mapping

### 22.1. REST controller test

~~~typescript
// tests/adapters/rest-controller.test.ts
import { strict as assert } from "node:assert";
import { postEnrollment } from
  "../../adapters/http/submit-enrollment-controller";

let received: unknown;

const reply = await postEnrollment(
  {
    authenticatedStudentId: "student-7",
    params: { courseId: "course-9" },
    body: { studentId: "student-7" }
  },
  {
    async execute(command) {
      received = command;
      return { kind: "created", enrollmentId: "enr-42" };
    }
  }
);

assert.deepEqual(received, {
  actorStudentId: "student-7",
  studentId: "student-7",
  courseId: "course-9"
});

assert.deepEqual(reply, {
  status: 201,
  body: {
    outcome: "created",
    enrollmentId: "enr-42"
  }
});
~~~

Các test bổ sung cần xác nhận: chưa login trả 401; body sai trả 400; controller không gọi input port khi input lỗi; `not-authorized` được trình bày 403; lỗi hạ tầng không bị biến thành `course-not-found`.

### 22.2. CLI handler test

~~~typescript
// tests/adapters/cli-command.test.ts
import { strict as assert } from "node:assert";
import { runEnrollCommand } from
  "../../adapters/cli/submit-enrollment-command";

let commandFromCli: unknown;

const cliOutput = await runEnrollCommand(
  ["--student", "student-7", "--course", "course-9"],
  { authenticatedStudentId: "student-7" },
  {
    async execute(command) {
      commandFromCli = command;
      return {
        kind: "already-enrolled",
        enrollmentId: "enr-42"
      };
    }
  }
);

assert.deepEqual(commandFromCli, {
  actorStudentId: "student-7",
  studentId: "student-7",
  courseId: "course-9"
});
assert.equal(cliOutput.exitCode, 0);
assert.equal(cliOutput.stdout.includes("enr-42"), true);
assert.equal(cliOutput.stderr, "");
~~~

Các test bổ sung: flag lạ/thiếu → exit 2; session chưa xác thực → exit 3; conflict → exit 5; ID domain sai → lỗi CLI hợp lý; không tạo actor giả từ flags.

Không nên chạy database trong test formatter CLI; giữ từng bộ test tại đúng trách nhiệm.

## 23. Test consumer cho ACK/retry và redelivery

### 23.1. Consumer phải publish outcome trước ACK

~~~typescript
// tests/adapters/consumer.test.ts
import { strict as assert } from "node:assert";
import { SubmitEnrollmentConsumer } from
  "../../adapters/messaging/submit-enrollment-consumer";

const operations: string[] = [];

const delivery = {
  payload: { raw: "example" },
  headers: {},
  async ack() { operations.push("ack"); },
  async retryAfter(ms: number) {
    operations.push("retry:" + ms);
  },
  async deadLetter(code: string) {
    operations.push("dlq:" + code);
  }
};

const consumer = new SubmitEnrollmentConsumer(
  {
    async execute(command) {
      operations.push("execute:" + command.courseId);
      return {
        kind: "created",
        enrollmentId: "enr-42"
      };
    }
  },
  {
    async verify() {
      operations.push("verify");
      return {
        ok: true as const,
        command: {
          messageId: "msg-41",
          actorStudentId: "student-7",
          studentId: "student-7",
          courseId: "course-9"
        }
      };
    }
  },
  {
    async publishOnce(input) {
      operations.push("publish:" + input.messageId);
      assert.deepEqual(input.outcome, {
        kind: "enrollment-ensured",
        enrollmentId: "enr-42"
      });
    }
  }
);

await consumer.handle(delivery);

assert.deepEqual(operations, [
  "verify",
  "execute:course-9",
  "publish:msg-41",
  "ack"
]);
~~~

Test dùng verifier giả chỉ chứng minh **thứ tự phối hợp**, không chứng minh token/signature thật đã được xác minh. Verifier production cần security/integration test riêng.

### 23.2. Conflict được retry, không ACK

~~~typescript
const actions: string[] = [];

const conflictConsumer = new SubmitEnrollmentConsumer(
  {
    async execute() {
      return {
        kind: "conflict",
        reason: "COURSE_CHANGED"
      };
    }
  },
  {
    async verify() {
      return {
        ok: true as const,
        command: {
          messageId: "msg-42",
          actorStudentId: "student-7",
          studentId: "student-7",
          courseId: "course-9"
        }
      };
    }
  },
  {
    async publishOnce() {
      throw new Error("Should not publish conflict");
    }
  }
);

await conflictConsumer.handle({
  payload: {},
  headers: {},
  async ack() { actions.push("ack"); },
  async retryAfter(ms) { actions.push("retry:" + ms); },
  async deadLetter() { actions.push("dlq"); }
});

assert.deepEqual(actions, ["retry:2000"]);
~~~

Test nên mở rộng thêm các trường hợp:

- Verifier từ chối → quarantine/DLQ, không gọi use case.
- Lỗi `TEMPORARILY_UNAVAILABLE` → retry, không ACK.
- `publishOnce` lỗi → không ACK; lần giao lại không publish trùng.
- ACK lỗi sau publish → xử lý redelivery an toàn.
- Command ID trùng nhưng payload khác → phát hiện vi phạm hợp đồng.
- Quá retry budget → dead-letter và alert theo chính sách.
- Message bị hỏng schema, version không hỗ trợ → không retry vô hạn.

### 23.3. Integration test cho outbound port

Fake `EnrollmentRegistrar` trả đúng result không có nghĩa database thật chống trùng. Bắt buộc kiểm tra:

~~~text
[ ] Hai registerOnce đồng thời cùng business key -> 1 Enrollment.
[ ] Request lặp -> ID gốc và không tạo thêm event.
[ ] Course revision đổi -> không tạo mới theo snapshot cũ.
[ ] Database commit thành công nhưng response mất -> retry tìm thấy bản gốc.
[ ] Rollback -> không để lại Enrollment/outbox nửa chừng.
[ ] Consumer redelivery -> không nhân đôi side effect.
~~~

Chạy test trên database/test broker được cô lập, không trên production. Một test `Promise.all` với Map trong một Node process không chứng minh tính nhất quán khi có nhiều process hoặc node.

## 24. Composition root lắp các adapter mà không đổi use case

Composition root được phép import phần trong lẫn implementation ở vòng ngoài:

~~~typescript
// bootstrap/build-application.ts (phác họa)
import { SubmitEnrollment } from
  "../application/enrollment/submit-enrollment";
import { PostgresCourseReader } from
  "../adapters/persistence/postgres-course-reader";
import { PostgresEnrollmentRegistrar } from
  "../adapters/persistence/postgres-enrollment-registrar";

export function buildApplication(settings: Settings) {
  const database = connectDatabase(settings.database);

  const submitEnrollment = new SubmitEnrollment(
    new PostgresCourseReader(database),
    new PostgresEnrollmentRegistrar(database),
    createClock()
  );

  return { submitEnrollment };
}
~~~

`Settings`, `connectDatabase`, `createClock` và các adapter là những phần cần triển khai thực tế. Đoạn trên chỉ minh họa **nơi khởi tạo và nối dependency**, không phải một chương trình chạy độc lập.

Các entry point có thể nhận cùng input port:

~~~typescript
// bootstrap/entrypoints.ts (phác họa)
const app = buildApplication(settings);

httpServer.post("/courses/:courseId/enrollments", req =>
  postEnrollment(toAuthenticatedRequest(req), app.submitEnrollment)
);

cli.register("enroll", (args, session) =>
  runEnrollCommand(args, session, app.submitEnrollment)
);

const consumer = new SubmitEnrollmentConsumer(
  app.submitEnrollment,
  createMessageVerifier(),
  createOutcomePublisher()
);

broker.subscribe("SubmitEnrollmentRequested", rawDelivery =>
  consumer.handle(adaptBrokerDelivery(rawDelivery))
);
~~~

Trong production, web server, CLI và worker có thể là **ba process/deployment khác nhau**, mỗi process có composition root riêng nhưng **dùng chung class use case**. Không cần và cũng không thể giả định một object `SubmitEnrollment` trong RAM được chia sẻ giữa máy người dùng và worker.

Không chọn implementation bằng `if (source === "REST")` bên trong use case. Composition root chọn outbound adapter theo môi trường, còn inbound adapter chỉ định kênh tương tác.

## 25. Kiểm tra Dependency Rule và kiến trúc

### Cho phép

~~~text
adapters/http       -> application/contracts
adapters/cli        -> application/contracts
adapters/messaging  -> application/contracts
adapters/persistence -> application/ports + domain
application         -> domain + outbound port interfaces
bootstrap           -> application + adapter implementations
~~~

### Không nên

~~~text
domain -> Express / Prisma / broker SDK
application -> HTTP Request / Kafka message / process.argv
application -> PostgresEnrollmentRegistrar implementation
use case -> res.status(...) / process.exit(...) / delivery.ack()
~~~

Có thể dùng lint/import graph/architecture tests để chặn các cạnh phụ thuộc sai. **Tên folder tự nó không tạo ra Clean Architecture**; một class đặt trong `application/` nhưng import SDK broker vẫn phụ thuộc sai hướng.

Kiểm tra khác: các kiểu `SubmitEnrollmentCommand` và `SubmitEnrollmentResult` thuộc application, không được đổi vì API HTTP cần đổi `snake_case` hay CLI muốn thêm cờ `--json`. Adapter/presenter có thể thay đổi biểu diễn mà không sửa chính sách nếu nghiệp vụ không đổi.

## 26. Khi nào không nên ép cùng một use case?

| Bối cảnh | Quyết định | Lý do |
| --- | --- | --- |
| Web người học tự đăng ký | Dùng `SubmitEnrollment` | Cùng quyền và mục tiêu |
| CLI người học đã xác thực | Dùng `SubmitEnrollment` | Chỉ khác giao diện |
| Trusted command chuyển tiếp yêu cầu tự đăng ký | Dùng `SubmitEnrollment` sau verification | Cùng chính sách |
| Nhận `EnrollmentCreated` event | **Không** | Đăng ký đã được tạo trước đó |
| Admin đăng ký hộ người học | Không mặc định | Cần authorization/actor semantics khác |
| Job tự ghi danh cho hàng nghìn người | Không mặc định | Batch, transaction, retry, policy khác |
| Cập nhật read model sau sự kiện | Use case/projection handler khác | Không tạo đăng ký |
| Gửi email chào mừng | Notification handler | Tác vụ hậu giao dịch |
| Xem trước khả năng đăng ký | Query use case riêng khi cần | Không commit, kết quả giải thích khác |

Cùng domain policy có thể dùng trong nhiều use case. Điều cần tránh là **một use case chứa flag `skipAuthorization`/`isBackgroundJob` để bỏ quy tắc** chỉ vì caller đến từ kênh khác.

## 27. Những anti-pattern thường gặp

| Anti-pattern | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| REST controller tự SQL, CLI cũng tự SQL | Chính sách trùng và dễ lệch | Input port/use case dùng chung |
| Use case nhận `Express.Request` | Bị khóa vào HTTP | Command theo nghiệp vụ |
| Consumer truyền `Delivery` vào domain | Domain phụ thuộc broker | ACK/retry ở inbound adapter |
| CLI tự khai actor bằng flag | Có thể mạo danh | Actor từ phiên CLI xác thực |
| Tin `actorId` từ JSON message | Producer giả mạo người học | Verifier kiểm nguồn và actor binding |
| Nhận event `EnrollmentCreated` rồi gọi Submit | Lặp hành động và sự kiện | Phân biệt command/event |
| ACK trước commit | Mất việc nếu xử lý lỗi | ACK sau khi kết quả bền |
| Retry vô hạn message sai schema | Poison message, nghẽn queue | Validation, retry budget, DLQ |
| Coi timeout là `course-not-found` | Sai sự thật nghiệp vụ | Port error taxonomy |
| `if (channel === "queue")` bỏ kiểm tra deadline | Sai policy giữa kênh | Chính sách thời gian rõ |
| Coi unique index là mọi idempotency | Không giữ lịch sử command bị từ chối | Inbox/operation ledger khi cần |
| Coi broker exactly-once là exactly-once toàn hệ thống | Email/DB vẫn có thể lặp | Outbox, inbox, idempotent handler |
| Email chỉ được gửi từ REST controller | CLI/message không có cùng hậu quả | Event sau commit/outbox |
| Controller trả raw ORM record | Lộ schema/dữ liệu nhạy cảm | Application result + presenter |
| Một `SubmitEnrollmentFromQueueUseCase` copy mọi rule | Tạo bản sao chính sách | Dùng chung use case nếu cùng mục tiêu |
| Admin giả làm sinh viên để gọi self-service | Vượt authorization | Use case/policy cho đăng ký hộ |
| Chỉ test REST happy path | Bỏ sót redelivery/ACK/race | Test application, adapter, contract, integration |
| CLI trong backend luôn gọi loopback HTTP để dùng lại logic | Thêm coupling/latency không cần thiết | Gọi input port trực tiếp nếu cùng process; HTTP khi thật sự có boundary remote |

**Không phải mọi lời gọi HTTP từ CLI là xấu.** Nếu CLI chạy trên máy người dùng và backend chỉ có API từ xa, CLI gọi HTTP là **đúng ranh giới deployment**. Điều cần tránh là dùng HTTP loopback giữa các module **trong cùng backend** chỉ vì chính sách bị nhốt trong controller.

## 28. Quy trình refactor ba luồng đang trùng code

1. **Xác minh ba ý định thật sự giống nhau.** Nếu message là event hoặc CLI dành cho admin đăng ký hộ, tách mục tiêu trước.
2. **Viết lại acceptance criteria.** Ai được phép, Course khi nào mở, unique key, outcome khi trùng, điểm thời gian.
3. **Tách domain policy khỏi controller.** Hàm/aggregate không phụ thuộc HTTP/CLI/broker.
4. **Định nghĩa input command/result.** Chỉ mang dữ kiện và kết quả nghiệp vụ.
5. **Định nghĩa outbound port.** Ghi rõ find-existing, register-once, version và transaction semantics.
6. **Viết `SubmitEnrollment`.** Mọi kênh cùng gọi một input port.
7. **Viết application tests.** Quyền, deadline, duplicate, conflict, unknown commit.
8. **Đổi REST thành adapter.** Parse body/identity, gọi port, trình bày HTTP.
9. **Đổi CLI thành adapter.** Parse args, xác minh session, chuyển sang exit code.
10. **Xác định message schema và producer trust.** Không biến event thành command.
11. **Viết consumer + ACK/retry/DLQ policy.** Xử lý duplicate và lỗi tạm có giới hạn.
12. **Thêm outbox/inbox khi yêu cầu tin cậy.** Chốt thời điểm commit và semantics side effect.
13. **Lắp qua composition root.** Không có điều kiện chọn transport trong use case.
14. **Chạy integration/concurrency tests.** Hai request song song, ack loss, redelivery, stale Course, rollback.
15. **Theo dõi triển khai và loại bỏ đường cũ.** Kiểm chứng hành vi không đổi ngoài những chỗ nghiệp vụ đã phê duyệt thay đổi.

Thành công không đo bằng số file giảm đi mà bằng khả năng **đổi chính sách tại một nơi**, đồng thời ba giao thức vẫn được xử lý chính xác ở đúng boundary.

## 29. Tình huống vận dụng

### Tình huống A — User đăng ký qua CLI

REST lấy actor từ JWT còn CLI lấy từ phiên OAuth đã xác minh. Cả hai có command cùng `actorStudentId, studentId, courseId`.

**Gợi ý:** Dùng một `SubmitEnrollment`, hai adapter. Không tạo hai use case chỉ để trả HTTP status và exit code khác nhau.

### Tình huống B — Message chứa event đã commit

Consumer nhận `EnrollmentCreated` và muốn gọi `SubmitEnrollment` để “không lặp logic”.

**Gợi ý:** Không. Event là sự thật đã xảy ra. Consumer có thể cập nhật read model hoặc gửi thông báo; không thực hiện lại hành động tạo.

### Tình huống C — Message actor chưa được xác thực

Payload ghi `actorStudentId = student-7` và `studentId = student-7` nhưng không biết producer là ai.

**Gợi ý:** Hai chuỗi bằng nhau không chứng minh quyền. Verifier phải xác minh nguồn và actor binding trước khi gọi input port.

### Tình huống D — Redelivery sau deadline

Consumer đã tạo Enrollment nhưng mất ACK; broker phát lại sau khi deadline qua.

**Gợi ý:** `findExisting` trước khi kiểm tra tạo mới giúp trả ID gốc, không tạo thêm hoặc từ chối sai. Dedupe outcome theo message ID.

### Tình huống E — Admin muốn đăng ký hộ

CLI quản trị xác thực là `admin-1` nhưng muốn đăng ký `student-7`.

**Gợi ý:** Không điền giả `actorStudentId = student-7`. Dùng authorization policy/use case cho đăng ký hộ, có thể chia sẻ domain rule.

### Tình huống F — ACK trước commit

Code consumer gọi `ack()` rồi mới gọi `submitEnrollment.execute(...)`.

**Gợi ý:** Nếu use case thất bại sau ACK, broker không còn nghĩa vụ giao lại. ACK sau khi xử lý và kết quả cần thiết đã bền vững.

### Tình huống G — Course chưa đến projection

Producer gửi command ngay sau khi Course được tạo ở service khác. Consumer chưa đọc thấy Course.

**Gợi ý:** Có thể retry bounded theo hợp đồng eventual consistency; không mặc định `course-not-found` là lỗi vĩnh viễn của mọi workflow.

### Tình huống H — Same message ID, different payload

Hai message cùng ID nhưng CourseId khác. Publisher dedupe chỉ theo message ID.

**Gợi ý:** Kiểm tra payload fingerprint/actor và từ chối tái dùng ID sai; không trả outcome của lệnh trước cho lệnh khác một cách âm thầm.

### Tình huống I — Retry conflict bằng sửa version

Consumer tăng `expectedCourseRevision` rồi gọi `registerOnce` trực tiếp, không tải Course mới.

**Gợi ý:** Sai. Chạy lại use case để tải snapshot mới và đánh giá lại domain policy; không vượt optimistic concurrency.

### Tình huống J — Email lỗi sau khi tạo Enrollment

HTTP đã nhận 201 nhưng email provider đang lỗi. Có nên rollback đăng ký hoặc nói tạo thất bại?

**Gợi ý:** Nếu success của use case là bản ghi đã commit, email phải có vòng đời hậu giao dịch riêng; outbox/worker retry khi cần tin cậy.

## 30. Checklist review một inbound adapter mới

- **Mục tiêu:** Kênh mới có thực sự cùng hành động và actor semantics?
- **Input port:** Có command độc lập REST/CLI/broker không?
- **Identity:** Actor có được xác minh theo trust boundary của từng kênh?
- **Authorization:** Use case có tự bảo vệ chính sách quan trọng, không chỉ controller?
- **Validation:** Dữ liệu `unknown` đã được parse và value object kiểm tra runtime?
- **Event/command:** Schema message có xác định rõ điều đang yêu cầu hay sự thật đã xảy ra?
- **Domain:** Deadline, eligibility, transition có nằm ở phần trong dùng chung?
- **Port contract:** Unique, version và thời điểm đánh giá có rõ semantics?
- **HTTP:** Mapping status/body có nằm ở presenter/controller?
- **CLI:** Exit code và terminal output có nằm ở CLI handler?
- **Message:** ACK có diễn ra sau xử lý bền vững, retry và DLQ có giới hạn?
- **Idempotency:** Business key, message ID, operation ID và event ID được phân biệt?
- **Concurrency:** Đã kiểm thử unique/transaction trên database thật?
- **Time:** Queue delay có làm thay đổi chính sách không, và thay đổi ấy có được chấp nhận?
- **Side effects:** Email/analytics có được phát hậu commit một cách tin cậy?
- **Error taxonomy:** Hạ tầng không bị biến thành một business rejection?
- **Observability:** Có log/trace/metrics/DLQ alert mà không đưa SDK vào domain?
- **Dependency Rule:** Application/domain không import HTTP/CLI/broker/ORM implementations?
- **Test:** Unit test chung của use case và adapter-specific/contract/integration tests?
- **Composition root:** Chọn implementation ở bootstrap, không chọn theo kênh trong use case?

Không nhất thiết mọi hệ thống phải có đầy đủ interface và class cho mọi bước. Điều phải giữ là **ranh giới trách nhiệm, ngữ nghĩa hợp đồng và khả năng thay đổi cơ chế giao tiếp mà không nhân bản chính sách**.

## 31. Tổng kết

**REST controller, CLI handler và message consumer có thể gọi cùng một use case khi chúng mang cùng ý định và cam kết nghiệp vụ.** Mỗi inbound adapter xác minh identity, parse dữ liệu theo giao thức và chuyển thành command chung. Use case áp dụng chính sách, gọi outbound ports rồi trả result độc lập transport. Các adapter lại chuyển result thành HTTP response, CLI output hoặc outcome message cùng ACK/retry thích hợp.

Có ba ranh giới đặc biệt quan trọng:

1. **Ranh giới chính sách:** domain/use case bảo vệ quyền, invariant, deadline, kết quả và uniqueness; controller không tự viết một phiên bản nghiệp vụ riêng.
2. **Ranh giới tin cậy:** JWT/session CLI và producer/actor binding phải được kiểm chứng; không lấy giá trị actor tự khai làm quyền thực.
3. **Ranh giới delivery:** broker có thể giao lặp; ACK, retry, inbox/outbox, unique constraint và kiểm soát concurrency thuộc thiết kế ứng dụng/hạ tầng, không phải cờ đặc biệt trong domain.

Nhờ đó, **Dependency Rule** được thể hiện bằng hành vi cụ thể: **thêm kênh mới mà không sửa chính sách nghiệp vụ**, nhưng vẫn tôn trọng những khác biệt thật sự về bảo mật, thời gian, lỗi và độ tin cậy của từng kênh.
