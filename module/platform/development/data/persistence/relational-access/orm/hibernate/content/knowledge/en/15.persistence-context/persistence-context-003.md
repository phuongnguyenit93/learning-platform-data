# Managed Data Can Differ from Data Just Modified Outside the Session

## 1. The Problem: The Database Changed, Why Does the Entity Still Hold the Old Value?

Suppose an operator is viewing a product on an admin screen. Hibernate has already loaded the product from the database into a `Session`:

```java
Product product = session.find(Product.class, 101L);
System.out.println(product.getPrice()); // 120000.00
```

While this Session remains open, another request or another process updates the product price to `135000.00` and commits. The original application calls again:

```java
Product again = session.find(Product.class, 101L);
System.out.println(again.getPrice()); // Can still be 120000.00
```

This is not necessarily a JDBC bug, a transaction failure, or Hibernate "failing to query" the database. The usual cause is that **the Persistence Context is holding an already managed entity instance**. When the same entity is requested again, Hibernate can return that instance from the **first-level cache (identity map)** instead of running SQL and overwriting fields with new results.

Two sources of truth can temporarily differ:

```text
Persistence Context of Session A        Committed Database
┌──────────────────────────────┐        ┌──────────────────────────────┐
│ Product#101                  │        │ products.id = 101            │
│ price = 120000.00            │        │ price = 135000.00            │
│ version = 3                  │        │ version = 4                  │
└──────────────────────────────┘        └──────────────────────────────┘
             │                                      ▲
             │ previously loaded entity             │
             └── Does not auto-sync immediately ────┘
```

This is the topic of this lesson: **the data of a managed entity in Hibernate can differ from data just modified outside the tracking path of that Persistence Context itself**.

After this lesson, you will understand:

- Why a Session keeps an old object even though the database row changed.
- Which sources of change cause the Persistence Context not to be automatically updated.
- The difference between `flush()`, `refresh()`, `clear()`, and `detach()`.
- Why an HQL query returning entities can see old data, while a scalar query can see new database values.
- How transaction isolation, `@Version` optimistic locking, and caches affect this scenario.
- How to design units of work and APIs to avoid stale reads or accidentally overwriting fresh data.

> Examples use modern Hibernate ORM with `jakarta.persistence.*` and `org.hibernate.Session`. Exact behavior regarding isolation, flush mode, bulk DML, cache, and JDBC drivers depends on the deployment environment; examples state assumptions where needed.

## 2. The Persistence Context Manages Objects, Not a Real-Time Synchronized Copy of the Database

A Hibernate `Session` contains a Persistence Context, usually with a lifecycle tied to a unit of work or transaction. When Hibernate loads an entity, it keeps a managed instance along with the state required to track changes.

Example:

```java
Product first = session.find(Product.class, 101L);
Product second = session.find(Product.class, 101L);

System.out.println(first == second); // Typically true.
```

Both Java variables point to the same managed instance because Hibernate maintains an **identity map**: within a Persistence Context, a key consisting of entity type and identifier corresponds to one managed entity.

### Why Does Hibernate Do This?

The identity map brings several benefits:

1. **Identity guarantee:** the same row does not appear as two different managed objects with conflicting states within the same context.
2. **Reducing repeated queries:** multiple fetches of the same entity can reuse the existing object.
3. **Dirty checking:** Hibernate knows which managed state changed in order to write it to the database on flush.
4. **Relationship management:** associations pointing to the same entity can share a managed instance.
5. **Unit-of-work coordination:** related operations in one Session form a consistent object model within the context scope.

However, the identity map has an important consequence: **Hibernate does not continuously monitor every change happening outside the Session to mutate fields on managed objects**.

### First-Level Cache Differs from Second-Level Cache

| Type | Scope | Characteristics |
|---|---|---|
| **First-level cache / Persistence Context** | One `Session`/`EntityManager` | Always core to managing managed entities; same ID typically returns the same instance |
| **Second-level cache** | Usually at the `SessionFactory` level, if configured | Caches entity/collection data across Sessions by region and consistency strategy |
| **Query cache** | If enabled and query is eligible | Caches query identifier/value results per Hibernate mechanism |
| **Database buffer cache** | Database | Caches data/index pages; does not mean managed Java entities are updated |

**Disabling the second-level cache does not solve objects already sitting in the first-level cache.** Even when Hibernate has neither L2 cache nor query cache enabled, an entity already loaded into a Session can still be stale relative to the database.

## 3. Which Changes Lie Outside the Session's Tracking Path?

Hibernate primarily knows about changes made **to the managed entities** of that Persistence Context itself. Many other changes do not go through the dirty checking mechanism of loaded objects.

| Source of Change | Example | Why Can the Managed Entity Be Stale? |
|---|---|---|
| **Another session/transaction** | Request B edits price and commits | Session A is not notified to mutate values of `Product#101` |
| **Direct JDBC** | `PreparedStatement UPDATE products ...` | SQL modifies the row while skipping updating Hibernate's managed object |
| **Native SQL DML** | `createNativeMutationQuery("update ...")` | Modifies database directly without altering fields already in the Persistence Context |
| **JPQL/HQL bulk UPDATE/DELETE** | `update Product p set p.price = ...` | Bulk DML operates at the database level without per-instance dirty checking |
| **Stored procedure/trigger** | Trigger updates a computed value | Database may alter columns without reloading the held entity |
| **External tools** | Import job, admin SQL, ETL | Hibernate Session does not own that operation |
| **Read replica/other caching** | Data from a replica or application cache | Results are also affected by replication lag and cache policy |

It is important to distinguish **"outside the Session" in the sense of another unit of work** from **"outside the managed-entity mechanism" even while using the same Session's connection**. Both can leave managed state out of sync with the current values a SQL query reads.

## 4. Entity Used in the Examples

Suppose a retail system has a `products` table:

```sql
CREATE TABLE products (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    sku VARCHAR(50) NOT NULL UNIQUE,
    name VARCHAR(120) NOT NULL,
    price NUMERIC(14, 2) NOT NULL,
    stock_quantity INTEGER NOT NULL,
    version BIGINT NOT NULL
);
```

This is illustrative PostgreSQL DDL; ID generation, version, and migrations must be designed consistently with the actual environment.

Entity:

```java
package com.example.inventory;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import java.math.BigDecimal;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "sku", nullable = false, unique = true, length = 50)
    private String sku;

    @Column(name = "name", nullable = false, length = 120)
    private String name;

    @Column(name = "price", nullable = false, precision = 14, scale = 2)
    private BigDecimal price;

    @Column(name = "stock_quantity", nullable = false)
    private int stockQuantity;

    @Version
    @Column(name = "version", nullable = false)
    private long version;

    protected Product() {}

    public Product(
            String sku,
            String name,
            BigDecimal price,
            int stockQuantity) {
        this.sku = sku;
        this.name = name;
        this.price = price;
        this.stockQuantity = stockQuantity;
    }

    public Long getId() { return id; }
    public String getName() { return name; }
    public BigDecimal getPrice() { return price; }
    public int getStockQuantity() { return stockQuantity; }
    public long getVersion() { return version; }

    public void changePrice(BigDecimal newPrice) {
        if (newPrice == null || newPrice.signum() < 0) {
            throw new IllegalArgumentException("Invalid price");
        }
        this.price = newPrice;
    }

    public void rename(String newName) {
        this.name = newName;
    }
}
```

`@Version` is used to illustrate optimistic locking later. It does not cause an entity to auto-refresh when the database row changes. Examples assume a product is already saved with ID `101`.

## 5. Case 1: Two Sessions Accessing the Same Product

Suppose Session A loads `Product#101` when the price is 120,000. Session B updates the price to 135,000 and commits. Then Session A requests the entity again with `find()`.

```java
import org.hibernate.Session;
import org.hibernate.SessionFactory;
import org.hibernate.Transaction;
import java.math.BigDecimal;

try (Session sessionA = sessionFactory.openSession();
     Session sessionB = sessionFactory.openSession()) {

    Transaction txA = sessionA.beginTransaction();
    try {
        Product productA = sessionA.find(Product.class, 101L);
        System.out.println(productA.getPrice()); // 120000.00

        Transaction txB = sessionB.beginTransaction();
        try {
            Product productB = sessionB.find(Product.class, 101L);
            productB.changePrice(new BigDecimal("135000.00"));
            txB.commit();
        } catch (RuntimeException ex) {
            if (txB.isActive()) {
                txB.rollback();
            }
            throw ex;
        }

        Product againA = sessionA.find(Product.class, 101L);
        System.out.println(productA == againA); // true

        // Data in A's managed entity has not auto-updated.
        System.out.println(againA.getPrice()); // May still be 120000.00

        txA.commit();
    } catch (RuntimeException ex) {
        if (txA.isActive()) {
            txA.rollback();
        }
        throw ex;
    }
}
```

This example assumes transaction B can commit and no other lock/conflict blocks the update. When `find()` in Session A is called again, Hibernate already holds the Product instance in the Persistence Context, so it typically returns that exact instance.

### What Happens at Each Point?

```mermaid
sequenceDiagram
    participant A as Session A
    participant DB as Database
    participant B as Session B
    A->>DB: SELECT Product#101
    DB-->>A: price=120000, version=3
    Note over A: Managed Product#101 is retained
    B->>DB: SELECT Product#101
    DB-->>B: price=120000, version=3
    B->>DB: UPDATE price=135000, version=4
    B->>DB: COMMIT
    A->>A: find(Product#101)
    Note over A: Identity map returns old object
    A-->>A: price=120000, version=3
```

In the example, the new database version is `4` because Session B modified a managed entity with `@Version` using optimistic locking. Session A may still retain `version=3` in the loaded object.

**Note on transaction isolation:** even if Session A actively re-queries SQL, whether it sees B's commit also depends on the isolation level. For instance, `READ COMMITTED` can typically see B's commit on subsequent read statements; `REPEATABLE READ` or snapshot isolation may continue seeing the old snapshot within the same transaction. That is a **different issue from the first-level cache**, even though the outcome looks like "reading stale data".

## 6. Case 2: Native SQL or JDBC Modifies the Row Inside the Same Session

A Session can directly use the JDBC connection to run an `UPDATE`. The database is updated, yet the managed Product object still holds its prior state because the SQL did not go through entity setters/dirty checking.

Example using `Session.doWork(...)`:

```java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();
    try {
        Product product = session.find(Product.class, 101L);
        System.out.println(product.getPrice()); // 120000.00

        session.doWork(connection -> {
            try (var statement = connection.prepareStatement(
                    "UPDATE products SET price = ? WHERE id = ?")) {
                statement.setBigDecimal(
                    1, new BigDecimal("135000.00")
                );
                statement.setLong(2, 101L);
                statement.executeUpdate();
            }
        });

        // In the same transaction, JDBC can read the changed row.
        // But the managed object is not automatically modified:
        System.out.println(product.getPrice()); // Still 120000.00

        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
}
```

`Session.doWork` runs JDBC on the connection managed by Hibernate, suitable for illustrating native JDBC. Do not close the connection yourself inside the callback because ownership belongs to Hibernate/the transaction manager.

In this situation, the current transaction itself modified the row; thus you do not even need to wait for a transaction B to commit for the discrepancy to appear. **Data in the managed object remains stale because Hibernate does not know it needs to reassign the field.**

### Native SQL Has the Same Issue

```java
Product product = session.find(Product.class, 101L);

session.createNativeMutationQuery(
    "UPDATE products SET price = :price WHERE id = :id"
)
.setParameter("price", new BigDecimal("135000.00"))
.setParameter("id", 101L)
.executeUpdate();

System.out.println(product.getPrice()); // May still be 120000.00
```

`createNativeMutationQuery(...)` is a Hibernate ORM 6.x API. When working through a standard `EntityManager`, you can use `createNativeQuery(...).executeUpdate()` inside a transaction.

Even if Hibernate **knows which table a native mutation affects** for auto-flush or cache invalidation where applicable, that does not mean every related managed entity gets reloaded.

## 7. Case 3: JPQL/HQL Bulk UPDATE and DELETE Bypass Managed Instances

JPQL/HQL allows updating many records directly with a single bulk DML statement.

```java
Product product = session.find(Product.class, 101L);

int changed = session.createMutationQuery(
    "update Product p " +
    "set p.price = :newPrice " +
    "where p.id = :id"
)
.setParameter("newPrice", new BigDecimal("135000.00"))
.setParameter("id", 101L)
.executeUpdate();

System.out.println("Affected rows: " + changed);
System.out.println(product.getPrice()); // Managed price may still be old.
```

**Bulk DML differs from dirty checking a managed entity**:

- It updates the database via a query, rather than invoking setters on each managed Java object.
- It may execute as one or more SQL statements, depending on mutation kind, inheritance, and dialect.
- It does not automatically replace `product.price` in already-loaded entity instances.
- Normal entity-level callbacks/logic should not be assumed to run for each row touched by bulk UPDATE/DELETE.
- **Standard JPA bulk update does not automatically increment `@Version`** via the same mechanism as editing a managed entity; you must design versioning/concurrency separately if needed.

### After Bulk DELETE, a Managed Entity Can Still Remain in Context

```java
Product product = session.find(Product.class, 101L);

session.createMutationQuery(
    "delete from Product p where p.id = :id"
)
.setParameter("id", 101L)
.executeUpdate();

// The Java object and 'product' reference still exist.
System.out.println(session.contains(product)); // May still be true.
```

Although the database row was deleted, Hibernate is not required to mark already-loaded instances as `removed` due to bulk DML. Accessing the old object does not cause the database to recreate the row, yet subsequent operations in the Session can hit errors or violate business assumptions.

Therefore, after bulk UPDATE/DELETE, if you intend to keep working with affected entities, you need to **actively manage Persistence Context state**.

## 8. Is a Fresh HQL Query Guaranteed to Return Fresh Values?

The answer depends on the **result type** and the state of the context.

### Query Returning Entities

```java
Product old = session.find(Product.class, 101L);

// Suppose a JDBC/native/bulk UPDATE changed price in the database.
Product viaQuery = session.createQuery(
    "from Product p where p.id = :id",
    Product.class
)
.setParameter("id", 101L)
.getSingleResult();

System.out.println(viaQuery == old); // Typically true.
```

Even though Hibernate may have executed the `SELECT` statement, when mapping the row to an already-managed entity ID, Hibernate typically **reuses the managed instance**. Do not treat running an entity-returning HQL query as an implicit refresh.

### Scalar/Projection Query

```java
BigDecimal dbPrice = session.createQuery(
    "select p.price from Product p where p.id = :id",
    BigDecimal.class
)
.setParameter("id", 101L)
.getSingleResult();
```

With a scalar query that actually executes against the database, the result can reflect the value currently visible to the transaction **even when `old.getPrice()` is still stale**. However, this does not guarantee the newest data in every scenario: transaction isolation, auto-flush, query cache, and read replicas can still affect it.

### Special Hazard: Filtering by New State While the Object Holds Old State

For example, the database has `price=135000` after an UPDATE and you query:

```java
List<Product> matches = session.createQuery(
    "from Product p where p.price >= :minPrice",
    Product.class
)
.setParameter("minPrice", new BigDecimal("130000.00"))
.getResultList();
```

SQL may **select the right row** because the database price satisfies the condition, yet the corresponding Java object in the Persistence Context can still hold `price=120000`. In that case:

```text
Row satisfies WHERE price >= 130000 in database
             ↓
Hibernate returns existing managed Product#101
             ↓
Product#getPrice() can still be 120000
```

This is why you cannot deduce **"the query executed SQL" = "all properties of loaded entities were overwritten with fresh SQL data"**.

## 9. `refresh()`: Reloading Database State into a Managed Entity

To instruct Hibernate to re-read the state of **a specific managed entity**, use:

```java
session.refresh(product);
```

or Jakarta Persistence:

```java
entityManager.refresh(product);
```

Example:

```java
Product product = session.find(Product.class, 101L);
System.out.println(product.getPrice()); // 120000.00

// Suppose the database changed the price and the current transaction sees the new version.
session.refresh(product);

System.out.println(product.getPrice()); // Can be 135000.00
```

`refresh()` asks Hibernate to reload data from the database to update the state of a managed entity. It is useful when data changed outside the Persistence Context's management path, such as by a stored procedure, trigger, or another transaction.

### Conditions and Limitations

1. **The entity must be managed** in the appropriate Persistence Context. Refreshing a transient or detached object is generally invalid.
2. **Transaction isolation still applies**: if the transaction sees an old snapshot, refreshing cannot arbitrarily bypass that snapshot.
3. **Unsaved changes on the same entity can be lost** because refresh overwrites the object's state with the result read from the database.
4. **Refresh is not commit**, does not sync all entities in the Session, and does not resolve all types of caches outside Hibernate.
5. If the row no longer exists, refreshing may throw an exception depending on provider and circumstances, rather than creating a new entity.

### Important Warning: `refresh` Can Overwrite Pending Changes

```java
Product product = session.find(Product.class, 101L);
product.rename("Unsaved temp name");

session.refresh(product);

// The temp name may be replaced by the database name.
```

If you intentionally renamed a product and then refreshed to see a new price, Hibernate has no obligation to "refresh only the price while preserving all other edits". Design explicitly:

- Should **unsaved edits be discarded**?
- Can valid edits be completed via `flush()` or committed before refreshing?
- Should the fresh read be separated into another transaction/Session?
- Is conflict detection via `@Version` needed instead of silently refreshing?

Do not call `refresh()` out of habit after every query, as it issues extra SQL and risks losing in-progress state.

## 10. `clear()`, `detach()`, `evict()`: Dropping Managed State to Re-read Later

Another group of solutions is **removing the entity from the Persistence Context**, then querying again. At that point Hibernate no longer has the old instance to return directly from the first-level cache.

### 10.1. `clear()`: Clearing the Entire Context

```java
session.clear();
Product fresh = session.find(Product.class, 101L);
```

`clear()` detaches **all** managed entities of the Session and discards pending unsynchronized changes that have not been flushed. The subsequent `find()` can execute fresh SQL, though it remains subject to transaction isolation and second-level cache if configured.

**Do not arbitrarily call `clear()` in the middle of a transaction with multiple unflushed operations.** You could lose Java changes that the application expected to be saved at commit.

### 10.2. `detach()`: Removing One Entity

```java
session.detach(product);

Product reloaded = session.find(Product.class, 101L);
```

`detach(product)` removes only the specified object from the context, subject to cascade detach rules if any. The old `product` object still exists in Java but is no longer managed. `reloaded` is a different managed instance, if loaded successfully.

Do not continue modifying the detached `product` assuming Hibernate will write it. To update, operate on the newly managed entity or use `merge()` per appropriate rules.

### 10.3. `evict()`: Hibernate API for Detaching

```java
session.evict(product);
```

`Session.evict(...)` is a Hibernate API; in standard JPA, `EntityManager.detach(...)` expresses a similar intent. Both relate to the current Session's Persistence Context, **not deleting database rows**.

### Comparison Table

| Operation | Affected Target | Actively Reloads New Database Values? | Notes |
|---|---|---|---|
| `refresh(product)` | Specified managed entity | **Yes**, per data visible to transaction | Can overwrite local changes |
| `detach(product)` | One entity | No, must re-query | Old object becomes detached |
| `evict(product)` | One entity | No, must re-query | Hibernate-specific API |
| `clear()` | All entities in context | No, must re-query | Can lose unflushed pending changes |
| Close Session, open new Session | Entire unit of work | Not automatic, new query can read new state | Requires appropriate transaction/caching/isolation |

If the goal is just to fetch the latest price of one product, `refresh(product)` or an explicit projection query is usually easier to control than `clear()`ing the entire Session. If the goal is to drop stale managed state after a very large bulk update, `clear()` can make sense **after handling pending changes**.

## 11. `flush()` Only Pushes Changes Out, It Does Not Pull New Changes In

This is the most important distinction between the two operations:

```text
flush()
   Persistence Context  ───►  Database
   Synchronizes pending INSERT/UPDATE/DELETE

refresh(entity)
   Persistence Context  ◄───  Database
   Reloads state returned by the database
```

### Example Not to Confuse

```java
Product product = session.find(Product.class, 101L);

// Another process already changed price in the database.
session.flush();

// flush does not mean product.price was re-read.
System.out.println(product.getPrice());
```

If the Session has no changes needing to be written, `flush()` may issue no DML at all. It does not automatically run `SELECT` to update all managed entities.

Conversely, when using bulk update within the same unit of work and needing to re-read:

```java
session.flush(); // Synchronize pending managed changes.

int affected = session.createMutationQuery(
    "update Product p " +
    "set p.price = :price where p.id = :id"
)
.setParameter("price", new BigDecimal("135000.00"))
.setParameter("id", 101L)
.executeUpdate();

session.clear(); // Intentionally drop potentially stale managed state.

Product newView = session.find(Product.class, 101L);
```

This is a **frequently useful** sequence when you know clearly which rows the bulk DML just updated. It does not replace transaction management, versioning, caching, or business constraints, and you must account for `clear()` detaching every entity.

### Flush Mode Is Also Not a Refresh Mode

Hibernate has flush modes like `AUTO`, `COMMIT`, and `MANUAL` with specific semantics. They affect **when Hibernate synchronizes pending DML**, not that managed entities will auto-reload after the database changes outside the ORM.

## 12. Transaction Isolation: Still Seeing Stale Data Even After Refresh?

A stale managed entity is not the only reason a user "doesn't see the update". When reading the database, **transaction isolation** determines which data the transaction is allowed to observe.

### READ COMMITTED

In many databases under `READ COMMITTED`, each statement can read changes committed by other transactions **before the statement started**.

Example:

```text
T1 / Session A: SELECT price => 120000
T2 / Session B: UPDATE price=135000; COMMIT
T1 / Session A: runs new SELECT => may see 135000
```

However, if `Session A` still holds managed `Product#101`, calling `session.find(...)` a second time might not run a new `SELECT`. You must **distinguish what data the transaction can see** from **whether Hibernate actually reloads the data**.

### REPEATABLE READ or Snapshot Isolation

In a transaction using a stable snapshot, even a fresh query after T2 commits may continue seeing state from the earlier snapshot:

```text
T1: open transaction + read snapshot price=120000
T2: change price=135000 + COMMIT
T1: SELECT again in the same transaction
    => may still see price=120000 per isolation
```

In this situation, `refresh()` **is not guaranteed to return 135000** because the database may still serve the old snapshot to the open transaction.

### Other Scenarios

- **Transaction B has not committed yet:** under standard isolation, transaction A does not see B's uncommitted changes.
- **Reading from a read replica:** data can lag behind the primary due to replication lag, even in a new Session.
- **Read-only snapshot/reporting transaction:** the system may intentionally favor consistent point-in-time results over the very latest data.
- **Cache outside the database:** an application or service may return a stale snapshot due to TTL, invalidation, or asynchronous updates.

Therefore, before choosing `refresh()`, ask: **which database is being queried, what isolation level is the transaction in, and has the new value been committed/made visible yet?**

## 13. `@Version` Helps Detect Overwrites, Not Auto-Update Entities

When two Sessions edit the same row, the question is not just "who sees the new value?" but also **who is allowed to overwrite someone else's value?**

JPA provides **optimistic locking** via `@Version`:

```java
@Version
@Column(name = "version", nullable = false)
private long version;
```

Suppose:

```text
Initially: Product#101 price=120000, version=3

Session A loads version=3
Session B loads version=3

Session B changes price=135000
Session B flushes/commits successfully -> database version=4

Session A changes name, attempts to flush with version=3
=> May hit an optimistic lock conflict because version no longer matches
```

Hibernate typically executes a conditional SQL update on version, semantically equivalent to:

```sql
UPDATE products
SET name = ?, version = 4
WHERE id = 101 AND version = 3;
```

If the number of updated rows does not match expectations because the version changed, the ORM can throw an optimistic locking exception instead of silently overwriting.

### `@Version` Does Not Automatically Solve Stale Price Reads

After B commits, `productA.getPrice()` can still be 120000. `@Version` helps **detect conflicts when writing** via the version, rather than guaranteeing every managed entity automatically switches to the new value after B's commit.

### Bulk DML and Out-of-ORM SQL Can Bypass Version

This is a risk:

```java
session.createMutationQuery(
    "update Product p set p.price = :price where p.id = :id"
)
.setParameter("price", new BigDecimal("135000.00"))
.setParameter("id", 101L)
.executeUpdate();
```

Such a bulk JPQL/HQL update **does not by default increment version via standard entity dirty checking**. If direct SQL or a stored procedure changes data without updating version, another Session might fail to detect a conflict relying solely on `@Version`.

With a numeric version, an intentional bulk update design can increment version in the same SQL statement:

```java
session.createMutationQuery(
    "update Product p " +
    "set p.price = :price, " +
    "    p.version = p.version + 1 " +
    "where p.id = :id"
)
.setParameter("price", new BigDecimal("135000.00"))
.setParameter("id", 101L)
.executeUpdate();
```

In practice, you must also check the **version predicate**, concurrency policy, mapping, version type, and affected row count; incrementing version in a bulk command does not automatically create complete optimistic locking across all write paths.

### When an Optimistic Locking Exception Occurs

Typically the application must roll back the failed transaction rather than continuing as if nothing happened. Afterward, it can:

1. Load the new state in a new transaction/context.
2. Notify the user of the conflict.
3. Allow the user to inspect, merge, or reapply changes if business rules fit.
4. Auto-retry only when the operation is idempotent and the conflict policy is clear.

Calling `refresh()` to silently discard old data before saving can **mask conflicts** and lose the user's editing intent.

## 14. Database Triggers and Values Generated Outside Hibernate

A database can modify columns via:

- `DEFAULT` on insert.
- `BEFORE INSERT` or `AFTER UPDATE` triggers.
- Computed/generated columns.
- Stored procedures.
- Maintenance jobs or data migrations.

For example, a table with `updated_at` updated by a trigger:

```sql
UPDATE products
SET price = 135000.00
WHERE id = 101;

-- Trigger may modify updated_at within the same statement/transaction.
```

If Hibernate loaded `Product` before the trigger ran, the Java `updatedAt` value may be stale. When mapping **database-generated** columns, you can consider Hibernate-specific features supporting generated values, if the version/dialect is suitable. Or refresh intentionally after SQL has run and within a transaction that can observe the required value.

**Do not assume every trigger makes Hibernate auto-update every managed field.** A column being written in the database is different from Hibernate executing a SELECT to bring the new value back into the object.

## 15. Second-Level Cache, Query Cache, and Stale State Across Sessions

The first-level cache is the focus of this lesson, yet real systems also have shared caches.

### Second-Level Cache

Hibernate can cache entity state across Sessions when an entity cache and region are configured properly. This avoids SQL on later reads, but introduces **cache invalidation** when the database is modified outside Hibernate.

For instance, a SQL tool modifies the `products` table without going through Hibernate. When a new Session loads `Product#101`, it **may** receive a stale value from the second-level cache if the cache is enabled and not properly invalidated.

Depending on API/version, the application can explicitly evict the entity cache:

```java
sessionFactory.getCache()
    .evictEntityData(Product.class, 101L);
```

However, evicting L2 cache **does not update the Product object already managed in Session A**. To update that instance, you still need refresh or a fresh read context as appropriate.

### Query Cache

The query cache can store lists of identifiers or query result data per Hibernate mechanisms. If used, examine invalidation policy, query spaces, and write operations that bypass the ORM.

### Questions to Distinguish Caches

| Symptom | Suspect to Examine |
|---|---|
| Second `find()` in the same Session still has old price | First-level cache / managed instance |
| New Session still reads old data despite new transaction | L2/query cache, replica, transaction isolation, different DB |
| Native SQL changed data, yet managed object did not change | DML bypassed Persistence Context |
| Still stale after refresh | Isolation/snapshot, target DB, commit, or cache configuration |
| Entity query after bulk UPDATE sees old fields | Identity map holds loaded entity |

Do not solve everything by **disabling caches**, because beyond performance, it cannot fix causes like isolation or bulk DML bypassing managed state.

## 16. Safe Workflows After Bulk UPDATE or Direct SQL

Suppose you need to increase prices by 5% for a large category. Bulk update fits performance-wise, but you must decide what the application does afterward with already-loaded entities.

### Option A: End the Unit of Work After Bulk DML

```java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();
    try {
        session.createMutationQuery(
            "update Product p " +
            "set p.price = p.price * :multiplier " +
            "where p.id in :ids"
        )
        .setParameter("multiplier", new BigDecimal("1.05"))
        .setParameterList("ids", productIds)
        .executeUpdate();

        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
}
// Open another Session when needing to load state after bulk DML.
```

The Hibernate 6.x code example uses `setParameterList` on a query supporting list parameters. Production code must handle empty ID lists, database IN-list size limits, rounding policy, versioning, and transaction implementation.

Advantage: avoids prolonging a Persistence Context containing many entities rendered stale by bulk updates.

### Option B: Flush Then Clear Intentionally

```java
session.flush(); // Write pending state from managed entities.

session.createMutationQuery(
    "update Product p set p.stockQuantity = 0 " +
    "where p.id in :ids"
)
.setParameterList("ids", productIds)
.executeUpdate();

session.clear(); // Discard stale managed state.
```

This option fits when you must continue with the same Session yet re-read rows just modified by bulk update. It has two important conditions:

- Pending changes before `clear()` must be handled properly; otherwise they are lost.
- After `clear()`, **all old entities are detached**, even entities unrelated to the bulk DML statement.

### Option C: Refresh a Few Specific Entities

If only one or a few managed objects are affected, and you do not want to detach everything:

```java
Product product = session.find(Product.class, 101L);

session.createMutationQuery(
    "update Product p set p.stockQuantity = :stock " +
    "where p.id = :id"
)
.setParameter("stock", 15)
.setParameter("id", 101L)
.executeUpdate();

session.refresh(product);
```

Inside a transaction that can observe the updated result, `refresh` helps re-sync the object. However, it can overwrite unsaved local changes on that entity; ensure there is no edited data needing preservation.

### Option D: Query Only a Projection

If you only need an updated number on a dashboard, you can avoid managing full entities and query just the needed value:

```java
Integer currentStock = session.createQuery(
    "select p.stockQuantity from Product p where p.id = :id",
    Integer.class
)
.setParameter("id", 101L)
.getSingleResult();
```

This option reduces dependence on managed entity state, though it does not by itself resolve isolation or caching and does not replace a concurrent update policy.

## 17. Short Session Design Shrinks the Stale Data Window

A `Session` that lives too long can hold many managed entities for an extended time. As other requests or workers continuously update the database, those objects increasingly risk no longer reflecting values visible to new transactions.

Typical pattern for web applications:

```text
HTTP request / application operation
          ↓
Open appropriate transaction + Persistence Context
          ↓
Load entities, validate business rules, apply changes
          ↓
Flush/commit (or rollback on error)
          ↓
End Session / context
          ↓
Return DTO to caller
```

Notes:

- Do not share one `Session` across multiple concurrent threads/requests; Hibernate Session is not thread-safe.
- Do not hold managed entities as a long-lived application cache.
- Do not call `find()` endlessly in a long Session to "poll" the newest database state.
- For continuously updating screens, run fresh queries/transactions or a dedicated push/event mechanism with explicit versions/checkpoints.
- When using Open Session in View (OSIV), keeping the Session alive through the view layer does not turn entities into live objects; it can cause extra lazy SQL and extend the scope of managed data.

**Short Sessions reduce stale state risk, but do not replace transaction isolation, cache invalidation, version checks, or replica synchronization mechanisms.**

## 18. Spring Data JPA Example: Bulk Update and Clearing the Persistence Context

In a Spring application, a repository can use `@Modifying` with a JPQL bulk update:

```java
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.math.BigDecimal;

public interface ProductRepository
        extends JpaRepository<Product, Long> {

    @Modifying(
        flushAutomatically = true,
        clearAutomatically = true
    )
    @Query(
        "update Product p " +
        "set p.price = :price " +
        "where p.id = :id"
    )
    int updatePrice(
        @Param("id") long id,
        @Param("price") BigDecimal price
    );
}
```

Here:

- `flushAutomatically = true` directs Spring Data JPA to flush the Persistence Context before the mutation query.
- `clearAutomatically = true` directs Spring Data JPA to clear the context after the query runs.
- The method returns the affected row count; this is **not an auto-updated managed Product**.

### Usage in a Service Transaction

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductPriceService {

    private final ProductRepository repository;

    public ProductPriceService(ProductRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void setPrice(long id, BigDecimal price) {
        int rows = repository.updatePrice(id, price);
        if (rows != 1) {
            throw new IllegalArgumentException(
                "Expected one product, affected: " + rows
            );
        }
    }
}
```

**Caution:** `clearAutomatically` detaches **every managed entity** in the current EntityManager, not just the updated Product. In a transaction with multiple entities being edited, this flag can cause unexpected behavior without `flushAutomatically` or if code continues using old references as though they were still managed.

Furthermore, bulk JPQL still **does not automatically apply `@Version` and lifecycle callbacks like updating a managed entity**. If business logic needs optimistic locking, design the update statement or another mechanism with an appropriate version condition.

## 19. Common Misconceptions

### "Hibernate always reads the latest database whenever `find()` is called"

No. Within the same Persistence Context, an already managed entity can be returned directly from the identity map. To re-read, choose the appropriate refresh/clear/detach/new context.

### "Committed in Session B means Session A automatically updates its fields"

No. Committing elsewhere does not instantaneously mutate managed Java objects in Session A.

### "An HQL query selecting entities always reloads all fields"

No. Hibernate may run SQL yet still reuse the managed instance by ID. Scalar queries and entity queries have different semantics.

### "`flush()` fixes stale data caused by another transaction"

No. Flush primarily sends pending changes **from** the Persistence Context **to** the database, rather than pulling back external changes.

### "`refresh()` is guaranteed to read the latest commit"

Not if the current transaction still sees an old snapshot, an update hasn't committed yet, or the query reads from a lagging data source. Refresh obeys transaction data visibility.

### "`clear()` only clears cache so it is harmless"

No. Clear detaches all entities, can discard unflushed changes, and leaves old Java references unmanaged.

### "`@Version` automatically detects every JDBC UPDATE"

Not if the external SQL does not update version or has no matching conflict control. `@Version` is useful for managed-entity update flows but does not replace controlling all write paths.

### "Turning off the second-level cache prevents stale data"

No. The first-level cache is part of every Persistence Context; turning off L2 does not remove already-loaded managed instances.

### "Bulk DELETE makes the old object vanish from Java"

No. The Java reference still exists, and the Persistence Context may keep the old entity until refreshed/detached/cleared or the context ends.

### "Opening a new Session always immediately reads fresh data"

Not always true because transaction isolation, second-level/query cache, replica lag, or uncommitted writes in another data source can still produce stale results.

## 20. Diagnosing "Database Changed, Entity Did Not"

Check in order:

1. **Has the new value committed?** Did the `UPDATE` roll back, is the transaction still open, or are you reading a different database?
2. **Was the entity loaded before the update?** If so, does the current Session hold a managed instance with that ID?
3. **Which path did the UPDATE take?** Managed entity in the same Session, JDBC/native SQL, bulk HQL, trigger, or another Session?
4. **Did a re-read SQL actually run?** `find()` can return from the first-level cache; HQL entity queries can also reuse instances.
5. **What is the transaction isolation?** Under snapshot/repeatable read, a new SELECT can still see the old snapshot.
6. **Is L2/query cache enabled?** If a new Session still reads old data, inspect cache layers and invalidation.
7. **Is the application reading primary or replica?** A replica may not have caught up with primary commits.
8. **Is `@Version` updated on out-of-ORM writes?** If not, optimistic locking may miss conflicts.
9. **Are there pending local changes?** Refresh/clear can discard unsaved edits.
10. **Which strategy is needed?** Refresh one entity, intentional clear, new unit of work, projection query, or version-based conflict detection.

### Logging for Investigation

With a Spring Boot-style configuration, you can temporarily enable:

```properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

Observing SQL helps answer "was a new SELECT issued?" and "when was UPDATE sent?". However, **SQL running is still not enough to prove the managed entity's data was overwritten**, and bind parameter logs can contain sensitive info. Only enable verbose logging in controlled environments.

## 21. Lab Exercise: Observing First-Level Cache and Intentional Refresh

Assume `Product#101` has already been created with price 120,000 and `@Version` enabled.

### Part A — Two Sessions

1. Open Session A, load Product and keep the reference.
2. Open Session B, load the same Product, change price to 135,000, and commit.
3. In Session A, call `find(Product.class, 101L)` again.
4. Compare `==` between the first and second object; observe the held price.
5. If isolation permits, call `refresh(product)` in Session A and observe the difference.

Takeaway: **Session A does not automatically update objects just because Session B committed.**

### Part B — Bulk HQL in the Same Session

1. Open a transaction, load Product via `find()`.
2. Use bulk HQL `update Product p set p.price = ...`.
3. Print `product.getPrice()` right after `executeUpdate()`.
4. Query scalar `select p.price`; compare with the price in the object.
5. Call `refresh(product)` (when no pending local changes need preserving) and read again.

Takeaway: **bulk DML changes the database without updating managed objects row by row.**

### Part C — `clear` and Detached

```java
Product original = session.find(Product.class, 101L);

session.clear();

System.out.println(session.contains(original)); // false

Product loadedAgain = session.find(Product.class, 101L);
System.out.println(original == loadedAgain); // Typically false.
```

Try modifying `original` after clear and committing; verify why Hibernate does not auto-save changes on a detached instance. Then modify `loadedAgain` inside an appropriate transaction to observe dirty checking.

### Part D — Optimistic Locking

1. Session A and B both load Product at version 3.
2. Session B updates price and commits, version becomes 4.
3. Session A changes name on the version 3 entity and tries to commit.
4. Observe the optimistic locking conflict if the version is properly protected.
5. Separately test a bulk/native update path **that does not increment version** and analyze why there is a risk of missing conflicts.

### Self-Check Questions

1. Why might a second `session.find()` call not run SQL?
2. Does `@Version` cause the old price in an entity to automatically change to the newly committed price?
3. After a native SQL UPDATE in the same transaction, why can `product.getPrice()` still be stale?
4. How do `flush()` and `refresh()` differ in data synchronization direction?
5. Why can `session.clear()` while pending changes remain cause data loss?
6. Under `REPEATABLE READ`, does refresh always see another transaction's commit?
7. Does query `select p.price` have the same semantics as query `select p`?
8. Does bulk UPDATE automatically increment version/invoke per-entity callbacks like dirty checking?
9. Does disabling second-level cache eliminate the first-level cache?
10. When should you end a Session to open a new context instead of repeatedly calling refresh?

**Hints:** (1) identity map; (2) no; (3) JDBC/native SQL bypasses managed state; (4) flush pushes DML, refresh loads from DB; (5) clear detaches and discards pending state; (6) no; (7) no; (8) not by default; (9) no; (10) when ending a unit of work and wanting to read fresh state with appropriate transactions/caches.

## 22. Design Principles to Remember

1. **The Persistence Context manages entity instances and an identity map, not an instantaneously synchronized database copy.**
2. **Within one Session, the same entity ID typically receives the same managed instance.** Therefore calling `find()` or querying entities again does not implicitly refresh.
3. **Changes from another Session, JDBC, native SQL, bulk HQL DML, triggers, or out-of-ORM tools can make database data differ from managed objects.**
4. **`flush()` sends pending changes to the database; `refresh()` reloads state for a managed entity.** The two operations do not replace each other.
5. **`clear()`, `detach()`, and `evict()` remove state from the Persistence Context**, yet do not automatically refresh old objects and can discard unflushed changes.
6. **Transaction isolation determines which data a SELECT is allowed to see.** Refresh cannot bypass snapshots/isolation or force another transaction to commit.
7. **`@Version` detects many forms of update conflict, not auto-syncing loaded values.** Write paths bypassing the ORM must have an appropriate versioning policy.
8. **Bulk UPDATE/DELETE requires an explicit Persistence Context management policy.** Do not keep using old managed entities as though they were updated alongside the SQL.
9. **First-level cache differs from second-level and query caches.** To fix stale data, identify the exact layer causing it.
10. **Design short units of work, clear transactions, and purposeful queries.** When fresh data is needed, use refresh/new context/projections per business semantics instead of assuming the ORM auto-fixes all managed objects.

The key thing to remember: **data newly updated in the database does not mean an already managed entity in a Session will automatically carry that new value**. When encountering discrepancies, check Persistence Context boundaries, write path, flush/commit timing, isolation level, and cache layers before deciding to reload or resolve conflicts.

### Official References

- [Hibernate ORM User Guide — Persistence Context](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#pc)
- [Hibernate ORM User Guide — Refresh entity state](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#pc-refresh)
- [Hibernate ORM User Guide — Flushing](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#flushing)
- [Hibernate ORM User Guide — Bulk mutation queries](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#batch-bulk)
- [Hibernate ORM User Guide — Caching](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#caching)
- [Hibernate ORM Javadocs — Session](https://docs.jboss.org/hibernate/orm/current/javadocs/org/hibernate/Session.html)
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/)
