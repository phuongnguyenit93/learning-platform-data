# Treating Frameworks, Drivers, ORMs, and SDKs as Supporting Mechanisms for the Application

## 1. A business application should not change its essence when tools change

A learning platform has a feature to **approve course enrollments**. An administrator authenticates their identity, checks permissions, approves a pending `Enrollment`, saves the result, and sends a notification after the change has been committed.

Initially, the development team uses an HTTP framework, an ORM, and a single vendor's notification service. Later, they want to:

- Switch the HTTP framework or add a CLI/message consumer.
- Move from the ORM to direct SQL queries.
- Change the database management system, or swap the connection driver.
- Replace the email-sending SDK, or even add a push notification channel.
- Run the use case in unit tests without starting a web server, database, or cloud account.

If `ApproveEnrollment` directly accesses the web framework's `req`/`res`, receives an ORM entity, instantiates an SDK client, and manages its own transaction, every tool change may force edits to **business policy**. That is a sign that frameworks/infrastructure have become the center of the architecture.

In **Clean Architecture**, frameworks, drivers, ORMs, and SDKs are **supporting mechanisms**: tools that handle communication, storage, process lifecycle orchestration, or external system integration. They are important operationally, but **must not be the source that defines business rules**.

This lesson belongs to the **Frameworks and Infrastructure** chapter, in the Clean Architecture software design module. The goal of the module is to apply the **Dependency Rule** to separate business policy from the UI, database, and frameworks; and to design entities, use cases, boundaries, adapters, composition roots, and dependency tests so the system is easy to change.

### Learning Objectives

After this lesson, learners can:

1. Distinguish the roles of a framework, library, driver, ORM, and SDK.
2. Explain why **runtime calls pointing inward** do not mean **source code dependencies pointing outward**.
3. Place use case, repository/gateway, authentication, and notification contracts on the side that owns the need.
4. Map requests, ORM results, and SDK responses into application data types.
5. Wire frameworks, drivers, ORMs, and SDKs at the composition root.
6. Control transactions, infrastructure errors, retries, and post-commit events without bringing SDKs into the domain.
7. Write unit tests, adapter contract tests, architecture tests, and integration tests.
8. Choose abstractions with real value, without turning Clean Architecture into a mechanical system of wrappers.

The IDs, statuses, and approval rules in the examples are **pedagogical assumptions**, not automatically the policies of every learning platform.

## 2. How do frameworks, drivers, ORMs, and SDKs differ?

| Term | Typical role | Tool examples | Where it should appear |
| --- | --- | --- | --- |
| **Framework** | Controls lifecycle and invokes application code via its own mechanisms | HTTP framework, DI container, job scheduler | Bootstrap, inbound adapter, framework-specific decorator |
| **Library** | Set of functions/types actively called by application code | Parser, validator, date formatter | Where appropriate based on stability and meaning |
| **Driver** | Connects/communicates directly with a DB system or protocol | PostgreSQL driver, JDBC driver | Persistence/infrastructure adapter |
| **ORM** | Object–relational mapping, identity map, change tracking, query APIs | JPA/Hibernate, Prisma, TypeORM | Persistence adapter, not the domain by default |
| **SDK** | API client/utilities for a vendor's service | Cloud storage SDK, payment/email client | Outbound adapter |
| **Application port** | Contract required by a use case, in the application's language | `EnrollmentRepository`, `NotificationGateway` | Application/domain depending on ownership |
| **Adapter** | Implements/translates between a port and a technology | HTTP controller, SQL adapter, email adapter | Interface Adapters / Infrastructure |
| **Composition root** | Instantiates objects, configures, and wires dependencies | Server bootstrap, worker bootstrap | Outer ring |

These terms are **not absolute classifications**. An SDK can also contain a framework; an ORM can own connection pooling; a web framework can integrate DI and transaction management. What matters is identifying **which boundary the tool's data types and control flow have crossed**.

For example, using a stable math library in the domain does not necessarily violate the principle. A more serious problem is when the domain depends on **lifecycle, network errors, ORM entities, transaction semantics, or a specific vendor's API** to execute business rules.

## 3. A framework is a tool that calls our code, not the designer of business logic

A useful distinction between a framework and a library is **inversion of control**:

- With a library, code typically calls functions: `normalize(input)`, `parse(value)`.
- With a framework, code registers callbacks, decorators, or handlers so the **framework calls back** when an HTTP request, broker message, cron trigger, or transaction event arrives.

Example of HTTP framework orchestration:

~~~text
HTTP Server
   -> Framework Router
   -> Authentication Middleware
   -> Controller Handler
   -> ApproveEnrollment Use Case
   -> Application Result
   -> HTTP Presenter
~~~

The framework decides how to start the server, resolve routes, configure middleware, and serialize HTTP responses. It **does not decide** who is allowed to approve, which Enrollment is valid, or whether an Enrollment can be approved a second time.

### Two kinds of "inversion" not to confuse

**Inversion of control at runtime:** the framework calls the controller via a callback.

**Dependency inversion in code structure:** the adapter knows the use case/port, while the use case does not know the adapter's implementation. The two mechanisms are related, yet **not identical**.

A framework can call into a controller from the outside while the inner source code still **does not import the framework**.

## 4. Dependency Rule: source code dependencies must point inward

~~~mermaid
flowchart LR
    subgraph OUT["Outer ring: Frameworks / Drivers / SDKs"]
      WEB["HTTP framework"]
      WORKER["Message SDK"]
      DB["Database driver / ORM"]
      MAIL["Email SDK"]
    end
    subgraph AD["Interface Adapters"]
      CTRL["HTTP Controller"]
      CONSUMER["Message Consumer"]
      SQLAD["Enrollment Persistence Adapter"]
      ACCESSAD["Authorization Adapter"]
      EMAILAD["Notification Adapter"]
    end
    subgraph APP["Application"]
      UC["ApproveEnrollment"]
      NOTIUC["SendApprovalNotification"]
      PORT["EnrollmentRepository Port"]
      AUTH["ApproverAccess Port"]
      NOTIF["NotificationGateway Port"]
    end
    DOM["Enrollment Domain Aggregate"]
    WEB --> CTRL
    WORKER --> CONSUMER
    CTRL --> UC
    CONSUMER --> UC
    UC --> DOM
    UC --> PORT
    UC --> AUTH
    NOTIUC --> NOTIF
    DB --> SQLAD
    MAIL --> EMAILAD
    SQLAD -.->|"implements"| PORT
    ACCESSAD -.->|"implements"| AUTH
    EMAILAD -.->|"implements"| NOTIF
~~~

The diagram depicts structural relationships: the authorization adapter implements `ApproverAccess`, while the email adapter implements `NotificationGateway` for a **separate notification use case**. Do not wire the email adapter into the authorization port or call the email SDK directly from `ApproveEnrollment`. The dashed lines indicate that adapters implement interfaces owned by the application, without reversing the core's dependency direction.

### Allowed dependency rules

~~~text
adapters/http          -> application/use-cases + application/contracts
adapters/messaging     -> application/contracts
adapters/postgres      -> application/ports + domain
adapters/notification  -> application/ports
application            -> domain + application ports
bootstrap              -> application + adapter implementations
domain                 -> pure language/runtime concepts
~~~

### Dependencies to avoid

~~~text
domain                 -> Spring / Express / NestJS
domain                 -> Prisma / Hibernate / PostgreSQL driver
application/use-cases  -> HTTP Request / response object
application/use-cases  -> Email provider SDK / cloud client
application            -> infrastructure concrete repository
application/ports      -> ORM model / external SDK response
~~~

**The core point:** data and runtime calls can flow in both directions, but the **source dependency** of inner rings never points outward. If `ApproveEnrollment` imports `PrismaClient`, switching the ORM forces changes to the use case even when the approval policy has not changed.

## 5. Why protect policy from volatile details?

Let us list the reasons software changes:

| Source of change | Example | Should affect |
| --- | --- | --- |
| **Business logic** | An enrollment may only be approved once | Domain entity, use case, policy tests |
| **Inbound protocol** | REST moves to GraphQL or adds a CLI | Inbound adapter and presenter |
| **Storage schema** | Splitting tables, changing to JSONB type | Persistence adapter, mapper/migration |
| **ORM/driver** | Changing query API, connection handling | Persistence adapter/composition root |
| **Vendor** | Email SDK changes, webhook has a different format | Outbound adapter |
| **Deployment/operations** | Changing secrets, timeouts, broker endpoint | Bootstrap/config/operations |
| **Testing** | Using an in-memory fake instead of a DB to test use cases | Test fake/contract |
| **Cross-cutting concerns** | Logging, tracing, metric backend | Middleware/decorator/telemetry adapter |

The goal is not **never modifying inner rings**. If business rules genuinely change, policy must change and have new tests. The goal is that **tool changes do not accidentally alter business logic**.

Good architectural evidence: swapping the web framework without editing `Enrollment.approve()` and `ApproveEnrollment.execute()`. If switching databases forces updates to `approve()` behavior, check whether policy has been buried inside SQL/ORM lifecycle hooks.

## 6. End-to-end example: approving a course enrollment

Assume simple rules:

- An Enrollment has an ID, Course ID, Student ID, and status `PENDING` or `APPROVED`.
- Only from `PENDING` can it transition to `APPROVED`.
- The actor must have permission to approve Enrollments belonging to that course.
- Two concurrent requests must not both approve from a stale snapshot.
- Only emit the `EnrollmentApproved` event for a committed transition.
- HTTP status codes, CLI output, and broker ACKs do not belong in the domain.

Desired flow:

~~~mermaid
sequenceDiagram
    participant A as HTTP/CLI/Consumer Adapter
    participant U as ApproveEnrollment
    participant R as EnrollmentRepository Port
    participant P as ApproverAccess Port
    participant D as Enrollment Domain
    A->>U: execute(actorId, enrollmentId)
    U->>R: load(enrollmentId)
    R-->>U: aggregate + version
    U->>P: canApprove(actorId, courseId)
    P-->>U: allowed / denied
    U->>D: approveAt(now)
    D-->>U: updated aggregate
    U->>R: saveApprovedIfVersionMatches
    R-->>U: saved / conflict
    U-->>A: application result
~~~

**Security warning:** the adapter must verify the actor's identity before calling the use case. Still, the use case must enforce **authorization for the action**; do not delegate all business permissions to an HTTP middleware because one day the use case may be invoked from a CLI or message consumer.

## 7. A domain entity that knows nothing of frameworks or ORMs

Use plain TypeScript to model an `Enrollment`. Here the entity is immutable: changes return a new instance so tests and version management are easy to observe.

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

export class EnrollmentRuleError extends Error {
  constructor(public readonly code: string) {
    super(code);
    this.name = "EnrollmentRuleError";
  }
}

function validId(raw: unknown, prefix: string): raw is string {
  return typeof raw === "string" &&
    new RegExp("^" + prefix + "[a-z0-9]+(?:-[a-z0-9]+)*$")
      .test(raw);
}

export class Enrollment {
  private constructor(
    private readonly state: EnrollmentSnapshot
  ) {
    Object.freeze(this.state);
    Object.freeze(this);
  }

  static restore(raw: EnrollmentSnapshot): Enrollment {
    if (
      !validId(raw.id, "enr-") ||
      !validId(raw.courseId, "course-") ||
      !validId(raw.studentId, "student-")
    ) {
      throw new EnrollmentRuleError("INVALID_ID");
    }
    if (
      raw.status !== "PENDING" &&
      raw.status !== "APPROVED"
    ) {
      throw new EnrollmentRuleError("INVALID_STATUS");
    }
    if (raw.status === "PENDING" && raw.approvedAtMs !== null) {
      throw new EnrollmentRuleError("INVALID_PENDING_STATE");
    }
    if (
      raw.status === "APPROVED" &&
      (typeof raw.approvedAtMs !== "number" ||
        !Number.isSafeInteger(raw.approvedAtMs) ||
        raw.approvedAtMs < 0)
    ) {
      throw new EnrollmentRuleError("INVALID_APPROVED_STATE");
    }
    return new Enrollment({ ...raw });
  }

  get id(): string { return this.state.id; }
  get courseId(): string { return this.state.courseId; }
  get status(): EnrollmentStatus { return this.state.status; }

  approveAt(nowMs: number): Enrollment {
    if (this.state.status !== "PENDING") {
      throw new EnrollmentRuleError("ALREADY_APPROVED");
    }
    if (!Number.isSafeInteger(nowMs) || nowMs < 0) {
      throw new EnrollmentRuleError("INVALID_TIME");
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

Domain policies enforced:

- No public `status` setter.
- Disallows restoring `PENDING` while having `approvedAtMs`.
- Disallows `APPROVED` without a valid timestamp.
- Disallows approving a second time.
- No `@Entity`, `Prisma.Enrollment`, `EntityManager`, `HTTPError`, or SDK.

**Limitation of the example:** `restore` declares a static `EnrollmentSnapshot` parameter while checking some invariants at runtime. In production, data from a database/API should be parsed from `unknown` at the adapter and/or a domain factory accepting `unknown` with comprehensive shape validation. A TypeScript cast `as EnrollmentSnapshot` does **not** replace runtime validation.

## 8. Application contracts describe needs, not technology

Repository port:

~~~typescript
// application/ports/enrollment-repository.ts
import type { Enrollment } from "../../domain/enrollment";

export type LoadedEnrollment = Readonly<{
  entity: Enrollment;
  version: number;
}>;

export type SaveApprovedOutcome =
  | { kind: "saved"; enrollmentId: string; version: number }
  | { kind: "conflict" };

export interface EnrollmentRepository {
  load(id: string): Promise<LoadedEnrollment | null>;

  /**
   * If saved:
   * - persist approved state only when version matches;
   * - increment version atomically;
   * - record EnrollmentApproved event in same DB transaction.
   * Conflict means no state/event change.
   * Technical errors must not masquerade as not-found.
   */
  saveApprovedIfVersionMatches(input: {
    updated: Enrollment;
    expectedVersion: number;
  }): Promise<SaveApprovedOutcome>;
}
~~~

Authorization port:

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

**Why does the write contract mention an outbox?** Because reliable event emission is an application commitment. The adapter can use an outbox in the same database transaction, while the application **does not know the outbox schema or the broker SDK**.

The port does not return `Prisma.EnrollmentGetPayload`, `QueryResult<Row>`, `HttpResponse`, or `SendEmailResponse`. It returns the outcomes the use case needs to reason about.

A repository that merely exposes `create()`/`findAll()`/`update()` with the exact same signatures as an ORM easily becomes a **meaningless wrapper**. An interface is useful when it describes the version conditions, idempotency, invariants, and outcomes the use case relies on.

## 9. Use cases receive ports and domain objects, not SDK clients

~~~typescript
// application/use-cases/approve-enrollment.ts
import { EnrollmentRuleError } from
  "../../domain/enrollment";
import type {
  EnrollmentRepository
} from "../ports/enrollment-repository";
import type {
  ApproverAccess, Clock
} from "../ports/approver-access";

export type ApproveEnrollmentCommand = Readonly<{
  actorId: string;
  enrollmentId: string;
}>;

export type ApproveEnrollmentResult =
  | { kind: "approved"; enrollmentId: string; version: number }
  | { kind: "not-found" }
  | { kind: "not-authorized" }
  | { kind: "invalid-transition" }
  | { kind: "conflict" };

export class ApproveEnrollment {
  constructor(
    private readonly enrollments: EnrollmentRepository,
    private readonly approvers: ApproverAccess,
    private readonly clock: Clock
  ) {}

  async execute(
    input: ApproveEnrollmentCommand
  ): Promise<ApproveEnrollmentResult> {
    if (
      !input.actorId.trim() ||
      !input.enrollmentId.trim()
    ) {
      throw new Error("INVALID_COMMAND");
    }

    const loaded = await this.enrollments.load(input.enrollmentId);
    if (!loaded) {
      return { kind: "not-found" };
    }

    const allowed = await this.approvers.canApprove({
      actorId: input.actorId,
      courseId: loaded.entity.courseId
    });
    if (!allowed) {
      return { kind: "not-authorized" };
    }

    let approved;
    try {
      approved = loaded.entity.approveAt(
        this.clock.nowMs()
      );
    } catch (error) {
      if (
        error instanceof EnrollmentRuleError &&
        error.code === "ALREADY_APPROVED"
      ) {
        return { kind: "invalid-transition" };
      }
      throw error;
    }

    const persisted =
      await this.enrollments.saveApprovedIfVersionMatches({
        updated: approved,
        expectedVersion: loaded.version
      });

    return persisted.kind === "saved"
      ? {
          kind: "approved",
          enrollmentId: persisted.enrollmentId,
          version: persisted.version
        }
      : { kind: "conflict" };
  }
}
~~~

In this class:

- There are no `Request`, `Response`, `PrismaClient`, or provider SDK types.
- There are no SQL statements or `@Transactional` annotations.
- The outcome is modeled as a **discriminated union** with application-level meaning.
- Permission checks live in the use case, not confined to HTTP middleware.
- SQL/connection errors are infrastructure errors and are never silently turned into `not-found`.

**Note:** the repository checking the version and recording the event in the same transaction is a **design requirement**, not guaranteed by a TypeScript interface alone. Contract/integration tests on the implementation are required.

## 10. Distinguishing inbound adapters from use cases

An inbound adapter translates the **inbound channel's** data shape into a command and converts the application result into protocol output. For example:

| Channel | Raw input | Where does trusted actor come from? | Channel-specific output |
| --- | --- | --- | --- |
| HTTP | Route params, JSON, headers | Verified middleware/session/JWT | HTTP status + JSON |
| CLI | Arguments/flags | Verified CLI login/credential | Exit code + stdout/stderr |
| Message consumer | Payload + delivery metadata | Verified producer + actor binding | Outcome + ACK/retry/DLQ |
| Scheduled job | Job definition + scheduler metadata | Service identity/policy | Job status/telemetry |

If the CLI and HTTP both trigger **the same approval goal with the same permissions**, they can call the same `ApproveEnrollment.execute`. If an automated approval job has no human user actor and requires a different policy, do not fabricate an `actorId` just to force sharing the same use case.

**Reusing a use case does not mean every channel must share the same authentication mechanism or technical error handling.**

## 11. HTTP controller: translating protocol into command

The HTTP adapter can avoid direct coupling to Express types so the mapper is easy to unit test; framework binding sits in a thin outer layer.

~~~typescript
// adapters/http/approve-controller.ts
import type {
  ApproveEnrollment,
  ApproveEnrollmentResult
} from "../../application/use-cases/approve-enrollment";

export type HttpRequestData = Readonly<{
  enrollmentIdParam: unknown;
  authenticatedActorId: string | null;
}>;

export type HttpReply = Readonly<{
  status: number;
  body: Record<string, unknown>;
}>;

function present(result: ApproveEnrollmentResult): HttpReply {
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
      return { status: 409, body: { code: "INVALID_TRANSITION" } };
    case "conflict":
      return { status: 409, body: { code: "STALE_VERSION" } };
  }
}

export async function postApproveEnrollment(
  raw: HttpRequestData,
  useCase: Pick<ApproveEnrollment, "execute">
): Promise<HttpReply> {
  if (!raw.authenticatedActorId) {
    return {
      status: 401,
      body: { code: "UNAUTHENTICATED" }
    };
  }
  if (
    typeof raw.enrollmentIdParam !== "string" ||
    !/^enr-[a-z0-9]+(?:-[a-z0-9]+)*$/.test(
      raw.enrollmentIdParam
    )
  ) {
    return {
      status: 400,
      body: { code: "INVALID_ID" }
    };
  }

  return present(await useCase.execute({
    actorId: raw.authenticatedActorId,
    enrollmentId: raw.enrollmentIdParam
  }));
}
~~~

HTTP status codes are a presenter/API contract decision, **not a domain rule**. The framework handler extracts route params, retrieves the actor **from verified middleware**, calls the controller function, and writes the status/body.

A production adapter also needs a global error handler for infrastructure errors, timeouts, and tracing. Never include raw driver errors, stack traces, or database constraint names in public responses.

## 12. Paper-thin framework binding: Express example

A real framework has its own router API and middleware. The code below illustrates where the **framework is permitted to appear**:

~~~typescript
// adapters/http/express-bindings.ts (illustrative)
import { Router } from "express";
import type { ApproveEnrollment } from
  "../../application/use-cases/approve-enrollment";
import { postApproveEnrollment } from
  "./approve-controller";

export function approvalRouter(
  useCase: ApproveEnrollment
): Router {
  const router = Router();

  // Requires auth middleware to run before this router.
  router.post("/:enrollmentId/approve", async (req, res, next) => {
    try {
      const actor = res.locals.authenticatedActorId;
      const reply = await postApproveEnrollment({
        enrollmentIdParam: req.params.enrollmentId,
        authenticatedActorId:
          typeof actor === "string" ? actor : null
      }, useCase);

      res.status(reply.status).json(reply.body);
    } catch (error) {
      next(error);
    }
  });

  return router;
}
~~~

The example uses common Express APIs, **not tied to a specific package version**. `res.locals.authenticatedActorId` must be set by credential-verifying middleware; never read a self-asserted `X-User-Id` header and treat it as trusted. Router/middleware wiring and error handlers must be integration-tested.

When switching from Express to another HTTP framework, the part that changes is the **framework binding**, not `Enrollment.approveAt`, `ApproveEnrollment.execute`, or the repository contract.

### Framework annotations/decorators are not inherently bad

A NestJS or Java/Spring controller using `@Controller`, `@PostMapping`, `@Injectable` **in the outer ring** is reasonable. What is wrong is forcing domain entities or application policies to depend on framework decorators just so the controller can work.

## 13. Drivers and ORMs live in the persistence adapter

A **driver** performs low-level communication with the DB: opening connections, sending SQL/parameters, returning rows and driver errors.

An **ORM** adds mapping and lifecycle: object models, identity map, tracking, relation loading, migrations, or query APIs depending on the tool.

Both options serve **the same application requirements** but have different implementations:

~~~text
ApproveEnrollment
       |
       v
EnrollmentRepository port
       |
       +-- Postgres SQL adapter -> driver -> PostgreSQL
       |
       +-- ORM adapter -> ORM -> DB driver -> PostgreSQL
       |
       +-- Test fake -> in-memory state
~~~

The application must not know which implementation is wired. Yet **adapter substitutability is not just compiling cleanly**: SQL and ORM adapters must preserve the same semantics for version checks, domain restoration, outbox writes, transactions, and infrastructure errors.

### A design rule

Do not rush to create a `GenericDbClient` interface and let the use case call `query(sql)`. That merely **renames the SQL mechanism** while still making the application aware of schemas/queries. A port should describe **what needs to be done in business terms**, not the driver's language.

## 14. SQL schema and mapping: the database does not define the domain

Illustrative schema for `Enrollment` and outbox:

~~~sql
CREATE TABLE enrollments (
  enrollment_id TEXT PRIMARY KEY,
  course_id TEXT NOT NULL,
  student_id TEXT NOT NULL,
  status TEXT NOT NULL
    CHECK (status IN ('PENDING', 'APPROVED')),
  approved_at_ms BIGINT,
  version BIGINT NOT NULL DEFAULT 1 CHECK (version >= 1),
  CONSTRAINT ck_approval_state CHECK (
    (status = 'PENDING' AND approved_at_ms IS NULL)
    OR
    (status = 'APPROVED' AND approved_at_ms IS NOT NULL
      AND approved_at_ms >= 0)
  )
);

CREATE TABLE outbox_events (
  event_id TEXT PRIMARY KEY,
  aggregate_id TEXT NOT NULL,
  event_type TEXT NOT NULL,
  payload_json JSONB NOT NULL,
  created_at_ms BIGINT NOT NULL
);
~~~

The schema is **a data integrity layer**. It does not know who has permission to approve or new rules such as "an administrator may not approve their own enrollment." Those policies belong to the domain/application.

**Note:** using `BIGINT` for epoch milliseconds is an illustrative technical choice. Drivers may return large numbers as strings to avoid precision loss in JavaScript. The adapter must validate and convert safely; do not cast raw rows to a domain entity via `as Enrollment` and bypass validation.

## 15. SQL adapter: restoring the domain aggregate from a row

A PostgreSQL adapter needs to know the driver/SQL, whereas `EnrollmentRepository` in the application does not. The code below uses a SQL client abstraction **defined inside the adapter region** solely to express query execution; do not assume it is a real library API.

~~~typescript
// adapters/postgres/sql-client.ts
export type QueryResult<T> = Readonly<{
  rows: readonly T[];
  rowCount: number;
}>;

export interface SqlConnection {
  query<T>(
    statement: string,
    parameters: readonly unknown[]
  ): Promise<QueryResult<T>>;
}

export interface SqlDatabase extends SqlConnection {
  /**
   * A single connection for the duration of the callback.
   * Resolves only after COMMIT succeeds;
   * rejects if callback throws or COMMIT fails.
   */
  transaction<T>(
    callback: (tx: SqlConnection) => Promise<T>
  ): Promise<T>;
}
~~~

**Do not** move this `SqlDatabase` into the application. It is an internal contract that lets the SQL adapter be wired to a concrete driver in infrastructure.

The mapper must validate data coming from the DB:

~~~typescript
// adapters/postgres/enrollment-row-mapper.ts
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

function safeInteger(raw: unknown): number {
  const value =
    typeof raw === "string" && /^[0-9]+$/.test(raw)
      ? Number(raw)
      : raw;

  if (
    typeof value !== "number" ||
    !Number.isSafeInteger(value) ||
    value < 0
  ) {
    throw new Error("INVALID_DB_INTEGER");
  }
  return value;
}

function dbId(raw: unknown): string {
  if (typeof raw !== "string" || raw.length === 0) {
    throw new Error("INVALID_DB_ID");
  }
  return raw;
}

export function rowToLoaded(
  row: EnrollmentRow
): LoadedEnrollment {
  const status = row.status;
  if (status !== "PENDING" && status !== "APPROVED") {
    throw new Error("INVALID_DB_STATUS");
  }

  const entity = Enrollment.restore({
    id: dbId(row.enrollment_id),
    courseId: dbId(row.course_id),
    studentId: dbId(row.student_id),
    status,
    approvedAtMs: row.approved_at_ms === null
      ? null
      : safeInteger(row.approved_at_ms)
  });

  const version = safeInteger(row.version);
  if (version < 1) {
    throw new Error("INVALID_DB_VERSION");
  }

  return { entity, version };
}
~~~

Invalid data in the DB must be treated as a **data quality/infrastructure error**, not silently turned into `null` (not found) or coerced to `PENDING` to keep processing. Mapping is where mismatches between the physical schema and domain invariants are caught.

When changing the ORM or driver, the mapper may need updates; **`Enrollment`'s factory and policies do not**.

## 16. SQL adapter: version check and outbox write in one commit

A SQL-based implementation of `EnrollmentRepository` lets us enforce two critical requirements:

- Only one approval command from a stale `PENDING`/version snapshot commits.
- Once approved, the `EnrollmentApproved` outbox event is recorded in the **same transaction**.

~~~typescript
// adapters/postgres/postgres-enrollment-repository.ts
import type {
  EnrollmentRepository,
  LoadedEnrollment,
  SaveApprovedOutcome
} from "../../application/ports/enrollment-repository";
import type { SqlDatabase } from "./sql-client";
import {
  rowToLoaded,
  type EnrollmentRow
} from "./enrollment-row-mapper";

export class PostgresEnrollmentRepository
  implements EnrollmentRepository {

  constructor(private readonly db: SqlDatabase) {}

  async load(id: string): Promise<LoadedEnrollment | null> {
    const found = await this.db.query<EnrollmentRow>(
      "SELECT enrollment_id, course_id, student_id, " +
      "status, approved_at_ms, version " +
      "FROM enrollments WHERE enrollment_id = $1",
      [id]
    );

    return found.rows[0]
      ? rowToLoaded(found.rows[0])
      : null;
  }

  async saveApprovedIfVersionMatches(input: {
    updated: import("../../domain/enrollment").Enrollment;
    expectedVersion: number;
  }): Promise<SaveApprovedOutcome> {
    const state = input.updated.toSnapshot();

    if (
      state.status !== "APPROVED" ||
      state.approvedAtMs === null
    ) {
      throw new Error("APPROVED_STATE_REQUIRED");
    }

    return this.db.transaction(async tx => {
      const updated = await tx.query<EnrollmentRow>(
        "UPDATE enrollments SET status = 'APPROVED', " +
        "approved_at_ms = $3, version = version + 1 " +
        "WHERE enrollment_id = $1 AND version = $2 " +
        "AND status = 'PENDING' " +
        "RETURNING enrollment_id, course_id, student_id, " +
        "status, approved_at_ms, version",
        [state.id, input.expectedVersion, state.approvedAtMs]
      );

      if (updated.rowCount !== 1) {
        // Do not record an event for stale state/version.
        return { kind: "conflict" };
      }

      const saved = rowToLoaded(updated.rows[0]);

      await tx.query(
        "INSERT INTO outbox_events " +
        "(event_id, aggregate_id, event_type, " +
        "payload_json, created_at_ms) " +
        "VALUES ($1, $2, $3, $4::jsonb, $5)",
        [
          "evt-approval-" + state.id,
          state.id,
          "EnrollmentApproved",
          JSON.stringify({
            enrollmentId: state.id,
            courseId: state.courseId,
            studentId: state.studentId
          }),
          state.approvedAtMs
        ]
      );

      return {
        kind: "saved",
        enrollmentId: state.id,
        version: saved.version
      };
    });
  }
}
~~~

This code is consistent with the earlier types, yet still requires a **real `SqlDatabase.transaction` implementation**, error mapping, connection pooling, retry policy, and contract/integration tests. The ID `evt-approval-<enrollmentId>` assumes **one approval event per Enrollment**; if the domain allows multiple approvals across different cycles, the event ID must include an attempt/transition ID.

### Three distinct layers of protection

1. **Domain:** `approveAt()` prevents invalid transitions.
2. **Database adapter:** `WHERE status = 'PENDING' AND version = expected` prevents stale snapshots from overwriting.
3. **Transaction:** the UPDATE and outbox INSERT either commit together or roll back together.

Operational optimizations must not bypass those safeguards. An alternative ORM adapter must preserve these postconditions, whether using dirty checking, explicit updates, or a Unit of Work.

### Do not turn SQL driver errors into arbitrary business outcomes

- `0 rows updated` is `conflict` under this contract.
- Connection loss is a technical error, **never** return `not-found`.
- Specific constraint names can be classified in the adapter; never expose raw SQL errors over HTTP.
- If the connection drops right at commit, it may be unknown whether the transaction committed; **do not guess** by returning `conflict` arbitrarily.

## 17. Switching from a SQL driver to an ORM: keep the contract, swap the mechanism

An ORM can reduce mapping, query, and lifecycle boilerplate; however, do not force the application to use `Prisma.Enrollment` or JPA `EntityManager` types.

An ORM adapter must perform:

~~~text
EnrollmentRepository.load(id)
    -> ORM findUnique / query
    -> verify raw data and hydrate Enrollment aggregate
    -> return { entity, version }

EnrollmentRepository.saveApprovedIfVersionMatches(...)
    -> ORM transaction
    -> conditional update (status + expectedVersion)
    -> insert outbox event in same transaction
    -> map saved/conflict or raise technical error
~~~

**Not all ORMs share the same API**: Prisma, Hibernate, Sequelize, and TypeORM differ in transaction clients, dirty checking, entity lifecycles, and concurrency controls. The application contract stays the same; the adapter must choose the proper API and transaction semantics supported by the specific ORM.

### Watch out for ORM entities crossing boundaries

~~~typescript
// WRONG when placed in application:
async execute(record: PrismaEnrollment): Promise<void> {
  record.status = "APPROVED";
  await prisma.enrollment.update(/* ... */);
}
~~~

Risks: domain policy collapses into column assignments; changing the ORM forces edits to the use case; tests have to fake the provider. Worse, an ORM might flush or cascade unintended changes.

### Mapping separates physical representation from meaning

- The DB has column `approved_at_ms`; the domain uses `approvedAtMs`.
- The DB has specific enums/strings; the domain uses validated states.
- The DB has `version` for concurrency; the domain does not necessarily need to know that metadata.
- The DB has foreign keys, joins, and normalized tables; the application only needs aggregates and results.

**An ORM can be a great tool**, provided it does not dictate business invariants via implicit side effects without tests.

## 18. ORM lifecycle, cascades, and lazy loading belong to the adapter

For example, JPA/Hibernate has **managed/detached entities**, dirty checking, flush, cascade, and lazy loading. Those mechanisms are not part of `Enrollment.approveAt()`'s domain contract.

- Mutating a **managed JPA entity** can trigger an UPDATE on flush even without an explicit `save` call.
- `CascadeType.REMOVE` can propagate deletions from parent to child if declared in the mapping.
- `orphanRemoval` can delete a child when removed from an association.
- `FetchType.LAZY` can cause N+1 queries or fail once the persistence context closes.
- `flush` sends SQL within the transaction, which **does not mean commit**.

### Anti-pattern: ORM driving business logic

~~~java
// Boundary VIOLATION if it appears in domain/use case.
@Entity
class Enrollment {
    @ManyToOne(cascade = CascadeType.REMOVE)
    Student student; // Deleting an enrollment could delete the Student.
}
~~~

An Enrollment typically **does not own the lifecycle** of a Student. Cascading REMOVE from Enrollment to Student can delete learner data unintentionally.

A JPA adapter can separate `EnrollmentRow`/`StudentRow` and persist only an appropriate domain `Enrollment`. If a project deliberately shares a single domain/JPA model, that is an acceptable trade-off in a simple system, provided the team acknowledges **the framework dependency and the risk of lifecycle semantics leaking into the domain**.

## 19. Transaction manager: the framework executes, it does not choose postconditions

A use case may require `saveApprovedIfVersionMatches` to commit both state and outbox. There are two common approaches:

- **Transaction inside the gateway:** like `PostgresEnrollmentRepository` above; a single port operation encapsulates an atomic set.
- **Transaction decorator/Unit of Work:** the application use case calls ports that must share a boundary; bootstrap/adapters open a real transaction wrapping those calls.

In Java/Spring, you can use a **transactional decorator in the outer ring**:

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
    public ApproveEnrollmentResult execute(
        ApproveEnrollmentCommand command
    ) {
        return useCase.execute(command);
    }
}
~~~

This is a **Spring/Java sketch** using application classes of the same name implemented in Java; it does not directly import the TypeScript classes from earlier examples. In a real Java project, domain/application must define the corresponding types.

### Traps when mistaking a transaction annotation for a contract

| Situation | Possible consequence |
| --- | --- |
| Spring `@Transactional` on a method called internally via `this` | Proxy mode usually does not intercept self-invocation |
| `REQUIRES_NEW` inside a step that must roll back together | Inner commit can persist even when the outer transaction rolls back |
| Catching an exception after writes and returning a rejected result | Outer transaction may partially commit if not marked rollback-only |
| Sending email inside a transaction | Email does not roll back; holds locks for a long time |
| `flush` succeeds, then emitting an event | The subsequent commit can still fail |
| Two datasources not sharing a transaction manager | One annotation does not create cross-DB atomicity |
| Checked exceptions under default rollback rules | Spring may not roll back unless configured |

Frameworks provide powerful mechanisms, but **deciding which changes must roll back together must still be defined by business semantics**.

## 20. External SDKs: translating vendor responses into application results

Suppose that after an Enrollment is approved, the system must send an email. The approval use case **should not** call the provider SDK directly inside the DB transaction. A post-commit handler reads the event from the broker/outbox and calls a `NotificationGateway`.

~~~typescript
// application/ports/notification-gateway.ts
export type NotificationCommand = Readonly<{
  eventId: string;
  recipientStudentId: string;
  courseId: string;
  template: "ENROLLMENT_APPROVED";
}>;

export type NotificationOutcome =
  | { kind: "accepted"; providerReference: string }
  | { kind: "permanent-rejection"; code: string };

export interface NotificationGateway {
  submit(
    command: NotificationCommand
  ): Promise<NotificationOutcome>;
}
~~~

**Why use `accepted` instead of `delivered`?** Many providers only confirm that they **accepted the send request**, not that the recipient received it in their inbox. The contract must not promise stronger guarantees than the external API provides.

### Adapter translating between SDK and port

~~~typescript
// adapters/notification/provider-notification-adapter.ts
import type {
  NotificationGateway,
  NotificationCommand,
  NotificationOutcome
} from "../../application/ports/notification-gateway";

// The following interface represents a concrete SDK in the adapter region,
// not the API of a real vendor.
export interface EmailSdkClient {
  enqueue(input: {
    externalId: string;
    to: string;
    templateId: string;
    variables: Record<string, string>;
  }): Promise<{
    id: string;
    status: "QUEUED" | "REJECTED";
    rejectionCode?: string;
  }>;
}

export interface StudentContactReader {
  emailAddressFor(studentId: string): Promise<string | null>;
}

export class ProviderNotificationAdapter
  implements NotificationGateway {

  constructor(
    private readonly sdk: EmailSdkClient,
    private readonly contacts: StudentContactReader
  ) {}

  async submit(
    command: NotificationCommand
  ): Promise<NotificationOutcome> {
    const email =
      await this.contacts.emailAddressFor(
        command.recipientStudentId
      );

    if (!email) {
      return {
        kind: "permanent-rejection",
        code: "NO_CONTACT"
      };
    }

    const result = await this.sdk.enqueue({
      externalId: command.eventId,
      to: email,
      templateId: "enrollment-approved-v1",
      variables: { courseId: command.courseId }
    });

    if (result.status === "REJECTED") {
      return {
        kind: "permanent-rejection",
        code: result.rejectionCode ?? "PROVIDER_REJECTED"
      };
    }

    return {
      kind: "accepted",
      providerReference: result.id
    };
  }
}
~~~

This is an illustrative adapter; `EmailSdkClient` is modeled as a separate interface **inside the adapter**, not reflecting any real provider's API. When integrating a real SDK, translation lives in the adapter/SDK binding. Do not put credential names, SDK error classes, or provider `templateId` fields into the application port unless the business domain needs them.

### Do not confuse swapping providers with changing business logic

If provider A returns `QUEUED` and provider B returns HTTP 202, both can be mapped to `accepted` if they share the same semantics. However, if provider B only records "request received" without guaranteeing enqueueing, the adapter and contract must be adjusted accordingly; **do not** claim equivalence just to keep a neat interface.

## 21. Authentication and authorization: two distinct responsibilities

- **Authentication:** verifying who the caller is via JWT, session, mTLS, CLI credentials, or signed messages.
- **Authorization:** checking whether the actor is allowed to perform the action on that specific resource.

Inbound adapters typically use middleware/SDKs to verify credentials and construct a **trusted actor context**. The application's `ApproverAccess.canApprove(actorId, courseId)` enforces the approval permission policy for that actor on the Course.

### Risks of relying solely on middleware

If a use case assumes "only the HTTP controller calls me, so middleware already checked permissions," a new CLI or message handler can bypass the rule. **Enforce business authorization in the use case**, while still verifying identity at every inbound channel.

### Authentication SDKs are also an adapter concern

- JWT parsers and identity SDKs belong in the inbound auth adapter.
- The application can receive an `AuthenticatedActor` or `ActorContext` verified under contract.
- The domain never receives raw bearer tokens, HTTP headers, or identity-provider-specific claim trees.
- When dynamic permissions must be checked, the use case calls the `ApproverAccess` port; its implementation may use a database or an external authorization SDK.

**Never trust** a self-asserted `actorId` field in a request or message unless it has been authenticated. Changing the identity provider must not force `Enrollment.approveAt()` to know token formats.

## 22. Cloud storage, search, and payment SDKs: the same principle

A learning platform may also use:

| Application need | Goal-oriented port | SDK/driver hidden inside adapter |
| --- | --- | --- |
| Store course materials | `CourseMaterialStore.saveArtifact` | Object storage SDK |
| Issue temporary download link | `MaterialAccess.issueDownload` | Signed URL API |
| Collect tuition payment | `PaymentGateway.authorize` | Payment provider SDK |
| Search content | `CourseSearch.searchPublished` | Search engine SDK |
| Send notifications | `NotificationGateway.submit` | Email/push SDK |
| Read system time | `Clock.nowMs` | Runtime clock |
| Generate IDs | `IdSource.next` | UUID/ULID library |
| Record telemetry | `Telemetry.record` or decorator | OpenTelemetry/vendor SDK |

**Do not create an interface for every SDK function.** A good port states "grant material download access for 15 minutes" or "authorize payment for an amount" if that is the business need, rather than copying `s3.putObject`/`stripe.paymentIntents.create` into the application.

### File storage path example

Do not let the domain return a fixed object storage key tied to a vendor's layout. Use a `MaterialId` value object and provider-independent `StoredMaterialRef` metadata. The adapter handles buckets/keys, encryption, ACLs, signed URLs, expiration, and error mapping.

If the application genuinely relies on a capability unique to provider A, do not hide it behind an interface pretending to be portable; document the **vendor-specific contract** and migration cost. Independence must be **truthful**, not just renamed data types.

## 23. Error taxonomy: framework exceptions are not business results

Errors can occur at different layers:

| Situation | Meaning | Correct outcome |
| --- | --- | --- |
| Enrollment is already `APPROVED` | Domain rejects state transition | `invalid-transition` |
| Actor lacks approval permission | Authorization | `not-authorized` |
| Enrollment ID does not exist | Application lookup | `not-found` |
| Version changed | Concurrency | `conflict` |
| Database timeout | Temporary infrastructure unavailability | Technical failure, retry policy |
| Database commit unknown | May or may not have written | Idempotency/reconciliation |
| Email provider rate limit | SDK dependency throttling | Backoff/retry in notification worker |
| Email permanently rejected | Provider/business contact issue | Permanent rejection + observability |
| Malformed HTTP body | Inbound validation | HTTP 400 or CLI input error |
| Broker redelivery | Delivery semantics | Idempotent processing and proper ACK |

A minimal taxonomy for outbound port failures:

~~~typescript
// application/errors/dependency-failure.ts
export class DependencyFailure extends Error {
  constructor(
    public readonly kind:
      | "TEMPORARY_UNAVAILABLE"
      | "UNKNOWN_COMMIT_RESULT"
      | "PERMANENT_DEPENDENCY_FAILURE"
  ) {
    super(kind);
    this.name = "DependencyFailure";
  }
}
~~~

The adapter translates driver/SDK errors into **meaningful** application forms, but must not catch every exception and throw `TEMPORARY_UNAVAILABLE`. A null-mapping bug or violated DB invariant may require alerting and fixing, not infinite retries.

Do not bring Stripe/Postgres/Prisma/Express error classes into the domain. HTTP users also do not need vendor error codes; the presenter returns safe API codes.

## 24. Where do retries, timeouts, and circuit breakers live?

Not all retries are the same:

- **HTTP inbound retry:** the client may resend on timeout.
- **Database transient retry:** an adapter/transaction decorator may retry a transaction failing with a serialization error if the operation is idempotent.
- **SDK HTTP retry:** the library may automatically retry 429/5xx responses.
- **Broker redelivery:** the consumer may receive the same message again.
- **Workflow retry:** a process manager resumes a step whose state is known.

If the SDK, adapter, use case, and controller all retry 3 times each, total requests can multiply exponentially. **Choose one primary retry coordinator**, defining a retry budget, timeouts, backoff, jitter, and idempotency keys.

### What does the application need to know?

The application may need to distinguish final outcomes and retryability based on business semantics. It **does not need to know** `AxiosError`, `ECONNRESET`, provider status 429, or connection pool settings.

### A safe example

Send notifications keyed by a stable `eventId`; if a worker retries after the provider may have received the request and the response was lost, the adapter uses the provider's idempotency key **if supported**, or maintains a separate ledger matching delivery semantics. Never claim exactly-once email delivery merely because a port was added.

## 25. Events, broker SDKs, and use cases should not share a lifecycle

A **command message** requests the application to perform an action; a **domain event** records a fact that has already occurred.

~~~json
{
  "messageType": "ApproveEnrollmentRequested",
  "messageId": "msg-10",
  "actorId": "manager-1",
  "enrollmentId": "enr-42"
}
~~~

~~~json
{
  "eventType": "EnrollmentApproved",
  "eventId": "evt-approval-enr-42",
  "enrollmentId": "enr-42"
}
~~~

**Do not** consume `EnrollmentApproved` and call `ApproveEnrollment.execute` to "reuse code"—that attempts to re-approve an action that already happened. An event consumer can invoke a different use case such as `SendApprovalNotification` or update a read projection.

The message SDK provides receive/ack/retry/offset commits; the consumer adapter translates verified payloads into application commands. The use case never receives `BrokerDelivery`.

### Ordering of ACK and outcome

A delivery should only be ACKed once the message has been **resolved** according to contract—either business success or a recorded terminal rejection. ACK does not mean approval succeeded. If the DB commits and the ACK is lost, the message may be redelivered, so the command handler must have appropriate **idempotency/duplicate-result semantics**.

**Specifically:** the current use case example returns `invalid-transition` if the Enrollment is already `APPROVED`. For a command consumer that needs to **preserve the original outcome on redelivery**, use an inbox/result ledger or a policy recording duplicate commands rather than assuming every `invalid-transition` means equivalent delivery success. That is a contract issue, not a reason to couple the use case to an SDK.

## 26. Logging, tracing, and metrics: observing without polluting the domain

An outer implementation can add logging/tracing/metrics via a decorator:

~~~typescript
// adapters/observability/observed-approver.ts
import type {
  ApproveEnrollment,
  ApproveEnrollmentCommand,
  ApproveEnrollmentResult
} from "../../application/use-cases/approve-enrollment";

export interface AppMetrics {
  recordOperation(input: {
    operation: string;
    outcome: string;
    durationMs: number;
  }): void;
}

export class ObservedApprover {
  constructor(
    private readonly inner: Pick<ApproveEnrollment, "execute">,
    private readonly metrics: AppMetrics,
    private readonly nowMs: () => number
  ) {}

  async execute(
    command: ApproveEnrollmentCommand
  ): Promise<ApproveEnrollmentResult> {
    const started = this.nowMs();
    try {
      const result = await this.inner.execute(command);
      this.metrics.recordOperation({
        operation: "ApproveEnrollment",
        outcome: result.kind,
        durationMs: this.nowMs() - started
      });
      return result;
    } catch (error) {
      this.metrics.recordOperation({
        operation: "ApproveEnrollment",
        outcome: "technical-error",
        durationMs: this.nowMs() - started
      });
      throw error;
    }
  }
}
~~~

The decorator can use a vendor telemetry SDK **in the outer ring**. `Enrollment.approveAt()` should not call `Sentry.captureException` or import the OpenTelemetry SDK just to perform a state transition.

### Data safety note

Never log bearer tokens, passwords, access keys, email bodies, or full learner objects. Trace/span IDs and correlation IDs can flow through request context/adapters; if the application truly needs business-meaningful auditing, model an explicit **audit event/policy** rather than conflating it with debug logs.

## 27. Configuration and secrets belong to the composition root/infrastructure

Frameworks help read environment variables, config files, and secret managers. The domain should not contain:

~~~typescript
// WRONG inside domain/usecase:
const database = process.env.DATABASE_URL;
const mailKey = process.env.EMAIL_API_KEY;
const client = new ExternalEmailSdk(mailKey);
~~~

Instead:

- Bootstrap reads and validates configuration.
- Creates driver/ORM clients or SDKs from configuration.
- Instantiates persistence/notification adapters.
- Injects adapters into use cases/ports.
- Ensures secrets never enter domain results or logs.

### Config contract at bootstrap

~~~typescript
// bootstrap/runtime-config.ts
export type RuntimeConfig = Readonly<{
  databaseUrl: string;
  httpPort: number;
  emailApiKey: string;
  emailEndpoint: string;
}>;

export function validateRuntimeConfig(
  raw: Record<string, string | undefined>
): RuntimeConfig {
  const url = raw.DATABASE_URL;
  const key = raw.EMAIL_API_KEY;
  const endpoint = raw.EMAIL_ENDPOINT;
  const port = Number(raw.HTTP_PORT ?? "8080");

  if (!url || !key || !endpoint ||
      !Number.isInteger(port) || port < 1 || port > 65535) {
    throw new Error("INVALID_RUNTIME_CONFIGURATION");
  }

  return {
    databaseUrl: url,
    emailApiKey: key,
    emailEndpoint: endpoint,
    httpPort: port
  };
}
~~~

This is minimal validation; it does not yet check URL schemes, TLS, credential scopes, or per-environment settings. There is no need to wrap these values in domain ports if they only serve to construct adapters.

**Security design:** separate secrets from public config, rotate credentials, use least-privilege accounts, and audit configuration changes at the operations layer. Clean Architecture facilitates swapping mechanisms, **it does not automatically guarantee security**.

## 28. Composition root assembles the application with concrete infrastructure

Once the domain and application only know ports, **who picks the concrete adapters?** The composition root in the outer ring.

~~~typescript
// bootstrap/build-approval-application.ts
import { ApproveEnrollment } from
  "../application/use-cases/approve-enrollment";
import type {
  ApproverAccess,
  Clock
} from "../application/ports/approver-access";
import { PostgresEnrollmentRepository } from
  "../adapters/postgres/postgres-enrollment-repository";
import type { SqlDatabase } from
  "../adapters/postgres/sql-client";
import { ObservedApprover } from
  "../adapters/observability/observed-approver";
import type { AppMetrics } from
  "../adapters/observability/observed-approver";

export type ApprovalDependencies = Readonly<{
  database: SqlDatabase;
  approvers: ApproverAccess;
  clock: Clock;
  metrics: AppMetrics;
}>;

export function buildApprovalApplication(
  deps: ApprovalDependencies
) {
  const enrollments =
    new PostgresEnrollmentRepository(deps.database);

  const approveEnrollment = new ApproveEnrollment(
    enrollments,
    deps.approvers,
    deps.clock
  );

  const observed = new ObservedApprover(
    approveEnrollment,
    deps.metrics,
    () => deps.clock.nowMs()
  );

  return { approveEnrollment: observed };
}
~~~

This wiring separates:

- **Decision:** requires `EnrollmentRepository`, `ApproverAccess`, `Clock`.
- **Selection:** uses `PostgresEnrollmentRepository` and a concrete authorizer implementation.
- **Cross-cutting:** measures metrics via a decorator.
- **Lifecycle:** creates/stops connection pools and SDK clients in bootstrap, not in the domain.

`SqlDatabase`, `ApproverAccess`, and `AppMetrics` need real implementations/configuration before running. This is a **sample composition root**, not a complete server.

### Configuring multiple entry points

~~~text
Web deployment
  -> bootstrap SQL connection + auth middleware
  -> buildApprovalApplication
  -> approvalRouter / HTTP presenter

CLI deployment
  -> bootstrap SQL connection + CLI identity
  -> buildApprovalApplication
  -> CLI formatter

Worker deployment
  -> bootstrap DB connection + message verifier
  -> buildApprovalApplication
  -> message consumer / ACK policy

Notification worker
  -> bootstrap event consumer + EmailSdkClient
  -> ProviderNotificationAdapter
  -> notification command handler
~~~

Three processes do not need to share the same **in-memory instance**. They can reuse the same classes and application contracts, with each process configuring dependencies at its deployment boundary.

### Is a DI framework required?

Not mandatory. The composition root can instantiate objects using `new`, factory functions, or a DI container. A container helps manage scopes and wiring as the system grows; **it is not a prerequisite for valid Clean Architecture**.

A misconfigured DI container can still inject an SDK directly into the domain; therefore, never treat "using dependency injection" as proof that the Dependency Rule is upheld.

## 29. CLI and message consumers can reuse the use case without knowing the HTTP framework

A CLI handler can call the same `approveEnrollment.execute`, differing only in argument parsing and result presentation:

~~~typescript
// adapters/cli/approve-command.ts
import type {
  ApproveEnrollmentCommand,
  ApproveEnrollmentResult
} from "../../application/use-cases/approve-enrollment";

export type ApprovalExecutor = Readonly<{
  execute(command: ApproveEnrollmentCommand):
    Promise<ApproveEnrollmentResult>;
}>;

export type CliResult = Readonly<{
  exitCode: number;
  stdout: string;
  stderr: string;
}>;

export async function runApproveCommand(
  args: readonly string[],
  actorIdFromVerifiedSession: string | null,
  executor: ApprovalExecutor
): Promise<CliResult> {
  if (!actorIdFromVerifiedSession) {
    return {
      exitCode: 3,
      stdout: "",
      stderr: "User is not authenticated"
    };
  }
  if (
    args.length !== 2 ||
    args[0] !== "--enrollment" ||
    !/^enr-[a-z0-9]+(?:-[a-z0-9]+)*$/.test(args[1] ?? "")
  ) {
    return {
      exitCode: 2,
      stdout: "",
      stderr: "Usage: approve --enrollment enr-42"
    };
  }

  const result = await executor.execute({
    actorId: actorIdFromVerifiedSession,
    enrollmentId: args[1]
  });

  if (result.kind === "approved") {
    return {
      exitCode: 0,
      stdout: "Approved " + result.enrollmentId,
      stderr: ""
    };
  }

  return {
    exitCode: result.kind === "not-authorized" ? 3 : 4,
    stdout: "",
    stderr: "Cannot approve: " + result.kind
  };
}
~~~

`process.argv`, `process.exitCode`, and terminal I/O belong only in the CLI entrypoint, not the use case. The exit codes are **illustrative CLI conventions**, not business policy.

### Message consumers have different responsibilities

A message SDK has delivery/offset/ACK, while the application has results:

~~~text
Raw broker delivery
  -> verify producer and actor binding
  -> decode + validate command schema
  -> ApproveEnrollment.execute
  -> map application result to terminal outcome / retry
  -> persist outcome if contract requires
  -> ACK/commit offset only after handling is durable
~~~

Broker redeliveries can cause a subsequent run to receive `invalid-transition` because the Enrollment was already approved on the first attempt. **Do not automatically treat that as success for that message** without an idempotency/result ledger proving it. An inbox stores `messageId`/payload fingerprint and terminal result if the producer needs the original outcome back.

Adding a message SDK is a change in the adapter/worker; there is no reason for `Enrollment.approveAt()` to import `DeliveryTag` or `KafkaMessage` types.

## 30. Pure domain unit tests: no framework or database startup

A practical benefit is **technology-independent domain tests**. They reflect business rules rather than how an ORM stores entities.

~~~typescript
// tests/domain/enrollment.test.ts
import { strict as assert } from "node:assert";
import { Enrollment } from "../../domain/enrollment";

const pending = Enrollment.restore({
  id: "enr-42",
  courseId: "course-9",
  studentId: "student-7",
  status: "PENDING",
  approvedAtMs: null
});

const approved = pending.approveAt(2000);

assert.equal(pending.status, "PENDING");
assert.equal(approved.status, "APPROVED");
assert.equal(approved.toSnapshot().approvedAtMs, 2000);

assert.throws(() => approved.approveAt(2100));
assert.throws(() => Enrollment.restore({
  id: "enr-43",
  courseId: "course-9",
  studentId: "student-7",
  status: "APPROVED",
  approvedAtMs: null
}));
~~~

This test needs no Express, Prisma, PostgreSQL, Spring, SMTP, or Internet. If you swap frameworks, **domain tests need no changes** unless policies genuinely change.

To be thorough, test invalid IDs, negative/non-integer timestamps, invalid states, and behavior when restoring malformed runtime data. Test data should follow domain contracts rather than hardcoding SQL schemas.

## 31. Use case unit tests: port fakes instead of SDK mocks

The use case needs `EnrollmentRepository` and `ApproverAccess`. Unit tests inject fakes directly.

~~~typescript
// tests/application/approve-enrollment.test.ts
import { strict as assert } from "node:assert";
import { Enrollment } from "../../domain/enrollment";
import { ApproveEnrollment } from
  "../../application/use-cases/approve-enrollment";
import type {
  EnrollmentRepository
} from "../../application/ports/enrollment-repository";

const calls: string[] = [];

const entity = Enrollment.restore({
  id: "enr-42",
  courseId: "course-9",
  studentId: "student-7",
  status: "PENDING",
  approvedAtMs: null
});

const repository: EnrollmentRepository = {
  async load(id) {
    calls.push("load:" + id);
    return { entity, version: 4 };
  },
  async saveApprovedIfVersionMatches(input) {
    calls.push("save:" + input.expectedVersion);
    assert.equal(input.updated.status, "APPROVED");
    assert.equal(input.updated.toSnapshot().approvedAtMs, 2000);
    return {
      kind: "saved",
      enrollmentId: "enr-42",
      version: 5
    };
  }
};

const useCase = new ApproveEnrollment(
  repository,
  {
    async canApprove(input) {
      calls.push("authorize:" + input.actorId);
      return input.actorId === "manager-1" &&
        input.courseId === "course-9";
    }
  },
  { nowMs: () => 2000 }
);

const result = await useCase.execute({
  actorId: "manager-1",
  enrollmentId: "enr-42"
});

assert.deepEqual(result, {
  kind: "approved",
  enrollmentId: "enr-42",
  version: 5
});
assert.deepEqual(calls, [
  "load:enr-42",
  "authorize:manager-1",
  "save:4"
]);
~~~

**What this test proves:** the use case orchestrates properly, invokes guards, and uses no direct SDKs. **What it does not prove:** that PostgreSQL actually updates versions atomically, commits the outbox alongside the transition, or handles connection timeouts properly. Separate integration/contract tests are needed.

### An authorization-guard test

~~~typescript
let writes = 0;

const deniedCase = new ApproveEnrollment(
  {
    async load() { return { entity, version: 4 }; },
    async saveApprovedIfVersionMatches() {
      writes += 1;
      throw new Error("MUST_NOT_WRITE");
    }
  },
  {
    async canApprove() { return false; }
  },
  { nowMs: () => 2000 }
);

assert.deepEqual(
  await deniedCase.execute({
    actorId: "student-7",
    enrollmentId: "enr-42"
  }),
  { kind: "not-authorized" }
);
assert.equal(writes, 0);
~~~

If permissions were checked only in the REST controller, this use case test could not exist; that is a sign of a weak boundary.

## 32. Adapter contract tests: every implementation must keep the same promise

Two adapters may both `implements EnrollmentRepository` in TypeScript yet behave differently. Write a contract test suite to verify:

| Contract | Expected across all implementations |
| --- | --- |
| `load(nonexistent)` | `null`, does not throw needlessly |
| `load(existing)` | Valid domain entity, accurate version |
| `save...` when expected version matches | `APPROVED` state committed, version incremented |
| Save from stale version snapshot | `conflict` and no state change |
| Save when entity is not `APPROVED` | Does not write; returns contract error |
| DB/data corruption | Signals error, does not fabricate invalid entity |
| Driver/ORM unavailable | Technical error, does not masquerade as `not-found` |
| Status written but outbox INSERT fails | Both roll back |
| Retry of committed request | Does not append a second approval event |

### Contract test fixture (illustrative skeleton)

~~~typescript
// tests/contracts/enrollment-repository.contract.ts
import { describe, it, beforeEach, afterEach }
  from "node:test";
import { strict as assert } from "node:assert";
import { Enrollment } from "../../domain/enrollment";
import type {
  EnrollmentRepository
} from "../../application/ports/enrollment-repository";

type Fixture = Readonly<{
  repository: EnrollmentRepository;
  seed: (enrollment: Enrollment, version: number) => Promise<void>;
  getCommitted: (id: string) => Promise<{
    status: string;
    version: number;
    outboxCount: number;
  } | null>;
  dispose: () => Promise<void>;
}>;

export function enrollmentRepositoryContract(
  name: string,
  createFixture: () => Promise<Fixture>
) {
  describe(name, () => {
    let fixture: Fixture;

    beforeEach(async () => {
      fixture = await createFixture();
    });

    afterEach(async () => {
      await fixture.dispose();
    });

    it("stale version must not be written", async () => {
      const pending = Enrollment.restore({
        id: "enr-42",
        courseId: "course-9",
        studentId: "student-7",
        status: "PENDING",
        approvedAtMs: null
      });
      await fixture.seed(pending, 4);

      const approved = pending.approveAt(2000);
      const result = await fixture.repository
        .saveApprovedIfVersionMatches({
          updated: approved,
          expectedVersion: 3
        });

      assert.deepEqual(result, { kind: "conflict" });
      assert.deepEqual(
        await fixture.getCommitted("enr-42"),
        { status: "PENDING", version: 4, outboxCount: 0 }
      );
    });
  });
}
~~~

This code is a **contract test skeleton**, without providing fixtures that create the database or test fakes. Each adapter provides its own fixture to seed data and clean up. For real infrastructure, tests must read committed state using an independent connection/transaction.

**Do not** treat an in-memory fake as proof of cross-process consistency. Fakes verify contract logic within a single process; driver/ORM adapters require integration/concurrency tests against a real database.

## 33. Persistence integration tests: transactions and ORM behavior must not be assumed

A SQL/ORM adapter can fail even when type-checks and fake tests are green. Cases to verify on real infrastructure:

~~~text
[ ] Load row -> Domain factory blocks invalid data.
[ ] APPROVED state + outbox event commit in the same transaction.
[ ] Outbox INSERT error -> Enrollment UPDATE rolls back.
[ ] Two approvals on same version -> only one commits.
[ ] Stale version -> conflict, no event written.
[ ] Deferred constraint/commit failure -> does not return saved.
[ ] Connection failure around COMMIT -> reconciliation/idempotency exists.
[ ] ORM-managed child updates -> root version matches contract.
[ ] Cascade / orphan removal does not delete beyond business intent.
[ ] No severe N+1 queries in query projections.
[ ] Driver returns BIGINT string -> mapper does not lose precision.
[ ] Pool/transaction connection is closed/returned after failure.
~~~

### Concurrency test with two connections

~~~typescript
// Integration test pseudocode.
const [a, b] = await Promise.all([
  repoOnConnectionA.saveApprovedIfVersionMatches({
    updated: approvedA,
    expectedVersion: 4
  }),
  repoOnConnectionB.saveApprovedIfVersionMatches({
    updated: approvedB,
    expectedVersion: 4
  })
]);

assert.equal(
  [a, b].filter(x => x.kind === "saved").length,
  1
);
assert.equal(
  [a, b].filter(x => x.kind === "conflict").length,
  1
);

// Read DB from a fresh connection:
// status APPROVED, version 5, exactly 1 outbox event.
~~~

The variables `repoOnConnectionA`, `repoOnConnectionB`, `approvedA`, and `approvedB` must be created in a real fixture. On a real database, concurrency tests need to run **with controlled timing** to catch races; `Promise.all` alone does not guarantee hitting every interleaving. Fault injection and repeated runs can improve confidence.

### An ORM is not just a SQL wrapper

When switching from SQL to an ORM, also verify:

- ORM lazy loading/query performance.
- Dirty checking and flush/commit timing.
- Enum/Date/decimal/BigInt mapping.
- Cascade DELETE, unique constraints, transaction isolation.
- Version guards and optimistic locking.
- Outbox events not being written in an independent transaction.

**Substitution principle:** the new adapter must preserve the semantic contract, not try to generate the exact same SQL queries.

## 34. Adapter tests for HTTP, CLI, and SDKs

Different adapters should have **dedicated mapping tests**.

### HTTP mapper test

~~~typescript
// tests/adapters/http-controller.test.ts
import { strict as assert } from "node:assert";
import { postApproveEnrollment } from
  "../../adapters/http/approve-controller";

let received: unknown = null;

const reply = await postApproveEnrollment(
  {
    enrollmentIdParam: "enr-42",
    authenticatedActorId: "manager-1"
  },
  {
    async execute(command) {
      received = command;
      return {
        kind: "approved",
        enrollmentId: "enr-42",
        version: 5
      };
    }
  }
);

assert.deepEqual(received, {
  actorId: "manager-1",
  enrollmentId: "enr-42"
});
assert.deepEqual(reply, {
  status: 200,
  body: {
    outcome: "approved",
    enrollmentId: "enr-42",
    version: 5
  }
});
~~~

Additional tests: missing actor -> 401 without calling use case, invalid ID -> 400, `not-authorized` -> 403, `conflict` -> 409, DB error -> handled by global error handler.

**Do not** test an Express router with a mock that merely asserts `res.status` was called while skipping whether auth middleware actually ran **before** the route. Router integration tests must prove middleware/handler ordering, body parsing, and error handling work properly.

### Notification SDK adapter test

~~~typescript
// tests/adapters/notification-adapter.test.ts
import { strict as assert } from "node:assert";
import { ProviderNotificationAdapter } from
  "../../adapters/notification/provider-notification-adapter";

let providerCall: unknown = null;

const notifier = new ProviderNotificationAdapter(
  {
    async enqueue(input) {
      providerCall = input;
      return { id: "provider-job-1", status: "QUEUED" };
    }
  },
  {
    async emailAddressFor() {
      return "student@example.test";
    }
  }
);

const outcome = await notifier.submit({
  eventId: "evt-approval-enr-42",
  recipientStudentId: "student-7",
  courseId: "course-9",
  template: "ENROLLMENT_APPROVED"
});

assert.deepEqual(outcome, {
  kind: "accepted",
  providerReference: "provider-job-1"
});
assert.deepEqual(providerCall, {
  externalId: "evt-approval-enr-42",
  to: "student@example.test",
  templateId: "enrollment-approved-v1",
  variables: { courseId: "course-9" }
});
~~~

This test verifies **mapping** between the application notification contract and the SDK adapter. It does not prove an actual email was sent or that the provider supports idempotency keys. That requires contract/integration tests against the provider's sandbox or appropriate fault-injection tests; avoid emailing real users from tests.

## 35. Architecture tests block inward-violating dependencies

Code reviews can easily miss a new import like `import { PrismaClient } from "@prisma/client"` in application code. Import-boundary linting or architecture testing can catch it.

### Rules to enforce

~~~text
domain/**
    MUST NOT import application/**
    MUST NOT import adapters/**, infrastructure/**, bootstrap/**
    MUST NOT import web framework / ORM / database driver / vendor SDK

application/**
    MAY import domain/**
    MUST NOT import adapters/**, infrastructure/**, bootstrap/**
    MUST NOT import HTTP Request, ORM models or provider SDK types

adapters/**
    MAY import application/**, domain/**
    MUST implement port contracts

bootstrap/**
    MAY import all layers to assemble dependencies
~~~

An ESLint-style configuration illustrating the idea (exact syntax depends on the project's linter version/setup):

~~~json
{
  "rules": {
    "no-restricted-imports": [
      "error",
      {
        "patterns": [
          {
            "group": [
              "**/adapters/**",
              "**/infrastructure/**",
              "**/bootstrap/**",
              "@prisma/client",
              "express"
            ],
            "message": "Do not import infrastructure into domain/application"
          }
        ]
      }
    ]
  }
}
~~~

This configuration applies only to **domain/application folders**, not identically to adapters/bootstrap (since adapters must import SDKs/drivers). The config snippet is a **sketch**, not sufficient on its own for a complete ESLint setup.

### Do not check folder names alone

A file placed in `domain` containing `@Entity` or direct SQL can still be wrong even without typical import paths. Architecture tests should be combined with code reviews, dependency graphs, and integration tests.

**Correct import structure alone does not guarantee behavior.** A SQL repository can uphold the Dependency Rule yet still drop outbox events on double commits. Both **structure and contracts** must be tested.

## 36. Strategy for swapping frameworks/ORMs/SDKs without rewriting business logic

Suppose the team wants to migrate from HTTP framework A to B and from one notification provider to another.

### Step 1 — Lock down current contracts

Document clearly:

- `ApproveEnrollment` command and application results.
- Authorization and transition rules.
- `EnrollmentRepository` transaction and outbox semantics.
- HTTP contract: status codes, request schema, response shapes.
- Notification semantics: what `accepted` means; idempotency and retries.

### Step 2 — Separate boundaries if code is still tangled

If `ApproveEnrollment` currently receives `req`, extract `ApproveEnrollmentCommand`. If the domain receives ORM entities, build factories/mappers to restore pure entities. If a service calls a provider SDK directly, introduce `NotificationGateway` tailored to the application's goal.

Do not start by writing a new framework; **extract policies first** so you know what must be preserved.

### Step 3 — Write tests for stable behavior

- Domain transitions.
- Use case authorization/conflicts.
- Repository transactions and outbox.
- HTTP contract.
- Notification mapping/idempotency.

### Step 4 — Build the new adapter in parallel

Do not swap everything at once. You can:

- Run two HTTP bindings calling the same input port.
- Build the new ORM adapter running the contract suite alongside the old SQL adapter.
- Test the new notification provider in a sandbox and compare outcomes.
- Switch the composition root via environment/feature flag once ready.

### Step 5 — Run integration and fault tests

Check database isolation, transaction rollback, event outbox, timeouts, type mapping, error taxonomy, and security. In particular, **never** treat "unit tests pass" as proof that a new provider has the same semantics as the old one.

### Step 6 — Cut over and remove old dependencies

Monitor latency, error rates, lock contention, queue backlog, and behavioral differences. Once the new adapter operates reliably, remove the old write path so two flows cannot bypass invariants.

### Not every change can be completely hidden

If changing the DB loses a crucial capability like atomic transactions or unique constraints, or a new provider lacks idempotency, **the contract may need to change**—an interface alone cannot solve it. Re-evaluate business goals and consistency boundaries in that case.

## 37. Not every library needs a port

This is where teams easily "overdo" Clean Architecture. Certain stable, pure computation libraries can be called directly without affecting policy or testability.

| Dependency | Should you create a port? | Reason |
| --- | --- | --- |
| Pure money-formatting utility | Not necessarily | No I/O, no external lifecycle |
| Geometry computation library | Not necessarily | Pure functions, easy to replace if coupling is low |
| Clock for current time | Usually yes for time-dependent use cases | Deterministic tests and business semantics |
| Random ID generator | Usually yes | Testing and identity semantics |
| PostgreSQL driver | Do not put in application | External infrastructure; keep behind repository/gateway |
| HTTP framework request type | Do not put in domain | Coupled to transport protocol |
| Email sending SDK | Yes if app needs sending capability | External API/vendor/timeouts/errors |
| Telemetry SDK | Can use a decorator in outer ring | Avoid threading vendor SDK through domain |
| Standard JSON parser in HTTP adapter | No port needed per parser function | Inbound detail |
| Regex validation in value object | Not necessarily | Domain formatting rules can live directly in the factory |

### Decision guidelines

Ask:

1. **Who owns the meaning of the operation?** If the application owns it, name the contract in the application's language.
2. **Does the dependency have I/O, lifecycle, or external failure modes?** If yes, an adapter is usually valuable.
3. **Is there a risk of differing semantics when swapping implementations?** If yes, contracts and tests are needed.
4. **Do we want to test policy without invoking the dependency?** If yes, inject a port.
5. **Does the wrapper add meaning beyond renaming methods?** If not, consider dropping the abstraction.

The goal is not "zero external package imports anywhere," but **preventing volatile technologies from dictating rules that should remain stable**.

## 38. Anti-patterns: when tools become the source of policy

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Domain entity holds `Express.Request` | Domain depends on HTTP | Command DTO in inbound adapter |
| Application instantiates `PrismaClient` | Swapping ORM requires editing use case | Repository port + persistence adapter |
| Domain receives ORM-managed entities | Cascades/dirty checking control behavior | Mappers/pure aggregates or conscious trade-off |
| Use case calls email SDK after `flush` | Event fires pre-commit; email cannot roll back | Transactional outbox |
| ORM models returned directly to API | Exposes schema/proxies/PII | Response DTO/presenter |
| `GenericRepository<T>` mirrors ORM API | Meaningless abstraction | Port expressing business/version/outcome |
| Renaming SDK response via type alias only | Vendor semantics leak into application | Translator + application result |
| Using vendor error codes in domain | Business policy depends on external errors | Proper error taxonomy |
| Enabling `CascadeType.ALL` on every relation | Can delete shared entities | Scope lifecycle by aggregate ownership |
| Treating auth middleware as full authorization | New channels can bypass rules | Use case guard + trusted actor context |
| Broker ACK before DB commit | Work can be lost | ACK after durable handling, idempotency |
| Controller and CLI each run their own SQL | Divergent policies | Shared use case/port |
| `@Transactional` in the domain | Framework lifecycle controls core | Transaction decorator/gateway |
| Claiming adapters are "equivalent" because they implement an interface | Runtime contracts may differ | Contract/integration/fault tests |
| Catching ORM exceptions and returning `not-found` | Masks DB failures | Technical error classification |
| Unlimited retries across SDK, adapter, and controller | Request amplification | Retry budget and one primary coordinator |
| Framework-managed singleton holds request-local state | State leaks across users | Proper scoping, stateless use cases where possible |
| Secrets hardcoded in domain | Credential leakage, hard rotation | Config/secret manager in bootstrap |
| Instantiating SDK clients per request | Pool/socket churn | Lifecycle management in composition root |
| Creating an interface for every utility function | Boilerplate obscures business logic | Abstract only meaningful boundaries |
| Migration ignores DB transaction semantics | Loss of atomicity despite unchanged API | Capability review, integration tests |
| Checking only import graphs while skipping DB tests | Valid structure but corrupted data | Structure + behavior tests |

A project may intentionally accept some coupling to optimize cost. What matters is **documenting the risk and blast radius**, rather than pretending all framework dependencies are harmless or all adapters are 100% interchangeable.

## 39. Guided practice exercises

### Exercise 1 — Spring annotations inside an entity

A team puts `@Transactional` and `@Autowired` inside the `Enrollment` entity to call the repository during approval.

**Hint:** The entity depends on DI/transaction lifecycles and I/O. Move persistence operations to a repository/gateway, keeping `approveAt` as pure domain behavior.

### Exercise 2 — Replacing Express with Fastify

`ApproveEnrollment` takes `Express.Request` and returns `Express.Response`. Switching frameworks forces edits to the use case.

**Hint:** Define commands/results in the application; Express/Fastify bindings only parse requests, verify the actor, and present results.

### Exercise 3 — Switching Prisma to a SQL driver

The repository port currently returns `Prisma.Enrollment` and exposes `findUnique`.

**Hint:** The port is not in the application's language. Return aggregate/version, convert ORM records inside the adapter, and preserve save/conflict/outbox contracts.

### Exercise 4 — Confusing accepted with delivered

The email provider returns 202 or `QUEUED`. Code reports "sent to learner."

**Hint:** That is provider acceptance, not necessarily delivery. Use `accepted` and handle delivery confirmation only if the business truly needs it.

### Exercise 5 — Business logic in HTTP middleware

Middleware blocks non-manager actors, yet the CLI can approve any Enrollment.

**Hint:** Authenticate at each channel, authorize in the use case/port, and avoid keeping policy solely in HTTP.

### Exercise 6 — Database transaction does not span the broker

The adapter commits the Enrollment and then calls `broker.publish`; when the process crashes, the event is lost.

**Hint:** Use a transactional outbox written in the same DB transaction; a relay publishes idempotently after commit.

### Exercise 7 — Testing only with a mocked SDK

A unit test fakes `EmailSdkClient.enqueue` returning `QUEUED` and concludes emails are delivered exactly once.

**Hint:** That test only verifies mapping; delivery/idempotency semantics require integration/contract tests and consumer deduplication.

### Exercise 8 — Confusing a port with a wrapper

An `IDatabase` interface defines `query(sql: string)` and the use case passes SQL into it.

**Hint:** The interface only renames the driver without meaningfully inverting dependencies. Use `EnrollmentRepository.saveApprovedIfVersionMatches` or a goal-oriented port.

### Exercise 9 — Changing databases loses atomic transactions

A new adapter uses a remote service supporting only two independent write APIs, while the application requires `saveApprovedIfVersionMatches` to commit state and outbox together.

**Hint:** You cannot declare them equivalent. Introduce a coordinator/workflow, adjust consistency boundaries, or choose infrastructure that satisfies the contract.

### Exercise 10 — SDK timeout after receiving a command

A worker sends a notification; the provider may have enqueued it, but the response is lost.

**Hint:** Use a stable event ID/operation key and deduplication/ledger mechanisms per provider capabilities. Avoid blind retries causing spam.

### Exercise 11 — Domain uses a utility library

The domain uses a stable pure arithmetic library. Must we create a new port for every function?

**Hint:** No. Check whether the library has I/O, lifecycle, volatile semantics, or leaks dependencies outward. Abstractions must provide real value.

### Exercise 12 — Architecture tests pass, yet double-approval occurs

The import graph has no errors, yet two requests from snapshot version 4 both commit because the ORM adapter dropped the version predicate.

**Hint:** The Dependency Rule holds structurally, but the contract is unverified. Add adapter concurrency/integration tests.

### Exercise 13 — ORM lazy loading leaks into the presenter

The controller serializes a JPA entity after the transaction closes, triggering a lazy-load exception or exposing private relations.

**Hint:** Map into an application response DTO/view model within a controlled boundary; never return ORM graphs to the UI.

### Exercise 14 — DI singleton and request context

A singleton use case stores `currentActorId` in a mutable field while two HTTP requests run concurrently.

**Hint:** Pass the actor through an immutable command; keep use cases stateless per request to prevent cross-request identity leaks or overwrites.

## 40. Review checklist before integrating a new framework/driver/ORM/SDK

- **Purpose:** What is the use case's real need, and what application contract exists?
- **Ownership:** Does the domain/application or external technology define success outcomes?
- **Imports:** Do domain/application files import SDK/ORM/framework types?
- **Framework callbacks:** Are routes, decorators, and middleware confined to inbound/bootstrap adapters?
- **DTOs:** Are requests/messages parsed at runtime and converted into proper commands?
- **Identity:** Does the actor come from a verified source rather than self-asserted headers/bodies?
- **Authorization:** Do critical policies live in the use case/domain and apply consistently across channels?
- **Repository:** Does the port express aggregates, versions, and outcomes rather than ORM APIs?
- **Mapping:** Are DB rows/ORM objects validated before becoming domain aggregates?
- **Transactions:** Do state saves and outbox writes commit atomically per contract?
- **Concurrency:** Does the SQL/ORM adapter guard versions and pass two-request concurrency tests?
- **SDK semantics:** Are `accepted`, `sent`, and `delivered` distinguished?
- **Error mapping:** Are connection timeouts, provider throttling, and business rejections kept separate?
- **Retries:** Are limits, backoff, and idempotency defined? Are retries duplicating across layers?
- **Delivery:** Do broker ACKs/offset commits occur only after durable handling?
- **Observability:** Do logs/metrics/tracing avoid invading the domain or leaking PII/secrets?
- **Config:** Are secrets, pool sizes, endpoints, and feature flags managed in bootstrap?
- **Lifecycle:** Are driver/SDK clients created, used, and closed in the proper scope?
- **Performance:** Have ORM N+1 queries, lazy loading, connection pools, and hot paths been measured?
- **Contract tests:** Does a new adapter preserve the same results/side effects?
- **Integration tests:** Have the database, auth middleware, provider sandbox, and outbox been verified?
- **Architecture tests:** Do rules block inward-violating imports or framework types entering the core?
- **Migration:** Are rollback/feature flags and regression monitoring ready when swapping technology?
- **Trade-offs:** Does a new abstraction carry real meaning rather than being a ceremonial wrapper?

**An adapter is good when it protects the contract the application relies on, not when it hides every trace of a vendor from the entire repository.**

## 41. Summary

Frameworks, drivers, ORMs, and SDKs are **supporting mechanisms** that help an application receive requests, access databases, send messages, call external services, and operate. They are no less important; however, **their role is not to decide business rules**.

In Clean Architecture:

1. **Domain** holds entity/value-object invariants and behavior.
2. **Application** holds use case goals, authorization, and port contracts.
3. **Inbound adapters** translate HTTP/CLI/messages into commands and protocol-specific results.
4. **Outbound adapters** translate repository/gateway contracts into SQL/ORM/SDK operations.
5. **Composition root** selects implementations and orchestrates lifecycle/configuration.
6. **Contract, integration, and architecture tests** protect both semantics and dependency direction.

Swapping Express, Spring, Prisma, a PostgreSQL driver, a cloud SDK, or an email provider **does not automatically require changing `Enrollment.approveAt()` and `ApproveEnrollment.execute()`**, provided application contracts are respected. When a new technology **cannot** uphold the same transaction, idempotency, or delivery semantics, document the gap and redesign the boundary or contract instead of masking it behind a fake interface.

**Key principle to remember:** *The application uses frameworks to solve business problems; never define business problems in terms of what a framework happens to do.*
