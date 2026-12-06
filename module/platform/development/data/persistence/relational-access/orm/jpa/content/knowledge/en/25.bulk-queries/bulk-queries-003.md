# Reading Affected Record Counts from executeUpdate in JPA

When using Jakarta Persistence (JPA), many data-modifying operations do not require loading each entity and calling setters. For instance, a system may need to transition a group of orders from `PAID` to `SHIPPED` or delete expired records. **JPQL bulk UPDATE/DELETE**, **CriteriaUpdate/CriteriaDelete**, and certain **native SQL DML** statements allow performing such operations directly in the database.

After execution, the application often needs to answer a very practical question:

> **How many records actually fell within the scope of the modifying statement?**

JPA provides the method:

```java
int affected = query.executeUpdate();
```

This `int` value is the **update/delete count** reported by the operation. It is useful for confirming a command's result, handling no-match scenarios, making business decisions, tracking batch jobs, and detecting anomalous updates.

Example:

```java
int affected = entityManager.createQuery(
    """
    update SalesOrder o
    set o.status = :newStatus
    where o.status = :oldStatus
    """
)
.setParameter("newStatus", OrderStatus.SHIPPED)
.setParameter("oldStatus", OrderStatus.PAID)
.executeUpdate();

System.out.println("Affected orders: " + affected);
```

However, **`affected == 1` does not itself prove the transaction has committed**, **`affected == 0` does not always mean the record does not exist**, and **`affected == 3` does not always correspond to three physical SQL rows having changed values**, especially when entity inheritance or native SQL has specific semantics.

This lesson belongs to the **Bulk Queries** chapter of the *Data Persistence Relational Access ORM JPA* module. The content progresses from the `executeUpdate()` contract to interpreting results, transaction management, optimistic locking, persistence context state, native queries, testing, and production scenarios.

## 1. Lesson Objectives

After this lesson, you will be able to:

1. Distinguish `executeUpdate()` from `getResultList()`, `getSingleResult()`, and `persist()/remove()`.
2. Write JPQL `UPDATE`/`DELETE` statements and read the `int` result.
3. Interpret `0`, `1`, and `>1` from a business perspective rather than over-inferring.
4. Recognize the difference between **JPQL entity update count** and **native SQL/JDBC affected-row count**.
5. Execute DML inside a transaction and understand why the count **is not yet proof of a successful commit**.
6. Avoid confusing affected entity count with SQL statement count, physical row count, changed field count, or side-effect count.
7. Design update conditions by ID, tenant, expected status, and version to detect conflicts.
8. Handle a persistence context that may become stale after bulk DML.
9. Test counts alongside no-match, repeated request, and concurrency cases.

---

## 2. What Is executeUpdate()?

`executeUpdate()` is a method on `jakarta.persistence.Query`. For a **valid update/delete query**, it executes the statement and returns an integer:

```java
int executeUpdate();
```

Example:

```java
Query query = em.createQuery(
    """
    delete from SalesOrder o
    where o.status = :status
    """
);

int affected = query
    .setParameter("status", OrderStatus.CANCELLED)
    .executeUpdate();
```

Distinguish from other methods:

| Method | Purpose | Result |
|---|---|---|
| `getResultList()` | Read the result set of a SELECT query | `List<?>` |
| `getSingleResult()` | Read a single SELECT result | One object/value or exception |
| `executeUpdate()` | Execute an appropriate modifying statement | `int` update/delete count |
| `EntityManager.persist(entity)` | Request managing a new entity for INSERT | `void` |
| `EntityManager.remove(entity)` | Mark a managed entity for DELETE | `void` |
| `EntityManager.flush()` | Synchronize pending changes with the DB | `void` |

Key distinction: `persist`, `remove`, and dirty checking do not directly return a record count via `executeUpdate()`. When you need the affected count of a **bulk query**, execute and read the return value of `executeUpdate()`.

### 2.1. executeUpdate Is Not a SELECT Function

Incorrect:

```java
int count = em.createQuery(
    "select count(o) from SalesOrder o"
).executeUpdate();
```

`SELECT COUNT(o)` returns **an existing data count value**, so `getSingleResult()` must be used:

```java
Long count = em.createQuery(
    "select count(o) from SalesOrder o",
    Long.class
).getSingleResult();
```

Meanwhile:

```java
int affected = em.createQuery(
    """
    update SalesOrder o
    set o.status = :newStatus
    where o.status = :oldStatus
    """
)
.setParameter("newStatus", OrderStatus.SHIPPED)
.setParameter("oldStatus", OrderStatus.PAID)
.executeUpdate();
```

executes a data-modifying operation and returns the update count.

**`COUNT` and `executeUpdate()` have different meanings.** One is an aggregate value returned by a SELECT; the other is a DML execution result.

### 2.2. Return Type Is `int`

`executeUpdate()` returns `int`, not `Long`:

```java
int affected = query.executeUpdate();
```

Do not write:

```java
Long affected = query.executeUpdate(); // Incompatible Java type.
```

For very large bulk jobs, `int` also has representation limits. If a system must process billions of records at once, design batching/chunking or dedicated tracking rather than assuming one `int` can represent unbounded workloads.

## 3. Practice Model: SalesOrder and OrderStatus

Suppose an e-commerce application has a `SalesOrder` entity:

```java
package com.example.shop.persistence;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;

@Entity(name = "SalesOrder")
@Table(name = "sales_order")
public class SalesOrder {

    @Id
    @Column(name = "id")
    private Long id;

    @Column(name = "order_no", nullable = false, unique = true)
    private String orderNumber;

    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Enumerated(EnumType.STRING)
    @Column(name = "order_status", nullable = false)
    private OrderStatus status;

    @Version
    @Column(name = "row_version", nullable = false)
    private Long version;

    @Column(name = "total_amount", nullable = false)
    private BigDecimal totalAmount;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Column(name = "updated_at", nullable = false)
    private Instant updatedAt;

    protected SalesOrder() {
    }

    public Long getId() {
        return id;
    }

    public String getOrderNumber() {
        return orderNumber;
    }

    public String getTenantId() {
        return tenantId;
    }

    public OrderStatus getStatus() {
        return status;
    }

    public Long getVersion() {
        return version;
    }
}
```

Enum:

```java
package com.example.shop.persistence;

public enum OrderStatus {
    NEW,
    PAID,
    SHIPPED,
    CANCELLED
}
```

Database example:

```sql
CREATE TABLE sales_order (
    id BIGINT PRIMARY KEY,
    order_no VARCHAR(64) NOT NULL UNIQUE,
    tenant_id VARCHAR(64) NOT NULL,
    order_status VARCHAR(20) NOT NULL,
    row_version BIGINT NOT NULL,
    total_amount DECIMAL(18,2) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL
);
```

The DDL only illustrates column structure. In real applications, choose ID generators, time types, schema names, migrations, and dialects matching your database.

Initial illustrative data:

| ID | tenant_id | order_status | row_version | total_amount |
|---:|---|---|---:|---:|
| 101 | shop-a | PAID | 3 | 120.00 |
| 102 | shop-a | NEW | 1 | 80.00 |
| 103 | shop-a | PAID | 2 | 200.00 |
| 201 | shop-b | PAID | 5 | 90.00 |
| 202 | shop-b | CANCELLED | 4 | 150.00 |

Subsequent examples state conditions and outcomes **assuming the data has not been altered by a prior example or another transaction**.

## 4. JPQL Bulk UPDATE: Reading the Affected Entity Count

Example updating `PAID` orders of `shop-a` to `SHIPPED`:

```java
int affected = em.createQuery(
    """
    update SalesOrder o
    set o.status = :nextStatus,
        o.updatedAt = :now
    where o.tenantId = :tenantId
      and o.status = :currentStatus
    """
)
.setParameter("nextStatus", OrderStatus.SHIPPED)
.setParameter("now", Instant.now())
.setParameter("tenantId", "shop-a")
.setParameter("currentStatus", OrderStatus.PAID)
.executeUpdate();

System.out.println(affected);
```

With the initial sample data, **two SalesOrders** belong to `shop-a` with status `PAID`: IDs 101 and 103. Expected result:

```text
affected = 2
```

Meaning: the bulk JPQL update reported **two SalesOrder entities affected** by the condition. Not:

- Two changed fields (the statement actually sets two attributes per entity).
- Two SQL statements sent (the provider may generate one or more statements).
- Two committed transactions.
- Two notifications/emails sent.
- Two managed Java objects guaranteed updated in memory.

### 4.1. Explaining Each Part

| JPQL Fragment | Role |
|---|---|
| `update SalesOrder o` | Selects target entity; `SalesOrder` is the entity name |
| `set o.status = :nextStatus` | Assigns persistent attribute `status` |
| `o.updatedAt = :now` | Assigns updated timestamp |
| `where o.tenantId = :tenantId` | Restricts tenant |
| `and o.status = :currentStatus` | Updates only from expected status |
| `executeUpdate()` | Executes DML and returns update count |

JPQL queries using **entity/Java properties**. Hence `o.status` is written, not the SQL column name `o.order_status`. The JPA provider translates JPQL according to `@Column`, `@Table`, and SQL dialect metadata.

### 4.2. Why Is Restricting Tenant Important?

A query:

```jpql
update SalesOrder o
set o.status = :nextStatus
where o.status = :currentStatus
```

could update both `shop-a` and `shop-b` if they share a table. In a multi-tenant system, the `tenantId` predicate or a trusted data-isolation mechanism is **mandated by business rules**, not just an optimization.

`affected = 3` instead of `2` can be a sign the query was not scoped properly. However, **looking at the count alone is insufficient to detect or fix security flaws**. Access permissions and permitted data scope must be determined before running DML.

## 5. JPQL Bulk DELETE: Reading the Deleted Entity Count

Example deleting orders cancelled before a cutoff timestamp:

```java
int deleted = em.createQuery(
    """
    delete from SalesOrder o
    where o.status = :status
      and o.createdAt < :cutoff
      and o.tenantId = :tenantId
    """
)
.setParameter("status", OrderStatus.CANCELLED)
.setParameter("cutoff", cutoffInstant)
.setParameter("tenantId", "shop-b")
.executeUpdate();
```

If order 202 satisfies the cutoff, the expected result is:

```text
deleted = 1
```

The statement does not return the deleted entity; it returns the **entity count reported by the bulk delete**.

### 5.1. Do Not Confuse Deleted Entity Count with DB-Cascaded Row Count

Suppose the database has an `order_line` table with an `ON DELETE CASCADE` foreign key. Deleting one `SalesOrder` with 5 `OrderLine` rows may cause the database to delete 5 additional child rows.

**Do not assume `executeUpdate()` will return 6.** With bulk JPQL DELETE, the return value reflects the number of entities affected by the bulk statement at the JPA query level; extra database effects from FK cascades, triggers, or multiple physical tables do not become a predictable sum in this return value.

### 5.2. Bulk DELETE Is Not Equivalent to Calling `remove` Per Entity

```java
em.remove(managedOrder);
```

and:

```java
em.createQuery(
    "delete from SalesOrder o where o.id = :id"
)
.setParameter("id", orderId)
.executeUpdate();
```

are two execution paths with different consequences:

- `remove` operates on a managed entity, participating in entity-level lifecycle, cascades, and callbacks per mapping.
- Bulk DELETE operates via a data query and does not automatically perform entity-level cascades/callbacks per entity the way iterating `remove` does.
- Bulk DELETE can hit FK restrictions if child relationships are not DB-cascaded or deleted appropriately.
- Loaded managed instances may become stale after bulk DELETE.
- `executeUpdate()` provides a count, whereas `remove` returns `void`.

If business rules require `@PreRemove`, JPA cascades, or per-order domain validation, do not replace them with bulk DELETE merely to get a number.

## 6. Meaning of `affected = 0`

When an operation returns 0:

```java
int affected = em.createQuery(
    """
    update SalesOrder o
    set o.status = :next
    where o.id = :id
      and o.tenantId = :tenant
      and o.status = :expected
    """
)
.setParameter("next", OrderStatus.SHIPPED)
.setParameter("id", 101L)
.setParameter("tenant", "shop-a")
.setParameter("expected", OrderStatus.PAID)
.executeUpdate();
```

`affected == 0` only indicates that **the statement reported no targets affected under the current conditions**. It **does not by itself prove** the reason.

Possible causes:

1. Order ID 101 does not exist.
2. Order exists but belongs to a different tenant.
3. Order has already transitioned out of `PAID`.
4. Order was deleted or its state changed by another transaction.
5. Cutoff, version, or other predicates were not met.
6. A native SQL update has database/driver-specific row-count semantics.
7. An authorization/soft-delete filter resulted in an empty target set.

**Safe interpretation:**

```java
if (affected == 0) {
    // No update matched the expected conditions.
    // Cannot conclude "does not exist" without further inspection.
}
```

### 6.1. For Simple Operations by ID

If there is only:

```jpql
delete from SalesOrder o where o.id = :id
```

and ID is a unique primary key, `affected == 0` typically suggests no entity matched that ID at execution time. However, if the application must distinguish "not found", "already deleted", and "unauthorized", add checks or design an appropriate response policy.

### 6.2. Do Not Leak Data via Error Messages

In a multi-tenant system, if `affected == 0` due to a `tenantId` mismatch, do not automatically query system-wide to tell the client "Order exists but belongs to another tenant". That can disclose information the client is not authorized to know.

Many APIs intentionally return the same response for "not found within allowed scope" and "unauthorized", depending on security policy.

### 6.3. Do Not Equate 0 with a Technical Error

A job to "delete all overdue CANCELLED orders" returning `0` can be a **valid success**: there is simply no work left to do. Conversely, an operation to "transition the status of one exact order by ID and version" returning `0` may indicate a conflict or precondition failure.

**Business context determines how to handle it**, not the number `0` itself.

## 7. Meaning of `affected = 1`

A statement by primary key and tenant:

```jpql
update SalesOrder o
set o.status = :next
where o.id = :id
  and o.tenantId = :tenant
  and o.status = :expected
```

if returning `1`, indicates **one entity was reported as affected**.

This is especially useful when the business requirement is "transition the status of exactly one order". However, limits still apply:

- The transaction may roll back after `executeUpdate()`.
- Other operations in the transaction may fail at commit.
- The count does not prove an external system/email call succeeded.
- A managed entity with the same ID may not be refreshed in the persistence context.
- `@Version` is not necessarily incremented automatically by a bulk JPQL update.
- Some databases/drivers differ when a native UPDATE assigns the exact same existing value.

**`affected == 1` is a positive signal at statement execution time, not a guarantee of the final outcome of all business steps.**

## 8. Meaning of `affected > 1`

If an operation is expected to modify **a single unique entity**, yet `executeUpdate()` returns 2 or more, that is a highly noteworthy signal.

For example, an update query by `orderNumber`, if the schema lacks the expected unique constraint:

```jpql
update SalesOrder o
set o.status = :next
where o.orderNumber = :number
```

can affect multiple entities when data violates the uniqueness assumption or the query lacks tenant scope.

Handling pattern:

```java
if (affected != 1) {
    throw new IllegalStateException(
        "Expected exactly one order to be updated, got " +
        affected
    );
}
```

**Important note:** The exception must trigger transaction rollback according to the framework/transaction management in use. Never merely log and proceed to commit an update that unintentionally modified multiple entities.

### 8.1. Do Not Replace Database Constraints with Count Checks

If each tenant may have only one order with a given `orderNumber`, define the appropriate unique constraint, such as a unique composite on `(tenant_id, order_no)` when the schema requires it.

Checking `affected == 1` is an **extra safeguard layer**; it does not replace uniqueness constraints or authorization.

### 8.2. For Legitimate Bulk Commands, >1 Is Normal

A job transitioning 10,000 paid orders to the next processing stage expects thousands of entities to be affected. Here `affected > 1` is not an error.

Therefore, define the contract clearly:

- "Update exactly one order": expect `1`.
- "Delete all overdue data": expect `0` or more.
- "Refresh eligible records": count is a metric that varies over time.
- "Update at most N orders": requires an explicit limiting mechanism; `executeUpdate` does not automatically apply a limit to standard JPQL bulk DML.

## 9. Business Pattern: Updating Exactly One Record While State Is Still Valid

A common design is a **conditional update**, placing the expected state condition directly into the DML:

```java
public boolean markOrderShipped(
        EntityManager em,
        long orderId,
        String authorizedTenantId,
        Instant now
) {
    int affected = em.createQuery(
        """
        update SalesOrder o
        set o.status = :shipped,
            o.updatedAt = :now
        where o.id = :id
          and o.tenantId = :tenant
          and o.status = :paid
        """
    )
    .setParameter("shipped", OrderStatus.SHIPPED)
    .setParameter("now", now)
    .setParameter("id", orderId)
    .setParameter("tenant", authorizedTenantId)
    .setParameter("paid", OrderStatus.PAID)
    .executeUpdate();

    return switch (affected) {
        case 0 -> false;
        case 1 -> true;
        default -> throw new IllegalStateException(
            "Updated more than one order for a primary key"
        );
    };
}
```

The method assumes it is called **inside a valid write transaction**.

If two concurrent requests attempt to move Order#101 from `PAID` to `SHIPPED`:

1. Request A executes the update with `WHERE status=PAID`.
2. Request B also executes the same query.
3. The database applies appropriate isolation/locking to resolve concurrent updates.
4. Once A succeeds and commits, B generally no longer sees a row satisfying `PAID` to update, and thus receives count `0`.

This helps prevent **blind overwrites**. Nevertheless, concurrency details and rollback/deadlock/isolation cases must be verified on the target database; a count alone does not resolve all race conditions or guarantee exactly-once external side effects.

### 9.1. If You Need to Distinguish "Already SHIPPED" from "Does Not Exist"

After count `0`, a query within the tenant scope can be performed:

```java
List<OrderStatus> statuses = em.createQuery(
    """
    select o.status
    from SalesOrder o
    where o.id = :id
      and o.tenantId = :tenant
    """,
    OrderStatus.class
)
.setParameter("id", orderId)
.setParameter("tenant", authorizedTenantId)
.getResultList();
```

Then:

- Empty list: order not found within tenant scope.
- Status `SHIPPED`: may be a duplicate request or an already-processed order.
- Other status: transition is no longer valid.

**Note:** A post-update read query is a separate observation in the transaction/concurrency context; another transaction can still change state. If exact business decisions are required, design appropriate transaction/locking or versioning, not just an unconditional follow-up `SELECT`.

## 10. Idempotency: Count 0 Does Not Mean Request Failed

An endpoint may receive duplicate "mark order SHIPPED" requests due to client retries after timeouts. The conditional update:

```jpql
update SalesOrder o
set o.status = :shipped
where o.id = :id
  and o.status = :paid
```

returns `1` the first time and `0` on subsequent attempts when the status is already `SHIPPED`.

If the API wants **idempotent semantics**, a result of `0` can be interpreted:

- Order is `SHIPPED`: operation already reached the target state; can return success per contract.
- Order is `CANCELLED`: invalid.
- Order does not exist / wrong tenant: handle per policy.

Never conclude `0` always means "retry succeeded": if the row failed to match because it was cancelled or outside authorized scope, that is a different situation.

### 10.1. Distinguish "Matched Condition" from "Value Actually Changed"

If the statement is:

```jpql
update SalesOrder o
set o.status = :shipped
where o.id = :id
```

and the order is **already SHIPPED**, JPQL bulk update may still report that entity as affected because it matched `WHERE`. Native database row-count semantics for matched rows vs. changed rows may differ.

To make the count reflect a specific **state transition**, put the old status in `WHERE`:

```jpql
where o.id = :id and o.status = :paid
```

Now an already-`SHIPPED` order no longer satisfies the condition, making the count clearer to interpret.

## 11. An executeUpdate Call Is Not Considered Successful Until Commit

A transaction can run multiple operations:

```text
BEGIN TRANSACTION
   |
   +-- UPDATE SalesOrder      -> executeUpdate() returns 1
   |
   +-- INSERT AuditRecord     -> succeeds or fails
   |
   +-- UPDATE Inventory       -> may hit constraint error
   |
   +-- COMMIT / ROLLBACK
```

If `executeUpdate()` returns `1` but a subsequent step causes a rollback, the order update **is not permanently saved**.

### 11.1. JPA Resource-Local Transaction Example

```java
EntityTransaction tx = em.getTransaction();

tx.begin();
try {
    int affected = em.createQuery(
        """
        update SalesOrder o
        set o.status = :next
        where o.id = :id
          and o.status = :expected
        """
    )
    .setParameter("next", OrderStatus.SHIPPED)
    .setParameter("id", orderId)
    .setParameter("expected", OrderStatus.PAID)
    .executeUpdate();

    if (affected != 1) {
        throw new IllegalStateException(
            "Expected exactly one order, got " + affected
        );
    }

    // Other DB operations may exist in this transaction.

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
}
```

This is the **resource-local EntityManager** pattern. In applications using JTA or a framework transaction manager, do not call `em.getTransaction()` this way when transaction lifecycle is container-managed.

### 11.2. Spring `@Transactional` Example

```java
@Service
public class ShippingService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void ship(long orderId, String authorizedTenantId) {
        int affected = em.createQuery(
            """
            update SalesOrder o
            set o.status = :shipped,
                o.updatedAt = :now
            where o.id = :id
              and o.tenantId = :tenant
              and o.status = :paid
            """
        )
        .setParameter("shipped", OrderStatus.SHIPPED)
        .setParameter("now", Instant.now())
        .setParameter("id", orderId)
        .setParameter("tenant", authorizedTenantId)
        .setParameter("paid", OrderStatus.PAID)
        .executeUpdate();

        if (affected == 0) {
            throw new IllegalStateException(
                "Order is not eligible for shipping"
            );
        }

        if (affected != 1) {
            throw new IllegalStateException(
                "Unexpected affected count: " + affected
            );
        }
    }
}
```

In this example `@Transactional` and `@Service` belong to Spring, **not standard JPA annotations**. Under common Spring defaults, unchecked exceptions roll back transactions, though rollback rules can be customized. Additionally, proxy boundaries and self-invocation affect whether `@Transactional` is actually applied.

**The count is read inside the transaction; commit happens according to the transaction manager.** If commit fails after the method body completes, the previously obtained count cannot be treated as a guarantee that data was persisted.

### 11.3. Sending Email After Count 1 Is Not Automatically Safe

Avoid:

```java
int changed = updateStatus();
if (changed == 1) {
    emailClient.sendShippingNotice(orderId);
}
// Transaction may still roll back.
```

Calling external systems before commit can result in an email being sent even though the DB state rolled back. If events/notifications must be tied to DB changes, consider a **transactional outbox** or an after-commit mechanism with appropriate retry/idempotency handling. `executeUpdate()` is not a commit signal.

## 12. Why Does executeUpdate Require a Write Transaction?

In JPA, bulk UPDATE/DELETE must execute inside an appropriate transaction. Calling it without a valid transaction may cause the provider to throw:

```java
jakarta.persistence.TransactionRequiredException
```

Example you should not expect to run outside a transaction:

```java
int changed = em.createQuery(
    "delete from SalesOrder o where o.status = :status"
)
.setParameter("status", OrderStatus.CANCELLED)
.executeUpdate();
```

Running a SQL `UPDATE` over JDBC with auto-commit is not equivalent to JPA `executeUpdate()` semantics without a transaction.

### 12.1. Situations Where a Transaction Is Ineffective

- Forgetting `@Transactional` at the write layer.
- Internal method call in Spring bypassing the `@Transactional` proxy.
- Transaction manager misconfigured and not controlling the right `EntityManager`.
- Using an `EntityManager` not joined to the required transaction.
- Mixing resource-local JPA transactions with JTA incorrectly.
- Transaction is already rollback-only or ended.
- Using read-only mode or a read-only DB replica that forbids writes.

When encountering a transaction error, do not "fix" it by ignoring the exception and assuming `affected = 0`. When a query throws an exception, **no valid count is returned**.

## 13. Exceptions Related to executeUpdate

Common issues:

| Scenario | Consequence |
|---|---|
| Calling `executeUpdate()` on a SELECT | `IllegalStateException` per update/delete query contract |
| No transaction when DML requires one | `TransactionRequiredException` |
| Invalid JPQL entity/attribute | Query parsing/validation exception, typically `IllegalArgumentException` or `PersistenceException` depending on timing/provider |
| Invalid native SQL table/column | Database exception wrapped/translated by provider |
| UNIQUE/FK/CHECK violation | Exception at execute/flush/commit depending on timing |
| Deadlock or lock timeout | Corresponding provider/transaction exception |
| Optimistic conflict via entity updates | `OptimisticLockException` may occur on flush/commit |
| Bulk conditional update version mismatch | Usually `affected = 0` if statement runs cleanly without matching |
| Transaction commit failure | Exception can happen **after** `executeUpdate` already returned a count |

Not every failure is represented by count `0`. **Exceptions and update counts are two distinct execution outcomes.**

### 13.1. Do Not Broad-Catch and Return 0

Avoid:

```java
try {
    return query.executeUpdate();
} catch (Exception ignored) {
    return 0;
}
```

This turns connection, syntax, FK, timeout, or deadlock errors into "no matching rows", leading the service to make wrong decisions and hiding operational incidents.

Distinguish **business outcomes** (`0/1/N`) from **technical failures** (exceptions); log at the appropriate level and let the transaction manager roll back when necessary.

## 14. Is the Count of JPQL Bulk UPDATE/DELETE the Physical SQL Row Count?

**Do not equate the two concepts.**

In bulk JPQL UPDATE/DELETE, the result is described in terms of **the number of entity instances affected by the query operation**, and may not equal the physical rows updated/deleted by the database.

For example, a `JOINED` entity inheritance strategy:

```text
              Payment (entity hierarchy)
                       |
        +--------------+-------------+
        |                            |
      CardPayment                BankPayment
        |                            |
 payment_base table      subtype tables
        |                     |
 payment_card            payment_bank
```

One `CardPayment` entity can be represented by one row in the base table and one row in the subtype table. Bulk-deleting an entity through the JPA provider may require operating on multiple physical tables.

Therefore:

- **One affected entity** does not have to correspond to one SQL statement.
- **One affected entity** does not have to correspond to one physical table row.
- `executeUpdate()` of JPQL bulk DML **is not a counter of every physical database mutation**.
- With native SQL, semantics are executed and counted at the SQL/driver level and must be evaluated differently.

### 14.1. Distinguish Four Types of Counts

| Count | Meaning |
|---|---|
| **JPQL update count** | Number of affected entities under the bulk JPQL contract |
| **Native SQL update count** | Count reported by SQL/JDBC/provider for that specific DML statement |
| **Physical rows across all tables** | Total rows actually written/deleted across involved physical tables |
| **Business events** | Number of business transactions, emails, payments, outbox events, etc. |

These numbers **can differ**. You cannot use `executeUpdate()` alone to deduce all trigger behavior, FK cascades, cache invalidations, or side effects.

## 15. Native SQL executeUpdate(): Understand the DB/Driver

Example:

```java
int affected = em.createNativeQuery(
    """
    UPDATE sales_order
    SET order_status = ?1,
        updated_at = ?2
    WHERE tenant_id = ?3
      AND order_status = ?4
    """
)
.setParameter(1, "SHIPPED")
.setParameter(2, timestampValue)
.setParameter(3, "shop-a")
.setParameter(4, "PAID")
.executeUpdate();
```

Native SQL uses **physical table/column names**. The count reported by the statement can be affected by the SQL engine, JDBC driver, and JPA provider, especially with specialized DML constructs.

### 15.1. Matched Rows vs. Changed Rows

Some databases or drivers have configurations affecting whether **matched rows** or **changed rows** are reported when an UPDATE sets the exact same value.

Example:

```sql
UPDATE sales_order
SET order_status = 'PAID'
WHERE id = 101
  AND order_status = 'PAID';
```

At execution time:

- The `WHERE` clause may match one row.
- The `order_status` value before and after stays identical.
- The native affected-row count can differ across DBs/drivers/configurations.

**Do not design business logic assuming every native UPDATE returns 1 for a no-op assignment**, nor assume every DB returns 0. To interpret "status transitioned", use an expected-status condition different from the target status or an update mechanism with an explicit contract.

### 15.2. Triggers and FK Cascades

If a DELETE triggers a DB trigger or `ON DELETE CASCADE` deletes child table rows, native `executeUpdate()` does not provide a portable rule that the count includes all rows produced by those side effects.

To know the total number of deleted `OrderLine` rows, design dedicated measurement/checks if the business truly needs it, rather than guessing by extrapolating from the `DELETE sales_order` count.

### 15.3. Multi-Table DML and Vendor Extensions

Some databases support multi-table `UPDATE JOIN` or multi-table `DELETE` in one SQL statement; syntax varies significantly. The returned count for multi-table DML must also be verified with the specific database/driver.

For example, MySQL-style SQL allows `UPDATE ... JOIN`, while PostgreSQL uses `UPDATE ... FROM` with its own semantics. If an application needs portability across databases, isolate native DML in an adapter with integration tests.

### 15.4. RETURNING Is Not Portable `executeUpdate`

Some DBs support:

```sql
UPDATE sales_order
SET order_status = 'SHIPPED'
WHERE id = 101
RETURNING id, row_version;
```

`RETURNING` allows a DML statement to simultaneously return values from rows. However, syntax, JDBC exposure, and JPA provider support vary.

**Do not assume `executeUpdate()` can be used to retrieve IDs or row versions from every native `RETURNING`.** If rows must be retrieved, use a verified database/provider/JDBC mechanism isolated in an adapter; `executeUpdate()`'s primary purpose remains returning the update count.

### 15.5. Native INSERT and Stored Procedures

Some providers allow calling `executeUpdate()` with native INSERT or stored procedures. However, the JPA contract for update/delete queries and JDBC update count mechanics do not mean every native DML extension or stored procedure returns a count under identical rules.

For stored procedures, out parameters, and multiple result sets, use `StoredProcedureQuery` or appropriate provider/JDBC APIs per the database; do not interpret the result as a JPQL entity-updated count.

## 16. CriteriaUpdate: Same Count-Reading Principles

Besides string-based JPQL, JPA offers the Criteria API for bulk UPDATE.

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaUpdate<SalesOrder> update =
    cb.createCriteriaUpdate(SalesOrder.class);

Root<SalesOrder> o = update.from(SalesOrder.class);

update.set(
    o.get("status"),
    OrderStatus.SHIPPED
);
update.set(
    o.get("updatedAt"),
    Instant.now()
);

update.where(
    cb.equal(o.get("tenantId"), "shop-a"),
    cb.equal(o.get("status"), OrderStatus.PAID)
);

int affected = em.createQuery(update).executeUpdate();
```

In this example, `CriteriaUpdate<SalesOrder>` expresses a conditional bulk update. `em.createQuery(update)` returns a `Query` executing the DML, and `executeUpdate()` returns a count with semantics similar to JPQL bulk update.

### 16.1. With the Static Metamodel

If the project has an annotation processor generating classes like `SalesOrder_`:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaUpdate<SalesOrder> update =
    cb.createCriteriaUpdate(SalesOrder.class);

Root<SalesOrder> o = update.from(SalesOrder.class);

update.set(
    o.get(SalesOrder_.status),
    OrderStatus.SHIPPED
);

update.where(
    cb.equal(o.get(SalesOrder_.tenantId), authorizedTenantId),
    cb.equal(o.get(SalesOrder_.status), OrderStatus.PAID)
);

int affected = em.createQuery(update).executeUpdate();
```

`SalesOrder_` is a **static metamodel class that must be generated from the entity**, not a class that exists automatically in every project. If no generator is configured, use string-based paths or configure annotation processing accordingly.

### 16.2. CriteriaUpdate Is Not a Loop of Setters on Managed Entities

`CriteriaUpdate` generates bulk DML. It **does not automatically synchronize each managed entity** simply because the query was built using the Criteria API instead of a JPQL string. Limitations regarding versions, callbacks, persistence context, and transactions still apply.

### 16.3. JOIN Limitations

Bulk `CriteriaUpdate`/`Delete` has different structural rules from Criteria SELECT; for example, there is normally only one target update root and arbitrary collection JOINs cannot be used as in SELECT.

When filtering by complex associations is needed, use a subquery/`EXISTS` compatible with JPQL/Criteria and your provider, or design an alternative query. Do not treat `CriteriaUpdate` as a way to bypass bulk JPQL syntax limits.

## 17. CriteriaDelete: Reading the Count Similarly

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaDelete<SalesOrder> delete =
    cb.createCriteriaDelete(SalesOrder.class);

Root<SalesOrder> o = delete.from(SalesOrder.class);

delete.where(
    cb.equal(o.get("tenantId"), "shop-b"),
    cb.equal(o.get("status"), OrderStatus.CANCELLED)
);

int deleted = em.createQuery(delete).executeUpdate();
```

`deleted` reflects the entity count reported by the bulk delete. It does not automatically measure child rows removed by FK cascades or other logic.

The Criteria API is especially useful when `WHERE` conditions are constructed dynamically with typed expressions, yet **the result contract of `executeUpdate()` follows the same bulk DML principles**.

## 18. Bulk Update and `@Version`: An Easily Overlooked Bug

The `SalesOrder` entity has:

```java
@Version
@Column(name = "row_version")
private Long version;
```

With an entity-level operation:

```java
SalesOrder order = em.find(SalesOrder.class, orderId);

// Assume the domain method allows status change.
order.markShipped();
```

JPA provides optimistic locking/dirty checking based on `@Version` when the entity is updated in a transaction.

However, bulk JPQL:

```jpql
update SalesOrder o
set o.status = :shipped
where o.id = :id
```

**does not automatically perform optimistic version checking and increment the version for each entity the way standard entity-level updates do**. This is a critical distinction:

- The query above has no `o.version = :expectedVersion` condition.
- The query above does not reassign `o.version`.
- `affected == 1` does not prove the version the client read is still current.
- A previously loaded managed `SalesOrder` may still hold an old version/status in memory.

### 18.1. Manual Optimistic Compare-and-Update

If `version` is a numeric `Long` and business rules require a controlled update:

```java
int affected = em.createQuery(
    """
    update SalesOrder o
    set o.status = :nextStatus,
        o.updatedAt = :now,
        o.version = o.version + 1
    where o.id = :orderId
      and o.tenantId = :tenantId
      and o.status = :expectedStatus
      and o.version = :expectedVersion
    """
)
.setParameter("nextStatus", OrderStatus.SHIPPED)
.setParameter("now", Instant.now())
.setParameter("orderId", orderId)
.setParameter("tenantId", authorizedTenantId)
.setParameter("expectedStatus", OrderStatus.PAID)
.setParameter("expectedVersion", expectedVersion)
.executeUpdate();
```

If count = 1, one entity matched the ID, tenant, status, and expected version at operation time, and the statement incremented the version.

If count = 0, possible causes include:

- Does not exist within tenant scope.
- Status is no longer `PAID`.
- Version no longer equals `expectedVersion`.
- Row was deleted or altered by another transaction.

### 18.2. Not Every 0 Is an OptimisticLockException

The conditional bulk query above **does not automatically throw `OptimisticLockException` just because count is 0**. It is normal DML that simply matched no rows under `WHERE`.

If the business layer wants to represent a version conflict, it must interpret the count and raise an appropriate domain exception:

```java
if (affected == 0) {
    throw new ConcurrentOrderUpdateException(
        "Order state or version has changed"
    );
}
```

`ConcurrentOrderUpdateException` is a project-defined business exception, not a built-in JPA exception.

If you want to keep JPA's default entity-level optimistic locking, load the managed entity and modify it within a transaction instead of using bulk update, depending on throughput requirements.

### 18.3. Limitations of Manual Increment

`o.version = o.version + 1` fits **mapped numeric versions where the database/provider accepts that expression**. It is not a pattern for every version strategy (e.g., temporal/timestamp versions or provider-specific mechanisms).

If the entity also has auditing, callbacks, second-level cache, or domain constraints, manual version updates **do not automatically trigger all of them**. Design the full contract for bulk updates rather than merely tacking on an addition.

### 18.4. Avoid Two Write Paths on the Same Entity Without Synchronization

If a transaction has a managed `SalesOrder` at version 3, and a bulk update advances the database to version 4, the Java instance may still see version 3. A subsequent entity-level change may cause an optimistic lock failure at flush/commit or undesired state.

After a bulk update, enforce clear persistence context boundaries and consider `refresh`/`clear`/using another context, as discussed next.

## 19. Bulk DML Does Not Synchronize the Persistence Context

One of the most important points:

> Bulk JPQL UPDATE/DELETE **acts on data in the database**, yet **does not automatically update all managed entity instances currently in the persistence context**.

Example:

```java
SalesOrder order = em.find(SalesOrder.class, 101L);

OrderStatus before = order.getStatus();
// before == PAID

int affected = em.createQuery(
    """
    update SalesOrder o
    set o.status = :shipped
    where o.id = :id
    """
)
.setParameter("shipped", OrderStatus.SHIPPED)
.setParameter("id", 101L)
.executeUpdate();

OrderStatus after = order.getStatus();
```

After the bulk query, **do not assume** `after == SHIPPED`. The loaded `order` object may still hold `PAID` in Java, even though the database has been updated.

### 19.1. Why Does This Happen?

Entity-level dirty checking manages instances in the persistence context. A bulk query is translated into DML applied directly to matching rows/entities; the provider is not required to scan all managed objects and synchronize every field accordingly.

Thus:

```text
Persistence context (Java)        Database
--------------------------------  --------------------------
SalesOrder#101 status = PAID      SalesOrder#101 status = PAID
              |                              |
              | bulk JPQL UPDATE             |
              +----------------------------->|
                                             |
SalesOrder#101 status = PAID      SalesOrder#101 status = SHIPPED
   (stale managed state)                  (DB changed)
```

Count = 1 does not automatically restore consistency on loaded objects.

### 19.2. Flush Before Bulk If Pending Changes Exist

If the persistence context holds important unflushed changes:

```java
em.flush();

int affected = em.createQuery(
    """
    update SalesOrder o
    set o.status = :status
    where o.id = :id
    """
)
.setParameter("status", OrderStatus.SHIPPED)
.setParameter("id", orderId)
.executeUpdate();
```

`flush` pushes pending changes to the DB within the current transaction, helping control execution order. However:

- `flush` **is not a commit**.
- Flush can throw an exception.
- Flushing before bulk does not automatically refresh entities after bulk.
- Under `FlushModeType.AUTO`, the provider may flush as needed, but explicit flushing makes timing dependencies clear when required by business logic.

### 19.3. Clear After Bulk When Appropriate

```java
em.flush();

int affected = em.createQuery(
    """
    update SalesOrder o
    set o.status = :status
    where o.tenantId = :tenant
    """
)
.setParameter("status", OrderStatus.SHIPPED)
.setParameter("tenant", authorizedTenantId)
.executeUpdate();

em.clear();
```

`clear()` detaches **all** managed entities in the `EntityManager`, not only the bulk-updated `SalesOrder`s. Subsequent `em.find(...)` calls can then fetch fresh state per context/transaction isolation.

**Warning:** Calling `clear()` while unflushed pending changes exist can discard those changes from the persistence context. Never use `clear()` as a harmless "stale cache fix" anywhere arbitrarily.

### 19.4. Refreshing a Specific Entity

When only a single existing entity needs updating:

```java
em.refresh(order);
```

This can instruct the provider to fetch current data under database/transaction semantics and update the managed state. However, `refresh` can overwrite local changes; do not call it indiscriminately if the entity holds unsynchronized edits.

### 19.5. Separating Bulk Queries into Distinct Transactions

For batch jobs, it is often better to use short persistence contexts and separate clearly:

```text
Transaction/EntityManager A:
    bulk UPDATE
    read affected count
    COMMIT

Transaction/EntityManager B:
    SELECT data for next processing step
```

This avoids retaining stale managed entities across bulk updates and reduces the risk of an oversized first-level cache. Still, any business decision spanning transactions must account for concurrency and eventual consistency.

## 20. Spring Data JPA Scenario: `@Modifying` and `int` Return Type

Spring Data JPA supports declaring update queries via repository methods:

```java
public interface SalesOrderRepository
        extends JpaRepository<SalesOrder, Long> {

    @Modifying
    @Query("""
        update SalesOrder o
        set o.status = :next,
            o.updatedAt = :now
        where o.id = :id
          and o.tenantId = :tenant
          and o.status = :expected
        """)
    int changeStatus(
        @Param("id") Long id,
        @Param("tenant") String tenant,
        @Param("expected") OrderStatus expected,
        @Param("next") OrderStatus next,
        @Param("now") Instant now
    );
}
```

In this example:

- `@Modifying` is a **Spring Data JPA** annotation, not standard Jakarta Persistence.
- The repository method returns `int` corresponding to the modifying query's count.
- A valid write transaction is needed at the service/repository layer per configuration.
- The count must still be interpreted according to `WHERE` and the business contract.
- Bulk updates still do not automatically synchronize managed entities.

### 20.1. `flushAutomatically` and `clearAutomatically`

Spring Data JPA supports:

```java
@Modifying(
    flushAutomatically = true,
    clearAutomatically = true
)
```

These options govern flushing/clearing around the modifying query according to Spring Data behavior, **not standard JPA API**.

Keep in mind:

- Clearing can detach other managed entities.
- Flushing can synchronize other pending changes.
- These options do not automatically handle optimistic versions or bulk DML entity callbacks.
- Do not enable `clearAutomatically` by default for every query without reviewing transaction boundaries.

### 20.2. Service-Layer Transactions Remain a Crucial Design Factor

A service:

```java
@Transactional
public void shipOrder(long orderId) {
    int affected = repository.changeStatus(...);

    if (affected != 1) {
        throw new OrderTransitionRejectedException();
    }

    // Other DB changes in the same transaction.
}
```

must define rollback, authorization, and idempotency rules. Merely returning an `int` from a repository does not replace transaction design.

## 21. Do Not Automate Side Effects Based on Affected Count

A design flaw:

```java
int affected = updateOrders();

for (int i = 0; i < affected; i++) {
    sendEmail();
}
```

The count only states **how many targets the command reported affecting**; it does not carry a list of identities or recipient email addresses, nor does it guarantee commit.

If per-order notifications are required, eligible order IDs/recipients must be identified and idempotency managed. A reliable approach is writing **outbox events** in the same database transaction when data transitions state, after which a worker delivers and retries. A bulk update changing 100 orders does not automatically generate 100 outbox events with usable identities.

### 21.1. Use Count for Metrics, Not Identity

Reasonable:

```java
int affected = markExpiredOrders();

metrics.record("orders.expired.updated", affected);
```

However, this metric must be recorded with **timing and semantic accuracy**: if the transaction rolls back, an "updated" count measured before commit may not reflect persisted data. For critical audits, record logs/metrics after commit or distinguish attempted vs. committed counts per system architecture.

### 21.2. If You Need to Know Exactly Which Rows Changed

Options may include:

- Querying beforehand for IDs, followed by conditional updates with appropriate concurrency control.
- Placing events into an outbox in the same transaction when operating per entity.
- Using SQL `RETURNING` if supported by the database/provider with a tested adapter.
- Storing a batch ID on target rows or in a work-claim table.
- Using a state-machine domain workflow with per-entity events.

**Never deduce a list of identities from an integer.**

## 22. Does Checking Count Before and After Guarantee Correctness?

A tempting approach:

```java
Long before = em.createQuery(
    "select count(o) from SalesOrder o where o.status = :paid",
    Long.class
)
.setParameter("paid", OrderStatus.PAID)
.getSingleResult();

int affected = em.createQuery(
    """
    update SalesOrder o
    set o.status = :shipped
    where o.status = :paid
    """
)
.setParameter("shipped", OrderStatus.SHIPPED)
.setParameter("paid", OrderStatus.PAID)
.executeUpdate();
```

Is `before == affected` guaranteed? **Cannot be guaranteed in any concurrent system.**

Example:

1. Transaction A counts 10 `PAID` orders.
2. Transaction B inserts a new `PAID` order and commits.
3. Transaction A runs `UPDATE` and may affect 11 orders, depending on isolation.
4. The earlier count no longer accurately describes the target set at UPDATE time.

Similarly, another transaction could change status or delete orders between the two queries.

### 22.1. Do Not Use `SELECT COUNT` Then `UPDATE` to Guarantee Atomicity

If business logic requires "only change status if exactly X orders remain", reading `COUNT` and then updating may require:

- Appropriate transaction isolation.
- Database locking/constraints.
- Conditional DML on target rows.
- Version/sequence or separately protected aggregate invariants.
- Retry logic upon conflict detection.

`executeUpdate()` reports the statement's outcome, but **does not automatically establish a strong enough isolation level to make surrounding observations atomic**.

### 22.2. Count Does Not Replace a UNIQUE Constraint

If you must ensure only one order has a given `orderNumber` per tenant, a database unique constraint is the reliable safeguard against concurrent inserts. Checking count after UPDATE cannot fix a schema missing that constraint.

## 23. Multi-Table, Inheritance, and Trigger Scenarios

Suppose an entity is mapped with `JOINED` inheritance:

```java
@Entity
@Inheritance(strategy = InheritanceType.JOINED)
public abstract class Payment {

    @Id
    private Long id;

    private String status;
}
```

```java
@Entity
public class CardPayment extends Payment {

    private String cardLastFour;
}
```

One `CardPayment` can have rows in both `Payment` and `CardPayment` tables. When bulk-deleting across an entity hierarchy, the provider may issue multi-step SQL to handle multiple tables. JPQL's `executeUpdate()` reports the number of affected entities, **not necessarily the total physical rows deleted across all tables**.

Similarly, an entity with `@SecondaryTable` or `JOINED` inheritance can touch multiple tables when updating a property.

### 23.1. Be Careful Comparing Against Database Audit Logs

If an audit trigger writes an extra row after each UPDATE, the audit log count may not match the JPQL update count. That does not prove the query is wrong; the two sources have **different counting units**.

### 23.2. Do Not Infer SQL Call Counts from Update Count

A bulk update returning 5 might:

- Be translated into one statement.
- Be translated into multiple statements due to mapping/hierarchy.
- Fire triggers.
- Lead to DB cascades.

To measure SQL statement counts, use appropriate JDBC/provider/database logs and metrics, rather than treating `affected` as a direct proxy.

## 24. Affected Row Count and HTTP Responses

When an API uses an update-by-ID query, the count can be mapped to a business outcome.

Example rule:

| Count | Possible Handling | Condition |
|---:|---|---|
| 1 | Return success per contract | Valid target updated, transaction committed |
| 0 | Not found / no longer eligible / conflict | Interpret per `WHERE` and authorization |
| >1 | Invariant violation, roll back | Query expected to affect only one entity |
| Exception | DB/transaction failure, roll back or retry appropriately | Never disguise as count 0 |

Do not default to HTTP 404 for every count `0`. If `WHERE` includes `status=PAID`, count `0` can also mean the order exists but is already `SHIPPED` or `CANCELLED`; whether to return 409 Conflict, 200 idempotent, 404 within tenant scope, or another code must be decided by the **API contract**.

### 24.1. Design Responses Without Leaking Tenants

If a user lacks permission to view orders in another tenant, do not report "order exists but tenant is wrong" by searching outside the authorized tenant scope. Response granularity must follow security policy.

### 24.2. Retries on Timeout

If a client times out after the server runs an UPDATE, the client does not know whether:

- The UPDATE never ran.
- The UPDATE ran but rolled back.
- The UPDATE committed but the response was lost.

Retrying with a conditional update may return `0` because the target state was reached, or for another reason. For critical operations like payments, use an **idempotency key**, state transition logic, and an outcome-lookup mechanism rather than relying solely on the retry's `executeUpdate` count.

## 25. Sample Service: Returning a More Meaningful Result Than `int`

At the repository layer, `int` is technical data. At the service layer, it is usually better to return a strongly typed business outcome.

Example enum:

```java
public enum ShipResult {
    UPDATED,
    NOT_ELIGIBLE,
    NOT_FOUND_IN_SCOPE
}
```

Skeleton method:

```java
@Transactional
public ShipResult ship(
        long orderId,
        String authorizedTenantId,
        Instant now
) {
    int affected = em.createQuery(
        """
        update SalesOrder o
        set o.status = :shipped,
            o.updatedAt = :now
        where o.id = :id
          and o.tenantId = :tenant
          and o.status = :paid
        """
    )
    .setParameter("shipped", OrderStatus.SHIPPED)
    .setParameter("now", now)
    .setParameter("id", orderId)
    .setParameter("tenant", authorizedTenantId)
    .setParameter("paid", OrderStatus.PAID)
    .executeUpdate();

    if (affected == 1) {
        return ShipResult.UPDATED;
    }

    if (affected > 1) {
        throw new IllegalStateException(
            "Primary key update affected multiple orders"
        );
    }

    List<OrderStatus> statuses = em.createQuery(
        """
        select o.status
        from SalesOrder o
        where o.id = :id
          and o.tenantId = :tenant
        """,
        OrderStatus.class
    )
    .setParameter("id", orderId)
    .setParameter("tenant", authorizedTenantId)
    .getResultList();

    return statuses.isEmpty()
        ? ShipResult.NOT_FOUND_IN_SCOPE
        : ShipResult.NOT_ELIGIBLE;
}
```

This is an example of **business decision logic**, not a perfect concurrency solution. A read query after count `0` can observe changed state in a concurrent environment; for policies requiring exact cause differentiation, stronger transaction/locking/versioning and authorization are needed.

Additionally, because this uses Spring `@Transactional`, the method return occurs before or as the transaction manager completes commit per proxy behavior. If commit throws an error, the caller must not receive final success.

## 26. When Should You Use Entity-Level Update Instead of Bulk executeUpdate?

You should not always pick bulk update simply because it yields a count.

### 26.1. Entity-Level Update

```java
SalesOrder order = em.find(SalesOrder.class, orderId);

if (order == null) {
    throw new OrderNotFoundException(orderId);
}

order.markShipped(now);
// Dirty checking, @Version, callbacks/lifecycle per mapping.
```

Pros:

- Easy to apply domain methods and business invariants.
- JPA manages entity state.
- `@Version` optimistic locking applies at the entity level.
- Entity listeners/callbacks can execute.
- Cascade and association semantics follow mapping.

Cons:

- Must load the entity.
- Not optimal when updating tens of thousands of records.
- Does not return a direct count from setters/flush like `executeUpdate()`.

### 26.2. Bulk executeUpdate

```java
int affected = em.createQuery(
    """
    update SalesOrder o
    set o.status = :next
    where o.status = :old
    """
)
.setParameter("next", OrderStatus.CANCELLED)
.setParameter("old", OrderStatus.NEW)
.executeUpdate();
```

Pros:

- Expresses set-based updates at the database.
- No need to load individual entities.
- Provides a count to measure impact scope.
- Useful for batch jobs, cleanup, and simple status transitions.

Cons:

- Does not automatically synchronize persistence context.
- Does not automatically run entity-level callbacks/cascades/versioning.
- Requires more manual transaction and integrity management.
- Queries modifying many entities unexpectedly can be hard to undo once committed.
- The count itself does not provide the list of affected IDs.

### 26.3. Selection Table

| Requirement | Entity-Level | Bulk DML |
|---|---|---|
| Modify one entity with rich domain rules | Usually better suited | Needs evaluation |
| Update 100,000 simple rows | Load/batching overhead may be high | Usually suitable |
| Want JPA automatic optimistic lock via `@Version` | More natural | Needs manual version predicate if desired |
| Need per-entity `@PreUpdate`/`@PreRemove` | Yes, per lifecycle | Not per entity lifecycle |
| Need affected record count returned | Must measure separately | `executeUpdate()` returns count |
| Many managed entities already in context | Easier to keep consistent | Risk of stale instances |
| Need entity-level FK/cascade guarantees | Per mapping | Needs dedicated design |
| Only changing state by a simple predicate | Can be used | Very well suited |

Your choice should stem from **business correctness and consistency**, and only then throughput measurement.

## 27. Testing executeUpdate: Clear Data Setup, Assert Count and State

An integration test should verify **two things**:

1. The returned count matches the condition.
2. The post-operation database state matches the query's intent.

A test asserting only the count can miss cases where the query updated the wrong field or lacked a tenant filter.

### 27.1. Sample Fixture

Prepare rows:

```text
id=101, tenant=shop-a, status=PAID, version=3
id=102, tenant=shop-a, status=NEW, version=1
id=103, tenant=shop-a, status=PAID, version=2
id=201, tenant=shop-b, status=PAID, version=5
id=202, tenant=shop-b, status=CANCELLED, version=4
```

Operation:

```jpql
update SalesOrder o
set o.status = :shipped
where o.tenantId = :tenant
  and o.status = :paid
```

with `tenant=shop-a`, expected `affected=2`.

### 27.2. Testing 0 Rows

Use a tenant with no `PAID` orders, or a nonexistent ID. Expected `affected=0`. Do not expect `NoResultException` from a bulk update that runs cleanly without matching rows.

### 27.3. Testing One Row

Use primary key 101 with `where o.id=:id and o.tenantId=:tenant`. Expected `affected=1` when data satisfies conditions.

### 27.4. Testing Multiple Rows

Use `tenant=shop-a` and `status=PAID` as in the fixture; expected `affected=2`. Assert that row 201 of `shop-b` was not modified.

### 27.5. Testing Retries

Execute the conditional `PAID→SHIPPED` update twice in clearly ordered transactions:

```text
Attempt 1: affected = 1
Attempt 2: affected = 0 (status is no longer PAID)
```

This is expected when there is a single target and no interfering transactions, not a universal rule for every native no-op UPDATE.

### 27.6. Testing Version Mismatch

Create an order with version 3, invoke the query `where version=:expected` with `expected=2`: `affected=0`. Invoke again with `expected=3` while the order is still valid: `affected=1` and the version is incremented per the manual bulk update.

Verify state using a **new EntityManager/context or appropriate refresh** to avoid stale results from the first-level cache.

### 27.7. Testing Rollback

Inside a transaction:

1. Execute UPDATE, receive `affected=1`.
2. Intentionally trigger an exception causing rollback.
3. Open a new transaction/`EntityManager` and verify the database retains the old state.

This test emphasizes that count != committed outcome.

### 27.8. Testing Stale Managed State

1. Load `SalesOrder#101` into `EntityManager`.
2. Run bulk update changing status to `SHIPPED`.
3. Observe state on the loaded object.
4. Clear/refresh/open a new context properly.
5. Re-read the database and confirm the new state.

Do not write tests assuming Java objects are guaranteed to update automatically.

### 27.9. Testing FK Cascades and Inheritance

If the schema has foreign keys/cascades or entity inheritance, compare:

- JPQL `executeUpdate` count.
- Actual rows in the target table.
- Affected rows in child tables.

Values may differ due to **counting units and mapping**, not necessarily a bug.

### 27.10. Testing on a Production-Like DB

H2 or in-memory databases can differ from PostgreSQL/MySQL/Oracle in native affected-row counts, triggers, FK cascades, JDBC drivers, and concurrency. For business logic relying on count `0/1`, write integration tests on the target database/dialect.

The test examples in this lesson are guidance for learners; authoring this document does not execute tests/Content QA.

## 28. Common Mistakes When Reading executeUpdate()

### 28.1. Calling `getResultList` on UPDATE

```java
List<?> rows = em.createQuery(
    "update SalesOrder o set o.status = :status"
).getResultList();
```

Wrong API. UPDATE/DELETE use `executeUpdate()`.

### 28.2. Calling `executeUpdate` on SELECT

```java
int count = em.createQuery(
    "select count(o) from SalesOrder o"
).executeUpdate();
```

Incorrect; SELECT uses `getSingleResult()`.

### 28.3. Forgetting the Transaction

The query may throw `TransactionRequiredException`. Do not treat that as count `0`.

### 28.4. Assigning the Result to `Long`

```java
Long affected = query.executeUpdate();
```

Wrong type; use `int` or `Integer`.

### 28.5. Concluding "Does Not Exist" from Count = 0

Overlooks cases where status/version/tenant/cutoff did not match. Interpret according to the full `WHERE` clause.

### 28.6. Treating Count > 0 as Transaction Committed

Incorrect. Commit can fail or the transaction may roll back.

### 28.7. Sending Emails Immediately on Count > 0

Incorrect if external side effects happen before commit or lack idempotency. Use an outbox or after-commit handling as needed.

### 28.8. Counting Modified Fields Instead of Entities

An UPDATE setting 3 fields on 2 entities does not yield `count = 6`. The count does not measure property assignments.

### 28.9. Treating Count as SQL Statement Count

Entity inheritance/secondary tables and provider SQL generation may require multiple statements. Do not infer SQL count directly from affected count.

### 28.10. Adding DB Cascades into the Count

Deleting a parent may delete child rows via FK cascade. Do not assume count = parent + child rows.

### 28.11. Assuming Native No-Op UPDATE Always Returns 1

Not portable across database/driver configurations. Distinguish matched rows from changed rows.

### 28.12. Omitting WHERE in Bulk UPDATE

```jpql
update SalesOrder o
set o.status = :status
```

Affects **every SalesOrder** in entity scope; extremely dangerous in multi-tenant systems. Add business-driven `WHERE` predicates or dedicated safeguards.

### 28.13. Using Parameters to Substitute Field/Table Names

`:field` in UPDATE does not substitute attribute names; parameters are for **values**, not JPQL/SQL structure.

### 28.14. Assuming Bulk Update Automatically Increments `@Version`

False under entity-level versioning semantics. Design manual version checking/incrementing or use entity-level updates.

### 28.15. Assuming Bulk Update Runs `@PreUpdate`

Not like per-record managed entity updates. If per-entity callbacks/domain logic are needed, choose an appropriate strategy.

### 28.16. Assuming Native DELETE Triggers JPA `@PreRemove`/Cascade

False. DB FK cascades may exist, but they do not equate to entity lifecycle callbacks.

### 28.17. Assuming Managed Entities Update State Automatically After Bulk DML

Not guaranteed. The persistence context may be stale.

### 28.18. Calling `clear` Without Flushing

`clear()` can detach and discard unflushed pending changes. Determine ordering and transaction boundaries first.

### 28.19. Retrying UPDATE Without Checking State

A retry returning count `0` can mean several things; require an idempotency contract and state verification.

### 28.20. Asserting Only Count Without Asserting Data

A query can return the expected count while modifying the wrong entity, tenant, or field. Test both data and invariants.

### 28.21. Catching Exceptions and Returning 0

Masks SQL/DB/constraint/connection errors; causes the service to misinterpret business outcomes.

### 28.22. Using COUNT Before UPDATE as "Proof" of Rows That Will Change

Concurrent transactions can alter the dataset between the two queries.

### 28.23. Using COUNT to Enforce Quotas

`COUNT` is only an observation under read-time isolation; it does not lock or guarantee invariants against concurrent inserts.

### 28.24. Treating Count as a List of IDs

`executeUpdate` does not return identities. If targets are needed, design for it explicitly.

### 28.25. Assuming Every Provider Returns Identical Native Counts

Native DML can be influenced by DB/driver/provider, especially for no-op UPDATEs, triggers, `RETURNING`, and multi-table statements.

## 29. Quick Decision Table by Business Requirement

| Requirement | Query Pattern | Count Interpretation |
|---|---|---|
| Mark exactly one paid order as shipped | UPDATE by ID + tenant + expected status | `1` succeeds at DML level; `0` no match; `>1` invariant error |
| Cancel overdue NEW orders | UPDATE by status + cutoff + tenant | `0` or more can all be valid |
| Delete all old records | DELETE by cutoff | Count is bulk-deleted target entities, excluding all DB cascades |
| Change price by ID + version | UPDATE by ID + version; manually increment version if bulk | `0` may be stale version or not found |
| Delete row with primary key | DELETE by ID + tenant | `0` may be not found in scope; `1` usually valid |
| Bulk update with JPQL entity inheritance | UPDATE/DELETE entity | Entity-level count, may differ from physical rows |
| Native UPDATE with identical existing value | Direct SQL DML | Verify matched/changed row-count semantics |
| API needs changed IDs | Query/`RETURNING`/outbox/claim table per DB | Count alone is insufficient |
| Need guarantee that result committed | Transaction manager and commit handling | Pre-commit count is insufficient |
| Need callbacks or JPA cascades per entity | Managed entity operation | Do not replace with bulk DML just to get a count |

## 30. Practice Exercises and Suggested Answers

### Exercise 1: Reading JPQL UPDATE Count

**Requirement:** Transition all `shop-a` `SalesOrder`s from `PAID` to `SHIPPED` and record the number of updated entities.

**Hint:**

```java
int affected = em.createQuery(
    """
    update SalesOrder o
    set o.status = :next
    where o.tenantId = :tenant
      and o.status = :current
    """
)
.setParameter("next", OrderStatus.SHIPPED)
.setParameter("tenant", "shop-a")
.setParameter("current", OrderStatus.PAID)
.executeUpdate();
```

With the initial fixture, expected `affected=2`.

### Exercise 2: What Does Count 0 Mean?

An UPDATE query by ID+status returns `0`.

**Suggested Answer:** No entity satisfied the entire `WHERE` clause at DML time. Cannot yet conclude the ID does not exist; status or tenant may differ.

### Exercise 3: What Type Does `executeUpdate` Return?

**Answer:** `int`, not `Long`.

### Exercise 4: Using `SELECT COUNT` with `executeUpdate`?

```java
em.createQuery(
    "select count(o) from SalesOrder o"
).executeUpdate();
```

**Answer:** Wrong API; use `getSingleResult()` with type `Long`.

### Exercise 5: Bulk DELETE with No Rows

`DELETE` `CANCELLED` orders before 2020, when no order matches.

**Answer:** `executeUpdate()` returns `0` if the statement executes cleanly; it does not throw `NoResultException` by default.

### Exercise 6: Statement by ID Returns 2

A query expected to update one order returns `affected = 2`.

**Answer:** Treat this as an invariant/query-scope violation. Roll back the transaction and inspect `WHERE`, unique constraints, tenant, and data; never just log and commit.

### Exercise 7: UPDATE Setting Three Attributes on Five Orders

**Question:** Does the count return 15 or 5?

**Hint:** Typically `5` entity instances are reported affected by the bulk update, not the number of field assignments.

### Exercise 8: FK `ON DELETE CASCADE`

Deleting one `SalesOrder` causes four `OrderLine` rows to be database-cascaded.

**Question:** Is the JPQL DELETE count guaranteed to be 5?

**Hint:** Not automatically. The bulk JPQL count reflects target entities; physical child deletes from DB cascades are not added by a portable rule.

### Exercise 9: No Transaction

**Question:** What can happen when calling bulk JPQL `executeUpdate()` outside a transaction?

**Hint:** `TransactionRequiredException`. This is not a `0` outcome.

### Exercise 10: Rollback After Count 1

UPDATE returns `1` but a subsequent SQL step violates an FK and the transaction rolls back.

**Question:** Was the Order permanently updated?

**Hint:** No. The count occurred before commit and does not guarantee commit success.

### Exercise 11: Stale Managed Entity

Load `Order#101` with status `PAID`, bulk update to `SHIPPED`.

**Question:** Are getters on the old object guaranteed to return `SHIPPED`?

**Hint:** No. Refresh/clear/use a new context appropriately.

### Exercise 12: Automatic `@Version` Update?

Bulk JPQL:

```jpql
update SalesOrder o
set o.status = :next
where o.id = :id
```

**Question:** Does it automatically check the old version and increment `@Version`?

**Hint:** Not under the default entity-level mechanism; manual version logic or managed entity updates are required.

### Exercise 13: Conditional Version Update

**Requirement:** Write a query updating status by ID, tenant, and expected version.

**Hint:**

```jpql
update SalesOrder o
set o.status = :next,
    o.version = o.version + 1
where o.id = :id
  and o.tenantId = :tenant
  and o.version = :expectedVersion
```

Applies only to compatible numeric versions; requires transactions and testing.

### Exercise 14: Version Mismatch Count 0

**Question:** Does the query in Exercise 13 returning `0` automatically throw `OptimisticLockException`?

**Answer:** Not necessarily. It is an unmatched DML statement; the service interprets it and throws a domain conflict if the contract requires it.

### Exercise 15: Native No-Op UPDATE

SQL updates `status='PAID'` when the row is already `PAID`.

**Question:** Do all databases/drivers guarantee returning `count=1`?

**Hint:** No. Native counts can reflect matched or changed rows depending on DB/driver configuration.

### Exercise 16: CriteriaUpdate

**Requirement:** Use the Criteria API to update status and read the count.

**Hint:** `cb.createCriteriaUpdate(SalesOrder.class)`, `update.set(...)`, `update.where(...)`, and `em.createQuery(update).executeUpdate()`.

### Exercise 17: CriteriaDelete

**Requirement:** Delete `CANCELLED` orders by tenant using `CriteriaDelete`.

**Hint:** `cb.createCriteriaDelete(SalesOrder.class)` then `em.createQuery(delete).executeUpdate()`.

### Exercise 18: Spring Data JPA

A repository method has `@Query("update ...")`.

**Question:** Which annotation tells Spring Data this is a modifying query?

**Suggested Answer:** `@Modifying`, along with an appropriate transaction; the method can return an `int` count.

### Exercise 19: `@Modifying(clearAutomatically=true)`

**Question:** Why can this pose a risk?

**Hint:** It clears the persistence context; any unflushed pending changes can be lost. Also, entity references become detached.

### Exercise 20: Idempotent Retry

First conditional `PAID→SHIPPED` gives `affected=1`; next call gives `affected=0`.

**Question:** Should the next call return HTTP 500?

**Hint:** Not by default. Inspect current state and idempotency policy. Count `0` may be because it is already `SHIPPED` or another condition failed.

### Exercise 21: Not Leaking Tenants

An update by ID + authorized tenant returns `0`.

**Question:** Should we query the entire database to say "this ID belongs to another tenant"?

**Hint:** No, if authorization policy forbids disclosing existence. Respond within authorized scope.

### Exercise 22: Count Has No Identity

Bulk update 100 `SalesOrder`s, `affected=100`.

**Question:** Can you know the 100 order IDs solely from the count?

**Answer:** No. You need an appropriate query/`RETURNING`/outbox/claim table.

### Exercise 23: Correctness Under Concurrency

`SELECT COUNT(PAID)=10`, then `UPDATE status PAID` yields `affected=11`.

**Question:** Does this necessarily mean the provider miscounted?

**Hint:** No. Another transaction may have altered data between the two queries; isolation/snapshots differ.

### Exercise 24: Inheritance

A `Payment` entity is stored across two tables via `JOINED` inheritance; `DELETE` one `Payment`.

**Question:** Can multiple physical SQL rows be deleted while JPQL count is `1`?

**Answer:** Yes. Target-entity count does not necessarily equal total physical rows.

### Exercise 25: Testing Results

**Requirement:** Design a test for `UPDATE SalesOrder WHERE tenant='shop-a' AND status='PAID'`.

**Hint:** Fixture with two `PAID` orders for `shop-a`, one `NEW` for `shop-a`, and one `PAID` for `shop-b`; assert `count=2`, only the exact two rows changed status, commit the transaction, and re-read in a fresh context.

### Exercise 26: Query Throws Exception

A native UPDATE violates an FK and returns no count.

**Question:** Should it be caught and `affected=0` returned?

**Answer:** No. That is a technical failure requiring proper rollback/handling.

### Exercise 27: Metrics

A batch UPDATE has `affected=400` and then rolls back.

**Question:** Is a metric saying "400 committed updates" accurate?

**Hint:** No. Distinguish attempted counts from committed outcomes, or record metrics after commit.

### Exercise 28: External Notifications

After bulk UPDATE `affected=20`, the service sends 20 emails immediately inside the transaction.

**Question:** What are the risks?

**Hint:** Identities/recipients are unknown from the count alone; the transaction may roll back; emails do not roll back; outbox/after-commit/idempotency is needed.

## 31. Practical Workflow When Using executeUpdate

A concise workflow for development teams:

```text
           Identify business data change needed
                          |
                          v
          Choose entity-level or bulk DML?
                  /               \
          Entity-level            Bulk DML
              |                       |
              v                       v
       Load managed entity      Write precise WHERE
       + domain validation      ID/tenant/status/version
              |                       |
              |                       v
              |                 Write transaction active?
              |                       |
              |                       v
              |                 executeUpdate()
              |                       |
              |                +------+------+ 
              |                |      |      |
              |                v      v      v
              |               0      1      >1
              |                |      |      |
              |            No match  OK    Check
              |            /conflict       invariant
              |                |      |      |
              |                +------+------+
              |                       |
              |                       v
              |             Flush/clear/refresh?
              |             Version/callback/cache?
              |                       |
              +-----------------------+
                          |
                          v
             Commit / rollback per outcome
                          |
                          v
               Post-commit: events/metrics
                          |
                          v
              Test state and concurrency
```

Before using a returned count to make decisions, ask yourself:

1. **Is the statement counting entities or SQL rows?** Are inheritance, triggers, or cascades involved?
2. **Is the WHERE clause tight enough?** Does it include ID, tenant, old status, and version when needed?
3. **When count is 0, what possible causes exist?**
4. **When count is >1, is it an invariant violation?**
5. **Are write transaction and rollback rules clearly defined?**
6. **Could any managed entities become stale?**
7. **Are `@Version`, callbacks, or JPA cascades required?**
8. **Are there side effects that must only occur after commit?**
9. **Do tests assert DB state rather than just the count?**
10. **Does native SQL have driver/database-specific row-count semantics?**

## 32. Quick Summary

| Scenario | Value / Handling |
|---|---|
| `Query.executeUpdate()` with valid JPQL UPDATE/DELETE | Returns `int` update/delete count |
| Bulk SELECT `COUNT` | Use `getSingleResult()`; JPQL COUNT result is typically `Long` |
| UPDATE matches 0 entities | `affected == 0`; does not automatically mean "ID does not exist" |
| UPDATE matches 1 entity | `affected == 1`; does not prove transaction committed |
| UPDATE matches multiple entities | `affected > 1`; normal for bulk jobs, error if expecting exactly one |
| DELETE parent with FK cascade | Count does not automatically include all child rows |
| `JOINED` entity inheritance | Entity count may differ from physical SQL row count |
| Native no-op UPDATE | Matched/changed rows semantics depend on DB/driver |
| No transaction for bulk DML | May throw `TransactionRequiredException` |
| Calling `executeUpdate()` on SELECT | Misuse; may throw `IllegalStateException` |
| Bulk update on entity with `@Version` | No automatic entity-level optimistic version handling |
| Count 0 with `where version=:expected` | May be conflict/stale/not found; must interpret explicitly |
| Entity already managed before bulk DML | May be stale; requires refresh/clear/context boundary |
| Calling `em.clear()` | Detaches all managed entities; watch for pending changes |
| JPQL vs. CriteriaUpdate/Delete | Same bulk DML count semantics |
| Spring Data JPA `@Modifying` | Can return `int`; requires transaction |
| Count 1 followed by external call | No commit guarantee; use outbox/after-commit when needed |
| Need affected IDs | Count is insufficient; needs dedicated design |
| Testing | Assert count **and** DB state, rollback, concurrency |

## 33. Core Takeaways

1. **`executeUpdate()` returns an `int`**, the update/delete count of the DML operation; it does not return a list of entities.
2. **JPQL bulk UPDATE/DELETE operates on entity mappings**, so the count is not necessarily the total number of physical rows written across all tables.
3. **Native SQL affected counts must be understood per database/driver/provider**, especially for no-op UPDATEs, multi-table DML, and triggers.
4. **`0` means the statement reported no targets affected**, which is insufficient to distinguish nonexistent, unauthorized, different status, or version mismatch.
5. **`1` is a DML result, not proof of successful commit**; the transaction can still roll back.
6. **`>1` must be interpreted per contract**: valid for bulk jobs, but an error if the operation was meant to alter only one entity.
7. **The `WHERE` clause is the most critical part of interpreting the count.** Consider ID, authorized tenant, expected status, cutoff, and expected version.
8. **Bulk JPQL does not automatically synchronize `@Version`, entity callbacks, and managed instances** the way entity-level updates do.
9. **The persistence context can become stale after bulk DML.** Use flush/clear/refresh in the right places and understand their side effects.
10. **Do not treat count as the number of emails, outbox events, SQL statements, or affected IDs**.
11. **Do not convert DB errors into count 0**; exceptions must be handled as technical failures.
12. **Use the count to build conditional idempotency and conflict-handling logic**, without over-inferring from a single integer.
13. **Measure post-commit results and test data state** whenever the affected count feeds critical audits or business metrics.

**Conclusion:** Reading affected record counts from `executeUpdate()` is a foundational skill when using JPQL/Criteria bulk UPDATE/DELETE and native DML in JPA. An assignment `int affected = query.executeUpdate()` is very short, yet **its meaning depends on the query, `WHERE` clause, transaction, mapping, and database**. Using the count properly helps applications detect mismatched conditions, implement safer state transitions, and monitor batch jobs, while avoiding three major pitfalls: **treating count as commit proof, treating count as physical rows across all tables, and treating bulk DML as an entity-level change with full callbacks and versioning**.
