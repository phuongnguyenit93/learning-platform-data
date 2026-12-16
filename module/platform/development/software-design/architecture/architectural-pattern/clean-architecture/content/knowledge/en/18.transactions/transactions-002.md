# Distinguishing Atomicity Decisions from Framework Transaction Mechanisms

## 1. The Problem: What Must "Enrolled" Mean?

A learning platform opens offering `offering-9` with **one last seat**. Two learners send enrollment requests concurrently. Each request consists of three changes:

1. Reserve one seat on `CourseOffering`.
2. Create an `Enrollment` for the learner.
3. Record an `EnrollmentCreated` event so the system sends a post-transaction email.

If implemented as follows, bugs are easily hidden:

~~~typescript
await offeringRepository.reserveSeat(offeringId);
await enrollmentRepository.insert(enrollment);
await emailGateway.sendWelcome(studentId);
return { kind: "created" };
~~~

There are at least five questions:

- Do the two repositories truly share **the same database transaction**?
- If creating `Enrollment` fails after reserving the seat, is that seat returned?
- If the email was sent and then the transaction rolls back, is the email recalled?
- If two people both see one seat left, who guarantees only one request wins?
- If the database committed yet the application lost connection before receiving the response, does a retry create a duplicate?

An **atomicity decision** is a business decision: *which outcomes must succeed together or fail together*. A **framework transaction** is a technical mechanism to enforce that decision within the scope infrastructure can guarantee.

The `@Transactional` annotation does not decide business rules by itself. Writing a comment saying "must be atomic" does not make the database enforce the commitment either.

This lesson belongs to the **Transactions** chapter of the **Clean Architecture** module. The goal is to separate business policy from UI, databases, and frameworks per the **Dependency Rule**, helping design entities, use cases, boundaries, adapters, composition roots, and tests without locking into a single technology.

After this lesson, you can:

1. Describe atomicity using invariants and business postconditions.
2. Choose consistency boundaries at the aggregate, use-case, and cross-service levels.
3. Design `all-or-nothing` ports independent of transaction managers.
4. Implement contracts using DB transactions, constraints, locks, and optimistic concurrency.
5. Distinguish `flush`, `commit`, rollback, exceptions, and framework proxy traps.
6. Separate side effects with outbox, idempotency, and workflows.
7. Verify atomicity with unit, contract, integration, and fault-injection tests.

Enrollment rules, capacities, and IDs below are **illustrative assumptions**, not default policies for every system.

## 2. Atomicity Is an Outcome Commitment, Not a Method

A business specification can state:

> A **successful enrollment** request must simultaneously have exactly one committed `Enrollment` and exactly one reserved seat. If both cannot be guaranteed, the system must not return `created`.

This is a **postcondition**. It has not yet chosen between `BEGIN/COMMIT`, `@Transactional`, a transactional gateway, or a multi-step workflow.

| What Must Hold After Reporting Success | Requires Atomicity in Example? | Contract |
| --- | --- | --- |
| New `Enrollment` exists | Yes | `created` only after commit |
| `reserved` increases by exactly one and does not exceed `capacity` | Yes | Same consistency boundary |
| No two `Enrollment`s for one student/offering | Yes | Unique business key |
| No event for a rolled-back transaction | Yes for truthfulness | Write outbox in same transaction |
| Email arrived in inbox | Not required | Post-commit / retry workflow |
| Dashboard reflects updated count immediately | Possibly no | Read-projection eventual consistency |

If the business says "only after email succeeds does enrollment count as successful," that is a **different contract** and very hard to enforce atomically across a database and an email provider. You must clarify intermediate states and what "completed" means, rather than merely adding an email HTTP call inside the transaction.

**Business question:** If B fails, is A permitted to remain?

**Technical question:** Which component can roll back A when B fails, at what isolation and durability levels?

Never answer the first question merely with the name of an annotation.

## 3. Atomicity, Consistency, Isolation, and Durability

ACID comprises four related yet non-interchangeable properties:

| Property | Meaning | Example |
| --- | --- | --- |
| **Atomicity** | A set of changes commits together or rolls back together | Creating Enrollment and reserving seat |
| **Consistency** | Transaction preserves defined invariants/constraints | `0 ≤ reserved ≤ capacity` |
| **Isolation** | Concurrent transactions interact per isolation level | Two people do not both receive `created` for the last seat |
| **Durability** | Once commit is confirmed, outcome remains stored per DB guarantee | Enrollment survives restart |

An atomic transaction **does not by itself make every business rule hold**. For instance, if code does not check `reserved < capacity`, atomically committing two statements can still move the system into an invalid state when constraints and isolation are insufficient.

Similarly, if the product allows re-enrolling after cancellation, a permanent unique key on `(student_id, offering_id)` can over-block legitimate retries. Frameworks do not automatically know valid business keys.

## 4. Choosing Atomic Units Using Invariants

Before writing SQL, list the assertions that must hold true after an operation is declared complete.

| Rule | Related Data | Temporary Inconsistency Allowed Post-Commit? |
| --- | --- | --- |
| Do not exceed capacity | `Offering.capacity` / `reserved` | No |
| No orphaned reserved seats | Offering + Enrollment | No in this example |
| No duplicates | Enrollments sharing business key | No |
| Approve Enrollment only from allowed state | One Enrollment | No |
| Do not emit `EnrollmentCreated` for rolled-back tx | Enrollment + outbox | No |
| Email updated | Notification service | Can lag |
| Dashboard reflects enrollment count | Read model | Can lag |

Three common consistency boundaries:

1. **Within one aggregate:** `Enrollment.approveAt()` guards state transitions; repository saves with version.
2. **Across two aggregates in the same database:** reserving a seat + creating an Enrollment requires one transaction with guards or a transactional gateway.
3. **Across multiple services/databases:** a single local transaction is insufficient; change the boundary or design a stateful workflow with compensation.

**Aggregate** is a domain modeling decision; **transaction** is a commit mechanism. DDD often recommends starting with one-aggregate transactions to minimize contention, yet no absolute rule forbids two aggregates in one transaction when business postconditions demand it.

## 5. Dependency Rule: Atomicity Requirements Sit Inside, Mechanisms Sit Outside

~~~mermaid
flowchart LR
    HTTP["REST/CLI Controller"] --> UC["PlaceEnrollment Use Case"]
    UC --> POLICY["CourseOffering Policy<br/>Domain"]
    UC --> PORT["EnrollmentPlacement Port"]
    AD["PostgresPlacementAdapter"] -.->|"implements"| PORT
    AD --> TX["DB Transaction<br/>Lock / SQL / Constraints"]
    TX --> DB[("PostgreSQL")]
    UC --> OUT["Application Result"]
    OUT --> PRES["Presenter"]
~~~

Import direction:

- **Domain** holds invariants; imports no `TransactionManager`, `EntityManager`, or SQL.
- **Application** holds use cases, business promises, and ports.
- **Port** publishes postconditions, outcomes, and errors that callers rely on.
- **Adapter** implements using transactions, ORM/driver, and DB constraints.
- **Composition root** selects implementations and wires dependencies.
- **Controller** maps commands/results; does not decide "which transactions to merge."

**The logical boundary needing atomicity** is an application/domain requirement. **The physical boundary a transaction manager can enforce** is an infrastructure capability. They must align; if they do not, fix the design rather than hiding the mismatch behind an interface.

## 6. Aggregate Boundaries Differ from Transaction Boundaries

For example, `CourseOffering` manages `capacity` and `reserved`; `Enrollment` manages an individual registration's state.

~~~mermaid
flowchart TD
    UC["PlaceEnrollment"] --> Q{"Must Enrollment + seat<br/>commit together?"}
    Q -->|"No, pending state allowed"| WF["PENDING_RESERVATION<br/>Workflow/event"]
    Q -->|"Yes"| DB{"Same database<br/>with transaction support?"}
    DB -->|"Yes"| AC["Transactional gateway<br/>or Unit of Work"]
    DB -->|"No"| DIST["Change consistency boundary<br/>or saga/compensation"]
~~~

Each aggregate has its own invariants; one use case may involve multiple aggregates. Having each repository's `save` method **auto-commit** breaks the atomicity promise even when each repository is individually correct.

Conversely, forcing the entire system into one giant aggregate so every operation shares one transaction creates contention and heavy payloads. **Size aggregates around invariants and lifecycles**, then choose transaction mechanisms matching the real consistency boundary.

## 7. Domain Policy: Pure-Fact Reservation Decision

~~~typescript
// domain/offering-reservation.ts
export type OfferingStatus = "DRAFT" | "PUBLISHED" | "ARCHIVED";

export type OfferingFacts = Readonly<{
  status: OfferingStatus;
  capacity: number;
  reserved: number;
  closesAtMs: number;
}>;

export type ReservationDecision =
  | { kind: "allowed" }
  | {
      kind: "denied";
      reason: "NOT_PUBLISHED" | "DEADLINE_PASSED" | "FULL";
    };

function nonnegativeInteger(raw: unknown): raw is number {
  return typeof raw === "number" &&
    Number.isSafeInteger(raw) &&
    raw >= 0;
}

export function evaluateReservation(
  facts: OfferingFacts,
  evaluatedAtMs: number
): ReservationDecision {
  if (
    !nonnegativeInteger(facts.capacity) ||
    !nonnegativeInteger(facts.reserved) ||
    facts.reserved > facts.capacity ||
    !nonnegativeInteger(facts.closesAtMs) ||
    !nonnegativeInteger(evaluatedAtMs)
  ) {
    throw new Error("INVALID_OFFERING_FACTS");
  }

  if (!["DRAFT", "PUBLISHED", "ARCHIVED"].includes(facts.status)) {
    throw new Error("INVALID_OFFERING_STATUS");
  }

  if (facts.status !== "PUBLISHED") {
    return { kind: "denied", reason: "NOT_PUBLISHED" };
  }

  // Illustrative convention: at exact deadline, still accepted.
  if (evaluatedAtMs > facts.closesAtMs) {
    return { kind: "denied", reason: "DEADLINE_PASSED" };
  }

  if (facts.reserved >= facts.capacity) {
    return { kind: "denied", reason: "FULL" };
  }

  return { kind: "allowed" };
}
~~~

The function does not open a transaction, call `Date.now()`, or acquire row locks. Domain merely states **when a valid snapshot can accept an enrollment**.

However, checking a snapshot is not enough to prevent races when two people both see the last seat. The adapter must **read and guard the data properly during the write**.

## 8. Port Expressing All-or-Nothing Postconditions

~~~typescript
// application/ports/enrollment-placement.ts
export type PlaceEnrollmentInput = Readonly<{
  studentId: string;
  offeringId: string;
  proposedEnrollmentId: string;
  evaluatedAtMs: number;
}>;

export type PlaceEnrollmentOutcome =
  | { kind: "created"; enrollmentId: string }
  | { kind: "already-enrolled"; enrollmentId: string }
  | { kind: "offering-not-found" }
  | {
      kind: "offering-unavailable";
      reason: "NOT_PUBLISHED" | "DEADLINE_PASSED" | "FULL";
    };

export interface EnrollmentPlacement {
  /**
   * created: insert Enrollment + reserve exactly 1 seat in same commit.
   * already-enrolled: return original ID, do not increment reserved.
   * denied: create no Enrollment / reserve no seat.
   * technical failure: never disguise as a business result.
   * contract must hold under concurrent requests.
   */
  placeOnce(input: PlaceEnrollmentInput):
    Promise<PlaceEnrollmentOutcome>;
}
~~~

This contract gives the use case an operation **aligned with the business goal** instead of forcing it to call `reserveSeat` and then `insertEnrollment`, which might commit independently.

- `created` means **committed**, not merely `INSERT` queued or `flush` executed.
- `already-enrolled` means returning the exact original Enrollment ID without reserving another seat.
- `offering-unavailable` means creating no record and incrementing no counter.
- A timeout after commit may yield an **unknown commit outcome**; never default to returning `offering-not-found`.
- Email side effects are **outside** the atomic contract unless business rules specify otherwise.

The port does not specify which database engine is chosen, yet every implementation must uphold its postconditions. A remote adapter simply calling `GET available` then `POST enroll` is not equivalent unless backed by an atomic/conditional primitive or reliable coordinator.

## 9. Use Case Does Not Import a Transaction Manager

~~~typescript
// application/use-cases/place-enrollment.ts
import type {
  EnrollmentPlacement,
  PlaceEnrollmentOutcome
} from "../ports/enrollment-placement";

export interface Clock {
  nowMs(): number;
}

export interface EnrollmentIdSource {
  next(): string;
}

export type PlaceEnrollmentResult =
  | PlaceEnrollmentOutcome
  | { kind: "not-authorized" };

function validId(raw: unknown, prefix: string): raw is string {
  return typeof raw === "string" &&
    raw.startsWith(prefix) &&
    raw.length > prefix.length &&
    /^[a-z0-9-]+$/.test(raw);
}

export class PlaceEnrollment {
  constructor(
    private readonly placement: EnrollmentPlacement,
    private readonly clock: Clock,
    private readonly ids: EnrollmentIdSource
  ) {}

  async execute(input: {
    actorStudentId: string;
    studentId: string;
    offeringId: string;
  }): Promise<PlaceEnrollmentResult> {
    if (
      !validId(input.actorStudentId, "student-") ||
      !validId(input.studentId, "student-") ||
      !validId(input.offeringId, "offering-")
    ) {
      throw new Error("INVALID_COMMAND");
    }

    // Self-enrollment flow; does not enroll on behalf of another learner.
    if (input.actorStudentId !== input.studentId) {
      return { kind: "not-authorized" };
    }

    return this.placement.placeOnce({
      studentId: input.studentId,
      offeringId: input.offeringId,
      proposedEnrollmentId: this.ids.next(),
      evaluatedAtMs: this.clock.nowMs()
    });
  }
}
~~~

Application selects the **goal**, checks the actor, and injects `Clock` / ID source for deterministic testing. It knows nothing about PostgreSQL, transaction managers, or HTTP.

In production, the actor must be authenticated at the inbound adapter, IDs should go through value objects / runtime validation, and an operation ID / idempotency key may be needed. Never take a self-declared `actorStudentId` from the client and treat string equality as authorization.

## 10. Consistency Boundary for a Single-Database Adapter

When Offering and Enrollment reside in the same PostgreSQL instance, the `placeOnce` adapter must:

1. Lock or conditionally update Offering to prevent seat races.
2. Check Enrollment by business key so retries do not increment seats again.
3. Evaluate `evaluateReservation` on freshly read, protected facts.
4. Insert the new Enrollment under a unique constraint.
5. Increment `reserved` once, verifying row count and capacity.
6. Write the outbox event if durable event emission is required.
7. Commit all three changes or roll back everything.

~~~text
[BEGIN]
    lock Offering
    check duplicate + policy
    INSERT Enrollment
    UPDATE Offering.reserved
    INSERT Outbox
[COMMIT]
    -> relay outbox -> broker -> email worker
~~~

If `INSERT` runs on autocommit connection A and `UPDATE` runs on transaction connection B, a class named `TransactionService` does not turn them into an atomic unit. **Every operation requiring atomicity must share the same real transaction.**

Never place HTTP email calls inside a transaction holding row locks; HTTP side effects do not roll back with SQL and prolong the transaction.

## 11. Database Schema and Transaction Algorithm

Illustrative schema:

~~~sql
CREATE TABLE course_offerings (
  offering_id TEXT PRIMARY KEY,
  publication_status TEXT NOT NULL
    CHECK (publication_status IN ('DRAFT', 'PUBLISHED', 'ARCHIVED')),
  capacity INTEGER NOT NULL CHECK (capacity >= 0),
  reserved INTEGER NOT NULL DEFAULT 0
    CHECK (reserved >= 0 AND reserved <= capacity),
  closes_at_ms BIGINT NOT NULL CHECK (closes_at_ms >= 0),
  version BIGINT NOT NULL DEFAULT 1 CHECK (version >= 1)
);

CREATE TABLE enrollments (
  enrollment_id TEXT PRIMARY KEY,
  offering_id TEXT NOT NULL
    REFERENCES course_offerings(offering_id),
  student_id TEXT NOT NULL,
  created_at_ms BIGINT NOT NULL,
  status TEXT NOT NULL DEFAULT 'PENDING',
  CONSTRAINT uq_student_offering UNIQUE (student_id, offering_id)
);

CREATE TABLE outbox_events (
  event_id TEXT PRIMARY KEY,
  aggregate_id TEXT NOT NULL,
  event_type TEXT NOT NULL,
  payload_json JSONB NOT NULL,
  created_at_ms BIGINT NOT NULL
);
~~~

The unique key above assumes one Enrollment per student/offering in the example lifecycle. If the product allows re-enrollment after cancellation, the business key must be adjusted; a technically valid transaction with the wrong constraint **is still a business bug**.

### Algorithm in Pseudocode

~~~text
BEGIN TRANSACTION;

SELECT publication_status, capacity, reserved, closes_at_ms, version
FROM course_offerings
WHERE offering_id = :offeringId
FOR UPDATE;

-- No Offering -> ROLLBACK, offering-not-found.

SELECT enrollment_id
FROM enrollments
WHERE offering_id = :offeringId
  AND student_id = :studentId;

-- Exists -> COMMIT, already-enrolled with original ID.
-- Do not increment counter, even if Offering just expired.

-- evaluateReservation(facts, evaluatedAtMs)
-- denied -> ROLLBACK, offering-unavailable.

INSERT INTO enrollments (
  enrollment_id, offering_id, student_id, created_at_ms, status
)
VALUES (
  :enrollmentId, :offeringId, :studentId, :evaluatedAtMs, 'PENDING'
);

UPDATE course_offerings
SET reserved = reserved + 1,
    version = version + 1
WHERE offering_id = :offeringId
  AND reserved < capacity;

-- Must check rowCount = 1, otherwise ROLLBACK.

INSERT INTO outbox_events (...)
VALUES (...);

COMMIT;
-- Only after commit succeeds may created be returned.
~~~

This is an **algorithm**, not a SQL script runnable verbatim: comments, `:namedParameters`, and branching logic must be implemented in the adapter.

**Known limitations:**

- `FOR UPDATE` locks the Offering row, not all related Enrollments. All write paths must uphold the same invariants, with unique constraints as the final safeguard.
- If a cancellation/seat-release flow exists, it must follow consistent transaction/lock ordering too.
- Deadlocks or serialization failures require retrying **the entire transaction** with proper idempotency.
- When commit succeeds yet the response is lost, the caller may still retry; look up the original record before incrementing `reserved`.

## 12. Isolation and Concurrency: Merely Opening a Transaction Is Not Enough

Suppose `capacity = 1`, `reserved = 0`:

~~~text
T1: SELECT sees 1 seat left.
T2: SELECT also sees 1 seat left.
T1: INSERT Enrollment A; UPDATE reserved.
T2: INSERT Enrollment B; UPDATE reserved.
~~~

If capacity checking happens only in an unlocked `SELECT` and the `UPDATE` has no guard, the outcome can fail depending on algorithm/isolation/constraints. `READ COMMITTED` does not automatically block every check-then-act race.

| Mechanism | Protects | Does Not Solve Automatically |
| --- | --- | --- |
| `SELECT ... FOR UPDATE` | Writers locking the same Offering are serialized | Long lock holds, deadlocks, outside DB |
| `UPDATE ... WHERE reserved < capacity` | Checks and increments counter atomically on one row | Must check row count; pair with `INSERT` |
| Optimistic version | Detects updates against stale snapshots | Requires retries/reloads and uniform compliance across write paths |
| Unique constraint | Prevents duplicate student/offering | Does not prevent overselling by itself |
| Serializable isolation | Schedules must match DB serialization guarantees | Can abort; requires retries |
| Distributed lock | Coordinates within a scope | Does not replace DB transactions/constraints if lock expires |

A conditional `UPDATE` can replace `FOR UPDATE` in a suitable design; what is mandatory is that **postconditions are tested under concurrency**, not picking a particular API name.

Never interpret `SERIALIZABLE` as "all business logic is right and cannot fail": DBs still raise serialization failures, and external APIs/emails are outside the DB commit.

## 13. A Persistence Adapter Enforcing the Contract with Transactions

The example below uses a thin database interface inside **infrastructure** to illustrate a transaction client. Application/domain **does not** depend on this SQL interface.

~~~typescript
// adapters/postgres/sql-support.ts
export type QueryResult<T> = Readonly<{
  rows: readonly T[];
  rowCount: number;
}>;

export interface SqlTransaction {
  query<T>(
    sql: string,
    parameters: readonly unknown[]
  ): Promise<QueryResult<T>>;
}

export interface SqlDatabase {
  /**
   * Callback completes -> COMMIT.
   * Callback throws -> ROLLBACK.
   * Promise resolves only after driver confirms commit.
   */
  withTransaction<T>(
    work: (tx: SqlTransaction) => Promise<T>
  ): Promise<T>;
}
~~~

**Important:** this interface is only a **contract required of the adapter**; a real implementation must use **one transaction connection** across all `tx.query` calls, never auto-commit individual statements, and never resolve the Promise before commit. If `withTransaction` fails those semantics, all higher-level code can break even though type-checking passes.

### Bringing Domain Policy into the Adapter Without Inverting Dependencies

In the specialized gateway pattern, the adapter calls **pure domain functions** on the snapshot just loaded under lock. That dependency flows **outer → inner**, obeying the Dependency Rule. The domain knows no SQL.

~~~typescript
// adapters/postgres/postgres-enrollment-placement.ts
import {
  evaluateReservation,
  type OfferingFacts
} from "../../domain/offering-reservation";
import type {
  EnrollmentPlacement,
  PlaceEnrollmentInput,
  PlaceEnrollmentOutcome
} from "../../application/ports/enrollment-placement";
import type {
  SqlDatabase,
  SqlTransaction
} from "./sql-support";

type OfferingRow = Readonly<{
  publication_status: unknown;
  capacity: unknown;
  reserved: unknown;
  closes_at_ms: unknown;
}>;

type IdRow = Readonly<{ enrollment_id: unknown }>;

function dbInteger(raw: unknown): number {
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

function rowToFacts(row: OfferingRow): OfferingFacts {
  const status = row.publication_status;
  if (
    status !== "DRAFT" &&
    status !== "PUBLISHED" &&
    status !== "ARCHIVED"
  ) {
    throw new Error("INVALID_DB_OFFERING_STATUS");
  }
  return {
    status,
    capacity: dbInteger(row.capacity),
    reserved: dbInteger(row.reserved),
    closesAtMs: dbInteger(row.closes_at_ms)
  };
}

function requireId(raw: unknown): string {
  if (typeof raw !== "string" || raw.length === 0) {
    throw new Error("INVALID_DB_ID");
  }
  return raw;
}
~~~

The mapper here clearly distinguishes **corrupt DB data** from a domain `FULL` result. Never convert an unknown enum or unsafe integer into `offering-unavailable`, as doing so masks data corruption.

### Executing the Atomic Write

~~~typescript
// adapters/postgres/postgres-enrollment-placement.ts (continued)
export class PostgresEnrollmentPlacement
  implements EnrollmentPlacement {

  constructor(private readonly db: SqlDatabase) {}

  async placeOnce(
    input: PlaceEnrollmentInput
  ): Promise<PlaceEnrollmentOutcome> {
    return this.db.withTransaction(async (tx) => {
      const found = await tx.query<OfferingRow>(
        "SELECT publication_status, capacity, reserved, closes_at_ms " +
        "FROM course_offerings WHERE offering_id = $1 FOR UPDATE",
        [input.offeringId]
      );

      if (!found.rows[0]) {
        return { kind: "offering-not-found" };
      }

      // Re-read business key inside the same transaction after row lock.
      const existing = await tx.query<IdRow>(
        "SELECT enrollment_id FROM enrollments " +
        "WHERE offering_id = $1 AND student_id = $2",
        [input.offeringId, input.studentId]
      );

      if (existing.rows[0]) {
        return {
          kind: "already-enrolled",
          enrollmentId: requireId(existing.rows[0].enrollment_id)
        };
      }

      const decision = evaluateReservation(
        rowToFacts(found.rows[0]),
        input.evaluatedAtMs
      );
      if (decision.kind === "denied") {
        return {
          kind: "offering-unavailable",
          reason: decision.reason
        };
      }

      // Single row INSERT in the same transaction.
      await tx.query(
        "INSERT INTO enrollments " +
        "(enrollment_id, offering_id, student_id, created_at_ms, status) " +
        "VALUES ($1, $2, $3, $4, 'PENDING')",
        [
          input.proposedEnrollmentId,
          input.offeringId,
          input.studentId,
          input.evaluatedAtMs
        ]
      );

      const update = await tx.query(
        "UPDATE course_offerings " +
        "SET reserved = reserved + 1, version = version + 1 " +
        "WHERE offering_id = $1 AND reserved < capacity",
        [input.offeringId]
      );

      if (update.rowCount !== 1) {
        // Infrastructure/invariant failure: throw to roll back INSERT.
        throw new Error("RESERVATION_CONCURRENT_CONFLICT");
      }

      await tx.query(
        "INSERT INTO outbox_events " +
        "(event_id, aggregate_id, event_type, payload_json, created_at_ms) " +
        "VALUES ($1, $2, $3, $4::jsonb, $5)",
        [
          "evt-" + input.proposedEnrollmentId,
          input.proposedEnrollmentId,
          "EnrollmentCreated",
          JSON.stringify({
            enrollmentId: input.proposedEnrollmentId,
            studentId: input.studentId,
            offeringId: input.offeringId
          }),
          input.evaluatedAtMs
        ]
      );

      return {
        kind: "created",
        enrollmentId: input.proposedEnrollmentId
      };
    });
  }
}
~~~

`withTransaction` **commits before returning from `placeOnce`** per contract. Inside the callback, `return { kind: "created" }` is only the **tentative** outcome; if committing after the callback fails, `withTransaction` must reject rather than returning `created`.

### What a Production Adapter Must Add

- Catch and classify deadlock / serialization / unique violations by **specific constraint**, never treating every SQL error code as `already-enrolled`.
- Ensure consistent lock ordering across all Enrollment/Offering write paths, including cancel/refund.
- Retry **the entire transaction** on eligible transient errors, never retrying only the last statement.
- Handle `unknown commit result` when connection drops right at commit.
- Use stable operation IDs or business keys for safe recovery.
- If preventing collisions between two requests sharing `proposedEnrollmentId` with different business keys, treat that as an ID-generation/integrity error, not a business duplicate.
- If `evaluatedAtMs` is merely an application-supplied evaluation time, clarify whether it remains valid at commit or whether DB time must be used.
- Handle outbox event IDs with the invariant that one Enrollment produces exactly one event of this type, or use a dedicated ID source with constraints.

The code illustrates a contract implementation, **not an off-the-shelf transaction library**, and does not automatically cover every PostgreSQL failure mode.

## 14. Two Ways to Place Transaction Boundaries in Architecture

Two valid approaches often coexist across different use cases.

### Approach A — Transactional Gateway Owns Atomicity

`EnrollmentPlacement.placeOnce` as shown earlier:

- Use case calls a single port representing **one business outcome**.
- Outer adapter opens/commits the transaction and executes the SQL.
- The core needs no awareness of transaction callbacks.
- Works well when cross-aggregate actions have clear postconditions and a consistent infrastructure mechanism.

**Trade-off:** overusing gateways for all logic can turn adapters into a "second use case" packed with business policies. Use only mappers, domain functions, and consistent guards per contract—never duplicate divergent policies.

### Approach B — Application Owns Transaction Scope Through a Port

When a use case coordinates several repositories in the same DB and wants explicit control over the transaction boundary, use a **Unit of Work / TransactionRunner port**:

~~~typescript
// application/ports/enrollment-unit-of-work.ts
export interface OfferingTxRepository {
  loadForUpdate(id: string): Promise<OfferingFacts | null>;
  reserveOne(id: string): Promise<void>;
}

export interface EnrollmentTxRepository {
  findByBusinessKey(
    studentId: string,
    offeringId: string
  ): Promise<string | null>;

  insert(input: {
    enrollmentId: string;
    studentId: string;
    offeringId: string;
    createdAtMs: number;
  }): Promise<void>;
}

export type EnrollmentTransaction = Readonly<{
  offerings: OfferingTxRepository;
  enrollments: EnrollmentTxRepository;
  events: {
    recordCreated(input: {
      enrollmentId: string;
      studentId: string;
      offeringId: string;
    }): Promise<void>;
  };
}>;

export interface EnrollmentUnitOfWork {
  run<T>(
    work: (tx: EnrollmentTransaction) => Promise<T>
  ): Promise<T>;
}
~~~

All repositories inside the callback **must bind to the same transaction connection**, rather than each calling `BEGIN/COMMIT`. The Unit of Work implementation lives in infrastructure; application knows only the interface.

### Never Pass Framework Objects Through Use Cases

~~~typescript
// Breaks the Dependency Rule when in application:
async execute(
  manager: EntityManager,
  prismaTx: Prisma.TransactionClient
) {
  // ...
}
~~~

If `EntityManager` or `Prisma.TransactionClient` enters application, implementation details dictate the boundary. A port can use pure types for callbacks/unit-of-work as shown above, yet evaluate whether that abstraction is truly needed by the use case.

### A Warning About Context Propagation

If a `TransactionRunner` implementation uses thread-local, context-local, or async-local storage to propagate connections, verify repository calls run **within the same context**. Firing a Promise without awaiting inside the callback can escape the transaction; never use asynchronous work running after the callback to write within the same commit.

## 15. Framework Decorators for Transactions: Keep Annotations in the Outer Ring

In Spring ecosystems, you can create a **transactional decorator** as a Spring-managed bean. It wraps a Spring-independent use case so controllers see outcomes only after the transaction boundary finishes.

~~~java
// adapter/bootstrap/TransactionalApproveEnrollment.java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class TransactionalApproveEnrollment {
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

`ApproveEnrollment`, `ApproveEnrollmentCommand`, and `ApproveEnrollmentResult` in the snippet are **illustrative application abstractions**, not built-in Spring APIs. The composition root wires the use case, repository adapters, and decorator.

**Key point:** in typical Spring proxy configurations, the transaction interceptor starts a transaction when called through the proxy, runs the method, and commits before the proxy call returns success. If commit fails after `useCase.execute` returns `approved`, the caller **must not** receive a success response. Transaction exceptions must be resolved at the boundary.

### Execution Flow Model

~~~mermaid
sequenceDiagram
    participant C as Controller
    participant TX as Spring Proxy / Tx Interceptor
    participant U as Use Case
    participant R as Repository Adapter
    participant DB as Database
    C->>TX: execute(command)
    TX->>DB: BEGIN
    TX->>U: execute(command)
    U->>R: load / save
    R->>DB: SQL / flush
    R-->>U: Expected result
    U-->>TX: Approved (tentative)
    TX->>DB: COMMIT
    DB-->>TX: Commit success
    TX-->>C: Approved
~~~

If commit throws, the final step **does not** happen as drawn. That is the difference between "the use case method returned an internal result" and "the entire transaction was confirmed."

### Operational Constraints

- Repositories must participate in **the same transaction manager / datasource**; calling a different database outside that transaction means the annotation creates no cross-DB atomicity.
- The decorator must not send emails inside a transaction-holding method.
- When a use case distinguishes business rejections, avoid writing and then returning a rejection outcome without rolling back.
- For background workers or async calls, verify the transaction context starts on the right thread/coroutine and closes at the right boundary.

## 16. Spring `@Transactional` Does Not Mean "Every Method in the Class Is Atomic"

### The Self-Invocation Trap

~~~java
@Service
public class EnrollmentJob {
    public void handle() {
        // Calls on this directly; usually bypasses Spring proxy.
        this.applyOne();
    }

    @Transactional
    public void applyOne() {
        // May not have a transaction started by this annotation
        // when invoked from handle() on the same instance.
    }
}
~~~

In Spring **proxy mode**, calling a method on `this` inside the same object does not pass through the proxy interceptor; the transaction annotation on `applyOne` may not apply along that call path. Use another decorator bean, invoke through the Spring proxy, or use an explicitly designed transaction runner. If using weaving instead of proxies, semantics can differ; never generalize all Spring deployments as identical.

### Other Traps

| Situation | Why Dangerous? | Mitigation |
| --- | --- | --- |
| `private` method annotated with `@Transactional` | Standard proxies do not intercept as expected | Place boundary on a method/bean called through a proxy |
| Class instantiated via `new` outside container | Not a managed proxy | Wire dependencies through composition root / DI |
| Self-invocation inside same bean | Bypasses proxy | Call via another bean/decorator |
| `@Async` work running on another thread | Thread-bound transaction does not propagate automatically | Open a dedicated transaction for async work |
| Method calls HTTP API inside transaction | Holds locks long; HTTP does not roll back | Outbox/workflow; keep remote calls out of DB transactions |
| Multiple datasources / transaction managers | One annotation controls only its configured scope | Choose real boundaries; do not guess cross-DB atomicity |
| `readOnly = true` | Hint/optimization per DB/provider, not absolute write-prevention | Separate query/write paths and DB permissions |

Never conclude an operation "is transactional" merely by seeing an annotation in source code. **Test at runtime using transaction instrumentation, commit/rollback checks, and reads from a fresh connection.**

## 17. Propagation: `REQUIRES_NEW` Can Break Decided Atomicity

An active transaction can call another transactional method. Spring's propagation settings govern how scopes interact.

| Propagation | Common Meaning | Risk If Misunderstood |
| --- | --- | --- |
| `REQUIRED` | Joins existing transaction or creates a new one | Inner failure can mark the whole transaction rollback-only |
| `REQUIRES_NEW` | Suspends outer, opens an independent transaction | Inner commit persists even if outer rolls back |
| `MANDATORY` | Requires an existing transaction | Errors if called outside a boundary |
| `SUPPORTS` | Uses transaction if present, otherwise runs non-transactionally | Atomicity varies by caller |
| `NOT_SUPPORTED` | Runs outside current transaction | Writes mid-workflow can auto-commit |
| `NESTED` | Uses savepoints when transaction manager supports it | Not a distributed nested transaction; support limitations apply |

### Example Breaking Postconditions

~~~java
@Transactional
public void placeEnrollment(Command command) {
    enrollmentRepository.insert(command);
    auditService.writeAuditRequiresNew(command); // Commits independently.
    reservationRepository.reserveOne(command);
    // If reserveOne fails, main transaction rolls back,
    // yet audit committed under REQUIRES_NEW remains persisted.
}
~~~

If `audit` is purely a technical log permitted to survive even when business logic fails, that can be valid. If `audit` means "Enrollment was created successfully," committing it independently before the main transaction finishes is wrong.

**An annotation is neither good nor bad by itself.** Right or wrong depends on **published postconditions**. When business logic requires a single commit, never use `REQUIRES_NEW` for facts belonging to that same atomic set.

### Rollback-Only and `UnexpectedRollbackException`

If a `REQUIRED` inner scope marks the transaction rollback-only, the outer method might catch the exception and return "success." Yet the transaction manager will refuse to commit as hoped; Spring may throw `UnexpectedRollbackException` when the outer method attempts to commit.

Never mask errors with `catch` and assume commit still happens. Failures occur at the **transaction boundary**, potentially after the inner use case already produced a result.

## 18. Exception and Rollback Rules Must Be Clear

In common Spring `@Transactional` configurations, rollback defaults to `RuntimeException` and `Error`; a **checked exception** may **not** trigger rollback unless configured with matching rollback rules.

~~~java
@Transactional(rollbackFor = Exception.class)
public void placeEnrollment(PlaceCommand command)
    throws EnrollmentPersistenceException {

    reserveSeat(command.offeringId());
    insertEnrollment(command);

    // If checked EnrollmentPersistenceException is thrown,
    // rollbackFor protects the transaction as defined.
}
~~~

The snippet illustrates a project-defined checked exception; it is not built into the JDK or Spring.

### Never Swallow Errors After Partial Writes

~~~java
// Anti-pattern: exception swallowed; outer transaction may commit.
@Transactional
public PlacementResult place(PlaceCommand command) {
    insertEnrollment(command);

    try {
        reserveSeat(command.offeringId());
    } catch (Exception ignored) {
        return PlacementResult.rejected(); // Dangerous.
    }

    return PlacementResult.created();
}
~~~

If `reserveSeat` fails after `insertEnrollment` has already been written/scheduled by the ORM, returning `rejected` without rolling back can commit an orphaned record. Moreover, some DB errors already mark the transaction rollback-only, making continued operations on that persistence context unsafe.

Proper approach:

- Check all **business rejections before writing** whenever possible.
- If a failure occurs after writing part of the atomic set, **throw an error triggering rollback** or use a Unit of Work with explicit abort semantics.
- Classify business conflicts vs. technical failures after rollback has executed.
- Never return `created` before the transaction manager confirms commit.

### Result Unions Do Not Auto-Rollback

A use case returning `{ kind: "conflict" }` instead of throwing is completely fine when **no writes happened**. Once writes occurred, however, the transaction runner needs an `abort` mechanism or the use case must throw an error translated back to a result at the boundary **after rollback**. Never assume "no throw" implies "no writes."

## 19. Flush, SQL Execution, and Commit Are Three Distinct Milestones

Especially with JPA/Hibernate, `persist`, setters, and `save` usually mutate the **persistence context**; SQL may be emitted later at flush time, or earlier due to ID-generation/provider mechanics. `flush` sends synchronized changes yet **does not commit**.

~~~mermaid
sequenceDiagram
    participant U as Use Case
    participant ORM as ORM / Persistence Context
    participant DB as Database
    U->>ORM: change managed entity
    Note over ORM: Dirty / queued operations
    U->>ORM: flush or automatic flush
    ORM->>DB: INSERT / UPDATE / DELETE
    DB-->>ORM: SQL accepted in transaction
    U->>DB: COMMIT
    DB-->>U: Commit confirmed
~~~

Depending on flush mode, queries, ID generation, and drivers, SQL may run at different times. Never claim "every `save` runs SQL immediately" or "SQL never runs before `flush()`."

| Milestone | Can Conclude | Cannot Yet Conclude |
| --- | --- | --- |
| Domain method succeeds | Object invariants were checked | DB changed |
| Managed entity dirty | ORM sees new state needing sync | SQL executed |
| `flush` succeeds | Corresponding SQL accepted by DB inside transaction | Commit will definitely succeed |
| Commit succeeds | Atomic set confirmed per DB transaction | Email/broker received it |
| HTTP 201 sent | Client may have received "created" | Not proof DB committed if controller sent too early |

Deferred constraints or serialization failures can cause **commit to fail after a successful flush**. Therefore, never publish external events in `@PostUpdate` or right after `flush` if the event must represent a committed fact.

## 20. Optimistic Concurrency and Pessimistic Locking

For a versioned aggregate, optimistic concurrency typically uses:

~~~sql
UPDATE enrollments
SET status = 'ACTIVE',
    version = version + 1
WHERE enrollment_id = $1
  AND version = $2
  AND status = 'PENDING'
RETURNING enrollment_id, version;
~~~

If two admins both load version 4:

~~~text
T1: loaded PENDING version=4.
T2: loaded PENDING version=4.
T1: UPDATE ... WHERE version=4 -> saved, version=5.
T2: UPDATE ... WHERE version=4 -> 0 rows -> conflict.
~~~

**The use case must reload and reapply domain guards** if retrying. Never merely bump `expectedVersion` from 4 to 5 to bypass the concurrency check.

For reservations/capacity, row locks or conditional updates are usually suitable. Neither solves external side effects; never use DB locks to try to "lock" an HTTP API not participating in the transaction.

### Lock Ordering and Throughput

If workflow A locks Offering then Enrollment while workflow B locks Enrollment then Offering, deadlocks can happen. Establish a lock order across writers, use appropriate timeouts/retries, and keep transactions short.

An Offering with heavy concurrent traffic can become a **hot row**. That is a trade-off to measure; optimizations like capacity bucketing must be tested to uphold invariants—never trade overselling for throughput.

## 21. Idempotency and Unknown Commit Outcomes

One of the hardest failures:

~~~text
T1: PlaceEnrollment creates Enrollment + reserves seat.
T2: DB COMMIT completed successfully.
T3: Connection dies before app receives COMMIT ACK.
T4: Client sees timeout and retries.
~~~

The adapter **lacks enough information** to conclude whether the transaction failed or succeeded when a connection error happens around commit. Returning "not created" can be wrong.

### Three Easily Confused Mechanisms

| Mechanism | Key | Protects |
| --- | --- | --- |
| Business uniqueness | `studentId + offeringId` | Prevents two Enrollments per illustrative rule |
| Operation idempotency | `operationId` + actor + payload fingerprint | Retrying a command does not repeat effects/outcomes |
| Optimistic version | `aggregateId + version` | Prevents overwriting stale snapshots |

On retry, `placeOnce` must **check the original record by business key before incrementing seats**. If the contract requires returning **the exact outcome of the original command**, including rejected commands, a durable operation/result ledger is required.

### Idempotency Does Not Automatically Solve Email

A unique constraint blocks duplicate Enrollments, yet if code sends an email on every `already-enrolled`, the learner still gets multiple emails. With an outbox, insert `EnrollmentCreated` only in the transaction that actually **created** the record, and have consumers dedupe by event ID.

### Caution with Client-Generated Request IDs

If the same `operationId` is reused with two different payloads, the system must detect the mismatch instead of silently returning the old result. Operation keys must be scoped appropriately by actor/tenant and retained per business obligations.

## 22. Transactional Outbox Bridges Two Systems Without a Shared Transaction

Suppose `EnrollmentCreated` must be sent to a message broker after enrollment commits. Two steps:

~~~typescript
await placement.placeOnce(command); // database commit
await broker.publish({ type: "EnrollmentCreated" });
~~~

do not form an atomic transaction. If the process crashes after commit yet before publish, the event can be lost. If published before commit, the event can describe an Enrollment that never existed due to rollback.

### Outbox: Record Intent to Emit in the Same Transaction

~~~mermaid
sequenceDiagram
    participant U as Use Case
    participant A as Placement Adapter
    participant DB as DB Transaction
    participant R as Outbox Relay
    participant B as Message Broker
    participant C as Event Consumer

    U->>A: placeOnce
    A->>DB: INSERT Enrollment + UPDATE seats + INSERT outbox
    DB-->>A: COMMIT
    A-->>U: created
    R->>DB: Load unpublished events
    R->>B: Publish EnrollmentCreated
    B-->>C: At-least-once delivery
    C->>C: Deduplicate eventId
~~~

**The outbox preserves event truthfulness** because it is saved only when the business transaction commits. It **does not** guarantee the broker or consumer processes events once; the relay may publish duplicates, and consumers must be idempotent.

### What an Outbox Must Declare

- When an Enrollment already exists, repeated requests create no new event.
- `eventId` is stable for deduplication.
- The relay tracks publish/claim state and handles retries, failures, and redeliveries.
- Consumers run asynchronously; email is not part of the enrollment's atomic success contract.

Not every event needs an outbox: if a notification is non-critical and dropping one is acceptable, a simpler option may do. That decision must be an **accepted trade-off**, not an accidental consequence of the framework.

## 23. Multiple Databases and Services: `@Transactional` Does Not Create Distributed Atomicity

Suppose `SchedulingService` holds seats in database A while `EnrollmentService` creates records in database B. Code in `EnrollmentService`:

~~~typescript
await schedulingApi.reserveSeat(offeringId);
await localEnrollmentRepository.insert(enrollment);
~~~

even if `localEnrollmentRepository` uses a transaction, `schedulingApi.reserveSeat` is **outside the local transaction**. If inserting the Enrollment fails, `SchedulingService` may still hold the seat.

### Never Claim Cross-HTTP Atomicity

~~~mermaid
flowchart LR
    U["PlaceEnrollment"] --> S["SchedulingService<br/>DB A"]
    U --> E["EnrollmentService<br/>DB B"]
    S -.->|"no shared local DB transaction"| E
~~~

Possible directions:

1. **Redesign consistency boundaries:** move data needing joint commits into one service/database able to coordinate atomicity properly.
2. **Saga / process manager:** model `PENDING_RESERVATION → CONFIRMED/REJECTED` and compensations.
3. **Change contract to eventual consistency:** API returns `accepted-for-processing` instead of claiming `created` immediately.
4. **Distributed transactions / XA / 2PC:** only when infrastructure genuinely supports them and the team accepts complexity/availability costs; never default to them across microservices.

### Compensation Is Not Rollback

When one service held a seat and creating the Enrollment later fails, `releaseSeat` is a **new business side effect** that can fail and require retries. It lacks the natural atomicity of SQL rollback. The interval between reserve and release is an intermediate state that must be designed.

## 24. Eventual Consistency Workflows Must Have Real States

A distributed reservation workflow can have states:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING_RESERVATION: Request accepted
    PENDING_RESERVATION --> CONFIRMED: Seat reserved + enrollment recorded
    PENDING_RESERVATION --> REJECTED: No seat / invalid
    PENDING_RESERVATION --> RETRYING: Timeout / unknown outcome
    RETRYING --> PENDING_RESERVATION: Verify + retry idempotently
    CONFIRMED --> [*]
    REJECTED --> [*]
~~~

The contract can then separate `accepted` from `confirmed`, with an operation ID and tracking endpoint/notification.

**Never swap a database-transaction adapter for a queue-based workflow while still returning `created` right after enqueueing** if `created` previously meant Enrollment + seat committed. That violates the postconditions callers depend on.

### Consistency Scope Must Be Stated Explicitly

| Situation | Is One DB Transaction Sufficient? | Choice |
| --- | --- | --- |
| One Enrollment aggregate in one DB | Usually yes with guards/versions | Repository transaction |
| Enrollment + Offering in same DB | Yes if transactions/constraints are right | Transactional gateway / Unit of Work |
| DB + message broker | No shared local transaction | Outbox and idempotent relay |
| Independent DB A + DB B | No | Saga/restructure, or true distributed tx if supported |
| DB + email API | No | Post-commit notification / compensation |
| DB + external filesystem | No natural shared atomic commit | Workflow/cleanup/idempotency |

## 25. Policy Evaluation Timing and Transaction Length

An often-overlooked timing point: a request sent before the deadline yet processed after the deadline. Domain policy must specify explicitly whether to evaluate against:

- Verified **command submission time**,
- **Use-case execution start time** via `Clock`, or
- **Transaction protection and commit time**.

In our example, `PlaceEnrollment` passes `evaluatedAtMs` from application and the adapter evaluates against it. If business requires "seat must be held **before the deadline at commit**," the adapter must re-check against a trusted time source inside the transaction; never trust client-supplied timestamps as truth.

### Transactions Just Short Enough

A transaction holding an Offering row lock while:

- calling a slow payment API,
- downloading files from cloud storage,
- sending email, or
- waiting for a queue worker,

increases lock contention, deadlocks, and timeouts. Never open a transaction "wrapping the entire request" just to feel safe. Move non-rollbackable effects to workflows/outboxes, and keep transactions scoped to data **that must commit together**.

**Pragmatic viewpoint:** atomicity decisions are **fixed by business rules**; timing, locking, isolation, retry, and transaction propagation details can vary with infrastructure while upholding the same commitment.

## 26. Writing Atomicity Decisions as a Reviewable Contract

Before picking framework annotations, write a short **decision record** for the use case. Example:

### ADR — Enrolling in a Course Offering

**Context:** `Enrollment` and `CourseOffering` are stored in one PostgreSQL database. One accepted enrollment corresponds to one seat.

**Business commitments:**

- `created` occurs only when the new Enrollment, one reserved seat, and the outbox event have **committed together**.
- `already-enrolled` returns the original Enrollment ID without reserving another seat.
- `offering-unavailable` creates no Enrollment and leaves counters unchanged.
- When two learners concurrently race for one seat, only one receives `created`.
- Infrastructure failures or unknown commit outcomes **must not** be converted into certain business rejections.
- Email is outside the atomic change set; a consumer processes the event after commit.

**Mechanism decision:** single-database transaction, locking/conditionally updating Offering, unique constraint on business key, inserting Enrollment and outbox in the same transaction.

**Limits:** no cross-email/broker atomicity; if Offering ever moves to another database, re-evaluate the boundary or switch workflow to pending states.

**Verification:** port contract tests, multi-connection integration tests, rollback/fault-injection tests, and SQL/commit inspection.

### Two Contracts That Look Similar Yet Differ in Meaning

| Contract A | Contract B |
| --- | --- |
| `created` = transaction committed Enrollment + seat | `accepted` = message recorded for processing |
| Retry returns original ID if created | Retry returns operation ID for tracking |
| Requires strong consistency | Can process eventually |
| Single DB transaction can fit | Workflow/queue and durable states |
| Caller can display "seat secured" | Caller should only display "processing" |

Switching from A to B **is not merely swapping an adapter** if the UI and processes depend on postcondition A. It is a business contract change that must be discussed and tested.

## 27. Domain Unit Tests: Verifying Policy Without Faking DB Transactions

`evaluateReservation` can be tested purely without running PostgreSQL or Spring:

~~~typescript
// tests/domain/offering-reservation.test.ts
import { strict as assert } from "node:assert";
import { evaluateReservation } from
  "../../domain/offering-reservation";

const open = {
  status: "PUBLISHED" as const,
  capacity: 1,
  reserved: 0,
  closesAtMs: 2000
};

assert.deepEqual(
  evaluateReservation(open, 1000),
  { kind: "allowed" }
);

assert.deepEqual(
  evaluateReservation(
    { ...open, reserved: 1 }, 1000
  ),
  { kind: "denied", reason: "FULL" }
);

assert.deepEqual(
  evaluateReservation(open, 2001),
  { kind: "denied", reason: "DEADLINE_PASSED" }
);

assert.deepEqual(
  evaluateReservation(
    { ...open, status: "DRAFT" }, 1000
  ),
  { kind: "denied", reason: "NOT_PUBLISHED" }
);

assert.throws(() => evaluateReservation(
  { ...open, reserved: 2 }, 1000
));
~~~

Additional tests needed: capacity 0, negative reserved, invalid timestamps, exact deadline boundary, unknown enums, non-safe integers.

**Domain unit tests prove only** snapshot evaluation logic. They **cannot** prove that two requests reading the same snapshot are serialized properly or that transactions roll back.

## 28. Use Case Unit Tests: Protecting Orchestration and Trust Boundaries

Use a fake port implementing the contract via mock results to test `PlaceEnrollment` independently of frameworks.

~~~typescript
// tests/application/place-enrollment.test.ts
import { strict as assert } from "node:assert";
import { PlaceEnrollment } from
  "../../application/use-cases/place-enrollment";
import type {
  EnrollmentPlacement
} from "../../application/ports/enrollment-placement";

let received: unknown = null;
let invoked = 0;

const placement: EnrollmentPlacement = {
  async placeOnce(input) {
    invoked += 1;
    received = input;
    return {
      kind: "created",
      enrollmentId: input.proposedEnrollmentId
    };
  }
};

const useCase = new PlaceEnrollment(
  placement,
  { nowMs: () => 1000 },
  { next: () => "enr-42" }
);

const allowed = await useCase.execute({
  actorStudentId: "student-7",
  studentId: "student-7",
  offeringId: "offering-9"
});

assert.deepEqual(allowed, {
  kind: "created",
  enrollmentId: "enr-42"
});
assert.deepEqual(received, {
  studentId: "student-7",
  offeringId: "offering-9",
  proposedEnrollmentId: "enr-42",
  evaluatedAtMs: 1000
});

const denied = await useCase.execute({
  actorStudentId: "student-7",
  studentId: "student-8",
  offeringId: "offering-9"
});

assert.deepEqual(denied, { kind: "not-authorized" });
assert.equal(invoked, 1);
~~~

Fake tests prove the use case skips the gateway when actor and student differ. Yet if the HTTP controller takes `actorStudentId` directly from the body, **both IDs can be spoofed**; controller tests must prove the actor comes from authenticated middleware/session.

### Never Use Fakes to "Prove Transactions"

A fake `placeOnce` returning `created` performs no commit. Hence unit test results prove only that the use case orchestrates properly over a contracted port; real atomicity guarantees must be checked via **contract/integration tests** of the adapter.

## 29. Shared Contract Suite for All `EnrollmentPlacement` Adapters

A suite of **port contract tests** ensures every implementation preserves the same semantics for outcomes, idempotency, and state.

### Required Fixture

~~~typescript
// tests/contracts/enrollment-placement.contract.ts
import { describe, it, beforeEach, afterEach } from "node:test";
import { strict as assert } from "node:assert";
import type {
  EnrollmentPlacement
} from "../../application/ports/enrollment-placement";

type Fixture = Readonly<{
  gateway: EnrollmentPlacement;

  seedOffering(input: {
    offeringId: string;
    status: "DRAFT" | "PUBLISHED" | "ARCHIVED";
    capacity: number;
    reserved: number;
    closesAtMs: number;
  }): Promise<void>;

  readState(offeringId: string): Promise<{
    reserved: number;
    enrollmentIds: readonly string[];
    outboxCount: number;
  }>;

  dispose(): Promise<void>;
}>;

export function placementContract(
  name: string,
  createFixture: () => Promise<Fixture>
): void {
  describe(name, () => {
    let fixture: Fixture;

    beforeEach(async () => {
      fixture = await createFixture();
    });

    afterEach(async () => {
      await fixture.dispose();
    });

    // Test cases below belong inside this describe block.
  });
}
~~~

Implement `createFixture` for an in-memory adapter (if present) and for the PostgreSQL adapter. Each test uses an isolated database/schema sandbox, never running destructive operations on production.

### Creating an Enrollment and Retrying

~~~typescript
it("created commits Enrollment and exactly one seat", async () => {
  await fixture.seedOffering({
    offeringId: "offering-9",
    status: "PUBLISHED",
    capacity: 2,
    reserved: 0,
    closesAtMs: 2000
  });

  const first = await fixture.gateway.placeOnce({
    studentId: "student-7",
    offeringId: "offering-9",
    proposedEnrollmentId: "enr-42",
    evaluatedAtMs: 1000
  });

  assert.deepEqual(first, {
    kind: "created",
    enrollmentId: "enr-42"
  });

  const again = await fixture.gateway.placeOnce({
    studentId: "student-7",
    offeringId: "offering-9",
    proposedEnrollmentId: "enr-43",
    evaluatedAtMs: 3000 // Even after Offering expired.
  });

  assert.deepEqual(again, {
    kind: "already-enrolled",
    enrollmentId: "enr-42"
  });

  const state = await fixture.readState("offering-9");
  assert.equal(state.reserved, 1);
  assert.deepEqual(state.enrollmentIds, ["enr-42"]);
  assert.equal(state.outboxCount, 1);
});
~~~

This test protects **business uniqueness**, preventing counter repetition and duplicate events for the same enrollment.

### Rejection Due to Capacity

~~~typescript
it("full offering leaves no side effects", async () => {
  await fixture.seedOffering({
    offeringId: "offering-9",
    status: "PUBLISHED",
    capacity: 0,
    reserved: 0,
    closesAtMs: 2000
  });

  const result = await fixture.gateway.placeOnce({
    studentId: "student-8",
    offeringId: "offering-9",
    proposedEnrollmentId: "enr-50",
    evaluatedAtMs: 1000
  });

  assert.deepEqual(result, {
    kind: "offering-unavailable",
    reason: "FULL"
  });

  const state = await fixture.readState("offering-9");
  assert.equal(state.reserved, 0);
  assert.deepEqual(state.enrollmentIds, []);
  assert.equal(state.outboxCount, 0);
});
~~~

Add cases for `DRAFT` Offerings, expired offerings, non-existent offerings, same business key from multiple actors/handlers, and primary-ID collisions.

**Fixture note:** using `capacity = 0, reserved = 0` tests `FULL` without creating a fake Enrollment or an inconsistent counter lacking matching records. To test a high-capacity full offering, fixtures should also seed committed Enrollments matching the counter. The test above verifies only the `FULL` outcome and zero write effects for the **new request**.

## 30. Integration Test: Two Connections Racing for the Last Seat

An in-memory fake can serialize every operation inside one process. To prove the database **maintains atomicity across connections/processes**, use real PostgreSQL or an equivalent environment.

### Scenario

1. Seed Offering `capacity=1`, `reserved=0`.
2. Open **two independent connections**.
3. Simultaneously submit requests from two different students.
4. Wait for both transactions to finish.
5. Read the database from a **fresh connection** and verify invariants.

~~~typescript
// Integration test pseudocode (DB fixtures must be implemented for real).
const results = await Promise.all([
  gatewayOnConnectionA.placeOnce({
    studentId: "student-1",
    offeringId: "offering-9",
    proposedEnrollmentId: "enr-101",
    evaluatedAtMs: 1000
  }),
  gatewayOnConnectionB.placeOnce({
    studentId: "student-2",
    offeringId: "offering-9",
    proposedEnrollmentId: "enr-102",
    evaluatedAtMs: 1000
  })
]);

assert.equal(
  results.filter(r => r.kind === "created").length,
  1
);

// The other outcome under the example contract is FULL.
assert.equal(
  results.filter(
    r => r.kind === "offering-unavailable" &&
         r.reason === "FULL"
  ).length,
  1
);

// Verify via a separate DB connection after commit:
const state = await inspectCommittedState("offering-9");
assert.equal(state.reserved, 1);
assert.equal(state.enrollmentCount, 1);
assert.equal(state.outboxCount, 1);
~~~

This is illustrative pseudocode; `gatewayOnConnectionA`, `gatewayOnConnectionB`, and `inspectCommittedState` must be built in real test fixtures. If the adapter under test returns a conflict/serialization error instead of `FULL` under contention, the contract must specify retries or outcomes explicitly; never assume every DB returns the exact same code without a retry policy.

### One Trial Is Not Enough

`Promise.all` only lets two async calls overlap; it **does not prove** parallel execution hits the exact race window. Stronger tests use barriers/instrumentation at the appropriate read/lock point to force controlled contention, or run randomized stress tests over many iterations. Even then, inspecting **committed DB state** remains the most important check.

### What Must Be Observed

- One wins, one does not write.
- `reserved <= capacity` after commit.
- Every created Enrollment corresponds to one seat.
- Business keys remain unique.
- Outbox contains only the event for the truly created Enrollment.
- No hanging transactions, uncontrolled lock timeouts, or infinite deadlocks.

## 31. Fault Injection: Full Rollback and Unknown Commits

### Case A — Error After `INSERT` Enrollment, Before `UPDATE` Offering

Intentionally throw an error inside the transaction after `INSERT` and before incrementing the counter:

~~~text
BEGIN;
LOCK Offering;
INSERT Enrollment;
THROW InjectedFailure;
ROLLBACK;
~~~

After the transaction finishes, inspect using another connection:

~~~text
New Enrollment       = does not exist
Offering.reserved    = unchanged
Enrollment's Outbox  = does not exist
~~~

If the Enrollment remains, the implementation may have used **auto-commit / a different connection** or swallowed the error, letting the transaction partially commit.

### Case B — Error After `UPDATE` Offering, Before `INSERT` Outbox

~~~text
BEGIN;
INSERT Enrollment;
UPDATE Offering.reserved;
THROW InjectedFailure;
ROLLBACK;
~~~

Neither a persisted Enrollment, an incremented counter, nor an orphan event may remain. When outbox is part of the postcondition, all three must commit or roll back together.

### Case C — SQL Flush Succeeds, Commit Fails

With JPA/Hibernate, SQL can flush and then the transaction fails at commit due to deferred constraints or serialization. Never return `created` just because `entityManager.flush()` returned.

### Case D — Commit Succeeds Yet Response Is Lost

1. Let the transaction commit successfully.
2. Simulate connection drop before the caller receives the ACK.
3. Caller retries with the same student/offering and operation ID if applicable.
4. Verify only one Enrollment, one seat, and one outbox event exist.
5. If the caller needs the original command result, use an operation/result ledger to return exact history.

**Never use a timeout error to conclude the transaction definitely rolled back.**

### Testing a Swallowed Exception in Spring

~~~java
@Transactional
public PlacementResult handle(Command command) {
    insertEnrollment(command);

    try {
        reserveSeat(command.offeringId());
    } catch (Exception ex) {
        // Wrong: no reliable rollback decision.
        return PlacementResult.rejected();
    }

    return PlacementResult.created();
}
~~~

Tests must prove that when `reserveSeat` fails, **it does not commit the Enrollment**. If real code returns `rejected` and lets the transaction commit, it violates the postcondition.

## 32. Testing Spring Transactions: Does the Annotation Actually Run?

In Spring, an annotation can fail to take effect for many reasons: bean constructed with `new` outside the container, self-invocation bypassing the proxy, `private` methods, transaction manager bound to the wrong datasource, or `@Async` work on another thread.

### Integration Test Using Real Commit/Rollback

Scenario:

~~~java
// Pseudocode: uses Spring application context,
// isolated test repository/database.

@Autowired TransactionalPlacementService service;
@Autowired JdbcTemplate jdbc;

@Test
void rollsBackAllWritesWhenSecondStepFails() {
    givenOfferingWithOneSeat();
    service.setFailurePointForTest("AFTER_ENROLLMENT_INSERT");

    assertThrows(
        InjectedPersistenceFailure.class,
        () -> service.place(
            new PlaceCommand("student-7", "offering-9")
        )
    );

    // Query with a fresh connection/transaction, not just
    // inspecting managed entities in the old persistence context.
    assertEquals(0, countNewEnrollments());
    assertEquals(0, readReservedSeats());
    assertEquals(0, countOutboxEvents());
}
~~~

This is a **sketch**; helpers/fixtures are not built-in Spring APIs; prefer injecting a controlled fault-injection dependency instead of a mutable flag on a singleton production service. Tests must go through the **real Spring proxy** and query committed data via an independent context.

### Warning About Default Test Rollback

Many Spring tests such as `@DataJpaTest` run inside a test transaction and auto-roll back at the end. Seeing data rolled back at the test level **does not prove the production method has a proper transaction boundary**. Invoke through the real bean/proxy, verify real commit on the happy path and proper rollback on the failure path using an independent connection/transaction.

### Testing Propagation

Deliberately create a `REQUIRES_NEW` scenario on an inner service with outer rollback:

- If inner data is allowed to persist when outer fails, tests must prove it remains.
- If the business contract requires **joint rollback**, tests must prove inner shares the same scope; `REQUIRES_NEW` will fail this test.

Tests must verify not merely the presence of an annotation, but **database state** after commit/rollback.

## 33. Architecture and Composition Root: Where Mechanisms Live

For the single-database gateway design, the composition root constructs the use case with the PostgreSQL port implementation:

~~~typescript
// bootstrap/build-enrollment-app.ts (sketch)
import { PlaceEnrollment } from
  "../application/use-cases/place-enrollment";
import { PostgresEnrollmentPlacement } from
  "../adapters/postgres/postgres-enrollment-placement";
import type { SqlDatabase } from
  "../adapters/postgres/sql-support";

export function buildEnrollmentApp(
  db: SqlDatabase,
  clock: { nowMs(): number },
  idSource: { next(): string }
) {
  const placement = new PostgresEnrollmentPlacement(db);
  const placeEnrollment = new PlaceEnrollment(
    placement,
    clock,
    idSource
  );

  return { placeEnrollment };
}
~~~

The composition root knows both adapters and use cases, as intended. In Spring, bean configuration and proxies are also part of the composition root or adapter/bootstrap layer.

### Dependency Edges That Should Be Checked

~~~text
domain            -> (no framework dependencies)
application       -> domain + port interfaces
adapters/postgres -> application port + domain + DB library
bootstrap         -> application + adapter implementations
controller        -> application input port / use case
~~~

Imports to block:

~~~typescript
// WRONG inside application:
import { PrismaClient } from "@prisma/client";

// WRONG inside domain:
import { TransactionManager } from "some-orm";

// WRONG inside use case:
import { PostgresEnrollmentPlacement } from
  "../../adapters/postgres/postgres-enrollment-placement";
~~~

Architecture tests or import lint rules catch dependencies pointing the wrong way. They do not prove DB atomicity, yet they prevent framework changes from pulling infrastructure into domain/application.

### Same Contract, Two Different Implementations

An in-memory adapter is great for unit tests and demos, yet does not guarantee consistency **across multiple processes**. Never substitute it for PostgreSQL in production simply because both say `implements EnrollmentPlacement`. Contract tests must also verify **operational guarantees required by the business**.

## 34. Anti-Patterns: Confusing Transaction Mechanisms with Business Decisions

| Anti-Pattern | Problem | Fix |
| --- | --- | --- |
| "Having `@Transactional` means it's atomic" | Scope/connection/propagation may be wrong | Write postconditions + integration tests |
| Domain imports `TransactionManager` | Violates Dependency Rule | Consumer-owned port / gateway / Unit of Work |
| Use case calls two auto-committing repositories | Can write halfway | Same transaction or atomic gateway |
| Sending email inside DB transaction | HTTP does not roll back; holds locks long | Outbox and post-commit worker |
| Returning `created` right after `flush` | Commit can still fail | Result only after transaction boundary succeeds |
| Catching exception after writing and returning rejected | Outer tx may commit partial writes | Abort/rollback, then map outcome |
| `REQUIRES_NEW` on step that must roll back together | Inner commits independently | Same transaction or change contract |
| Self-invocation calling `@Transactional` method | Bypasses proxy in Spring proxy mode | Separate transactional decorator/bean |
| `@Async` expecting caller's transaction | Transaction context may not propagate across threads | Dedicated transaction in worker |
| Reading capacity outside lock then writing | Race / oversell | Lock or conditional update + constraints |
| Using only a unique constraint for capacity | Unique does not prevent counter overflow | Atomic capacity guard |
| Retrying only `INSERT` after deadlock | May sit outside the transaction | Retry entire unit with idempotency |
| Treating timeout after commit as rollback | Creates duplicates or reports falsely | Unknown outcome + business/operation key |
| Using inbox/outbox and claiming exactly-once | Broker/consumer still redeliver | Idempotent consumers |
| Switching DB gateway to enqueue while returning `created` | Changes success semantics | Explicit `accepted`/`pending` outcome |
| Treating `readOnly=true` as absolute write prohibition | Usually a hint/optimization | DB permissions, read-only boundaries, tests |
| Wrapping local tx around another HTTP service | Creates no distributed atomicity | Saga / restructure / dependency contract |
| Green mocked unit tests assumed to prove DB works | Doesn't test locking/rollback | Integration / concurrency tests |
| Overly wide transaction holding all queries/emails | Lock contention, timeouts | Keep only minimal atomic set |
| Undocumented isolation and lock ordering | Deadlocks, unpredictable serialization/retries | ADR + measurement/testing |
| Not testing rollback after swallowed exceptions | May partially commit | Fault injection through real proxy |

**Frameworks are not the enemy.** `@Transactional`, `TransactionTemplate`, `EntityManager`, and SQL transactions are valuable tools. Trouble begins only when mechanisms become **the source of truth for business policy** without written, verified contracts.

## 35. Process for Refactoring Scattered Transaction Annotations

A legacy system may have `@Transactional` scattered everywhere, each repository calling `save`, and controllers sending emails directly. Instead of shuffling annotations arbitrarily, refactor in order:

1. **Rewrite the business action:** a learner enrolls, receives one seat, with no duplicates.
2. **Lock down outcomes and invariants:** `created`, `already-enrolled`, `full`, `not-found`, technical failure, unknown commit.
3. **Bound strong consistency:** must Enrollment + counter + outbox commit together?
4. **Confirm deployment/database topology:** single datasource, multiple datasources, or remote HTTP services?
5. **Define goal-oriented ports:** `placeOnce` all-or-nothing or Unit of Work with clear semantics.
6. **Extract domain policy:** check Offering status, deadline, and capacity via domain objects / pure functions.
7. **Keep application ORM-free:** inject ports, `Clock`, and ID sources; import no transaction managers.
8. **Move real transactions into adapters/decorators:** one connection, proper commit/rollback.
9. **Protect concurrency:** unique constraints, locks/conditional updates, version guards if needed.
10. **Specify rollback rules:** checked/unchecked exceptions, catch/swallow behavior, rollback-only, propagation.
11. **Shorten transactions:** remove email/API calls from lock-holding scopes.
12. **Write outbox where needed:** messages dispatch after commit via an idempotent relay.
13. **Design retries / unknown outcomes:** clear business keys and operation IDs.
14. **Build layered tests:** domain, use case, shared contract, DB integration, concurrency, and fault injection.
15. **Measure current vs. new behavior:** transaction boundaries, SQL, locks, deadlocks, rollback rates.
16. **Remove old write paths:** leave no other controller bypassing the same invariants.

You do not need a framework-style transaction abstraction for every small project. If a gateway already expresses atomicity with a clear implementation, adding an application `TransactionRunner` just to multiply interfaces can add needless complexity.

## 36. Exercises and Suggested Solutions

### Exercise 1 — Two Repositories in Two Commits

A use case calls `reserveSeat()` then `insertEnrollment()`, each with its own `@Transactional` using `REQUIRES_NEW`. Step two fails. Does it satisfy `created iff Enrollment + seat`?

**Hint:** No. Step one already committed independently. Use one shared transaction or change the workflow/postconditions.

### Exercise 2 — No Annotation, Yet Atomic

A gateway uses `db.withTransaction(...)`, updating the counter and inserting Enrollment in the callback; the Promise resolves only after commit. Can atomicity be achieved without `@Transactional`?

**Hint:** Yes, provided the implementation genuinely uses one DB transaction with constraints/locking and proper commit/rollback. Annotations are not mandatory.

### Exercise 3 — Two Requests Racing for the Last Seat

`Capacity=1`; two concurrent requests both `SELECT` seeing `reserved=0` and then run unguarded `UPDATE`s. Why can wrapping each method in a transaction still fail?

**Hint:** Per-request atomicity does not guarantee proper isolation/guards. Use row locks or conditional updates, and test with multiple connections.

### Exercise 4 — Catching an Exception and Returning `rejected`

A method inserted Enrollment, then `reserveSeat` threw a checked exception; code caught it and returned `rejected`. What must be verified?

**Hint:** The entire transaction must roll back; otherwise, an orphaned Enrollment commits. Choose explicit abort/rollback rules and never swallow errors.

### Exercise 5 — `@Transactional` Self-Invocation

A Spring bean calls `this.place()` from another method in the same class; `place()` has `@Transactional`. Is the proxy guaranteed to start a transaction?

**Hint:** Not in standard proxy mode. Move the boundary to a bean/decorator invoked through the proxy or use an appropriate transaction mechanism, and verify with real tests.

### Exercise 6 — `REQUIRES_NEW` for Outbox

The main transaction creates Enrollment, an outbox method with `REQUIRES_NEW` commits the event first, then the main transaction rolls back.

**Hint:** A false event committed independently. Write the outbox inside the same business transaction, and relay only after commit.

### Exercise 7 — Flush Then Email

Code calls `entityManager.flush()`, sends an email, and then commit fails. Does the email roll back?

**Hint:** No. Flush is not commit; use an outbox / post-transaction flow for notifications.

### Exercise 8 — Unknown Commit Outcome

The DB commits successfully, yet the driver drops the connection before ACK. The client retries.

**Hint:** Never assume failure. Look up by business key / idempotency ledger to return the original record without reserving another seat.

### Exercise 9 — Switching to a Queue Adapter

A new adapter only enqueues a message yet still returns `created`, whereas the API previously guaranteed the Enrollment had a seat and committed.

**Hint:** That is a contract change. If the queue is asynchronous, return `accepted-for-processing` and publish `pending`/`confirmed` states.

### Exercise 10 — Transaction Across Two Services

A Spring transaction in `EnrollmentService` makes a REST call to `SchedulingService` and writes to the local DB. Can local rollback undo the reservation in `SchedulingService`?

**Hint:** No. Redesign the consistency boundary or workflow/compensation; a local transaction does not control a remote DB.

### Exercise 11 — Fake Unit Tests Always Succeed

Tests for `PlaceEnrollment` with a fake port returning `created` are all green. The team claims "we can never oversell."

**Hint:** Fakes do not check DB isolation. Use two-connection integration tests and inspect committed state.

### Exercise 12 — Self-Contradictory Contract

The business demands "enrolled means a guaranteed seat immediately," yet the architecture only supports delayed reservations through a queue. How do you resolve this?

**Hint:** Either change topology/boundaries to support strong consistency, or renegotiate the contract with pending states. Never paper over the gap with an annotation.

## 37. Checklist Before Concluding "This Transaction Is Correct"

- **What does atomicity require?** Which dataset must commit/roll back together?
- **When returning success, what is promised?** Committed or merely enqueued/accepted?
- **Aggregate and transaction boundaries?** One root, multiple roots, or multiple services?
- **Do ports state clear semantics?** Created, duplicate, denied, conflict, and technical failure?
- **One real DB/transaction?** Do all write paths share the same connection/scope?
- **Are isolation and guards sufficient?** Locks, conditional updates, unique constraints, versions?
- **Are hot rows / deadlocks addressed?** Lock ordering and timeouts/retries defined?
- **Is Domain framework-independent?** No transaction managers/ORMs imported in domain?
- **Has SQL leaked into the use case?** Does the application/adapter boundary obey the Dependency Rule?
- **Are Spring proxies right?** No self-invocation, manual `new`, or `private` method traps?
- **Is propagation right?** No `REQUIRES_NEW` where joint rollback is required?
- **Are rollback rules right?** Checked exceptions, caught errors, and rollback-only handled?
- **Flush vs. commit clear?** Never return success or publish events before commit?
- **External side effects?** Emails, brokers, and HTTP APIs separated into workflows/outboxes?
- **Unknown commit outcomes?** Idempotent retries / operation-result recovery available?
- **Business uniqueness right?** Business key reflects re-enrollment, cancellation, and tenant rules?
- **Clock semantics?** Which time source evaluates deadlines and at what moment?
- **Distributed boundaries?** Any atomicity promises exceeding local transaction capabilities?
- **Domain/application tested?** Policies and actors protected independently of infrastructure?
- **Real DB tested?** Concurrent connections, rollbacks, commits, fault injection, side effects?
- **Adapter contract tests?** Can mechanisms swap while use cases observe identical postconditions?
- **Operational readiness?** Metrics for retries, deadlocks, transaction duration, and outbox backlog?

**A sound transaction decision is written as verifiable commitments, not merely the technology being used.**

## 38. Summary

**Atomicity decisions** answer: *which changes form one unified business outcome and must succeed or fail together?* **Framework transaction mechanisms** answer: *how can infrastructure uphold that commitment using DB transactions, locks, isolation, rollback, commit, and retries?*

In Clean Architecture:

1. Keep **invariants, postconditions, and outcome semantics** in domain/application.
2. Express all-or-nothing needs through **ports or Unit of Work contracts** free of SQL/ORM dependencies.
3. Implement real transactions in adapters/decorators wired at the composition root per the **Dependency Rule**.
4. Verify **concurrency, uniqueness, and rollback** with integration tests on real infrastructure.
5. Separate non-rollbackable side effects into **outboxes, workflows, and idempotency**.
6. When infrastructure cannot guarantee cross-service atomicity, **change the consistency boundary or publish an eventual-consistency contract**, never reporting `created` prematurely.

Frameworks are execution tools, **never the source of truth for business policy**. When these two responsibilities are separated, a system can change databases, ORMs, transaction managers, or deployment shapes while preserving the outcomes that matter most to users.
