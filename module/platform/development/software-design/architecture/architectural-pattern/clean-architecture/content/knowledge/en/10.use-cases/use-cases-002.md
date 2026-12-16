# Designing Input, Output, Preconditions, Postconditions, and Alternative Flows

## Learning Objectives

After completing this lesson, learners will be able to:

1. Define a **use case** by its business goal, triggering actor, scope, and observable outcome rather than by API name or CRUD operations.
2. Design **input boundaries** and **output boundaries** independent of HTTP, databases, and frameworks; distinguish required data, trusted context, and data that must not be passed in.
3. Write precise, testable **preconditions**, **invariants**, **success postconditions**, and **failure postconditions**.
4. Model main flows and **alternative/exception flows**: invalid data, insufficient authorization, unmet business conditions, update contention, and infrastructure failures.
5. Implement, test, and evolve a use case following the **Dependency Rule**, where adapters and the composition root depend on inner contracts.

## 1. A Use Case Is a Contract for a Goal, Not an Endpoint

In Clean Architecture, a **use case** describes how the application coordinates domain rules and external capabilities to achieve a specific goal. It answers: *Who wants to achieve what outcome? What does the system verify? If it succeeds or fails, what must hold true?*

For example, "a learner registers for a seat in a workshop session" is a business goal. The following mechanisms do **not define** the essence of the use case:

- A **Register** button in a web UI or mobile app.
- An HTTP POST to a particular path.
- A GraphQL handler or a staff CLI command.
- An INSERT statement into a `registrations` table in PostgreSQL.
- A Spring, Express, or NestJS controller.

Those mechanisms belong to **adapters**. When the same use case is invoked across multiple channels, policies governing registration windows, capacity, and duplicate prevention must still be enforced uniformly.

A high-quality use case needs a **contract that can be understood and verified independently of infrastructure**: input, output, preconditions, main behavior, alternative branches, postconditions, and consistency responsibilities.

## 2. Running Scenario: Registering a Seat in a Training Session

Suppose a training platform offers live sessions with limited seats. We use the following **illustrative rules** for this example, not as the default policy of every platform:

1. The requester must be an **authenticated** student; they can only register themselves via the self-service channel.
2. The session must exist and have status **OPEN**; cancelled sessions cannot accept registrations.
3. The registration window is the half-open interval **[opensAt, closesAt)**: the start instant is included, the closing instant is excluded.
4. The number of **CONFIRMED** registrations must not exceed session capacity.
5. Each student may have at most **one** CONFIRMED registration for the same session.
6. A successful registration creates a registration ID, reserves the seat, and returns status CONFIRMED.
7. A rejection due to business conditions **must not** create a registration or consume a seat.

Out of scope for this example: waitlists, payments, seat transfers, cancellations, registering on someone else's behalf, and sending notifications. Those capabilities can be added as separate requirements once confirmed by the business.

### A Brief Specification Before Writing Code

| Component | Description |
| --- | --- |
| **Use case name** | RegisterForSession |
| **Primary actor** | Authenticated student |
| **Goal** | Obtain one CONFIRMED seat in a session that is still accepting registrations |
| **Trigger** | Student submits intent to register from an allowed channel |
| **Main input** | Session ID and authenticated student identifier |
| **Success output** | Registration ID, session ID, status CONFIRMED |
| **Failure output** | Stable reason code, without technical details |
| **Coordinated data** | Session info, existing registration, atomic seat persistence |
| **Business time** | Clock supplied via port, using one observation instant per execution |
| **Consistency guarantee** | No duplicate seats; never exceed capacity under concurrent requests |

The use case does **not** need to know what color button the user clicked, what JSON body structure was sent, or whether data is stored via JDBC or an ORM.

## 3. Designing Input: Supplying the Right Information to Fulfill the Goal

An **input boundary** is an input contract owned by the inside. It expresses the data the use case genuinely needs, rather than copying a framework's request object verbatim.

Example input model:

~~~typescript
// application/RegisterForSession.ts
export type RegisterInput = Readonly<{
  sessionId: string;
  studentId: string;
}>;
~~~

This is a minimal example. A larger domain system might use `SessionId` and `StudentId` value objects created and validated before invoking the use case.

### What Should and Should Not Be in the Input

| Field / Data | Include in Use Case Input? | Reason |
| --- | --- | --- |
| sessionId | Yes | Identifies the session to register for |
| Authenticated studentId | Yes | Identifies the subject governed by registration policy |
| HTTP request, response, or route | No | Belongs to transport protocol and inbound adapter |
| Cookie, raw JWT, framework SecurityContext | No | Belongs to the boundary authentication mechanism |
| confirmedCount sent by browser | No | Data may be stale or tampered with; must read from trusted source |
| remainingSeats displayed by UI | No | Informational only; cannot authorize a registration |
| SQL query, database connection, ORM entity | No | Belongs to outbound adapter |
| `now` read directly via `Date.now` inside use case | Avoid | Makes tests non-deterministic; use a Clock port or trusted time context |
| idempotency key | When safe retries are required | Expresses intent to retry an operation; requires defined scope and storage |

**Identity must never be taken from a self-declared client field.** The HTTP adapter verifies the token/session and converts trusted identity into `studentId`. If the use case is also invoked from an admin CLI or a message consumer, each adapter must guarantee a trusted identity source according to its corresponding policy.

### Distinguishing Syntax Validation from Business Policy

- **At the inbound adapter:** does the body/route match the schema, is `sessionId` a non-empty string, is the client authenticated, and are size and format valid?
- **At the application layer:** is the student registering for an allowed subject, does the session exist, and have they registered before?
- **At the domain layer:** is the session OPEN, has registration started and not yet closed, and is capacity available?
- **At the persistence adapter:** do the data version and uniqueness constraints still hold at write time?

Layers may apply defensive checks to reject invalid data; what to avoid is placing the **single source of business rules** in controllers or SQL, which lets other channels bypass policy.

## 4. Designing Output: Success and Rejection Must Have Clear Meaning

The use case **output boundary** states the application outcome to publish, not a `ResponseEntity`, HTTP code, or arbitrary JSON.

A test-friendly design clearly separates success from rejection:

~~~typescript
// application/RegisterResult.ts
export type RegisterErrorCode =
  | "SESSION_NOT_FOUND"
  | "ALREADY_REGISTERED"
  | "SESSION_CANCELLED"
  | "REGISTRATION_NOT_STARTED"
  | "REGISTRATION_CLOSED"
  | "SESSION_FULL"
  | "CONCURRENT_CHANGE";

export type RegisterResult =
  | Readonly<{
      ok: true;
      enrollment: {
        registrationId: string;
        sessionId: string;
        status: "CONFIRMED";
      };
    }>
  | Readonly<{ ok: false; code: RegisterErrorCode }>;
~~~

Intentional decisions:

- **Return the registration ID** only after persistence commits, avoiding issuing a fake ID that misleads the client into thinking a seat was secured.
- **Business-meaningful error codes** let HTTP, CLI, and consumers express outcomes appropriately per channel.
- **Do not expose remaining seats or version** if the use case has no need to return them. In particular, avoid turning internal data into an accidental API contract.
- **Do not return database exceptions** or PostgreSQL/MySQL error codes as part of the contract.
- **Do not use a bare true/false** when callers truly need to distinguish full capacity, duplicate registration, closed window, and update contention.

Not every system must use a union type. You can use result objects, output ports/presenters, or application exceptions with stable codes. What matters is **separating expected business outcomes from unexpected technical errors**, and placing translation responsibilities at the boundary.

### Core Contract Output Differs from HTTP Response

For example, an HTTP adapter might map results as:

| Application Result | Suggested HTTP | Meaning to Client |
| --- | --- | --- |
| Success | 201 Created | A CONFIRMED registration was created |
| SESSION_NOT_FOUND | 404 Not Found | Session not found |
| ALREADY_REGISTERED | 409 Conflict | Student already has a registration |
| SESSION_FULL | 409 Conflict | No seats remaining |
| REGISTRATION_NOT_STARTED | 422 Unprocessable Content | Request is well-formed, but window has not opened |
| REGISTRATION_CLOSED / SESSION_CANCELLED | 409 Conflict | Session is no longer accepting registrations |
| CONCURRENT_CHANGE | 409 Conflict | State changed during processing; refresh may be needed |
| Infrastructure unavailable | Appropriate 5xx | Success unconfirmed; consider retry policy |

The table above is **one representation option**, not a mandatory standard for every API. Keep HTTP codes and error formatting in the adapter so protocols can change without modifying business rules.

## 5. Preconditions, Guards, and Invariants: Do Not Confuse Them

**Preconditions** describe what must be true before an action is allowed to start or complete. For user-facing use cases, many preconditions act as **business guards**: when they are not satisfied, the system must return a controlled rejection rather than crashing.

They can be categorized as:

1. **Trust-boundary conditions:** actor is authenticated; input is structurally valid. If unauthenticated, the inbound adapter does not invoke the self-service use case.
2. **Business preconditions:** session is OPEN, within registration window, seats available, student not yet registered.
3. **Domain invariants:** confirmed count is between 0 and capacity; each `(session, student)` pair has at most one CONFIRMED registration.
4. **Commit-time write conditions:** version and uniqueness constraints have not been invalidated by another operation; the save operation is genuinely atomic.

**Why separate items 2 and 4?** A "seats available" check at read time does not guarantee seats remain at write time. Two requests can simultaneously observe one remaining seat. The use case needs domain policy *and* the adapter needs atomic writes or appropriate concurrency control.

### Verifiable Preconditions Table

| Code | Condition | Who Supplies Trusted Data? | If Violated |
| --- | --- | --- | --- |
| P-01 | Requester is authenticated | Inbound adapter and auth mechanism | Reject before calling use case |
| P-02 | sessionId is structurally valid | DTO parser / input validation | Input error |
| P-03 | Session exists | Session repository port | SESSION_NOT_FOUND |
| P-04 | Student has no CONFIRMED registration | Enrollment repository port | ALREADY_REGISTERED |
| P-05 | Session is OPEN | Session domain policy | SESSION_CANCELLED |
| P-06 | opensAt ≤ current business time < closesAt | Session domain policy + Clock | Not started / closed |
| P-07 | confirmedCount < capacity | Session domain policy | SESSION_FULL |
| P-08 | Can write uniquely without exceeding capacity | Persistence adapter/transaction | CONCURRENT_CHANGE or exact reason after re-read |

When multiple conditions fail simultaneously, **specify priority order clearly**. For example, a previously registered student might still receive `ALREADY_REGISTERED` even if the session has closed. This ordering is an application contract choice that must be consistent across channels and align with security requirements.

### Timestamps: A Small Detail That Easily Breaks Rules

In the example, timestamps are compared as **instants** (UTC milliseconds) over `[opensAt, closesAt)`. At `opensAt`, registration is allowed; at `closesAt`, registration is closed. If the business says "until the end of June 30 Vietnam time," the adapter or time-policy logic must convert that local date cleanly into an end instant. Never arbitrarily add 24 hours if the domain spans daylight saving time or changing timezones.

A use case should obtain one consistent timestamp via the Clock port during execution. Also finalize whether the **decision instant** is request receipt time or commit time; if conditions must hold at commit, the adapter must re-verify them within the appropriate transaction.

## 6. Postconditions: Defining Exactly What the System Commits To

Postconditions are not just "API returns 201" or "method returns successfully." They describe **the system state that must hold after the use case finishes**.

### Postconditions on Success

When `RegisterForSession` returns a success result:

1. **Exactly one** new CONFIRMED registration exists for the student in the session.
2. The returned registration ID references the **committed** record.
3. The session's `confirmedCount` increases by exactly one compared to before the successful operation, **without exceeding capacity**.
4. The uniqueness constraint on `(sessionId, studentId)` remains satisfied.
5. Creating the registration and incrementing the seat count are committed as **one atomic unit** in the storage design.

**Note:** if cancellation is added later, total used seats may decrease via another use case. Saying "increases by exactly one" describes the effect of this registration transaction itself, not that the count stays frozen forever after subsequent activities.

### Postconditions on Expected Rejection

If rejected because the session is cancelled, outside the registration window, full, or already registered:

- No new CONFIRMED registration is created.
- `confirmedCount` is not incremented due to the rejected attempt.
- No "registration successful" notification is emitted.
- The contract's reason code is returned, never a fake success.

For infrastructure errors or timeouts, distinguish **"unknown whether the transaction committed"** from **"definitely not committed."** A timeout after the database already committed is a real scenario; the API must not claim data is unchanged without a verification mechanism. Idempotency keys and status queries help callers resolve that uncertainty.

### A Brief Postcondition Summary

| Use Case Outcome | New Registration | Used Seat Count | Output |
| --- | --- | --- | --- |
| Success | One CONFIRMED record | Increased by one, ≤ capacity | Registration ID + CONFIRMED |
| Business rejection | None created | Unchanged by this request | Reason code |
| Version conflict (rolled back) | None created by this request | Unchanged by this request | CONCURRENT_CHANGE |
| Timeout with unknown commit | Inconclusive | Inconclusive | Uncertain state; reconcile or retry safely |

## 7. Designing the Main Flow and Alternative Flows

The **main flow (happy path)** is the shortest path to the goal when all conditions hold:

1. Adapter authenticates the actor, reads `sessionId`, and constructs the input.
2. Use case loads the session by `sessionId`.
3. Use case checks that the student has no CONFIRMED registration for that session.
4. Domain checks status, time window, and capacity.
5. Use case asks the output port to **persist the registration conditionally**.
6. Persistence adapter verifies conditions within the atomic write unit, stores the registration, and updates seat count.
7. Upon commit success, use case returns a successful `RegisterResult`; adapter renders it per protocol.

**Alternative flows** are other valid paths when business conditions vary. **Exception flows** typically involve input, system, or infrastructure failures requiring dedicated handling. Terminology may vary across analysis methods, but you must clearly state the **branching point, handling action, and ending state**.

| Flow Code | Detection Point | Condition | Handling | Ending State |
| --- | --- | --- | --- | --- |
| A-01 | Before use case | Unauthenticated | Adapter blocks | No write; 401 response |
| A-02 | Reading input | Empty or malformed sessionId | Adapter returns input error | No write |
| A-03 | Step 2 | Session missing | Return SESSION_NOT_FOUND | No write |
| A-04 | Step 3 | Student already registered | Return ALREADY_REGISTERED | No write |
| A-05 | Step 4 | Session cancelled | Return SESSION_CANCELLED | No write |
| A-06 | Step 4 | Before opening time | Return REGISTRATION_NOT_STARTED | No write |
| A-07 | Step 4 | At or after closing time | Return REGISTRATION_CLOSED | No write |
| A-08 | Step 4 | Capacity reached | Return SESSION_FULL | No write |
| A-09 | Step 6 | Another request took seat/changed state first | Port returns stale/conflict after rollback | CONCURRENT_CHANGE; nothing written by this request |
| A-10 | Step 6 | Concurrent duplicate registration | Unique constraint blocks | ALREADY_REGISTERED; no extra record |
| E-01 | Any I/O | Database unavailable | Record technical error, handle per retry policy | Do not claim success |
| E-02 | After write | Lost response/timeout | Verify via idempotency/status if needed | Do not assert uncommitted |

### Control Flow Diagram

~~~mermaid
flowchart TD
    A["Receive registration intent"] --> B{"Authenticated and valid input?"}
    B -- "No" --> X["Adapter rejects"]
    B -- "Yes" --> C["Load session"]
    C --> D{"Exists?"}
    D -- "No" --> E["SESSION_NOT_FOUND"]
    D -- "Yes" --> F{"Already registered?"}
    F -- "Yes" --> G["ALREADY_REGISTERED"]
    F -- "No" --> H{"Domain allows at this time?"}
    H -- "No" --> I["Policy rejection code"]
    H -- "Yes" --> J["Conditional write via port"]
    J --> K{"Commit succeeded?"}
    K -- "Duplicate" --> G
    K -- "Stale" --> L["CONCURRENT_CHANGE"]
    K -- "Yes" --> M["CONFIRMED + registration ID"]
~~~

The diagram illustrates logical processing and does not assert that all read/write steps together are atomic. Atomicity boundaries must be defined in the write operation's contract and implemented by the adapter.

## 8. Illustrative Code: Domain, Use Case, and Ports

The examples below use **TypeScript** and assume appropriate module/type-checking project configuration. Each block indicates its logical file. Domain and application code only use their own types and standard language types.

### 8.1. Domain Expresses Session Conditions

~~~typescript
// domain/TrainingSession.ts
export type SessionRejection =
  | "SESSION_CANCELLED"
  | "REGISTRATION_NOT_STARTED"
  | "REGISTRATION_CLOSED"
  | "SESSION_FULL";

export class TrainingSession {
  constructor(
    public readonly id: string,
    private readonly state: "OPEN" | "CANCELLED",
    private readonly opensAtMs: number,
    private readonly closesAtMs: number,
    private readonly capacity: number,
    private readonly confirmedCount: number,
    public readonly version: number
  ) {
    if (
      !Number.isSafeInteger(capacity) || capacity <= 0 ||
      !Number.isSafeInteger(confirmedCount) ||
      confirmedCount < 0 || confirmedCount > capacity ||
      !Number.isSafeInteger(version) || version < 0 ||
      !Number.isFinite(opensAtMs) ||
      !Number.isFinite(closesAtMs) || opensAtMs >= closesAtMs
    ) {
      throw new Error("INVALID_SESSION_STATE");
    }
  }

  rejectionAt(nowMs: number): SessionRejection | null {
    if (this.state !== "OPEN") return "SESSION_CANCELLED";
    if (nowMs < this.opensAtMs) return "REGISTRATION_NOT_STARTED";
    if (nowMs >= this.closesAtMs) return "REGISTRATION_CLOSED";
    if (this.confirmedCount >= this.capacity) return "SESSION_FULL";
    return null;
  }
}
~~~

This is a compact domain entity with **identity, version, and behavior to evaluate seat availability**. It knows nothing of SQL, HTTP, or ORMs. The version supports concurrency control in application/persistence; it is not a mandatory detail of every entity.

The example checks seats and time **before requesting commit**, though an in-memory object alone cannot prevent another request from taking the seat afterward. System-wide guarantees also depend on the conditional write contract.

In production code, reconstituting a `TrainingSession` from corrupted data should raise appropriate errors and monitoring alerts in the adapter rather than silently clamping `confirmedCount` or turning schema errors into "session full."

### 8.2. Ports for External Capabilities

~~~typescript
// application/ports.ts
import type { TrainingSession } from "../domain/TrainingSession";

export interface BusinessClock {
  nowMs(): number;
}

export type CommitResult =
  | Readonly<{ kind: "COMMITTED"; registrationId: string }>
  | Readonly<{ kind: "DUPLICATE" }>
  | Readonly<{ kind: "STALE_SESSION" }>;

export interface RegistrationStore {
  findSession(sessionId: string): Promise<TrainingSession | null>;
  alreadyRegistered(
    sessionId: string, studentId: string
  ): Promise<boolean>;
  commitRegistration(input: {
    sessionId: string;
    studentId: string;
    expectedVersion: number;
  }): Promise<CommitResult>;
}
~~~

The **guarantees of `commitRegistration`** are an essential part of the port contract, even though TypeScript types alone cannot express them completely:

- Must insert **one CONFIRMED registration** and increment the session's `confirmedCount`/version **in the same atomic transaction**.
- Write only if the version still matches, the session still has capacity, and state conditions remain consistent; any concurrent writer modifying session state must update version or use equivalent locking.
- Must reject duplicate registrations for the same `sessionId` and `studentId` (e.g., with a unique constraint aligned with the "active registration" rule).
- If any condition fails, roll back all related operations; never return `COMMITTED`.
- If open/close time checks are required at **commit time**, the contract and implementation must add time verification inside the same atomic boundary.

This separates **use case meaning and consistency requirements** from the adapter's **transaction/SQL mechanics**. Putting port types inside the core does not automatically make every implementation correct: integration tests are needed to verify port promises.

### 8.3. Use Case Orchestrating and Returning Structured Outcomes

~~~typescript
// application/RegisterForSession.ts
import type { SessionRejection } from "../domain/TrainingSession";
import type { BusinessClock, RegistrationStore } from "./ports";

export type RegisterInput = Readonly<{
  sessionId: string;
  studentId: string;
}>;

export type RegisterErrorCode =
  | "SESSION_NOT_FOUND"
  | "ALREADY_REGISTERED"
  | SessionRejection
  | "CONCURRENT_CHANGE";

export type RegisterResult =
  | Readonly<{
      ok: true;
      enrollment: {
        registrationId: string;
        sessionId: string;
        status: "CONFIRMED";
      };
    }>
  | Readonly<{ ok: false; code: RegisterErrorCode }>;

const rejected = (code: RegisterErrorCode): RegisterResult => ({
  ok: false, code
});

export class RegisterForSession {
  constructor(
    private readonly store: RegistrationStore,
    private readonly clock: BusinessClock
  ) {}

  async execute(input: RegisterInput): Promise<RegisterResult> {
    const session = await this.store.findSession(input.sessionId);
    if (!session) return rejected("SESSION_NOT_FOUND");

    if (await this.store.alreadyRegistered(
      input.sessionId, input.studentId
    )) {
      return rejected("ALREADY_REGISTERED");
    }

    const violation = session.rejectionAt(this.clock.nowMs());
    if (violation) return rejected(violation);

    const saved = await this.store.commitRegistration({
      sessionId: input.sessionId,
      studentId: input.studentId,
      expectedVersion: session.version
    });

    if (saved.kind === "DUPLICATE") {
      return rejected("ALREADY_REGISTERED");
    }
    if (saved.kind === "STALE_SESSION") {
      return rejected("CONCURRENT_CHANGE");
    }
    return {
      ok: true,
      enrollment: {
        registrationId: saved.registrationId,
        sessionId: input.sessionId,
        status: "CONFIRMED"
      }
    };
  }
}
~~~

Responsibility breakdown:

- **Input/Output are application types**, containing no `ResponseEntity`, `Request`, or table structures.
- **Reads data** to decide per domain rules; the domain session determines status, time window, and capacity.
- **Port is responsible for preserving postconditions at commit**, avoiding read-to-write races.
- **Expected error codes** follow explicit branches; unexpected database connection failures are never disguised as `SESSION_NOT_FOUND` or `SESSION_FULL`.
- **The use case does not call `Date.now()`, `INSERT`, or send HTTP responses**; everything is replaceable with fakes in tests.

The use case should not instantiate an adapter directly with `new SqlRegistrationStore(...)`. The composition root creates the real `RegistrationStore`, `BusinessClock`, and `RegisterForSession`, and passes them to controllers or handlers.

## 9. Inbound Adapter: Translating Protocol to Business Intent

An HTTP adapter receives the request, checks authentication, converts trusted details into `RegisterInput`, and maps the outcome to HTTP codes.

~~~typescript
// adapters/http/registerHandler.ts (illustrative)
import type {
  RegisterErrorCode
} from "../../application/RegisterForSession";
import { RegisterForSession } from "../../application/RegisterForSession";

type HttpRequest = Readonly<{
  params: { sessionId: string };
  auth?: { studentId: string };
}>;

type HttpResponse = Readonly<{ status: number; body: unknown }>;

const statuses: Record<RegisterErrorCode, number> = {
  SESSION_NOT_FOUND: 404,
  ALREADY_REGISTERED: 409,
  SESSION_CANCELLED: 409,
  REGISTRATION_NOT_STARTED: 422,
  REGISTRATION_CLOSED: 409,
  SESSION_FULL: 409,
  CONCURRENT_CHANGE: 409
};

export async function registerHandler(
  request: HttpRequest,
  useCase: RegisterForSession
): Promise<HttpResponse> {
  if (!request.auth) {
    return { status: 401, body: { code: "UNAUTHENTICATED" } };
  }
  if (typeof request.params.sessionId !== "string"
      || !request.params.sessionId.trim()) {
    return { status: 400, body: { code: "INVALID_SESSION_ID" } };
  }

  const result = await useCase.execute({
    sessionId: request.params.sessionId,
    studentId: request.auth.studentId
  });

  if (result.ok) {
    return { status: 201, body: result.enrollment };
  }
  return {
    status: statuses[result.code],
    body: { code: result.code }
  };
}
~~~

This snippet assumes middleware **verified** authentication and provided a trusted `studentId`. In a real system, never treat a client-supplied `request.auth` field as proof of authentication; it must be produced by the framework/auth adapter after verifying signatures, sessions, and required permissions.

Technical exceptions like connection loss, timeouts, and logging/tracing are handled at the outer adapter or observability layer. Do not expose SQL stack traces or driver messages in public response bodies. If a CLI channel uses the same use case, the CLI only replaces argument parsing and output formatting.

## 10. Persistence Adapter: Atomicity Is What Enforces the Contract

Suppose persistence stores `sessions(id, capacity, confirmed_count, version, ...)` and `registrations(id, session_id, student_id, status, ...)`. One relational database implementation is a **transaction with conditional updates**.

~~~sql
-- SQL Pseudocode: exact syntax depends on DBMS.
BEGIN;

UPDATE sessions
SET confirmed_count = confirmed_count + 1,
    version = version + 1
WHERE id = :session_id
  AND version = :expected_version
  AND state = 'OPEN'
  AND confirmed_count < capacity;

-- If not exactly 1 row updated: ROLLBACK, return STALE_SESSION.
-- If exactly 1 row updated, execute in the SAME transaction:

INSERT INTO registrations(id, session_id, student_id, status)
VALUES (:registration_id, :session_id, :student_id, 'CONFIRMED');

-- Unique constraint on active registrations prevents duplicates.
-- If INSERT fails with duplicate key: ROLLBACK, return DUPLICATE.
COMMIT;
~~~

Key points:

- The condition **`confirmed_count < capacity`** is evaluated at write time, not just at read time.
- The condition **`version = expected_version`** detects state changes when concurrent requests contend.
- **`INSERT` and `UPDATE` must share the same transaction**, so if `INSERT` hits a duplicate, the seat-count `UPDATE` is rolled back.
- The unique constraint must match the registration lifecycle. If only one *currently CONFIRMED* registration is allowed, a permanent unique constraint on `(session_id, student_id)` may be too strict if cancellations and re-registrations are added later; design constraints/partial unique indexes or status tables to match confirmed policy.
- Seat counts, status, and registration windows must be controlled at the same consistency level. If other writers update status without incrementing `version`, optimistic concurrency is no longer sufficient.

If a database lacks a desired constraint form, the adapter can choose row-level locking, appropriate isolation levels, transactional procedures, or another storage layout **while still upholding the same contract**. Never assume that running two arbitrary SQL statements inside a transaction automatically resolves every race condition.

### Re-Read or Auto-Retry on Conflict?

When the port returns `STALE_SESSION`, the use case may:

1. Return `CONCURRENT_CHANGE` so the caller explicitly refreshes; or
2. Reload state and re-evaluate business conditions with a **bounded retry count**.

If re-reading reveals the session is now full, the outcome can become `SESSION_FULL`. If another request just registered the same `(sessionId, studentId)`, the outcome can become `ALREADY_REGISTERED`. Either policy is reasonable depending on UX and cost; what matters is never **automatically claiming success** without a committed write for the requester.

### Sending Notifications Must Not Violate Postconditions

If email notifications are added later, do not send "registration successful" before commit. If you must guarantee an email is eventually sent after commit, use an **outbox**: store the event in the same transaction, then let a worker send asynchronously and handle retries/idempotency. A simple use case may simply return the result to the client without sending emails; do not mix unconfirmed requirements into the definition of success.

## 11. Testing Input, Output, and Every Flow

A solid test suite verifies the **behavioral contract**, not just calling a method and checking that it returned.

### Test Matrix for the Use Case

| Test | Scenario | Expected Result | State Aspect to Verify |
| --- | --- | --- | --- |
| T-01 | Session OPEN, within window, 2 seats left, unregistered | Success, CONFIRMED registration ID | One successful commit |
| T-02 | Session not found | SESSION_NOT_FOUND | Commit not called |
| T-03 | Already registered previously | ALREADY_REGISTERED | Commit not called |
| T-04 | Session CANCELLED | SESSION_CANCELLED | Commit not called |
| T-05 | `now = opensAt` | Allowed to register | Commit when seats remain |
| T-06 | `now = closesAt` | REGISTRATION_CLOSED | Commit not called |
| T-07 | `confirmedCount = capacity` | SESSION_FULL | Commit not called |
| T-08 | Two concurrent requests, one last seat | At most one commit | `confirmedCount` does not exceed capacity |
| T-09 | Duplicate insert at commit step | ALREADY_REGISTERED | Count increment rolled back |
| T-10 | Version changed | CONCURRENT_CHANGE | No registration created for this request |
| T-11 | Database connection lost | Technical error handled at outer boundary | Not turned into fake business error |
| T-12 | Unauthenticated | Adapter returns 401 | Use case not invoked |

### Unit Tests Using a Fake Port

~~~typescript
// application/RegisterForSession.test.ts (Node test illustration)
import assert from "node:assert/strict";
import { test } from "node:test";
import { TrainingSession } from "../domain/TrainingSession";
import { RegisterForSession } from "./RegisterForSession";
import type { RegistrationStore, CommitResult } from "./ports";

class FakeStore implements RegistrationStore {
  session: TrainingSession | null =
    new TrainingSession("S1", "OPEN", 1000, 5000, 2, 1, 4);
  duplicate = false;
  commitResult: CommitResult = {
    kind: "COMMITTED", registrationId: "R-1"
  };
  commitCalls = 0;

  async findSession(): Promise<TrainingSession | null> {
    return this.session;
  }
  async alreadyRegistered(): Promise<boolean> {
    return this.duplicate;
  }
  async commitRegistration(): Promise<CommitResult> {
    this.commitCalls++;
    return this.commitResult;
  }
}

test("valid registration produces CONFIRMED result", async () => {
  const fake = new FakeStore();
  const useCase = new RegisterForSession(fake, {
    nowMs: () => 2000
  });

  const result = await useCase.execute({
    sessionId: "S1", studentId: "ST1"
  });
  assert.deepEqual(result, {
    ok: true,
    enrollment: {
      registrationId: "R-1",
      sessionId: "S1",
      status: "CONFIRMED"
    }
  });
  assert.equal(fake.commitCalls, 1);
});

test("full session does not call commit", async () => {
  const fake = new FakeStore();
  fake.session = new TrainingSession(
    "S1", "OPEN", 1000, 5000, 2, 2, 4
  );
  const useCase = new RegisterForSession(fake, {
    nowMs: () => 2000
  });

  const result = await useCase.execute({
    sessionId: "S1", studentId: "ST2"
  });
  assert.deepEqual(result, { ok: false, code: "SESSION_FULL" });
  assert.equal(fake.commitCalls, 0);
});

test("version conflict must not report success", async () => {
  const fake = new FakeStore();
  fake.commitResult = { kind: "STALE_SESSION" };
  const useCase = new RegisterForSession(fake, {
    nowMs: () => 2000
  });

  const result = await useCase.execute({
    sessionId: "S1", studentId: "ST3"
  });
  assert.deepEqual(result, {
    ok: false, code: "CONCURRENT_CHANGE"
  });
  assert.equal(fake.commitCalls, 1);
});
~~~

The fake store in this example does not simulate real transactions. It only proves that the use case chooses the right branch and returns the right output. To verify "two requests cannot both take the last seat," you need **integration tests** running concurrent transactions against a real repository or an environment with equivalent locking/constraint semantics.

### Given/When/Then Acceptance Criteria

~~~gherkin
Feature: Register for a training session seat

  Scenario: Successful registration
    Given the session is OPEN and accepting registrations
    And at least one seat remains
    And student A has no CONFIRMED registration
    When student A requests to register
    Then one CONFIRMED registration is stored
    And the used seat count increases by one
    And the system returns the registration ID

  Scenario: Previously registered
    Given student A already has a CONFIRMED registration
    When student A registers again for the same session
    Then the system rejects with ALREADY_REGISTERED
    And creates no extra registration or seat usage

  Scenario: Exact registration closing instant
    Given the current time equals closesAt
    When a student requests to register
    Then the system rejects with REGISTRATION_CLOSED
    And leaves registration state unchanged

  Scenario: Two people try to claim the last seat
    Given only one seat remains
    When two different students register concurrently
    Then at most one registration is confirmed
    And the CONFIRMED registration count does not exceed capacity
~~~

These scenarios make no mention of REST endpoints, databases, or frameworks. Adapters can have separate tests for authentication, JSON parsing, and status codes. That is how **one business specification serves multiple channels**.

## 12. Expected Failures, Infrastructure Exceptions, and Idempotency

Business outcomes like **SESSION_FULL** or **ALREADY_REGISTERED** are expected branches anticipated during design. Network drops, unreachable databases, or corrupted stored records are **technical failures**.

Never handle all exceptions like this:

~~~typescript
try {
  return await useCase.execute(input);
} catch {
  return { ok: false, code: "SESSION_FULL" };
}
~~~

This hides a storage outage behind a false "session full" message, making troubleshooting hard and potentially driving users to wrong actions.

Instead:

- The use case represents **expected business rejections** with explicit result types or application error types.
- Adapters translate **infrastructure errors** into appropriate system responses, log them cleanly, and protect internal details.
- For post-commit timeouts, verify state certainty before advising callers to resend requests.

### When Safe Retries Are Required

When the network drops after a registration succeeded but before the client receives the response, the user may click again. **Duplicate prevention** protects uniqueness, but does not automatically return the **original success result** for the same intent.

If the product requires retries to return the exact same result, you can extend the input with an **idempotencyKey** and enforce:

1. The key is scoped to the student, operation type, and request payload (e.g., `sessionId`).
2. The system stores the status and result of a successful request under that key at the consistent storage boundary.
3. Resubmitting the same key with the same payload returns the original result; reusing the key with a different payload is rejected.
4. Define key retention TTL, cleanup policy, and race handling between two concurrent requests sharing a key.

Do not confuse an idempotency key with "network-wide exactly-once delivery." Combine uniqueness constraints, transactions, retries, and status lookups according to actual requirements.

## 13. Responsibility Separation Under the Dependency Rule

| Component | Responsibility | What It Must Not Do |
| --- | --- | --- |
| **Domain entity/policy** | Evaluate OPEN state, registration window, capacity, and invariants | Import HTTP frameworks, drivers, ORMs, or run SQL queries |
| **Use case** | Receive input, orchestrate workflow, coordinate ports, return business output | Know request/response types, create JDBC connections, render UI |
| **Input boundary** | Publish the data and command the use case accepts | Be defined by `HttpServletRequest`, `Request`, `ResponseEntity` |
| **Output boundary** | Publish success/rejection and result data | Return ORM entities or SQL exceptions |
| **Output port** | Declare read/write/clock capabilities the use case needs | Extend `JpaRepository` or expose transaction managers |
| **Inbound adapter** | Authenticate, parse/validate transport, call use case, map output | Copy business policies into every controller |
| **Outbound adapter** | Map data, execute transactions, check versions, enforce unique constraints | Silently invent new rules unknown to application |
| **Composition root** | Instantiate concrete adapters, configure Clock, wire dependencies | Embed business logic into startup wiring |

The Dependency Rule governs **source code dependency direction**, not a ban on a use case calling a repository at runtime. The use case calls **interfaces defined on the inside**; outer adapters implement them. When changing databases, message brokers, or frameworks, the business contract remains stable if requirements have not changed.

## 14. Common Mistakes

### 14.1. Input Mirroring the Entire HTTP Request

Passing raw request bodies, cookies, headers, and framework objects into the use case makes the logic hard to reuse from a CLI or message consumer. Convert requests into small input models holding business-meaningful values and trusted identity.

### 14.2. Output Mirroring a Database Table

Returning a `registrations` record with every column turns the schema into a public contract, risking exposure of versions, internal flags, or personal data. Return only the data the use case needs to publish; let adapters map it to JSON.

### 14.3. Writing Only the Happy Path

If you omit "already registered," "session full," "closed," "version conflict," and "unknown commit timeout," developers will invent ad-hoc handling. That creates inconsistent UX and broken invariants across channels.

### 14.4. Confusing Business Preconditions with Code Assertions

A business precondition is normally a condition that can legitimately fail, such as `SESSION_FULL`. It requires a useful rejection outcome. Assertions or programming exceptions belong only to invariants that **must never fail** in correct code, such as restoring an object with corrupted state.

### 14.5. Check-Then-Write Without Locks or Atomic Conditions

Two requests can both pass `confirmedCount < capacity` before either commits. **Domain validation does not replace transactions or optimistic concurrency.**

### 14.6. Treating Infrastructure Errors as Business Rejections

A database timeout is not `SESSION_NOT_FOUND`, and a connection write failure is not `SESSION_FULL`. When commit state is uncertain, define an explicit verification/idempotency policy.

### 14.7. Stuffing All Logic into the Use Case

A use case should not become a "god service" packed with SQL, display formatting, duplicated domain policy, and network handling. It orchestrates; entities/domain policies hold rules; ports declare capabilities; adapters execute mechanisms.

### 14.8. Creating Too Many Meaningless Abstractions

Not every method needs its own interface, and not every flow needs redundant identical DTO classes. Abstractions earn their keep when they protect a real contract or axis of change. Keep design minimal yet explicit at critical boundaries.

## 15. Writing a Use Case Specification in Real Projects

1. **Record goal and actor:** who initiates, and what value is created? Are there secondary actors or other channels?
2. **Define scope:** what belongs to this use case; what is a separate workflow or undecided?
3. **Define the input boundary:** required values, value objects, trusted context; distinguish client-supplied input from data loaded from authoritative sources.
4. **Define the output boundary:** success payload, rejection codes, allowed fields to expose, retry handling.
5. **List preconditions:** separate auth checks, input syntax, business guards, and commit requirements.
6. **List postconditions:** what changes on success; what stays unchanged on rejection; what uncertain states can arise?
7. **Write the main flow:** from trigger to outcome without mixing HTTP/SQL mechanics.
8. **Write alternative and exception flows:** specify detection step, error code, side effects, and ending state.
9. **Design entities, ports, and adapters:** put domain policy in the core, use ports for required data/clock/transactions, wire at the composition root.
10. **Trace to tests:** each precondition and postcondition gets at least one test case; concurrency and adapters get integration tests.
11. **Clarify open assumptions:** especially around timezones, authorization, retries, notifications, atomicity, and recoverable states.

A minimal spec template for project documentation:

~~~text
Use case: [Goal-oriented name]
Actor / identity source: [...]
Trigger: [...]
Scope & assumptions: [...]
Input boundary: [...]
Success output: [...]
Expected rejection output: [...]
Preconditions: [P-01, P-02, ...]
Invariants: [...]
Main flow: [1, 2, ...]
Alternative flows: [A-01, A-02, ...]
Success postconditions: [...]
Rejection postconditions: [...]
Concurrency / idempotency risks: [...]
Required ports: [...]
Acceptance / integration tests: [...]
Open questions for business confirmation: [...]
~~~

Never treat the template as the end goal. A spec's value lies in ensuring everyone understands **when the action is allowed**, **what outcome is guaranteed**, and **what happens when it cannot complete**.

## 16. Practice Exercise: Refunding an Order

An e-commerce platform requests:

> "Add a Refund button; when clicked, call a POST endpoint, change the order status to REFUNDED, then call the payment gateway API."

Assumed rules for this exercise:

- Only staff with the **refund_order** permission may request a refund.
- The order must be in status PAID and not previously refunded.
- The refund amount must not exceed the remaining refundable amount.
- The payment gateway may time out after accepting the command.
- Once the refund is confirmed successful, the system saves a refund transaction and updates the refundable balance.

Design the following:

1. **Input** for `RefundOrder`: which `orderId`, amount, authenticated actor, and idempotency key should be passed? Which data from the browser must not be trusted?
2. **Output** on success and when the gateway reports processing: should it return `REFUNDED` immediately or use a `PENDING_REFUND` state?
3. **Preconditions** for authorization, PAID state, valid amount, and not exceeding total refundable balance.
4. **Postconditions** if the gateway succeeds, declines, times out, or delivers a callback twice.
5. **Alternative flows** for: order not found, insufficient permission, amount exceeds balance, gateway decline, duplicate callback, two concurrent refund requests.
6. **Boundaries/ports** for repository, payment gateway, clock, and transaction status; where to place transactions and outbox.
7. **Tests** with a fake gateway and integration tests verifying consistency under retries and callbacks.

### Reference Guidance

The input boundary should use `RefundOrderInput` with `orderId`, `Money`, trusted `actorId`, and `idempotencyKey`; never accept raw HTTP requests, gateway SDK types, or client-claimed "remaining balance." Output must distinguish **accepted for processing**, **processing**, and **confirmed refunded**, without equating a timeout with failure. The use case checks authorization and policy; the domain protects remaining refundable amounts; the payment port hides provider SDKs; the persistence adapter enforces state/version constraints. Refunding via an external service generally cannot be wrapped in a single database transaction, so it requires idempotency, intermediate states, verified callbacks/webhooks, retries, or reconciliation.

This also demonstrates that **postconditions do not always imply an immediate final state update**. The specification must accurately reflect what was committed at response time, avoiding reporting `REFUNDED` when an instruction was only dispatched to a gateway.

## Key Takeaways

**A good use case is a testable business contract:** inputs describe intent and trusted context; outputs express success or rejection; preconditions and invariants determine when execution is allowed; postconditions state what state must be guaranteed; alternative and exception flows specify how unmet conditions are handled. In Clean Architecture, entities/domain policies hold rules, use cases orchestrate, ports declare capabilities, adapters handle HTTP/database/framework concerns, and the composition root wires dependencies per the **Dependency Rule**. Clarify concurrency, timeouts, and idempotency so the contract holds not only on the happy path, but also in real-world operations.
