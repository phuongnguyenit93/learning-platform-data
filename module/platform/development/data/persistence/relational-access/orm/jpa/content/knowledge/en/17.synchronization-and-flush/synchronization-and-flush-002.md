# Distinguishing persist, flush, and commit in JPA

In **Jakarta Persistence (JPA)**, creating or modifying an entity in Java does not mean the database has durably persisted the change immediately. JPA maintains a **persistence context** to manage entities, track changes, and synchronize them with the database within a transaction scope. Three frequently confused operations are:

- **`EntityManager.persist(entity)`**: requests that a new entity be placed in the **managed** state within the persistence context so it will be saved to the database according to the JPA lifecycle.
- **`EntityManager.flush()`**: requests the provider to **synchronize pending changes** from the persistence context into appropriate SQL operations, **without ending the transaction**.
- **`commit()`**: completes the **transaction**; upon success, the transaction's changes are committed at the database. In a normal transaction, the provider must synchronize remaining pending changes before the transaction completes.

A helpful rule of thumb: **persist changes entity management state; flush synchronizes SQL; commit confirms the transaction**. These are three related concepts, not interchangeable ones.

This lesson explains them from the perspective of **Data Persistence, Relational Access, ORM JPA**, chapter **Synchronization and Flush**: SQL generation timing, when primary keys become available, how constraint violations are detected, rollback effects, JPQL triggering automatic flushes, and how to organize transactions safely in Java SE, Jakarta EE, or Spring.

## 1. Three operations at three different layers of responsibility

Imagine a sales application creating a new purchase order:

~~~text
Java application
     |
     | new PurchaseOrder(...)
     v
Transient Java object
     |
     | em.persist(order)
     v
Persistence context
     |   - tracks a managed entity
     |   - manages changes to be saved
     |   - may request ID allocation
     |
     | em.flush() or provider auto-flush
     v
SQL executes inside the database transaction
     |   INSERT / UPDATE / DELETE
     |   constraints may be checked
     |   data may be visible within this transaction
     |   NOT necessarily committed yet
     |
     | transaction.commit()
     v
Database commit
     |   transaction succeeds
     v
Committed data
~~~

**Note:** This diagram shows logical responsibilities, not an immutable SQL emission schedule. Under some ID generation strategies, the provider may issue `INSERT` during or right after `persist()`; for other operations, the provider may defer until flush/commit.

| Operation | Target affected | Primary meaning | Must it end the transaction? |
| --- | --- | --- | --- |
| `new PurchaseOrder(...)` | Java object | Creates a new object, not yet managed by JPA | No |
| `em.persist(order)` | Persistence context | Makes a new entity managed; marks it to be saved | No |
| `em.flush()` | Persistence context → database | Synchronizes necessary changes into SQL | No |
| `em.getTransaction().commit()` | Resource-local transaction | Commits the transaction after required changes are synchronized | **Yes** |
| `em.getTransaction().rollback()` | Resource-local transaction | Cancels changes belonging to the uncommitted transaction | **Yes**, via rollback |

In Spring or Jakarta EE environments with a transaction manager, committing is typically handled by the **framework/container**, rather than calling `em.getTransaction().commit()` directly.

## 2. Example model: PurchaseOrder entity

For illustration, we use a simple entity with a `Long` key and a unique order code.

~~~java
package com.example.shop.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.util.Objects;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE, generator = "order_seq")
    @jakarta.persistence.SequenceGenerator(
        name = "order_seq",
        sequenceName = "purchase_order_seq",
        allocationSize = 1
    )
    private Long id;

    @Column(name = "order_code", nullable = false, unique = true, length = 40)
    private String orderCode;

    @Column(name = "status", nullable = false, length = 30)
    private String status = "DRAFT";

    protected PurchaseOrder() {
        // Constructor for JPA.
    }

    public PurchaseOrder(String orderCode) {
        this.orderCode = Objects.requireNonNull(orderCode);
    }

    public Long getId() {
        return id;
    }

    public String getOrderCode() {
        return orderCode;
    }

    public String getStatus() {
        return status;
    }

    public void confirm() {
        if (!"DRAFT".equals(status)) {
            throw new IllegalStateException(
                "Only draft orders can be confirmed");
        }
        status = "CONFIRMED";
    }
}
~~~

Corresponding PostgreSQL schema:

~~~sql
CREATE SEQUENCE purchase_order_seq
    START WITH 1 INCREMENT BY 1;

CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    order_code VARCHAR(40) NOT NULL UNIQUE,
    status VARCHAR(30) NOT NULL
);
~~~

The example uses `GenerationType.SEQUENCE` to clearly separate **ID allocation** from **record INSERT**. `em.persist(order)` may cause the provider to fetch a sequence value to assign the ID, without necessarily having issued the `INSERT` for the order yet.

If running on a database that does not support sequences, you must choose a compatible ID strategy. The lessons regarding `persist`, `flush`, and `commit` still apply, even though exact SQL timing may differ.

## 3. persist(): moving a new entity into managed state

### 3.1. From transient to managed

When newly instantiated:

~~~java
PurchaseOrder order = new PurchaseOrder("ORD-2026-001");
~~~

`order` is a plain Java object in the **new/transient** state, not yet a managed entity of the `EntityManager`.

After calling:

~~~java
em.persist(order);
~~~

JPA makes the new entity **managed** in the current persistence context (subject to the corresponding rules and transaction conditions). The provider ensures the necessary INSERT operation is executed during synchronization.

An important point: **`persist()` is an operation on a new entity**, not a way to "save any arbitrary object" or "force SQL INSERT to run immediately".

### 3.2. Example checking managed state

~~~java
em.getTransaction().begin();

PurchaseOrder order = new PurchaseOrder("ORD-2026-001");

boolean before = em.contains(order); // false
em.persist(order);
boolean after = em.contains(order);  // true

em.getTransaction().commit();
~~~

`EntityManager.contains(entity)` answers whether that entity is currently managed by this context. It **does not tell you whether the record has committed**, nor is it a tool to check whether SQL has executed.

Within an active transaction, a newly persisted entity becomes managed and subsequent changes to that entity continue to be tracked by the provider.

### 3.3. persist is not equivalent to immediate INSERT

An incorrect conclusion:

~~~java
em.persist(order);

// Cannot conclude across all providers:
// "The INSERT completed and others can already read the order."
~~~

There may not be an `INSERT` yet. Even if an `INSERT` occurred, the transaction has not committed yet, so an external transaction usually cannot see the row under standard isolation levels.

With `GenerationType.IDENTITY`, the provider may need an early INSERT to retrieve the ID. With `SEQUENCE`, it can retrieve the ID before INSERT. Do not generalize either "persist never touches the database" or "persist always writes to the database immediately".

### 3.4. persist does not apply to detached entities as new entities

If an entity has already been persisted and later detached, calling `persist(detachedEntity)` is not the standard operation to update it; the provider may throw an exception related to an already-existing entity, sometimes only at flush.

When updating an entity that already has persisted data, load the managed entity and modify it:

~~~java
PurchaseOrder managed =
    em.find(PurchaseOrder.class, existingId);

managed.confirm();
~~~

Or consider `merge` when working with detached state, remembering that `merge` returns a **managed instance** and does not necessarily turn the detached instance itself into a managed one.

~~~java
PurchaseOrder managedCopy = em.merge(detachedOrder);
// Use managedCopy for subsequent operations.
~~~

`persist` and `merge` serve different purposes; neither **replaces transaction commit**.

## 4. flush(): synchronizing the persistence context with the database

### 4.1. What does flush do?

`em.flush()` asks the provider to process changes needing synchronization from the context to the database. These can include:

- `INSERT` for newly persisted entities.
- `UPDATE` for managed entities with modified attributes.
- `DELETE` for entities marked for removal.
- Operations involving collections, foreign keys, join tables, and element ordering.

Example:

~~~java
em.getTransaction().begin();

PurchaseOrder order =
    new PurchaseOrder("ORD-2026-002");

em.persist(order);
em.flush(); // Synchronizes pending changes into SQL.

em.getTransaction().commit();
~~~

After `flush()` succeeds, the statements needed at that moment have been sent and executed within the current transaction. **This does not mean the transaction has committed**.

### 4.2. Flush does not clear the persistence context

After `flush()`, entities can remain managed:

~~~java
em.getTransaction().begin();

PurchaseOrder order = new PurchaseOrder("ORD-2026-003");
em.persist(order);

em.flush();
boolean stillManaged = em.contains(order); // true

order.confirm();
em.flush(); // Synchronizes the next change if needed.

em.getTransaction().commit();
~~~

Flush is neither `clear()` nor `detach()`. The entity still belongs to the persistence context; the provider continues dirty checking changes that happen after flush.

### 4.3. Illustrative SQL

With `SEQUENCE` in our example:

~~~text
begin transaction

persist(order)
  -> may SELECT nextval(...) to get ID

flush()
  -> INSERT INTO purchase_orders
       (id, order_code, status)
       VALUES (?, 'ORD-2026-003', 'DRAFT')

order.confirm()

flush()
  -> UPDATE purchase_orders
       SET status = 'CONFIRMED'
       WHERE id = ?

commit()
  -> COMMIT
~~~

This is an **illustrative sequence**, not mandatory SQL across all providers. An ORM may choose different SQL timing and structure depending on actual state, batching, mapping, and configuration.

### 4.4. Flush does not guarantee all business checks are complete

A successful `flush` generally indicates that the executed SQL was not rejected by constraints checked at that moment. However, not all checks happen immediately:

- Some FK or unique constraints in the database may be **deferred** until commit if the schema supports it.
- Application-level business rules may not have been executed yet.
- Another transaction may cause a conflict or alter data conditions.
- An I/O, locking, serialization, or transaction error may only appear later.

Therefore, **a successful flush is not proof that commit will definitely succeed**.

## 5. commit(): completing the transaction

### 5.1. Commit finalizes a transaction's changes

In a resource-local environment:

~~~java
em.getTransaction().begin();

PurchaseOrder order = new PurchaseOrder("ORD-2026-004");
em.persist(order);

// Manual em.flush() is not required here.
em.getTransaction().commit();
~~~

For a normally committed transaction, the provider must ensure pending changes are synchronized with the database when the transaction completes. Therefore, the program **does not necessarily have to call `flush()` before `commit()`**.

Commit carries broader significance than flush:

1. Applies to **all changes belonging to the transaction**, not just one entity.
2. Successfully ends the transaction when accepted by the database.
3. Establishes durability of committed data per the database's transactional guarantees.
4. Allows other transactions to see committed data according to the appropriate isolation/visibility rules.

`EntityManager` can continue to be used after commit if still open, but the previous transaction has ended. Further changes require an appropriate transaction to be written to the DB.

### 5.2. Commit is not a method on EntityManager

This is how it is used in a **resource-local transaction**:

~~~java
em.getTransaction().commit();
~~~

There is no `em.commit()` call in the standard `EntityManager` API.

With **JTA**, transactions are usually coordinated by the container or `UserTransaction`/transaction manager. In Spring, `@Transactional` usually delegates begin/commit/rollback to the framework. Do not mix `EntityManager.getTransaction()` with a JTA/container-managed `EntityManager`.

### 5.3. Database state before and after commit

Suppose two database connections use a common isolation level like `READ COMMITTED`:

~~~text
Transaction A                       Transaction B
-----------------------------       -------------------------------
BEGIN
persist new Order
flush -> INSERT order
                                    SELECT Order by ID
                                    -> typically does not see uncommitted row

COMMIT
                                    SELECT Order by ID (again)
                                    -> may see the committed row
~~~

The SQL INSERT has run in Transaction A, but **visibility of uncommitted changes** in Transaction B depends on database and system isolation; most production environments disallow dirty reads at common isolation levels.

If Transaction B is using a snapshot held across multiple SELECTs, it still may not see the new data even after A commits. Do not state "commit makes every open transaction immediately see changes"; it depends on isolation and snapshots.

## 6. Comparison table: persist, flush, and commit

| Criterion | `persist` | `flush` | `commit` |
| --- | --- | --- | --- |
| Scope | New entity and cascade persist | Pending changes in the persistence context | Entire transaction |
| Purpose | Move a new entity into managed state | Synchronize changes with the DB | Complete the transaction |
| Can it issue SQL? | **Possibly**, depending on provider/ID strategy | **Yes**, when there are changes to synchronize | **Possibly**, if unflushed changes remain |
| Requires an INSERT? | Not necessarily at call time | No if the context has no changes needing INSERT | No if the transaction creates no records |
| Ends the transaction? | No | No | Yes |
| Makes data visible to other transactions? | Does not guarantee on its own | Does not guarantee on its own | According to isolation rules after successful commit |
| Can be rolled back afterward? | Yes, if the transaction has not committed | Yes, if the transaction has not committed | Cannot roll back a committed transaction |
| Entity remains managed? | Yes within an appropriate context | Yes | Depends on `EntityManager` lifetime; context may persist or end per configuration |
| Used for existing entities? | Do not use to update a detached entity like "save" | Synchronizes modified managed entities as well | Commits all transaction operations |
| API location | `EntityManager.persist` | `EntityManager.flush` | `EntityTransaction.commit` or transaction manager |

The deciding question is **"Do I want JPA to start managing an object, do I want the DB to process pending changes, or do I want to finish the transaction?"** Each intent corresponds to a different operation.

## 7. Complete example: creating an order with EntityManager

Here is a Java SE example with an `EntityManagerFactory` corresponding to a persistence unit `shopPU` declared in `persistence.xml`. It assumes the database, JDBC driver, and JPA provider are properly configured.

~~~java
package com.example.shop;

import com.example.shop.domain.PurchaseOrder;
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.Persistence;

public final class CreateOrderExample {

    public static void main(String[] args) {
        EntityManagerFactory emf =
            Persistence.createEntityManagerFactory("shopPU");

        try {
            createOrder(emf, "ORD-2026-005");
        } finally {
            emf.close();
        }
    }

    private static void createOrder(
            EntityManagerFactory emf,
            String code) {

        EntityManager em = emf.createEntityManager();

        try {
            em.getTransaction().begin();

            PurchaseOrder order = new PurchaseOrder(code);

            em.persist(order);
            System.out.println(
                "Managed after persist: " + em.contains(order));

            em.flush();
            System.out.println(
                "ID after flush: " + order.getId());

            order.confirm();

            em.getTransaction().commit();
            System.out.println(
                "Committed order: " + order.getId());

        } catch (RuntimeException ex) {
            if (em.getTransaction().isActive()) {
                em.getTransaction().rollback();
            }
            throw ex;
        } finally {
            em.close();
        }
    }
}
~~~

In the flow above:

1. Start the transaction before making database changes.
2. Create the new entity via its constructor.
3. Call `persist` to register the new entity.
4. Call `flush` explicitly to request SQL processing for current changes.
5. Modify `status` on the managed entity; dirty checking tracks the change.
6. Call `commit`; the provider synchronizes remaining pending changes and completes the transaction.
7. If an error occurs, roll back the active transaction and close `EntityManager`.

**In real applications, you do not need to intentionally call flush after every persist.** The example includes flush to clarify boundaries. Unless you need early constraint checking or staged SQL execution, letting the provider flush when needed is usually preferable.

## 8. Rollback after flush: SQL ran, but was not committed

This is the clearest case for distinguishing flush from commit.

~~~java
em.getTransaction().begin();

PurchaseOrder order =
    new PurchaseOrder("ORD-ROLLBACK-001");

em.persist(order);
em.flush(); // INSERT may have already executed successfully.

em.getTransaction().rollback(); // Cancels the transaction.
~~~

After rollback, the record inserted in the transaction does not become a committed record. When starting a new transaction looking up that key, do not expect to find the rolled-back order.

~~~text
BEGIN
  persist(order)
  flush()
    -> INSERT INTO purchase_orders (...)
  -- database now holds uncommitted change in transaction A
ROLLBACK
  -> INSERT change is undone
~~~

Key takeaways:

- **Rollback can undo flushed changes**, as long as they still belong to an uncommitted transaction.
- Rollback **does not reverse side effects outside the transaction**, such as sent emails, external HTTP service calls, or logs written to an independent system.
- On some databases, allocated sequence/identity values may **not be reclaimed** on rollback. Thus, gaps in IDs are normal.
- The Java object may still hold the ID assigned prior to rollback, but that does not prove the record exists in the database.

### 8.1. Why shouldn't you arbitrarily reuse objects after rollback?

After rollback, previously managed entities may carry Java state that does not match the database. Depending on the persistence context type and rollback conditions, instances may become detached or unsafe to continue using as before.

A clean approach is to end the operation, close or reset the persistence context according to the application model, and **reload data in a new transaction** if needed. Never call `commit` again on a transaction that was already rolled back.

## 9. Having an ID is not a commit milestone

Many developers rely on `getId()` to infer that data has been saved:

~~~java
em.persist(order);
System.out.println(order.getId());
~~~

This inference is unreliable. When an ID gets populated depends on the key strategy.

### 9.1. GenerationType.SEQUENCE

~~~java
@Id
@GeneratedValue(strategy = GenerationType.SEQUENCE, generator = "order_seq")
private Long id;
~~~

The provider can fetch a sequence value before inserting the record:

~~~text
persist(order)
    -> SELECT nextval('purchase_order_seq')
    -> order.id = 1201
    -> INSERT may still wait until flush
~~~

Having an ID value **does not mean INSERT has run**, let alone that the transaction has committed.

### 9.2. GenerationType.IDENTITY

~~~java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
~~~

With IDENTITY, the database is typically where the ID is assigned upon INSERT. The provider may need to insert early to receive the generated key. Therefore, right after `persist()`, the SQL INSERT **may** have executed, but it still belongs to an uncommitted transaction.

### 9.3. UUID or application-assigned keys

With an application-assigned key:

~~~java
@Id
private java.util.UUID id;

public PurchaseOrder(java.util.UUID id) {
    this.id = id;
}
~~~

The entity has an ID as soon as it is created via the constructor, even **before `persist()`**. Similarly, Jakarta Persistence 3.1 introduced `GenerationType.UUID` to ask the provider to generate a UUID, though when the value is assigned depends on provider behavior.

Summary table:

| Case | When the ID may appear | Proves commit? |
| --- | --- | --- |
| SEQUENCE | Possibly before INSERT | No |
| IDENTITY | Typically tied to INSERT to retrieve key | No |
| Application-generated UUID | Immediately upon object construction | No |
| Provider-generated UUID | Per provider strategy | No |
| Assigned ID | Before persist if assigned by the application | No |

To confirm a change is committed, you must check the **transaction commit** outcome, not just ID state or an error-free `flush`.

## 10. Dirty checking: UPDATE without calling persist again

When an entity is managed, JPA tracks changes to mapped attributes and synchronizes appropriately.

~~~java
em.getTransaction().begin();

PurchaseOrder order =
    em.find(PurchaseOrder.class, orderId);

order.confirm();

em.getTransaction().commit();
~~~

In the example above, **`em.persist(order)` is not needed**. The entity is already managed from `find`; changing `status` is enough for the provider to issue an UPDATE on flush/commit via dirty checking.

If you want to check SQL or constraints before commit time:

~~~java
order.confirm();
em.flush();
~~~

This causes the provider to synchronize the pending UPDATE. However, the transaction is still incomplete, and modifying the entity further after flush can lead to another synchronization pass.

### 10.1. Multiple updates before flush

~~~java
em.getTransaction().begin();

PurchaseOrder order =
    em.find(PurchaseOrder.class, orderId);

order.confirm();

// Assume other managed changes occur before flush.
em.flush();

em.getTransaction().commit();
~~~

The provider typically computes state differences on managed entities and decides the required SQL. Do not assume "every setter call issues one UPDATE", nor assume "flush always updates only the exact modified columns". SQL and dirty-checking optimizations depend on the provider, mapping, and configuration.

## 11. Flush can happen automatically

JPA provides `FlushModeType` to control when the provider must synchronize pending changes relative to query execution.

### 11.1. FlushModeType.AUTO

`AUTO` is the common default mode in JPA. When a query inside a transaction needs to see pending updates from the persistence context, the provider is responsible for ensuring the effects of those updates are reflected per query semantics.

Example:

~~~java
em.getTransaction().begin();

PurchaseOrder order =
    new PurchaseOrder("ORD-2026-006");
em.persist(order);

Long count = em.createQuery(
    """
    SELECT COUNT(o)
    FROM PurchaseOrder o
    WHERE o.orderCode = :code
    """,
    Long.class
)
.setParameter("code", "ORD-2026-006")
.getSingleResult();

em.getTransaction().commit();
~~~

In `AUTO`, the provider may **flush before the query** so the result matches pending changes. However, not every query requires a new SQL flush; the provider may decide not to flush if it can still guarantee correct effects. Thus, there is no rule that "every `SELECT` flushes".

### 11.2. FlushModeType.COMMIT

You can set:

~~~java
em.setFlushMode(jakarta.persistence.FlushModeType.COMMIT);
~~~

With `COMMIT`, the provider is not required to synchronize pending changes before every query. Per the specification, the effect of pending changes on query results before commit may be **unspecified** relative to what you expect.

Do not rely on a temporary COUNT result before flushing to conclude the database lacks a record. If business logic requires a query to see changes, understand the flush mode and perform a deliberate flush in the appropriate transaction.

### 11.3. Setting flush mode on a query

Individual queries can be configured separately:

~~~java
var query = em.createQuery(
    "SELECT COUNT(o) FROM PurchaseOrder o",
    Long.class
);

query.setFlushMode(
    jakarta.persistence.FlushModeType.AUTO
);
~~~

This option controls how the query interacts with pending changes. It **does not commit** the transaction and does not replace data consistency management.

| Mode | Orientation | What not to conclude |
| --- | --- | --- |
| `AUTO` | Ensures query results reflect pending changes per JPA contract | "Every SELECT always sends all pending SQL right before it" |
| `COMMIT` | Synchronizes before transaction completion, less need to flush before queries | "Queries always ignore or always see all pending changes" |
| Calling `em.flush()` | Forces synchronization of pending changes in the current transaction | "It is a commit" |

### 11.4. Flush mode does not replace transaction isolation

Even if the provider flushes before a SELECT, other transactions do not automatically see uncommitted data as a result. `FlushModeType` is a JPA-side mechanism managing **synchronization timing**, while **transaction isolation** is a database mechanism controlling visibility and concurrency.

## 12. Constraint checking: at flush or commit?

Suppose `order_code` has a unique constraint:

~~~sql
ALTER TABLE purchase_orders
ADD CONSTRAINT uk_purchase_orders_code
UNIQUE (order_code);
~~~

Two orders with the same code will violate it:

~~~java
em.getTransaction().begin();

em.persist(new PurchaseOrder("DUPLICATE-001"));
em.persist(new PurchaseOrder("DUPLICATE-001"));

// Requests the provider to synchronize the INSERTs.
em.flush();
~~~

With a unique constraint checked immediately on INSERT, the error can occur at `flush()`. However, there are also cases where:

- The provider issues INSERT earlier, e.g., due to IDENTITY.
- The provider does not flush until commit.
- The database supports deferred constraints and only detects it at commit.
- The error is wrapped in a provider, JPA, or transaction manager exception.

The takeaway is that **where the exception surfaces is not necessarily where the invalid Java state was created**.

### 12.1. Early flush to intentionally detect errors

A service may need to check DB errors before subsequent steps run:

~~~java
em.getTransaction().begin();

try {
    em.persist(new PurchaseOrder(code));
    em.flush(); // Can detect immediately checked constraint errors.

    // Continue steps that require the transaction to still be valid.

    em.getTransaction().commit();
} catch (RuntimeException ex) {
    if (em.getTransaction().isActive()) {
        em.getTransaction().rollback();
    }
    throw ex;
}
~~~

Proactive flushing is useful when you need early detection of FK/UNIQUE/NOT NULL errors, though it **does not guarantee all errors are caught before commit**.

More importantly, **after a flush encounters an SQL error, the transaction may already be marked rollback-only or unusable**. Do not catch a unique violation and arbitrarily keep using the same transaction to write other data. Roll back and start a new transaction when appropriate.

### 12.2. Database constraints remain the final line of defense

Pre-checking with JPQL:

~~~java
Long existing = em.createQuery(
    """
    SELECT COUNT(o)
    FROM PurchaseOrder o
    WHERE o.orderCode = :code
    """,
    Long.class
).setParameter("code", code)
 .getSingleResult();
~~~

cannot replace a UNIQUE constraint: two transactions can both observe COUNT = 0 and simultaneously INSERT the same code. DB constraints remain essential to protect data under concurrency.

## 13. Why can flush occur multiple times in a single transaction?

A transaction can go through multiple stages:

~~~text
BEGIN
  persist(order)
  flush()           -- inserts order, gets ID to link
  persist(lineA)
  persist(lineB)
  flush()           -- inserts lineA, lineB per relationship
  order.confirm()
  flush()           -- updates order status
COMMIT
~~~

Each flush synchronizes **pending state at the time of the call**, without "locking" the persistence context into read-only mode. Afterward, the application can continue mutating managed entities.

In return, frequent flushes can:

- Increase the number of SQL synchronizations and round-trips.
- Reduce the provider's opportunities for batching/coalescing UPDATEs.
- Trigger constraints earlier.
- Cause the transaction to hold database locks longer.
- Make code more dependent on SQL ordering.

Therefore, **you do not need to flush after every setter or every persist**. By default, it is usually preferable to group related changes within **one transaction** and let JPA flush at the right moment. Flush proactively only when required for correctness, constraints, or query coordination.

## 14. Parent–child relationships and SQL ordering

A common case requiring flush evaluation is creating a parent entity with multiple child entities. For example:

~~~text
purchase_orders
   id (PK)
      |
      +--- order_lines.order_id (FK, NOT NULL)
~~~

Bidirectional model:

~~~java
@Entity
@Table(name = "order_lines")
public class OrderLine {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    // Other fields and constructors...
}
~~~

On the parent:

~~~java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.PERSIST
)
private List<OrderLine> lines = new ArrayList<>();
~~~

When calling:

~~~java
order.addLine(line);
em.persist(order);
~~~

make sure that:

1. `order.addLine(line)` sets both sides, especially **`line.order` on the owning side**.
2. `cascade = PERSIST` cascades persist from parent to child if you want to save the graph via `em.persist(order)`.
3. Child SQL INSERT uses an FK referencing a parent that already exists in the transaction.
4. Flush/commit synchronizes changes in an order determined by the provider to match the schema.

**You do not necessarily need to call `em.flush()` between persisting parent and child.** A proper mapping with a relationship-aware provider typically handles the needed dependencies automatically. If the child has a `NOT NULL` FK while the owning side is null, flush cannot guess which parent the child belongs to.

### 14.1. Example of an error at flush

~~~java
OrderLine line = new OrderLine();
// line.order has not been assigned.

em.persist(line);
em.flush(); // May violate NOT NULL / required association.
~~~

An error appearing at flush does not mean flush created the error; the data was already invalid when the application constructed the object graph.

### 14.2. Deleting parent and children

When deleting a parent, child FKs can block the operation if referencing records remain. JPA cascade REMOVE, orphan removal, or DB `ON DELETE CASCADE` affect the SQL statements required.

~~~java
em.remove(order);
em.flush();
~~~

does not guarantee a valid delete if the mapping does not handle child lifecycles properly. Flush only synchronizes declared deletion requests; it does not invent cascades beyond the mapping.

## 15. remove(), flush(), and commit() follow the same principles

`persist` is for new entities. For a managed entity, JPA provides `remove` to request deletion:

~~~java
em.getTransaction().begin();

PurchaseOrder order =
    em.find(PurchaseOrder.class, orderId);

if (order != null) {
    em.remove(order);
}

em.flush(); // Synchronize DELETE if needed.
em.getTransaction().commit();
~~~

Distinguish between:

- `em.remove(order)`: transitions the entity to the removed state per persistence lifecycle.
- `em.flush()`: executes the pending DELETE, if data/schema allow.
- `commit()`: confirms the delete transaction succeeded.

If rolled back after a flushed DELETE, the deleted record in the transaction is restored to its undeleted state per database rollback semantics, provided the operation belonged to an uncommitted transaction.

Do not assume every `remove` call fires DELETE immediately or that every DELETE succeeds without considering FKs, triggers, and transactions.

## 16. Spring @Transactional: where does commit occur?

In a Spring application using JPA, service methods often declare:

~~~java
package com.example.shop.service;

import com.example.shop.domain.PurchaseOrder;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public Long createOrder(String code) {
        PurchaseOrder order = new PurchaseOrder(code);

        em.persist(order);

        // Do not call commit directly.
        // The transaction manager will flush/commit if the method completes
        // and the transaction is allowed to commit.
        return order.getId();
    }
}
~~~

In the example, the SEQUENCE ID may already be allocated before the method returns. However, the Spring-managed transaction may only commit **after the method body returns, inside the proxy interceptor wrapping the call**. Therefore, a log statement at the end of the method body is not necessarily proof that commit has completed.

### 16.1. flush in Spring

When early SQL synchronization is needed:

~~~java
@Transactional
public Long createOrderAndValidateDb(String code) {
    PurchaseOrder order = new PurchaseOrder(code);
    em.persist(order);

    em.flush(); // Requests SQL synchronization inside the transaction.

    return order.getId();
}
~~~

`em.flush()` does not replace `@Transactional` and does not commit. When using Spring Data JPA, `repository.saveAndFlush(entity)` also means save and request flush per the repository implementation; **it is not a commit**.

Do not equate `repository.save(...)` strictly with `EntityManager.persist(...)`: Spring Data JPA may choose `persist` or `merge` depending on how it detects new entities. Moreover, **`save` does not guarantee the transaction has committed** at the call site if it is participating in a larger transaction.

### 16.2. When does @Transactional auto-rollback?

Under Spring's common default configuration, a transaction is marked for rollback on unchecked exceptions and certain corresponding errors; checked exceptions follow different default rules and may require `rollbackFor` or explicit configuration. Do not say "every exception rolls back" without considering framework/configuration.

Example:

~~~java
@Transactional
public void createAndFail(String code) {
    em.persist(new PurchaseOrder(code));

    throw new IllegalStateException("Reject business operation");
    // Transaction will roll back under default RuntimeException rules.
}
~~~

Even if the provider flushed prior to the exception, transaction rollback undoes the uncommitted changes.

### 16.3. Self-invocation and transaction boundaries

In Spring's common proxy-based transaction mode, calling a `@Transactional` method from **another method on the same instance via `this.method()`** may bypass the interceptor and thus fail to open a transaction as it would through the proxy.

Therefore, when implementing Spring examples, ensure transactional methods are invoked through the application's actual transaction management mechanism. This is a **transaction boundary** concern, not a bug in `persist` or `flush`.

## 17. Jakarta EE/JTA: do not call EntityTransaction.commit()

With container-managed JTA, a service might look like:

~~~java
import jakarta.ejb.Stateless;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;

@Stateless
public class OrderApplicationService {

    @PersistenceContext(unitName = "shopPU")
    private EntityManager em;

    public Long createOrder(String code) {
        PurchaseOrder order = new PurchaseOrder(code);
        em.persist(order);

        // The container manages the transaction per transaction attribute.
        return order.getId();
    }
}
~~~

With the appropriate default EJB transaction configuration, the container is responsible for starting and ending the transaction wrapping the method. Do not call:

~~~java
em.getTransaction().commit();
~~~

on a container-managed JTA `EntityManager`. If flush is needed for constraint checking or operation ordering, `em.flush()` can be called **once the entity manager has joined a valid transaction**.

In Jakarta EE, CDI `@Transactional` or other transaction models may also apply; follow the application's transaction manager configuration.

## 18. How is persist or flush outside a transaction different?

In a resource-local environment, you should explicitly start a transaction for write operations:

~~~java
em.getTransaction().begin();

em.persist(order);
em.flush();

em.getTransaction().commit();
~~~

Calling `flush()` on a transaction-scoped context with no active transaction can throw `TransactionRequiredException`, because this operation requires synchronizing write changes to the database within an appropriate transaction scope.

In JTA/container-managed environments, specific rules regarding propagation of `persist` outside a transaction and flush timing may differ from resource-local. Do not take an example calling `persist` without opening a transaction in one provider and treat it as portable behavior for data-writing applications.

**Safe rule:** place all create/update/delete operations, flushes, and business logic depending on them inside an explicit transaction boundary. Lack of a transaction cannot be fixed by "calling flush one more time".

## 19. clear, detach, and refresh are not flush/commit

Other `EntityManager` operations are sometimes confused:

| Operation | Meaning | Does it commit? |
| --- | --- | --- |
| `flush()` | Synchronizes pending changes to the database | No |
| `clear()` | Detaches all managed entities from the persistence context | No |
| `detach(entity)` | Detaches one specific entity | No |
| `refresh(entity)` | Reloads entity state from the database per JPA contract | No |
| `persist(entity)` | Places a new entity into managed state | No |
| `remove(entity)` | Marks a managed entity for removal | No |

In particular, `clear()` **is not responsible for auto-flushing**. If the application has unsynchronized managed changes and calls `em.clear()`, those changes may never be sent to the database.

Example:

~~~java
em.getTransaction().begin();

PurchaseOrder order = em.find(PurchaseOrder.class, orderId);
order.confirm();

em.clear(); // Detaches, does not flush.
em.getTransaction().commit();
~~~

In the example above, do not assume the status change is committed. If you need to ensure pending changes are synchronized before clearing:

~~~java
order.confirm();
em.flush();
em.clear();
~~~

However, the transaction still has not committed; even after flush and clear, SQL changes can be rolled back as usual.

## 20. Common misconceptions

| Claim | Truth |
| --- | --- |
| "persist = immediate INSERT." | Persist makes a new entity managed; INSERT may happen immediately or later depending on provider/ID strategy. |
| "Once persist completes, data is durably saved." | Not yet; you must check whether the transaction committed successfully. |
| "flush is commit." | Flush synchronizes SQL without ending the transaction. |
| "Once flushed, it cannot be rolled back." | Rollback still undoes uncommitted SQL changes in the transaction. |
| "Without calling flush manually, commit won't save." | In a normal transaction, the provider synchronizes pending changes on commit. |
| "Having an ID means the row exists and is committed." | IDs can be allocated before INSERT or before commit. |
| "No persist ever runs SQL until flush." | IDENTITY and certain provider behaviors may issue INSERT early. |
| "Every setter generates one UPDATE." | Dirty checking and batching determine the actual SQL. |
| "A successful flush guarantees commit will succeed." | Deferred constraints, deadlocks, serialization, or commit errors can still occur. |
| "AUTO means always flush before every SELECT." | The provider flushes as needed to guarantee query results, not necessarily before every query. |
| "COMMIT flush mode means queries always ignore pending changes." | Visibility of pending changes before commit can depend on provider/semantics. |
| "saveAndFlush in Spring Data is a commit." | No; it requests a flush, while commit belongs to the transaction manager. |
| "You can continue a transaction after an SQL flush exception." | Usually you must roll back/close the broken scope, not continue writing blindly. |
| "clear() is like flush()." | Clear detaches entities; without flushing first, unsynchronized changes can be lost. |
| "Commit always happens at the last line of a @Transactional service." | In Spring, the transaction interceptor may commit after the method body returns. |

## 21. Practice scenarios with solutions

### Exercise 1. Persist without seeing an SQL INSERT yet

The application uses `GenerationType.SEQUENCE`:

~~~java
em.getTransaction().begin();
PurchaseOrder order = new PurchaseOrder("A001");
em.persist(order);
// SQL log does not show INSERT yet.
~~~

**Question:** Did `persist` fail to work?

**Answer:** No. The provider may defer INSERT until flush/commit and only fetch the sequence value early. Distinguish managed state from synchronized SQL.

### Exercise 2. Flush then roll back

~~~java
em.getTransaction().begin();
em.persist(new PurchaseOrder("A002"));
em.flush();
em.getTransaction().rollback();
~~~

**Question:** Is Order A002 committed?

**Answer:** No. Flush does not commit; rollback cancels changes belonging to an uncommitted transaction. A sequence value may still have been consumed.

### Exercise 3. Commit without calling flush

~~~java
em.getTransaction().begin();
em.persist(new PurchaseOrder("A003"));
em.getTransaction().commit();
~~~

**Question:** Is adding `em.flush()` mandatory for it to save successfully?

**Answer:** No. In a normal JPA transaction, the provider synchronizes remaining pending changes when the transaction commits.

### Exercise 4. Calling persist again after find

~~~java
PurchaseOrder order = em.find(PurchaseOrder.class, id);
order.confirm();
em.persist(order);
~~~

**Question:** Is the second `persist` needed to update `status`?

**Answer:** No. An entity retrieved by `find` is already managed in the context; JPA dirty checking synchronizes changes at flush/commit. `persist` is not a general-purpose "save any object" API.

### Exercise 5. Unique constraint error occurs at flush

Two orders with duplicate `orderCode` are persisted, but the exception only occurs at `em.flush()`.

**Answer:** This can happen because INSERT was deferred. Flush executes the SQL and the database checks UNIQUE. After the error, roll back the transaction; do not continue using the failed transaction to write data as if nothing happened.

### Exercise 6. Flush succeeds but commit fails

The database has a deferrable FK/UNIQUE constraint or a serialization error occurs at commit.

**Question:** Does an error-free `em.flush()` guarantee commit succeeds?

**Answer:** No. Flush synchronizes current changes, but some constraints are checked later; commit can still fail. Handle transaction errors and roll back when possible.

### Exercise 7. Having an ID while the transaction has not committed

~~~java
em.persist(order);
Long id = order.getId();
~~~

**Answer:** An ID value does not prove commit. With SEQUENCE, the ID may arrive before INSERT; with IDENTITY, INSERT may have run but is not yet committed.

### Exercise 8. Query right after persist

~~~java
em.persist(new PurchaseOrder("A008"));

Long count = em.createQuery(
    "SELECT COUNT(o) FROM PurchaseOrder o WHERE o.orderCode = :code",
    Long.class
).setParameter("code", "A008")
 .getSingleResult();
~~~

**Question:** Why can the query see the entity even without an explicit flush?

**Answer:** With `FlushModeType.AUTO`, the provider must ensure query results reflect pending changes per JPA requirements, potentially via automatic flush. Do not infer that the query committed the data.

### Exercise 9. Another transaction does not see flushed data

A persists/flushes a new order; B uses a separate connection to SELECT but does not see the record.

**Answer:** There is no contradiction; A has not committed. Under common isolation levels that disallow reading uncommitted data, B cannot see that change. After commit, whether B sees new data still depends on B's isolation and snapshot.

### Exercise 10. Spring saveAndFlush

A `@Transactional` service calls:

~~~java
repository.saveAndFlush(order);
~~~

**Question:** Can an "order durably saved" email be sent right after that call?

**Answer:** Flush cannot be treated as proof of commit. If the service can still roll back, the email is a hard-to-reverse side effect. Emit events after commit or use an appropriate transactional outbox when reliability is required.

### Exercise 11. Issue after clear

~~~java
em.getTransaction().begin();
PurchaseOrder managed = em.find(PurchaseOrder.class, id);
managed.confirm();
em.clear();
em.getTransaction().commit();
~~~

**Question:** Why didn't `status` change?

**Answer:** `clear()` detaches entities; it does not mean flush. If the UPDATE has not been synchronized, the managed change may be discarded. If needed, flush before clear inside the transaction, and still commit afterward.

### Exercise 12. Child entity missing FK

Parent and child are created, but the child lacks a reference on the owning side:

~~~java
em.persist(parent);
em.persist(child);
em.flush();
~~~

**Question:** Why might a NOT NULL/FK error occur?

**Answer:** Java persist call order does not make JPA guess relationships. You must set `child.parent` according to relationship ownership metadata and handle cascades/dependencies properly before flush.

## 22. Decision guide when coding

When writing persistence logic in a service, ask sequentially:

1. **Is this a new entity needing management?** If yes, use `persist` (or an appropriately designed repository save).
2. **Is the entity already managed and being modified?** If yes, let dirty checking track changes; do not call persist again just to UPDATE.
3. **Is there a reason to make the database process pending changes right now inside the transaction?** If yes, consider `flush`—for example, early constraint error detection, coordinating a native operation, or preparing data for a dependent step.
4. **Has the transaction completed?** Only a successful `commit` via the transaction manager is the milestone confirming changes are committed.
5. **Are there side effects outside the database?** Never treat flush as the trigger to send emails, publish events, or issue irreversible success notifications.
6. **Did an error occur at flush/commit?** Handle rollback/rollback-only and avoid reusing the broken transaction.
7. **Do you need to measure actual SQL?** Use SQL logs, tracing/metrics, and the real schema; do not guess the SQL schedule purely from the order of `persist` lines.

## 23. Conclusion

The three operations can be summarized concisely as follows:

~~~text
persist(entity)
    = register a new entity into the persistence context

flush()
    = synchronize pending state into SQL inside the transaction

commit()
    = complete the transaction, confirming committed changes
~~~

**`persist` does not guarantee immediate INSERT. `flush` is not commit. `commit` does not require the application to flush explicitly beforehand in normal workflows.**

The key design principle in JPA applications is maintaining a clear **boundary between object state, SQL state within a transaction, and committed data**. When you distinguish these three layers, your application can handle FK/UNIQUE errors, lazy/delayed SQL, dirty checking, ID generation, rollbacks, and concurrent transactions much more reliably.
