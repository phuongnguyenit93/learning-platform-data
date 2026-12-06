# Bulk Updates with JPQL UPDATE in JPA

In many relational data systems, applications often need to modify **multiple records at once** under a common condition. For example: expiring thousands of unpaid purchase orders, locking overdue accounts, transitioning the status of a group of processing tickets, adjusting a fee rate, or marking notifications as read.

The first approach that comes to mind is loading all entities with JPA, iterating over each object, and calling a setter:

~~~java
List<PurchaseOrder> orders = em.createQuery(
        "SELECT o FROM PurchaseOrder o " +
        "WHERE o.status = :status AND o.expiresAt < :now",
        PurchaseOrder.class
    )
    .setParameter("status", OrderStatus.PENDING)
    .setParameter("now", now)
    .getResultList();

for (PurchaseOrder order : orders) {
    order.expire();
}
~~~

This approach has the advantage that each entity is managed by the persistence context, entity lifecycle, and dirty checking. However, if there are hundreds of thousands of records, loading entities, holding them in memory, and generating many UPDATE statements can consume significant resources.

**JPQL bulk UPDATE** allows describing a modification directly on the set of entities matching a condition, **without loading individual entities into Java to modify them**:

~~~java
int affected = em.createQuery(
        "UPDATE PurchaseOrder o " +
        "SET o.status = :expired " +
        "WHERE o.status = :pending " +
        "AND o.expiresAt < :now"
    )
    .setParameter("expired", OrderStatus.EXPIRED)
    .setParameter("pending", OrderStatus.PENDING)
    .setParameter("now", now)
    .executeUpdate();
~~~

The statement above expresses a bulk update operation at the entity level. The JPA provider translates it into SQL appropriate for the mapping and database. It is a powerful tool, but it also comes with important trade-offs:

- **It does not go through setters or lifecycle callbacks of individual entities** in the way modifying managed entities does.
- **It does not automatically synchronize the state of entities already in the persistence context.**
- **It does not automatically apply optimistic-lock version checks like normal entity updates.**
- **It must still run inside a transaction and obey database constraints.**
- **The return count from `executeUpdate()` is the number of affected entities under JPA semantics**, which must not be confused with a guarantee of the number of physical SQL statements or rows across all tables when inheritance is used.

This lesson focuses on **when to use JPQL bulk UPDATE, how to write it safely, how to interpret the result accurately, how to coordinate transactions and the persistence context, how to protect concurrent data, and how to test the resulting risks**.

## 1. Illustrative Problem: Expiring Pending Payment Orders

Suppose a sales system has purchase orders in the following statuses:

~~~text
PENDING   - Awaiting payment
PAID      - Paid
EXPIRED   - Payment window expired
CANCELLED - Cancelled
~~~

The system runs a scheduled job to transition **PENDING** orders that have passed their deadline to **EXPIRED**.

Sample data:

| ID | Tenant | Status | Expires At | Result after job at 10:00 |
|---:|---:|---|---|---|
| 101 | 7 | PENDING | 09:30 | EXPIRED |
| 102 | 7 | PENDING | 11:00 | Remain PENDING |
| 103 | 7 | PAID | 09:00 | Remain PAID |
| 104 | 7 | CANCELLED | 08:00 | Remain CANCELLED |
| 105 | 8 | PENDING | 09:00 | Unchanged if the job only processes tenant 7 |

From the requirement above, there are at least four business conditions:

1. Only update entities belonging to the **authorized tenant**.
2. Only update orders currently in **PENDING**.
3. Only update orders with `expiresAt < now`.
4. Do not modify orders that are already **PAID**, even if the expiration time has passed.

This is a suitable use case for bulk UPDATE because many rows receive the same simple transformation, without requiring loading objects to invoke per-order business methods.

### 1.1. Conceptual SQL Equivalent

~~~sql
UPDATE purchase_order
SET status = 'EXPIRED'
WHERE tenant_id = 7
  AND status = 'PENDING'
  AND expires_at < :now;
~~~

JPQL is written using **Java entities and fields**:

~~~jpql
UPDATE PurchaseOrder o
SET o.status = :expired
WHERE o.tenantId = :tenantId
  AND o.status = :pending
  AND o.expiresAt < :now
~~~

The JPQL query does not use the table name `purchase_order` or column names `tenant_id` or `expires_at`; the provider translates the entity mapping into the appropriate SQL.

## 2. Example Entity Mapping and Schema

To keep the examples consistent, assume a `PurchaseOrder` entity.

~~~java
package com.example.shop.domain;

public enum OrderStatus {
    PENDING,
    PAID,
    EXPIRED,
    CANCELLED
}
~~~

Entity:

~~~java
package com.example.shop.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

import java.math.BigDecimal;
import java.time.Instant;

@Entity
@Table(name = "purchase_order")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    @Column(name = "version", nullable = false)
    private long version;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(name = "order_number", nullable = false, unique = true)
    private String orderNumber;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 20)
    private OrderStatus status;

    @Column(name = "expires_at", nullable = false)
    private Instant expiresAt;

    @Column(name = "updated_at", nullable = false)
    private Instant updatedAt;

    @Column(name = "total_amount", nullable = false,
            precision = 14, scale = 2)
    private BigDecimal totalAmount;

    @Column(name = "retry_count", nullable = false)
    private int retryCount;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    protected PurchaseOrder() {
    }

    public Long getId() {
        return id;
    }

    public OrderStatus getStatus() {
        return status;
    }

    public long getVersion() {
        return version;
    }

    public Instant getUpdatedAt() {
        return updatedAt;
    }

    public void expire(Instant now) {
        if (status != OrderStatus.PENDING) {
            throw new IllegalStateException(
                "Only pending orders can expire"
            );
        }
        if (!expiresAt.isBefore(now)) {
            throw new IllegalStateException(
                "Order has not expired"
            );
        }
        status = OrderStatus.EXPIRED;
        updatedAt = now;
    }
}
~~~

Assume `Customer` is a separately mapped entity. The `@Version` field is included to compare optimistic locking between regular updates and bulk UPDATE.

Illustrative PostgreSQL DDL:

~~~sql
CREATE TABLE purchase_order (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    version BIGINT NOT NULL DEFAULT 0,
    tenant_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL REFERENCES customer(id),
    order_number VARCHAR(40) NOT NULL UNIQUE,
    status VARCHAR(20) NOT NULL,
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
    total_amount NUMERIC(14, 2) NOT NULL,
    retry_count INTEGER NOT NULL DEFAULT 0,
    CONSTRAINT ck_nonnegative_total CHECK (total_amount >= 0),
    CONSTRAINT ck_nonnegative_retry CHECK (retry_count >= 0)
);

CREATE INDEX idx_order_expiration
ON purchase_order(
    tenant_id,
    status,
    expires_at
);
~~~

The DDL and code are for instructional purposes only. A real application needs migrations, the `Customer` entity, versioning rules, auditing, and time handling suitable for the DB/provider.

## 3. Basic Syntax of JPQL UPDATE

A typical JPQL bulk UPDATE has the structure:

~~~jpql
UPDATE EntityName alias
SET alias.field1 = expression1,
    alias.field2 = expression2
WHERE condition
~~~

Example:

~~~jpql
UPDATE PurchaseOrder o
SET o.status = :newStatus,
    o.updatedAt = :changedAt
WHERE o.status = :oldStatus
  AND o.expiresAt < :cutoff
~~~

Meaning:

- `UPDATE PurchaseOrder`: updates the set of entities belonging to the abstract schema type `PurchaseOrder`.
- `o`: identification variable/alias used in JPQL.
- `SET`: assigns updatable attributes.
- `:newStatus`, `:changedAt`, `:oldStatus`, `:cutoff`: named parameters.
- `WHERE`: restricts the objects to be updated.

### 3.1. Do Not Use SQL Table or Column Names in JPQL

Incorrect if the entity is named `PurchaseOrder`:

~~~jpql
UPDATE purchase_order
SET status = 'EXPIRED'
WHERE expires_at < :now
~~~

This is schema-level SQL style, not standard JPQL. JPQL must use:

~~~jpql
UPDATE PurchaseOrder o
SET o.status = :expired
WHERE o.expiresAt < :now
~~~

If you want to write using table/column names, use `createNativeQuery(...)` instead of `createQuery(...)`.

### 3.2. One Bulk UPDATE Targets One Entity Type

JPQL UPDATE modifies entities belonging to a single abstract schema type per statement. It does not have syntax to update multiple independent root entities as some SQL dialects support.

If the domain needs to update `PurchaseOrder` and `Inventory` in the same use case, it may require **two operations** in the **same transaction**, along with appropriate concurrency/constraint design. Do not turn two tables into an imaginary single JPQL UPDATE.

### 3.3. WHERE Is Syntactically Optional, but Dangerous If Omitted Accidentally

The statement:

~~~jpql
UPDATE PurchaseOrder o
SET o.status = :newStatus
~~~

can update **every PurchaseOrder** within the entity type scope. This is only valid when the business logic genuinely intends to modify the entire set.

For ordinary jobs or APIs, treat a clearly scoped `WHERE` clause as a mandatory part of the design. Especially in multi-tenant systems, missing `tenantId` can cause severe incidents.

## 4. Creating and Executing a Bulk UPDATE with EntityManager

Complete code for the order expiration function:

~~~java
public int expirePendingOrders(
        EntityManager em,
        long tenantId,
        Instant now) {

    String jpql = """
        UPDATE PurchaseOrder o
        SET o.status = :expired,
            o.updatedAt = :changedAt
        WHERE o.tenantId = :tenantId
          AND o.status = :pending
          AND o.expiresAt < :now
        """;

    Query query = em.createQuery(jpql);

    query.setParameter(
        "expired", OrderStatus.EXPIRED
    );
    query.setParameter(
        "changedAt", now
    );
    query.setParameter(
        "tenantId", tenantId
    );
    query.setParameter(
        "pending", OrderStatus.PENDING
    );
    query.setParameter(
        "now", now
    );

    return query.executeUpdate();
}
~~~

Here:

1. `EntityManager.createQuery(...)` creates a **JPQL** query.
2. `Query.setParameter(...)` binds the values.
3. `executeUpdate()` executes the JPQL bulk UPDATE.
4. The result is an integer representing the **number of updated entities** under JPA semantics.
5. The transaction owner is responsible for committing or rolling back.

If the application uses a Java version without text blocks, string concatenation can be used as in the other examples; that is not a JPA difference.

### 4.1. Why Use Named Parameters?

With JPQL, named parameters are supported by the JPA standard:

~~~java
query.setParameter("pending", OrderStatus.PENDING);
~~~

This approach is readable and reduces the risk of swapping parameter order in long queries.

JPQL positional parameters can also be used:

~~~jpql
UPDATE PurchaseOrder o
SET o.status = ?1
WHERE o.status = ?2
~~~

and:

~~~java
query.setParameter(1, OrderStatus.EXPIRED);
query.setParameter(2, OrderStatus.PENDING);
~~~

However, for bulk UPDATE statements with multiple conditions, named parameters usually express intent more clearly.

### 4.2. Do Not Call `getResultList()`

Incorrect:

~~~java
query.getResultList();
~~~

for an UPDATE query. Bulk DML does not return a list of modified entities through that call.

Correct:

~~~java
int affected = query.executeUpdate();
~~~

If the application needs the list of modified IDs, standard JPQL bulk UPDATE does not provide a portable equivalent to `UPDATE ... RETURNING` found in some databases. You must design a different flow or use verified native SQL/provider-specific features.

## 5. What Does `executeUpdate()` Return?

According to the JPA API, `Query.executeUpdate()` applies to update/delete statements and returns the **number of entities updated or deleted** under query semantics.

Example:

~~~java
int affected = em.createQuery(
        "UPDATE PurchaseOrder o " +
        "SET o.status = :expired " +
        "WHERE o.status = :pending " +
        "AND o.expiresAt < :now"
    )
    .setParameter("expired", OrderStatus.EXPIRED)
    .setParameter("pending", OrderStatus.PENDING)
    .setParameter("now", now)
    .executeUpdate();
~~~

Interpretation:

| Value | Meaning |
|---|---|
| `0` | No entities matched the update operation according to the execution result |
| `1` | One entity was updated |
| `27` | Twenty-seven entities were updated |
| `n > 0` | Objects were affected, though this does not yet prove the transaction has committed |

### 5.1. `affected = 0` Is Not Always an Error

In a scheduled job, having no expired orders can be completely normal:

~~~java
int expired = expirePendingOrders(
    em, tenantId, now
);

if (expired == 0) {
    // No eligible orders to transition status.
}
~~~

However, in an operation modifying a specific Order, `0` may mean the ID does not exist, the status is wrong, the tenant is wrong, or another transaction already updated the entity. You must understand the use case before classifying it as an error.

### 5.2. Do Not Confuse Entity Count with Physical SQL Count

With entity inheritance mapped across multiple tables, the provider may need multiple physical SQL statements. The return value of `executeUpdate()` under JPA semantics is the number of affected **entities**, not a guarantee that the system sends only one SQL statement across all mapping types.

For a simple single-table mapping, there is usually one `UPDATE purchase_order ...` statement. Still, applications should not depend on the number of SQL statements without observing the actual provider behavior.

### 5.3. An Update Is Not a SELECT of Affected Entities

A result of `27` does not carry the 27 Order IDs or objects. If you need per-Order auditing, per-Order event notifications, or different business rules per object, bulk UPDATE alone may not meet the requirement.

## 6. Transactions Are Mandatory

Bulk UPDATE modifies the database, so it must be executed inside an appropriate transaction.

Resource-local JPA example:

~~~java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    int changed = expirePendingOrders(
        em,
        tenantId,
        Instant.now()
    );

    tx.commit();

    System.out.println("Expired orders: " + changed);

} catch (RuntimeException error) {
    if (tx.isActive()) {
        try {
            tx.rollback();
        } catch (RuntimeException rollbackError) {
            error.addSuppressed(rollbackError);
        }
    }
    throw error;
} finally {
    em.close();
}
~~~

**Note:** This pattern is for a `RESOURCE_LOCAL` persistence unit. With JTA/container-managed EntityManager or Spring-managed transactions, the container/framework is the transaction owner; do not manually call `em.getTransaction().begin()` on a JTA EntityManager.

### 6.1. What Happens Without a Transaction?

When calling bulk `executeUpdate()` outside a valid transaction, JPA may throw `TransactionRequiredException`.

Do not solve this by catching the exception and returning `0`, because that hides infrastructure errors and causes the job to report “no records” even though no UPDATE statement was ever executed.

### 6.2. `executeUpdate()` Does Not Mean `commit()`

An example:

~~~text
BEGIN
  UPDATE purchase_order
    SET status='EXPIRED'
    WHERE ...
  -> executeUpdate() returns 50

ROLLBACK
  -> Changes may be reverted
~~~

The SQL executed, but the transaction has not been confirmed. Only after a successful commit are the changes durably recorded according to database rules.

### 6.3. The Transaction Must Encompass Related Changes

If the business requirement needs to:

1. Transition the Order to EXPIRED.
2. Release the reservation in Inventory.
3. Write an outbox event.

you must not arbitrarily commit step 1 separately and then attempt steps 2 and 3 if all-or-nothing atomicity is required. You need a single appropriate transaction for changes within the same database; for distributed resources, design an outbox/saga according to system requirements.

## 7. Spring `@Transactional` with Bulk JPQL UPDATE

In Spring, an application service can be the transaction owner:

~~~java
@Service
public class OrderExpirationService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public int expire(long tenantId, Instant now) {

        return em.createQuery(
                "UPDATE PurchaseOrder o " +
                "SET o.status = :expired, " +
                "o.updatedAt = :now " +
                "WHERE o.tenantId = :tenantId " +
                "AND o.status = :pending " +
                "AND o.expiresAt < :now"
            )
            .setParameter("expired", OrderStatus.EXPIRED)
            .setParameter("pending", OrderStatus.PENDING)
            .setParameter("tenantId", tenantId)
            .setParameter("now", now)
            .executeUpdate();
    }
}
~~~

Illustrative imports:

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
~~~

Spring `@Transactional` works here when transaction infrastructure is configured and the method is invoked through the proper interceptor mechanism.

### 7.1. A Method Return Is Not an Outer Transaction Commit

If the service above participates in a transaction opened by another method, `expire()` returning `100` does not prove the outer transaction has committed.

Do not publish a notification saying “100 orders definitely expired” to an external system before commit if integration rules require transactional accuracy.

### 7.2. Do Not Use `readOnly = true` for Bulk DML

~~~java
@Transactional(readOnly = true)
public int expire(...) {
    // Bulk UPDATE
}
~~~

is a misconfiguration that contradicts intent. Depending on the transaction manager, provider, and DB, read-only may cause write restrictions or different optimization behaviors. DML must run in a transaction that allows writes.

## 8. How Does Bulk UPDATE Differ from Modifying Managed Entities?

This is the most important distinction of the lesson.

### 8.1. Updating Individual Entities

~~~java
PurchaseOrder order =
    em.find(PurchaseOrder.class, orderId);

order.expire(now);
~~~

Inside a transaction, JPA manages dirty checking and entity lifecycle:

~~~text
SELECT Order
    |
    v
Managed Java object
    |
    v
order.expire(now)
    |
    v
Dirty checking on flush
    |
    v
UPDATE with optimistic version handling
    |
    v
Commit / rollback
~~~

Entity callbacks such as `@PreUpdate`/`@PostUpdate` may be invoked according to lifecycle rules when the provider updates the entity. Bean Validation may also be integrated at the corresponding lifecycle point.

### 8.2. Bulk JPQL UPDATE

~~~java
em.createQuery(
    "UPDATE PurchaseOrder o SET o.status = :expired " +
    "WHERE o.status = :pending"
)
.setParameter("expired", OrderStatus.EXPIRED)
.setParameter("pending", OrderStatus.PENDING)
.executeUpdate();
~~~

Flow:

~~~text
JPQL UPDATE + parameters
          |
          v
Provider translates to SQL DML
          |
          v
Database updates matching rows
          |
          v
executeUpdate() returns entity count
          |
          v
Already-managed entities in memory:
NOT automatically synchronized field-by-field
~~~

### 8.3. Comparison Table

| Aspect | Modifying Managed Entities | JPQL Bulk UPDATE |
|---|---|---|
| Loading entities into memory | Usually yes | Not required |
| Dirty checking | Yes | Not for each updated entity |
| Domain method/invariant | Can be applied | Not automatically invoked |
| Per-entity `@PreUpdate` / `@PostUpdate` | Per entity lifecycle | **No** |
| ORM optimistic version update | Usually managed by JPA | **Not automatic** |
| Persistence context | Managed entity state is tracked | May become stale |
| Updating many entities | Loops/batching per provider | One bulk operation at JPQL level |
| Resource efficiency for simple transforms | Can be expensive for many entities | Usually advantageous |
| Per-entity auditing | Can integrate callbacks/domain events | Requires separate audit design |
| Association/cascade rules | Per mapping/lifecycle | Not equivalent to entity-level cascade |
| Concurrency complexity | JPA assists partially | Application must design explicitly |

Neither option is always better. Bulk UPDATE is suitable for **simple set-based transformations that can be fully expressed with WHERE/SET**. Managed entity updates are suitable when each record requires specific business behavior and lifecycle handling.

## 9. The Downside: The Persistence Context May Hold Stale Data

Suppose within the same `EntityManager`:

~~~java
PurchaseOrder order =
    em.find(PurchaseOrder.class, 101L);

System.out.println(order.getStatus()); // PENDING
~~~

Then:

~~~java
em.createQuery(
    "UPDATE PurchaseOrder o " +
    "SET o.status = :expired " +
    "WHERE o.id = :id"
)
.setParameter("expired", OrderStatus.EXPIRED)
.setParameter("id", 101L)
.executeUpdate();
~~~

The database row may already have transitioned to `EXPIRED`, yet the managed object:

~~~java
System.out.println(order.getStatus());
~~~

may still print `PENDING`.

Diagram:

~~~text
Persistence context:
  PurchaseOrder#101.status = PENDING

Database (within transaction):
  purchase_order#101.status = EXPIRED

=> The two states do not synchronize automatically.
~~~

### 9.1. Why Doesn't JPA Automatically Update Managed Entities?

Bulk DML is applied at the database layer. The provider is not required to scan the entire persistence context, locate objects matching the WHERE clause, invoke setters, and update each object's snapshot.

That is part of the performance advantage of bulk UPDATE, but it also introduces stale state risk.

### 9.2. Subsequent SELECT Queries May Return the Old Object

Even if after the bulk UPDATE the application calls:

~~~java
PurchaseOrder again =
    em.find(PurchaseOrder.class, 101L);
~~~

`again` may be the exact same previously managed instance from the identity map, still holding the old field values. Calling `find` does not automatically guarantee a refresh just because the database changed via a bulk query.

### 9.3. Consequences of Continuing to Modify a Stale Managed Object

If the application continues modifying another field on the managed entity and flushes, the provider may issue an UPDATE based on the stale snapshot/state. Depending on the mapping/versioning and generated SQL UPDATE, this can:

- Overwrite the state just updated by the bulk query.
- Cause an optimistic lock conflict.
- Make business decisions based on outdated state.
- Cause audits or caches to reflect events inaccurately.

Do not rely on an old managed instance after a bulk UPDATE on the same data without a synchronization strategy.

## 10. Strategies for Handling the Persistence Context

There are three groups of options: **avoiding stale managed state**, **refreshing needed entities**, or **clearing the first-level cache in a controlled manner**.

### 10.1. Prefer Bulk UPDATE Early in the Transaction, Before Loading Related Entities

If the use case only needs to bulk-expire and return a count:

~~~java
@Transactional
public int expireBatch(long tenantId, Instant now) {
    return executeExpireUpdate(tenantId, now);
}
~~~

Without loading `Order` entities into the `EntityManager` beforehand, the risk of stale managed Orders drops significantly.

A design tip: for bulk operations, use **short, dedicated transactions and persistence contexts** whenever possible, and let subsequent transactions read the fresh data.

### 10.2. `em.refresh(entity)`

If you need to continue using an already-managed entity:

~~~java
em.refresh(order);
~~~

This instructs the provider to reload the entity state from the database.

However, consider the caveats:

- `refresh` may overwrite pending changes on the entity.
- If the entity was removed by a bulk DELETE, `refresh` may fail because the row no longer exists.
- If some fields were updated by another transaction, the new state depends on isolation/timing.
- Do not refresh tens of thousands of entities just to compensate for an unsuitable bulk design.

### 10.3. `em.clear()`

~~~java
em.clear();
~~~

Detaches all managed entities in the context, allowing subsequent `find` calls to reload from the DB.

**Warning:** `clear()` can discard unflushed changes on any managed entity, not just Orders modified by the bulk UPDATE. Do not call `clear` indiscriminately in a transaction performing multiple tasks.

### 10.4. `em.flush()` Before and `em.clear()` After

One way to organize certain use cases:

~~~java
em.flush(); // Synchronize pending changes if they must be kept.

int affected = em.createQuery(
        "UPDATE PurchaseOrder o " +
        "SET o.status = :expired " +
        "WHERE o.tenantId = :tenantId " +
        "AND o.status = :pending " +
        "AND o.expiresAt < :now"
    )
    .setParameter("expired", OrderStatus.EXPIRED)
    .setParameter("tenantId", tenantId)
    .setParameter("pending", OrderStatus.PENDING)
    .setParameter("now", now)
    .executeUpdate();

em.clear(); // Only do this when appropriate for the entire use case.
~~~

This is a **conditional pattern**, not a mandatory formula. It reduces the chance of a stale context and avoids losing flushed pending changes, but it can detach objects that other services are relying on.

### 10.5. `em.detach(entity)` for a Single Object

If only one specific entity becomes stale:

~~~java
em.detach(order);
~~~

You can detach that single object and reload it if needed. However, for thousands of entities affected by a bulk UPDATE, do not iterate through the context to detach each one manually. A dedicated transaction is usually easier to manage.

### 10.6. Do Not Confuse `clear` with `rollback`

`clear()` does not undo the bulk UPDATE SQL already executed in the transaction. It only affects the objects managed by the `EntityManager`. Only `rollback` reverts transactional changes in the database.

## 11. Flush Before Bulk UPDATE: Avoiding Overlapping Pending Changes

Suppose:

~~~java
PurchaseOrder order =
    em.find(PurchaseOrder.class, 101L);

order.changeTotalAmount(new BigDecimal("700000.00"));

// The managed change may not have been flushed yet.
~~~

Then a bulk UPDATE runs on the same table:

~~~java
int changed = em.createQuery(
        "UPDATE PurchaseOrder o " +
        "SET o.status = :expired " +
        "WHERE o.status = :pending"
    )
    .setParameter("expired", OrderStatus.EXPIRED)
    .setParameter("pending", OrderStatus.PENDING)
    .executeUpdate();
~~~

If there are pending changes that could affect the bulk UPDATE, the ordering of flush and SQL execution matters.

### 11.1. Flush Mode AUTO

Within an appropriate transaction, `FlushModeType.AUTO` requires the provider to ensure that pending changes capable of affecting a query result are reflected under JPA semantics, via flushing or another mechanism.

However, applications should not rely on unverified SQL ordering assumptions when mixing managed state with complex bulk DML.

### 11.2. Flush Mode COMMIT

With `FlushModeType.COMMIT`, whether unflushed pending changes affect queries prior to commit is not specified in a way the application can assume.

If a bulk UPDATE needs to see new state from managed entities, establish an **explicit flush boundary**.

### 11.3. Flush Does Not Commit

~~~java
em.flush();
~~~

sends pending changes to the DB within the transaction. It does not mean the transaction is complete; a rollback can still revert them.

### 11.4. Do Not Clear Before Flushing and Lose Data

Incorrect if you want to keep pending changes:

~~~java
order.changeTotalAmount(new BigDecimal("700000.00"));
em.clear(); // Pending changes may be lost.
~~~

If clearing is necessary, first decide whether pending changes should be flushed, committed, or discarded.

## 12. Bulk UPDATE Does Not Invoke Per-Entity Lifecycle Callbacks

An entity may have:

~~~java
@PreUpdate
public void beforeUpdate() {
    this.updatedAt = Instant.now();
}
~~~

With operations on managed entities, the provider may invoke this lifecycle callback under JPA rules when generating an update.

However, bulk JPQL:

~~~jpql
UPDATE PurchaseOrder o
SET o.status = :expired
WHERE o.status = :pending
~~~

**does not apply modifications through per-entity lifecycle callbacks of each PurchaseOrder**.

Consequences:

- `@PreUpdate`/`@PostUpdate` do not automatically run for each bulk-updated entity.
- Logic inside entity setters/domain methods is not invoked.
- Auditing mechanisms relying on the entity lifecycle do not automatically update per entity.
- Entity validation hooks tied to the lifecycle are not a reliable safeguard for bulk DML.
- Entity listeners do not automatically emit domain events for each modified row.

### 12.1. Update Timestamps Explicitly If Needed

If `updatedAt` is only updated in `@PreUpdate`, a bulk UPDATE must specify it explicitly:

~~~jpql
UPDATE PurchaseOrder o
SET o.status = :expired,
    o.updatedAt = :now
WHERE ...
~~~

Otherwise, `status` changes while `updated_at` may retain its old value.

### 12.2. DB Constraints and Triggers Can Still Run

A bulk UPDATE is still SQL modifying the database. Therefore:

- `NOT NULL`, `CHECK`, `UNIQUE`, and FK constraints continue to be enforced by the DB.
- DB triggers can still fire according to DB rules.
- Generated columns or DB-specific logic may affect the outcome.

**Do not confuse “bypassing JPA entity callbacks” with “bypassing all database validations and constraints”.**

### 12.3. If Each Record Needs Complex Business Logic, Bulk UPDATE May Be the Wrong Tool

For example, expiring orders where each order must:

- Calculate a different refund amount.
- Check individual inventory reservation status.
- Emit an event with a distinct payload.
- Run detailed historical auditing.
- Update different dependent aggregates.

A single JPQL UPDATE statement cannot perform those operations automatically. You may need batch processing of managed entities, an event-driven workflow, or a tightly designed custom SQL/outbox solution.

## 13. `@Version` and Optimistic Locking: A Mandatory Warning

The illustrative entity has:

~~~java
@Version
private long version;
~~~

For regular managed entity updates, the JPA provider performs optimistic locking based on the version.

Conceptual example:

~~~sql
UPDATE purchase_order
SET status = ?, version = ?
WHERE id = ? AND version = ?
~~~

If the version in the DB has changed, the update can fail and the provider reports an optimistic lock error.

**JPQL bulk UPDATE does not automatically perform per-entity optimistic locking checks, nor does it automatically increment the version field as normal managed entity updates do.**

This is a major difference, especially when other transactions are modifying the same Orders concurrently.

### 13.1. Potential Race Condition

~~~text
Transaction A                    Transaction B
------------------------------   ------------------------------
Load Order#101: PENDING, v=4
                                 Bulk UPDATE:
                                 PENDING -> EXPIRED
                                 (version may still be 4)
Modify Order#101 from old object
Flush UPDATE using version v=4
                                 B changed status without
                                 normal ORM version increment
~~~

Depending on the SQL/dirty checking/provider, A may overwrite the data B bulk-updated or make decisions on stale state. Do not assume `@Version` protects the entire bulk DML path.

### 13.2. A Status-Based WHERE Clause Is an Important Guardrail

Example:

~~~jpql
UPDATE PurchaseOrder o
SET o.status = :expired
WHERE o.status = :pending
  AND o.expiresAt < :now
~~~

If another transaction transitions an Order to `PAID` before the bulk UPDATE takes effect, the condition `status = PENDING` prevents that order from being turned into `EXPIRED`.

However, a status condition does not replace optimistic version management in all scenarios, because a transaction may update other fields while keeping the status `PENDING`.

### 13.3. Need Compare-and-Set for a Single Record?

You can use an expected-state condition:

~~~java
int changed = em.createQuery(
        "UPDATE PurchaseOrder o " +
        "SET o.status = :next " +
        "WHERE o.id = :id " +
        "AND o.tenantId = :tenantId " +
        "AND o.status = :expected"
    )
    .setParameter("next", OrderStatus.CANCELLED)
    .setParameter("id", orderId)
    .setParameter("tenantId", tenantId)
    .setParameter("expected", OrderStatus.PENDING)
    .executeUpdate();

if (changed != 1) {
    throw new IllegalStateException(
        "Order absent or state changed"
    );
}
~~~

This is a **state-based conditional update**. It is useful when a business transition depends on the current state. However, it does not replace version control if changes outside of `status` also require conflict detection.

### 13.4. Should You Manually Update `@Version` in Bulk JPQL?

This requires caution regarding portability. In some providers, you can write or use extensions to increment numeric versions during a bulk UPDATE; for example, Hibernate supports a specific versioned bulk update mechanism.

However, **JPA does not automatically manage per-entity versions in bulk UPDATE**, and the `@Version` contract intended for the entity lifecycle should not be replaced by ad-hoc application manipulation of the version without checking the provider/spec and testing concurrency.

If the system needs end-to-end optimistic locking guarantees, options include:

- Updating individual managed entities so JPA manages `@Version`.
- Using a separate **business revision field** and a clearly designed conditional bulk UPDATE.
- Using native SQL with version conditions and version updates implemented and verified as a specific DB-level strategy.
- Using a documented and tested provider extension.

Do not claim a pattern like `SET o.version = o.version + 1` is portable across all providers and all version types. If you need to do so, check the limits of the actual JPA version and provider.

### 13.5. Timestamp-Based Versions Cannot Be Incremented Arbitrarily

With `@Version Instant version` or provider-supported time types, you cannot use `+ 1` like with `long`. Do not "invent" a version value without understanding precision, DB clocks, the optimistic lock contract, and the provider.

## 14. Setting One or Multiple Fields at Once

A JPQL UPDATE can assign multiple fields:

~~~jpql
UPDATE PurchaseOrder o
SET o.status = :expired,
    o.updatedAt = :now
WHERE ...
~~~

Both values are written in the same bulk operation/transaction. There is no need to run two separate UPDATE statements for two fields when they belong to the same entity and share the same condition.

### 14.1. Assigning Literals or Parameters?

Literal values can be written in JPQL for certain types, but for enums/statuses and runtime data, parameters should be used:

~~~java
.setParameter("expired", OrderStatus.EXPIRED)
~~~

Instead of concatenating:

~~~java
"SET o.status = '" + userProvidedStatus + "'"
~~~

Binding parameters keeps code clear and avoids risks when input enters query text.

### 14.2. Assigning NULL

For a nullable property when allowed by business rules:

~~~jpql
UPDATE PurchaseOrder o
SET o.optionalReferenceCode = NULL
WHERE o.id = :id
~~~

This JPQL query illustrates the case where the entity has an additional field `optionalReferenceCode`. The DB still enforces `NOT NULL`; you cannot assign `NULL` to a required column and expect the query to succeed.

### 14.3. Numeric Updates Using Expressions

A counter-increment use case:

~~~jpql
UPDATE PurchaseOrder o
SET o.retryCount = o.retryCount + 1
WHERE o.tenantId = :tenantId
  AND o.status = :pending
  AND o.retryCount < :maxRetries
~~~

Java example:

~~~java
int changed = em.createQuery(
        "UPDATE PurchaseOrder o " +
        "SET o.retryCount = o.retryCount + 1 " +
        "WHERE o.tenantId = :tenantId " +
        "AND o.status = :pending " +
        "AND o.retryCount < :maxRetries"
    )
    .setParameter("tenantId", tenantId)
    .setParameter("pending", OrderStatus.PENDING)
    .setParameter("maxRetries", 3)
    .executeUpdate();
~~~

Incrementing directly in the DB helps avoid the read–modify–write pattern in Java when a set of records must be updated with the same formula. Still, you must understand concurrency interactions, constraints, and stale managed state.

### 14.4. Avoid Updating with Stale Values from Java

If you read `retryCount = 1` in Java, and then set:

~~~jpql
SET o.retryCount = :newCount
~~~

with `newCount = 2`, another transaction may have already incremented the value to 2 before your UPDATE runs, leading to a lost update.

For simple cumulative arithmetic, the expression:

~~~jpql
SET o.retryCount = o.retryCount + 1
~~~

usually expresses the intent more accurately. However, it does not mean every concurrent operation is automatically safe; `WHERE` conditions, isolation, and business invariants remain critical.

## 15. Using CASE WHEN in UPDATE Expressions

Some use cases require changing a value based on the state or condition of each row.

For example, assuming `PurchaseOrder` has an additional field `priorityScore`:

~~~jpql
UPDATE PurchaseOrder o
SET o.priorityScore =
    CASE
        WHEN o.totalAmount >= :highValue THEN :highPriority
        ELSE :normalPriority
    END
WHERE o.tenantId = :tenantId
~~~

Idea: each row receives a new value computed from a condition. JPQL supports `CASE` expressions according to expression rules; provider translation and data types must be verified on your specific stack.

### 15.1. CASE Does Not Replace Business Workflows

`CASE` is suitable for pure data-level calculations, but if each branch needs to call an API, compute via a domain service, or emit a distinct event, JPQL UPDATE cannot execute those Java methods. Choose entity-level batch processing or an appropriate data pipeline.

### 15.2. Expressions on Fields Can Encounter NULL

If `priorityScore` or a counter is nullable, addition or comparison can yield `NULL` under SQL semantics. Design the schema/COALESCE or define the semantics upfront.

For the illustrative `retryCount`, the schema specifies `NOT NULL` so the `+ 1` expression has consistent meaning.

## 16. WHERE with Multiple AND/OR Conditions

An update with multiple conditions:

~~~jpql
UPDATE PurchaseOrder o
SET o.status = :expired
WHERE o.tenantId = :tenantId
  AND o.status = :pending
  AND o.expiresAt < :now
  AND o.retryCount >= :maxRetries
~~~

If `OR` is needed:

~~~jpql
UPDATE PurchaseOrder o
SET o.status = :expired
WHERE o.tenantId = :tenantId
  AND o.status = :pending
  AND (
      o.expiresAt < :now
      OR o.retryCount >= :maxRetries
  )
~~~

Parentheses are critical.

Incorrect scope:

~~~jpql
WHERE o.tenantId = :tenantId
  AND o.status = :pending
  AND o.expiresAt < :now
  OR o.retryCount >= :maxRetries
~~~

Because of `AND`/`OR` precedence, an Order from **another tenant** with a high `retryCount` could be updated if the last expression is not grouped properly.

**A parenthesis bug in a bulk UPDATE is more dangerous than in a SELECT**, because it can modify data outside authorized boundaries.

## 17. Multi-Tenancy and Protecting Update Scope

In a multi-tenant system, a bulk UPDATE must include a tenant condition obtained from a trusted context:

~~~java
int changed = em.createQuery(
        "UPDATE PurchaseOrder o " +
        "SET o.status = :expired " +
        "WHERE o.tenantId = :tenantId " +
        "AND o.status = :pending " +
        "AND o.expiresAt < :now"
    )
    .setParameter("expired", OrderStatus.EXPIRED)
    .setParameter("tenantId", authenticatedTenantId)
    .setParameter("pending", OrderStatus.PENDING)
    .setParameter("now", now)
    .executeUpdate();
~~~

`authenticatedTenantId` must come from a security context or an authorized job process, not an arbitrary ID supplied by an untrusted caller.

### 17.1. Do Automatic Query Filters Protect Every Bulk UPDATE?

Some ORMs have extension filters or soft-delete restrictions. **Do not assume** that every provider-specific filter or repository SELECT logic is automatically applied to JPQL bulk UPDATE.

For data-modifying operations, explicitly specify tenant/authorization constraints in `WHERE` or use verified database/security mechanisms along the bulk DML path.

### 17.2. Never Allow Callers to Pass Arbitrary JPQL Fragments

Do not use:

~~~java
String jpql =
    "UPDATE PurchaseOrder o SET o.status = :status " +
    "WHERE " + request.getRawCondition();
~~~

This opens the door to query-level injection and scope abuse.

If dynamic filtering is needed, use server-controlled fixed syntax fragments, `CriteriaUpdate`, or a whitelisted query builder. Values from clients are bound through parameters.

## 18. UPDATE with a List of IDs

Example updating multiple selected and validated Orders:

~~~java
int changed = em.createQuery(
        "UPDATE PurchaseOrder o " +
        "SET o.status = :expired " +
        "WHERE o.tenantId = :tenantId " +
        "AND o.status = :pending " +
        "AND o.id IN :ids"
    )
    .setParameter("expired", OrderStatus.EXPIRED)
    .setParameter("tenantId", tenantId)
    .setParameter("pending", OrderStatus.PENDING)
    .setParameter("ids", orderIds)
    .executeUpdate();
~~~

JPQL supports collection-valued parameters for `IN` under JPA rules. However, the input must be controlled.

### 18.1. Empty List

Do not assume an empty list will be handled as "update nothing" using identical SQL across every provider/dialect. Be explicit:

~~~java
if (orderIds == null || orderIds.isEmpty()) {
    return 0;
}
~~~

If `null` means "do not apply filter" while empty means "no IDs", define them separately in the API to avoid a mistake that updates all Orders.

### 18.2. Very Large Lists

A list of tens of thousands of IDs can cause:

- Overly long SQL.
- Too many bind parameters.
- Poor query plans.
- Long transactions/locks.
- Exceeding driver/database parameter limits.

Solutions depend on workload: controlled batching, staging/temp tables, or keyset-based condition strategies. Each choice affects atomicity and rollback behavior and must be designed upfront.

### 18.3. Counting Affected Rows by IDs Does Not Mean Every ID Changed

If a request contains 50 IDs but only 46 Orders are `PENDING` and belong to the tenant, the result may be 46. This is the intended behavior when `WHERE` blocks invalid states.

If the business requirement demands **all 50 IDs must be valid together or nothing is updated**, a simple bulk UPDATE returning `affected = 46` is insufficient. You need a transaction, completeness validation logic, and rollback when any are missing, while also accounting for concurrency between the check and the UPDATE.

## 19. Limitation of JPQL UPDATE: Cannot Write JOIN Like SELECT

JPQL SELECT can use:

~~~jpql
SELECT o
FROM PurchaseOrder o
JOIN o.customer c
WHERE c.tier = :tier
~~~

However, JPQL bulk UPDATE does not support the same arbitrary `FROM/JOIN` structure as SELECT. The pattern:

~~~jpql
UPDATE PurchaseOrder o
JOIN o.customer c
SET o.status = :status
WHERE c.tier = :tier
~~~

is not portable JPQL UPDATE syntax.

When filtering by an association is needed, consider a **subquery** in `WHERE` or an alternative update design.

### 19.1. Example Using EXISTS

Suppose `Customer` has a `tier` field:

~~~jpql
UPDATE PurchaseOrder o
SET o.status = :flagged
WHERE o.tenantId = :tenantId
  AND o.status = :pending
  AND EXISTS (
      SELECT c.id
      FROM Customer c
      WHERE c = o.customer
        AND c.tier = :tier
  )
~~~

Here, the outer query remains an UPDATE of a single entity type. The subquery in `WHERE` identifies Orders whose `Customer` satisfies the condition.

This example assumes `PurchaseOrder` supports a `FLAGGED` status or a corresponding target field; it can be substituted with another property in a real domain. What matters is the **correlated subquery** technique, not the sample enum.

### 19.2. Verify the SQL Generated by the Provider

A JPQL update with a subquery may be translated into different SQL depending on the database/dialect. On some DBs, restrictions on updating the same table referenced in a subquery can affect execution capability.

Do not conclude that because JPQL parsed successfully, every database will handle a complex update identically.

### 19.3. When DB `UPDATE ... FROM` Is Needed

Some databases have specific `UPDATE ... FROM` or `MERGE` syntax. If that fits the use case better, native SQL can be used, provided you accept the portability trade-offs and persistence-context semantics of native bulk DML.

## 20. Entity Relationships and Updatable Attributes

JPQL UPDATE is typically used to modify **basic scalar fields** such as status, amount, flag, counter, and timestamp. Some to-one associations can appear in update semantics per the specification, but using them requires care regarding foreign keys, type binding, and mapping.

For example, do not arbitrarily reassign the customer of many Orders just because SQL allows modifying a foreign key column. Doing so can impact:

- Order ownership rules.
- Access permissions and tenant partitioning.
- Auditing/fulfillment.
- Managed associations.
- FK/UNIQUE constraints.
- Concurrent transaction conflicts.

For to-many collections and join tables, you cannot simply assign a `List` to a field in `SET` the way you update a scalar column. You must design dedicated relationship operations, usually through the entity lifecycle or appropriate SQL/association mappings.

## 21. A Bulk UPDATE Can Affect Subclasses

If `PurchaseOrder` is the root class of a hierarchy using JPA inheritance, bulk:

~~~jpql
UPDATE PurchaseOrder o
SET o.status = :next
WHERE ...
~~~

can apply to subclass entities within the polymorphic scope of the query. With `JOINED` or `TABLE_PER_CLASS` mappings, the provider may have to handle multiple tables or multiple SQL statements.

Therefore:

- `executeUpdate()` returns the entity count under JPA semantics, not necessarily the number of physical table rows.
- Do not estimate performance merely by assuming "one JPQL UPDATE equals one SQL statement".
- When subclass-specific rules exist, clearly define entity scope, `TYPE` conditions, or a separate update approach if supported by the provider.
- Test against the real hierarchy, especially when constraints exist on child tables.

## 22. Bulk UPDATE and Second-Level Cache

Beyond the first-level persistence context, some applications enable a provider's **second-level cache** or query-result cache.

After a bulk UPDATE, these caches may hold state that needs invalidation. Some providers like Hibernate have mechanisms to invalidate affected cache regions on bulk operations, but details vary by provider/version and query type.

Do not assume:

> “A bulk JPQL UPDATE definitely clears every cache across the application cluster.”

When a use case requires high freshness:

1. Determine whether the entity uses a second-level cache.
2. Determine how the provider handles bulk invalidation.
3. Verify multi-node cache consistency.
4. Test re-reading via another EntityManager/context and another node if needed.
5. Use appropriate cache eviction or disable caching for frequently mutated data.

JPA provides a cache API:

~~~java
Cache cache = emf.getCache();

cache.evict(PurchaseOrder.class);
~~~

This command illustrates evicting entries of an entity class from the second-level cache, not refreshing the first-level persistence context. Do not evict the entire cache arbitrarily after every UPDATE without assessing scope and performance.

### 22.1. Timing of Eviction and Commit

If you evict the cache before the transaction commits, another reader may reload the pre-commit old state and cache an undesired state. Coordinating cache invalidation with commits and potential rollbacks is specific to provider/transaction design; verify it rather than simply equating eviction with commit.

## 23. Bulk UPDATE and Auditing, Domain Events, and Outbox

Suppose when an Order expires, the system wants to record an event:

~~~text
OrderExpired {
    orderId,
    tenantId,
    expiredAt
}
~~~

A JPQL UPDATE statement only returns the affected count; it does not automatically emit a separate event for each Order.

### 23.1. If Only a Count Metric Is Needed

~~~java
int affected = expirePendingOrders(...);
metrics.recordExpiredCount(affected);
~~~

may be appropriate. Total count metrics do not require knowing individual IDs.

### 23.2. If a Per-Order Outbox Is Needed

A different design is required, for example:

1. Identify eligible Orders in an appropriate transaction.
2. Create outbox events for the exact Orders whose status actually transitioned.
3. Ensure the DB update and outbox insert happen in the same transaction.
4. Have rules to handle race conditions if an Order changes status between SELECT and UPDATE.
5. Use unique keys/idempotency to prevent duplicate event emission.

This may require native SQL with `RETURNING`/CTEs on supported DBs, or per-entity/batch managed processing with optimistic locking. Do not infer that `affected = 100` is enough to construct 100 events with accurate IDs.

### 23.3. `@PreUpdate` Does Not Replace Outbox When Using Bulk

If the system previously generated audit records in `@PreUpdate`, switching to JPQL bulk UPDATE may cause those audits to disappear. You must adjust the audit architecture accordingly rather than treating bulk update merely as a "zero-business-impact" performance optimization.

## 24. Comparing JPQL Bulk UPDATE with CriteriaUpdate

JPA has a corresponding Criteria API for bulk updates:

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaUpdate<PurchaseOrder> update =
    cb.createCriteriaUpdate(PurchaseOrder.class);

Root<PurchaseOrder> root =
    update.from(PurchaseOrder.class);

update.set("status", OrderStatus.EXPIRED);
update.set("updatedAt", now);

update.where(
    cb.equal(root.get("tenantId"), tenantId),
    cb.equal(root.get("status"), OrderStatus.PENDING),
    cb.lessThan(root.get("expiresAt"), now)
);

int changed = em.createQuery(update).executeUpdate();
~~~

**Note:** The field name `"expiresAt"` in Criteria is the Java attribute name, not the SQL column name.

### 24.1. When to Use CriteriaUpdate?

- Conditions vary heavily at runtime.
- Optional filters need to be combined with AND/OR.
- You want type-safe features from the static metamodel.
- A bulk update logic set with many variants is managed via a code builder.

### 24.2. CriteriaUpdate Is Also a Bulk Update

`CriteriaUpdate` does **not** turn the operation into per-entity managed updates. It shares the same key limitations:

- Does not automatically synchronize the persistence context.
- Does not automatically invoke `@PreUpdate` per entity.
- Does not automatically update `@Version` like regular dirty checking.
- Requires a transaction and attention to concurrency.

Do not switch from JPQL UPDATE to `CriteriaUpdate` hoping callbacks or locking will behave like entity setters.

## 25. Comparing Bulk JPQL UPDATE with Native SQL UPDATE

JPQL:

~~~java
em.createQuery(
    "UPDATE PurchaseOrder o " +
    "SET o.status = :expired " +
    "WHERE o.status = :pending"
);
~~~

Native SQL:

~~~java
em.createNativeQuery(
    "UPDATE purchase_order " +
    "SET status = ? " +
    "WHERE status = ?"
);
~~~

| Comparison Point | JPQL Bulk UPDATE | Native SQL UPDATE |
|---|---|---|
| Model | Java entities/properties | SQL tables/columns |
| SQL generated by provider | Yes | Supplied directly by application |
| DB-specific syntax support | Limited | Broader |
| Portability across DBs | Usually better | Depends on SQL |
| Result from DML | `executeUpdate()` | `executeUpdate()` |
| Per-entity lifecycle callbacks | No | No |
| Auto-sync managed persistence context | No | No |
| Auto-managed optimistic version | No | No |
| Mapping when schema changes | Follows entity mapping | Must update query per schema |

Choose native SQL if you need specialized SQL syntax or verified optimizations. Choose JPQL UPDATE if the operation can be expressed cleanly in terms of entities and you want to reduce coupling to table/column names.

## 26. Bulk UPDATE vs. JDBC Batch UPDATE on Entities

Two concepts are frequently confused:

**Bulk JPQL UPDATE:**

~~~jpql
UPDATE PurchaseOrder o
SET o.status = :expired
WHERE o.status = :pending
~~~

The provider executes a single logical update operation applied to the entire set of matching entities.

**JDBC batching from multiple managed entities:**

~~~java
for (PurchaseOrder order : orders) {
    order.expire(now);
}
~~~

The provider can group multiple UPDATE statements into JDBC batches during flush, depending on configuration and mapping.

### 26.1. Semantic Differences

JDBC batching does not eliminate entity lifecycle or dirty checking; it only optimizes transmitting multiple statements. Bulk JPQL skips loading/modifying individual entities and does not apply lifecycle callbacks per row.

If audit/domain methods are mandatory, you can choose **chunked entity processing + JDBC batching** instead of bulk UPDATE.

### 26.2. Bulk UPDATE Does Not Mean Lock-Free

The DB must still lock updated rows under its isolation/locking semantics. An UPDATE affecting hundreds of thousands of rows can:

- Hold many locks.
- Contend with other transactions.
- Cause deadlocks or lock waits.
- Prolong transactions.
- Increase redo/WAL and replication pressure.

A single large statement may mean fewer round trips, but it may not fit the system's SLA and contention profile.

## 27. Splitting Large Bulk UPDATE Operations

Suppose 5 million Orders need to be expired. One gigantic UPDATE statement can create long transactions and lock contention.

The work can be partitioned:

- By tenant.
- By time range.
- By ID ranges.
- By partition/shard.
- By bounded ordered ID sets.
- By job checkpoints.

Example processing each tenant in its own transaction:

~~~java
for (Long tenantId : tenantIds) {
    expirationService.expireTenantInOwnTransaction(
        tenantId, now
    );
}
~~~

Method names are illustrative; in Spring, a new transaction per tenant must be created via a valid transaction manager/proxy mechanism, not merely a self-invocation with `@Transactional`.

### 27.1. Atomicity Trade-Off

If 100 small transactions run, 99 may commit and one may fail. That is **partial completion** at the overall job level, even though each individual transaction remains atomic.

Appropriate retry/idempotency/checkpoint mechanisms are needed. Do not split batches arbitrarily if the business logic requires a single atomic transaction over the whole dataset.

### 27.2. Choosing Safe Conditions for Retries

A job:

~~~jpql
WHERE o.status = :pending
  AND o.expiresAt < :now
~~~

is relatively idempotent: Orders already moved to `EXPIRED` will not match on the next run. The status condition prevents retries from updating all rows again.

However, if the update also sets `retryCount = retryCount + 1`, a retry may increment it again if the condition still matches. Idempotency logic must be determined per transformation type, not merely from having a `WHERE` clause.

### 27.3. Do Not Select Batch IDs and Then Update Unconditionally

If a job selects a page of IDs and then runs an UPDATE by IDs without `status=PENDING`/`expiresAt<now`, an Order might be paid (`PAID`) in between the two operations and still get expired.

Always keep the business conditions that must be protected **inside the UPDATE statement itself** when concurrency can alter state.

## 28. Transaction Isolation and Concurrency

Two transactions can process the same Order simultaneously:

~~~text
Transaction A                        Transaction B
----------------------------------   ----------------------------------
Read Order PENDING
                                     Pay Order
                                     and transition to PAID
Run bulk expire PENDING -> EXPIRED
~~~

The outcome depends on commit order, locks, isolation, and `WHERE` conditions.

A condition:

~~~jpql
WHERE o.status = :pending
~~~

helps prevent the bulk UPDATE from writing `EXPIRED` onto a row already marked `PAID` **if** the DB sees the `PAID` state at the time of the operation under the active isolation level. Still, you cannot look solely at Java logic and guarantee all interleavings are safe.

### 28.1. Critical Transitions Need a Business Concurrency Contract

For instance, a Payment workflow must ensure:

- Do not pay an already-expired Order.
- Do not expire an Order whose payment was just confirmed.
- Do not overwrite a valid state with stale data.
- If a payment is in flight, define precedence and conflict resolution.

This may require conditional status updates, optimistic version checks, or appropriate locking in a transaction. Do not assume bulk UPDATE automatically resolves conflicts because the database will "know the business rules".

### 28.2. Selective Retries

When encountering deadlocks/lock timeouts, you may retry **the whole transaction or an idempotent business unit** under a bounded policy. Do not retry infinitely or assume every `PersistenceException` is transient.

## 29. Using Query Timeout for Bulk UPDATE

An overly broad bulk UPDATE can run long, especially while waiting for locks.

A timeout can be requested:

~~~java
Query query = em.createQuery(
    "UPDATE PurchaseOrder o " +
    "SET o.status = :expired " +
    "WHERE o.tenantId = :tenantId " +
    "AND o.status = :pending"
);

query.setHint(
    "jakarta.persistence.query.timeout",
    10000
);
~~~

`10000` is a request for 10,000 ms via the standard hint. However, the provider/driver/database may not enforce that exact duration.

A timeout is an operational guardrail; **it does not replace a proper WHERE clause, appropriate indexes, batch limits, or transaction design**.

### 29.1. Timeouts May Mark the Transaction Rollback-Only

After a timeout/lock error, the transaction may no longer be valid. Do not catch the exception and continue using the `EntityManager`/transaction as if the bulk UPDATE had not happened. Follow exception classification and rollback handling per your transaction manager.

## 30. SQL Indexes and Filter Conditions

For the job:

~~~jpql
WHERE o.tenantId = :tenantId
  AND o.status = :pending
  AND o.expiresAt < :now
~~~

the DB can benefit from an appropriate index:

~~~sql
CREATE INDEX idx_order_expiration
ON purchase_order (
    tenant_id,
    status,
    expires_at
);
~~~

Idea: tenant and status are equality predicates, and `expiresAt` is a range predicate. However, actual effectiveness depends on:

- Table size.
- Tenant/status selectivity.
- Ratio of expired `PENDING` rows.
- Cost of UPDATE and index maintenance.
- Fragmentation/partitioning.
- The DB execution plan.

**Do not create indexes just by reading JPQL and assuming they are optimal.** Inspect the provider-generated SQL and use `EXPLAIN`/plans/metrics on a representative workload.

### 30.1. Indexes Can Make UPDATEs More Expensive

Every UPDATE modifying an indexed field may require updating index entries. Adding too many indexes just to speed up SELECTs can slow down bulk DML. Balance read and write workloads.

### 30.2. Do Not Assume UPDATE Only Touches Rows Whose Values Actually Differ

A statement:

~~~jpql
UPDATE PurchaseOrder o SET o.status = :expired
~~~

can affect a great many rows even if some are already `EXPIRED`, depending on `WHERE`/DB/provider and counting behavior. Adding the status condition narrows the operation scope and avoids pointless timestamp/counter updates.

## 31. Computing the Cutoff in Java vs. SQL

You can use:

~~~java
Instant now = clock.instant();
~~~

and bind it:

~~~java
.setParameter("now", now)
~~~

Benefits:

- Controls a consistent "evaluation timestamp" across a job.
- Makes tests easy to write with a mock `Clock`.
- Makes logging the cutoff of a run straightforward.
- Avoids depending on DB-specific date/time function syntax.

Another option is a SQL time function such as `CURRENT_TIMESTAMP`, but you must understand timezone semantics, timestamp evaluation time, and provider/dialect support.

In a large job split across multiple transactions, using a single fixed `now` allows all chunks to evaluate the same cutoff; or each chunk can use its own timestamp if business rules demand it. That is a product decision, not a JPQL syntax detail.

## 32. When Should You Avoid Bulk UPDATE?

### 32.1. Entities with Complex Invariants

Example:

~~~java
public void markPaid(
        PaymentReceipt receipt,
        InventoryService inventoryService) {
    // Check payment amount
    // Validate inventory
    // Update fields
    // Create domain event
}
~~~

You cannot replace this entire method with a `SET status = PAID` if those other steps are mandatory.

### 32.2. Per-Entity Callbacks, Listeners, or Validation Are Required

If correctness depends on `@PreUpdate`, Bean Validation, or entity-lifecycle-based automatic auditing, bulk DML skips those steps.

### 32.3. Standard Per-Row Optimistic Locking Is Required

If every entity must check `@Version` before updating and report conflicts individually, working with managed entities may be more appropriate.

### 32.4. Exact List of Modified IDs Is Required

`executeUpdate()` only returns a count. If per-row events or audits are needed, you must design an additional mechanism to identify and confirm IDs under concurrency.

### 32.5. Small Dataset and Straightforward Entity Code

If only a few Orders are updated and the entities are already loaded in the transaction, bulk UPDATE can increase complexity due to stale state. Do not optimize prematurely when the actual cost is negligible.

## 33. Spring Data JPA: `@Modifying` and `@Query`

Spring Data JPA supports bulk updates via repository methods:

~~~java
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @Modifying
    @Query("""
        UPDATE PurchaseOrder o
        SET o.status = :expired,
            o.updatedAt = :now
        WHERE o.tenantId = :tenantId
          AND o.status = :pending
          AND o.expiresAt < :now
        """)
    int expirePending(
        @Param("tenantId") Long tenantId,
        @Param("pending") OrderStatus pending,
        @Param("expired") OrderStatus expired,
        @Param("now") Instant now
    );
}
~~~

In this snippet:

- `@Query` contains **JPQL**, not native SQL.
- `@Modifying` informs Spring Data that this is an UPDATE/DELETE rather than a SELECT.
- The method returns `int` with the number of affected entities from the execution result.
- A transaction must be opened at the service layer or configured appropriately on the method.

### 33.1. Transaction at the Service Layer

~~~java
@Service
public class OrderExpirationService {

    private final PurchaseOrderRepository repository;

    public OrderExpirationService(
            PurchaseOrderRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public int expireTenant(Long tenantId, Instant now) {
        return repository.expirePending(
            tenantId,
            OrderStatus.PENDING,
            OrderStatus.EXPIRED,
            now
        );
    }
}
~~~

Placing the transaction in the service allows a use case to coordinate multiple repositories/operations atomically.

### 33.2. `@Modifying` Does Not Mean Auto-Clear by Default

In Spring Data JPA, `@Modifying` has important options:

~~~java
@Modifying(
    flushAutomatically = true,
    clearAutomatically = true
)
~~~

General meaning:

- `flushAutomatically = true`: Spring Data triggers a flush before executing the modifying query.
- `clearAutomatically = true`: Spring Data clears the persistence context after executing the query.

The defaults should not be assumed to mean Spring always automatically flushes/clears after every modifying query. Check the contract of your Spring Data version.

### 33.3. Be Careful with `clearAutomatically`

Suppose an outer transaction is modifying another entity without having flushed yet. Automatically clearing after bulk DML can detach that entity and lose pending changes.

Using `flushAutomatically=true` and `clearAutomatically=true` can fit a dedicated use case, but you must still understand:

- Flush pushes pending changes into the transaction.
- Clear detaches **all** managed entities.
- Bulk DML does not retroactively invoke callbacks for updated entities.
- Clear does not replace rollback or guarantee second-level cache synchronization.

### 33.4. Do Not Confuse `@Modifying` with `@Transactional`

`@Modifying` marks a query as DML for Spring Data. It **does not automatically create a valid transaction in every situation**. You need a transaction owner via `@Transactional` or appropriate configuration.

### 33.5. `@Modifying` Is Not Needed When Calling `EntityManager` Directly

~~~java
em.createQuery(jpql)
  .executeUpdate();
~~~

is pure JPA API; `@Modifying` only pertains to annotated Spring Data repository methods.

## 34. Standard JPA vs. Hibernate-Specific Bulk Operations

Some Hibernate versions support extensions related to bulk HQL, such as mechanisms to increment versions in bulk updates or broader HQL syntax than standard JPQL.

If a project uses:

~~~java
entityManager.createQuery("...")
~~~

with extended HQL syntax, the query may run on Hibernate yet fail to be portable when switching to EclipseLink or another provider.

Guidelines:

1. Distinguish **standard JPQL** from **HQL/provider extensions**.
2. If choosing an extension, document the dependency and version.
3. Test generated SQL against the real DB.
4. Understand how the extension interacts with `@Version`, inheritance, caching, and transactions.
5. Never describe a vendor-specific feature as a JPA guarantee.

## 35. Idempotency of Bulk UPDATE Jobs

A job often runs repeatedly or is retried after network failures. Should rows be updated a second time?

With:

~~~jpql
UPDATE PurchaseOrder o
SET o.status = :expired,
    o.updatedAt = :now
WHERE o.status = :pending
  AND o.expiresAt < :now
~~~

rows already set to `EXPIRED` will no longer match `status=PENDING` on the next run. That is a good foundation for retries.

However, if the query is:

~~~jpql
UPDATE PurchaseOrder o
SET o.retryCount = o.retryCount + 1
WHERE o.status = :pending
~~~

running it again will increment `retryCount` once more. If retried after a timeout without knowing whether the previous transaction committed, there is a risk of double-incrementing.

### 35.1. Idempotency Keys and State Transitions

For operations with side effects that must occur once per business action, you may need:

- Recording a job/run ID.
- Conditional updates based on prior state.
- Unique constraints on outbox/events.
- A clear way to determine whether a previous transaction committed.
- Bounded retries and result reconciliation.

Do not assume every JPQL UPDATE is idempotent simply because it has a `WHERE` clause.

## 36. Bulk UPDATE for Soft Delete

If the system must not delete historical rows, a status/flag update can be used:

~~~jpql
UPDATE PurchaseOrder o
SET o.status = :cancelled,
    o.updatedAt = :now
WHERE o.tenantId = :tenantId
  AND o.status = :pending
~~~

This is a **business status update**, not a JPA remove.

If using a field:

~~~java
private boolean deleted;
~~~

and bulk:

~~~jpql
UPDATE PurchaseOrder o
SET o.deleted = true
WHERE ...
~~~

then understand that:

- SELECT queries must properly filter out deleted records.
- Unique constraints may need conditions covering only active rows.
- JPA entity listeners do not run for each bulk-updated row.
- Provider-specific soft-delete filters must be verified on bulk DML.
- Caching and auditing must be managed consistently.

Do not treat a bulk-update soft delete as equivalent to `entityManager.remove()`.

## 37. Common Mistakes and Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `TransactionRequiredException` | Calling `executeUpdate` outside a transaction | Ensure a valid transaction owner |
| Query fails to run or returns entities | Using `getResultList` for UPDATE | Use `executeUpdate` |
| `affected = 0` | No rows match ID/tenant/status/cutoff | Verify business conditions |
| Another tenant's rows modified | Missing tenant predicate or broken OR grouping | Enforce tenant scope in WHERE |
| Entity getter still returns old status | Stale persistence context | Refresh/clear/reload appropriately |
| `@PreUpdate` not invoked | Bulk UPDATE bypasses per-entity lifecycle | Assign audit/`updatedAt` explicitly or update per entity |
| `@Version` not incremented | Bulk DML has no automatic optimistic version handling | Choose an appropriate locking strategy |
| Managed entity overwrites bulk change | Stale state/snapshot still in context | Do not mix both write paths without synchronization |
| Query updates more rows than expected | Missing WHERE or misplaced OR | Lock down scope, test multi-tenant/status fixtures |
| UPDATE JOIN error | JPQL UPDATE does not support arbitrary SELECT JOIN syntax | Use subquery/`CriteriaUpdate`/native SQL when needed |
| SQL constraint violation | DB CHECK/FK/UNIQUE rejects state | Fix business logic/migration, do not drop constraints lightly |
| Job timeout/deadlock | Updating too many rows, long locks | Batch, index, bounded retries |
| Affected count differs from SQL row logs | Complex inheritance/provider mapping | Understand affected entity count |
| Spring repository UPDATE does not run | Missing `@Modifying` or transaction | Add proper annotation/transaction |
| Pending data lost | `clearAutomatically`/`em.clear` before flush | Review flush/clear boundaries |
| Read-only transaction error | DML inside a read-only transaction | Use a write-capable transaction |
| Missing audit rows | Expecting per-entity callbacks after bulk | Design dedicated audit/outbox |
| L2 cache serves stale data | Improper cache invalidation | Check provider behavior and eviction |
| Job retry increments counter twice | Non-idempotent operation | Add state guards/idempotency |
| Query slow despite single JPQL | Indexes/row count/locks/DB plan | Run EXPLAIN and measure workload |
| Test rolls back yet expects DB updated | Test transaction rolled back | Verify in a fresh context after commit |

## 38. Integration Testing Bulk JPQL UPDATE

Testing should focus on **actual post-commit data and lifecycle rules**, not just the affected count result.

### 38.1. Fixture

Suppose we have:

~~~text
Tenant 7:
  O1 PENDING, expiresAt=09:00
  O2 PENDING, expiresAt=11:00
  O3 PAID,    expiresAt=08:00
  O4 PENDING, expiresAt=09:15

Tenant 8:
  O5 PENDING, expiresAt=08:30
~~~

Test runs at `10:00` for tenant 7.

Expectations:

- O1 and O4 transition to `EXPIRED`.
- O2 stays `PENDING` because it has not expired.
- O3 stays `PAID`.
- O5 stays `PENDING` because it belongs to another tenant.
- `affected = 2`.
- If the bulk query sets `updatedAt`, O1 and O4 have the expected `updatedAt`.

### 38.2. Test Execution and Reading in a New EntityManager

Pseudocode:

~~~java
@Test
void expireOnlyEligibleOrders() {
    // Fixture was inserted and committed beforehand.

    EntityManager work = emf.createEntityManager();
    EntityTransaction tx = work.getTransaction();

    try {
        tx.begin();

        int changed = expirePendingOrders(
            work, 7L, testClock.instant()
        );

        assertEquals(2, changed);

        tx.commit();
    } finally {
        if (tx.isActive()) {
            tx.rollback();
        }
        work.close();
    }

    EntityManager verify = emf.createEntityManager();
    try {
        PurchaseOrder o1 =
            verify.find(PurchaseOrder.class, order1Id);

        PurchaseOrder o2 =
            verify.find(PurchaseOrder.class, order2Id);

        assertEquals(OrderStatus.EXPIRED, o1.getStatus());
        assertEquals(OrderStatus.PENDING, o2.getStatus());

        // Assert O3, O4, O5 accordingly.
    } finally {
        verify.close();
    }
}
~~~

The example assumes the test has `emf`, fixture IDs, `testClock`, and JUnit assertions. The goal is to illustrate **reading from a separate context after commit**; real tests need accurate fixture setup/cleanup.

### 38.3. Testing Stale Persistence Context

~~~java
tx.begin();

PurchaseOrder managed =
    em.find(PurchaseOrder.class, orderId);

OrderStatus before = managed.getStatus();

int changed = em.createQuery(
        "UPDATE PurchaseOrder o " +
        "SET o.status = :expired WHERE o.id = :id"
    )
    .setParameter("expired", OrderStatus.EXPIRED)
    .setParameter("id", orderId)
    .executeUpdate();

// Do not assume managed.getStatus() has changed.
em.refresh(managed);

// After refresh, observe state synchronized from DB
// under current isolation/transaction.
tx.commit();
~~~

This test helps demonstrate the difference between database state and managed object state.

### 38.4. Testing Rollback

~~~text
BEGIN
UPDATE ... (affected=2)
ROLLBACK

New EntityManager:
  O1, O4 remain PENDING if transaction was not committed.
~~~

Do not treat an UPDATE SQL statement appearing in logs as proof that it committed.

### 38.5. Testing That Lifecycle Callbacks Do Not Run

If an entity has `@PreUpdate` to increment an audit counter, a bulk UPDATE test should verify that the callback is not executed per entity as in managed entity updates.

This is a key part of the bulk DML contract and should be reflected in code documentation and adoption decisions.

### 38.6. Testing Concurrency with Two Transactions

Create two independent transactions:

- A is modifying a managed Order.
- B runs a bulk UPDATE changing status.
- Verify version logic/state guards/race conditions per the chosen design.

Do not share the same `EntityManager` across two threads. `EntityManager` is not thread-safe; concurrency integration tests must use separate contexts and connections with deliberate timing synchronization.

### 38.7. Testing on a Real DB

H2 can differ from PostgreSQL/MySQL/Oracle in locking, isolation, SQL UPDATE translation, inheritance, and constraints. If a query is critical for concurrency or performance, test on the target DB/dialect.

## 39. Practice Exercises

### Exercise 1: Choosing UPDATE vs. SELECT + Loop

Need to transition 100,000 overdue `PENDING` Orders to `EXPIRED` and only require a total count statistic.

**Question:** Should JPQL bulk UPDATE be used?

**Answer:** It can be very suitable if every row undergoes the same simple transformation and no individual callbacks/domain events are needed. You must include tenant/status/cutoff predicates, run in a transaction, and review versioning/caching/auditing.

### Exercise 2: Valid JPQL Syntax

~~~jpql
UPDATE purchase_order
SET status = :status
WHERE expires_at < :now
~~~

**Question:** Why is this not standard JPQL?

**Answer:** `purchase_order` and `expires_at` are SQL table/column names. JPQL uses the entity `PurchaseOrder` and Java property `expiresAt`.

### Exercise 3: Execution Result

~~~java
int updated = query.executeUpdate();
~~~

**Question:** If `updated = 50`, is it certain that 50 Orders have been committed?

**Answer:** No. This is the number of affected entities from executing the bulk query; the transaction may still roll back afterward.

### Exercise 4: No Transaction

A service calls `executeUpdate()` when no transaction is active.

**Question:** What happens?

**Answer:** JPA may throw `TransactionRequiredException`. An appropriate transaction is required; never catch the error and return `0` as if there were no matching data.

### Exercise 5: Stale Managed Entity

An Order loaded via `em.find` has status `PENDING`. A bulk query updates the DB to `EXPIRED`.

**Question:** Is `order.getStatus()` guaranteed to be `EXPIRED`?

**Answer:** No. Bulk DML does not automatically synchronize managed objects. You need `refresh` or a new context, or avoid loading the entity before the bulk operation.

### Exercise 6: Lifecycle Callbacks

An entity has `@PreUpdate` updating `updatedAt`. The bulk UPDATE only writes `SET status = :expired`.

**Question:** Is `updatedAt` guaranteed to be updated?

**Answer:** No. Per-entity callbacks do not run automatically. To change `updatedAt`, assign that field in `SET` or use another guaranteed audit mechanism.

### Exercise 7: Version

An entity has `@Version`. A bulk query modifies `status`.

**Question:** Does JPA automatically check and increment each row's version like dirty checking?

**Answer:** No. A dedicated concurrency strategy or modifying managed entities is needed when the standard optimistic locking contract is required.

### Exercise 8: Tenant Scope

~~~jpql
WHERE o.tenantId = :tenantId
  AND o.status = :pending
  OR o.retryCount >= :maxRetries
~~~

**Question:** Is this safe to restrict by tenant?

**Answer:** No. The `OR` branch can match Orders from other tenants. Use `AND (status = ... OR retryCount >= ...)` so the tenant scope applies to both branches.

### Exercise 9: Missing WHERE

~~~jpql
UPDATE PurchaseOrder o
SET o.status = :expired
~~~

**Question:** Does this update one specific Order?

**Answer:** No. Without `WHERE`, it can update the entire `PurchaseOrder` set; only use if the business logic intentionally modifies all records.

### Exercise 10: Empty ID List

Filter `ids = []`.

**Question:** Should `WHERE o.id IN :ids` be omitted so all Orders are updated?

**Answer:** No. If an empty list means no IDs were selected, return `0` or a validation error; do not turn an empty operation into a mass update.

### Exercise 11: Incrementing a Counter

~~~jpql
SET o.retryCount = :newValue
~~~

with a value previously read in Java.

**Question:** What is the risk?

**Answer:** A lost update can occur if another transaction modifies the counter. For simple increments, `o.retryCount = o.retryCount + 1` may be more appropriate, combined with `WHERE` and a concurrency policy.

### Exercise 12: UPDATE JOIN

~~~jpql
UPDATE PurchaseOrder o
JOIN o.customer c
SET o.status = :next
WHERE c.tier = :tier
~~~

**Question:** Is this portable JPQL UPDATE?

**Answer:** No. JPQL bulk UPDATE does not use `JOIN` syntax like `SELECT`. Consider a correlated subquery, `CriteriaUpdate`, or native SQL if genuinely needed.

### Exercise 13: Spring Data

A repository declares:

~~~java
@Query("UPDATE PurchaseOrder o SET o.status = :next")
int updateStatus(...);
~~~

**Question:** What is missing?

**Answer:** For a Spring Data JPA modifying repository query, `@Modifying` and an appropriate transaction are required; additionally, a `WHERE` scope is mandatory to avoid updating every Order.

### Exercise 14: `clearAutomatically`

A service modifies a managed `Customer`, has not flushed yet, and then calls a repository method with `@Modifying(clearAutomatically=true)`.

**Question:** What is the risk?

**Answer:** Clearing detaches the entire context, potentially losing unflushed changes. Understand/control flush boundaries rather than enabling auto-clear just to "be safe".

### Exercise 15: Auditing

Business rules require an exact outbox event for each Order that just expired.

**Question:** Is `executeUpdate()` returning a count enough?

**Answer:** No. You must identify the successfully transitioned IDs and write events atomically with a concurrency/idempotency strategy.

### Exercise 16: Batching

A job needs to expire 5 million Orders.

**Question:** Can it be split by tenant or ID range?

**Answer:** Yes, though each batch/transaction may commit separately, leading to partial job completion. Checkpoints, retry/idempotency, and atomicity requirements must be evaluated.

### Exercise 17: CriteriaUpdate

**Question:** Does switching from JPQL UPDATE to `CriteriaUpdate` make `@PreUpdate` run automatically?

**Answer:** No. `CriteriaUpdate` is still bulk DML, carrying the same persistence context/lifecycle/version limitations.

### Exercise 18: Native SQL

**Question:** When should native UPDATE be chosen over JPQL UPDATE?

**Answer:** When you need SQL/dialect features, multi-table UPDATEs, or DB-specific optimizations that JPQL cannot express; you must accept the dependency and test on the target DB.

### Exercise 19: Query Timeout

**Question:** Does setting a 1-second query timeout guarantee a mass update stops at exactly 1,000 ms?

**Answer:** No. Hints depend on the provider/JDBC/DB. You need transaction/lock management, batch limits, and real behavior testing.

### Exercise 20: Verifying Final State

A test reads an Order directly in the same `EntityManager` that loaded it before the bulk update and sees the old status.

**Question:** Can we conclude the UPDATE failed?

**Answer:** No. Check the transaction, affected count, and re-read in a fresh context after commit, or refresh appropriately.

## 40. Checklist for Implementing Bulk JPQL UPDATE

Before using it in a real system, verify:

1. **Is it truly the same transformation across many entities?**
2. **Are per-entity domain methods, callbacks, validation, or auditing required?**
3. **Does the JPQL use Java entities/properties matching the mapping?**
4. **Does WHERE restrict tenant, status, time, and access rights?**
5. **Do AND/OR groups have proper parentheses?**
6. **Are dynamic values bound via `setParameter`?**
7. **Are empty lists, oversized lists, and nulls handled?**
8. **Does DML run inside an appropriate transaction owner?**
9. **Does the code distinguish `executeUpdate` from `commit`?**
10. **Are any necessary pending changes flushed at the right time?**
11. **Could managed entities become stale after the bulk operation?**
12. **Do you need `refresh`, `clear`, or a separate persistence context?**
13. **Are `updatedAt`/audit fields assigned explicitly if needed?**
14. **Is `@Version`/optimistic locking being bypassed?**
15. **Are any DB constraints or triggers affected?**
16. **Is there a second-level/query cache needing an invalidation strategy?**
17. **Are per-row events/outbox entries required?**
18. **If using Spring Data, are `@Modifying` and transactions configured properly?**
19. **Could the update volume cause lock contention or overly long transactions?**
20. **Have retry/idempotency and partial completion been designed?**
21. **Are indexes on WHERE predicates reasonable?**
22. **Are there integration tests covering boundary tenant/status/cutoff cases?**
23. **Are there tests for rollback and reading in a new context?**
24. **Are there concurrency tests while an Order is being paid?**
25. **Have generated SQL and execution plans been verified on the target DB/provider?**

## 41. Summary

~~~text
                  MANY ENTITIES NEED CHANGING
                          |
                          v
        Need per-entity lifecycle/domain logic?
                   /                 \
                 Yes                  No
                  |                    |
                  v                    v
        Managed entity update     JPQL bulk UPDATE
        + dirty checking               |
        + @Version                     |
        + callbacks                    |
                                        v
                           UPDATE EntityName alias
                           SET field = :value
                           WHERE scope/condition
                                        |
                                        v
                            setParameter(...) + executeUpdate()
                                        |
                             +----------+----------+
                             |                     |
                             v                     v
                        Transaction           Affected entity count
                        commit/rollback       (not a commit)
                             |
                             v
                    DB state may change,
                    managed state can become stale
                             |
                             v
                 Choose refresh/clear/new context
                 and appropriate concurrency/audit
~~~

Core principles:

1. **JPQL bulk UPDATE uses `UPDATE EntityName ... SET ... WHERE ...`**, operating on Java entity/attribute names rather than SQL tables/columns.
2. **Use `EntityManager.createQuery` and `Query.executeUpdate()`**, not `getResultList()`, for UPDATE statements.
3. **`executeUpdate()` returns the affected entity count**, which does not mean the transaction has committed.
4. **Bulk UPDATE avoids loading individual entities**, making it suitable for straightforward set-based changes and potentially reducing round trips and memory usage.
5. **Bulk UPDATE bypasses per-entity lifecycle callbacks and dirty checking**, and does not automatically invoke domain methods or `@PreUpdate`.
6. **The persistence context can become stale** if it holds entities modified by a bulk UPDATE; separate scopes or apply `refresh`/`clear` appropriately.
7. **Flush before bulk when pending changes must be synchronized; clear after bulk deliberately**, as `clear` discards unflushed changes and detaches other objects.
8. **Bulk UPDATE does not automatically manage `@Version`/optimistic locking like managed updates**, so concurrency control must be designed explicitly.
9. **`WHERE` and tenant scoping are the most critical safety boundaries**; missing conditions or faulty `AND`/`OR` precedence can modify far more data than intended.
10. **JPQL UPDATE does not support `JOIN` like JPQL `SELECT`**; use subqueries, `CriteriaUpdate`, or native SQL as appropriate.
11. **Spring Data JPA requires `@Modifying` on repository update queries** alongside a valid transaction; understand `clearAutomatically` and `flushAutomatically` options clearly.
12. **Caches, audits, outboxes, and DB triggers must be handled separately**; never assume a bulk query activates every entity lifecycle mechanism.
13. **Mass updates can hold locks and create large transactions**, so inspect SQL plans and design batching, retries, and idempotency.
14. **Test against the real database/provider**, covering transaction commit/rollback, stale state, tenant boundaries, and concurrency.

JPQL bulk UPDATE is an effective tool when updating many entities under a shared rule expressible directly in `SET` and `WHERE`. Using it safely means **going beyond writing a short UPDATE statement** to master everything JPA does not do for you: persistence context synchronization, lifecycle callbacks, optimistic locking, auditing, and update scope protection.
