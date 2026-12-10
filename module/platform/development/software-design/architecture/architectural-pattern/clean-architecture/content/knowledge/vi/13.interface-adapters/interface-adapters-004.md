# Giữ chuyển đổi giao thức và định dạng dữ liệu ngoài logic nghiệp vụ

## 1. Vì sao cần tách chuyển đổi dữ liệu khỏi nghiệp vụ?

Một nền tảng học tập cung cấp chức năng **Ghi danh khóa học**. Người dùng gửi yêu cầu từ trình duyệt bằng HTTP/JSON; trạng thái khóa học được lưu trong SQL; quyền học trả phí được tra qua API của dịch vụ đăng ký gói; và sau khi ghi danh mới, một tiến trình thông báo có thể đọc sự kiện từ hàng đợi.

Mỗi hệ thống sử dụng một **ngôn ngữ kỹ thuật** khác nhau:

- Trình duyệt gửi `POST /courses/clean-architecture/enrollments` với thông tin xác thực và nhận JSON dạng `snake_case`.
- Database có các cột `course_id`, `is_open` và một chuỗi JSON chứa mã khóa tiên quyết.
- Dịch vụ gói học trả `enabled`, `disabled` hoặc mã HTTP để diễn đạt kết quả kiểm tra.
- Use case chỉ cần biết: học viên là ai, khóa học có mở không, đã hoàn thành điều kiện tiên quyết chưa và có quyền học trả phí hay không.

Nếu application trực tiếp thao tác HTTP status, parse JSON, đọc ORM row hoặc diễn giải enum của SDK, các chi tiết bên ngoài sẽ xâm nhập chính sách. Khi một nhà cung cấp đổi tên trường hoặc một API được versioning, phần mã đáng lẽ chỉ thay ở giao tiếp lại lan vào domain và use case.

**Interface Adapter** là nơi chuyển đổi giữa biểu diễn bên ngoài và mô hình mà application/domain hiểu được. Adapter không quyết định học viên **có đủ điều kiện nghiệp vụ**; nó bảo đảm các dữ kiện và kết quả được truyền qua ranh giới với **kiểu, định dạng và ngữ nghĩa đúng**.

> **Nguyên tắc:** Chuyển đổi phương tiện truyền tải, định dạng, đơn vị và kiểu dữ liệu ở rìa hệ thống. Giữ quy tắc kinh doanh trong entity, domain service và use case. Không để những tên như `HttpRequest`, `PrismaCourse`, `VendorSubscriptionResponse` hoặc `AMQPMessage` trở thành kiểu dữ liệu mà chính sách phải phụ thuộc.

## 2. Phân biệt chuyển đổi kỹ thuật với quyết định nghiệp vụ

Một số thao tác trông tương tự nhưng thuộc các chủ sở hữu khác nhau:

| Việc cần làm | Loại công việc | Vị trí phù hợp |
| --- | --- | --- |
| Đọc `course_id` từ route, kiểm tra nó là chuỗi đúng định dạng | Chuyển đổi và kiểm tra giao thức | HTTP controller / inbound adapter |
| Chuyển `course_id` trong SQL row thành `courseId` trong mô hình ứng dụng | Ánh xạ biểu diễn lưu trữ | Persistence adapter |
| Chuyển trạng thái `enabled` của API thành “có quyền học” | Diễn giải hợp đồng nhà cung cấp | Outbound API adapter; ngữ nghĩa phải được xác nhận |
| Xác định học viên đã hoàn thành tất cả khóa tiên quyết chưa | **Quy tắc nghiệp vụ** | Entity hoặc domain policy |
| Xác định thứ tự đọc khóa học, kiểm tra điều kiện và lưu ghi danh | **Điều phối use case** | Application interactor |
| Chọn HTTP 409 cho kết quả `COURSE_CLOSED` | Trình bày phản hồi giao thức | HTTP adapter / presenter |
| Áp dụng unique constraint và commit transaction | Cam kết lưu trữ kỹ thuật | Persistence adapter, theo hợp đồng application |
| Quyết định khi nào được tạo ghi danh mới | Chính sách ứng dụng/nghiệp vụ | Use case và domain; storage bảo vệ đồng thời |

**Ranh giới không có nghĩa adapter chỉ được đổi tên trường.** Adapter có thể giải mã, chuẩn hóa, ánh xạ lỗi, xác minh schema và quản lý connection, transaction hoặc retry theo hợp đồng đã cam kết. Nhưng nó không nên tự viết lại quy tắc khóa tiên quyết, chính sách giá tiền hoặc điều kiện chuyển trạng thái của aggregate.

### 2.1. “Validation” không phải một loại duy nhất

- **Validation cấu trúc:** JSON có parse được không, field có đúng kiểu không, ID có đúng định dạng không, số tiền có nguyên không? Thường làm ngay tại adapter và/hoặc value object.
- **Validation bảo mật:** token đã được xác thực chưa, caller có quyền thực hiện thay người khác không? Biên xác thực cung cấp danh tính đáng tin; use case vẫn cần áp dụng quyền nghiệp vụ thuộc trách nhiệm mình.
- **Validation nghiệp vụ:** khóa học đang mở không, học viên đã hoàn thành tiên quyết chưa, enrollment có được chuyển trạng thái không? Phải nằm trong chính sách.
- **Validation tính nhất quán:** có update đồng thời, unique constraint hoặc snapshot cũ không? Domain đặt invariant; adapter và cơ sở dữ liệu phải thực thi các cam kết tại điểm ghi.

Nếu HTTP handler kiểm tra `missingPrerequisites` thay use case, một tác nhân gọi qua CLI/event có thể bỏ qua điều kiện. Ngược lại, nếu domain nhận `Express.Request` chỉ để parse route parameter, chính sách đã phụ thuộc vào giao thức.

## 3. Hai chiều chuyển đổi: inbound và outbound

### 3.1. Inbound adapter: thế giới ngoài gọi vào ứng dụng

Inbound adapter có thể là HTTP controller, GraphQL resolver, CLI command, consumer của message broker hoặc job scheduler. Nó thường:

1. Nhận đầu vào và kiểm tra hợp đồng của **giao thức**.
2. Lấy danh tính/quyền từ nguồn đáng tin nếu cần.
3. Chuyển payload, route param, header thành **input model của use case**.
4. Gọi **input port / use-case interactor**.
5. Chuyển **output model của use case** thành HTTP response, GraphQL result, dòng CLI hoặc cơ chế ack/nack.

### 3.2. Outbound adapter: ứng dụng yêu cầu năng lực ở phía ngoài

Outbound adapter có thể truy vấn SQL, gọi API, ghi file, gửi sự kiện hoặc tương tác với hệ thống cache. Nó thường:

1. Nhận lời gọi từ một **output/gateway port** do phía trong định nghĩa.
2. Chuyển kiểu dữ liệu ứng dụng thành request hoặc lệnh theo provider/driver.
3. Quản lý giao thức, authentication cho service, timeout và tài nguyên.
4. Chuyển response/row hoặc lỗi trở về **kiểu dữ liệu và ngữ nghĩa của hợp đồng phía trong**.
5. Không tự thêm quyết định nghiệp vụ ngoài hợp đồng.

```mermaid
flowchart LR
    CLIENT["HTTP client<br/>JSON, headers"] --> HTTP["Inbound adapter<br/>parse, validate, map"]
    HTTP --> INPUT["Application<br/>Input port / EnrollLearner"]
    INPUT --> DOMAIN["Domain policy<br/>prerequisites"]
    INPUT --> CATALOG["Output port<br/>CourseCatalog"]
    INPUT --> ENTITLE["Output port<br/>EntitlementChecker"]
    INPUT --> STORE["Output port<br/>EnrollmentStore"]
    SQL["SQL adapters<br/>rows, transaction"] --> CATALOG
    SQL --> STORE
    API["Subscription API adapter<br/>HTTP, provider DTO"] --> ENTITLE
    BOOT["Composition root"] --> HTTP
    BOOT --> INPUT
    BOOT --> SQL
    BOOT --> API
```

Các mũi tên của sơ đồ thể hiện **phụ thuộc ở mức mã nguồn**. Lúc chạy, lời gọi xuất phát từ client đi qua HTTP adapter, use case, output port và adapter cụ thể; nhưng application không import SQL driver, HTTP framework hoặc SDK của dịch vụ gói học. Đây là **Dependency Rule**.

### 3.3. Không nhầm output của use case với outbound gateway

Trong một số cách dùng thuật ngữ Clean Architecture, “output boundary” chỉ interface mà interactor gọi để **presenter** trình bày kết quả. Trong cách khác, “outbound port” chỉ interface để **repository hoặc API adapter** cung cấp dữ liệu/tác dụng phụ. Cả hai đều có thể được dùng; hãy đặt tên rõ `EnrollmentPresenter` và `EnrollmentStore` để tránh gộp trình bày với persistence.

Trong bài này, use case trả result kiểu ứng dụng và HTTP adapter chuyển sang response. Đó là một lựa chọn đủ đơn giản cho tình huống đang xét; không bắt buộc có presenter class nếu không mang giá trị thực tế.

## 4. Thiết kế hợp đồng bên trong trước khi dùng framework

Ví dụ chính: học viên yêu cầu ghi danh khóa học. Các giả định nghiệp vụ đã được xác nhận:

1. Khóa phải tồn tại và đang mở ghi danh.
2. Học viên chưa có ghi danh cho cặp học viên/khóa học đó.
3. Tất cả khóa tiên quyết phải được hoàn thành.
4. Nếu khóa yêu cầu gói trả phí, dịch vụ quyền học phải xác nhận học viên còn quyền.
5. Khi đủ điều kiện, hệ thống chỉ tạo một bản ghi dù hai request đến đồng thời.
6. Kết quả ghi danh thành công **không đồng nghĩa email đã được gửi**.

Ví dụ không mô hình hóa số chỗ hữu hạn, thanh toán trực tiếp hoặc việc hủy rồi ghi danh lại. Khi xuất hiện các yêu cầu đó, cần xem lại domain, transaction và result type chứ không chỉ thêm field trong HTTP request.

### 4.1. Hợp đồng use case không chứa kiểu giao thức

```ts
// enrollment/application/enroll-learner.ts
export type EnrollCommand = Readonly<{
  learnerId: string;
  courseId: string;
}>;

export type EnrollResult =
  | Readonly<{ kind: "ENROLLED"; enrollmentId: string }>
  | Readonly<{ kind: "ALREADY_ENROLLED"; enrollmentId: string }>
  | Readonly<{ kind: "COURSE_NOT_FOUND" }>
  | Readonly<{ kind: "COURSE_CLOSED" }>
  | Readonly<{
      kind: "MISSING_PREREQUISITES";
      courseIds: readonly string[];
    }>
  | Readonly<{ kind: "SUBSCRIPTION_REQUIRED" }>;

// Input port — một khả năng ứng dụng, không phải HTTP endpoint.
export interface EnrollLearner {
  execute(command: EnrollCommand): Promise<EnrollResult>;
}
```

Không có `Request`, `Response`, `Prisma.Model` hoặc `VendorEntitlementPayload`. Kết quả sử dụng **discriminated union** để các inbound adapter xử lý tường minh: ứng dụng nói “khóa đóng”, còn adapter quyết định nên biểu diễn HTTP 409 hay thông báo CLI.

### 4.2. Outbound ports chỉ diễn đạt dữ kiện use case cần

```ts
// enrollment/application/enrollment-ports.ts
export type CourseAdmission = Readonly<{
  courseId: string;
  openForEnrollment: boolean;
  requiredCourseIds: readonly string[];
  requiresSubscription: boolean;
}>;

export interface CourseCatalog {
  findById(courseId: string): Promise<CourseAdmission | null>;
}

export interface LearningProgress {
  completedCourseIds(learnerId: string): Promise<readonly string[]>;
}

export interface SubscriptionEntitlements {
  // false = nhà cung cấp xác nhận không có quyền.
  // Timeout, dữ liệu lỗi hoặc sự cố provider phải báo lỗi riêng.
  hasAccess(learnerId: string, courseId: string): Promise<boolean>;
}

export type EnrollmentReceipt = Readonly<{
  kind: "CREATED" | "ALREADY_EXISTS";
  enrollmentId: string;
}>;

export interface EnrollmentStore {
  findExisting(
    learnerId: string,
    courseId: string
  ): Promise<Readonly<{ enrollmentId: string }> | null>;

  // Bảo vệ duy nhất tại điểm ghi, không chỉ đọc-trước-ghi.
  registerOnce(input: Readonly<{
    learnerId: string;
    courseId: string;
  }>): Promise<EnrollmentReceipt>;
}

export class EntitlementUnavailableError extends Error {
  constructor() {
    super("Subscription entitlement is temporarily unavailable");
  }
}
```

**Lưu ý:** `null` chỉ có nghĩa thật sự không tìm thấy khóa/ghi danh. Nếu SQL timeout, adapter không được trả `null` để giấu sự cố. Tương tự, `hasAccess` không được chuyển mọi lỗi provider thành `false`.

## 5. Domain và use case không thao tác dữ liệu kỹ thuật

### 5.1. Chính sách tiên quyết là một hàm domain thuần túy

```ts
// enrollment/domain/prerequisite-policy.ts
export function missingPrerequisites(
  required: readonly string[],
  completed: readonly string[]
): readonly string[] {
  const completedSet = new Set(completed);
  return [...new Set(required)].filter(
    (courseId) => !completedSet.has(courseId)
  );
}
```

Quy tắc này chỉ quan tâm **tập khóa yêu cầu** và **tập khóa đã hoàn thành**. Nó không biết dữ liệu gốc đến từ JSON, SQL hay REST API. Nếu đầu vào đã được chuẩn hóa và domain không có nghiệp vụ về thứ tự, việc so sánh Set là một lựa chọn phù hợp.

### 5.2. Use case điều phối dữ kiện và kết quả

```ts
// enrollment/application/enroll-learner-interactor.ts
import { type EnrollLearner, type EnrollCommand, type EnrollResult }
  from "./enroll-learner";
import {
  type CourseCatalog,
  type LearningProgress,
  type SubscriptionEntitlements,
  type EnrollmentStore
} from "./enrollment-ports";
import { missingPrerequisites }
  from "../domain/prerequisite-policy";

export class EnrollLearnerInteractor implements EnrollLearner {
  constructor(
    private readonly courses: CourseCatalog,
    private readonly progress: LearningProgress,
    private readonly entitlements: SubscriptionEntitlements,
    private readonly enrollments: EnrollmentStore
  ) {}

  async execute(command: EnrollCommand): Promise<EnrollResult> {
    if (!command.learnerId.trim() || !command.courseId.trim()) {
      throw new Error("Invalid enrollment command");
    }

    const existing = await this.enrollments.findExisting(
      command.learnerId,
      command.courseId
    );
    if (existing !== null) {
      return {
        kind: "ALREADY_ENROLLED",
        enrollmentId: existing.enrollmentId
      };
    }

    const course = await this.courses.findById(command.courseId);
    if (course === null) return { kind: "COURSE_NOT_FOUND" };
    if (!course.openForEnrollment) return { kind: "COURSE_CLOSED" };

    const completed = await this.progress.completedCourseIds(
      command.learnerId
    );
    const missing = missingPrerequisites(
      course.requiredCourseIds,
      completed
    );
    if (missing.length > 0) {
      return {
        kind: "MISSING_PREREQUISITES",
        courseIds: missing
      };
    }

    if (course.requiresSubscription) {
      const permitted = await this.entitlements.hasAccess(
        command.learnerId,
        course.courseId
      );
      if (!permitted) return { kind: "SUBSCRIPTION_REQUIRED" };
    }

    const receipt = await this.enrollments.registerOnce(command);
    return {
      kind: receipt.kind === "CREATED"
        ? "ENROLLED"
        : "ALREADY_ENROLLED",
      enrollmentId: receipt.enrollmentId
    };
  }
}
```

**Những gì use case cố ý không làm:**

- Không đọc `req.params.course_id` hoặc gửi `res.status(201)`.
- Không parse chuỗi JSON của bảng khóa học.
- Không gọi `GET /entitlements` hay kiểm tra mã `429` của nhà cung cấp.
- Không gán `INSERT INTO enrollments` hoặc chuyển dòng ORM thành entity.
- Không diễn giải lỗi mạng như thể học viên không đủ điều kiện.

Use case vẫn **sở hữu thứ tự ra quyết định**: kiểm tra ghi danh đã có trước, rồi kiểm tra trạng thái khóa học, tiên quyết và quyền truy cập. Trong ví dụ, hành động lặp lại được trả `ALREADY_ENROLLED` ngay cả khi khóa đã đóng kể từ lần đăng ký đầu. Đây là lựa chọn nghiệp vụ của ví dụ, không phải quy tắc bắt buộc mọi sản phẩm.

## 6. Inbound HTTP adapter: từ route, principal sang command

### 6.1. Xác định hợp đồng giao thức ở vòng ngoài

Giả sử API công khai:

```http
POST /api/courses/clean-architecture/enrollments
Authorization: Bearer <token>

HTTP/1.1 201 Created
Content-Type: application/json

{"enrollment_id":"enr-314","status":"enrolled"}
```

Đây là **ví dụ giao thức**, không phải code domain. Tầng ngoài chịu trách nhiệm xác thực token, giải mã route, giới hạn kích thước, quản lý Content-Type và định dạng JSON trả về.

Đặc biệt, học viên **không được tự chọn `learnerId` trong body** nếu quy tắc là chỉ ghi danh cho bản thân. ID phải lấy từ danh tính đã xác thực do middleware tin cậy cung cấp.

### 6.2. Controller chuyển yêu cầu thành input model ứng dụng

```ts
// enrollment/adapters/http/enrollment-controller.ts
import {
  type EnrollLearner,
  type EnrollResult
} from "../../application/enroll-learner";
import {
  EntitlementUnavailableError
} from "../../application/enrollment-ports";

// Tương tự dữ liệu đã được HTTP framework và auth middleware xử lý.
export type HttpEnrollmentRequest = Readonly<{
  params: Readonly<{ course_id: unknown }>;
  principal: Readonly<{ learnerId: string }> | null;
}>;

export type HttpEnrollmentResponse = Readonly<{
  statusCode: number;
  body: unknown;
}>;

function present(result: EnrollResult): HttpEnrollmentResponse {
  switch (result.kind) {
    case "ENROLLED":
      return {
        statusCode: 201,
        body: {
          enrollment_id: result.enrollmentId,
          status: "enrolled"
        }
      };
    case "ALREADY_ENROLLED":
      return {
        statusCode: 200,
        body: {
          enrollment_id: result.enrollmentId,
          status: "already_enrolled"
        }
      };
    case "COURSE_NOT_FOUND":
      return { statusCode: 404, body: { error: "course_not_found" } };
    case "COURSE_CLOSED":
      return { statusCode: 409, body: { error: "course_closed" } };
    case "MISSING_PREREQUISITES":
      return {
        statusCode: 409,
        body: {
          error: "missing_prerequisites",
          missing_course_ids: result.courseIds
        }
      };
    case "SUBSCRIPTION_REQUIRED":
      return {
        statusCode: 403,
        body: { error: "subscription_required" }
      };
  }
}

export class EnrollmentController {
  constructor(private readonly useCase: EnrollLearner) {}

  async post(
    request: HttpEnrollmentRequest
  ): Promise<HttpEnrollmentResponse> {
    if (request.principal === null) {
      return { statusCode: 401, body: { error: "unauthenticated" } };
    }
    const courseId = request.params.course_id;
    if (
      typeof courseId !== "string" ||
      !/^[A-Za-z0-9_-]{1,80}$/.test(courseId)
    ) {
      return { statusCode: 400, body: { error: "invalid_course_id" } };
    }

    try {
      const result = await this.useCase.execute({
        learnerId: request.principal.learnerId,
        courseId
      });
      return present(result);
    } catch (error) {
      if (error instanceof EntitlementUnavailableError) {
        return {
          statusCode: 503,
          body: { error: "dependency_unavailable" }
        };
      }
      throw error; // Middleware lỗi chung xử lý, ghi log có kiểm soát.
    }
  }
}
```

**Vai trò của đoạn mã:**

1. **Decode/validation giao thức:** route parameter phải là chuỗi theo pattern được chấp nhận.
2. **Trust boundary:** `learnerId` lấy từ `principal` đã xác thực, không copy từ body do client gửi.
3. **Mapping input:** `course_id` thành `courseId` của command.
4. **Mapping output:** `ENROLLED` thành HTTP 201 và JSON `enrollment_id`; `COURSE_CLOSED` thành HTTP 409.
5. **Mapping lỗi hạ tầng:** timeout quyền truy cập không bị giả làm `SUBSCRIPTION_REQUIRED`.

Pattern ID, cách ánh xạ HTTP 403/409 và cấu trúc JSON là **quy ước API của ví dụ**. Nếu doanh nghiệp dùng UUID, đường dẫn có dấu hoặc GraphQL, adapter phải áp dụng hợp đồng tương ứng. Domain không nên biết pattern hoặc tên field HTTP.

### 6.3. Tại sao controller vẫn không “quá mỏng”?

Controller có nhiệm vụ chuyển đổi thật: xác nhận input theo giao thức, lấy danh tính tin cậy, quyết định status code và trình bày lỗi. Nó không cần chứa điều kiện đủ tiên quyết. Một controller vài chục dòng hoàn toàn hợp lý nếu phần lớn các dòng dùng cho mapping tại boundary.

**Không nên** để mọi adapter copy cả business workflow chỉ vì controller “có quyền kiểm tra dữ liệu”. Khi thêm CLI hoặc event consumer, các kênh ấy cần gọi cùng input port để nhận cùng quyết định nghiệp vụ.

## 7. Outbound SQL adapter: từ dòng bảng sang dữ kiện ứng dụng

Giả sử danh mục khóa học được lưu trong bảng với các cột:

```text
course_id                TEXT
is_open                  SMALLINT    -- 0 hoặc 1
requires_subscription    SMALLINT    -- 0 hoặc 1
required_course_ids_json TEXT        -- ví dụ '["intro", "foundations"]'
```

Schema này thuộc **mô hình lưu trữ**, không phải mô hình domain. Đưa `is_open: number` hoặc `required_course_ids_json: string` vào use case chỉ vì SQL driver trả vậy là làm lộ chi tiết kỹ thuật.

### 7.1. Mapping dữ liệu cần xác thực chứ không chỉ ép kiểu

```ts
// enrollment/adapters/persistence/sql-course-catalog.ts
import {
  type CourseCatalog,
  type CourseAdmission
} from "../../application/enrollment-ports";

type CourseRow = Readonly<{
  course_id: string;
  is_open: 0 | 1;
  requires_subscription: 0 | 1;
  required_course_ids_json: string;
}>;

type CourseTable = {
  findRowById(courseId: string): Promise<CourseRow | null>;
};

export class CourseDataMappingError extends Error {
  constructor() {
    super("Invalid course data from persistence");
  }
}

function decodeRequiredIds(raw: string): readonly string[] {
  let value: unknown;
  try {
    value = JSON.parse(raw);
  } catch {
    throw new CourseDataMappingError();
  }
  if (
    !Array.isArray(value) ||
    !value.every(
      (id) => typeof id === "string" && id.trim().length > 0
    )
  ) {
    throw new CourseDataMappingError();
  }
  // Chấp nhận danh sách hợp lệ; chính sách có cần loại trùng
  // hay giữ thứ tự được quy định bởi domain.
  return value as string[];
}

export class SqlCourseCatalog implements CourseCatalog {
  constructor(private readonly table: CourseTable) {}

  async findById(courseId: string): Promise<CourseAdmission | null> {
    const row = await this.table.findRowById(courseId);
    if (row === null) return null;

    if (
      row.is_open !== 0 && row.is_open !== 1 ||
      row.requires_subscription !== 0 &&
      row.requires_subscription !== 1
    ) {
      throw new CourseDataMappingError();
    }

    return {
      courseId: row.course_id,
      openForEnrollment: row.is_open === 1,
      requiresSubscription: row.requires_subscription === 1,
      requiredCourseIds: decodeRequiredIds(row.required_course_ids_json)
    };
  }
}
```

Tại đây `CourseTable` đại diện lớp truy vấn do SQL adapter kiểm soát, không phải output port của application. Class `SqlCourseCatalog` mới là implementation của `CourseCatalog` ở phía ngoài. Trong dự án thực, `CourseTable` có thể dựa trên driver hoặc ORM cụ thể.

**Điểm quan trọng của mapping:**

- `NULL`/không tìm thấy phải được phân biệt với database timeout hoặc JSON hỏng.
- Mã `0/1` thành boolean, chuỗi JSON thành danh sách ID có kiểu rõ.
- Parse thất bại **không** được biến thành danh sách tiên quyết rỗng; làm vậy có thể mở ghi danh trái quy tắc.
- Một repository/query adapter cần dùng parameterized query, giới hạn dữ liệu và xử lý lỗi driver; tuyệt đối không nối trực tiếp ID không tin cậy thành SQL string.
- Nếu cấu trúc dữ liệu bị hỏng hoặc không phù hợp schema, hệ thống cần báo lỗi và quan sát; không “sửa” bằng cách tự thay đổi chính sách.

Một cách tổ chức khác là để persistence mapper thành hàm thuần `courseRowToAdmission(row)` trong adapter rồi unit test riêng. Đây vẫn là mã thuộc vòng ngoài dù hàm đó thuần túy, vì nó biết schema database.

### 7.2. Adapter ghi cũng phải bảo vệ hợp đồng tại điểm ghi

Trong `EnrollmentStore.registerOnce`, một bước đọc trước rồi `INSERT` riêng biệt không bảo vệ chống hai yêu cầu đồng thời. SQL adapter cần thực thi **lệnh ghi có tính duy nhất/transaction** rồi chuyển kết quả thành `EnrollmentReceipt`:

```ts
// enrollment/adapters/persistence/sql-enrollment-store.ts
import {
  type EnrollmentStore,
  type EnrollmentReceipt
} from "../../application/enrollment-ports";

type RegistrationRow = Readonly<{
  enrollment_id: string;
}>;

type EnrollmentTable = {
  findByLearnerAndCourse(
    learnerId: string,
    courseId: string
  ): Promise<RegistrationRow | null>;

  // Một thao tác nguyên tử đã được DB implement với unique constraint.
  insertIfAbsent(input: {
    learnerId: string;
    courseId: string;
  }): Promise<
    | Readonly<{ status: "inserted"; row: RegistrationRow }>
    | Readonly<{ status: "duplicate"; row: RegistrationRow }>
  >;
};

export class SqlEnrollmentStore implements EnrollmentStore {
  constructor(private readonly table: EnrollmentTable) {}

  async findExisting(learnerId: string, courseId: string) {
    const row = await this.table.findByLearnerAndCourse(
      learnerId,
      courseId
    );
    return row === null ? null : { enrollmentId: row.enrollment_id };
  }

  async registerOnce(input: {
    learnerId: string;
    courseId: string;
  }): Promise<EnrollmentReceipt> {
    const result = await this.table.insertIfAbsent(input);
    return {
      kind: result.status === "inserted" ? "CREATED" : "ALREADY_EXISTS",
      enrollmentId: result.row.enrollment_id
    };
  }
}
```

**`insertIfAbsent` trong ví dụ là một khả năng mà DB adapter phải thực thi thực sự nguyên tử**, không phải lời bảo đảm tự có vì tên hàm. Nó phải dùng unique constraint/transaction hoặc cơ chế tương đương; khi duplicate, trả ID của bản ghi đã tồn tại, không sinh ID giả. Nếu sản phẩm cần phát sự kiện sau ghi danh mới, việc lưu event/outbox cùng giao dịch phải nằm trong hợp đồng persistence và implementation tương ứng.

Adapter không được quyết định “khóa đóng có được ghi danh không” khi use case đã sở hữu quy tắc đó. Nhưng adapter **phải** thực thi các bảo đảm lưu trữ mà contract của use case yêu cầu.

## 8. Outbound API adapter: ngăn thuật ngữ nhà cung cấp tràn vào chính sách

Dịch vụ gói học là hệ thống độc lập và trả payload như:

```json
{"state":"enabled","plan_code":"learning_plus","expires_at":"2027-03-01T00:00:00Z"}
```

Use case không cần hiểu `plan_code` hay `expires_at` nếu hệ thống gói học chịu trách nhiệm quyết định quyền đang hợp lệ. Nó chỉ cần câu trả lời được xác nhận: **có quyền học khóa này không?**

### 8.1. Chuẩn hóa kiểu trả về từ API ngoài

```ts
// enrollment/adapters/subscription/subscription-api-entitlements.ts
import {
  type SubscriptionEntitlements,
  EntitlementUnavailableError
} from "../../application/enrollment-ports";

type ProviderReply =
  | Readonly<{
      status: 200;
      payload: Readonly<{
        state: "enabled" | "disabled" | "pending";
        plan_code: string;
      }>;
    }>
  | Readonly<{ status: 404 }>
  | Readonly<{ status: 429 | 500 | 503 }>;

type SubscriptionApiClient = {
  lookupEntitlement(
    learnerId: string,
    courseId: string
  ): Promise<ProviderReply>;
};

export class SubscriptionApiEntitlements
  implements SubscriptionEntitlements {
  constructor(private readonly api: SubscriptionApiClient) {}

  async hasAccess(
    learnerId: string,
    courseId: string
  ): Promise<boolean> {
    let reply: ProviderReply;
    try {
      reply = await this.api.lookupEntitlement(learnerId, courseId);
    } catch {
      // Timeout, lỗi mạng, lỗi parse provider response không có nghĩa
      // học viên không có quyền.
      throw new EntitlementUnavailableError();
    }

    if (reply.status === 200) {
      // Ví dụ: provider xác nhận enabled là có quyền,
      // disabled/pending là chưa có quyền.
      return reply.payload.state === "enabled";
    }
    if (reply.status === 404) {
      // CHỈ hợp lệ nếu hợp đồng provider quy định
      // 404 = không có entitlement cho học viên/khóa học này.
      return false;
    }
    // 429/5xx = lỗi ngoài, không được chuyển thành từ chối học.
    throw new EntitlementUnavailableError();
  }
}
```

**Điều kiện quan trọng:** Việc cho rằng HTTP 404 nghĩa là “không có entitlement” chỉ đúng **theo hợp đồng cụ thể của nhà cung cấp**. Ở API khác, 404 có thể nghĩa sai route hoặc resource chưa được tạo do lỗi tích hợp; cách diễn giải phải được xác minh, không suy đoán từ số status.

Tương tự, `pending` có thể nghĩa là đang chờ xác minh thanh toán chứ không phải “không có quyền vĩnh viễn”. Nếu nghiệp vụ cần phân biệt trạng thái chờ, output port `hasAccess(): boolean` quá hẹp và phải được thay bằng result type như `ACTIVE | PENDING | INACTIVE`. **Adapter không nên vứt bỏ một trạng thái mà use case thật sự cần quyết định.**

### 8.2. Đơn vị, tiền tệ và thời gian là những phép chuyển đổi có rủi ro

Ngoài tên field, adapter còn xử lý những sai lệch:

| Dữ liệu phía ngoài | Rủi ro khi chuyển | Hợp đồng bên trong nên quy định |
| --- | --- | --- |
| Số tiền dạng chuỗi `"125000"` hoặc đơn vị cent | Sai đơn vị, mất độ chính xác số thực | Tiền tệ, đơn vị, quy tắc làm tròn; ưu tiên số nguyên/`Money` |
| Timestamp ISO kèm múi giờ | Nhầm thời điểm UTC với giờ địa phương | Kiểu thời điểm rõ ràng, chuẩn UTC tại biên |
| Ngày lịch `2027-03-01` | Nhầm “ngày” với “instant” | Time zone nghiệp vụ và quy tắc tính ngày |
| Vendor state `enabled/pending/disabled` | Mất trạng thái nghiệp vụ quan trọng | Enum/result trung lập, ánh xạ rõ ràng |
| JSON có field mới hoặc field mất | Tự mặc định sai, thay đổi ngầm | Schema kiểm tra, xử lý backward compatibility |
| Số điện thoại/ID chứa ký tự đặc biệt | Chuẩn hóa sai gây trùng hoặc thay danh tính | Quy tắc chuẩn hóa được xác nhận |
| `HTTP 429` | Biến sự cố quota thành lỗi “không có dữ liệu” | Lỗi tạm thời khác kết quả nghiệp vụ âm tính |

Adapter chịu trách nhiệm **chuyển biểu diễn**. Nhưng việc giá trị nào hợp lệ hoặc ngưỡng nào có ý nghĩa vẫn thuộc **domain/value object**; ví dụ adapter không tự quyết định giảm giá 5% chỉ vì đổi đơn vị tiền.

## 9. Chuyển lỗi qua boundary mà không làm sai ngữ nghĩa

Một lỗi kỹ thuật không đồng nghĩa với một quyết định nghiệp vụ.

| Điều adapter nhận thấy | Điều nó cần trả cho application | Điều không được làm |
| --- | --- | --- |
| DB không có dòng khóa học | `null` theo hợp đồng `CourseCatalog` | Đoán “khóa đã đóng” |
| DB timeout | Lỗi truy xuất tạm thời hoặc kết quả không chắc chắn | Trả `null` như không có dữ liệu |
| Provider trả “không có gói quyền” theo hợp đồng | `false` hoặc trạng thái `INACTIVE` | Ném lỗi hệ thống nếu đây là kết quả hợp lệ |
| Provider HTTP 429/503 | Lỗi dịch vụ ngoài tạm thời | Trả `false` thành “học viên không đủ quyền” |
| JSON response không đúng schema | Lỗi dữ liệu/giao thức | Ép kiểu `as any` rồi để domain xử lý |
| Unique constraint báo bản ghi đã tồn tại | `ALREADY_EXISTS` kèm ID đúng nếu contract cho phép | Coi mọi unique violation là “đã ghi danh” |
| HTTP request sai định dạng ID | HTTP 400; không gọi use case | Gọi repository và hi vọng SQL từ chối |

Một số lỗi có thể được phân loại thêm, chẳng hạn lỗi xác thực service-to-service, lỗi cấu hình credentials hoặc sự cố không thể retry. Chỉ chuẩn hóa thành loại lỗi mà use case **cần biết để lựa chọn hành vi**; giữ chi tiết provider trong log/telemetry có kiểm soát để chẩn đoán.

### 9.1. Không xử lý mọi exception bằng cùng một nhánh

```ts
// Phản ví dụ: che giấu sự cố và thay đổi quyết định nghiệp vụ.
async function hasAccessBad(
  api: SubscriptionApiClient,
  learnerId: string,
  courseId: string
): Promise<boolean> {
  try {
    const reply = await api.lookupEntitlement(learnerId, courseId);
    return reply.status === 200 &&
      reply.payload.state === "enabled";
  } catch {
    return false; // Lỗi mạng cũng trở thành từ chối ghi danh!
  }
}
```

Để sửa, phải **phân biệt** thông tin xác nhận không có quyền với việc không lấy được thông tin. Nếu hệ thống nghiệp vụ có chính sách fallback khi provider gián đoạn, chính sách fallback đó phải được nêu tường minh ở application/domain, không trở thành phản xạ tự ý của adapter.

### 9.2. Lỗi sau commit có thể cho kết quả chưa chắc chắn

Giả sử `registerOnce` gửi lệnh tới database, database commit thành công nhưng connection bị mất trước khi trả kết quả. Adapter không luôn có đủ thông tin để kết luận “chưa ghi”. Nếu client retry, storage phải có unique constraint/receipt và use case cần quy định hành vi khi đã tồn tại.

Không có phép ánh xạ exception nào tự bảo đảm **exactly-once**. Những tác dụng phụ như thu tiền và gửi email càng cần idempotency key, đối soát và trạng thái trung gian phù hợp. Chuyển lỗi đúng là điều kiện cần để xử lý an toàn, nhưng không thay cho thiết kế transaction.

## 10. Adapter cho sự kiện và các định dạng bất đồng bộ

Không chỉ REST hoặc SQL mới có chuyển đổi dữ liệu. Một event consumer cũng là inbound adapter, ví dụ khi hệ thống học tập nhận sự kiện đã hoàn thành khóa tiên quyết từ một dịch vụ khác.

Một message có thể chứa:

```json
{
  "event_type": "CourseCompleted",
  "schema_version": 2,
  "event_id": "evt-38",
  "occurred_at": "2027-03-01T09:00:00Z",
  "payload": {
    "learner_id": "learner-17",
    "course_id": "intro"
  }
}
```

Event consumer cần:

1. Kiểm tra loại sự kiện, phiên bản schema và tính xác thực nguồn.
2. Parse timestamp/ID theo hợp đồng producer.
3. Chuyển dữ liệu thành **command/query của application**; không truyền raw broker message vào domain.
4. Áp dụng dedup/idempotency khi message có thể được giao lại.
5. Ack/nack/retry/dead-letter theo semantics của broker và chính sách xử lý lỗi.

**Bẫy quan trọng:** “Nhận event” không đồng nghĩa “mọi nghiệp vụ trong event đều đúng và đã được xác thực”. Tùy trust boundary, application có thể phải kiểm tra thêm sự thật có thẩm quyền trước khi cập nhật trạng thái của mình.

### 10.1. Event outbound có định dạng riêng

Một application domain event như `EnrollmentRegistered({enrollmentId})` có thể được ghi dưới dạng outbox record. Publisher adapter chuyển nó thành JSON schema, thêm metadata (event ID, timestamp, schema version) rồi gửi lên broker. Tên topic, partition key và cách retry không cần đi ngược vào aggregate.

Đừng gọi broker trực tiếp từ phương thức `Enrollment.register()` chỉ để “phát thông báo nhanh”. Nếu trạng thái domain chưa commit hoặc broker lỗi, các hệ thống khác có thể nhìn thấy kết quả sai. Chọn transactional outbox hoặc quy trình có trạng thái và khả năng khôi phục theo yêu cầu.

## 11. Presenter và biến đổi output model

Inbound adapter thường làm **hai chiều**: đổi request thành input của use case, sau đó đổi output thành response của giao thức. Khi quy tắc trình bày phức tạp, có thể tách một **presenter** ra khỏi controller:

```ts
// enrollment/adapters/http/enrollment-presenter.ts
import { type EnrollResult } from
  "../../application/enroll-learner";

export function toEnrollmentHttpBody(result: EnrollResult): unknown {
  switch (result.kind) {
    case "ENROLLED":
      return {
        enrollment_id: result.enrollmentId,
        status: "enrolled"
      };
    case "ALREADY_ENROLLED":
      return {
        enrollment_id: result.enrollmentId,
        status: "already_enrolled"
      };
    case "MISSING_PREREQUISITES":
      return {
        error: "missing_prerequisites",
        missing_course_ids: result.courseIds
      };
    case "COURSE_NOT_FOUND":
      return { error: "course_not_found" };
    case "COURSE_CLOSED":
      return { error: "course_closed" };
    case "SUBSCRIPTION_REQUIRED":
      return { error: "subscription_required" };
  }
}
```

Đây là ví dụ về **presenter thuần túy thuộc adapter**. Việc tạo class riêng chỉ có ý nghĩa khi mapping phức tạp hoặc dùng chung giữa nhiều route. Nếu controller đã rõ, một hàm `present` cục bộ như phần 6 đủ tốt.

Không nên đưa logic tính tỷ lệ hoàn thành, kiểm tra tiên quyết hoặc chọn quyền học vào presenter. Presenter chỉ quyết định **cách trình bày một kết quả đã được xác định**.

### 11.1. Phân biệt API DTO với application response

Hãy chủ động đặt tên riêng:

- `EnrollResult`: output model thuộc application.
- `EnrollmentHttpResponse`: HTTP representation thuộc adapter.
- `CourseRow`: persistence representation thuộc SQL adapter.
- `ProviderReply`: representation của một dịch vụ ngoài.

Việc các kiểu này chứa dữ liệu tương tự không phải “duplicate code” cần xóa bằng cách dùng chung một class. Chúng có **lý do thay đổi độc lập**. Nếu dùng `CourseRow` làm HTTP response cho tiện, thay schema database có thể vô tình thay API công khai và làm lộ thông tin không cần thiết.

## 12. Kiểm thử mapping tại đúng ranh giới

Ta không cần khởi động database hoặc HTTP server để kiểm tra phần lớn chuyển đổi kiểu. Unit test adapter kiểm tra **mapping, schema và kết quả**; unit test use case kiểm tra **quy tắc/điều phối**; integration test kiểm tra **giao thức và cơ chế thật**.

### 12.1. Unit test HTTP adapter bằng fake input port

```ts
// enrollment/adapters/http/enrollment-controller.test.ts
import { strict as assert } from "node:assert";
import { test } from "node:test";
import { type EnrollLearner } from
  "../../application/enroll-learner";
import { EnrollmentController } from "./enrollment-controller";

test("lấy ID học viên đã xác thực và đổi result thành JSON", async () => {
  let calls = 0;
  const useCase: EnrollLearner = {
    execute: async (command) => {
      calls++;
      assert.deepEqual(command, {
        learnerId: "learner-7",
        courseId: "clean-architecture"
      });
      return { kind: "ENROLLED", enrollmentId: "enr-314" };
    }
  };

  const response = await new EnrollmentController(useCase).post({
    params: { course_id: "clean-architecture" },
    principal: { learnerId: "learner-7" }
  });

  assert.deepEqual(response, {
    statusCode: 201,
    body: {
      enrollment_id: "enr-314",
      status: "enrolled"
    }
  });
  assert.equal(calls, 1);
});

test("route không hợp lệ bị từ chối trước use case", async () => {
  const useCase: EnrollLearner = {
    execute: async () => {
      throw new Error("Must not call application");
    }
  };
  const response = await new EnrollmentController(useCase).post({
    params: { course_id: { injected: true } },
    principal: { learnerId: "learner-7" }
  });
  assert.deepEqual(response, {
    statusCode: 400,
    body: { error: "invalid_course_id" }
  });
});
```

Test thứ nhất chứng minh adapter chuyển `course_id` sang `courseId`, truyền danh tính từ principal đáng tin và trình bày result đúng dạng JSON. Test thứ hai chứng minh dữ liệu không đúng kiểu không đi vào application.

**Giới hạn của fake:** test này chưa xác minh token thật được middleware xác thực, cách HTTP framework parse route hoặc việc response được tuần tự hóa đúng; cần test tích hợp của HTTP adapter và middleware.

### 12.2. Unit test SQL mapper với bảng giả lập

```ts
// enrollment/adapters/persistence/sql-course-catalog.test.ts
import { strict as assert } from "node:assert";
import { test } from "node:test";
import {
  CourseDataMappingError,
  SqlCourseCatalog
} from "./sql-course-catalog";

test("SQL row hợp lệ được đổi sang dữ kiện ứng dụng", async () => {
  const adapter = new SqlCourseCatalog({
    findRowById: async () => ({
      course_id: "clean-architecture",
      is_open: 1,
      requires_subscription: 0,
      required_course_ids_json: '["intro","design"]'
    })
  });

  assert.deepEqual(await adapter.findById("clean-architecture"), {
    courseId: "clean-architecture",
    openForEnrollment: true,
    requiresSubscription: false,
    requiredCourseIds: ["intro", "design"]
  });
});

test("JSON tiến quyết bị hỏng không được hiểu thành rỗng", async () => {
  const adapter = new SqlCourseCatalog({
    findRowById: async () => ({
      course_id: "clean-architecture",
      is_open: 1,
      requires_subscription: 0,
      required_course_ids_json: '{"invalid":true}'
    })
  });

  await assert.rejects(
    adapter.findById("clean-architecture"),
    CourseDataMappingError
  );
});
```

Một mapper đúng phải bảo toàn ý nghĩa của dữ liệu. Test này phát hiện regression nguy hiểm: lỗi JSON không được âm thầm trở thành “không cần học tiên quyết”. Test use case bằng fake `CourseCatalog` không thể thay thế test mapper này.

### 12.3. Unit test provider adapter: kỹ thuật khác nghiệp vụ

```ts
// enrollment/adapters/subscription/subscription-api-entitlements.test.ts
import { strict as assert } from "node:assert";
import { test } from "node:test";
import {
  EntitlementUnavailableError
} from "../../application/enrollment-ports";
import {
  SubscriptionApiEntitlements
} from "./subscription-api-entitlements";

test("provider enabled được ánh xạ thành có quyền", async () => {
  const adapter = new SubscriptionApiEntitlements({
    lookupEntitlement: async () => ({
      status: 200,
      payload: { state: "enabled", plan_code: "learning_plus" }
    })
  });
  assert.equal(await adapter.hasAccess("learner-7", "advanced"), true);
});

test("provider 503 không được ánh xạ thành không có quyền", async () => {
  const adapter = new SubscriptionApiEntitlements({
    lookupEntitlement: async () => ({ status: 503 })
  });
  await assert.rejects(
    adapter.hasAccess("learner-7", "advanced"),
    EntitlementUnavailableError
  );
});
```

### 12.4. Kiểm thử use case và tích hợp

Unit test của `EnrollLearnerInteractor` nên dùng fake `CourseCatalog`, `LearningProgress`, `SubscriptionEntitlements` và `EnrollmentStore` để xác nhận:

- Khóa không tồn tại không phát sinh thao tác ghi.
- Khóa đóng không yêu cầu kiểm tra tiên quyết nếu chính sách muốn fail sớm.
- Thiếu tiên quyết trả danh sách khóa cần hoàn thành.
- Khóa miễn phí không gọi dịch vụ gói học.
- Lỗi `EntitlementUnavailableError` không được biến thành `SUBSCRIPTION_REQUIRED`.
- Nếu `registerOnce` trả `ALREADY_EXISTS` do yêu cầu đồng thời, use case trả đúng trạng thái lặp và ID đã lưu.

Integration test ở ngoài phải kiểm tra:

1. SQL query/ORM ánh xạ đúng schema thật và xử lý `NULL`, JSON, transaction.
2. Unique constraint thực sự ngăn hai bản ghi khi hai yêu cầu cùng chạy.
3. HTTP authentication middleware thực sự xác minh principal, không tin header giả.
4. Subscription API client giải mã version/status/schema và timeout theo hợp đồng nhà cung cấp.
5. Event/outbox nếu có được lưu cùng transaction và phát sau commit; consumer xử lý trùng.

Không nên coi “test với mock driver đã qua” là bằng chứng database thật giữ atomicity. **Mỗi cấp kiểm thử chứng minh một cam kết khác nhau**.

## 13. Kiểm tra hướng phụ thuộc bằng cấu trúc mã nguồn

Một cách tổ chức thư mục *có thể* dùng:

```text
src/
  enrollment/
    domain/
      prerequisite-policy.ts
    application/
      enroll-learner.ts
      enrollment-ports.ts
      enroll-learner-interactor.ts
    adapters/
      http/
        enrollment-controller.ts
      persistence/
        sql-course-catalog.ts
        sql-enrollment-store.ts
      subscription/
        subscription-api-entitlements.ts
  bootstrap/
    main.ts
```

Đây là ví dụ tổ chức **theo năng lực và mức trách nhiệm**, không phải yêu cầu phải có đúng số thư mục hay bắt buộc mọi chức năng đều có từng loại file.

Tại `bootstrap/main.ts`:

```ts
// Minh họa composition root — các concrete client được cấu hình ở ngoài.
const courses = new SqlCourseCatalog(courseTable);
const progress = new SqlLearningProgress(progressTable);
const entitlements = new SubscriptionApiEntitlements(subscriptionClient);
const enrollments = new SqlEnrollmentStore(enrollmentTable);

const interactor = new EnrollLearnerInteractor(
  courses,
  progress,
  entitlements,
  enrollments
);
const controller = new EnrollmentController(interactor);
```

Các biến `courseTable`, `progressTable`, `subscriptionClient`, `enrollmentTable` và class `SqlLearningProgress` là implementation/wiring thật cần cung cấp trong ứng dụng; ví dụ không phải một chương trình độc lập chạy ngay. Chỉ **composition root** biết đồng thời ứng dụng và adapter cụ thể để lắp ghép.

### 13.1. Bảng hướng import nên và không nên có

| File | Import phù hợp | Không nên import |
| --- | --- | --- |
| `domain/prerequisite-policy.ts` | Value object/hàm domain thuần | HTTP framework, ORM, application interactor |
| `application/enroll-learner-interactor.ts` | Domain + application ports | SQL adapter, `fetch` cho vendor API, `res.status` |
| `adapters/http/enrollment-controller.ts` | Application input port/result | SQL driver, chi tiết về bảng tiến độ |
| `adapters/persistence/sql-course-catalog.ts` | Application output port + SQL driver | HTTP controller, chính sách quyết định khóa đủ điều kiện |
| `adapters/subscription/...` | Application output port + SDK/API client | Cấu trúc HTTP response trả cho end user |
| `bootstrap/main.ts` | Interactor và concrete adapters | Quy tắc hoàn thành tiên quyết tự viết lại |

Có thể dùng dependency-cruiser, lint import boundaries hoặc kiểm tra đồ thị phụ thuộc trong CI để ngăn một thay đổi vô tình đưa ORM model vào application. Việc giữ Dependency Rule phải được **đánh giá trên import thực tế**, không chỉ tên folder.

## 14. Những anti-pattern thường gặp

| Anti-pattern | Hậu quả | Hướng thay đổi |
| --- | --- | --- |
| Controller vừa parse JSON vừa tính điều kiện học tiên quyết | Logic bị gắn HTTP và lặp ở CLI/event | Controller chỉ chuyển input; domain quyết định |
| Application nhận `Express.Request` hoặc `PrismaCourse` | Phụ thuộc vòng ngoài, sửa framework ảnh hưởng chính sách | Command, DTO và port do ứng dụng sở hữu |
| Dùng chung DB row làm HTTP response | Lộ schema, dữ liệu thừa và coupling qua các bên | Mapping sang output model rồi presentation DTO |
| SQL adapter tự quyết định `COURSE_CLOSED` từ nhiều điều kiện nghiệp vụ | Policy bị phân tán và khó unit test | Adapter trả dữ kiện, use case/domain đánh giá |
| `catch { return false; }` trên provider | Timeout trở thành từ chối nghiệp vụ | Lỗi kỹ thuật tách khỏi trạng thái âm tính |
| Parse JSON hỏng thành mảng rỗng | Bỏ qua điều kiện tiên quyết | Báo data mapping error và điều tra dữ liệu |
| Adapter chỉ forward toàn bộ SDK DTO qua interface | Không tạo anti-corruption boundary thật | Chọn kiểu dữ liệu nhỏ theo nhu cầu ứng dụng |
| Gọi provider trước commit rồi báo thành công | Có thể có side effect dù state nghiệp vụ không lưu | Outbox/workflow nhất quán |
| Tạo wrapper không có giá trị cho mọi hàm | Nhiều mã nhưng không giảm coupling | Tạo adapter tại ranh giới có chuyển đổi/phụ thuộc thực |
| Adapter tự retry tác vụ ghi tiền không có idempotency | Tác dụng phụ lặp, mất khả năng đối soát | Quy định retry, idempotency và trạng thái chưa rõ |
| Giấu lỗi schema bằng ép kiểu `as any` | Lỗi dữ liệu xuất hiện sâu trong domain | Kiểm schema ở biên, chuẩn hóa kết quả |
| Coi `INSERT` là toàn bộ logic ghi danh | Bỏ qua invariant, concurrency và event | Use case quyết định; adapter commit với cam kết rõ |

## 15. Bài tập: thay một cổng dữ liệu mà không sửa quy tắc nghiệp vụ

Một nền tảng bán khóa học đang dùng cơ sở dữ liệu nội bộ để xác nhận thanh toán. Nay nhóm phải dùng dịch vụ thanh toán bên ngoài với response:

```json
{
  "payment_ref": "pay-108",
  "result_code": "SETTLED",
  "amount_minor": "125000",
  "currency": "VND",
  "processed_at": "2027-04-10T09:30:00Z"
}
```

Use case **Kích hoạt khóa học sau thanh toán** chỉ cần biết một khoản thanh toán đã được xác nhận thành công, đúng người trả/đơn hàng và đúng số tiền cần thu hay chưa. Các dữ liệu về quyền sở hữu thanh toán phải được lấy từ nguồn có thẩm quyền; không thể kết luận an toàn chỉ từ `payment_ref` hoặc chuỗi trạng thái do client gửi.

### Yêu cầu thực hành

1. Đề xuất một output port ở application theo **nhu cầu xác minh khoản thanh toán**, không copy toàn bộ API provider.
2. Xác định cách ánh xạ `SETTLED`, `PENDING`, `DECLINED` và response lỗi/timeout thành kết quả hoặc lỗi hợp đồng.
3. Chuẩn hóa `amount_minor` với loại tiền và đơn vị chính xác; không suy đoán rằng mọi tiền tệ đều có hai chữ số thập phân.
4. Tách việc xác minh dữ kiện thanh toán khỏi **quy tắc có được kích hoạt khóa học**.
5. Xác định cách xử lý nếu nhận webhook đã thanh toán trước khi trạng thái ghi danh/đơn hàng được lưu.
6. Viết một fake adapter test và một integration/contract test cho API ngoài.

### Hướng giải tham khảo

Giả sử nhà cung cấp **quy định riêng** rằng `amount_minor` đối với VND trong API này là số đơn vị tiền được hệ thống nội bộ chấp nhận (không áp dụng quy tắc này mặc định cho provider khác). Một hợp đồng có thể như sau:

```ts
// application/ports/payment-confirmation.ts
export type VerifiedPayment =
  | Readonly<{
      status: "CONFIRMED";
      transactionId: string;
      amountVnd: number;
      enrollmentId: string;
    }>
  | Readonly<{ status: "PENDING" }>
  | Readonly<{ status: "DECLINED" }>;

export interface PaymentConfirmationReader {
  findVerifiedPayment(
    paymentReference: string
  ): Promise<VerifiedPayment>;
}
```

Adapter thanh toán phải **xác minh nguồn response, cách liên kết transaction với enrollment và đơn vị tiền**, kiểm tra định dạng số tiền an toàn rồi ánh xạ sang `VerifiedPayment`. Nếu provider chỉ cung cấp `payment_ref` mà không xác định được chủ sở hữu giao dịch và enrollment tương ứng, adapter không thể tự chế `enrollmentId`; cần bổ sung cơ chế tra cứu có thẩm quyền trước khi cam kết rằng thanh toán được xác minh.

Use case dùng các dữ kiện đã được xác minh để quyết định có kích hoạt khóa học không và lưu trạng thái bằng repository/transaction phù hợp. `PENDING` không thể bị đổi thành `DECLINED` chỉ để giao diện dễ hiển thị. Nếu provider timeout, cần biểu diễn sự cố hoặc kết quả chưa xác định, **không** trả `DECLINED`.

Nếu webhook có thể gửi lại, consumer dùng event ID/idempotency key và transaction để tránh kích hoạt nhiều lần. Nếu payment đến trước enrollment, cần thiết kế trạng thái chờ đối soát hoặc hàng đợi xử lý lại, không ép tạo dữ liệu domain giả.

## 16. Checklist review chuyển đổi dữ liệu tại adapter

1. **Boundary rõ:** Biểu diễn nào thuộc HTTP, SQL, SDK, event; kiểu nào thuộc application/domain?
2. **Hướng phụ thuộc đúng:** Domain/application có import framework/driver/DTO nhà cung cấp không?
3. **Input chuẩn:** Route, query, header, body có được giải mã và kiểm tra định dạng trước use case không?
4. **Danh tính tin cậy:** ID người gọi có đến từ nguồn đã xác thực, không phải field bất kỳ do client khai báo không?
5. **Output trung lập:** Use case trả kết quả nghiệp vụ; adapter mới quyết định HTTP status, JSON field và định dạng hiển thị?
6. **Mapping không mất nghĩa:** Enum/provider status quan trọng có được biểu diễn đúng thay vì gộp âm thầm không?
7. **Đơn vị dữ liệu:** Tiền, timestamp, time zone, mã ID và encoding đã có quy tắc chuyển đổi rõ chưa?
8. **Sai schema:** JSON lỗi, trường thiếu hoặc giá trị lạ được xử lý minh bạch, không dùng giá trị mặc định nguy hiểm?
9. **Lỗi phân biệt:** Không tìm thấy, bị từ chối nghiệp vụ, timeout và không chắc commit có khác nhau không?
10. **Ghi đúng hợp đồng:** Unique constraint, transaction, version và event/outbox có được bảo vệ tại adapter lưu trữ không?
11. **Có kiểm thử mapper:** Unit test cho mapping bình thường và dữ liệu lỗi; integration/contract test cho provider/database thật?
12. **Không thừa lớp:** Adapter có ranh giới chuyển đổi/phụ thuộc thực, hay chỉ là wrapper sao chép SDK mà không bảo vệ điều gì?

## 17. Tổng kết

**Interface Adapter là lớp phiên dịch ở ranh giới Clean Architecture.** Inbound adapter đổi HTTP/CLI/event thành command/query của ứng dụng rồi trình bày kết quả theo giao thức. Outbound adapter đổi lời gọi theo port của ứng dụng thành SQL/API/SDK và chuyển dữ liệu, lỗi của hệ thống ngoài về mô hình trung lập.

**Chuyển đổi kỹ thuật** gồm parse, serialize, validate schema, ánh xạ tên trường, kiểu dữ liệu, đơn vị, mã lỗi và giao thức. **Quyết định nghiệp vụ** gồm kiểm tra khóa học còn mở, tiên quyết đã thỏa, trạng thái aggregate hợp lệ và một hành động có được phép không. Hai nhóm này hỗ trợ nhau nhưng có **lý do thay đổi khác nhau**, vì thế không nên đặt trong cùng một controller hay repository khổng lồ.

Khi tách đúng ranh giới, bạn có thể đổi REST thành GraphQL, SQL thành một datastore khác hoặc thay nhà cung cấp gói học mà **không cần sửa chính sách đã được xác nhận**. Use case vẫn điều phối qua input/output ports, domain vẫn bảo vệ quy tắc, còn composition root nối adapter cụ thể theo Dependency Rule.

Câu hỏi dùng để review: **“Nếu nhà cung cấp đổi tên field, dữ liệu JSON thay dạng hoặc framework HTTP đổi cách trả response, có phải sửa domain/use case không?”** Nếu có mà nghiệp vụ không đổi, nhiều khả năng cần đưa phép chuyển đổi ấy trở lại adapter.
