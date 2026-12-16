# Keeping the Same Transaction Context Across Adapters Participating in a Unit of Work

In Clean Architecture, a **unit of work** (UoW) often needs to modify multiple pieces of data **as a single business decision**. For example, the operation to **confirm a class enrollment** must simultaneously increment the taken seat count, change the enrollment status to `CONFIRMED`, and write an event to the outbox table. If only the first two steps succeed, the learner may be counted toward a seat without having a valid enrollment; if only the status write succeeds, the class may exceed capacity; if the outbox write is missing, notifications or downstream synchronization may be skipped.

All three operations may be implemented by **three different output adapters**. In that case, the crucial requirement is not "whether each repository uses a transaction," but **whether all operations belonging to the same unit of work truly participate in a single transaction context**. For a relational database, this usually means **the same transaction on the same connection/transaction client**, begun, committed, or rolled back **once at the UoW boundary**.

If `EnrollmentRepository` opens and commits its own transaction, and then `CapacityRepository` opens another transaction, having separate `BEGIN/COMMIT` blocks in both **does not** create a shared transaction. A failure at the final step can leave the business state half-finished.

This lesson is part of the **Transactions** chapter of the Clean Architecture module. The goal is to design **transaction boundaries, Units of Work, output ports, and cooperating adapters** according to the Dependency Rule: the use case states which changes must be atomic; infrastructure decides how to manage connections, transactions, isolation, and rollback; the composition root wires the implementations. Learners will distinguish transaction contexts from request contexts, understand bugs caused by mixing multiple databases/sessions, design UoW callbacks with **explicit commit/rollback decisions**, test concurrency, and recognize boundaries when communicating with external services.

## 1. What Does "Same Transaction Context" Mean?

For a typical SQL transaction, the required context includes at least:

- **An active connection or transaction handle:** statements from multiple adapters must execute using a handle **already participating in the same transaction**.
- **Lifecycle boundary:** when the transaction begins, commits, rolls back, and releases resources.
- **Isolation, timeout, and locking policy:** decisions affecting data visibility and concurrency control.
- **Unit-of-work identity:** which operations belong to the same business decision and which are independent.
- **Error rules:** when rollback is certain, when commit occurred, and when **the commit outcome is unknown**.

You can visualize it as:

```text
One Place/Confirm use case
    |
    +-- UnitOfWork.run(callback)
          |
          +-- BEGIN on transaction client T
          |
          +-- Enrollment adapter  ----          +-- Capacity adapter    -----+----> SAME client T / transaction T
          +-- Outbox adapter      ----/
          |
          +-- COMMIT or ROLLBACK exactly once
```

**Transaction context is not synonymous** with:

| Concept | Purpose | Why It Does Not Replace a Transaction Context |
| --- | --- | --- |
| HTTP request context | Auth, headers, locale, request lifecycle | Multiple connections can be opened within a single HTTP request |
| Correlation/trace ID | Tracing the execution path | Sharing a trace ID does not force statements to commit together |
| Idempotency key | Distinguishing repeated commands and preventing duplicate side effects | Does not by itself create atomicity between two tables |
| Domain aggregate | Invariant boundary and domain behavior | Does not automatically open or commit a physical transaction |
| A repository instance | Encapsulating read/write capabilities | A repository can request a new connection on every method call |
| A DI scope/request | Sharing objects across an application lifecycle | A DI scope does not guarantee an open transaction is held |
| A `BEGIN` call | Starting a transaction **on one connection** | Another adapter using a different connection will not automatically join it |
| A Unit of Work abstraction | Defining the transaction boundary for policies | Only meaningful when the implementation ensures every adapter participates properly |

**Technical statement to remember:** in PostgreSQL via a driver like `pg`, calling `BEGIN` on one `PoolClient` **does not** cause queries sent via `pool.query(...)` in another adapter to join that transaction automatically.

## 2. Why "Each Adapter Manages Its Own Transaction" Is Usually Wrong

Suppose the code has three classes:

```typescript
// COUNTEREXAMPLE: each method commits on its own
class EnrollmentRepository {
  async markConfirmed(id: string): Promise<void> {
    await this.db.transaction(async tx => {
      await tx.updateEnrollment(id, "CONFIRMED");
    });
  }
}

class CapacityRepository {
  async claimSeat(offeringId: string): Promise<void> {
    await this.db.transaction(async tx => {
      await tx.incrementReservedCount(offeringId);
    });
  }
}

class EventRepository {
  async addOutbox(event: object): Promise<void> {
    await this.db.transaction(async tx => {
      await tx.insertOutbox(event);
    });
  }
}
```

An interactor calls these methods sequentially:

```typescript
await capacity.claimSeat(offeringId);         // COMMIT A
await enrollments.markConfirmed(enrollmentId); // COMMIT B
await events.addOutbox(event);                 // COMMIT C?
```

If `COMMIT C` fails, A and B have already happened; **A and B cannot be rolled back with a new `ROLLBACK`**. If `COMMIT B` fails, capacity was incremented yet the enrollment is not confirmed. Under concurrency, an `incrementReservedCount` without an atomic conditional check can also oversell seats.

### Failure Timeline

```mermaid
sequenceDiagram
    participant UC as ConfirmEnrollment
    participant CAP as CapacityAdapter
    participant ENR as EnrollmentAdapter
    participant OUT as OutboxAdapter
    UC->>CAP: claimSeat()
    CAP->>CAP: BEGIN A / UPDATE / COMMIT A
    CAP-->>UC: OK
    UC->>ENR: markConfirmed()
    ENR->>ENR: BEGIN B / UPDATE / COMMIT B
    ENR-->>UC: OK
    UC->>OUT: enqueue(EnrollmentConfirmed)
    OUT--xUC: Error before COMMIT C
    Note over UC,OUT: A and B already committed; rolling back C does not undo A/B
```

**This is a transaction boundary design flaw**, not merely a missing `try/catch`. A use case that knows "these things must go together" needs a mechanism to require adapters to participate in the **same** unit of work.

## 3. Deriving Transaction Boundaries from Business Invariants

The running example is **confirming an enrollment for a class offering**. The following rules are **illustrative assumptions**:

**R1.** Only an enrollment in the `PENDING` state may transition to `CONFIRMED`. `CANCELLED` must not be confirmed directly.

**R2.** The class offering must be open and have seats available. `confirmed_count` must never exceed `capacity`, even when multiple requests run concurrently.

**R3.** An enrollment already in `CONFIRMED` must not claim an additional seat or record an additional event on repeated calls.

**R4.** The three changes—**incrementing `confirmed_count`**, **writing `Enrollment.status = CONFIRMED`**, and **inserting the outbox event**—must **commit together or roll back together**.

**R5.** The use case reports `CONFIRMED` only after commit has been confirmed. If the connection drops while sending `COMMIT`, it must not assert failure or success on its own.

**R6.** Sending external emails/messages is **not** part of the SQL transaction; only the **outbox record** is written in the same transaction. The publisher runs separately and may redeliver, so consumers need idempotency if required.

**R7.** Other write paths modifying capacity or enrollment status must protect the same invariants; keeping a transaction in one use case is insufficient if another task bypasses the rules.

From this we can describe:

| Step | Inner Port Needed | Required Guarantee |
| --- | --- | --- |
| Load enrollment to decide | `Enrollments.loadForConfirmation(id)` | State remains stable until end of transaction or equivalent conflict detection exists |
| Check/claim one seat | `OfferingCapacity.tryClaimSeat(offeringId)` | Atomic, never exceeds `capacity`, only when offering is open |
| Persist enrollment status | `Enrollments.saveConfirmed(enrollment)` | Does not overwrite newer status/version; runs in same transaction |
| Record event to publish | `EnrollmentOutbox.append(event)` | Written in the same database transaction |
| Finish unit of work | `EnrollmentUnitOfWork.run(work)` | **One** commit/rollback wrapping the steps above |

If you only transition `Enrollment` status without touching other data, a single atomic repository operation may suffice. **Not every use case needs a complex UoW abstraction.** Here, a UoW is useful because **multiple output adapters must honor a single transaction boundary together**.

## 4. Architecture: Policy Defines "Together," Infrastructure Decides "How"

```mermaid
flowchart TD
    Actor["Staff / input adapter"] --> UC["ConfirmEnrollment use case"]
    UC --> UOW["EnrollmentUnitOfWork (application port)"]
    UC --> Domain["Enrollment (domain)"]
    UOW --> Scope["EnrollmentTxScope (application contracts)"]
    Scope --> EnPort["EnrollmentPort"]
    Scope --> CapPort["OfferingCapacityPort"]
    Scope --> OutPort["EnrollmentOutboxPort"]
    PgUOW["PgEnrollmentUnitOfWork (infrastructure)"] --> UOW
    PgUOW --> EnImpl["PgEnrollmentAdapter"]
    PgUOW --> CapImpl["PgCapacityAdapter"]
    PgUOW --> OutImpl["PgOutboxAdapter"]
    EnImpl --> EnPort
    CapImpl --> CapPort
    OutImpl --> OutPort
    PgUOW --> DbClient["ONE PostgreSQL PoolClient"]
    EnImpl --> DbClient
    CapImpl --> DbClient
    OutImpl --> DbClient
    DbClient --> Db[("One database transaction")]
    Root["Composition root"] --> PgUOW
    Root --> UC
```

In this diagram, adapters implementing ports represent **dependency inversion**. The `EnrollmentUnitOfWork` contract and scope ports belong to the application layer; `PgEnrollmentUnitOfWork`, `PgEnrollmentAdapter`, and `PoolClient` are outer-ring details.

How dependencies are wired:

- The use case **does not** import `pg`, `Prisma.TransactionClient`, `EntityManager`, or an ORM's `TransactionScope`.
- Output ports do not need to return raw connections to the use case.
- Infrastructure can construct **three separate adapters** while injecting **the same transaction client** into the constructors of all three.
- The composition root selects `PgEnrollmentUnitOfWork` and injects it into the use case.
- When switching databases, replace the implementations and contract tests; **the meaning of R1–R7 remains unchanged** if the replacement adapters are truly equivalent.

An alternative is a `UnitOfWork` port exposing a single atomic behavior spanning the whole use case without revealing a scope. The **callback receiving transaction-scoped ports** approach is chosen here because it makes clear which adapters participate, is easy to test, and avoids hiding transaction state in global variables.

## 5. Distinguishing Unit of Work, Repository Transactions, and Transaction Managers

These concepts are related but distinct:

| Concept | Role | Example |
| --- | --- | --- |
| **Unit of Work at application boundary** | Declares that a group of operations requires one unified commit/rollback outcome | `EnrollmentUnitOfWork.run(...)` |
| **Transaction manager in infrastructure** | Acquires connection, begins/commits/rolls back, handles isolation/errors | `PgEnrollmentUnitOfWork` using `PoolClient` |
| **Transaction-scoped repository/gateway** | Executes each capability through **the same transaction handle** | `PgEnrollmentAdapter(client)` |
| **Domain aggregate** | Protects state transitions inside the object | `enrollment.confirm()` |
| **Outbox port/adapter** | Records events to be emitted **inside the DB transaction** | `outbox.append(...)` |
| **Message publisher** | Reads outbox and sends events after commit | Separate dispatcher/worker |
| **Composition root** | Connects use case to UoW implementation | `new ConfirmEnrollment(pgUow, clock, ids)` |

**Do not let each repository commit on its own.** A repository can participate in an outer transaction, or own an entire **independent operation** if designed that way. But when it is only one member of a shared UoW, commit authority must belong to the **shared transaction boundary**, not to each adapter method.

### Guarantee Level and Scope

In this example, enrollments, capacity, and outbox **reside in the same PostgreSQL database**. We do not claim that any three arbitrary adapters can join a single transaction if they access **three independent databases or services**. The distributed case requires a different contract, which will be analyzed separately later.

## 6. Domain Model Knows Nothing About Transaction Handles

TypeScript example; code blocks in this lesson represent **separate files**. The domain imports no SQL drivers, ORM annotations, or transaction contexts.

```typescript
// domain/enrollments/Enrollment.ts

export type EnrollmentStatus =
  | "PENDING"
  | "CONFIRMED"
  | "CANCELLED";

export type EnrollmentState = Readonly<{
  id: string;
  offeringId: string;
  learnerId: string;
  version: number;
  status: EnrollmentStatus;
}>;

export class InvalidEnrollmentState extends Error {
  constructor(public readonly reason: string) {
    super(reason);
    this.name = "InvalidEnrollmentState";
  }
}

export class Enrollment {
  private constructor(
    public readonly id: string,
    public readonly offeringId: string,
    public readonly learnerId: string,
    public readonly version: number,
    private currentStatus: EnrollmentStatus
  ) {}

  static rehydrate(state: EnrollmentState): Enrollment {
    if (!state ||
        !state.id?.trim() ||
        !state.offeringId?.trim() ||
        !state.learnerId?.trim() ||
        !Number.isSafeInteger(state.version) ||
        state.version < 0 ||
        !["PENDING", "CONFIRMED", "CANCELLED"]
          .includes(state.status)) {
      throw new InvalidEnrollmentState("INVALID_ENROLLMENT_STATE");
    }

    return new Enrollment(
      state.id,
      state.offeringId,
      state.learnerId,
      state.version,
      state.status
    );
  }

  get status(): EnrollmentStatus {
    return this.currentStatus;
  }

  confirm(): void {
    if (this.currentStatus !== "PENDING") {
      throw new InvalidEnrollmentState("ONLY_PENDING_CAN_CONFIRM");
    }
    this.currentStatus = "CONFIRMED";
  }
}
```

`confirm()` protects **state transition rules**; it does not execute `UPDATE` or open a transaction. `version` is retained from the snapshot so the adapter can check optimistic concurrency. The `rehydrate` factory does not emit a new domain event merely because a record was loaded; the event is created when the **confirmation action actually occurs**, then saved to the outbox inside the UoW.

If the domain needs more invariants, such as requiring the learner to have passed prerequisites, policies can live in a domain service or use case. That does not change the principle that **commit mechanics belong to infrastructure**.

## 7. Application Contract: Transaction Scope and Commit/Rollback Decisions

An API like `run(callback)` sounds simple, yet hides a trap: **the callback can return a business rejection without throwing an exception**. If the runner defaults to "callback resolves = commit," changes made before returning the rejection may be committed unintentionally.

We explicitly define the callback result:

- `COMMIT`: the actor satisfied postconditions and all operations succeeded; the runner must commit before returning the result outside.
- `ROLLBACK`: the use case decided **not to apply** changes; the runner rolls back and returns a business outcome such as `CAPACITY_UNAVAILABLE`.
- Callback throws an exception: the runner rolls back if `COMMIT` has not been sent, then propagates the error to the error boundary.
- `COMMIT` outcome cannot be verified: return an **outcome unknown** error type, claiming neither certain success nor certain failure.

### 7.1. Ports Participating in the Same Scope

```typescript
// application/enrollments/EnrollmentUnitOfWork.ts
import type { Enrollment }
  from "../../domain/enrollments/Enrollment";

export interface EnrollmentPort {
  // State used for decision must be protected until end of UoW,
  // via row lock or an equivalent mechanism.
  loadForConfirmation(
    enrollmentId: string
  ): Promise<Enrollment | null>;

  // Saves only CONFIRMED status while version still matches.
  // Resolving means the operation completed INSIDE the transaction;
  // it does NOT yet mean the overall transaction committed.
  saveConfirmed(enrollment: Enrollment): Promise<number>;
}

export interface OfferingCapacityPort {
  // Atomic: claims only when offering is open and confirmed < capacity.
  // Does not change counter if no seat is available.
  tryClaimSeat(offeringId: string): Promise<"CLAIMED" | "UNAVAILABLE">;
}

export type EnrollmentConfirmedEvent = Readonly<{
  eventId: string;
  enrollmentId: string;
  offeringId: string;
  occurredAtEpochMs: number;
}>;

export interface EnrollmentOutboxPort {
  // Writes outbox record in the SAME current transaction.
  append(event: EnrollmentConfirmedEvent): Promise<void>;
}

export type EnrollmentTxScope = Readonly<{
  enrollments: EnrollmentPort;
  capacity: OfferingCapacityPort;
  outbox: EnrollmentOutboxPort;
}>;

export type TransactionDecision<T> =
  | { action: "COMMIT"; value: T }
  | { action: "ROLLBACK"; value: T };

export function commit<T>(value: T): TransactionDecision<T> {
  return { action: "COMMIT", value };
}

export function rollback<T>(value: T): TransactionDecision<T> {
  return { action: "ROLLBACK", value };
}

export class TransactionOutcomeUnknown extends Error {
  constructor() {
    super("TRANSACTION_OUTCOME_UNKNOWN");
    this.name = "TransactionOutcomeUnknown";
  }
}

export interface EnrollmentUnitOfWork {
  run<T>(
    work: (
      scope: EnrollmentTxScope
    ) => Promise<TransactionDecision<T>>
  ): Promise<T>;
}
```

**Crucial semantics:** `saveConfirmed()` resolving only confirms the statement inside the transaction ran successfully; `run()` resolving after the `COMMIT` branch is what can promise **the entire unit of work committed**. Never confuse local adapter success with overall UoW success.

In an application with many use cases, a more general `UnitOfWork` with specialized scopes may be defined. What must be avoided is a "super-interface" forcing every use case to depend on dozens of unrelated repositories. Design around **the set of capabilities the use case actually needs**.

### 7.2. Why Should Scope Live Only Inside the Callback?

```typescript
// RIGHT: scoped adapters are used only inside the callback
await uow.run(async scope => {
  const enrollment = await scope.enrollments
    .loadForConfirmation(enrollmentId);
  // ...
  return commit({ kind: "DONE" as const });
});

// WRONG: keeping a scoped adapter reference to call AFTER the transaction ends
let leaked: EnrollmentTxScope | undefined;
await uow.run(async scope => {
  leaked = scope;
  return commit("done");
});
await leaked!.capacity.tryClaimSeat(offeringId); // transaction already closed
```

TypeScript only checks types; it **does not enforce lifetimes**. Infrastructure can add runtime guards rejecting adapter calls once the transaction ends, yet the key design rule remains **never return or persist the scope** outside the callback. Do not schedule background tasks or `setTimeout` callbacks using a client borrowed from the UoW after the callback completes.

## 8. Use Case Orchestrating Three Adapters in One Unit of Work

Application result:

```typescript
// application/enrollments/ConfirmEnrollment.ts
import { InvalidEnrollmentState }
  from "../../domain/enrollments/Enrollment";
import {
  type EnrollmentUnitOfWork,
  type TransactionDecision,
  TransactionOutcomeUnknown,
  commit,
  rollback
} from "./EnrollmentUnitOfWork";

export type ConfirmationResult =
  | { kind: "CONFIRMED"; enrollmentId: string; newVersion: number }
  | { kind: "ALREADY_CONFIRMED"; enrollmentId: string }
  | { kind: "NOT_FOUND" }
  | { kind: "NOT_PENDING" }
  | { kind: "CAPACITY_UNAVAILABLE" }
  | { kind: "INVALID_INPUT" }
  | { kind: "OUTCOME_UNKNOWN"; enrollmentId: string };

export interface EnrollmentEventIdGenerator {
  nextId(): string;
}

export interface Clock {
  nowEpochMs(): number;
}

export class ConfirmEnrollment {
  constructor(
    private readonly uow: EnrollmentUnitOfWork,
    private readonly ids: EnrollmentEventIdGenerator,
    private readonly clock: Clock
  ) {}

  async execute(input: {
    enrollmentId: string;
  }): Promise<ConfirmationResult> {
    if (!input.enrollmentId?.trim()) {
      return { kind: "INVALID_INPUT" };
    }

    try {
      return await this.uow.run(async scope => {
        const enrollment = await scope.enrollments
          .loadForConfirmation(input.enrollmentId);

        if (!enrollment) {
          return rollback({ kind: "NOT_FOUND" } as ConfirmationResult);
        }

        if (enrollment.status === "CONFIRMED") {
          // Repeated calls must not increment capacity again.
          return rollback({
            kind: "ALREADY_CONFIRMED",
            enrollmentId: enrollment.id
          } as ConfirmationResult);
        }

        if (enrollment.status !== "PENDING") {
          return rollback({ kind: "NOT_PENDING" } as ConfirmationResult);
        }

        // Domain rule allows only PENDING -> CONFIRMED.
        enrollment.confirm();

        // Claim, save, and outbox must all use the same transaction.
        const claim = await scope.capacity.tryClaimSeat(
          enrollment.offeringId
        );
        if (claim === "UNAVAILABLE") {
          return rollback({
            kind: "CAPACITY_UNAVAILABLE"
          } as ConfirmationResult);
        }

        const newVersion = await scope.enrollments
          .saveConfirmed(enrollment);

        await scope.outbox.append({
          eventId: this.ids.nextId(),
          enrollmentId: enrollment.id,
          offeringId: enrollment.offeringId,
          occurredAtEpochMs: this.clock.nowEpochMs()
        });

        return commit({
          kind: "CONFIRMED",
          enrollmentId: enrollment.id,
          newVersion
        } as ConfirmationResult);
      });
    } catch (error: unknown) {
      if (error instanceof TransactionOutcomeUnknown) {
        return {
          kind: "OUTCOME_UNKNOWN",
          enrollmentId: input.enrollmentId
        };
      }

      if (error instanceof InvalidEnrollmentState) {
        // Unexpected state/invariant error after rehydrate:
        // do not claim a controlled business rejection.
        throw error;
      }

      throw error; // Error boundary handles unclassified errors.
    }
  }
}
```

**Note:** staff authentication and authorization checks are omitted from this example to focus on transactions. In a real system, the input boundary must receive a trusted identity and the use case/policy must verify appropriate permissions **before writing**; sharing a transaction never excuses skipping authorization.

### 8.1. Why Return `ROLLBACK` When "No Seats Remain"?

We already called `enrollment.confirm()` on the in-memory object and then attempted `capacity.tryClaimSeat()`. If no seats remain, the UoW must **roll back any database changes**, and the scoped object is discarded. In this example, the `UNAVAILABLE` branch may not have emitted a write yet; even so, `ROLLBACK` is an explicit commitment that **partial effects will not be accepted** if the team later adds audit writes or reservations before checking the outcome.

If the callback returned `{ kind: "CAPACITY_UNAVAILABLE" }` and the runner committed whenever the callback resolved, an internal change in step ordering could turn a business error into **committed data changes**. A discriminated decision makes the boundary explicit and easy to test.

### 8.2. What Happens When the Outbox Fails?

If `append()` throws an exception **before COMMIT**:

- The UoW rolls back the capacity claim and the enrollment update.
- `CONFIRMED` cannot occur without an outbox record per R4.
- The error must be handled by the error boundary; do not convert it into `CAPACITY_UNAVAILABLE`.
- If rollback or the connection encounters an issue, the runner must classify based on **evidence of whether COMMIT was sent**, rather than guessing from arbitrary exception types.

If the outbox write succeeded yet `COMMIT` was not confirmed due to network loss, the outcome is **`OUTCOME_UNKNOWN`**. All three records may have committed; do not blindly rerun the writes in a new transaction without an appropriate idempotency/reconciliation strategy.

## 9. Infrastructure: One `PoolClient` for All Adapters

With Node.js and the `pg` driver, a `Pool` manages multiple connections. Since a transaction is bound to **a single connection**, when starting a UoW we must acquire **one `PoolClient`**, issue `BEGIN` on it, and pass **that exact client** to all participating adapters.

### 9.1. Transaction Runner Owns Lifecycle Exclusively

```typescript
// adapters/postgres/PgEnrollmentUnitOfWork.ts
import type { Pool, PoolClient } from "pg";
import {
  type EnrollmentUnitOfWork,
  type EnrollmentTxScope,
  type TransactionDecision,
  TransactionOutcomeUnknown
} from "../../application/enrollments/EnrollmentUnitOfWork";
import { PgEnrollmentAdapter } from "./PgEnrollmentAdapter";
import { PgCapacityAdapter } from "./PgCapacityAdapter";
import { PgOutboxAdapter } from "./PgOutboxAdapter";

export class PgEnrollmentUnitOfWork
  implements EnrollmentUnitOfWork {

  constructor(private readonly pool: Pool) {}

  async run<T>(
    work: (
      scope: EnrollmentTxScope
    ) => Promise<TransactionDecision<T>>
  ): Promise<T> {
    // ONE acquire -> ONE connection for all adapters.
    const client: PoolClient = await this.pool.connect();
    let phase:
      | "NEW"
      | "ACTIVE"
      | "COMMIT_SENT"
      | "FINISHED" = "NEW";
    let discardConnection = false;

    try {
      await client.query("BEGIN");
      phase = "ACTIVE";

      // All adapters use the EXACT SAME client instance.
      const scope: EnrollmentTxScope = {
        enrollments: new PgEnrollmentAdapter(client),
        capacity: new PgCapacityAdapter(client),
        outbox: new PgOutboxAdapter(client)
      };

      const decision = await work(scope);

      if (decision.action === "ROLLBACK") {
        await client.query("ROLLBACK");
        phase = "FINISHED";
        return decision.value;
      }

      // Once sending COMMIT has begun, connection errors may
      // make the outcome unverifiable.
      phase = "COMMIT_SENT";
      await client.query("COMMIT");
      phase = "FINISHED";
      return decision.value;
    } catch (error: unknown) {
      if (phase === "COMMIT_SENT") {
        discardConnection = true;
        // Conservative classification; real drivers may have evidence
        // for certain guaranteed rollbacks (e.g., serialization).
        throw new TransactionOutcomeUnknown();
      }

      if (phase === "ACTIVE") {
        try {
          await client.query("ROLLBACK");
        } catch {
          discardConnection = true;
          // Do not hide original error while discarding a connection
          // whose transaction state is no longer trustworthy.
        }
      }
      throw error;
    } finally {
      client.release(discardConnection);
    }
  }
}
```

**Read the code semantics carefully:**

- `BEGIN`/`COMMIT`/`ROLLBACK` **exist only in the UoW runner**; individual repositories must never call `BEGIN` or `COMMIT` themselves.
- `new PgEnrollmentAdapter(client)`, `new PgCapacityAdapter(client)`, and `new PgOutboxAdapter(client)` are instantiated for the **same transaction**.
- If the callback returns `ROLLBACK`, the runner calls `ROLLBACK` **before returning the business result**.
- If the callback returns `COMMIT`, the runner **returns `value` only after `COMMIT` resolves successfully**.
- If the callback throws while `phase === "ACTIVE"`, the runner attempts rollback. A connection whose rollback fails is discarded rather than reused.
- Errors after preparing/sending `COMMIT` are **conservatively classified as outcome unknown**, because the DB may have processed the command even though the client lost the response.

This is **illustrative code**. A production implementation must set deadlines, configure isolation, distinguish SQLSTATE/driver errors, guard against broken connection states, log/trace, and handle pool acquisition failures. If the driver definitively confirms that `COMMIT` was rejected/rolled back, the system can classify more precisely instead of always reporting unknown. **Never assume every exception from `COMMIT` means rollback.**

### 9.2. Adapter Loading/Writing Enrollments via the Received Transaction Client

```typescript
// adapters/postgres/PgEnrollmentAdapter.ts
import type { PoolClient } from "pg";
import { Enrollment }
  from "../../domain/enrollments/Enrollment";
import type { EnrollmentPort }
  from "../../application/enrollments/EnrollmentUnitOfWork";

type EnrollmentRow = {
  enrollment_id: string;
  offering_id: string;
  learner_id: string;
  status_code: "PENDING" | "CONFIRMED" | "CANCELLED";
  version: string | number;
};

function checkedVersion(raw: string | number): number {
  const value = Number(raw);
  if (!Number.isSafeInteger(value) || value < 0) {
    throw new Error("INVALID_STORED_VERSION");
  }
  return value;
}

export class PgEnrollmentAdapter implements EnrollmentPort {
  constructor(private readonly client: PoolClient) {}

  async loadForConfirmation(id: string): Promise<Enrollment | null> {
    // FOR UPDATE protects the state decision for an enrollment
    // against writers following the same convention.
    const data = await this.client.query<EnrollmentRow>(
      "SELECT enrollment_id, offering_id, learner_id, " +
      "status_code, version FROM enrollments " +
      "WHERE enrollment_id = $1 FOR UPDATE",
      [id]
    );

    const row = data.rows[0];
    if (!row) return null;

    return Enrollment.rehydrate({
      id: row.enrollment_id,
      offeringId: row.offering_id,
      learnerId: row.learner_id,
      version: checkedVersion(row.version),
      status: row.status_code
    });
  }

  async saveConfirmed(enrollment: Enrollment): Promise<number> {
    if (enrollment.status !== "CONFIRMED") {
      throw new Error("ENROLLMENT_NOT_CONFIRMED_IN_DOMAIN");
    }

    const result = await this.client.query<{ version: string | number }>(
      "UPDATE enrollments SET status_code = 'CONFIRMED', " +
      "version = version + 1 " +
      "WHERE enrollment_id = $1 " +
      "AND version = $2 AND status_code = 'PENDING' " +
      "RETURNING version",
      [enrollment.id, enrollment.version]
    );

    const row = result.rows[0];
    if (!row) {
      // Could be a writer bypassing the lock/version contract.
      // Do NOT commit the staged capacity increment.
      throw new Error("ENROLLMENT_CONCURRENT_WRITE_CONFLICT");
    }
    return checkedVersion(row.version);
  }
}
```

Here `status_code` is stored using the same values as the domain enum for simplicity. If the schema uses `P/C/X` or ORM entities, an **adapter mapper** must decode and validate them without bringing row types into the domain.

`FOR UPDATE` fits the PostgreSQL example and should be considered alongside isolation and lock ordering; the port only promises **a race-free confirmation decision**, without requiring every database to use this exact SQL statement. When `saveConfirmed` is called, `UPDATE` runs **inside the UoW's transaction** and does not commit on its own.

### 9.3. Capacity Adapter Updating Atomically Without Overselling

```typescript
// adapters/postgres/PgCapacityAdapter.ts
import type { PoolClient } from "pg";
import type { OfferingCapacityPort }
  from "../../application/enrollments/EnrollmentUnitOfWork";

export class PgCapacityAdapter implements OfferingCapacityPort {
  constructor(private readonly client: PoolClient) {}

  async tryClaimSeat(
    offeringId: string
  ): Promise<"CLAIMED" | "UNAVAILABLE"> {
    const result = await this.client.query<{ offering_id: string }>(
      "UPDATE course_offerings " +
      "SET confirmed_count = confirmed_count + 1 " +
      "WHERE offering_id = $1 AND is_open = TRUE " +
      "AND confirmed_count < capacity " +
      "RETURNING offering_id",
      [offeringId]
    );

    return result.rows[0] ? "CLAIMED" : "UNAVAILABLE";
  }
}
```

`UPDATE ... WHERE confirmed_count < capacity` ensures **a change succeeds only if seats remain at write time**, rather than two requests both reading "one seat left" and both incrementing. With proper table design and locking, PostgreSQL locks/evaluates the predicate during the update, preventing exceeding `capacity` under the statement's rules.

`UNAVAILABLE` in this example **intentionally groups** missing, closed, and full offerings. If business requirements need distinct reasons, the port must express them and the adapter must verify each reason inside the same transaction; **do not assume 0 updated rows always means "FULL"**.

### 9.4. Outbox Adapter Writes to DB Only, Not Yet Over the Network

```typescript
// adapters/postgres/PgOutboxAdapter.ts
import type { PoolClient } from "pg";
import type {
  EnrollmentOutboxPort,
  EnrollmentConfirmedEvent
} from "../../application/enrollments/EnrollmentUnitOfWork";

export class PgOutboxAdapter implements EnrollmentOutboxPort {
  constructor(private readonly client: PoolClient) {}

  async append(event: EnrollmentConfirmedEvent): Promise<void> {
    await this.client.query(
      "INSERT INTO outbox_events " +
      "(event_id, aggregate_id, event_type, payload_json) " +
      "VALUES ($1, $2, $3, $4::jsonb)",
      [
        event.eventId,
        event.enrollmentId,
        "EnrollmentConfirmed",
        JSON.stringify(event)
      ]
    );
  }
}
```

The same client is shared across all three adapters, so when the outbox insert throws, the runner rolls back both the capacity increment and the enrollment update. The event is only **queued for emission** (outbox record), with no guarantee yet that an email or broker consumer has received it.

### 9.5. Composition Root Wiring Components

```typescript
// bootstrap/buildConfirmEnrollment.ts
import type { Pool } from "pg";
import { PgEnrollmentUnitOfWork }
  from "../adapters/postgres/PgEnrollmentUnitOfWork";
import {
  ConfirmEnrollment,
  type Clock,
  type EnrollmentEventIdGenerator
} from "../application/enrollments/ConfirmEnrollment";

export function buildConfirmEnrollment(deps: {
  pool: Pool;
  clock: Clock;
  eventIds: EnrollmentEventIdGenerator;
}): ConfirmEnrollment {
  const uow = new PgEnrollmentUnitOfWork(deps.pool);

  return new ConfirmEnrollment(
    uow,
    deps.eventIds,
    deps.clock
  );
}
```

Only the **composition root** and infrastructure import `pg`. Use cases, domain, and output ports need not care whether you use PostgreSQL, SQLite, JPA, or which web framework. This is the link to the **Dependency Rule**: policy depends on its own abstractions, not on drivers.

## 10. "Same Connection" Still Requires Proper Boundary Discipline

Sharing a client is essential in the PostgreSQL example, yet **insufficient** if adapters misuse boundaries.

### 10.1. Never Acquire a New Connection Inside an Adapter

```typescript
// WRONG: a query escapes the UoW's transaction
class BadPgCapacityAdapter {
  constructor(private readonly pool: Pool) {}

  async claimSeat(id: string): Promise<void> {
    await this.pool.query(
      "UPDATE course_offerings SET confirmed_count = " +
      "confirmed_count + 1 WHERE offering_id = $1",
      [id]
    );
  }
}
```

Even when `PgEnrollmentUnitOfWork` has opened `BEGIN`, calling `pool.query` may borrow **another connection** and auto-commit. When the main transaction rolls back, the out-of-band capacity increment remains.

**Right approach:** transaction-scoped adapters receive the UoW's `PoolClient`; do not inject the global `Pool` into methods participating in a transaction. Sharing the same `Pool` object to create clients **does not** mean operations share a transaction.

### 10.2. Never Open Independent Nested Transactions

If `PgCapacityAdapter` calls `BEGIN`/`COMMIT` on another client, that is an independent transaction. Trying to call `BEGIN` inside an already-open transaction on the same client has DB/driver-dependent semantics and should not be treated as an independent nested transaction.

When a rollback point inside a transaction is genuinely needed, SQL `SAVEPOINT` can support partial rollback **without ending the outer transaction**, though it requires explicit API/contracts for errors and savepoint ownership. **A savepoint does not allow an adapter to independently commit part of the changes** within the same transaction.

### 10.3. Never Let Scope Escape the Callback

`EnrollmentTxScope` is valid only for the lifetime of `run`. If a controller stores the scope in a session, calls it after the pool returns the connection, or hands it to a background job, risks include:

- Queries running after the transaction has closed;
- Queries running on a connection already reassigned to another request;
- "Transaction already closed" errors or side effects occurring outside any transaction;
- Tests behaving differently from production due to connection reuse differences.

In production implementations, you can add lifetime tokens and check an **active flag** before each adapter operation; most importantly, **architecture must prevent scoped references from escaping**.

### 10.4. Do Not Randomly Use `Promise.all` on the Same Transaction Client

```typescript
// Not a safe default pattern inside a single transaction:
await Promise.all([
  scope.enrollments.saveConfirmed(enrollment),
  scope.capacity.tryClaimSeat(offeringId),
  scope.outbox.append(event)
]);
```

A single connection typically serializes queries at the driver level. `Promise.all` does not turn a transaction into "three safe concurrent statements"; it can make error ordering unpredictable, leave another promise in flight after the callback fails, and make lock ordering uncontrollable. In this example, operations **with business dependencies** should be `await`ed sequentially.

## 11. Defining Commit and Rollback Criteria Properly

### Transaction Decision Table

| Situation | UoW Action | Application Result |
| --- | --- | --- |
| Enrollment does not exist | `ROLLBACK` | `NOT_FOUND` |
| Already in `CONFIRMED` state | `ROLLBACK`, no extra writes | `ALREADY_CONFIRMED` |
| Already `CANCELLED` | `ROLLBACK` | `NOT_PENDING` |
| Capacity has no seats left | `ROLLBACK` | `CAPACITY_UNAVAILABLE` |
| Enrollment and outbox writes succeed | `COMMIT`, then return value | `CONFIRMED` after commit |
| SQL error before sending `COMMIT` | Attempt `ROLLBACK`, error boundary | Do not claim confirmed |
| Transaction aborted with evidence (e.g., serialization failure) | Roll back/retry per policy | May retry entire UoW if safe |
| Response lost while sending `COMMIT` | Unknown whether commit succeeded | `OUTCOME_UNKNOWN`, reconcile |
| Broker/email fails after commit | Do not roll back committed DB state | Outbox retries per delivery contract |

**Keeping a transaction context does not mean catching every error and rolling back forever.** For deadlocks or serialization failures with confirmed transaction abort, you may retry **the entire UoW** if the inner steps are safe to re-execute and contain no external side effects. For commit-unknown, **never blindly retry with a command creating new effects**.

### A Subtle Bug: Callback Returns Business Rejection While Runner Commits

```typescript
// WRONG if runner defaults to callback resolve => commit:
return uow.run(async scope => {
  await scope.capacity.tryClaimSeat(offeringId);
  if (someBusinessRuleFailed()) {
    return { kind: "REJECTED" };
  }
});

// RIGHT under the example's contract:
return uow.run(async scope => {
  await scope.capacity.tryClaimSeat(offeringId);
  if (someBusinessRuleFailed()) {
    return rollback({ kind: "REJECTED" as const });
  }
  return commit({ kind: "SUCCESS" as const });
});
```

In a real scenario, `someBusinessRuleFailed()` must be a well-defined policy, and all data needed for the decision must be read/locked at the appropriate consistency level. The snippet simply highlights **the callback's commit-vs-rollback semantics**.

## 12. Concurrency, Isolation, and Lock Ordering

A shared transaction solves multi-step atomicity, yet **does not automatically solve every race condition**. You still need locks/conditional updates, uniqueness constraints, or isolation matching your invariants.

### 12.1. Two Staff Members Confirming the Same Enrollment

```mermaid
sequenceDiagram
    participant A as UoW A
    participant B as UoW B
    participant DB as PostgreSQL
    A->>DB: BEGIN; SELECT enrollment E FOR UPDATE
    DB-->>A: E=PENDING, lock E
    B->>DB: BEGIN; SELECT enrollment E FOR UPDATE
    Note over B,DB: B waits for lock on E
    A->>DB: Claim seat; UPDATE E; INSERT outbox
    A->>DB: COMMIT
    DB-->>B: E=CONFIRMED after lock released
    B-->>B: ALREADY_CONFIRMED
    B->>DB: ROLLBACK
```

Only transaction A claims a seat and writes the outbox record. B cannot increment seats because it re-reads the already-confirmed enrollment after waiting for the lock.

### 12.2. Two Different Enrollments Contending for the Last Seat

Two different UoWs can lock two separate enrollments, then both execute:

```sql
UPDATE course_offerings
SET confirmed_count = confirmed_count + 1
WHERE offering_id = :offering_id
  AND is_open = TRUE
  AND confirmed_count < capacity
RETURNING offering_id;
```

With appropriate transactions/locking, only one claim call succeeds when exactly one seat remains. The other receives `UNAVAILABLE` and rolls back. **Do not** rely on two UoWs both reading `confirmed_count = capacity - 1` from a replica and incrementing unconditionally.

### 12.3. Isolation Levels and Deadlocks

- `READ COMMITTED` with `FOR UPDATE`/conditional updates and proper constraints can satisfy the simple invariants in this example.
- `REPEATABLE READ` gives a stronger read snapshot in some DBs, yet does not replace all write locks/constraints.
- `SERIALIZABLE` detects non-serializable schedules and requires retrying the entire transaction. **Do not** treat choosing the highest isolation level as a solution that needs no testing.
- If another workflow locks `offering` first and then `enrollment`, while `ConfirmEnrollment` locks `enrollment` then `offering`, **deadlocks** can arise. Standardize **lock ordering across write paths** or accept and handle deadlock retries.
- Long transactions hold locks longer, increasing latency and lowering throughput. Never make slow HTTP calls or wait for user input inside a transaction.

**Isolation level is an infrastructure choice fulfilling application guarantees**, yet changing isolation changes race behavior and latency and must be evaluated with tests and appropriate SLOs.

## 13. Outbox: Bridging DB Atomicity and Asynchronous Messaging

A common mistake:

```typescript
// WRONG: email/broker cannot be rolled back by a DB transaction
await uow.run(async scope => {
  await scope.enrollments.saveConfirmed(enrollment);
  await emailProvider.sendConfirmation(enrollment.learnerId);
  return commit("done");
});
```

If sending email succeeds yet `COMMIT` fails, the user receives notification of a state that does not exist. If the DB commits and then email fails, you also cannot roll back an email the recipient has already read.

A **transactional outbox** partially solves this:

1. Update enrollment, capacity, and the **outbox row** in the same database transaction.
2. After commit, an independent dispatcher reads unpublished outbox rows.
3. The dispatcher sends messages/emails through an external adapter.
4. Once acknowledged per the delivery contract, the dispatcher marks them processed.
5. If the worker crashes after sending but before marking, the message may be **sent again**; consumers/notification workflows must dedupe if required.

```mermaid
flowchart LR
    UC["ConfirmEnrollment UoW"] --> DB[("One DB transaction")]
    DB --> ER["enrollments row"]
    DB --> CP["course_offerings counter"]
    DB --> OB["outbox_events row"]
    OB --> Worker["Post-commit outbox dispatcher"]
    Worker --> Broker["Message broker / notification"]
    Broker --> Consumer["Idempotent consumer"]
```

An outbox **does not create a distributed transaction between DB and broker**. It ensures business data and **event emission intent** are saved together; delivery to recipients is typically **at-least-once**, not automatically exactly-once.

### Do Not Emit Events Merely When Loading an Entity

If `Enrollment.rehydrate` or a mapper automatically emits `EnrollmentConfirmed` whenever it sees `CONFIRMED`, every read could generate duplicate outbox rows. Domain events/outbox records must attach to **actual state transitions** performed in the use case, not to data loading operations.

## 14. Commit-Unknown: Transaction Context Does Not Solve Lost Responses

A scenario:

```mermaid
sequenceDiagram
    participant UC as ConfirmEnrollment
    participant Runner as Pg UoW
    participant DB as PostgreSQL
    UC->>Runner: run(work)
    Runner->>DB: BEGIN
    Runner->>DB: UPDATE capacity + enrollment + INSERT outbox
    Runner->>DB: COMMIT
    DB->>DB: Commit completed
    DB--xRunner: Connection lost before ACK reaches client
    Runner-->>UC: TransactionOutcomeUnknown
    UC-->>UC: Return OUTCOME_UNKNOWN, do not claim rollback
```

**In reality the DB may have committed**, yet the application received no proof. Calling `ROLLBACK` on a new connection cannot undo an already-committed transaction.

### Proper Handling

- Return an **unverified** outcome type, logging the correlation ID and appropriate business keys for investigation.
- Re-check state on a reliable read path or look up an **operation ledger / idempotency record** if you must prove exactly which command committed.
- When commands are likely to be retried, design an **idempotency key** and persist the result/request record in the **same transaction**.
- Do not let clients automatically generate a new command just because they saw HTTP 503; for systems with hard-to-reverse actions, provide clear retry/reconciliation guidance.
- Only if the UoW receives definitive proof that the transaction did not commit may it classify as "not committed" and allow safe contract-compliant retries.

**The `ConfirmEnrollment` example above provides state-based idempotency**: if a retry sees `CONFIRMED`, it does not increment seats or write another outbox row. However, that **does not necessarily prove the original request itself** performed the confirmation, since another actor could have changed it earlier. If per-request result replay is required, add `requestId`, a fingerprint, and an outcome table inside the **same UoW**. Do not equate "final state is right" with "knowing for sure which invocation succeeded."

## 15. Explicit Transaction Scope vs. Ambient Context

Two common design approaches exist:

### 15.1. Explicit Scope (Used in This Lesson)

```typescript
await uow.run(async scope => {
  await scope.enrollments.loadForConfirmation(enrollmentId);
  await scope.capacity.tryClaimSeat(offeringId);
  // ...
  return commit(result);
});
```

Advantages:

- Immediately visible in code **which adapters belong to the UoW**.
- Easy to swap in a fake scope in unit tests.
- No ambient state or global mutable context required.
- Cannot accidentally use a root repository outside the transaction if the scope exposes only scoped adapters.
- Transaction lifetime and rollback decisions are explicit.

Disadvantages: requires passing `scope` inside the callback; deeply layered workflows must thread the scope or scoped capabilities down to inner application services. Keep this passing aligned with **application contracts**, never passing raw database clients into the domain.

### 15.2. Ambient Context (AsyncLocalStorage, Thread-Local, DI Transaction Scope, etc.)

Some frameworks support storing the current transaction along the execution flow:

```text
beginTransaction()
  +-- transaction context attached to async call chain / thread
  +-- Repository A looks up current transaction
  +-- Repository B looks up current transaction
commitTransaction()
```

This reduces parameters, yet carries risks:

- An async task detaches from the context and runs outside the transaction;
- A call dispatched through a queue/background worker does not inherit the context;
- Another library directly uses the root client/pool instead of the transaction-bound client;
- The transaction closes while a reference still exists;
- Nested transactions/propagation (`REQUIRES_NEW`, etc.) cause part of the operations to fall **outside** the intended transaction;
- Single-threaded happy-path tests pass while production differs under concurrency and scoping.

**Ambient context is not inherently bad**, yet it requires integration tests proving every adapter participates in the right transaction, propagation is correct, and context is not lost across asynchronous boundaries. Never use thread-local/`AsyncLocalStorage` as "magic" in place of a clear consistency contract.

## 16. With Other ORMs/Frameworks, Do the Principles Change?

The principle of **one real transaction context** stays the same; only the API supplying the handle differs.

### 16.1. Prisma

One way to organize it:

```typescript
// Illustrative pseudocode, omitting Prisma-specific types
await prisma.$transaction(async tx => {
  const enrollmentRepo = new PrismaEnrollmentAdapter(tx);
  const capacityRepo = new PrismaCapacityAdapter(tx);
  const outboxRepo = new PrismaOutboxAdapter(tx);

  // Adapters MUST use tx, never the root prisma client.
  // If rolling back due to a business error, design an explicit
  // signal/exception or runner guaranteeing rollback.
});
```

Pay close attention to the fact that **resolving the callback usually triggers commit** in the API; if a use case returns a "no seats" union while the transaction callback resolves normally, it may commit prior writes. Design an appropriate helper/runner or ensure no writes happen before rejection branches, and test it. Returning `ROLLBACK` as in this lesson **is not automatically understood by Prisma**; it is a contract of the UoW you build, which the adapter must translate into actual rollback behavior.

### 16.2. JPA/Spring

A service using `@Transactional` can provide a shared transaction across repositories via the same transaction manager/persistence context when configured with the right propagation. However, verify:

- Invocations must pass through the proper proxy/managed context; self-invocation may bypass the transaction interceptor.
- `REQUIRES_NEW` opens another transaction; such an operation can commit even if the outer transaction rolls back.
- Multiple datasources/transaction managers do not automatically yield cross-system atomicity.
- Which exceptions trigger rollback per configuration? A normal business result return may **not** trigger rollback without explicit direction.
- ORM `flush` can occur before commit, yet a successful flush **does not mean `COMMIT` has been confirmed**.

### 16.3. .NET / EF Core

Sharing an appropriate `DbContext`/`DbTransaction` lets multiple repositories join a unit of work; if multiple contexts/connections are used, coordinate real enlistment. A `TransactionScope` does not automatically prove every adapter/remote service participates and may vary in distributed support across runtimes/providers.

**Verify with transaction tests, not by relying on annotations or method names.** Different technologies have different propagation/isolation/retry semantics, yet the inside still requires one unified commit/rollback outcome.

## 17. Limits: Same DB, Multiple DBs, and External Services

| Participating Infrastructure | Can a Standard SQL UoW Be Used? | Appropriate Design |
| --- | --- | --- |
| Three tables in the same PostgreSQL DB, same transaction client | Yes, if adapters share the connection and transaction properly | UoW callback + transaction-scoped adapters |
| Two schemas in the same DB on the same connection | Usually yes, depending on permissions and DB transaction handling | Test transaction scope and locks |
| Two independent connections to the same DB | Not automatically in the same transaction | Use one transaction client or proven enlistment mechanism |
| PostgreSQL and Redis | Not by default | Deliberate consistency design, outbox/compensation/idempotency |
| Two databases owned by two independent services | Cannot assume a shared local transaction | Saga/workflow, reconciliation, or officially supported distributed tx |
| SQL and an external payment API | Not with SQL `BEGIN` alone | Outbox, intermediate states, idempotency, recovery |
| SQL and an email provider | No | Outbox + dispatcher; emails may be sent redundantly |
| SQL and filesystem/object store | No natural shared atomic commit | Staging/compensation, metadata transactions, and cleanup |

### Two Types of Commitments to Distinguish

**Atomicity within a DB transaction**: all DB changes in the transaction commit together or roll back together.

**Consistency of a distributed workflow**: multiple systems change over time via messages or HTTP calls; requires intermediate states, retries/idempotency/compensation. That is **not** a single ACID transaction.

If a real problem requires issuing a payment charge, **never keep a DB transaction open while waiting seconds for a payment gateway to respond**. That holds locks, increases deadlocks/timeouts, and still provides no rollback for the external payment.

## 18. Testing: The Unit of Work Must Prove It Shares a Real Transaction

Unit tests with fakes are very useful for checking `ConfirmEnrollment` behavior, yet **do not prove** the three PostgreSQL adapters use the right connection unless the UoW implementation is tested.

### 18.1. Unit Testing the UoW Runner with a Statement-Recording Fake Client

Suppose `PgEnrollmentUnitOfWork` is exported for testing and adapters use the passed-in `PoolClient`. The suite below uses Vitest and a fake pool, focusing on **lifecycle**.

```typescript
// tests/PgEnrollmentUnitOfWork.test.ts
import { describe, expect, it, vi } from "vitest";
import type { Pool } from "pg";
import { PgEnrollmentUnitOfWork }
  from "../adapters/postgres/PgEnrollmentUnitOfWork";
import { commit, rollback, TransactionOutcomeUnknown }
  from "../application/enrollments/EnrollmentUnitOfWork";

function buildRecordedUow(failOn?: string) {
  const statements: string[] = [];
  const release = vi.fn();
  const query = vi.fn(async (sql: string) => {
    statements.push(sql);
    if (failOn && sql.includes(failOn)) {
      throw new Error("INJECTED_DB_FAILURE");
    }
    // Enough for PgCapacityAdapter: one row indicates successful claim.
    return { rows: [{ offering_id: "O-1" }], rowCount: 1 };
  });

  const client = { query, release };
  const connect = vi.fn(async () => client);
  const pool = { connect } as unknown as Pool;

  return {
    uow: new PgEnrollmentUnitOfWork(pool),
    statements,
    release,
    connect
  };
}

describe("PgEnrollmentUnitOfWork", () => {
  it("one connection/BEGIN/COMMIT across multiple adapters", async () => {
    const fx = buildRecordedUow();

    const value = await fx.uow.run(async scope => {
      await scope.capacity.tryClaimSeat("O-1");
      await scope.outbox.append({
        eventId: "EV-1",
        enrollmentId: "E-1",
        offeringId: "O-1",
        occurredAtEpochMs: 1
      });
      return commit("done");
    });

    expect(value).toBe("done");
    expect(fx.connect).toHaveBeenCalledTimes(1);
    expect(fx.statements[0]).toBe("BEGIN");
    expect(fx.statements.at(-1)).toBe("COMMIT");
    expect(fx.statements.some(s =>
      s.includes("UPDATE course_offerings")
    )).toBe(true);
    expect(fx.statements.some(s =>
      s.includes("INSERT INTO outbox_events")
    )).toBe(true);
    expect(fx.release).toHaveBeenCalledTimes(1);
  });

  it("business ROLLBACK must not COMMIT even when callback resolves",
    async () => {
      const fx = buildRecordedUow();
      const result = await fx.uow.run(async scope => {
        await scope.capacity.tryClaimSeat("O-1");
        return rollback({ kind: "REJECTED" as const });
      });

      expect(result).toEqual({ kind: "REJECTED" });
      expect(fx.statements.at(-1)).toBe("ROLLBACK");
      expect(fx.statements).not.toContain("COMMIT");
    }
  );

  it("outbox error before COMMIT must ROLLBACK", async () => {
    const fx = buildRecordedUow("INSERT INTO outbox_events");

    await expect(fx.uow.run(async scope => {
      await scope.capacity.tryClaimSeat("O-1");
      await scope.outbox.append({
        eventId: "EV-2",
        enrollmentId: "E-2",
        offeringId: "O-1",
        occurredAtEpochMs: 2
      });
      return commit("unreachable");
    })).rejects.toThrow("INJECTED_DB_FAILURE");

    expect(fx.statements.at(-1)).toBe("ROLLBACK");
    expect(fx.statements).not.toContain("COMMIT");
  });

  it("lost response on COMMIT throws outcome unknown", async () => {
    const fx = buildRecordedUow("COMMIT");

    await expect(
      fx.uow.run(async () => commit("done"))
    ).rejects.toBeInstanceOf(TransactionOutcomeUnknown);

    expect(fx.statements).toContain("COMMIT");
    expect(fx.release).toHaveBeenCalledWith(true);
  });
});
```

**Limits of the fake:** the test proves the runner acquires one client and dispatches statements on that object. It **does not** prove real PostgreSQL atomicity, locking, and crash handling match the contract. Also `Array.prototype.at` requires an appropriate runtime/TypeScript lib target; you can use `statements[statements.length - 1]` on older targets.

### 18.2. Unit Testing the Use Case with a Fake UoW

A fake UoW can store state in memory, clone it before the callback, and then:

- On `COMMIT`, apply the staged state;
- On `ROLLBACK`, discard the clone;
- If the callback throws, apply nothing;
- Record the `load → claim → save → outbox` sequence.

Scenarios to verify:

| Scenario | Use Case Result | Expected Side Effects |
| --- | --- | --- |
| `PENDING`, seat available | `CONFIRMED` | Count +1, enrollment `CONFIRMED`, outbox +1 |
| Already `CONFIRMED` | `ALREADY_CONFIRMED` | No count increment, no outbox |
| `CANCELLED` | `NOT_PENDING` | No writes |
| Offering full | `CAPACITY_UNAVAILABLE` | No DB changes |
| Outbox throws | Error boundary exception | Both counter and status roll back |
| Callback returns `ROLLBACK` after write | Business rejection | Staged writes are not committed |
| Runner throws `TransactionOutcomeUnknown` | `OUTCOME_UNKNOWN` | Does not claim side effects occurred or not |
| Same confirmation sent twice | Second returns `ALREADY_CONFIRMED` | Only one claim and one event |

Fakes are great for testing **orchestration policy**, yet insufficient for checking whether three real SQL adapters share the same connection or behave properly across multiple instances.

### 18.3. Integration Tests on a Real Database

A contract/integration test suite should test:

1. Seed `Enrollment E-1 = PENDING`, `Offering O-1 capacity=1, confirmed_count=0`, and an empty outbox.
2. Call real `ConfirmEnrollment`: re-read **all** tables; status must be `CONFIRMED`, count 1, and exactly one outbox event.
3. Inject failure before outbox insert or intentionally violate a constraint: **zero** partial changes may remain in enrollment/capacity/outbox.
4. Two concurrent calls on the **same enrollment**: only one count increment and one event.
5. Two different enrollments contending for the **last seat**: only one transaction wins; the other commits no claim.
6. Trigger deadlock/serialization failure and verify rollback/retry per contract.
7. Test connection drop around `COMMIT`; must not assert certain rollback without proof.
8. Verify query log / connection identity: all three adapters used the **same transaction client** in a single run.
9. Test an adapter that tries calling root `pool.query` to ensure the test catches transaction leaks.
10. Test a `ROLLBACK` branch returning a rejection union without throwing; all staged writes must vanish.

Run against a database and driver version matching production. **Do not turn these tests into proof that "one SQL transaction guarantees exactly-once email delivery."**

## 19. Refactoring When Existing Repositories Open Their Own Transactions

A long-lived application often looks like:

```typescript
class EnrollmentService {
  async confirm(id: string) {
    await enrollmentRepository.updateStatus(id, "CONFIRMED");
    await capacityRepository.increment(offeringId);
    await eventRepository.save(event);
  }
}
```

Before mechanically adding `@Transactional`, proceed step by step:

1. **Identify invariants that must remain consistent:** status, counter, and outbox must commit together.
2. **Audit how each adapter obtains connections:** `pool.query`, root ORM client, injected connections, calls hitting other DBs.
3. **Choose one transaction owner:** an application-boundary UoW / transaction manager with an infrastructure implementation.
4. **Define clear callback/scope contracts:** only capabilities sharing the transaction belong in the scope.
5. **Convert adapter constructors to transaction-scoped:** receive `PoolClient`/ORM transaction client from the runner instead of opening connections themselves.
6. **Remove commit authority from individual repository methods** when they belong to the same UoW.
7. **Move business conditions into domain/use case**; repositories only perform necessary atomic/locking mechanics.
8. **Separate rejection rollbacks from acceptance commits:** do not default callback resolution to commit when writes were staged.
9. **Move external side effects to the outbox:** never send email/HTTP inside a lock-holding transaction.
10. **Write unit and integration tests** for partial failures, concurrency, rollback unions, and commit-unknown.
11. **Wire at the composition root**, without letting controllers pass raw connections or use cases import drivers.
12. **Deploy with observability:** monitor deadlocks, rollbacks, lock wait times, throughput, unknown commits, and outbox lag; avoid old and new write paths having differing semantics.

### How to Spot an Adapter Silently Escaping a Transaction

During code review or test tracing:

- Does any adapter call `pool.connect()`/`new DbContext()` inside a method already running in a UoW?
- Does any adapter call `pool.query(...)` instead of `transactionClient.query(...)`?
- Does any adapter have propagation annotations/settings that open a new transaction?
- Does any adapter call an external API while expecting DB rollback to undo it?
- Are any calls spawned without `await`, continuing after `run` resolves?
- Does any repository cache a scoped client or scope in a singleton for reuse?
- Does anything catch an exception and return a business result, causing the UoW runner to commit unintentionally?
- Can integration tests confirm that SQL statements share the same transaction identity?

**Never infer from `Transaction` in a class name that a shared transaction exists.** Prove it through mechanisms and tests.

## 20. Common Anti-Patterns

| Anti-Pattern | Consequence | Fix |
| --- | --- | --- |
| Each adapter opens/commits its own transaction | Partial commit when later step fails | UoW owns a single transaction |
| Multiple adapters share a `Pool`, yet each method calls `pool.query` | Different connections, not same transaction | Inject one scoped `PoolClient` |
| Use case imports `pg.PoolClient` or `Prisma.TransactionClient` | Dependency Rule inverted | Technology-neutral ports/scopes |
| Controller starts transaction and passes raw DB client through domain | Infrastructure protocol leaks into policy | Wire at composition root via UoW |
| Callback resolves a business error while runner always commits | Commits staged writes prior to rejection | Explicit `COMMIT`/`ROLLBACK` decision |
| Adapter calls `COMMIT` on its own while used in a UoW | Breaks workflow atomicity | Only runner commits |
| Creating a "nested" transaction on another client | Assumed shared rollback, actually committed separately | Clear propagation/savepoint; truly shared context |
| Saving scope and calling it after UoW closes | Uses returned pool connection or runs outside transaction | Scope lives only inside callback |
| Uncontrolled `Promise.all` of multiple writes on same client | Unpredictable ordering, locking, and callback lifecycle | Deliberate sequential awaits |
| Sending email/payment inside SQL transaction | Cannot roll back external effects, holds locks long | Outbox / distributed workflow |
| Retrying `COMMIT` without reconciliation | Risk of duplicate side effects | Unknown outcome + idempotency/ledger |
| Assuming shared transaction automatically prevents overselling | Races possible without conditional write/locks | Atomic update, constraints, appropriate isolation |
| Testing only fakes, never real database | Ignorant of real connection/transaction semantics | Integration/concurrency/fault-injection tests |
| Unclear ORM propagation | Part of writes use `REQUIRES_NEW` or another context | Review and test propagation |
| Raising isolation too high for "absolute safety" | Deadlocks, high latency, unaddressed retries | Pick level sufficient for invariants |
| Logging raw SQL/PII/tokens in errors | Sensitive data leaks | Controlled observability, correlation IDs |
| One giant UoW for an entire long-running workflow | Long transactions, locks, timeouts | Split business states and causality, saga/outbox |

## 21. Checklist When Designing a Unit of Work

| Question | Passing Criterion |
| --- | --- |
| Which changes must commit together? | Clearly listed from business postconditions |
| Which adapters participate? | Bounded set of ports inside the transaction scope |
| Do all share the exact same real transaction handle? | Verifiable via wiring and integration tests |
| Who calls `BEGIN/COMMIT/ROLLBACK`? | A single transaction runner |
| Do domain/use cases import drivers? | No, only inner-ring interfaces |
| What if callback returns rejection after staging writes? | Runner rolls back properly |
| What if callback throws between writes? | Attempts rollback, handles broken connection |
| What if `COMMIT` loses its response? | `OUTCOME_UNKNOWN`, never claims rollback |
| Are there constraints/conditional updates for concurrency? | Cannot exceed capacity or overwrite states |
| Is lock ordering standardized? | Reduces deadlocks across workflows |
| Are remote APIs called inside the transaction? | No, or strictly justified with accepted limits |
| How are external events handled? | Outbox, dispatcher, explicit dedup/at-least-once |
| Can scope be used after commit? | Lifecycle bounded and checked |
| Is there a non-throwing rollback branch test? | Yes, since this is a common bug |
| Are there real infrastructure and fault-injection tests? | Yes, before treating adapters as safely swappable |
| Is there a retry/idempotency policy where needed? | No blind retries after commit-unknown |

## 22. Practice Exercises

**Exercise A — Spotting a Fake Transaction:** A use case calls three repositories, each calling `pool.query` on the same `Pool`. Explain why `BEGIN` in the first repository has no effect on the other two. Propose constructors and a callback scope so all three adapters use one `PoolClient`.

**Exercise B — Rejection Without Throwing:** Inside a UoW, adapter A wrote a row, then policy returned `CAPACITY_UNAVAILABLE` via a result union. The current runner commits whenever the callback resolves. Fix the runner contract to support deliberate `ROLLBACK` and write a test catching the partial commit bug.

**Exercise C — Concurrency:** A class offering has one seat left. Two different enrollments are confirmed concurrently. Propose the `UPDATE ... WHERE confirmed_count < capacity` statement, transaction boundary, and test verifying only one transaction ends with `CONFIRMED` and an outbox event.

**Exercise D — Repeated Calls:** Two staff members click confirm on the same enrollment. Why is `loadForConfirmation` with state protection needed instead of just running `UPDATE status='CONFIRMED'` and incrementing the count each time? Draw a sequence diagram with locks.

**Exercise E — Outbox Failure:** Inject an exception in `outbox.append` after claiming capacity and saving the enrollment. Write an integration test proving all changes roll back, with no unsynced outbox event and no confirmed enrollment.

**Exercise F — Commit Unknown:** The database committed, but the connection dropped before ACK. Explain why a new retry with a different ID can cause bugs; propose an operation ledger / idempotency key to reconcile the exact committed command.

**Exercise G — ORM Propagation:** In a Spring use case, repository A uses the default transaction while repository B uses `REQUIRES_NEW`. Analyze what happens when B commits and then A rolls back. Redesign propagation or the boundary appropriately and state the proving test.

**Exercise H — Moving to Multiple Services:** Enrollments live in PostgreSQL A while capacity lives in PostgreSQL B managed by another service. Why can a shared `PoolClient` no longer be used? Propose workflows/events/outbox/compensation and identify intermediate states that can appear.

**Exercise I — Lifetime:** A background task is spawned inside the UoW callback without `await` and runs after the transaction closes. Identify the risks and propose turning it into a job/outbox with its own owner and transaction.

**Exercise J — Test Strategy:** List what fake UoW unit tests can prove and what only multi-connection PostgreSQL integration tests can verify: locking, commit/rollback, serialization retry, connection identity, deadlocks, snapshots.

### Self-Check Questions

1. Does "same `Pool`" mean "same transaction"? Why or why not?
2. What is the difference between a transaction context, a request context, and an idempotency key?
3. Why does giving each repository its own `BEGIN/COMMIT` fail to guarantee joint atomicity?
4. Does a use case need to know about `PoolClient`/`EntityManager`?
5. How should a UoW callback that returns a rejection result without throwing an exception be handled?
6. Why does `saveConfirmed()` resolving not mean the whole UoW committed?
7. When `COMMIT` loses its ACK, why can we not assert no side effects occurred?
8. What does an outbox guarantee, and what does it **not** guarantee regarding brokers/emails?
9. What can happen if an adapter calls `pool.query` outside the scoped client?
10. Why does a shared SQL transaction still need atomic conditional updates to avoid overselling?
11. Why are overly long transactions and remote calls inside transactions dangerous?
12. What are the strengths and weaknesses of ambient context versus explicit scope?
13. Why can `REQUIRES_NEW` break a UoW expecting joint rollback?
14. When must you design a saga instead of trying to wrap multiple services in a local transaction?
15. Which tests prove that adapters truly share the same transaction handle?

## 23. Conclusion

**Keeping the same transaction context** is more than adding transactions to individual repositories. It means defining **a business-meaningful commit/rollback boundary**, letting participating adapters join the same unit of work through **the same transaction client/handle**, while protecting invariants under concurrency and handling failures honestly.

In Clean Architecture, **the use case defines which changes must be atomic**, **the Unit of Work port** expresses the commit/rollback contract and required capabilities, and **the infrastructure runner** opens the transaction, constructs scoped adapters, and handles commit/rollback and unverified outcomes. **The domain knows no SQL**, and the composition root chooses implementations. When events must reach external systems, write **the outbox inside the same DB transaction** and dispatch after commit, never assuming HTTP/brokers/email participate in an ACID transaction.

Combining proper transaction boundaries, explicit scopes or verified propagation, atomic writes, outbox, idempotency, and **contract/integration tests against a real database** lets a system swap repositories, frameworks, or infrastructure layouts without silently leaving half-finished business states behind.
