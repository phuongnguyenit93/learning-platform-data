# Defining the Scope of Updates Requiring Atomicity

## 1. Why Define Scope Before Choosing a Transaction Mechanism?

In a Java application, one business operation often mutates multiple pieces of data: creating an order, reserving stock, recording payment, adding history rows, saving events, and sending notifications. If the program stops mid-flight, some steps may succeed while others fail. The design question is: **which changes must succeed or fail together?**

This is the problem of **defining the atomic update boundary**. Business rules determine the boundary before choosing JDBC, JPA, Spring Data, SQL, or storage technology.

Example when reserving inventory:

1. Create a `reservation` row with the customer's request key.
2. Decrement available quantity in stock.
3. Save a `ReservationCreated` event for downstream processing.
4. Send a confirmation email.

If step 1 succeeds while step 2 fails, the system holds a reservation without reserved inventory. If step 2 succeeds while step 1 fails, inventory is deducted without a corresponding reservation. If the email sends while the database rolls back, the customer receives confirmation for a nonexistent booking.

Therefore, in a system using **one transactional database**, you typically put **the reservation insert, inventory update, and event intent (outbox)** inside the same transaction. Email delivery occurs outside the transaction via a retryable mechanism.

Not every step in a use case belongs—or can belong—inside the same transaction. Expanding transaction boundaries indefinitely lengthens lock hold times, increases contention and timeout risk, and complicates distributed execution.

## 2. Precise Definition of Atomicity

**Atomicity** (the A in ACID) means a group of transactional operations is treated as **one all-or-nothing unit**: when the transaction completes, the group's changes either commit together or roll back upon failure according to the storage engine's mechanics.

Distinguish related properties:

| Property | Question answered | Example |
|---|---|---|
| **Atomicity** | Which changes must commit or roll back together? | Deducting stock and inserting the reservation succeed together |
| **Consistency** | Do post-transaction states satisfy constraints and invariants? | No negative stock or unbalanced accounts |
| **Isolation** | How may concurrent transactions observe or overwrite each other? | Two requests cannot sell the same last item |
| **Durability** | After commit is confirmed, which failures does data survive? | Committed rows survive DB restart under supported failure models |

**Atomicity alone does not create correctness.** A transaction full of wrong SQL can still commit atomically while corrupting balances. Conversely, valid checks in Java across two independent transactions can still leave partial state.

**A local transaction does not cover external side effects.** HTTP calls, emails, payment gateways, file writes, or broker publishes typically do not roll back just because a database rolls back. Cross-system consistency requires dedicated coordination and failure handling.

**Do not substitute atomicity for isolation.** Reading stock, seeing 1 left, and creating a reservation in one transaction is still unsafe if two concurrent transactions both read first and then write without proper concurrency control.

## 3. Starting from Business Invariants

An *invariant* is a condition that must always be true at **points where the system promises a valid state**, typically after each transaction commit.

Examples:

- No committed `reservation` exists without a corresponding deducted stock quantity.
- Total reserved quantity never exceeds recorded sellable capacity.
- Each `request_id` results in at most one successful reservation effect.
- A money transfer records both matching debit and credit entries together.
- A `PAID` status appears only once business payment-confirmation preconditions hold.
- Every critical committed change has an outbox event so downstream consumers can be notified.

Not all invariants fit into one simple transaction. Yet to find atomic boundaries, start with this question:

> If execution halts immediately after **any** write step, which subsets of changes must never exist independently?

### 3.1. Building a Dependency Table

Suppose reservation creation consists of:

| Step | Operation | Risk if committed independently? | Initial decision |
|---|---|---|---|
| A | Insert `reservation` | Reservation exists with no stock deducted | Same transaction as B |
| B | Decrement `stock.available` | Stock deducted without traceable reservation | Same transaction as A |
| C | Insert `outbox` | A+B commit with no record of event to publish | Same transaction as A+B |
| D | Publish message to broker | Broker receives message even if DB rolls back | Execute post-commit via outbox |
| E | Send email | Cannot unsend an already-sent email | Async task with duplicate handling |
| F | Update analytics dashboard | Immediate accuracy not strictly required | Derived data, updated asynchronously |

Decisions rest on **business commitments**. If sending an email were legally/contractually required before finishing a step, the application could use an intermediate `PENDING_NOTIFICATION` state and confirmation workflow; that still does not make email rollback-able by the database.

### 3.2. Atomic Boundary Diagram

```mermaid
flowchart TD
    REQ["Reservation request"]
    subgraph TX["Single database transaction"]
        R["INSERT reservation"]
        S["Conditional UPDATE stock"]
        O["INSERT outbox"]
        R --> S --> O
    end
    COMMIT{"COMMIT succeeded?"}
    PUB["Outbox publisher"]
    BROKER["Message broker"]
    EMAIL["Email / notification"]
    FAIL["Rollback / return error or reconcile"]

    REQ --> R
    O --> COMMIT
    COMMIT -->|Yes| PUB
    COMMIT -->|No| FAIL
    PUB --> BROKER --> EMAIL
```

Arrows depict conceptual order. In practice, the publisher is an independent process polling committed outbox rows rather than receiving a guaranteed callback from inside the transaction.

## 4. Step-by-Step Method to Identify Atomic Boundaries

### Step 1 — Define the Business Operation and Completion Point

Define what the user asked for: "reserve 2 items", "transfer 100,000 VND", "cancel registration", "update address". Avoid mechanically equating API calls or repository classes with transaction boundaries.

Clarify the response semantics. For example, `201 Created` after commit differs from `202 Accepted` when an operation is only queued for later execution.

### Step 2 — Write Invariants as Verifiable Statements

Instead of "data must be consistent", write: "No `CONFIRMED` order exists without recorded reserved stock", or "Each `transfer_id` has one balanced set of ledger entries".

Clear invariants expose which mutations belong together.

### Step 3 — List Every Write and Authoritative Source

Specify where each mutation lands: which table, database, object store, cache, broker, or partner system. Never assume two repositories share a transaction if they use different `DataSource` instances or databases.

### Step 4 — Identify "Cannot Commit Separately" Pairs

If A committing while B rolls back violates an invariant, mark A and B for the same atomic boundary **if the storage system supports it**. Within one transactional database, use a transaction and matching constraints.

If A and B reside in independent stores, adjust the workflow/business contract or use specialized coordination; a plain `@Transactional` annotation does not merge multiple systems into one distributed transaction.

### Step 5 — Identify Steps That Can Be Asynchronous

Spot post-commit, retryable, or derived steps: email, search indexes, analytics, cache invalidation, notifications.

If an external step must finish before business completion, consider a **state machine** (such as `PENDING → COMPLETED`) with a recoverable confirmation workflow.

### Step 6 — Assess Contention, Failures, and Performance Budget

For each boundary: how many rows are locked, how long is the transaction open, are deadlocks possible, what isolation suffices, and how many safe retries remain? Larger boundaries simplify local consistency at the cost of lock contention and failure probability.

### Step 7 — Design Verification

Test crashes before SQL, after SQL, before commit, and after commit but before client response. Test concurrent requests, retries with the same key, and dependency outages.

## 5. Example 1: Reserving Inventory in One Database

Suppose a PostgreSQL database stores stock levels and reservations. A request succeeds only if:

1. At least `quantity` units are sellable.
2. Stock decreases by exactly `quantity`.
3. A reservation row exists for the request.
4. An outbox event exists to sync other systems.
5. All of the above commit together.

### 5.1. Schema and Constraints

```sql
CREATE TABLE stock (
    sku TEXT PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0)
);

CREATE TABLE reservations (
    id UUID PRIMARY KEY,
    request_id UUID NOT NULL UNIQUE,
    sku TEXT NOT NULL REFERENCES stock(sku),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    reservation_id UUID NOT NULL REFERENCES reservations(id),
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ
);
```

Here:

- `CHECK (available >= 0)` forbids negative stock.
- `UNIQUE (request_id)` prevents two committed reservations for the same request key.
- Foreign keys enforce the link between reservations and SKUs.
- A transaction groups stock deduction, reservation creation, and outbox insertion.

SQL constraints form a vital safeguard when multiple write paths exist beyond a single Java service.

### 5.2. Why "Read Then Write" Is Not Enough

This logic does not protect against races on its own:

```java
Stock stock = repository.findBySku(sku);
if (stock.getAvailable() >= quantity) {
    repository.updateAvailable(sku, stock.getAvailable() - quantity);
    repository.insertReservation(...);
}
```

Two concurrent transactions reading `available = 1` both assume stock is sufficient. An unconditional overwrite lets both create reservations. Calling multiple repositories inside one transaction still requires proper **isolation or atomic updates**.

For a single stock row, a conditional update at the database is simpler:

```sql
UPDATE stock
SET available = available - :quantity
WHERE sku = :sku
  AND available >= :quantity;
```

Proceed only when updated row count equals 1. In PostgreSQL under `READ COMMITTED`, concurrent updates on the same row serialize via row locks and re-evaluate the predicate once unlocked; the second request cannot deduct once quantity drops below threshold.

### 5.3. JDBC: One Connection, One Transaction

This implementation illustrates an atomic boundary. All statements share one PostgreSQL `Connection`.

```java
import javax.sql.DataSource;
import java.sql.*;
import java.util.UUID;

public final class ReservationService {
    private final DataSource dataSource;

    public ReservationService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public UUID reserve(UUID requestId, String sku, int quantity)
            throws SQLException {
        if (requestId == null || sku == null
                || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid request");
        }

        try (Connection connection = dataSource.getConnection()) {
            connection.setTransactionIsolation(
                Connection.TRANSACTION_READ_COMMITTED);
            connection.setAutoCommit(false);

            try {
                UUID reservationId = UUID.randomUUID();
                int inserted;

                try (PreparedStatement ps = connection.prepareStatement("""
                    INSERT INTO reservations(id, request_id, sku, quantity)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT (request_id) DO NOTHING
                    """)) {
                    ps.setObject(1, reservationId);
                    ps.setObject(2, requestId);
                    ps.setString(3, sku);
                    ps.setInt(4, quantity);
                    inserted = ps.executeUpdate();
                }

                if (inserted == 0) {
                    // Same request_id: return existing result only if payload matches.
                    try (PreparedStatement ps = connection.prepareStatement("""
                        SELECT id, sku, quantity
                        FROM reservations WHERE request_id = ?
                        """)) {
                        ps.setObject(1, requestId);
                        try (ResultSet rs = ps.executeQuery()) {
                            if (!rs.next()) {
                                throw new SQLException("Request is unresolved");
                            }
                            if (!sku.equals(rs.getString("sku"))
                                    || quantity != rs.getInt("quantity")) {
                                throw new IllegalArgumentException(
                                    "request_id reused with different data");
                            }
                            UUID existing = (UUID) rs.getObject("id");
                            connection.rollback();
                            return existing;
                        }
                    }
                }

                int changed;
                try (PreparedStatement ps = connection.prepareStatement("""
                    UPDATE stock
                    SET available = available - ?
                    WHERE sku = ? AND available >= ?
                    """)) {
                    ps.setInt(1, quantity);
                    ps.setString(2, sku);
                    ps.setInt(3, quantity);
                    changed = ps.executeUpdate();
                }

                if (changed != 1) {
                    throw new IllegalStateException("Insufficient stock");
                }

                try (PreparedStatement ps = connection.prepareStatement("""
                    INSERT INTO outbox_events
                        (event_id, reservation_id, event_type, payload)
                    VALUES (?, ?, 'RESERVATION_CREATED',
                        jsonb_build_object(
                            'reservationId', ?, 'sku', ?, 'quantity', ?))
                    """)) {
                    ps.setObject(1, UUID.randomUUID());
                    ps.setObject(2, reservationId);
                    ps.setString(3, reservationId.toString());
                    ps.setString(4, sku);
                    ps.setInt(5, quantity);
                    ps.executeUpdate();
                }

                connection.commit();
                return reservationId;
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }
}
```

Operations that must succeed together sit between `setAutoCommit(false)` and `commit()`. If stock is insufficient or outbox insertion fails, the exception handler rolls back all uncommitted changes.

In PostgreSQL, `INSERT ... ON CONFLICT DO NOTHING` on `request_id` followed by a read handles concurrent retries under `READ COMMITTED`. Retain idempotency records long enough per API contract and validate payload equality so the same key cannot mask differing parameters.

**Critical caveat:** If `commit()` times out or loses connectivity, the application may **not know** whether the database committed. A subsequent `rollback()` does not prove the prior commit did not happen. Clients must retry using the **same `request_id`** or query persisted state, never blindly generating a new business request.

### 5.4. Outbox and Message Delivery Path

An independent publisher polls committed outbox rows, publishes events to the broker, and marks them published.

```mermaid
sequenceDiagram
    participant C as Client
    participant API as Java service
    participant DB as PostgreSQL
    participant W as Outbox worker
    participant B as Broker

    C->>API: reserve(requestId)
    API->>DB: BEGIN
    API->>DB: INSERT reservation + UPDATE stock + INSERT outbox
    API->>DB: COMMIT
    DB-->>API: COMMIT success
    API-->>C: reservationId
    W->>DB: Poll committed outbox
    DB-->>W: ReservationCreated
    W->>B: Publish event
    B-->>W: Ack
    W->>DB: Mark event as published
```

If the worker crashes **after the broker receives the event but before marking the outbox row**, the event will be published again. Receivers must therefore enforce **idempotency by `event_id`**. An outbox guarantees business state and *publish intent* are stored atomically; it does **not** guarantee email or broker delivery happens exactly once.

## 6. Example 2: Money Transfer and Multi-Record Invariants

Transferring money from wallet A to wallet B has these business rules:

- Account A has sufficient balance.
- A decreases by exact transfer amount.
- B increases by exact transfer amount.
- A transfer record and ledger entries are written per accounting rules.
- The same `transfer_id` is never processed twice.

If balances live in the **same transactional database**, wrap all updates in one transaction. Conceptual outline:

```sql
BEGIN;

-- Ensure each transfer request is recorded only once.
INSERT INTO transfers(id, source_id, destination_id, amount, status)
VALUES (:transfer_id, :source, :destination, :amount, 'PENDING');

-- Conditional debit; require exactly 1 updated row.
UPDATE wallets
SET balance = balance - :amount
WHERE id = :source AND balance >= :amount;

-- If row count != 1: ROLLBACK, do not proceed.

UPDATE wallets
SET balance = balance + :amount
WHERE id = :destination;

-- If row count != 1: ROLLBACK.
-- Record balanced entries per chosen ledger model.
INSERT INTO ledger_entries(transfer_id, wallet_id, delta)
VALUES
    (:transfer_id, :source, -:amount),
    (:transfer_id, :destination, :amount);

UPDATE transfers
SET status = 'COMPLETED'
WHERE id = :transfer_id;

COMMIT;
```

These `BEGIN`/`COMMIT` statements are a **transaction sketch**, not a complete runnable SQL script: the application must check row counts, positive amounts, valid distinct accounts, exact numeric types, unique keys, ledger rules, and rollbacks on error. The sketch assumes corresponding tables and constraints exist.

If either wallet is missing or funds are insufficient, the entire transaction must roll back. Splitting this into two independent API calls risks debiting without crediting on mid-flight failure.

### 6.1. Lock Ordering and Deadlocks

Two opposing transfers A → B and B → A can lock rows in opposite order and deadlock. Reduce this risk by **locking accounts in deterministic order** (such as ascending ID) before updating and keeping transactions short. Databases can still detect deadlocks or serialization failures; the application must retry the **entire transaction** with a bounded policy under a stable request key.

Real payment systems often require immutable ledgers, double-entry validation, rounding policies, and reconciliation; updating balances on two rows alone does not cover all of those. The focus here is recognizing **the group of updates that must commit together**.

### 6.2. When Conditions Span Multiple Rows

Suppose a hospital shift schedule has the invariant "at least one doctor is always on call". Two concurrent transactions both read two doctors on call, and each removes a different doctor by updating **two separate rows**. Both doctors end up off duty.

Each transaction was atomic and did not overwrite the other's row; yet the invariant broke due to **write skew** under insufficient isolation.

Depending on DBMS and model, mitigate with `SERIALIZABLE` plus transaction retries on serialization failure, locking a shared coordinator row, or redesigning constraints so the database enforces the rule directly. Never assume a transaction automatically prevents every concurrency hazard.

## 7. Defining "One Transaction" in the Java Layer

### 7.1. Plain JDBC: Must Share the Same Connection

A JDBC connection with `autoCommit=false` normally defines a database transaction on that connection. Calling two repositories that acquire **two separate connections** and commit individually does not produce shared atomicity.

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        stockDao.reserve(connection, sku, quantity);
        reservationDao.create(connection, requestId, sku, quantity);
        outboxDao.append(connection, event);
        connection.commit();
    } catch (Exception e) {
        connection.rollback();
        throw e;
    }
}
```

This assumes DAOs accept the shared `Connection` and issue appropriate SQL. This defines **a clear transaction boundary**, rather than letting each DAO open connections and auto-commit per statement. In production code, attach any rollback failure as suppressed on the primary exception so the root cause is not hidden.

### 7.2. Spring `@Transactional`: Place at Use Case Level and Know How It Runs

A service might be structured as:

```java
@Service
public class ReservationApplicationService {
    private final StockRepository stockRepository;
    private final ReservationRepository reservationRepository;
    private final OutboxRepository outboxRepository;

    public ReservationApplicationService(
            StockRepository stockRepository,
            ReservationRepository reservationRepository,
            OutboxRepository outboxRepository) {
        this.stockRepository = stockRepository;
        this.reservationRepository = reservationRepository;
        this.outboxRepository = outboxRepository;
    }

    @Transactional
    public UUID reserve(ReserveCommand command) {
        UUID id = reservationRepository.createIfAbsent(command);

        stockRepository.decrementIfAvailable(
            command.sku(), command.quantity());

        outboxRepository.appendCreated(id, command);

        return id; // Transaction proxy commits when method completes normally.
    }
}
```

This is a **service organization sketch**, not drop-in runnable code: repositories must enforce validation, idempotency, row-count checks, constraints, and error handling. Verify a matching transaction manager is configured so repositories participate in the **same database transaction**.

Pay special attention to:

- `@Transactional` normally applies only when invoked **through the Spring proxy**; self-invocation within the same bean bypasses proxy advice by default.
- By default in Spring, unchecked exceptions (`RuntimeException`) and `Error` trigger rollback; checked exceptions do not unless `rollbackFor` or a custom policy is configured.
- `save()` or `flush()` does not equal commit. With a service-level transaction, commit happens when the proxied method exits normally.
- `Propagation.REQUIRES_NEW` starts an independent transaction; its commit **is not rolled back** if the outer transaction later fails.
- Work dispatched asynchronously to another thread, another service, or a `DataSource` outside the same transaction manager does not join the active transaction.
- Never keep a transaction open while waiting on HTTP calls, emails, UI interactions, or large file processing.

Verify actual runtime boundaries rather than reading annotations and assuming everything is atomic.

### 7.3. JPA Persistence Context and Flush

In JPA, mutating a managed entity may not emit SQL immediately. `flush()` synchronizes pending changes to the database **within the transaction**, which can still roll back. An assigned entity ID or calling `repository.save(entity)` is not proof of commit.

Example:

```java
@Transactional
public void updateOrder(UUID id) {
    OrderEntity order = entityManager.find(OrderEntity.class, id);
    order.markPaid();         // Mutates managed object in JVM.
    entityManager.flush();   // May emit SQL; not yet committed.
    outboxRepository.addPaidEvent(id);
    // Commit happens only when transaction finishes.
}
```

If the outbox write must commit alongside the order update, ensure the outbox uses the **same transaction manager and resource**. On rollback, in-memory Java object fields are not automatically reverted; never continue treating mutated objects as persisted state.

## 8. Local Boundaries vs. Distributed Boundaries

When all critical mutations reside in one transactional database, an all-or-nothing boundary is natural. When a business workflow spans databases, brokers, payment gateways, and file stores, atomicity **cannot casually stretch** across all systems.

| Scenario | Typical boundary | Managing external steps |
|---|---|---|
| Two tables in the same transactional DB | One DB transaction | Constraints, locks, commit/rollback |
| Update DB and emit event | DB update + outbox in one transaction | Publisher, idempotent consumer, retries |
| DB and email service | DB records state/send intent | Async worker; delivery status and reconciliation |
| Create order and call payment gateway | Local transaction per durable step | Saga/state machine, idempotency, pending state |
| Two independent databases | Local transaction per database | Distributed coordination or rethink ownership/source |
| Write DB and upload file to object storage | DB transaction for metadata and intent | Verified upload before/after workflow, cleanup and retries |

**Distributed transactions** (e.g., two-phase commit / 2PC) can coordinate multiple resources when all participants support them, at the cost of complexity, coordinator availability dependencies, and blocking risk. Do not treat 2PC as a default for microservices.

### 8.1. A Saga Is Not a Global ACID Rollback

Suppose flight booking spans multiple services:

```mermaid
flowchart TD
    START["Create booking PENDING"]
    A["Reserve flight seat"]
    B["Reserve hotel room"]
    C["Capture payment"]
    DONE["Booking CONFIRMED"]
    FAIL["A step failed"]
    COMP["Send compensation / refund / release"]
    REVIEW["Reconcile or manual handling"]

    START --> A --> B --> C --> DONE
    A --> FAIL
    B --> FAIL
    C --> FAIL
    FAIL --> COMP
    COMP --> REVIEW
```

Each service commits only local changes. If payment capture succeeds yet hotel reservation fails, the system executes **compensation**: refund, release flight hold, or move the booking to reconciliation.

Compensation is not equivalent to instant reversal of every effect. Sent emails, payment fees, or external audit trails may be irreversible. A solid saga needs explicit intermediate states, timeouts, idempotency, bounded retries, and handling for failed compensations.

### 8.2. Choosing When to Report "Success"

An API typically has distinct milestones:

- **Accepted:** Request queued for later processing.
- **Locally committed:** Local transaction succeeded; downstream integrations may still be pending.
- **Business completed:** All contractual business conditions achieved.
- **Compensating / needs review:** Some step occurred, yet overall completion failed or remains unconfirmed.

Never return "booking complete" merely because a `PENDING` row was written to the database. Decide **which state can truthfully be promised** and design responses accordingly.

## 9. How Large Is Too Large: Risks of Oversized Transactions

Overly broad transaction boundaries cause:

- Long locks across many rows, increasing lock waits and deadlocks.
- Heavy WAL/undo generation, straining I/O and recovery times.
- Higher timeout risk; rollbacks waste large amounts of work.
- Reduced throughput and availability whenever a downstream dependency slows down.
- Mixing non-rollbackable external side effects like HTTP or broker calls.

### 9.1. Separating Reconstructible Data

Consider updating a shipping address:

- Saving the new address and order version: belongs in one transaction to avoid inconsistent state.
- Writing `ShippingAddressChanged` to the outbox: belongs in the same transaction if event delivery must not be lost.
- Updating search indexes and caches: usually runs post-commit, retryable and rebuildable.
- Recomputing analytics charts: runs in batches without locking order-update transactions.

Separation is valid when **lagging updates are acceptable and recoverable**, not merely because a step "runs slowly".

### 9.2. Most Batches Should Not Run in One Giant Transaction

A job importing one million rows can commit in small chunks if the contract is "persist valid rows and report counts". If the contract demands "all rows in the file or none", design differently: batch into staging tables, then **publish a complete dataset version** via a small atomic swap, or use a large transaction only if load permits.

Aligning boundaries to business invariants beats stuffing every byte of a long workflow into one transaction.

## 10. Error Handling and Retries by Boundary

| Failure | What may have happened | Required behavior |
|---|---|---|
| Validation fails before write | No DB change occurred | Return clear error; avoid starting unneeded transaction |
| `UPDATE` returns row count = 0 | Precondition unmet or conflict | Roll back group; return business/conflict state |
| Constraint violation on SQL/flush | Transaction may be aborted/invalid | Roll back; classify error before considering retry |
| Deadlock / serialization failure | Database aborted one transaction | Retry **entire** transaction with cap and backoff if safe |
| Disconnect after calling `commit()` | Commit may or may not have succeeded | Look up by idempotency key; never double-apply |
| Publisher sends event, dies before ACK | Broker may have received event | Redeliver safely; consumer deduplicates |
| Payment gateway times out | Unclear whether payment occurred | Use partner idempotency key and status lookup/reconciliation |

**Transaction retries** must restart from where logic reads fresh state. Retrying a single `UPDATE` while skipping prior business checks can corrupt state. Retries must preserve the same request key and payload and avoid external side effects before commit certainty.

For money, inventory, permissions, and hard-to-reverse actions, **"unknown, pending reconciliation"** is a valid and important state. Reporting "definitely failed" when commit status is unknown invites users to submit a brand-new order and causes duplicates.

## 11. Relationship to Schemas, Isolation, and Concurrency

Right transaction scope is necessary yet **not sufficient**; pair it with:

### 11.1. Database Constraints

Use `PRIMARY KEY`, `UNIQUE`, `CHECK`, `NOT NULL`, and foreign keys to encode rules checkable at write time. They block non-service writers from breaking invariants.

### 11.2. Isolation Matching Target Anomalies

- `READ COMMITTED`: Often sufficient for conditional updates on one row; does not block all multi-row invariants.
- `REPEATABLE READ`: Semantics vary by DBMS; never assume all write skew is automatically prevented.
- `SERIALIZABLE`: Provides behavior equivalent to a serial execution order per DBMS guarantees; transactions may abort and require retries under contention.

Analyze concrete concurrent schedules per invariant instead of picking the strongest or weakest isolation level blindly.

### 11.3. Locks and Optimistic Versioning

- **Pessimistic locking:** Lock rows under heavy contention or coordination needs; keep locks brief.
- **Optimistic locking:** Use a `version` column with `WHERE version = ...`; on row count 0, signal conflict or reload.
- **Atomic conditional update:** Fits invariants self-contained within a single-row update.
- **Advisory locks or coordinator rows:** Useful for shared business keys, provided lock scope and crash cleanup are understood.

When invariants span multiple rows beyond simple constraints, select appropriate locking or isolation and **run real concurrency tests**.

## 12. Details That Break "Correct on Paper" Boundaries

### 12.1. Each Repository Auto-Committing

```text
orderDao.insert()   --> connection A, autoCommit=true
stockDao.decrease() --> connection B, autoCommit=true
```

These two calls can commit independently even inside one Java method. Ensure the transaction manager coordinates the entire call path.

### 12.2. Swallowing Exceptions or Responding Too Early

Catching an outbox insert exception and letting the reservation commit breaks "every reservation has an event". Sending a success response before commit risks rolling back after the client already saw success.

Error handlers must explicitly decide whether to **roll back the whole unit**. In Spring, verify rollback rules when throwing checked or custom exceptions.

### 12.3. `REQUIRES_NEW` Inside an All-or-Nothing Flow

If an audit or outbox write commits in a new nested transaction and the outer transaction later rolls back, the committed record remains orphaned against the intended invariant. `REQUIRES_NEW` fits specific failure-logging or independent tasks, not shared atomicity.

### 12.4. Making HTTP Calls Inside an Open Transaction

Code holds DB locks while waiting on slow external responses, then rolls back locally even though the external side effect happened. Move integrations to durable workflows, sagas, or outboxes where appropriate.

### 12.5. Ignoring Commit Timeouts

When a network link drops, lacking an ACK does not prove the transaction rolled back. Without idempotency keys and reconciliation, blindly retrying with a new key breaks invariants.

### 12.6. Making Write Decisions from Cache

Cached inventory or balances can be stale. Caches for fast display need freshness contracts; write preconditions must be checked and enforced at the authoritative source.

## 13. Testing to Prove the Atomic Boundary

The most valuable tests intentionally **fail one step after earlier steps already executed**.

| Test case | How to execute | What to verify |
|---|---|---|
| Reservation succeeds, stock deduction fails | Simulate insufficient stock mid-transaction | No new reservation/outbox; stock unchanged |
| Stock deduction succeeds, outbox fails | Trigger constraint failure on outbox insert | Whole transaction rolls back; no lost stock |
| Two requests race for the last item | Send two concurrent requests with distinct `request_id`s | At most one succeeds; no negative stock |
| Retry with same request ID | Send concurrent duplicates with matching payload | One reservation and one stock deduction |
| Same request ID, different payload | Reuse key for different SKU/quantity | Reject second write; return conflict |
| Response lost right after commit | Sever connection at ACK boundary | Client queries/retries with same key; no double effect |
| Outbox worker dies post-publish | Crash intentionally before marking published | Consumer deduplicates safely |
| Two opposing money transfers | Run concurrent opposing transfers | Balances conserved; deadlocks handled with retries |
| Insufficient isolation | Construct multi-row write skew | Detect invariant violation on weak config; verify fix |

For transaction tests, inspect state using a **separate connection after the transaction ends**. Reading entities within the same JPA persistence context can return managed objects without proving database commit.

### 13.1. Short Rollback Test Sketch

```java
@Test
void failingOutboxRollsBackReservationAndStock() {
    UUID requestId = UUID.randomUUID();

    // Arrange: stock has 1 unit; configure outbox insert to fail.
    assertThrows(RuntimeException.class,
        () -> reservationService.reserve(requestId, "BOOK-1", 1));

    // Assert via a NEW connection/transaction:
    assertEquals(1, stockQueries.available("BOOK-1"));
    assertFalse(reservationQueries.existsByRequestId(requestId));
    assertEquals(0, outboxQueries.countByRequestId(requestId));
}
```

This is a **conceptual sketch**: test fixtures, query helpers, and fault injection depend on your project setup. The outbox failure must occur **inside the transaction** under test. If the test method itself wraps everything in an auto-rolling-back test transaction, real commit/rollback behavior of the service can be masked; design tests to verify real commit/rollback semantics.

## 14. Boundary Decision Template for a New Requirement

Before writing code, complete this template for each use case:

| Question | Example answer for `reserveStock` |
|---|---|
| What is the business command? | Reserve `quantity` units of SKU under `request_id` |
| Post-commit invariants? | No oversell, at most one hold per request, outbox event exists |
| Which writes must be atomic? | `reservations`, `stock`, `outbox_events` |
| Where do writes reside? | Same PostgreSQL database |
| Where does the transaction start/end? | Service/repository uses one transaction; commits before success response |
| Which races must be handled? | Concurrent requests on same SKU, duplicate retries on same ID |
| Concurrency mechanism? | `UPDATE ... WHERE available >= ?`; `UNIQUE(request_id)` |
| Systems outside the transaction? | Broker, email, analytics, cache |
| Integration mechanism? | Outbox + retrying publisher + idempotent consumer |
| When commit outcome is unknown? | Retry/query with same `request_id`, never issue new command |
| Required tests? | Step failures, conflicts, retries, timeouts, crashes |

This template anchors boundaries in **data rules** rather than Java package structure. A controller may call multiple services, yet the transaction belongs wherever all changes requiring all-or-nothing behavior are owned. Multi-system flows need multiple local boundaries plus explicit coordination.

## 15. Self-Check

**Scenario A — Order transaction:** An app creates an order, deducts inventory, and writes an outbox row across three repositories. Each repository acquires its own connection with auto-commit enabled. Why can partial state still occur even when all three run in order?

**Scenario B — Payment:** The DB committed a payment-request row, then calling the payment gateway timed out. Should the app roll back SQL and declare no money moved? How should state and idempotency be managed?

**Scenario C — Contention:** Two requests both read `available=1`, each inside a transaction, and create reservations. Why isn't wrapping each in `BEGIN/COMMIT` enough? Give a safe single-row SQL update.

**Scenario D — Oversized boundary:** During order creation, the app holds the transaction open while generating a PDF, sending email, and updating dashboards. Which steps belong outside the transaction, and what keeps them from getting lost?

**Scenario E — Isolation:** Two transactions update different rows yet violate an aggregate condition after commit. Why did single-transaction atomicity not stop this, and what must change?

### Suggested Answers

- **A:** Separate connections and auto-commit turn each step into an independent transaction; failure in a later step never rolls back earlier commits.
- **B:** An external timeout leaves the result unknown. Use a `PENDING` state machine, partner idempotency key, status polling, and reconciliation; a local DB transaction cannot roll back external payment gateway effects.
- **C:** Both transactions can read the same stale value. Use `UPDATE stock SET available = available - 1 WHERE sku = ? AND available >= 1` and proceed only when affected row count is 1.
- **D:** PDF generation, email, and dashboards are usually post-commit tasks; persist intent via an outbox/durable job with retries and idempotency.
- **E:** This is likely write skew; apply stronger isolation, a coordinator lock, or redesigned constraints to protect multi-row invariants.

## 16. Persistence Design Checklist

1. Clearly defined **what counts as success** from the caller's perspective?
2. Stated **post-commit invariants** as testable assertions?
3. Listed all data mutations and stores, including events, files, caches, and external partners?
4. Placed mutations that **must not exist independently** inside the same database transaction?
5. Verified repositories share the right transaction manager/connection—no unintended `REQUIRES_NEW`, self-invocation, or async splits?
6. Protected against concurrency via constraints, row counts, locks, versions, or matching isolation?
7. Avoided non-rollbackable external side effects **before commit**?
8. Handled SQL, flush, or commit errors with proper rollback and without falsely reporting success?
9. Included idempotency keys and status lookup/reconciliation for unknown commit outcomes?
10. Added state machines, outbox/sagas, retries, and compensations when workflows span multiple local boundaries?
11. Kept transactions short, indexed properly, bounded with timeouts, and free of external network waits?
12. Tested mid-flow failures, concurrent races, duplicate retries, and post-commit crashes?

**Core principle:** derive atomic update boundaries from **the business invariants you must protect**. Mutations that must hold together belong in a single transaction on the authoritative data store whenever possible; external effects require explicit state, retries, and reconciliation. Well-drawn boundaries make correctness, data integrity, concurrency control, and Java application performance far easier to maintain.
