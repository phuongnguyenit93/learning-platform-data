# Distinguishing In-Memory State from Database State with JPA Persistence Context

One of the biggest sources of misunderstanding when learning Jakarta Persistence (JPA) is that **a changed Java object does not mean the corresponding data row in the database has changed or been committed**. Conversely, the database may have been modified by another transaction, trigger, or direct SQL statement, while the entity object managed by JPA still holds its previous value.

Suppose an application manages products:

~~~java
Product product = em.find(Product.class, 101L);
product.changePrice(new BigDecimal("249000.00"));
~~~

After executing those two lines:

- The `product` object in the JVM may already show the new price.
- JPA may have recorded that the managed entity has changes requiring synchronization.
- **The database has not necessarily received any UPDATE statement.**
- Another transaction **does not necessarily** read the new price, even if the UPDATE statement has been sent while the current transaction has not committed.

To understand this properly, you need to distinguish at least three layers: **object state in Java**, **managed state of the persistence context**, and **row state in the database according to transaction/isolation**. This lesson progresses from a simple example to queries, flush, commit, rollback, caching, bulk updates, and concurrent writes.

## 1. Three State Layers That Should Not Be Equated

~~~text
Java Application
┌──────────────────────────────────────────────────────────────┐
│ Product Object in JVM                                        │
│     id = 101                                                 │
│     price = 249000.00  <-- Current field value               │
│                                                              │
│ Persistence Context (managed by EntityManager)               │
│     Product#101 is managed                                   │
│     tracks identity, state, and pending changes              │
└───────────────────────────────────┬──────────────────────────┘
                                    │ flush / SQL
                                    ▼
Database (current transaction)
┌──────────────────────────────────────────────────────────────┐
│ Row products(id=101)                                         │
│     may have received UPDATE but NOT YET COMMITTED           │
└───────────────────────────────────┬──────────────────────────┘
                                    │ commit
                                    ▼
Database (committed state)
┌──────────────────────────────────────────────────────────────┐
│ Other transactions see data according to the isolation       │
│ and snapshot they are using                                  │
└──────────────────────────────────────────────────────────────┘
~~~

The differences:

| Layer | Unit of Observation | When Does It Change? |
| --- | --- | --- |
| Java object state | Field/getter values of the object | When the application calls setters, mutates collections, or calls business methods |
| Persistence context state | Entity is new, managed, detached, removed; tracked state | When calling `persist`, `find`, `merge`, `remove`, `detach`, `clear`, etc. |
| Database transactional state | SQL rows that have been INSERTed/UPDATEd/DELETEd in the transaction | When the provider sends SQL and the DBMS executes it successfully |
| Database committed state | Changes that have been committed | When the transaction commits successfully |
| View of another transaction | Set of row versions readable by that transaction | According to isolation level, snapshot, locks, and read timing |

**An object having a new value does not mean SQL has run; SQL having run does not mean another transaction sees it; another transaction committing does not mean the current managed object automatically updates.**

## 2. What Is a Persistence Context?

A **persistence context** is an environment that manages entity instances and their identities. In the JPA model, a persistence context is associated with an `EntityManager` or managed by a container/framework within an appropriate boundary. It allows the provider to:

1. Identify which entities are *managed*.
2. Ensure one entity identity has one corresponding managed instance within the same persistence context.
3. Track entity changes to synchronize them to the database.
4. Manage entity state transitions and related associations.
5. Defer or order SQL operations during synchronization.

For example:

~~~java
Product p1 = em.find(Product.class, 101L);
Product p2 = em.find(Product.class, 101L);

System.out.println(p1 == p2); // true within the same persistence context
~~~

If the same entity type and same identity are already managed, a subsequent `find` can return the existing instance without re-reading the database. This is a key manifestation of the **first-level cache/identity map**.

However:

~~~java
EntityManager em1 = emf.createEntityManager();
EntityManager em2 = emf.createEntityManager();
~~~

These two `EntityManager`s can have **two different persistence contexts**. A `Product#101` managed by `em1` is not automatically the same object as `Product#101` managed by `em2`, and changes in `em1` do not automatically update the object in `em2`.

### Persistence Context Differs from System-Wide Data Cache

First-level cache is scoped to the persistence context. It is not like a **second-level cache** that a provider can share across multiple contexts if enabled. Even when second-level cache is disabled, JPA still needs to manage entity identities within the persistence context.

A persistence context is also **not a real-time mirror of the database**. After loading an entity, it can retain stale data if another transaction updates the corresponding row.

## 3. A Minimal Entity for Observing State

The examples below use a `Product` entity and JPA-style `EntityManager`. Import syntax uses the `jakarta.persistence` namespace.

~~~java
package com.example.persistence;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import java.math.BigDecimal;
import java.util.Objects;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "sku", nullable = false, unique = true, length = 80)
    private String sku;

    @Column(
        name = "price",
        nullable = false,
        precision = 14,
        scale = 2)
    private BigDecimal price;

    @Version
    private Long version;

    protected Product() {
    }

    public Product(String sku, BigDecimal price) {
        this.sku = Objects.requireNonNull(sku);
        this.price = Objects.requireNonNull(price);
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public Long getVersion() {
        return version;
    }

    public void changePrice(BigDecimal newPrice) {
        if (newPrice == null || newPrice.signum() < 0) {
            throw new IllegalArgumentException(
                    "Price must be non-negative");
        }
        this.price = newPrice;
    }
}
~~~

Illustrative PostgreSQL DDL:

~~~sql
CREATE TABLE products (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    sku VARCHAR(80) NOT NULL UNIQUE,
    price NUMERIC(14, 2) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0
);
~~~

`@Version` lets the provider manage versioning to detect certain update conflicts via optimistic locking. Do not use `version` as a business sequence number or manually assign values to this field.

In the example, annotations are placed on fields, so JPA uses **field access**. The `changePrice()` method only modifies a Java field; it contains no SQL statements and does not require manually calling `em.update()` (JPA does not define an `EntityManager.update()` method).

## 4. Entity Lifecycle: Managed State Differs from Field Values

JPA distinguishes these common states:

| State | Meaning | Scenario |
| --- | --- | --- |
| **New / transient** | New object not yet associated with a persistence context | `new Product(...)` |
| **Managed / persistent** | Entity currently tracked by the context | `em.find(...)`, `em.persist(...)` |
| **Detached** | Object that once had a persistent identity but is not currently managed by that context | `em.detach(p)`, `em.clear()`, closing the context |
| **Removed** | Entity marked for deletion within the persistence context | `em.remove(p)` when `p` is managed |

Overview diagram:

~~~text
new Product(...)  --persist()--> MANAGED
       |                          |
       |                          | remove()
       |                          v
       |                       REMOVED
       |                          |
       |                          | flush/commit (SQL DELETE)
       |                          v
       |                    Row deleted in DB
       |
       +-- unpersisted object remains just a Java object

MANAGED --detach()/clear()/close context--> DETACHED
DETACHED --merge()--> a managed copy is returned
~~~

The diagram intentionally distinguishes **managed state transitions** from **SQL execution**. For example, `persist()` makes an entity managed, but does not necessarily mean an INSERT has succeeded yet; `remove()` makes an entity removed, but does not prove DELETE has executed or committed.

### A Detached Object Still Holds Values in Memory

~~~java
Product p = em.find(Product.class, 101L);
em.detach(p);

p.changePrice(new BigDecimal("299000.00"));
~~~

After `detach`, the value inside `p` has changed to 299000, but the context no longer tracks `p`. Changing this field **does not automatically issue an UPDATE**. To save it, the application needs an explicit operation, such as loading a managed entity and updating it, or a controlled `merge()`.

## 5. Dirty Checking: Why Is Calling UPDATE Manually Unnecessary?

When an entity is in the **managed** state, the provider can detect that persistent fields have changed. This mechanism is commonly called **dirty checking**.

~~~java
EntityTransaction tx = em.getTransaction();
tx.begin();

Product product = em.find(Product.class, 101L);
product.changePrice(new BigDecimal("249000.00"));

tx.commit();
~~~

If the transaction completes normally and the entity remains managed, the provider will synchronize changes with appropriate SQL according to the flush policy. An illustrative UPDATE statement (without guaranteeing the exact SQL of every provider) is:

~~~sql
UPDATE products
SET price = 249000.00,
    version = version + 1
WHERE id = 101
  AND version = 4;
~~~

With `@Version`, the provider typically uses the old version to protect against updating a version already modified by someone else.

### What Happens Immediately After Calling a Setter?

Consider the flow:

~~~java
Product product = em.find(Product.class, 101L);
product.changePrice(new BigDecimal("249000.00"));

System.out.println(product.getPrice());
// 249000.00 in the Java object.
~~~

This is **not** proof that an UPDATE has executed. The change may exist only in the managed object and the persistence context's state-tracking mechanism.

When SQL appears depends on subsequent operations, flush mode, transactions, ID generation strategy, queries, and the provider. The key point to understand is that **JPA intentionally creates a separation between mutating an object and the timing of SQL synchronization**.

## 6. `persist()`: A Managed Entity Does Not Mean INSERT Has Committed

For example:

~~~java
tx.begin();

Product created = new Product(
        "BOOK-JPA-001",
        new BigDecimal("199000.00"));

em.persist(created);

System.out.println(em.contains(created)); // true
System.out.println(created.getId());       // Depends on ID allocation strategy.

tx.commit();
~~~

Immediately after `em.persist(created)`:

- The object becomes **managed**.
- The persistence context tracks the entity for insertion into the database.
- The INSERT statement may be deferred until flush, or issued early if the provider needs the ID (especially with `IDENTITY`).
- Already having an ID in Java **does not prove the transaction has committed**.
- If commit fails or the transaction rolls back, the data may not exist in the committed state of the database.

### IDENTITY, SEQUENCE, and ID Availability Timing

| Strategy | ID Allocation Behavior | What Not to Infer |
| --- | --- | --- |
| `IDENTITY` | Usually must INSERT to receive the DB-generated ID | Having an ID does not mean the transaction committed |
| `SEQUENCE` | Can obtain sequence values before INSERT | Having an ID does not mean the row has been created |
| Provider/app-assigned UUID | Can have an ID before SQL | Having an ID does not mean the database knows the object |

Sequences can consume values even when a transaction rolls back, so gaps in IDs are normal. You should not use continuity of surrogate IDs as a criterion for determining transaction success.

## 7. What Does `flush()` Do?

**Flush** is the process by which the provider synchronizes pending changes in the persistence context with the database, typically using INSERT, UPDATE, and DELETE statements. It is **not commit**.

~~~java
tx.begin();

Product product = em.find(Product.class, 101L);
product.changePrice(new BigDecimal("249000.00"));

em.flush();   // Requests synchronizing pending state with SQL.

// Transaction has not committed yet.
tx.commit();
~~~

After a successful `em.flush()`:

1. The provider has attempted to synchronize necessary changes according to flush rules.
2. The database may have executed the UPDATE within the current transaction.
3. The transaction can still be rolled back later.
4. Other transactions may not yet see the new price depending on isolation.
5. The value in the managed entity remains the persistence context's object state.

Do not write:

~~~text
flush == commit
~~~

A more accurate model:

~~~text
changePrice()            em.flush()                    tx.commit()
      |                       |                             |
      v                       v                             v
Mutate Java object    Sync SQL inside TX             Confirm TX
      |                       |                             |
      +-- new price in RAM    +-- DB has uncommitted change +-- DB commit
~~~

### Flush Can Occur Without an Explicit Call

A JPA provider can flush:

- Before transaction commit.
- Before certain queries to ensure results reflect pending changes according to flush mode.
- When the application calls `em.flush()`.
- When an INSERT must execute to allocate an ID or satisfy constraints depending on the implementation.

Therefore, **do not count SQL statements solely by the number of `flush()` or `commit()` calls**.

### Flush Requires an Appropriate Transaction

With a transaction-scoped persistence context and normal write operations, calling `flush()` outside a transaction can raise `TransactionRequiredException`. In an environment using a container-managed entity manager, transactions are coordinated by the framework/container; you should not manually call `getTransaction()` when using a JTA-managed `EntityManager`.

## 8. How Does `commit()` Differ from `flush()`?

**Commit** is the action of successfully ending a transaction according to the DBMS. It confirms the SQL changes of the transaction, making them part of the committed state of the database.

For example:

~~~java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    Product product = em.find(Product.class, 101L);
    product.changePrice(new BigDecimal("249000.00"));

    em.flush();    // SQL inside transaction.
    tx.commit();   // Transaction is committed.
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
} finally {
    em.close();
}
~~~

After a successful commit, a new transaction can normally read the new price according to the system's isolation and data routing mechanisms. However, **a transaction that already has an older snapshot** under isolation levels such as repeatable read/snapshot isolation may continue reading the previous price until that transaction ends.

Even after a commit:

- A managed instance in another persistence context **is not guaranteed to refresh automatically**.
- A read replica with replication lag may not yet show the new price.
- An application using an external cache or provider cache needs its own invalidation/consistency policy.

Thus, the accurate statement is: **commit confirms changes at the database per transaction**, rather than promising that every object across every JVM immediately holds the new value.

## 9. Timeline Table: Object, SQL, and Commit

Suppose the database initially has:

~~~sql
products(id=101, price=199000.00, version=4)
~~~

In transaction T1:

| Point | Operation | `product.getPrice()` in T1 | SQL Row in T1 | Committed Price Seen from a New Transaction |
| --- | --- | --- | --- | --- |
| 0 | Not started yet | No object yet | 199000 | 199000 |
| 1 | `find(101)` | 199000 | 199000 | 199000 |
| 2 | `changePrice(249000)` | **249000** | May still be 199000 | 199000 |
| 3 | `flush()` succeeds | **249000** | **249000 (uncommitted)** | Normally still 199000 |
| 4 | `commit()` succeeds | 249000 (if object is retained) | 249000 | **249000** for a suitable new transaction |

If transaction T1 is rolled back at point 4:

- The database reverts T1's uncommitted SQL changes according to transaction semantics.
- The Java variable `product` **is not automatically reverted to 199000**.
- The object may still return 249000, even though the committed row in the database is 199000.
- You should not continue treating the persistence context of a failed transaction as an accurate source of state; typically you need to end the context/unit of work and reload in a new transaction.

This is one of the clearest manifestations of the difference between **RAM state** and **committed database state**.

## 10. Rollback Is Not an "Undo" Button for Every Java Object

Look at this snippet:

~~~java
Product product = null;

try {
    tx.begin();
    product = em.find(Product.class, 101L);
    product.changePrice(new BigDecimal("900000.00"));

    em.flush();
    throw new IllegalStateException("Simulated business error");
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
}

System.out.println(product.getPrice());
// The Java object may still print 900000.00.
~~~

The database may have rolled back the UPDATE, but the `product` variable refers to an object in the JVM and **there is no default mechanism that automatically reverses field assignments when SQL rolls back**.

### Do Not Reuse Objects as If the Transaction Succeeded

After a rollback, the state of entity instances and whether the persistence context can continue to be used depend on lifecycle/context/provider rules. A clear option is:

1. End the failed transaction.
2. Close or clear the context according to application boundaries.
3. Open a new transaction/persistence context.
4. Reload the entity from the database as needed.

Do not patch things up by manually resetting every field if collections, associations, generated IDs, callbacks, and complex triggers are involved; doing so does not guarantee recreating the exact database state.

## 11. First-Level Cache: The Same Context Does Not Auto-Reload from the Database

Suppose:

~~~java
Product product = em.find(Product.class, 101L);
System.out.println(product.getPrice()); // 199000
~~~

Then **another** transaction commits price 249000 for row 101. If the current context still manages `Product#101`:

~~~java
Product again = em.find(Product.class, 101L);
System.out.println(again == product);  // true
System.out.println(again.getPrice());   // May still be 199000.
~~~

Because the persistence context already holds a managed instance for that ID, a subsequent `find` does not by default check the database to see whether the row was changed by someone else.

### So What Kind of Consistency Does JPA Provide?

A persistence context guarantees **identity and object tracking** within the scope of the context. It does not provide a real-time update stream from all other transactions.

To see fresh data, the application can:

- Call `em.refresh(product)` when the corresponding row needs to be reloaded.
- Call `em.clear()` or close the context, then use a new context to `find`.
- Design short transactions per request or unit of work.
- Use optimistic/pessimistic locking when write conflicts must be handled.

These choices have different meanings; you should not call `refresh()` habitually on every entity because it can issue extra SELECTs and discard unflushed changes.

## 12. `refresh()`: Retrieving State Again from the Database

`EntityManager.refresh(entity)` requests reloading the persistent state of a **managed entity** from the database under the current transaction's semantics.

~~~java
Product product = em.find(Product.class, 101L);

product.changePrice(new BigDecimal("249000.00"));
em.refresh(product);

System.out.println(product.getPrice());
// The price will reflect the DB state read by refresh,
// not necessarily keeping 249000 just assigned in memory.
~~~

**Danger:** `refresh()` can **overwrite unflushed changes** on the entity with values read from the database. If the goal is to save the new price, do not call `refresh` before those changes have been synchronized with an appropriate transaction strategy.

### What Data Does Refresh See?

It reads according to the transaction context and isolation rules. For example:

- Within the current transaction, if an UPDATE has been flushed, that transaction itself can read its own uncommitted change.
- If another transaction just committed while the current context holds an old snapshot, refresh may still read the valid version according to that snapshot.
- If the row was deleted by another transaction, refresh may result in an exception depending on timing and provider.

**Refresh is not guaranteed to bypass the database's isolation level to see every latest commit in all cases.**

## 13. `detach()` and `clear()`: Stopping Management Does Not Mean Rollback

`detach(entity)` causes an entity to no longer be managed by that context:

~~~java
Product product = em.find(Product.class, 101L);
em.detach(product);

product.changePrice(new BigDecimal("299000.00"));
// Not automatically synchronized by this EntityManager.
~~~

`clear()` detaches **all managed entities** from the persistence context:

~~~java
em.clear();
~~~

These two operations affect **managed state**, unlike transaction rollback.

### Pending Changes Can Be Lost

For example:

~~~java
Product product = em.find(Product.class, 101L);
product.changePrice(new BigDecimal("249000.00"));
em.clear();
~~~

If the changes have not been flushed, they may **no longer be synchronized by the provider**, because the object is already detached. This is very different from:

~~~java
product.changePrice(new BigDecimal("249000.00"));
em.flush();
em.clear();
~~~

In the second snippet, SQL may have already executed within the transaction before `clear()`. `clear()` does not reverse SQL already sent; if you want to cancel transactional changes, you must use **rollback**.

| Operation | Effect on Context | Effect on Executed SQL | Risk to Unflushed Changes |
| --- | --- | --- | --- |
| `detach(p)` | `p` becomes detached | Does not automatically roll back SQL | Pending changes of `p` may not be written |
| `clear()` | Detaches all managed entities | Does not automatically roll back SQL | Many pending changes may not be written |
| `refresh(p)` | `p` remains managed | Re-reads state from DB | New Java values may be overwritten |
| `rollback()` | Cancels DB transaction | DB rolls back transaction changes | Java objects are not automatically restored |

With a large batch, calling `flush()` then `clear()` periodically can reduce the number of managed entities the provider must track. However, the batching strategy must be paired with proper transactions, ID allocation, and error handling; do not treat `clear()` as a free operation.

## 14. `merge()`: A Detached Instance Does Not Automatically Become Managed Again

Another misconception is thinking `merge(detached)` turns the passed-in object itself into a managed object. In JPA, `merge()` **returns a managed instance** with the merged state; the original detached object does not thereby become managed.

~~~java
Product detached = ...; // Product loaded in an earlier context.

Product managed = em.merge(detached);

System.out.println(managed == detached);
// Should not assume true.
~~~

After `merge`:

- `managed` is the reference to continue using in the current context.
- `detached` remains detached.
- SQL writes depend on flush/commit.
- State from `detached` can overwrite state currently in the persistence context according to merge rules; be careful with stale detached data.

### A Controlled Update Pattern Is Usually Clearer

In a service receiving a price-update request:

~~~java
public void updatePrice(
        EntityManager em, long productId, BigDecimal newPrice) {

    Product managed = em.find(Product.class, productId);
    if (managed == null) {
        throw new IllegalArgumentException("Product not found");
    }

    managed.changePrice(newPrice);
    // Transaction commit will synchronize.
}
~~~

This way the application only modifies allowed fields on the managed entity, rather than calling `merge` on an entire object graph sent by the client. With an HTTP DTO that may omit fields, careless `merge` also risks writing null values or old state over current data.

### `@Version` and Detached Entities

An entity with `@Version` can help detect updates on an old version during merge/flush. However, optimistic locking does not remove the need to design a conflict-handling flow, nor does it turn a detached graph into the latest database version.

## 15. Can a JPQL Query Trigger Flush and What State Does It See?

Suppose within a transaction:

~~~java
Product p = em.find(Product.class, 101L);
p.changePrice(new BigDecimal("249000.00"));

List<Product> expensive = em.createQuery(
        "SELECT p FROM Product p WHERE p.price >= :min",
        Product.class)
    .setParameter("min", new BigDecimal("240000.00"))
    .getResultList();
~~~

Question: must this query see Product#101 with the new price?

That depends on the **flush mode** and the provider's ability to determine the impact of pending changes.

### `FlushModeType.AUTO`

With `AUTO`, JPA requires the provider to ensure that changes in the persistence context that could affect query results **are reflected in the results** according to specification rules. The provider may flush SQL before the query or use another equivalent mechanism.

In this model, a query filtering `price >= 240000` must be processed consistently with the pending price change of the managed entity, under appropriate transaction conditions.

### `FlushModeType.COMMIT`

With `COMMIT`, the provider may defer flush until transaction commit. The effect of pending changes on query results **is not strictly defined in the same way as AUTO**. Therefore, a query filtering at the DB may not reflect pending changes in the way a developer expects.

Example changing the flush mode:

~~~java
em.setFlushMode(FlushModeType.COMMIT);
~~~

`jakarta.persistence.FlushModeType` must be imported. Do not switch to `COMMIT` merely to reduce UPDATEs without reviewing queries that depend on pending data within the same transaction.

### Do `find` and JPQL Differ?

`em.find(Product.class, 101L)` can immediately use an already managed instance without SQL; whereas JPQL filtering by price may need to send a query to the database, triggering flush mode rules. However, when JPQL returns an entity whose identity is already in the persistence context, the provider typically uses the managed instance for that identity rather than creating another independent managed object.

This can feel confusing:

- **The row set** is filtered by SQL/query according to one state.
- **The field values** of the returned entity object may be the state currently held in the context.

To determine what happened, separate two questions: *which data did the query filter on?* and *which entity instance was returned for that ID?*

## 16. Bulk JPQL UPDATE/DELETE Can Cause the Context to Diverge

A particularly important case: **bulk JPQL UPDATE/DELETE** goes directly to the database via the query mechanism, without updating each managed entity like calling setters.

For example:

~~~java
Product product = em.find(Product.class, 101L);

int changed = em.createQuery(
        "UPDATE Product p "
      + "SET p.price = :price "
      + "WHERE p.id = :id")
    .setParameter("price", new BigDecimal("199000.00"))
    .setParameter("id", 101L)
    .executeUpdate();

System.out.println(changed);
System.out.println(product.getPrice());
// product may still hold the price loaded before the bulk UPDATE.
~~~

Bulk UPDATE changes the database row but **does not require the provider to update the state of corresponding managed objects**. With bulk DELETE, managed objects may still remain in the context even though the SQL row has been deleted.

### Workflow for Bulk Operations

A sensible pattern inside a transaction:

~~~java
em.flush();  // Synchronize pending managed changes before bulk.

int count = em.createQuery(
        "UPDATE Product p SET p.price = :newPrice "
      + "WHERE p.price < :threshold")
    .setParameter("newPrice", new BigDecimal("100000.00"))
    .setParameter("threshold", new BigDecimal("100000.00"))
    .executeUpdate();

em.clear();  // Discard managed instances that may be stale.
~~~

**Meaning:**

1. `flush()` before bulk reduces the risk of pending changes being written after bulk and overwriting results.
2. `executeUpdate()` performs the bulk operation.
3. `clear()` detaches old entities so subsequent loads can re-read them.

This pattern is for **a unit of work ready to discard current managed references**. If there are still pending changes or code after `clear()` continues using detached objects as if managed, business bugs can arise.

### Bulk UPDATE and `@Version`

Bulk updates in JPQL generally **do not automatically perform optimistic version checking/incrementing per entity** like normal managed entity updates. If version protection is required, you must design an explicit query or change the update approach using an appropriate mechanism. Do not treat `@Version` as an automatic shield for every bulk SQL statement.

### Native SQL Carries Similar Risks

When using:

~~~java
em.createNativeQuery(
        "UPDATE products SET price = 100000 WHERE id = 101")
    .executeUpdate();
~~~

the database may change while the loaded managed `Product#101` still holds the old price. Native SQL operations do not automatically refresh all entity objects. Furthermore, flush behavior when running native queries can vary by provider and API; if deterministic ordering is required, actively design transaction and context synchronization.

## 17. Database Defaults, Triggers, and Generated Columns Can Cause Objects to Diverge

Suppose the schema has:

~~~sql
CREATE TABLE audit_events (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    description VARCHAR(200) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE
        NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

If a JPA entity omits `created_at` in INSERT, the database can automatically populate the value via default. Yet the Java object **is not necessarily populated with that value immediately by the provider**.

Sources of database-generated values can include:

- DEFAULT values on INSERT.
- Triggers computing `updated_at` or modifying business values.
- Generated/computed columns.
- Sequences/identity generating keys.
- Data normalization rules in the database.

For example:

~~~text
Java object before INSERT:
createdAt = null

Database after INSERT:
created_at = 2027-04-01 09:15:00+00

Java object right after INSERT:
createdAt may still be null if mapping/provider does not reload it.
~~~

**Do not assume database defaults always appear automatically in Java fields.** You may need:

1. Dedicated mapping for generated values according to the provider.
2. A `RETURNING` mechanism or dialect-specific SQL supported by the provider.
3. `em.refresh(entity)` after the INSERT has been synchronized, with appropriate transaction/isolation.
4. Reloading the entity in a new context.

### Triggers Modifying Data Just Sent by the Application

If a database trigger uppercases `sku` or normalizes prices, the Java object just persisted may still hold the pre-trigger value. This highlights the distinction between **object state assigned by the application** and **the final state of the SQL row after database processing**.

For generated columns and optimistic locking, design the mapping properly for DB-controlled columns; do not arbitrarily write manually to those fields.

## 18. Isolation: Flush Done, Yet Another Transaction Still Sees the Old Price

Suppose two transactions T1 and T2:

~~~text
T1                                      T2
----------------------------------      ----------------------------------
BEGIN                                   BEGIN
find(Product#101) = 199000              find(Product#101) = 199000
changePrice(249000)
flush() -> DB has UPDATE inside T1
                                        Re-read according to isolation:
                                        may still see 199000
COMMIT
                                        If keeping managed Product#101:
                                        may still see 199000
                                        without refresh/clear
                                        and depending on appropriate
                                        snapshot/isolation
~~~

There are **two different reasons** why T2 still sees 199000:

1. T1 has not committed yet, so isolation normally prevents T2 from reading uncommitted changes.
2. T2 already holds a managed entity or an older transaction snapshot, so even after T1 commits, T2 does not automatically reload fresh data.

### Separating Context Effects from Database Isolation

To tell which cause explains why T2 sees a stale value, you can check:

- Whether T1 has committed.
- Whether transaction T2 has a snapshot from before T1 committed.
- Whether T2 is holding the managed entity in its first-level cache.
- Using a new transaction/context to rule out the effect of already-loaded entities.
- Understanding the DBMS's actual isolation level: READ COMMITTED, REPEATABLE READ, SERIALIZABLE, and snapshot modes behave differently.

**There is no rule that calling `em.refresh()` always sees every new commit**: refresh still operates within the current transaction and isolation.

### Uncommitted Reads Are a Special Case

Some DBMS/isolation settings allow dirty reads in specific modes, but business logic should not be designed around another transaction seeing data after flush but before commit. The normal model must treat uncommitted state as **not yet reliably published**.

## 19. Lost Update: Two Persistence Contexts Editing the Same Row Concurrently

Suppose two requests both read Product#101 at price 199000:

~~~text
T1: Product#101 price=199000, version=4
T2: Product#101 price=199000, version=4

T1: changePrice(249000)
T1: flush/commit -> version=5

T2: changePrice(209000)
T2: flush/commit -> attempts update with version=4
                    => optimistic locking conflict
~~~

Without concurrency control, the later operation can overwrite the earlier one depending on SQL ordering and isolation. With `@Version`, the provider typically updates with a condition on the old version and detects zero matching rows when the version has changed.

### What Does `@Version` Protect?

`@Version` ties the managed entity version to the SQL update. When two contexts concurrently modify the same entity from an old version, one operation can be rejected by optimistic locking.

The application needs to:

1. Catch optimistic locking errors appropriately per layer.
2. Roll back the failed transaction.
3. Reload data in a new context.
4. Let the user resolve the conflict or perform a retry if the operation is safe/idempotent.

**Do not automatically retry infinitely an update that overwrites user intent.**

### Do Not Treat In-Memory Version as the Latest DB State

An object with `version = 4` can already be stale if the database has advanced to version 5 in another transaction. The version on an entity is a **snapshot of the read/write known to the context**, not a real-time counter broadcast to every JVM.

## 20. Pessimistic Locking and the Object/DB Perspective

For certain business operations requiring strict control over concurrent edits, JPA allows pessimistic locking:

~~~java
Product product = em.find(
        Product.class,
        101L,
        LockModeType.PESSIMISTIC_WRITE);
~~~

This snippet requires importing `jakarta.persistence.LockModeType` and an active transaction. The provider can map this to a row-locking mechanism such as `SELECT ... FOR UPDATE` or an appropriate DBMS command.

Pessimistic locking helps coordinate access to database rows, but:

- It does not make setters auto-commit.
- It does not guarantee managed objects in other contexts auto-refresh.
- It can cause blocking, timeouts, or deadlocks when transactions lock resources in different orders.
- Lock scope and behavior depend on the DBMS, dialect, and query type.

For read-only reporting, do not add `PESSIMISTIC_WRITE` out of habit. Choose a locking strategy based on actual contention levels and consistency requirements.

## 21. Entity Relationships: Java's Two Sides Can Differ from FK State in the DB

Distinguishing memory vs. DB does not only happen with basic fields. Suppose:

~~~java
@Entity
public class Employee {

    @Id
    private Long id;

    @ManyToOne
    @JoinColumn(name = "department_id")
    private Department department;

    public void setDepartment(Department department) {
        this.department = department;
    }
}
~~~

And on the `Department` side:

~~~java
@OneToMany(mappedBy = "department")
private List<Employee> employees = new ArrayList<>();
~~~

In a bidirectional relationship like this:

- `Employee.department` is the owning side because it holds the FK.
- `Department.employees` is the inverse side because it has `mappedBy`.
- The SQL column `employees.department_id` is determined by the mapping on the owning side.

If the application only does:

~~~java
department.getEmployees().add(employee);
~~~

then the Java collection shows the employee, yet the owning side `employee.department` has not changed, so **you cannot rely on mutating the inverse collection alone to ensure the FK is updated**.

The code that meaningfully persists the relationship is:

~~~java
employee.setDepartment(department);
department.getEmployees().add(employee);
~~~

Here, the first line determines the FK; the second line synchronizes the in-memory object graph. Both still need a transaction and flush/commit for the database to save the change.

### A "Valid" Java Relationship Might Not Exist in the DB

For example:

~~~java
Employee employee = new Employee();
employee.setDepartment(new Department());
~~~

If the new `Department` is transient and the relationship lacks appropriate persist cascade, the provider can encounter an error on flush. A valid object reference in the JVM does not prove the parent row has a valid PK/FK in the database.

### Collections and Orphan Removal

When removing an item from a managed collection with `orphanRemoval = true`, the provider can schedule deletion of the child entity. However, before flush or commit, the object may still exist in memory and the DB row has not yet been deleted. Do not equate **removed from List** with **row DELETEd successfully**.

## 22. DB Constraints May Only Fail at Flush or Commit

Suppose the database has:

~~~sql
CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    sku VARCHAR(80) NOT NULL UNIQUE,
    price NUMERIC(14,2) NOT NULL
);
~~~

If the application creates two entities with the same SKU:

~~~java
em.persist(new Product("DUPLICATE", new BigDecimal("100.00")));
em.persist(new Product("DUPLICATE", new BigDecimal("200.00")));
~~~

JPA may accept these operations at the object level during one phase, yet when the INSERTs are sent, the database will detect a unique constraint violation. The exact error timing depends on the ID allocation strategy, flush, and DBMS.

Similarly:

- An FK referencing a nonexistent row can fail on INSERT/UPDATE.
- NOT NULL can fail when a null value is written.
- A CHECK constraint can reject invalid data.
- Some DBMSs support deferrable constraints, which can defer checking until transaction end.

### Practical Implication

**Not catching an exception immediately after `persist()` does not mean the record is definitely valid in the DB.** The application must let the transaction complete and handle exceptions at the proper flush/commit boundary.

When an operation depends on multiple writes, keep them all inside an appropriate transaction so everything rolls back if any constraint fails.

## 23. A Native SQL Statement Can Be Out of Sync with Managed Entities

Suppose:

~~~java
Product product = em.find(Product.class, 101L);
// product.price = 199000
~~~

Another operation sends SQL directly:

~~~java
em.createNativeQuery(
        "UPDATE products SET price = 299000.00 WHERE id = 101")
    .executeUpdate();
~~~

When calling:

~~~java
System.out.println(product.getPrice());
~~~

the managed object **may still print 199000** because JPA does not require automatically reloading the state of every managed object when native SQL modifies a table.

When you need to read the exact price just changed by native SQL, you can do:

~~~java
em.refresh(product);
~~~

However, note:

- Which transaction is the native SQL running in?
- Does the provider have pending dirty changes for the same row?
- Which data will refresh in this transaction see according to isolation?
- Are there triggers and generated columns modifying additional values?

If multiple distinct JDBC connections are being used, uncommitted state on one connection **is not automatically visible** on another connection. Only treat operations as sharing the same transaction when the infrastructure truly manages them together.

## 24. Second-Level Cache Does Not Automatically Solve All Stale State

Some JPA providers have a **second-level cache** or query cache to reduce database queries across persistence contexts. Distinguish:

| Mechanism | Scope | Risk of Misunderstanding |
| --- | --- | --- |
| First-level cache / persistence context | Single context | `find` can return an old managed entity instead of re-reading the DB |
| Second-level cache | Multiple contexts depending on provider config | Can hold stale data if invalidation or concurrency policy is unsuitable |
| Query cache (provider-specific) | Query results / cached result keys | Can use stale ID lists or results according to policy |
| Database buffer/cache | DBMS layer | Different from JPA's object cache and still obeys isolation |

When a bug occurs where "the database changed, yet the API returns old data", check:

1. Was the entity already held in the same persistence context?
2. Does the transaction have an old snapshot?
3. Does the provider have a second-level/query cache?
4. Was the SQL statement actually sent?
5. Is there a read replica, service cache, or CDN outside JPA?

You should not simply disable all caching before identifying which layer caused the discrepancy.

## 25. Logging and Observing SQL: Understand Log Limitations

During development, inspecting SQL emitted by the provider helps identify when the persistence context synchronizes. For example:

~~~text
BEGIN
SELECT ... FROM products WHERE id = 101
(application calls changePrice)
(no UPDATE in log yet)
UPDATE products SET price = ?, version = ? WHERE id = ? AND version = ?
COMMIT
~~~

However:

- **An SQL log showing UPDATE** does not prove the transaction committed.
- **No UPDATE in the log right after a setter** does not prove JPA will not write later.
- **Seeing a SELECT in the log** does not guarantee the query read the latest price if the transaction has an old snapshot.
- **Not seeing a second SELECT** may be due to first-level cache, or also fetch plan/batching or query cache; check context.
- **SQL sent** does not necessarily match rows changed if an optimistic lock/FK/constraint fails.

To observe the difference, use a separate transaction/`EntityManager` when checking **committed state**. A native query inside the same `EntityManager` and transaction can see uncommitted writes of that very transaction, so it is not proof that other users see them.

## 26. Combined Example with Two EntityManagers

The snippet below illustrates the divergence between Java state and committed DB state. Assume Product#101 already exists and the DBMS uses a typical isolation level disallowing dirty reads.

~~~java
EntityManager em1 = emf.createEntityManager();
EntityManager em2 = emf.createEntityManager();

EntityTransaction tx1 = em1.getTransaction();
EntityTransaction tx2 = em2.getTransaction();

try {
    tx1.begin();

    Product p1 = em1.find(Product.class, 101L);
    BigDecimal oldPrice = p1.getPrice();

    p1.changePrice(new BigDecimal("249000.00"));

    // 1. Java object has changed.
    System.out.println(p1.getPrice());

    // 2. Request SQL synchronization, but transaction has not committed.
    em1.flush();

    // 3. Another transaction reads data.
    tx2.begin();
    Product p2 = em2.find(Product.class, 101L);
    System.out.println(p2.getPrice());
    // Usually still oldPrice under isolation disallowing dirty reads.
    tx2.commit();

    // 4. Transaction 1 confirms the data.
    tx1.commit();

    // 5. A new context reads after commit.
    EntityManager em3 = emf.createEntityManager();
    try {
        Product p3 = em3.find(Product.class, 101L);
        System.out.println(p3.getPrice());
    } finally {
        em3.close();
    }
} catch (RuntimeException ex) {
    if (tx1.isActive()) tx1.rollback();
    if (tx2.isActive()) tx2.rollback();
    throw ex;
} finally {
    em1.close();
    em2.close();
}
~~~

This example is for **EntityManagers managing RESOURCE_LOCAL transactions**. Do not run it verbatim in a JTA/container-managed transaction environment. Depending on isolation/locking, `em2.find()` may read the old version, block, time out, or show specific behavior. The example aims to separate **visibility of objects in Java** from **visibility of committed data**; it does not assert every DBMS always returns the exact same result under every isolation level.

### What to Observe

| Variable/Source | Before T1 Commit | After T1 Commit |
| --- | --- | --- |
| `p1` in em1 | New assigned price | Still holds assigned price |
| Row in transaction T1 after flush | Received uncommitted change | Committed |
| `p2` in another context/transaction | Depending on isolation, usually old price or may wait | If still holding managed object, does not auto-refresh |
| `p3` loaded in a new context after commit | Not created at this point | Normally reads new price when no stale cache/snapshot remains |

If you do not want write operations holding row locks while users fill out forms or the system calls external services, design **short transactions** and separate long-running work from database transactions whenever possible.

## 27. Statements Saying "Saved" That Easily Mislead

In code reviews or API discussions, the phrase "saved the product" can mean several things:

| Statement | What May Have Actually Happened |
| --- | --- |
| "Called the setter." | Java object changed a field |
| "Called `persist()`." | Entity became managed, awaiting insert or inserted early |
| "Called repository's `save()`." | Specific framework/repository behavior; transaction may not have committed |
| "Called `flush()`." | SQL synchronized in transaction, not yet guaranteed committed |
| "Got the ID." | ID allocated; does not prove row committed |
| "SELECT in the same transaction sees the new price." | May be seeing the transaction's own writes, without commit |
| "Transaction committed successfully." | Database confirmed changes in the transaction |
| "Another system sees the new price." | Depends on isolation, context/cache/replica, and read timing |

Therefore, use precise terms: **changed in memory**, **managed**, **flushed**, **committed**, **observable by another transaction**. They are not synonymous milestones.

## 28. Practical Scenarios

### Scenario A — Getter Returns New Price, SQL Query Still Sees Old Price

The application calls `changePrice()` on a managed entity without flushing yet. The getter reads new Java state; a SQL query running over another connection sees old committed state.

**Explanation:** the two reads are at different layers and in different transactions. Design clear transactions; do not treat a getter as proof the DB was written.

### Scenario B — Still Not Visible to Another Request After `flush()`

T1 flushed an INSERT but has not committed. Request T2 reads the database under READ COMMITTED.

**Explanation:** flush does not commit; T2 normally does not read T1's uncommitted data.

### Scenario C — Database Updated, Yet `find()` Still Sees Old Price

The current context loaded `Product#101` earlier; another transaction committed an UPDATE.

**Explanation:** first-level cache holds the managed instance. Consider `refresh()` or a new context within an appropriate transaction boundary.

### Scenario D — Bulk UPDATE Succeeded, Yet Entity Remains Stale

JPQL `UPDATE Product ...` modifies the database directly while the context still holds Product#101.

**Explanation:** bulk operations bypass updating individual managed objects. Synchronize pending changes before bulk and refresh/clear context after bulk if needed.

### Scenario E — Rolled Back, Yet Object Still Prints New Price

The transaction rolled back after a setter assigned a price.

**Explanation:** rollback cancels database changes of the transaction; it does not automatically undo field assignments on Java objects.

### Scenario F — Persist Returned an ID, Yet Database Has No Row

The provider allocated an ID via sequence or pre-commit INSERT, then the transaction rolled back.

**Explanation:** ID allocation and transaction commit are two separate events.

### Scenario G — Trigger Modified the Code, Yet Object Holds Old Code

A DB trigger normalizes SKU to uppercase on INSERT.

**Explanation:** database-generated values do not automatically appear in managed objects unless the provider supports reading them back or the application refreshes.

### Scenario H — Inverse Collection Has New Element, Yet FK Unchanged

The application only updated the `mappedBy` collection without updating the owning side of the relationship.

**Explanation:** the in-memory object graph is not identical to the association state JPA uses to write the FK.

### Scenario I — Two Requests Edit Price Concurrently, Later One Loses Changes

Two transactions read the same old version, then each updates.

**Explanation:** a concurrency strategy such as `@Version` or pessimistic locking per domain is needed; a unique constraint on ID does not prevent lost updates.

## 29. Choosing the JPA Operation by Goal

| Goal | Typically Appropriate Operation | Notes |
| --- | --- | --- |
| Modify attributes of a managed entity | Call business method / setter | Dirty checking, transaction, flush/commit |
| Insert a new entity | `persist()` | ID and SQL can appear before commit |
| Force SQL synchronization inside transaction | `flush()` | Does not commit |
| End transaction successfully | `commit()` or framework boundary | Report success only when commit actually succeeds |
| Cancel uncommitted SQL changes | `rollback()` | Does not automatically revert Java objects |
| Re-read managed entity from DB | `refresh()` | Can lose pending field changes; subject to isolation |
| Stop managing one entity | `detach(entity)` | Subsequent changes are not auto-written |
| Stop managing entire context | `clear()` | Pending changes may be lost if unflushed |
| Merge detached state | `merge(detached)` | Use returned managed instance; avoid overwriting with stale state |
| Batch update | JPQL bulk UPDATE/DELETE | Managed entities may become stale; version rules differ |
| Prevent lost updates | `@Version`, locking | Choose according to contention and business logic |
| Enforce FK/UNIQUE/NOT NULL | DB constraints | Annotations do not prove physical schema |

### A Method for Investigating State Bugs

When discovering "price in code and in DB differ", ask in order:

1. **Which source is being compared?** Java field, managed entity, native SQL in the same transaction, another transaction, or a replica?
2. **What state is the entity in?** New, managed, detached, or removed?
3. **Is it the same persistence context?** Did `find` return an object already held earlier?
4. **Is there a transaction?** Has it started, flushed, committed, or rolled back?
5. **What is the flush mode?** AUTO, COMMIT, or provider-specific settings?
6. **Is there bulk JPQL/native SQL/trigger?** They can alter the DB without altering objects.
7. **Are there concurrent transactions?** How are isolation, snapshots, and locks behaving?
8. **Are there versions/caches?** Are `@Version`, second-level/query cache, or application caches affecting it?
9. **Have DB constraints been checked?** Errors might only surface at flush/commit.
10. **Is re-reading or reconciliation required?** Choose `refresh`/a new context without losing pending changes.

This approach avoids misguided fixes like "just add `flush()` everywhere" or "just turn off caching" before finding the exact layer causing the discrepancy.

## 30. Questions and Exercises

### Question 1 — Does a Setter Write SQL Immediately?

Inside a transaction, `p = em.find(...); p.changePrice(...)` has run without calling flush or commit yet. Can you assert the database has been UPDATEd?

**Hint:** no. The object has changed, the provider may be tracking dirty state, but SQL may not have been synchronized yet.

### Question 2 — Does `flush()` Publish Data to Every Request?

T1 flushes an UPDATE and has not committed yet. T2 under READ COMMITTED reads the same row. Must T2 see the new price?

**Hint:** no. Flush does not commit; isolation normally prevents dirty reads.

### Question 3 — Why Does Calling `find()` Twice Return the Same Object?

Within the same persistence context, two calls to `em.find(Product.class, 101L)` return the same instance. At which layer is this guarantee provided?

**Hint:** the persistence context/first-level cache identity map, not proof that SELECT ran twice.

### Question 4 — Does Rollback Reset Objects?

A Product object in the JVM is assigned price 249000; T1 rolls back. Must `product.getPrice()` revert to 199000?

**Hint:** no. Rollback affects the database transaction; it does not automatically reverse Java assignments.

### Question 5 — When to Use `refresh()`?

The current context holds a loaded Product#101; another transaction just committed a change. To re-read under current transaction semantics, what should be considered?

**Hint:** `refresh()` or a new context; consider isolation, pending dirty changes, and SELECT cost.

### Question 6 — Why Is the Object Still Stale After JPQL Bulk UPDATE?

`executeUpdate()` reports one row modified, yet a corresponding managed entity still shows the old price.

**Hint:** bulk updates go straight to the DB and do not automatically synchronize fields of individual managed objects. Consider flushing before and clearing/refreshing after.

### Question 7 — Does Having an ID Mean INSERT Succeeded?

An entity using SEQUENCE is allocated an ID right after persist, but the transaction has not committed.

**Hint:** IDs can be allocated before INSERT; even if INSERT executed, the transaction can still roll back.

### Question 8 — When Does a UNIQUE Error Appear?

Two new entities with the same `sku` are persisted in one transaction. No error occurs on the first persist. When can the error happen?

**Hint:** when INSERT is sent at flush/commit, or earlier if IDENTITY/provider requires it; handle it at the transaction boundary.

### Question 9 — Does `@Version` Solve All Concurrent Writes?

An application uses bulk JPQL UPDATE and modifies data directly via JDBC outside JPA. Can you rely on the version on managed entities to automatically protect every operation?

**Hint:** no. Write paths and version/locking rules must be aligned; bulk SQL can bypass per-entity optimistic checks.

### Question 10 — Does the Inverse Side Change the DB FK?

A department adds an employee to `employees` mapped with `mappedBy="department"` without setting `employee.department`.

**Hint:** modifying the inverse collection is insufficient to ensure the FK changes; the owning side must be updated.

### Question 11 — Why Do Two Requests with the Same SELECT Return Different Results?

T1 and T2 have different persistence contexts; one transaction uses an old snapshot, while the other has committed new data. Which layers need inspection?

**Hint:** first-level cache, transaction isolation/snapshot, flush/commit, and caches/replicas outside JPA.

### Question 12 — Distinguish Four Milestones

Briefly describe each milestone: **managed**, **flushed**, **committed**, **observable by another transaction**.

**Hint:** managed means JPA tracks the object; flushed means SQL was synchronized per transaction; committed means the DB transaction completed; observable depends on isolation, context/cache, and read timing of the other transaction.

## Conclusion

**The persistence context manages entity state in memory, while the database manages rows and transactions; they can legitimately differ at many points in time.** When calling a setter on a managed entity, the Java object changes immediately while SQL may wait for flush. When flushing, the database may have received changes yet still not be committed. When committed successfully, data is confirmed, yet managed objects in other contexts do not automatically refresh, and transactions with old snapshots may continue seeing previous values.

You need to clearly distinguish the effects of `persist`, `flush`, `commit`, `rollback`, `refresh`, `detach`, `clear`, and `merge`; pay special attention to bulk JPQL/native SQL, database defaults/triggers, and optimistic locking, as these mechanisms can cause **JVM state** and **DB state** to diverge if the application does not handle them deliberately.

The most important practical rule is to **identify which state layer is being observed and the transaction boundary before concluding that data has been saved, reloaded, or is consistent**. That is the foundation for working safely with dirty checking, caching, concurrency, and entity lifecycles in JPA.
