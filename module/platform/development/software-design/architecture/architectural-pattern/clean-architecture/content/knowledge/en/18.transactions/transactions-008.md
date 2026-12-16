# Testing Write Failures, Concurrent Updates, and Consistency Violations

## 1. Why Must Transactions Be Tested with Bad Scenarios?

In a learning platform, when a learner registers for a class with only **one seat left**, the system may have to create an Enrollment, decrement available seats, and write an event to send a notification. If you only test the case where every statement succeeds, you do not yet know whether the system is correct when **the second statement fails**, **two people register concurrently**, or **the database commits yet the application loses connection before receiving the response**.

Three failure classes to distinguish:

1. **Mid-flight write failure:** some statements have run, and a later statement throws an error. Within the same database transaction, uncommitted changes must roll back.
2. **Concurrent updates:** two flows read the same state and both write. Individual calls appear valid, yet the final result may oversell seats, overwrite data, or create duplicate records.
3. **Consistency violation:** final data fails invariants—for example, negative available seats, an Enrollment without a matching seat hold, the same learner enrolled twice, or a notification recorded without a corresponding business transaction.

This lesson is about **how to design and test transactional guarantees**, not just how to call a transaction API. In **Clean Architecture**, the Domain defines rules, Application defines atomicity needs and use case steps, and persistence adapters/database implement transaction mechanics following the **Dependency Rule**.

### Learning Objectives

After this lesson, learners can:

- Construct **observable, testable invariants** before writing transactions.
- Distinguish database transaction rollback from failures of external APIs/queues outside the transaction.
- Test controlled failures at transaction checkpoints and inspect **all state after failure**.
- Design reproducible concurrency tests for **duplicate registration**, **overselling**, **lost updates**, and version conflicts.
- Verify unique constraints, conditional updates, isolation, deadlock/retry, and transactional outbox with a real database.
- Place repository/transaction ports in the Application layer, keeping ORMs and transaction APIs out of the Domain.

## 2. Defining Invariants Before Choosing a Transaction Approach

Running example: a learner registers for a course belonging to a tenant; the course has **availableSeats** and can accept registrations only when its status is **OPEN**.

| Code | Invariant That Must Always Hold | How to Observe After Test |
| --- | --- | --- |
| INV-01 | `availableSeats` is non-negative | `SELECT availableSeats`; `CHECK` constraint |
| INV-02 | At most one Enrollment per tenant + learner + course | `GROUP BY` and unique constraint |
| INV-03 | Each newly created registration consumes exactly one seat | Count of new Enrollments matches seat decrement |
| INV-04 | When registration fails before commit, no new record/seat change/outbox remains | Compare before/after snapshots |
| INV-05 | When Enrollment creation succeeds, one outbox event is written in the same transaction | Query outbox event by `enrollmentId` |
| INV-06 | No new registration for a `CLOSED` course or one with no seats left | Use case outcome and database state |
| INV-07 | Replaying an existing registration creates no new record and decrements no extra seat | Call twice with the same business key |

Invariants need **clear owners**:

- **Domain:** the rule "only an `OPEN` course with available seats can accept learners," and the initial state of an Enrollment.
- **Application:** deciding a new registration is one unit of work; the contract requires **Enrollment + seat decrement + outbox** to succeed or fail together.
- **Persistence Adapter:** transaction, conditional update, unique constraints, contention detection.
- **Database:** cross-process integrity protection via constraints/locking/isolation.
- **Outbox Worker:** publishing events after commit, retries, and handling potential duplicate sends.

**Important note:** the Domain checking seat availability at read time **is not enough** under concurrency. The adapter/database must re-check seat availability **right inside the atomic write operation**.

### 2.1. Pre/Post Condition Table

Suppose the course starts `OPEN` with 2 seats left and zero Enrollments or outbox events in the test scope.

| Action | New Enrollments | `availableSeats` | New Outbox |
| --- | ---: | ---: | ---: |
| Do not call use case | 0 | 2 | 0 |
| One successful registration | 1 | 1 | 1 |
| Repeat same learner/course after success | Still 1 | Still 1 | Still 1 |
| Mid-transaction error, successful rollback | 0 | 2 | 0 |
| Two different learners register when 1 seat remains | Total 1 | 0 | 1 |
| Two requests from same learner run concurrently | Total 1 | Decremented by 1 | 1 |

These values are **outcomes that must be proven** by querying a real database, not values returned by a fake repository scripted for the scenario.

## 3. Transaction Boundaries in Clean Architecture

### 3.1. Distinguishing Source-Code Dependency Direction from Execution Flow

An arrow **A → B** in the diagram below represents **source code A depends on B**.

~~~mermaid
flowchart TB
  subgraph OUTER["Infrastructure and Interface Adapters"]
    HTTP["HTTP Controller"]
    PRISMA["Prisma Enrollment Transaction Adapter"]
    DB["PostgreSQL"]
    OUTBOX["Outbox Worker"]
    ROOT["Composition Root"]
  end
  subgraph APP["Application"]
    UC["RegisterLearner Use Case"]
    QUERY["CourseReader Port"]
    TX["RegistrationTransaction Port"]
  end
  subgraph DOMAIN["Domain"]
    POLICY["RegistrationPolicy"]
    COURSE["CourseSnapshot"]
  end
  HTTP --> UC
  UC --> QUERY
  UC --> TX
  UC --> POLICY
  QUERY --> COURSE
  POLICY --> COURSE
  PRISMA --> TX
  PRISMA --> QUERY
  PRISMA --> DB
  OUTBOX --> DB
  ROOT --> HTTP
  ROOT --> PRISMA
  ROOT --> UC
~~~

The Use Case does not import **`PrismaClient`**, **`TransactionClient`**, SQL transaction types, HTTP SDKs, or queue clients. It only knows a business-meaningful port: **registering a learner as an atomic operation**.

**Dependency Injection** supplies the concrete adapter to the Use Case. **Dependency Inversion** keeps the contract on the consumer's side so the adapter depends on the port and Domain rather than the Use Case depending on the adapter.

### 3.2. Where Should the Transaction Live?

Within a use case, two common styles exist:

| Contract Style | When Suitable | What to Avoid |
| --- | --- | --- |
| One business port executing the whole atomic task | Creating enrollment, reserving seat, and writing outbox in the same DB | Do not push new policy decisions into the adapter |
| Application-side Unit of Work / transaction port | Multiple repositories coordinating under a clear transaction scope | Do not pass `Prisma.TransactionClient` into Application callbacks |

This lesson chooses **`RegistrationTransaction.registerAtomically()`**: a narrow port with a clear contract. The adapter uses an internal transaction. Not every small operation needs a general Unit of Work abstraction.

## 4. Example Model and Transaction Boundary

### 4.1. Logical Flow

~~~mermaid
sequenceDiagram
  participant C as Controller
  participant U as RegisterLearner
  participant R as CourseReader
  participant D as RegistrationPolicy
  participant T as RegistrationTransaction
  participant B as PostgreSQL
  C->>U: execute(actor, courseId)
  U->>R: findForTenant(courseId, tenantId)
  R-->>U: CourseSnapshot
  U->>D: assertCanRegister(course)
  Note over U: Early check, does not replace write-time protection
  U->>T: registerAtomically(command)
  T->>B: BEGIN
  T->>B: INSERT enrollment
  T->>B: UPDATE course WHERE OPEN AND seats > 0
  T->>B: INSERT outbox event
  T->>B: COMMIT
  T-->>U: CREATED / ALREADY_ENROLLED
  U-->>C: Application result
~~~

Inside the transaction, if an error occurs after `INSERT` but before `COMMIT`, transaction rollback must return the database to its pre-request state. If `INSERT` hits a unique conflict on the business key, the adapter returns **`ALREADY_ENROLLED`** and deducts no additional seats.

**Why `INSERT` before decrementing seats?** When the same learner resends a request, the unique constraint detects the duplicate before modifying seat counts. If you decrement seats first and then hit duplicate detection, the transaction can still roll back, yet this order clarifies idempotent semantics. **Never rely on statement order instead of constraints**; both still require a transaction.

### 4.2. Pure Domain Policy

~~~ts
// src/domain/registration-policy.ts
export type CourseSnapshot = Readonly<{
  id: string;
  tenantId: string;
  status: "OPEN" | "CLOSED";
  availableSeats: number;
}>;

export class RegistrationError extends Error {
  constructor(
    public readonly code: "COURSE_CLOSED" | "NO_SEATS",
  ) {
    super(code);
  }
}

export class RegistrationPolicy {
  assertCanRegister(course: CourseSnapshot): void {
    if (course.status !== "OPEN") {
      throw new RegistrationError("COURSE_CLOSED");
    }
    if (
      !Number.isSafeInteger(course.availableSeats) ||
      course.availableSeats <= 0
    ) {
      throw new RegistrationError("NO_SEATS");
    }
  }
}
~~~

The Domain expresses business-meaningful conditions; it **does not use SQL** to guard those conditions. When seat counts change between check time and write time, the adapter must use conditional updates and return the appropriate error.

### 4.3. Application-Owned Ports

~~~ts
// src/application/registration-ports.ts
import type { CourseSnapshot } from "../domain/registration-policy";

export interface CourseReader {
  findForTenant(
    courseId: string,
    tenantId: string,
  ): Promise<CourseSnapshot | null>;
}

export type RegisterCommand = Readonly<{
  enrollmentId: string;
  tenantId: string;
  learnerId: string;
  courseId: string;
}>;

export type RegisterResult =
  | Readonly<{ outcome: "CREATED"; enrollmentId: string }>
  | Readonly<{ outcome: "ALREADY_ENROLLED"; enrollmentId: string }>;

export interface RegistrationTransaction {
  /**
   * Guarantees within the SAME database transaction:
   * 1. At most one enrollment per tenant/learner/course.
   * 2. If newly created: deduct exactly 1 seat when course is OPEN with seats left.
   * 3. Write exactly one outbox event for a new registration.
   * 4. Error before COMMIT: retain no partial changes.
   */
  registerAtomically(command: RegisterCommand): Promise<RegisterResult>;
}

export interface EnrollmentIdGenerator {
  nextId(): string;
}
~~~

The **prose contract** is just as important as the TypeScript signature. A fake, Prisma adapter, or SQL adapter is genuinely interchangeable only if all satisfy the commitments stated in the port.

### 4.4. Use Case Orchestrating Without Managing Connections

~~~ts
// src/application/register-learner.ts
import { RegistrationPolicy } from "../domain/registration-policy";
import type {
  CourseReader, RegistrationTransaction,
  EnrollmentIdGenerator, RegisterResult,
} from "./registration-ports";

export class CourseNotFound extends Error {
  constructor() { super("COURSE_NOT_FOUND"); }
}

export class RegisterLearner {
  constructor(
    private readonly courses: CourseReader,
    private readonly transactions: RegistrationTransaction,
    private readonly ids: EnrollmentIdGenerator,
    private readonly policy: RegistrationPolicy,
  ) {}

  async execute(input: {
    tenantId: string;
    learnerId: string;
    courseId: string;
  }): Promise<RegisterResult> {
    if (
      !input ||
      typeof input.tenantId !== "string" || !input.tenantId.trim() ||
      typeof input.learnerId !== "string" || !input.learnerId.trim() ||
      typeof input.courseId !== "string" || !input.courseId.trim()
    ) {
      throw new Error("INVALID_INPUT");
    }

    // These IDs must come from an appropriate authn/authz context.
    const course = await this.courses.findForTenant(
      input.courseId, input.tenantId,
    );
    if (!course || course.tenantId !== input.tenantId) {
      throw new CourseNotFound();
    }

    this.policy.assertCanRegister(course);
    return this.transactions.registerAtomically({
      enrollmentId: this.ids.nextId(),
      tenantId: input.tenantId,
      learnerId: input.learnerId,
      courseId: course.id,
    });
  }
}
~~~

**Limitation of the example:** the use case above checks course status before attempting persistence. If a registration already exists and the course later closes, a repeat call may report **`COURSE_CLOSED`** instead of returning **`ALREADY_ENROLLED`**. If the product requires replays after closing to still return the prior outcome, design a lookup branch for existing registrations before evaluating conditions for **new registrations**, or provide a dedicated status-check endpoint. That is a business decision, never an accidental artifact of query order.

## 5. Database Schema Enforcing Consistency Constraints

An illustrative Prisma schema for PostgreSQL:

~~~prisma
enum CourseStatus {
  OPEN
  CLOSED
}

enum EnrollmentStatus {
  PENDING
}

model Course {
  id             String       @id @db.Uuid
  tenantId       String       @db.Uuid
  status         CourseStatus @default(OPEN)
  availableSeats Int
  enrollments    Enrollment[]

  @@unique([id, tenantId])
}

model Enrollment {
  id        String           @id @db.Uuid
  tenantId  String           @db.Uuid
  learnerId String           @db.Uuid
  courseId  String           @db.Uuid
  status    EnrollmentStatus @default(PENDING)
  course    Course           @relation(
    fields: [courseId, tenantId],
    references: [id, tenantId]
  )

  @@unique(
    [tenantId, learnerId, courseId],
    map: "uq_enrollment_business"
  )
}

model OutboxEvent {
  id          String    @id @db.Uuid
  eventKey    String    @unique
  eventType   String
  payload     Json
  publishedAt DateTime?
  createdAt   DateTime  @default(now())
}
~~~

The schema above is an **illustrative hypothetical model**; syntax and migrations must be verified with your actual ORM/provider version. The composite foreign key ensures Enrollment references a Course in the same tenant. Migrations must add **`CHECK (availableSeats >= 0)`** if the ORM does not express that constraint directly; application validation does not replace database constraints.

Constraints to verify on the **real** database:

- **Unique `(tenantId, learnerId, courseId)`:** prevents duplicate registrations.
- **Foreign key `(courseId, tenantId)`:** prevents an enrollment pointing to a course in another tenant.
- **`CHECK availableSeats >= 0`:** prevents negative seats even from a writer outside the application.
- **Unique `eventKey`:** supports deduplicating a specific business event.

An index does not protect an invariant unless it is an appropriate unique/check constraint. Domain validation likewise does not protect concurrent writes from two processes.

## 6. Prisma Adapter: One Transaction Containing Three Operations

### 6.1. Creating Checkpoints for Controlled Fault Injection

We want to test failures precisely **after Enrollment `INSERT`**, **after seat `UPDATE`**, and **after outbox `INSERT`**. To avoid editing code for each test, the adapter accepts a test hook defaulting to a no-op. The hook belongs to **infrastructure/testing**, never appearing in the Domain or public HTTP contracts.

~~~ts
// src/adapters/db/transaction-checkpoint.ts
export type TxStage =
  | "AFTER_ENROLLMENT_INSERT"
  | "AFTER_SEAT_DECREMENT"
  | "AFTER_OUTBOX_INSERT";

export interface TransactionCheckpoint {
  hit(stage: TxStage): Promise<void>;
}

export const noopCheckpoint: TransactionCheckpoint = {
  hit: async () => {},
};
~~~

**Important:** the hook must only be wired from the test composition root or a controlled environment. Never expose an endpoint allowing users to arbitrarily trigger checkpoints. Never alter production behavior with random or intentional fault logic.

### 6.2. Implementation of `RegistrationTransaction`

~~~ts
// src/adapters/db/prisma-registration-transaction.ts
import { Prisma, PrismaClient } from "@prisma/client";
import type {
  RegistrationTransaction, RegisterCommand, RegisterResult,
} from "../../application/registration-ports";
import {
  noopCheckpoint, type TransactionCheckpoint,
} from "./transaction-checkpoint";

export class NoSeatAvailable extends Error {
  constructor() { super("NO_SEATS"); }
}

function isEnrollmentBusinessKeyConflict(error: unknown): boolean {
  if (
    !(error instanceof Prisma.PrismaClientKnownRequestError) ||
    error.code !== "P2002"
  ) return false;

  const target = error.meta?.target;
  if (target === "uq_enrollment_business") return true;
  return Array.isArray(target) && target.length === 3 &&
    ["tenantId", "learnerId", "courseId"].every(
      (field) => target.includes(field),
    );
}

export class PrismaRegistrationTransaction
  implements RegistrationTransaction {
  constructor(
    private readonly db: PrismaClient,
    private readonly checkpoint: TransactionCheckpoint = noopCheckpoint,
  ) {}

  async registerAtomically(
    cmd: RegisterCommand,
  ): Promise<RegisterResult> {
    try {
      return await this.db.$transaction(async (tx) => {
        // Uniqueness is enforced by the DB UNIQUE constraint.
        await tx.enrollment.create({
          data: {
            id: cmd.enrollmentId,
            tenantId: cmd.tenantId,
            learnerId: cmd.learnerId,
            courseId: cmd.courseId,
            status: "PENDING",
          },
        });
        await this.checkpoint.hit("AFTER_ENROLLMENT_INSERT");

        // Condition and decrement are in the SAME SQL operation.
        // Values read by the Use Case may already be stale.
        const seat = await tx.course.updateMany({
          where: {
            id: cmd.courseId,
            tenantId: cmd.tenantId,
            status: "OPEN",
            availableSeats: { gt: 0 },
          },
          data: { availableSeats: { decrement: 1 } },
        });
        if (seat.count !== 1) throw new NoSeatAvailable();
        await this.checkpoint.hit("AFTER_SEAT_DECREMENT");

        await tx.outboxEvent.create({
          data: {
            id: cmd.enrollmentId,
            eventKey: "enrollment-created:" + cmd.enrollmentId,
            eventType: "ENROLLMENT_CREATED",
            payload: {
              enrollmentId: cmd.enrollmentId,
              tenantId: cmd.tenantId,
              learnerId: cmd.learnerId,
              courseId: cmd.courseId,
            },
          },
        });
        await this.checkpoint.hit("AFTER_OUTBOX_INSERT");
        return { outcome: "CREATED", enrollmentId: cmd.enrollmentId };
      }, {
        isolationLevel: Prisma.TransactionIsolationLevel.ReadCommitted,
      });
    } catch (error) {
      if (!isEnrollmentBusinessKeyConflict(error)) throw error;

      // Runs AFTER the transaction failed and rolled back.
      // Only interprets conflicts on the exact business unique key.
      const existing = await this.db.enrollment.findFirst({
        where: {
          tenantId: cmd.tenantId,
          learnerId: cmd.learnerId,
          courseId: cmd.courseId,
        },
        select: { id: true },
      });
      if (!existing) throw new Error("CONFLICT_RESULT_UNRESOLVED");
      return {
        outcome: "ALREADY_ENROLLED",
        enrollmentId: existing.id,
      };
    }
  }
}
~~~

This is an **illustrative example** for Prisma/PostgreSQL using the schema in section 5. The method itself must not call HTTP or send emails inside the transaction. The outbox event is **data in the same database**; a worker sends notifications after commit.

Regarding safety:

1. `INSERT` enrollment creates the candidate; the unique constraint protects against duplicate registrations.
2. `UPDATE` course has conditions **`status` `OPEN` and `availableSeats > 0`**, so concurrent requests for two different learners cannot both consume the last seat when the database executes the update atomically.
3. Outbox `INSERT` runs in the same transaction.
4. Any exception before `COMMIT` causes all changes in the transaction to roll back per database/ORM guarantees.
5. Only a unique conflict on **the exact business key** is translated into **`ALREADY_ENROLLED`**. Collisions on technical UUIDs or `eventKey` must be classified differently.

**Note on isolation levels:** the example uses PostgreSQL **`READ COMMITTED`** combined with atomic updates and explicit constraints; it does not claim every invariant can be protected with `READ COMMITTED` alone. Workflows checking sets of multiple rows may need locking, different conditional writes, or `SERIALIZABLE` with proper retries. Also account for interactive transaction timeouts, connection pooling, and the SQL generated by the ORM.

### 6.3. Why Should Transactions Not Be Held Open While Calling External APIs?

A mistaken approach is calling a payment/email API **inside** the transaction callback:

~~~ts
// Wrong side-effect boundary:
await db.$transaction(async (tx) => {
  await tx.enrollment.create({ data: ... });
  await emailApi.sendConfirmation(...); // Does not roll back with DB!
  await tx.course.updateMany({ ... });
});
~~~

If the email sends and then the transaction rolls back, the recipient receives notification for a non-existent enrollment. Network calls also extend lock duration, increasing timeouts and deadlock risk.

**Better direction:** write Enrollment, update seats, and insert `OutboxEvent` inside the transaction; **after commit**, a worker reads the outbox and dispatches messages. The outbox/consumer needs retries, event IDs, and duplicate handling. Publishing to a queue does not mean the recipient has received the notification.

## 7. Fault-Injection Test Matrix at Each Checkpoint

Initial state before each test: `OPEN` course with 2 seats left, zero Enrollments or `OutboxEvent`s in test scope.

| Fault Location | Enrollments After Error | Remaining Seats | Outbox After Error | Guarantee to Verify |
| --- | ---: | ---: | ---: | --- |
| Before `BEGIN` | 0 | 2 | 0 | No writes |
| `AFTER_ENROLLMENT_INSERT` | 0 | 2 | 0 | `INSERT` ran yet was rolled back |
| `AFTER_SEAT_DECREMENT` | 0 | 2 | 0 | Both `INSERT` and `UPDATE` rolled back |
| `AFTER_OUTBOX_INSERT` | 0 | 2 | 0 | All three operations rolled back |
| `COMMIT` succeeds | 1 | 1 | 1 | All three changes coexist |

**You cannot prove rollback** simply by having a fake return an error from a repository method. Proof requires **re-reading the real database after the transaction ends** and reconciling all three tables/columns.

### 7.1. A Test Performing Fault Injection

The following example uses Vitest and a Prisma test database. **`seedCourse`**, **`makeUuid`**, and **`countForScope`** are project test fixtures; they are not built-in Prisma APIs.

~~~ts
// tests/integration/rollback.test.ts
import { it, expect } from "vitest";
import {
  NoSeatAvailable,
  PrismaRegistrationTransaction,
} from
  "../../src/adapters/db/prisma-registration-transaction";

it.each([
  "AFTER_ENROLLMENT_INSERT",
  "AFTER_SEAT_DECREMENT",
  "AFTER_OUTBOX_INSERT",
] as const)("rolls back everything on error at %s", async (stage) => {
  // Fixture creates tenant/course/learner with IDs isolated from other tests.
  const fx = await seedCourse({ availableSeats: 2, status: "OPEN" });
  const before = await countForScope(fx);

  const adapter = new PrismaRegistrationTransaction(prisma, {
    hit: async (current) => {
      if (current === stage) {
        throw new Error("INJECTED_FAILURE:" + stage);
      }
    },
  });

  await expect(adapter.registerAtomically({
    enrollmentId: makeUuid(),
    tenantId: fx.tenantId,
    learnerId: fx.learnerId,
    courseId: fx.courseId,
  })).rejects.toThrow("INJECTED_FAILURE:" + stage);

  // Real query, not reading fake port state.
  const after = await countForScope(fx);
  expect(after).toEqual(before);
  expect(after.availableSeats).toBe(2);
  expect(after.enrollments).toBe(0);
  expect(after.outboxEvents).toBe(0);
});
~~~

**Fixture design points to note:**

- Each test uses its own tenant/course/learner or namespace; never delete shared data of other parallel tests.
- `countForScope` must count only the relevant course, enrollments, and outbox events, not the entire database.
- Create fixtures **before** calling the adapter; they must not sit inside the transaction being tested for rollback.
- Do not use an outer test transaction with unusual semantics to loosely simulate production.
- Run tests against a real DB with the same engine, schema, and critical constraints as production; do not assume SQLite behaves like PostgreSQL.

### 7.2. Detailed Reconciliation Checks

Beyond comparing counts, verify:

~~~sql
SELECT available_seats
FROM courses
WHERE id = :course_id AND tenant_id = :tenant_id;

SELECT id, status
FROM enrollments
WHERE course_id = :course_id AND learner_id = :learner_id
  AND tenant_id = :tenant_id;

SELECT id, event_key
FROM outbox_events
WHERE event_key = :expected_event_key;
~~~

Table/column names in SQL are illustrative and may differ from actual Prisma model/column names. The key point is **never check only that the response errored**; check that **the final persisted data still satisfies invariants**.

## 8. Testing Concurrent Registration: Two Different Problems

### 8.1. Two Requests from the Same Learner

Suppose 3 seats remain and the same learner sends two `POST` registration requests in parallel. **Valid outcome**:

- Only **one Enrollment** for the same tenant/learner/course.
- `availableSeats` decreases by **exactly one**.
- Only one outbox event for the created Enrollment.
- One call may return `CREATED` and the other `ALREADY_ENROLLED` per contract.

If you only assert "no exception thrown," the test can miss the case where two Enrollments were created and errors were swallowed elsewhere.

### 8.2. Two Different Learners Contending for the Last Seat

Suppose the course has **1 seat** left, and learners A and B send requests almost simultaneously. **Valid outcome**:

- Exactly **one** new Enrollment.
- Final `availableSeats` equals **0**, never negative.
- One outbox event corresponding to the created Enrollment.
- One request succeeds, the other is rejected as full (or receives a contention error standardized by the application contract); both cannot be confirmed created.

**Two separate tests are needed:** the unique constraint protects against **the same learner registering twice**; the conditional seat update protects against **two learners racing for the same resource**. One test does not prove both.

### 8.3. Concurrency Integration Tests on PostgreSQL

~~~ts
// tests/integration/registration-concurrency.test.ts
import { it, expect } from "vitest";
import { PrismaRegistrationTransaction } from
  "../../src/adapters/db/prisma-registration-transaction";

it("two learners contend for last seat: only one is enrolled", async () => {
  const fx = await seedCourse({ availableSeats: 1, status: "OPEN" });
  const adapter = new PrismaRegistrationTransaction(prisma);

  const commands = [fx.learnerId, fx.otherLearnerId].map(
    (learnerId) => ({
      enrollmentId: makeUuid(),
      tenantId: fx.tenantId,
      courseId: fx.courseId,
      learnerId,
    }),
  );

  // Both tasks start without sequential awaits.
  const outcomes = await Promise.allSettled(
    commands.map((cmd) => adapter.registerAtomically(cmd)),
  );
  const successes = outcomes.filter(
    (x) => x.status === "fulfilled",
  );
  const failures = outcomes.filter(
    (x) => x.status === "rejected",
  );
  expect(successes).toHaveLength(1);
  const created = successes[0];
  if (created?.status !== "fulfilled") {
    throw new Error("EXPECTED_CREATED");
  }
  expect(created.value.outcome).toBe("CREATED");
  expect(failures).toHaveLength(1);
  const rejected = failures[0];
  if (rejected?.status !== "rejected") {
    throw new Error("EXPECTED_NO_SEATS");
  }
  expect(rejected.reason).toBeInstanceOf(NoSeatAvailable);

  const state = await countForScope(fx);
  expect(state.availableSeats).toBe(0);
  expect(state.enrollments).toBe(1);
  expect(state.outboxEvents).toBe(1);
});

it("two requests from same learner: only one Enrollment", async () => {
  const fx = await seedCourse({ availableSeats: 3, status: "OPEN" });
  const adapter = new PrismaRegistrationTransaction(prisma);
  const command = {
    tenantId: fx.tenantId,
    learnerId: fx.learnerId,
    courseId: fx.courseId,
  };

  const results = await Promise.all([
    adapter.registerAtomically({ ...command, enrollmentId: makeUuid() }),
    adapter.registerAtomically({ ...command, enrollmentId: makeUuid() }),
  ]);
  expect(results.map((r) => r.outcome).sort())
    .toEqual(["ALREADY_ENROLLED", "CREATED"]);

  const state = await countForScope(fx);
  expect(state.availableSeats).toBe(2);
  expect(state.enrollments).toBe(1);
  expect(state.outboxEvents).toBe(1);
});
~~~

The tests above are **contract-verification templates** for the assumed provider/configuration; they require setting up a Prisma test database and fixtures. With a different database, connection pool, or isolation level, a concurrency test may receive a deadlock/serialization failure instead of `NO_SEATS`. In that case, define a clear **retry strategy or error normalization** and adjust expectations accordingly, never counting an arbitrary error as success.

**Limits of `Promise.all`:** it launches tasks close together, yet does not guarantee they interleave at the dangerous checkpoint. One passing test run is not proof that no race condition exists. Repeat runs with isolated data and use synchronization hooks or a test harness controlling interleaving when proving a specific race window. Tests must verify **the exact rejection error type** (such as `NoSeatAvailable`), not let any arbitrary database or fixture error pass as valid behavior.

### 8.4. Synchronization Barriers and Avoiding Test Deadlocks

A **barrier** forces two flows to reach a point together before proceeding. It is useful when testing a **read → decide → write** race on an intentionally race-prone implementation.

However, do not place a barrier waiting for **two transactions** to both hold an exclusive database lock before releasing: one transaction can block the other **before** reaching the barrier, hanging the test forever. Place barriers **before opening transactions** or at a read point holding no conflicting locks, then fire writes nearly simultaneously.

When you need to prove the exact timing of row lock acquisition and release, use a PostgreSQL-specific test harness with timeouts and lock observation; never put barriers in production code.

## 9. Lost Update: When a Record Is Silently Overwritten

For example, an Enrollment has fields **note** and **status**, and two requests both read version 4. Request A updates `note`; Request B confirms `status` and writes the whole row using stale data. Without version checking, the later request's write can overwrite the value just updated by the earlier request.

~~~text
T0: Enrollment(version=4, note="old", status=PENDING)

A reads version=4               B reads version=4
A sets note="new"               B sets status=CONFIRMED
A saves full row -> version=5   B saves stale full row -> loses note="new"
~~~

**Optimistic concurrency control** detects contention:

~~~sql
UPDATE enrollments
SET status = 'CONFIRMED',
    version = version + 1
WHERE id = :id
  AND tenant_id = :tenant_id
  AND version = :expected_version;
~~~

If the updated row count is **0**, the application must not assume success. It must distinguish missing records, wrong tenant, or conflicts per the published policy, then decide whether to report a conflict or reload and process from the new state.

### 9.1. Unit Test Checking Application Passes Version

~~~ts
import { it, expect } from "vitest";

it("use case requests saving with the exact version read", async () => {
  const calls: Array<{ expectedVersion: number }> = [];
  const repository = {
    findForTenant: async () => ({
      entity: pendingEnrollmentFixture(),
      persistenceVersion: 4,
    }),
    save: async (_entity: unknown, expectedVersion: number) => {
      calls.push({ expectedVersion });
    },
  };
  await new ConfirmEnrollment(repository).execute({
    enrollmentId: "enr-1",
    tenantId: "school-1",
    now: new Date("2026-01-15T08:00:00.000Z"),
  });
  expect(calls).toEqual([{ expectedVersion: 4 }]);
});
~~~

This is an **orchestration unit test**, assuming `ConfirmEnrollment` and `pendingEnrollmentFixture` are defined in the same exercise/use-case set. It does not prove the database **actually rejects** stale versions.

### 9.2. Integration Test for Stale Versions

~~~ts
// Assuming fixture created Enrollment at version=4.
const first = await repository.findForTenant(id, tenantId);
const second = await repository.findForTenant(id, tenantId);

await repository.save(first!.entity.confirm(now), first!.persistenceVersion);
await expect(
  repository.save(second!.entity.confirm(now), second!.persistenceVersion),
).rejects.toThrow("PERSISTENCE_CONFLICT");

// Reload from DB and verify status and version were updated properly.
~~~

Do not automatically retry the save command with the same old Entity: another step may have changed state, requiring Domain rules to be re-evaluated.

## 10. Write Skew, Phantoms, and Isolation Levels

Single-row conditional updates and unique constraints handle many cases, yet do not protect **every** multi-record invariant.

### 10.1. Write Skew

Suppose the rule is: **every shift must have at least one staff member assigned**. Two transactions both read that A and B are on duty. Transaction 1 removes A; Transaction 2 removes B. Each transaction writes a different row, so without an appropriate mechanism, **nobody ends up on duty**, even though each transaction decided from an apparently valid snapshot.

Similarly in a learning platform: **at least one instructor must remain assigned to a class**; two instructors withdrawing concurrently can cause write skew.

Possible solutions include:

- Updating a summary/guard row atomically with a condition.
- Locking related rows or a lock representing the invariant.
- Using **`SERIALIZABLE`** with bounded retries when the database reports serialization failures.
- Expressing the invariant as a constraint or storage design enforceable atomically when appropriate.

Never raise isolation blindly; understand the anomaly, invariant scope, and lock/throughput costs.

### 10.2. Phantom Read

A transaction checks "no Enrollment matches condition X" and intends to insert one. If another transaction inserts a record matching X, subsequent query results change; that is a form of **phantom**. For uniqueness, a **`UNIQUE` constraint** is usually more direct and reliable than trusting a `SELECT` existence check.

### 10.3. Isolation Is Not Synonymous with Wrapping Everything in a Transaction

| Concept | Main Protection | What It Cannot Do Alone |
| --- | --- | --- |
| `READ COMMITTED` | Never reads uncommitted data; row updates obey DB locks/conditions | Does not prevent all write skew or stale multi-row checks |
| `REPEATABLE READ` | More stable view of data inside a transaction, engine-dependent | Does not replace all constraints and retries |
| `SERIALIZABLE` | Committed transactions have effects equivalent to a serial schedule | Does not auto-retry aborted transactions; cannot roll back sent emails/APIs |
| Optimistic locking | Detects overwriting stale versions | Does not automatically protect all multi-row invariants |
| `UNIQUE` / `CHECK` / `FK` | Enforces explicit data constraints | Does not automatically enforce full Domain policies |

Exact isolation levels and anomalies depend on the database engine. PostgreSQL has its own MVCC/locking/Serializable Snapshot Isolation mechanics; do not extrapolate one engine's rules to SQLite, MySQL, or SQL Server without verification.

## 11. Deadlocks, Serialization Failures, and Retries

When multiple transactions lock rows in different orders, the database may detect a **deadlock** and abort one transaction. At stronger isolation levels, the database can also force a **serialization failure** to protect consistency.

In Prisma with certain connectors/configurations, write conflicts or deadlocks may be reported with code **`P2034`**. That is an adapter detail and should not be passed raw into the Domain.

### 11.1. Safe Retry Principles

1. **Retry only errors identified as retryable**, never every exception.
2. **Retry the entire transaction** from the start, not just the last SQL statement if reads/decisions depend on an earlier snapshot.
3. **Bound the number of attempts**, using appropriate backoff/jitter and timeouts.
4. **Perform no external side effects before commit** if you intend to retry.
5. With business keys/idempotency keys, ensure replays produce no extra effects.
6. If the commit outcome is **unknown** due to connection loss, query/reconcile before unconditionally retrying.

### 11.2. Pseudocode for Contract-Compliant Retries

~~~ts
async function retryTransaction<T>(
  operation: () => Promise<T>,
  isRetryable: (error: unknown) => boolean,
  pause: (ms: number) => Promise<void>,
): Promise<T> {
  const delays = [0, 20, 60, 140];
  for (let attempt = 0; attempt < delays.length; attempt += 1) {
    if (attempt > 0) await pause(delays[attempt]);
    try {
      return await operation();
    } catch (error) {
      if (!isRetryable(error) || attempt === delays.length - 1) {
        throw error;
      }
    }
  }
  throw new Error("UNREACHABLE");
}
~~~

This is only an illustrative skeleton. Production requires jitter, tracing, retry budgets, cancellation, and separating **definitely rolled-back transactions** from **indeterminate commit outcomes**. If client-supplied idempotency keys are used, bind the key to actor/tenant/payload so one actor cannot read another actor's result.

## 12. Transactional Outbox: Protects DB Writes, Does Not Promise Exactly-Once Delivery

An outbox event is written in the same transaction as Enrollment creation and the seat update. Thus, when the transaction rolls back, **no outbox exists**; when it commits, **the outbox exists** alongside the business data.

~~~mermaid
sequenceDiagram
  participant U as RegisterLearner
  participant T as RegistrationTransaction
  participant DB as Database
  participant W as Outbox Worker
  participant Q as Queue / Notification
  U->>T: registerAtomically
  T->>DB: BEGIN + Enrollment + Seat + Outbox
  T->>DB: COMMIT
  DB-->>T: committed
  T-->>U: CREATED
  W->>DB: read unpublished events
  W->>Q: publish(eventId, payload)
  Q-->>W: acknowledge
  W->>DB: mark published
~~~

**A tricky point:** the worker can publish successfully and crash before marking `publishedAt`. On restart, the worker sends the event again. Hence an outbox typically pairs with **at-least-once delivery** and **consumer idempotency**; you cannot claim end-to-end exactly-once merely because the outbox record is unique.

### 12.1. Additional Outbox Tests

| Scenario | Outcome to Verify |
| --- | --- |
| Transaction rolls back at `AFTER_OUTBOX_INSERT` | Enrollment, seat, and outbox all return to prior state |
| Commit succeeds but queue is unavailable | Outbox still exists, not yet marked published |
| Worker publishes then stops before marking | Retries may resend; consumer handles `eventId` safely |
| Two workers pick up the same outbox row | Claim/lock mechanism avoids unnecessary concurrent processing |
| An event is redelivered | Consumer does not execute the business side effect a second time |

**Never send notifications inside the transaction callback.** Tests must clearly separate **outbox durability in the database** from **delivery semantics of the queue/provider**.

## 13. Post-COMMIT Failures: Unknown Outcomes Differ from Rollback

Fault injection inside the callback tests **exceptions before `COMMIT`**. However, network failures can also occur **after the database has committed while the client has not yet received the ACK**.

~~~text
Application                Database
   |--- COMMIT ----------->|
   |                       | COMMITTED
   |<--- connection lost ---X
   |
   | Unknown whether COMMIT took effect or not.
~~~

You cannot conclude "the transaction rolled back" just because the application received a timeout or connection error.

**Proper strategy:**

- Have a durable business key or idempotency key to look up the outcome.
- After an ambiguous failure, check the Enrollment by tenant/learner/course and the corresponding event.
- If it already exists and matches the contract, return the created result without deducting a seat again.
- Only if no record exists should you consider rerunning the full operation per policy.
- If data is in a transitional state or the DB is unavailable, return an **unknown/retryable** status rather than faking certain success or certain failure.

**Do not simulate ACK loss by throwing an error right before `COMMIT` and claim you tested this case.** That is still a pre-commit failure. Testing ambiguous commits requires connection-layer fault-injection/chaos setup combined with reconciling the result once connectivity is restored.

## 14. Layered Test Suite Design

| Test Type | What It Proves | What It Cannot Prove |
| --- | --- | --- |
| **Domain unit test** | `OPEN`, seat-availability, valid state rules | Actual DB rollback/locking |
| **Application unit test** | Port call order, no writes when policy rejects | Multi-table atomicity |
| **Adapter contract test** | Implementation satisfies port contract in test env | Production incidents outside test model |
| **DB integration test** | Constraints, rollback, concurrency, conditional updates, engine isolation | Delivery by email/external providers |
| **Outbox/worker integration test** | Retries, locks, at-least-once, and designed dedup | End-to-end exactly-once if downstream lacks support |
| **End-to-end/chaos test** | Cross-service behavior on timeouts, restarts, network drops | Mathematical proof over all interleavings |
| **Architecture test** | Dependency Rule not violated by reverse imports | Correctness of DB transactions |

### 14.1. Application Unit Test: Do Not Call Transaction When Domain Rejects

~~~ts
import { it, expect } from "vitest";
import { RegisterLearner } from "../src/application/register-learner";
import { RegistrationPolicy } from
  "../src/domain/registration-policy";

it("CLOSED course does not trigger write port", async () => {
  let transactions = 0;
  const useCase = new RegisterLearner(
    {
      findForTenant: async () => ({
        id: "course-1",
        tenantId: "tenant-1",
        status: "CLOSED",
        availableSeats: 5,
      }),
    },
    {
      registerAtomically: async () => {
        transactions += 1;
        throw new Error("SHOULD_NOT_CALL_TRANSACTION");
      },
    },
    { nextId: () => "enrollment-1" },
    new RegistrationPolicy(),
  );

  await expect(useCase.execute({
    tenantId: "tenant-1",
    learnerId: "learner-1",
    courseId: "course-1",
  })).rejects.toThrow("COURSE_CLOSED");
  expect(transactions).toBe(0);
});
~~~

This unit test checks policy and orchestration. The fake not being called **does not prove** a real database transaction rolls back properly on a constraint violation.

### 14.2. Testing SQL/DB Constraints Independently of the Adapter

When you have write access to a test database, run deliberate statements to verify:

~~~sql
-- In test environment: must fail due to negative seats.
UPDATE courses
SET available_seats = -1
WHERE id = :course_id AND tenant_id = :tenant_id;

-- Try creating a second Enrollment with the same tenant/learner/course,
-- but a different technical ID: unique constraint must reject.

-- Try pointing an Enrollment to a Course in another tenant:
-- composite foreign key must reject.
~~~

**Note:** example SQL uses `snake_case` column names, whereas the Prisma model in section 5 uses `camelCase` unless name mappings are configured. In implementation, migrations and test queries must use the same actual physical names. Tests must roll back or run on isolated data so deliberate constraint violations never corrupt data of other test cases.

### 14.3. Architecture Verification

~~~text
domain/*              MUST NOT import prisma, HTTP adapter, DB transaction
application/*         MUST NOT import PrismaClient, TransactionClient
adapters/db/*         MAY import application ports and Prisma
bootstrap/*           MAY wire concrete implementations
tests/integration/*   MAY use Prisma/SQL to verify DB state
~~~

Use import restrictions, `dependency-cruiser`, or CI architecture checks. A Use Case with passing tests that directly imports Prisma still violates the Dependency Rule.

## 15. Common Design and Testing Mistakes

| Mistake | Why Tests May Pass Falsely | Fix |
| --- | --- | --- |
| Checking only the `CREATED` response | Does not verify seats/outbox after commit | Assert all database invariants |
| Mocking transaction with plain object and claiming rollback works | Fake lacks ACID and row locks | DB integration tests on real engine |
| Running two promises without synchronizing interleaving | Two operations may actually execute serially | Repeat runs and appropriate fault/barrier checks |
| Placing a barrier inside transactions holding conflicting locks | Both tasks cannot reach the barrier | Barrier before transaction or lock-aware harness |
| `SELECT` sees seat available then `INSERT` | Snapshot can be stale | Conditional update inside transaction |
| Checking duplicate Enrollment only in app logic | Race allows both `INSERT`s through | DB `UNIQUE` constraint |
| Treating any `P2002` error as duplicate registration | Could be duplicate technical UUID or `eventKey` | Identify exact business constraint |
| Retrying every exception | Can loop forever or repeat side effects | Retry only deterministic errors with bounded budget |
| Treating timeout after `COMMIT` as rollback | DB may have committed | Reconcile by business/idempotency key |
| Calling email API inside DB transaction | Email does not roll back with DB | Transactional outbox |
| Testing on SQLite and claiming PostgreSQL is right | Isolation/locking/constraints differ | Integration tests on target DB engine |
| Sharing fixtures/courses across parallel tests | Tests interfere with each other | Separate namespaces/IDs, safe cleanup |

## 16. A Minimum Test Matrix for Registration

| ID | Test Condition | Use Case / Adapter Outcome | Required DB State |
| --- | --- | --- | --- |
| T01 | One learner, seats available | `CREATED` | 1 Enrollment, -1 seat, 1 outbox |
| T02 | Same learner repeats call | `ALREADY_ENROLLED` | No additional changes |
| T03 | Two concurrent requests, same learner | One `CREATED`, one `ALREADY_ENROLLED` per contract | Only 1 Enrollment and 1 outbox |
| T04 | Two learners contend for last seat | Only one created | `availableSeats = 0`, non-negative |
| T05 | Course `CLOSED` | `COURSE_CLOSED` or normalized consistency error | No added data |
| T06 | `availableSeats = 0` | `NO_SEATS` | No added data |
| T07 | Error after Enrollment `INSERT` | Exception test | Roll back Enrollment/seat/outbox |
| T08 | Error after seat decrement | Exception test | Roll back both operations |
| T09 | Error after outbox `INSERT` | Exception test | Roll back all 3 operations |
| T10 | Technical key collision, not business key | Appropriate infrastructure error | Do not interpret as `ALREADY_ENROLLED` |
| T11 | Optimistic version conflict | `ENROLLMENT_CONFLICT` or meaningful error | No lost update |
| T12 | Check / foreign key violation | DB rejects | Constraints protect data |
| T13 | Deadlock / serialization failure | Bounded retry or normalized error | No duplicate side effects |
| T14 | Connection lost after `COMMIT` | Initial result may be unknown | Reconcile, do not create extra registration |
| T15 | Outbox worker sends then crashes | Event may be redelivered | Consumer is idempotent |

Cases T11–T15 are **advanced scenarios** that may require dedicated harnesses and extra contracts; do not assume the sample adapter in section 6 implements full retry/reconciliation on its own. Document clearly which cases are automated and which require integration/chaos testing in an appropriate environment.

## 17. Transaction and Test Review Checklist

- [ ] Every invariant has a measurable expression, and tests assert **final state**, not just exceptions.
- [ ] `COMMIT`/`ROLLBACK` boundaries and which data shares the transaction are explicitly defined.
- [ ] Application owns ports describing **atomic semantics**; Domain imports no ORM transactions.
- [ ] Database has actual unique/check/foreign-key constraints, not just validation code.
- [ ] Seat availability condition is checked inside the atomic update operation itself.
- [ ] Fault tests exist at pre-`COMMIT` checkpoints reconciling Enrollment, seat, and outbox.
- [ ] Concurrency tests exist for **same learner** and **two learners contending for the last seat**.
- [ ] Optimistic versioning or equivalent exists when preventing lost updates is needed.
- [ ] Isolation and retry policies match the invariants and engine, not assumed identical across DBs.
- [ ] No non-rollbackable email/payment/queue calls inside the DB transaction.
- [ ] Outbox is written in the same transaction; consumers have dedup when redelivery is possible.
- [ ] Pre-`COMMIT` failures are distinguished from **unknown commit outcomes** caused by lost ACKs.
- [ ] Tests are isolated, have timeouts, never touch production data, and never delete another test's data.
- [ ] CI runs integration tests on the target database engine and checks migrations/constraints.
- [ ] Import graph still obeys the Dependency Rule.

## 18. Practice Exercises

A system currently handles registration as follows:

~~~ts
// WRONG example: race condition and partial write.
const course = await db.course.findUnique({ where: { id: courseId } });
if (course.availableSeats > 0) {
  await db.enrollment.create({ data: enrollmentData });
  await db.course.update({
    where: { id: courseId },
    data: { availableSeats: course.availableSeats - 1 },
  });
  await emailApi.sendConfirmation(email);
}
~~~

**Tasks:**

1. Write at least **five invariants** for Enrollment, seat counts, and notifications.
2. Point out **three places** where data can become inconsistent on write failures or concurrent requests.
3. Design a `RegistrationTransaction` port in Application without letting the Use Case import `Prisma.TransactionClient`.
4. Write a transaction adapter using a unique constraint and conditional seat `UPDATE`; add an outbox.
5. Design fault-injection checkpoints, describe the exact state after each error, and write rollback tests against a real DB.
6. Write two concurrent integration tests: same learner calling twice; two learners contending for the last seat.
7. Prove by example why a pre-`INSERT` `SELECT` check is insufficient to prevent duplicate registrations.
8. Propose optimistic versioning to avoid lost updates when multiple actors update an Enrollment concurrently.
9. Describe a write-skew scenario and pick an appropriate protection mechanism.
10. Explain the difference between an exception before `COMMIT` and a timeout after DB commit; outline reconciliation by business key.
11. Write a test where the outbox worker stops after publishing but before marking, confirming replay handling produces no duplicate effects.
12. Classify each test as unit, contract, database integration, or chaos/E2E; state what each genuinely proves.

**Self-assessment hints:** if step three fails, no half-finished result remains in the database. Under two concurrent requests, seats never go negative and no duplicate registration exists. If commit may have completed while the client lost the ACK, the system can look up the result instead of blindly writing again. If the outbox worker redelivers an event, the consumer does not execute the business side effect a second time.

## 19. Summary

Testing transactions in Clean Architecture must start from **measurable invariants**, then prove against real data that operations inside a transaction **commit together or roll back together**. You must test failures at multiple checkpoints and concurrency across distinct resources: business key collisions, last-seat contention, stale version updates, write skew, and indeterminate `COMMIT` outcomes.

The **Dependency Rule** keeps rules in the Domain and atomic contracts in the Use Case, while adapters/databases own constraints, locking, isolation, and technical retries. For side effects outside the database, transactional outbox plus dedup/reconciliation achieves practical consistency; a single SQL transaction cannot roll back emails or payments already sent. When unit tests, integration tests, concurrency tests, and fault injection are applied for their true purpose, a system can swap infrastructure while keeping its business data commitments intact.
