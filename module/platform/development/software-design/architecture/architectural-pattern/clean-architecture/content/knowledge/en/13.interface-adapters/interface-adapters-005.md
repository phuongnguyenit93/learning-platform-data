# Designing Interchangeable Adapters While Preserving Port Contracts

## 1. Swapping Adapters Without Rewriting Business Logic

A learning platform initially stores course enrollments in memory for rapid development. At deployment, the team switches to PostgreSQL; later, some features may need to fetch data from an internal HTTP service. If every data-source change forces edits to `SubmitEnrollment`, `ApproveEnrollment`, and domain rules, the architecture has allowed infrastructure to dictate business policy.

In **Clean Architecture**, a use case states what it **needs** through a **port**; an adapter fulfills that need using a concrete mechanism. However, making two classes both `implements EnrollmentStore` is not enough to claim they are interchangeable. They must also preserve:

- Identical **semantics** for every operation and return value.
- Identical **no-duplicates** rules under concurrent requests.
- Identical expression of **not found** and **version conflicts**.
- Identical commitments regarding persisted state, valid data, and mutation limits.
- Identical **preconditions**, **postconditions**, and errors callers may rely upon.
- Identical **consistency** boundaries required by the domain, even when underlying mechanisms differ.

This lesson belongs to the **Interface Adapter** chapter of the Clean Architecture module: separating business policy from UI, databases, and frameworks under the **Dependency Rule**. The focus is not on creating lots of interfaces, but on **designing a clear port and verifying that adapters faithfully honor the same contract**.

After this lesson, learners will be able to:

1. Distinguish inbound adapters, outbound adapters, ports, and the composition root.
2. Write port contracts in business language rather than copying ORM/SDK APIs.
3. Analyze behavioral substitutability in the spirit of the **Liskov Substitution Principle (LSP)**.
4. Design both an in-memory and a PostgreSQL implementation for the same port.
5. Use a shared suite of **contract tests** to catch behavioral violations.
6. Identify where transactions, unique constraints, optimistic locking, and idempotency are required.
7. Handle DTOs, mappings, infrastructure errors, and observability without pulling frameworks into the domain.
8. Refactor a database-coupled class into interchangeable adapters.

The sample course-enrollment policies in this lesson are **illustrative assumptions for learning**, and must be verified against real business rules before production use.

## 2. Ports and Adapters: A Boundary Rather Than a Ceremonial Abstraction

A **Port** is a contract owned by the inside for interacting across an architectural boundary. An **Adapter** is an outer-ring component that understands an actual protocol or infrastructure and translates it to/from that contract.

~~~mermaid
flowchart LR
    HTTP["HTTP Controller<br/>Inbound adapter"] --> UC["ApproveEnrollment<br/>Use case"]
    CLI["CLI Adapter"] --> UC
    UC --> DOMAIN["Enrollment<br/>Domain entity"]
    UC --> PORT["EnrollmentStore<br/>Outbound port"]
    MEM["InMemoryEnrollmentStore"] -.->|"implements"| PORT
    PG["PostgresEnrollmentStore"] -.->|"implements"| PORT
    PG --> DB[("PostgreSQL")]
    MEM --> RAM[("In-memory Map")]
~~~

The diagram carries two distinct ideas:

- **Runtime call flow:** the controller calls the use case; the use case calls the port; the selected implementation executes the work.
- **Source dependency direction:** the application imports the **port interface**, and adapters import the **interface and domain types** to implement it. The use case does not import the PostgreSQL class.

An adapter is not a default home for **new business rules**. It may validate data to uphold the contract, but it must not invent policies different from the domain.

### Two Common Adapter Types

| Type | Function | Examples |
| --- | --- | --- |
| **Inbound / driving adapter** | Translates an external actor into a use case call | REST controller, CLI command, GraphQL resolver, queue consumer |
| **Outbound / driven adapter** | Implements a capability requested by a use case through a port | PostgreSQL repository, HTTP client, email gateway, clock provider |

An application can swap an HTTP controller for a CLI while keeping the same input command/result. It can also swap persistence adapters while keeping the same outbound port. These two substitution axes are independent yet both rest on **meaningful contracts**.

## 3. "Interchangeable" Means Behavior, Not Just Signatures

Two implementations both declare:

~~~typescript
interface EnrollmentStore {
  findById(id: string): Promise<LoadedEnrollment | null>;
  createOnce(entity: Enrollment): Promise<CreateOutcome>;
  approveIfVersionMatches(
    input: ApproveEnrollmentWrite
  ): Promise<ApproveOutcome>;
}
~~~

TypeScript can verify **method-type** compatibility. However, the compiler cannot prove:

- Does `createOnce` actually prevent duplicates across two concurrent requests?
- Does `already-exists` return the previous record or a newly slipped-in record?
- Does `approveIfVersionMatches` check the version atomically?
- Does `findById` return an invariant-checked entity or an unverified ORM object?
- Does an adapter turn a timeout error into `not-found`?
- Does a failed write leave partial updates behind?

In the spirit of **LSP**, callers must be able to use another implementation without rewriting their correctness assumptions. That requires neither unexpectedly strengthening preconditions, weakening postconditions, nor silently changing error semantics.

### Three Compatibility Levels

| Level | Question | Verification tool |
| --- | --- | --- |
| **Shape** | Same methods, parameters, and return types? | Compiler, interface |
| **Behavior** | Same outcomes and invariants given the same scenarios? | Contract tests, unit tests |
| **Operational guarantees** | Correct under concurrency, timeouts, retries, and infrastructure failures? | Integration, concurrency, fault-injection tests |

An in-memory adapter can be behaviorally equivalent within **one process**, yet lacks durability across restarts or atomicity across processes. If the port demands those guarantees, you must either extend the implementation sufficiently or state explicit **environment limits** and never use that adapter in production.

## 4. Starting from the Business to Define the Contract

In our course-enrollment example, assume these confirmed policies:

- A `studentId + courseId` pair may have at most **one** enrollment in the current lifecycle.
- New enrollments start in `PENDING` status.
- Only `PENDING` enrollments may be approved to `ACTIVE`.
- An enrollment has its own ID that does not change across updates.
- When multiple actors update concurrently, only one change against the same version is accepted.
- Enrollments are not physically deleted within the scope of this example, keeping duplicate-creation cases clear.

**This is an illustrative policy**, not a universal rule. If a product allows re-enrolling across terms, the business key must include `offeringId`/`attemptId` or another uniqueness criterion. If hard deletion is supported, `createOnce` and conflict-lookup contracts must also handle deletion race conditions.

### Contract Table to Uphold Across Adapter Swaps

| Operation | Preconditions | Success postconditions | Non-success outcomes |
| --- | --- | --- | --- |
| `findById(id)` | Domain-meaningful ID | Returns valid domain snapshot plus version | `null` when absent |
| `createOnce(entity)` | Valid entity, initial status `PENDING` | Creates exactly **one** enrollment for the business key, version starts at 1 | `already-exists` returns the existing record |
| `approveIfVersionMatches` | Approval input passed domain guards | If status is `PENDING` and version matches: transitions to `ACTIVE`, version increments once | `not-found` if ID missing; `conflict` if version/status mismatch |
| All operations | Inputs within contract bounds | Never creates invalid entities, never leaves half-written data | Infrastructure errors classified separately, never disguised as business outcomes |

Additional commitments to state explicitly:

- `already-exists` **does not** overwrite the earlier enrollment's ID or timestamp.
- `conflict` **does not** mutate the record.
- A successful approval returns the new version, incremented by exactly one.
- `findById` returns data isolated from the adapter's mutable objects: callers cannot mutate storage directly.
- Technical errors outside expected outcomes are propagated/normalized under a separate contract, **never** turned into a false business outcome.

These are the commitments that contract tests will verify.

## 5. Domain Entity as the Shared Core for All Adapters

Before defining ports, we need an entity whose invariants are independent of the database. A streamlined model uses two statuses: `PENDING` and `ACTIVE`. The entity provides creation, restoration, and an approval behavior returning a new instance.

### 5.1. Snapshot Types and Runtime Validation

~~~typescript
// domain/enrollment.ts
export type EnrollmentStatus = "PENDING" | "ACTIVE";

export type EnrollmentSnapshot = Readonly<{
  id: string;
  studentId: string;
  courseId: string;
  status: EnrollmentStatus;
  submittedAtMs: number;
  activatedAtMs: number | null;
}>;

export class EnrollmentRuleError extends Error {
  constructor(public readonly code: string) {
    super(code);
    this.name = "EnrollmentRuleError";
  }
}

function record(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" &&
    value !== null &&
    !Array.isArray(value);
}

function validTime(value: unknown): value is number {
  return typeof value === "number" &&
    Number.isSafeInteger(value) &&
    value >= 0 &&
    value <= 8_640_000_000_000_000;
}

function requiredId(
  value: unknown,
  pattern: RegExp,
  code: string
): string {
  if (typeof value !== "string" || !pattern.test(value)) {
    throw new EnrollmentRuleError(code);
  }
  return value;
}
~~~

Data from JSON, an ORM, or messages must be treated as `unknown` until verified. Casting `as EnrollmentSnapshot` performs **no** runtime validation.

### 5.2. Entity Protecting Creation and State Transitions

~~~typescript
// domain/enrollment.ts (continued)
export class Enrollment {
  readonly #data: EnrollmentSnapshot;

  private constructor(data: EnrollmentSnapshot) {
    // All fields are primitives; shallow copy is safe here.
    this.#data = Object.freeze({ ...data });
    Object.freeze(this);
  }

  static submit(input: {
    id: string;
    studentId: string;
    courseId: string;
    submittedAtMs: number;
  }): Enrollment {
    return Enrollment.restore({
      ...input,
      status: "PENDING",
      activatedAtMs: null
    });
  }

  static restore(raw: unknown): Enrollment {
    if (!record(raw)) {
      throw new EnrollmentRuleError("INVALID_SNAPSHOT");
    }

    const id = requiredId(
      raw.id, /^enr-[a-z0-9]{1,32}$/, "INVALID_ENROLLMENT_ID"
    );
    const studentId = requiredId(
      raw.studentId, /^student-[a-z0-9]{1,32}$/, "INVALID_STUDENT_ID"
    );
    const courseId = requiredId(
      raw.courseId, /^course-[a-z0-9]{1,32}$/, "INVALID_COURSE_ID"
    );

    if (!validTime(raw.submittedAtMs)) {
      throw new EnrollmentRuleError("INVALID_SUBMITTED_AT");
    }

    if (raw.status === "PENDING") {
      if (raw.activatedAtMs !== null) {
        throw new EnrollmentRuleError("INVALID_PENDING_STATE");
      }

      return new Enrollment({
        id, studentId, courseId,
        status: "PENDING",
        submittedAtMs: raw.submittedAtMs,
        activatedAtMs: null
      });
    }

    if (raw.status === "ACTIVE") {
      if (
        !validTime(raw.activatedAtMs) ||
        raw.activatedAtMs < raw.submittedAtMs
      ) {
        throw new EnrollmentRuleError("INVALID_ACTIVE_STATE");
      }

      return new Enrollment({
        id, studentId, courseId,
        status: "ACTIVE",
        submittedAtMs: raw.submittedAtMs,
        activatedAtMs: raw.activatedAtMs
      });
    }

    throw new EnrollmentRuleError("UNKNOWN_ENROLLMENT_STATUS");
  }

  get id(): string { return this.#data.id; }
  get studentId(): string { return this.#data.studentId; }
  get courseId(): string { return this.#data.courseId; }
  get status(): EnrollmentStatus { return this.#data.status; }

  toSnapshot(): EnrollmentSnapshot {
    return { ...this.#data };
  }

  approveAt(activatedAtMs: number): Enrollment {
    if (this.#data.status !== "PENDING") {
      throw new EnrollmentRuleError("APPROVAL_NOT_ALLOWED");
    }

    return Enrollment.restore({
      ...this.#data,
      status: "ACTIVE",
      activatedAtMs
    });
  }
}
~~~

**What the entity guarantees:** no `ACTIVE` state exists without an activation timestamp; `PENDING` has no activation timestamp; there is no `ACTIVE → ACTIVE` transition via `approveAt`; old objects remain immutable after transition.

The entity knows nothing about database `version`, unique indexes, or frameworks. Version is **write-control metadata** at the repository boundary. It need not become a domain field unless it carries independent business meaning.

## 6. Defining Ports with Business Meaning and Explicit Outcomes

### 6.1. Application Owns the Port

~~~typescript
// application/ports/enrollment-store.ts
import type { Enrollment } from "../../domain/enrollment";

export type LoadedEnrollment = Readonly<{
  entity: Enrollment;
  version: number;
}>;

export type CreateOutcome =
  | { kind: "created"; loaded: LoadedEnrollment }
  | { kind: "already-exists"; loaded: LoadedEnrollment };

export type ApproveEnrollmentWrite = Readonly<{
  enrollmentId: string;
  expectedVersion: number;
  activatedAtMs: number;
}>;

export type ApproveOutcome =
  | { kind: "approved"; loaded: LoadedEnrollment }
  | { kind: "not-found" }
  | { kind: "conflict" };

export interface EnrollmentStore {
  findById(enrollmentId: string): Promise<LoadedEnrollment | null>;

  createOnce(entity: Enrollment): Promise<CreateOutcome>;

  approveIfVersionMatches(
    input: ApproveEnrollmentWrite
  ): Promise<ApproveOutcome>;
}
~~~

**Why not `save(entity: any): Promise<boolean>`?** Because that signature fails to distinguish whether a write created a new record, hit a duplicate, or hit a conflict. The `createOnce` and `approveIfVersionMatches` contracts directly express the commitments the use case needs.

A real module might use Value Objects for IDs and a different domain outcome type. Here we keep string IDs to focus on adapter substitution; ID invariants are still enforced by entity factories.

### 6.2. Conditions to Document in the Port Specification

| Contract | Rule |
| --- | --- |
| **Business key** | Each `studentId + courseId` pair has at most one enrollment across the example lifecycle. |
| **Version** | Starts at 1; increments by one on successful update; never increments on rejection. |
| **Read** | `findById` returns an entity validated via `restore`, never a raw row/ORM object. |
| **Create** | `createOnce` accepts only `PENDING` entities, returning the actual ID of the created or existing record. |
| **Approve** | Input derives from a valid domain transition; adapter checks version/status atomically. |
| **Not found** | Means only that the ID does not exist, never a timeout or lost connection. |
| **Conflict** | The ID exists, but the update cannot apply for the expected version/status. |
| **Failure behavior** | On expected rejection, storage is unchanged. On infrastructure error with uncertain commit, never falsely assert failure. |

These rules should appear in port documentation or shared tests, not merely as comments inside one specific adapter.

## 7. Use Case Depends on Ports, Not on Adapters

An approval use case loads the entity, checks authorization, asks the entity to transition state, and persists using optimistic concurrency.

~~~typescript
// application/use-cases/approve-enrollment.ts
import {
  Enrollment,
  EnrollmentRuleError
} from "../../domain/enrollment";
import type {
  EnrollmentStore
} from "../ports/enrollment-store";

export interface ApproverAccess {
  canApprove(actorId: string, courseId: string): Promise<boolean>;
}

export interface Clock {
  nowMs(): number;
}

export type ApproveEnrollmentResult =
  | { kind: "approved"; enrollmentId: string }
  | { kind: "not-found" }
  | { kind: "not-authorized" }
  | { kind: "invalid-transition" }
  | { kind: "conflict" };

export class ApproveEnrollment {
  constructor(
    private readonly store: EnrollmentStore,
    private readonly access: ApproverAccess,
    private readonly clock: Clock
  ) {}

  async execute(input: {
    actorId: string;
    enrollmentId: string;
  }): Promise<ApproveEnrollmentResult> {
    if (!input.actorId.trim() || !input.enrollmentId.trim()) {
      throw new EnrollmentRuleError("INVALID_COMMAND");
    }

    const loaded = await this.store.findById(input.enrollmentId);
    if (!loaded) return { kind: "not-found" };

    if (!await this.access.canApprove(
      input.actorId, loaded.entity.courseId
    )) {
      return { kind: "not-authorized" };
    }

    let approved: Enrollment;
    try {
      approved = loaded.entity.approveAt(this.clock.nowMs());
    } catch (error) {
      if (
        error instanceof EnrollmentRuleError &&
        error.code === "APPROVAL_NOT_ALLOWED"
      ) {
        return { kind: "invalid-transition" };
      }
      throw error; // Never swallow other errors as business rejections.
    }

    const next = approved.toSnapshot();
    if (next.activatedAtMs === null) {
      throw new Error("INTERNAL_INVARIANT_VIOLATION");
    }

    const saved = await this.store.approveIfVersionMatches({
      enrollmentId: approved.id,
      expectedVersion: loaded.version,
      activatedAtMs: next.activatedAtMs
    });

    switch (saved.kind) {
      case "approved":
        return { kind: "approved", enrollmentId: saved.loaded.entity.id };
      case "not-found":
        return { kind: "not-found" };
      case "conflict":
        return { kind: "conflict" };
    }
  }
}
~~~

`ApproveEnrollment` knows nothing about PostgreSQL, in-memory Maps, or HTTP. To switch implementations, the composition root simply supplies any object adhering to `EnrollmentStore`.

**Important:** the use case calls `entity.approveAt` to verify the domain rule first, yet the adapter **must still check atomically** at write time. Checking only in memory and then issuing an unversioned SQL update allows two actors to both succeed based on stale state.

## 8. First Adapter: `InMemoryEnrollmentStore`

An in-memory adapter is very useful for tests, demos, or single-process apps. Implement it so it **faithfully adheres to the contract within the scope it can guarantee**.

### 8.1. Storage Structure

~~~typescript
// adapters/memory/in-memory-enrollment-store.ts
import {
  Enrollment,
  EnrollmentSnapshot
} from "../../domain/enrollment";
import type {
  EnrollmentStore,
  LoadedEnrollment,
  CreateOutcome,
  ApproveOutcome,
  ApproveEnrollmentWrite
} from "../../application/ports/enrollment-store";

type Stored = Readonly<{
  snapshot: EnrollmentSnapshot;
  version: number;
}>;

export class InMemoryEnrollmentStore implements EnrollmentStore {
  private readonly records = new Map<string, Stored>();
  private readonly byBusinessKey = new Map<string, string>();

  private key(studentId: string, courseId: string): string {
    // JSON.stringify(tuple) avoids delimiter-concatenation bugs.
    return JSON.stringify([studentId, courseId]);
  }

  private loaded(stored: Stored): LoadedEnrollment {
    return {
      entity: Enrollment.restore(stored.snapshot),
      version: stored.version
    };
  }

  async findById(enrollmentId: string):
    Promise<LoadedEnrollment | null> {
    const stored = this.records.get(enrollmentId);
    return stored ? this.loaded(stored) : null;
  }

  // createOnce and approveIfVersionMatches follow below.
}
~~~

`records` is keyed by ID; `byBusinessKey` enables looking up existing enrollments by learner and course. Both maps must stay synchronized on creation. This example **omits deletion** to keep the scope focused; if deletion is added, both structures must be updated consistently.

### 8.2. Create Once and Return Existing Record

~~~typescript
// Inside InMemoryEnrollmentStore class
async createOnce(entity: Enrollment): Promise<CreateOutcome> {
  if (entity.status !== "PENDING") {
    throw new Error("CREATE_REQUIRES_PENDING");
  }

  const snapshot = entity.toSnapshot();
  const key = this.key(snapshot.studentId, snapshot.courseId);
  const existingId = this.byBusinessKey.get(key);

  if (existingId !== undefined) {
    const old = this.records.get(existingId);
    if (!old) {
      throw new Error("BROKEN_MEMORY_INDEX");
    }
    return { kind: "already-exists", loaded: this.loaded(old) };
  }

  if (this.records.has(snapshot.id)) {
    // Duplicate primary ID with a different business key:
    // this is an ID-generation/data error, not already-exists.
    throw new Error("DUPLICATE_ENROLLMENT_ID");
  }

  const stored: Stored = {
    snapshot: { ...snapshot },
    version: 1
  };

  // No await between the check and the two map updates.
  this.records.set(snapshot.id, stored);
  this.byBusinessKey.set(key, snapshot.id);

  return { kind: "created", loaded: this.loaded(stored) };
}
~~~

Points to observe:

- `already-exists` **creates no new storage object**, and does not alter the old version or timestamp.
- A duplicate primary ID with a different business key is a distinct error, never swapped into `already-exists`.
- Never mutates the caller's entity or returns a direct reference to mutable objects in the map.
- Check and set operations execute synchronously within the same JavaScript event-loop turn, with no `await` in between.

This prevents interleaving within **one Map instance inside one Node.js process**. It **does not** preserve uniqueness across two processes, two containers, or restarts. Thus, this adapter fits dev/test, **not production substitution** when the contract requires system-wide distributed uniqueness.

### 8.3. Approval with Version and Guard

~~~typescript
// Inside InMemoryEnrollmentStore class
async approveIfVersionMatches(
  input: ApproveEnrollmentWrite
): Promise<ApproveOutcome> {
  const old = this.records.get(input.enrollmentId);
  if (!old) return { kind: "not-found" };

  if (
    old.version !== input.expectedVersion ||
    old.snapshot.status !== "PENDING"
  ) {
    return { kind: "conflict" };
  }

  // Use domain to validate transition instead of assigning status arbitrarily.
  const next = Enrollment.restore(old.snapshot)
    .approveAt(input.activatedAtMs);

  const stored: Stored = {
    snapshot: next.toSnapshot(),
    version: old.version + 1
  };

  this.records.set(input.enrollmentId, stored);
  return { kind: "approved", loaded: this.loaded(stored) };
}
~~~

If two calls both pass `expectedVersion = 1`, the first transitions to `ACTIVE`, version 2; the second returns `conflict`. No `ACTIVE` state ever exists without `activatedAtMs`.

This produces the same expected behavior as the PostgreSQL adapter within a single process. In a real app, a mutex or in-memory transaction mechanism can be added if operations become asynchronous, yet **never assume** two map updates across multiple processes form a global transaction.

## 9. Second Adapter: PostgreSQL Must Preserve the Same Semantics

### 9.1. Schema Supporting the Port Contract

An illustrative schema:

~~~sql
CREATE TABLE enrollments (
  enrollment_id   TEXT PRIMARY KEY,
  student_id      TEXT NOT NULL,
  course_id       TEXT NOT NULL,
  status          TEXT NOT NULL
    CHECK (status IN ('PENDING', 'ACTIVE')),
  submitted_at_ms BIGINT NOT NULL
    CHECK (submitted_at_ms >= 0),
  activated_at_ms BIGINT NULL,
  version         BIGINT NOT NULL DEFAULT 1
    CHECK (version >= 1),

  CONSTRAINT uq_enrollment_student_course
    UNIQUE (student_id, course_id),

  CONSTRAINT ck_enrollment_state CHECK (
    (status = 'PENDING' AND activated_at_ms IS NULL)
    OR
    (status = 'ACTIVE'
      AND activated_at_ms IS NOT NULL
      AND activated_at_ms >= submitted_at_ms)
  )
);
~~~

Three key guarantees:

- `UNIQUE (student_id, course_id)` prevents duplicate business-key enrollments even across multiple processes.
- `CHECK` constraints maintain valid state structure at the storage layer.
- `version` supports optimistic concurrency.

This is **defense in depth**, not a replacement for entities. The database does not automatically understand all domain rules such as approval permissions or whether a course is published.

### 9.2. Normalize Rows in the Adapter, Not in the Use Case

PostgreSQL drivers often return `BIGINT` values as **strings** to avoid losing JavaScript number precision. The adapter must parse safely before constructing domain entities.

~~~typescript
// adapters/postgres/enrollment-row-mapper.ts
import { Enrollment } from "../../domain/enrollment";
import type {
  LoadedEnrollment
} from "../../application/ports/enrollment-store";

export type EnrollmentRow = Readonly<{
  enrollment_id: unknown;
  student_id: unknown;
  course_id: unknown;
  status: unknown;
  submitted_at_ms: unknown;
  activated_at_ms: unknown;
  version: unknown;
}>;

function safeInteger(raw: unknown): number {
  const n =
    typeof raw === "string" && /^[0-9]+$/.test(raw)
      ? Number(raw)
      : raw;

  if (typeof n !== "number" || !Number.isSafeInteger(n) || n < 0) {
    throw new Error("INVALID_DB_INTEGER");
  }

  return n;
}

export function rowToLoaded(row: EnrollmentRow): LoadedEnrollment {
  return {
    entity: Enrollment.restore({
      id: row.enrollment_id,
      studentId: row.student_id,
      courseId: row.course_id,
      status: row.status,
      submittedAtMs: safeInteger(row.submitted_at_ms),
      activatedAtMs: row.activated_at_ms === null
        ? null
        : safeInteger(row.activated_at_ms)
    }),
    version: safeInteger(row.version)
  };
}
~~~

If a row contains an unrecognized status or invalid timestamp, `Enrollment.restore` rejects it; the adapter must not fall back to `PENDING` to "salvage" bad data. That is a data/migration issue requiring controlled handling.

Because `version` belongs to port metadata, the mapper returns `{ entity, version }` rather than modifying the entity to shoehorn version into the domain model.

## 10. Implementing the PostgreSQL Adapter Against the Port

The following example uses a **thin database gateway** to avoid tying the lesson to a specific PostgreSQL library name. The gateway resides in the adapter layer; application and domain do not import it.

~~~typescript
// adapters/postgres/postgres-enrollment-store.ts
import type {
  EnrollmentStore,
  LoadedEnrollment,
  CreateOutcome,
  ApproveOutcome,
  ApproveEnrollmentWrite
} from "../../application/ports/enrollment-store";
import { Enrollment } from "../../domain/enrollment";
import {
  EnrollmentRow,
  rowToLoaded
} from "./enrollment-row-mapper";

export interface SqlConnection {
  query<T>(
    sql: string,
    params: readonly unknown[]
  ): Promise<{ rows: T[]; rowCount: number }>;
}

const COLUMNS = [
  "enrollment_id", "student_id", "course_id",
  "status", "submitted_at_ms", "activated_at_ms", "version"
].join(", ");

export class PostgresEnrollmentStore implements EnrollmentStore {
  constructor(private readonly db: SqlConnection) {}

  async findById(id: string): Promise<LoadedEnrollment | null> {
    const result = await this.db.query<EnrollmentRow>(
      "SELECT " + COLUMNS +
      " FROM enrollments WHERE enrollment_id = $1",
      [id]
    );

    return result.rows[0] ? rowToLoaded(result.rows[0]) : null;
  }

  // createOnce and approveIfVersionMatches below.
}
~~~

`COLUMNS` is an adapter-private variable, not part of the application contract. `SqlConnection` is not a business port: it is a technical abstraction **internal to the adapter** to support testing and driver changes if needed.

### 10.1. `createOnce` Using Database Uniqueness

~~~typescript
// Inside PostgresEnrollmentStore class
async createOnce(entity: Enrollment): Promise<CreateOutcome> {
  if (entity.status !== "PENDING") {
    throw new Error("CREATE_REQUIRES_PENDING");
  }

  const s = entity.toSnapshot();

  const inserted = await this.db.query<EnrollmentRow>(
    "INSERT INTO enrollments " +
    "(enrollment_id, student_id, course_id, status, " +
    "submitted_at_ms, activated_at_ms, version) " +
    "VALUES ($1, $2, $3, 'PENDING', $4, NULL, 1) " +
    "ON CONFLICT (student_id, course_id) DO NOTHING " +
    "RETURNING " + COLUMNS,
    [s.id, s.studentId, s.courseId, s.submittedAtMs]
  );

  if (inserted.rows[0]) {
    return {
      kind: "created",
      loaded: rowToLoaded(inserted.rows[0])
    };
  }

  const existing = await this.db.query<EnrollmentRow>(
    "SELECT " + COLUMNS +
    " FROM enrollments WHERE student_id = $1 AND course_id = $2",
    [s.studentId, s.courseId]
  );

  if (!existing.rows[0]) {
    // If deletion policy or transactions change,
    // an explicit retry/re-read strategy is required.
    throw new Error("CONCURRENT_ROW_DISAPPEARED");
  }

  return {
    kind: "already-exists",
    loaded: rowToLoaded(existing.rows[0])
  };
}
~~~

Under the **no physical deletion** assumption and PostgreSQL `READ COMMITTED`, inserting with a unique constraint ensures only one insert wins for the business key. If another transaction has an uncommitted insert for the same key, PostgreSQL resolves the uniqueness conflict; the subsequent `SELECT` observes the committed record appropriately.

If the system supports deletion, partitioning, or multi-term policies, you must redesign semantics and race handling accordingly. Do not treat the snippet above as a universal recipe for every system.

**Another note:** a duplicate `enrollment_id` with a different business key can trigger a primary key error; never blindly map that error to `already-exists`. Treat it as an ID-generation failure or a technical error classified by policy.

### 10.2. `approveIfVersionMatches` Using Conditional Update

~~~typescript
// Inside PostgresEnrollmentStore class
async approveIfVersionMatches(
  input: ApproveEnrollmentWrite
): Promise<ApproveOutcome> {
  const updated = await this.db.query<EnrollmentRow>(
    "UPDATE enrollments " +
    "SET status = 'ACTIVE', " +
    "activated_at_ms = $3, version = version + 1 " +
    "WHERE enrollment_id = $1 " +
    "AND version = $2 " +
    "AND status = 'PENDING' " +
    "AND $3 >= submitted_at_ms " +
    "RETURNING " + COLUMNS,
    [
      input.enrollmentId,
      input.expectedVersion,
      input.activatedAtMs
    ]
  );

  if (updated.rows[0]) {
    return {
      kind: "approved",
      loaded: rowToLoaded(updated.rows[0])
    };
  }

  const found = await this.db.query<{ enrollment_id: string }>(
    "SELECT enrollment_id FROM enrollments WHERE enrollment_id = $1",
    [input.enrollmentId]
  );

  return found.rows[0]
    ? { kind: "conflict" }
    : { kind: "not-found" };
}
~~~

`UPDATE ... WHERE version = expectedVersion` is a single-row **atomic check-and-write**. The `status = 'PENDING'` guard prevents a repeated approval call using the newer version from being accepted automatically.

The port contract assumes input comes from **a valid domain transition**, so `activatedAtMs` satisfies temporal ordering against the loaded snapshot. If a caller violates this precondition, raise a programming/validation error rather than silently normalizing arbitrary numeric inputs into `conflict`.

**On SQL:** in real implementations, adding an explicit cast like `$3::bigint` avoids parameter-type ambiguity in certain drivers or query builders. All values must be passed as bound parameters, never interpolated directly from clients into SQL strings.

### 10.3. Why Do PostgreSQL and Memory Return the Same Result Type?

The use case sees only:

~~~typescript
const result = await store.approveIfVersionMatches({
  enrollmentId: "enr-42",
  expectedVersion: 1,
  activatedAtMs: 2000
});

if (result.kind === "approved") {
  // Use updated entity and version.
} else if (result.kind === "conflict") {
  // Record exists, but snapshot was stale or status no longer eligible.
} else {
  // ID not found.
}
~~~

The use case never has to write:

~~~typescript
if (driver === "postgres") {
  // check rowCount
} else {
  // check Map.has(...)
}
~~~

If implementation-specific branches appear in the use case, that indicates either an adapter is breaking the contract or the contract is missing an essential condition.

## 11. Verifying Behavioral Equivalence with a Contract Suite

An adapter is not trustworthy merely because it compiles. We need **the exact same set of scenarios** executed against every implementation.

### 11.1. How Do Contract Tests Differ from Unit Tests?

- **Adapter unit tests:** check mappers, SQL statements, and driver value handling.
- **Port contract tests:** verify every implementation exhibits the **same public behavior**.
- **Use case unit tests:** verify the application orchestrates port calls properly, usually with fakes/mocks.
- **Integration tests:** test real databases, transactions, unique indexes, or HTTP providers.
- **Architecture tests:** prevent use cases/domain from importing adapters and frameworks.

Write the contract suite **before or alongside** the second adapter rather than waiting for bugs after swapping databases.

### 11.2. Creating Independent Fixtures for Each Implementation

~~~typescript
// tests/contracts/enrollment-store.contract.ts
import { describe, it, beforeEach, afterEach } from "node:test";
import { strict as assert } from "node:assert";
import { Enrollment } from "../../domain/enrollment";
import type {
  EnrollmentStore
} from "../../application/ports/enrollment-store";

export type StoreFixture = Readonly<{
  store: EnrollmentStore;
  dispose: () => Promise<void>;
}>;

export function enrollmentStoreContract(
  label: string,
  newFixture: () => Promise<StoreFixture>
): void {
  describe(label, () => {
    let fixture: StoreFixture;

    beforeEach(async () => {
      fixture = await newFixture();
    });

    afterEach(async () => {
      await fixture.dispose();
    });

    // Subsequent tests belong inside describe here.
  });
}
~~~

Each test uses a fresh fixture without leaking data from earlier tests. With PostgreSQL, the fixture must use an isolated test schema/database or dedicated ID namespace **and clean up safely**. Never run destructive tests against a production database.

### 11.3. Contract: Lookup Non-Existent ID

~~~typescript
it("findById returns null when ID is missing", async () => {
  const found = await fixture.store.findById("enr-missing");
  assert.equal(found, null);
});
~~~

Do not let the PostgreSQL adapter return `{ rows: [] }` while memory returns `null`. Representation conversion must happen inside the adapter.

### 11.4. Contract: Create, Read Back, and Detect Duplicates

~~~typescript
it("creates once and returns original record on duplicate registration", async () => {
  const first = Enrollment.submit({
    id: "enr-101",
    studentId: "student-1",
    courseId: "course-1",
    submittedAtMs: 1000
  });

  const created = await fixture.store.createOnce(first);
  assert.equal(created.kind, "created");
  assert.equal(created.loaded.version, 1);
  assert.deepEqual(
    created.loaded.entity.toSnapshot(),
    first.toSnapshot()
  );

  const second = Enrollment.submit({
    id: "enr-102",
    studentId: "student-1",
    courseId: "course-1",
    submittedAtMs: 1500
  });

  const duplicate = await fixture.store.createOnce(second);
  assert.equal(duplicate.kind, "already-exists");
  assert.equal(duplicate.loaded.entity.id, "enr-101");
  assert.equal(duplicate.loaded.version, 1);
  assert.equal(
    duplicate.loaded.entity.toSnapshot().submittedAtMs,
    1000
  );

  const notInserted = await fixture.store.findById("enr-102");
  assert.equal(notInserted, null);
});
~~~

This is the core of **semantic equivalence**: the adapter returns the earlier record's ID and timestamp without silently overwriting data because of a later request.

### 11.5. Contract: Approval and Version Conflict

~~~typescript
it("commits only one approval per version", async () => {
  const created = await fixture.store.createOnce(
    Enrollment.submit({
      id: "enr-201",
      studentId: "student-2",
      courseId: "course-2",
      submittedAtMs: 1000
    })
  );

  const expectedVersion = created.loaded.version;

  const approved = await fixture.store.approveIfVersionMatches({
    enrollmentId: "enr-201",
    expectedVersion,
    activatedAtMs: 2000
  });

  assert.equal(approved.kind, "approved");
  if (approved.kind !== "approved") return;

  assert.equal(approved.loaded.entity.status, "ACTIVE");
  assert.equal(approved.loaded.version, expectedVersion + 1);

  const stale = await fixture.store.approveIfVersionMatches({
    enrollmentId: "enr-201",
    expectedVersion,
    activatedAtMs: 2100
  });

  assert.deepEqual(stale, { kind: "conflict" });

  const reread = await fixture.store.findById("enr-201");
  assert.equal(reread?.version, expectedVersion + 1);
  assert.equal(reread?.entity.toSnapshot().activatedAtMs, 2000);
});
~~~

The stale call must not alter timestamp, status, or version. If a PostgreSQL adapter runs `UPDATE ... WHERE id = $1` without checking version, this test catches the bug.

### 11.6. Contract: Two Concurrent Creations

~~~typescript
it("two concurrent createOnce calls do not create two enrollments", async () => {
  const a = Enrollment.submit({
    id: "enr-301",
    studentId: "student-3",
    courseId: "course-3",
    submittedAtMs: 1000
  });

  const b = Enrollment.submit({
    id: "enr-302",
    studentId: "student-3",
    courseId: "course-3",
    submittedAtMs: 1001
  });

  const results = await Promise.all([
    fixture.store.createOnce(a),
    fixture.store.createOnce(b)
  ]);

  assert.equal(
    results.filter(x => x.kind === "created").length,
    1
  );
  assert.equal(
    results.filter(x => x.kind === "already-exists").length,
    1
  );
  assert.equal(
    results[0].loaded.entity.id,
    results[1].loaded.entity.id
  );
});
~~~

In the in-memory test, both calls share one Map instance. In PostgreSQL tests, extend this to **two independent adapters/connections** targeting the same database to exercise realistic multi-request/multi-process contention. `Promise.all` alone does not prove multi-server correctness.

### 11.7. Attaching the Contract Suite to Adapters

~~~typescript
// tests/in-memory-store.contract.test.ts
enrollmentStoreContract("InMemoryEnrollmentStore", async () => ({
  store: new InMemoryEnrollmentStore(),
  dispose: async () => {}
}));

// tests/postgres-store.contract.test.ts (fixture sketch)
// enrollmentStoreContract("PostgresEnrollmentStore", async () => {
//   const sandbox = await newIsolatedTestDatabase();
//   return {
//     store: new PostgresEnrollmentStore(sandbox.client),
//     dispose: () => sandbox.closeAndClean()
//   };
// });
~~~

Functions creating isolated test databases are **illustrative fixture responsibilities**, not built-in implementations. Running the suite against real SQL requires isolated test setup and clean teardown.

**A strong contract suite** makes the contract concrete. When the team swaps adapters, CI re-runs the same suite without touching the use case.

## 12. Contracts Cover More Than Happy Paths

To achieve genuine substitutability, verify failure paths and harder constraints too.

| Scenario | Contract behavior |
| --- | --- |
| `findById` on non-existent ID | `null` |
| Initial creation | `created`, version 1 |
| Re-creating same business key with different ID | `already-exists`, returns original ID/values |
| Duplicate primary ID with different business key | ID-generation/data integrity error, never `already-exists` |
| Approving missing ID | `not-found` |
| Approving with wrong version | `conflict`, data unchanged |
| Approving a second time when already `ACTIVE` | `conflict`, even with current version |
| Version increment on successful approval | Increments by exactly one |
| DB row has unknown status | Adapter refuses to restore, never creates invalid entity |
| Mutating returned snapshot data after read | Storage not mutated outside port |
| Database timeout | Never silently returns `not-found` or `already-exists` |
| Concurrent creation across multiple connections | Only one enrollment per business key |

Not every row is a unit test of an interface. Some require real deployments and fault injection, yet **all must be understood as part of the contract**, not optional extras to skip when swapping adapters.

## 13. When a New Adapter Cannot Satisfy the Old Port

Suppose PostgreSQL is replaced with a third-party enrollment service exposing only:

~~~text
GET /enrollments?studentId=...&courseId=...
POST /enrollments
PATCH /enrollments/{id}
~~~

The service supports neither unique constraints, conditional updates, ETags, nor idempotency keys. An adapter could easily write:

~~~text
createOnce:
  GET to see if already exists
  if not: POST to create new
~~~

Yet two concurrent requests can both GET "not found" and both POST. **Matching port signature, broken semantics**. Do not claim this adapter replaces PostgreSQL just because it compiles.

### Three Responsible Options

1. **Find genuine equivalent capabilities** on the provider: conditional creates, idempotency tokens, compare-and-set, ETag/`If-Match`, or transactional endpoints.
2. **Add a reliable stateful coordinator** under your system's control to protect uniqueness/versions, properly designed and tested for concurrency/races.
3. **Explicitly evolve the application contract** if the business accepts eventual consistency, a `PENDING_CONFIRMATION` state, or compensating workflows.

Never silently weaken `registerOnce` to "best-effort duplicate avoidance in normal cases." That breaks use case expectations and risks serious data corruption.

### Anti-Corruption Layers Also Have Limits

An adapter can translate provider terms `learner_key` and `offering_ref` into `studentId` and `courseId`. However, **mapping field names does not synthesize a transaction** that the provider lacks. An anti-corruption layer protects meaning and reduces coupling; it does not magically supply unimplementable guarantees.

## 14. Inbound Adapters Must Also Honor the Same Input Contract

Substitutability does not apply only to persistence. A REST controller, CLI, or message consumer can all invoke the same use case.

### 14.1. Input Port

~~~typescript
// application/ports/approve-enrollment-input.ts
export type ApproveEnrollmentCommand = Readonly<{
  actorId: string;
  enrollmentId: string;
}>;

export interface ApproveEnrollmentInputPort {
  execute(
    input: ApproveEnrollmentCommand
  ): Promise<ApproveEnrollmentResult>;
}
~~~

`ApproveEnrollmentResult` is the use case union from earlier, not `Express.Response`.

### 14.2. HTTP Adapter

~~~typescript
// adapters/http/approve-enrollment-controller.ts
type AuthenticatedRequest = Readonly<{
  params: Record<string, unknown>;
  authenticatedActorId: string | null;
}>;

type HttpResponse = Readonly<{
  status: number;
  body: Record<string, unknown>;
}>;

export async function approveEnrollmentHttp(
  req: AuthenticatedRequest,
  port: ApproveEnrollmentInputPort
): Promise<HttpResponse> {
  if (!req.authenticatedActorId) {
    return { status: 401, body: { code: "UNAUTHENTICATED" } };
  }

  const enrollmentId = req.params.enrollmentId;
  if (typeof enrollmentId !== "string" || !enrollmentId.trim()) {
    return { status: 400, body: { code: "INVALID_ENROLLMENT_ID" } };
  }

  const result = await port.execute({
    actorId: req.authenticatedActorId,
    enrollmentId
  });

  switch (result.kind) {
    case "approved":
      return {
        status: 200,
        body: { enrollmentId: result.enrollmentId, status: "active" }
      };
    case "not-found":
      return { status: 404, body: { code: "NOT_FOUND" } };
    case "not-authorized":
      return { status: 403, body: { code: "FORBIDDEN" } };
    case "invalid-transition":
      return { status: 409, body: { code: "INVALID_TRANSITION" } };
    case "conflict":
      return { status: 409, body: { code: "VERSION_CONFLICT" } };
  }
}
~~~

HTTP codes belong solely to the **adapter**, not the domain. This adapter assumes `authenticatedActorId` comes from trusted authentication middleware; never accept it arbitrarily from a client body.

### 14.3. CLI Adapter

~~~typescript
// adapters/cli/approve-enrollment-command.ts
export async function approveEnrollmentCli(
  input: {
    authenticatedActorId: string;
    enrollmentId: string;
  },
  port: ApproveEnrollmentInputPort
): Promise<string> {
  const result = await port.execute({
    actorId: input.authenticatedActorId,
    enrollmentId: input.enrollmentId
  });

  switch (result.kind) {
    case "approved": return "Approved " + result.enrollmentId;
    case "not-found": return "Enrollment not found";
    case "not-authorized": return "Not authorized to approve";
    case "invalid-transition": return "Current state does not allow approval";
    case "conflict": return "Data changed concurrently, please retry";
  }
}
~~~

The exact same use case enforces policy; only **input parsing and output formatting** change. The CLI must also authenticate its actor—running "internally" is no excuse to bypass permission checks.

### Asynchronous Messaging Trap

A message consumer may receive duplicate or out-of-order events. Calling a use case originally built for HTTP without specifying retry/idempotency rules can cause duplicate side effects when switching inbound adapters. **Changing trigger channels does not alter command meaning**, yet channel-specific delivery guarantees must be handled at the adapter and application contract where needed.

## 15. The Composition Root Is Where Adapters Are Chosen

Do not embed driver switches inside the use case:

~~~typescript
// Anti-pattern
class ApproveEnrollment {
  async execute(command: Command) {
    if (process.env.STORAGE === "postgres") {
      const store = new PostgresEnrollmentStore(...);
      // ...
    } else {
      const store = new InMemoryEnrollmentStore();
      // ...
    }
  }
}
~~~

That couples the use case to environment variables, concrete classes, and makes testing harder. Implementation selection belongs in the **composition root/bootstrap**, which is allowed to import both inner and outer modules.

~~~typescript
// bootstrap/composition-root.ts (sketch)
import { ApproveEnrollment } from "../application/use-cases/approve-enrollment";
import type { EnrollmentStore } from "../application/ports/enrollment-store";
import { InMemoryEnrollmentStore } from "../adapters/memory/in-memory-enrollment-store";
import { PostgresEnrollmentStore } from "../adapters/postgres/postgres-enrollment-store";

function buildEnrollmentStore(settings: Settings): EnrollmentStore {
  if (settings.storage === "memory") {
    return new InMemoryEnrollmentStore();
  }

  return new PostgresEnrollmentStore(
    createSqlConnection(settings.database)
  );
}

export function buildApplication(settings: Settings) {
  const store = buildEnrollmentStore(settings);

  const approve = new ApproveEnrollment(
    store,
    createApproverAccess(settings),
    createClock()
  );

  return {
    approveEnrollment: approve
  };
}
~~~

`Settings`, `createSqlConnection`, `createApproverAccess`, and `createClock` are bootstrap pieces that must be implemented in a real project; this snippet illustrates the **wiring site**, not a standalone runnable program.

### Composition Root Is Not a Place to Write Policy

It is allowed to choose:

- In-memory adapter for unit tests/demos.
- PostgreSQL adapter for production.
- Fixed fake clock for tests.
- HTTP inbound adapter or CLI entry point.

It must not hold rules like "managers can approve once the course has been open for 7 days." That policy belongs to the domain/application regardless of which adapters are wired.

### Swapping Adapters Does Not Mean Arbitrary Hot-Swapping

Switching databases can require migrations, backfills, traffic cutovers, data verification, and rollback plans. **Stable contracts keep business code untouched**, but do not automatically handle data operations or downtime.

## 16. Error Contracts Must Be Independent of Drivers

PostgreSQL, REST clients, and Maps throw different errors. If the application catches `23505`, `ECONNRESET`, or `AxiosError` to make business decisions, the boundary is leaking.

### 16.1. Classifying Three Groups

| Group | Examples | Representation |
| --- | --- | --- |
| **Expected business outcomes** | `already-exists`, `conflict`, `not-found` | Discriminated union declared by the port |
| **Input/contract violations** | Invalid ID, invalid entity, precondition-violating time | Domain/application error or programmer error by convention |
| **Infrastructure failures** | Timeout, connection lost, deadlock, provider 503 | Boundary-normalized adapter error or error routed to retry policy |

You can define a shared technical failure type if the use case needs to distinguish them:

~~~typescript
// application/ports/port-failure.ts
export type PortFailureKind =
  | "TEMPORARILY_UNAVAILABLE"
  | "UNKNOWN_COMMIT_RESULT"
  | "PERMANENT_FAILURE";

export class PortFailure extends Error {
  constructor(
    public readonly kind: PortFailureKind,
    options?: ErrorOptions
  ) {
    super(kind, options);
    this.name = "PortFailure";
  }
}
~~~

This does not force every project to use exceptions; `Result<T, PortFailure>` or another error hierarchy works too. What matters is that the inside **does not need to know PostgreSQL error codes** and does not lose information needed for safe retries.

### 16.2. Do Not Equate Timeouts with Write Failures

If the database commits successfully and the connection drops before returning a reply, the adapter may **not know for sure** whether the record was persisted. Returning `conflict` or `not-found` here is an unfounded conclusion.

The use case needs retry policies and state-verification mechanisms:

- Look up the record by business key when the contract permits.
- Use idempotency keys for operations that must avoid repeated side effects.
- For approval operations, reload version/state and re-evaluate.
- When the outcome remains uncertain, return an appropriate error status rather than asserting success.

### 16.3. Be Careful When Mapping Uniqueness Errors

If SQL reports a unique violation:

- A collision on `(student_id, course_id)` per the known business key can correspond to `already-exists` once the adapter fetches the existing record.
- A collision on `enrollment_id` with a different business key is an ID-generation bug or integrity violation, **not** an "already enrolled" outcome.

Never collapse **every** unique constraint violation into a single business outcome merely because both carry SQL code `23505`.

## 17. Transactions and Atomicity Are Part of the Contract

**A port is not a transaction.** The interface only states what the use case demands; the adapter must actually enforce the guarantee.

### 17.1. Uniqueness in One Process vs. Multiple Processes

- Single-process in-memory Map: synchronous check/set avoids interleaving within that instance.
- PostgreSQL: unique constraints enforce uniqueness across connections/processes sharing the database.
- A REST provider without conditional creates: GET followed by POST can create duplicates.
- Distributed cache: ephemeral locks do not necessarily replace durable unique constraints, especially under timeouts or split-brain.

### 17.2. Version Checks and Lost Updates

~~~text
Version 1, status PENDING.
Request A loads version 1, approves.
Request B loads version 1, also tries to change status.
A: UPDATE ... WHERE version = 1 -> succeeds, version 2.
B: UPDATE ... WHERE version = 1 -> 0 rows -> conflict.
~~~

If adapter B runs `UPDATE ... WHERE id = ?` without checking version, both A and B can return success even though one overwrote the other. That violates the **port's postcondition**, not merely an "implementation detail."

### 17.3. Checking Across Multiple Tables or Services

Suppose an enrollment can only be created if seats remain. An adapter enforcing uniqueness alone while failing to protect capacity under two concurrent requests violates policy.

The port may need to expand into `reserveSeatAndEnroll` with an atomic postcondition if Course and Enrollment share a consistency boundary. If seats live in another service, a workflow/compensation or new state model is required—never fake a transaction across multiple REST calls.

**Conclusion:** substitutability must be evaluated at the **guarantee level actually demanded by the business**, not merely input/output types.

## 18. Retries, Idempotency, and Versioning Must Be Specified Upfront

Three related yet distinct concepts:

| Concept | Purpose | Example |
| --- | --- | --- |
| **Business uniqueness** | Prevent two objects from violating a business key | One `Enrollment` per student/course pair |
| **Request idempotency** | Re-sending the same request causes no duplicate side effects | Same idempotency key receives the original result |
| **Optimistic version** | Detect concurrent changes to a loaded snapshot | `UPDATE` only when version still matches |

An adapter with a unique constraint does not automatically make all side effects idempotent. For instance, a retried registration may avoid creating a second record yet still send a duplicate email if the adapter fires notifications before discovering `already-exists`.

If a port must emit domain events, specify:

- Is the event recorded only on **creation** or also on duplicate detection?
- Is the event persisted in the same transaction as the aggregate?
- If a relay delivers twice, what key does the consumer use for idempotency?
- Does `created` mean **committed** or merely **enqueued**?

Never change what an outcome means when switching from a direct database to a queue-based adapter. If you only guarantee acceptance for later processing, the outcome must express that—such as `accepted-for-processing`.

## 19. Mapping: Adapters Convert Representations, Not Create New Policies

The PostgreSQL adapter understands column names, `BIGINT` types, and SQL structure. The HTTP adapter understands JSON, status codes, headers, and error schemas. The domain understands `Enrollment`, valid values, and state transitions.

### Where Responsibilities Sit

| Transformation | Where does it go? | Why? |
| --- | --- | --- |
| JSON body → command | HTTP inbound adapter | Belongs to protocol |
| Authenticated identity → actor | HTTP/CLI inbound adapter | Belongs to trust boundary |
| Command → entity/value object | Application + domain factory | Belongs to domain behavior |
| ORM row → entity | Persistence adapter calling `restore` | Domain does not know ORM |
| Entity → SQL values | Persistence adapter | Domain does not know schema |
| Application result → HTTP response | Presenter/HTTP adapter | Domain does not know status codes |
| Application result → CLI text | CLI adapter | Different channel, same meaning |
| Domain event → integration message | Message adapter | Keeps broker schema/version outside |

### 19.1. Do Not Serialize Entities Directly

An entity holds private fields, invariants, and behavior; `JSON.stringify(entity)` is not a stable public contract. Presenters should pick needed facts from application results, while persistence mappers use verified snapshots.

### 19.2. Do Not Use Database Rows as Application DTOs

If the application reads `row.student_id`, `row.version_col`, or `row.metadata_jsonb`, it is coupled to adapter representation. The adapter should return `LoadedEnrollment` with a valid entity and version per the contract.

### 19.3. Nulls, Missing Fields, and Unknown Enums

Adapters must distinguish:

- Business-meaningful `NULL`, such as `activatedAtMs = null` while pending.
- Missing fields caused by a query failing to select all columns.
- Unknown enums from legacy data or failed migrations.
- Timestamp unit mismatches (seconds vs. milliseconds).

Do not "patch over" issues with fake defaults and hand a seemingly valid entity to the application. To support legacy schemas, build migrations or compatibility mappers with explicit policies.

## 20. Performance Trade-Offs Without Breaking Contracts

Two adapters do not need identical latencies, query counts, or caching strategies. **Semantic** substitutability does not require identical algorithms or performance profiles.

However, operational factors still affect correctness goals:

- **Timeouts:** how slow may `findById` be before failing?
- **Data freshness:** are lagging read replicas acceptable when the use case needs the latest version?
- **Consistency:** could a stale cache cause `createOnce` or `approveIfVersionMatches` to return wrong outcomes?
- **Pagination:** does a `list...` port define stable ordering, cursors, and snapshot consistency?
- **Backpressure:** does the adapter bound connections and concurrent requests?
- **Availability:** if data is temporarily unreadable, is the error `unavailable` or `not-found`?

A cached adapter may serve stale records for a **preview screen** if the contract permits eventual consistency; that same cache may be unfit for an **approval command** requiring an exact version.

Therefore, state **acceptable consistency and latency levels** in the contract or corresponding SLOs. Never hide behavior-altering differences behind an "interchangeable" promise.

## 21. Security and Observability Must Still Respect Boundaries

### 21.1. Security

Inbound adapters obtain identity from verified tokens/sessions. Use cases enforce authorization for the action; outbound adapters operate with least-privilege infrastructure permissions to read/write data.

When switching from REST to CLI, never drop `actorId` and bypass `ApproverAccess` just because the CLI runs internally. When switching from PostgreSQL to an external API, never place secrets/credentials into domain entities or output DTOs.

Returning more data from an adapter than the contract requires is also dangerous: it can expose audit fields, internal tokens, or PII. Return only the data the port/use case actually needs.

### 21.2. Observability

Adapters may add:

- Query timing logs and technical outcomes.
- Latency/error rate, retry count, and connection pool metrics.
- Trace spans for HTTP/SQL.
- Correlation IDs for troubleshooting.

Do not let the domain depend directly on loggers or tracing SDKs. If correlation IDs are needed, decide whether they belong in an **application context** or telemetry infrastructure rather than turning business input commands into bloated dependency-carrying context objects.

### 21.3. Unified Error Policies

When swapping drivers, low-level error codes may change while callers still observe the same outcome kinds: `created`, `already-exists`, `conflict`, `not-found`, or a classified infrastructure failure. Metrics can record the underlying concrete error without leaking driver-specific errors to the domain.

## 22. A Multi-Layered Testing Strategy

~~~mermaid
flowchart TD
    A["Unit tests<br/>Entity + domain policy"] --> B["Use case tests<br/>Fake port"]
    B --> C["Shared port contract tests<br/>Memory & PostgreSQL"]
    C --> D["Adapter integration tests<br/>Real DB, parallel connections"]
    D --> E["HTTP / CLI integration tests"]
    E --> F["Architecture tests<br/>Dependency Rule"]
~~~

This diagram shows complementary test layers, not a mandatory single execution order.

| Test kind | What it proves | What it does NOT prove |
| --- | --- | --- |
| Domain unit | Invariants, guards, transitions | SQL transactions |
| Use case + fake port | Orchestration, authorization, result branches | Real adapter obeys port |
| Shared port contract suite | Both implementations produce same outcomes across test cases | Unmodeled edge failures |
| PostgreSQL integration | Unique index, transactions, DB mapping, version checks | Correct UI mapping |
| HTTP/CLI integration | Request → command → result → response | All concurrency cases |
| Fault injection | Timeouts, retries, unknown commit results | Every unforeseen failure mode |
| Architecture test | No imports from core into adapters | Runtime atomicity |

### 22.1. Architecture Tests for Dependency Direction

Imports like these should be blocked:

~~~typescript
// Wrong in application:
import { PostgresEnrollmentStore } from "../../adapters/postgres/...";

// Wrong in domain:
import { PrismaClient } from "@prisma/client";
~~~

These imports are appropriate:

~~~typescript
// Application:
import type { EnrollmentStore } from "../ports/enrollment-store";

// Adapter:
import type { EnrollmentStore } from
  "../../application/ports/enrollment-store";
~~~

An import-graph or lint rule can forbid **domain/application → adapters/framework**, even if actual directory layouts differ from the examples.

### 22.2. Re-Run Contract Tests When Upgrading Libraries

When upgrading a PostgreSQL driver, ORM, or external API SDK, timestamp mapping, `BIGINT` handling, error codes, and transaction semantics can change. Re-running the **contract suite** and integration tests catches regressions that use case unit tests miss.

## 23. Common Anti-Patterns

| Anti-pattern | Why is it NOT interchangeable? | Improvement |
| --- | --- | --- |
| Use case calls `new PostgresRepository()` | Core imports concrete implementation | Inject port from composition root |
| Port accepts `Prisma.Model` | Tied to ORM schema | Use domain entities/application data |
| Port returns `AxiosResponse` | Callers must understand SDK/protocol | Return domain-meaningful outcomes |
| `save(any): boolean` | Does not distinguish duplicate/conflict/commit | Narrow contracts, discriminated unions |
| Memory adapter allows duplicate creation under concurrency | Breaks semantics | Atomic check and update in appropriate scope |
| REST adapter does unconditional GET then POST | Race condition across requests | Provider conditional create/idempotency or redesign workflow |
| Dropping version check when switching DB | Lost updates | Conditional update + integration tests |
| Treating every unique violation as `already-exists` | Conflates business key with primary ID | Classify constraint and look up exact record |
| Treating timeouts as `not-found` | Turns system failures into false business facts | Error taxonomy / unknown outcome |
| Adapter transitions `PENDING → ACTIVE` on load | Hides policy inside mapping | Domain transitions, strict `restore` |
| Two adapters use different time units | Same input yields different outcomes | Specify milliseconds/UTC in contract |
| InMemory returns internal mutable object | Callers corrupt state via getters | Clone/use immutable domain entities |
| Fakes only return happy paths | Use case misses conflict handling | Test negative cases, shared contract suite |
| Overly broad adapter covering every API | Port affected by every provider change | Design ports per use case needs |
| Adapter only works on a single connection | Fails in multi-process production | Concurrency integration tests, DB constraints |
| Selecting adapter with `if` inside use case | Pulls config/infrastructure into application | Composition root |
| Sharing an interface whose actual semantics differ | "Type compatibility" hides behavioral violations | Split ports or model explicit limitations |
| SQL duplicates domain rules inconsistently | Two diverging decision makers | DB enforces structural invariants; domain holds rich policy |
| Returning `created` when merely enqueued | Postcondition overstated | Use `accepted/queued` outcomes where appropriate |

## 24. Refactoring Workflow from an Infrastructure-Coupled Class

A legacy system might have:

~~~typescript
class EnrollmentService {
  constructor(private readonly prisma: PrismaClient) {}

  async approve(id: string) {
    const row = await this.prisma.enrollment.findUnique({ where: { id } });
    if (!row) return false;

    await this.prisma.enrollment.update({
      where: { id },
      data: { status: "ACTIVE" }
    });

    return true;
  }
}
~~~

Design flaws:

- Application calls ORM directly.
- No domain guard: `ACTIVE` can be approved again.
- No version check: concurrent updates can overwrite state.
- `boolean` discards error, conflict, and missing semantics.
- No contract enabling substitution with an in-memory or REST adapter.

### Step-by-Step Refactoring

1. **Document current and required guarantees.** Specify source states, outcomes, and concurrency rather than blindly copying CRUD.
2. **Create entities/value objects enforcing invariants.** Move `PENDING → ACTIVE` into the domain.
3. **Define application-side ports.** `findById` and `approveIfVersionMatches` state exact needs.
4. **Write the use case against the ports.** Keep it independent of databases and frameworks.
5. **Move row ↔ entity mapping into the persistence adapter.**
6. **Implement the legacy adapter against the port**, adding conditional updates and required constraints.
7. **Create a shared contract suite** for outcomes, versions, duplicates, and forbidden transitions.
8. **Write an in-memory adapter** passing the same suite to prove the contract can be implemented independently.
9. **Wire via the composition root**, with no driver branches inside the use case.
10. **Run integration/concurrency tests against a real database.**
11. **Migrate entry points gradually** to the new use case while preserving API/public behavior.
12. **Remove old direct ORM paths** once verified that no callers bypass domain guards.

An adapter with less code is not automatically better. What matters is **placing responsibilities in the right spots and keeping postconditions intact**.

## 25. Applied Exercises

### Exercise 1 — Same Interface, Different Semantics

Two classes both implement `createOnce`. Class A uses a unique constraint; Class B performs `find → insert` via two unconditional HTTP calls. Can B be called a full replacement for A?

**Hint:** No under concurrency. Method signatures match, yet the uniqueness postcondition is unprotected.

### Exercise 2 — Forgotten Version Check

A new adapter implements `approveIfVersionMatches` with SQL using only `WHERE enrollment_id = $1`. What happens when two administrators load version 3 simultaneously?

**Hint:** Both can succeed or overwrite each other, violating conflict semantics. Add version and state guards to the update predicate.

### Exercise 3 — Returning ORM Rows Instead of Entities

`PostgresEnrollmentStore.findById` returns `Prisma.Enrollment` with `status_code = "P"`, while memory returns `Enrollment` with `status = "PENDING"`.

**Hint:** The PostgreSQL adapter must map and restore into domain entities instead of forcing use cases to know DB status codes.

### Exercise 4 — Business Key vs. Primary ID Collisions

Two requests have different `enrollmentId` values yet share `studentId/courseId`. What should the second request receive? What if two IDs collide for different learners?

**Hint:** The first case returns `already-exists` with the original record. The second is an ID collision/data violation error, not an existing enrollment for that learner.

### Exercise 5 — Timeout After Commit

An adapter finishes writing but loses connection before returning a response; the caller retries. Can it immediately return `not-found`?

**Hint:** No. Commit outcome may be uncertain; look up by business/idempotency key or apply a proper verification strategy.

### Exercise 6 — Shared Test Across Two Adapters

Write a contract test that both in-memory and PostgreSQL must pass proving `already-exists` does not alter `submittedAtMs`.

**Hint:** Create first at 1000, attempt creation with a different ID at 2000, compare ID/time/version of the returned record and `findById`.

### Exercise 7 — Adding an HTTP Provider

A third-party service supports only eventual consistency, with no ETags or atomic create. The team wants to plug it into `EnrollmentStore` for production.

**Hint:** Verify whether missing semantics can be supplied; if not, design a port/workflow with pending states or explicitly adjust business requirements.

### Exercise 8 — Swapping Input Adapters

A REST controller and a CLI both call `ApproveEnrollment`. Should the use case return HTTP 403 so the CLI can easily understand the error?

**Hint:** No. The use case returns `not-authorized`; HTTP maps it to 403, while CLI maps it to an appropriate message/exit code.

### Exercise 9 — In-Memory Adapter in Production

A service runs three Node.js containers, each with its own `InMemoryEnrollmentStore`. Does the system preserve the "one enrollment only" rule?

**Hint:** No, because state is not shared. Use persistence/coordinators guaranteeing cross-process invariants or explicitly state environment limits; never call memory a production replacement.

### Exercise 10 — Defining "Created"

A new adapter moves enrollment writes to a queue and returns `created` immediately upon publishing the message. What is wrong?

**Hint:** `created` in the contract means the record is committed. Queue acceptance does not mean a worker processed it; change semantics to `accepted-for-processing` if business rules permit.

## 26. Checklist for Reviewing Adapter Substitutability

Before switching from adapter A to adapter B, check:

- **Port owned by the inside?** Do application/domain avoid importing implementations?
- **Operations named in business terms?** Not copying SDK `findUnique`, `query`, `post`?
- **Preconditions identical?** Does the new adapter introduce hidden data or permission demands?
- **Postconditions identical?** Do `created`, `already-exists`, `approved`, and `conflict` share consistent meanings?
- **Not-found distinct from system errors?** Are timeouts prevented from becoming `null`?
- **Valid entities?** Does readback data pass through domain factories/`restore`?
- **Correct business key?** Same uniqueness policy, not confused with primary keys?
- **Correct versioning?** Checked atomically, incremented once, unchanged on conflict?
- **Correct concurrency?** Tested with multiple connections/processes matching the runtime environment?
- **Correct transactions?** Are steps that must succeed together protected?
- **Clear idempotency?** Do retries avoid duplicate records/events or fake successes?
- **Consistent time/units?** No milliseconds/seconds, timezone, or 64-bit integer mismatches?
- **Separated DTOs?** No ORM/HTTP types leaking into ports?
- **Normalized errors?** Are domain/application unaware of driver-specific errors?
- **Security?** No skipped authentication/authorization when swapping inbound adapters; no secret/PII leaks?
- **Observability?** Error and latency metrics/logs without introducing SDKs into the domain?
- **Shared contract suite?** Same tests executed across every implementation?
- **Real integration tests?** Unique indexes, versions, and transactions verified against real infrastructure?
- **Clean composition root?** Implementations chosen in bootstrap, not in use cases?
- **Migration/rollback plan?** Database swaps verify data integrity and deployment environments?

You do not need an interface for every tiny helper. **Create a port when you need to stabilize a boundary and when a contract carries real meaning for the inside.**

## 27. Summary

**Adapters are interchangeable when the use case cannot tell them apart regarding the business commitments declared by the port.** Matching `implements` signatures are only the starting point; you must also preserve outcomes, invariants, restored data, versions, uniqueness, errors, and consistency under real operational conditions.

In Clean Architecture:

- **Domain** holds policies and valid states.
- **Use cases** orchestrate goals and call ports in business language.
- **Ports** describe capabilities and guarantees needed by the inside.
- **Adapters** map representations and implement those guarantees using databases, HTTP, queues, or suitable technologies.
- **The composition root** selects and wires concrete adapters without moving that choice into use cases.
- **Contract tests and integration tests** verify that swapping implementations preserves behavior.

The goal is not to erase all technological differences, but to **prevent those differences from silently altering business policy**. When an adapter cannot meet an important postcondition, strengthen the mechanism or revise the contract transparently rather than hiding violations behind an identical interface.
