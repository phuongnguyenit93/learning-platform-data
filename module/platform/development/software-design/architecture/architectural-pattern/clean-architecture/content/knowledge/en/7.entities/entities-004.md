# Protecting Invariants on Creation and State Transitions

## 1. Why Must an Entity Protect Its Own Valid State?

Suppose a learning platform has an **Enrollment** object representing a course enrollment. A learner submits an enrollment request, an administrator approves it, and the system records completion when the learner meets requirements. If any piece of code can assign `enrollment.status = "COMPLETED"`, the system can easily end up with "completed" records lacking evidence or never even approved.

To solve this problem, an entity in **Clean Architecture** is not merely a bag of data fields. An entity is responsible for **protecting what must always remain true in the business domain** (invariants) when the object is created, restored from storage, and modified through business behaviors.

Some failure scenarios:

- An API creates an `Enrollment` with an empty `studentId`, yet execution proceeds all the way to persistence.
- A repository loads a row from the database with `status = "COMPLETED"` but missing a completion timestamp.
- A use case accidentally allows completion while the enrollment is still `PENDING`.
- A method starts mutating state before discovering that the completion evidence is invalid, leaving the object in a half-updated state.
- Two requests load the same valid state concurrently and then overwrite each other's results.

This lesson belongs to the **Entities** chapter, in a module applying Clean Architecture to separate business policy from the UI, database, and framework under the **Dependency Rule**. The objective is to design entities that express invariants, use factories and guarded behaviors, coordinate use cases with ports/adapters, and test failure paths so the business core cannot be corrupted.

After this lesson, you will be able to:

1. Formulate invariants as testable conditions.
2. Prevent creating or restoring an entity in an invalid state.
3. Control state transitions via named behaviors and guards.
4. Ensure a rejected operation never partially mutates the object.
5. Distinguish in-memory invariant protection from database write consistency.
6. Recognize the limits of `private`, `readonly`, DTOs, and type checking when data arrives from the outside.

## 2. What Exactly Is an Invariant?

An **invariant** is a condition that must hold true for every valid state an entity exposes through its public API. For any business operation, we expect:

- **Before the operation:** the entity is in a valid state.
- **If the operation succeeds:** the new state is also valid.
- **If the operation is rejected:** the entity remains in a valid state, and ideally **unchanged**.

For example, for an enrollment:

- Enrollment ID, student ID, and course ID must have valid values.
- Status must belong only to the recognized set.
- `COMPLETED` status must have a completion timestamp and a non-empty evidence ID.
- If `COMPLETED`, the completion timestamp must not precede the activation timestamp.
- Only an `ACTIVE` enrollment may transition to `COMPLETED`.

Distinguish the last two categories of rules:

| Concept | What Is Protected | Example |
| --- | --- | --- |
| **State invariant** | Is a snapshot internally valid? | `COMPLETED` always has `completedAtMs` and `evidenceId`. |
| **Behavior guard** | Is this transition allowed right now? | `complete()` runs only when `ACTIVE`. |
| **Cross-record rule** | Do multiple entities satisfy a shared constraint? | Do not create duplicate enrollments for the same learner–course pair. |
| **Point-in-time rule** | Does a condition hold at a specific moment? | The course is still open for registration at decision time. |

**An invariant does not mean a field can never change.** Status can move from `PENDING` to `ACTIVE`; it is the conditions keeping both before and after states valid that must hold.

### Invariants vs. Interface Validation

A controller can verify that an HTTP body contains required fields, while value objects or entities enforce domain rules. For example:

- "`studentId` is a string in JSON" is a request-shape check.
- "The entity must have a non-empty learner identity" is an invariant.
- "The learner has completed all required lessons" is a business policy requiring trustworthy data.
- "Return HTTP 409 for a forbidden transition" is an adapter-level error representation decision.

Even when adapters validate input, the entity still needs to enforce its core conditions because the entity may be invoked from a CLI, background job, test, or another inbound adapter.

## 3. Choosing the Scope and Timing When an Invariant Applies

Before coding, know **where and when a rule must hold**. Not every condition true at entity creation must stay true throughout its entire lifecycle.

For example: "The course is open when the learner submits a request" is a **guard at enrollment creation**. After enrollment succeeds, the course may close while the prior enrollment remains valid. Turning that guard into an invariant "every enrollment must reference an open course" would make the system contradict itself every time a course closes.

Rules by scope:

| Scope | Question | Example |
| --- | --- | --- |
| **Within a value object** | Which values are accepted? | `EnrollmentId` cannot be a blank string. |
| **Within an entity** | Which states are always valid? | `COMPLETED` contains all required metadata. |
| **Across attributes** | How do fields depend on one another? | `completedAtMs >= activatedAtMs`. |
| **At a transition** | When is change allowed? | Only `PENDING` may call `approve()`. |
| **Within an aggregate** | Which objects must stay consistent together? | Reserving a seat and updating remaining seat count. |
| **Across multiple records** | Is uniqueness or a resource cap required? | At most one enrollment per learner–course pair. |
| **At a business timestamp** | Which cutoff moment applies? | Enrollment deadline evaluated at the time the system receives/accepts the request. |

An entity can directly protect **only the facts it actually owns or receives as trustworthy input**. It cannot know how many other enrollments exist in the database without querying; upholding cross-record invariants requires storage contracts, transactions, or suitable consistency mechanisms.

## 4. Define the Contract Before Coding the Entity

To focus on initialization and state transitions, assume the business team has confirmed the following illustrative workflow:

- An enrollment is created with non-blank `id`, `studentId`, and `courseId`.
- A new enrollment starts in `PENDING` with a submission timestamp.
- Approval transitions only `PENDING → ACTIVE`.
- Cancellation is permitted from `PENDING` or `ACTIVE`, and requires a reason.
- Completion transitions only `ACTIVE → COMPLETED`, requiring a valid timestamp and completion evidence ID.
- `CANCELLED` and `COMPLETED` are terminal states in this version.
- Timestamps must be valid and must not move backward along the enrollment lifecycle.

These rules serve this example and are **not assumed true for every learning platform**. Another product might allow re-enrollment, reinstatement, rejection, or refunds. Those cases require analyzing and adding corresponding commands, states, and guards.

### Transition Table

| Current State | Command | Next State | Minimum Guards |
| --- | --- | --- | --- |
| No entity yet | `open` | `PENDING` | Valid IDs; valid submission timestamp |
| `PENDING` | `approve` | `ACTIVE` | Approval timestamp ≥ submission timestamp |
| `PENDING` | `cancel` | `CANCELLED` | Non-blank reason; cancellation timestamp ≥ submission timestamp |
| `ACTIVE` | `cancel` | `CANCELLED` | Non-blank reason; cancellation timestamp ≥ approval timestamp |
| `ACTIVE` | `complete` | `COMPLETED` | Valid evidence; completion timestamp ≥ approval timestamp |
| `CANCELLED` or `COMPLETED` | Any of the above commands | Unchanged | Transition rejected |

In this model, **every transition not listed in the table is forbidden**.

~~~mermaid
stateDiagram-v2
    [*] --> PENDING: open [valid IDs/time]
    PENDING --> ACTIVE: approve [valid time]
    PENDING --> CANCELLED: cancel [valid reason]
    ACTIVE --> CANCELLED: cancel [valid reason]
    ACTIVE --> COMPLETED: complete [valid evidence]
    CANCELLED --> [*]
    COMPLETED --> [*]
~~~

The diagram only shows valid paths. It does not replace invariant specifications, input validation, or tests for forbidden paths.

## 5. Three Entry Points That Must Be Protected

An entity can enter memory via multiple paths, not just fresh user creation.

### 5.1. Creation from a Business Action

A factory like `Enrollment.open(...)` permits creating only the initial valid state. Callers cannot assign `status = "COMPLETED"` themselves.

If input data is invalid, the factory must **refuse creation** rather than returning a half-valid object and hoping the use case fixes it later.

### 5.2. Restoring Persisted Data (Rehydration)

A repository reads records from a database or old snapshot. That data may be corrupted, written by an earlier software version, imported from another system, or edited outside the domain.

Therefore, a restoration factory like `Enrollment.restore(raw)` must check **the same set of invariants**, returning an entity only when the snapshot is valid. TypeScript typing something as `EnrollmentSnapshot` does not turn runtime JSON into verified data.

### 5.3. Mutation Through Business Behavior

Methods like `approve()` or `complete()` must validate the source state and required arguments **before committing the new state inside the entity**.

Do not expose a public `setStatus(...)` setter or return references to an internal object that external code could mutate directly.

~~~mermaid
flowchart TD
    A["Creation input"] --> V["Check invariants"]
    R["Snapshot from persistence"] --> V
    V -->|"valid"| E["Valid Enrollment"]
    V -->|"invalid"| X["Domain error, no entity created"]
    E --> C["Business command"]
    C --> G{"Guard and new state valid?"}
    G -->|"Yes"| N["Commit new state in entity"]
    G -->|"No"| F["Return error, keep old state"]
~~~

## 6. TypeScript Example: An Entity That Cannot Be Arbitrarily Mutated

The example below uses a **discriminated union** for state. Each variant carries its required fields rather than having a single object full of `null` or `undefined` fields whose applicability is unclear.

### 6.1. State Model and Domain Error

~~~typescript
// domain/enrollment.ts
export type EnrollmentState =
  | {
      kind: "PENDING";
      requestedAtMs: number;
    }
  | {
      kind: "ACTIVE";
      requestedAtMs: number;
      activatedAtMs: number;
    }
  | {
      kind: "CANCELLED";
      requestedAtMs: number;
      activatedAtMs: number | null;
      cancelledAtMs: number;
      reason: string;
    }
  | {
      kind: "COMPLETED";
      requestedAtMs: number;
      activatedAtMs: number;
      completedAtMs: number;
      evidenceId: string;
    };

export type EnrollmentSnapshot = {
  id: string;
  studentId: string;
  courseId: string;
  state: EnrollmentState;
};

export type EnrollmentErrorCode =
  | "INVALID_IDENTITY"
  | "INVALID_TIME"
  | "INVALID_STATE"
  | "INVALID_REASON"
  | "INVALID_EVIDENCE"
  | "INVALID_TRANSITION";

export class EnrollmentRuleError extends Error {
  constructor(public readonly code: EnrollmentErrorCode) {
    super(code);
    this.name = "EnrollmentRuleError";
  }
}
~~~

A `COMPLETED` snapshot simultaneously requires `activatedAtMs`, `completedAtMs`, and `evidenceId`. However, **union types only check TypeScript code at compile time**. JSON payloads, ORM data, or values cast via `as any` can still be malformed. Hence runtime validation at the entity's entry points is essential.

### 6.2. Validation and Snapshot Normalization Functions

~~~typescript
// domain/enrollment.ts (continued)
function invalid(code: EnrollmentErrorCode): never {
  throw new EnrollmentRuleError(code);
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" &&
    value !== null &&
    !Array.isArray(value);
}

function nonBlank(
  value: unknown,
  code: EnrollmentErrorCode
): string {
  if (typeof value !== "string" || value.trim().length === 0) {
    invalid(code);
  }
  return value;
}

function timestamp(value: unknown): number {
  // Unix milliseconds; reject NaN, Infinity, negative numbers, or decimals.
  if (
    typeof value !== "number" ||
    !Number.isSafeInteger(value) ||
    value < 0
  ) {
    invalid("INVALID_TIME");
  }
  return value;
}

function stateFrom(raw: unknown): EnrollmentState {
  if (!isRecord(raw)) invalid("INVALID_STATE");

  const requestedAtMs = timestamp(raw.requestedAtMs);

  switch (raw.kind) {
    case "PENDING":
      return { kind: "PENDING", requestedAtMs };

    case "ACTIVE": {
      const activatedAtMs = timestamp(raw.activatedAtMs);
      if (activatedAtMs < requestedAtMs) invalid("INVALID_TIME");
      return { kind: "ACTIVE", requestedAtMs, activatedAtMs };
    }

    case "CANCELLED": {
      const cancelledAtMs = timestamp(raw.cancelledAtMs);
      const activatedAtMs = raw.activatedAtMs === null
        ? null
        : timestamp(raw.activatedAtMs);

      nonBlank(raw.reason, "INVALID_REASON");

      if (
        cancelledAtMs < requestedAtMs ||
        (activatedAtMs !== null &&
          (activatedAtMs < requestedAtMs ||
            cancelledAtMs < activatedAtMs))
      ) {
        invalid("INVALID_TIME");
      }

      return {
        kind: "CANCELLED",
        requestedAtMs,
        activatedAtMs,
        cancelledAtMs,
        reason: raw.reason as string
      };
    }

    case "COMPLETED": {
      const activatedAtMs = timestamp(raw.activatedAtMs);
      const completedAtMs = timestamp(raw.completedAtMs);
      const evidenceId = nonBlank(raw.evidenceId, "INVALID_EVIDENCE");

      if (
        activatedAtMs < requestedAtMs ||
        completedAtMs < activatedAtMs
      ) {
        invalid("INVALID_TIME");
      }

      return {
        kind: "COMPLETED",
        requestedAtMs,
        activatedAtMs,
        completedAtMs,
        evidenceId
      };
    }

    default:
      return invalid("INVALID_STATE");
  }
}
~~~

`stateFrom` plays two roles:

1. **Runtime validation:** verifies state validity and ordering between timestamps.
2. **Creates a validated copy:** retains only the fields belonging to the valid variant, keeping no references to the adapter's input object.

In this example, extra unknown properties on input data are ignored when building the new state. If a system requires strict schema checking, extra properties can be rejected in the adapter or snapshot parser; that choice should be consistent to ensure backward compatibility with old data.

### 6.3. Private Constructor, Creation Factory, and Safe `restore`

~~~typescript
// domain/enrollment.ts (continued)
export class Enrollment {
  #state: EnrollmentState;

  private constructor(
    public readonly id: string,
    public readonly studentId: string,
    public readonly courseId: string,
    initialState: EnrollmentState
  ) {
    nonBlank(id, "INVALID_IDENTITY");
    nonBlank(studentId, "INVALID_IDENTITY");
    nonBlank(courseId, "INVALID_IDENTITY");

    // Re-validate even when the caller passed an EnrollmentState-typed value.
    this.#state = stateFrom(initialState);

    // Freeze public own properties at runtime;
    // private field #state can still be reassigned inside methods.
    Object.freeze(this);
  }

  static open(
    id: string,
    studentId: string,
    courseId: string,
    requestedAtMs: number
  ): Enrollment {
    return new Enrollment(id, studentId, courseId, {
      kind: "PENDING",
      requestedAtMs: timestamp(requestedAtMs)
    });
  }

  static restore(raw: unknown): Enrollment {
    if (!isRecord(raw)) invalid("INVALID_STATE");

    const id = nonBlank(raw.id, "INVALID_IDENTITY");
    const studentId = nonBlank(raw.studentId, "INVALID_IDENTITY");
    const courseId = nonBlank(raw.courseId, "INVALID_IDENTITY");
    const state = stateFrom(raw.state);

    return new Enrollment(id, studentId, courseId, state);
  }

  get status(): EnrollmentState["kind"] {
    return this.#state.kind;
  }

  snapshot(): EnrollmentSnapshot {
    return {
      id: this.id,
      studentId: this.studentId,
      courseId: this.courseId,
      // All fields in state are primitives => shallow clone suffices.
      state: { ...this.#state }
    };
  }

  // State transition behaviors are defined in the next section.
}
~~~

With this design:

- `private constructor` restricts arbitrary constructor calls at the TypeScript level.
- `#state` is a **JavaScript runtime private field**; callers cannot obtain a reference to assign an arbitrary state through public properties.
- `Object.freeze(this)` prevents public properties such as `id`, `studentId`, and `courseId` from being reassigned in standard JavaScript runtimes. `Object.freeze` does not freeze the contents of private field `#state`; methods can still update it.
- `restore(raw: unknown)` distrusts incoming data types and reconstructs state from validated values.
- `snapshot()` returns a **copy** made of primitives, so mutating the snapshot does not alter the entity.

**Note:** `Object.freeze` only freezes direct own properties; if state holds deeply nested objects, arrays, `Date`, or `Map`, design appropriate copying/immutability. For a typical entity, prefer immutable value objects and never return mutable references.

## 7. Protecting Invariants During State Transitions

Two critical requirements when implementing business methods:

1. Accept only valid source states and valid inputs.
2. **Build the complete next state first before assigning**, never mutating attributes piecemeal so an error could leave the object half-changed.

### 7.1. Approve

~~~typescript
// Inside class Enrollment
approve(activatedAtMs: number): void {
  const current = this.#state;

  if (current.kind !== "PENDING") {
    invalid("INVALID_TRANSITION");
  }

  const next = stateFrom({
    kind: "ACTIVE",
    requestedAtMs: current.requestedAtMs,
    activatedAtMs
  });

  this.#state = next; // Commit only after all conditions pass.
}
~~~

If the approval timestamp is earlier than the request timestamp, `stateFrom` throws and `#state` remains `PENDING`. There is no step assigning `kind = "ACTIVE"` before checking the timestamp.

### 7.2. Cancel

~~~typescript
// Inside class Enrollment
cancel(cancelledAtMs: number, reason: string): void {
  const current = this.#state;

  if (current.kind !== "PENDING" && current.kind !== "ACTIVE") {
    invalid("INVALID_TRANSITION");
  }

  const next = stateFrom({
    kind: "CANCELLED",
    requestedAtMs: current.requestedAtMs,
    activatedAtMs:
      current.kind === "ACTIVE" ? current.activatedAtMs : null,
    cancelledAtMs,
    reason
  });

  this.#state = next;
}
~~~

An `ACTIVE` enrollment preserves its approval timestamp when transitioning to `CANCELLED`; an enrollment cancelled from `PENDING` has `activatedAtMs = null`. The contract is explicitly declared, avoiding contradictory data combinations.

### 7.3. Complete

~~~typescript
// Inside class Enrollment
complete(completedAtMs: number, evidenceId: string): void {
  const current = this.#state;

  if (current.kind !== "ACTIVE") {
    invalid("INVALID_TRANSITION");
  }

  const next = stateFrom({
    kind: "COMPLETED",
    requestedAtMs: current.requestedAtMs,
    activatedAtMs: current.activatedAtMs,
    completedAtMs,
    evidenceId
  });

  this.#state = next;
}
~~~

The method protects the **shape and internal consistency** of state: only `ACTIVE` may complete, with a non-blank evidence ID and valid timestamps. Yet a non-blank `evidenceId` **does not prove the learner actually satisfied requirements**. The use case must fetch trustworthy evidence through a port and a domain policy must evaluate the conditions before calling `complete`. In a stricter model, you can use a `VerifiedCompletionEvidence` value object constructed only by a verification policy.

### 7.4. Why Build the New State First and Assign Once?

Risky style:

~~~typescript
completeUnsafe(evidenceId: string, nowMs: number): void {
  this.state.kind = "COMPLETED"; // Already partially mutated.
  verifyEvidence(evidenceId);   // Might throw.
  this.state.completedAtMs = nowMs;
}
~~~

If `verifyEvidence` throws, the entity is already in `COMPLETED` status while missing metadata. Even if the database has not persisted it, another caller holding this object could observe invalid state.

Safe approach: **validate all inputs, construct a valid result, and commit once**. With synchronous operations as shown, if a condition fails the object does not change. With `await` behaviors, avoid holding partial mutable state across await points; ideally external fetching happens in the use case, while the domain transition is a pure decision on already-fetched data.

## 8. Proving with Before-and-After Examples

Several cases show invariants holding across all three entry points:

| Scenario | Expected Outcome | Why? |
| --- | --- | --- |
| `Enrollment.open("", "s-1", "c-1", 1000)` | Throws `INVALID_IDENTITY`, returns no entity | Blank identity |
| `Enrollment.open("e-1", "s-1", "c-1", NaN)` | Throws `INVALID_TIME`, returns no entity | Invalid timestamp |
| `restore` a `COMPLETED` snapshot missing `evidenceId` | Throws `INVALID_EVIDENCE` | Stored state violates invariant |
| `approve(900)` when `requestedAtMs = 1000` | Throws `INVALID_TIME`, stays `PENDING` | Timestamp moves backward |
| `complete(2000, "proof-1")` when `PENDING` | Throws `INVALID_TRANSITION`, stays `PENDING` | Forbidden transition |
| `cancel(2200, "")` when `ACTIVE` | Throws `INVALID_REASON`, stays `ACTIVE` | Cancellation reason required |
| Valid `approve(1500)` from `PENDING` | Transitions to `ACTIVE` | Guard passes and new state is valid |
| `complete(2000, "proof-1")` from `ACTIVE` | Transitions to `COMPLETED` | Valid timestamp and evidence ID |

A complete design also defines **repeated-command semantics**. For example, calling `approve()` a second time when already `ACTIVE` is rejected here; that is an intentional choice. If the API needs idempotency for retries, the application layer can check an idempotency key and return the prior transaction outcome instead of weakening entity guards.

## 9. Testing Constructors, `restore`, and State Transitions

For invariants, **negative tests** are at least as valuable as happy paths. They prove invalid data paths are genuinely blocked.

### 9.1. Testing Creation

~~~typescript
import { strict as assert } from "node:assert";
import {
  Enrollment,
  EnrollmentRuleError
} from "../domain/enrollment";

assert.throws(
  () => Enrollment.open("", "student-1", "course-1", 1000),
  (error: unknown) =>
    error instanceof EnrollmentRuleError &&
    error.code === "INVALID_IDENTITY"
);

assert.throws(
  () => Enrollment.open("enr-1", "student-1", "course-1", Number.NaN),
  (error: unknown) =>
    error instanceof EnrollmentRuleError &&
    error.code === "INVALID_TIME"
);

const created = Enrollment.open(
  "enr-1", "student-1", "course-1", 1000
);

assert.equal(created.status, "PENDING");
assert.equal(created.snapshot().state.kind, "PENDING");
~~~

### 9.2. Testing `restore` with Invalid Data

~~~typescript
assert.throws(
  () => Enrollment.restore({
    id: "enr-1",
    studentId: "student-1",
    courseId: "course-1",
    state: {
      kind: "COMPLETED",
      requestedAtMs: 1000,
      activatedAtMs: 1200,
      completedAtMs: 1800
      // Missing evidenceId.
    }
  }),
  (error: unknown) =>
    error instanceof EnrollmentRuleError &&
    error.code === "INVALID_EVIDENCE"
);
~~~

Similarly, test snapshots with unknown `kind`, negative timestamps, completion before activation, blank cancellation reason, or non-object state.

### 9.3. Testing Zero Mutation Upon Rejection

~~~typescript
const enrollment = Enrollment.open(
  "enr-2", "student-1", "course-1", 1000
);

const before = enrollment.snapshot();

assert.throws(
  () => enrollment.approve(999),
  (error: unknown) =>
    error instanceof EnrollmentRuleError &&
    error.code === "INVALID_TIME"
);

assert.deepEqual(enrollment.snapshot(), before);

enrollment.approve(1200);
const active = enrollment.snapshot();

assert.throws(
  () => enrollment.complete(1400, "  "),
  (error: unknown) =>
    error instanceof EnrollmentRuleError &&
    error.code === "INVALID_EVIDENCE"
);

assert.deepEqual(enrollment.snapshot(), active);
~~~

Both `deepEqual` assertions verify that **the entire snapshot remained unchanged**, rather than checking only the `status` field.

### 9.4. Testing Against State Leakage

~~~typescript
const enrollment = Enrollment.open(
  "enr-3", "student-2", "course-1", 1000
);

const externalSnapshot = enrollment.snapshot();
externalSnapshot.state = {
  kind: "COMPLETED",
  requestedAtMs: 1000,
  activatedAtMs: 1200,
  completedAtMs: 1300,
  evidenceId: "fake"
};

// Only the external snapshot changed; the actual entity remains PENDING.
assert.equal(enrollment.status, "PENDING");

// On restore, the snapshot must be validated and copied again.
const restored = Enrollment.restore(enrollment.snapshot());
assert.equal(restored.status, "PENDING");
~~~

Here, the `state` property on the snapshot was replaced with an entirely different object. The entity stays safe because `snapshot()` returns fresh data and grants no access to private field `#state`.

### 9.5. State Matrix Testing

A solid test suite covers **source states × commands** from the transition table. For each case:

1. Construct a fresh entity in the target source state.
2. Execute a command with valid or invalid input and assert success or expected error.
3. On success, verify the new status and accompanying metadata.
4. On failure, assert the entire snapshot is unchanged.
5. Re-verify that the resulting snapshot can be `restore`d cleanly.

Table-driven tests or property-based tests can generate random command sequences. For example, after any successful command, assert `Enrollment.restore(entity.snapshot())` does not throw; after any rejected command, before/after snapshots match.

**What unit tests do not prove:** these tests only verify in-memory logic, not database atomicity or consistency across concurrent requests.

## 10. Avoiding Bypasses That Break Encapsulation

Marking a field `private` does not automatically protect the whole entity. Inspect all paths where data enters or leaves:

### 10.1. Public Status Setters

~~~typescript
// Easy to break invariants:
class EnrollmentRecord {
  status = "PENDING";
  completedAtMs: number | null = null;
}

const record = new EnrollmentRecord();
record.status = "COMPLETED";
// Nothing enforces that record.completedAtMs has a value.
~~~

Replace `setStatus` with business methods such as `approve()` and `complete()`, backed by guards and explicit commit steps.

### 10.2. Constructors Accepting Arbitrary Snapshots

~~~typescript
// Trap: a TypeScript type does not validate runtime data.
function loadEnrollment(raw: unknown): EnrollmentSnapshot {
  return raw as EnrollmentSnapshot;
}
~~~

`as EnrollmentSnapshot` is only a **compiler assertion**; it performs no runtime checks. Treat data from APIs, databases, caches, or queues as `unknown`, parse and validate it before building an entity.

### 10.3. Returning Mutable Internal References

~~~typescript
// Do not do this:
get rawState(): MutableState {
  return this.state; // Callers can mutate the internal object.
}
~~~

With nested objects, a shallow copy may not suffice. For example, `snapshot().items.push(...)` mutates internal state if both still point to the same array. Use immutable value objects, appropriate deep copies, or read-only accessors.

### 10.4. Treating `readonly` as Runtime Security

In TypeScript, `readonly` mainly prevents certain assignments during **type checking**. It does not stop plain JavaScript, reflection, or poorly cast code from mutating runtime fields. JavaScript `#private` fields provide stronger runtime encapsulation for private state; `Object.freeze` can block reassigning public identity properties.

These measures protect **internal access paths**; they do not replace authentication, access control, transactions, or validation during restoration.

### 10.5. Letting an ORM Write Directly to Domain Fields

Some ORMs prefer an empty public constructor, public setters, or decorators and lazy loading. If those requirements allow an entity to exist in an invalid state, separate the **persistence model** from the **domain entity**. The adapter maps rows to snapshots and calls `Enrollment.restore(...)` to validate.

Do not assume an ORM-decorated class is a Clean Architecture entity: **the same word "entity" can refer to two different responsibilities**.

## 11. Valid Construction Does Not Guarantee Valid Concurrent Writes

An entity may be constructed and transitioned properly in memory while persisted data still becomes wrong because multiple requests ran concurrently.

### 11.1. Invariants Confined to One Entity

For example, `complete()` prevents completion when not `ACTIVE`. The domain entity has all the data it needs to check and enforce state right in memory.

### 11.2. Invariants Spanning Multiple Records

The rule "each learner–course pair may have only one enrollment" requires looking beyond a single entity. If two requests both observe none exists and create one, guards inside two separate entity instances cannot prevent duplicates.

The port contract can state the required semantics clearly:

~~~typescript
// application/enrollment-writer.ts
export type CreateEnrollmentOutcome =
  | { status: "created"; enrollmentId: string }
  | { status: "already-exists"; enrollmentId: string };

export interface EnrollmentWriter {
  createOnce(enrollment: Enrollment): Promise<CreateEnrollmentOutcome>;
}
~~~

The persistence adapter implements an **atomic** operation, such as a PostgreSQL unique constraint on `(student_id, course_id)` and an appropriate insert statement. Constraint design must reflect **confirmed policy**: is re-enrolling allowed after cancellation?

### 11.3. Lost Updates When Two Requests Edit the Same Entity

Suppose two requests both load `PENDING`:

- Request A calls `approve()` successfully in memory and prepares to save `ACTIVE`.
- Request B calls `cancel()` successfully in memory and prepares to save `CANCELLED`.
- If both overwrite blindly without checking, callers may receive two success responses while only the last write survives.

**Optimistic concurrency control** fits well when the domain aggregate is loaded with a version:

~~~sql
UPDATE enrollments
SET status = $1,
    version = version + 1
WHERE id = $2
  AND version = $3;
~~~

The adapter must also persist **state-related metadata** in the same transaction; the SQL above only illustrates the version condition. If 0 rows are updated, the adapter returns `conflict` instead of silently overwriting.

The use case can reload the entity and re-evaluate rules against the fresh state if policy permits retries. Never merely re-run `UPDATE` with the new version while skipping the guards previously checked against stale data.

### 11.4. Division of Responsibilities

| Area | Responsibility |
| --- | --- |
| **Domain** | Define and enforce internal invariants, validate state transitions |
| **Use case** | Load entity, verify actor/trusted facts, invoke behavior, request persistence |
| **Port** | Declare save, uniqueness, and conflict semantics needed by the application |
| **Adapter/DB** | Transactions, unique constraints, optimistic locking, data mapping |
| **Composition root** | Wire concrete adapters to use cases; owns no business rules |
| **Controller/presenter** | Validate requests and present errors/results over the transport protocol |

The Dependency Rule requires imports to point from adapters/frameworks toward inner contracts and policies. An entity does not need to know SQL or frameworks to know whether a transition is valid.

## 12. Operations with Side Effects and Commit Principles

In our example, transitions happen purely in memory. When a transition must also send an email, update the database, and publish an event, distinguish **changing entity state** from **completing the entire application workflow**.

A dangerous sequence:

~~~text
1. Entity transitions ACTIVE -> COMPLETED.
2. Email sends successfully.
3. Database save fails.
4. Learner receives a completion email even though state never committed.
~~~

A sound approach is typically:

1. Use case gathers facts and verifies rules.
2. Entity executes the valid state transition in memory.
3. Adapter persists the entity and atomic changes in a transaction.
4. After commit, execute non-synchronous side effects.
5. When guaranteed event delivery after commit is needed, write to an **outbox** in the same transaction and relay afterward; consumers handle duplicate messages safely.

Do not put I/O inside entity methods just to "keep everything in one function." The domain can record a **domain event** like `EnrollmentCompleted` as data, while use cases/adapters decide how to persist and publish events externally.

If saving fails, **the in-memory entity may already have changed** even though the database rolled back. This is a key difference between **internal transition safety** and **whole-use-case safety**. The application must handle conflicts/rollbacks by discarding the working instance, reloading and re-evaluating rules, or using an appropriate unit-of-work strategy. Never treat an in-memory transitioned instance as proof that the transaction succeeded.

## 13. Designing Types to Make Invalid States Harder to Represent

An entity using one status enum plus several optional fields makes invalid combinations easy to construct:

~~~typescript
// Easy to create contradictory combinations.
type WeakEnrollment = {
  status: "PENDING" | "ACTIVE" | "COMPLETED";
  approvedAtMs?: number;
  completedAtMs?: number;
  evidenceId?: string;
};
~~~

For example:

~~~typescript
const invalidButTypeChecks: WeakEnrollment = {
  status: "COMPLETED"
  // TypeScript still accepts this because all extra fields are optional.
};
~~~

A **discriminated union** lets the compiler require the right fields per variant:

~~~typescript
type BetterState =
  | { kind: "PENDING"; requestedAtMs: number }
  | {
      kind: "ACTIVE";
      requestedAtMs: number;
      activatedAtMs: number;
    }
  | {
      kind: "COMPLETED";
      requestedAtMs: number;
      activatedAtMs: number;
      completedAtMs: number;
      evidenceId: string;
    };
~~~

Even so, the type system cannot guarantee every relationship—such as `completedAtMs >= activatedAtMs` or non-blank `evidenceId`. Therefore, **combine** well-structured types, runtime validation, domain behavior, and tests.

### Factories Returning `Result` Instead of Throwing

Exceptions are not mandatory. A project may choose `Result<Enrollment, DomainError>` to represent business failures as predictable branches:

~~~typescript
type Result<T> =
  | { ok: true; value: T }
  | { ok: false; code: EnrollmentErrorCode };

function tryOpen(input: {
  id: string;
  studentId: string;
  courseId: string;
  requestedAtMs: number;
}): Result<Enrollment> {
  try {
    return {
      ok: true,
      value: Enrollment.open(
        input.id,
        input.studentId,
        input.courseId,
        input.requestedAtMs
      )
    };
  } catch (error) {
    if (error instanceof EnrollmentRuleError) {
      return { ok: false, code: error.code };
    }
    throw error; // Never swallow unexpected programming errors.
  }
}
~~~

What matters is not choosing exceptions vs. `Result`, but **never returning an invalid entity** and **never letting errors be ignored**.

## 14. When to Use Fully Immutable Entities?

Another option is transitioning state via methods that return a **new entity**:

~~~typescript
type Transition<T> =
  | { ok: true; value: T }
  | { ok: false; code: "INVALID_TRANSITION" };

interface ImmutableEnrollment {
  readonly status: "PENDING" | "ACTIVE";
  approve(): Transition<ImmutableEnrollment>;
}
~~~

With an immutable model, the old entity stays untouched; valid transitions return a new version. This works well in functional programming, event sourcing, or workflows comparing snapshots.

However, an **immutable object** and a **business invariant** are two different concepts. An object can be completely frozen yet still contain invalid data from creation. Even immutable objects require factories/restore and guards so only valid states can ever be created.

Choosing an encapsulated mutable entity or an immutable entity depends on the language, complexity, and persistence mechanism. Both conform to Clean Architecture as long as policies do not depend on infrastructure.

## 15. Common Design Mistakes

| Symptom | Why Is It Dangerous? | Remedy |
| --- | --- | --- |
| Constructor accepts all properties without validation | Allows creating invalid entities right away | Factories validate inputs and invariants |
| ORM "hydrates" objects while skipping validation | Legacy/corrupted rows enter the domain | `restore(unknown)` validates at runtime and copies data |
| Public `setStatus` for all states | Callers can bypass guards | Use domain-language behaviors |
| Method mutates `status` before checking metadata | Throws leave partially mutated state | Validate and build next state before assigning |
| Relying solely on `readonly` for runtime safety | Plain JS/casts can still mutate | Private fields, immutable values, copies, and suitable freezing |
| Getter returns internal array/object directly | Callers mutate from outside, bypassing domain methods | Return copies or immutable values |
| Calling `Date.now()` directly in every transition | Hard to test timestamps, prone to inconsistency | Pass timestamps from use case / `Clock` port |
| Trusting a `requirementsMet` boolean from the client | Users can claim completion falsely | Fetch trustworthy evidence and verify with policy |
| Domain calls SQL/HTTP to protect invariants | Violates Dependency Rule, hard to test | Use case loads facts via ports; domain decides |
| Check-then-insert using two non-atomic statements | Concurrent requests still create duplicates | Unique constraint + atomic write operation |
| Saving entity without version check | Two valid transitions on stale data overwrite each other | Optimistic locking / transactions |
| Only testing the happy path | No proof invalid paths are blocked | Test every guard, broken `restore`, and state after error |
| Using deep freeze without understanding `Date`/`Map` semantics | False confidence that objects are truly immutable | Use value objects and type-aware mutation control |
| Moving every rule into a generic domain service | Entities lose self-protection | Keep object-owned invariants right inside the entity |

## 16. Entity Review Checklist

When reviewing an entity in a pull request, verify:

- **Identity:** Do factories reject blank/malformed IDs per agreed rules?
- **Initial state:** Can any creation path start in an invalid state?
- **Restoration:** Is data from databases/caches/JSON validated at runtime and copied, rather than merely cast?
- **Encapsulation:** Can callers directly mutate status, collections, or key metadata?
- **Transitions:** Does each method have a business name, source-state guard, and required arguments?
- **Integrity on failure:** When throwing or returning an error `Result`, are before and after snapshots identical?
- **Timestamps:** Is chronological ordering verified, and do timestamps come from a trusted source?
- **Evidence:** Is the entity trusting client-claimed flags where verified facts are needed?
- **Dependencies:** Does the domain import ORMs, HTTP frameworks, message brokers, or adapters?
- **Persistence:** Are cross-record invariants and lost updates handled by ports/adapters/transactions?
- **Testing:** Are there tests for creation, broken `restore`, allowed transitions, forbidden transitions, and mutation leaks?
- **Policy changes:** If the business adds a state, are state types, guards, `restore`, and tests updated together?

This checklist clarifies the **practical responsibilities** of an entity. Do not add interfaces or services around every pure method just to showcase layered architecture.

## 17. Practice Exercises

### Exercise 1 — Are the Invariants Strong Enough?

A `Certificate` entity has `status: "ISSUED" | "REVOKED"`, plus optional `issuedAt` and `revokedAt`. Identify at least three invariants connecting status and timestamps.

**Hint:** An issued certificate needs an issuance timestamp; a revoked certificate must have a revocation timestamp not earlier than issuance; a non-revoked status should not carry a revocation timestamp unless the model explicitly allows otherwise.

### Exercise 2 — Restoring Legacy Data

An `Enrollment` row in the database has status `COMPLETED` but a blank `evidenceId`. Should the adapter cast and return the entity, fill in a placeholder string, or report invalid data?

**Hint:** Never fabricate evidence. Report an error, route to a corrupted-data handling flow, or run an approved migration; uphold domain invariants.

### Exercise 3 — Halfway Failure

A method executes `this.status = "CANCELLED"` and then calls `validateReason(reason)`. Why is this dangerous? Rewrite it following the "validate → build next state → commit" principle.

**Hint:** If reason validation fails, the object's status has already changed. Validate `reason` first and assign state only after all guards succeed.

### Exercise 4 — Consistency Across Multiple Records

A rule limits enrollment to 30 seats. Two requests concurrently read `seatsUsed = 29` and create two enrollments. Why can't invariants inside each `Enrollment` enforce the cap?

**Hint:** The cap depends on the shared count of enrollments; an atomic persistence consistency unit is needed (such as atomic seat reservation or conditional transactions), alongside clear domain policy.

### Exercise 5 — Is a Private Field Enough?

An entity uses `#state`, yet `getItems()` returns the raw item array inside `#state`. A caller executes `entity.getItems().push(...)`. Are the invariants safe?

**Hint:** No. Private only hides the field reference; the getter leaked a mutable reference. Return a copy/immutable view or expose only guarded methods.

### Exercise 6 — Double Approval

A client retries `ApproveEnrollment` after a timeout; the database already saved `ACTIVE` from the first request. The entity in our example rejects a second `approve()`. Is this a bug?

**Hint:** Not necessarily. The entity guard remains valid. The API must decide retry/idempotency semantics separately: use an idempotency key to return the prior result or return an appropriate error, rather than arbitrarily allowing `ACTIVE → ACTIVE`.

### Exercise 7 — Completion Facts

A use case receives `POST /complete` with `{ "requirementsMet": true }` from a learner. Is that enough to call `Enrollment.complete()`?

**Hint:** No. Client-claimed values are not evidence. The use case must check progress via ports and domain policies, then pass verified evidence into the method.

## 18. Key Takeaways

**An entity is valid from creation, valid when restored, and stays valid after every public behavior.** Factories, runtime validation, encapsulation, guarded behaviors, variant-based state design, and single-step commits are the tools that uphold this commitment.

**In-entity invariants differ from system-wide consistency.** Entities protect the rules they own; use cases gather facts and coordinate through ports; adapters/databases use constraints, transactions, and versions to protect invariants spanning multiple records or concurrent requests. Keeping these boundaries clear is how Clean Architecture enables changing UIs, databases, and frameworks without weakening business policies.
