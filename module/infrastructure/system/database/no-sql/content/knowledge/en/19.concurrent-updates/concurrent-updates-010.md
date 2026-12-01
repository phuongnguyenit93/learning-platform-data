# Transaction Conflicts and Retrying the Whole Unit of Work

A NoSQL application may use transactions, conditional updates (CAS), document versions, or an auto-retrying SDK. Yet these mechanisms neither mean **every request succeeds on the first try** nor mean "on any error, simply resend the single failed statement."

When two transactions concurrently read and modify an overlapping set of records, the database may detect a **write conflict**, **serialization failure**, **optimistic concurrency conflict**, **deadlock**, or reject a write to preserve correctness. The application must then decide **whether to retry**, **what to retry**, **which facts to preserve**, and **how to resolve situations where commit outcome is unknown**.

This matters especially in workflows with multiple dependent steps. Suppose a ticketing system runs:

~~~text
1. Read available seats.
2. Verify customer eligibility.
3. Mark seat as held.
4. Create Booking.
5. Write OutboxEvent.
6. Commit.
~~~

If step 3 hits a conflict, retrying only step 3 with stale read data is wrong. The seat may already be taken by someone else, the ticket price may have changed, or the customer may no longer qualify. A fresh attempt must **re-read relevant state, re-check invariants, and reconstruct all mutations belonging to the same unit of work**.

That is the practical meaning of **retrying the whole unit of work**. However, never blindly rerun everything when commit outcome is unknown: doing so can create duplicate orders or double charges. This lesson clearly separates **confirmed aborted transactions**, **failed business preconditions**, and **unknown commit outcomes**.

> **Scope:** This lesson covers concurrent updates in NoSQL, including multi-record transactions, atomic conditional writes, LWT, and optimistic concurrency. Examples from MongoDB, DynamoDB, Firestore, Cosmos DB, Couchbase, Cassandra/ScyllaDB, Redis, and transactional key–value stores illustrate common contract patterns. Exact error codes, SDK retries, isolation, and transaction scope depend on product version, deployment mode, configuration, and actual APIs; always check documentation for your running database before deploying to production.

## 1. What Is a Unit of Work?

A **Unit of Work (UoW)** is the group of actions that together produce **one consistent business outcome**, where reads establish the basis for decisions and writes apply those decisions.

A UoW can be small:

~~~text
ReserveStock(sku, requestedQuantity)
    read sku stock
    check available >= requestedQuantity
    decrement available
    record reservationId
~~~

Or multi-record:

~~~text
CreateBooking(commandId, customerId, seatId)
    read Seat(seatId) and pricing rules
    check Seat is available
    create Booking(commandId)
    mark Seat as held
    create OutboxEvent(BookingCreated)
    commit
~~~

Key point: **a unit of work does not equal an entire HTTP request**. An HTTP request also includes input validation, authentication, external network calls, sending emails, or returning responses. Only actions participating within the same database atomic boundary belong inside the **retryable transaction**.

### 1.1. Three Boundaries to Draw Separately

| Boundary | Example | What Is Guaranteed |
|---|---|---|
| **Business unit** | Confirming a Booking and charging payment | Desired business outcome |
| **Database transaction** | Update Seat + insert Booking + insert Outbox | Atomicity/isolation per DB contract |
| **External side effects** | Payment gateway charge, email, webhook | Requires separate protocol; not inside DB transaction |

If the DB supports transactions only within one logical partition and Seat and Booking live in two partitions, the business UoW **does not automatically become a cross-partition transaction**. You must redesign the data model, choose a supported API/technology, or build a durable stateful saga.

### 1.2. Every Read Guiding a Write Must Be Re-Evaluated

A transaction reads Seat price 100, checks a coupon, and computes total 90. If it aborts, the new attempt must not merely replay `INSERT Booking(total=90)` without re-checking current price and coupon state. Price, seat availability, and coupon eligibility may have changed.

Reads used to **make decisions** must re-execute inside the new transaction attempt, or be replaced by sufficiently strong **atomic predicates** at write time.

### 1.3. Not Every Input Changes on Retry

**Original intent** must stay immutable: `commandId`, `customerId`, `seatId`, `requestedQuantity`, and the contracted price agreed to by the user. By contrast, **derived state** from the database—availability, versions, current pricing, quotas, and reservation status—must be re-read and re-checked against rules.

Separating these two categories ensures retries never silently alter user intent.

## 2. Transaction Conflicts Take Many Forms

Under the single word "conflict" hide very different situations.

| Type | Cause | Typical Handling to Consider |
|---|---|---|
| **Write–write conflict** | Two transactions modify same record/version | One transaction aborts or condition fails |
| **Optimistic version mismatch** | Expected version is stale | Re-read and re-evaluate command, or return conflict |
| **Serialization failure** | Schedule violates promised isolation level | Retry entire transaction if safe |
| **Deadlock victim** | Circular lock waits among transactions | DB aborts one side; app retries from the start |
| **Conditional predicate failed** | Insufficient stock, wrong status, or missing record | Often a business rejection; do not blind-retry |
| **Unique constraint conflict** | Two requests create the same unique key | Return duplicate or reconcile idempotency |
| **Transaction timeout** | Timeout, congestion, or network loss | Separate confirmed abort from unknown outcome |
| **Throttle/capacity** | Resource limits or hot partitions | Backoff and load shedding; not necessarily logical conflict |
| **Unknown commit outcome** | Commit may have succeeded, response lost | Reconcile/continue commit protocol before re-running business logic |

### 2.1. Write Conflict Is Not Data Corruption

Two transactions both attempt to update Order version 7:

~~~text
T1: read Order v7
T2: read Order v7
T1: update status=CONFIRMED
T1: commit -> v8
T2: attempt update based on v7 -> conflict
~~~

The database **rejecting T2** is data protection doing its job. The application must not treat T2's failure as a reason to drop the condition and force a write. It can read v8 to decide whether T2's command remains valid.

### 2.2. Deadlocks and Transaction Victims

Two transactions acquire locks in opposite orders:

~~~text
T1: lock Account A -> wait for Account B
T2: lock Account B -> wait for Account A
~~~

When an engine uses locking, it can detect deadlocks and abort one transaction. Afterward, **statements from the aborted attempt have no standing as part of a UoW**. A proper retry starts a brand-new transaction, reads fresh state, and re-runs logic—never resuming from the waiting statement.

Not all NoSQL engines lock this way; many use OCC, MVCC, or conditional consensus with distinct error reporting.

### 2.3. Serialization Failures

Under strong isolation, an engine may execute concurrent reads/writes optimistically and later discover no valid serial order exists. One transaction aborts to preserve correctness.

**Good news:** the DB caught the race. **App responsibility:** recognize the abort category and retry **the entire read–check–write sequence** when appropriate for the command.

### 2.4. Business Failures Should Not Retry Like Conflicts

If Inventory has 1 left and a customer orders 3, a conditional write `available >= 3` failing is not an infrastructure error. The system **worked properly** by rejecting it. Retrying 100 times only adds load unless stock is replenished.

Never lump `INSUFFICIENT_STOCK`, `INVALID_ORDER_STATE`, or `FORBIDDEN` into the same retry policy as serialization failures.

## 3. Why Retrying Only the Failed Statement Can Be Wrong

Suppose a seat-booking transaction runs:

~~~text
T1:
  read Seat A1: AVAILABLE
  read Price: 100
  calculate Total: 90 after coupon
  update Seat A1 -> HELD
  insert Booking(total=90)
  insert Outbox
  commit
~~~

While T1 runs, T2 reserves Seat A1 first, and price/coupon state may also change.

If the DB detects a conflict and aborts T1, a **broken** retry is:

~~~text
Retry only:
  update Seat A1 -> HELD
  insert Booking(total=90 from old snapshot)
~~~

Values read and checked in the old attempt are no longer valid. Even if updating the Seat somehow succeeded later, the Booking could violate pricing rules or claim someone else's seat.

### 3.1. Correct Retry

~~~text
New attempt:
  BEGIN NEW TRANSACTION
  read Seat A1
  read current pricing/coupon state
  validate availability and eligibility
  calculate new candidate (or reject if agreed price differs)
  update Seat conditionally
  insert Booking with stable commandId
  insert Outbox with stable eventId
  COMMIT
~~~

If the Seat is already held, the command returns `SEAT_UNAVAILABLE` instead of forcing a write. If current pricing differs from what the user agreed to, never silently recalculate and charge the new price; enforce a business precondition or ask the user to confirm.

### 3.2. Money Transfer Example

Initial state:

~~~text
Account A = 120
Account B = 50

Transfer 100:
  check A >= 100
  debit A 100
  credit B 100
  write Ledger
~~~

When the transaction aborts due to a conflict on A, you cannot retry only the credit to B. The entire transfer must re-evaluate from authoritative state; the steps must commit together or use another transactional protocol preserving the invariant.

### 3.3. Standalone Operations Are Exceptions, Not the Default

For an independent atomic increment that depends on no prior read, retrying *one operation* can constitute the whole UoW. Even then, if the request could commit and lose its ACK, **idempotency** is still required to avoid double-incrementing. "Retry the whole UoW" does not mean every UoW has to contain multiple statements.

## 4. Lifecycle Model of a Transaction Attempt

~~~mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> ACTIVE: Begin transaction
    ACTIVE --> COMMITTING: Validate + write
    ACTIVE --> ABORTED: Conflict/validation/timeout with known abort
    COMMITTING --> COMMITTED: Commit ACK
    COMMITTING --> ABORTED: Confirmed abort
    COMMITTING --> UNKNOWN: Response lost / ambiguous outcome
    ABORTED --> NEW: Retry permitted, whole UoW
    UNKNOWN --> RESOLVING: Query commandId / protocol retry
    RESOLVING --> COMMITTED: Found committed result
    RESOLVING --> ABORTED: Confirmed not committed
    RESOLVING --> UNKNOWN: Still ambiguous
    COMMITTED --> [*]
~~~

An external request may finish while the transaction is still `UNKNOWN`; persist enough **`commandId` and reconciliation state** so the business operation is never forgotten.

### 4.1. An Attempt Is Not a Command

~~~text
commandId = checkout-7281

attempt 1: transaction conflict -> aborted
attempt 2: transient conflict -> aborted
attempt 3: commit -> success
~~~

All three attempts belong to **the same command**. They may have distinct transaction IDs and read snapshots, while sharing the same business idempotency key.

### 4.2. Confirmed Aborts Differ from Lost ACKs

**Confirmed abort:** the DB confirmed the attempt did not commit; the app may start a new attempt per policy.

**Unknown commit:** the client does not know whether the commit took effect. Never re-run the UoW as if it definitely aborted. First follow the SDK/DB mechanism to resolve the outcome or retry the commit if the protocol supports it; otherwise query the business `commandId` from the authoritative source.

### 4.3. Business Command State Should Be Durable

An orchestrator might persist:

~~~json
{
  "commandId": "checkout-7281",
  "status": "RESOLVING_COMMIT",
  "orderId": "O-100",
  "lastAttempt": 3,
  "requestedAt": "2026-11-14T08:00:00Z"
}
~~~

This is illustrative workflow metadata, not a mandatory schema. Writing this `status` also needs appropriate atomicity/idempotency so it never records a state contradicting the primary transaction.

## 5. Three Outcome Groups and Retry Policies

| Outcome | Known whether transaction committed? | What to do? |
|---|---|---|
| **Success / committed** | Yes | Return result; do not re-execute command |
| **Known conflict abort** | Known not committed | May re-run the entire transaction from scratch |
| **Business rejection** | Not committed per predicate | Return business error or require input change |
| **Known transaction timeout abort** | Known not committed per contract | Bounded retry if appropriate |
| **Throttling before commit** | Depends on API; classify outcome | Backoff/retry per API guidelines |
| **Unknown commit result** | Unknown | Reconcile or continue commit protocol |
| **Authentication/authorization failure** | Disallowed | Do not retry as conflict |
| **Invalid request/schema** | Bad request | Fix error; do not auto-retry |
| **Transaction too large / unsupported scope** | Cannot commit with this API | Redesign; do not keep retrying |

**Never classify solely by error message text.** Prefer documented SDK error codes/labels and concrete exception types; SDK versions can change message strings.

### 5.1. One Symptom Can Originate from Multiple Layers

For example, `timeout` could mean:

- Timed out waiting for a connection pool slot before starting the transaction.
- Transaction attempt exceeded server lifetime limit.
- Network timeout during execution before commit.
- Network timeout while sending `COMMIT`.
- Server returned an explicit `transaction aborted` error code.

The label "timeout" alone does not tell you whether starting a new attempt is safe.

### 5.2. Retry Budget

A transaction can retry up to N times or within a maximum **total elapsed time**. Bound all of these together:

~~~text
maxAttempts
maxElapsedTime
perAttemptTimeout
maxBackoff
overallRequestDeadline
~~~

A loop bounded only by attempt count where each attempt can hang indefinitely fails to provide useful response times.

## 6. What Does Retrying the Whole UoW Mean in Application Code?

One transaction attempt includes:

1. **Start a new transaction** and acquire a fresh snapshot/version per DB mechanics.
2. **Re-read all records** relevant to decisions.
3. **Re-evaluate invariants** from current state.
4. **Recompute derived changes** from the fresh state.
5. **Write all changes** that must commit atomically inside the transaction.
6. **Commit and classify the outcome**, or abort cleanly.
7. If aborted by a **retryable** conflict, start the next attempt from step 1.

~~~mermaid
flowchart TD
    CMD["Business command with stable commandId"] --> BEGIN["Begin new attempt"]
    BEGIN --> READ["Read current state"]
    READ --> RULE["Validate invariants + recalculate"]
    RULE --> VALID{"Business rule satisfied?"}
    VALID -->|No| REJECT["Business rejection"]
    VALID -->|Yes| WRITE["Write all dependent records"]
    WRITE --> COMMIT["Commit"]
    COMMIT --> RESULT{"Outcome?"}
    RESULT -->|Committed| DONE["Record final result"]
    RESULT -->|Known retryable abort| BACK["Bounded backoff + jitter"]
    BACK --> BEGIN
    RESULT -->|Unknown| RESOLVE["Resolve commit by protocol / commandId"]
    RESULT -->|Nonretryable| FAIL["Return/compensate as specified"]
~~~

### 6.1. What Stays Constant Across Attempts

| Value | Kept constant? | Explanation |
|---|---|---|
| `commandId` / `reservationId` | **Yes** | Identifies the same intent |
| Customer, SKU, requested quantity | **Yes** | Never alter user intent |
| Price/amount agreed to by customer | **Yes, or require re-confirmation** | Never silently charge a different price |
| Current Inventory, version, status | **No** | Must be re-read |
| Calculations derived from current state | **No** | Must be re-evaluated |
| Logical event ID for the same command | Usually kept stable | Deduplicates downstream |
| Transaction ID / attempt count | **Changes** | Each attempt is a new transaction |
| Already-executed external side effects | Must not re-emit blindly | Requires idempotency and reconciliation |

### 6.2. Never Use Stale Cached Data for Decisions

If a UoW opens a new transaction yet reads Inventory from the prior attempt's cache to check stock, that is not a real retry. Guards must rely on the **authoritative source** or an atomic predicate enforced by the DB at commit time.

### 6.3. When the Invariant Belongs to a Single Item

You can avoid a multi-step read–modify–write using a single conditional update:

~~~text
UPDATE Inventory
IF available >= quantity AND reservationId not processed
THEN decrease available AND record reservationId
~~~

Conceptual statement; checking `reservationId` alongside stock depends on data model and transaction scope. A single atomic conditional write can **be the entire UoW** for a local invariant, reducing contention compared to read-first transactions.

## 7. Retrying the Whole Transaction Does Not Mean Retrying the Whole HTTP Request

Suppose an endpoint runs:

~~~text
POST /checkout
    validate JWT
    fetch shipping quote from another service
    run DB transaction
    charge external gateway
    send email
    return response
~~~

If the DB transaction aborts on conflict, you should not simply re-invoke the **entire endpoint** without managing payment/email. Draw clean boundaries:

~~~text
Request:
    parse + authenticate + validate immutable input
    create stable commandId
    prepare external data under explicit validity policy

Retryable transaction body:
    read authoritative DB state
    validate business preconditions
    change DB records
    insert outbox/intent

After commit:
    drive idempotent external workflow
    send response or report pending
~~~

### 7.1. External Side Effects Make Callbacks Impure

Broken:

~~~text
transaction(() => {
    decrementStock()
    chargeCreditCard()  // may execute twice!
    insertOrder()
})
~~~

If the SDK retries the callback after a conflict, the gateway can be called multiple times even though the database commits only once.

### 7.2. Callbacks Should Do Only Work Fitting the Transaction Scope

Cleaner:

~~~text
transaction(() => {
    read + validate current Stock
    reserve Stock
    create Order(status=PAYMENT_PENDING)
    insert Outbox(PaymentRequested, commandId)
})

Payment worker:
    read durable intent
    call gateway with paymentId/idempotency key
    store/confirm result idempotently
    advance Order state conditionally
~~~

Some applications authorize Payment first and reserve Stock afterward; then you need cancel/void flows if the second step fails. Exact ordering depends on the business contract; no single order fits every system.

### 7.3. Be Careful with Logging and Metrics Inside Callbacks

Logging technical details per attempt is helpful, yet never count attempts as **bookings created**. A callback running three times does not mean three transactions committed. Separate `attempts_started`, `attempts_aborted`, `committed_commands`, and `external_effects`.

## 8. Java Pattern: Retry Runner with Clear Boundaries

To stay independent of one driver, inspect a sample contract:

~~~java
public record ReserveCommand(
    String commandId,
    String tenantId,
    String sku,
    int quantity
) {}

public record ReservationResult(
    String reservationId,
    boolean reserved,
    String reason
) {}

public interface TxContext {
    InventorySnapshot readInventory(String tenantId, String sku);
    void changeInventory(String tenantId, String sku, int delta);
    void insertReservation(String reservationId, ReserveCommand command);
    void insertOutbox(String eventId, String type, String reservationId);
}

public record InventorySnapshot(int available, long version) {}

@FunctionalInterface
public interface TxWork<T> {
    T execute(TxContext tx);
}

public interface TransactionRunner {
    // Must begin, commit/abort, and classify outcomes per real DB.
    <T> T runOneAttempt(TxWork<T> work);
}
~~~

These interfaces are **illustrative scaffolding**, not a runnable adapter. An implementation must execute all related operations inside a real transaction; a method named `runOneAttempt` does not create atomicity by itself.

### 8.1. Exceptions Separating Outcomes

~~~java
public class KnownRetryableAbort extends RuntimeException {
    public KnownRetryableAbort(Throwable cause) {
        super(cause);
    }
}

public class UnknownCommitOutcome extends RuntimeException {
    public UnknownCommitOutcome(Throwable cause) {
        super(cause);
    }
}

public class BusinessRejection extends RuntimeException {
    public BusinessRejection(String message) {
        super(message);
    }
}
~~~

These classes are application-level abstractions, **not product exception names**. Adapters must map product error codes/labels accurately.

### 8.2. Whole-Unit-of-Work Retry Logic

~~~java
public final class ReservationService {
    private final TransactionRunner runner;
    private final CommitResolver resolver;
    private final Backoff backoff;

    public ReservationService(
        TransactionRunner runner,
        CommitResolver resolver,
        Backoff backoff
    ) {
        this.runner = runner;
        this.resolver = resolver;
        this.backoff = backoff;
    }

    public ReservationResult reserve(ReserveCommand command) {
        if (command.quantity() <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        final String reservationId = command.commandId();
        final String eventId = "reservation:" + command.commandId();
        final int maxAttempts = 5;

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            try {
                return runner.runOneAttempt(tx -> {
                    // All decision-making data is re-read on each attempt.
                    InventorySnapshot stock =
                        tx.readInventory(command.tenantId(), command.sku());

                    if (stock.available() < command.quantity()) {
                        throw new BusinessRejection("INSUFFICIENT_STOCK");
                    }

                    tx.changeInventory(
                        command.tenantId(),
                        command.sku(),
                        -command.quantity()
                    );
                    tx.insertReservation(reservationId, command);
                    tx.insertOutbox(
                        eventId, "ReservationCreated", reservationId
                    );

                    return new ReservationResult(
                        reservationId, true, "RESERVED"
                    );
                });
            } catch (KnownRetryableAbort ex) {
                if (attempt == maxAttempts) {
                    throw ex;
                }
                backoff.beforeNextAttempt(attempt);
            } catch (UnknownCommitOutcome ex) {
                // Never assume the transaction aborted.
                return resolver.resolveOrReportPending(command.commandId());
            }
        }

        throw new IllegalStateException("unreachable");
    }
}

public interface CommitResolver {
    ReservationResult resolveOrReportPending(String commandId);
}

public interface Backoff {
    void beforeNextAttempt(int attempt);
}
~~~

**What this example intentionally leaves explicit:**

- `runOneAttempt` must provide appropriate atomicity and isolation for read–check–write, not just call three separate repositories.
- If `BusinessRejection` is thrown inside the transaction, the adapter must abort cleanly without converting it into a retryable error.
- `insertReservation`/`insertOutbox` must enforce uniqueness/idempotency by `commandId` within the same atomic boundary.
- If the same `commandId` is resent after a successful commit, **look up the stored result before starting a transaction to create a new reservation**; this example focuses on transient aborts and does not replace full deduplication.
- Under some isolation modes, reading stock and mutating by old values does not prevent overselling without conflict detection or atomic predicates; the implementation must protect that invariant in storage.
- `resolveOrReportPending` must return a verified result or an explicit PENDING state—**never declare RESERVED** without reconciliation.
- Retry budgets should also enforce total elapsed-time limits and cancellation; the snippet omits those for clarity.

### 8.3. Why Does the Loop Sit Outside the Transaction?

Each iteration must invoke **a brand-new transaction attempt**. Looping `tx.changeInventory` inside a transaction already aborted or marked rollback-only will not be allowed to commit by the driver. Many SDKs offer callback-retrying helpers; when using those, do not stack an uncontrolled duplicate retry loop outside them.

## 9. SDK Internal Retries vs. Application Retries

Three retry layers easily stack unintentionally:

~~~text
HTTP client retry
    -> Application retry
        -> Database SDK transaction retry
            -> Driver/network retry
~~~

If each layer retries up to 5 times uncoordinatedly, one business command can generate **a huge number of attempts**, exploding load and tail latency.

### 9.1. Pick One Owner for Transaction Retries

If the SDK provides a helper that reruns the full callback on documented error categories, understand the helper's limits and avoid wrapping it in another blind loop. If the SDK only surfaces errors without retrying transactions, the application implements bounded retries via an error-classifying adapter.

### 9.2. Outer Request Retries Still Need Idempotency

Even when SDK retries behave cleanly, an HTTP client can resend the same request seconds later after dropping a response. `commandId` must be durable and checked at business scope, not scoped merely to one callback invocation.

### 9.3. Propagate Cancellation and Deadlines Downward

If the client cancelled the request or the overall deadline expired, stop launching fresh retry attempts. Distinguish stopping new attempts from transactions that already committed or external workflows awaiting reconciliation.

## 10. Backoff, Jitter, and Retry Storms

When many transactions contend on a hot key, immediate retries worsen contention.

Suppose 500 requests all read Inventory version 10:

~~~text
500 attempts read version 10.
1 attempt commits version 11.
499 attempts conflict.

If all 499 retry immediately:
    all may read version 11 together
    1 commits version 12
    498 conflict...
~~~

This is a **retry storm**. Raising `maxAttempts` cannot fix it.

### 10.1. Exponential Backoff

Conceptual formula:

\[
\operatorname{cap}(n)=\min(\operatorname{maxDelay}, \operatorname{baseDelay}\times 2^{n-1})
\]

On retry `n`, delay grows up to `maxDelay`. Without jitter, clients can still retry in synchronized waves.

### 10.2. Full Jitter

~~~text
upper = min(maxDelay, baseDelay * 2^(attempt - 1))
delay = random duration in [0, upper]
~~~

This is one popular strategy, not a universal law. Equal jitter, decorrelated jitter, or schedulers also work. What matters is **desynchronizing retries**, bounding total elapsed time, and staying within latency SLOs.

### 10.3. Retry Only When Progress Is Plausible

If `INSUFFICIENT_STOCK`, `ORDER_ALREADY_CANCELED`, or `VALIDATION_FAILED` are steady states, backoff will not make the command valid. Under extreme contention, per-key queues, single writers, quota reservations, or admission control outperform OCC with retries.

### 10.4. Respect Server-Side Signals

When an API supplies documented retry-after or rate-limit hints, honor them per documentation—never letting hints exceed overall deadlines or pin server threads/connections unnecessarily.

## 11. Retries Must Never Break Business Invariants

A retry is safe only when:

- **Decision steps in every attempt read current state** inside the protected boundary.
- There is **proof the prior attempt aborted** before starting a new one, or idempotency resolves unknown outcomes.
- The command never mutates user intent without confirmation.
- External side effects sit outside and are idempotent.
- Each attempt rolls back/aborts cleanly per product semantics.
- Business errors fail distinctly without blind retries.

### 11.1. Never Silently Raise a Customer-Agreed Price

A Booking was approved at price 100. On retry, the DB shows price 120. Never silently change total to 120 and charge. The new attempt must verify `agreedPrice=100` still holds or return `PRICE_CHANGED` for user re-confirmation.

### 11.2. Conditional State Transitions

If retrying `ConfirmOrder` after the Order became `CANCELED`, never force status to `CONFIRMED`. Re-read current state or require `status=PENDING AND version=expected`.

### 11.3. Uniqueness and Duplicate Commands

If `OrderId` is unique and a retry insert hits duplicate key, distinguish:

- **Order was already created by the same `commandId`:** return the prior result.
- **Key was already used by a different command:** return a real conflict/duplicate error.

Never treat every duplicate key as a successful transaction; never swap in a new ID and create two orders from one intent.

## 12. Distinguishing Intra-Transaction Conflicts from Cross-Aggregate Conflicts

A database can transact multiple items within one partition; meanwhile Order and Inventory may reside in two separate services.

~~~mermaid
flowchart LR
    API["Checkout command"] --> O["Order DB transaction"]
    API --> I["Inventory DB transaction"]
    API --> P["Payment gateway"]
~~~

Two local transactions **do not automatically form one workflow-wide transaction**. If Order committed while Inventory did not, retrying only the **Order transaction** never rolls back Inventory or Payment.

Without a shared atomic boundary:

- Persist durable **saga state**.
- Guard each local step's invariants via that store's CAS/transaction.
- Retry each step with its corresponding **idempotency key**.
- Run compensation when downstream steps fail.
- Monitor stuck states and reconcile.

### 12.1. Saga Retry vs. Transaction Retry

| Property | Retrying an Aborted Transaction | Retrying a Saga Step |
|---|---|---|
| Scope | One atomic DB transaction | One or more local actions |
| Changes from old attempt | Rolled back / uncommitted per contract | Earlier steps may have committed |
| Must re-read state? | Yes, for dependent reads | Yes, while tracking completed steps |
| Idempotency | Needed for client retries / unknown outcomes | Mandatory on replayable steps |
| Compensation | Usually unneeded for internally aborted attempt | May require refund/release |
| External side effects | Keep out of transaction body | Orchestrate via reconcilable workflow |

### 12.2. Compensation Can Also Conflict

A reservation was released during an earlier compensation, and a worker retries `ReleaseReservation` after a timeout. Using non-idempotent `available += 2` can credit stock twice. Compensations need `commandId`s and guarded state transitions, not blind arithmetic inverses.

## 13. MongoDB: Retrying Transactions vs. Retrying Commits

MongoDB supports multi-document transactions on supported topologies. Drivers/SDKs distinguish transient transaction errors from unknown commit outcomes.

Two crucial concepts:

- **TransientTransactionError** indicates the transaction attempt should be retried from the start per driver/API guidance.
- **UnknownTransactionCommitResult** indicates the commit outcome is ambiguous; handling typically involves **retrying the commit per the driver's protocol**, rather than blindly re-running the entire body as if it certainly aborted.

Never extrapolate a single error label into a blanket rule for all commands; always follow the specification and helpers of your exact driver version.

### 13.1. Java Example Using Session Transactions

~~~java
try (ClientSession session = mongoClient.startSession()) {
    session.withTransaction(() -> {
        Document stock = inventory.find(
            session, Filters.eq("_id", sku)
        ).first();

        if (stock == null || stock.getInteger("available") < qty) {
            throw new BusinessRejection("INSUFFICIENT_STOCK");
        }

        UpdateResult updated = inventory.updateOne(
            session,
            Filters.and(
                Filters.eq("_id", sku),
                Filters.gte("available", qty)
            ),
            Updates.inc("available", -qty)
        );
        if (updated.getMatchedCount() != 1) {
            throw new BusinessRejection("INSUFFICIENT_STOCK");
        }

        orders.insertOne(
            session,
            new Document("_id", stableOrderId)
                .append("sku", sku)
                .append("quantity", qty)
        );
        outbox.insertOne(
            session,
            new Document("_id", stableEventId)
                .append("type", "OrderCreated")
                .append("orderId", stableOrderId)
        );

        return stableOrderId;
    });
}
~~~

This snippet uses assumed variables (`mongoClient`, collections, `qty`, IDs); add imports, indexes, tenant authorization, and error mapping to run. Notice that **every database operation joins the same `session`** and the callback may be re-executed by the SDK depending on error handling.

### 13.2. Keep Side Effects Out of Callbacks

Never invoke `paymentGateway.charge()` or send emails inside the `withTransaction` callback. When the SDK retries the callback, external calls may have succeeded earlier and cannot roll back with the transaction.

### 13.3. Choose Write Concern / Durability Deliberately

What durability a committed transaction achieves depends on write concern, journaling, topology, and actual protocol. If your app must survive leader failure, do not rely solely on the callback returning; verify configuration and test your fault model.

### 13.4. Conflicts Can Still Turn Into Business Rejections

After a retry, Inventory may no longer have enough stock. The right outcome is `INSUFFICIENT_STOCK`, not retrying until an attempt gets lucky or drives stock negative.

## 14. DynamoDB: Transaction Conflicts, Condition Failures, and Idempotency

DynamoDB provides transaction APIs such as `TransactWriteItems` within supported scope. Transactions can be cancelled due to failed conditions, transaction conflicts, or resource/throttling errors.

### 14.1. Illustrative Transaction

~~~text
TransactWriteItems:
    Update Inventory(SKU-A)
        Condition available >= 2
        SET available = available - 2

    Put Order(O-100)
        Condition key not exists

    Put Outbox(OrderCreated:O-100)
        Condition event key not exists
~~~

On a retryable transaction conflict, a fresh attempt must **re-evaluate both conditions and the whole transaction request**. If `available >= 2` no longer holds, that becomes a business rejection.

### 14.2. Client Request Token

Some transaction write APIs accept a client request token within a documented scope and lifetime. Follow its semantics strictly: keep tokens stable for identical payloads, never reuse a token for a different payload, and **never treat a time-limited token as permanent business idempotency**.

### 14.3. Never Split a Transaction When Exceeding Limits

If a transaction exceeds action or byte limits, never split it into two transactions while still claiming an atomic outcome. Redesign the model, shrink the UoW, or adopt a durable workflow with intermediate states.

### 14.4. Region Scope

A committed transaction in region A is not automatically a global serializable transaction against concurrent writers in region B. If invariants require global accuracy across regions, inspect Global Tables / multi-region contracts and consider single-writer or pre-allocated quotas.

## 15. Firestore: Transaction Callbacks May Re-Execute

In Cloud Firestore, the SDK automatically retries transaction callbacks when watched documents change per transaction mechanics. This directly embodies **retrying the whole unit of work**.

~~~javascript
await runTransaction(db, async (tx) => {
  const stockSnap = await tx.get(stockRef);

  if (!stockSnap.exists()) {
    throw new Error("INVENTORY_MISSING");
  }

  const available = stockSnap.data().available;
  if (available < requestedQuantity) {
    throw new Error("INSUFFICIENT_STOCK");
  }

  tx.update(stockRef, {
    available: available - requestedQuantity
  });
  tx.set(bookingRef, {
    commandId: stableCommandId,
    quantity: requestedQuantity,
    status: "RESERVED"
  });
});
~~~

This illustrates SDK structure; real deployments must respect read-before-write rules, time limits, write/byte limits, and security rules. Ensure `bookingRef` and `stableCommandId` are derived idempotently rather than generating fresh IDs on each callback run.

### 15.1. Do Not Retain Snapshots from Prior Callbacks

When a transaction retries, the fresh callback must re-read `stockRef`. Avoid caching `available` in an outer variable across conflict retries.

### 15.2. Never Run Side Effects Inside Callbacks

A callback retrying 3 times can emit analytics events, charge cards, or send emails 3 times if unseparated. Never equate callback invocation count with committed transaction count.

### 15.3. Transactions Differ from Batched Writes

Batched writes of multiple documents lack read–modify–write callbacks and conflict-retry semantics. Choose the API based on real guarantees rather than inferring transaction behavior from the word "batch."

## 16. Cosmos DB: Retrying Within the Right Logical Partition

In Azure Cosmos DB for NoSQL, transactional batches and stored procedures are bounded by a **logical partition** per API support. `ETag`/`If-Match` detects optimistic concurrency conflicts per item.

~~~text
Transaction batch:
    Update Order O-100
    Create OrderLine O-100/I-3
    Update Order total/version

Condition: items share the same logical partition
per the actual partition key and API used.
~~~

### 16.1. Retries Cannot Widen Scope

If `OrderLine` sits in another logical partition, retrying the batch 10 times will never make it a cross-partition transaction. That is a **scope-modeling error**, not a transient conflict.

### 16.2. Stale ETag Differs from Transient Throttling

An `If-Match` failure means the record changed: re-read, re-validate the command, and build a new condition if still valid. Throttling calls for backoff/capacity handling. Never lump both into one unconditional retry.

### 16.3. Multi-Region Needs Its Own Contract

A single-partition transaction in one region does not automatically guard an invariant if other regions accept writes and reconcile under different semantics. Test against real topologies, not only a local emulator.

## 17. Couchbase: Attempts and Transaction Cleanup

Couchbase SDK transactions track attempts, staging, commits, and cleanup explicitly. For callback retries:

- Re-run all dependent reads, modifies, and writes inside the fresh attempt.
- Never carry staged transaction state from an earlier attempt into a new one.
- Keep non-idempotent external side effects out of callbacks.
- Never assume a timeout equals an abort when commit outcome is ambiguous.
- Consult your SDK version's docs on timeouts, durability, cleanup, and error classification.

### 17.1. Testing Under Conflict

Have two transactions modify Inventory concurrently. Force both to read the same version; one commits while the other retries or aborts per contract. Verify zero duplicate bookings or negative stock once all attempts resolve.

### 17.2. Testing Mid-Commit/Cleanup Node Crash

In-flight staged mutations or metadata must be handled by the engine/SDK per protocol. Never manually delete transaction metadata thinking it looks like garbage; doing so can break recovery.

## 18. Cassandra/ScyllaDB: LWT Conflicts and Batches

In Cassandra/ScyllaDB, CQL `IF` clauses execute lightweight transactions (LWT) within supported scope.

~~~sql
UPDATE inventory
SET available = 3,
    version = 8
WHERE warehouse_id = 'W-1'
  AND sku = 'SKU-A'
IF version = 7;
~~~

`[applied] = false` indicates the condition failed; never blindly retry the exact same statement forever. Re-read the current version and re-evaluate the command against invariants.

### 18.1. LWT Does Not Replace Arbitrary Cross-Partition Transactions

A logged batch or sequence of LWTs across different partitions **is not automatically a globally serializable transaction**. If two records must commit together, verify exact batch/transaction contracts or use a different workflow/DB.

### 18.2. Paxos and Contention

LWT incurs coordination overhead, and many writers contending on one partition/key drive up latency. Jittered bounded retries stabilize load; extreme hot keys still require queues or quotas.

### 18.3. Timeouts Do Not Prove LWT Failed to Commit

If the response drops, read authoritative state or use command identity to determine whether the mutation applied rather than firing an unguarded new effect.

## 19. Redis: `WATCH`/`MULTI`/`EXEC` and Retrying the Full Logic

Redis supports OCC using `WATCH`:

~~~text
WATCH inventory:SKU-A
available = GET inventory:SKU-A

if available < requested:
    UNWATCH
    return INSUFFICIENT

MULTI
DECRBY inventory:SKU-A requested
EXEC
~~~

If a watched key changed, `EXEC` aborts the transaction. The client must:

~~~text
1. WATCH again.
2. GET the current value again.
3. Re-check available >= requested.
4. Run MULTI/EXEC again.
~~~

Merely re-calling `EXEC` without re-running read/check breaks the OCC model.

### 19.1. Do Not Confuse EXEC Aborts with Runtime Errors

Redis `MULTI`/`EXEC` has specific semantics: a runtime command error inside `EXEC` does not automatically roll back prior executed commands like a SQL transaction. Read documentation carefully and never rely on it for invariants it does not guard.

### 19.2. Atomic Scripts Still Need Idempotency

A Lua script checking and decrementing stock is atomic inside Redis, yet if the response drops after deduction, retrying without a `reservationId` can deduct twice. Atomicity alone does not yield exactly-once business processing.

### 19.3. Cluster and Durability

When keys span multiple hash slots, verify multi-key rules under Redis Cluster. AOF/RDB persistence and failover have separate durability semantics; a successful `EXEC` does not automatically prove durable quorum replication.

## 20. Transactional Key–Value Stores: Retrying Read/Write-Set Conflicts

Systems like FoundationDB provide multi-key/range transactions with optimistic conflict detection and dedicated retry APIs. The pattern looks like:

~~~text
retryLoop:
    begin transaction
    read keys/ranges needed for invariant
    compute candidate writes
    attempt commit
    on documented retryable conflict:
        follow SDK retry policy
        re-execute all reads and writes in new attempt
~~~

When using retry helpers, check **read/write conflict range** semantics, timeouts, byte limits, and unknown-commit-outcome handling. Never copy a retry policy straight from MongoDB or Firestore into a different transactional KV store.

## 21. Idempotency Must Be Designed per Command, Not per Attempt

### 21.1. One Command May Span Multiple Transaction Attempts

~~~text
commandId = reserve-9001

Attempt 1: conflict, rollback
Attempt 2: conflict, rollback
Attempt 3: commit reservation
HTTP response: timeout
Attempt 4? Never assume uncommitted.
~~~

The application must look up `commandId` to see if the reservation already exists. When the transaction atomically saves `reservationId=reserve-9001` alongside deducting stock, retries of the same command return the stored outcome.

### 21.2. At-Least-Once Delivery Is Normal

HTTP clients, message brokers, and workflow engines all redeliver commands. Therefore, transaction retry logic must live inside an **idempotent system**, not just a catch-exception block.

### 21.3. SDK Tokens Differ from Business IDs

An SDK transaction token may remain valid only for a brief window or single invocation. Business `commandId`s must persist long enough to deduplicate across client restarts, worker replays, network timeouts, and separate API calls.

### 21.4. Define Responses When a Command Already Processed

If same `commandId` and same payload:

~~~text
return prior committed result
~~~

If same `commandId` with a different payload:

~~~text
reject as idempotency key reused inconsistently
~~~

If the command is currently processing:

~~~text
return IN_PROGRESS / retry-later according to API contract
~~~

Never reuse the same idempotency key for two different intents just because they share the same user or SKU.

## 22. Transaction Retries and the Outbox

Suppose creating an Order and Outbox entry inside a transaction:

~~~text
BEGIN
  INSERT Order(O-100)
  INSERT Outbox(
      eventId = OrderCreated:O-100,
      type = OrderCreated
  )
COMMIT
~~~

If an attempt conflicts and aborts, **neither Order nor Outbox from that attempt commits** within the atomic scope. Retrying the callback re-runs both statements.

After commit, a relay reads the Outbox and publishes events. If the relay crashes after publishing before marking sent, it can republish the event. Consumers must deduplicate by `eventId`/aggregate version.

### 22.1. Stable Event IDs Across Attempts

If every attempt generates a fresh random event ID and hits an unknown commit outcome, retries can emit duplicate logical events. Deriving event IDs from `commandId` and `eventType` aids deduplication alongside source uniqueness and version/ordering handling.

### 22.2. Outbox Must Share the Same Transaction Scope

If Order and Outbox sit in two partitions in a DB supporting only single-partition transactions, putting both writes in one function still fails to protect "Order commits iff Outbox exists." Retrying harder cannot patch a **scope gap**.

### 22.3. Never "Publish Then Commit"

Publishing to a broker before DB commit lets consumers see `OrderCreated` even if the DB transaction aborts. Committing first and publishing outside the transaction loses events if the worker crashes. Outbox or suitable CDC solves this dual-write problem.

## 23. Money Transfers: Separating the Full UoW from Unknown Outcomes

Suppose:

~~~text
Account A = 200
Account B = 100
Transfer T-100: 50 from A to B.
~~~

A transaction designed as:

~~~text
BEGIN
  ASSERT Transfer(T-100) not yet committed
  ASSERT A.balance >= 50
  UPDATE A.balance -= 50
  UPDATE B.balance += 50
  INSERT Ledger(T-100, A, B, 50)
COMMIT
~~~

### 23.1. Conflict on Account A

Another transfer debits A first. If transaction T-100 aborts, a retry **must never credit only 50 to B**. Start over by reading A/B/ledger or applying atomic predicates per isolation design, committing the whole group when conditions hold.

### 23.2. Unknown Commit on Lost ACK

If T-100 committed and the response dropped, re-invoking the transfer with a **new `transferId`** risks transferring money twice. Reconcile T-100 using its stable ID and proceed only after establishing state.

### 23.3. Cross-Service Transfers

If A and B sit in two services without a shared transaction, wrapping two HTTP calls in a retry loop does not turn the UoW into a DB transaction. You need durable business ledgers/protocols, idempotency, settlement, and reconciliation.

### 23.4. Monetary Precision

Use integer minor units or decimals per contract, never arbitrary floating-point arithmetic. Even clean retries break invariants if rounding drifts.

## 24. Case Study: Ticketing and Reservations

An event ticketing system has:

~~~text
Seat(seatId, status, version)
Booking(bookingId, seatId, customerId, price)
Coupon(code, remainingUsage)
Outbox(eventId, type, bookingId)
~~~

Command:

~~~json
{
  "commandId": "booking-9001",
  "customerId": "C-12",
  "seatId": "A1",
  "coupon": "SAVE10",
  "agreedMaxTotal": 100
}
~~~

### 24.1. Transaction Attempt

~~~text
1. Read Seat A1, price, and Coupon.
2. Check Seat available and Coupon remainingUsage > 0.
3. Calculate total, ensure total <= agreedMaxTotal.
4. Change Seat to HELD with concurrency protection.
5. Decrement Coupon usage atomically.
6. Insert Booking(commandId).
7. Insert Outbox(eventId derived from commandId).
8. Commit.
~~~

"Coupon still has uses remaining" must also be protected at commit, not merely read and decremented from a stale snapshot.

### 24.2. If Attempt 1 Aborts

Attempt 2 re-reads Seat and Coupon. If Seat is taken, return `SEAT_UNAVAILABLE`. If Coupon ran out, return `COUPON_EXHAUSTED`. Never push through a Booking with an expired/exhausted coupon.

### 24.3. If Commit Outcome Is Unknown

Look up `commandId=booking-9001` at the authoritative source. If Booking exists and all invariants committed, return the existing `bookingId`. If still inconclusive, report verifying/pending—never create a second booking with another ID.

### 24.4. If Scope Exceeds One Transaction

Seat may live in one partition, Coupon in another, and Booking in a separate service. Without a shared DB transaction, coordinate seat/coupon holds using idempotency, deadlines, and compensation. Never expect retrying a Booking transaction to protect a Coupon in another store automatically.

## 25. Testing: Proving Whole-Unit-of-Work Retries

Happy-path tests only verify clean first-try commits. You must engineer controlled conflicts.

### 25.1. Two Writers on the Same Version

~~~text
Initial Order version = 7.

T1 reads v7.
T2 reads v7.
T1 commits v8.
T2 attempts commit using v7 -> conflict.
~~~

Expectations:

- Zero silent lost updates.
- T2's attempt aborts or fails condition per contract.
- If T2 retries, it re-reads current version and re-evaluates the command.
- Never reapply changes derived from v7 bypassing v8.

### 25.2. Testing Whole-Transaction Retry Rather Than a Single Write

Set up two records A/B and an invariant:

~~~text
Total = A + B.
T1 reads A, B and computes an update for both.
T2 modifies A before T1 commits.
T1 aborts and retries.
~~~

Verify the retry attempt **re-reads both A and B** and recomputes dependent values. Use transaction tracing or test hooks if the SDK provides them; checking final state alone might not prove the callback truly re-executed.

### 25.3. Testing Write Skew

Two doctors on call:

~~~text
T1 reads A=true, B=true -> update A=false.
T2 reads A=true, B=true -> update B=false.
~~~

If the invariant requires "at least one doctor on call," a properly scoped serializable transaction aborts one. Under snapshot isolation guarding only write–write conflicts, two transactions writing different records can both commit; retrying cannot patch an **insufficient isolation contract**. Test against the exact isolation the DB promises.

### 25.4. Testing Unknown Commit Outcomes

Inject a network failure after DB commit before the client receives ACK. Expect the app to **reconcile via `commandId`** or continue the valid commit protocol without issuing a second command.

### 25.5. Testing Callback Side Effects

Trigger a conflict forcing transaction callback retries, then verify **zero direct payment/email calls ran inside the callback**. Measure attempt counts separately from committed events/charges.

### 25.6. Testing Duplicate Requests

Send two concurrent requests with the same `commandId`. Expect one business result and consistent responses (or `IN_PROGRESS` for one). Two distinct `commandId`s must still contend properly on stock/uniqueness invariants.

### 25.7. Testing Hot Keys

Fire 2,000 requests competing for 100 units; verify committed reservations never exceed 100, inspect attempt/retry distributions, p95/p99, throttling, and completion time. Verify not only that 100 succeeded, but that all 1,900 remaining requests were classified accurately.

### 25.8. Testing Deadlines

Force continuous transaction conflicts. Ensure retries halt within the configured budget, returning an error or appropriate status rather than hanging indefinitely.

## 26. Fault Injection and Failover Testing

Logical conflicts and infrastructure faults can happen together. Include:

| Fault | Expectation to Verify |
|---|---|
| Process killed before commit | Uncommitted attempt leaves zero partial state |
| Response lost right after commit | Unknown outcome reconciles without duplicates |
| Leader failover after ACK | Data survives per chosen durability contract |
| Lagging read replica | Verification reads use appropriate consistency |
| Network partition | Retries/backoff honor availability/consistency contract |
| Throttling | No retry storms or missed deadlines |
| Disk full / transaction too large | Classified cleanly; not retried like a conflict |
| Message broker redelivery | Consumers stay idempotent |
| Saga worker crashes mid-step | Workflow recovers and compensates |
| Multi-region simultaneous writers | Never assume local CAS protects global invariants |

### 26.1. Never Confuse Timeouts with Aborts

Simulating a dropped response **after a successful commit** differs completely from forcing the DB to abort before commit. Both tests must assert distinct expected outcomes.

### 26.2. Killing a Process Is Not Power Failure

Killing a process leaves OS page caches intact. Testing power-loss durability requires an appropriate fault model and authorized environment. Never claim "zero data loss on power outage" based solely on `kill -9` service tests.

### 26.3. Test on the Target Topology

A local emulator or single-node test never proves behavior for sharded clusters, replica sets, or multi-region deployments. Record DB version, SDK, configuration, write/read concerns, region topology, and fault type in every report.

### 26.4. Never Disrupt Production Recklessly

Node-kill, network-blackhole, disk-full, and failover drills belong in isolated, authorized test environments with synthetic data, resource caps, cleanup, and automatic abort thresholds.

## 27. Java Barrier Test Harness for Conflicts

JUnit 5 example forcing two commands to start together:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.*;
import org.junit.jupiter.api.Test;

class ReservationConcurrencyTest {

    private final ReservationTestAdapter adapter =
        TestEnvironment.reservationAdapter();

    @Test
    void concurrentReservationsMustNotOversell() throws Exception {
        adapter.resetStock("SKU-RACE", 5);

        CountDownLatch ready = new CountDownLatch(2);
        CountDownLatch start = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(2);

        Callable<ReservationOutcome> first = () -> {
            ready.countDown();
            start.await();
            return adapter.reserve("SKU-RACE", "R-A", 4);
        };
        Callable<ReservationOutcome> second = () -> {
            ready.countDown();
            start.await();
            return adapter.reserve("SKU-RACE", "R-B", 3);
        };

        try {
            Future<ReservationOutcome> a = pool.submit(first);
            Future<ReservationOutcome> b = pool.submit(second);

            assertTrue(ready.await(5, TimeUnit.SECONDS));
            start.countDown();

            ReservationOutcome oa = a.get(15, TimeUnit.SECONDS);
            ReservationOutcome ob = b.get(15, TimeUnit.SECONDS);

            // UNKNOWN must be reconciled before concluding.
            assertNotEquals(ReservationOutcome.UNKNOWN, oa);
            assertNotEquals(ReservationOutcome.UNKNOWN, ob);

            assertEquals(
                1,
                (oa == ReservationOutcome.RESERVED ? 1 : 0)
                + (ob == ReservationOutcome.RESERVED ? 1 : 0)
            );
            assertEquals(5, adapter.reservedTotal("SKU-RACE")
                + adapter.available("SKU-RACE"));
        } finally {
            pool.shutdownNow();
        }
    }
}

enum ReservationOutcome {
    RESERVED, INSUFFICIENT, UNKNOWN
}

interface ReservationTestAdapter {
    void resetStock(String sku, int available);
    ReservationOutcome reserve(String sku, String commandId, int quantity);
    int reservedTotal(String sku);
    int available(String sku);
}
~~~

`TestEnvironment` is an assumed team-provided fixture. The test is meaningful only when the adapter talks to the real target DB/topology with unique IDs, isolated cleanup, and authoritative source reads.

### 27.1. A Barrier Does Not Guarantee a Conflict Actually Occurred

The latch aligns start times, yet thread scheduling or networking can still serialize commands cleanly. To prove post-conflict retry logic, inject a test hook at snapshot-read time or a controlled fault/abort injector returning **known aborts**. Never claim conflict retries are tested solely because you spawned two threads.

### 27.2. Avoid Misplacing Barriers Inside SDK Auto-Retries

If a callback retries while the peer thread already exited the barrier, waiting on the barrier on every retry attempt will deadlock the test. Apply barriers only on the first attempt or adjust control flow per attempt.

### 27.3. Verify Results at the Authoritative Source

After all attempts/timeouts finish, read records from the authoritative source with appropriate consistency to check invariants. Client responses alone never prove overall system state is sound.

## 28. Production Observability: Attempt Counts Are Not Committed Transactions

Useful metrics:

| Metric | Question Answered |
|---|---|
| Transaction attempts started | How many attempts does an average command take? |
| Known retryable aborts | Which conflicts are being retried? |
| Business precondition failures | Are business rejections being blind-retried? |
| Commit successes | How many commands confirmed commits? |
| Unknown commit results | How many outcomes needed reconciliation? |
| Reconciliation duration | How long does reconciliation take? |
| Retry count distribution | p50/p95/p99 attempts per command |
| Backoff total time | How much latency comes from retry backoff? |
| Transaction p95/p99 | Per-attempt vs. end-to-end command duration |
| Hot key/partition contention | Which keys drive the most conflicts? |
| Duplicate commands prevented | How effective is deduplication? |
| Outbox/consumer lag | How far behind are downstream events? |
| Saga compensation backlog | Are compensations piling up? |
| Invariant violations | Oversells, duplicate Orders, negative balances |

### 28.1. Correlation IDs and Attempt IDs

Tracing structure:

~~~text
commandId = checkout-7281
traceId = trace-401

attempt=1:
    txId=tx-a, outcome=KNOWN_CONFLICT

attempt=2:
    txId=tx-b, outcome=COMMIT_UNKNOWN

reconciliation:
    commandId=checkout-7281, result=COMMITTED
~~~

Keeping `commandId` stable while logging distinct `attemptId`s pinpoints timeout/retry root causes. Never log tokens, payment details, or unnecessary sensitive payloads.

### 28.2. High Conflict Rates May Point to a Data-Model Issue

If every flash-sale request updates one stock document, raising `maxAttempts` makes things worse. Consider:

- Atomic conditional decrements instead of unnecessary read–modify–write.
- Per-key single-writer queues.
- Pre-allocated shard quotas with controlled total invariants.
- Rate limiting and admission control.
- Splitting aggregates where invariants permit.

### 28.3. Measure Success Rates Honestly

Never report "99% transaction success" if each command took 20 attempts with 19 conflicts. Track both **attempt success rate** and **business command completion rate**, alongside end-to-end latency.

## 29. Common Pitfalls

### "If one statement fails, just retry that statement"

Wrong whenever the statement relies on state read earlier in the transaction. Re-run all dependent logic inside a fresh transaction.

### "Since the transaction is open, reuse cached values after conflict"

No. State changed and invariants must re-evaluate against the authoritative source.

### "Transaction aborts mean the database is broken"

Not necessarily. Conflict aborts are often intentional behavior preserving isolation.

### "Serialization failures are the same as failed business rules"

No. One is a retryable schedule conflict; the other is often a steady-state business rejection.

### "Commit timeout means the transaction rolled back"

No. The commit may have succeeded while the ACK dropped.

### "On unknown commit, just re-run the body from scratch"

Dangerous if the same command already committed. Reconcile or resume the documented commit protocol first.

### "Transaction callbacks execute only once"

Many SDKs auto-retry; keep non-idempotent email/gateway calls out of callbacks.

### "With CAS, retried requests won't deduct stock twice"

CAS catches stale versions; it does not recognize a replayed command. You need `reservationId`/idempotency.

### "More retries will fix out-of-stock errors"

No. Failed business preconditions rarely heal just by waiting.

### "Increasing `maxAttempts` always improves throughput"

Hot keys trigger retry storms and spike p99. Use backoff/jitter and load shedding.

### "Saga retries work just like transaction retries"

No. In sagas, earlier steps may already be committed and require compensation/idempotency.

### "Snapshot isolation always prevents write skew"

No. Retries cannot fix an isolation contract that fails to protect the required invariant.

### "A wide-column logged batch is a cross-partition transaction"

Never assume this; read the product's exact atomicity/isolation guarantees.

### "Writing Order and Outbox in one method makes them transactional"

Only if both sit inside one DB-supported atomic boundary.

### "Spawning two threads guarantees reproducing races"

No. Inspect read/write schedules or force conflicts in a harness.

### "A read replica showing partial state proves the source transaction broke"

Not necessarily. Check read consistency and the authoritative source.

### "Starting a new transaction after failover means the old command didn't commit"

No. Failovers and dropped responses leave unknown outcomes.

## 30. Checklist for Designing Unit-of-Work Retries

| Question | Decision |
|---|---|
| What is the business command? | Command name, ID, immutable intent |
| Which invariants must hold? | Stock, state transitions, unique keys, ledger |
| Where is the atomic boundary? | Item / partition / multi-item / cluster |
| Is isolation strong enough? | Write conflicts, write skew, phantoms |
| Which reads are decision-dependent? | Must re-read on retry |
| Does the SDK auto-retry callbacks? | Who owns the retry loop |
| Which errors confirm abort? | Official product codes/labels |
| Which errors are business rejections? | Never blind-retry |
| Can commit outcome be UNKNOWN? | Reconciliation / commit-retry protocol |
| How is deduplication keyed? | `commandId` / `reservationId` / `eventId` |
| Which side effects live outside the DB? | Outbox / idempotent workflows |
| What is the retry budget? | Max attempts, elapsed time, per-attempt timeout |
| How is backoff configured? | Jitter, `maxDelay`, retry-after |
| How are failures classified and metered? | Conflicts, unknowns, business failures |
| Can hot keys overload? | Queues / quotas / admission control |
| Which tests catch regressions? | Barriers, fault injection, idempotency |
| Are there multi-region writers? | Replication/consistency contract |

### 30.1. Sample Decision Summary

~~~text
Use case: Reserve ticket seat
Business commandId: booking-9001 (stable across retries)
Atomic owner: Seat + Booking + Outbox in supported transaction scope
Preconditions: Seat AVAILABLE; quote within agreed price
Retryable: confirmed serialization abort / documented write conflict
Nonretryable: seat unavailable; invalid coupon; forbidden
Unknown commit: query booking by commandId, or follow SDK commit protocol
External effects: payment and email outside callback
Backoff: bounded exponential with jitter
Overall budget: fixed per API SLO
Monitoring: conflicts per seat, attempts, p99, unresolved commits
Tests: two customers same seat; commit ACK lost; callback rerun
~~~

## 31. Practice Exercises

### Exercise 1 — Retry One Statement or the Whole UoW?

A transaction reads Inventory=10, computes a loyalty discount, deducts 3, and creates an Order. It aborts when another writer updates Inventory and loyalty status.

Identify every read/check that must rerun in the new attempt. Explain why retrying only `INSERT Order` with the old discount is wrong.

### Exercise 2 — Known Abort vs. Unknown Commit

Build a state machine for `ReserveStock` when: (a) DB reports serialization failure and confirmed abort; (b) client times out right after COMMIT; (c) business predicate `available` is insufficient.

Which cases permit which kind of retry? When must you reconcile by `commandId`?

### Exercise 3 — Auto-Retrying Callbacks

A Firestore or MongoDB transaction callback calls a payment gateway after deducting stock. The callback re-executes due to a write conflict.

Trace the path leading to duplicate charges and redesign it with an outbox and idempotent payment workflow.

### Exercise 4 — Idempotency

An HTTP client sends `checkout-7281` three times; the first committed the Order while the ACK dropped.

Design the unique key, stored result record, `IN_PROGRESS` handling, and response when payload changes under the same `commandId`.

### Exercise 5 — Write Skew

Two doctors are on call; each transaction turns off its own shift after reading the other is on call. Under snapshot isolation permitting write skew, both commit.

Why can't retries solve this? Propose serializable transactions or a shared aggregate preserving the invariant.

### Exercise 6 — Hot Keys

500 requests contend for a SKU with 30 items left; CAS conflicts repeat.

Design bounded retries with jitter, measure attempts/command, p99, and throughput, and specify when to switch to queues or quotas.

### Exercise 7 — MongoDB

For a transaction updating Inventory, inserting Order, and inserting Outbox, distinguish handling `TransientTransactionError` vs. `UnknownTransactionCommitResult` per driver guidance. Explain why callbacks must have no external side effects.

### Exercise 8 — DynamoDB

A `TransactWriteItems` call with condition `available >= quantity` fails. How do you distinguish insufficient stock from a transaction conflict? On retry, which stable IDs must stay fixed and why must you never split the transaction into two requests?

### Exercise 9 — Redis WATCH

Two clients both WATCH a stock key; one runs EXEC first. What must the other client do to retry safely? Why is calling EXEC again without re-running WATCH/GET wrong?

### Exercise 10 — Cross-Service Checkout

Order and Inventory live in two databases; Payment uses a third-party gateway. Design a saga covering reserve, authorize, confirm/cancel, and release/refund with durable state, idempotency, and retry-stopping conditions.

### Exercise 11 — Concurrency Test

Design a JUnit test using a barrier so two workers both read version 7 and attempt commit. Include observing retry attempts, verifying final authoritative state, and handling barrier deadlocks when SDKs auto-retry.

### Exercise 12 — Fault Injection

Simulate killing the process before COMMIT vs. dropping the response after COMMIT. What differing expected outcomes must each test assert? Why doesn't process kill prove power-loss durability?

### Exercise 13 — Multi-Region

Two regions simultaneously receive requests to reserve 10 units when total stock is 15 and replication lags.

Check local CAS contracts against the global invariant, design single-writer or regional quotas, and outline failover reconciliation.

### Exercise 14 — Price Protection

Customer agreed to price 100; transaction aborts. The retry reads price 120.

Write the business precondition preventing silent price increases, and define the API response when price changed.

### Exercise 15 — Reviewing a Retry Loop

A piece of code catches every exception, sleeps 100 ms, and reruns the entire checkout up to 100 times. Point out all flaws in exception classification, unknown commits, payment side effects, retry storms, missing deadlines, and missing `commandId`; propose a replacement design.

---

**Conclusion:** In NoSQL, transaction conflicts are usually a data-protection mechanism rather than simply "a DB failure." When an attempt **definitely aborted** due to a retryable conflict, the safe response is to **open a fresh attempt and rerun all dependent reads, checks, and writes inside the atomic boundary**, with explicit backoff and budgets. Yet **business rejections are not errors to blind-retry**, and **unknown commit outcomes must never be assumed rolled back**. A resilient design combines **properly scoped isolation/durability contracts, stable business `commandId`s, idempotency, side effects kept out of callbacks, outboxes/sagas beyond transaction scope, and intentional concurrency/fault tests**. Only by separating these cases do retries genuinely improve resilience instead of duplicating business actions or breaking invariants.
