# Đặt mapper và translator tại phía biết các model cần chuyển đổi

Một trong những ranh giới quan trọng nhất của **Clean Architecture** là ranh giới giữa **mô hình do chính sách nghiệp vụ sở hữu** và **mô hình do giao diện, cơ sở dữ liệu hoặc hệ thống bên ngoài sở hữu**. Các mô hình đó có thể nói về cùng một khóa học, một khoản thanh toán hoặc một lượt ghi danh, nhưng không nhất thiết có cùng tên trường, trạng thái, đơn vị đo hay ý nghĩa.

Khi cần chuyển từ mô hình này sang mô hình khác, câu hỏi thiết kế không chỉ là “viết hàm `map()` như thế nào?”, mà còn là **“Hàm chuyển đổi phải nằm ở đâu để mã nguồn vẫn phụ thuộc đúng chiều?”**

**Nguyên tắc của bài:** đặt mapper hoặc translator tại **phía được phép biết cả mô hình nguồn lẫn mô hình đích**. Trong nhiều ranh giới Clean Architecture, đó là **interface adapter ở phía ngoài**: controller biết Request DTO và Use Case Input; persistence adapter biết database row và Entity; tích hợp bên thứ ba biết provider response và port của application. Không bắt Entity hoặc Use Case import những kiểu dữ liệu thuộc cơ sở dữ liệu, HTTP framework hay SDK.

Bài thuộc chương **Interface Adapter** của module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. Module hướng đến áp dụng Clean Architecture theo **Dependency Rule**, tách chính sách nghiệp vụ khỏi UI, database và framework; thiết kế Entity, Use Case, boundary, adapter, composition root và kiểm thử phụ thuộc để dễ tái cấu trúc khi công nghệ thay đổi.

**Sau bài học, người học có thể** xác định bên sở hữu từng mô hình, phân biệt mapper với translator, chọn nơi đặt phép chuyển đổi qua boundary, kiểm soát sự khác biệt ngữ nghĩa và kiểm thử để những thay đổi ở tầng ngoài không lan vào chính sách miền.

## 1. Vấn đề: các model cùng nói về một đối tượng nhưng không tương đương

Giả sử một nền tảng học tập cần trả lời câu hỏi: “Khóa học này có còn cho phép ghi danh hay không?”

Trong hệ thống có thể tồn tại ít nhất bốn dạng dữ liệu:

| Mô hình | Thuộc phía nào | Dữ liệu minh họa | Lý do có thể thay đổi |
| --- | --- | --- | --- |
| **HTTP Request DTO** | HTTP input adapter | `{ courseId: "course-42" }` | Đổi endpoint, query/body, version API |
| **Use Case Input** | Application | `{ courseId: "course-42" }` | Đổi nhu cầu của tác vụ |
| **SQL Row** | Persistence adapter | `{ course_id, lifecycle_state, seat_limit, registered_count }` | Đổi schema, ORM hoặc database |
| **Course Entity** | Domain | `Course(id, status, seatLimit, registeredCount)` + hành vi | Đổi bất biến và ngôn ngữ nghiệp vụ |
| **Use Case Output / HTTP Response** | Application / output adapter | Trạng thái khả dụng, số chỗ còn lại | Đổi kết quả ứng dụng hoặc hợp đồng hiển thị |

Dù `course_id` và `courseId` có cùng nội dung ở ví dụ này, chúng **không cùng chủ sở hữu**. Một field SQL phục vụ lưu trữ; một input phục vụ ý định; một Entity bảo vệ tính hợp lệ; một response phục vụ người tiêu thụ API.

Nếu Domain Entity biết cột `lifecycle_state` của SQL, việc đổi tên cột có thể bắt phải sửa mã miền. Nếu Use Case biết `Express.Request` hoặc `Prisma.CourseRow`, nó phụ thuộc vào tầng có thể thay đổi nhanh hơn và không liên quan trực tiếp đến chính sách.

**Mapper/translator là cơ chế chuyển đổi tại ranh giới để các bên giữ hợp đồng riêng**, chứ không phải thủ thuật đổi tên biến cho đẹp.

## 2. Mapper và translator khác nhau thế nào?

Trong thực tế, nhiều dự án gọi cả hai là `mapper`. Tuy nhiên, phân biệt tương đối này giúp nhận ra chuyển đổi nào có thể gây sai nghiệp vụ.

### Mapper: chuyển cấu trúc hoặc kiểu biểu diễn

**Mapper** thường chuyển một mô hình sang mô hình khác khi ngữ nghĩa tương ứng đã được xác nhận:

- `course_id` → `courseId`.
- `created_at_epoch_ms` → `createdAtEpochMs`.
- SQL row → Entity constructor hoặc factory.
- Use Case Output → JSON response với danh sách trường được phép công bố.

Ví dụ tối giản:

~~~typescript
type CourseRow = { course_id: string; title: string };
type CourseSummary = { courseId: string; title: string };

function toCourseSummary(row: CourseRow): CourseSummary {
  return {
    courseId: row.course_id,
    title: row.title
  };
}
~~~

Chuyển đổi này chủ yếu là **cấu trúc và tên trường**. Tuy nhiên, mapper vẫn cần quan tâm giá trị thiếu, kiểu sai hoặc dữ liệu nhạy cảm; không có nghĩa mọi mapper đều vô điều kiện.

### Translator: chuyển ngữ nghĩa giữa hai mô hình

**Translator** (bộ phiên dịch ngữ nghĩa) cần hiểu ý nghĩa ở hai phía:

- Provider trả trạng thái `"awaiting_review"`; application muốn `"PENDING"`.
- SQL legacy lưu `0` là “không giới hạn”; domain dùng `null` cho giá trị đó.
- Hệ thống khác biểu diễn tiền dưới dạng decimal string; domain dùng số nguyên minor units hoặc `Money`.
- Hai hệ thống đều dùng từ “active” nhưng một phía nghĩa là **còn tài khoản**, phía kia nghĩa là **đã thanh toán**.

Translator không nên đoán nghĩa bằng cách so chuỗi hoặc ép enum. Nó cần **hợp đồng ngữ nghĩa đã xác nhận, chính sách xử lý trường hợp không nhận diện và kiểm thử**.

| Đặc điểm | Mapper | Translator |
| --- | --- | --- |
| Tâm điểm | Hình dạng và cách biểu diễn | Ngữ nghĩa giữa hai hệ thống hoặc ngữ cảnh |
| Ví dụ | `row.course_id` → `course.id` | `"live"` trong schema cũ → trạng thái miền `PUBLISHED`, nếu được định nghĩa đúng |
| Rủi ro chính | Mất trường, sai kiểu, sai timezone | Diễn giải sai trạng thái, đơn vị hoặc quy tắc |
| Vị trí thường gặp | Controller, presenter, persistence adapter | Integration adapter, anti-corruption layer, versioned persistence mapper |
| Kiểm thử trọng tâm | Shape, field, round-trip phù hợp | Các nhánh nghĩa, trạng thái mới, sự không tương thích |

Tên class không quyết định bản chất. Hàm `toDomain()` có thể vừa map vừa translate. Quan trọng là **trách nhiệm và giới hạn kiến thức** của nó được làm rõ.

## 3. Quy tắc đặt chỗ: phụ thuộc đúng chiều vào chính sách

Trong Clean Architecture, Dependency Rule yêu cầu mã nguồn ở tầng ngoài phụ thuộc vào hợp đồng/chính sách phía trong, **không ngược lại**.

~~~mermaid
flowchart TB
    subgraph OUTER["Vòng ngoài: Interface Adapters / Infrastructure"]
        HTTP["HTTP Controller<br/>Request DTO + Response DTO"]
        SQL["SQL Adapter<br/>CourseRow + SQL Mapper"]
        EXT["Provider Adapter<br/>External DTO + Translator"]
    end

    subgraph INNER["Vòng trong"]
        APP["Application<br/>Input / Output / Ports / Use Case"]
        DOMAIN["Domain<br/>Entity / Value Object / Policy"]
    end

    HTTP --> APP
    SQL --> APP
    SQL --> DOMAIN
    EXT --> APP
    APP --> DOMAIN
~~~

Mũi tên biểu diễn **phụ thuộc mã nguồn**, không biểu diễn hướng dữ liệu phải chạy một chiều. Khi xử lý yêu cầu, dữ liệu có thể đi từ HTTP vào Domain rồi quay ngược ra; **kiểu dữ liệu tầng ngoài không vì thế được import vào bên trong**.

### Phía biết cả hai model mới chuyển đổi được

Ví dụ HTTP controller:

- Biết Request DTO do HTTP adapter sở hữu.
- Được phép import `GetCourseAvailabilityInput` do application sở hữu.
- Vì thế **controller hoặc mapper thuộc HTTP adapter** là nơi hợp lý để chuyển Request DTO → Use Case Input.

Ví dụ SQL adapter:

- Biết `CourseRow` và các kiểu của ORM/database.
- Được phép import `Course` Entity và `CourseReader` output port.
- Vì thế **persistence adapter** là nơi hợp lý để chuyển Row → Domain Model.

**Không đặt mapping vào bên chỉ biết một model.** Entity không được biết HTTP DTO chỉ để tạo mapper; Use Case không nên biết SQL Row để “đỡ phải viết adapter”.

## 4. Ma trận chọn vị trí mapper/translator

| Chuyển đổi | Vị trí ưu tiên | Vì sao |
| --- | --- | --- |
| HTTP body/query/path → Use Case Input | **HTTP input adapter** | Chỉ adapter biết cú pháp HTTP và kiểu input application |
| Authenticated principal → actor ID trong input | **Input adapter**, cùng policy quyền ở trong | Danh tính phải đến từ nguồn đã xác thực |
| Use Case Output → HTTP response/GraphQL response | **Presenter/output adapter** | API format/version thuộc kênh ngoài |
| Database Row/ORM model → Entity/VO | **Persistence adapter** | Row và database schema thuộc hạ tầng |
| Entity/VO → Database Row/ORM model | **Persistence adapter** | Domain không biết cách lưu |
| Provider API response → application port result | **Integration adapter / translator** | Phải biết provider DTO và hợp đồng use case |
| Application command → provider SDK request | **Integration adapter / translator** | Phải chuyển đơn vị, ID, enum theo API ngoài |
| Message/event DTO → Use Case Input | **Message consumer adapter** | Sự kiện đến theo giao thức ngoài |
| Use Case Output → Domain Event payload gửi ngoài | **Output adapter/event publisher** nếu payload thuộc hệ ngoài | Không buộc domain import broker schema |
| Entity → Use Case Output thuần | **Use Case hoặc presenter phía trong**, tùy hợp đồng | Cả hai kiểu đều thuộc miền/application; không cần ORM/HTTP |
| Value Object nội bộ → Value Object nội bộ | **Domain**, khi đó là phép toán/chính sách miền | Không kéo xử lý miền ra ngoài chỉ vì tên “map” |

**Ngoại lệ quan trọng:** không có quy tắc rằng *mọi* mapper phải ở interface adapter. Nếu cả hai mô hình đều do application/domain sở hữu, một phép tạo output trong Use Case hoặc một factory của domain là hợp lý. Quy tắc là **không làm phát sinh chiều import sai hoặc gắn chính sách với cơ chế ngoài**.

## 5. Ví dụ xuyên suốt: xem khả năng ghi danh khóa học

Ta sẽ triển khai luồng:

1. HTTP nhận `courseId` từ bên ngoài.
2. Controller parse thành Request DTO, rồi tạo Use Case Input.
3. Use Case gọi port `CourseReader`.
4. SQL adapter đọc row, mapper tạo Entity `Course`.
5. Entity trả kết luận “khả dụng, hết chỗ, chưa mở”.
6. Use Case tạo Output Model.
7. HTTP presenter chuyển Output Model thành Response DTO.

Để tập trung vào mapper, ví dụ **chỉ đọc trạng thái**, không thực hiện ghi danh. Điều đó không có nghĩa trạng thái “còn chỗ” luôn đúng khi người dùng thực sự bấm ghi danh; bước ghi vẫn cần transaction/constraint để bảo vệ tính nhất quán.

~~~mermaid
sequenceDiagram
    participant Client
    participant H as HTTP Controller
    participant UC as GetCourseAvailability
    participant P as CourseReader port
    participant DB as SQL Adapter
    participant E as Course Entity

    Client->>H: GET courseId
    H->>H: Parse Request DTO → Input
    H->>UC: execute(input)
    UC->>P: findById(courseId)
    P->>DB: Runtime dispatch qua port
    DB->>DB: SQL Row → Domain (mapper)
    DB-->>P: Course
    P-->>UC: Course
    UC->>E: availability()
    E-->>UC: Domain decision
    UC-->>H: Output model
    H->>H: Output → HTTP Response DTO
    H-->>Client: JSON
~~~

Trong sơ đồ, `Course Entity` là đối tượng được SQL adapter trả về; không có một dịch vụ Entity chạy trên mạng riêng. `CourseReader port` được ứng dụng định nghĩa, còn SQL adapter là implementation.

## 6. Domain Model: không biết JSON, SQL hay provider

Trước hết, domain tự bảo vệ bất biến và diễn tả trạng thái bằng thuật ngữ nghiệp vụ.

~~~typescript
// domain/Course.ts
export type CourseStatus = "DRAFT" | "PUBLISHED" | "ARCHIVED";

export type CourseAvailability = Readonly<{
  kind: "AVAILABLE" | "FULL" | "NOT_OPEN";
  seatsRemaining: number | null;
}>;

export class Course {
  constructor(
    readonly id: string,
    readonly status: CourseStatus,
    readonly seatLimit: number | null,
    readonly enrolledCount: number
  ) {
    if (!id.trim()) throw new Error("INVALID_COURSE_ID");

    if (!["DRAFT", "PUBLISHED", "ARCHIVED"].includes(status)) {
      throw new Error("INVALID_COURSE_STATUS");
    }

    if (!Number.isSafeInteger(enrolledCount) || enrolledCount < 0) {
      throw new Error("INVALID_ENROLLED_COUNT");
    }

    if (seatLimit !== null &&
        (!Number.isSafeInteger(seatLimit) ||
         seatLimit <= 0 ||
         enrolledCount > seatLimit)) {
      throw new Error("INVALID_SEAT_LIMIT");
    }
  }

  availability(): CourseAvailability {
    if (this.status !== "PUBLISHED") {
      return { kind: "NOT_OPEN", seatsRemaining: null };
    }

    if (this.seatLimit === null) {
      return { kind: "AVAILABLE", seatsRemaining: null };
    }

    const remaining = this.seatLimit - this.enrolledCount;

    return remaining === 0
      ? { kind: "FULL", seatsRemaining: 0 }
      : { kind: "AVAILABLE", seatsRemaining: remaining };
  }
}
~~~

Quy tắc minh họa:

- `PUBLISHED` mới nhận ghi danh.
- `seatLimit: null` nghĩa là không đặt giới hạn số chỗ.
- `enrolledCount` không âm và không được vượt giới hạn đã đặt.
- `NOT_OPEN` không hứa hẹn số chỗ còn lại vì khóa học không mở đăng ký.

Các quyết định đó **thuộc domain**, không phải SQL mapper. Nếu quy tắc “khóa học ARCHIVED không cho ghi danh” đổi, domain có thể thay đổi mà không sửa HTTP response field mapping.

Một lưu ý: constructor chấp nhận dữ liệu miền đã có kiểu. TypeScript không kiểm tra object nhận từ JSON/DB ở runtime; adapter phải parse/validate trước khi gọi constructor, và constructor vẫn giữ invariant như hàng rào cuối cùng.

## 7. Application contract: output port, input và output model

Application mô tả thao tác bằng hợp đồng độc lập với HTTP và database.

~~~typescript
// application/GetCourseAvailability.ts
import { Course } from "../domain/Course";

export type GetCourseAvailabilityInput = Readonly<{
  courseId: string;
}>;

export interface CourseReader {
  findById(courseId: string): Promise<Course | null>;
}

export type GetCourseAvailabilityOutput = Readonly<{
  courseId: string;
  availability: "AVAILABLE" | "FULL" | "NOT_OPEN";
  seatsRemaining: number | null;
}>;

export type GetCourseAvailabilityResult =
  | Readonly<{
      kind: "SUCCESS";
      output: GetCourseAvailabilityOutput;
    }>
  | Readonly<{
      kind: "NOT_FOUND";
    }>;

export class GetCourseAvailability {
  constructor(private readonly courses: CourseReader) {}

  async execute(
    input: GetCourseAvailabilityInput
  ): Promise<GetCourseAvailabilityResult> {
    const course = await this.courses.findById(input.courseId);

    if (!course) {
      return { kind: "NOT_FOUND" };
    }

    const decision = course.availability();

    return {
      kind: "SUCCESS",
      output: {
        courseId: course.id,
        availability: decision.kind,
        seatsRemaining: decision.seatsRemaining
      }
    };
  }
}
~~~

Use Case tạo output từ thông tin miền vì cả `Course` lẫn output này đều là khái niệm **phía trong**. Đây không phải chỗ để xử lý tên cột SQL, format JSON hay enum lạ của provider.

Trong hệ thống thực, input `courseId` có thể được đóng gói thành `CourseId` Value Object và kiểm tra tại biên. Với một Use Case chỉ đọc công khai, danh tính actor có thể không cần; nếu dữ liệu chỉ dành cho học viên đã mua, input phải có ngữ cảnh phân quyền phù hợp.

## 8. Mapper tại HTTP input adapter

HTTP adapter biết hình dạng request của kênh nó phục vụ, nên nó chịu trách nhiệm **đọc dữ liệu chưa tin cậy, kiểm tra cú pháp và tạo Use Case Input**.

~~~typescript
// adapters/http/CourseAvailabilityRequestMapper.ts
import {
  GetCourseAvailabilityInput
} from "../../application/GetCourseAvailability";

export class InvalidCourseRequest extends Error {
  constructor() {
    super("INVALID_COURSE_REQUEST");
  }
}

export type CourseAvailabilityRequestDto = Readonly<{
  courseId: string;
}>;

export function parseCourseAvailabilityRequest(
  raw: unknown
): CourseAvailabilityRequestDto {
  if (raw === null || typeof raw !== "object" ||
      Array.isArray(raw)) {
    throw new InvalidCourseRequest();
  }

  const value = raw as Record<string, unknown>;
  const id = value.courseId;

  if (typeof id !== "string" ||
      id.trim().length === 0 ||
      id.length > 100) {
    throw new InvalidCourseRequest();
  }

  return { courseId: id.trim() };
}

export function toUseCaseInput(
  dto: CourseAvailabilityRequestDto
): GetCourseAvailabilityInput {
  return { courseId: dto.courseId };
}
~~~

Ví dụ có hai bước tách biệt:

1. `unknown → Request DTO`: kiểm tra hình dạng request thực sự.
2. `Request DTO → Use Case Input`: chuyển cú pháp HTTP sang hợp đồng ứng dụng.

Ở đây chúng chỉ khác ít trường, nên hai bước có thể gộp nếu dự án đơn giản. **Điều phải giữ** là mapper thuộc HTTP adapter, không buộc Use Case biết `req.params`, `req.query` hay framework `Request`.

Khi thêm CLI adapter, CLI có thể tự parse cờ dòng lệnh thành cùng `GetCourseAvailabilityInput` mà không sửa Use Case.

### Mapping không được làm mất danh tính đã xác thực

Ở Use Case yêu cầu đăng nhập, adapter có thể lấy `actorId` từ principal do middleware xác thực tạo ra. **Không tự lấy actor ID từ body của client** nếu hợp đồng không cho phép. Đặt mapper ngoài không có nghĩa nó được phép bỏ qua chính sách authorization trong application.

## 9. Mapper tại persistence adapter: SQL Row → Entity

Persistence adapter biết schema DB và domain Entity. Nó là bên phù hợp để dịch những tên cột và quy ước lưu trữ thành giá trị miền.

Giả sử schema hiện tại dùng:

| Cột database | Giá trị | Ý nghĩa trong Domain |
| --- | --- | --- |
| `course_id` | `"course-42"` | `Course.id` |
| `lifecycle_state` | `"draft"` | `DRAFT` |
| `lifecycle_state` | `"live"` | `PUBLISHED` |
| `lifecycle_state` | `"retired"` | `ARCHIVED` |
| `seat_limit` | `NULL` | Không giới hạn |
| `registered_count` | Số nguyên không âm | Số học viên đã đăng ký |

**Các ánh xạ trạng thái là quy ước minh họa đã được xác nhận trong ví dụ**, không phải tương đương phổ quát. Trong một hệ thống khác, `live` có thể có nghĩa “sẵn trên site” chứ chưa mở ghi danh; translator phải dựa trên hợp đồng thật.

~~~typescript
// adapters/persistence/courseRowMapper.ts
import { Course, CourseStatus } from "../../domain/Course";

export type SqlCourseRow = Readonly<{
  course_id: string;
  lifecycle_state: string;
  seat_limit: number | null;
  registered_count: number;
}>;

export class PersistenceContractError extends Error {
  constructor(readonly code: string) {
    super(code);
  }
}

function translateLifecycle(state: string): CourseStatus {
  switch (state) {
    case "draft": return "DRAFT";
    case "live": return "PUBLISHED";
    case "retired": return "ARCHIVED";
    default:
      throw new PersistenceContractError("UNKNOWN_COURSE_LIFECYCLE");
  }
}

export function rowToCourse(row: SqlCourseRow): Course {
  if (typeof row.course_id !== "string" ||
      typeof row.lifecycle_state !== "string") {
    throw new PersistenceContractError("INVALID_COURSE_ROW");
  }

  if (!Number.isSafeInteger(row.registered_count) ||
      (row.seat_limit !== null &&
       !Number.isSafeInteger(row.seat_limit))) {
    throw new PersistenceContractError("INVALID_COURSE_ROW");
  }

  return new Course(
    row.course_id,
    translateLifecycle(row.lifecycle_state),
    row.seat_limit,
    row.registered_count
  );
}
~~~

Mapper này biết cả `SqlCourseRow` lẫn `Course`. Domain biết **CourseStatus**, không biết các chuỗi `draft/live/retired` của schema.

Nếu `lifecycle_state` trở thành `publication_state` hoặc nếu DB đổi enum chữ thường thành code số, mapper có thể thay đổi cục bộ mà **không buộc Use Case và Domain sửa chỉ vì định dạng lưu trữ đổi**.

### Vì sao không trả ORM object cho Use Case?

ORM row có thể mang decorator, proxy, lazy-loading session, transaction token hoặc field kỹ thuật. Trả trực tiếp nó qua `CourseReader` khiến application ngầm biết cấu trúc DB. Việc đọc một property thậm chí có thể kích hoạt query ngoài dự kiến. Adapter nên đưa ra **Entity hợp lệ hoặc dữ liệu thuộc contract của port**, không mặc nhiên đưa ORM object vào trong.

## 10. Persistence adapter hiện thực port mà không kéo SQL vào lõi

~~~typescript
// adapters/persistence/SqlCourseReader.ts
import { CourseReader } from "../../application/GetCourseAvailability";
import { Course } from "../../domain/Course";
import {
  SqlCourseRow, rowToCourse
} from "./courseRowMapper";

interface SqlClient {
  oneOrNone<T>(
    statement: string,
    values: readonly unknown[]
  ): Promise<T | null>;
}

export class SqlCourseReader implements CourseReader {
  constructor(private readonly db: SqlClient) {}

  async findById(courseId: string): Promise<Course | null> {
    const row = await this.db.oneOrNone<SqlCourseRow>(
      `SELECT course_id, lifecycle_state, seat_limit, registered_count
       FROM courses
       WHERE course_id = $1`,
      [courseId]
    );

    if (row === null) return null;
    return rowToCourse(row);
  }
}
~~~

`SqlClient` là abstraction minh họa của adapter, không phải API của thư viện SQL cụ thể. Truy vấn dùng tham số `$1` thay vì ghép chuỗi ID từ HTTP vào SQL. Mapper không cần biết HTTP controller; reader không khiến domain import SQL.

**Lưu ý kỹ thuật về TypeScript:** khai báo generic `oneOrNone<SqlCourseRow>` là giả định kiểu tại compile time, không tự kiểm chứng dữ liệu thật trả về của DB. Với dữ liệu từ nguồn có nguy cơ không tương thích, adapter cần runtime decoding trước hoặc trong mapper, chẳng hạn schema validator hay kiểm tra từng trường từ `unknown`.

Một lỗi persisted data không nên được tự ý đổi thành “không tìm thấy” hoặc “khóa học chưa mở” để Use Case tiếp tục như bình thường. Có thể trả lỗi contract rõ, quan sát và xử lý migration.

### Mapping chiều ghi

Khi Use Case yêu cầu lưu một Course, persistence adapter có thể chuyển trạng thái miền sang các cột:

~~~typescript
// adapters/persistence/courseWriteMapper.ts
import { Course } from "../../domain/Course";

export type SqlCourseWrite = Readonly<{
  course_id: string;
  lifecycle_state: "draft" | "live" | "retired";
  seat_limit: number | null;
  registered_count: number;
}>;

function assertNever(_state: never): never {
  throw new Error("UNSUPPORTED_COURSE_STATUS");
}

function toSqlLifecycle(
  status: Course["status"]
): SqlCourseWrite["lifecycle_state"] {
  switch (status) {
    case "DRAFT": return "draft";
    case "PUBLISHED": return "live";
    case "ARCHIVED": return "retired";
    default: return assertNever(status);
  }
}

export function courseToRow(course: Course): SqlCourseWrite {
  return {
    course_id: course.id,
    lifecycle_state: toSqlLifecycle(course.status),
    seat_limit: course.seatLimit,
    registered_count: course.enrolledCount
  };
}
~~~

Chiều ghi cũng thuộc adapter: **Entity không có phương thức `toPrismaModel()` hoặc `toSqlRow()` chỉ để thuận tiện cho ORM**.

Hàm `toSqlLifecycle()` liệt kê từng trạng thái và dùng `assertNever()` để kiểm tra exhaustive ở compile time: nếu `CourseStatus` bổ sung giá trị mà mapper chưa xử lý, TypeScript sẽ báo lỗi thay vì ngầm đổi nó thành `retired`. Ở runtime, giá trị lạ lọt qua kiểm tra kiểu cũng gây lỗi rõ ràng, không bị ánh xạ thành dữ liệu hợp lệ giả.

## 11. Mapper tại output adapter: Output Model → Response DTO

Use Case Output thuộc application; còn cách biểu diễn cho HTTP client thuộc output adapter/presenter.

~~~typescript
// adapters/http/CourseAvailabilityResponseMapper.ts
import {
  GetCourseAvailabilityOutput
} from "../../application/GetCourseAvailability";

export type AvailabilityHttpResponseDto = Readonly<{
  courseId: string;
  canEnroll: boolean;
  availabilityCode: "OPEN" | "FULL" | "CLOSED";
  seatsRemaining: number | null;
}>;

export function toHttpResponse(
  output: GetCourseAvailabilityOutput
): AvailabilityHttpResponseDto {
  const code: AvailabilityHttpResponseDto["availabilityCode"] =
    output.availability === "AVAILABLE" ? "OPEN" :
    output.availability === "FULL" ? "FULL" :
    "CLOSED";

  return {
    courseId: output.courseId,
    canEnroll: output.availability === "AVAILABLE",
    availabilityCode: code,
    seatsRemaining: output.seatsRemaining
  };
}
~~~

HTTP response minh họa dùng `OPEN/FULL/CLOSED` theo hợp đồng công khai, trong khi application dùng `AVAILABLE/FULL/NOT_OPEN`. Chuyển đổi này nằm ở HTTP adapter, vì **Use Case không cần biết tên enum công khai hoặc version response**.

Việc chọn `canEnroll` là boolean phái sinh có ý nghĩa ở API. Nếu “AVAILABLE” còn phải kiểm tra quyền, học phí hoặc giới hạn theo học viên, không nên trả `true` chỉ dựa trên sức chứa; hợp đồng phải chỉ rõ đây là **khả dụng chung** hay **quyền ghi danh của một actor cụ thể**.

### Controller điều phối các mapper

~~~typescript
// adapters/http/CourseAvailabilityController.ts
import {
  GetCourseAvailability
} from "../../application/GetCourseAvailability";
import {
  parseCourseAvailabilityRequest,
  toUseCaseInput,
  InvalidCourseRequest
} from "./CourseAvailabilityRequestMapper";
import { toHttpResponse } from "./CourseAvailabilityResponseMapper";

type HttpRequest = Readonly<{ params: unknown }>;
type HttpResult = Readonly<{ status: number; body: unknown }>;

export class CourseAvailabilityController {
  constructor(private readonly useCase: GetCourseAvailability) {}

  async handle(req: HttpRequest): Promise<HttpResult> {
    let input;

    try {
      const dto = parseCourseAvailabilityRequest(req.params);
      input = toUseCaseInput(dto);
    } catch (error) {
      if (error instanceof InvalidCourseRequest) {
        return { status: 400, body: { code: "INVALID_COURSE_REQUEST" } };
      }
      throw error;
    }

    const result = await this.useCase.execute(input);

    if (result.kind === "NOT_FOUND") {
      return { status: 404, body: { code: "COURSE_NOT_FOUND" } };
    }

    return {
      status: 200,
      body: toHttpResponse(result.output)
    };
  }
}
~~~

Controller biết HTTP status, input/output mapper và Use Case; Use Case **không biết response của HTTP**. Không catch mọi lỗi để trả `404`: lỗi database hoặc dữ liệu persisted không tương thích là lỗi vận hành, khác với tài nguyên không tồn tại.

## 12. Translator tại integration adapter: chống rò rỉ hợp đồng bên thứ ba

Không chỉ SQL cần mapper. Một dịch vụ thanh toán, CRM, LMS ngoài hoặc message broker cũng có các kiểu dữ liệu và trạng thái riêng.

Giả sử Use Case muốn biết một khoản thanh toán đã được **xác nhận, đang xử lý hay bị từ chối**. Ứng dụng không nên import kiểu của Payment SDK:

~~~typescript
// PHẢN VÍ DỤ: application bị gắn với provider.
interface BadPaymentReader {
  retrieve(id: string): Promise<ExternalSdk.TransactionResponse>;
}
~~~

Thay vào đó, application sở hữu port theo nhu cầu:

~~~typescript
// application/ports/PaymentSettlementReader.ts
export type SettlementObservation =
  | Readonly<{ kind: "CONFIRMED"; externalReference: string }>
  | Readonly<{ kind: "PENDING"; externalReference: string }>
  | Readonly<{ kind: "DECLINED"; externalReference: string }>;

export interface PaymentSettlementReader {
  inspect(paymentId: string): Promise<SettlementObservation>;
}
~~~

Adapter biết provider và contract application, nên nó chuyển đổi:

~~~typescript
// adapters/payment/PaymentProviderTranslator.ts
import {
  SettlementObservation
} from "../../application/ports/PaymentSettlementReader";

export type ProviderPaymentDto = Readonly<{
  transaction_id: string;
  state: string;
}>;

export class UnsupportedProviderState extends Error {
  constructor() {
    super("UNSUPPORTED_PROVIDER_PAYMENT_STATE");
  }
}

export function translatePaymentState(
  provider: ProviderPaymentDto
): SettlementObservation {
  if (!provider.transaction_id.trim()) {
    throw new Error("INVALID_PROVIDER_PAYMENT_REFERENCE");
  }

  switch (provider.state) {
    case "complete":
      return {
        kind: "CONFIRMED",
        externalReference: provider.transaction_id
      };
    case "awaiting_review":
      return {
        kind: "PENDING",
        externalReference: provider.transaction_id
      };
    case "rejected":
      return {
        kind: "DECLINED",
        externalReference: provider.transaction_id
      };
    default:
      throw new UnsupportedProviderState();
  }
}
~~~

Các trạng thái `complete/awaiting_review/rejected` chỉ là **giao thức giả định của ví dụ**. Chỉ được ánh xạ `complete → CONFIRMED` nếu tài liệu và nghiệp vụ thực sự xác nhận “complete” đồng nghĩa với kết quả mà Use Case cần. Trong hệ thống thanh toán thật, `authorized`, `captured` và `settled` có thể khác nhau đáng kể.

Với trạng thái mới như `manual_review_extended`, **không** tự map sang `CONFIRMED` hoặc `DECLINED`. Cần một đường xử lý “không nhận diện được” hoặc lỗi tích hợp riêng, theo dõi và đối soát. Nếu nghiệp vụ cần bảo toàn unknown status, port có thể thêm trạng thái `UNKNOWN` có kiểm soát; đây là thay đổi hợp đồng được cân nhắc, không phải phản xạ bắt mọi exception rồi tiếp tục.

### Adapter gọi provider

~~~typescript
// adapters/payment/ProviderPaymentReader.ts
import {
  PaymentSettlementReader,
  SettlementObservation
} from "../../application/ports/PaymentSettlementReader";
import {
  ProviderPaymentDto,
  translatePaymentState
} from "./PaymentProviderTranslator";

interface ProviderClient {
  getPayment(reference: string): Promise<ProviderPaymentDto>;
}

interface PaymentReferenceLookup {
  getProviderReference(paymentId: string): Promise<string>;
}

export class ProviderPaymentReader implements PaymentSettlementReader {
  constructor(
    private readonly client: ProviderClient,
    private readonly references: PaymentReferenceLookup
  ) {}

  async inspect(paymentId: string): Promise<SettlementObservation> {
    const providerReference =
      await this.references.getProviderReference(paymentId);

    const dto = await this.client.getPayment(providerReference);
    return translatePaymentState(dto);
  }
}
~~~

Use Case đưa **payment ID thuộc ứng dụng**, adapter chuyển thành provider reference và trả lại kết quả nghiệp vụ. Đây là ví dụ về **Anti-Corruption Layer**: giữ ngôn ngữ và trạng thái của một hệ thống khác không lan vào lõi.

## 13. Khi nào nên có Anti-Corruption Layer riêng?

Một mapper nhỏ trong controller là đủ khi chỉ đổi tên trường. Nhưng khi một hệ thống ngoài có **khái niệm, vòng đời và quy tắc khác biệt**, việc chuyển đổi có thể là một cụm trách nhiệm đáng kể:

- Mỗi provider có bộ trạng thái, quy tắc retry và mã lỗi khác nhau.
- Một đối tượng ngoại vi có thể tương ứng nhiều đối tượng domain.
- Có đơn vị tiền, timezone, version schema hoặc ID cần đối chiếu.
- Một thao tác có thể yêu cầu nhiều lời gọi provider mới hoàn tất.
- Phải xử lý trường hợp producer gửi bản mới mà consumer chưa hiểu.

Trong những tình huống đó, adapter có thể chứa một **translator/anti-corruption submodule** gồm parser, validation, semantic mapping, error mapping và test contract. Không nên nhét mọi thứ vào một hàm `mapData()` quá dài.

~~~mermaid
flowchart LR
    UC["Use Case"] --> PORT["PaymentSettlementReader port"]
    AD["Provider Adapter"] --> PORT
    AD --> REF["Reference Mapper"]
    AD --> TRANS["Status Translator"]
    AD --> ERR["Provider Error Translator"]
    AD --> SDK["Provider SDK / API"]
~~~

**Anti-corruption** không có nghĩa chặn mọi dữ liệu bên ngoài. Nó là lớp giúp nội bộ **không phải chấp nhận khái niệm của provider như khái niệm miền**. Cấu trúc file có thể đơn giản hoặc phức tạp tùy độ khác biệt.

## 14. Xử lý enum, null, thời gian và số tiền khi translate

Những lỗi khó phát hiện thường không nằm ở tên field mà ở **giá trị có vẻ tương đương nhưng khác nghĩa**.

### Enum: không ép kiểu một cách mù quáng

~~~typescript
// PHẢN VÍ DỤ
const status = row.lifecycle_state as CourseStatus;
~~~

`as CourseStatus` chỉ giúp TypeScript tin vào kiểu đó, không kiểm tra dữ liệu runtime. Nếu DB chứa `"live_pending"`, Entity có thể nhận trạng thái không được hỗ trợ. Dùng translator có nhánh xử lý rõ và test giá trị không nhận diện.

### Null, absent và default

- SQL `NULL` có thể nghĩa là “không giới hạn chỗ”; JSON `null` có thể nghĩa “xóa giới hạn”; hai điều này **chỉ tương ứng nếu hợp đồng quy định**.
- Trường request **vắng mặt** trong PATCH thường có nghĩa không thay đổi, khác với `null` hoặc chuỗi rỗng.
- Tránh `value || default` khi `false` hoặc `0` là dữ liệu hợp lệ.
- Không đưa mặc định của schema cũ vào domain nếu chưa có migration rõ.

### Thời gian: instant khác local date

External API có thể trả `"2026-12-10T09:00:00+07:00"`; application có thể dùng epoch milliseconds UTC hoặc một Value Object thời gian. Adapter cần parse timezone rõ và từ chối chuỗi không hợp lệ.

Không chuyển thời gian bằng phương thức phụ thuộc timezone mặc định của server khi hợp đồng muốn một instant toàn cục. Nếu dữ liệu là **ngày học theo lịch** (chỉ ngày, không timezone), cũng không nên ép mọi thứ thành timestamp.

### Số tiền và đơn vị đo

Một provider có thể gửi amount dạng decimal string, còn domain dùng `Money` bằng integer minor units. Translator phải biết currency và quy tắc làm tròn. Không dùng số thực nhị phân để tính tiền một cách tùy tiện, không mặc định mọi currency có hai chữ số thập phân.

Cùng nguyên tắc áp dụng cho dung lượng bytes/KiB, độ dài mét/centimet, thời lượng giây/millisecond. **Đơn vị là một phần của contract**, không chỉ là chú thích.

### Ánh xạ không phải lúc nào cũng đảo ngược được

- Response DTO có thể bỏ trường nội bộ để tránh lộ dữ liệu.
- DB schema có thể gộp các trạng thái khác nhau vào một cột.
- Provider có thể chỉ cung cấp mã tổng quát thay vì lý do chi tiết.

Vì vậy không nên mặc định `toDomain(toExternal(x)) === x` với mọi model. Hãy phát biểu rõ **trường nào được giữ, trường nào bị bỏ, điều gì phải có khả năng round-trip**.

## 15. Đừng nhầm mapping với validation và chính sách miền

Ba trách nhiệm có thể cùng xuất hiện ở ranh giới, nhưng nên phân biệt.

| Trách nhiệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Parsing / validation giao thức** | Dữ liệu có đúng định dạng bên ngoài không? | JSON body là object, `courseId` là string |
| **Mapping / translation** | Biểu diễn này tương ứng khái niệm nào phía đích? | `"live"` từ DB → `PUBLISHED` |
| **Domain invariant / policy** | Giá trị/hoạt động có hợp lệ trong nghiệp vụ không? | `enrolledCount ≤ seatLimit`; Course chưa publish không được ghi danh |

Mapper có thể gọi domain factory để đảm bảo invariant, nhưng **không nên nhân bản toàn bộ quy tắc domain vào từng mapper**. Ví dụ SQL mapper có thể xác định `NULL → null`, còn `Course` kiểm tra giới hạn không nhỏ hơn số học viên đã ghi danh.

Ngược lại, domain không nên phụ thuộc vào database để hiểu “live” của cột SQL; translator giữ chi tiết đó ở vòng ngoài.

### Lỗi khi chuyển đổi phải có ngữ nghĩa

Một API client gửi body sai có thể nhận lỗi validation như HTTP 400. Nhưng database row đã persist sai **không nên được báo cho người dùng như thể họ nhập sai**. Provider trả enum chưa hỗ trợ cũng là vấn đề contract/integration, không phải nhất thiết là “thanh toán thất bại”.

Có thể phân biệt các loại:

- `InvalidRequestBody`: nguồn HTTP chưa đúng cấu trúc.
- `PersistenceContractError`: row không phù hợp schema/mapping đã công bố.
- `UnsupportedProviderState`: thay đổi hoặc sai lệch contract provider.
- `DomainInvariantViolation`: giá trị đã chuyển đổi không thỏa điều kiện của domain.

Adapter phía ngoài xử lý log, retry, cảnh báo và mapping status giao thức. Domain không nên import error của HTTP/SQL SDK.

## 16. Một Use Case, nhiều adapter: không cần một mapper “toàn năng”

Giả sử cùng Use Case xem khóa học được gọi từ:

1. HTTP GET, lấy `courseId` từ path.
2. CLI `course availability --id course-42`.
3. Message consumer nhận `CourseAvailabilityRequested`.

Mỗi adapter có cách parse khác nhau nhưng đều tạo `GetCourseAvailabilityInput`. Không cần tạo một `GlobalInputMapper` nhận mọi loại `HttpRequest | CliArgs | MessagePayload` và import tất cả thư viện giao thức vào application.

~~~mermaid
flowchart LR
    HTTP["HTTP mapper"] --> IN["GetCourseAvailabilityInput"]
    CLI["CLI mapper"] --> IN
    MSG["Message mapper"] --> IN
    IN --> UC["GetCourseAvailability"]
    UC --> OUT["GetCourseAvailabilityOutput"]
    OUT --> JSON["HTTP presenter"]
    OUT --> TEXT["CLI formatter"]
~~~

Nguyên tắc **Interface Segregation** cũng áp dụng ở đây: mỗi adapter chỉ nên biết những model, kiểu đầu vào và output nó thực sự sử dụng.

Nếu hai mapper ngoài có phần logic tương đồng, có thể chia sẻ một **pure helper** thuộc lớp chung được phép biết các kiểu đó, hoặc trích xuất quy tắc thực sự thuộc domain vào Value Object. Nhưng đừng tạo module dùng chung ở phía trong rồi bắt nó import HTTP request/SQL row chỉ để giảm vài dòng trùng lặp.

## 17. Sắp xếp mã nguồn và nơi đặt translator

Một cấu trúc minh họa:

~~~text
src/
  domain/
    Course.ts
  application/
    GetCourseAvailability.ts
    ports/
      PaymentSettlementReader.ts
  adapters/
    http/
      CourseAvailabilityController.ts
      CourseAvailabilityRequestMapper.ts
      CourseAvailabilityResponseMapper.ts
    persistence/
      SqlCourseReader.ts
      courseRowMapper.ts
      courseWriteMapper.ts
    payment/
      ProviderPaymentReader.ts
      PaymentProviderTranslator.ts
  main/
    compositionRoot.ts
~~~

Không nhất thiết dự án phải có một file riêng cho mỗi hàm map. **Vị trí theo quyền sở hữu quan trọng hơn cấu trúc thư mục.**

Các quy tắc import:

- `domain/Course.ts` không import bất cứ tệp nào trong `adapters/` hoặc `main/`.
- `application/GetCourseAvailability.ts` import domain và khai báo port; không import `SqlCourseRow` hay `HttpRequest`.
- `adapters/persistence/courseRowMapper.ts` import domain; được biết schema DB.
- `adapters/http/CourseAvailabilityResponseMapper.ts` import application output; được biết API contract.
- `adapters/payment/PaymentProviderTranslator.ts` import port application và provider DTO.
- `main/compositionRoot.ts` import implementation cụ thể và lắp ghép.

Composition root có thể là:

~~~typescript
// main/compositionRoot.ts — pseudocode minh họa wiring
const db = createSqlClient(configuration.database);

const reader = new SqlCourseReader(db);
const useCase = new GetCourseAvailability(reader);
const controller = new CourseAvailabilityController(useCase);

registerGetCourseAvailabilityRoute(httpRouter, controller);
~~~

Các hàm setup không được định nghĩa ở đoạn mã này là chi tiết framework minh họa. Việc khởi tạo ở composition root không biến mã application thành mã phụ thuộc SQL.

## 18. Kiểm thử mapper và translator độc lập

Một lợi ích của việc đặt phép chuyển đổi đúng nơi là có thể kiểm thử **ngữ nghĩa boundary** mà không cần khởi động toàn bộ hệ thống.

### 18.1. SQL row hợp lệ tạo đúng Course

~~~typescript
// tests/courseRowMapper.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import {
  rowToCourse,
  PersistenceContractError
} from "../adapters/persistence/courseRowMapper";

test("row live chuyển thành Course PUBLISHED", () => {
  const course = rowToCourse({
    course_id: "course-42",
    lifecycle_state: "live",
    seat_limit: 30,
    registered_count: 12
  });

  assert.equal(course.status, "PUBLISHED");
  assert.deepEqual(course.availability(), {
    kind: "AVAILABLE",
    seatsRemaining: 18
  });
});

test("row có enum mới không được giả thành DRAFT", () => {
  assert.throws(
    () => rowToCourse({
      course_id: "course-42",
      lifecycle_state: "under_review",
      seat_limit: null,
      registered_count: 0
    }),
    PersistenceContractError
  );
});
~~~

Test này bảo vệ quy tắc chuyển nghĩa của schema. Test adapter với DB thật vẫn cần thiết để xác nhận query, tên cột và type runtime của driver.

### 18.2. HTTP input từ chối sai kiểu

~~~typescript
// tests/CourseAvailabilityRequestMapper.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import {
  parseCourseAvailabilityRequest,
  toUseCaseInput
} from "../adapters/http/CourseAvailabilityRequestMapper";

test("HTTP input được parse rồi chuyển sang use case input", () => {
  const dto = parseCourseAvailabilityRequest({
    courseId: " course-42 "
  });

  assert.deepEqual(toUseCaseInput(dto), { courseId: "course-42" });
});

test("không ép courseId number thành string ngoài hợp đồng", () => {
  assert.throws(
    () => parseCourseAvailabilityRequest({ courseId: 42 }),
    /INVALID_COURSE_REQUEST/
  );
});
~~~

### 18.3. HTTP output không lộ field domain không cần thiết

~~~typescript
// tests/CourseAvailabilityResponseMapper.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import {
  toHttpResponse
} from "../adapters/http/CourseAvailabilityResponseMapper";

test("output FULL trở thành HTTP response đúng hợp đồng", () => {
  assert.deepEqual(toHttpResponse({
    courseId: "course-42",
    availability: "FULL",
    seatsRemaining: 0
  }), {
    courseId: "course-42",
    canEnroll: false,
    availabilityCode: "FULL",
    seatsRemaining: 0
  });
});
~~~

Không nên test “mapper nhận object A thì trả chính object A” khi hai mô hình có contract khác nhau. Test nên xác nhận **chuyển đổi có ý nghĩa, trường được phép công bố và hành vi khi dữ liệu bất thường**.

### 18.4. Provider translator xử lý trạng thái mới rõ ràng

~~~typescript
// tests/PaymentProviderTranslator.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import {
  translatePaymentState,
  UnsupportedProviderState
} from "../adapters/payment/PaymentProviderTranslator";

test("provider awaiting_review tương ứng PENDING", () => {
  const result = translatePaymentState({
    transaction_id: "provider-ref-1",
    state: "awaiting_review"
  });

  assert.deepEqual(result, {
    kind: "PENDING",
    externalReference: "provider-ref-1"
  });
});

test("provider status mới không trở thành CONFIRMED", () => {
  assert.throws(
    () => translatePaymentState({
      transaction_id: "provider-ref-2",
      state: "manual_review_extended"
    }),
    UnsupportedProviderState
  );
});
~~~

Unit test translator không chứng minh provider thực tế luôn dùng đúng các trạng thái đó. Cần **contract/integration test** với sandbox hoặc fixture được cập nhật từ hợp đồng provider để phát hiện thay đổi bên ngoài.

## 19. Kiểm tra Dependency Rule bằng quy tắc import

Một mapper đặt sai chỗ có thể gây phụ thuộc ngược mà test nghiệp vụ thông thường không phát hiện. Vì thế nên có **architecture test/lint rule** để kiểm tra hướng import.

Ví dụ quy tắc ở mức khái niệm:

~~~text
domain/
  ĐƯỢC  -> domain/
  CẤM   -> application/, adapters/, frameworks/, main/

application/
  ĐƯỢC  -> application/, domain/
  CẤM   -> adapters/, frameworks/, main/

adapters/
  ĐƯỢC  -> domain/, application/, adapter-local types

main/
  ĐƯỢC  -> application/, domain/, adapters/, frameworks/
~~~

Mã cấu hình linter cụ thể tùy dự án và công cụ, nhưng có thể thực thi bằng ESLint import restrictions, dependency-cruiser, ArchUnit hoặc các công cụ tương đương. Điều cần bảo vệ là **domain không import `SqlCourseRow` hoặc `EnrollHttpRequestDto`**.

Ngoài unit test, các loại test hữu ích gồm:

| Cấp kiểm thử | Kiểm chứng |
| --- | --- |
| **Mapper unit test** | Trường được chuyển đúng, kiểm tra null/enum/giới hạn |
| **Translator unit test** | Quyết định nghĩa, giá trị unknown, mất dữ liệu có chủ đích |
| **Adapter integration test** | Driver/SDK thật trả kiểu gì, query và serialization ra sao |
| **Use Case unit test với fake port** | Chính sách không cần DB/HTTP để chạy |
| **Consumer contract test** | Client vẫn hiểu response khi API version thay đổi |
| **Architecture test** | Không có chiều import từ lõi tới lớp ngoài |

Khi một database hoặc provider nâng version, integration/contract tests thường phát hiện vấn đề sớm hơn là chỉ chạy TypeScript compiler.

## 20. Refactor mã legacy: đưa mapper ra đúng phía

Một ứng dụng monolith lâu năm có thể có Entity tự chứa cả `fromRequest()`, `toPrismaRow()` và `toJson()`:

~~~typescript
// PHẢN VÍ DỤ
class Course {
  static fromHttpRequest(request: Express.Request) { /* ... */ }
  static fromPrismaRow(row: Prisma.CourseGetPayload<{}>) { /* ... */ }
  toApiResponse() { /* ... */ }
}
~~~

Course đã bị buộc biết HTTP và Prisma. Khi đổi API hoặc ORM, domain phải sửa dù quy tắc khóa học không đổi.

Lộ trình refactor theo từng bước:

1. **Nhận diện hai model ở mỗi ranh giới**: `HttpRequest → UseCaseInput`, `SqlRow → Course`, `UseCaseOutput → ResponseDto`.
2. **Xác nhận bên sở hữu model**: request/response thuộc API, row thuộc persistence, input/output thuộc application, invariant thuộc domain.
3. **Viết test ghi nhận hành vi cũ**: đặc biệt enum, null, timezone, money, trường nhạy cảm và dữ liệu cũ.
4. **Chuyển parsing HTTP ra controller/mapper**: giữ Use Case nhận input thuần.
5. **Chuyển SQL mapping ra persistence adapter**: domain chỉ nhận giá trị đã được chuyển và bảo vệ invariant.
6. **Chuyển presentation mapping ra output adapter**: không trả trực tiếp Entity từ controller.
7. **Đặt translator riêng cho provider có ngữ nghĩa khác biệt**, đồng thời xử lý unknown status an toàn.
8. **Cập nhật composition root và các import**, thêm architecture tests để không tái sinh chiều phụ thuộc sai.
9. **Giữ tương thích qua migration/contract tests** khi thay đổi schema/API hoặc module nghiệp vụ.

Không nhất thiết phải thay toàn bộ ORM hay chuyển ứng dụng sang microservices để sửa ranh giới. Việc **di chuyển đúng một mapper** có thể giảm coupling đáng kể nếu nó loại được import sai chiều.

### Không tạo mapper “thần kỳ” hoặc lớp dùng chung ở lõi

Một `GlobalMapper` import HTTP DTO, ORM Row, payment SDK, Entity và ViewModel để “map tất cả” thường trở thành nút phụ thuộc lớn. Càng nhiều kênh và schema thay đổi, nó càng khó kiểm thử và sửa độc lập.

Giải pháp tốt hơn thường là **mapper nhỏ theo từng ranh giới và từng lý do thay đổi**, đặt ở adapter sở hữu dữ liệu ngoài. Chỉ trích xuất hàm dùng chung khi thực sự có **ngữ nghĩa và quyền sở hữu chung**.

## 21. Các lỗi thiết kế thường gặp

| Dấu hiệu | Hậu quả | Điều chỉnh |
| --- | --- | --- |
| Entity có `toSqlRow()`/`fromHttpBody()` | Domain phụ thuộc schema và giao thức | Đưa mapper sang persistence/HTTP adapter |
| Use Case import ORM model | Thay ORM ảnh hưởng ứng dụng | Port trả Entity/DTO phía trong |
| Application trả `Express.Response` | Chính sách gắn HTTP | Use Case Output thuần, HTTP presenter format |
| Ép kiểu `as CourseStatus` từ DB row | Enum lạ lọt vào domain | Translator kiểm tra runtime và báo lỗi contract |
| Bắt mọi lỗi provider rồi map sang `DECLINED` | Sai trạng thái thanh toán | Phân biệt unknown/technical failure |
| `Object.assign(entity, request.body)` | Mass assignment, bypass invariant | Input mapping allowlist, Entity method có tên |
| Dùng `value || default` tùy tiện | Mất `false`/`0`, đổi ý nghĩa PATCH | Kiểm tra absent/null/falsy theo contract |
| Dùng chung DTO cho API và DB vì cùng field | Coupling schema/API và rò thông tin | Tách ownership, map tại boundary |
| Dùng string timestamp không timezone | Sai thời điểm khi đổi môi trường | Parse rõ instant/local date và offset |
| Chuyển tiền bằng float thiếu quy tắc | Mất độ chính xác/đơn vị | Value Object/decimal/minor units có contract |
| Tự thêm enum mới vào domain theo provider | Miền bị provider dẫn dắt | Anti-corruption translator, quyết định nghĩa |
| Tạo mapper một-đến-một cho mọi class dù không có boundary | Overengineering | Tách khi có trách nhiệm hoặc lý do đổi độc lập |

**Không có quy tắc “mapper luôn phải là class”.** Một hàm thuần, một factory hoặc một method của adapter đều có thể đúng. Vấn đề cốt lõi là **phía nào được quyền biết cả hai loại dữ liệu** và ai bảo vệ ngữ nghĩa.

## 22. Checklist khi thiết kế và review

- [ ] Xác định rõ source model và target model trước khi viết mapper.
- [ ] Biết owner của từng model: domain, application, API, database hay provider.
- [ ] Mapper được đặt ở phía **được phép phụ thuộc vào cả hai model**.
- [ ] Không có import ngược từ Entity/Use Case sang HTTP, ORM hoặc provider SDK.
- [ ] Mapping chỉ thực hiện chuyển đổi được phép; không âm thầm tạo chính sách mới.
- [ ] Translator chuyển **ngữ nghĩa**, không chỉ đổi tên field hoặc ép enum.
- [ ] Có xử lý trường thiếu, `null`, `false`, `0`, unknown enum và dữ liệu legacy nếu liên quan.
- [ ] Domain factory/Entity kiểm tra invariant sau khi chuyển dữ liệu ngoài.
- [ ] Response DTO chỉ chứa những trường consumer được phép xem.
- [ ] Không dùng `Object.assign()` dữ liệu input trực tiếp vào Entity.
- [ ] Rõ đơn vị tiền, timezone, độ chính xác, định dạng ID và version schema.
- [ ] Trường hợp không tương thích không bị giả thành thành công.
- [ ] Có unit test cho mapper/translator và integration/contract test khi hệ ngoài thay đổi.
- [ ] Composition root là nơi lắp adapter cụ thể, không phải Use Case.
- [ ] Architecture test có thể phát hiện import ngược khi refactor sau này.

## 23. Bài tập vận dụng

**Tình huống A.** `Course` có phương thức `toPrisma()` trả một object chứa tên cột và enum của ORM. Vì sao cách này gây rủi ro, nên chuyển đi đâu?

*Gợi ý:* Domain phải biết ORM và schema. Đưa hàm sang persistence adapter, nơi đã biết cả Entity lẫn dữ liệu lưu trữ.

**Tình huống B.** HTTP controller có `GetCourseAvailabilityOutput` và cần đổi thành JSON có `availabilityCode: "OPEN"`. Phép đổi nên nằm ở Use Case hay HTTP presenter?

*Đáp án:* HTTP presenter/response mapper, vì mã `OPEN` là hợp đồng công khai của API trong ví dụ; Use Case có kết quả ứng dụng độc lập transport.

**Tình huống C.** Provider thanh toán thêm trạng thái `"risk_review"` mà translator chưa hỗ trợ. Có nên coi đó là `DECLINED` để hệ thống không lỗi?

*Đáp án:* Không. Có thể dẫn đến từ chối hoặc hoàn tiền sai. Nên biểu diễn trạng thái chưa xác định/lỗi contract, theo dõi và xác minh ý nghĩa mới trước khi ánh xạ.

**Tình huống D.** SQL Row dùng `seat_limit = NULL` cho “không giới hạn”. Domain dùng `seatLimit: number | null` cũng với nghĩa đó. Có nên cho Entity import type Row để lấy `NULL`?

*Đáp án:* Không. Mapper tại persistence adapter chuyển Row thành Domain. Việc cả hai dùng `null` trong TypeScript không làm chúng cùng quyền sở hữu.

**Tình huống E.** Một Use Case cần chuyển Entity Course thành Output Model chỉ gồm course ID và trạng thái khả dụng. Bắt buộc đưa phép chuyển đổi sang adapter ngoài không?

*Đáp án:* Không. Cả Entity và Output Model thuộc phía trong; Use Case có thể tạo output. Chỉ phần chuyển sang JSON/GraphQL/CLI cụ thể nên ở adapter của kênh tương ứng.

**Tình huống F.** Một hàm trong `application/sharedMapper.ts` import `Stripe.Transaction` rồi trả `PaymentState`. Điều gì sai về Dependency Rule?

*Đáp án:* Application biết SDK provider. Đặt translator trong payment integration adapter, triển khai output port do phía trong sở hữu.

**Tình huống G.** Mapper DB đọc một row với `registered_count = -1` nhưng trả Course như bình thường để “không làm crash API”. Có phù hợp không?

*Đáp án:* Không. Đây là dữ liệu vi phạm invariant. Cần phát hiện, xử lý lỗi/migration hoặc quarantine; không tạo Entity có trạng thái sai và không tự sửa dữ liệu nghiệp vụ mà chưa có chính sách.

**Tình huống H.** Nhiều kênh HTTP, CLI và message đều tạo cùng Use Case Input. Có nên bắt mọi kênh phụ thuộc HTTP Request DTO để không viết mapper trùng nhau?

*Đáp án:* Không. Mỗi adapter nên chuyển dữ liệu của mình sang input application. Nếu chia sẻ logic, chia sẻ hàm thuần không gắn HTTP hoặc trích xuất quy tắc thật sự thuộc domain.

**Tình huống I.** Mapper đổi `"2026-12-10"` thành `new Date("2026-12-10")`. Điều gì cần xác định trước?

*Gợi ý:* Đây là ngày lịch hay thời điểm UTC? Có timezone hay không? Nếu chỉ là ngày học theo lịch địa phương, không nên tự biến thành một instant chỉ vì JavaScript có `Date`.

## 24. Tổng kết

**Đặt mapper và translator tại phía biết các model cần chuyển đổi** là một cách thực hành trực tiếp của **Dependency Rule**:

- **HTTP input adapter** biết Request DTO và Use Case Input, nên chuyển dữ liệu request thành ý định ứng dụng tại đây.
- **Persistence adapter** biết database row/ORM model và Entity/port, nên mapping đọc/ghi thuộc nơi này.
- **Integration adapter** biết SDK/provider DTO và hợp đồng application, nên translator ngữ nghĩa thuộc nơi này; khi khác biệt lớn có thể hình thành Anti-Corruption Layer.
- **Output adapter/presenter** biết Use Case Output và response của kênh, nên xử lý định dạng, version và dữ liệu được phép công bố.
- **Use Case/Domain** vẫn có thể tạo/chuyển đổi dữ liệu **nội bộ** do chính nó sở hữu, không nhất thiết đẩy mọi ánh xạ ra adapter.
- **Mapper** xử lý cấu trúc; **translator** phải giữ đúng ngữ nghĩa, đặc biệt với enum, null, thời gian, tiền tệ và dữ liệu từ hệ thống khác.
- **Kiểm thử mapper, translator và hướng import** là cách bảo vệ ranh giới trước thay đổi schema/API/SDK.

Trước khi viết một hàm chuyển đổi, hãy hỏi: **“Ai sở hữu mô hình nguồn, ai sở hữu mô hình đích, và đặt hàm này ở đâu để mã nguồn phía trong không phải biết chi tiết của phía ngoài?”** Câu trả lời chính là điểm bắt đầu để một adapter giữ được vai trò cách ly thay đổi.
