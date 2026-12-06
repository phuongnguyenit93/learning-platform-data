# Reading and Setting Isolation Levels via Connection

When a Java application uses **JDBC** to access a relational database, multiple transactions can run concurrently on related rows of data. The *transaction isolation level* determines which changes from other transactions a transaction is permitted to observe, thereby affecting consistency, concurrency, and lock contention.

In the **Isolation and Locking** chapter, this lesson focuses on two methods of `java.sql.Connection`:

- `getTransactionIsolation()`: **reads** the isolation level currently configured for the connection.
- `setTransactionIsolation(int level)`: **sets** the connection's isolation level for subsequent transactions to use according to the rules of the driver and database management system (DBMS).

You will also use `DataSource` to obtain connections, `DatabaseMetaData` to check support, `PreparedStatement` and `ResultSet` to test reading data, and `commit()`/`rollback()` to end transactions properly.

## 1. Why Care About the Isolation Level?

Suppose two JDBC connections concurrently access account `id = 42`:

1. Transaction A reads a balance of `100.00`.
2. Transaction B updates the balance to `150.00` and `commit`s.
3. Transaction A re-reads the balance within the **same transaction**.

At some isolation levels, A may read `150.00` on the second read; at other levels, A continues to see `100.00`, must wait for B, or receives an error on conflict. The exact result also depends on the DBMS, how it implements isolation, and when the two transactions execute their statements.

Three fundamental phenomena to distinguish:

| Phenomenon | Scenario |
| --- | --- |
| **Dirty read** | A reads B's **uncommitted** change; later B `rollback`s, so the value A saw was never confirmed. |
| **Non-repeatable read** | A reads the **same row** twice in one transaction and sees different values because B modifies it and `commit`s between the two reads. |
| **Phantom read** | A re-runs a conditional query, such as `WHERE status = 'OPEN'`, and sees the matching row set change because B inserts/deletes or modifies rows and `commit`s. |

Isolation levels can also affect the likelihood of other anomalies such as **write skew** or lost updates, but the three phenomena above form the classic JDBC classification. Do not assume that merely choosing an isolation level automatically makes every business rule safe; conditional updates, database constraints, or explicit locks may still be required.

## 2. Isolation Constants in JDBC

`Connection` defines the following `int` constants:

| JDBC Constant | Numeric Value | Dirty read | Non-repeatable read | Phantom read |
| --- | ---: | --- | --- | --- |
| `Connection.TRANSACTION_READ_UNCOMMITTED` | `1` | Possible | Possible | Possible |
| `Connection.TRANSACTION_READ_COMMITTED` | `2` | Prevented | Possible | Possible |
| `Connection.TRANSACTION_REPEATABLE_READ` | `4` | Prevented | Prevented | Possible |
| `Connection.TRANSACTION_SERIALIZABLE` | `8` | Prevented | Prevented | Prevented |

The table describes the **minimum guarantees under the JDBC classification**, not that every DBMS is forced to allow each phenomenon marked "Possible". A DBMS may provide stronger guarantees than the minimum or use a different mechanism to achieve consistency. For example, a DBMS using MVCC might avoid phantom reads at `REPEATABLE_READ`, even though the JDBC description still allows that phenomenon at that level. Some DBMSs do not support all four levels, or map requests to the nearest level.

There is also `Connection.TRANSACTION_NONE` (value `0`), meaning **transactions are not supported**; this is not an isolation level to choose when trying to reduce locking.

### Do Not Confuse Isolation Levels with Locks

An isolation level describes **what results a transaction can observe**. A DBMS may implement that via locks, data versioning (*MVCC*), conflict detection, or a combination of techniques. Therefore:

- You cannot assert that every `SELECT` at `REPEATABLE_READ` holds a read lock until `commit`.
- `SERIALIZABLE` does not necessarily execute all transactions sequentially; a DBMS may run them concurrently but reject a transaction when it detects an unserializable outcome.
- `READ_COMMITTED` does not protect every business decision based on a previously read snapshot.

Higher isolation levels can generally increase lock waiting, retries, or resource consumption, but specific costs must be measured on the actual DBMS and workload.

## 3. Reading the Current Isolation Level via Connection

When obtaining a connection from `DataSource`, call `getTransactionIsolation()` to find out the current configuration of **that connection**:

```java
import java.sql.Connection;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class IsolationInspector {
    public static String currentIsolation(DataSource dataSource)
            throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            int level = connection.getTransactionIsolation();
            return isolationName(level);
        }
    }

    private static String isolationName(int level) {
        switch (level) {
            case Connection.TRANSACTION_NONE:
                return "NONE (transaction not supported)";
            case Connection.TRANSACTION_READ_UNCOMMITTED:
                return "READ_UNCOMMITTED";
            case Connection.TRANSACTION_READ_COMMITTED:
                return "READ_COMMITTED";
            case Connection.TRANSACTION_REPEATABLE_READ:
                return "REPEATABLE_READ";
            case Connection.TRANSACTION_SERIALIZABLE:
                return "SERIALIZABLE";
            default:
                return "Unrecognized: " + level;
        }
    }
}
```

`getTransactionIsolation()` returns an integer belonging to the `Connection.TRANSACTION_*` constants. Do not compare the value against strings or infer it from the DBMS name; use the JDBC constants to keep code readable.

**Note on configuration source:** the actual value on a connection can be determined by the DBMS, JDBC URL, driver, connection pool manager, or application configuration. Do not assume all environments share the same isolation level. `getTransactionIsolation()` reports the level for the connection being held, while how the DBMS handles individual queries must still be verified against specifications and testing.

## 4. Checking Whether the Driver/DBMS Supports the Desired Level

JDBC provides `DatabaseMetaData` to query transaction capabilities:

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class IsolationSupport {
    public static void inspect(DataSource dataSource) throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            DatabaseMetaData metadata = connection.getMetaData();

            System.out.println("Supports transactions: "
                    + metadata.supportsTransactions());
            System.out.println("Default level per metadata: "
                    + metadata.getDefaultTransactionIsolation());
            System.out.println("Level on this Connection: "
                    + connection.getTransactionIsolation());

            int requested = Connection.TRANSACTION_REPEATABLE_READ;
            boolean supported =
                    metadata.supportsTransactionIsolationLevel(requested);
            System.out.println("Supports REPEATABLE_READ: " + supported);
        }
    }
}
```

Meaning of the methods:

| API | Question answered |
| --- | --- |
| `DatabaseMetaData.supportsTransactions()` | Does the database/driver report transaction support? |
| `DatabaseMetaData.getDefaultTransactionIsolation()` | What is the default isolation level reported by metadata? |
| `DatabaseMetaData.supportsTransactionIsolationLevel(level)` | Is a specific level advertised as supported by the driver/DBMS? |
| `Connection.getTransactionIsolation()` | Which isolation level does the **active** connection report? |

The **default** and **current** values do not necessarily match. The pool or connection configuration may have set a different level. Metadata is a useful check, but does not replace verification with real transactions: advertised capabilities also depend on the driver version, DBMS, and specific rules.

If `supportsTransactionIsolationLevel(level)` returns `false`, do not rely on that level in business logic. If it returns `true` yet `setTransactionIsolation(level)` still throws `SQLException`, handle the error and verify permissions, transaction state, configuration, driver, and DBMS.

## 5. Setting the Isolation Level with setTransactionIsolation

Direct syntax:

```java
connection.setTransactionIsolation(
        Connection.TRANSACTION_REPEATABLE_READ);
```

**Set the isolation level before starting work in a transaction.** According to JDBC, if `setTransactionIsolation(...)` is called while a transaction is active, the result is *implementation-defined*; some DBMSs reject it, while others have specific rules. Therefore, do not switch isolation levels between two SQL statements and expect them to use two different levels consistently across all DBMSs.

General flow:

```mermaid
flowchart TD
    A[Obtain Connection from DataSource] --> B[Check configuration and support]
    B --> C[setTransactionIsolation before transaction]
    C --> D[setAutoCommit false]
    D --> E[Execute SQL via PreparedStatement]
    E --> F{Success?}
    F -->|Yes| G[commit]
    F -->|No| H[rollback]
    G --> I[Restore configuration once transaction has ended]
    H --> I
    I --> J[close / return Connection to pool]
```

Simply calling `setTransactionIsolation(...)` on a connection with `autoCommit` enabled **does not create a multi-statement transaction**. In `autoCommit=true` mode, each SQL statement is confirmed according to JDBC's statement-completion rules; two `SELECT` statements typically do not belong to the same transaction. To check stability across multiple reads within a single transaction, `setAutoCommit(false)` is required, ending with `commit()` or `rollback()`.

### Complete Example: Reading Twice in REPEATABLE_READ

Suppose there is a table:

```sql
CREATE TABLE accounts (
    id BIGINT PRIMARY KEY,
    balance DECIMAL(18, 2) NOT NULL
);
```

The example below reads the balance twice on the **same connection and within the same transaction**. Another party modifying the account between the two reads is not simulated directly inside this method; observing conflicts requires coordinating with a second connection.

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;
import java.util.Objects;
import javax.sql.DataSource;

public final class AccountReadService {
    private final DataSource dataSource;

    public AccountReadService(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public BigDecimal[] readTwice(long accountId) throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            // Example managing transactions manually starting from autoCommit=true.
            if (!connection.getAutoCommit()) {
                throw new SQLException("Example requires Connection with autoCommit=true");
            }

            DatabaseMetaData metadata = connection.getMetaData();
            int target = Connection.TRANSACTION_REPEATABLE_READ;
            if (!metadata.supportsTransactionIsolationLevel(target)) {
                throw new SQLFeatureNotSupportedException(
                        "Driver/DBMS does not advertise REPEATABLE_READ support");
            }

            int originalLevel = connection.getTransactionIsolation();
            boolean transactionFinished = false;

            try {
                // Set before the transaction begins.
                connection.setTransactionIsolation(target);
                connection.setAutoCommit(false);

                try {
                    BigDecimal first = readBalance(connection, accountId);
                    BigDecimal second = readBalance(connection, accountId);

                    connection.commit();
                    transactionFinished = true;
                    return new BigDecimal[] { first, second };
                } catch (SQLException | RuntimeException failure) {
                    try {
                        connection.rollback();
                        transactionFinished = true;
                    } catch (SQLException rollbackError) {
                        failure.addSuppressed(rollbackError);
                    }
                    throw failure;
                }
            } finally {
                if (transactionFinished) {
                    // Only switch autoCommit back to true after successful commit/rollback.
                    connection.setAutoCommit(true);
                    connection.setTransactionIsolation(originalLevel);
                }
                // If ending the transaction failed: do not force autoCommit=true.
                // The Connection will be closed; the pool needs a policy to discard/reset
                // connections with uncertain transaction state.
            }
        }
    }

    private static BigDecimal readBalance(Connection connection, long id)
            throws SQLException {
        String sql = "SELECT balance FROM accounts WHERE id = ?";

        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, id);
            try (ResultSet rows = statement.executeQuery()) {
                if (!rows.next()) {
                    throw new SQLException("Account not found id=" + id);
                }
                return rows.getBigDecimal(1);
            }
        }
    }
}
```

Usage (assuming the application has configured `dataSource`):

```java
AccountReadService service = new AccountReadService(dataSource);
BigDecimal[] balances = service.readTwice(42L);
System.out.println("Read 1: " + balances[0]);
System.out.println("Read 2: " + balances[1]);
```

At `REPEATABLE_READ`, according to the JDBC guarantee, re-reading a row in the same transaction will not suffer a non-repeatable read. However, **without running transaction B in parallel, the example does not yet demonstrate concurrency properties**; it primarily illustrates where to place isolation configuration, the transaction lifecycle, and how to read data.

Key points to note in the code:

1. The isolation level is checked with `supportsTransactionIsolationLevel`, then set with `setTransactionIsolation` **before** `setAutoCommit(false)` and the SQL statements.
2. Both reads use the same `Connection` and are grouped into one transaction. `PreparedStatement` and `ResultSet` are closed promptly via `try-with-resources`.
3. If a read fails, the application attempts `rollback`; any rollback error is attached to the first exception via `addSuppressed`.
4. The pattern restores `autoCommit` and the previous isolation level only after confirming or rolling back successfully. If ending the transaction fails, do not blindly call `setAutoCommit(true)`: under the JDBC contract, switching from `false` to `true` while a transaction is active may cause it to `commit`.
5. The connection may come from a pool. In production, follow the pool library's connection management/reset/eviction policy; if restoring configuration fails, do not continue using the connection as if its state were clean. Do not infer that every `DataSource` automatically resets in the same way.

If `commit()` throws an error due to a lost connection, **the commit outcome may be undetermined**, even if the application subsequently attempts to roll back. Do not assume the data was definitely not written, or automatically retry a transaction with business side effects without a verification/idempotency mechanism.

The code checks `autoCommit=true` to make the assumption explicit; if the application has a transaction manager or a pool configured with `autoCommit=false`, let the transaction owner manage setting the isolation level and ending the transaction. Avoid altering connection state managed by a framework.

## 6. Experiment with Two Connections: READ_COMMITTED and REPEATABLE_READ

Suppose there is a row `accounts(id=42, balance=100.00)`. Open two independent connections `A` and `B`, and execute controlled steps in a test environment (no need for `Thread.sleep` to "guess" execution timing):

| Step | Connection A | Connection B |
| ---: | --- | --- |
| 1 | `setTransactionIsolation(READ_COMMITTED)`, `setAutoCommit(false)`. | |
| 2 | `SELECT balance ... WHERE id=42` → `100.00`. | |
| 3 | | `UPDATE accounts SET balance=150.00 WHERE id=42` then `commit`. |
| 4 | Re-read the same SQL on A. | |
| 5 | `commit`/`rollback` A, close the connections. | |

With a DBMS implementing `READ_COMMITTED` per statement, A **may** see `150.00` in step 4: this level does not guarantee that two reads of one row yield the same result. Actual results must be verified on the DBMS in use.

Repeat the experiment with connection A set to `REPEATABLE_READ` **before running SQL**. By the JDBC guarantee, non-repeatable reads will be prevented; depending on the DBMS, B may wait for A to finish, or A may continue seeing the `100.00` snapshot. Do not treat whether B blocks or does not block as a universal property of JDBC.

Another scenario to investigate **phantom reads**: A runs `SELECT COUNT(*) FROM orders WHERE status='PENDING'`, B inserts another `PENDING` order and `commit`s, and then A re-runs the same `COUNT` in the same transaction. At a level that permits phantoms, A may see the count increase; at `SERIALIZABLE`, the DBMS must ensure an effect equivalent to a valid serial order, either by blocking or reporting a conflict error.

If B is blocked at step 3, do not wait indefinitely: use a timeout and actively end transaction A to observe the outcome. Each connection must have its own transaction and be closed after the experiment.

## 7. Common Pitfalls When Changing Isolation Levels

| Practice / Phenomenon | Issue | Resolution |
| --- | --- | --- |
| Reading `getDefaultTransactionIsolation()` and assuming every connection uses that level. | Pools, sessions, or the application may alter the actual isolation level. | Call `getTransactionIsolation()` on the exact `Connection` being used. |
| Calling `setTransactionIsolation(...)` after the first `SELECT` in a transaction. | Changing isolation mid-transaction has DBMS/driver-dependent results. | Select isolation **before** the transaction; do not change it between SQL statements. |
| Using `setTransactionIsolation(...)` while leaving `autoCommit=true` when a snapshot across multiple queries is needed. | Two statements may run as two independent transactions. | Manage via `setAutoCommit(false)` and `commit`/`rollback` on the same connection. |
| Using `TRANSACTION_NONE` to "disable isolation". | This flag indicates **no transaction support**, not a performance optimization. | Choose an actually supported isolation level. |
| Trusting only `supportsTransactionIsolationLevel` metadata. | Metadata does not reveal all operational rules or specific configuration issues. | Test with two connections and verify against the target DBMS/driver. |
| Setting `SERIALIZABLE` for every query without measuring. | Can increase lock waits, conflicts, serialization errors, and retry counts. | Choose a level fitting the requirements and monitor latency, retries, deadlocks, and throughput. |
| Calling `setAutoCommit(true)` in `finally` when the transaction has not ended. | JDBC may `commit` unfinished work. | Explicitly `commit` or `rollback` before restoring configuration. |
| Changing isolation on a connection and returning it directly to the pool. | Subsequent requests may inherit unexpected configuration if the pool does not reset thoroughly. | Follow the pool contract, restore configuration when safe, and define an eviction policy for broken connections. |
| Using isolation instead of checking business conditions. | Business constraints can still be violated under certain levels/implementations. | Use `UPDATE ... WHERE ...`, SQL constraints, version checks, or locks when needed. |

### About Direct SQL for Setting Isolation

Some DBMSs allow statements such as `SET TRANSACTION ISOLATION LEVEL ...` or `SET SESSION ...`, but syntax and effective scope differ. When writing portable JDBC, prefer `Connection.setTransactionIsolation(...)` if supported by the driver. Avoid changing isolation via raw SQL and then assuming the driver's `getTransactionIsolation()` always fully reflects that state, unless the exact integration behavior has been verified.

### About Read-Only Transactions

`Connection.setReadOnly(true)` is a **hint** to the driver/DBMS that the connection is intended for read operations. It is not an isolation level, does not guarantee preventing all write operations, and should be set before a transaction starts per driver requirements. A transaction at `READ_COMMITTED` remains `READ_COMMITTED` even after calling `setReadOnly(true)`.

## 8. Choosing Isolation Levels According to Business Requirements

There is no single optimal choice for every feature. Start from the business invariant to protect, then verify real behavior:

| Case | Consideration |
| --- | --- |
| Listing lookups, displaying general information | `READ_COMMITTED` may be suitable if results changing between queries is acceptable. |
| Two reads must retain the same row value within a transaction | Consider `REPEATABLE_READ` or higher; verify on the DBMS. |
| Transactions deciding based on a row set and requiring serializable outcomes | May require `SERIALIZABLE`, explicit locks, or appropriate data structures/constraints. |
| Deducting inventory that must not go negative | Use conditional update SQL like `UPDATE stock SET qty=qty-? WHERE id=? AND qty>=?`; check updated row count, within a transaction if related steps exist. |
| Multiple users editing the same record over a long UI session | Use `version`/optimistic locking to detect stale data; do not keep a transaction open while a user is entering input. |

If using `SERIALIZABLE`, some DBMSs may report a serialization failure; the transaction must be rolled back, and then only the **entire unit of work** should be retried with a limit and when permitted by business logic. Do not retry a single failed SQL step within a transaction while ignoring previously read data assumptions. For operations with external side effects such as money transfers, sending emails, or calling payment services, add idempotency or outbox mechanisms where appropriate.

Monitor **connection hold time, transaction duration, lock wait time, deadlock/serialization failure rate, p95/p99 latency**, and retry counts. Raising isolation does not replace query tuning, indexing, and keeping transactions short.

## 9. Self-Check Exercises

**Context:** a JDBC service aggregates order status using two `SELECT` queries on the same data. In the development environment, the two results appear consistent; in production, the results sometimes differ.

1. Write JDBC code to **read** the isolation level on a connection borrowed from a `DataSource`. Why shouldn't you rely solely on the metadata default level?
2. If the business logic requires no *non-repeatable reads*, how would you check support and which methods would you call, in what order, before running the two SQL statements?
3. Why does calling `setTransactionIsolation(Connection.TRANSACTION_REPEATABLE_READ)` while keeping `autoCommit=true` fail to guarantee that two `SELECT`s belong to the same transaction?
4. After a `SQLException` on the second statement, what must you do before returning the connection to the pool? Why can't you always call `setAutoCommit(true)` immediately inside `finally`?
5. If the DBMS implements `SERIALIZABLE` by rejecting conflicting transactions, should you infinitely retry each failed SQL statement?

**Suggested Answers:**

- (1) Obtain a `Connection` and call `getTransactionIsolation()`; metadata reports the advertised default, whereas the pool may have altered the setting.
- (2) Use `getMetaData().supportsTransactionIsolationLevel(Connection.TRANSACTION_REPEATABLE_READ)`; then call `setTransactionIsolation(...)` **before** `setAutoCommit(false)` and the queries; finish with `commit` or `rollback`.
- (3) When `autoCommit=true`, statements typically run as separate transactions, so repeatable reads within the **same** transaction are not formed.
- (4) Attempt `rollback`, preserve the original exception, and close the connection; only restore `autoCommit` after confirming the transaction ended successfully, while following the pool's reset/eviction mechanism.
- (5) No; roll back and retry the entire transaction only if the error is retryable and the operation is safe to repeat, with a retry limit.

**Key Takeaway:** `Connection.getTransactionIsolation()` reports the connection's current configuration; `Connection.setTransactionIsolation(level)` sets the isolation level **before a transaction starts**. Verify support via `DatabaseMetaData`, use the **same connection** and `setAutoCommit(false)` when multiple SQL statements are needed in one transaction, finish explicitly with `commit`/`rollback`, and verify isolation characteristics on the actual DBMS.
