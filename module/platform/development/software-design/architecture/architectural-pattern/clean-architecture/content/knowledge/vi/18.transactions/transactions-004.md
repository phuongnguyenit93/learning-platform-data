# Dùng decorator hoặc cấu hình ngoài để bao use case bằng transaction

Một Use Case có thể cần cập nhật nhiều bản ghi trong **một giao dịch (transaction)**. Ví dụ khi học viên ghi danh khóa học, hệ thống phải giữ một chỗ học, tạo bản ghi ghi danh và thêm sự kiện vào **transactional outbox**. Nếu chỉ một trong ba thay đổi được lưu, dữ liệu có thể mâu thuẫn: học viên đã giữ chỗ nhưng không có lượt ghi danh, hoặc có Enrollment nhưng không có sự kiện để xử lý tiếp.

Clean Architecture yêu cầu tách **chính sách nghiệp vụ** khỏi cơ chế SQL, ORM và framework theo **Dependency Rule**. Vì vậy, thay vì đặt `PrismaClient.$transaction()`, `HibernateSession.beginTransaction()` hoặc `DbContext.SaveChanges()` trong Use Case, ta có thể dùng **transactional decorator** hoặc **cấu hình interceptor/transaction ở vòng ngoài**. Use Case thực hiện nghiệp vụ qua các port; thành phần bên ngoài chịu trách nhiệm mở, commit và rollback transaction.

Bài thuộc chương **Giao dịch** của module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. Theo mô tả module, người học áp dụng Clean Architecture để tách Entity, Use Case, boundary, adapter và composition root khỏi giao diện, cơ sở dữ liệu và framework, từ đó kiểm thử phụ thuộc và tái cấu trúc hệ thống dễ thay đổi. Chủ đề bài là **“Dùng decorator hoặc cấu hình ngoài để bao use case bằng transaction”**.

**Mục tiêu học tập:** phân biệt transaction boundary với quy tắc nghiệp vụ; thiết kế decorator và wiring không làm rò ORM; bảo đảm Repository/Outbox cùng một phiên; nhận diện sai lầm khi xử lý Result, exception và COMMIT; lựa chọn isolation, concurrency control, outbox, idempotency và các kiểu kiểm thử cần thiết.

## 1. Giao dịch bảo vệ điều gì?

Trong ví dụ EnrollLearner, ba câu ghi cần thành một đơn vị:

1. UPDATE Course để tăng `occupiedSeats`.
2. INSERT Enrollment của học viên.
3. INSERT Outbox Event để worker gửi thông báo sau khi commit.

~~~mermaid
flowchart TD
    UC["EnrollLearner Use Case"] --> TX["BEGIN DB transaction"]
    TX --> UPDATE["UPDATE Course + version"]
    UPDATE --> INSERT["INSERT Enrollment"]
    INSERT --> OUT["INSERT Outbox Event"]
    OUT --> DECIDE{"Mọi lệnh ghi thành công?"}
    DECIDE -- "Có" --> COMMIT["COMMIT"]
    DECIDE -- "Không" --> ROLLBACK["ROLLBACK"]
~~~

Nếu câu INSERT Outbox thất bại, Course và Enrollment phải trở về trạng thái trước giao dịch. Nếu COMMIT thành công, cả ba thay đổi cùng bền vững.

| Tính chất ACID | Ý nghĩa với ví dụ | Lưu ý |
| --- | --- | --- |
| **Atomicity** | Ba câu ghi được commit cùng nhau hoặc hoàn tác | Chỉ áp dụng cho các thao tác tham gia cùng transaction |
| **Consistency** | Các invariant được Domain, constraint và logic bảo vệ | Database không tự biết toàn bộ luật nghiệp vụ |
| **Isolation** | Các transaction đồng thời nhìn và ghi dữ liệu theo mức cô lập được chọn | Cần thêm version, lock, constraint để tránh những cuộc đua |
| **Durability** | Commit được xác nhận nghĩa là dữ liệu được lưu theo bảo đảm DB | Mất phản hồi lúc COMMIT có thể khiến kết quả **chưa xác định** |

**Một decorator không tự tạo ra bảo đảm ACID.** Nó chỉ tạo ranh giới. Nếu Outbox dùng connection autocommit khác, lời gọi rollback trên connection của Course không hoàn tác được Outbox.

### Giao dịch cơ sở dữ liệu không phải giao dịch toàn hệ thống

Database không thể hoàn tác một email đã gửi hoặc yêu cầu thanh toán đã được provider thực hiện. Khi nhiều hệ thống tham gia, cần thiết kế **Outbox, idempotency, Saga hoặc compensation**, không coi DB transaction là lời giải cho mọi side effect.

## 2. Phản ví dụ: Use Case nhập ORM transaction API

~~~typescript
// PHẢN VÍ DỤ: Application phụ thuộc trực tiếp Prisma.
import { PrismaClient } from "@prisma/client";

export class EnrollLearnerBad {
  constructor(private readonly prisma: PrismaClient) {}

  async execute(input: { learnerId: string; courseId: string }) {
    return this.prisma.$transaction(async tx => {
      const row = await tx.course.findUnique({
        where: { id: input.courseId }
      });

      if (!row || row.occupied >= row.capacity) {
        return { kind: "REJECTED" };
      }

      await tx.course.update({
        where: { id: row.id },
        data: { occupied: { increment: 1 } }
      });

      await tx.enrollment.create({
        data: {
          courseId: input.courseId,
          learnerId: input.learnerId
        }
      });

      return { kind: "ENROLLED" };
    });
  }
}
~~~

Đoạn này có thể vận hành được trong một ứng dụng nhỏ, nhưng tạo coupling không cần thiết:

- Application phải import `PrismaClient`.
- Use Case biết schema, tên cột và cách ORM mô hình hóa transaction.
- Đổi ORM có thể buộc sửa luồng nghiệp vụ.
- Không thể kiểm thử Use Case thuần bằng các port có ý nghĩa nghiệp vụ.
- Điều kiện capacity và cập nhật trực tiếp có thể không bảo vệ được cuộc đua đồng thời.
- Khi thêm Outbox, mã hạ tầng lại xuất hiện ở cùng phương thức.

Một abstraction chỉ đổi `prisma.$transaction()` thành `db.transaction()` nhưng vẫn để Use Case biết connection và SQL **chưa giải quyết triệt để Dependency Rule**.

## 3. Decorator là gì trong ngữ cảnh Use Case?

**Decorator** là một đối tượng có cùng giao diện với đối tượng nó bao quanh nhưng bổ sung một trách nhiệm trước/sau khi chuyển tiếp lời gọi.

~~~typescript
export interface AsyncUseCase<Input, Output> {
  execute(input: Input): Promise<Output>;
}
~~~

Một transactional decorator thực hiện ý tưởng:

~~~text
TransactionalUseCase.execute(input)
  BEGIN
  Tạo những adapter gắn cùng transaction
  Tạo Use Case thực sự
  await UseCase.execute(input)
  COMMIT nếu operation hoàn tất hợp lệ
  ROLLBACK nếu operation ném lỗi trước COMMIT
  Trả Result cho caller khi COMMIT đã được xác nhận
~~~

Từ “decorator” **không bắt buộc** có cú pháp `@Transactional`. Có thể dùng một lớp bao, pure function wrapper, DI interceptor hoặc AOP. Các lựa chọn khác nhau về cách quản lý transaction context, propagation, testability và khả năng bị bỏ qua khi gọi nội bộ.

Điều phải giữ bất kể cách triển khai:

1. Application chỉ dùng Domain và các port do phía trong sở hữu.
2. Transaction runner, connection và session thuộc vòng ngoài.
3. Tất cả adapter ghi trong cùng Unit of Work phải dùng cùng transaction context.
4. Controller nhận kết quả thành công **sau khi COMMIT được xác nhận**.
5. Không nhầm một giá trị Result thông thường với tín hiệu rollback.

## 4. Hướng phụ thuộc và hướng gọi runtime

~~~mermaid
flowchart TB
    CTRL["HTTP Controller / CLI"] --> WRAP["Transactional Decorator<br/>Outer Adapter"]
    WRAP --> UC["EnrollLearner Use Case<br/>Application"]
    UC --> DOM["Course Entity<br/>Domain"]
    UC --> RP["CourseRepository / EnrollmentRepository<br/>Application Ports"]
    UC --> OP["OutboxWriter<br/>Application Port"]
    SQL["SQL Repository Adapters"] --> RP
    SQL --> DOM
    OUT["SQL Outbox Adapter"] --> OP
    WRAP --> RUNNER["SQL Transaction Runner"]
    ROOT["Composition Root"] --> CTRL
    ROOT --> WRAP
    ROOT --> SQL
    ROOT --> OUT
~~~

Mũi tên biểu diễn **phụ thuộc mã nguồn**, không phải hướng truyền dữ liệu. Tại runtime, Use Case gọi interface Repository; implementation của SQL adapter thực thi query. Application **không** import `SqlTransactionRunner` hoặc ORM concrete type.

~~~mermaid
sequenceDiagram
    participant C as Controller
    participant W as Transactional Wrapper
    participant T as Database Transaction
    participant U as EnrollLearner
    participant R as Scoped Repositories / Outbox

    C->>W: execute(input)
    W->>T: BEGIN
    W->>U: execute(input)
    U->>R: load / reserve / save / append
    R->>T: SELECT / UPDATE / INSERT / INSERT
    U-->>W: Result (chưa commit)
    W->>T: COMMIT
    T-->>W: Commit confirmed
    W-->>C: Result
~~~

Kết quả `ENROLLED` được Use Case tạo trước COMMIT chỉ là **dự kiến trong phạm vi transaction**. Wrapper không được trả nó cho caller sớm.

## 5. Ranh giới transaction nên rộng đến đâu?

“Bao Use Case” không có nghĩa **mọi dòng xử lý của Use Case phải nằm trong DB transaction**. Một transaction dài có thể giữ connection/lock qua network call chậm hoặc serialization.

| Bước | Đặt trong DB transaction? | Giải thích |
| --- | --- | --- |
| Parse HTTP JSON, kiểm tra kiểu | Thường không | Fail-fast, chưa cần DB |
| Xác thực principal | Thường trước transaction | Không đưa authentication framework vào Domain |
| Đọc trạng thái cần nhất quán để ghi | Có thể cần | Tùy isolation và invariant |
| UPDATE Course + INSERT Enrollment | Có | Một kết quả nghiệp vụ nguyên tử |
| INSERT transactional Outbox | Có | Event không tồn tại nếu ghi danh rollback |
| Gọi provider thanh toán/kiểm duyệt | Thường không | Network không được rollback bởi DB |
| Format View Model/HTTP response | Không | Trình bày không cần giữ session |
| Gửi email hoặc publish broker | Không; sau commit qua outbox | Không làm I/O ngoài nằm trong transaction |
| Truy vấn báo cáo phức tạp | Có thể là read-only snapshot | Phải chọn isolation theo yêu cầu dữ liệu |

Decorator bao trọn `execute()` thích hợp khi Use Case chủ yếu là **một đoạn xử lý DB ngắn**, không chứa các bước ngoài kéo dài. Với quy trình đa pha, có thể tách một transactional command/commit handler nhỏ hơn và giữ orchestration tổng thể ngoài phạm vi DB transaction.

## 6. Domain Entity chỉ biết invariant về chỗ học

~~~typescript
// domain/Course.ts
export type EnrollmentState = "OPEN" | "CLOSED";

export class Course {
  private occupied: number;

  constructor(
    readonly id: string,
    readonly enrollmentState: EnrollmentState,
    readonly capacity: number,
    occupied: number
  ) {
    if (!id.trim()) throw new Error("INVALID_COURSE_ID");

    if (enrollmentState !== "OPEN" &&
        enrollmentState !== "CLOSED") {
      throw new Error("INVALID_ENROLLMENT_STATE");
    }

    if (!Number.isSafeInteger(capacity) || capacity <= 0 ||
        !Number.isSafeInteger(occupied) || occupied < 0 ||
        occupied > capacity) {
      throw new Error("INVALID_COURSE_CAPACITY");
    }

    this.occupied = occupied;
  }

  reserveSeat(): "RESERVED" | "CLOSED" | "FULL" {
    if (this.enrollmentState !== "OPEN") return "CLOSED";
    if (this.occupied >= this.capacity) return "FULL";
    this.occupied++;
    return "RESERVED";
  }

  occupiedSeats(): number {
    return this.occupied;
  }
}
~~~

`Course.reserveSeat()` là hành vi **miền thuần**: thay đổi object trong bộ nhớ mà không chạy SQL. Entity không biết transaction, DB session hay HTTP Controller.

Nếu Repository save thất bại, object Course có thể đã tăng `occupied` trong bộ nhớ; **điều đó không chứng minh dữ liệu đã commit**. Không được sử dụng object cũ như snapshot đã lưu sau một version conflict hoặc rollback.

Mô hình sức chứa ở đây được đơn giản hóa để minh họa transaction. Dự án thật cần quyết định Course/Enrollment thuộc Aggregate nào, những thay đổi nào phải tăng version và quy tắc học viên có được ghi danh nhiều lần hay không.

## 7. Application ports không nhận SQL session

Use Case cần truy cập Course, kiểm tra ghi danh trùng, tạo Enrollment và ghi một event để worker xử lý sau commit.

~~~typescript
// application/ports/EnrollmentPorts.ts
import { Course } from "../../domain/Course";

export type LoadedCourse = Readonly<{
  course: Course;
  version: number;
}>;

export interface CourseRepository {
  loadForEnrollment(courseId: string): Promise<LoadedCourse | null>;

  saveIfVersionMatches(
    course: Course,
    expectedVersion: number
  ): Promise<"SAVED" | "VERSION_CONFLICT">;
}

export type NewEnrollment = Readonly<{
  id: string;
  courseId: string;
  learnerId: string;
  enrolledAtEpochMs: number;
}>;

export interface EnrollmentRepository {
  exists(courseId: string, learnerId: string): Promise<boolean>;

  // Database bảo vệ UNIQUE(course_id, learner_id).
  // Vi phạm constraint phải làm transaction thất bại.
  create(value: NewEnrollment): Promise<void>;
}

export type EnrollmentCreatedEvent = Readonly<{
  eventId: string;
  enrollmentId: string;
  courseId: string;
  learnerId: string;
  occurredAtEpochMs: number;
}>;

export interface OutboxWriter {
  append(event: EnrollmentCreatedEvent): Promise<void>;
}

export interface IdGenerator {
  next(): string;
}

export interface Clock {
  nowEpochMs(): number;
}
~~~

Đây là các **port theo nhu cầu nghiệp vụ**, không phải bản sao SQL/ORM. Không có `Prisma.TransactionClient`, `EntityManager` hoặc `DbContext` trong chữ ký.

**Quan trọng:** interface không tự bảo đảm atomicity. Chỉ khi các implementation thực sự chạy trên cùng transaction, lệnh save Course và insert Outbox mới rollback cùng nhau.

## 8. Use Case thực thi chính sách qua các port

~~~typescript
// application/EnrollLearner.ts
import {
  CourseRepository,
  EnrollmentRepository,
  OutboxWriter,
  IdGenerator,
  Clock
} from "./ports/EnrollmentPorts";

export type EnrollLearnerInput = Readonly<{
  courseId: string;
  learnerId: string;
}>;

export type EnrollLearnerResult =
  | Readonly<{ kind: "ENROLLED"; enrollmentId: string }>
  | Readonly<{
      kind: "REJECTED";
      reason:
        | "INVALID_INPUT"
        | "COURSE_NOT_FOUND"
        | "ALREADY_ENROLLED"
        | "COURSE_CLOSED"
        | "COURSE_FULL"
        | "VERSION_CONFLICT";
    }>;

export class EnrollLearner {
  constructor(
    private readonly courses: CourseRepository,
    private readonly enrollments: EnrollmentRepository,
    private readonly outbox: OutboxWriter,
    private readonly ids: IdGenerator,
    private readonly clock: Clock
  ) {}

  async execute(input: EnrollLearnerInput): Promise<EnrollLearnerResult> {
    if (![input.courseId, input.learnerId].every(
      value => typeof value === "string" && value.trim().length > 0
    )) {
      return { kind: "REJECTED", reason: "INVALID_INPUT" };
    }

    const loaded = await this.courses.loadForEnrollment(input.courseId);
    if (loaded === null) {
      return { kind: "REJECTED", reason: "COURSE_NOT_FOUND" };
    }

    if (await this.enrollments.exists(
      input.courseId, input.learnerId
    )) {
      return { kind: "REJECTED", reason: "ALREADY_ENROLLED" };
    }

    const seat = loaded.course.reserveSeat();
    if (seat === "CLOSED") {
      return { kind: "REJECTED", reason: "COURSE_CLOSED" };
    }
    if (seat === "FULL") {
      return { kind: "REJECTED", reason: "COURSE_FULL" };
    }

    const enrollmentId = this.ids.next();
    const now = this.clock.nowEpochMs();

    const saved = await this.courses.saveIfVersionMatches(
      loaded.course, loaded.version
    );

    if (saved === "VERSION_CONFLICT") {
      // Contract cam kết: không ghi khi trả conflict.
      return { kind: "REJECTED", reason: "VERSION_CONFLICT" };
    }

    // Lỗi ở hai bước sau phải được ném để transaction rollback.
    await this.enrollments.create({
      id: enrollmentId,
      courseId: input.courseId,
      learnerId: input.learnerId,
      enrolledAtEpochMs: now
    });

    await this.outbox.append({
      eventId: enrollmentId + ":created",
      enrollmentId,
      courseId: input.courseId,
      learnerId: input.learnerId,
      occurredAtEpochMs: now
    });

    return { kind: "ENROLLED", enrollmentId };
  }
}
~~~

**Các điều kiện của ví dụ:**

- `learnerId` đến từ principal đã xác thực ở input boundary. Nếu quản trị viên có quyền ghi danh thay, cần phân biệt actor/subject và kiểm tra authorization phía trong.
- `exists()` là kiểm tra hữu ích nhưng **không chống race**: phải có unique constraint trên (courseId, learnerId) trong DB.
- UPDATE Course phải có version/guard để hai request không lấy vượt sức chứa.
- Outbox là INSERT vào **cùng database** với Course/Enrollment, không phải lời gọi publish ra broker.
- Nếu INSERT Enrollment vi phạm UNIQUE hoặc Outbox insert thất bại, exception phải đi qua runner để rollback UPDATE Course.
- Ví dụ chưa mô hình hóa idempotency để trả đúng enrollmentId cũ sau khi mất phản hồi COMMIT; đó là phần thiết kế mở rộng.

Use Case không chứa `BEGIN`, `COMMIT`, `ROLLBACK` hoặc SQL. Nó mô tả chính sách và thứ tự thao tác có ý nghĩa.

## 9. Sai lầm: chỉ bọc một Use Case với Repository global

~~~typescript
// PHẢN VÍ DỤ: wrapper có thể không bao được I/O thực tế.
const useCase = new EnrollLearner(
  new SqlCourseRepository(globalConnection),
  new SqlEnrollmentRepository(globalConnection),
  new SqlOutboxWriter(globalConnection),
  ids, clock
);

const wrapped = new TransactionalWrapper(
  new TransactionRunner(otherConnectionPool),
  useCase
);
~~~

Nếu wrapper BEGIN trên connection A còn các Repository tiếp tục chạy autocommit trên connection B, C, D, **ROLLBACK A không hoàn tác dữ liệu từ B/C/D**. Không thể suy ra có giao dịch nguyên tử chỉ vì một decorator tồn tại.

Hai cơ chế thường dùng:

1. **Transaction scope tường minh:** runner bắt đầu transaction rồi tạo Repository/Outbox adapters từ **cùng SQL session**; Use Case được tạo trong scope.
2. **Scoped context do framework quản lý:** container/interceptor tự gắn session hiện hành cho các repository. Cách này phải được kiểm chứng trên từng framework, đặc biệt với async calls và request concurrency.

Ví dụ chính sẽ dùng **explicit scope** để ranh giới dễ nhìn và dễ kiểm thử.

## 10. Transaction API thuộc persistence adapter

~~~typescript
// adapters/persistence/SqlTransaction.ts
export interface SqlSession {
  oneOrNone(
    sql: string,
    params: readonly unknown[]
  ): Promise<unknown | null>;

  execute(
    sql: string,
    params: readonly unknown[]
  ): Promise<{ rowCount: number }>;
}

export interface SqlTransactionRunner {
  run<T>(
    work: (session: SqlSession) => Promise<T>
  ): Promise<T>;
}
~~~

`SqlSession` và `SqlTransactionRunner` là các interface **kỹ thuật ở vòng ngoài**, được phép biết SQL. Use Case không import chúng.

| Application port | Persistence adapter API |
| --- | --- |
| `saveIfVersionMatches(course, version)` | `execute(sql, params)` |
| `append(event)` | `INSERT INTO outbox_events ...` |
| Diễn đạt điều cần làm | Diễn đạt cách làm |
| Được Domain/Application sử dụng đúng phạm vi | Không được rò vào Domain/Application |
| Có thể fake ở unit test chính sách | Cần integration test với DB/driver |

Nếu hệ thống dùng ORM thay SQL, vẫn có thể dùng contract session tương đương ở vòng ngoài; không cần đổi Domain.

## 11. SQL TransactionRunner: BEGIN, COMMIT, ROLLBACK

~~~typescript
// adapters/persistence/PgTransactionRunner.ts
import {
  SqlSession,
  SqlTransactionRunner
} from "./SqlTransaction";

interface PgResult {
  rows: readonly unknown[];
  rowCount: number | null;
}

interface PgConnection {
  query(
    statement: string,
    params?: readonly unknown[]
  ): Promise<PgResult>;
  release(): void;
}

interface PgPoolLike {
  connect(): Promise<PgConnection>;
}

export class PgTransactionRunner implements SqlTransactionRunner {
  constructor(private readonly pool: PgPoolLike) {}

  async run<T>(
    work: (session: SqlSession) => Promise<T>
  ): Promise<T> {
    const client = await this.pool.connect();
    let commitAttempted = false;

    try {
      await client.query("BEGIN");

      const session: SqlSession = {
        oneOrNone: async (sql, params) => {
          const res = await client.query(sql, params);
          return res.rows[0] ?? null;
        },
        execute: async (sql, params) => {
          const res = await client.query(sql, params);
          return { rowCount: res.rowCount ?? 0 };
        }
      };

      const result = await work(session);
      commitAttempted = true;
      await client.query("COMMIT");

      return result; // Chỉ trả sau COMMIT đã được xác nhận.
    } catch (error) {
      if (!commitAttempted) {
        try {
          await client.query("ROLLBACK");
        } catch {
          // Production cần log rollback failure và loại bỏ
          // connection không còn tin cậy.
        }
      }
      // Nếu lỗi xảy ra khi COMMIT được gửi:
      // trạng thái có thể chưa xác định, không giả là rollback.
      throw error;
    } finally {
      client.release();
    }
  }
}
~~~

Đây là **mã minh họa**, chưa là transaction manager production hoàn chỉnh: cách driver tạo session, mức isolation, timeout, connection health và điều kiện discard connection cần được cấu hình riêng.

Ba quy tắc sống còn:

1. Mọi truy vấn của session dùng cùng `client` được giữ từ BEGIN tới COMMIT.
2. Runner **await** toàn bộ `work(session)`; không commit trong khi còn promise ghi chưa hoàn thành.
3. Lỗi trước COMMIT kích hoạt rollback attempt, nhưng mất kết nối trong lúc COMMIT **không chứng minh** transaction đã rollback. Cần xử lý unknown outcome/idempotency.

## 12. Course Repository được gắn với SQL session

~~~typescript
// adapters/persistence/SqlCourseRepository.ts
import {
  CourseRepository,
  LoadedCourse
} from "../../application/ports/EnrollmentPorts";
import { Course, EnrollmentState } from "../../domain/Course";
import { SqlSession } from "./SqlTransaction";

type CourseRow = Readonly<{
  courseId: string;
  state: EnrollmentState;
  capacity: number;
  occupied: number;
  version: number;
}>;

function parseCourseRow(raw: unknown): CourseRow {
  if (raw === null || typeof raw !== "object" ||
      Array.isArray(raw)) {
    throw new Error("INVALID_COURSE_ROW");
  }

  const row = raw as Record<string, unknown>;
  if (typeof row.course_id !== "string" ||
      (row.enrollment_state !== "OPEN" &&
       row.enrollment_state !== "CLOSED") ||
      typeof row.capacity !== "number" ||
      typeof row.occupied !== "number" ||
      typeof row.version !== "number" ||
      !Number.isSafeInteger(row.capacity) ||
      !Number.isSafeInteger(row.occupied) ||
      !Number.isSafeInteger(row.version) ||
      row.version < 0) {
    throw new Error("INVALID_COURSE_ROW");
  }

  return {
    courseId: row.course_id,
    state: row.enrollment_state,
    capacity: row.capacity,
    occupied: row.occupied,
    version: row.version
  };
}

export class SqlCourseRepository implements CourseRepository {
  constructor(private readonly session: SqlSession) {}

  async loadForEnrollment(
    courseId: string
  ): Promise<LoadedCourse | null> {
    const raw = await this.session.oneOrNone(
      "SELECT course_id, enrollment_state, capacity, " +
      "occupied, version FROM courses WHERE course_id = $1",
      [courseId]
    );
    if (raw === null) return null;

    const row = parseCourseRow(raw);
    return {
      course: new Course(
        row.courseId, row.state, row.capacity, row.occupied
      ),
      version: row.version
    };
  }

  async saveIfVersionMatches(
    course: Course,
    expectedVersion: number
  ): Promise<"SAVED" | "VERSION_CONFLICT"> {
    const result = await this.session.execute(
      "UPDATE courses " +
      "SET occupied = $2, version = version + 1 " +
      "WHERE course_id = $1 AND version = $3 " +
      "AND enrollment_state = 'OPEN' AND occupied < capacity",
      [course.id, course.occupiedSeats(), expectedVersion]
    );

    return result.rowCount === 1
      ? "SAVED"
      : "VERSION_CONFLICT";
  }
}
~~~

Mapper bảo vệ hợp đồng dữ liệu persisted và khởi tạo **Entity thực**, không ép một ORM proxy thành Domain Entity. Lệnh UPDATE dùng version để ngăn ghi đè snapshot cũ và điều kiện capacity để tránh vượt chỗ.

**Điều kiện quan trọng:** mọi thao tác làm thay đổi `occupied`, `capacity` hoặc trạng thái có liên quan đến invariant phải dùng cơ chế version/locking nhất quán. Nếu một đường ghi khác bỏ qua version, optimistic check có thể không phát hiện thay đổi.

## 13. Enrollment và Outbox adapter dùng cùng session

~~~typescript
// adapters/persistence/SqlEnrollmentRepository.ts
import {
  EnrollmentRepository,
  NewEnrollment
} from "../../application/ports/EnrollmentPorts";
import { SqlSession } from "./SqlTransaction";

export class SqlEnrollmentRepository implements EnrollmentRepository {
  constructor(private readonly session: SqlSession) {}

  async exists(courseId: string, learnerId: string): Promise<boolean> {
    const row = await this.session.oneOrNone(
      "SELECT 1 FROM enrollments " +
      "WHERE course_id = $1 AND learner_id = $2",
      [courseId, learnerId]
    );
    return row !== null;
  }

  async create(value: NewEnrollment): Promise<void> {
    await this.session.execute(
      "INSERT INTO enrollments " +
      "(enrollment_id, course_id, learner_id, enrolled_at_epoch_ms) " +
      "VALUES ($1, $2, $3, $4)",
      [value.id, value.courseId, value.learnerId,
       value.enrolledAtEpochMs]
    );
  }
}
~~~

~~~typescript
// adapters/persistence/SqlOutboxWriter.ts
import {
  OutboxWriter,
  EnrollmentCreatedEvent
} from "../../application/ports/EnrollmentPorts";
import { SqlSession } from "./SqlTransaction";

export class SqlOutboxWriter implements OutboxWriter {
  constructor(private readonly session: SqlSession) {}

  async append(event: EnrollmentCreatedEvent): Promise<void> {
    await this.session.execute(
      "INSERT INTO outbox_events " +
      "(event_id, event_type, payload_json, occurred_at_epoch_ms) " +
      "VALUES ($1, $2, $3::jsonb, $4)",
      [
        event.eventId,
        "EnrollmentCreated",
        JSON.stringify(event),
        event.occurredAtEpochMs
      ]
    );
  }
}
~~~

Các implementation ở những file khác nhau nhưng cùng nhận `SqlSession` của transaction đang chạy. **Chúng không mở connection/transaction mới trong mỗi method.**

Các constraint minh họa:

~~~sql
-- Cấu hình qua migration thích hợp, không chạy lại mù quáng.
ALTER TABLE enrollments
  ADD CONSTRAINT unique_course_learner
  UNIQUE (course_id, learner_id);

ALTER TABLE courses
  ADD CONSTRAINT course_occupied_in_range
  CHECK (occupied >= 0 AND occupied <= capacity);

ALTER TABLE outbox_events
  ADD CONSTRAINT unique_outbox_event_id UNIQUE (event_id);
~~~

UNIQUE bảo vệ khi hai transaction đều vượt qua `exists()`. CHECK bổ sung hàng rào cuối cho sức chứa. Nếu một INSERT ném lỗi, runner phải rollback cả cập nhật Course; không được nuốt lỗi và commit nửa chừng.

## 14. Transactional decorator tạo Use Case trong phạm vi transaction

~~~typescript
// adapters/transaction/TransactionalUseCase.ts
import {
  SqlSession,
  SqlTransactionRunner
} from "../persistence/SqlTransaction";

export interface AsyncUseCase<Input, Output> {
  execute(input: Input): Promise<Output>;
}

export class TransactionalUseCase<Input, Output>
  implements AsyncUseCase<Input, Output> {
  constructor(
    private readonly runner: SqlTransactionRunner,
    private readonly createInsideTransaction: (
      session: SqlSession
    ) => AsyncUseCase<Input, Output>
  ) {}

  execute(input: Input): Promise<Output> {
    return this.runner.run(async session => {
      const inner = this.createInsideTransaction(session);
      return inner.execute(input);
    });
  }
}
~~~

Wrapper tạo **Use Case instance cho transaction hiện hành**. Nó có cùng hợp đồng `execute(input)` như handler gốc, nhờ vậy HTTP/CLI không cần biết SQL.

Ưu điểm so với `new Wrapper(existingUseCase, runner)` là **Repository bindings được tạo từ session vừa BEGIN**, thay vì có nguy cơ giữ connection autocommit cũ.

## 15. Composition Root gắn đúng các scoped adapters

~~~typescript
// main/compositionRoot.ts — wiring minh họa
import {
  EnrollLearner,
  EnrollLearnerInput,
  EnrollLearnerResult
} from "../application/EnrollLearner";
import {
  TransactionalUseCase
} from "../adapters/transaction/TransactionalUseCase";
import {
  PgTransactionRunner
} from "../adapters/persistence/PgTransactionRunner";
import {
  SqlCourseRepository
} from "../adapters/persistence/SqlCourseRepository";
import {
  SqlEnrollmentRepository
} from "../adapters/persistence/SqlEnrollmentRepository";
import {
  SqlOutboxWriter
} from "../adapters/persistence/SqlOutboxWriter";

// pgPool, ids, clock do bootstrap cung cấp.
const runner = new PgTransactionRunner(pgPool);

export const enrollHandler =
  new TransactionalUseCase<EnrollLearnerInput, EnrollLearnerResult>(
    runner,
    session => new EnrollLearner(
      new SqlCourseRepository(session),
      new SqlEnrollmentRepository(session),
      new SqlOutboxWriter(session),
      ids,
      clock
    )
  );
~~~

Controller chỉ cần một handler:

~~~typescript
type EnrollHandler = {
  execute(input: EnrollLearnerInput): Promise<EnrollLearnerResult>;
};

const handler: EnrollHandler = enrollHandler;
~~~

**Composition Root được phép biết implementation concrete** để lắp ghép. Use Case không phải đổi nếu sau này chuyển từ PostgreSQL sang một adapter lưu trữ khác.

Cần bảo đảm **mọi entry point** thực thi lệnh ghi danh (HTTP, CLI, message handler) đều gọi qua ranh giới transaction như thiết kế. Một đường gọi Use Case trực tiếp với adapters autocommit sẽ phá bảo đảm nguyên tử.

## 16. Cấu hình ngoài hoặc AOP thay cho decorator viết tay

Một số DI/AOP framework có interceptor cho transaction; có thể cấu hình ở vòng ngoài mà không sửa class Use Case:

~~~text
# Cấu hình KHÁI NIỆM, không phải syntax YAML của framework cụ thể.
handler: EnrollLearner
interceptors:
  - transaction:
      datasource: primary
      propagation: join_current
      isolation: configured_for_workflow
      rollback_on: exception
scope: operation
~~~

Runtime proxy/interceptor có nhiệm vụ mở transaction, gắn session phù hợp cho repository, gọi handler, await Promise, commit/rollback và dọn transaction context.

**Ưu điểm:** ít wrapper thủ công; có thể tập trung transaction policy, tracing và metrics.

**Hạn chế:** hành vi dễ bị ẩn; nếu DI wiring không đúng hoặc method không đi qua proxy, giao dịch không tồn tại dù annotation/config có vẻ đúng.

### Annotation trong Application là một đánh đổi

~~~typescript
// Ví dụ khái niệm cho một coupling có thể xuất hiện.
@Transactional()
class EnrollLearner {
  // ...
}
~~~

Nếu `@Transactional` import từ ORM/framework thì Application lại phụ thuộc tầng ngoài. Marker annotation tự định nghĩa không phụ thuộc framework có thể giảm coupling import, nhưng vẫn đưa transaction metadata vào mã nghiệp vụ. Với mục tiêu tách nghiêm ngặt, **cấu hình bên ngoài hoặc composition wrapper** thường rõ ràng hơn.

Không có quy tắc “mọi annotation đều sai” tuyệt đối. Cần đánh giá khả năng thay implementation, mức phụ thuộc và tính minh bạch của flow.

## 17. Những bẫy AOP: self-invocation, context và proxy

Một số framework dựa vào proxy nên cần kiểm chứng:

**Self-invocation:** một phương thức nội bộ gọi `this.innerMethod()` có thể bỏ qua interceptor trên `innerMethod()`. Hành vi này phụ thuộc cơ chế proxy/weaving của framework cụ thể.

**Async propagation:** repository có thể cần đọc transaction context qua async-local/thread-local storage. Phải kiểm tra context đi đúng qua `await`, callback, job, promise chain và request đồng thời.

**Khởi tạo thủ công:** test, CLI hoặc worker dùng `new EnrollLearner(...)` trực tiếp sẽ bỏ qua advice đã đăng ký trong DI container.

**Nested calls:** nếu Use Case A gọi B, một proxy khác có thể mở transaction mới thay vì tham gia transaction hiện hành.

**Lifecycle:** session theo request/operation không được tồn tại trong singleton shared-state hoặc một biến global dễ lẫn giữa request.

**Method interception:** visibility/final method/constructor và cách framework tạo proxy có thể quyết định method nào thực sự được bao.

**Cách bảo vệ:** test integration từ entry point thật, quan sát BEGIN/COMMIT và xác nhận tất cả adapter dùng cùng connection. Decorator thủ công thường dễ nhìn hơn; AOP phù hợp khi nhóm đã có hạ tầng và kiểm thử đủ mạnh.

## 18. Transaction “đúng code” chưa chắc “đúng ngữ nghĩa”

Có ba loại sự kiện cần phân biệt:

- **Use Case quyết định từ chối trước ghi:** có thể trả `REJECTED` bình thường; transaction không có thay đổi để rollback.
- **Một câu ghi đã thành công, câu tiếp theo lỗi:** cần rollback toàn bộ những câu ghi của cùng transaction.
- **COMMIT đã được gửi nhưng mất phản hồi:** có thể đã commit hoặc không; phải xử lý **unknown outcome**.

Những trường hợp này có tác động khác nhau lên Result mapping, retry và idempotency. Chỉ nhìn thấy phương thức `execute()` được bao trong một class `TransactionalUseCase` không đủ để kết luận mọi trường hợp đã đúng.

---

## 19. Kết quả REJECTED không tự động kích hoạt ROLLBACK

Một transaction runner phổ biến làm việc theo nguyên tắc:

~~~typescript
async function runTransaction<T>(
  action: () => Promise<T>
): Promise<T> {
  await begin();
  try {
    const output = await action();
    await commit();
    return output;
  } catch (error) {
    await rollback();
    throw error;
  }
}
~~~

Nếu Use Case trả một đối tượng như:

~~~typescript
{ kind: "REJECTED", reason: "ALREADY_ENROLLED" }
~~~

thì Promise **đã resolve thành công** theo cơ chế JavaScript. Runner không tự biết `REJECTED` có nghĩa “hoàn tác tất cả thay đổi”.

### Ba cách thiết kế an toàn

**1. Từ chối trước lệnh ghi.** Kiểm tra input, phân quyền, trạng thái và các điều kiện có thể xác định trước, rồi mới ghi. Đây là hướng dùng cho `EnrollLearner`: các kết quả từ chối thông thường xảy ra trước ghi; `VERSION_CONFLICT` là kết quả UPDATE có điều kiện cam kết không thay đổi gì.

**2. Ném lỗi buộc rollback khi thất bại sau ghi.** Nếu INSERT Enrollment vi phạm unique constraint sau khi UPDATE Course đã thành công, adapter phải ném exception; wrapper rollback rồi outer boundary có thể chuyển lỗi đặc thù thành Result.

**3. Transaction outcome/rollback-only tường minh.** Một số transaction managers cho phép đánh dấu rollback-only hoặc trả một loại `TransactionOutcome` riêng. Cách này phù hợp khi nghiệp vụ cần diễn đạt lỗi dự kiến sau ghi mà không muốn ném exception, nhưng phải xác định rõ semantics và test.

Ví dụ chỉ map lỗi **sau khi transactional handler đã thất bại**:

~~~typescript
class DuplicateEnrollmentDuringCommit extends Error {}

async function handleEnroll(
  handler: {
    execute(input: EnrollLearnerInput): Promise<EnrollLearnerResult>;
  },
  input: EnrollLearnerInput
): Promise<EnrollLearnerResult> {
  try {
    return await handler.execute(input);
  } catch (error) {
    if (error instanceof DuplicateEnrollmentDuringCommit) {
      // Adapter/runner đã phải rollback trước khi tới đây.
      return {
        kind: "REJECTED",
        reason: "ALREADY_ENROLLED"
      };
    }
    throw error;
  }
}
~~~

Đoạn code là **minh họa phân tầng xử lý lỗi**. Trong production, SQL adapter cần nhận diện constraint đúng để chuyển sang lỗi phù hợp; nếu rollback thất bại hoặc COMMIT chưa xác định thì không được tuyên bố chắc rằng giao dịch đã hoàn tác.

**Không catch-all rồi trả `REJECTED` trong chính Use Case sau UPDATE**, vì decorator có thể COMMIT một phần các thay đổi.

## 20. Nested Use Case và propagation của transaction

Giả sử Use Case A gọi Use Case B, và cả hai đều có transactional decorator. Cách nested transaction hoạt động phải được thiết kế có chủ đích.

| Chiến lược | Ý nghĩa | Hệ quả |
| --- | --- | --- |
| **Join current** | B tham gia transaction của A nếu đang có | Cùng commit/rollback, phải chia sẻ context |
| **Create new** | B tạo transaction độc lập | B có thể commit rồi A rollback |
| **Savepoint/Nested** | B sử dụng savepoint trong transaction cha | Không tạo commit độc lập; phụ thuộc DB/framework |
| **No transaction** | B chạy ngoài transaction | Cần chấp nhận cơ chế nhất quán riêng |

Các tên `REQUIRED`, `REQUIRES_NEW` hay `NESTED` xuất hiện ở một số framework, nhưng **ngữ nghĩa và giới hạn thực tế phải kiểm tra theo stack đang dùng**, không suy diễn đồng nhất.

### Trường hợp nguy hiểm

~~~text
A bắt đầu Transaction TA
  B bắt đầu Transaction TB trên connection khác
    INSERT notification_job
    COMMIT TB
  A tiếp tục cập nhật Course
  A gặp lỗi
  ROLLBACK TA

Kết quả: notification_job đã commit dù Course chưa thành công.
~~~

Đây có thể là hành vi hợp lệ **nếu** B được thiết kế như tác vụ độc lập có compensation. Nhưng nếu yêu cầu là một workflow nguyên tử, cách cấu hình đó sai.

**Khuyến nghị:** đặt transaction boundary tại **mức công việc nghiệp vụ cần nguyên tử**, không tự động bọc mọi service method thành transaction riêng rồi hy vọng chúng phối hợp đúng.

### Self-invocation và proxy

Với AOP dựa trên proxy, một lời gọi `this.innerMethod()` có thể không qua proxy và không kích hoạt transaction advice trên method đó. Điều này là một **giới hạn có thể xảy ra**, không phải hành vi của mọi framework. Integration test theo đường gọi thực giúp phát hiện.

## 21. Isolation và concurrency: Decorator không chống oversell

Hai người học cùng tranh chỗ cuối:

~~~text
Course có capacity=10, occupied=9, version=12.

Transaction A đọc version=12, còn 1 chỗ.
Transaction B đọc version=12, còn 1 chỗ.
A tăng occupied lên 10, ghi version=13.
B cũng cố ghi từ snapshot version=12.
~~~

Nếu không bảo vệ concurrency, cả hai Enrollment có thể được tạo, trong khi counter Course vẫn phản ánh một chỗ. Transaction tự thân không bảo đảm rằng mọi mức isolation đều ngăn được mọi cuộc đua.

Trong ví dụ đã triển khai:

~~~sql
UPDATE courses
SET occupied = $2, version = version + 1
WHERE course_id = $1
  AND version = $3
  AND enrollment_state = 'OPEN'
  AND occupied < capacity;
~~~

Hai transaction dùng cùng expectedVersion sẽ không cùng UPDATE thành công. Cần thêm UNIQUE trên cặp học viên/khóa học và đảm bảo **mọi đường ghi làm thay đổi Aggregate đều tuân thủ version/locking policy**.

| Anomaly hoặc rủi ro | Ví dụ | Biện pháp xem xét |
| --- | --- | --- |
| **Lost update** | Hai lệnh ghi từ cùng snapshot cũ | Version check hoặc row lock |
| **Non-repeatable read** | Đọc cùng row hai lần thấy khác | Snapshot/isolation phù hợp |
| **Phantom** | Hai lần query cùng điều kiện cho tập row khác | Serializable/predicate lock hoặc thiết kế khác |
| **Write skew** | Hai transaction cập nhật row khác nhau và cùng phá invariant liên-row | Constraint, lock/serializable hoặc đổi Aggregate |
| **Deadlock** | Hai transaction lock resource theo thứ tự khác | Lock order ổn định, retry có giới hạn |
| **Trùng Enrollment** | Hai request qua kiểm tra exists cùng lúc | Unique constraint và xử lý conflict |

`READ COMMITTED`, `REPEATABLE READ` và `SERIALIZABLE` có các bảo đảm khác nhau tùy database. **Không chỉ tăng isolation một cách mù quáng**; phải xác định invariant, khóa/constraint, chi phí và phương án xử lý serialization failure.

## 22. Tránh giữ transaction qua lời gọi ngoài chậm

Một Use Case có thể kiểm tra nội dung qua provider, gọi thanh toán hoặc gửi email. Nếu lời gọi mạng dài nằm trong callback DB transaction, connection và lock có thể bị giữ lâu, đồng thời rollback DB vẫn không hủy được side effect ngoài.

~~~typescript
// PHẢN VÍ DỤ: giữ transaction trong lúc chờ bên ngoài.
return runner.run(async session => {
  const course = await repository(session).load(courseId);
  const decision = await externalReviewApi.review(course);
  await repository(session).save(course, decision);
});
~~~

Những rủi ro:

- Chờ mạng làm tăng độ dài transaction và thời gian giữ connection.
- Timeout/provider retry tạo áp lực lên DB và lock.
- Provider có thể đã lưu review hoặc thu phí dù DB rollback.
- Sau khi provider trả lời, dữ liệu Course có thể đã thay đổi; quyết định dựa trên snapshot cũ.
- Retry toàn transaction có thể gọi provider nhiều lần.

Một workflow thay thế:

~~~mermaid
flowchart TD
    INPUT["Nhận request + auth"] --> PREP["Chuẩn bị dữ liệu / snapshot có version"]
    PREP --> EXTERNAL["Gọi provider ngoài DB transaction"]
    EXTERNAL --> TX["BEGIN transaction ngắn"]
    TX --> RECHECK["Kiểm tra lại version, quyền, invariant"]
    RECHECK --> WRITE["UPDATE Entity + INSERT Outbox"]
    WRITE --> COMMIT["COMMIT"]
    COMMIT --> WORKER["Worker xử lý side effect sau commit"]
~~~

Cách này phải **xác nhận lại điều kiện** trước khi ghi. Nếu review chỉ có giá trị với một hash nội dung, commit cần kiểm tra nội dung hiện tại có đúng hash đã review. Với workflow phức tạp, Saga/state machine có thể phù hợp hơn một decorator duy nhất.

## 23. Transactional Outbox cho side effect sau commit

Thay vì gửi message hoặc email ngay trong transaction, Use Case chỉ ghi một **ý định bền vững** vào bảng Outbox thuộc cùng database.

~~~mermaid
sequenceDiagram
    participant U as Use Case
    participant DB as Database
    participant W as Outbox Worker
    participant B as Broker

    U->>DB: BEGIN
    U->>DB: UPDATE Course
    U->>DB: INSERT Enrollment
    U->>DB: INSERT Outbox Event
    U->>DB: COMMIT
    DB-->>U: COMMIT confirmed
    W->>DB: Poll/claim pending events
    DB-->>W: EnrollmentCreated
    W->>B: Publish event
    B-->>W: Acknowledge
    W->>DB: Mark as delivered
~~~

Bảo đảm trọng tâm: nếu Course/Enrollment rollback thì event Outbox cũng rollback. Nếu commit thành công, có một event bền vững để worker tiếp tục sau khi request process dừng.

**Không phải exactly-once delivery:** worker có thể publish thành công rồi chết trước khi ghi delivered. Lần sau có thể gửi lại. Consumer cần deduplicate/idempotency dựa trên `eventId` và business key thích hợp.

Outbox cần chính sách claim khi nhiều worker, retry/backoff, dead-letter, quan sát backlog và bảo vệ dữ liệu cá nhân trong payload. Những việc đó thuộc integration/worker adapter, không phải Domain Entity hoặc Presenter.

## 24. Mất phản hồi COMMIT và yêu cầu idempotency

Tình huống có thể xảy ra:

~~~text
Client gửi yêu cầu ghi danh.
Server thực hiện mọi SQL thành công.
Server gửi COMMIT.
Kết nối đứt trước khi server nhận phản hồi COMMIT.
Server không biết transaction đã commit chưa.
Client gửi lại cùng yêu cầu.
~~~

Nếu server tự giả định giao dịch đầu rollback rồi tạo lệnh mới, có thể gây trùng side effect hoặc trả kết quả không nhất quán.

Các biện pháp:

- Client cung cấp **idempotency key/requestId ổn định** cho cùng một ý định.
- Database có UNIQUE constraint (courseId, learnerId) và eventId.
- Có thể lưu **command result/idempotency record** cùng transaction để replay kết quả chính xác.
- Khi outcome chưa xác định, tra cứu dựa trên requestId/business identity thay vì retry vô điều kiện.
- Không sinh một requestId mới mỗi lần retry cùng ý định.
- Phân biệt các tình trạng **REJECTED**, **COMMITTED**, **UNKNOWN** trong xử lý lỗi vận hành.
- Không trả “đã ghi danh” cho caller khi COMMIT chưa được xác nhận, cũng không khẳng định “chưa ghi” nếu có thể đã commit.

Ví dụ input mở rộng:

~~~typescript
export type IdempotentEnrollInput = Readonly<{
  courseId: string;
  learnerId: string;
  requestId: string;
}>;
~~~

Đây là **mở rộng thiết kế** so với EnrollLearner ở phần trước. Để trả lại đúng `enrollmentId` sau retry, phải có bảng idempotency lưu kết quả đã commit và kiểm tra quyền sở hữu key. Chỉ thêm một field `requestId` không tự mang lại idempotency.

## 25. Retry chỉ với lỗi phù hợp và thao tác có thể lặp lại an toàn

Serialization failure, deadlock victim và một số lỗi transient có thể cho phép retry. Nhưng không nên bọc mọi transaction trong một vòng retry vô hạn.

Một helper **khái niệm**:

~~~typescript
async function retrySerializable<T>(
  action: () => Promise<T>,
  isRetryable: (error: unknown) => boolean,
  maxAttempts = 3
): Promise<T> {
  for (let attempt = 1; attempt <= maxAttempts; attempt++) {
    try {
      return await action();
    } catch (error) {
      if (!isRetryable(error) || attempt === maxAttempts) {
        throw error;
      }
      // Production cần backoff/jitter có giới hạn.
    }
  }
  throw new Error("UNREACHABLE");
}
~~~

**Điều kiện trước khi retry:**

1. Đã xác minh lỗi thuộc loại *retriable* theo database/driver.
2. Lần thử trước **đã rollback hoặc chưa bắt đầu commit** theo thông tin tin cậy.
3. Mỗi lần thử **tải snapshot mới và áp lại Domain policy**, không dùng Entity đã mutate từ lần thất bại.
4. Không gọi external provider không idempotent trong phần được retry.
5. Có giới hạn số lần, backoff, timeout và metrics.
6. Lỗi COMMIT chưa xác định **không** được đối xử giống serialization failure trước COMMIT.

Version conflict là kết quả có nghĩa với Use Case; việc tự retry toàn bộ Use Case là một **chính sách ứng dụng cần cân nhắc**, không phải hành vi mặc định của decorator.

## 26. Read-only Use Case có transaction policy khác

Không phải mọi Use Case cần write transaction:

| Use Case | Chính sách thường phù hợp | Lý do |
| --- | --- | --- |
| `GetCourseSummary` đọc một query | Không nhất thiết mở transaction tường minh | Có thể chỉ cần một snapshot query |
| `GetRevenueReport` chạy nhiều truy vấn | Read-only snapshot khi cần | Tránh tổng hợp các thời điểm lệch nhau |
| `EnrollLearner` ghi Course/Enrollment/Outbox | Write transaction ngắn | Phải commit cùng nhau |
| `PublishCourse` ghi trạng thái và event | Write transaction/atomic commit | Invariant và outbox |
| `SendWelcomeEmailWorker` | Giao dịch nhỏ để claim/mark, I/O email ở ngoài | Không giữ DB transaction khi gọi email |

Không nên tự động bao **mọi GET** trong transaction write kéo dài. Đồng thời, một truy vấn đọc nhiều bước có yêu cầu nhất quán mạnh vẫn có thể cần transaction read-only với isolation phù hợp.

## 27. Unit test Use Case không cần SQL transaction

Khi Application chỉ nhận các ports, kiểm thử nghiệp vụ bằng fake Repository và Outbox rất đơn giản.

~~~typescript
// tests/EnrollLearner.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import { Course } from "../domain/Course";
import { EnrollLearner } from "../application/EnrollLearner";
import {
  CourseRepository,
  EnrollmentRepository,
  OutboxWriter
} from "../application/ports/EnrollmentPorts";

function fixture(course: Course | null, alreadyEnrolled = false) {
  const calls: string[] = [];

  const courses: CourseRepository = {
    loadForEnrollment: async () => {
      calls.push("load");
      return course === null ? null : { course, version: 7 };
    },
    saveIfVersionMatches: async () => {
      calls.push("save");
      return "SAVED";
    }
  };

  const enrollments: EnrollmentRepository = {
    exists: async () => {
      calls.push("exists");
      return alreadyEnrolled;
    },
    create: async () => {
      calls.push("create");
    }
  };

  const outbox: OutboxWriter = {
    append: async () => {
      calls.push("outbox");
    }
  };

  return {
    useCase: new EnrollLearner(
      courses, enrollments, outbox,
      { next: () => "enrollment-1" },
      { nowEpochMs: () => 1767225600000 }
    ),
    calls
  };
}

test("Course đóng thì không có lệnh ghi", async () => {
  const f = fixture(new Course("c1", "CLOSED", 10, 2));

  const result = await f.useCase.execute({
    courseId: "c1", learnerId: "l1"
  });

  assert.deepEqual(result, {
    kind: "REJECTED", reason: "COURSE_CLOSED"
  });
  assert.deepEqual(f.calls, ["load", "exists"]);
});

test("đủ điều kiện: lưu theo đúng thứ tự", async () => {
  const f = fixture(new Course("c1", "OPEN", 10, 2));

  const result = await f.useCase.execute({
    courseId: "c1", learnerId: "l1"
  });

  assert.deepEqual(result, {
    kind: "ENROLLED", enrollmentId: "enrollment-1"
  });
  assert.deepEqual(f.calls, [
    "load", "exists", "save", "create", "outbox"
  ]);
});

test("đã ghi danh thì không tăng số chỗ", async () => {
  const course = new Course("c1", "OPEN", 10, 2);
  const f = fixture(course, true);

  const result = await f.useCase.execute({
    courseId: "c1", learnerId: "l1"
  });

  assert.deepEqual(result, {
    kind: "REJECTED", reason: "ALREADY_ENROLLED"
  });
  assert.equal(course.occupiedSeats(), 2);
  assert.deepEqual(f.calls, ["load", "exists"]);
});
~~~

Những test này bảo vệ **chính sách và thứ tự orchestration**. Chúng chưa chứng minh transaction thực sự rollback trên database; đó là trách nhiệm của wrapper/integration tests.

## 28. Unit test transactional decorator

Một fake runner có thể xác nhận wrapper chỉ trả Result sau COMMIT và gửi lỗi đến ROLLBACK.

~~~typescript
// tests/TransactionalUseCase.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import {
  TransactionalUseCase
} from "../adapters/transaction/TransactionalUseCase";
import {
  SqlSession,
  SqlTransactionRunner
} from "../adapters/persistence/SqlTransaction";

function runner(log: string[]): SqlTransactionRunner {
  const session: SqlSession = {
    oneOrNone: async () => null,
    execute: async () => ({ rowCount: 1 })
  };

  return {
    run: async work => {
      log.push("BEGIN");
      try {
        const result = await work(session);
        log.push("COMMIT");
        return result;
      } catch (error) {
        log.push("ROLLBACK");
        throw error;
      }
    }
  };
}

test("COMMIT xảy ra trước khi wrapper trả kết quả", async () => {
  const log: string[] = [];

  const decorated = new TransactionalUseCase(
    runner(log),
    _session => ({
      execute: async (_input: number) => {
        log.push("USE_CASE");
        return { kind: "DONE" as const };
      }
    })
  );

  assert.deepEqual(
    await decorated.execute(1),
    { kind: "DONE" }
  );
  assert.deepEqual(log, ["BEGIN", "USE_CASE", "COMMIT"]);
});

test("exception trong Use Case dẫn đến rollback", async () => {
  const log: string[] = [];

  const decorated = new TransactionalUseCase(
    runner(log),
    _session => ({
      execute: async (_input: number): Promise<void> => {
        log.push("USE_CASE");
        throw new Error("OUTBOX_INSERT_FAILED");
      }
    })
  );

  await assert.rejects(
    () => decorated.execute(1),
    /OUTBOX_INSERT_FAILED/
  );
  assert.deepEqual(log, ["BEGIN", "USE_CASE", "ROLLBACK"]);
});

test("REJECTED resolve thông thường vẫn commit", async () => {
  const log: string[] = [];

  const decorated = new TransactionalUseCase(
    runner(log),
    _session => ({
      execute: async (_input: number) => ({
        kind: "REJECTED" as const
      })
    })
  );

  assert.equal((await decorated.execute(1)).kind, "REJECTED");
  assert.deepEqual(log, ["BEGIN", "COMMIT"]);
});
~~~

Test thứ ba xác minh một **đặc điểm thiết kế quan trọng**, không phải lỗi của runner: nếu Use Case muốn rollback sau khi đã ghi, nó phải báo bằng cơ chế mà runner hiểu; giá trị REJECTED đơn thuần không tự rollback.

## 29. Integration test chứng minh tính nguyên tử thật

Để bảo đảm ba adapter cùng connection và rollback đúng, cần fault injection với database/ORM thật.

### Trường hợp Outbox insert lỗi

~~~text
GIVEN
  Course C có capacity=10, occupied=4, version=7
  Learner L chưa có Enrollment
  Outbox INSERT được cấu hình để thất bại trong test

WHEN
  TransactionalUseCase.execute({ courseId: C, learnerId: L })

THEN
  Không trả ENROLLED
  SELECT courses: occupied vẫn 4, version vẫn 7
  SELECT enrollments: không có cặp C-L
  SELECT outbox_events: không có sự kiện tương ứng
  Connection/transaction scope được kết thúc đúng
~~~

Đây là test **giữa các câu ghi**, không chỉ mock `SqlSession.execute()`. Một fake có thể ghi log ROLLBACK nhưng không bao giờ rollback một row thực.

### Trường hợp cạnh tranh chỗ cuối

~~~text
Course có capacity=10, occupied=9, version=12.

Transaction A và B cùng load version=12.
A và B đều cố ghi danh.
Kỳ vọng:
  Tối đa một transaction ghi thành công.
  occupied không vượt 10.
  Số Enrollment tương ứng với chỗ đã ghi.
  Chỉ Enrollment đã commit mới có outbox event.
~~~

Dùng **barrier/latch** để điều khiển hai giao dịch tranh chấp thay vì chỉ `sleep()` hy vọng tạo race.

### Kiểm tra thực tế AOP

Nếu dùng framework interceptor, test phải gọi qua **entry point thực** (HTTP/DI proxy), không chỉ `new EnrollLearner(...)`. Cần xác nhận advice được chạy, session được chia sẻ, và self-invocation/nested call không bỏ qua transaction.

### Trường hợp COMMIT unknown

Một fault injection làm mất phản hồi COMMIT cần xác nhận tầng ngoài **không tự tuyên bố rollback**; nếu hỗ trợ idempotency thì có thể tra cứu trạng thái đã commit theo requestId.

## 30. Architecture test giữ Dependency Rule

Các quy tắc import có thể diễn đạt ở mức khái niệm:

~~~text
domain/
  ALLOW: domain/
  FORBID: application/, adapters/, orm/, sql/, http/

application/
  ALLOW: application/, domain/
  FORBID: adapters/, orm/, sql/, framework_transaction/

adapters/persistence/
  ALLOW: application/, domain/, DB driver, ORM

adapters/transaction/
  ALLOW: application types, persistence transaction API

main/
  ALLOW: application/, domain/, adapters/, frameworks/
~~~

Ví dụ import cần chặn **trong Domain/Application**:

~~~typescript
import { PrismaClient } from "@prisma/client";
import { EntityManager } from "typeorm";
import { SqlSession } from "../adapters/persistence/SqlTransaction";
import {
  TransactionalUseCase
} from "../adapters/transaction/TransactionalUseCase";
~~~

Có thể dùng dependency-cruiser, ESLint import restrictions, ArchUnit hoặc công cụ tương đương. **Architecture test cần kết hợp integration tests**, vì không có import sai chiều vẫn chưa bảo đảm các adapter thực sự thuộc cùng transaction.

## 31. Quan sát transaction trong vận hành

Transactional wrapper là một điểm hữu ích để đo lường:

- Số transaction bắt đầu, commit, rollback và **unknown outcome**.
- Thời gian giữ connection, thời gian transaction, connection pool saturation.
- Version conflicts, deadlocks và serialization retries.
- Số lần insert Outbox thất bại, lượng event tồn đọng.
- Thời gian từ commit đến khi event được broker/consumer xử lý.
- Correlation/request ID để điều tra một lần ghi danh có hoặc không có dữ liệu.
- Tỉ lệ timeout và lỗi rollback/commit theo driver.

**Không log dữ liệu cá nhân hoặc chuỗi kết nối nhạy cảm**. Cần phân biệt log “Use Case đã tạo Result ENROLLED” với “COMMIT được database xác nhận”: chỉ thông tin thứ hai mới chứng minh transaction hoàn tất theo contract.

Định dạng Response DTO/Presenter nên chạy **sau khi transaction kết thúc**, không để lazy ORM relation trong Presenter khiến SQL âm thầm thực hiện khi render.

## 32. Refactor một Use Case đang gọi transaction manager

Một chiến lược tăng dần:

1. **Liệt kê các bảng và side effect** cần nhất quán cho mỗi Use Case.
2. **Viết test hiện trạng**: thành công, lỗi giữa các câu ghi, conflict và rollback.
3. **Trích Domain Entity và application ports** nếu logic đang trộn ORM/SQL.
4. **Di chuyển I/O vào persistence adapters**, bảo đảm map Row/ORM → Entity hợp lệ.
5. **Xây transaction runner** nhận callback và quản lý connection/BEGIN/COMMIT/ROLLBACK.
6. **Tạo decorator trong composition root**, dựng các adapter dùng chung session.
7. **Kiểm tra nhánh Result và exception**, nhất là REJECTED sau write.
8. **Đưa network side effect ra ngoài transaction**, thay bằng Outbox khi cần.
9. **Định nghĩa isolation/optimistic check/constraint** cho các invariant đồng thời.
10. **Kiểm tra mọi entry point** (HTTP, CLI, worker) dùng đúng wrapper hoặc policy tương ứng.
11. **Chạy integration/concurrency/architecture tests**, rồi gỡ transaction API cũ trong Use Case.
12. **Theo dõi metric sau triển khai** để phát hiện transaction dài, deadlock và backlog.

~~~mermaid
flowchart LR
    OLD["Use Case dùng ORM transaction trực tiếp"]
      --> PORT["Ports phía trong"]
    PORT --> CORE["Use Case thuần"]
    PORT --> ADAPTER["SQL Repository/Outbox adapters"]
    ADAPTER --> SCOPE["Cùng scoped session"]
    SCOPE --> WRAP["Transactional Decorator"]
    WRAP --> ROOT["Composition Root"]
    ROOT --> TEST["Rollback / Concurrency / Architecture tests"]
~~~

Không phải đổi ORM/database hoặc tách microservices mới thực hiện được refactor này. **Điều thay đổi chính là quyền sở hữu cơ chế transaction**, không phải mục tiêu nghiệp vụ.

## 33. Ma trận chọn transaction boundary

| Tình huống | Cách triển khai thường phù hợp | Điều cần kiểm chứng |
| --- | --- | --- |
| Use Case ghi vài bảng cùng DB | Transaction decorator với shared session | Tất cả writes thuộc một transaction |
| Entity + Outbox cùng DB | Transactional outbox | Rollback cùng nhau |
| Chỉ đọc một query nhỏ | Không cần write transaction mặc định | Freshness/consistency có đủ? |
| Báo cáo qua nhiều query | Read-only snapshot | Isolation và performance |
| Gọi provider mất vài giây | Pha ngoài transaction + revalidate | Snapshot/version còn hợp lệ |
| Nested Use Cases | Propagation policy rõ | Không có commit độc lập vô tình |
| Dự án có DI/AOP tốt | Cấu hình interceptor ngoài | Proxy/async context/self-invocation |
| Dự án muốn scope nhìn thấy rõ | Decorator/factory tường minh | Scoped adapters cùng session |
| Lỗi nghiệp vụ phát hiện sau write | Rollback signal hoặc rollback-only | Không commit Result REJECTED |
| COMMIT mất phản hồi | Idempotency + reconciliation | Không khẳng định rollback |
| Nhiều DB/provider | Saga/outbox/compensation | Không giả một DB transaction bao tất cả |
| Nhiều request tranh tài nguyên | Lock/conditional update/version | Test concurrent transactions thực |

## 34. Các anti-pattern hay gặp

| Dấu hiệu | Hậu quả | Cách sửa |
| --- | --- | --- |
| Use Case gọi ORM transaction API | Coupling hạ tầng, sai Dependency Rule | Outer wrapper/config |
| Annotation transaction framework nằm ở Application | Framework type rò vào lõi | Cấu hình ngoài hoặc interface thuần có chủ đích |
| Decorator mở transaction nhưng repo dùng autocommit | Partial commit | Scoped repo cùng session |
| Outbox và Course nằm trên connection khác nhau | Rollback không nguyên tử | Shared connection/transaction |
| REJECTED sau write vẫn Promise resolve | Runner COMMIT dữ liệu không mong muốn | Fail-fast, rollback signal/only |
| Timeout tại COMMIT bị coi là rollback | Retry trùng hoặc trạng thái sai | Unknown outcome/reconciliation |
| Gọi email/HTTP bên trong transaction | I/O không rollback, lock dài | Outbox/pha riêng |
| Retry mọi lỗi DB không giới hạn | Lặp side effect, tăng tải | Error classification, max attempts, backoff |
| Self-invocation bỏ qua proxy | Transaction advice không chạy | Integration test/explicit wrapper |
| Singleton giữ mutable session | Rò trạng thái giữa requests | Session scope theo operation |
| Nested Use Case mở transaction mới vô tình | B commit, A rollback | Propagation policy |
| Thiếu unique/version/constraint | Oversell, lost update, duplicate | DB constraints + optimistic/lock |
| Trả HTTP success trước COMMIT | Client nhận kết quả sai | Wrapper chờ commit |
| Presenter dùng lazy ORM relation | I/O ngoài transaction | Map DTO thuần tại boundary |
| Chỉ unit test fake transaction | Không phát hiện nhiều connection | Integration/fault injection |

**Không có công thức “mọi Use Case đều phải có `@Transactional`”.** Phải bảo vệ đúng đơn vị nhất quán với chi phí giao dịch hợp lý.

## 35. Câu hỏi vận dụng

**A.** Use Case không import SQL nhưng decorator mở transaction A, còn Repository dùng connection B autocommit. Đã thỏa nguyên tử chưa?

*Đáp án:* Chưa. Ranh giới mã nguồn có thể đúng nhưng các câu ghi không cùng transaction. Phải cấp shared session/context.

**B.** `EnrollLearner` UPDATE Course xong rồi trả `{ kind:"REJECTED" }` vì Outbox ghi thất bại nhưng exception bị catch. Điều gì có thể xảy ra?

*Đáp án:* Runner có thể COMMIT vì Promise resolve. Cần cho lỗi đi tới rollback hoặc dùng rollback-only contract rõ.

**C.** Có thể gắn annotation `@Transactional` trực tiếp vào Application không?

*Đáp án:* Về mặt kỹ thuật có thể, nhưng nếu annotation đến từ framework ORM sẽ tạo coupling. Cấu hình ở vòng ngoài thường giữ Dependency Rule tốt hơn; marker thuần là một đánh đổi có chủ đích.

**D.** Hai request cùng đọc chỗ cuối. Transaction decorator có tự ngăn cả hai ghi thành công không?

*Đáp án:* Không. Cần optimistic version, conditional update, lock/isolation phù hợp và constraints; test concurrency thực.

**E.** Bên ngoài cung cấp thông tin thanh toán chậm. Có nên giữ DB transaction mở khi gọi provider?

*Đáp án:* Thường không. Cân nhắc tách pha, snapshot/version, outbox hoặc saga; DB không rollback side effect provider.

**F.** Transaction COMMIT được gửi, kết nối mất trước khi nhận phản hồi. Kết quả là gì?

*Đáp án:* Có thể **chưa xác định**. Không khẳng định rollback; dùng idempotency/reconciliation để tra trạng thái thật.

**G.** Use Case A và B có wrapper riêng, B commit trước khi A rollback. Đã là một workflow nguyên tử chưa?

*Đáp án:* Không. Nếu cần cùng một transaction thì B phải join scope A hoặc dùng port atomic phù hợp; nếu độc lập, thiết kế compensation.

**H.** Outbox worker publish thành công rồi mất kết nối trước khi đánh dấu delivered, sau đó publish lại. DB transaction trước đó sai không?

*Đáp án:* Chưa chắc. Đây là tính chất delivery bất đồng bộ; consumer/worker cần idempotency theo event ID.

**I.** API GET Course đơn giản có nhất thiết cần cùng write transaction decorator như EnrollLearner không?

*Đáp án:* Không. Chọn policy theo tính nhất quán cần thiết và chi phí, có thể chỉ cần query hoặc read-only snapshot.

**J.** Fake transaction test log BEGIN/COMMIT/ROLLBACK đúng thứ tự, có thể bỏ integration test không?

*Đáp án:* Không. Fake không biết các adapter dùng chung connection, DB rollback thật, row locks hoặc unique constraints có hiệu lực.

**K.** Một application service tự gọi `this.inner()` và kỳ vọng AOP transaction trên `inner` hoạt động. Có chắc không?

*Đáp án:* Không với một số cơ chế AOP dựa trên proxy. Phải kiểm tra framework và đường gọi thực, hoặc dùng explicit composition.

**L.** Lỗi serialization có thể retry. Có nên retry cả Use Case đã gọi email provider trong transaction?

*Đáp án:* Không mặc định. Retry có thể gửi lại email. Tách side effect, dùng outbox/idempotency và retry chỉ khi rollback đã được xác nhận.

**M.** Để trả đúng enrollmentId sau client retry khi COMMIT timeout, chỉ cần UNIQUE(courseId, learnerId) chưa?

*Đáp án:* Chưa đủ để replay **cùng kết quả**. Cần idempotency record/command result hoặc tra cứu đã kiểm quyền, được lưu nguyên tử theo requestId.

## 36. Checklist review transaction decorator

- [ ] Đã xác định rõ các lệnh ghi cần commit cùng nhau.
- [ ] Domain/Application không import ORM/SQL transaction API.
- [ ] Decorator hoặc cấu hình transaction nằm ở vòng ngoài theo Dependency Rule.
- [ ] Transaction runner mở và kết thúc một transaction scope rõ.
- [ ] CourseRepository, EnrollmentRepository và OutboxWriter dùng cùng session.
- [ ] Tất cả promise ghi đều được await trước khi COMMIT.
- [ ] Caller chỉ nhận thành công sau khi COMMIT được xác nhận.
- [ ] Nhánh REJECTED sau write không vô tình commit.
- [ ] Lỗi kỹ thuật, lỗi nghiệp vụ, conflict và unknown outcome được phân biệt.
- [ ] COMMIT timeout không được mặc định là rollback.
- [ ] Có optimistic version/lock/constraint cho race và capacity.
- [ ] Isolation level đáp ứng invariant và được kiểm thử trên DB thật.
- [ ] Không giữ transaction qua network call, Presenter hoặc serializer không cần thiết.
- [ ] Outbox được ghi nguyên tử và worker/consumer xử lý duplicate.
- [ ] Nested Use Case có propagation policy rõ ràng.
- [ ] AOP proxy, async context, self-invocation được kiểm chứng nếu dùng framework.
- [ ] Retry chỉ áp dụng lỗi phù hợp, có giới hạn và không lặp side effect.
- [ ] Use Case unit tests dùng fake ports độc lập SQL.
- [ ] Decorator unit tests bảo vệ order và rollback signaling.
- [ ] DB integration tests xác minh rollback và concurrency thật.
- [ ] Architecture tests chặn import từ lõi sang ORM/adapters.
- [ ] Observability phân biệt committed, rolled back và unknown.
- [ ] Các entry points gọi cùng Use Case đều qua transaction boundary đã thiết kế.

## 37. Tổng kết

**Dùng decorator hoặc cấu hình ngoài để bao Use Case bằng transaction** giúp bổ sung tính nguyên tử mà không gắn chính sách nghiệp vụ với SQL, ORM hoặc framework:

- **Domain** bảo vệ invariant của Entity; không biết BEGIN/COMMIT.
- **Application** định nghĩa các ports, thứ tự thực hiện mục tiêu và Result mang ngữ nghĩa nghiệp vụ.
- **Persistence adapters** hiện thực các ports bằng SQL/ORM, ánh xạ dữ liệu và xử lý constraint.
- **Transactional decorator/runner** tạo một session, chạy Use Case với các adapter cùng scope, commit hoặc rollback, chỉ trả thành công khi commit được xác nhận.
- **Composition root** là nơi hợp lệ để lắp ghép, chọn policy và gắn transaction.
- **AOP/configuration** có thể giảm boilerplate nhưng đòi integration tests cho proxy, nested calls và async context.
- **REJECTED không tự động rollback** nếu Promise resolve; thất bại sau ghi cần cơ chế rollback được runner hiểu.
- **Transaction không thay thế concurrency control**: vẫn cần isolation, version, conditional update và constraints.
- **Outbox/idempotency** xử lý phần tác dụng bên ngoài mà một DB transaction không bao trùm.
- **Commit không xác định** cần đối soát, không giả thành rollback.

Câu hỏi cuối cùng trước khi đánh dấu Use Case là transactional: **“Nếu thay ORM mà không sửa Use Case, ba câu ghi còn dùng chung một transaction không; nếu Outbox INSERT lỗi thì tất cả có rollback không; và nếu mất phản hồi COMMIT thì hệ thống có tránh tuyên bố kết quả sai không?”** Trả lời và kiểm chứng đủ ba câu hỏi đó mới chứng minh được transaction boundary có giá trị thực.
