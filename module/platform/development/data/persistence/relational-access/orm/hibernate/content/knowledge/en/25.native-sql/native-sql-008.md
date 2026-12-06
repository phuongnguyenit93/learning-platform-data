# Using doWork or doReturningWork to Work with JDBC When Needed

Hibernate ORM lets applications interact with the database via entities, HQL/JPQL, the Criteria API, native queries, and the persistence context. However, some tasks require **direct JDBC**: calling a database-specific function or stored procedure, working with `PreparedStatement` or `ResultSet` at a low level, leveraging a driver feature, manipulating temporary tables, or running SQL that ORM query APIs cannot express conveniently.

For those situations, Hibernate provides two methods on `Session`:

~~~java
session.doWork(connection -> {
    // Perform JDBC work without returning a value to the caller.
});

Result result = session.doReturningWork(connection -> {
    // Perform JDBC work and return a Java value.
    return someResult;
});
~~~

**Core idea:** Hibernate hands the callback **the JDBC `Connection` currently managed by the Session**. You can execute JDBC on this connection within the same transaction context the Session participates in, rather than opening an unrelated connection via `DriverManager` or a separate `DataSource`.

However, resource ownership **does not transfer to the callback**. Application code may close `PreparedStatement` and `ResultSet` instances it creates itself, **must never close the `Connection`, commit/roll back, or arbitrarily change auto-commit**. And because Hibernate does not inspect all SQL run directly via JDBC, the application must explicitly manage **flushing, entity state, first-level cache, and second-level cache**.

This lesson belongs to the **Native SQL** chapter in the *Data Persistence Relational Access ORM Hibernate* module. Examples use Java, Jakarta Persistence, and the Hibernate Session API. Certain SQL snippets illustrate PostgreSQL syntax and are marked explicitly where non-portable.

## 1. Where Does JDBC Sit in Hibernate's Architecture?

A typical workflow spans these layers:

~~~text
Service / Application code
          |
          v
JPA EntityManager / Hibernate Session
          |
          +--> Persistence context
          |    - Managed entities
          |    - Dirty checking
          |    - Action queue / Flush
          |
          +--> HQL / JPQL / Criteria / Native SQL
          |
          v
Transaction coordinator / JDBC connection management
          |
          v
java.sql.Connection
          |
          +--> PreparedStatement / CallableStatement
          |    ResultSet / Database-specific JDBC API
          |
          v
Relational Database
~~~

Hibernate uses JDBC to communicate with the database. `doWork` and `doReturningWork` lend the application **the connection underneath the Session** via a callback.

~~~java
session.doWork(connection -> {
    // connection comes from the active Hibernate Session.
});
~~~

If the Session participates in a transaction, JDBC work on this connection executes within that **same transaction context**. This differs critically from opening a new connection yourself:

~~~java
try (Connection other = dataSource.getConnection()) {
    // A separate connection may belong to a different transaction.
}
~~~

Never assume a connection manually acquired from a `DataSource` automatically shares the same transaction and persistence context as the Hibernate Session. In container/framework applications, connection enlistment depends on the transaction manager; `doWork` ensures you use the exact connection managed by Hibernate.

## 2. The Two APIs and Return Values

Hibernate defines two callback contracts:

~~~java
package org.hibernate.jdbc;

@FunctionalInterface
public interface Work {
    void execute(Connection connection) throws SQLException;
}

@FunctionalInterface
public interface ReturningWork<T> {
    T execute(Connection connection) throws SQLException;
}
~~~

These are **simplified illustrative signatures**; exact annotations or library details may vary by version, but the key point is `Work` returns nothing while `ReturningWork<T>` returns a value of type `T`.

On `Session`:

~~~java
void doWork(Work work);

<T> T doReturningWork(ReturningWork<T> work);
~~~

A JDBC exception thrown inside the callback may be translated by Hibernate into a Hibernate exception, typically `HibernateException` or an appropriate wrapped JDBC exception per the provider.

### Quick Comparison Table

| Aspect | `doWork` | `doReturningWork` |
| --- | --- | --- |
| API | `Session.doWork(Work)` | `Session.doReturningWork(ReturningWork<T>)` |
| Callback type | `Work` | `ReturningWork<T>` |
| Result to caller | `void` | `T` |
| Accesses JDBC Connection? | Yes | Yes |
| Starts a transaction automatically? | Do not rely on it | Do not rely on it |
| Auto-refreshes entities after SQL? | No | No |
| Auto-closes statements/result sets? | No; app closes resources it creates | No; app closes resources it creates |
| Allowed to close Connection? | No | No |
| Typical use cases | Calling procedures, JDBC updates, batching | Counting rows, fetching IDs, reading metadata, returning DTOs |

### Decision Rule

**If the task only needs side effects, use `doWork`. If the task must return a value, use `doReturningWork`.**

Do not use `doWork` and write results into an outer mutable holder just to work around `void`:

~~~java
AtomicReference<Long> holder = new AtomicReference<>();

session.doWork(connection -> {
    holder.set(42L);
});

Long result = holder.get();
~~~

That pattern adds needless complexity. Use:

~~~java
Long result = session.doReturningWork(connection -> 42L);
~~~

## 3. Illustrative Data Model

Suppose an application manages products and inventory adjustment history:

~~~sql
CREATE TABLE products (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    sku VARCHAR(40) NOT NULL UNIQUE,
    name VARCHAR(160) NOT NULL,
    stock_quantity INTEGER NOT NULL CHECK (stock_quantity >= 0),
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE inventory_events (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    product_id BIGINT NOT NULL REFERENCES products(id),
    delta INTEGER NOT NULL,
    description VARCHAR(240) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

Minimal entity:

~~~java
package com.example.inventory.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "products")
public class Product {
    @Id
    private Long id;

    @Column(name = "sku", nullable = false)
    private String sku;

    @Column(name = "name", nullable = false)
    private String name;

    @Column(name = "stock_quantity", nullable = false)
    private int stockQuantity;

    @Version
    private Long version;

    protected Product() {
    }

    public Long getId() {
        return id;
    }

    public int getStockQuantity() {
        return stockQuantity;
    }

    public void changeStockQuantity(int value) {
        if (value < 0) {
            throw new IllegalArgumentException("Stock cannot be negative");
        }
        this.stockQuantity = value;
    }
}
~~~

The goal of this example is observing the difference between **ORM managing a `Product` entity** and **JDBC operating directly on `products`/`inventory_events`**. Do not use this code as a complete production inventory implementation without concurrency, authorization, and idempotency handling.

## 4. Example 1 — `doWork` with `PreparedStatement`

Suppose a business flow records an audit event, and `inventory_events` has no entity mapping because it is written through a dedicated JDBC path.

~~~java
session.doWork(connection -> {
    String sql = """
        INSERT INTO inventory_events (
            product_id, delta, description
        )
        VALUES (?, ?, ?)
        """;

    try (PreparedStatement statement =
             connection.prepareStatement(sql)) {

        statement.setLong(1, productId);
        statement.setInt(2, adjustment);
        statement.setString(3, reason);

        statement.executeUpdate();
    }
});
~~~

What happens?

1. Hibernate passes the Session-managed JDBC `Connection` to the callback.
2. Code creates a `PreparedStatement` from that `Connection`.
3. Code binds parameters and calls `executeUpdate()`.
4. `try-with-resources` closes the `PreparedStatement`.
5. Callback exits; **the `Connection` remains managed by Hibernate**.

Never add:

~~~java
connection.commit();
connection.close();
~~~

inside the callback. Both calls can break the transaction/session lifecycle managed by Hibernate or the framework.

### Why Use `PreparedStatement`?

Parameter binding passes values with types and avoids splicing untrusted data directly into SQL:

~~~java
statement.setLong(1, productId);
statement.setInt(2, adjustment);
statement.setString(3, reason);
~~~

Never write:

~~~java
String sql = "INSERT INTO inventory_events(description) VALUES ('"
    + reason + "')";
~~~

because it risks SQL injection, quoting bugs, and type errors. `PreparedStatement` does not make dynamic table names, column names, or keywords safe: those parts require whitelisting or fixed SQL design.

## 5. Example 2 — `doReturningWork` Returning a Value

Suppose we want to count how many inventory events belong to a product:

~~~java
Long totalEvents = session.doReturningWork(connection -> {
    String sql = """
        SELECT COUNT(*)
        FROM inventory_events
        WHERE product_id = ?
        """;

    try (PreparedStatement statement =
             connection.prepareStatement(sql)) {

        statement.setLong(1, productId);

        try (ResultSet rs = statement.executeQuery()) {
            if (!rs.next()) {
                return 0L;
            }
            return rs.getLong(1);
        }
    }
});
~~~

Key points:

- Callback returns `Long` directly.
- `ResultSet` and `PreparedStatement` are closed **before the callback returns**.
- `Connection` is not closed by code inside the callback.
- Caller receives a Java value independent of the closed JDBC resources.

`COUNT(*)` normally returns one row, so the `!rs.next()` branch is defensive coding rather than an expected outcome for that SQL.

### When to Choose `ReturningWork`?

Use it when you need:

- Affected row count from a SQL update.
- Return value from a function or procedure.
- An aggregate like `COUNT` or `SUM`.
- JDBC metadata or capability flags.
- A list of DTOs completely materialized inside the callback.
- A database-generated ID value.

It is unnecessary if you only run `executeUpdate()` and the caller ignores the row count.

## 6. Example 3 — Returning the Updated Row Count

The affected row count is a vital business signal, for example when reserving inventory:

~~~java
int updatedRows = session.doReturningWork(connection -> {
    String sql = """
        UPDATE products
        SET stock_quantity = stock_quantity - ?
        WHERE id = ?
          AND stock_quantity >= ?
        """;

    try (PreparedStatement statement =
             connection.prepareStatement(sql)) {

        statement.setInt(1, quantity);
        statement.setLong(2, productId);
        statement.setInt(3, quantity);

        return statement.executeUpdate();
    }
});

if (updatedRows != 1) {
    throw new IllegalStateException(
        "Product does not exist or insufficient stock"
    );
}
~~~

With a conditional update, checking `updatedRows == 1` determines whether the operation was accepted. It also reduces read-check-write races across concurrent transactions.

However, this example has a major ORM implication: if `Product(id=productId)` was already loaded in the persistence context, `stockQuantity` on that managed entity may **still hold the stale value** after the JDBC UPDATE. A synchronization strategy is needed, covered later in this lesson.

## 7. Example 4 — Returning a List of DTOs, Not a `ResultSet`

You can read multiple rows and return a list of value objects fully materialized inside the callback.

DTO:

~~~java
public record InventoryEventRow(
    long id,
    long productId,
    int delta,
    String description
) {
}
~~~

JDBC:

~~~java
List<InventoryEventRow> events =
    session.doReturningWork(connection -> {

        String sql = """
            SELECT id, product_id, delta, description
            FROM inventory_events
            WHERE product_id = ?
            ORDER BY id DESC
            """;

        List<InventoryEventRow> rows = new ArrayList<>();

        try (PreparedStatement statement =
                 connection.prepareStatement(sql)) {

            statement.setLong(1, productId);

            try (ResultSet rs = statement.executeQuery()) {
                while (rs.next()) {
                    rows.add(new InventoryEventRow(
                        rs.getLong("id"),
                        rs.getLong("product_id"),
                        rs.getInt("delta"),
                        rs.getString("description")
                    ));
                }
            }
        }

        return rows;
    });
~~~

The application returns `List<InventoryEventRow>`, decoupled from the closed `ResultSet`.

### Anti-Pattern: Returning `ResultSet` Outside

Never do:

~~~java
ResultSet rs = session.doReturningWork(connection -> {
    PreparedStatement statement =
        connection.prepareStatement("SELECT * FROM products");

    return statement.executeQuery();
});
~~~

Why is this a lifecycle bug?

- `ResultSet` depends on an open `PreparedStatement` and connection.
- Once the callback exits, Hibernate may release/reassign the connection depending on configuration.
- The statement is never closed in the right scope.
- Once the session/transaction ends, the `ResultSet` becomes invalid.
- Resource leaks can exhaust cursors and the connection pool.

Rule: **consume all needed data inside the callback and return an independent value or DTO list**. For huge datasets requiring streaming, design synchronous processing inside the callback rather than handing live JDBC resources to upper layers.

## 8. Transaction Boundaries Must Be Defined Outside the Callback

`doWork` and `doReturningWork` are **not APIs for starting/committing transactions themselves**.

In native Hibernate applications, a clear pattern is:

~~~java
try (Session session = sessionFactory.openSession()) {
    Transaction transaction = session.beginTransaction();

    try {
        session.doWork(connection -> {
            try (PreparedStatement statement =
                     connection.prepareStatement(
                         "INSERT INTO inventory_events " +
                         "(product_id, delta, description) " +
                         "VALUES (?, ?, ?)"
                     )) {

                statement.setLong(1, productId);
                statement.setInt(2, delta);
                statement.setString(3, reason);
                statement.executeUpdate();
            }
        });

        transaction.commit();
    } catch (RuntimeException ex) {
        if (transaction.isActive()) {
            transaction.rollback();
        }
        throw ex;
    }
}
~~~

In this model:

~~~text
Session.beginTransaction()
           |
           +-- Session.doWork
           |      +-- JDBC PreparedStatement
           |
           +-- other ORM operations if needed
           |
           +-- commit or rollback
~~~

If the JDBC INSERT succeeds and a subsequent mandatory step fails, the transaction can roll back all uncommitted changes in this context.

A valid transaction also depends on Hibernate configuration, connection provider, and transaction coordinator. Never rely on JDBC's default auto-commit in place of Hibernate-managed transaction boundaries.

## 9. Mixing ORM and JDBC in the Same Transaction

Common scenario: the application updates `Product` via ORM and writes an audit row via JDBC in the same business operation.

~~~java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();

    try {
        Product product =
            session.find(Product.class, productId);

        product.changeStockQuantity(newQuantity);

        session.doWork(connection -> {
            try (PreparedStatement statement =
                     connection.prepareStatement(
                         "INSERT INTO inventory_events " +
                         "(product_id, delta, description) " +
                         "VALUES (?, ?, ?)"
                     )) {

                statement.setLong(1, productId);
                statement.setInt(2, delta);
                statement.setString(3, reason);
                statement.executeUpdate();
            }
        });

        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
}
~~~

Both ORM and JDBC participate in the Session-managed transaction. However, Hibernate may **not yet have flushed changes to `Product`** before the JDBC callback executes.

If the JDBC statement only inserts an audit row referencing an existing `Product` FK, an explicit flush is usually unnecessary. If the JDBC statement reads or depends on **the newly modified `Product` values**, consider flush ordering.

## 10. Flush Before JDBC When Reading Pending ORM Changes

Hibernate tracks managed entities in the persistence context and normally emits SQL on flush. Calling `product.changeStockQuantity(...)` mutates only the Java object; SQL UPDATE may not have been sent yet.

Example that easily surprises expectations:

~~~java
Product product = session.find(Product.class, productId);
product.changeStockQuantity(12);

Integer databaseValue = session.doReturningWork(connection -> {
    try (PreparedStatement statement =
             connection.prepareStatement(
                 "SELECT stock_quantity FROM products WHERE id = ?"
             )) {

        statement.setLong(1, productId);

        try (ResultSet rs = statement.executeQuery()) {
            rs.next();
            return rs.getInt(1);
        }
    }
});
~~~

If the Session has not flushed the update, the JDBC SELECT can still read the **old value in the database**. Reason: direct JDBC does not trigger Hibernate's query auto-flush mechanism the way a Hibernate-parsed HQL/JPQL query does.

When JDBC needs to see pending ORM changes:

~~~java
Product product = session.find(Product.class, productId);
product.changeStockQuantity(12);

session.flush();

Integer databaseValue =
    session.doReturningWork(connection -> {
        try (PreparedStatement statement =
                 connection.prepareStatement(
                     "SELECT stock_quantity FROM products WHERE id = ?"
                 )) {

            statement.setLong(1, productId);

            try (ResultSet rs = statement.executeQuery()) {
                if (!rs.next()) {
                    throw new IllegalStateException(
                        "Product does not exist"
                    );
                }
                return rs.getInt(1);
            }
        }
    });
~~~

**`flush()` is not `commit()`.** Flushing synchronizes pending SQL within the current transaction, yet those changes can still roll back.

### Why Not Auto-Flush on Every `doWork`?

Hibernate does not parse the contents of arbitrary JDBC statements inside callbacks to determine which tables touch the persistence context. Therefore, do not assume every `doWork` automatically flushes the Session before handing over the connection.

Flush explicitly only where ordering between pending ORM changes and JDBC work is required. Avoid calling flush unconditionally after every setter, as that increases round trips and hinders JDBC batching.

## 11. After JDBC UPDATE: Managed Entities Can Retain Stale State

This is the most critical warning when mixing direct JDBC with ORM.

~~~java
Product product = session.find(Product.class, productId);

// Entity is managed, stockQuantity = 20.

session.doWork(connection -> {
    try (PreparedStatement statement =
             connection.prepareStatement(
                 "UPDATE products " +
                 "SET stock_quantity = 15 " +
                 "WHERE id = ?"
             )) {

        statement.setLong(1, productId);
        statement.executeUpdate();
    }
});

// product.getStockQuantity() may still return 20.
~~~

Hibernate **does not automatically update managed Java fields** when a JDBC UPDATE changes the underlying row. The persistence context still holds the old snapshot and field values.

Worse, if the entity later becomes dirty from changing another field, Hibernate can issue a SQL UPDATE writing columns from stale state—depending on static/dynamic update mapping—and accidentally overwrite the JDBC change.

### Strategy A — Refresh the Entity After JDBC

If the entity must still be used inside the transaction:

~~~java
session.doWork(connection -> {
    try (PreparedStatement statement =
             connection.prepareStatement(
                 "UPDATE products " +
                 "SET stock_quantity = stock_quantity + 1 " +
                 "WHERE id = ?"
             )) {

        statement.setLong(1, productId);
        statement.executeUpdate();
    }
});

session.refresh(product);
~~~

`refresh` reloads values from the database into the managed entity and updates state per the provider.

**Note:** `refresh` can overwrite unflushed Java edits on that entity. If there are important pending changes, define the order: flush them before JDBC, or pick another flow.

### Strategy B — Clear and Reload

~~~java
session.flush(); // If pending ORM changes must be preserved.

session.doWork(connection -> {
    // Modify data directly.
});

session.clear();

Product reloaded =
    session.find(Product.class, productId);
~~~

`clear()` detaches **all managed entities** in the Session. Its scope is broad; use it when discarding all current managed state or processing controlled batches.

If only one entity was affected, `refresh(product)` or `detach(product)` plus reload has narrower scope, though the right choice still depends on pending changes and caching.

### Strategy C — Avoid Updating the Same Row via Both ORM and JDBC

If a workflow can be designed so one piece of data is mutated by a single write path, avoid alternating between managed entities and direct JDBC UPDATEs on the same row. This eliminates accidental dirty-checking overwrites.

## 12. JDBC Bypasses and Second-Level Cache

The persistence context is the Session's first-level cache, while Hibernate may also enable **second-level cache** or query cache.

Direct SQL:

~~~java
session.doWork(connection -> {
    try (PreparedStatement statement =
             connection.prepareStatement(
                 "UPDATE products SET stock_quantity = ? WHERE id = ?"
             )) {

        statement.setInt(1, 50);
        statement.setLong(2, productId);
        statement.executeUpdate();
    }
});
~~~

does not necessarily tell Hibernate which entity/collection/cache regions changed. If `Product` is cached in the second-level cache, other contexts can read stale values until the cache is refreshed or invalidated via an appropriate strategy.

Hibernate provides cache eviction APIs:

~~~java
sessionFactory.getCache().evictEntityData(
    Product.class,
    productId
);
~~~

This illustrates evicting a single entity cache entry. Other cache regions, collection caches, or query caches may require separate handling. Exact APIs and strategies depend on mapping/version/provider.

**Refreshing an entity in one Session does not clear caches across all nodes.** For bulk JDBC writes or distributed systems, design cache invalidation aligned with write paths and transaction consistency.

## 13. JDBC Does Not Automatically Apply All Entity Lifecycle Mechanisms

A JDBC statement:

~~~sql
UPDATE products SET stock_quantity = stock_quantity - 1 WHERE id = ?;
~~~

bypasses Hibernate's normal entity dirty checking. Mechanisms that may be bypassed include:

- Entity callbacks such as `@PreUpdate` or `@PostUpdate`.
- Hibernate event listeners/interceptors for entity updates.
- Automatic `@Version` increments per standard ORM rules.
- Entity-level validation integrated with the ORM lifecycle.
- Soft-delete mappings and filters that applications normally rely on.
- Tenant/row-level predicates injected automatically by the ORM.
- Audit frameworks tied to the entity lifecycle.
- Cache and managed-entity synchronization.

This **does not mean JDBC bypasses database constraints/triggers**. Unique constraints, FKs, CHECKs, triggers, row-level security, and transaction isolation in the database remain enforced.

### Why Is `@Version` Especially Important?

If `Product` has:

~~~java
@Version
private Long version;
~~~

Hibernate normally generates SQL UPDATEs with a version predicate for optimistic locking. A manual JDBC UPDATE does not automatically check or increment version unless written into the SQL.

If the business requires optimistic locking, design it explicitly:

~~~sql
UPDATE products
SET stock_quantity = ?,
    version = version + 1
WHERE id = ?
  AND version = ?;
~~~

Then inspect the affected row count. You still need refresh/evict/entity-state handling; adding a version predicate alone does not synchronize the persistence context.

Never apply direct JDBC writes to entities with critical soft-delete, multi-tenancy, or auditing rules without knowing every invariant that must be preserved.

## 14. The Connection Belongs to the Session; the Callback Only Borrows It

From a resource perspective, the callback receives a reference to `java.sql.Connection`.

**The application should close:**

- `PreparedStatement` or `Statement` created inside the callback.
- `CallableStatement` created inside the callback.
- `ResultSet` created inside the callback.
- Driver-specific resources owned by the callback, per library rules.

**The application should not close or control:**

- The `Connection` supplied by the Session.
- The transaction managed by Hibernate/Spring/JTA.
- The Session outside the callback, unless the outer caller owns it and its lifecycle is ending properly.

Wrong:

~~~java
session.doWork(connection -> {
    connection.setAutoCommit(false);
    // ...
    connection.commit();
    connection.close();
});
~~~

Right:

~~~java
session.doWork(connection -> {
    try (PreparedStatement statement =
             connection.prepareStatement(sql)) {
        // Bind and execute.
    }
});
~~~

### Why Never Change `autoCommit`?

When Hibernate and the transaction coordinator manage the connection, calling `setAutoCommit(true)` or `commit()` can commit pending SQL unintentionally. Under JDBC, switching auto-commit mode during an active transaction can force a commit.

This breaks the expectation that the service transaction can roll back all changes together. To commit or roll back, use transaction APIs **outside the callback**.

## 15. `doReturningWork` Does Not Allow Resources to Outlive the Callback

A strict design rule:

> Return **data values detached from JDBC**, never a live cursor, statement, or connection.

Appropriate:

~~~java
String name = session.doReturningWork(connection -> {
    try (PreparedStatement statement =
             connection.prepareStatement(
                 "SELECT name FROM products WHERE id = ?"
             )) {

        statement.setLong(1, productId);

        try (ResultSet rs = statement.executeQuery()) {
            return rs.next() ? rs.getString(1) : null;
        }
    }
});
~~~

Inappropriate:

~~~java
Connection borrowed = session.doReturningWork(
    connection -> connection
);
~~~

Never retain a Session-managed `Connection` for use after the callback finishes. Depending on connection release mode, transaction lifecycle, and session scope, that reference can become invalid or be recycled by the pool.

Similarly, returning an `InputStream`/`Blob` tied to an open `ResultSet` causes failures when JDBC resources close. When reading LOB contents, read/materialize them within a valid scope or design a streaming callback with explicit transaction boundaries.

## 16. Using `CallableStatement` with Stored Procedures

One main reason to drop down to direct JDBC is procedures with special syntax or parameter handling.

~~~java
session.doWork(connection -> {
    try (CallableStatement call =
             connection.prepareCall("{ call recalculate_stock(?) }")) {

        call.setLong(1, productId);
        call.execute();
    }
});
~~~

`{ call ... }` is JDBC escape syntax; actual procedure and parameter handling depend on the database. If the procedure has an `OUT` parameter:

~~~java
Integer resultCode =
    session.doReturningWork(connection -> {

        try (CallableStatement call =
                 connection.prepareCall(
                     "{ call check_inventory(?, ?) }"
                 )) {

            call.setLong(1, productId);
            call.registerOutParameter(2, Types.INTEGER);
            call.execute();

            return call.getInt(2);
        }
    });
~~~

This is a conceptual example. Databases handle functions, procedures, `OUT` parameters, and `REF_CURSOR` differently; use a compatible JDBC driver and syntax.

### When to Use `StoredProcedureQuery` Instead of `doWork`?

If the procedure can be invoked cleanly with standard JPA:

~~~java
StoredProcedureQuery query =
    em.createStoredProcedureQuery("recalculate_stock");

query.registerStoredProcedureParameter(
    "product_id",
    Long.class,
    ParameterMode.IN
);

query.setParameter("product_id", productId);
query.execute();
~~~

`StoredProcedureQuery` can reduce JDBC driver coupling. `doWork` is useful when direct control over `CallableStatement`, cursors, or driver-specific capabilities is needed that the ORM abstraction does not handle conveniently.

## 17. Using JDBC Batching Inside a Callback

When sending many similar commands to the database:

~~~java
session.doWork(connection -> {
    String sql = """
        INSERT INTO inventory_events (
            product_id, delta, description
        ) VALUES (?, ?, ?)
        """;

    try (PreparedStatement statement =
             connection.prepareStatement(sql)) {

        for (InventoryChange change : changes) {
            statement.setLong(1, change.productId());
            statement.setInt(2, change.delta());
            statement.setString(3, change.reason());
            statement.addBatch();
        }

        int[] counts = statement.executeBatch();
        // Inspect counts if business logic needs per-item verification.
    }
});
~~~

`InventoryChange` represents an application DTO/record holding `productId`, `delta`, and `reason`. This snippet does not add batch sizing or retries itself.

### Batch Notes

- The JDBC driver and database determine how batching is optimized.
- `executeBatch()` can throw `BatchUpdateException` carrying update counts for processed statements.
- Never assume all statements succeeded if a mid-batch error occurred.
- If atomicity is required, keep the callback in a shared transaction and roll back on batch failure.
- Hibernate ORM batching has its own APIs/mechanisms; manual JDBC batching is not managed by the ORM action queue.
- If the batch updates entity-mapped tables, manage the persistence context and caches as with any direct JDBC write.

For huge volumes, chunk batches and transactions according to business invariants. Never split an operation requiring atomicity into separate transactions solely to shrink batch size.

## 18. Retrieving Generated Keys via JDBC

To obtain database-generated IDs, JDBC offers `Statement.RETURN_GENERATED_KEYS`:

~~~java
Long eventId =
    session.doReturningWork(connection -> {

        String sql = """
            INSERT INTO inventory_events (
                product_id, delta, description
            ) VALUES (?, ?, ?)
            """;

        try (PreparedStatement statement =
                 connection.prepareStatement(
                     sql,
                     Statement.RETURN_GENERATED_KEYS
                 )) {

            statement.setLong(1, productId);
            statement.setInt(2, delta);
            statement.setString(3, reason);

            int affected = statement.executeUpdate();
            if (affected != 1) {
                throw new SQLException(
                    "Failed to create inventory event"
                );
            }

            try (ResultSet keys =
                     statement.getGeneratedKeys()) {

                if (!keys.next()) {
                    throw new SQLException(
                        "Driver did not return generated key"
                    );
                }

                return keys.getLong(1);
            }
        }
    });
~~~

This is a standard JDBC API, though generated-key support varies by driver and DDL. On PostgreSQL, `INSERT ... RETURNING id` can be used with PostgreSQL-specific native SQL syntax. Never assume every database supports both approaches identically.

If an entity already has a standard ORM mapping and ID generator, `persist` is usually simpler. Drop to JDBC only when there is a specific reason.

## 19. JDBC Metadata and Driver-Specific Features

`doReturningWork` is useful for inspecting `DatabaseMetaData` or technical capabilities unavailable through HQL:

~~~java
String databaseProduct =
    session.doReturningWork(connection ->
        connection.getMetaData().getDatabaseProductName()
    );
~~~

Or:

~~~java
int maxColumns =
    session.doReturningWork(connection ->
        connection.getMetaData()
                  .getMaxColumnsInSelect()
    );
~~~

Avoid querying metadata on every request to make static schema decisions; such checks typically belong at bootstrap, diagnostics, or configuration time.

### Driver-Specific APIs

Some JDBC drivers support `Connection.unwrap(VendorConnection.class)` or proprietary methods. When genuinely needed, a callback can access the Session's connection and unwrap per the JDBC contract.

Keep in mind when doing so:

- Code becomes tied to a specific driver.
- Verify the connection pool proxy supports unwrapping.
- Never retain the vendor connection past the callback/session.
- Never alter the transaction/session lifecycle.
- Resource handling and feature support may vary across environments.

Prefer portable SQL/JPA/Hibernate APIs whenever they are sufficient.

## 20. Temporary Tables and Connection Scope

Temporary tables typically follow database connection/session semantics, though exact details depend on the DB.

~~~java
session.doWork(connection -> {
    try (Statement statement =
             connection.createStatement()) {

        statement.execute(
            "CREATE TEMP TABLE temp_product_ids (id BIGINT)"
        );
    }
});
~~~

The snippet above may not run verbatim on every dialect. In some databases, temporary tables live for the database session/connection or are dropped on transaction commit or connection close depending on DDL options.

The benefit of `doWork` is that the callback uses the connection Hibernate Session holds, so subsequent SQL in the right scope can access the temporary table per DB rules. Still, be cautious:

- Hibernate's connection acquisition/release mode can change how long a connection is held.
- Pools can reuse physical connections across requests.
- If a temp table persists past a transaction, clean it up properly.
- Separate statements are not guaranteed to reuse the same physical connection if session/transaction lifecycle changes.
- Transactional DDL behavior differs across databases.

Never use temporary tables without understanding the transaction and connection scoping of your database.

## 21. `EntityManager` and `Session`: Obtaining Hibernate's API from JPA

In JPA applications, unwrap `EntityManager` to obtain the Hibernate `Session`:

~~~java
import jakarta.persistence.EntityManager;
import org.hibernate.Session;

Session session = entityManager.unwrap(Session.class);

session.doWork(connection -> {
    try (PreparedStatement statement =
             connection.prepareStatement(
                 "INSERT INTO inventory_events " +
                 "(product_id, delta, description) " +
                 "VALUES (?, ?, ?)"
             )) {

        statement.setLong(1, productId);
        statement.setInt(2, delta);
        statement.setString(3, reason);
        statement.executeUpdate();
    }
});
~~~

This approach **depends on Hibernate** as the JPA provider. With other providers, `unwrap(Session.class)` is non-portable and can fail.

A newer feature in **Jakarta Persistence 3.2** is working directly with JDBC connections via `EntityManager.runWithConnection(...)` and `callWithConnection(...)` when supported by the provider. Those APIs share the same purpose as `doWork` and `doReturningWork` while belonging to Jakarta Persistence 3.2.

Conceptual example on a Jakarta Persistence 3.2 stack:

~~~java
entityManager.runWithConnection(connection -> {
    try (PreparedStatement statement =
             connection.prepareStatement(
                 "INSERT INTO inventory_events " +
                 "(product_id, delta, description) " +
                 "VALUES (?, ?, ?)"
             )) {

        statement.setLong(1, productId);
        statement.setInt(2, delta);
        statement.setString(3, reason);
        statement.executeUpdate();
    }
});
~~~

On Jakarta Persistence 3.1 and earlier, do not assume those APIs exist. When explicitly targeting Hibernate, `unwrap(Session.class)` and `doWork` are the standard path.

## 22. Spring `@Transactional` and `doWork`

In Spring Data JPA, transactions are typically Spring-managed. Service pattern:

~~~java
@Service
public class InventoryService {

    @PersistenceContext
    private EntityManager entityManager;

    @Transactional
    public int recordEvent(
        long productId,
        int delta,
        String description
    ) {
        Session session =
            entityManager.unwrap(Session.class);

        return session.doReturningWork(connection -> {
            String sql = """
                INSERT INTO inventory_events (
                    product_id, delta, description
                ) VALUES (?, ?, ?)
                """;

            try (PreparedStatement statement =
                     connection.prepareStatement(sql)) {

                statement.setLong(1, productId);
                statement.setInt(2, delta);
                statement.setString(3, description);

                return statement.executeUpdate();
            }
        });
    }
}
~~~

This snippet assumes Hibernate is the JPA provider, the transaction manager is configured properly, and Spring/JPA/JDBC imports are present.

Keep in mind:

- `@Transactional` wraps the service entry point, not inside the JDBC lambda.
- Never call `session.beginTransaction()` inside an active Spring transaction.
- Never call `connection.commit()` or `rollback()`.
- If the callback fails and the exception exits the service, Spring rolls back per rollback rules.
- If an exception is caught and swallowed, the transaction may commit prior changes depending on rollback-only state.
- Self-invocation of a `@Transactional` method under Spring proxy mode typically does not trigger a new interceptor.

If an application uses `DataSourceTransactionManager` and Hibernate/JPA with incompatible transaction strategies, fix the transaction manager configuration rather than bridging connections manually.

## 23. Where Does `SQLException` Go?

Inside a JDBC callback:

~~~java
session.doWork(connection -> {
    try (PreparedStatement statement =
             connection.prepareStatement(sql)) {
        statement.executeUpdate();
    }
});
~~~

`PreparedStatement.executeUpdate()` can throw `SQLException`. `Work.execute` declares this exception. Hibernate may catch and translate it into an appropriate `HibernateException`/`JDBCException`.

Consequently, callers should not assume catching raw `SQLException` directly works:

~~~java
try {
    session.doWork(connection -> {
        // JDBC work may throw SQLException.
    });
} catch (RuntimeException ex) {
    // Handle error at the transaction boundary.
    throw ex;
}
~~~

**Never swallow an exception from JDBC work and proceed to commit** if the failure leaves business state inconsistent.

Some SQL errors can also put the database transaction into an aborted state requiring rollback (e.g., PostgreSQL after a failed SQL statement in a transaction without an appropriate savepoint). After a serious persistence failure, roll back, close/discard the Session per Hibernate rules, and start a fresh transaction if retrying.

### Preserve the Root Cause

When Hibernate wraps `SQLException`, the exception chain can include `SQLState`, vendor error codes, and the SQL string. Preserve the full exception chain when logging diagnostics.

Never write full SQL bind values to logs if they contain personal data, secrets, or sensitive business fields.

## 24. When to Use `createNativeQuery` Instead of `doWork`?

If you just need to run raw SQL and map results, JPA/Hibernate **already provides native queries**.

Example:

~~~java
List<Object[]> rows = entityManager.createNativeQuery(
    """
    SELECT id, sku, stock_quantity
    FROM products
    WHERE stock_quantity < :threshold
    """
)
.setParameter("threshold", 10)
.getResultList();
~~~

Or update:

~~~java
int updated = entityManager.createNativeQuery(
    """
    UPDATE products
    SET stock_quantity = stock_quantity + :delta
    WHERE id = :id
    """
)
.setParameter("delta", 5)
.setParameter("id", productId)
.executeUpdate();
~~~

Native queries can be more convenient than `doWork` because:

- They offer direct named/positional parameter binding APIs.
- They support entity/scalar/DTO result mapping per provider.
- You do not manually close JDBC `Statement` and `ResultSet` objects.
- The provider may support flush/query synchronization, especially when affected tables are known.

However, **native queries do not automatically update managed entities altered by direct SQL UPDATEs**, and must not be confused with dirty checking or entity lifecycle callbacks. You still must manage the context/cache on bulk/native mutations.

### API Selection Table

| Task | Usually Preferred API |
|---|---|
| CRUD on a mapped entity | `EntityManager`/`Session` and entity lifecycle |
| Querying entities with conditions | JPQL/HQL/Criteria |
| Specialized SQL without needing low-level JDBC APIs | `createNativeQuery` |
| Standard stored procedures | `StoredProcedureQuery` when sufficient |
| Callbacks needing `PreparedStatement`/`ResultSet` directly | `doWork`/`doReturningWork` |
| Returning scalars/DTOs from JDBC | `doReturningWork` |
| JDBC metadata or driver-specific APIs | `doReturningWork` or `doWork` |
| Custom JDBC batching | `doWork` |
| Large read-only streaming | Consider JDBC callback in transaction, paging, or suitable streaming API |
| Bulk update/delete on mapped entities | Evaluate JPQL bulk DML, native queries, or JDBC + cache effects |

Principle: **use the highest abstraction that meets the requirement without hiding critical behavior**. Do not use `doWork` merely to write raw SQL when `createNativeQuery` handles it cleanly.

## 25. How Does `doWork` Differ from `session.getJdbcCoordinator()`?

Hibernate has internal SPIs managing JDBC connections and statements. Application code might spot internal classes like the JDBC coordinator, logical connection, or connection access internals.

Do not rely on internal SPIs for everyday JDBC work. `Session.doWork` and `doReturningWork` are public APIs with clearly managed callback scopes.

Benefits:

- Less coupling to Hibernate internals.
- No manual extraction of connections from private SPIs.
- Works seamlessly with Hibernate-managed connection acquisition/release strategies.
- Keeps JDBC resource scopes clear.

Without a specific framework-integration reason, never pull `Connection`s out of internal service registries or via reflection hacks to run JDBC.

## 26. Transaction Isolation and Locking Still Apply

JDBC work uses the connection participating in the transaction, so database isolation and locking behavior still govern execution.

Example:

~~~java
Long count = session.doReturningWork(connection -> {
    try (PreparedStatement statement =
             connection.prepareStatement(
                 "SELECT COUNT(*) FROM products WHERE stock_quantity = 0"
             );
         ResultSet rs = statement.executeQuery()) {

        rs.next();
        return rs.getLong(1);
    }
});
~~~

Results depend on transaction isolation and concurrent modifications.

With `SELECT ... FOR UPDATE`:

~~~java
session.doWork(connection -> {
    try (PreparedStatement statement =
             connection.prepareStatement(
                 "SELECT id FROM products WHERE id = ? FOR UPDATE"
             )) {

        statement.setLong(1, productId);

        try (ResultSet rs = statement.executeQuery()) {
            if (!rs.next()) {
                throw new SQLException(
                    "Product not found"
                );
            }
        }
    }
});
~~~

Locks normally bind to the transaction, not the lifetime of the lambda callback. After the callback returns, the outer transaction stays active and holds locks until released by the database under its isolation rules.

However, never change isolation via `connection.setTransactionIsolation(...)` mid-transaction when Hibernate manages the connection. Configure isolation at the transaction boundary API.

## 27. Multi-Tenancy and Data Security

In multi-tenant systems, Hibernate may automatically inject tenant conditions/filters into HQL, route per-tenant schemas, or select per-tenant connections.

Direct JDBC:

~~~sql
SELECT * FROM products WHERE id = ?;
~~~

does not automatically apply Hibernate tenant filters. If the table uses `tenant_id` and the application relies on Hibernate filters to prevent cross-tenant reads, a JDBC statement omitting the tenant predicate can **return unauthorized data**.

Checks to perform:

- Is tenancy isolated by schema, database, row filter, or a hybrid?
- Does the Session-provided connection point to the right schema/tenant?
- Must the JDBC SQL explicitly include `tenant_id = ?` and bind the tenant ID?
- Is database row-level security enabled and tested?
- Does it bypass soft-delete flags, active flags, or authorization checks?

**`doWork` is low-level access.** It does not automatically enforce invariants handled by the ORM or service layer. Never let direct queries bypass permissions simply because the connection is already inside a transaction.

## 28. Logging and Observing Direct SQL

In Hibernate, ORM-generated SQL typically appears under logger `org.hibernate.SQL`. By contrast, JDBC statements created manually inside callbacks **do not necessarily pass through Hibernate's SQL logger** like Hibernate queries.

For example:

~~~properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
~~~

can reveal ORM SQL, yet do not assume it logs every manual JDBC statement.

To observe direct JDBC, use:

- Controlled structured logging in repositories/services.
- Properly configured DataSource proxies or observability instrumentation.
- Database query logs or tracing.
- `EXPLAIN` execution plans for specific queries.
- Metrics covering round trips, duration, row counts, and pool usage.

Never enable sensitive bind-parameter logging in production without protective masking/policies.

## 29. Never Use JDBC Callbacks for Unbounded Long-Running Work

Callbacks run inside an active Session/transaction. Running millions of operations, calling external HTTP APIs, or waiting on user input inside a callback holds the connection open and can exhaust the connection pool.

Inappropriate example:

~~~java
session.doWork(connection -> {
    // Avoid waiting on slow HTTP calls or user input here.
    externalService.callRemoteApi();

    // And only then using JDBC.
});
~~~

Instead:

- Prepare pure Java data before opening the transaction when no DB access is needed.
- Open transactions close to actual SQL reads/writes.
- Keep JDBC work concise and close resources promptly.
- Commit/roll back quickly.
- For bulk work, use controlled batching/streaming aligned with invariants.
- For external side effects needing consistency, consider outbox patterns and idempotent retries.

`doWork` is not an async or background-worker tool. Callbacks run synchronously in the current call; never hold onto a `Connection` and hand it to another thread.

## 30. `doWork` vs. External JDBC `Connection`

These two approaches have different semantics.

**Approach A — Borrow Hibernate's managed connection:**

~~~java
session.doWork(connection -> {
    // JDBC work joins the current Session/transaction context.
});
~~~

**Approach B — Acquire a fresh connection yourself:**

~~~java
try (Connection connection =
         dataSource.getConnection()) {

    // May be a separate connection/transaction.
}
~~~

Under Spring/JTA, a `DataSource` can return a connection enlisted in the transaction depending on configuration, yet **you cannot assume by default** it shares the same physical connection or ORM context. When you need the exact connection the Session uses, `doWork` is the API built for that purpose.

Crucially, avoid:

- An ORM transaction writing `Product`.
- A separate JDBC connection writing `inventory_events` and committing independently.
- The ORM transaction rolling back due to failure.
- The audit record on the separate JDBC connection remaining committed.

That is an atomicity bug caused by two uncoordinated connections/transactions.

## 31. Integrating Hibernate APIs with a Unit of Work

A service combining both write paths can organize them cleanly:

~~~java
public void updateStockWithAudit(
    Session session,
    Long productId,
    int newQuantity,
    int delta,
    String reason
) {
    Product product = session.find(Product.class, productId);

    if (product == null) {
        throw new IllegalArgumentException(
            "Product does not exist"
        );
    }

    product.changeStockQuantity(newQuantity);

    // If a JDBC procedure needs to read the new stock:
    session.flush();

    session.doWork(connection -> {
        String sql = """
            INSERT INTO inventory_events (
                product_id, delta, description
            ) VALUES (?, ?, ?)
            """;

        try (PreparedStatement statement =
                 connection.prepareStatement(sql)) {

            statement.setLong(1, productId);
            statement.setInt(2, delta);
            statement.setString(3, reason);
            statement.executeUpdate();
        }
    });
}
~~~

This method **does not open or close a transaction itself**, because it is designed to run under the caller's transaction boundary.

Caller:

~~~java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();

    try {
        updateStockWithAudit(
            session,
            productId,
            newQuantity,
            delta,
            reason
        );

        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
}
~~~

Design points:

- One layer owns the transaction.
- One method implements the business logic.
- JDBC work borrows the Session's connection.
- ORM changes flush before JDBC needs to read fresh data.
- There is no JDBC update on the same `Product` row in the audit example, avoiding managed-state conflicts.
- The transaction ends explicitly on success or failure.

## 32. Common Errors and Resolutions

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| `session.doWork` rejects lambda | Wrong Session/API version or import | Use `org.hibernate.Session` and matching version interface |
| SQL runs, but another tx does not see data | Uncommitted or isolation prevents reading | Check transaction boundaries |
| JDBC callback reads stale value of edited entity | ORM has not flushed pending changes | `session.flush()` before JDBC read when needed |
| Managed entity keeps old value after JDBC UPDATE | JDBC bypassed persistence context | Intentional `refresh`/`clear`/reload |
| JDBC UPDATE overwritten on later flush | ORM holds stale snapshot/state and emits update | Avoid dual writes on same row; proper flush/refresh order |
| `@PreUpdate` does not run | JDBC UPDATE bypassed entity lifecycle | Use ORM or execute required logic explicitly |
| `@Version` does not increment after JDBC UPDATE | Manual SQL skipped ORM rules | Design explicit version check/increment |
| Second-level cache holds stale data | JDBC bypassed entity-mapping invalidation | Evict affected cache regions/entries at the right time |
| Connection pool exhausted | Callback leaked Statement/ResultSet or held connection too long | try-with-resources, shorten transaction duration |
| Connection closed mid-transaction | Callback called `connection.close()` | Never close borrowed Connection |
| Transaction committed prematurely | Callback called `commit()`/`setAutoCommit(true)` | Let transaction coordinator manage boundaries |
| JDBC returns `ResultSet` outside and fails | `ResultSet` outlived callback/connection scope | Materialize DTOs inside callback |
| Native SQL suffers SQL injection | Direct concatenation of user input into SQL | `PreparedStatement` and whitelisted identifiers |
| SQL missing from Hibernate SQL logger | Direct JDBC bypasses Hibernate query engine | Appropriate logging/proxy/DB tracing |
| Cross-tenant data leaked | Missing tenant filter or row constraint | Enforce tenant/authorization in SQL |
| Root `SQLException` lost when wrapped | Exception cause discarded | Preserve chain and `SQLState` in diagnostics |
| Bulk JDBC write leaves query cache stale | Direct JDBC bypassed ORM cache synchronization | Apply appropriate cache invalidation policy |

## 33. Workflow for Choosing Between ORM, Native Queries, and JDBC Work

~~~mermaid
flowchart TD
    A["Database access need"] --> B{"Can Entity/HQL/Criteria handle it?"}
    B -- "Yes" --> C["Prefer ORM / JPQL / HQL"]
    B -- "No" --> D{"Only need raw SQL with bind/result mapping?"}
    D -- "Yes" --> E["Native query / StoredProcedureQuery"]
    D -- "No" --> F{"Need low-level JDBC APIs?"}
    F -- "No" --> E
    F -- "Yes" --> G{"Need to return a value to caller?"}
    G -- "Yes" --> H["Session.doReturningWork"]
    G -- "No" --> I["Session.doWork"]
    H --> J["Borrow Connection; close Statement/ResultSet"]
    I --> J
    J --> K["Transaction boundary outside callback"]
    K --> L["Handle flush, stale state, cache, tenant/security"]
    E --> L
    C --> M["Verify SQL, transactions, and performance"]
    L --> M
~~~

This diagram helps avoid both extremes: forcing everything through ORM even when JDBC is clearer, or moving everything to raw JDBC and losing Hibernate's entity-management benefits.

## 34. Scenario Exercises

**Exercise 1 — Writing an audit row via JDBC.** A service only needs to INSERT one inventory event row and needs no return value. Which API?

**Answer:** `Session.doWork` with `PreparedStatement`, inside a Session/framework-managed transaction.

**Exercise 2 — Returning updated row count.** A service must verify a conditional UPDATE affected exactly one row. Which API?

**Answer:** `doReturningWork`, because the callback can return the `executeUpdate()` row count.

**Exercise 3 — Returning a `ResultSet`.** Can you return a `ResultSet` out of the callback for the controller to read?

**Answer:** No. `ResultSet` depends on `Statement`/`Connection` and resource scopes. Read the rows and return a DTO/List inside the callback.

**Exercise 4 — Entity just modified via ORM.** A JDBC SELECT runs right after a setter yet reads the old value. Why?

**Answer:** Hibernate has not flushed the pending entity update. If JDBC needs the new DB value, flush before the callback in the active transaction.

**Exercise 5 — JDBC UPDATE on a managed `Product`.** Why is `product.getStockQuantity()` still stale?

**Answer:** JDBC bypasses the persistence context. Refresh/reload or avoid dual writes on the same row.

**Exercise 6 — Closing Connection inside callback.** Is it valid because the JDBC work is finished?

**Answer:** No. The Connection belongs to Hibernate Session/transaction coordinator; the callback only borrows it. Close only resources created by the callback.

**Exercise 7 — Calling `connection.commit()` inside `doWork`.** Should you commit the SQL you just ran?

**Answer:** No. That can commit other operations in the same transaction and break service rollback semantics.

**Exercise 8 — Does direct SQL fire `@PreUpdate`?**

**Answer:** Not via the normal entity lifecycle. JDBC mutations bypass entity dirty checking and callbacks.

**Exercise 9 — `Product` has `@Version`.** What is the risk of a JDBC UPDATE changing stock without checking/incrementing version?

**Answer:** It bypasses ORM optimistic locking, increasing lost-update or inconsistent-state risks. Write explicit version semantics in SQL or use the ORM.

**Exercise 10 — Using Spring `@Transactional`.** Should you also call `session.beginTransaction()`?

**Answer:** No. When Spring manages the transaction, never start a separate Hibernate/JDBC transaction inside the callback.

**Exercise 11 — Stored procedure with an `OUT` parameter.** Choose `doWork` or `doReturningWork`?

**Answer:** If the caller needs the `OUT` value, `doReturningWork` with `CallableStatement` fits. If JPA `StoredProcedureQuery` satisfies the contract, prefer that API.

**Exercise 12 — Reading JDBC metadata only.** Which API?

**Answer:** `doReturningWork` to return values such as the database product name or other metadata.

**Exercise 13 — Direct JDBC modifies many cached entities.** Does refreshing one entity guarantee system-wide cache accuracy?

**Answer:** No. You need an eviction/invalidation strategy for second-level caches, query caches, related entities, and other transactions.

**Exercise 14 — Native query already runs the SQL.** Must you rewrite it with `doWork`?

**Answer:** No. If you only need SQL plus parameter/result mapping, `createNativeQuery` is usually simpler. `doWork` is for cases genuinely needing low-level JDBC APIs.

## 35. Pre-Usage Checklist for JDBC Callbacks

- Do we genuinely need a lower-level JDBC API than `createNativeQuery` or `StoredProcedureQuery`?
- Is the Session participating in an appropriate transaction?
- Does the callback return a value to the caller? Choose `doWork` or `doReturningWork`.
- Are `PreparedStatement` and safe parameter binding used?
- Are all `Statement`/`ResultSet` objects closed inside the callback?
- Have we avoided closing `Connection` or calling `commit`/`rollback`/`setAutoCommit`?
- Are there pending ORM changes needing `flush` before JDBC runs?
- Does JDBC modify rows currently held by managed entities?
- Are `refresh`/`clear`/reload and second-level cache handling addressed?
- Does direct SQL bypass `@Version`, soft delete, tenant filters, callbacks, or authorization?
- Does the transaction run too long or hold a connection during external I/O?
- Are `SQLException`s handled to roll back and discard the Session properly?
- Are integration tests against the real database/dialect in place to verify behavior?

## 36. Summary

**`Session.doWork` and `Session.doReturningWork` are Hibernate's official entry points for executing JDBC on the Connection managed by a Session.** They do not turn JDBC into entity operations and do not automatically handle ORM lifecycle or caching concerns.

Key takeaways:

1. **Use `doWork` when no return value is needed**, and **`doReturningWork` when returning a value**.
2. **The `Connection` is borrowed from the Session**, so JDBC work participates in the Session's active connection/transaction context.
3. **Never close the `Connection` or call `commit`/`rollback`** inside the callback.
4. **Close `PreparedStatement`, `CallableStatement`, and `ResultSet`** created by the callback with try-with-resources.
5. **JDBC does not auto-flush ORM changes**. Flush before the callback when SQL must read recent ORM edits.
6. **Direct JDBC writes do not auto-update the persistence context**. Apply `refresh`/`clear`/reload and cache invalidation as required.
7. **Raw SQL bypasses the entity lifecycle**, including callbacks, validation, versioning, and ORM filters.
8. **`createNativeQuery` suffices for ordinary native SQL**; `doWork` is only needed when low-level JDBC access is required.
9. **In Spring/JPA, obtain the Hibernate `Session` via `unwrap(Session.class)`** and use framework transactions; on Jakarta Persistence 3.2, standard JDBC connection callbacks also exist when supported by the provider.
10. **Data correctness and safety outweigh dodging abstractions**: transactions, authorization, multi-tenancy, caching, and concurrency must all be explicitly designed.

When JDBC is truly required, keep callbacks small, transaction boundaries clear, and resource ownership strict. This approach lets you harness low-level JDBC capabilities while continuing to rely on Hibernate to manage the majority of entities and business logic.

## References

- [Hibernate ORM 7.2 — SharedSessionContract: doWork / doReturningWork](https://docs.hibernate.org/orm/7.2/javadocs/org/hibernate/SharedSessionContract.html)
- [Hibernate ORM — A Short Guide: Interacting directly with JDBC](https://docs.hibernate.org/stable/orm/introduction/html_single/)
- [Hibernate ORM User Guide — JDBC callbacks](https://docs.hibernate.org/orm/8.0/userguide/html_single/)
- [Hibernate ORM User Guide — Flushing](https://docs.hibernate.org/orm/7.2/userguide/html_single/)
