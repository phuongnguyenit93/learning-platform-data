# Handling Step-by-Step Failures and Avoiding Side Effects Before Precondition Checks

A Use Case in Clean Architecture does not merely describe the **happy path**. It must also specify: **how each step can fail, when state mutations are permitted, and what the system must do if a side effect has already occurred when a later step fails**.

Particularly dangerous is the sequence *"write data or call an external system first, and only afterward check whether the request was valid."* That sequence can create ineligible orders, charge money before reporting an error, send enrollment confirmations to unaccepted learners, or mutate resources the caller had no permission to touch.

This lesson belongs to the **Use Cases** chapter of the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE` module. The module focuses on applying Clean Architecture: placing Entities and Use Cases on the policy side, separating UI/databases/frameworks via the **Dependency Rule**, and designing boundaries, adapters, composition roots, and dependency tests so systems evolve safely.

**Key takeaway:** **check everything you can before producing side effects**, structure writes inside a consistent boundary, and explicitly design error handling **before**, **during**, and **after** that boundary. Early checks **do not replace** atomic checks at write time and **do not guarantee** that every failure can be rolled back.

## 1. Distinguishing Checks, Data Reads, and Side Effects

A **side effect** is an observable change outside a function's return value—especially a state change that persists across calls.

| Activity | Role | Example | What to Watch |
| --- | --- | --- | --- |
| **Pure check** | Evaluate conditions on facts already in memory | Empty learner ID? Course closed? | Run before side effects whenever facts suffice |
| **External read** | Load data needed for decisions | Query repository for Learner, Course | Involves I/O, can time out; normally changes no business state |
| **Durable write** | Mutate data or state | Create Enrollment, decrement remaining seats | Needs transactions/constraints and contention handling |
| **Side-effecting service call** | Mutate state in another system | Charge payment, grant course access, send email | Hard or impossible to roll back with a DB transaction |
| **Event/notification emission** | Notify other systems | Publish message, send enrollment email | Can duplicate, drop, or arrive out of order |

Even read operations may emit logs, increment metrics, or touch caches. In this lesson, "avoiding side effects before checks" primarily refers to **business effects that alter user-visible outcomes**, not a ban on all I/O prior to validation.

A common buggy pattern:

~~~typescript
// COUNTER-EXAMPLE: persists first, checks permissions and rules afterward.
async function enrollBadly(input: EnrollInput) {
  await enrollmentRepository.insert(input.learnerId, input.courseId);
  await notificationSender.sendEnrolled(input.learnerId, input.courseId);

  const course = await courseRepository.findById(input.courseId);
  if (!course || !course.enrollmentOpen) {
    throw new Error("COURSE_CLOSED");
  }

  if (input.actorId !== input.learnerId) {
    throw new Error("FORBIDDEN");
  }
}
~~~

If the course is closed or the actor is unauthorized, the request has still created an enrollment and sent a notification. Throwing an exception **does not automatically undo** those two operations.

A helpful mental checklist is **Validate → Load → Decide → Commit → Notify**, understood as a conceptual sequence rather than a rigid pipeline for every Use Case. Some conditions must be re-checked *inside the transaction*, and notifications should usually move to a post-commit worker.

## 2. Design Failure Paths Before Implementing the Happy Path

Before writing `execute()`, enumerate every condition and the impact of failing at each step. Example goal: **"Learner self-enrolls in a course"**:

1. Input must provide `requestId`, learner ID, course ID, and verified identity.
2. Actor may only self-enroll on their own behalf (illustrative rule of this Use Case).
3. Learner must exist and not be suspended.
4. Course must exist and be open for enrollment.
5. On write, no duplicate enrollment may be created; if the course filled up or closed concurrently, reject.
6. Upon successful enrollment, store a request to send a confirmation notification.
7. If the response is lost or the request is retried, **do not create two enrollments or duplicate unintended effects**.

### Failure Matrix

| Step | Possible Failure | Any Business Effect Yet? | Primary Handling |
| --- | --- | --- | --- |
| Input validation | Missing/blank ID | No | Return `INVALID_INPUT`, never call write port |
| Authorization check | Actor cannot enroll on another's behalf | No | Return `FORBIDDEN`, no write |
| Load Learner/Course | Not found | No | Return `LEARNER_NOT_FOUND` / `COURSE_NOT_FOUND` |
| Domain assessment | Learner suspended, course closed | No | Return meaningful rejection reason |
| Commit enrollment | Duplicate, full, state changed | Possible effects **inside transaction** | Adapter ensures atomic commit or full rollback |
| Connection lost during commit | Unknown whether transaction committed | **Indeterminate** | Look up by request ID; retry safely with idempotency |
| Send notification | Email provider failure | Enrollment may already be committed | Outbox + independent retries; do not auto-rollback Enrollment |

The crux is clearly distinguishing **"failure before commit,"** **"failure during commit,"** and **"failure after commit."** These three groups cannot be handled by a single catch-all `catch (error) { return failed; }`.

## 3. Ordering the Use Case to Check Early

~~~mermaid
flowchart TD
    IN["EnrollCommand"] --> V{"Valid input?"}
    V -- "No" --> E1["INVALID_INPUT"]
    V -- "Yes" --> AUTH{"Actor authorized?"}
    AUTH -- "No" --> E2["FORBIDDEN"]
    AUTH -- "Yes" --> LOAD["Load Learner and Course"]
    LOAD --> FOUND{"Both exist?"}
    FOUND -- "No" --> E3["NOT_FOUND"]
    FOUND -- "Yes" --> DOMAIN["Domain policy: eligible?"]
    DOMAIN -- "No" --> E4["Rejection reason"]
    DOMAIN -- "Yes" --> COMMIT["Atomically commit enrollment<br/>and outbox via port"]
    COMMIT --> DB{"Commit outcome?"}
    DB -- "Saved" --> OK["ENROLLED / replayed"]
    DB -- "Conflict / full" --> E5["REJECTED"]
    DB -- "Commit unknown" --> UNKNOWN["Lookup / retry with same request ID"]
~~~

The ordering is deliberate:

- Conditions **requiring no I/O** run first to minimize wasted work and risk.
- After loading facts, invoke **Entities/domain policies** to evaluate business eligibility.
- Only after preliminary checks pass does the Use Case ask the port to **make durable changes**.
- Conditions vulnerable to concurrent modification must be **re-verified by the adapter or transaction at write time**, rather than trusting stale snapshots alone.

For specialized Use Cases, some data may need to be loaded before deciding authorization (e.g., ownership of a specific resource). Even then, never write data just to "test whether you have permission," unless that is an intentional, explicitly designed business workflow.

## 4. Separating Responsibilities Across Entity, Use Case, and Adapters

| Placement | Should Decide | Must Not Do |
| --- | --- | --- |
| **Entity / Domain Service** | Enrollment rules from Learner/Course state; domain invariants | Open DB connections, return HTTP statuses, know ORMs |
| **Use Case** | Check ordering, authorization for the goal, when to request commit, application outcomes | Write raw SQL, instantiate mail clients, return `Express.Response` |
| **Output port** | Contract for external capability, including result meanings and guarantees | Expose `Prisma.TransactionClient` or SDK responses |
| **Persistence adapter** | Transactions, uniqueness, concurrency, atomic writes, mapping | Quietly alter business meaning of port outcomes |
| **Notification worker/adapter** | Read outbox events, deliver and retry safely | Decide whether a learner is eligible to enroll |
| **HTTP/Message adapter** | Parse, authenticate identity, map inputs/outputs, map errors | Bypass Use Case to mutate enrollment tables |

Under the **Dependency Rule**, Entity and Use Case code knows only inner contracts; outer adapters depend on those contracts. Calling a port backed by a database implementation at runtime **does not mean Use Case source code depends on the database**.

## 5. Entities and Domain Policies Before Side Effects

The TypeScript example below keeps Entities deliberately simple to highlight I/O-free business checks.

~~~typescript
// domain/EnrollmentEligibility.ts
export class Learner {
  constructor(
    readonly id: string,
    private readonly active: boolean
  ) {}

  isActive(): boolean {
    return this.active;
  }
}

export class Course {
  constructor(
    readonly id: string,
    private readonly enrollmentOpen: boolean
  ) {}

  isEnrollmentOpen(): boolean {
    return this.enrollmentOpen;
  }
}

export type EligibilityDecision =
  | Readonly<{ kind: "ALLOWED" }>
  | Readonly<{
      kind: "DENIED";
      reason: "LEARNER_SUSPENDED" | "COURSE_CLOSED";
    }>;

export class EnrollmentEligibilityPolicy {
  assess(learner: Learner, course: Course): EligibilityDecision {
    if (!learner.isActive()) {
      return { kind: "DENIED", reason: "LEARNER_SUSPENDED" };
    }
    if (!course.isEnrollmentOpen()) {
      return { kind: "DENIED", reason: "COURSE_CLOSED" };
    }
    return { kind: "ALLOWED" };
  }
}
~~~

`Learner` and `Course` guard access to their state. The policy takes both Entities and returns a **pure decision**—no emails sent, no DB writes, no HTTP status codes. When Course-specific conditions grow richer, place appropriate behavior on `Course` itself rather than stripping every `if` out into external policies.

**Limitation:** an `ALLOWED` decision only holds for the **loaded snapshot**. If someone closes the course right afterward, the write step must still catch it. That is why an explicit commit boundary with stated guarantees is required.

## 6. Designing Error and Commit Contracts Around Use Case Needs

The Use Case needs to distinguish specific outcomes without knowing whether storage is PostgreSQL, MongoDB, or an in-memory store.

~~~typescript
// application/EnrollLearner.ts
import {
  Learner, Course, EnrollmentEligibilityPolicy
} from "../domain/EnrollmentEligibility";

export type EnrollCommand = Readonly<{
  requestId: string;
  actorId: string;
  learnerId: string;
  courseId: string;
}>;

export interface LearnerReader {
  findById(id: string): Promise<Learner | null>;
}

export interface CourseReader {
  findById(id: string): Promise<Course | null>;
}

export type CommitInput = Readonly<{
  requestId: string;
  learnerId: string;
  courseId: string;
}>;

export type CommitRejection =
  | "ALREADY_ENROLLED"
  | "COURSE_FULL"
  | "COURSE_CLOSED"
  | "LEARNER_SUSPENDED"
  | "REQUEST_ID_CONFLICT";

export type CommitOutcome =
  | Readonly<{
      kind: "COMMITTED";
      enrollmentId: string;
      replayed: boolean;
    }>
  | Readonly<{
      kind: "REJECTED";
      reason: CommitRejection;
    }>;

export interface EnrollmentCommitter {
  // Atomic guarantee: enrollment + confirmation request (outbox).
  // Must re-verify consistency conditions at commit time.
  // Same requestId and payload: replay prior outcome without extra writes.
  commitAndQueueConfirmation(input: CommitInput): Promise<CommitOutcome>;
}

export type EnrollRejection =
  | "INVALID_INPUT"
  | "FORBIDDEN"
  | "LEARNER_NOT_FOUND"
  | "COURSE_NOT_FOUND"
  | "LEARNER_SUSPENDED"
  | "COURSE_CLOSED"
  | CommitRejection;

export type EnrollResult =
  | Readonly<{
      kind: "ENROLLED";
      enrollmentId: string;
      replayed: boolean;
    }>
  | Readonly<{
      kind: "REJECTED";
      reason: EnrollRejection;
    }>;

export class EnrollLearner {
  constructor(
    private readonly learners: LearnerReader,
    private readonly courses: CourseReader,
    private readonly committer: EnrollmentCommitter,
    private readonly policy: EnrollmentEligibilityPolicy
  ) {}

  async execute(command: EnrollCommand): Promise<EnrollResult> {
    // 1. Validate input before any I/O.
    if (![command.requestId, command.actorId,
           command.learnerId, command.courseId].every(
      value => typeof value === "string" && value.trim().length > 0
    )) {
      return { kind: "REJECTED", reason: "INVALID_INPUT" };
    }

    // 2. Example application rule: self-enrollment only.
    // actorId must come from verified adapter auth, never trust client body.
    if (command.actorId !== command.learnerId) {
      return { kind: "REJECTED", reason: "FORBIDDEN" };
    }

    // 3. Load data, handle "not found" before side effects.
    const learner = await this.learners.findById(command.learnerId);
    if (!learner) {
      return { kind: "REJECTED", reason: "LEARNER_NOT_FOUND" };
    }

    const course = await this.courses.findById(command.courseId);
    if (!course) {
      return { kind: "REJECTED", reason: "COURSE_NOT_FOUND" };
    }

    // 4. Domain decision on snapshot.
    const eligibility = this.policy.assess(learner, course);
    if (eligibility.kind === "DENIED") {
      return { kind: "REJECTED", reason: eligibility.reason };
    }

    // 5. Durable state mutations begin only here.
    const outcome = await this.committer.commitAndQueueConfirmation({
      requestId: command.requestId,
      learnerId: learner.id,
      courseId: course.id
    });

    if (outcome.kind === "REJECTED") {
      return { kind: "REJECTED", reason: outcome.reason };
    }

    return {
      kind: "ENROLLED",
      enrollmentId: outcome.enrollmentId,
      replayed: outcome.replayed
    };
  }
}
~~~

This code models **expected errors** as `REJECTED` outcomes without mixing them with technical failures of unknown state. For example, a connection timeout inside `commitAndQueueConfirmation()` can reject the promise; the Use Case **does not** catch all exceptions and assume "not enrolled" or immediately resend under a fresh request ID.

Two key assumptions:

1. `actorId` comes from the adapter/middleware's **authenticated context**. The "self-enrollment only" rule applies only to this example goal; admin-assisted enrollment requires a different Use Case or authorization policy.
2. The `EnrollmentCommitter` port has a **stronger contract than a bare insert**: re-check consistency conditions, prevent duplicates, enforce idempotency, and persist the outbox record as a single unit.

### Why Not Catch All Errors Inside the Use Case?

`LEARNER_NOT_FOUND` is a predictable business outcome, whereas "connection dropped after sending COMMIT" leaves an **indeterminate** state. If both return the same `FAILED` code, the caller cannot know whether to retry, check status, or wait.

You can use a Result type or typed exceptions for technical failures; what matters is **never asserting a side effect did not happen when you lack evidence**.

## 7. Atomic Persistence and Re-Checking at Commit Time

"Already checked that the course was open before writing" is **insufficient** when multiple requests run concurrently.

Example:

~~~text
T1: Request A reads Course -> OPEN, 1 seat left
T2: Request B reads Course -> OPEN, 1 seat left
T3: A writes Enrollment
T4: B also writes Enrollment
Result: capacity exceeded without an atomic check.
~~~

This is the **time-of-check to time-of-use (TOCTOU)** problem. Putting checks early in the Use Case prevents obvious invalid writes, yet state can change while waiting on I/O.

The adapter implementing `EnrollmentCommitter` must guarantee per contract that:

- A learner cannot be enrolled twice in the same course.
- At write time, the course is still open and has capacity.
- Learner standing remains valid at commit time if strong consistency is required by policy.
- Enrollment data, idempotency record, and outbox event **commit or roll back together** when stored in a transactional store.

The adapter algorithm below is **pseudocode**, not runnable code:

~~~text
commitAndQueueConfirmation(request):
  BEGIN TRANSACTION

  previous = loadIdempotencyResultForUpdate(request.requestId)
  if previous exists:
      if previous.requestPayload != request.payload:
          ROLLBACK; return REQUEST_ID_CONFLICT
      COMMIT; return previous.result with replayed=true

  learner = loadLearnerForUpdate(request.learnerId)
  course  = loadCourseForUpdate(request.courseId)

  if learner is suspended: ROLLBACK; return LEARNER_SUSPENDED
  if course is closed:     ROLLBACK; return COURSE_CLOSED
  if no capacity:         ROLLBACK; return COURSE_FULL
  if enrollment exists:   ROLLBACK; return ALREADY_ENROLLED

  insert Enrollment (with unique learnerId+courseId)
  reserve one seat atomically / update enrollment count
  insert OutboxEvent("EnrollmentConfirmed", enrollmentId)
  insert IdempotencyResult(requestId, requestPayload, COMMITTED, enrollmentId)

  COMMIT
  return COMMITTED with replayed=false
~~~

**Implementation note:** the database must use proper locks/constraints or concurrent write techniques. Running `SELECT exists` then `INSERT` inside a transaction is often insufficient without locking the right scope or enforcing a unique index. Capacity checks must be guarded via locks, conditional updates, optimistic versioning, or equivalent mechanisms.

If a request is rejected inside the transaction, never create an Enrollment or outbox event only to rely on an unclear rollback. Expected rejections can return port outcomes, while connection drops, deadlocks, or lost responses require bounded retries/reconciliation and idempotency control.

## 8. Idempotency: The Same Goal Must Not Multiply Side Effects

HTTP clients can retry requests due to timeouts or flaky networks. Users also double-click buttons. In distributed systems, a committed command whose response was lost is a normal case to design for.

**Idempotency** means executing the same valid request again creates no extra unintended effects compared to executing it once.

For the enrollment Use Case:

- `requestId` stays **identical** across retries of the same enrollment intent.
- The request outcome is stored alongside its identifier and critical payload attributes.
- Receiving the same request ID **with the same payload** returns the recorded outcome with `replayed: true`.
- Receiving the same request ID **with a different payload** returns `REQUEST_ID_CONFLICT`, preventing reuse of an ID for a different operation.
- Maintain a separate business unique constraint on `(learnerId, courseId)` to stop two distinct request IDs from creating duplicate enrollments.

**Do not confuse an idempotency key with a business key.** Request ID identifies the **submission/intent**, whereas the Learner/Course pair represents **enrollment uniqueness**. Both are needed if you want to prevent double-clicks and safely handle retries after timeouts.

If the system must also remember rejected outcomes or in-progress states, design the idempotency record lifecycle explicitly: retention window, actor ownership, payload conflicts, sensitive data protection, and concurrent in-flight request handling.

### When Commit Success Is Uncertain

~~~mermaid
sequenceDiagram
    participant Client as Client
    participant API as HTTP Adapter
    participant U as EnrollLearner
    participant DB as Committer/DB
    Client->>API: Enroll(requestId=R1)
    API->>U: execute(command)
    U->>DB: commitAndQueueConfirmation(R1)
    DB->>DB: COMMIT enrollment + outbox + R1
    Note over API,DB: Connection or response lost after commit
    Client->>API: Retry with same R1
    API->>U: execute(command, R1)
    U->>DB: commitAndQueueConfirmation(R1)
    DB-->>U: COMMITTED, replayed=true
    U-->>API: ENROLLED
    API-->>Client: Original outcome replayed
~~~

The diagram assumes pre-write checks still pass on retry. **There is a subtle edge case:** if conditions changed after the initial commit (e.g., the Course just closed), the illustrative Use Case above might reject **before checking the idempotency record** even though the first attempt succeeded.

Therefore, in systems requiring exact replay, **look up the recorded outcome by request ID at the start of the Use Case, or via a lookup port, before re-evaluating mutable conditions**. A more accurate design can begin with `EnrollmentRequestStore.findOutcome(requestId, actorId, payloadFingerprint)`, returning the prior terminal result if present, and running eligibility checks only if absent. This mechanism must guard against partial reads and validate payload/actor matching.

The `EnrollLearner` version in Section 6 is **foundational code illustrating check ordering and commit**, intentionally omitting pre-validation replay lookup. Do not deploy production idempotency by copying that snippet verbatim.

## 9. Outbox: Commit Data First, Send Notifications Safely Afterward

Another common mistake is sending notification emails inside the transaction or before saving the Enrollment:

~~~typescript
// Counter-example: email sent even if enrollment fails.
await notificationSender.sendEnrollmentConfirmed(learnerId, courseId);
await enrollmentRepository.insert(learnerId, courseId);
~~~

An email system does not participate in a SQL transaction, so a DB rollback **cannot recall an already-sent email**. Conversely, saving the enrollment first and sending email synchronously risks having email failure make the API return an error even though the Enrollment exists.

A **transactional outbox** mitigates part of this risk by writing the Enrollment and the outbound event record inside **the same DB transaction**:

~~~mermaid
flowchart LR
    UC["EnrollLearner Use Case"] --> PORT["EnrollmentCommitter port"]
    SQL["DB Adapter"] --> PORT
    SQL --> TX["Single DB Transaction"]
    TX --> ENROLL[("Enrollments")]
    TX --> OUTBOX[("Outbox events")]
    WORKER["Outbox Worker"] --> OUTBOX
    WORKER --> PROVIDER["Email / Message Provider"]
~~~

When the commit succeeds, the enrollment exists and a pending event is queued. A worker reads the outbox, delivers the notification, and updates status per retry strategy. The email may arrive **after** the success response; this product contract should be clear.

**An outbox alone does not guarantee once-only delivery**: a worker can send the email and crash before marking the row sent, causing the next run to resend. Consumers/providers need idempotency or event keys and deduplication.

### When Is Notification a Mandatory Part of the Outcome?

If the business requires "success only after SMS is sent and confirmed by the provider," that is a **multi-state protocol**, not a simple Enrollment write. Model states like `PENDING_CONFIRMATION`, `CONFIRMED`, and `FAILED` and design retries/compensation per SLA. Never assume calling an SDK inside a DB transaction and rolling back is enough.

## 10. When Multiple Systems Must Change: Compensation and Sagas

Not every operation fits inside a single database transaction. For example, **purchasing a paid course** might involve:

1. Authenticating the actor and checking purchase eligibility.
2. Calculating tuition using a `Money` Domain Value Object.
3. Reserving a seat or creating a `PENDING_PAYMENT` enrollment record.
4. Calling the payment provider with a stable idempotency key.
5. Confirming payment; activating course access.
6. Sending confirmation after durable state is saved.

If step 4 succeeds but step 5 fails, **you cannot simply roll back the payment provider transaction** via a SQL transaction. You can design a **saga / process manager** with explicit states and compensating actions:

~~~text
PENDING_PAYMENT
  -> PAYMENT_REQUESTED
  -> PAYMENT_CONFIRMED
  -> ENROLLMENT_ACTIVATED
  -> NOTIFICATION_PENDING
  -> COMPLETED
~~~

Exception states to distinguish include:

- `PAYMENT_UNKNOWN` when provider times out; payment might have succeeded.
- `PAYMENT_DECLINED` when provider explicitly declines.
- `ACTIVATION_RETRY_REQUIRED` when payment succeeded but activating access failed.
- `REFUND_PENDING` when the system decides to issue a compensating refund.

**Compensation** is not a clean rollback. A refund differs in timing, fees, and reconciliation status from a payment that never happened. Sent emails also cannot be "unsent" via a synchronous rollback.

Principles to uphold:

- Before each side-effecting step, persist enough state/intent to **recover and reconcile**.
- External calls need idempotency or status-lookup mechanisms on retry.
- Never retry infinitely or auto-refund before confirming the provider's outcome.
- Use outbox/inbox patterns and event IDs to curb duplicate sends and duplicate event processing.
- Define user-facing intermediate states like `PROCESSING` or `PENDING` when completion or failure cannot yet be confirmed.

The Use Case still orchestrates **business meaning** via ports; adapters and workers handle SDKs, queues, and concrete transactions.

## 11. Classifying Errors to Make the Right Decisions

Not every error should be retried, and not every exception is a business error.

| Category | Examples | Usually Appropriate Strategy |
| --- | --- | --- |
| **Validation** | Missing ID, wrong input type | Return error early; no write; fix request |
| **Authorization** | Actor not permitted | Reject; no side effects |
| **Domain rejection** | Learner suspended, Course closed | Return business reason; do not auto-retry identical input |
| **Mutable conflict** | Full capacity, already enrolled, version conflict | Return clear outcome; reload data or prompt user action |
| **Transient infrastructure error** | Connection failure before dispatch, deadlock | Bounded retry with backoff and idempotency if safe |
| **Unknown outcome** | Timeout after sending COMMIT or payment request | Look up outcome/idempotency; never assume failure |
| **Post-commit delivery failure** | Email/queue outage | Outbox + retry; do not auto-cancel enrollment |
| **Permanent integration failure** | Revoked credentials, bad provider config | Alert/observe; fix config or intervene manually |

An anti-pattern:

~~~typescript
// DO NOT: swallow all errors and claim "nothing happened".
try {
  await committer.commitAndQueueConfirmation(input);
} catch {
  return { kind: "REJECTED", reason: "NOT_ENROLLED" };
}
~~~

If the DB committed before dropping the connection, `NOT_ENROLLED` is false information. At the boundary, report an indeterminate result and guide querying by request ID; exact HTTP status codes depend on your API contract, but never expose connection strings, stack traces, or SQL to clients.

### Safe Retries Are Informed Retries

Before retrying, ask:

1. Could the side effect have already occurred?
2. Can the outcome be queried by request ID?
3. Does the receiver handle idempotency?
4. Are retry limits and backoff configured?
5. When retries are exhausted, who owns monitoring and manual resolution?

If you cannot answer these, **do not auto-retry** merely because an exception was caught.

## 12. Do Not Mask Problems by "Checking Everything Up Front"

Early checks are essential, yet three misconceptions commonly arise.

### 12.1. Some Conditions Depend on Constantly Changing State

Course capacity, wallet balance, inventory, access rights, or order status can change between reading and writing. Enforce them at transaction/commit time using constraints or checks under appropriate locks.

### 12.2. You Cannot Always Preflight External System Success

You cannot know in advance whether an email provider will accept a message or a payment provider will approve a charge. Model those outcomes as **workflow states** rather than trying to "preflight" everything and assuming no errors remain.

### 12.3. Check Ordering Also Affects Security

Checking resource existence before checking authorization is not always appropriate. Distinguishing "not found" vs. "forbidden" can leak information about private resources. In the self-enrollment Use Case above, checking actor matching before loading Learner/Course reduces unnecessary lookups. Systems enforcing anti-enumeration policies may intentionally unify certain error responses in the HTTP adapter.

**The right guiding principle:** validate early whatever can be checked safely; **keep mandatory invariants in the domain and enforce atomicity at commit**; after commit, use reliable workflows for external side effects.

## 13. Testing That No Side Effects Occur When Conditions Fail

A strong Use Case test suite does not just assert return values; it asserts that **the write port was never called** when validation, authorization, or domain policy rejects.

### 13.1. Fake Ports Tracking Call Order

~~~typescript
// tests/EnrollLearner.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import {
  Learner, Course, EnrollmentEligibilityPolicy
} from "../domain/EnrollmentEligibility";
import {
  EnrollLearner, EnrollCommand, CommitOutcome
} from "../application/EnrollLearner";

const validCommand: EnrollCommand = {
  requestId: "request-1",
  actorId: "learner-1",
  learnerId: "learner-1",
  courseId: "course-1"
};

function createFixture(
  learner: Learner | null,
  course: Course | null,
  committed: CommitOutcome = {
    kind: "COMMITTED",
    enrollmentId: "enrollment-1",
    replayed: false
  }
) {
  const calls: string[] = [];

  const useCase = new EnrollLearner(
    {
      findById: async () => {
        calls.push("load-learner");
        return learner;
      }
    },
    {
      findById: async () => {
        calls.push("load-course");
        return course;
      }
    },
    {
      commitAndQueueConfirmation: async () => {
        calls.push("commit");
        return committed;
      }
    },
    new EnrollmentEligibilityPolicy()
  );

  return { useCase, calls };
}
~~~

### 13.2. Input and Auth Failures Must Not Call Any Port

~~~typescript
test("invalid input performs no I/O", async () => {
  const { useCase, calls } = createFixture(
    new Learner("learner-1", true),
    new Course("course-1", true)
  );

  const result = await useCase.execute({
    ...validCommand,
    courseId: "  "
  });

  assert.deepEqual(result, {
    kind: "REJECTED",
    reason: "INVALID_INPUT"
  });
  assert.deepEqual(calls, []);
});

test("unauthorized actor neither writes nor reads", async () => {
  const { useCase, calls } = createFixture(
    new Learner("learner-1", true),
    new Course("course-1", true)
  );

  const result = await useCase.execute({
    ...validCommand,
    actorId: "learner-another"
  });

  assert.deepEqual(result, {
    kind: "REJECTED",
    reason: "FORBIDDEN"
  });
  assert.deepEqual(calls, []);
});
~~~

### 13.3. Domain Rejection: Reads Allowed, Never Commits

~~~typescript
test("closed course produces no write side effects", async () => {
  const { useCase, calls } = createFixture(
    new Learner("learner-1", true),
    new Course("course-1", false)
  );

  const result = await useCase.execute(validCommand);

  assert.deepEqual(result, {
    kind: "REJECTED",
    reason: "COURSE_CLOSED"
  });
  assert.deepEqual(calls, ["load-learner", "load-course"]);
});
~~~

### 13.4. Success Calls Commit Only After All Checks Pass

~~~typescript
test("commits exactly once when eligible", async () => {
  const { useCase, calls } = createFixture(
    new Learner("learner-1", true),
    new Course("course-1", true)
  );

  const result = await useCase.execute(validCommand);

  assert.deepEqual(result, {
    kind: "ENROLLED",
    enrollmentId: "enrollment-1",
    replayed: false
  });
  assert.deepEqual(calls, [
    "load-learner",
    "load-course",
    "commit"
  ]);
});
~~~

### 13.5. Commit-Time Conflict Must Not Report Success

~~~typescript
test("full capacity at commit time returns REJECTED", async () => {
  const { useCase, calls } = createFixture(
    new Learner("learner-1", true),
    new Course("course-1", true),
    { kind: "REJECTED", reason: "COURSE_FULL" }
  );

  const result = await useCase.execute(validCommand);

  assert.deepEqual(result, {
    kind: "REJECTED",
    reason: "COURSE_FULL"
  });
  assert.equal(calls.filter(call => call === "commit").length, 1);
});
~~~

These tests verify **orchestration order** and **no write port calls before passing checks**. They do not prove the DB adapter is truly atomic; separate integration tests are needed for unique constraints, capacity contention, outbox writes, and idempotency.

## 14. Integration Tests for Real Boundaries

Critical adapter guarantees cannot be verified with fakes alone.

| What to Test | Scenario | Expected Result |
| --- | --- | --- |
| **Unique enrollment** | Two distinct request IDs for same Learner/Course | Only one enrollment record |
| **Capacity** | Two concurrent requests racing for final seat | Capacity never exceeded |
| **Atomic outbox** | Failure between inserting Enrollment and Outbox | Both roll back; no Enrollment without outbox |
| **Idempotency replay** | Resend same ID + payload after commit | No extra enrollment; returns saved outcome |
| **Idempotency conflict** | Same ID with different payload | Explicitly rejected; never reuses another operation's result |
| **Unknown commit outcome** | Sever connection right after DB commit | Can look up state and retry safely |
| **Delivery retry** | Worker dispatches event then crashes before marking | Causes no duplicate business effects outside contract |
| **State change before commit** | Course closes between read and commit | Adapter refuses write despite passing precheck |

Add **architecture tests** verifying domain/application do not import adapters or ORMs, and **contract tests** for `EnrollmentCommitter` so any new implementation honors port semantics.

When writing concurrency tests, avoid calling `sleep(100)` and hoping for contention. Instead, coordinate requests using barriers or synchronization primitives in the test harness so they contend over the exact target window.

## 15. Common Design Smells

| Design Smell | Risk | Fix |
| --- | --- | --- |
| Calling `save()` before checking permissions or invariants | Creates unauthorized/invalid data | Run validation/authorization/policy before write commands |
| Sending email before commit | False notification when write fails | Save outbox in transaction, send afterward |
| `catch (e) { return false; }` for every exception | Hides indeterminate commit state | Distinguish expected rejections, transient errors, and unknown outcomes |
| `exists()` then `insert()` with no constraint | Race conditions and duplicate writes | Appropriate unique constraints, locks, or conditional writes |
| HTTP retry generates a fresh request ID every time | Double submission after timeout | Keep ID stable per intent, validate payload/actor |
| Wrapping an HTTP payment call inside a DB transaction | Cannot roll back provider side effects | Design sagas, outboxes, and compensation |
| Write port returns only a boolean | Cannot distinguish duplicate, full, closed, or error | Return outcomes meaningful to the Use Case |
| Use Case imports ORM transaction object | Breaks the Dependency Rule | Define inner atomic operations / Unit of Work |
| Heavy validation in controller but none in domain/commit | Other entry points bypass rules | Enforce domain invariants and commit guarantees |
| Returning "enrollment failed" after commit timeout | User retries and causes extra side effects | Look up by request ID, preserve indeterminate state |

### Fail-Fast Is Not Fail-Silent

"Failing fast" means **stopping as soon as we know execution cannot validly continue**, not catching errors and ignoring them. The system still needs structured logging, correlation/request IDs, metrics, and alerts in outer layers while keeping sensitive internals hidden from users. The rule never requires Domain Entities to import a logger framework.

## 16. Multi-Step Use Case Design Checklist

Before implementation, verify:

- [ ] Goal and success outcome are stated clearly.
- [ ] Expected failures at each step are listed with clear meaning.
- [ ] Inputs and actor are checked before unnecessary reads or side effects.
- [ ] Entities/domain policies protect domain invariants.
- [ ] No business side effects occur when prerequisites fail.
- [ ] Concurrency-sensitive checks are re-guaranteed **at commit**.
- [ ] Write ports specify rejection cases and atomicity guarantees.
- [ ] Transactions exclude external provider side effects that cannot participate in the transaction.
- [ ] An idempotency strategy exists for retries and lost responses.
- [ ] Indeterminate commit outcomes have an explicit path rather than guessing.
- [ ] Post-commit notifications use an outbox or appropriate reliable delivery mechanism.
- [ ] Partially failing external systems have explicit states, retries, and compensation.
- [ ] Unit tests verify **no write port calls** when validation/authorization/domain rejects.
- [ ] Integration tests verify atomicity, uniqueness, concurrency, and outbox behavior.
- [ ] Application and domain depend on no specific HTTP/ORM/SDK implementation.

Not every Use Case needs sagas, outboxes, and complex state machines. A read-only task can stay simple; a single-database write may only need a transaction and constraints. **Choose complexity based on the number of systems involved and the consequences of failure**, without ever neglecting side-effect boundaries.

## 17. Applied Questions

**A.** An enrollment Use Case inserts an Enrollment, sends an email, and then checks whether the Course is open. If the Course is closed, does throwing an exception undo the email?

**Answer:** No. Sending email is an external side effect outside the DB transaction. Check status before writing and store notifications via an outbox or post-commit workflow.

**B.** Two requests both read a course with one seat left and both pass domain policy. Is the Use Case completely safe because it checked early?

**Answer:** Not yet. Capacity must be enforced at commit time with transactions, locks, or conditional updates; snapshot prechecks cannot prevent TOCTOU races.

**C.** The database times out immediately after sending `COMMIT`. Should we return `NOT_ENROLLED` and ask the user to submit a new request?

**Answer:** We cannot conclude that. The commit may have succeeded. Look up by request ID and retry safely using the same idempotency key.

**D.** Must every email, such as a password reset reminder, use an outbox?

**Hint:** There is no absolute rule. Weigh criticality, desired consistency, and tolerance for lost or duplicate messages. An outbox is especially valuable when an event must atomically accompany a critical data commit.

**E.** A paid-course Use Case charged the card, but activating course access failed. Can a SQL transaction roll back the charge at the payment provider?

**Answer:** Normally no. You need workflow states, recovery/reconciliation, activation retries, or compensation such as a refund per policy; never assume cross-system rollback.

**F.** A fake-port unit test shows `commit()` is not called when the Course is closed. Is that enough to guarantee duplicate enrollments can never happen?

**Answer:** No. You must test the real implementation for uniqueness, contention, and transactions. Unit tests only verify orchestration under mocked conditions.

**G.** An app saves Enrollment and outbox rows, then returns success; a worker sends the email a few seconds later. Does that contradict "success"?

**Hint:** No, if the `ENROLLED` contract means **enrollment durably persisted**, while notification is an independently tracked async task. If business requires email delivery before success, model different states/outcomes.

**H.** To achieve strict idempotency when a request already committed before the course closed prior to retry, what must change compared to the sample code?

**Answer:** Look up and verify completed request ID outcomes **before re-evaluating mutable conditions**, or design an idempotency orchestration port with equivalent semantics. Bind the request ID to actor/payload and enforce concurrency safety.

## 18. Summary

A Use Case that handles failures gracefully does not necessarily have lots of `try/catch` blocks; it has **the right operation ordering, clear outcome contracts, and protected side-effect boundaries**.

- **Before side effects:** validate inputs and actor, load required facts, apply Entity/domain policies, and reject early when ineligible.
- **At commit time:** re-enforce dynamic state invariants using transactions, uniqueness, locks, or optimistic concurrency; persist data and outbox atomically where appropriate.
- **After commit:** dispatch notifications through reliable workflows with retries and deduplication; do not treat email delivery errors as failures of a committed enrollment.
- **When outcomes are unknown:** use request IDs/idempotency, lookup/reconciliation, and avoid retries that create new effects.
- **Across multiple systems:** model in-progress states, compensation, and sagas rather than expecting SQL rollbacks to undo external side effects.
- **To protect architecture:** Use Cases orchestrate via ports, Entities hold policy, adapters handle transactions and I/O; test both behaviors and boundaries.

The question to ask before every write command or provider call is: **"If the very next step fails, what state will the system be in, will we know whether the effect occurred, and how do we recover safely?"**
