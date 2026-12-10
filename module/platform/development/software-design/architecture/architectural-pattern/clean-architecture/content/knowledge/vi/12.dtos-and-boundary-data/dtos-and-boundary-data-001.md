# Phân biệt request DTO, use case input, output model và domain model

Trong Clean Architecture, dữ liệu có thể xuất hiện ở nhiều hình dạng dù cùng nói về một thao tác. Một yêu cầu ghi danh khóa học đến từ HTTP là **dữ liệu giao thức**; lệnh mà Use Case cần để xử lý là **dữ liệu ứng dụng**; trạng thái và quy tắc của học viên, khóa học, lượt ghi danh nằm trong **domain model**; kết quả Use Case trả về là **output model**. Khi gửi về client, output có thể được chuyển tiếp thành **response DTO**.

Các cấu trúc này có thể trùng vài trường, nhưng **không mặc nhiên cùng trách nhiệm, cùng vòng đời hay cùng lý do thay đổi**. Nhầm lẫn chúng thường dẫn đến hai vấn đề: logic nghiệp vụ bị phụ thuộc trực tiếp vào API/framework, và dữ liệu nội bộ bị phơi ra ngoài không chủ ý.

Bài thuộc chương **DTO và dữ liệu biên** của module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. Mục tiêu của module là vận dụng Clean Architecture để tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework theo **Dependency Rule**; thiết kế Entity, Use Case, boundary, adapter, composition root và kiểm thử phụ thuộc để hệ thống dễ thay đổi.

**Mục tiêu bài học:** phân biệt bốn loại mô hình theo *người sở hữu, ngữ nghĩa, hướng phụ thuộc và đối tượng tiêu thụ*; biết ánh xạ chúng qua ranh giới mà không lộ thông tin nhạy cảm hoặc kéo kiểu của tầng ngoài vào lõi.

## 1. Bốn khái niệm, bốn trách nhiệm

| Loại | Ai thường sở hữu? | Phục vụ việc gì? | Ví dụ khi ghi danh |
| --- | --- | --- | --- |
| **Request DTO** | HTTP/message/CLI input adapter hoặc hợp đồng giao thức | Biểu diễn dữ liệu gửi đến qua một kênh | Body JSON có `courseId` |
| **Use Case Input** | Application/Use Case | Mô tả đầy đủ dữ liệu Use Case cần để thực hiện mục tiêu | `learnerId` đã xác thực + `courseId` |
| **Domain Model** | Domain: Entity, Value Object, domain policy | Biểu diễn quy tắc, trạng thái hợp lệ, identity và hành vi miền | `Learner`, `Course`, `Enrollment` |
| **Use Case Output Model** | Application/Use Case | Trả kết quả ổn định, có nghĩa đối với tác vụ | `enrollmentId`, `courseId`, thời điểm ghi danh |
| **Response DTO** *(phân biệt bổ sung)* | Output adapter/presenter hoặc hợp đồng API | Biểu diễn kết quả theo giao thức/kênh tiêu thụ | HTTP 201 với `enrolledAt` dạng ISO 8601 |

**Request DTO không phải Use Case Input**, dù nhiều lúc có cùng field. Request DTO chịu ảnh hưởng cấu trúc URL/body/header, version API và serializer; Use Case Input diễn đạt mục tiêu ứng dụng mà một HTTP controller, CLI hoặc message consumer đều có thể cung cấp.

**Output model không phải domain model**. Output model có thể được tạo từ Entity nhưng nên chứa đúng thông tin dành cho bước sử dụng tiếp theo, thay vì xuất object miền có toàn bộ trạng thái và phương thức.

**Response DTO không nhất thiết giống output model**. Nếu cùng một Use Case phục vụ REST và CLI, mỗi adapter có thể trình bày kết quả khác nhau mà không sửa chính sách ứng dụng.

### Thuật ngữ dễ nhầm

- `DTO` viết tắt của *Data Transfer Object*: một cấu trúc phục vụ trao đổi dữ liệu qua ranh giới. DTO thường đơn giản, không chứa hành vi nghiệp vụ.
- `Input Model` hoặc `Input DTO` trong Clean Architecture đôi khi chính là **Use Case Input**; chữ “DTO” ở đây **không có nghĩa** đối tượng thuộc HTTP.
- `Output Model` hoặc `Response Model` trong tài liệu về Use Case thường là **Use Case Output**; “HTTP Response DTO” là khái niệm khác, thuộc adapter.
- `Domain Model` không chỉ là một kiểu dữ liệu: nó bao gồm Entity, Value Object và chính sách/hành vi bảo vệ bất biến.

## 2. Nhìn toàn bộ đường đi của dữ liệu

Giả sử có API:

~~~http
POST /enrollments
Authorization: Bearer <token>
Content-Type: application/json

{
  "courseId": "course-42"
}
~~~

Client **không có quyền** quyết định ai là người thực hiện ghi danh chỉ bằng cách tự khai `learnerId` trong body. HTTP middleware xác thực token rồi cung cấp danh tính đã kiểm chứng cho controller.

Đường đi:

~~~mermaid
flowchart TD
    CLIENT["Client / HTTP JSON"] --> REQ["HTTP Request DTO<br/>courseId"]
    AUTH["Authenticated principal<br/>learnerId tin cậy"] --> MAPIN["Input mapper"]
    REQ --> MAPIN
    MAPIN --> INPUT["EnrollLearnerInput<br/>learnerId + courseId"]
    INPUT --> UC["EnrollLearner Use Case"]
    UC --> DOMAIN["Domain model<br/>Learner, Course, Enrollment"]
    UC --> PORT["Output ports<br/>readers, writer"]
    ADAPTER["Persistence adapter<br/>SQL row ↔ Domain"] --> PORT
    UC --> OUT["EnrollLearnerOutput<br/>enrollmentId + thời điểm"]
    OUT --> MAPOUT["Output mapper / Presenter"]
    MAPOUT --> RESP["HTTP Response DTO<br/>201 + enrolledAt ISO"]
~~~

Sơ đồ này minh họa **luồng xử lý và ánh xạ dữ liệu**. Nó không có nghĩa Domain phụ thuộc ngược vào các khối HTTP.

Hướng phụ thuộc **mã nguồn** cần bảo vệ:

~~~mermaid
flowchart LR
    HTTP["HTTP adapters<br/>Request/Response DTO"] --> APP["Application<br/>Input/Output model, Use Case, ports"]
    APP --> DOMAIN["Domain<br/>Entity, Value Object"]
    DB["Database adapters<br/>Rows / SQL"] --> APP
    DB --> DOMAIN
    ROOT["Composition root"] --> HTTP
    ROOT --> DB
    ROOT --> APP
~~~

Ở runtime, Use Case có thể gọi một output port để adapter chạy SQL. Nhưng **mã nguồn application chỉ import hợp đồng phía trong**, không import ORM client, router hoặc kiểu HTTP.

## 3. Request DTO: hình dạng dữ liệu tại cổng vào

Request DTO mô tả dữ liệu mà một giao thức đưa đến ứng dụng. Nó có thể chịu ảnh hưởng của:

- Cách HTTP chia body, path parameter, query parameter và header.
- Quy ước tên trường, định dạng ngày giờ, enum dạng chuỗi, số tiền trong JSON.
- Version của API, quy tắc tương thích với client cũ.
- Thư viện parse/validate, tiêu chuẩn OpenAPI/JSON Schema.
- Quy tắc xác thực và quyền đọc trường dữ liệu.

Ví dụ body của API ghi danh:

~~~typescript
// adapters/http/EnrollHttpRequestDto.ts
export type EnrollHttpRequestDto = Readonly<{
  courseId: string;
}>;

export class InvalidHttpBody extends Error {
  constructor() {
    super("INVALID_REQUEST_BODY");
  }
}

export function parseEnrollHttpBody(raw: unknown): EnrollHttpRequestDto {
  if (raw === null || typeof raw !== "object" || Array.isArray(raw)) {
    throw new InvalidHttpBody();
  }

  const value = raw as Record<string, unknown>;
  const courseId = value.courseId;

  if (typeof courseId !== "string" ||
      courseId.trim().length === 0 ||
      courseId.length > 100) {
    throw new InvalidHttpBody();
  }

  return { courseId: courseId.trim() };
}
~~~

Đây là **kiểm tra dữ liệu tại runtime**; việc khai báo `EnrollHttpRequestDto` bằng TypeScript **không** chứng minh JSON bất kỳ đã hợp lệ. Tránh kiểu code:

~~~typescript
// SAI: ép kiểu không phải là validation.
const requestDto = rawJson as EnrollHttpRequestDto;
~~~

Kiểm tra độ dài trong ví dụ là giới hạn ở biên minh họa, không phải quy tắc mã khóa học chung cho mọi sản phẩm. Nếu mã khóa học có quy tắc miền riêng, Entity/Value Object phải tiếp tục bảo vệ nó.

### Dữ liệu đến từ nhiều vị trí

Giả sử API khác có path `/courses/:courseId/enrollments` và header `Idempotency-Key`. Controller có thể parse ba nguồn: path, header, danh tính từ middleware. Nhưng Use Case vẫn có thể nhận một input duy nhất chứa những dữ liệu có **ý nghĩa ứng dụng**.

Không buộc Use Case nhận `HttpRequest` chỉ vì các giá trị ban đầu đến từ nhiều chỗ.

## 4. Use Case Input: hợp đồng theo mục tiêu, không theo HTTP

Use Case Input trả lời: **“Để thực hiện mục tiêu này, ứng dụng cần biết những gì?”**

~~~typescript
// application/EnrollLearner.ts
export type EnrollLearnerInput = Readonly<{
  learnerId: string;
  courseId: string;
}>;
~~~

So với Request DTO ở mục 3, input này có thêm `learnerId`. Đó là chủ đích: danh tính đến từ **nguồn đã xác thực**, không phải từ một trường body mà người dùng có thể thay tùy ý.

Một controller có thể tạo input như sau:

~~~typescript
const httpDto = parseEnrollHttpBody(request.body);

const input: EnrollLearnerInput = {
  learnerId: authenticatedPrincipal.learnerId,
  courseId: httpDto.courseId
};

const result = await useCase.execute(input);
~~~

**Không đồng nhất dữ liệu đầu vào từ client với danh tính tác nhân.** Nếu có Use Case cho quản trị viên ghi danh thay học viên, input cần phân biệt `actorId` và `targetLearnerId` cùng một chính sách phân quyền tương ứng.

### Tại sao input thuộc application?

Nếu một CLI gọi:

~~~text
learning enroll --course course-42
~~~

CLI adapter có thể lấy Learner ID từ phiên làm việc đã xác thực rồi tạo đúng `EnrollLearnerInput`. Message consumer có thể tạo cùng input từ một event đã được tin cậy theo hợp đồng. **Không cần thay chữ ký Use Case** chỉ vì transport khác.

Input thường có ít hoặc không có hành vi. Các quyết định như “khóa học đã đóng thì từ chối” thuộc domain policy/Entity; Use Case phối hợp policy. Input không nên là một bản sao của toàn bộ Entity với mọi property có thể được cập nhật.

## 5. Domain Model: dữ liệu có identity, invariant và hành vi

Domain Model không có trách nhiệm phản ánh cách HTTP JSON hoặc SQL row được tổ chức. Nó bảo vệ chính sách có ý nghĩa với nghiệp vụ, ví dụ:

- Học viên bị đình chỉ không đủ điều kiện tham gia.
- Khóa học đóng không nhận thêm ghi danh.
- Một Enrollment có định danh, liên kết học viên–khóa học và thời điểm tạo hợp lệ.

Ví dụ tối giản:

~~~typescript
// domain/Enrollment.ts
export class Learner {
  constructor(
    readonly id: string,
    private readonly active: boolean
  ) {
    if (!id.trim()) throw new Error("INVALID_LEARNER_ID");
  }

  canEnroll(): boolean {
    return this.active;
  }
}

export class Course {
  constructor(
    readonly id: string,
    private readonly enrollmentOpen: boolean
  ) {
    if (!id.trim()) throw new Error("INVALID_COURSE_ID");
  }

  isEnrollmentOpen(): boolean {
    return this.enrollmentOpen;
  }
}

export class Enrollment {
  constructor(
    readonly id: string,
    readonly learnerId: string,
    readonly courseId: string,
    readonly enrolledAtEpochMs: number
  ) {
    if (![id, learnerId, courseId].every(
      value => value.trim().length > 0
    )) {
      throw new Error("INVALID_ENROLLMENT_IDENTITY");
    }
    if (!Number.isSafeInteger(enrolledAtEpochMs) ||
        enrolledAtEpochMs < 0) {
      throw new Error("INVALID_ENROLLMENT_TIME");
    }
  }
}
~~~

Các Entity ở ví dụ được thu gọn để minh họa dữ liệu miền. Một hệ thống thực tế có thể thêm Aggregate Root, Value Object cho ID/thời gian và hành vi chuyển trạng thái. Điều không đổi là **mã domain không import Request DTO, Response DTO, ORM entity hay HTTP framework**.

### Domain Model không đồng nghĩa database model

Một ORM model có thể chứa:

- Field khóa ngoại theo schema, cột kỹ thuật, version, deletedAt.
- Decorator, proxy, lazy loading và kiểu của driver.
- Quan hệ được nạp theo query.
- Các trường dùng để lưu bền vững chứ không phải khái niệm nghiệp vụ.

Ngược lại, một Entity có thể có hành vi không tương ứng trực tiếp với một cột. Adapter có trách nhiệm chuyển giữa hai mô hình nếu chúng cần được tách.

## 6. Use Case Output Model: kết quả theo ngữ nghĩa ứng dụng

Output model mô tả **điều Use Case đã đạt được và dữ liệu nào người tiêu thụ cần biết**. Nó không cần chứa mọi thuộc tính của Entity.

~~~typescript
// application/EnrollLearner.ts
export type EnrollLearnerOutput = Readonly<{
  enrollmentId: string;
  courseId: string;
  enrolledAtEpochMs: number;
}>;

export type EnrollLearnerRejection =
  | "INVALID_INPUT"
  | "LEARNER_NOT_FOUND"
  | "COURSE_NOT_FOUND"
  | "LEARNER_SUSPENDED"
  | "COURSE_CLOSED"
  | "ALREADY_ENROLLED";

export type EnrollLearnerResult =
  | Readonly<{ kind: "SUCCESS"; output: EnrollLearnerOutput }>
  | Readonly<{ kind: "REJECTED"; reason: EnrollLearnerRejection }>;
~~~

Ở đây:

- `EnrollLearnerOutput` là **dữ liệu thành công**.
- `EnrollLearnerResult` là **kết quả tác vụ**, gồm nhánh thành công và từ chối dự kiến.
- HTTP adapter có thể chọn `201 Created`, CLI có thể in một dòng văn bản, message consumer có thể tạo event phản hồi. Application **không chứa HTTP status**.
- `enrolledAtEpochMs` giữ thời điểm như một giá trị trung lập với kênh trình bày. HTTP adapter có thể chuyển thành chuỗi ISO 8601; màn hình có thể định dạng theo locale.

**Output model không phải projection toàn bộ Entity.** Chẳng hạn `Learner` có thể mang trạng thái bị đình chỉ hoặc thông tin cá nhân; trả thẳng Learner chỉ vì controller cần một enrollment ID sẽ làm lộ thông tin không cần thiết.

## 7. Ví dụ Use Case đầy đủ: nhận input, dùng domain, trả output

Một Use Case ghi danh thường cần đọc Learner/Course, kiểm tra miền và ghi Enrollment. Dưới đây là ví dụ tập trung vào **hợp đồng và mapping**, không phụ thuộc HTTP/database.

~~~typescript
// application/EnrollLearnerUseCase.ts
import { Learner, Course, Enrollment } from "../domain/Enrollment";
import {
  EnrollLearnerInput,
  EnrollLearnerOutput,
  EnrollLearnerResult
} from "./EnrollLearner";

export interface LearnerReader {
  findById(id: string): Promise<Learner | null>;
}

export interface CourseReader {
  findById(id: string): Promise<Course | null>;
}

export interface EnrollmentWriter {
  // Adapter phải chống ghi trùng cho một Learner/Course,
  // kể cả khi nhiều request đến đồng thời.
  createIfAbsent(
    enrollment: Enrollment
  ): Promise<"CREATED" | "ALREADY_ENROLLED">;
}

export interface EnrollmentIdGenerator {
  next(): string;
}

export interface Clock {
  nowEpochMs(): number;
}

export class EnrollLearnerUseCase {
  constructor(
    private readonly learners: LearnerReader,
    private readonly courses: CourseReader,
    private readonly enrollments: EnrollmentWriter,
    private readonly ids: EnrollmentIdGenerator,
    private readonly clock: Clock
  ) {}

  async execute(input: EnrollLearnerInput): Promise<EnrollLearnerResult> {
    if (!input.learnerId.trim() || !input.courseId.trim()) {
      return { kind: "REJECTED", reason: "INVALID_INPUT" };
    }

    const learner = await this.learners.findById(input.learnerId);
    if (!learner) {
      return { kind: "REJECTED", reason: "LEARNER_NOT_FOUND" };
    }
    if (!learner.canEnroll()) {
      return { kind: "REJECTED", reason: "LEARNER_SUSPENDED" };
    }

    const course = await this.courses.findById(input.courseId);
    if (!course) {
      return { kind: "REJECTED", reason: "COURSE_NOT_FOUND" };
    }
    if (!course.isEnrollmentOpen()) {
      return { kind: "REJECTED", reason: "COURSE_CLOSED" };
    }

    const enrollment = new Enrollment(
      this.ids.next(),
      learner.id,
      course.id,
      this.clock.nowEpochMs()
    );

    const write = await this.enrollments.createIfAbsent(enrollment);
    if (write === "ALREADY_ENROLLED") {
      return { kind: "REJECTED", reason: "ALREADY_ENROLLED" };
    }

    const output: EnrollLearnerOutput = {
      enrollmentId: enrollment.id,
      courseId: enrollment.courseId,
      enrolledAtEpochMs: enrollment.enrolledAtEpochMs
    };

    return { kind: "SUCCESS", output };
  }
}
~~~

Nhìn vào ranh giới:

1. **Input** chỉ chứa giá trị cần cho mục tiêu; không có `Request` hay header.
2. **Domain objects** được reader trả về, giúp Use Case gọi các hành vi miền thay vì truy vấn row rồi tự diễn giải mọi field.
3. **Output port** `EnrollmentWriter` định nghĩa hành động cần lưu và kết quả nghiệp vụ; adapter chịu trách nhiệm ngăn trùng.
4. **Output model** được dựng tường minh từ dữ liệu thành công, không expose Entity.
5. **Kết quả lỗi** là mã ứng dụng, không phải HTTP code hoặc exception riêng của database.

**Giới hạn của ví dụ:** việc đánh giá đủ điều kiện dựa trên snapshot đọc trước ghi. Nếu Course có giới hạn chỗ, thay đổi trạng thái đồng thời hoặc các quy tắc có thể thay đổi trong khi chờ, adapter/transaction phải kiểm tra lại invariant tại lúc commit. Đây là yêu cầu về tính nhất quán, **không phải nhiệm vụ của DTO**.

Nếu cần retry sau timeout, idempotency và kết quả commit không xác định cũng phải được thiết kế trong input/port/workflow thích hợp. Không nên cho rằng `createIfAbsent` tự giải quyết mọi vấn đề retry xuyên hệ thống.

## 8. Response DTO: chuyển output thành dữ liệu hợp đồng API

Use Case Output có `enrolledAtEpochMs`; HTTP response muốn dùng chuỗi ISO 8601 và có thể không trả tất cả dữ liệu nội bộ.

~~~typescript
// adapters/http/EnrollHttpResponseDto.ts
import { EnrollLearnerOutput } from "../../application/EnrollLearner";

export type EnrollHttpResponseDto = Readonly<{
  enrollmentId: string;
  courseId: string;
  enrolledAt: string;
}>;

export function toHttpResponse(
  output: EnrollLearnerOutput
): EnrollHttpResponseDto {
  return {
    enrollmentId: output.enrollmentId,
    courseId: output.courseId,
    enrolledAt: new Date(output.enrolledAtEpochMs).toISOString()
  };
}
~~~

Đây là phép chuyển đổi **application output → HTTP response DTO**. Định dạng ISO 8601 ở đây là lựa chọn của hợp đồng API. Nếu sau này một ứng dụng di động cần thời điểm dạng Unix epoch, adapter đó có thể dùng định dạng khác mà không thay cách Domain biểu diễn Enrollment.

Với ứng dụng chỉ có một kênh và output đã khớp hoàn toàn hợp đồng, có thể để Response DTO dùng lại một kiểu dữ liệu thuần một cách có chủ đích. Tách lớp không cần thiết chỉ để tăng số file là một dạng overengineering. Nhưng **không được đặt kiểu HTTP hay ORM phía trong chỉ để tiết kiệm một phép ánh xạ**.

## 9. HTTP Controller lắp ghép các phép chuyển đổi

Một controller có thể phối hợp parse request, danh tính đã xác thực, Use Case và presenter:

~~~typescript
// adapters/http/EnrollController.ts
import {
  EnrollLearnerUseCase
} from "../../application/EnrollLearnerUseCase";
import {
  parseEnrollHttpBody,
  InvalidHttpBody
} from "./EnrollHttpRequestDto";
import { toHttpResponse } from "./EnrollHttpResponseDto";

type AuthenticatedPrincipal = Readonly<{
  learnerId: string;
}>;

type HttpRequest = Readonly<{
  body: unknown;
  principal?: AuthenticatedPrincipal;
}>;

type HttpResponse = Readonly<{
  status: number;
  body: unknown;
}>;

export class EnrollController {
  constructor(private readonly useCase: EnrollLearnerUseCase) {}

  async handle(request: HttpRequest): Promise<HttpResponse> {
    // principal giả định do middleware xác thực đáng tin cậy tạo ra.
    if (!request.principal) {
      return { status: 401, body: { code: "UNAUTHENTICATED" } };
    }

    let dto;
    try {
      dto = parseEnrollHttpBody(request.body);
    } catch (error) {
      if (error instanceof InvalidHttpBody) {
        return { status: 400, body: { code: "INVALID_REQUEST_BODY" } };
      }
      throw error;
    }

    const result = await this.useCase.execute({
      learnerId: request.principal.learnerId,
      courseId: dto.courseId
    });

    if (result.kind === "SUCCESS") {
      return { status: 201, body: toHttpResponse(result.output) };
    }

    const status =
      result.reason === "INVALID_INPUT" ? 400 :
      result.reason === "LEARNER_NOT_FOUND" ||
      result.reason === "COURSE_NOT_FOUND" ? 404 : 409;

    return { status, body: { code: result.reason } };
  }
}
~~~

Đây là controller minh họa, không phụ thuộc Express hay NestJS. Framework cụ thể có thể chuyển `HttpResponse` thành object response của nó. Mapping lỗi `404` và `409` trong ví dụ là **quy ước API**; quy tắc chống lộ tài nguyên, xác thực hoặc định danh lỗi của sản phẩm thật có thể yêu cầu mapping khác.

Điểm bảo mật quan trọng: controller lấy `learnerId` từ `request.principal` do middleware tin cậy tạo ra, **không lấy từ một trường `learnerId` do client gửi tự do**. Nếu client gửi thêm trường đó, parser chỉ đọc `courseId` và không trao quyền sửa danh tính cho người gọi.

Use Case vẫn nên có các chính sách phân quyền cần thiết nếu cùng một Use Case được gọi từ nhiều entry point. Boundary mapping không thể thay thế authorization.

## 10. Không chuyển nguyên domain model qua boundary

Một cách rút ngắn code nhưng gây rủi ro:

~~~typescript
// PHẢN VÍ DỤ: trả nguyên domain object hoặc ORM object.
async function handle() {
  const enrollment = await repository.findEnrollment(...);
  return JSON.stringify(enrollment);
}
~~~

Có ít nhất bốn vấn đề:

- **Rò rỉ dữ liệu**: domain hoặc ORM có thể chứa thông tin cá nhân, cờ nội bộ, token, trạng thái duyệt.
- **Coupling**: thêm/đổi một property miền có thể vô tình thay đổi API response.
- **Serialization không dự đoán được**: private fields, circular reference, lazy-loaded relation, getter hay Date có thể làm JSON bất ngờ.
- **Mất quyền kiểm soát hợp đồng**: người tiêu thụ không biết trường nào bảo đảm tồn tại, kiểu nào ổn định, phiên bản nào đang dùng.

Giải pháp là **projection có chủ đích**:

~~~typescript
type EnrollmentSummaryOutput = Readonly<{
  enrollmentId: string;
  courseId: string;
  createdAtEpochMs: number;
}>;

function toEnrollmentSummary(enrollment: Enrollment): EnrollmentSummaryOutput {
  return {
    enrollmentId: enrollment.id,
    courseId: enrollment.courseId,
    createdAtEpochMs: enrollment.enrolledAtEpochMs
  };
}
~~~

Output chỉ chứa những thông tin cần thiết, không phải bản sao mọi field của Entity. Không phải cứ “DTO phẳng” là an toàn: phải đánh giá rõ trường nào thuộc quyền thấy của actor.

## 11. DTO không phải Value Object

Cả DTO và Value Object đều có thể là object ít field, nhưng **vai trò khác nhau**.

| Tiêu chí | DTO | Value Object |
| --- | --- | --- |
| Mục đích | Mang dữ liệu qua boundary | Biểu diễn một giá trị miền có ý nghĩa |
| Hành vi | Thường không có logic miền | Có thể có kiểm tra invariant và phép toán miền |
| Equality | Không nhất thiết định nghĩa | Thường theo các thành phần tạo nên giá trị |
| Quy tắc hợp lệ | Phản ánh contract của kênh/tác vụ | Bảo vệ tính hợp lệ bất kể kênh |
| Thay đổi khi | JSON/API/version hoặc input-output Use Case thay đổi | Quy tắc giá trị trong miền thay đổi |
| Ví dụ | `{ amountMinor, currency }` từ JSON | `Money.ofMinorUnits(amount, currency)` |

Ví dụ một API yêu cầu số tiền:

~~~typescript
type TuitionHttpDto = {
  amountMinor: number;
  currency: string;
};

// Dữ liệu DTO chưa được tin cậy sẽ được parse/validate
// trước khi chuyển thành Money trong domain.
const money = Money.ofMinorUnits(dto.amountMinor, parsedCurrency);
~~~

Ở đây `Money` là VO minh họa, và `parsedCurrency` là giá trị đã được xác thực theo tập loại tiền miền hỗ trợ. DTO có thể cùng hai trường nhưng không thay thế được quy tắc “số tiền không âm, số nguyên an toàn, đúng currency”.

Tương tự, một **ORM row** như `{ tuition_minor_units, currency_code }` cũng không phải Value Object; database adapter có thể ánh xạ nó thành `Money`.

## 12. Validation: ba lớp trách nhiệm khác nhau

Validation tốt là **kiểm tra đúng loại điều kiện ở đúng nơi**; không chỉ chuyển toàn bộ validation vào một lớp.

| Kiểm tra | Phù hợp đặt ở đâu? | Ví dụ |
| --- | --- | --- |
| **Cú pháp giao thức** | HTTP/message adapter | Body là JSON object, `courseId` là string |
| **Đủ dữ liệu cho tác vụ** | Use Case Input boundary / Use Case | Có mã người học và khóa học để thực hiện |
| **Quyền truy cập** | Application/domain policy với danh tính tin cậy | Actor có quyền ghi danh thay người khác không |
| **Bất biến miền** | Entity/Value Object/Domain Service | Course đóng không chấp nhận ghi danh |
| **Điều kiện ghi nguyên tử** | Port contract + persistence adapter | Unique enrollment và capacity khi nhiều request đồng thời |
| **Quy ước response** | Presenter/output adapter | Mapping lỗi sang HTTP status và body |

Không nên chỉ kiểm tra domain invariant trong controller: một Use Case có thể được gọi từ CLI, message queue hoặc test. Ngược lại, không nên đưa `Express.Request`, JSON Schema hoặc HTTP status vào Entity.

### Dữ liệu absent, null và chuỗi rỗng không giống nhau

Đặc biệt với request cập nhật một phần (`PATCH`):

~~~json
{}
~~~

có thể nghĩa là **không đổi tên**; còn

~~~json
{"title": null}
~~~

có thể nghĩa là **xóa tên**, hoặc bị từ chối nếu miền không cho title rỗng; và

~~~json
{"title": ""}
~~~

có thể là một chuỗi không hợp lệ. Nếu mapper dùng `title: dto.title || oldTitle`, nó đã gộp những trường hợp khác nhau.

Input của Use Case nên diễn đạt **ý định thay đổi** rõ, chẳng hạn:

~~~typescript
type UpdateCourseTitleInput =
  | Readonly<{ courseId: string; changeTitle: false }>
  | Readonly<{ courseId: string; changeTitle: true; title: string }>;
~~~

Một endpoint PATCH có thể dùng union này sau khi phân biệt field vắng mặt, có `null` hay có chuỗi. Như vậy Use Case không cần biết quy tắc “field absent trong JSON” của HTTP nhưng vẫn hiểu rõ ý định nghiệp vụ.

## 13. Quy tắc về thời gian, số tiền và kiểu dữ liệu có thể thay đổi

Một DTO không nên vô tình tạo chính sách không rõ nghĩa. Các trường thường gây lỗi gồm:

- **Thời gian**: chuỗi ISO có timezone/offset, thời điểm UTC (instant), ngày lịch không có múi giờ và khoảng thời gian là các khái niệm khác nhau.
- **Số tiền**: số nguyên đơn vị nhỏ nhất, decimal string và float JSON không tương đương; currency và quy tắc làm tròn cần rõ.
- **ID**: chuỗi của client có thể mang định dạng ngoài, nhưng domain có thể dùng Value Object/ID được chuẩn hóa.
- **Danh sách**: request gửi mảng đầy đủ, thao tác thêm/xóa từng phần tử, hay thứ tự phần tử có ý nghĩa?
- **Enum**: một API client cũ có thể chưa biết giá trị mới; cần chiến lược version và fallback.

Ví dụ với thời điểm ghi danh:

~~~typescript
// Use Case Output: thời điểm số milliseconds từ Unix epoch.
type EnrollLearnerOutput = {
  enrollmentId: string;
  enrolledAtEpochMs: number;
};

// Response DTO: cách trình bày cho API.
type EnrollmentResponseDto = {
  enrollmentId: string;
  enrolledAt: string; // ISO 8601 trong ví dụ
};
~~~

Khi chuyển từ output sang response, adapter chịu trách nhiệm format có thể kiểm chứng; không nên chuyển Date sang chuỗi theo locale của máy chủ một cách không xác định.

Với các giá trị decimal có yêu cầu chính xác cao, đừng mặc định `number` luôn phù hợp. Có thể cần VO `Money` và mapper nhận/gửi decimal string hoặc minor-unit integer theo hợp đồng rõ ràng.

## 14. Adapter lưu trữ cũng có boundary data riêng

Database có mô hình lưu trữ, không nhất thiết giống Entity. Một adapter có thể nhận kết quả query ở dạng row và chuyển sang domain object trước khi trả qua repository port.

~~~typescript
// adapters/persistence/SqlCourseReader.ts
import { Course } from "../../domain/Enrollment";
import { CourseReader } from "../../application/EnrollLearnerUseCase";

type CourseRow = {
  course_id: string;
  enrollment_open: boolean;
};

interface SqlClient {
  oneOrNone<T>(
    sql: string,
    parameters: readonly unknown[]
  ): Promise<T | null>;
}

export class SqlCourseReader implements CourseReader {
  constructor(private readonly db: SqlClient) {}

  async findById(courseId: string): Promise<Course | null> {
    const row = await this.db.oneOrNone<CourseRow>(
      "SELECT course_id, enrollment_open FROM courses WHERE course_id = $1",
      [courseId]
    );

    if (!row) return null;

    return new Course(row.course_id, row.enrollment_open);
  }
}
~~~

Phần `SqlClient` được tối giản để minh họa hợp đồng tại adapter; SQL thực và transaction tùy database. Hướng phụ thuộc quan trọng là:

- `SqlCourseReader` (ngoài) import `CourseReader` (application) và `Course` (domain).
- `CourseReader` không import `CourseRow`.
- `Course` không import ORM entity hoặc kiểu SQL.

Khi schema đổi từ `enrollment_open` thành `is_open`, adapter có thể thay mà không ép Domain hoặc Use Case đổi chỉ vì tên cột.

## 15. Một Use Case, nhiều adapter: giữ input/output ổn định

Giả sử một thao tác ghi danh có ba entry point:

| Entry point | Request ban đầu | Chuyển sang Use Case Input |
| --- | --- | --- |
| **HTTP REST** | JSON body và authenticated principal | `learnerId` tin cậy + `courseId` |
| **CLI nội bộ** | `enroll --learner L --course C`, quyền từ phiên admin | Input có actor/context quyền thích hợp theo chính sách ứng dụng |
| **Message consumer** | Event từ hệ thống đủ tin cậy | Input được xác thực nguồn, parse và chuyển trường |

Các adapter có thể khác hình dạng DTO nhưng vẫn gọi một Use Case nếu **mục tiêu và chính sách authorization giống nhau**. Nếu CLI admin được phép ghi danh thay còn HTTP self-service thì không, input có thể cần phân biệt actor và subject, hoặc sử dụng hai Use Case được thiết kế rõ chính sách.

Khi thêm một kênh mới, nên tự hỏi: **“Có cần thay chính sách thực hiện mục tiêu không, hay chỉ cần viết adapter chuyển dữ liệu?”** Nếu chỉ đổi cách gọi, adapter là nơi chịu thay đổi.

### Khi nào không cần tạo đủ bốn class?

Tách theo trách nhiệm **không đồng nghĩa** phải tạo một class cho mỗi hộp trong sơ đồ. Trong ứng dụng nhỏ, những kiểu dữ liệu thuần có cùng cấu trúc và cùng ngữ nghĩa có thể được tái sử dụng có chủ đích.

Chỉ nên tách khi có một lý do thực tế như:

- Hợp đồng API cần version độc lập với Use Case.
- Danh tính/quyền được bổ sung từ nguồn tin cậy.
- Output cần che bớt trường nhạy cảm, định dạng ngày hay chuyển đơn vị.
- Use Case được gọi từ nhiều adapter với quy ước khác nhau.
- Domain Entity có hành vi/vòng đời khác hẳn dữ liệu trao đổi.

**Không nên tiết kiệm mapping bằng cách để application import kiểu do controller hoặc ORM định nghĩa**. Khi tên trường trùng nhau nhưng quyền sở hữu khác nhau, một phép ánh xạ nhỏ thường là ranh giới có giá trị.

## 16. Bảo mật và ổn định hợp đồng dữ liệu

Các rủi ro thường xuất hiện khi gộp request/response DTO với domain model:

### 16.1. Mass assignment (ghi đè trường không được phép)

~~~typescript
// PHẢN VÍ DỤ: client có thể gửi thêm isAdmin, ownerId, status...
Object.assign(domainEntity, request.body);
~~~

Client không nên có quyền thay mọi thuộc tính Entity chỉ vì chúng xuất hiện trong object. Dùng allowlist và phương thức miền có tên như `course.rename(title)` hoặc `enrollment.cancel()`. Những trường như `createdAt`, `approvedBy`, `ownerId` thường do hệ thống hoặc người có quyền xác định.

### 16.2. Rò rỉ dữ liệu nhạy cảm qua output

Nếu output dùng nguyên object Learner, API có thể vô tình trả email riêng, trạng thái khóa, thông tin thanh toán hoặc dữ liệu nội bộ. Output model phải thể hiện **đúng mục đích và quyền truy cập**, không chỉ bất kỳ trường nào dễ lấy.

### 16.3. Coupling với phiên bản API

Một API có thể chuyển `course_id` sang `courseId` hoặc bổ sung trường theo version. Nếu Domain import HTTP DTO, thay đổi format lan vào chính sách. Đặt mapping ở adapter giúp các thay đổi về format không tự động làm thay đổi Entity.

### 16.4. Dữ liệu từ hệ thống khác không tự trở thành tin cậy

Message consumer hay repository row cũng là boundary. Hãy kiểm tra contract, ký hiệu/nguồn sự kiện hoặc điều kiện persisted khi cần. Câu lệnh `as Course` không biến database row thành Entity hợp lệ; cần qua mapper/factory.

## 17. Kiểm thử các phép chuyển đổi và boundary

Có ít nhất bốn nhóm test đáng quan tâm.

### 17.1. Parse request DTO: dữ liệu không hợp lệ bị từ chối

~~~typescript
// tests/EnrollHttpRequestDto.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import {
  parseEnrollHttpBody
} from "../adapters/http/EnrollHttpRequestDto";

test("parser chỉ lấy courseId hợp lệ", () => {
  const parsed = parseEnrollHttpBody({
    courseId: " course-42 ",
    learnerId: "forged-learner"
  });

  assert.deepEqual(parsed, { courseId: "course-42" });
});

test("parser từ chối kiểu dữ liệu sai", () => {
  assert.throws(
    () => parseEnrollHttpBody({ courseId: 42 }),
    /INVALID_REQUEST_BODY/
  );
});
~~~

Test xác nhận field client tự khai `learnerId` không đi vào Request DTO đã parse.

### 17.2. Use Case nhận input đúng và không phụ thuộc HTTP

~~~typescript
// tests/EnrollLearnerUseCase.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import { Learner, Course } from "../domain/Enrollment";
import { EnrollLearnerUseCase } from "../application/EnrollLearnerUseCase";

test("Use Case trả output thuần khi ghi danh thành công", async () => {
  const useCase = new EnrollLearnerUseCase(
    { findById: async id => new Learner(id, true) },
    { findById: async id => new Course(id, true) },
    { createIfAbsent: async () => "CREATED" },
    { next: () => "enrollment-1" },
    { nowEpochMs: () => 1767225600000 }
  );

  const result = await useCase.execute({
    learnerId: "learner-1",
    courseId: "course-42"
  });

  assert.deepEqual(result, {
    kind: "SUCCESS",
    output: {
      enrollmentId: "enrollment-1",
      courseId: "course-42",
      enrolledAtEpochMs: 1767225600000
    }
  });
});
~~~

Kiểm thử này chỉ cần fake ports; không boot HTTP server hoặc database. Nó bảo vệ **hợp đồng Use Case Input/Output** và ngữ nghĩa kết quả, không kiểm tra cách mapping JSON.

### 17.3. Presenter chuyển đúng kiểu thời gian

~~~typescript
// tests/EnrollHttpResponseDto.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import { toHttpResponse } from "../adapters/http/EnrollHttpResponseDto";

test("output application được format thành response DTO", () => {
  const response = toHttpResponse({
    enrollmentId: "enrollment-1",
    courseId: "course-42",
    enrolledAtEpochMs: 1767225600000
  });

  assert.deepEqual(response, {
    enrollmentId: "enrollment-1",
    courseId: "course-42",
    enrolledAt: "2026-01-01T00:00:00.000Z"
  });
});
~~~

### 17.4. Integration test của persistence adapter

Dùng database thử nghiệm để xác nhận:

- SQL row được chuyển thành `Course` hợp lệ.
- Trường không thuộc domain (như version/schema metadata) không làm rò kiểu ORM vào Use Case.
- Constraint chống ghi danh trùng hoạt động cả khi nhiều request tới đồng thời.
- Những thay đổi schema được mapper xử lý hoặc báo lỗi rõ, không tạo Entity sai.

Ngoài ra, **architecture test** nên chặn import từ domain/application sang controller, framework và ORM. Unit test trả output đúng vẫn có thể bỏ sót coupling nếu mã nguồn dùng nhầm kiểu.

## 18. Quy trình thiết kế dữ liệu biên trong dự án

Khi thêm Use Case mới, có thể làm lần lượt:

1. **Mô tả mục tiêu người dùng**, không bắt đầu từ bảng database hoặc JSON hiện có.
2. **Định nghĩa Use Case Input**: những dữ liệu cần thiết, bao gồm actor/subject nếu có phân quyền.
3. **Xây dựng Domain Model**: Entity, Value Object và hành vi bảo vệ invariant; không cho chúng biết transport.
4. **Định nghĩa Use Case Output và lỗi**: những gì consumer cần phân biệt, không trả toàn bộ domain state.
5. **Thiết kế Request DTO** cho từng adapter: path/body/header/event và quy tắc parse.
6. **Ánh xạ dữ liệu tin cậy vào input**: danh tính xác thực không lấy tùy ý từ body.
7. **Tạo output mapper/Response DTO** nếu định dạng, quyền thấy hoặc version API khác output application.
8. **Định nghĩa output ports và mapper persistence**: chuyển row/SDK response thành kiểu trong hoặc dữ liệu có nghĩa.
9. **Lắp ghép tại composition root**, để controller và persistence adapter phụ thuộc vào các hợp đồng phía trong.
10. **Kiểm thử từng ranh giới**, đặc biệt parse runtime, dữ liệu nhạy cảm, thời gian/tiền và schema migration.

### Checklist rà soát

- [ ] Có thể đọc chữ ký Use Case mà không biết endpoint, HTTP header hay ORM.
- [ ] Request DTO được parse từ dữ liệu `unknown`; không chỉ ép kiểu.
- [ ] Actor và quyền đến từ nguồn được xác thực, không bị client mass-assign.
- [ ] Domain Model có invariant và hành vi; không chứa framework DTO.
- [ ] Use Case Output chỉ chứa thông tin cần thiết; không trả object miền sống.
- [ ] Lỗi nghiệp vụ và lỗi hạ tầng được phân biệt; mapping lỗi giao thức ở adapter.
- [ ] Thời gian, số tiền, enum và null/absent có contract rõ.
- [ ] Adapter database map row thành domain; không trả ORM model qua port khi không chủ đích.
- [ ] Các version API có thể thay đổi cách biểu diễn mà không nhất thiết sửa domain.
- [ ] Kiểm thử chứng minh mapping, quyền thấy, kết quả và hướng phụ thuộc.

## 19. Câu hỏi vận dụng

**A.** HTTP body gửi `{ "courseId": "C1", "learnerId": "L2" }`; middleware xác thực người dùng `L1`. Với Use Case tự ghi danh, `learnerId` nào được đưa vào input?

**Đáp án:** `L1` từ danh tính đã xác thực. Không tin `L2` do client tự khai. Nếu admin được ghi danh thay, thiết kế input/policy riêng có phân biệt actor và learner mục tiêu.

**B.** DTO request và Use Case Input có cùng hai field. Có bắt buộc tạo hai class có constructor/mapper riêng?

**Đáp án:** Không bắt buộc. Nếu cùng ngữ nghĩa, không rò giao thức và không có nhu cầu version độc lập, có thể tái sử dụng kiểu thuần có chủ đích. Khi lý do thay đổi khác nhau, tách hợp đồng giúp bảo vệ ranh giới.

**C.** Controller trả thẳng `Course` Entity vì JSON serializer chuyển được. Điều gì có thể xảy ra?

**Đáp án:** Rò trường nội bộ, response thay đổi ngoài chủ ý khi domain đổi, lazy-loading hoặc serialization bất ngờ, và coupling API với vòng đời Entity. Nên tạo output/response DTO rõ ràng.

**D.** `UseCase.execute()` trả `{ httpStatus: 201, body: ... }`. Hướng phụ thuộc có vấn đề không?

**Gợi ý:** Use Case đang chứa khái niệm HTTP. Nó nên trả kết quả ứng dụng; HTTP adapter quyết định status và cấu trúc response.

**E.** Endpoint PATCH nhận `{ "title": null }`. Mapper viết `title: dto.title || oldTitle`. Có chính xác không?

**Đáp án:** Không nếu nghiệp vụ phân biệt bỏ qua, xóa trường và chuỗi rỗng. Phải xác định ngữ nghĩa từng trạng thái và map thành ý định ứng dụng phù hợp.

**F.** Database đổi cột `enrollment_open` thành `is_open`, nhưng domain vẫn dùng `Course.isEnrollmentOpen()`. Phần nào thường cần sửa?

**Đáp án:** Persistence adapter và mapper SQL. Không cần sửa domain chỉ vì tên cột đổi.

**G.** Use Case output trả Epoch milliseconds, còn mobile muốn ISO string. Nên chuyển ở đâu?

**Đáp án:** Ở output adapter/presenter cho API mobile. Use Case không cần phụ thuộc quy tắc định dạng giao diện nếu ý nghĩa kết quả không đổi.

**H.** Request DTO có đủ kiểm tra `amountMinor: number` để đảm bảo Money hợp lệ chưa?

**Đáp án:** Chưa. Cần kiểm tra số nguyên an toàn, giới hạn, currency và các invariant miền trong Value Object/factory phù hợp, bên cạnh kiểm tra kiểu ở adapter.

## 20. Tổng kết

Phân biệt rõ mô hình dữ liệu biên giúp Clean Architecture **giữ chính sách ở bên trong và định dạng giao tiếp ở bên ngoài**.

- **Request DTO**: dữ liệu theo kênh bên ngoài, cần parse/validate runtime và chịu ảnh hưởng giao thức/API version.
- **Use Case Input**: hợp đồng ứng dụng mô tả dữ liệu cần để thực hiện mục tiêu, không chứa `HttpRequest` hoặc kiểu ORM.
- **Domain Model**: Entity, Value Object và hành vi nghiệp vụ; giữ invariant, identity và quy tắc miền độc lập framework.
- **Use Case Output Model**: kết quả thành công hoặc lỗi có ý nghĩa với tác vụ; không mặc định lộ toàn bộ Domain Entity.
- **Response DTO**: cách trình bày output theo API/kênh, gồm định dạng thời gian, tên trường và HTTP status do adapter quyết định.
- **Mapper và adapter**: nối các hợp đồng với nhau, hỗ trợ thay UI, database hoặc transport mà hạn chế thay mã chính sách.
- **Kiểm thử ranh giới**: xác nhận dữ liệu từ nguồn chưa tin cậy, quyền truy cập, kiểu ngày/tiền, bảo mật response và hướng phụ thuộc.

Một phép thử thiết kế hữu ích là: **“Nếu thay REST bằng CLI, đổi schema database hoặc đổi phiên bản JSON API, mô hình nghiệp vụ và logic Use Case có buộc phải thay chỉ vì định dạng dữ liệu không?”** Nếu câu trả lời là “có”, hãy kiểm tra lại quyền sở hữu kiểu dữ liệu và những phép ánh xạ đang thiếu tại boundary.
