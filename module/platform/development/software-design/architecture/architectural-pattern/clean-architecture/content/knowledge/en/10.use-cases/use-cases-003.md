# Orchestrating Data Loading, Domain Behavior Invocation, and Persistence

## 1. Where Do Use Cases Sit in Clean Architecture?

A learner clicks **"Mark as completed"** after finishing a lesson module. Behind that seemingly simple action, the system must verify whether the enrollment exists, whether the learner is authorized to update it, whether the lesson belongs to the enrollment, and—if this is the final lesson—whether the entire course enrollment should transition to `COMPLETED`. Finally, valid changes must be saved without losing updates from a concurrent request.

You could put all of this into an HTTP controller or call SQL directly from an entity. But doing so couples business policy to UI and infrastructure, making it hard to test, hard to reuse via CLI or events, and costly to swap technologies. In **Clean Architecture**, a **use case** (or *application interactor*) is responsible for orchestrating an actor's goal:

1. **Load the right data/state** through inner-owned contracts.
2. **Ask entities, aggregates, or domain services to execute business behavior** and return a decision.
3. **Persist valid changes**, along with required side effects to record, through the appropriate persistence contract.
4. **Return an application-meaningful outcome** so outer adapters can render it as HTTP, CLI, events, or another UI.

It is an **application workflow**, not a copy of the controller, nor a place to rewrite every domain invariant. The use case knows *when and in what order* behaviors must occur; the domain knows *which states or transitions are allowed*; adapters know *how to read and write using specific technologies*.

> **Mental model:** The use case is the coordinator. The domain is where business decisions are made and invariants are protected. Repositories/ports supply required I/O capabilities; adapters implement those capabilities; the composition root assembles them into a running system.

## 2. Separating Responsibilities Across Layers

| Responsibility | Owning Component | Example |
| --- | --- | --- |
| Receive HTTP request, validate JSON format, return HTTP status | Inbound adapter/controller | Read `lessonId` from route, map outcome to response code |
| Establish authenticated identity | Authentication boundary; use case enforces authorization checks | Extract `authenticatedLearnerId` from verified session/token |
| Determine sequence of load, authorization, domain invocation, and save | **Application use case** | `CompleteLesson.execute(...)` |
| Decide whether a lesson belongs to an enrollment and when the course completes | **Entity/aggregate** | `Enrollment.recordLessonCompletion(...)` |
| Load/save aggregate via inner contract | **Outbound port** | `EnrollmentRepository.loadById` and `save` |
| Execute SQL, manage transactions, versions, record mapping | **Persistence adapter** | `SqlEnrollmentRepository` |
| Notify certificate system after commit | Event publisher/adapter | Read outbox, deliver `EnrollmentCompleted` to consumers |
| Instantiate drivers, SDKs, adapters, use cases, and controllers | **Composition root** | `bootstrap/main.ts` |

A `CompleteLesson.execute` function may be relatively short while still playing a distinct role: it coordinates **one complete use case**. Conversely, an `EnrollmentManager` class that merely forwards calls through three layers adds no architectural value on its own.

### 2.1. The Dependency Rule Must Be Reflected in Source Code

```mermaid
flowchart LR
    HTTP["HTTP / CLI / Event adapter"] --> USE["Application<br/>CompleteLesson + Repository port"]
    DB["SQL Repository adapter"] --> USE
    USE --> DOM["Domain<br/>Enrollment aggregate"]
    ROOT["Composition root"] --> HTTP
    ROOT --> DB
    ROOT --> USE
    ROOT --> DOM
```

Solid arrows represent **source code dependencies**, not runtime call direction. At runtime, the use case calls an instance of `SqlEnrollmentRepository` through an interface. Yet the SQL class imports the application contract; the use case **never imports** SQL classes, ORMs, or frameworks.

The use case can use domain classes like `Enrollment` directly. There is no need to create an `IEnrollment` interface just to "have enough layers"; dependencies toward databases and SDKs are what need inversion via ports.

## 3. Writing Business Scenarios Before Coding

We will build the **Record Lesson Completion** feature with rules confirmed for this lesson:

- Each enrollment specifies one learner and a fixed list of required lessons set at enrollment time.
- Only the authenticated learner owning the enrollment may record progress on it.
- Lessons outside the required list are not recorded as progress for that enrollment.
- A cancelled enrollment accepts no further progress.
- Recording an already-completed lesson is idempotent (leaves state unchanged) and does not re-emit completion events.
- When the last required lesson is recorded, `Enrollment` transitions to `COMPLETED`.
- When transitioning to completed **for the first time**, the system records an `EnrollmentCompleted` event in the same transaction as the state save, so the certificate system can process it after commit.

Out of scope for this example: grading, changing required lessons mid-course, manual instructor completion, or concurrent edits by multiple owners. If the product requires those behaviors, invariants and use case contracts must be re-analyzed.

### 3.1. Semantically Meaningful Inputs and Outcomes

**Application input** consists of `enrollmentId`, `lessonId`, and `authenticatedLearnerId` established at the authentication boundary. Never trust an arbitrary `learnerId` field in a JSON body to decide update authorization.

**Application outcomes** include:

| Outcome | Meaning |
| --- | --- |
| `NOT_FOUND` | No enrollment found for the ID |
| `FORBIDDEN` | Caller is not authorized to update this enrollment |
| `UNKNOWN_LESSON` | Lesson is not in the enrollment's required list |
| `CANCELLED` | Enrollment is cancelled; progress cannot be recorded |
| `ALREADY_RECORDED` | Lesson was previously recorded; no save or new event needed |
| `RECORDED` | New progress committed; enrollment remains in progress |
| `ENROLLMENT_COMPLETED` | Progress committed and enrollment completed for the first time |
| `CONFLICT` | Data was modified by another request before commit; must not report success |

`NOT_FOUND` and `FORBIDDEN` may both be mapped to HTTP 404 to avoid disclosing the existence of private resources; that is a security decision for the adapter/application. SQL timeouts or corrupted data must never automatically turn into one of these business rejection outcomes.

### 3.2. Main Processing Flow

```mermaid
flowchart TD
    START["Receive command from inbound adapter"] --> LOAD["Repository.loadById"]
    LOAD --> FOUND{Exists?}
    FOUND -- No --> NF["NOT_FOUND"]
    FOUND -- Yes --> AUTH{Learner owns it?}
    AUTH -- No --> DENY["FORBIDDEN"]
    AUTH -- Yes --> RULE["Enrollment.recordLessonCompletion"]
    RULE --> DECIDE{Domain decision}
    DECIDE -- Rejected --> REJECT["UNKNOWN_LESSON / CANCELLED"]
    DECIDE -- Already recorded --> SAME["ALREADY_RECORDED"]
    DECIDE -- Changed --> SAVE["Repository.save<br/>expectedVersion + events"]
    SAVE --> COMMIT{Commit succeeded?}
    COMMIT -- No, version mismatch --> CONFLICT["CONFLICT"]
    COMMIT -- Yes --> FULL{Just completed course?}
    FULL -- No --> OK["RECORDED"]
    FULL -- Yes --> DONE["ENROLLMENT_COMPLETED"]
```

These nodes represent orchestration steps, not a requirement that every step become a separate class. Key takeaway: **the use case does not compute the completed lesson set itself or directly assign `COMPLETED`**. Those rules belong to the aggregate.

## 4. Step 1 — Loading State from an Outbound Port

A command updating progress needs to load **enough state to check invariants**: ID, owning learner, required lessons, completed lessons, and enrollment status.

The use case does not need table names like `enrollment_lesson_progress`, ORM relations, or SQL queries. It needs a meaningful contract:

```ts
export interface EnrollmentRepository {
  loadById(enrollmentId: string): Promise<LoadedEnrollment | null>;
  save(command: SaveEnrollment): Promise<"SAVED" | "VERSION_CONFLICT">;
}
```

Because this command updates an aggregate, the repository loads a **valid aggregate** and a **version** for concurrency control. For paginated learning history views, a query/read model returning DTOs can be much more efficient than reconstituting many aggregates; not every read operation must go through a command repository.

### 4.1. "Not Found" Differs from "Unable to Read"

`loadById` returns `null` only when the authoritative data source confirms the enrollment does not exist. If the database disconnects, a query times out, or stored data is inconsistent, the adapter must represent the failure differently—such as throwing a standardized infrastructure error. Catching all exceptions and returning `null` causes the use case to mistake an operational outage for a business outcome.

### 4.2. Do We Really Need to Load All Data?

No. Load only the facts needed for the aggregate's decisions and invariants. If the application has a learner profile with hundreds of attributes, the lesson-completion use case does not need addresses, avatars, or payment histories.

At the same time, trimming too much data to "optimize" can cause the domain to decide incorrectly. Select data based on the **invariants to protect**, not the convenience of an existing query.

## 5. Step 2 — Invoking Domain Behavior Instead of Replacing Domain with CRUD

Let's model `Enrollment` as a simple aggregate. The code below encapsulates basic invariants without depending on a database:

```ts
// enrollment/domain/enrollment.ts
export type EnrollmentStatus = "ACTIVE" | "COMPLETED" | "CANCELLED";

export type EnrollmentSnapshot = Readonly<{
  id: string;
  learnerId: string;
  requiredLessonIds: readonly string[];
  completedLessonIds: readonly string[];
  status: EnrollmentStatus;
}>;

export type RecordCompletionDecision =
  | Readonly<{ kind: "REJECTED"; reason: "UNKNOWN_LESSON" | "CANCELLED" }>
  | Readonly<{ kind: "UNCHANGED" }>
  | Readonly<{ kind: "UPDATED"; becameCompleted: boolean }>;

export class Enrollment {
  private readonly enrollmentId: string;
  private readonly ownerId: string;
  private readonly required: Set<string>;
  private readonly completed: Set<string>;
  private currentStatus: EnrollmentStatus;

  private constructor(snapshot: EnrollmentSnapshot) {
    const { id, learnerId, requiredLessonIds, completedLessonIds, status } =
      snapshot;
    if (!id.trim() || !learnerId.trim() ||
        !requiredLessonIds.length ||
        requiredLessonIds.some((lessonId) => !lessonId.trim()) ||
        new Set(requiredLessonIds).size !== requiredLessonIds.length) {
      throw new Error("Invalid enrollment identity or required lessons");
    }

    const required = new Set(requiredLessonIds);
    const completed = new Set(completedLessonIds);
    if (completed.size !== completedLessonIds.length ||
        completedLessonIds.some((lessonId) => !required.has(lessonId))) {
      throw new Error("Invalid completed lessons");
    }

    const allDone = required.size === completed.size;
    if (allDone !== (status === "COMPLETED")) {
      throw new Error("Enrollment status conflicts with progress");
    }

    this.enrollmentId = id;
    this.ownerId = learnerId;
    this.required = required;
    this.completed = completed;
    this.currentStatus = status;
  }

  static restore(snapshot: EnrollmentSnapshot): Enrollment {
    return new Enrollment(snapshot);
  }

  get learnerId(): string {
    return this.ownerId;
  }

  get status(): EnrollmentStatus {
    return this.currentStatus;
  }

  recordLessonCompletion(lessonId: string): RecordCompletionDecision {
    if (this.currentStatus === "CANCELLED") {
      return { kind: "REJECTED", reason: "CANCELLED" };
    }
    if (!this.required.has(lessonId)) {
      return { kind: "REJECTED", reason: "UNKNOWN_LESSON" };
    }
    if (this.completed.has(lessonId)) {
      return { kind: "UNCHANGED" };
    }

    // All lessons of a COMPLETED enrollment are already in completed.
    // Therefore this mutating branch only runs in the ACTIVE state.
    this.completed.add(lessonId);
    const becameCompleted = this.completed.size === this.required.size;
    if (becameCompleted) {
      this.currentStatus = "COMPLETED";
    }
    return { kind: "UPDATED", becameCompleted };
  }

  snapshot(): EnrollmentSnapshot {
    return {
      id: this.enrollmentId,
      learnerId: this.ownerId,
      requiredLessonIds: [...this.required],
      completedLessonIds: [...this.completed],
      status: this.currentStatus
    };
  }
}
```

**What the domain protects on its own:**

- Refuses to record a lesson not belonging to the enrollment.
- Refuses to alter progress on a cancelled enrollment.
- Refuses to inflate progress when receiving the same lesson again.
- When the last lesson completes, status and progress change **in a single behavior**.
- Refuses to reconstitute an aggregate from a snapshot marked `COMPLETED` while missing required lessons.
- Callers only receive array copies via `snapshot()`; they cannot mutate internal private `Set` instances directly.

The example assumes required lessons are fixed per enrollment. If the curriculum allows changing required lesson versions mid-term, a dedicated business command is needed to update requirements and reconcile consistency rules.

### 5.1. Why Not Put This Logic in the Use Case?

The following is an anti-pattern:

```ts
// DO NOT do this:
const record = await database.enrollments.find(id);
record.completedLessonIds.push(lessonId);
if (record.completedLessonIds.length === record.requiredLessonIds.length) {
  record.status = "COMPLETED";
}
await database.enrollments.save(record);
```

It can record unlisted lessons, double-count duplicates, ignore cancelled status, and leak ORM records into application code. When an event consumer or CLI command also updates progress, other paths can duplicate the formula inconsistently.

Instead, application calls `aggregate.recordLessonCompletion(lessonId)` and uses the **domain decision** to decide whether to persist and emit events.

## 6. Step 3 — Persisting the Aggregate via a Port with Clear Guarantees

Application needs to persist **all related changes** as one concurrency-controlled unit. We define the port types in the application layer:

```ts
// enrollment/application/complete-lesson.ts
import { Enrollment } from "../domain/enrollment";

export type LoadedEnrollment = Readonly<{
  aggregate: Enrollment;
  version: number;
}>;

export type EnrollmentCompletedEvent = Readonly<{
  type: "EnrollmentCompleted";
  enrollmentId: string;
}>;

export type SaveEnrollment = Readonly<{
  aggregate: Enrollment;
  expectedVersion: number;
  events: readonly EnrollmentCompletedEvent[];
}>;

export interface EnrollmentRepository {
  loadById(enrollmentId: string): Promise<LoadedEnrollment | null>;

  // When SAVED: persists full aggregate and outbox events
  // in the same transaction; increments version exactly once.
  // When version changed: writes nothing and returns VERSION_CONFLICT.
  save(command: SaveEnrollment): Promise<"SAVED" | "VERSION_CONFLICT">;
}
```

**`expectedVersion`** is the aggregate's version when loaded. It supports **optimistic concurrency control**: at save time, the adapter accepts the write only if the stored record still has that version.

**`events`** are the business events the use case asks to record. Here, `EnrollmentCompleted` is included only when the domain reports **just completed**. The adapter writes the event to a transactional outbox inside the same transaction as the aggregate. A publisher reads the outbox and forwards to the certificate system **after commit**, rather than calling the certificate system directly from the aggregate.

**The port contract must carry clear semantics:** `SAVED` means required data was committed according to storage design; `VERSION_CONFLICT` means state was not saved due to concurrent modification. Connection errors, transaction failures, or uncertain commit results must never be silently converted into `VERSION_CONFLICT`.

## 7. Complete Use Case: Load → Domain Behavior → Save

With domain and ports in place, the full orchestration fits cleanly into one interactor:

```ts
// enrollment/application/complete-lesson.ts (continued)
export type CompleteLessonInput = Readonly<{
  enrollmentId: string;
  lessonId: string;
  authenticatedLearnerId: string;
}>;

export type CompleteLessonResult =
  | Readonly<{ kind: "NOT_FOUND" | "FORBIDDEN" | "ALREADY_RECORDED" }>
  | Readonly<{ kind: "REJECTED"; reason: "UNKNOWN_LESSON" | "CANCELLED" }>
  | Readonly<{ kind: "RECORDED" | "ENROLLMENT_COMPLETED" | "CONFLICT" }>;

export class CompleteLesson {
  constructor(private readonly repository: EnrollmentRepository) {}

  async execute(input: CompleteLessonInput): Promise<CompleteLessonResult> {
    // Step 1: Load via application-owned port.
    const loaded = await this.repository.loadById(input.enrollmentId);
    if (loaded === null) return { kind: "NOT_FOUND" };

    // Application authorization check on authenticated identity.
    if (loaded.aggregate.learnerId !== input.authenticatedLearnerId) {
      return { kind: "FORBIDDEN" };
    }

    // Step 2: Ask the aggregate to apply business rules.
    const decision = loaded.aggregate.recordLessonCompletion(input.lessonId);
    if (decision.kind === "REJECTED") {
      return { kind: "REJECTED", reason: decision.reason };
    }
    if (decision.kind === "UNCHANGED") {
      return { kind: "ALREADY_RECORDED" };
    }

    // Emit completion event only on first transition to COMPLETED.
    const events: readonly EnrollmentCompletedEvent[] =
      decision.becameCompleted
        ? [{
            type: "EnrollmentCompleted",
            enrollmentId: input.enrollmentId
          }]
        : [];

    // Step 3: Atomically commit aggregate + outbox against loaded version.
    const result = await this.repository.save({
      aggregate: loaded.aggregate,
      expectedVersion: loaded.version,
      events
    });
    if (result === "VERSION_CONFLICT") {
      return { kind: "CONFLICT" };
    }

    return {
      kind: decision.becameCompleted
        ? "ENROLLMENT_COMPLETED"
        : "RECORDED"
    };
  }
}
```

### 7.1. Reading Each Branch of the Use Case

1. **Not found:** does not invoke domain or save.
2. **Forbidden:** alters no state; authorization lives in application based on trusted identity.
3. **Domain rejected:** produces no side effects and returns the business reason.
4. **Duplicate command:** domain returns `UNCHANGED`, use case skips `repository.save`; this prevents re-emitting completion events.
5. **Domain updated:** use case prepares events if status transitioned and requests save.
6. **Commit conflict:** must not return `RECORDED` because this request's change was not committed.
7. **Commit succeeded:** returns the application state derived from domain decision and repository guarantee.

The use case imports no `PrismaClient`, `Express.Request`, email libraries, or certificate SDKs. It **does not directly mutate aggregate collections**, **does not write SQL**, and **does not call the certificate system**. That is the direct payoff of clean boundaries.

### 7.2. A Use Case's Responsibility Is More Than Three Method Calls

Beyond the core three steps, a use case may manage operation permissions, step ordering, transaction boundaries via ports, outcome interpretation, and deciding which side effects must be recorded. It can coordinate multiple aggregates or multiple ports if requirements confirm it.

What **not to do** is duplicate aggregate invariants as redundant conditions inside the use case. If orchestration starts accumulating state calculations and transitions belonging to a single aggregate, that is a signal to move behavior into the domain.

## 8. Persistence Adapter Guarantees Atomicity and Concurrency

This is where **a `save` call on an interface** is separated from **a genuinely safe transaction**.

Suppose the data model uses two tables `enrollments` and `enrollment_lesson_completions`, and a third table `outbox_events` holds events for external systems. An adapter implementing `EnrollmentRepository.save` can:

1. Start a transaction.
2. Check and update the root with `id = ? AND version = expectedVersion`; increment version.
3. Persist completed lessons matching the aggregate's new snapshot **inside the same transaction**.
4. Insert required outbox events with an event ID or deduplication mechanism.
5. Commit; if any step fails, roll back. If the version did not match, roll back and return `VERSION_CONFLICT`.

The pseudocode below illustrates the transaction contract; it is not a specific ORM API:

```ts
// enrollment/adapters/persistence/sql-enrollment-repository.ts
// Database/Transaction/VersionConflict types are assumed at the adapter.
async function saveEnrollmentAtomically(
  db: Database,
  command: SaveEnrollment
): Promise<"SAVED" | "VERSION_CONFLICT"> {
  try {
    await db.transaction(async (tx) => {
      const snapshot = command.aggregate.snapshot();
      const affected = await tx.updateEnrollmentIfVersionMatches({
        id: snapshot.id,
        expectedVersion: command.expectedVersion,
        nextVersion: command.expectedVersion + 1,
        status: snapshot.status
      });
      if (affected !== 1) {
        throw new VersionConflict();
      }

      await tx.replaceCompletedLessons(
        snapshot.id,
        snapshot.completedLessonIds
      );
      for (const event of command.events) {
        await tx.appendOutboxEvent(event);
      }
    });
    return "SAVED";
  } catch (error) {
    if (error instanceof VersionConflict) {
      return "VERSION_CONFLICT";
    }
    throw error;
  }
}
```

**This is adapter-layer pseudocode.** In a real implementation, `Database`, `SaveEnrollment`, `VersionConflict`, and methods on `tx` must be defined/imported; the driver/ORM must support real transactions and rollback when the callback throws. `replaceCompletedLessons` must perform protected writes inside the same transaction without clobbering another valid commit's data.

### 8.1. Why Load-Then-Save Alone Is Not Enough

Two requests A and B can both read version 5:

| Time | Request A | Request B |
| --- | --- | --- |
| T1 | Loads enrollment, version 5 | Loads enrollment, version 5 |
| T2 | Records lesson L1 in its own snapshot | Records lesson L2 in its own snapshot |
| T3 | Commits version 5 → 6 successfully | Not yet committed |
| T4 | — | Attempts commit with expectedVersion = 5, hits conflict |
| T5 | — | May reload version 6 and apply L2 if business allows |

If B overwrites using snapshot version 5 without checking version, A's L1 progress can be lost (*lost update*). The domain protects the state of a single in-memory instance; **the repository adapter must protect state across competing concurrent instances**.

```mermaid
sequenceDiagram
    participant Client as HTTP Adapter
    participant UC as CompleteLesson
    participant Repo as EnrollmentRepository
    participant Domain as Enrollment
    Client->>UC: execute(enrollmentId, lessonId, authenticatedLearnerId)
    UC->>Repo: loadById(enrollmentId)
    Repo-->>UC: aggregate + version 5
    UC->>Domain: recordLessonCompletion(lessonId)
    Domain-->>UC: UPDATED / becameCompleted
    UC->>Repo: save(aggregate, expectedVersion=5, events)
    alt Commit succeeded
        Repo-->>UC: SAVED
        UC-->>Client: RECORDED / ENROLLMENT_COMPLETED
    else Another request changed version
        Repo-->>UC: VERSION_CONFLICT
        UC-->>Client: CONFLICT
    end
```

### 8.2. When and How to Retry?

The application may return `CONFLICT` so the client retries, or implement bounded retries in an orchestration wrapper. When retrying, **you must reload the aggregate and re-invoke domain behavior on the new state**, never resend the stale snapshot. For "record completed lesson," the retry may become `ALREADY_RECORDED` if another request just saved that same lesson.

Never blindly retry an action with external side effects such as charging a card, refunding, or sending emails. When commit/remote call outcomes are uncertain due to dropped responses, use idempotency keys, reconciliation, or intermediate states per the business contract.

### 8.3. Internal Transactions Do Not Span External Services

Saving `Enrollment` and outbox rows in one SQL transaction **does not enroll** the certificate system in that transaction. The publisher processes after commit and may deliver duplicates if acknowledgments are lost. Consumers need idempotency strategies based on event ID or business keys.

Therefore, `ENROLLMENT_COMPLETED` means **the enrollment was saved as completed and the event to publish was durably recorded**, **not** that the certificate PDF was already generated or the email already sent.

## 9. Inbound Adapter and Composition Root

### 9.1. Controllers Translate Protocols Without Processing Business Rules

An inbound adapter receives authenticated details and turns them into a command:

```ts
// enrollment/adapters/http/complete-lesson-controller.ts
import { type CompleteLesson } from "../../application/complete-lesson";

type AuthenticatedHttpInput = Readonly<{
  sessionLearnerId: string;
  routeEnrollmentId: string;
  routeLessonId: string;
}>;

export class CompleteLessonController {
  constructor(private readonly useCase: CompleteLesson) {}

  async handle(request: AuthenticatedHttpInput) {
    return this.useCase.execute({
      enrollmentId: request.routeEnrollmentId,
      lessonId: request.routeLessonId,
      authenticatedLearnerId: request.sessionLearnerId
    });
  }
}
```

This example omits concrete `Express.Request` or `FastifyRequest` types to focus on mapping. A real HTTP adapter must validate formats, extract identity from trusted middleware, enforce authorization policies, and translate outcomes to appropriate statuses/responses.

A reference mapping option:

| Use Case Outcome | Possible HTTP Mapping |
| --- | --- |
| `RECORDED`, `ENROLLMENT_COMPLETED` | 200 OK or 204 No Content |
| `ALREADY_RECORDED` | 200 OK to keep repeated action idempotent |
| `NOT_FOUND` | 404 Not Found |
| `FORBIDDEN` | 403 Forbidden or 404 to avoid resource enumeration |
| `UNKNOWN_LESSON`, `CANCELLED` | 409 Conflict or appropriate domain error |
| `CONFLICT` | 409 Conflict with retry guidance |
| Transient database/network error | Service error response per observability and retry policy |

These mappings depend on the actual API contract; the use case needs no knowledge of 200/403/409 codes or JSON shapes.

### 9.2. The Composition Root Knows Concrete Adapters

```ts
// bootstrap/main.ts — wiring illustration, not a complete program
const repository = new SqlEnrollmentRepository(databaseConnection);
const completeLesson = new CompleteLesson(repository);
const controller = new CompleteLessonController(completeLesson);
```

Concrete classes and connections are configured at the outer edge. Later, if you swap SQL adapters or add an event consumer calling the same use case, domain policy never needs to import new technologies.

## 10. Testing the Use Case with a Fake Repository

Use case tests should verify **orchestration order and decision branches**, not SQL statements or HTTP statuses. We use fake ports to avoid booting a database. The tests below use the Node.js test runner and TypeScript; they can run once the project configures an appropriate TypeScript transpilation setup.

### 10.1. Preparing the Aggregate for Tests

```ts
// enrollment/application/complete-lesson.test.ts
import { strict as assert } from "node:assert";
import { test } from "node:test";
import { Enrollment } from "../domain/enrollment";
import {
  CompleteLesson,
  type EnrollmentRepository
} from "./complete-lesson";

function sampleEnrollment(completed: readonly string[] = []) {
  return Enrollment.restore({
    id: "enr-1",
    learnerId: "learner-1",
    requiredLessonIds: ["L1", "L2"],
    completedLessonIds: completed,
    status: completed.length === 2 ? "COMPLETED" : "ACTIVE"
  });
}

const input = {
  enrollmentId: "enr-1",
  lessonId: "L2",
  authenticatedLearnerId: "learner-1"
} as const;
```

### 10.2. Eligible: Invokes Domain and Commits with Correct Version

```ts
test("saves new progress without emitting completion event yet", async () => {
  const aggregate = sampleEnrollment();
  let saves = 0;
  const repository: EnrollmentRepository = {
    loadById: async () => ({ aggregate, version: 7 }),
    save: async ({ aggregate, expectedVersion, events }) => {
      saves++;
      assert.equal(expectedVersion, 7);
      assert.equal(aggregate.status, "ACTIVE");
      assert.deepEqual(aggregate.snapshot().completedLessonIds, ["L2"]);
      assert.deepEqual(events, []);
      return "SAVED";
    }
  };

  const result = await new CompleteLesson(repository).execute(input);
  assert.deepEqual(result, { kind: "RECORDED" });
  assert.equal(saves, 1);
});
```

### 10.3. Final Lesson: Saves Event in the Same Operation

```ts
test("final lesson transitions to COMPLETED and saves one event", async () => {
  const aggregate = sampleEnrollment(["L1"]);
  let saves = 0;
  const repository: EnrollmentRepository = {
    loadById: async () => ({ aggregate, version: 8 }),
    save: async ({ aggregate, events }) => {
      saves++;
      assert.equal(aggregate.status, "COMPLETED");
      assert.deepEqual(events, [{
        type: "EnrollmentCompleted",
        enrollmentId: "enr-1"
      }]);
      return "SAVED";
    }
  };

  const result = await new CompleteLesson(repository).execute(input);
  assert.deepEqual(result, { kind: "ENROLLMENT_COMPLETED" });
  assert.equal(saves, 1);
});
```

### 10.4. Repeated Command Does Not Call Save

```ts
test("already-recorded lesson creates no new commit or event", async () => {
  const repository: EnrollmentRepository = {
    loadById: async () => ({
      aggregate: sampleEnrollment(["L1", "L2"]),
      version: 9
    }),
    save: async () => {
      throw new Error("Save must not run for duplicate completion");
    }
  };
  assert.deepEqual(
    await new CompleteLesson(repository).execute(input),
    { kind: "ALREADY_RECORDED" }
  );
});
```

### 10.5. Ownership and Conflicts Are Verified at Application Layer

```ts
test("different learner cannot record progress", async () => {
  const repository: EnrollmentRepository = {
    loadById: async () => ({
      aggregate: sampleEnrollment(),
      version: 1
    }),
    save: async () => {
      throw new Error("Should not save when forbidden");
    }
  };
  const result = await new CompleteLesson(repository).execute({
    ...input,
    authenticatedLearnerId: "learner-other"
  });
  assert.deepEqual(result, { kind: "FORBIDDEN" });
});

test("must not report success when repository detects version conflict", async () => {
  const repository: EnrollmentRepository = {
    loadById: async () => ({
      aggregate: sampleEnrollment(["L1"]),
      version: 4
    }),
    save: async () => "VERSION_CONFLICT"
  };
  assert.deepEqual(
    await new CompleteLesson(repository).execute(input),
    { kind: "CONFLICT" }
  );
});
```

A fake repository tests outcomes, commit counts, expected versions, and emitted events. It **does not prove** that real SQL has working transactions, outbox writes, or version checks. Integration tests are needed for those guarantees.

### 10.6. Integration Tests Not to Skip

| Scenario | What Must Be Proven |
| --- | --- |
| Two requests load the same stale version | One commit succeeds, the other returns conflict; no progress lost |
| Failure inserting outbox after updating progress | Entire transaction rolls back, never reports success |
| Completing final lesson and outbox write | `COMPLETED` status and event commit together |
| Database error during load | Adapter does not return `null` as if not found |
| Event redelivered by publisher | Consumer handles duplicates per contract without unintended duplicate certificates |
| Stored snapshot in database violates invariant | Adapter/domain detects and raises error rather than silently fixing state |

## 11. Distinguishing Business Errors, Conflicts, and Technical Failures

A use case is easily botched when every error collapses into the same `false` or generic exception.

**Category 1 — Expected business outcomes:** lesson not in enrollment, enrollment cancelled, unauthorized user. Domain and application can return clearly named **result types**.

**Category 2 — Concurrency conflicts:** data changed during execution. Can be expressed as `CONFLICT` so the client reloads or the use case performs a bounded retry. It is not synonymous with the domain rejecting the action on fresh state.

**Category 3 — Infrastructure failures:** SQL disconnect, timeouts, quota exceeded, indeterminate transaction outcomes. Adapters translate to appropriate error types; application or boundary layers handle per retry/monitoring policy. Never convert these into `NOT_FOUND` or `ALREADY_RECORDED`.

**Category 4 — Invariant violations or corrupted data:** invalid snapshot, inconsistent version, or unrecoverable state. These signal errors needing handling and data investigation; never return fake business success.

### 11.1. Side Effects and Idempotency

In the progress example, `recordLessonCompletion` can accept the same lesson repeatedly without altering state. Yet network-layer retries still require thinking through **committed-but-lost-response** states.

When a client retries, the new request reloads the aggregate; if the lesson is already present, it returns `ALREADY_RECORDED`. That is reasonable if the product treats repeated commands as "ensure the lesson is recorded" without requiring identical original receipt responses. If exact receipt replay is required for a request ID, store an idempotency key and the committed result.

Never conclude that "using aggregates automatically gives exactly-once semantics." Publishing and delivering events through a message broker still require explicit delivery/deduplication design.

### 11.2. Save Results Before Performing External Work

A dangerous design is:

```ts
// DO NOT do this: may report completion before saving succeeds
await certificateApi.issueCertificate(enrollmentId);
await repository.save(enrollment);
```

If the save fails, a certificate may already have been issued while the enrollment remains incomplete. Using an outbox or an intermediate-state workflow aligned with product commitments enables clean recovery and reconciliation. Never assume a database transaction can automatically roll back HTTP calls to external services.

## 12. Three Levels of Use Case Complexity

Not every use case needs to load an aggregate, invoke domain logic, and save to SQL. These three cases prevent mechanical copying:

| Context | Appropriate Orchestration | Boundaries to Watch |
| --- | --- | --- |
| **Pure calculation:** order quote from validated inputs | Invoke domain policy and return output; no save step | HTTP/CLI adapter separated from domain, no repository needed |
| **Single-aggregate update:** complete a lesson | Load → domain behavior → save with version/outbox if needed | Invariants, atomicity, concurrency, and application ports |
| **Multi-system workflow:** refund request or certificate issuance | Load facts → domain decision → write request/intermediate state → trigger external work | Transactions do not span networks; idempotency, partial failures, saga/outbox as appropriate |

### 12.1. Outputs of Read-Only Use Cases

A progress-viewing use case may simply call a query port and return an output DTO. There is no need to reconstitute full aggregates just to fetch a paginated list. This does not violate Clean Architecture as long as the query adapter does not leak ORM/SDK DTOs into the application.

### 12.2. When Multiple Aggregates or Transaction Boundaries Are Involved

If a use case must adjust multiple independent aggregates, determine who owns the shared invariant and where steps can disconnect mid-way. A SQL transaction touching multiple aggregates can exist within a single store if designed intentionally, but side effects across multiple external systems do not become atomic simply because a use case calls them sequentially.

When multi-step workflows are unavoidable, **intermediate states, safe idempotent commands, events, and compensation/reconciliation** belong in business/application design. Do not put retry logic and vendor-specific protocols inside entities.

## 13. Common Anti-Patterns

| Anti-Pattern | Why It Is Bad | How to Fix |
| --- | --- | --- |
| **Fat controller** running SQL, checking progress, and mutating status | Couples to HTTP/framework; multiple UIs duplicate policy | Controller maps input/output, calls use case |
| **Anemic domain + God use case** mutating fields and computing all invariants | Rules unprotected by aggregate, easily bypassed by other flows | Move entity behaviors into entity/aggregate |
| **Use case importing ORM models** | Application depends on DB schema and SDK | Ports return domain aggregates/values or clean DTOs |
| **Repository holding business conditions** like course completion | Rules depend on SQL and become hard to unit test | Repository loads/saves; aggregate decides status |
| **Treating any `save()` as guaranteed success** | Hides race conditions and lost updates | Check version, transaction, and commit outcome |
| **Publishing events before commit** | Consumers may react to state that never persisted | Write outbox in same transaction, publish after commit |
| **Catching all errors and returning `NOT_FOUND`** | Database outages are misreported as missing data | Separate business outcomes from infrastructure errors |
| **One interface per method** | Adds indirection without necessarily reducing coupling | Create ports only at confirmed external capability boundaries |
| **Uncontrolled workflow retries** | Causes duplicate emails/charges or overwritten data | Idempotent commands, versions, outbox, explicit states |
| **Calling external SDKs directly inside domain** | Violates Dependency Rule, slows tests, leaks network errors into policy | Application orchestrates via ports, adapters call SDKs |

### 13.1. A Way to Recognize a Real Use Case

A use case does not need hundreds of lines of code. Check whether it defines **an actor goal, an application sequence, I/O coordination authority, outcomes, and completion conditions**. If it only wraps a pure calculation function with no real orchestration responsibilities, a plain function may suffice; do not add a service class and DI container just because a reference diagram shows a Use Cases ring.

## 14. Process for Building a Use Case from Business Requirements

**Step 1 — Identify actor and goal.** Example: "An authenticated learner wants to record completion of lesson L in enrollment E." Do not start with database calls.

**Step 2 — List outcomes and postconditions.** Which states count as success, rejection, duplicate command, or conflict? After success, what data must exist?

**Step 3 — Separate required facts and sources of truth.** For progress, we need enrollment state; for payments, we may need payment facts from another source. Avoid pulling full ORM rows into the core when only a meaningful subset is needed.

**Step 4 — Find invariants and domain behaviors.** "All lessons done means COMPLETED" belongs on `Enrollment`; rules spanning multiple aggregates may belong in a domain service if there is no natural single owner.

**Step 5 — Define ports where I/O is needed.** Repository load/save methods return appropriate types and carry explicit transaction/concurrency contracts. Never design ports from a vendor's API list.

**Step 6 — Write orchestration in the required order.** Load, authorize, call domain, branch on decision, save, and return result. Keep it readable like a short business script.

**Step 7 — Guarantee persistence in adapters.** Atomicity, unique constraints, version checks, outbox, and protocol error handling belong to the I/O implementation. Application knows *what guarantees are upheld*, not the SQL queries.

**Step 8 — Write unit and integration tests in the right places.** Fake repositories test scenarios; real databases test transactions and concurrency; HTTP adapters test mapping and authentication.

**Step 9 — Review the Dependency Rule and changeability.** Try swapping HTTP for CLI, SQL for another adapter, or adding an event trigger. If policy stays untouched while mechanisms change, your boundaries are paying off.

## 15. Exercise: Cancelling a Booking on a Learning Platform

A platform lets learners book live tutoring sessions. Each `Booking` is `CONFIRMED` or `CANCELLED`. Requirements:

- Only the learner owning the booking or an authorized admin may cancel it.
- Cancellation applies only to `CONFIRMED` bookings; cancelling an already-cancelled booking produces no further change.
- On successful cancellation, one open seat must be returned to the session.
- The system sends a notification after cancellation state is committed.
- Another request may concurrently update the booking or claim the last seat.

**Tasks:**

1. Define inputs and outputs of the `CancelBooking` use case, including unauthorized callers and update conflicts.
2. Identify the facts to load and the ports required.
3. Which rules belong on `Booking`, and which might belong to an aggregate managing session capacity?
4. Propose the order of domain calls and saves so a booking is never cancelled without returning the seat.
5. Separate cancelling the booking from sending emails; propose handling when the notification provider fails.
6. Sketch two unit tests using fake ports and specify an integration test guarding against concurrent updates.

### 15.1. Solution Guidance

**Do not assume** each booking increments seats by calling an SDK directly from the entity. Two reasonable directions exist depending on consistency boundaries:

- If policy dictates "booking and seat count must change atomically together" in one database/store, design an aggregate or transaction boundary with a clear owner. The use case loads state, invokes checked cancellation behavior, then commits both booking and seat adjustment in one atomic unit.
- If `Booking` and `SessionCapacity` live in separate aggregates/systems, the use case needs a workflow with intermediate states, compensation steps, or idempotent seat release. Never assume two `save` calls across external systems form one shared transaction.

Domain `Booking.cancel()` guards state transitions; the use case verifies the actor, orchestrates seat release, and persists per contract. The outbound adapter guarantees version/transaction safety at write time. Emails are recorded via outbox/events after commit to avoid synchronous coupling to the notification provider.

Unit tests should assert: unauthorized callers never trigger saves; repeated cancel requests do not release extra seats; conflicts never report cancellation success. Integration tests should run two concurrent requests or simulate a failure on seat adjustment to prove consistency is preserved.

## 16. Checklist for Reviewing the Load → Domain → Save Flow

- **Goal:** Does the use case represent one meaningful action for an actor?
- **Facts:** Are loaded inputs from the right source of truth and sufficient to enforce invariants?
- **Authorization:** Does identity come from a trusted authentication boundary rather than self-declared client input?
- **Domain:** Does the use case invoke aggregate/domain service behavior instead of assigning status or recomputing invariants directly?
- **Outcomes:** Does it distinguish success, rejection, duplicate command, conflict, and infrastructure errors?
- **Ports:** Are read/write contracts owned by the side needing the capability, free of ORM/SDK/HTTP types?
- **Atomicity:** Are internal aggregate states and required outbox events committed in the same transaction?
- **Concurrency:** Are versions/locks/unique constraints in place to prevent lost updates or duplicate writes?
- **Idempotency:** How are retried commands or post-commit lost responses handled?
- **Side effects:** Does it avoid calling external systems before knowing the commit succeeded?
- **Testing:** Are there unit tests for use case branches and integration tests for transactions/adapters?
- **Dependency Rule:** Do domain and application avoid importing frameworks, concrete SQL adapters, SDKs, and vendor DTOs?

## 17. Conclusion

In Clean Architecture, a use case **orchestrates one complete application action**: loading appropriate state, checking authorization when required, invoking entity/aggregate/domain service behaviors, persisting valid changes, and returning a meaningful outcome. Use cases **do not replace the domain in deciding invariants** and **do not replace adapters in performing technical I/O**.

For commands updating an aggregate, **load → domain behavior → save** is readable and easy to test, but it is only trustworthy when the persistence contract explicitly addresses atomicity, concurrency control, error handling, and post-commit side effects. Application owns ports; adapters implement transactions/SQL/SDKs; the composition root wires components following the Dependency Rule.

Use this question to review any use case: **"Can I read `execute()` like a concise business script, where every critical state rule is protected by the domain and every read/write mechanism sits behind a contract with explicit guarantees?"**
