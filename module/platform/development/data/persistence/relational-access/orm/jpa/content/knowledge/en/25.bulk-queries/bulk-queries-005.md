# Distinguishing Bulk Modifications from Per-Entity Managed Modifications

> **Topic:** Data Persistence Relational Access ORM JPA  
> **Knowledge Group:** Bulk Queries

When you need to change the status of 50,000 overdue orders, a JPA application has at least two implementation paths:

1. **Load each entity as managed, invoke a business method, and let JPA dirty checking persist changes.**
2. **Send a bulk UPDATE query directly to the database** using JPQL, `CriteriaUpdate`, or a corresponding repository API.

Both paths may produce the same final data in a very simple case, yet **they differ fundamentally in entity lifecycle, persistence context synchronization, optimistic locking, cascades, callbacks, transactions, and execution cost**.

First example:

~~~java
// Modifying each managed entity.
List<SalesOrder> orders = em.createQuery(
    """
    select o
    from SalesOrder o
    where o.status = :created and o.expiresAt < :now
    """,
    SalesOrder.class
)
.setParameter("created", OrderStatus.CREATED)
.setParameter("now", now)
.getResultList();

for (SalesOrder order : orders) {
    order.expire(now);
}
// Dirty checking translates changes into SQL on flush/commit.
~~~

Second example:

~~~java
// Bulk modification without loading SalesOrder entities.
int affected = em.createQuery(
    """
    update SalesOrder o
    set o.status = :expired,
        o.closedAt = :now
    where o.status = :created
      and o.expiresAt < :now
    """
)
.setParameter("expired", OrderStatus.EXPIRED)
.setParameter("created", OrderStatus.CREATED)
.setParameter("now", now)
.executeUpdate();
~~~

**Bulk UPDATE does not call `expire(now)` on each `SalesOrder`**, nor does it automatically update already-managed `SalesOrder` instances in RAM with the new status. In return, it can process many rows via a single corresponding SQL statement without instantiating thousands of Java entities.

This lesson builds the mental model for choosing the right technique for each goal, illustrated with **Jakarta Persistence (JPA)**, JPQL bulk DML, Criteria API, and Spring Data JPA. The examples mainly use the `SalesOrder` entity to maintain business consistency.

## 1. Mental Map: Two Paths for Modifying Data

~~~text
Requirement: modify overdue orders
                    |
        +-----------+-----------+
        |                       |
        v                       v
   Per entity              Bulk DML query
        |                       |
 SELECT / find           JPQL UPDATE/DELETE
        |                 CriteriaUpdate/Delete
        v                       |
 Managed SalesOrder             |
        |                       |
 domain method                  |
        |                       |
 dirty checking                 |
        |                       |
        +-------> SQL <---------+
                   |
                   v
           Database transaction
                   |
            commit / rollback
~~~

On the **managed entity** side, JPA tracks Java instances and translates state changes into SQL. On the **bulk DML** side, the query directly specifies which database rows will be updated/deleted. Both can still run inside a transaction, yet bulk DML **skips most of the per-entity lifecycle mechanisms of managed entities**.

### 1.1. Quick Comparison Table

| Aspect | Per-Entity Managed Modification | Bulk UPDATE/DELETE |
|---|---|---|
| Loading entities into Java | Usually yes | Not required |
| Dirty checking | Yes, for managed entities | Does not apply to bulk-processed rows |
| Invoking domain methods | Can be executed per entity | Not automatically invoked |
| `@PreUpdate` / `@PreRemove` | Per corresponding lifecycle callback | Not invoked per entity by bulk DML |
| Entity listeners/auditing | Per JPA lifecycle | Not automatically run per entity |
| `@Version` | Provider checks on update/remove of versioned entities | Does not automatically enforce row-level optimistic locking |
| `CascadeType.REMOVE` | Can apply via `em.remove` per mapping | Does not run ORM cascade like `em.remove` |
| `orphanRemoval` | Per changes to managed associations | Does not automatically run collection lifecycle |
| Persistence context after change | Tracks managed state | May hold stale entities |
| Number of SQL statements | Potentially many UPDATE/DELETEs, batching per provider | Usually one SQL DML per bulk query |
| Affected row count | Per number of entities processed/written | `executeUpdate()` returns count reported by JPA |
| Validation/domain invariants | Can be enforced in methods/entity lifecycle | Must be expressed/controlled separately |
| DB constraints/triggers | Still enforced | Still enforced |
| Transaction commit/rollback | Yes | Yes |
| Suitable for | Per-entity logic, aggregates, lifecycle | Simple set-based changes, high volume |

**Do not treat bulk as a faster but 100% equivalent version of an `em.remove` loop or dirty checking.** It has a different behavioral contract, so the decision must start from business correctness.

## 2. Data Model Used Throughout the Lesson

We use **`SalesOrder`**. An order in `CREATED` status has a confirmation deadline; once past that deadline, the system can transition it to `EXPIRED`.

### 2.1. `OrderStatus` Enum

~~~java
package com.example.order;

public enum OrderStatus {
    CREATED,
    CONFIRMED,
    CANCELLED,
    EXPIRED
}
~~~

### 2.2. `SalesOrder` Entity

~~~java
package com.example.order;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

@Entity
@Table(name = "sales_orders")
public class SalesOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    @Column(name = "version", nullable = false)
    private Long version;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 20)
    private OrderStatus status;

    @Column(name = "expires_at")
    private Instant expiresAt;

    @Column(name = "closed_at")
    private Instant closedAt;

    @Column(name = "archived_at")
    private Instant archivedAt;

    @Column(name = "total_amount", nullable = false,
            precision = 19, scale = 2)
    private BigDecimal totalAmount;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private List<SalesOrderLine> lines = new ArrayList<>();

    protected SalesOrder() {}

    public SalesOrder(
            Long tenantId,
            Instant expiresAt,
            BigDecimal totalAmount) {
        this.tenantId = Objects.requireNonNull(tenantId);
        this.expiresAt = expiresAt;
        this.totalAmount = Objects.requireNonNull(totalAmount);
        this.status = OrderStatus.CREATED;
    }

    public Long getId() { return id; }
    public Long getVersion() { return version; }
    public Long getTenantId() { return tenantId; }
    public OrderStatus getStatus() { return status; }
    public Instant getExpiresAt() { return expiresAt; }
    public Instant getClosedAt() { return closedAt; }
    public Instant getArchivedAt() { return archivedAt; }
    public BigDecimal getTotalAmount() { return totalAmount; }

    public void expire(Instant now) {
        Objects.requireNonNull(now);

        if (status != OrderStatus.CREATED) {
            throw new IllegalStateException(
                "Only CREATED orders can expire");
        }
        if (expiresAt == null || !expiresAt.isBefore(now)) {
            throw new IllegalStateException(
                "Expiration time has not passed yet");
        }

        status = OrderStatus.EXPIRED;
        closedAt = now;
    }

    public void archive(Instant now) {
        Objects.requireNonNull(now);

        if (status != OrderStatus.CANCELLED
                && status != OrderStatus.EXPIRED) {
            throw new IllegalStateException(
                "Only terminal orders can be archived");
        }

        archivedAt = now;
    }
}
~~~

The **`expire`** method represents a business rule. It does not merely set `status`: it checks the current status and deadline, then records `closedAt`.

### 2.3. `SalesOrderLine` Entity

~~~java
package com.example.order;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.util.Objects;

@Entity
@Table(name = "sales_order_lines")
public class SalesOrderLine {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private SalesOrder order;

    @Column(name = "sku", nullable = false)
    private String sku;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    @Column(name = "unit_price", nullable = false,
            precision = 19, scale = 2)
    private BigDecimal unitPrice;

    protected SalesOrderLine() {}

    public SalesOrderLine(
            SalesOrder order, String sku,
            int quantity, BigDecimal unitPrice) {
        this.order = Objects.requireNonNull(order);
        this.sku = Objects.requireNonNull(sku);
        this.quantity = quantity;
        this.unitPrice = Objects.requireNonNull(unitPrice);
    }

    public Long getId() { return id; }
}
~~~

This example only needs to illustrate the line–order relationship; when building a real aggregate, add helpers on `SalesOrder` to add/remove lines and synchronize both sides of the relationship.

### 2.4. Illustrative PostgreSQL Schema

~~~sql
CREATE TABLE sales_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    version BIGINT NOT NULL DEFAULT 0,
    tenant_id BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL,
    expires_at TIMESTAMPTZ,
    closed_at TIMESTAMPTZ,
    archived_at TIMESTAMPTZ,
    total_amount NUMERIC(19, 2) NOT NULL
        CHECK (total_amount >= 0)
);

CREATE INDEX idx_sales_orders_expiry
    ON sales_orders (tenant_id, status, expires_at);

CREATE TABLE sales_order_lines (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES sales_orders(id),
    sku VARCHAR(100) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(19, 2) NOT NULL
        CHECK (unit_price >= 0)
);
~~~

This is illustrative SQL; `IDENTITY` syntax, timestamp types, and indexes depend on the database. The **`version`** column is used to explain optimistic locking. With Hibernate and migration-managed schemas, ensure version initialization and updates match the `@Version` mapping.

### 2.5. Sample Dataset

| ID | Tenant | Status | expiresAt vs. now | archivedAt |
|---:|---:|---|---|---|
| 1 | 10 | CREATED | Past | NULL |
| 2 | 10 | CREATED | Future | NULL |
| 3 | 10 | CONFIRMED | Past | NULL |
| 4 | 10 | CREATED | Past | NULL |
| 5 | 20 | CREATED | Past | NULL |
| 6 | 10 | CANCELLED | Past | NULL |
| 7 | 10 | CREATED | NULL | NULL |
| 8 | 10 | CREATED | Past | Has timestamp |

If the business logic only processes **tenant 10, status CREATED, expiresAt before now, and not yet archived**, the orders to transition are **ID 1 and 4**. A query filtering only `status` + `expiresAt` while forgetting `tenant`/`archivedAt` can modify out-of-scope data.

## 3. Modifying Individual Managed Entities: Dirty Checking

When JPA loads a `SalesOrder` inside an active persistence context, the entity becomes **managed**. The provider tracks changes to persistent state and synchronizes them at flush/commit.

~~~java
SalesOrder order = em.find(SalesOrder.class, id);

order.expire(now);

// No need to call em.merge(order) if order is still managed.
// Flush/commit handles the changes via JPA mechanics.
~~~

A typical SQL update for a versioned entity might resemble:

~~~sql
UPDATE sales_orders
SET status = 'EXPIRED',
    closed_at = ?,
    version = ?
WHERE id = ?
  AND version = ?;
~~~

Actual SQL depends on the provider, update strategy, and which columns are dirty. The key point is that JPA can use the original version in `WHERE` to detect conflicts.

### 3.1. Spring `@Transactional` Service Example

~~~java
@Service
public class OrderLifecycleService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void expireOne(
            long tenantId, long orderId, Instant now) {

        SalesOrder order = em.find(
            SalesOrder.class, orderId);

        if (order == null
                || !order.getTenantId().equals(tenantId)) {
            throw new IllegalArgumentException(
                "Order does not exist in tenant");
        }

        order.expire(now);
    }
}
~~~

Validation of **`tenantId`** happens inside the service before applying the domain method. In real applications, `tenantId` must originate from server-side authentication/authorization context rather than trusting a client-submitted ID unconditionally.

Benefits:
- Invokes `expire` rules per order;
- `@Version` can detect stale writes;
- Applicable entity lifecycle callbacks can execute;
- Domain events/auditing can be coordinated in the service properly;
- Relationship/aggregate rules can be handled explicitly.

### 3.2. Entity-by-Entity Can Still Process a List

~~~java
@Transactional
public int expireSelected(
        long tenantId, List<Long> ids, Instant now) {

    int expired = 0;

    for (Long id : ids) {
        SalesOrder order = em.find(SalesOrder.class, id);

        if (order == null
                || !order.getTenantId().equals(tenantId)) {
            continue;
        }

        order.expire(now);
        expired++;
    }

    return expired;
}
~~~

This performs **multiple per-instance entity modifications**, not a single bulk UPDATE query. Even if the framework/driver batches the SQL UPDATE statements on flush, dirty checking and lifecycle semantics still apply to each managed entity.

### 3.3. Selecting Before Modifying Has Overhead

To invoke domain methods, code usually loads entities and sometimes associations. For 100,000 orders, this can cause:
- Many SELECTs;
- Many Java entity allocations;
- Large managed snapshots and persistence contexts;
- Many UPDATE statements;
- N+1 queries if domain methods read lazy relationships.

This can be improved with pagination, proper fetch plans, JDBC statement batching, and chunked flush/clear, yet it remains fundamentally different from bulk JPQL.

### 3.4. Managed Entities Do Not Need `save` Every Time

~~~java
SalesOrder managed = em.find(SalesOrder.class, id);
managed.expire(now);
~~~

There is no need to call **`repository.save(managed)`** just for JPA to detect changes. Spring Data JPA `save` has persist/merge semantics depending on entity state; for a managed entity inside a transaction, dirty checking already takes care of persistence.

### 3.5. Not Every Setter Generates an UPDATE

If a managed entity is reassigned the exact same existing value, the provider may detect no persistent state changed and emit no SQL UPDATE. Thus never claim "iterating over an entity always generates a SQL UPDATE" or that `@PreUpdate` is guaranteed to run if no actual update occurs.

## 4. Bulk JPQL UPDATE: Modifying Rows Without Loading Entities

JPA supports **bulk update statements** using JPQL:

~~~java
int affected = em.createQuery(
    """
    update SalesOrder o
    set o.status = :expired,
        o.closedAt = :now
    where o.tenantId = :tenantId
      and o.status = :created
      and o.expiresAt < :now
      and o.archivedAt is null
    """
)
.setParameter("expired", OrderStatus.EXPIRED)
.setParameter("created", OrderStatus.CREATED)
.setParameter("now", now)
.setParameter("tenantId", 10L)
.executeUpdate();
~~~

With the dataset, logically **ID 1 and ID 4** match. The **`affected`** value returned by `executeUpdate` is the number of entities reported updated per the API, not `List<SalesOrder>` and not a count of entities that became managed.

### 4.1. JPQL UPDATE Syntax

Conceptual form:

~~~text
UPDATE EntityName alias
SET alias.property = expression,
    alias.otherProperty = expression
WHERE predicate
~~~

Characteristics:
- Uses **entity name** `SalesOrder`, not the table `sales_orders` directly.
- Uses **persistent properties** `status`, `closedAt`, `tenantId`.
- Has no `SELECT` root.
- Input data uses named parameters.
- Calls **`Query.executeUpdate()`**, not `getResultList()`.
- Values are sent to the database without constructing managed entities per row.

### 4.2. Multiple Attributes Can Be Updated in One Statement

~~~java
em.createQuery(
    """
    update SalesOrder o
    set o.status = :status,
        o.closedAt = :closedAt
    where o.id = :id
    """
)
.setParameter("status", OrderStatus.CANCELLED)
.setParameter("closedAt", now)
.setParameter("id", id)
.executeUpdate();
~~~

Even when `WHERE` targets a single ID, **this is still a bulk UPDATE under JPA semantics**, not an entity update. Modifying only one row does not make JPA automatically run `@PreUpdate` or optimistic version checks.

### 4.3. Bulk UPDATE Can Use Expressions

Suppose an entity has an `Integer retryCount` field; it can be incremented directly in the DB:

~~~java
update JobTask t
set t.retryCount = t.retryCount + 1
where t.status = :waiting
~~~

This example assumes a `JobTask` entity with corresponding fields. It is a set-based atomic increment, avoiding reading `retryCount` into Java and adding 1, though you must still understand NULLs, overflow, concurrency, and business rules.

### 4.4. Comparisons with NULL Follow SQL Semantics

The condition:

~~~java
where o.expiresAt < :now
~~~

does not select orders whose `expiresAt` is NULL because the comparison evaluates to UNKNOWN. If business logic treats a NULL `expiresAt` as "never expires", this is right. If different semantics are intended, write an explicit predicate rather than treating NULL as a very distant or very early date.

### 4.5. Does Not Automatically Call Domain Methods

The bulk UPDATE at the start corresponds to the data transformation **status = EXPIRED, closedAt = now** for matching rows. It **does not run**:

~~~java
order.expire(now);
~~~

so any validation, auditing, calculation, domain event, or side effect existing only in `expire()` will not be invoked. If transition conditions are expressed only in Java code without being translated into `WHERE`/`SET` logic, bulk update risks breaking invariants.

## 5. Bulk JPQL DELETE vs. `EntityManager.remove`

To delete all orders archived before a cutoff timestamp:

~~~java
int deleted = em.createQuery(
    """
    delete from SalesOrder o
    where o.tenantId = :tenantId
      and o.archivedAt < :cutoff
    """
)
.setParameter("tenantId", 10L)
.setParameter("cutoff", cutoff)
.executeUpdate();
~~~

**Bulk DELETE operates directly on matching rows in the database**, without calling `em.remove` for each managed `SalesOrder`.

### 5.1. Deleting Individual Entities

~~~java
SalesOrder order = em.find(SalesOrder.class, id);

if (order != null) {
    em.remove(order);
}
~~~

With `em.remove(managed)`:
- `SalesOrder` transitions to the removed state in JPA;
- `CascadeType.REMOVE` or `CascadeType.ALL` can propagate to children per mapping;
- `@PreRemove`/`@PostRemove` and entity listeners can run;
- The ORM manages related deletions and SQL ordering;
- Version checks can apply to versioned entities.

### 5.2. Bulk DELETE Does Not Execute ORM Cascades

In the example, `SalesOrder` has:

~~~java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<SalesOrderLine> lines;
~~~

When deleting via `em.remove(order)`, `CascadeType.REMOVE` (included in `ALL`) deletes lines through the JPA lifecycle.

However:

~~~java
delete from SalesOrder o where o.id = :id
~~~

**does not trigger** `CascadeType.REMOVE` or `orphanRemoval` on individual `SalesOrderLine`s. If `sales_order_lines` still has an FK referencing the order and the DB lacks `ON DELETE CASCADE`, the DELETE statement may fail on the foreign key constraint.

### 5.3. Database Cascade Differs from JPA Cascade

If the FK is defined as:

~~~sql
FOREIGN KEY (order_id)
REFERENCES sales_orders(id)
ON DELETE CASCADE
~~~

the database can automatically delete child rows when deleting the parent. However, that is a **DB constraint cascade**, not a JPA lifecycle cascade; `@PreRemove` on children does not run automatically for database-executed DELETEs.

Do not migrate an application relying on JPA cascades to bulk DELETE merely assuming "cascades are configured" without checking which layer owns the cascade.

### 5.4. Soft Delete Is an UPDATE, Not a DELETE

Marking:

~~~java
update SalesOrder o
set o.archivedAt = :now
where o.tenantId = :tenantId
  and o.status in :terminalStatuses
  and o.archivedAt is null
~~~

is a soft-archiving bulk UPDATE, **not deleting the row**. Eligible terminal statuses must be defined by business rules.

In the example:

~~~java
List<OrderStatus> terminalStatuses = List.of(
    OrderStatus.CANCELLED,
    OrderStatus.EXPIRED
);
~~~

Even with `archivedAt`, the application must consistently filter out archived rows in all read queries if that is the policy. Bulk soft delete does not automatically append `WHERE archivedAt IS NULL` to every future JPQL query.

### 5.5. Deletion Can Involve Multiple Tables

If an Order aggregate consisting of Lines, Payments, Audit logs, and foreign keys must be deleted, choose one intentional strategy:
- Per-entity `em.remove` with JPA cascades and callbacks;
- Designed and tested DB `ON DELETE CASCADE`;
- Dependency-ordered deletion using multiple DML queries in one transaction;
- Dedicated archival/partitioning or batch cleanup.

Never run bulk DELETE on a parent and bypass FK errors by disabling constraints.

## 6. Biggest Difference: The Persistence Context Is Not Synchronized Automatically

Within a persistence context, JPA maintains an **identity map**: one database entity identity corresponds to one managed instance.

Suppose:

~~~java
SalesOrder order = em.find(SalesOrder.class, orderId);

System.out.println(order.getStatus()); // CREATED
~~~

Then bulk-update the database:

~~~java
em.createQuery(
    """
    update SalesOrder o
    set o.status = :expired,
        o.closedAt = :now
    where o.id = :id
    """
)
.setParameter("expired", OrderStatus.EXPIRED)
.setParameter("now", now)
.setParameter("id", orderId)
.executeUpdate();
~~~

The managed **`order`** object may still hold:

~~~java
order.getStatus() == OrderStatus.CREATED
~~~

even though the database was updated inside the transaction.

### 6.1. Why?

Bulk DML **does not iterate through every managed `SalesOrder` in Java to invoke setters**. The provider sends a DML statement to the DB and receives a row count; it is not obligated to update all corresponding Java objects in the persistence context.

~~~text
Persistence context before bulk:
SalesOrder#42 { status = CREATED }  [managed]

             bulk JPQL UPDATE
                      |
                      v
Database row #42 { status = EXPIRED }

Persistence context right after bulk:
SalesOrder#42 { status = CREATED }  [still managed, stale]
~~~

### 6.2. Calling `find` Again for the Same ID May Not Help

~~~java
SalesOrder same = em.find(SalesOrder.class, orderId);
~~~

If the context already holds `SalesOrder#42`, **`em.find`** may return the exact same old managed instance from the identity map:

~~~java
same == order // true within the same persistence context.
~~~

Hence calling `find` again without refreshing or clearing does not guarantee reading the new state produced by a bulk update.

### 6.3. Approach 1: Refresh a Managed Entity

~~~java
em.refresh(order);

System.out.println(order.getStatus()); // EXPIRED if DB wrote it.
~~~

**`em.refresh`** reloads a managed entity's state from the database. Use it when you must continue working with that exact reference and know a procedure/bulk update altered the row.

Notes:
- `refresh` is valid only for managed entities;
- It can overwrite unflushed Java changes;
- It issues a `SELECT`;
- It is not suitable for refreshing 100,000 managed entities;
- If bulk DELETE removed the row, `refresh` may raise an error because the entity no longer exists.

### 6.4. Approach 2: Clear the Entire Persistence Context

~~~java
em.clear();

SalesOrder reloaded =
    em.find(SalesOrder.class, orderId);
~~~

After `clear`, the old **`order`** becomes detached and `reloaded` is a fresh managed instance (if the row still exists). **`clear` affects the entire context**, not just the bulk-updated orders. References held outside remain Java objects, though no longer tracked by dirty checking.

### 6.5. Approach 3: Separate Transactions/Persistence Contexts

A service designed around separate units of work can:
1. Complete read/modify transactions first;
2. Execute bulk DML in a dedicated transaction;
3. Use a fresh persistence context for subsequent queries.

This reduces the risk of using stale entities, though atomicity and concurrency must be evaluated. Do not split transactions solely to avoid `clear` if business rules require everything to roll back together.

### 6.6. Stale State Affects More Than Getters

A bigger risk than displaying old values is continuing to mutate the stale **`order`** object:

~~~java
order.archive(now);
~~~

If the provider issues an UPDATE from the old snapshot without version protection, data can be overwritten or fail concurrency checks depending on mapping/provider. If `@Version` exists and bulk DML did not increment it, conflict detection can also be weakened.

**Do not continue using a stale managed entity after bulk DML** if it lies within the bulk modification scope; refresh the context or define clean transaction boundaries.

## 7. Safe Sequence: Flush Before Bulk, Clear After Bulk

A common pattern:

~~~java
em.flush();

int affected = em.createQuery(
    """
    update SalesOrder o
    set o.status = :expired,
        o.closedAt = :now
    where o.tenantId = :tenantId
      and o.status = :created
      and o.expiresAt < :now
    """
)
.setParameter("expired", OrderStatus.EXPIRED)
.setParameter("created", OrderStatus.CREATED)
.setParameter("tenantId", tenantId)
.setParameter("now", now)
.executeUpdate();

em.clear();
~~~

### 7.1. Why Flush Before?

If the context holds pending changes and bulk DML touches the same table/rows, **SQL ordering** can affect the outcome. Flushing before bulk ensures the DB sees pending changes the application intends to apply prior to the bulk statement.

Example:

~~~java
SalesOrder managed = em.find(SalesOrder.class, id);
// A domain method changed status, not yet flushed.

em.flush();
bulkUpdate(...);
~~~

Of course, **flush does not commit**: both sets of changes can still roll back with the transaction.

### 7.2. Why Not Clear Before Flushing?

~~~java
em.clear();
em.flush();
~~~

`clear` detaches managed entities from the context; unsynchronized pending changes can be lost from the write stream. To preserve them, flush before clearing.

### 7.3. Why Clear After Bulk?

After bulk, managed objects may no longer match the database. Clearing detaches them, forcing code to re-read via a clean context if needed.

However, `clear` also detaches **unrelated entities**, such as a `Customer` the service loaded for further work. Therefore, do not call `clear` inside a hidden helper without documenting the side effect.

### 7.4. Flush Mode AUTO Does Not Replace Explicit Design

Depending on flush mode and provider, JPA may auto-flush before a query. Still, when correctness depends on the order between managed entity UPDATEs and bulk DML, an **explicit flush** makes the flow easier to understand. Do not use `FlushModeType.COMMIT` hoping all pending state can safely be ignored.

### 7.5. Does Flushing After Bulk Fix Stale State?

No. **`em.flush()` after bulk does not automatically update Java instances**. It primarily synchronizes existing dirty managed state, even risking overwriting data if they are stale.

To fix stale state, use `refresh`/`clear` or a fresh persistence context. Flush pushes **Java managed → DB**, whereas `refresh` pulls **DB → managed Java** for an entity.

### 7.6. When a Service Has Multiple Related Steps

~~~text
A. Modify managed Customer
B. Bulk expire SalesOrders
C. Continue modifying Customer
D. Commit
~~~

If `clear` is called at B, `Customer` from A is also detached; changes at C will not be dirty-checked unless reloaded. Depending on business logic:
- Flush before B, clear after B, then re-find `Customer`;
- Or isolate B in another appropriate boundary/context;
- Or use targeted `refresh` instead of clearing the whole context when affected entities are few and scope is well-known.

## 8. `@Version`: How Does Optimistic Locking Differ?

For a versioned managed entity:

~~~java
@Version
private Long version;
~~~

JPA can use `version` in UPDATE statements to detect if someone else modified the entity since it was loaded.

### 8.1. Managed Updates Typically Check Version

Suppose:
- Transaction A loads `SalesOrder#42` at `version=5`.
- Transaction B loads `SalesOrder#42` at `version=5`.
- B updates/commits, advancing `version` to `6`.
- A attempts to save its `version=5` copy.

JPA logically generates SQL like:

~~~sql
UPDATE sales_orders
SET status = 'EXPIRED',
    version = 6
WHERE id = 42 AND version = 5;
~~~

If no row has `version=5`, the provider detects the stale write and raises **`OptimisticLockException`** at flush/commit or the appropriate point. The failed transaction must roll back; do not continue writing as if nothing happened.

### 8.2. Bulk UPDATE Does Not Automatically Apply `@Version`

~~~java
update SalesOrder o
set o.status = :expired
where o.id = :id
~~~

This query **does not automatically append**:

~~~sql
AND version = :expectedVersion
~~~

and does not auto-increment version using managed-entity optimistic locking mechanics. Having `@Version` on the entity class **does not turn bulk JPQL UPDATE into versioned per-entity updates**.

### 8.3. Manual Version Increment in Bulk

With a `Long` version, when design permits:

~~~java
int changed = em.createQuery(
    """
    update SalesOrder o
    set o.status = :expired,
        o.closedAt = :now,
        o.version = o.version + 1
    where o.tenantId = :tenantId
      and o.status = :created
      and o.expiresAt < :now
    """
)
.setParameter("expired", OrderStatus.EXPIRED)
.setParameter("created", OrderStatus.CREATED)
.setParameter("now", now)
.setParameter("tenantId", tenantId)
.executeUpdate();
~~~

This causes managed snapshots holding the old version to hit conflicts if they try to update afterward. However, this is a **manual version increment**—it does not mean JPA automatically checks the version of every bulk-updated row.

### 8.4. Version Predicate for Conditional Single-Row Update

If an API should update `SalesOrder#42` only while version is still 5:

~~~java
int changed = em.createQuery(
    """
    update SalesOrder o
    set o.status = :expired,
        o.closedAt = :now,
        o.version = o.version + 1
    where o.id = :id
      and o.tenantId = :tenantId
      and o.version = :expectedVersion
      and o.status = :created
    """
)
.setParameter("expired", OrderStatus.EXPIRED)
.setParameter("now", now)
.setParameter("id", orderId)
.setParameter("tenantId", tenantId)
.setParameter("expectedVersion", expectedVersion)
.setParameter("created", OrderStatus.CREATED)
.executeUpdate();

if (changed != 1) {
    // No row matched version/status/tenant;
    // do not assert immediately that it was only a version conflict.
    throw new IllegalStateException(
        "Order does not exist, has wrong status, or has changed");
}
~~~

This is the database **compare-and-set** pattern, useful for conditional transitions. Still, ensure:
- There is at most one row per ID;
- A result of `0` may be due to tenant, status, or version;
- `@PreUpdate`/domain methods are still bypassed;
- The context is refreshed after bulk;
- Proper transactions and DB constraints are used.

### 8.5. Incrementing Version Does Not Protect Multi-Row Invariants

A business rule like "do not oversell inventory across multiple orders" spans multiple rows. Incrementing `SalesOrder.version` does not protect `Product` stock. Design transactional locking, atomic conditional UPDATEs, constraints, or dedicated concurrency mechanisms for related data.

### 8.6. When Version Is Not an Integer

Providers/JPA can support other version types, such as timestamps. Do not use **`version + 1`** if version is not a compatible numeric type. Choose a strategy compatible with your provider and schema.

## 9. Entity Callbacks, Bean Validation, and Auditing

Modifying managed entities can go through JPA lifecycle events:

~~~java
@EntityListeners(OrderAuditListener.class)
@Entity
public class SalesOrder {
    // ...
}
~~~

Example listener:

~~~java
public class OrderAuditListener {

    @PreUpdate
    public void beforeUpdate(SalesOrder order) {
        // Illustrative lifecycle callback only.
    }

    @PreRemove
    public void beforeRemove(SalesOrder order) {
        // Illustrative lifecycle callback only.
    }
}
~~~

When JPA updates a managed entity via dirty checking, the corresponding callback can run. On `em.remove`, remove callbacks can run.

### 9.1. Bulk DML Does Not Invoke Per-Entity Callbacks

~~~java
update SalesOrder o
set o.status = :expired
where ...
~~~

does not load each `SalesOrder` to invoke `@PreUpdate` or `@PostUpdate` on each Java instance. Likewise, bulk DELETE does not invoke `@PreRemove`/`@PostRemove` per entity.

Consequences:
- Audit fields set via listeners will not be updated;
- Computation logic inside callbacks will not run;
- Checks tied to entity methods/listeners are bypassed;
- Lifecycle-integrated entity-level validation is not performed per row as in managed updates.

### 9.2. Database Constraints Still Run

If the table has:

~~~sql
CHECK (total_amount >= 0)
~~~

a bulk UPDATE setting a negative `total_amount` will be rejected by the DB just like any other write path. Database FK, `UNIQUE`, `CHECK`, `NOT NULL`, and triggers form a shared safeguard across all SQL statements.

However, **DB constraints do not replace all business invariants**, especially logic involving state machines, roles, off-DB actions, or multiple tables.

### 9.3. DB Triggers Differ from JPA Callbacks

A database trigger can fire when a bulk SQL UPDATE modifies rows, but it is a **database trigger**. It is not equivalent to a Java `@PreUpdate` method:
- Runs in a different environment;
- Has different permissions and error handling;
- Has different logging timing/granularity;
- Cannot directly access Java domain services;
- Applies across all SQL write paths.

If auditing is mandatory across ORM, manual SQL, and stored procedures, design a deliberate unified audit architecture: DB triggers, outbox, application services, or an appropriate combination.

### 9.4. Spring Data Auditing Does Not Automatically Update on Bulk DML

Annotations like **`@LastModifiedDate`** typically rely on auditing listeners/lifecycle callbacks. A bulk update does not automatically pass through those callbacks. When `changedAt`, `updatedAt`, or `modifiedBy` is required, assign it explicitly in the bulk statement:

~~~java
update SalesOrder o
set o.status = :expired,
    o.closedAt = :now,
    o.updatedAt = :now
where ...
~~~

This example assumes the entity has a persistent field `updatedAt`. If that field is not mapped, do not include it in the running query.

### 9.5. Domain Events Are Not Emitted Automatically Either

If **`expire(now)`** records a domain event or an application service emits an event per order, bulk UPDATE does not call that method. Never emit N events after a bulk operation solely from the affected count without knowing the actual IDs.

When reliable post-commit event publishing is required, consider:
- Selecting target IDs in an appropriate transaction and writing an outbox;
- Using an appropriate database transactional outbox;
- Designing a transition/batch event table;
- Separating the bulk job and idempotent/retryable event generation.

Do not send emails/webhooks based on `executeUpdate` returning a positive number **before the transaction commits successfully**.

## 10. Cascade, `orphanRemoval`, and Aggregate Invariants

With `SalesOrder` owning `SalesOrderLine`s, per-entity modifications let JPA apply aggregate lifecycle mappings.

### 10.1. `em.remove` and Cascade

~~~java
SalesOrder order = em.find(SalesOrder.class, id);

if (order != null) {
    em.remove(order);
}
~~~

With `cascade=ALL`, the provider handles removal of mapped children. Corresponding child callbacks can execute per lifecycle.

Bulk:

~~~java
delete from SalesOrder o
where o.id = :id
~~~

does not run ORM cascades. Thus if an FK in `sales_order_lines` references `order`, the delete statement may fail.

### 10.2. `orphanRemoval` Is a Managed Relationship Lifecycle

If a line is removed from a managed `SalesOrder`'s collection, `orphanRemoval=true` can delete the child on flush per mapping semantics. Bulk-updating `SalesOrder` status **does not inspect collections for orphans**.

Conversely, calling bulk DELETE on the parent does not automatically perform `orphanRemoval` on children. Do not confuse `orphanRemoval` with DB `ON DELETE CASCADE`.

### 10.3. Do Not Load an Entire Aggregate Just to Flip a Flag Unnecessarily

An order has 10,000 lines. If business logic only needs to set `archivedAt` once terminal status is reached and no special callbacks/cascades apply, fetching all `OrderLine`s to update one field can waste significant RAM and SQL.

However, if archiving is a transition that must:
- Reconcile balances;
- Generate credit notes;
- Validate each line;
- Emit an audit event per child;

then a simple bulk update is insufficient. **Choose based on aggregate invariants**, not the desire for "fewest queries".

### 10.4. Soft Delete and Dependent Data

If `SalesOrder` rows and lines are retained, bulk-updating `archivedAt` may be suitable. For physical deletion, protect FK integrity and retention/audit policies. A financial system may forbid hard-deleting orders even if SQL allows it.

### 10.5. Entity Callbacks Do Not Replace Authorization Either

Whether using managed entities or bulk DML, the service must verify which orders the user is authorized to modify. A bulk UPDATE can affect more tenants than intended simply by omitting `WHERE tenantId`. Do not rely on authorization checks inside a domain method if bulk execution skips that method.

## 11. Bulk DML Requires Transactions and Proper Interpretation of Execution Results

### 11.1. `executeUpdate` Is Only for Mutating Queries

~~~java
int affected = em.createQuery(
    """
    update SalesOrder o
    set o.status = :expired
    where o.status = :created
    """
)
.setParameter("expired", OrderStatus.EXPIRED)
.setParameter("created", OrderStatus.CREATED)
.executeUpdate();
~~~

**`affected`** is the number of entities updated or deleted per the `Query.executeUpdate` contract. With inheritance/table-per-class or multiple physical tables, the count of SQL statements and physical database rows may differ from the logical entity count reported.

Do not call `executeUpdate` on a `SELECT` expecting the query's row count. `SELECT` uses `getResultList`/`getSingleResult`.

### 11.2. Mutating Queries Require a Transaction

JPQL bulk UPDATE/DELETE executes within an appropriate transaction. Without a transaction, JPA may throw **`TransactionRequiredException`**. In a Spring service, call it inside an actually advised `@Transactional` method.

~~~java
@Transactional
public int expireBulk(...) {
    return em.createQuery("update ...")
             .setParameter(...)
             .executeUpdate();
}
~~~

This snippet is only a skeleton; the query and parameters should follow the earlier examples.

### 11.3. `executeUpdate` Is Not `commit`

~~~text
begin transaction
    |
    +-- executeUpdate() => affected = 500
    |
    +-- another operation fails
    |
    +-- rollback transaction
~~~

After rollback, **those 500 rows in the transaction are not committed**, even though `executeUpdate` returned `affected=500`.

Never report "500 orders permanently completed" based on `affected` before the transaction finishes successfully, especially if subsequent steps can fail.

### 11.4. Rollback Does Not Automatically Restore Java Objects

After rollback, managed/detached references held by the application may still hold old or mutated values in RAM; do not treat them as an accurate mirror of the DB. In a failed transaction workflow, reload inside a fresh persistence context/transaction.

### 11.5. Do Not Swallow Database Exceptions

A bulk DELETE violating an FK can mark the transaction rollback-only or fail. Never catch the error and continue executing further queries on a broken transaction. Roll back, classify the exception, and use a new transaction for retries if business rules allow.

### 11.6. Query Timeout and Lock Timeout

On large tables, bulk UPDATE can hold locks, block other transactions, or wait long. Depending on JPA provider/DB, query timeout hints and database lock timeouts can help:

~~~java
query.setHint("jakarta.persistence.query.timeout", 5000);
~~~

This specifies milliseconds via the JPA hint, though enforcement and cancel/rollback behavior depend on provider/driver/DB. Never assume a timeout guarantees the statement never touched the database; inspect transaction and commit state.

## 12. Spring Data JPA: `@Modifying` and `@Query`

Spring Data JPA provides repository methods for bulk JPQL:

~~~java
public interface SalesOrderRepository
        extends JpaRepository<SalesOrder, Long> {

    @Modifying
    @Query("""
        update SalesOrder o
        set o.status = :expired,
            o.closedAt = :now
        where o.tenantId = :tenantId
          and o.status = :created
          and o.expiresAt < :now
          and o.archivedAt is null
        """)
    int expireMatching(
        @Param("tenantId") Long tenantId,
        @Param("created") OrderStatus created,
        @Param("expired") OrderStatus expired,
        @Param("now") Instant now
    );
}
~~~

Key imports:
- **`org.springframework.data.jpa.repository.JpaRepository`**;
- **`org.springframework.data.jpa.repository.Modifying`**;
- **`org.springframework.data.jpa.repository.Query`**;
- **`org.springframework.data.repository.query.Param`**;
- **`java.time.Instant`**.

### 12.1. `@Modifying` Tells Spring Data This Is a Mutation

For `@Query` containing UPDATE/DELETE, **`@Modifying`** indicates that the method executes DML rather than reading a `List`/entity result. Return type can be `int`/`Integer` to receive the affected count, or `void` if the caller does not need it.

### 12.2. Running from a Service Transaction

~~~java
@Service
public class OrderMaintenanceService {
    private final SalesOrderRepository repository;

    public OrderMaintenanceService(
            SalesOrderRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public int expire(long authorizedTenantId, Instant now) {
        return repository.expireMatching(
            authorizedTenantId,
            OrderStatus.CREATED,
            OrderStatus.EXPIRED,
            now
        );
    }
}
~~~

**`authorizedTenantId`** must come from server-verified permissions/identity. The service transaction provides the rollback boundary on errors.

### 12.3. `clearAutomatically` and `flushAutomatically`

Spring Data `@Modifying` has two attributes:

~~~java
@Modifying(
    flushAutomatically = true,
    clearAutomatically = true
)
~~~

Meaning:
- **`flushAutomatically=true`**: triggers a persistence context flush before running the modifying query;
- **`clearAutomatically=true`**: clears the persistence context after executing the query.

In common Spring Data JPA versions, both options default to `false`. Do not assume `@Modifying` by default automatically flushes/clears as desired.

### 12.4. Auto-Clear Has a Broad Impact

Suppose a service loaded a managed `Customer`, then calls a repository bulk method with **`clearAutomatically=true`**—that `Customer` also becomes detached in the same `EntityManager`.

Do not enable `clearAutomatically` unconditionally on a repository method called mid-workflow if callers still rely on dirty checking for previously loaded entities.

### 12.5. `@Modifying` Does Not Restore Lifecycle Semantics

Even with:

~~~java
@Modifying(
    flushAutomatically = true,
    clearAutomatically = true
)
~~~

bulk UPDATE still:
- Does not call per-entity domain methods;
- Does not trigger `@PreUpdate` per row;
- Does not automatically apply `@Version` checks;
- Does not execute `CascadeType.REMOVE` for bulk DELETE.

These two attributes only manage the persistence context around the query; **they do not turn bulk into an entity-by-entity update**.

### 12.6. Derived Delete Methods and Bulk `@Query` Are Not Identical

Spring Data has derived delete methods that may **load entities and delete them one by one** to apply lifecycle/callbacks depending on implementation. Meanwhile:

~~~java
@Modifying
@Query("delete from SalesOrder o where o.archivedAt < :cutoff")
int deleteArchived(@Param("cutoff") Instant cutoff);
~~~

is a JPQL bulk DELETE with lifecycle-bypassing semantics.

**Do not infer from the word `delete` in a method name** that the repository takes the same deletion path. Distinguish derived delete, standard repository `delete`/`deleteAll`, and `@Query` bulk DML, and verify your Spring Data version.

### 12.7. `deleteAllInBatch` Also Differs from `deleteAll`

`JpaRepository` batch delete APIs are designed to issue bulk-like deletes and may skip cascades/lifecycle as analyzed; **`deleteAll`** may delete entity by entity. Read the contract of the corresponding API before choosing it for data with FKs or callbacks.

### 12.8. `saveAll` Is Not a JPQL Bulk UPDATE

~~~java
repository.saveAll(orders);
~~~

typically performs per-entity persist/merge in the repository implementation, with the ORM emitting SQL at flush/commit. With Hibernate JDBC batching enabled, multiple similar statements may be grouped at the driver level.

This remains **entity-oriented persistence**, not equivalent to:

~~~java
@Modifying
@Query("update SalesOrder o set o.status = :status where ...")
~~~

with respect to callbacks, versions, context, or performance.

## 13. `CriteriaUpdate` and `CriteriaDelete`: Bulk DML via Java API

JPA also offers **`CriteriaUpdate<T>`** and **`CriteriaDelete<T>`** to express bulk mutations without concatenating JPQL strings.

### 13.1. `CriteriaUpdate`

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaUpdate<SalesOrder> update =
    cb.createCriteriaUpdate(SalesOrder.class);

Root<SalesOrder> o = update.from(SalesOrder.class);

update.set("status", OrderStatus.EXPIRED)
      .set("closedAt", now)
      .where(
          cb.equal(o.get("tenantId"), tenantId),
          cb.equal(o.get("status"), OrderStatus.CREATED),
          cb.lessThan(o.<Instant>get("expiresAt"), now),
          cb.isNull(o.get("archivedAt"))
      );

int changed = em.createQuery(update).executeUpdate();
~~~

This corresponds to the JPQL bulk UPDATE in Section 4. **`CriteriaUpdate` also bypasses the managed-entity lifecycle**; writing it with Criteria does not automatically enable dirty checking.

### 13.2. `CriteriaUpdate` Specifies the Target Entity

~~~java
CriteriaUpdate<SalesOrder> update =
    cb.createCriteriaUpdate(SalesOrder.class);

Root<SalesOrder> root = update.from(SalesOrder.class);
~~~

`Root` describes the entity being updated. When calling `SET`, paths/attributes must match the entity mapping. `CriteriaUpdate` does not become a `CriteriaQuery` SELECT and has no `multiselect`/DTO projection.

### 13.3. `CriteriaDelete`

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaDelete<SalesOrder> delete =
    cb.createCriteriaDelete(SalesOrder.class);

Root<SalesOrder> o = delete.from(SalesOrder.class);

delete.where(
    cb.equal(o.get("tenantId"), tenantId),
    cb.lessThan(o.<Instant>get("archivedAt"), cutoff)
);

int deleted = em.createQuery(delete).executeUpdate();
~~~

If `archivedAt=NULL`, comparing **`archivedAt < cutoff`** yields UNKNOWN, so the row is not selected.

### 13.4. `CriteriaUpdate`/`CriteriaDelete` Have No Automatic Optimistic Locking

Like JPQL bulk DML, Criteria mutations do not automatically check versions on managed entities. If a version condition is wanted, declare it explicitly:

~~~java
update.where(
    cb.equal(o.get("id"), id),
    cb.equal(o.get("version"), expectedVersion)
);
~~~

and to increment a numeric version, set the corresponding expression in the same update per the mapping.

### 13.5. Using Criteria When Filters Vary Dynamically

For example:
- Archive only one tenant;
- Only a set of statuses;
- Only orders before a cutoff;
- Optionally exclude orders under legal hold.

`CriteriaBuilder` helps compose `Predicate` sets for validated conditions without string concatenation. Business invariants and authorization must still be coded explicitly.

### 13.6. Bulk DML Syntax Limitations

JPQL bulk UPDATE/DELETE has limits compared to dialect-specific SQL:
- Mutation target is a single entity abstract schema type;
- No arbitrary portable `JOIN UPDATE` syntax like `SELECT JOIN`;
- Subqueries in `WHERE` can support related-entity filtering;
- `ORDER BY`/`LIMIT` on bulk UPDATE/DELETE is not portable JPQL syntax;
- Forms like `UPDATE ... FROM`, `DELETE ... USING`, or `RETURNING` are SQL/database/provider-specific.

When extended syntax is needed, use native SQL inside a clear adapter with dialect tests, rather than assuming all SQL syntax works in JPQL.

## 14. Batch Entity Updates and JDBC Batching Differ from Bulk JPQL

A common mistake is treating every "batch/bulk" technique as identical.

### 14.1. Three Distinct Levels

| Technique | Core Behavior | Entity Lifecycle? |
|---|---|---|
| Loop over managed entities | Load/mutate each entity, dirty checking | Yes |
| JDBC batching of UPDATEs | Driver groups multiple ORM-generated statements | Still yes if sourced from managed entities |
| JPQL/Criteria bulk UPDATE | One set-based mutation query | Does not invoke per-entity lifecycle |

~~~text
Managed entities:
  UPDATE id=1
  UPDATE id=2
  UPDATE id=3
       |
       +-- JDBC batching can group and send to driver

JPQL bulk:
  UPDATE sales_orders
  SET status='EXPIRED'
  WHERE status='CREATED' AND expires_at < ...
       |
       +-- database processes rows matching WHERE
~~~

### 14.2. Hibernate JDBC Batching

Spring Boot example with Hibernate:

~~~properties
spring.jpa.properties.hibernate.jdbc.batch_size=50
spring.jpa.properties.hibernate.order_updates=true
~~~

This is Hibernate-specific configuration, not standard JPA. It can reduce round trips across many similar UPDATEs, but does not turn Java entity operations into a single JPQL bulk statement.

### 14.3. Batching Preserves Optimistic Locking and Callbacks

When Hibernate batches UPDATEs generated from managed entities, per-entity lifecycle and optimistic locking remain part of the ORM path. Conversely, bulk UPDATE—even as a single statement—bypasses those mechanisms unless the application expresses explicit replacements.

### 14.4. Chunked Flush/Clear When Processing Many Managed Entities

~~~java
int processed = 0;

for (Long id : ids) {
    SalesOrder order = em.find(SalesOrder.class, id);

    if (order != null) {
        order.expire(now);
        processed++;
    }

    if (processed > 0 && processed % 100 == 0) {
        em.flush();
        em.clear();
    }
}

if (processed % 100 != 0) {
    em.flush();
    em.clear();
}
~~~

This code illustrates processing a list of IDs. When the ID count is large, paginate/stream the IDs appropriately. If one order is invalid and `expire` throws an exception, roll back the transaction/chunk per policy rather than continuing to use a broken context.

**`clear` detaches all managed entities**, not just the last 100 processed orders. If a full `List<SalesOrder>` was loaded before the loop, after the first `clear` the remaining unprocessed elements also become detached, so subsequent edits are not tracked.

### 14.5. Flushing Every 100 Is Not Committing Every 100

A single transaction containing 100 flush/clear cycles can still roll back completely. To commit per chunk, establish transaction boundaries per chunk, checkpoints/idempotency, and accept partial success if business rules allow.

### 14.6. Why Is Bulk Usually Faster When Only Flipping Flags?

Bulk UPDATE can:
- Skip `SELECT`ing each entity;
- Skip instantiating managed entities;
- Reduce memory pressure;
- Reduce SQL round trips;
- Push set-based filtering and updating to the DB.

However, on very large tables, bulk can still take time, hold locks, generate WAL/redo logs, and impact replication. Never assume it is always faster across every workload.

## 15. Business Invariants: Which Conditions Can Move into `WHERE`?

Goal: transition `CREATED → EXPIRED` only if:
- Same tenant;
- Not yet archived;
- `expiresAt` is not NULL and before `now`;
- Status is still `CREATED`.

A bulk statement can guard the basic conditions:

~~~java
update SalesOrder o
set o.status = :expired,
    o.closedAt = :now
where o.tenantId = :tenantId
  and o.status = :created
  and o.expiresAt < :now
  and o.archivedAt is null
~~~

Each clause corresponds to a business predicate.

### 15.1. Order Changes Between SELECT and UPDATE

If code does:
1. SELECT all overdue `CREATED` IDs;
2. Another client CONFIRMs an order;
3. UPDATE that order to `EXPIRED` by ID without checking status;

it can overwrite the `CONFIRMED` status.

A bulk statement with `WHERE status=CREATED` is evaluated by the database inside the UPDATE statement itself, reducing the risk of overwriting a row whose status changed. Still, isolation and business concurrency policies must be evaluated.

### 15.2. Simple Conditions Suitable for Bulk

Typically include:
- Changing status based on current row conditions;
- Setting timestamps;
- Incrementing a counter via SQL expression;
- Marking archived;
- Normalizing a column via a deterministic formula;
- Deleting rows per retention policy when lifecycle cascades are unnecessary.

### 15.3. Conditions Hard to Move to Bulk

Examples:
- Permission checks over complex object/domain structures;
- Pricing calculations across many lines with rapidly changing rules;
- Emitting a distinct domain event per order;
- Calling an external API for each entity;
- Validations spanning multiple aggregates;
- Updating JPA associations with `orphanRemoval`;
- Handling per-entity optimistic conflicts with distinct error messages.

These cases may fit per-entity processing or a carefully engineered set-based DB workflow, rather than a simple status-UPDATE statement.

### 15.4. Using Two Phases When Both Speed and Logic Are Needed

One option:
1. Select IDs matching initial criteria;
2. Compute needed domain logic in Java in chunks;
3. Write a status/outbox table in an appropriate transaction;
4. Execute conditional bulk DML by IDs and version/status;
5. Inspect affected row counts;
6. Commit and process post-commit events.

However, guard against races between read and write phases, maintain proper transactions/locks/versions, and do not expect the initial ID count to always equal the bulk-updated row count under concurrent writes.

## 16. Bulk Updates in Multi-Tenant and Soft-Delete Systems

A single bulk DML statement can affect thousands of rows. Omitting one predicate can be far more severe than in a per-entity update.

### 16.1. Always Apply Row-Level Scope

~~~java
update SalesOrder o
set o.status = :expired,
    o.closedAt = :now
where o.tenantId = :authorizedTenantId
  and o.archivedAt is null
  and o.status = :created
  and o.expiresAt < :now
~~~

**`authorizedTenantId`** must come from security context/server authorization. Do not allow clients to pass arbitrary `tenantId` values for bulk updates without proper administrative privileges.

### 16.2. Soft Delete Is Not Automatically Enabled for Bulk Queries

When using `archivedAt` as a soft-delete flag, code must apply:
- `archivedAt IS NULL` in active queries;
- `archivedAt IS NOT NULL` or clear cutoffs in cleanup;
- Matching constraints and retention policies.

Hibernate-specific filters or `@SQLDelete` may behave specially with bulk DML. **Do not assume provider-specific entity filters/delete behaviors automatically apply to every JPQL bulk update/delete**; check documentation and test actual SQL.

### 16.3. Forgetting `WHERE` Is a Dangerous Mistake

~~~java
em.createQuery(
    "update SalesOrder o set o.status = :expired"
).setParameter("expired", OrderStatus.EXPIRED)
 .executeUpdate();
~~~

This query targets every `SalesOrder` in entity scope; it does not infer tenant, status, or time boundaries from the programmer's intent.

Encapsulate bulk mutations in business-named service methods accepting validated parameters, and prevent callers from passing arbitrary JPQL fragments.

### 16.4. Read-Only Transactions Are Unsuitable for Mutations

Spring `@Transactional(readOnly = true)` can affect flush mode/connection optimizations depending on provider and database. Do not use it on services executing bulk UPDATE/DELETE. Ensure write transactions are properly configured and applied via Spring proxies.

## 17. Differences in Locking and Concurrency

Bulk UPDATE is still a SQL UPDATE at the database, so it acquires locks and is subject to transaction isolation like other UPDATE statements. However, **how JPA manages concurrency** differs from per-entity updates.

### 17.1. Per-Entity Optimistic Locking

JPA relies on `@Version` on each `SalesOrder`. If an update's old version no longer matches, it can throw `OptimisticLockException`.

### 17.2. Conditional Bulk Update on Current State

The statement:

~~~sql
UPDATE sales_orders
SET status='EXPIRED'
WHERE status='CREATED'
  AND expires_at < :now;
~~~

is evaluated directly by the DB against matching rows at execution/isolation time. It can act as an atomic conditional state transition, yet lacks JPA's default callbacks or version checks.

### 17.3. Bulk Update Can Lock Many Rows

A 500,000-row bulk UPDATE can:
- Hold locks for a long time until commit;
- Grow transaction logs/WAL;
- Wait behind other transactions;
- Cause deadlocks if multiple jobs update rows in inconsistent orders;
- Slow down queries or replication depending on the DB.

For large tables, schedule/chunk work and measure on the target database; never treat "just one SQL statement" as resource-free.

### 17.4. Chunking by ID When Needed

Some databases support `UPDATE LIMIT` or `RETURNING`, but **portable JPQL bulk UPDATE has no `LIMIT`/`ORDER BY`**. You can:
1. Query a page of IDs using keyset pagination;
2. Bulk update with `WHERE id IN :ids` and business conditions;
3. Commit/clear at defined boundaries;
4. Advance to the next page of IDs.

Be careful when updating the exact attribute used for paging filters: `OFFSET` pagination can skip rows as the result set shrinks. Keyset pagination on immutable IDs is usually easier to control.

### 17.5. Chunked Commits Are No Longer All-or-Nothing

If each chunk commits separately:
- Chunk 1 succeeds;
- Chunk 2 succeeds;
- Chunk 3 fails;

the first two chunks remain persisted. You need checkpoints and idempotency. If business rules require the whole batch to be atomic, use a single appropriate transaction and accept the locking/log/duration trade-offs.

### 17.6. Retries Must Be Conditional

An UPDATE like:

~~~java
set status = :expired
where status = :created
~~~

can be idempotent at the status-transition level after commit: re-running it will not match rows already moved to `EXPIRED`. However, if the statement increments a counter:

~~~java
set retryCount = retryCount + 1
~~~

re-running it increments again. On timeouts where commit status is unknown, use an idempotency key/checkpoint or proper state guard rather than retrying blindly.

## 18. Handling Multiple Tables, Associations, and Related Updates

JPQL bulk UPDATE typically targets one entity type. Business rules, however, may require modifying multiple tables together.

### 18.1. Case Where Only Parent Status Changes

If `SalesOrder` merely transitions from `CREATED` to `EXPIRED` and lines need no changes, bulk UPDATE on `SalesOrder` may suffice.

### 18.2. Case Where Child Rows Must Also Be Handled

If expiring an order must:
- Set `reservedQuantity=0` on each line;
- Return stock to `Product.stock`;
- Write ledger entries;
- Create notifications;

then a single bulk UPDATE on the parent is insufficient. You need a transactional workflow with multiple DML operations or aggregate processing via domain methods to uphold all invariants.

### 18.3. Related SQL Updates Require Ordering

When using multiple bulk statements:
1. Update child state;
2. Update parent;
3. Insert audit/outbox;
4. Commit;

ordering depends on FK constraints and business rules. You may need to check affected row counts to detect missing or changed data. Do not rely on ORM cascades because bulk bypasses lifecycle.

### 18.4. Do Not Write Arbitrary `JOIN UPDATE` Clauses in JPQL

Some DBs support **`UPDATE ... FROM ... JOIN`**, yet JPQL bulk update has restricted grammar. Subqueries in `WHERE` can be used where supported:

~~~java
update SalesOrder o
set o.status = :expired
where o.id in (
    select x.id
    from SalesOrder x
    where x.tenantId = :tenantId
      and x.expiresAt < :now
)
~~~

This example only illustrates subqueries and is unnecessary compared to direct predicates in this particular case. For complex update-from-join logic, use native SQL when justified and document the dialect dependency.

### 18.5. Avoid Aggregating Across a To-Many Join and Updating Incorrectly

An Order with 3 Lines can produce 3 rows in a `JOIN`. A sum based on a `JOIN` without proper grouping can multiply values. If bulk DML relies on aggregates, verify subqueries, join cardinality, and constraints to prevent unintended updates.

## 19. Caches and Stale Data

### 19.1. First-Level Cache

The persistence context is the `EntityManager`'s first-level cache. Bulk DML **does not automatically synchronize corresponding managed instances**.

Use:
- `refresh` for a few entities;
- `clear` to detach the entire context;
- A new transaction-scoped `EntityManager` for post-bulk workflows.

### 19.2. Second-Level Cache

If the provider enables a second-level cache, bulk mutations may require cache invalidation/eviction. Modern providers perform some automatic invalidation for DML they generate, yet **do not assume every native SQL path, stored procedure, or bulk DML synchronizes caches in a completely portable way**.

Check your provider/version and cache configuration. Do not treat `em.clear()` as an L2 cache clear command: `clear` affects only the persistence context.

### 19.3. Query Cache

If query caching is enabled, bulk DML can leave cached results stale if invalidation is mishandled. In Hibernate, query-cache synchronization typically involves table/query spaces and provider mechanisms. For native SQL or procedures, declare/evict explicitly as supported by your provider.

### 19.4. When Should Caching Not Be Enabled?

For tables with frequently changing status, L2/query caching may not yield expected benefits. Measure hit ratios and invalidation costs rather than simply adding evictions after every bulk update.

## 20. Detailed Comparison Through Two Services

### 20.1. Service A: Per-Entity Transition

~~~java
@Service
public class OrderExpirationEntityService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public int expireBatch(
            long tenantId, Instant now, int pageSize) {

        List<SalesOrder> orders = em.createQuery(
            """
            select o
            from SalesOrder o
            where o.tenantId = :tenantId
              and o.status = :created
              and o.expiresAt < :now
              and o.archivedAt is null
            order by o.id
            """,
            SalesOrder.class
        )
        .setParameter("tenantId", tenantId)
        .setParameter("created", OrderStatus.CREATED)
        .setParameter("now", now)
        .setMaxResults(pageSize)
        .getResultList();

        for (SalesOrder order : orders) {
            order.expire(now);
        }

        return orders.size();
    }
}
~~~

Pros:
- Every order passes through `expire(now)`;
- JPA manages `@Version`;
- Lifecycle callbacks can be used;
- Per-Order logic can be added.

Cons:
- Loads entities;
- Updates many rows along the ORM path;
- Requires paging/flush/clear orchestration on very large sets;
- `@Transactional` wraps only one page in the example, not all pages automatically.

### 20.2. Service B: Bulk Transition

~~~java
@Service
public class OrderExpirationBulkService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public int expireAll(
            long tenantId, Instant now) {

        em.flush();

        int affected = em.createQuery(
            """
            update SalesOrder o
            set o.status = :expired,
                o.closedAt = :now,
                o.version = o.version + 1
            where o.tenantId = :tenantId
              and o.status = :created
              and o.expiresAt < :now
              and o.archivedAt is null
            """
        )
        .setParameter("expired", OrderStatus.EXPIRED)
        .setParameter("created", OrderStatus.CREATED)
        .setParameter("tenantId", tenantId)
        .setParameter("now", now)
        .executeUpdate();

        em.clear();
        return affected;
    }
}
~~~

Pros:
- Does not load every `SalesOrder`;
- Fewer Java allocations;
- One set-based statement handles many rows;
- Manually increments version per documented policy.

Cons:
- Does not call `expire(now)`;
- Does not run entity callbacks;
- Does not apply ORM cascade/`orphanRemoval`;
- `clear` affects the entire persistence context;
- Can create large locks/transaction logs;
- Still requires ensuring accurate business predicates.

### 20.3. The Two Services Are Not Fully Equivalent

Even though both set status to `EXPIRED` and populate `closedAt`, `EntityService` can enforce extra validations in `expire(now)` or listeners. `BulkService` executes only the conditions and `SET` clauses explicitly written in JPQL.

If business rules change (for instance, checking for incomplete payments), both write paths must be kept consistent, or bulk execution must be restricted to allowed business scenarios.

### 20.4. Do Not Analyze Performance Just by Counting Lines of Java

A 10-line method can produce a very heavy SQL query. A 50-line method can execute 100 SQL statements efficiently in a JDBC batch. Measure:
- DB execution plans;
- SQL statement count and JDBC round trips;
- Row counts;
- Heap/GC;
- Locks and transaction duration;
- Optimistic conflict rates;
- Data/audit correctness.

## 21. Common Mistakes

| Symptom | Cause | Resolution |
|---|---|---|
| Entity still has old status after bulk | Persistence context not synchronized | `refresh`/`clear` or fresh context |
| Re-running `find` returns old object | Identity map retains managed instance | `clear` or `refresh` first |
| Edits to `Customer` not saved after `clear` | `clear` detaches all managed entities | Re-find managed `Customer` |
| `clear` before `flush` loses changes | Pending changes detached | `flush` before `clear` |
| `em.flush` after bulk does not update object | Flush is not refresh | `refresh`/`clear` |
| `@PreUpdate` does not run | Bulk bypasses JPA callbacks | Use per-entity or explicit audit |
| `@LastModifiedDate` unchanged | Entity listener not invoked | Set timestamp in bulk or DB trigger |
| `@Version` not incremented | Bulk does not auto-optimistic-lock | Manual version increment/`WHERE` version if appropriate |
| Concurrent update overwrites | Missing version/status predicate | Conditional UPDATE, version policy |
| Bulk DELETE fails with FK error | ORM cascade does not run | Delete children intentionally/DB cascade/per-entity |
| Child `@PreRemove` does not run | DB or bulk delete bypasses callbacks | Use lifecycle or separate audit mechanism |
| Query modifies wrong tenant | `WHERE` missing `tenantId` | Mandatory security predicate |
| Fails to exclude archived | Missing `archivedAt IS NULL` | Apply consistent policy |
| Calling `executeUpdate` without transaction | No active transaction | `@Transactional`/transaction boundary |
| `executeUpdate` returns 500 then rolls back | Confused `affected` with `committed` | Wait for transaction commit |
| `getResultList` on UPDATE | Wrong API for mutation | `executeUpdate` |
| `saveAll` slower than bulk | `saveAll` persists/merges per entity | Pick right technique/JDBC batching |
| `@Modifying` does not auto-clear | `clearAutomatically` defaults to false | Enable deliberately or manage context |
| `@Modifying` clear loses managed work | Clears entire context | Flush first, design boundaries |
| Derived delete differs from bulk delete | Different implementation paths | Verify repository method contract |
| JOIN produces wrong COUNT/SUM | Row multiplication across to-many | Count at right entity/grain |
| Bulk fails to record domain events | Business method not called | Outbox/audit/separate flow |
| Retry increments counter twice | Non-idempotent DML | Status/unique/idempotency key |
| Transaction holds locks too long | Bulk too large | Chunk if business rules allow |
| `OFFSET` pagination skips rows | Update alters filter predicate | Keyset pagination by ID |
| DB cache returns stale data | Insufficient provider cache invalidation | Check L2/query cache |
| Version conflict after bulk | Managed entity holds old version | `refresh`/`clear`, handle conflicts |
| Soft delete becomes hard delete | Confused `archivedAt` UPDATE with DELETE | Define explicit policy |
| DB constraint failure | DML violates FK/CHECK/UNIQUE | Fix logic/transaction, never drop constraints |

## 22. Integration Testing: Distinguishing the Two Mechanisms

Unit tests merely inspecting generated JPQL strings cannot prove lifecycle callbacks, `@Version`, and real database state. Write integration tests using a production-like provider and database.

### 22.1. Testing Managed Update Through Lifecycle

For example, with a listener tracking `@PreUpdate` or mapped audit fields:
1. Persist a `CREATED` `SalesOrder`.
2. Flush/clear.
3. Load managed `SalesOrder`.
4. Call `expire(now)`.
5. Flush.
6. Assert status is `EXPIRED` and version changed.
7. Assert callbacks/auditing per design.
8. Roll back or clean up fixture.

Do not assert a callback must run if no actual UPDATE occurred; ensure test data produces a state transition.

### 22.2. Testing Bulk Updates DB Without Updating Java Instance

~~~java
@Test
void bulkUpdateLeavesManagedOrderStaleUntilRefresh() {
    SalesOrder managed =
        em.find(SalesOrder.class, testOrderId);

    assertEquals(OrderStatus.CREATED, managed.getStatus());

    int changed = em.createQuery(
        """
        update SalesOrder o
        set o.status = :expired
        where o.id = :id
        """
    )
    .setParameter("expired", OrderStatus.EXPIRED)
    .setParameter("id", testOrderId)
    .executeUpdate();

    assertEquals(1, changed);

    // Bulk DML does not automatically call setters on managed instance.
    assertEquals(OrderStatus.CREATED, managed.getStatus());

    em.refresh(managed);

    assertEquals(OrderStatus.EXPIRED, managed.getStatus());
}
~~~

Example assumes JUnit 5, an `EntityManager` inside a transaction, and a fixture `testOrderId` in `CREATED` status. The test shows the separation between **DB state** and **managed Java state**.

### 22.3. Testing Clear After Bulk

~~~java
@Test
void clearAfterBulkDetachesOldReference() {
    SalesOrder old = em.find(
        SalesOrder.class, testOrderId);

    em.createQuery(
        "update SalesOrder o set o.status = :status where o.id = :id"
    )
    .setParameter("status", OrderStatus.EXPIRED)
    .setParameter("id", testOrderId)
    .executeUpdate();

    em.clear();

    assertFalse(em.contains(old));

    SalesOrder reloaded =
        em.find(SalesOrder.class, testOrderId);

    assertNotSame(old, reloaded);
    assertEquals(OrderStatus.EXPIRED, reloaded.getStatus());
}
~~~

### 22.4. Testing `@Version` Differences

Create a `SalesOrder` with version V:
- Update via managed entity, flush; assert version increments;
- Reset fixture, bulk UPDATE only status; assert version does not auto-increment;
- Reset fixture, bulk UPDATE with `version = version + 1`; assert increment;
- Test a writer holding an old version snapshot trying to update after bulk incremented version; expect optimistic conflict per provider.

To test real concurrency, use two independent `EntityManager`s/transactions; the same persistence context does not properly simulate stale snapshots.

### 22.5. Testing That Entity Callbacks Are Not Called by Bulk

Create a test-appropriate listener/counter or audit field, avoiding thread-unsafe global mutable state. Compare:
- Managed update triggers callback;
- Bulk UPDATE does not trigger JPA entity callback;
- Database triggers may still run if defined in the DB schema.

### 22.6. Testing `em.remove` Cascade vs. Bulk DELETE

Create a `SalesOrder` with two `SalesOrderLine`s:
1. Test `em.remove(order)` with `cascade=ALL`, flush; assert parent/children removed per mapping.
2. Recreate fixture; attempt bulk DELETE on parent when FK restricts; expect DB constraint rejection, or if FK has `ON DELETE CASCADE`, DB deletes children.
3. Assert child `@PreRemove` was not invoked by DB cascade/bulk DELETE.

Do not run bulk DELETE tests on a database with FKs disabled, as that hides errors production must prevent.

### 22.7. Testing Rollback

Inside a transaction:
1. Bulk UPDATE a set of orders.
2. Receive affected count.
3. Intentionally roll back.
4. Open a new transaction/context.
5. Query the DB to verify rows retain no uncommitted changes.

Do not use managed objects from before rollback as the source of truth.

### 22.8. Testing Tenant Isolation and Status Predicates

Fixture includes:
- Tenant 10 overdue `CREATED`;
- Tenant 20 overdue `CREATED`;
- Tenant 10 overdue `CONFIRMED`;
- Tenant 10 non-overdue `CREATED`;
- Tenant 10 archived `CREATED`.

Run bulk for tenant 10 and assert only rows matching tenant/status/time/archived were updated. This test is more important than merely asserting `affected > 0`.

### 22.9. Testing Spring Data `@Modifying`

When using `@Modifying(clearAutomatically=true, flushAutomatically=true)`:
- Load a managed entity beforehand;
- Have another pending change;
- Invoke the modifying query;
- Verify flush before and clear after per policy;
- Ensure callers do not continue mutating detached instances;
- Test transaction rollback on query failure.

### 22.10. Controlled Performance Testing

Prepare a sufficiently large dataset and compare per-entity + JDBC batching against bulk update:
- Same business conditions and constraints;
- Equivalent row count;
- Documented cache/transaction setup;
- Measure SQL count, execution time, DB load, and heap;
- Do not extrapolate from one tiny run to claim bulk is always better.

## 23. Practice Exercises

### Exercise 1. Identifying the Two Mechanisms

Given:

~~~java
List<SalesOrder> orders = em.createQuery(
    "select o from SalesOrder o where o.status = :status",
    SalesOrder.class
).setParameter("status", OrderStatus.CREATED)
 .getResultList();

orders.forEach(o -> o.expire(now));
~~~

and:

~~~java
em.createQuery(
    "update SalesOrder o set o.status = :status where ..."
).setParameter("status", OrderStatus.EXPIRED)
 .executeUpdate();
~~~

Explain differences in loaded entity count, dirty checking, `@PreUpdate`, `@Version`, and business methods.

### Exercise 2. Writing a Fully Scoped Bulk UPDATE

From the dataset, expire only orders of tenant 10, `CREATED`, `expiresAt` before `now`, and `archivedAt` NULL. Write the JPQL and `setParameter` calls. Predict which IDs are updated.

### Exercise 3. Missing Tenant Mistake

A bulk UPDATE lacks **`o.tenantId = :tenantId`**. In the dataset, which rows of another tenant could be modified? Propose how to enforce an authenticated scope in the service.

### Exercise 4. `WHERE` with NULL

A `SalesOrder` has `expiresAt` NULL. Does **`expiresAt < :now`** select it? If NULL means "never expires", is the current logic right? Explain three-valued logic (`TRUE`/`FALSE`/`UNKNOWN`).

### Exercise 5. Flush Before Bulk

A service modifies a managed `SalesOrder` without flushing, then runs a bulk UPDATE on the same table. Why can SQL order affect the outcome? Write the `flush → bulk → clear` flow.

### Exercise 6. Clear Affecting Entities Outside the Batch

A managed `Customer` was loaded before bulk-updating Orders. A repository `@Modifying(clearAutomatically=true)` runs and then the service continues modifying `Customer`. Why might post-clear edits not be saved? Propose how to re-find the managed `Customer`.

### Exercise 7. Refresh After Bulk

A managed `SalesOrder` has status `CREATED`. A bulk UPDATE sets status `EXPIRED` in the DB. Why might `em.find` with the same ID still return `CREATED`? Use `em.refresh` and explain the difference between `refresh` and `clear`.

### Exercise 8. `@Version` Does Not Auto-Increment

With `version=5`, run a bulk UPDATE changing only `status`. What happens to `version` in the DB if the query does not set `version`? Compare with managed updates. Write a bulk version containing **`version = version + 1`**.

### Exercise 9. Optimistic Compare-and-Set

Write a bulk UPDATE for one ID with `version=:expectedVersion` and `status=CREATED`. If `executeUpdate` returns `0`, what causes besides version conflict could apply?

### Exercise 10. Callbacks and Auditing

A `@PreUpdate` listener sets `updatedAt`. Why does bulk UPDATE not update `updatedAt` via the listener? Write a bulk `SET updatedAt=:now` and explain why it does not replace all domain audit logic.

### Exercise 11. Cascade REMOVE

A `SalesOrder` has 3 Lines and `cascade=ALL`. Compare `em.remove(order)` with JPQL `delete from SalesOrder`. With FK restrict, which case fails? With DB `ON DELETE CASCADE`, does child `@PreRemove` run?

### Exercise 12. Soft Delete

Write a bulk UPDATE setting `archivedAt` for `CANCELLED`/`EXPIRED` orders. How does this differ from bulk DELETE? How must subsequent `SELECT` queries filter so archived orders stay hidden?

### Exercise 13. `CriteriaUpdate`

Use `CriteriaBuilder.createCriteriaUpdate(SalesOrder.class)` to set status `EXPIRED` and `closedAt=now` with tenant/status/expiresAt/archivedAt predicates. Call `executeUpdate`. Does it use dirty checking?

### Exercise 14. `CriteriaDelete`

Create a `CriteriaDelete<SalesOrder>` deleting rows archived before a cutoff. Write criteria `WHERE` including tenant. Explain why FK/cascades must still be considered.

### Exercise 15. Spring Data `@Modifying`

Declare a repository `@Query` bulk update method with `@Modifying(flushAutomatically=true, clearAutomatically=true)` returning `int`. Call from a `@Transactional` service. What do the two `@Modifying` attributes solve, and what do they **not** solve?

### Exercise 16. `saveAll` vs. Bulk UPDATE

Why is `repository.saveAll(List<SalesOrder>)` not equivalent to a JPQL UPDATE statement? With `hibernate.jdbc.batch_size=50`, do callback and version semantics still differ from bulk?

### Exercise 17. Updating 100,000 Rows

Compare:
1. Loading entities, calling domain methods, flush/clear every 100;
2. One bulk UPDATE;
3. Chunked bulk UPDATEs by ID across multiple transactions.

Discuss memory, DB locks, rollback scope, idempotency, validation, and correctness.

### Exercise 18. `OFFSET` Pagination Skipping Rows

A query pages `CREATED` orders with `OFFSET`, changing status to `EXPIRED` after each page. Why can subsequent pages skip rows? Propose keyset pagination by stable ID.

### Exercise 19. Business Events

Domain method `expire()` emits a domain event; bulk UPDATE does not invoke that method. How do you ensure each transition emits an event exactly once after commit? Outline a transactional outbox or idempotent batch event mechanism.

### Exercise 20. Affected Count and Rollback

Bulk UPDATE returns `affected=500`, then the transaction rolls back. How many orders were committed? Design progress reporting that distinguishes matched/affected/flushed/committed.

### Exercise 21. Bulk Across Multiple Tables

Expiring a `SalesOrder` must release reserved stock, update line statuses, and write an audit entry. Is a single bulk UPDATE on the parent sufficient? Propose a transactional workflow and how to protect concurrency/constraints.

### Exercise 22. To-Many JOIN Distorting Numbers

An Order has 3 Lines and 4 Tags. An aggregate query joins both collections and sums order totals. Why can the result be multiplied 12-fold? Why is `SUM(DISTINCT amount)` not a general solution?

### Exercise 23. Cache Consistency

Bulk UPDATE inside an `EntityManager` already holding a managed `SalesOrder`, with second-level cache enabled. Distinguish the effects of `em.clear`, `em.refresh`, L2 eviction, and provider-specific cache invalidation.

### Exercise 24. Choosing by Business Need

Choose an approach for:
- Marking one million retention-expired logs as archived;
- Transferring funds between accounts with complex rules;
- Deleting an Order with Lines requiring `@PreRemove` auditing;
- Expiring thousands of Orders by status/time conditions;
- Updating one `SalesOrder` via HTTP PATCH with client version;
- Incrementing a counter atomically.

Explain trade-offs rather than merely picking the approach with the fewest lines of code.

### Exercise 25. Writing Your Own Integration Tests

Create a multi-tenant/status `Orders` fixture with one pre-loaded managed entity, an audit callback, and `@Version`. Design tests for:
- Per-entity update and optimistic locking;
- Bulk update affected count;
- Stale managed entity;
- Flush/clear;
- Bulk skipping callbacks;
- Manual version increment;
- FK restrict on bulk DELETE;
- Rollback not committing;
- Tenant isolation.

## 24. Technique Selection Table by Goal

| Goal | Preferred Technique to Consider | Reason |
|---|---|---|
| Modify one entity via business method | Load managed + mutate | Domain rules/dirty checking/version |
| Modify many entities with per-entity rules | Per-entity in chunks | Enforces individual invariants/callbacks |
| Flip same status across many rows | JPQL bulk UPDATE | Set-based, avoids loading entities |
| Delete parent with ORM cascades and callbacks | `em.remove` per aggregate | Lifecycle matches mapping |
| Delete huge independent logs | Bulk DELETE/chunked SQL | Efficient, no managed graph needed |
| Mark soft delete | Bulk `archivedAt` UPDATE or per-entity method | Depends on callbacks/domain policy |
| Single-row conditional update by `expectedVersion` | Bulk compare-and-set or managed entity | Clear version/status predicates |
| Increment counter via atomic DB expression | Conditional bulk UPDATE | Avoids read-modify-write race if designed properly |
| Batch SQL with callbacks/`@Version` | Managed entities + JDBC batching | Optimizes round trips, preserves lifecycle |
| Complex FK/child rules | Per-entity or designed DB workflow | Do not rely on ORM cascades in bulk |
| Dynamic bulk update with varied filters | `CriteriaUpdate` | Dynamic predicates, still bulk semantics |
| Repository `@Query` UPDATE/DELETE | `@Modifying` + `@Transactional` | Mutation via Spring Data |
| Import/cleanup millions of rows with checkpoints | Chunked transactions + idempotency | Controls long transactions |
| Need post-commit domain events | Per-entity/outbox workflow | Bulk does not emit per-row events |
| Data with tenant/soft-delete policies | Mandatory `WHERE` predicates | Prevents out-of-scope mutations |

## 25. Pre-Execution Checklist for Bulk UPDATE/DELETE

1. **Is bulk truly necessary?** When modifying a single entity with complex domain rules, managed updates may be better.
2. **Does the DML statement have a tight enough `WHERE` clause?** Tenant, status, time, `archivedAt`, access permissions.
3. **Are NULL semantics clear?** `expiresAt` NULL is not automatically less than `now`.
4. **Are domain methods being bypassed?** If invariants live in Java, have they been translated into DML or another workflow?
5. **Are callbacks/auditing required?** Bulk does not invoke them per entity.
6. **Are relationships/cascades/`orphanRemoval` involved?** Bulk DELETE does not replace `em.remove`.
7. **Do DB FK/CHECK/UNIQUE constraints still protect data?** Never disable constraints to let bulk run.
8. **Is `@Version` handled properly?** Bulk does not automatically optimistic-lock.
9. **Do `expectedVersion`/status conditions need checking?** Use conditional `WHERE` and affected count.
10. **Are there pre-existing managed entities before bulk?** If they can go stale, prepare `refresh`/`clear`.
11. **Are there pending changes before bulk?** Flush before `clear` or when SQL order matters.
12. **Will `clear` detach out-of-scope entities?** Assess context-wide side effects.
13. **Is a transaction actually active?** Never run `executeUpdate` outside a transaction.
14. **Is the `affected` count interpreted properly?** Affected does not mean committed.
15. **Are there side effects outside the DB?** Emails/events belong post-commit or in an outbox.
16. **Can it roll back cleanly?** Never catch errors and continue using an invalid transaction.
17. **Is there concurrency with other writers?** Versions, `WHERE` predicates, locks, isolation.
18. **Do caches need updating?** JPA context, L2, query cache per provider.
19. **Are there retention/audit requirements?** Do not run arbitrary hard DELETEs.
20. **Is the table very large?** Locks, WAL/redo, replication, chunking, timeouts.
21. **Using Spring Data `@Modifying`?** Understand `flushAutomatically`/`clearAutomatically`.
22. **Confusing `saveAll`/JDBC batching with bulk JPQL?** Distinguish lifecycle and SQL shape.
23. **Using `CriteriaUpdate`/`CriteriaDelete` within JPQL limits?** Use native SQL when dialect-specific features are needed.
24. **Testing actual DB state after bulk?** `refresh`/`clear`/new transaction to avoid identity map traps.
25. **Testing negative cases?** Wrong tenant, wrong status, NULL, FK, rollback, conflicts.
26. **Measuring performance on the target DB?** Never optimize purely by guesswork.

## 26. Summary

**Modifying individual managed entities** and **bulk modifications via DML queries** can both write UPDATE/DELETE to the database, yet **they do not share the same JPA contract**.

~~~text
Per-entity modification:
    find/query entity
      → managed instance
      → domain method / setter
      → dirty checking
      → appropriate JPA callbacks/cascades/version handling
      → flush
      → transaction commit

Bulk modification:
    JPQL UPDATE/DELETE or CriteriaUpdate/CriteriaDelete
      → executeUpdate()
      → database processes rows matching WHERE
      → does not synchronize managed Java entities
      → does not invoke per-row entity callbacks/cascades
      → does not automatically apply @Version like managed updates
      → refresh/clear when needed
      → transaction commit
~~~

**Selection rule:** if you need JPA's automatic lifecycle, validation, callbacks, aggregate rules, and optimistic locking, prefer modifying managed entities. If the modification can be accurately expressed as a set-based operation over many rows without per-entity logic, bulk DML is usually cleaner and more efficient.

With bulk DML, specifically remember to **flush before when pending changes must be preserved, and refresh or clear after when managed entities may be stale**; while also controlling **`@Version`, transactions, foreign keys, tenant/soft-delete predicates, and affected counts**. Only when these differences are handled intentionally does bulk mutation serve as a safe optimization tool rather than a silent source of data bugs.
