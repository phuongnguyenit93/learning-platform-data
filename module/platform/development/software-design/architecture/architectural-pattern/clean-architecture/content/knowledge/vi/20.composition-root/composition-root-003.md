# Lắp ghép thủ công bằng constructor để làm rõ đồ thị đối tượng

## 1. Vì sao Composition Root cần xuất hiện trong Clean Architecture?

Một ứng dụng đăng ký khóa học có thể cần nhiều đối tượng phối hợp:

- HTTP controller nhận yêu cầu từ học viên.
- Use case kiểm tra điều kiện đăng ký.
- Domain policy quyết định khóa học có còn nhận đăng ký.
- Transaction/repository port đọc số chỗ và ghi enrollment.
- PostgreSQL adapter hiện thực port bằng SQL.
- Clock cung cấp thời gian.
- ID generator tạo mã enrollment mới.

Các đối tượng đó phải được **tạo và nối với nhau ở đâu**?

Nếu controller tự tạo use case, use case tự tạo repository và repository tự tạo connection pool, mã nguồn của lớp trong sẽ dễ phụ thuộc implementation phía ngoài; việc thay database hoặc kiểm thử bằng fake trở nên khó khăn.

**Composition Root** là nơi **lắp ghép đồ thị đối tượng (*object graph*)** của ứng dụng: khởi tạo các implementation cụ thể, truyền dependency vào constructor hoặc factory, chọn cấu hình và quản lý vòng đời những tài nguyên cần thiết.

Trong bài này, ta cố ý sử dụng **manual constructor injection** — viết rõ các lời gọi `new` và truyền tham số bằng tay, chưa cần một thư viện Dependency Injection (DI) container. Mục tiêu không phải loại bỏ mọi framework, mà là nhìn thấy rõ:

1. Ai cần ai?
2. Ai tạo đối tượng nào?
3. Đối tượng nào được dùng lại?
4. Nơi nào được phép import concrete adapter?
5. Khi thay một dependency, những phần nào thực sự phải đổi?

Bài thuộc chương **Composition Root** của module **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE**. Mục tiêu module là áp dụng Clean Architecture để tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework theo **Dependency Rule**; người học thiết kế entity, use case, boundary, adapter, composition root và kiểm thử phụ thuộc để tái cấu trúc hệ thống dễ thay đổi hơn.

### 1.1. Kết quả học tập

Sau bài này, người học có thể:

- Phân biệt đồ thị đối tượng lúc chạy với đồ thị phụ thuộc mã nguồn.
- Dùng constructor injection để lắp domain policy, use case, output port implementation, inbound adapter và infrastructure resources.
- Đặt Composition Root đúng vị trí, không làm rò adapter vào domain/application.
- Quản lý scope/lifetime của singleton, request, transaction và những đối tượng có trạng thái.
- Xử lý cấu hình, startup failure, graceful shutdown và resource ownership tại điểm lắp ghép.
- Dùng fake/stub để kiểm thử use case mà không khởi tạo HTTP server hoặc database.
- Nhận diện service locator, constructor tự làm I/O, vòng phụ thuộc và container-driven overengineering.
- Biết khi nào có thể dùng DI container, nhưng vẫn giữ sơ đồ dependency minh bạch.

> **Nguyên tắc cốt lõi:** **Bên trong định nghĩa nhu cầu, bên ngoài chọn implementation, Composition Root nối chúng lại.** Việc use case gọi một adapter tại runtime không có nghĩa use case được import adapter đó trong mã nguồn.

## 2. Composition Root là gì — và không phải là gì?

Composition Root là **điểm khởi tạo và lắp ghép các đối tượng của một ứng dụng/entry point**, thường nằm gần hàm `main`, startup process hoặc bootstrap module. Đây là vị trí có thể biết cả input port, output port và các adapter cụ thể.

Composition Root **không nhất thiết** là một class tên `DependencyContainer`. Nó có thể chỉ là một function:

```ts
export function createApplication() {
  const clock = new SystemClock();
  const ids = new UuidEnrollmentIdSource();
  const repository = new PostgresEnrollmentUnitOfWork(/* pool */);

  const register = new RegisterEnrollment(
    repository,
    new RegistrationPolicy(),
    clock,
    ids
  );

  return { register };
}
```

Đoạn code trên là hình thức lắp ghép thủ công, không phải chương trình hoàn chỉnh vì `pool` chưa được tạo. Ở các phần sau, ta sẽ bổ sung cấu hình, database, controller và lifecycle.

### 2.1. Composition Root làm gì?

- Đọc **cấu hình đã được kiểm tra** và chọn implementation phù hợp.
- Khởi tạo những tài nguyên dài hạn: connection pool, HTTP server, logger, broker client.
- Khởi tạo domain services/policies và application use cases.
- Truyền dependency qua constructor/factory.
- Ghép controller/handler với use case input ports.
- Quyết định scope: instance nào sống suốt process, instance nào chỉ sống trong một transaction.
- Điều phối startup/readiness và shutdown.
- Tạo entry-point variants khi cần: HTTP app, CLI command, scheduled worker.

### 2.2. Composition Root không nên làm gì?

- Tự chứa quy tắc “khóa nào đủ điều kiện cho học viên đăng ký”.
- Tự tính quota hoặc sửa trạng thái enrollment thay cho use case.
- Nắm toàn bộ chi tiết SQL/query, ngoài việc chọn adapter.
- Tạo global mutable request context được mọi layer đọc ngầm.
- Trở thành service locator bị ứng dụng gọi lại ở bất kỳ đâu.
- Biến mọi dependency thành singleton mà không xét thread safety/scope.
- Tự chạy một quy trình nghiệp vụ dài trong constructor.

Có thể phân tách Composition Root thành vài factory/wiring modules nếu ứng dụng lớn, nhưng **quyền quyết định implementation vẫn ở lớp ngoài**. Không cần ép tất cả code bootstrap thành một file hàng nghìn dòng.

## 3. Hai đồ thị cần phân biệt trước khi lắp ghép

### 3.1. Đồ thị đối tượng (*runtime object graph*)

Đồ thị đối tượng cho biết **instance nào giữ reference tới instance nào** ở runtime.

Ví dụ:

```mermaid
flowchart TB
  HttpServer["HTTP Server instance"]
  Controller["Register Controller instance"]
  UseCase["RegisterEnrollment instance"]
  Policy["RegistrationPolicy instance"]
  Uow["PgRegistrationUnitOfWork instance"]
  Clock["SystemClock instance"]
  Ids["UuidEnrollmentIdSource instance"]
  Pool["PostgreSQL Pool instance"]

  HttpServer --> Controller
  Controller --> UseCase
  UseCase --> Policy
  UseCase --> Uow
  UseCase --> Clock
  UseCase --> Ids
  Uow --> Pool
```

Mỗi cạnh `A → B` nghĩa là A biết/cầm reference tới B; đối tượng bên trái có thể gọi đối tượng bên phải. Đây là **đồ thị tại runtime**, không phải quy định import.

### 3.2. Đồ thị phụ thuộc mã nguồn (*source dependency graph*)

Clean Architecture quan tâm **module nào được phép import module nào**.

```mermaid
flowchart BT
  Domain["domain/RegistrationPolicy"]
  Application["application/RegisterEnrollment + ports"]
  PgAdapter["adapters/postgres/PgRegistrationUnitOfWork"]
  HttpAdapter["adapters/http/registerRoute"]
  Bootstrap["bootstrap/main"]

  Application --> Domain
  PgAdapter --> Application
  HttpAdapter --> Application
  Bootstrap --> PgAdapter
  Bootstrap --> HttpAdapter
  Bootstrap --> Application
  Bootstrap --> Domain
```

Điểm quan trọng: **không có cạnh `Application → PgAdapter`**. Dù `RegisterEnrollment` gọi `PgRegistrationUnitOfWork` lúc chạy, nó chỉ nhận một object qua interface `RegistrationUnitOfWork` nằm ở phía application.

### 3.3. “Dependency inversion” diễn ra như thế nào?

Không dùng DI:

```ts
// SAI: lớp trong tự quyết định technology.
class RegisterEnrollment {
  private readonly uow = new PgRegistrationUnitOfWork(
    new PostgresPool(process.env.DATABASE_URL!)
  );
}
```

Dùng constructor injection:

```ts
// ĐÚNG: lớp trong phụ thuộc abstraction do nó cần.
class RegisterEnrollment {
  constructor(
    private readonly uow: RegistrationUnitOfWork
  ) {}
}

// Ở lớp ngoài:
const uow = new PgRegistrationUnitOfWork(pool);
const useCase = new RegisterEnrollment(uow);
```

**Dependency inversion** không phải việc đổi vị trí `new` cho đẹp; đó là việc **định nghĩa contract phía trong và import implementation từ phía ngoài**, thay vì để chính sách import chi tiết hạ tầng.

## 4. Trước khi viết root: thiết kế một use case có biên rõ ràng

Ta dùng bài toán **học viên tự đăng ký một khóa học**. Các giả định minh họa:

- Actor phải được xác thực, có `learnerId` và `tenantId` đáng tin.
- Khóa học phải tồn tại trong tenant, đã xuất bản, đang mở nhận đăng ký và chưa bắt đầu.
- Mỗi khóa có một `capacity`; số enrollment `ACTIVE` không vượt quota.
- Một học viên đã có enrollment `ACTIVE` ở cùng khóa thì yêu cầu lặp trả `already_registered`.
- Giao dịch ghi phải bảo đảm hai người tranh chỗ cuối không cùng thành công.
- Use case không biết HTTP status, framework, connection pool hoặc schema SQL.

Đây là **giả định sản phẩm để minh họa wiring**, không phải chính sách bắt buộc cho mọi hệ thống.

### 4.1. Các nhóm đối tượng cần tạo

| Nhóm | Đối tượng | Vai trò |
| --- | --- | --- |
| Domain | `RegistrationPolicy` | Quy tắc thuần quyết định được phép hay không |
| Application | `RegisterEnrollment` | Điều phối tương tác |
| Application output port | `RegistrationUnitOfWork` | Nhu cầu giao dịch/đọc ghi có consistency |
| Application output port | `Clock` | Cung cấp thời gian để đánh giá |
| Application output port | `EnrollmentIdSource` | Cấp ID ổn định cho một thao tác |
| Outbound adapter | `PgRegistrationUnitOfWork` | Hiện thực transaction bằng PostgreSQL |
| Infrastructure | `PgPool` | Quản lý connection |
| Inbound adapter | `makeRegisterRoute` | HTTP request → command, result → HTTP |
| Bootstrap | `createHttpRuntime` | Lắp các implementation và quản lý lifecycle |

Thứ tự thiết kế nên đi **từ use case và nhu cầu của nó ra ngoài**, rồi đến Composition Root, không bắt đầu bằng việc chọn ORM/DI framework.

## 5. Domain policy thuần: không cần biết nó được tạo ở đâu

Domain policy nhận dữ kiện cần thiết và trả quyết định.

```ts
// domain/RegistrationPolicy.ts
export type RegistrationFacts = Readonly<{
  published: boolean;
  registrationOpen: boolean;
  startsAtEpochMs: number;
  capacity: number;
  activeCount: number;
  activeEnrollmentIdForLearner: string | null;
}>;

export type RegistrationDecision =
  | Readonly<{ kind: "already_registered"; enrollmentId: string }>
  | Readonly<{ kind: "unavailable" }>
  | Readonly<{ kind: "full" }>
  | Readonly<{ kind: "allowed" }>;

export class RegistrationPolicy {
  decide(
    facts: RegistrationFacts,
    nowEpochMs: number
  ): RegistrationDecision {
    if (!Number.isSafeInteger(nowEpochMs) ||
        !Number.isSafeInteger(facts.startsAtEpochMs) ||
        !Number.isSafeInteger(facts.capacity) ||
        !Number.isSafeInteger(facts.activeCount) ||
        facts.capacity < 0 ||
        facts.activeCount < 0 ||
        facts.activeCount > facts.capacity) {
      throw new Error("INVALID_REGISTRATION_FACTS");
    }

    if (facts.activeEnrollmentIdForLearner !== null) {
      return {
        kind: "already_registered",
        enrollmentId: facts.activeEnrollmentIdForLearner
      };
    }

    if (!facts.published ||
        !facts.registrationOpen ||
        nowEpochMs >= facts.startsAtEpochMs) {
      return { kind: "unavailable" };
    }

    if (facts.activeCount >= facts.capacity) {
      return { kind: "full" };
    }

    return { kind: "allowed" };
  }
}
```

Quy tắc `already_registered` được kiểm tra trước tình trạng khóa đóng để một retry của học viên đã đăng ký không biến thành `unavailable`. Nếu sản phẩm cần ưu tiên khác, chính sách phải được thống nhất và test.

**Không cần inject database hoặc HTTP client vào policy này.** Nó nhận dữ kiện đã được application lấy qua port. Root có thể tạo bằng `new RegistrationPolicy()` vì constructor không có hạ tầng hay I/O.

## 6. Application contract: input port và output ports do lớp trong sở hữu

### 6.1. Input port không chứa framework types

```ts
// application/RegisterEnrollmentInput.ts
export type RegisterEnrollmentCommand = Readonly<{
  actor: Readonly<{
    learnerId: string;
    tenantId: string;
  }>;
  courseId: string;
}>;

export type RegisterEnrollmentResult =
  | Readonly<{ kind: "created"; enrollmentId: string }>
  | Readonly<{ kind: "already_registered"; enrollmentId: string }>
  | Readonly<{ kind: "not_found" }>
  | Readonly<{ kind: "forbidden" }>
  | Readonly<{ kind: "unavailable" }>
  | Readonly<{ kind: "full" }>;

export interface RegisterEnrollmentInput {
  execute(
    command: RegisterEnrollmentCommand
  ): Promise<RegisterEnrollmentResult>;
}
```

Controller hoặc worker chỉ cần biết `RegisterEnrollmentInput`. Không cần import concrete `RegisterEnrollment` tại controller.

### 6.2. Output port diễn đạt yêu cầu consistency

```ts
// application/ports/RegistrationPorts.ts
import type {
  RegistrationFacts
} from "../../domain/RegistrationPolicy";

export type CourseScope = Readonly<{
  tenantId: string;
  courseId: string;
}>;

export interface RegistrationSession {
  // Verify learner belongs to tenant inside trusted data boundary.
  learnerBelongsToTenant(learnerId: string): Promise<boolean>;

  // Course snapshot + enrollment facts while consistency lock is held.
  loadFacts(learnerId: string): Promise<RegistrationFacts | null>;

  insertActive(input: Readonly<{
    enrollmentId: string;
    learnerId: string;
    registeredAtEpochMs: number;
  }>): Promise<void>;
}

export interface RegistrationUnitOfWork {
  withinCourse<T>(
    scope: CourseScope,
    work: (session: RegistrationSession) => Promise<T>
  ): Promise<T>;
}

export interface Clock {
  nowEpochMs(): number;
}

export interface EnrollmentIdSource {
  next(): string;
}
```

Điểm cần chú ý:

- `withinCourse` có contract **đọc facts và ghi trong cùng consistency boundary**.
- Port không nhận `pg.Client`, SQL connection hoặc ORM transaction.
- `RegistrationSession` là **abstraction của phía application**, dù implementation có thể sở hữu connection.
- `Clock` và `EnrollmentIdSource` có thể được thay bằng fake/deterministic implementation trong test.
- `CourseScope` bảo đảm tenant/course scope được truyền tường minh tới adapter.

Port còn cần **hợp đồng lỗi**: commit failure không được trả kết quả thành công; lỗi DB không tự bị chuyển thành `full` hoặc `not_found`.

### 6.3. Tại sao không inject connection pool trực tiếp?

Vì use case chỉ cần **khả năng giao dịch ghi danh**, không cần API `query(sql, params)` của PostgreSQL. Nếu inject pool, logic SQL dễ dần xuất hiện trong use case; mọi test nghiệp vụ phải mô phỏng SQL và schema.

Inject một `RegistrationUnitOfWork` giúp thay đổi database/ORM không lan vào application nếu adapter vẫn giữ đúng ngữ nghĩa giao dịch.

## 7. Use case chỉ nhận dependencies qua constructor

```ts
// application/RegisterEnrollment.ts
import { RegistrationPolicy } from "../domain/RegistrationPolicy";
import type {
  RegisterEnrollmentCommand,
  RegisterEnrollmentInput,
  RegisterEnrollmentResult
} from "./RegisterEnrollmentInput";
import type {
  RegistrationUnitOfWork,
  Clock,
  EnrollmentIdSource
} from "./ports/RegistrationPorts";

export class RegisterEnrollment implements RegisterEnrollmentInput {
  constructor(
    private readonly uow: RegistrationUnitOfWork,
    private readonly policy: RegistrationPolicy,
    private readonly clock: Clock,
    private readonly ids: EnrollmentIdSource
  ) {}

  async execute(
    cmd: RegisterEnrollmentCommand
  ): Promise<RegisterEnrollmentResult> {
    if (!cmd.actor?.learnerId?.trim() ||
        !cmd.actor?.tenantId?.trim() ||
        !cmd.courseId?.trim()) {
      throw new Error("INVALID_REGISTER_COMMAND");
    }

    return this.uow.withinCourse(
      {
        tenantId: cmd.actor.tenantId,
        courseId: cmd.courseId
      },
      async (session): Promise<RegisterEnrollmentResult> => {
        if (!await session.learnerBelongsToTenant(
          cmd.actor.learnerId
        )) {
          return { kind: "forbidden" };
        }

        const facts = await session.loadFacts(cmd.actor.learnerId);
        if (facts === null) return { kind: "not_found" };

        const now = this.clock.nowEpochMs();
        const decision = this.policy.decide(facts, now);

        switch (decision.kind) {
          case "already_registered":
          case "unavailable":
          case "full":
            return decision;
          case "allowed": {
            const enrollmentId = this.ids.next();
            await session.insertActive({
              enrollmentId,
              learnerId: cmd.actor.learnerId,
              registeredAtEpochMs: now
            });
            return { kind: "created", enrollmentId };
          }
        }
      }
    );
  }
}
```

Dấu hiệu đây là application use case “sạch”:

- Constructor liệt kê **toàn bộ dependency cần thiết**.
- Không gọi `new PgRegistrationUnitOfWork()`.
- Không đọc `process.env`.
- Không tạo HTTP response.
- Không tự quản lý connection lifecycle.
- Không gọi một container toàn cục.
- Có thể test bằng fake `RegistrationUnitOfWork`, fake clock và fake ID source.

**Giới hạn của ví dụ:** authorization từ principal đã xác thực là trách nhiệm inbound middleware, nhưng use case vẫn xác minh learner thuộc tenant qua data boundary. Nếu sản phẩm cho phép nhân viên đăng ký hộ, command phải tách actor khỏi target và có authorization riêng; không được coi mọi `learnerId` do client nhập là đáng tin.

### 7.1. Không làm I/O trong constructor của use case

Không viết:

```ts
class RegisterEnrollment {
  constructor() {
    this.db = openDatabaseConnection(); // SAI
    this.config = readEnvironment();     // SAI
  }
}
```

Constructor của lớp application nên chỉ **nhận và giữ references**. Kết nối DB, tải secrets hoặc gọi network thuộc infrastructure startup/adapter. Điều này làm việc tạo use case deterministic và dễ kiểm thử.

### 7.2. Constructor injection là lời cam kết rõ ràng

Constructor ở trên trả lời ngay “use case cần những gì”. Khi đọc code, người học không phải tìm nơi class tự lấy dependency qua static singleton, reflection hay global service locator.

Nếu một use case cần 15 dependency khác nhau, đó là tín hiệu để xem lại phạm vi trách nhiệm hoặc cách nhóm hợp đồng, **không tự động** là lý do đưa tất cả vào một `Services` bag không rõ loại.

## 8. Outbound adapter: hiện thực port mà không đảo chiều import

Tại runtime, `RegisterEnrollment` gọi `withinCourse`. PostgreSQL adapter thực hiện giao dịch với database; source code của adapter import port từ application.

### 8.1. Adapter wrapper cho driver

```ts
// adapters/postgres/DbTypes.ts — chỉ ở infrastructure
export interface SqlClient {
  query<R extends Record<string, unknown>>(
    sql: string,
    params?: readonly unknown[]
  ): Promise<{ rows: R[]; rowCount: number }>;
  release(): void;
}

export interface SqlPool {
  connect(): Promise<SqlClient>;
  end(): Promise<void>;
}
```

Đây là interface **minh họa cho driver ở adapter**, không phải output port của application. Implementation thực tế có thể dùng `pg.Pool` hoặc ORM với API khác.

### 8.2. Transaction adapter lấy một connection trong mỗi thao tác

```ts
// adapters/postgres/PgRegistrationUnitOfWork.ts
import type {
  CourseScope,
  RegistrationSession,
  RegistrationUnitOfWork
} from "../../application/ports/RegistrationPorts";
import type {
  RegistrationFacts
} from "../../domain/RegistrationPolicy";
import type {
  SqlClient,
  SqlPool
} from "./DbTypes";

type CourseRow = {
  published: boolean;
  registration_open: boolean;
  starts_at_epoch_ms: number;
  capacity: number;
};

class PgRegistrationSession implements RegistrationSession {
  constructor(
    private readonly client: SqlClient,
    private readonly scope: CourseScope
  ) {}

  async learnerBelongsToTenant(learnerId: string): Promise<boolean> {
    const result = await this.client.query<{ ok: boolean }>(
      "SELECT TRUE AS ok FROM learners " +
      "WHERE tenant_id = $1 AND id = $2",
      [this.scope.tenantId, learnerId]
    );
    return result.rows.length > 0;
  }

  async loadFacts(learnerId: string): Promise<RegistrationFacts | null> {
    const result = await this.client.query<CourseRow>(
      "SELECT published, registration_open, " +
      "starts_at_epoch_ms, capacity FROM courses " +
      "WHERE tenant_id = $1 AND id = $2",
      [this.scope.tenantId, this.scope.courseId]
    );

    const course = result.rows[0];
    if (!course) return null;

    const current = await this.client.query<{ id: string }>(
      "SELECT id FROM enrollments " +
      "WHERE tenant_id = $1 AND course_id = $2 " +
      "AND learner_id = $3 AND status = 'ACTIVE'",
      [this.scope.tenantId, this.scope.courseId, learnerId]
    );

    const counts = await this.client.query<{ n: string }>(
      "SELECT COUNT(*)::text AS n FROM enrollments " +
      "WHERE tenant_id = $1 AND course_id = $2 " +
      "AND status = 'ACTIVE'",
      [this.scope.tenantId, this.scope.courseId]
    );

    const activeCount = Number(counts.rows[0]?.n);
    if (!Number.isSafeInteger(activeCount) ||
        !Number.isSafeInteger(course.capacity) ||
        !Number.isSafeInteger(course.starts_at_epoch_ms)) {
      throw new Error("INVALID_DATABASE_FACTS");
    }

    return {
      published: course.published,
      registrationOpen: course.registration_open,
      startsAtEpochMs: course.starts_at_epoch_ms,
      capacity: course.capacity,
      activeCount,
      activeEnrollmentIdForLearner: current.rows[0]?.id ?? null
    };
  }

  async insertActive(input: {
    enrollmentId: string;
    learnerId: string;
    registeredAtEpochMs: number;
  }): Promise<void> {
    await this.client.query(
      "INSERT INTO enrollments " +
      "(id, tenant_id, course_id, learner_id, status, " +
      " registered_at_epoch_ms) " +
      "VALUES ($1, $2, $3, $4, 'ACTIVE', $5)",
      [
        input.enrollmentId,
        this.scope.tenantId,
        this.scope.courseId,
        input.learnerId,
        input.registeredAtEpochMs
      ]
    );
  }
}

export class PgRegistrationUnitOfWork
  implements RegistrationUnitOfWork {
  constructor(private readonly pool: SqlPool) {}

  async withinCourse<T>(
    scope: CourseScope,
    work: (session: RegistrationSession) => Promise<T>
  ): Promise<T> {
    const client = await this.pool.connect();

    try {
      await client.query("BEGIN");

      // Lock chung cho các writer ảnh hưởng quota của Course.
      await client.query(
        "SELECT id FROM courses " +
        "WHERE tenant_id = $1 AND id = $2 FOR UPDATE",
        [scope.tenantId, scope.courseId]
      );

      const result = await work(
        new PgRegistrationSession(client, scope)
      );

      await client.query("COMMIT");
      return result; // chỉ resolve sau khi COMMIT thành công.
    } catch (error) {
      try {
        await client.query("ROLLBACK");
      } catch {
        // Connection/commit outcome có thể chưa chắc chắn.
      }
      throw error;
    } finally {
      client.release();
    }
  }
}
```

Một số điểm cần hiểu trước khi áp dụng production:

1. `SqlClient` ở trên mô tả API tối thiểu cho ví dụ; với `pg` thật, định nghĩa generic query và kiểu row có thể khác. Code cần adapter/mapping tương thích driver.
2. Mọi đường ghi thay đổi quota/`capacity` hoặc số enrollment active phải theo cùng giao thức khóa; nếu không, `FOR UPDATE` trên Course **không tự bảo vệ tất cả writer**.
3. Cần database constraints phù hợp, đặc biệt unique enrollment ACTIVE theo tenant/course/learner.
4. Timestamp ví dụ lưu epoch milliseconds dạng số nguyên; adapter phải xác nhận unit và an toàn số. Nếu DB dùng `timestamptz`, mapping phải đổi tương ứng.
5. Nếu `COMMIT` trả lỗi do mất kết nối, DB **có thể đã commit**. Không được luôn hiểu lỗi đó là rollback chắc chắn. Use case/client cần idempotency hoặc truy vấn trạng thái nếu retry.
6. Scope tenant phải được giữ trong query/foreign key/constraint; không xem một UUID khó đoán là authorization.
7. Không giữ network call tới external API trong DB transaction lâu dài; constructor wiring không giải quyết distributed consistency.

Trong bài, code PostgreSQL có mục đích **chỉ ra implementation được đặt ở phía ngoài và truyền vào từ root**, không nhằm thay thế một transaction runner production đã được kiểm chứng.

## 9. Inbound controller chỉ biết input contract

Một HTTP controller nên nhận một `RegisterEnrollmentInput` thay vì tự tạo `RegisterEnrollment`.

```ts
// adapters/http/registerRoute.ts
import type {
  RegisterEnrollmentInput,
  RegisterEnrollmentResult
} from "../../application/RegisterEnrollmentInput";

type Request = {
  params: { courseId?: unknown };
  principal?: { learnerId?: unknown; tenantId?: unknown };
};

type Response = {
  status(code: number): { json(body: unknown): void };
};

function textId(value: unknown): string | null {
  if (typeof value !== "string") return null;
  const trimmed = value.trim();
  return trimmed.length > 0 && trimmed.length <= 120
    ? trimmed : null;
}

function present(result: RegisterEnrollmentResult, res: Response) {
  switch (result.kind) {
    case "created":
      res.status(201).json({ enrollment_id: result.enrollmentId });
      return;
    case "already_registered":
      res.status(200).json({ enrollment_id: result.enrollmentId });
      return;
    case "not_found":
      res.status(404).json({ error: "COURSE_NOT_FOUND" });
      return;
    case "forbidden":
      res.status(403).json({ error: "FORBIDDEN" });
      return;
    case "unavailable":
    case "full":
      res.status(409).json({ error: result.kind });
      return;
  }
}

export function makeRegisterRoute(input: RegisterEnrollmentInput) {
  return async (req: Request, res: Response): Promise<void> => {
    // principal do middleware xác thực; không lấy từ body.
    if (!req.principal) {
      res.status(401).json({ error: "UNAUTHENTICATED" });
      return;
    }

    const learnerId = textId(req.principal.learnerId);
    const tenantId = textId(req.principal.tenantId);
    const courseId = textId(req.params.courseId);

    if (!learnerId || !tenantId) {
      res.status(401).json({ error: "UNAUTHENTICATED" });
      return;
    }
    if (!courseId) {
      res.status(400).json({ error: "INVALID_COURSE_ID" });
      return;
    }

    try {
      const result = await input.execute({
        actor: { learnerId, tenantId },
        courseId
      });
      present(result, res);
    } catch {
      // Phân loại lỗi kỹ thuật và log an toàn ở middleware production.
      res.status(500).json({ error: "INTERNAL_ERROR" });
    }
  };
}
```

Controller không có quyền chọn `PgRegistrationUnitOfWork`; nhiệm vụ của nó là chuyển HTTP thành command và presenter result. Root sẽ nhận function trả handler và gắn handler đó vào framework.

**Quan trọng:** Middleware authentication phải thực sự kiểm tra token/session trước khi gắn principal. Unit test giả lập principal không chứng minh credential validation ở production.

## 10. Bước lắp ghép thủ công đầu tiên: gọi `new` bằng tay

Sau khi có class và port, Composition Root lắp chúng theo thứ tự **dependency được tạo trước dependent**.

```ts
// bootstrap/wiring.ts — minh họa chỉ phần object graph
const pool = createPgPool(config.database);

const uow: RegistrationUnitOfWork =
  new PgRegistrationUnitOfWork(pool);

const policy = new RegistrationPolicy();
const clock: Clock = new SystemClock();
const ids: EnrollmentIdSource = new UuidEnrollmentIdSource();

const register: RegisterEnrollmentInput =
  new RegisterEnrollment(uow, policy, clock, ids);

const handler = makeRegisterRoute(register);
httpApp.post("/courses/:courseId/enrollments", handler);
```

Ở ví dụ này:

- `createPgPool` là factory hạ tầng, chỉ chạy một lần khi process startup.
- `PgRegistrationUnitOfWork` giữ một reference tới pool, không giữ một connection đang dùng.
- `RegistrationPolicy` không có trạng thái mutable nên có thể dùng chung.
- `SystemClock` và `UuidEnrollmentIdSource` là adapter đơn giản, có thể tái sử dụng nếu không giữ state per request.
- `RegisterEnrollment` giữ ports; chính mỗi lần `execute` mới lấy transaction connection.
- `makeRegisterRoute` tạo handler có closure giữ reference đến use case.
- HTTP framework gọi handler khi có request.

**Lắp ghép thủ công** không đòi hỏi container tự dò type annotation, decorator hay reflection. Chính những dòng code trên là “bản thiết kế” đồ thị đối tượng.

### 10.1. Đọc từng constructor edge

```text
new PgRegistrationUnitOfWork(pool)
  => PgRegistrationUnitOfWork --depends on--> SqlPool

new RegisterEnrollment(uow, policy, clock, ids)
  => RegisterEnrollment --depends on--> RegistrationUnitOfWork
  => RegisterEnrollment --depends on--> RegistrationPolicy
  => RegisterEnrollment --depends on--> Clock
  => RegisterEnrollment --depends on--> EnrollmentIdSource

makeRegisterRoute(register)
  => HTTP handler --depends on--> RegisterEnrollmentInput
```

Nếu muốn thay PostgreSQL bằng một adapter giả trong test, chỉ đổi dòng tạo `uow`. Không phải sửa constructor của use case.

### 10.2. Đồ thị không phải tập hợp tất cả đối tượng sẽ từng tồn tại

Tại startup, chỉ một số đối tượng sống lâu. Trong mỗi request, các đối tượng mới như command DTO, transaction connection, session wrapper và result sẽ được tạo tạm thời. Không nên đưa tất cả objects tạm vào một singleton global root.

Root chủ yếu lắp **các components lâu dài và factories/scopes** cần cho runtime; các objects nghiệp vụ phát sinh từ use case theo nhu cầu.

## 11. Một Composition Root có startup và shutdown minh bạch

Một bootstrap thực tế cần cấu hình, health/readiness, startup order và cleanup nếu khởi tạo dở dang.

### 11.1. Cấu hình được validate trước khi tạo tài nguyên

```ts
// bootstrap/config.ts
export type AppConfig = Readonly<{
  httpPort: number;
  databaseUrl: string;
}>;

export function parseConfig(
  env: Record<string, string | undefined>
): AppConfig {
  const rawPort = env.HTTP_PORT ?? "8080";
  const httpPort = Number(rawPort);
  const databaseUrl = env.DATABASE_URL;

  if (!Number.isInteger(httpPort) ||
      httpPort < 1 || httpPort > 65535) {
    throw new Error("INVALID_HTTP_PORT");
  }
  if (!databaseUrl || databaseUrl.trim().length === 0) {
    throw new Error("DATABASE_URL_REQUIRED");
  }

  return { httpPort, databaseUrl };
}
```

Hàm `parseConfig` thuộc bootstrap, không thuộc domain. Nó validate cấu hình ngay lúc khởi động (fail fast) thay vì để request đầu tiên mới gặp lỗi thiếu biến môi trường.

Không log `databaseUrl` nguyên văn nếu chứa user/password; có thể log tên biến thiếu hoặc cấu hình không nhạy cảm. Với hệ thống thật, cần bổ sung TLS/secret rotation, pool limits, timeouts và cấu hình phù hợp môi trường.

### 11.2. Bootstrap function quản lý ownership

```ts
// bootstrap/createHttpRuntime.ts
type RunningHttpServer = {
  stopAccepting(): Promise<void>;
};

type RuntimeHandle = {
  stop(): Promise<void>;
};

// Các factory bên dưới là adapter/bootstrap APIs của dự án.
export async function createHttpRuntime(
  config: AppConfig
): Promise<RuntimeHandle> {
  const pool = createPgPool(config.databaseUrl);
  let server: RunningHttpServer | null = null;

  try {
    // Kiểm tra dependency trước khi báo readiness.
    await pingDatabase(pool);

    const uow: RegistrationUnitOfWork =
      new PgRegistrationUnitOfWork(pool);
    const policy = new RegistrationPolicy();

    const clock: Clock = new SystemClock();
    const ids: EnrollmentIdSource = new UuidEnrollmentIdSource();

    const register: RegisterEnrollmentInput =
      new RegisterEnrollment(uow, policy, clock, ids);

    const app = createHttpApp();
    app.post(
      "/courses/:courseId/enrollments",
      makeRegisterRoute(register)
    );

    server = await startHttpServer(app, config.httpPort);

    return {
      async stop(): Promise<void> {
        // Đầu tiên ngừng tiếp nhận request mới và chờ in-flight
        // theo deadline/graceful policy của HTTP server.
        try {
          await server?.stopAccepting();
        } finally {
          await pool.end();
        }
      }
    };
  } catch (error) {
    // Nếu init hoặc listen thất bại, không rò connection pool.
    try {
      await server?.stopAccepting();
    } finally {
      await pool.end();
    }
    throw error;
  }
}
```

`createPgPool`, `pingDatabase`, `createHttpApp` và `startHttpServer` là **factory functions minh họa**, do hạ tầng dự án implement. Một application chạy thật cần khai báo/import chúng tại bootstrap.

Giá trị của ví dụ là **lifecycle và thứ tự**:

1. Đọc config.
2. Tạo pool.
3. Kiểm tra dependency cần thiết.
4. Tạo adapter, policy và use case.
5. Tạo inbound route.
6. Bật HTTP listener.
7. Trả một handle để shutdown.
8. Nếu có lỗi ở bất kỳ bước khởi động nào, dọn tài nguyên đã cấp phát.

### 11.3. Hàm main chỉ điều phối process

```ts
// bootstrap/main.ts — pseudocode
async function main(): Promise<void> {
  const config = parseConfig(process.env);
  const runtime = await createHttpRuntime(config);

  // Đăng ký process shutdown signal ở infrastructure.
  installTerminationHandlers(async () => {
    await runtime.stop();
  });
}

main().catch((error) => {
  reportStartupFailureSafely(error);
  process.exitCode = 1;
});
```

`process.env`, OS signals và exit code là trách nhiệm **entry point/bootstrap**. Domain không cần biết chúng.

### 11.4. “Constructor chỉ gán dependency” giúp lifecycle đơn giản hơn

Nếu constructor của `PgRegistrationUnitOfWork` tự mở connection và constructor của use case gọi remote service để lấy config, rất khó biết tài nguyên nào đã được cấp phát khi startup thất bại.

Ưu tiên:

- Constructor nhận reference và kiểm tra ràng buộc cấu hình đồng bộ đơn giản.
- Async initialization explicit: `await client.connect()` hoặc `await pingDatabase(pool)` tại bootstrap/adapter lifecycle.
- Cleanup explicit theo thứ tự ownership.
- Tránh “fire-and-forget async” bên trong constructor.

## 12. Lifetime và scope: phần quan trọng của object graph

Việc tạo được các instance chưa đủ. Root còn phải quyết định **chúng tồn tại bao lâu** và có an toàn khi được dùng đồng thời không.

| Scope | Ví dụ | Khi tạo | Khi giải phóng | Rủi ro nếu dùng sai |
| --- | --- | --- | --- | --- |
| Process/application singleton | Config readonly, policy thuần, DB pool | Startup | Shutdown | Giữ mutable request state gây rò giữa users |
| Shared stateless service | Use case chỉ giữ ports, formatter | Startup | Shutdown | Nếu lưu trạng thái per request trong field sẽ race |
| Request scope | Command DTO, request trace context | Khi inbound request đến | Khi request xong | Đưa vào singleton gây identity leak |
| Transaction scope | SQL connection, transaction session | Khi bắt đầu UoW | Commit/rollback + release | Dùng lại connection đang ở transaction khác |
| Operation/transient | Result DTO, mapper local state | Khi được gọi | Theo call stack/GC | Tạo quá nhiều pool/client dài hạn |
| Worker lifecycle | Queue consumer/relay | Worker startup | Graceful shutdown | Không dừng polling hoặc không flush ACK |

### 12.1. Connection pool và connection không có cùng lifetime

`Pool` có thể là process-wide singleton, nhưng **connection được mượn từ pool không phải singleton**. Mỗi transaction có connection riêng, được trả về pool qua `finally`.

Không inject một `SqlClient` đã `BEGIN` vào singleton use case dùng bởi mọi request. Điều đó dễ trộn transaction của các học viên khác nhau.

### 12.2. Stateless use case có thể reuse

Trong ví dụ, `RegisterEnrollment` không lưu `currentLearnerId`, `requestId` hay `currentTransaction` ở field instance; các dữ kiện này là tham số cục bộ của `execute`. Vì vậy, cùng một use case instance có thể phục vụ nhiều request đồng thời **nếu các dependencies của nó tuân thủ contract thread/concurrency-safe phù hợp**.

Không nên viết:

```ts
// SAI: singleton có mutable state dùng chung giữa requests.
class RegisterEnrollment {
  private currentLearnerId = "";

  async execute(command: RegisterEnrollmentCommand) {
    this.currentLearnerId = command.actor.learnerId;
    await someAsyncCall();
    // Request khác có thể đã ghi đè currentLearnerId.
  }
}
```

Thay bằng biến local `const learnerId = command.actor.learnerId` hoặc truyền context vào method/port.

### 12.3. Khi cần per-request dependency

Có những service cần request-specific context, như tenant-scoped logger, per-request unit of work hoặc authorization context. Có thể tạo một **factory do bootstrap sở hữu**:

```ts
type RequestScope = Readonly<{
  actorId: string;
  tenantId: string;
}>;

export type ScopedUseCaseFactory = (
  scope: RequestScope
) => RegisterEnrollmentInput;

// Bootstrap:
const makeScopedRegister: ScopedUseCaseFactory = (scope) => {
  const scopedAudit: AuditWriter = new ScopedAuditAdapter(
    auditSink,
    scope
  );

  return new RegisterEnrollmentWithAudit(
    uow,
    policy,
    clock,
    ids,
    scopedAudit
  );
};
```

Đây là **biến thể minh họa** với use case `RegisterEnrollmentWithAudit` và port `AuditWriter` bổ sung; không phải thay thế trực tiếp đoạn `RegisterEnrollment` trước đó. Nếu use case đã nhận actor context như command, thường **không cần** tạo instance mới mỗi request. Chỉ dùng request factory khi lifetime/scope thực sự buộc như vậy.

Quan trọng: factory cần được inject vào inbound adapter hoặc request handler; application/domain không nên gọi global container để tự lấy scoped instance.

### 12.4. Điều gì xảy ra với cache?

Cache của dữ liệu không nhạy cảm hoặc cache tenant-aware có thể tồn tại dài hạn, nhưng cache phải dùng key kèm scope và có invalidation phù hợp. Không vì cache adapter là singleton mà cho phép trộn dữ liệu tenant A và tenant B.

## 13. Manual DI khác DI container như thế nào?

**Dependency Injection** là nguyên tắc **đưa dependency từ bên ngoài vào** một object, thường qua constructor. **DI container** là công cụ có thể tự xây object graph từ registrations/configuration.

Manual DI:

```ts
const uow = new PgRegistrationUnitOfWork(pool);
const policy = new RegistrationPolicy();
const useCase = new RegisterEnrollment(
  uow,
  policy,
  new SystemClock(),
  new UuidEnrollmentIdSource()
);
```

Container-based DI (pseudocode):

```ts
container.register("RegistrationUnitOfWork", PgRegistrationUnitOfWork);
container.register("Clock", SystemClock);
container.register("EnrollmentIdSource", UuidEnrollmentIdSource);
const useCase = container.resolve("RegisterEnrollment");
```

Cả hai có thể tuân Dependency Rule nếu **application không phụ thuộc vào container** và registrations nằm ở lớp ngoài. Container không tự động làm kiến trúc sạch; manual DI không tự động làm nó chậm hoặc kém “enterprise”.

### 13.1. Khi nào manual constructor wiring là lựa chọn tốt?

- Số đối tượng và entry point còn vừa phải.
- Muốn đọc toàn bộ graph bằng IDE, không cần reflection.
- Cần startup/lifecycle minh bạch.
- Muốn compiler báo constructor thiếu dependency.
- Đang dạy/đánh giá Dependency Rule.
- Muốn thử thay một adapter bằng fake dễ dàng.

### 13.2. Khi nào DI container có ích?

- Graph lớn, nhiều environment-specific registrations.
- Cần scope/lifetime có cấu trúc phức tạp.
- Có nhiều module ứng dụng được lắp vào một host.
- Framework đã có container ổn định và team hiểu rõ việc quản lý lifetime.

Khi dùng container vẫn nên giữ **composition declarations tập trung ở outer layer**, tránh đăng ký hidden trong domain/application. Đừng để service lấy `container.resolve()` bên trong method nghiệp vụ.

### 13.3. Không cần interface cho mọi class

`RegistrationPolicy` là class domain thuần, không có I/O và không nhất thiết phải có một `IRegistrationPolicy` chỉ để thỏa mãn DI. Port có giá trị khi nó mô tả một **capability/contract có ý nghĩa và phụ thuộc cần đảo chiều**.

Hãy tạo interface cho output port hoặc nơi cần thay thế/kiểm thử hợp lý, không nhân đôi mọi class thành interface trùng tên.

## 14. Graph construction order và vòng phụ thuộc

### 14.1. Wiring theo thứ tự topological

Với graph không có vòng:

```text
Configuration
   ↓
DB Pool
   ↓
Postgres Adapter
   ↓
Use Case (cùng Domain Policy, Clock, ID Source)
   ↓
HTTP Controller
   ↓
HTTP Server
```

Cần tạo dependency trước dependent. Việc tổ chức code theo các hàm nhỏ như `makeInfrastructure()`, `makeUseCases()`, `makeHttpAdapters()` có thể giúp đọc rõ hơn, miễn là chúng vẫn thuộc lớp composition/outer layer.

### 14.2. Vòng phụ thuộc là tín hiệu cần xem lại thiết kế

Giả sử:

```text
EnrollmentService → NotificationService
NotificationService → EnrollmentService
```

Nếu hai service yêu cầu constructor của nhau, rất khó tạo bằng `new`. Không nên vội dùng lazy proxy/global container để “giải quyết” một vòng chưa rõ nguyên nhân.

Các câu hỏi cần đặt:

- Một service có chứa hai trách nhiệm lẫn nhau không?
- Có một use case coordinator nên đứng giữa hai capability không?
- Có thể thay direct callback bằng domain/application event đã được phân ranh giới không?
- Có thể tách query port và command port thay vì mỗi service biết toàn bộ service kia không?
- Vòng ở **mã nguồn** hay chỉ ở **runtime workflow**? Hai trường hợp khác nhau.

### 14.3. Graph object tham chiếu vòng không luôn là sai, nhưng cần giải thích

Một số cơ chế infrastructure như actor runtimes, event loops hoặc bidirectional callbacks có reference vòng ở runtime hợp lệ. Nhưng một vòng giữa domain/application modules khiến thay đổi lan rộng và khó giữ Dependency Rule.

Manual constructor wiring làm vòng phụ thuộc **hiện ra sớm**, là lợi ích chứ không phải nhược điểm.

## 15. Phân chia root khi có nhiều entry points

Một codebase có thể có:

- HTTP API process.
- Worker đọc message.
- CLI tool của bộ phận vận hành.
- Scheduled job.

Không nhất thiết cả bốn phải khởi tạo toàn bộ server, queue consumer và HTTP adapter. Mỗi entry point có thể có **Composition Root riêng**, tái sử dụng những factory outer-layer phù hợp.

```mermaid
flowchart TB
    Shared["Shared infrastructure factory\n(buildPostgres / buildClock / buildPorts)"]
    HttpRoot["HTTP Composition Root"]
    WorkerRoot["Worker Composition Root"]
    CliRoot["CLI Composition Root"]
    Api["HTTP Adapter"]
    Consumer["Queue Consumer Adapter"]
    Cli["CLI Adapter"]
    App["Application Use Cases"]

    Shared --> HttpRoot
    Shared --> WorkerRoot
    Shared --> CliRoot
    HttpRoot --> Api
    WorkerRoot --> Consumer
    CliRoot --> Cli
    Api --> App
    Consumer --> App
    Cli --> App
```

Sơ đồ là **wiring/usage overview**; trong source dependency graph thực tế, inbound adapters import application contracts, và các roots import các factory/implementations.

### 15.1. Không tạo HTTP server khi chạy CLI

Ví dụ CLI chỉ cần `GetCourseInfo` và query adapter; root của CLI nên khởi tạo những dependency cần cho lệnh đó. Nó không nên gọi `createHttpRuntime()` rồi shutdown server chỉ để dùng lại repository.

### 15.2. Worker cần lifecycle khác HTTP app

Queue worker phải xử lý consumer ACK, retry và graceful stop polling; HTTP app phải dừng nhận request, đợi in-flight. Dùng factory chung cho connection pool có thể hợp lý, nhưng **lifecycle chủ sở hữu** phải rõ theo process.

### 15.3. Tránh một root global cho mọi test và mọi entry point

Nếu test unit gọi một hàm `globalBootstrap()` làm mở DB/network và tạo hàng chục service, test sẽ chậm, khó cô lập. Nên cho test trực tiếp tạo use case với fake ports hoặc dùng **test composition** phù hợp với phạm vi integration test.

## 16. Chọn implementation theo môi trường mà không rò config vào core

### 16.1. Production wiring

```ts
const uow: RegistrationUnitOfWork =
  new PgRegistrationUnitOfWork(postgresPool);

const clock: Clock = new SystemClock();
const ids: EnrollmentIdSource =
  new UuidEnrollmentIdSource();
```

### 16.2. Development wiring

```ts
const uow: RegistrationUnitOfWork =
  new InMemoryRegistrationUnitOfWork(devSeed);

const clock: Clock = new FixedClock(devEpochMs);
const ids: EnrollmentIdSource =
  new IncrementingEnrollmentIdSource();
```

Đây là một **biến thể dev/test**, không mặc định phù hợp để lưu dữ liệu production. Nếu cần phát triển gần production, dùng PostgreSQL container/test instance với scope được bảo vệ có thể phù hợp hơn.

### 16.3. Chọn implementation tại root

```ts
function buildRegistrationUnitOfWork(
  config: AppConfig,
  pool: SqlPool
): RegistrationUnitOfWork {
  if (config.environment === "test") {
    return new InMemoryRegistrationUnitOfWork();
  }
  return new PgRegistrationUnitOfWork(pool);
}
```

`AppConfig` ở ví dụ này được mở rộng có `environment` so với kiểu tối giản ở mục 11. Điều cần học là **điểm chọn adapter ở outer layer**; dự án thật phải khai báo config tương ứng và tránh dùng test adapter do cấu hình môi trường production sai.

Không viết:

```ts
// SAI: use case biết environment và chọn adapter.
if (process.env.NODE_ENV === "production") {
  this.repo = new PgRegistrationUnitOfWork(...);
} else {
  this.repo = new InMemoryRegistrationUnitOfWork();
}
```

Điều này vi phạm mục đích của Composition Root.

### 16.4. Không dùng fallback nguy hiểm

Nếu thiếu database URL ở production, fail fast. **Không** tự fallback sang in-memory repository chỉ để process khởi động, vì dữ liệu có thể biến mất sau restart và người dùng tưởng đã ghi thành công.

Tương tự, nếu cấu hình authentication provider lỗi, không tự chọn “allow all” policy. Fallback thay đổi tính an toàn cần là quyết định explicit của sản phẩm và vận hành.

## 17. Truy vết đồ thị đối tượng khi debug

Một vấn đề thực tế: ứng dụng đang dùng adapter nào? `Clock` nào? Có hai connection pools vô tình được tạo không?

Manual root giúp trả lời bằng code. Khi debug, hãy kiểm tra:

1. Entry point nào chạy: HTTP, worker hay CLI?
2. Hàm `main()` gọi builder nào?
3. `new` nào tạo object cần tìm?
4. Object đó nhận reference nào?
5. Reference đó được tạo một lần hay trên mỗi request?
6. Khi shutdown, tài nguyên nào phải được release?
7. Có đường code nào bỏ qua root để tự tạo adapter không?

Có thể thêm **diagnostic graph metadata không chứa secret** khi startup:

```text
HTTP_ROOT:
  RegisterEnrollment → PgRegistrationUnitOfWork
  RegistrationPolicy → Stateless
  Clock → SystemClock
  EnrollmentIdSource → UuidEnrollmentIdSource
  Database Pool → PostgreSQL (maxConnections=10)
```

Chỉ log **tên implementation và thông tin không nhạy cảm**. Không log connection string, access token hoặc raw configuration. Bất kỳ graph inspector nào cũng phải tránh serialize object có credential.

### 17.1. Không in toàn bộ object graph bằng JSON

JSON.stringify toàn bộ bootstrap object có thể gặp circular references, lộ secrets, tạo log khổng lồ hoặc serialize SDK internal state. Một danh sách component names được kiểm soát an toàn hơn.

### 17.2. Object identity có quan trọng

Hai lời gọi:

```ts
const handlerA = makeRegisterRoute(
  new RegisterEnrollment(new PgRegistrationUnitOfWork(newPool()), ...)
);
const handlerB = makeRegisterRoute(
  new RegisterEnrollment(new PgRegistrationUnitOfWork(newPool()), ...)
);
```

có thể vô tình tạo **hai DB pools**. Sử dụng rõ một pool variable và inject cho các adapters giúp tránh nhân tài nguyên không cần thiết.

Snippet trên cố ý rút gọn bằng `...` để minh họa anti-pattern; không phải TypeScript chạy độc lập.

## 18. Test đơn vị: lắp use case thủ công bằng fake ports

Đây là một trong những lợi ích thấy ngay của constructor injection. Ta không phải mock cả DI container hoặc mở DB.

### 18.1. Fake transaction port

```ts
// tests/RegisterEnrollment.test.ts (minh họa)
import type {
  RegistrationSession,
  RegistrationUnitOfWork
} from "../application/ports/RegistrationPorts";

const inserted: Array<{
  enrollmentId: string;
  learnerId: string;
}> = [];

const session: RegistrationSession = {
  learnerBelongsToTenant: async () => true,
  loadFacts: async () => ({
    published: true,
    registrationOpen: true,
    startsAtEpochMs: 200,
    capacity: 2,
    activeCount: 1,
    activeEnrollmentIdForLearner: null
  }),
  insertActive: async (row) => {
    inserted.push({
      enrollmentId: row.enrollmentId,
      learnerId: row.learnerId
    });
  }
};

const fakeUow: RegistrationUnitOfWork = {
  withinCourse: async (_scope, work) => work(session)
};

const useCase = new RegisterEnrollment(
  fakeUow,
  new RegistrationPolicy(),
  { nowEpochMs: () => 100 },
  { next: () => "enr-100" }
);

const result = await useCase.execute({
  actor: { learnerId: "learner-42", tenantId: "school-a" },
  courseId: "clean-101"
});

console.assert(result.kind === "created");
console.assert(inserted.length === 1);
console.assert(inserted[0].enrollmentId === "enr-100");
console.assert(inserted[0].learnerId === "learner-42");
```

Test có thể chạy không cần Express, PostgreSQL, internet, environment variables hoặc global state. Dữ kiện/clock/ID có thể định trước nên kết quả deterministic.

### 18.2. Các tình huống cần fake

| Đầu vào hoặc fake behavior | Kỳ vọng |
| --- | --- |
| Learner không thuộc tenant | `forbidden`, không load/insert enrollment |
| Course không có trong tenant | `not_found` |
| Có enrollment ACTIVE hiện hữu | `already_registered`, không insert |
| Course chưa published/đã đóng/bắt đầu | `unavailable` |
| `activeCount === capacity` | `full` |
| Còn chỗ hợp lệ | `created`, insert đúng ID/learner/timestamp |
| `insertActive` throw | Use case không trả `created` |
| `withinCourse` reject do commit error | Promise reject; presenter xử lý lỗi an toàn |

Fake chỉ chứng minh **cách use case phối hợp với port**. Nó **không chứng minh** PostgreSQL lock thực sự bảo vệ quota, unique index tồn tại hoặc COMMIT xong mới resolve. Những điều đó cần DB integration tests.

### 18.3. Unit test Controller với fake input port

```ts
const received: RegisterEnrollmentCommand[] = [];

const fakeInput: RegisterEnrollmentInput = {
  execute: async (command) => {
    received.push(command);
    return { kind: "created", enrollmentId: "enr-100" };
  }
};

const route = makeRegisterRoute(fakeInput);
// Gọi route với fake Request/Response.
// Assert:
// - learnerId, tenantId đến từ trusted principal.
// - courseId được parse từ route.
// - response status 201 + enrollment_id.
// - không chuyển raw Request hoặc token vào command.
```

Controller test không cần tạo `PgRegistrationUnitOfWork`. Đó là bằng chứng **Composition Root không bị gọi ngầm trong inbound adapter**.

## 19. Integration test: lắp một graph nhỏ với adapter thật

Unit test không cần database, nhưng cần những bài kiểm tra hạ tầng riêng:

1. Tạo PostgreSQL test pool được cô lập.
2. Khởi tạo `PgRegistrationUnitOfWork(pool)`.
3. Lắp `RegisterEnrollment` với fixed clock/ID generator.
4. Seed test course/learner bằng fixture.
5. Gọi use case.
6. Query database để kiểm tra row/constraints/commit.
7. Rollback/cleanup fixture và đóng pool.

```ts
// Pseudocode cho integration test root
const pool = createTestPgPool(testConfig);
try {
  const uow = new PgRegistrationUnitOfWork(pool);
  const useCase = new RegisterEnrollment(
    uow,
    new RegistrationPolicy(),
    { nowEpochMs: () => 100 },
    { next: () => "enr-it-100" }
  );

  await seedCourseAndLearner(pool);
  const result = await useCase.execute(testCommand);
  assert(result.kind === "created");
  await assertEnrollmentCommitted(pool, "enr-it-100");
} finally {
  await pool.end();
}
```

Test dùng **test database thật** cho concurrency/transaction, không chạy nhầm production database. `seedCourseAndLearner` và `assertEnrollmentCommitted` là test helpers minh họa; thực tế cần fixture/migration phù hợp.

### 19.1. Test sự nhất quán cạnh tranh

Khởi chạy hai lệnh cho hai học viên tranh chỗ cuối trong cùng Course và assert:

- Tối đa một enrollment mới thành công.
- `activeCount ≤ capacity` sau hai request.
- Không có cặp learner/course có hai enrollment ACTIVE.
- Giao dịch lỗi rollback đúng.
- Không trả `created` trước khi commit hoàn tất.

Những test này đánh giá **implementation của output port**, không chỉ object graph.

### 19.2. Smoke test toàn bộ startup graph

Tạo HTTP runtime trong test environment, gửi một request qua HTTP framework để xác minh:

- Các constructor registrations đủ.
- Controller đã được gắn route.
- Middleware authentication hoạt động.
- Use case gọi đúng adapter.
- Pool được tạo/đóng đúng.
- Readiness không báo sớm trước dependency check.

Nếu dùng container DI sau này, smoke test graph càng quan trọng vì một số lỗi resolution chỉ xuất hiện tại runtime.

### 19.3. Kiểm tra kiến trúc bằng import rules

```text
domain/**        không import application/**, adapters/**, bootstrap/**
application/**   import domain/** và ports của mình;
                 không import adapters/**, HTTP framework, ORM
adapters/**      import application ports và domain types nếu cần
bootstrap/**     import mọi concrete adapter/entry point để wiring
```

Trong TypeScript, `import type` vẫn tạo **phụ thuộc mã nguồn** dù type bị xóa khi transpile. Hãy kiểm tra alias, barrel exports và các package generated types để ngăn import vòng ngoài từ lớp trong.

## 20. Constructor có quá nhiều dependency: đánh giá đúng tín hiệu

Một constructor có 12 dependency không tự động là lỗi, nhưng có thể nói rằng class đang làm quá nhiều:

```ts
class ProcessEntireCourseLifecycle {
  constructor(
    private readonly learnerRepo: LearnerRepository,
    private readonly courseRepo: CourseRepository,
    private readonly enrollmentRepo: EnrollmentRepository,
    private readonly billing: BillingGateway,
    private readonly mail: MailSender,
    private readonly files: FileStorage,
    private readonly search: SearchIndex,
    private readonly eventBus: EventPublisher,
    private readonly analytics: AnalyticsWriter,
    private readonly clock: Clock,
    private readonly ids: IdSource,
    private readonly audit: AuditPort
  ) {}
}
```

Hãy hỏi:

- Class này đang điều phối **một mục tiêu rõ** hay nhiều mục tiêu khác nhau?
- Có nên tách thành nhiều use cases nhỏ và workflow coordinator?
- Có nhóm operations nào thật sự thuộc cùng một port như `RegistrationTransaction`?
- Một số dependency chỉ phục vụ side effects hậu xử lý có thể chuyển sang outbox/worker?
- Có đang inject những helper không có state qua nhiều lớp không cần thiết?

### 20.1. Một options object không làm mất dependency

Nếu constructor quá dài vì syntax, có thể dùng named dependencies object:

```ts
type RegisterDependencies = Readonly<{
  uow: RegistrationUnitOfWork;
  policy: RegistrationPolicy;
  clock: Clock;
  ids: EnrollmentIdSource;
}>;

class RegisterEnrollment {
  constructor(private readonly deps: RegisterDependencies) {}
}
```

Cách này vẫn **tường minh và type-safe** nếu object có field rõ ràng. Không nên thay bằng `deps: any` hoặc `services: Record<string, unknown>` rồi resolve theo string rải rác ở runtime.

### 20.2. Không tạo “God Factory”

Một `AppFactory` chứa 200 method truy cập mọi service có thể thành một service locator trá hình. Ưu tiên factory có ý nghĩa lắp ghép rõ, ví dụ `buildRegistrationFeature` hoặc `buildHttpRuntime` ở bootstrap, trả những entry-point contracts cần dùng.

## 21. Anti-pattern: Service Locator và Global Singleton

### 21.1. Service Locator ẩn dependency

```ts
// SAI: use case không cho biết mình cần repository.
class RegisterEnrollment {
  async execute(cmd: RegisterEnrollmentCommand) {
    const repo = GlobalContainer.get("registrationRepository");
    const clock = GlobalContainer.get("clock");
    // ...
  }
}
```

Hậu quả:

- Constructor trông không cần gì nhưng method lại phụ thuộc hạ tầng.
- Test phải cấu hình global state, dễ ảnh hưởng lẫn nhau.
- Đổi container có thể buộc sửa application.
- Vòng phụ thuộc có thể chỉ lộ ra khi chạy.
- Dependency Rule dễ bị phá vỡ nếu global container thuộc framework.

**Sửa:** truyền `RegistrationUnitOfWork`, `Clock`, `EnrollmentIdSource` qua constructor.

### 21.2. Static singleton repository

```ts
// SAI khi biến repository thành state toàn cục không kiểm soát.
class EnrollmentRepository {
  static instance = new PgEnrollmentRepository(
    createPgPool(process.env.DATABASE_URL!)
  );
}
```

Cách này làm process có thể tạo pool ở thời điểm import module, gây khó startup và shutdown. Nếu muốn một pool dùng chung, tạo **một instance tại root**, giữ trong biến local và truyền qua constructor.

### 21.3. Constructor tự làm network I/O

```ts
// SAI: constructor async I/O không thể chờ hợp đồng khởi tạo rõ.
class RemoteCourseCatalog {
  constructor() {
    void fetch("https://catalog.example/health");
  }
}
```

Startup có thể báo ready trước khi I/O xong; promise rejection dễ bị bỏ quên. Nên có `await catalog.initialize()` hoặc `await checkCatalogConnectivity()` trong lifecycle bootstrap khi dependency thực sự cần được kiểm tra trước readiness.

### 21.4. Root chọn policy tùy tiện theo UI

Composition Root có thể chọn adapter implementation, nhưng không nên có các nhánh như “tenant VIP thì bỏ qua quota”. Những chính sách đó thuộc application/domain, với dữ kiện nghiệp vụ được truy xuất qua port. Root không phải nơi chứa quy tắc nghiệp vụ chỉ vì nó dễ truy cập config.

## 22. Các hiểu nhầm thường gặp về Composition Root

| Nhận định | Điều cần làm rõ |
| --- | --- |
| “Cứ dùng constructor injection là sạch.” | Còn phải kiểm tra **port ownership** và source dependency; inject concrete ORM client vào use case vẫn sai mục tiêu |
| “Composition Root bắt buộc là một file.” | Không; có thể phân vùng wiring theo feature nhưng quyền chọn implementation nằm ở lớp ngoài |
| “Root là nơi mọi object trong hệ thống phải được tạo.” | Không; domain entity, DTO và object tạm có thể được tạo trong use case/domain theo nghiệp vụ |
| “Một root cho tất cả process.” | HTTP, CLI, worker có thể có roots riêng với lifecycle riêng |
| “Use case gọi adapter nên import adapter là hợp lý.” | Runtime call và source import khác nhau; use case chỉ import port |
| “DI container luôn tốt hơn manual.” | Container có ích ở graph lớn, nhưng có thể che lỗi scope và registrations |
| “Singleton cho mọi service tiết kiệm nhất.” | Request state và transaction connection không được chia sẻ tùy tiện |
| “Root nên catch mọi lỗi để app luôn khởi động.” | Missing essential config/dependency nên fail fast, không fallback mất an toàn |
| “Fake port test chứng minh PostgreSQL bảo vệ quota.” | Không; cần DB integration/concurrency test |
| “Có nhiều constructor dependencies thì giải pháp là service locator.” | Nên xem lại ranh giới trách nhiệm và nhóm contract rõ nghĩa |
| “Để controller `new` use case cho tiện.” | Khi đó chọn implementation phân tán, khó dùng chung và test |
| “Phải interface hóa mọi policy thuần.” | Không bắt buộc; class domain thuần không có I/O có thể inject trực tiếp |

## 23. Quy trình xây Composition Root thủ công

Có thể dùng quy trình sau khi bắt đầu một tính năng:

1. **Chọn một use case và liệt kê nhu cầu thực sự.** Ví dụ `RegisterEnrollment` cần transaction, policy, clock, ID source.
2. **Định nghĩa input contract** không chứa HTTP/SQL/SDK types.
3. **Định nghĩa output ports** ở application theo nhu cầu, bao gồm consistency/error semantics.
4. **Viết use case có constructor tường minh**; giữ dữ liệu request ở tham số method.
5. **Viết domain policy thuần**, kiểm thử với dữ kiện bất biến.
6. **Viết outbound adapter** implement port, đóng gói driver/connection và mapping.
7. **Viết inbound adapter** nhận input port, không tự tạo use case.
8. **Tạo graph trong bootstrap** bằng `new` theo thứ tự dependency trước.
9. **Validate config và khởi động resources**, chỉ báo readiness sau những điều kiện bắt buộc.
10. **Quyết định scope/lifetime** của pool, use case, transaction, request context.
11. **Dùng factory nhỏ nếu graph lớn**, nhưng giữ registrations ở outer layer.
12. **Viết fake composition cho unit test** và adapter composition cho integration test.
13. **Kiểm tra import rules**, đặc biệt application → adapters.
14. **Thử thay một dependency** để đánh giá coupling: PostgreSQL → fake, system clock → fixed clock, Express → CLI.
15. **Thử lỗi startup/shutdown** để chắc chắn không rò tài nguyên.

Quy trình nhấn mạnh **graph được nhìn thấy và kiểm chứng được**, không nhấn mạnh số lượng class hay DI framework.

## 24. Bài tập thực hành

### Bài 1 — Vẽ đồ thị đối tượng

Cho các thành phần: `RegisterEnrollment`, `RegistrationPolicy`, `RegistrationUnitOfWork`, `PgRegistrationUnitOfWork`, `SqlPool`, `Clock`, `EnrollmentIdSource`, `RegisterController`. Hãy vẽ **runtime object graph** và nêu đối tượng nào nên sống toàn process, đối tượng nào chỉ sống trong transaction.

### Bài 2 — Vẽ đồ thị import khác runtime

Từ cùng sơ đồ, vẽ **source dependency graph**. Vì sao `RegisterEnrollment` gọi `PgRegistrationUnitOfWork` ở runtime nhưng không được import class đó?

### Bài 3 — Tách “new” khỏi lớp trong

Code ban đầu:

```ts
class RegisterEnrollment {
  async execute(command: RegisterEnrollmentCommand) {
    const pool = new Pool();
    const repo = new PgEnrollmentRepository(pool);
    // ...
  }
}
```

Hãy tách output port, constructor injection và Composition Root. Nêu điều gì phải được cleanup nếu kết nối hoặc khởi động server thất bại.

### Bài 4 — Lỗi scope

Một singleton `RequestContext` chứa `currentUserId` được một middleware ghi vào trước khi use case chạy. Hai request đồng thời có thể gây lỗi gì? Hãy thiết kế lại để dùng command/actor context tường minh.

### Bài 5 — Unit test không cần framework

Tạo fake `RegistrationUnitOfWork`, fixed clock và fake ID generator. Assert use case trả `created` trong happy path, `full` khi hết chỗ, `forbidden` khi learner ngoài tenant và không insert sau lỗi chính sách.

### Bài 6 — Test transaction thật

Lắp `PgRegistrationUnitOfWork` với PostgreSQL test pool. Tạo khóa còn một chỗ, cho hai learner đăng ký đồng thời. Assert `activeCount ≤ capacity`, transaction không báo success trước commit và pool không rò connection.

### Bài 7 — Multiple entry points

Một codebase có HTTP API và queue worker. Hãy xây hai composition roots dùng chung domain/application nhưng không tạo HTTP server trong worker. Nêu dependency lifecycle nào nên riêng và factory nào có thể tái sử dụng.

### Bài 8 — Phân tích vòng phụ thuộc

Hai services `PaymentService` và `EnrollmentService` constructor-inject lẫn nhau. Hãy nêu ba hướng tái cấu trúc để bỏ vòng mà không dùng global container hoặc property injection mù.

### Bài 9 — Thiết kế fail-fast

Ứng dụng production thiếu `DATABASE_URL`. Có nên tự động chuyển sang `InMemoryRegistrationUnitOfWork` không? Đề xuất cách validate config, ghi log an toàn và giải phóng tài nguyên nếu `startHttpServer` thất bại.

### Bài 10 — Đánh giá nhu cầu container DI

Một ứng dụng có hơn 100 components và nhiều scopes. Hãy nêu tiêu chí quyết định chuyển sang container DI. Nếu chuyển, rules nào phải giữ để domain/application không phụ thuộc container và graph vẫn có thể test?

### Câu hỏi tự kiểm tra

1. **Composition Root có phải domain service không?** Không; nó là lớp ngoài lắp object graph.
2. **Manual DI có cần thư viện container không?** Không; constructor và `new` có thể đủ.
3. **Use case nên import concrete PostgreSQL adapter không?** Không; nó phụ thuộc output port.
4. **Runtime call direction có giống source dependency direction không?** Không nhất thiết.
5. **Pool và transaction connection có nên là cùng singleton không?** Không; pool chia sẻ, connection theo operation.
6. **Một stateless use case instance có thể phục vụ nhiều request không?** Có nếu dependencies và state an toàn.
7. **Có nên lưu actor ID ở field singleton use case không?** Không; dễ rò giữa requests.
8. **Constructor có nên gọi network không?** Nên tránh; async initialization thuộc lifecycle rõ ràng.
9. **Fake port test đủ chứng minh SQL transaction không race không?** Không; cần integration test.
10. **Composition Root có thể tách thành nhiều factory không?** Có, nếu vẫn giữ lựa chọn implementation ở outer layer.
11. **Có bắt buộc mọi class đều có interface không?** Không; chỉ tạo abstraction có giá trị.
12. **DI container có tự động bảo đảm Clean Architecture không?** Không; còn phụ thuộc vào graph ownership và import rules.

## 25. Checklist review đồ thị đối tượng

- **Một điểm lắp ghép dễ tìm?** Entry point gọi bootstrap/root rõ ràng.
- **Source imports đúng chiều?** Application/domain không import concrete infrastructure hoặc DI container.
- **Constructors tường minh?** Dependencies được truyền vào, không tự tìm qua global state.
- **Port có ý nghĩa?** Contract mô tả nhu cầu use case, không copy API framework.
- **Object graph có vòng khó giải thích không?** Nếu có, xem lại trách nhiệm.
- **Scope hợp lệ?** Pool dài hạn, transaction connection ngắn hạn, request context không nằm trong singleton.
- **Không I/O ẩn trong constructors?** Async init và cleanup thuộc lifecycle bootstrap.
- **Config được validate?** Không log secrets và không fallback mất an toàn.
- **Startup và shutdown rõ?** Mọi resource dài hạn đều có chủ sở hữu/cleanup.
- **Nhiều entry points có roots phù hợp?** Worker không khởi tạo HTTP server vô ích.
- **Test seam tốt?** Fake ports cho unit test; concrete adapters cho integration test.
- **Transaction contract có test?** Không chỉ dựa trên sơ đồ graph hoặc fake.
- **Không overengineering?** Không tạo DI framework/factory lớp lớp khi vài constructor đủ.
- **Đổi adapter có ít lan truyền?** Thay PostgreSQL bằng fake không buộc sửa application.
- **Kiểm tra runtime graph?** Có thể biết adapter/lifetime đang dùng mà không serialize secrets.

**Kết luận:** **Lắp ghép thủ công bằng constructor** là cách trực quan để hiểu Composition Root: những object cần nhau được nối bằng các tham số constructor, còn quyết định “dùng implementation nào” được giữ ở bootstrap phía ngoài. Nhờ vậy, đồ thị runtime có thể gọi từ use case ra adapter trong khi **phụ thuộc mã nguồn vẫn hướng vào domain/application** theo Dependency Rule. Một Composition Root tốt còn làm rõ **scope, startup/shutdown, cấu hình và test seam**, giúp thay framework hoặc database mà không viết lại chính sách đăng ký khóa học.
