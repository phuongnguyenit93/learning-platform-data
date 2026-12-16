# Choosing Repository Boundaries by Aggregate and Consistency Requirements

## 1. The Problem: Multiple Tables Do Not Equal Multiple Repositories

A learning platform opens class offerings (`CourseOffering`) with limited seats. Learners submit enrollments (`Enrollment`), administrators approve them, and the system may send notifications after an enrollment succeeds.

Suppose an offering has a capacity of 30. Two people compete for the last seat. If the application calls `save(enrollment)` on one repository and `decrementSeats(offering)` on another, the system can create an enrollment when no seats remain, or reserve a seat without an enrollment if one step fails. Putting both methods inside a `GenericRepository` does not solve atomicity either.

In **Clean Architecture**, repository boundaries must be chosen by **aggregates and what must be consistent after commit**, rather than defaulting to one repository per table. When an action must protect invariants across multiple aggregates, you need a **transaction boundary** or a **purpose-built gateway** that explicitly states the business guarantee.

This lesson belongs to the **Repositories and Gateways** chapter. In the Clean Architecture module, learners separate business policy from UI, databases, and frameworks according to the **Dependency Rule**, designing entities, use cases, ports, adapters, composition roots, and dependency tests.

After this lesson, learners will be able to:

1. Distinguish entity, aggregate, aggregate root, repository, gateway, and transaction.
2. Identify aggregate boundaries from invariants and lifecycles rather than from schemas.
3. Design narrow repository ports for an aggregate root.
4. Recognize cross-aggregate consistency boundaries and choose suitable transactions, Units of Work, or gateways.
5. Enforce unique constraints, version checks, concurrency, and rollbacks through adapters.
6. Know when an outbox, saga, or eventual-consistency workflow is required.
7. Separate write repositories from read projections without breaking domain policy.
8. Use contract/integration tests to prove guarantees rather than merely checking `implements`.

**Note:** enrollment, capacity, and status rules here are illustrative assumptions. Real designs must confirm policies with business owners.

## 2. Terminology and Responsibilities

| Concept | Question | Example |
| --- | --- | --- |
| **Entity** | What is the object's identity and lifecycle? | `Enrollment` with `PENDING`, `ACTIVE` |
| **Value Object** | Which values are valid and equal by content? | `StudentId`, `OfferingId`, `Capacity` |
| **Aggregate** | Which invariants must be protected as one consistent unit? | `CourseOffering` and seat reservation counter |
| **Aggregate root** | Which component permits mutating the aggregate? | `CourseOffering.reserveOne()` |
| **Repository** | How do we load/save an aggregate root through a database-independent contract? | `EnrollmentRepository` |
| **Gateway** | Which external capability does the use case need? | `SeatPlacementGateway`, `PaymentGateway` |
| **Unit of Work** | Which changes require a shared commit/rollback? | Coordinating Enrollment creation and seat reservation |
| **Adapter** | What is the concrete storage/remote mechanism? | PostgreSQL, in-memory, API |
| **Composition root** | Who wires implementations into ports? | `buildApplication()` |

A repository is typically **a specialized kind of outbound gateway dedicated to aggregate lifecycles**. Not every gateway is a repository: an `EmailGateway.send(...)` or `PaymentGateway.authorize(...)` does not necessarily load an aggregate root in the system's domain.

An aggregate can consist of just **one entity**, or a root plus multiple child entities/value objects. An aggregate does not mean one table: one root may be stored across several tables; one table may also contain data for multiple aggregates.

## 3. Dependency Rule: Place Interfaces on the Consumer Side

~~~mermaid
flowchart LR
    CTRL["Controller / CLI Adapter"] --> UC["ApproveEnrollment Use Case"]
    UC --> ENTITY["Enrollment Aggregate"]
    UC --> PORT["EnrollmentRepository Port"]
    PG["PostgresEnrollmentRepository"] -.->|"implements"| PORT
    PG --> DB[("PostgreSQL")]
    UC --> OUT["Application Result"]
    OUT --> PRES["Presenter"]
~~~

Source-code dependency direction must **point inward**:

- Application imports the `EnrollmentRepository` interface and domain entities.
- The persistence adapter imports that interface to implement it.
- Domain does not import Prisma, SQL drivers, APIs, or HTTP controllers.
- Composition root imports use case classes and adapters to wire dependencies.

Returning data from the database to the use case does not force the use case to depend on database classes. The adapter converts **rows/ORM models** into entities/value objects via domain factories and returns them through the port.

**Do not place repository interfaces in an infrastructure package if doing so forces application to import that infrastructure package.** Even with the name `IRepository`, the wrong import direction still violates the Dependency Rule.

## 4. Finding Boundaries Using Invariants

Before writing a repository, list the assertions that must hold true at the moment an operation is declared successful.

| Policy / invariant | Facts needed | Consistency scope |
| --- | --- | --- |
| Only `PENDING` Enrollment can be approved to `ACTIVE` | One Enrollment | One `Enrollment` aggregate |
| One student has only one Enrollment per offering per policy | Multiple Enrollments sharing business key | Unique constraint/coordination across records |
| Reservation counter does not exceed capacity | Offering and counter | `CourseOffering` aggregate |
| Creating an Enrollment must go with reserving a seat | Enrollment + Offering | Across two aggregates |
| No enrollments accepted after deadline | Offering and clock | Domain policy; must fix effective evaluation time |
| Email after write succeeds | Committed Enrollment, event | Can be eventually consistent |
| Dashboard shows enrolled count | Read projection | Can use eventual consistency if business allows |

Ask the question:

> If the process crashes immediately after reporting "enrolled", what must never be wrong and what can finish later?

If a discrepancy must never exist **after commit**, it is a **strong consistency requirement**. If information can update later without breaking policy, events/queues can synchronize it.

**Not every rule involving multiple objects has to live inside one giant aggregate.** You can keep two independent aggregates and execute an atomic command across them if they share the same infrastructure consistency boundary.

## 5. Choosing Aggregate Roots by Lifecycle and Behavior

In our example:

- `Enrollment` has its own ID, its own status, and approval/cancellation behaviors.
- `CourseOffering` has an ID, capacity, registration schedule, publication state, and reservation counter.

The two objects have different reasons to change. An `Enrollment` needs to be approved without loading all remaining enrollments; an `Offering` can have its capacity increased without modifying each `Enrollment`.

**Two independent aggregate roots** can be a reasonable starting point. However, when creating a new Enrollment, the invariant **an accepted Enrollment must have a reserved seat** demands a shared transaction/gateway mechanism.

### Beware of Overly Large Aggregates

If a `CourseOffering` holds tens of thousands of child `Enrollment` items and every approval must load/save the whole collection, it can cause:

- Version conflicts between independent changes.
- N+1 queries, large payloads, lock contention, and low throughput.
- Overly wide write paths, making it hard to see who owns state transitions.
- Readers having to understand an aggregate that encompasses everything.

Conversely, splitting into too many tiny aggregates without a coordinator can break atomicity. **Aggregate size must serve invariants and modifiability**, not entity or table counts.

## 6. Aggregate Boundary Differs from Transaction Boundary

A common DDD heuristic is **modifying one aggregate per transaction** to reduce contention. That is a useful starting point, **not a ban on every multi-aggregate transaction**.

| Action | Domain unit | Suitable completion boundary |
| --- | --- | --- |
| Approve an Enrollment | `Enrollment` | Repository and version check on one aggregate |
| Reserve seat and create Enrollment, same database | Offering + Enrollment | Transactional gateway or Unit of Work |
| Reserve seat in service A, create Enrollment in service B | Two services, different data boundaries | Workflow/saga/compensation or redesign |
| Send email when enrollment succeeds | Notification | Outbox and eventual processing |
| Fetch enrollment list for display | Read model | Query projection, no forced aggregate loading |

**Transactions are an execution mechanism; aggregates are a domain-modeling decision.** One transaction can write multiple tables of the same aggregate. A single transaction may also be needed for a postcondition spanning two aggregates if the database and contention level permit.

If two services only expose separate REST endpoints, an SQL transaction in service A does not guarantee atomicity in service B. In that case, **change the state model or consistency boundary**, rather than calling two APIs sequentially and claiming they "committed together".

## 7. Anti-Pattern: One Repository per Table and Manual Stitching

An easy trap to fall into:

~~~text
CourseTableRepository
OfferingTableRepository
EnrollmentTableRepository
SeatCounterTableRepository
StatusHistoryTableRepository
~~~

And code:

~~~typescript
// Anti-pattern: two writes can commit independently.
await enrollmentRows.insert(data);
await seatCounterRows.increment(offeringId);
return { kind: "created" };
~~~

If the last step fails, an Enrollment may exist without a reserved seat. Reversing the order is unsafe too: incrementing the counter and failing on insert leaves an orphaned reserved seat.

The fix is not merely moving both methods into a `MegaRepository` class. You must **define postconditions and commit boundaries**; individual aggregate repositories or a specialized gateway must have matching contracts.

## 8. Domain Entity: Guarding State Transitions Before Saving

A minimal `Enrollment` model only has `PENDING` and `ACTIVE`. To make concurrent write behavior easy to verify, the entity is designed as immutable: approving returns a new instance.

~~~typescript
// domain/enrollment.ts
export type EnrollmentSnapshot = Readonly<{
  id: string;
  studentId: string;
  offeringId: string;
  status: "PENDING" | "ACTIVE";
  createdAtMs: number;
  approvedAtMs: number | null;
}>;

export class EnrollmentRuleError extends Error {
  constructor(public readonly code: string) {
    super(code);
    this.name = "EnrollmentRuleError";
  }
}

function record(value: unknown):
  value is Record<string, unknown> {
  return typeof value === "object" &&
    value !== null && !Array.isArray(value);
}

function validTime(value: unknown): value is number {
  return typeof value === "number" &&
    Number.isSafeInteger(value) &&
    value >= 0 &&
    value <= 8_640_000_000_000_000;
}

function validId(value: unknown, prefix: string): value is string {
  if (typeof value !== "string" || !value.startsWith(prefix)) {
    return false;
  }
  const suffix = value.slice(prefix.length);
  return suffix.length <= 48 &&
    /^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(suffix);
}

export class Enrollment {
  private constructor(
    private readonly snapshot: EnrollmentSnapshot
  ) {
    Object.freeze(this.snapshot);
    Object.freeze(this);
  }

  static create(input: {
    id: string;
    studentId: string;
    offeringId: string;
    createdAtMs: number;
  }): Enrollment {
    return Enrollment.restore({
      ...input,
      status: "PENDING",
      approvedAtMs: null
    });
  }

  static restore(raw: unknown): Enrollment {
    if (!record(raw)) {
      throw new EnrollmentRuleError("INVALID_SNAPSHOT");
    }

    if (
      !validId(raw.id, "enr-") ||
      !validId(raw.studentId, "student-") ||
      !validId(raw.offeringId, "offering-")
    ) {
      throw new EnrollmentRuleError("INVALID_IDENTIFIER");
    }

    if (!validTime(raw.createdAtMs)) {
      throw new EnrollmentRuleError("INVALID_CREATED_AT");
    }

    if (raw.status === "PENDING") {
      if (raw.approvedAtMs !== null) {
        throw new EnrollmentRuleError("INVALID_PENDING_STATE");
      }

      return new Enrollment({
        id: raw.id,
        studentId: raw.studentId,
        offeringId: raw.offeringId,
        status: "PENDING",
        createdAtMs: raw.createdAtMs,
        approvedAtMs: null
      });
    }

    if (raw.status === "ACTIVE") {
      if (
        !validTime(raw.approvedAtMs) ||
        raw.approvedAtMs < raw.createdAtMs
      ) {
        throw new EnrollmentRuleError("INVALID_ACTIVE_STATE");
      }

      return new Enrollment({
        id: raw.id,
        studentId: raw.studentId,
        offeringId: raw.offeringId,
        status: "ACTIVE",
        createdAtMs: raw.createdAtMs,
        approvedAtMs: raw.approvedAtMs
      });
    }

    throw new EnrollmentRuleError("UNKNOWN_STATUS");
  }

  get id(): string { return this.snapshot.id; }
  get studentId(): string { return this.snapshot.studentId; }
  get offeringId(): string { return this.snapshot.offeringId; }
  get status(): "PENDING" | "ACTIVE" {
    return this.snapshot.status;
  }

  approveAt(nowMs: number): Enrollment {
    if (this.snapshot.status !== "PENDING") {
      throw new EnrollmentRuleError("APPROVAL_NOT_ALLOWED");
    }

    return Enrollment.restore({
      ...this.snapshot,
      status: "ACTIVE",
      approvedAtMs: nowMs
    });
  }

  toSnapshot(): EnrollmentSnapshot {
    return { ...this.snapshot };
  }
}
~~~

Why do factory/`restore` methods matter?

- `ACTIVE` must not lack `approvedAtMs` or have a timestamp before creation time.
- No public setters for status.
- `approveAt()` enforces invariants and returns a new entity, without silently mutating the object inside a repository.
- `restore(raw: unknown)` validates database data at runtime; `as Enrollment` is only a type cast.
- `toSnapshot()` is pure data, not an ORM record.

In the example, `version` is not inside the entity because it serves as **technical metadata to guard writes**. If version is part of a domain policy, a different model may be needed, but do not cram it into the domain solely because the ORM has a version column.

## 9. Repository Contract Around an Aggregate Root

~~~typescript
// application/ports/enrollment-repository.ts
import type { Enrollment } from "../../domain/enrollment";

export type LoadedEnrollment = Readonly<{
  entity: Enrollment;
  version: number;
}>;

export type SaveEnrollmentOutcome =
  | { kind: "saved"; loaded: LoadedEnrollment }
  | { kind: "conflict" };

export interface EnrollmentRepository {
  load(id: string): Promise<LoadedEnrollment | null>;

  saveIfVersionMatches(input: {
    updated: Enrollment;
    expectedVersion: number;
  }): Promise<SaveEnrollmentOutcome>;
}
~~~

**Contract:** `load` returns an invariant-verified aggregate and version metadata; `null` strictly means the ID does not exist. `saveIfVersionMatches` must check the version **atomically**; if it does not match, no state is modified. When persisting succeeds, it returns the committed aggregate with the new version.

Here `conflict` also covers rows disappearing after being loaded, by port convention. If the application needs to distinguish `not-found-after-load` from `stale-version`, the outcome can be **explicitly** extended, provided adapters support proper semantics under races.

**Do not** return a `boolean` covering non-existence, conflict, DB timeout, and data corruption. Those scenarios have different meanings and recovery paths.

Nor does the repository need `deleteAll`, `findAll`, `executeRawSql`, or `transaction` just because an ORM library provides those methods. **A port reflects inner needs**, not a replica of a library's API.

## 10. Approval Use Case: Orchestrating Without Calling SQL

~~~typescript
// application/use-cases/approve-enrollment.ts
import { EnrollmentRuleError } from "../../domain/enrollment";
import type {
  EnrollmentRepository
} from "../ports/enrollment-repository";

export interface ApproverAccess {
  canApprove(actorId: string, offeringId: string): Promise<boolean>;
}

export interface Clock {
  nowMs(): number;
}

export type ApproveEnrollmentResult =
  | { kind: "approved"; enrollmentId: string; version: number }
  | { kind: "not-found" }
  | { kind: "not-authorized" }
  | { kind: "invalid-transition" }
  | { kind: "conflict" };

export class ApproveEnrollment {
  constructor(
    private readonly enrollments: EnrollmentRepository,
    private readonly access: ApproverAccess,
    private readonly clock: Clock
  ) {}

  async execute(input: {
    actorId: string;
    enrollmentId: string;
  }): Promise<ApproveEnrollmentResult> {
    if (!input.actorId.trim() || !input.enrollmentId.trim()) {
      throw new Error("INVALID_COMMAND");
    }

    const loaded = await this.enrollments.load(input.enrollmentId);
    if (!loaded) return { kind: "not-found" };

    const allowed = await this.access.canApprove(
      input.actorId,
      loaded.entity.offeringId
    );
    if (!allowed) return { kind: "not-authorized" };

    let approved;
    try {
      approved = loaded.entity.approveAt(this.clock.nowMs());
    } catch (error) {
      if (
        error instanceof EnrollmentRuleError &&
        error.code === "APPROVAL_NOT_ALLOWED"
      ) {
        return { kind: "invalid-transition" };
      }
      throw error;
    }

    const saved = await this.enrollments.saveIfVersionMatches({
      updated: approved,
      expectedVersion: loaded.version
    });

    if (saved.kind === "conflict") {
      return { kind: "conflict" };
    }

    return {
      kind: "approved",
      enrollmentId: saved.loaded.entity.id,
      version: saved.loaded.version
    };
  }
}
~~~

Application checks permissions via `ApproverAccess`, invokes the domain transition, and saves with optimistic concurrency. A REST controller can map `conflict` to HTTP 409; a CLI can print a message; the repository knows nothing of HTTP.

If a channel must not disclose whether an ID exists, the use case/presenter needs an explicit convention on returning `not-found` versus `not-authorized`. The repository itself does not decide data-disclosure policies.

## 11. PostgreSQL Repository Implementation Must Preserve Semantics

### 11.1. Schema Is Only One Layer of Defense

~~~sql
CREATE TABLE enrollments (
  enrollment_id TEXT PRIMARY KEY,
  student_id TEXT NOT NULL,
  offering_id TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('PENDING', 'ACTIVE')),
  created_at_ms BIGINT NOT NULL CHECK (created_at_ms >= 0),
  approved_at_ms BIGINT NULL,
  version BIGINT NOT NULL DEFAULT 1 CHECK (version >= 1),

  CONSTRAINT uq_student_offering UNIQUE (student_id, offering_id),
  CONSTRAINT ck_status_time CHECK (
    (status = 'PENDING' AND approved_at_ms IS NULL)
    OR
    (status = 'ACTIVE'
     AND approved_at_ms IS NOT NULL
     AND approved_at_ms >= created_at_ms)
  )
);
~~~

This unique constraint is only right **if the product forbids re-enrolling in the same offering after cancellation**. If there are repeated attempts/terms, the business key may need `attemptId` or `offeringId` with different semantics. Never choose a constraint merely because the table currently has two foreign keys.

### 11.2. Mapper: Row -> Aggregate

~~~typescript
// adapters/postgres/enrollment-mapper.ts
import { Enrollment } from "../../domain/enrollment";
import type {
  LoadedEnrollment
} from "../../application/ports/enrollment-repository";

export type EnrollmentRow = Readonly<{
  enrollment_id: unknown;
  student_id: unknown;
  offering_id: unknown;
  status: unknown;
  created_at_ms: unknown;
  approved_at_ms: unknown;
  version: unknown;
}>;

function safeDbInteger(raw: unknown): number {
  const converted =
    typeof raw === "string" && /^[0-9]+$/.test(raw)
      ? Number(raw)
      : raw;

  if (
    typeof converted !== "number" ||
    !Number.isSafeInteger(converted) ||
    converted < 0
  ) {
    throw new Error("INVALID_DB_INTEGER");
  }

  return converted;
}

export function rowToLoaded(row: EnrollmentRow): LoadedEnrollment {
  return {
    entity: Enrollment.restore({
      id: row.enrollment_id,
      studentId: row.student_id,
      offeringId: row.offering_id,
      status: row.status,
      createdAtMs: safeDbInteger(row.created_at_ms),
      approvedAtMs: row.approved_at_ms === null
        ? null
        : safeDbInteger(row.approved_at_ms)
    }),
    version: safeDbInteger(row.version)
  };
}
~~~

PostgreSQL drivers can return `BIGINT` as a string to avoid losing precision on JavaScript numbers. The adapter normalizes it, but **must never silently replace corrupted data with a valid default**. The domain constructor/`restore` is responsible for blocking nonsensical states.

### 11.3. Conditional Update Protecting Version and Status

~~~sql
UPDATE enrollments
SET
  status = 'ACTIVE',
  approved_at_ms = $3::bigint,
  version = version + 1
WHERE enrollment_id = $1
  AND version = $2::bigint
  AND status = 'PENDING'
  AND approved_at_ms IS NULL
  AND $3::bigint >= created_at_ms
RETURNING
  enrollment_id, student_id, offering_id, status,
  created_at_ms, approved_at_ms, version;
~~~

The adapter passes the ID, the version that was read, and the timestamp from the entity produced by `approveAt`. `UPDATE ... WHERE version = expected` performs the check and write **atomically on the row**. If no row is returned, the adapter returns `conflict` per contract; never alter the version to bypass the concurrency guard.

This SQL snippet only illustrates **the `PENDING -> ACTIVE` approval branch**. If the repository can save multiple kinds of transitions, the adapter needs suitable implementations or a separate specialized port; never pretend an approval SQL statement is a general `save` for every state.

### 11.4. Do Not Collapse Infrastructure Errors into Business Results

A driver timeout after commit leaves the adapter **uncertain whether the transaction succeeded**. Never arbitrarily return `saved`, `conflict`, or `not-found`. Technical errors must be classified and paired with verification/idempotency mechanisms per contract, without letting SQL error codes leak into the domain.

### 11.5. Illustrating Optimistic Concurrency

~~~text
T1: A loads Enrollment PENDING version=4.
T2: B loads Enrollment PENDING version=4.
T3: A applies approveAt(), UPDATE version=4 -> saved version=5.
T4: B applies approveAt(), UPDATE version=4 -> 0 rows, conflict.
~~~

On retry, you must **reload the aggregate and re-check domain rules**, not merely replace `expectedVersion = 5`. The new state may already be `ACTIVE`, in which case approving again is no longer valid.

Under high contention or interdependent multi-row updates, `SELECT ... FOR UPDATE` may suit better than optimistic locking. However, long-held locks increase wait/deadlock risks; never hold locks across remote API calls. This is an **adapter decision based on consistency requirements**, without changing the use case's meaning.

## 12. Cross-Aggregate Invariant: Reserving a Seat and Creating an Enrollment

New requirement:

> An enrollment is confirmed successfully only when a seat has been reserved; reserved seats must not exceed capacity; no orphaned seat reservations when creating the Enrollment fails.

If `CourseOffering` and `Enrollment` are two aggregates, this operation crosses **two lifecycle boundaries** yet requires **one overall postcondition**.

~~~typescript
// WRONG if each method commits in its own independent transaction.
await offeringRepository.reserveOne(offeringId);
await enrollmentRepository.insert(enrollment);
return { kind: "created" };
~~~

If `reserveOne` commits and `insert` fails, the reserved seat count increments with no enrollment. Reversing the order to insert first also fails: an enrollment can be created only for `reserveOne` to discover there are no seats left.

The flaw is **not** having two repositories. The flaw is a use case declaring `created` without a mechanism protecting the postcondition across both aggregates.

### Consistency Boundary Decision Flow

~~~mermaid
flowchart TD
    REQ["Command: create Enrollment + reserve seat"] --> ATOMIC{"Must both changes<br/>commit together?"}
    ATOMIC -->|"No"| ASYNC["Separate states / workflow<br/>eventual consistency"]
    ATOMIC -->|"Yes"| SAME{"Same database<br/>with suitable transaction?"}
    SAME -->|"Yes"| TX["Transactional gateway / Unit of Work"]
    SAME -->|"No"| SAGA["Redesign consistency boundary<br/>or saga, reservation, compensation"]
    TX --> RULES["Unique constraint + seat guard<br/>+ atomic commit"]
~~~

Do not treat a saga as an atomic distributed transaction. A saga allows intermediate states to exist and requires defining compensation, retries, and progress monitoring.

## 13. `CourseOffering` Aggregate Guards Capacity

A `CourseOffering` aggregate can own `capacity`, `reserved`, publication state, and registration deadline. To avoid creating invalid states, all facts pass through a factory.

~~~typescript
// domain/course-offering.ts
export type OfferingSnapshot = Readonly<{
  id: string;
  status: "DRAFT" | "PUBLISHED" | "ARCHIVED";
  capacity: number;
  reserved: number;
  registrationClosesAtMs: number;
}>;

export type ReservationDecision =
  | { kind: "allowed" }
  | {
      kind: "denied";
      reason:
        | "NOT_PUBLISHED"
        | "DEADLINE_PASSED"
        | "FULL";
    };

export class OfferingRuleError extends Error {
  constructor(public readonly code: string) {
    super(code);
    this.name = "OfferingRuleError";
  }
}

export class CourseOffering {
  private constructor(
    private readonly snapshot: OfferingSnapshot
  ) {
    Object.freeze(this.snapshot);
    Object.freeze(this);
  }

  static restore(raw: OfferingSnapshot): CourseOffering {
    if (!/^offering-[a-z0-9-]{1,40}$/.test(raw.id)) {
      throw new OfferingRuleError("INVALID_OFFERING_ID");
    }
    if (!["DRAFT", "PUBLISHED", "ARCHIVED"]
          .includes(raw.status)) {
      throw new OfferingRuleError("INVALID_OFFERING_STATUS");
    }
    if (
      !Number.isSafeInteger(raw.capacity) ||
      raw.capacity < 0 ||
      !Number.isSafeInteger(raw.reserved) ||
      raw.reserved < 0 ||
      raw.reserved > raw.capacity
    ) {
      throw new OfferingRuleError("INVALID_CAPACITY");
    }
    if (
      !Number.isSafeInteger(raw.registrationClosesAtMs) ||
      raw.registrationClosesAtMs < 0
    ) {
      throw new OfferingRuleError("INVALID_DEADLINE");
    }
    return new CourseOffering({ ...raw });
  }

  get id(): string { return this.snapshot.id; }

  assessReservationAt(nowMs: number): ReservationDecision {
    if (!Number.isSafeInteger(nowMs) || nowMs < 0) {
      throw new OfferingRuleError("INVALID_TIME");
    }
    if (this.snapshot.status !== "PUBLISHED") {
      return { kind: "denied", reason: "NOT_PUBLISHED" };
    }
    if (nowMs > this.snapshot.registrationClosesAtMs) {
      return { kind: "denied", reason: "DEADLINE_PASSED" };
    }
    if (this.snapshot.reserved >= this.snapshot.capacity) {
      return { kind: "denied", reason: "FULL" };
    }
    return { kind: "allowed" };
  }

  reserveAt(nowMs: number): CourseOffering {
    const decision = this.assessReservationAt(nowMs);
    if (decision.kind !== "allowed") {
      throw new OfferingRuleError(decision.reason);
    }
    return CourseOffering.restore({
      ...this.snapshot,
      reserved: this.snapshot.reserved + 1
    });
  }

  toSnapshot(): OfferingSnapshot {
    return { ...this.snapshot };
  }
}
~~~

This is an example of **a root protecting an internal invariant** `0 <= reserved <= capacity`. Every increment of `reserved` goes through `reserveAt`; HTTP or a mapper must never arbitrarily assign `reserved = 31`.

**Important limitation:** `CourseOffering.restore(raw: OfferingSnapshot)` uses a static TypeScript type and runtime checks on key properties, yet the adapter must parse `unknown` before passing it in. A fake object missing fields can slip through if cast with `as OfferingSnapshot`. In production, accept `unknown` and verify shape like `Enrollment.restore`, or use a schema decoder in the adapter alongside the domain invariant factory.

### Should the Counter Be Domain State?

The counter can be managed as a field on the `Offering` root. In high-capacity systems, it may be guarded with a **conditional SQL update** without loading the entire Enrollment history. That optimization is acceptable if it preserves the exact same invariant and consistency guarantees.

If capacity depends on seat classes, priorities, organizational quotas, or waitlists, rebuild the aggregate model and policy rather than tacking a few `if` statements onto the persistence adapter.

## 14. Purpose-Built Port for Cross-Aggregate Commands

A use case requesting **reserve a seat and create an Enrollment as a single outcome** can use a purpose-built gateway.

~~~typescript
// application/ports/enrollment-placement.ts
export type PlaceEnrollmentInput = Readonly<{
  enrollmentId: string;      // New ID if created; ignored if already present.
  studentId: string;
  offeringId: string;
  expectedOfferingVersion: number;
  evaluatedAtMs: number;
}>;

export type PlaceEnrollmentOutcome =
  | { kind: "created"; enrollmentId: string }
  | { kind: "already-enrolled"; enrollmentId: string }
  | { kind: "offering-not-found" }
  | { kind: "offering-unavailable"; reason: string }
  | { kind: "offering-full" }
  | { kind: "offering-changed" };

export interface EnrollmentPlacementGateway {
  findExisting(
    studentId: string,
    offeringId: string
  ): Promise<{ enrollmentId: string } | null>;

  /**
   * created: insert Enrollment + increment reserved in one commit.
   * already-enrolled: no extra seat reserved, returns original record.
   * denial outcomes: no storage modifications.
   * infrastructure errors: never converted into fake business outcomes.
   */
  placeOnce(input: PlaceEnrollmentInput):
    Promise<PlaceEnrollmentOutcome>;
}
~~~

This port **does not force application to import SQL transactions or an ORM**. The adapter can coordinate two repository implementations inside a transaction or run specialized SQL, while bearing responsibility for guaranteeing `placeOnce`.

**Why not name it `EnrollmentRepository.save()`?** Because this action carries postconditions on both `Offering` and `Enrollment`. A specific name like `placeOnce` makes the atomic contract and reason for the gateway's existence obvious to readers.

### Choice Boundaries

- **Repository** fits when a use case needs to load/save one aggregate root with that aggregate's invariants.
- **Purpose-built gateway** fits when a use case needs a specialized external/cross-resource guarantee, especially when one operation coordinates multiple resources.
- **Unit of Work** fits when application needs to coordinate multiple repositories itself in one transaction and transaction scope is genuinely supported by the infrastructure.

These are not three mandatory "architectural tiers"; pick the smallest abstraction that accurately expresses the business commitment.

## 15. Atomic Reservation Adapter in the Same PostgreSQL Database

A sound strategy when `Offering` and `Enrollment` live in the same PostgreSQL database is **locking the `Offering` row, checking, and writing within one transaction**. The SQL below is logical pseudocode combining the operations; it is not a verbatim executable script.

~~~text
BEGIN TRANSACTION

1. SELECT offering_id, status, capacity, reserved,
          registration_closes_at_ms, version
   FROM course_offerings
   WHERE offering_id = :offeringId
   FOR UPDATE;
   If missing: ROLLBACK -> offering-not-found.

2. SELECT enrollment_id
   FROM enrollments
   WHERE student_id = :studentId
     AND offering_id = :offeringId;
   If found: COMMIT -> already-enrolled (do not increment seat).

3. Construct CourseOffering from locked row,
   call domain assessReservationAt(evaluatedAtMs).
   If closed: ROLLBACK -> offering-unavailable.
   If full: ROLLBACK -> offering-full.

4. Compare locked Offering version with expectedOfferingVersion.
   If different: ROLLBACK -> offering-changed.

5. INSERT INTO enrollments (..., status='PENDING', ...).
   UNIQUE(student_id, offering_id) still protects against duplicates
   when another flow does not follow the same lock order.

6. UPDATE course_offerings
   SET reserved = reserved + 1,
       version = version + 1
   WHERE offering_id = :offeringId
     AND reserved < capacity;
   Ensure exactly one row updated, otherwise ROLLBACK.

7. INSERT INTO outbox (...) if the system needs reliable event publishing.

COMMIT
RETURN created + enrollment_id
~~~

For all new callers following the order of locking `Offering` before checking/accessing `Enrollment`, transactions on **one Offering** are serialized. Constraints guard the data if another insert path exists; the adapter must classify errors accurately and never reserve an extra seat when a record already exists.

**Merely having `BEGIN/COMMIT` is not enough.** Isolation levels, lock ordering, constraints, timeouts, and error translation must all be designed. When deadlocks/serialization failures occur, some transactions may need to retry the entire transaction with the same idempotency semantics, not just retry the last statement.

### What If Both Full and Version Changed?

In the pseudocode above, we evaluate status/seats before version. That is a **result priority choice**, which must be published in the contract. If the product requires any stale snapshot to return `offering-changed` before classifying `full`, reverse the check order.

This ordering affects UX/retries; never let an in-memory adapter and PostgreSQL adapter silently return different outcomes.

### Note on Commit-Time Clock

`evaluatedAtMs` is the time the use case evaluated. If policy requires "the seat must be reserved **before the deadline as of commit time**", the adapter needs an extra check using a trusted write-time clock. Never assume a check made seconds before commit represents the same instant. One solution passes a system-generated and verified **`acceptedAt`**; another fixes time from the DB inside the transaction. The contract must pick one.

## 16. `PlaceEnrollment` Use Case: Orchestrating and Honoring the Contract

One application design lets the use case read the `Offering` via a port for early evaluation, then ask the gateway for final execution. The gateway **still re-checks inside the transaction** to prevent stale data.

~~~typescript
// application/use-cases/place-enrollment.ts
import { CourseOffering } from "../../domain/course-offering";
import type {
  EnrollmentPlacementGateway,
  PlaceEnrollmentOutcome
} from "../ports/enrollment-placement";

export interface OfferingReader {
  load(id: string): Promise<{
    offering: CourseOffering;
    version: number;
  } | null>;
}

export interface IdSource {
  nextEnrollmentId(): string;
}

export interface ReservationClock {
  nowMs(): number;
}

export type PlaceEnrollmentResult =
  | PlaceEnrollmentOutcome
  | { kind: "not-authorized" };

export class PlaceEnrollment {
  constructor(
    private readonly offerings: OfferingReader,
    private readonly placements: EnrollmentPlacementGateway,
    private readonly ids: IdSource,
    private readonly clock: ReservationClock
  ) {}

  async execute(input: {
    actorStudentId: string;
    studentId: string;
    offeringId: string;
  }): Promise<PlaceEnrollmentResult> {
    if (
      !/^student-[a-z0-9-]{1,40}$/.test(input.actorStudentId) ||
      !/^student-[a-z0-9-]{1,40}$/.test(input.studentId) ||
      !/^offering-[a-z0-9-]{1,40}$/.test(input.offeringId)
    ) {
      throw new Error("INVALID_COMMAND");
    }

    if (input.actorStudentId !== input.studentId) {
      return { kind: "not-authorized" };
    }

    // Handle post-commit retry before evaluating creation preconditions.
    const existing = await this.placements.findExisting(
      input.studentId, input.offeringId
    );
    if (existing) {
      return {
        kind: "already-enrolled",
        enrollmentId: existing.enrollmentId
      };
    }

    const loaded = await this.offerings.load(input.offeringId);
    if (!loaded) return { kind: "offering-not-found" };

    const evaluatedAtMs = this.clock.nowMs();
    const policy = loaded.offering.assessReservationAt(evaluatedAtMs);

    if (policy.kind === "denied") {
      if (policy.reason === "FULL") {
        return { kind: "offering-full" };
      }
      return {
        kind: "offering-unavailable",
        reason: policy.reason
      };
    }

    return this.placements.placeOnce({
      enrollmentId: this.ids.nextEnrollmentId(),
      studentId: input.studentId,
      offeringId: input.offeringId,
      expectedOfferingVersion: loaded.version,
      evaluatedAtMs
    });
  }
}
~~~

The code illustrates an application flow. To avoid duplicating ID validation logic across many use cases, real systems should use `StudentId`/`OfferingId` value objects constructed via factories. `IdSource` must generate IDs satisfying entity invariants.

**Important:** two requests can both see `findExisting = null`. The `placeOnce` gateway must check for duplicates **inside the transaction**; the pre-transaction check is only a read-path optimization or retry-semantics improvement, not the final anti-duplication guard.

Under high latency/contention, the "pre-read + check inside transaction" pattern can add extra round-trips and conflicts. You can let the gateway perform the full atomic write flow while still reusing the domain policy in one single place. **The contract is what is mandatory; the number of read passes can be tuned to infrastructure.**

## 17. Unit of Work: Alternative to a Transactional Gateway

Another approach provides an **application-side transaction boundary** so the use case coordinates multiple repositories attached to the same transaction.

~~~typescript
// application/ports/enrollment-unit-of-work.ts
import type { CourseOffering } from "../../domain/course-offering";
import type { Enrollment } from "../../domain/enrollment";

export interface TransactionalOfferingRepository {
  loadForUpdate(id: string): Promise<{
    offering: CourseOffering;
    version: number;
  } | null>;

  save(offering: CourseOffering, expectedVersion: number):
    Promise<void>;
}

export interface TransactionalEnrollmentRepository {
  findByBusinessKey(studentId: string, offeringId: string):
    Promise<Enrollment | null>;

  insert(enrollment: Enrollment): Promise<void>;
}

export interface EnrollmentTx {
  offerings: TransactionalOfferingRepository;
  enrollments: TransactionalEnrollmentRepository;
}

export interface EnrollmentUnitOfWork {
  run<T>(work: (tx: EnrollmentTx) => Promise<T>): Promise<T>;
}
~~~

The use case can call `uow.run(async tx => { ... })` to lock the Offering, run domain checks, insert Enrollment, save Offering, and commit. **The Unit of Work implementation** must ensure all repositories inside the callback share **the same database transaction**, roll back when the callback throws, and never allow the connection to escape the transaction's lifetime.

### When Is It Appropriate?

- The application needs to coordinate multiple aggregates within the same DB under real transactions.
- Multiple workflows share the same transaction semantics and the team has clear conventions.
- You want application to own the sequence of changes without knowing the concrete ORM/driver.

### Risks

- Callbacks can be abused to call remote HTTP APIs while holding DB locks.
- The port easily degenerates into a generic transaction script forcing application to know too much about SQL rows/locking.
- In multi-database/multi-service systems, a `run` interface does not magically supply distributed transactions.
- Callers must know how to classify errors, when to roll back, and when to return business rejections.

**No option wins unconditionally:** for one specialized invariant "reserve seat + create enrollment", a `placeOnce` gateway usually states the contract more tightly. For many transactional workflows in one database, Unit of Work can reduce mechanism duplication.

## 18. When Two Aggregates Live in Different Services

Suppose `CourseOffering` is managed by `SchedulingService` and `Enrollment` by `EnrollmentService`. Both services have separate databases. Code like:

~~~typescript
await schedulingApi.reserveSeat(offeringId);
await enrollmentDb.insert(enrollment);
~~~

does **not** have a global atomic transaction just because both calls return Promises. If inserting the Enrollment fails after reserving, the system enters a temporarily inconsistent state.

### Stateful Workflow Model

~~~mermaid
stateDiagram-v2
    [*] --> PENDING_RESERVATION: Request received
    PENDING_RESERVATION --> CONFIRMED: Seat reserved + all facts recorded
    PENDING_RESERVATION --> REJECTED: Full / invalid
    PENDING_RESERVATION --> RETRYING: Timeout or unknown outcome
    RETRYING --> PENDING_RESERVATION: Verify and retry
    CONFIRMED --> [*]
    REJECTED --> [*]
~~~

Instead of returning "enrolled" right after service A accepts the command, you can return **accepted-for-processing** or **pending reservation**, letting the learner track progress.

A **saga/process manager** can:

1. Record the request with an operation ID.
2. Request seat reservation at `SchedulingService`.
3. Once reservation is confirmed, create the Enrollment and record success.
4. If a later step fails, perform conditional compensation or continue retrying.
5. Emit terminal state and handle duplicate-delivered messages.

### Compensation Is Not an Instant Rollback

If releasing a compensating seat after a failure, the compensation itself can also fail and require retries. Furthermore, certain side effects like sent emails or settled payments cannot be "undone" by deleting a row. You must design business consequences, intermediate states, and monitoring.

If the business **cannot tolerate** any period of inconsistency, you may need to change deployment boundaries so components reside in one shared transactional system, rather than trying to build a saga and claiming strong consistency.

## 19. Outbox and Post-Commit Events

Once an Enrollment is created and a seat reserved, the system may emit `EnrollmentPlaced` to update dashboards or send emails.

**Do not** write to the database and then publish a message without a recovery mechanism. If the process crashes between the two steps, the business record exists without the event ever being published.

~~~mermaid
sequenceDiagram
    participant UC as PlaceEnrollment
    participant DB as Database Transaction
    participant Relay as Outbox Relay
    participant Broker as Message Broker
    participant Consumer as Notification Consumer

    UC->>DB: placeOnce
    DB->>DB: Lock + reserve + insert Enrollment + outbox
    DB-->>UC: Commit, created
    Relay->>DB: Read unpublished outbox
    Relay->>Broker: Publish EnrollmentPlaced
    Broker-->>Consumer: Possible duplicate delivery
    Consumer->>Consumer: Dedupe by eventId
    Consumer->>Consumer: Send notification
~~~

- Events are written inside **the same transaction** as business state when reliability is required.
- The Relay may republish if broker ACKs are lost.
- Consumers must be idempotent by event ID or an equivalent mechanism.
- The `created` result means state committed; it does not imply the email has already been sent.

**Outbox does not provide system-wide exactly-once delivery.** It closes the gap of losing events between database commit and publish; duplicate handling at consumers is still required.

## 20. Uniqueness, Idempotency, and Concurrency Are Three Distinct Commitments

| Concept | Typical key | Problem solved |
| --- | --- | --- |
| **Business uniqueness** | `studentId + offeringId` | Prevents creating two invalid Enrollments |
| **Request idempotency** | `operationId`, actor, payload fingerprint | Retrying the same command does not cause duplicate side effects |
| **Optimistic concurrency** | `aggregateId + version` | Detects updates based on stale snapshots |
| **Outbox event dedupe** | `eventId` | Prevents processing the same event multiple times |
| **Seat capacity guard** | Offering row/counter + transaction | Prevents exceeding capacity under seat contention |

If the product allows re-enrollment after cancellation, business uniqueness must reflect **the active enrollment attempt/session**, not permanently lock the student/offering pair.

A unique index on `Enrollment` **does not protect** the capacity counter; a `reserved < capacity` check does not prevent duplicate Enrollments; a version check on `Offering` **does not guarantee** idempotent emails. Each tool protects different invariants.

### Request Timeout After Commit

~~~text
T1: placeOnce committed Enrollment + seat.
T2: Network disconnected before app received result.
T3: Caller retries the same command.
T4: Gateway detects business key already exists.
T5: Returns already-enrolled with original ID, does not increment reserved.
~~~

If callers need to know **the original outcome of a specific operation**, including rejected operations, an operation-ID result ledger is needed. Business keys only detect whether an object was already created; they do not store the entire command outcome history.

## 21. Isolation Levels, Locks, and Throughput

There is no single isolation level "right for every repository". Identify which anomalies would violate your invariants:

| Technique | What it helps with | What it cannot solve alone |
| --- | --- | --- |
| Unique constraint | Prevents duplicate business keys | Capacity / approval permissions |
| Conditional update | Row-level version/seat guard | Cross-service atomicity |
| `SELECT ... FOR UPDATE` | Serializes operations on locked rows | APIs outside DB; locking multiple rows without ordering |
| Serializable isolation | Detects non-serializable execution schedules | Does not eliminate transaction retry needs |
| Optimistic version | Detects lost updates on an aggregate | Side effects already sent outside |
| Transactional outbox | Prevents losing intent to emit post-commit events | Duplicate message processing by consumers |
| Saga/compensation | Coordinates multi-system workflows | Immediate strong atomicity |

An `Offering` row locked on every enrollment can become a **hot row**. That is a trade-off between correctness and throughput. You can consider sharding quotas/seat buckets or alternative reservation techniques, but changing representation must preserve all postconditions.

### Reducing Transaction Hold Time

- Do not send emails or call HTTP payment providers while holding locks unless using a specialized model with accepted risks.
- Reading and validating facts can happen beforehand, but **essential conditions must be re-protected inside the transaction**.
- Standardize lock acquisition ordering across workflows to reduce deadlocks.
- Establish retry policies for serialization failures/deadlocks paired with idempotency.

**Optimizations must preserve semantics first.** A faster adapter that occasionally oversells cannot replace the correct adapter.

## 22. Decision Tree for Choosing Repository, Gateway, or Workflow

~~~mermaid
flowchart TD
    START["Use case needs to read/write data"] --> Q1{"Read-only for display?"}
    Q1 -->|"Yes"| READ["Query port / read projection"]
    Q1 -->|"No"| Q2{"Mutates invariant of one aggregate?"}
    Q2 -->|"Yes"| REPO["Aggregate-root repository<br/>+ suitable version / transaction"]
    Q2 -->|"No"| Q3{"Needs atomic postcondition<br/>across multiple aggregates?"}
    Q3 -->|"No"| FLOW["Multiple use cases/events<br/>with clear outcomes and states"]
    Q3 -->|"Yes"| Q4{"Same consistency boundary<br/>with real transactions?"}
    Q4 -->|"Yes"| TX["Transactional gateway<br/>or Unit of Work"]
    Q4 -->|"No"| SAGA["Redesign boundary<br/>or stateful workflow/compensation"]
~~~

This decision tree is only a heuristic. A complex command may still require a repository, query port, domain service, and outbox together. What matters is that **each abstraction expresses a verifiable commitment**, rather than adding extra layers just to hit every pattern.

### Re-checking the Design with Three Questions

1. Can a use case complete its goal via ports without knowing SQL/ORM?
2. Are all invariants needing strong consistency protected when two requests run concurrently?
3. Can adapters be swapped while returning the same outcomes and preserving the same postconditions?

If any answer is "no", revisit repository/gateway boundaries before adding new interfaces.

## 23. Reading Lists: Query Ports Do Not Need to Reconstitute Aggregates

A dashboard needs to display 50 offerings, course titles, remaining seats, and enrollment counts. If reading only for presentation, there is no need to load 50 `CourseOffering` entities and pull in all related Enrollments.

You can define a **read projection**:

~~~typescript
// application/queries/offering-list.ts
export type OfferingListItem = Readonly<{
  offeringId: string;
  title: string;
  capacity: number;
  reserved: number;
  remainingSeats: number;
}>;

export interface OfferingListQuery {
  listVisibleTo(actorId: string):
    Promise<readonly OfferingListItem[]>;
}
~~~

The adapter can use an SQL projection to fetch only the required fields. This is a **dedicated query port**, not a repository for a state-mutating aggregate.

~~~sql
SELECT
  o.offering_id,
  o.title,
  o.capacity,
  o.reserved,
  o.capacity - o.reserved AS remaining_seats
FROM course_offerings o
WHERE o.is_visible = TRUE
ORDER BY o.offering_id;
~~~

**Note:** the SQL above illustrates query shape and omits actor-based permission checks. In a real system, `listVisibleTo` must enforce an appropriate **visibility policy**. A query projection that bypasses aggregates **must never** bypass authorization.

### Avoiding N+1 Is Not a Reason to Break Aggregate Invariants

Issues such as N+1 queries, multiple JOINs, or large payloads should be optimized via projections, batch loading, caching, or SQL queries inside **read adapters**. Never let display-data needs cause command use cases to write directly to projections and bypass entity guards.

### Read-Model Freshness Is Part of the Contract

If a dashboard tolerates 10-second staleness, a read replica or materialized view can work well. If a screen uses `remainingSeats` to make a **guaranteed reservation decision**, stale data cannot replace authoritative checks at commit time.

**Query results are information for display, not a guarantee of seat availability.**

## 24. Domain Tests: No Database Needed to Prove Invariants

Domain unit tests should verify **pure** rules and state transitions.

~~~typescript
// tests/domain/enrollment.test.ts
import { strict as assert } from "node:assert";
import { Enrollment } from "../../domain/enrollment";

const pending = Enrollment.create({
  id: "enr-42",
  studentId: "student-7",
  offeringId: "offering-9",
  createdAtMs: 1000
});

assert.equal(pending.status, "PENDING");

const approved = pending.approveAt(2000);

assert.equal(pending.status, "PENDING"); // Old entity is immutable.
assert.equal(approved.status, "ACTIVE");
assert.equal(approved.toSnapshot().approvedAtMs, 2000);

assert.throws(() => approved.approveAt(2100));
assert.throws(() => pending.approveAt(500));
assert.throws(() => Enrollment.restore({
  id: "enr-42",
  studentId: "student-7",
  offeringId: "offering-9",
  createdAtMs: 1000,
  status: "ACTIVE",
  approvedAtMs: null
}));
~~~

This test proves the entity rejects invalid states. It cannot prove an SQL `UPDATE` enforces versions properly; that belongs in integration tests.

### Testing Capacity in `CourseOffering`

~~~typescript
// tests/domain/course-offering.test.ts
import { strict as assert } from "node:assert";
import { CourseOffering } from "../../domain/course-offering";

const offering = CourseOffering.restore({
  id: "offering-9",
  status: "PUBLISHED",
  capacity: 1,
  reserved: 0,
  registrationClosesAtMs: 5000
});

assert.deepEqual(
  offering.assessReservationAt(1000),
  { kind: "allowed" }
);

const reserved = offering.reserveAt(1000);

assert.equal(offering.toSnapshot().reserved, 0);
assert.equal(reserved.toSnapshot().reserved, 1);
assert.deepEqual(
  reserved.assessReservationAt(1001),
  { kind: "denied", reason: "FULL" }
);
assert.throws(() => reserved.reserveAt(1001));
~~~

Additional tests should cover: `DRAFT` Offering, passed deadline, `reserved > capacity` on restore, invalid timestamps, zero capacity, and exact deadline boundary.

These tests are database-independent, meaning regardless of PostgreSQL or API adapters, **domain rules live in one place**.

## 25. Testing `ApproveEnrollment` Use Case with a Fake Repository

~~~typescript
// tests/application/approve-enrollment.test.ts
import { strict as assert } from "node:assert";
import { Enrollment } from "../../domain/enrollment";
import { ApproveEnrollment } from
  "../../application/use-cases/approve-enrollment";
import type {
  EnrollmentRepository
} from "../../application/ports/enrollment-repository";

let current = Enrollment.create({
  id: "enr-42",
  studentId: "student-7",
  offeringId: "offering-9",
  createdAtMs: 1000
});

let version = 4;
let saves = 0;

const repository: EnrollmentRepository = {
  async load(id) {
    return id === "enr-42"
      ? { entity: current, version }
      : null;
  },

  async saveIfVersionMatches(input) {
    saves += 1;
    if (input.expectedVersion !== version) {
      return { kind: "conflict" };
    }

    current = input.updated;
    version += 1;

    return {
      kind: "saved",
      loaded: { entity: current, version }
    };
  }
};

const approve = new ApproveEnrollment(
  repository,
  {
    async canApprove(actorId, offeringId) {
      return actorId === "manager-1" &&
        offeringId === "offering-9";
    }
  },
  { nowMs: () => 2000 }
);

const result = await approve.execute({
  actorId: "manager-1",
  enrollmentId: "enr-42"
});

assert.deepEqual(result, {
  kind: "approved",
  enrollmentId: "enr-42",
  version: 5
});

assert.equal(current.status, "ACTIVE");
assert.equal(saves, 1);
~~~

The fake repository proves **the use case orchestrates and returns the right outcomes**. Separate tests should check that unauthorized actors do not trigger `saveIfVersionMatches`; `ACTIVE` status returns `invalid-transition`; and repository `conflict` propagates properly.

**Do not conclude** that the real database prevents lost updates just because fake tests pass. Fakes let you simulate behavior, but never prove atomic writes under concurrency.

## 26. Contract Tests for Repository Adapters

When swapping the PostgreSQL adapter for another implementation, callers must still see the same `EnrollmentRepository` semantics.

### Shared Scenarios

| Contract | Expectation |
| --- | --- |
| `load` with non-existent ID | `null` |
| `load` after fixture seed | Valid entity and exact version |
| `saveIfVersionMatches` with current version | `saved`, version increments by one |
| Write with stale version | `conflict`, state unchanged |
| Write with invalid state | Blocked per contract/domain, never persists corrupted row |
| Two concurrent writes on same version | Only one accepted |
| Row with invalid enum/timestamp | Adapter reports data error, never constructs invalid entity |
| DB timeout | Infrastructure error, never merged into `not-found` |
| Caller mutates/creates another instance from entity | Does not alter storage unless `save` is called |

### One Fixture Across Multiple Adapters

~~~typescript
// tests/contracts/enrollment-repository.contract.ts
import { describe, it, beforeEach, afterEach } from "node:test";
import { strict as assert } from "node:assert";
import type {
  EnrollmentRepository
} from "../../application/ports/enrollment-repository";
import { Enrollment } from "../../domain/enrollment";

type RepositoryFixture = Readonly<{
  repository: EnrollmentRepository;
  seed: (entity: Enrollment, version: number) => Promise<void>;
  dispose: () => Promise<void>;
}>;

export function repositoryContract(
  name: string,
  createFixture: () => Promise<RepositoryFixture>
) {
  describe(name, () => {
    let fixture: RepositoryFixture;

    beforeEach(async () => {
      fixture = await createFixture();
    });

    afterEach(async () => {
      await fixture.dispose();
    });

    it("load on missing ID returns null", async () => {
      assert.equal(
        await fixture.repository.load("enr-missing"),
        null
      );
    });

    it("stale version cannot overwrite", async () => {
      const pending = Enrollment.create({
        id: "enr-701",
        studentId: "student-7",
        offeringId: "offering-9",
        createdAtMs: 1000
      });

      await fixture.seed(pending, 3);

      const next = pending.approveAt(2000);
      const first = await fixture.repository.saveIfVersionMatches({
        updated: next,
        expectedVersion: 3
      });

      assert.equal(first.kind, "saved");

      const stale = await fixture.repository.saveIfVersionMatches({
        updated: next,
        expectedVersion: 3
      });

      assert.deepEqual(stale, { kind: "conflict" });

      const loaded = await fixture.repository.load("enr-701");
      assert.equal(loaded?.version, 4);
      assert.equal(loaded?.entity.status, "ACTIVE");
    });
  });
}
~~~

This is a **sample test suite**, while `createFixture` and `seed` need implementations per adapter. The PostgreSQL fixture must seed data in an isolated test schema/database with safe cleanup; never run destructive operations against production.

An in-memory fake can pass return/result contracts within a single process, yet it does not inherently guarantee durability across restarts or synchronization across processes. When a port requires those guarantees, integration/concurrency tests beyond a simple fixture are necessary.

## 27. Integration Tests for the Atomic Seat-Reservation Gateway

For `EnrollmentPlacementGateway`, verify both **the Enrollment record and the Offering counter** after the transaction finishes. This is where subtle bugs hide:

### 27.1. Two People Competing for the Last Seat

Configure an Offering with `capacity = 1` and `reserved = 0`, then use two independent connections:

~~~typescript
// Test pseudocode; real database fixture must be implemented.
const results = await Promise.all([
  gatewayA.placeOnce({
    enrollmentId: "enr-81",
    studentId: "student-1",
    offeringId: "offering-9",
    expectedOfferingVersion: 4,
    evaluatedAtMs: 1000
  }),
  gatewayB.placeOnce({
    enrollmentId: "enr-82",
    studentId: "student-2",
    offeringId: "offering-9",
    expectedOfferingVersion: 4,
    evaluatedAtMs: 1000
  })
]);

const createdCount = results.filter(
  r => r.kind === "created"
).length;

assert.equal(createdCount, 1);

// Verify with independent queries after both requests finish.
// assert.equal(await countEnrollmentsForOffering(...), 1);
// assert.equal(await readReservedCount(...), 1);
~~~

The other request may receive `offering-full` or `offering-changed` depending on **the chosen outcome priority order** in the contract. It must never return `created` when capacity is one.

### 27.2. Two Calls for the Same Student/Offering

Two requests using the same business key with different enrollment IDs:

~~~text
A: student-1 / offering-9 / enr-91
B: student-1 / offering-9 / enr-92
~~~

Expectation: one `created`, one `already-enrolled`; both receive the same original Enrollment ID, and the counter increments **only once**. If the adapter returns `offering-full` for a post-commit duplicate request, review the order of checking existing records in the contract.

### 27.3. Fault Injection After INSERT, Before UPDATE

In a test transaction, inject a failure after inserting `Enrollment` but before updating `Offering` or writing the outbox.

Expectation: transaction rolls back, **no Enrollment exists, counter does not increment, and no outbox event exists**. If any of the three remains, the gateway failed to uphold its atomic postcondition.

### 27.4. Other Cases

~~~text
[ ] Offering does not exist -> no Enrollment created.
[ ] Offering is DRAFT/ARCHIVED -> no Enrollment created.
[ ] Deadline passed as of effective time -> not created.
[ ] Capacity full -> not created, reserved unchanged.
[ ] Version changed -> outcome per contract, never commits on stale snapshot.
[ ] Primary ID collision with different business key -> integrity error classified properly.
[ ] Deadlock / serialization failure -> retry entire transaction per policy.
[ ] Connection drop after commit -> safe retry via business key/operation key.
[ ] Another adapter for same port -> run same contract suite.
~~~

**Having the compiler confirm `implements EnrollmentPlacementGateway` is not enough.** These guarantees require testing with the real database, isolation level, and concrete implementation.

## 28. Anti-Patterns and Improvement Directions

| Anti-pattern | Why is it problematic? | Improvement direction |
| --- | --- | --- |
| One repository per table and use case stitches SQL | Abandons aggregate invariants and atomicity | Aggregate-oriented repositories, transactional gateway for cross-aggregate |
| `GenericRepository<T>.save(any)` | Fails to express outcome/version/business key | Narrow ports with clear semantics |
| Entity imports Prisma/ORM | Violates Dependency Rule | Mapper in persistence adapter |
| Use case opens raw SQL transactions | Infrastructure dictates application | Unit of Work or transactional gateway |
| Repository returns database rows | Leaks schema, invalid data can enter domain | `restore` entity from adapter |
| `load` returns `null` on DB timeout | Misrepresents "does not exist" | Classify infrastructure errors |
| `save` returns boolean for all outcomes | Fails to distinguish conflicts and errors | Result union or error hierarchy |
| Not using expected version | Lost updates under concurrency | Conditional update/optimistic lock |
| Domain has public `status` setter | Bypasses state guards | Domain state-transition methods |
| Reserve seat then create Enrollment in two commits | Orphaned seats when one step fails | Single transaction or stateful compensating workflow |
| Unconditional GET then POST to remote API | Races between requests | Conditional create/idempotency/coordinator |
| Using unique index to protect capacity | Uniqueness does not prevent overselling | Atomic seat guard + business key |
| Using cached counter as source of truth | Can be stale, double spend | Reliable consistency boundary |
| Treating outbox as exactly-once email guarantee | Messages can still be delivered multiple times | Consumer deduplication by event ID |
| Relying solely on in-memory tests for concurrency | Does not represent multiple processes | Multi-connection/process integration tests |
| Screen queries load all aggregates and JOIN | N+1, large payloads, and contention | Read projections/query ports |
| Using read projections to write status | Bypasses domain guards and transactions | Command use case through aggregate |
| Port contains `Prisma.TransactionClient` | Hard to swap databases | Infrastructure-independent Unit of Work interface |
| Saving entire ORM graph at once | Aggregates driven by schema | Save only relevant entities per contract |
| Declaring `atomic` in comments while adapter commits twice | Postcondition not actually enforced | Contract/integration tests and DB transactions |

**Intentional trade-offs** differ from anti-patterns. A small CRUD app can use a simple repository when there are no complex invariants. Avoid creating dozens of interfaces unless they guard a real boundary.

## 29. Refactoring Process from CRUD Repositories to Proper Boundaries

1. **Gather usage scenarios.** Identify actions: create enrollment, approve, cancel, reserve seat, list view.
2. **List invariants.** Status, uniqueness, capacity, deadlines, authorization, and side effects.
3. **Select aggregate roots.** Group state that must remain consistent behind one root's public API.
4. **Clarify transaction boundaries.** Single aggregate, multiple aggregates in the same DB, or multi-service?
5. **Create domain factories/methods.** Invalid data is blocked on creation/restoration/state transition.
6. **Define application-side ports.** `EnrollmentRepository` for Enrollment lifecycle; `EnrollmentPlacementGateway` for atomic placement.
7. **Extract persistence mappers.** Row/ORM -> entity; entity -> values; separate version metadata where appropriate.
8. **Implement adapters per contract.** Unique constraints, version checks, locks/transactions, and clear outcomes.
9. **Write use cases using ports.** No SQL, ORM, or HTTP types.
10. **Create tests for domain/use cases/adapters.** Same suite across all implementations when swapping adapters.
11. **Test real concurrency.** Parallel requests, deadlocks, rollbacks, and unknown commits.
12. **If spanning multiple services, model the workflow.** Do not make atomic promises infrastructure cannot uphold.
13. **Separate read queries from write aggregates when needed.** Never use projections to bypass guards.
14. **Preserve old API paths during transition.** Inbound controllers can map legacy requests to new use cases.
15. **Measure and observe.** Latency, lock contention, retries, conflict rate, DLQ, and data inconsistencies.
16. **Remove legacy write paths.** Ensure no other controller still updates counters/status directly outside guards.

A good refactoring may increase file count while reducing **write paths capable of breaking invariants**. The measurable outcome is safe policy change and avoiding consistency bugs, not the number of "Repository" classes created.

## 30. Practice Scenarios

### Scenario A — One Table, Two Aggregates?

In an application, `Offering` and `Enrollment` are stored in the same denormalized table. Must they be one aggregate?

**Hint:** No. Schema does not dictate aggregates. Look at behavior, lifecycle, and invariants needing protection at commit. An adapter can map the same table to two domain roots if appropriate.

### Scenario B — Multiple Tables, One Aggregate?

`Enrollment` contains an approval history and an evidence collection where every update must go through guards. Can it be stored across three tables with only one repository?

**Hint:** Yes, if they genuinely belong to one aggregate boundary, are modified through the root, and are persisted consistently per contract.

### Scenario C — Missing Version

Admins A and B both load `PENDING`; both write `ACTIVE` and both receive success.

**Hint:** Add expected version/conditional updates; after a conflict, reload and re-evaluate policy rather than simply swapping the version number.

### Scenario D — Orphaned Reserved Seat

`OfferingRepository.reserve` committed; `EnrollmentRepository.insert` failed.

**Hint:** If both aggregates share a database and the postcondition must be atomic, use a shared transaction/gateway. If they are in different services, design a pending state and reliable compensation.

### Scenario E — Reservation Service Does Not Support Conditional Updates

A team wants to wrap a REST API supporting only GET and POST with an `EnrollmentPlacementGateway` interface featuring `placeOnce`.

**Hint:** Matching interfaces do not create atomicity. You need the provider to support conditional creates/idempotency, a coordinator with consistency guarantees, or a changed contract/workflow.

### Scenario F — Slow Dashboard

A listing page needs 100 Offerings, displaying only title and seat count, yet the repository loads all `Enrollment` aggregates for each Offering.

**Hint:** Create a separate query projection rather than forcing root materialization for read-only displays. Preserve authorization and specify data freshness.

### Scenario G — Retry After Deadline

An enrollment committed before the deadline, but the response was lost. The retry arrives after the deadline.

**Hint:** If policy permits only one enrollment per student/offering pair, check for the existing record before evaluating creation preconditions. If exact per-operation results are needed, use a result ledger.

### Scenario H — Wrong Unique Key

The product allows learners to enroll in multiple terms of the same course, yet the DB has `UNIQUE(student_id, course_id)`.

**Hint:** Identify entity identity and business keys by term/offering, such as `offeringId` or `attemptId`; never keep a constraint that contradicts policy.

### Scenario I — Stale Cache Shows Available Seats

A read model shows "1 seat left", and two users click enroll simultaneously. Should both get an Enrollment created?

**Hint:** No. The read model is only advisory. The authoritative transaction at the gateway must grant at most one seat; the other request receives full/conflict per contract.

### Scenario J — Outbox Emits Duplicate Events

The relay publishes `EnrollmentPlaced` twice after a single creation.

**Hint:** This is an expected property of delivery; consumers must dedupe on `eventId`. Never send emails directly inside the repository hoping no duplicates occur.

### Scenario K — Infrastructure-Owned Repository

Application imports `infrastructure/GenericRepository` to call CRUD methods. Is the Dependency Rule preserved simply because it is an interface?

**Hint:** No. Import direction still flows from inner to outer. Place the contract on the consumer side and let the adapter implement it.

### Scenario L — Cross-Service Transaction

A developer opens a transaction in `EnrollmentService`, calls `SchedulingService` over HTTP, and then commits the local DB; they believe everything is atomic.

**Hint:** A local transaction does not span another service. Change the boundary or use a stateful workflow with compensation, timeouts, and idempotency.

## 31. Checklist for Designing Repositories by Aggregate and Consistency

Before approving an architectural change, verify:

- **Aggregate:** What is the root, and which invariants belong to the root?
- **Lifecycle:** Can an `Enrollment` be modified without loading the entire Offering/Enrollment list?
- **Business key:** What does uniqueness mean, and are re-enrollments possible?
- **Transaction:** Which postconditions must commit together?
- **Cross-aggregate:** Is a transactional gateway/Unit of Work needed, or is it split via events?
- **Distributed:** If across services, is there a clear state/compensation model?
- **Port owner:** Do interfaces reside on the consumer application/domain side?
- **Dependency Rule:** No ORM/SQL/HTTP frameworks in domain/application?
- **Factory/restore:** Are DB rows runtime-validated before becoming entities?
- **Optimistic version:** Do stale updates return conflict without modifying storage?
- **Locking:** Are lock ordering, isolation levels, deadlocks, and retries designed?
- **Capacity:** No overselling even under concurrent requests?
- **Idempotency:** Are duplicate operations, business uniqueness, and event deduplication clearly distinguished?
- **Time:** At which instant are registration-open rules evaluated?
- **Error taxonomy:** Are timeouts prevented from being misread as non-existent or full?
- **Outbox:** Are post-commit events reliably recorded and deduplicated by consumers?
- **Read model:** Are queries separated from commands when needed while still enforcing permissions?
- **Tests:** Do domain/unit/contract/integration/concurrency/fault-injection tests match their scopes?
- **Composition root:** Are adapters chosen in bootstrap rather than inside use cases?
- **Migration:** When swapping databases, is there a data, backfill, and rollback strategy?

A checklist is not an excuse to create an interface for every type conversion. **A boundary is right when it expresses and protects a key invariant or application contract**, not merely because a diagram has many boxes.

## 32. Summary

**Repository boundaries should stem from aggregate roots and the invariants that must be protected, not from table names or ORM APIs.** A well-chosen repository lets use cases load and save valid aggregates without knowing storage technology, with clear contracts for non-existence, conflicts, and versions.

When an action demands **atomic postconditions across multiple aggregates**, define the real transaction boundary: a purpose-built gateway or Unit of Work if sharing a database; a stateful workflow, outbox, and compensation if a shared transaction is impossible. Never make two independent `save` calls and claim enrollment creation and seat reservation succeeded as one unit.

Separate **read projections** from command repositories when performance demands it; preserve domain guards on writes; prove uniqueness, capacity, optimistic concurrency, and rollbacks with real integration tests. The **Dependency Rule** ensures databases, frameworks, and protocols can change without silently changing business policy.

The ultimate goal is not "as many repositories as possible", but **giving every use case a data and consistency contract clear enough to behave correctly under failures, retries, and concurrency**, while keeping the system easy to extend and refactor.
