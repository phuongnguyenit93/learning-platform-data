# Bốn nhóm trách nhiệm: Entity, Use Case, Interface Adapter và Framework

Trong **Clean Architecture**, hệ thống được tổ chức quanh **chính sách nghiệp vụ**, còn giao diện, cơ sở dữ liệu và framework là những cơ chế có thể thay đổi. Bốn nhóm trách nhiệm — **Entity**, **Use Case**, **Interface Adapter** và **Frameworks & Drivers** — giúp xác định mã nào nên biết về mã nào, điểm nào cần chuyển đổi dữ liệu và cách thay công nghệ mà không phải viết lại nghiệp vụ.

Bài học thuộc phần **Tổng quan** của module SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE. Mục tiêu của module là áp dụng **Dependency Rule** để tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework; biết thiết kế entity, use case, boundary, adapter, composition root và kiểm thử phụ thuộc để tái cấu trúc hệ thống dễ thay đổi hơn.

## 1. Bốn nhóm nhìn từ trong ra ngoài

~~~mermaid
flowchart TB
    F["Frameworks & Drivers<br/>HTTP framework, ORM, DB, UI, message broker"]
    A["Interface Adapters<br/>Controller, Presenter, Gateway/Repository implementation"]
    U["Use Cases<br/>Quy trình ứng dụng, input/output boundary, ports"]
    E["Entities<br/>Khái niệm và quy tắc nghiệp vụ cốt lõi"]
    F -->|"phụ thuộc mã nguồn"| A
    A -->|"phụ thuộc mã nguồn"| U
    U -->|"phụ thuộc mã nguồn"| E
~~~

**Mũi tên biểu diễn hướng phụ thuộc mã nguồn**, không phải thứ tự chạy của yêu cầu. Nguyên tắc trọng tâm:

> **Dependency Rule:** Mã nguồn ở vòng ngoài có thể phụ thuộc vào vòng trong; mã nguồn ở vòng trong không được biết tên, kiểu dữ liệu, API hay chi tiết triển khai của vòng ngoài.

| Nhóm | Câu hỏi nhóm đó trả lời | Ví dụ trong nền tảng học tập | Không nên chịu trách nhiệm |
| --- | --- | --- | --- |
| **Entity** | “Quy tắc nghiệp vụ đúng trong mọi cách sử dụng là gì?” | Khóa học đóng thì không thể ghi danh. | Nhận HTTP request, gọi ORM, quyết định mã trạng thái HTTP. |
| **Use Case** | “Ứng dụng thực hiện mục tiêu của người dùng theo trình tự nào?” | Kiểm tra khóa học, kiểm tra ghi danh trùng, tạo lượt ghi danh. | Viết câu SQL, dùng đối tượng request/response của framework. |
| **Interface Adapter** | “Dữ liệu phía ngoài được đổi sang ngôn ngữ phía trong và ngược lại như thế nào?” | Controller chuyển JSON thành input; gateway đổi hàng dữ liệu thành Entity. | Tự đặt quy tắc nghiệp vụ thay cho Entity/Use Case. |
| **Frameworks & Drivers** | “Hệ thống kết nối với công nghệ và thiết bị thực tế bằng cách nào?” | HTTP server, PostgreSQL, ORM, UI framework, lịch hệ thống. | Quy định nghiệp vụ ghi danh hoặc điều phối toàn bộ quy trình. |

“Bốn nhóm” là **nhóm trách nhiệm**, không bắt buộc tương ứng chính xác với bốn thư mục, bốn package hoặc bốn dịch vụ độc lập. Một ứng dụng nhỏ có thể có ít lớp hơn; điều cần giữ là ranh giới và hướng phụ thuộc.

## 2. Entity: quy tắc nghiệp vụ cốt lõi

**Entity** biểu diễn khái niệm cùng các bất biến nghiệp vụ cần đúng lâu dài, độc lập với kênh truy cập hay loại cơ sở dữ liệu. Entity có thể là đối tượng có định danh và vòng đời, hoặc mô hình miền chứa hành vi; trong Clean Architecture, trọng tâm là **enterprise-wide business rules**, không phải tên một loại class cụ thể.

Ví dụ trong hệ thống học trực tuyến:

- **Course** biết liệu khóa học có mở ghi danh hay không.
- **Enrollment** đại diện một lượt ghi danh với người học, khóa học và thời điểm tạo.
- Quy tắc “khóa học đã đóng thì không ghi danh” thuộc miền nghiệp vụ, dù thao tác đến từ web, mobile hay hàng đợi sự kiện.

~~~typescript
// domain/entities.ts — không import HTTP, ORM hay framework
export class Course {
  constructor(
    readonly id: string,
    readonly isOpenForEnrollment: boolean
  ) {
    if (!id.trim()) throw new Error("INVALID_COURSE_ID");
  }

  assertCanEnroll(): void {
    if (!this.isOpenForEnrollment) {
      throw new Error("COURSE_CLOSED");
    }
  }
}

export class Enrollment {
  private constructor(
    readonly learnerId: string,
    readonly courseId: string,
    readonly createdAt: Date
  ) {}

  static create(learnerId: string, courseId: string, now: Date): Enrollment {
    if (!learnerId.trim() || !courseId.trim()) {
      throw new Error("INVALID_ENROLLMENT");
    }
    return new Enrollment(learnerId, courseId, new Date(now.getTime()));
  }
}
~~~

Entity này không biết “đóng” được lưu trong cột SQL nào, request đi qua URL nào, hoặc ai bấm nút ghi danh. Trong dự án thực tế, có thể định nghĩa kiểu lỗi nghiệp vụ cụ thể thay cho thông báo chuỗi để bắt lỗi an toàn hơn.

**Phân biệt dễ nhầm:** Class có decorator của ORM như `@Entity()`, `@Column()` chưa chắc là **Entity nghiệp vụ** theo Clean Architecture. Nếu class đó thay đổi theo bảng hoặc framework, nó có thể là **persistence model** ở phía ngoài. Adapter chịu trách nhiệm ánh xạ giữa persistence model và Entity nghiệp vụ khi cần.

## 3. Use Case: chính sách ứng dụng và điều phối

**Use Case** mô tả một mục tiêu có thể thực hiện, chẳng hạn “Ghi danh người học vào khóa học”. Nó phối hợp Entity, kiểm tra điều kiện của quy trình và tương tác với thế giới bên ngoài thông qua **boundary/port** (interface), không gọi trực tiếp một công nghệ cụ thể.

Ở ví dụ ghi danh, Use Case phải:

1. Nhận mã người học và mã khóa học qua input đơn giản.
2. Tìm khóa học; báo lỗi nếu không tồn tại.
3. Yêu cầu Entity kiểm tra quyền ghi danh.
4. Kiểm tra người học chưa ghi danh khóa học này.
5. Tạo và lưu lượt ghi danh; trả về kết quả ổn định cho phía gọi.

~~~typescript
// application/enroll-learner.ts
import { Course, Enrollment } from "../domain/entities";

// Output-facing ports: bên trong định nghĩa thứ mình cần.
export interface CourseReader {
  findById(courseId: string): Promise<Course | null>;
}

export interface EnrollmentRepository {
  exists(learnerId: string, courseId: string): Promise<boolean>;
  insert(enrollment: Enrollment): Promise<void>;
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

export class EnrollLearner {
  constructor(
    private readonly courses: CourseReader,
    private readonly enrollments: EnrollmentRepository,
    private readonly clock: Clock
  ) {}

  async execute(input: EnrollInput): Promise<EnrollOutput> {
    if (!input.learnerId.trim() || !input.courseId.trim()) {
      throw new Error("INVALID_INPUT");
    }

    const course = await this.courses.findById(input.courseId);
    if (!course) throw new Error("COURSE_NOT_FOUND");
    course.assertCanEnroll();

    const alreadyEnrolled = await this.enrollments.exists(
      input.learnerId,
      input.courseId
    );
    if (alreadyEnrolled) throw new Error("ALREADY_ENROLLED");

    const enrollment = Enrollment.create(
      input.learnerId,
      course.id,
      this.clock.now()
    );
    await this.enrollments.insert(enrollment);

    return {
      learnerId: enrollment.learnerId,
      courseId: enrollment.courseId,
      enrolledAt: enrollment.createdAt.toISOString()
    };
  }
}
~~~

Có ba chi tiết đáng chú ý:

- **Input/Output DTO** chỉ chứa dữ liệu mà Use Case cần hoặc trả lại, không chứa `Request`, `Response`, ORM model hay thông tin hiển thị phụ thuộc nền tảng.
- **CourseReader**, **EnrollmentRepository** và **Clock** là **output ports** thuộc chính sách ứng dụng: Use Case nói “tôi cần tìm khóa học và lưu ghi danh”, không biết PostgreSQL, MongoDB hay service bên ngoài sẽ thực hiện.
- **Dependency Injection** qua constructor giúp thay phần thực thi của các port bằng fake khi kiểm thử. Có thể bổ sung **input port** là interface cho `execute`, và **output boundary/presenter** khi cần tách thêm quá trình trình bày dữ liệu. Không phải Use Case nào cũng cần tất cả interface này.

**Phân chia quy tắc:** “Khóa học đóng thì không thể ghi danh” là bất biến của Course nên đặt trong Entity. “Để ghi danh phải tìm khóa học rồi kiểm tra ghi danh trùng” là trình tự dành cho tác vụ ghi danh nên đặt trong Use Case. Một quy tắc được nhiều Use Case dùng có thể được đưa về Entity hoặc domain service phù hợp; tránh sao chép ở nhiều controller.

## 4. Interface Adapter: chuyển đổi tại ranh giới

**Interface Adapter** chuyển đổi dữ liệu và lời gọi giữa mô hình phía ngoài và mô hình phía trong. Những vai trò phổ biến gồm:

- **Controller**: đọc/kiểm tra cấu trúc dữ liệu HTTP, CLI hay message; gọi input boundary/Use Case.
- **Presenter**: đổi kết quả Use Case thành view model, định dạng tiền, ngày, thông báo hoặc JSON theo nhu cầu kênh hiển thị.
- **Gateway / Repository implementation**: hiện thực output port; ánh xạ hàng dữ liệu, DTO từ API ngoài hay tài liệu lưu trữ sang Entity và ngược lại.

Ví dụ một controller HTTP độc lập tương đối với framework:

~~~typescript
// adapters/enroll-http-controller.ts
import { EnrollLearner } from "../application/enroll-learner";

type HttpRequest = { body: unknown };
type HttpResponse = { status: number; body: unknown };

export class EnrollHttpController {
  constructor(private readonly enrollLearner: EnrollLearner) {}

  async handle(request: HttpRequest): Promise<HttpResponse> {
    const body = request.body;
    if (body === null || typeof body !== "object") {
      return { status: 400, body: { code: "INVALID_BODY" } };
    }

    const data = body as Record<string, unknown>;
    if (
      typeof data.learnerId !== "string" ||
      typeof data.courseId !== "string"
    ) {
      return { status: 400, body: { code: "INVALID_BODY" } };
    }

    try {
      const result = await this.enrollLearner.execute({
        learnerId: data.learnerId,
        courseId: data.courseId
      });
      return { status: 201, body: result };
    } catch (error) {
      if (error instanceof Error) {
        switch (error.message) {
          case "INVALID_INPUT":
            return { status: 400, body: { code: "INVALID_INPUT" } };
          case "COURSE_NOT_FOUND":
            return { status: 404, body: { code: "COURSE_NOT_FOUND" } };
          case "COURSE_CLOSED":
          case "ALREADY_ENROLLED":
            return { status: 409, body: { code: error.message } };
        }
      }
      // Không trả stack trace hoặc thông tin lỗi hạ tầng cho client.
      return { status: 500, body: { code: "INTERNAL_ERROR" } };
    }
  }
}
~~~

Ở đây mã trạng thái HTTP **chỉ xuất hiện tại adapter**. Nếu có ứng dụng dòng lệnh hoặc consumer từ message broker, chúng có thể gọi cùng Use Case và ánh xạ lỗi sang cách biểu diễn khác.

Một adapter dữ liệu có thể trông như sau:

~~~typescript
// adapters/postgres-course-reader.ts — rút gọn để nhấn mạnh ánh xạ
import { Course } from "../domain/entities";
import { CourseReader } from "../application/enroll-learner";

type CourseRow = { id: string; is_open_for_enrollment: boolean };
type DbClient = {
  query(
    sql: string,
    params: readonly unknown[]
  ): Promise<{ rows: CourseRow[] }>;
};

export class PostgresCourseReader implements CourseReader {
  constructor(private readonly db: DbClient) {}

  async findById(courseId: string): Promise<Course | null> {
    const result = await this.db.query(
      "SELECT id, is_open_for_enrollment FROM courses WHERE id = $1",
      [courseId]
    );
    const row = result.rows[0];
    return row
      ? new Course(row.id, row.is_open_for_enrollment)
      : null;
  }
}
~~~

`DbClient` ở đây là giao diện tối giản để minh họa adapter; khi triển khai thật, adapter sẽ dùng API và kiểu trả về đúng của thư viện truy cập dữ liệu. Use Case chỉ thấy `CourseReader`, không thấy `SELECT`, tên bảng hay driver.

**Ranh giới không chỉ đổi tên biến.** Adapter có thể đảm nhiệm xác thực hình dạng dữ liệu, parse tham số, ánh xạ mã lỗi, serialize kết quả và tối ưu giao tiếp với cơ sở dữ liệu. Nhưng những quyết định nghiệp vụ như “ai được ghi danh” phải nằm ở phần trong, ngay cả khi controller là nơi nhận thông tin.

## 5. Frameworks & Drivers: cơ chế ở ngoài cùng

Nhóm ngoài cùng bao gồm HTTP framework, web UI, ORM, driver cơ sở dữ liệu, hệ thống file, message broker và các tích hợp hạ tầng. Đây là **chi tiết triển khai** được dùng để vận hành chính sách nghiệp vụ.

Tại **composition root** (điểm lắp ghép ứng dụng), mã khởi tạo đối tượng thật và nối các dependency lại với nhau. Ví dụ **mã giả TypeScript**:

~~~typescript
// main.ts — composition root (mã giả, tên adapter phụ thuộc dự án)
const db = createPostgresClient(config.databaseUrl);
const courses = new PostgresCourseReader(db);
const enrollments = new PostgresEnrollmentRepository(db);
const clock = { now: () => new Date() };

const useCase = new EnrollLearner(courses, enrollments, clock);
const controller = new EnrollHttpController(useCase);

const http = createHttpServer();
http.post("/enrollments", async (req, res) => {
  const response = await controller.handle({ body: req.body });
  res.status(response.status).json(response.body);
});
http.listen(config.port);
~~~

Các hàm `createPostgresClient`, `createHttpServer` và `PostgresEnrollmentRepository` là phần hạ tầng cần được hiện thực theo stack thực tế; đoạn này diễn tả **điểm nối phụ thuộc**, không phải chương trình hoàn chỉnh có thể chạy ngay. Composition root được phép biết nhiều lớp để lắp ghép. Entity và Use Case không được import composition root.

Chuyển từ REST sang job xử lý message thường cần adapter đầu vào mới và đăng ký lại ở composition root. Chuyển PostgreSQL sang cơ sở dữ liệu khác thường cần gateway mới và cấu hình hạ tầng mới. Nếu chính sách ghi danh vẫn như cũ, Entity và Use Case không phải đổi vì tên framework hay câu SQL.

## 6. Hai hướng khác nhau: phụ thuộc mã nguồn và luồng thực thi

Một thắc mắc phổ biến: **Use Case gọi repository, tại sao lại nói repository phụ thuộc vào Use Case?**

- **Lúc biên dịch:** `EnrollLearner` import **interface** `EnrollmentRepository` do lớp ứng dụng định nghĩa; adapter `PostgresEnrollmentRepository` import interface đó để `implements`. Do vậy, mã của adapter phụ thuộc vào hợp đồng ở trong.
- **Lúc chạy:** Use Case gọi phương thức `insert` qua interface; đối tượng thực tế là adapter, và adapter gọi database. Cùng một lời gọi runtime có thể đi ra ngoài mà không đảo chiều phụ thuộc mã nguồn.

~~~mermaid
sequenceDiagram
    participant Client as HTTP Client
    participant C as Controller (Adapter)
    participant U as EnrollLearner (Use Case)
    participant R as Repository (Adapter)
    participant DB as PostgreSQL (Driver)
    Client->>C: POST /enrollments
    C->>U: execute(EnrollInput)
    U->>R: findById / exists / insert qua ports
    R->>DB: SQL, transaction
    DB-->>R: rows / kết quả
    R-->>U: Entity / dữ liệu miền
    U-->>C: EnrollOutput
    C-->>Client: HTTP 201 + JSON
~~~

Sơ đồ tuần tự đã gộp nhiều port vào một repository cho ngắn gọn; ví dụ mã có `CourseReader` và `EnrollmentRepository` riêng. Nguyên tắc **Dependency Inversion** cho phép luồng chạy đi qua boundary theo cả hai chiều trong khi phụ thuộc tĩnh vẫn hướng vào trong.

**Bảo vệ boundary:** Không đưa các kiểu `Express.Request`, `PrismaClient`, `AxiosResponse`, HTML component hoặc lỗi riêng của driver vào chữ ký của Entity/Use Case. Nếu kiểu đó xuất hiện trong phần trong, thay đổi kỹ thuật ở ngoài sẽ có thể lan vào chính sách.

## 7. Kiểm thử theo trách nhiệm

Có thể kiểm tra phần lõi mà không khởi chạy HTTP server hay kết nối PostgreSQL. Với dependency injection, fake triển khai port theo dữ liệu kiểm thử:

~~~typescript
// test/enroll-learner.test.ts — ví dụ kiểm thử bằng node:test
import test from "node:test";
import assert from "node:assert/strict";
import { Course, Enrollment } from "../domain/entities";
import { EnrollLearner } from "../application/enroll-learner";

test("ghi danh khóa học đang mở", async () => {
  const saved: Enrollment[] = [];
  const useCase = new EnrollLearner(
    { findById: async (id) => new Course(id, true) },
    {
      exists: async () => false,
      insert: async (enrollment) => { saved.push(enrollment); }
    },
    { now: () => new Date("2026-01-01T00:00:00.000Z") }
  );

  const output = await useCase.execute({
    learnerId: "learner-1",
    courseId: "course-1"
  });

  assert.equal(output.courseId, "course-1");
  assert.equal(output.enrolledAt, "2026-01-01T00:00:00.000Z");
  assert.equal(saved.length, 1);
});

test("khóa học đóng không tạo lượt ghi danh", async () => {
  let inserted = false;
  const useCase = new EnrollLearner(
    { findById: async (id) => new Course(id, false) },
    {
      exists: async () => false,
      insert: async () => { inserted = true; }
    },
    { now: () => new Date("2026-01-01T00:00:00.000Z") }
  );

  await assert.rejects(
    useCase.execute({ learnerId: "learner-1", courseId: "course-1" }),
    /COURSE_CLOSED/
  );
  assert.equal(inserted, false);
});
~~~

| Phạm vi kiểm thử | Cần xác nhận | Phụ thuộc hạ tầng? |
| --- | --- | --- |
| **Entity unit test** | Quy tắc “khóa học đóng không cho ghi danh”; dữ liệu không hợp lệ. | Không. |
| **Use Case unit test** | Thứ tự điều kiện; không lưu khi lỗi; kết quả trả về; nhánh ghi danh trùng. | Không, dùng fake ports. |
| **Adapter test** | JSON/HTTP ↔ input/output; row database ↔ Entity; ánh xạ lỗi. | Có thể dùng stub hoặc DB thử nghiệm. |
| **Integration/end-to-end test** | Wiring, truy vấn SQL, transaction, constraint, endpoint thật. | Có; chọn số ca trọng yếu. |

**Lưu ý về đồng thời:** Bước `exists` rồi `insert` ở ví dụ đơn giản có **race condition**: hai request đến cùng lúc đều có thể thấy “chưa ghi danh”. Hệ thống thật cần **unique constraint** theo cặp `(learner_id, course_id)` ở cơ sở dữ liệu, đồng thời ánh xạ vi phạm ràng buộc về lỗi nghiệp vụ phù hợp; nếu có nhiều thao tác ghi liên quan thì cần transaction. Điều này thể hiện sự khác biệt giữa **quyết định nghiệp vụ** (không ghi danh trùng) và **cơ chế bảo đảm tính nhất quán** (constraint/transaction).

## 8. Cách phân loại trách nhiệm khi thiết kế hoặc refactor

Khi xem một đoạn code, hãy tự hỏi:

1. **Nếu đổi HTTP thành CLI hoặc consumer message, đoạn code này còn đúng không?** Nếu không, nó thường ở adapter hoặc framework.
2. **Nếu đổi PostgreSQL thành một hệ lưu trữ khác, đoạn code này còn đúng không?** Nếu không, nó thường ở gateway, adapter hoặc driver.
3. **Nếu đổi trình tự xử lý mục tiêu người dùng, đoạn code nào phải đổi?** Use Case là nơi kiểm soát quy trình; Entity đổi khi bất biến nghiệp vụ đổi.
4. **Phần trong có import kiểu của phần ngoài không?** Nếu có, cần giới thiệu boundary/port hoặc DTO để đảo chiều phụ thuộc.
5. **Mã này được dùng lại ở nhiều kênh/trường hợp sử dụng không?** Nếu đó là một quy tắc miền ổn định, cân nhắc đưa vào Entity hoặc domain service.

Ví dụ nhận diện và cách sửa:

| Mùi thiết kế | Nguyên nhân | Hướng xử lý |
| --- | --- | --- |
| Controller vừa parse JSON, vừa truy vấn SQL và tự quyết định điều kiện ghi danh. | Trộn ba nhóm trách nhiệm vào một điểm. | Chuyển quy trình sang Use Case; business rule sang Entity; SQL sang gateway. |
| Use Case nhận trực tiếp `Express.Request`. | Phụ thuộc cấu trúc framework ở vòng ngoài. | Nhận `EnrollInput` kiểu thuần, để controller chuyển đổi. |
| Entity có decorator ORM và gọi `save()` trực tiếp. | Mô hình nghiệp vụ gắn với persistence mechanism. | Tách nghiệp vụ khỏi persistence model khi coupling gây khó thay đổi/kiểm thử. |
| Use Case tạo `new PrismaClient()`. | Phần trong tự chọn cơ chế lưu trữ. | Khai báo output port, inject implementation ở composition root. |
| Repository interface nằm trong package database và Use Case import package đó. | Hợp đồng bị sở hữu bởi lớp ngoài. | Chuyển port vào application/domain phù hợp; adapter phụ thuộc ngược vào port. |

Không phải mọi ứng dụng đều cần số lượng interface lớn. Với trường hợp đơn giản, hãy tạo boundary khi nó bảo vệ một phụ thuộc có khả năng thay đổi, giúp kiểm thử hoặc diễn tả rõ hợp đồng. **Mục đích là quản lý chi phí thay đổi**, không tối đa hóa số lớp.

## 9. Tự kiểm tra kiến thức

**Tình huống A:** Nhóm chuyển API từ Express sang Fastify nhưng chính sách ghi danh giữ nguyên. Những nơi thay đổi chính là gì?

*Gợi ý:* Khởi tạo HTTP server và ánh xạ framework tại lớp ngoài; adapter có thể cần điều chỉnh phần tích hợp. Entity và Use Case tiếp tục dùng DTO và ports cũ.

**Tình huống B:** Quy định mới yêu cầu “Khóa học chỉ ghi danh khi còn chỗ”, đồng thời nhiều người có thể đăng ký cùng lúc. Đặt trách nhiệm ở đâu?

*Gợi ý:* Quy tắc “còn chỗ” thuộc miền nghiệp vụ, Use Case tổ chức kiểm tra và ghi danh. Gateway cùng transaction/lock/constraint thích hợp phải bảo vệ tính đúng đắn khi cập nhật đồng thời; chỉ kiểm tra trong bộ nhớ là chưa đủ.

**Tình huống C:** UI muốn hiển thị “01/01/2026” thay vì ISO 8601. Nên sửa gì?

*Gợi ý:* Presenter hoặc adapter hiển thị định dạng ngày. Không sửa Entity hoặc Use Case chỉ vì quy ước hiển thị ở một kênh.

**Tình huống D:** Repository SQL hiện thực `CourseReader`, nhưng `CourseReader` được định nghĩa trong package application. Có phải luồng gọi vào database vi phạm Dependency Rule?

*Đáp án:* Không. Runtime có thể gọi ra database; quy tắc chỉ yêu cầu **phụ thuộc mã nguồn** hướng vào trong qua interface thuộc lớp trong.

## 10. Ghi nhớ

- **Entity** giữ các quy tắc nghiệp vụ bền vững và bất biến miền.
- **Use Case** diễn tả một mục tiêu ứng dụng, điều phối Entity và yêu cầu dịch vụ ngoài bằng port.
- **Interface Adapter** chuyển đổi dữ liệu, giao thức và hiện thực các port để kết nối phần ngoài với phần trong.
- **Frameworks & Drivers** thực hiện cơ chế kỹ thuật; **composition root** lắp ghép các implementation.
- **Dependency Rule** chi phối hướng import/phụ thuộc mã nguồn; luồng gọi lúc chạy có thể đi ra ngoài qua dependency inversion.
- Khi đổi giao diện, database hoặc framework, mục tiêu là **giữ ổn định chính sách nghiệp vụ** và chỉ chỉnh ở các ranh giới chịu ảnh hưởng.

Một thiết kế đạt mục đích khi người đọc có thể chỉ rõ: “Quy tắc nằm ở đâu?”, “Use Case gọi qua interface nào?”, “Adapter nào đổi dữ liệu?”, “Ai lắp ghép các phần?” và “Đổi công nghệ ở ngoài sẽ ảnh hưởng tới những tệp nào?”.
