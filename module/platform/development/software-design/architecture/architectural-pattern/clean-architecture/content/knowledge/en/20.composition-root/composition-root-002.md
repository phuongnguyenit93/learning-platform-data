# Bootstrap Module Placement and Permission to Depend on Outer Components

## 1. Why Does an Application Need a Place That Knows Both Use Cases and the Database?

A learning platform has a **course enrollment approval** feature. Policy states:

- Only users with management permissions for a course may approve enrollments belonging to that course.
- Only an `Enrollment` in `PENDING` status can transition to `APPROVED`.
- Two operations working from an old data snapshot must not both overwrite the status.
- Sending a notification to the learner happens post-transaction and must not corrupt the committed state.

An `ApproveEnrollment` class is designed to receive `EnrollmentRepository`, `ApproverAccess`, and `Clock` via its constructor. This keeps the use case independent of PostgreSQL, Express, or identity SDKs. Yet the application must still answer:

> Who constructs the PostgreSQL repository, who constructs the authorization adapter, who injects them into the use case, and who connects the use case to the HTTP router?

Without a single place responsible for assembly, two common mistakes appear:

~~~typescript
// Wrong: application directly selects infrastructure.
class ApproveEnrollment {
  private readonly db = new PostgresConnection(
    process.env.DATABASE_URL!
  );
}
~~~

~~~typescript
// Wrong: controller builds the entire object graph on every request.
async function approveHttp(req: HttpRequest) {
  const pool = new PgPool(getDatabaseConfig());
  const repo = new PostgresEnrollmentRepository(pool);
  const useCase = new ApproveEnrollment(repo, /* ... */);
  return useCase.execute(/* ... */);
}
~~~

The first approach inverts the **Dependency Rule**; the second misplaces **composition and lifecycle**, potentially creating a new connection pool on every request.

The **composition root**, usually a **bootstrap module** or a small set of startup modules, centralizes decisions about *which implementation to choose, in what order to create them, what scope they live in, and how they connect to the entrypoint*.

This lesson belongs to the **Composition Root** chapter of the Clean Architecture module. The module scope is separating business policies from UI, databases, and frameworks under the **Dependency Rule**, designing entities, use cases, boundaries, adapters, and composition roots so software can be refactored without leaking policy.

After this lesson, learners will be able to:

1. Locate the bootstrap module based on codebase structure and process lifecycle.
2. Explain **why the bootstrap module is allowed to import both the core and outer implementations**.
3. Distinguish the root, application services, framework modules, adapters, and service locators.
4. Wire object graphs for HTTP, CLI, or workers without the application knowing the drivers.
5. Manage singleton/scoped/transient dependencies and transaction contexts.
6. Place configuration, secrets, decorators, resource cleanup, and graceful shutdown in the proper layer.
7. Test wiring and protect dependency direction with contract/architecture tests.
8. Recognize when a composition root grows too large or when a DI abstraction stops being useful.

IDs, statuses, and approval permissions in the examples are teaching assumptions; verify actual policies before production use.

## 2. Defining the Composition Root by Responsibility

**A composition root is the place that creates, configures, connects, and manages the lifecycle of the dependencies needed to launch an application or executable entrypoint.**

A minimal root does three things:

- **Selects implementations:** Does `EnrollmentRepository` use PostgreSQL or a fake? Does `ApproverAccess` read permissions from the database or an external policy service?
- **Wires the dependency graph:** The repository and access adapter go into `ApproveEnrollment`; the use case goes into the HTTP controller; the controller is registered with the router.
- **Manages runtime:** Loads configuration, opens pools and SDK clients, starts the server/consumer, and closes resources when the process stops.

~~~typescript
const repo = new PostgresEnrollmentRepository(pool);
const access = new DatabaseApproverAccess(pool);
const useCase = new ApproveEnrollment(
  repo, access, systemClock
);
httpServer.register(createApprovalRoutes(useCase));
~~~

**A DI container is not required.** A factory function and constructor injection are also composition. A DI framework only assists with automation; it does not automatically guarantee dependency direction.

The root is **not** a central business service, a global service locator for the domain to call, a "mega repository", or a place free to house arbitrary business rules. The root assembles objects; policies stay in the domain/application layers.

## 3. Placement of Bootstrap Across Clean Architecture Rings

~~~mermaid
flowchart TB
    BOOT["Bootstrap / Composition Root<br/>Outer ring at process entrypoint"]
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

Two important directions:

- **Runtime control flow:** controller calls use case, use case calls the injected repository object, repository calls the database.
- **Source code dependency:** the use case imports the inner port; the adapter imports that port to implement it. The use case does not import the PostgreSQL/Prisma client.

The root has the right to know both inner and outer layers **because it sits in the outer ring itself**. There is no source dependency arrow pointing from the domain or application back to the root.

### Desired Import Direction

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
domain/*            -> no imports of bootstrap/ORM/framework
~~~

**The root has the right to know multiple implementations, not the right to make policies depend on implementations.**

## 4. What Does "Bootstrap Is Allowed to Depend Outward" Mean Precisely?

A common question: "The Dependency Rule points inward, so why does bootstrap import SDKs, frameworks, and drivers?"

Because **the Dependency Rule protects policies in the inner rings**; it does not forbid a module on the outer edge from knowing the tools needed to launch the application.

~~~typescript
// Valid inside bootstrap/main.ts:
import { ApproveEnrollment } from
  "../application/use-cases/approve-enrollment";
import { PostgresEnrollmentRepository } from
  "../adapters/postgres/enrollment-repository";
import { createSqlPool } from
  "../infrastructure/postgres/create-pool";
~~~

~~~typescript
// Wrong if placed in application/use-cases:
import { PostgresEnrollmentRepository } from
  "../../adapters/postgres/enrollment-repository";

// Wrong if placed in domain:
import { createSqlPool } from
  "../infrastructure/postgres/create-pool";
~~~

The root **knows in order to wire**, but must not rewrite rules such as "in staging, skip approval permission" or "with database A, allow approving twice." If swapping an adapter alters business policy without a business decision, the boundary has been broken.

| Module | May import domain | May import application | May import adapter/SDK | May import bootstrap |
| --- | --- | --- | --- | --- |
| Domain | Internal domain | No | No | No |
| Application | Yes | Internal application | No | No |
| Inbound adapter | When needed | Yes | Inbound channel framework | No |
| Outbound adapter | Yes | Application ports | Driver/ORM/vendor SDK | No |
| Bootstrap/root | Yes when needed | Yes | Yes | Internal bootstrap |
| Integration tests | Yes | Yes | Yes | May boot root under test |

Folder names are an organizational aid, not sufficient architectural proof; what decides is **import direction and contract ownership**.

## 5. Distinguishing Bootstrap, Composition Root, and Application Core

**Application core** contains domain/use cases and ports describing what needs to be done, independent of the deployment system.

**Bootstrap module** is the code that runs when the process starts: reading/validating runtime config, opening pools, building the dependency graph, registering routes/consumers, starting listening/polling, and setting up shutdown.

**Composition root** is the **architectural role** of the place that decides and performs wiring. It may reside in `main.ts`, a `buildApplication` function, or a set of DI container configurations.

Small application:

~~~typescript
// main.ts (sketch)
const config = readConfig();
const pool = await connectDatabase(config.databaseUrl);
const useCase = new ApproveEnrollment(
  new PostgresEnrollmentRepository(pool),
  new DatabaseApproverAccess(pool),
  { nowMs: () => Date.now() }
);
await serveHttp(useCase, config.httpPort);
~~~

Large application:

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

These builders still belong to the **composition concern in the outer ring**. Do not pull `buildApplication` into a use case just to grab a singleton.

## 6. Where Should Bootstrap Live in a Repository?

An easy-to-review layout:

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

For a monorepo with multiple executables:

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

Each process has **its own composition root**. The HTTP server and queue worker do not share an in-memory singleton object; they only share **classes, contracts, and packages** across deployment boundaries.

A folder named `bootstrap` is not mandatory. You can place `main.ts` next to the entrypoint or use DI framework modules. What is mandatory is that **domain/application do not need to import the root to run**.

## 7. Splitting a Composition Root Without Creating a God Module

A root that starts small can grow to 3,000 lines once DB, broker, cache, SDKs, schedulers, and observability are added. The solution is not moving business policies into DI providers.

Split by responsibility:

- `runtime-config.ts`: read/validate environment.
- `create-infrastructure.ts`: create pools, SDKs, auth clients, telemetry.
- `build-application.ts`: pass adapters into use-case constructors.
- `build-http.ts`: attach controllers/routers/error handlers.
- `main.ts`: orchestrate start/health/shutdown.

The same composition root can delegate to multiple **composition functions**, provided only the root/outer modules call those functions. Do not turn each use case into a place that can initialize SDKs on its own.

~~~text
root decides: use PostgresEnrollmentRepository.
adapter decides: how to run UPDATE ... WHERE version = ?.
application decides: who may approve, which outcome to return.
domain decides: is PENDING -> APPROVED valid.
~~~

The root is a **wiring map**, not a collection of business `if` statements.

## 8. The Composition Root Is Not a Service Locator

Constructor injection exposes dependencies:

~~~typescript
export class ApproveEnrollment {
  constructor(
    private readonly repository: EnrollmentRepository,
    private readonly access: ApproverAccess,
    private readonly clock: Clock
  ) {}
}
~~~

A service locator hides dependencies in the body:

~~~typescript
// Anti-pattern in application:
class ApproveEnrollment {
  async execute(command: Command) {
    const repository =
      GlobalContainer.resolve("EnrollmentRepository");
    // ...
  }
}
~~~

Service locators force tests to prepare a global container, cause the application to import runtime infrastructure, and make it easy to fetch the wrong request-scoped state. The root may use a DI container's `container.resolve` **to build the root graph**, but use cases/domain should not actively query the container.

**The DI container is not the problem; letting the core query the container itself is the problem.**

## 9. Distinguishing Dependency Graph, Control Flow, and Lifecycle

An object graph:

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

This diagram shows **wired references**, not the execution order of calls.

- **Dependency graph:** the use case holds references to repository/access/clock.
- **Control flow:** router → controller → use case → repository.
- **Ownership/lifecycle:** bootstrap creates/closes the pool, SDK clients, and server; the use case never calls `pool.end()`.

An object may be injected into multiple consumers, but it **must not share mutable request state** if it lives at singleton scope.

## 10. Define Ports Before Choosing Implementations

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

- The repository port expresses load/save needs with optimistic versioning.
- The access port expresses permission policy by actor/course, unaware of JWT structure.
- `Clock` makes time-dependent behavior deterministic in tests.
- No `PrismaClient`, `Express.Request`, `EntityManager`, or SDK types appear.

**The root cannot rescue a poorly designed port.** If the application accepts `SqlClient.query(sql)` as a port, the use case is still forced to know schemas/queries despite neat DI.

## 11. Domain Entities Enforce Invariants Without Knowing Bootstrap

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

The entity has no `bootstrap()`, `registerProvider()`, `@Injectable`, or `@Entity`. It does not know where DB connections are created and does not need to know an HTTP server exists.

The regex only checks an illustrative ID format; in production consider separate `EnrollmentId`, `CourseId`, and `StudentId` value objects to avoid mixing ID kinds. This lesson focuses on **dependency permissions and wiring**, not exhausting all business rules.

## 12. Application Use Case Receives Dependencies via Constructor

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

Note the distinctions:

- The constructor **only declares** required dependencies and never instantiates them.
- The use case checks authorization and domain invariants; it never selects SQL/ORM/HTTP implementations.
- `ApproveInputPort` is a contract usable by REST, CLI, or workers.
- When a port encounters an infrastructure error, the error must not be disguised as `not-found` or `not-authorized`.

**Bootstrap does not alter this business logic when changing databases.** It merely wires a different implementation to the same `EnrollmentRepository` port. If a new adapter fails to guarantee optimistic versioning, root wiring still type-checks while **semantics break**; adapter contract tests are needed.

## 13. HTTP Adapter: Uses the Input Port Without Knowing the Composition Root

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

The HTTP controller knows the `ApproveInputPort` contract and API mapping. It **does not need** to instantiate `PostgresEnrollmentRepository` or know the dependency graph.

At a further outer ring, Express bindings can convert framework requests to `ApprovalHttpInput`:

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
      // Authentication middleware MUST run before this route.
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

`res.locals.verifiedActorId` is an illustrative convention for **middleware that has verified credentials**. Never accept a self-declared `X-User-ID` header as the actor. Business authorization still lives in the use case; channel-specific authentication belongs to the inbound adapter.

### Why Does the Router Receive a Port Instead of Calling the Root?

When it only needs the use case, the router accepts `ApproveInputPort`. It does not need to query a DI container itself, import `bootstrap/buildApplication`, or close the database pool itself. The root hands the router a ready dependency.

## 14. Persistence Adapters Are Allowed to Know the Database Driver

The repository implementation handles mapping and transactions. The SQL interface below is a **detail internal to the adapter area**, not an application port:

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

Semantics of the `SqlDatabase.transaction` contract: the callback runs on the **same connection/transaction**, rolls back if the callback throws, and the Promise resolves only after **commit has been confirmed by the driver**. An implementation that does not uphold this—even with the same TypeScript interface—is an incorrect implementation.

### Adapter Mapping Rows to Aggregates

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

The PostgreSQL driver may return `BIGINT` as a string; the mapper validates integers before converting to domain data. Do not turn invalid DB statuses into `PENDING` by default, and do not cast raw rows with `as Enrollment` to bypass runtime validation.

### Repository Implementation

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

Transition policy is already checked by the domain; the adapter enforces the **optimistic concurrency guard** at the database. If the application requires a highly reliable `EnrollmentApproved` event, extend the port/adapter to write an outbox record within the same commit. Do not put `broker.publish` in the entity or controller merely because `saveApproved` returned.

**Scope limits of the example:** The SQL adapter and `SqlDatabase` are clear semantic sketches without a real driver/pool implementation; this section illustrates **dependency permissions and responsibilities**, not a complete runnable project. Drivers can throw on commit; never return `saved` when commit fails.

## 15. Authorization Adapters Are Also Outer Implementations

You can use an application-defined authorization port backed by a DB adapter:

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

The SQL and `course_managers` table are **illustrative assumptions** for a system with direct manager permissions. Production must consider tenant scoping, permission status, data freshness, and avoiding leaking the existence of an Enrollment.

The application does not care whether this implementation uses SQL or an authorization SDK. However, the root **must never plug an adapter with `canApprove() { return true; }` into production** just to get the application running: implementation selection is an operational choice that must preserve authorization semantics.

## 16. Composition Root Creates the Actual Object Graph

Once ports/use cases/adapters exist, bootstrap decides the implementations. Assume infrastructure provides a factory that builds `SqlDatabase` from a real driver.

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

Because this is a **composition root module**, it is allowed to import both the application and concrete adapters. `ApproveEnrollment` and `Enrollment` remain independent of PostgreSQL.

Notable points:

- `buildApplication` **does not** call an HTTP router, because the same application can have CLI/worker entrypoints.
- `buildApplication` **does not** call `process.env`; config/secret parsing happens at one clear point.
- `buildApplication` **does not** send HTTP requests or run business SQL queries beyond necessary initialization.
- Implementation selection happens only at the root, not scattered across multiple use cases.

### Why Return `{ approveEnrollment }`?

The root object returns the **application entry points** for inbound adapters rather than exposing internals like the DB pool, repositories, or auth SDKs. This keeps controller code from directly accessing repositories or connections simply because "they were already in the container."

## 17. Runtime Configuration Also Belongs to Bootstrap

An entrypoint must pick the database host, port, connection timeout, and secrets from the environment. Do not drag `process.env` into the core.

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

This is a **minimal** config parser. Production also requires validating DB URL/TLS, per-environment settings, secret rotation, least-privilege database accounts, and never logging URLs containing credentials.

### Do Not Confuse Config with Business Policy

| Configuration type | Example | Where it should live |
| --- | --- | --- |
| Connection string | `DATABASE_URL` | Bootstrap/infrastructure |
| HTTP port | `HTTP_PORT` | Bootstrap/HTTP runtime |
| Pool max connections | `DB_POOL_MAX` | Infrastructure/bootstrap |
| Provider SDK key | `EMAIL_API_KEY` | Bootstrap/SDK adapter |
| Client retry timeout | `SDK_TIMEOUT_MS` | Adapter/bootstrap per contract |
| Registration close time | `enrollmentClosesAt` | Business fact passed into the domain |
| Can approve when already APPROVED | Transition policy | Domain/application |
| May bypass authentication | Security policy, not an ad-hoc root debug flag | Requires dedicated design and strict control |

If business logic changes merely because an arbitrary environment variable is read by the root, policy has been pushed outward. Valid **governed business configuration** may exist, but it must travel through domain contracts and validation rather than being mixed with connection-pool settings.

## 18. HTTP Bootstrap: Create Resources First, Attach Routes After

An illustrative entrypoint:

~~~typescript
// bootstrap/main-http.ts (sketch, assuming external factories)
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

`createSqlDatabase`, `createHttpServer`, `createAuthenticationMiddleware`, and `database.close` are written here as **capabilities needed from the infrastructure runtime**, not built-in library names or provided APIs. A real implementation will import appropriate factories/drivers in bootstrap.

Even as pseudocode, it illustrates a meaningful order:

1. Parse configuration and check preconditions that can be verified early.
2. Create external resources such as pools, auth clients, and telemetry.
3. Build the application core with port implementations.
4. Build the HTTP server and ensure **authentication middleware** runs before routes requiring an actor.
5. Start accepting traffic **after** required dependencies are ready.
6. When shutting down, stop accepting traffic, finish/timeout in-flight requests, and then close the pool.

### Mid-Startup Failure Risk

If the database opens successfully but starting the HTTP server fails, you must **close the database pool**. A production entrypoint should use `try/finally` or a resource cleanup stack so connections/SDK clients are not leaked during partial startup.

## 19. "Created Once" Does Not Mean Every Dependency Is a Singleton

The root must choose each dependency's **lifetime**, not just invoke its constructor:

| Dependency | Typically appropriate lifetime | Why |
| --- | --- | --- |
| Database connection **pool** | Process singleton | Manages and reuses connections |
| ORM client/pool manager | Process singleton depending on library | Pooling and lifecycle |
| Stateless use case | Process singleton may fit | Holds no mutable per-request state |
| Stateless controller handler | Usually singleton/factory | Receives request data on each call |
| Clock adapter | Singleton | Holds no user state |
| Metrics/tracer exporter | Process singleton | Initialized and closed with the process |
| Request identity context | Per-request | Never share actor across requests |
| DB transaction connection | Per-operation/transaction | Never share across concurrent requests |
| Unit of Work transaction object | Per-operation | Preserves commit/rollback boundary |
| Payload / command / result | Per-call immutable | Holds no state outside its scope |
| External SDK client | Usually singleton/pool depending on SDK | Connection reuse; obey thread safety |

Do not pick singleton by default just because a DI container defaults to it. Types storing request-local state, transaction state, or mutable user data must have an appropriate scope.

### A Data-Leak Bug

~~~typescript
// Anti-pattern: singleton use case stores actor in a field.
class UnsafeApprovalService {
  private currentActorId = "";

  setActor(id: string) {
    this.currentActorId = id;
  }

  async approve(enrollmentId: string) {
    // Two concurrent requests can overwrite currentActorId.
    return this.executeWithActor(
      this.currentActorId, enrollmentId
    );
  }
}
~~~

Instead, pass the actor inside an **immutable command** on every call. The composition root does not automatically protect concurrency when an object holds mutable state at the wrong scope.

## 20. Per-Request Scope and Transaction Scope Are Not the Same

One HTTP request might perform multiple database transactions (for instance, a query followed by an explicitly confirmed command), while a background job has no HTTP request yet still needs a transaction.

Therefore:

- **Request scope** carries the actor, correlation ID, and request facts.
- **Transaction scope** carries the connection/transaction context, commit/rollback, and optimistic concurrency.
- **Process scope** holds pools, servers, and long-lived SDK clients.

Do not take request A's transaction connection and store it in a singleton for request B to reuse. Do not assume `@Transactional` on an HTTP handler is a good choice for the entire request duration when the handler also calls other network APIs.

### Scoped Runtime Graph

~~~mermaid
flowchart TB
    POOL["SQL Pool<br/>process scope"] --> TXA["Transaction A<br/>operation scope"]
    POOL --> TXB["Transaction B<br/>operation scope"]
    UA["ApproveEnrollment<br/>stateless singleton"] --> TXA
    UA --> TXB
    REQA["Command A + actor A"] --> UA
    REQB["Command B + actor B"] --> UA
~~~

The diagram depicts dependencies while operations execute, not the use case holding permanent references to two transactions. Transactions are typically created by adapters per call; the application sees only the injected ports.

## 21. Transaction Boundaries Are Separate from Container Configuration

Transactions can be structured in two ways:

**A. Gateway/repository owns atomicity:** as when `PostgresEnrollmentRepository.saveApproved` opens a transaction and commits; the root supplies only the connection pool. The port contract must state that `saved` is returned only after commit.

**B. Transactional decorator or Unit of Work:** if a use case coordinates multiple repositories requiring **a single shared commit**, the root wires a decorator/transaction runner in the outer layer.

~~~typescript
// application/ports/transaction-runner.ts
export interface TransactionRunner {
  run<T>(action: () => Promise<T>): Promise<T>;
}
~~~

The infrastructure implementation must ensure that outbound repositories inside the callback use the **same transaction context**, rather than just running the callback and committing on an unrelated connection.

### Decorator Keeps Framework Annotations Out of Application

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

This Java snippet is an **equivalent design variant** in Java/Spring, not a file that directly imports TypeScript classes from the main example. The Java types `ApproveEnrollment`/`ApproveCommand`/`ApproveResult` would be defined accordingly.

In Spring proxy mode, self-invocation (`this.method()`) can bypass the transaction interceptor. `REQUIRES_NEW` can commit independently and break an atomic set that needs to roll back together. **Correct wiring must be verified with integration tests**, not just by seeing an annotation.

**Do not add a transaction runner purely for another layer of abstraction.** If a gateway already owns a clear atomic operation, let the root simply wire that gateway into the use case; wrapping every request in a decorator can unnecessarily prolong locks.

## 22. When Should the Root Wire Decorators for Cross-Cutting Concerns?

A root can add logging/tracing/metrics or caching via decorators without modifying `ApproveEnrollment`.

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

The root attaches the decorator:

~~~typescript
const coreUseCase = new ApproveEnrollment(repo, access, clock);
const observed = new ObservedApprover(
  coreUseCase,
  metrics,
  () => monotonicNowMs()
);
return { approveEnrollment: observed };
~~~

This call snippet is a **wiring sketch**; `metrics`, `repo`, `access`, `clock`, and `monotonicNowMs` must be initialized in bootstrap. Duration timers should use a **monotonic clock** if supported by the platform, rather than depending on wall-clock time that can jump.

**Decorator order matters**: transaction → telemetry, retry → transaction, authorization → tracing, or cache → use case are not harmless permutations. For instance, placing retry **inside** a transaction already marked rollback-only may be wrong; retry usually wraps a **new transaction attempt**. The root decides the assembly order according to a clear contract and tests failure cases.

Observability decorators must not record bearer tokens, learner emails, or secrets; logging/tracing also has its own security policies.

## 23. Framework DI Modules Are One Way to Write a Composition Root

Some frameworks such as Spring or NestJS provide DI containers and module provider registration. The root can then be expressed as **provider definitions** instead of manual `new` calls.

- Outer provider configuration tells the container which repository/access/clock to use when constructing `ApproveEnrollment`.
- The inner application class **only declares constructor arguments**.
- The runtime container manages the dependency graph, scopes, and lifecycle.

### Spring Java Example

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

This is an **illustrative Java/Spring variant**, not runnable alongside the TypeScript code in earlier sections. Types such as `ApproveEnrollment`, `EnrollmentRepository`, and `JdbcEnrollmentRepository` would be defined in a corresponding Java project.

**Main point:** `@Configuration`/`@Bean` annotations belong to bootstrap. The domain and use cases can remain completely unaware of Spring.

### TypeScript Interfaces and DI Runtime Tokens

TypeScript interfaces are erased at compile time, so a container needs runtime tokens to resolve dependencies:

~~~typescript
// bootstrap/approval-tokens.ts
export const ENROLLMENT_REPOSITORY =
  Symbol("EnrollmentRepository");
export const APPROVER_ACCESS =
  Symbol("ApproverAccess");
export const APPROVE_INPUT_PORT =
  Symbol("ApproveInputPort");
~~~

Tokens belong strictly to wiring/bootstrap. Never let `ApproveEnrollment.execute` call `moduleRef.get(APPROVE_INPUT_PORT)` or import a DI container. With NestJS, provider definitions can wire plain classes via `useFactory` and `inject`; exact syntax depends on framework version and setup.

### A Framework Module Is Not Necessarily a Domain Boundary

A framework module is merely a registration unit for providers/handlers. `ApprovalModule` can act as a **composition slice**, while the process root still decides whether it is loaded, which adapters it uses, which scopes apply, and which routes are exposed.

## 24. Circular Dependencies: Fix the Design Instead of Working Around the Container

A broken graph:

~~~text
ApproveEnrollment -> EnrollmentRepository
EnrollmentRepository -> ApprovalServiceConcrete
ApprovalServiceConcrete -> ApproveEnrollment
~~~

At bootstrap, the DI container may report a dependency cycle. Overusing forward references or lazy lookups only defers the failure without fixing the cause:

1. Does the repository genuinely need to call **back** into a use case? Usually a repository only implements a persistence contract.
2. If the adapter needs a policy, can that pure policy be placed in an appropriate domain/service instead of importing the use case?
3. If two use cases depend on each other circularly, should orchestration move to a separate use case or should responsibilities be split?
4. If a factory must create genuinely mutually referencing objects, have lifecycle and safe initialization state been defined?

**A good composition root makes the graph transparent.** It does not treat the framework's ability to "start up anyway" as proof that dependency directions are right.

## 25. Multiple Entrypoints: One Core, Multiple Composition Roots

A learning platform may have an HTTP API, an admin CLI, and a message consumer. They **share application code** for the same business logic, yet each executable has its own runtime/lifecycle/trust boundary.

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

**There is no singleton object in RAM shared across the three processes.** They reuse interfaces/classes, not physical runtime instances.

### Different Trust Boundaries

HTTP extracts the actor from a verified JWT/session. The CLI obtains the actor from a trusted login session. The worker must verify the producer/actor binding before calling the input port. Never fake an `actorId` in bootstrap just to "get past" permission checks.

An automated approval job governed by a different policy probably needs **its own use case**, not `skipAuthorization=true` in the root.

## 26. Process Scope, Request Scope, and Transaction Scope

The root must know which lifetimes fit:

| Component | Typically appropriate lifetime | Notes |
| --- | --- | --- |
| Database pool | Process singleton | Created once, closed when the process stops |
| ORM client/SDK client | Process singleton if supported by client | Pooling, credentials, concurrency safety |
| Use case holding no mutable request state | Process singleton can fit | Actor is passed via command |
| Stateless HTTP controller | Process singleton/factory | Request data received per call |
| Request identity/correlation ID | Per-request | Never store in mutable singleton |
| Transaction connection | Per-operation | Never share across two requests |
| Unit of Work transaction object | Per-transaction | Commit/rollback per scope |
| Command/result | Per-call immutable | Do not share user data |
| Clock/metrics | Usually singleton | Flush/shutdown metrics at root |

### Common Mistake

~~~typescript
// Wrong: singleton use case retains the current request's actor.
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

Two concurrent requests can overwrite `currentActorId` and execute an action under the wrong actor. The fix is to **pass the actor inside a command** on each invocation, keeping the use case stateless.

**Request scope does not equal transaction scope.** One request may use multiple transactions; a worker has no HTTP request yet still needs transactions. Do not inject a long-lived transaction connection into a singleton and reuse it across calls.

## 27. The Root Owns Lifecycle and Must Clean Up Partial Startup

If the pool opens successfully but binding the HTTP port fails, the root must close the pool. If the broker client is created but TLS validation fails, the client must be closed. This belongs to **resource ownership in bootstrap**, not business logic.

A simple cleanup stack:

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

In bootstrap you can do:

~~~typescript
// Pseudocode inside async function startHttp(config).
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
    // Log cleanupError in bootstrap observability,
    // without masking the original startupError.
  }
  throw startupError;
}
~~~

The factories, `config`, and server lifecycle are **illustrative**, not built-in APIs. Production implementations also need idempotent close, drain timeouts, signal handling, and avoiding closing resources prematurely while in-flight work remains.

**Resource cleanup is not a business rollback.** Closing a pool after startup failure does not mean undoing a previously committed business transaction.

## 28. Graceful Shutdown: Stop Accepting Work Before Closing Dependencies

When the process receives `SIGTERM` or a stop command, the root should coordinate the sequence:

1. Stop accepting new traffic / pause broker consumption / stop schedulers.
2. Allow in-flight requests/messages to finish within a grace period.
3. Ensure messages are ACKed / offsets committed **according to durable results**, never ACKing unconditionally just to shut down faster.
4. Flush telemetry where appropriate.
5. Close broker/SDK clients, then close the DB pool once no callbacks need it.
6. Report an appropriate exit status.

### Example of Out-of-Order Shutdown

~~~text
T0: Worker is writing Enrollment via repository.
T1: SIGTERM.
T2: Bootstrap immediately closes SQL pool.
T3: Use case fails mid-transaction.
T4: Worker still ACKs the message and exits.
~~~

The system can lose work. The root must **drain first, close later**, while ACK/retry semantics belong to the inbound consumer adapter. A well-designed root does not intrude on the domain with `if (isShuttingDown) return approved`.

### Limits of Graceful Shutdown

Processes can be killed, machines can lose power, or containers can exceed their grace period. Therefore, business workflows must still rely on **transactions, idempotency, and recovery** rather than assuming `finally` blocks always complete on shutdown.

## 29. Readiness, Liveness, and Startup States

The root knows when a process is ready, but must distinguish:

- **Liveness:** the process is still responsive and not completely hung.
- **Readiness:** the process qualifies to receive new business work.
- **Dependency health:** do the DB/broker/auth provider meet minimum operating conditions?

| State | Meaning | Behavior |
| --- | --- | --- |
| `STARTING` | Config, pool, and adapters are initializing | Do not accept business requests yet |
| `READY` | Required dependencies are ready per policy | Accept requests / consume messages |
| `DEGRADED` | A non-essential dependency failed | Provide partial service if contract allows |
| `DRAINING` | Not accepting new work, finishing in-flight | Keep resources alive for running work |
| `STOPPED` | Resources closed | Not serving |

A successful `SELECT 1` query does not prove version-checked transactions or outbox writes will succeed. Readiness supports operations; **integration tests and domain rules** protect postconditions.

### Do Not Run Migrations Inside Every Use Case

Database migrations should be a deployment job or a clearly coordinated startup step. If every replica runs DDL concurrently, there is a risk of contention or partial deployment. `ApproveEnrollment` must never call `runSchemaMigrations` inside `execute`.

With zero-downtime migrations, the root can check schema compatibility on start, while the core knows only **domain-valid facts**, not migration filenames.

## 30. Configuration Selects Implementations but Must Not Bypass Business Policy

The root reads env/secrets/config to determine:

- Database URL, max connection pool size, TLS.
- Endpoints and credentials for brokers/identity providers.
- Timeouts, circuit breakers, and retry budgets.
- Observability exporters.
- HTTP port and deployment role.

~~~typescript
// bootstrap/runtime-config.ts (sketch)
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

In production, you must **forbid using `in-memory-demo`** if it lacks durability/concurrency guarantees; `PERSISTENCE` must never implicitly allow bypassing authorization. Checks for production environments, secret management, and URL/TLS validation still need to be added.

### Technical Configuration Differs from Business Policy

`DB_POOL_MAX=20` is an operational setting; a rule like "learners can only enroll before 18:00" is a business rule. If dynamic business configuration exists, pass it through domain ports/value objects and validation rather than letting the root swap out `DeadlinePolicy` with an untested `if` branch.

### Secrets Are a Root/Adapter Concern

Never log a `DATABASE_URL` containing a password, pass an API key into `ApproveResult`, or build an SDK client using secrets inside the domain. The root can retrieve secrets from a vault and pass them **into adapter constructors**. Token/credential rotation may have its own lifecycle without altering domain behavior.

## 31. When the Root Picks the Wrong Adapter, the Application Can Still Compile

The root has the authority to wire implementations, but **type compatibility does not guarantee semantic compatibility**.

For example, suppose `InMemoryEnrollmentRepository` has `saveApproved` always return `saved` even when the version is stale. It can `implements EnrollmentRepository` and compile cleanly in TypeScript, yet violate the rule:

> Writes must enforce a version guard; stale snapshots must not overwrite newer ones.

Similarly:

- An authorization adapter returning `true` for every actor breaks permissions.
- A database adapter returning `saved` before commit breaks result guarantees.
- A notification provider returning `accepted` merely upon parsing JSON has not actually queued the job.
- A process-local shared map fake does not protect concurrency across multiple replicas.

**Verify semantics with contract/integration tests**, not just constructor wiring checks.

### Decision Table When Changing Adapters

| Capability | Must preserve or may change? |
| --- | --- |
| Connection pool type | May change in infrastructure |
| ORM query API | May change inside the adapter |
| Optimistic version predicate | Must preserve if the port promises stale-write protection |
| Business authorization | Must preserve |
| Transaction rollback with outbox | Must preserve if part of the contract |
| Timeout/backoff strategy | May optimize without breaking deadlines and idempotency |
| HTTP router framework | May change; API contract needs tests |
| Broker delivery semantics | Requires analysis; never assume identical semantics |
| In-memory local demo | Use only when durability/concurrency requirements are explicitly relaxed |

The root only **chooses an adapter that fulfills the contract**; it must not silently redefine the contract.

## 32. Testing Composition Root Wiring

A dedicated test objective: verify that `buildApplication` wired the right repository, access adapter, and `Clock`, rather than picking the wrong implementation or misconfiguring scope.

Use a fake `SqlDatabase` at the **adapter boundary**, while calling the real `buildApplication` to test the object graph. This is a wiring test, not a real DB transaction test.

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

**This test confirms that dependencies are wired properly** and basic mapping works. The fake has no real transactions and does not prove rollback, version guards, or load handling. Database adapter tests and real startup tests are separate test layers.

### Why Test Both the Root and Use Cases?

Use-case unit tests injecting fake ports **cannot catch** the root injecting the wrong adapter. Full-server integration tests can catch bugs but are slower and harder to isolate. An intermediate wiring test is well suited for catching bugs like "wrong config provider", "route received the wrong use case", or "auth adapter was not wired".

## 33. Testing Bootstrap Scopes and Lifecycles

The root should be tested against operationally meaningful scenarios:

| Test | What to observe |
| --- | --- |
| Config missing a required secret | Fail fast, before accepting traffic |
| DB pool created, then HTTP listen fails | Pool is closed |
| HTTP starts successfully | Router uses the right use case / actor middleware |
| Two concurrent requests | Request A's actor does not leak to B |
| SIGTERM while a request is running | Stop accepting, drain, then close DB |
| Worker shutdown while processing a message | ACK/NACK obeys delivery policy |
| SDK init fails after pool creation | Already-created resources are cleaned up |
| Repeated shutdown | No double-close crash |
| Readiness before init finishes | Does not report READY |
| Root demo config in production | Refuses non-durable adapter |
| Transaction-scoped repository | Transaction connection is not cached in a singleton |
| Telemetry exporter shutdown | Flushes with timeout, does not block shutdown indefinitely |

You can use a fake server/pool with **counters and barriers**—for example, `close()` pushing to an operation-names array—to prove ordering:

~~~typescript
// Assertion pseudocode in a bootstrap test:
assert.deepEqual(operations, [
  "stop-accepting",
  "wait-in-flight",
  "close-identity-client",
  "close-db-pool"
]);
~~~

Exact assertions depend on the root implementation; tests do not need a real cloud account just to verify cleanup ordering. Still, at least one integration test should boot the **real framework runtime** and check a route/health endpoint.

## 34. Contract and Integration Tests Protect the Right to Swap Adapters

A new root might pick `OrmEnrollmentRepository` instead of `PostgresEnrollmentRepository`. That choice is safe only if both implementations preserve the same contract.

### Repository Contract Tests

~~~text
[ ] load(missing id) -> null.
[ ] load(existing id) -> valid domain entity + version.
[ ] saveApproved when version matches -> saved, version incremented.
[ ] saveApproved when version is stale -> conflict, data unchanged.
[ ] Concurrent updates with same version -> at most one commits.
[ ] DB timeout -> technical failure, not not-found.
[ ] Commit failure -> does not return saved.
[ ] Row with invalid enum/timestamp -> adapter reports data corruption.
[ ] If outbox is required, state + outbox commit together.
~~~

### Inbound Adapter Contract Tests

~~~text
[ ] Unauthenticated -> 401, use case not called.
[ ] Invalid ID/command -> 400, use case not called.
[ ] Valid actor -> exact command passed to use case.
[ ] not-authorized -> 403; conflict -> 409.
[ ] Driver timeout -> global error handler, no leaked DB error details.
~~~

### Startup Integration Tests

At least one test should boot via the **real root**, using an isolated test database and the real framework router to verify:

- Authentication middleware is mounted **before** the approval route.
- Repository adapters are connected to the intended datasource/schema.
- Health/readiness reports success only after dependency initialization.
- On shutdown, all connections/resources are closed.

Never run tests that delete or roll back data against a production DB or real service accounts.

## 35. Architecture Tests: Guarding Bootstrap Boundaries

An import-graph test can enforce rules:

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

**The rule "adapters must not import bootstrap" is crucial.** If a repository calls `bootstrap.getDatabaseConnection()`, construction direction becomes a dependency cycle, and the adapter can no longer be used independently in tests or other entrypoints. **Inject the driver/pool** into the adapter constructor instead.

This is the example's convention and can be adjusted when the codebase is split into separate build packages. You can use ESLint import restrictions, dependency-graph tests, or architecture test frameworks, though not every barrel/index import is accurately checked with a single regex.

### Structural Correctness Alone Is Not Enough

A root with clean imports that plugs `AllowAllApproverAccess` into production is still broken. A repository that respects imports but omits the version predicate is still broken. Always verify all three:

- **Structure:** dependency direction.
- **Semantics:** business contracts.
- **Runtime:** lifecycle, scope, transactions, resilience.

## 36. Anti-Patterns: The Root Exists, but Responsibilities Are Misplaced

| Anti-pattern | Why is it wrong or dangerous? | Remediation |
| --- | --- | --- |
| Use case constructs `PostgresClient` in constructor | Policy depends on driver and config | Root creates adapter, injects port |
| Controller opens a connection pool per request | Pool churn, resource leaks, hard to close | Process-level pool owned by bootstrap |
| Domain imports `bootstrap/container` | Dependency Rule inverted; tests require global state | Constructor injection, pure domain |
| Adapter calls `Bootstrap.getRepository()` | Adapter depends on root; graph cycles easily | Inject pool/SDK into adapter constructor |
| Root contains `if (premium) approveAnyway` | Business policy leaks to outer ring | Move rule to domain/application |
| Root wires `AllowAllAccess` in production | Bypasses permissions despite type-checking | Real auth adapter and security tests |
| Putting `@Transactional` directly in domain | Domain depends on Spring lifecycle | Outer decorator/gateway with real transaction |
| Single transaction object shared across requests | Transaction/actor leak, race conditions | Per-operation transaction scope |
| Singleton stores `currentActorId` | Cross-request data leak | Actor is command data |
| Root calls `process.exit()` mid-transaction | Loses chance to commit/rollback/drain | Coordinated stop/drain/close shutdown |
| Root starts HTTP before validating config | Receives traffic with unready dependencies | Fail fast, proper readiness |
| Created dependencies not cleaned up on startup failure | Connection/SDK leaks | Cleanup stack / `try-finally` |
| DI module emits business events at startup | Events untied to domain transitions | Domain events from use case/outbox |
| Root passes raw SDK responses into use case | Provider semantics leak into core | Adapter mapping + application result |
| App core reads `process.env.NODE_ENV` to pick repository | Inner ring knows deployment | Implementation selection at root |
| Single HTTP root launches worker and CLI too | Lifecycles and trust boundaries tangled | Separate root per executable |
| Catching all bootstrap exceptions as `success` | Hides commit/startup failures | Proper error taxonomy, exit/health codes |
| Using container as a service locator everywhere | Hidden dependencies, rigid tests | Container used only in bootstrap |
| Wrapping every method in a generic retry decorator | Can duplicate side effects | Retry policy tied to contract/idempotency |
| Checking only import graphs without wiring tests | Providers can still be wired wrongly | Wiring smoke tests + integration |
| Testing only fake DB and claiming transactions are safe | Fakes lack locking/commit semantics | DB concurrency/rollback tests |
| Creating an interface wrapper for every utility | Boilerplate obscures intent | Abstract where real boundaries exist |
| Forcing all adapters into one generic `InfrastructureService` | Ports lose domain language | Narrow, goal-focused ports |
| Initializing secret-dependent SDKs at module import time | Tests/imports trigger side effects, hard to check config | Explicit initialization inside bootstrap function |

**Not every simple choice is an anti-pattern.** A small application can place its root in `main.ts` and call `new` directly. Extra structure is only needed when dependency direction, scope, or contracts are wrong.

## 37. Bootstrapping per Environment Without Breaking Rules

A team may need:

- **Unit tests:** fake repository, fixed clock, fake access.
- **Local development:** local database, sandbox SDKs, no external notifications.
- **Staging:** production-like adapters with isolated credentials and test endpoints.
- **Production:** real database, full permission policies and event delivery.

What should vary by environment are **port implementations and infrastructure configuration**; what must never silently vary is **the meaning of a use case**.

### Table of Valid Changes

| Change | Allowed at the root? | Notes |
| --- | --- | --- |
| Changing PostgreSQL URL | Yes | Infrastructure config |
| Swapping SQL adapter for ORM adapter | Yes | Must run contract tests |
| Changing HTTP router implementation | Yes | API contract still tested |
| Using `FixedClock` in tests | Yes | Dependency for deterministic tests |
| Using `NoopTelemetry` in tests | Yes | Does not alter business logic |
| Using `AllowAllApproverAccess` in isolated unit tests | Possible | Clearly mark fake as test-only |
| Using `AllowAllApproverAccess` in production | No | Bypasses authorization |
| Dropping version guard in demo adapter and treating as equivalent | No | Violates concurrency contract |
| Turning `created` into `queued` without changing result | No | Alters success semantics |
| Toggling a flag to disable domain invariants in staging | Should not | Corrupts policy and diverges behavior |

### Selecting Implementations Explicitly

~~~typescript
// bootstrap/create-dependencies.ts (sketch)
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

`RepositorySelectionConfig` is a dedicated implementation-selection config that must be derived from root parsing/validation; `InMemoryEnrollmentRepository` and its module must be implemented if actually used. The snippet illustrates **implementation selection authority and an environment guardrail**, not a complete runtime configuration. When connecting it to the config in section 30, supply an `environment` field verified at bootstrap rather than letting external callers self-declare it to enable the demo repository.

**One place to choose, one place to verify.** Switching implementations should pass through the composition root and a shared suite of contract tests—never repeated `if (env)` checks across controllers, repositories, and use cases.

## 38. Refactoring Process to Move Composition to the Proper Root

A legacy app might look like:

~~~typescript
// Legacy controller doing everything:
async function approve(req: Request, res: Response) {
  const db = new PrismaClient();
  const row = await db.enrollment.findUnique(/* ... */);

  // Check permissions, update status, send email right here.
  // ...
}
~~~

Refactor in verifiable steps:

1. **List current dependencies:** DB client, ORM models, auth SDK, email SDK, clock, telemetry, runtime config.
2. **Extract the business action:** construct `ApproveCommand` from the HTTP request and define `ApproveResult`.
3. **Extract domain behavior:** `Enrollment.approveAt()` protects the transition.
4. **Define application ports:** `EnrollmentRepository`, `ApproverAccess`, and `Clock` in application terms.
5. **Write the use case:** orchestrate ports only, creating no SDKs.
6. **Build the persistence adapter:** row mapping, version guard, and transaction/outbox where contracted.
7. **Build the inbound adapter:** parse HTTP/CLI/message, verify actor, map result.
8. **Write `buildApplication`:** import concrete classes, choose implementations, inject via constructor.
9. **Separate config/lifecycle:** one place creating connection pools, SDK clients, and cleanup.
10. **Add a wiring smoke test:** root wires the right ports and entrypoint.
11. **Add architecture tests:** application/domain do not import adapters/bootstrap.
12. **Add integration/concurrency tests:** adapter semantics were not broken by refactoring.
13. **Switch HTTP router to call the input port:** no SQL or SDKs left in controllers.
14. **If workers/CLIs exist, create separate roots:** reuse application code without sharing process objects.
15. **Observe and remove old code:** close pools properly, permissions stay intact, latency/error rates monitored.

### When to Add a DI Container

You do not need a container at step 1. With a handful of use cases, constructors and factory functions are easy to read, low on magic, and simple to test. Once the graph grows large, a container helps with provider registrations and scopes; the root remains **the place where wiring is declared**, not where policies live.

## 39. Practice Scenarios and Reasoning Direction

### Scenario A — App Knows Prisma

`ApproveEnrollment` instantiates `new PrismaClient()` in its constructor. Writing unit tests requires booting a DB.

**Hint:** Define a repository port owned by application, inject `Postgres/PrismaEnrollmentRepository` from the root, and use a fake port in unit tests.

### Scenario B — Root Uses External Frameworks

`bootstrap/main.ts` imports Express, the PostgreSQL driver, `ApproveEnrollment`, and `EnrollmentRepository`. Does this violate the Dependency Rule?

**Hint:** No, provided bootstrap sits in the outer ring and the core does not import back into bootstrap. The root is allowed to know implementations in order to wire them.

### Scenario C — Service Locator in the Domain

Entity `Enrollment` calls `GlobalContainer.resolve("EmailGateway")` inside `approve()`.

**Hint:** The domain now depends on both the container and I/O. Return domain state/events instead, and let the use case/handler/outbox handle notifications via a port.

### Scenario D — Per-Request Pool

The controller calls `new DatabasePool(...)` on every request. Under load, connections exhaust.

**Hint:** Process-scoped pool created once by the root; controller receives the injected use case; pool closes on shutdown.

### Scenario E — Transaction Used as a Singleton

A container registers `EntityManagerTransaction` as a singleton. Two requests share the instance and accidentally share commit/rollback state.

**Hint:** Transaction connections must be operation-scoped. The root creates the process-level pool; the repository opens a transaction per operation or uses a scoped Unit of Work.

### Scenario F — DI Forward Reference Compiles

Two providers import each other; using lazy resolution lets the app boot, but the first request triggers a circular dependency.

**Hint:** Investigate the cycle of responsibilities; a repository should not call back into a use case. Do not mistake deferred resolution for eliminating cyclic design.

### Scenario G — Worker Trusts a Fake Actor

HTTP has JWT middleware, while the worker receives a message containing only `actorId` and the root blindly trusts it as authority.

**Hint:** The worker root must wire a producer verifier/identity binding. Application policies still check permissions; never add a bypass flag.

### Scenario H — Root Closes DB Before Draining

`SIGTERM` arrives while the worker is still processing a message. The root closes the DB, yet the worker still ACKs.

**Hint:** Stop ingress, drain with timeout, ACK/NACK based on durable outcomes, and only then close the pool. Idempotency is still needed to recover from sudden kills.

### Scenario I — Swapped Adapter Drops Version Guard

The root replaces the SQL repository with an ORM adapter sharing the same TypeScript interface. The ORM adapter omits checking `expectedVersion`; two requests from an old version both write.

**Hint:** Type-checking does not prove semantics. Run shared contract/integration tests, especially race and stale-version tests.

### Scenario J — Framework Module Contains Business Rules

A NestJS `providers` module chooses `AllowAllApproverAccess` when `NODE_ENV !== production`, leaving staging without permission checks.

**Hint:** This is an unwarranted change to policy and security boundaries. Use-case guards and auth adapters need proper behavior; demo fakes belong only in controlled isolated environments.

### Scenario K — Startup Fails After Creating SDKs

The root opens the DB pool and identity SDK, then HTTP listen fails; the process leaves sockets open.

**Hint:** The root owns a cleanup stack closing in reverse order, failing fast without hiding the original startup error.

### Scenario L — Sharing One Root Between CLI and HTTP

A CLI runs a single command, yet the root initializes an unnecessary HTTP server, message broker, and telemetry exporter.

**Hint:** Split entrypoints, creating only dependencies required by that executable. You can still share `buildApplication` if the app graph itself is genuinely identical.

### Scenario M — Root Returns the Repository to the Controller

`buildApplication` returns `{ approveEnrollment, enrollmentRepository, sqlPool }` and the controller runs raw SQL directly "for speed."

**Hint:** The root should expose **input ports** to inbound adapters, not leak drivers or repositories to routes needlessly. Dedicated queries may warrant a properly designed application query port.

### Scenario N — Fakes Are All Green, Production Breaks

Tests using an in-memory `Map` always commit cleanly, while production hits deadlocks and unknown commits.

**Hint:** Fake tests verify wiring, not infrastructure. You need DB integration, fault injection, retry/idempotency, and transaction contract tests.

## 40. Bootstrap and Composition Root Review Checklist

Before merging a wiring/bootstrap change, ask:

- **Assembly point:** Is a composition root clearly identified for each executable/process?
- **Placement:** Does the root sit in the outer ring near the entrypoint, never depended on by the core?
- **Import permission:** Can the root import frameworks/drivers/ORMs/SDKs while application/domain never import back?
- **Graph:** Who instantiates implementations, who receives ports, and who owns resource lifetimes?
- **Port ownership:** Do interfaces speak business language rather than copying ORM APIs?
- **Controller:** Does the inbound adapter know only input ports and protocols, not pools?
- **Dependency injection:** Do use cases declare constructor dependencies clearly without calling a global container?
- **Framework DI:** Are provider definitions in bootstrap/adapters, with the core free of `moduleRef`/injector dependencies?
- **Circular graph:** Are forward-reference/lazy hacks hiding real dependency cycles?
- **Singleton:** Are singleton use cases stateless and thread/concurrency-safe?
- **Request scope:** Are actor/correlation IDs kept out of mutable singletons?
- **Transaction scope:** Are connections/Units of Work prevented from leaking across requests?
- **Transaction semantics:** Is `saved` returned only after commit, with rollback/exceptions honoring the contract?
- **Config:** Are parser validation and secret handling centralized and fail-fast?
- **Security:** Has the root avoided accidentally wiring allow-all auth or trusting unverified actors?
- **Implementation selection:** Do swapped adapters preserve business semantics and version guards?
- **Startup:** Are DB/broker/auth clients ready before readiness/traffic opens?
- **Partial failure:** Are already-created resources cleaned up if startup fails?
- **Shutdown:** Does shutdown stop ingress, drain in-flight work, settle deliveries, and close resources in order?
- **Multiple entrypoints:** Do workers/CLIs have separate roots rather than unintentionally starting HTTP?
- **Observability:** Are logging/tracing/metrics implemented as decorators/adapters without importing vendor SDKs into the domain?
- **Wiring tests:** Are `buildApplication`, route mapping, and provider selection tested?
- **Contract tests:** Are repository/auth adapters tested for correct semantics?
- **Architecture tests:** Are application/domain prevented from importing bootstrap/infrastructure?
- **Integration tests:** Are real startup, DB commit/concurrency, error middleware, and shutdown tested?
- **Migration/compatibility:** Were schema, driver, and SDK updates evaluated before deploy?
- **Maintainability:** Does the root stay readable as an object-graph map instead of becoming a God Module?

A root does not need to do everything itself. It only needs to **take clear ownership of assembling and managing components**, letting each part fulfill its role without blurring policy and mechanism.

## 41. Summary

**The composition root / bootstrap module lives in the outer ring**, typically near the process entrypoint or as DI container configuration. It is the place **permitted to import both the inner application and outer frameworks/drivers/ORMs/SDKs** to build a runnable object graph.

Bootstrap's broad dependency access **does not violate the Dependency Rule** because:

1. Bootstrap is an outer module; **the core does not import back into bootstrap**.
2. Application depends only on **port contracts** and the domain.
3. Adapters implement ports and are allowed to import technologies.
4. The root wires implementations and orchestrates lifecycles, **never inventing business invariants itself**.
5. Wiring, scopes, config, startup/shutdown, and error handling must be tested alongside adapter semantics.

You can use manual `new`, factory functions, Spring `@Configuration`, NestJS providers, or another DI container to achieve this; **the DI tool is not the architectural principle**. The principle is establishing **who owns decisions**, **who depends on whom**, and **when dependencies are created and released**.

Changing an HTTP framework, database driver, ORM, or SDK should be a change in adapters/bootstrap, without forcing rewrites of `Enrollment.approveAt` or `ApproveEnrollment.execute` when business rules stay unchanged. If a new technology cannot uphold authorization, transaction, or concurrency contracts, make a conscious design/tradeoff change **instead of papering over differences behind an interface**.

**Remember:** *Bootstrap knows enough to wire the application together, while business policies still live on the inside; every outward dependency stops at the boundary of an adapter or the composition root.*
