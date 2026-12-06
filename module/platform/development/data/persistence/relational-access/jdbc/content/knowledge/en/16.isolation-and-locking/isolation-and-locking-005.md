# Identifying Lost Updates During Read–Modify–Write in JDBC

In the **Isolation and Locking** chapter, one dangerous concurrency bug is the **lost update**. It occurs when two transactions read the same value, each computes a new value based on what it read, and then both write their results in turn. The later write can **overwrite the earlier write's result**, causing a valid update to vanish.

For example, an account has 100,000 VND. Two concurrent requests withdraw 10,000 VND and 20,000 VND. If each reads the initial balance of 100,000, computes the remaining balance locally, and runs `UPDATE account SET balance = ?`, the final result may be **80,000 or 90,000 VND** instead of **70,000 VND**. Both SQL statements may succeed while the business outcome is still wrong.

With JDBC, recognizing this bug requires understanding `Connection` transaction boundaries, how `PreparedStatement` executes `SELECT`/`UPDATE`, the meaning of isolation levels, and the database's locking or conflict-detection mechanisms. This lesson presents the symptoms, the interleaving schedule that causes the bug, three prevention strategies, and how to verify them on an actual driver/DB.

## 1. The Read–Modify–Write Pattern Prone to Lost Updates

Suppose there is a table:

```sql
CREATE TABLE account (
    id      BIGINT PRIMARY KEY,
    balance DECIMAL(18, 2) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT account_balance_nonnegative CHECK (balance >= 0)
);
```

The `version` column will be used for a conflict-control solution later. `CHECK`, `DEFAULT` syntax, and constraint checking may need adjustments depending on the DBMS.

An application might structure the withdrawal flow as follows:

```text
SELECT balance FROM account WHERE id = ?
         |
         v
newBalance = balance - amount
         |
         v
UPDATE account SET balance = ? WHERE id = ?
```

The risk lies in the gap **between `SELECT` and `UPDATE`**: another transaction may update the same record. The copy of `balance` in Java memory is not automatically refreshed when data in the DB changes.

### Bug-Inducing Execution Schedule

Two JDBC connections, `A` and `B`, process the same account with an initial balance of 100,000:

| Step | Transaction A: withdraw 10,000 | Transaction B: withdraw 20,000 | Value in DB |
| --- | --- | --- | --- |
| 1 | `SELECT balance` → 100,000 | | 100,000 |
| 2 | | `SELECT balance` → 100,000 | 100,000 |
| 3 | Computes `100,000 - 10,000 = 90,000` | | 100,000 |
| 4 | | Computes `100,000 - 20,000 = 80,000` | 100,000 |
| 5 | `UPDATE ... SET balance = 90000`, commit | | 90,000 |
| 6 | | `UPDATE ... SET balance = 80000`, commit | **80,000** |

This is an **illustrative schedule where the DB/isolation allows transaction B to write the stale computed value**. On some databases or stronger isolation levels, step 6 may block, fail due to a conflict, or force a transaction retry. **You cannot assert that this schedule will succeed identically on every DB.**

What matters is that **both requests reported success, yet one withdrawal is no longer reflected in the final balance**. The correct amount after both withdrawals is 70,000.

## 2. Why Can an Individual Transaction Still Suffer Lost Updates?

A common misconception is that simply calling `setAutoCommit(false)` and `commit()` makes read–modify–write operations safe. A transaction guarantees commit/rollback boundaries, but **the isolation level and concurrent write coordination strategy** determine whether stale-read/overwrite conflicts happen.

```java
connection.setAutoCommit(false);
try {
    // SELECT balance ...
    // Compute newBalance in Java ...
    // UPDATE account SET balance = ? WHERE id = ? ...
    connection.commit();
} catch (SQLException failure) {
    connection.rollback();
    throw failure;
}
```

This snippet shows transaction boundaries; it **has no mechanism** to check whether the initially read value was modified by another transaction before `UPDATE`.

With `autoCommit=true`, each statement is committed independently; the gap between two statements is even less protected by a single transaction. Even so, **merely switching to `autoCommit=false` is not a complete fix**.

### Distinguishing Lost Updates from Other Isolation Phenomena

| Phenomenon | Identifying sign | How it differs from lost update |
| --- | --- | --- |
| **Lost update** | Two flows read stale data and then write new values; one update is overwritten | A committed change from one flow is absent from the final result |
| Dirty read | Reading uncommitted data from another transaction | The issue is reading unconfirmed data |
| Non-repeatable read | Reading the same row twice in one transaction yields two different results | Refers to a change on re-read; does not necessarily involve an overwrite |
| Phantom read | Same query condition yields a changing set of rows across reads | Affects the conditional row set, not just one stale value |
| Write skew | Two transactions read related facts and update **different rows**, violating a shared invariant | Does not necessarily overwrite the same row |

Lost updates are often detected through **final totals that do not match the sequence of succeeded operations**, or via logs showing multiple transactions reading the same version and then updating that row.

## 3. How Far Do JDBC Isolation Levels Help?

JDBC provides isolation level constants via `Connection.setTransactionIsolation(...)`:

| JDBC Isolation Level | Assessment regarding lost updates |
| --- | --- |
| `TRANSACTION_READ_UNCOMMITTED` | Cannot be relied on to prevent lost updates; support/interpretation also varies by DB |
| `TRANSACTION_READ_COMMITTED` | Can still experience stale-read overwrites when the app computes values itself; automatic write locks do not necessarily protect the prior `SELECT` |
| `TRANSACTION_REPEATABLE_READ` | May limit certain conflict patterns; some DBs block or error on writes based on an older snapshot, though behavior is inconsistent |
| `TRANSACTION_SERIALIZABLE` | Aims for results equivalent to a serial transaction order; the DB may block or abort a transaction and require retries |

Do not write rigid rules such as **"REPEATABLE_READ always prevents lost updates"** or **"SERIALIZABLE makes every query succeed on the first attempt"**. The driver, engine, MVCC/locking, SQL predicates, and conflict-detection mechanisms determine the actual outcome.

Checking the isolation level:

```java
int isolation = connection.getTransactionIsolation();
System.out.println("Isolation code: " + isolation);

DatabaseMetaData metadata = connection.getMetaData();
boolean supported = metadata.supportsTransactionIsolationLevel(
        Connection.TRANSACTION_SERIALIZABLE);
System.out.println("Serializable supported: " + supported);
```

`getTransactionIsolation()` reports the current configured level; `supportsTransactionIsolationLevel(...)` reports whether the driver advertises support for the queried level. **No generic metadata method proves that a specific read–modify–write sequence cannot lose updates.** You must test on the actual DB.

When changing the isolation level is necessary, configure it **before starting the transaction**, and restore it according to the `DataSource`/pool policy after the transaction ends. Do not arbitrarily change connection properties once inside a framework-managed transaction.

## 4. Approach 1 — Direct Relative Update in SQL

When business logic can be expressed in **a single SQL statement**, the simplest and often most effective approach is to let the DB compute from the current value:

```sql
-- Prone to lost updates when newBalance is computed from a prior SELECT:
UPDATE account SET balance = ? WHERE id = ?;

-- Safer way for crediting a balance:
UPDATE account SET balance = balance + ? WHERE id = ?;

-- Withdrawing and checking balance inside the UPDATE itself:
UPDATE account
SET balance = balance - ?
WHERE id = ? AND balance >= ?;
```

In the last statement, subtraction and the `balance >= ?` check are handled by the DB as a single conditional row update. Two concurrent requests do not send absolute values computed from the same stale read. The DB typically coordinates the row update and acquires a write lock or raises a conflict error per the isolation level.

### JDBC Example: Withdrawing Without Reading Then Writing Back

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class AtomicDebitRepository {
    private final DataSource dataSource;

    public AtomicDebitRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public boolean debit(long accountId, BigDecimal amount)
            throws SQLException {
        if (amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }
        BigDecimal checked = amount.setScale(
                2, RoundingMode.UNNECESSARY);

        String sql = """
                UPDATE account
                SET balance = balance - ?, version = version + 1
                WHERE id = ? AND balance >= ?
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setBigDecimal(1, checked);
            ps.setLong(2, accountId);
            ps.setBigDecimal(3, checked);

            int rows = ps.executeUpdate();
            if (rows == 1) {
                return true;
            }
            if (rows == 0) {
                // Account does not exist or balance is insufficient.
                return false;
            }
            throw new SQLException(
                    "Primary key id must limit UPDATE to at most one row");
        }
    }
}
```

The example assumes `DataSource` provides connections in `autoCommit=true` mode and the withdrawal consists of **a single `UPDATE`**. `balance` uses `DECIMAL(18,2)` and Java uses `BigDecimal` to avoid floating-point inaccuracies. Incrementing `version` simultaneously ensures that flows using optimistic locking later on detect the change.

If the operation also needs to write a ledger entry, transaction log, or modify multiple tables, **all write steps** must be placed in a single transaction; you cannot rely on an isolated `UPDATE` alone to guarantee atomicity of the entire business operation. When the DB reports deadlock or serialization errors, the application must handle them with an appropriate retry policy.

## 5. Approach 2 — Optimistic Locking with a Version Column

Read–modify–write may be necessary when business calculations are complex and must run in Java. In that case, **optimistic locking** detects whether the record changed since it was read using a `WHERE version = ?` condition.

Process:

1. `SELECT balance, version FROM account WHERE id = ?`.
2. Compute the new value from the `balance` read.
3. `UPDATE account SET balance = ?, version = version + 1 WHERE id = ? AND version = ?`.
4. If `executeUpdate()` returns **1**, the change was applied. If it returns **0**, the row was already updated or no longer exists: do not assume the old calculation is still valid.

For example, both A and B read `version=7`. A updates first and bumps to `version=8`. B's attempt with `WHERE version=7` no longer matches; the application can report a conflict and require restarting from fresh data.

### JDBC Example: Detecting Conflicts Before Overwriting

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ConcurrentModificationException;
import javax.sql.DataSource;

public final class VersionedAccountRepository {
    private final DataSource dataSource;

    public VersionedAccountRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public BigDecimal debit(long id, BigDecimal amount) throws SQLException {
        if (amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }
        BigDecimal checked =
                amount.setScale(2, RoundingMode.UNNECESSARY);

        try (Connection connection = dataSource.getConnection()) {
            // Example of a single-row read then update:
            // correctness relies on the version predicate in UPDATE.
            BigDecimal currentBalance;
            long currentVersion;

            String selectSql =
                    "SELECT balance, version FROM account WHERE id = ?";
            try (PreparedStatement ps =
                    connection.prepareStatement(selectSql)) {
                ps.setLong(1, id);
                try (ResultSet rs = ps.executeQuery()) {
                    if (!rs.next()) {
                        throw new SQLException("Account not found");
                    }
                    currentBalance = rs.getBigDecimal("balance");
                    currentVersion = rs.getLong("version");
                }
            }

            BigDecimal newBalance = currentBalance.subtract(checked);
            if (newBalance.signum() < 0) {
                throw new IllegalStateException("Insufficient balance");
            }

            String updateSql = """
                    UPDATE account
                    SET balance = ?, version = version + 1
                    WHERE id = ? AND version = ?
                    """;
            try (PreparedStatement ps =
                    connection.prepareStatement(updateSql)) {
                ps.setBigDecimal(1, newBalance);
                ps.setLong(2, id);
                ps.setLong(3, currentVersion);

                int rows = ps.executeUpdate();
                if (rows == 0) {
                    throw new ConcurrentModificationException(
                            "Account changed; reload and recompute");
                }
                if (rows != 1) {
                    throw new SQLException("UPDATE affected more than one row");
                }
                return newBalance;
            }
        }
    }
}
```

In this example, the connection must use `autoCommit=true` and there is only one update statement; **the `version` predicate in `UPDATE`** is the conflict-detection mechanism. If the system uses manual or framework transactions, let the transaction owner decide `commit`/`rollback`. If additional writes are needed, place them in the same transaction and check for conflicts **before committing**.

For optimistic locking to be effective, **every write path touching the same row** must follow the same convention of incrementing `version`, including manual SQL updates, batches, background jobs, or another persistence layer. If one write path modifies `balance` without incrementing `version`, a transaction reading the old version may fail to detect that change.

Returning `rows=0` does not by itself prove which condition failed: another transaction may have updated the row, or the row may have been deleted. After a conflict, retry only by **reading the fresh value/version and recomputing the entire business operation**, with a retry limit and clear conflict-handling policy. Do not re-run the same `UPDATE` with the old `newBalance`.

## 6. Approach 3 — Pessimistic Locking with Row Locks

When you need to ensure no other transaction modifies a row between **reading and modifying**, you can use a **pessimistic lock**. Many DBs support the `SELECT ... FOR UPDATE` syntax to lock selected rows until the transaction ends.

```sql
SELECT balance
FROM account
WHERE id = ?
FOR UPDATE;
```

Another transaction trying to update the same row typically waits or receives an error depending on locking and timeout policies. After the first transaction `commit`s or `rollback`s, the lock is released. The exact syntax and lock acquisition timing are **DBMS-dependent**: SQL Server typically uses different lock hints, and some engines/table types do not support the same semantics.

### Transaction Coordination Pattern

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public void debitWithLock(DataSource dataSource, long id, BigDecimal amount)
        throws SQLException {
    if (amount == null || amount.signum() <= 0) {
        throw new IllegalArgumentException("Amount must be positive");
    }
    BigDecimal checked = amount.setScale(2, RoundingMode.UNNECESSARY);

    try (Connection connection = dataSource.getConnection()) {
        if (!connection.getAutoCommit()) {
            throw new SQLException(
                    "Example expects a fresh connection with autoCommit=true");
        }
        connection.setAutoCommit(false);
        boolean transactionEnded = false;

        try {
            BigDecimal balance;
            try (PreparedStatement ps = connection.prepareStatement(
                    "SELECT balance FROM account WHERE id = ? FOR UPDATE")) {
                ps.setLong(1, id);
                try (ResultSet rs = ps.executeQuery()) {
                    if (!rs.next()) {
                        throw new SQLException("Account not found");
                    }
                    balance = rs.getBigDecimal(1);
                }
            }

            BigDecimal newBalance = balance.subtract(checked);
            if (newBalance.signum() < 0) {
                throw new IllegalStateException("Insufficient balance");
            }

            try (PreparedStatement ps = connection.prepareStatement(
                    """
                    UPDATE account
                    SET balance = ?, version = version + 1
                    WHERE id = ?
                    """)) {
                ps.setBigDecimal(1, newBalance);
                ps.setLong(2, id);
                if (ps.executeUpdate() != 1) {
                    throw new SQLException("Failed to update exactly one account");
                }
            }

            connection.commit();
            transactionEnded = true;
        } catch (SQLException | RuntimeException failure) {
            if (!transactionEnded) {
                try {
                    connection.rollback();
                    transactionEnded = true;
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
            }
            throw failure;
        } finally {
            if (transactionEnded) {
                connection.setAutoCommit(true);
            }
            // If rollback failed, connection state may be undetermined:
            // do not enable autoCommit because toggling the flag could commit inadvertently.
        }
    }
}
```

This is a **method pattern** placed inside a Java class. The example checks that `amount` is non-null, positive, and has exactly two decimal places before accessing the DB; a real application must choose business rounding rules and handle connection pool restoration errors. The pattern uses `try-with-resources` to close resources, `rollback()` on failure, and restores `autoCommit` only once the transaction has ended. If `commit()` fails due to connection loss, the commit outcome may be **undetermined**; do not automatically re-run business operations without duplicate-prevention mechanisms.

**Considerations:** holding row locks for a long time reduces throughput; two transactions locking multiple rows in opposite orders can deadlock; configure appropriate timeouts and always finish transactions early. Do not use `SELECT ... FOR UPDATE` with `autoCommit=true` if the goal is to hold the lock across a subsequent `UPDATE`, as the lock may be released immediately when the first statement finishes.

## 7. Which Solution Should You Choose?

| Need | Suitable approach | What to watch out for |
| --- | --- | --- |
| Adding/subtracting a value with a simple condition | `UPDATE col = col + ?` or `UPDATE ... WHERE ...` | The operation must execute atomically in the DB |
| Reading data then performing complex computation in Java | Optimistic locking with `version` | On conflict, recompute from fresh data |
| Keeping a record unchanged across multiple read/write steps | `SELECT ... FOR UPDATE` inside a transaction | Locking, waiting, timeouts, deadlocks, and DB syntax |
| Multiple conditions and invariants spanning multiple rows/tables | Transactions, appropriate locks, or stronger isolation | Verify serializability and retry policies |
| Frequent concurrent writes to the same row | Prefer atomic SQL or consider pessimistic locking | Optimistic locking may suffer high conflict rates |
| Rare writes, mostly reads | Optimistic locking can reduce lock hold times | Every write path must update version |

Approaches can be combined. For example, using both `UPDATE ... SET balance = balance - ? WHERE balance >= ?` and incrementing `version` protects the current operation while letting other flows detect stale reads. To enforce non-negative balances, add a DB constraint `CHECK(balance >= 0)` when fully supported by the DBMS.

## 8. Handling Conflicts, Deadlocks, and Retries

A transaction cannot prevent lost updates by **swallowing errors and reporting success**. When encountering the error types below, the application must decide explicitly whether to retry:

- **Optimistic conflict:** `UPDATE ... WHERE version = ?` returns 0 rows. Reload the fresh record, recompute business logic, and retry up to a limit or return a conflict to the caller.
- **Deadlock:** the DB aborts one transaction to break a lock cycle. Typically requires rolling back and re-running the **entire transaction** if business logic allows.
- **Serialization failure:** the transaction is aborted because the requested isolation level cannot be guaranteed. Typically retry the entire unit of work with fresh data.
- **Commit outcome unknown:** losing the connection during commit can leave the application unsure whether the transaction committed. Do not immediately re-run a transfer or order creation without an **idempotency key**, status lookup, or deduplication mechanism.

Do not assume every DB uses the same SQLState/vendor codes. JDBC provides `SQLException.getSQLState()`, `getErrorCode()`, and classes such as `SQLTransactionRollbackException`, but retry policies should be grounded in the documentation of the DB/driver in use.

If retries are applied, **cap the attempt count**, add appropriate delays under sustained contention, and ensure external side effects (sending emails, calling payment gateways) are not repeated. Related write steps must share a transaction; only `commit` when all steps are valid.

## 9. Practicing Lost Update Detection with Two JDBC Connections

To observe the bug in a controlled way, prepare the `account` table and a test record with `balance=100000.00`. Use **two independent connections** from `DataSource` to simulate two requests; do not share one `Connection` across two threads.

1. Pick a DB and log the driver and current isolation via `connection.getTransactionIsolation()`. Set `autoCommit=false` on both connections and configure isolation before opening transactions.
2. On connection A, `SELECT balance`; keep the read value in Java.
3. On connection B, `SELECT balance` for the same account; both connections may read `100000.00`.
4. On A, compute and `UPDATE ... SET balance = 90000.00`, then commit.
5. On B, use the **stale computed value** to `UPDATE ... SET balance = 80000.00`, then commit. Record whether the DB allows it, blocks, or reports a conflict error.
6. Read the final balance. If both operations were accepted and the result is `80000.00`, a lost update has been reproduced; the business-correct result should be `70000.00`.
7. Reset the data and repeat the test with `UPDATE balance = balance - ?`, then with `WHERE version = ?` or `SELECT ... FOR UPDATE`. Compare balances, update counts, and errors raised.

Never test data-loss update schedules on real accounts or production tables. To actively interleave execution in test code, use two threads with synchronization points such as `CountDownLatch` **after both `SELECT`s and before the `UPDATE`s**; always set timeouts to prevent infinite hangs. Do not use arbitrary sleep durations to "prove" a program has no race conditions.

### Self-Check Questions

- Why can two `SELECT`s both returning `100000.00` followed by two `UPDATE`s both succeeding still lead to incorrect data?
- When switching from `autoCommit=true` to `false`, which part of the read–modify–write flow remains unprotected?
- How does `UPDATE balance = balance - ?` differ from `UPDATE balance = ?` under two concurrent requests?
- Why is `executeUpdate()==0` in optimistic locking a conflict signal that must be handled rather than an ignorable error?
- If `SELECT ... FOR UPDATE` waits too long or deadlocks, how should the application handle the transaction?
- Why does a retry after a commit error require a duplicate-execution prevention mechanism?

**Key Takeaway:** Lost updates arise when a transaction's **read–compute–write** outcome is built on stale data and overwrites another transaction's update. In JDBC, prefer **atomic `UPDATE`s** when the calculation is simple; use a **`version` column** to detect conflicts when Java-side computation is needed; use **row locks inside a transaction** when changes between reading and writing must be blocked. Isolation levels influence concurrency behavior but do not replace proper SQL design and verification on the actual DB/driver.
