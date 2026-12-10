# Tránh service locator, global state và việc tạo dependency rải rác trong lõi

## 1. Ai tạo và nối các dependency của ứng dụng?

Trong Clean Architecture, entity và use case cần các năng lực như đọc khóa học, ghi danh, lấy thời gian hiện tại hoặc gửi thông báo. Chúng nên khai báo **hợp đồng cần dùng** qua constructor và port. Các implementation cụ thể như SQL repository, HTTP client, logger, clock hoặc message publisher thuộc những vòng ngoài.

Vậy ai sẽ tạo những implementation đó và nối chúng thành một ứng dụng chạy được? Câu trả lời là **Composition Root**: điểm khởi tạo ở rìa ngoài cùng của ứng dụng, nơi biết cả use case lẫn adapter để tạo object graph và inject dependency vào đúng chỗ.

Nếu use case tự gọi `new SqlCourseRepository()`, lõi đã biết chi tiết persistence. Nếu use case gọi `container.resolve("CourseRepository")`, nó đã biết một service locator. Nếu mọi nơi đọc `globalThis.services.courseRepository`, dependency bị ẩn trong global state. Cả ba cách đều làm luồng phụ thuộc khó nhìn, khó kiểm thử và khó thay implementation.

Composition Root tập trung việc lắp ghép tại startup/entry point, để:

- Core chỉ phụ thuộc vào abstraction và chính sách nghiệp vụ.
- Adapter phụ thuộc vào port mà phía trong sở hữu.
- Một ứng dụng có thể lắp cùng use case với SQL, in-memory adapter hoặc dịch vụ khác nhau.
- Test có thể đưa fake/mock vào constructor mà không khởi động toàn bộ hệ thống.
- Vòng đời của connection pool, worker, request context và tài nguyên có thể được quản lý rõ ràng.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vai trò của Composition Root và vị trí của nó trong Clean Architecture.
2. Phân biệt **Dependency Injection** với **Service Locator** và hiểu vì sao locator làm dependency bị ẩn.
3. Nhận diện global mutable state và việc tạo dependency cụ thể rải rác trong core.
4. Tổ chức object graph bằng constructor injection và factory ở outer layer.
5. Chọn lifecycle phù hợp cho singleton, request-scoped và transient dependencies.
6. Khởi tạo, kiểm tra cấu hình, xử lý lỗi startup và giải phóng tài nguyên một cách có kiểm soát.
7. Kiểm thử use case độc lập và kiểm tra composition graph tại integration boundary.

## 2. Composition Root trong kiến trúc

**Composition Root** là một vị trí (hoặc một nhóm module có điểm vào rõ ràng) chịu trách nhiệm tạo implementation và nối dependency của ứng dụng. Nó thường nằm tại:

- `main.ts`, `server.ts` hoặc bootstrap module của HTTP application.
- Entry point của CLI.
- Entry point của background worker hoặc message consumer.
- Bootstrap của một process chạy scheduled job.

Nó được phép biết cả concrete adapter và use case vì đây là **vòng ngoài cùng**. Các vòng trong không được gọi ngược lên composition root để xin dependency.

~~~mermaid
flowchart TB
  subgraph Outer["Outer layer / Composition Root"]
    Config["Load & validate config"]
    Pool["Database pool"]
    Sql["SQL repository adapters"]
    Clock["SystemClock"]
    Root["buildApplication()"]
    Config --> Root
    Pool --> Root
    Sql --> Root
    Clock --> Root
  end
  subgraph Inner["Application & Domain"]
    UC["RegisterEnrollment use case"]
    Ports["CourseReader / EnrollmentWriter / Clock ports"]
    Policy["Enrollment policy"]
    UC --> Ports
    UC --> Policy
  end
  Root --> UC
  Sql -. "implements" .-> Ports
  Clock -. "implements" .-> Ports
  Http["HTTP controller / route"] --> UC
~~~

Sơ đồ mô tả **hướng phụ thuộc mã nguồn**: composition root tạo và truyền adapter vào use case; use case chỉ biết port. Lúc runtime, controller gọi use case, use case gọi interface và implementation được inject đáp ứng interface đó.

### 2.1. Composition Root không phải một tầng nghiệp vụ mới

Composition Root không quyết định:

- Học viên có đủ điều kiện ghi danh hay không.
- Khóa học đã mở hoặc còn chỗ không.
- Cách tính học phí, hạn mức hoặc điểm số.
- Quy tắc retry nghiệp vụ hay trạng thái đơn hàng.

Nó quyết định **implementation nào được dùng, object nào được tạo, scope nào được áp dụng và các thành phần được nối với nhau ra sao**. Chính sách nghiệp vụ vẫn ở domain/use case.

## 3. Dependency Injection và Service Locator khác nhau thế nào?

Hai kỹ thuật đều có thể lấy implementation của một dependency, nhưng cách thể hiện mối quan hệ rất khác.

### 3.1. Constructor Injection: dependency hiện rõ

~~~ts
interface CourseReader {
  findById(courseId: string): Promise<Course | null>;
}

class RegisterEnrollment {
  constructor(private readonly courses: CourseReader) {}

  async execute(command: RegisterCommand): Promise<Result> {
    const course = await this.courses.findById(command.courseId);
    // ...
  }
}
~~~

Nhìn constructor là biết use case cần `CourseReader`. Compiler và test có thể kiểm tra hợp đồng này. Composition root tạo implementation rồi truyền vào:

~~~ts
const courses = new SqlCourseReader(database);
const registerEnrollment = new RegisterEnrollment(courses);
~~~

### 3.2. Service Locator: dependency bị che sau một lần tra cứu

~~~ts
class RegisterEnrollment {
  async execute(command: RegisterCommand): Promise<Result> {
    const courses = ServiceRegistry.resolve<CourseReader>("CourseReader");
    const course = await courses.findById(command.courseId);
    // ...
  }
}
~~~

Constructor không cho biết use case cần gì. Muốn hiểu dependency phải đọc thân hàm và biết registry được cấu hình ở đâu. Nếu key bị sai, implementation thiếu hoặc scope không phù hợp, lỗi có thể chỉ xuất hiện khi một nhánh code chạy.

**Service Locator** là một đối tượng/registry mà consumer tự gọi để tra implementation theo key/type. Một DI container có thể dùng cơ chế registry bên trong, nhưng khi container được gọi trực tiếp từ use case hoặc domain, nó đang được dùng như Service Locator.

### 3.3. Bảng so sánh

| Tiêu chí | Constructor Injection | Service Locator |
| --- | --- | --- |
| Dependency nhìn thấy ở đâu? | Chữ ký constructor | Ẩn trong thân hàm/registry |
| Khi tạo object | Caller cung cấp dependency | Consumer tự tra cứu |
| Kiểm tra thiếu dependency | Thường phát hiện khi wiring/khởi tạo | Có thể chỉ phát hiện khi resolve |
| Unit test | Truyền fake trực tiếp | Phải cấu hình registry hoặc global container |
| Scope/lifecycle | Caller/composition root kiểm soát | Dễ bị locator che giấu |
| Thay implementation | Thay ở nơi lắp ghép | Có thể phụ thuộc key, registration và runtime state |
| Khả năng đọc | Nêu rõ hợp đồng cần thiết | Cần lần theo registry |

Không phải mọi registry đều xấu: container có thể hữu ích tại **composition root** để quản lý object graph lớn. Vấn đề xuất hiện khi business code biết container và tự resolve dependency.

## 4. Global State làm dependency biến thành ngầm định

Global state là dữ liệu hoặc service được truy cập từ nhiều nơi mà không truyền qua constructor, tham số hoặc context rõ ràng. Ví dụ:

~~~ts
// Pseudocode: không nên chia sẻ một registry mutable ở cấp module.
declare const database: CourseSqlClient;
export const appServices = {
  courseReader: new SqlCourseReader(database),
  clock: new SystemClock(),
};

class RegisterEnrollment {
  async execute(command: RegisterCommand) {
    const repository = appServices.courseReader;
    // ...
  }
}
~~~

Những vấn đề thường gặp:

- **Test phụ thuộc lẫn nhau:** một test thay global service có thể ảnh hưởng test khác nếu không reset đúng cách.
- **Khó chạy song song:** hai test hoặc hai request có thể ghi đè cùng trạng thái.
- **Khó thay cấu hình:** ứng dụng có nhiều tenant, nhiều database hoặc nhiều môi trường test không thể chọn dependency theo từng instance rõ ràng.
- **Vòng đời mơ hồ:** không biết ai tạo, ai đóng connection hoặc khi nào thay implementation.
- **Dependency khó quan sát:** chữ ký hàm không cho biết nó đang sử dụng những service nào.

### 4.1. Không phải mọi giá trị dùng chung đều là global mutable state

Một hằng số bất biến như mã tiền tệ mặc định hoặc một bảng mapping readonly có thể được chia sẻ an toàn. Một connection pool singleton được composition root quản lý cũng có thể hợp lý. Điều cần tránh là **consumer tùy ý truy cập một vùng mutable dùng chung và tự thay đổi dependency hoặc trạng thái ứng dụng**.

Ví dụ, `process.env` có thể được đọc tại bootstrap rồi parse thành `AppConfig` bất biến. Không nên để mọi use case tự đọc biến môi trường; như vậy chúng vừa phụ thuộc process runtime vừa khó kiểm soát cấu hình.

## 5. Tạo dependency rải rác trong lõi làm mất hướng phụ thuộc

Một lỗi khác không cần service locator hoặc global:

~~~ts
// Không nên: core tự biết implementation cụ thể.
class RegisterEnrollment {
  async execute(command: RegisterCommand) {
    const db = new PrismaClient();
    const repository = new PrismaCourseRepository(db);
    const mailer = new SmtpMailer(process.env.SMTP_URL!);
    // ...
  }
}
~~~

Hệ quả:

- Use case import ORM và SMTP adapter.
- Mỗi lần gọi có thể tạo connection/client mới, gây rò rỉ tài nguyên hoặc tăng chi phí.
- Test phải khởi động database hoặc mock constructor cụ thể.
- Không thể dễ dàng thay persistence hoặc mail provider.
- Việc tạo và giải phóng tài nguyên bị phân tán, khó biết ai sở hữu.

**Core được phép tạo object thuộc chính domain của nó** khi đó là cách tạo Value Object/entity hợp lệ, chẳng hạn `new Money(...)`. Điều cần tránh là core tự tạo **adapter/hạ tầng** hoặc tự chọn implementation cụ thể cho port.

## 6. Ví dụ xuyên suốt: ứng dụng ghi danh khóa học

Ta xây dựng một ứng dụng có:

- HTTP controller nhận lệnh ghi danh.
- Use case `RegisterEnrollment` điều phối quy tắc.
- `CourseReader` đọc khóa học.
- `EnrollmentWriter` lưu ghi danh.
- `Clock` cung cấp ngày hiện tại.
- SQL adapters là implementation ở infrastructure.

Các chính sách minh họa:

1. Chỉ ghi danh khóa học đã `published`.
2. Không ghi danh nếu khóa học đã đóng.
3. Dùng ngày hiện tại từ Clock port khi command không chỉ định ngày.
4. Một học viên không được tạo hai ghi danh trùng trong cùng khóa học.

Mục tiêu bài học không phải thiết kế lại nghiệp vụ ghi danh, mà là **lắp các thành phần này đúng nơi**.

### 6.1. Domain model và policy thuần

File minh họa `src/core/domain/course.ts`:

~~~ts
export type Course = Readonly<{
  id: string;
  status: "draft" | "published" | "closed";
  title: string;
}>;

export type EnrollmentDecision =
  | { kind: "allowed" }
  | { kind: "rejected"; reason: "COURSE_NOT_OPEN" };

export function canEnroll(course: Course): EnrollmentDecision {
  if (course.status !== "published") {
    return { kind: "rejected", reason: "COURSE_NOT_OPEN" };
  }
  return { kind: "allowed" };
}
~~~

Đây là mô hình nghiệp vụ thuần, không import ORM, framework, container hoặc biến môi trường.

### 6.2. Application ports và use case

File minh họa `src/core/application/register-enrollment.ts`:

~~~ts
import type { Course } from "../domain/course";
import { canEnroll } from "../domain/course";

export interface CourseReader {
  findById(courseId: string): Promise<Course | null>;
}

export interface EnrollmentWriter {
  create(input: {
    courseId: string;
    learnerId: string;
    enrolledOn: string;
  }): Promise<"created" | "already_exists">;
}

export interface Clock {
  todayIso(): string;
}

export type RegisterCommand = Readonly<{
  courseId: string;
  learnerId: string;
  enrolledOn: string | null;
}>;

export type RegisterResult =
  | { kind: "registered" }
  | { kind: "course_not_found" }
  | { kind: "course_not_open" }
  | { kind: "already_registered" };

export class RegisterEnrollment {
  constructor(
    private readonly courses: CourseReader,
    private readonly enrollments: EnrollmentWriter,
    private readonly clock: Clock,
  ) {}

  async execute(command: RegisterCommand): Promise<RegisterResult> {
    const course = await this.courses.findById(command.courseId);
    if (!course) return { kind: "course_not_found" };

    const decision = canEnroll(course);
    if (decision.kind === "rejected") {
      return { kind: "course_not_open" };
    }

    const enrolledOn = command.enrolledOn ?? this.clock.todayIso();
    const result = await this.enrollments.create({
      courseId: course.id,
      learnerId: command.learnerId,
      enrolledOn,
    });
    return result === "created"
      ? { kind: "registered" }
      : { kind: "already_registered" };
  }
}
~~~

Use case khai báo ba dependency trong constructor. Nó không biết `SqlCourseReader`, `PrismaClient`, `SystemClock` hoặc DI container. Nếu sau này thay SQL bằng in-memory adapter, chữ ký use case không cần thay.

Lưu ý: `EnrollmentWriter.create` cần được adapter bảo vệ bằng unique constraint hoặc thao tác nguyên tử để chống hai request tạo trùng. Composition Root không giải quyết invariant đó; nó chỉ lắp implementation đáp ứng hợp đồng.

## 7. Adapter cụ thể nằm ở vòng ngoài

Ví dụ adapter minh họa. Các kiểu client dưới đây được định nghĩa riêng trong infrastructure để code core không import chúng.

### 7.1. SQL repository adapter

File minh họa `src/adapters/sql-course-reader.ts`:

~~~ts
import type { CourseReader } from "../core/application/register-enrollment";
import type { Course } from "../core/domain/course";

type CourseRow = Readonly<{
  course_id: string;
  status_code: string;
  title: string;
}>;

export interface CourseSqlClient {
  findCourseRow(id: string): Promise<CourseRow | null>;
}

export class SqlCourseReader implements CourseReader {
  constructor(private readonly sql: CourseSqlClient) {}

  async findById(id: string): Promise<Course | null> {
    const row = await this.sql.findCourseRow(id);
    if (!row) return null;

    const statusMap: Record<string, Course["status"]> = {
      D: "draft",
      P: "published",
      C: "closed",
    };
    const status = statusMap[row.status_code];
    if (!status) throw new Error("UNKNOWN_COURSE_STATUS");

    return {
      id: row.course_id,
      status,
      title: row.title,
    };
  }
}
~~~

Adapter import `CourseReader` và `Course` từ core, rồi chuyển row SQL sang kiểu miền. Hướng phụ thuộc mã nguồn đi **từ adapter vào trong**. Core không import adapter.

### 7.2. Các implementation khác

~~~ts
import type { Clock } from "../core/application/register-enrollment";

export class SystemClock implements Clock {
  todayIso(): string {
    return new Date().toISOString().slice(0, 10);
  }
}

export class FixedClock implements Clock {
  constructor(private readonly value: string) {}
  todayIso(): string {
    return this.value;
  }
}
~~~

`SystemClock` là implementation production; `FixedClock` phù hợp test hoặc một workflow cần thời gian xác định. Trong hệ thống thực tế, cần thống nhất **timezone nghiệp vụ** (UTC hay múi giờ của khóa học) thay vì mặc định `toISOString()` luôn phản ánh ngày địa phương mong muốn.

## 8. Composition Root tạo object graph

Giả sử infrastructure cung cấp:

- `DatabasePool`: quản lý kết nối và có phương thức `close()`.
- `SqlCourseReader`: adapter đọc khóa học.
- `SqlEnrollmentWriter`: adapter ghi danh.
- `SystemClock`: clock production.
- `RegisterEnrollment`: use case.
- `EnrollmentHttpController`: HTTP adapter.

Composition root có thể là một factory rõ ràng:

File minh họa `src/bootstrap/build-application.ts`:

~~~ts
import { RegisterEnrollment } from "../core/application/register-enrollment";
import { SqlCourseReader } from "../adapters/sql-course-reader";
import { SqlEnrollmentWriter } from "../adapters/sql-enrollment-writer";
import { SystemClock } from "../adapters/system-clock";
import { EnrollmentHttpController } from "../adapters/http/enrollment-controller";
import type { AppConfig } from "./config";
import { DatabasePool } from "../infrastructure/database-pool";

export type Application = Readonly<{
  enrollmentController: EnrollmentHttpController;
  close(): Promise<void>;
}>;

export async function buildApplication(
  config: AppConfig,
): Promise<Application> {
  const database = await DatabasePool.connect(config.databaseUrl);

  try {
    const courseReader = new SqlCourseReader(database);
    const enrollmentWriter = new SqlEnrollmentWriter(database);
    const clock = new SystemClock();

    const registerEnrollment = new RegisterEnrollment(
      courseReader,
      enrollmentWriter,
      clock,
    );
    const enrollmentController = new EnrollmentHttpController(
      registerEnrollment,
    );

    return {
      enrollmentController,
      close: () => database.close(),
    };
  } catch (error) {
    await database.close();
    throw error;
  }
}
~~~

Đây là code minh họa, giả định `DatabasePool.connect` và các adapter có hợp đồng tương ứng. Điểm quan trọng là **tất cả concrete implementation được tạo tại outer layer**, sau đó truyền vào use case qua constructor.

### 8.1. Entry point khởi động ứng dụng

File minh họa `src/main.ts`:

~~~ts
import { loadConfig } from "./bootstrap/config";
import { buildApplication } from "./bootstrap/build-application";
import { startHttpServer } from "./adapters/http/server";

async function main(): Promise<void> {
  const config = loadConfig(process.env);
  const app = await buildApplication(config);
  let server: Awaited<ReturnType<typeof startHttpServer>>;
  try {
    server = await startHttpServer({
      port: config.port,
      enrollmentController: app.enrollmentController,
    });
  } catch (error) {
    // Nếu HTTP server không khởi động, không để pool bị mở.
    await app.close();
    throw error;
  }

  let shuttingDown = false;
  const shutdown = async () => {
    if (shuttingDown) return;
    shuttingDown = true;
    try {
      await server.close();
    } finally {
      await app.close();
    }
  };

  process.once("SIGTERM", () => void shutdown());
  process.once("SIGINT", () => void shutdown());
}

main().catch(error => {
  // Logger bootstrap tối thiểu; không log secret hoặc credential.
  console.error("APPLICATION_START_FAILED", error);
  process.exitCode = 1;
});
~~~

`main.ts` là entry point của process HTTP và cũng là một composition root. Nó đọc cấu hình, tạo ứng dụng, mở server và đóng tài nguyên khi shutdown. Một ứng dụng có thể tách `buildApplication` thành module wiring nhỏ hơn để dễ đọc; nhưng vẫn cần một nơi chịu trách nhiệm cuối cùng cho toàn bộ graph.

### 8.2. Cấu hình được parse một lần tại bootstrap

File minh họa `src/bootstrap/config.ts`:

~~~ts
export type AppConfig = Readonly<{
  port: number;
  databaseUrl: string;
}>;

export function loadConfig(
  env: Record<string, string | undefined>,
): AppConfig {
  const rawPort = env.PORT ?? "3000";
  const port = Number(rawPort);
  const databaseUrl = env.DATABASE_URL?.trim();

  if (!Number.isInteger(port) || port < 1 || port > 65535) {
    throw new Error("INVALID_PORT_CONFIGURATION");
  }
  if (!databaseUrl) {
    throw new Error("DATABASE_URL_REQUIRED");
  }

  return Object.freeze({ port, databaseUrl });
}
~~~

Sau bước này, các thành phần nhận `AppConfig` hoặc giá trị cấu hình cần thiết qua constructor. Chúng không tự đọc `process.env`. Secret nên lấy từ secret manager/runtime environment phù hợp và không được ghi vào log.

## 9. Object graph: tạo đúng dependency và kiểm soát vòng đời

Object graph là đồ thị các instance và quan hệ dependency của ứng dụng. Ví dụ:

~~~mermaid
flowchart TD
  Main["main.ts"]
  Main --> Config["AppConfig"]
  Main --> Builder["buildApplication()"]
  Builder --> DB["DatabasePool"]
  Builder --> CourseRepo["SqlCourseReader"]
  Builder --> EnrollRepo["SqlEnrollmentWriter"]
  Builder --> Clock["SystemClock"]
  CourseRepo --> DB
  EnrollRepo --> DB
  Builder --> UseCase["RegisterEnrollment"]
  UseCase --> CourseRepo
  UseCase --> EnrollRepo
  UseCase --> Clock
  Builder --> Controller["EnrollmentHttpController"]
  Controller --> UseCase
~~~

Graph được tạo một lần theo lifecycle của process (trừ các dependency có scope khác). Việc đọc sơ đồ giúp trả lời:

- Ai tạo database pool?
- Repository nào dùng pool nào?
- Use case nào nhận clock nào?
- Controller nào gọi use case nào?
- Khi shutdown, ai đóng pool?

### 9.1. Singleton, request-scoped và transient

| Scope | Vòng đời | Ví dụ thường gặp | Rủi ro cần tránh |
| --- | --- | --- | --- |
| **Singleton / application-scoped** | Một instance trong process hoặc app container | Database pool, HTTP client, cấu hình bất biến, stateless service | Mutable request data, user/tenant hiện tại bị chia sẻ giữa request |
| **Request-scoped** | Một instance cho một request/message | Request context, correlation ID, transaction-scoped repository | Tạo quá nhiều object; giữ context sau khi request kết thúc |
| **Transient** | Tạo mới mỗi lần resolve hoặc mỗi lần tạo consumer | Mapper nhẹ, builder, object không giữ state | Tạo connection/client nặng liên tục |

Không có quy tắc mọi repository phải singleton hoặc mọi use case phải transient. Hãy chọn theo state và tài nguyên:

- Connection pool thường sống theo process; repository stateless có thể chia sẻ pool.
- Transaction context phải gắn với một transaction cụ thể, không dùng singleton mutable.
- `SystemClock` stateless có thể dùng chung.
- Presenter giữ response hiện tại phải có scope riêng cho request hoặc không giữ state.

**Singleton không đồng nghĩa thread-safe hoặc an toàn cho mọi request.** Một service có trường `currentLearnerId` và được dùng chung có thể làm lẫn dữ liệu giữa người dùng.

### 9.2. Quản lý tài nguyên và shutdown

Composition root thường là nơi biết ai sở hữu tài nguyên cần đóng:

- Database pool: đóng khi process shutdown.
- HTTP server: ngừng nhận request mới và chờ request đang chạy theo grace period.
- Message consumer: dừng nhận message, hoàn tất/ack theo chính sách rồi đóng connection.
- Background worker: dừng poll, hoàn tất công việc hoặc để message được retry.

Nếu khởi tạo một adapter thất bại giữa chừng, composition root cần đóng các tài nguyên đã mở trước đó. Đây là lý do factory có thể là `async` và cần cleanup khi tạo graph không thành công.

## 10. Nhiều entry point có thể dùng chung core

Một hệ thống thường có HTTP server, CLI và worker. Mỗi process có thể có **composition root riêng**, nhưng lắp cùng use case/port với adapter phù hợp.

~~~mermaid
flowchart TB
  Core["Application + Domain"]
  HttpRoot["HTTP composition root"]
  CliRoot["CLI composition root"]
  WorkerRoot["Worker composition root"]
  HttpRoot --> Core
  CliRoot --> Core
  WorkerRoot --> Core
  HttpRoot --> HttpAdapters["HTTP controller + SQL adapters"]
  CliRoot --> CliAdapters["CLI parser + SQL adapters"]
  WorkerRoot --> WorkerAdapters["Message consumer + SQL adapters"]
~~~

Ví dụ:

- HTTP controller lấy `learnerId` từ principal xác thực.
- CLI adapter lấy actor từ phiên đăng nhập/quyền của command line.
- Message consumer lấy actor hoặc service identity từ message đã xác minh.

Cả ba tạo cùng `RegisterCommand` và gọi cùng use case. **Không copy quy tắc nghiệp vụ vào từng composition root**; khác biệt chỉ ở cách chuyển input/output và implementation.

## 11. Dùng DI container khi graph lớn, nhưng giữ nó ở ngoài

Một ứng dụng lớn có thể có hàng trăm service. Viết `new` thủ công ở một file có thể trở nên dài. DI container giúp đăng ký và quản lý object graph:

~~~ts
// Pseudocode tại bootstrap; tên API tùy thư viện DI.
container.register("CourseReader", {
  useFactory: () => new SqlCourseReader(database),
});
container.register("EnrollmentWriter", {
  useFactory: () => new SqlEnrollmentWriter(database),
});
container.register("Clock", { useClass: SystemClock });
container.register("RegisterEnrollment", {
  useFactory: c => new RegisterEnrollment(
    c.resolve("CourseReader"),
    c.resolve("EnrollmentWriter"),
    c.resolve("Clock"),
  ),
});

// Resolve ở composition root, không trong use case.
const useCase = container.resolve<RegisterEnrollment>("RegisterEnrollment");
~~~

Đoạn trên chỉ minh họa; API và cách khai báo token khác nhau giữa các thư viện. Quy tắc kiến trúc:

1. Chỉ outer layer import container.
2. Use case không nhận container trong constructor.
3. Không gọi `container.resolve` trong method nghiệp vụ.
4. Không đăng ký domain entity như một service toàn cục nếu chúng là object theo từng operation.
5. Bật kiểm tra graph khi startup để phát hiện thiếu binding hoặc dependency cycle sớm.

### 11.1. Interface TypeScript không tồn tại ở runtime

TypeScript interface bị xóa khi compile. Vì vậy một DI container dựa trên runtime token không thể luôn dùng `CourseReader` như một token JavaScript. Có thể dùng symbol/string token tại **composition module**, hoặc factory thuần có constructor injection. Token kỹ thuật không được rò vào core.

~~~ts
// Token chỉ tồn tại ở outer layer.
export const TOKENS = {
  CourseReader: Symbol("CourseReader"),
  EnrollmentWriter: Symbol("EnrollmentWriter"),
  Clock: Symbol("Clock"),
} as const;
~~~

Không biến token registry thành global service locator cho business code. Nếu constructor cần `CourseReader`, hãy truyền implementation của nó.

## 12. Kiểm thử: core không cần biết composition root production

### 12.1. Test use case với fake dependencies

File minh họa `test/register-enrollment.test.ts` dùng Vitest:

~~~ts
import { describe, expect, it, vi } from "vitest";
import {
  RegisterEnrollment,
  type CourseReader,
  type EnrollmentWriter,
  type Clock,
} from "../src/core/application/register-enrollment";

const publishedCourse = {
  id: "CLEAN-101",
  status: "published" as const,
  title: "Clean Architecture",
};

describe("RegisterEnrollment", () => {
  it("đăng ký qua các dependency được inject", async () => {
    const courses: CourseReader = {
      async findById(id) {
        return id === publishedCourse.id ? publishedCourse : null;
      },
    };
    const create = vi.fn(async () => "created" as const);
    const enrollments: EnrollmentWriter = { create };
    const clock: Clock = {
      todayIso: () => "2026-12-10",
    };

    const useCase = new RegisterEnrollment(courses, enrollments, clock);
    const result = await useCase.execute({
      courseId: "CLEAN-101",
      learnerId: "learner-7",
      enrolledOn: null,
    });

    expect(result).toEqual({ kind: "registered" });
    expect(create).toHaveBeenCalledWith({
      courseId: "CLEAN-101",
      learnerId: "learner-7",
      enrolledOn: "2026-12-10",
    });
  });

  it("không ghi danh khóa học chưa mở", async () => {
    const create = vi.fn(async () => "created" as const);
    const useCase = new RegisterEnrollment(
      {
        async findById() {
          return {
            id: "CLEAN-101",
            status: "draft",
            title: "Draft course",
          };
        },
      },
      { create },
      { todayIso: () => "2026-12-10" },
    );

    const result = await useCase.execute({
      courseId: "CLEAN-101",
      learnerId: "learner-7",
      enrolledOn: null,
    });

    expect(result).toEqual({ kind: "course_not_open" });
    expect(create).not.toHaveBeenCalled();
  });
});
~~~

Test truyền fake trực tiếp vào constructor; không cần global registry, container hoặc SQL. Đây là lợi ích chính của explicit dependency.

### 12.2. Test composition root ở mức integration

Composition root vẫn cần test phù hợp:

- Với test config và database test, `buildApplication` tạo được graph.
- Controller được nối đúng use case.
- Repository adapters dùng cùng database pool/transaction context theo thiết kế.
- Startup fail khi thiếu cấu hình bắt buộc.
- Nếu adapter thứ hai khởi tạo thất bại, adapter/tài nguyên đã tạo trước đó được đóng.
- Shutdown đóng server, pool và worker theo thứ tự an toàn.

Không cần test từng lệnh `new` bằng mock. Nên kiểm tra **hành vi wiring có ý nghĩa**, ví dụ một request qua controller đi tới test database và trả kết quả đúng.

### 12.3. Test không nên phụ thuộc global state

~~~ts
// Không nên: test cần reset registry toàn cục.
beforeEach(() => {
  GlobalServices.reset();
  GlobalServices.register("Clock", new FixedClock("2026-12-10"));
});
~~~

Nếu mỗi test tạo use case với fake riêng, test có thể chạy song song mà không tranh chấp trạng thái registry. Khi cần test composition root, tạo graph mới bằng factory với config và adapter test.

## 13. Những dấu hiệu kiến trúc cần refactor

| Dấu hiệu | Vấn đề | Cách xử lý |
| --- | --- | --- |
| Use case gọi `container.resolve(...)` | Service Locator, dependency ẩn | Constructor injection, resolve tại root |
| Entity/use case import `PrismaClient` hoặc `HttpClient` | Core phụ thuộc hạ tầng | Định nghĩa port trong core, adapter implements |
| Mọi module đọc `globalThis.services` | Global mutable dependency registry | Factory/constructor injection và scope rõ |
| Mỗi method tự `new Repository()` | Tạo dependency rải rác, lifecycle khó quản lý | Tạo một lần tại composition root hoặc factory outer layer |
| Connection pool tạo trong controller | Resource lifetime gắn với request ngoài ý muốn | Process-scoped pool được root sở hữu |
| Singleton giữ `currentUser` hoặc `currentResponse` | Request data có thể rò giữa người dùng | Request-scoped object hoặc truyền context qua tham số |
| Composition root chứa business rules | Wiring và chính sách bị trộn | Chuyển quyết định vào use case/domain |
| Dependency cycle giữa service | Object graph khó khởi tạo, coupling vòng | Tách port, tách use case hoặc event/mediator có chủ đích |
| Test phải mock module global trước import | Core phụ thuộc state lúc load module | Inject dependency qua constructor/factory |
| Nhiều nơi tự đọc `process.env` | Config phân tán, lỗi xuất hiện muộn | Parse và validate một lần tại bootstrap |

## 14. Quy trình thiết kế Composition Root

Khi thêm một ứng dụng/entry point mới, hãy thực hiện:

1. **Liệt kê use case được expose** qua HTTP, CLI hoặc worker.
2. **Đọc constructor của từng use case** để biết các port cần được cung cấp.
3. **Chọn concrete adapter** phù hợp với môi trường: SQL, in-memory, remote client, clock, logger.
4. **Xác định lifecycle**: process singleton, request scoped hay transient; ai sở hữu và ai đóng tài nguyên?
5. **Parse/validate config tại startup** và tạo config object bất biến.
6. **Tạo object graph theo thứ tự dependency**, truyền adapter vào constructor/factory.
7. **Tạo inbound adapter** và route/handler gọi đúng input port.
8. **Kiểm tra graph**: không thiếu binding, không cycle, không có concrete infrastructure import trong core.
9. **Đăng ký shutdown/cleanup** cho pool, server, consumer và worker.
10. **Kiểm thử wiring** bằng integration test và test use case độc lập bằng fake.

### Checklist review

- Có một entry point rõ ràng chịu trách nhiệm lắp graph?
- Use case khai báo dependency qua constructor hoặc tham số rõ ràng?
- Core có gọi service locator, đọc global hoặc tự tạo adapter cụ thể không?
- Composition root có chứa logic nghiệp vụ không?
- Các implementation có được inject đúng port?
- Config được parse một lần và lỗi cấu hình xuất hiện lúc startup?
- Scope của connection pool, request context và mutable service có phù hợp?
- Có cleanup khi startup thất bại và khi shutdown?
- HTTP, CLI và worker có thể dùng cùng use case mà không copy policy?
- Test use case có thể chạy bằng fake mà không reset global state?

## 15. Câu hỏi vận dụng

1. Một use case gọi `container.resolve("PaymentGateway")` bên trong `execute()`. Vì sao đây là Service Locator và chuyển đổi sang constructor injection như thế nào?
2. Một ứng dụng có database pool singleton. Điều đó có tự động sai vì singleton không? Cần điều kiện gì để dùng an toàn?
3. Một repository có trường mutable `currentTenantId` và được chia sẻ cho mọi request. Có rủi ro gì? Nên truyền tenant context ở đâu?
4. Vì sao `process.env.DATABASE_URL` nên được đọc/validate tại bootstrap thay vì bên trong repository và use case?
5. Ứng dụng có HTTP API và background worker. Có cần tạo hai bản use case khác nhau không? Thành phần nào có thể khác?
6. Nếu composition root khởi tạo database pool thành công nhưng message consumer khởi tạo thất bại, tài nguyên nào cần được giải phóng?
7. Khi dùng DI container, interface TypeScript có thể dùng trực tiếp làm runtime token không? Vì sao?

**Gợi ý:** (1) dependency bị ẩn và consumer tự tra cứu; truyền port qua constructor; (2) pool thường phù hợp process scope nếu client quản lý concurrency và lifecycle; (3) tenant có thể rò giữa request, truyền qua command/context và giữ repository stateless; (4) fail fast và tránh core phụ thuộc process; (5) dùng chung use case, khác inbound adapter và composition root; (6) đóng mọi tài nguyên đã mở; (7) interface bị xóa khi compile, dùng token ở outer layer hoặc factory tường minh.

## 16. Kết luận

**Composition Root là nơi tập trung việc tạo và nối dependency**, thường ở entry point của HTTP server, CLI hoặc worker. Nó được phép biết concrete adapters, cấu hình và lifecycle; entity/use case chỉ biết port và nhận implementation qua constructor. Cách tổ chức này giữ Dependency Rule, giúp thay database/framework và kiểm thử core bằng fake.

Service Locator, global mutable state và việc tự tạo adapter rải rác trong lõi làm dependency trở nên ẩn, lifecycle khó quản lý và test dễ phụ thuộc lẫn nhau. Một DI container vẫn có thể hữu ích khi graph lớn, miễn chỉ được sử dụng ở outer layer. Hãy xác định scope của từng object, validate cấu hình tại startup, giải phóng tài nguyên khi shutdown và kiểm thử wiring ở integration boundary. Khi đó ứng dụng có một graph rõ ràng, còn chính sách nghiệp vụ vẫn độc lập với cách hệ thống được khởi tạo.
