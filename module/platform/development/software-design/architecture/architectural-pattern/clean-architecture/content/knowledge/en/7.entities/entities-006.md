# Combining Entities into an Aggregate When Consistency Needs Protecting

## 1. The Problem: Individual Entities Alone Cannot Always Enforce a Shared Rule

A learning platform stores course enrollment records. Each enrollment has status `ACTIVE`, `COMPLETED`, or `CANCELLED`; each required lesson has a corresponding completion status. Confirmed business rule:

> An enrollment may transition to `COMPLETED` only when the learner has completed **all required lessons** of that enrollment.

If the system allows two independent code paths to update the `enrollments` and `lesson_completions` tables separately, one process might write `COMPLETED` while a lesson is still incomplete. The database holds two separate records, yet the **business consistency rule** spans the relationship between them.

An **aggregate** is a domain modeling pattern for protecting invariants that must remain consistent together. It groups one or more entities and value objects under an **aggregate root**, which serves as the sole entry point permitted to modify the group's state. The goal is not adding extra wrapper layers or mirroring table relationships; the goal is ensuring **every operation mutating related state passes through the rules of a consistent owner**.

In Clean Architecture, aggregates live on the business-policy side. Use cases coordinate actions on aggregates; repository ports express the application's load/save needs; persistence adapters implement transactions using SQL or another technology. The domain does not need to know ORMs, HTTP, or frameworks.

## 2. Entity, Value Object, Aggregate, and Aggregate Root

These concepts serve distinct roles:

| Concept | Primary Role | Example in a Learning System |
| --- | --- | --- |
| **Entity** | Has continuous identity across state changes; behavior ties to identity and invariants | `Enrollment` of a learner in a course |
| **Value object** | Described by its values; usually immutable, needing no independent identity | `EnrollmentId`, `LessonId`, `CompletionSummary` |
| **Aggregate** | Group of state/objects that must keep specific invariants consistent after a business command | An enrollment and the progress of its required lessons |
| **Aggregate root** | Sole representative entity for accessing and modifying the aggregate's internals from outside | `Enrollment` with `recordLessonCompletion` and `cancel` |
| **Repository** | Mechanism for retrieving and persisting aggregate state via a contract owned by the inner layer | `EnrollmentStore.load` and `commit` |

An aggregate **does not have to contain multiple entities**. A single entity with its own invariants and lifecycle already forms an aggregate; nor does every entity need an `Aggregate` wrapper class around it.

An aggregate **is not synonymous with a table, a folder, a service, or a microservice**. One aggregate can be persisted across multiple tables in the same transaction; multiple aggregates can reside in one database; one service can serve multiple aggregates. When analyzing, look at **consistency rules and change ownership**, rather than inferring boundaries from an entity-relationship diagram.

### 2.1. Invariants vs. Input Validation

**Input validation** answers: is the request payload well-formed—for instance, is the lesson ID non-blank?

**Invariants** answer: what business state must always hold after a committed operation, for example:

- An enrollment cannot complete while required lessons remain unfinished.
- New progress cannot be recorded for a cancelled enrollment.
- A completed enrollment cannot revert to active simply by overwriting one field.
- A lesson outside the enrollment's required list must not automatically count toward completion.

Format validation can run early in inbound adapters. Invariants must be protected **inside the domain where state is owned** and guaranteed at the persistence boundary when concurrent updates occur.

### 2.2. Immediate Consistency vs. Eventual Consistency

In this lesson, **immediate consistency** means that after a business command commits successfully, the aggregate's state violates none of its defined invariants. Related writes must be saved atomically at an appropriate transaction boundary.

**Eventual consistency** may suit separate systems or aggregates—for instance, issuing a certificate after receiving a course-completion event. However, you cannot cite eventual consistency to justify committing an aggregate in `COMPLETED` status while required lessons are missing if business rules demand immediate consistency for that invariant.

## 3. Identifying Aggregate Boundaries from Business Decisions

Before grouping objects, list the commands, states, and data that must change together.

### 3.1. Enrollment Decision Table

| Business Command | Required Data | Consistency Rule to Protect | Desired Outcome |
| --- | --- | --- | --- |
| Start an enrollment | Learner ID, course ID, snapshot of required lessons | Required lesson list is valid, no duplicates | Creates `ACTIVE` `Enrollment` |
| Record lesson completion | Enrollment, lesson ID | Only lessons belonging to the enrollment count; no progress added if cancelled | Updates progress; auto-completes enrollment if all done |
| Complete enrollment | Progress across all required lessons | Never `COMPLETED` while lessons remain missing | Valid `COMPLETED` status |
| Cancel enrollment | Current status | Cannot cancel an already completed enrollment if policy forbids | Transitions `ACTIVE → CANCELLED` |
| View progress | Required and completed lesson lists | No state mutation needed | Returns read data |

Rules governing the progress and state of **one** enrollment change together to answer one decision. They are strong candidates to place under the `Enrollment` root.

Conversely, learner profiles, course catalogs, payment invoices, and certificates have independent lifecycles and ownership. Do not pull all of them into the same aggregate merely because foreign keys link them.

### 3.2. Questions That Help Identify the Right Boundary

1. **Which invariants must hold immediately after a command?** If multiple values must be checked and updated together in one operation, they likely belong in one aggregate.
2. **Who is allowed to change state?** A root can expose business methods instead of public setters for every field.
3. **Which objects have independent lifecycles?** If an object needs updates without locking or loading everything else, consider a separate aggregate.
4. **Is the boundary growing too large?** If every operation must load tens of thousands of learners in a course, you probably drew the boundary too wide.
5. **Can an invariant be upheld via an atomic database operation?** Some seat-count or uniqueness rules need careful write-point design instead of loading every object into memory.

A data relationship like "a course has many learners" is **not enough** to conclude `Course` must contain every `Enrollment`. Reference relationships and consistency boundaries are two distinct concerns.

## 4. An Error-Prone Approach: Allowing Arbitrary Edits per Entity/Table

The following deliberately illustrates a risky design:

```ts
// Illustrative code that should not serve as business policy
async function completeLesson(
  db: EnrollmentDatabase,
  enrollmentId: string,
  lessonId: string
) {
  await db.lessonCompletion.upsert({
    where: { enrollmentId_lessonId: { enrollmentId, lessonId } },
    create: { enrollmentId, lessonId, completed: true },
    update: { completed: true }
  });

  // Elsewhere, code can update status directly:
  // await db.enrollment.update({
  //   where: { id: enrollmentId },
  //   data: { status: "COMPLETED" }
  // });
}
```

Two write paths can violate invariants because:

- There is no mandatory entry point checking whether the lesson belongs to the enrollment.
- `COMPLETED` status is updated directly without verifying all lessons.
- Related changes may execute in two separate transactions.
- Two concurrent requests can overwrite progress or act on a stale snapshot.
- An ORM/schema change directly impacts business code.

Merely renaming a class to `EnrollmentAggregateService` while still exposing `setStatus` and `setCompletedLessons` does not fix the root cause. An aggregate boundary must express **valid behaviors** and **block bypasses** around state fields.

## 5. Designing an Aggregate Root for Enrollment

Choose concrete business assumptions so the example is testable:

- An enrollment has at least one required lesson.
- The required lesson list is a **snapshot captured when the enrollment starts**. Subsequent course edits do not automatically alter an active enrollment's contract.
- A lesson is recorded as completed once; repeating the same lesson produces no new state change.
- When the final required lesson completes, the enrollment transitions to `COMPLETED` in the same aggregate change.
- A `CANCELLED` enrollment accepts no new progress; a `COMPLETED` enrollment cannot be cancelled.

These choices are solely for this example. In a real product, confirm whether curriculum updates apply retroactively, how optional lessons count, and whether completed enrollments can be reopened.

### 5.1. State Diagram

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: Start enrollment
    ACTIVE --> ACTIVE: Complete a lesson / still incomplete
    ACTIVE --> COMPLETED: Complete final required lesson
    ACTIVE --> CANCELLED: Cancel enrollment
    COMPLETED --> COMPLETED: Resubmit already-recorded progress / no change
    CANCELLED --> CANCELLED: Resubmit cancel command / no change
```

There is no path from `CANCELLED` to `COMPLETED` or from `COMPLETED` back to `ACTIVE` under this policy.

### 5.2. TypeScript Code for the Aggregate

```ts
// enrollment/domain/enrollment.ts
export type EnrollmentStatus = "ACTIVE" | "COMPLETED" | "CANCELLED";

export type EnrollmentSnapshot = Readonly<{
  id: string;
  learnerId: string;
  courseId: string;
  requiredLessonIds: readonly string[];
  completedLessonIds: readonly string[];
  status: EnrollmentStatus;
}>;

export type CompletionChange = Readonly<{
  changed: boolean;
  becameCompleted: boolean;
}>;

export class Enrollment {
  private readonly requiredLessonIds: Set<string>;
  private readonly completedLessonIds: Set<string>;
  private statusValue: EnrollmentStatus;

  private constructor(
    private readonly id: string,
    private readonly learnerId: string,
    private readonly courseId: string,
    requiredIds: readonly string[],
    completedIds: readonly string[],
    status: EnrollmentStatus
  ) {
    if (![id, learnerId, courseId].every((value) => value.trim().length > 0)) {
      throw new Error("Enrollment identity is required");
    }
    if (
      requiredIds.length === 0 ||
      requiredIds.some((lessonId) => lessonId.trim().length === 0) ||
      new Set(requiredIds).size !== requiredIds.length
    ) {
      throw new Error("Invalid required lessons");
    }

    this.requiredLessonIds = new Set(requiredIds);
    this.completedLessonIds = new Set(completedIds);

    if (
      this.completedLessonIds.size !== completedIds.length ||
      completedIds.some((id) => !this.requiredLessonIds.has(id))
    ) {
      throw new Error("Invalid completed lessons");
    }

    const allDone =
      this.completedLessonIds.size === this.requiredLessonIds.size;
    if (allDone !== (status === "COMPLETED")) {
      throw new Error("Enrollment status conflicts with progress");
    }

    this.statusValue = status;
  }

  static start(input: {
    id: string;
    learnerId: string;
    courseId: string;
    requiredLessonIds: readonly string[];
  }): Enrollment {
    return new Enrollment(
      input.id,
      input.learnerId,
      input.courseId,
      input.requiredLessonIds,
      [],
      "ACTIVE"
    );
  }

  static restore(snapshot: EnrollmentSnapshot): Enrollment {
    return new Enrollment(
      snapshot.id,
      snapshot.learnerId,
      snapshot.courseId,
      snapshot.requiredLessonIds,
      snapshot.completedLessonIds,
      snapshot.status
    );
  }

  get status(): EnrollmentStatus {
    return this.statusValue;
  }

  recordLessonCompletion(lessonId: string): CompletionChange {
    if (this.statusValue === "CANCELLED") {
      throw new Error("Cancelled enrollment cannot record progress");
    }
    if (!this.requiredLessonIds.has(lessonId)) {
      throw new Error("Lesson does not belong to this enrollment");
    }
    if (this.completedLessonIds.has(lessonId)) {
      return { changed: false, becameCompleted: false };
    }
    if (this.statusValue !== "ACTIVE") {
      throw new Error("Only active enrollments accept new progress");
    }

    this.completedLessonIds.add(lessonId);
    const becameCompleted =
      this.completedLessonIds.size === this.requiredLessonIds.size;
    if (becameCompleted) {
      this.statusValue = "COMPLETED";
    }
    return { changed: true, becameCompleted };
  }

  cancel(): boolean {
    if (this.statusValue === "CANCELLED") return false;
    if (this.statusValue === "COMPLETED") {
      throw new Error("Completed enrollment cannot be cancelled");
    }
    this.statusValue = "CANCELLED";
    return true;
  }

  snapshot(): EnrollmentSnapshot {
    return {
      id: this.id,
      learnerId: this.learnerId,
      courseId: this.courseId,
      requiredLessonIds: [...this.requiredLessonIds],
      completedLessonIds: [...this.completedLessonIds],
      status: this.statusValue
    };
  }
}
```

**Important details in the code:**

1. **Creation through a named behavior:** `Enrollment.start` creates a valid state rather than letting clients set individual fields.
2. **Operations go through the root:** `recordLessonCompletion` both records progress and transitions status when complete. Clients cannot call `setStatus("COMPLETED")`.
3. **Encapsulated collections:** `Set` instances stay in private fields; `snapshot()` returns copied arrays so external code cannot directly mutate the completed set.
4. **Restoration also verifies invariants:** `restore` rejects snapshots containing non-required lessons or `COMPLETED` status when incomplete. Adapters must still ensure underlying data is not corrupted.
5. **Duplicate commands handled intentionally:** re-recording a completed lesson returns `changed: false`; cancelling an already-cancelled enrollment returns `false`. That is a chosen behavior of this example, not a universal rule for every domain.
6. **Zero I/O in the domain:** no `PrismaClient`, HTTP requests, ORM annotations, SDKs, or direct event dispatching.

The example stores progress as a set of IDs because the tracked information is small and shares one clear responsibility. If each completion carries grading evidence, review history, or independent edit timestamps, an internal entity like `LessonCompletion` may be needed; those internal entities are still modified through the root whenever they share the same invariants.

### 5.3. Be Careful with Curriculum Snapshots

Fixing `requiredLessonIds` at enrollment time is a **business decision**, not a technical optimization. If an administrator adds a new lesson, the system must decide:

- Do active enrollments keep their original requirement set, or
- Do active enrollments migrate to the new curriculum version, and who has authority to trigger that change?

If version migration is needed, model an explicit domain command and state-migration rules. Never let a SQL adapter silently alter the required lesson list and accidentally turn a `COMPLETED` enrollment into an incomplete one.

## 6. Transaction Boundary: Keeping Aggregate Changes Atomic

An aggregate controls **valid state in memory**, which is not enough to guarantee consistency when concurrent requests mutate persisted data. The persistence adapter must save all related changes **as an atomic unit**, with concurrency control.

Imagine progress and status live in two tables:

```text
enrollments
  id | learner_id | course_id | status | version

enrollment_lesson_completions
  enrollment_id | lesson_id
```

If progress succeeds while the status update fails, database state can drift out of sync with domain invariants. A properly implemented adapter commit updates all related tables in **the same transaction**, while detecting whether data changed since it was loaded.

### 6.1. Optimistic Concurrency: Checking Version Before Commit

Suppose two requests load the same enrollment at version 4:

| Time | Request A | Request B |
| --- | --- | --- |
| T1 | Loads aggregate at version 4 | Loads aggregate at version 4 |
| T2 | Records completion of lesson L1 in memory | Records completion of lesson L2 in memory |
| T3 | Commits with expectedVersion = 4, succeeds → version 5 | Not yet committed |
| T4 | — | Commits with expectedVersion = 4, rejected because stored row is now version 5 |
| T5 | — | Reloads version 5, applies L2, and commits version 6 if retry policy permits |

Without concurrency control, B could write a stale snapshot and **overwrite A's L1 progress** (lost update). Having clean root methods in memory does not by itself prevent database conflicts.

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant DB as Enrollment Store
    A->>DB: load(E1) -> version 4
    B->>DB: load(E1) -> version 4
    A->>A: recordLessonCompletion(L1)
    B->>B: recordLessonCompletion(L2)
    A->>DB: commit(snapshot, expected=4)
    DB-->>A: OK, version 5
    B->>DB: commit(snapshot, expected=4)
    DB-->>B: Conflict
    B->>DB: load(E1) -> version 5
    B->>B: recordLessonCompletion(L2)
    B->>DB: commit(snapshot, expected=5)
    DB-->>B: OK, version 6
```

Retries must **reload and reapply the business command against the fresh state**, never blindly resend the stale snapshot. If the fresh state makes the command invalid (e.g., the enrollment was just cancelled), the use case must return the appropriate outcome or conflict rather than forcing the write.

### 6.2. Invariants Requiring Database Cooperation

An aggregate root can guarantee internal state; however, the database must still provide:

- **Atomicity:** all changes within the aggregate either commit together or roll back together.
- **Concurrency:** locks/pessimistic locking, version checks, or equivalent synchronization depending on workload.
- **Uniqueness:** if each learner may hold only one active enrollment per course, use storage constraints and appropriate locking; checking beforehand with `SELECT` cannot stop concurrent requests.
- **Durability:** once success is reported, data meets defined durability guarantees.

An aggregate does not replace constraints, transactions, data permissions, or conflict-handling strategies. It defines a **policy unit** that adapters must persist faithfully.

## 7. Application Coordinates Aggregates Through a Repository Port

The use case should not edit the progress table directly and compute the `COMPLETED` flag itself. It loads the aggregate, tells the aggregate to perform its behavior, and then persists the validated state.

Let us add a confirmed requirement: when an enrollment **transitions to `COMPLETED` for the first time**, an `EnrollmentCompleted` event must be recorded for a certificate system to process asynchronously. The event must be durably stored in the same transaction as the aggregate. That is why the storage contract below includes committing events alongside the aggregate.

```ts
// enrollment/application/complete-lesson.ts
import {
  Enrollment,
  type EnrollmentStatus
} from "../domain/enrollment";

export type LoadedEnrollment = Readonly<{
  aggregate: Enrollment;
  version: number;
}>;

export type EnrollmentCompletedEvent = Readonly<{
  type: "EnrollmentCompleted";
  enrollmentId: string;
}>;

export interface EnrollmentStore {
  load(enrollmentId: string): Promise<LoadedEnrollment | null>;

  // Atomically persist aggregate and outbox events.
  // Reject if persisted version != expectedVersion.
  commit(input: Readonly<{
    aggregate: Enrollment;
    expectedVersion: number;
    events: readonly EnrollmentCompletedEvent[];
  }>): Promise<void>;
}

export type CompleteLessonResult =
  | Readonly<{ kind: "NOT_FOUND" }>
  | Readonly<{ kind: "UNCHANGED"; status: EnrollmentStatus }>
  | Readonly<{ kind: "UPDATED"; status: EnrollmentStatus }>;

export class CompleteLesson {
  constructor(private readonly store: EnrollmentStore) {}

  async execute(input: Readonly<{
    enrollmentId: string;
    lessonId: string;
  }>): Promise<CompleteLessonResult> {
    const loaded = await this.store.load(input.enrollmentId);
    if (loaded === null) return { kind: "NOT_FOUND" };

    const change = loaded.aggregate.recordLessonCompletion(input.lessonId);
    if (!change.changed) {
      return { kind: "UNCHANGED", status: loaded.aggregate.status };
    }

    const events: readonly EnrollmentCompletedEvent[] =
      change.becameCompleted
        ? [{
            type: "EnrollmentCompleted",
            enrollmentId: input.enrollmentId
          }]
        : [];

    await this.store.commit({
      aggregate: loaded.aggregate,
      expectedVersion: loaded.version,
      events
    });

    return { kind: "UPDATED", status: loaded.aggregate.status };
  }
}
```

The use case knows only `Enrollment` and `EnrollmentStore`. Specifically, it must **never**:

- Import ORM entities, SQL transactions, or database drivers.
- Call the certificate service directly from inside the aggregate.
- Publish notifications before completion data is committed.
- Manually set `status = "COMPLETED"` after updating a progress row.

The storage port lives in the application layer because **the use case needs the capability to persist consistent state**. Outer adapters implement this port. The example above does not include a conflict-retry policy in the use case; an application-boundary coordinator or the use case itself can handle bounded retries if required, reloading state on each attempt.

### 7.1. From Port to SQL Adapter

The core idea of the persistence adapter can be expressed as typed pseudocode:

```ts
// enrollment/adapters/persistence/sql-enrollment-store.ts
// Illustrates the db and transaction contract without tying to a specific ORM.
async function persistAggregateAndOutbox(
  db: Database,
  input: {
    snapshot: EnrollmentSnapshot;
    expectedVersion: number;
    events: readonly EnrollmentCompletedEvent[];
  }
): Promise<void> {
  await db.transaction(async (tx) => {
    const affected = await tx.replaceEnrollmentIfVersionMatches({
      enrollmentId: input.snapshot.id,
      expectedVersion: input.expectedVersion,
      nextVersion: input.expectedVersion + 1,
      snapshot: input.snapshot
    });
    if (affected !== 1) {
      throw new ConcurrentEnrollmentUpdateError();
    }
    for (const event of input.events) {
      await tx.appendOutboxEvent(event);
    }
  });
}
```

Types `Database`, `EnrollmentSnapshot`, `EnrollmentCompletedEvent`, and `ConcurrentEnrollmentUpdateError` must be imported/defined appropriately in a real implementation; this snippet is intentionally **pseudocode for the transaction boundary**. `replaceEnrollmentIfVersionMatches` must update both progress records and status atomically, not merely bump a version column.

A real SQL implementation can use `WHERE id = ? AND version = ?`, verify the affected row count, and commit all progress state along with outbox records in the same transaction. If a database supports only partial transactions or multiple data stores are involved, consistency guarantees must be redesigned accordingly rather than assuming sequential calls are atomic.

### 7.2. Placing Ports and Adapters Under the Dependency Rule

```mermaid
flowchart LR
    HTTP["HTTP / Event Consumer<br/>Inbound Adapter"] --> UC["Application<br/>CompleteLesson + EnrollmentStore port"]
    SQL["SQL Enrollment Store<br/>Outbound Adapter"] --> UC
    UC --> DOMAIN["Domain<br/>Enrollment Aggregate"]
    ROOT["Composition Root"] --> HTTP
    ROOT --> SQL
    ROOT --> UC
    ROOT --> DOMAIN
    SQL -. "same transaction" .-> OUTBOX["Outbox Records"]
    PUB["Outbox Publisher"] --> CERT["Certificate System"]
    OUTBOX -. "reads after commit" .-> PUB
```

Solid arrows show **primary source-code dependencies**. Dashed arrows illustrate post-commit event data flow; they do not imply `Enrollment` depends on the certificate service.

Runtime execution flows from `CompleteLesson` to `SqlEnrollmentStore` via the interface, while application source code imports no adapter. The composition root instantiates concrete adapters and injects them into use cases.

### 7.3. Saving Events in the Same Transaction Does Not Mean Exactly-Once Delivery

If aggregate state commits while the event is sent directly afterward, a crash between the two steps can lose the notification. A **transactional outbox** writes the event record in the same transaction and lets a publisher dispatch it afterward; this reduces the risk of lost events.

The publisher may resend when delivery confirmation is uncertain, so the certificate consumer must deduplicate by event ID or business key. Do not equate "outbox write succeeded" with "certificate issued successfully." Certificate issuance is typically a **cross-aggregate or cross-system workflow** where eventual consistency is acceptable.

## 8. Aggregates and Concurrency Consistency

For an aggregate to truly protect rules, **domain behavior and commit mechanics** must work together:

| Protection Layer | What It Solves | What It Does Not Solve |
| --- | --- | --- |
| Methods on aggregate root | Blocks invalid transitions within one instance | Cannot detect records already modified by another request |
| Private state + snapshot copies | Prevents external code from mutating collections/invariants directly | Cannot stop raw SQL updates bypassing the repository |
| Storage version checks/locks | Prevents overwriting stale snapshots and controls contention | Cannot decide business retry behavior automatically |
| Storage transactions | Keeps internal aggregate tables and outbox consistent | Cannot bring external APIs into the same ACID transaction |
| Unique constraints | Protects uniqueness at write time | Cannot replace state rules and access control |
| Unit/integration tests | Catches behavior bugs, mapping flaws, and race conditions | Cannot replace monitoring and operational policies |

### 8.1. A Subtle Case: Repeated Completion Commands

Suppose `recordLessonCompletion("L2")` transitioned status to `COMPLETED`, but the HTTP response was lost. The client retries the same request. In our example, the root sees `L2` is already in the completed set and returns `changed: false`. The use case does not emit a duplicate completion event.

However, if the earlier write is racing with the retry or a request holds a stale snapshot, **true idempotency must be confirmed after reading and saving at storage**. A method returning `false` in memory does not automatically guarantee distributed request outcomes. If an operation can be reprocessed under the same request ID, a dedicated idempotency mechanism at the application/storage layer may be needed.

### 8.2. Never Blindly Retry Commands with Side Effects

With optimistic locking, reloading the aggregate and reapplying an idempotent command can often be retried with bounds. For calls charging payments or sending emails, uncontrolled retries can create duplicate external effects. Those external actions should happen post-commit via suitable workflows/outbox or use dedicated idempotency keys and contracts.

## 9. When Should We Split into Multiple Aggregates?

Entities should only be combined when there is **an invariant requiring protection within the same consistency boundary**. If groups of data have distinct lifecycles, ownership, or change independently, keeping them as separate aggregates usually reduces coupling.

In a learning platform:

| Aggregate Candidate | Owned Invariants | Why Usually Not Stuffed into `Enrollment`? |
| --- | --- | --- |
| `CourseCatalogEntry` or `CourseVersion` | Catalog, content, versioned course structure | One course serves many enrollments; editing content shouldn't lock all learners |
| `Enrollment` | Required progress and lifecycle of one enrollment | Must update one enrollment independently of other learners |
| `Subscription` | Plan validity, entitlements, and renewals | Has separate billing policies, transactions, and lifecycle |
| `Certificate` | No duplicate certificate issuance and certificate status | Issuance can happen asynchronously after Enrollment completes |
| `CourseSessionCapacity` (when needed) | Remaining seats or reservation rules | Seat rules are managed per class/session, not per individual enrollment |

### 9.1. Referencing Other Aggregates by ID

`Enrollment` should hold `learnerId`, `courseId`, and possibly `courseVersionId`, rather than holding a live `Course` object containing every learner and lesson. Referencing by identity keeps aggregate ownership crisp and avoids accidental cascading updates.

This is a generally helpful guideline, not an absolute ban on every object reference. What matters is **never accidentally mutating multiple aggregates when intending to edit one**, and never leaking another aggregate's persistence details into the domain.

### 9.2. Cross-Aggregate Invariants Require Business Decisions

Suppose a new requirement arrives: a class has only 20 seats, and no more than 20 **confirmed** enrollments may exist at any moment. This rule spans multiple `Enrollment` instances.

It cannot be protected solely by each `Enrollment` checking its own state. Potential approaches include:

1. **Capacity-owning aggregate:** a `CourseSessionCapacity` maintains remaining seats and issues/reserves seats via concurrency-controlled commands. Enrollments are confirmed through a workflow with recovery/compensation if a later step fails.
2. **Atomic database write:** conditionally update available seats and record the outcome cleanly, with clear transaction/unique constraints and data ownership.
3. **Asynchronous workflow with intermediate state:** if the business accepts `PENDING` registrations, the system allocates seats asynchronously before confirming.

The choice depends on actual guarantees: **can capacity be briefly exceeded, and when is "seat secured" guaranteed?** Under a strict "never overbook" guarantee, an eventually consistent cache check is insufficient. Nor should you pull every enrollment and learner into one giant aggregate just to avoid solving atomic reservation.

### 9.3. Must One Transaction Always Touch Exactly One Aggregate?

**DDD design generally recommends one aggregate as the consistency boundary and atomic update unit per business command.** This keeps aggregates independent and limits lock contention. It is a design guideline, not a claim that database engineering can never execute a transaction touching multiple aggregates.

When a real invariant requires coordinating multiple records, the team must consider adjusting boundaries, defining an atomic allocation mechanism, or using a multi-part transaction if they share one store and meet constraints. The trade-off is higher coupling and lock contention. Across multiple databases or services, coordination workflows, intermediate states, and compensations are usually required; simply putting entity classes in the same package does not produce distributed transactions.

## 10. Signs an Aggregate Is Too Large or Too Small

### 10.1. Aggregate Too Large

For example, a `Course` root containing every `Enrollment`, all lessons, grades, certificates, and payments for thousands of learners. One learner finishing one lesson could force loading, version-locking, or rewriting the entire course.

Warning signs to review:

- Commands modifying unrelated data frequently suffer version conflicts.
- Loading/saving an object pulls in huge amounts of data unneeded for the invariant.
- A minor change forces multiple teams or modules to coordinate.
- Internal parts have independent lifecycles yet cannot be persisted independently.
- Reporting reads are forced to hydrate the entire aggregate.

Simply being able to connect objects in code does not mean they belong inside the same consistency boundary.

### 10.2. Aggregate Too Small

Conversely, every `LessonCompletion` is saved independently and `EnrollmentStatus` is another aggregate, yet the completion rule demands they always match after every command. That splits things so finely that the invariant loses its owner.

Warning sign: needing chained calls across multiple repositories to maintain a synchronous rule, where any partial failure leaves an invalid business state. You may need to group those parts under `Enrollment` or design a combined state updated atomically as required.

### 10.3. Do Not Make Aggregates Mirror SQL Tables

A `one-to-many` relationship does not automatically define an aggregate. Having a foreign key does not prove two entities belong in the same transaction. Conversely, one aggregate can span multiple tables because data mapping is an adapter detail.

Map out the **web of invariants and business commands** before drawing ERDs or splitting repositories.

## 11. Reading Data Does Not Always Have to Go Through Aggregates

Aggregate roots are essential for state-mutating **commands**. However, a dashboard counting completions, paginating study history, or summarizing grades can use a dedicated **read model / query service** without rehydrating thousands of aggregates.

For example:

```ts
// application/queries/enrollment-progress.ts
export interface EnrollmentProgressQueries {
  listByLearner(input: Readonly<{
    learnerId: string;
    limit: number;
    cursor?: string;
  }>): Promise<Readonly<{
    items: readonly {
      enrollmentId: string;
      courseId: string;
      completedCount: number;
      requiredCount: number;
      status: "ACTIVE" | "COMPLETED" | "CANCELLED";
    }[];
    nextCursor?: string;
  }>>;
}
```

The query adapter can read tables, views, or read models and return DTOs to the application. This path must never serve as a write shortcut bypassing `Enrollment`. Separating read and write paths resembles **lightweight CQRS**, requiring neither two databases nor complex event architectures.

If the read model updates asynchronously, state acceptable staleness explicitly. A progress screen may lag by a few seconds, whereas the "complete lesson" command must enforce invariants at write time.

## 12. Testing Aggregates, Use Cases, and Persistence Boundaries

A verifiable trait of a well-designed aggregate is that its core rules can be tested **without starting a SQL server, HTTP server, or framework**.

### 12.1. Unit Testing Invariants in the Domain

```ts
// enrollment/domain/enrollment.test.ts
import { strict as assert } from "node:assert";
import { test } from "node:test";
import { Enrollment } from "./enrollment";

test("completes only when all required lessons are finished", () => {
  const enrollment = Enrollment.start({
    id: "enr-1",
    learnerId: "learner-1",
    courseId: "clean-architecture",
    requiredLessonIds: ["L1", "L2"]
  });

  assert.deepEqual(enrollment.recordLessonCompletion("L1"), {
    changed: true,
    becameCompleted: false
  });
  assert.equal(enrollment.status, "ACTIVE");

  assert.deepEqual(enrollment.recordLessonCompletion("L2"), {
    changed: true,
    becameCompleted: true
  });
  assert.equal(enrollment.status, "COMPLETED");

  // Resubmitting an already-recorded lesson causes no second transition.
  assert.deepEqual(enrollment.recordLessonCompletion("L2"), {
    changed: false,
    becameCompleted: false
  });
  assert.throws(() => enrollment.cancel(), /cannot be cancelled/);
});

test("rejects recording lessons outside the required list", () => {
  const enrollment = Enrollment.start({
    id: "enr-2",
    learnerId: "learner-1",
    courseId: "clean-architecture",
    requiredLessonIds: ["L1"]
  });
  assert.throws(
    () => enrollment.recordLessonCompletion("OTHER"),
    /does not belong/
  );
  assert.equal(enrollment.status, "ACTIVE");
});

test("rejects restoring data whose status conflicts with invariants", () => {
  assert.throws(
    () =>
      Enrollment.restore({
        id: "enr-3",
        learnerId: "learner-1",
        courseId: "clean-architecture",
        requiredLessonIds: ["L1", "L2"],
        completedLessonIds: ["L1"],
        status: "COMPLETED"
      }),
    /conflicts with progress/
  );
});
```

### 12.2. Unit Testing Use Cases with a Fake Repository

```ts
// enrollment/application/complete-lesson.test.ts
import { strict as assert } from "node:assert";
import { test } from "node:test";
import { Enrollment } from "../domain/enrollment";
import {
  CompleteLesson,
  type EnrollmentStore
} from "./complete-lesson";

test("commits aggregate and event upon transitioning to completed", async () => {
  const root = Enrollment.start({
    id: "enr-4",
    learnerId: "learner-4",
    courseId: "clean-architecture",
    requiredLessonIds: ["L1"]
  });

  let commits = 0;
  const fakeStore: EnrollmentStore = {
    load: async () => ({ aggregate: root, version: 7 }),
    commit: async ({ aggregate, expectedVersion, events }) => {
      commits++;
      assert.equal(expectedVersion, 7);
      assert.equal(aggregate.status, "COMPLETED");
      assert.deepEqual(events, [{
        type: "EnrollmentCompleted",
        enrollmentId: "enr-4"
      }]);
    }
  };

  const useCase = new CompleteLesson(fakeStore);
  const result = await useCase.execute({
    enrollmentId: "enr-4",
    lessonId: "L1"
  });
  assert.deepEqual(result, { kind: "UPDATED", status: "COMPLETED" });
  assert.equal(commits, 1);
});
```

A fake repository only proves that the use case **requests** commits and events per contract. It does not prove the real adapter creates transactions or blocks concurrent writes.

### 12.3. Integration Tests for the Persistence Adapter

Outer-layer tests must correspond to the port's promises:

1. Progress and status persist in the same transaction; if the second step fails, everything rolls back.
2. Two commands load the same version and commit: only one succeeds; the other receives a conflict.
3. Reloading after conflict, reapplying a still-valid command, and committing preserves earlier progress.
4. Upon transitioning to `COMPLETED`, the outbox event and aggregate state are written in the same transaction.
5. If commit fails, no "completed" event is published as if it succeeded.
6. Unique constraints and enrollment-creation rules block duplicate records per business requirements.

Depending on the system, you may also need to test isolation levels, serialization, transaction timeouts, retry handling, and crash recovery. Completing those tests belongs to repository implementation and does not replace domain unit tests.

## 13. Refactoring from CRUD Entities to Right-Sized Aggregates

If a system currently lets multiple controllers directly edit the `enrollments` table, follow this roadmap:

**Step 1 — Gather invariants from real behavior.** List states, allowed actions, and pre/postconditions. Confirm cancellation, duplicate completions, course edits, and re-enrollment cases with stakeholders.

**Step 2 — Locate every existing write path.** Which controllers, background jobs, consumers, crons, and migrations update status or progress? A new aggregate fails if direct update paths still bypass it.

**Step 3 — Write tests protecting existing behaviors.** Especially verify final-lesson completion, cancellation, and repeated commands.

**Step 4 — Create the root and move behavior into the domain.** Use business-named methods instead of open setters. Keep identity, invariants, and internal collections encapsulated.

**Step 5 — Define repository ports and transaction boundaries.** Use cases load the aggregate, call the domain, and request commit with expected version. Adapters map snapshots and persist atomically.

**Step 6 — Migrate write paths to the new use cases.** Remove direct ORM updates that bypass invariants. Bulk update jobs must also run through valid commands or rule-governed migrations.

**Step 7 — Measure contention and loading cost.** If an aggregate grows too large or version conflicts spike unusually, revisit boundaries, split independent lifecycles, and design coordination for genuinely cross-boundary invariants.

**Step 8 — Lock dependency direction.** Verify the domain imports no SQL/HTTP/ORM, the application imports no adapters, and the composition root wires concrete implementations. Enforce import rules or dependency graphs in CI where suitable.

Introducing aggregates can change data models or commit patterns. Preserve existing data during migration, especially records that previously violated invariants; never blindly `restore` them and ignore failures. Make explicit business decisions to clean up or migrate legacy records.

## 14. Exercise: Limiting Seats in a Class Session

A platform offers live sessions with these rules:

- Each session has at most 30 confirmed seats.
- When a learner enrolls, the system returns `CONFIRMED` only if a seat was actually secured.
- Two concurrent requests must never push confirmed seats past 30.
- Learners may cancel before class starts; a valid cancellation frees one seat.
- The system may send an email after seat confirmation, but email failure must not roll back the reservation.

**Practice Tasks:**

1. Identify which invariants belong inside the consistency boundary: remaining seats non-negative, confirmed seats never exceeding capacity, one learner not holding two seats for the same session.
2. Choose an aggregate root or suitable atomic write mechanism. Should full learner profiles be pulled into the session root?
3. Define two business commands `reserveSeat` and `releaseSeat` along with repeated-call behavior.
4. Describe how to ensure two concurrent requests cannot exceed capacity.
5. Propose boundaries between seat confirmation, data persistence, and notification sending.
6. Outline three unit tests and two critical integration tests.

### Solution Hints

One option is making `CourseSessionCapacity` the root managing capacity and reserved seats, with commands `reserveSeat(learnerId)` and `releaseSeat(learnerId)`. If a session's learner count is small and bounded, the root can hold a set of reserved IDs. However, at larger scale or high contention, consider transactional seat-allocation mechanics and unique constraints in storage rather than loading full profiles.

**Invariants must be guaranteed at commit time:** `confirmedSeats <= capacity` and no two active reservations for the same learner/session. Version checks, row locks, or conditional statements can reject the 31st command. A `SELECT COUNT(*)` before `INSERT` without concurrency protection is insufficient.

If `Enrollment` and `CourseSessionCapacity` are separate aggregates, the use case must define intermediate states and coordination order (reserve seat, then confirm enrollment, with rollback/compensation if a step fails). Under a strict "confirm immediately and never exceed" guarantee, never rely solely on eventually consistent read projections to compute remaining seats.

Recording an email request via an outbox after successful reservation is a sound direction. The email consumer needs deduplication; seat reservation does not depend synchronously on the email SDK.

**Suggested tests:** root rejects the 31st reservation, repeated command claims no extra seat, cancellation frees exactly one seat; integration tests run two transactions competing for the final seat and verify unique constraints, state, and outbox consistency on transaction rollback.

## 15. Checklist for Identifying Aggregates in Clean Architecture

- **Invariants:** Which states must always agree together once a command finishes?
- **Boundaries:** Which entities/value objects genuinely participate in that invariant, and which have independent lifecycles?
- **Root:** Is there a single entry point for all internal changes? Are any setters or SQL paths still bypassing policy?
- **Behavior:** Are root methods named after business actions rather than raw CRUD operations?
- **Snapshots:** Are lists, references, and state encapsulated so external code cannot mutate them directly?
- **Atomicity:** Does storage persist all internal aggregate parts within an appropriate transaction?
- **Concurrency:** Are version checks, locks, or equivalent mechanisms in place to prevent lost updates and over-limit writes?
- **Other aggregates:** Are they referenced by ID with clear communication rules? Are any cross-boundary invariants explicitly addressed?
- **Events:** Are domain/integration events durably recorded and dispatched post-commit as promised?
- **Performance:** Is the root small enough to load/save without excessive contention or bottlenecks?
- **Testing:** Are there domain unit tests for invariants and integration tests for transactions, concurrency, and outbox?
- **Dependency Rule:** Is the domain independent of ORMs, HTTP, and frameworks; does the application depend on ports rather than concrete adapters?

## 16. Conclusion

An aggregate is a **business consistency boundary**, not a new name for a group of tables or a directory layout. When multiple states must change together to protect an invariant, place them under one aggregate root with clear behavior and encapsulated state. When objects have independent lifecycles, consider splitting aggregates and coordinating via IDs, use cases, events, or appropriate transactions.

In Clean Architecture, **entities/aggregates define what is permitted**, **use cases coordinate when to act**, **ports describe load/save needs**, **adapters guarantee actual commits**, and **the composition root wires concrete dependencies**. In-memory invariants must pair with transactions, concurrency control, and integration tests to remain true when concurrent requests run.

The question to answer before grouping entities into an aggregate is: **"Which data must satisfy a consistency rule immediately within a single command, and can one root protect that rule without pulling in objects that have independent lifecycles?"**
