# Vị trí của bootstrap module và quyền phụ thuộc vào các thành phần phía ngoài

## 1. Vì sao ứng dụng cần một nơi biết cả use case lẫn database?

Một nền tảng học tập có chức năng **phê duyệt đăng ký khóa học**. Chính sách quy định:

- Chỉ người có quyền quản lý khóa học mới được phê duyệt đăng ký thuộc khóa đó.
- Một `Enrollment` đang `PENDING` mới chuyển được sang `APPROVED`.
- Hai thao tác từ snapshot dữ liệu cũ không được cùng ghi đè trạng thái.
- Gửi thông báo cho người học là việc hậu giao dịch, không làm sai trạng thái đã commit.

Một class `ApproveEnrollment` được thiết kế nhận `EnrollmentRepository`, `ApproverAccess` và `Clock` qua constructor. Điều đó giúp use case không phụ thuộc PostgreSQL, Express hay SDK định danh. Nhưng ứng dụng vẫn phải trả lời:

> Ai tạo repository PostgreSQL, ai tạo authorization adapter, ai inject chúng vào use case, và ai nối use case với HTTP router?

Nếu không có nơi chịu trách nhiệm lắp ráp, hai lỗi phổ biến sẽ xuất hiện:

~~~typescript
// Sai: application trực tiếp chọn hạ tầng.
class ApproveEnrollment {
  private readonly db = new PostgresConnection(
    process.env.DATABASE_URL!
  );
}
~~~

~~~typescript
// Sai: controller tạo nguyên object graph ở mỗi request.
async function approveHttp(req: HttpRequest) {
  const pool = new PgPool(getDatabaseConfig());
  const repo = new PostgresEnrollmentRepository(pool);
  const useCase = new ApproveEnrollment(repo, /* ... */);
  return useCase.execute(/* ... */);
}
~~~

Cách thứ nhất đảo **Dependency Rule**; cách thứ hai đặt **composition và lifecycle** sai vị trí, có thể tạo một connection pool mới ở mỗi request.

**Composition root**, thường là **bootstrap module** hoặc tập module khởi động nhỏ, tập trung quyết định *chọn implementation nào, tạo theo thứ tự nào, sống trong scope nào và kết nối với entrypoint ra sao*.

Bài thuộc chương **Composition Root** của module Clean Architecture. Phạm vi module là tách chính sách nghiệp vụ khỏi giao diện, database và framework theo **Dependency Rule**, thiết kế entity, use case, boundary, adapter và composition root để phần mềm có thể tái cấu trúc mà không làm rò chính sách.

Sau bài, người học có thể:

1. Xác định vị trí của bootstrap theo codebase và vòng đời process.
2. Giải thích **vì sao bootstrap được phép import cả core và implementation phía ngoài**.
3. Phân biệt root, application service, framework module, adapter và service locator.
4. Lắp object graph cho HTTP, CLI hoặc worker mà application không cần biết driver.
5. Quản lý singleton/scoped/transient dependencies và transaction context.
6. Đưa config, secrets, decorator, resource cleanup và graceful shutdown về đúng lớp.
7. Kiểm thử wiring và bảo vệ chiều phụ thuộc bằng contract/architecture tests.
8. Nhận biết lúc composition root quá lớn hoặc DI abstraction không còn hữu ích.

Các ID/trạng thái và quyền phê duyệt trong ví dụ là giả định giảng dạy; phải xác nhận policy thật trước khi dùng production.

## 2. Định nghĩa composition root bằng trách nhiệm

**Composition root là nơi tạo, cấu hình, kết nối và quản lý vòng đời các dependency cần để khởi chạy một ứng dụng hoặc một executable entrypoint.**

Một root tối giản làm ba việc:

- **Chọn implementation:** `EnrollmentRepository` dùng PostgreSQL hay fake? `ApproverAccess` lấy quyền từ database hay external policy service?
- **Lắp dependency graph:** repository và access adapter đi vào `ApproveEnrollment`; use case đi vào HTTP controller; controller được đăng ký với router.
- **Quản lý runtime:** nạp config, mở pool và SDK client, bắt đầu server/consumer, đóng tài nguyên khi process dừng.

~~~typescript
const repo = new PostgresEnrollmentRepository(pool);
const access = new DatabaseApproverAccess(pool);
const useCase = new ApproveEnrollment(
  repo, access, systemClock
);
httpServer.register(createApprovalRoutes(useCase));
~~~

**Không nhất thiết có DI container.** Một factory function và constructor injection cũng là composition. DI framework chỉ hỗ trợ tự động hóa, nó không tự đảm bảo dependency direction.

Root **không phải** service nghiệp vụ trung tâm, global service locator để domain gọi, một “mega repository”, hay một nơi có quyền viết business rules tùy tiện. Root lắp ráp đối tượng; policy vẫn thuộc domain/application.

## 3. Vị trí của bootstrap theo các vòng Clean Architecture

~~~mermaid
flowchart TB
    BOOT["Bootstrap / Composition Root<br/>Vòng ngoài tại process entrypoint"]
    BOOT --> WEB["HTTP Framework Adapter"]
    BOOT --> WORK["Message Consumer Adapter"]
    BOOT --> SQL["SQL / ORM Adapter"]
    BOOT --> AUTH["Authorization Adapter"]
    BOOT --> APP["Application Use Case"]
    WEB --> APP
    WORK --> APP
    SQL -.->|"implements"| PORT["Application Repository Port"]
    AUTH -.->|"implements"| ACCESS["Application Access Port"]
    APP --> PORT
    APP --> ACCESS
    APP --> DOM["Domain Aggregate"]
    SQL --> DB[("Database")]
~~~

Hai chiều quan trọng:

- **Runtime control flow:** controller gọi use case, use case gọi repository object đã được inject, repository gọi database.
- **Source code dependency:** use case import port phía trong, adapter import port ấy để hiện thực. Use case không import PostgreSQL/Prisma client.

Root được quyền biết cả lớp phía trong lẫn lớp phía ngoài **vì bản thân nó nằm ở vòng ngoài**. Không có mũi tên source dependency từ domain hoặc application quay ra root.

### Hướng import mong muốn

~~~text
bootstrap/main.ts
  |--> application/ApproveEnrollment
  |--> adapters/http/createRouter
  |--> adapters/postgres/PostgresEnrollmentRepository
  |--> adapters/identity/DatabaseApproverAccess
  |--> infrastructure/createSqlPool

adapters/postgres/* -> application/EnrollmentRepository port
adapters/http/*     -> application/ApproveEnrollment input contract
application/*       -> domain/* + application ports
domain/*            -> không import bootstrap/ORM/framework
~~~

**Root có quyền biết nhiều implementation, không có quyền khiến policy phụ thuộc implementation.**

## 4. “Bootstrap được phép phụ thuộc phía ngoài” nghĩa chính xác là gì?

Câu hỏi thường gặp: “Dependency Rule hướng vào trong, tại sao bootstrap lại import SDK, framework và driver?”

Bởi vì **Dependency Rule bảo vệ chính sách ở các vòng trong**, không cấm module ở rìa ngoài biết các công cụ cần dùng để khởi động ứng dụng.

~~~typescript
// Hợp lệ trong bootstrap/main.ts:
import { ApproveEnrollment } from
  "../application/use-cases/approve-enrollment";
import { PostgresEnrollmentRepository } from
  "../adapters/postgres/enrollment-repository";
import { createSqlPool } from
  "../infrastructure/postgres/create-pool";
~~~

~~~typescript
// Sai nếu đặt trong application/use-cases:
import { PostgresEnrollmentRepository } from
  "../../adapters/postgres/enrollment-repository";

// Sai nếu đặt trong domain:
import { createSqlPool } from
  "../infrastructure/postgres/create-pool";
~~~

Root **biết để lắp**, nhưng không được viết thay luật như “môi trường staging thì bỏ qua quyền phê duyệt”, “với database A thì cho phê duyệt hai lần”. Nếu đổi adapter làm đổi business policy mà không có quyết định nghiệp vụ, ranh giới đã bị phá.

| Module | Được import domain | Được import application | Được import adapter/SDK | Được import bootstrap |
| --- | --- | --- | --- | --- |
| Domain | Nội bộ domain | Không | Không | Không |
| Application | Có | Nội bộ application | Không | Không |
| Inbound adapter | Khi cần | Có | Framework của kênh vào | Không |
| Outbound adapter | Có | Application ports | Driver/ORM/vendor SDK | Không |
| Bootstrap/root | Có khi cần | Có | Có | Nội bộ bootstrap |
| Integration tests | Có | Có | Có | Có thể khởi động root kiểm thử |

Tên folder là phương tiện tổ chức, không phải chứng minh đầy đủ về kiến trúc; điều quyết định là **hướng imports và quyền sở hữu hợp đồng**.

## 5. Phân biệt bootstrap, composition root và application core

**Application core** chứa domain/use case và các port mô tả điều cần làm, độc lập hệ thống triển khai.

**Bootstrap module** là code chạy khi process bắt đầu: đọc/validate runtime config, mở pool, xây dependency graph, đăng ký route/consumer, bắt đầu listening/polling, lắp shutdown.

**Composition root** là **vai trò kiến trúc** của nơi quyết định và thực hiện wiring. Nó có thể nằm trong `main.ts`, một hàm `buildApplication` hoặc tập cấu hình DI container.

Ứng dụng nhỏ:

~~~typescript
// main.ts (phác họa)
const config = readConfig();
const pool = await connectDatabase(config.databaseUrl);
const useCase = new ApproveEnrollment(
  new PostgresEnrollmentRepository(pool),
  new DatabaseApproverAccess(pool),
  { nowMs: () => Date.now() }
);
await serveHttp(useCase, config.httpPort);
~~~

Ứng dụng lớn:

~~~text
apps/api/src/main.ts
  |-- load / validate configuration
  |-- buildInfrastructure(config)
  |      |-- create database pool
  |      |-- create identity client
  |      |-- create telemetry
  |-- buildApplication(infrastructure ports)
  |-- bind HTTP routes
  |-- start server
  |-- drain + close on signal
~~~

Các builder vẫn thuộc **composition concern ở vòng ngoài**. Đừng kéo `buildApplication` vào use case chỉ để lấy singleton.

## 6. Đặt bootstrap ở đâu trong repository?

Một cách tổ chức dễ review:

~~~text
src/
  domain/
    enrollment.ts
  application/
    ports/
      enrollment-repository.ts
      approver-access.ts
    use-cases/
      approve-enrollment.ts
  adapters/
    http/
      approve-controller.ts
      express-router.ts
    persistence/
      postgres-enrollment-repository.ts
    identity/
      database-approver-access.ts
  infrastructure/
    postgres/create-pool.ts
    telemetry/create-telemetry.ts
  bootstrap/
    runtime-config.ts
    build-application.ts
    build-http.ts
    main.ts
~~~

Với monorepo nhiều executable:

~~~text
packages/
  domain/
  application/
  adapters/

apps/
  api/
    src/main.ts
    src/build-api.ts
  enrollment-worker/
    src/main.ts
    src/build-worker.ts
  admin-cli/
    src/main.ts
    src/build-cli.ts
~~~

Mỗi process có **composition root riêng**. HTTP server và queue worker không chia sẻ một object in-memory singleton; chúng chỉ chia sẻ **class, contract và package** theo deployment boundary.

Không bắt buộc có folder tên `bootstrap`. Có thể đặt `main.ts` ngay cạnh entrypoint hoặc dùng DI framework modules. Điều bắt buộc là **domain/application không cần import root để chạy**.

## 7. Chia nhỏ composition root mà không tạo God Module

Một root khởi đầu ngắn có thể phát triển thành 3.000 dòng nếu thêm DB, broker, cache, SDK, scheduler và observability. Giải pháp không phải chuyển business policy vào DI providers.

Chia theo trách nhiệm:

- `runtime-config.ts`: đọc/validate môi trường.
- `create-infrastructure.ts`: tạo pool, SDK, auth clients, telemetry.
- `build-application.ts`: truyền adapters vào use case constructors.
- `build-http.ts`: gắn controller/router/error handler.
- `main.ts`: orchestration start/health/shutdown.

Cùng một composition root có thể ủy quyền cho nhiều **composition functions**, miễn chỉ root/outer modules gọi các function ấy. Đừng biến từng use case thành một nơi có thể khởi tạo SDK theo ý riêng.

~~~text
root quyết định: dùng PostgresEnrollmentRepository.
adapter quyết định: UPDATE ... WHERE version = ? như thế nào.
application quyết định: ai được phê duyệt, trả outcome nào.
domain quyết định: PENDING -> APPROVED có hợp lệ không.
~~~

Root là **bản đồ kết nối**, không phải một tập business `if`.

## 8. Composition root không phải Service Locator

Constructor injection biểu lộ dependency:

~~~typescript
export class ApproveEnrollment {
  constructor(
    private readonly repository: EnrollmentRepository,
    private readonly access: ApproverAccess,
    private readonly clock: Clock
  ) {}
}
~~~

Service locator giấu dependency trong body:

~~~typescript
// Anti-pattern trong application:
class ApproveEnrollment {
  async execute(command: Command) {
    const repository =
      GlobalContainer.resolve("EnrollmentRepository");
    // ...
  }
}
~~~

Service locator khiến test phải chuẩn bị global container, application import runtime infrastructure, và request-scoped state dễ bị lấy nhầm. Root có thể dùng DI container `container.resolve` **để xây root graph**, nhưng use case/domain không nên chủ động gọi container.

**DI container không phải vấn đề; cho core tự truy vấn container mới là vấn đề.**

## 9. Phân biệt dependency graph, control flow và lifecycle

Một object graph:

~~~mermaid
flowchart TD
    MAIN["bootstrap/main"] --> POOL["SQL Pool"]
    MAIN --> METRICS["Metrics Client"]
    MAIN --> CLOCK["Clock"]
    POOL --> REPO["PostgresEnrollmentRepository"]
    POOL --> ACCESS["DatabaseApproverAccess"]
    REPO --> UC["ApproveEnrollment"]
    ACCESS --> UC
    CLOCK --> UC
    UC --> OBS["ObservedApprover"]
    METRICS --> OBS
    OBS --> CTRL["Approve HTTP Controller"]
    CTRL --> ROUTER["Router"]
~~~

Sơ đồ này cho thấy **tham chiếu được lắp** chứ không phải thứ tự chạy của các lời gọi.

- **Dependency graph:** use case giữ tham chiếu repository/access/clock.
- **Control flow:** router → controller → use case → repository.
- **Ownership/lifecycle:** bootstrap tạo/đóng pool, SDK clients và server; use case không gọi `pool.end()`.

Một object có thể được inject vào nhiều consumer nhưng **không nên chia sẻ state mutable của request** nếu nó sống ở scope singleton.

## 10. Định nghĩa port trước khi chọn implementation

~~~typescript
// application/ports/enrollment-repository.ts
import type { Enrollment } from "../../domain/enrollment";

export type LoadedEnrollment = Readonly<{
  entity: Enrollment;
  version: number;
}>;

export type SaveEnrollmentResult =
  | { kind: "saved"; newVersion: number }
  | { kind: "conflict" };

export interface EnrollmentRepository {
  load(id: string): Promise<LoadedEnrollment | null>;
  saveApproved(input: {
    updated: Enrollment;
    expectedVersion: number;
  }): Promise<SaveEnrollmentResult>;
}
~~~

~~~typescript
// application/ports/approver-access.ts
export interface ApproverAccess {
  canApprove(input: {
    actorId: string;
    courseId: string;
  }): Promise<boolean>;
}

export interface Clock {
  nowMs(): number;
}
~~~

- Repository port diễn đạt nhu cầu load/save với optimistic version.
- Access port diễn đạt policy quyền theo actor/course, không biết cấu trúc JWT.
- Clock giúp kết quả thời gian được test deterministic.
- Không xuất hiện `PrismaClient`, `Express.Request`, `EntityManager` hay SDK type.

**Root không cứu được một port thiết kế sai.** Nếu ứng dụng nhận `SqlClient.query(sql)` làm port, use case vẫn bị buộc biết schema/query dù có DI đẹp.

## 11. Domain entity giữ invariant, không biết bootstrap

~~~typescript
// domain/enrollment.ts
export type EnrollmentStatus = "PENDING" | "APPROVED";

export type EnrollmentSnapshot = Readonly<{
  id: string;
  courseId: string;
  studentId: string;
  status: EnrollmentStatus;
  approvedAtMs: number | null;
}>;

export class Enrollment {
  private constructor(
    private readonly state: EnrollmentSnapshot
  ) {
    Object.freeze(this.state);
    Object.freeze(this);
  }

  static restore(raw: unknown): Enrollment {
    if (
      raw === null ||
      typeof raw !== "object" ||
      Array.isArray(raw)
    ) {
      throw new Error("INVALID_ENROLLMENT");
    }

    const data = raw as Record<string, unknown>;
    const validId = (value: unknown, kind: string) =>
      typeof value === "string" &&
      new RegExp("^" + kind + "-[a-z0-9]+(?:-[a-z0-9]+)*$")
        .test(value);

    if (
      !validId(data.id, "enr") ||
      !validId(data.courseId, "course") ||
      !validId(data.studentId, "student")
    ) {
      throw new Error("INVALID_ID");
    }

    if (
      data.status !== "PENDING" &&
      data.status !== "APPROVED"
    ) {
      throw new Error("INVALID_STATUS");
    }

    if (data.status === "PENDING" &&
        data.approvedAtMs !== null) {
      throw new Error("INVALID_PENDING_STATE");
    }

    if (
      data.status === "APPROVED" &&
      (typeof data.approvedAtMs !== "number" ||
       !Number.isSafeInteger(data.approvedAtMs) ||
       data.approvedAtMs < 0)
    ) {
      throw new Error("INVALID_APPROVED_STATE");
    }

    return new Enrollment({
      id: data.id as string,
      courseId: data.courseId as string,
      studentId: data.studentId as string,
      status: data.status,
      approvedAtMs: data.approvedAtMs as number | null
    });
  }

  get id(): string { return this.state.id; }
  get courseId(): string { return this.state.courseId; }
  get status(): EnrollmentStatus { return this.state.status; }

  approveAt(nowMs: number): Enrollment {
    if (this.status !== "PENDING") {
      throw new Error("ALREADY_APPROVED");
    }
    if (!Number.isSafeInteger(nowMs) || nowMs < 0) {
      throw new Error("INVALID_TIME");
    }

    return Enrollment.restore({
      ...this.state,
      status: "APPROVED",
      approvedAtMs: nowMs
    });
  }

  toSnapshot(): EnrollmentSnapshot {
    return { ...this.state };
  }
}
~~~

Entity không có `bootstrap()`, `registerProvider()`, `@Injectable` hoặc `@Entity`. Nó không biết nơi tạo DB connection và không cần biết HTTP server tồn tại.

Regex chỉ kiểm tra định dạng ID minh họa; trong production nên cân nhắc `EnrollmentId`, `CourseId` và `StudentId` value objects riêng để tránh nhầm loại ID. Bài học tập trung vào **quyền phụ thuộc và wiring**, không cố hoàn chỉnh tất cả business rules.

## 12. Application use case nhận dependency qua constructor

~~~typescript
// application/use-cases/approve-enrollment.ts
import type {
  EnrollmentRepository
} from "../ports/enrollment-repository";
import type {
  ApproverAccess, Clock
} from "../ports/approver-access";

export type ApproveCommand = Readonly<{
  actorId: string;
  enrollmentId: string;
}>;

export type ApproveResult =
  | { kind: "approved"; enrollmentId: string; version: number }
  | { kind: "not-found" }
  | { kind: "not-authorized" }
  | { kind: "invalid-transition" }
  | { kind: "conflict" };

export interface ApproveInputPort {
  execute(command: ApproveCommand): Promise<ApproveResult>;
}

export class ApproveEnrollment implements ApproveInputPort {
  constructor(
    private readonly enrollments: EnrollmentRepository,
    private readonly access: ApproverAccess,
    private readonly clock: Clock
  ) {}

  async execute(command: ApproveCommand): Promise<ApproveResult> {
    if (
      !command.actorId.trim() ||
      !command.enrollmentId.trim()
    ) {
      throw new Error("INVALID_COMMAND");
    }

    const loaded = await this.enrollments.load(
      command.enrollmentId
    );
    if (!loaded) return { kind: "not-found" };

    const authorized = await this.access.canApprove({
      actorId: command.actorId,
      courseId: loaded.entity.courseId
    });
    if (!authorized) return { kind: "not-authorized" };

    if (loaded.entity.status !== "PENDING") {
      return { kind: "invalid-transition" };
    }

    const next = loaded.entity.approveAt(this.clock.nowMs());
    const stored = await this.enrollments.saveApproved({
      updated: next,
      expectedVersion: loaded.version
    });

    if (stored.kind === "conflict") return { kind: "conflict" };

    return {
      kind: "approved",
      enrollmentId: next.id,
      version: stored.newVersion
    };
  }
}
~~~

Cần phân biệt:

- Constructor **chỉ khai báo** các dependency cần thiết, không tự tạo chúng.
- Use case kiểm tra quyền và domain invariant; không chọn SQL/ORM/HTTP implementation.
- `ApproveInputPort` là hợp đồng mà REST/CLI/worker có thể dùng.
- Khi port có lỗi hạ tầng, lỗi không được giả làm `not-found` hoặc `not-authorized`.

**Bootstrap không thay đổi nghiệp vụ này khi đổi database.** Nó chỉ nối implementation khác vào cùng `EnrollmentRepository` port. Nếu adapter mới không bảo đảm optimistic version, root wiring vẫn type-check nhưng **semantics sai**; cần contract test ở adapter.

## 13. HTTP adapter: dùng input port mà không biết composition root

~~~typescript
// adapters/http/approve-controller.ts
import type {
  ApproveInputPort,
  ApproveResult
} from "../../application/use-cases/approve-enrollment";

export type ApprovalHttpInput = Readonly<{
  routeEnrollmentId: unknown;
  verifiedActorId: string | null;
}>;

export type HttpReply = Readonly<{
  status: number;
  body: Record<string, unknown>;
}>;

function present(result: ApproveResult): HttpReply {
  switch (result.kind) {
    case "approved":
      return {
        status: 200,
        body: {
          outcome: "approved",
          enrollmentId: result.enrollmentId,
          version: result.version
        }
      };
    case "not-found":
      return { status: 404, body: { code: "NOT_FOUND" } };
    case "not-authorized":
      return { status: 403, body: { code: "FORBIDDEN" } };
    case "invalid-transition":
      return { status: 409, body: { code: "NOT_PENDING" } };
    case "conflict":
      return { status: 409, body: { code: "STALE_VERSION" } };
  }
}

export async function approveHttp(
  input: ApprovalHttpInput,
  useCase: ApproveInputPort
): Promise<HttpReply> {
  if (!input.verifiedActorId) {
    return {
      status: 401,
      body: { code: "UNAUTHENTICATED" }
    };
  }

  if (
    typeof input.routeEnrollmentId !== "string" ||
    !/^enr-[a-z0-9]+(?:-[a-z0-9]+)*$/.test(
      input.routeEnrollmentId
    )
  ) {
    return {
      status: 400,
      body: { code: "INVALID_ENROLLMENT_ID" }
    };
  }

  return present(await useCase.execute({
    actorId: input.verifiedActorId,
    enrollmentId: input.routeEnrollmentId
  }));
}
~~~

HTTP controller biết contract `ApproveInputPort` và mapping API. Nó **không cần** tạo `PostgresEnrollmentRepository` hoặc biết dependency graph.

Ở vòng ngoài hơn, Express binding có thể chuyển framework request sang `ApprovalHttpInput`:

~~~typescript
// adapters/http/create-approval-router.ts
import { Router } from "express";
import type {
  ApproveInputPort
} from "../../application/use-cases/approve-enrollment";
import { approveHttp } from "./approve-controller";

export function createApprovalRouter(
  executor: ApproveInputPort
): Router {
  const router = Router();

  router.post("/:enrollmentId/approve", async (req, res, next) => {
    try {
      // Authentication middleware PHẢI được gọi trước route này.
      const actor =
        res.locals.verifiedActorId;

      const reply = await approveHttp({
        routeEnrollmentId: req.params.enrollmentId,
        verifiedActorId:
          typeof actor === "string" ? actor : null
      }, executor);

      res.status(reply.status).json(reply.body);
    } catch (error) {
      next(error);
    }
  });

  return router;
}
~~~

`res.locals.verifiedActorId` là quy ước minh họa cho **middleware đã xác minh credentials**. Không dùng header `X-User-ID` tự khai làm actor. Authorization nghiệp vụ vẫn nằm trong use case; authentication tùy kênh thuộc inbound adapter.

### Vì sao router nhận port mà không gọi root?

Khi chỉ cần use case, router nhận `ApproveInputPort`. Nó không cần tự truy vấn DI container, không import `bootstrap/buildApplication` và cũng không tự đóng database pool. Root trao cho router một dependency đã sẵn sàng.

## 14. Persistence adapter được phép biết database driver

Repository implementation làm công việc ánh xạ và transaction. Interface SQL dưới đây là chi tiết **nội bộ vùng adapter**, không phải port của application:

~~~typescript
// adapters/postgres/sql-client.ts
export type QueryResult<T> = Readonly<{
  rows: readonly T[];
  rowCount: number;
}>;

export interface SqlConnection {
  query<T>(
    statement: string,
    params: readonly unknown[]
  ): Promise<QueryResult<T>>;
}

export interface SqlDatabase extends SqlConnection {
  transaction<T>(
    work: (tx: SqlConnection) => Promise<T>
  ): Promise<T>;
}
~~~

Ý nghĩa contract `SqlDatabase.transaction`: callback chạy với **cùng connection/transaction**, callback ném lỗi thì rollback, và Promise chỉ resolve sau **commit đã được driver xác nhận**. Một implementation không đáp ứng điều đó dù cùng TypeScript interface vẫn là implementation sai.

### Adapter ánh xạ row thành aggregate

~~~typescript
// adapters/postgres/enrollment-mapper.ts
import { Enrollment } from "../../domain/enrollment";
import type {
  LoadedEnrollment
} from "../../application/ports/enrollment-repository";

export type EnrollmentRow = Readonly<{
  enrollment_id: unknown;
  course_id: unknown;
  student_id: unknown;
  status: unknown;
  approved_at_ms: unknown;
  version: unknown;
}>;

function integerFromDb(value: unknown): number {
  const parsed =
    typeof value === "string" && /^[0-9]+$/.test(value)
      ? Number(value)
      : value;

  if (
    typeof parsed !== "number" ||
    !Number.isSafeInteger(parsed) ||
    parsed < 0
  ) {
    throw new Error("INVALID_DATABASE_NUMBER");
  }
  return parsed;
}

export function rowToLoaded(
  row: EnrollmentRow
): LoadedEnrollment {
  const entity = Enrollment.restore({
    id: row.enrollment_id,
    courseId: row.course_id,
    studentId: row.student_id,
    status: row.status,
    approvedAtMs: row.approved_at_ms === null
      ? null
      : integerFromDb(row.approved_at_ms)
  });

  const version = integerFromDb(row.version);
  if (version < 1) throw new Error("INVALID_VERSION");
  return { entity, version };
}
~~~

PostgreSQL driver có thể trả `BIGINT` dưới dạng chuỗi; mapper kiểm tra số nguyên trước khi chuyển thành domain data. Không biến trạng thái DB không hợp lệ thành `PENDING` mặc định, và không ép raw row bằng `as Enrollment` để lách runtime validation.

### Repository implementation

~~~typescript
// adapters/postgres/postgres-enrollment-repository.ts
import type { Enrollment } from "../../domain/enrollment";
import type {
  EnrollmentRepository,
  LoadedEnrollment,
  SaveEnrollmentResult
} from "../../application/ports/enrollment-repository";
import type { SqlDatabase } from "./sql-client";
import {
  rowToLoaded,
  type EnrollmentRow
} from "./enrollment-mapper";

export class PostgresEnrollmentRepository
  implements EnrollmentRepository {
  constructor(private readonly db: SqlDatabase) {}

  async load(id: string): Promise<LoadedEnrollment | null> {
    const result = await this.db.query<EnrollmentRow>(
      "SELECT enrollment_id, course_id, student_id, " +
      "status, approved_at_ms, version " +
      "FROM enrollments WHERE enrollment_id = $1",
      [id]
    );

    return result.rows[0]
      ? rowToLoaded(result.rows[0])
      : null;
  }

  async saveApproved(input: {
    updated: Enrollment;
    expectedVersion: number;
  }): Promise<SaveEnrollmentResult> {
    const snapshot = input.updated.toSnapshot();

    if (
      snapshot.status !== "APPROVED" ||
      snapshot.approvedAtMs === null
    ) {
      throw new Error("EXPECTED_APPROVED_STATE");
    }

    return this.db.transaction(async tx => {
      const result = await tx.query(
        "UPDATE enrollments " +
        "SET status = 'APPROVED', approved_at_ms = $3, " +
        "version = version + 1 " +
        "WHERE enrollment_id = $1 AND version = $2 " +
        "AND status = 'PENDING'",
        [
          snapshot.id,
          input.expectedVersion,
          snapshot.approvedAtMs
        ]
      );

      if (result.rowCount !== 1) {
        return { kind: "conflict" };
      }

      return {
        kind: "saved",
        newVersion: input.expectedVersion + 1
      };
    });
  }
}
~~~

Chính sách transition đã được domain kiểm tra; adapter thực thi **optimistic concurrency guard** tại database. Nếu application yêu cầu sự kiện `EnrollmentApproved` có độ tin cậy cao, cần mở rộng port/adapter để ghi outbox trong cùng commit. Không đưa `broker.publish` vào entity hoặc controller chỉ vì `saveApproved` trả về.

**Giới hạn của ví dụ:** SQL adapter và `SqlDatabase` là phác họa có nghĩa rõ, chưa cung cấp implementation driver/pool thật; phần này nhằm chỉ ra **quyền phụ thuộc và trách nhiệm**, không phải một project chạy hoàn chỉnh. Driver có thể ném lỗi tại commit; không trả `saved` khi commit thất bại.

## 15. Adapter phân quyền cũng là implementation phía ngoài

Có thể dùng một authorization port mà ứng dụng đã định nghĩa, với adapter DB:

~~~typescript
// adapters/postgres/database-approver-access.ts
import type {
  ApproverAccess
} from "../../application/ports/approver-access";
import type { SqlDatabase } from "./sql-client";

type AccessRow = Readonly<{ allowed: unknown }>;

export class DatabaseApproverAccess implements ApproverAccess {
  constructor(private readonly db: SqlDatabase) {}

  async canApprove(input: {
    actorId: string;
    courseId: string;
  }): Promise<boolean> {
    const found = await this.db.query<AccessRow>(
      "SELECT EXISTS (" +
      "SELECT 1 FROM course_managers " +
      "WHERE manager_id = $1 AND course_id = $2" +
      ") AS allowed",
      [input.actorId, input.courseId]
    );

    if (typeof found.rows[0]?.allowed !== "boolean") {
      throw new Error("INVALID_ACCESS_QUERY_RESULT");
    }
    return found.rows[0].allowed;
  }
}
~~~

SQL và bảng `course_managers` là **giả định minh họa** cho một hệ có quyền quản lý trực tiếp. Production cần xem xét tenant scoping, trạng thái quyền, độ mới dữ liệu và vấn đề không tiết lộ sự tồn tại của Enrollment.

Application không quan tâm implementation này dùng SQL hay authorization SDK. Nhưng root **không được cắm adapter `canApprove() { return true; }` vào production** chỉ để application hoạt động: chọn implementation là lựa chọn vận hành, phải bảo toàn semantics quyền.

## 16. Composition root tạo object graph thực tế

Sau khi có ports/use case/adapters, bootstrap mới quyết định implementation. Giả sử infrastructure có factory tạo `SqlDatabase` từ driver thật.

~~~typescript
// bootstrap/build-application.ts
import { ApproveEnrollment } from
  "../application/use-cases/approve-enrollment";
import type {
  ApproveInputPort
} from "../application/use-cases/approve-enrollment";
import type {
  Clock
} from "../application/ports/approver-access";
import type {
  SqlDatabase
} from "../adapters/postgres/sql-client";
import { PostgresEnrollmentRepository } from
  "../adapters/postgres/postgres-enrollment-repository";
import { DatabaseApproverAccess } from
  "../adapters/postgres/database-approver-access";

export interface AppInfrastructure {
  readonly database: SqlDatabase;
  readonly clock: Clock;
}

export function buildApplication(
  infrastructure: AppInfrastructure
): Readonly<{
  approveEnrollment: ApproveInputPort;
}> {
  const enrollments = new PostgresEnrollmentRepository(
    infrastructure.database
  );

  const approvers = new DatabaseApproverAccess(
    infrastructure.database
  );

  const approveEnrollment = new ApproveEnrollment(
    enrollments,
    approvers,
    infrastructure.clock
  );

  return { approveEnrollment };
}
~~~

Đây là **composition root module** nên nó được phép import cả application lẫn adapter cụ thể. Các class `ApproveEnrollment`/`Enrollment` vẫn độc lập PostgreSQL.

Điều đáng chú ý:

- `buildApplication` **không** gọi HTTP router, vì cùng ứng dụng có thể có CLI/worker entrypoint.
- `buildApplication` **không** gọi `process.env`; config/secret parsing được thực hiện ở một điểm rõ.
- `buildApplication` **không** gửi HTTP request hoặc thực hiện câu SQL nghiệp vụ ngoài các hàm khởi tạo cần thiết.
- Implementation selection chỉ xuất hiện ở root, không rải trong nhiều use cases.

### Vì sao trả về object `{ approveEnrollment }`?

Object root trả các **điểm vào của ứng dụng** cho inbound adapters, chứ không phơi toàn bộ internals như DB pool, repository, auth SDK. Điều này hạn chế controller code truy cập trực tiếp repository hoặc connection chỉ vì “đã có trong container”.

## 17. Runtime configuration cũng thuộc bootstrap

Một entrypoint cần chọn database host, port, connection timeout và secrets từ môi trường. Không kéo `process.env` vào core.

~~~typescript
// bootstrap/runtime-config.ts
export type RuntimeConfig = Readonly<{
  databaseUrl: string;
  httpPort: number;
  allowHttp: boolean;
}>;

export function parseRuntimeConfig(
  raw: Record<string, string | undefined>
): RuntimeConfig {
  const databaseUrl = raw.DATABASE_URL;
  const httpPort = Number(raw.HTTP_PORT ?? "8080");
  const allowHttp = raw.ENABLE_HTTP !== "false";

  if (
    !databaseUrl ||
    !Number.isInteger(httpPort) ||
    httpPort < 1 || httpPort > 65535
  ) {
    throw new Error("INVALID_RUNTIME_CONFIG");
  }

  return {
    databaseUrl,
    httpPort,
    allowHttp
  };
}
~~~

Đây là parser cấu hình **tối giản**. Với production còn phải kiểm định DB URL/TLS, config theo môi trường, secret rotation, giới hạn quyền database account và không log URL có chứa credentials.

### Không nhầm config với business policy

| Loại cấu hình | Ví dụ | Nơi nên thuộc về |
| --- | --- | --- |
| Connection string | `DATABASE_URL` | Bootstrap/infrastructure |
| HTTP port | `HTTP_PORT` | Bootstrap/HTTP runtime |
| Pool max connections | `DB_POOL_MAX` | Infrastructure/bootstrap |
| Provider SDK key | `EMAIL_API_KEY` | Bootstrap/SDK adapter |
| Retry timeout cho client | `SDK_TIMEOUT_MS` | Adapter/bootstrap theo hợp đồng |
| Thời gian đăng ký đóng | `enrollmentClosesAt` | Dữ kiện nghiệp vụ đưa vào domain |
| Có được phê duyệt khi đã APPROVED | Transition policy | Domain/application |
| Có được bỏ qua xác thực | Security policy, không phải cờ debug root tự tạo | Cần thiết kế riêng và kiểm soát |

Nếu logic nghiệp vụ thay đổi chỉ vì một environment variable được root đọc tùy tiện, policy đã bị đẩy ra ngoài. Có thể có **business configuration được quản trị hợp lệ**, nhưng nó phải đi qua contract và validation miền, không bị hòa làm một với cấu hình connection pool.

## 18. Bootstrap HTTP: tạo resource trước, gắn route sau

Một entrypoint minh họa:

~~~typescript
// bootstrap/main-http.ts (sketch, có các factory bên ngoài)
import { parseRuntimeConfig } from "./runtime-config";
import { buildApplication } from "./build-application";
import { createApprovalRouter } from
  "../adapters/http/create-approval-router";

export async function startHttp(
  env: Record<string, string | undefined>
) {
  const config = parseRuntimeConfig(env);

  const database = await createSqlDatabase(config.databaseUrl);
  const clock = { nowMs: () => Date.now() };

  const app = buildApplication({ database, clock });

  const server = createHttpServer({
    routers: [createApprovalRouter(app.approveEnrollment)],
    auth: createAuthenticationMiddleware()
  });

  await server.listen(config.httpPort);

  return {
    async close() {
      await server.stopAccepting();
      await server.drainInFlight();
      await database.close();
    }
  };
}
~~~

Các hàm `createSqlDatabase`, `createHttpServer`, `createAuthenticationMiddleware` và `database.close` được viết ở đây như **khả năng cần có của infrastructure runtime**, không phải thư viện hoặc tên API được cung cấp sẵn. Implementation thật sẽ import các factory/driver phù hợp trong bootstrap.

Dù là pseudocode, nó cho thấy thứ tự có nghĩa:

1. Parse config và xác minh các precondition có thể kiểm sớm.
2. Tạo tài nguyên ngoài như pool, auth client, telemetry.
3. Build application core với các ports đã có implementation.
4. Build HTTP server và bảo đảm **authentication middleware** chạy trước route cần actor.
5. Bắt đầu nhận traffic **sau** khi những dependency bắt buộc đã sẵn sàng.
6. Khi tắt, ngừng nhận traffic, hoàn tất/timeout request đang chạy, rồi đóng pool.

### Nguy cơ lỗi giữa quá trình khởi động

Nếu database đã mở nhưng HTTP server khởi động thất bại, phải **đóng database pool**. Một entrypoint production nên dùng try/finally hoặc resource cleanup stack để không rò connection/SDK client trong trường hợp partial startup.

## 19. “Tạo một lần” không đồng nghĩa mọi dependency là singleton

Root cần chọn **lifetime** của dependency, không chỉ tạo constructor:

| Dependency | Lifetime thường phù hợp | Vì sao |
| --- | --- | --- |
| Database connection **pool** | Process singleton | Quản lý/tái sử dụng connection |
| ORM client/pool manager | Process singleton tùy thư viện | Pooling và lifecycle |
| Stateless use case | Process singleton có thể phù hợp | Không lưu mutable per-request state |
| Stateless controller handler | Thường singleton/factory | Nhận request data mỗi lần |
| Clock adapter | Singleton | Không có user state |
| Metrics/tracer exporter | Process singleton | Lắp/đóng cùng process |
| Request identity context | Per-request | Không chia sẻ actor giữa requests |
| DB transaction connection | Per-operation/transaction | Không dùng chung giữa concurrent requests |
| Unit of Work transaction object | Per-operation | Giữ boundary commit/rollback |
| Payload / command / result | Per-call immutable | Không giữ state ngoài phạm vi |
| External SDK client | Thường singleton/pool tùy SDK | Tái sử dụng connection; tuân thủ thread safety |

Đừng tự chọn singleton chỉ vì DI container mặc định như vậy. Các type lưu request-local state, transaction state hoặc mutable user data phải có scope thích hợp.

### Một lỗi rò dữ liệu

~~~typescript
// Anti-pattern: use case singleton giữ actor trong field.
class UnsafeApprovalService {
  private currentActorId = "";

  setActor(id: string) {
    this.currentActorId = id;
  }

  async approve(enrollmentId: string) {
    // Hai request song song có thể ghi đè currentActorId.
    return this.executeWithActor(
      this.currentActorId, enrollmentId
    );
  }
}
~~~

Đúng hơn là truyền actor vào **command bất biến** mỗi lần gọi. Composition root không tự bảo vệ concurrency khi object giữ state mutable sai scope.

## 20. Per-request scope và transaction scope không giống nhau

Một HTTP request có thể thực hiện nhiều database transactions (ví dụ một query rồi một command được xác nhận riêng), trong khi một background job có thể không có HTTP request nhưng vẫn cần transaction.

Vì vậy:

- **Request scope** mang actor, correlation ID và dữ kiện của request.
- **Transaction scope** mang connection/transaction context, commit/rollback và optimistic concurrency.
- **Process scope** chứa pool, server và SDK clients dài hạn.

Không lấy transaction connection của request A và lưu trong singleton để request B tái sử dụng. Không mặc định `@Transactional` trên HTTP handler là lựa chọn tốt cho toàn bộ thời gian request khi handler còn gọi network APIs khác.

### Đồ thị runtime có scope

~~~mermaid
flowchart TB
    POOL["SQL Pool<br/>process scope"] --> TXA["Transaction A<br/>operation scope"]
    POOL --> TXB["Transaction B<br/>operation scope"]
    UA["ApproveEnrollment<br/>stateless singleton"] --> TXA
    UA --> TXB
    REQA["Command A + actor A"] --> UA
    REQB["Command B + actor B"] --> UA
~~~

Sơ đồ mô tả các dependency khi operation diễn ra, không phải use case giữ reference cố định tới hai transaction. Transaction thường được adapter tạo theo mỗi lời gọi; application chỉ thấy port đã inject.

## 21. Transaction boundary là một quyết định riêng với cấu hình container

Có thể làm transaction theo hai kiểu:

**A. Gateway/repository sở hữu atomicity:** như `PostgresEnrollmentRepository.saveApproved` mở transaction và commit; root chỉ cấp connection pool. Hợp đồng port phải nói rõ `saved` chỉ được trả sau commit.

**B. Transactional decorator hoặc Unit of Work:** nếu use case phối hợp nhiều repository cần **một commit chung**, root lắp decorator/transaction runner ở vùng ngoài.

~~~typescript
// application/ports/transaction-runner.ts
export interface TransactionRunner {
  run<T>(action: () => Promise<T>): Promise<T>;
}
~~~

Implementation ở infrastructure phải làm các outbound repositories trong callback dùng **cùng transaction context**, không phải chỉ gọi callback rồi commit trên một connection không liên quan.

### Decorator giữ framework annotation ngoài application

~~~java
// adapters/bootstrap/TransactionalApproveEnrollment.java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public final class TransactionalApproveEnrollment {
    private final ApproveEnrollment useCase;

    public TransactionalApproveEnrollment(ApproveEnrollment useCase) {
        this.useCase = useCase;
    }

    @Transactional
    public ApproveResult execute(ApproveCommand command) {
        return useCase.execute(command);
    }
}
~~~

Đoạn Java là **biến thể thiết kế tương đương** bằng Java/Spring, không phải file có thể import trực tiếp TypeScript classes ở ví dụ chính. Các kiểu Java `ApproveEnrollment`/`ApproveCommand`/`ApproveResult` cần được định nghĩa tương ứng.

Trong Spring proxy mode, self-invocation (`this.method()`) có thể bỏ qua transaction interceptor. `REQUIRES_NEW` có thể commit độc lập và phá một atomic set cần rollback chung. **Wiring đúng phải được kiểm chứng bằng integration tests**, không chỉ nhìn thấy annotation.

**Không dùng transaction runner chỉ để có thêm lớp trừu tượng.** Nếu gateway đã sở hữu một atomic operation rõ, chỉ cần root nối gateway vào use case; thêm decorator bao mọi request có thể kéo dài khóa không cần thiết.

## 22. Khi nào root nên lắp decorator cho cross-cutting concerns?

Một root có thể thêm logging/tracing/metrics hoặc caching qua decorator mà không sửa `ApproveEnrollment`.

~~~typescript
// adapters/observability/observed-approver.ts
import type {
  ApproveInputPort,
  ApproveCommand,
  ApproveResult
} from "../../application/use-cases/approve-enrollment";

export interface MetricsPort {
  observe(input: {
    operation: string;
    outcome: string;
    durationMs: number;
  }): void;
}

export class ObservedApprover implements ApproveInputPort {
  constructor(
    private readonly inner: ApproveInputPort,
    private readonly metrics: MetricsPort,
    private readonly nowMs: () => number
  ) {}

  async execute(command: ApproveCommand): Promise<ApproveResult> {
    const started = this.nowMs();

    try {
      const result = await this.inner.execute(command);
      this.metrics.observe({
        operation: "ApproveEnrollment",
        outcome: result.kind,
        durationMs: this.nowMs() - started
      });
      return result;
    } catch (error) {
      this.metrics.observe({
        operation: "ApproveEnrollment",
        outcome: "technical-error",
        durationMs: this.nowMs() - started
      });
      throw error;
    }
  }
}
~~~

Root thêm decorator:

~~~typescript
const coreUseCase = new ApproveEnrollment(repo, access, clock);
const observed = new ObservedApprover(
  coreUseCase,
  metrics,
  () => monotonicNowMs()
);
return { approveEnrollment: observed };
~~~

Đoạn gọi là **phác họa wiring**; `metrics`, `repo`, `access`, `clock` và `monotonicNowMs` cần được khởi tạo ở bootstrap. Timer đo duration nên dùng **monotonic clock** nếu platform hỗ trợ, không phụ thuộc wall-clock có thể nhảy.

**Decorator order quan trọng**: transaction → telemetry, retry → transaction, authorization → tracing hoặc cache → use case không phải các phép hoán đổi vô hại. Chẳng hạn retry nằm **bên trong** một transaction đã rollback-only có thể sai; retry thường phải bao một **transaction attempt mới**. Root quyết thứ tự lắp theo một contract rõ và kiểm thử lỗi.

Observability decorator không nên ghi bearer token, email người học hoặc secrets; log/tracing cũng có chính sách bảo mật riêng.

## 23. Framework DI module là một cách viết composition root

Một số framework như Spring hay NestJS cung cấp DI container và module provider registration. Khi đó root có thể được biểu diễn bằng **provider definitions** thay vì dùng `new` thủ công.

- Provider configuration ở ngoài nói container tạo `ApproveEnrollment` bằng repository/access/clock nào.
- Application class ở trong **chỉ khai báo constructor arguments**.
- Runtime container quản lý dependency graph, scope và lifecycle.

### Ví dụ Spring Java

~~~java
// bootstrap/ApprovalComposition.java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ApprovalComposition {
    @Bean
    public ApproveEnrollment approveEnrollment(
        EnrollmentRepository repository,
        ApproverAccess access,
        Clock clock
    ) {
        return new ApproveEnrollment(repository, access, clock);
    }

    @Bean
    public EnrollmentRepository enrollmentRepository(
        DataSource source
    ) {
        return new JdbcEnrollmentRepository(source);
    }

    @Bean
    public Clock clock() {
        return System::currentTimeMillis;
    }
}
~~~

Đây là **biến thể Java/Spring minh họa**, không chạy chung TypeScript code của các mục trước. Các type như `ApproveEnrollment`, `EnrollmentRepository` và `JdbcEnrollmentRepository` cần được định nghĩa ở một dự án Java tương ứng.

**Điểm chính:** annotation `@Configuration`/`@Bean` thuộc bootstrap. Domain và use case có thể hoàn toàn không biết Spring.

### TypeScript interfaces và DI runtime tokens

Interface TypeScript bị xóa khi biên dịch, nên container cần token runtime để giải quyết dependency:

~~~typescript
// bootstrap/approval-tokens.ts
export const ENROLLMENT_REPOSITORY =
  Symbol("EnrollmentRepository");
export const APPROVER_ACCESS =
  Symbol("ApproverAccess");
export const APPROVE_INPUT_PORT =
  Symbol("ApproveInputPort");
~~~

Token chỉ thuộc wiring/bootstrap. Không để `ApproveEnrollment.execute` gọi `moduleRef.get(APPROVE_INPUT_PORT)` hoặc import DI container. Với NestJS, provider definitions có thể lắp class thuần qua `useFactory` và `inject`; cách cấu hình cụ thể phụ thuộc phiên bản/framework setup.

### Module của framework chưa chắc là ranh giới domain

Một framework module chỉ là đơn vị đăng ký providers/handlers. `ApprovalModule` có thể là một **composition slice**, nhưng root của process vẫn quyết định nó được nạp, dùng adapter nào, scope nào và route nào được mở.

## 24. Circular dependencies: sửa thiết kế thay vì lách container

Một graph sai:

~~~text
ApproveEnrollment -> EnrollmentRepository
EnrollmentRepository -> ApprovalServiceConcrete
ApprovalServiceConcrete -> ApproveEnrollment
~~~

Khi bootstrap, DI container có thể báo vòng phụ thuộc. Lạm dụng forward reference hoặc lazy lookup chỉ hoãn lỗi, không giải quyết lý do:

1. Repository có thực sự cần gọi **ngược** use case không? Thông thường repository chỉ hiện thực persistence contract.
2. Nếu adapter đang cần một policy, có thể đưa policy thuần vào domain/service thích hợp thay vì import use case không?
3. Nếu hai use case phụ thuộc vòng, nên đưa orchestration sang use case riêng hoặc tách trách nhiệm?
4. Nếu factory phải tạo object có tham chiếu lẫn nhau thật sự, đã xác định lifecycle và trạng thái init an toàn chưa?

**Một composition root tốt làm graph minh bạch.** Nó không lấy lý do framework “khởi tạo được” làm bằng chứng các dependency đúng chiều.

## 25. Nhiều entrypoints: một core, nhiều composition roots

Một nền tảng học tập có thể có HTTP API, CLI quản trị và message consumer. Chúng **chia sẻ application code** khi cùng nghiệp vụ, nhưng mỗi executable có runtime/lifecycle/trust boundary riêng.

~~~mermaid
flowchart TB
    CORE["Shared Packages<br/>Domain + Application"]
    APIROOT["API Bootstrap"] --> CORE
    CLIROOT["CLI Bootstrap"] --> CORE
    WROOT["Worker Bootstrap"] --> CORE
    APIROOT --> HTTP["HTTP Router + JWT Verification"]
    CLIROOT --> CLI["CLI Parser + Verified Login"]
    WROOT --> BROKER["Message Consumer + Producer Verification"]
    APIROOT --> POOLA["DB Pool A"]
    CLIROOT --> POOLB["DB Pool B"]
    WROOT --> POOLC["DB Pool C"]
~~~

~~~text
apps/api/main.ts
  -> create API pool/auth middleware
  -> buildApplication
  -> register approvalRouter
  -> listen and drain

apps/admin-cli/main.ts
  -> parse CLI flags and verified credential
  -> create CLI pool
  -> buildApplication
  -> execute command; close all resources

apps/worker/main.ts
  -> create worker pool + message verifier
  -> buildApplication
  -> process delivery; commit offset/ACK; drain
~~~

**Không có một object singleton trong RAM được chia sẻ giữa ba process.** Chúng tái sử dụng interfaces/classes, không tái sử dụng instance vật lý.

### Trust boundary khác nhau

HTTP lấy actor từ JWT/session đã verify. CLI lấy actor từ phiên đăng nhập đáng tin. Worker phải verify producer/actor binding trước khi gọi input port. Không giả `actorId` trong bootstrap để “đi qua” kiểm tra quyền.

Một job tự động phê duyệt theo chính sách khác có thể cần **use case riêng**, không phải `skipAuthorization=true` trong root.

## 26. Process scope, request scope và transaction scope

Root cần biết những lifetime nào phù hợp:

| Thành phần | Lifetime thường hợp lý | Lưu ý |
| --- | --- | --- |
| Database pool | Process singleton | Tạo một lần, đóng khi process dừng |
| ORM client/SDK client | Process singleton nếu client hỗ trợ | Pooling, credentials, concurrency safety |
| Use case không giữ mutable request state | Process singleton có thể phù hợp | Actor được truyền qua command |
| HTTP controller stateless | Process singleton/factory | Dữ liệu request nhận tại lần gọi |
| Request identity/correlation ID | Per-request | Không giữ trong singleton mutable |
| Transaction connection | Per-operation | Không dùng chung cho hai requests |
| Unit of Work transaction object | Per-transaction | Commit/rollback theo đúng scope |
| Command/result | Per-call immutable | Không chia sẻ user data |
| Clock/metrics | Thường singleton | Metrics shutdown/flush ở root |

### Lỗi thường gặp

~~~typescript
// Sai: singleton use case giữ actor của request hiện tại.
class UnsafeApprovalService {
  private currentActorId = "";

  setActor(actorId: string) {
    this.currentActorId = actorId;
  }

  async approve(enrollmentId: string) {
    return this.execute(
      this.currentActorId, enrollmentId
    );
  }
}
~~~

Hai requests đồng thời có thể ghi đè `currentActorId` và khiến hành động chạy dưới actor sai. Giải pháp là **truyền actor trong một command** ở mỗi lần gọi, giữ use case stateless.

**Request scope không đồng nghĩa transaction scope.** Một request có thể dùng nhiều transaction; một worker không có HTTP request vẫn cần transaction. Đừng inject transaction connection sống lâu vào singleton rồi dùng xuyên nhiều lời gọi.

## 27. Root sở hữu lifecycle và phải dọn dẹp partial startup

Nếu pool mở thành công nhưng HTTP port bind lỗi, root phải đóng pool. Nếu broker client tạo xong nhưng validate TLS thất bại, client phải được đóng. Điều này thuộc **resource ownership ở bootstrap**, không phải nghiệp vụ.

Một cleanup stack đơn giản:

~~~typescript
// bootstrap/cleanup-stack.ts
export class CleanupStack {
  private readonly closers: Array<() => Promise<void>> = [];

  add(close: () => Promise<void>) {
    this.closers.push(close);
  }

  async close(): Promise<void> {
    const failures: unknown[] = [];

    for (const close of [...this.closers].reverse()) {
      try {
        await close();
      } catch (error) {
        failures.push(error);
      }
    }

    if (failures.length > 0) {
      throw new AggregateError(
        failures,
        "RESOURCE_CLEANUP_FAILED"
      );
    }
  }
}
~~~

Trong bootstrap có thể:

~~~typescript
// Pseudocode bên trong hàm async startHttp(config).
const cleanup = new CleanupStack();

try {
  const database = await openDatabase(config);
  cleanup.add(() => database.close());

  const identity = await openIdentityClient(config);
  cleanup.add(() => identity.close());

  const app = buildApplication({
    database,
    clock: { nowMs: () => Date.now() }
  });

  const server = createServer(app, identity);
  cleanup.add(() => server.stopAndDrain());

  await server.listen(config.httpPort);

  return { close: () => cleanup.close() };
} catch (startupError) {
  try {
    await cleanup.close();
  } catch (cleanupError) {
    // Log cleanupError ở bootstrap observability,
    // không che mất startupError ban đầu.
  }
  throw startupError;
}
~~~

Các factory, `config` và server lifecycle là **minh họa**, không phải API có sẵn. Implementation production còn cần idempotent close, giới hạn thời gian drain, xử lý signals và tránh đóng resource sớm khi còn in-flight work.

**Cleanup resource không phải rollback nghiệp vụ.** Đóng pool sau startup failure không có nghĩa hoàn tác một business transaction đã commit trước đó.

## 28. Graceful shutdown: ngừng nhận việc trước khi đóng dependency

Khi process nhận `SIGTERM` hoặc lệnh dừng, root nên điều phối thứ tự:

1. Ngừng nhận traffic mới / pause broker consumption / dừng scheduler.
2. Cho những request/message đang xử lý hoàn tất trong một grace period.
3. Đảm bảo message được ACK/commit offset **theo kết quả đã durable**, không ACK vô điều kiện để shutdown nhanh.
4. Flush telemetry khi phù hợp.
5. Đóng broker/SDK clients, rồi đóng DB pool sau khi không còn callback cần nó.
6. Báo exit status phù hợp.

### Ví dụ shutdown sai thứ tự

~~~text
T0: Worker đang ghi Enrollment qua repository.
T1: SIGTERM.
T2: Bootstrap lập tức đóng SQL pool.
T3: Use case lỗi giữa transaction.
T4: Worker vẫn ACK message và thoát.
~~~

Hệ thống có thể mất việc. Root phải **drain trước, close sau**, nhưng semantics ACK/retry thuộc inbound consumer adapter. Một root tốt không lấn vào domain bằng câu `if (isShuttingDown) return approved`.

### Giới hạn của graceful shutdown

Process có thể bị kill, máy mất nguồn hoặc container hết grace period. Vì vậy business workflow vẫn phải có **transaction, idempotency và recovery**; không dựa vào giả định mọi lần dừng đều chạy finally hoàn hảo.

## 29. Readiness, liveness và trạng thái khởi động

Root biết lúc nào process đã sẵn sàng, nhưng phải tách:

- **Liveness:** process còn phản hồi, không bị treo hoàn toàn.
- **Readiness:** process đủ điều kiện nhận công việc nghiệp vụ mới.
- **Dependency health:** DB/broker/auth provider có đạt điều kiện vận hành tối thiểu?

| Trạng thái | Ý nghĩa | Hành vi |
| --- | --- | --- |
| `STARTING` | Config, pool, adapters đang khởi tạo | Chưa nhận request nghiệp vụ |
| `READY` | Dependency bắt buộc sẵn sàng theo chính sách | Nhận request/consume |
| `DEGRADED` | Một dependency không thiết yếu lỗi | Cấp dịch vụ một phần nếu hợp đồng cho phép |
| `DRAINING` | Không nhận việc mới, hoàn tất in-flight | Giữ tài nguyên cho công việc đang chạy |
| `STOPPED` | Tài nguyên đã đóng | Không phục vụ |

Một truy vấn `SELECT 1` thành công không chứng minh transaction version-check/outbox sẽ đúng. Readiness hỗ trợ vận hành; **integration tests và domain rules** bảo vệ hậu điều kiện.

### Không chạy migration trong mỗi use case

Database migration nên là một deployment job hoặc startup bước có coordination rõ. Nếu mọi replica tự chạy DDL cùng lúc, có nguy cơ contention/partial deployment. `ApproveEnrollment` không được gọi `runSchemaMigrations` trong `execute`.

Nếu dùng zero-downtime migration, root có thể kiểm schema compatibility lúc start, nhưng core chỉ biết những **dữ kiện hợp lệ theo domain**, không biết tên migration file.

## 30. Cấu hình chọn implementation nhưng không được lách business policy

Root đọc env/secret/config để quyết định:

- Database URL, connection pool max, TLS.
- Endpoint và credentials của broker/identity provider.
- Timeout, circuit breaker và retry budgets.
- Observability exporters.
- HTTP port và deployment role.

~~~typescript
// bootstrap/runtime-config.ts (phác họa)
export type PersistenceKind =
  | "postgres"
  | "in-memory-demo";

export type RuntimeConfig = Readonly<{
  persistence: PersistenceKind;
  databaseUrl: string | null;
  httpPort: number;
}>;

export function parseConfig(
  env: Record<string, string | undefined>
): RuntimeConfig {
  const persistence = env.PERSISTENCE ?? "postgres";

  if (
    persistence !== "postgres" &&
    persistence !== "in-memory-demo"
  ) {
    throw new Error("UNKNOWN_PERSISTENCE_DRIVER");
  }

  const port = Number(env.HTTP_PORT ?? "8080");
  if (
    !Number.isInteger(port) ||
    port < 1 ||
    port > 65535
  ) {
    throw new Error("INVALID_HTTP_PORT");
  }

  const url = env.DATABASE_URL ?? null;
  if (persistence === "postgres" && !url) {
    throw new Error("DATABASE_URL_REQUIRED");
  }

  return {
    persistence,
    databaseUrl: url,
    httpPort: port
  };
}
~~~

Trong production cần **chặn không dùng `in-memory-demo`** nếu nó không đảm bảo durability/concurrency; `PERSISTENCE` không được tự động cho phép bypass authorization. Code kiểm tra production environment, secret management, URL/TLS validation còn phải được bổ sung.

### Cấu hình kỹ thuật khác chính sách nghiệp vụ

Một config `DB_POOL_MAX=20` là vận hành; một quy tắc “người học chỉ đăng ký được trước 18:00” là nghiệp vụ. Nếu có business-config động, hãy đưa nó qua port/value object và domain validation, không để root tự thay `DeadlinePolicy` bằng một nhánh `if` không có test.

### Secrets là concern của root/adapter

Không log `DATABASE_URL` có chứa password, không truyền API key vào `ApproveResult`, không tạo SDK client bằng secret trong domain. Root có thể nhận secret từ vault rồi đưa **vào adapter constructor**. Rotate token/credential có thể yêu cầu lifecycle riêng, vẫn không làm đổi hành vi domain.

## 31. Khi root chọn sai adapter thì ứng dụng vẫn có thể biên dịch

Root được quyền nối implementation, nhưng **type compatibility không đảm bảo semantic compatibility**.

Ví dụ `InMemoryEnrollmentRepository` có `saveApproved` trả `saved` luôn dù version đã cũ. Nó có thể `implements EnrollmentRepository` và TypeScript biên dịch bình thường, nhưng vi phạm quy tắc:

> Ghi phải có version guard; từ snapshot cũ không được ghi đè bản mới.

Tương tự:

- Một authorization adapter trả `true` cho mọi actor phá quyền.
- Một database adapter `saveApproved` trả `saved` trước commit phá kết quả.
- Một notification provider trả `accepted` khi chỉ parse JSON thành công, chưa thực sự nhận việc.
- Một fake shared map trong process không bảo vệ concurrency xuyên nhiều replicas.

**Kiểm chứng semantics bằng contract/integration tests**, không chỉ kiểm constructor wiring.

### Một bảng quyết định khi đổi adapter

| Khả năng | Cần giữ hay có thể thay? |
| --- | --- |
| Kiểu connection pool | Có thể thay ở infrastructure |
| ORM query API | Có thể thay trong adapter |
| Optimistic version predicate | Phải giữ nếu port hứa chống stale write |
| Business authorization | Phải giữ |
| Transaction rollback cùng outbox | Phải giữ nếu thuộc contract |
| Timeout/backoff strategy | Có thể tối ưu nhưng không được phá deadline và idempotency |
| HTTP router framework | Có thể thay, API contract cần test |
| Broker delivery semantics | Cần phân tích, không giả luôn giống nhau |
| In-memory local demo | Chỉ dùng khi yêu cầu durability/concurrency được nới rõ |

Root chỉ **chọn adapter thực hiện hợp đồng**, không được âm thầm định nghĩa lại hợp đồng.

## 32. Test wiring của composition root

Một mục tiêu kiểm thử riêng: `buildApplication` đã lắp đúng repository, access adapter và Clock, thay vì chọn nhầm implementation hoặc cấu hình sai scope.

Dùng fake `SqlDatabase` ở **adapter boundary**, nhưng gọi chính `buildApplication` để kiểm object graph. Đây là test wiring, không phải test DB transaction thật.

~~~typescript
// tests/bootstrap/build-application.test.ts
import { strict as assert } from "node:assert";
import { buildApplication } from
  "../../bootstrap/build-application";
import { approveHttp } from
  "../../adapters/http/approve-controller";
import type {
  SqlDatabase,
  QueryResult,
  SqlConnection
} from "../../adapters/postgres/sql-client";

const calls: string[] = [];

function reply<T>(rows: readonly unknown[], rowCount = rows.length):
  QueryResult<T> {
  return {
    rows: rows as readonly T[],
    rowCount
  };
}

const fakeDb: SqlDatabase = {
  async query<T>(statement, params) {
    if (statement.includes("FROM enrollments")) {
      calls.push("load:" + params[0]);
      return reply<T>([{
        enrollment_id: "enr-42",
        course_id: "course-9",
        student_id: "student-7",
        status: "PENDING",
        approved_at_ms: null,
        version: "4"
      }]);
    }

    if (statement.includes("course_managers")) {
      calls.push("authorize");
      return reply<T>([{ allowed: true }]);
    }

    throw new Error("UNEXPECTED_SELECT");
  },

  async transaction<T>(
    work: (tx: SqlConnection) => Promise<T>
  ): Promise<T> {
    calls.push("begin");

    const tx: SqlConnection = {
      async query<U>(statement) {
        if (statement.startsWith("UPDATE enrollments")) {
          calls.push("update");
          return reply<U>([], 1);
        }

        throw new Error("UNEXPECTED_TX_QUERY");
      }
    };

    const outcome = await work(tx);
    calls.push("commit");
    return outcome;
  }
};

const app = buildApplication({
  database: fakeDb,
  clock: { nowMs: () => 2000 }
});

const http = await approveHttp({
  verifiedActorId: "manager-1",
  routeEnrollmentId: "enr-42"
}, app.approveEnrollment);

assert.equal(http.status, 200);
assert.deepEqual(http.body, {
  outcome: "approved",
  enrollmentId: "enr-42",
  version: 5
});

assert.deepEqual(calls, [
  "load:enr-42",
  "authorize",
  "begin",
  "update",
  "commit"
]);
~~~

**Test này xác nhận dependency được lắp đúng** và mapping cơ bản hoạt động. Fake không có transaction thật, không chứng minh rollback, version guard hoặc khả năng chịu tải. Test database adapter và startup thật là các lớp kiểm tra khác.

### Vì sao test cả root và use case?

Unit test use case inject fake ports **không kiểm được** root đã inject nhầm adapter. Integration test full server có thể tìm ra bug nhưng chậm và khó cô lập. Một wiring test trung gian rất phù hợp cho lỗi “config provider sai”, “route nhận nhầm use case”, hoặc “auth adapter không được lắp”.

## 33. Test scope/lifecycle của bootstrap

Root cần được kiểm tra bằng những kịch bản có ý nghĩa vận hành:

| Test | Điều cần quan sát |
| --- | --- |
| Config thiếu secret cần thiết | Fail fast, chưa nhận traffic |
| DB pool tạo xong nhưng HTTP listen fail | Pool được close |
| HTTP start thành công | Router dùng đúng use case/actor middleware |
| Hai requests đồng thời | Actor request A không rò sang B |
| SIGTERM khi request đang chạy | Stop accepting, drain rồi close DB |
| Worker shutdown khi đang xử lý message | ACK/NACK đúng delivery policy |
| SDK init lỗi sau khi tạo pool | Resources đã tạo được cleanup |
| Repeated shutdown | Không double-close gây crash |
| Readiness trước khi init xong | Không báo READY |
| Root demo config ở production | Không dùng adapter thiếu durability |
| Transaction-scoped repository | Không bị cache transaction connection trong singleton |
| Telemetry exporter shutdown | Flush với timeout, không chặn shutdown vô hạn |

Có thể dùng fake server/pool với **counters và barrier**, chẳng hạn `close()` ghi vào một mảng operation names, để chứng minh thứ tự:

~~~typescript
// Pseudocode assertion trong test bootstrap:
assert.deepEqual(operations, [
  "stop-accepting",
  "wait-in-flight",
  "close-identity-client",
  "close-db-pool"
]);
~~~

Sơ đồ cụ thể phụ thuộc root implementation; test không cần gọi cloud account thật chỉ để xác minh thứ tự cleanup. Nhưng ít nhất một integration test nên khởi động **framework runtime thực** và kiểm một route/health endpoint.

## 34. Contract/integration tests để bảo vệ quyền thay adapter

Một root mới có thể chọn `OrmEnrollmentRepository` thay `PostgresEnrollmentRepository`. Quyền chọn đó chỉ an toàn nếu hai implementation giữ cùng contract.

### Test repository contract

~~~text
[ ] load(id không có) -> null.
[ ] load(id có) -> domain entity hợp lệ + version.
[ ] saveApproved khi version khớp -> saved, version tăng.
[ ] saveApproved khi version stale -> conflict, không đổi data.
[ ] Concurrent updates cùng version -> chỉ một commit.
[ ] DB timeout -> technical failure, không phải not-found.
[ ] Commit fail -> không trả saved.
[ ] Row sai enum/timestamp -> adapter báo data corruption.
[ ] Nếu yêu cầu outbox, state + outbox commit cùng nhau.
~~~

### Test inbound adapter contract

~~~text
[ ] Không xác thực -> 401, không gọi use case.
[ ] ID/command sai -> 400, không gọi use case.
[ ] Actor hợp lệ -> đúng command vào use case.
[ ] not-authorized -> 403; conflict -> 409.
[ ] Driver timeout -> global error handler, không lộ DB error details.
~~~

### Test startup integration

Cần ít nhất một test được khởi tạo qua **root thực**, dùng test database đã cô lập và framework router thật để xác minh:

- Middleware authentication được gắn **trước** approval route.
- Repository adapter được nối đúng datasource/schema.
- Health/readiness chỉ báo thành công sau dependency initialization.
- Khi shutdown, tất cả connection/resources được đóng.

Không dùng production DB hoặc service account thật làm môi trường cho tests có thể xóa/rollback dữ liệu.

## 35. Architecture tests: bảo vệ ranh giới bootstrap

Một test import graph có thể đặt quy tắc:

~~~text
domain/**
  MAY import domain/**
  MUST NOT import application/**
  MUST NOT import adapters/**, infrastructure/**, bootstrap/**
  MUST NOT import framework/ORM/SDK packages

application/**
  MAY import domain/** and application/**
  MUST NOT import adapters/**, infrastructure/**, bootstrap/**
  MUST NOT import concrete framework/driver/SDK types

adapters/**
  MAY import application/**, domain/** as needed
  MAY import technology-specific libraries
  MUST NOT import bootstrap/** to resolve dependencies

bootstrap/**
  MAY import application/**, domain/**, adapters/**, infrastructure/**
  OWNS instance selection, config, lifecycle
~~~

**Quy tắc “adapter không import bootstrap” rất quan trọng.** Nếu repository gọi `bootstrap.getDatabaseConnection()`, construction direction trở thành vòng phụ thuộc, adapter không còn độc lập để dùng trong test/entrypoint khác. Hãy **inject driver/pool** vào adapter constructor.

Đây là quy ước của ví dụ, có thể điều chỉnh khi codebase chia các package build riêng. Có thể dùng ESLint import restrictions, dependency graph testing hoặc architecture test framework, nhưng không phải mọi import có tên “index” đều được kiểm chính xác bằng một regex.

### Cấu trúc đúng chưa đủ

Một root có imports đúng nhưng cắm `AllowAllApproverAccess` vào production vẫn sai. Một repository tôn trọng imports nhưng không có version predicate vẫn sai. Vì vậy luôn kiểm cả:

- **Structure:** chiều phụ thuộc.
- **Semantics:** hợp đồng nghiệp vụ.
- **Runtime:** lifecycle, scope, transaction, resilience.

## 36. Anti-pattern: root có mặt nhưng nhiệm vụ bị đặt sai chỗ

| Anti-pattern | Vì sao sai hoặc nguy hiểm? | Hướng điều chỉnh |
| --- | --- | --- |
| Use case tạo `PostgresClient` bên trong constructor | Chính sách phụ thuộc driver và config | Root tạo adapter, inject port |
| Controller mở connection pool mỗi request | Pool churn, leak tài nguyên, khó đóng | Pool process-level do bootstrap sở hữu |
| Domain import `bootstrap/container` | Dependency Rule đảo, test cần global state | Constructor injection, domain thuần |
| Adapter gọi `Bootstrap.getRepository()` | Adapter phụ thuộc root, graph dễ vòng | Inject pool/SDK vào adapter constructor |
| Root chứa `if (premium) approveAnyway` | Business policy chui ra vòng ngoài | Đưa rule về domain/application |
| Root tạo `AllowAllAccess` cho production | Bypass quyền mặc dù type-check | Adapter quyền thật và security tests |
| Đặt `@Transactional` trực tiếp trong domain | Domain phụ thuộc Spring lifecycle | Decorator/gateway ngoài với transaction thật |
| Một transaction object sống chung mọi requests | Rò transaction/actor, race condition | Per-operation transaction scope |
| Singleton lưu `currentActorId` | Cross-request data leak | Actor là dữ liệu của command |
| Root gọi `process.exit()` giữa transaction | Mất cơ hội commit/rollback/drain | Shutdown phối hợp stop/drain/close |
| Root khởi động HTTP trước khi validate config | Nhận traffic với dependency chưa sẵn sàng | Fail fast, readiness đúng |
| Dependency được tạo nhưng không được cleanup khi startup fail | Connection/SDK leak | Cleanup stack/try-finally |
| DI module tự tạo business event khi khởi động | Event không gắn domain transition | Domain event từ use case/outbox |
| Root truyền raw SDK response vào use case | Provider semantics rò vào core | Adapter mapping + application result |
| App core đọc `process.env.NODE_ENV` để chọn repository | Vòng trong biết deployment | Implementation selection ở root |
| Dùng một root HTTP khởi chạy cả worker/CLI | Lifecycle và trust boundary dính nhau | Root riêng theo executable |
| Bắt mọi exception ở bootstrap thành `success` | Che lỗi commit/khởi động | Error taxonomy, exit/health đúng |
| Dùng container như service locator khắp code | Dependencies ẩn, test cứng | Container chỉ trong bootstrap |
| Bọc mọi method bằng generic retry decorator | Có thể nhân đôi side effect | Retry policy gắn contract/idempotency |
| Chỉ kiểm import graph, không test wiring | Provider có thể bị nối sai | Wiring smoke test + integration |
| Chỉ test fake DB, tuyên bố transaction an toàn | Fake không có locking/commit semantics | DB concurrency/rollback test |
| Tạo interface wrapper cho từng utility | Boilerplate che giấu ý nghĩa | Abstract nơi có boundary thật |
| Ép mọi adapter vào một generic `InfrastructureService` | Port không còn đúng domain language | Ports hẹp theo mục tiêu |
| Khởi tạo secret-dependent SDK ở module import-time | Test/import gây side effects, khó kiểm config | Khởi tạo tường minh trong bootstrap function |

**Không phải mọi lựa chọn đơn giản đều là anti-pattern.** Một ứng dụng nhỏ có thể đặt root trong `main.ts` và dùng `new` trực tiếp. Chỉ khi dependency direction, scope hoặc hợp đồng bị sai mới cần thêm cấu trúc.

## 37. Bootstrapping theo từng môi trường mà không bẻ quy tắc

Một nhóm có thể cần:

- **Unit tests:** fake repository, fixed clock, fake access.
- **Local development:** database local, sandbox SDK, no external notifications.
- **Staging:** adapter giống production nhưng credentials/test endpoints tách biệt.
- **Production:** real database, chính sách quyền và event delivery đầy đủ.

Điều nên thay theo môi trường là **implementation của port và cấu hình hạ tầng**; điều không nên tự thay là **ý nghĩa của use case**.

### Bảng nhận diện thay đổi hợp lệ

| Thay đổi | Có được thực hiện tại root? | Ghi chú |
| --- | --- | --- |
| Đổi PostgreSQL URL | Có | Config infrastructure |
| Đổi SQL adapter sang ORM adapter | Có | Phải chạy contract tests |
| Đổi HTTP router implementation | Có | API contract vẫn được giữ |
| Dùng FixedClock trong tests | Có | Dependency cho deterministic test |
| Dùng NoopTelemetry trong tests | Có | Không làm đổi nghiệp vụ |
| Dùng AllowAllApproverAccess ở unit test đã cô lập | Có thể | Nói rõ fake chỉ dùng test |
| Dùng AllowAllApproverAccess ở production | Không | Vượt authorization |
| Bỏ version guard ở adapter demo rồi coi như equivalent | Không | Vi phạm concurrency contract |
| Chuyển created thành queued mà không đổi result | Không | Thay đổi success semantics |
| Bật flag bỏ domain invariant trong staging | Không nên | Làm sai policy và lệch hành vi |

### Chọn implementation một cách tường minh

~~~typescript
// bootstrap/create-dependencies.ts (phác họa)
import type { EnrollmentRepository } from
  "../application/ports/enrollment-repository";
import type { SqlDatabase } from
  "../adapters/postgres/sql-client";
import { PostgresEnrollmentRepository } from
  "../adapters/postgres/postgres-enrollment-repository";
import { InMemoryEnrollmentRepository } from
  "../adapters/memory/in-memory-enrollment-repository";

export type RepositorySelectionConfig = Readonly<{
  persistence: "postgres" | "in-memory-demo";
  environment: "production" | "development" | "test";
}>;

export function chooseRepository(
  config: RepositorySelectionConfig,
  database: SqlDatabase
): EnrollmentRepository {
  if (config.persistence === "postgres") {
    return new PostgresEnrollmentRepository(database);
  }

  if (config.persistence === "in-memory-demo") {
    if (config.environment === "production") {
      throw new Error("DEMO_REPOSITORY_FORBIDDEN_IN_PRODUCTION");
    }
    return new InMemoryEnrollmentRepository();
  }

  throw new Error("UNSUPPORTED_PERSISTENCE");
}
~~~

`RepositorySelectionConfig` là phần cấu hình lựa chọn implementation riêng, phải được suy ra từ parser/validation của root; `InMemoryEnrollmentRepository` và module tương ứng cần được triển khai nếu thực sự dùng. Snippet minh họa **quyền lựa chọn implementation và hàng rào environment**, chưa phải bản cấu hình runtime hoàn chỉnh. Khi nối với cấu hình ở mục 30, bổ sung trường `environment` đã xác minh tại bootstrap, không cho caller từ ngoài tự khai để kích hoạt demo repository.

**Một chỗ để chọn, một chỗ để kiểm.** Việc thay implementation nên đi qua composition root và một danh sách contract tests chung; không đặt `if (env)` lặp ở từng controller, repository và use case.

## 38. Quy trình refactor đưa composition về đúng root

Một ứng dụng cũ có thể có:

~~~typescript
// Controller cũ làm tất cả:
async function approve(req: Request, res: Response) {
  const db = new PrismaClient();
  const row = await db.enrollment.findUnique(/* ... */);

  // Kiểm quyền, đổi status, gửi email ngay tại đây.
  // ...
}
~~~

Refactor theo các bước có thể kiểm chứng:

1. **Liệt kê dependencies hiện tại:** DB client, ORM models, auth SDK, email SDK, clock, telemetry, runtime config.
2. **Tách hành động nghiệp vụ:** từ HTTP request tạo `ApproveCommand`, định nghĩa `ApproveResult`.
3. **Rút domain behavior:** `Enrollment.approveAt()` bảo vệ transition.
4. **Định nghĩa application ports:** `EnrollmentRepository`, `ApproverAccess`, `Clock` theo nghĩa ứng dụng.
5. **Viết use case:** chỉ điều phối ports, không tạo SDK.
6. **Tạo persistence adapter:** ánh xạ row, version guard, transaction/outbox khi contract yêu cầu.
7. **Tạo inbound adapter:** parse HTTP/CLI/message, xác minh actor, map result.
8. **Viết `buildApplication`:** import class thật, chọn implementation, inject qua constructor.
9. **Tách config/lifecycle:** một điểm tạo connection pool, SDK client và cleanup.
10. **Thêm wiring smoke test:** root lắp đúng port và entrypoint.
11. **Thêm architecture test:** application/domain không import adapters/bootstrap.
12. **Thêm integration/concurrency test:** semantics adapter không bị thay do refactor.
13. **Đổi HTTP router gọi input port:** không còn SQL và SDK trong controller.
14. **Nếu có worker/CLI, tạo root riêng:** tái sử dụng application code, không chia object process.
15. **Quan sát và loại code cũ:** đóng đúng pool, quyền vẫn đúng, latency/error rate được theo dõi.

### Chọn thời điểm thêm DI container

Không nhất thiết thêm container ngay bước 1. Với vài use cases, constructor/factory functions dễ hiểu, ít phép màu và đơn giản để test. Khi graph lớn, container có thể hữu ích cho provider registration/scopes; root vẫn là **nơi khai báo wiring**, không phải chỗ nhận policy.

## 39. Tình huống thực hành và hướng suy luận

### Tình huống A — App biết Prisma

`ApproveEnrollment` khởi tạo `new PrismaClient()` trong constructor. Muốn viết unit test phải dựng DB.

**Gợi ý:** Định nghĩa repository port thuộc application, inject `Postgres/PrismaEnrollmentRepository` từ root. Unit test dùng fake port.

### Tình huống B — Root dùng framework ngoài

`bootstrap/main.ts` import Express, PostgreSQL driver, `ApproveEnrollment` và `EnrollmentRepository`. Có vi phạm Dependency Rule không?

**Gợi ý:** Không, nếu bootstrap nằm ở vòng ngoài và core không import ngược bootstrap. Root được phép biết implementation để lắp.

### Tình huống C — Service locator trong domain

Entity `Enrollment` gọi `GlobalContainer.resolve("EmailGateway")` khi `approve()`.

**Gợi ý:** Domain vừa phụ thuộc container vừa thực hiện I/O. Hãy trả domain state/event, để use case/handler/outbox xử lý notification qua port.

### Tình huống D — Per-request pool

Controller gọi `new DatabasePool(...)` trên mọi request. Traffic tăng thì connection exhaustion.

**Gợi ý:** Pool process scope do root tạo một lần, controller nhận use case đã được inject; đóng pool ở shutdown.

### Tình huống E — Transaction dùng như singleton

Một container đăng ký `EntityManagerTransaction` singleton. Hai requests dùng chung instance và vô tình chia sẻ trạng thái commit/rollback.

**Gợi ý:** Transaction connection phải operation-scoped. Root tạo pool process-level, repository mở transaction mỗi operation hoặc dùng scoped Unit of Work.

### Tình huống F — DI forward reference giải quyết được compile

Hai providers import nhau; dùng lazy resolution nên ứng dụng khởi động nhưng request đầu tiên mới gặp circular dependency.

**Gợi ý:** Điều tra vòng trách nhiệm; repo không nên gọi ngược use case. Đừng nhầm defer resolution với loại bỏ cyclic design.

### Tình huống G — Worker lấy actor giả

HTTP có middleware JWT, worker nhận message chỉ chứa `actorId` và root tự cho đó là quyền tin cậy.

**Gợi ý:** Worker root phải lắp producer verifier/identity binding. Application policy vẫn kiểm quyền; không dùng flag bypass.

### Tình huống H — Root đóng DB trước khi drain

SIGTERM đến khi worker còn xử lý message. Root đóng DB và worker vẫn ACK.

**Gợi ý:** Stop ingress, drain/timeout, ACK/NACK theo kết quả durable, sau đó mới đóng pool. Idempotency vẫn cần để hồi phục khi kill đột ngột.

### Tình huống I — Đổi adapter nhưng mất version guard

Root thay repository SQL bằng ORM adapter có cùng TypeScript interface. ORM adapter không kiểm expectedVersion; hai request từ version cũ cùng ghi.

**Gợi ý:** Type-check không chứng minh semantics. Chạy shared contract/integration tests, đặc biệt race và stale version.

### Tình huống J — Module framework chứa business rule

Một NestJS module `providers` chọn `AllowAllApproverAccess` khi `NODE_ENV !== production`, khiến staging không kiểm quyền.

**Gợi ý:** Đây là thay đổi policy và security boundary không có cơ sở. Use case guard và auth adapter cần hành vi phù hợp; demo fake chỉ dùng trong môi trường cô lập có kiểm soát.

### Tình huống K — Startup thất bại sau khi tạo SDK

Root mở DB pool, identity SDK, sau đó HTTP listen thất bại; process vẫn giữ socket mở.

**Gợi ý:** Root sở hữu cleanup stack và thứ tự đóng ngược, fail fast, không che nguyên nhân startup.

### Tình huống L — Dùng chung root cho CLI và HTTP

CLI chạy một command nhưng root khởi tạo HTTP server, message broker và telemetry exporter vốn không cần.

**Gợi ý:** Tách entrypoints, chỉ tạo dependency cần thiết cho executable. Có thể dùng chung `buildApplication` nếu phần app graph thật sự giống nhau.

### Tình huống M — Root trả repository cho controller

`buildApplication` trả `{ approveEnrollment, enrollmentRepository, sqlPool }` và controller trực tiếp gọi raw SQL “cho nhanh”.

**Gợi ý:** Root nên công bố **input ports** cho inbound adapters, không phơi driver/repository ra route nếu không cần. Query riêng có thể cần application query port được thiết kế thích hợp.

### Tình huống N — Fakes đều xanh, production sai

Test dùng in-memory `Map` luôn commit đúng nhưng production gặp deadlock/unknown commit.

**Gợi ý:** Fake test kiểm wiring, không đủ test hạ tầng. Cần DB integration, fault injection, retry/idempotency và transaction contract tests.

## 40. Checklist review bootstrap và composition root

Trước khi merge một thay đổi về wiring/bootstrap, hãy hỏi:

- **Điểm lắp ráp:** có xác định composition root cho từng executable/process không?
- **Vị trí:** root nằm ở vòng ngoài, gần entrypoint, không là dependency của core?
- **Quyền import:** root có thể import framework/driver/ORM/SDK, nhưng application/domain không import ngược?
- **Đồ thị:** ai tạo implementation, ai nhận port, ai sở hữu resource lifetime?
- **Port ownership:** interface nói theo nghiệp vụ hay chỉ copy API ORM?
- **Controller:** inbound adapter chỉ biết input port và giao thức, không biết pool?
- **Dependency injection:** use case nhận constructor dependencies rõ, không gọi global container?
- **Framework DI:** provider definitions ở bootstrap/adapter; core không lệ thuộc moduleRef/injector?
- **Circular graph:** có forward-reference/lazy hack đang che vòng phụ thuộc thật?
- **Singleton:** use case có stateless và thread/concurrency safe không?
- **Request scope:** actor/correlation ID không được giữ trong singleton mutable?
- **Transaction scope:** connection/Unit of Work không bị chia sẻ sai giữa requests?
- **Transaction semantics:** `saved` chỉ sau commit, rollback/exception đúng contract?
- **Config:** parser validation và secrets handling tập trung, fail fast?
- **Security:** root có vô tình cắm allow-all auth hoặc tin actor chưa xác minh?
- **Implementation selection:** thay adapter có giữ business semantics/version guard?
- **Startup:** DB/broker/auth clients tạo trước khi readiness/traffic mở?
- **Partial failure:** các tài nguyên đã tạo được cleanup khi startup thất bại?
- **Shutdown:** stop ingress, drain in-flight, giải quyết delivery, đóng resource đúng thứ tự?
- **Multiple entrypoints:** worker/CLI có root riêng, không tự khởi động HTTP ngoài ý muốn?
- **Observability:** logging/tracing/metrics là decorator/adapters, không import vendor SDK vào domain?
- **Wiring tests:** có test `buildApplication`, route mapping và provider selection?
- **Contract tests:** có test repository/auth adapter thực hiện đúng semantics?
- **Architecture tests:** chặn application/domain import bootstrap/hạ tầng?
- **Integration tests:** startup thật, DB commit/concurrency, error middleware và shutdown?
- **Migration/compatibility:** schema, driver, SDK mới được đánh giá trước deploy?
- **Bảo trì:** root vẫn dễ đọc như bản đồ object graph, không biến thành God Module?

Một root không cần tự làm mọi thứ. Nó chỉ cần **chịu trách nhiệm rõ ràng cho việc lắp và sở hữu các thành phần**, cho phép từng phần thực hiện nhiệm vụ của mình mà không nhập nhằng policy với mechanism.

## 41. Tổng kết

**Composition root/bootstrap module nằm ở vòng ngoài**, thường gần process entrypoint hoặc dưới dạng cấu hình DI container. Nó là nơi **được phép import cả ứng dụng bên trong và framework/driver/ORM/SDK phía ngoài** để tạo một object graph chạy thực tế.

Quyền phụ thuộc rộng của bootstrap **không vi phạm Dependency Rule** vì:

1. Bootstrap là outer module; **core không import ngược bootstrap**.
2. Application chỉ phụ thuộc **port contracts** và domain.
3. Adapter hiện thực ports và được phép import công nghệ.
4. Root nối các implementation và điều phối lifecycle, nhưng **không tự đặt ra business invariant**.
5. Wires, scopes, config, startup/shutdown và error handling phải được test cùng với semantics của adapter.

Có thể dùng `new` thủ công, factory function, Spring `@Configuration`, NestJS providers hoặc một DI container khác để đạt mục tiêu; **công cụ DI không phải nguyên tắc kiến trúc**. Nguyên tắc là xác định **ai sở hữu quyết định**, **ai phụ thuộc ai**, và **khi nào dependency được khởi tạo/giải phóng**.

Đổi HTTP framework, database driver, ORM hoặc SDK nên là thay đổi ở adapters/bootstrap, không buộc viết lại `Enrollment.approveAt` hay `ApproveEnrollment.execute` khi nghiệp vụ không đổi. Nếu công nghệ mới không thực hiện được contract về authorization, transaction hoặc concurrency, cần sửa thiết kế/đánh đổi có ý thức, **không che khác biệt bằng một interface**.

**Ghi nhớ:** *Bootstrap biết đủ rộng để lắp ứng dụng, nhưng chính sách nghiệp vụ vẫn sống ở bên trong; mọi phụ thuộc ra ngoài phải kết thúc tại ranh giới của adapter hoặc composition root.*
