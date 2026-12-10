# Độc lập với giao diện người dùng, cơ sở dữ liệu, framework và dịch vụ bên ngoài

## 1. Vì sao Clean Architecture đòi hỏi tính độc lập?

Trong một hệ thống, giao diện có thể chuyển từ web sang ứng dụng di động, cơ sở dữ liệu có thể đổi từ PostgreSQL sang một giải pháp khác, framework có thể nâng cấp phiên bản và nhà cung cấp dịch vụ ngoài có thể thay đổi API. Những quyết định đó thường biến động nhanh hơn **chính sách nghiệp vụ**: ai được đăng ký khóa học, khi nào một đơn hàng hợp lệ, cách tính số tiền phải thanh toán, điều kiện phê duyệt một yêu cầu.

**Clean Architecture** tổ chức hệ thống để phần chứa chính sách nghiệp vụ không phải thay đổi chỉ vì công nghệ thực thi ở bên ngoài thay đổi. Đây là hệ quả trực tiếp của **Dependency Rule (quy tắc phụ thuộc)**:

> Phụ thuộc trong mã nguồn phải hướng vào phía trong, về những thành phần chứa chính sách ổn định hơn. Thành phần ở phía trong không biết tên, kiểu dữ liệu, API hay chi tiết triển khai của thành phần ở phía ngoài.

Tính độc lập ở đây là **độc lập về thiết kế và phụ thuộc mã nguồn**, không có nghĩa ứng dụng chạy được mà không cần giao diện, nơi lưu dữ liệu hoặc hạ tầng. Hệ thống vẫn cần các công nghệ đó khi triển khai; chúng chỉ được kết nối ở lớp ngoài qua các **boundary (ranh giới)** rõ ràng.

Mục tiêu của bài học là giải thích cách tách **entity, use case, boundary, adapter và composition root** để có thể thay thế giao diện, hệ lưu trữ, framework hoặc dịch vụ tích hợp mà không viết lại quy tắc nghiệp vụ; đồng thời biết cách kiểm thử và phát hiện phụ thuộc đi sai hướng.

## 2. Ranh giới và hướng phụ thuộc

Một cách chia lớp thường gặp:

| Vùng | Trách nhiệm chính | Ví dụ trong nền tảng học tập |
| --- | --- | --- |
| **Entities / Domain** | Biểu diễn khái niệm, bất biến và quy tắc nghiệp vụ cốt lõi | `Course`, `Enrollment`, điều kiện khóa học cho phép đăng ký |
| **Use Cases / Application** | Điều phối một mục tiêu nghiệp vụ; định nghĩa các cổng cần dùng | `EnrollStudent`, `CourseRepository`, `StudentDirectory` |
| **Interface Adapters** | Chuyển đổi giữa dữ liệu bên ngoài và mô hình ứng dụng; hiện thực cổng | HTTP controller, Prisma repository, adapter gọi API học viên |
| **Frameworks & Drivers** | Công nghệ chạy thực tế | Express, PostgreSQL, Prisma, HTTP client, cấu hình triển khai |

Sơ đồ sau biểu diễn **hướng phụ thuộc của mã nguồn** (mũi tên `A → B` nghĩa là mã trong A được phép tham chiếu hoặc import B):

```mermaid
flowchart TB
    subgraph OUT["Lớp ngoài: framework và adapter"]
      UI["Express HTTP Controller"]
      DB["Prisma Enrollment Repository"]
      EXT["HTTP Student Directory Adapter"]
      ROOT["Composition Root"]
    end
    subgraph APP["Application"]
      UC["EnrollStudent Use Case"]
      PORT["Repository / Directory Ports"]
    end
    subgraph DOM["Domain"]
      ENTITY["Course / Enrollment / Business Rules"]
    end
    UI --> UC
    DB --> PORT
    EXT --> PORT
    ROOT --> UI
    ROOT --> DB
    ROOT --> EXT
    ROOT --> UC
    UC --> PORT
    UC --> ENTITY
    PORT --> ENTITY
```

Tại thời điểm chạy, `EnrollStudent` có thể **gọi** phương thức `repository.save()`. Tuy nhiên, lớp `EnrollStudent` chỉ phụ thuộc vào **interface** `EnrollmentRepository` nằm trong Application, còn lớp Prisma cụ thể phụ thuộc ngược vào interface đó. Vì vậy, **hướng gọi lúc chạy** và **hướng phụ thuộc mã nguồn** không nhất thiết trùng nhau. Cơ chế này gọi là *Dependency Inversion*.

Một ranh giới tốt có ba đặc điểm:

1. Phía trong quyết định **cần làm gì và theo quy tắc nào**; phía ngoài quyết định **làm việc đó bằng công nghệ gì**.
2. Dữ liệu đi qua ranh giới dùng kiểu do phía trong sở hữu hoặc kiểu đơn giản (string, number, đối tượng thuần), không mang theo đối tượng `Request`, ORM entity hay SDK response của bên ngoài.
3. Lớp ngoài có thể bị thay thế hoặc kiểm thử riêng mà không khiến các quy tắc nghiệp vụ bị viết lại.

## 3. Bốn loại độc lập quan trọng

### 3.1. Độc lập với giao diện người dùng

Use case **không biết** người dùng thao tác bằng nút bấm, biểu mẫu web, lệnh CLI, mobile app hay một tác vụ chạy theo lịch. Tất cả chỉ truyền yêu cầu qua **input boundary** (ví dụ `execute(input)`) và nhận dữ liệu kết quả qua **output boundary** (đối tượng kết quả hoặc một output port).

Ví dụ: hành động “đăng ký học viên vào khóa học” có thể bắt đầu từ `POST /enrollments`, màn hình ứng dụng di động hoặc lệnh của quản trị viên. Điều kiện “khóa học phải mở” nằm trong Domain, không nằm trong callback của nút **Đăng ký**. HTTP controller chỉ đọc, kiểm tra định dạng đầu vào, gọi use case và biến kết quả thành HTTP response. Nếu đổi sang CLI, ta thay input adapter và cách trình bày kết quả; use case giữ nguyên.

Một dấu hiệu vi phạm là use case trả về `Response`, `JSX.Element`, mã trạng thái HTTP hoặc yêu cầu hiển thị hộp thoại. Các chi tiết đó thuộc giao diện/transport. Có thể dùng một DTO chung cho nhiều giao diện, còn mỗi presenter tự quyết định cách hiển thị.

### 3.2. Độc lập với cơ sở dữ liệu

Nghiệp vụ cần **đọc khóa học**, **kiểm tra đăng ký đã tồn tại** và **lưu bản đăng ký**; nó không cần biết bảng SQL, câu truy vấn, ORM hay loại cơ sở dữ liệu. Application định nghĩa các repository port theo ngôn ngữ nghiệp vụ; lớp ngoài triển khai chúng bằng PostgreSQL, MongoDB hoặc một nguồn dữ liệu khác.

Không nên để `PrismaClient`, SQL query hay ORM entity lọt vào Domain hoặc Use Case. Adapter thực hiện chuyển đổi từ bản ghi lưu trữ sang entity và ngược lại. Sự thay thế cơ sở dữ liệu vẫn có thể yêu cầu thay đổi migration, truy vấn, cơ chế transaction và tối ưu hiệu năng; **độc lập không đồng nghĩa với thay cơ sở dữ liệu mà không tốn công**.

### 3.3. Độc lập với framework

Framework như Express, NestJS hoặc Spring có nhiệm vụ tiếp nhận request, quản lý vòng đời, định tuyến, xác thực ở mức kỹ thuật và cấu hình hạ tầng. Domain và Use Case vẫn nên là các đối tượng/ngôn ngữ thuần, không phải class buộc phải kế thừa `Controller`, `Repository` hoặc `Service` của framework.

Annotation, middleware, dependency injection container và cấu hình framework được giữ tại adapter hoặc **composition root**. Nhờ đó, việc đổi router, nâng phiên bản framework hoặc chạy use case từ một process khác chủ yếu tác động tới lớp ngoài. Có thể dùng chức năng dependency injection của framework để lắp ghép, miễn là mã nghiệp vụ không phải import token hoặc decorator của framework.

### 3.4. Độc lập với dịch vụ bên ngoài

Dịch vụ danh tính, thanh toán, gửi email hay hệ thống kiểm tra trạng thái học viên thường do đội khác hoặc nhà cung cấp thứ ba quản lý. Use case không nên biết endpoint, access token, định dạng lỗi hoặc kiểu trả về từ SDK của dịch vụ đó. Thay vào đó, phía trong định nghĩa **outbound port** theo nhu cầu của nghiệp vụ, chẳng hạn `StudentDirectory.isActive(studentId)`.

Adapter dịch yêu cầu đó thành lời gọi HTTP/SDK và chuẩn hóa kết quả về `boolean` hoặc mô hình mà ứng dụng hiểu được. Khi đối tác đổi từ REST sang gRPC, hoặc ta sử dụng một nhà cung cấp khác, chỉ adapter và phần lắp ghép cần thay đổi **nếu hành vi nghiệp vụ yêu cầu vẫn giữ nguyên**. Timeout, retry, circuit breaker, xác thực và định dạng lỗi nhà cung cấp nên được xử lý ở ranh giới tích hợp; use case vẫn phải quy định rõ làm gì khi dữ liệu đối tác không khả dụng.

## 4. Ví dụ xuyên suốt: đăng ký học viên vào khóa học

Giả sử nền tảng học tập có yêu cầu:

- Học viên chỉ được đăng ký khi khóa học **đang mở** và tài khoản học viên **đang hoạt động**.
- Một học viên không được đăng ký trùng cùng một khóa học.
- Sau khi đăng ký, hệ thống lưu thời điểm đăng ký và trả lại mã khóa học, mã học viên, thời điểm đó.

Dữ liệu khóa học và đăng ký nằm trong cơ sở dữ liệu; trạng thái tài khoản được lấy từ một dịch vụ học viên độc lập. Yêu cầu được kích hoạt qua HTTP nhưng cũng có thể được gọi từ CLI.

Đặt các thành phần vào cấu trúc thư mục tham khảo sau:

```text
src/
  domain/
    course.ts                         # Entity và bất biến nghiệp vụ
  application/
    enrollment-ports.ts               # Abstraction phía trong sở hữu
    enroll-student.ts                 # Use case
  adapters/
    inbound/http/enroll-controller.ts # HTTP -> input DTO
    outbound/db/prisma-repositories.ts
    outbound/http/student-directory.ts
  bootstrap/
    server.ts                         # Composition root
```

### 4.1. Entity bảo vệ quy tắc nghiệp vụ

```ts
// src/domain/course.ts
export type Enrollment = Readonly<{
  courseId: string;
  studentId: string;
  enrolledAt: Date;
}>;

export type EnrollmentRuleCode = "COURSE_CLOSED" | "STUDENT_INACTIVE";

export class EnrollmentRuleError extends Error {
  constructor(public readonly code: EnrollmentRuleCode) {
    super(code);
  }
}

export class Course {
  constructor(
    public readonly id: string,
    public readonly registrationOpen: boolean,
  ) {}

  enroll(studentId: string, studentActive: boolean, now: Date): Enrollment {
    if (!this.registrationOpen) {
      throw new EnrollmentRuleError("COURSE_CLOSED");
    }
    if (!studentActive) {
      throw new EnrollmentRuleError("STUDENT_INACTIVE");
    }
    return { courseId: this.id, studentId, enrolledAt: now };
  }
}
```

`Course` kiểm tra điều kiện tạo đăng ký mà không import thư viện web, ORM hay HTTP SDK. Nó được cung cấp **thông tin** `studentActive` từ bên ngoài; nó không tự gọi API học viên. Đây là cách để một quy tắc vẫn có thể dùng dữ liệu lấy từ hệ thống bên ngoài mà không bị phụ thuộc vào công nghệ lấy dữ liệu.

### 4.2. Application định nghĩa cổng và điều phối use case

```ts
// src/application/enrollment-ports.ts
import type { Course, Enrollment } from "../domain/course";

export interface CourseRepository {
  findById(courseId: string): Promise<Course | null>;
}

export interface EnrollmentRepository {
  exists(studentId: string, courseId: string): Promise<boolean>;
  save(enrollment: Enrollment): Promise<void>;
}

export interface StudentDirectory {
  isActive(studentId: string): Promise<boolean>;
}

export interface Clock {
  now(): Date;
}
```

```ts
// src/application/enroll-student.ts
import type { Course } from "../domain/course";
import type {
  CourseRepository, EnrollmentRepository, StudentDirectory, Clock,
} from "./enrollment-ports";

export type EnrollmentRequestCode =
  | "INVALID_INPUT" | "COURSE_NOT_FOUND" | "ALREADY_ENROLLED";

export class EnrollmentRequestError extends Error {
  constructor(public readonly code: EnrollmentRequestCode) {
    super(code);
  }
}

export type EnrollStudentInput = { studentId: string; courseId: string };
export type EnrollStudentOutput = {
  studentId: string;
  courseId: string;
  enrolledAt: string;
};

export class EnrollStudent {
  constructor(
    private readonly courses: CourseRepository,
    private readonly enrollments: EnrollmentRepository,
    private readonly students: StudentDirectory,
    private readonly clock: Clock,
  ) {}

  async execute(input: EnrollStudentInput): Promise<EnrollStudentOutput> {
    if (
      typeof input.studentId !== "string" || !input.studentId.trim() ||
      typeof input.courseId !== "string" || !input.courseId.trim()
    ) {
      throw new EnrollmentRequestError("INVALID_INPUT");
    }

    const course: Course | null = await this.courses.findById(input.courseId);
    if (!course) throw new EnrollmentRequestError("COURSE_NOT_FOUND");

    if (await this.enrollments.exists(input.studentId, input.courseId)) {
      throw new EnrollmentRequestError("ALREADY_ENROLLED");
    }

    const studentActive = await this.students.isActive(input.studentId);
    const enrollment = course.enroll(input.studentId, studentActive, this.clock.now());
    await this.enrollments.save(enrollment);

    return {
      studentId: enrollment.studentId,
      courseId: enrollment.courseId,
      enrolledAt: enrollment.enrolledAt.toISOString(),
    };
  }
}
```

Ở đây, `EnrollStudent` phụ thuộc vào bốn **port** do Application định nghĩa, cùng với entity trong Domain. Mã không chứa `fetch`, câu lệnh SQL, đối tượng `Request` hay lời gọi SDK. Việc quyết định một yêu cầu đăng ký hợp lệ xảy ra ở bên trong, còn lấy dữ liệu và ghi dữ liệu được ủy quyền cho adapter.

Lưu ý: phép kiểm tra `exists()` rồi `save()` không tự giải quyết đăng ký trùng khi **hai request chạy đồng thời**. Bản triển khai thực tế cần unique constraint, ví dụ `(student_id, course_id)`, và adapter phải chuyển lỗi vi phạm constraint thành lỗi ứng dụng tương ứng. Nếu use case phức tạp hơn, có thể cần một cổng transaction/Unit of Work để bảo vệ tính nguyên tử. Quy tắc vẫn do ứng dụng sở hữu, còn cơ chế đảm bảo nhất quán là trách nhiệm phối hợp với hạ tầng.

### 4.3. Adapter cơ sở dữ liệu hiện thực port

Ví dụ đơn giản với Prisma; `course` và `enrollment` là model được định nghĩa trong schema Prisma, trong đó `enrollment` có khóa duy nhất kết hợp `studentId` và `courseId`:

```ts
// src/adapters/outbound/db/prisma-repositories.ts
import type { PrismaClient } from "@prisma/client";
import { Course } from "../../../domain/course";
import type { Enrollment } from "../../../domain/course";
import type {
  CourseRepository, EnrollmentRepository,
} from "../../../application/enrollment-ports";

export class PrismaCourseRepository implements CourseRepository {
  constructor(private readonly prisma: PrismaClient) {}

  async findById(courseId: string): Promise<Course | null> {
    const row = await this.prisma.course.findUnique({ where: { id: courseId } });
    return row ? new Course(row.id, row.registrationOpen) : null;
  }
}

export class PrismaEnrollmentRepository implements EnrollmentRepository {
  constructor(private readonly prisma: PrismaClient) {}

  async exists(studentId: string, courseId: string): Promise<boolean> {
    const row = await this.prisma.enrollment.findUnique({
      where: { studentId_courseId: { studentId, courseId } },
    });
    return row !== null;
  }

  async save(enrollment: Enrollment): Promise<void> {
    await this.prisma.enrollment.create({
      data: {
        studentId: enrollment.studentId,
        courseId: enrollment.courseId,
        enrolledAt: enrollment.enrolledAt,
      },
    });
    // Trong production: ánh xạ lỗi unique-constraint thành ALREADY_ENROLLED.
  }
}
```

Adapter biết Prisma và biết cấu trúc persistence. Domain và Application không biết hai thứ này. Nếu chuyển sang một database driver khác, ta triển khai lại `CourseRepository` và `EnrollmentRepository`, đồng thời xử lý transaction và lỗi lưu trữ phù hợp với công nghệ mới.

### 4.4. Adapter dịch vụ ngoài che giấu API và SDK

```ts
// src/adapters/outbound/http/student-directory.ts
import type { StudentDirectory } from "../../../application/enrollment-ports";

export class HttpStudentDirectory implements StudentDirectory {
  constructor(
    private readonly baseUrl: string,
    private readonly http: typeof fetch,
  ) {}

  async isActive(studentId: string): Promise<boolean> {
    const response = await this.http(
      `${this.baseUrl}/students/${encodeURIComponent(studentId)}/status`,
    );
    if (!response.ok) throw new Error("STUDENT_DIRECTORY_UNAVAILABLE");

    const body: unknown = await response.json();
    if (
      typeof body !== "object" || body === null ||
      !("active" in body) || typeof body.active !== "boolean"
    ) {
      throw new Error("STUDENT_DIRECTORY_INVALID_RESPONSE");
    }
    return body.active;
  }
}
```

`active` là dữ liệu bên ngoài, được adapter kiểm tra và quy về contract `boolean`. Đường dẫn API, `fetch`, timeout, xác thực và quy tắc retry nằm ở lớp ngoài. Một dịch vụ gRPC hoặc SDK mới chỉ cần một adapter khác hiện thực `StudentDirectory`.

Phân biệt rõ hai trạng thái: **tài khoản không hoạt động** là dữ kiện nghiệp vụ (`false`) mà Domain có thể dùng để từ chối; **dịch vụ không phản hồi/response lỗi** là sự cố tích hợp, không được lặng lẽ biến thành `false`. Trong sản phẩm thực tế nên có timeout, chính sách retry hữu hạn và ánh xạ lỗi có chủ đích để không khiến người dùng hiểu nhầm rằng họ bị khóa tài khoản.

### 4.5. Input adapter và composition root

HTTP controller đổi request Express thành input DTO, gọi use case và chuyển kết quả trở lại HTTP. Đoạn dưới minh họa phần chính; middleware xử lý lỗi sẽ ánh xạ mã lỗi ứng dụng sang HTTP status, còn lỗi tích hợp được ghi log và trả phản hồi phù hợp.

```ts
// src/adapters/inbound/http/enroll-controller.ts
import type { Request, Response, NextFunction } from "express";
import type { EnrollStudent } from "../../../application/enroll-student";

export function enrollController(useCase: EnrollStudent) {
  return async (req: Request, res: Response, next: NextFunction) => {
    if (
      typeof req.body?.studentId !== "string" ||
      typeof req.body?.courseId !== "string"
    ) {
      res.status(400).json({ code: "INVALID_INPUT" });
      return;
    }

    try {
      const result = await useCase.execute({
        studentId: req.body.studentId,
        courseId: req.body.courseId,
      });
      res.status(201).json(result);
    } catch (error) {
      next(error);
    }
  };
}
```

Chỉ **composition root** biết các triển khai cụ thể và nối chúng với nhau. Ví dụ rút gọn (lược bớt import và middleware để nhấn mạnh cách lắp ghép):

```ts
// src/bootstrap/server.ts (phần khởi tạo minh họa)
const prisma = new PrismaClient();
const studentApi = process.env.STUDENT_API_URL;
if (!studentApi) throw new Error("Missing STUDENT_API_URL");

const useCase = new EnrollStudent(
  new PrismaCourseRepository(prisma),
  new PrismaEnrollmentRepository(prisma),
  new HttpStudentDirectory(studentApi, fetch),
  { now: () => new Date() },
);

app.post("/enrollments", enrollController(useCase));
```

Ví dụ trên cho thấy cơ chế **dependency injection**: đối tượng use case nhận sẵn những thành phần đáp ứng interface, thay vì tự tạo `PrismaClient` hoặc `HttpStudentDirectory`. Dependency injection là **cách truyền phụ thuộc**; Dependency Inversion là **quy tắc thiết kế hướng phụ thuộc**. Hai khái niệm hỗ trợ nhau nhưng không đồng nghĩa.

Nếu thay Express bằng Fastify, hãy viết một controller mới và thay đoạn đăng ký route trong composition root. Nếu chuyển sang cơ sở dữ liệu khác, hãy viết repository adapter mới. Nếu đối tác đổi giao thức, hãy viết `StudentDirectory` adapter mới. Trong cả ba trường hợp, `Course` và `EnrollStudent` không cần biết tên công nghệ mới.

## 5. Kiểm thử chứng minh tính độc lập

Một phép thử có giá trị là khởi tạo use case bằng những **fake** đơn giản, không chạy web server, không kết nối database và không gọi dịch vụ học viên. Ví dụ sau dùng cú pháp Vitest; thư viện test chỉ xuất hiện trong mã kiểm thử.

```ts
import { describe, expect, it } from "vitest";
import { Course } from "../src/domain/course";
import { EnrollStudent } from "../src/application/enroll-student";
import type { Enrollment } from "../src/domain/course";

describe("EnrollStudent", () => {
  it("đăng ký được học viên hoạt động vào khóa học đang mở", async () => {
    const saved: Enrollment[] = [];
    const fixedTime = new Date("2026-01-15T10:00:00.000Z");

    const useCase = new EnrollStudent(
      { findById: async () => new Course("course-1", true) },
      {
        exists: async () => false,
        save: async (value) => { saved.push(value); },
      },
      { isActive: async () => true },
      { now: () => fixedTime },
    );

    const output = await useCase.execute({
      courseId: "course-1", studentId: "student-1",
    });

    expect(output).toEqual({
      courseId: "course-1",
      studentId: "student-1",
      enrolledAt: "2026-01-15T10:00:00.000Z",
    });
    expect(saved[0]?.courseId).toBe("course-1");
  });
});
```

Cần bổ sung các ca kiểm thử nghiệp vụ: khóa học đóng, tài khoản không hoạt động, khóa học không tồn tại, đăng ký trùng và đầu vào không hợp lệ. Các kiểm thử **adapter** riêng biệt xác minh ánh xạ ORM record → Domain, lỗi unique constraint, xác thực API, response lỗi và timeout. Các kiểm thử **tích hợp** dùng database/service thực hoặc môi trường kiểm soát để kiểm tra transaction, contract và điều kiện chạy đồng thời.

Một use case chạy được với fake là bằng chứng tốt cho tính độc lập về mã nguồn, nhưng **chưa chứng minh adapter triển khai đúng contract**. Vì thế kiểm thử unit và integration bổ sung cho nhau.

## 6. Nhận biết và sửa các vi phạm Dependency Rule

| Dấu hiệu trong mã | Vấn đề | Hướng sửa |
| --- | --- | --- |
| `EnrollStudent` import `PrismaClient` hoặc gọi SQL trực tiếp | Use case dính vào chi tiết lưu trữ | Khai báo repository port phía Application; hiện thực bằng DB adapter |
| `Course` nhận `Express.Request` hay trả `Response` | Domain dính giao diện/HTTP | Truyền giá trị nghiệp vụ thuần và trả kết quả hoặc lỗi nghiệp vụ |
| Use case tự gọi `fetch('https://provider/...')` | Nghiệp vụ dính endpoint và giao thức bên ngoài | Tạo outbound port theo nhu cầu nghiệp vụ, đặt HTTP client trong adapter |
| Điều kiện khóa học mở nằm ở controller | Chuyển UI có nguy cơ bỏ sót quy tắc | Đưa điều kiện về Entity hoặc Use Case theo phạm vi của quy tắc |
| Domain nhận đối tượng `Prisma.Course` hoặc DTO của SDK | Kiểu dữ liệu bên ngoài vượt qua boundary | Dùng mapper tại adapter để tạo entity/DTO do phía trong sở hữu |
| Application import module `adapters/*` | Mũi tên phụ thuộc đi ra phía ngoài | Chuyển cách chọn triển khai về composition root |
| Interface nghiệp vụ đặt trong package chỉ chứa driver/SDK | Lõi phải import package bên ngoài để gọi port | Đặt abstraction ở Domain/Application tùy nơi thực sự cần nó |

Có thể thêm quy tắc kiểm tra import bằng ESLint boundaries, dependency-cruiser hoặc một công cụ phân tích phụ thuộc tương đương. Ví dụ các chính sách cần bảo vệ:

```text
domain       -> không import application, adapters, bootstrap, framework
application  -> có thể import domain; không import adapters, bootstrap, ORM/HTTP SDK
adapters     -> có thể import application/domain và thư viện hạ tầng
bootstrap    -> được lắp ghép tất cả lớp
```

Ngoài kiểm tra bằng công cụ, khi review pull request nên hỏi: “Nếu ngày mai đổi provider hoặc framework, có phải sửa lớp chứa quy tắc nghiệp vụ không?” Nếu có, hãy xem lại vị trí ranh giới. Dù vậy, không nên tạo interface vô nghĩa cho mọi class: chỉ trừu tượng hóa tại những **ranh giới thực sự có phụ thuộc bên ngoài hoặc biến thể cần kiểm thử/thay thế**.

## 7. Phạm vi độc lập và những đánh đổi thực tế

| Thay đổi | Thường phải sửa | Lý tưởng vẫn giữ nguyên |
| --- | --- | --- |
| Web → mobile/CLI | Inbound adapter, presenter, cơ chế xác thực/hiển thị | Entity, use case, outbound ports |
| PostgreSQL → một hệ lưu trữ khác | Repository adapter, schema/migration, transaction, vận hành | Quy tắc tính hợp lệ và contract lưu trữ nghiệp vụ |
| Express → framework web khác | Route/controller, middleware, composition root | Use case, domain model |
| REST API học viên → SDK/gRPC | StudentDirectory adapter, cấu hình, xử lý lỗi kỹ thuật | Contract `isActive()` và quy tắc xét trạng thái học viên |

Những giới hạn quan trọng cần nhớ:

- **Đổi yêu cầu nghiệp vụ thì phải đổi lõi.** Nếu quy tắc đăng ký thay đổi từ “chỉ tài khoản đang hoạt động” sang “cần xét thêm điều kiện học phí”, use case và có thể cả entity/port đều cần được cập nhật. Clean Architecture không bảo đảm quy tắc nghiệp vụ bất biến.
- **Tính nhất quán và giao dịch không thể bỏ qua.** Nhiều bước ghi dữ liệu phải quyết định transaction boundary, idempotency và cơ chế chống race condition. Khi phát sự kiện hoặc gửi email sau khi ghi, cần cân nhắc outbox/eventual consistency để tránh mất thông báo hoặc làm thao tác nửa thành công.
- **Phụ thuộc tại thời điểm chạy vẫn tồn tại.** Không kết nối được DB hoặc dịch vụ ngoài thì chức năng có thể thất bại; tính độc lập cho phép thay/giả lập kết nối và kiểm soát ảnh hưởng của sự cố, chứ không triệt tiêu sự cố.
- **Một adapter có thể phải hiểu cả hai phía ranh giới.** Ví dụ Prisma adapter biết cả `Enrollment` lẫn database model. Điều đó phù hợp vì adapter là nơi dịch giữa chúng, miễn là phía trong không phụ thuộc ngược vào adapter.
- **Không phải hệ thống nhỏ nào cũng cần nhiều package.** Có thể bắt đầu bằng các thư mục và quy tắc import đơn giản, chỉ tách package/process khi có nhu cầu thực tế. Giá trị nằm ở hướng phụ thuộc, không nằm ở số lượng tầng hoặc file.

## 8. Cách áp dụng khi tái cấu trúc hệ thống hiện có

Một hướng đi an toàn là chọn **một luồng nghiệp vụ có điểm đầu và đầu ra rõ ràng**, như đăng ký khóa học:

1. **Chỉ ra chính sách:** liệt kê điều kiện nghiệp vụ và những quyết định bắt buộc phải giữ nguyên sau khi thay UI/DB/provider.
2. **Tách entity và use case:** chuyển quy tắc khỏi controller, ORM callback và SDK wrapper; mô tả input/output bằng dữ liệu thuộc ứng dụng.
3. **Định nghĩa các cổng:** ghi rõ use case cần đọc, ghi hay hỏi hệ thống nào ở mức nghiệp vụ. Đặt port phía trong và triển khai adapter phía ngoài.
4. **Lắp ghép ở composition root:** truyền implementation cụ thể qua constructor/factory; giữ các cấu hình, secrets và lifecycle của công nghệ ở lớp ngoài.
5. **Kiểm tra trước và sau thay đổi:** chạy unit test với fake, integration test cho adapter, kiểm tra graph phụ thuộc và thử thay một adapter để xác nhận ranh giới thực sự hoạt động.

**Tiêu chí hoàn thành:** một lớp Domain hoặc Use Case có thể được import và kiểm thử mà không cần khởi động Express, tạo Prisma client hoặc gọi API học viên; repository/service adapter được thay bằng fake mà không sửa dòng nào trong use case; mã nguồn không có phụ thuộc đi từ lớp trong ra lớp ngoài.

## 9. Tự kiểm tra mức hiểu

1. Một controller kiểm tra “khóa học đang mở” trước khi gọi `EnrollStudent`. Vì sao thiết kế này dễ tạo lỗi khi thêm CLI hoặc một API mới?
2. Use case gọi `StudentDirectory.isActive()`, còn `HttpStudentDirectory` hiện thực interface đó. **Hướng gọi lúc chạy** và **hướng phụ thuộc mã nguồn** khác nhau thế nào?
3. Nếu đổi từ PostgreSQL sang MongoDB nhưng use case phải sửa để dùng một truy vấn Mongo cụ thể, ranh giới nào đã bị vi phạm?
4. Vì sao `exists()` rồi `save()` không đủ bảo đảm chống đăng ký trùng khi nhiều request tới đồng thời? Bài toán này liên quan đến port và adapter ra sao?
5. Khi dịch vụ trạng thái học viên bị timeout, vì sao không nên mặc định coi `isActive()` là `false`? Nên biểu diễn và xử lý trường hợp này ở lớp nào?

**Ghi nhớ:** Clean Architecture bảo vệ chính sách nghiệp vụ bằng cách để **Domain và Use Case sở hữu các quy tắc cùng các abstraction cần thiết**; giao diện, cơ sở dữ liệu, framework và dịch vụ bên ngoài chỉ tham gia qua adapter và được nối với lõi tại composition root. **Dependency Rule** là tiêu chuẩn quan trọng nhất để biết sự độc lập đó có thật trong mã nguồn hay chỉ là cách đặt tên thư mục.
