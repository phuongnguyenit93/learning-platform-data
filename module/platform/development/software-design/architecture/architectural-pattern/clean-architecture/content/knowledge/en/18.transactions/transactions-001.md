# Defining Transaction Boundaries from a Business Goal and Protected Invariants

## 1. Starting from the Business Commitment Instead of the Transaction API

In Clean Architecture, a `transaction` is not a concept that should be decided merely by looking at which repository uses an ORM, or how many `save()` steps a controller has. A **transaction boundary** is the set of changes that must be accepted or rejected by the storage system **as an atomic unit**, based on a goal and the **business invariants** that need protection.

A `POST /enrollments/:id/accept` API might perform three critical operations: accepting the enrollment, incrementing the taken seat count, and recording an event to send an email. If only the first two operations commit while the event is lost, the system has succeeded in enrolling the learner without leaving a durable record to notify them. If only the count is incremented without transitioning the enrollment to `accepted`, the system reserves a seat without indicating who received it.

Conversely, you should not open a transaction and wait for an HTTP email provider or a remote payment service to respond. A database cannot roll back an email that has already been sent; holding a transaction open keeps locks held for too long, easily causing contention and timeouts. **A single business goal may contain both a part requiring an atomic commit and a part that must be coordinated outside the commit.**

This is a lesson in the **Transactions** chapter of the Clean Architecture module: choose the boundary based on invariants first, and only then select the appropriate Unit of Work, repository ports, transaction manager, and adapters according to the **Dependency Rule**.

### Learning Objectives

After this lesson, learners can:

1. Translate a business goal into verifiable invariants.
2. Identify the set of data and events that must commit together; separate side effects that complete after commit.
3. Distinguish between **use case boundary**, **aggregate boundary**, **database transaction boundary**, and **network/deployment boundary**.
4. Choose protection mechanisms under concurrent requests: locks, conditional updates, optimistic versioning, or an appropriate isolation level.
5. Design an application-owned **Unit of Work port** without leaking ORM/SQL into entities or use cases.
6. Test rollback, idempotency, concurrency, post-commit failures, and event recovery.

## 2. Terms to Distinguish

| Term | Meaning in Design | Not Synonymous With |
| --- | --- | --- |
| **Business goal** | The commitment that the user or system needs to achieve | An HTTP endpoint or an ORM method |
| **Invariant** | A condition that must always hold true after an accepted state change | An `if` statement evaluated on potentially stale data |
| **Atomicity** | Changes belonging to the same transaction commit together or roll back together | Every action across every service can be rolled back |
| **Consistency** | The committed state satisfies the defined invariants | Every cache, email, or screen is updated immediately |
| **Isolation** | Concurrent transactions do not produce results outside the chosen guarantees | Every query is implicitly equivalent to serial execution |
| **Durability** | Committed changes remain durably stored according to the storage guarantee | The caller has definitely received the HTTP response |
| **Aggregate boundary** | The model scope that protects invariants according to domain design | A table, a class, a service, or automatically a transaction |
| **Unit of Work** | A contract coordinating changes in a unit of persistence, usually wrapping a transaction | Necessarily the API of a specific ORM |
| **Outbox** | A record of an event or intent to send, committed together with source data | A guarantee that the receiver processes it exactly once |
| **Idempotency** | Repeating an operation produces no unintended extra business effect | Having no retries or no duplicate messages |

When referring to a `transaction boundary`, you must state clearly **where the enforcement mechanism resides**. Within a single relational database, it can be a `BEGIN ... COMMIT`. If data spans two databases or two independent services, you must not assume a single `@Transactional` call in the application will protect both.

## 3. Scenario: Accepting an Enrollment with Limited Seats

The learning platform has a course `CLEAN-101` with **30 seats**. A learner has an `Enrollment` in the `pending` state; when the request is accepted, the status becomes `accepted`. The system reserves one seat and notifies the learner.

### 3.1. Defining Success from a Business Perspective

"Accepting an enrollment successfully" means:

- The learner actually owns the enrollment and the enrollment belongs to the right course.
- The course is currently open to accepting enrollments.
- If the enrollment transitions from `pending` to `accepted`, the taken seat count increases by **exactly one**.
- The number of accepted enrollments does not exceed `capacity`.
- A durable event record exists so the system can send a notification after commit.
- If the same command is resent after a timeout, the learner does not take an additional seat.

Whether **the email has arrived in the inbox** is not a condition for the enrollment transaction to succeed. Email is an external side effect that can be processed after the business outcome is committed.

### 3.2. Writing Observable Invariants

| Code | Invariant / Requirement | When Must It Be Protected? |
| --- | --- | --- |
| **I1** | `0 <= acceptedCount <= capacity` | After every transaction affecting seats |
| **I2** | One `pending → accepted` transition corresponds to exactly one claimed seat | In the same atomic commit |
| **I3** | One enrollment must not be accepted multiple times or emit duplicate acceptance events due to retries | When handling the command and at commit |
| **I4** | Do not accept another learner's enrollment or an enrollment for a different course | Before business state changes |
| **I5** | When a `pending → accepted` transition commits, the corresponding outbox event must also commit; if it rolls back, no new event is persisted | In the same source transaction |
| **I6** | Every write path that increments/decrements seats enforces the same rule | Across the entire system, not just one endpoint |

**I2 requires an exact definition of counting.** If `acceptedCount` is the number of currently `accepted` enrollments, a cancellation flow must decrement the count in the same transaction and have rules for duplicates. A counter that is correct only in the acceptance use case but updated incorrectly by the cancellation flow still breaks the global invariant.

**I5 describes writing to the outbox at commit, not email delivery to the destination or retaining events indefinitely.** An event is inserted only when a new transition occurs, and is saved within the same database transaction as the count and the enrollment. The post-commit relay may redeliver the event on failure; outbox retention or cleanup policies later are a separate concern.

### 3.3. Identifying Data That Changes Together

| Data / Side Effect | Inside the Seat-Claim Transaction? | Reason |
| --- | --- | --- |
| `course_offerings.accepted_count` | **Yes** | Protects capacity |
| `enrollments.status` | **Yes** | Prevents an accepted enrollment without a reserved seat |
| `outbox` with `EnrollmentAccepted` | **Yes** | Prevents losing notification intent after commit |
| Sending email via SMTP/HTTP | **No** | External systems cannot roll back with the DB |
| Updating dashboard / cache / search index | Usually **no** | Can be completed afterward within SLA |
| Calling an independent payment system | **Not by default** | Requires its own business process, intermediate states, and recovery |

That is a decision derived from invariants. Do not choose a boundary by "wrapping every line of code in the use case in a transaction" without examining where the resources live.

## 4. From Goal to Transaction Boundary Using Five Questions

A useful analysis technique is to write down explicitly:

1. **What does success mean?** In the example: the enrollment is accepted, one seat is reserved, and the notification intent is not lost.
2. **What must absolutely never be wrong at commit?** Count does not exceed capacity, count/status are not inconsistent, and the event accompanies the transition.
3. **Which data determines the invariants and who owns it?** Course status, `acceptedCount`, enrollment, and outbox all belong to a single controlled data store in the example.
4. **Which changes must commit/roll back together?** Count, status, and outbox.
5. **Which effects can complete later but must be recoverable?** Email, analytics, read models.

~~~mermaid
flowchart TD
  Goal["Goal: accept enrollment and reserve a seat"]
  Goal --> Rules["Invariants I1-I6"]
  Rules --> Scope{"Can a single source<br/>transaction be used?"}
  Scope -->|"Yes"| Tx["Local transaction"]
  Tx --> Lock["Read/lock or conditional update"]
  Lock --> Changes["Increment acceptedCount<br/>Update enrollment.status<br/>Insert outbox event"]
  Changes --> Commit{"Commit?"}
  Commit -->|"Success"| Worker["Outbox relay<br/>sends email after commit"]
  Commit -->|"Failure"| Rollback["Roll back all changes"]
  Scope -->|"No"| Workflow["Design reservation/workflow<br/>and invariants at each owner"]
~~~

If the data is owned by **a single database**, a local transaction is usually the simple choice. If the goal spans services without a shared transaction, you need to re-analyze the commitment and intermediate states rather than promising an atomic commit that does not exist.

## 5. Use Case, Aggregate, and Transaction Boundaries Are Not the Same

### 5.1. Use Case Boundary

`AcceptEnrollment` represents an operation that the application allows. It orchestrates fetching data, invoking policies, requesting writes, and returning results. A use case may have **one write transaction**, multiple prior read-only queries, or coordination steps outside a transaction. **Do not infer that one use case equals one transaction covering all I/O.**

### 5.2. Aggregate Boundary

In DDD, aggregates help protect groups of invariants that require strong consistency. For example, a course offering can own the seat counter and seat-reservation/release behaviors. However, `Enrollment` and `CourseOffering` may be modeled as two separate entities or two separate aggregates.

If the business requires the count and the enrollment to **change atomically together**, the aggregate design must clarify the strategy guaranteeing I2: the same local transaction or a **reservation** when a shared commit is not possible. You cannot assume that placing two classes in the same `domain` directory is enough to guarantee atomicity.

### 5.3. Database Transaction Boundary

This is where storage actually guarantees commit/rollback. You need to determine:

- Which queries/writes share **the same connection or transaction context**?
- Which isolation/locking level is used when multiple requests process the same course?
- Are there locks, constraints, or conditional updates at the data source?
- Are any non-database tasks executed while the transaction still holds locks?

### 5.4. Network and Deployment Boundary

Two modules in the same process that write to **two separate databases** do not automatically share a transaction. Two independently deployed containers might share the same database yet still have ownership and coupling issues. Transaction decisions must be based on **actual resources and guarantees**, not on deployment diagrams.

## 6. Concurrency Analysis: Why Pre-Checking Is Not Enough

Suppose **one seat** remains (`capacity=30, acceptedCount=29`). Two requests A and B concurrently read the course and check `acceptedCount < capacity`:

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant DB as Database
    participant B as Request B
    A->>DB: SELECT accepted_count = 29
    B->>DB: SELECT accepted_count = 29
    DB-->>A: 1 seat left
    DB-->>B: 1 seat left
    A->>DB: Accept enrollment A
    B->>DB: Accept enrollment B
    Note over DB: Without proper synchronization/control,<br/>2 seats may be promised
~~~

Putting `if (count < capacity)` inside a function decorated with `@Transactional` **does not by itself prove safety**. Depending on the isolation level and write pattern, two transactions can still read the same snapshot or cause **lost updates**, **write skew**, **serialization failures**, or lock contention.

### 6.1. Commonly Chosen Mechanisms

| Mechanism | Idea | When Suitable / What to Verify |
| --- | --- | --- |
| **Row-level lock** | Lock the course row before deciding to claim a seat; hold until commit | Requests claiming seats for the same course must be serialized; all write paths on the same resource must follow the lock order |
| **Atomic conditional update** | `UPDATE ... SET count=count+1 WHERE count<capacity` and check row count | Suitable for contended counters; combine with enrollment state in the same transaction |
| **Optimistic concurrency** | Read version, update only if version has not changed | Suitable when conflict rate is not too high; handle conflicts/retry the entire decision |
| **Serializable isolation** | Require effects equivalent to serial transaction execution per DB guarantees | May reject with serialization errors; application must handle bounded retries |
| **Unique/Check constraint** | DB rejects invalid states or duplicate keys | Important safeguard, though cannot replace all cross-table rules |

`READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE` have database-specific behaviors. Do not conclude that an isolation level automatically protects every invariant without analyzing the queries, locking, and testing against the actual DBMS.

### 6.2. Deliberate Lock Ordering

One strategy is that **every enrollment acceptance command must lock the `CourseOffering` row first**, and only then read/modify `Enrollment` and insert into the outbox. This serializes seat-claiming changes for the same course and establishes a consistent lock order.

However, if the cancellation command locks `Enrollment` first and then `CourseOffering`, while acceptance does the reverse, deadlocks can still occur. **Lock ordering must be consistent across use cases touching the same invariants**, and adapters must handle deadlock/serialization errors with a safe retry policy.

## 7. Core Expressing Invariants Without Knowing the Transaction Framework

The following example uses **TypeScript**. The illustrative file `src/core/accept-enrollment.ts` contains domain types, decision function, transaction ports, and the application use case. The core does not import Express, an ORM, a SQL driver, or an SMTP client.

### 7.1. Domain Policy Function

~~~ts
export type CourseOffering = Readonly<{
  id: string;
  status: "draft" | "published" | "closed";
  capacity: number;
  acceptedCount: number;
}>;

export type Enrollment = Readonly<{
  id: string;
  courseId: string;
  learnerId: string;
  status: "pending" | "accepted" | "cancelled";
}>;

export type AcceptanceRejection =
  | "NOT_OWNER"
  | "COURSE_MISMATCH"
  | "INVALID_ENROLLMENT_STATUS"
  | "COURSE_NOT_OPEN"
  | "NO_SEATS";

export type AcceptanceDecision =
  | { kind: "already_accepted" }
  | { kind: "rejected"; reason: AcceptanceRejection }
  | {
      kind: "accept";
      course: CourseOffering;
      enrollment: Enrollment;
    };

export class CorruptDomainStateError extends Error {
  constructor(public readonly code: string) {
    super(code);
  }
}

export function decideAcceptance(
  course: CourseOffering,
  enrollment: Enrollment,
  actorLearnerId: string,
): AcceptanceDecision {
  if (
    !Number.isSafeInteger(course.capacity) ||
    !Number.isSafeInteger(course.acceptedCount) ||
    course.capacity < 0 ||
    course.acceptedCount < 0 ||
    course.acceptedCount > course.capacity
  ) {
    throw new CorruptDomainStateError("INVALID_COURSE_CAPACITY");
  }
  if (course.id !== enrollment.courseId) {
    return { kind: "rejected", reason: "COURSE_MISMATCH" };
  }
  if (actorLearnerId !== enrollment.learnerId) {
    return { kind: "rejected", reason: "NOT_OWNER" };
  }

  // Retrying the same enrollment after commit does not claim another seat.
  if (enrollment.status === "accepted") {
    return { kind: "already_accepted" };
  }
  if (enrollment.status !== "pending") {
    return {
      kind: "rejected",
      reason: "INVALID_ENROLLMENT_STATUS",
    };
  }
  if (course.status !== "published") {
    return { kind: "rejected", reason: "COURSE_NOT_OPEN" };
  }
  if (course.acceptedCount >= course.capacity) {
    return { kind: "rejected", reason: "NO_SEATS" };
  }

  return {
    kind: "accept",
    course: { ...course, acceptedCount: course.acceptedCount + 1 },
    enrollment: { ...enrollment, status: "accepted" },
  };
}
~~~

This is a **pure** function: given valid states, it decides whether a seat can be accepted and returns the new states. Testing it requires no database. However, it **does not by itself guarantee concurrency safety**: if two calls both read `acceptedCount=29`, both can decide to accept. The adapter must ensure the data used for the decision is not subject to unsafe races.

### 7.2. Port Defining the Atomic Scope Needed by the Application

Continuing `src/core/accept-enrollment.ts`:

~~~ts
export type EnrollmentAcceptedEvent = Readonly<{
  eventId: string;
  enrollmentId: string;
  courseId: string;
  learnerId: string;
}>;

// Used only inside the transaction callback provided by the adapter.
export interface AcceptanceTx {
  loadCourseForUpdate(id: string): Promise<CourseOffering | null>;
  loadEnrollment(id: string): Promise<Enrollment | null>;
  saveCourse(course: CourseOffering): Promise<void>;
  saveEnrollment(enrollment: Enrollment): Promise<void>;
  appendOutbox(event: EnrollmentAcceptedEvent): Promise<void>;
}

// Interface defined by application, implemented by infrastructure.
export interface AcceptanceUnitOfWork {
  runInTransaction<T>(
    work: (tx: AcceptanceTx) => Promise<T>,
  ): Promise<T>;
}

export type AcceptEnrollmentResult =
  | { kind: "accepted"; enrollmentId: string; repeated: boolean }
  | {
      kind: "rejected";
      reason:
        | AcceptanceRejection
        | "COURSE_NOT_FOUND"
        | "ENROLLMENT_NOT_FOUND";
    };

export type AcceptEnrollmentCommand = Readonly<{
  courseId: string;
  enrollmentId: string;
  actorLearnerId: string;
}>;
~~~

The name `loadCourseForUpdate` is not a mandatory SQL statement, but **the contract must state the guarantee clearly**: within the transaction scope, requests modifying seats for the same course are synchronized so they do not simultaneously accept based on stale state. For an adapter using optimistic locking or conditional updates, the port design may differ; what must be preserved is the **business guarantee**, not the method name.

### 7.3. Use Case Specifying Exactly What Happens Inside the Commit

Continuing `src/core/accept-enrollment.ts`:

~~~ts
export class AcceptEnrollment {
  constructor(private readonly unitOfWork: AcceptanceUnitOfWork) {}

  async execute(
    command: AcceptEnrollmentCommand,
  ): Promise<AcceptEnrollmentResult> {
    if (
      !command.courseId.trim() ||
      !command.enrollmentId.trim() ||
      !command.actorLearnerId.trim()
    ) {
      throw new Error("INVALID_ACCEPT_ENROLLMENT_COMMAND");
    }

    return this.unitOfWork.runInTransaction<AcceptEnrollmentResult>(
      async tx => {
        // Lock/synchronize the course first, then read the enrollment.
        const course = await tx.loadCourseForUpdate(command.courseId);
        if (!course) {
          return { kind: "rejected", reason: "COURSE_NOT_FOUND" };
        }

        const enrollment = await tx.loadEnrollment(command.enrollmentId);
        if (!enrollment) {
          return { kind: "rejected", reason: "ENROLLMENT_NOT_FOUND" };
        }

        const decision = decideAcceptance(
          course,
          enrollment,
          command.actorLearnerId,
        );
        if (decision.kind === "rejected") {
          return { kind: "rejected", reason: decision.reason };
        }
        if (decision.kind === "already_accepted") {
          return {
            kind: "accepted",
            enrollmentId: enrollment.id,
            repeated: true,
          };
        }

        // These three operations MUST commit or roll back together.
        await tx.saveCourse(decision.course);
        await tx.saveEnrollment(decision.enrollment);
        await tx.appendOutbox({
          eventId: "enrollment-accepted:" + enrollment.id + ":v1",
          enrollmentId: enrollment.id,
          courseId: course.id,
          learnerId: enrollment.learnerId,
        });

        return {
          kind: "accepted",
          enrollmentId: enrollment.id,
          repeated: false,
        };
      },
    );
  }
}
~~~

In this use case:

- **Core** owns the policy and the ports; it does not import a transaction manager.
- **Application** chooses what must commit together: course, enrollment, outbox.
- **Adapter** must run the callback inside a real transaction, commit when the callback completes, and roll back if the callback throws.
- When already `accepted`, a repeated command returns `repeated=true`, **without incrementing the count or creating a new event**.
- An `appendOutbox` failure must cause both the count and the enrollment to roll back; never return an accepted result from a failed transaction.

The event ID is chosen to be stable for **a single `pending → accepted` transition**. If the business allows cancelling and re-accepting multiple times, a version/transition ID must be added to the event; the `v1` ID above cannot be reused across all independent transitions.

## 8. Adapter: Transaction Is an Implementation Guarantee, Not a Decorative Decorator

An adapter using PostgreSQL/SQL Server/MySQL or an ORM with transaction support can implement `AcceptanceUnitOfWork`. The idea:

~~~mermaid
sequenceDiagram
    participant UC as AcceptEnrollment
    participant UOW as UnitOfWork adapter
    participant DB as Database
    UC->>UOW: runInTransaction(work)
    UOW->>DB: BEGIN
    UC->>UOW: loadCourseForUpdate()
    UOW->>DB: SELECT course ... FOR UPDATE
    DB-->>UOW: Protected course
    UC->>UOW: loadEnrollment()
    UOW->>DB: SELECT enrollment
    DB-->>UOW: Enrollment
    Note over UC: decideAcceptance(...)
    UC->>UOW: saveCourse + saveEnrollment
    UOW->>DB: UPDATE course, enrollment
    UC->>UOW: appendOutbox(event)
    UOW->>DB: INSERT outbox
    UOW->>DB: COMMIT
    UOW-->>UC: AcceptEnrollmentResult
~~~

All statements must use **the transaction/connection context provided by the adapter**. If a repository opens a new connection outside the transaction, that statement may commit on its own even though the outer function looks like it is using a Unit of Work.

### 8.1. Pseudo-SQL Illustrating the Atomic Commit Boundary

~~~sql
BEGIN;

-- 1. Lock the source managing capacity.
SELECT id, status_code, capacity, accepted_count
FROM course_offerings
WHERE id = :course_id
FOR UPDATE;

-- 2. Read enrollment after locking course in the shared order.
SELECT id, course_id, learner_id, status
FROM enrollments
WHERE id = :enrollment_id;

-- 3. Application applies decideAcceptance(...).
-- If already accepted, return idempotent outcome without writing.
-- If rejected, end transaction with no changes.

-- 4. For decision = accept:
UPDATE course_offerings
SET accepted_count = accepted_count + 1
WHERE id = :course_id
  AND accepted_count < capacity
  AND status_code = 'P';

UPDATE enrollments
SET status = 'accepted'
WHERE id = :enrollment_id
  AND course_id = :course_id
  AND learner_id = :learner_id
  AND status = 'pending';

INSERT INTO outbox(event_id, event_type, payload)
VALUES (:event_id, 'EnrollmentAccepted', :event_payload);

COMMIT;
~~~

**This is only pseudo-SQL illustrating ordering and conditions**, not a runnable verbatim script. The adapter must verify **each `UPDATE` modifies exactly one row**; otherwise, it must roll back and express the conflict/rejection according to the contract. Drivers differ in parameter syntax and how affected row counts are retrieved.

Useful database safeguards:

- `CHECK (capacity >= 0)`, `CHECK (accepted_count >= 0)`, and `CHECK (accepted_count <= capacity)`.
- `UNIQUE (course_id, learner_id)` if the product specifies one enrollment per learner/course across its entire lifecycle. If re-enrollment or multiple terms exist, adjust the unique key to match the actual policy.
- `UNIQUE (outbox.event_id)` to avoid recording duplicate transitions.
- Update `Enrollment.status` conditionally with `status='pending'`, without overwriting a newer status.

**A `CHECK` on a single row does not automatically protect cross-table invariants** such as `acceptedCount` equaling the exact number of accepted enrollments; all write paths must follow the same transaction protocol and have reconciliation tooling if a stored counter is used.

### 8.2. What If an ORM Is Used?

An implementation may use an ORM's `transaction(callback)`; repositories or adapters operating inside the callback must receive the same **transaction-scoped session/client**. Do not pass `Prisma.TransactionClient`, `EntityManager`, or `DbContext` into core signatures if infrastructure independence is the goal.

~~~ts
// Infrastructure pseudocode, not a specific ORM API.
class DatabaseUnitOfWork implements AcceptanceUnitOfWork {
  constructor(private readonly db: DatabaseDriver) {}

  async runInTransaction<T>(
    work: (tx: AcceptanceTx) => Promise<T>,
  ): Promise<T> {
    return this.db.transaction(async session => {
      const adapter = new SqlAcceptanceTx(session);
      return work(adapter);
    });
  }
}
~~~

The two names `DatabaseDriver` and `SqlAcceptanceTx` are infrastructure placeholders. They must properly fulfill the `AcceptanceTx` contract, including locking/conditional updates and commit/rollback. Do not copy this pseudocode and treat it as a complete TypeScript package.

### 8.3. Composition Root Wiring Dependencies

~~~ts
// Wired at bootstrap: only the outer layer knows concrete implementations.
const unitOfWork = new DatabaseUnitOfWork(databaseDriver);
const acceptEnrollment = new AcceptEnrollment(unitOfWork);
const httpController = new AcceptEnrollmentHttpController(acceptEnrollment);
~~~

The controller receives the command from the request/principal and maps `AcceptEnrollmentResult` to HTTP. It does not open a database transaction directly; the core knows nothing about HTTP. When changing SQL/ORM, only the `AcceptanceUnitOfWork` implementation and composition root have to change if the application contract is preserved.

## 9. Why a Transaction Does Not Encompass Email and External APIs

A common mistake:

~~~ts
// Do not expect this to be a true atomic transaction.
await db.transaction(async tx => {
  await tx.acceptEnrollment();
  await smtp.sendEmail();       // External I/O outside DB, cannot be rolled back.
  await paymentApi.capture();   // Another system, with its own failure window.
});
~~~

If `smtp.sendEmail()` succeeds but the DB commit fails, the sent email cannot be "undone" with a SQL rollback. If the provider is slow, the transaction holds locks for a long time. If the payment API succeeds but the DB rolls back, money and enrollment state diverge.

The solution must follow the requirements:

1. **Commit source data together with the outbox event**: ensures a durable record of the intent to emit the event.
2. **Send after commit**: a worker reads the outbox, dispatches to a queue/email provider, and marks it processed upon acknowledgment.
3. **Handle redelivery**: the relay may crash after sending but before persisting the ack; the consumer or provider needs dedup/idempotency support if duplicate effects must be bounded.
4. **Monitor exceptions**: backlog, retry count, latency, dead-letter queues, or states needing manual handling.

~~~mermaid
sequenceDiagram
    participant App as AcceptEnrollment
    participant DB as Database + Outbox
    participant Relay as Outbox relay
    participant Mail as Email provider
    App->>DB: Transaction writes enrollment + count + outbox
    DB-->>App: COMMIT succeeded
    App-->>App: Return accepted
    Relay->>DB: Read unprocessed events
    Relay->>Mail: Send notification(eventId)
    Mail-->>Relay: Ack or timeout
    Relay->>DB: Mark event processed upon ack
    Note over Relay,Mail: If crash after send before ack,<br/>event may be sent again
~~~

**An outbox does not by itself guarantee exactly-once delivery.** It resolves the mismatch between committed data and the intent to emit an event. Delivery and processing at the target system can be **at-least-once**, so idempotent consumers, stable event IDs, and error handling are required.

## 10. Failure Windows to Analyze Before Implementation

| Failure Timing | Possible Remaining State | How to Handle |
| --- | --- | --- |
| Business validation rejects before writing | No changes | Return domain rejection code |
| `UPDATE` count fails | Transaction not committed | Roll back; return conflict or appropriate infrastructure error |
| `UPDATE` enrollment fails after incrementing count | Count modified in uncommitted transaction | Roll back **the count as well** |
| `INSERT` outbox fails | Count/enrollment modified in uncommitted transaction | Roll back everything |
| Database crashes before commit | No commit confirmation | Depends on DB recovery result; caller may need to reconcile |
| Commit succeeds but HTTP response is lost | Enrollment accepted; caller sees timeout | Retry with stable ID or query result; do not record a second time |
| Worker stops before sending | Outbox still has unprocessed record | Recover worker and reprocess |
| Provider finishes processing but ack is lost | Unclear whether sent | Retry/dedup per provider capability; do not claim exactly once |
| Two requests contend for the last seat | One or more transactions conflict | Lock/conditional update; only one command accepted within capacity |
| A transaction hits deadlock/serialization failure | DB may roll back transaction | Bounded retry with the same operation ID; do not retry blindly |

### 10.1. "Timeout" Does Not Mean "Not Committed"

Suppose:

~~~text
Client      Server                 DB
  |           |                    |
  |--- POST ->|--- BEGIN/UPDATE -->|
  |           |<------ COMMIT OK --|
  |<-- connection dropped X        |
  |                                |
  | client sees no response        |
  | DB already accepted enrollment |
~~~

The client cannot conclude the operation did not execute simply because it received no response. Use `enrollmentId` or a stable **idempotency key/operation ID** to query status or resend without incrementing the seat count a second time. For commands creating new enrollments, the idempotency key must be stored with the result/unique key under agreed rules.

### 10.2. Transaction Retries Must Be Conditional

Retrying is reasonable for certain transient errors such as serialization conflicts or deadlocks **when the entire callback performs only rollbackable operations** and emits no external side effects. Use bounded retry counts, appropriate backoff, and observability metrics. Do not automatically retry indefinitely on `NOT_OWNER`, `NO_SEATS`, or corrupt domain data.

If a transaction callback already called email or an external payment service, retrying the entire callback can cause **duplicate emails/duplicate charges**. That is why transaction callbacks must be kept short and contain only operations covered by the source write guarantee.

## 11. Testing the Core Independently of the Database with a Fake Unit of Work

Unit tests verify **business behavior and contract rollback requirements**. Below is a fake with staged state: it only "commits" changes into memory when the callback finishes successfully. The fake **does not simulate real row locks or isolation**.

Illustrative file `test/accept-enrollment.test.ts` using **Vitest**:

~~~ts
import { describe, expect, it } from "vitest";
import {
  AcceptEnrollment,
  type AcceptanceTx,
  type AcceptanceUnitOfWork,
  type CourseOffering,
  type Enrollment,
  type EnrollmentAcceptedEvent,
} from "../src/core/accept-enrollment";

class FakeUnitOfWork implements AcceptanceUnitOfWork {
  events: EnrollmentAcceptedEvent[] = [];
  failOutbox = false;

  constructor(
    public course: CourseOffering,
    public enrollment: Enrollment,
  ) {}

  async runInTransaction<T>(
    work: (tx: AcceptanceTx) => Promise<T>,
  ): Promise<T> {
    // Stage changes to simulate commit/rollback.
    let nextCourse = { ...this.course };
    let nextEnrollment = { ...this.enrollment };
    const nextEvents = [...this.events];

    const tx: AcceptanceTx = {
      loadCourseForUpdate: async id =>
        nextCourse.id === id ? { ...nextCourse } : null,
      loadEnrollment: async id =>
        nextEnrollment.id === id ? { ...nextEnrollment } : null,
      saveCourse: async value => {
        nextCourse = { ...value };
      },
      saveEnrollment: async value => {
        nextEnrollment = { ...value };
      },
      appendOutbox: async event => {
        if (this.failOutbox) throw new Error("OUTBOX_INSERT_FAILED");
        nextEvents.push({ ...event });
      },
    };

    const result = await work(tx);
    // Update source state only after every step succeeds.
    this.course = nextCourse;
    this.enrollment = nextEnrollment;
    this.events = nextEvents;
    return result;
  }
}

const course: CourseOffering = {
  id: "CLEAN-101",
  status: "published",
  capacity: 2,
  acceptedCount: 1,
};
const enrollment: Enrollment = {
  id: "enr-7",
  courseId: "CLEAN-101",
  learnerId: "learner-7",
  status: "pending",
};
const command = {
  courseId: "CLEAN-101",
  enrollmentId: "enr-7",
  actorLearnerId: "learner-7",
};

describe("AcceptEnrollment", () => {
  it("commits status, seat count, and outbox together", async () => {
    const uow = new FakeUnitOfWork(course, enrollment);
    const result = await new AcceptEnrollment(uow).execute(command);

    expect(result).toEqual({
      kind: "accepted",
      enrollmentId: "enr-7",
      repeated: false,
    });
    expect(uow.course.acceptedCount).toBe(2);
    expect(uow.enrollment.status).toBe("accepted");
    expect(uow.events).toHaveLength(1);
    expect(uow.events[0].eventId)
      .toBe("enrollment-accepted:enr-7:v1");
  });

  it("retry does not claim another seat or emit another event", async () => {
    const uow = new FakeUnitOfWork(course, enrollment);
    const useCase = new AcceptEnrollment(uow);
    await useCase.execute(command);

    await expect(useCase.execute(command)).resolves.toEqual({
      kind: "accepted",
      enrollmentId: "enr-7",
      repeated: true,
    });
    expect(uow.course.acceptedCount).toBe(2);
    expect(uow.events).toHaveLength(1);
  });

  it("when no seats remain, state is not modified", async () => {
    const full = { ...course, acceptedCount: 2 };
    const uow = new FakeUnitOfWork(full, enrollment);

    await expect(new AcceptEnrollment(uow).execute(command))
      .resolves.toEqual({ kind: "rejected", reason: "NO_SEATS" });
    expect(uow.enrollment.status).toBe("pending");
    expect(uow.events).toHaveLength(0);
  });

  it("outbox write failure rolls back count and enrollment", async () => {
    const uow = new FakeUnitOfWork(course, enrollment);
    uow.failOutbox = true;

    await expect(new AcceptEnrollment(uow).execute(command))
      .rejects.toThrow("OUTBOX_INSERT_FAILED");
    expect(uow.course.acceptedCount).toBe(1);
    expect(uow.enrollment.status).toBe("pending");
    expect(uow.events).toHaveLength(0);
  });

  it("actor not owning enrollment is rejected before writing", async () => {
    const uow = new FakeUnitOfWork(course, enrollment);
    const result = await new AcceptEnrollment(uow).execute({
      ...command,
      actorLearnerId: "someone-else",
    });
    expect(result).toEqual({ kind: "rejected", reason: "NOT_OWNER" });
    expect(uow.course.acceptedCount).toBe(1);
    expect(uow.events).toHaveLength(0);
  });
});
~~~

**Important limitation to remember:** the fake runs sequentially within a single process; two concurrent calls to `runInTransaction` on the fake could still read the same stale state if run in parallel. Testing with a fake proves the business structure and that the use case **requires** rollback; it does not prove the real adapter provides isolation.

## 12. Integration Tests to Prove Real Transaction Boundaries

To verify row-locking strategies, conditional updates, and SQL constraints, a **real database/driver** with at least two separate connections/transactions is required.

### 12.1. Contention for the Last Seat Scenario

1. Seed a course with `capacity=1`, `acceptedCount=0`, status `published`.
2. Create two pending enrollments belonging to two different learners.
3. Run two `AcceptEnrollment` commands concurrently using two connections.
4. Wait for completion; expect **exactly one** new accepted command and the other returning `NO_SEATS` or a conflict translated into the corresponding result.
5. Inspect the database: `acceptedCount=1`, only **one** accepted enrollment, and only **one** outbox event for the accepted transition.

### 12.2. Step-by-Step Rollback Scenarios

- Inject an error at the enrollment update step after the count has incremented → both count and status return to their prior state.
- Inject an error when writing to the outbox → count and status roll back, with no dangling event.
- Duplicate `eventId` → unique constraint prevents invalid write; transaction fails and rolls back by design.
- Wrong `learnerId` or non-existent course → no updates.
- Retry on the same already-accepted enrollment → does not increment count and does not write a new event.

### 12.3. Conflict Scenarios with Other Use Cases

Do not test only two acceptance commands. Run concurrently:

- One learner accepts an enrollment while another learner cancels an enrollment.
- An admin reduces capacity while a new enrollment is being accepted.
- Two commands operate on the same enrollment in different states.

Those write paths must adhere to **the same invariants, lock/optimistic version ordering, and transaction strategy**. If an admin is allowed to reduce capacity without checking the latest count at commit, I1 can still be broken even if `AcceptEnrollment` is flawless.

### 12.4. What Tests Need to Prove

| Test Layer | Evidence Required |
| --- | --- |
| **Domain unit** | `decideAcceptance` rejects and produces new states correctly |
| **Application unit** | Use case calls the right ports, does not write on rejection, requires outbox in the same commit |
| **Adapter integration** | Transaction uses the same connection/context; rollback protects all changes |
| **Concurrency integration** | Invariants hold when multiple transactions interleave |
| **Recovery / outbox** | Event commits with business data, relay reprocesses after crash |
| **End-to-end** | Client retry after timeout confirms outcome without causing duplicate effects |

Never rely solely on a unit test and declare the system ACID-compliant. **ACID is a guarantee of the transaction implementation under specific conditions**, and must be verified through the real adapter and database access path.

## 13. When Committing in the Same Database Is Not Possible

Suppose **Inventory Service** owns seat counts, **Enrollment Service** owns enrollment state, and **Notification Service** sends notifications. Each service has its own database. In that case, you cannot assume a single SQL transaction callback covers all of them.

An appropriate design can be a **reservation workflow**:

~~~mermaid
stateDiagram-v2
  [*] --> Pending
  Pending --> Reserving: Request seat hold with reservationId
  Reserving --> Accepted: Inventory confirms seat hold
  Reserving --> Rejected: Inventory rejects (no seats)
  Reserving --> Reconciling: Timeout or unknown outcome
  Reconciling --> Accepted: Reconciliation finds seat held
  Reconciling --> Rejected: Proven not held or released
  Accepted --> [*]
  Rejected --> [*]
~~~

Here, **Inventory** must protect the invariant of not exceeding capacity within the data it owns; **Enrollment** has intermediate states `Reserving` or `Reconciling`. The UI must not report accepted just because it sent the HTTP seat-hold request. Messages/commands need a **stable reservation ID**, idempotency, expiration mechanisms, and reconciliation.

If a later step cannot complete, a **compensation** can release the reservation or cancel the enrollment according to policy. Compensation is a new business action, **not a physical rollback** of transactions already committed in other services. Side effects such as emails or payments may not be completely "reversible."

Design takeaway: **a cross-service goal may require multiple local transactions and a recovery workflow**, rather than one "giant transaction." The state model and user-facing commitments must change accordingly.

## 14. Choosing a Just-Right Transaction Boundary: Neither Too Narrow Nor Too Wide

| Approach | Risk | Adjustment |
| --- | --- | --- |
| Each repository `save` commits separately | Count incremented while enrollment is not accepted | Wrap changes sharing an invariant in one transaction |
| One transaction held open across email/HTTP providers | Long lock duration, rollback cannot undo external I/O | Use outbox; perform external side effects after commit |
| Putting an entire multi-minute workflow in a DB transaction | Timeouts, lock contention, hard recovery | Split workflow into short steps/transactions |
| Opening a transaction only around the final `INSERT` | Decision based on stale state | Lock/conditional update or appropriate isolation |
| Including unrelated reports/read queries in a write transaction | Increases lock duration and deadlock risk | Keep only reads/writes needed for commit invariants |
| Retrying an entire use case that includes external I/O | Duplicate emails, duplicate payment captures | Design idempotency; keep I/O outside retryable transactions |

### 14.1. When a Transaction Modifies Only One Table

A multi-interface `UnitOfWork` is not always needed. If an operation updates a single row conditionally, an **atomic conditional update** in a repository may already be a sufficient transaction to protect the invariant:

~~~sql
UPDATE course_offerings
SET accepted_count = accepted_count + 1
WHERE id = :course_id
  AND accepted_count < capacity;
~~~

However, **in the enrollment problem**, the enrollment and outbox must also be updated. A single `UPDATE` statement does not satisfy I2/I5; a transaction covering the changes or another state machine design with equivalent guarantees is required.

### 14.2. Do Not Use "Transactions" as a Substitute for Data Ownership

One module could directly update another module's table if they share a database, but doing so can violate ownership boundaries and leave the other module unaware that its invariants were mutated. You must define **who owns the state and write policies**; a technical transaction does not by itself resolve coupling between bounded contexts.

### 14.3. Do Not Forget Read-Only Transactions

Some use cases read multiple snapshots and require observational consistency; they can use a **read-only transaction** or a consistent snapshot depending on database capabilities. However, do not keep a long transaction open just to render reports when an appropriate projection/query can be used.

A read boundary serves **consistent observation**, which differs from a write boundary serving **commit-time invariant protection**. Choose isolation levels and read sources (primary, replica, cache) according to the data freshness actually required.

## 15. Transaction Analysis Process for a New Use Case

When receiving a business requirement, follow this process before picking an ORM and transaction annotations:

1. **Write the post-success commitment:** what does the user receive? A durably persisted state or merely a request in flight?
2. **List invariants:** express them as verifiable conditions over the committed state.
3. **Identify owners and storage systems:** does data live in one database or across multiple services? Who has authority to change each part?
4. **Draw the atomic change set:** which fields/tables/events must commit or roll back together?
5. **Separate external I/O:** must email, payment, search index, cache, and telemetry complete immediately or can they recover later?
6. **Analyze concurrency:** concurrent requests, cancellation/capacity-change flows, lost updates, deadlocks, retries.
7. **Choose the transaction strategy:** locks, conditional updates, optimistic versioning, isolation, and unique/check constraints.
8. **Define ports by business guarantees:** the application requires atomicity without importing a transaction manager or ORM.
9. **Design for unknown outcomes:** post-commit timeouts, idempotency keys, result queries, and reconciliation.
10. **Write tests from failure windows:** policy unit tests; rollback, concurrency, and outbox integration tests; crash recovery tests.

### Review Checklist

- Does the business goal clearly state the conditions for success?
- Which invariants must hold **at commit**, and which are allowed to converge afterward?
- Are there any other write paths that could break this transaction's invariants?
- Do all SQL/ORM updates use **the same transaction context**?
- Is any non-DB I/O called while holding locks?
- Are there mechanisms protecting concurrent requests and retries?
- Are affected row counts / unique constraints checked, with rollback on partial write failure?
- Does the outbox commit together with source data, and does the relay handle duplicates and recovery?
- When a response is lost, does the client have a way to query/retry without causing duplicate effects?
- Are there real multi-connection tests proving the storage guarantees?
- Does the core remain independent of databases, frameworks, and email providers per the Dependency Rule?

## 16. Practice Exercises and Acceptance Criteria

### Scenario A — Enrolling in a Course with One Seat Left

Two learners accept enrollments simultaneously. Each request reads `acceptedCount=29` and `capacity=30`, then updates its own enrollment. Point out which `if` condition is insufficient, which mechanism must protect at the DB level, and the acceptable final state.

**Acceptance criteria:** after both transactions, exactly one new enrollment is accepted, the count does not exceed 30, and there is exactly one outbox event for the successful transition.

### Scenario B — Email Sent Successfully but `COMMIT` Fails

The use case calls the email provider inside the transaction before commit. The provider returns 200, but the DB rolls back. Why can this not be considered an atomic transaction? How would you reorganize the boundary?

**Hint:** email is an external side effect; write to the outbox alongside source changes, send after commit, and handle redelivery.

### Scenario C — HTTP Response Lost After `COMMIT`

The learner is already accepted, the server sends the response, but the connection drops. The client resends the command. How do you prevent incrementing `acceptedCount` a second time?

**Hint:** use a stable business ID / operation ID, detect `accepted` and return an idempotent result, without inserting the event again.

### Scenario D — Admin Reduces Capacity While a Learner Is Being Accepted

An admin wants to change `capacity` from 30 down to 29 while another request increments `acceptedCount` from 28 to 29. Choose a locking/version/conditional-update approach to guarantee `acceptedCount <= capacity` after commit. If the admin wants to reduce it down to 28, what must happen?

**Hint:** only a valid state commits; reducing below the latest `acceptedCount` is rejected. Commands modifying count/capacity must follow the same concurrency strategy.

### Scenario E — Two Databases Without a Shared Transaction

Enrollment Service and Inventory Service have independent databases. A seat-hold request succeeds in Inventory, but the response is lost. What state must Enrollment Service show, how should it retry, and how should it reconcile?

**Hint:** `Reserving/Reconciling` state, idempotent reservation ID, Inventory protects capacity, workflow checks the outcome and compensates when needed.

## 17. Conclusion

**Transaction boundaries must be derived from business goals and invariants**, not from controller boundaries, repository counts, or ORM convenience. In the enrollment acceptance example, the taken seat count, enrollment status, and outbox event must commit or roll back together; emails and read models are processed outside the transaction with appropriate recovery mechanisms.

Clean Architecture helps express those requirements through **domain policies**, **application use cases**, and **internally owned Unit of Work / repository ports**. Adapters use database transactions, locks, conditional updates, and constraints to deliver the guarantees the core requires. When resources span multiple services, model intermediate states, idempotency, and compensating workflows rather than assuming a distributed atomic commit exists.

A sound transaction design is **broad enough to protect invariants** yet **short enough to avoid holding locks across external I/O**, backed by evidence from real rollback and concurrency tests. That is the foundation enabling a system to swap databases or frameworks while preserving business policies and user commitments.
