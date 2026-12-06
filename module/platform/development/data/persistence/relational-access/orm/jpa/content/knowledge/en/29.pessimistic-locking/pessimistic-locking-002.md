# Acquiring Locks via find, lock, and Queries with Lock Modes in JPA

In Java Persistence API (JPA) applications, multiple transactions may access the same record concurrently: two customers booking the last remaining seat, two staff members approving the same expense voucher, multiple workers claiming a job, or multiple requests decrementing inventory. When **reading, checking, and updating** are not coordinated, both transactions may make decisions based on stale state, leading to overbooking, duplicate execution, or lost updates.

**Pessimistic locking** allows JPA to request that the database hold a lock on selected entities within a transaction. This lesson focuses on three ways to acquire locks:

~~~java
// 1. Acquire a lock immediately when finding an entity by primary key.
SeatInventory s1 = em.find(
    SeatInventory.class, id,
    LockModeType.PESSIMISTIC_WRITE
);

// 2. Request a lock on an already-managed entity.
em.lock(s1, LockModeType.PESSIMISTIC_WRITE);

// 3. Acquire a lock via a JPQL entity query.
SeatInventory s2 = em.createQuery(
        "SELECT s FROM SeatInventory s " +
        "WHERE s.id = :id AND s.tenantId = :tenantId",
        SeatInventory.class
    )
    .setParameter("id", id)
    .setParameter("tenantId", tenantId)
    .setLockMode(LockModeType.PESSIMISTIC_WRITE)
    .getSingleResult();
~~~

All three approaches use `LockModeType`, but they are not completely equivalent in terms of **when state is read**, **search scope**, **managed entity requirements**, **how lock hints are passed**, and **contention risk**. All three must execute inside an appropriate transaction; the database determines locking details based on isolation level, driver, dialect, and JPA provider.

The goal of this lesson is to use locks **in the right place, at the right time, and with the right scope**, rather than adding `PESSIMISTIC_WRITE` to every SELECT query. Topics include the three pessimistic lock modes, complete examples, API comparisons, lock timeout/scope, SQL `FOR UPDATE`, transaction boundaries, Spring Data `@Lock`, deadlocks, retries, two-transaction testing, and anti-patterns.

## 1. Problem: Two requests see the same available spot

Suppose the system has:

~~~text
seat_inventory
id  event_id  available  version
21  9001      1          5
~~~

Two transactions process concurrently:

~~~text
Transaction A                     Transaction B
--------------------------------  --------------------------------
Read available = 1
                                  Read available = 1
Check availability: true          Check availability: true
Create Reservation A              Create Reservation B
Set available = 0                 Set available = 0
COMMIT                            COMMIT
~~~

If the code lacks proper concurrency control, **two reservations can be created for one spot**, even though the final `available` value is 0. This is not just a single-field bug; it is a violation of **the invariant between inventory and accepted bookings**.

One approach using a pessimistic lock:

~~~text
Transaction A                     Transaction B
--------------------------------  --------------------------------
BEGIN                             BEGIN
find(id, PESSIMISTIC_WRITE)
-> acquire row lock
                                  find(id, PESSIMISTIC_WRITE)
                                  -> wait for A to release lock
Check available = 1
Create Reservation A
available = 0
COMMIT -> release lock
                                  Once resumed:
                                  check new available
                                  0 -> reject Reservation B
                                  ROLLBACK/COMMIT per workflow
~~~

On many relational databases, a locking read corresponds to `SELECT ... FOR UPDATE` or another mechanism. JPA describes **semantics**; it does not force the provider to emit one specific SQL statement.

**Key point:** check state after appropriate locking is in place, then perform all related changes within the same transaction.

### 1.1. Why Java synchronized alone is not enough

~~~java
synchronized (this) {
    inventory.reserveOne();
}
~~~

`synchronized` only coordinates threads sharing **the same monitor within one JVM**. In multi-instance/multi-pod systems or when batch jobs/other database clients exist, a Java monitor cannot protect shared database rows. Database-enforced pessimistic locks can coordinate transactions across multiple connections.

### 1.2. Locks do not replace business validation

Even with a lock, the service must still check `available > 0`, access permissions, Event status, and booking conditions. A lock protects the contention boundary; it does not inherently know what is valid in the business domain.

## 2. What is pessimistic locking?

A pessimistic lock asks the database to restrict incompatible concurrent operations on the locked data until the transaction releases the lock according to database rules.

On a DB supporting the corresponding SQL:

~~~sql
BEGIN;

SELECT id, available, version
FROM seat_inventory
WHERE id = 21
FOR UPDATE;

UPDATE seat_inventory
SET available = 0
WHERE id = 21;

COMMIT;
~~~

The above is **illustrative SQL**. A provider may use locking hints, different SQL, or multiple queries depending on the DB.

### 2.1. Lock hold duration

Typically, the DB holds transaction-scoped row locks until `COMMIT` or `ROLLBACK`. Whether the EntityManager remains open or closed does not replace how the DB transaction holds/releases locks; do not keep a transaction open for long periods just to serialize JSON or wait for an HTTP response from another service.

### 2.2. Locking does not guarantee all SELECTs are blocked

On databases with MVCC, a reader running an unlocked SELECT may read a committed snapshot while another transaction holds `PESSIMISTIC_WRITE`. Thus, you should not say "once a row is locked, no other request can read it." Protection should focus on **write paths and locking reads that follow the same concurrency policy**.

### 2.3. Locking one entity does not lock the entire system

Locking `SeatInventory#21` does not automatically lock every `Reservation`, `Payment`, `Event`, or rows that may be inserted later. You must choose the resource that represents the invariant and enforce the locking convention across all related writers, adding constraints and transaction isolation where needed.

## 3. Three pessimistic lock modes in JPA

| Lock mode | Purpose | Increments version solely by acquiring the lock? |
|---|---|---|
| `PESSIMISTIC_READ` | Protects reads under pessimistic semantics | No |
| `PESSIMISTIC_WRITE` | Requests a lock suitable for contended updates/writes | Does not force increment by itself |
| `PESSIMISTIC_FORCE_INCREMENT` | Pessimistic lock while forcing an entity version increment | Yes, on a versioned entity |

### 3.1. PESSIMISTIC_READ

~~~java
em.find(
    Configuration.class, configId,
    LockModeType.PESSIMISTIC_READ
);
~~~

Useful when a transaction wants to keep read state stable while making decisions. Some databases have shared/read locks that allow multiple concurrent readers, but **JPA does not guarantee `PESSIMISTIC_READ` is always implemented as a physical shared lock**. If the dialect does not support an appropriate read lock, the provider may use a stronger lock.

### 3.2. PESSIMISTIC_WRITE

~~~java
em.find(
    SeatInventory.class, id,
    LockModeType.PESSIMISTIC_WRITE
);
~~~

Typically suited for resources where you decrement quantities, transition states, or prevent other writers from competing on the same row. The SQL may correspond to `SELECT ... FOR UPDATE`. The lock may cause another transaction to **wait**, **time out**, or **be rolled back due to deadlock**.

### 3.3. PESSIMISTIC_FORCE_INCREMENT

~~~java
em.lock(
    order,
    LockModeType.PESSIMISTIC_FORCE_INCREMENT
);
~~~

Combines pessimistic locking with a requirement to **increment the version** on a versioned entity even when no scalar fields on the root are dirty. For example, when modifying an `OrderLine` and wanting `PurchaseOrder.version` to represent the aggregate's revision.

`PESSIMISTIC_FORCE_INCREMENT` differs from `OPTIMISTIC_FORCE_INCREMENT`: the former uses pessimistic DB locking, while the latter performs an optimistic version check + increment.

### 3.4. Do not equate WRITE with FORCE_INCREMENT

`PESSIMISTIC_WRITE` does not automatically increment `@Version` just because a lock was acquired. If the entity is modified via dirty checking, the provider may increment the version due to the **entity update**, but that is different semantics from forcing an increment.

### 3.5. Choosing a mode by purpose

- Read-only and need stable state: consider `PESSIMISTIC_READ`.
- Read to update a contended row: usually choose `PESSIMISTIC_WRITE`.
- Need a pessimistic lock and must bump the root's version even if the root is not dirty: `PESSIMISTIC_FORCE_INCREMENT`.
- Only displaying data to the UI: usually **no explicit pessimistic lock is needed**.

## 4. Example entity: SeatInventory

~~~java
package com.example.booking.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "seat_inventory")
public class SeatInventory {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(name = "event_id", nullable = false)
    private Long eventId;

    @Column(name = "available", nullable = false)
    private int available;

    @Version
    @Column(name = "version", nullable = false)
    private long version;

    protected SeatInventory() {}

    public Long getId() { return id; }

    public Long getTenantId() { return tenantId; }

    public Long getEventId() { return eventId; }

    public int getAvailable() { return available; }

    public long getVersion() { return version; }

    public void reserveOne() {
        if (available <= 0) {
            throw new IllegalStateException(
                "No seats remaining"
            );
        }
        available -= 1;
    }
}
~~~

Illustrative SQL schema:

~~~sql
CREATE TABLE seat_inventory (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    event_id BIGINT NOT NULL,
    available INTEGER NOT NULL,
    version BIGINT NOT NULL,
    CONSTRAINT uk_seat_tenant_event
        UNIQUE (tenant_id, event_id),
    CONSTRAINT ck_available_nonnegative
        CHECK (available >= 0)
);

CREATE INDEX idx_inventory_tenant_event
    ON seat_inventory(tenant_id, event_id);
~~~

Choose the ID strategy, SQL identity syntax, constraints, and indexes according to your production DB. `@Version` remains useful when the entity also has optimistic locking write paths; pessimistic `READ`/`WRITE` do not require the entity to be versioned, whereas `FORCE_INCREMENT` pertains to versioned entities.

## 5. Approach 1 — EntityManager.find with a lock mode

An `EntityManager` overload:

~~~java
SeatInventory inventory = em.find(
    SeatInventory.class,
    inventoryId,
    LockModeType.PESSIMISTIC_WRITE
);
~~~

This is the simplest option when the **primary key** is already known. The provider looks up or retrieves the corresponding managed entity and requests the lock mode for it within the transaction.

### 5.1. Complete resource-local transaction

~~~java
public void reserveById(
        EntityManagerFactory emf,
        long inventoryId) {

    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        SeatInventory inventory = em.find(
            SeatInventory.class,
            inventoryId,
            LockModeType.PESSIMISTIC_WRITE
        );

        if (inventory == null) {
            throw new NoSuchElementException(
                "Inventory not found"
            );
        }

        inventory.reserveOne();

        // Persist Reservation in the same transaction when required by business logic.
        // em.persist(reservation);

        tx.commit();

    } catch (RuntimeException failure) {
        if (tx.isActive()) {
            try {
                tx.rollback();
            } catch (RuntimeException rollbackError) {
                failure.addSuppressed(rollbackError);
            }
        }
        throw failure;
    } finally {
        em.close();
    }
}
~~~

Here `inventory` is a managed entity. If it becomes dirty, JPA flushes changes with the transaction; **there is no need to call `em.merge(inventory)` to save an already-managed entity**.

### 5.2. Transaction must be open before find with lock

Pessimistic locks require an appropriate transaction. Calling `find(..., PESSIMISTIC_WRITE)` outside a transaction can cause JPA to throw `TransactionRequiredException`. The fact that an unlocked `find` sometimes works outside a transaction does not mean the locking overload behaves the same way.

### 5.3. When find returns null

`find` returns `null` if no row/entity exists for that ID. Do not treat a `null` result as a lock timeout; "not found", "unauthorized", "sold out", and "database locked" must be handled separately.

### 5.4. Risk when ID is known but tenant check is needed

A pattern like:

~~~java
SeatInventory inventory = em.find(
    SeatInventory.class,
    userSuppliedId,
    LockModeType.PESSIMISTIC_WRITE
);

if (!inventory.getTenantId().equals(tenantId)) {
    throw new SecurityException("Forbidden");
}
~~~

may have already **acquired a lock on another tenant's row** before rejecting the request. When access control must be enforced as part of selecting the row, a query with `WHERE tenantId = :tenantId` + `setLockMode` is usually more appropriate.

### 5.5. find overload with properties

~~~java
SeatInventory inventory = em.find(
    SeatInventory.class,
    inventoryId,
    LockModeType.PESSIMISTIC_WRITE,
    Map.of(
        "jakarta.persistence.lock.timeout", 2000
    )
);
~~~

The value `2000` requests a 2,000 ms lock acquisition timeout per the standard Jakarta Persistence hint. Exact precision and whether the hint is honored depend on the provider/DB and require integration testing.

### 5.6. Combining with lock scope

~~~java
Map<String, Object> properties = new HashMap<>();

properties.put(
    "jakarta.persistence.lock.timeout", 2000
);

properties.put(
    "jakarta.persistence.lock.scope",
    PessimisticLockScope.EXTENDED
);

SeatInventory inventory = em.find(
    SeatInventory.class,
    inventoryId,
    LockModeType.PESSIMISTIC_WRITE,
    properties
);
~~~

`EXTENDED` does not magically lock the entire object graph; lock scope will be explained separately.

## 6. Approach 2 — EntityManager.lock on a managed entity

If the entity is already loaded:

~~~java
SeatInventory inventory =
    em.find(SeatInventory.class, inventoryId);

em.lock(
    inventory,
    LockModeType.PESSIMISTIC_WRITE
);
~~~

`em.lock` is not a lookup-by-ID operation. It requests a lock on an **existing managed instance**, for instance when a service only needs exclusive access at a certain step.

### 6.1. Managed state is a prerequisite

~~~java
SeatInventory detached =
    loadFromPreviousClosedEntityManager();

em.lock(
    detached,
    LockModeType.PESSIMISTIC_WRITE
);
~~~

is not a way to reattach a detached entity. JPA may throw `IllegalArgumentException` if the object is not managed by the current `em`. For a new transaction, reload a managed entity using `find` or a JPQL entity query.

### 6.2. Acquiring a lock after reading may be too late

~~~text
A: em.find() -> available=1, unlocked
B: update available=0, COMMIT
A: em.lock(entity, PESSIMISTIC_WRITE)
A: decides based on available=1 read earlier
~~~

Requesting a lock in A **does not automatically mean all Java fields have been refreshed**. For a versioned entity, the provider may detect a conflict due to a stale version; however, do not rely on that as a promise to refresh data.

Therefore:

- If you already know you need a write lock, **acquire the lock during find/query**.
- If you loaded before locking, **re-evaluate the business condition against valid fresh state**.
- When you need to refresh a managed entity, consider `EntityManager.refresh(entity, lockMode)`, keeping in mind it discards pending changes.

### 6.3. Refresh and lock are different

~~~java
em.lock(inventory, LockModeType.PESSIMISTIC_WRITE);
~~~

applies a lock mode.

~~~java
em.refresh(
    inventory,
    LockModeType.PESSIMISTIC_WRITE
);
~~~

requests reloading state and applying a lock mode. `refresh` can overwrite unflushed state, so do not use it after modifying an entity without deciding whether to keep or discard pending changes.

### 6.4. lock overload with properties

~~~java
em.lock(
    inventory,
    LockModeType.PESSIMISTIC_WRITE,
    Map.of("jakarta.persistence.lock.timeout", 1500)
);
~~~

With Spring/JTA, the transaction manager must hold a valid transaction; `em.lock` outside a transaction must not be treated as protecting a command.

### 6.5. getLockMode

~~~java
LockModeType mode =
    em.getLockMode(inventory);
~~~

reports the lock mode associated with the managed entity in JPA within the appropriate context. It is **not a tool for observing database row locks** or the number of waiting transactions. For DB diagnostics, use the database's own views/metrics.

## 7. Approach 3 — JPQL Query.setLockMode

When looking up by a **business key** or combining tenant/status filters, use a query:

~~~java
TypedQuery<SeatInventory> query = em.createQuery(
    """
    SELECT s
    FROM SeatInventory s
    WHERE s.tenantId = :tenantId
      AND s.eventId = :eventId
    """,
    SeatInventory.class
);

SeatInventory inventory = query
    .setParameter("tenantId", tenantId)
    .setParameter("eventId", eventId)
    .setLockMode(LockModeType.PESSIMISTIC_WRITE)
    .getSingleResult();
~~~

### 7.1. Benefits of a locking query

- Filters by tenant **before requesting the lock** per query semantics.
- Can filter by status, eventId, owner, or other domain attributes.
- Does not require knowing the physical primary key.
- Query can return one or multiple entities.
- The lock mode lives on a repository method that clearly expresses the operation.

### 7.2. getSingleResult vs getResultList

If there is a unique constraint on `(tenant_id, event_id)`, `getSingleResult()` may be appropriate. If not found, JPA may throw `NoResultException`; if multiple rows match, `NonUniqueResultException`.

When a query selects multiple entities, use `getResultList()` and bound the lock scope. Do not run `SELECT s FROM SeatInventory s` + `PESSIMISTIC_WRITE` across millions of rows just to handle one Event.

### 7.3. Query.setHint

~~~java
SeatInventory inventory = em.createQuery(
        """
        SELECT s FROM SeatInventory s
        WHERE s.id = :id
          AND s.tenantId = :tenantId
        """,
        SeatInventory.class
    )
    .setParameter("id", inventoryId)
    .setParameter("tenantId", tenantId)
    .setLockMode(LockModeType.PESSIMISTIC_WRITE)
    .setHint(
        "jakarta.persistence.lock.timeout",
        2000
    )
    .getSingleResult();
~~~

The hint name above belongs to Jakarta Persistence; in JPA 2.x, use the legacy namespace `javax.persistence.lock.timeout`. Use the name matching your stack, and do not assume the provider supports every hint value.

### 7.4. Do not arbitrarily set locks on scalar/DTO queries

~~~jpql
SELECT COUNT(s)
FROM SeatInventory s
WHERE s.available > 0
~~~

returns a `Long`, not an entity result that JPA locks like an entity SELECT. Likewise, a constructor DTO projection does not represent managed entities to lock.

If you need to lock entities to protect a decision, query the entities with the lock mode separately, then construct DTOs as needed. Do not use `setLockMode` with bulk UPDATE/DELETE queries as if they were a locking SELECT.

### 7.5. Queries with JOINs

~~~java
PurchaseOrder order = em.createQuery(
        """
        SELECT o FROM PurchaseOrder o
        JOIN FETCH o.customer
        WHERE o.id = :id
        """,
        PurchaseOrder.class
    )
    .setParameter("id", orderId)
    .setLockMode(LockModeType.PESSIMISTIC_WRITE)
    .getSingleResult();
~~~

`JOIN FETCH` requests loading the association; it **does not mean** JPA automatically locks every association target with the same strength. Lock scope and SQL generation depend on the provider/dialect.

## 8. Query.setLockMode with Criteria API

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<SeatInventory> cq =
    cb.createQuery(SeatInventory.class);

Root<SeatInventory> root =
    cq.from(SeatInventory.class);

cq.select(root);
cq.where(
    cb.equal(root.get("tenantId"), tenantId),
    cb.equal(root.get("eventId"), eventId)
);

TypedQuery<SeatInventory> query =
    em.createQuery(cq);

query.setLockMode(LockModeType.PESSIMISTIC_WRITE);

SeatInventory inventory =
    query.getSingleResult();
~~~

Criteria is suitable when filters are built dynamically or when using the static metamodel. Lock semantics remain those of a JPA pessimistic entity query, not a new type of lock.

## 9. A complete Spring service: Reserving a seat

~~~java
@Service
public class BookingService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void reserve(
            long authenticatedTenantId,
            long eventId,
            long userId) {

        SeatInventory inventory = em.createQuery(
                """
                SELECT s FROM SeatInventory s
                WHERE s.tenantId = :tenantId
                  AND s.eventId = :eventId
                """,
                SeatInventory.class
            )
            .setParameter(
                "tenantId", authenticatedTenantId
            )
            .setParameter("eventId", eventId)
            .setLockMode(
                LockModeType.PESSIMISTIC_WRITE
            )
            .getSingleResult();

        inventory.reserveOne();

        // Create reservation record in the transaction.
        // Set userId, eventId, tenantId, idempotency key.
        // em.persist(reservation);
    }
}
~~~

### 9.1. Correct ordering

~~~text
@Transactional
    |
    v
Query with PESSIMISTIC_WRITE
    |
    +-- DB grants lock / waits / fails
    |
    v
Check available after being served
    |
    v
Decrement available + insert Reservation
    |
    v
Flush / COMMIT
    |
    v
Release DB lock
~~~

### 9.2. A lock does not create the reservation by itself

`reserveOne()` decrements the counter, but you still need to persist the reservation and enforce related constraints. Creating the reservation in a separate transaction can cause inconsistent data. The invariant must be protected as a whole within the transaction or an appropriate workflow for distributed resources.

### 9.3. A lock does not prevent duplicate requests on its own

A client can retry the same request twice. Pessimistic locking only serializes them; it does not know both are the same command. You need an idempotency key and a unique constraint or equivalent policy.

### 9.4. Authenticated tenantId must be trustworthy

Do not take an arbitrary client-supplied `tenantId` and assume authorization. Security context or service authorization must establish the access scope; a `WHERE tenantId` query predicate is part of access control, not a replacement for full authentication/authorization.

## 10. A transaction is a mandatory prerequisite

Pessimistic locks depend on a transaction so the database has a clear scope for holding the lock.

With `RESOURCE_LOCAL`:

~~~java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    // find/lock/query with PESSIMISTIC_WRITE
    // validate and update

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
} finally {
    em.close();
}
~~~

With Spring/JTA, do not manually call `em.getTransaction()` on a JTA EntityManager; let the framework/container manage it.

### 10.1. @Transactional covers the entire use case

A repository `@Lock` method may acquire a lock in a short transaction, but if the service performs business validation/updates **after the repository transaction ends**, the lock may already have been released.

The service transaction must cover **locking query → validation → changes → commit**.

### 10.2. @Transactional(readOnly=true) is unsuitable for write flows

A service intending to decrement inventory must run in a writable transaction. Depending on the DB/transaction manager/provider, read-only may reject DML or alter flush behavior unexpectedly.

### 10.3. Self-invocation in Spring

With proxy-based `@Transactional`, one method calling another method on the same bean can bypass the transaction interceptor. If a transaction is not actually opened, lock acquisition may fail.

Place the transaction boundary on a service method invoked through the Spring proxy, or use `TransactionTemplate`/an appropriate mechanism.

### 10.4. Do not hold locks during external HTTP service calls

Dangerous:

~~~text
BEGIN
SELECT FOR UPDATE inventory
HTTP request to payment provider taking 10 seconds
UPDATE inventory
COMMIT
~~~

The lock is held while waiting on the network. It is better to use a temporary reservation process, idempotency/outbox, a payment state machine, and short business transactions.

## 11. Lock timeout, query timeout, and transaction timeout

Three different concepts:

| Configuration | Intended limit |
|---|---|
| Lock timeout | Time spent waiting to acquire a lock |
| Query timeout | Time spent executing/returning a query |
| Transaction timeout | Lifetime of the transaction |

JPA hint:

~~~java
query.setHint(
    "jakarta.persistence.lock.timeout", 1000
);
~~~

is a request to wait up to about 1,000 ms for a lock if supported by the provider/DB under its semantics.

### 11.1. A timeout hint is not an exact guarantee

Some providers/DBs may ignore or implement timeouts with coarser granularity. Do not write a contract stating "guaranteed to return in exactly 1,000 ms" without verifying on your actual stack.

### 11.2. Fail fast or wait?

- For an interactive API, a bounded wait or fail-fast keeps latency predictable.
- For a background job, you can retry with backoff.
- For booking/payment, distinguish "currently busy" from "sold out".

### 11.3. NOWAIT and SKIP LOCKED

Some databases offer:

~~~sql
SELECT ...
FROM job
WHERE status = 'PENDING'
FOR UPDATE NOWAIT;
~~~

or:

~~~sql
SELECT ...
FROM job
WHERE status = 'PENDING'
FOR UPDATE SKIP LOCKED;
~~~

These variants are useful, but **there is no portable `LockModeType.SKIP_LOCKED` in JPA**. Provider extensions or native SQL require documentation, DB testing, and retry/fairness design. Do not assume `lock.timeout = 0` always generates exact `NOWAIT` across every provider.

## 12. Exceptions when acquiring locks

JPA has several important exception types:

- `TransactionRequiredException`: operation requires a transaction, but no valid transaction is active.
- `IllegalArgumentException`: `em.lock` called with a non-managed entity or invalid arguments.
- `LockTimeoutException`: statement-level failure waiting for a lock per specification semantics.
- `PessimisticLockException`: pessimistic lock failure causing the transaction to roll back per specification semantics.
- DB/provider/Spring exception translation may wrap these errors.

### 12.1. LockTimeoutException and PessimisticLockException

The key difference is **transaction state after the error**. A statement-level lock timeout may not require rolling back the entire transaction under JPA semantics; a transaction-level pessimistic failure requires rollback.

However, actual behavior also depends on the DB/provider/transaction manager; do not catch an exception and assume you can continue and commit without checking transaction state.

### 12.2. Example of translating to a business error

~~~java
try {
    inventory = em.find(
        SeatInventory.class,
        id,
        LockModeType.PESSIMISTIC_WRITE
    );
} catch (LockTimeoutException ex) {
    throw new ResourceBusyException(
        "Inventory currently locked", ex
    );
}
~~~

`ResourceBusyException` is an illustrative class. Do not treat a lock timeout as inventory being sold out: the system **failed to read the current state under the chosen flow**; it did not prove `available` is 0.

### 12.3. Exceptions may surface late

Some errors in a transaction may appear at flush or commit time, depending on the SQL provider's execution. Code must handle errors at the transaction owner and not declare success just because `find` or `lock` returned.

### 12.4. Spring exception translation

Spring may translate JPA/provider exceptions into subclasses of `DataAccessException` such as pessimistic locking failure or cannot acquire lock. Build a layered error policy and inspect root causes instead of catching only one class name across all environments.

## 13. When are locks released?

Inside a transaction:

~~~text
BEGIN
  SELECT ... FOR UPDATE
  Validate
  UPDATE
COMMIT / ROLLBACK
    |
    v
DB releases transaction locks
~~~

There is no portable JPA `unlock(entity)` API to release a row lock mid-transaction.

### 13.1. em.clear() is not unlock

~~~java
em.clear();
~~~

detaches managed entities from the persistence context, but it does not commit/roll back the transaction and does not release database locks.

### 13.2. em.detach() is also not unlock

Detaching an object does not ensure the transaction lock is released. Lock lifecycle belongs to the DB/transaction.

### 13.3. em.flush() does not release locks

Flush synchronizes pending changes to the DB within the transaction; locks typically remain until transaction end. Do not call flush expecting to relieve contention.

### 13.4. Closing a query result does not auto-commit

Completing `getResultList()`/`getSingleResult()` does not end the transaction. Keep transactions short enough to protect the invariant.

## 14. SQL SELECT FOR UPDATE and MVCC

Illustrative SQL on a supporting DB:

~~~sql
SELECT id, available
FROM seat_inventory
WHERE id = 21
FOR UPDATE;
~~~

### 14.1. Providers may use different SQL

Databases have different row lock hint syntaxes, and providers may use additional queries or lock hints. Do not rely on one Hibernate SQL log to assume every JPA provider emits the same SQL.

### 14.2. Plain SELECTs may not wait for a write lock

With MVCC, an unlocked reader can see a committed snapshot; another writer wanting to update/lock the same row may have to wait. Do not design business logic assuming every reader is blocked.

### 14.3. UPDATE itself also performs DB locking

A JPQL/SQL UPDATE can acquire row locks even without calling `setLockMode`. A pessimistic SELECT lock is used when you **need to take control before checking business rules**, not because SQL UPDATE lacks locking.

### 14.4. SELECT FOR SHARE may not exist on all DBs

For `PESSIMISTIC_READ`, some dialects use a shared lock and some use a stronger lock. Measure the impact on read/write concurrency.

## 15. Lock scope: NORMAL and EXTENDED

JPA provides:

~~~java
PessimisticLockScope.NORMAL
PessimisticLockScope.EXTENDED
~~~

Which can be passed via hint:

~~~java
query.setHint(
    "jakarta.persistence.lock.scope",
    PessimisticLockScope.EXTENDED
);
~~~

### 15.1. NORMAL

Scope typically focuses on the database rows representing the locked entity, including rows from inheritance/secondary table mappings as required by JPA. For a simple single-table entity, it is easy to picture as a row lock.

### 15.2. EXTENDED

Extends locking to certain **join-table / collection-table rows** per JPA semantics. It does not mean:

- Every related entity row is locked.
- All children in the object graph receive an exclusive lock.
- All phantom inserts into the related set are blocked.
- Another transaction cannot create a new association in all DBs/isolation levels.

### 15.3. Phantom anomaly

Suppose A locks existing `Reservation` rows, and B inserts a new `Reservation` for the same `Event`. Holding locks on existing entries does not automatically prevent every new row matching the query condition. If the invariant is maximum capacity, a root inventory row and a convention that all reservation writers lock the root—along with constraints/conditional DML—is usually clearer.

### 15.4. Do not confuse FETCH with LOCK

`JOIN FETCH o.lines` loads the collection; it **does not automatically place the same write lock on every child row**. If child locking is needed, design a specific query/lock convention and test the SQL/DB.

## 16. Locking with JOINs, pagination, and complex queries

Some DBs restrict `FOR UPDATE` with `DISTINCT`, `GROUP BY`, aggregates, outer joins, or pagination. Providers may use **follow-on locking** (fetching rows first, executing lock statements afterward) or throw an error if the SQL is unsupported.

### 16.1. Do not lock a large table just because you need one row

~~~jpql
SELECT o FROM PurchaseOrder o
~~~

with `PESSIMISTIC_WRITE` can attempt to lock a huge number of orders. Add tenant/status/ID predicates and limit the scope.

### 16.2. To-many fetch join + pagination has its own issues

An Order with many Lines multiplies SQL rows. A collection fetch join with `setMaxResults` can lead to in-memory pagination or complex SQL, especially when combined with locking. Prefer paginating root IDs and fetching data within an appropriate scope.

### 16.3. Job queue

A worker queries 10 `PENDING` jobs:

~~~java
TypedQuery<Job> query = em.createQuery(
    """
    SELECT j FROM Job j
    WHERE j.status = :pending
    ORDER BY j.createdAt, j.id
    """,
    Job.class
);

query.setParameter("pending", JobStatus.PENDING);
query.setMaxResults(10);
query.setLockMode(LockModeType.PESSIMISTIC_WRITE);
~~~

Multiple workers may contend on the same first rows. On DBs supporting `SKIP LOCKED`, native SQL or a provider-specific feature can be an option, provided you account for fairness, starvation, retries, and portability.

### 16.4. COUNT/DTO is not a locking query

Do not put `setLockMode` on a `COUNT` query and assume all counted entities are locked. To lock, use a supported entity query or lock operation.

## 17. Deadlock: Locking multiple rows in reverse order

Example money transfer:

~~~text
Transaction A                      Transaction B
---------------------------------  --------------------------------
Lock Account #1                    Lock Account #2
Lock Account #2 -> waits for B     Lock Account #1 -> waits for A
           \                         /
            \---- deadlock cycle ---/
~~~

The database can detect the deadlock and roll back one transaction.

### 17.1. Standardize lock acquisition order

~~~java
long firstId = Math.min(fromId, toId);
long secondId = Math.max(fromId, toId);

Account first = em.find(
    Account.class,
    firstId,
    LockModeType.PESSIMISTIC_WRITE
);

Account second = em.find(
    Account.class,
    secondId,
    LockModeType.PESSIMISTIC_WRITE
);
~~~

Keeping the same order across all code paths reduces deadlock risk.

### 17.2. Not an absolute guarantee

Index locks, FK checks, triggers, and other resources can still create deadlocks. Consistent ordering is a risk-reduction measure, not a guarantee of zero deadlocks.

### 17.3. Handling after a deadlock

Roll back the failed transaction; if retrying is appropriate, open a **new transaction and persistence context**, load fresh state, and re-evaluate business invariants. Do not retry using the same EntityManager/transaction that is already rollback-only.

### 17.4. Lock timeout vs deadlock

A lock timeout is waiting too long per policy; a deadlock is a dependency cycle of locks across multiple transactions. Both can fail a request, but they have different causes and mitigations.

## 18. Pessimistic vs optimistic locking

### 18.1. Optimistic

A `@Version` entity can detect conflicts at flush/commit without typically holding long DB read locks. Suitable when contention is low and retry/refresh is acceptable.

### 18.2. Pessimistic

Proactively holds locks to coordinate updates on a resource. Suitable when a transaction makes critical read-write decisions, contention is high, or the logic retry cost is high.

### 18.3. Comparison table

| Criterion | Optimistic | Pessimistic |
|---|---|---|
| JPA tool | `@Version`, `OPTIMISTIC` | `PESSIMISTIC_READ/WRITE/FORCE_INCREMENT` |
| Primary strategy | Conflict detection | Access coordination via DB locks |
| On conflict | Version conflict/rollback | Wait/timeout/deadlock/rollback |
| Overhead for read-only | Usually low | Can cause lock contention |
| Long edit forms | Usually better suited | Should not hold DB locks across user think time |
| Heavily contended inventory | May retry frequently | May fit if transactions are short |
| Multi-row invariant | Requires additional design | Also requires additional design |
| Full-transaction SERIALIZABLE guarantee | No | Not automatically |

### 18.4. @Version remains useful alongside PESSIMISTIC_WRITE

Version is a concurrency token for managed update paths. An entity with `@Version` can simultaneously support optimistic and pessimistic workflows; you do not have to pick one mode for the entire application.

## 19. PESSIMISTIC_FORCE_INCREMENT and aggregate roots

Suppose:

~~~text
PurchaseOrder #41 (version 12)
   |
   +-- OrderLine #7001
   +-- OrderLine #7002
~~~

Modifying `OrderLine.quantity` may not automatically make the `PurchaseOrder` root dirty or increment the root version, depending on ownership, mapping, and provider.

If the business contract requires **any child change to increment the root revision**, the service can do:

~~~java
PurchaseOrder order = em.find(
    PurchaseOrder.class,
    orderId,
    LockModeType.PESSIMISTIC_FORCE_INCREMENT
);

// Modify OrderLine in the same transaction.
~~~

### 19.1. Do not confuse with PESSIMISTIC_WRITE

`WRITE` does not force a version increment merely for locking. `FORCE_INCREMENT` explicitly expresses the revision requirement.

### 19.2. All writers must follow the convention

If a native SQL job updates a child without incrementing `root.version` or respecting the root lock, optimistic readers relying on the root version may miss the change. All write paths and database constraints must be coordinated.

### 19.3. Do not use force increment for read-only GETs

If merely viewing an Order still increments the version, GET turns into a write workload, causing conflicts and cache churn. Use this mode only when the domain requires a revision change.

## 20. Spring Data JPA @Lock

Repository:

~~~java
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface SeatInventoryRepository
        extends JpaRepository<SeatInventory, Long> {

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("""
        SELECT s FROM SeatInventory s
        WHERE s.tenantId = :tenantId
          AND s.eventId = :eventId
        """)
    Optional<SeatInventory> findForReservation(
        @Param("tenantId") Long tenantId,
        @Param("eventId") Long eventId
    );
}
~~~

Service:

~~~java
@Service
public class BookingService {

    private final SeatInventoryRepository repository;

    public BookingService(SeatInventoryRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void reserve(long tenantId, long eventId) {

        SeatInventory inventory = repository
            .findForReservation(tenantId, eventId)
            .orElseThrow();

        inventory.reserveOne();
    }
}
~~~

### 20.1. @Lock does not replace @Transactional

`@Lock` is a Spring Data annotation used to attach a JPA lock mode to a repository query. A service-level transaction must still wrap both the query and the business update so the lock is not released prematurely.

### 20.2. Query hints on repositories

~~~java
@Lock(LockModeType.PESSIMISTIC_WRITE)
@QueryHints(
    @QueryHint(
        name = "jakarta.persistence.lock.timeout",
        value = "1000"
    )
)
@Query("""
    SELECT s FROM SeatInventory s
    WHERE s.id = :id
""")
Optional<SeatInventory> findForUpdate(
    @Param("id") Long id
);
~~~

Related imports:

~~~java
import jakarta.persistence.QueryHint;
import org.springframework.data.jpa.repository.QueryHints;
~~~

These are Spring Data/Jakarta Persistence APIs. The provider/DB may not enforce exact timeouts; test lock contention on the target DB.

### 20.3. Do not put @Lock on an uncontrolled findAll

A method returning many entities with `PESSIMISTIC_WRITE` can lock a wide set of rows. Name methods after use cases, apply clear filter bounds, and avoid locking on generic read endpoints.

## 21. Conditional UPDATE — An alternative for simple counters

If you only need to decrement `available` by one when greater than 0:

~~~java
int changed = em.createQuery(
        """
        UPDATE SeatInventory s
        SET s.available = s.available - 1
        WHERE s.id = :id
          AND s.tenantId = :tenantId
          AND s.available > 0
        """
    )
    .setParameter("id", inventoryId)
    .setParameter("tenantId", tenantId)
    .executeUpdate();
~~~

If `changed = 1`, the bulk update affected one entity per query semantics. If 0, no row matched (wrong ID/tenant or sold out).

### 21.1. Not equivalent to the entity lifecycle

JPQL bulk UPDATE:

- Does not invoke lifecycle callbacks on managed entities.
- Does not synchronize a persistence context already holding that entity.
- Does not automatically manage `@Version` like normal dirty checking.
- Still requires transactions and constraints.
- Must still coordinate Reservation creation within the same use case.

### 21.2. Conditional update is still subject to DB locking

A SQL UPDATE uses DB concurrency control. Do not think "not calling a JPA lock mode" means the SQL statement can write without ever waiting for a row lock.

### 21.3. When to choose which approach?

For a simple state change, an atomic conditional update can be more efficient with fewer round trips. When multiple fields must be read, domain methods applied, and multiple related rows written, a pessimistic lock on the aggregate may be easier to reason about. Measure in practice and choose according to the invariant.

## 22. Lock boundaries: Cross-table invariants

Suppose a reservation requires:

- Event is open.
- `Inventory.available` is positive.
- User does not already hold a duplicate ticket.
- Customer limit is not exceeded.
- Payment state is valid.

Locking `SeatInventory` protects the counter, but it does not automatically protect Event/User/Payment state if other writers can modify them without following the same strategy.

### 22.1. Choose a lock representing the invariant

An aggregate root can act as a coordination resource: every code path creating a Reservation must lock the corresponding Inventory/Event row. However, the policy must be enforced uniformly.

### 22.2. Database constraints as an additional defense layer

- `UNIQUE(user_id, event_id)` if each user may hold only one seat.
- `CHECK(available >= 0)`.
- Valid foreign keys.
- Conditional state transitions.
- UNIQUE idempotency key.

Constraints do not replace service validation, but they prevent corrupt data if a writer forgets the lock convention.

### 22.3. Phantom inserts

Locking existing rows does not automatically block all inserts of new rows matching future conditions. If you must protect a set of records, consider a root counter lock, `SERIALIZABLE`/DB constraints, or a specialized mechanism.

## 23. Locking multiple rows: Order and scope

If one service locks Event then Inventory, and another locks Inventory then Event, a deadlock can occur. Standardize resource ordering across all commands.

### 23.1. Keep transactions short

Do not render PDFs, send emails, run large reporting queries, make HTTP payment requests, or wait for user input while holding locks.

### 23.2. Do not lock unnecessary rows

A query with missing or unoptimized filters can hold many locks; inspect generated SQL, indexes, and execution plans.

### 23.3. Nested transactions

With Spring `REQUIRES_NEW`, an outer transaction may still hold locks while the inner transaction runs on a separate connection. The inner transaction may wait on the very resource held by the outer transaction. Do not blindly use a new propagation to "release" locks.

### 23.4. Lock in ascending ID order

For multiple rows of the same type, sort IDs before requesting locks; if a stricter order is needed, lock sequentially in the service. Do not assume a JPQL `IN :ids ORDER BY id` always locks rows in exact physical order across every DB.

## 24. Testing pessimistic locking with two EntityManagers

To verify real contention, use **two independent transactions and two EntityManagers/connections**. `EntityManager` is not thread-safe.

### 24.1. Test scenario

Fixture:

~~~text
SeatInventory #21: available = 1
~~~

Two transactions:

~~~text
A                                     B
------------------------------------  ---------------------------------
BEGIN
find(21, PESSIMISTIC_WRITE)
-> holds lock
                                      BEGIN
                                      find(21, PESSIMISTIC_WRITE)
                                      -> waits or times out
reserveOne()
COMMIT
                                      Once lock is granted:
                                      read/check appropriate state
                                      reserveOne() -> rejects because 0
                                      appropriate ROLLBACK/COMMIT
~~~

The outcome to verify is that two reservations are not committed when only one spot remains, and `available` is never negative.

### 24.2. Use latches instead of fixed sleeps

With JUnit/test harnesses, `CountDownLatch` can ensure A has acquired the lock before B attempts it. Use `Future.get(timeout, ...)` or a test framework timeout to avoid hanging CI on DB errors.

~~~java
CountDownLatch aLocked = new CountDownLatch(1);
CountDownLatch releaseA = new CountDownLatch(1);

Future<?> first = executor.submit(() -> {
    EntityManager a = emf.createEntityManager();
    try {
        a.getTransaction().begin();

        SeatInventory seat = a.find(
            SeatInventory.class,
            seatId,
            LockModeType.PESSIMISTIC_WRITE
        );

        aLocked.countDown();
        releaseA.await();

        seat.reserveOne();
        a.getTransaction().commit();
    } finally {
        // Roll back active transaction if needed.
        // Close EntityManager.
    }
});

// On the coordinating thread:
aLocked.await();

// Start independent transaction B:
// find(seatId, PESSIMISTIC_WRITE)
// Observe wait/timeout per DB.
// releaseA.countDown();
// Verify state after transactions.
~~~

This is illustrative synchronization pseudocode; runnable code must handle checked exceptions, release latches in `finally`, roll back and close EntityManagers, configure a pool with at least two connections, apply reasonable timeouts, and assert according to the provider/DB.

### 24.3. Do not share an EntityManager across two threads

Sharing an EM can cause thread-safety errors or identity-map interference that invalidates conclusions. Each transaction must have its own persistence context/connection.

### 24.4. Use the target DB

H2 can differ from PostgreSQL, MySQL, Oracle, and SQL Server in row locks, isolation, timeouts, deadlocks, and syntax. Important tests should run against the production DB/dialect or an equivalent environment.

### 24.5. Test rollback

A updates inventory under a lock and then rolls back. B proceeds and must see state consistent with committed data; do not inspect A's Java object since it holds state rolled back in a failed transaction.

## 25. Common errors

| Symptom | Cause | Resolution |
|---|---|---|
| `TransactionRequiredException` | Calling lock outside a transaction | Open a transaction spanning the use case |
| `IllegalArgumentException` at `em.lock` | Entity is detached or wrong type | Load a managed entity in the current EM |
| Still using stale state after lock | Read before lock, no refresh/revalidation | Lock early or refresh + recheck |
| Two bookings for one seat | Writer bypassed lock/idempotency | Standardize write policy + unique constraints |
| `PESSIMISTIC_READ` still causes heavy waiting | Dialect/provider uses strong lock | Measure DB behavior, shorten lock duration |
| GET list slows down updates | Placed `PESSIMISTIC_WRITE` on read list | Remove unnecessary locks |
| Requests wait too long | Lock wait/long transaction | Bounded timeout, short transactions |
| Timeout treated as sold out | Confused lock error with business state | Return distinct busy/retry response |
| Deadlock | Locking multiple rows in reverse order | Consistent ordering, rollback/retry |
| `@Lock` repository doesn't protect setter | Service processes outside transaction | Place transaction boundary at service |
| Read-only transaction fails to update | Transaction configured disallowing writes | Use a write transaction |
| `COUNT` query + lock fails | Does not return entity result | Query entities separately when locking |
| `JOIN FETCH` and lock produce SQL error | DB restricts `FOR UPDATE` on JOIN | Adjust query and fetch/lock strategy |
| `EXTENDED` does not block new inserts | Does not prevent phantoms | Root lock/constraints/isolation |
| Lock timeout hint ignored | DB/provider does not support it | Test and configure provider-specific mechanism |
| `FORCE_INCREMENT` doesn't bump version immediately | Provider defers SQL | Check committed version |
| Native/bulk update breaks version policy | Bypasses JPA lifecycle | Align concurrency strategy |
| Retry causes double payment | Non-idempotent external side effect | Outbox/idempotency key |
| Connection pool exhausted | Many transactions waiting for locks | Shrink critical section, measure waits |
| Test shows no waiting | Single EM/transaction, no real contention | Two connections/transactions |

## 26. Practice exercises

### Exercise 1. Lock by ID

You have `inventoryId` and want to decrement one spot after checking.

**Answer:** `em.find(SeatInventory.class, inventoryId, PESSIMISTIC_WRITE)` inside a transaction, then check `available > 0`, update, and commit.

### Exercise 2. Already-managed entity

The entity is loaded in the same EntityManager and the code wants to request a write lock.

**Answer:** `em.lock(entity, PESSIMISTIC_WRITE)`, but remember that state read before locking may be stale.

### Exercise 3. Lookup by tenant + business key

Only `tenantId` and `eventId` are known.

**Answer:** A JPQL entity SELECT with both WHERE predicates, combined with `query.setLockMode(PESSIMISTIC_WRITE)`.

### Exercise 4. Detached instance

Passing an entity from a previously closed EntityManager into a new `em.lock`.

**Answer:** Invalid as a way to attach; reload a managed entity in the current EM.

### Exercise 5. No transaction

Calling `find(... PESSIMISTIC_WRITE)` outside a transaction.

**Answer:** May throw `TransactionRequiredException`; open an appropriate transaction.

### Exercise 6. Read before lock

Read `available=1`, another transaction decrements it to `0`, then call `em.lock`.

**Answer:** Stale-state risk; acquire the lock before checking, or refresh with a lock and recheck.

### Exercise 7. Is READ always a shared lock?

**Answer:** No. The provider/DB may use an exclusive lock to fulfill the semantics.

### Exercise 8. Does WRITE always increment version?

**Answer:** Not solely from locking. `PESSIMISTIC_FORCE_INCREMENT` requests a version increment on a versioned entity.

### Exercise 9. @Lock and @Transactional

A Spring repository has `@Lock`, but the service has no transaction wrapping the processing.

**Answer:** The lock may fail to be acquired properly or be released before the modification step; put the transaction on the service.

### Exercise 10. Timeout hint

`jakarta.persistence.lock.timeout = 1000`.

**Answer:** A hint requesting about a 1-second wait if supported, not an exact guarantee across all DBs.

### Exercise 11. SKIP LOCKED

The application wants other workers to skip locked jobs.

**Answer:** Native SQL/provider-specific, not a portable `LockModeType.SKIP_LOCKED`.

### Exercise 12. Deadlock

A locks Account1 then Account2; B locks Account2 then Account1.

**Answer:** Deadlock risk; standardize lock order, retry in a new transaction with limits.

### Exercise 13. EXTENDED

**Answer:** Extends scope to certain join/collection rows; does not automatically lock the whole graph or block all phantom inserts.

### Exercise 14. Unlocked SELECT under MVCC

**Question:** Is a normal reader guaranteed to be blocked by `PESSIMISTIC_WRITE`?

**Answer:** No. The DB may allow reading an older committed snapshot.

### Exercise 15. Conditional UPDATE

Only need to decrement a counter if > 0.

**Answer:** Consider an atomic conditional UPDATE + affected row count; you must still manage transactions, versions, stale persistence contexts, and Reservations.

### Exercise 16. FORCE_INCREMENT for GET

**Answer:** Usually inappropriate: turns a read into a write and causes version churn/lock contention.

### Exercise 17. COUNT query

Putting `PESSIMISTIC_WRITE` on `SELECT COUNT(s)`.

**Answer:** Not a mechanism for locking the counted entities; use an appropriate entity query or lock operation.

### Exercise 18. Two EntityManagers

**Question:** Can one EM be used across two threads to test row locks?

**Answer:** No. `EntityManager` is not thread-safe; use two independent transactions/contexts/connections.

### Exercise 19. Rollback

A used `PESSIMISTIC_WRITE`, modified `available`, and then rolled back.

**Answer:** DB changes in the transaction can be undone; locks are released when the transaction ends per DB semantics.

### Exercise 20. Tenant scope

The service knows the ID of another tenant's row and locks it before checking authorization.

**Answer:** May acquire a lock outside authorized access. When appropriate, use a query with a tenant predicate before requesting the lock.

## 27. Pre-deployment checklist

1. Is the contended resource clearly identified?
2. Do you really need pessimistic locking instead of optimistic/conditional update?
3. Did you choose `READ`, `WRITE`, or `FORCE_INCREMENT` for the right purpose?
4. Does the entity have a version if using `FORCE_INCREMENT`?
5. Is the transaction opened before requesting the lock?
6. Does the transaction span read, validation, modification, and commit?
7. If calling `em.lock` after reading, is stale state handled?
8. Is the entity passed to `em.lock` managed?
9. If refreshing, could pending changes be lost?
10. Does the locking query filter by tenant and business key properly?
11. Is the number of locked rows bounded?
12. Is the lock mode placed on an entity SELECT rather than a scalar/DTO/bulk DML?
13. Have you distinguished lock timeout, query timeout, and transaction timeout?
14. Is the timeout hint actually applied by the DB/provider?
15. Do you understand `PESSIMISTIC_READ` is not guaranteed to be a physical shared lock?
16. Do you understand `PESSIMISTIC_WRITE` does not block all plain SELECTs?
17. Is locking the root sufficient to protect cross-table invariants?
18. If using `EXTENDED`, do you understand join-table scope and phantom limitations?
19. Do JOINs/pagination complicate the locking SQL?
20. Are external APIs causing transactions to hold locks for too long?
21. Are multiple resources locked in a consistent order?
22. Are timeout, rollback, and deadlock handled properly?
23. Do retries use a new transaction, bounds, and idempotency?
24. Are `CHECK`/`UNIQUE`/`FK` constraints in place for ultimate correctness?
25. Is Spring Data `@Lock` invoked from a transactional service?
26. Do all writers, including native/bulk jobs, follow the concurrency contract?
27. Are there tests with two independent contexts/transactions?
28. Are lock waits, P95 latency, and pool pressure monitored?
29. Are tests run against the target DB rather than just mocking JPA?
30. Are DB-specific features like `NOWAIT`/`SKIP LOCKED` clearly documented?

## 28. Summary

~~~text
                  NEED TO COORDINATE CONCURRENT UPDATES
                                 |
                                 v
                      Is a transaction open?
                         /           \
                       No            Yes
                        |             |
                        v             v
                 Open transaction   Select resource/row
                                      |
                          +-----------+-----------+
                          |           |           |
                          v           v           v
                      PK known   Already managed  Need filter
                          |           |           |
                          v           v           v
                        find       lock      query.setLockMode
                          |           |           |
                          +-----------+-----------+
                                      |
                                      v
                        DB grants lock/waits/times out
                                      |
                           +----------+----------+
                           |                     |
                     Lock acquired            Failed
                           |                     |
                           v                     v
                   Read and validate        Rollback/retry policy
                   appropriate state             |
                           |                     |
                           v                     |
                   Modify data in transaction    |
                           |                     |
                           v                     |
                        COMMIT / ROLLBACK <------+
                           |
                           v
                   Release locks per DB
~~~

Key principles to remember:

1. **Pessimistic locking is a database synchronization request inside a transaction**, not Java `synchronized` and not a substitute for business validation.
2. **`EntityManager.find(..., lockMode)`** fits when the primary key is known and you want to lock immediately on load.
3. **`EntityManager.lock(managed, lockMode)`** fits when the entity is already managed, but watch for stale state if read prior to locking.
4. **`Query.setLockMode(...)`** fits when filtering by tenant, status, or business key and returning entity results.
5. **`PESSIMISTIC_READ` is for read state; `PESSIMISTIC_WRITE` is for write contention; `PESSIMISTIC_FORCE_INCREMENT` adds a version increment on a versioned entity.**
6. **The transaction must encompass lock acquisition → check → change → commit**, not just the repository query alone.
7. **Locking is not refreshing**; if state was loaded before locking, you may need an appropriate locking refresh or re-query.
8. **SQL locking depends on the DB/provider**; `FOR UPDATE`, `NOWAIT`, `SKIP LOCKED`, and shared-read locks are not strictly portable across all dialects.
9. **Lock timeout hints must be tested**, since not every DB/provider honors them accurately.
10. **Locking an entity does not automatically protect all associations or phantom inserts**, so aggregate writer policies, constraints, and appropriate isolation are required.
11. **Deadlocks, lock waits, rollbacks, and retries are a normal part of concurrency design**; do not let transactions hold locks too long.
12. **Spring Data `@Lock` does not replace `@Transactional`**, and controllers should not hold transactions open during rendering or network waits.
13. **Test with two independent EntityManagers/transactions on the target DB** to prove business invariants are truly protected.
14. **Do not assume every use case needs `PESSIMISTIC_WRITE`**; optimistic versioning and conditional UPDATEs may be better depending on contention.
15. **Monitor lock waits, throughput, timeouts, and contention errors** to evaluate real-world effectiveness.

Using the three APIs—`find`, `lock`, and `Query.setLockMode`—properly is more than dropping a `PESSIMISTIC_WRITE` constant into code. More importantly, it requires identifying **which entity/row represents the contended resource, when it must be locked, what state must be checked under the lock, and which transaction owns the full set of changes**. When those boundaries are clear, JPA pessimistic locking becomes an effective tool for protecting relational data from invalid interleavings across concurrent requests.
