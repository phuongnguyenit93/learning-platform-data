# Distinguishing ResultSet Updates from Explicit SQL Update Statements in JDBC

With **JDBC**, many developers are used to reading data via `PreparedStatement.executeQuery()`, obtaining a `ResultSet`, and then executing a separate `UPDATE` statement to modify rows. Fewer realize that JDBC also has an **updatable `ResultSet`**: the cursor both reads rows and can call `updateXxx(...)` and `updateRow()` to request writing changes back to the database.

Both techniques serve CRUD operations, yet they **are not equivalent in portability, control over update conditions, concurrent conflict detection, and operational cost**. A `ResultSet` requested as updatable may be downgraded by the driver to read-only. Even when it succeeds, the SQL statement the driver executes on the application's behalf does not necessarily share the same conditions and conflict handling as an explicit `UPDATE ... WHERE ...` written by the developer.

This lesson belongs to the **Advanced ResultSets** chapter of the **JDBC** module. The goal is to understand `CONCUR_UPDATABLE`, `updateXxx()`, `updateRow()`, `deleteRow()`, and `insertRow()` accurately and compare them against `PreparedStatement.executeUpdate()`. Through examples with `Connection`, `DataSource`, parameterized SQL, transactions, and optimistic locking, you will learn how to choose the update method suited to your environment and business requirements.

## 1. Two Data-Writing Paths in JDBC

Suppose an application manages product prices. Sample table:

```sql
CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    name VARCHAR(150) NOT NULL,
    price DECIMAL(12, 2) NOT NULL,
    version BIGINT NOT NULL
);

INSERT INTO products (id, name, price, version)
VALUES (101, 'Notebook', 50000.00, 1);
```

Numeric syntax and table definitions here are illustrative; they may need adjustment for your DBMS. `version` is an application-managed column used to support concurrent update control.

**Approach A — Updating through `ResultSet`:**

```text
Connection
   │
   ▼
PreparedStatement (CONCUR_UPDATABLE)
   │ executeQuery()
   ▼
ResultSet.next() → position on row with id = 101
   │
   ├─ updateBigDecimal("price", ...)
   │      (modified in ResultSet's update buffer)
   │
   └─ updateRow()
          └─ Driver executes update operation in database
```

**Approach B — Writing an explicit `UPDATE`:**

```text
Connection
   │
   ▼
PreparedStatement("UPDATE products SET price = ? WHERE id = ?")
   │ setBigDecimal(), setLong()
   ▼
executeUpdate()
   │
   └─ Database runs SQL → returns affected row count
```

The core difference is **who controls the write statement and its conditions**:

- With an updatable `ResultSet`, the application alters columns of the **row on which the cursor stands** and asks the driver to write them back. The driver decides the specific SQL/cursor mechanism to locate and update the row.
- With an explicit `UPDATE`, the application specifies the **table, column set, `WHERE` condition, and update expressions**, receiving the affected row count to verify the business contract.

Both are governed by database transactions, constraints, privileges, and locking mechanisms. The mere existence of `ResultSet.updateRow()` does not guarantee safe transactions or prevent lost updates when two requests edit the same record concurrently.

## 2. ResultSet Has Three Properties to Distinguish

A `ResultSet` has **type**, **concurrency**, and **holdability**. They are not the same attribute:

| Attribute | Typical JDBC values | Role |
| --- | --- | --- |
| **Type** | `TYPE_FORWARD_ONLY` | Cursor moves primarily forward via `next()`; usually simpler. |
| **Type** | `TYPE_SCROLL_INSENSITIVE` / `TYPE_SCROLL_SENSITIVE` | Enables scrolling or observing changes per driver semantics and support. |
| **Concurrency** | `CONCUR_READ_ONLY` | Disallows editing rows through the `ResultSet` update API. |
| **Concurrency** | `CONCUR_UPDATABLE` | Requests a `ResultSet` capable of updating selected rows. |
| **Holdability** | `CLOSE_CURSORS_AT_COMMIT` / `HOLD_CURSORS_OVER_COMMIT` | Specifies whether cursors stay open after `commit()` per driver support. |

**Scrollable does not mean updatable**. `TYPE_SCROLL_INSENSITIVE` concerns only cursor positioning and change sensitivity; modifying rows through `ResultSet` still requires `CONCUR_UPDATABLE`.

Request at statement creation time:

```java
String sql = "SELECT id, name, price, version FROM products WHERE id = ?";

try (PreparedStatement statement = connection.prepareStatement(
        sql,
        ResultSet.TYPE_FORWARD_ONLY,
        ResultSet.CONCUR_UPDATABLE)) {

    statement.setLong(1, 101L);

    try (ResultSet rs = statement.executeQuery()) {
        int actualConcurrency = rs.getConcurrency();
        int actualType = rs.getType();

        if (actualConcurrency != ResultSet.CONCUR_UPDATABLE) {
            throw new SQLFeatureNotSupportedException(
                    "Driver did not supply an updatable ResultSet");
        }

        // Start calling updateXxx() only after rs.next() returns true.
    }
}
```

This snippet assumes `connection` is owned by the calling layer and necessary `java.sql` types are imported. The driver may **reject** the request with `SQLException`/`SQLFeatureNotSupportedException` or **downgrade** the cursor to `CONCUR_READ_ONLY` and emit an `SQLWarning`. Therefore, do not conclude that `ResultSet` is definitely updatable just from the two constants passed to `prepareStatement(...)`.

When needed, you can probe advertised support via `DatabaseMetaData.supportsResultSetConcurrency(type, concurrency)`. However, that method reports only **general** support, not proof that every specific `SELECT` is updatable. Check `rs.getConcurrency()` on the actual result and handle execution-time exceptions.

## 3. ResultSet Update APIs Operate in Two Phases

When `ResultSet` points to a valid row:

```java
rs.updateBigDecimal("price", new BigDecimal("57500.00"));
rs.updateString("name", "Notebook A5");

// Only now does it request writing the current row's changes:
rs.updateRow();
```

Two phases must be distinguished:

1. `updateXxx(column, value)` sets the new column value in the **update buffer for the current row** of the `ResultSet`. This call **does not replace** writing via `updateRow()`.
2. `updateRow()` requests updating the current row in the database. It can throw `SQLException` if the row is no longer updatable, encounters a conflict, violates constraints, or has connection issues.

Related methods:

| API | Purpose | Limitations to remember |
| --- | --- | --- |
| `updateString()`, `updateInt()`, `updateBigDecimal()`, `updateObject()`... | Sets new value for a column of the current row | Does not guarantee written to database until `updateRow()` succeeds. |
| `updateNull(column)` | Assigns SQL `NULL` to column | `NOT NULL` or other constraints may reject it on update. |
| `updateRow()` | Sends current row changes to the database | Must check errors and transaction state; does not return a row count like `executeUpdate()`. |
| `cancelRowUpdates()` | Discards **unsent** `updateXxx()` calls for the current row | Does not undo records already sent via `updateRow()` or committed. |
| `refreshRow()` | Requests refreshing row values from data source | May wipe unsent local updates; availability depends on driver/concurrency. |
| `deleteRow()` | Requests deleting the current row | Requires an updatable cursor; post-delete cursor state depends on driver. |
| `moveToInsertRow()`, `insertRow()`, `moveToCurrentRow()` | Writes a new row through the cursor | Does not replace constraint checks or generated-key needs. |
| `rowUpdated()`, `rowDeleted()`, `rowInserted()` | Queries row state if provided by driver | Detection capability and meaning of results depend on `ResultSet` type and driver. |

These methods operate on the **cursor and current row**. Therefore, before `updateRow()` or `deleteRow()`, call `next()` or position the cursor successfully; do not call them while **before the first row**, after the last row, or on an invalid row.

**Distinguishing canceling local updates from transaction rollback:**

```java
rs.updateBigDecimal("price", new BigDecimal("60000.00"));
rs.cancelRowUpdates();  // Discards pending values in ResultSet.

// If rs.updateRow() already succeeded beforehand, cancelRowUpdates()
// is NOT a transaction undo mechanism. When uncommitted,
// to undo executed changes you must call connection.rollback().
```

Do not call `refreshRow()` as a way to "save" changes. Its purpose is to **re-read** the row, which can wipe buffered `ResultSet` changes not yet written with `updateRow()`.

## 4. Complete Example: Editing a Row via ResultSet

The Java example below places two methods in the same DAO: one updating via `ResultSet`, and one updating via explicit SQL. **The calling layer owns `Connection` and the transaction**; the DAO does not close the passed connection and does not call `commit()` or `rollback()` on its own.

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;
import java.util.Objects;

public final class ProductPriceDao {
    private ProductPriceDao() {
    }

    // Approach A: update via an editable ResultSet.
    public static void updateViaResultSet(
            Connection connection, long id, BigDecimal newPrice)
            throws SQLException {

        Objects.requireNonNull(connection, "connection");
        requirePrice(newPrice);

        String sql =
                "SELECT id, price FROM products WHERE id = ?";

        try (PreparedStatement statement = connection.prepareStatement(
                sql,
                ResultSet.TYPE_FORWARD_ONLY,
                ResultSet.CONCUR_UPDATABLE)) {

            statement.setLong(1, id);

            try (ResultSet rs = statement.executeQuery()) {
                if (rs.getConcurrency() != ResultSet.CONCUR_UPDATABLE) {
                    throw new SQLFeatureNotSupportedException(
                            "This query did not get an updatable ResultSet");
                }
                if (!rs.next()) {
                    throw new SQLException("Product does not exist: " + id);
                }

                rs.updateBigDecimal("price", newPrice);
                rs.updateRow(); // Request driver to write row changes.
            }
        }
    }

    // Approach B: explicit SQL UPDATE, receives row count.
    public static boolean updateViaSql(
            Connection connection, long id, BigDecimal newPrice)
            throws SQLException {

        Objects.requireNonNull(connection, "connection");
        requirePrice(newPrice);

        String sql = "UPDATE products SET price = ? WHERE id = ?";

        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setBigDecimal(1, newPrice);
            statement.setLong(2, id);

            int changed = statement.executeUpdate();
            if (changed > 1) {
                throw new SQLException(
                        "Expected at most one updated product, got " + changed);
            }
            return changed == 1;
        }
    }

    private static void requirePrice(BigDecimal value) {
        if (value == null || value.signum() < 0) {
            throw new IllegalArgumentException(
                    "Price must be non-negative");
        }
    }
}
```

For row `id=101`, calling the first method can update `price` if the driver provides a truly updatable `ResultSet`. If the driver does not support it, it reports an error; **it must not silently report success**.

The second method requires no updatable cursor and returns a `boolean` based on the SQL affected row count. `false` means the `UPDATE` affected no rows; in this simple example that usually means key `id` was not found, though in queries with version or business conditions, `0` can also indicate a **condition conflict**. When distinguishing them is needed, the service must read additional data or design an explicit result type.

**Similarities:** both methods use `?` parameters rather than concatenating user values directly into SQL. Both can throw `SQLException` due to privileges, `CHECK` constraints, connection errors, or transaction errors, and both must participate in the transaction scope managed by the caller.

**Differences:** `updateViaResultSet()` must first `SELECT` the row to obtain a cursor; `updateViaSql()` can update directly with a single `UPDATE`. In many simple CRUD cases, explicit SQL takes fewer steps, makes write conditions transparent, and behaves more predictably in tests.

## 5. Why Might a SELECT Query Not Produce an Updatable ResultSet?

JDBC lets you request `CONCUR_UPDATABLE`, yet **identifying the source row** and performing the update depend on the database/driver. Common situations making a query unsuitable for an updatable result set:

- The `SELECT` pulls data from multiple tables via `JOIN`, making the target source row ambiguous.
- `GROUP BY`, `DISTINCT`, aggregates, or calculated expressions that do not map directly to an editable column.
- The query lacks the necessary primary key/row identifier or contains aliases/expressions the driver cannot update.
- A non-updatable `VIEW`, or triggers/rules altering view update semantics.
- The driver does not support the requested combination of `ResultSet` type and concurrency.
- The connection account has `SELECT` privilege but lacks `UPDATE` privilege.
- Restrictions specific to the SQL dialect, query, or server/cursor configuration.

Example:

```sql
-- Usually easier to identify the source row:
SELECT id, price
FROM products
WHERE id = ?;

-- Likely not to support an updatable ResultSet:
SELECT c.id, c.name, SUM(o.total)
FROM customers c
JOIN orders o ON o.customer_id = c.id
GROUP BY c.id, c.name;
```

Even a simple single-table query with a primary key does **not guarantee** an updatable result set across every DBMS. Check `getConcurrency()`, driver documentation, and test on the real database/version.

### Metadata Is for Probing, Not Absolute Conclusions

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.ResultSet;
import java.sql.SQLException;

public static boolean advertisesUpdatableForwardOnly(
        Connection connection) throws SQLException {

    DatabaseMetaData meta = connection.getMetaData();

    return meta.supportsResultSetConcurrency(
            ResultSet.TYPE_FORWARD_ONLY,
            ResultSet.CONCUR_UPDATABLE);
}
```

`true` only means the driver/database **advertises general capability** for that combination. A `JOIN` or computed query can still return `CONCUR_READ_ONLY` or throw an error. If `false`, `PreparedStatement.executeUpdate()` with explicit SQL is usually the more portable path.

When a driver downgrades, check `statement.getWarnings()` and `resultSet.getWarnings()` if appropriate; inspecting `SQLWarning` is a diagnostic step and does not turn the result into an updatable one.

## 6. How Do INSERT and DELETE via ResultSet Differ from Explicit SQL?

Beyond `updateRow()`, an updatable `ResultSet` also has APIs to insert and delete rows. Illustrative example when the query/cursor is compatible:

```java
String sql = "SELECT id, name, price, version FROM products";

try (PreparedStatement statement = connection.prepareStatement(
        sql,
        ResultSet.TYPE_SCROLL_INSENSITIVE,
        ResultSet.CONCUR_UPDATABLE);
     ResultSet rs = statement.executeQuery()) {

    if (rs.getConcurrency() != ResultSet.CONCUR_UPDATABLE) {
        throw new SQLFeatureNotSupportedException(
                "Updatable ResultSet unavailable");
    }

    rs.moveToInsertRow();
    rs.updateLong("id", 102L);
    rs.updateString("name", "Pen");
    rs.updateBigDecimal("price", new BigDecimal("12500.00"));
    rs.updateLong("version", 1L);
    rs.insertRow();
    rs.moveToCurrentRow();
}
```

This code requires importing `Connection`, `PreparedStatement`, `ResultSet`, `BigDecimal`, and `SQLFeatureNotSupportedException`, and depends on the driver supporting the scrollable + updatable combination. When inserting through `ResultSet`, required columns (or ones with proper defaults) must be assigned. `moveToInsertRow()` uses a **special buffer row for inserting**, rather than moving to an existing row. `moveToCurrentRow()` returns to the cursor position prior to switching to the insert row; whether the newly inserted row is visible in the open `ResultSet` depends on the driver.

Deleting the current row:

```java
if (rs.next()) {
    rs.deleteRow(); // Deletes the row the cursor is positioned on.
}
```

**Do not re-read data of a just-deleted row without checking driver capabilities**: row state and cursor position after `deleteRow()` can vary. APIs like `rowDeleted()`, `rowInserted()`, or `rowUpdated()` are also not mechanisms confirming that a transaction has committed.

Compare with explicit SQL statements:

```sql
INSERT INTO products (id, name, price, version)
VALUES (?, ?, ?, ?);

DELETE FROM products WHERE id = ?;
```

Explicit SQL has the advantage of clearly showing operation conditions, returning `affected row count` from `executeUpdate()`, integrating `RETURN_GENERATED_KEYS` (if supported by the driver), adding `WHERE` version conditions, and using required SQL features. `ResultSet.insertRow()` is not a universal solution for retrieving auto-generated keys across every driver.

## 7. Concurrent Conflicts: ResultSet Updates Do Not Automatically Prevent Lost Updates

This is the most important comparison point between the two approaches. Suppose table `products` has:

```text
id=101, price=50_000, version=1
```

Two users A and B both read the product to edit it:

```text
Time        Transaction A                 Transaction B
---------   ---------------------------   ---------------------------
t1          SELECT price → 50_000
t2                                        SELECT price → 50_000
t3          Choose new price 55_000
t4                                        Choose new price 60_000
t5          Write price 55_000; COMMIT
t6                                        Write price 60_000; COMMIT
                                            (if DB permits overwrite)
```

The final value may be `60_000`; A's change is lost. This is a **lost update** in the read–modify–write pattern. Actual behavior may differ: one transaction might block, deadlock, error, or avoid conflict depending on isolation/driver. However, calling `updateRow()` **does not automatically establish a uniform optimistic locking contract**.

With an updatable `ResultSet`, JDBC does not require the application to specify an explicit `WHERE version = ?` clause for the driver-generated operation. One driver may check multiple original values, lock rows, use a key-based SQL statement, or apply another mechanism. Thus, you cannot conclude "`updateRow()` always checks versions" or "`updateRow()` always overwrites" without examining the specific product's behavior.

### Explicit SQL and Optimistic Locking

A more controllable approach is managing `version` at the application level. After reading the current version, write:

```sql
UPDATE products
SET price = ?, version = version + 1
WHERE id = ? AND version = ?;
```

Java example:

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public final class OptimisticProductDao {
    private OptimisticProductDao() {
    }

    public static boolean updatePrice(
            Connection connection,
            long productId,
            long expectedVersion,
            BigDecimal newPrice) throws SQLException {

        if (newPrice == null || newPrice.signum() < 0) {
            throw new IllegalArgumentException("Invalid product price");
        }

        String sql =
                "UPDATE products " +
                "SET price = ?, version = version + 1 " +
                "WHERE id = ? AND version = ?";

        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setBigDecimal(1, newPrice);
            statement.setLong(2, productId);
            statement.setLong(3, expectedVersion);

            int updated = statement.executeUpdate();
            if (updated > 1) {
                throw new SQLException(
                        "Unexpected number of updated products: " + updated);
            }
            return updated == 1;
        }
    }
}
```

Both transactions read `version=1`. If A updates successfully, the row now has `version=2`. B's `UPDATE` with `WHERE version = 1` will **match zero rows** after A commits, or may wait/report a conflict depending on isolation level. When `executeUpdate()` returns `0`, the service identifies **not found or version changed** and decides whether to report a conflict, reload, or retry per business rules.

The `version` column is part of the data model and must be maintained consistently by **every write path**, not just one DAO. If other statements update `price` without incrementing `version`, optimistic locking breaks down. Add appropriate constraints and concurrency tests.

**Note:** if a transaction runs under strict isolation levels, the database may throw `SQLException` due to serialization failure/deadlock instead of returning `0`. The DAO must handle both row counts and exceptions; do not treat every `SQLException` as a "version mismatch."

## 8. Relative Updates: Explicit SQL Avoids Unnecessary Read–Compute–Write

For business logic like "decrement stock if sufficient quantity exists," instead of reading `stock` into Java and writing a newly computed value via `updateInt(...)`:

```java
// Reading current quantity then writing a Java-computed value
// risks conflicts if two transactions run concurrently.
int current = rs.getInt("available");
rs.updateInt("available", current - quantity);
rs.updateRow();
```

You can express the operation and constraint in a single SQL statement:

```sql
UPDATE inventory
SET available = available - ?
WHERE product_id = ? AND available >= ?;
```

With `PreparedStatement`:

```java
String sql =
        "UPDATE inventory " +
        "SET available = available - ? " +
        "WHERE product_id = ? AND available >= ?";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setInt(1, quantity);
    statement.setLong(2, productId);
    statement.setInt(3, quantity);

    int changed = statement.executeUpdate();
    if (changed != 1) {
        // No matching product or insufficient stock.
    }
}
```

Assume `quantity > 0` has been validated and `product_id` is unique. The conditional `UPDATE` avoids a **read → compute in Java → overwrite full value** round-trip when only an atomic database transformation is needed. Lock contention still depends on the engine/isolation level, yet **the data invariant to protect is expressed directly in the write statement**.

This is a major reason to prefer explicit SQL for balances, quantities, versions, and business invariants. It is not that updatable `ResultSet` is "wrong," but rather that the cursor API does not make relative transformations and conflict predicates explicit in application-controlled SQL.

## 9. Transactions, Auto-Commit, and Resource Lifecycle

Both update approaches execute on a `Connection` and follow that connection's transaction. When a business workflow comprises multiple statements:

1. Identify **who owns the transaction** (service, transaction manager, or DAO borrowing a connection).
2. Use the **same `Connection`** for every operation in the transaction.
3. When managing transactions manually, use `autoCommit=false`, `commit()` when all succeed, and `rollback()` on failure.
4. Close `ResultSet` and `PreparedStatement`/`CallableStatement` with `try-with-resources`; if borrowed from a pool, return the connection per its contract.
5. If changing `autoCommit`, isolation, or read-only flags, record and **restore them after the transaction ends**, not while the transaction state is unclear.

With an updatable `ResultSet`, keep additional points in mind:

- Keep `ResultSet` open while calling `updateXxx()` and `updateRow()`. Do not return the cursor to a service after closing its connection.
- If `updateRow()` succeeds while the transaction is uncommitted, `connection.rollback()` remains the mechanism to undo the transaction; `cancelRowUpdates()` does not replace rollback.
- Closing the cursor with `close()` is neither a commit command nor a guaranteed rollback.
- `commit()` may close the cursor depending on `ResultSet` holdability and driver. Do not keep using a `ResultSet` after commit assuming the cursor remains valid and updatable.
- The driver may buffer rows or hold server cursors/locks longer while scanning results; avoid keeping an updatable ResultSet open across non-DB network calls or user interactions.
- If `rollback()` fails, do not mechanically call `setAutoCommit(true)`, because toggling auto-commit can commit the remaining active transaction. Connections in an indeterminate state should be evicted according to connection-pool policy.

### An External Transaction Using the DAO

```java
// Illustrative snippet for a Connection owned by a service.
connection.setAutoCommit(false);
try {
    boolean updated = ProductPriceDao.updateViaSql(
            connection, 101L, new BigDecimal("57500.00"));

    if (!updated) {
        throw new SQLException("No matching product");
    }

    writePriceAudit(connection, 101L); // Helper using the same Connection.
    connection.commit();
} catch (SQLException failure) {
    try {
        connection.rollback();
    } catch (SQLException rollbackError) {
        failure.addSuppressed(rollbackError);
    }
    throw failure;
}
```

This is an **illustrative core snippet**, omitting saving/restoring `autoCommit`, closing the connection, and handling rollback failure. In complete application code, the transaction owner must perform those steps before returning the connection to the pool. `writePriceAudit(...)` is an assumed helper that does not open a new connection, keeping the audit log and product price in the same transaction.

## 10. Performance: More Than Just the Number of JDBC Calls

Comparison:

| Aspect | Updatable `ResultSet` | Explicit `UPDATE` via `PreparedStatement` |
| --- | --- | --- |
| SQL steps | Usually requires `SELECT`, row positioning, then `updateRow()` | Can use **one `UPDATE`** when reading prior state is unnecessary |
| Condition expressiveness | Depends on the cursor's query and driver-generated SQL | `WHERE` can combine ID, version, stock invariants, and status |
| Confirming affected rows | Does not return `int update count` directly from `updateRow()` | `executeUpdate()` returns affected row count |
| Driver dependency | Higher; requires compatible query/type/concurrency | Usually more portable with standard SQL DML |
| Reading–writing same row | Convenient for tools operating on the selected row | May need a separate SELECT if old values must be displayed or used |
| Relative update expressions | Limited by `updateXxx()` API | Easy to write `SET balance = balance + ?` and atomic predicates |
| Multi-row updates | Iterate cursor and call `updateRow()` per row; efficiency depends on driver | Can use a single set-based `UPDATE WHERE...` or `executeBatch()` |
| Locks/cursors | May involve server cursors, row locks, and cursor hold times | Locks and plans depend on SQL/engine, easy to inspect via DML statement |
| Handling concurrent outcomes | Driver may have its own detection mechanism | Application proactively uses version, row count, and SQLState |
| SQL clarity and review | Part of the write SQL resides inside the driver | Developers can directly see the write SQL and data conditions |

Do not claim explicit `UPDATE` is always faster. Some DBMSs/drivers optimize cursor updates well; for row-by-row editing UIs, an updatable `ResultSet` can be convenient. However, server-side CRUD workflows typically favor explicit SQL because it makes **write conditions and outcomes** easy to control, not purely for benchmark speed.

To measure performance accurately, use the same schema, indexes, data, isolation level, and record counts. Track p95/p99 latency, round-trips, lock/cursor hold times, database CPU/I/O, retry rates, and `SQLException`s. Do not compare a `ResultSet` that begins with a `SELECT` against an `UPDATE` with completely different semantics and draw conclusions about API overhead.

## 11. Generated Keys, Triggers, and Re-Read Values

With explicit `INSERT`, JDBC provides:

```java
PreparedStatement statement = connection.prepareStatement(
        "INSERT INTO products (name, price, version) VALUES (?, ?, ?)",
        java.sql.Statement.RETURN_GENERATED_KEYS);
```

After `executeUpdate()`, call `statement.getGeneratedKeys()` if supported by the driver and requested by the SQL. Key retrieval behavior is not completely uniform across drivers; verify the actual row count and key types returned. `ResultSet.insertRow()` does not carry an equivalent guarantee for retrieving generated keys across drivers.

**Triggers, constraints, and database-computed values** can affect both techniques. For example, a trigger might normalize `name` or auto-update an `updated_at` column. After `updateRow()`, values in the `ResultSet` buffer do not necessarily reflect server-side modifications immediately. You can consider `refreshRow()` when supported by the driver and allowed by the transaction, or run a fresh `SELECT` to verify stored values. With explicit SQL, the application may likewise need a follow-up `SELECT` or DBMS-specific `RETURNING`/`OUTPUT` syntax to read server-generated fields.

Do not infer from `updateRow()` not throwing an exception that data has **committed** or that triggers/constraints produced every desired business outcome. Verify transactions and meaningful data assumptions.

## 12. Error Handling and Fallback Strategies

When requesting `CONCUR_UPDATABLE`, you may encounter:

| Symptom | Common cause | Handling |
| --- | --- | --- |
| `getConcurrency() == CONCUR_READ_ONLY` | Driver downgraded request or query ineligible | Inspect `SQLWarning`, review query and docs; switch to explicit SQL `UPDATE` if appropriate |
| `SQLFeatureNotSupportedException` | Driver does not support feature/concurrency | Use a tested `PreparedStatement.executeUpdate()` path |
| `updateRow()` reports row not updatable | Missing row key, complex query, insufficient privileges, or conflict | Check SQLState/vendor code, privileges, locks, and driver rules |
| `updateRow()` reports constraint error | New value violates CHECK/UNIQUE/FOREIGN KEY or type | Fix data, roll back per transaction scope |
| Post-update value differs from expectation | Trigger, server-side computation, ResultSet cache | Re-read data with `SELECT` or `refreshRow()` if supported |
| Concurrent updates overwrite each other | Missing version condition or proper synchronization | Use optimistic locking, locks, or suitable isolation |
| Error right after writing before receiving response | Connection/timeout leaves commit status unknown | Reconcile, use idempotency; do not retry blindly |

A fallback strategy **must only be taken when you are certain the write did not occur**. For example, if `ResultSet` is downgraded to `CONCUR_READ_ONLY` before calling any `updateXxx()` or `updateRow()`, the application can switch to a supported `PreparedStatement UPDATE` path. Conversely, if `updateRow()` was already sent and a network error occurred, do not automatically re-run `UPDATE` merely because no response arrived: the server may have already updated and committed.

When classifying errors, prioritize `SQLException.getSQLState()`, `getErrorCode()`, exception subclasses, and driver documentation. Do not inspect `getMessage()` strings alone to guess "transient error," "already written," or "not written." Errors during rollback or resource closing should also be preserved for diagnostics.

## 13. Practice Exercises: Comparing Both Strategies on the Same Data

**Preparation:** Use a test database, create the `products` table as in Section 1, and insert a few rows. Record the DB name, JDBC driver version, connection pool settings, and read/write privileges.

**Exercise 1 — Feature check:**

1. Call `DatabaseMetaData.supportsResultSetConcurrency(TYPE_FORWARD_ONLY, CONCUR_UPDATABLE)`.
2. Run `SELECT id, price FROM products WHERE id = ?` with `CONCUR_UPDATABLE`.
3. Record `rs.getType()`, `rs.getConcurrency()`, and warnings. If downgraded, do not attempt to force `updateRow()` to fake "success."
4. Try replacing the query with a `JOIN` or `GROUP BY` and observe the difference.

**Exercise 2 — Update and re-read:**

1. Change the price of `id=101` with `updateBigDecimal(...)` then `updateRow()`, when supported by the driver.
2. Re-read with a fresh `SELECT` and verify the value.
3. Repeat with `UPDATE products SET price=? WHERE id=?`, checking `executeUpdate()` returns `0` or `1`.
4. Test `cancelRowUpdates()` before `updateRow()` and re-read to verify nothing was written; compare with `rollback()` after the write ran but before commit.

**Exercise 3 — Concurrency check:**

1. Open two `Connection`s A and B using two independent transactions. Both read the initial price and version.
2. Have A update and commit. Then have B update based on stale data via `ResultSet`, recording **success, blocking, or error**, without assuming the outcome beforehand.
3. Repeat with `UPDATE ... SET version=version+1 WHERE id=? AND version=?`. Check behavior when version no longer matches: affected row count equals `0` or the database reports a conflict depending on isolation.
4. Explain why the observed outcomes and errors depend on driver/database/isolation.

**Exercise 4 — Performance and portability:**

1. Run single-row and multi-row updates using both approaches if supported by the driver; measure time, SQL statements/round-trips, and transaction hold duration.
2. Test `executeBatch()` with `PreparedStatement` for multiple rows vs. a `updateRow()` loop when feasible.
3. Write a decision table: when to pick updatable ResultSet vs. explicit SQL; cite evidence from the driver and realistic workload.

### Minimum Test Matrix

| Scenario | Expectation to verify |
| --- | --- |
| Simple `SELECT` with primary key | Whether `CONCUR_UPDATABLE` is supported, what `getConcurrency()` reports |
| `JOIN`/aggregate query | Whether the driver rejects, downgrades, or allows with limitations |
| `updateXxx()` without `updateRow()` | Local changes are not treated as committed data |
| `cancelRowUpdates()` | Only discards pending updates on the current row |
| Successful `updateRow()` then `rollback()` | Uncommitted changes are undone if DB/engine supports transactions |
| Two users editing the same product | Record actual lost update, lock wait, or conflict error |
| `UPDATE ... WHERE id=? AND version=?` | Detect version mismatch via update count or classifiable error |
| Driver lacking cursor update support | DAO uses explicit SQL fallback without false success |
| Trigger modifying data | Verify via re-query instead of trusting cursor buffer |
| Network error after sending update | Do not retry write operations when outcome is uncertain |

## 14. Summary of Technical Decisions

Do not judge the two techniques solely by "which takes fewer lines of code":

1. **Updatable `ResultSet`** fits when the application genuinely needs to operate on the currently iterated row, the driver supports that specific query, and the update contract does not demand complex custom write conditions.
2. **Explicit SQL `UPDATE`** fits most server-side CRUD workflows better because `WHERE` conditions, `SET` expressions, and `executeUpdate()` clearly convey intent and give direct control over row counts, optimistic locking, and batching.
3. **Requesting `CONCUR_UPDATABLE` is not a guarantee.** Always check `ResultSet.getConcurrency()`, handle warnings/exceptions, and test against a real database.
4. **`updateXxx()` does not write immediately.** `updateRow()` requests the update; `cancelRowUpdates()` does not replace `rollback()`.
5. **Transactions and concurrency determine correctness.** Both approaches require proper transactions, conflict checks, constraint handling, and failure recovery.
6. **Measure performance and portability on real workloads.** Driver-generated SQL for cursors, execution plans, and locks can differ greatly from what the API suggests.

**Conclusion:** An updatable `ResultSet` is an advanced JDBC capability, not a general replacement for `PreparedStatement.executeUpdate()`. Use it when cursor-oriented manipulation provides real, verified value; whenever you need exact update predicates, conflict control, affected row counts, and portability, **explicit SQL update statements are usually easier to maintain**.
