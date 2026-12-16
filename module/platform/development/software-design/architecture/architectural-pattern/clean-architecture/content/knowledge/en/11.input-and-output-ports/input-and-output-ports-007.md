# Specifying Port Errors and Guarantees So Adapters Can Be Safely Swapped

In Clean Architecture, an **input port** describes a capability the application provides to external actors, whereas an **output port** describes a capability the use case needs from the outside world: persisting data, sending messages, reading time, or calling external services. **Adapters** implement or invoke those ports to connect policy with HTTP, SQL, message brokers, or frameworks.

A port with the right function signature yet lacking specification of **errors, side-effect ordering, and guarantee levels** is not yet a sufficient contract. For example, both a PostgreSQL adapter and an HTTP API adapter could implement `reserveSeat()` returning `Promise<boolean>`, yet:

- Adapter A returns `true` only after **reserving the seat and committing successfully**.
- Adapter B returns `true` as soon as **the request is sent** to another service, even though that service might reject it.
- Adapter C returns `false` both when full **and** when the database times out, leaving the use case unable to tell whether the user should retry.

Three implementations share the same return type yet **cannot safely substitute for one another**. Switching from A to B or C silently alters business semantics without any compiler warning.

This lesson in the **Input and Output Ports** chapter explains how to write **behavioral contracts**: preconditions, postconditions, business outcome codes, operational errors, atomicity, consistency, idempotency, retries, timeouts, and contract testing. This is the practical foundation for applying the **Dependency Rule** meaningfully: entities/use cases know nothing about frameworks or databases, while multiple adapters can be swapped **without breaking inner expectations**.

## 1. Signatures Are Necessary, Not Sufficient

Consider this interface:

```typescript
export interface SeatReservationPort {
  reserveSeat(offeringId: string, learnerId: string): Promise<boolean>;
}
```

That signature fails to answer:

1. Does `true` mean "seat reserved", "queued", or "already held a seat"?
2. Does `false` mean full, closed, invalid input, or network failure?
3. If the same request runs twice, does the system **reserve two seats**?
4. If two learners race for the last seat, does the port guarantee at most one wins?
5. If the socket drops after sending the command, does the adapter know whether the transaction committed?
6. When a new adapter reads from a replica, how stale can results be?
7. On error, may the caller retry immediately, and must it keep the same idempotency key?

**An interface describes only shape**; a port contract must also describe **observable semantics** in normal, boundary, and failure cases.

A useful specification checklist:

| Contract element | Questions that must be answered |
| --- | --- |
| Goal | What business capability does the port provide? |
| Input and scope | What are the units, identity sources, limits, and identifiers/idempotency keys? |
| Preconditions | Before calling, what must the inner side guarantee? |
| Success outcomes | Upon resolving, what has genuinely been established? |
| Rejected outcomes | Which business rejection reasons are distinguished? |
| Invariants | What can never be violated, even under concurrency? |
| Atomicity | Which writes must commit together or roll back together? |
| Consistency | What consistency guarantees apply to outcomes and subsequent reads? |
| Idempotency | What happens if the same request ID is called again? |
| Operational errors | Which errors definitely did not commit, and which are unknown? |
| Retries/timeouts | When are retries safe, and how is the outcome verified? |
| Non-functional | Scale, timeouts, security, observability, and concrete limits where relevant |

A contract need not be an overly long specification. However, anything **affecting use-case decisions or adapter substitutability** must be clarified, verifiable, and kept alongside the port API.

## 2. Distinguishing Input Ports, Output Ports, and Two-Way Contracts

```mermaid
flowchart LR
    Actor["Learner / actor"] --> HTTP["HTTP controller (input adapter)"]
    HTTP --> IN["ReserveSeatInputPort"]
    UC["ReserveSeatUseCase (application)"] -->|implements| IN
    UC --> OUT["SeatReservationPort (output port)"]
    SQL["PostgreSQL adapter"] -->|implements| OUT
    API["Remote Reservation API adapter"] -->|implements| OUT
    ROOT["Composition root"] --> UC
    ROOT --> SQL
    ROOT --> API
```

*`implements` edges denote interface implementation; actor edges denote interaction. In source code, the use case defines/implements the input port and depends on the output port; outer adapters depend on inner contracts. The composition root selects **one appropriate implementation** to wire into the use case.*

### 2.1. What Does the Input Port Guarantee to Actors?

For example, `ReserveSeatInputPort.execute(command)` may guarantee:

- Validates required fields and returns structured outcomes.
- Never allows actors to claim another learner's identity; the input adapter supplies `learnerId` from a trusted authentication context.
- Returns `RESERVED` **only when** a seat has been reserved and committed per the output port contract.
- Returns `OFFERING_FULL`, `OFFERING_CLOSED`, `IDEMPOTENCY_KEY_REUSED` when rejected by policy.
- Never reports "definitely failed" if commit status **cannot be verified**.

Input adapters convert HTTP, CLI, or messages into commands and translate use-case outcomes back to protocol. HTTP status codes are **outer-layer representations** and must not enter application interfaces.

### 2.2. What Does the Output Port Guarantee to the Use Case?

`SeatReservationPort.reserve(command)` may guarantee:

- **Atomic** decision covering seat reservation and idempotency recording.
- Never oversells capacity, and never creates two active seats for the same learner/offering.
- Completes commit before returning `RESERVED`.
- Explicitly distinguishes **business rejections** from **uncertain outcomes**.
- Never leaks `SQLException`, `PrismaClientKnownRequestError`, or external HTTP status codes.

The use case states **what must be guaranteed**; the adapter chooses **the mechanism**, such as transactions, unique indexes, conditional updates, compare-and-set, or a service API with an equivalent contract.

## 3. End-to-End Example: Reserving a Seat in a Course Offering

Suppose the platform has these concepts:

- **Course offering** (`CourseOffering`): has `capacity`, `reservedCount`, and open-for-reservation status.
- **Seat reservation** (`SeatReservation`): links a learner to an offering with a stable `reservationId`.
- **Reservation request** (`ReserveSeat`): submitted by a learner with a `requestId` held constant across retries.

Business assumptions for **this example**:

**R1.** Seats can only be reserved while the offering is open for reservations.

**R2.** Active reservations must never exceed `capacity`.

**R3.** One learner must not have two active reservations in the same offering.

**R4.** Requests with the same `requestId` and **same input** must yield the same final outcome even when retried after connection loss, without allocating another seat.

**R5.** Reusing the same `requestId` with a **different `offeringId` or `learnerId`** must be rejected rather than applying to the old request.

**R6.** Business outcomes—including rejections `OFFERING_FULL`, `OFFERING_CLOSED`, and `OFFERING_NOT_FOUND`—are persisted with `requestId` when the decision transaction succeeds. Replays return **the request's historical outcome**, even if offering capacity or status changed afterward.

**R7.** Operational errors where the adapter **does not know whether the transaction committed** must be represented distinctly. Never convert them into "full", "not reserved", or "reserved".

This is an **illustrative specification**, not a mandatory workflow for every educational system. In a real project, reservation expiration, cancellations, payments, priority queues, and capacity edits must also be agreed upon. Those differences must appear in the contract before swapping adapters.

### 3.1. A Transparent Decision Table

| Condition at transaction decision time | Port outcome | Guarantee |
| --- | --- | --- |
| `requestId` exists with same input and stored outcome | Stored outcome | No re-execution of side effects |
| `requestId` exists with different input | `IDEMPOTENCY_KEY_REUSED` | Reservation data unchanged |
| Offering does not exist | `OFFERING_NOT_FOUND` | No reservation created |
| Learner already has active reservation in offering | `ALREADY_RESERVED` with existing `reservationId` | Reserved count unchanged |
| Offering is closed | `OFFERING_CLOSED` | No reservation created |
| Offering open, at full capacity | `OFFERING_FULL` | No reservation created |
| Offering open, learner not yet reserved, space available | `RESERVED` with new ID | Create reservation and increment count in same transaction |

This ordering is part of the contract: if the learner **already holds a seat**, return `ALREADY_RESERVED` even if the offering subsequently closed. Another adapter must not arbitrarily check "closed" first and return `OFFERING_CLOSED` for the same state, as that changes the outcome's meaning.

R6 has an important consequence: receiving `OFFERING_FULL` initially and calling again with **the same `requestId`** after someone cancels still returns `OFFERING_FULL`. That is a replay of **an old request**, not a new attempt. To retry under updated conditions, the actor uses a **new `requestId`**. Explain this clearly to clients and QA teams.

## 4. Business Outcomes Are Not Operational Failures

A decision like "offering full" is a **business-meaningful outcome**; PostgreSQL crashing mid-transaction is an **operational incident**. If both return `false`, the application cannot make the right decision.

### 4.1. A Useful Classification

| Category | Example | How the port reports | How the use case should interpret |
| --- | --- | --- | --- |
| **Success** | Seat reserved | `RESERVED` + ID | Invariant enforced and committed |
| **Goal already achieved** | Learner already holds a seat | `ALREADY_RESERVED` + ID | No duplicate reservation created |
| **Business rejection** | Closed, full, missing offering | `OFFERING_CLOSED`, `OFFERING_FULL`, `OFFERING_NOT_FOUND` | A decision that can be shown to the actor |
| **Idempotency contract violation** | Same request ID reused with different input | `IDEMPOTENCY_KEY_REUSED` | Do not retry differing payloads with the same key |
| **Confirmed not committed** | Transaction verified rolled back or never sent | `NOT_COMMITTED` error | Safe to retry with same key per retry policy |
| **Outcome unknown** | Connection lost after sending COMMIT | `OUTCOME_UNKNOWN` error | May already be reserved; look up or retry **with same key** |
| **Invalid adapter data** | Row has invalid enum, missing ID on success | `INVALID_ADAPTER_DATA` error | Integration/data bug; never display as "offering full" |
| **Unexpected programming bug** | Unexpected null, unhandled bug | Non-contract exception | Global error handling; log to fix |

**Never assume every exception means the operation did not commit.** Even when a client times out, the database or external service may still have completed the operation.

### 4.2. Retry Actions Depend on Certainty Level

```mermaid
flowchart TD
    A["Call output port"] --> B{"What was received?"}
    B -->|"Business decision"| C["Return deterministic outcome"]
    B -->|"NOT_COMMITTED"| D["Retry with same requestId if appropriate"]
    B -->|"OUTCOME_UNKNOWN"| E["Look up result or retry with same requestId"]
    B -->|"INVALID_ADAPTER_DATA"| F["Report internal error / investigate"]
    C --> G["Do not reinterpret outcome"]
    D --> H["Do not alter payload on retry"]
    E --> H
```

**`OUTCOME_UNKNOWN` is not a business status meaning "Processing".** It means *the application cannot currently prove the final decision*. If the system supports querying `GetReservationRequestResult(requestId)`, clients can reconcile outcomes; otherwise resend **the exact same idempotency key and input** so the port returns the persisted outcome. If the original transaction is still running, the adapter must serialize/wait properly rather than allowing double writes.

## 5. Writing Contracts as Testable Guarantees

A concise specification placed right beside the output port might look like:

> **SeatReservationPort.reserve(command)**
>
> - **Preconditions:** `requestId`, `learnerId`, `offeringId` are non-empty identifiers validated at the input boundary; `learnerId` comes from the authenticated context.
> - **Postconditions:** when resolving `RESERVED`, an active reservation has been persisted/committed with the returned `reservationId`; `reservedCount ≤ capacity`.
> - **No duplicates:** at any point in time, each (`offeringId`, `learnerId`) pair has at most one active reservation.
> - **Atomicity:** creating the reservation, updating the seat count, and recording the idempotency decision either all commit together or persist no changes.
> - **Replay:** same `requestId` and input return the persisted final outcome; differing payload returns `IDEMPOTENCY_KEY_REUSED`.
> - **Errors:** may report `NOT_COMMITTED` only when proven not committed; if uncertain, report `OUTCOME_UNKNOWN`.
> - **Consistency:** reservation decisions never rely on stale replica reads that could oversell capacity; results returned post-commit are visible along paths with the guaranteed consistency level.
> - **Scope limits:** the contract does not promise fixed latency, email delivery, or payment processing; those belong to other ports/contracts.

These guarantees are **stronger** than "same TypeScript types". If a backend HTTP adapter only supports `202 Accepted` without confirming the reservation, it **cannot honestly implement this contract** without an additional mechanism to verify final outcomes.

### Guarantees Must Be Clear Without Leaking Mechanisms

| Do not put in core contracts | Express at policy level instead |
| --- | --- |
| "Use PostgreSQL `SELECT ... FOR UPDATE`" | "Each reservation decision must be atomic per offering" |
| "Catch `SQLSTATE 23505` and return false" | "Do not create a second reservation; return `ALREADY_RESERVED`" |
| "Increment `reserved_count` before commit" | "Successful outcomes never exceed capacity" |
| "Call Redis `SETNX` and treat as reserved" | "Idempotency and reservation mutations share the promised durability" |
| "Catch every timeout as offering full" | "Distinguish confirmed non-commit from unknown outcome" |
| "If using Kafka, emit event exactly once" | "Explicitly define duplicate messages, idempotency, and delivery semantics if applicable" |

The Dependency Rule keeps external mechanisms **from leaking back into ports/use cases**. Adapters can be swapped while **policy and postconditions remain the evaluation standard**.

## 6. Defining Interfaces and Structured Errors in TypeScript

Below is an example following assumptions R1–R7. Blocks represent **separate files** written to run independently of frameworks.

### 6.1. Port Result Types

```typescript
// application/reserve-seat/contracts.ts

export type ReserveSeatCommand = Readonly<{
  requestId: string;
  offeringId: string;
  learnerId: string;
}>;

export type ReservationDecision =
  | { kind: "RESERVED"; reservationId: string }
  | { kind: "ALREADY_RESERVED"; reservationId: string }
  | { kind: "OFFERING_NOT_FOUND" }
  | { kind: "OFFERING_CLOSED" }
  | { kind: "OFFERING_FULL" }
  | { kind: "IDEMPOTENCY_KEY_REUSED" };

export type ReserveSeatResponse =
  | ReservationDecision
  | { kind: "INVALID_INPUT" }
  | { kind: "SERVICE_UNAVAILABLE" }
  | { kind: "OUTCOME_UNKNOWN"; requestId: string }
  | { kind: "INTERNAL_FAILURE" };

// Port operational failures, not DB or HTTP specifics.
export type PortFailureCode =
  | "NOT_COMMITTED"
  | "OUTCOME_UNKNOWN"
  | "INVALID_ADAPTER_DATA";

export class PortFailure extends Error {
  constructor(public readonly code: PortFailureCode) {
    super(code);
    this.name = "PortFailure";
  }
}

// Input port: UI adapters call the use case via this interface.
export interface ReserveSeatInputPort {
  execute(command: ReserveSeatCommand): Promise<ReserveSeatResponse>;
}

// Output port: an atomic capability required by the use case.
export interface SeatReservationPort {
  reserve(command: ReserveSeatCommand): Promise<ReservationDecision>;
}
```

Decisions like `OFFERING_FULL`/`OFFERING_CLOSED` are not thrown as driver errors; they live in the **business result union**. `PortFailure` represents operational conditions the application must classify explicitly.

`NOT_COMMITTED` in this contract **requires definite proof**: never dispatched, or confirmed rollback. Adapters must never infer it solely from a generic timeout. `INVALID_ADAPTER_DATA` should generally be accompanied by outer-layer logging/telemetry; never return raw payloads or sensitive connection strings to users.

### 6.2. Interactor Uses Output Port and Returns Input Port Contract

```typescript
// application/reserve-seat/ReserveSeatUseCase.ts
import {
  PortFailure,
  type ReserveSeatCommand,
  type ReserveSeatInputPort,
  type ReserveSeatResponse,
  type SeatReservationPort
} from "./contracts";

function hasValue(value: unknown): value is string {
  return typeof value === "string" && value.trim().length > 0;
}

export class ReserveSeatUseCase implements ReserveSeatInputPort {
  constructor(private readonly seats: SeatReservationPort) {}

  async execute(
    command: ReserveSeatCommand
  ): Promise<ReserveSeatResponse> {
    if (!hasValue(command.requestId) ||
        !hasValue(command.offeringId) ||
        !hasValue(command.learnerId)) {
      return { kind: "INVALID_INPUT" };
    }

    try {
      return await this.seats.reserve(command);
    } catch (error: unknown) {
      if (!(error instanceof PortFailure)) {
        // Non-contract bug/exception: let error boundary capture it.
        throw error;
      }
      switch (error.code) {
        case "NOT_COMMITTED":
          return { kind: "SERVICE_UNAVAILABLE" };
        case "OUTCOME_UNKNOWN":
          return { kind: "OUTCOME_UNKNOWN",
                   requestId: command.requestId };
        case "INVALID_ADAPTER_DATA":
          return { kind: "INTERNAL_FAILURE" };
      }
    }
  }
}
```

The use case knows nothing about SQL transactions, isolation levels, or HTTP status codes. **Capacity and idempotency rules** are captured in inner contracts; the output port is designed as an **atomic operation** because separate `findOffering()` and `saveReservation()` calls could hardly uphold R2–R5 without a proper transaction boundary.

In a more complex system, an **entity/domain policy** can define eligibility rules (e.g., `CourseOffering.canReserve()`) while the use case orchestrates them; the adapter enforces equivalent consistency at commit time. This example intentionally focuses on **port error contracts and guarantees**, avoiding stuffing arbitrary policy decisions into the SQL adapter.

**Important caveat:** this assumes `ReserveSeatUseCase` makes a single output port call. For use cases calling **multiple output ports**, explicitly define transaction scopes, partial failures, outboxes/sagas, and compensation. Never assume "the entire use case is atomic" merely because each individual port is atomic.

## 7. PostgreSQL Adapter: Mapping Errors and Guarantees, Not Just Types

A SQL adapter can satisfy the port via transactions, unique constraints, locking on the offering, and a table storing idempotency decisions. We separate **concrete SQL access mechanisms** behind an infrastructure gateway to make boundaries clear:

### 7.1. Gateway Is an Infrastructure Detail

```typescript
// infrastructure/seats/SqlReservationGateway.ts
import type {
  ReserveSeatCommand
} from "../../application/reserve-seat/contracts";

export type StorageDecision =
  | { type: "CREATED"; reservationId: string }
  | { type: "EXISTS"; reservationId: string }
  | { type: "NOT_FOUND" }
  | { type: "CLOSED" }
  | { type: "FULL" }
  | { type: "KEY_REUSED" };

export type GatewayFailureKind =
  | "ROLLBACK_CONFIRMED"
  | "COMMIT_UNCERTAIN"
  | "INVALID_STORED_DATA";

export class GatewayFailure extends Error {
  constructor(public readonly kind: GatewayFailureKind) {
    super(kind);
    this.name = "GatewayFailure";
  }
}

export interface SqlReservationGateway {
  // Infrastructure-internal contract; manages transactions itself.
  runAtomicReservation(
    command: ReserveSeatCommand
  ): Promise<StorageDecision>;
}
```

The `SqlReservationGateway` interface **is not an application output port**. It organizes code inside the adapter and may depend on drivers, transaction managers, or ORMs. A real implementation with proper transactions per contract is still required; naming a method `runAtomicReservation` does not magically grant atomicity.

### 7.2. Mapping Outcomes and Errors to Port Language

```typescript
// infrastructure/seats/SqlSeatReservationAdapter.ts
import {
  PortFailure,
  type ReserveSeatCommand,
  type ReservationDecision,
  type SeatReservationPort
} from "../../application/reserve-seat/contracts";
import {
  GatewayFailure,
  type SqlReservationGateway,
  type StorageDecision
} from "./SqlReservationGateway";

function mapDecision(value: StorageDecision): ReservationDecision {
  switch (value.type) {
    case "CREATED":
    case "EXISTS":
      if (!value.reservationId) {
        throw new PortFailure("INVALID_ADAPTER_DATA");
      }
      return value.type === "CREATED"
        ? { kind: "RESERVED", reservationId: value.reservationId }
        : { kind: "ALREADY_RESERVED",
            reservationId: value.reservationId };
    case "NOT_FOUND": return { kind: "OFFERING_NOT_FOUND" };
    case "CLOSED": return { kind: "OFFERING_CLOSED" };
    case "FULL": return { kind: "OFFERING_FULL" };
    case "KEY_REUSED": return { kind: "IDEMPOTENCY_KEY_REUSED" };
    default: throw new PortFailure("INVALID_ADAPTER_DATA");
  }
}

export class SqlSeatReservationAdapter
  implements SeatReservationPort {
  constructor(private readonly gateway: SqlReservationGateway) {}

  async reserve(
    command: ReserveSeatCommand
  ): Promise<ReservationDecision> {
    let decision: StorageDecision;
    try {
      decision = await this.gateway.runAtomicReservation(command);
    } catch (error: unknown) {
      if (!(error instanceof GatewayFailure)) throw error;

      switch (error.kind) {
        case "ROLLBACK_CONFIRMED":
          throw new PortFailure("NOT_COMMITTED");
        case "COMMIT_UNCERTAIN":
          throw new PortFailure("OUTCOME_UNKNOWN");
        case "INVALID_STORED_DATA":
          throw new PortFailure("INVALID_ADAPTER_DATA");
      }
    }
    return mapDecision(decision);
  }
}
```

Mapping table:

| Gateway/driver observation | SQL adapter returns to application | Should it be treated as business failure? |
| --- | --- | --- |
| Transaction committed and seat created | `RESERVED` | No; success |
| Active seat already held, none added | `ALREADY_RESERVED` | No; goal already met |
| Full-capacity decision committed | `OFFERING_FULL` | Yes; policy rejection |
| Verified unique conflict for same learner/offering | `ALREADY_RESERVED` | Not a "database error" to expose |
| Same key with different fingerprint | `IDEMPOTENCY_KEY_REUSED` | Request contract violation |
| Confirmed rollback or never dispatched | `PortFailure(NOT_COMMITTED)` | No; operation has no committed decision |
| Lost response after sending commit | `PortFailure(OUTCOME_UNKNOWN)` | Unknown; **never conclude failed** |
| Stored row has unsupported status | `PortFailure(INVALID_ADAPTER_DATA)` | Data/compatibility issue |

How **SQLSTATE or framework exceptions** are classified depends on the specific driver. The code above implements only **mapping and semantics**; `SqlReservationGateway` must still be implemented and tested. If a driver returns an error that cannot prove rollback, never label it `ROLLBACK_CONFIRMED` for convenience.

### 7.3. How Might the Transaction Be Structured?

Sketch of the algorithm **inside a single transaction** (pseudocode, not copy-paste SQL):

```text
reserveAtomically(requestId, offeringId, learnerId):
    BEGIN

    1) Create or lock the idempotency row by requestId.
       Store the fingerprint of (offeringId, learnerId).
       If requestId already exists:
         - differing fingerprint -> KEY_REUSED (do not touch reservations)
         - outcome already recorded -> return stored outcome after
           ensuring that row's commit state

    2) Lock the target offering, or enforce an atomic decision
       via an equivalent conditional update/compare-and-set.

    3) Evaluate in contract order:
       - offering missing -> NOT_FOUND
       - learner already holds active seat -> EXISTS (old ID)
       - offering closed -> CLOSED
       - full -> FULL
       - space available -> insert reservation, increment reservedCount -> CREATED

    4) Record final outcome with requestId and fingerprint.
       Reservation, reservedCount, and idempotency updates
       must be in the SAME transaction.

    COMMIT
    Return outcome only after commit is confirmed.
```

**Note on "offering not found":** you cannot lock a nonexistent row; establish policy for concurrent offering creation/edits and ensure idempotency records can still be persisted. In this example, `NOT_FOUND` is stored as a final outcome; creating an offering with the same ID later does not alter replays of the old request.

Example of a PostgreSQL mechanism preventing overselling once other contract checks are handled:

```sql
UPDATE course_offerings
SET reserved_count = reserved_count + 1
WHERE id = :offering_id
  AND is_open = TRUE
  AND reserved_count < capacity
RETURNING id;
```

That SQL statement is a **building block**, not a full port implementation: it does **not** yet handle idempotency, duplicate learners, cancellations, lock ordering, clear outcomes when 0 rows update, or atomic commit with the reservation row. To uphold invariant R3, add a partial unique index enforcing "at most one active reservation":

```sql
CREATE UNIQUE INDEX uniq_active_learner_reservation
ON seat_reservations (offering_id, learner_id)
WHERE status = 'ACTIVE';
```

When multiple operations modify `reservedCount` (reserve/cancel/transfer), **all write paths** must follow the same transaction and invariant strategy. If only the new adapter locks while legacy paths update freely, the system-wide contract is not upheld.

### 7.4. Do Not Make Unqualified "Exactly Once" Claims

A database transaction can provide **effect-once** for a request ID within the designed storage scope, not automatically "exactly-once message delivery" over a network. If the use case also publishes `SeatReserved` to a broker:

- A common pattern is **transactional outbox**: persist the reservation and outbox record in the same DB transaction.
- Publishers may deliver duplicates on retries; consumers should support **idempotent processing**.
- Contracts must explicitly state **at-least-once**, **at-most-once**, or other guarantees per boundary rather than hiding differences behind `Promise<void>`.

Only add events/notifications when business goals genuinely require them; never implicitly extend reservation guarantees to emails or events.

## 8. Retries, Timeouts, and "Committed Without Receiving a Response"

Suppose a reservation request goes to PostgreSQL:

```mermaid
sequenceDiagram
    participant Client as HTTP adapter
    participant UC as ReserveSeat use case
    participant DB as SQL adapter / DB
    Client->>UC: ReserveSeat(requestId=R-17)
    UC->>DB: reserve(R-17)
    DB->>DB: COMMIT reservation and idempotency
    Note over UC,DB: Connection lost before returning result
    DB--xUC: COMMIT acknowledgement never received
    UC-->>Client: OUTCOME_UNKNOWN(R-17)
    Client->>UC: Retry same R-17, same input
    UC->>DB: reserve(R-17)
    DB-->>UC: RESERVED (stored outcome)
    UC-->>Client: RESERVED (same reservationId)
```

In the diagram, the first transaction **committed**, yet the application never received the reply. A flawed adapter might misinterpret the timeout as `NOT_COMMITTED` and create a second reservation on retry. A proper adapter **queries the request ID's outcome** or re-runs an idempotent operation to return the recorded outcome.

### Questions to Document in the Contract for Retries

1. **What is the key's scope?** Global, per tenant, per actor, or per specific command?
2. **Which payload fields are bound to the key?** In this example, the `(offeringId, learnerId)` pair plus request namespace.
3. **How long is idempotency history retained?** If purged after a TTL, retrying **after the TTL** could create a new operation; the contract must state retention limits and cleanup rules.
4. **Are rejections recorded too?** Here **yes**; thus `FULL`/`CLOSED` replays stay unchanged for the same key.
5. **What if two requests with the same key arrive concurrently?** Serialize/lock or wait and look up; never execute two side effects.
6. **What if the earlier request is still in flight?** Never treat "not visible yet" as "never happened" and double-write.
7. **What should clients do on UNKNOWN?** Look up by key or retry with **the same key and same input** per rules; never switch to a new key automatically.

A timeout is not proof that "no changes occurred". This must be captured in **output contracts**, API documentation, and intentional failure-injection (*fault injection*) tests.

## 9. Input Port Error Contract and Mapping to HTTP

The output port defines outcomes and internal errors; the input port must **translate them into terms callers understand** without leaking driver exceptions.

| `ReserveSeatResponse.kind` | Meaning to actor | Suggested HTTP mapping in input adapter |
| --- | --- | --- |
| `RESERVED` | Seat successfully reserved | 201 Created, return `reservationId` |
| `ALREADY_RESERVED` | Active seat already held, none added | 200 OK, return existing `reservationId` |
| `OFFERING_NOT_FOUND` | Course offering not found | 404 Not Found |
| `OFFERING_CLOSED` | Offering is not accepting reservations | 409 Conflict |
| `OFFERING_FULL` | No seats left | 409 Conflict |
| `IDEMPOTENCY_KEY_REUSED` | Existing key used with different input | 409 Conflict, ask caller to fix request |
| `INVALID_INPUT` | Missing or invalid identifiers/input | 400 Bad Request |
| `SERVICE_UNAVAILABLE` | Not committed, temporarily unavailable | 503 Service Unavailable if appropriate |
| `OUTCOME_UNKNOWN` | Commit status could not be verified | Clear error code/JSON; **never** claim failure |
| `INTERNAL_FAILURE` | Data/adapter issue needing investigation | 500 Internal Server Error, hide internals |

**HTTP status codes are adapter choices**, not part of `ReserveSeatInputPort`. For instance, on a public API the team might choose 503 or 504 for unknown outcomes and return `code: "OUTCOME_UNKNOWN"` with `requestId`; whichever code is chosen, docs must warn **never to infer the transaction definitely did not commit**.

For `OUTCOME_UNKNOWN`, **never casually return HTTP 202 Accepted** if it is genuinely unknown whether the request was accepted: 202 implies the server accepted it for processing. Choose an accurate response, preserve the key, and offer a reconciliation flow.

### Identity and Security at the Boundary

The HTTP adapter must obtain `learnerId` from an authenticated principal and pass only valid values into the use case. Allowing clients to send arbitrary IDs creates an authorization vulnerability even if the port guarantees atomicity.

The port can require pre-authenticated input, or the use case must receive an inner `AuthorizationPolicy`. **Never confuse "has database access" with "authorized to reserve seats for someone else"**. Never log raw access tokens, connection strings, or sensitive personal data when adapters catch errors.

## 10. Do Adapters on Other Technologies Actually Satisfy the Contract?

The same `SeatReservationPort` interface can be implemented across multiple infrastructures, yet adapters are swappable only when guarantees remain equivalent.

| Adapter | Challenges before swapping | What must be proven |
| --- | --- | --- |
| **PostgreSQL** | Transactions, locks, unique indexes, connection retries | Atomicity, deduplication, and commit-unknown handling |
| **Redis** | TTLs, crash/failover durability, multi-key atomicity, state loss | Reservations and idempotency match contract **durability, scope, and replay** |
| **HTTP Reservation API** | `202 Accepted`, network timeouts, vendor contracts, retries | Mechanism to await/query final decision and scoped idempotency |
| **Message broker** | Duplicate/out-of-order deliveries, async execution | Never return `RESERVED` before proof of committed outcome |
| **In-memory fake** | Lost on restart, not shared across processes | For rule unit tests; **never represents** production durability |
| **Another SQL database** | Different isolation and locking syntax, constraint behavior | Equivalence on outcomes, atomicity, and concurrency |

If an HTTP adapter only promises "queued for processing", there are two honest choices:

1. **Add a mechanism** to verify the final decision and return `RESERVED` only once postconditions are met; if unverifiable, return `OUTCOME_UNKNOWN`.
2. **Redesign the port/application** into `SubmitSeatReservationRequest` returning `ACCEPTED_FOR_PROCESSING`, plus a separate use case to track results; this is a **business contract change**, not a pure adapter swap.

Behavioral **substitutability** aligns with the Liskov Substitution Principle: a new implementation must not weaken preconditions, postconditions, or invariants callers rely upon. TypeScript's `implements` checks only **structural typing**—it cannot prove transactions, replays, or crash durability.

## 11. Contract Tests: Verifying Every Adapter with the Same Suite

Tests checking only "the adapter has a `reserve()` method" are insufficient. **Contract tests** must run scenarios with **identical inputs, initial state, and observable outcomes** against every interchangeable implementation.

### 11.1. Designing a Fixture Runnable Against a Real SQL Adapter

```typescript
// tests/SeatReservationPort.contract.ts
import { describe, it, beforeEach, afterEach, expect } from "vitest";
import type {
  ReserveSeatCommand,
  SeatReservationPort
} from "../application/reserve-seat/contracts";

export interface SeatPortFixture {
  port: SeatReservationPort;
  seedOffering(data: {
    id: string;
    capacity: number;
    reservedCount: number;
    isOpen: boolean;
  }): Promise<void>;
  close(): Promise<void>;
}

export function runSeatPortContract(
  buildFixture: () => Promise<SeatPortFixture>
): void {
  describe("SeatReservationPort contract", () => {
    let fixture: SeatPortFixture;

    beforeEach(async () => {
      fixture = await buildFixture();
      await fixture.seedOffering({
        id: "O-1",
        capacity: 1,
        reservedCount: 0,
        isOpen: true
      });
    });

    afterEach(async () => {
      await fixture.close();
    });

    function command(
      requestId: string, learnerId: string
    ): ReserveSeatCommand {
      return { requestId, learnerId, offeringId: "O-1" };
    }

    it("replaying the same key returns the same reservation ID", async () => {
      const first = await fixture.port.reserve(command("K-1", "L-1"));
      const replay = await fixture.port.reserve(command("K-1", "L-1"));

      expect(first.kind).toBe("RESERVED");
      expect(replay).toEqual(first);
    });

    it("reusing a key for a different payload is rejected", async () => {
      await fixture.port.reserve(command("K-1", "L-1"));

      expect(await fixture.port.reserve(command("K-1", "L-2")))
        .toEqual({ kind: "IDEMPOTENCY_KEY_REUSED" });
    });

    it("two learners racing for the last seat: at most one succeeds",
      async () => {
        const results = await Promise.all([
          fixture.port.reserve(command("K-1", "L-1")),
          fixture.port.reserve(command("K-2", "L-2"))
        ]);

        expect(results.map(x => x.kind).sort())
          .toEqual(["OFFERING_FULL", "RESERVED"]);
      }
    );

    it("never creates a second seat for the same learner", async () => {
      const first = await fixture.port.reserve(command("K-1", "L-1"));
      const second = await fixture.port.reserve(command("K-2", "L-1"));

      expect(first.kind).toBe("RESERVED");
      expect(second.kind).toBe("ALREADY_RESERVED");
      if (first.kind === "RESERVED" &&
          second.kind === "ALREADY_RESERVED") {
        expect(second.reservationId).toBe(first.reservationId);
      }
    });

    it("closed offering returns a distinct business outcome", async () => {
      await fixture.seedOffering({
        id: "O-CLOSED",
        capacity: 2,
        reservedCount: 0,
        isOpen: false
      });
      expect(await fixture.port.reserve({
        requestId: "K-3",
        learnerId: "L-3",
        offeringId: "O-CLOSED"
      })).toEqual({ kind: "OFFERING_CLOSED" });
    });
  });
}
```

This suite is **part** of the contract. `buildFixture` can provision an isolated PostgreSQL schema/test database per test or initialize an alternative adapter with equivalent initial state. Note that `seedOffering` is a **test utility**, not part of the production port.

In real projects, also verify replays of **rejected outcomes** (`FULL`/`CLOSED`) after offering state changes, adapter swaps, or process restarts, and inspect `reservedCount` and reservation rows directly in storage.

### 11.2. Non-Negotiable Contract Scenarios

| Test group | Action | Required observation |
| --- | --- | --- |
| Success | Reserve when 1 seat remains | `RESERVED`, stable ID, accurate count |
| Learner deduplication | New key, same learner/offering | `ALREADY_RESERVED`, count unchanged |
| Replay | Same key/payload after success | Same outcome and existing ID |
| Key misuse | Same key, different payload | `IDEMPOTENCY_KEY_REUSED`, no side effects |
| Rejection | Offering closed, full, missing | Exact outcome code, no reservation added |
| Historical replay | First `FULL`, then capacity added, retry same key | Still `FULL` per R6 |
| Concurrency | 50 requests racing for 1 seat with distinct keys | Exactly 1 `RESERVED`; capacity never exceeded |
| Concurrent replay | 50 simultaneous calls with same key | At most one side effect and consistent outcome |
| Persistence | Restart adapter/database after commit | Replay with same key still returns old outcome |
| Confirmed rollback | Trigger proven rollback | `NOT_COMMITTED`, no reservation |
| Unknown commit | Drop network after sending COMMIT | `OUTCOME_UNKNOWN` or verified outcome; same-key retry does not double-write |
| Corrupt data | Row missing ID or invalid status | `INVALID_ADAPTER_DATA` or specified recovery flow |

**Concurrency, restart, and fault-injection tests must run against real infrastructure or production-like environments.** An in-memory fake in a single event loop can "pass" contention tests while proving nothing across multiple processes/instances.

### 11.3. Testing Operational Errors in the Use Case

To verify the use case **never lies about commit state**, use fake ports that intentionally throw:

```typescript
// tests/ReserveSeatUseCase.test.ts
import { it, expect } from "vitest";
import { ReserveSeatUseCase }
  from "../application/reserve-seat/ReserveSeatUseCase";
import {
  PortFailure,
  type SeatReservationPort
} from "../application/reserve-seat/contracts";

const sample = {
  requestId: "REQ-17",
  offeringId: "O-1",
  learnerId: "L-1"
};

it("when commit is uncertain, input port returns unverified state",
  async () => {
    const uncertain: SeatReservationPort = {
      async reserve() {
        throw new PortFailure("OUTCOME_UNKNOWN");
      }
    };

    const result = await new ReserveSeatUseCase(uncertain)
      .execute(sample);

    expect(result).toEqual({
      kind: "OUTCOME_UNKNOWN",
      requestId: "REQ-17"
    });
  }
);

it("confirmed rollback is never converted into offering full",
  async () => {
    const rolledBack: SeatReservationPort = {
      async reserve() {
        throw new PortFailure("NOT_COMMITTED");
      }
    };

    expect(await new ReserveSeatUseCase(rolledBack)
      .execute(sample)).toEqual({ kind: "SERVICE_UNAVAILABLE" });
  }
);
```

These tests verify **how the application interprets port failures**, not that the SQL adapter correctly distinguishes `ROLLBACK_CONFIRMED` from `COMMIT_UNCERTAIN`. That remains the job of dedicated gateway/driver tests.

## 12. Observability, Time Limits, and Security Are Also Part of the Contract

Not every operational property belongs in source-code interfaces. Yet properties affecting adapter substitutability require **clear acceptance criteria**.

### 12.1. Timeouts and Deadlines

- Specify when the port returns a final outcome, and **whether a deadline covers waiting for a reply or the entire operation**.
- If the use case enforces a 2-second deadline, the adapter must not arbitrarily "pretend failure" after 2 seconds while commit may still be running.
- When an external system supports cancellation, **canceling a call does not guarantee rollback succeeded**. After cancellation, `OUTCOME_UNKNOWN` may still be necessary.
- Add bounded retries with backoff/jitter where appropriate, but only when the contract supports safe replay.
- SLOs such as p95 latency or availability must be agreed **separately from** business outcomes; never treat an SLO as an atomicity guarantee.

### 12.2. Logs, Metrics, and Correlation

Adapters should record sufficient diagnostic data without altering the output port:

- Non-sensitive `requestId` or correlation ID, adapter name, and outcome category;
- Retries, commit-unknown events, and processing duration;
- Counts of optimistic lock conflicts, unique constraint violations, and transaction rollbacks;
- Counts of idempotent replays and key misuse detections;
- Traces spanning input adapter → use case → output adapter.

Never log passwords, auth tokens, connection strings, or unnecessary personal data. When swapping PostgreSQL for an HTTP adapter, preserve **equivalent metric semantics** (e.g., "outcome unknown" still means unverified), even when collection mechanisms differ.

### 12.3. Data Scope and Compatibility

Ports must also clarify:

- ID uniqueness scope per tenant/context.
- Units for `capacity`/`reservedCount` and rules for negative numbers.
- Error formats permitted toward upstream callers.
- Behavior when a new adapter reads data written by an older schema; mapping must be validated and error cleanly if invariants fail.
- Lifecycle of idempotency history: retention duration and replay effects once purged.

**Swapping adapters must not silently change data meaning.** Compatibility must be verified across ports, persistence schemas, API contracts, and failure behaviors.

## 13. Common Mistakes

| Mistake | Why it is dangerous | How to fix it |
| --- | --- | --- |
| Port returns `boolean` for all outcomes | Business rejections and network errors blur together | Use named outcome unions and distinct operational errors |
| `Promise<void>` without stating completion point | Adapter may resolve before commit or before processing | Document exact postconditions on resolve |
| Catching every exception into `OFFERING_FULL` | Database crashes turn into fake "full" rejections | Map driver errors to neutral operational categories |
| Treating every timeout as rollback | May have committed; retry creates a second seat | Use `OUTCOME_UNKNOWN` and idempotency/reconciliation |
| Retrying with a new request ID after disconnect | Easily causes duplicate side effects | Reuse the original request's key and payload |
| Storing idempotency only in RAM | Lost on restart or across instances | Persist decisions durably per contract |
| Non-atomic `count < capacity` check then insert | Race conditions oversell capacity | Transactions/conditional updates and proper constraints |
| New adapter promises `202 Accepted` while old promised `RESERVED` | Reports success before seat is secured | Add verification mechanism or redesign port/use case |
| Exposing `SQLException`/HTTP 429 to domain | Policy couples to technology, hindering swaps | Normalize errors at the boundary |
| Hardcoding HTTP codes inside the use case | Locks use case to one delivery channel | Map protocols in the input adapter |
| Fake tests pass, concluding SQL adapter is equivalent | Fakes hide crashes, locks, transactions, and replica lag | Run shared contract suites and fault injection on real infra |
| Skipping replay of rejection outcomes | Same-key retry could make a new decision | Specify storing and replaying all decided outcomes |
| Overly generic `save(data)` port | Nowhere to state business guarantees | Design operations with explicit semantics and invariants |
| Putting ORM annotations or SDK types in ports | Reverses the Dependency Rule | Use application/domain types; map in adapters |
| Claiming "exactly once" across both broker and DB | Network boundaries have different semantics | Separate DB transactions, outboxes, consumer dedupe, and state honestly |

## 14. Safe Adapter Replacement Workflow

When migrating from a SQL adapter to Redis, an external API, or another persistence mechanism, follow this order:

1. **Lock down the current contract:** list all outcomes and errors, preconditions/postconditions, precedence order, consistency, idempotency, key scope, timeouts, and commit guarantees.
2. **Identify domain invariants:** separate policy invariants (`reservedCount ≤ capacity`) from adapter mechanisms (transactions, unique indexes).
3. **Normalize port types:** leak no ORM exceptions/structures; return discriminated business outcomes and proper operational error codes.
4. **Write contract tests before swapping:** covering happy paths, rejections, concurrency, replays, restarts, and uncertain commits.
5. **Audit candidate adapter limits:** does its API support idempotency? What are its TTL and consistency guarantees? Can final outcomes be verified?
6. **Design error mapping conservatively:** report "not committed" only when proven; otherwise preserve `OUTCOME_UNKNOWN` and provide recovery flows.
7. **Run tests against the real adapter:** test with identical fixtures and seed data; inject failures before, during, and after COMMIT.
8. **Canary or controlled rollout:** monitor seat counts, conflicts, unknown outcomes, latency, and replay rates; never run two uncoordinated writers simultaneously against the same resource.
9. **Maintain recoverability:** ensure you can reconcile request IDs, resolve uncertain transactions, and roll back deployments on discrepancy.
10. **Declare a safe swap only when** the use case's meaning remains unchanged and all guarantees are verified or exceptions explicitly approved.

If a candidate cannot preserve a guarantee the core relies on, that is **a contract/application design change**, not a "non-functional adapter refactor".

### Pre-Merge Review Checklist

| Question | Passing criterion |
| --- | --- |
| Do interface types and semantics match? | Outcome names, payloads, and resolution timing remain intact |
| Are business outcomes separated from operational errors? | No driver error codes inside domain |
| Is commit proven before success? | Transaction design/tests or outcome verification in place |
| Are concurrent writes controlled? | Capacity never exceeded; no duplicate records |
| Are same-request-ID replays supported? | Same input returns historical outcome, no new side effects |
| Is key misuse handled? | Returns `IDEMPOTENCY_KEY_REUSED` |
| Are confirmed rollbacks separated from uncertain commits? | Timeouts never silently treated as failures |
| Are restarts and dropped responses tested? | Data durable, retries do not alter meaning |
| Is the input port free of HTTP/ORM? | Adapters depend inward; application imports no drivers |
| Does the same contract suite run on the new adapter? | Passes behavioral tests, not only fake unit tests |
| Are reconciliation flows and error metrics ready? | Request IDs, unknown outcomes, and discrepancies traceable |
| Are unprovided assumptions stated explicitly? | No unfounded promises of "exactly once" or instant consistency |

## 15. Practice Exercises

**Exercise A — Classifying Outcomes.** A `ChargePaymentPort.charge()` port returns `false` for declined cards, expired PSP sessions, and network drops after sending the request. Propose distinct outcomes/errors, and state when to report "not charged" versus "outcome unknown".

**Exercise B — Designing an Idempotency Contract.** Two `ReserveSeat(requestId="R1", learnerId="L1", offeringId="O1")` calls arrive concurrently; later another call reuses `R1` with `learnerId="L2"`. Describe the outcomes per R4/R5 and the storage requirements to prevent reserving more than one seat.

**Exercise C — Swapping Adapters.** The PostgreSQL adapter resolves `RESERVED` only after commit. A new HTTP provider immediately returns `202 Accepted` upon receiving a request. Analyze why simply swapping implementations fails. Propose two fixes and the input/output port boundaries for each.

**Exercise D — Capacity Under Contention.** One seat remains, and 20 learners reserve concurrently. Write test criteria for `RESERVED` count, `OFFERING_FULL` count, and `reservedCount` state. Why is `SELECT count` followed by `INSERT` insufficient?

**Exercise E — Timeout with Uncertain Commit.** Simulate an adapter finishing COMMIT while the application never receives the response. Write the same-`requestId` retry scenario, how the application informs the user, and how to verify no second seat is created.

**Exercise F — Query Port Contracts.** Design `GetSeatAvailabilityPort` backed by a read replica. If the replica lags by a few seconds, what must the contract state? Why can a query result showing "1 seat left" never be used as final proof to confirm a reservation?

**Exercise G — Extending the Use Case.** After reserving a seat, `SeatReserved` must be published to a broker. Propose an outbox, delivery guarantees, and consumer deduplication tests; distinguish this from the DB reservation transaction.

### Self-Check Questions

1. Why can two adapters sharing the same TypeScript interface still fail to be interchangeable?
2. How does "offering full" differ from `OUTCOME_UNKNOWN`?
3. When is an adapter permitted to report `NOT_COMMITTED`?
4. Why must same-key/same-input replays return the historical outcome even after capacity changes?
5. In Clean Architecture, who owns the output port contract and who chooses how atomicity is implemented?
6. Why may the HTTP adapter return 409 while the use case must not import status 409?
7. What do contract tests add beyond unit tests using fakes?
8. When should you **change the port and use case** instead of forcing an adapter to pretend compatibility?

## 16. Conclusion

A port genuinely protects Clean Architecture only when **its contract covers failure behavior and guarantee boundaries**: what counts as a business outcome, what is committed, what is unknown, when retries are allowed, how duplicates are prevented, and what must hold under concurrent access. **Function signatures are the surface; semantics are the promise to the use case.**

When output ports express capabilities in domain language and specify **atomicity, idempotency, consistency, and error semantics**, SQL/Redis/HTTP adapters can be verified against **the same contract test suite** rather than relying solely on compilation. Input ports translate those decisions into outcomes callers understand without misrepresenting when success occurred. Combined with the **Dependency Rule, composition roots, and dependency tests**, this lets you swap technical mechanisms without silently altering business policy.
