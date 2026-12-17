# Risks of Holding Database Transactions or Locks Too Long While Awaiting HTTP

> **Chapter:** Integration Layer Design  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Designing reliable HTTP clients for service-integration applications, from URIs, headers, methods, and responses to authentication, timeouts, retries, and connection management. Practicing JDK HttpClient, Spring RestClient/WebClient, error handling, observability, and testing abnormal network scenarios.  
> **Focus:** Identifying and mitigating risks when an application holds a database transaction (DB transaction), JDBC connection, row lock, or distributed lock while waiting for an external HTTP service. Examples reference Java 17+, Spring/JPA, JDBC, Spring RestClient, and WebClient. Exact behavior depends on the ORM, transaction manager, database engine, and provider API; snippets must be adapted to your actual stack.

## 1. Typical Scenario: A Slow Partner Stalls the Database

An order-processing system has a straightforward requirement: update order status, call the Inventory API to reserve stock, then record the result. A developer writes:

```java
@Transactional
public void confirmOrder(String orderId) {
    Order order = orderRepository.findByIdForUpdate(orderId)
            .orElseThrow();

    order.markConfirming();
    InventoryHold hold = inventoryClient.reserve(order);

    order.markReserved(hold.reservationId());
    orderRepository.save(order);
}
```

In this example, `findByIdForUpdate` is a repository method using a **pessimistic row lock** per JPA/database config; `inventoryClient.reserve` makes an HTTP call to another service. If the Inventory API takes 20 seconds to respond, the DB transaction may hold the row lock and connection for most of that period. If 100 similar requests arrive concurrently, slowness downstream can escalate into:

- Prolonged lock waits and contention across requests touching the same data.
- JDBC connection pool exhaustion, preventing new requests from running queries.
- Growing transaction ages, large transaction logs/MVCC version retention.
- Deadlocks or lock timeouts on other transactions.
- Application threads pinning JDBC resources while waiting on network responses.
- Dropping DB throughput even while database CPU remains low.
- Users seeing timeouts, triggering retries that worsen congestion.

**Root issue:** transaction duration includes waiting on **a system outside the DB transaction**. There is no guarantee the Inventory API will respond quickly, or that a DB rollback will undo side effects already committed in Inventory.

### 1.1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish transaction boundaries, connection lifetimes, row/table locks, optimistic versioning, and distributed locks.
2. Explain why external HTTP calls inside `@Transactional` increase lock contention, connection pool saturation, deadlocks, and tail latency.
3. Understand the boundary: **DB rollbacks do not automatically roll back HTTP side effects**, and HTTP timeouts do not prove the partner never processed the request.
4. Separate short DB transactions from outbound HTTP with proper sequencing and race controls.
5. Select optimistic locking, state machines, reservations/leases, transactional outboxes, sagas, or status reconciliation based on business needs.
6. Write Spring JPA + RestClient/WebClient code that avoids network calls inside open transactions.
7. Distinguish imperative thread-bound transactions from reactive transaction contexts; avoid misusing `@Transactional` and `@Async` on false assumptions.
8. Configure timeouts, retries, circuit breakers, bulkheads, queues, and concurrency limits to reduce wait times and in-flight requests.
9. Design idempotency keys, correlation/operation IDs, compensation, and recovery for unknown HTTP outcomes.
10. Test with delayed HTTP servers, thread synchronization, DB integration, and fault injection to prove transactions/locks are released.

## 2. Three Long-Held Resources That Must Be Distinguished

```mermaid
flowchart LR
    A["Caller / order workflow"] --> B["Spring @Transactional service"]
    B --> C["JPA persistence context"]
    C --> D["JDBC connection"]
    D --> E["Database transaction"]
    E --> F["Row/index/table locks<br/>per query and isolation"]
    B --> G["HTTP client call"]
    G --> H["Network / proxy / provider"]
    H -. "Slow / timeout / retry" .-> B
```

Not every resource is always acquired at the very start of the method. Understand actual lifecycles:

| Concept | When Is It Held? | Consequence While Waiting on HTTP |
| --- | --- | --- |
| Logical Spring transaction | Per `@Transactional` interceptor/transaction manager | Long transaction scope; may pin resource synchronizations/state |
| JDBC connection | Usually when acquired/DB work begins; some pools/ORMs acquire lazily | Pool connection stays busy; other requests queue |
| Database row lock | When a statement like `SELECT ... FOR UPDATE` or `UPDATE` locks rows | Other transactions on the same record wait/time out |
| Table/index/predicate locks | Depends on DB/isolation/execution plan | Can block operations beyond the specific record |
| JPA persistence context | From `EntityManager`/session scope | Managed entities live long; unexpected dirty checking/lazy loads |
| Application mutex | When `synchronized`/`ReentrantLock` is acquired | Other threads block inside the JVM |
| Distributed lease/lock | Once a lease is granted by Redis/DB/service | Complex renewal/expiry/ownership and fencing |
| HTTP connection | While the HTTP client executes the request | Connection pool, socket, and bandwidth occupied |
| Worker thread | During blocking HTTP calls | Executor/thread pool occupied; distinct from row locks |

**Qualified statement:** Never claim "`@Transactional` always holds a JDBC connection and row lock for the entire method." Connection/lock acquisition depends on the transaction manager, JPA flush timing, executed SQL, autocommit, isolation, and pool. Nevertheless, once SQL acquires DB resources, external waits extend how long they stay held until commit/rollback.

### 2.1. When `SELECT FOR UPDATE` Actually Locks

PostgreSQL example:

```sql
BEGIN;
SELECT id, status, version
FROM orders
WHERE id = 'ord-104'
FOR UPDATE;

-- Here the application waits 15 seconds for HTTP.
-- Other transactions needing a lock on this row may block.

UPDATE orders SET status = 'RESERVED'
WHERE id = 'ord-104';
COMMIT;
```

The lock starts when the statement executes and holds per isolation/database rules; it is never released simply because the Java thread is awaiting network I/O. In PostgreSQL, row-level locks from `FOR UPDATE` typically persist until transaction end. Other databases differ in lock modes and timing.

### 2.2. `@Transactional(readOnly = true)` Does Not Eliminate the Risk

`readOnly=true` can act as a hint to the ORM/driver or configure DB transaction semantics per manager; **it does not guarantee no connection is held**, does not guarantee no statement locks, and does not forbid network calls. Reading the DB once and then holding a read-only transaction open for 30 seconds across an HTTP call can still pin connections, transaction snapshots, or version-retention resources.

### 2.3. Lack of Row Locks Does Not Make Long Transactions Harmless

Even when optimistic locking replaces `FOR UPDATE`, a long-open transaction can still cause:

- Connection exhaustion.
- Transaction timeouts.
- Growing persistence-context/session memory.
- MVCC bloat or vacuum/garbage-collection pressure depending on the DB.
- Deadlocks when later writes acquire locks in inconsistent orders.
- Poor observability when a transaction sits open mostly idle without SQL.

**The practical goal** is not merely "switch pessimistic to optimistic," but **never hold DB transactions across unpredictable network I/O** unless architecture strictly requires it.

## 3. Timeline: 100 ms of DB Work Becomes a 20-Second Transaction

```mermaid
sequenceDiagram
    participant C as Caller
    participant S as OrderService
    participant D as Database
    participant I as Inventory API
    C->>S: Confirm order
    S->>D: BEGIN + SELECT FOR UPDATE
    D-->>S: Row locked
    S->>D: UPDATE status=CONFIRMING
    S->>I: POST /reservations
    Note over S,I: 20s network wait / retry
    I-->>S: 201 Created
    S->>D: UPDATE status=RESERVED
    S->>D: COMMIT
    S-->>C: Success
```

Suppose:

```text
DB read/update before HTTP   = 40 ms
HTTP response wait           = 20,000 ms
DB final update/commit       = 60 ms
---------------------------------------
Total open transaction ≈ 20,100 ms
```

Roughly 20 seconds of that DB transaction perform **no useful DB work**, simply waiting on another system. As traffic rises, resource waiting cascades into failure.

### 3.1. Applying Little's Law to Visualize Connection Pressure

In steady state, the number of operations executing/waiting inside the measured span is approximately:

\[
L \approx \lambda W
\]

With 30 order confirmations/second and each transaction holding a JDBC connection for 10 seconds:

\[
L \approx 30 \times 10 = 300\ \text{connections}
\]

This is the **approximate concurrent connection demand** in a model where each transaction holds a connection across that span, not an exact capacity limit in all architectures. If the Hikari pool has only 30 connections, the system hits pool waiting/timeouts early. Conversely, if connections are acquired late and released early by another architecture, measure actual hold time rather than equating method duration with connection duration.

### 3.2. Why Enlarging the Pool Does Not Fix the Root Cause

Increasing from 30 to 300 connections can:

- Exceed the database's connection limit.
- Allow more concurrent transactions, worsening lock contention and memory use.
- Push backlogs onto the database/downstream.
- Worsen tail latency and rollback costs.

Pool sizing should reflect workloads and DB capacity, yet the primary architectural fix is **shortening transactions** and bounding outbound concurrency. Never treat a huge `maximumPoolSize` as an architectural cure.

### 3.3. Retries Can Multiply Lock Hold Time

If the client configures:

```text
connect timeout = 3s
response timeout = 10s
max attempts = 3
backoff = 1s, 2s
```

An outer transaction can hold locks for tens of seconds, backoff included. A network-safe retry policy **becomes dangerous** when executed inside a long transaction. Timeouts bound worst-case attempts, yet never make holding locks across HTTP safe.

## 4. Why a DB Rollback Does Not Roll Back Effects in Another Service

HTTP requests do not automatically enlist in an open DB transaction. Spring `@Transactional` coordinates local resources under its transaction manager; it does not make a partner a participant in the same atomic commit.

```mermaid
sequenceDiagram
    participant A as OrderService
    participant D as Orders DB
    participant P as Payment API
    A->>D: BEGIN + update paymentStatus
    A->>P: POST /charges
    P-->>A: 201 charge created
    A->>D: UPDATE order (fails)
    D-->>A: Constraint violation
    A->>D: ROLLBACK
    Note over P: Charge still exists unless independently reversed
```

**After rollback:**

- The Orders database reverts to its pre-transaction state per DB semantics.
- The Payment API may have created the charge; local DB rollback **does not** void the charge.
- If the 201 response was lost, the charge outcome is **unknown** to the client even after DB rollback.

### 4.1. Atomicity Has System Boundaries

| Operation | Protected by Local DB Transaction? |
| --- | --- |
| Two `UPDATE`s on the same DB and transaction manager | Generally yes, within proper transaction scope |
| `INSERT` order + `INSERT` outbox in the same DB transaction | Can be atomic within the same DB |
| `INSERT` order followed by REST Payment API call | **Not** atomic with REST |
| Calling two different providers' REST APIs | Not automatically atomic |
| HTTP timeout after POST | Uncertain whether server processed/committed |
| `@Transactional` on a Spring service | Does not pull remote side effects into DB rollback |

Distributed XA/2PC applies only when **all participants support the protocol and a transaction coordinator**; ordinary HTTP REST business APIs do not participate in XA. Even where distributed transactions exist, evaluate availability/lock/operational costs. Never recommend "just use 2PC" for ordinary HTTP integrations.

### 4.2. Timeouts Do Not Prove an Operation Never Happened

A `POST /charges` timing out after 5 seconds could fall into any of these cases:

1. Request never left for upstream.
2. Request arrived, but the server has not processed it yet.
3. Server processed and committed, response not sent yet.
4. Server committed and sent response, lost in transit.
5. Proxy accepted the request and forwarded it in a way unseen by the client.

Therefore clients need **idempotency keys**, operation lookups, reconciliation, or compensation contracts to distinguish outcomes rather than blindly retrying and creating double charges.

## 5. Right Mindset: Three Independent Boundaries

A workflow should clearly separate:

1. **Local transaction:** commits/rolls back a small set of local DB changes quickly.
2. **Remote operation:** executes an HTTP request with timeouts, retries, idempotency, and potentially unknown outcomes.
3. **Workflow orchestration:** coordinates long-lived state, compensation, timeouts, reconciliation, and crash recovery.

```text
Receive business command
    -> validate / authorize
    -> short DB transaction: register intent
    -> COMMIT
    -> HTTP call outside DB transaction
    -> short DB transaction: persist outcome
    -> COMMIT
    -> publish/trigger next step safely
```

This is the **two local transactions with one remote operation** pattern, not one atomic transaction spanning all three. Races and failure gaps still exist; you must design idempotency and a state machine.

### 5.1. Reservation State Model

```mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> RESERVING: claim intent
    RESERVING --> RESERVED: provider confirmed
    RESERVING --> RECONCILING: timeout / outcome unknown
    RESERVING --> REJECTED: provider definitive reject
    RECONCILING --> RESERVED: reservation found
    RECONCILING --> REJECTED: definitive absence/failure
    RESERVED --> RELEASE_PENDING: cancel requested
    RELEASE_PENDING --> RELEASED: remote release confirmed
    RESERVED --> COMPLETED: local business completion
    REJECTED --> [*]
    RELEASED --> [*]
    COMPLETED --> [*]
```

Never transition `RESERVING → REJECTED` solely on an HTTP timeout if the provider might have committed. `RECONCILING` indicates checking the outcome via operation ID/idempotency key.

### 5.2. Required Correlation Data

A workflow record typically needs:

| Field | Purpose |
| --- | --- |
| `orderId` | Domain aggregate identity |
| `operationId` | Logical orchestration operation surviving retries |
| `idempotencyKey` | Deduplicates the same remote logical effect |
| `state` | `NEW`/`RESERVING`/`RECONCILING`/`RESERVED`... |
| `version` | Optimistic concurrency or fencing |
| `attemptCount` | Retry budget |
| `nextAttemptAt` | Durable retry scheduling |
| `remoteReservationId` | Provider resource ID once confirmed |
| `lastErrorClass` | Safe diagnostics, no raw secrets |
| `updatedAt` | Audit/recovery ordering |

Never generate a new idempotency key **per HTTP retry**. Create it per logical business operation and persist it durably before calling the network.

## 6. Anti-Pattern: HTTP Inside a Read/Write Transaction

### 6.1. Common Buggy Code

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class UnsafeCheckoutService {
    private final OrderRepository orders;
    private final PaymentClient payment;

    public UnsafeCheckoutService(
            OrderRepository orders, PaymentClient payment) {
        this.orders = orders;
        this.payment = payment;
    }

    @Transactional
    public void checkout(String orderId) {
        Order order = orders.lockById(orderId)
                .orElseThrow();
        order.markPaymentPending();

        // EXTERNAL to DB; may timeout/retry while row lock stays held.
        ChargeResult result = payment.charge(
                order.id(), order.total());

        order.markPaid(result.chargeId());
        // Commit occurs only after this method returns.
    }
}
```

Assuming `orders.lockById` uses `@Lock(PESSIMISTIC_WRITE)` or native `FOR UPDATE` in an active transaction, this holds the transaction until the method ends; if HTTP is slow, DB locks stretch out; if payment succeeds and DB commit fails, the remote charge remains.

### 6.2. Why `try/catch` Cannot Fix Atomicity

```java
@Transactional
public void checkout(String orderId) {
    Order order = orders.lockById(orderId).orElseThrow();
    try {
        ChargeResult charge = payment.charge(...);
        order.markPaid(charge.chargeId());
    } catch (IOException ex) {
        order.markFailed();
    }
}
```

This still waits on HTTP inside the transaction. Catching `IOException` can also corrupt semantics: the provider charged, the client timed out, the app marks `FAILED`, and the customer retries causing a duplicate charge. Furthermore, if another exception/participant marked the transaction rollback-only, catching does not guarantee commit succeeds.

### 6.3. Why Misplaced `REQUIRES_NEW` Is Even Worse

```java
@Transactional
public void checkout(...) {
    // Outer transaction holds connection/lock.
    auditService.writeAuditRequiresNew(...);
    payment.charge(...);
}
```

A genuine `REQUIRES_NEW` via Spring proxy suspends the outer transaction and opens a separate inner transaction, potentially requiring **a second connection**. If many outer transactions keep holding connections while requesting inner connections, pool exhaustion/deadlock-like starvation strikes quickly. `REQUIRES_NEW` does not release the outer transaction's locks, nor does it wrap HTTP side effects.

### 6.4. Spring Proxy Self-Invocation Trap

```java
@Service
public class OrderService {
    public void process(String id) {
        this.saveIntentInTransaction(id); // Self-invocation.
        remoteCall(id);
    }

    @Transactional
    public void saveIntentInTransaction(String id) {
        // ...
    }
}
```

With standard proxy-based Spring transaction management, calling `this.saveIntentInTransaction` **bypasses the proxy**, so its `@Transactional` annotation may not initiate a transaction as expected. Use **another bean** invoked through the Spring proxy or `TransactionTemplate` for explicit transaction boundaries; never rely on self-call semantics.

### 6.5. Open Session in View and Lazy Loading

In JPA web apps, enabling Open Session in View can keep a persistence context alive beyond the service transaction. Lazy loading during serialization/view rendering triggers unexpected SQL or extends session/connection hold times depending on the provider. It **does not mean** a DB transaction stays open until the HTTP response finishes. Never rely on OSIV to excuse calling remote APIs inside transactions; use explicit projections/DTOs, fetch plans, and transaction boundaries.

## 7. Design Rule: Short Transactions, Network Outside Transactions

### 7.1. A One-Sentence Code Review Rule

> **Never make external HTTP calls, non-transactionally-coordinated message-broker sends, Future waits, `Thread.sleep`, or distributed RPC waits inside a resource-holding DB transaction without explicit analysis and approval.**

Focus on **resources/duration/side effects**, not mechanically scanning annotations. A transaction might open without grabbing a connection yet, yet architectural intent should still keep DB work brief. Conversely, code lacking `@Transactional` might manually open a JDBC transaction or hold `synchronized`/distributed locks across HTTP.

### 7.2. Separate Phases Clearly

```text
Phase A: preflight authorization, input validation
Phase B: short DB transaction
    - check order state/version
    - register durable RESERVING intent and idempotency key
    - commit
Phase C: remote HTTP call, NO DB transaction held
    - deadline, retries, rate budget, key
    - distinguish confirmed success/reject/unknown
Phase D: short DB transaction
    - verify operation ID/version and legal transition
    - persist confirmed outcome
    - commit
Phase E: async publish/next step with outbox if needed
```

### 7.3. Still Handle Contention Between Phases B and D

While the service waits on HTTP, another request might cancel the order, change totals, or revoke user/tenant permissions. Phase D must:

- Verify the current `operationId` matches the completing logical operation.
- Check current version/state (optimistic locking, compare-and-set).
- Never naively overwrite `CANCELLED` with `RESERVED`.
- If remote reservation succeeded after the order became invalid, schedule **compensation/release** or reconciliation.
- Never assume "not holding locks across HTTP" makes the workflow race-free.

Sound design pairs **short transactions with state machines/optimistic concurrency**, not merely moving HTTP outside an annotated method.

## 8. Option 1: Two Short Transactions with an HTTP Call in Between

This is the simplest option when callers expect near-synchronous responses and the provider responds quickly, while still **keeping** HTTP out of DB transactions.

### 8.1. Sequence Diagram

```mermaid
sequenceDiagram
    participant C as Checkout controller
    participant W as Workflow service
    participant T as Local DB transactions
    participant P as Inventory API
    C->>W: reserve(orderId)
    W->>T: Tx A: verify + create RESERVING op
    T-->>W: COMMIT, operationId/key
    W->>P: POST /reservations (same key)
    alt Confirmed 201
        P-->>W: reservationId
        W->>T: Tx B: CAS op and mark RESERVED
        T-->>W: COMMIT
    else Confirmed rejection
        P-->>W: 409 / domain rejection
        W->>T: Tx B: transition to REJECTED
    else Response unknown
        Note over W,P: Timeout, reset, lost response
        W->>T: Tx B: mark RECONCILING
    end
    W-->>C: domain result or accepted/pending
```

**Intentional boundary:** between commit A and begin B, no local DB transaction is held open by the workflow service. An outer `@Transactional` on a controller/caller would defeat this property; ensure **no transaction wraps the entire orchestration**.

### 8.2. Port Architecture Separating Roles

```java
public record ReservationIntent(
        String orderId,
        String operationId,
        String idempotencyKey,
        long orderVersion,
        java.math.BigDecimal amount) {}

public record ReservationReceipt(
        String remoteReservationId,
        String providerOperationId) {}

public interface ReservationStatePort {
    ReservationIntent begin(String orderId);
    void confirm(ReservationIntent intent, ReservationReceipt receipt);
    void reject(ReservationIntent intent, String reasonCode);
    void markUnknown(ReservationIntent intent, String reasonCode);
}

public interface InventoryPort {
    ReservationReceipt reserve(ReservationIntent intent);
}
```

`ReservationStatePort` is a DB adapter executed in **separate** transactions, while `InventoryPort` is an HTTP adapter with timeouts, authentication, idempotency, and typed errors.

### 8.3. Non-Transactional Orchestrator

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionSynchronizationManager;

@Service
public final class ReservationWorkflow {
    private final ReservationStatePort states;
    private final InventoryPort inventory;

    public ReservationWorkflow(
            ReservationStatePort states,
            InventoryPort inventory) {
        this.states = states;
        this.inventory = inventory;
    }

    // NO @Transactional on this method.
    public void reserve(String orderId) {
        ReservationIntent intent = states.begin(orderId);

        // Assertion intended only to catch misconfiguration in the example.
        if (TransactionSynchronizationManager
                .isActualTransactionActive()) {
            throw new IllegalStateException(
                    "Remote HTTP called inside a DB transaction");
        }

        try {
            ReservationReceipt receipt =
                    inventory.reserve(intent);
            states.confirm(intent, receipt);
        } catch (InventoryConfirmedRejection ex) {
            states.reject(intent, ex.safeReasonCode());
        } catch (InventoryOutcomeUnknown ex) {
            states.markUnknown(intent, ex.safeReasonCode());
        }
    }
}
```

Assuming `InventoryConfirmedRejection` and `InventoryOutcomeUnknown` are exception types classified by the HTTP adapter, a real implementation must **never catch arbitrary `RuntimeException`s as provider failures**, because an exception thrown by `states.confirm` after remote success is a separate failure mode. If local commit B fails, the remote effect may still exist; durable reconciliation by `operationId` from intent A is needed.

**Warning:** `TransactionSynchronizationManager.isActualTransactionActive()` reflects only the current Spring transaction in an imperative thread-bound context; it does not prove all DB/distributed locks are released, and never replaces real tests/traces. For reactive transactions, see section 18.

### 8.4. Inner Transactions Must Go Through the Spring Proxy

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Service
public final class JpaReservationStateAdapter
        implements ReservationStatePort {
    private final ReservationRepository repo;

    public JpaReservationStateAdapter(ReservationRepository repo) {
        this.repo = repo;
    }

    @Override
    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public ReservationIntent begin(String orderId) {
        // Validate state, create durable operation/idempotency key,
        // update order state/version; details depend on entity model.
        return repo.claimReservation(orderId);
    }

    @Override
    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void confirm(
            ReservationIntent intent, ReservationReceipt receipt) {
        repo.confirmIfCurrentOperation(intent, receipt);
    }

    @Override
    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void reject(
            ReservationIntent intent, String safeReasonCode) {
        repo.rejectIfCurrentOperation(intent, safeReasonCode);
    }

    @Override
    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void markUnknown(
            ReservationIntent intent, String safeReasonCode) {
        repo.reconcileIfCurrentOperation(intent, safeReasonCode);
    }
}
```

Here `ReservationRepository` is an **article-defined port/abstraction**, not a built-in Spring Data JPA interface. Methods `claimReservation`, `confirmIfCurrentOperation`, etc. must run appropriate SQL/JPA. `REQUIRES_NEW` runs an independent transaction when invoked via the Spring proxy, yet **it is not a safeguard if an outer transaction is already open**; the architecture must forbid outer transactions around `ReservationWorkflow.reserve`. Where no outer transaction exists, `REQUIRED` may also fit; `REQUIRES_NEW` makes the boundary explicit here rather than being universally optimal.

### 8.5. Remaining Failure Modes of the Synchronous Approach

- Process crashes **after** commit A but **before** HTTP: intent sits in `RESERVING`, requiring a worker to scan stalled operations.
- Process crashes **after** remote commit but **before** commit B: remote reservation exists while DB is unaware; requires reconciliation.
- HTTP timeout: outcome unknown, do not auto-reject.
- Two callers hit the same order: claiming the operation must be atomic so two active intents are never created.
- User cancels during HTTP: remote effect cancellation is uncertain.
- Caller deadline expires: may return 202/pending or clear error, yet the operation needs an owner and recovery.

Thus splitting transactions is a **necessary step to shrink DB lock/connection wait**, but insufficient alone for crash consistency.

## 9. Option 2: TransactionTemplate Pinpoints Exact Transaction Boundaries

In imperative Spring, `TransactionTemplate` explicitly shows where transactions start and end, avoiding self-invocation surprises.

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;

@Service
public final class TemplateReservationWorkflow {
    private final TransactionTemplate transactions;
    private final ReservationRepository repo;
    private final InventoryPort inventory;

    public TemplateReservationWorkflow(
            TransactionTemplate transactions,
            ReservationRepository repo,
            InventoryPort inventory) {
        this.transactions = transactions;
        this.repo = repo;
        this.inventory = inventory;
    }

    public ReservationReceipt reserve(String orderId) {
        ReservationIntent intent = transactions.execute(
                tx -> repo.claimReservation(orderId));
        if (intent == null) {
            throw new IllegalStateException("Missing intent");
        }

        // No active TransactionTemplate callback here.
        ReservationReceipt receipt = inventory.reserve(intent);

        transactions.executeWithoutResult(tx ->
                repo.confirmIfCurrentOperation(intent, receipt));
        return receipt;
    }
}
```

The strength is that the network call sits **outside both callbacks**. However, this example shows only the happy path; production must catch typed provider outcomes, persist `RECONCILING` on unknown, and handle local commit failure after remote success. Ensure `TransactionTemplate` has the right `PlatformTransactionManager`/isolation/timeout and is **not wrapped by an outer transaction**. By default `TransactionTemplate` uses `PROPAGATION_REQUIRED` and joins outer transactions; if independence is required, configure propagation accordingly and ensure outer callers hold no resources.

### 9.1. Do Not Assume `TransactionTemplate` Closes Every Related Session

In Spring JPA, persistence contexts may still linger from OSIV or caller resources. You can only claim the template's transaction began and ended around its callback; measure actual DB transactions/connection acquisitions and verify outer scopes. Never substitute an in-code assertion for load/integration tests.

## 10. Optimistic Concurrency: Version Checks Instead of Holding Row Locks Across the Network

When row locks cannot be held during HTTP calls, **concurrent modifications** can occur between Phases A and D. Optimistic locking is typically appropriate.

### 10.1. Entity with `@Version`

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Version;

@Entity
public class OrderEntity {
    @Id
    private String id;
    @Version
    private long version;
    private String state;
    private String activeOperationId;
    private String remoteReservationId;

    protected OrderEntity() {}
    // Business methods/getters omitted.
}
```

When two transactions modify the same JPA-managed entity, optimistic version checking throws `OptimisticLockException`/Spring `ObjectOptimisticLockingFailureException` instead of silently overwriting. However, JPA `@Version` **cannot prevent concurrent remote side effects that already executed before the entity update failed**.

### 10.2. State Compare-and-Set (CAS) Is Another Option

Pseudo-SQL on databases supporting matching syntax:

```sql
UPDATE orders
SET state = 'RESERVING',
    active_operation_id = :operation_id,
    version = version + 1
WHERE id = :order_id
  AND state = 'NEW'
  AND version = :expected_version;
```

Check `updatedRowCount == 1`. If 0, someone modified/cancelled the order or its state no longer matches; do not proceed with a remote call for an unclaimed intent. SQL/JPA repositories must run proper concurrency-safe transactions and enforce unique active operations.

### 10.3. Phase D Must Also Use CAS

```sql
UPDATE orders
SET state = 'RESERVED',
    remote_reservation_id = :remote_id,
    version = version + 1
WHERE id = :order_id
  AND state = 'RESERVING'
  AND active_operation_id = :operation_id;
```

If `updatedRowCount == 0`:

- Do not simply retry an unconditional `UPDATE`.
- Inspect current state: the order may be `CANCELLED`, `operation_id` may have changed, or another worker may have finished the workflow.
- If the provider already reserved stock, schedule **release/compensation** or an explicit reconciliation policy.
- Ensure only valid state transitions succeed.

**Idempotent HTTP calls do not replace DB CAS; DB CAS does not make HTTP side effects atomic.** Both are required under concurrent callers and unknown outcomes.

### 10.4. ABA and Generation Tokens

If an order moves `NEW → RESERVING → NEW → RESERVING`, checking only `state=RESERVING` could misapply an old operation's result. Use `operationId`/generation/version to distinguish attempts. This is another reason to store a stable `idempotencyKey` per logical operation and validate it in Phase D.

## 11. The Trade-Off: No Long Locks Means Accepting Contention

### 11.1. Cancellation During Reservation Example

```mermaid
sequenceDiagram
    participant A as Reserve workflow
    participant C as Cancel workflow
    participant D as Orders DB
    participant I as Inventory API
    A->>D: Tx A: RESERVING op=R1; commit
    A->>I: Reserve key=R1
    C->>D: Tx C: CANCELLED; commit
    I-->>A: 201 reservation=H7
    A->>D: Tx B: confirm only if state=RESERVING and op=R1
    D-->>A: 0 rows (state=CANCELLED)
    A->>I: Release reservation H7 (new operation)
    Note over A,I: Compensation may fail; persist RELEASE_PENDING
```

The remote reservation succeeded, yet local state no longer permits marking `RESERVED`. **Never force-update to "keep things in sync."** Transition to durable compensation/reconciliation with idempotent release and bounded retries.

### 11.2. When Are Short Pessimistic Locks Useful?

Row locks remain highly valuable to:

- Atomically check and claim an order operation within milliseconds.
- Allocate sequences or local resource capacity inside the DB.
- Prevent two transactions from simultaneously mutating critical state.

Once the claim commits, **release the row lock before calling HTTP**. You do not have to eliminate all locks; you must shrink the critical section.

### 11.3. When Is Strict Serializability Required?

If business rules demand an unbroken real-time cross-system invariant, a standard two-phase local workflow + HTTP may be insufficient. Evaluate:

- Consolidating the invariant into one authoritative service.
- Reservation/escrow protocols with exclusive ownership.
- Provider APIs supporting atomic conditional operations.
- Sagas with explicit pending states and compensation.
- Consistency bounds that the current protocol simply cannot guarantee.

Never promise "eventual consistency" will fix everything: for payments/stock, you may need **explicit pending states and blocking irreversible actions** until confirmation.

## 12. Transactional Outbox: Durably Recording Intent Before Sending HTTP

When remote calls may be slow, prone to timeouts, or need retries across restarts, **transactional outbox** usually fits better than synchronous workflows.

### 12.1. Core Idea

Inside the same local DB transaction:

```text
BEGIN
  UPDATE orders SET state='RESERVING'...
  INSERT INTO outbox(
      event_id, operation_id, destination, payload_ref,
      status='PENDING', next_attempt_at=...
  )
COMMIT
```

After commit, a dispatcher/worker reads the outbox, acquires quota/bulkhead permits, calls HTTP **outside the read/claim transaction**, and records the result in another short transaction.

```mermaid
flowchart LR
    A["Checkout command"] --> B["Short DB Tx"]
    B --> C["Order RESERVING"]
    B --> D["Outbox event PENDING"]
    D --> E["Commit"]
    E --> F["Outbox dispatcher"]
    F --> G["HTTP client / provider"]
    G --> H["Outcome handler"]
    H --> I["Short DB Tx: update order + outbox"]
    I --> J["Ack / retry / reconcile"]
```

**Crucial atomic guarantee:** the intent and outbox message commit in the **same** database transaction, preventing "order committed with no durable signal to call remote." Afterward, the dispatcher provides **at-least-once delivery**, not automatic exactly-once side effects.

### 12.2. Minimal Outbox Record

```sql
CREATE TABLE integration_outbox (
    event_id              VARCHAR(80) PRIMARY KEY,
    operation_id          VARCHAR(80) NOT NULL,
    aggregate_id          VARCHAR(80) NOT NULL,
    destination_alias     VARCHAR(80) NOT NULL,
    payload_reference     VARCHAR(200) NOT NULL,
    status                VARCHAR(32) NOT NULL,
    attempts              INTEGER NOT NULL DEFAULT 0,
    next_attempt_at       TIMESTAMP WITH TIME ZONE NOT NULL,
    lease_owner           VARCHAR(80),
    lease_until           TIMESTAMP WITH TIME ZONE,
    created_at            TIMESTAMP WITH TIME ZONE NOT NULL,
    updated_at            TIMESTAMP WITH TIME ZONE NOT NULL
);
```

This syntax is **PostgreSQL-style illustrative SQL**; constraints/indexes, partitioning, JSON payloads, timezones, and retention must match your DB/version. Add an appropriate unique constraint to prevent two active operations for the same aggregate when required by business rules.

### 12.3. Fast Worker Claim Without Holding DB Locks During Send

A common pattern on DBs supporting `SKIP LOCKED`:

```sql
BEGIN;
SELECT event_id
FROM integration_outbox
WHERE status = 'PENDING'
  AND next_attempt_at <= CURRENT_TIMESTAMP
ORDER BY created_at
FOR UPDATE SKIP LOCKED
LIMIT 20;

-- Update selected IDs to IN_PROGRESS,
-- assigning lease_owner and lease_until if using leases.
COMMIT;

-- After COMMIT: call HTTP per operation, OUTSIDE any transaction.
```

`SKIP LOCKED` suits queue-like workers on supporting DBs, though its semantics differ from snapshot-consistent general queries. Never keep `SELECT ... FOR UPDATE` open while making HTTP calls; doing so merely moves the long lock into the worker.

### 12.4. Worker Crash After Remote Commit

```text
Outbox worker:
  1. Claim event E1.
  2. POST /reservations with idempotencyKey=R1.
  3. Provider commits reservation.
  4. Worker crashes before marking E1 SENT.
  5. Lease expires, another worker reclaims E1.
```

The new worker **may resend** the same operation. Side effects stay safe only when the provider supports **idempotency/deduplication or status lookup**. The outbox is a **durable at-least-once attempt-scheduling mechanism**; it does not make providers exactly-once on its own.

### 12.5. Transactional Outbox and Message Brokers

A variant commits the outbox event, publishes to Kafka/RabbitMQ, and lets a consumer call HTTP. Brokers/consumers can redeliver; idempotent consumers and business operation keys remain necessary. Never publish directly to a broker inside a DB transaction and assume broker publish and DB commit share atomicity unless using a verified coordination mechanism and accepting its limits.

## 13. Spring `@TransactionalEventListener(AFTER_COMMIT)`: Useful, Not Durable by Default

Spring supports running listeners by transaction phase:

```java
@TransactionalEventListener(phase =
        TransactionPhase.AFTER_COMMIT)
public void onOrderIntentCommitted(OrderIntentEvent event) {
    remoteGateway.reserve(event.operationId());
}
```

Benefit: prevents calling HTTP **before** the local transaction commits. However:

- Events by default live **in memory**; a process crash after commit and before callback loses the remote request without an outbox/recovery.
- The listener may run synchronously on the committing thread, making callers wait on HTTP after DB commit; framework resource/transaction-synchronization lifecycles must be understood.
- Performing new DB writes inside an after-commit callback has traps: resources may still be bound to the completed transaction; persisting outcomes independently may require a new transaction via proper proxy/transaction manager.
- `@Async` changes threads/context yet **does not create durable delivery**, does not guarantee ordering, and can lose events on process death.

**Conclusion:** `AFTER_COMMIT` suits best-effort post-processing or nudging an outbox dispatcher; it does not replace a transactional outbox when calling the partner must not be lost.

### 13.1. Decoupling Caller Latency via Durable Jobs

Your HTTP API can return:

```http
HTTP/1.1 202 Accepted
Location: /operations/reserve-R1
Content-Type: application/json

{"operationId":"R1","status":"PENDING"}
```

Callers poll/subscribe to operation status later; the dispatcher executes HTTP under job SLAs. `202` means only "accepted for processing," never that the remote reservation succeeded. If business demands a synchronous response, enforce tight budgets and recovery for unknown outcomes.

## 14. Sagas and Compensation: Local Transactions Cannot Span Multi-Service Flows

A workflow may span:

```text
Reserve inventory -> Authorize payment -> Create shipment
```

A saga treats each operation as an independent step with a **compensating action** when a later step fails. Never equate compensation with transaction rollback:

| Forward Step | Compensation Step (If Supported by Contract) |
| --- | --- |
| Reserve inventory | Release reservation |
| Authorize payment | Void authorization |
| Capture payment | Refund (not equivalent to void; incurs fees/delays) |
| Create shipment | Cancel shipment if not yet handed over |

Some actions are **not fully reversible**: emails sent, goods delivered, settled charges, dispatched notifications. Sagas may require manual remediation, partial compensation, or specialized business state workflows.

### 14.1. Saga State Machines Never Hold One DB Transaction Across the Flow

```mermaid
stateDiagram-v2
    [*] --> STARTED
    STARTED --> INVENTORY_RESERVED
    INVENTORY_RESERVED --> PAYMENT_AUTHORIZED
    PAYMENT_AUTHORIZED --> SHIPMENT_CREATED
    SHIPMENT_CREATED --> COMPLETED
    INVENTORY_RESERVED --> COMPENSATING: Payment rejected
    PAYMENT_AUTHORIZED --> COMPENSATING: Shipment rejected
    COMPENSATING --> COMPENSATED: All required reversals confirmed
    COMPENSATING --> RECONCILING: Compensation timeout / unknown
    RECONCILING --> COMPENSATED: Outcome verified
    RECONCILING --> MANUAL_REVIEW: Irrecoverable failure
```

Each state transition persists in a **short local DB transaction**. HTTP calls and backoff/scheduling happen outside. Sagas require operation IDs, idempotency keys for both forward and compensating calls, timeouts, and replay logic.

### 14.2. Choreography vs. Orchestration

- **Orchestration:** a coordinator decides next steps, retries, compensation, and overall state; easy to trace order, though the coordinator must be durable.
- **Choreography:** services react to events and emit new events; good decoupling, but harder to track failures, duplicate messages, and compensation ordering.

Neither is universally superior. For multi-provider HTTP integrations requiring strict audit/reconciliation, orchestration with durable state is usually easier to prove correct than scattered callbacks.

### 14.3. Idempotency for Compensation

`POST /reservations/{id}/release` can succeed and lose its response; retries must use a dedicated operation key for **release** or idempotent resource semantics—never reuse the "reserve" key for "release." A reservation must not be released twice into corrupt state; a charge must not be refunded twice if the provider contract lacks idempotency.

## 15. Choosing Patterns by Consistency and Latency Requirements

| Problem | Typically Suitable Pattern | Trade-Off |
| --- | --- | --- |
| GET external data for display, no DB write yet | HTTP call first, validate, then short DB tx if needed | Data may go stale before commit; check versions/business rules |
| Read DB to build idempotent outbound request, caller awaits response | Short DB claim/snapshot → HTTP → short DB finalize | Gaps and races require operation IDs/CAS |
| Persist business intent and guarantee provider call across crashes | Transactional outbox + durable dispatcher | Eventual completion, extra queue/ops dashboards |
| Multi-provider chain with business rollback | Saga with compensation/reconciliation | Not truly atomic; compensation can fail |
| Non-critical enrichment call | HTTP before/after DB tx per data dependencies | May serve stale/partial data per policy |
| Payment/stock reservation with dangerous duplicate side effects | Provider idempotency + status lookup + durable state | Depends on provider contract and retention window |
| Concurrent order mutations | Short DB locks + optimistic CAS/versioning | Conflicts must be resolved via domain state machine |
| External result not needed synchronously | `202 Accepted` + outbox/durable workflow | Caller must poll/receive operation callbacks |
| Provider supports only non-idempotent requests without lookup | Manual reconciliation/operational controls; rethink design | Cannot promise exactly-once when responses drop |

### 15.1. "HTTP Before Transaction" Also Has Risks

```text
HTTP reserve -> DB begin -> DB commit fails
```

No DB lock is held, yet a remote effect exists before local commit. You still need operation IDs/idempotency/compensation rather than assuming "flipping the order solves it."

### 15.2. "Commit DB Before HTTP" Also Has Risks

```text
DB commit: order marked PAID
HTTP charge: failed / timed out
```

Persisting the **final state** before remote confirmation makes the DB lie about reality. Persist an **intent/pending state** first, and transition to the final state only upon confirmation or authoritative reconciliation.

### 15.3. Never Use Locks as Workflow Coordinators

A long lock creates the illusion that a single worker owns the business operation, yet:

- Processes can crash.
- Leases can expire.
- External effects do not roll back when locks drop.
- Locks accidentally block user cancellations for minutes.
- Separate replicas do not share JVM mutexes.

Durable workflow records + logical owner/lease/fencing + CAS are usually far cleaner than holding locks across HTTP calls.

## 16. Spring RestClient: HTTP Adapter Outside DB Transactions

An HTTP gateway should own **transport and provider contracts**, never opening or mutating order transactions.

### 16.1. Typed Results and Clear Errors

```java
public final class InventoryConfirmedRejection
        extends RuntimeException {
    private final String reasonCode;
    public InventoryConfirmedRejection(String reasonCode) {
        super("Inventory rejected reservation");
        this.reasonCode = reasonCode;
    }
    public String safeReasonCode() { return reasonCode; }
}

public final class InventoryOutcomeUnknown
        extends RuntimeException {
    private final String reasonCode;
    public InventoryOutcomeUnknown(
            String reasonCode, Throwable cause) {
        super("Inventory outcome is unknown", cause);
        this.reasonCode = reasonCode;
    }
    public String safeReasonCode() { return reasonCode; }
}
```

Reason codes must be fixed safe constants such as `TIMEOUT_AFTER_SEND`, `CONNECT_INTERRUPTED`, `UPSTREAM_5XX_AMBIGUOUS`, or `UNEXPECTED_SUCCESS_PAYLOAD`; **never** embed raw provider bodies, credentials, or order/customer data in exception messages.

### 16.2. RestClient Reserve Operation (Illustrative)

```java
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.transaction.support.TransactionSynchronizationManager;

public final class RestInventoryGateway implements InventoryPort {
    private final RestClient http;

    public RestInventoryGateway(RestClient http) {
        this.http = http;
    }

    @Override
    public ReservationReceipt reserve(ReservationIntent intent) {
        if (TransactionSynchronizationManager
                .isActualTransactionActive()) {
            throw new IllegalStateException(
                    "Do not call Inventory API inside DB transaction");
        }

        try {
            return http.post()
                    .uri("/reservations")
                    .contentType(MediaType.APPLICATION_JSON)
                    .header("Idempotency-Key",
                            intent.idempotencyKey())
                    .body(new ReserveRequest(
                            intent.orderId(), intent.amount()))
                    .retrieve()
                    .body(ReservationReceipt.class);
        } catch (RestClientResponseException ex) {
            int status = ex.getStatusCode().value();
            if (status == 409) {
                // Confirmed rejection only if the provider contract
                // defines 409 on this endpoint as a definite business error.
                throw new InventoryConfirmedRejection(
                        "PROVIDER_CONFLICT");
            }
            throw new InventoryOutcomeUnknown(
                    "PROVIDER_HTTP_UNCERTAIN", ex);
        } catch (ResourceAccessException ex) {
            throw new InventoryOutcomeUnknown(
                    "NETWORK_OUTCOME_UNKNOWN", ex);
        }
    }

    private record ReserveRequest(
            String orderId, java.math.BigDecimal amount) {}
}
```

**This is an illustrative skeleton**, not a complete production adapter:

- `body(ReservationReceipt.class)` can return `null` or invalid data; verify status/headers, body schema, remote ID, and correlation with the original operation.
- `409` may indicate **duplicate/idempotency conflict**, not necessarily a rejected reservation; never hardcode classification without checking the contract.
- Other `4xx` codes may be bad requests, auth errors, or quota errors; `429` and `Retry-After` need dedicated typed handling/scheduling.
- `5xx`, lost responses, or timeouts require checking idempotency/status lookups; never simply mint a new key.
- HTTP connect, response, and overall deadlines must be configured at the connector/workflow level.
- `ResourceAccessException` covers varied local I/O/transport causes; classify failure phases if needed.
- The `TransactionSynchronizationManager` check is no substitute for testing; reactive transactions and non-Spring locks are not detected by this check.

### 16.3. Verify Provider Responses Before Committing

Upon receiving `201` and a receipt, verify:

```text
receipt.remoteReservationId != null / not blank
receipt.providerOperationId matches expected operation (if echoed)
received status and content-type match contract
amount/currency/items and tenant returned by provider match
response size/body decoding bounded
```

Never commit `RESERVED` on an HTTP 201 with an empty body when the contract requires a reservation ID. Corrupted responses leave the outcome **unknown**, requiring reconciliation rather than assuming the remote side did nothing.

### 16.4. Connection Pools Do Not Replace Transaction Control

`RestClient` may use JDK `HttpClient`, Apache HC5, Reactor Netty, or another factory. HTTP connection pooling optimizes outbound connections; it **does not** release DB connections or row locks. Conversely, the JDBC pool and HTTP pool are separate resource sets that can both saturate simultaneously when an external service slows down.

## 17. JDK HttpClient and HTTP Futures: Async Does Not Auto-Close Transactions

### 17.1. Anti-Pattern: Calling `sendAsync` Then `join` Inside a Transaction

```java
@Transactional
public void processOrder(String id) {
    OrderEntity order = repo.lockById(id).orElseThrow();
    HttpResponse<String> response = http.sendAsync(
            requestFor(order),
            HttpResponse.BodyHandlers.ofString())
            .join(); // Still blocks inside the transaction.
    applyResponse(order, response);
}
```

Because `join()` runs inside the transactional method, the thread still waits and the transaction stays open; merely switching from `send` to `sendAsync` **does not** shorten the transaction.

### 17.2. Anti-Pattern: Async Callbacks Mutating Managed Entities

```java
@Transactional
public void processOrder(String id) {
    OrderEntity order = repo.findById(id).orElseThrow();
    http.sendAsync(requestFor(order),
            HttpResponse.BodyHandlers.ofString())
        .thenAccept(response -> {
            order.setState("RESERVED");
            // Wrong: callback runs outside the transaction/thread
            // holding the persistence context, causing races/lost updates.
        });
}
```

JPA managed entities/persistence contexts must never be passed across threads as shared mutable objects. The callback can execute after the transaction commits, leave changes unpersisted, or race with other requests.

### 17.3. Correct Approach with CompletableFuture

```text
Tx A: commit immutable ReservationIntent
    -> http.sendAsync(request built from intent)
    -> classify response/error
    -> submit durable outcome handling job
    -> Tx B: reload current entity by ID; CAS/check operation ID
```

Pass only **immutable IDs/value snapshots** across async boundaries, never live `EntityManager`s or managed JPA entities. An unpersisted future has no durable owner and can be lost on process restart; pair critical external effects with outboxes/sagas.

### 17.4. Future Cancellation

`CompletableFuture.cancel(true)`/timeouts stop client tracking or attempt to abort the HTTP exchange, yet do not guarantee remote server rollback. Move the operation to `RECONCILING` when remote state is unverified; never declare `CANCELLED` solely from a Java future.

## 18. Reactive WebClient and Transaction Boundaries

### 18.1. Reactive HTTP Does Not Automatically Avoid DB Locks

`WebClient` avoids blocking the event loop on proper async HTTP paths, yet wrapping the entire chain in a **reactive DB transaction** still keeps the transaction open while waiting on the remote response:

```java
Mono<Void> unsafe = transactionalOperator.transactional(
        repository.loadForUpdate(orderId)
                .flatMap(order -> webClient.post()
                        .uri("/reservations")
                        .bodyValue(toRequest(order))
                        .retrieve()
                        .bodyToMono(ReservationReceipt.class))
                .flatMap(receipt ->
                        repository.updateReservation(receipt)));
```

If `repository` uses reactive DB access and `transactionalOperator` wraps the entire pipeline, the reactive transaction context/resource remains open while awaiting `WebClient`. **Non-blocking threads** do not mean **no held transactions/DB resources**.

### 18.2. Reactive Transaction Contexts Differ from Thread-Bound JPA

- Imperative Spring `PlatformTransactionManager` typically binds transactions to threads via `TransactionSynchronizationManager`.
- Reactive `ReactiveTransactionManager`/`TransactionalOperator` binds transactions to the **Reactor Context**, undetectable by thread-local checks.
- Constructing a cold `Mono` executes nothing; the transaction opens when subscription traverses the operator, per manager semantics.
- `publishOn`/`subscribeOn` do not release transactions; executing inside a transactional publisher still retains resources.

### 18.3. Two Separate Transaction Operators with Network I/O in Between

```java
import reactor.core.publisher.Mono;
import org.springframework.transaction.reactive.TransactionalOperator;

public Mono<ReservationReceipt> reserveReactive(
        String orderId,
        ReactiveOrderRepository orders,
        ReactiveInventoryPort inventory,
        TransactionalOperator transactions) {

    Mono<ReservationIntent> claim = transactions.transactional(
            orders.claimReservation(orderId));

    return claim
            .flatMap(intent -> inventory.reserve(intent)
                    .flatMap(receipt ->
                            transactions.transactional(
                                    orders.confirmIfCurrentOperation(
                                            intent, receipt))
                                    .thenReturn(receipt)));
}
```

Separation comes from **two distinct transactional publishers**: `claim` completes/commits before `flatMap` invokes `inventory.reserve`, and a fresh transaction records the result. Ensure no outer `TransactionalOperator` wraps the returned publisher and no open reactive DB session/transaction is shared beyond scope. This snippet shows the happy path only; add handling for unknown outcomes, confirmed rejections, and durable state/recovery.

### 18.4. Never Run Blocking JPA on the Event Loop

```java
// Anti-pattern when JPA is blocking:
return webClient.get()
        .uri("/items/42")
        .retrieve()
        .bodyToMono(ItemDto.class)
        .map(dto -> jpaRepository.save(map(dto)));
```

Calling blocking JPA on a Reactor Netty event loop stalls unrelated requests. If the system still uses JPA, run DB phases on a bounded worker scheduler/executor and never carry thread-bound transactions across async callbacks. With R2DBC, use reactive DB drivers/transaction managers properly. Both approaches still require **keeping network calls outside transactions**.

### 18.5. `@Transactional` + `@Async` Is Not a Magic Boundary

Calling an `@Async`-annotated method via proxy runs on another executor, so imperative transactions do not automatically propagate as the original transaction. Depending on proxy/annotation order, `@Transactional` on the async method may open a new transaction on the async thread. Never assume "it's async so no DB lock is held" or "because the caller has `@Transactional`, the callback commits atomically with it." Verify behavior with transaction-manager/connection metrics and explicitly separate bean/phase boundaries.

### 18.6. Never Call `subscribe()` After Commit for Fire-and-Forget HTTP

```java
@Transactional
public void saveIntent(String id) {
    repo.save(...);
    webClient.post().uri(...).retrieve()
        .bodyToMono(Void.class)
        .subscribe(); // Orphan remote operation.
}
```

The subscription can run **before the local transaction commits**, lacking a durable owner, error handler, cancellation/retry/trace context, or recovery. Use an outbox or an owned job orchestrator; never mistake fire-and-forget subscriptions for proper transaction boundaries.

## 19. Distributed Locks and Leases When Coordinating Jobs

### 19.1. JVM Mutexes Do Not Protect Multi-Replica Workflows

`synchronized(orderId)` is not a per-order distributed lock; it locks only an object monitor within one JVM—and locking on uninterned `String` instances is itself hazardous. Two pods can process the same order simultaneously even if each acquires its local lock.

### 19.2. Never Hold a Redis Lock Across Long HTTP Calls Without Lease Design

```text
Acquire lease TTL=5s
HTTP response takes 20s
Lease expires at 5s
Worker B acquires lease and repeats side effect
Worker A finally receives success
```

Even with renewal active, a lease can suffer split-brain during GC pauses, network partitions, or clock drift. Never assume holding/renewing a Redis lock forces the remote service to reject operations from a stale worker.

### 19.3. Fencing Tokens

A coordinator can issue **monotonically increasing fencing tokens** to each lease holder:

```text
Worker A token=41
Lease A expires
Worker B token=42
Provider/storage receives write token=42 -> accept
Worker A resumes with token=41 -> reject stale writer
```

Fencing works only if **the target resource actually validates the token and rejects older tokens**. Most REST providers do not accept arbitrary fencing tokens; in those cases rely on API-contract idempotency/operation ownership or scale back claimed guarantees.

### 19.4. DB Row Claim + Lease Often Beats Global Locks

A job/outbox worker can claim a pending record in a short transaction with owner, lease expiry, and CAS generation, **close the transaction before HTTP**, and finalize via CAS. Benefits: durability, inspectability, and clearer recovery than holding distributed locks across the network.

## 20. Deadlocks, Lock Timeouts, and Isolation Levels

### 20.1. Deadlocks When Transactions Acquire Locks in Different Orders

```text
Transaction A: lock ORDER 1 -> wait HTTP -> lock INVENTORY 2
Transaction B: lock INVENTORY 2 -> wait HTTP -> lock ORDER 1
```

Depending on DB/isolation, two transactions can deadlock. Holding locks across external waits widens the contention window. Mitigations:

- Enforce consistent lock acquisition ordering when touching multiple rows/tables.
- Keep critical transactions brief.
- Avoid nested DB transactions while outer locks are held.
- Retry **only the local DB transaction** on DB deadlocks/serialization failures; never automatically replay remote side effects inside that loop.
- Ensure business operations are idempotent if transactions must rerun.

### 20.2. Isolation Levels Cannot Rescue Network Dependencies

| Isolation/Locking | What It Helps With | What It Does Not Solve |
| --- | --- | --- |
| `READ COMMITTED` | Reduces some contention vs. stricter isolation depending on DB | Remote outcome atomicity |
| `REPEATABLE READ` | Snapshot consistency per DB semantics | External side effects outside DB |
| `SERIALIZABLE` | Protects serializable DB transactions when properly configured | HTTP services do not join DB serialization |
| `SELECT FOR UPDATE` | Locks rows needed to claim/mutate | Long locks during HTTP waits, remote rollback |
| Optimistic `@Version` | Detects lost updates/commit conflicts | Two remote charges before conflict detection |
| Unique constraint | Prevents duplicate operations/keys in DB | Provider duplicates if non-idempotent |

Never lower isolation merely to "lock less" when business invariants truly require serializability. Better to design short transactions and exact constraints.

### 20.3. Lock Timeouts Are Not HTTP Timeouts

Independent timeouts:

- **Lock timeout:** DB query waiting too long to acquire row/table locks.
- **Statement timeout:** DB SQL statement running/waiting past limit.
- **Transaction timeout:** total DB transaction exceeding threshold, per manager/DB.
- **JDBC pool acquire timeout:** waiting to borrow a connection from the pool.
- **HTTP connect timeout:** establishing TCP/TLS connection too slowly.
- **HTTP response/read timeout:** waiting for headers/data past specific threshold.
- **Overall workflow deadline:** total bound across DB/HTTP/backoff/reconciliation steps.

A 5-second HTTP timeout **does not replace** a DB lock timeout; a 30-second transaction timeout **does not undo** committed remote side effects.

## 21. Timeout Budgets and Retries: Reducing Unintended Resource Retention

### 21.1. One Overall Deadline Per Logical Operation

Suppose user-facing checkout has an 8-second deadline:

```text
input validation and auth             0.2s
Tx A: claim intent                    0.1s
HTTP inventory call                   up to 4.0s
possible short retry/backoff          up to 1.5s
Tx B: store confirmed outcome         0.2s
response serialization/queue reserve  0.5s
uncertainty/clock/network margin      1.5s
------------------------------------------
total budget                          8.0s
```

Numbers are illustrative; production uses p95/p99 measurements, provider SLAs, and caller deadlines. If the HTTP timeout exceeds 6 seconds, the whole workflow can breach the SLA even though every DB transaction is brief.

### 21.2. Measure Deadlines with a Monotonic Clock

```java
import java.time.Duration;

public final class WorkflowDeadline {
    private final long start = System.nanoTime();
    private final long durationNanos;

    public WorkflowDeadline(Duration budget) {
        if (budget.isNegative() || budget.isZero()) {
            throw new IllegalArgumentException("budget");
        }
        durationNanos = budget.toNanos();
    }

    public Duration remaining() {
        long elapsed = System.nanoTime() - start;
        long left = durationNanos - elapsed;
        return left <= 0
                ? Duration.ZERO : Duration.ofNanos(left);
    }
}
```

`System.nanoTime()` measures elapsed time within the **same JVM**; never transmit `nanoTime` values to other services. Cap huge caller-supplied budgets to prevent overflow. Use remaining time to bound HTTP timeouts/permit waits rather than resetting the budget on retries.

### 21.3. Retry Delays Must Never Sit Inside DB Transactions

```java
// Anti-pattern: lock remains held across backoff.
@Transactional
public void unsafe(String id) {
    Order order = repo.lockById(id).orElseThrow();
    for (int attempt = 0; attempt < 3; attempt++) {
        try {
            remoteCall(order); break;
        } catch (TransientRemoteException ex) {
            Thread.sleep(1000);
        }
    }
}
```

In production this would also need to handle checked interruption; it merely illustrates **placing sleep/retry inside a transaction**, not complete compilable code. Better: commit the DB claim, let a scheduler wait outside any transaction, pass each attempt through quota/bulkhead/timeouts, and open a short transaction upon result to finalize.

### 21.4. `Retry-After` and Quotas

If the Inventory API returns `429` with `Retry-After: 30`:

- Never hold a row lock, JDBC connection, or bulkhead permit for the 30-second wait.
- Checkpoint the workflow as `THROTTLED` or `PENDING_RETRY`, setting `nextAttemptAt`.
- When due, acquire a **fresh** quota permit without bursting concurrent requests.
- If the inbound request has only 3 seconds left, return a pending/deferred status instead of pretending completion.
- Do not mark the reservation definitely `FAILED` if the HTTP request could have been processed before the 429 or timeout; follow provider semantics.

### 21.5. Retry Idempotency Keys Must Survive Crashes

```text
operationId = reserve-ord-104-v3
idempotencyKey = 77f1...stable...

attempt 1 -> timeout
attempt 2 -> provider receives same key
worker crash
attempt 3 by recovered worker -> same key
```

Generate the key once and store it in the workflow record. For payment/inventory, never generate a new key inside `Mono.defer`/`Retry`/HTTP request factories; changing keys turns a retry into a **new business operation**.

### 21.6. Final Timeout Is Not System-Wide Transaction Cleanup

When a caller times out:

- DB transaction A may already have committed.
- The remote call may still be processing.
- A worker may be retrying or cancelling.
- An outbox event may still be pending.
- Operation state must reflect actual truth.

Callers should be able to query the operation ID instead of immediately firing a new checkout command. APIs should support `GET /operations/{id}` or callbacks/correlation to avoid duplicate actions.

## 22. Bulkheads, Queues, Circuit Breakers, and Connection Pools

### 22.1. Downstream Slowness Must Not Exhaust All Resources

Suppose the Inventory API's latency spikes to 30 seconds. If `OrderService` allows 500 concurrent HTTP calls:

```text
500 callers -> each waiting on Inventory -> 500 application threads/futures
DB Tx held?             NO (if boundary designed correctly)
HTTP resources consumed YES
Memory/queue pressure   YES
Provider stress         YES
```

Even with transactions cleanly split, **HTTP-side isolation** is needed so pressure does not simply shift to connection/thread/executor pools. Use:

- HTTP concurrency/bulkhead caps.
- Rate limiters per provider quota.
- Connect/response/overall timeouts.
- Circuit breakers to fail/defer early when downstream degrades.
- Bounded queues and admission control.
- Retry budgets/backoff with jitter.
- Durable schedulers for operations that must survive caller disconnects.

### 22.2. Bulkheads Are Not DB Locks

| Mechanism | Protects | When Released |
| --- | --- | --- |
| DB row lock | Data critical-section consistency | End of DB transaction |
| Hikari JDBC pool | Active database connections | When connection returns to pool |
| HTTP connection pool | Provider sockets | When HTTP response/body lifecycle finishes |
| HTTP bulkhead semaphore | Concurrent outbound operations | Upon complete/error/cancel of network attempt |
| Rate limiter | HTTP attempts per time unit | Per refill/window algorithm, not "released" like a semaphore |
| Job queue | Work backlog and fairness | When work is claimed/processed per policy |

Never hold an HTTP bulkhead permit across minutes of `Retry-After`; release and reschedule. Never hold a DB transaction while waiting for an HTTP bulkhead permit.

### 22.3. Circuit Breakers Do Not Roll Back Remote Operations

An open circuit breaker blocks **new attempts**, yet an in-flight operation may already have caused a side effect. With `CallNotPermittedException`, the circuit breaker at that layer blocked sending the request; however, if retries/proxies ran earlier, check whether any prior attempt for that operation was already sent.

Never transition `RECONCILING → FAILED` simply because the circuit breaker opened, and never trigger compensation without verifying prior side effects.

### 22.4. Two Pools, Two Failure Patterns

```text
Symptoms: Hikari active=max, pending>0, DB locks increasing
Likely:   DB transactions / connections held during HTTP wait.

Symptoms: Hikari normal, outbound HTTP pool pending=max,
          bulkhead full, provider latency high
Likely:   DB boundary improved, but external concurrency still too high.
```

Both conditions can occur simultaneously. Use tracing and pool/lock metrics to pinpoint which layer is saturated instead of blindly bumping one global setting.

## 23. Controlling Database and ORM Behavior in Spring

### 23.1. Flushing Can Acquire Locks Early

JPA may defer SQL `UPDATE`s until flush/commit, yet a query or `saveAndFlush` can force an early flush. Calling HTTP **after flush but before commit** keeps update locks held throughout the HTTP wait.

```java
@Transactional
public void unsafe(String id) {
    Order order = repo.findById(id).orElseThrow();
    order.setState("RESERVING");
    repo.flush();             // SQL UPDATE may already have executed.
    remoteInventory.reserve(id); // Lock may still be held.
}
```

Removing `flush()` does not make the code "right": commit still sits after HTTP, the transaction remains open, and implicit flushes can still happen earlier than expected.

### 23.2. Hikari Pool Metrics and Timeouts

With HikariCP, monitor:

- Active/idle/pending JDBC connections.
- Connection acquisition wait duration and timeout counts.
- Connection usage/hold time where instrumented.
- Long-running DB transactions.
- DB statement/query latency, lock waits, and deadlocks.

Exact metric names depend on Micrometer/Actuator/Hikari versions; check the actual registry rather than hardcoding names from a tutorial. Hikari's `connectionTimeout` bounds **waiting to acquire a connection**, not the maximum time a transaction may remain open.

### 23.3. Database-Side Observability

On PostgreSQL, inspect views like `pg_stat_activity`, `pg_locks`, `pg_stat_statements` (if configured), alongside `lock_timeout`/`statement_timeout`/`idle_in_transaction_session_timeout`. Read-only diagnostic query example:

```sql
SELECT pid,
       state,
       wait_event_type,
       wait_event,
       now() - xact_start AS transaction_age,
       now() - query_start AS statement_age
FROM pg_stat_activity
WHERE datname = current_database()
  AND xact_start IS NOT NULL
ORDER BY xact_start;
```

Avoid heavy diagnostic queries or exposing sensitive query text to broad monitoring; restrict `pg_stat_activity` access. On MySQL/InnoDB, use `performance_schema`/`information_schema`/engine status equivalents; syntax and semantics differ from PostgreSQL.

### 23.4. `idle in transaction` Deserves Attention

When a JDBC transaction runs SQL and then the app waits on HTTP without sending further SQL, the database sees the session **idle in transaction**. That does not mean the app is doing nothing; the thread is awaiting the network. Correlate request traces with DB PIDs/connection metadata where permitted to locate code holding transactions open.

### 23.5. Transaction Timeouts Are Guardrails, Not Design Fixes

Setting `@Transactional(timeout=...)` or DB statement/lock timeouts caps damage, yet:

- Transaction managers apply timeouts differently across JPA/JDBC statements.
- Timeouts may only trigger on the next SQL call rather than interrupting an active HTTP wait immediately.
- Remote HTTP side effects still commit despite local transaction timeout/rollback.
- Overly tight timeouts can trigger rollback/retry storms.

**Extract network I/O from DB transactions first**, then tune timeouts.

### 23.6. Never Cross Thread Boundaries with Sessions/Persistence Contexts

Never pass managed entities, lazy proxies, `EntityManager`, or `Connection` into `CompletableFuture` callbacks, `@Async` executors, `WebClient` pipelines, or other outbox workers. Pass only immutable DTOs/IDs/versions/operation metadata, and reload entities inside fresh transactions upon finalization.

## 24. Useful Cases for DB Locks—When Strictly Bounded

### 24.1. Claiming a Durable Job with a Short Lock

```text
Tx A:
  SELECT job ... FOR UPDATE SKIP LOCKED
  UPDATE job SET lease_owner=?, state='RUNNING', generation=gen+1
  COMMIT
External HTTP call (no DB Tx)
Tx B:
  UPDATE job SET state='DONE' WHERE id=? AND generation=?
  COMMIT
```

This is a **properly scoped** row lock: serializing claims in milliseconds without wrapping network I/O.

### 24.2. `SKIP LOCKED` Does Not Guarantee Strict Fairness

Multiple workers skip locked rows and pick later ones. For queues that is often fine; where strict ordering matters (e.g., per-order events), add partition/key ordering, sequence checks, or single logical owners. Never treat `SKIP LOCKED` as magic for exactly-once ordering.

### 24.3. When Values Must Be Read Before HTTP

Suppose order amounts/lines are read in Tx A, committed, and sent to Payment API. Prices might change meanwhile. Two patterns:

1. **Immutable order snapshot:** once checkout starts, freeze a business snapshot of amount/currency/items; any subsequent edits become a new operation. Usually safer for payments.
2. **Mutable with version:** record the version read in Tx A; check version before finalizing and compensate/reconcile if altered.

Never read once and assume amounts stay unchanged; equally, never hold a 30-second row lock to "keep prices frozen" when an immutable snapshot works.

### 24.4. Never Use Locks as Software Timeout Controls

A thread waiting on `FOR UPDATE` may hit a lock timeout; that does not mean a remote HTTP call running on another thread was cancelled or rolled back by the provider. Locks govern **internal data mutation rights**, not external operation deadlines.

## 25. Failure Windows When Splitting Transactions: Do Not Ignore Them

### 25.1. Failure Table by Timestamp

| Failure Point | Internal DB | External Provider | Required Handling |
| --- | --- | --- | --- |
| Before intent commits (Tx A) | No intent | HTTP not called | Return local error, send no request |
| After Tx A, before HTTP send | Intent `RESERVING` | Request uncertain | Worker resumes from durable intent |
| During HTTP send | Intent `RESERVING` | May be unreceived/partial | Retry per idempotency and outcome policy |
| Provider returns 201, before Tx B | Intent `RESERVING` | Reservation created | Confirm in Tx B; reconcile on crash |
| Provider processes, response lost | Intent `RESERVING` | Outcome unknown | Lookup by key/operation ID; no new operation |
| Tx B conflicts after provider 201 | Intent/state modified elsewhere | Reservation exists | Compensate/reconcile, never force-overwrite |
| Tx B commits, caller loses response | `RESERVED` | Reservation exists | Caller queries operation instead of retrying with new key |
| Compensation succeeds, local write fails | `RELEASE_PENDING` | Reservation may be released | Lookup/confirm compensation after restart |
| Outbox published, worker crashes before ACK | `PENDING`/`IN_PROGRESS` | Remote effect may exist | At-least-once retry same key, dedupe |
| User cancels after Tx A | `RESERVING`/`CANCEL_REQUESTED` | HTTP may be in flight | Manage cancel state, release if needed |
| API key expires between retries | `PENDING_RETRY` | Operation may exist | Bounded auth refresh, keep logical key |
| Quota exhausted | `PENDING_RETRY`/`THROTTLED` | Uncertain if 429 occurred | `Retry-After` + shared admission, no DB lock held |

### 25.2. Unknown Outcomes Are Real Business States

```text
Attempt sent       : YES
HTTP 201 received  : NO
Provider committed : UNKNOWN
Safe next action   : status lookup / same-key retry per contract
```

Never map `IOException`/`TimeoutException` straight to `DECLINED` or `REJECTED`. For systems lacking lookup/idempotency, you may need **manual reconciliation** and honest pending states rather than promising exactly-once semantics.

### 25.3. Persisting Unknown State Can Also Fail

For example, the provider response drops and the app tries `markUnknown`, only for the DB to time out. Because the intent committed in Tx A, a recovery worker scans operations stuck in `RESERVING` and queries the provider. **Never rely solely on an in-JVM catch block** to guarantee reconciliation happens.

### 25.4. Never Lose Data When Retrying Jobs

When a source job/event lives in an outbox, workers must track:

1. Attempt count and retry budget.
2. `nextAttemptAt`/provider cooldown.
3. Lease/owner/fencing generation.
4. Persisted idempotency key.
5. `UNKNOWN`/`RECONCILING` state when needed.
6. Business-aligned deadline/retention window.
7. Rules transitioning to `MANUAL_REVIEW` when confirmation is impossible.

### 25.5. Mistake: "Fast DB Commit Means Certain Outcome"

Two short transactions bound only local resources. End-to-end consistency comes from **protocols and business state machines**. Never treat "transaction B committed" as proof the provider won't run further async steps after returning 202.

## 26. API Contracts That Reduce the Need for Long Locks

### 26.1. Idempotency Keys for Side-Effectful POSTs

```http
POST /v1/reservations HTTP/1.1
Host: inventory.partner.example
Idempotency-Key: reserve-ord-104-op-17
Content-Type: application/json

{"orderId":"ord-104","sku":"P-42","quantity":2}
```

**Know the provider contract**:

- Key scope: per account, tenant, API key, endpoint, or system-wide?
- Key retention window: how long? Can it expire early?
- Does same key + same payload return the original result, or merely prevent duplicates?
- How is same key + different payload rejected?
- How are concurrent in-flight requests with the same key handled?
- Is there a status endpoint/operation ID for reconciliation on lost responses?
- Does 409 mean duplicate in progress, state conflict, or final business rejection?

Never simply attach an `Idempotency-Key` header and assume deduplication. If unsupported, use another protocol or acknowledge the unknown-outcome limitation.

### 26.2. Conditional Updates via Provider Version/ETag

A provider supporting `If-Match` lets updates succeed only if the resource version matches:

```http
PATCH /v1/reservations/H7 HTTP/1.1
If-Match: "reservation-v3"
Content-Type: application/json

{"action":"release"}
```

`412 Precondition Failed` may indicate the resource changed. This provides concurrency control on the **provider resource**, not cross-system atomicity with your internal DB. Ensure ETags/versions stay bound to the exact resource and tenant.

### 26.3. Status APIs for Long-Running Operations

```http
POST /v1/exports HTTP/1.1
Idempotency-Key: export-op-42

HTTP/1.1 202 Accepted
Location: /v1/operations/export-op-42
```

Persist the operation ID and poll/callback per deadline/job policy. Never hold a local DB transaction across exports lasting minutes or hours. Nor should 202 be treated as export completion.

### 26.4. Expiring Reservations Aid Compensation

For inventory, server-enforced reservation expiry/leases limit damage if `OrderService` crashes before releasing. However:

- Expiry must be enforced by the provider, not just a client timer.
- Leases might expire while payment is still processing.
- Renewals need idempotent APIs and clear operation ownership.
- `RESERVED` state in the local DB should not remain indefinitely once the provider lease expires.

### 26.5. APIs Without Status Lookup

If only `POST` and its HTTP response exist, with neither idempotency nor `GET` status, timeouts cannot establish whether the remote effect occurred. Confirm upfront whether the business accepts uncertainty/manual reconciliation; never paper over that gap with long DB transactions or blind auto-retries.

## 27. Testing Transaction Boundaries While HTTP Is Blocked

A unit test checking `@Transactional` method names does not prove row locks are released. Combine:

1. Testing transaction context when the HTTP adapter is invoked.
2. Testing against a real DB with **two independent connections/threads** while holding the HTTP response with a latch.
3. Proving a second transaction can read/lock the exact same row before HTTP completes.
4. Testing rollback/commit failures after remote success and verifying reconciliation.

### 27.1. Unit Test: No Spring Imperative Transaction Active During HTTP Call

Example using an in-memory state adapter alongside real `TransactionTemplate` in a Spring test context to verify boundaries:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.transaction.support.TransactionSynchronizationManager;

class TransactionBoundaryTest {
    private final TransactionTemplate transactions;
    private final InventoryPort inventory;

    TransactionBoundaryTest(
            TransactionTemplate transactions,
            InventoryPort inventory) {
        this.transactions = transactions;
        this.inventory = inventory;
    }

    @Test
    void httpCallIsOutsideTransaction() {
        ReservationIntent intent = transactions.execute(tx -> {
            assertTrue(TransactionSynchronizationManager
                    .isActualTransactionActive());
            return new ReservationIntent(
                    "ord-104", "op-17", "stable-key-17", 3L,
                    new java.math.BigDecimal("19.90"));
        });

        assertNotNull(intent);
        assertFalse(TransactionSynchronizationManager
                .isActualTransactionActive());
        inventory.reserve(intent);
        assertFalse(TransactionSynchronizationManager
                .isActualTransactionActive());
    }
}
```

This **shows the testing pattern only**: standard JUnit does not constructor-inject `TransactionTemplate`/`InventoryPort` without a Spring Test extension/configuration. Use `@SpringBootTest`/`@Autowired` or wire dependencies manually. Never annotate the test method itself with `@Transactional`, because the test framework will wrap the entire test in a transaction and break `assertFalse`.

### 27.2. Integration Test Using Delayed HTTP Server + Real DB

Use PostgreSQL Testcontainers (or an equivalent DB integration environment) with pool size ≥ 2 connections and an HTTP stub like `MockWebServer` that **blocks the response** via `CountDownLatch`:

```text
Test thread 1:
  reserve(orderId) asynchronously
  Tx A: claim row, COMMIT
  HTTP request reaches mock server, mock blocks response

Test thread 2:
  BEGIN separate DB transaction
  SELECT same order FOR UPDATE, with short lock timeout
  Assert lock acquired before mock HTTP response released
  ROLLBACK

Test thread 1:
  mock releases HTTP response
  Tx B: confirm result
  Assert business state RESERVED
```

**This is direct evidence** that transactions/locks closed before waiting on external HTTP in the tested design. When using optimistic versioning without row locks, measure DB connection usage and query/transaction states accordingly instead of relying solely on `FOR UPDATE`.

### 27.3. JUnit Latches: Avoid `Thread.sleep(500)`

Skeleton synchronizing a fake provider response:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import org.junit.jupiter.api.Test;

class DelayedInventoryStubTest {
    @Test
    void providerResponseCanBeHeldWhileOtherWorkRuns()
            throws Exception {
        CountDownLatch requestEntered = new CountDownLatch(1);
        CountDownLatch releaseProvider = new CountDownLatch(1);
        AtomicBoolean otherDbTransactionCompleted =
                new AtomicBoolean(false);

        Thread call = new Thread(() -> {
            requestEntered.countDown();
            try {
                if (!releaseProvider.await(3, TimeUnit.SECONDS)) {
                    throw new AssertionError("Stub timed out");
                }
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        });
        call.start();

        try {
            assertTrue(requestEntered.await(1, TimeUnit.SECONDS));
            // Real integration test: run a second DB transaction here,
            // acquiring a row lock while mocked HTTP response is blocked.
            otherDbTransactionCompleted.set(true);
            assertTrue(otherDbTransactionCompleted.get());
        } finally {
            releaseProvider.countDown();
            call.join(3000);
        }
        assertFalse(call.isAlive());
    }
}
```

**Explicit limitation:** this skeleton demonstrates latches instead of random sleeps; it **does not prove DB locks were released** because `otherDbTransactionCompleted` is merely a marker. Add Testcontainers DB + actual SQL as in section 27.2 before treating the test as proof of transaction boundaries.

### 27.4. Negative Test: Wrong Design Must Show Lock Waits

In an isolated test environment:

1. Tx A runs `SELECT FOR UPDATE`, keeping the transaction open.
2. Tx A calls a blocking mock HTTP server.
3. Tx B tries `SELECT FOR UPDATE` on the same row with a short DB lock timeout.
4. Assert Tx B blocks/times out while Tx A has not committed.
5. Release HTTP and commit/roll back Tx A, then verify the lock is freed.

Negative tests show the team **why** the anti-pattern is dangerous, though never run such tests against production databases. Use test isolation, DB lock timeouts, and strict cleanup so CI never hangs.

### 27.5. Test That Callers Are Not Wrapped by Outer Transactions

With `ReservationWorkflow.reserve`, a controller or service might accidentally add `@Transactional` higher up:

```java
@Transactional
public void controllerLikeOperation(String orderId) {
    reservationWorkflow.reserve(orderId);
}
```

Even though the workflow is unannotated, the **outer transaction remains active** on the same thread. Tests must confirm orchestration runs from a non-transactional entrypoint or dispatches out-of-scope (durable outbox) when the caller is inside a transaction. Never rely solely on the absence of annotations on inner methods.

## 28. Fault Injection: Testing Remote Success with Local Commit Failure

### 28.1. More Important Than Checking Only 200

A happy-path test sees only:

```text
POST /reservations -> 201
orders.state       -> RESERVED
```

Yet the deadliest failure is often **provider succeeded while DB failed to commit**:

```text
Tx A: RESERVING op=R1 committed
HTTP POST: provider creates reservation H7
Tx B: UPDATE fails (DB down / OptimisticLockException)
Result: remote H7 exists, local RESERVING remains
```

If tests assert only that `reserve` threw an exception, they miss the remote side effect. Assert:

- The durable operation still exists with key `R1`.
- The recovery worker detects stale `RESERVING`.
- Reconciliation queries the provider by `R1`/`H7` and resolves it.
- Final state never creates a second reservation.
- If the order is already `CANCELLED`, release/compensation is durably recorded.

### 28.2. HTTP Error Status When Remote Actually Committed

An HTTP test server receives the request, writes a record into an in-memory idempotency store, and closes the connection before sending the response:

```mermaid
sequenceDiagram
    participant W as Worker
    participant P as Mock provider
    participant S as Idempotency store
    W->>P: POST key=R1
    P->>S: Record operation R1 -> H7
    S-->>P: Commit success
    P--xW: Connection reset; no 201
    W->>P: GET status by key R1
    P->>S: Lookup R1
    S-->>P: H7 already created
    P-->>W: H7 confirmed
    W->>W: Tx B confirm H7
```

Expected:

1. Exactly **one logical reservation** in the server store.
2. Client may send multiple HTTP attempts, all using the same `R1`.
3. Local DB does not jump straight to `REJECTED` on `IOException`.
4. Recovery finishes after a crash without holding a DB transaction across HTTP.
5. If the provider lacks lookup/idempotency, tests must demonstrate the **unprovable remote outcome** path moving to manual review.

### 28.3. Testing Optimistic Conflicts After Remote Success

Fixture:

```text
Tx A: order state=RESERVING, operation=R1; commit
HTTP call: response delayed
Concurrent Tx: cancel order; commit
HTTP call: 201 reservation=H7
Tx B: CAS expected RESERVING/R1 -> 0 rows
Expected:
  - order remains cancelled according to domain transition policy
  - workflow creates durable release/compensation action
  - reservation H7 must not be silently orphaned
```

This is why you cannot "fix conflicts" by dropping CAS in Tx B: doing so turns late HTTP responses into **lost updates**.

### 28.4. Testing Outbox At-Least-Once and Crash Recovery

| Fault | Expected |
| --- | --- |
| Crash before Tx A commits | No half-written outbox event/intent |
| Crash after Tx A commits, before publish | Outbox worker still finds the event |
| Crash after HTTP success, before ACK | Replays same key; provider deduplicates |
| Two workers claim same event | Only one active lease/generation at a time per protocol |
| Lease expires before worker A finishes | Worker A blocked by fencing/CAS from writing stale outcome |
| Worker records result, crashes before deleting event | Idempotent re-processing, no duplicate side effects |
| Provider 429/503 | Backoff and quota gating, no DB lock held while waiting |
| DB outage when updating result | Durable reconciliation/retry, never assumes remote failed |
| Cancel event after reserve | Compensation persisted, never falsely marked completed |
| Provider idempotency key expired | Stops blind replay; status lookup/manual remediation per policy |

### 28.5. Testing Transaction Duration Under Load

A load test should collect simultaneously:

- p50/p95/p99 **DB transaction duration**.
- p50/p95/p99 **JDBC connection hold time** if instrumented.
- Row lock wait times and deadlock/serialization failure counts.
- Hikari active/pending/acquire timeout counts.
- Outbound HTTP latency, timeouts, and concurrent calls.
- 429/503 rate limits and retry amplification.
- End-to-end order workflow latency.

Compare the **anti-pattern** against the **transaction-split** implementation under identical load profiles in staging. Expect transaction-split to slash DB resource hold times even when downstream latency is high; do not expect HTTP latency itself to shrink if the provider stays slow.

### 28.6. Testing Async/Reactive Cancellation

With `WebClient` or JDK `sendAsync`:

1. Start remote call after Tx A commits.
2. Cancel caller subscription/future before provider responds.
3. Verify no DB transaction is held during the window.
4. Verify HTTP/worker resources release per transport semantics.
5. Verify the operation retains an owner/recovery path if the remote side effect is critical.
6. Verify client-side cancellation is never mistaken for remote rollback.

Tests must distinguish **client-side cancel** from **provider-API-confirmed cancellation**.

## 29. Security: Even Short Transactions Need Valid Context and Secrets

### 29.1. Never Store Tokens in Outbox Payloads

An outbox is durable storage that often outlives access tokens. Never store:

```json
{
  "authorization": "Bearer <secret-token>",
  "url": "https://provider.example/api?signature=<presigned-secret>",
  "customerCardNumber": "<sensitive-data>"
}
```

Store **destination alias, operation ID, payload reference, and minimal business-safe fields**, then fetch scoped tokens from a secret manager at dispatch time. If payloads must carry PII, encrypt at rest, restrict read permissions, and enforce retention/erasure policies.

### 29.2. Auth Context Can Change Before the Worker Runs

Tx A is approved by user A at 10:00; the worker calls the provider at 10:05. Meanwhile, user A loses permissions or the tenant is suspended. Design must decide:

- Does the operation rely on **authorization checked at command intake**, or must it re-authorize before dispatch?
- Does the service-to-service token carry the right audience/scope at call time?
- Operation records keep authenticated identity/tenant references without storing raw bearer tokens.
- If policies change, should the worker cancel/reconcile or finish already-approved operations?

This is a business/security decision—never let "there's already an outbox event" bypass authorization.

### 29.3. URI Allowlists and SSRF

Provider responses or outbox payloads may contain `callbackUrl`, `nextLink`, or `statusUrl`. Never let workers call arbitrary absolute URLs with network trust/tokens:

- Enforce approved scheme/host/port and origin identity.
- Enable TLS hostname verification and mTLS where required.
- Forbid unapproved cross-origin redirects.
- Block private/loopback/link-local destinations at the egress boundary on untrusted inputs.
- Never forward bearer tokens across redirects or payload-supplied status URLs outside the contract.

A cleanly split DB transaction coupled to an SSRF-vulnerable worker is still a dangerous integration.

### 29.4. Keep Sensitive Data Out of Logs and Traces

Avoid logging raw request/response bodies containing order/customer/payment data, `Authorization` headers, cookies, secret-treated idempotency keys, presigned URLs, or full query strings. Log safely:

```json
{
  "operation": "inventory.reserve",
  "provider": "inventory-partner",
  "workflowState": "RECONCILING",
  "httpOutcome": "TIMEOUT_UNKNOWN",
  "databaseTransactionActiveAtHttpCall": false,
  "retryAttempt": 2,
  "traceId": "safe-correlation-id",
  "remoteReferencePresent": false
}
```

Never attach raw `orderId`/`tenantId` to high-cardinality metric labels; logs may carry hashed/redacted references when policy permits.

### 29.5. Races Between Auth, Data, and HTTP

If `OrderService` reads tenant/amount before HTTP and another worker later alters ownership/amount, Tx B must verify operation generation/context or compensate. **An authorized command must never let stale results overwrite newer data** bypassing state transition rules.

## 30. Observability: Separating DB Wait from HTTP Wait

### 30.1. Trace Spans Reveal Transactions Wrapping HTTP

```text
HTTP SERVER span: checkout                          9.2s
  Spring transaction span (suspicious)              9.0s
    SQL SELECT FOR UPDATE                            15ms
    HTTP CLIENT POST inventory                       8.5s
    SQL UPDATE                                       10ms
  JDBC COMMIT                                         5ms
```

If a DB transaction span wraps an entire HTTP client span, that is a red flag **worth investigating**. Not all tracing instrumentation creates exact DB transaction spans automatically; correlate via Micrometer/observability and DB metrics.

After splitting:

```text
Checkout workflow                                      9.2s
  Tx A: claim intent                                  25ms
  HTTP CLIENT POST inventory                           8.5s
  Tx B: finalize                                      30ms
```

End-to-end latency may still be 9 seconds, yet JDBC connection/row-lock pressure drops sharply. **Never measure total latency alone** while ignoring resource hold times.

### 30.2. Suggested Metrics

| Metric | Meaning |
| --- | --- |
| `db_transaction_duration_seconds` | Transaction age per operation/role |
| `db_lock_wait_seconds` | Time spent waiting on lock contention |
| `db_deadlocks_total` | DB-detected deadlocks |
| `jdbc_pool_active` | Active JDBC connections |
| `jdbc_pool_pending` | Requests waiting for connections |
| `jdbc_pool_acquire_seconds` | Connection acquisition time |
| `http_client_duration_seconds` | Network attempt duration |
| `http_client_inflight` | Concurrent active outbound calls |
| `http_client_timeouts_total` | Timeouts by type |
| `workflow_state_age_seconds` | Age of pending/reconciling operations |
| `outbox_pending_events` | Pending backlog |
| `outbox_lease_expired_total` | Expired leases |
| `reconciliation_attempts_total` | Provider state lookups |
| `compensation_pending_total` | Remote effects awaiting reversal |
| `idempotency_conflicts_total` | Provider duplicate/mismatch outcomes |
| `workflow_retry_attempts_total` | Retry amplification |

These are **suggested names**; actual meters from Hikari, Spring, Micrometer, OpenTelemetry, and DBs vary by version/config. Never measure a single "time inside `@Transactional`" metric and assume all of it is DB locking; combine SQL/lock/connection events to diagnose accurately.

### 30.3. Production Symptoms

| Symptom | First Diagnosis |
| --- | --- |
| Hikari `active=max`, pending rising, HTTP p99 high | Find transactions holding connections across network waits |
| Prolonged DB `idle in transaction` | Inspect thread/call stacks between SQL statements |
| Deadlocks rise when provider slows | Check locks held across HTTP and lock ordering |
| HTTP 429s rising while DB pool is healthy | HTTP rate limiter/retry storm |
| Outbox pending rising while DB pool is healthy | Provider outage/quota or low worker capacity |
| `RESERVING` exceeds SLA with no worker | Recovery/scheduler ownership gap |
| Remote reservation exists but DB is `REJECTED` | Outcome classification/compensation bug |
| Two reservations for one order | Idempotency/duplicate-claim race |
| Low JDBC connections yet high request threads | Blocking HTTP wait/worker-pool bottleneck |
| Reactive event loop blocked | Blocking JPA or heavy validation on event loop |

### 30.4. Actionable Alerts

Examples:

- `db transaction p99 > threshold` **correlated with** rising `HTTP p99`.
- Hikari `pending > 0` across multiple windows, `acquisition timeouts > 0`.
- `RESERVING`/`RECONCILING` state age exceeding SLA with recovery worker stalled.
- Outbox oldest pending age exceeding threshold.
- Compensation failure age exceeding SLA.
- Remote provider 429 rate jumping after a retry-policy deployment.

Calibrate thresholds from operational baselines, DB capacity, and provider SLAs; no universal number fits every system.

### 30.5. Incident Response When Locks Are Held Across HTTP

1. Identify HTTP caller operations and long-running DB transactions.
2. Locate SQL acquiring locks; inspect `wait_event`/deadlocks/connection pool metrics.
3. Check client timeouts/retries/backoff and in-flight request counts.
4. For immediate mitigation, tighten admission/bulkheads, reduce/disable retries, and pause/defer background jobs.
5. Never mass-kill DB transactions blindly without knowing if remote effects committed; doing so leaves orphan charges/reservations.
6. Once stabilized, reconcile `UNKNOWN` outcomes and repair state.
7. Follow up architecturally by splitting transactions, adding outbox/idempotency, and adding regression tests.

## 31. Twenty Anti-Patterns and Fixes

### 31.1. `@Transactional` Wrapping Both DB and HTTP

```java
@Transactional
public void reserve() {
    repo.lockAndUpdate();
    provider.reserve(); // Network call inside transaction.
}
```

**Issue:** Connections/row locks stay held across network waits. **Fix:** Commit DB intent before HTTP, finalize in a separate transaction with operation/state/idempotency tracking.

### 31.2. `sendAsync().join()` Inside a Transaction

Switching to an HTTP future while calling `join()` inside a transactional method still blocks. **Fix:** Exit the transaction before awaiting results, never pass managed entities into callbacks, and give critical jobs durable owners.

### 31.3. Holding `SELECT FOR UPDATE` Across Backoff Retries

```java
@Transactional
void unsafe() {
    lockRow();
    for (...) {
        try { callHttp(); }
        catch (...) { sleep(backoff); }
    }
}
```

**Issue:** Locks stay held across all backoff sleeps. **Fix:** Run retry schedulers outside transactions, acquiring quota/bulkhead permits per attempt and releasing promptly.

### 31.4. Treating `readOnly` Transactions as Holding Zero Connections

`@Transactional(readOnly=true)` does not guarantee zero JDBC resource retention. **Fix:** Measure actual transaction/connection durations; finish DB reads before network calls.

### 31.5. Using `REQUIRES_NEW` Inside Long Outer Transactions

**Issue:** Outer still holds connections/locks while inner demands a second connection, worsening pool starvation. **Fix:** Remove the outer scope from the orchestrator and run independent short DB phase transactions properly.

### 31.6. Self-Invocation Tricks Thinking Transactions Opened/Closed

`this.saveIntent()` with `@Transactional` in the same bean bypasses the Spring proxy. **Fix:** Put transaction methods on separate beans called via proxies or use `TransactionTemplate`; verify with tests.

### 31.7. Assuming DB Rollback Cancels Payments

**Issue:** Committed remote charges persist. **Fix:** Use idempotency/status lookups/compensating refunds or voids with durable state; never equate DB atomicity with REST atomicity.

### 31.8. Treating Timeouts as Provider Rejections

**Issue:** The provider may have processed the request. **Fix:** Use `UNKNOWN`/`RECONCILING` states and look up by operation key; never mark definitely `FAILED` without proof.

### 31.9. Writing Final State Before HTTP

```text
Tx: order.state=PAID; commit
HTTP charge: fail
```

**Issue:** The database asserts an unconfirmed outcome. **Fix:** Persist `PAYMENT_PENDING`/intent; mark paid only after provider confirmation or reconciliation.

### 31.10. Splitting HTTP Out Without Checking Version/State

**Issue:** Meanwhile the order was cancelled; a late response overwrites `CANCELLED` with `RESERVED`. **Fix:** Tx B uses CAS on `operationId`/state/version and compensates on conflict.

### 31.11. Passing JPA Entities into Async Callbacks

**Issue:** Breaks persistence-context thread safety, lazy loading, and causes lost updates. **Fix:** Pass immutable IDs/versions/snapshots and reload inside fresh transactions on finalization.

### 31.12. Calling `subscribe()` Inside a Transactional Method "Not to Block"

**Issue:** Request may execute before commit as an orphan subscription lacking error/recovery paths. **Fix:** Use a transactional outbox or durable orchestrator; never substitute fire-and-forget for ownership.

### 31.13. Treating `@TransactionalEventListener(AFTER_COMMIT)` as Guaranteed Delivery

**Issue:** Crashes between commit and callback lose events; listeners are not durable by default. **Fix:** Persist an outbox in the same commit and let the listener merely wake the dispatcher.

### 31.14. Outbox Workers Holding Transactions During HTTP Calls

**Issue:** Worker runs `FOR UPDATE SKIP LOCKED` and calls the provider before `COMMIT`, moving the anti-pattern into the worker. **Fix:** Claim/lease + commit first, call HTTP outside transactions, then finalize in Tx B.

### 31.15. Assuming Outbox Means Exactly-Once Remote Side Effects

**Issue:** Workers can crash after remote success and before local ACK. **Fix:** Pair with provider idempotency using the same logical key or lookups; outboxes guarantee at-least-once delivery.

### 31.16. Distributed Lock TTL Shorter Than HTTP Without Fencing

**Issue:** Lease expires and another worker resends while the old worker is still running. **Fix:** Fencing if provider supports it, local CAS/operation ownership, and idempotency; avoid holding locks across network waits.

### 31.17. Enlarging the JDBC Pool to "Fix" 30-Second HTTP Timeouts

**Issue:** Raises DB concurrency/lock contention without speeding up downstream. **Fix:** Split transactions, enforce timeout budgets and HTTP bulkheads, then size pools via load tests.

### 31.18. Believing Open Circuit Breakers Mean Zero Side Effects

**Issue:** Prior attempts may already have sent; breakers only block new attempts at their layer. **Fix:** Persist operation state and reconcile; never discard unknown outcomes.

### 31.19. Wrapping Entire WebClient Chains in `TransactionalOperator`

**Issue:** Reactive transactions can still hold DB connections/contexts while `Mono` awaits HTTP. **Fix:** Wrap only individual short DB `Mono`s, keeping HTTP publishers **outside**.

### 31.20. Marking Business Success Immediately on HTTP 202

**Issue:** Provider only accepted the job; execution is unfinished. **Fix:** Persist remote operation IDs, poll/callback via a state machine, and never hold local transactions while awaiting remote jobs.

## 32. Scenario Exercises and Guided Solutions

### A — 50 Concurrent Checkouts, 12-Second Provider Response

Hikari pool has 20 connections. Each `@Transactional` request locks the order then calls HTTP.

**Guidance:** High probability of connection saturation and lock waits. Measure connection hold time, DB transaction ages, and HTTP latency; split into short claim commit before HTTP and short finalize after, while bounding outbound concurrency and job queues.

### B — DB Commit Fails After Payment 201

Payment API returned 201 with a charge ID, then Tx B throws a constraint exception.

**Guidance:** Never assume the charge rolled back. Tx A's durable intent must survive; reconcile the charge and either finalize or reverse it. If business rules forbid keeping the charge, void/refund per contract with auditing.

### C — Client Timeout After POST

Client received no response; provider may have created the reservation.

**Guidance:** Mark `UNKNOWN`; run status lookup by stable key or retry with the same key if provider deduplication permits. Never generate a new operation key per attempt.

### D — `@Transactional(readOnly=true)` Followed by HTTP Call

Service reads DB, makes a 30-second HTTP call, assuming read-only prevents holding DB connections.

**Guidance:** Read-only is a hint/setting per manager; transactions, persistence contexts, and connections may remain held. Move DB reads into short transactions and copy values to immutable snapshots before network calls.

### E — `REQUIRES_NEW` Inside an Outer Checkout Transaction

Outer already locked the order; inner audit transaction grabs a second connection. Under load, Hikari pending counts spike.

**Guidance:** Outer still holds resources while inner adds demand; remove the outer transaction from the workflow, bound concurrency, or write outbox audit records inside the same short transaction if atomicity is required.

### F — Bypassed Self-Invocation

Service calls `this.beginTx()`, expecting intent commit before outbound HTTP, yet `@Transactional` on `beginTx` never runs.

**Guidance:** Spring proxies do not intercept self-calls. Move transaction methods to another bean invoked via proxy or use `TransactionTemplate`; verify active/committed transaction boundaries in tests.

### G — Reactive WebClient Returning Mono Inside a Long Transaction

`TransactionalOperator.transactional(loadFromDb().flatMap(order -> webClient.post(...)))`.

**Guidance:** Reactive transaction context wraps the HTTP publisher; it does not block threads, yet still holds DB resources. Wrap DB `Mono`s **separately**, run HTTP in between, and avoid outer wrappers.

### H — Worker Calling HTTP Inside SQL `FOR UPDATE SKIP LOCKED`

Outbox worker claims 20 rows and keeps the DB transaction open until the provider responds.

**Guidance:** Still a long transaction; claim/lease + commit in milliseconds, run HTTP outside, then finalize in a short Tx. Use generations/fencing to block stale worker writes.

### I — Process Crash After Outbox COMMIT, Before Dispatch

Order is `RESERVING`, outbox event `PENDING` has not been sent.

**Guidance:** Outbox scanner/dispatcher picks up the record; the event survived. No user retry is needed to trigger it. Test lease/`nextAttemptAt`/recovery.

### J — Worker Crash After Provider 201, Before Outbox ACK

Another worker will retry the operation.

**Guidance:** At-least-once delivery relies on stable idempotency keys and provider deduplication/status lookups. Count logical provider reservations, not just HTTP attempts.

### K — User Cancels Order While HTTP Is In Flight

Tx A committed `RESERVING`, Inventory API remains slow; cancellation commits `CANCELLED`.

**Guidance:** Tx B verifies state/operation ID before marking `RESERVED`. If remote returned 201, persist durable release/compensation; never overwrite cancellation.

### L — `@Async` Callback Mutating a Managed Entity

Transactional method creates a JPA entity, passes it to `CompletableFuture.thenAccept`, and mutates setters 3 seconds later.

**Guidance:** Never share managed entities/persistence contexts across threads; callbacks must reload the entity in a fresh transaction and use CAS on `operationId`/version.

### M — Provider Returns 429 `Retry-After: 60`

`OrderService` request has 5 seconds of deadline left; code considers `Thread.sleep(60000)` inside the transaction.

**Guidance:** Never hold DB resources waiting for quota; checkpoint `PENDING_RETRY` with `nextAttemptAt` outside transactions, return 202/deferred to caller, and enforce shared quota gates.

### N — Outbox Worker Loses Lease While Calling Provider

Worker A's lease is 5 seconds, HTTP takes 20 seconds, Worker B reclaims.

**Guidance:** Lease expiration creates duplicate-attempt risk; enforce local version/fencing/CAS, remote idempotency, and timeout policies. Lease renewal helps, yet never guarantees the provider rejects the old worker.

### O — Payment Provider Does Not Support Idempotency

HTTP response drops, and no status endpoint exists.

**Guidance:** Cannot prove an exactly-once outcome; stop blind retries, route to `RECONCILING`/`MANUAL_REVIEW`, negotiate a better protocol, or explicitly accept business ambiguity.

### P — JPA `saveAndFlush()` Followed by HTTP

Developer assumes flushing wrote to DB so the transaction is practically done, and calls HTTP inside the same method.

**Guidance:** Flush is not commit; row locks remain held until transaction end. Commit before HTTP in a short Tx and track workflow state explicitly.

### Q — 2-Second DB Lock Timeout, 30-Second HTTP Timeout

Team thinks a transaction cannot hold locks >2 seconds because `lock_timeout` is set.

**Guidance:** Lock timeout usually governs **waiting to acquire a lock**, not how long an **already-held lock** can last. DB statement/transaction timeouts differ from HTTP timeouts; separating network I/O is the architectural fix.

### R — Treating 202 Response as Stock Reserved

Inventory API returns 202 and an operation ID; worker marks `RESERVED`.

**Guidance:** 202 means accepted only; persist `PENDING_REMOTE`/operation ID and poll/callback to confirm final status without holding DB transactions open.

### S — Deadlocks Rising with HTTP p99

Two transactions lock Order and Inventory rows in opposite orders, then call HTTP.

**Guidance:** Shrink transaction durations and enforce consistent lock order; DB deadlock retries must replay **only the local DB transaction**, never remote charges/reservations.

### T — Circuit Breaker Opens After 10 Failures

Service marks all outbox operations `FAILED`, including operations that already sent remote calls before the breaker opened.

**Guidance:** Open breakers block future attempts only. Already-sent operations with unknown outcomes still require reconciliation; never assume remote rollback.

### U — Application Crawls While DB CPU Is Only 5%

Hikari `active=max`, pending high, `idle in transaction` for tens of seconds, HTTP p99 at 25 seconds.

**Guidance:** DBs do not burn CPU when connections/transactions wait on networks; locate transaction spans wrapping HTTP, lock acquisitions, and pool waits. Split transactions and add HTTP bulkheads rather than blindly increasing the DB pool.

### V — Status Lookup Slower Than Caller SLA

After POST timeout, provider requires polling 30–60 seconds later.

**Guidance:** Never hold caller connections or DB transactions open for 60 seconds; commit `RECONCILING`, return operation ID/pending, and let a durable scheduler poll per policy.

### W — Immutable Snapshot vs. Order Modified Mid-Checkout

Tx A reads total USD 19.90, then another worker changes order total before Tx B. Remote already charged 19.90.

**Guidance:** Freeze an order snapshot for the payment intent or use CAS versioning in Tx B; if valid edits caused a mismatch, trigger compensating refunds or reconciliation. Never mark `PAID` for the new total ignoring the actual charged amount.

### X — Compensation Also Times Out

Remote reservation succeeded (201) while DB order cancelled; workflow sends release and hits timeout.

**Guidance:** Move to `RELEASE_PENDING`/`RECONCILING` with a dedicated release idempotency key or status lookup; never mark `RELEASED` blindly. Manage expiry/retention and manual review if unresolvable.

## 33. Pre-Production Design and Operations Checklist

### Transaction Boundaries

- [ ] Mapped every `BEGIN → SQL → COMMIT/ROLLBACK` path for the operation.
- [ ] No HTTP/network waits, sleep/backoff, external RPCs, or blocking queues inside resource-holding DB transactions without reviewed justification.
- [ ] HTTP client calls from orchestration are **not wrapped in an outer `@Transactional`**.
- [ ] Verified no Spring proxy self-invocation bypasses; transaction methods traverse proxies or use `TransactionTemplate`.
- [ ] If using `REQUIRES_NEW`, evaluated outer connection/lock holds and pool demand.
- [ ] Never confuse `flush()` with commit; verified when SQL acquires row locks.
- [ ] Never assume `@Transactional(readOnly=true)` holds zero connections or snapshots.
- [ ] Never rely on OSIV/lazy loading to mask broken transaction boundaries.
- [ ] Measured actual DB transaction age, lock waits, and connection hold times when providers slow down.
- [ ] Configured lock/statement/transaction/pool acquire timeouts separately from HTTP timeouts.

### Concurrency and Internal Data

- [ ] Intents claimed atomically via short row locks, CAS/versioning, or unique constraints.
- [ ] Logical `operationId` and idempotency key persisted before remote attempts.
- [ ] Phase D verifies `operationId`, generation/version, and legal domain state transitions.
- [ ] Concurrent cancellations/modifications during in-flight HTTP have dedicated tests.
- [ ] Never force-overwrite newer orders with stale operation outcomes.
- [ ] Managed JPA entities/`EntityManager`/`Connection` never cross async/thread boundaries.
- [ ] Leases include owner/generation/expiry and crash recovery.
- [ ] If using fencing, target resources genuinely validate tokens; never mistake Redis locks for provider idempotency.
- [ ] Immutable business snapshots protect amounts/currencies/items when external actions depend on them.

### Remote HTTP Client

- [ ] Outbound destinations/redirects adhere to egress allowlists; TLS verification/mTLS and token audiences match.
- [ ] Connection pooling, connect timeouts, response/body timeouts, and overall deadlines configured.
- [ ] Retries apply only to failures matching method/idempotency semantics.
- [ ] 429/503 `Retry-After`/backoff runs **outside** DB transactions and bulkhead permits.
- [ ] Max attempts, retry budgets, quotas, and concurrency caps enforced per provider.
- [ ] HTTP 200/201/202 distinguished, bodies/headers validated before final DB state.
- [ ] Cancellations/timeouts never misclassified as provider rollbacks or definite rejections.
- [ ] Never generate fresh idempotency keys per retry/future subscription.
- [ ] Blocking client calls run only on sized worker threads; never block Reactor event loops.
- [ ] Error bodies bounded and redacted; tokens, PII, and unnecessary raw payloads never logged.

### Outbox, Saga, and Recovery

- [ ] For mandatory remote actions, intent + outbox commit atomically in the same local DB transaction.
- [ ] Workers claim/lease via short transactions and commit **before sending HTTP**.
- [ ] Outbox delivery treated as at-least-once, never promising automatic exactly-once remote effects.
- [ ] Worker crashes before/after HTTP, after provider commit, and before local ACK all have recovery paths.
- [ ] Operations stuck in `RESERVING`/`RECONCILING` are found and handled by a scanner.
- [ ] Confirmed rejections and unknown outcomes are classified separately.
- [ ] Saga compensations have idempotency/expiry; irreversibilities are accounted for.
- [ ] Compensation timeouts also have durable pending states and reconciliation.
- [ ] `202`/polling status APIs used when operations outlast caller SLAs.
- [ ] `@TransactionalEventListener(AFTER_COMMIT)` and `@Async` are never treated as durable delivery.
- [ ] Outbox payloads minimized/encrypted by sensitivity; workers fetch scoped tokens at dispatch.

### Reactive and Asynchronous Code

- [ ] `sendAsync`/`CompletableFuture` never calls `join`/`get` inside DB transactions.
- [ ] Managed JPA entities are never mutated inside `thenAccept` or across threads.
- [ ] `TransactionalOperator` wraps only **individual short DB publishers**, never outbound `WebClient` network waits.
- [ ] Never fire-and-forget `subscribe()` on `WebClient` `Mono` inside transactional services.
- [ ] Blocking JPA executes on bounded executors/schedulers, never on Reactor Netty event loops.
- [ ] Cancellations/exceptions release HTTP connections, buffers, bulkhead permits, and worker resources.
- [ ] Never leave orphaned operations running after caller disconnect without durable ownership.

### Testing

- [ ] Delayed HTTP responses + **separate DB transactions** prove row locks release before responses return.
- [ ] Tests prove no imperative transaction is active during HTTP calls, catching accidental outer wrappers.
- [ ] Tested remote 201 followed by Tx B failure.
- [ ] Tested remote commit with lost response, same-key retries, and reconciliation.
- [ ] Tested user cancellation mid-call, CAS conflicts, and compensating releases.
- [ ] Tested crashes between Tx A/outbox commit and dispatch.
- [ ] Tested worker crashes after remote commit and before ACK/recovery.
- [ ] Tested lease expiration where stale workers cannot overwrite newer generations.
- [ ] Tested provider 429 `Retry-After` holding zero DB transactions/locks/HTTP bulkhead permits.
- [ ] Tested open circuit breakers, timeouts, 503s, retries, and quotas under load.
- [ ] Tested reactive transaction boundaries with R2DBC integration if using a reactive stack.
- [ ] Tested DB long-transaction metrics, Hikari pool saturation, and deadlocks in isolated load environments.

### Observability and Incident Recovery

- [ ] Metrics separate HTTP latency from JDBC connection hold times, DB lock waits, and transaction ages.
- [ ] Dashboards track oldest pending outbox age, `RECONCILING` backlog, and compensation failures.
- [ ] Alerts fire when JDBC pending/acquire timeouts rise alongside HTTP p99.
- [ ] Trace/correlation IDs link DB intents, HTTP attempts, provider operations, and outbox events.
- [ ] API keys/tokens/raw order IDs never enter high-cardinality labels.
- [ ] Runbooks exist for orphan reservations/charges when killing processes or DB transactions.
- [ ] Reconciliation runs **before** blindly replaying unknown-outcome operations.
- [ ] Data remediation procedures exist if internal and provider states diverge.

## 34. Flowchart for Choosing the Right Design

```mermaid
flowchart TD
    A["Need HTTP call tied to DB state"] --> B{"Currently inside DB transaction?"}
    B -- "Yes" --> C["Move HTTP outside transaction / record intent"]
    B -- "No" --> D{"Does remote call have side effects?"}
    C --> D
    D -- "No, read-only" --> E["HTTP read with timeout + validation"]
    E --> F["Short DB Tx to apply snapshot + check version"]
    D -- "Yes" --> G{"Must dispatch survive process crash?"}
    G -- "Yes" --> H["Tx A: intent + transactional outbox; commit"]
    G -- "No" --> I["Tx A: durable intent; commit"]
    H --> J["Dispatcher: no DB Tx during HTTP"]
    I --> J
    J --> K{"Provider outcome?"}
    K -- "201 confirmed" --> L["Tx B: CAS confirm state"]
    K -- "Definitive reject" --> M["Tx B: reject per contract"]
    K -- "Timeout/unknown" --> N["Persist/retain RECONCILING"]
    N --> O{"Status lookup / idempotent replay supported?"}
    O -- "Yes" --> P["Query/retry same key within budget"]
    O -- "No" --> Q["Manual reconciliation / business pending"]
    P --> K
    L --> R{"Concurrent cancellation/version conflict?"}
    R -- "No" --> S["COMPLETED"]
    R -- "Yes" --> T["Durable compensation / saga"]
    T --> U["Release/void/refund + reconcile"]
```

Across every branch, enforce HTTP security, concurrency limits, deadlines, and observability. A `201` counts as a confirmed business effect **only if the endpoint contract defines it that way and the response passes validation**; `202` usually requires remote status tracking before finalizing. `Tx B` must always verify current operation/version/state rather than overwriting concurrent changes with stale results.

### 34.1. Five-Question Quick Code Review Checklist

1. **While the HTTP client waits for a response, are any JDBC connections, row locks, entity sessions, mutexes, or leases held?**
2. **If the provider committed while the client hit a timeout or local DB commit failed, which key enables reconciliation and recovery?**
3. **If another request cancels/modifies the order between the two transactions, what enforces valid transitions and compensation?**
4. **Can a process crash at any point lose an operation or create duplicate remote effects?**
5. **Can I prove transactions release across HTTP delays using a DB + HTTP stub integration test, rather than relying on annotations or assumptions?**

If you cannot answer these five questions, wrapping HTTP calls in `@Transactional` or switching to `sendAsync` has not made the workflow reliable.

## 35. Conclusion

**The risk of holding database transactions or locks too long while awaiting HTTP** arises from extending an internal, lock-holding, commit/rollback boundary across a network action whose duration, outcome, and side effects are unpredictable. While Spring `@Transactional` keeps local DB changes consistent, it **does not** enlist HTTP responses into the DB transaction and **cannot** make local rollbacks undo external reservations, charges, or shipments.

A reliable integration design typically executes:

```text
Validate command + authorization
       ↓
Short Tx A: claim intent, version + idempotency key
       ↓ COMMIT (release DB locks and connection)
Outbound HTTP (timeout, retry budget, quota, bulkhead)
       ↓
Classify confirmed success / definite reject / outcome unknown
       ↓
Short Tx B: CAS current operation + persist outcome
       ↓ COMMIT
Recovery / reconciliation / compensation if needed
```

For critical operations that must survive restarts, a transactional outbox and durable saga coordinator add reliable dispatching/recovery, though remote effects still depend on **idempotency/status lookups** and business workflows accepting `RECONCILING`. Under concurrency, optimistic versions/CAS and compensation prevent late responses from overwriting newer state. In reactive systems, transaction scopes must likewise end before network publishers await HTTP; never block event loops and never assume reactive automatically prevents database locks.

**Final rule:** **Keep database transactions short; never hold row locks, connections, or distributed leases just to wait on HTTP; never promise atomicity across REST when the protocol does not support it.** Prove it with delayed-network integration tests, real DB lock measurements, HTTP attempt counts, and recovery scenarios—not merely by spotting `@Transactional` or seeing an HTTP 200.
