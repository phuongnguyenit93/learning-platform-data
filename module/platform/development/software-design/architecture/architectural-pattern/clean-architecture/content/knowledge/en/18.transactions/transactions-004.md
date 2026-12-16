# Using a Decorator or External Configuration to Wrap a Use Case in a Transaction

A Use Case may need to update multiple records within **a single transaction**. For example, when a learner enrolls in a course, the system must reserve a seat, create an enrollment record, and append an event to a **transactional outbox**. If only one of the three changes is persisted, data can become inconsistent: the learner has a reserved seat without an enrollment record, or has an Enrollment without an event for downstream processing.

Clean Architecture requires separating **business policy** from SQL, ORM, and framework mechanisms according to the **Dependency Rule**. Therefore, instead of placing `PrismaClient.$transaction()`, `HibernateSession.beginTransaction()`, or `DbContext.SaveChanges()` inside the Use Case, we can use a **transactional decorator** or **outer-ring interceptor/transaction configuration**. The Use Case executes business logic through ports; the outer component is responsible for starting, committing, and rolling back the transaction.

This lesson belongs to the **Transactions** chapter of the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE` module. Per the module description, learners apply Clean Architecture to separate Entities, Use Cases, boundaries, adapters, and the composition root from UI, databases, and frameworks, thereby testing dependencies and refactoring the system for changeability. The lesson topic is **"Using a Decorator or External Configuration to Wrap a Use Case in a Transaction."**

**Learning objectives:** distinguish transaction boundaries from business rules; design decorators and wiring without leaking ORMs; ensure Repositories/Outbox share one session; identify pitfalls when handling `Result`, exceptions, and `COMMIT`; choose isolation, concurrency control, outbox, idempotency, and the required test types.

## 1. What Does the Transaction Protect?

In the `EnrollLearner` example, three write statements must form one unit:

1. `UPDATE` Course to increment `occupiedSeats`.
2. `INSERT` the learner's Enrollment.
3. `INSERT` Outbox Event so a worker sends a notification after commit.

~~~mermaid
flowchart TD
    UC["EnrollLearner Use Case"] --> TX["BEGIN DB transaction"]
    TX --> UPDATE["UPDATE Course + version"]
    UPDATE --> INSERT["INSERT Enrollment"]
    INSERT --> OUT["INSERT Outbox Event"]
    OUT --> DECIDE{"All writes succeeded?"}
    DECIDE -- "Yes" --> COMMIT["COMMIT"]
    DECIDE -- "No" --> ROLLBACK["ROLLBACK"]
~~~

If the Outbox `INSERT` fails, Course and Enrollment must revert to their pre-transaction state. If `COMMIT` succeeds, all three changes become durable together.

| ACID Property | Meaning in This Example | Note |
| --- | --- | --- |
| **Atomicity** | All three writes commit together or undo together | Applies only to operations participating in the same transaction |
| **Consistency** | Invariants are protected by Domain, constraints, and logic | The database does not automatically know all business rules |
| **Isolation** | Concurrent transactions see and write data per chosen isolation level | Still needs versions, locks, constraints to prevent races |
| **Durability** | Confirmed commit means data is stored per DB guarantees | Losing response at `COMMIT` can leave the outcome **indeterminate** |

**A decorator does not automatically create ACID guarantees.** It only establishes a boundary. If the Outbox uses a separate autocommit connection, rolling back Course's connection does not undo Outbox.

### Database Transactions Are Not System-Wide Transactions

A database cannot undo an already-sent email or a payment request already executed by a provider. When multiple systems participate, design **Outbox, idempotency, Sagas, or compensation**, rather than treating a DB transaction as a cure-all for every side effect.

## 2. Counterexample: Use Case Importing ORM Transaction APIs

~~~typescript
// COUNTEREXAMPLE: Application directly depends on Prisma.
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

This snippet may work in a small app, yet introduces unnecessary coupling:

- Application must import `PrismaClient`.
- The Use Case knows the schema, column names, and how the ORM models transactions.
- Switching ORMs can force rewriting business flows.
- The Use Case cannot be tested purely using business-meaningful ports.
- Direct capacity checks and updates may not guard against concurrent races.
- When adding an Outbox, infrastructure code appears inside the same method.

An abstraction that merely renames `prisma.$transaction()` to `db.transaction()` while leaving the Use Case aware of connections and SQL **does not fully satisfy the Dependency Rule**.

## 3. What Is a Decorator in the Context of a Use Case?

A **Decorator** is an object sharing the same interface as the object it wraps while adding behavior before/after forwarding the call.

~~~typescript
export interface AsyncUseCase<Input, Output> {
  execute(input: Input): Promise<Output>;
}
~~~

A transactional decorator implements this idea:

~~~text
TransactionalUseCase.execute(input)
  BEGIN
  Construct adapters bound to the same transaction
  Construct the real Use Case
  await UseCase.execute(input)
  COMMIT if operation completed validly
  ROLLBACK if operation threw an error before COMMIT
  Return Result to caller once COMMIT is confirmed
~~~

The word "decorator" **does not require** `@Transactional` syntax. You can use a wrapper class, a pure function wrapper, a DI interceptor, or AOP. Options differ in how they manage transaction context, propagation, testability, and the risk of being bypassed on internal calls.

What must hold regardless of implementation style:

1. Application uses only Domain and inner-owned ports.
2. Transaction runner, connections, and sessions belong to the outer ring.
3. All write adapters within the same Unit of Work must use the same transaction context.
4. The controller receives a success result **after `COMMIT` is confirmed**.
5. Never confuse a normal `Result` return value with a rollback signal.

## 4. Dependency Direction vs. Runtime Call Flow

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

Arrows depict **source-code dependencies**, not data flow direction. At runtime, the Use Case calls the Repository interface; the SQL adapter implementation executes the query. Application **does not** import `SqlTransactionRunner` or concrete ORM types.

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
    U-->>W: Result (uncommitted)
    W->>T: COMMIT
    T-->>W: Commit confirmed
    W-->>C: Result
~~~

The `ENROLLED` result produced by the Use Case before `COMMIT` is only **tentative within the transaction scope**. The wrapper must not return it to the caller prematurely.

## 5. How Wide Should the Transaction Boundary Be?

"Wrapping the Use Case" does not mean **every line of processing in the Use Case must sit inside the DB transaction**. A long transaction can hold connections/locks across slow network calls or serialization.

| Step | Inside DB Transaction? | Explanation |
| --- | --- | --- |
| Parse HTTP JSON, validate types | Usually no | Fail-fast, DB not yet needed |
| Authenticate principal | Usually before transaction | Keep authentication frameworks out of Domain |
| Read consistent state for writing | May be needed | Depends on isolation and invariants |
| `UPDATE` Course + `INSERT` Enrollment | Yes | One atomic business outcome |
| `INSERT` transactional Outbox | Yes | Event must not exist if enrollment rolls back |
| Call payment/moderation provider | Usually no | Network cannot be rolled back by the DB |
| Format View Model / HTTP response | No | Presentation needs no held session |
| Send email or publish to broker | No; post-commit via outbox | Keep external I/O out of the transaction |
| Complex reporting queries | Can be read-only snapshot | Choose isolation based on data requirements |

A decorator wrapping all of `execute()` works well when the Use Case is primarily **a short DB unit of work** without prolonged external steps. For multi-phase processes, extract a smaller transactional command/commit handler and keep overall orchestration outside the DB transaction scope.

## 6. Domain Entity Knows Only Seat Invariants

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

`Course.reserveSeat()` is **pure domain** behavior: mutating the in-memory object without running SQL. The entity knows nothing about transactions, DB sessions, or HTTP Controllers.

If the Repository save fails, the `Course` object may have incremented `occupied` in memory; **that does not prove the data committed**. Never reuse the old object as a persisted snapshot after a version conflict or rollback.

The capacity model here is simplified to illustrate transactions. A real project must decide which Aggregate owns Course/Enrollment, which changes increment version, and whether learners can enroll multiple times.

## 7. Application Ports Do Not Accept SQL Sessions

The Use Case needs to load Course, check duplicate enrollments, create an Enrollment, and append an event for a worker to process after commit.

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

  // Database enforces UNIQUE(course_id, learner_id).
  // Constraint violation must fail the transaction.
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

These are **business-need ports**, not SQL/ORM mirrors. There is no `Prisma.TransactionClient`, `EntityManager`, or `DbContext` in the signatures.

**Important:** interfaces do not by themselves guarantee atomicity. Only when the implementations actually execute on the same transaction do the Course save and Outbox insert roll back together.

## 8. Use Case Enforces Policy Through Ports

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
      // Contract promises: no writes when returning conflict.
      return { kind: "REJECTED", reason: "VERSION_CONFLICT" };
    }

    // Errors in the next two steps must throw so the transaction rolls back.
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

**Conditions of this example:**

- `learnerId` comes from an authenticated principal at the input boundary. If an admin can enroll on behalf of someone else, distinguish actor/subject and check authorization inside.
- `exists()` is a helpful check yet **does not prevent races**: there must be a unique constraint on `(courseId, learnerId)` in the DB.
- `UPDATE` Course must include a version/guard so two requests cannot exceed capacity.
- Outbox is an `INSERT` into **the same database** as Course/Enrollment, not a call publishing directly to a broker.
- If `INSERT` Enrollment violates `UNIQUE` or Outbox insert fails, the exception must propagate through the runner to roll back the Course `UPDATE`.
- The example does not yet model idempotency to return the original `enrollmentId` after a lost `COMMIT` response; that is an extended design topic.

The Use Case contains no `BEGIN`, `COMMIT`, `ROLLBACK`, or SQL. It describes policy and a meaningful sequence of operations.

## 9. Mistake: Wrapping a Use Case with Global Repositories

~~~typescript
// COUNTEREXAMPLE: wrapper may not cover the actual I/O.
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

If the wrapper issues `BEGIN` on connection A while the Repositories keep running autocommit on connections B, C, and D, **`ROLLBACK` on A does not undo data from B/C/D**. You cannot infer atomic transactions merely from the presence of a decorator.

Two common mechanisms:

1. **Explicit transaction scope:** the runner begins a transaction and constructs Repository/Outbox adapters from **the same SQL session**; the Use Case is instantiated inside that scope.
2. **Framework-managed scoped context:** a container/interceptor automatically attaches the current session for repositories. This approach must be verified for each framework, especially with async calls and request concurrency.

The main example uses an **explicit scope** so the boundary is easy to see and test.

## 10. Transaction API Belongs to the Persistence Adapter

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

`SqlSession` and `SqlTransactionRunner` are **technical interfaces in the outer ring**, allowed to know SQL. The Use Case does not import them.

| Application Port | Persistence Adapter API |
| --- | --- |
| `saveIfVersionMatches(course, version)` | `execute(sql, params)` |
| `append(event)` | `INSERT INTO outbox_events ...` |
| Expresses what to do | Expresses how to do it |
| Used by Domain/Application within proper scope | Must not leak into Domain/Application |
| Can be faked in policy unit tests | Requires integration tests with DB/driver |

If the system uses an ORM instead of raw SQL, an equivalent session contract can still be used in the outer ring without changing the Domain.

## 11. SQL `TransactionRunner`: `BEGIN`, `COMMIT`, `ROLLBACK`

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

      return result; // Return only after COMMIT is confirmed.
    } catch (error) {
      if (!commitAttempted) {
        try {
          await client.query("ROLLBACK");
        } catch {
          // Production should log rollback failure and discard
          // the untrustworthy connection.
        }
      }
      // If error occurs once COMMIT is sent:
      // state may be indeterminate; do not assume rollback.
      throw error;
    } finally {
      client.release();
    }
  }
}
~~~

This is **illustrative code**, not yet a complete production transaction manager: how drivers create sessions, isolation levels, timeouts, connection health, and connection discard conditions must be configured properly.

Three vital rules:

1. Every query on `session` uses the same `client` held from `BEGIN` to `COMMIT`.
2. The runner **`await`s** all of `work(session)`; never commit while write promises remain pending.
3. Pre-`COMMIT` errors trigger a rollback attempt, yet losing connection during `COMMIT` **does not prove** the transaction rolled back. Handle unknown outcomes and idempotency.

## 12. Course Repository Bound to the SQL Session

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

The mapper protects the persisted data contract and constructs a **real Entity**, rather than forcing an ORM proxy to act as a Domain Entity. The `UPDATE` uses `version` to prevent overwriting stale snapshots and a capacity check to prevent overselling.

**Important condition:** every operation modifying `occupied`, `capacity`, or invariant-related state must use a consistent versioning/locking mechanism. If another write path skips `version`, optimistic checks may miss changes.

## 13. Enrollment and Outbox Adapters Sharing the Same Session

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

The implementations live in separate files yet receive the same `SqlSession` of the running transaction. **They never open a new connection or transaction inside each method.**

Illustrative constraints:

~~~sql
-- Configure via appropriate migrations; do not rerun blindly.
ALTER TABLE enrollments
  ADD CONSTRAINT unique_course_learner
  UNIQUE (course_id, learner_id);

ALTER TABLE courses
  ADD CONSTRAINT course_occupied_in_range
  CHECK (occupied >= 0 AND occupied <= capacity);

ALTER TABLE outbox_events
  ADD CONSTRAINT unique_outbox_event_id UNIQUE (event_id);
~~~

`UNIQUE` protects when two transactions both pass `exists()`. `CHECK` adds a final guardrail on capacity. If an `INSERT` throws, the runner must roll back the Course update as well; never swallow the error and commit halfway.

## 14. Transactional Decorator Instantiating the Use Case Inside the Transaction Scope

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

The wrapper creates a **Use Case instance for the current transaction**. It shares the exact `execute(input)` contract as the inner handler, so HTTP/CLI need not know SQL.

The advantage over `new Wrapper(existingUseCase, runner)` is that **Repository bindings are created from the freshly begun session**, eliminating the risk of holding onto an old autocommit connection.

## 15. Composition Root Wiring the Right Scoped Adapters

~~~typescript
// main/compositionRoot.ts — illustrative wiring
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

// pgPool, ids, clock provided at bootstrap.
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

The controller only needs one handler:

~~~typescript
type EnrollHandler = {
  execute(input: EnrollLearnerInput): Promise<EnrollLearnerResult>;
};

const handler: EnrollHandler = enrollHandler;
~~~

**The Composition Root is permitted to know concrete implementations** for wiring. The Use Case does not need to change if PostgreSQL is later replaced by another storage adapter.

Ensure **every entry point** executing the enrollment command (HTTP, CLI, message handlers) goes through the designed transaction boundary. A path calling the Use Case directly with autocommit adapters will break the atomicity guarantee.

## 16. External Configuration or AOP Instead of Hand-Written Decorators

Some DI/AOP frameworks provide transaction interceptors; they can be configured in the outer ring without modifying the Use Case class:

~~~text
# CONCEPTUAL configuration, not a specific framework's YAML syntax.
handler: EnrollLearner
interceptors:
  - transaction:
      datasource: primary
      propagation: join_current
      isolation: configured_for_workflow
      rollback_on: exception
scope: operation
~~~

The runtime proxy/interceptor opens the transaction, binds the appropriate session for repositories, invokes the handler, awaits the Promise, commits/rolls back, and cleans up the transaction context.

**Advantages:** less manual wrapper boilerplate; centralizes transaction policies, tracing, and metrics.

**Limitations:** behavior can be hidden; if DI wiring is wrong or a method does not go through the proxy, no transaction exists even though annotations/config look right.

### Annotations in Application Are a Trade-Off

~~~typescript
// Conceptual example of coupling that may appear.
@Transactional()
class EnrollLearner {
  // ...
}
~~~

If `@Transactional` is imported from an ORM/framework, Application depends on the outer layer. A self-defined framework-free marker annotation reduces import coupling, yet still puts transaction metadata inside business code. For strict separation, **external configuration or a composition wrapper** is usually clearer.

There is no absolute rule that "every annotation is wrong." Evaluate replaceability, coupling level, and flow transparency.

## 17. AOP Pitfalls: Self-Invocation, Context, and Proxies

Proxy-based frameworks require verification:

**Self-invocation:** an internal method calling `this.innerMethod()` may bypass the interceptor on `innerMethod()`. Behavior depends on the specific framework's proxy/weaving mechanism.

**Async propagation:** repositories may read the transaction context via async-local/thread-local storage. Verify context flows properly across `await`, callbacks, jobs, promise chains, and concurrent requests.

**Manual instantiation:** tests, CLIs, or workers calling `new EnrollLearner(...)` directly bypass advice registered in the DI container.

**Nested calls:** if Use Case A calls B, another proxy might open a new transaction rather than joining the active one.

**Lifecycle:** per-request/per-operation sessions must not live in singleton shared state or global variables easily mixed across requests.

**Method interception:** visibility, `final` methods, constructors, and how the framework builds proxies determine which methods are actually wrapped.

**How to protect:** run integration tests from real entry points, observe `BEGIN`/`COMMIT`, and confirm all adapters use the same connection. Manual decorators are usually easier to see; AOP fits when the team has strong infrastructure and testing.

## 18. "Code-Correct" Transactions Are Not Necessarily "Semantically Correct"

Distinguish three classes of events:

- **Use Case rejects before writing:** returning `REJECTED` normally is fine; the transaction has no changes to roll back.
- **One write succeeded, the next write failed:** all writes in the same transaction must roll back.
- **`COMMIT` was sent yet response was lost:** may have committed or not; handle **unknown outcomes**.

These cases affect Result mapping, retries, and idempotency differently. Merely seeing `execute()` wrapped in a `TransactionalUseCase` class does not prove all cases are handled properly.

---

## 19. A `REJECTED` Result Does Not Automatically Trigger `ROLLBACK`

A typical transaction runner works as follows:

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

If the Use Case returns an object such as:

~~~typescript
{ kind: "REJECTED", reason: "ALREADY_ENROLLED" }
~~~

then the Promise **resolved normally** by JavaScript rules. The runner does not automatically know `REJECTED` means "undo all changes."

### Three Safe Design Patterns

**1. Reject before any write statements.** Validate input, authorization, status, and determinable conditions up front, then write. That is the approach used in `EnrollLearner`: normal rejections occur before writing; `VERSION_CONFLICT` is a conditional `UPDATE` outcome guaranteeing nothing changed.

**2. Throw to force rollback when failure occurs after writing.** If `INSERT` Enrollment violates a unique constraint after `UPDATE` Course succeeded, the adapter must throw; the wrapper rolls back, and an outer boundary can translate that specific error into a Result.

**3. Explicit transaction outcome / rollback-only signal.** Some transaction managers allow marking rollback-only or returning a dedicated `TransactionOutcome`. This fits when business logic wants to express expected post-write failures without throwing exceptions, provided semantics are explicitly defined and tested.

Example mapping errors **only after the transactional handler has failed**:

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
      // Adapter/runner must have rolled back before reaching here.
      return {
        kind: "REJECTED",
        reason: "ALREADY_ENROLLED"
      };
    }
    throw error;
  }
}
~~~

This code **illustrates layered error handling**. In production, the SQL adapter must identify the exact constraint to raise the appropriate error; if rollback failed or `COMMIT` is indeterminate, never claim the transaction rolled back.

**Never catch-all and return `REJECTED` inside the Use Case itself after an `UPDATE`**, because the decorator might `COMMIT` partial changes.

## 20. Nested Use Cases and Transaction Propagation

Suppose Use Case A calls Use Case B, and both have transactional decorators. Nested transaction behavior must be designed intentionally.

| Strategy | Meaning | Consequence |
| --- | --- | --- |
| **Join current** | B joins A's transaction if one is active | Commit/rollback together; must share context |
| **Create new** | B creates an independent transaction | B can commit while A rolls back |
| **Savepoint / Nested** | B uses a savepoint inside parent transaction | No independent commit; depends on DB/framework |
| **No transaction** | B runs outside transaction | Requires accepting separate consistency semantics |

Names like `REQUIRED`, `REQUIRES_NEW`, or `NESTED` appear in certain frameworks, yet **actual semantics and limits must be verified for your stack**, never assumed uniform.

### Dangerous Case

~~~text
A starts Transaction TA
  B starts Transaction TB on another connection
    INSERT notification_job
    COMMIT TB
  A continues updating Course
  A encounters an error
  ROLLBACK TA

Result: notification_job committed even though Course did not succeed.
~~~

This can be valid behavior **if** B is designed as an independent task with compensation. But if the requirement is one atomic workflow, that configuration is wrong.

**Recommendation:** place transaction boundaries at **the level of the business work requiring atomicity**, instead of automatically wrapping every service method in its own transaction and hoping they coordinate properly.

### Self-Invocation and Proxies

With proxy-based AOP, a `this.innerMethod()` call may bypass the proxy and skip transaction advice on that method. This is a **possible limitation**, not universal across all frameworks. Integration tests along real call paths expose it.

## 21. Isolation and Concurrency: A Decorator Does Not Prevent Overselling

Two learners contend for the last seat:

~~~text
Course has capacity=10, occupied=9, version=12.

Transaction A reads version=12, 1 seat left.
Transaction B reads version=12, 1 seat left.
A increments occupied to 10, writes version=13.
B also tries writing from snapshot version=12.
~~~

Without concurrency protection, both Enrollments could be created while the Course counter reflects only one seat. A transaction by itself does not guarantee every isolation level prevents every race.

In our implemented example:

~~~sql
UPDATE courses
SET occupied = $2, version = version + 1
WHERE course_id = $1
  AND version = $3
  AND enrollment_state = 'OPEN'
  AND occupied < capacity;
~~~

Two transactions using the same `expectedVersion` cannot both `UPDATE` successfully. Add `UNIQUE` on the learner/course pair and ensure **all write paths modifying the Aggregate follow the versioning/locking policy**.

| Anomaly or Risk | Example | Mitigation to Consider |
| --- | --- | --- |
| **Lost update** | Two writes from the same stale snapshot | Version check or row lock |
| **Non-repeatable read** | Reading the same row twice sees different values | Appropriate snapshot/isolation |
| **Phantom** | Two queries with same predicate see different row sets | Serializable/predicate locks or redesign |
| **Write skew** | Two transactions update different rows and jointly break cross-row invariant | Constraints, locks/serializable, or Aggregate change |
| **Deadlock** | Two transactions lock resources in opposite order | Consistent lock ordering, bounded retries |
| **Duplicate Enrollment** | Two requests pass `exists` check concurrently | Unique constraint and conflict handling |

`READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE` offer database-specific guarantees. **Never blindly raise isolation**; identify invariants, locks/constraints, costs, and serialization-failure handling.

## 22. Avoid Holding Transactions Across Slow External Calls

A Use Case might moderate content through a provider, call payments, or send email. If a slow network call sits inside a DB transaction callback, connections and locks may be held for a long time, and DB rollback still cannot undo external side effects.

~~~typescript
// COUNTEREXAMPLE: holding a transaction while waiting externally.
return runner.run(async session => {
  const course = await repository(session).load(courseId);
  const decision = await externalReviewApi.review(course);
  await repository(session).save(course, decision);
});
~~~

Risks:

- Network waiting increases transaction duration and connection hold time.
- Timeouts/provider retries put pressure on the DB and locks.
- The provider may have saved the review or charged a fee even if the DB rolls back.
- After the provider responds, Course data may have changed; the decision rests on a stale snapshot.
- Retrying the entire transaction may call the provider multiple times.

An alternative workflow:

~~~mermaid
flowchart TD
    INPUT["Receive request + auth"] --> PREP["Prepare data / versioned snapshot"]
    PREP --> EXTERNAL["Call provider outside DB transaction"]
    EXTERNAL --> TX["BEGIN short transaction"]
    TX --> RECHECK["Re-verify version, permissions, invariants"]
    RECHECK --> WRITE["UPDATE Entity + INSERT Outbox"]
    WRITE --> COMMIT["COMMIT"]
    COMMIT --> WORKER["Worker processes side effects post-commit"]
~~~

This approach must **re-verify preconditions** before writing. If a review applies only to a specific content hash, commit must verify the current content still matches the reviewed hash. For complex workflows, a Saga/state machine can be more suitable than a single decorator.

## 23. Transactional Outbox for Post-Commit Side Effects

Instead of sending a message or email inside the transaction, the Use Case writes only a **durable intent** into an Outbox table in the same database.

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

Core guarantee: if Course/Enrollment rolls back, the Outbox event rolls back too. If commit succeeds, a durable event exists for a worker to continue even after the request process stops.

**Not exactly-once delivery:** the worker can publish successfully and crash before marking delivered. Next time it may resend. Consumers need deduplication/idempotency based on `eventId` and an appropriate business key.

The Outbox needs claim policies for multiple workers, retry/backoff, dead-letter handling, backlog observability, and protection of personal data in payloads. Those belong to integration/worker adapters, not Domain Entities or Presenters.

## 24. Lost `COMMIT` Responses and Idempotency Requirements

A scenario that can happen:

~~~text
Client sends enrollment request.
Server runs all SQL successfully.
Server sends COMMIT.
Connection drops before server receives COMMIT response.
Server does not know whether the transaction committed.
Client resends the same request.
~~~

If the server assumes the first transaction rolled back and creates a new command, it can cause duplicate side effects or inconsistent results.

Mitigations:

- Client provides a **stable idempotency key / `requestId`** for the same intent.
- Database has `UNIQUE` constraints on `(courseId, learnerId)` and `eventId`.
- Store **command result / idempotency record** in the same transaction to replay the exact outcome.
- When outcome is unknown, look up by `requestId`/business identity instead of retrying unconditionally.
- Never generate a new `requestId` on each retry of the same intent.
- Distinguish **`REJECTED`**, **`COMMITTED`**, and **`UNKNOWN`** in operational error handling.
- Never return "enrolled" to the caller before `COMMIT` is confirmed, nor assert "not recorded" when it might have committed.

Extended input example:

~~~typescript
export type IdempotentEnrollInput = Readonly<{
  courseId: string;
  learnerId: string;
  requestId: string;
}>;
~~~

This is a **design extension** beyond the earlier `EnrollLearner`. Returning the exact `enrollmentId` on retry requires an idempotency table storing committed outcomes and verifying key ownership. Merely adding a `requestId` field does not automatically provide idempotency.

## 25. Retry Only Appropriate Errors and Safely Repeatable Operations

Serialization failures, deadlock victims, and certain transient errors may permit retries. However, do not wrap every transaction in an unbounded retry loop.

A **conceptual** helper:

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
      // Production requires bounded backoff/jitter.
    }
  }
  throw new Error("UNREACHABLE");
}
~~~

**Preconditions before retrying:**

1. Verified that the error is *retriable* per database/driver.
2. The prior attempt **rolled back or never started committing** per reliable evidence.
3. Each attempt **reloads fresh snapshots and re-applies Domain policy**, never reusing an Entity mutated during a failed attempt.
4. No non-idempotent external provider calls inside the retried section.
5. Bounded attempt count, backoff, timeouts, and metrics.
6. Indeterminate `COMMIT` errors are **never** treated the same as pre-`COMMIT` serialization failures.

Version conflicts are meaningful Use Case outcomes; automatically retrying the whole Use Case is a **deliberate application policy**, not default decorator behavior.

## 26. Read-Only Use Cases Have Different Transaction Policies

Not every Use Case needs a write transaction:

| Use Case | Typical Appropriate Policy | Reason |
| --- | --- | --- |
| `GetCourseSummary` running one query | Need not open explicit transaction | A single snapshot query may suffice |
| `GetRevenueReport` running multiple queries | Read-only snapshot when needed | Avoids aggregating mismatched points in time |
| `EnrollLearner` writing Course/Enrollment/Outbox | Short write transaction | Must commit together |
| `PublishCourse` writing state and event | Write transaction / atomic commit | Invariants and outbox |
| `SendWelcomeEmailWorker` | Small transaction to claim/mark; email I/O outside | Do not hold DB transaction while sending email |

Do not automatically wrap **every `GET`** in a long write transaction. At the same time, a multi-step read query requiring strong consistency may still need a read-only transaction at an appropriate isolation level.

## 27. Unit Testing the Use Case Without SQL Transactions

When Application accepts only ports, testing business logic with fake Repositories and Outbox is straightforward.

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

test("closed Course produces no write commands", async () => {
  const f = fixture(new Course("c1", "CLOSED", 10, 2));

  const result = await f.useCase.execute({
    courseId: "c1", learnerId: "l1"
  });

  assert.deepEqual(result, {
    kind: "REJECTED", reason: "COURSE_CLOSED"
  });
  assert.deepEqual(f.calls, ["load", "exists"]);
});

test("eligible: persists in proper order", async () => {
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

test("already enrolled does not increment seats", async () => {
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

These tests protect **policy and orchestration order**. They do not prove the transaction actually rolls back on the database; that is the responsibility of wrapper/integration tests.

## 28. Unit Testing the Transactional Decorator

A fake runner can verify the wrapper returns Result only after `COMMIT` and routes errors to `ROLLBACK`.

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

test("COMMIT happens before wrapper returns result", async () => {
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

test("exception in Use Case leads to rollback", async () => {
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

test("normal REJECTED resolution still commits", async () => {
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

The third test verifies an **important design characteristic**, not a bug in the runner: if the Use Case wants rollback after writing, it must signal using a mechanism the runner understands; a plain `REJECTED` value does not roll back by itself.

## 29. Integration Tests Proving True Atomicity

To ensure all three adapters share one connection and roll back properly, fault injection against a real database/ORM is needed.

### Outbox Insert Failure Case

~~~text
GIVEN
  Course C has capacity=10, occupied=4, version=7
  Learner L has no Enrollment yet
  Outbox INSERT is configured to fail in test

WHEN
  TransactionalUseCase.execute({ courseId: C, learnerId: L })

THEN
  Does not return ENROLLED
  SELECT courses: occupied still 4, version still 7
  SELECT enrollments: no C-L pair
  SELECT outbox_events: no matching event
  Connection/transaction scope closed properly
~~~

This tests **between write statements**, not merely mocking `SqlSession.execute()`. A fake can log `ROLLBACK` yet never roll back a real row.

### Contention for the Last Seat Case

~~~text
Course has capacity=10, occupied=9, version=12.

Transactions A and B both load version=12.
Both A and B attempt to enroll.
Expectation:
  At most one transaction writes successfully.
  occupied does not exceed 10.
  Enrollment count matches taken seats.
  Only the committed Enrollment has an outbox event.
~~~

Use a **barrier/latch** to coordinate the two contending transactions instead of just `sleep()` hoping to trigger a race.

### Practical AOP Verification

If using a framework interceptor, tests must invoke through the **real entry point** (HTTP/DI proxy), not just `new EnrollLearner(...)`. Verify that advice runs, sessions are shared, and self-invocation/nested calls do not bypass the transaction.

### Unknown `COMMIT` Case

A fault injection dropping the `COMMIT` response must confirm the outer layer **does not assert rollback**; if idempotency is supported, status can be queried by `requestId`.

## 30. Architecture Tests Preserving the Dependency Rule

Import rules can be expressed conceptually:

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

Examples of imports to block **inside Domain/Application**:

~~~typescript
import { PrismaClient } from "@prisma/client";
import { EntityManager } from "typeorm";
import { SqlSession } from "../adapters/persistence/SqlTransaction";
import {
  TransactionalUseCase
} from "../adapters/transaction/TransactionalUseCase";
~~~

Use `dependency-cruiser`, ESLint import restrictions, ArchUnit, or equivalent tools. **Architecture tests must pair with integration tests**, because having zero reverse imports does not guarantee adapters truly share one transaction.

## 31. Observing Transactions in Operations

A transactional wrapper is a useful place to measure:

- Counts of started, committed, rolled-back, and **unknown-outcome** transactions.
- Connection hold duration, transaction duration, connection pool saturation.
- Version conflicts, deadlocks, and serialization retries.
- Outbox insert failures and outbox backlog size.
- Time from commit until an event is processed by broker/consumer.
- Correlation/request IDs to investigate why an enrollment did or did not persist.
- Timeout rates and driver rollback/commit error rates.

**Never log personal data or sensitive connection strings.** Distinguish logging "Use Case produced Result `ENROLLED`" from "`COMMIT` confirmed by database": only the latter proves the transaction completed per contract.

Response DTO/Presenter formatting should run **after the transaction ends**, avoiding lazy ORM relations inside Presenters that silently execute SQL during rendering.

## 32. Refactoring a Use Case Currently Calling a Transaction Manager

An incremental strategy:

1. **List tables and side effects** needing consistency per Use Case.
2. **Write baseline tests**: success, mid-write errors, conflicts, and rollbacks.
3. **Extract Domain Entities and application ports** if logic is mixed with ORM/SQL.
4. **Move I/O into persistence adapters**, ensuring Row/ORM → Entity mapping is valid.
5. **Build a transaction runner** accepting callbacks and managing connection/`BEGIN`/`COMMIT`/`ROLLBACK`.
6. **Create the decorator in the composition root**, instantiating adapters sharing the session.
7. **Audit Result branches and exceptions**, especially `REJECTED` after writes.
8. **Move network side effects outside the transaction**, using Outbox where needed.
9. **Define isolation / optimistic checks / constraints** for concurrent invariants.
10. **Check all entry points** (HTTP, CLI, workers) use the right wrapper or policy.
11. **Run integration/concurrency/architecture tests**, then remove old transaction API calls from the Use Case.
12. **Monitor metrics post-deployment** to catch long transactions, deadlocks, and backlog growth.

~~~mermaid
flowchart LR
    OLD["Use Case calling ORM transaction directly"]
      --> PORT["Inner ports"]
    PORT --> CORE["Pure Use Case"]
    PORT --> ADAPTER["SQL Repository/Outbox adapters"]
    ADAPTER --> SCOPE["Shared scoped session"]
    SCOPE --> WRAP["Transactional Decorator"]
    WRAP --> ROOT["Composition Root"]
    ROOT --> TEST["Rollback / Concurrency / Architecture tests"]
~~~

You do not need to change ORMs/databases or split into microservices to perform this refactor. **What mainly changes is ownership of the transaction mechanism**, not the business goal.

## 33. Transaction Boundary Selection Matrix

| Situation | Usually Appropriate Implementation | What to Verify |
| --- | --- | --- |
| Use Case writes a few tables in one DB | Transaction decorator with shared session | All writes belong to one transaction |
| Entity + Outbox in same DB | Transactional outbox | Roll back together |
| Single small read-only query | Write transaction unnecessary by default | Is freshness/consistency sufficient? |
| Multi-query report | Read-only snapshot | Isolation and performance |
| Provider call taking several seconds | Phase outside transaction + revalidate | Snapshot/version still valid |
| Nested Use Cases | Clear propagation policy | No unintended independent commits |
| Project with solid DI/AOP | External interceptor configuration | Proxies, async context, self-invocation |
| Project wanting explicit scopes | Explicit decorator/factory | Scoped adapters share session |
| Business error detected after write | Rollback signal or rollback-only | Never commit a `REJECTED` result |
| Lost `COMMIT` response | Idempotency + reconciliation | Never assume rollback |
| Multiple DBs / providers | Saga / outbox / compensation | Never pretend one DB transaction covers all |
| Contended resource across requests | Locks / conditional updates / versions | Real concurrent transaction tests |

## 34. Common Anti-Patterns

| Symptom | Consequence | Fix |
| --- | --- | --- |
| Use Case calls ORM transaction API | Infrastructure coupling, breaks Dependency Rule | Outer wrapper/config |
| Framework transaction annotation in Application | Framework types leak into core | External config or deliberate pure interface |
| Decorator opens transaction while repo uses autocommit | Partial commit | Scoped repos sharing session |
| Outbox and Course on different connections | Non-atomic rollback | Shared connection/transaction |
| `REJECTED` after write still resolves Promise | Runner commits unintended data | Fail-fast, rollback signal/only |
| `COMMIT` timeout treated as rollback | Duplicate retries or wrong state | Unknown outcome / reconciliation |
| Calling email/HTTP inside transaction | Non-rollbackable I/O, long locks | Outbox / separate phase |
| Unbounded retries on all DB errors | Repeated side effects, load spikes | Error classification, max attempts, backoff |
| Self-invocation bypasses proxy | Transaction advice does not run | Integration test / explicit wrapper |
| Singleton stores mutable session | State leaks across requests | Per-operation session scope |
| Nested Use Case accidentally opens new tx | B commits, A rolls back | Propagation policy |
| Missing unique/version/constraints | Oversell, lost updates, duplicates | DB constraints + optimistic/locks |
| Returning HTTP success before `COMMIT` | Client receives wrong outcome | Wrapper awaits commit |
| Presenter triggers lazy ORM relations | I/O outside transaction | Map pure DTOs at boundary |
| Only fake transaction unit tests | Fails to catch multi-connection bugs | Integration / fault injection |

**There is no rule saying "every Use Case must have `@Transactional`."** Protect the right consistency unit at a reasonable transaction cost.

## 35. Applied Questions

**A.** The Use Case imports no SQL, yet the decorator opens transaction A while Repositories use autocommit connection B. Is atomicity achieved?

*Answer:* No. Source boundaries may look right, yet writes do not share a transaction. Supply a shared session/context.

**B.** `EnrollLearner` updates Course, then returns `{ kind: "REJECTED" }` because Outbox write failed and the exception was caught. What can happen?

*Answer:* The runner may `COMMIT` because the Promise resolved. Let the error drive rollback or use an explicit rollback-only contract.

**C.** Can `@Transactional` be placed directly on Application?

*Answer:* Technically yes, yet if the annotation comes from an ORM/framework it creates coupling. Outer configuration preserves the Dependency Rule better; a pure marker is a deliberate trade-off.

**D.** Two requests both read the last seat. Does a transaction decorator automatically prevent both writes from succeeding?

*Answer:* No. You need optimistic versioning, conditional updates, appropriate locks/isolation, and constraints; test real concurrency.

**E.** An external payment provider responds slowly. Should the DB transaction stay open while calling the provider?

*Answer:* Usually no. Consider splitting phases, snapshots/versions, outbox, or sagas; the DB cannot roll back provider side effects.

**F.** Transaction `COMMIT` was sent, connection drops before receiving response. What is the outcome?

*Answer:* Possibly **indeterminate**. Do not assert rollback; use idempotency/reconciliation to look up true state.

**G.** Use Cases A and B each have wrappers; B commits before A rolls back. Is this an atomic workflow?

*Answer:* No. If they must share a transaction, B must join A's scope or use an atomic port; if independent, design compensation.

**H.** The Outbox worker publishes successfully then loses connection before marking delivered, and publishes again. Was the prior DB transaction buggy?

*Answer:* Not necessarily. That is the nature of asynchronous delivery; consumers/workers need idempotency by event ID.

**I.** Does a simple `GET` Course API need the same write transaction decorator as `EnrollLearner`?

*Answer:* No. Choose policy by required consistency and cost—a simple query or read-only snapshot may suffice.

**J.** Fake transaction tests log `BEGIN`/`COMMIT`/`ROLLBACK` in order—can integration tests be skipped?

*Answer:* No. Fakes do not verify adapters share one connection, real DB rollback, row locks, or active unique constraints.

**K.** An application service calls `this.inner()` expecting AOP transactions on `inner` to work. Is that guaranteed?

*Answer:* Not in several proxy-based AOP mechanisms. Verify framework and real call paths, or use explicit composition.

**L.** Serialization errors are retryable. Should you retry a Use Case that called an email provider inside the transaction?

*Answer:* Not by default. Retries can resend emails. Separate side effects, use outbox/idempotency, and retry only when rollback is confirmed.

**M.** To return the exact `enrollmentId` after client retries on `COMMIT` timeout, is `UNIQUE(courseId, learnerId)` alone enough?

*Answer:* Not enough to replay **the exact result**. You need an idempotency record/command result or an authorization-checked lookup persisted atomically by `requestId`.

## 36. Transaction Decorator Review Checklist

- [ ] Writes needing to commit together are clearly identified.
- [ ] Domain/Application import no ORM/SQL transaction APIs.
- [ ] Decorator or transaction config sits in the outer ring per the Dependency Rule.
- [ ] Transaction runner opens and closes one clear transaction scope.
- [ ] `CourseRepository`, `EnrollmentRepository`, and `OutboxWriter` share one session.
- [ ] All write promises are awaited before `COMMIT`.
- [ ] Callers receive success only after `COMMIT` is confirmed.
- [ ] `REJECTED` branches after writes do not accidentally commit.
- [ ] Technical errors, business rejections, conflicts, and unknown outcomes are distinguished.
- [ ] `COMMIT` timeouts are not assumed to be rollbacks.
- [ ] Optimistic versioning / locking / constraints guard races and capacity.
- [ ] Isolation level matches invariants and is tested on a real DB.
- [ ] Transactions are not held across network calls, Presenters, or unnecessary serialization.
- [ ] Outbox is written atomically and workers/consumers handle duplicates.
- [ ] Nested Use Cases have clear propagation policies.
- [ ] AOP proxies, async context, and self-invocation are verified if using a framework.
- [ ] Retries apply only to eligible errors, are bounded, and do not repeat side effects.
- [ ] Use Case unit tests use SQL-independent fake ports.
- [ ] Decorator unit tests protect ordering and rollback signaling.
- [ ] DB integration tests verify real rollbacks and concurrency.
- [ ] Architecture tests block imports from the core to ORMs/adapters.
- [ ] Observability distinguishes committed, rolled back, and unknown.
- [ ] All entry points calling the same Use Case pass through the designed transaction boundary.

## 37. Summary

**Using a decorator or external configuration to wrap a Use Case in a transaction** adds atomicity without coupling business policies to SQL, ORMs, or frameworks:

- **Domain** protects Entity invariants; knows nothing of `BEGIN`/`COMMIT`.
- **Application** defines ports, goal execution order, and business-meaningful `Result`s.
- **Persistence adapters** implement ports with SQL/ORMs, map data, and handle constraints.
- **Transactional decorator/runner** creates one session, runs the Use Case with scoped adapters, commits or rolls back, and returns success only when commit is confirmed.
- **Composition root** is the legitimate place to wire implementations, select policies, and attach transactions.
- **AOP/configuration** reduces boilerplate yet requires integration tests for proxies, nested calls, and async contexts.
- **`REJECTED` does not auto-rollback** if the Promise resolves; post-write failures need a rollback mechanism understood by the runner.
- **Transactions do not replace concurrency control**: isolation, versioning, conditional updates, and constraints are still needed.
- **Outbox/idempotency** handle external side effects outside a DB transaction's reach.
- **Indeterminate commits** require reconciliation, never assuming rollback.

The final question before marking a Use Case transactional: **"If we swap the ORM without editing the Use Case, do all three writes still share one transaction; if the Outbox `INSERT` fails, do all roll back; and if the `COMMIT` response is lost, does the system avoid asserting a false outcome?"** Answering and verifying all three proves the transaction boundary has real value.
