# Cho adapter triển khai port mà không để use case biết lớp triển khai

## 1. Vấn đề: use case cần hạ tầng nhưng không nên phụ thuộc hạ tầng

Trong **Clean Architecture**, quy tắc **Dependency Rule** yêu cầu chiều phụ thuộc mã nguồn đi từ lớp ngoài vào lớp trong. Một use case có thể **cần lưu dữ liệu**, **truy vấn dịch vụ bên ngoài** hoặc **gửi thông báo** trong khi vẫn độc lập với PostgreSQL, HTTP client và framework.

Bài này thuộc chương **Dependency Rule** của module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. Mục tiêu xuyên suốt của module là tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework bằng cách thiết kế entity, use case, boundary, adapter và composition root, đồng thời kiểm thử chiều phụ thuộc để việc thay đổi hệ thống ít ảnh hưởng đến chính sách nghiệp vụ.

Câu hỏi trung tâm là: **Làm thế nào để một adapter triển khai khả năng do use case yêu cầu mà use case không cần import, khởi tạo hoặc biết tên adapter đó?**

Ví dụ về một thiết kế chưa phù hợp:

```ts
// application/EnrollLearner.ts — ví dụ VI PHẠM Dependency Rule
import { PgEnrollmentStore } from "../infrastructure/PgEnrollmentStore";
import { HttpCourseAvailability } from "../infrastructure/HttpCourseAvailability";

export class EnrollLearner {
  private readonly store = new PgEnrollmentStore(/* ... */);
  private readonly courses = new HttpCourseAvailability(/* ... */);

  async execute(learnerId: string, courseId: string) {
    // Có cả nghiệp vụ lẫn lựa chọn công nghệ tại đây.
    // ...
  }
}
```

Dù đặt tên thư mục là `application`, mã trên vẫn phụ thuộc trực tiếp vào `infrastructure`. Thay PostgreSQL, đổi HTTP client hay muốn dùng fake trong unit test đều kéo theo sửa use case.

Giải pháp là **đảo chiều phụ thuộc bằng port**:

1. Use case mô tả **điều nó cần** thông qua interface/port nằm trong lớp trong.
2. Adapter ở lớp ngoài **triển khai hợp đồng** đó để giao tiếp với công nghệ cụ thể.
3. Composition root tại biên ứng dụng **chọn implementation và truyền nó vào use case**.
4. Use case làm việc với port; ở thời gian chạy, lời gọi được chuyển đến adapter đã được ghép.

> **Nguyên tắc cần ghi nhớ:** Đối tượng nào **gọi** đối tượng nào lúc chạy không quyết định chiều phụ thuộc mã nguồn. Use case gọi một port, adapter thực hiện lời gọi, nhưng **mã nguồn adapter phụ thuộc vào port do application sở hữu**, không theo chiều ngược lại.

## 2. Bối cảnh ví dụ: đăng ký học viên vào khóa học

Giả sử nền tảng học trực tuyến có yêu cầu nghiệp vụ:

- Học viên gửi `learnerId` và `courseId` để đăng ký một khóa học.
- Hệ thống xác định khóa học có đang mở đăng ký hay không.
- Nếu khóa học mở, hệ thống ghi một enrollment có trạng thái `ENROLLED`.
- Nếu yêu cầu đăng ký trùng học viên/khóa học, trả kết quả `already_exists` mà không tạo bản ghi thứ hai.
- Dữ liệu enrollment lưu trong PostgreSQL; trạng thái mở đăng ký được lấy từ dịch vụ danh mục khóa học qua HTTP.

Đây là ví dụ giới hạn **một use case**; các nhu cầu như xác thực danh tính học viên, học phí, giới hạn chỉ tiêu hoặc phát sự kiện có thể được bổ sung bằng những quy tắc và port riêng.

Use case phải biết những khái niệm nghiệp vụ `Enrollment`, `EnrollmentStore`, `CourseAvailability`, nhưng **không cần biết** `PgEnrollmentStore`, `HttpCourseAvailability`, tên bảng SQL, URL dịch vụ hoặc framework HTTP.

### Bản đồ các lớp và chiều phụ thuộc

```mermaid
flowchart BT
  Domain["Domain: Enrollment"]
  App["Application: EnrollLearner"]
  Port["Application Ports: EnrollmentStore, CourseAvailability"]
  Http["Inbound Adapter: HTTP Controller"]
  Pg["Outbound Adapter: PgEnrollmentStore"]
  Course["Outbound Adapter: HttpCourseAvailability"]
  Root["Composition Root"]

  App --> Domain
  App --> Port
  Port --> Domain
  Http --> App
  Pg --> Port
  Pg --> Domain
  Course --> Port
  Root --> App
  Root --> Http
  Root --> Pg
  Root --> Course
```

**Mũi tên ở sơ đồ là quan hệ import/tham chiếu kiểu trong mã nguồn.** Không có mũi tên từ `App` hoặc `Port` sang `Pg`, `Course`, `Http` hay `Root`.

Một cấu trúc tệp có thể dùng:

```text
src/
├── domain/
│   └── Enrollment.ts
├── application/
│   ├── ports.ts
│   └── EnrollLearner.ts
├── adapters/
│   └── http/
│       └── enrollController.ts
├── infrastructure/
│   ├── PgEnrollmentStore.ts
│   └── HttpCourseAvailability.ts
└── bootstrap/
    └── main.ts
```

Tên thư mục chỉ là cách tổ chức. **Quy tắc thực sự nằm ở đồ thị phụ thuộc**: một thư mục mang tên `domain` nhưng import ORM vẫn vi phạm ý đồ tách lớp.

## 3. Bước 1 — Entity giữ bất biến nghiệp vụ và không biết port

```ts
// src/domain/Enrollment.ts
export class InvalidEnrollment extends Error {}

export class Enrollment {
  private constructor(
    readonly learnerId: string,
    readonly courseId: string,
    readonly status: "ENROLLED"
  ) {}

  static create(learnerId: string, courseId: string): Enrollment {
    if (!learnerId.trim() || !courseId.trim()) {
      throw new InvalidEnrollment("MISSING_LEARNER_OR_COURSE");
    }
    return new Enrollment(learnerId, courseId, "ENROLLED");
  }
}
```

`Enrollment` giữ dữ liệu và bất biến đơn giản của một lượt đăng ký. Nó không import repository, HTTP client, framework hoặc một lớp cơ sở dữ liệu. Quyết định **khóa học có mở đăng ký** cần một nguồn thông tin bên ngoài, vì vậy việc tra cứu được điều phối tại use case thông qua port.

Trong ví dụ này, `Enrollment.create` nhận các chuỗi đã được xác thực kiểu và chuẩn hóa ở input adapter. Kiểm tra `trim()` giúp bảo vệ bất biến rỗng; hệ thống thật có thể cần value object cho mã học viên, mã khóa học và các quy tắc phong phú hơn.

## 4. Bước 2 — Định nghĩa output ports ở phía application

```ts
// src/application/ports.ts
import type { Enrollment } from "../domain/Enrollment";

export type InsertOutcome = "created" | "already_exists";

// Use case cần lưu được một enrollment, không cần biết câu SQL.
export interface EnrollmentStore {
  addIfAbsent(enrollment: Enrollment): Promise<InsertOutcome>;
}

// Use case cần biết khóa học có mở đăng ký hay không,
// không cần biết dịch vụ danh mục dùng REST hay cache.
export interface CourseAvailability {
  isOpenForEnrollment(courseId: string): Promise<boolean>;
}
```

Hai interface trên gọi là **output ports** hoặc **driven ports**: use case chủ động gọi chúng để thực hiện công việc cần tài nguyên bên ngoài.

Tại sao port nằm ở `application`?

- **Hợp đồng phản ánh yêu cầu của nghiệp vụ**: `addIfAbsent` và `isOpenForEnrollment` là hành động application muốn thực hiện.
- **Application sở hữu abstraction**: mã nguồn trong `application` có quyền import `domain` và các port của chính nó.
- **Adapter thực hiện chi tiết**: PostgreSQL hoặc HTTP client triển khai abstraction bằng công nghệ tương ứng.
- **Không rò rỉ kỹ thuật**: port không trả `SqlRow`, `AxiosResponse`, `HttpResponse` hoặc exception chuyên biệt của driver.

### Tại sao dùng `addIfAbsent` thay cho `exists` rồi `save`?

Nếu hai yêu cầu cùng lúc đều gọi `exists() == false`, sau đó cùng gọi `save()`, có thể xuất hiện hai enrollment trùng. Hợp đồng `addIfAbsent` yêu cầu một thao tác **ghi có đảm bảo không trùng**. Adapter PostgreSQL có thể thực thi thao tác đó bằng ràng buộc unique và `ON CONFLICT`.

Điểm mấu chốt là **use case phát biểu một năng lực có ý nghĩa nghiệp vụ**, còn cách bảo đảm tính nguyên tử thuộc adapter và hệ lưu trữ. Port không buộc ứng dụng phải chọn cú pháp SQL.

### Điều gì không nên đưa vào port?

```ts
// KHÔNG nên: hợp đồng lộ công nghệ ra lớp trong
interface BadEnrollmentStore {
  insertWithPrisma(tx: PrismaTransaction, row: EnrollmentDbRow): Promise<SqlResult>;
}

// Nên: hợp đồng mô tả hành vi cần thiết
interface EnrollmentStore {
  addIfAbsent(enrollment: Enrollment): Promise<InsertOutcome>;
}
```

Port cũng không nên trở thành một interface khổng lồ chỉ vì database có nhiều thao tác CRUD. Thiết kế từ **nhu cầu của use case**, tránh khiến mọi adapter phải thực thi những phương thức không sử dụng.

## 5. Bước 3 — Use case chỉ nhận port qua constructor

```ts
// src/application/EnrollLearner.ts
import { Enrollment } from "../domain/Enrollment";
import type { CourseAvailability, EnrollmentStore } from "./ports";

export type EnrollCommand = Readonly<{
  learnerId: string;
  courseId: string;
}>;

export type EnrollResult = Readonly<{
  learnerId: string;
  courseId: string;
  status: "ENROLLED";
  outcome: "created" | "already_exists";
}>;

export class CourseNotOpen extends Error {
  constructor() {
    super("COURSE_NOT_OPEN");
  }
}

// Input port: phía controller, CLI hoặc message consumer gọi vào đây.
export interface EnrollLearnerInputPort {
  execute(command: EnrollCommand): Promise<EnrollResult>;
}

export class EnrollLearner implements EnrollLearnerInputPort {
  constructor(
    private readonly courses: CourseAvailability,
    private readonly enrollments: EnrollmentStore
  ) {}

  async execute(command: EnrollCommand): Promise<EnrollResult> {
    const enrollment = Enrollment.create(
      command.learnerId,
      command.courseId
    );

    const open = await this.courses.isOpenForEnrollment(
      enrollment.courseId
    );
    if (!open) throw new CourseNotOpen();

    const outcome = await this.enrollments.addIfAbsent(enrollment);

    return {
      learnerId: enrollment.learnerId,
      courseId: enrollment.courseId,
      status: enrollment.status,
      outcome
    };
  }
}
```

Chú ý **toàn bộ import** của use case: chỉ có `domain/Enrollment` và `application/ports`. Không import tên bất kỳ adapter nào.

Constructor có hai tham số interface. Ai tạo `EnrollLearner` phải cung cấp đối tượng thực thi hai hợp đồng; đây là **constructor injection**. Use case không gọi `new PgEnrollmentStore()`, không truy cập singleton global và không yêu cầu DI container để tự đi tìm dependency.

Luồng chính sách:

1. Tạo entity để kiểm tra dữ liệu đăng ký hợp lệ.
2. Hỏi port `CourseAvailability` xem khóa học có mở đăng ký.
3. Nếu đóng đăng ký, báo lỗi nghiệp vụ `CourseNotOpen`.
4. Nếu mở, yêu cầu port `EnrollmentStore` ghi enrollment nếu chưa tồn tại.
5. Trả result trung lập với transport: `created` hoặc `already_exists`.

**Input port** (`EnrollLearnerInputPort`) là hợp đồng adapter vào sử dụng để gọi use case. **Output ports** (`CourseAvailability`, `EnrollmentStore`) là hợp đồng use case sử dụng để gọi ra bên ngoài. Cả ba có thể nằm trong application, nhưng khác nhau ở **ai gọi ai**.

## 6. Bước 4 — Adapter ở lớp ngoài triển khai đúng port

### 6.1. SQL adapter triển khai `EnrollmentStore`

```ts
// src/infrastructure/PgEnrollmentStore.ts
import type { Enrollment } from "../domain/Enrollment";
import type { EnrollmentStore, InsertOutcome } from "../application/ports";

// Giao diện đơn giản hóa cho SQL client trong adapter.
// Dự án thật có thể dùng driver PostgreSQL phù hợp.
type PgClient = {
  query(
    statement: string,
    parameters: ReadonlyArray<string>
  ): Promise<{ rows: Array<{ learner_id: string }> }>;
};

export class PgEnrollmentStore implements EnrollmentStore {
  constructor(private readonly client: PgClient) {}

  async addIfAbsent(enrollment: Enrollment): Promise<InsertOutcome> {
    const result = await this.client.query(
      "INSERT INTO enrollments (learner_id, course_id, status) " +
      "VALUES ($1, $2, $3) " +
      "ON CONFLICT (learner_id, course_id) DO NOTHING " +
      "RETURNING learner_id",
      [enrollment.learnerId, enrollment.courseId, enrollment.status]
    );

    return result.rows.length === 1 ? "created" : "already_exists";
  }
}
```

Giả sử PostgreSQL đã có ràng buộc unique phù hợp:

```sql
CREATE TABLE enrollments (
  learner_id TEXT NOT NULL,
  course_id TEXT NOT NULL,
  status TEXT NOT NULL,
  CONSTRAINT unique_enrollment UNIQUE (learner_id, course_id)
);
```

Lúc này `ON CONFLICT ... DO NOTHING` được hỗ trợ bởi unique constraint, giúp hai yêu cầu đồng thời không tạo hai bản ghi. Adapter chuyển câu trả lời đặc thù PostgreSQL thành `InsertOutcome` của application.

**Chiều import:** `PgEnrollmentStore → EnrollmentStore` và `PgEnrollmentStore → Enrollment`. Không có `EnrollLearner → PgEnrollmentStore`.

`implements EnrollmentStore` giúp TypeScript kiểm tra adapter có đúng hình dạng interface hay không. Tuy nhiên, từ khóa `implements` **không tự thực hiện dependency injection** và không bảo đảm chiều import được giữ đúng. Trong TypeScript, interface bị xóa ở runtime; object thật vẫn phải được tạo và truyền vào ở nơi lắp ghép.

### 6.2. HTTP adapter triển khai `CourseAvailability`

```ts
// src/infrastructure/HttpCourseAvailability.ts
import type { CourseAvailability } from "../application/ports";

// DTO của hệ thống danh mục, chỉ xuất hiện trong adapter.
type CourseApiDto = {
  id: string;
  enrollment_status: "OPEN" | "CLOSED";
};

type CourseApiClient = {
  fetchCourse(id: string): Promise<CourseApiDto | null>;
};

export class HttpCourseAvailability implements CourseAvailability {
  constructor(private readonly client: CourseApiClient) {}

  async isOpenForEnrollment(courseId: string): Promise<boolean> {
    const dto = await this.client.fetchCourse(courseId);
    return dto !== null &&
      dto.id === courseId &&
      dto.enrollment_status === "OPEN";
  }
}
```

Adapter ánh xạ `enrollment_status` của API ngoài thành `boolean` mà use case cần. Khi nguồn dữ liệu đổi thành Redis hoặc REST API thay đổi tên trường, adapter được sửa hoặc thay; `EnrollLearner` và `CourseAvailability` có thể giữ nguyên hợp đồng nếu ngữ nghĩa không đổi.

**Phân biệt từ chối nghiệp vụ và lỗi kỹ thuật:** Ví dụ rút gọn trên giả định `fetchCourse` trả `null` cho khóa học không tồn tại và ném lỗi khi timeout/đứt mạng. Adapter thực tế phải kiểm tra DTO; không được vô tình biến timeout thành `false`, vì khi đó use case có thể báo sai rằng khóa học đã đóng đăng ký. Nên chuẩn hóa lỗi hạ tầng thành lỗi ở ranh giới thích hợp để giao diện xử lý an toàn.

## 7. Bước 5 — Composition root chọn implementation và nối các lớp

```ts
// src/bootstrap/main.ts — mã minh họa phần lắp ghép
import { EnrollLearner } from "../application/EnrollLearner";
import type { EnrollLearnerInputPort } from "../application/EnrollLearner";
import type { CourseAvailability, EnrollmentStore } from "../application/ports";
import { PgEnrollmentStore } from "../infrastructure/PgEnrollmentStore";
import { HttpCourseAvailability } from "../infrastructure/HttpCourseAvailability";
import { makeEnrollmentHandler } from "../adapters/http/enrollController";

// pgClient, courseApiClient và app được khởi tạo tại bootstrap.
const enrollmentStore: EnrollmentStore = new PgEnrollmentStore(pgClient);
const courseAvailability: CourseAvailability =
  new HttpCourseAvailability(courseApiClient);

const enrollLearner: EnrollLearnerInputPort =
  new EnrollLearner(courseAvailability, enrollmentStore);

app.post("/enrollments", makeEnrollmentHandler(enrollLearner));
```

Composition root là nơi **được phép biết các implementation cụ thể** vì nó chịu trách nhiệm cấu hình ứng dụng. Thay SQL adapter bằng bộ lưu trữ khác chỉ cần thay binding, miễn là adapter mới giữ cùng ngữ nghĩa của `EnrollmentStore`:

```ts
// Thay implementation tại composition root:
const enrollmentStore: EnrollmentStore =
  new RemoteEnrollmentStore(remoteEnrollmentClient);

// EnrollLearner vẫn chỉ nhận EnrollmentStore.
const useCase = new EnrollLearner(courseAvailability, enrollmentStore);
```

`RemoteEnrollmentStore` ở đây là **tên giả định để minh họa thay adapter**, không phải lớp đã có sẵn trong đoạn mã.

Với DI container, nguyên tắc vẫn như vậy: **đăng ký binding ở lớp bootstrap**, chẳng hạn gắn runtime token `EnrollmentStore` với class PostgreSQL. Vì TypeScript interface không còn sau khi transpile, container thường cần token runtime như `Symbol` hoặc abstract class; token và decorator framework không nên lây vào domain/application nếu mục tiêu là độc lập framework.

### Vai trò của HTTP controller ở đầu vào

Controller chuyển HTTP request thành command của application và chuyển result thành HTTP response:

```ts
// src/adapters/http/enrollController.ts — minh họa ở mức adapter
import type { EnrollLearnerInputPort } from "../../application/EnrollLearner";

export function makeEnrollmentHandler(useCase: EnrollLearnerInputPort) {
  return async (req: HttpRequest, res: HttpResponse) => {
    try {
      const command = parseEnrollmentRequest(req); // validate + xác thực
      const result = await useCase.execute(command);
      res.status(result.outcome === "created" ? 201 : 200).json({
        learner_id: result.learnerId,
        course_id: result.courseId,
        status: result.status,
        outcome: result.outcome
      });
    } catch (error) {
      const response = mapEnrollmentErrorToHttp(error);
      res.status(response.statusCode).json(response.body);
    }
  };
}
```

`HttpRequest`, `HttpResponse`, `parseEnrollmentRequest` và `mapEnrollmentErrorToHttp` đại diện cho mã thuộc HTTP adapter; không phải thành phần được import trong use case. Chẳng hạn `CourseNotOpen` có thể ánh xạ sang `422 Unprocessable Content`, lỗi định dạng thành `400 Bad Request` và lỗi dịch vụ tạm ngừng thành `503 Service Unavailable`.

Nếu giao diện đổi từ REST sang CLI, gRPC hoặc message queue, adapter vào thay đổi cách parse/present, còn input port có thể giữ nguyên.

## 8. Hai sơ đồ dễ bị nhầm: phụ thuộc mã nguồn và luồng gọi lúc chạy

**Mã nguồn (compile time):**

```mermaid
flowchart LR
    UC["EnrollLearner"]
    P["EnrollmentStore (interface)"]
    PG["PgEnrollmentStore"]
    BOOT["Composition Root"]

    UC -->|"import type"| P
    PG -->|"implements / import type"| P
    BOOT -->|"new / wiring"| UC
    BOOT -->|"new / wiring"| PG
```

Sơ đồ trên không có cạnh `EnrollLearner → PgEnrollmentStore`. Port là điểm gặp nhau của use case và implementation; **sự phụ thuộc của adapter hướng về phía abstraction**.

**Luồng thực thi (runtime):**

```mermaid
sequenceDiagram
    autonumber
    actor Learner as Học viên
    participant H as HTTP Controller
    participant UC as EnrollLearner
    participant CA as HttpCourseAvailability
    participant DB as PgEnrollmentStore
    Learner->>H: POST /enrollments
    H->>UC: execute(command)
    UC->>CA: isOpenForEnrollment(courseId)
    CA-->>UC: true
    UC->>DB: addIfAbsent(enrollment)
    DB-->>UC: created
    UC-->>H: EnrollResult
    H-->>Learner: 201 Created
```

Dù tại runtime `UC` gọi object là `HttpCourseAvailability` hay `PgEnrollmentStore`, **biến và tham số trong mã UC được khai báo bằng interface**. Object concrete đã được truyền vào trước đó từ bootstrap.

Trong tình huống trả về `already_exists`, adapter SQL không tạo bản ghi mới; controller có thể trả `200 OK`. Đây là quy ước API ví dụ, không phải yêu cầu cố định của Clean Architecture.

### Bảng đối chiếu quyền sở hữu

| Thành phần | Có quyền biết | Không nên biết |
| --- | --- | --- |
| `Enrollment` (domain) | Bất biến đăng ký, trạng thái nghiệp vụ | SQL, HTTP, repository, DI container |
| `EnrollLearner` (application) | Entity, command/result, port | Adapter PostgreSQL/HTTP cụ thể, driver |
| `EnrollmentStore` (application port) | Hành vi lưu và kết quả `created/already_exists` | Bảng, transaction object, ORM DTO |
| `PgEnrollmentStore` (outbound adapter) | Port, entity, SQL driver và schema lưu trữ | Quyết định chính sách mở đăng ký |
| `HttpCourseAvailability` (outbound adapter) | Port, API danh mục, mapping DTO | Quy trình điều phối toàn bộ use case |
| `HTTP controller` (inbound adapter) | Input port, request/response và ánh xạ lỗi | Câu SQL, SDK của dịch vụ ngoài |
| `Composition root` | Tất cả class cần khởi tạo và wiring | Quy tắc nghiệp vụ mới đặt tùy tiện trong bootstrap |

## 9. Kiểm thử use case với fake và kiểm thử adapter với hạ tầng thật

### 9.1. Unit test: dùng fake thỏa port mà không cần database

```ts
import { strict as assert } from "node:assert";
import type { CourseAvailability, EnrollmentStore } from "../src/application/ports";
import { EnrollLearner } from "../src/application/EnrollLearner";
import type { Enrollment } from "../src/domain/Enrollment";

const saved: Enrollment[] = [];
const courses: CourseAvailability = {
  isOpenForEnrollment: async (courseId) => courseId === "clean-101"
};
const enrollments: EnrollmentStore = {
  addIfAbsent: async (enrollment) => {
    saved.push(enrollment);
    return "created";
  }
};

const useCase = new EnrollLearner(courses, enrollments);
const result = await useCase.execute({
  learnerId: "learner-42",
  courseId: "clean-101"
});

assert.equal(result.outcome, "created");
assert.equal(result.status, "ENROLLED");
assert.equal(saved.length, 1);
assert.equal(saved[0].courseId, "clean-101");
```

Test này kiểm tra use case **chỉ với abstraction**, không cần PostgreSQL hoặc HTTP server. Những trường hợp nên kiểm thử thêm:

- Khóa học đóng → `CourseNotOpen`, `addIfAbsent` không được gọi.
- Repository trả `already_exists` → result phản ánh trùng mà không báo tạo mới.
- Mã học viên hoặc khóa học rỗng → entity từ chối; không có thao tác ghi.
- Port ném lỗi kỹ thuật → use case không giả vờ trả `created`.

Không cần viết fake class cho mỗi bài test: đối tượng literal thỏa interface là đủ. Đây cũng là lợi ích của **structural typing** trong TypeScript.

### 9.2. Integration/contract test: adapter có giữ lời hứa của port?

Unit test không chứng minh rằng PostgreSQL bảo đảm unique khi hai yêu cầu đồng thời. Cần kiểm tra ở adapter với database cấu hình giống môi trường thật:

1. Gọi `addIfAbsent` một enrollment → `created`, đúng một row.
2. Gọi lại cùng cặp `(learnerId, courseId)` → `already_exists`, vẫn chỉ một row.
3. Gửi hai thao tác đồng thời → tối đa một thao tác báo `created`, đúng một row.
4. Lỗi kết nối SQL được báo là lỗi, không âm thầm ánh xạ thành `already_exists`.

Tương tự, test HTTP catalog adapter với mock server: DTO trả `enrollment_status = OPEN` → `true`; `CLOSED` → `false`; lỗi mạng không bị hiểu nhầm là trạng thái đóng.

### 9.3. Kiểm thử kiến trúc: chặn import sai chiều

TypeScript chỉ kiểm tra adapter có đủ phương thức của port; nó **không tự chặn** việc ai đó thêm import sau đây:

```ts
// Sai dù compile được:
import { PgEnrollmentStore } from "../infrastructure/PgEnrollmentStore";
```

Đặt quy tắc kiểm tra dependency trong CI bằng một công cụ kiểm soát import (ví dụ ESLint import restrictions hoặc dependency-cruiser). Các quan hệ cần chặn:

| Nguồn | Không được import từ |
| --- | --- |
| `src/domain/**` | `src/application/**`, `src/adapters/**`, `src/infrastructure/**`, `src/bootstrap/**` |
| `src/application/**` | `src/adapters/**`, `src/infrastructure/**`, `src/bootstrap/**` |
| `src/adapters/**` | Module bootstrap/composition root |

Nên kiểm tra cả **đường dẫn alias, re-export qua barrel file và import runtime**; chỉ xem từng import tương đối bằng mắt sẽ bỏ sót vi phạm đi qua trung gian. `import type` cũng biểu diễn phụ thuộc kiểu trong mã nguồn nên cần đặt đúng chiều, dù không có import runtime.

## 10. Những bẫy khi “đã có interface” nhưng vẫn phụ thuộc sai

| Dấu hiệu | Vì sao vẫn có vấn đề? | Cách sửa |
| --- | --- | --- |
| Port đặt trong `infrastructure` và application import port từ đó | Lớp trong phụ thuộc ngược ra package ngoài dù chỉ import interface | Đặt port theo ownership của use case ở application, hoặc package core chỉ phụ thuộc hướng vào |
| Use case nhận `EnrollmentStore` nhưng bên trong lại gọi `new PgEnrollmentStore()` | Constructor injection chỉ mang tính hình thức; use case vẫn chọn implementation | Bỏ khởi tạo concrete trong use case; wiring tại composition root |
| Port trả đối tượng `Prisma.Model` hoặc `AxiosResponse` | Abstraction bị ô nhiễm bởi DTO/SDK công nghệ | Định nghĩa entity, value object hoặc DTO trung lập rồi để adapter mapping |
| Use case gọi service locator `container.get("pgStore")` | Use case phụ thuộc vào cơ chế cấu hình/khởi tạo và có dependency ẩn | Inject dependency tường minh |
| DI decorator của framework tràn vào entity và application | Lớp trong bị buộc vào framework ngay từ khai báo class | Đăng ký binding bằng bootstrap hoặc dùng adapter khai báo token |
| Adapter chỉ “gói” một method SQL nhưng để use case truyền câu SQL | Use case vẫn chọn công nghệ và cấu trúc dữ liệu | Đặt hành vi nghiệp vụ trong tên port và tham số trung lập |
| Một interface chung chứa hàng chục thao tác CRUD không liên quan | Application bị dính vào nhu cầu của persistence layer | Thiết kế interface nhỏ theo các hành vi mỗi use case cần |
| Fake test pass nhưng database tạo bản ghi trùng | Hợp đồng chưa được adapter thực hiện đúng về mặt nguyên tử | Bổ sung unique constraint, thao tác atomic và integration test |

Lưu ý: **không phải mọi interface đều là port hữu ích**. Một interface chỉ đổi tên từ `PostgresRepository` thành `IRepository` nhưng vẫn chứa `transaction`, `tableName` hoặc `rawQuery` có thể chưa tạo được ranh giới nghiệp vụ.

## 11. Thay đổi yêu cầu để tự kiểm chứng ranh giới

Thử ba tình huống sau:

**Tình huống A — Thay PostgreSQL bằng API lưu trữ từ xa.** Viết `RemoteEnrollmentStore implements EnrollmentStore`, đảm bảo `addIfAbsent` giữ đúng ý nghĩa không tạo bản ghi trùng kể cả khi có request đồng thời. Tại composition root, thay binding cũ bằng implementation mới. Nếu phải sửa `EnrollLearner` chỉ vì cách gọi API, hãy kiểm tra lại port.

**Tình huống B — Danh mục khóa học chuyển từ HTTP sang cache.** Viết `CachedCourseAvailability implements CourseAvailability`. Kiểm tra chính sách freshness của cache: nếu dữ liệu cũ làm khóa học đã đóng vẫn hiện mở, đây là vấn đề ngữ nghĩa của port/adapter cần xử lý rõ ràng, không chỉ là đổi package import.

**Tình huống C — Nghiệp vụ bổ sung giới hạn 30 học viên mỗi khóa.** Đây là thay đổi chính sách thực sự; use case/port có thể cần thiết kế mới, ví dụ `SeatReservation` với thao tác giữ chỗ nguyên tử, thay vì lấy số lượng rồi kiểm tra theo kiểu đọc-trước-ghi dễ race. **Clean Architecture không hứa rằng lớp trong không bao giờ phải sửa**: nó cô lập nguyên nhân thay đổi công nghệ, trong khi thay đổi quy tắc nghiệp vụ hợp lệ có thể làm lớp trong thay đổi.

## 12. Bài tập và câu hỏi tự kiểm tra

1. **Sửa import sai chiều.** Cho `EnrollLearner` đang import `PrismaClient` và gọi `prisma.enrollment.create`. Hãy xác định port thích hợp, nơi khai báo port, lớp adapter phải tạo và chỗ chuyển dependency vào use case.
2. **Vẽ hai sơ đồ riêng.** Một sơ đồ runtime biểu diễn `EnrollLearner → EnrollmentStore.addIfAbsent → PostgreSQL`; một sơ đồ phụ thuộc mã nguồn chỉ ra `EnrollLearner → EnrollmentStore ← PgEnrollmentStore`. Giải thích ý nghĩa mũi tên mỗi sơ đồ.
3. **Kiểm tra ngữ nghĩa port.** Vì sao trả `already_exists` khi SQL timeout là sai dù không làm hệ thống crash? Thiết kế error handling phù hợp.
4. **Kiểm tra race condition.** Vì sao kiểm tra `exists()` rồi `insert()` tách rời không đủ tránh duplicate khi có hai request đồng thời? Chỉ ra trách nhiệm của database constraint và adapter.
5. **Đánh giá thay framework.** Nếu bỏ một DI framework đang dùng, liệt kê các file bắt buộc phải sửa. Nếu entity và use case phải sửa chỉ vì decorator của framework, hướng refactor nào hợp lý?

### Đáp án định hướng

- **Port thuộc ai?** Thuộc phía định nghĩa nhu cầu, tức application/use case. Adapter bên ngoài implement port.
- **Lớp nào được import concrete adapter?** Composition root và những lớp cấu hình outer phù hợp; use case không import concrete adapter.
- **`implements` có tự injection không?** Không. Nó chỉ kiểm tra hợp đồng ở thời gian biên dịch; composition root vẫn cần tạo và truyền object.
- **Đổi driver SQL có sửa use case không?** Không, nếu hành vi và hợp đồng port giữ nguyên. Nếu nghiệp vụ đổi, lớp trong có thể cần cập nhật.
- **Có nên chỉ kiểm thử fake không?** Không. Fake kiểm tra use case; contract/integration test kiểm tra implementation thật thực hiện đúng ngữ nghĩa port, nhất là unique và transaction.
- **Làm sao chứng minh Dependency Rule không bị phá?** Kết hợp xem sơ đồ import, giới hạn import bằng kiểm tra kiến trúc và kiểm thử độc lập không cần dựng framework/hạ tầng.

**Kết luận:** Để adapter triển khai port mà use case không biết lớp triển khai, hãy cho **application sở hữu interface và hợp đồng dữ liệu**, cho **adapter import và hiện thực interface**, sau đó **composition root chọn concrete implementation để inject**. Đây là cách Dependency Rule được áp dụng trong mã nguồn dù các lời gọi runtime vẫn đi từ use case đến database hoặc dịch vụ bên ngoài.
