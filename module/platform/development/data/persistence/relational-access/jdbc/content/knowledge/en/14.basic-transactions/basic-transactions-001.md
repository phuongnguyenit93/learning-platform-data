# Transaction Boundaries and the Role of the Same `Connection` in JDBC

## 1. Why understand transaction boundaries?

**JDBC (Java Database Connectivity)** is the API that enables Java applications to connect to and execute SQL on relational databases. When a business operation requires multiple SQL statements to either all succeed or all fail together, simply executing them sequentially is not enough: the application must define which **transaction** encompasses those statements.

For example, transferring 500,000 VND from account A to account B requires at least two operations:

1. Deduct 500,000 VND from account A.
2. Add 500,000 VND to account B.

If operation 1 is permanently saved but operation 2 fails, the total amount of money in the system becomes wrong. Transactions allow both changes to be executed as a single unit: **`commit()` when everything meets the requirements; `rollback()` if an error occurs**.

After this lesson, you will be able to identify where a JDBC transaction starts and ends, explain why DAOs must share the same `Connection`, and write code that handles success, failure, and resource cleanup properly.

## 2. Where does the transaction boundary lie?

For a **local JDBC transaction**, the transaction boundary is controlled on **a specific `java.sql.Connection` object**. SQL statements sent through a `Statement` or `PreparedStatement` created from that connection belong to the connection's current transaction, depending on its `autoCommit` state.

| JDBC operation | Meaning |
| --- | --- |
| `connection.getAutoCommit()` | Checks the current auto-commit mode. |
| `connection.setAutoCommit(false)` | Switches to manual transaction management; subsequent operations on the connection await `commit` or `rollback`. |
| `connection.commit()` | Confirms the changes in the current transaction on the connection. |
| `connection.rollback()` | Discards uncommitted changes in the current transaction on the connection. |
| `connection.setAutoCommit(true)` | Returns to auto-commit; **if a transaction is currently open, changing this mode commits that transaction**. |
| `connection.close()` | Closes or returns the connection to the pool; **do not use it as a substitute for an explicit commit/rollback decision**. |

According to JDBC, the default `autoCommit` of a new connection is usually `true`. When enabled, each SQL statement is automatically committed upon completion according to JDBC rules (for example, a `ResultSet` may need to be consumed/closed for the statement to be considered complete). Two `UPDATE` statements executed sequentially in this mode **do not automatically** form a shared transaction.

When `autoCommit` is disabled, a transaction begins when the connection executes its first statement; after each `commit()` or `rollback()`, the next statement on the same connection belongs to a new transaction. There is no need to issue a SQL `BEGIN TRANSACTION` statement when already using the JDBC API for manual transaction management.

~~~mermaid
flowchart TD
    A["Obtain a Connection"] --> B["setAutoCommit(false)"]
    B --> C["UPDATE account A"]
    C --> D["UPDATE account B"]
    D --> E{"All succeeded?"}
    E -->|Yes| F["commit()"]
    E -->|No| G["rollback()"]
    F --> H["Restore state and close/return Connection"]
    G --> H
~~~

**Key point:** calling `commit()` does not mean "commit every change in the application". It only affects **the current transaction bound to the connection on which it is called**.

## 3. Why must it be the same `Connection`?

Suppose two data access methods are written as follows:

~~~java
void truTien(long taiKhoanA, BigDecimal soTien) throws SQLException {
    try (Connection c1 = dataSource.getConnection()) {
        // Execute the debit UPDATE using c1.
    }
}

void congTien(long taiKhoanB, BigDecimal soTien) throws SQLException {
    try (Connection c2 = dataSource.getConnection()) {
        // Execute the credit UPDATE using c2.
    }
}
~~~

Even if `c1` and `c2` are obtained from the **same `DataSource`**, use the **same login credentials**, and operate on the **same database**, they are still two separate JDBC connections. Calling `c1.rollback()` cannot undo changes already committed via `c2` and vice versa. If `autoCommit=true`, each `UPDATE` may even be committed independently as soon as it completes.

| Organization pattern | Result |
| --- | --- |
| DAO A and DAO B receive the **same `Connection`**, `autoCommit=false` | Can participate together in a single local JDBC transaction; one `commit/rollback` decides both. |
| Each DAO calls `dataSource.getConnection()` on its own | Usually receives different connections; cannot be assumed to share a transaction. |
| Two `Statement`s created from the same `Connection` | They use the transaction state of the same connection. |
| Same `Connection` but calling `commit()` between two SQL statements | The first SQL statement ends the transaction; the second belongs to the next transaction. |
| Sharing one `Connection` across multiple concurrent threads | Easily mixes statements, `commit`, and `rollback`; access to a connection should be restricted to one thread/business flow at a time. |

Therefore, the **business orchestration layer** should obtain and manage a single `Connection`, then **pass that same connection** into every DAO method participating in the same transaction.

## 4. Complete example: safe money transfer in a single transaction

Suppose there is a relational table:

~~~sql
CREATE TABLE bank_account (
    id BIGINT PRIMARY KEY,
    balance DECIMAL(19, 2) NOT NULL
);
~~~

The Java example below uses `javax.sql.DataSource`, `java.sql.Connection`, `java.sql.PreparedStatement`, `java.sql.SQLException`, and `java.math.BigDecimal`. We assume `DataSource` provides an **idle connection with no ongoing transaction**, and the DB supports transactions for this table.

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class TransferService {
    private final DataSource dataSource;

    public TransferService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void transfer(long fromId, long toId, BigDecimal amount)
            throws SQLException {
        if (amount == null || amount.signum() <= 0 || fromId == toId) {
            throw new IllegalArgumentException("Invalid transfer details");
        }

        // Obtain Connection ONLY ONCE for the entire business operation.
        try (Connection connection = dataSource.getConnection()) {
            boolean originalAutoCommit = connection.getAutoCommit();
            connection.setAutoCommit(false);
            boolean transactionFinished = false;

            try {
                debit(connection, fromId, amount);
                credit(connection, toId, amount);

                connection.commit();
                transactionFinished = true;
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                    transactionFinished = true;
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            } finally {
                // Only restore autoCommit after commit/rollback has succeeded.
                if (transactionFinished) {
                    connection.setAutoCommit(originalAutoCommit);
                }
            }
        }
    }

    private static void debit(Connection connection, long accountId,
                              BigDecimal amount) throws SQLException {
        String sql = "UPDATE bank_account SET balance = balance - ? "
                   + "WHERE id = ? AND balance >= ?";
        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setBigDecimal(1, amount);
            ps.setLong(2, accountId);
            ps.setBigDecimal(3, amount);
            if (ps.executeUpdate() != 1) {
                throw new SQLException("Source account does not exist or has insufficient balance");
            }
        }
    }

    private static void credit(Connection connection, long accountId,
                               BigDecimal amount) throws SQLException {
        String sql = "UPDATE bank_account SET balance = balance + ? "
                   + "WHERE id = ?";
        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setBigDecimal(1, amount);
            ps.setLong(2, accountId);
            if (ps.executeUpdate() != 1) {
                throw new SQLException("Destination account does not exist");
            }
        }
    }
}
~~~

The example clearly shows **who owns the transaction**: `transfer()` decides `setAutoCommit(false)`, `commit()`, and `rollback()`; `debit()` and `credit()` only run SQL on the `Connection` they receive. The DAOs **do not** call `commit`, `rollback`, close the connection, or call `getConnection()` themselves.

`executeUpdate()` returns the number of affected rows. If debiting fails (e.g., insufficient balance) or the destination account is not found, the method throws `SQLException`; the `catch` branch rolls back both uncommitted changes. Having `balance >= ?` directly inside the `UPDATE` statement avoids the case where two threads both rely on the same stale balance check before deducting money.

The `try-with-resources` block ensures `PreparedStatement` and `Connection` are closed. For connections obtained from a pool, `close()` usually **returns the connection to the pool**, so the connection state must be restored after the transaction has ended. If `rollback()` fails, the transaction state may be indeterminate: the example intentionally **does not** re-enable `autoCommit` in that case, while preserving the rollback error in `suppressed exceptions` so the connection/pool layer can handle the broken connection. Real-world applications should configure the pool to detect, discard, or reset unsafe connections.

**Note:** `commit()` may throw an error when the outcome has become uncertain due to a lost connection, and the program should not automatically retry a transfer transaction without duplicate-execution prevention (such as an idempotency key). This example focuses on the transaction boundary on a single connection, not replacing an entire payment system design.

## 5. Distinguishing business transactions from JDBC transactions

An HTTP "place order" request might invoke steps such as: create order, deduct inventory, record payment, send email. A **local JDBC transaction** only manages SQL operations executed over the **same connection** and within the **same interval between `setAutoCommit(false)` and `commit/rollback`**.

You should not assume that actions outside the database (calling APIs, sending emails, writing files, publishing messages) are also undone by `connection.rollback()`. When multiple data sources or connections require distributed transactions, JTA/XA or a coordination pattern such as outbox/saga may be needed depending on system requirements. A standard JDBC `Connection` does not natively provide atomic commits across two independent databases.

In Spring, `@Transactional` can help the framework bind a connection to a transaction context and manage `commit/rollback`, **when** the transaction manager and data access layer are properly configured. A DAO that acquires a JDBC connection outside the transaction management context still risks escaping the intended transaction.

## 6. Common points of confusion

### 6.1. `autoCommit=false` does not mean all subsequent SQL belongs to one transaction forever

Each `commit()` or `rollback()` ends the current transaction. If you continue executing SQL while `autoCommit=false`, the connection starts a new transaction. Therefore:

~~~java
connection.setAutoCommit(false);
updateA(connection);
connection.commit(); // The first transaction ends.
updateB(connection);
connection.rollback(); // Only rolls back the second transaction.
~~~

You cannot use `rollback()` at the end to reverse `updateA()`, which has already been committed.

### 6.2. `rollback()` does not erase data committed by another connection

~~~java
Connection a = dataSource.getConnection();
Connection b = dataSource.getConnection();
// If b has committed changes, calling a.rollback() cannot undo those changes.
~~~

Two variables sharing the same JDBC URL, username/password, schema, or even obtained from the same pool do not guarantee a shared transaction.

### 6.3. Reading data in a transaction does not mean another connection sees it immediately

For example, connection A sets `autoCommit=false`, updates a balance, but has not committed yet. Connection B executes `SELECT`. The result B receives depends on the isolation level (`READ_COMMITTED`, `REPEATABLE_READ`, `SERIALIZABLE`, etc.), the DBMS, locking mechanisms, and the timing of the read. B may see the previously committed value or be blocked waiting on a lock; you should not assume B sees uncommitted changes.

Transactions provide **atomicity** within the scope described above; consistency under concurrent access from multiple connections also depends on **isolation**, data constraints, and how SQL is written. You can inspect/set `connection.getTransactionIsolation()` and `connection.setTransactionIsolation(...)`, but choosing an isolation level must fit the DBMS and business scenario.

### 6.4. A SQL error does not mean JDBC automatically rolls back the entire transaction

After a `SQLException`, do not assume all prior statements have been undone. The database may mark the transaction as aborted or only roll back the failing statement, depending on the DBMS and error type. Attempt to `rollback()`, preserve any rollback error if one occurs, and avoid reusing a connection whose state is indeterminate.

### 6.5. `close()` and DDL are not commit-control tools

Do not rely on closing a connection to automatically roll back: if closed while an open transaction remains, the outcome may depend on the driver/pool. In addition, some DBMSs perform an implicit commit for DDL statements such as `CREATE TABLE` or `ALTER TABLE`. When atomicity is required, verify the DDL/transaction rules of the DBMS you are using.

### 6.6. Savepoints still belong to the same connection's transaction

If you want to undo part of the work, you can use `Savepoint point = connection.setSavepoint()` followed by `connection.rollback(point)`. A savepoint does not create an independent transaction and cannot be transferred to another `Connection`. Savepoint support depends on the driver/DBMS; the final `commit()` still decides the remaining transaction as a whole.

## 7. Self-check with a small scenario

Suppose the table has A = 1,000,000 and B = 200,000. Try each of the following in order:

1. Using **one connection**, disable `autoCommit`, deduct 500,000 from A and add 500,000 to B, then `commit()`. After commit, A = 500,000 and B = 700,000.
2. Restore the initial data; using **one connection**, disable `autoCommit`, deduct from A and intentionally trigger an error before adding to B; call `rollback()`. After rollback, A = 1,000,000 and B = 200,000.
3. Restore the initial data; using **two connections** with `autoCommit` enabled: deduct from A via connection 1, then cause the credit to B via connection 2 to fail. You will observe that A has already decreased: a demonstration of why splitting the transaction boundary is wrong.

While the transaction is still open, you can try reading from a second connection to observe the DBMS's isolation rules. Do not generalize from a single observation to conclude that every database behaves identically.

## 8. Checklist when writing JDBC transactions

- Identify which SQL statements belong to **a single atomic business operation**, and assign ownership of the `commit/rollback` boundary to the orchestration layer.
- Acquire **one idle `Connection`** and pass it to every DAO in the business operation; disable `autoCommit` before executing the related SQL statements.
- Use `PreparedStatement`; verify affected row counts and business conditions before committing.
- Call `commit()` only after all mandatory steps succeed; on error, call `rollback()` and preserve the error details.
- Close `Statement`, `ResultSet`, and `Connection`, and restore the state of a connection whose transaction has finished if returning it to a pool.
- Consider locking, isolation, deadlocks, timeouts, safe retryability, and side effects outside the DB if the business operation has concurrent users.

**Remember:** a local JDBC transaction is defined by **the same `Connection` + the same time interval before `commit/rollback`**. Multiple SQL statements truly share a single success-or-failure outcome only when they reside within that same boundary.
