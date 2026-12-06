# The Role of FlushModeType.AUTO and COMMIT in JPA

In JPA, modifying an attribute on a managed entity does not mean the application has immediately executed an `UPDATE` statement on the database. Similarly, calling `persist()` does not guarantee `INSERT` has run immediately, and calling `remove()` does not necessarily emit `DELETE` right away. Changes can be held in the **persistence context**, then synchronized with the database at a point determined by the JPA provider.

**Flush mode** partly governs this synchronization timing—specifically the relationship between **pending changes** and **queries executed before the transaction commits**.

JPA provides two standard values in `jakarta.persistence.FlushModeType`:

- **`FlushModeType.AUTO`:** the default mode. When executing a query under appropriate conditions, the provider must ensure that pending changes **that could affect the query result** are visible when processing the query. The provider may flush before the query or use another method to satisfy this requirement.
- **`FlushModeType.COMMIT`:** favors synchronizing when the transaction commits; the effect of unflushed changes on query results prior to commit **is not guaranteed by the JPA specification**.

Important point: **AUTO does not mean "every query immediately triggers INSERT/UPDATE"**, and **COMMIT does not mean "definitely no SQL before commit"**. Neither changes the meaning of commit or rollback.

This lesson explains standard semantics, persistence context lifecycle, how to configure flush mode, practical examples, effects on JPQL, Spring Data JPA, performance, error handling, and common misconceptions.

## 1. Where does flush fit in the persistence lifecycle?

### 1.1. The persistence context is where JPA tracks entities

`EntityManager` manages entities within a **persistence context**. For managed entities, the provider can track changes and plan how to synchronize them with SQL.

Example:

~~~java
PurchaseOrder order =
    entityManager.find(PurchaseOrder.class, orderId);

order.setStatus(OrderStatus.PAID);
~~~

If `order` is managed and inside an appropriate transaction, JPA can detect the modified state (*dirty checking*) and queue an `UPDATE` for synchronization. However, at the moment the setter is called, you cannot claim an SQL statement has been sent.

A typical flow:

~~~text
Java application                Persistence context             Database
       |                                 |                           |
       | em.find(id)                     |                           |
       |-------------------------------->|------ potential SELECT -->|
       |<--------------------------------|<--------------------------|
       |                                 |                           |
       | order.setStatus(PAID)           |                           |
       |-------------------------------->| records change            |
       |                                 |                           |
       | em.flush() or auto flush        |                           |
       |-------------------------------->|------ UPDATE ------------>|
       |                                 |                           |
       | transaction.commit()            |                           |
       |----------------------------------------------------------->|
       |                                 |                        COMMIT
       v                                 v                           v
~~~

Whether the provider sends SQL in the exact count and order shown depends on mapping, transactions, key generators, batching, and implementation. The diagram illustrates **responsibility milestones**, not a mandatory execution schedule.

### 1.2. Four easily confused actions

| Action | Primary effect | Guarantees the transaction committed? |
|---|---|---|
| `entityManager.persist(entity)` | Requests management and persistence of a new entity | No |
| Modifying a field on a managed entity | Changes state in context; may require SQL `UPDATE` | No |
| `entityManager.flush()` | Synchronizes pending changes to the DB within the transaction | No |
| `transaction.commit()` | Ends and confirms the transaction per the DB | Yes, once commit truly succeeds |

`FlushModeType` adjusts **automatic flushing** behavior; it does not replace the `flush()` API and does not turn a query into a transaction commit.

### 1.3. Flush differs from commit

Conceptual SQL example:

~~~sql
BEGIN;

UPDATE purchase_order
SET status = 'PAID'
WHERE id = 100;

-- Corresponds to SQL sent at flush.
-- The transaction is still open.

ROLLBACK;
~~~

The `UPDATE` ran, yet was rolled back. Only if `ROLLBACK` is replaced with `COMMIT` and commit succeeds is the effect confirmed.

Therefore:

> **Flush synchronizes SQL within a transaction; commit confirms the transaction.**

Even if flush succeeds, the transaction can still fail due to deferred constraint checks, concurrency conflicts, or other issues at commit.

## 2. The two standard constants of `FlushModeType`

Jakarta Persistence API:

~~~java
import jakarta.persistence.FlushModeType;

FlushModeType auto = FlushModeType.AUTO;
FlushModeType commit = FlushModeType.COMMIT;
~~~

### 2.1. AUTO — Guaranteeing visibility of query-relevant changes

With `AUTO`, when `EntityManager` executes a query inside a properly joined transaction context, the JPA provider is responsible for ensuring **changes in the persistence context that could affect the query result are reflected in query processing**.

The provider can achieve this in one of several ways:

1. Flush relevant changes to the DB before running the query.
2. Use another mechanism guaranteeing equivalent semantics, if supported by the implementation.
3. Decide no flush is needed if pending changes cannot affect the query result.

Hence, this is the accurate statement:

> With AUTO, **query results must reflect relevant pending changes per the JPA contract**, though **there is no promise that every query runs a full flush**.

How Hibernate or EclipseLink optimize relevance checks can vary across versions, query APIs, mappings, and databases.

### 2.2. COMMIT — No guarantee on visibility of pending changes in queries

With `COMMIT`, the provider generally defers automatic flushing until the transaction commit stage, unless other operations or reasons require SQL earlier.

However, the JPA specification **leaves unspecified** the effect of changes already in the persistence context—but not yet flushed—on query results before commit. A query might see old data, new data, or a combination depending on context/provider; the application **must not rely on a specific outcome**.

In particular, **COMMIT is not defined as a "always read stale/old data" mode**. If SQL ran early or the provider synchronized via another mechanism, the query may see the changes.

### 2.3. Comparison table

| Aspect | `AUTO` | `COMMIT` |
|---|---|---|
| Part of standard JPA? | Yes | Yes |
| JPA default? | **Yes** | No |
| Automatically flushes before every query? | **Not required** | Does not promise never to flush |
| Visibility of pending changes affecting a query | Guaranteed in appropriate contexts | **Not guaranteed by specification** |
| Can SQL writes occur before commit? | Yes | **Yes** |
| Explicit `flush()` works? | Yes | Yes |
| On successful commit, must valid changes sync? | Yes | Yes |
| Successful flush means commit succeeds? | No | No |
| Can roll back after SQL has run? | Yes | Yes |
| Suitable when | Consistency between managed changes and subsequent queries is needed | Unspecified pre-commit visibility is acceptable to avoid some query-triggered flushes |

### 2.4. An essential rule

**AUTO places a requirement on query processing results; COMMIT removes that guarantee for unflushed state.** These two values do not mean "AUTO auto-commits" and "COMMIT writes on query".

## 3. Example entity to trace flush mode

Suppose an order system uses a status enum:

~~~java
package com.example.shop.domain;

public enum OrderStatus {
    NEW,
    PAID,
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
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.SequenceGenerator;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

import java.math.BigDecimal;

@Entity
@Table(name = "purchase_order")
public class PurchaseOrder {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "purchase_order_gen"
    )
    @SequenceGenerator(
        name = "purchase_order_gen",
        sequenceName = "purchase_order_seq",
        allocationSize = 1
    )
    private Long id;

    @Version
    private long version;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 20)
    private OrderStatus status = OrderStatus.NEW;

    @Column(
        name = "total",
        nullable = false,
        precision = 14,
        scale = 2
    )
    private BigDecimal total;

    protected PurchaseOrder() {
    }

    public PurchaseOrder(BigDecimal total) {
        if (total == null || total.signum() < 0) {
            throw new IllegalArgumentException("Invalid order total");
        }
        this.total = total;
    }

    public Long getId() {
        return id;
    }

    public OrderStatus getStatus() {
        return status;
    }

    public void markPaid() {
        if (status != OrderStatus.NEW) {
            throw new IllegalStateException(
                "Only NEW orders can become PAID"
            );
        }
        status = OrderStatus.PAID;
    }

    public BigDecimal getTotal() {
        return total;
    }
}
~~~

With PostgreSQL, a conceptual schema could be:

~~~sql
CREATE SEQUENCE purchase_order_seq
    START WITH 1 INCREMENT BY 1;

CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    version BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL,
    total DECIMAL(14,2) NOT NULL
);
~~~

`@Version` enables optimistic locking when the entity is updated. Exact SQL and synchronization order in the examples depend on the provider; the schema must match the actual mapping.

In the following sections, `em` is an `EntityManager` and `emf` is a configured `EntityManagerFactory`.

## 4. AUTO on persist followed by a JPQL query

Suppose before the transaction, the table has no orders in `NEW` status with total 120,000.

~~~java
em.setFlushMode(FlushModeType.AUTO);

tx.begin();

PurchaseOrder order =
    new PurchaseOrder(new BigDecimal("120000.00"));

em.persist(order);

Long count = em.createQuery(
        "SELECT COUNT(o) FROM PurchaseOrder o " +
        "WHERE o.status = :status",
        Long.class
    )
    .setParameter("status", OrderStatus.NEW)
    .getSingleResult();

System.out.println("Count = " + count);

tx.rollback();
~~~

In an AUTO context with a joined transaction, a newly persisted NEW entity can change the `COUNT` query result. The provider must process the query in a way that reflects appropriate changes. In common practice, it flushes the `INSERT` before executing the count SQL statement.

Inspecting SQL logs may show:

~~~sql
SELECT nextval('purchase_order_seq');
INSERT INTO purchase_order (...);
SELECT COUNT(*) FROM purchase_order WHERE status = 'NEW';
~~~

This is a **typical execution possibility**, not a mandatory SQL sequence for every provider. When preexisting NEW orders exist, `count` is the total number of matching orders; the example does not assert it is always 1.

More importantly, **right after this query, the transaction can still roll back**. `COUNT` seeing the new order does not prove the order committed.

### 4.1. Do not state "AUTO always flushes before SELECT"

If there are no pending changes, the provider does not need to flush just to run a query. If changes only involve another table and cannot affect the query, the provider can also skip flushing at that point.

Example:

~~~java
customer.setDisplayName("New name");

// Query only counts products, unrelated to customer:
Long productCount = em.createQuery(
    "SELECT COUNT(p) FROM Product p", Long.class
).getSingleResult();
~~~

One provider may conclude the Customer change does not affect the Product query and skip flushing Customer beforehand. Another provider may flush more broadly; both can satisfy the AUTO contract.

Do not design logic around the exact number of `INSERT`/`UPDATE` statements appearing before a specific query, unless it is a specific behavior documented by your provider and verified in your project.

### 4.2. What counts as "could affect the query"?

Relevant changes include:

- Persisting a new entity that may match the filter.
- Removing an entity that may currently be queried.
- Modifying a field used in `WHERE`.
- Modifying a field selected in `SELECT` or used for sorting.
- Modifying a relationship that alters `JOIN` results.
- Modifying data that alters `COUNT`, `SUM`, or other aggregates.

This is why AUTO is crucial for workflows that "write within a transaction, then use JPQL to decide the next step".

## 5. COMMIT on persist then query: do not assume the result

Same operations, but configured with COMMIT:

~~~java
em.setFlushMode(FlushModeType.COMMIT);

tx.begin();

PurchaseOrder order =
    new PurchaseOrder(new BigDecimal("120000.00"));

em.persist(order);

Long count = em.createQuery(
        "SELECT COUNT(o) FROM PurchaseOrder o " +
        "WHERE o.status = :status",
        Long.class
    )
    .setParameter("status", OrderStatus.NEW)
    .getSingleResult();

tx.commit();
~~~

Do not write a test like this:

~~~java
// Not portable:
assertEquals(0L, count);
~~~

reasoning that "COMMIT hasn't flushed, so the query definitely won't see the new order". This assumption is **not guaranteed by JPA**.

Also do not write:

~~~java
// Also not guaranteed by the spec if unflushed:
assertEquals(1L, count);
~~~

even when there is only one NEW order and no prior changes. With COMMIT, visibility of unflushed pending changes to queries is **unspecified**. Depending on provider, ID generation strategy, early synchronization, and query type, results may vary.

### 5.1. What if the query really must see changes under COMMIT?

Flush explicitly before the query:

~~~java
em.setFlushMode(FlushModeType.COMMIT);

tx.begin();

PurchaseOrder order =
    new PurchaseOrder(new BigDecimal("120000.00"));

em.persist(order);

// Synchronize SQL within the transaction.
em.flush();

Long count = em.createQuery(
        "SELECT COUNT(o) FROM PurchaseOrder o " +
        "WHERE o.status = :status",
        Long.class
    )
    .setParameter("status", OrderStatus.NEW)
    .getSingleResult();

tx.commit();
~~~

`flush()` puts pending changes into the DB within the current transaction. Subsequent DB queries in the same transaction can see those written changes per the DB's transaction/isolation rules.

This provides a clear synchronization boundary when code depends on query results after modifying managed state.

**Note:** `flush()` has not committed; another transaction at the common `READ COMMITTED` isolation level generally does not see those uncommitted rows.

### 5.2. What if queries do not need to see changes?

Suppose a transaction only builds a batch of orders and commits; no query logic depends on them prior to commit. In that case, COMMIT can be a reasonable option to reduce query-triggered synchronizations.

However, measure performance and understand your provider before switching modes; the difference is not just speed, but also data visibility semantics across operations in a transaction.

## 6. AUTO when updating a managed entity then querying

Suppose the DB contains:

~~~text
purchase_order
id=10, status=NEW, total=120000.00
~~~

Inside a transaction:

~~~java
em.setFlushMode(FlushModeType.AUTO);
tx.begin();

PurchaseOrder order =
    em.find(PurchaseOrder.class, 10L);

order.markPaid();

Long paidCount = em.createQuery(
        "SELECT COUNT(o) FROM PurchaseOrder o " +
        "WHERE o.status = :status",
        Long.class
    )
    .setParameter("status", OrderStatus.PAID)
    .getSingleResult();

tx.rollback();
~~~

Calling `markPaid()` updates the managed entity from NEW to PAID, which can affect the `COUNT` filtering by `status = PAID`. AUTO must ensure query processing reflects relevant changes within an appropriate transaction context.

Commonly observed execution:

~~~text
find(10)        -> SELECT (if not already in context)
markPaid()      -> updates state in memory
COUNT(PAID)     -> provider flushes UPDATE if needed, then SELECT COUNT
rollback()      -> UPDATE is rolled back
~~~

Seeing the entity in PAID state in Java does not mean the record is committed. It only describes the current state of the managed object and pending/flushed changes in the transaction.

### 6.1. COMMIT can leave queries using unsynchronized data

If AUTO is changed to COMMIT and `flush()` is omitted:

~~~java
em.setFlushMode(FlushModeType.COMMIT);
tx.begin();

PurchaseOrder order =
    em.find(PurchaseOrder.class, 10L);

order.markPaid();

Long paidCount = em.createQuery(
        "SELECT COUNT(o) FROM PurchaseOrder o " +
        "WHERE o.status = :status",
        Long.class
    )
    .setParameter("status", OrderStatus.PAID)
    .getSingleResult();

tx.commit();
~~~

Do not use `paidCount` to make a business decision that **must** include the new PAID state, unless you explicitly flush or have another guaranteed mechanism. Under COMMIT, the query result may not reflect the pending update.

### 6.2. A query returning entities can differ from a query returning scalars/aggregates

Example:

~~~java
PurchaseOrder same =
    em.find(PurchaseOrder.class, 10L);
~~~

If `order` is already managed in the same persistence context, `find` usually returns the exact same object:

~~~java
same == order  // typically true
~~~

and `same.getStatus()` can be PAID even though the SQL `UPDATE` has not run yet.

This differs from `SELECT COUNT(o)`, a scalar query that may be evaluated in the DB. Under COMMIT, this situation can arise:

~~~text
Managed entity in Java:         status = PAID
Column in DB before flush:      status = NEW
JPQL COUNT(status = PAID):      not guaranteed to reflect PAID
~~~

Do not view this as a contradiction; it is the difference between the **identity map/managed object** and **DB query results before synchronization**.

## 7. AUTO with remove and relationship changes

Flush mode does not apply only to `persist` and updates.

### 7.1. Removed entities

~~~java
tx.begin();

PurchaseOrder order =
    em.find(PurchaseOrder.class, orderId);

em.remove(order);

Long count = em.createQuery(
        "SELECT COUNT(o) FROM PurchaseOrder o",
        Long.class
    )
    .getSingleResult();
~~~

If the deleted entity can affect `COUNT`, AUTO requires the query to reflect the change appropriately during processing. The provider may flush `DELETE` before the query.

With COMMIT without flushing, **do not assume for certain** that `COUNT` has subtracted the removed entity.

### 7.2. Relationships and join tables

Suppose `PurchaseOrder` has a `@OneToMany` of order lines, or `Student` links to many `Course`s via a join table. Adding or removing links in a managed context can generate:

- `INSERT`/`DELETE` in the join table.
- Foreign key `UPDATE`.
- `INSERT`/`DELETE` of dependent entities due to cascade and `orphanRemoval`.

A JPQL query with `JOIN` or `COUNT` over that relationship can be affected by pending changes. AUTO requires proper visibility semantics within its active scope; COMMIT does not guarantee seeing them before flush.

### 7.3. Cascade and orphanRemoval

If `removeLine(...)` removes an `OrderLine` from a relationship with `orphanRemoval = true`, the element can be deleted on flush. Flush mode affects automatic synchronization timing, but **does not replace ownership design**. In bidirectional relationships, you must update the owning side and collection consistently; AUTO cannot fix an improperly linked business graph.

## 8. Configuring flush mode on EntityManager

Standard API:

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.FlushModeType;

EntityManager em = emf.createEntityManager();

em.setFlushMode(FlushModeType.AUTO);

FlushModeType current = em.getFlushMode();
~~~

`EntityManager.setFlushMode(...)` sets the flush mode applied to the entity manager's operations, including queries without a per-query override.

Normally:

~~~java
em.getFlushMode() == FlushModeType.AUTO
~~~

when no configuration change has been made, since AUTO is JPA's default. In framework/provider environments that customize flush modes, inspect the actual state if specific behavior matters.

### 8.1. Example in a resource-local transaction

~~~java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    em.setFlushMode(FlushModeType.COMMIT);

    tx.begin();

    PurchaseOrder order =
        new PurchaseOrder(new BigDecimal("50000.00"));

    em.persist(order);

    // No guarantee a query sees the pending insert unless flushed.
    em.flush();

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

This is a `RESOURCE_LOCAL` example. In JTA or Spring-managed transactions, do not mix `getTransaction()` directly with the container's transaction manager.

### 8.2. Do not change the mode arbitrarily mid-transaction

If an arbitrary service calls:

~~~java
em.setFlushMode(FlushModeType.COMMIT);
~~~

on a shared `EntityManager` within a transaction, subsequent queries can be affected until the mode is changed back. This makes semantic behavior hard to predict in other layers.

If only one specific query can accept `COMMIT` semantics, it is usually cleaner to set the **flush mode at the Query level** rather than mutating the entire `EntityManager`'s mode.

## 9. Configuring flush mode per Query

JPA provides `Query.setFlushMode(FlushModeType)` and `TypedQuery.setFlushMode(FlushModeType)`.

Example:

~~~java
em.setFlushMode(FlushModeType.AUTO);

TypedQuery<Long> query = em.createQuery(
    "SELECT COUNT(o) FROM PurchaseOrder o",
    Long.class
);

query.setFlushMode(FlushModeType.COMMIT);

Long count = query.getSingleResult();
~~~

In this case, **only the `query` instance** uses flush mode COMMIT. `EntityManager` retains AUTO for other queries that do not override it.

Opposite example:

~~~java
em.setFlushMode(FlushModeType.COMMIT);

TypedQuery<Long> query = em.createQuery(
    "SELECT COUNT(o) FROM PurchaseOrder o",
    Long.class
);

query.setFlushMode(FlushModeType.AUTO);

Long count = query.getSingleResult();
~~~

Here, the individual query requests AUTO, even though `EntityManager` is set to COMMIT.

### 9.1. Precedence

You can picture it as:

~~~text
Query is executed
          |
          v
Did Query call setFlushMode(...) specifically?
          |
          +-- Yes --> use Query's flush mode
          |
          +-- No  --> use effective flush mode on EntityManager
                            |
                            +-- JPA default: AUTO
~~~

A Query-level override does not permanently alter the `EntityManager`'s flush mode.

### 9.2. Retrieving the flush mode value

~~~java
FlushModeType emMode = em.getFlushMode();

TypedQuery<Long> q = em.createQuery(
    "SELECT COUNT(o) FROM PurchaseOrder o",
    Long.class
);

FlushModeType queryMode = q.getFlushMode();
~~~

Per the standard API, if a Query has no explicit flush mode, `getFlushMode()` reflects the effective mode from `EntityManager`. When certainty is required, set the mode explicitly on the query rather than guessing whether the provider kept an earlier setting.

### 9.3. When to override on Query?

Consider query-level COMMIT when:

- The query only reads data independent of current pending changes.
- The transaction performs many writes in other areas, while an independent reporting query does not need prior synchronization.
- The team clearly understands that visibility of pending changes to that query is unspecified.
- Measurements prove flushing before the query creates significant cost in the specific use case.

Consider query-level AUTO when:

- `EntityManager` is configured as COMMIT for overall reasons.
- A specific query must receive results consistent with earlier managed changes.

Do not pick COMMIT just because its name sounds "safer" or "read-only-like". It controls visibility and synchronization timing, not write permissions.

## 10. Flush mode is not read-only mode

A misconception:

~~~java
em.setFlushMode(FlushModeType.COMMIT);
~~~

and concluding "EntityManager is now in read-only mode".

**Incorrect.** COMMIT does not forbid `persist`, `merge`, `remove`, or dirty checking. It only adjusts auto-flush/visibility semantics per the JPA contract. When the transaction commits, valid changes can still be written.

Similarly, AUTO does not turn every query into a write statement; a read query remains a read query, though it may trigger synchronization of earlier changes in the same persistence context.

Distinction:

| Concept | Responsibility |
|---|---|
| `FlushModeType.AUTO` | Guarantees visibility of pending changes that could affect queries |
| `FlushModeType.COMMIT` | Does not guarantee such visibility before flush/commit |
| Spring `@Transactional(readOnly = true)` | Framework hint/configuration for read transactions, depends on transaction manager/provider |
| `@Column(updatable = false)` | Metadata excluding a column from mapping-driven SQL updates |
| Database read-only transaction | Mechanism/hint managed by transaction manager/DB |
| Hibernate-specific read-only entity/session | Provider-specific feature that may affect dirty checking |
| Query returning DTO/projection | Way of limiting read data, not a flush mode |

Some Spring/Hibernate integrations may optimize flushing when `@Transactional(readOnly = true)` is used. However, this is **not the definition of `FlushModeType.COMMIT`**, and details depend on configuration/version.

## 11. Flush mode and Spring Data JPA

In Spring, transactions are commonly managed with `@Transactional`:

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.FlushModeType;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final EntityManager em;

    public OrderService(EntityManager em) {
        this.em = em;
    }

    @Transactional
    public long markPaidAndCount(Long orderId) {
        PurchaseOrder order =
            em.find(PurchaseOrder.class, orderId);

        if (order == null) {
            throw new IllegalArgumentException("Order not found");
        }

        order.markPaid();

        em.setFlushMode(FlushModeType.AUTO);

        return em.createQuery(
                "SELECT COUNT(o) FROM PurchaseOrder o " +
                "WHERE o.status = :status",
                Long.class
            )
            .setParameter("status", OrderStatus.PAID)
            .getSingleResult();
    }
}
~~~

Here `@Transactional` provides the transaction boundary through Spring. If the method is called via proxy and opens the outermost transaction, Spring commits after the method body returns normally. If the method participates in a larger transaction, commit may happen later in the outer service.

**Do not use the `COUNT` or ID returned inside the method as proof that the outermost transaction has committed.**

### 11.1. What are `save()` and `saveAndFlush()`?

With Spring Data JPA:

~~~java
PurchaseOrder saved = repository.save(order);
~~~

`save` inspects entity state to call `persist` or `merge`; it is not an API asserting the transaction just ended.

~~~java
PurchaseOrder saved = repository.saveAndFlush(order);
~~~

`saveAndFlush` requests a flush after saving. Yet **flush is not commit**; if the outermost transaction rolls back, the SQL effects are undone.

If a service needs to be sure a subsequent query sees the new state, `saveAndFlush` or `entityManager.flush()` can help create a synchronization boundary. However, do not flush unconditionally after every edit without a specific observation/constraint requirement, as it can increase synchronizations and reduce batching efficiency.

### 11.2. `@Transactional(readOnly = true)` does not replace understanding flush

Some Spring/Hibernate setups optimize read transactions by changing flush or dirty-checking behavior. If a method is marked `readOnly` yet modifies a managed entity, do not rely on behavior that "seems to save anyway" or "seems not to save".

Declare read/write transactions accurately according to business intent, and do not use COMMIT as a way to hide write operations inside a read-only workflow.

### 11.3. Transaction propagation

Example:

~~~java
@Transactional
public void checkout(Long orderId) {
    orderService.markPaidAndCount(orderId);
    shippingService.reserveShipment(orderId);
}
~~~

If both services participate in the outer transaction via `REQUIRED` propagation, flushing may happen inside the inner service, while commit belongs to the outer transaction. If `reserveShipment` throws an exception causing rollback, SQL flushed earlier is also rolled back.

Flush mode does not change transaction propagation rules.

## 12. INSERTs can occur before commit even when using COMMIT

A common false claim:

> "Using `FlushModeType.COMMIT` means no SQL is sent before commit."

Incorrect. There are several reasons SQL can run early:

- `entityManager.flush()` is called explicitly.
- A key generation strategy like `GenerationType.IDENTITY` needs to execute `INSERT` to receive the generated key, depending on the provider.
- The provider has internal synchronization or SQL execution mechanisms allowed by the specification.
- Other operations require database interaction.
- An individual query overrides `AUTO` while the EntityManager is COMMIT.

IDENTITY example:

~~~java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
~~~

The provider usually must insert to receive the ID value from the database identity column. Therefore, INSERT statements can appear before commit even if EntityManager is set to COMMIT.

Similarly, a SEQUENCE:

~~~java
@Id
@GeneratedValue(strategy = GenerationType.SEQUENCE)
private Long id;
~~~

can cause the provider to call the sequence early to obtain the ID. **Calling a sequence does not mean flushing an entity INSERT**. Do not use a `SELECT nextval(...)` log to infer that all entity data has been written.

### 12.1. Why does this matter in benchmarks?

If a test measures that with IDENTITY, both AUTO and COMMIT emit INSERT right at `persist`, you cannot conclude flush mode has no effect. You must also measure managed updates, multiple consecutive queries, associations, and flush/commit timing.

Conversely, if testing with SEQUENCE shows COMMIT emits fewer INSERTs before queries, that may be a provider-specific optimization, not a JPA guarantee on SQL statement counts.

## 13. Flush mode when no transaction is active or context has not joined

`flush()` is not a standalone operation capable of writing changes without an appropriate transaction.

In standard JPA, requesting a flush when there is no active transaction or the persistence context has not joined a transaction can lead to `TransactionRequiredException` or an appropriate transaction error.

An example of **how not to do it**:

~~~java
EntityManager em = emf.createEntityManager();

PurchaseOrder order =
    new PurchaseOrder(new BigDecimal("10000.00"));

em.persist(order);
em.flush(); // No resource-local transaction has begun.
~~~

With resource-local transactions, start the transaction first:

~~~java
EntityTransaction tx = em.getTransaction();

tx.begin();
em.persist(order);
em.flush();
tx.commit();
~~~

In JTA or container-managed transactions, there must be an active transaction and an appropriately joined entity manager. Do not use `getTransaction()` if the entity manager belongs to container/framework-managed JTA.

### 13.1. AUTO does not create transactions automatically

If an application simply runs a SELECT outside a transaction, having `AUTO` on the `EntityManager` does not mean the provider starts a write transaction on its own and flushes pending changes at all costs. AUTO's synchronization obligation is tied to the transaction context that the persistence context has joined, per JPA rules.

### 13.2. Unsynchronized persistence contexts

JPA provides `SynchronizationType.UNSYNCHRONIZED` for advanced scenarios. A persistence context can exist without having joined a transaction yet, requiring `joinTransaction()` in appropriate environments before flushing changes to the transaction.

Therefore, when observing AUTO "not flushing as expected", check all of:

- Is a transaction actually active?
- Does the EntityManager belong to the right persistence context?
- Has the context joined the transaction?
- Did the query override flush mode?
- Are there pending changes that could affect the query?

Do not immediately blame `FlushModeType` while overlooking transaction conditions.

## 14. Flush, visibility, and database isolation are two different layers

Suppose Transaction A modifies an order and flushes:

~~~text
Transaction A                         Transaction B
-----------------------------------   ----------------------------------
BEGIN                                 BEGIN
UPDATE order SET status = 'PAID'
(sent by flush)
SELECT order -> sees PAID             SELECT order -> typically still sees NEW
                                      under READ COMMITTED
COMMIT
                                      new SELECT -> may see PAID
                                      depending on isolation/snapshot
~~~

Explanation:

1. **Flush** sends A's pending SQL to the database.
2. **Transaction A** can read back changes it wrote itself.
3. **Transaction B** is protected by isolation and generally does not see A's uncommitted changes.
4. **Commit** confirms A's effects.
5. If B is using snapshot isolation/repeatable read, a query in B after A commits may still read B's older snapshot.

Flush mode controls query processing within the persistence context; it does not override database isolation rules. Do not think AUTO makes all other transactions automatically see pending data.

### 14.1. First-level cache can add to the confusion

`EntityManager.find` can return a managed entity directly from the persistence context. If a field in Java changed, code calling the getter sees the new value, even before flush and commit.

By contrast, an aggregate query or native SQL may depend on database state. Under COMMIT before flush, these two read paths can diverge from what the application imagines.

Distinguish three layers of observation:

~~~text
(1) Managed entity in Java
(2) Flushed SQL state within the current transaction
(3) Committed state observable by other transactions
~~~

`FlushModeType` sits mainly at the (1) → (2) boundary during queries and commit; database isolation/transactions govern (2) → (3).

## 15. JPQL, Criteria, and native SQL queries

### 15.1. JPQL

Example:

~~~java
Long count = em.createQuery(
    "SELECT COUNT(o) FROM PurchaseOrder o " +
    "WHERE o.status = :status",
    Long.class
)
.setParameter("status", OrderStatus.PAID)
.getSingleResult();
~~~

JPQL operates on entities and mapped properties. The provider has metadata to determine which changes could affect the query and can optimize flushing.

AUTO must guarantee appropriate visibility semantics; COMMIT does not guarantee results reflect pending changes before flush.

### 15.2. Criteria API

Criteria is also a JPA query; conceptual example:

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Long> cq = cb.createQuery(Long.class);
Root<PurchaseOrder> root = cq.from(PurchaseOrder.class);

cq.select(cb.count(root));
cq.where(cb.equal(
    root.get("status"),
    OrderStatus.PAID
));

Long count = em.createQuery(cq).getSingleResult();
~~~

Queries created from Criteria can also be configured with a flush mode:

~~~java
TypedQuery<Long> query = em.createQuery(cq);
query.setFlushMode(FlushModeType.AUTO);
Long count = query.getSingleResult();
~~~

It is not a mechanism that bypasses flush mode; fundamentally it is still a JPA query.

### 15.3. Native SQL

A native query:

~~~java
Object result = em.createNativeQuery(
    "SELECT COUNT(*) FROM purchase_order WHERE status = 'PAID'"
).getSingleResult();
~~~

may trigger flushing differently from JPQL because it is harder for the provider to accurately parse arbitrary SQL tables/effects. Hibernate or other providers may behave differently across JPA APIs vs. native Session APIs, versions, and query-space synchronization.

Therefore, **do not deduce a rigid rule like "native queries always flush" or "native queries never flush"** across all providers. If a native query's result must reflect pending entity changes, the simpler, clearer approach is:

~~~java
em.flush();

Object result = em.createNativeQuery(
    "SELECT COUNT(*) FROM purchase_order WHERE status = 'PAID'"
).getSingleResult();
~~~

This still requires an appropriate transaction and does not replace commit.

### 15.4. Direct JDBC operations outside the persistence context

If the application uses JDBC to modify tables and then continues using managed entities, the JPA persistence context may hold stale state. Flush mode **does not automatically synchronize backwards from JDBC into managed objects**.

Depending on the situation, you may need to:

- Design consistent operation ordering and transactions.
- `flush()` before JDBC reads unsynchronized JPA state.
- `refresh(entity)` to reload a managed entity when appropriate.
- `clear()` to discard stale managed state and re-read if needed.
- Avoid mixing multiple write paths on the same data without a synchronization strategy.

Remember that `clear()` detaches entities and can discard **unflushed** changes. Do not call clear as a way to "refresh everything" when pending work remains.

## 16. Bulk UPDATE/DELETE and the persistence context

JPQL bulk DML differs from editing individual managed entities:

~~~java
int changed = em.createQuery(
    "UPDATE PurchaseOrder o " +
    "SET o.status = :paid " +
    "WHERE o.status = :newStatus"
)
.setParameter("paid", OrderStatus.PAID)
.setParameter("newStatus", OrderStatus.NEW)
.executeUpdate();
~~~

A bulk update runs directly against the database and does not automatically synchronize every `PurchaseOrder` instance already managed in the context the way per-entity dirty checking does. The persistence context may continue holding objects with old state after a bulk update.

An intentional workflow when bulk DML is needed:

~~~java
tx.begin();

// Push pending changes so the DB is in the proper state before bulk DML.
em.flush();

int changed = em.createQuery(
    "UPDATE PurchaseOrder o " +
    "SET o.status = :paid " +
    "WHERE o.status = :newStatus"
)
.setParameter("paid", OrderStatus.PAID)
.setParameter("newStatus", OrderStatus.NEW)
.executeUpdate();

// Only clear after handling all pending changes you want to keep.
// clear detaches managed entities.
em.clear();

tx.commit();
~~~

Here `clear()` prevents continuing to use cached entities that conflict with data after the bulk update. Understand that bulk DML has separate rules for optimistic locking, lifecycle callbacks, and associations; do not treat it like calling setters on each entity.

**Flush mode does not completely solve the stale persistence context issue after bulk DML.** That is a different synchronization layer.

## 17. Optimistic locking, constraints, and flush-time errors

One benefit of explicit flush is detecting certain SQL errors before reaching the end of the transaction.

### 17.1. Constraints can fail at flush

For example, creating an entity with a business order code that must be UNIQUE:

~~~java
@Column(name = "external_code", nullable = false, unique = true)
private String externalCode;
~~~

If two transactions insert duplicate codes, one transaction may be rejected by the DB when `INSERT` executes, potentially at flush or commit.

~~~java
tx.begin();
em.persist(order);
em.flush(); // Can detect UNIQUE violation here.
~~~

However, **not every error is checked at flush**. Deferred constraints, serialization conflicts, or commit-time connection failures can occur later.

### 17.2. Optimistic locking can also fail during synchronization

If an entity has `@Version`, the provider usually generates conditional update SQL checking the version. When state has been changed by another transaction, synchronizing the update can raise `OptimisticLockException` or an equivalent exception.

The error may be detected at flush or commit, depending on when the update actually executes. Switching AUTO to COMMIT may simply delay when the error surfaces if SQL is deferred; it does not mean COMMIT disables optimistic locking.

### 17.3. Do not continue using a failed transaction as if nothing happened

When flush fails with a `PersistenceException` or severe DB error, the transaction may already be marked rollback-only and the persistence context may no longer be in a safe state to continue operating.

In resource-local transactions, typically handle it as:

~~~java
try {
    tx.begin();

    em.persist(order);
    em.flush();

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
}
~~~

Do not "catch the exception and keep querying" without checking transaction status and resolving the root cause.

### 17.4. Flushing multiple times does not commit multiple times

~~~java
tx.begin();
em.persist(order1);
em.flush();

em.persist(order2);
em.flush();

tx.rollback();
~~~

Both flushes may have sent INSERTs, yet rollback cancels the transaction's changes. Adding more `flush()` calls does not create separate committed transactions.

## 18. Performance: AUTO can create extra synchronization passes

Suppose a service saves many entities and runs a query after every few inserts:

~~~java
for (int i = 0; i < 1000; i++) {
    em.persist(new PurchaseOrder(
        new BigDecimal("10000.00")
    ));

    if (i % 10 == 0) {
        em.createQuery(
            "SELECT COUNT(o) FROM PurchaseOrder o",
            Long.class
        ).getSingleResult();
    }
}
~~~

With AUTO, the `COUNT` query may force the provider to synchronize related pending inserts repeatedly. This can:

- Cause extra round-trips to the DB.
- Reduce the ability to group many inserts/updates into a single batch.
- Surface certain constraint errors earlier.
- Increase SQL work before business logic concludes.

However, switching to COMMIT **is not a harmless optimization**, because the count before commit will no longer be guaranteed to reflect the newly persisted entities.

### 18.1. Optimize by reducing queries, not just changing mode

If the goal is simply counting newly created items, you can count in memory when reasonable:

~~~java
int createdCount = 0;

for (OrderRequest request : requests) {
    em.persist(toEntity(request));
    createdCount++;
}
~~~

If you need the total existing orders in the DB plus newly created ones, consider isolation, concurrency, and business requirements; simple addition may not be equivalent to a consistent query.

Other approaches:

- Group write operations first and run queries afterward.
- Use one explicit flush at the required synchronization point rather than continuously interleaving queries.
- Choose appropriate batching/generators per provider documentation.
- Use dedicated projection/aggregate queries only when genuinely needed.
- Measure actual SQL counts and timings before changing flush mode.

### 18.2. When COMMIT can be reasonable

A transaction has many pending changes, yet interleaved queries **must not depend on decisions from those changes**, such as reading an independent configuration catalog.

~~~java
em.setFlushMode(FlushModeType.AUTO);

TypedQuery<ShippingRate> rateQuery = em.createQuery(
    "SELECT r FROM ShippingRate r " +
    "WHERE r.regionCode = :region",
    ShippingRate.class
);

rateQuery.setParameter("region", region);
rateQuery.setFlushMode(FlushModeType.COMMIT);

List<ShippingRate> rates = rateQuery.getResultList();
~~~

This illustrates overriding a single query. It is only sound if pending changes in the transaction **cannot make an observable business difference** when calculating shipping rates.

### 18.3. Benchmark under realistic conditions

To evaluate performance, measure:

1. SQL statement count and batch count.
2. When queries trigger flushes.
3. Differences across JPQL, Criteria, and native SQL.
4. ID generation strategy (SEQUENCE, IDENTITY, UUID...).
5. Persistence context size and number of dirty entities.
6. Actual database/driver/provider.
7. Transaction count, commit latency, and constraint errors.

Do not take a simple test on an in-memory DB and claim results will match PostgreSQL, MySQL, Oracle, or SQL Server.

## 19. Hibernate has more flush modes, while standard JPA has only two

When reading Hibernate documentation, you may encounter modes like:

- `AUTO`
- `COMMIT`
- `ALWAYS`
- `MANUAL`

Those belong to the **Hibernate-specific API**, not all of `jakarta.persistence.FlushModeType`.

In standard JPA:

~~~java
FlushModeType.AUTO
FlushModeType.COMMIT
~~~

are the two portable choices. If code unwraps `EntityManager` to Hibernate `Session` and uses a proprietary flush mode like `MANUAL`, behavior can differ and is no longer portable across JPA providers.

Example purely illustrative for Hibernate-dependent code:

~~~java
// Hibernate-specific, not portable JPA:
// Session session = em.unwrap(Session.class);
// session.setHibernateFlushMode(FlushMode.MANUAL);
~~~

Do not assume JPA `COMMIT` is completely identical to Hibernate `MANUAL` or `ALWAYS` purely from their names. When using extensions, check the exact documentation of your deployed provider version.

### 19.1. Query flush mode in Spring Data/Hibernate

Frameworks or repositories may apply query hints, entity graphs, read-only settings, or custom configurations. When encountering surprising query results, check:

- The active `EntityManager` flush mode.
- Whether the query overrides it via `setFlushMode`.
- Whether a transaction is active and the context has joined.
- Whether the session/provider has non-JPA settings.
- Whether `INSERT`/`UPDATE` SQL statements were sent before the query.
- Whether the query runs JPQL, native SQL, or direct JDBC.

Do not guess behavior solely from repository method names.

## 20. Decision-making scenarios

### Scenario A — Write then query to decide next step

For example, creating an order and querying the customer's NEW order count to enforce a limit.

**Preference:** AUTO, or explicit flush before the query if the `EntityManager` is in COMMIT. Still protect concurrency with constraints/locking or suitable transaction isolation; an accurate count within the current transaction does not necessarily prevent two parallel requests from both exceeding the limit.

### Scenario B — Heavy writes, reading independent data

For example, importing thousands of inventory items and reading a tax configuration table unrelated to inventory.

**Consider:** COMMIT on that specific query, or keep AUTO if the provider already optimizes away flushes for unrelated tables. Measure and verify the query does not depend on pending changes.

### Scenario C — Wanting early FK/UNIQUE detection

**Use:** explicit `flush()` at meaningful checkpoints, regardless of whether the mode is AUTO or COMMIT. Flush can catch many errors early, though it does not guarantee all errors are ruled out and does not commit the transaction.

### Scenario D — Only needing an auto-generated ID

Do not equate "already has an ID" with "flushed" or "committed". SEQUENCE/UUID can allocate IDs early; IDENTITY may have to INSERT early. Base flush decisions on synchronization needs, not merely on an `id != null` check.

### Scenario E — Reporting after transaction completion

If you need to guarantee committed data is reported accurately, perform the work at a **post-commit** boundary or in a subsequent read transaction as needed. AUTO is not an after-commit event.

### Scenario F — A large statistical query not needing pending changes

Consider `Query.setFlushMode(COMMIT)` if the application accepts its semantics, but do not use COMMIT to "force" the query to read old data. If you need a consistent snapshot, that is a matter of isolation/transactions/snapshots, not merely flush mode.

## 21. Common misconceptions and accurate understanding

| Misconception | Accurate understanding |
|---|---|
| "AUTO flushes before every query." | AUTO must guarantee visibility of relevant changes; the provider may flush or use another method and does not necessarily flush when the query is unaffected. |
| "COMMIT always waits until commit to emit SQL." | SQL can run early due to explicit flush, IDENTITY, or other provider mechanisms. |
| "A COMMIT query definitely won't see newly persisted entities." | Visibility of pending changes before flush is **unspecified** in JPA; do not rely on seeing old results. |
| "Flush equals commit." | Flush synchronizes SQL; the transaction can still roll back. |
| "Having an ID means the entity is saved in the DB." | IDs can be allocated before INSERT, and INSERT can be rolled back. |
| "`find()` returned the new entity, so it flushed." | The first-level cache can return a managed entity without issuing SQL. |
| "Switching mode to COMMIT means read-only." | COMMIT does not forbid write operations or dirty checking. |
| "`saveAndFlush()` ensures data committed." | It requests a flush; it does not end the outer transaction. |
| "AUTO makes other transactions see uncommitted changes." | Database isolation still controls visibility between transactions. |
| "If flush succeeds, commit is guaranteed to succeed." | Deferred constraints, locking, network errors, and other issues can still occur. |
| "Managed entities stay synced with bulk UPDATEs." | Bulk DML can leave the persistence context holding stale state. |
| "JPA COMMIT is Hibernate MANUAL." | The two modes belong to different APIs and do not share an identical contract. |
| "To improve performance, just switch every query to COMMIT." | That changes visibility semantics; redesign queries/flushes and measure realistically. |
| "Clearing the context after a query preserves all changes." | `clear()` detaches entities and can discard unflushed pending changes. |

## 22. Practice exercises

### Exercise 1 — Must AUTO emit SQL?

~~~java
em.setFlushMode(FlushModeType.AUTO);
tx.begin();

PurchaseOrder o =
    new PurchaseOrder(new BigDecimal("10000.00"));

em.persist(o);

Long count = em.createQuery(
    "SELECT COUNT(o) FROM PurchaseOrder o",
    Long.class
).getSingleResult();
~~~

**Question:** Does JPA require the provider to emit `INSERT` before `SELECT COUNT`?

**Answer:** It does not require a specific SQL sequence. AUTO requires query processing results to reflect relevant pending changes. Flushing before the query is a common approach, though a provider may use another method.

### Exercise 2 — Is COMMIT guaranteed to return the old count?

~~~java
em.setFlushMode(FlushModeType.COMMIT);
tx.begin();

em.persist(new PurchaseOrder(
    new BigDecimal("10000.00")
));

Long count = em.createQuery(
    "SELECT COUNT(o) FROM PurchaseOrder o",
    Long.class
).getSingleResult();
~~~

**Question:** Can we assert `count` equals the count prior to persist?

**Answer:** No. JPA leaves the effect of unflushed changes on queries under COMMIT unspecified. Do not write logic relying on guaranteed old or new results without an explicit flush.

### Exercise 3 — When a query needs to reflect changes under COMMIT

A service sets `FlushModeType.COMMIT`, updates an Order from NEW to PAID, and then needs to query the total PAID count via JPQL to make a decision.

**Question:** What should you do for a clear synchronization boundary?

**Answer:** Call `entityManager.flush()` before the query or configure that specific query with AUTO, inside a properly joined transaction. Explicit flush ensures SQL is synchronized without replacing commit.

### Exercise 4 — Query-level override

~~~java
em.setFlushMode(FlushModeType.AUTO);

TypedQuery<Long> q = em.createQuery(
    "SELECT COUNT(o) FROM PurchaseOrder o",
    Long.class
);

q.setFlushMode(FlushModeType.COMMIT);
~~~

**Question:** What is the effective mode of `q`? Do other queries on the EntityManager also become COMMIT?

**Answer:** `q` uses COMMIT. The EntityManager remains in AUTO, so other queries without overrides continue using AUTO.

### Exercise 5 — SQL before commit

The mapping uses `GenerationType.IDENTITY`, EntityManager is set to `FlushModeType.COMMIT`, and after `persist()` the log shows an INSERT.

**Question:** Is this necessarily a provider bug?

**Answer:** No. IDENTITY typically needs an early INSERT to receive the generated key; COMMIT does not guarantee deferring all SQL until commit.

### Exercise 6 — Rollback after flush

~~~java
tx.begin();
em.persist(order);
em.flush();
tx.rollback();
~~~

**Question:** Why might the record not exist after rollback even though logs showed INSERT?

**Answer:** Flush executes SQL within an uncommitted transaction. Rollback cancels the transaction's data changes per database semantics.

### Exercise 7 — Query sees new state, another transaction does not

Transaction A updates status and flushes. Transaction B reads under READ COMMITTED before A commits.

**Question:** Does AUTO force B to see the new status?

**Answer:** No. AUTO governs visibility of pending changes during query processing within the appropriate persistence context/transaction; isolation between two transactions still belongs to the database.

### Exercise 8 — Bulk update and stale entity

~~~java
PurchaseOrder order =
    em.find(PurchaseOrder.class, 10L);

em.createQuery(
    "UPDATE PurchaseOrder o " +
    "SET o.status = :paid WHERE o.id = :id"
)
.setParameter("paid", OrderStatus.PAID)
.setParameter("id", 10L)
.executeUpdate();
~~~

**Question:** Must `order.getStatus()` change to PAID on the managed object?

**Answer:** No. Bulk DML does not directly synchronize all managed entities. Design `refresh`, `clear`, or separate persistence contexts depending on the scenario, after handling pending changes appropriately.

### Exercise 9 — AUTO affecting batching

A service persists 10,000 entities and runs a JPQL `COUNT` on the same type every 5 entities.

**Question:** Why might this be slow and how do you handle it?

**Answer:** AUTO may have to synchronize pending changes before related queries, increasing flush passes and reducing batching capability. You can reorganize operations to reduce interleaved queries, set clear flush boundaries, or consider query-level COMMIT if the query does not need to see pending changes. Measure realistically and never sacrifice business correctness.

## 23. Design checklist when choosing flush mode

Before switching from AUTO to COMMIT for a transaction/query, answer:

1. **Which new, modified, or removed entities are pending?**
2. **Could the next query be affected by them?**
3. **Does business logic require the query to see those changes before commit?**
4. **Are the transaction and EntityManager properly managed and joined?**
5. **Are any query-level overrides active?**
6. **Is there native SQL, direct JDBC, or bulk DML causing state divergence?**
7. **Do we need early constraint/optimistic-locking detection via explicit flush?**
8. **Are we relying on IDENTITY/SEQUENCE causing SQL to appear early?**
9. **Is there a risk of N+1, interleaved queries, or batching issues making AUTO costly?**
10. **Are there integration tests on the real DB/provider confirming the required behavior?**

If business correctness depends on query results after managed changes, choose **AUTO or explicit flush** rather than relying on unspecified effects of COMMIT.

If a query is independent of pending changes and profiling shows auto-flush has real cost, **COMMIT can be an intentional optimization**, ideally scoped as narrowly as needed.

## 24. Summary

~~~text
Persistence context has pending changes
                 |
                 v
      Run a JPA query before commit
                 |
           +-----+-----+
           |           |
          AUTO        COMMIT
           |           |
           v           v
  Provider must     Visibility of unflushed
  ensure query      pending changes in query
  reflects          is not guaranteed
  relevant changes  by JPA
           |           |
           +-----+-----+
                 |
                 v
         Explicit em.flush()
         (if called by app)
                 |
                 v
         SQL synchronized in
         open transaction
                 |
        +--------+--------+
        |                 |
      COMMIT            ROLLBACK
      succeeds            |
        |                 |
        v                 v
  Data confirmed    Transactional data
                    changes canceled
~~~

Keep these final principles in mind:

- **`FlushModeType.AUTO` is the JPA default.** It ensures managed changes that could affect a query are reflected in query processing, without requiring a flush before every query.
- **`FlushModeType.COMMIT` does not guarantee pre-commit queries see unflushed pending changes.** Do not interpret it as "always queries stale data".
- **`flush()` always differs from `commit()`.** Flush synchronizes SQL into the transaction; the transaction can still roll back.
- **COMMIT does not forbid early SQL.** `IDENTITY`, explicit flush, or other provider mechanisms can still generate SQL before commit.
- **Mode can be configured on `EntityManager` or individual `Query` instances.** Query-level overrides keep semantic changes localized.
- **Managed entities in the first-level cache differ from JPQL aggregate results and committed data.** Do not over-extrapolate from one read mechanism to another.
- **Flush mode does not replace transaction isolation, optimistic locking, constraints, read-only mode, or entity lifecycle management.**
- **Performance tuning must be based on real workloads and SQL**, not blindly switching AUTO to COMMIT by intuition.

Mastering the roles of `AUTO` and `COMMIT` helps design consistent "write-then-read" flows in JPA, control SQL synchronization timing, and avoid confusing **in-memory state**, **flushed data**, and **truly committed data**.
