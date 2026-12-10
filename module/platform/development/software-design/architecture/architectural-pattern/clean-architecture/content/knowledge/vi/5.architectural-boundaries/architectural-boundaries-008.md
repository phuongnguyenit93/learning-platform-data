# Cân bằng mức cô lập, số lớp trung gian và chi phí chuyển đổi dữ liệu

## 1. Mục tiêu: đặt ranh giới đủ mạnh nhưng không tạo thêm công việc vô ích

Trong **Clean Architecture**, việc tách entity, use case, boundary, adapter và composition root nhằm giữ **chính sách nghiệp vụ** độc lập với HTTP, database và framework. **Dependency Rule** yêu cầu mã nguồn ở lớp bên trong không phụ thuộc vào các chi tiết ở lớp bên ngoài. Tuy nhiên, mỗi khi thêm interface, DTO, mapper, package hoặc lớp điều phối, hệ thống lại có thêm mã phải đọc, kiểm thử và bảo trì.

Bài này nằm trong chương **Ranh giới kiến trúc**, thuộc module **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE**. Mục tiêu của module là áp dụng Clean Architecture để phân tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework theo Dependency Rule; thực hành thiết kế entity, use case, boundary, adapter, composition root và kiểm thử phụ thuộc để tái cấu trúc hệ thống dễ thay đổi.

Câu hỏi thực hành của bài học là:

> **Ở đâu cần một ranh giới để cô lập nguyên nhân thay đổi, và ở đâu việc thêm một lớp trung gian chỉ làm tăng chi phí mà không tạo ra giá trị tương xứng?**

Sau bài này, người học có thể:

- Phân biệt **cô lập phụ thuộc**, **số lớp trung gian** và **chi phí chuyển đổi dữ liệu**.
- Chỉ ra những ranh giới có giá trị khi API, ORM hoặc quy tắc nghiệp vụ thay đổi.
- Thiết kế một luồng dùng **port**, adapter và composition root nhưng không nhân bản DTO một cách máy móc.
- Ước lượng chi phí đổi công nghệ và chi phí bảo trì để quyết định tách hay gộp.
- Kiểm thử ranh giới theo đúng trách nhiệm, đồng thời nhận diện trường hợp cần đo hiệu năng trước khi tối ưu.

**Không có công thức “càng nhiều lớp càng clean”.** Một thiết kế tốt giúp thay đổi đúng phần cần thay, giữ các bất biến nghiệp vụ và giải thích được vì sao từng lớp tồn tại.

## 2. Ba đại lượng cần cân bằng

### 2.1. Mức cô lập (isolation)

**Cô lập** là khả năng giữ một loại thay đổi không lan sang các phần không liên quan. Ví dụ:

- Đổi cú pháp JSON công khai từ `course_id` sang `courseCode` không buộc entity đổi tên thuộc tính.
- Thay PostgreSQL bằng adapter lưu trữ khác không buộc use case viết lại luật đăng ký.
- Chuyển HTTP controller sang message consumer không buộc use case nhận object `Request`.
- Thay thư viện HTTP client không ảnh hưởng đến domain.

Cô lập **không đồng nghĩa với hoàn toàn độc lập trước mọi thay đổi**. Nếu nghiệp vụ thay từ “được đăng ký khóa học đang mở” thành “chỉ được đăng ký khi còn chỗ”, use case và port có thể phải thay vì **chính sách thực sự đã đổi**.

Cũng cần phân biệt **cô lập ở mức mã nguồn** với **cô lập vận hành**. Một adapter cùng process vẫn bảo vệ Dependency Rule; tách thành microservice sẽ thêm network, timeout, serialization và cơ chế nhất quán. Không nên tách deployable chỉ để đạt mục tiêu cô lập import.

### 2.2. Số lớp trung gian (indirection)

Một lớp trung gian thường mang một hoặc nhiều nhiệm vụ:

- **Port/interface:** mô tả khả năng phía trong cần mà không gắn với implementation.
- **Controller/parser:** biến dữ liệu giao thức thành command.
- **Presenter:** biến result thành dạng trình bày của giao diện.
- **Mapper:** chuyển đổi giữa các kiểu dữ liệu có hợp đồng hoặc vòng đời khác nhau.
- **Adapter:** hiện thực port với ORM, SQL, HTTP client, queue, file system.
- **Application service/use case:** điều phối các bước nghiệp vụ.
- **Composition root:** chọn implementation và lắp ráp dependency.

Không phải mọi lớp đều cần thêm một interface “đi kèm”. Một class mapper thuần, một presenter chỉ vài dòng hoặc một entity đơn giản không tự động cần `IMapper`, `IPresenter` hay `IEntityFactory`. **Interface có ích khi nó bảo vệ hợp đồng mà phía tiêu thụ cần, chứ không phải để nhân đôi tên class.**

Chi phí của indirection gồm số tệp, số biểu tượng phải tìm kiếm, chiều sâu stack trace, thời gian định vị lỗi, các lớp pass-through, số unit test/contract test và chi phí thay đổi đồng loạt.

### 2.3. Chi phí chuyển đổi dữ liệu (mapping)

**Mapping** là chuyển dữ liệu từ hợp đồng của một phía sang hợp đồng phía khác: JSON request → command, command → domain value object, entity → SQL row, result → response.

Chi phí không chỉ là CPU:

| Loại chi phí | Ví dụ | Dấu hiệu cần quan sát |
| --- | --- | --- |
| **Viết và bảo trì mã** | Thêm một trường phải cập nhật nhiều DTO và mapper | Nhiều file sửa cùng lúc dù ý nghĩa dữ liệu không đổi |
| **Nhận thức** | Đọc `EnrollmentDto → EnrollmentCommand → EnrollmentModel → EnrollmentRecord` | Người mới khó xác định “nguồn sự thật” |
| **Rủi ro lỗi chuyển đổi** | Quên ánh xạ timezone, đơn vị tiền, nullable hoặc enum | Sai lệch dữ liệu giữa response, domain và DB |
| **Thời gian chạy** | Copy object, allocate bộ nhớ, serialize/deserialize | Profiling cho thấy mapping chiếm thời gian đáng kể |
| **Bộ nhớ** | Đọc 100.000 rows rồi tạo thêm nhiều mảng cùng kích thước | Heap tăng, GC nhiều, áp lực bộ nhớ |
| **Kiểm thử** | Mapper phải kiểm tra contract, migration | Nhiều test lặp cùng giá trị mà không bảo vệ khác biệt thực |
| **Vận hành** | Chuyển dữ liệu qua RPC khi tách service | Độ trễ mạng, retry, version, timeout và giám sát |

Mapping có thể là **đầu tư hợp lý** nếu nó cắt một đường phụ thuộc nguy hiểm. Vấn đề là lợi ích cô lập có tương xứng với chi phí hay không.

## 3. Đặt ranh giới theo *nguyên nhân thay đổi*

Hãy dùng câu hỏi: **Ai có quyền thay đổi hợp đồng này, và thay đổi đó nên ảnh hưởng tới đâu?**

| Biên cần xem xét | Phía nào có thể đổi? | Ví dụ thay đổi | Hàng rào có ích |
| --- | --- | --- | --- |
| API công khai ↔ application | Client/API team | JSON key, lỗi HTTP, version API | Request parser và response presenter |
| Application ↔ domain | Chính sách ứng dụng/domain | Cách đăng ký, luật hợp lệ, ngữ nghĩa trạng thái | Command/result rõ nghĩa, entity/value object |
| Application ↔ persistence | DB/infra team | ORM, SQL schema, storage engine | Repository **port** + adapter/mapper |
| Application ↔ hệ thống ngoài | Nhà cung cấp/dịch vụ tích hợp | API fields, endpoint, status code | Output port + ACL/adapter chống rò DTO ngoài |
| Composition root ↔ các implementation | Nhóm triển khai/cấu hình | Chọn adapter, connection pool, môi trường test | Wiring ở ngoài cùng |
| Process ↔ process | Nhóm vận hành hoặc kiến trúc phân tán | Giao thức, schema event, retry | Network contract + adapter + chính sách lỗi |

Những phần **có lý do thay đổi khác nhau** xứng đáng có ranh giới. Những lớp chỉ chuyển tiếp dữ liệu y hệt nhau, cùng thay đổi do một nguyên nhân và luôn phát hành cùng nhau có thể chưa cần tách nhiều lớp.

### 3.1. Ranh giới mã nguồn khác ranh giới mạng

```mermaid
flowchart TB
  subgraph App["Một backend process"]
    HTTP["HTTP adapter"]
    UC["EnrollCourse use case"]
    Domain["Enrollment entity"]
    Repo["EnrollmentRepository port"]
    Sql["SQL adapter"]
    HTTP -->|"runtime call"| UC
    UC -->|"tạo"| Domain
    UC -->|"gọi qua port"| Repo
    Repo -.->|"implementation được inject"| Sql
  end
  Sql --> DB[("PostgreSQL process")]
```

Sơ đồ này thể hiện **luồng chạy và các vai trò**, không phải đồ thị import. Ở mã nguồn:

```mermaid
flowchart LR
  Domain["Domain"]
  Application["Application: use case + ports"]
  HTTP["Inbound HTTP adapter"]
  Sql["Outbound SQL adapter"]
  Root["Composition root"]

  Application --> Domain
  HTTP --> Application
  Sql --> Application
  Sql --> Domain
  Root --> HTTP
  Root --> Application
  Root --> Sql
```

Ở sơ đồ thứ hai, mũi tên là **phụ thuộc mã nguồn**. Không có cạnh từ `Application` sang `Sql`. Việc runtime gọi SQL adapter **không làm vi phạm Dependency Rule**, vì use case chỉ phụ thuộc vào abstraction do application sở hữu.

## 4. Tình huống xuyên suốt: đăng ký một khóa học

Ta xây chức năng `POST /enrollments` cho nền tảng học tập:

1. Học viên đã xác thực gửi mã khóa học.
2. Hệ thống kiểm tra khóa học có mở đăng ký hay không qua danh mục.
3. Hệ thống tạo enrollment có trạng thái `ACTIVE`.
4. Nếu học viên đã đăng ký khóa đó, kết quả là `already_exists`, tránh tạo bản ghi trùng.
5. HTTP adapter trả JSON cho client.

Ví dụ request:

```http
POST /enrollments
Authorization: Bearer <token>
Content-Type: application/json

{
  "course_id": "clean-architecture-101"
}
```

Ví dụ response thành công khi tạo mới:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "course_id": "clean-architecture-101",
  "status": "ACTIVE",
  "outcome": "created"
}
```

Hệ thống lấy `learnerId` từ **principal đã xác thực**, không tin một mã học viên do client tùy ý gửi. Đây là yêu cầu về tính đúng đắn ở ranh giới đầu vào.

Để tập trung vào trade-off kiến trúc, ví dụ giả định chưa quản lý học phí, giới hạn chỗ hoặc thanh toán. Khi bổ sung những chính sách đó, phải đánh giá lại workflow, tính nhất quán và các port, chứ không chỉ thêm mapper.

## 5. Hai kiểu tổ chức cùng một use case

### 5.1. Phương án gọn: ít object, vẫn bảo vệ luật nghiệp vụ

Với một ứng dụng rất nhỏ, có thể dùng:

```text
src/
  domain/Enrollment.ts
  application/EnrollCourse.ts
  infrastructure/SqlEnrollmentRepository.ts
  http/enrollRoute.ts
  bootstrap/main.ts
```

Đường đi:

```text
HTTP JSON
  → parse/validate trong controller
  → EnrollCourse.execute({ learnerId, courseId })
  → Enrollment entity
  → EnrollmentRepository port
  → SQL adapter
  → kết quả use case
  → HTTP response
```

Ở đây `execute()` nhận một command kiểu object đơn giản. Không nhất thiết tạo riêng các class `HttpEnrollmentRequestMapper`, `EnrollmentCommandMapper`, `EnrollmentDtoAssembler` nếu chức năng chỉ có vài trường và mapping dễ thấy trong controller/adapter.

**Ít tệp không có nghĩa là bỏ ranh giới.** Vẫn phải bảo đảm entity/use case không nhập trực tiếp ORM hoặc HTTP object. Trách nhiệm chuyển đổi có thể nằm trong những adapter nhỏ, dễ đọc.

### 5.2. Phương án cô lập rõ: port và DTO ở nơi thực sự cần

Khi API có nhiều phiên bản, đồng thời có HTTP và message consumer, hoặc schema SQL thay đổi độc lập, việc đặt tên và kiểm thử contract rõ ràng có giá trị hơn.

```text
domain/
  Enrollment.ts
application/
  EnrollCourse.ts
  ports.ts
adapters/
  http/EnrollCourseController.ts
  http/EnrollmentPresenter.ts
  catalog/CatalogHttpAdapter.ts
  persistence/SqlEnrollmentRepository.ts
bootstrap/
  main.ts
```

Sơ đồ trách nhiệm:

| Thành phần | Nhận | Trả/ghi | Lý do tồn tại |
| --- | --- | --- | --- |
| HTTP controller | HTTP request/body, principal xác thực | `EnrollCommand` | Cô lập giao thức, xác thực shape |
| Use case | `EnrollCommand`, port | `EnrollResult` | Điều phối chính sách ứng dụng |
| Entity | Mã học viên, mã khóa học | `Enrollment` hợp lệ | Bảo vệ bất biến nghiệp vụ |
| Catalog port | Mã khóa học | Có mở đăng ký hay không | Tách application khỏi SDK/API ngoài |
| Catalog HTTP adapter | Port call | HTTP DTO → kết quả port | Cô lập schema bên thứ ba |
| Repository port | `Enrollment` | `created/already_exists` | Hợp đồng lưu dữ liệu có ngữ nghĩa |
| SQL adapter | Entity | SQL row/database | Cô lập driver, schema, atomic insert |
| Presenter | `EnrollResult` | Status + response JSON | Cô lập format API công khai |

**Hai phương án có thể cùng tuân thủ Clean Architecture.** Mức tách bổ sung ở phương án thứ hai chỉ có lợi khi có lý do thay đổi, yêu cầu dùng lại hoặc nhu cầu kiểm tra hợp đồng tương ứng.

## 6. Domain và application: nơi cần cô lập ngữ nghĩa

### 6.1. Entity không mang dữ liệu giao thức

```ts
// domain/Enrollment.ts
export class EnrollmentRuleViolation extends Error {}

export class Enrollment {
  private constructor(
    readonly learnerId: string,
    readonly courseId: string,
    readonly status: "ACTIVE"
  ) {}

  static create(learnerId: string, courseId: string): Enrollment {
    const normalizedLearnerId = learnerId.trim();
    const normalizedCourseId = courseId.trim();

    if (!normalizedLearnerId || !normalizedCourseId) {
      throw new EnrollmentRuleViolation("MISSING_ENROLLMENT_ID");
    }

    return new Enrollment(normalizedLearnerId, normalizedCourseId, "ACTIVE");
  }
}
```

Entity bảo vệ bất biến: không thể tạo enrollment với mã học viên hoặc khóa học rỗng. Nó không biết `course_id` trong JSON, database column `course_id`, mã HTTP 201, SQL driver hoặc DI framework.

Trong TypeScript, `readonly` hạn chế gán thuộc tính ở mức kiểm tra kiểu, **không thay thế mọi biện pháp bất biến runtime**. Với value object dạng object phức tạp, cần cân nhắc tạo bản sao và giới hạn khả năng sửa cấu trúc lồng nhau.

### 6.2. Port định nghĩa hành vi theo nhu cầu use case

```ts
// application/ports.ts
import type { Enrollment } from "../domain/Enrollment";

export interface CourseCatalog {
  // false nghĩa là không thể đăng ký; lỗi mạng phải được báo riêng
  isEnrollmentOpen(courseId: string): Promise<boolean>;
}

export type InsertOutcome = "created" | "already_exists";

export interface EnrollmentRepository {
  insertIfAbsent(enrollment: Enrollment): Promise<InsertOutcome>;
}
```

Port trả dữ liệu **đủ để use case ra quyết định**. Nó không trả `AxiosResponse`, `PrismaEnrollmentRow` hay `SqlResult`.

`insertIfAbsent` có ngữ nghĩa rõ hơn cặp `exists()` + `save()`. Hai request đồng thời có thể cùng quan sát `exists=false` rồi cùng insert; adapter cần bảo đảm không trùng bằng thao tác ghi nguyên tử và ràng buộc unique. **Đơn giản hóa API của port không được đánh đổi tính đúng đắn của nghiệp vụ.**

### 6.3. Use case không làm nhiệm vụ chuyển đổi HTTP/SQL

```ts
// application/EnrollCourse.ts
import { Enrollment } from "../domain/Enrollment";
import type { CourseCatalog, EnrollmentRepository, InsertOutcome } from "./ports";

export type EnrollCommand = Readonly<{
  learnerId: string;
  courseId: string;
}>;

export type EnrollResult = Readonly<{
  courseId: string;
  status: "ACTIVE";
  outcome: InsertOutcome;
}>;

export class CourseClosed extends Error {
  constructor() {
    super("COURSE_CLOSED");
  }
}

export interface EnrollCourseInput {
  execute(command: EnrollCommand): Promise<EnrollResult>;
}

export class EnrollCourse implements EnrollCourseInput {
  constructor(
    private readonly catalog: CourseCatalog,
    private readonly enrollments: EnrollmentRepository
  ) {}

  async execute(command: EnrollCommand): Promise<EnrollResult> {
    const enrollment = Enrollment.create(command.learnerId, command.courseId);

    if (!(await this.catalog.isEnrollmentOpen(enrollment.courseId))) {
      throw new CourseClosed();
    }

    const outcome = await this.enrollments.insertIfAbsent(enrollment);
    return {
      courseId: enrollment.courseId,
      status: enrollment.status,
      outcome
    };
  }
}
```

Use case biết phải **kiểm tra khóa học trước khi ghi enrollment** nhưng không biết tra cứu dùng HTTP, cache hay cơ sở dữ liệu. Nó cũng không biết lưu dùng `INSERT` hay API từ xa. Các chi tiết đó nằm phía sau hai port.

Có một **lựa chọn nghiệp vụ quan trọng**: ví dụ kiểm tra trạng thái mở đăng ký trước cả khi repository nhận diện yêu cầu trùng. Vì vậy, một lần gọi lại cho enrollment đã có có thể bị từ chối nếu khóa học đã đóng. Nếu sản phẩm yêu cầu idempotent replay luôn trả kết quả cũ, use case/port cần được thiết kế lại cho quy tắc đó. Không thể chỉ sửa response mapper.

Các đoạn mã trong bài là **mã minh họa theo từng thành phần**; nơi cần import, validate và cấu hình framework ngoài phạm vi được ghi chú rõ.

## 7. Chuyển đổi dữ liệu ở những biên có ý nghĩa

### 7.1. JSON → command: tên field và nguồn dữ liệu khác nhau

```ts
// adapters/http/enrollController.ts
// HttpRequest/HttpResponse/parseJsonEnrollmentRequest:
// các kiểu và helper thuộc HTTP adapter.
import type { EnrollCourseInput } from "../../application/EnrollCourse";

export function makeEnrollmentHandler(useCase: EnrollCourseInput) {
  return async (req: HttpRequest, res: HttpResponse) => {
    try {
      const body = parseJsonEnrollmentRequest(req.body);
      // authenticatedLearnerId: lấy từ principal đã được middleware xác thực
      const learnerId = authenticatedLearnerId(req);

      const result = await useCase.execute({
        learnerId,
        courseId: body.course_id
      });

      const statusCode = result.outcome === "created" ? 201 : 200;
      res.status(statusCode).json({
        course_id: result.courseId,
        status: result.status,
        outcome: result.outcome
      });
    } catch (error) {
      const view = mapEnrollmentError(error);
      res.status(view.statusCode).json(view.body);
    }
  };
}
```

Ở ranh giới HTTP, cần kiểm tra body là object, `course_id` là chuỗi không rỗng với độ dài hợp lý, payload không vượt giới hạn và danh tính được xác thực. `parseJsonEnrollmentRequest` là helper **phải được triển khai trong HTTP adapter**, không phải hàm có sẵn của TypeScript.

Sự chuyển đổi `course_id → courseId` chỉ một dòng nhưng có giá trị: nếu giao diện đổi sang GraphQL với tên field khác, use case vẫn nhận `courseId`.

Presenter đang nằm ngay trong handler để tránh tạo file/lớp không cần thiết. Khi có nhiều response format hoặc quy tắc trình bày phức tạp, có thể trích nó thành `EnrollmentPresenter` và kiểm thử riêng. Dù vậy, use case không nên gọi `res.status(...).json(...)`.

### 7.2. Entity → SQL row: khác biệt về schema và tính nguyên tử

```ts
// adapters/persistence/SqlEnrollmentRepository.ts
import type { Enrollment } from "../../domain/Enrollment";
import type { EnrollmentRepository, InsertOutcome } from "../../application/ports";

// DbClient mô phỏng API SQL adapter; driver cụ thể có thể khác.
type DbClient = {
  query(
    sql: string,
    parameters: readonly string[]
  ): Promise<{ rowCount: number }>;
};

export class SqlEnrollmentRepository implements EnrollmentRepository {
  constructor(private readonly db: DbClient) {}

  async insertIfAbsent(enrollment: Enrollment): Promise<InsertOutcome> {
    const result = await this.db.query(
      "INSERT INTO enrollments (learner_id, course_id, status) " +
      "VALUES ($1, $2, $3) " +
      "ON CONFLICT (learner_id, course_id) DO NOTHING",
      [enrollment.learnerId, enrollment.courseId, enrollment.status]
    );

    return result.rowCount === 1 ? "created" : "already_exists";
  }
}
```

Ví dụ sử dụng ngữ nghĩa của PostgreSQL và giả định đã tồn tại ràng buộc:

```sql
CREATE TABLE enrollments (
  learner_id TEXT NOT NULL,
  course_id TEXT NOT NULL,
  status TEXT NOT NULL,
  CONSTRAINT enrollment_unique_learner_course
    UNIQUE (learner_id, course_id)
);
```

Với truy vấn INSERT này, `rowCount = 1` nghĩa là chèn một dòng; `rowCount = 0` nghĩa là xung đột trên khóa unique và không chèn. Adapter phải **báo lỗi SQL thật** thay vì biến mọi lỗi thành `already_exists`. Trong thực tế cần kiểm tra contract của driver và loại xung đột có thể xảy ra. Không nên tin logic `SELECT rồi INSERT` là đủ chống race condition.

Ở biên này mapping là hợp lý vì:

- Entity có tên trường, cấu trúc và bất biến theo nghiệp vụ.
- Cột database có thể đổi tên hoặc chuyển lưu trữ mà không ảnh hưởng entity.
- Transaction và unique constraint là trách nhiệm tầng persistence.
- ORM entity không nên đi xuyên use case để tránh phụ thuộc framework/lazy loading.

Với mapper nhỏ, ánh xạ trực tiếp trong adapter như ví dụ là đủ. Một lớp `EnrollmentPersistenceMapper` riêng có ích hơn khi nhiều phương thức sử dụng chung phép mapping phức tạp hoặc cần xử lý version/schema migration. Việc chỉ đổi tên hai trường chưa tự tạo lý do để thêm một class.

### 7.3. API dịch vụ ngoài → port: chống rò dữ liệu nhà cung cấp

```ts
// adapters/catalog/HttpCourseCatalog.ts
import type { CourseCatalog } from "../../application/ports";

type ExternalCourseDto = {
  id: string;
  enrollment_status: "OPEN" | "CLOSED";
};

type CatalogClient = {
  getCourse(id: string): Promise<ExternalCourseDto | null>;
};

export class HttpCourseCatalog implements CourseCatalog {
  constructor(private readonly client: CatalogClient) {}

  async isEnrollmentOpen(courseId: string): Promise<boolean> {
    const course = await this.client.getCourse(courseId);
    if (course === null) return false;
    if (course.id !== courseId) throw new Error("CATALOG_ID_MISMATCH");
    return course.enrollment_status === "OPEN";
  }
}
```

Đây là adapter minh họa. Khi triển khai thật cần validate DTO từ phía ngoài và chuẩn hóa lỗi. **Timeout hoặc HTTP 503 phải là lỗi hạ tầng**, không được âm thầm trả `false` khiến người dùng nhận thông báo sai rằng khóa học đã đóng.

Mapping chặn tên trường `enrollment_status` và cách gọi mạng đi vào use case; use case chỉ nhìn thấy khả năng `isEnrollmentOpen`.

### 7.4. Composition root: điểm nối, không chứa chính sách

```ts
// bootstrap/main.ts — minh họa
const catalog: CourseCatalog = new HttpCourseCatalog(catalogClient);
const repository: EnrollmentRepository =
  new SqlEnrollmentRepository(databaseClient);

const useCase: EnrollCourseInput = new EnrollCourse(catalog, repository);

httpServer.post("/enrollments", makeEnrollmentHandler(useCase));
```

Composition root có thể biết constructor, SQL driver và HTTP framework; đó là nơi chọn implementation cho môi trường đang chạy. Bỏ `SqlEnrollmentRepository` để thay adapter khác thường chỉ làm thay đổi composition root và adapter tương ứng, **nếu contract và các bảo đảm nghiệp vụ không đổi**.

## 8. Mapping bao nhiêu lần là đủ?

### 8.1. Không mặc định “mỗi layer một DTO”

Có thể nhìn một luồng dữ liệu theo các hợp đồng:

```text
External JSON
   └─(parse + identity)→ EnrollCommand
                            └─(domain creation)→ Enrollment
                                                       └─(persistence map)→ SQL row
                                                ↳ EnrollResult
                                                      └─(present)→ External JSON
```

**Không phải tất cả mũi tên đều cần một class mapper.**

- `JSON → command` đáng chuyển đổi vì giao thức bên ngoài không phải dữ liệu tin cậy và cách đặt tên có thể thay đổi.
- `command → entity` là bước **khởi tạo thực thể có kiểm tra bất biến**, không đơn thuần copy thuộc tính.
- `entity → SQL row` đáng chuyển đổi khi persistence có schema/ORM riêng, kể cả mã mapping viết trực tiếp trong adapter.
- `result → response` đáng chuyển đổi nếu public API cần tên field, status/error format hoặc version độc lập.
- Nếu `EnrollResult` đã đúng mọi yêu cầu trình bày, presenter có thể chỉ là vài dòng trong controller.

Một số nhóm chọn **dùng chung immutable value object hoặc kiểu dữ liệu trung lập** ở hai tầng liên tiếp để giảm copy mà vẫn giữ chiều phụ thuộc đúng. Điều này hợp lý khi object thuộc về một vùng chính sách ổn định và không kéo theo dependency ra lớp ngoài.

### 8.2. Khi nào nên thêm DTO hoặc mapper riêng?

| Tình huống | Lợi ích của mapping riêng | Quyết định gợi ý |
| --- | --- | --- |
| Public API có v1/v2 với tên field, enum khác nhau | Ngăn hợp đồng public buộc domain thay đổi | Mapper/presenter cho từng API version |
| ORM model có decorator, lazy relation, transaction context | Chặn công nghệ ORM lộ vào use case | Domain ↔ persistence mapper trong adapter |
| Một endpoint CRUD nội bộ, 3 field đồng nhất, không có model ORM đi xuyên | Mapper class mới chủ yếu chuyển tiếp | Mapping ngắn trong controller/adapter |
| API ngoài do bên thứ ba quản lý | Che schema và lỗi của vendor | Anti-corruption adapter/mapper |
| Domain có value object như `Money`, `TimeWindow` | Bảo toàn đơn vị, quy tắc và bất biến | Chuyển đổi rõ ràng tại boundary |
| Batch xử lý hàng triệu records | Mapping object nhiều lần có thể tốn CPU/RAM | Đo thực tế; cân nhắc streaming, projection, batch |
| Cùng một phép mapping phức tạp lặp ở nhiều adapter | Giảm lỗi không nhất quán | Rút mapper/helper dùng chung ở **đúng lớp sở hữu** |
| Mỗi lớp cùng gọi `Object.assign` mà không thêm bất biến, ngữ nghĩa | Tạo chuỗi DTO không có giá trị rõ | Xem xét gộp hoặc xóa lớp trung gian |

**Đừng đưa mapper dành cho SQL vào domain chỉ để tái sử dụng.** Nếu logic chuyển đổi gắn với schema, vị trí tự nhiên của nó là persistence adapter. Nếu logic chuyển đổi thực sự là nghiệp vụ (chẳng hạn kiểm tra hạn mức theo đồng tiền), logic đó nên được mô hình hóa trong domain thay vì giấu ở mapper.

### 8.3. Data shape giống nhau không có nghĩa sở hữu giống nhau

Hai kiểu đều có `{ courseId: string }` nhưng mục đích khác nhau:

- HTTP request model chịu hợp đồng client, chính sách công bố và xác thực đầu vào.
- Application command diễn tả ý định nghiệp vụ và có thể thêm dữ liệu từ principal, tenant hoặc ngữ cảnh tin cậy.
- Domain entity có hành vi và bất biến.
- Persistence model phản ánh schema/vòng đời database.

Không nên dùng chung toàn bộ chỉ vì giống field hôm nay; cũng không nhất thiết sao chép thành bốn class khi chưa có khác biệt. **Hãy quyết định bằng ownership và nguyên nhân thay đổi**, không theo số trường.

## 9. Định lượng trade-off để tránh quyết định theo cảm tính

Không có công thức tối ưu cố định, nhưng có thể so sánh **chi phí vòng đời** theo một mô hình suy nghĩ:

\[
C_{\text{life}} \approx C_{\text{initial}} +
\sum_{i=1}^{n} P_i \times C_{\text{change},i}
+ C_{\text{test}} + C_{\text{runtime}} + C_{\text{operations}}
\]

Trong đó:

- `C_initial`: thời gian thiết kế/viết lớp và mapping ban đầu.
- `P_i`: xác suất gặp loại thay đổi thứ `i` trong khoảng thời gian đánh giá.
- `C_change,i`: chi phí thực hiện thay đổi thứ `i`, gồm phạm vi regression.
- `C_test`: chi phí viết/chạy/bảo trì kiểm thử và contract.
- `C_runtime`: chi phí CPU, heap, phân bổ object, serialization nếu đáng kể.
- `C_operations`: chi phí triển khai, giám sát và xử lý lỗi, nhất là khi tách process.

**Đây là mô hình định tính**, không yêu cầu gán số đo chính xác cho mọi hạng mục. Điều quan trọng là làm rõ giả định: adapter nào dễ đổi, API có bao nhiêu client, có bao nhiêu nơi sử dụng lại và lớp mới giảm phạm vi sửa tới mức nào.

### Một ví dụ tính toán *giả định* để thảo luận

Giả sử ước tính bằng **giờ công**, trong phạm vi hai năm; bỏ qua các khoản ngoài bảng để minh họa:

| Khoản mục | Cách A: ít lớp | Cách B: ranh giới và mapping rõ |
| --- | ---: | ---: |
| Chi phí xây dựng ban đầu | 8 giờ | 14 giờ |
| Một lần thay HTTP contract | 5 giờ | 2 giờ |
| Một lần thay storage adapter | 9 giờ | 3 giờ |
| Chi phí bảo trì/test phát sinh trong kỳ | 2 giờ | 4 giờ |

Nếu **chắc chắn** sẽ có đúng một thay đổi API và một thay đổi storage như giả định, tổng:

- **Cách A:** `8 + 5 + 9 + 2 = 24 giờ`.
- **Cách B:** `14 + 2 + 3 + 4 = 23 giờ`.

Chênh lệch nhỏ trong ví dụ không đủ để kết luận phương án B luôn tốt hơn. Nếu hai thay đổi không xảy ra, B tốn thêm chi phí; nếu API thay nhiều lần hoặc regression rất đắt, B có thể tiết kiệm đáng kể. **Các con số ở đây hoàn toàn minh họa, không phải benchmark hay định mức ngành.**

Quyết định thực tế còn xét rủi ro lỗi nghiệp vụ, quy mô đội ngũ, vòng đời tính năng, chi phí onboarding và khả năng kiểm thử. Đừng dùng công thức để che giấu giả định thiếu chứng cứ.

### 9.1. Hai trường hợp đối chiếu

**Trường hợp nhỏ và ổn định:** Công cụ nội bộ có một endpoint, một người bảo trì, format ít thay đổi. Giữ domain/use case độc lập HTTP/DB, dùng mapping ngay trong adapter và controller; chưa cần package mapper riêng cho từng field.

**Trường hợp nhiều kênh và vendor thay đổi:** Cùng một nghiệp vụ được gọi từ mobile API, admin CLI và queue; danh mục khóa học do đối tác quản lý, schema thay đổi theo phiên bản; database dùng ORM nhiều metadata. Port và DTO trung lập, adapter mapping cùng contract tests có giá trị lớn vì **giảm tác động lan truyền**.

Hai thiết kế đều có thể đúng, miễn là bảo vệ những ranh giới có rủi ro thật.

## 10. Chi phí hiệu năng: tối ưu bằng bằng chứng

### 10.1. Mapping object không đồng nghĩa với giao tiếp mạng

Chuyển một object nhỏ `{ course_id }` thành `{ courseId }` thường là phép gán đơn giản. Việc tách adapter **không tự tạo network call**; nếu tất cả class chạy trong một process, lời gọi qua interface vẫn là lời gọi object bình thường.

Ngược lại, tách adapter thành service khác có thể kéo theo:

- Serialization/deserialization JSON hoặc protobuf.
- Thêm RTT, TCP/TLS, connection pool và timeout.
- Retry và nguy cơ thực hiện thao tác nhiều lần.
- Version hóa hợp đồng giữa các triển khai.
- Tính nhất quán dữ liệu và lỗi từng phần.

Vì vậy, **không nên gộp khái niệm “thêm một mapper” với “thêm một network hop”** khi đánh giá chi phí.

### 10.2. Khi dữ liệu lớn, xem xét hướng di chuyển dữ liệu

Giả sử endpoint báo cáo đọc 100.000 enrollment rows. Thiết kế sau có thể tốn bộ nhớ:

```ts
const rows = await repository.loadAllRows();
const entities = rows.map(toEntity);
const resultDtos = entities.map(toResultDto);
const responses = resultDtos.map(toJsonRecord);
return responses;
```

Mỗi lần `map` có thể tạo thêm array và nhiều object. Có những lựa chọn tùy nghiệp vụ:

- **Projection:** truy vấn đúng những cột cần cho báo cáo nếu không phải thực hiện bất biến/hành vi của entity.
- **Pagination:** giới hạn số record mỗi request; ưu tiên keyset pagination khi phù hợp.
- **Streaming/batching:** xử lý từng lô, tránh giữ toàn bộ dữ liệu đồng thời.
- **Gộp phép mapping:** trong adapter báo cáo chỉ chuyển đổi một lần từ row sang DTO phù hợp.
- **Cache có kiểm soát:** chỉ dùng nếu có chiến lược invalidation rõ ràng.

Không nên đi vòng qua entity chỉ để dựng một read model khi không cần bảo vệ nghiệp vụ; một **read-side adapter/projection** phù hợp vẫn có thể duy trì ranh giới vì application nhận DTO trung lập. Ngược lại, ở **write path** có bất biến domain, bỏ entity chỉ để giảm một bước mapping có thể gây lỗi nghiệp vụ nghiêm trọng.

### 10.3. Quy trình đo trước khi tối ưu

1. Chọn workload đại diện: request đơn lẻ, batch lớn, tải đồng thời.
2. Đo latency p50/p95, CPU, memory, allocation/GC và số lần gọi mạng/DB.
3. Tìm phần chiếm chi phí bằng profiler và tracing.
4. Tối ưu đoạn mapping/batch được chứng minh là nút cổ chai.
5. Chạy lại benchmark và bài test hợp đồng để bảo đảm không làm rò model ngoài vào core.

Tốc độ của một API thường chịu tác động lớn của I/O, database, network hoặc query plan; không nên đoán rằng một hàm map ba trường là vấn đề chính.

## 11. Quy tắc ra quyết định có thể áp dụng khi review code

Khi một PR đề xuất thêm **một lớp mới**, hãy hỏi:

| Câu hỏi | Nếu “có” | Nếu “không” |
| --- | --- | --- |
| Hai phía có **chủ sở hữu hoặc nhịp thay đổi khác nhau**? | Boundary có thể tránh sửa lan | Có thể gộp đơn giản hơn |
| Có chi tiết công nghệ/transport định lọt vào inner layer? | Cần port hoặc adapter | Không thêm interface chỉ vì quy ước |
| Có bất biến/domain behavior cần bảo vệ? | Tạo hoặc dùng entity/value object | Không ép read-only DTO đi qua entity |
| Có nhiều consumer/producer với contract khác nhau? | Mapper/presenter riêng đáng cân nhắc | Mapping trực tiếp có thể đủ |
| Có quy tắc kiểm tra import tự động? | Tách module/port có thể được bảo vệ | Cần bổ sung kiểm soát, không tin tên folder |
| Có bằng chứng mapping đang tốn CPU/RAM lớn? | Ưu tiên streaming/projection/batch | Tối ưu readability và correctness |
| Có tình huống concurrent/transaction cần bảo đảm? | Thiết kế port mang ngữ nghĩa nguyên tử | Tránh giả định kiểm tra trước rồi ghi là an toàn |

Một **boundary tốt** thường có: hợp đồng ngắn và dễ giải thích, dữ liệu trung lập, owner rõ ràng, quy tắc import một chiều, test cho ngữ nghĩa quan trọng và một lý do thay đổi độc lập.

### 11.1. Dấu hiệu đang tách quá ít

- Use case gọi trực tiếp `res.json()` hoặc dựng HTTP status.
- Domain có annotation của ORM, lazy loading, hay khởi tạo DB connection.
- Use case import SDK của vendor, SQL query hoặc connection pool.
- Đổi cột database khiến phải sửa hàng loạt use case.
- Test nghiệp vụ cơ bản phải bật cả HTTP server/database.
- DTO ngoại vi được dùng trực tiếp để tính toán chính sách mà không kiểm tra bất biến.

Cách xử lý là **chèn ranh giới đúng chỗ**: command/result ở application, port do application định nghĩa, adapter ở ngoài và wiring tại composition root.

### 11.2. Dấu hiệu đang tách quá nhiều

- Tệp `EnrollRequestDTO`, `EnrollInputDTO`, `EnrollDomainDTO`, `EnrollEntityDTO` có cùng field, chỉ copy qua lại.
- `Service → Manager → Coordinator → Orchestrator → UseCase` nhưng không lớp nào có trách nhiệm mới.
- Interface chỉ có một implementation, không bảo vệ hợp đồng hay khả năng thử nghiệm; mọi lần sửa đều cần sửa interface đồng thời.
- Mapper xuất hiện cho mọi cặp class dù khác biệt chỉ một cú pháp gán có thể viết rõ trong adapter.
- Một thay đổi một trường làm sửa tám file pass-through mà không có thay đổi ở ngữ nghĩa.
- Package phụ thuộc vòng tròn và dùng service locator để che giấu wiring.

Cách xử lý là **bỏ lớp không thêm trách nhiệm hoặc hợp đồng độc lập**. Việc gộp controller với presenter nhỏ, viết mapping nội bộ trong SQL adapter hoặc không tạo một interface riêng cho mapper thuần có thể vẫn hoàn toàn tuân thủ Clean Architecture.

## 12. Kiểm thử để xác nhận ranh giới thực sự có tác dụng

### 12.1. Unit test entity và use case

Kiểm thử domain:

- Không tạo được enrollment nếu `learnerId` hoặc `courseId` rỗng.
- Enrollment hợp lệ có `status = ACTIVE`.

Kiểm thử use case bằng fake port:

```ts
const saved: Enrollment[] = [];

const catalog: CourseCatalog = {
  isEnrollmentOpen: async (courseId) =>
    courseId === "clean-architecture-101"
};

const repository: EnrollmentRepository = {
  insertIfAbsent: async (enrollment) => {
    saved.push(enrollment);
    return "created";
  }
};

const useCase = new EnrollCourse(catalog, repository);

const result = await useCase.execute({
  learnerId: "learner-42",
  courseId: "clean-architecture-101"
});

// Kỳ vọng: result.status === "ACTIVE"
// Kỳ vọng: result.outcome === "created"
// Kỳ vọng: saved.length === 1
```

Các fake minh họa đều dựa trên port; không cần HTTP client hoặc cơ sở dữ liệu. Bổ sung case khóa học đóng: `CourseClosed` được trả và repository **không được gọi**. Trường hợp port ném lỗi hạ tầng cũng không được báo `created` giả.

### 12.2. Contract/integration test tại adapter

Unit test với fake **không chứng minh** implementation thực tế giữ được hợp đồng:

| Kiểm thử | Tại sao cần |
| --- | --- |
| SQL adapter insert lần đầu → `created` | Phản ánh đúng trạng thái lưu |
| SQL adapter insert lại cùng khóa → `already_exists` | Đúng unique constraint |
| Hai lệnh insert đồng thời → chỉ một bản ghi | Bảo vệ atomicity trước race |
| SQL mất kết nối → throw, không trả `already_exists` | Phân biệt thất bại kỹ thuật |
| Catalog trả `OPEN/CLOSED` → true/false | Mapper enum đúng |
| Catalog timeout → báo lỗi riêng | Không đồng nhất lỗi hạ tầng với đóng đăng ký |
| HTTP input sai kiểu → client error | Dữ liệu không hợp lệ không vào use case |
| HTTP result `created` → status 201; `already_exists` → 200 | Presenter giữ API contract |

### 12.3. Kiểm tra dependency tự động

Ràng buộc mẫu:

```text
domain/          -> không import application/, adapters/, infrastructure/
application/     -> có thể import domain/, không import adapters/ hoặc framework HTTP/SQL
adapters/        -> có thể import application/ và domain/ theo hợp đồng
bootstrap/       -> được phép import implementation để khởi tạo
```

Có thể dùng công cụ kiểm tra dependency/import trong CI. Kiểm tra cả `import type`, alias và barrel re-export, vì chúng vẫn tạo quan hệ phụ thuộc ở mức mã nguồn. Build thành công **không chứng minh** chiều phụ thuộc đúng.

Điểm cần tránh là các test chỉ sao chép cấu trúc implementation, ví dụ khẳng định “use case có ba class DTO” mà không kiểm tra hành vi hoặc ranh giới. Một test tốt bảo vệ **ngữ nghĩa** hoặc **quy tắc kiến trúc**, không khóa chặt số lớp tùy ý.

## 13. Thực hành tái cấu trúc theo từng bước

Giả sử dự án hiện tại có một `EnrollmentController` vừa parse JSON, gọi HTTP catalog, tính quy tắc, chạy ORM và trả response. Chia nhỏ có thể diễn ra từng bước:

1. **Đánh dấu nguồn thay đổi:** phần xử lý HTTP, quy tắc mở đăng ký, dữ liệu enrollment, lưu trữ.
2. **Trích nghiệp vụ thuần:** tạo `Enrollment` và `EnrollCourse` nếu hành vi thực sự cần, thêm unit test.
3. **Giới thiệu port ở application:** `CourseCatalog` và `EnrollmentRepository` thay cho import trực tiếp SDK.
4. **Chuyển công nghệ ra adapter:** HTTP catalog và SQL repository implement port, có contract test.
5. **Đặt wiring ở composition root:** inject adapter qua constructor.
6. **Đặt mapping tại nơi đổi ownership:** JSON ở controller, row SQL ở adapter; không thêm lớp copy trung gian nếu không có chức năng.
7. **Chặn import sai chiều:** bổ sung kiểm tra kiến trúc tự động và review ranh giới.
8. **Đo và điều chỉnh:** quan sát số file thay đổi khi sửa API/DB, tốc độ test, latency và memory; tối ưu điểm có bằng chứng.

Có thể làm theo từng lát cắt use case để giảm rủi ro migration. **Giữ hành vi quan sát được** trước và sau refactor (trừ thay đổi được yêu cầu); test API và tích hợp giúp kiểm chứng ngoài unit test.

### Khi cân nhắc bỏ một lớp trung gian

Ví dụ một lớp chỉ forward:

```ts
class EnrollmentManager {
  constructor(private readonly useCase: EnrollCourseInput) {}

  execute(command: EnrollCommand): Promise<EnrollResult> {
    return this.useCase.execute(command);
  }
}
```

Nếu `EnrollmentManager` không có hợp đồng độc lập, không kiểm tra quyền truy cập, không thêm workflow và không phải adapter có lý do tồn tại riêng, caller có thể dùng `EnrollCourseInput` trực tiếp. Ngược lại, nếu lớp đó mang trách nhiệm thực (ví dụ điều phối transaction tại application), nên đặt tên và test đúng trách nhiệm, thay vì xóa chỉ vì “thừa một tầng”.

## 14. Bài tập tư duy thiết kế

### Bài 1 — Chọn vị trí mapper

Một endpoint mobile trả `course_name`, nhưng use case dùng `courseTitle`; database có cột `title_v2`. Vẽ đường đi dữ liệu và đặt vị trí chuyển đổi từng field. Nếu mobile đổi tên `course_name` thành `display_name`, phần nào cần sửa và phần nào nên giữ nguyên?

### Bài 2 — Phát hiện overengineering

Một chức năng có duy nhất một caller và một storage adapter chứa các class:

```text
HttpRequestDTO → RequestMapper → InputDTO → DTOConverter
 → BusinessDTO → UseCase → ResponseDTO → DTOAssembler → HttpResponseDTO
```

Hãy gạch bỏ hoặc gộp những lớp không mang thêm hợp đồng, bất biến hoặc nguyên nhân thay đổi riêng; đề xuất luồng đơn giản hơn nhưng vẫn giữ domain/application độc lập HTTP/DB.

### Bài 3 — Hiệu năng batch

Một truy vấn xuất báo cáo phải tải 500.000 bản ghi. Code hiện tại tạo ba mảng object cho cùng tập dữ liệu trước khi xuất CSV. Nêu hai cách giảm allocation mà không để CSV/SQL phụ thuộc đi vào domain. Giải thích vì sao read-side projection có thể hợp lý hơn việc dựng 500.000 entity chỉ để xuất vài cột.

### Bài 4 — Ngữ nghĩa quan trọng hơn số dòng

Hai lời gọi đồng thời đều muốn đăng ký một học viên vào cùng khóa. Vì sao `findExisting() → if missing → insert()` không đủ để tránh trùng? Thiết kế port có phương thức bảo đảm atomicity và nêu loại integration test cần thực hiện.

### Bài 5 — Quyết định dựa trên thay đổi

Nhóm phát triển nói: “Tạo một class mapper cho mọi interface vì Clean Architecture bắt buộc”. Hãy đánh giá nhận định này bằng các câu hỏi: đối tượng nào có quyền thay đổi contract, mapping có thêm ngữ nghĩa gì, lớp mới có chặn dependency sai chiều không, và chi phí bảo trì trong hai năm ra sao?

### Câu hỏi tự kiểm tra

1. **Cô lập tốt có đồng nghĩa phải nhiều package?** Không. Một project nhỏ vẫn có thể phân ranh giới bằng interface, file và kiểm tra import.
2. **Có thể đưa mapping vào adapter thay vì viết class mapper riêng?** Có, nếu mapping nhỏ, rõ nghĩa và không cần tái sử dụng/kiểm thử độc lập.
3. **Vì sao command của use case không nên là HTTP Request?** Vì HTTP framework và schema transport là chi tiết dễ đổi của lớp ngoài.
4. **Vì sao không truyền ORM entity vào domain?** Vì có nguy cơ đem persistence state, decorator, lazy loading và driver dependency vào chính sách.
5. **Khi nào mapping là chi phí chấp nhận được?** Khi nó bảo vệ hợp đồng độc lập, chuyển đổi ngữ nghĩa quan trọng hoặc cô lập vendor/schema.
6. **Thấy latency cao có nên xóa ngay domain mapper?** Không. Trước tiên đo DB, I/O, CPU, allocation, mạng và xác định nút cổ chai.
7. **Có cần tách mỗi adapter thành microservice?** Không. Ranh giới mã nguồn không mặc định là ranh giới triển khai.

## 15. Checklist ngắn trước khi chốt thiết kế boundary

- **Chính sách nào cần bảo vệ?** Xác định entity/use case và các bất biến không được phụ thuộc framework.
- **Phía nào thường thay đổi độc lập?** API, schema DB, vendor, domain; đặt ranh giới theo nguyên nhân thay đổi.
- **Port có ngôn ngữ nghiệp vụ và hợp đồng đủ nhỏ?** Tránh lộ kiểu SDK và tránh interface CRUD quá rộng.
- **Lớp trung gian thêm trách nhiệm gì?** Nếu chỉ forward/copy, xem có thể gộp hay không.
- **Mapping có bảo vệ ngữ nghĩa nào?** Kiểm tra đơn vị tiền, timezone, null, enum, định danh và quyền sở hữu dữ liệu.
- **Ai tạo implementation?** Composition root ở lớp ngoài; core không gọi `new` adapter.
- **Bảo đảm ngữ nghĩa port ở đâu?** Domain/use-case unit tests; adapter contract/integration tests; import/dependency checks.
- **Chi phí thực tế đã đo chưa?** Đặc biệt với batch lớn, network hop và tải đồng thời.
- **Nếu đổi HTTP/ORM ngày mai, file nào phải sửa?** Phạm vi sửa là phép thử thực tế cho chất lượng ranh giới.

**Kết luận:** Clean Architecture đem lại giá trị khi những chính sách quan trọng được **cô lập khỏi chi tiết có khả năng thay đổi**. Port, adapter và các phép mapping là công cụ tạo ranh giới; chúng có chi phí và phải có lý do tồn tại. Hãy dùng **ít lớp trung gian nhất đủ để bảo vệ hợp đồng, bất biến và chiều phụ thuộc**, rồi tăng mức cô lập khi quy mô, nhịp thay đổi hoặc rủi ro hệ thống chứng minh cần thiết.
