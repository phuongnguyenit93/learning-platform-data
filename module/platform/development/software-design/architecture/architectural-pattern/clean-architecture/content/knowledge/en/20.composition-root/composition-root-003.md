# Manual Constructor Wiring to Clarify the Object Graph

## 1. Why Does a Composition Root Need to Appear in Clean Architecture?

A course registration application may need several collaborating objects:

- An HTTP controller receiving requests from learners.
- A use case validating registration conditions.
- A domain policy deciding whether a course is still open for registration.
- A transaction/repository port reading seat counts and saving the enrollment.
- A PostgreSQL adapter implementing the port using SQL.
- A clock providing the current time.
- An ID generator creating a new enrollment ID.

Where should those objects be **created and wired together**?

If the controller constructs the use case itself, the use case constructs the repository itself, and the repository constructs the connection pool itself, inner-layer source code easily comes to depend on outer implementations; swapping the database or testing with fakes becomes difficult.

The **Composition Root** is the place where **the application's object graph is assembled**: instantiating concrete implementations, passing dependencies into constructors or factories, selecting configuration, and managing the lifetimes of required resources.

In this lesson, we deliberately use **manual constructor injection**—explicitly writing `new` calls and passing arguments by hand, without yet introducing a Dependency Injection (DI) container library. The goal is not to banish all frameworks, but to see clearly:

1. Who needs whom?
2. Who creates which object?
3. Which objects are reused?
4. Where are concrete adapter imports allowed?
5. When replacing a dependency, which parts actually have to change?

This lesson belongs to the **Composition Root** chapter of the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE** module. The module goal is applying Clean Architecture to separate business policies from UI, databases, and frameworks under the **Dependency Rule**; learners design entities, use cases, boundaries, adapters, composition roots, and dependency tests so the system can be refactored for easier change.

### 1.1. Learning Outcomes

After this lesson, learners will be able to:

- Distinguish the runtime object graph from the source-code dependency graph.
- Use constructor injection to wire domain policies, use cases, output port implementations, inbound adapters, and infrastructure resources.
- Place the Composition Root appropriately without leaking adapters into domain/application.
- Manage the scope/lifetime of singletons, requests, transactions, and stateful objects.
- Handle configuration, startup failures, graceful shutdown, and resource ownership at the wiring point.
- Use fakes/stubs to test use cases without starting an HTTP server or database.
- Identify service locators, constructors performing I/O, dependency cycles, and container-driven overengineering.
- Know when a DI container is appropriate while keeping the dependency diagram transparent.

> **Core principle:** **The inside defines the need, the outside chooses the implementation, and the Composition Root connects them.** The fact that a use case calls an adapter at runtime does not mean the use case may import that adapter in source code.

## 2. What Is a Composition Root—and What Is It Not?

A Composition Root is **the point where objects of an application/entry point are created and wired**, typically located near `main`, the startup process, or a bootstrap module. This is the one place permitted to know input ports, output ports, and concrete adapters.

A Composition Root **does not have to** be a class named `DependencyContainer`. It can just be a function:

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

The code above illustrates the shape of manual wiring, not a complete program because `pool` has not been created yet. In later sections, we will add configuration, database, controller, and lifecycle management.

### 2.1. What Does a Composition Root Do?

- Reads **validated configuration** and selects matching implementations.
- Initializes long-lived resources: connection pools, HTTP servers, loggers, broker clients.
- Instantiates domain services/policies and application use cases.
- Passes dependencies via constructors/factories.
- Connects controllers/handlers to use-case input ports.
- Decides scopes: which instances live for the process, which live only for a transaction.
- Coordinates startup/readiness and shutdown.
- Creates entry-point variants when needed: HTTP app, CLI command, scheduled worker.

### 2.2. What Should a Composition Root Not Do?

- Contain rules such as "which course is eligible for learner registration."
- Calculate quotas or update enrollment statuses in place of a use case.
- Hold full SQL/query details beyond choosing an adapter.
- Create a global mutable request context implicitly read by every layer.
- Become a service locator called back by the application from anywhere.
- Turn every dependency into a singleton without checking thread safety or scope.
- Run a long business workflow inside a constructor.

You can split a Composition Root into several factory/wiring modules if the application grows large, provided **implementation selection remains in the outer layer**. There is no need to force all bootstrap code into a single thousand-line file.

## 3. Two Graphs to Distinguish Before Wiring

### 3.1. Runtime Object Graph

The object graph shows **which instance holds a reference to which instance** at runtime.

Example:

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

Each edge `A → B` means A knows about / holds a reference to B; the object on the left can call the object on the right. This is a **runtime graph**, not an import rule.

### 3.2. Source Dependency Graph

Clean Architecture cares about **which module is allowed to import which module**.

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

Key point: **there is no `Application → PgAdapter` edge**. Although `RegisterEnrollment` calls `PgRegistrationUnitOfWork` at runtime, it only receives an object through the `RegistrationUnitOfWork` interface located on the application side.

### 3.3. How Does "Dependency Inversion" Happen?

Without DI:

```ts
// WRONG: inner layer decides technology itself.
class RegisterEnrollment {
  private readonly uow = new PgRegistrationUnitOfWork(
    new PostgresPool(process.env.DATABASE_URL!)
  );
}
```

With constructor injection:

```ts
// RIGHT: inner layer depends on an abstraction it needs.
class RegisterEnrollment {
  constructor(
    private readonly uow: RegistrationUnitOfWork
  ) {}
}

// In the outer layer:
const uow = new PgRegistrationUnitOfWork(pool);
const useCase = new RegisterEnrollment(uow);
```

**Dependency inversion** is not about moving `new` to look neat; it is about **defining contracts on the inside and importing implementations from the outside**, rather than letting policy import infrastructure details.

## 4. Before Writing the Root: Designing a Use Case with Clear Boundaries

We use the problem of a **learner self-registering for a course**. Illustrative assumptions:

- The actor must be authenticated, with a trusted `learnerId` and `tenantId`.
- The course must exist in the tenant, be published, currently open for registration, and not yet started.
- Each course has a `capacity`; the count of `ACTIVE` enrollments must not exceed the quota.
- If a learner already has an `ACTIVE` enrollment in the same course, a repeated request returns `already_registered`.
- The write transaction must ensure two learners competing for the last seat cannot both succeed.
- The use case knows nothing about HTTP statuses, frameworks, connection pools, or SQL schemas.

These are **product assumptions to illustrate wiring**, not mandatory policies for every system.

### 4.1. Groups of Objects to Create

| Group | Object | Role |
| --- | --- | --- |
| Domain | `RegistrationPolicy` | Pure rule deciding whether registration is allowed |
| Application | `RegisterEnrollment` | Orchestrates the interaction |
| Application output port | `RegistrationUnitOfWork` | Transactional / consistent read-write need |
| Application output port | `Clock` | Supplies time for evaluation |
| Application output port | `EnrollmentIdSource` | Issues a stable ID for an operation |
| Outbound adapter | `PgRegistrationUnitOfWork` | Implements transactions using PostgreSQL |
| Infrastructure | `PgPool` | Manages connections |
| Inbound adapter | `makeRegisterRoute` | HTTP request → command, result → HTTP |
| Bootstrap | `createHttpRuntime` | Wires implementations and manages lifecycle |

Design order should move **from the use case and its needs outward**, then to the Composition Root, rather than starting by choosing an ORM or DI framework.

## 5. Pure Domain Policy: No Need to Know Where It Is Created

The domain policy receives the required facts and returns a decision.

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

The `already_registered` rule is checked before the closed-course condition so that a retry by an already-enrolled learner does not turn into `unavailable`. If a product requires a different priority, the policy must be agreed upon and tested.

**No database or HTTP client needs to be injected into this policy.** It takes facts already fetched by the application via a port. The root can instantiate it with `new RegistrationPolicy()` because its constructor has no infrastructure or I/O.

## 6. Application Contracts: Input Port and Output Ports Owned by the Inner Layer

### 6.1. Input Port Free of Framework Types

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

A controller or worker only needs to know `RegisterEnrollmentInput`. It does not need to import the concrete `RegisterEnrollment` class in the controller.

### 6.2. Output Port Expressing Consistency Requirements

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

Key points to note:

- `withinCourse` carries the contract to **read facts and write within the same consistency boundary**.
- The port does not accept `pg.Client`, an SQL connection, or an ORM transaction.
- `RegistrationSession` is an **application-side abstraction**, even though the implementation may own a connection.
- `Clock` and `EnrollmentIdSource` can be swapped for fake/deterministic implementations in tests.
- `CourseScope` ensures tenant/course scoping is explicitly passed to the adapter.

The port also needs an **error contract**: a commit failure must never return a success result; a DB error must never silently turn into `full` or `not_found`.

### 6.3. Why Not Inject the Connection Pool Directly?

Because the use case only needs **enrollment transactional capability**, not PostgreSQL's `query(sql, params)` API. If you inject the pool, SQL logic easily creeps into the use case, and every business test must mock SQL and schemas.

Injecting a `RegistrationUnitOfWork` lets you swap databases or ORMs without rippling into the application, provided the adapter upholds the same transactional semantics.

## 7. Use Case Only Receives Dependencies via Constructor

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

Signs this is a "clean" application use case:

- The constructor lists **every required dependency**.
- Does not call `new PgRegistrationUnitOfWork()`.
- Does not read `process.env`.
- Does not build HTTP responses.
- Does not manage connection lifecycles itself.
- Does not call a global container.
- Can be tested with a fake `RegistrationUnitOfWork`, fake clock, and fake ID source.

**Scope limits of the example:** authentication from a verified principal is the inbound middleware's job, yet the use case still verifies that the learner belongs to the tenant inside the data boundary. If a product allows staff to register on someone else's behalf, the command must separate actor from target with dedicated authorization; never treat an arbitrary client-supplied `learnerId` as trusted.

### 7.1. Do Not Perform I/O in a Use Case Constructor

Do not write:

```ts
class RegisterEnrollment {
  constructor() {
    this.db = openDatabaseConnection(); // WRONG
    this.config = readEnvironment();     // WRONG
  }
}
```

An application class constructor should only **receive and store references**. Connecting to a DB, loading secrets, or making network calls belongs to infrastructure startup/adapters. This keeps use-case creation deterministic and easy to test.

### 7.2. Constructor Injection Is an Explicit Commitment

The constructor above immediately answers "what does this use case need?". When reading the code, learners do not have to hunt for where the class fetches dependencies via static singletons, reflection, or a global service locator.

If a use case needs 15 different dependencies, that is a signal to revisit its scope of responsibility or contract grouping—**not automatically** a reason to dump everything into an untyped `Services` bag.

## 8. Outbound Adapter: Implements the Port Without Reversing Imports

At runtime, `RegisterEnrollment` calls `withinCourse`. The PostgreSQL adapter executes the database transaction; the adapter's source code imports the port from the application layer.

### 8.1. Adapter Driver Wrapper

```ts
// adapters/postgres/DbTypes.ts — infrastructure only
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

This is an **illustrative driver interface in the adapter**, not an application output port. A real implementation may use `pg.Pool` or an ORM with a different API.

### 8.2. Transaction Adapter Acquiring One Connection per Operation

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

      // Shared lock for writers affecting the Course's quota.
      await client.query(
        "SELECT id FROM courses " +
        "WHERE tenant_id = $1 AND id = $2 FOR UPDATE",
        [scope.tenantId, scope.courseId]
      );

      const result = await work(
        new PgRegistrationSession(client, scope)
      );

      await client.query("COMMIT");
      return result; // resolve only after COMMIT succeeds.
    } catch (error) {
      try {
        await client.query("ROLLBACK");
      } catch {
        // Connection/commit outcome may be uncertain.
      }
      throw error;
    } finally {
      client.release();
    }
  }
}
```

Points to understand before applying in production:

1. `SqlClient` above describes a minimal API for the example; with real `pg`, generic query definitions and row types may differ. Code needs driver-compatible adapters/mapping.
2. Every write path changing `capacity`/quota or active enrollment counts must follow the same locking protocol; otherwise `FOR UPDATE` on `courses` **does not automatically protect all writers**.
3. Appropriate database constraints are required, especially a unique ACTIVE enrollment constraint per tenant/course/learner.
4. Example timestamps store epoch milliseconds as integers; the adapter must verify units and numeric safety. If the DB uses `timestamptz`, mapping must adjust accordingly.
5. If `COMMIT` fails due to a dropped connection, the DB **may already have committed**. Do not always treat that error as a guaranteed rollback. The use case/client needs idempotency or state reconciliation on retry.
6. Tenant scoping must be enforced in queries/foreign keys/constraints; never treat an unguessable UUID as authorization.
7. Do not hold long-running network calls to external APIs inside a DB transaction; constructor wiring does not solve distributed consistency.

In this lesson, the PostgreSQL code exists **to show an implementation living on the outside and passed in from the root**, not to replace a battle-tested production transaction runner.

## 9. Inbound Controller Only Knows the Input Contract

An HTTP controller should receive a `RegisterEnrollmentInput` instead of instantiating `RegisterEnrollment` itself.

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
    // principal is authenticated by middleware; never read from body.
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
      // Classify technical errors and log safely in production middleware.
      res.status(500).json({ error: "INTERNAL_ERROR" });
    }
  };
}
```

The controller has no authority to pick `PgRegistrationUnitOfWork`; its job is translating HTTP into a command and presenting the result. The root takes the returned handler function and mounts it into the framework.

**Important:** Authentication middleware must genuinely verify tokens/sessions before attaching `principal`. Unit tests stubbing `principal` do not prove credential validation in production.

## 10. First Manual Wiring Step: Calling `new` by Hand

Once classes and ports exist, the Composition Root assembles them in order of **dependencies created before dependents**.

```ts
// bootstrap/wiring.ts — illustrating the object graph only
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

In this example:

- `createPgPool` is an infrastructure factory, run once at process startup.
- `PgRegistrationUnitOfWork` holds a reference to the pool, not an in-use connection.
- `RegistrationPolicy` has no mutable state, so it can be shared.
- `SystemClock` and `UuidEnrollmentIdSource` are simple adapters, reusable as long as they hold no per-request state.
- `RegisterEnrollment` holds the ports; each `execute` call acquires its own transaction connection.
- `makeRegisterRoute` returns a handler whose closure holds a reference to the use case.
- The HTTP framework invokes the handler when a request arrives.

**Manual wiring** requires no container scanning type annotations, decorators, or reflection. Those lines of code themselves serve as the "blueprint" of the object graph.

### 10.1. Reading Each Constructor Edge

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

To replace PostgreSQL with a fake adapter in tests, change only the line constructing `uow`. The use-case constructor needs no changes.

### 10.2. The Graph Is Not the Set of All Objects That Will Ever Exist

At startup, only a handful of long-lived objects are created. Within each request, short-lived objects like command DTOs, transaction connections, session wrappers, and results are created ephemerally. Do not stuff all transient objects into a single global singleton root.

The root mainly wires **long-lived components and factories/scopes** needed for runtime; business objects arise from use cases as needed.

## 11. A Composition Root with Transparent Startup and Shutdown

A practical bootstrap needs configuration, health/readiness, startup ordering, and cleanup if initialization fails partway through.

### 11.1. Configuration Validated Before Creating Resources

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

`parseConfig` belongs to bootstrap, not domain. It validates configuration immediately at startup (fail fast) rather than waiting until the first request hits a missing environment variable.

Do not log `databaseUrl` verbatim if it contains a username/password; log the missing variable name or non-sensitive config instead. Real systems also need TLS/secret rotation, pool limits, timeouts, and environment-specific settings.

### 11.2. Bootstrap Function Managing Ownership

```ts
// bootstrap/createHttpRuntime.ts
type RunningHttpServer = {
  stopAccepting(): Promise<void>;
};

type RuntimeHandle = {
  stop(): Promise<void>;
};

// The factories below are project adapter/bootstrap APIs.
export async function createHttpRuntime(
  config: AppConfig
): Promise<RuntimeHandle> {
  const pool = createPgPool(config.databaseUrl);
  let server: RunningHttpServer | null = null;

  try {
    // Check dependencies before signaling readiness.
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
        // First stop accepting new requests and drain in-flight work
        // according to the HTTP server's deadline/graceful policy.
        try {
          await server?.stopAccepting();
        } finally {
          await pool.end();
        }
      }
    };
  } catch (error) {
    // If init or listen fails, do not leak the connection pool.
    try {
      await server?.stopAccepting();
    } finally {
      await pool.end();
    }
    throw error;
  }
}
```

`createPgPool`, `pingDatabase`, `createHttpApp`, and `startHttpServer` are **illustrative factory functions** implemented by project infrastructure. A real runnable application declares/imports them in bootstrap.

The value of the example lies in **lifecycle and ordering**:

1. Read config.
2. Create pool.
3. Verify required dependencies.
4. Create adapters, policies, and use cases.
5. Create inbound routes.
6. Start the HTTP listener.
7. Return a shutdown handle.
8. If an error occurs at any startup step, clean up allocated resources.

### 11.3. `main` Only Orchestrates the Process

```ts
// bootstrap/main.ts — pseudocode
async function main(): Promise<void> {
  const config = parseConfig(process.env);
  const runtime = await createHttpRuntime(config);

  // Register process shutdown signals in infrastructure.
  installTerminationHandlers(async () => {
    await runtime.stop();
  });
}

main().catch((error) => {
  reportStartupFailureSafely(error);
  process.exitCode = 1;
});
```

`process.env`, OS signals, and exit codes are **entry point/bootstrap** responsibilities. The domain never needs to know about them.

### 11.4. "Constructor Only Assigns Dependencies" Simplifies Lifecycles

If `PgRegistrationUnitOfWork`'s constructor opens connections itself and a use case's constructor calls a remote service for config, it becomes hard to know which resources were allocated when startup fails.

Prefer:

- Constructors receive references and check simple synchronous configuration constraints.
- Explicit async initialization: `await client.connect()` or `await pingDatabase(pool)` in bootstrap/adapter lifecycle.
- Explicit cleanup in ownership order.
- Avoid "fire-and-forget async" inside constructors.

## 12. Lifetimes and Scopes: A Critical Part of the Object Graph

Creating instances is not enough. The root must also decide **how long they live** and whether they are safe under concurrent use.

| Scope | Example | When created | When released | Risk if misused |
| --- | --- | --- | --- | --- |
| Process/application singleton | Readonly config, pure policy, DB pool | Startup | Shutdown | Holding mutable request state leaks data across users |
| Shared stateless service | Use case holding only ports, formatter | Startup | Shutdown | Storing per-request state in fields causes races |
| Request scope | Command DTO, request trace context | When inbound request arrives | When request finishes | Putting into a singleton leaks identity |
| Transaction scope | SQL connection, transaction session | When UoW starts | Commit/rollback + release | Reusing a connection inside another transaction |
| Operation/transient | Result DTO, local mapper state | When called | By call stack/GC | Creating too many long-lived pools/clients |
| Worker lifecycle | Queue consumer/relay | Worker startup | Graceful shutdown | Failing to stop polling or flush ACKs |

### 12.1. Connection Pools and Connections Do Not Share the Same Lifetime

A `Pool` can be a process-wide singleton, **but a connection borrowed from the pool is not a singleton**. Each transaction gets its own connection, returned to the pool via `finally`.

Never inject a `SqlClient` that already ran `BEGIN` into a singleton use case shared by all requests. That easily mixes transactions of different learners.

### 12.2. Stateless Use Cases Can Be Reused

In the example, `RegisterEnrollment` does not store `currentLearnerId`, `requestId`, or `currentTransaction` on instance fields; these facts are local arguments to `execute`. Hence the same use-case instance can serve many concurrent requests **if its dependencies uphold appropriate thread/concurrency-safety contracts**.

Do not write:

```ts
// WRONG: singleton with mutable state shared across requests.
class RegisterEnrollment {
  private currentLearnerId = "";

  async execute(command: RegisterEnrollmentCommand) {
    this.currentLearnerId = command.actor.learnerId;
    await someAsyncCall();
    // Another request may have overwritten currentLearnerId.
  }
}
```

Use a local variable `const learnerId = command.actor.learnerId` or pass context into methods/ports instead.

### 12.3. When Per-Request Dependencies Are Needed

Some services require request-specific context, such as a tenant-scoped logger, per-request unit of work, or authorization context. You can create a **factory owned by bootstrap**:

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

This is an **illustrative variant** using an additional `RegisterEnrollmentWithAudit` use case and `AuditWriter` port; it does not directly replace the earlier `RegisterEnrollment` snippet. If the use case already receives actor context via the command, creating a new instance per request is usually **unnecessary**. Use a request factory only when lifetime/scope genuinely demands it.

Important: the factory should be injected into the inbound adapter or request handler; application/domain must not call a global container to fetch scoped instances themselves.

### 12.4. What About Caches?

Caches of non-sensitive data or tenant-aware caches can be long-lived, provided cache keys include scope and have proper invalidation. Never allow a singleton cache adapter to mix tenant A and tenant B data.

## 13. How Manual DI Differs from a DI Container

**Dependency Injection** is the principle of **providing dependencies from outside** an object, typically via constructor. A **DI container** is a tool that can automatically construct an object graph from registrations/configuration.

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

Both can obey the Dependency Rule if **the application does not depend on the container** and registrations live in the outer layer. A container does not automatically make an architecture clean; manual DI does not automatically make it slow or less "enterprise."

### 13.1. When Is Manual Constructor Wiring a Good Fit?

- The number of objects and entry points is moderate.
- You want to trace the entire graph in an IDE without reflection.
- You want transparent startup/lifecycle behavior.
- You want the compiler to flag missing constructor dependencies.
- You are teaching or evaluating the Dependency Rule.
- You want to swap an adapter with a fake effortlessly.

### 13.2. When Is a DI Container Helpful?

- Large graphs with many environment-specific registrations.
- Complex structured scopes/lifetimes.
- Multiple application modules plugged into one host.
- The framework already provides a solid container and the team understands lifetime management.

When using a container, keep **composition declarations centralized in the outer layer** and avoid hidden registrations inside domain/application. Never let services call `container.resolve()` inside business methods.

### 13.3. Not Every Class Needs an Interface

`RegistrationPolicy` is a pure domain class with no I/O and does not need an `IRegistrationPolicy` just to satisfy DI. A port has value when it describes a **meaningful capability/contract and a dependency requiring inversion**.

Create interfaces for output ports or genuine substitution/testing seams rather than duplicating every class into a matching interface.

## 14. Graph Construction Order and Dependency Cycles

### 14.1. Topological Wiring Order

For an acyclic graph:

```text
Configuration
   ↓
DB Pool
   ↓
Postgres Adapter
   ↓
Use Case (with Domain Policy, Clock, ID Source)
   ↓
HTTP Controller
   ↓
HTTP Server
```

Create dependencies before dependents. Organizing code into small functions like `makeInfrastructure()`, `makeUseCases()`, and `makeHttpAdapters()` improves readability, provided they remain in the composition/outer layer.

### 14.2. Dependency Cycles Signal a Design Review

Suppose:

```text
EnrollmentService → NotificationService
NotificationService → EnrollmentService
```

If two services require each other in their constructors, constructing them with `new` is difficult. Do not rush to lazy proxies or a global container to "solve" an unexplained cycle.

Questions to ask:

- Is one service mixing two mutual responsibilities?
- Should an orchestrating use case sit between the two capabilities?
- Can direct callbacks be replaced with bounded domain/application events?
- Can query ports and command ports be split instead of each service knowing the entire other service?
- Is the cycle in **source code** or only in **runtime workflow**? The two are different.

### 14.3. Cyclic Runtime Object References Are Not Always Wrong, but Must Be Explained

Certain infrastructure mechanisms such as actor runtimes, event loops, or bidirectional callbacks have valid cyclic references at runtime. A cycle between domain/application modules, however, spreads changes widely and makes the Dependency Rule hard to maintain.

Manual constructor wiring surfaces dependency cycles **early**, which is a strength rather than a flaw.

## 15. Splitting Roots When There Are Multiple Entry Points

A codebase may contain:

- An HTTP API process.
- A message-reading worker.
- An operations CLI tool.
- A scheduled job.

All four do not need to initialize every server, queue consumer, and HTTP adapter. Each entry point can have its **own Composition Root**, reusing appropriate outer-layer factories.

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

The diagram is a **wiring/usage overview**; in the actual source dependency graph, inbound adapters import application contracts, and roots import factories/implementations.

### 15.1. Do Not Start an HTTP Server When Running a CLI

For example, a CLI only needs `GetCourseInfo` and a query adapter; the CLI root should instantiate only the dependencies needed for that command. It should not call `createHttpRuntime()` and immediately shut down the server just to reuse a repository.

### 15.2. Workers Have Different Lifecycles from HTTP Apps

A queue worker must manage consumer ACKs, retries, and graceful polling stops; an HTTP app must stop accepting requests and drain in-flight calls. Sharing a connection-pool factory makes sense, but **lifecycle ownership** must be clear per process.

### 15.3. Avoid One Global Root for Every Test and Every Entry Point

If a unit test calls a `globalBootstrap()` function that opens DB/network connections and constructs dozens of services, tests become slow and hard to isolate. Let unit tests instantiate use cases directly with fake ports, or use a **test composition** tailored to the scope of an integration test.

## 16. Selecting Implementations by Environment Without Leaking Config into the Core

### 16.1. Production Wiring

```ts
const uow: RegistrationUnitOfWork =
  new PgRegistrationUnitOfWork(postgresPool);

const clock: Clock = new SystemClock();
const ids: EnrollmentIdSource =
  new UuidEnrollmentIdSource();
```

### 16.2. Development Wiring

```ts
const uow: RegistrationUnitOfWork =
  new InMemoryRegistrationUnitOfWork(devSeed);

const clock: Clock = new FixedClock(devEpochMs);
const ids: EnrollmentIdSource =
  new IncrementingEnrollmentIdSource();
```

This is a **dev/test variant**, not suitable by default for storing production data. If you need development closer to production, a PostgreSQL container/test instance with guarded scope may be a better fit.

### 16.3. Selecting Implementations at the Root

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

`AppConfig` in this example is extended with an `environment` field compared to the minimal type in section 11. The takeaway is **choosing adapters in the outer layer**; real projects must declare matching configuration and guard against using test adapters due to production misconfiguration.

Do not write:

```ts
// WRONG: use case knows the environment and picks the adapter.
if (process.env.NODE_ENV === "production") {
  this.repo = new PgRegistrationUnitOfWork(...);
} else {
  this.repo = new InMemoryRegistrationUnitOfWork();
}
```

This defeats the purpose of the Composition Root.

### 16.4. Avoid Dangerous Fallbacks

If the database URL is missing in production, fail fast. **Never** silently fall back to an in-memory repository just to get the process to start, as data may vanish on restart while users believe writes succeeded.

Similarly, if authentication provider configuration fails, never default to an "allow all" policy. Fallbacks that alter safety guarantees must be explicit product and operational decisions.

## 17. Tracing the Object Graph When Debugging

A practical question: which adapter is the app currently using? Which `Clock`? Were two connection pools created by accident?

A manual root lets you answer directly from code. When debugging, check:

1. Which entry point is running: HTTP, worker, or CLI?
2. Which builder does `main()` invoke?
3. Which `new` creates the object in question?
4. Which references does that object receive?
5. Is that reference created once or per request?
6. On shutdown, which resources must be released?
7. Does any code path bypass the root to instantiate adapters directly?

You can log **secret-free diagnostic graph metadata** at startup:

```text
HTTP_ROOT:
  RegisterEnrollment → PgRegistrationUnitOfWork
  RegistrationPolicy → Stateless
  Clock → SystemClock
  EnrollmentIdSource → UuidEnrollmentIdSource
  Database Pool → PostgreSQL (maxConnections=10)
```

Log only **implementation names and non-sensitive info**. Never log connection strings, access tokens, or raw configurations. Any graph inspector must avoid serializing objects containing credentials.

### 17.1. Do Not Dump the Entire Object Graph as JSON

Running `JSON.stringify` on the whole bootstrap object can hit circular references, leak secrets, produce huge logs, or serialize SDK internal state. A controlled list of component names is safer.

### 17.2. Object Identity Matters

Two calls:

```ts
const handlerA = makeRegisterRoute(
  new RegisterEnrollment(new PgRegistrationUnitOfWork(newPool()), ...)
);
const handlerB = makeRegisterRoute(
  new RegisterEnrollment(new PgRegistrationUnitOfWork(newPool()), ...)
);
```

can accidentally create **two DB pools**. Explicitly storing one pool variable and injecting it into adapters prevents unnecessary resource multiplication.

The snippet above is intentionally abbreviated with `...` to illustrate the anti-pattern; it is not standalone runnable TypeScript.

## 18. Unit Testing: Manually Wiring the Use Case with Fake Ports

This is one of the immediate benefits of constructor injection. We do not have to mock an entire DI container or start a DB.

### 18.1. Fake Transaction Port

```ts
// tests/RegisterEnrollment.test.ts (illustrative)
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

Tests run without Express, PostgreSQL, internet access, environment variables, or global state. Because facts, clock, and IDs are predetermined, results are deterministic.

### 18.2. Scenarios to Cover with Fakes

| Input or fake behavior | Expected outcome |
| --- | --- |
| Learner does not belong to tenant | `forbidden`, no enrollment loaded/inserted |
| Course missing in tenant | `not_found` |
| Existing ACTIVE enrollment | `already_registered`, no insert |
| Course unpublished / closed / started | `unavailable` |
| `activeCount === capacity` | `full` |
| Seat validly available | `created`, inserts exact ID/learner/timestamp |
| `insertActive` throws | Use case does not return `created` |
| `withinCourse` rejects on commit error | Promise rejects; presenter handles error safely |

Fakes only prove **how the use case collaborates with ports**. They **do not prove** PostgreSQL locks actually guard quotas, unique indexes exist, or `COMMIT` finishes before resolving. Those require DB integration tests.

### 18.3. Unit Testing the Controller with a Fake Input Port

```ts
const received: RegisterEnrollmentCommand[] = [];

const fakeInput: RegisterEnrollmentInput = {
  execute: async (command) => {
    received.push(command);
    return { kind: "created", enrollmentId: "enr-100" };
  }
};

const route = makeRegisterRoute(fakeInput);
// Invoke route with fake Request/Response.
// Assert:
// - learnerId, tenantId come from trusted principal.
// - courseId is parsed from route.
// - response status 201 + enrollment_id.
// - raw Request or tokens are not passed into command.
```

Controller tests do not need to construct `PgRegistrationUnitOfWork`. That proves **the Composition Root is not invoked implicitly inside the inbound adapter**.

## 19. Integration Tests: Wiring a Small Graph with Real Adapters

Unit tests need no database, but separate infrastructure tests are still essential:

1. Create an isolated PostgreSQL test pool.
2. Instantiate `PgRegistrationUnitOfWork(pool)`.
3. Wire `RegisterEnrollment` with a fixed clock and ID generator.
4. Seed test course/learner fixtures.
5. Invoke the use case.
6. Query the database to inspect rows, constraints, and commits.
7. Roll back/clean up fixtures and close the pool.

```ts
// Pseudocode for root integration test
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

Tests use a **real test database** for concurrency/transactions—never accidentally pointing at the production database. `seedCourseAndLearner` and `assertEnrollmentCommitted` are illustrative test helpers; real suites require appropriate fixtures and migrations.

### 19.1. Testing Concurrent Consistency

Launch two commands for two learners competing for the last seat in the same Course and assert:

- At most one new enrollment succeeds.
- `activeCount ≤ capacity` after both requests.
- No learner/course pair has two ACTIVE enrollments.
- Failed transactions roll back cleanly.
- Never return `created` before commit completes.

These tests verify the **output port implementation**, not merely the object graph.

### 19.2. Smoke Testing the Full Startup Graph

Create an HTTP runtime in a test environment and send a request through the HTTP framework to verify:

- Constructor registrations are complete.
- Controller is mounted to the route.
- Authentication middleware works.
- The use case calls the right adapter.
- The pool is created and closed properly.
- Readiness does not report ready before dependency checks complete.

If a DI container is introduced later, graph smoke tests become even more important because some resolution errors surface only at runtime.

### 19.3. Enforcing Architecture via Import Rules

```text
domain/**        must not import application/**, adapters/**, bootstrap/**
application/**   imports domain/** and its own ports;
                 must not import adapters/**, HTTP frameworks, ORM
adapters/**      imports application ports and domain types if needed
bootstrap/**     imports concrete adapters/entry points for wiring
```

In TypeScript, `import type` still creates a **source-code dependency** even though types are erased at transpile time. Check path aliases, barrel exports, and generated-type packages to prevent inner layers from importing outer rings.

## 20. Constructors with Too Many Dependencies: Reading the Signal Correctly

A constructor with 12 dependencies is not automatically wrong, but it may signal that the class is doing too much:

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

Ask:

- Is this class coordinating **one clear goal** or several unrelated goals?
- Should it be split into smaller use cases and a workflow coordinator?
- Do any operations truly belong to a single port like `RegistrationTransaction`?
- Can post-processing side effects move to an outbox/worker?
- Are stateless helpers being unnecessarily injected through multiple layers?

### 20.1. An Options Object Does Not Remove Dependencies

If a constructor is syntactically long, you can use a named dependencies object:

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

This stays **explicit and type-safe** as long as the object has well-defined fields. Do not replace it with `deps: any` or `services: Record<string, unknown>` resolved by strings at runtime.

### 20.2. Do Not Create a "God Factory"

An `AppFactory` exposing 200 methods to access every service can turn into a disguised service locator. Prefer factories with clear assembly scope—such as `buildRegistrationFeature` or `buildHttpRuntime` in bootstrap—returning the required entry-point contracts.

## 21. Anti-Patterns: Service Locator and Global Singletons

### 21.1. Service Locator Hides Dependencies

```ts
// WRONG: use case hides that it needs a repository.
class RegisterEnrollment {
  async execute(cmd: RegisterEnrollmentCommand) {
    const repo = GlobalContainer.get("registrationRepository");
    const clock = GlobalContainer.get("clock");
    // ...
  }
}
```

Consequences:

- The constructor looks dependency-free, while the method silently depends on infrastructure.
- Tests must mutate global state, risking cross-test interference.
- Switching containers can force edits to application code.
- Dependency cycles may only surface at runtime.
- The Dependency Rule is easily broken if the global container belongs to a framework.

**Fix:** pass `RegistrationUnitOfWork`, `Clock`, and `EnrollmentIdSource` via the constructor.

### 21.2. Static Singleton Repository

```ts
// WRONG when turning a repository into uncontrolled global state.
class EnrollmentRepository {
  static instance = new PgEnrollmentRepository(
    createPgPool(process.env.DATABASE_URL!)
  );
}
```

This causes the process to create pools at module import time, complicating startup and shutdown. If you want a shared pool, create **one instance at the root**, hold it in a local variable, and pass it via constructor.

### 21.3. Constructor Performing Network I/O

```ts
// WRONG: constructor async I/O cannot await an explicit initialization contract.
class RemoteCourseCatalog {
  constructor() {
    void fetch("https://catalog.example/health");
  }
}
```

Startup may report ready before I/O completes; promise rejections are easily dropped. Provide `await catalog.initialize()` or `await checkCatalogConnectivity()` in the bootstrap lifecycle when a dependency genuinely needs checking before readiness.

### 21.4. Root Picking Arbitrary Policies Based on UI

The Composition Root may select adapter implementations, but should not contain branches like "VIP tenants bypass quota." Such policies belong in application/domain, using business facts fetched through ports. The root is not a home for business rules merely because it has convenient access to config.

## 22. Common Misconceptions About Composition Root

| Claim | Clarification |
| --- | --- |
| "Using constructor injection guarantees clean architecture." | You still must check **port ownership** and source dependencies; injecting a concrete ORM client into a use case still misses the goal |
| "The Composition Root must be a single file." | No; wiring can be partitioned by feature while implementation selection stays in the outer layer |
| "The root must instantiate every object in the system." | No; domain entities, DTOs, and ephemeral objects may be created inside use cases/domain per business rules |
| "One root for all processes." | HTTP, CLI, and workers may have separate roots with separate lifecycles |
| "Since the use case calls the adapter, importing the adapter is fine." | Runtime call flow and source imports differ; the use case imports only ports |
| "A DI container is always better than manual DI." | Containers help in large graphs, but can mask scope and registration mistakes |
| "Making every service singleton is most efficient." | Request state and transaction connections must never be shared carelessly |
| "The root should catch every error so the app always boots." | Missing essential config/dependencies should fail fast instead of falling back unsafely |
| "Fake port tests prove PostgreSQL protects quotas." | No; DB integration/concurrency tests are required |
| "Too many constructor dependencies means use a service locator." | Instead, review responsibility boundaries and cohesive contract grouping |
| "Let the controller `new` the use case for convenience." | That scatters implementation selection, hinders reuse, and complicates testing |
| "Every pure policy needs an interface." | Not required; pure domain classes without I/O can be injected directly |

## 23. Process for Building a Manual Composition Root

Use this workflow when starting a feature:

1. **Pick a use case and list its real needs.** For example, `RegisterEnrollment` needs transactions, policy, clock, and ID source.
2. **Define the input contract** without HTTP/SQL/SDK types.
3. **Define output ports** in application based on needs, including consistency/error semantics.
4. **Write the use case with an explicit constructor**; keep per-request data in method parameters.
5. **Write pure domain policies**, tested with immutable facts.
6. **Write outbound adapters** implementing ports, encapsulating drivers/connections and mapping.
7. **Write inbound adapters** receiving the input port without instantiating the use case.
8. **Build the graph in bootstrap** using `new` in dependency-first order.
9. **Validate config and start resources**, reporting readiness only after prerequisites hold.
10. **Decide scopes/lifetimes** for pools, use cases, transactions, and request contexts.
11. **Extract small factories if the graph grows**, keeping registrations in the outer layer.
12. **Write a fake composition for unit tests** and a real adapter composition for integration tests.
13. **Check import rules**, especially `application → adapters`.
14. **Test swapping a dependency** to evaluate coupling: PostgreSQL → fake, system clock → fixed clock, Express → CLI.
15. **Test startup/shutdown failures** to verify no resources leak.

This process emphasizes a **visible, verifiable graph**, rather than class count or DI frameworks.

## 24. Practice Exercises

### Exercise 1 — Draw the Object Graph

Given components: `RegisterEnrollment`, `RegistrationPolicy`, `RegistrationUnitOfWork`, `PgRegistrationUnitOfWork`, `SqlPool`, `Clock`, `EnrollmentIdSource`, `RegisterController`. Draw the **runtime object graph** and state which objects should live for the whole process and which only during a transaction.

### Exercise 2 — Draw the Import Graph vs. Runtime Flow

From the same diagram, draw the **source dependency graph**. Why does `RegisterEnrollment` call `PgRegistrationUnitOfWork` at runtime yet must not import that class?

### Exercise 3 — Extracting `new` from the Inner Layer

Initial code:

```ts
class RegisterEnrollment {
  async execute(command: RegisterEnrollmentCommand) {
    const pool = new Pool();
    const repo = new PgEnrollmentRepository(pool);
    // ...
  }
}
```

Extract the output port, constructor injection, and Composition Root. State what must be cleaned up if connecting or starting the server fails.

### Exercise 4 — Scope Bug

A singleton `RequestContext` holds `currentUserId`, written by middleware before the use case runs. What bug can two concurrent requests cause? Redesign it to use an explicit command/actor context.

### Exercise 5 — Framework-Free Unit Tests

Create a fake `RegistrationUnitOfWork`, fixed clock, and fake ID generator. Assert the use case returns `created` on the happy path, `full` when capacity is reached, `forbidden` for an out-of-tenant learner, and does not insert after a policy rejection.

### Exercise 6 — Real Transaction Test

Wire `PgRegistrationUnitOfWork` with a PostgreSQL test pool. Create a course with one remaining seat and let two learners register concurrently. Assert `activeCount ≤ capacity`, the transaction does not report success before commit, and the pool leaks no connections.

### Exercise 7 — Multiple Entry Points

A codebase has an HTTP API and a queue worker. Build two composition roots sharing domain/application without creating an HTTP server inside the worker. State which dependency lifecycles stay separate and which factories can be reused.

### Exercise 8 — Analyzing a Dependency Cycle

Two services `PaymentService` and `EnrollmentService` constructor-inject each other. Propose three refactoring approaches to break the cycle without using a global container or blind property injection.

### Exercise 9 — Fail-Fast Design

A production application is missing `DATABASE_URL`. Should it automatically fall back to `InMemoryRegistrationUnitOfWork`? Propose how to validate config, log safely, and release resources if `startHttpServer` fails.

### Exercise 10 — Evaluating the Need for a DI Container

An application has over 100 components and multiple scopes. State criteria for deciding to adopt a DI container. If adopted, which rules must be upheld so domain/application stay container-free and the graph remains testable?

### Self-Check Questions

1. **Is the Composition Root a domain service?** No; it is an outer-layer assembly point for the object graph.
2. **Does manual DI require a container library?** No; constructors and `new` can be enough.
3. **Should a use case import a concrete PostgreSQL adapter?** No; it depends on an output port.
4. **Is runtime call direction the same as source dependency direction?** Not necessarily.
5. **Should a pool and a transaction connection share the same singleton?** No; pools are shared, connections are per-operation.
6. **Can one stateless use-case instance serve multiple requests?** Yes, if its dependencies and state are safe.
7. **Should actor IDs be stored in a field on a singleton use case?** No; they leak across requests.
8. **Should constructors make network calls?** Avoid; async initialization belongs to an explicit lifecycle.
9. **Are fake port tests enough to prove SQL transactions do not race?** No; integration tests are required.
10. **Can a Composition Root be split into multiple factories?** Yes, as long as implementation selection stays in the outer layer.
11. **Must every class have an interface?** No; create abstractions only where they provide value.
12. **Does a DI container automatically guarantee Clean Architecture?** No; graph ownership and import rules still matter.

## 25. Object Graph Review Checklist

- **Easy-to-find assembly point?** Entry point clearly calls bootstrap/root.
- **Source imports point inward?** Application/domain do not import concrete infrastructure or DI containers.
- **Explicit constructors?** Dependencies are passed in rather than fetched from global state.
- **Meaningful ports?** Contracts describe use-case needs, not copied framework APIs.
- **Any unexplained cycles in the object graph?** If so, revisit responsibilities.
- **Valid scopes?** Long-lived pools, short-lived transaction connections, no request context in singletons.
- **No hidden I/O in constructors?** Async init and cleanup belong to the bootstrap lifecycle.
- **Validated config?** No leaked secrets and no unsafe fallbacks.
- **Clear startup and shutdown?** Every long-lived resource has an owner/cleanup path.
- **Appropriate roots for multiple entry points?** Workers do not needlessly start an HTTP server.
- **Good test seams?** Fake ports for unit tests; concrete adapters for integration tests.
- **Transaction contracts tested?** Not relying solely on graph diagrams or fakes.
- **No overengineering?** No layered DI frameworks/factories when a few constructors suffice.
- **Low ripple when swapping adapters?** Replacing PostgreSQL with a fake requires no application changes.
- **Runtime graph inspectable?** Possible to see active adapters/lifetimes without serializing secrets.

**Conclusion:** **Manual constructor wiring** is an intuitive way to understand the Composition Root: objects that need one another are connected via constructor parameters, while the decision of "which implementation to use" remains in outer bootstrap code. As a result, the runtime graph can call out from use cases to adapters while **source-code dependencies still point inward to domain/application** under the Dependency Rule. A solid Composition Root also clarifies **scopes, startup/shutdown, configuration, and test seams**, making it possible to swap frameworks or databases without rewriting course registration policies.
