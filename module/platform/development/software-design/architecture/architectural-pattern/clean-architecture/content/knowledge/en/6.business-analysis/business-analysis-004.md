# Finding Invariants, Valid States, and Allowed Transitions

## 1. From Business Requirements to a Testable Model

In a learning platform, the requirement "learners can enroll in a course" looks simple at first glance. Yet the system must answer many additional questions:

- In what course state is enrollment permitted?
- Once a learner submits an enrollment, can they submit another?
- Who is authorized to approve or reject an enrollment?
- Can a pending enrollment be cancelled? What about a completed enrollment?
- When is "completed" recorded? What evidence is required?
- If an approval request and a cancellation request arrive simultaneously, how is the final outcome guaranteed?

This is **business analysis** work done before deciding on controllers, database tables, or frameworks. In Clean Architecture, those analysis outcomes become **domain rules**, **invariants**, **valid states**, and **allowed transitions**. Use cases coordinate execution; adapters perform I/O; the composition root wires dependencies per the **Dependency Rule**.

This lesson focuses on methods for discovering and expressing rules so that:

1. Valid business states are clearly identifiable.
2. Every action has defined preconditions, outcomes, and errors.
3. Invalid behavior is blocked right where the rule is owned.
4. Rules can be tested without running a UI, database, or framework.
5. Cross-record invariants remain protected under concurrent requests.

Throughout the lesson, the running example is a **course enrollment workflow with approval**. This is an illustrative model; in real implementations, verify all conditions with someone who understands the product's business domain.

## 2. Distinguishing Four Core Concepts

### 2.1. Business Rule

A **business rule** states what the organization or product requires the system to obey.

Example:

> Only an administrator assigned to the course has authority to approve a pending enrollment.

A rule typically names the **subject**, **condition**, **action**, and **outcome**. Some rules belong to an entity; others span multiple data sources or must be checked in a use case before calling the domain.

### 2.2. Invariant

An **invariant** is a condition that must always hold true whenever the model commits to a valid business state. In entity/aggregate design, we typically require invariants to hold **before and after every public business operation**, especially in committed state.

Examples:

- An enrollment has **exactly one** status from the defined set of statuses.
- An enrollment in `COMPLETED` status must have valid completion confirmation details.
- There must not be two enrollments for the same learner–course pair, **if that is indeed the confirmed policy**.

An invariant does not mean "data may never change." Enrollment status can transition from `PENDING` to `ACTIVE`; **the validity conditions** are what must always be preserved.

### 2.3. Valid State

A **valid state** is a data configuration accepted by the model that satisfies its corresponding invariants.

For example, for an enrollment:

- `PENDING`: submitted and awaiting a decision.
- `ACTIVE`: approved and in effect.
- `REJECTED`: declined.
- `CANCELLED`: cancelled.
- `COMPLETED`: completed with all requirements satisfied.

Defining the set of valid status values is only the first step. You must also know **which fields must accompany each state**: if status is `COMPLETED` without a completion timestamp, the model is inconsistent even though the `status` value belongs to a valid enum.

### 2.4. State Transition

A **state transition** describes an allowed action moving an entity from its current state to a target state **when guard conditions are satisfied**.

Example:

`PENDING --approve--> ACTIVE`

This transition is permitted only if the enrollment is actually pending approval, the requester has authority, and any additional business conditions are satisfied.

A transition typically has:

| Element | Meaning | Example |
| --- | --- | --- |
| **Source state** | Where is the entity currently? | `PENDING` |
| **Command / action** | Who is requesting what? | `ApproveEnrollment` |
| **Guard** | Which conditions must be true? | Must be `PENDING`; approver is authorized |
| **Target state** | What does the entity become? | `ACTIVE` |
| **Updated data** | Which fields are recorded? | `approvedBy`, `approvedAt` if policy requires |
| **Domain event** | What fact just happened? | `EnrollmentApproved` |
| **Error when invalid** | How does it respond? | `INVALID_TRANSITION` or `NOT_AUTHORIZED` |

A **guarded transition** differs from directly mutating a status column: it expresses the **meaning and business conditions** of the change.

## 3. How Do Invariants, Guards, and Cross-Object Rules Differ?

Not every rule should be written as a conditional inside a `setStatus` method.

| Rule Category | Question | Example | Where Usually Checked |
| --- | --- | --- | --- |
| **Structural invariant** | Which object configurations are considered valid? | Non-empty IDs; `COMPLETED` has `completedAt` | Constructor/factory, entity, or value object |
| **Lifecycle invariant** | Which states may appear? | Cannot return to `PENDING` after `REJECTED` | Entity / domain policy |
| **Transition guard** | Can this specific command run right now? | Only `PENDING` can call `approve()` | Entity business method |
| **Fact-dependent policy** | Does it require data outside the entity? | Sufficient lessons completed before completion | Domain policy given supplied facts |
| **Cross-record invariant** | Must multiple records satisfy a shared constraint? | No duplicate enrollments for the same learner and course | Use case + port contract + adapter transaction/constraint |
| **Temporal rule** | At what point in time must the condition hold? | Close enrollment after deadline | Domain receives timestamp as input; use case provides it |
| **Authorization** | Who may perform the action? | Approver must have permissions on the course | Authentication in adapter; authorization policy in application/domain depending on semantics |

For example, "the course must be open **at the time the request is submitted**" is a **creation-time guard**. Do not accidentally turn it into an invariant claiming "every existing enrollment must belong to a currently open course": a course may close **after** valid enrollments already exist.

Similarly, "may only complete once requirements are met" needs to specify **at which transition point completion evidence is evaluated** and whether that evidence must be stored for auditing.

## 4. Workflow for Eliciting Rules from Domain Experts

A requirement may be phrased in UI terms: "Show the Approve button when needed." To uncover invariants, probe deeper into conditions and actual behaviors.

### Step 1 — Identify Goals, Actors, and Domain Language

List concrete goals: submit enrollment, approve, reject, cancel, record completion. Identify who performs each: learner, course administrator, automated system.

Align terminology:

- **Course** is the product being enrolled in.
- **Enrollment** is the business relationship between one learner and one course.
- **Approval** is the decision making an enrollment active.
- **Completion** is the outcome after satisfying learning requirements.

If stakeholders use "registration" and "enrollment" for two different workflows, document that distinction explicitly. Never give two distinct behaviors the same name `update()` just because they modify the same table.

### Step 2 — Gather Stories and Events That Have Occurred

Ask about concrete cases: "Why was an enrollment last rejected?", "What happens when a learner cancels after approval?", "Are there cases requiring a retake after completion?"

A simple event table helps capture this:

| Business Event | What Happened Before? | Candidate Rules |
| --- | --- | --- |
| `EnrollmentSubmitted` | Learner submitted a request | Complete data, course accepts enrollments |
| `EnrollmentApproved` | Authorized person approved | Previously `PENDING` |
| `EnrollmentRejected` | Request was declined | Only applies when pending; may require a reason |
| `EnrollmentCancelled` | Learner or admin cancelled | Which states allow cancellation? |
| `EnrollmentCompleted` | Learning requirements achieved | Must be `ACTIVE` with qualifying evidence |

An **event** describes what happened; a **command** describes a request to do something. Do not name a command `EnrollmentApproved` when you are actually asking the system to review an enrollment.

### Step 3 — Write Each Rule as a Testable Statement

A helpful template:

> When [subject is in state/condition X], if [additional condition Y], then [action Z] is allowed/rejected and the system must guarantee [outcome W].

Example:

> When an enrollment is in `PENDING` status, if the actor is authorized to approve the course, then the approve command transitions the enrollment to `ACTIVE` and records the approver.

From this sentence, you can derive tests for both the allowed path and the rejected paths.

### Step 4 — Ask About Exceptions, Timing, and Concurrency

Questions that routinely uncover unspoken rules:

- What happens if the exact same command is sent twice?
- What if two people edit one enrollment concurrently?
- Is there a cutoff window after which cancellation is disallowed?
- What if input data is missing or arrives from a stale version?
- If a course closes right as a learner submits a request, which moment decides?
- If a cancelled enrollment needs to be restored, is that a **new command**, or must a **new enrollment** be created?
- Are there admin overrides? How are exceptions recorded and audited?
- When an operation fails partway through, which states must remain intact?

Do not fill in answers based on technical preferences. Record unclear answers as **business decisions pending verification**.

### Step 5 — Assign Each Rule to Its Responsible Layer

After analysis, mark each rule by level:

- **Entity / value object:** protects its own data and state transitions.
- **Domain policy:** decides across multiple domain facts.
- **Use case:** loads data, verifies workflow-level conditions, invokes domain, and persists results via ports.
- **Adapter / database:** implements transactions, constraints, and real system interactions.
- **Controller / presenter:** validates request shape and maps results or errors to HTTP/CLI.

The same invariant may need both **expression as a domain policy** and **reinforcement by a persistence mechanism**. Having a unique constraint in the database does not replace stating the business rule; conversely, a well-phrased rule with a race condition on writes does not guarantee system correctness.

## 5. Rule Catalog for the Course Enrollment Example

Suppose the business analysis session confirmed these illustrative rules:

| ID | Rule | Scope | Cases to Test |
| --- | --- | --- | --- |
| R-01 | New enrollment must have valid student ID and course ID | Entity/value object invariant | Empty IDs rejected |
| R-02 | New enrollment starts in `PENDING` | Entity creation | Factory returns `PENDING` |
| R-03 | Only `PENDING` may be approved to `ACTIVE` | State transition | Approving `REJECTED` fails |
| R-04 | Only `PENDING` may be rejected to `REJECTED` | State transition | Rejecting `ACTIVE` fails |
| R-05 | `PENDING` and `ACTIVE` may be cancelled to `CANCELLED` | State transition | Cannot cancel `COMPLETED` |
| R-06 | Only `ACTIVE` meeting requirements becomes `COMPLETED` | Guard + invariant | Unmet requirements fail completion |
| R-07 | `COMPLETED` must have a completion timestamp | Entity invariant | Snapshot marked complete without timestamp rejected |
| R-08 | Each learner–course pair has at most **one enrollment record** | Cross-record | Two concurrent requests do not create duplicates |
| R-09 | When a course is not accepting enrollments, new submissions fail | Point-in-time guard | Course closed before acceptance time |
| R-10 | Only authorized actors may approve/reject | Authorization | Unauthorized user cannot change state |

**Scope of R-08 is a decision to confirm:** if the product permits re-enrolling after cancellation or rejection, the rule must be rewritten—for example, "at most one active enrollment per pair" or "each enrollment attempt is distinct." The storage contract and unique index will differ. Never infer re-enrollment eligibility merely from a status enum.

**Scope of R-09 also requires locking down the check time:** before accepting the request, inside the save transaction, or at an agreed business timestamp. Checking first and writing later can behave differently if the course closes concurrently.

Review the rule table with domain experts before turning it into code. Rule IDs link requirements to domain methods, tests, and change audits.

## 6. Building a State Table and Allowed Transitions

### 6.1. Defining States

For our illustrative model:

| State | Meaning | Available Actions? |
| --- | --- | --- |
| `PENDING` | Submitted, awaiting review | Approve, reject, cancel |
| `ACTIVE` | Approved, in effect | Complete, cancel |
| `REJECTED` | Declined | No transitions in this rule version |
| `CANCELLED` | Cancelled | No transitions in this rule version |
| `COMPLETED` | Completed with requirements met | No transitions in this rule version |

`REJECTED`, `CANCELLED`, and `COMPLETED` are **terminal states** in this model. Another product might permit reinstatement or re-enrollment; if so, design an explicit named transition with guards and history rather than allowing arbitrary status edits.

### 6.2. Transition Matrix

| Source State | Command | Business Guard | Target State | When Guard Fails |
| --- | --- | --- | --- | --- |
| Does not exist | `SubmitEnrollment` | Valid data; course open; no duplicate | `PENDING` | Reject creation |
| `PENDING` | `ApproveEnrollment` | Approver authorized | `ACTIVE` | State unchanged |
| `PENDING` | `RejectEnrollment` | Approver authorized; valid reason if required | `REJECTED` | State unchanged |
| `PENDING` | `CancelEnrollment` | Actor authorized to cancel | `CANCELLED` | State unchanged |
| `ACTIVE` | `CancelEnrollment` | Actor authorized; within deadline if applicable | `CANCELLED` | State unchanged |
| `ACTIVE` | `CompleteEnrollment` | Completion requirements satisfied | `COMPLETED` | State unchanged |

**Any cell absent from the table is rejected** under the chosen policy version. A default-deny policy is easier to verify than allowing any status update and adding exceptions piecemeal.

### 6.3. State Diagram

~~~mermaid
stateDiagram-v2
    [*] --> PENDING: SubmitEnrollment [valid]
    PENDING --> ACTIVE: ApproveEnrollment [authorized]
    PENDING --> REJECTED: RejectEnrollment [authorized]
    PENDING --> CANCELLED: CancelEnrollment [authorized]
    ACTIVE --> CANCELLED: CancelEnrollment [authorized]
    ACTIVE --> COMPLETED: CompleteEnrollment [eligible]
    REJECTED --> [*]
    CANCELLED --> [*]
    COMPLETED --> [*]
~~~

The diagram shows **which transitions exist** in the model, but does not fully express guard logic such as authorization, completion criteria, or concurrent write safety. Therefore, diagrams must accompany the transition matrix and test examples; never treat arrows alone as the complete specification.

### 6.4. Detecting Missing or Conflicting Transitions

When reviewing a transition table, ask:

1. Is there a state with no incoming or outgoing path that the business still needs?
2. Does a single command point to two target states without stating the distinguishing condition?
3. Can any command execute from a terminal state?
4. When a command fails, does the entity preserve its original state?
5. Are there **repeated commands**? Should the second call fail or return the same result?
6. After a state change, must an audit log or event be saved?
7. Are cross-record rules enforced inside a transaction?

**Repeated commands** and **duplicate messages** are not identical. For example, if an API receives the same idempotency key due to a retry, it may return the previously recorded outcome. That does not require the entity itself to allow `approve()` twice once already `ACTIVE`.

## 7. Designing Entities to Protect Invariants Instead of Allowing Free State Edits

An error-prone design:

~~~typescript
type EnrollmentStatus =
  | "PENDING"
  | "ACTIVE"
  | "REJECTED"
  | "CANCELLED"
  | "COMPLETED";

type EnrollmentRecord = {
  studentId: string;
  courseId: string;
  status: EnrollmentStatus;
  completedAtMs: number | null;
};

// Unsafe: any caller can mutate status arbitrarily.
const enrollment: EnrollmentRecord = /* loaded data */ {} as EnrollmentRecord;
enrollment.status = "COMPLETED";
// completedAtMs is still null => inconsistent state.
~~~

The snippet above uses a valid enum yet **fails to protect relationships between fields**. A better approach places transitions into named behaviors and restricts direct mutation.

### 7.1. Illustrative TypeScript Entity

~~~typescript
// domain/enrollment.ts
export type EnrollmentStatus =
  | "PENDING"
  | "ACTIVE"
  | "REJECTED"
  | "CANCELLED"
  | "COMPLETED";

export type EnrollmentSnapshot = {
  id: string;
  studentId: string;
  courseId: string;
  status: EnrollmentStatus;
  completedAtMs: number | null;
};

export class DomainRuleViolation extends Error {
  constructor(public readonly code: string) {
    super(code);
    this.name = "DomainRuleViolation";
  }
}

export class Enrollment {
  private constructor(
    public readonly id: string,
    public readonly studentId: string,
    public readonly courseId: string,
    private currentStatus: EnrollmentStatus,
    private completionTimeMs: number | null
  ) {
    if (!id.trim() || !studentId.trim() || !courseId.trim()) {
      throw new DomainRuleViolation("INVALID_ENROLLMENT_IDENTITY");
    }

    const validStatuses: readonly string[] = [
      "PENDING", "ACTIVE", "REJECTED", "CANCELLED", "COMPLETED"
    ];
    if (!validStatuses.includes(currentStatus)) {
      throw new DomainRuleViolation("INVALID_ENROLLMENT_STATUS");
    }

    if (
      (currentStatus === "COMPLETED") !== (completionTimeMs !== null)
    ) {
      throw new DomainRuleViolation("INCONSISTENT_COMPLETION_STATE");
    }
    if (completionTimeMs !== null && !Number.isFinite(completionTimeMs)) {
      throw new DomainRuleViolation("INVALID_COMPLETION_TIME");
    }
  }

  static submit(id: string, studentId: string, courseId: string): Enrollment {
    return new Enrollment(id, studentId, courseId, "PENDING", null);
  }

  static restore(snapshot: EnrollmentSnapshot): Enrollment {
    return new Enrollment(
      snapshot.id,
      snapshot.studentId,
      snapshot.courseId,
      snapshot.status,
      snapshot.completedAtMs
    );
  }

  get status(): EnrollmentStatus {
    return this.currentStatus;
  }

  approve(): void {
    this.requireStatus("PENDING", "APPROVE");
    this.currentStatus = "ACTIVE";
  }

  reject(): void {
    this.requireStatus("PENDING", "REJECT");
    this.currentStatus = "REJECTED";
  }

  cancel(): void {
    if (this.currentStatus !== "PENDING" && this.currentStatus !== "ACTIVE") {
      throw new DomainRuleViolation("CANCEL_NOT_ALLOWED");
    }
    this.currentStatus = "CANCELLED";
  }

  complete(requirementsMet: boolean, completedAtMs: number): void {
    this.requireStatus("ACTIVE", "COMPLETE");

    if (!requirementsMet) {
      throw new DomainRuleViolation("COMPLETION_REQUIREMENTS_NOT_MET");
    }
    if (!Number.isFinite(completedAtMs)) {
      throw new DomainRuleViolation("INVALID_COMPLETION_TIME");
    }

    this.currentStatus = "COMPLETED";
    this.completionTimeMs = completedAtMs;
  }

  snapshot(): EnrollmentSnapshot {
    return {
      id: this.id,
      studentId: this.studentId,
      courseId: this.courseId,
      status: this.currentStatus,
      completedAtMs: this.completionTimeMs
    };
  }

  private requireStatus(expected: EnrollmentStatus, action: string): void {
    if (this.currentStatus !== expected) {
      throw new DomainRuleViolation("INVALID_TRANSITION_" + action);
    }
  }
}
~~~

This example is intentionally concise to highlight the principles:

- **Factory `submit()`** establishes the valid initial state `PENDING`.
- **Private constructor** is accessible only via factories or `restore()`; no public `status` setter exists.
- **`approve()`, `reject()`, `cancel()`, `complete()`** express business actions and their guards.
- **`complete()`** changes state only after validating preconditions; if an error is thrown, the entity remains `ACTIVE`.
- **`restore()`** validates whether loaded data forms a valid state.
- **`snapshot()`** returns plain data for adapters to map into persistence models, never returning ORM objects.

The code enforces two invariants: status belongs to the valid list; `COMPLETED` has a finite `completedAtMs` while all other statuses have no completion timestamp. Real policies may require additional data: completion evidence, rejection reason, approver, cancellation timestamp, or transition history. When such fields are business requirements, add them to the model and its invariants.

**Limitation of this example:** the `requirementsMet` parameter represents verified facts, not an arbitrary boolean passed straight from an HTTP request. The use case or domain policy must evaluate completion eligibility using trusted data. Simply trusting `request.body.requirementsMet` would allow users to self-declare completion.

### 7.2. Why Avoid a Public `setStatus()`?

A generic setter lets any caller jump an entity directly from `PENDING` to `COMPLETED` or revert from `REJECTED` to `ACTIVE` without applying guards. When operations carry business names, callers must **declare intent** and the domain has a consistent place to enforce rules.

However, not every domain requires mutable classes. In an immutable style, each command returns a new entity or a `Result` value. What matters is preventing invalid states, not forcing a single pattern of setters or exceptions.

## 8. Where Do Time-Based Rules Belong?

Suppose enrollments can only be created before `enrollmentCloseAtMs` and only for a `PUBLISHED` course. This is a business rule, yet it requires knowing **the current time**.

Do not let the entity call `Date.now()` directly if you need deterministic tests at time boundaries. The use case can obtain the clock via a port and pass the timestamp into the domain policy:

~~~typescript
// domain/course.ts
export class Course {
  constructor(
    public readonly id: string,
    private readonly status: "DRAFT" | "PUBLISHED" | "ARCHIVED",
    private readonly enrollmentCloseAtMs: number
  ) {}

  ensureAcceptingEnrollmentsAt(nowMs: number): void {
    if (!Number.isFinite(nowMs)) {
      throw new Error("INVALID_TIME");
    }

    if (this.status !== "PUBLISHED") {
      throw new Error("COURSE_NOT_PUBLISHED");
    }

    // Confirmed convention: enrollment is still permitted at the exact deadline.
    if (nowMs > this.enrollmentCloseAtMs) {
      throw new Error("ENROLLMENT_CLOSED");
    }
  }
}

// application/clock.ts
export interface Clock {
  nowMs(): number;
}

// use case can call:
course.ensureAcceptingEnrollmentsAt(clock.nowMs());
~~~

Clarify these business factors:

- **Time boundary:** is the exact deadline moment permitted? This example chooses "permitted."
- **Time zone:** stored timestamps should normalize to an unambiguous instant; the UI interprets user time zones.
- **Decision point:** captured at request receipt or commit? For critical races, re-evaluate or constrain the outcome inside the transaction.
- **Policy changes over time:** if policies apply by version or effective date, model that explicitly in the domain instead of reading arbitrary environment variables.

A rule like "enrollment is valid at creation time" differs from "the course must remain open forever." Separating the two prevents time-based invariant bugs.

## 9. Cross-Record Rules and Consistency Boundaries

An `Enrollment` entity can validate its own state. However, it cannot know on its own whether the database already holds another enrollment for the same learner and course. This is a **cross-record invariant**.

There are two separate questions:

1. **Who defines the rule?** Domain/application must explicitly state the "one enrollment per pair" policy.
2. **Who enforces it atomically?** The persistence adapter must use constraints, transactions, or operations with matching semantics.

### 9.1. Race Condition When Checking Then Saving

Suppose two concurrent requests arrive:

~~~text
Request A: look up enrollment -> not found
Request B: look up enrollment -> not found
Request A: create enrollment
Request B: create enrollment
Result: two records may exist without a constraint
~~~

Both can pass an isolated `exists` check. Adding another `if` statement in the use case will not fix a race condition.

### 9.2. Designing Ports That Express Behavior Clearly

~~~typescript
// application/enrollment-registration.ts
export type RegistrationResult =
  | { status: "created"; enrollmentId: string }
  | { status: "already-exists"; enrollmentId: string };

export interface EnrollmentRegistration {
  registerOnce(input: {
    enrollmentId: string;
    studentId: string;
    courseId: string;
  }): Promise<RegistrationResult>;
}
~~~

A PostgreSQL adapter can use a unique constraint on `(student_id, course_id)` alongside an appropriate insert statement and lookup to retrieve the existing ID. The essential contract is guaranteeing that **two concurrent requests never create two records**, returning results consistent with the port. A MongoDB adapter can use a unique index and a matching atomic upsert.

If the product allows multiple enrollment attempts with only one active at a time, redefine **the uniqueness key and condition** before choosing a storage mechanism. Changing a constraint casually can silently alter business policy without anyone noticing.

### 9.3. Concurrent State Transitions Need Version Control

Suppose two users load the same `Enrollment` in `PENDING` state:

- Admin A approves it, intending to save `ACTIVE`.
- Learner B cancels it, intending to save `CANCELLED`.

If both issue `UPDATE enrollments SET status = ...` without checking versions, the outcome depends on who writes last, and the system might report success to both even though one decision was overwritten.

One option is **optimistic concurrency control**:

~~~sql
UPDATE enrollments
SET status = $1, version = version + 1
WHERE id = $2 AND version = $3;
~~~

The adapter inspects the affected row count:

- **1 row:** expected version matched; save succeeded.
- **0 rows:** record changed or no longer exists; return an appropriate conflict rather than silently overwriting.

This requires a `version` column and a persistence contract expressing that expectation. For high-contention objects or invariants spanning multiple objects, transactions, locks, or redesigned aggregate boundaries may be needed.

**Transaction scope** is also an architectural decision: must creating an enrollment, updating seat counts, and recording an event to publish all succeed together? If so, related changes require an appropriate consistency mechanism. A transactional outbox is one option to persist events in the same transaction as business data before asynchronous delivery.

## 10. Connecting Domain and Use Case per the Dependency Rule

An approval use case needs to **load** the enrollment, check authorization, invoke the domain transition, and **save** the new state. The domain must not call PostgreSQL directly or accept HTTP objects.

~~~mermaid
flowchart LR
    H["HTTP Controller<br/>Inbound adapter"] --> U["ApproveEnrollment<br/>Use case"]
    U --> D["Enrollment.approve()<br/>Domain entity"]
    U --> P["EnrollmentRepository<br/>Port in application"]
    A["PostgresEnrollmentRepository<br/>Outbound adapter"] -.->|"implements"| P
    A --> DB[("Database")]
~~~

### 10.1. Use Case with Version Check

~~~typescript
// application/approve-enrollment.ts
import { Enrollment } from "../domain/enrollment";

export interface EnrollmentRepository {
  load(id: string): Promise<
    | { entity: Enrollment; version: number }
    | null
  >;

  saveIfVersionMatches(
    entity: Enrollment,
    expectedVersion: number
  ): Promise<"saved" | "conflict">;
}

export class ApproveEnrollment {
  constructor(private readonly enrollments: EnrollmentRepository) {}

  async execute(enrollmentId: string): Promise<void> {
    const current = await this.enrollments.load(enrollmentId);
    if (!current) throw new Error("ENROLLMENT_NOT_FOUND");

    // Authorization verified by the appropriate use case/policy.
    current.entity.approve();

    const result = await this.enrollments.saveIfVersionMatches(
      current.entity,
      current.version
    );

    if (result === "conflict") {
      throw new Error("ENROLLMENT_CHANGED_CONCURRENTLY");
    }
  }
}
~~~

This is an **orchestration sketch**, assuming authorization has already been verified before calling `approve()`. In a real system, the use case must verify the actor, associated course, and authorization policy; never treat a comment as a security control.

The `EnrollmentRepository` port belongs to the application layer, which consumes it. `PostgresEnrollmentRepository` in the outer ring depends on the port, with no reverse import from the use case to the adapter.

The controller can map `ENROLLMENT_CHANGED_CONCURRENTLY` to HTTP 409 or a channel-appropriate outcome. If retrying, the use case must **reload and re-evaluate guards** against the new state; never blindly replay an old change without verifying the policy still holds.

### 10.2. Do Not Mix Validation Categories

Distinguish:

- **Request validation:** does `enrollmentId` have the right type and format from HTTP? Belongs to inbound adapter.
- **Authentication:** does the system know which actor is acting? Belongs to boundary authentication mechanisms.
- **Authorization:** may this actor execute this command on this course? Belongs to application/domain policy using trusted facts.
- **Transition check:** is the entity currently `PENDING`? Belongs to domain.
- **Concurrency check:** does the record version match on write? Required by port and enforced by adapter/database.
- **Error presentation:** which status code or localized message is returned? Belongs to presenter/controller.

An action is valid only when every required check is applied at the proper boundary.

## 11. Testing Invariants and State Machines

Do not test only that "moving from `PENDING` to `ACTIVE` succeeds." The critical part is verifying **disallowed transitions** and ensuring an entity is never left half-mutated after an error.

### 11.1. Unit Test for Valid Path

~~~typescript
import { strict as assert } from "node:assert";
import { Enrollment } from "../domain/enrollment";

const enrollment = Enrollment.submit("enr-1", "student-7", "course-3");
assert.equal(enrollment.status, "PENDING");

enrollment.approve();
assert.equal(enrollment.status, "ACTIVE");

enrollment.complete(true, 1000);
assert.equal(enrollment.status, "COMPLETED");
assert.equal(enrollment.snapshot().completedAtMs, 1000);
~~~

This test needs no HTTP or database because all behavior resides in the domain.

### 11.2. Unit Test for Forbidden Transitions and Error Integrity

~~~typescript
import { strict as assert } from "node:assert";
import {
  DomainRuleViolation,
  Enrollment
} from "../domain/enrollment";

const enrollment = Enrollment.submit("enr-2", "student-7", "course-3");

assert.throws(
  () => enrollment.complete(true, 1000),
  (error: unknown) =>
    error instanceof DomainRuleViolation &&
    error.code === "INVALID_TRANSITION_COMPLETE"
);
assert.equal(enrollment.status, "PENDING");

enrollment.approve();
assert.throws(
  () => enrollment.complete(false, 1000),
  (error: unknown) =>
    error instanceof DomainRuleViolation &&
    error.code === "COMPLETION_REQUIREMENTS_NOT_MET"
);
assert.equal(enrollment.status, "ACTIVE");
assert.equal(enrollment.snapshot().completedAtMs, null);
~~~

The final assertions prove that rejected actions **do not partially mutate state**.

### 11.3. Exhaustive Transition Testing

You can build a **test table** from the state transition matrix:

| Initial State | `approve` | `reject` | `cancel` | `complete(true)` |
| --- | --- | --- | --- | --- |
| `PENDING` | Allowed | Allowed | Allowed | Rejected |
| `ACTIVE` | Rejected | Rejected | Allowed | Allowed |
| `REJECTED` | Rejected | Rejected | Rejected | Rejected |
| `CANCELLED` | Rejected | Rejected | Rejected | Rejected |
| `COMPLETED` | Rejected | Rejected | Rejected | Rejected |

To test each cell, instantiate a **fresh** entity in the appropriate state; do not reuse an object mutated by another test. With property-based testing, you can generate random command sequences and assert that **every state after a successful operation** satisfies invariants while failed operations preserve data.

### 11.4. Layered Testing

| Test Type | What Is Proven? | Example |
| --- | --- | --- |
| Domain unit test | Guards, transitions, entity invariants | Cannot complete from `PENDING` |
| Use case test with fake ports | Orchestration and policy application | Does not call `save` if domain rejects |
| Integration test | Transactions, unique constraints, version checks | Two requests for same pair produce one row |
| Contract test | Adapter honors port outputs/errors | `saveIfVersionMatches` returns conflict on stale version |
| Architecture test | Dependency Rule is protected | Domain/application does not import ORM/HTTP adapters |
| Acceptance test | Rules reflect real user situations | Unauthorized user cannot approve |

A test with a fake repository cannot prove the database handles race conditions; conversely, an integration test verifying a successful write does not prove transition semantics if rejection cases are missing.

## 12. Deciding Aggregate Boundaries and Invariant Scope

An **aggregate** is commonly understood as a cluster of objects that must change as a single consistent unit, with an **aggregate root** protecting invariants inside that boundary. It is a useful design tool when applying DDD ideas inside Clean Architecture, though not every application needs complex aggregates.

In the course enrollment example:

- `Enrollment` protects transitions of a single enrollment.
- The policy "no duplicate enrollments for the same pair" spans **multiple enrollment records** and requires strong enough consistency in persistence.
- The policy "do not exceed seat count" spans multiple enrollments and course capacity, possibly needing a separate **SeatReservation** or an atomic reservation operation.
- Checking completion progress may need data from `LearningProgress`, but `Enrollment` should not query external services directly.

An oversized aggregate creates contention and forces unrelated operations to wait on one another. An undersized aggregate may fail to uphold invariants that require atomicity. Choose boundaries based on **rules needing consistency**, not table counts or folder layouts.

### Example: Capacity Invariant

Suppose a course has a 100-seat limit. The business rule is:

> After every accepted enrollment, allocated seats must not exceed capacity.

If two transactions both read `seatsUsed = 99` and increment by one, the result can exceed 100 without concurrency control. Domain policy can define `seatsUsed < capacity`, but the adapter must ensure seat allocation is **atomic**—for example, a conditional update checking seat count or a transaction with appropriate locking.

You cannot simply write `if (seatsUsed < capacity)` in a controller and assume the invariant is protected.

## 13. From Business Rules to Data and Message Design

Invariants and states are domain language, yet eventually they must be represented in persistence and boundary communication.

### 13.1. Persistence Does Not Own Business Meaning

A table with a `status VARCHAR` column and a check constraint allowing five values is necessary but insufficient. It does not prevent updating straight from `PENDING` to `COMPLETED` if transition rules are missing where commands execute.

Conversely, an entity with proper guards paired with a non-atomic persistence adapter can still produce invalid state. The two layers protect different aspects:

- **Domain** expresses meaning and forbids disallowed transitions.
- **Persistence** enforces constraints and guarantees consistency during writes.

### 13.2. Domain Events Record What Happened

When `approve()` succeeds, an `EnrollmentApproved` domain event can be emitted. Events must reflect **a fact that actually occurred**, not substitute for executing guards. When notifications must reach email systems, reporting, or external integrations, the application can persist outbound events via an outbox so no events are lost between commit and publish.

~~~json
{
  "eventType": "EnrollmentApproved",
  "version": 1,
  "eventId": "evt-204",
  "data": {
    "enrollmentId": "enr-2",
    "courseId": "course-3"
  }
}
~~~

Integration messages should use a stable/versioned schema rather than leaking raw ORM models. Events may be redelivered; consumers need idempotent handling if they trigger side effects.

### 13.3. One Command May Have Multiple Valid Outcomes

For example, `SubmitEnrollment` might return one of:

- `CREATED`: new enrollment created.
- `ALREADY_EXISTS`: record already exists; per policy, no duplicate is created.
- `COURSE_NOT_OPEN`: course is not accepting enrollments.
- `CAPACITY_EXCEEDED`: no seats remain if the product caps capacity.

Outcome names and codes should reflect **business meaning**. The controller maps them to HTTP 201, 200, 409, or UI messages. Domain never needs to import HTTP status codes.

## 14. Common Analysis and Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating an enum list as a complete specification | Disallowed transitions remain unknown | Build a source–command–guard–target matrix |
| Letting any caller invoke `setStatus()` | Guards can be bypassed | Expose business methods and restrict direct mutation |
| Equating invariants with HTTP validation | Jobs/CLI can produce invalid data | Keep invariant protection inside entities/value objects |
| Misreading "enroll when open" as "old enrollments stay valid only while open" | Temporal rules are misinterpreted | State clearly when each guard applies |
| Putting approval logic in controllers | Different channels enforce inconsistent policies | Move guards into domain/policies |
| Entities querying the database directly to check conditions | Domain becomes tied to infrastructure | Use cases gather facts via ports and invoke domain |
| Splitting `checkExists` and `insert` without a unique constraint | Duplicates created under concurrent requests | Use atomic persistence ports and constraints |
| Updating status without version checks | Lost updates during concurrent approve/cancel | Use optimistic locking or appropriate transactions |
| Trusting a boolean flag from the client as completion proof | Users can bypass rules | Evaluate using trusted facts and policies |
| Failing to test whether failed commands mutate the entity | Partial state may get saved | Test rollback at both entity and transaction levels |
| Guessing re-enrollment rules after cancellation | Unique constraints enforce the wrong policy | Confirm directly with domain experts |
| Creating too many domain services for simple checks | Logic becomes hard to trace | Keep rules on the appropriate entity/value object |

## 15. Practical Workflow for a New Requirement

When receiving the feature "learners can complete a course," follow these steps in sequence:

1. **Record goals and actors:** who requests completion, who confirms it, when the system recognizes the result.
2. **List concepts and facts:** `Enrollment`, `Course`, `LearningProgress`, completion evidence, evaluation timestamp.
3. **Identify events and commands:** `CompleteEnrollment` is the command; `EnrollmentCompleted` is the post-success event.
4. **Write invariants:** only `ACTIVE` enrollments can complete; completed enrollments must have a timestamp and valid evidence if required.
5. **Design state set and transition table:** determine which states lead to `COMPLETED` and the guard on each arrow.
6. **Confirm edge cases:** one lesson missing, right at deadline, two concurrent completion requests, cancelled mid-processing.
7. **Assign responsibilities:** domain decides eligibility, use case fetches data via progress port, adapter saves atomically, controller maps response.
8. **Write behavioral tests:** valid paths, forbidden transitions, unchanged state on error, concurrent conflicts.
9. **Review in business language:** do requirements and tests express the product owner's decisions accurately?
10. **Record unconfirmed assumptions:** avoid letting implementation details become default answers to business questions.

### Rule Documentation Card Template

A concise template for collaborating with analysts or product owners:

~~~text
ID:
Rule Name:
Actor / Subject:
Triggering Event or Command:
Source State:
Guard Conditions:
Post-Success State / Data:
Outcome When Rejected:
Time-Dependent? Which Timestamp?
Cross-Record? Consistency Scope?
Repeatable / Retryable? Semantics?
Edge Cases:
Allowed Example:
Disallowed Example:
Confirmed By and Decision Date:
~~~

This card translates cleanly into acceptance criteria, state tables, test cases, and port designs, narrowing the gap between business descriptions and code.

## 16. Self-Assessment Exercises

**Question 1.** A requirement states: "After completing a course, learners can still cancel enrollment for a refund." Does the current transition diagram support this?

**Hint:** Not yet. `COMPLETED` is currently a terminal state. Verify whether this is **cancelling an enrollment**, **requesting a refund**, or an independent workflow. Do not add a `COMPLETED -> CANCELLED` transition before defining policy and effects on certificates/progress.

**Question 2.** The controller already checked `status === "PENDING"` before calling repository update. Does the domain's `approve()` still need to check it again?

**Hint:** Yes. Controllers do not own business rules. Other channels may invoke the use case, and state may change between the check and the write. Domain enforces the guard; the adapter protects concurrency during persistence.

**Question 3.** If `complete(true, now)` is called using `true` straight from an HTTP request body, is the system safe?

**Hint:** No. The boolean must result from evaluating trusted business evidence. The use case must fetch progress/conditions via a port and pass the verified result into the domain.

**Question 4.** If two requests try to create the same enrollment within the same second, are entity unit tests enough to prove no duplicates occur?

**Hint:** No. This is a cross-record invariant; it requires an atomic persistence contract and integration tests against a real database and constraint.

**Question 5.** An enrollment was validly created while the course was open. Later the course closed. Does the enrollment automatically become invalid?

**Hint:** Not necessarily. Separate **submission-time guards** from **lifecycle-wide invariants**. Confirmed business policy governs actual behavior.

**Question 6.** A use case loads `PENDING`, the domain allows `approve()`, but before saving, another actor ran `cancel()`. How should this be handled?

**Hint:** Check version/transaction on write; return a conflict or reload and re-evaluate guards. Never silently overwrite the newer state.

**Question 7.** A rule forbids transitioning from `REJECTED` to `ACTIVE`. Is making `status` `private` enough?

**Hint:** Not completely. Allow mutations only via guarded methods, protect `restore()` and persistence mapping, and write tests for forbidden transitions. At JavaScript runtime, TypeScript's `private` is primarily a type-level check; it does not replace guarding all write paths.

## 17. Key Takeaways

**Invariants** define what keeps business data valid; **states** describe lifecycle positions; **transitions** describe actions with source state, guards, and target outcomes. Thorough analysis does not stop at listing enums—it uncovers forbidden paths, edge cases, timing rules, and concurrency consistency scopes.

In Clean Architecture, the domain owns decision semantics; use cases coordinate data and actions; adapters perform I/O and persistence constraints; and the composition root wires the system. **A sound business model is protected by both explicit domain behaviors and boundary consistency mechanisms**, proven by tests matched to each responsibility.
