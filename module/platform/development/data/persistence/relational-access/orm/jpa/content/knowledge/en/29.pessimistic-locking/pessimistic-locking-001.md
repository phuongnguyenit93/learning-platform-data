# When Do You Need to Lock a Database Record in JPA?

In JPA applications, multiple transactions often access the same record. Reading the same data is not a problem; the risk arises when **a business decision is based on the state just read**, yet that state is modified by another transaction before the current transaction completes. In that situation, two individual requests may each look valid on their own, while the final outcome violates system rules.

One option is **pessimistic locking**: asking the database to hold an appropriate lock on a record within a transaction so conflicting transactions cannot concurrently modify that record in a way that breaks the designed rule.

In JPA, for example:

```java
InventoryItem item = entityManager.find(
    InventoryItem.class,
    itemId,
    LockModeType.PESSIMISTIC_WRITE
);
```

Or:

```java
List<InventoryItem> items = entityManager.createQuery(
    """
    select i
    from InventoryItem i
    where i.id = :id
      and i.tenantId = :tenant
    """,
    InventoryItem.class
)
.setParameter("id", itemId)
.setParameter("tenant", authorizedTenantId)
.setLockMode(LockModeType.PESSIMISTIC_WRITE)
.getResultList();
```

Both approaches express the intent to request a **pessimistic write lock** at the JPA level. The provider uses the corresponding database/dialect mechanism, often involving `SELECT ... FOR UPDATE` or equivalent locking statements.

However, **record locking is not a "safety switch" to turn on for every query**. It has costs: waiting, contention, deadlocks, timeouts, longer transactions, and reduced throughput. In many cases, `@Version`, a conditional `UPDATE ... WHERE ...`, or a UNIQUE constraint is sufficient—sometimes even better than locking first and updating later.

This lesson belongs to the **Pessimistic Locking** chapter in the *Data Persistence Relational Access ORM JPA* module. The focus is on **recognizing when you need to lock a record in the database**, how to do it safely with JPA, and how to distinguish situations where locking should or should not be used.

> **Core principle:** Only hold a lock when you have a **specific business invariant** that needs protection within a transaction, you have identified the **exact record to lock**, and no simpler concurrency solution satisfies the same requirement.

---

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain what a database row lock is and why JPA provides pessimistic lock modes.
2. Identify race conditions in **read → check → update** operations.
3. Evaluate when locking is required to protect state transitions, balances, inventory, quotas, or jobs claimed by multiple workers.
4. Distinguish **pessimistic write locking** from optimistic locking with `@Version` and atomic conditional UPDATEs.
5. Use `EntityManager.find`, `lock`, and `Query.setLockMode` in the proper transaction context.
6. Understand the `PESSIMISTIC_READ`, `PESSIMISTIC_WRITE`, and `PESSIMISTIC_FORCE_INCREMENT` modes.
7. Recognize what locking a single row **does not** protect against: non-existent rows, phantom inserts, multi-row invariants, or side effects outside the DB.
8. Reduce lock contention with indexes, short transaction durations, consistent lock ordering, and bounded timeouts.
9. Handle deadlocks, lock timeouts, rollbacks/retries, and test with multiple real transactions.
10. Design concurrency strategies intentionally, without locking "just to be safe" on every SELECT.

---

## 2. What does it mean for a record to be locked?

In a relational database, a transaction can acquire locks on one or more resources to coordinate concurrent access. When one transaction holds a lock incompatible with another transaction's operation, the later transaction may:

- **Wait** until the lock is released.
- **Be rejected immediately**, if a no-wait strategy is used.
- **Time out** after a period of time.
- **Be chosen by the database to roll back** to resolve a deadlock.
- **Skip locked records**, if supported by the database and the query requests a mechanism such as `SKIP LOCKED`.

These options and execution details depend on the database, isolation level, driver, provider, and lock mode.

### 2.1. "Row lock" is a useful term, not an absolute physical guarantee

When we say "lock a record," we usually want to lock a row corresponding to an entity, such as `InventoryItem#42`. However:

- The database may lock a **row, key, index entry, range**, or another resource.
- The optimizer and indexes can make the locked scope differ from expectations.
- Different databases/engines do not have identical locking mechanisms.
- With associations, inheritance, and secondary tables, one entity may involve multiple physical rows.
- The specific lock mechanism is decided by the database; JPA expresses **entity locking intent**.

Do not claim that `PESSIMISTIC_WRITE` always creates exactly one physical row lock on one physical table in every case.

### 2.2. Locks are tied to the transaction, not to the Java object forever

A transaction:

```text
BEGIN
  |
  +-- Load InventoryItem#42 with PESSIMISTIC_WRITE
  |       |
  |       v
  |    Hold appropriate lock
  |
  +-- Check quantity
  |
  +-- Update entity
  |
  +-- COMMIT / ROLLBACK
          |
          v
     Database releases lock
```

Typically, the lock is held until the transaction finishes according to database semantics. It **does not mean** the lock disappears once a Java entity is returned from a repository, or that a user holding an Entity instance in a browser keeps the lock until the next save.

### 2.3. Pessimistic locking does not mean only one reader can read

Depending on the lock mode/database/MVCC, a transaction holding a write lock may still allow other transactions to perform **unlocked reads** and see the previously committed version. The primary goal is to prevent conflicting **write/lock operations** from running unsafely in parallel.

Therefore, "the row is locked" **is not synonymous with** "every SELECT from every transaction is blocked."

## 3. Classic problem: non-atomic read-then-update

Suppose we have a table:

```sql
CREATE TABLE inventory_item (
    id BIGINT PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL,
    sku VARCHAR(64) NOT NULL,
    available_quantity INTEGER NOT NULL,
    reserved_quantity INTEGER NOT NULL,
    row_version BIGINT NOT NULL,
    CONSTRAINT ck_inventory_nonnegative
      CHECK (available_quantity >= 0)
);
```

Data:

| id | tenant_id | sku | available_quantity | reserved_quantity |
|---:|---|---|---:|---:|
| 42 | shop-a | BOOK-JPA | 5 | 0 |

Two customers simultaneously order four copies of the book.

Without concurrency control:

```text
Time           Transaction A                 Transaction B
------------------------------------------------------------------
T1             SELECT qty = 5
T2                                           SELECT qty = 5
T3             Check 5 >= 4 → valid
T4                                           Check 5 >= 4 → valid
T5             Set qty = 1, reserved = 4
T6                                           Set qty = 1, reserved = 4
T7             UPDATE and commit
T8                                           UPDATE and commit
------------------------------------------------------------------
Both requests report success.
Yet the DB only records 4 reserved in total, not 8.
```

The result is a **workflow-level lost update/overselling**. The database may prevent negative numbers via a CHECK constraint, but **CHECK does not detect that two requests were confirmed successfully based on the same initial inventory**.

### 3.1. Lock before reading and deciding

With a write lock:

```text
A: BEGIN
A: SELECT item#42 FOR UPDATE   ───┐
A: read qty=5                    │ A holds lock
A: reserve(4), qty=1             │
A: COMMIT                        └── releases lock

B: BEGIN
B: SELECT item#42 FOR UPDATE   ... waits for A
B: read qty=1
B: reserve(4) -> insufficient stock
B: ROLLBACK or exit without updating
```

The decisive point: **B checks the quantity only after acquiring the lock and seeing the data under the appropriate transaction semantics**. That is how a **read → check → write** sequence is protected when all writers follow the same strategy.

### 3.2. But SELECT FOR UPDATE may not be necessary

If the business logic is simply **decrementing quantity when stock is sufficient**, a conditional atomic statement can be simpler:

```sql
UPDATE inventory_item
SET
    available_quantity = available_quantity - ?,
    reserved_quantity = reserved_quantity + ?
WHERE
    id = ?
    AND tenant_id = ?
    AND available_quantity >= ?;
```

Such an UPDATE still uses internal database locking to perform the write safely, but the application **does not need to hold a lock from SELECT until UPDATE**.

If the update count = 1, one matching row was updated; = 0 may mean insufficient stock, non-existent item, or wrong tenant. If the entity uses `@Version` and has writers going through JPA, a consistent versioning strategy must be added for bulk/native DML.

**From this comes a selection rule:** Explicit pessimistic locking is often useful when multiple decision/write steps are needed against the same snapshot; an operation expressible completely in a single atomic DML should consider DML first.

---

## 4. Four questions before deciding to lock

Before calling `PESSIMISTIC_WRITE`, answer:

**Question 1 — What invariant needs protection?**

Examples:

- Account balance must be non-negative.
- An order must not transition twice from `PAID` to `SHIPPED`.
- Only one worker may claim a specific job.
- A promo code may be used at most N times.
- Only one staff member may edit a financial period-close status at a time.

If you cannot state the invariant, locking is likely being added as an unmeasured "just in case" precaution.

**Question 2 — Do you read state first and then decide what to write?**

An `UPDATE status='SHIPPED' WHERE status='PAID'` operation can be atomic. However, a workflow that must read inventory, priority level, orders, credit limits, and modify multiple fields may require more complex serialization.

**Question 3 — How frequently does contention occur?**

- Rare conflicts: `@Version` and retry/conflict handling can reduce wait time.
- High contention where each retry is expensive: pessimistic locking or atomic updates may make more sense.
- Thousands of writers hitting one row: revisit the data model/partitioning rather than just increasing lock timeouts.

**Question 4 — Is there a narrower solution?**

- UNIQUE/FK/CHECK constraint.
- Atomic conditional UPDATE/DELETE.
- `@Version` optimistic locking.
- `SERIALIZABLE` isolation with retries.
- Idempotency key.
- Queue/partition/claim mechanism.
- Database-native upsert.

Only lock when it protects the invariant more clearly or appropriately than those options.

## 5. Situations where locking **should usually be considered**

| Situation | Why locking can help | Conditions for correctness |
|---|---|---|
| Multi-step inventory reservation | Prevents two transactions from deciding on stale quantities | Lock before checking; all writers comply |
| Money transfer between accounts | Need to read balances and update multiple rows consistently | Lock all involved rows in a fixed order |
| Critical workflow state transition | Prevents two requests from running conflicting transitions | Lock the right aggregate/state, validate in transaction |
| Claiming a job in a DB queue | Reduces duplicate workers picking the same job | Atomic claim, status recheck, recovery/lease |
| Quota control tied to a counter row | Need to serialize quota-granting decisions | Counter row accurately represents the invariant |
| Accounting period close/settlement | Multiple steps must not be interleaved on the same aggregate | Lock root and protect related dependencies |
| Frequently updated "hot" record | Too many optimistic retries | Measure contention; locking may be simpler |
| Reading a record then making multiple related DB changes | Need stable state throughout the transaction | No long network I/O, sufficiently narrow scope |

This table **does not mean every case in it requires pessimistic locking**. For instance, simple inventory can use an atomic UPDATE, registration limits can use uniqueness/constraints, and queues can use a dedicated broker.

## 6. Cases where you **usually should not** lock

| Situation | Why explicit locking is unnecessary |
|---|---|
| Read-only product listing page | No write operation depends on the read data |
| Reports/analytics | Locking can increase contention; isolation/snapshot/replica fits better |
| User opens a form and clicks Save minutes later | Do not hold transactions/locks across user think time |
| Two people rarely edit the same document | `@Version` and conflict notification usually fit better |
| INSERTing a unique SKU | UNIQUE constraint protects better than "SELECT first then lock non-existent row" |
| Updating a field with a sufficient predicate | Atomic conditional UPDATE can be cleaner and more efficient |
| Cached read-only lookup | Locking adds round trips and transaction requirements |
| Calling HTTP/payment provider inside a transaction | Holding locks over external I/O risks latency/timeouts/deadlocks |
| Invariant spans multiple rows, but locking one unrelated row | The lock does not protect the right scope |
| Expecting to block other transactions from reading stale data | MVCC/transaction isolation has its own semantics; write lock does not block all SELECTs |

**There is no free "lock just in case."** An unnecessary lock on a hot path can sharply increase latency as request volume grows.

## 7. Example entity: InventoryItem

For the Java examples, assume the entity:

```java
package com.example.shop.persistence;

import jakarta.persistence.*;

@Entity
@Table(name = "inventory_item")
public class InventoryItem {

    @Id
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Column(nullable = false)
    private String sku;

    @Column(name = "available_quantity", nullable = false)
    private int availableQuantity;

    @Column(name = "reserved_quantity", nullable = false)
    private int reservedQuantity;

    @Version
    @Column(name = "row_version", nullable = false)
    private Long version;

    protected InventoryItem() {
    }

    public Long getId() {
        return id;
    }

    public String getTenantId() {
        return tenantId;
    }

    public int getAvailableQuantity() {
        return availableQuantity;
    }

    public Long getVersion() {
        return version;
    }

    public void reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive"
            );
        }
        if (availableQuantity < quantity) {
            throw new IllegalStateException(
                "Insufficient inventory"
            );
        }
        availableQuantity -= quantity;
        reservedQuantity += quantity;
    }
}
```

Here:

- `@Id` represents entity identity.
- `tenantId` scopes allowed data access.
- `availableQuantity` and `reservedQuantity` are business state.
- `@Version` is an optimistic concurrency token; it **does not replace** pessimistic locking when the service explicitly uses `PESSIMISTIC_WRITE`.
- `reserve` is a domain method performing validation and state change.

**Combining `@Version` with pessimistic locking is valid.** Having a version field does not make every query automatically take a pessimistic lock. Conversely, using pessimistic locking does not mean removing `@Version`.

## 8. JPA PESSIMISTIC_WRITE: inventory reservation example

A Spring JPA service:

```java
package com.example.shop.application;

import jakarta.persistence.*;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.util.List;

@Service
public class InventoryService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void reserve(
            long itemId,
            String authorizedTenantId,
            int quantity
    ) {
        List<InventoryItem> found = em.createQuery(
            """
            select i
            from InventoryItem i
            where i.id = :id
              and i.tenantId = :tenant
            """,
            InventoryItem.class
        )
        .setParameter("id", itemId)
        .setParameter("tenant", authorizedTenantId)
        .setLockMode(LockModeType.PESSIMISTIC_WRITE)
        .getResultList();

        if (found.isEmpty()) {
            throw new IllegalArgumentException(
                "Inventory item not found in authorized scope"
            );
        }

        InventoryItem item = found.get(0);

        // Business decision happens AFTER acquiring the lock.
        item.reserve(quantity);

        // item remains managed; dirty checking syncs on flush/commit.
        // Do not manually set version or call merge(item).
    }
}
```

This snippet is an **illustrative pattern**; it requires appropriate persistence unit configuration, transaction manager, entity imports, and domain exceptions. `@Service` and `@Transactional` are Spring annotations, not standard Jakarta Persistence.

### 8.1. Why does the query include tenantId?

If you do:

```java
em.find(
    InventoryItem.class,
    itemId,
    LockModeType.PESSIMISTIC_WRITE
);
```

you load the entity by ID before checking the tenant. In a multi-tenant system, a query scoping the tenant directly in the WHERE clause makes the **authorized scope** explicit when finding and locking. However, you must still design a proper security policy; passing an unauthenticated `authorizedTenantId` from a request is not secure enough.

### 8.2. Why check the quantity after acquiring the lock?

If you read `availableQuantity` before locking, another transaction may modify the quantity in the meantime. The design rule is:

```text
BEGIN
  -> Acquire lock on the right record
  -> Read protected state
  -> Check business conditions
  -> Update state
  -> COMMIT or ROLLBACK
```

Do not invert this into:

```text
Read (unlocked)
  -> Check
  -> Acquire lock
  -> Write based on previously read value
```

without re-reading/re-evaluating state after acquiring the lock.

### 8.3. Do you need to flush immediately?

Not required in every use case. Managed entities are dirty-checked when the transaction flushes/commits. You may call `em.flush()` when you need to detect DB/optimistic errors at an explicit checkpoint, but **flush is not commit**.

### 8.4. Is a transaction required?

**Yes.** Pessimistic locking APIs require a valid transaction context. If no transaction is active or the EntityManager is not properly joined to a transaction, the provider may throw `TransactionRequiredException`.

### 8.5. Is the lock released when the method returns?

In a transaction managed by `@Transactional`, the transaction manager typically commits/rolls back when the method invocation finishes per the proxy/interceptor contract. The database releases locks on transaction completion. Do not move the locking `getResultList()` outside a transaction and assume subsequent processing remains protected.

---

## 9. EntityManager.find with a lock mode

For an entity with an ID and no complex filters, you can request a lock immediately during lookup:

```java
InventoryItem item = em.find(
    InventoryItem.class,
    itemId,
    LockModeType.PESSIMISTIC_WRITE
);
```

This JPA overload combines `find` with a lock mode. It is suitable when:

- The ID is already known and authorized for access.
- You want to lock one specific entity.
- No extra tenant/soft-delete/status predicates are needed in the query itself.
- A write transaction is already established.

### 9.1. Returning null

If the entity does not exist for that identity, `find` returns `null` per normal semantics. **No existing row is locked** if the entity is not found. This matters when considering check-then-INSERT, discussed later.

### 9.2. What if the entity is already in the persistence context?

`EntityManager` has a first-level cache/identity map. When the entity is already managed, calling `find(..., lockMode)` or `lock(entity, lockMode)` can request the lock, but **do not assume** it refreshes all persistent fields from the database.

If you need to re-read fresh state under the lock, consider:

```java
em.refresh(
    item,
    LockModeType.PESSIMISTIC_WRITE
);
```

within an appropriate transaction and mapping. `refresh` can overwrite local unflushed changes; only use it when you clearly understand the current state.

### 9.3. Do not treat EntityManager as a thread-safe lock manager

`EntityManager` must not be used concurrently across multiple threads arbitrarily. Two requests should have separate persistence contexts/transactions, while the database coordinates locks across processes.

## 10. Query.setLockMode with JPQL/Criteria

When selecting an entity by condition:

```java
TypedQuery<InventoryItem> query = em.createQuery(
    """
    select i
    from InventoryItem i
    where i.tenantId = :tenant
      and i.sku = :sku
    """,
    InventoryItem.class
);

query.setParameter("tenant", authorizedTenantId);
query.setParameter("sku", sku);
query.setLockMode(LockModeType.PESSIMISTIC_WRITE);

InventoryItem item = query.getSingleResult();
```

This is an **entity-result JPQL** query. `setLockMode` is used to request locking per JPA semantics.

### 10.1. Do not assume lock mode applies identically to every result shape

Do not expect:

```java
em.createQuery(
    "select count(i) from InventoryItem i"
).setLockMode(LockModeType.PESSIMISTIC_WRITE);
```

to portably lock every counted row. A scalar/aggregate query has no entity result owner to apply locking semantics to, and the provider may reject the lock mode or emit SQL without the intended effect.

With native SQL, `setLockMode` should also not be relied upon as a portable way to force locking on arbitrary SQL statements. Native locking syntax/driver/provider may need a dedicated adapter.

### 10.2. Queries with multiple JOINs

If a query is:

```jpql
select o
from SalesOrder o
join o.customer c
where o.id = :id
```

and you set `PESSIMISTIC_WRITE`, do not assume that **every Customer row and every deep association** is locked sufficiently for every business invariant. JPA lock scope and how SQL locks JOINed tables depend on lock scope, provider, and database.

If both Order and Customer must be locked for a specific invariant, identify and explicitly lock the entities that need protection, or use an appropriate database concurrency design.

## 11. Common SQL: SELECT ... FOR UPDATE

In many relational databases, one mechanism to acquire an exclusive row lock is:

```sql
BEGIN;

SELECT
    id,
    available_quantity,
    reserved_quantity
FROM inventory_item
WHERE id = 42
FOR UPDATE;

-- Check available_quantity.
-- Update if stock is sufficient.

UPDATE inventory_item
SET
    available_quantity = available_quantity - 4,
    reserved_quantity = reserved_quantity + 4
WHERE id = 42;

COMMIT;
```

This is **illustrative SQL for dialects supporting `FOR UPDATE`**, not SQL that runs verbatim on all DBs.

Examples of per-database approaches:

| Database | Common locking mechanism | Notes |
|---|---|---|
| PostgreSQL | `SELECT ... FOR UPDATE` and variants | MVCC/row locks, multiple lock strengths |
| MySQL/InnoDB | `SELECT ... FOR UPDATE` | Index/range/next-key locking depending on isolation and query |
| Oracle Database | `SELECT ... FOR UPDATE` | Specific syntax and wait/nowait/skip locked options |
| SQL Server | May use hints like `UPDLOCK`/`HOLDLOCK` per goal | Do not assume `FOR UPDATE` syntax from other DBs |
| Other RDBMSs | Vendor-specific mechanisms | Must consult version-specific documentation |

**JPA `PESSIMISTIC_WRITE` expresses locking intent**, leaving the provider to choose execution based on the dialect. However, compatibility and effectiveness must be tested on the actual provider/database, especially with JOINs, pagination, lock scope, and timeouts.

### 11.1. Why are indexes necessary?

If a statement:

```sql
SELECT *
FROM inventory_item
WHERE sku = ?
FOR UPDATE;
```

scans too many rows because no suitable index exists, the database may:

- Read and lock more resources than necessary.
- Hold the transaction open longer.
- Increase contention.
- Slow down the query even before acquiring the target lock.

When locking by primary key `id`, the primary key index usually locates the exact row efficiently. If locking by `tenant_id + sku`, consider an appropriate composite unique/index:

```sql
CREATE UNIQUE INDEX uq_inventory_tenant_sku
ON inventory_item(tenant_id, sku);
```

Indexes and uniqueness must be based on actual schema/queries; do not add indexes mechanically without measuring write overhead and execution plans.

### 11.2. Do not claim there is always exactly one SQL statement

A provider may use one or more statements to acquire locks, especially with complex queries, inheritance, outer joins, or databases with syntax restrictions. What matters is that the JPA locking contract is fulfilled properly, not matching a hardcoded SQL string.

## 12. PESSIMISTIC_READ, PESSIMISTIC_WRITE, and PESSIMISTIC_FORCE_INCREMENT

JPA defines lock modes in `jakarta.persistence.LockModeType`.

| Mode | Primary intent | Scenario |
|---|---|---|
| `PESSIMISTIC_READ` | Requests a pessimistic lock compatible with reading and preventing conflicting updates per contract | Need to read stable state in a transaction without necessarily modifying the row |
| `PESSIMISTIC_WRITE` | Requests a pessimistic write lock protecting read-modify-write | Inventory, balances, state transitions |
| `PESSIMISTIC_FORCE_INCREMENT` | Pessimistic write lock that also requires incrementing the version | When needing to mark an aggregate/root version change per workflow |
| `OPTIMISTIC` | Optimistic version check, not holding a long-term write lock | Rare conflicts |
| `OPTIMISTIC_FORCE_INCREMENT` | Version check and requests version increment, not a pessimistic write lock | Signaling version change when using an optimistic strategy |

### 12.1. PESSIMISTIC_READ does not mean "never blocks writers"

`PESSIMISTIC_READ` may be implemented via a shared lock or a stronger strategy depending on the DB/provider. Some databases/providers use a stronger lock if an equivalent shared lock is unavailable.

Do not deduce exactly which operations are blocked solely from the mode name without testing on the target database.

### 12.2. When to use PESSIMISTIC_READ?

A transaction needs to:

1. Read configuration/limits from one entity.
2. Perform changes on another entity.
3. Prevent the read entity from changing while the transaction checks/ties together the result.

`PESSIMISTIC_READ` can be an option if the read object genuinely needs protection. However, if the invariant requires a write lock or a lock upgrade is likely, `PESSIMISTIC_WRITE` may be more suitable.

### 12.3. When to use PESSIMISTIC_WRITE?

When the transaction will:

- Read state.
- Check conditions.
- Modify **the same protected row or aggregate**.
- Avoid conflicts before making a decision.

For example, inventory reservation or multi-step balance updates.

### 12.4. When to use PESSIMISTIC_FORCE_INCREMENT?

When an entity has a version and the transaction wants to **both hold a write lock and force a version increment** per the lock mode:

```java
em.lock(
    order,
    LockModeType.PESSIMISTIC_FORCE_INCREMENT
);
```

Depending on the spec/provider and version mapping, this mode requires a versioned entity. It is useful when coordinating concurrency at an aggregate root even when direct changes on the root itself are minimal or absent.

Do not use it to "guarantee all child entities are locked" or assume the version increments the instant `lock` returns; increment timing may be tied to flush/commit.

## 13. When to lock for state transitions?

Suppose an order has states:

```text
NEW -> PAID -> PICKING -> SHIPPED
        |
        +-> REFUND_PENDING
```

Two workflows concurrently:

- Worker A transitions `PAID` → `PICKING`.
- Worker B transitions `PAID` → `REFUND_PENDING`.

If both read `PAID` and run business logic simultaneously, the system could both prepare shipment and start a refund.

### 13.1. Locking within a transaction

```java
@Transactional
public void startPicking(long orderId, String tenantId) {
    SalesOrder order = em.createQuery(
        """
        select o
        from SalesOrder o
        where o.id = :id and o.tenantId = :tenant
        """,
        SalesOrder.class
    )
    .setParameter("id", orderId)
    .setParameter("tenant", tenantId)
    .setLockMode(LockModeType.PESSIMISTIC_WRITE)
    .getSingleResult();

    if (order.getStatus() != OrderStatus.PAID) {
        throw new IllegalStateException(
            "Order is not eligible for picking"
        );
    }

    order.startPicking();
}
```

The example assumes `SalesOrder` has `getStatus()`, `startPicking()`, and appropriate enum values. This illustrates the domain model, not a complete entity implementation.

### 13.2. But a conditional UPDATE might be enough

```jpql
update SalesOrder o
set o.status = :picking
where o.id = :id
  and o.tenantId = :tenant
  and o.status = :paid
```

If it is only a simple state transition without needing additional entity-level callbacks/validation, an atomic conditional UPDATE + `executeUpdate()` can handle the race more cleanly.

However, bulk JPQL does not automatically include entity-level `@Version`, callbacks, or dirty checking; a versioning strategy is needed when required by the business contract.

### 13.3. When is locking more sensible?

When the transition must coordinate multiple steps in the same DB transaction:

- Validate multiple fields.
- Write to several related tables.
- Check aggregate permissions/conditions.
- Create an outbox event.
- Update quotas/counters.
- Ensure no other workflow passes through an intermediate state.

**If a single UPDATE with the right predicate suffices, locking beforehand may be an unnecessary step.**

## 14. When to lock multiple records: money transfer between accounts

Suppose transferring 100 units from Account#10 to Account#20:

1. Check Account#10 has sufficient balance.
2. Debit Account#10.
3. Credit Account#20.
4. Write ledger/transfer record.
5. Commit everything together.

If two transactions transfer in opposite directions or withdraw from the same account concurrently, consistency must be protected.

### 14.1. Lock both accounts

One approach:

```java
@Transactional
public void transfer(
        long sourceAccountId,
        long targetAccountId,
        BigDecimal amount
) {
    if (sourceAccountId == targetAccountId) {
        throw new IllegalArgumentException(
            "Source and target must differ"
        );
    }

    if (amount.signum() <= 0) {
        throw new IllegalArgumentException(
            "Amount must be positive"
        );
    }

    long firstId = Math.min(sourceAccountId, targetAccountId);
    long secondId = Math.max(sourceAccountId, targetAccountId);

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

    if (first == null || second == null) {
        throw new IllegalArgumentException(
            "Account not found"
        );
    }

    Account source =
        sourceAccountId == firstId ? first : second;

    Account target =
        targetAccountId == firstId ? first : second;

    source.debit(amount);
    target.credit(amount);

    // Create ledger/transfer row in the same transaction.
}
```

`Account` here is an assumed entity with `debit(BigDecimal)` and `credit(BigDecimal)`. Production systems also need currency, ownership, tenant/authorization, account status, limits, ledger, and idempotency checks.

### 14.2. Why lock in ascending ID order?

If transaction A locks Account#10 then #20, while B locks #20 then #10, a deadlock can occur:

```text
A holds lock #10 -> waits for #20
B holds lock #20 -> waits for #10
             DEADLOCK
```

Sorting IDs and always locking **in ascending order** reduces the risk of wait cycles:

```text
A: lock #10 -> #20
B: lock #10 -> #20
             |
             v
B waits right at #10, without holding #20 to block A
```

This is a very important deadlock-reduction measure. It **does not guarantee zero deadlocks in all systems**, as triggers, FKs, indexes, and other resources can still cause cycles.

### 14.3. The transaction must encompass both changes

If the debit commits and the credit happens in a separate transaction, locking does not automatically ensure an atomic transfer. Related DB operations must belong to the same appropriate transaction.

### 14.4. Locking accounts does not replace ledger/idempotency

Receiving the same transfer request twice can run sequentially under locks and transfer the money twice. You need an idempotency key or unique business operation ID. Locking only coordinates concurrency; it does not distinguish a new request from a retried request.

## 15. When to lock a row representing a quota?

Suppose a system limits registrations for an event. If the quota is an attribute on an `EventCapacity` row:

```text
event_id = 900
remaining_seats = 2
```

Two requests both want 2 seats. Locking the row containing `remainingSeats`, checking, and decrementing inside a transaction can protect the decision.

```text
BEGIN
LOCK EventCapacity#900
READ remainingSeats
IF remainingSeats >= requested:
    remainingSeats -= requested
    INSERT reservations
COMMIT
```

Conditions for correctness:

- Every writer modifying the quota goes through the same row/rule.
- Writing the reservation and decrementing the quota occur in the same transaction.
- No script/batch bypasses the quota update.
- A unique/idempotency constraint prevents duplicate request writes.
- If pending payments exist, quota lease/expiration is designed.

### 15.1. Counting quota across multiple rows is different

If the quota is derived from:

```sql
SELECT COUNT(*) FROM reservation WHERE event_id = ?;
```

followed by INSERTing a row, locking an existing reservation **does not automatically lock the whole set and non-existent rows**.

Possible solutions:

- A counter/quota row serving as the lock point followed by all writers.
- Appropriate per-seat unique constraints.
- `SERIALIZABLE` isolation and retries.
- Atomic insert/upsert/claim.
- Pessimistic lock on an aggregate root that truly represents the invariant.

**Locking one row only helps if that row genuinely represents the state needing protection.**

## 16. The "check non-existence then create" case

A common mistake:

```text
T1: SELECT WHERE email = 'a@example.com' -> none
T2: SELECT WHERE email = 'a@example.com' -> none
T1: INSERT email
T2: INSERT email
```

Many people want to "lock this email row" before INSERTing. However, **if the row does not exist yet, there is no concrete row to lock** in the intuitive sense.

### 16.1. The right solution is usually a UNIQUE constraint

```sql
CREATE UNIQUE INDEX uq_customer_email
ON crm_customer(email_address);
```

The database ensures no two rows violate uniqueness under the defined semantics/collation. The application handles the unique conflict, and can use database-specific upsert or transaction retries if required by the business logic.

### 16.2. An empty SELECT FOR UPDATE does not guarantee locking "the gap"

Some DBs/isolation levels have key-range/gap locks, which vary greatly. Do not assume an empty `FOR UPDATE` query prevents all future INSERTs matching the predicate.

This is an important example of **the limits of row locking**. When the invariant is "a value may appear only once," a UNIQUE constraint is more appropriate.

### 16.3. What about a singleton lock row?

Sometimes you can lock an **existing coordination row** (such as a tenant settings/counter row) and then check/insert inside the transaction. This only works if all writers follow the rule and the lock scope is narrow enough. Usually, however, DB UNIQUE constraints or atomic DML are more natural.

## 17. Claiming work: multiple workers picking jobs

A job table:

```text
background_job
  id
  status: READY | RUNNING | DONE | FAILED
  scheduled_at
  lease_owner
  lease_until
```

Two workers can concurrently query "the first READY job." If both read the same row before changing status, they risk duplicate processing.

### 17.1. Simply SELECTing READY jobs is not enough

```jpql
select j from BackgroundJob j
where j.status = :ready
order by j.scheduledAt, j.id
```

If subsequent code sets `RUNNING` without a concurrency policy, two transactions may both act on the stale `READY` state.

### 17.2. Lock the job then claim in the same transaction

One JPA approach:

```java
@Transactional
public Long claimOneJob() {
    List<BackgroundJob> jobs = em.createQuery(
        """
        select j
        from BackgroundJob j
        where j.status = :ready
        order by j.scheduledAt, j.id
        """,
        BackgroundJob.class
    )
    .setParameter("ready", JobStatus.READY)
    .setLockMode(LockModeType.PESSIMISTIC_WRITE)
    .setMaxResults(1)
    .getResultList();

    if (jobs.isEmpty()) {
        return null;
    }

    BackgroundJob job = jobs.get(0);

    if (job.getStatus() != JobStatus.READY) {
        return null;
    }

    job.markRunning();

    return job.getId();
}
```

`BackgroundJob`, `JobStatus`, and the methods are illustrative models. You still need owner/lease/attempts/transaction commit and recovery handling.

**Important note:** A query with `ORDER BY`, `setMaxResults(1)`, and pessimistic locking **is not guaranteed across all databases/providers to behave as an optimal queue**, especially under contention. Multiple workers may wait on the same first row, time out, or get different results once the lock is released.

### 17.3. SKIP LOCKED can help, though it is usually DB-dependent

Databases may support:

```sql
SELECT id
FROM background_job
WHERE status = 'READY'
ORDER BY scheduled_at, id
FOR UPDATE SKIP LOCKED;
```

A worker skips already-locked rows to grab another READY row, increasing throughput. However:

- Syntax/support differs by DB/version.
- Standard JPA does not require every provider to translate `PESSIMISTIC_WRITE` into `SKIP LOCKED`.
- Provider hints/extensions vary.
- `SKIP LOCKED` can cause *starvation* for certain jobs.
- Atomic status transitions and leases are still needed.
- Job execution outside the transaction can run for a long time.

Isolate `SKIP LOCKED` inside a DB/provider-specific adapter rather than treating it as default JPA portability.

### 17.4. Do not hold a DB lock for the entire duration of a long job

A good workflow usually looks like:

```text
Very short claim transaction:
  lock or atomic claim
  READY -> RUNNING
  record lease_owner / lease_until
  COMMIT
        |
        v
Execute job outside the claim transaction
        |
        v
Completion transaction:
  check lease/fencing/idempotency
  RUNNING -> DONE or retry/FAILED
```

Do not hold a lock across a 20-minute task involving HTTP calls, file reads, image processing, and sending emails. A lock is not a durable lease after commit.

### 17.5. "Only one worker claims" does not mean exactly-once effects

A worker may claim a job, successfully call an external API, and then crash before marking it `DONE`. The job will be retried. Idempotency/fencing and separate recovery workflows are required.

## 18. When to choose optimistic locking instead of holding locks?

JPA has `@Version`:

```java
@Version
@Column(name = "row_version")
private Long version;
```

Managed entity updates can be checked by the provider using an equivalent ID+version condition:

```sql
UPDATE inventory_item
SET available_quantity = ?,
    row_version = ?
WHERE id = ?
  AND row_version = ?;
```

If another transaction has updated the row, the provider detects the stale version and can throw `OptimisticLockException` at flush/commit.

### 18.1. Comparison

| Characteristic | Optimistic `@Version` | Pessimistic row lock |
|---|---|---|
| Conflict detection timing | Usually at flush/commit or optimistic check | When acquiring lock; conflicting transactions may wait |
| Impact on concurrent writers | Does not proactively hold long write locks during read phase | Can block/wait or time out |
| Best suited for | Rare conflicts, read-heavy | High contention or needing serialized decisions |
| Simplicity when user edits a form slowly | Good: read then send expected version on save | Unsuitable to hold locks during user edit time |
| Failure mode | Optimistic conflict, rollback/retry | Deadlock/timeout/lock failure, waiting |
| Throughput when conflicts are rare | Usually high | May pay unnecessary locking cost |
| When conflicts are high | Many wasted retries | May be more efficient, but must be measured |
| Limitation | Does not automatically protect cross-row invariants | Locking the wrong rows still fails to protect invariants |

### 18.2. When a user is editing a form

A user opens a Product at 9:00, edits until 9:05, and then clicks Save. **Do not hold a DB lock for five minutes**; long transactions cause contention, timeouts, and resource exhaustion.

A more reasonable design:

1. GET returns data + version.
2. Client edits outside any transaction.
3. PATCH/PUT sends expected version or HTTP `If-Match`.
4. Save transaction checks the version.
5. If stale, return conflict so the user can decide.

### 18.3. Optimistic conflicts happening too often?

If thousands of requests concurrently update the same inventory row, optimistic retries can become expensive. In that case, measure:

- Conflict rate.
- Number of attempts/retries.
- p95/p99 latency.
- Lock waits/deadlocks.
- Database CPU.
- Useful throughput (successful operations/sec).

Then compare against atomic UPDATEs or pessimistic locking; do not switch strategies purely by gut feeling.

## 19. Atomic conditional UPDATE: a very important alternative

If you only need to update one row when a condition holds:

```jpql
update InventoryItem i
set i.availableQuantity = i.availableQuantity - :quantity,
    i.reservedQuantity = i.reservedQuantity + :quantity,
    i.version = i.version + 1
where i.id = :id
  and i.tenantId = :tenant
  and i.availableQuantity >= :quantity
```

This is a bulk JPQL update with **manual version increment** for a numeric version. Usage:

```java
int updated = em.createQuery(
    """
    update InventoryItem i
    set i.availableQuantity =
            i.availableQuantity - :quantity,
        i.reservedQuantity =
            i.reservedQuantity + :quantity,
        i.version = i.version + 1
    where i.id = :id
      and i.tenantId = :tenant
      and i.availableQuantity >= :quantity
    """
)
.setParameter("quantity", quantity)
.setParameter("id", itemId)
.setParameter("tenant", authorizedTenantId)
.executeUpdate();
```

Before running, validate `quantity > 0` and execute inside an appropriate write transaction.

### 19.1. Why is it atomic?

The UPDATE checks `availableQuantity >= quantity` and decrements the quantity **in the same statement**. Concurrent transactions are coordinated by the database's own concurrency control for UPDATE; no separate SELECT → UPDATE pair is needed.

### 19.2. Count = 0 does not specify the exact cause

If `updated == 0`, it could be:

- Item does not exist.
- Item belongs to another tenant.
- Insufficient quantity.
- Different status/effective date, if the query has additional predicates.

Do not automatically conclude "out of stock" and leak that the item belongs to another tenant unless a clear authorization policy permits it.

### 19.3. Bulk JPQL bypasses the entity lifecycle

This approach does not automatically invoke the `reserve` domain method, entity callbacks, or automatic version management like a managed entity update. It can also leave the first-level persistence context stale.

When using manual bulk DML, you are responsible for:

- Validation.
- Version increments under an appropriate strategy.
- Entity cache/context synchronization.
- Audit/outbox if needed.
- Invariants that cannot be expressed in a single statement.

### 19.4. When is locking still better?

If the reservation decision depends on:

- Customer credit limit.
- Product status.
- Multiple complex configurations.
- Allocating stock across multiple batches.
- A series of related updates that must stay synchronized.

then an explicit transaction + locks model can be clearer and easier to maintain than a complex, hard-to-verify SQL statement.

## 20. Locks and transaction isolation do not completely replace each other

Isolation levels affect what a transaction can observe and how operations may interleave. Common levels:

- READ COMMITTED.
- REPEATABLE READ.
- SERIALIZABLE.
- Other DB-specific modes/variants.

### 20.1. READ COMMITTED and locks

In many DBs, READ COMMITTED allows a second query in a transaction to see rows committed since the first query. A `SELECT ... FOR UPDATE` can help protect the selected row from concurrent writers during the transaction, but not every predicate/range is frozen.

### 20.2. REPEATABLE READ does not automatically solve every invariant

A database with MVCC/snapshot-based REPEATABLE READ may keep a read snapshot stable, yet that does not necessarily prevent two transactions from concurrently inserting new rows or violating an aggregate invariant.

Behavior depends on the database; do not assume REPEATABLE READ behaves identically across PostgreSQL, MySQL, and SQL Server.

### 20.3. SERIALIZABLE can change the problem

SERIALIZABLE aims to prevent schedules not equivalent to serial execution, but it can detect serialization failures and require retries. It does not mean every transaction runs fast or cannot fail.

In some systems, `SERIALIZABLE` + retry can be easier to get right than manually locking complex predicates/rows. Cost and semantics must be tested on the target DB.

### 20.4. Locking a row does not automatically lock rows "yet to appear"

Queries like:

```sql
SELECT COUNT(*)
FROM reservation
WHERE event_id = 900;
```

can have another transaction insert a new Reservation after you count. Locking an existing Reservation row does not automatically prevent all phantom inserts matching that predicate.

This is the difference between **row conflict** and **predicate/range consistency**.

## 21. Lock duration: longer transactions carry higher risk

Suppose a service:

```java
@Transactional
public void checkout(...) {
    InventoryItem item = lockInventory(...);

    paymentGateway.charge(...);  // Network call, may take seconds.

    item.reserve(...);
    emailClient.send(...);
}
```

This is a concerning design:

- The lock is held across a network call.
- If payment is slow, many other requests must wait.
- Payment may succeed while the DB transaction rolls back.
- Emails cannot roll back alongside the DB.
- Deadlocks/timeouts increase when multiple resources are involved.
- The transaction holds database connections and resources for a long time.

### 21.1. Keep the locked section as short as possible

A workflow option:

```text
1. Validate request parts not needing DB locks:
   - format
   - access permissions
   - already available data
2. Short transaction:
   - lock/atomic reserve inventory
   - write reservation + outbox
   - commit
3. Outside transaction:
   - call payment/notification with idempotency
4. Subsequent transaction:
   - finalize or compensate reservation based on payment status
```

This model is more complex than a single method, but it accurately reflects the boundary between database atomicity and external side effects.

### 21.2. Both "lock fewer rows" and "lock briefly" matter

A transaction locking 1 row for 30 seconds can cause more congestion than one locking 10 rows for a few milliseconds, depending on workload. Do not just count row locks; measure **lock hold time** and how many requests compete for that resource.

### 21.3. Do not wait for user input while holding locks

Do not hold an open transaction across a "click confirm" step, an OTP entry screen, or waiting for admin approval. For long-running workflows, use state machines, optimistic tokens, or leases instead of long-lived DB locks.

## 22. Deadlock: when two transactions wait on each other

A basic deadlock:

```text
Transaction A                         Transaction B
-----------------------------------------------------
Lock Account#10                       Lock Account#20
Need Lock Account#20                  Need Lock Account#10
        |                                      |
        +----------- mutual wait --------------+
```

Databases usually have deadlock detection and roll back one victim transaction. With JPA, the error may surface as a provider/JPA/Spring exception wrapped according to the environment.

### 22.1. Measures to reduce deadlocks

1. Lock rows in a **consistent order**.
2. Keep transactions short.
3. Use indexes to avoid scanning/locking too many rows.
4. Do not mix table update orders arbitrarily across workflows.
5. Avoid making external I/O calls while holding locks.
6. Move validations that do not need locks outside the transaction when safe.
7. Set bounded timeouts and retry policies.
8. Monitor lock waits and deadlock logs per the database.

### 22.2. Deadlocks can still happen despite sorting by ID

Index modifications, foreign keys, triggers, and other statements in a transaction can create wait cycles beyond the two rows you see. Lock ordering **reduces risk**; it does not make deadlocks impossible.

### 22.3. Is retrying a deadlock the same as retrying an optimistic conflict?

Both usually require a new transaction. However, the causes, retry rules, and safety of side effects differ. Do not catch every DB exception and automatically retry the entire workflow, especially when payments or emails are involved.

## 23. Lock timeout and no-wait

If one transaction holds a lock too long, another transaction should not wait indefinitely for every use case.

JPA has a lock timeout hint:

```java
InventoryItem item = em.find(
    InventoryItem.class,
    itemId,
    LockModeType.PESSIMISTIC_WRITE,
    java.util.Map.of(
        "jakarta.persistence.lock.timeout", 1500
    )
);
```

This example expresses a request for roughly a 1,500-millisecond lock wait timeout. However:

- Hint support depends on the DB/provider/driver.
- The provider may ignore or interpret it differently if the database does not support it.
- Do not treat this as an SLA that terminates queries at the exact millisecond.
- The transaction manager or JDBC statement timeout may act independently.
- The database may report lock timeouts/deadlocks using different exceptions.

### 23.1. Value 0: no-wait intent

On supported stacks, you can use:

```java
query.setHint(
    "jakarta.persistence.lock.timeout",
    0
);
```

to request no-wait lock acquisition. You must **verify on the provider/database** because hint support is not uniform everywhere.

### 23.2. Do not fall back by skipping the lock

A design flaw:

```java
try {
    return loadWithPessimisticLock();
} catch (Exception ex) {
    return loadWithoutLock();
}
```

If the invariant requires a lock, falling back to an unlocked read removes the very protection you intended to add. When a lock cannot be acquired, fail/retry/queue per policy—never silently drop concurrency control.

### 23.3. Timeouts to distinguish

- **Lock wait timeout**: waiting for a lock longer than desired.
- **Query/statement timeout**: SQL took too long.
- **Transaction timeout**: entire transaction exceeded its limit.
- **Request timeout**: HTTP/gRPC client stopped waiting.

They are not synonymous and can trigger at different layers.

## 24. PessimisticLockException and LockTimeoutException

JPA provides exceptions related to pessimistic locking:

```java
import jakarta.persistence.PessimisticLockException;
import jakarta.persistence.LockTimeoutException;
```

In principle:

- `PessimisticLockException` pertains to lock failures resulting in a transaction-level rollback under the JPA contract.
- `LockTimeoutException` applies to lock failures where only the statement is rolled back, without forcing a full-transaction rollback under the corresponding contract.

However, reporting from the database/provider/framework may involve wrappers and cause chains. In practice, applications must check the **transaction status** and exception translation before deciding to continue or retry.

### 24.1. Do not continue a transaction unconditionally

Do not:

```java
try {
    em.lock(item, LockModeType.PESSIMISTIC_WRITE);
} catch (PessimisticLockException ex) {
    // Ignore and continue transferring money.
}
```

If the transaction is already rollback-only or the invariant is no longer lock-protected, continuing work is wrong. Let the transaction roll back and return an error or retry per policy.

### 24.2. Spring may translate exceptions

With Spring ORM/Spring Data, certain JPA/provider exceptions are translated into `DataAccessException` subclasses. Do not catch only one specific class while ignoring the transaction manager layer in use.

### 24.3. Do not return "insufficient stock" when it is actually a lock timeout

A lock timeout says the operation **failed to acquire the lock**; it does not prove the database lacks inventory. The system can return a temporary/retryable error per the API contract, distinct from a business rejection due to genuinely insufficient quantity.

### 24.4. Do not overuse catching RuntimeException

`PersistenceException` can signal SQL syntax, FK, constraint, connection failure, or deadlock errors. Only retry errors permitted by policy and transaction state.

## 25. Lock scope across relationships and PessimisticLockScope

If an entity has `@OneToMany`, `@ElementCollection`, or JOIN relationships, the question is: **does locking the root lock every related row?**

Do not assume so.

JPA has a pessimistic lock scope hint, for example:

```java
Map<String, Object> hints = Map.of(
    "jakarta.persistence.lock.scope",
    PessimisticLockScope.EXTENDED
);

InventoryItem item = em.find(
    InventoryItem.class,
    itemId,
    LockModeType.PESSIMISTIC_WRITE,
    hints
);
```

`EXTENDED` expresses a request to extend lock scope per the JPA contract for applicable cases like owned join table/collection table mappings. However, **it does not mean recursively locking all associated entities in the entire object graph**.

### 25.1. Do not assume locking Order locks Customer/Lines

```text
SalesOrder (root)
  +-- Customer
  +-- OrderLine #1
  +-- OrderLine #2
```

If the business invariant must simultaneously protect:

- Order status.
- Total quantities across Lines.
- Customer credit balance.

you must identify **which records actually participate in the invariant** and design locking/atomic DML/transaction isolation accordingly. `PESSIMISTIC_WRITE` on `SalesOrder` is not a "global object graph mutex."

### 25.2. When is an aggregate root guard row needed?

One design pattern is requiring every workflow editing Lines to lock or force-increment the parent Order root first, serializing changes at the aggregate level. This is only safe if **all writers** follow the convention and the transaction spans the entire update; the `mappedBy` mapping itself does not force child writers to lock the root.

### 25.3. Avoid unintended reliance on provider extensions

Some providers offer APIs for locking associations, hints, follow-on locking, or SQL dialect-specific behaviors. If such features are needed, isolate them in an infrastructure adapter, document versions, and test against the target DB.

## 26. Locking after reading an entity may be too late

This is an anti-pattern:

```java
InventoryItem item = em.find(
    InventoryItem.class,
    itemId
);

// Read from potentially stale state.
int qty = item.getAvailableQuantity();

em.lock(
    item,
    LockModeType.PESSIMISTIC_WRITE
);

// Decide using the old qty.
if (qty >= requestedQuantity) {
    item.reserve(requestedQuantity);
}
```

Problem: `qty` was read **before acquiring the lock**. Another transaction may have committed between the two calls. Even if the lock is acquired, the local variable `qty` does not automatically update.

### 26.1. Better: acquire the lock before reading

```java
InventoryItem item = em.find(
    InventoryItem.class,
    itemId,
    LockModeType.PESSIMISTIC_WRITE
);

item.reserve(requestedQuantity);
```

### 26.2. What if the entity is already managed and potentially stale?

Consider `em.refresh(item, LockModeType.PESSIMISTIC_WRITE)` within an appropriate transaction, then make the decision. Note that `refresh` can overwrite local changes, so do not use it unconditionally.

### 26.3. @Version does not undo stale choices everywhere

If an entity has `@Version`, a stale write can be detected at flush/commit, but if you already used stale state to trigger **side effects outside the database**, the exception cannot reverse those side effects.

Hence, proper transaction boundaries and outbox/idempotency designs are needed.

## 27. Locking one row does not prevent all lost updates when other writers exist

Suppose service A locks `InventoryItem` and updates it. Meanwhile, service B uses another system or raw SQL:

```sql
UPDATE inventory_item
SET available_quantity = 100
WHERE id = 42;
```

A's database write lock may make B wait while both transactions contend on the same row, but once A commits and B proceeds, B can overwrite state with a value not based on the new decision.

**Locking only guarantees conflict ordering; it does not ensure writer B has correct business logic.**

To protect the invariant, all writers must:

- Follow the transaction/concurrency policy.
- Use expected predicates/versions when needed.
- Never blindly assign stale absolute values.
- Have appropriate database constraints.
- Never bypass authorization/validation.

### 27.1. When adding @Version helps

If B uses a managed entity with a stale version, `@Version` can detect the conflict when it attempts to write. Pessimistic locking and optimistic versioning can complement each other by use case; you do not have to choose exclusively one for the entire entity.

### 27.2. When database CHECK helps

`CHECK (available_quantity >= 0)` prevents certain invalid states even if a writer is buggy. However, it does not guarantee two transactions will not both send a "booking confirmed" notification or that total reserved counts are accurately recorded if the transaction/workflow is flawed.

## 28. Locking and batching: be careful with large lists

A job selecting 50,000 rows and locking all of them:

```java
List<InventoryItem> items = em.createQuery(
    "select i from InventoryItem i",
    InventoryItem.class
)
.setLockMode(LockModeType.PESSIMISTIC_WRITE)
.getResultList();
```

can:

- Hold a huge number of locks.
- Block other writers.
- Consume large persistence context memory.
- Prolong the transaction.
- Increase deadlock risk.
- Trigger lock escalation or DB limits in some engines.

### 28.1. Split transactions into batches

If business rules allow, process 100–500 rows per transaction, commit, and move to the next batch. Tune batch size from real measurements; there is no single number right for every system.

### 28.2. Use keyset pagination and deterministic ordering

If a job iterates through many rows, fetch by ascending ID rather than ambiguously re-querying the mutating set. When combining locks with pagination/offset, verify DB/provider semantics; a `LIMIT` on a joined query with locks is not automatically a safe scheduler.

### 28.3. Avoid holding huge entity graphs

If you only need IDs/statuses to pick a batch, a projection reduces read cost. However, to lock entities via JPA, use appropriate entity-query APIs and lock semantics; do not assume putting a lock mode on a scalar query locks rows as desired.

### 28.4. For queues, avoid processing everything in one transaction

Short claim, commit, process, and ack/retry in separate transactions is usually more sensible. That reduces lock hold times and prevents one slow worker from stalling the whole queue.

## 29. Should you use PESSIMISTIC_READ for reports?

Usually, **no** if you only need statistics.

A revenue report:

```jpql
select sum(o.totalAmount)
from SalesOrder o
where o.tenantId = :tenant
  and o.createdAt >= :start
  and o.createdAt < :end
```

should not by default try to lock every summed Order just to "stabilize the result." Needs like consistent snapshots or reconciliation require dedicated database isolation/snapshot/materialized-view/event-log strategies.

### 29.1. Point-in-time accurate reports

If financial reporting requires an unchanging snapshot, you may need:

- Read transactions with an appropriate isolation level.
- Snapshot reads/replicas or a reporting database.
- Cutoff timestamps and a "period closed" status.
- Immutable/append-only ledger tables.
- A period-finalization process with explicit locking or state transitions.

**Locking every Order for an entire period is not the best default.**

### 29.2. Do not confuse "business period lock" with a row lock

An accounting period marked `CLOSED` is business state stored in the database. A DB lock only lives within a transaction. To prevent modifications after a period closes, all writers must check or be constrained by **business state**, not rely on a row lock released yesterday.

## 30. Locking with multiple related states: choose scope explicitly

Suppose order fulfillment requires:

- Order is still `PAID`.
- `InventoryItem` is in stock.
- Customer is not blocked.
- `ShippingCapacity` has space.

Locking only Order does not protect the other rows. A workflow might need:

```text
Transaction:
  lock Order#123
  lock InventoryItem#42
  lock ShippingCapacity#2026-11-15
  validate all invariants
  apply changes
  write outbox
  commit
```

However, the more rows you lock, the higher the contention and deadlock risk.

### 30.1. Rules for choosing scope

- Only lock states that **can be contended and affect the decision**.
- Use database constraints/atomic DML for invariants expressible in SQL.
- Define a consistent lock ordering across workflows.
- Move external calls out of the transaction.
- Do not lock unrelated associations merely because they were `JOIN FETCH`ed.
- Analyze the effects of triggers, FKs, and indexes.

### 30.2. Always design the failure path

If locking `Order` succeeds but locking `InventoryItem` times out:

- Is the current transaction still valid?
- What changes are already pending?
- Must it roll back?
- Will the client retry or receive a temporary notice?
- Have any external side effects already occurred?

Proper lock design is not just the happy path—it is also the **rollback path**.

## 31. Performance: measure both wait time and lock hold cost

A service can be fast for one request yet slow under 100 concurrent requests. Locks can create a **queueing effect**: each request waits behind the previous one on the same row.

For example, if each transaction holds a lock for 100 ms and 50 requests contend for one row, **overall wait time can rise sharply** even when DB CPU is idle. Exact numbers cannot be computed from a simple multiplication because scheduling, concurrency, and DB execution vary, but this is a classic sign of hot-row contention.

### 31.1. Metrics to track

| Metric | Used to detect |
|---|---|
| Lock wait time p50/p95/p99 | How long requests wait for locks |
| Lock timeout count | How many requests failed to acquire a lock |
| Deadlock count | Whether wait cycles exist between transactions |
| Transaction duration | How long locks are held |
| DB connection pool wait | Whether lock-waiting transactions are exhausting connections |
| Retry attempts | How much load optimistic/pessimistic retries generate |
| Successful operations/sec | Useful throughput, not just raw requests |
| SQL execution time | Whether the lookup-and-lock query is slow |
| Rows examined / execution plan | Whether too much data is scanned |
| Hot keys/IDs | Whether a specific item/account/job is overly contended |

### 31.2. Reading database diagnostics

Databases provide tools to inspect locks, active transactions, wait graphs, slow queries, and deadlock logs. Use the proper tool for PostgreSQL, MySQL, Oracle, or SQL Server and check the version. Do not assume the same DMV/system views across every database.

### 31.3. Measure under realistic workloads

Test at least:

- A single request.
- Multiple requests on the **same ID**.
- Multiple requests on **different IDs**.
- Two-account contention in reverse order.
- Artificially delayed transactions.
- Timeouts/deadlocks/failures.
- Peak load close to production.

This distinguishes **concurrency bugs** from **performance bottlenecks**.

## 32. Notes on database indexes and lock footprint

Query:

```sql
SELECT *
FROM inventory_item
WHERE tenant_id = ?
  AND sku = ?
FOR UPDATE;
```

should have an appropriate index strategy if it is on a hot path. Without an index:

- The database may scan many rows.
- Lock acquisition takes longer.
- In some engines/isolation levels, the physical lock scope can be wider than expected.
- Contention becomes disproportionate to a "single-item lookup."

### 32.1. Unique index on business key

If each tenant has unique SKUs:

```sql
CREATE UNIQUE INDEX uq_item_tenant_sku
ON inventory_item(tenant_id, sku);
```

A unique index both enforces uniqueness and provides an efficient lookup path for tenant+SKU queries. However, measure its impact on INSERT/UPDATE and schema fit.

### 32.2. Do not misread EXPLAIN as an exact lock list

An execution plan shows how the DB intends to access data; exact locks depend on the engine, isolation level, and runtime. When suspecting lock contention, combine execution plans with lock diagnostics rather than looking only at estimated row counts.

## 33. When do row locks fail to solve distributed concurrency?

In multi-service systems, a database row lock only coordinates transactions **within the same database system and compatible locking mechanism**. It does not simultaneously lock:

- Requests at a payment provider.
- Messages in transit in Kafka/RabbitMQ.
- Files on object storage.
- A shipping carrier's API.
- Another database.
- A Redis cache or search system.

### 33.1. External side effects need separate protocols

A transaction holding an Order row lock cannot roll back a charge already accepted by a payment provider. You need:

- Idempotency keys.
- Transactional outbox/inbox.
- State machines.
- Compensation/sagas when needed.
- Retry policies and reconciliation.

### 33.2. Row locks do not survive past commit

You cannot acquire a DB lock when sending a message, commit, and expect the row to stay locked while a worker receives and processes the message. For long-running work, use leases/fencing tokens or durable claimed states.

### 33.3. Multiple databases do not share row locks

If Order is in database A and Inventory is in database B, locking `Order#123` does not protect `Inventory#42` on B. Cross-database consistency requires distributed transactions or eventual-consistency designs with compensation/idempotency as needed.

## 34. Concurrency testing with multiple EntityManagers

Testing that one repository calls `setLockMode` without throwing an exception **does not prove** row locks protect the invariant under concurrency. You need at least two independent transactions/persistence contexts.

### 34.1. Test objective

Fixture:

```text
InventoryItem#42
available = 5
reserved = 0
```

Two concurrent operations both try to `reserve(4)`.

Acceptable outcomes:

- One operation succeeds.
- The other fails due to insufficient quantity or receives a retryable error per policy.
- Final database inventory is non-negative.
- Committed reservations total accurately.
- Never two "successes" when stock suffices for only one.

### 34.2. Coordinating two transactions

A test scenario:

```text
Thread A                          Thread B
----------------------------------------------------------------
create EntityManager A           create EntityManager B
txA.begin()                      txB.begin()

A lock Item#42
A reads quantity=5

                                 B attempts lock Item#42
                                 -> waits or times out

A reserve(4)
A commit()

                                 B acquires lock after A (if waiting)
                                 B reads quantity=1
                                 B reserve(4) -> insufficient
                                 B rollback/no-op commit
----------------------------------------------------------------
Verify with EntityManager C:
quantity=1; reserved=4
```

### 34.3. JUnit pseudocode with executor

```java
ExecutorService pool =
    Executors.newFixedThreadPool(2);

CountDownLatch aHasLock =
    new CountDownLatch(1);

CountDownLatch releaseA =
    new CountDownLatch(1);

Future<?> first = pool.submit(() -> {
    EntityManager a = emf.createEntityManager();
    EntityTransaction tx = a.getTransaction();

    try {
        tx.begin();

        InventoryItem item = a.find(
            InventoryItem.class,
            42L,
            LockModeType.PESSIMISTIC_WRITE
        );

        aHasLock.countDown();

        if (!releaseA.await(10, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Test gate timeout");
        }

        item.reserve(4);
        tx.commit();
    } catch (Exception ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw new RuntimeException(ex);
    } finally {
        a.close();
    }
});

Future<?> second = pool.submit(() -> {
    EntityManager b = emf.createEntityManager();
    EntityTransaction tx = b.getTransaction();

    try {
        if (!aHasLock.await(10, TimeUnit.SECONDS)) {
            throw new IllegalStateException("A did not lock");
        }

        tx.begin();

        InventoryItem item = b.find(
            InventoryItem.class,
            42L,
            LockModeType.PESSIMISTIC_WRITE
        );

        // If no timeout, B only reads after A releases lock.
        // Expected per test setup: availableQuantity = 1.
        assertEquals(1, item.getAvailableQuantity());

        tx.commit();
    } catch (Exception ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw new RuntimeException(ex);
    } finally {
        b.close();
    }
});

// Give B a chance to proceed to the lock call in the test environment.
// Rigorous tests need separate DB barriers/instrumentation,
// not relying on Thread.sleep as absolute proof.
releaseA.countDown();

first.get();
second.get();

pool.shutdown();
```

This is **instructional testing pseudocode**, not a complete synchronization test: calling `releaseA.countDown()` immediately after submit does not guarantee B actually waited on the DB lock. A definitive integration test needs additional synchronization/instrumentation, bounded timeouts, and assertions on lock wait/serialization tailored to the target database. Do not use this snippet to claim you proved B was blocked under all schedules.

### 34.4. Testing timeout/no-wait behavior

To test lock timeouts:

1. A acquires the lock and holds the transaction.
2. B attempts to acquire the lock with a configured short timeout/no-wait.
3. Verify B neither reads nor updates unauthorized state.
4. Record the exception/cause chain for the target provider.
5. Roll back/commit A properly, ensuring the test does not hang.

If the provider ignores the hint, the test should detect and report it rather than silently passing.

### 34.5. Testing deadlocks

With two Accounts, have A lock #10 then #20, and B lock #20 then #10 to simulate a deadlock (each with an independent worker/EntityManager), setting timeouts so the test does not hang. Then switch the code to ID ordering and compare deadlock rates under the test workload.

### 34.6. Read post-commit state with a fresh context

Do not use a managed instance from a failed transaction to verify final DB state. Use a fresh EntityManager/transaction and assertions after the threads finish.

### 34.7. Do not run tests solely on an in-memory DB

H2 or an in-memory database can differ from production in lock modes, timeouts, isolation, range locks, and deadlocks. Important tests should run on the target database/provider/version, for instance using Testcontainers if infrastructure permits.

**Test examples in this document are learning guides; no tests, Gradle builds, or Content QA were executed while authoring this Markdown.**

## 35. Anti-pattern: locking without a transaction boundary

Wrong:

```java
public InventoryItem getForUpdate(long id) {
    return em.find(
        InventoryItem.class,
        id,
        LockModeType.PESSIMISTIC_WRITE
    );
}
```

and the service calls:

```java
InventoryItem item = repository.getForUpdate(id);
// Assumes the lock stays alive across arbitrary steps.
callRemoteService();
item.reserve(4);
```

If `getForUpdate` is not inside a shared write transaction, locking may fail immediately or be released after a short transaction. Returning a Java object does not keep the database lock alive.

**Solution:** Put the entire **lock acquisition → decision read → DB write** sequence inside an explicit, short transaction boundary with a rollback policy.

## 36. Anti-pattern: locking one row while updating unprotected rows

Suppose a service locks `Order` to check whether quota suffices, while the quota lives in another `ShippingCapacity` row.

```text
lock Order#123
read ShippingCapacity#7 (unlocked)
if remaining > 0:
    insert shipping allocation
```

Two transactions lock **two different Orders**, so they do not contend on Order, yet both read `ShippingCapacity#7` and allocate beyond quota.

Locking Order here **does not protect the quota invariant**. You need a lock or atomic update on the resource actually representing capacity, or a different constraint/isolation level.

## 37. Anti-pattern: using PESSIMISTIC_WRITE on every SELECT

If a repository automatically locks all entity reads:

```java
em.createQuery("select p from Product p", Product.class)
  .setLockMode(LockModeType.PESSIMISTIC_WRITE)
  .getResultList();
```

then even read-only product listing pages create lock pressure. With thousands of users, this causes needless congestion.

Only add locks to **specific use cases that have invariants needing protection**, never to a base repository method just to "play it safe."

## 38. Anti-pattern: assuming locks solve duplicate requests

Receiving the same money transfer command twice:

```text
Request 1: transfer 100 from A to B
Request 2: transfer 100 from A to B (retry of request 1)
```

If both go through the same row locks:

- Request 1 completes.
- Request 2 waits, still sees sufficient balance, and transfers another 100.

Locks guarantee execution ordering; they do not define "the same business operation." You need an **idempotency key**, unique operation ID, or ledger state to detect duplicate requests.

## 39. Anti-pattern: treating timeout as a consistency guarantee

A request fails to acquire a lock within 100 ms. Instead of returning a retryable error, the code drops the lock and executes an unpredicated UPDATE.

That breaks the concurrency contract. Timeout is only a **wait policy**, not an exemption from invariant checks. If a required lock cannot be obtained, the transaction must fail or retry per policy.

## 40. Common mistakes when deciding to lock

### 40.1. Locking before identifying the invariant
Not knowing what is being protected; leads to unnecessary locks and higher latency.

### 40.2. Locking after deciding from stale data
Values read before locking can be stale; check under the lock or use versioning/atomic predicates.

### 40.3. Holding locks over HTTP/payment/email
Prolongs transactions and creates non-rollbackable side effects.

### 40.4. Locking root and assuming all associations are safe
There is no guarantee the entire graph is locked; define scope explicitly.

### 40.5. Locking a non-existent row to prevent INSERT
Not portable; UNIQUE constraints or atomic inserts are usually right.

### 40.6. Ignoring concurrency of raw SQL writers
A writer ignoring business/version rules can still overwrite state after waiting for the lock.

### 40.7. Using PESSIMISTIC_READ like PESSIMISTIC_WRITE
Lock strengths vary by DB. When modifying a row, choose the mode intended for writes.

### 40.8. Thinking PESSIMISTIC_WRITE blocks all SELECTs
MVCC/read isolation can allow non-locking readers to read old snapshots.

### 40.9. Scalar query results + lock mode
Do not assume `COUNT`/DTO/arbitrary native queries lock rows per JPA entity semantics.

### 40.10. Missing a valid transaction
May throw `TransactionRequiredException`, or the lock won't span the business workflow.

### 40.11. Sharing one EntityManager across threads
No thread-safety contract; each worker/transaction needs its own persistence context.

### 40.12. Setting lock timeout without testing the provider
Hints may be ignored, causing requests to wait longer than expected.

### 40.13. Catching PessimisticLockException and continuing
The transaction may be rollback-only; invariants are no longer protected.

### 40.14. Catching all exceptions and reporting "out of stock"
Masks deadlocks/timeouts/SQL errors as the wrong business outcome.

### 40.15. Not ordering multi-row locks
Easily causes deadlocks when workflows lock resources in opposite orders.

### 40.16. Unverified pagination/ORDER BY on locking queries
Queries may be restricted by the DB/provider, or multiple workers may fight over the first row.

### 40.17. Treating SKIP LOCKED as a default standard JPA feature
It depends on DB/provider/version; isolate and test it.

### 40.18. Assuming SKIP LOCKED guarantees fairness
Locked jobs may be skipped repeatedly; add leases, retries, and monitoring.

### 40.19. Holding locks on millions of rows in one batch
Can exhaust connections, memory, trigger lock escalation, and cause timeouts.

### 40.20. Missing indexes on locking predicates
Wide scans increase lock duration and physical lock scope.

### 40.21. Relying on a SELECT COUNT after locking a single row
Counting across other rows has phantom/concurrency issues; a guard row must represent the invariant.

### 40.22. Treating @Version as replacing all pessimistic policies or vice versa
The two mechanisms resolve conflicts differently; choose based on workload.

### 40.23. Thinking PESSIMISTIC_FORCE_INCREMENT locks all children
Force increment affects the version of the requested entity, not recursively protecting all relationships.

### 40.24. Retrying inside a rollback-only transaction
Start a new transaction/context and re-evaluate business state.

### 40.25. Retrying an entire payment workflow infinitely
Risks double-charges and retry storms; require idempotency and bounds.

### 40.26. Measuring only SQL statement counts
A locking SELECT can be one SQL statement yet wait a long time; measure lock waits/p99 latency.

### 40.27. Testing only a single request or single EntityManager
Does not prove correctness under concurrency.

### 40.28. Testing only on H2 and assuming production locking is identical
Isolation and lock semantics differ across DB/driver/provider.

### 40.29. Locking by ID while forgetting tenant
Does not provide authorization; enforce security scopes.

### 40.30. Treating a lock as long-term business state
Locks vanish when the transaction ends; use durable states like `RESERVED`/`RUNNING`/`CLOSED`.

---

## 41. Comparison table of data protection options

| Problem | Preferred first consideration | Why |
|---|---|---|
| Create customer with unique email | UNIQUE constraint | Protects concurrent inserts directly at the DB |
| Edit a product via form, rare conflicts | `@Version`/If-Match | Does not hold locks across user editing time |
| Simple inventory decrement when stock suffices | Atomic conditional UPDATE | Single statement performs check and update |
| Inventory reservation with multiple validations/DB writes | `PESSIMISTIC_WRITE` or more atomic design | Keeps state stable within the transaction |
| Transfer between two accounts | Lock right accounts in order + transaction/ledger | Reduces race/lost update and protects atomic transfer |
| Claim multiple jobs | Atomic claim/DB-specific `SKIP LOCKED` + lease | Optimizes worker contention and recovery |
| Count registrations to enforce quota | Counter row/constraint/`SERIALIZABLE` | Locking an arbitrary row does not protect the predicate |
| Read reports | Snapshot/isolation/projection | Avoids blocking writers unnecessarily |
| Ensure an external payment charges only once | Idempotency key + workflow state | DB row locks cannot hold across payment providers |
| Multiple transactions cooperating via aggregate root | Root lock/version strategy | Only correct if all writers comply |
| Hot counter updated very frequently | Atomic update/partitioning; benchmark | A long lock can become a bottleneck |
| Closing an accounting period | Business state + transaction/constraint | Locks only exist inside transactions; `CLOSED` state must be durable |

## 42. Guided practice exercises

### Exercise 1 — Need to lock when reading a list?
An endpoint only returns 20 product names without writing to the DB.

**Hint:** Usually no pessimistic lock needed; use a query/DTO projection and appropriate read isolation.

### Exercise 2 — Two users reserving stock simultaneously
Item has 5 left; two requests want to reserve 4.

**Hint:** Concurrency control is needed. Use `PESSIMISTIC_WRITE` before check/modify or an atomic conditional UPDATE.

### Exercise 3 — Lock before or after?
Code reads `quantity=5`, then acquires a lock and decides to `reserve(4)`.

**Hint:** Decision was based on stale state. Lock first and re-read under the lock, or use an atomic predicate/version strategy.

### Exercise 4 — Using EntityManager.find
Write the statement to find Item#42 and request a write lock.

```java
InventoryItem item = em.find(
    InventoryItem.class,
    42L,
    LockModeType.PESSIMISTIC_WRITE
);
```

### Exercise 5 — Using JPQL setLockMode
Lock `InventoryItem` by id and authorized tenant.

```java
InventoryItem item = em.createQuery(
    """
    select i from InventoryItem i
    where i.id = :id and i.tenantId = :tenant
    """,
    InventoryItem.class
)
.setParameter("id", id)
.setParameter("tenant", authorizedTenantId)
.setLockMode(LockModeType.PESSIMISTIC_WRITE)
.getSingleResult();
```

### Exercise 6 — Transactions
A repository method locks, but checking/writing happens in another transaction.

**Hint:** Not protected. Locking and writes must share an appropriate transaction boundary.

### Exercise 7 — Choosing a mode
Need read-modify-write on an Account.

**Hint:** `PESSIMISTIC_WRITE` expresses intent more clearly than `PESSIMISTIC_READ`.

### Exercise 8 — Shared vs exclusive
Does `PESSIMISTIC_READ` always emit the same shared SQL lock on every DB?

**Answer:** No. The provider may use another mechanism or a stronger lock depending on DB capabilities.

### Exercise 9 — Force increment
Want to lock the Order root and force a version bump.

**Hint:** `PESSIMISTIC_FORCE_INCREMENT` when an appropriate version mapping exists.

### Exercise 10 — Locking multiple accounts
A transfers from #10 to #20, B from #20 to #10.

**Hint:** Lock in ascending ID order to reduce deadlock risk.

### Exercise 11 — Deadlock
Two transactions each hold one lock and wait for the other.

**Hint:** The database may roll back one transaction; retry in a new transaction, checking side effects.

### Exercise 12 — UNIQUE email
Two transactions concurrently INSERT the same new email.

**Hint:** UNIQUE constraint, rather than "locking a non-existent row" with an arbitrary SELECT.

### Exercise 13 — Quota
The system checks `COUNT(reservation) < 100` then INSERTs.

**Hint:** Protect the set/quota with a counter row, constraint, or appropriate isolation; locking one reservation row is not enough.

### Exercise 14 — Atomic conditional update
Write SQL to decrement stock when quantity suffices.

```sql
UPDATE inventory_item
SET available_quantity = available_quantity - :q
WHERE id = :id
  AND available_quantity >= :q;
```

**Hint:** This is conceptual SQL; actual named parameter syntax and binding depend on JPA/provider if run as native SQL. Use positional binds or JPQL per supported contract.

### Exercise 15 — Should you lock before the UPDATE in Exercise 14?
**Hint:** Usually no explicit SELECT lock is needed if an atomic UPDATE fully enforces the invariant.

### Exercise 16 — Long transaction
A service holds a lock and waits 10 seconds for a payment gateway.

**Hint:** Redesign: short transaction, outbox/idempotency, and a stateful workflow.

### Exercise 17 — Lock timeout
A transaction fails to acquire a lock within the expected time.

**Hint:** Report retryable/timeout per policy, rather than turning it into "out of stock" or dropping the lock.

### Exercise 18 — LockTimeoutException
**Question:** Is the entire transaction guaranteed to have rolled back?

**Hint:** Distinguish `LockTimeoutException` and `PessimisticLockException` per the JPA contract; check transaction/framework state.

### Exercise 19 — No-wait
Want to fail fast if the row is locked.

**Hint:** Try `jakarta.persistence.lock.timeout` = 0 on a supporting stack; must test provider/DB.

### Exercise 20 — SKIP LOCKED
Want multiple workers to pick different READY jobs.

**Hint:** Use a DB/provider adapter supporting `SKIP LOCKED` or an atomic claim; do not assume this is portable JPA behavior.

### Exercise 21 — Long job
A worker needs to process a 20-minute video.

**Hint:** Do not hold a DB lock for 20 minutes; short claim, lease/fencing, process, ack/retry.

### Exercise 22 — Exactly once
A job was locked and claimed once, but the worker crashed after calling an external API.

**Hint:** Locks do not resolve duplicate effects; idempotency/recovery is needed.

### Exercise 23 — Parent and children
Lock `SalesOrder`, while `InventoryItem` is a different row.

**Hint:** Do not assume Inventory is locked. Choose the right resource to protect.

### Exercise 24 — First-level cache
Loaded a stale Item first, then called `em.lock(item, PESSIMISTIC_WRITE)`.

**Hint:** Locking does not necessarily refresh the object; consider `refresh(item, lockMode)` when needed and understand its impact on local changes.

### Exercise 25 — MVCC
A holds a write lock on Item#42. B runs a non-locking SELECT on the same Item.

**Question:** Is B always blocked?

**Answer:** No; many MVCC DBs allow reading the committed version.

### Exercise 26 — Index
A locking query filters by `tenant_id, sku` without an index.

**Hint:** Inspect the execution plan and composite index, which can reduce scan/lock contention.

### Exercise 27 — Batch of 100,000 rows
One transaction locks and updates all of them.

**Hint:** Consider chunking/partitioning and short transactions if business rules allow.

### Exercise 28 — Testing with two EntityManagers
**Requirement:** Design a test where A holds `PESSIMISTIC_WRITE` and B attempts to acquire the lock.

**Hint:** Two EntityManagers, two transactions/threads, synchronization with timeouts, verify DB state after commit.

### Exercise 29 — Tenant
An account ID belongs to another tenant; `find(id, lockMode)` returns the entity.

**Hint:** Locking does not replace authorization. Scope tenant and check permissions per security policy.

### Exercise 30 — Isolation
How do `READ COMMITTED` and `SERIALIZABLE` differ for a quota/count predicate?

**Hint:** `SERIALIZABLE` can detect serialization anomalies and require retries; row-locking one item does not prevent phantom inserts.

### Exercise 31 — PESSIMISTIC_FORCE_INCREMENT
**Question:** Does it automatically lock all OrderLines?

**Hint:** No. It requests locking/versioning on the specified entity; graph scope must be designed separately.

### Exercise 32 — Retry
A transaction times out due to lock contention.

**Hint:** If retrying, use a new transaction, reload/re-evaluate state, cap attempts; do not arbitrarily retry external payments.

### Exercise 33 — Reading fresh state
A reserves successfully; after acquiring the lock, B still uses the `qty` variable read before waiting.

**Hint:** Wrong; B must rely on state obtained after the lock is acquired, via appropriate query/refresh/context.

### Exercise 34 — Is the lock scope right?
Two different Orders concurrently consume the same `ShippingCapacity` row.

**Hint:** Locking separate Orders does not serialize capacity. Lock/atomically update the capacity resource itself.

### Exercise 35 — Metrics
After deploying `PESSIMISTIC_WRITE`, request throughput drops while errors decrease.

**Hint:** Measure lock wait p95/p99, hot IDs, transaction duration, connection pool, useful operations/sec; evaluate atomic DML/optimistic alternatives.

### Exercise 36 — API response
Should a lock timeout and "insufficient stock" return the same business code?

**Hint:** Not by default. One is temporary infrastructure/concurrency; the other is business state, requiring distinct error policies.

## 43. Decision workflow for using row locks

```text
                  Need to write data?
                     /       \
                   No         Yes
                    |          |
                    v          v
           Appropriate      Contended invariant?
           read/snapshot       /          \
                             No           Yes
                              |            |
                              v            v
                        No lock needed   Is Atomic DML/UNIQUE/
                                         CHECK sufficient?
                                            /        \
                                          Yes         No
                                           |           |
                                           v           v
                                      Use DML/     Conflicts rare?
                                      constraint     /       \
                                                   Yes        No
                                                    |          |
                                                    v          v
                                                @Version   Consider
                                                + retry    PESSIMISTIC_WRITE
                                                              |
                                                              v
                                                    Identify exact rows
                                                    and lock order
                                                              |
                                                              v
                                                    Short transaction:
                                                    lock -> validate
                                                    -> update -> commit
                                                              |
                                                              v
                                                    Test concurrency,
                                                    timeouts, deadlocks,
                                                    performance
```

A practical decision checklist:

- [ ] Stated the specific invariant needing protection.
- [ ] Identified all rows/tables that could alter the invariant.
- [ ] Considered `UNIQUE`, `FK`, `CHECK`, atomic `UPDATE`/`DELETE`, or upsert.
- [ ] Evaluated optimistic `@Version` and actual conflict rate.
- [ ] If using locks, lock **before** making state-based decisions.
- [ ] Defined a clear and short transaction boundary.
- [ ] No locks held across user interaction or external APIs.
- [ ] Fixed lock ordering when multiple resources are involved.
- [ ] Appropriate indexes for lock lookups.
- [ ] Policies for timeout, deadlock, rollback, and retry.
- [ ] Proper tenant security and authorization.
- [ ] All significant writers obey the same concurrency contract.
- [ ] Tests with multiple EntityManagers/transactions on the target database.
- [ ] Monitoring for lock waits, deadlocks, hot rows, and transaction duration.
- [ ] Not using DB locks as idempotency keys or long-term leases.
- [ ] Handled multi-row/non-existent-range invariants properly.

## 44. Summary

Key principles to remember:

1. **Pessimistic locking fits when a transaction must protect a read–check–write decision against concurrent writers**, especially when multiple steps depend on mutable state.
2. **Not every race condition requires `SELECT FOR UPDATE`.** An atomic conditional `UPDATE` or database constraint is often simpler and strong enough for some problems.
3. **`PESSIMISTIC_WRITE` is the explicit JPA option for read-modify-write**, inside a write transaction and on the properly identified entity.
4. **`PESSIMISTIC_READ` and `PESSIMISTIC_FORCE_INCREMENT` serve different purposes** and should not be used interchangeably just because their names look similar.
5. **Acquire locks before relying on state**, rather than deciding from an old snapshot and locking afterward.
6. **Row locks live only within a transaction**; they cannot be held while a user fills out a form, after commit, or across external systems.
7. **Lock scope must match the invariant.** Locking Order does not automatically lock Inventory or every OrderLine; locking existing rows does not protect against future inserts.
8. **Avoid long transactions, add appropriate indexes, and lock multiple rows in a consistent order** to reduce contention and deadlocks.
9. **Timeouts and deadlocks are failure modes to handle**, not reasons to drop locks or keep writing in a rollback-only transaction.
10. **`@Version` is usually better when conflicts are rare**, whereas pessimistic locks fit when many writers contend on a resource and retries are too costly.
11. **Claiming a job under a lock does not guarantee exactly-once side effects**; leases, fencing, idempotency, and recovery workflows are still needed.
12. **Locks do not replace security, transaction isolation, `UNIQUE`/`FK`/`CHECK`, auditing, or long-term business state**.
13. **Evaluating locking requires concurrent integration tests on a real DB/provider** along with metrics for lock waits, latency, and throughput under load.

**Conclusion:** You need to lock a database record when **allowing two transactions to proceed concurrently on a state can produce an invalid decision**, and when serializing access via locks in a short transaction is a clear, verifiable way to protect that rule. In JPA, `PESSIMISTIC_WRITE` provides a standard API to express that intent; still, choosing well requires understanding database isolation, row scope, transaction boundaries, and lock wait costs. Lock **at the right time, on the right record, and for a short duration**, while preferring atomic DML, versioning, and database constraints whenever they solve the problem more simply.
