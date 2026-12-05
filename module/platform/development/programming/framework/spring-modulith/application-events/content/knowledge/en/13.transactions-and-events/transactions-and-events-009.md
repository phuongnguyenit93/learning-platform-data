# Transaction Isolation and Spring Modulith Application Events

## 1. What Is Isolation?

**Isolation** is the database's ability to control how one transaction sees and interacts with changes made by concurrent transactions. It is the **I** in ACID. In applications with concurrent operations, isolation directly governs the correctness of balances, reward points, inventory, orders, and multi-row calculations.

With **Spring Modulith Application Events**, clearly distinguish two concepts:

1. **Transaction isolation:** levels such as `READ_COMMITTED`, `REPEATABLE_READ`, `SERIALIZABLE`, etc., applied within the transaction managed by the database and transaction manager.
2. **Independence of modules/listeners:** the `orders` module can commit an order while `notifications` and `loyalty` process the event in separate transactions.

These are **two different design dimensions**. A listener running in its own transaction does not mean it shares a data snapshot with the publisher, nor does it mean the system has a distributed transaction.

~~~mermaid
flowchart LR
    subgraph T1["T1 — orders"]
        O["Save order"] --> P["publishEvent(OrderPlaced)"]
    end
    T1 -->|"Commit"| E(("AFTER_COMMIT"))
    E --> T2["T2 — loyalty<br/>Award points"]
    E --> T3["T3 — notifications<br/>Persist delivery status"]
    E --> T4["T4 — analytics<br/>Update projection"]
~~~

This diagram illustrates the flow when consumers use `@ApplicationModuleListener` after commit; it makes no promise about execution order among listeners.

### Lesson Objectives

After this lesson in the **Transactions and Events** chapter, you will be able to:

- Identify dirty reads, non-repeatable reads, phantom reads, lost updates, and write skew.
- Distinguish Spring/JDBC transaction isolation levels and their database-specific limits.
- Configure `@Transactional(isolation = ...)` while accounting for propagation and Spring proxies.
- Understand what data a listener can read after commit and why event payloads sometimes need snapshots.
- Combine isolation, optimistic locking, unique constraints, idempotency, and the Event Publication Registry.
- Test transaction contention and monitor failed event publications.

## 2. Scenario: Creating an Order and Awarding Points in Two Transactions

Suppose a customer places order `O-100`. The `orders` module performs:

1. Validate request and compute the finalized total.
2. Save the order to the database inside transaction **T1**.
3. Publish `OrderPlaced(eventId=E-100, orderId=O-100)` inside T1.
4. T1 commits.
5. The `loyalty` listener triggers after commit and awards points inside transaction **T2**.

While the listener is waiting to execute, another request may update the shipping address or a mutable status and commit in transaction **T3**. If T2 reads the order afterward, it may see the state already modified by T3.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant O as orders / T1
    participant DB as Database
    participant E as Application Events
    participant U as Another request / T3
    participant L as loyalty / T2

    C->>O: placeOrder()
    O->>DB: INSERT order O-100
    O->>E: publish OrderPlaced(E-100)
    O->>DB: COMMIT T1
    E-->>L: Triggered after commit
    U->>DB: UPDATE O-100; COMMIT T3
    L->>DB: SELECT O-100
    DB-->>L: May see state from T3
    L->>DB: Award points; COMMIT T2
~~~

Crucial insight: **`AFTER_COMMIT` only states that the event listener triggers after the publisher's commit; it does not mean T2 reads T1's snapshot from when the event was emitted**.

If `loyalty` needs the exact order total at placement time, pass the finalized amount in the event. If `loyalty` needs the order's current state, querying a public API may fit better. The isolation level does not automatically decide this business requirement.

## 3. Concurrency Anomalies Across Concurrent Transactions

### 3.1. Dirty Read — Reading Uncommitted Data

~~~text
T1: BEGIN; UPDATE orders SET status='PAID' WHERE id='O-100';
T2: SELECT status FROM orders WHERE id='O-100'; -- reads PAID while T1 is uncommitted
T1: ROLLBACK;
~~~

T2 relied on a state that was never committed. That is a dirty read. `READ_COMMITTED` normally prevents this phenomenon; some engines (such as PostgreSQL) disallow dirty reads even when `READ_UNCOMMITTED` is requested.

### 3.2. Non-Repeatable Read — Same Row, Two Different Reads

~~~text
T1: BEGIN; SELECT status FROM orders WHERE id='O-100'; -- CREATED
T2: BEGIN; UPDATE orders SET status='CANCELLED' ...; COMMIT;
T1: SELECT status FROM orders WHERE id='O-100';        -- may be CANCELLED
T1: COMMIT;
~~~

Under `READ_COMMITTED`, the second query can observe new commits from other transactions. `REPEATABLE_READ` is designed to keep reads within a transaction more stable, though specifics depend on the database.

**JPA note:** within the same persistence context, an already loaded entity may be returned from the first-level cache. `EntityManager.find` returning the same instance does not prove the database is running in `REPEATABLE_READ`; when testing DB isolation, control caching and inspect actual SQL executed.

### 3.3. Phantom Read — Query Result Set Changes

~~~text
T1: SELECT COUNT(*) FROM orders WHERE status='NEW'; -- 10
T2: INSERT INTO orders(status) VALUES('NEW'); COMMIT;
T1: SELECT COUNT(*) FROM orders WHERE status='NEW'; -- may be 11
~~~

T1 sees a "phantom row" because T2 inserted a row matching the predicate. Under traditional SQL definitions, `REPEATABLE_READ` does not necessarily forbid all phantoms; however, PostgreSQL `REPEATABLE READ` uses transaction-level snapshots and prevents this phantom form. Evaluate the **specific database engine in use**, rather than guessing from the isolation level name alone.

### 3.4. Lost Update

Two listeners or requests both read an initial balance of 100 points, then add 20 and 30 respectively:

~~~text
T1: reads points=100; prepares to write 120
T2: reads points=100; prepares to write 130
T1: writes 120; COMMIT
T2: writes 130; COMMIT
Expected = 150; actual may be = 130
~~~

Some databases/isolation levels automatically detect the conflict and abort one transaction. In your application, protect explicitly with **atomic updates**, `@Version`, row locking, or a unique-constrained ledger.

Example of an atomic additive update:

~~~sql
UPDATE loyalty_accounts
SET points = points + :earnedPoints
WHERE customer_id = :customerId;
~~~

This statement avoids the read-modify-write stale-value cycle for simple additions; you still must guard against the same **event** being delivered twice.

### 3.5. Write Skew — Breaking Multi-Row Invariants

Two transactions both check that at least one staff member is on call. Each sees two staff on call and lets one go off-duty; after both commit, nobody is on call.

Write skew can occur in certain **snapshot isolation** implementations even without dirty reads. For cross-row invariants, use appropriate constraints/locks or `SERIALIZABLE` isolation, paired with retry logic when the database aborts a transaction for serialization conflict.

## 4. Isolation Levels in Spring/JDBC

Spring defines `org.springframework.transaction.annotation.Isolation`. The table below shows **general guidance**; exact outcomes depend on DB, driver, MVCC/locking, and transaction manager.

| Level | Common meaning | Design considerations |
| --- | --- | --- |
| `READ_UNCOMMITTED` | Permits lowest standard isolation; dirty reads possible. | Unsuitable by default for money/points; DB may enforce stricter rules. |
| `READ_COMMITTED` | Never reads uncommitted data from other transactions. | Separate queries can see newer commits. |
| `REPEATABLE_READ` | More stable reads within a transaction. | Phantoms, write skew, locks, and snapshots vary across DBs. |
| `SERIALIZABLE` | Outcome equivalent to a serial transaction order under the DB's model. | Can raise contention/aborts; requires retrying the **entire transaction** on serialization failure. |
| `DEFAULT` | Uses the datasource/database default level. | Does not uniformly mean `READ_COMMITTED` on every DB. |

Do not blindly pick the highest level. Stronger isolation can increase contention, deadlocks, or serialization failures under load. Know **which business invariant must be protected**, then pick the right transaction, constraints, locks, and isolation level.

### Is `READ_COMMITTED` Enough for Orders?

Many order-creation workflows run well on `READ_COMMITTED` combined with transactions, unique constraints, and proper update rules. Yet if "accepting an order" also enforces stock or budget limits under high contention, a plain `SELECT` followed by `UPDATE` may fall short. You need conditional atomic updates, versioning/locking, or stronger isolation depending on your DB.

**Isolation does not guarantee once-only event delivery.** Even under `SERIALIZABLE`, replaying the same event across two sequential transactions can award points twice if idempotency is missing.

## 5. Configuring `@Transactional(isolation = ...)`

A business method can specify isolation:

~~~java
package com.acme.shop.payments.internal;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;

@Service
public class LimitReservationService {

    private final CreditLimitRepository limits;

    public LimitReservationService(CreditLimitRepository limits) {
        this.limits = limits;
    }

    @Transactional(isolation = Isolation.SERIALIZABLE)
    public void reserve(String accountId, long amount) {
        var account = limits.findByAccountId(accountId).orElseThrow();
        account.reserve(amount);
        limits.save(account);
    }
}
~~~

`CreditLimitRepository` and the account model are illustrative components defined by the project. When selecting `SERIALIZABLE`, the system needs rollback handling for serialization conflicts; never assume every request succeeds on the first try.

**Pitfalls to avoid:**

- Requested isolation normally applies only when **starting a new transaction**. With `REQUIRED` propagation, a method joining an existing transaction generally uses that transaction's isolation rather than silently switching levels.
- A transaction manager can be configured to reject mismatched isolation declarations on an existing transaction; do not assume this validation is turned on.
- Under standard Spring AOP proxies, `@Transactional` takes effect only when calls pass through the proxy. Self-invocation can skip the interceptor.
- Not every driver/database supports the exact same isolation levels; verify on the real DB.
- Changing the publisher transaction's isolation does not give the listener transaction the same isolation.

~~~java
@Service
class BadTransactionalCall {

    void outer() {
        inner(); // Internal call: may bypass the transaction proxy.
    }

    @Transactional(isolation = Isolation.SERIALIZABLE)
    public void inner() {
        // Do not assume this isolation took effect.
    }
}
~~~

## 6. Publisher and Transaction T1

In the `orders` module, events should be emitted from a use case with an explicit transaction.

~~~java
package com.acme.shop.orders.events;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        UUID customerId,
        BigDecimal payableTotal,
        String currencyCode,
        Instant occurredAt
) {}
~~~

~~~java
package com.acme.shop.orders.internal;

import com.acme.shop.orders.events.OrderPlaced;
import java.time.Clock;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    public OrderService(
            OrderRepository orders,
            ApplicationEventPublisher events,
            Clock clock
    ) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public UUID placeOrder(PlaceOrderCommand command) {
        var saved = orders.save(Order.create(command));

        events.publishEvent(new OrderPlaced(
                UUID.randomUUID(),
                saved.getId(),
                saved.getCustomerId(),
                saved.getPayableTotal(),
                saved.getCurrencyCode(),
                clock.instant()
        ));
        return saved.getId();
    }
}
~~~

`OrderRepository`, `Order`, and `PlaceOrderCommand` are illustrative types to define in your project; the code assumes `save` returns the order with its finalized ID and values. Configure an appropriate `Clock` bean.

**T1 is responsible for creating the order**, not sending emails or awarding points. Calling `publishEvent` inside T1 publishes an application event and **does not automatically force every listener to wait for commit**:

- A regular `@EventListener` runs synchronously at publish time by default, so it may run **before T1 commits**.
- `@TransactionalEventListener(AFTER_COMMIT)` triggers after commit.
- Spring Modulith's `@ApplicationModuleListener` uses post-commit, asynchronous, separate-transaction processing.

If T1 rolls back, `AFTER_COMMIT` listeners do not process T1's event, though the `OrderPlaced` object may have been instantiated in memory before rollback. Thus **an object being created** does not equal **a business fact having committed**.

## 7. Consumer and Transaction T2 of `@ApplicationModuleListener`

~~~java
package com.acme.shop.loyalty.internal;

import com.acme.shop.orders.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class AwardPointsOnOrderPlaced {

    private final LoyaltyAwardService awards;

    AwardPointsOnOrderPlaced(LoyaltyAwardService awards) {
        this.awards = awards;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        awards.creditOnce(
                event.eventId(),
                event.orderId(),
                event.customerId(),
                event.payableTotal(),
                event.currencyCode()
        );
    }
}
~~~

`creditOnce` is an internal API **that the project must implement** with idempotency and appropriate transactions, not a built-in Spring method.

With `@ApplicationModuleListener`, the post-commit listener executes in its **own transaction T2**, separate from the publisher's T1. Consequences:

1. Since T1 already committed, T2 cannot roll back the order retroactively.
2. If T2 fails, `notifications` or `analytics` can still complete independently.
3. T2 gets its isolation from its own transaction manager/database, without carrying T1's snapshot.
4. If T2 runs multiple queries, concurrent read/write anomalies inside T2 still need handling.
5. Delay can occur between T1 committing and T2 starting; other transactions may have already updated data.

**A separate transaction does not equal total business isolation.** If `loyalty` shares tables with other use cases, locks, constraints, and versioning remain essential.

## 8. `@TransactionalEventListener` and Post-Commit Write Risks

Spring Framework provides transactional event listeners:

~~~java
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
void on(OrderPlaced event) {
    // Handler invoked after the publishing transaction commits.
}
~~~

However, **a post-commit callback does not automatically open a new database write transaction**. During transaction synchronization, resources from the committed transaction may remain bound to the thread. Writing data from the callback without properly opening a new transaction can yield unexpected behavior or fail to commit as intended.

A common solution is invoking a separate service bean configured with `REQUIRES_NEW`:

~~~java
package com.acme.shop.audit.internal;

import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Service
public class AuditWriteService {

    private final AuditRepository repository;

    public AuditWriteService(AuditRepository repository) {
        this.repository = repository;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void record(UUID eventId, UUID orderId) {
        repository.insertIfAbsent(eventId, orderId);
    }
}
~~~

`AuditRepository.insertIfAbsent` is an illustrative component. Calling via a separate bean routes through the Spring proxy, opening an independent transaction.

When **separate isolation is genuinely needed**, declare it on the service opening the new transaction:

~~~java
@Transactional(
        propagation = Propagation.REQUIRES_NEW,
        isolation = Isolation.READ_COMMITTED
)
public void record(UUID eventId, UUID orderId) {
    // A new transaction with the requested isolation level.
}
~~~

Do not arbitrarily stack transaction annotations onto `@ApplicationModuleListener`: that annotation already provides its own transaction semantics. If a step needs custom isolation, establish explicit transaction/proxy boundaries and verify with integration tests.

| Listener | Relationship to T1 | Transaction for DB writes |
| --- | --- | --- |
| Synchronous `@EventListener` | May run right inside T1. | Depends on currently active transaction. |
| `@TransactionalEventListener(AFTER_COMMIT)` | Triggered after T1 commits. | Does not open a new T2 by default. |
| `@ApplicationModuleListener` | After T1 commits, asynchronous. | Has its own transaction for the listener. |

By default, `@TransactionalEventListener` does not trigger when the publisher **has no active transaction**; `fallbackExecution = true` changes this behavior when deliberately opted in.

## 9. `READ_COMMITTED` Does Not Create a Snapshot of Event-Publish Time

A frequent design mistake: a listener receives `OrderPlaced(orderId)`, queries the orders table, and assumes that reflects the exact state **at event creation time**.

~~~text
10:00:00  T1 creates Order O-1, total=500000; COMMIT
10:00:01  OrderPlaced(E-1) awaits listener
10:00:02  T3 modifies a field of Order O-1; COMMIT
10:00:03  T2 starts SELECT O-1 under READ_COMMITTED
~~~

T2 can observe the row modified by T3. **`READ_COMMITTED` is not a "time-travel to emit-time state" feature.** Nor does `REPEATABLE_READ` achieve that if T2 starts after T3: it may hold a *steadier* snapshot, yet that snapshot is still newer than the event.

### Two Data Strategies

**Snapshot in the event:**

~~~java
public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        BigDecimal payableTotal,
        String currencyCode,
        Instant occurredAt
) {}
~~~

Suitable when `loyalty` must compute from **the finalized amount at order placement**, or `analytics` needs a historical fact. Immutable records reduce coupling to mutable state in the publishing module.

**Reference and query:**

~~~java
public record OrderPlaced(UUID eventId, UUID orderId) {}
~~~

Suitable when consumers need the **latest state**, using a public query API and appropriate error/latency handling. Never reach directly into another module's internal package repository just to perform a lookup.

**Key design question:** does the consumer need historical facts or the latest state? Isolation levels alone cannot answer this business question.

## 10. Preventing Lost Updates with `@Version` and Atomic Updates

One way to protect concurrent updates in JPA is optimistic locking.

~~~java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Version;

@Entity
public class LoyaltyAccount {

    @Id
    private String customerId;

    @Version
    private long version;

    private long points;

    protected LoyaltyAccount() {}

    public void addPoints(long amount) {
        if (amount < 0) {
            throw new IllegalArgumentException("amount < 0");
        }
        points += amount;
    }
}
~~~

When two transactions read the same version and both attempt to update, optimistic locking causes one transaction to fail rather than silently overwriting. The application must decide between **bounded retries** or returning an error. Never retry indefinitely inside a transaction already marked rollback-only.

Other safeguards include:

- **Atomic SQL updates:** avoid read-modify-write stale cycles for straightforward increments.
- **Pessimistic locking:** locks rows/resources under protection, trading off throughput and deadlock risk.
- **Unique constraints:** enforce rules such as "each `eventId` creates at most one points award."
- **Serializable transactions:** helpful for multi-row invariants, requiring full-transaction retries on aborts.

No isolation level replaces business invariants and constraints on its own.

## 11. Isolation Does Not Solve Duplicate Event Delivery: Idempotency

Suppose:

1. T1 creates an order and commits `OrderPlaced(eventId=E-1)`.
2. T2 (`loyalty`) awards 20 points and commits.
3. The application stops before the publication is marked completed.
4. On recovery, the listener receives `E-1` again in T3.

Even if both T2 and T3 run at `SERIALIZABLE`, **T3 can still award another 20 points**: the two transactions run sequentially yet execute a repeated business operation.

You need a stable idempotency key, such as `(consumerName, eventId)` or a ledger with a unique `event_id`:

~~~sql
CREATE TABLE loyalty_awards (
    event_id VARCHAR(36) PRIMARY KEY,
    order_id VARCHAR(36) NOT NULL,
    customer_id VARCHAR(36) NOT NULL,
    awarded_points BIGINT NOT NULL,
    created_at TIMESTAMP NOT NULL
);
~~~

Inside the same transaction, the consumer records the award and adjusts the balance atomically:

~~~java
@Transactional
public void creditOnce(OrderPlaced event) {
    // Illustrative API: insertUnique executes atomically;
    // returns false if eventId already exists in the ledger.
    boolean firstDelivery = awards.insertUnique(
            event.eventId(), event.orderId(), event.customerId()
    );
    if (!firstDelivery) {
        return;
    }
    balances.addPointsAtomically(
            event.customerId(), calculatePoints(event)
    );
}
~~~

`awards.insertUnique`, `balances.addPointsAtomically`, and `calculatePoints` are illustrative APIs to implement and test in a real project. Some databases mark the current transaction aborted when a unique constraint fails; never carelessly catch duplicate-key exceptions and keep writing in a broken transaction. Use DB-supported insert-if-absent SQL or an appropriate transaction boundary.

**Distinguish roles:** isolation limits contention between concurrent transactions; idempotency protects side effects when **the same event is processed multiple times**.

## 12. The Event Publication Registry and Reliability Boundaries

Spring Modulith provides the **Event Publication Registry** to track event delivery to transactional event listeners. When configured with a suitable persistence integration, incomplete publications can be recorded, observed, and recovered via the system's recovery/republication mechanisms.

~~~text
OrderPlaced(E-1) — orders transaction COMMITTED
├── notifications listener: COMPLETED
├── loyalty listener      : INCOMPLETE
└── analytics listener    : COMPLETED
~~~

This is a **logical per-consumer model**, not a fixed table schema. One failing listener does not roll back the committed order or other completed listeners.

| Concern | Relevant mechanism |
| --- | --- |
| Avoid reading uncommitted DB data | Database transaction isolation. |
| Trigger consumers only after commit | `@TransactionalEventListener` or `@ApplicationModuleListener`. |
| Know which listener has not finished | Registry + appropriate storage. |
| Replay pending publications | Configured recovery/republication. |
| Prevent awarding points twice | Idempotency + constraints inside consumer. |
| Prevent duplicate emails | Delivery workflow and external system idempotency. |
| Prevent importing another module's internals | Named interfaces / module verification. |

**The registry is not an isolation level and does not deliver exactly-once side effects.** Durable event persistence and atomicity between business data and publications also depend on storage and transaction manager choices. Never assume merely adding `@ApplicationModuleListener` gives every application persistent recovery or automatic retries with backoff.

## 13. Fan-Out: Each Listener Has Its Own Transaction and Isolation Needs

A single `OrderPlaced` event can be received independently by `notifications`, `loyalty`, and `analytics`.

| Module | Task | Typically critical protections |
| --- | --- | --- |
| Orders | Create orders, enforce invariants. | Transactions, unique constraints, locking/versioning under contention. |
| Loyalty | Award points without duplicates or lost updates. | Unique `eventId`, atomic updates / optimistic locking. |
| Analytics | Update projections that may lag. | Idempotent upserts, versioning for out-of-order events. |
| Notifications | Send confirmations after commit. | Delivery logs, timeouts, idempotency keys, and recovery. |

Do not default every listener to `SERIALIZABLE` "just to be safe." Stronger isolation raises cost without replacing idempotency, error handling, or downstream guarantees.

If business logic demands "payment succeeds **before** shipping," you cannot simply have two handlers listen to `OrderPlaced` and trust callback ordering. Emit a follow-up `PaymentCaptured` event or build an explicit state-coordinating workflow. **Eventual consistency** does not automatically resolve business ordering dependencies.

## 14. Even Reading from a Replica After Commit Can Miss Fresh Data

A listener triggered after T1 commits reads from an unsynchronized **read replica**:

~~~text
Primary: T1 COMMIT Order O-100
Replica: has not yet received row O-100
AFTER_COMMIT listener: SELECT on replica -> Order O-100 not found yet
~~~

This is **replication lag**, not merely `READ_COMMITTED` vs. `REPEATABLE_READ`. Choose an appropriate strategy:

1. Read from a source offering read-after-write consistency when newly committed data is needed immediately.
2. Carry snapshots in events when consumers need historical facts.
3. Use bounded retries and monitor replica lag if state may arrive slightly late.
4. Never assume a local transaction annotation creates atomicity across separate datasources.

Across distinct databases or external systems (email, HTTP, brokers), a single `@Transactional` never turns separate resources into a distributed transaction.

## 15. Testing Isolation Requires Real Concurrent Transactions

### 15.1. Testing Publisher Commit and Rollback

- T1 saves an order then publishes; when T1 commits, post-commit listeners trigger.
- Force T1 to roll back after publishing; assert no side effects from post-commit listeners.
- Test synchronous `@EventListener` separately to demonstrate it can run before commit.

Be careful with test-level `@Transactional`: many test frameworks roll back at the end of the test. When listeners wait for after-commit and the test transaction never commits, "listener didn't run" may simply mean the test didn't commit. Use truly committed transactions or `TestTransaction` when appropriate.

### 15.2. Testing Non-Repeatable Reads with Two Transactions

~~~text
T1: BEGIN READ_COMMITTED; SELECT order.status;
[synchronize to pause T1]
T2: BEGIN; UPDATE order.status; COMMIT;
[resume T1]
T1: SELECT order.status; COMMIT;
~~~

Check the result on your specific database; repeat with `REPEATABLE_READ`. Use `CountDownLatch` or barriers to control ordering rather than **relying on fixed `Thread.sleep` calls**. When using JPA, watch out for the first-level cache; issue SQL queries or clear the persistence context appropriately to observe the real database.

### 15.3. Testing Optimistic Locks and Duplicate Delivery

- Two concurrent transactions updating the same `LoyaltyAccount`: verify `@Version` detects the conflict or atomic SQL computes the exact sum.
- Two deliveries of the same `eventId`: verify the ledger holds one row and points are awarded once.
- Test transaction retries on serialization failures / optimistic conflicts; never reuse a transaction already marked rolled-back.
- Simulate a listener failure and recover the publication with real registry storage when the system requires that guarantee.

### 15.4. Testing Snapshots vs. Latest State

After T1 commits, have another transaction update the order before the listener runs; verify the listener computes points from the **event snapshot** if that is the contract, rather than accidentally reading newer state. If the use case needs current data, test the public query API path and scenarios where data is not yet available.

Unit tests mocking `ApplicationEventPublisher` are insufficient to validate isolation, after-commit execution, or crash recovery. Write integration tests against a database engine matching production.

## 16. Observing Isolation and Listener Errors in Operations

A production system needs to know **whether a listener failed due to data contention or delivery issues**, not merely that the publisher emitted an event:

| Signal | Purpose |
| --- | --- |
| `eventId`, `orderId`, `listenerName` | Trace the same event across deliveries. |
| `occurredAt`, `processedAt` | Measure latency from event creation to consumer processing. |
| `deadlocks`, `serializationFailures` | Track DB transaction conflicts. |
| `optimisticLockFailures` | Detect concurrent updates to the same aggregate. |
| `duplicateDeliverySkips` | Verify idempotency logic in action. |
| `replicaLag` if applicable | Detect read-after-write inconsistencies. |
| `incompletePublications` | Identify which consumers are still pending. |
| `attempt`, `errorType` | Distinguish transient errors from faults needing intervention. |

Example **application-designed** log lines (not default Spring Modulith output):

~~~text
event=OrderPlaced eventId=E-100 listener=loyalty attempt=1 status=FAILED reason=OPTIMISTIC_LOCK
event=OrderPlaced eventId=E-100 listener=loyalty attempt=2 status=COMPLETED
event=OrderPlaced eventId=E-100 listener=notifications attempt=1 status=COMPLETED
~~~

Never log raw payloads containing sensitive data for debugging. Metrics on deadlocks, retries, transaction duration, listener latency, and incomplete publications tell you far more than a single `"event published"` line.

## 17. Common Misconceptions

1. **"`AFTER_COMMIT` always reads the exact state at publish time."** False. Listeners run in a different transaction, may execute later, and can observe newer commits; use snapshots for historical facts.
2. **"`SERIALIZABLE` prevents duplicate event processing."** False. Two sequential transactions can still process the same event twice without idempotency.
3. **"`REQUIRES_NEW` makes modules commit together."** False. It opens a new transaction, not a distributed transaction.
4. **"Adding `@Transactional(isolation=...)` on a child method always takes effect."** False when joining an existing transaction or when self-invocation bypasses the proxy.
5. **"`REPEATABLE_READ` behaves identically on every database."** False; MVCC, locking, phantoms, and write skew depend on the DB engine.
6. **"Publishing inside a transaction means all listeners run only after commit."** False; default `@EventListener` can run immediately upon publish.
7. **"Having the Event Publication Registry means exactly-once."** False; the registry tracks publications while consumers need their own idempotency.
8. **"Reading a replica after commit guarantees seeing the new data."** False; replication lag can still exist.
9. **"Module boundaries equal transaction isolation."** False; module boundaries govern source-code dependencies, whereas transaction isolation governs concurrent data access.

## 18. Design Choice Matrix

| Requirement | Preferred measure | Misconception to avoid |
| --- | --- | --- |
| React only when order committed | Post-commit listener | Assuming `publishEvent` equals commit |
| Use price finalized at order placement | Immutable snapshot in event | Assuming DB isolation preserves T1's snapshot for T2 |
| Prevent lost point updates | Atomic update / optimistic lock | Assuming `READ_COMMITTED` blocks all lost updates |
| Never award points twice | Unique constraint on `eventId` | Using `SERIALIZABLE` instead of idempotency |
| Contested multi-row invariants | Constraints/locks or `SERIALIZABLE` + retry | Assuming every TX succeeds under strict isolation |
| Write DB after `AFTER_COMMIT` | Appropriate new transaction | Assuming callbacks always hold a writable TX |
| Recover failed listeners | Registry/storage/recovery + monitoring | Assuming listener annotations retry infinitely |
| Restrict module coupling | Event contracts / named interfaces / verify | Assuming DB isolation protects Java packages |
| Read freshly committed data via replica | Appropriate read source or retry/snapshot | Assuming replicas are instantaneously consistent |

## 19. Hands-On Exercise: `OrderPlaced` and Reward Points Contention

**Context:** Customer `C-100` has 100 points. Order `O-100` totaling 500,000 VND is created and eligible for 20 bonus points. The `loyalty` module must ensure the customer ends up with **120 points**, even when the same `OrderPlaced` event is delivered multiple times.

Steps:

1. Create record `OrderPlaced(eventId, orderId, customerId, payableTotal, currencyCode, occurredAt)`.
2. In `OrderService.placeOrder` with `@Transactional`, save the order and publish the event.
3. Register an `@ApplicationModuleListener` in `loyalty` to receive the event and update points.
4. Create a `loyalty_awards` ledger with unique `event_id`, write the ledger entry, and update the balance atomically inside the transaction.
5. Redeliver the same `eventId`: final points must be **120**, not 140.
6. Open two concurrent transactions updating points; verify atomic updates or `@Version` prevent lost updates.
7. Force the publisher to roll back after publishing: the post-commit listener must not award points.
8. Have T3 update the order after T1 commits yet before T2 reads, then compare using an event snapshot vs. querying the live DB.
9. If using a read replica, simulate replication lag and decide whether the consumer needs read-after-write or retries.
10. With Registry persistence/recovery enabled, simulate a listener error, replay the publication, and verify no duplicate points are awarded.

**Self-check questions:** Why doesn't T2 share T1's snapshot? What distinct problems do isolation and idempotency solve? When is `REPEATABLE_READ` insufficient for an invariant? Why can `SERIALIZABLE` abort transactions for the application to retry? Why don't after-commit and read replicas automatically guarantee read-after-write?

**Remember:** Isolation governs **concurrent transactions accessing data**—it does not combine listeners into a shared transaction or guarantee consumers read the historical state from when the event was published. In Spring Modulith, post-commit handling separates the publisher's transaction from listener transactions. To build a correct and reliable system, combine suitable isolation, event snapshots when needed, optimistic locking/atomic updates/constraints, idempotency, the Event Publication Registry with recovery where required, plus real concurrency testing and observability.
