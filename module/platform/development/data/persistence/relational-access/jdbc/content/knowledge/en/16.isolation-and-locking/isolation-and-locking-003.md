# Checking Isolation Levels Supported by the Driver and DBMS

## 1. Why Check Transaction Isolation Support?

When multiple **JDBC** connections read and update the same data, what a transaction sees depends on the **transaction isolation level** enforced by the database management system (DBMS). The isolation level affects phenomena such as reading uncommitted data, re-reading a row and seeing a different value, and re-running a query and seeing the row count change. It also affects the likelihood of lock waits, deadlocks, or needing to retry transactions.

For example, an ordering application might read stock via a `ResultSet`, then use a `PreparedStatement` to update it. In the interval between those two statements, another transaction may have modified the same record. Setting the isolation level must be based on **business consistency requirements** and **driver/DBMS capabilities**, rather than simply picking the highest level.

With JDBC, there are three distinct questions to answer:

1. **Which levels do the driver and DBMS advertise as supported?** Check via `DatabaseMetaData`.
2. **Which level is a specific connection currently using?** Read with `Connection.getTransactionIsolation()`; this value can differ from the default due to a pool or application configuration.
3. **How does the DBMS implement that level under concurrent access?** Check the DBMS documentation and test with multiple real transactions. Metadata results cannot replace this step.

```mermaid
flowchart TD
    A[DataSource provides Connection] --> B[DatabaseMetaData]
    B --> C[supportsTransactions]
    C --> D[supportsTransactionIsolationLevel]
    D --> E[getDefaultTransactionIsolation]
    E --> F[Connection.getTransactionIsolation]
    F --> G{Is the required level supported?}
    G -- No --> H[Choose a compatible strategy or report an error]
    G -- Yes --> I[Set level before opening transaction]
    I --> J[Re-read connection level and test behavior]
```

## 2. The Four Standard Isolation Levels in the JDBC API

`java.sql.Connection` defines the following standard constants:

| JDBC Constant | General Meaning | Phenomena that may occur under the standard model |
| --- | --- | --- |
| `TRANSACTION_READ_UNCOMMITTED` | Lowest isolation level of the four standard levels. | May allow uncommitted reads (*dirty reads*), non-repeatable reads, and phantoms. |
| `TRANSACTION_READ_COMMITTED` | Does not read uncommitted data from other transactions. | May allow non-repeatable reads and phantoms. |
| `TRANSACTION_REPEATABLE_READ` | Protects re-reading the same row in the standard isolation model. | Phantoms may occur per the standard definition; many DBMSs enforce stricter behavior. |
| `TRANSACTION_SERIALIZABLE` | Aims for outcomes equivalent to a serial order of transactions. | Prevents the phenomena above under the serializable contract; errors requiring retries can still occur. |

Terms to understand:

- **Dirty read:** transaction A sees B's changes before B commits; B may later roll back.
- **Non-repeatable read:** A reads the same row twice within the same transaction but receives different values because another transaction committed.
- **Phantom read:** A re-runs a conditional query and sees the set of matching rows change because another transaction modified data.
- **Serialization failure:** the DBMS cannot allow a transaction to complete under serializable rules in the current execution schedule; the application may need to roll back and retry the **entire transaction**, depending on error codes and retry policy.

**Do not equate level names with locking algorithms.** A DBMS may use locks, MVCC (*multi-version concurrency control*), snapshots, or a combination of mechanisms. For instance, PostgreSQL handles `READ UNCOMMITTED` requests with `READ COMMITTED` behavior, and PostgreSQL's `REPEATABLE READ` is snapshot-based so it avoids many phantoms that the minimum model allows. These differences are why testing on the actual DBMS is necessary.

JDBC also has `Connection.TRANSACTION_NONE`, meaning **transactions are not supported**. This is not a fifth isolation level to choose for a transactional operation. Modes such as `SNAPSHOT` or vendor-specific snapshot variants also have no matching standard constant among the four JDBC levels; check the driver documentation if you intend to use them.

## 3. APIs for Detecting Isolation Levels

JDBC provides standard APIs in `java.sql.DatabaseMetaData` and `java.sql.Connection`:

| API | Question answered | What must not be inferred |
| --- | --- | --- |
| `meta.supportsTransactions()` | Do the driver/DBMS report transaction support? | Does not guarantee every table type or SQL statement can be rolled back. |
| `meta.supportsTransactionIsolationLevel(level)` | Is the queried standard isolation level advertised as supported? | Does not guarantee every DBMS implements the exact same algorithm or identical concurrency phenomena. |
| `meta.getDefaultTransactionIsolation()` | What is the default isolation level reported by the driver/DBMS? | Not necessarily equal to the level applied to a connection borrowed from a pool. |
| `connection.getTransactionIsolation()` | What isolation level is the JDBC connection reporting? | Does not fully describe DBMS-specific options or concurrency outcomes. |
| `connection.setTransactionIsolation(level)` | Requests setting a standard isolation level on the connection. | Should not be called mid-transaction; commit behavior when changing levels mid-transaction is implementation-defined. |
| `connection.getAutoCommit()` | Is the connection auto-committing each SQL statement or managed manually? | Auto-commit is **not** an isolation level and does not replace checking isolation. |

The levels passed to `supportsTransactionIsolationLevel` or `setTransactionIsolation` are **integer constants on `Connection`**, not SQL name strings. Passing an invalid or unsupported level value may throw `SQLException`/`SQLFeatureNotSupportedException` depending on the driver.

A connection may report `TRANSACTION_READ_COMMITTED` when metadata indicates the default is `TRANSACTION_REPEATABLE_READ`, for example because application or pool configuration altered the session. Therefore, **print both the default and current levels** when diagnosing issues.

## 4. Complete Example: Listing Advertised Supported Levels

The following Java snippet uses `DataSource` to obtain the exact type of connection the application will use. It only reads information from the driver and connection; it **does not change isolation** or run write transactions.

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.SQLException;
import java.util.Objects;

public final class IsolationInspector {
    private static final int[] LEVELS = {
        Connection.TRANSACTION_READ_UNCOMMITTED,
        Connection.TRANSACTION_READ_COMMITTED,
        Connection.TRANSACTION_REPEATABLE_READ,
        Connection.TRANSACTION_SERIALIZABLE
    };

    private IsolationInspector() {}

    public static void inspect(DataSource dataSource) throws SQLException {
        Objects.requireNonNull(dataSource, "dataSource");

        try (Connection connection = dataSource.getConnection()) {
            DatabaseMetaData meta = connection.getMetaData();

            System.out.printf("DBMS: %s %s%n",
                meta.getDatabaseProductName(),
                meta.getDatabaseProductVersion());
            System.out.printf("JDBC driver: %s %s%n",
                meta.getDriverName(),
                meta.getDriverVersion());

            System.out.println("Supports transactions: "
                + meta.supportsTransactions());
            System.out.println("Default isolation: "
                + levelName(meta.getDefaultTransactionIsolation()));
            System.out.println("Current connection isolation: "
                + levelName(connection.getTransactionIsolation()));
            System.out.println("Current auto-commit: "
                + connection.getAutoCommit());

            for (int level : LEVELS) {
                boolean supported =
                    meta.supportsTransactionIsolationLevel(level);
                System.out.printf("%-20s : %s%n",
                    levelName(level), supported ? "SUPPORTED" : "NOT SUPPORTED");
            }
        }
    }

    public static String levelName(int level) {
        switch (level) {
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
                return "UNKNOWN(" + level + ")";
        }
    }
}
```

How to invoke (assuming the application has configured `dataSource`):

```java
IsolationInspector.inspect(dataSource);
```

Example **format** of output you might see, not a fixed output for all DBMSs:

```text
DBMS: <DBMS name> <version>
JDBC driver: <driver name> <version>
Supports transactions: true
Default isolation: READ_COMMITTED
Current connection isolation: READ_COMMITTED
Current auto-commit: true
READ_UNCOMMITTED     : SUPPORTED
READ_COMMITTED       : SUPPORTED
REPEATABLE_READ      : SUPPORTED
SERIALIZABLE         : SUPPORTED
```

Do not copy this illustrative output as an assumption for a real system. Output depends on the DBMS, driver, version, session configuration, and `DataSource` configuration.

## 5. Choosing an Appropriate Isolation Level Before Starting a Transaction

Once you know which levels are advertised as supported, the application can request a specific level via `setTransactionIsolation()`. Perform this **before the transaction starts**; according to JDBC, whether the driver auto-commits when changing levels during an active transaction is implementation-defined.

PostgreSQL example with a probe table:

```sql
CREATE TABLE isolation_probe (
    id BIGINT PRIMARY KEY,
    observed_value INTEGER NOT NULL
);

INSERT INTO isolation_probe (id, observed_value) VALUES (1, 10);
```

The snippet below requests `REPEATABLE_READ` for a read unit of work, checks the connection level returned, and uses `PreparedStatement`/`ResultSet`. The example assumes the pool provides connections in auto-commit mode to ensure there is no pre-existing transaction managed by the caller.

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class IsolationReadService {
    private final DataSource dataSource;

    public IsolationReadService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public int readValue(long id) throws SQLException {
        int required = Connection.TRANSACTION_REPEATABLE_READ;

        try (Connection connection = dataSource.getConnection()) {
            if (!connection.getAutoCommit()) {
                throw new SQLException(
                    "Example requires a connection without an active manual transaction"
                );
            }

            DatabaseMetaData meta = connection.getMetaData();
            if (!meta.supportsTransactions()
                    || !meta.supportsTransactionIsolationLevel(required)) {
                throw new SQLException("DBMS/driver does not support the requested level");
            }

            int originalLevel = connection.getTransactionIsolation();
            boolean transactionStarted = false;
            boolean transactionEnded = false;
            Throwable primaryFailure = null;

            try {
                // Set level before disabling auto-commit and running SQL.
                connection.setTransactionIsolation(required);
                if (connection.getTransactionIsolation() != required) {
                    throw new SQLException("Re-read isolation level differs from requested level");
                }

                connection.setAutoCommit(false);
                transactionStarted = true;

                int value;
                try (PreparedStatement statement = connection.prepareStatement(
                        "SELECT observed_value FROM isolation_probe WHERE id = ?")) {
                    statement.setLong(1, id);
                    try (ResultSet rows = statement.executeQuery()) {
                        if (!rows.next()) {
                            throw new SQLException("Record not found id=" + id);
                        }
                        value = rows.getInt(1);
                    }
                }

                connection.commit();
                transactionEnded = true;
                return value;
            } catch (SQLException | RuntimeException failure) {
                primaryFailure = failure;
                if (transactionStarted && !transactionEnded) {
                    try {
                        connection.rollback();
                        transactionEnded = true;
                    } catch (SQLException rollbackFailure) {
                        failure.addSuppressed(rollbackFailure);
                    }
                }
                throw failure;
            } finally {
                // Restore configuration only when the transaction has ended
                // or never started. Do not inadvertently commit by resetting.
                if (!transactionStarted || transactionEnded) {
                    try {
                        if (transactionStarted) {
                            connection.setAutoCommit(true);
                        }
                        connection.setTransactionIsolation(originalLevel);
                    } catch (SQLException restoreFailure) {
                        if (primaryFailure != null) {
                            primaryFailure.addSuppressed(restoreFailure);
                        } else {
                            throw restoreFailure;
                        }
                    }
                }
            }
        }
    }
}
```

Key points in the example:

- `supportsTransactionIsolationLevel(required)` is a step to **check advertised capability**, not an absolute guarantee of DBMS behavior.
- `getTransactionIsolation()` verifies the isolation state reported by the driver after setting it. It still does not replace concurrency testing.
- All business SQL statements run **on the same `Connection`** between `setAutoCommit(false)` and `commit()`/`rollback()`.
- The pattern calls `rollback()` for both `SQLException` and unchecked Java exceptions; if rollback fails, the additional cause is attached in `getSuppressed()`.
- The pattern attempts to restore the original `autoCommit` and isolation before returning the connection to the pool, **only when the transaction has ended or never started**. If rollback/commit has an uncertain outcome, closing the connection and the pool's policy for evicting broken connections must be verified separately.

If using a framework that already manages transactions or a `Connection` passed from a caller, **do not arbitrarily alter the isolation level** in this manner: the transaction owner must select the appropriate level at the transaction start boundary.

## 6. Distinguishing Default Level, Requested Level, and Effective Level

At least three values should be recorded when configuring:

| Value | Source | Example scenario |
| --- | --- | --- |
| **Advertised default** | `meta.getDefaultTransactionIsolation()` | DBMS/driver reports `REPEATABLE_READ`. |
| **Connection-reported level** | `connection.getTransactionIsolation()` | Pool configured the session to `READ_COMMITTED`. |
| **Business-requested level** | `connection.setTransactionIsolation(required)` | Business logic requires `SERIALIZABLE`. |

In some DBMSs, the requested level may be mapped to another level's behavior or influenced by session-specific settings. For example, `READ_UNCOMMITTED` may be accepted by the API without actually permitting dirty reads. Therefore, **a `getTransactionIsolation()` value matching the requested constant is still insufficient to prove all concurrency phenomena**.

When server-side verification is needed, configuration parameters can be inspected per DBMS; for instance, PostgreSQL supports:

```sql
SHOW transaction_isolation;
SHOW default_transaction_isolation;
```

These two `SHOW` commands are **not portable SQL**; they illustrate cross-checking the server session against what the driver reports. For other DBMSs, use the corresponding syntax or system views. Run verification queries on the **exact connection** under investigation, avoiding using a different connection that might have different session settings.

## 7. Testing Actual Behavior with Two Independent Connections

Metadata checks only describe capabilities. To know whether an isolation level meets business requirements, run experiments on **two concurrent connections** from the same `DataSource`, using a dedicated test table and starting from a known data state.

Example observing the possibility of a *non-repeatable read* with `isolation_probe` from section 5:

| Order | Connection A | Connection B |
| --- | --- | --- |
| 1 | Set the level to test **before opening the transaction**; `setAutoCommit(false)`. | Set an appropriate level; `setAutoCommit(false)`. |
| 2 | `SELECT observed_value FROM isolation_probe WHERE id = 1`; record value `10`. | No changes yet. |
| 3 | Keep transaction A open. | `UPDATE isolation_probe SET observed_value = 11 WHERE id = 1`; `commit()`. |
| 4 | Re-run the same `SELECT` on A; record the result. | Transaction already ended. |
| 5 | `commit()` or `rollback()` A to finish. | Reset the test table to its initial state in a new transaction. |

In many `READ_COMMITTED` implementations, A's second read may return `11`; with snapshot-based `REPEATABLE_READ`, A may still see `10`. However, **do not treat this result as invariant across all drivers/DBMSs**: depending on locking and isolation mechanisms, B's update step might wait, be rejected, or require adjusting the experiment sequence. Do not run this experiment on production data.

Types of tests to include:

1. **Dirty read:** B updates without committing; A attempts to read, then B rolls back. Do not let test transactions affect real data.
2. **Non-repeatable read:** A reads the same row twice, B modifies and commits in between.
3. **Phantom:** A queries with a condition twice, B inserts/deletes a matching row and commits between the two reads.
4. **Write contention:** two transactions update the same record or the same dataset; observe locks, deadlocks, serialization failures, and retry policies.

Do not conclude that the DBMS prevents all concurrency errors simply because `SERIALIZABLE` was set. This level may **reject a transaction** to preserve serializability. The application must identify retryable error types, re-run the **entire unit of work** with a new transaction, and avoid repeating side effects outside the database.

## 8. Factors That Cause Test Results to Differ

### 8.1. Different Drivers, DBMSs, and Versions

Drivers and DBMSs may report different support ranges. Even when two systems both report `REPEATABLE_READ`, snapshot/locking behavior, phantoms, write conflicts, and read timing may differ. Record the versions from `getDriverVersion()` and `getDatabaseProductVersion()` to reproduce issues.

### 8.2. Connection Pools and Session Settings

With a pooled `DataSource`, a borrowed connection may have custom isolation, auto-commit, read-only, or session state configured. Borrowing time is when `getTransactionIsolation()` should be read to determine the level reported by the **connection**. When an application changes isolation itself, it needs rules to restore it before returning to the pool or ensure the pool resets reliably. Returning a connection with an unfinished transaction to the pool can leak state across requests.

### 8.3. Permissions, Engines, and Operation Types

Transaction support may depend on the table engine or SQL type. Some DDL operations can trigger an implicit commit. `supportsTransactions()` is a useful check, but **does not prove** that every change can be rolled back; test with the specific tables and operation types the application uses.

### 8.4. `setReadOnly` and Timeouts Do Not Replace Isolation

`connection.setReadOnly(true)` is a read-only hint/mode depending on driver/DBMS capability, **not** one of the isolation levels. `Statement.setQueryTimeout()` limits execution time per driver capability and likewise does not alter transaction consistency. `FOR UPDATE` reads or explicit locks are separate mechanisms that may be needed when resolving contention, but they are not equivalent to raising the entire connection's isolation level.

## 9. Common Mistakes and How to Handle Them

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Assuming all four levels are always supported | `setTransactionIsolation()` may fail or the level may lack expected behavior. | Use `supportsTransactionIsolationLevel()` and test empirically. |
| Using `getDefaultTransactionIsolation()` to describe a borrowed connection | Ignores different pool/session settings. | Also call `connection.getTransactionIsolation()`. |
| Checking only `supportsTransactions()` | Does not reveal specific isolation levels or whether table engines support rollback. | Verify each level and the tables/engines in use. |
| Changing isolation mid-transaction | May cause unintended commits or errors depending on the driver. | Set before the transaction; let the transaction-owning layer do it. |
| Assuming `READ_UNCOMMITTED` always allows dirty reads | Some DBMSs promote behavior to a stronger isolation level. | Read DBMS docs and verify with two transactions. |
| Assuming `REPEATABLE_READ` behaves identically across all DBMSs | Easy to be wrong about phantoms, snapshots, or locks. | Test the phenomena to guard against on the target driver/DBMS. |
| Not resetting isolation when returning to pool | Subsequent transactions may run at an unintended level. | Restore safely and verify the pool's reset configuration. |
| Keeping a transaction after a concurrency error | Causes cascading errors or holds locks too long. | Roll back, classify the error, and retry the entire transaction when appropriate. |

When metadata reports the required level is unsupported, **do not automatically downgrade** if doing so alters business guarantees. Options must be decided explicitly: use a verified equivalent level, redesign the SQL/locking, or reject the operation with a message that configuration requirements are unmet. If `setTransactionIsolation()` throws `SQLException`, log the SQLState/vendor code for diagnosis and close the connection per the pool contract.

## 10. Process for Choosing Isolation Levels in a JDBC Application

A practical process to apply during implementation and integration testing:

1. **State business invariants clearly.** For example, disallow negative balances, do not allocate beyond stock, or require a point-in-time consistent report.
2. **Determine the desired isolation level.** Choose a level that serves the invariant while considering lock wait, conflict, and retry costs; do not assume higher levels are always faster or better.
3. **Inspect capabilities.** From the actual `DataSource`, read `supportsTransactions()`, `supportsTransactionIsolationLevel()`, the default level, and the current level.
4. **Set before the transaction.** Call `setTransactionIsolation()` in the transaction owner; re-read `getTransactionIsolation()` and avoid changing it while a transaction is active.
5. **Run multi-connection tests.** Reproduce the phenomena to prevent, comparing results and errors on the exact driver/DBMS/version.
6. **Verify completion and restoration.** Explicitly `commit`/`rollback`, and prevent connections or pools from carrying over isolation/transaction state from prior requests.
7. **Document and monitor.** When upgrading drivers, switching DBMSs, or changing pool settings, re-run support checks and concurrency experiments.

## 11. Key Takeaways

JDBC lets you **inspect** isolation levels via `DatabaseMetaData.supportsTransactions()`, `supportsTransactionIsolationLevel()`, and `getDefaultTransactionIsolation()`, and then check a **specific connection** with `getTransactionIsolation()`. To request a level, use `setTransactionIsolation()` **before opening a transaction** and verify the state again. However, the advertised supported level, the level reported by the connection, and actual concurrency guarantees are three distinct concerns. Only by combining standard APIs, DBMS documentation, and multi-connection testing does an application have a solid basis for choosing the right isolation level for its CRUD operations and transactions.
