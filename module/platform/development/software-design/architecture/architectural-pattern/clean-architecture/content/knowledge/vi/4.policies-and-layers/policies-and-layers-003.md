# Trách nhiệm điều phối và thực hiện mục tiêu người dùng của tầng application

Trong Clean Architecture, **tầng application** là nơi các **Use Case** biến một mục tiêu của người dùng thành quy trình xử lý cụ thể. Tầng này phối hợp các đối tượng miền, kiểm soát thứ tự thao tác, quyết định khi nào gọi ra các hệ thống ngoài thông qua **port/boundary**, và trả về kết quả có ý nghĩa với ứng dụng.

Bài thuộc chương **Chính sách và tầng** của module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. Mục tiêu học tập chung là tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework bằng **Dependency Rule**, đồng thời thiết kế entity, use case, boundary, adapter, composition root và kiểm thử phụ thuộc để hệ thống dễ thay đổi.

**Ý chính:** Tầng application chịu trách nhiệm **thực hiện một mục tiêu**; tầng domain chịu trách nhiệm **bảo đảm các quy tắc nghiệp vụ cốt lõi**; tầng adapter và framework chịu trách nhiệm **giao tiếp và cơ chế thực thi**.

## 1. Application nằm ở đâu trong Clean Architecture?

Một sơ đồ giản lược:

~~~mermaid
flowchart TB
    F["Frameworks & Drivers<br/>HTTP, database, UI, queue"]
    A["Interface Adapters<br/>Controller, presenter, gateway"]
    U["Application / Use Cases<br/>Điều phối mục tiêu, input/output ports"]
    E["Entities / Domain<br/>Bất biến và chính sách nghiệp vụ"]
    F -->|"phụ thuộc mã nguồn vào trong"| A
    A -->|"phụ thuộc mã nguồn vào trong"| U
    U -->|"phụ thuộc mã nguồn vào trong"| E
~~~

Trong cách trình bày Clean Architecture phổ biến, tầng application tương ứng với **Use Cases**: một vòng chính sách gần lõi hơn controller và database, nhưng gần tác vụ người dùng hơn Entity. Tên folder trong dự án có thể là `application`, `usecases` hoặc `services`; **vị trí kiến trúc được xác định bằng trách nhiệm và hướng phụ thuộc**, không bằng tên thư mục.

| Thành phần | Câu hỏi chính | Ví dụ trên nền tảng học tập |
| --- | --- | --- |
| **Domain/Entity** | “Điều kiện nào luôn phải đúng?” | Khóa học đóng không được ghi danh; học viên bị đình chỉ không đủ điều kiện |
| **Application/Use Case** | “Để hoàn thành yêu cầu ghi danh, phải thực hiện những bước nào?” | Xác định học viên, tìm khóa học, kiểm tra quy tắc, lưu ghi danh, trả kết quả |
| **Input adapter** | “Yêu cầu từ HTTP/CLI/message được chuyển sang lệnh ứng dụng ra sao?” | Chuyển JSON thành `EnrollInput`; chuyển lỗi sang mã HTTP |
| **Output adapter** | “Cần nói chuyện với hệ lưu trữ hay dịch vụ ngoài bằng cách nào?” | Truy vấn PostgreSQL; ánh xạ row thành Entity; bảo đảm uniqueness |
| **Composition root** | “Các implementation thực được lắp vào Use Case ở đâu?” | Tạo SQL adapter, clock và `EnrollLearner` lúc khởi động |

Application không phải tên khác của toàn bộ “backend”. Một API server có nhiều phần thuộc framework và adapter, trong khi nội dung chính sách ứng dụng chỉ nằm ở các Use Case và các hợp đồng do chúng sở hữu.

## 2. “Điều phối” nghĩa là gì?

**Điều phối (orchestration)** là tổ chức các bước và sự phụ thuộc để hoàn thành một mục tiêu, bao gồm cả xử lý kết quả không thành công.

Ví dụ với mục tiêu **“Ghi danh học viên vào khóa học”**, Use Case có thể:

1. Nhận mã học viên và mã khóa học dưới dạng input thuần.
2. Kiểm tra input đủ cấu trúc để chạy quy trình.
3. Yêu cầu port tìm học viên; báo không tìm thấy nếu cần.
4. Yêu cầu port tìm khóa học; báo không tìm thấy nếu cần.
5. Gọi các hành vi của Entity để kiểm tra điều kiện ghi danh.
6. Tạo lượt ghi danh tại một thời điểm cụ thể.
7. Yêu cầu port lưu lượt ghi danh theo cách chống ghi trùng.
8. Trả về kết quả ở dạng ứng dụng, không gắn với HTTP hay SQL.

~~~mermaid
flowchart TD
    I["EnrollInput<br/>learnerId, courseId"] --> V{"Input hợp lệ?"}
    V -- "Không" --> E1["INVALID_INPUT"]
    V -- "Có" --> L["Tìm học viên"]
    L --> X{"Có học viên?"}
    X -- "Không" --> E2["LEARNER_NOT_FOUND"]
    X -- "Có" --> C["Tìm khóa học"]
    C --> Y{"Có khóa học?"}
    Y -- "Không" --> E3["COURSE_NOT_FOUND"]
    Y -- "Có" --> P["Entity kiểm tra quy tắc"]
    P --> Z{"Đủ điều kiện?"}
    Z -- "Không" --> E4["Lỗi quy tắc miền"]
    Z -- "Có" --> S["Ghi danh qua output port"]
    S --> D{"Đã tồn tại?"}
    D -- "Có" --> E5["ALREADY_ENROLLED"]
    D -- "Không" --> O["EnrollOutput"]
~~~

Sơ đồ thể hiện **luồng điều khiển khi chạy**, không phải mũi tên phụ thuộc mã nguồn. Use Case có thể gọi “ra ngoài” thông qua một interface; mã nguồn của nó vẫn chỉ phụ thuộc vào hợp đồng ở phía trong.

### Những gì application quyết định

- **Trình tự**: bước nào chạy trước, điều kiện nào chặn bước sau.
- **Mục tiêu**: một lệnh ghi danh phải đi tới trạng thái thành công hoặc một kết quả lỗi có nghĩa.
- **Phối hợp**: Entity nào cần nạp, port nào cần gọi, kết quả nào cần kết hợp.
- **Ranh giới của thao tác**: khi nào cần một hành động lưu bền vững, tính nguyên tử, hoặc một cơ chế retry có kiểm soát.
- **Hợp đồng**: đầu vào, đầu ra và lỗi ứng dụng mà các adapter có thể chuyển đổi.

### Những gì application không nên quyết định

- Câu SQL cụ thể, cách mở kết nối, loại database hay ORM.
- URL, HTTP status, header, cookie, tên component giao diện.
- Cách serialize JSON, bố cục màn hình hoặc thông báo hiển thị theo ngôn ngữ.
- Chi tiết HTTP framework, message broker, SMTP client hay SDK thanh toán.

**Phân biệt quan trọng:** Application được phép quyết định “cần lưu một lượt ghi danh”, nhưng phải nhờ output port để adapter thực hiện lưu. Application cũng có thể quyết định “tác vụ phải hoàn thành như một đơn vị nhất quán”, nhưng không cần biết cú pháp `BEGIN`/`COMMIT` hoặc kiểu transaction của một ORM.

## 3. Phân chia chính sách miền và chính sách ứng dụng

Hai nhóm đều chứa **chính sách**; không nên mặc định mọi điều kiện `if` thuộc Use Case, cũng không nên nhồi mọi quy trình vào Entity.

| Quyết định | Nơi phù hợp | Vì sao |
| --- | --- | --- |
| Khóa học đã đóng không thể nhận thêm ghi danh | **Course Entity/domain policy** | Quy tắc về trạng thái hợp lệ của khóa học |
| Học viên bị đình chỉ không đủ điều kiện tham gia | **Learner Entity/domain policy** | Quy tắc gắn với khái niệm học viên |
| Muốn ghi danh phải tìm học viên rồi khóa học | **Use Case** | Trình tự của mục tiêu ghi danh |
| Khi ghi danh thành công, trả mã học viên và khóa học | **Use Case / output contract** | Hợp đồng kết quả của tác vụ ứng dụng |
| `ALREADY_ENROLLED` được chuyển thành HTTP 409 | **HTTP adapter/presenter** | Quy ước của giao thức HTTP |
| Ghi danh được lưu bằng `INSERT ... ON CONFLICT` | **Persistence adapter** | Cơ chế bảo đảm tính nhất quán tại database |
| Lấy thời gian ghi danh từ đồng hồ hệ thống | **Clock adapter qua port** | Nguồn thời gian là cơ chế ngoài; Use Case quyết định khi nào dùng |

Một quy tắc khó phân loại nên được hỏi theo **lý do thay đổi**: nếu đổi trình tự thao tác người dùng mà quy tắc không đổi, nó có thể thuộc domain; nếu đổi quy trình tác vụ mà Entity vẫn hợp lệ, nó có thể thuộc application.

### Không biến Use Case thành nơi nhồi nghiệp vụ

Ví dụ kém:

~~~typescript
// Kém: mỗi Use Case có thể tự diễn đạt quy tắc khóa học đóng.
if (course.status !== "OPEN") {
  throw new Error("COURSE_CLOSED");
}
~~~

Nếu quy tắc này là bất biến của khóa học và được dùng ở nhiều kênh, hãy đặt hành vi `course.assertEnrollmentOpen()` trong Entity. Use Case gọi hành vi đó trong thời điểm phù hợp của quy trình.

## 4. Thiết kế một Use Case ghi danh

Ví dụ dưới đây dùng TypeScript để minh họa kiến trúc. Các class được tách theo vai trò; có thể thay TypeScript bằng Java, C#, Kotlin hoặc ngôn ngữ khác mà giữ nguyên nguyên tắc.

### 4.1. Domain chỉ giữ dữ liệu và quy tắc miền

~~~typescript
// domain/Enrollment.ts
export type DomainViolationCode = "COURSE_CLOSED" | "LEARNER_SUSPENDED";

export class DomainViolation extends Error {
  constructor(readonly code: DomainViolationCode) {
    super(code);
    this.name = "DomainViolation";
  }
}

export class Course {
  constructor(
    readonly id: string,
    private readonly enrollmentOpen: boolean
  ) {}

  assertEnrollmentOpen(): void {
    if (!this.enrollmentOpen) {
      throw new DomainViolation("COURSE_CLOSED");
    }
  }
}

export class Learner {
  constructor(
    readonly id: string,
    private readonly active: boolean
  ) {}

  assertCanEnroll(): void {
    if (!this.active) {
      throw new DomainViolation("LEARNER_SUSPENDED");
    }
  }
}

export class Enrollment {
  private constructor(
    readonly learnerId: string,
    readonly courseId: string,
    readonly enrolledAt: Date
  ) {}

  static create(learnerId: string, courseId: string, now: Date): Enrollment {
    if (!learnerId.trim() || !courseId.trim()) {
      throw new Error("INVALID_ENROLLMENT_ID");
    }
    return new Enrollment(learnerId, courseId, new Date(now.getTime()));
  }
}
~~~

Entity không có phụ thuộc vào Use Case, HTTP, ORM hay database. `Course` biết khi nào có thể mở ghi danh; `Learner` biết khi nào học viên hợp lệ; `Enrollment` giữ dữ liệu của lượt ghi danh.

Ví dụ cố ý đơn giản hóa chính sách để tập trung vào orchestration. Hệ thống thật có thể cần thêm điều kiện về lịch, quyền, yêu cầu tiên quyết và giới hạn số lượng; các điều kiện đó vẫn phải được đặt theo đúng phạm vi trách nhiệm.

### 4.2. Application sở hữu input, output, lỗi và output ports

~~~typescript
// application/EnrollLearner.ts
import { Course, Enrollment, Learner } from "../domain/Enrollment";

export interface LearnerReader {
  findById(learnerId: string): Promise<Learner | null>;
}

export interface CourseReader {
  findById(courseId: string): Promise<Course | null>;
}

export interface EnrollmentWriter {
  // Phải được hiện thực theo cách không tạo ghi danh trùng khi chạy đồng thời.
  createIfAbsent(enrollment: Enrollment): Promise<"CREATED" | "EXISTS">;
}

export interface Clock {
  now(): Date;
}

export type EnrollInput = {
  learnerId: string;
  courseId: string;
};

export type EnrollOutput = {
  learnerId: string;
  courseId: string;
  enrolledAt: string;
};

export type EnrollmentUseCaseErrorCode =
  | "INVALID_INPUT"
  | "LEARNER_NOT_FOUND"
  | "COURSE_NOT_FOUND"
  | "ALREADY_ENROLLED";

export class EnrollmentUseCaseError extends Error {
  constructor(readonly code: EnrollmentUseCaseErrorCode) {
    super(code);
    this.name = "EnrollmentUseCaseError";
  }
}

export class EnrollLearner {
  constructor(
    private readonly learners: LearnerReader,
    private readonly courses: CourseReader,
    private readonly enrollments: EnrollmentWriter,
    private readonly clock: Clock
  ) {}

  async execute(input: EnrollInput): Promise<EnrollOutput> {
    if (!input.learnerId.trim() || !input.courseId.trim()) {
      throw new EnrollmentUseCaseError("INVALID_INPUT");
    }

    const learner = await this.learners.findById(input.learnerId);
    if (!learner) {
      throw new EnrollmentUseCaseError("LEARNER_NOT_FOUND");
    }

    const course = await this.courses.findById(input.courseId);
    if (!course) {
      throw new EnrollmentUseCaseError("COURSE_NOT_FOUND");
    }

    learner.assertCanEnroll();
    course.assertEnrollmentOpen();

    const enrollment = Enrollment.create(
      learner.id,
      course.id,
      this.clock.now()
    );

    const result = await this.enrollments.createIfAbsent(enrollment);
    if (result === "EXISTS") {
      throw new EnrollmentUseCaseError("ALREADY_ENROLLED");
    }

    return {
      learnerId: enrollment.learnerId,
      courseId: enrollment.courseId,
      enrolledAt: enrollment.enrolledAt.toISOString()
    };
  }
}
~~~

Ở đây Use Case điều phối một đường xử lý rõ ràng:

- **Input port** có thể là phương thức `execute(input)` của class Use Case; khi cần tách thêm, có thể định nghĩa interface `EnrollLearnerInputBoundary`.
- **Output ports** là `LearnerReader`, `CourseReader`, `EnrollmentWriter` và `Clock`, mô tả các năng lực cần từ bên ngoài.
- **Output DTO** `EnrollOutput` không chứa đối tượng Response hoặc database row.
- **Lỗi** có mã ứng dụng ổn định; adapter quyết định ánh xạ chúng sang HTTP, CLI hay thông điệp.
- **Dependency Injection** qua constructor cho phép lắp các adapter thực hoặc fake trong kiểm thử.

**Tại sao `Clock` là port?** Nếu gọi trực tiếp `new Date()` bên trong Use Case thì vẫn có thể chấp nhận ở một ứng dụng nhỏ, nhưng việc tách nguồn thời gian giúp kiểm thử xác định và thay nguồn thời gian một cách có chủ đích, đặc biệt với quy tắc có hạn chót.

## 5. Use Case “biết việc cần làm”, adapter “biết cách thực hiện”

Đoạn application trên khai báo `EnrollmentWriter.createIfAbsent()`. Một adapter PostgreSQL có thể hiện thực bằng ràng buộc duy nhất trên cặp `(learner_id, course_id)`, cùng thao tác insert nguyên tử.

~~~typescript
// adapters/persistence/PostgresEnrollmentWriter.ts
import { Enrollment } from "../../domain/Enrollment";
import { EnrollmentWriter } from "../../application/EnrollLearner";

type QueryResult = { rowCount: number };

export interface SqlClient {
  query(
    sql: string,
    values: readonly unknown[]
  ): Promise<QueryResult>;
}

export class PostgresEnrollmentWriter implements EnrollmentWriter {
  constructor(private readonly db: SqlClient) {}

  async createIfAbsent(
    enrollment: Enrollment
  ): Promise<"CREATED" | "EXISTS"> {
    const result = await this.db.query(
      "INSERT INTO enrollments (learner_id, course_id, enrolled_at) " +
      "VALUES ($1, $2, $3) " +
      "ON CONFLICT (learner_id, course_id) DO NOTHING",
      [enrollment.learnerId, enrollment.courseId, enrollment.enrolledAt]
    );

    return result.rowCount === 1 ? "CREATED" : "EXISTS";
  }
}
~~~

**Giả định quan trọng của ví dụ:** bảng `enrollments` phải có unique constraint/index phù hợp trên `(learner_id, course_id)`; adapter này dùng cú pháp PostgreSQL và kiểu client minh họa, chưa phải toàn bộ cấu hình kết nối của một ứng dụng chạy được. Use Case không cần biết constraint, câu SQL hay mã lỗi của driver.

Phân biệt giữa *ý định ứng dụng* và *cơ chế kỹ thuật*:

- Application yêu cầu **không tạo hai lượt ghi danh cho cùng học viên và khóa học** thông qua hợp đồng `createIfAbsent`.
- Persistence adapter đảm bảo hợp đồng đó bằng unique constraint và câu lệnh ghi nguyên tử.
- Khi thay storage, adapter mới phải duy trì **ngữ nghĩa của port**, không chỉ triển khai cùng tên phương thức.

Nếu chỉ viết `exists()` rồi `insert()` ở hai thao tác tách biệt, hai request đồng thời có thể cùng thấy “chưa tồn tại” và tạo trùng. Do đó hợp đồng ở ví dụ yêu cầu phép ghi bảo đảm tính nguyên tử.

## 6. Input boundary: nhận mục tiêu, tránh rò rỉ HTTP

Use Case chỉ nhận `EnrollInput`. HTTP controller là nơi chuyển body thành input, ánh xạ lỗi ra response.

~~~typescript
// adapters/http/EnrollController.ts
import {
  EnrollLearner,
  EnrollmentUseCaseError
} from "../../application/EnrollLearner";
import { DomainViolation } from "../../domain/Enrollment";

type HttpResponse = { status: number; body: unknown };

export class EnrollController {
  constructor(private readonly enrollLearner: EnrollLearner) {}

  async handle(body: unknown, authenticatedLearnerId: string): Promise<HttpResponse> {
    if (!body || typeof body !== "object") {
      return { status: 400, body: { code: "INVALID_BODY" } };
    }

    const data = body as Record<string, unknown>;
    if (typeof data.courseId !== "string") {
      return { status: 400, body: { code: "INVALID_BODY" } };
    }

    try {
      const output = await this.enrollLearner.execute({
        learnerId: authenticatedLearnerId,
        courseId: data.courseId
      });
      return { status: 201, body: output };
    } catch (error) {
      if (error instanceof EnrollmentUseCaseError ||
          error instanceof DomainViolation) {
        const code = error.code;
        const status =
          code === "LEARNER_NOT_FOUND" || code === "COURSE_NOT_FOUND" ? 404 :
          code === "INVALID_INPUT" ? 400 : 409;
        return { status, body: { code } };
      }

      // Lỗi ngoài dự kiến cần được ghi log ở lớp ngoài; không lộ chi tiết.
      return { status: 500, body: { code: "INTERNAL_ERROR" } };
    }
  }
}
~~~

**Lưu ý về danh tính:** Controller trong ví dụ nhận `authenticatedLearnerId` từ cơ chế xác thực đã được thực hiện ở adapter/middleware, thay vì tin giá trị `learnerId` do người dùng tùy ý gửi trong body. Nếu tác vụ có vai trò quản trị viên được ghi danh thay học viên khác, Use Case cần một input và quy tắc phân quyền tương ứng. Việc xác thực token/cookie thuộc vòng ngoài; **quyết định một hành động có được phép hay không** phải được biểu đạt qua chính sách application/domain phù hợp.

Mã lỗi ứng dụng không chứa HTTP status. Vì vậy cùng một Use Case có thể được gọi bởi CLI, consumer message hoặc API REST; mỗi adapter trình bày kết quả theo cách riêng.

## 7. Composition root lắp ghép phần thực thi

Use Case không tự tạo PostgreSQL client, HTTP router hoặc đồng hồ hệ thống. Các implementation được cấp từ **composition root** ở phía ngoài:

~~~typescript
// main/bootstrap.ts — pseudocode minh họa wiring
const connection = createPostgresConnection(config.databaseUrl);

const learners = new PostgresLearnerReader(connection);
const courses = new PostgresCourseReader(connection);
const enrollments = new PostgresEnrollmentWriter(connection);
const clock = { now: () => new Date() };

const useCase = new EnrollLearner(
  learners,
  courses,
  enrollments,
  clock
);

const controller = new EnrollController(useCase);
registerPostEnrollmentRoute(httpServer, controller);
~~~

Các hàm và adapter không được định nghĩa trong đoạn mã là **placeholder cho triển khai thực tế**. Trách nhiệm của composition root là tạo kết nối, khởi tạo adapter, gắn port với implementation và đăng ký entry point.

Quy tắc hướng phụ thuộc cần giữ:

~~~mermaid
flowchart LR
    HTTP["HTTP Adapter"] --> UC["EnrollLearner<br/>Application"]
    SQL["PostgreSQL Adapter"] --> PORT["EnrollmentWriter<br/>Port trong application"]
    UC --> PORT
    UC --> DOMAIN["Domain Entities"]
    SQL --> DOMAIN
    ROOT["Composition Root"] --> HTTP
    ROOT --> SQL
    ROOT --> UC
~~~

Mũi tên là **phụ thuộc mã nguồn**; trong runtime, `EnrollLearner` gọi phương thức của port và implementation cụ thể chạy ở adapter. Use Case **không import ngược** `PostgresEnrollmentWriter`, `EnrollController` hoặc `bootstrap`.

## 8. Transaction, nhất quán và điều phối nhiều bước

Application không chỉ xử lý quy trình “đọc → kiểm tra → ghi” đơn giản. Với tác vụ gồm nhiều bước thay đổi trạng thái, nó còn phải xác định **ranh giới nghiệp vụ của một lần thực hiện**.

Ví dụ mở rộng: ghi danh thành công cần **lưu Enrollment và một event để gửi thông báo**. Nếu lưu Enrollment thành công nhưng ghi event thất bại, hai thành phần có thể không nhất quán. Không nên để Use Case import transaction object từ ORM để xử lý vấn đề đó.

Có ít nhất hai cách tổ chức theo ngữ nghĩa tác vụ:

1. **Port mức thao tác nguyên tử:** `EnrollmentRegistration.register(enrollment, event)`; implementation lưu đồng thời Enrollment và outbox event trong một transaction. Use Case mô tả ý định, adapter bảo đảm nguyên tử.
2. **Unit of Work/transaction boundary trung lập:** application định nghĩa interface thực thi một khối công việc có tính nguyên tử; adapter cung cấp transaction thực tế. Cần thiết kế cẩn thận để không làm lộ connection hoặc transaction type của ORM ra application.

Với thao tác gửi email tới hệ thống bên ngoài, một transaction database không thể tự động rollback email đã gửi. Có thể dùng **outbox pattern**, event bất đồng bộ và cơ chế retry/idempotency ở thích hợp. Application diễn đạt khi nào cần phát sự kiện; adapter/hạ tầng thực hiện truyền và lưu bền vững.

### Điều phối không đồng nghĩa với “tự làm mọi thứ”

Use Case có thể phối hợp nhiều port:

~~~text
SubmitOrder Use Case
  ├─ Load cart (port)
  ├─ Domain: tính tổng tiền và kiểm tra quy tắc
  ├─ Check promotion eligibility (port)
  ├─ Reserve inventory (port)
  ├─ Persist order + outbox event (port)
  └─ Return SubmitOrderResult
~~~

Nếu tồn kho hoặc thanh toán nằm ở hệ thống từ xa, quy trình có thể cần saga, bù trừ và xử lý lỗi từng bước. Những cơ chế này phải được thiết kế theo đặc tính thực, không thể “gắn transaction” là xong. Nguyên tắc bất biến là **Use Case chịu trách nhiệm ý định và phối hợp**, còn các port/adapter hiện thực khả năng kỹ thuật.

## 9. Validation, authorization và lỗi ở application

Một sự phân chia thực tế giúp tránh logic bị trộn vào controller:

| Loại kiểm tra/quyết định | Nơi thích hợp | Ví dụ |
| --- | --- | --- |
| Hình dạng dữ liệu truyền vào | Input adapter | Body JSON là object, `courseId` là chuỗi |
| Điều kiện tối thiểu của Use Case | Application | Có mã học viên và khóa học trước khi tìm dữ liệu |
| Bất biến miền | Entity/domain service | Học viên bị đình chỉ không thể ghi danh |
| Quyền thực hiện mục tiêu ứng dụng | Application/domain qua policy/port | Chỉ học viên được phép hoặc nhân viên có quyền mới được ghi danh |
| Xác thực token/session | Adapter/framework | Đọc Bearer token, kiểm tra chữ ký token |
| Ánh xạ lỗi ra giao thức | Output adapter/presenter | `COURSE_NOT_FOUND` → HTTP 404 |

**Authorization không nên chỉ là kiểm tra UI.** Một Use Case phục vụ nhiều entry point vẫn phải thực hiện những kiểm tra quyền có ý nghĩa với mục tiêu; có thể tiêm policy/port độc lập để xác định quyền khi cần. Đồng thời, port lưu trữ hoặc quyền truy cập cơ sở dữ liệu vẫn có thể cần cơ chế bảo vệ riêng.

Nên phân biệt **lỗi dự kiến** của nghiệp vụ/tác vụ (không đủ điều kiện, không tồn tại, trùng lặp) với **lỗi hạ tầng** (database không kết nối, timeout, dịch vụ ngoài không phản hồi). Use Case không nên nuốt mọi exception và trả “thành công”; adapter cần chuyển lỗi kỹ thuật sang thông tin phù hợp, đồng thời ghi log và cảnh báo mà không làm lộ chi tiết nhạy cảm.

## 10. Kiểm thử orchestration độc lập framework và database

Khi application nhận các port qua constructor, có thể kiểm thử chính quy trình mà không mở HTTP server hay kết nối PostgreSQL.

### 10.1. Kiểm tra thứ tự điều phối và kết quả

~~~typescript
// tests/EnrollLearner.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import { Course, Enrollment, Learner } from "../domain/Enrollment";
import { EnrollLearner } from "../application/EnrollLearner";

test("ghi danh hợp lệ theo đúng thứ tự và trả kết quả", async () => {
  const calls: string[] = [];
  let persisted: Enrollment | null = null;

  const useCase = new EnrollLearner(
    {
      findById: async (id) => {
        calls.push("load-learner");
        return new Learner(id, true);
      }
    },
    {
      findById: async (id) => {
        calls.push("load-course");
        return new Course(id, true);
      }
    },
    {
      createIfAbsent: async (enrollment) => {
        calls.push("save-enrollment");
        persisted = enrollment;
        return "CREATED";
      }
    },
    { now: () => new Date("2026-01-01T00:00:00.000Z") }
  );

  const output = await useCase.execute({
    learnerId: "learner-1",
    courseId: "course-1"
  });

  assert.deepEqual(calls, [
    "load-learner",
    "load-course",
    "save-enrollment"
  ]);
  assert.equal(output.enrolledAt, "2026-01-01T00:00:00.000Z");
  assert.equal(persisted !== null, true);
});
~~~

Đây là **unit test của application**: kiểm thử đường đi hợp lệ, số lần gọi port và DTO trả về. `Clock` fake làm thời gian hoàn toàn xác định.

### 10.2. Kiểm tra dừng quy trình khi vi phạm chính sách

~~~typescript
test("khóa học đóng thì không gọi ghi dữ liệu", async () => {
  let writeCalls = 0;
  const useCase = new EnrollLearner(
    { findById: async (id) => new Learner(id, true) },
    { findById: async (id) => new Course(id, false) },
    {
      createIfAbsent: async () => {
        writeCalls++;
        return "CREATED";
      }
    },
    { now: () => new Date("2026-01-01T00:00:00.000Z") }
  );

  await assert.rejects(
    useCase.execute({
      learnerId: "learner-1",
      courseId: "course-1"
    }),
    /COURSE_CLOSED/
  );
  assert.equal(writeCalls, 0);
});
~~~

Các ca khác nên có: học viên không tồn tại, khóa học không tồn tại, học viên bị đình chỉ, input rỗng, port trả `EXISTS` và lỗi lưu trữ ngoài dự kiến.

### 10.3. Những điều unit test không chứng minh được

Unit test có fake port không chứng minh implementation thật của `createIfAbsent()` nguyên tử. Cần thêm **integration test** để xác nhận unique constraint, transaction và kết quả của các request đồng thời. Cũng cần test adapter HTTP để chắc chắn lỗi ứng dụng được ánh xạ đúng.

| Cấp kiểm thử | Mục tiêu | Hạ tầng thực |
| --- | --- | --- |
| **Domain unit test** | Invariant của Course, Learner, Enrollment | Không |
| **Application unit test** | Thứ tự điều phối, nhánh lỗi, port được gọi/không gọi, output | Không, dùng fake |
| **Adapter integration test** | Mapping, query, unique constraint, timeout, transaction | Thường có database/service thử nghiệm |
| **End-to-end test** | Wiring và đường đi từ entry point đến kết quả | Có, nhưng chọn tình huống trọng yếu |

Một chỉ dấu tốt về ranh giới: **để chạy unit test Use Case, không cần boot HTTP server hoặc khởi tạo ORM**. Đây là dấu hiệu hỗ trợ kiểm tra kiến trúc, còn việc kiểm tra import/phụ thuộc tĩnh cần thực hiện riêng.

## 11. Những mùi thiết kế thường gặp

| Dấu hiệu | Vấn đề | Hướng sửa |
| --- | --- | --- |
| Controller truy vấn database, kiểm tra nghiệp vụ rồi trả response | Trộn giao tiếp, chính sách và persistence | Đưa quy trình vào Use Case, luật miền vào Entity, SQL vào gateway |
| Use Case nhận `Express.Request` hoặc trả `Response` | Application gắn với framework | Dùng input/output DTO thuần, để adapter chuyển đổi |
| Use Case gọi `new PrismaClient()` | Phụ thuộc hạ tầng ở phía trong | Định nghĩa output port và inject adapter ở composition root |
| Use Case chứa nhiều phép kiểm tra invariant của Entity | Quy tắc miền bị phân tán | Chuyển invariant vào hành vi Entity/domain service |
| Use Case ủy quyền mọi thứ cho `ServiceManager.run()` không rõ ý nghĩa | Mục tiêu và trình tự bị che giấu | Đặt tên Use Case theo mục tiêu người dùng; biểu diễn các bước chính rõ ràng |
| Use Case gọi trực tiếp email/API ngoài nhưng không có retry/idempotency | Dễ có lỗi một phần trong quy trình nhiều bước | Thiết kế port, outbox hoặc workflow thích hợp |
| Repository interface chỉ có trong thư mục database, application phải import nó | Đảo chiều sở hữu hợp đồng | Chuyển interface cần thiết vào application |
| Application có hàng chục interface chỉ để bọc các hàm thuần | Abstraction không phục vụ ranh giới có ý nghĩa | Tạo port khi nó bảo vệ dependency hoặc tăng khả năng kiểm thử và thay thế |

**Không cần ép mỗi Use Case thành một class**: có thể dùng function, command handler hay service tùy ngôn ngữ và quy mô. Điều cần bảo vệ là sự rõ ràng của mục tiêu, việc sở hữu hợp đồng và Dependency Rule.

## 12. Hướng dẫn refactor service đang trộn trách nhiệm

Giả sử `EnrollmentController` vừa đọc request, gọi ORM, quyết định khóa học mở hay đóng, lưu và trả HTTP response:

~~~text
EnrollmentController
  ├─ đọc bearer token, parse JSON
  ├─ truy vấn learners, courses
  ├─ kiểm tra học viên và trạng thái khóa học
  ├─ insert enrollment
  └─ trả 201 / 404 / 409
~~~

Có thể tách theo thứ tự an toàn:

1. **Xác định mục tiêu đầu vào/đầu ra**: “ghi danh một học viên vào một khóa học” với `EnrollInput`, `EnrollOutput` và các lỗi dự kiến.
2. **Trích xuất chính sách miền**: điều kiện khóa học mở, học viên đủ điều kiện thành hành vi Entity.
3. **Trích xuất quy trình**: tạo `EnrollLearner.execute()` với thứ tự và nhánh xử lý rõ ràng.
4. **Định nghĩa output ports** cho việc đọc học viên, đọc khóa học, lưu nguyên tử và lấy thời gian.
5. **Giữ mã HTTP ở controller**, ORM/SQL ở persistence adapter, mapping dữ liệu tại boundary.
6. **Lắp ghép tại composition root**, không khởi tạo ORM trong Use Case.
7. **Kiểm thử từng ranh giới**: unit test Domain/Application, integration test persistence và các ca API quan trọng.
8. **Chặn import ngược**: bảo đảm application không import adapter, framework hoặc kiểu ORM ở cả phụ thuộc trực tiếp lẫn gián tiếp.

Việc refactor có thể thực hiện từng Use Case, không nhất thiết thay toàn bộ hệ thống cùng lúc. Kiểm soát hành vi hiện tại bằng kiểm thử trước khi chuyển trách nhiệm giúp giảm rủi ro thay đổi ngoài ý muốn.

## 13. Câu hỏi luyện tập

**Tình huống 1:** Một Use Case có điều kiện “nếu khóa học bị đóng, từ chối ghi danh”. Có nên đặt điều kiện đó ở controller vì controller đã có dữ liệu khóa học?

*Gợi ý:* Đây là quy tắc miền; đặt trong Entity hoặc domain policy thích hợp rồi gọi từ Use Case. Controller chỉ xử lý biểu diễn yêu cầu/kết quả.

**Tình huống 2:** Ứng dụng chuyển REST sang message consumer. Cần thay phần nào để vẫn ghi danh bằng cùng quy trình?

*Gợi ý:* Viết input adapter mới chuyển message thành `EnrollInput` và ánh xạ kết quả theo giao thức; Use Case, Entity và output ports có thể giữ nguyên nếu yêu cầu nghiệp vụ không đổi.

**Tình huống 3:** Kết quả ghi danh cần hiển thị “01/01/2026” thay cho ISO 8601. Có nên sửa Use Case?

*Gợi ý:* Cách trình bày ngày thuộc presenter/adapter. Use Case nên trả một giá trị thời gian ổn định theo hợp đồng ứng dụng.

**Tình huống 4:** Dự án lưu `Enrollment` vào database, rồi gọi SMTP gửi email ngay trong transaction SQL. Nếu SMTP thất bại, có bảo đảm rollback cả hai bước?

*Gợi ý:* Transaction của một database không rollback được email đã gửi. Cân nhắc outbox + worker, idempotency và định nghĩa trạng thái xử lý đúng theo yêu cầu.

**Tình huống 5:** Unit test Use Case dùng fake repository đều qua, nhưng hai request đồng thời vẫn tạo ghi danh trùng. Trách nhiệm nằm ở đâu?

*Gợi ý:* Application cần hợp đồng lưu có ngữ nghĩa chống trùng và xử lý kết quả; adapter/database phải đảm bảo nguyên tử bằng unique constraint hoặc giải pháp đồng thời thích hợp; integration test kiểm tra điều đó.

**Tình huống 6:** Cùng một Use Case cần nhận ID học viên từ token cho người học, nhưng admin được chọn ID khác. Nên thiết kế ở đâu?

*Gợi ý:* Adapter xác thực và cung cấp danh tính đã được xác nhận. Application thiết kế actor/context và quy tắc authorization theo mục tiêu; không tin một trường do client tự khai là actor.

## 14. Tổng kết

Application trong Clean Architecture là nơi **biến mục tiêu thành quy trình có kiểm soát**. Nó nhận một input có ý nghĩa, gọi Entity để áp dụng bất biến, điều phối các port để đọc/ghi hoặc giao tiếp ngoài, rồi trả về output và lỗi dành cho tác vụ.

Để thực hành đúng:

- **Đặt quy tắc miền vào Domain**, quy trình mục tiêu vào Use Case, giao thức và SQL vào adapter.
- **Application sở hữu các input/output contract và output ports** mà nó cần; adapter phía ngoài triển khai các port.
- **Dependency Rule** kiểm soát phụ thuộc mã nguồn về phía trong, dù lời gọi runtime có thể đi ra ngoài qua interface.
- **Tính nguyên tử và lỗi một phần** phải được diễn đạt rõ trong hợp đồng application và hiện thực bằng cơ chế thích hợp ở adapter.
- **Kiểm thử application bằng fake ports** để xác nhận điều phối; kiểm thử tích hợp để xác nhận cơ chế lưu trữ, uniqueness và wiring thật.

Một Use Case được thiết kế tốt cho phép trả lời rõ bốn câu hỏi: **“Người dùng muốn đạt điều gì?”, “Những bước chính và quyết định nghiệp vụ là gì?”, “Tầng application cần những khả năng ngoài nào?”, “Nếu thay giao diện hoặc database thì phần chính sách nào phải thay?”**
