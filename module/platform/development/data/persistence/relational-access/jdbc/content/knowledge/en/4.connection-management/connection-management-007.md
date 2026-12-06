# Setting Transaction Isolation Level and Inspecting the Effective Value

In **JDBC (Java Database Connectivity)**, when multiple transactions concurrently read or write data in a relational database, what each transaction observes depends on the **transaction isolation level**. JDBC provides two main APIs on `java.sql.Connection`:

- `setTransactionIsolation(int level)`: requests setting the isolation level for the connection.
- `getTransactionIsolation()`: reads the isolation level currently reported by the JDBC connection object.

This lesson belongs to the **Connection Management** chapter. You will learn how to choose an isolation level, check whether the driver and database support it, verify the value after setting it, set the isolation level **before starting a transaction**, and avoid leaking configuration when using a connection pool.

## 1. Why Is Isolation Level a Property of `Connection`?

An order-management application might concurrently process two transactions:

~~~text
Time ────────────────────────────────────────────────────────→

Transaction A                    Transaction B
────────────────────             ────────────────────────
Read inventory quantity
                                 Update inventory quantity
                                 COMMIT
Re-read inventory quantity
COMMIT

Question: Must both reads in A see the same value, or can they differ?
~~~

That depends on the **isolation level**, specific DBMS behavior, when the transaction started, and the SQL statements involved. JDBC defines standard isolation levels for applications to request from the driver. The driver fulfills the request using database mechanisms such as locks or *multiversion concurrency control* (MVCC).

`Connection` carries transaction-related state such as `autoCommit`, isolation level, read-only mode, and other session settings. A `Statement` or `PreparedStatement` created from that connection normally executes in the transaction context of that `Connection` itself.

Therefore, when a specific isolation level is needed for a group of SQL statements, you must ensure **those statements use the same `Connection` and belong to the right transaction**. Setting isolation on connection A does not automatically change the isolation level of connection B.

## 2. Four Standard Isolation Levels in JDBC

JDBC defines constants on `java.sql.Connection`:

| Constant | Typical Meaning | Phenomena That Can Occur Under the JDBC Model |
| --- | --- | --- |
| `TRANSACTION_READ_UNCOMMITTED` | Lowest of the four common levels | Dirty reads, non-repeatable reads, and phantom reads may occur |
| `TRANSACTION_READ_COMMITTED` | Does not read uncommitted changes from other transactions | Non-repeatable reads and phantom reads may occur |
| `TRANSACTION_REPEATABLE_READ` | A row once read cannot change via non-repeatable read within the transaction | Under the standard model, phantom reads may still occur |
| `TRANSACTION_SERIALIZABLE` | Strongest of the four standard levels; ensures an effect equivalent to some valid serial execution order | Prevents all three classic phenomena under the standard model; may still require handling conflicts/retries |

Three phenomena to distinguish:

1. **Dirty read**: transaction A reads data written by B that is **not yet committed**; B later rolls back, so the value A saw was never confirmed.
2. **Non-repeatable read**: within the same transaction A, re-reading **the same row** yields a different result because another transaction committed a related change.
3. **Phantom read**: A re-runs a query with a **search condition** and sees the matching row set change because another transaction committed inserts/deletes/updates matching that condition.

~~~text
Non-repeatable read example
A: SELECT price FROM products WHERE id = 1;    → 100
B: UPDATE products SET price = 120 WHERE id = 1;
B: COMMIT;
A: SELECT price FROM products WHERE id = 1;    → 120 (if isolation allows)

Phantom example
A: SELECT COUNT(*) FROM orders WHERE status = 'NEW'; → 10
B: INSERT INTO orders(status) VALUES ('NEW');
B: COMMIT;
A: SELECT COUNT(*) FROM orders WHERE status = 'NEW'; → 11 (if allowed)
~~~

**The table above describes the ANSI/JDBC model, not an exact prediction for every DB.** Many DBMSs using MVCC have their own semantics: one DB may implement `READ_UNCOMMITTED` nearly identically to `READ_COMMITTED`; another DB may prevent phantoms at `REPEATABLE_READ` via snapshots. Even `SERIALIZABLE` can still cause transactions to fail due to conflicts; the application must handle them and may need to retry *the entire transaction*.

JDBC also defines `Connection.TRANSACTION_NONE`, meaning **the connection does not support transactions**. This is a special value readable in certain environments, **not an isolation level to select via `setTransactionIsolation(...)`**.

## 3. Setting Isolation Level with `setTransactionIsolation`

Choose a constant defined by JDBC:

~~~java
import java.sql.Connection;
import java.sql.SQLException;

public static void configureIsolation(Connection connection)
        throws SQLException {

    connection.setTransactionIsolation(
            Connection.TRANSACTION_REPEATABLE_READ
    );
}
~~~

You can also choose:

~~~java
connection.setTransactionIsolation(Connection.TRANSACTION_READ_COMMITTED);
connection.setTransactionIsolation(Connection.TRANSACTION_SERIALIZABLE);
connection.setTransactionIsolation(Connection.TRANSACTION_READ_UNCOMMITTED);
~~~

`setTransactionIsolation(int level)` asks the driver to update the connection's isolation level. If the driver/database does not support that level, or the setting is rejected, the API may throw `SQLException`. Do not write code silently assuming the call always succeeds.

**Timing is critical:** JDBC specifies that calling `setTransactionIsolation(...)` **while a transaction is active** has implementation-defined results. Therefore, set the isolation level **before executing the first SQL statement of the transaction**; ideally right after acquiring the connection and before setting `autoCommit` to `false` to start an explicit transaction.

~~~text
Acquire Connection
    │
    ├─ Check isolation level support
    ├─ setTransactionIsolation(level)
    ├─ getTransactionIsolation() to verify
    ├─ setAutoCommit(false)
    │
    ├─ Execute SQL statements in transaction
    ├─ commit() or rollback()
    │
    └─ Close Connection / return to pool
~~~

By default, most new JDBC connections start with `autoCommit=true`: each SQL statement may be confirmed as its own separate transaction according to JDBC and driver rules. When you want **multiple SQL statements to belong to one transaction**, switch `autoCommit=false` and end with `commit()` or `rollback()`. Calling `setTransactionIsolation(...)` alone while still running multiple statements in auto-commit mode **does not create a single transaction spanning all of those statements**.

## 4. Reading the Current Isolation Level with `getTransactionIsolation`

After requesting a change, read it back:

~~~java
int requested = Connection.TRANSACTION_REPEATABLE_READ;

connection.setTransactionIsolation(requested);

int observed = connection.getTransactionIsolation();

if (observed != requested) {
    throw new SQLException(
            "Isolation mismatch: requested=" + requested
            + ", observed=" + observed
    );
}
~~~

`getTransactionIsolation()` returns an integer corresponding to a `Connection.TRANSACTION_...` constant, for example:

| Constant | Integer Value |
| --- | ---: |
| `Connection.TRANSACTION_NONE` | `0` |
| `Connection.TRANSACTION_READ_UNCOMMITTED` | `1` |
| `Connection.TRANSACTION_READ_COMMITTED` | `2` |
| `Connection.TRANSACTION_REPEATABLE_READ` | `4` |
| `Connection.TRANSACTION_SERIALIZABLE` | `8` |

These numeric values are **not rankings for arithmetic**, and you must not assume a driver supports every level in between. Compare using **constants**, rather than scattering "magic numbers" like `4` throughout code.

You can write a helper to map the code to a readable name for logging:

~~~java
import java.sql.Connection;

public static String isolationName(int isolation) {
    switch (isolation) {
        case Connection.TRANSACTION_NONE:
            return "NONE";
        case Connection.TRANSACTION_READ_UNCOMMITTED:
            return "READ_UNCOMMITTED";
        case Connection.TRANSACTION_READ_COMMITTED:
            return "READ_COMMITTED";
        case Connection.TRANSACTION_REPEATABLE_READ:
            return "REPEATABLE_READ";
        case Connection.TRANSACTION_SERIALIZABLE:
            return "SERIALIZABLE";
        default:
            return "UNKNOWN(" + isolation + ")";
    }
}
~~~

When diagnosing issues, logging the isolation level name alongside relevant transaction identifiers is far more helpful than logging just a number.

### What Does "Effective" Mean?

`getTransactionIsolation()` reports **the isolation level currently reported by the `Connection`/driver**. On standard JDBC API paths, reading back after setting is an essential check.

However, this value **does not by itself prove the full server-side behavior of a transaction**. Some DBs have server-side defaults, aliases/mappings between isolation levels, per-transaction isolation settings, or custom SQL commands to alter isolation directly. If you use vendor-specific SQL like `SET TRANSACTION ...` outside the JDBC API, `getTransactionIsolation()` is not guaranteed to stay in sync with that change. When you need to confirm detailed **DB-side** transaction state, inspect *vendor-specific* system variables/views or introspection commands; there is no single universal SQL command to inspect isolation across all DBMSs.

## 5. Checking Support Before Setting

JDBC provides `java.sql.DatabaseMetaData` to query capabilities advertised by the driver/DB:

~~~java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.SQLException;

public static void showIsolationSupport(Connection connection)
        throws SQLException {

    DatabaseMetaData meta = connection.getMetaData();

    System.out.println("Supports transactions: "
            + meta.supportsTransactions());

    System.out.println("Database default: "
            + isolationName(meta.getDefaultTransactionIsolation()));

    int[] levels = {
            Connection.TRANSACTION_READ_UNCOMMITTED,
            Connection.TRANSACTION_READ_COMMITTED,
            Connection.TRANSACTION_REPEATABLE_READ,
            Connection.TRANSACTION_SERIALIZABLE
    };

    for (int level : levels) {
        System.out.println(isolationName(level) + ": "
                + meta.supportsTransactionIsolationLevel(level));
    }

    System.out.println("Connection currently reports: "
            + isolationName(connection.getTransactionIsolation()));
}
~~~

There are three distinct questions:

- `supportsTransactions()`: does the DBMS/driver advertise transaction support?
- `supportsTransactionIsolationLevel(level)`: does it advertise support for **the requested isolation level**?
- `getDefaultTransactionIsolation()`: **the database's default level** per metadata; distinct from `connection.getTransactionIsolation()`, which is the level of **the connection under inspection**.

The default value can differ from the current level because application code, a connection pool, or a framework changed isolation after creating the connection. Do not use `getDefaultTransactionIsolation()` as a substitute for checking the actual isolation level of the `Connection` in use.

`supportsTransactionIsolationLevel(level)` helps detect unsupported levels early; **a `true` result does not replace `setTransactionIsolation()` and reading back**. Thus, a sound workflow is **check support → request level → read back → execute transaction**.

## 6. Complete Example: Transaction Using the Requested Isolation Level

The method below demonstrates using an **owned connection** created by `DriverManager`. It requests `REPEATABLE_READ` before starting the transaction, verifies the value, reads pending order count, and then calls `commit()` or `rollback()`:

~~~java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;
import java.util.Properties;

public final class OrderStatistics {

    public static long countPendingOrders(
            String jdbcUrl, Properties credentials, long customerId)
            throws SQLException {

        String sql = """
                SELECT COUNT(*)
                FROM orders
                WHERE customer_id = ? AND status = 'PENDING'
                """;

        int targetLevel = Connection.TRANSACTION_REPEATABLE_READ;

        try (Connection connection =
                     DriverManager.getConnection(jdbcUrl, credentials)) {

            if (!connection.getMetaData()
                    .supportsTransactionIsolationLevel(targetLevel)) {
                throw new SQLFeatureNotSupportedException(
                        "REPEATABLE_READ is not supported");
            }

            // Set and read back before starting the transaction.
            connection.setTransactionIsolation(targetLevel);

            int actualLevel = connection.getTransactionIsolation();
            if (actualLevel != targetLevel) {
                throw new SQLException(
                        "Unexpected isolation: " + isolationName(actualLevel));
            }

            // Subsequent SQL statements belong to one explicit transaction.
            connection.setAutoCommit(false);

            try {
                long count;

                try (PreparedStatement statement =
                             connection.prepareStatement(sql)) {

                    statement.setLong(1, customerId);

                    try (ResultSet rows = statement.executeQuery()) {
                        rows.next(); // COUNT(*) returns one row when the query succeeds.
                        count = rows.getLong(1);
                    }
                }

                connection.commit();
                return count;
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    failure.addSuppressed(rollbackError);
                }
                throw failure;
            }
        } // Close Connection; do not reuse this connection.
    }

    private static String isolationName(int level) {
        switch (level) {
            case Connection.TRANSACTION_READ_UNCOMMITTED:
                return "READ_UNCOMMITTED";
            case Connection.TRANSACTION_READ_COMMITTED:
                return "READ_COMMITTED";
            case Connection.TRANSACTION_REPEATABLE_READ:
                return "REPEATABLE_READ";
            case Connection.TRANSACTION_SERIALIZABLE:
                return "SERIALIZABLE";
            case Connection.TRANSACTION_NONE:
                return "NONE";
            default:
                return "UNKNOWN(" + level + ")";
        }
    }
}
~~~

*The example uses Java text blocks (Java 15 and above). You can replace text blocks with regular SQL strings on older Java versions. The `orders` table and connection parameters are illustrative only.*

Key points to note:

1. `jdbcUrl` and `credentials` are supplied from configuration; passwords are not hardcoded in source.
2. `setTransactionIsolation(...)` happens **before** `setAutoCommit(false)` and before the first SQL statement.
3. `getTransactionIsolation()` is used to **verify the JDBC value** after setting.
4. `PreparedStatement` uses `?` to pass parameters rather than concatenating `customerId` directly into SQL.
5. `commit()` or `rollback()` ends the transaction **before** the connection closes; rollback errors are preserved in `getSuppressed()` on the primary exception.
6. Because this is a standalone connection opened and closed inside the method, the example **does not return this connection to a pool**. When working with a pool, add rules for restoring settings at the pool return boundary as described in the next section.

**Do not misinterpret the example:** With only one `SELECT COUNT(*)`, `REPEATABLE_READ` does not yet showcase repeatable-read benefits; the code's main goal is to demonstrate **setting, verifying, and maintaining isolation in a transaction**. To observe differences, two or more concurrent transactions and multiple reads are required.

## 7. What Changes When Using a Connection Pool?

On a server, a `Connection` normally comes from a pooled `DataSource` (such as HikariCP). When the application calls `connection.close()`, that action typically **returns the logical connection to the pool**, so another request can borrow it. Changes to connection state such as `autoCommit`, isolation, read-only, or schema can affect the next borrow if not properly reset.

A safe workflow should account for:

~~~text
Pool allocates Connection
    │
    ├─ Read initial isolation
    ├─ Set isolation for current operation
    ├─ Verify isolation
    ├─ Start transaction
    ├─ SQL / commit or rollback
    ├─ Restore initial isolation after transaction ends safely
    └─ close() to return Connection to pool
~~~

Many modern pools track and reset certain JDBC properties upon connection return. Even so, the application must understand the pool's contract: **do not assume a server-side SQL session change will always be detected and reset by the pool**, especially if that statement bypassed JDBC setters. If the pool/framework manages isolation via configuration or a transaction interceptor, let that component manage changes and restoration.

### Example Restoring State After an Operation Without Starting a Transaction

The short snippet below illustrates changing isolation on a connection still in auto-commit mode, **without executing SQL while the change is active**:

~~~java
import java.sql.Connection;
import java.sql.SQLException;
import javax.sql.DataSource;

public static void inspectAtSerializable(DataSource dataSource)
        throws SQLException {

    try (Connection connection = dataSource.getConnection()) {
        if (!connection.getAutoCommit()) {
            throw new SQLException(
                    "Expected a Connection without an active transaction");
        }

        int original = connection.getTransactionIsolation();

        try {
            connection.setTransactionIsolation(
                    Connection.TRANSACTION_SERIALIZABLE);

            System.out.println(
                    isolationName(connection.getTransactionIsolation()));
        } finally {
            // No SQL statements or new transaction ran during the modified scope.
            connection.setTransactionIsolation(original);
        }
    }
}
~~~

*In this example, `isolationName(...)` is the isolation-name helper from Section 4. A pooled connection is borrowed to illustrate state handling; in practice, there is no need to raise isolation just to print its name.*

When executing a **real transaction**, follow additional steps: finish with `commit()` or `rollback()`; restore isolation only after the transaction has ended safely; restore `autoCommit` per contract if you changed it yourself; close the connection in all cases. If rollback fails and transaction state is unknown, **do not blindly switch `autoCommit` back to `true`**, because switching from `false` to `true` can commit an active transaction. Let pool/transaction management discard or handle the untrusted connection.

## 8. Isolation and AutoCommit: Why Are They Easily Confused?

Suppose an application writes:

~~~java
connection.setTransactionIsolation(
        Connection.TRANSACTION_REPEATABLE_READ);

// autoCommit is still true.
readStock(connection);
readStock(connection);
~~~

If `autoCommit=true`, the two calls may execute as **two independent transactions**. Therefore, selecting an isolation level does not automatically ensure both reads see the same snapshot.

To keep both reads inside a single transaction:

~~~java
connection.setTransactionIsolation(
        Connection.TRANSACTION_REPEATABLE_READ);

connection.setAutoCommit(false);
try {
    readStock(connection);
    readStock(connection);
    connection.commit();
} catch (SQLException | RuntimeException error) {
    try {
        connection.rollback();
    } catch (SQLException rollbackError) {
        error.addSuppressed(rollbackError);
    }
    throw error;
}
~~~

In this snippet, `readStock(connection)` is an application-defined query method and must **neither close the connection nor call commit/rollback itself**. MVCC, snapshot, locking, and conflict behavior remain governed by the DB.

**Avoid changing isolation mid-stream:** Once a transaction has started and executed SQL, do not call `setTransactionIsolation(...)` to "upgrade" and assume prior statements now obey the new level. JDBC treats calling the setter mid-transaction as *implementation-defined*. When a stronger level is required, start a fresh transaction from the beginning with the desired isolation.

## 9. Connection Isolation, DB Default, and Per-Transaction Level

During debugging, three pieces of information are often conflated:

| Information Source | Answers Which Question? | Does Not Guarantee What? |
| --- | --- | --- |
| `DatabaseMetaData.getDefaultTransactionIsolation()` | Which **default** isolation level the DB/driver reports | Does not guarantee the current connection is at that default |
| `Connection.getTransactionIsolation()` | Which isolation level the driver reports **currently on this Connection** | Does not prove all queries ran in the same transaction |
| DB-specific transaction/session inspection command | What session/transaction setting the DB side reports | No single portable SQL syntax across all DBs |

For example, a pool might initialize connections and assign `READ_COMMITTED` per configuration, while DB metadata reports a different default. Those two values do not contradict: one is the **default**, while the other is the **connection's current state**.

Similarly, if a framework manages transactions (such as Spring with declarative transaction isolation), the framework may adjust isolation for the transaction and restore it when done. In that scenario, repository code should obtain connections inside the managed transaction context and avoid changing isolation mid-way, as doing so can break consistency with the transaction manager.

## 10. Choosing Isolation Level by Business Requirements

There is no "strongest is always best" rule for all situations. Higher isolation typically trades off between **consistency**, **concurrency**, locking/versioning overhead, and retry probability.

| Scenario | Consideration | Notes |
| --- | --- | --- |
| Standard read-only reporting tolerating changes between queries | `READ_COMMITTED` is often a reasonable starting point | Choose based on DB default and business correctness |
| A transaction needing repeated reads of the same data | Consider `REPEATABLE_READ` | Snapshot and phantom definitions vary by DB |
| Business logic requiring serial-execution equivalence | Consider `SERIALIZABLE` | Conflicts can fail transactions; requires a retry policy |
| Lowering read overhead and tolerating uncommitted values | `READ_UNCOMMITTED` on DBs that support it | Can read rolled-back data; many DBs do not support it or map it differently |
| Needing to lock a row before updating | May combine isolation with `SELECT ... FOR UPDATE` or appropriate locking | Lock syntax/meaning depends on DB; isolation alone does not replace all business constraints |

For example, raising from `READ_COMMITTED` to `SERIALIZABLE` can cause certain operations to throw serialization/transaction conflict errors instead of returning stale results. In that case, the application must **retry the entire transaction unit** (after rolling back and re-fetching needed state), with a bounded retry limit and avoiding repeating external non-rollbackable side effects, rather than merely re-running a single failed SQL statement.

## 11. Diagnosing Isolation Configuration Errors

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| `setTransactionIsolation(...)` throws `SQLException` | Level unsupported, transaction active, driver/DB rejected | Check `supportsTransactionIsolationLevel`, call timing, SQLState, and driver message |
| Getter does not match requested level | Driver mapped the level, connection state changed, other config logic intervened | Read back after setter, log level name, check pool/framework and DB state |
| `getDefaultTransactionIsolation()` differs from getter | Connection was configured differently from default | Distinguish DB default from current connection state |
| Two reads still differ despite `REPEATABLE_READ` | Two SQL statements not in same transaction; DB semantics differ; transaction committed in between | Check `autoCommit`, transaction boundaries, driver/DB |
| Subsequent request receives unexpected isolation | Connection pool or earlier code failed to reset state | Trace connection lifecycle, pool config, and transaction manager |
| `SERIALIZABLE` throws conflict errors under high load | DB detected transactions cannot validly commit concurrently | Rollback and retry the transaction unit with bounded retries |
| Changing isolation via custom SQL not reflected in getter | Driver does not sync server-side SQL state into JDBC state | Use one consistent mechanism; inspect session/transaction on DB if needed |

Error handling should preserve the root cause and diagnostic details:

~~~java
try {
    connection.setTransactionIsolation(
            Connection.TRANSACTION_SERIALIZABLE);
} catch (SQLException error) {
    System.err.println("SQLState: " + error.getSQLState());
    System.err.println("Vendor code: " + error.getErrorCode());
    System.err.println("Reason: " + error.getMessage());
    throw error;
}
~~~

Not all DBs report serialization errors with the same exception class; `SQLState` and vendor code must be interpreted using DB/driver documentation. Never log passwords or full connection URLs when collecting logs.

## 12. Self-Check Questions

**Question 1.** Must `Connection.getTransactionIsolation()` and `DatabaseMetaData.getDefaultTransactionIsolation()` necessarily match?

No. One reads the **current isolation level of the connection**, while the other reports the **default level advertised by the DB/driver**. A pool or application may have changed the level on the connection.

**Question 2.** Should `setTransactionIsolation(...)` be called when a transaction already has uncommitted SQL statements, or before starting?

Call it **before the transaction**. JDBC defines calling the setter during an active transaction as implementation-defined, so it must not be treated as a safe mid-transaction upgrade/downgrade.

**Question 3.** `supportsTransactionIsolationLevel(SERIALIZABLE)` returns `true`. Can you skip `setTransactionIsolation(...)` and `getTransactionIsolation()`?

No. Returning `true` only indicates the driver/DB **advertises support**. You still must request the level on that connection and verify the value currently reported by JDBC.

**Question 4.** Do two `SELECT` statements with `autoCommit=true`, even with `REPEATABLE_READ` set, necessarily see the same data?

No. They can execute in two separate transactions. To rely on consistency within a multi-statement transaction, set `autoCommit=false` and manage `commit()/rollback()` properly.

**Question 5.** Why must you be careful with isolation on a connection pool?

Because the connection may be handed to another request. Ensure isolation, `autoCommit`, and transaction state are properly restored/closed according to the pool or framework contract.

**Question 6.** Is `TRANSACTION_NONE` a "lighter" alternative to `READ_UNCOMMITTED` for better performance?

No. `TRANSACTION_NONE` indicates **transactions are not supported**, not an isolation level to choose when starting a transaction.

**Key takeaway:** In JDBC, **check support via `DatabaseMetaData` → call `Connection.setTransactionIsolation(level)` before the transaction → read `Connection.getTransactionIsolation()` → execute SQL in the same transaction → explicitly `commit`/`rollback`**. Distinguish what the JDBC driver reports from actual DB-side behavior, and always manage state restoration when connections are reused by a pool.
