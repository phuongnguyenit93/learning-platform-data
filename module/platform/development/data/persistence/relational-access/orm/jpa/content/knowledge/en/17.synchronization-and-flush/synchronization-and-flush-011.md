# Verifying Data After Synchronization Without Reading Only From the Old Context

## 1. The problem: re-reading an entity does not guarantee reading the database

In Jakarta Persistence (JPA), after calling `persist()`, modifying an attribute on a managed entity, or calling `flush()`, developers often want to verify that the data was saved accurately. An intuitive check is calling `EntityManager.find()` right afterward:

```java
Product product = em.find(Product.class, productId);
product.rename("Mechanical Keyboard");

em.flush();

Product check = em.find(Product.class, productId);
System.out.println(check.getName()); // "Mechanical Keyboard"
```

Seeing the new string **is not enough to conclude a fresh database read occurred**. Within the same persistence context, `find()` can return **the exact same managed instance** modified in memory. A second `SELECT` statement might not even be emitted.

This is the starting point for this lesson in the **Synchronization and Flush** chapter:

> **Synchronizing changes via `flush` and verifying data with a truly independent read are two different things.**

If you only ask the object already tracked by the context, you may merely be verifying **the value in Java memory**, rather than confirming that SQL executed, triggers applied, the transaction committed, or another client can read the result.

This lesson explains how to distinguish verification levels; how to use `refresh`, `clear`, `detach`, a new `EntityManager`, and direct SQL queries; plus limitations imposed by transaction isolation, caching, bulk queries, and database read mechanics.

## 2. Mental model: three layers of data

Consider three related layers of state:

```text
                 Java application
            +-------------------------+
            | Entity object in use    |
            | product.name = "New"    |
            +-----------+-------------+
                        |
                        | managed by EntityManager
                        v
            +-------------------------+
            |  Persistence context    |
            |  identity map / L1 cache|
            |  snapshots / dirty state|
            +-----------+-------------+
                        |
                        | flush => INSERT / UPDATE / DELETE
                        v
            +-------------------------+
            |       Database          |
            | row, FK, trigger,       |
            | default, constraint     |
            +-----------+-------------+
                        |
                        | commit => visible to other transactions
                        v
            +-------------------------+
            | Independent read after  |
            | commit (new context)    |
            +-------------------------+
```

Three statements can **differ in timing and outcome**:

1. **The entity object holds the new value**: a setter or Java operation ran.
2. **The database received SQL in the current transaction**: changes were flushed into database operations, yet may still be uncommitted.
3. **An independent post-commit transaction sees the new result**: the outcome is confirmed in the source database and readable per isolation/caching rules.

`flush()` mainly relates to statement 2. A `find()` on a managed entity in the same context can merely confirm statement 1. To verify statement 3, you need a **sufficiently independent transaction boundary and re-read**.

### 2.1. Persistence context as an identity map

Within a single persistence context, JPA maintains object identity for the same entity identity. Example:

```java
Product first = em.find(Product.class, 7L);
Product second = em.find(Product.class, 7L);

System.out.println(first == second); // true when entity is found.
```

Both variables can point to the exact same Java object. Even though the database has row `products.id = 7`, the second `find` generally needs no SELECT because the context already manages this instance.

`EntityManager.contains(first)` may return `true`, yet that only indicates the instance is managed—**it does not verify data committed**.

### 2.2. Flush is not state refresh

`em.flush()` asks the provider to synchronize pending operations to the database within the transaction. It **does not** refresh the entire entity graph from the database, does not clear the persistence context, and does not force subsequent `find` calls to re-query SQL.

Similarly, calling `em.flush()` after changing `name` does not prove that a column computed by a trigger is immediately reflected in every Java field.

### 2.3. Commit does not automatically clear the context in all configurations

With an open **application-managed EntityManager**, the persistence context can span multiple transactions. With a container/framework-managed **transaction-scoped persistence context**, the context is typically bound to the transaction; do not conflate the two models.

Therefore, even "committed and then called `find` on the same `EntityManager`" is not a universal recipe for verifying with a fresh context across all setups.

## 3. What does `flush()` accomplish?

### 3.1. Synchronizing pending changes

Operations that typically create pending work:

```java
em.persist(newProduct);          // New entity becomes managed.
managedProduct.changePrice(...); // Dirty checking for managed entity.
em.remove(oldProduct);           // Entity marked for deletion.
```

At flush, the provider can issue `INSERT`, `UPDATE`, `DELETE` per mapping metadata and related associations:

```java
em.flush();
```

Assuming no errors, those operations have been sent to the database within the active transaction per JPA semantics. **That does not mean the transaction committed**: rollback can still undo those changes.

### 3.2. Why can `flush` surface errors early?

Schema/constraint errors can surface when SQL is sent:

- `NOT NULL` column missing a value.
- Foreign key pointing to a nonexistent row.
- Unique constraint violated.
- Check constraint rejecting negative quantities or invalid values.
- Optimistic locking detecting a modified version.
- Database trigger or function throwing an error.

Yet a successful `flush` still **does not guarantee all commit conditions succeed**. Deferred constraints may only be checked at commit; serialization conflicts, commit-time checks, or connection errors can still arise afterward.

### 3.3. When does JPA auto-flush?

`FlushModeType.AUTO` is the common default. The provider must guarantee appropriate semantics for queries affected by pending changes; it may flush before a query. With `FlushModeType.COMMIT`, the effect of unflushed changes on pre-commit queries has limits and should not be used to infer all pending changes are synchronized.

Do not write tests assuming "a JPQL query will definitely flush right when I need it" if the goal is verifying synchronization operations. In tests, when you must control synchronization checkpoints, **call `em.flush()` explicitly**.

### 3.4. Example distinguishing flush and commit

```java
EntityTransaction tx = em.getTransaction();
tx.begin();

Product product = em.find(Product.class, 7L);
product.changePrice(new BigDecimal("159000.00"));

em.flush(); // SQL UPDATE may have run inside transaction.

System.out.println(em.contains(product)); // true.
System.out.println(product.getPrice());    // 159000.00

tx.rollback(); // Cancels uncommitted SQL UPDATE.
```

After rollback, the Java object may still hold the new price; do not expect it to automatically revert to the old price. To inspect the database after rollback, perform an appropriate read in a fresh context/transaction.

## 4. Baseline example: Product and database

We use the `Product` entity to focus on re-reading. Examples use Jakarta Persistence and `BigDecimal`, without coupling to a specific framework.

### 4.1. Entity

```java
package com.example.shop.domain;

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

    @Column(name = "sku", nullable = false, unique = true)
    private String sku;

    @Column(name = "name", nullable = false)
    private String name;

    @Column(name = "unit_price", nullable = false,
            precision = 14, scale = 2)
    private BigDecimal price;

    @Version
    @Column(name = "row_version", nullable = false)
    private long version;

    protected Product() {
    }

    public Product(String sku, String name, BigDecimal price) {
        this.sku = Objects.requireNonNull(sku);
        this.name = Objects.requireNonNull(name);
        changePrice(price);
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public long getVersion() {
        return version;
    }

    public void rename(String nextName) {
        this.name = Objects.requireNonNull(nextName);
    }

    public void changePrice(BigDecimal nextPrice) {
        if (nextPrice == null || nextPrice.signum() < 0) {
            throw new IllegalArgumentException("Price cannot be negative");
        }
        this.price = nextPrice;
    }
}
```

### 4.2. Corresponding schema

PostgreSQL example:

```sql
CREATE TABLE products (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    sku VARCHAR(255) NOT NULL UNIQUE,
    name VARCHAR(255) NOT NULL,
    unit_price NUMERIC(14, 2) NOT NULL
        CHECK (unit_price >= 0),
    row_version BIGINT NOT NULL
);
```

Suppose record `id = 7` has `name = 'Keyboard'` and `unit_price = 120000.00`. Desired rename command:

```sql
UPDATE products
SET name = 'Mechanical Keyboard',
    row_version = row_version + 1
WHERE id = 7
  AND row_version = :previousVersion;
```

This is **SQL illustrating version-check semantics**, not a promise of the exact SQL every provider generates. Never modify `row_version` directly via SQL like this while JPA manages the entity unless you intentionally coordinate versions.

### 4.3. A misleading "verification" pattern

```java
Product product = em.find(Product.class, 7L);
product.rename("Mechanical Keyboard");

em.flush();

Product reloaded = em.find(Product.class, 7L);

System.out.println(product == reloaded); // true in the same context.
System.out.println(reloaded.getName());   // Value just modified.
```

`true` on reference comparison indicates this is usually **not a fresh load**. It cannot serve as independent proof that the database returned the new string after an SQL query.

Also do not merely switch `find` to `getReference`: a managed reference still belongs to the same persistence context and may not execute SELECT.

## 5. Verification levels and corresponding questions

Before picking a technique, ask **what you need to verify**.

| Goal | Appropriate step | Valid conclusion |
|---|---|---|
| Does the object hold the expected value? | Read Java getter | Verifies current object state only |
| Is the object managed? | `em.contains(entity)` | Verifies context management only |
| Was pending SQL sent to DB in transaction? | `em.flush()` + error handling | Synchronization requested/executed if successful, no commit yet |
| What value does DB return in same transaction? | `refresh`, clear then find, scalar native SQL/JDBC as appropriate | Observed data within **current transaction** |
| Did change commit and does another context see it? | Commit successfully, open new transaction/context, reload | Verifies committed state per isolation/cache |
| True value in primary table, bypassing ORM L1/L2? | Scalar SQL/JDBC against primary in appropriate read tx | Verifies DB SQL outcome per visibility |
| Has a replica or external service seen it? | Read from **that** replica/consumer per consistency model | Verifies propagation to that reader |
| Is data durable across system crashes? | Configured/tested durability/backup/replication mechanisms | Beyond the scope of a single JPA `find` |

This lesson focuses on the first four JPA-related levels and the key distinction between **reading inside the write transaction** and **reading post-commit in another transaction**.

## 6. `EntityManager.refresh()`: requesting re-read of a managed entity

### 6.1. Usage

`refresh` asks the provider to synchronize the state of a **managed entity** with database data within JPA's management scope:

```java
Product product = em.find(Product.class, 7L);

product.rename("Mechanical Keyboard");
em.flush();

em.refresh(product);

System.out.println(product.getName());
```

After `flush` then `refresh`, `product`'s values are re-read from the database state **visible to the current transaction**. This is useful when the database computes or adjusts values itself.

`refresh` **does not return a new Product**: it returns `void` and updates the state of the managed instance in place.

### 6.2. Why flush before refresh when verifying changes?

If unflushed pending changes exist before `refresh`, refreshing can **overwrite in-memory changes** with values from the database. Therefore:

```java
Product product = em.find(Product.class, 7L);
product.rename("New");

// Do not use as a reliable "save then check" workflow:
// em.refresh(product);
// May discard the unflushed rename change.
```

If the intent is "write changes, then read back database-processed values", the right sequence is usually:

```java
product.rename("New");
em.flush();
em.refresh(product);
```

An appropriate transaction is required, along with `refresh`'s constraints. Do not use `refresh` as a fix-all for broken object state after rollback or flush failures.

### 6.3. Limitations of refresh

- Argument must be a valid managed entity; `refresh` on a detached entity is not a re-attachment API.
- The provider re-reads within the current transaction; it does not imply a successful commit.
- Can trigger SELECTs and association loading overhead depending on fetch plan and `REFRESH` cascade.
- Unflushed values can be lost if refreshed directly.
- With optimistic locking, refresh must obey provider and transaction version/lock rules.
- External transactions may modify the same row, yet the current transaction **does not necessarily see** those edits due to isolation/snapshots.

If you only need to check a couple of columns, a well-designed scalar SQL query or projection may cost less than refreshing an entire entity graph.

## 7. `EntityManager.clear()`: discarding old context before re-finding

### 7.1. Why does clear avoid L1 cache results?

`em.clear()` detaches all managed entities from the persistence context. The next `find` cannot return the old instance from that context's identity map.

```java
Product product = em.find(Product.class, 7L);
product.rename("Mechanical Keyboard");

em.flush();
em.clear();

Product fresh = em.find(Product.class, 7L);

System.out.println(product == fresh); // false under normal flow.
System.out.println(fresh.getName());
```

This is a useful way to verify mappings and synchronized state **within the same transaction** without accidentally getting back the old managed instance.

### 7.2. Two important warnings

**First, `clear` is not `flush`:**

```java
Product product = em.find(Product.class, 7L);
product.rename("New");

em.clear(); // Unflushed change may be discarded.

Product fresh = em.find(Product.class, 7L);
```

Without flushing, `clear` can drop pending changes. When verifying post-sync data, **`flush` before `clear`**.

**Second, `clear` detaches every entity** in the context, not just the Product under test. All old references stop being tracked by dirty checking. A long service working with multiple entities may not want a mid-flow `clear`.

### 7.3. Clear does not guarantee bypassing shared cache

`clear` removes managed instances from the **level-1 (L1) persistence context**. If the JPA provider enables a **shared second-level cache (L2)**, a `find` after `clear` may still be served from the shared cache instead of running a direct SQL read.

If the goal is simply **avoiding reading the old managed object**, `clear` suffices. If the goal is **verifying the actual database row via a real SELECT**, consider bypassing L2 or using SQL/JDBC in an explicit transaction.

## 8. `detach(entity)`: re-checking one entity without clearing everything

### 8.1. Selective detachment

`detach` removes only the specified instance from the current context, and may propagate per `DETACH` cascade:

```java
Product product = em.find(Product.class, 7L);
product.rename("Mechanical Keyboard");

em.flush();
em.detach(product);

Product loadedAgain = em.find(Product.class, 7L);

System.out.println(em.contains(product));     // false.
System.out.println(em.contains(loadedAgain)); // true.
```

A `find` after detach cannot return the old `product` as a managed instance from L1. However, shared caches or persistence-provider optimizations can still affect whether a new SQL read occurs.

### 8.2. When is detach appropriate?

- Only wanting to evict one entity from the context without disturbing other entities.
- Needing to compare a detached snapshot against a reloaded copy.
- Not wanting to clear the whole context inside a long use case.

Yet `detach` does not auto-flush. Remember to synchronize pending changes before detaching if you want them written. After detach, edits on the old object are not tracked by the context.

### 8.3. Do not call `merge` just to "read fresh"

`merge(detached)` copies state from the detached argument into a managed instance; it is not an operation to verify the latest value from the database. A detached instance carrying stale values can **overwrite** newer state on merge, depending on versions and concurrency controls.

When the goal is **re-reading** rather than **applying changes**, prefer `find` in an appropriate context, `refresh` on a managed instance, or explicit read queries.

## 9. A new EntityManager after commit: verifying the most important boundary

### 9.1. Why is a separate context useful?

A new `EntityManager` has a separate L1 persistence context. Creating it **after the write transaction commits** lets you observe how a fresh read transaction sees the change.

```text
EntityManager A                       EntityManager B
------------------------------        ------------------------------
begin TX A
find Product #7
modify name
flush SQL UPDATE
commit TX A
close A
                                      create B
                                      begin TX B (if needed)
                                      find Product #7
                                      assert database-visible state
                                      end TX B
                                      close B
```

This is stronger than calling `find` again in the old context because it eliminates prior managed-instance identity.

### 9.2. Complete Java SE example

Assume a configured `EntityManagerFactory emf` and an existing Product #7:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;

import java.math.BigDecimal;
import java.util.Objects;

public class ProductUpdateVerification {

    public static void updateAndVerify(
            EntityManagerFactory emf, Long id) {

        // Phase 1: write and commit.
        EntityManager writer = emf.createEntityManager();
        try {
            writer.getTransaction().begin();

            Product product = writer.find(Product.class, id);
            if (product == null) {
                throw new IllegalArgumentException("Product not found");
            }

            product.rename("Mechanical Keyboard");
            product.changePrice(new BigDecimal("159000.00"));

            writer.flush(); // Sync to catch errors early.
            writer.getTransaction().commit();
        } catch (RuntimeException ex) {
            if (writer.getTransaction().isActive()) {
                writer.getTransaction().rollback();
            }
            throw ex;
        } finally {
            writer.close();
        }

        // Phase 2: independent read after commit.
        EntityManager reader = emf.createEntityManager();
        try {
            reader.getTransaction().begin();

            Product reloaded = reader.find(Product.class, id);
            if (reloaded == null) {
                throw new AssertionError(
                    "Product disappeared after commit");
            }

            if (!Objects.equals(
                    "Mechanical Keyboard", reloaded.getName())) {
                throw new AssertionError(
                    "Reloaded name does not match expected data");
            }

            if (reloaded.getPrice().compareTo(
                    new BigDecimal("159000.00")) != 0) {
                throw new AssertionError(
                    "Reloaded unit price does not match");
            }

            reader.getTransaction().commit();
        } catch (RuntimeException ex) {
            if (reader.getTransaction().isActive()) {
                reader.getTransaction().rollback();
            }
            throw ex;
        } finally {
            reader.close();
        }
    }
}
```

In Phase 1, `flush` helps detect errors early, while **`commit`** confirms the transaction. In Phase 2, `reader` is created after `writer` closes and owns a separate context. The example opens a read transaction to make the observation boundary explicit in `RESOURCE_LOCAL`.

**Note on L2 cache:** a new `reader` does not itself prove a table SELECT always runs. If the provider enables a shared cache, data may be served from L2. To verify **real SQL table data**, add a cache-bypass policy or run a scalar/JDBC query as shown next.

### 9.3. Why not simply create a new EntityManager before commit?

A new `EntityManager` has a separate L1 context, yet if it reads before `writer` commits, it may:

- Not see the change due to isolation such as `READ COMMITTED`.
- Block on locks, depending on DB and query.
- Read stale data from an older snapshot in an already-started transaction.
- In environments sharing the same JTA transaction, get a different view than an "independent transaction".

Therefore, if the goal is verifying **an independent reader sees data after commit**, keep the transaction order strict: **writer commits successfully first, reader begins a new transaction afterward**.

## 10. Bypassing shared cache when you need to inspect the database

### 10.1. L1 and L2 are two different mechanisms

| Cache | Scope | Why it affects verification |
|---|---|---|
| L1 / persistence context | Single context | `find` can return the same modified managed instance |
| L2 / shared cache | Shared across contexts, if enabled | New context can still receive cached data instead of SELECT |
| Provider query cache | Usually non-standard JPA feature | Certain queries may be served via proprietary caching |
| App / CDN / replica cache | Outside persistence context | API may read differently from primary database |

`clear()` or `detach()` handles L1 within its scope. They **do not automatically clear all cache levels**.

### 10.2. `CacheRetrieveMode.BYPASS`

JPA provides a standard hint requesting shared-cache retrieval bypass:

```java
import jakarta.persistence.CacheRetrieveMode;

import java.util.Map;

Product product = reader.find(
    Product.class,
    id,
    Map.of(
        "jakarta.persistence.cache.retrieveMode",
        CacheRetrieveMode.BYPASS
    )
);
```

Run this on a **new context or a context not already managing that Product identity**. If the entity is already managed in L1, an L2-bypass hint does not automatically turn `find` into a database reload.

`CacheRetrieveMode.BYPASS` primarily controls the shared entity cache; query caches or provider extensions may require separate configuration. When verifying a table row via SQL, scalar native queries or JDBC are usually more direct.

### 10.3. Is evicting the cache appropriate?

`EntityManagerFactory.getCache()` offers an API to manage the shared cache appropriately:

```java
emf.getCache().evict(Product.class, id);
```

However, **evicting mutates shared cache state**, and should not be done recklessly just to make a test pass. It can affect other requests or mask genuine cache-invalidation bugs.

In test environments, using a bypass hint or a dedicated database query is usually more targeted. If a production app hits stale L2 data, review caching strategy, invalidation, and non-ORM update paths instead of evicting everything as a permanent workaround.

## 11. Direct SQL queries to inspect the actual row

### 11.1. Native scalar query in the same transaction

If you only need one column, instead of asking JPA to return a managed entity, use a native query returning a scalar:

```java
Product product = em.find(Product.class, id);
product.rename("Mechanical Keyboard");

em.flush();

Object dbValue = em.createNativeQuery(
        "SELECT name FROM products WHERE id = ?1"
    )
    .setParameter(1, id)
    .getSingleResult();

System.out.println(dbValue);
```

Because the query returns a scalar value rather than mapping back to a managed entity, it inspects the SQL value seen by **the current transaction**, instead of merely reading `product.getName()`.

Keep in mind:

- This is a **read within the current transaction**, not proof data has committed.
- Some providers may auto-flush before the query; to control the verification point, we called `flush`.
- Native SQL and parameter binding must match the database/provider.
- If a trigger applies post-commit or async logic writes later, this query will not necessarily see the final effect.

### 11.2. Querying via JDBC in an independent read transaction

For physical verification on the primary database, a new JDBC connection can check directly after writer commit:

```java
import javax.sql.DataSource;

import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class ProductSqlVerifier {

    public static String readProductName(
            DataSource dataSource, long id)
            throws SQLException {

        String sql = "SELECT name FROM products WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                 connection.prepareStatement(sql)) {

            statement.setLong(1, id);

            try (ResultSet result = statement.executeQuery()) {
                if (!result.next()) {
                    return null;
                }

                return result.getString(1);
            }
        }
    }
}
```

When invoked from a verification step, ensure the write transaction has **committed**, the read connection is not enlisted in the old write transaction, and `DataSource` points to the **actual source database under inspection**.

Do not open a separate JDBC connection mid-uncommitted transaction, see old data, and conclude the ORM is broken. Under standard `READ COMMITTED`, another transaction cannot see uncommitted data.

### 11.3. JDBC sharing the ORM connection vs. a new JDBC connection

- **Same connection/write transaction**: can see this transaction's own changes; still does not prove commit.
- **New connection/new transaction after commit**: suitable for verifying data published to independent readers.
- **Connection to a replica**: may suffer replication lag, yielding results different from the primary for a window of time.

When comparing, specify **which connection, which transaction, and which DB instance** is used. Do not treat "direct SQL query" as an absolute proof without specifying the read context.

## 12. Database triggers, defaults, and server-managed columns

An important reason to re-read after flush is that the database can alter values **differently from what Java sent**.

### 12.1. Example column computed by a trigger

Suppose `products` has a `normalized_sku` column updated by the database from `sku`:

```sql
ALTER TABLE products
ADD COLUMN normalized_sku VARCHAR(255);
```

A database trigger may normalize the SKU value automatically. The entity only reads this column:

```java
@Column(
    name = "normalized_sku",
    insertable = false,
    updatable = false
)
private String normalizedSku;

public String getNormalizedSku() {
    return normalizedSku;
}
```

For instance, a new `Product` has `sku = "  KEYBOARD-01  "`. The database trigger writes `normalized_sku = "KEYBOARD-01"` on INSERT.

If JPA has not re-read the DB-computed value, `product.getNormalizedSku()` may still be `null` after `persist`/`flush`, even though the SQL row already holds the trigger-generated value.

One way to re-read inside the **current transaction**:

```java
em.persist(product);
em.flush();

em.refresh(product);
String normalized = product.getNormalizedSku();
```

To verify the **committed** value, use a fresh read context/SQL **after commit**. Some providers offer annotations/hints for generated fields to retrieve values from the DB automatically; understand those per provider rather than skipping verification.

### 12.2. `@Column(insertable=false, updatable=false)` does not automatically run SELECT

`insertable=false` and `updatable=false` instruct the ORM to omit the column from INSERT/UPDATE statements respectively. They **do not** guarantee that after flush the Java field holds the trigger/default value.

If a column is populated by a database default, generated column, or trigger, use an appropriate readback mechanism when the application needs the value immediately.

### 12.3. Triggers can modify multiple rows/tables

An OrderLine INSERT trigger might update a total on `orders` or insert an audit row. Calling `flush` on OrderLine does not automatically make a managed `Order` in the persistence context up to date:

```java
Order order = em.find(Order.class, orderId);

em.persist(newLine);
em.flush();

// order.getTotal() may still hold the old snapshot.
```

You can `refresh(order)` if Order is managed and you want to read the new total inside the same transaction, or use scalar SQL. To inspect the audit table after commit, use an independent transaction/context. DB modifications bypassing managed-entity dirty checking can leave the context holding stale state.

### 12.4. Versions and triggers must not be managed concurrently at random

When using `@Version`, let JPA manage the version per its metadata. If a database trigger also increments the same column unbeknownst to the ORM, optimistic locking will drift and fail.

When combining ORMs and DB-owned columns, assign a clear **source of write authority** for each column and keep schema, triggers, and mappings aligned. Do not mutate version columns via SQL outside the ORM without a coordinated versioning strategy.

## 13. Verifying INSERT, UPDATE, and DELETE operations

Not all verifications look the same.

### 13.1. INSERT: an allocated ID does not prove commit

```java
Product product = new Product(
    "KB-01",
    "Keyboard",
    new BigDecimal("120000.00")
);

em.persist(product);

Long id = product.getId();
```

With `IDENTITY`, the provider may need an early INSERT to obtain the ID; with `SEQUENCE`, the ID can be allocated prior to inserting the row. **`id != null` does not prove commit**.

An INSERT verification flow:

1. Create the new entity and call `persist`.
2. `flush` to push pending INSERT/constraints to the database inside the transaction.
3. Commit successfully.
4. Open a fresh read context/transaction.
5. Look up by ID and verify required columns, or read scalars via SQL on the source database.

### 13.2. UPDATE: getters do not prove SQL UPDATE

```java
Product managed = em.find(Product.class, id);
managed.rename("Keyboard V2");

System.out.println(managed.getName()); // "Keyboard V2"
```

That value was only assigned in memory. To verify after updating, flush/commit and re-read fresh, or use `refresh`/SQL to inspect the current transaction's view.

A special case: changing an attribute to **the exact same old value** may emit no SQL UPDATE due to dirty checking. Thus, "a setter ran" does not guarantee "an SQL UPDATE must occur".

### 13.3. DELETE: context knows an entity is removed before DB commits deletion

```java
Product product = em.find(Product.class, id);
em.remove(product);

// Product is marked removed.
// DELETE is not guaranteed to have fired or committed yet.
```

`EntityManager.contains(product)` in removed state is not proof that the row was physically deleted. To verify DELETE, commit and use a fresh context:

```java
Product found = reader.find(Product.class, id);
if (found != null) {
    throw new AssertionError("Product still exists after DELETE");
}
```

An SQL `SELECT COUNT(*)` check on the primary table after commit helps distinguish cache/provider behavior if needed.

### 13.4. Deleting an association differs from deleting an entity

With `@ManyToMany`, removing an element usually deletes a **row in the join table**, not the target entity. To verify that operation, inspect **the join table itself**, not just whether `Product` still exists.

With `orphanRemoval=true`, removing a child can lead to DELETing the child entity. Verification tests must align expectations with lifecycle mapping—unlink vs. delete—and inspect the right table post-commit.

## 14. JPQL bulk UPDATE/DELETE and native SQL: context can become stale

### 14.1. Bulk updates bypass per-entity managed synchronization

```java
Product product = em.find(Product.class, id);

em.createQuery(
        "update Product p set p.name = :name where p.id = :id"
    )
    .setParameter("name", "Updated via bulk JPQL")
    .setParameter("id", id)
    .executeUpdate();

System.out.println(product.getName());
```

JPQL bulk updates execute directly via database query and **do not automatically update existing managed instances**. `product.getName()` can still return the old value; `em.contains(product)` remains true.

Even calling:

```java
Product again = em.find(Product.class, id);
```

can return the exact same stale `product` from L1. This is one of the primary cases requiring **`refresh`, `clear`, or a fresh context** to re-read.

### 14.2. Bulk DELETE and already-loaded entities

```java
Product product = em.find(Product.class, id);

em.createQuery(
        "delete from Product p where p.id = :id"
    )
    .setParameter("id", id)
    .executeUpdate();
```

The managed `product` object can remain in the persistence context even though the database row was deleted by the bulk query. Reading again in the same context can mislead. After the transaction succeeds, verify with a fresh context and, if needed, independent SQL.

Bulk JPQL generally does not apply per-entity lifecycle callbacks or `REMOVE` cascades like `em.remove()`. Therefore, when verifying, distinguish **DML effects in the database** from **object graph state in the ORM**.

### 14.3. External SQL outside JPA causes even stronger staleness

If a job, trigger, stored procedure, or another application updates a table managed by a persistence context, JPA does not necessarily know about the change.

```text
EM1 loads Product#7 name="Old"
          |
External SQL updates Product#7 name="New"
          |
EM1 still has Product#7 name="Old"
          |
EM1.find(Product#7) may return "Old"
```

Reading fresh from a separate transaction/context is the proper check; under snapshot isolation, an old context might not see another transaction's changes even if it ran a new SQL SELECT.

## 15. Transaction isolation: why can a new SELECT still miss "the latest value"?

### 15.1. `READ COMMITTED`

Many databases use `READ COMMITTED` isolation in common setups. A SELECT in such a transaction sees committed data as of the query's start time, plus the transaction's own changes.

Example:

```text
TX A: UPDATE products SET name='New' WHERE id=7
TX A: flushes; not yet committed

TX B: SELECT name FROM products WHERE id=7
      typically still sees 'Old' under READ COMMITTED

TX A: commits

TX C: SELECT name FROM products WHERE id=7
      may see 'New' barring other updates/unusual caches
```

Thus, opening a new `EntityManager` but **reading before TX A commits** does not verify that changes were published to other readers.

### 15.2. `REPEATABLE READ` and stale snapshots

In many DBMSs using snapshot isolation or repeatable read, a read transaction that started earlier continues seeing its old snapshot, even after another write transaction commits.

```text
TX Reader: starts, snapshot sees name="Old"
TX Writer: changes name="New" and commits
TX Reader: runs a new SELECT yet may still see "Old"
```

Hence, when verifying "what does a new reader see after commit", **begin the read transaction after commit**, rather than re-running SELECT in a long-lived read transaction.

Exact details depend on DB, isolation level, and query. There is no universal rule that "every SELECT after commit always sees the new value" if the reader uses an old snapshot or reads from a lagging source.

### 15.3. Uncommitted reads are not normal verification targets

Some isolation levels allow dirty reads. However, verifying data "saved successfully" should focus on **committed state**, rather than observing an update that might still roll back.

Clarify your system's consistency expectations and separate testing "flush pushed SQL to DB inside the transaction" from testing "commit succeeded".

## 16. Reading from replicas, external caches, or other systems

In architectures with a primary database and read replicas:

```text
Application write
       |
       v
Primary DB --- commit
       |
       | asynchronous replication
       v
Read replica --- may lag
       |
       v
GET /product/7 (routed to replica)
```

A fresh transaction reading from the primary right after commit sees new data, while a `GET` endpoint routed to a replica may still return old data briefly.

When verifying, choose the **right target**:

- Verifying JPA mapping and transaction commit: read from primary.
- Verifying "read your writes" API behavior: read through the actual API/routing path configured with appropriate consistency policies.
- Verifying eventual consistency: use bounded observation/retry mechanisms rather than assuming instant propagation.

Similarly, application-level caches, HTTP caches, or asynchronous search indexes may not update immediately. `em.flush()` does not control updating an external search index or replica outside the transaction.

If verification retries are used, enforce timeouts, backoff, and clear failure criteria; never run unbounded polling loops inside a write transaction.

## 17. Spring Data JPA: avoid verifying via repository inside the same context

### 17.1. `saveAndFlush()` is not commit yet

In Spring Data JPA:

```java
Product saved = productRepository.saveAndFlush(product);
```

`saveAndFlush` saves and requests a flush per repository/JPA semantics, yet **does not guarantee the enclosing transaction has committed**. If the method runs inside a service `@Transactional`, the transaction may end only after the service method returns.

Do not treat calling `saveAndFlush` followed by `findById` in the same transaction as an independent read.

### 17.2. `findById` may reuse the active persistence context

```java
@Transactional
public void updateProduct(Long id) {
    Product product = repository.findById(id).orElseThrow();
    product.rename("New");
    repository.flush();

    Product checked = repository.findById(id).orElseThrow();

    // checked may be the exact same managed product instance.
}
```

There is no guarantee the second `findById` issues a fresh SELECT. To check database state inside the transaction:

```java
@Transactional
public void updateAndCheckInSameTransaction(Long id) {
    Product product = em.find(Product.class, id);
    product.rename("New");

    em.flush();
    em.refresh(product); // DB-visible state for this transaction.

    if (!"New".equals(product.getName())) {
        throw new IllegalStateException("Unexpected result");
    }
}
```

Still, this is **not yet a post-commit check from an independent reader**.

### 17.3. Two separate transactions in Spring tests

An example without putting `@Transactional` on the **entire test method**, using `TransactionTemplate` for a write transaction followed by a read transaction:

```java
@SpringBootTest
class ProductPersistenceIT {

    @Autowired
    TransactionTemplate transactionTemplate;

    @PersistenceContext
    EntityManager em;

    @Test
    void updatedValueIsVisibleAfterCommit() {
        Long id = transactionTemplate.execute(status -> {
            Product p = em.find(Product.class, 7L);
            if (p == null) {
                throw new IllegalStateException("Missing seed data");
            }

            p.rename("Mechanical Keyboard");
            em.flush();

            return p.getId();
        });

        // TransactionTemplate has ended the write transaction above.
        transactionTemplate.executeWithoutResult(status -> {
            Product actual = em.find(Product.class, id);

            assertNotNull(actual);
            assertEquals("Mechanical Keyboard", actual.getName());
        });
    }
}
```

Appropriate JUnit, Spring Test, transaction, and JPA imports are needed; the example assumes Product #7 is seeded in the test database. With a properly configured transaction-scoped persistence context, the two `TransactionTemplate` calls run in separate transactions with corresponding context boundaries.

For stronger verification when shared caches or Open EntityManager in View are active, bypass the shared cache and/or use SQL/JDBC from a new read connection. Do not assume every Spring Test setup automatically opens a fresh context merely because another repository method is called.

### 17.4. `@DataJpaTest` and default rollback

Many `@DataJpaTest` tests execute inside a transaction rolled back after the test. Example:

```java
@DataJpaTest
class ProductRepositoryTest {

    @Autowired
    TestEntityManager testEntityManager;

    @Autowired
    ProductRepository repository;

    @Test
    void persistenceExample() {
        Product p = new Product(
            "KB-01", "Keyboard",
            new BigDecimal("120000.00")
        );

        testEntityManager.persistAndFlush(p);
        testEntityManager.clear();

        Product reloaded =
            repository.findById(p.getId()).orElseThrow();

        assertEquals("Keyboard", reloaded.getName());
    }
}
```

This test is useful for verifying mappings and **re-reading after flush inside the test transaction**, though it does not prove data survives a real commit. At the end of the test, the transaction may roll back per Spring Test defaults.

When testing a real commit, establish explicit transaction boundaries with Spring Test utilities or write an integration test with independent write/read transactions. **Never call assertions after `clear` "verified after commit" if the transaction has not committed.**

### 17.5. `@Transactional` and self-invocation

In applications using proxy-based transaction interception, calling a method **on `this`** from another method in the same object can bypass the Spring proxy. Thus, annotating a method with `@Transactional(propagation=REQUIRES_NEW)` and calling `this.verify()` does not guarantee opening a new transaction.

When a design requires an independent reader transaction, call through an appropriate service/proxy or `TransactionTemplate`; also ensure the writer transaction commits before the reader begins. Never open a `REQUIRES_NEW` reader inside an uncommitted writer expecting it to see uncommitted data.

## 18. Testing techniques to prevent "false positives"

A **false positive** is a test that passes without actually proving what it claims to test. In JPA, several patterns occur frequently.

### 18.1. Asserting only on the object just modified

```java
product.rename("New");
assertEquals("New", product.getName());
```

This tests a Java setter/logic, **not persistence**.

### 18.2. Flushing then querying in the old context

```java
product.rename("New");
em.flush();

assertEquals(
    "New",
    em.find(Product.class, product.getId()).getName()
);
```

This may simply read back the same managed instance. If the goal is testing mapping/SQL, add `refresh`, clear/detach, or an appropriate independent DB read path.

### 18.3. Clearing before flushing

```java
product.rename("New");
em.clear();

Product reloaded = em.find(Product.class, product.getId());
```

This tests something else: it can demonstrate that unsaved pending changes are discarded, not that persistence works. To verify after synchronization, **flush before clear**.

### 18.4. Checking only that an ID was generated

```java
em.persist(product);
assertNotNull(product.getId());
```

Depending on the generator, an ID can exist before INSERT/commit. To verify data was written and visible after commit, read from an independent transaction.

### 18.5. Testing in the same rolled-back transaction

```java
@Test
@Transactional
void myTest() {
    repository.save(product);
    repository.flush();
    // ... assert via findById in the same transaction ...
}
```

The test may verify flush and mapping inside the transaction, yet **is not proof that data committed** if the framework rolls back at the end.

### 18.6. Using a cache-bypass hint while the entity is still managed

```java
Product product = em.find(Product.class, id);

// Even when calling find with an L2-bypass hint,
// the persistence context still holds product.
```

Bypassing the shared cache does not reset L1. If a fresh object from SQL is required, handle the identity map first, or use `refresh`/scalar SQL.

### 18.7. Reading from a lagging replica

If a test checks a replica immediately after primary commit and fails, you cannot immediately conclude the writer failed to persist. Distinguish the DB source, replication lag, and consistency expectations.

## 19. Choosing a verification strategy for real needs

Pick one of three levels depending on the level of assurance needed.

### Level A — Verifying synchronization inside a transaction

Goal: know the ORM operation pushed SQL to the DB and the DB value inside the transaction matches expectations.

```java
managedProduct.rename("New");
em.flush();
em.refresh(managedProduct);

assertEquals("New", managedProduct.getName());
```

**Suitable for:** testing trigger/default mappings and business rules needing DB-processed values mid-transaction. **Insufficient for:** proving the transaction committed and new readers see it.

### Level B — Verifying post-commit with a fresh context

Goal: prove newly committed data can be read from a new persistence context/read transaction.

```java
writerTx.begin();
managedProduct.rename("New");
writer.flush();
writerTx.commit();

reader = emf.createEntityManager();
readerTx = reader.getTransaction();
readerTx.begin();

Product actual = reader.find(Product.class, id);
assertEquals("New", actual.getName());

readerTx.commit();
```

This snippet illustrates the sequence; real code needs full `try/catch/finally` for rollback and close. With L2 enabled, consider retrieval bypass or SQL when proof from the source table is needed.

**Suitable for:** JPA write/read integration tests and verifying commit boundaries.

### Level C — Independent verification at the SQL layer

Goal: inspect exact columns in the source database post-commit, avoiding ORM managed entities/caches.

```sql
SELECT id, sku, name, unit_price, row_version
FROM products
WHERE id = :id;
```

Execute via JDBC/driver on a new post-commit read connection, or a native scalar query with appropriate isolation and caching.

**Suitable for:** cross-checking triggers, constraints, bulk SQL, migrations, cache invalidation, and hard-to-explain data anomalies. **Limitation:** still confirm whether the connection targets the primary or a replica, and whether an old snapshot is active.

### Selection table

| Issue to investigate | Verification approach to start with |
|---|---|
| Called setter yet DB didn't change | Check managed state/transaction, `flush`, inspect SQL |
| Trigger-updated value missing on entity | `flush` + `refresh` or scalar SQL |
| `find` returns stale data after bulk JPQL | `clear` then re-read, or `refresh`/SQL |
| Want to know whether INSERT committed | Commit writer, query with new transaction/context |
| Want to know whether DELETE removed row | Commit, `SELECT`/`COUNT` by ID from independent reader |
| GET API still sees stale data after update | Check transaction boundary, L1/L2, app/API caches, replicas |
| `@DataJpaTest` green yet production doesn't save | Check default rollback and real commit boundaries |
| SQL read in TX B misses uncommitted UPDATE in TX A | Normal for common isolation; re-read after commit |
| Optimistic locking failure despite valid getters | Inspect `@Version`, UPDATE SQL, and transactions |
| Data mismatch between ORM and JDBC | Compare same DB, timing, isolation, triggers, and caches |

## 20. Systematic verification checklist

When verifying synchronized data without being misled by an old persistence context, follow these steps:

1. **State the exact expectation:** which record, column, value, entity table, or join table?
2. **Determine entity state:** new, managed, detached, or removed; which objects sit in the context?
3. **Determine write transaction:** is a transaction active, and does it roll back by default?
4. **Synchronize explicitly when needed:** call `flush` before reading DB state inside the transaction.
5. **Check for errors:** watch constraints, optimistic locking, and commit-deferred errors.
6. **Pick the read boundary:** same transaction to verify flush, or post-commit to verify committed state.
7. **Avoid writer L1:** use `refresh`, `clear`/`detach`, or a fresh context as appropriate.
8. **Account for shared cache:** if raw SQL proof is required, bypass L2 or use scalar SQL/JDBC.
9. **Identify connection and DB instance:** primary, replica, or different test DB? Is an old transaction/snapshot active?
10. **Read the right data:** compare DB-computed columns, foreign keys, row counts, versions, or join table rows.
11. **Verify post-commit outcomes:** when assuring visibility to other readers, commit first before starting the new read transaction.
12. **Keep tests isolated:** clean up data, restore transaction state, and close `EntityManager`/connections properly.

**Do not rely on a single signal**—such as non-null ID, `contains=true`, matching getter, or error-free `flush()`—to conclude the entire persistence workflow succeeded.

## 21. Common misconceptions

| Claim | Accurate understanding |
|---|---|
| "`flush()` is commit." | Flush synchronizes SQL inside a transaction; commit completes the transaction. |
| "`find()` right after flush definitely SELECTs from DB." | It can return the same managed instance from L1. |
| "`clear()` is always safe." | Clear detaches all entities and can discard unflushed pending changes. |
| "`refresh()` works on any detached object." | Refresh requires a valid managed entity. |
| "`refresh()` never discards changes." | Pending in-memory modifications can be overwritten. |
| "Creating a new `EntityManager` guarantees no cache is used." | L2/shared cache can still serve results. |
| "Bypassing L2 bypasses L1 too." | The persistence context's identity map still takes precedence for already-managed entities. |
| "Having a generated ID means INSERTed and committed." | IDs can be allocated before insert or before commit. |
| "Once commit succeeds, a reader using an old snapshot must see the new data." | Isolation/snapshots can keep reading old data in that existing transaction. |
| "Native queries are always post-commit checks." | Native SQL inside the writer transaction still only inspects uncommitted views. |
| "`@DataJpaTest` flushed, so data persists after the test." | Test transactions typically roll back. |
| "Bulk UPDATE updates every managed entity automatically." | Bulk DML can leave the context stale. |
| "When a trigger edits a column, the JPA field updates after flush." | Refresh/readback or provider-specific generated-field support may be required. |
| "Replica reading stale data means writer didn't commit." | Could be replication lag or caching. |
| "`contains=true` means the latest DB value." | `contains` only checks managed status. |
| "No exception at flush means commit will succeed." | Errors can still arise at commit or from deferred constraints. |
| "Reading the API and seeing the right value proves all data stores synced." | Must know whether the API reads from cache, primary, replica, or another read model. |

## 22. Practice exercises

### Exercise 1 — Proving L1 returns the same instance

Create a Product with ID 7. Within one `EntityManager` and transaction, call `find` twice. Verify `first == second` and inspect SQL logs to count actual SELECT statements.

Edit the name on `first` and call `find` a third time. Explain why seeing the new name is not proof of a new SELECT.

### Exercise 2 — Distinguishing flush and rollback

Load a managed Product, change `unitPrice`, call `flush`, then roll back. Open a new `EntityManager` and read the price back.

Explain why the Java object's price after rollback may still reflect the new value even though the database did not retain the change.

### Exercise 3 — `refresh` after database normalization

Add a `normalized_sku` column and suitable trigger/default in a test database. Persist a Product with an unnormalized `sku`, flush, and inspect the read-only field before and after `refresh`.

Goal: distinguish Java-sent data from what the database actually stores.

### Exercise 4 — `clear` before and after flush

Run A: edit a managed entity, call `clear` before `flush`, then find by ID again. Run B: start fresh, call `flush` before `clear`.

Compare results and explain why `clear` is not a write operation.

### Exercise 5 — Commit then verify with a new EntityManager

Open a writer `EntityManager`, create or modify a Product, flush, and commit. Close writer. Open a new reader `EntityManager`, start a read transaction, find the Product, and compare all columns.

Verify exact `BigDecimal` currency values properly without using `double` for exact comparisons.

### Exercise 6 — Scalar SQL and JPA entities differ

Within the same transaction, after a bulk JPQL UPDATE, compare:

- `managedProduct.getName()`.
- `em.find(Product.class, id).getName()`.
- Native scalar query `SELECT name FROM products WHERE id = ?`.
- Value after `em.refresh(managedProduct)`.

Explain why the first two can be stale while scalar SQL reveals the updated transaction state.

### Exercise 7 — Verifying DELETE and join tables

Create Student–Course via `student_courses`. Remove a Course from Student's collection, flush, and commit. In a new transaction, verify the link row disappeared while Student and Course still exist.

Question: why is checking that `Course` still exists insufficient to prove the link was properly removed?

### Exercise 8 — Testing Spring rollback

Write a `@DataJpaTest` with `persistAndFlush` and `clear`. Verify querying back inside the test finds the record. Then design a separate integration test with real commit boundaries and a new read transaction.

Explain what each of the two tests proves differently.

### Exercise 9 — Shared cache

Enable L2 cache in a controlled test environment. Commit a change via an update path that may not notify the ORM (e.g., external SQL), then read with a new `EntityManager`. Compare results against `CacheRetrieveMode.BYPASS` and direct JDBC.

Goal: separate stale L1, stale L2, and source-database truth.

### Exercise 10 — Snapshots and replicas

Design a scenario where a reader transaction begins before a writer commits. On a database using snapshot isolation/repeatable read, compare the old reader against a new reader started after commit.

If the environment includes a read replica, compare primary vs. replica and record lag rather than assuming every discrepancy is a flush bug.

## 23. Core takeaways

**`flush` synchronizes persistence context changes with the database inside a transaction, without implying commit.** After flush, calling `find` or reading getters on a managed entity may merely return the existing object in the L1 cache, creating an illusion of verification without actually re-reading SQL.

To know **what the database currently reflects inside the transaction**, use `flush` followed by `refresh`, `clear`/`detach` paired with re-reading, or appropriate scalar SQL. To know **whether data committed and is visible to independent readers**, commit successfully and open a fresh read transaction/context; when physical table verification is needed, account for shared caches and query via JDBC/SQL against the right source database.

Finally, no single operation satisfies every level of verification. Explicitly state **whether you are checking in-memory state, flushed state, or committed state**, verify the **persistence context, transaction, isolation, and database instance**, and then interpret the results. That is how you avoid false positives and prove data was genuinely synchronized as required.
