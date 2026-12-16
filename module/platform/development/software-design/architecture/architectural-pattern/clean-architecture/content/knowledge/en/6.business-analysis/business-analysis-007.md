# Defining Consistency Boundaries and Potential Failure Modes

## 1. Why Must Consistency Analysis Come Before Layering?

**Clean Architecture** separates business policies from UI, databases, and frameworks through the **Dependency Rule**: inner components never depend on outer details. Yet a system with properly organized entities, use cases, ports, and adapters can still **oversell seats**, **double-charge payments**, or **drop notifications** if the designer has not defined consistency requirements and failure scenarios.

During **business analysis**, the first question is not "which ORM transaction should we use?", but rather:

- Which conditions must **never be violated**, even when many requests execute concurrently?
- Which data must change **atomically**, and which data can synchronize later?
- Which component owns the data and bears responsibility for enforcing each invariant?
- If the database, network, queue, or external service fails mid-way, **what state remains valid and recoverable**?
- What should users, API callers, and operations teams see when it is **uncertain whether an operation succeeded**?

After this lesson, learners can identify **business invariants**, choose **consistency boundaries**, describe states and failure points, design ports that express atomic guarantees, and select tests for concurrency, retries, duplicate messages, and partial failures.

## 2. Commonly Confused Terms

| Concept | Meaning | What Not to Infer |
| --- | --- | --- |
| **Business invariant** | A condition that must always hold true for committed state—e.g., accepted seats never exceed capacity | A UI check cannot protect an invariant against concurrency |
| **Consistency boundary** | Scope of data and operations treated as a single valid change per business rules | Does not necessarily match one class, one table, or one microservice |
| **Transaction boundary** | Scope of reads/writes guaranteed by a storage engine to commit or rollback together | Does not automatically span HTTP calls, email, or two separate databases |
| **Strong consistency on an action** | Once an action reports success, required invariants already hold at commit time | Does not require every report, cache, and external notification to update instantly |
| **Eventual consistency** | Certain replicas or side effects may update with delay and eventually converge if delivery/processing works | Does not mean "leave it alone and data fixes itself" |
| **Idempotency** | Repeating the same valid request produces no extra unintended side effects | Does not automatically ensure external emails or vendor APIs execute only once |
| **Compensation** | A business action meant to undo or offset committed effects when a multi-step flow cannot finish | Not a physical rollback; may emit new events and audit trails |

**Consistency boundaries, process boundaries, network boundaries, and deployment boundaries are distinct decisions.** Two entities in two classes may still need to change within one transaction. Conversely, two modules in the same process do not automatically gain atomicity if they write to two separate storage systems.

## 3. Running Scenario: Course Enrollment with Seat Limits

A learning platform opens a course with **30 seats**. Learners create enrollment requests in `pending` state; once accepted, status transitions to `accepted` and one seat is reserved for that learner. The system sends a confirmation email after acceptance.

Data concepts:

| Object | Relevant Fields | Responsibility |
| --- | --- | --- |
| **CourseOffering** | `id`, `capacity`, `acceptedCount` | Manages capacity and accepted seat count |
| **Enrollment** | `id`, `courseId`, `learnerId`, `status` | Manages enrollment status and owner |
| **EnrollmentAccepted event** | `eventId`, `enrollmentId`, `courseId`, `learnerId` | Announces a committed change for downstream processing |
| **Email delivery** | `eventId`, recipient, delivery status | Sends notification via external provider |

**Business rules to confirm with the product owner:**

1. **I1 — Never oversell seats:** after every commit, `0 <= acceptedCount <= capacity`.
2. **I2 — Never accept an enrollment without holding a seat:** transitioning an enrollment from `pending` to `accepted` must increment `acceptedCount` in **the same atomic change**.
3. **I3 — Never accept the same enrollment twice:** repeated requests for an already-`accepted` enrollment return a consistent result **without incrementing seats again** or emitting duplicate acceptance events.
4. **I4 — Only the owning learner may self-confirm:** learner ID comes from a trusted identity source; every business entry point must enforce this.
5. **I5 — At most one enrollment per learner per course** (illustrative business assumption); requires an appropriate uniqueness constraint in storage, not merely a pre-insert check.
6. **I6 — Notifications send post-commit:** email may lag or retry, but must never corrupt seat counts or lose the accepted outcome.

Rule I5 is an **assumption requiring confirmation**, since a product might allow retakes or per-term enrollments. In that case, the uniqueness key must include the term or apply only to active statuses.

### 3.1. Classifying Consistency by Business Impact

| What Must Hold | Required Consistency Level | Rationale |
| --- | --- | --- |
| Never exceed `capacity` | **Immediate at commit** | Overselling creates an unfulfillable commitment |
| `accepted` status matches reserved seat | **Atomic** in an appropriate write unit | Avoid accepted without a seat or lost seat without accepted |
| No duplicate enrollments | **At commit**, backed by unique constraint | Two concurrent requests can both read "not found" |
| Confirmation email arrives in inbox | **Can complete later** | Network and mail provider lie outside the enrollment transaction |
| Dashboard lists/statistics | **May lag within agreed SLA** | Read models/caches can update asynchronously |
| Acceptance event log for notifications | **Committed with the business change** | Avoid succeeding on acceptance while losing the signal entirely |

A system can combine **strong consistency for seat counts** with **eventual consistency for email, caches, and reports**. Avoid stuffing every side effect into one giant transaction at all costs.

## 4. Choosing Consistency Boundaries from Invariants, Not Class Diagrams

The key detail here is that both **CourseOffering** and **Enrollment** participate in rules I1 and I2. One design treats the whole action "reserve a seat and accept enrollment" as **one consistent write boundary**, even though they are modeled as two entities.

~~~mermaid
flowchart LR
    Request["AcceptEnrollment command"] --> UC["Use case<br/>AcceptEnrollment"]
    UC --> Policy["Business policy<br/>check owner, status, capacity"]
    UC --> Tx["AcceptanceUnitOfWork<br/>core-owned port"]
    subgraph Commit["Single transaction in source store"]
      Course["CourseOffering<br/>acceptedCount + 1"]
      Enrollment["Enrollment<br/>pending → accepted"]
      Outbox["Outbox<br/>EnrollmentAccepted event"]
    end
    Tx --> Course
    Tx --> Enrollment
    Tx --> Outbox
    Outbox -. "publish after commit" .-> Worker["Outbox worker"]
    Worker --> Mail["Email provider"]
~~~

**Inside the transaction:** locking or conditional updates must prevent two requests from grabbing the last seat; count update, status change, and outbox insert commit together. **Outside the transaction:** the worker sends emails, retries as needed, and marks events processed. Never send emails inside a transaction holding database locks, because external I/O stalls prolong lock contention and still cannot guarantee atomicity with an external mail provider.

### 4.1. Do Aggregate Boundaries Always Match Transactions?

In Domain-Driven Design, an **aggregate** is often chosen as the boundary protecting strong-consistency invariants. This is a helpful guideline, though it depends on the domain:

- If `CourseOffering` owns seat counts/slots, acceptance can be expressed as a command on the seat-managing aggregate.
- If `Enrollment` and `CourseOffering` are separate aggregates, rule I2 still needs a clear strategy: a local transaction defined at the application boundary, or a reservation workflow when no shared transaction exists.
- Do not slice aggregates too small just to mirror table diagrams and then leave the use case calling two independent saves hoping both succeed.

Overly large aggregates increase lock contention. Under heavy concurrency on popular courses, you may need **atomic conditional updates**, booking queues, or reservation tokens. Final choices depend on invariant needs and expected concurrency load.

### 4.2. Do Not Substitute "Already Checked" for Concurrency Control

Consider this sequence when exactly **one seat remains**:

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant DB as Database
    participant B as Request B
    A->>DB: Read seats: 1 left
    B->>DB: Read seats: 1 left
    DB-->>A: 1 left
    DB-->>B: 1 left
    A->>DB: Write accepted for A
    B->>DB: Write accepted for B
    Note over DB: Without proper locks/CAS/constraints,<br/>two seats may be promised when only one existed
~~~

A plain `if (acceptedCount < capacity)` check in the use case **is insufficient** when reads and writes interleave. Business policy must pair with storage guarantees such as **row-level locks**, **optimistic concurrency via versions**, or **conditional UPDATE checking affected row counts**. These mechanisms belong in adapters/storage, while **the no-overselling guarantee** is a contract demanded by the business.

## 5. Analyzing Potential Failure Modes

For each business step, document **possible failure points**, observable remaining state, and safe recovery.

| Timing / Failure | Observable State | Safe Handling |
| --- | --- | --- |
| Missing ID, wrong owner, enrollment not pending | **No changes committed** | Return stable business error code; emit no events |
| Seats exhausted under concurrent requests | One request wins; others rejected | Lock/atomic update; return `NO_SEATS` without incrementing count |
| SQL error before commit | Transaction rolls back; no accepted state or outbox entry | Return technical error; retry only if safe |
| Crash/timeout during commit | Client **cannot tell** whether commit happened | Query by business ID / idempotency key; protected retries |
| Committed, server crashes before sending HTTP response | Seat reserved, client lacks confirmation | Re-sending command returns `accepted` without incrementing count again |
| Committed, worker stops running | Enrollment accepted; outbox unsent | Worker drains outbox upon recovery; monitor backlog |
| Email provider handles request, response lost | Unclear whether email went out | Retry with idempotency/dedup if supported; accept potential duplicate handling |
| Worker redelivers event or retries after timeout | Event processed multiple times | Consumer stores processed `eventId` or uses idempotent effects |
| Dashboard/read model lags | Source is accepted while screen shows pending | Document eventual consistency; show source-of-truth status for critical decisions |
| Two system parts deploy incompatible schemas/protocols | Deserialization/validation fails or misbehaves | Versioned contracts, schema validation, backward-compatible rollouts |

Separate two concepts clearly:

**Definite non-execution error:** a policy rejection before commit; no effect was accepted.

**Indeterminate outcome:** the caller sees a timeout or dropped connection after sending a request; the receiver **may have committed**. This state must never automatically be treated as "did not happen" and retried under a brand-new ID.

### 5.1. Three Outcome Scenarios

~~~text
Scenario 1 — Ineligible:
request → validate → SCORE_TOO_LOW / NO_SEATS → no commit

Scenario 2 — Clear success:
request → transaction COMMIT → accepted response

Scenario 3 — Indeterminate outcome on client:
request → transaction COMMIT ? → connection lost → client timeout
                                      |
                                 query status / idempotent retry
~~~

Specify **predictable business failures** separately from **transient infrastructure errors** and **indeterminate states**. HTTP codes like 409/422/503 are merely how adapters communicate with clients; the core should use errors or outcomes in application language.

## 6. Designing Use Cases per the Dependency Rule and Required Atomicity

A dangerous design has the use case independently calling `courses.save()`, then `enrollments.save()`, then `mailer.send()`, assuming all steps succeed together. To uphold I1/I2/I6, **policy-side ports must express the atomic scope the use case needs**.

### 6.1. Domain: Evaluating Rules on Pure Data

Illustrative file **src/core/accept-enrollment.ts**:

~~~ts
export type CourseOffering = Readonly<{
  id: string;
  capacity: number;
  acceptedCount: number;
}>;

export type Enrollment = Readonly<{
  id: string;
  courseId: string;
  learnerId: string;
  status: "pending" | "accepted" | "cancelled";
}>;

export class BusinessFailure extends Error {
  constructor(public readonly code: string) {
    super(code);
  }
}

export type Decision =
  | { kind: "already_accepted" }
  | {
      kind: "accept";
      course: CourseOffering;
      enrollment: Enrollment;
    };

// Domain policy knows nothing of HTTP, SQL, locks, or transactions.
export function decideAcceptance(
  course: CourseOffering,
  enrollment: Enrollment,
  actorLearnerId: string,
): Decision {
  if (enrollment.courseId !== course.id) {
    throw new BusinessFailure("COURSE_MISMATCH");
  }
  if (enrollment.learnerId !== actorLearnerId) {
    throw new BusinessFailure("NOT_OWNER");
  }
  if (!Number.isSafeInteger(course.capacity) || course.capacity < 0 ||
      !Number.isSafeInteger(course.acceptedCount) ||
      course.acceptedCount < 0 ||
      course.acceptedCount > course.capacity) {
    throw new BusinessFailure("INVALID_CAPACITY_STATE");
  }

  // Retry after commit is a business no-op.
  if (enrollment.status === "accepted") {
    return { kind: "already_accepted" };
  }
  if (enrollment.status !== "pending") {
    throw new BusinessFailure("INVALID_STATUS");
  }
  if (course.acceptedCount >= course.capacity) {
    throw new BusinessFailure("NO_SEATS");
  }

  return {
    kind: "accept",
    course: { ...course, acceptedCount: course.acceptedCount + 1 },
    enrollment: { ...enrollment, status: "accepted" },
  };
}
~~~

This pure function expresses **policy**; it does not solve concurrent requests by itself. Its result is safe only if `acceptedCount` is read and written under proper isolation. Unit-testing the pure function proves decision logic; transaction tests prove concurrency cannot break it.

### 6.2. Application: Port Expressing One Atomic Commit

Continuing in **src/core/accept-enrollment.ts**:

~~~ts
export type EnrollmentAccepted = Readonly<{
  eventId: string;
  enrollmentId: string;
  courseId: string;
  learnerId: string;
}>;

// Workspace interface inside an adapter transaction.
export interface AcceptanceTx {
  // Locks course (or equivalent guarantee) to serialize
  // seat-acceptance operations for the same course until commit.
  getCourseForUpdate(id: string): Promise<CourseOffering | null>;
  getEnrollment(id: string): Promise<Enrollment | null>;
  saveCourse(course: CourseOffering): Promise<void>;
  saveEnrollment(enrollment: Enrollment): Promise<void>;
  enqueue(event: EnrollmentAccepted): Promise<void>;
}

// Port owned by the application layer, implemented by infrastructure adapter.
export interface AcceptanceUnitOfWork {
  runInTransaction<T>(
    work: (tx: AcceptanceTx) => Promise<T>,
  ): Promise<T>;
}

export class AcceptEnrollment {
  constructor(private readonly unitOfWork: AcceptanceUnitOfWork) {}

  async execute(command: {
    courseId: string;
    enrollmentId: string;
    actorLearnerId: string;
  }): Promise<{ enrollmentId: string; status: "accepted" }> {
    return this.unitOfWork.runInTransaction(async tx => {
      const course = await tx.getCourseForUpdate(command.courseId);
      if (!course) {
        throw new BusinessFailure("COURSE_NOT_FOUND");
      }

      // Read enrollment after locking course:
      // acceptance commands for this course are serialized.
      const enrollment = await tx.getEnrollment(command.enrollmentId);
      if (!enrollment) {
        throw new BusinessFailure("ENROLLMENT_NOT_FOUND");
      }

      const decision = decideAcceptance(
        course,
        enrollment,
        command.actorLearnerId,
      );
      if (decision.kind === "already_accepted") {
        return { enrollmentId: enrollment.id, status: "accepted" as const };
      }

      await tx.saveCourse(decision.course);
      await tx.saveEnrollment(decision.enrollment);
      await tx.enqueue({
        eventId: "enrollment-accepted:" + enrollment.id + ":v1",
        enrollmentId: enrollment.id,
        courseId: course.id,
        learnerId: enrollment.learnerId,
      });

      return { enrollmentId: enrollment.id, status: "accepted" as const };
    });
  }
}
~~~

Three key takeaways:

1. **The use case holds business decisions**; the port provides only operations inside a transaction. The core imports neither `PrismaClient`, `DataSource`, nor any transaction framework.
2. **Locking semantics are part of the port contract:** `getCourseForUpdate` must prevent concurrent acceptances on the same course from reading and overwriting a stale `acceptedCount`. If the adapter fails to uphold this, the use case **is no longer safe** even if all unit tests pass.
3. **Outbox writes precede commit:** events persist in the same transaction as status and seat count. Workers publish only after commit. Never issue email calls inside the transaction callback.

This example assigns a stable `eventId` for the single `pending → accepted` transition of an enrollment. If the product allows cancelling and re-accepting, model a transition version or distinct event ID; never reuse an old `eventId` for a new business occurrence.

### 6.3. Database Adapter Must Deliver Promised Guarantees

One implementation of `AcceptanceUnitOfWork` on a relational database:

~~~sql
BEGIN;

-- Step 1: lock the course row, serializing all acceptances
-- sharing course_id for the duration of the transaction.
SELECT id, capacity, accepted_count
FROM course_offerings
WHERE id = :course_id
FOR UPDATE;

-- Step 2: once locked, read enrollment and apply
-- decideAcceptance(...) in the use case.
SELECT id, course_id, learner_id, status
FROM enrollments
WHERE id = :enrollment_id;

-- If decision is "accept", within the same transaction:
UPDATE course_offerings
SET accepted_count = :next_accepted_count
WHERE id = :course_id;

UPDATE enrollments
SET status = 'accepted'
WHERE id = :enrollment_id;

INSERT INTO outbox(event_id, event_type, payload)
VALUES (:event_id, 'EnrollmentAccepted', :event_payload);

COMMIT;
~~~

This is **pseudo-SQL showing operation ordering**, not an executable script. Branching logic, `NOT_FOUND`/`NO_SEATS` handling, rollbacks on error, and transaction wiring happen in the adapter + use case. Parameter syntax varies by driver.

Additional database safeguards commonly needed:

- **Unique constraint** on `(course_id, learner_id)` if I5 holds across the entire enrollment lifecycle; with terms or historical enrollments, select keys matching real requirements.
- **Unique constraint** on `outbox.event_id` to prevent duplicate event insertion.
- **Check constraints** for `capacity >= 0`, `accepted_count >= 0`, and `accepted_count <= capacity`, ensuring every write path respects them.
- **Conditional updates** checking affected row counts—e.g., `WHERE status = 'pending'`—or **optimistic versioning** to prevent overwrites if other jobs touch enrollments.
- **Consistent lock ordering** across use cases to lower deadlock risk; deadlocks can still happen and require safe transaction retry policies.

Locking the course row protects I1/I2 only if **every workflow changing seat counts and related statuses obeys the same mechanism**. For instance, seat cancellation must update count and enrollment in a compatible transaction. Any direct write bypassing the port can break the invariant.

## 7. Example Tests for Policy and Use Case

These tests illustrate verifying the core without starting a database, using **Vitest** over TypeScript files from Section 6.

~~~ts
import { describe, expect, it } from "vitest";
import {
  AcceptEnrollment,
  decideAcceptance,
  type AcceptanceTx,
  type AcceptanceUnitOfWork,
  type CourseOffering,
  type Enrollment,
  type EnrollmentAccepted,
} from "../src/core/accept-enrollment";

const course: CourseOffering = {
  id: "course-1",
  capacity: 2,
  acceptedCount: 1,
};
const enrollment: Enrollment = {
  id: "enr-7",
  courseId: "course-1",
  learnerId: "learner-7",
  status: "pending",
};

class FakeUnitOfWork implements AcceptanceUnitOfWork {
  events: EnrollmentAccepted[] = [];
  failOutbox = false;

  constructor(
    public course: CourseOffering,
    public enrollment: Enrollment,
  ) {}

  async runInTransaction<T>(
    work: (tx: AcceptanceTx) => Promise<T>,
  ): Promise<T> {
    // Copy provides simple commit/rollback simulation for unit tests.
    // Does not simulate real database locking or concurrency.
    let nextCourse = { ...this.course };
    let nextEnrollment = { ...this.enrollment };
    const nextEvents = [...this.events];

    const tx: AcceptanceTx = {
      getCourseForUpdate: async id =>
        nextCourse.id === id ? { ...nextCourse } : null,
      getEnrollment: async id =>
        nextEnrollment.id === id ? { ...nextEnrollment } : null,
      saveCourse: async value => { nextCourse = { ...value }; },
      saveEnrollment: async value => { nextEnrollment = { ...value }; },
      enqueue: async event => {
        if (this.failOutbox) throw new Error("OUTBOX_WRITE_FAILED");
        nextEvents.push({ ...event });
      },
    };

    const result = await work(tx);
    // Commit only after the entire callback succeeds.
    this.course = nextCourse;
    this.enrollment = nextEnrollment;
    this.events = nextEvents;
    return result;
  }
}

const command = {
  courseId: "course-1",
  enrollmentId: "enr-7",
  actorLearnerId: "learner-7",
};

describe("AcceptEnrollment", () => {
  it("accepts enrollment, reserves one seat, and records one event", async () => {
    const uow = new FakeUnitOfWork(course, enrollment);
    const useCase = new AcceptEnrollment(uow);

    await expect(useCase.execute(command)).resolves.toEqual({
      enrollmentId: "enr-7",
      status: "accepted",
    });
    expect(uow.course.acceptedCount).toBe(2);
    expect(uow.enrollment.status).toBe("accepted");
    expect(uow.events).toHaveLength(1);
    expect(uow.events[0].eventId)
      .toBe("enrollment-accepted:enr-7:v1");
  });

  it("repeated request does not increment seats or add events", async () => {
    const uow = new FakeUnitOfWork(course, enrollment);
    const useCase = new AcceptEnrollment(uow);

    await useCase.execute(command);
    await expect(useCase.execute(command)).resolves.toEqual({
      enrollmentId: "enr-7",
      status: "accepted",
    });
    expect(uow.course.acceptedCount).toBe(2);
    expect(uow.events).toHaveLength(1);
  });

  it("full capacity leaves data unchanged", async () => {
    const full = { ...course, acceptedCount: 2 };
    const uow = new FakeUnitOfWork(full, enrollment);

    await expect(new AcceptEnrollment(uow).execute(command))
      .rejects.toThrow("NO_SEATS");
    expect(uow.enrollment.status).toBe("pending");
    expect(uow.course.acceptedCount).toBe(2);
    expect(uow.events).toEqual([]);
  });

  it("outbox write failure rolls back both count and status", async () => {
    const uow = new FakeUnitOfWork(course, enrollment);
    uow.failOutbox = true;

    await expect(new AcceptEnrollment(uow).execute(command))
      .rejects.toThrow("OUTBOX_WRITE_FAILED");
    expect(uow.enrollment.status).toBe("pending");
    expect(uow.course.acceptedCount).toBe(1);
    expect(uow.events).toEqual([]);
  });
});

it("policy rejects non-owner of enrollment", () => {
  expect(() => decideAcceptance(course, enrollment, "someone-else"))
    .toThrow("NOT_OWNER");
});
~~~

This suite guards **accepted/no-op/no-seats/rollback logic**. However, `FakeUnitOfWork` **cannot test whether PostgreSQL row locks or isolation actually protect two parallel requests**. Confirming I1/I2 requires a **real concurrency integration test**:

1. Seed a course with `capacity = 1, acceptedCount = 0` and two distinct pending enrollments.
2. Dispatch two acceptance commands concurrently over **two separate database connections/transactions** for the same course.
3. Wait for both to finish; expect **exactly one to succeed**, while the other fails with no seats (or retries per specified contention handling).
4. Re-query the database: `acceptedCount = 1`, **exactly one** accepted enrollment, and **exactly one** outbox event.
5. Repeat for transaction rollbacks, unique constraints, retries after lost responses, and seat cancellation if supported.

These tests require real infrastructure; never use unit tests or fakes to claim concurrency safety is proven.

## 8. Outbox, Retries, and Duplicate Event Handling

If a use case **commits first and sends email directly afterward**, a crash between the two drops the notification. If it **sends email before commit**, the transaction may roll back after the learner already received an email. A **transactional outbox** solves **recording event-publish intent in the same database commit as the business change** when sharing one database transaction:

~~~mermaid
sequenceDiagram
    participant API as AcceptEnrollment
    participant DB as DB + Outbox
    participant Worker as Outbox relay
    participant Provider as Email provider
    API->>DB: BEGIN, lock course, update count/status
    API->>DB: INSERT outbox(eventId)
    API->>DB: COMMIT
    DB-->>API: accepted
    Worker->>DB: Read unpublished events
    Worker->>Provider: Send notification with eventId
    Provider-->>Worker: Ack / timeout
    Worker->>DB: Mark processed on ack
    Note over Worker,DB: If crash occurs before marking,<br/>event may be resent
~~~

An outbox ensures **the event persists durably alongside the source change** when the transaction commits. It **does not guarantee exactly-once delivery to the target system**. Workers typically operate with **at-least-once** semantics: read unfinished events, deliver, then record completion; crashing between delivery and recording triggers redelivery.

When handling events:

- Use a **stable `eventId`** and build idempotent consumers (e.g., a unique constraint on `processed_event_id` in the same transaction updating target data).
- For email providers, check whether the vendor supports idempotency keys or deduplication. If not, never claim emails can only ever be sent once in every scenario.
- Track attempt counts, next retry timestamps, outcomes, and actionable errors; apply **backoff** and retry limits to avoid overwhelming downstream systems.
- After an appropriate failure threshold, move tasks to a controlled inspection/retry state; never silently discard events.
- Distinguish **written to outbox**, **published**, **processed by consumer**, and **email sent/received**: these are distinct facts.

**Illustrative non-functional requirement to align on:** "95% of emails are sent within 2 minutes of enrollment acceptance, and failed emails appear on the operations dashboard." This is an **illustrative example**, not a default SLA. Product owners and operations must choose targets, retry caps, event retention, and exception procedures.

## 9. When Consistency Boundaries Cross Into Another Service

Suppose seat counts are managed by a **Course Inventory Service**, while the Enrollment Service has its own database. You cannot assume a standard SQL transaction can atomically update two separate databases and emit a message. You must **adapt the business model**, not merely swap `AcceptanceUnitOfWork` for an HTTP client.

One approach is a **reservation workflow**:

~~~mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Reserving: Send seat reservation request
    Reserving --> Accepted: Inventory confirms reservation
    Reserving --> Rejected: No seats available
    Reserving --> Reviewing: Timeout / uncertain outcome
    Reviewing --> Accepted: Reconciliation finds reservation held
    Reviewing --> Rejected: Expired / reservation cancelled
    Accepted --> [*]
    Rejected --> [*]
~~~

Illustrative steps:

1. Enrollment Service creates a **pending/reserving** state and sends a hold request with a unique `reservationId`.
2. Inventory Service **exclusively owns seat counts**, atomically holds a seat inside its own database, and handles duplicate requests sharing `reservationId`.
3. Enrollment Service receives the outcome and transitions to **accepted** or **rejected**; on missing response, it enters **reviewing/verifying**, reconciles, or retries safely.
4. Reservations have **expiration and release rules**, preventing indefinite seat holds when workflows stall.
5. If downstream steps fail, design suitable **compensation** actions: release the reservation, cancel the enrollment, or let a recovery worker finish, depending on learner commitments.

Under this design, invariant I1 ("never exceed capacity") must be **strongly enforced by the Inventory Service at the seat-owning source**. Enrollment status may converge slightly later; the UI must show **pending/reserving** rather than claiming `accepted` before the hold is confirmed.

| Option | When Appropriate | Trade-Offs |
| --- | --- | --- |
| **Single database transaction** | Co-owned data needing atomic updates under suitable load | Locks, contention, write scaling, dependency on transactional store |
| **Atomic conditional update / optimistic version** | High-contention updates without holding long locks | Must check affected rows, retry conflicts, prove no lost updates |
| **Reservation + saga / process manager** | Multiple systems owning separate stores with no shared transaction | Intermediate states, eventual consistency, timeouts, compensation, observability |
| **Eventual read model** | Dashboards, search, and aggregates tolerating delay | Needs latency SLAs, rebuild/reconciliation jobs, matching UI |

**Sagas do not provide cross-service atomicity.** They coordinate a sequence of local transactions and compensating actions. Compensation cannot guarantee erasing every prior effect: already-sent emails, settled charges, or external notifications may not be "undoable."

## 10. Failure Analysis Using State Tables and Acceptance Criteria

When collaborating with business analysts, product owners, and operations, build a compact table for **each critical operation**:

| Question | Sample Answer for Accepting Enrollment |
| --- | --- |
| Valid input state? | Enrollment `pending`, `CourseOffering` exists, learner authorized |
| Immediate commitment on success? | Enrollment `accepted` and one seat held, within `capacity` |
| Which changes must be atomic? | `acceptedCount`, enrollment status, outbox event |
| Which work can finish later? | Email, read models, analytics |
| How are duplicate requests handled? | Already-`accepted` enrollment returns `accepted`; count unchanged |
| What if response is lost after commit? | Client queries by `enrollmentId` or retries idempotent command |
| What if full or unauthorized? | Return business error, mutate nothing, emit no events |
| What if outbox develops a backlog? | Source data remains accurate; worker retries; alert above threshold |
| What if two requests race for the last seat? | Only one succeeds; verified by concurrency integration test |
| Who handles stuck workflows? | Defined operational owner, alert thresholds, reconciliation tools |

### 10.1. Acceptance Criteria Written as Observable Outcomes

Example criteria suitable for automated tests and monitoring:

- **AC1:** With one open seat and two learners requesting concurrently, once settled, **only one** enrollment is accepted and count does not exceed capacity.
- **AC2:** When a request is retried after a dropped response, the seat is reserved once; the retry confirms `accepted` without emitting extra events.
- **AC3:** If writing to the outbox fails, neither `accepted` status nor incremented `acceptedCount` **commits**.
- **AC4:** If the email provider is temporarily down, the accepted enrollment persists; the outbox keeps the task for retries or operational alerting per policy.
- **AC5:** If the actor does not own the enrollment, the use case mutates no state even when invoked from CLI or a message consumer instead of HTTP.
- **AC6:** When a new business state is introduced, APIs/clients show only verified outcomes—never silently turning "indeterminate" into "definite failure."

These criteria can be verified across **multiple layers**: policy unit tests, transaction/concurrency integration tests, message contract tests, retry tests, and end-to-end learner journeys. Never force a single test layer to bear the entire guarantee.

### 10.2. Observability and Post-Deployment Reconciliation

For high-risk flows, ensure you can answer "what happened?" using stable identifiers:

- **Correlation/request ID** to trace requests from HTTP through use cases and workers.
- **Enrollment ID / reservation ID / event ID** to reconcile outcomes and deduplicate processing.
- **Metrics** for remaining seats, rejected commands, transaction conflicts, outbox backlog, retries, and age of unprocessed events.
- **Structured logs** recording error type, action, timestamp, and state—avoiding auth tokens or unnecessary personal data.
- **Reconciliation jobs** verifying invariants, such as comparing `acceptedCount` with accepted enrollments where data sources allow, and spotting unpublished/unprocessed events.

When count discrepancies surface, never run an ad-hoc fix script without root-cause analysis; identify the **authoritative data source**, update impact, and how invariants stay intact during repair.

## 11. Design Pitfalls to Avoid

### 11.1. Putting Consistency Decisions in Controllers or ORM Hooks

A controller checking `acceptedCount < capacity` followed by two `save` API calls may pass sequential tests yet fail under concurrent load. Entities/use cases must state **rules**, ports must express **required data guarantees**, and adapters must enforce them safely on concrete storage.

### 11.2. Assuming Each `repository.save` as an Independent Transaction Is Enough

Two separate saves can increment `acceptedCount` without marking the enrollment `accepted`, or vice versa. If I2 demands atomicity, define an explicit transaction boundary and test rollbacks.

### 11.3. Sending Emails Inside Database Transactions

Holding locks while waiting on external systems inflates latency and contention. Successful delivery also cannot roll back if the DB transaction fails. Use an outbox when durable event intent must commit with business state.

### 11.4. Retrying Blindly on Timeouts

A timeout after commit does not prove the action did not run. Every command needs a stable **business operation ID / idempotency key**, deduplication rules, and a way to query final status.

### 11.5. Assuming "Exactly-Once Delivery" from a Message Broker Alone

Brokers, workers, and downstream services can retry, redeliver, or drop acknowledgments. Build **idempotent handlers, deduplication, and failure-window tests**. Where an external API lacks deduplication, document that limitation explicitly.

### 11.6. Splitting Services Along Technical Layers Without Considering Data Ownership

For instance, putting `CourseOffering` counts in one service and `Enrollment` in another when both always require atomic updates forces complex reservation/saga machinery. Clarify bounded contexts and invariant enforcement points before choosing deployment boundaries.

### 11.7. Using Eventual Consistency Where Errors Are Unacceptable

A few seconds of dashboard lag may be fine; **overselling** the last seat is not. Classify each piece of data by business impact rather than applying one consistency model everywhere.

## 12. Practical Checklist When Analyzing a Use Case

1. **Identify states and actions:** which entities participate, which states are valid, who may invoke, and when is success declared?
2. **Write invariants as testable statements:** what must hold after commit, even with two concurrent commands?
3. **Trace each command's path and commit point:** what sits inside the transaction, what calls external systems, and where can crashes happen?
4. **Choose data ownership:** where are invariants enforced, can they share one transaction, or is a reservation workflow required?
5. **Design intermediate states:** what do `pending`, `reserving`, `accepted`, `rejected`, or `needs_reconciliation` mean to users?
6. **Define idempotency and retries:** what is the stable key, how do duplicate requests/events behave, and how are post-commit timeouts handled?
7. **Define compensation and operations:** if partial commits occur, what runs next, who owns it, and when do alerts fire?
8. **Write risk-based acceptance criteria and tests:** policy unit tests, concurrency/rollback integration tests, contract tests, and distributed failure tests.

### Practice Questions

1. A course has one seat left; two HTTP requests both observe `29/30` and call `save()`. Why don't single-request unit tests prove I1?
2. An enrollment is `accepted`, but the email provider is down. Should the `accepted` state roll back? What decides the answer?
3. The client sends a command, the server commits successfully, but the response is lost. Which identifiers should the client use to verify or retry?
4. If Course Inventory and Enrollment are separate services with separate databases, who must enforce "never oversell," and what status should the UI display before reservation confirmation?
5. Why does a transactional outbox not mean an email will be sent strictly once?

**Analysis hints:** (1) real concurrency requires testing transaction isolation/atomic updates; (2) per business commitment, email is normally a post-commit retried side effect; (3) stable enrollment ID and/or operation ID; (4) the capacity-owning source enforces I1 while enrollment shows `pending`/`reserving`; (5) crashing between sending and recording delivery can cause resends.

## 13. Conclusion

Defining **consistency boundaries** starts with business questions: what must always hold true, which changes must commit together, who owns each piece of data, and what can fail at every step. Clean Architecture turns those requirements into **entity/use-case policies** and **inner-owned port contracts**, allowing database adapters, transaction managers, and workers to enforce them without coupling the core to frameworks.

A changeable system needs more than inward-pointing dependencies: it must be **concurrency-safe, handle indeterminate outcomes gracefully, and recover from partial failures**. Clearly analyzing invariants, transactions, eventual consistency, idempotency, outboxes, sagas, and acceptance criteria grounds the design of entities, boundaries, adapters, and the composition root—while pointing directly to the integration tests required against real infrastructure.
