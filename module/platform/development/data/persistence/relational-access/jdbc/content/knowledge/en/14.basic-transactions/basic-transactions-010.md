# Handling Read-Only Transactions and the Limits of the `readOnly` Hint in JDBC

In the **Basic Transactions** chapter, a Java application using JDBC typically has both data-modifying operations (creating orders, updating balances) and query-only operations (viewing history, exporting reports). For the query group, `Connection.setReadOnly(true)` can help the driver or database optimize execution. However, the words **read-only** easily create a serious misconception: calling this method **is not a guarantee under the JDBC standard that all write statements will be blocked**.

This lesson explains the meaning of `readOnly`, when to configure the connection, how to coordinate `setAutoCommit(false)`, `commit()`, `rollback()`, *isolation levels*, and how to work safely with `DataSource`/connection pools. The example uses `PreparedStatement` and `ResultSet` for a multi-`SELECT` report, then analyzes limits regarding data consistency, write permissions, and optimization potential.

## 1. What does `Connection.setReadOnly(true)` actually do?

JDBC defines `Connection.setReadOnly(boolean readOnly)` as putting the connection in read-only mode **as a hint to the driver to enable database optimizations**, if available. `Connection.isReadOnly()` reports the connection's read-only status according to JDBC.

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setReadOnly(true);
    System.out.println(connection.isReadOnly());
    // May be true, but does not prove the DB has blocked all write statements.
}
```

`setReadOnly(true)` can lead to different behaviors:

- The driver forwards the read-only state down to the DB session or transaction so the DB applies its own read-only mode.
- The driver uses the flag for certain optimizations, routing, or statement-preparation behavior.
- The driver has no corresponding optimization, or handles it only partially, so the application does not receive the expected performance gain or write restriction.
- Some drivers/DBs may throw `SQLException` when the setting cannot be applied.

Therefore, **`readOnly` expresses connection usage intent**, not a data-access authorization mechanism. If the application strictly must forbid writes, use DB permissions or a read-only transaction enforced by the DBMS itself, and verify actual behavior.

### Three commonly confused concepts

| Mechanism | Purpose | Guaranteed to block writes? |
| --- | --- | --- |
| `connection.setReadOnly(true)` (JDBC) | Hint to the driver about read-only intent; may enable optimizations | **Not guaranteed by the JDBC standard** |
| DB-level read-only transaction | Instructs the DB to restrict operations of a transaction | Depends on DB, SQL statement, tables/objects, and DBMS exceptions |
| DB account with only `SELECT` privilege | Permission control on data objects | Enforced by the DB's authorization system; the more appropriate protective boundary |

For example, PostgreSQL supports transactions in `READ ONLY` mode; MySQL also has syntax for starting read-only transactions, though exact rules and exceptions differ. Both belong to per-DB SQL/behavior; you cannot infer from `setReadOnly(true)` alone that all DBs enforce the same behavior.

## 2. Why does the timing of calling `setReadOnly` matter?

Per the `java.sql.Connection` contract, **you must not call `setReadOnly(...)` while a transaction is in progress**. Therefore, for application-managed transactions, set the read-only flag **before starting the transaction or executing SQL**. The safe approach is to configure it right after borrowing a fresh connection and before `setAutoCommit(false)`.

```java
try (Connection connection = dataSource.getConnection()) {
    // Configure before running any statement and before starting a transaction.
    connection.setReadOnly(true);
    connection.setAutoCommit(false);

    try {
        // SELECT statements via PreparedStatement/ResultSet.
        connection.commit();
    } catch (SQLException failure) {
        connection.rollback();
        throw failure;
    }
}
```

The snippet above illustrates **ordering**; the complete example in Section 4 also handles rollback failures, connection state restoration, and concrete SQL.

Avoid writing:

```java
connection.setAutoCommit(false);
// SQL operations already executed in the transaction...
connection.setReadOnly(true); // Wrong timing per the JDBC contract.
```

When using a connection pool, a connection obtained from `DataSource` may already have `autoCommit=false` or read-only configured by pool policy. Do not take over a transaction owned by the caller; clarify who controls the transaction and who is responsible for restoring connection state.

## 3. `readOnly` and `autoCommit` are two separate settings

JDBC uses `autoCommit` to determine transaction boundaries:

- With `autoCommit=true`, each statement is committed per JDBC rules upon statement completion. A single `SELECT` can still use `setReadOnly(true)` as a hint.
- With `autoCommit=false`, the application ends the transaction itself via `commit()` or `rollback()`. Multiple `SELECT` statements can be grouped into one transaction.
- `setReadOnly(true)` does not automatically set `autoCommit` to `false`, does not call `commit`, and does not determine the isolation level.
- Calling `setAutoCommit(true)` while in `false` mode **can commit the active transaction**. Do not use toggling the flag as a substitute for explicit `commit()`/`rollback()`.

Diagram of a multi-step report query flow:

```text
Borrow Connection from DataSource
    |
    v
Verify transaction ownership
    |
    v
setReadOnly(true)   (before transaction)
    |
    v
setAutoCommit(false)
    |
    v
SELECT A --> SELECT B
    |          |
    +----------+
    |
    +---- success ----> commit()
    |
    +---- error ------> rollback()
    |
    v
Restore settings after transaction ends
    |
    v
Close/return Connection to pool
```

Calling `commit()` after queries serves to end the transaction and release associated resources; it **does not prove the queries saw the same data snapshot**. That also depends on the isolation level and how the DB implements it.

## 4. Complete example: multi-query report in a read-only transaction

Suppose the database has an orders table:

```sql
CREATE TABLE purchase_order (
    id           BIGINT PRIMARY KEY,
    customer_id  BIGINT NOT NULL,
    total_amount DECIMAL(14, 2) NOT NULL
);
```

The application needs to retrieve a customer's order count and total amount. The `SELECT` statements are parameterized, and monetary data is read as `BigDecimal`:

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class OrderReportRepository {
    private final DataSource dataSource;

    public OrderReportRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    // Example uses a Java 16+ record.
    public record OrderReport(long orderCount, BigDecimal totalAmount) {}

    public OrderReport loadReport(long customerId) throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            // Method owns a fresh connection, not joining a transaction
            // managed by the caller or an external framework.
            if (!connection.getAutoCommit()) {
                throw new SQLException(
                        "Example requires a connection at autoCommit=true");
            }

            boolean oldReadOnly = connection.isReadOnly();
            connection.setReadOnly(true);  // Set before starting transaction.

            boolean manualTransactionStarted = false;
            boolean transactionEnded = false;
            try {
                connection.setAutoCommit(false);
                manualTransactionStarted = true;

                long count;
                try (PreparedStatement ps = connection.prepareStatement(
                        "SELECT COUNT(*) FROM purchase_order WHERE customer_id = ?")) {
                    ps.setLong(1, customerId);
                    try (ResultSet rs = ps.executeQuery()) {
                        rs.next(); // COUNT(*) query always returns one row.
                        count = rs.getLong(1);
                    }
                }

                BigDecimal total;
                try (PreparedStatement ps = connection.prepareStatement(
                        """
                        SELECT COALESCE(SUM(total_amount), 0)
                        FROM purchase_order
                        WHERE customer_id = ?
                        """)) {
                    ps.setLong(1, customerId);
                    try (ResultSet rs = ps.executeQuery()) {
                        rs.next();
                        total = rs.getBigDecimal(1);
                    }
                }

                connection.commit();
                transactionEnded = true;
                return new OrderReport(count, total);

            } catch (SQLException | RuntimeException failure) {
                if (manualTransactionStarted && !transactionEnded) {
                    try {
                        connection.rollback();
                        transactionEnded = true;
                    } catch (SQLException rollbackFailure) {
                        failure.addSuppressed(rollbackFailure);
                    }
                }
                throw failure;
            } finally {
                if (!manualTransactionStarted || transactionEnded) {
                    // Restore autoCommit only after the transaction has ended.
                    try {
                        if (manualTransactionStarted) {
                            connection.setAutoCommit(true);
                        }
                    } finally {
                        connection.setReadOnly(oldReadOnly);
                    }
                }
                // If rollback failed, avoid setAutoCommit(true) because that
                // may commit a transaction whose state is unknown.
                // Connection will still be closed by try-with-resources.
            }
        }
    }
}
```

The example uses **Java 16+** for `record` and SQL *text blocks*; older Java versions can replace `record` with a regular data class and use single-line SQL strings. Notable points:

1. `setReadOnly(true)` is called **before** `setAutoCommit(false)` and before any SQL statement.
2. `PreparedStatement` uses `?` instead of concatenating `customerId` into SQL. `ResultSet`, statements, and connection are closed via `try-with-resources`.
3. The success path calls `commit()` explicitly; the error path attempts `rollback()` and preserves any rollback error as a *suppressed exception* if needed.
4. After the transaction finishes, `autoCommit` and `readOnly` are restored to prevent configuration leakage when returning the connection to the pool.
5. If rollback fails, the transaction state may be indeterminate. The application should let the pool/driver management layer handle the untrustworthy connection; **never assume rollback succeeded**. For strict systems, pool configuration must include a strategy to evict broken connections.

**Consistency limit:** Even though both `SELECT` statements are in the same transaction, under `READ_COMMITTED` another transaction could insert an order between the two reads. Then `count` and `total` could reflect two different points in time. `readOnly=true` does not fix this by itself. If you need a consistent snapshot, see the next section.

## 5. Read-only mode does not replace the isolation level

A transaction is described by several independent properties:

| Property | Question it answers |
| --- | --- |
| `autoCommit` | Who decides when the transaction ends? |
| `readOnly` | Does the application inform the driver of query-only intent? |
| `transactionIsolation` | Under what rules can concurrent changes from other transactions be seen? |
| DB privileges | Can this account execute `INSERT`, `UPDATE`, `DELETE`? |

JDBC provides `Connection.setTransactionIsolation(...)` with constants such as:

- `TRANSACTION_READ_COMMITTED`: usually allows a later query to see data committed by another transaction after an earlier query, depending on DB semantics.
- `TRANSACTION_REPEATABLE_READ`: improves stability when re-reading queried data, though exact guarantees and *phantom* handling depend on the DB.
- `TRANSACTION_SERIALIZABLE`: the strongest isolation level named by JDBC; may carry overhead or cause conflict errors requiring full-transaction retries.

When selecting isolation, configure it **before the transaction begins**, for example:

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setReadOnly(true);
    connection.setTransactionIsolation(Connection.TRANSACTION_REPEATABLE_READ);
    connection.setAutoCommit(false);
    // SELECT ...; commit/rollback ...; restore state before returning to pool.
}
```

This is a configuration-order example, **not a complete transaction-management method**. Available isolation levels, overhead, snapshot creation, and whether isolation can change mid-transaction depend on the DB/driver. When consistent reporting is required, test concurrent outcomes on the actual engine. Sometimes a single SQL aggregate query is simpler than two separate `SELECT`s.

## 6. Limitations and misconceptions of `readOnly`

### Not a security mechanism or hard write lock

Suppose an application calls:

```java
connection.setReadOnly(true);
// Do not rely on this flag to conclude INSERT or UPDATE is definitely blocked.
```

If the DB account still has `UPDATE` privileges, a DBMS or driver that treats `readOnly` strictly as a hint may still permit writes. Conversely, a DB enforcing true read-only mode may reject certain write statements. **Do not write business logic assuming either behavior always holds across all systems.**

If a report-export feature must strictly never modify data, use an account with read-only privileges on the relevant tables and run parameterized queries. In systems with read-only replicas, routing configuration and DB permissions must also be verified; `setReadOnly(true)` itself does not guarantee the connection is routed to a replica.

### Does not automatically improve performance

Some DBs optimize read transactions by reducing change-tracking overhead or using suitable coordination modes. Others may show no noticeable change, or may require dedicated SQL syntax. Therefore, evaluate results by measuring query latency, execution plans, and connection/DB statistics rather than inferring from `connection.isReadOnly()` alone.

A read-only transaction can still hold a snapshot, occupy a connection, memory, or DB-specific read locks. A long-running read transaction can affect system resources and write activity.

### Does not make data immutable across the entire transaction

`readOnly` does not automatically provide a fixed snapshot. An isolation level allowing *non-repeatable reads* or *phantom reads* can still observe different values between two `SELECT` statements. Immutability of read data depends on isolation and database implementation.

### Does not apply identically across transaction-management libraries

In applications using frameworks like Spring, `@Transactional(readOnly = true)` is a framework-level directive that may be translated down to JDBC or the DB differently depending on the transaction manager and provider. Do not treat this behavior as strictly identical to a `START TRANSACTION READ ONLY` SQL command or a DB account with only `SELECT` privileges.

When the framework layer owns the transaction, ordinary repository code should let that layer manage `commit`/`rollback` and connection properties, avoiding toggling `autoCommit` or `readOnly` inside an active transaction.

## 7. Verifying driver/DB support and behavior

`isReadOnly()` reports the connection's flag; it **is not a test of whether the DB rejected a write statement**. `DatabaseMetaData.isReadOnly()` reports the database's read-only status per driver metadata, and likewise does not replace verifying read-only semantics for a specific transaction.

To check compatibility in a test environment:

1. Retrieve driver and DB product names and versions from `connection.getMetaData()`.
2. Create a new connection, call `setReadOnly(true)` **before** executing SQL. Note whether `SQLException` or `SQLFeatureNotSupportedException` is thrown.
3. Check `isReadOnly()`; run a real `SELECT` query via `PreparedStatement` and read the `ResultSet`.
4. In a test environment where data can be deleted/rolled back, verify DB policy with a controlled intentional write. If the DB permits writes, do not treat the flag as a permission barrier; if the DB rejects it, document the exact DB, driver, transaction type, and error message.
5. Run multiple `SELECT`s under the required isolation levels alongside concurrent writes from another connection to confirm business snapshot rules.
6. Check connection state before and after returning to the pool, including error paths; ensure connection state is restored or broken connections are evicted.

Example of fetching metadata for diagnostics:

```java
DatabaseMetaData meta = connection.getMetaData();
System.out.printf("DB: %s %s%n",
        meta.getDatabaseProductName(), meta.getDatabaseProductVersion());
System.out.printf("Driver: %s %s%n",
        meta.getDriverName(), meta.getDriverVersion());
System.out.println("Connection readOnly = " + connection.isReadOnly());
System.out.println("Database metadata readOnly = " + meta.isReadOnly());
```

This snippet assumes `connection` has already been created. Never use `meta.isReadOnly()` as a substitute for testing SQL statements on the target system.

## 8. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling `setReadOnly(true)` after the transaction started | Violates JDBC call timing; may be rejected or behave inconsistently | Configure before the transaction |
| Treating `readOnly=true` as read-only permission | Data can still be written if DB/driver does not enforce it | Use DB authorization and verify DB-level read-only transactions |
| Forgetting `commit`/`rollback` because "it's read-only" | Transactions, snapshots, or locks may stay open too long | End the transaction explicitly |
| Calling `setAutoCommit(true)` to "close transaction" before knowing outcome | May commit unintentionally | `commit`/`rollback` first, then restore `autoCommit` |
| Not restoring `readOnly` when returning connection to pool | Later write requests may fail, or optimizations misapply | Restore the flag after the transaction; verify pool reset policy |
| Assuming two `SELECT`s always read the same snapshot | Report may be self-inconsistent under concurrent writes | Choose appropriate isolation or a combined aggregate query |
| Holding a report transaction open too long | Ties up DB connections/resources, may impact the system | Limit duration and operations, finish early |
| Ignoring `rollback()` errors | May return an untrustworthy connection to the pool | Record error, avoid accidental commit, let pool evict broken connection |
| Managing transactions manually inside a framework-managed method | Breaks transaction boundaries and propagation rules | Let the owning transaction layer control it |

## 9. Practical scenario

A reporting API needs to return **total order count** and **total amount** per customer. The development team plans to simply add:

```java
connection.setReadOnly(true);
```

Evaluate each point in turn:

1. At the time of the call, has the connection already run SQL or joined an external transaction?
2. Do the two queries use `PreparedStatement` or concatenate request values into SQL?
3. Who will call `commit()`/`rollback()`, and who restores flags before returning the connection to the pool?
4. If an order is inserted between the two `SELECT`s, does the report require the same snapshot? Does the current isolation level satisfy that?
5. If another piece of code calls `UPDATE` on the same connection, will DB permissions block it? Are you mistakenly relying on the `readOnly` hint to protect data?
6. In the test environment, does the current driver actually provide any benefit or reject any write operations when `readOnly=true` is set?

**Remember:** `Connection.setReadOnly(true)` is a **performance hint and connection usage intent** in JDBC. Place it before the transaction, coordinate properly with `autoCommit`, `commit`, and `rollback`, and check the isolation level when consistency across multiple queries is needed. If you need a **guarantee that data cannot be written**, use DB-enforced mechanisms and proper access privileges; never rely on the `readOnly` flag alone.
