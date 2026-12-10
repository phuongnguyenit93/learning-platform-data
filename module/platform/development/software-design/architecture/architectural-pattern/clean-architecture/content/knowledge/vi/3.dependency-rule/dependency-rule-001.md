# Quy tắc phụ thuộc mã nguồn luôn hướng về các chính sách phía trong

Trong **Clean Architecture**, chính sách nghiệp vụ là trọng tâm; giao diện, cơ sở dữ liệu và framework là các cơ chế triển khai có thể được thay đổi. **Dependency Rule** quy định cách tổ chức quan hệ giữa những phần này để thay đổi công nghệ không lan vào mã nghiệp vụ.

> **Các phụ thuộc mã nguồn phải hướng vào phía trong, đến những chính sách cấp cao hơn. Mã ở vòng trong không được biết tên, kiểu dữ liệu hoặc chi tiết triển khai chỉ được định nghĩa ở vòng ngoài.**

Bài thuộc chương **Dependency Rule** của module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. Phạm vi module là áp dụng Clean Architecture để tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework; thiết kế Entity, Use Case, boundary, adapter, composition root và kiểm thử phụ thuộc để hệ thống dễ thay đổi.

**Điểm quan trọng nhất:** “Hướng vào trong” nói về **phụ thuộc mã nguồn** (source-code dependency), không nhất thiết là hướng lời gọi lúc chương trình thực thi.

## 1. Xác định “phía trong” và “phía ngoài”

Clean Architecture thường mô tả bốn nhóm trách nhiệm, từ trong ra ngoài:

| Nhóm | Vai trò | Ví dụ của nền tảng học trực tuyến |
| --- | --- | --- |
| **Entities** | Bất biến và quy tắc nghiệp vụ cốt lõi | Khóa học đóng không nhận ghi danh |
| **Use Cases** | Chính sách ứng dụng điều phối một mục tiêu | Ghi danh người học vào khóa học |
| **Interface Adapters** | Chuyển đổi dữ liệu, lời gọi qua ranh giới | HTTP controller, presenter, SQL repository |
| **Frameworks & Drivers** | Cơ chế chạy và kết nối công nghệ | Express/Fastify, ORM, PostgreSQL, UI framework |

~~~mermaid
flowchart TB
    F["Frameworks & Drivers<br/>Web framework, ORM, DB, UI"]
    A["Interface Adapters<br/>Controllers, presenters, gateways"]
    U["Use Cases<br/>Application policies, input/output ports"]
    E["Entities<br/>Business policies"]
    F -->|"phụ thuộc mã nguồn"| A
    A -->|"phụ thuộc mã nguồn"| U
    U -->|"phụ thuộc mã nguồn"| E
~~~

Mũi tên trong sơ đồ chỉ **hướng phụ thuộc mã nguồn**. Không có quy định rằng mọi lời gọi runtime phải đi theo đúng những mũi tên này; cũng không bắt buộc mỗi nhóm nằm trong một thư mục, package hoặc service riêng. Một adapter có thể tham chiếu thẳng tới Entity nếu đó là nhu cầu hợp lý của nó, vì hướng vẫn đi từ ngoài vào trong.

“Chính sách” là quyết định hệ thống phải xử lý đúng ra sao; “cơ chế” là cách hiện thực những quyết định đó. Ví dụ, “khóa học đã đóng thì không cho ghi danh” là chính sách; “cờ khóa học được lưu trong cột nào” là chi tiết lưu trữ.

## 2. Dependency Rule áp dụng ở cấp mã nguồn

Một module phụ thuộc mã nguồn vào module khác khi việc hiểu, biên dịch, kiểm tra kiểu hoặc liên kết mã của nó cần các định nghĩa trong module kia. Các dấu hiệu thường gặp:

- `import` hoặc `require` class, function, interface, type, constant.
- Kế thừa một base class hoặc triển khai một interface do module khác định nghĩa.
- Để đối tượng của thư viện ngoài xuất hiện trong tham số, kết quả, DTO hoặc exception.
- Sử dụng annotation/decorator hay khởi tạo driver/framework cụ thể trong code của vòng trong.
- Phụ thuộc gián tiếp thông qua package dùng chung, re-export hoặc alias.

**Chỉ import một kiểu vẫn là phụ thuộc mã nguồn.** Chẳng hạn Use Case nhận kiểu do ORM tạo ra thì nó vẫn biết cấu trúc ORM dù không tự gọi SQL.

~~~typescript
// application/EnrollStudent.ts — VI PHẠM
import type { EnrollmentRow } from "../adapters/persistence/types";

export function enroll(input: EnrollmentRow) {
  // Quy trình ứng dụng phụ thuộc schema lưu trữ.
}
~~~

Thay vào đó, application sở hữu hợp đồng đầu vào, còn adapter chuyển dữ liệu vào hợp đồng đó:

~~~typescript
// application/contracts.ts
export type EnrollCommand = {
  studentId: string;
  courseId: string;
};

// adapters/persistence/mappers.ts
import type { EnrollCommand } from "../../application/contracts";

type EnrollmentRow = {
  student_id: string;
  course_id: string;
};

export function rowToCommand(row: EnrollmentRow): EnrollCommand {
  return {
    studentId: row.student_id,
    courseId: row.course_id
  };
}
~~~

Đây là ví dụ mô tả **chiều sở hữu kiểu dữ liệu**. Trong hệ thống thực, không nhất thiết phải ánh xạ row thành command; điều cần giữ là dữ liệu từ hệ thống ngoài được chuyển về định dạng do chính sách phía trong định nghĩa.

Dependency Rule không chỉ cấm lệnh import sai. Nếu Use Case trả về object chuyên dụng của HTTP, tự đọc session của framework, hoặc yêu cầu `Prisma.TransactionClient` làm tham số, nó đang tiếp nhận kiến thức của vòng ngoài và làm ranh giới kém bền vững.

## 3. Đọc đồ thị phụ thuộc qua cấu trúc dự án

Một cách tổ chức minh họa:

~~~text
src/
  domain/
    Course.ts
  application/
    EnrollStudent.ts
    ports/
      CourseStore.ts
      EnrollmentStore.ts
  adapters/
    http/
      EnrollController.ts
    persistence/
      SqlCourseStore.ts
      SqlEnrollmentStore.ts
  main/
    bootstrap.ts
~~~

Các import theo đúng Dependency Rule:

~~~text
adapters/http/EnrollController.ts --------> application/EnrollStudent.ts
adapters/persistence/SqlCourseStore.ts ---> application/ports/CourseStore.ts
adapters/persistence/SqlCourseStore.ts ---> domain/Course.ts
application/EnrollStudent.ts -------------> domain/Course.ts
application/EnrollStudent.ts -------------> application/ports/*
main/bootstrap.ts ------------------------> application/* + adapters/*
~~~

Những import ngược cần tránh:

~~~text
domain/Course.ts                  -X-> application/EnrollStudent.ts
domain/Course.ts                  -X-> adapters/persistence/SqlCourseStore.ts
application/EnrollStudent.ts     -X-> adapters/persistence/SqlCourseStore.ts
application/EnrollStudent.ts     -X-> main/bootstrap.ts
application/EnrollStudent.ts     -X-> HTTP/ORM-specific types
~~~

Ký hiệu `-X->` thể hiện hướng phụ thuộc bị cấm. “Bên trong” là **vai trò kiến trúc**, không phải tên hay độ sâu của thư mục. Dù đặt tất cả trong `src/core/`, Use Case vẫn vi phạm nếu import PostgreSQL driver trực tiếp.

## 4. Nghịch lý bề ngoài: Use Case gọi database ra sao?

Use Case cần đọc và lưu dữ liệu, tức là một lời gọi lúc chạy sẽ phải đi đến cơ sở dữ liệu ở vòng ngoài. Giải pháp là **Dependency Inversion**: Use Case phụ thuộc vào **abstraction/port thuộc phía trong**, còn adapter phía ngoài triển khai port ấy.

~~~mermaid
flowchart LR
    U["EnrollStudent<br/>Use Case"] -->|"sử dụng"| P["CourseStore<br/>Port do application sở hữu"]
    S["SqlCourseStore<br/>Adapter"] -->|"implements"| P
    S -->|"query"| D[("PostgreSQL")]
    B["Composition root"] --> U
    B --> S
~~~

Trong sơ đồ, mũi tên từ `EnrollStudent` đến `CourseStore` là phụ thuộc **trong cùng lớp application**. Mũi tên từ `SqlCourseStore` đến port đi **từ ngoài vào trong**. Không có mũi tên import từ Use Case đến SQL adapter.

### 4.1. Entity giữ quy tắc nghiệp vụ

~~~typescript
// domain/Course.ts
export class CourseClosedError extends Error {
  constructor() {
    super("COURSE_CLOSED");
  }
}

export class Course {
  constructor(
    readonly id: string,
    private readonly enrollmentOpen: boolean
  ) {}

  ensureEnrollmentOpen(): void {
    if (!this.enrollmentOpen) {
      throw new CourseClosedError();
    }
  }
}
~~~

Không có HTTP, ORM hay định dạng bảng trong Entity. Cùng quy tắc này vẫn áp dụng khi người học ghi danh bằng web, ứng dụng điện thoại hoặc một job tự động.

### 4.2. Use Case sở hữu nhu cầu và hợp đồng

~~~typescript
// application/EnrollStudent.ts
import { Course } from "../domain/Course";

export interface CourseStore {
  findById(courseId: string): Promise<Course | null>;
}

export interface EnrollmentStore {
  exists(studentId: string, courseId: string): Promise<boolean>;
  save(studentId: string, courseId: string): Promise<void>;
}

export type EnrollCommand = {
  studentId: string;
  courseId: string;
};

export type EnrollResult = {
  studentId: string;
  courseId: string;
  status: "ENROLLED";
};

export class EnrollStudent {
  constructor(
    private readonly courses: CourseStore,
    private readonly enrollments: EnrollmentStore
  ) {}

  async execute(input: EnrollCommand): Promise<EnrollResult> {
    if (!input.studentId.trim() || !input.courseId.trim()) {
      throw new Error("INVALID_ENROLL_COMMAND");
    }

    const course = await this.courses.findById(input.courseId);
    if (!course) throw new Error("COURSE_NOT_FOUND");

    course.ensureEnrollmentOpen();

    if (await this.enrollments.exists(input.studentId, input.courseId)) {
      throw new Error("ALREADY_ENROLLED");
    }

    await this.enrollments.save(input.studentId, input.courseId);

    return {
      studentId: input.studentId,
      courseId: input.courseId,
      status: "ENROLLED"
    };
  }
}
~~~

`CourseStore` và `EnrollmentStore` là **output ports**. Chúng diễn tả khả năng mà quy trình cần, không buộc Use Case biết dữ liệu đặt ở đâu. Các kiểu `EnrollCommand` và `EnrollResult` cũng thuộc ngôn ngữ ứng dụng thay vì ngôn ngữ HTTP hoặc ORM.

Để ví dụ gọn, các port nằm cùng file với Use Case. Trong dự án lớn, có thể chuyển chúng sang `application/ports/`, miễn quyền sở hữu vẫn thuộc lớp trong.

### 4.3. Adapter bên ngoài triển khai port

~~~typescript
// adapters/persistence/SqlCourseStore.ts
import { Course } from "../../domain/Course";
import { CourseStore } from "../../application/EnrollStudent";

type CourseRow = {
  id: string;
  enrollment_open: boolean;
};

export interface QueryClient {
  query(
    sql: string,
    params: readonly unknown[]
  ): Promise<{ rows: CourseRow[] }>;
}

export class SqlCourseStore implements CourseStore {
  constructor(private readonly client: QueryClient) {}

  async findById(courseId: string): Promise<Course | null> {
    const result = await this.client.query(
      "SELECT id, enrollment_open FROM courses WHERE id = $1",
      [courseId]
    );
    const row = result.rows[0];
    return row ? new Course(row.id, row.enrollment_open) : null;
  }
}
~~~

Adapter biết SQL và port ở application; nó chuyển row thành Entity. `QueryClient` là giao diện giản lược cho mục đích trình bày, có thể thay bằng API đúng của driver khi xây dựng dự án thực.

Có thể viết `ApiCourseStore` truy vấn một dịch vụ ngoài hoặc `InMemoryCourseStore` dùng cho thử nghiệm. Tất cả triển khai cùng một port, còn `EnrollStudent` không cần thay đổi vì phương thức lưu trữ đã đổi.

### 4.4. Composition root lắp ghép implementation

~~~typescript
// main/bootstrap.ts — mã giả minh họa điểm lắp ghép
const db = createDatabaseConnection(settings.databaseUrl);
const courses = new SqlCourseStore(db);
const enrollments = new SqlEnrollmentStore(db);

const useCase = new EnrollStudent(courses, enrollments);
const controller = new EnrollHttpController(useCase);

registerEnrollRoute(httpServer, controller);
~~~

Các hàm `createDatabaseConnection`, `registerEnrollRoute` và các lớp adapter còn lại là **placeholder**, cần hiện thực theo stack của dự án. Điểm quan trọng: composition root ở vòng ngoài được phép import và kết nối các implementation; Use Case không biết composition root hay cách tạo đối tượng cụ thể.

## 5. Hướng phụ thuộc mã nguồn khác hướng luồng thực thi

Nếu nhìn vào call stack, Use Case có vẻ “gọi ra ngoài” qua repository. Điều này **không phá Dependency Rule**, vì hướng lời gọi runtime được giải quyết qua interface và dependency injection.

~~~mermaid
sequenceDiagram
    participant C as HTTP Controller
    participant U as EnrollStudent (Use Case)
    participant P as CourseStore (Port)
    participant S as SqlCourseStore (Adapter)
    participant D as PostgreSQL
    C->>U: execute(EnrollCommand)
    U->>P: findById(courseId)
    P->>S: dispatch đến implementation
    S->>D: SELECT ...
    D-->>S: CourseRow
    S-->>P: Course
    P-->>U: Course
    U-->>C: EnrollResult
~~~

Bảng phân biệt:

| Loại quan hệ | Thời điểm | Trong ví dụ | Có bắt buộc hướng vào trong? |
| --- | --- | --- | --- |
| **Phụ thuộc mã nguồn** | Khi viết/biên dịch/kiểm tra kiểu | SQL adapter import `CourseStore`; Use Case import `Course` | **Có** |
| **Lời gọi runtime** | Khi chương trình đang thực thi | Use Case gọi interface, SQL adapter thực hiện truy vấn | **Không** |
| **Dòng dữ liệu** | Khi input/output được truyền qua boundary | Database row → Entity → EnrollResult → HTTP JSON | **Không**; nhưng kiểu qua boundary phải phù hợp |
| **Quan hệ khởi tạo** | Khi khởi động hoặc ghép hệ thống | Bootstrap tạo adapter rồi inject vào Use Case | Composition root ở vòng ngoài sở hữu |

Một sơ đồ kiến trúc chỉ vẽ mũi tên lời gọi có thể làm người đọc hiểu sai về Dependency Rule. Khi đánh giá, phải hỏi rõ mũi tên đang biểu diễn **import**, **call**, **data flow** hay **object creation**.

## 6. Ai nên sở hữu interface?

Một sai lầm khá phổ biến là đặt interface bên trong package infrastructure rồi lập luận rằng Use Case “chỉ phụ thuộc abstraction”:

~~~typescript
// application/EnrollStudent.ts — vẫn VI PHẠM
import { ICourseRepository } from "../infrastructure/database/ICourseRepository";
~~~

`ICourseRepository` là interface, nhưng **định nghĩa của nó thuộc phía ngoài**. Application phải biết đường dẫn infrastructure, nên chiều phụ thuộc vẫn sai.

Cách tổ chức tốt hơn:

~~~text
application/ports/CourseStore.ts
        ^                 ^
        |                 |
application/EnrollStudent  adapters/persistence/SqlCourseStore
~~~

Hợp đồng phải diễn tả **điều phía trong cần**. Không phải tất cả interface đều phải nằm ở domain hoặc application:

- Use Case cần gửi email, lưu thông tin, xem thời gian, nhận thanh toán → có thể định nghĩa output port tại application.
- Một quy tắc miền cần abstraction ổn định, độc lập use case → cân nhắc đặt ở domain.
- Adapter cần giao tiếp với thư viện hoặc driver và interface đó không có ý nghĩa với Use Case → có thể giữ interface bên trong adapter.
- Input boundary giữa controller và Use Case cũng phải thể hiện hợp đồng phía trong; controller là phía gọi và chuyển dữ liệu đến nó.

Không nên để port ở phía trong có tên phương thức và kiểu dữ liệu chỉ phục vụ framework: ví dụ `saveWithPrismaTransaction(tx: Prisma.TransactionClient)` là abstraction chưa đúng, dù được đặt trong thư mục `ports`.

## 7. Truyền dữ liệu qua ranh giới mà không làm rò rỉ công nghệ

Controller, presenter và gateway chuyển đổi dữ liệu qua ranh giới. Những kiểu được truyền vào Use Case nên thể hiện **ngữ nghĩa của ứng dụng**, không phải cấu trúc của phía ngoài.

| Dữ liệu qua boundary | Phù hợp với lớp trong? | Giải thích |
| --- | --- | --- |
| `{ studentId: string, courseId: string }` | Có | Input nghiệp vụ đơn giản |
| `EnrollResult` thuộc application | Có | Output độc lập kênh hiển thị |
| `Express.Request` | Không | Cột chặt Use Case vào web framework |
| ORM-generated `EnrollmentRow` | Không | Rò rỉ schema lưu trữ |
| `Prisma.TransactionClient` trong chữ ký Use Case | Không | Rò rỉ transaction API của ORM |
| Value object của domain | Có | Quy tắc và dữ liệu thuộc phía trong |

Ví dụ, HTTP controller có thể chuyển request body thành `EnrollCommand`. Presenter chuyển `EnrollResult` thành JSON, HTML hoặc view model. Gateway chuyển database row thành `Course`, không buộc `Course` phải biết tên cột.

Không phải mọi dữ liệu đi qua ranh giới đều cần một DTO riêng. Hãy thêm kiểu/adapter khi nó làm rõ hợp đồng và bảo vệ chính sách trước một chi tiết bên ngoài có khả năng thay đổi.

## 8. Vi phạm phổ biến và hậu quả

### 8.1. Use Case tạo ORM client

~~~typescript
// application/EnrollStudent.ts — VI PHẠM
import { PrismaClient } from "@prisma/client";

export async function enrollStudent(studentId: string, courseId: string) {
  const prisma = new PrismaClient();
  return prisma.enrollment.create({
    data: { studentId, courseId }
  });
}
~~~

Use Case biết ORM, bảng lưu trữ và cách lưu; thay ORM có thể làm nó phải đổi. Sửa bằng output port `EnrollmentStore` do application sở hữu và inject implementation từ ngoài.

### 8.2. Domain chứa decorator của persistence

~~~typescript
// domain/Course.ts — ví dụ coupling không mong muốn
@DatabaseEntity()
export class Course {
  @DatabaseColumn()
  enrollmentOpen!: boolean;
}
~~~

Decorator chỉ là ký hiệu minh họa. Theo Dependency Rule nghiêm ngặt, domain không nên cần metadata riêng của ORM. Nếu ORM và Entity đang dùng chung class và gây khó đổi framework, tách persistence model ở adapter và mapping sang Entity thuần.

### 8.3. Controller quyết định nghiệp vụ

~~~typescript
// adapters/http/EnrollController.ts — VI PHẠM về trách nhiệm
if (!dbCourse.enrollment_open) {
  return response.status(409).json({ error: "COURSE_CLOSED" });
}
~~~

Nếu cùng nghiệp vụ được truy cập bằng CLI hoặc message consumer, quy tắc sẽ bị sao chép. Entity nên quyết định tính hợp lệ; Use Case điều phối; controller chỉ dịch kết quả/lỗi sang HTTP.

### 8.4. Vòng phụ thuộc quay ra ngoài

~~~text
application/EnrollStudent --> domain/Course
domain/Course             --> application/EnrollStudent  (SAI)
~~~

Đây là một phụ thuộc ngược dù không liên quan database. Phải phân tích lại quan hệ trách nhiệm để domain độc lập với quy trình application.

### 8.5. “Common” chứa cả framework và domain

~~~text
domain/Course --> shared/types
shared/types  --> adapters/http/types
~~~

Nhìn trực tiếp, domain chỉ import `shared/types`; nhưng theo đường truyền tiếp, nó vẫn kéo kiểu HTTP vào domain. Kiểm tra kiến trúc phải xem **phụ thuộc bắc cầu**, không chỉ một import ngay sát.

## 9. Tác động khi thay đổi yêu cầu hoặc công nghệ

| Thay đổi | Nơi thường cần sửa | Nơi nên ổn định nếu hợp đồng không đổi |
| --- | --- | --- |
| Express → Fastify | HTTP integration, wiring, đôi khi controller | Entity, Use Case |
| PostgreSQL → cơ sở dữ liệu tài liệu | Persistence adapter, mapping, composition root | Chính sách ghi danh |
| Web UI đổi định dạng ngày | Presenter, view model | Entity, Use Case |
| Quy tắc “khóa học đóng không ghi danh” | Entity/domain policy, kiểm thử liên quan | HTTP framework, driver SQL |
| Thêm quy trình phê duyệt trước khi ghi danh | Use Case; có thể thêm port và adapter | Những driver không liên quan |

Đây là **lợi ích kỳ vọng**, không phải lời hứa rằng vòng trong tuyệt đối không bao giờ đổi khi công nghệ đổi. Một công nghệ mới có thể thiếu khả năng giao dịch, tạo yêu cầu hiệu năng mới hoặc đòi hỏi điều chỉnh hợp đồng. Quy tắc giúp phân biệt **thay đổi nghiệp vụ thật** với **thay đổi cơ chế triển khai**.

## 10. Kiểm tra Dependency Rule trong codebase

Khi review hoặc tái cấu trúc, có thể kiểm tra theo trình tự:

1. **Phân loại module** thành domain, application, adapters, main/frameworks theo trách nhiệm thực tế.
2. **Dựng các cạnh phụ thuộc** từ import, export/re-export, interface, generic, decorator và dependency package.
3. **Xác minh hướng**: domain không import application/adapters/main; application không import adapters/main hoặc API framework; adapters có thể import application/domain; main lắp ghép các phần.
4. **Rà soát kiểu qua boundary**: có đưa request/response framework, model ORM hoặc transaction driver vào lõi không?
5. **Tự động hóa kiểm tra** bằng công cụ kiểm tra dependency graph/quy tắc import trong CI, bao gồm cả alias và import bắc cầu.
6. **Kiểm thử lõi độc lập**: Entity và Use Case cần chạy được mà không khởi động web server hay kết nối database.

Bảng kiểm tương ứng:

| Module | Được phép phụ thuộc chủ yếu vào | Không nên phụ thuộc vào |
| --- | --- | --- |
| **domain** | Chính sách miền, thư viện thuần không làm lộ công nghệ ngoài | application, adapters, HTTP, ORM |
| **application** | domain, contracts/ports application | adapters, main, framework/ORM types |
| **adapters** | application, domain, công cụ chuyển đổi và driver cần dùng | main/bootstrap như một dependency ngược |
| **main/frameworks** | Thành phần cần để chạy và lắp ghép | Không bị cấm import mã trong khi wiring |

Các giới hạn đường dẫn chỉ là một **phép kiểm gần đúng**; chúng không thay thế xem xét trách nhiệm. Chẳng hạn, Use Case tự dựng object JSON dành riêng cho HTTP có thể là coupling sai về ý nghĩa dù chưa import thư viện web.

Có thể mô tả một tập quy tắc kiến trúc trong tài liệu (đây là **pseudocode YAML**, không phải cấu hình chạy trực tiếp cho công cụ cụ thể):

~~~yaml
architecture:
  - from: src/domain/**
    forbid: [src/application/**, src/adapters/**, src/main/**]
  - from: src/application/**
    forbid: [src/adapters/**, src/main/**, orm-framework-types]
  - from: src/adapters/**
    forbid: [src/main/**]
~~~

Muốn áp dụng trong CI phải chuyển mô tả này thành cú pháp của công cụ kiểm tra import/dependency graph được chọn và điều chỉnh tên module theo codebase.

### Unit test cho Use Case bằng fake port

~~~typescript
// tests/EnrollStudent.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import { Course } from "../domain/Course";
import { EnrollStudent } from "../application/EnrollStudent";

test("khóa học đóng không lưu ghi danh", async () => {
  let saveCalled = false;

  const useCase = new EnrollStudent(
    { findById: async (id) => new Course(id, false) },
    {
      exists: async () => false,
      save: async () => { saveCalled = true; }
    }
  );

  await assert.rejects(
    useCase.execute({ studentId: "student-1", courseId: "course-1" }),
    /COURSE_CLOSED/
  );
  assert.equal(saveCalled, false);
});
~~~

Test này cho thấy Use Case không cần database thật. Nhưng **unit test không đủ để chứng minh mọi import đều đúng**; cần kết hợp với kiểm tra phụ thuộc tĩnh.

**Về tính nhất quán dữ liệu:** ví dụ `exists()` rồi `save()` ở phần trên chỉ minh họa ranh giới kiến trúc. Khi có hai yêu cầu đồng thời, cả hai có thể cùng thấy chưa ghi danh. Hệ thống thật cần unique constraint và/hoặc transaction, khóa hay cơ chế ghi nguyên tử tại adapter lưu trữ. Use Case cần nhận lỗi có ý nghĩa nghiệp vụ, không phụ thuộc trực tiếp vào mã lỗi SQL cụ thể.

## 11. Cách refactor một phụ thuộc sai

Giả sử service ghi danh hiện có các tác vụ:

~~~text
EnrollService
  ├─ parse HTTP request
  ├─ kiểm tra khóa học còn mở
  ├─ tạo ORM client và truy vấn courses
  ├─ kiểm tra ghi danh trùng
  ├─ insert enrollment
  └─ trả HTTP status
~~~

Tiến trình refactor:

1. Tách **quy tắc nghiệp vụ** “khóa học còn mở” vào Entity `Course`.
2. Tách **quy trình** tìm khóa học, kiểm tra trùng, ghi danh vào Use Case `EnrollStudent`.
3. Định nghĩa `EnrollCommand`, `EnrollResult` và output ports `CourseStore`, `EnrollmentStore` ở application.
4. Di chuyển SQL/ORM, mapping và thông tin transaction sang persistence adapter.
5. Di chuyển xử lý request và ánh xạ response/status sang HTTP adapter.
6. Tạo implementation và inject vào Use Case tại composition root.
7. Kiểm thử nghiệp vụ bằng fake ports; kiểm thử tích hợp adapter và khóa duy nhất trên database; chặn import sai trong CI.

Kết quả có thể đánh giá được: thay cơ chế lưu trữ chỉ cần adapter và wiring mới khi hợp đồng vẫn hợp lệ, còn quy tắc ghi danh nằm ở phần trong.

## 12. Câu hỏi tự kiểm tra

**Tình huống A.** `application/Checkout.ts` import interface `PaymentGateway` được khai báo trong `infrastructure/stripe/PaymentGateway.ts`. Vì đó là interface nên có tuân thủ Dependency Rule?

**Đáp án:** Chưa. Application vẫn phải biết một định nghĩa ở infrastructure. Nên đưa port thanh toán vào application và để adapter Stripe implement.

**Tình huống B.** Use Case gọi `emailSender.send()`; implementation chạy SMTP. Có vi phạm quy tắc vì runtime đi từ trong ra ngoài?

**Đáp án:** Không, nếu `emailSender` là port phía trong và Use Case không import SMTP client. Hướng lời gọi runtime khác hướng phụ thuộc mã nguồn.

**Tình huống C.** Composition root import `EnrollStudent` và `SqlCourseStore` để ghép chúng. Có sai vì một file tham chiếu nhiều nhóm không?

**Đáp án:** Không. Composition root thuộc vòng ngoài, có trách nhiệm biết và nối các thành phần. Sai sẽ là Use Case import composition root hoặc tự tạo SQL adapter.

**Tình huống D.** Đổi Express sang Fastify mà Entity/Use Case vẫn chạy, đã chứng minh hoàn toàn tuân thủ Dependency Rule?

**Đáp án:** Chưa. Đây là tín hiệu tốt nhưng vẫn cần kiểm tra import, kiểu xuất hiện ở boundary, phụ thuộc bắc cầu và trách nhiệm thực tế.

**Tình huống E.** Web framework yêu cầu truyền nguyên `Request` vào Use Case vì mã học viên nằm trong session. Nên thiết kế ra sao?

**Đáp án:** Controller/auth adapter lấy và xác thực mã học viên, chuyển thành `EnrollCommand` hoặc ngữ cảnh ứng dụng thuần. Không đưa `Request` framework vào Use Case.

## 13. Ghi nhớ

- **Dependency Rule kiểm soát phụ thuộc mã nguồn:** từ cơ chế ở ngoài đến chính sách ở trong.
- **Hướng import, hướng gọi runtime và hướng dữ liệu là những khái niệm khác nhau**; lời gọi runtime có thể đi ra ngoài qua port.
- **Phía trong sở hữu hợp đồng** mà nó cần; adapter ngoài triển khai hợp đồng; composition root lắp ghép.
- **Input, output và Entity** không nên mang kiểu đặc thù của HTTP, ORM hay database driver.
- **Kiểm tra cả import trực tiếp, bắc cầu và rò rỉ kiểu dữ liệu**; kiểm thử nghiệp vụ bằng fake port, kiểm thử driver bằng integration test.
- Mục tiêu là **bảo vệ chính sách nghiệp vụ trước thay đổi giao diện, cơ sở dữ liệu và framework**, qua đó làm hệ thống dễ sửa và kiểm thử hơn.

Khi nhìn vào một cạnh phụ thuộc, hãy hỏi: **“Phần nào là chính sách cần được bảo vệ, phần nào là cơ chế có thể thay, và hướng import có đang đi về phía chính sách không?”**
