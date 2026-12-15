# SQLTransactionRollbackException and Transaction Failures in JDBC (Java 17+)

## 1. The Problem: A Failed Transaction Cannot Continue as If Nothing Happened

When an application executes multiple JDBC operations inside **the same transaction**, the database may have to abort or reject some operations to preserve correctness under concurrent transactions. Two important causes:

- **Deadlock:** two or more transactions hold locks that another transaction is waiting for, forming a dependency cycle. The database typically chooses one transaction as the **victim** and aborts it so the remaining transactions can proceed.
- **Serialization failure:** the database cannot guarantee that the outcome of concurrent transactions is equivalent to a valid serial execution order under the isolation policy. It may report an error and require one transaction to re-run from the beginning.

In JDBC, Java provides the subclass **`java.sql.SQLTransactionRollbackException`** to represent a group of transaction rollback errors. It is **a subclass of `SQLTransientException`**, which itself is a subclass of `SQLException`:

~~~text
java.lang.Exception
  └── java.sql.SQLException
        └── java.sql.SQLTransientException
              └── java.sql.SQLTransactionRollbackException
~~~

Java SE 25 Javadoc describes this class as used when **SQLState class is `40`** or under vendor-specified conditions; a common scenario is the database rolling back a statement due to deadlock/transaction serialization failure. **However**, the actual rollback scope (statement, entire transaction, aborted state) and whether the JDBC driver throws this exact subclass or another `SQLException` **depend on the driver and DBMS**. Do not assume “every `SQLTransactionRollbackException` rolls back only one statement” or “every deadlock uses that subclass”.

**Safe business rule:** When a serialization conflict/deadlock occurs that needs retrying, **end the failed transaction attempt**, roll back/clean up per driver contract, **open a new transaction**, and **re-run the entire unit of work** including read queries and calculating the values to write. Do not merely re-issue the last SQL statement on a connection in a failed transaction.

### Example: Two-Step Funds Transfer Must Be Atomic

~~~text
Transaction transferring 50 units from account A to B:
    BEGIN
      UPDATE accounts SET balance = balance - 50 WHERE id = A;
      UPDATE accounts SET balance = balance + 50 WHERE id = B;
    COMMIT

Suppose the transaction fails on the second UPDATE:
    Database: transaction rollback / serialization conflict
    App: must not consider the debit command successful
    Retry: start a NEW transaction, re-run BOTH debit AND credit
~~~

If only `UPDATE credit` is retried, the application can produce wrong results depending on how much the DBMS rolled back. For PostgreSQL `40001` and SQL Server/MySQL InnoDB deadlock rollbacks, the policy is to **retry the entire transaction**. For a lock wait timeout error, another database might roll back only the **statement** and keep the transaction active; handle according to **exact vendor semantics**, without lumping all lock errors into one strategy.

## 2. Reading `SQLTransactionRollbackException` Accurately

### API and Meaning

~~~java
public class SQLTransactionRollbackException extends SQLTransientException
~~~

This is a **signature description** of the class in `java.sql`, not a class you need to define yourself. Supported constructors allow supplying a message, `SQLState`, vendor error code, and cause, for example:

~~~java
SQLTransactionRollbackException example =
        new SQLTransactionRollbackException(
                "Simulated serialization conflict", "40001", 0);
~~~

This is an illustrative Java snippet inside a method importing `java.sql.SQLTransactionRollbackException`. In practice, the **JDBC driver** typically throws the exception when an SQL statement or commit fails; the application does not throw it to “ask the database to roll back”.

Information to inspect on an `SQLException`:

| Component | Method | Why It Matters |
| --- | --- | --- |
| Runtime class | `ex.getClass().getName()` or `instanceof` | May be `SQLTransactionRollbackException`, a generic `SQLException`, or a vendor-specific subclass |
| SQLState | `ex.getSQLState()` | Standard/common SQLSTATE code, e.g. `40001`, `40P01` |
| Vendor error code | `ex.getErrorCode()` | DBMS/driver-specific number, e.g. SQL Server `1205` |
| Message | `ex.getMessage()` | Diagnostic hint, **not** the sole source of error identification |
| Cause | `ex.getCause()` | Wrapped root error, may include network/I/O/driver details |
| Chained SQL exceptions | `ex.getNextException()` | A chain of JDBC errors from the driver; not synonymous with `getCause()` |
| Suppressed exceptions | `ex.getSuppressed()` | E.g. `rollback` or `close` errors occurring while handling the primary error |

`SQLTransactionRollbackException` is a subclass of **`SQLTransientException`**, implying the cause **may** be temporary and the operation **might** succeed if retried under suitable conditions. It **does not** mean Java or DriverManager retries automatically, nor does it prove retrying carries no business risk.

### Exception Type and SQLState Do Not Always Form a Perfect Pair

Some drivers use the specific JDBC subclass; some use a custom exception type or generic `SQLException` with the appropriate `SQLState`. If you catch only:

~~~java
catch (SQLTransactionRollbackException ex) {
    // ...
}
~~~

you **may miss** deadlock/serialization errors from a driver that does not use this subclass. Conversely, merely seeing `getSQLState().startsWith("40")` is not enough to decide to retry unconditionally in every case. SQLState class `40` has multiple states, among which `40003` is **statement_completion_unknown** on systems supporting it, which differs from a cleanly retryable case.

**Base retry classification on the chosen database**, using documented SQLStates/vendorCodes/cause chains rather than parsing message text that easily changes across versions and languages. Retest code paths with the **real driver version** because exception mappings can differ from expectations.

## 3. SQLState Class `40`, Error Codes, and Easily Confused Exceptions

**SQLState** is usually a five-character string. **The first two characters** indicate the class; class `40` relates to **transaction rollback**. Important codes:

| Code/Type | Common Meaning | Handling Approach |
| --- | --- | --- |
| `40001` | `serialization_failure` — serialization error, clearly documented by PostgreSQL; also seen in other drivers per vendor | Usually retry the **entire transaction** if safe |
| `40P01` | PostgreSQL `deadlock_detected` | May retry entire transaction; investigate lock ordering if recurring |
| `40000` | Transaction rollback, general condition | Read vendor docs; do not blind-retry automatically |
| `40002` | Transaction integrity constraint violation on supporting SQLState systems | Inspect cause/constraint; do not assume transient |
| `40003` | Statement completion unknown (where supported) | **Be cautious about outcome certainty**; do not unconditionally retry writes |
| SQL Server vendor code `1205` | Deadlock victim; SQL Server rolls back victim transaction | Retry entire transaction if idempotency/business contract allows |
| MySQL InnoDB vendor code `1213` | Deadlock detected; InnoDB rolls back entire transaction | Retry entire transaction |
| MySQL InnoDB `1205` | Lock wait timeout (by default rolls back only the statement) | Differs from deadlock; policy depends on server setting and app transaction |
| `23505` in PostgreSQL | Unique-violation, class `23` (integrity violation) | Usually **do not** retry; certain special concurrency cases require explicit policy |
| `08xxx` | Connection exception class in many drivers | Connection/commit may be in an unknown state; do not treat as a safe serialization error |
| `SQLTimeoutException` | Timeout at the JDBC layer | Does not mean the entire transaction rolled back; verify state and deadline |
| `SQLNonTransientException` | Error classified as non-transient | Usually requires fixing input/config, not infinite retries |

**Codes in this table are illustrative for the named SQLStates/DBMSs**, not a promise that every driver uses the same Java exception subclass or errorCode. For example, PostgreSQL pgJDBC may wrap errors in a vendor-specific `PSQLException` with `getSQLState()`; classify per driver API and docs rather than hard-casting `SQLTransactionRollbackException`.

### PostgreSQL: `40001` and `40P01`

PostgreSQL 18 documentation states:

- `40001` = `serialization_failure` at transaction isolation levels capable of detecting serialization anomalies, such as Repeatable Read and Serializable.
- `40P01` = `deadlock_detected`.
- When encountering `40001`, you must retry the **complete transaction**, including **all logic that selects SQL and computes parameters**. PostgreSQL does not auto-retry for the application because the DB cannot guarantee correctness of application logic.
- `40P01` can also be retried if appropriate; investigate the deadlock cause.
- There are special cases involving `23505` or exclusion constraint `23P01` due to key-selection contention, but that **does not** mean retrying every integrity violation is valid.

In PostgreSQL, after an error an explicit transaction is usually in an **aborted** state and subsequent statements may receive `25P02` (current transaction is aborted) until rolled back. `SAVEPOINT` has its own uses, but **does not** turn a serialization failure into a confirmed successful transaction. Retry a new attempt from the beginning when policy requires a full transaction.

### Microsoft SQL Server: Deadlock Victim `1205`

Microsoft SQL Server Deadlocks Guide describes the engine detecting a lock cycle, choosing a victim transaction, **rolling back that transaction**, and reporting error `1205`. Retrying the entire transaction with a small delay is an approach applications can use. A key way to prevent deadlocks: access tables/rows in the **same order** across different business flows.

**Do not** rely solely on `ex instanceof SQLTransactionRollbackException` when code must work with Microsoft JDBC Driver: read the actual vendor code/SQLState returned by the driver and test it. Driver docs also mention connection- or statement-level retry features in some versions; those features **do not equate to re-executing every statement and business decision of a multi-statement transaction**.

### MySQL InnoDB: Deadlock Differs from Lock-Wait Timeout

MySQL 8.4 manual distinguishes:

- **Deadlock:** InnoDB rolls back the victim's **entire transaction**; prepare to retry the transaction.
- **Lock wait timeout:** by default InnoDB rolls back only the **current statement**, not the entire transaction. If the server enables `innodb_rollback_on_timeout`, the entire transaction may roll back. Know your system configuration and transaction state.
- In both cases, bound retries, shorten transaction length, and pay attention to lock order. Do not infer from the word `timeout` in an error message that the entire transaction rolled back.

**Conclusion:** retry semantics combine **JDBC exception + SQLState + vendor code + transaction boundary + DBMS semantics**, not a single `startsWith("40")` applied across all databases.

## 4. How Do Deadlock, Serialization Failure, and Lock Timeout Differ?

### Deadlock

A simple sequence:

~~~text
Transaction T1: UPDATE accounts WHERE id = 1  -> holds lock A
Transaction T2: UPDATE accounts WHERE id = 2  -> holds lock B
T1: UPDATE accounts WHERE id = 2              -> waits for lock B
T2: UPDATE accounts WHERE id = 1              -> waits for lock A

T1 <---wait---> T2  (cycle)

Database detects deadlock, chooses a victim,
rolls back victim per DBMS, and reports error to application.
~~~

Deadlocks can happen **even when isolation is not SERIALIZABLE**, because write locks can still contend. Changing the isolation level may alter workload behavior, but does not remove the need to handle concurrent updates.

**Prevention:** consistent lock ordering; short transactions; proper indexes for UPDATE/SELECT FOR UPDATE; avoid holding transactions across network/HTTP calls; limit locked row counts. Under high contention, reduce transaction scope or design per-key queuing when appropriate.

### Serialization Conflict

At an isolation level enforcing serializability checks, two transactions may **not deadlock**, yet their read/write history cannot be validated as any serial order. The database rejects one transaction to preserve correctness.

Example:

~~~text
T1 reads existing bookings before deciding to create a booking.
T2 concurrently reads the same condition and decides to create another booking.
Both write based on the old snapshot result.

Database inspects concurrent history and may reject
one transaction with a serialization failure (e.g. PostgreSQL 40001).
~~~

This is a **conceptual model**, not a claim that every engine uses Serializable Snapshot Isolation or that every phantom/write skew case is detected in the same isolation mode. It depends on DBMS, isolation type, indexes, and transaction shape.

**Important:** on retry, the application must **re-read the bookings** and recompute decisions and parameters. Do not merely replay an INSERT calculated from the stale snapshot.

### Lock Wait Timeout

A transaction can wait for a lock too long **without a deadlock cycle**. The database/driver may report a timeout, and rollback scope depends on the DBMS. Retrying too quickly can add load and prolong contention. Distinguish **pool acquisition timeout**, **JDBC statement timeout**, **network/socket timeout**, and **DB lock timeout**; they do not necessarily belong to SQLState class `40`.

## 5. Correct Retry Boundary: The Entire Transaction, Not Just a Statement

A plain JDBC transaction structure:

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        debit(connection, fromAccount, amount);
        credit(connection, toAccount, amount);
        connection.commit();
    } catch (SQLException | RuntimeException failure) {
        try {
            connection.rollback();
        } catch (SQLException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
        throw failure;
    }
}
~~~

This is an **illustrative snippet inside a method**: `dataSource`, `debit`, `credit`, `fromAccount`, `toAccount`, and `amount` must be declared, with proper imports and SQLException handling. Only appropriate when this code **owns the transaction boundary**. In applications using a transaction manager/container, do not manually toggle autoCommit/commit/rollback on a framework-managed connection when the transaction manager is the owner.

Principles:

1. **One attempt = one independent transaction.** Borrow Connection, configure transaction, perform all reads/decisions/writes, commit or roll back.
2. **Exceptions can occur at any statement or `commit()`.** Wrap the entire attempt in try/catch, not only the final `executeUpdate()`.
3. **Best-effort rollback** in catch. If rollback also fails, keep the original exception and `addSuppressed` the rollback failure; do not swallow the original error.
4. **Close connection via try-with-resources**, even if rollback/commit fails. Close errors can also be suppressed automatically.
5. **Retry outside the transaction boundary**, after the old attempt ended and the old connection closed. Do not reuse an aborted connection.
6. **Bound retries** and use backoff/jitter/deadline; never create an infinite loop.
7. **Evaluate idempotency and side effects:** if the transaction makes HTTP calls, sends emails, or publishes events directly, re-running the whole method may execute side effects twice.
8. **Do not treat all transaction errors as retryable:** unique constraints, permission failures, syntax errors, and invalid parameters usually need fixing rather than waiting for retries.

**The JDBC contract does not guarantee `rollback()` succeeds on every broken connection.** Do not rely on `rollback` returning normally to assume the database did not commit if the connection dropped during commit. When commit outcome is unclear, handle via idempotency keys and checking business state/transaction ledger instead of blindly replaying write transactions.

## 6. Runnable Java 17+ Demo: Fail Once, Retry Entire Transaction

The following example uses **standard JDK** and simulates `DataSource`/`Connection`/`PreparedStatement` with **dynamic proxies**. It does not require PostgreSQL, SQL Server, or MySQL; opens no sockets; and **modifies no real database**. Its purpose is verifying in code:

- Transaction attempt 1 opens a connection, runs `UPDATE debit` successfully, then `UPDATE credit` throws `SQLTransactionRollbackException("...", "40001")`.
- The catch block **rolls back** attempt 1, then try-with-resources closes the connection.
- The retry controller catches specifically `SQLTransactionRollbackException` with **exact SQLState `40001`** and calls **`transferOnce` from the beginning**.
- Transaction attempt 2 opens a **new connection**, runs **both debit and credit** again, and commits exactly once.
- Counters observe that the entire transaction was replayed, not just the credit statement.

**Demo limitations:** the fake driver does not execute SQL, and does not test locking, isolation, race conditions, or database state. `getConnection` with username/password is also faked to return a connection regardless of credentials. Error `40001` is **intentionally generated** to test the retry flow; in production, the driver determines actual SQLState/class. The demo retries immediately for deterministic results; production must have **backoff with jitter and deadline**.

Create a single file **`TransactionRetryDemo.java`**:

~~~java
import java.io.PrintWriter;
import java.lang.reflect.Proxy;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;
import java.sql.SQLTransactionRollbackException;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.logging.Logger;
import javax.sql.DataSource;

public final class TransactionRetryDemo {
    static final class SimulatedDataSource implements DataSource {
        final AtomicInteger opened = new AtomicInteger();
        final AtomicInteger closed = new AtomicInteger();
        final AtomicInteger executions = new AtomicInteger();
        final AtomicInteger commits = new AtomicInteger();
        final AtomicInteger rollbacks = new AtomicInteger();

        @Override public Connection getConnection() {
            int attempt = opened.incrementAndGet();
            AtomicBoolean ended = new AtomicBoolean();
            return (Connection) Proxy.newProxyInstance(
                    getClass().getClassLoader(), new Class<?>[]{Connection.class},
                    (proxy, method, args) -> switch (method.getName()) {
                        case "setAutoCommit" -> null;
                        case "prepareStatement" -> {
                            if (ended.get()) throw new SQLException("Closed connection");
                            yield statement((String) args[0], attempt);
                        }
                        case "commit" -> {
                            if (ended.get()) throw new SQLException("Closed connection");
                            commits.incrementAndGet();
                            yield null;
                        }
                        case "rollback" -> {
                            rollbacks.incrementAndGet();
                            yield null;
                        }
                        case "close" -> {
                            if (ended.compareAndSet(false, true)) closed.incrementAndGet();
                            yield null;
                        }
                        case "isClosed" -> ended.get();
                        default -> throw new SQLFeatureNotSupportedException(method.getName());
                    });
        }

        private PreparedStatement statement(String sql, int attempt) {
            return (PreparedStatement) Proxy.newProxyInstance(
                    getClass().getClassLoader(), new Class<?>[]{PreparedStatement.class},
                    (proxy, method, args) -> switch (method.getName()) {
                        case "setInt", "setLong", "close" -> null;
                        case "executeUpdate" -> {
                            executions.incrementAndGet();
                            if (attempt == 1 && sql.contains("balance + ?")) {
                                throw new SQLTransactionRollbackException(
                                        "Simulated serialization conflict", "40001");
                            }
                            yield 1;
                        }
                        default -> throw new SQLFeatureNotSupportedException(method.getName());
                    });
        }

        @Override public Connection getConnection(String username, String password)
                throws SQLException { return getConnection(); }
        @Override public PrintWriter getLogWriter() { return null; }
        @Override public void setLogWriter(PrintWriter writer) { }
        @Override public void setLoginTimeout(int seconds) { }
        @Override public int getLoginTimeout() { return 0; }
        @Override public Logger getParentLogger() {
            return Logger.getLogger("demo.transactions");
        }
        @Override public <T> T unwrap(Class<T> type) throws SQLException {
            if (type.isInstance(this)) return type.cast(this);
            throw new SQLException("Unsupported wrapper");
        }
        @Override public boolean isWrapperFor(Class<?> type) { return type.isInstance(this); }
    }

    static void update(Connection connection, String sql, long account, int amount)
            throws SQLException {
        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setInt(1, amount);
            ps.setLong(2, account);
            int count = ps.executeUpdate();
            if (count != 1) throw new SQLException("Account not found");
        }
    }

    static void transferOnce(DataSource source) throws SQLException {
        try (Connection c = source.getConnection()) {
            c.setAutoCommit(false);
            try {
                update(c, "UPDATE accounts SET balance = balance - ? WHERE id = ?", 10L, 50);
                update(c, "UPDATE accounts SET balance = balance + ? WHERE id = ?", 20L, 50);
                c.commit();
            } catch (SQLException | RuntimeException ex) {
                try {
                    c.rollback();
                } catch (SQLException rollbackFailure) {
                    ex.addSuppressed(rollbackFailure);
                }
                throw ex;
            }
        }
    }

    static void transferWithRetry(DataSource source, int maxAttempts)
            throws SQLException {
        if (maxAttempts < 1) throw new IllegalArgumentException("maxAttempts");
        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            try {
                transferOnce(source);
                System.out.println("committed attempt: " + attempt);
                return;
            } catch (SQLTransactionRollbackException e) {
                if (!"40001".equals(e.getSQLState())) throw e;
                System.out.println("retryable SQLState: " + e.getSQLState());
                if (attempt == maxAttempts) throw e;
                // Simulated local driver: immediate retry is deterministic.
                // Production: bounded exponential backoff with jitter and deadline.
            }
        }
    }

    public static void main(String[] args) throws SQLException {
        SimulatedDataSource source = new SimulatedDataSource();
        transferWithRetry(source, 3);
        System.out.println("connections opened: " + source.opened.get());
        System.out.println("SQL statements executed: " + source.executions.get());
        System.out.println("commits: " + source.commits.get());
        System.out.println("rollbacks: " + source.rollbacks.get());
        System.out.println("connections closed: " + source.closed.get());
    }
}
~~~

Compile and run on JDK 17+ in the directory containing the source:

~~~bash
javac --release 17 TransactionRetryDemo.java
java TransactionRetryDemo
~~~

**Exact verified stdout** on **OpenJDK 24.0.2** with `javac --release 17`:

~~~text
retryable SQLState: 40001
committed attempt: 2
connections opened: 2
SQL statements executed: 4
commits: 1
rollbacks: 1
connections closed: 2
~~~

### Line-by-Line Explanation

- `retryable SQLState: 40001`: attempt 1 fails on `UPDATE credit`; the retry classifier in the demo accepts only **one exact code `40001`**, without retrying every `SQLException`.
- `committed attempt: 2`: attempt 2 completes and commits; attempt 1 has no commit.
- `connections opened: 2`: each attempt uses **a different Connection**, illustrating a clear lifetime.
- `SQL statements executed: 4`: attempt 1 runs debit/credit (credit throws) and attempt 2 **re-runs both debit/credit**. If only the second statement were retried, the counter would be 3.
- `commits: 1`, `rollbacks: 1`: distinguishes one rollback of the old attempt and one commit of the new attempt.
- `connections closed: 2`: try-with-resources closes the Connection in both attempts.
- `SQLFeatureNotSupportedException` in the fake covers unsimulated methods: **do not use this fake in production**.
- The UPDATE statements do not interact with a real `accounts` table. A real funds transfer also requires balance checks, negative-balance prevention, isolation, data constraints, idempotency, and a transaction manager; the demo focuses strictly on exception flow.

### Why Must the Fake Throw on the Second SQL Statement?

If the error occurred on the first statement, a retry of only the remaining part would fail to expose the bug. Placing the failure on the second statement creates a scenario where **an earlier statement already ran**; the demo shows that rolling back and replaying the entire transaction is a deliberate decision.

### Why Does the Retry Wrap Outside `transferOnce`?

`transferOnce` **owns the transaction**: opens the connection, `setAutoCommit(false)`, two statements, `commit`, `rollback`, and close. `transferWithRetry` does not hold onto the failed connection; it only evaluates retry condition, attempt budget, and invokes the whole function again.

**Do not catch `SQLTransactionRollbackException` and then call `c.commit()` as if the transaction were still usable.** Many databases have already rolled back or put the connection's transaction into an aborted state. Exit the old attempt, clean up, and start a fresh attempt.

## 7. Production Retry Policy: Classifier, Attempt Budget, Backoff, and Deadline

### Retry Only Errors Proven Retryable

A PostgreSQL application may catch generic `SQLException` and classify SQLState, because some drivers do not necessarily use the `SQLTransactionRollbackException` subclass:

~~~java
static boolean retryablePostgresTransactionFailure(SQLException ex) {
    for (SQLException current = ex;
         current != null;
         current = current.getNextException()) {
        String sqlState = current.getSQLState();
        if ("40001".equals(sqlState) || "40P01".equals(sqlState)) {
            return true;
        }
    }
    return false;
}
~~~

This is an **illustrative method**, requiring `import java.sql.SQLException`. It handles two codes that PostgreSQL documentation recommends considering for retry, even if the JDBC driver does not throw a specialized subclass. **Do not copy this method as-is as a universal classifier for Oracle, SQL Server, or MySQL**. If a vendor only documents errorCode and the driver does not populate an appropriate SQLState, a separate policy is required.

**Note:** `getNextException()` is a separate JDBC chain; errors may also be wrapped in `getCause()` by a framework (such as Spring's `DataAccessException`). When using a framework, check its unwrapping capabilities **per framework API**; checking root cause/SQLState may require walking the cause chain as well, without infinite loops or building retry policies from message text.

### Retries Must Limit Attempt Count and Time

Recommended model:

~~~text
for attempt = 1 .. MAX_ATTEMPTS:
    if requestDeadlineExceeded: abort

    BEGIN new transaction
       re-read data
       recompute decisions / parameters
       run relevant SQL statements
       COMMIT
    if success: return

    if error:
       rollback/cleanup
       if error NOT in retry policy: throw
       if maxAttempts reached: throw
       if deadline expired: throw
       sleep with backoff + jitter (respecting interruption)
       retry from the beginning
~~~

**Exponential backoff with jitter** prevents workers failing simultaneously from immediately contending on the same locks, reducing the "thundering herd". For example, set a small base delay of 20–50 ms, cap suited to the service latency budget, and random jitter. There is no single set of numbers right for every workload; measure against the real DB under the request deadline.

Java 17+ snippet illustrating one bounded backoff:

~~~java
static void backoff(int attempt) throws SQLException {
    int exponent = Math.max(0, Math.min(attempt - 1, 5));
    long capMillis = Math.min(1000L, 25L * (1L << exponent));
    long sleepMillis = java.util.concurrent.ThreadLocalRandom.current()
            .nextLong(capMillis + 1);
    try {
        Thread.sleep(sleepMillis);
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        throw new SQLException("Retry interrupted", interrupted);
    }
}
~~~

This is an **illustrative method** for a retry controller when the error is allowlisted; do not insert it into the fake demo above if you want to keep deterministic stdout/execution. `Thread.sleep` is blocking: in event-loop/reactive apps, use the framework's **asynchronous scheduler** and pass the request deadline instead of blocking the event loop. Clamping `attempt` and capping prevents shift overflow; in production, combine both **overall deadline** and cancellation.

### Do Not Retry a Transaction with Side Effects Outside the DB

Dangerous example:

~~~text
BEGIN DB transaction
    UPDATE orders SET status = 'PAID' ...
    call external payment API      <-- side effect does not roll back with DB
    send confirmation email        <-- sent email is not undone by SQL ROLLBACK
    COMMIT (hits serialization conflict)
Retry whole method:
    payment is called again, email is sent again ...
~~~

**Prevention:** decouple non-DB effects and ensure **idempotency**:

- Use a **business operation ID/idempotency key** with a unique constraint and transactionally recorded state.
- Put messages into a **transactional outbox** in the same DB transaction; a separate publisher sends once commit succeeds, using deduplication/idempotent consumers.
- For payment APIs, pass a gateway-supported idempotency key, record request/result, and have a reconciliation process for undetermined outcomes.
- For emails/events, design **at-least-once delivery** and consumer deduplication; do not assume end-to-end exactly-once solely from a JDBC transaction.
- If a business step calls an external non-DB API inside a transaction, consider sagas/compensation instead of blindly retrying the whole thing.

### Idempotent SQL Does Not Equal Business Idempotency

`UPDATE accounts SET balance = balance - 50 WHERE id = 10` is **not idempotent** if executed twice and both commit. When the failed attempt definitely rolled back, re-executing the whole transaction can be safe; however, **when the commit outcome is unknown**, running twice can deduct money twice. The solution is an operation key/ledger with a unique constraint, checking committed operations and blocking duplicates.

`INSERT ... ON CONFLICT`, upserts, or unique keys can be good tools, but must be designed around **business identity**. Picking generated keys in a prior run and reusing them after a serialization failure may no longer be valid; PostgreSQL recommends retrying the logic that decides what data to write as well.

## 8. `commit()` Can Also Fail — Unknown Outcome Differs from Confirmed Rollback

A retry controller must not catch errors only at `PreparedStatement.executeUpdate()`. `Connection.commit()` can also throw `SQLException` because the database detects conflicts **at commit time** (e.g., constraint/serialization checks) or due to a network failure during commit.

Distinguish:

- **Transaction rollback confirmed by database:** `40001`/deadlock victim per DBMS → start a new transaction and retry if the business operation is safe.
- **`commit` was sent, connection broke before client received result:** **unknown** whether the database committed successfully. Simply opening a new connection and replaying write operations is **dangerous**.
- **Non-transient integrity/validation failure:** must change data; do not use retry/backoff to mask constraint violations.
- **Invalid connection:** recovering a connection/pool is a separate problem from retrying a business operation; avoid continuing a broken transaction.

An especially dangerous case is a payment request that wrote successfully to the DB while the client received a network error. If the app retries with a new payment ID without checking the ledger, it can double-record. You need **reconciliation/idempotency keys** to determine the outcome before deciding to re-execute.

**`SQLTransactionRollbackException` has no magic method to confirm business outcome.** `getSQLState` and `getErrorCode` help classify, while idempotency and consistency require business design and database constraints.

## 9. JDBC Transaction Isolation and Conditions Where Errors Occur

JDBC provides `Connection.setTransactionIsolation(int level)` with the constants:

| JDBC Isolation Constant | General Meaning |
| --- | --- |
| `Connection.TRANSACTION_READ_UNCOMMITTED` | May allow certain uncommitted reads; DBMS-dependent |
| `Connection.TRANSACTION_READ_COMMITTED` | Sees only committed data per engine rules |
| `Connection.TRANSACTION_REPEATABLE_READ` | Typically prevents non-repeatable reads; snapshot/locking semantics vary |
| `Connection.TRANSACTION_SERIALIZABLE` | Requires execution equivalent to a serial order per DBMS semantics |

**Do not assume every DBMS implements isolation levels using the same algorithm.** PostgreSQL and MySQL have different MVCC/locking behavior; SQL Server has additional snapshot-related options. A DBMS may map a requested isolation level to another, or not support it. Check `DatabaseMetaData.supportsTransactionIsolationLevel(...)`, `Connection.getTransactionIsolation()`, and driver documentation.

- Deadlocks can happen at multiple isolation levels when write locks/row locks contend.
- PostgreSQL Repeatable Read and Serializable can produce `40001`; retry policy must be ready if workloads use these levels.
- Switching straight from `SERIALIZABLE` to `READ_COMMITTED` is **not** a safe fix for `40001` if the business logic requires preventing write skew/serialization anomalies.
- Lower isolation levels may reduce some conflicts while introducing business anomalies; some constraints/atomic updates still need dedicated design.
- With pools, configure isolation at an explicit **transaction manager/connection scope** and ensure connection state is reset before the pool reuses it.

### Deadlock Prevention Does Not Replace Retries

Even when always locking in the same order, interactions still happen through foreign keys, secondary indexes, triggers, or jobs you do not fully control. You need both deadlock-resistant design **and** a retry policy for defined errors. If deadlocks spike, do not merely raise maxAttempts: investigate query plans, indexes, transaction ordering, lock durations, and contention hotspots.

## 10. Integrating with Spring/Jakarta Transaction Managers

In Java server applications, many projects use Spring `@Transactional` or Jakarta transactions instead of manually calling `setAutoCommit(false)`/`commit()`. There, **the framework manages the transaction boundary**. Retries must live **outside the boundary** so each attempt genuinely gets a new transaction.

Conceptual model:

~~~text
RetryingApplicationService  (outer retry)
   ├─ attempt 1 -> calls TransactionalBusinessService via proxy
   │                   @Transactional -> begin / rollback
   ├─ backoff
   └─ attempt 2 -> calls TransactionalBusinessService via proxy
                       @Transactional -> begin / commit
~~~

**Important Warnings:**

- Placing a retry loop **inside the same `@Transactional` method** can cause multiple attempts to run inside **one transaction already marked rollback-only/aborted**, accomplishing nothing.
- Spring proxy-based AOP has a **self-invocation** limitation: calling an `@Transactional` method on the same instance from another method in that instance may bypass the proxy, so the desired transaction boundary is not created. Use separate bean/service boundaries or programmatic `TransactionTemplate` when appropriate.
- `@Retryable` from Spring Retry is **framework-specific**, not part of JDK/JDBC. Interceptor/advice ordering, exception translation, and transaction manager configuration determine whether each retry gets a new transaction.
- PostgreSQL 40001 may be translated by the framework into a subclass of `DataAccessException` rather than left as a bare `SQLException`. Classify by **root cause/SQLState/cause chain** or documented framework policy.
- If a method is marked `REQUIRES_NEW`, the new transaction may use an extra pool connection; concurrent retries must be bounded alongside pool capacity.
- Do not call `connection.rollback()` manually on a container-managed connection when the transaction manager already owns the rollback boundary.

In Jakarta EE, transactions may be managed by `UserTransaction`/CDI/JTA depending on the environment; the logic is the same: **retry outside the transaction owner**, do not inject `rollback/commit` when the container coordinates it.

## 11. Logging, Metrics, and Incident Triage

Each transaction error should record metadata for investigation without exposing SQL parameters/secrets:

| Recorded Field | Useful Value |
| --- | --- |
| Logical operation | E.g., `transferFunds`, `submitOrder`, `allocateInventory` |
| Attempt count | Current attempt / max attempts |
| SQLState | `40001`, `40P01`, or actual code |
| Vendor errorCode | E.g., SQL Server `1205`, if provided by driver |
| Exception class | Java exception/runtime class |
| Correlation ID | A **non-sensitive** request/business operation ID |
| Transaction scope | Transaction/unit-of-work name and duration |
| Database/driver info | Vendor/version for the deployment environment |
| Retry decision | Retry/exhausted/non-retryable/unknown-outcome |
| Backoff delay | Helps diagnose thundering herd |
| Pool metrics | Active/idle/waiting connections, acquisition timeouts |
| DB metrics | Deadlocks/serialization failures, lock wait time, long transactions |

**Do not log** passwords, JDBC URLs with secrets, PII inside SQL bind parameters, full exception messages containing sensitive query content, or unnecessary business payloads. Keeping SQLState/errorCode and sanitized operation identity suffices for basic categorization.

### `SQLException` Can Carry Multiple Diagnostics

Some drivers chain additional exceptions via `getNextException`, or wrap multiple causes. In controlled logs, you can traverse:

~~~java
static void inspectSqlExceptions(SQLException first) {
    for (SQLException current = first;
         current != null;
         current = current.getNextException()) {
        System.out.printf("SQLState=%s vendorCode=%d type=%s%n",
                current.getSQLState(),
                current.getErrorCode(),
                current.getClass().getSimpleName());
    }
}
~~~

This is a valid Java 17+ method if `java.sql.SQLException` is imported, though calling it in a real system requires sanitized logging and policy-bounded entry counts. **Do not** use `getMessage()` as the sole classifier, because messages can change with localization, driver updates, or parameter values.

If `rollback()` throws another error, `addSuppressed(rollbackFailure)` preserves both: the exception that failed the transaction and the exception raised during cleanup. If a framework already handles rollback, let the framework retain the diagnostic chain and do not call rollback again.

### Metrics to Track by Outcome

Count **transaction attempts**, **successful commits**, **confirmed rollbacks**, **retry exhausted**, **non-retryable failures**, **unknown commit outcomes**, and **request latency percentiles** separately. Do not treat `retryCount` as a success metric. A system where 95% of requests must retry 3 times suffers heavy contention despite a high eventual success rate.

## 12. Common Anti-Patterns

| Wrong Practice | Why Dangerous | Right Practice |
| --- | --- | --- |
| `catch(SQLException) { retry(); }` for all errors | Retries syntax/auth/constraint/permanent failures | Classify by SQLState/vendor docs + business semantics |
| `getMessage().contains("deadlock")` | Message changes by driver/language | Rely on SQLState/errorCode and exception class |
| Catching only `SQLTransactionRollbackException` assuming all drivers throw it | Vendor driver may use a custom `SQLException` | Check SQLState/driver mapping |
| `ex.getSQLState().startsWith("40")` without null check | Can NPE and mis-retry states | Null-check and allowlist supported codes |
| Retrying only the second **statement** after transaction rolled back | Earlier debit/read logic is not replayed | Retry the **entire transaction** on a new attempt |
| Retrying inside an `@Transactional` method | Reuses a rollback-only transaction | Place retry outside the transaction boundary |
| Retrying immediately, infinitely, across all threads | Creates retry storm and DB contention | Attempt budget + backoff/jitter/deadline |
| Treating SQLSTATE `40001` as success if retries run out | Hides real failure | When budget exhausted, propagate error with metadata |
| Ignoring SQLException on `commit()` | Risk of lost consistency or unknown outcome | Catch commit too; distinguish confirmed rollback vs uncertain |
| Retrying all network errors after commit | Can duplicate writes | Idempotency key, ledger/reconciliation |
| Sending email/payment on every attempt | Side effects do not roll back with DB | Outbox, idempotent external APIs, or saga |
| Ignoring rollback errors | Loses cleanup failure info | `addSuppressed`, propagate original error |
| Reusing old Connection after rollback/abort | Transaction state may be invalid | Close/release, new attempt |
| Holding transaction open while waiting on external APIs | Increases lock duration, prone to deadlocks | Separate external calls from DB transactions |
| Raising `SERIALIZABLE` arbitrarily | Can increase conflict rate | Choose isolation by correctness, with retry policy |
| Lowering isolation just to stop `40001` | Can break business invariants | Analyze anomalies and choose with tests |
| Dropping constraints to avoid errors | Loses data consistency | Keep constraints, handle concurrency properly |
| Not distinguishing lock timeout and deadlock | Rollback scope differs across DBMSs | Clear vendor policy, test driver |
| Using fake test as proof real DB retries right | Fake lacks locking/wire/protocol | Integration test with exact DB version |
| Returning `null` for all SQLExceptions | Transaction failure turns into “no data” | Explicit error/result type |
| Logging full SQL/parameters to debug | Leaks secrets and sensitive data | SQLState/errorCode, sanitized metadata |

## 13. Designing Integration Tests for Serialization/Deadlock

### Testing Without a DB: Demo in Section 6

`TransactionRetryDemo` demonstrated:
- The controller catches the transaction rollback exception subclass;
- the failed transaction attempt is rolled back;
- the entire transaction re-runs, **not only the second statement**;
- connection and PreparedStatement are closed;
- the new attempt commits once;
- deterministic output/counters match.

However, it **does not** prove real queries have lock conflicts, server isolation behavior, network failures, or JDBC vendor subclass mappings. Therefore, integration tests are needed.

### Testing Against a Real Database

1. Use a **dedicated test database**, with the same JDBC driver and production isolation/DB version; never run deadlock stress tests on production.
2. Create records with clear identifying keys; reset data between tests.
3. Use **two separate connections** from DataSource/pool, `setAutoCommit(false)`, and the appropriate isolation level.
4. Coordinate concurrency with barriers/latches in the **test harness**, not relying on random timing or fixed `Thread.sleep` to induce lock conflicts.
5. Have two transactions access rows in opposite order to simulate deadlock where the DBMS supports it, or generate a controlled serialization conflict workload.
6. Record actual **exception class, SQLState, vendorCode, transaction state, and outcome**.
7. Confirm the victim transaction rolled back with no partial writes; confirm the winner committed accurately.
8. Run retries at the **outer transaction boundary**, verifying final transaction state and bounded attempt count.
9. Test `commit()` failures and broken connections; classify unknown outcomes without auto double-spending.
10. Test resilience when the pool is full, cancellation/deadlines, rollback failures, and suppressed `close()` errors.
11. Test non-duplication of side effects (outbox, payment idempotency, event deduplication).
12. Clean up connections, executor threads, and test records; do not let failed tests leak due to artificial deadlocks.

**Timing test warning:** Deadlock reproduction can depend on lock/index/engine implementation; design test coordination tools for your DBMS and set decisive timeouts. Some serialization anomaly tests only surface at specific isolation levels. Do not turn integration tests into flaky, hard-to-reproduce benchmarks.

### SQL Example for Lock Ordering

~~~sql
-- Two threads agree to lock IDs in ascending order.
-- Actual syntax and lock behavior depend on DBMS.
UPDATE accounts SET balance = balance - ? WHERE id = ?;
UPDATE accounts SET balance = balance + ? WHERE id = ?;
~~~

These are **illustrative SQL templates**. To prevent lock-order deadlocks on bidirectional transfers, the app can sort account IDs in a consistent order when acquiring locks while still applying debit/credit by source/destination roles and business invariants. Merely reordering two UPDATE statements while accidentally swapping debit/credit roles would make the transaction business-incorrect.

## 14. Production Deployment Checklist

1. **Identify DBMS and JDBC driver** in use, versions, and SQLState/errorCode mappings; do not assume the JDK maps every vendor deadlock to the right subclass.
2. **Define a clear unit of work/transaction:** reads and writes needing atomicity belong inside the same boundary.
3. **Preserve idempotency/consistency:** do not call external payment/email directly inside a retryable DB transaction; design outbox/ledger if needed.
4. **Classify errors by allowlist:** e.g., PostgreSQL `40001`/`40P01`; SQL Server `1205`, MySQL InnoDB `1213` per vendor docs; do not blindly retry all of class `40`.
5. **Retry full transaction:** recompute business decisions, open new connection/transaction, never reuse an aborted transaction.
6. **Bound retries:** maxAttempts, request deadline/cancellation, exponential backoff, and jitter.
7. **Rollback/cleanup:** preserve original exception, add suppressed rollback failure, close Connection under the right owner.
8. **Handle commit uncertainty:** if unsure whether commit occurred, reconcile by operation ID/idempotency key before replaying.
9. **Do not mix retry controller with framework transaction manager:** ensure each attempt genuinely gets a new transaction; check proxy/annotation ordering.
10. **Reduce contention:** consistent lock ordering, short transactions, proper indexes, no holding locks across network I/O.
11. **Observability:** SQLState/errorCode, attempt count, deadlock rate, latency, pool pressure, retry budget exhausted.
12. **Testing:** synthetic tests + concurrency integration tests on real DB/driver, commit failures, and side effects.
13. **Security:** do not log secrets/sensitive SQL parameters; avoid infinite retries causing a DB DoS.
14. **Driver/DB upgrades:** regression-test classification and rollback semantics, not merely compiling on a new JDK.

## 15. Self-Check Questions

1. **Which class does `SQLTransactionRollbackException` inherit from?** `SQLTransientException`, then `SQLException`.
2. **What group does SQLState class `40` represent?** Transaction rollback.
3. **What does `40001` typically denote?** Serialization failure, especially per PostgreSQL docs.
4. **What is `40P01` in PostgreSQL?** Deadlock detected.
5. **Can you assume PostgreSQL pgJDBC always throws `SQLTransactionRollbackException`?** No; check the actual exception/SQLState returned by the driver.
6. **Why can retrying only the last SQL statement be wrong?** The earlier transaction may have rolled back, requiring reads/writes/decisions to replay.
7. **Does retrying a serialization failure require re-reading data and recomputing parameters?** Yes, including the transaction's business decisions.
8. **Do deadlocks happen only in SERIALIZABLE?** No, write locks can deadlock at other levels too.
9. **Which code does SQL Server report for a deadlock victim?** Vendor error `1205`, per SQL Server docs.
10. **Do MySQL InnoDB deadlock and lock-wait timeout have the same default rollback scope?** No: deadlock rolls back the transaction; timeout rolls back only the statement by default.
11. **Does `SQLTransientException` mean retrying is always safe?** No; consider DBMS, SQLState, idempotency, and transaction boundary.
12. **Can `Connection.commit()` throw `SQLException`?** Yes; distinguish confirmed rollback from unknown commit outcome.
13. **If the network drops right after sending COMMIT, can you retry a debit command?** Not blindly; use operation ID and reconciliation/idempotency.
14. **What should you do if `rollback()` throws an error?** Keep the original error, `addSuppressed` the rollback failure, and release the connection.
15. **Is `getNextException()` the same as `getCause()`?** No; the SQL exception chain and Java cause chain are two distinct channels.
16. **Why not retry inside an active `@Transactional` method?** It may stay in the same aborted/rollback-only transaction; outer retry must create a new boundary.
17. **What problem occurs if retries happen too fast?** Retry storms, increased contention, and higher latency.
18. **What does backoff mean?** Pausing before retrying, usually exponential with jitter, bounded by a deadline.
19. **Should `40003` automatically retry every write?** No, because completion unknown requires outcome/idempotency analysis.
20. **Why doesn't the fake Java demo prove real DB deadlocks?** It intentionally constructs SQLExceptions without performing locks or SQL.
21. **Why is consistent lock ordering needed?** Reduces lock dependency cycles and deadlocks.
22. **If a retried transaction includes an external payment, what is needed?** Idempotency key/outbox/saga or design avoiding repeated side effects.
23. **If a column has a unique constraint and hits `23505`, should you always retry?** No; only specific concurrent business scenarios have grounds for it.
24. **What matters more than succeeding after many retries?** Correctness/idempotency, latency budget, DB load, and contention metrics.
25. **When SQLState is null, can you call `startsWith("40")`?** No; null-check and choose another classifier per driver.
26. **How many retry attempts are allowed?** A finite number suited to workload, deadline, and policy; there is no universal number for all applications.

## 16. Current and Official References

- [Java SE 25 — SQLTransactionRollbackException](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/SQLTransactionRollbackException.html): class hierarchy, SQLState class `40`, vendor-specified conditions, and constructors.
- [Java SE 25 — SQLTransientException](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/SQLTransientException.html): transient meaning and JDBC subclasses.
- [Java SE 25 — SQLException](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/SQLException.html): `getSQLState`, `getErrorCode`, `getNextException`, JDBC exception chain.
- [Java SE 25 — Connection](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/Connection.html): `setAutoCommit`, `commit`, `rollback`, transaction isolation, and `close`.
- [Java SE 25 — DataSource](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/javax/sql/DataSource.html): injected source of JDBC connections.
- [PostgreSQL 18 — Serialization Failure Handling](https://www.postgresql.org/docs/18/mvcc-serialization-failure-handling.html): `40001`/`40P01`, retrying the **entire transaction** including logic that decides SQL/values.
- [PostgreSQL 18 — Error Codes](https://www.postgresql.org/docs/18/errcodes-appendix.html): class 40, `40001`, `40P01`, `25P02`.
- [Microsoft SQL Server — Deadlocks Guide](https://learn.microsoft.com/en-us/sql/relational-databases/sql-server-deadlocks-guide): error `1205`, victim rollback, and retry/prevention.
- [MySQL 8.4 — InnoDB Error Handling](https://dev.mysql.com/doc/refman/8.4/en/innodb-error-handling.html): deadlock rolls back entire transaction, lock wait timeout defaults to statement-only.
- [MySQL 8.4 — How to Minimize and Handle Deadlocks](https://dev.mysql.com/doc/refman/8.4/en/innodb-deadlocks-handling.html): lock ordering, transaction duration, and retry.
- [Microsoft JDBC Driver for SQL Server](https://learn.microsoft.com/en-us/sql/connect/jdbc/microsoft-jdbc-driver-for-sql-server): driver/version-specific exception mapping and connection/retry capabilities.

**Remember:** `SQLTransactionRollbackException` is a JDBC signal for a group of transaction rollback errors, **not an unconditional license to retry**. To retry safely, you must know the **SQLState/vendor code and DBMS rollback scope**, **place retries outside the transaction boundary**, re-run **all reads/decisions/writes**, use bounds/backoff/deadlines, and separately handle **unknown commit outcomes** or non-DB side effects.
