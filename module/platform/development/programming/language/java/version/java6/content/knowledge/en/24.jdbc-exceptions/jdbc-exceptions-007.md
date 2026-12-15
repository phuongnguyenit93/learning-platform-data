# Retry Classification by Error and Safe Repeatability of JDBC Transactions

## 1. The Crucial Question: Which SQLExceptions Can Be Retried?

When a JDBC operation fails, the knee-jerk reaction of "catch `SQLException` and immediately call it again" can cause the system to **write duplicate data, charge twice, send emails twice, create two orders, or amplify load during a database outage**. Conversely, certain concurrency errors such as serialization failures are **designed for the application to retry the entire transaction**.

To handle this properly, answer **three independent questions**:

1. **What category is the error?** SQLState, subclass of `SQLException`, database/driver error code, context, and cause.
2. **At which phase did the error occur?** Opening connection, executing SQL statements, ending the transaction with `COMMIT`, or cleanup.
3. **Is replaying safe?** Do we know for certain the old transaction rolled back? Are there side effects outside the DB? Are there idempotency keys/deduplication and a reconciliation mechanism when it is unclear whether commit succeeded?

A safe handling strategy must combine **classification + transaction phase + replay-safety**. No short SQLState list can solve all three on its own.

~~~text
SQLException
     |
     v
Read SQLState / subclass / vendor code
     |
     v
Determine phase: CONNECT / WORK / COMMIT
     |
     +--> Transaction definitely aborted (e.g. PostgreSQL 40001)?
     |        |
     |        v
     |   Rollback/start new transaction
     |   Re-run ALL decisions and SQL
     |   Only when side effects allow replay
     |
     +--> Connection error before starting transaction?
     |        |
     |        v
     |   May borrow new connection with retry budget
     |
     +--> Unclear whether COMMIT succeeded?
     |        |
     |        v
     |   DO NOT replay blindly
     |   Reconcile by business key/idempotency key
     |
     +--> Fixed constraint/syntax/permission?
              |
              v
           Fail fast, fix data or configuration
~~~

In this lesson, we use **Java 17+**, JDBC exceptions that remain current today, and PostgreSQL examples clearly distinguished from portable rules. A standalone Java SE program runs unit-style retry policy checks without a database; a real JDBC template compiles separately but can execute only when a driver and DB are present.

## 2. Understanding `SQLException` Before Classifying

`java.sql.SQLException` provides key fields and methods:

~~~java
String sqlState = error.getSQLState();
int vendorCode = error.getErrorCode();
String message = error.getMessage();
SQLException next = error.getNextException();
Throwable cause = error.getCause();
~~~

This is a **snippet** inside a scope with `SQLException error`, not a complete program.

| Component | Meaning | When Used |
| --- | --- | --- |
| `getSQLState()` | Standard or vendor-specific SQLState, **may be null** | Classify by error class / code |
| `getErrorCode()` | **Vendor-specific** numeric code, may be 0 | Consult DBMS/driver documentation |
| `getMessage()` | Diagnostic text, dependent on version and locale | Log with redaction; never use as retry condition |
| `getNextException()` | Chain of additional JDBC exceptions | Driver/batch errors, finding full cause |
| `getCause()` | Underlying Java cause | Network/driver diagnostics |
| `getSuppressed()` | Cleanup errors inside `try-with-resources` | Distinguish primary SQL error from close/rollback error |

**Do not classify using `message.contains("deadlock")` or driver-returned strings.** Error messages can change across driver versions, languages, or configurations. Prefer documented SQLState alongside vendor code, subclass, and phase.

### 2.1. SQLState Typically Has 5 Characters

Important SQLStates:

| SQLState / Class | Meaning | Suggested Action |
| --- | --- | --- |
| `40001` | Serialization failure (on PostgreSQL) | Retry **whole transaction** after ensuring transaction rolled back and side effects are safe |
| `40P01` | PostgreSQL deadlock detected | Usually retry whole transaction per policy and budget |
| Class `08` (e.g. `08006`) | Connection exception | Check phase, discard broken connection; at COMMIT may be **unknown outcome** |
| `23505` | PostgreSQL unique violation | By default **do not retry**; may need to reconcile idempotency key |
| `23P01` | PostgreSQL exclusion constraint violation | Default fail/evaluate; retry only in explicitly defined business scenarios |
| Class `42` (e.g. `42601`) | SQL syntax or schema/privilege-related in PostgreSQL | Fix code/schema/privileges; do not blind-retry |
| `57014` | PostgreSQL query canceled | Does not mean transaction had no side effects; evaluate context |
| Missing SQLState | Driver did not supply enough metadata | Use subclass/cause/vendor docs; conservative default |

JavaDoc for `SQLTransactionRollbackException` states the subclass is associated with SQLState class `40` **or vendor-defined conditions**. However, a driver may return a generic `SQLException` with `getSQLState()=="40001"` instead of the specific subclass. Conversely, do not treat every class `40` error across all DBMSs as identical to PostgreSQL.

### 2.2. Do Not Ignore the `getNextException` Chain

In JDBC batches or certain drivers, the root error may sit in `getNextException()`. An operation can produce multiple errors, so policy selection must **inspect all relevant errors** rather than taking only the first state and ignoring the rest.

~~~java
for (SQLException current = error;
     current != null;
     current = current.getNextException()) {
    System.out.println(current.getSQLState()
            + " / vendor=" + current.getErrorCode());
}
~~~

This is a diagnostic snippet. In production code, note that an exception chain can hold errors with different meanings; **do not see a 40001 later in the chain and ignore an ambiguous COMMIT or authentication error earlier in the chain**. Build a driver-appropriate classifier and test with exception fixtures.

## 3. JDBC Exception Hierarchy Still Applies

JDBC provides subclasses to distinguish recoverability:

| Class | JavaDoc Meaning | Right Interpretation |
| --- | --- | --- |
| `SQLTransientException` | A previously failed operation **might** succeed if retried without application-level intervention | Not sufficient to conclude replaying a **transaction** is safe |
| `SQLTransactionRollbackException` | Statement/transaction rolled back by DB due to deadlock or serialization failure | May retry **entire transaction**, with proper policy/side effects |
| `SQLTransientConnectionException` | Temporary connection error | Before any transaction, may retry connecting; at COMMIT, must reconcile |
| `SQLTimeoutException` | Query/login timeout | May have already taken effect on server; **no blind write retry** |
| `SQLNonTransientException` | Error not expected to clear automatically if retried immediately | Typically fail fast/fix root cause |
| `SQLIntegrityConstraintViolationException` | Constraint violated (SQLState class `23` or vendor) | Default fail, with narrow business exceptions |
| `SQLSyntaxErrorException` | Syntax/query/schema error (SQLState class `42` or vendor) | Default fail fast |
| `SQLNonTransientConnectionException` | Connection error not expected to resolve by retrying unchanged | Replace connection/diagnose; do not auto-replay transaction |
| `SQLRecoverableException` | May recover after application **closes connection and creates a new connection**, then retries entire transaction/branch | Connection recovery differs from knowing whether the previous transaction committed |

**Key takeaway:** `SQLTimeoutException` is a subclass of `SQLTransientException`, yet receiving a timeout response does not mean the server successfully cancelled the command. `SQLRecoverableException` describes how to recover resources, **not permission to automatically re-run every write operation**.

### 3.1. Subclass Does Not Prove Phase and Outcome

Consider the same `SQLTransientConnectionException("connection lost","08006")`:

- Occurs **when borrowing a connection**, before any SQL: connection opening may be retried.
- Occurs **mid-transaction**: connection may be broken; evaluate transaction and side effects; do not reuse the old connection.
- Occurs **waiting for COMMIT reply**: server may have committed, yet client missed acknowledgment; status is **unknown**. Re-running a money transfer is dangerous.

Therefore, the classifier needs **phase** alongside the exception.

## 4. Retry Classification for PostgreSQL Errors

Current PostgreSQL documentation dedicates a section to **Serialization Failure Handling**:

- SQLSTATE **`40001`** is `serialization_failure`. The application should retry the **complete transaction**, including steps that decide which SQL statements to run and what values to use. PostgreSQL provides no automatic replay on behalf of the application because it cannot guarantee business logic correctness.
- SQLSTATE **`40P01`** is `deadlock_detected`. Retrying may be appropriate after the transaction rolls back.
- SQLSTATE **`23505`** is `unique_violation` and **`23P01`** is `exclusion_violation`. Docs mention **certain specific cases** where they actually arise from concurrent contention and can be retried, but this is **not the default rule**: the error can be a persistent constraint violation.

| PostgreSQL Error | Lesson Default | Why |
| --- | --- | --- |
| `40001` | Bounded whole-transaction retry | Transaction failed serializable outcome; re-run under new snapshot |
| `40P01` | May retry whole transaction | Deadlock victim/rollback; wait with jitter to avoid repeat collision |
| `23505` | Do not auto-retry; check duplicate/idempotency | Duplicate key may be a real data error |
| `23P01` | Do not auto-retry; inspect constraint and cause | Exclusion constraint may reflect a real business conflict |
| `08006` at CONNECT | Borrow another connection with bounds | No SQL work issued yet |
| `08006` at COMMIT | **Reconcile first** | Unknown whether COMMIT completed |
| `42601` | Fail fast | Invalid SQL syntax will not heal via retry |

**Do not apply the PostgreSQL table verbatim to SQL Server, Oracle, or MySQL.** Each vendor has distinct codes, rollback policies, and retry semantics. For instance, SQL Server deadlocks have their own vendor error code; map according to driver documentation.

### 4.1. Why Retry the Entire Transaction?

Suppose a transaction:

~~~sql
BEGIN;
SELECT quantity FROM inventory WHERE sku = 'SKU-1';
UPDATE inventory SET quantity = quantity - 1 WHERE sku = 'SKU-1';
INSERT INTO reservation_audit (...);
COMMIT;
~~~

This is **conceptual SQL**, not a standalone portable script (audit/table columns are undefined). If a serialization failure occurs, **do not** re-run only the final `UPDATE`. Initial reads and every decision (stock sufficiency, price, locks, batch size) may have changed after another transaction committed.

**Retry the entire unit**: acquire a **new connection/transaction**, re-read data, recompute decisions, re-run all SQL, and commit. Avoid carrying over stale state from the prior attempt that causes the retry to decide based on an outdated snapshot.

### 4.2. Retrying a Transaction Does Not Mean Every SQL Statement Inside Must Be Idempotent

If PostgreSQL **definitely rolled back** an attempt that hit `40001`, an `UPDATE count=count+1` in that attempt **left no committed database effect**, so re-running the **entire transaction** can be DB-safe.

However, if code inside the transaction called a payment API, sent an email, published a message, or modified a file **outside the DB**, those side effects may have succeeded despite DB rollback. When retrying the transaction, those side effects will repeat.

Therefore, distinguish:

- **Database-only atomic transaction proven rolled back:** SQL inside can replay as a whole unit per policy; each SQL statement need not be individually idempotent.
- **External side effects inside the transaction callback:** do not auto-replay unless strong idempotency/deduplication and specific design exist.
- **COMMIT outcome unknown:** even database-only writes may have committed; never replay blindly.

This is the root distinction between **transaction replay safety** and **business request idempotency**.

## 5. Connection Loss at COMMIT: The Most Dangerous Scenario

Consider the timeline:

~~~text
JDBC Client                  Database
     |                          |
     +---- UPDATE ... --------->|
     |<---- success ------------+
     +---- COMMIT ------------->|
     |                          +--- may have written commit log
     X  network lost            |
     |                          |
     +--- SQLException 08006    |
     |
     v
 Unknown: did COMMIT succeed or not?
~~~

When receiving `SQLException` after `commit()`, **do not infer the transaction rolled back solely because the client received no response**. A network/timeout error during COMMIT can leave an **unknown outcome**. Calling `rollback()` on the same connection afterward also **cannot undo a transaction that already committed**.

If the request is “deduct 100k VND and create a payment”, unconditional retry can deduct twice.

### 5.1. What Does Reconcile Mean?

Reconciliation means verifying the outcome **using a stable business key** before deciding to re-execute. For example, a request has a `transfer_request_id` generated **once** by the client/backend and preserved across retries:

1. Query `payment_requests`/`transfers` by request ID on a new connection.
2. Inspect stored status and data, not merely a general account balance.
3. If the record shows the transaction completed with matching input, return the previous result.
4. If the record is pending/unknown, run a reconciliation flow against DB/payment provider.
5. Only if proven absent and permitted by business rules, initiate a new transaction **with the same idempotency key**.
6. Never generate a new request ID when a caller retries the same request.

**Do not** use a new transaction ID per attempt if the goal is preventing business duplicates. A logical business request must have a stable key.

### 5.2. Unique Keys Help Deduplicate, But Are Not the Entire Solution

A conceptual schema:

~~~sql
CREATE TABLE transfer_requests (
    request_id VARCHAR(80) PRIMARY KEY,
    source_account BIGINT NOT NULL,
    destination_account BIGINT NOT NULL,
    amount DECIMAL(18, 2) NOT NULL,
    status VARCHAR(24) NOT NULL
);
~~~

This is conceptual DDL; adapt for your DBMS. When recording a transaction, the idempotency row and database effects should share **the same transaction** if possible. A unique constraint on `request_id` stops two transactions from committing the same key, yet the application still needs to verify **input fingerprint**, status, and return the previous result; never treat every `23505` as success or retryable.

For payment providers or message brokers outside the DB transaction, you need **provider-side idempotency**, transactional outbox/inbox, or event ID deduplication. A database unique constraint does not undo an already completed HTTP call.

## 6. Retry Decisions Should Be Modeled Explicitly

Four decisions carry distinct meanings:

| Decision | Meaning | Example |
| --- | --- | --- |
| `RETRY_WHOLE_TRANSACTION` | Old transaction definitely aborted; open a new transaction and re-run the whole unit, if side effects allow | PostgreSQL `40001`/`40P01` |
| `RETRY_CONNECTION` | Retry **borrowing/opening a connection** before any SQL work | Transient connection error at ACQUIRE |
| `RECONCILE_FIRST` | Outcome unknown or connection broken; do not replay blindly | Timeout in WORK, lost COMMIT reply |
| `FAIL_FAST` | Retry not expected to fix the error | Syntax `42601`, constraint `23505` without special context |

A production retry engine should know the **phase**:

~~~text
ACQUIRE -> BEGIN -> WORK -> COMMIT -> SUCCESS
              |       |        |
              |       |        +--> SQLException:
              |       |             possible unknown outcome
              |       +--> SQLException:
              |             check rollback/side effects
              +--> SQLException:
                    no work started or BEGIN unclear
~~~

The `CLOSE/RETURN_TO_POOL` phase must also be tracked: **an error closing a connection after `commit()` returned successfully does not mean the transaction must be replayed**. Do not accidentally retry the whole request just because a resource-cleanup exception obscures a successful commit.

## 7. Retry Budget, Exponential Backoff, and Jitter

Even a legitimate `40001` must not retry infinitely. Concurrent contention can persist; many clients retrying immediately can worsen contention.

A retry policy should define:

- **`maxAttempts`**: e.g. 3 tries, **including the initial attempt**.
- **Overall deadline**: limit on total time the request may spend retrying; do not count attempts alone.
- **Backoff with jitter**: randomized delay within a bound to prevent synchronized retries across clients.
- **Per-query/login/network timeouts**: coordinated with request deadline and JDBC pool.
- **Cancellation**: when a thread is interrupted, preserve `Thread.currentThread().interrupt()` and stop; never swallow interruption.
- **Circuit breaker/bulkhead** at the service layer during broad DB outages; prevent all threads from saturating pool slots.
- **Metrics**: attempts, SQLState, phase, retry reason, terminal outcome, replays refused, latency.
- **Idempotency/reconciliation**: mandatory for requests that HTTP clients/jobs/queues may resend.

Example of a bounded delay algorithm:

~~~java
long capMs = Math.min(200L, 25L * attempt);
long jitterMs = ThreadLocalRandom.current().nextLong(capMs + 1);
Thread.sleep(jitterMs);
~~~

This is a Java snippet needing `import java.util.concurrent.ThreadLocalRandom` and `InterruptedException` handling; `attempt` is the current retry number, not a JVM-wide variable. This delay is kept simple for learning; production can use exponential backoff with jitter, max elapsed time, and a retry budget aligned with the service SLO.

**Do not sleep while holding a broken connection or transaction lock.** Exit/close the old attempt's connection first, then back off before borrowing a new connection.

## 8. Self-Running Java 17+ Example: SQLState + Phase + Transaction Replay Safety

### 8.1. Fidelity of the Example

`JdbcRetryDemo.java` uses:

- Real `SQLException` subclasses from Java SE.
- Simulated SQLStates `40001`, `40P01`, `23505`, `08006`, and `42601`.
- A **conservative classifier** returning four decisions.
- Dynamic proxy implementing `Connection` methods needed to observe `setAutoCommit(false)`, `rollback`, `commit`, and `close`.
- Two attempts: attempt 1 throws `SQLTransactionRollbackException("40001")`, attempt 2 succeeds.
- A test with `replaySafe=false` to refuse replay when a callback has unprotected external side effects.
- A test simulating connection failure during WORK and confirming no blind replay.

**This is an in-memory test double; it DOES NOT open a JDBC connection to a DB, does not issue SQL, and does not prove any database rolled back in reality.** Phases and SQLStates are test fixtures. The code teaches decision logic and lifecycle control on Java 17+.

### 8.2. Complete Source: `JdbcRetryDemo.java`

~~~java
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Proxy;
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.SQLRecoverableException;
import java.sql.SQLTimeoutException;
import java.sql.SQLTransactionRollbackException;
import java.sql.SQLTransientConnectionException;
import java.sql.SQLTransientException;
import java.util.ArrayList;
import java.util.List;

public final class JdbcRetryDemo {
    enum Phase { ACQUIRE, WORK, COMMIT }
    enum Decision {
        RETRY_WHOLE_TRANSACTION, RETRY_CONNECTION,
        RECONCILE_FIRST, FAIL_FAST
    }

    static Decision classify(SQLException error, Phase phase) {
        String state = error.getSQLState();
        boolean aborted = error instanceof SQLTransactionRollbackException
                || "40001".equals(state) || "40P01".equals(state);
        boolean connection = error instanceof SQLTransientConnectionException
                || error instanceof SQLRecoverableException
                || (state != null && state.startsWith("08"));
        boolean timeout = error instanceof SQLTimeoutException;
        if (phase == Phase.COMMIT && (connection || timeout)) {
            return Decision.RECONCILE_FIRST;
        }
        if (aborted) return Decision.RETRY_WHOLE_TRANSACTION;
        if (phase == Phase.ACQUIRE && connection) {
            return Decision.RETRY_CONNECTION;
        }
        if (connection || timeout) return Decision.RECONCILE_FIRST;
        return Decision.FAIL_FAST;
    }

    @FunctionalInterface
    interface ConnectionFactory {
        Connection open(int attempt) throws SQLException;
    }

    @FunctionalInterface
    interface TransactionWork {
        void run(Connection connection, int attempt) throws SQLException;
    }

    static void runTransaction(ConnectionFactory factory,
                               TransactionWork work,
                               int maxAttempts,
                               boolean replaySafe) throws SQLException {
        if (maxAttempts < 1) {
            throw new IllegalArgumentException("maxAttempts must be >= 1");
        }
        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            try (Connection c = factory.open(attempt)) {
                c.setAutoCommit(false);
                Phase phase = Phase.WORK;
                try {
                    work.run(c, attempt);
                    phase = Phase.COMMIT;
                    c.commit();
                    System.out.println("Attempt " + attempt + ": committed");
                    return;
                } catch (SQLException failure) {
                    try {
                        c.rollback();
                    } catch (SQLException rollbackError) {
                        failure.addSuppressed(rollbackError);
                    }
                    Decision decision = classify(failure, phase);
                    if (decision != Decision.RETRY_WHOLE_TRANSACTION
                            || !replaySafe || attempt == maxAttempts) {
                        throw failure;
                    }
                    System.out.println("Attempt " + attempt
                            + ": rolled back; retry whole transaction");
                }
            }
        }
    }

    static Connection fakeConnection(int attempt, List<String> events) {
        InvocationHandler handler = (proxy, method, args) -> {
            switch (method.getName()) {
                case "setAutoCommit" -> {
                    events.add("begin#" + attempt);
                    return null;
                }
                case "rollback" -> {
                    events.add("rollback#" + attempt);
                    return null;
                }
                case "commit" -> {
                    events.add("commit#" + attempt);
                    return null;
                }
                case "close" -> {
                    events.add("close#" + attempt);
                    return null;
                }
                default -> throw new java.sql.SQLFeatureNotSupportedException(
                        method.getName());
            }
        };
        return (Connection) Proxy.newProxyInstance(
                Connection.class.getClassLoader(),
                new Class<?>[] {Connection.class}, handler);
    }

    static void show(String label, SQLException e, Phase phase) {
        System.out.println(label + ": " + classify(e, phase));
    }

    public static void main(String[] args) throws SQLException {
        show("Serialization 40001",
                new SQLTransactionRollbackException("serialization", "40001"),
                Phase.WORK);
        show("Deadlock 40P01", new SQLException("deadlock", "40P01"),
                Phase.WORK);
        show("Unique 23505", new SQLException("unique", "23505"),
                Phase.WORK);
        show("Transient connect",
                new SQLTransientConnectionException("connect", "08006"),
                Phase.ACQUIRE);
        show("Timeout during work",
                new SQLTimeoutException("timed out"), Phase.WORK);
        show("Lost reply at COMMIT",
                new SQLTransientConnectionException("unknown commit", "08006"),
                Phase.COMMIT);
        show("Recoverable during work",
                new SQLRecoverableException("reopen", "08006"),
                Phase.WORK);
        show("Syntax 42601", new SQLException("syntax", "42601"),
                Phase.WORK);
        show("Generic transient",
                new SQLTransientException("unknown"), Phase.WORK);

        List<String> events = new ArrayList<>();
        runTransaction(
                attempt -> fakeConnection(attempt, events),
                (c, attempt) -> {
                    if (attempt == 1) {
                        throw new SQLTransactionRollbackException(
                                "synthetic conflict", "40001");
                    }
                },
                3,
                true);
        System.out.println("Connection lifecycle: "
                + String.join(", ", events));

        try {
            runTransaction(
                    attempt -> fakeConnection(attempt, new ArrayList<>()),
                    (c, attempt) -> {
                        throw new SQLTransactionRollbackException(
                                "synthetic conflict", "40001");
                    },
                    3, false);
            throw new AssertionError("Unsafe replay should be blocked");
        } catch (SQLTransactionRollbackException expected) {
            System.out.println("Unsafe replay: blocked");
        }

        try {
            runTransaction(
                    attempt -> fakeConnection(attempt, new ArrayList<>()),
                    (c, attempt) -> {
                        throw new SQLTransientConnectionException(
                                "simulated unknown outcome", "08006");
                    },
                    3, true);
            throw new AssertionError("Unknown outcome should be blocked");
        } catch (SQLTransientConnectionException expected) {
            System.out.println("Unknown outcome: reconcile, do not replay");
        }
        System.out.println("Test double only (no database): true");
    }
}
~~~

### 8.3. Compile/Run Commands and Exact Stdout

Save source with exact name `JdbcRetryDemo.java`. In the directory containing the file:

~~~sh
javac --release 17 JdbcRetryDemo.java
java JdbcRetryDemo
~~~

The program uses only Java SE, requiring no JDBC driver JAR or database. Compiled with `javac --release 17` and run on JDK 24, yielding **exact stdout**:

~~~text
Serialization 40001: RETRY_WHOLE_TRANSACTION
Deadlock 40P01: RETRY_WHOLE_TRANSACTION
Unique 23505: FAIL_FAST
Transient connect: RETRY_CONNECTION
Timeout during work: RECONCILE_FIRST
Lost reply at COMMIT: RECONCILE_FIRST
Recoverable during work: RECONCILE_FIRST
Syntax 42601: FAIL_FAST
Generic transient: FAIL_FAST
Attempt 1: rolled back; retry whole transaction
Attempt 2: committed
Connection lifecycle: begin#1, rollback#1, close#1, begin#2, commit#2, close#2
Unsafe replay: blocked
Unknown outcome: reconcile, do not replay
Test double only (no database): true
~~~

### 8.4. Explaining Key Points

- `40001` and `40P01` lead to `RETRY_WHOLE_TRANSACTION` because the policy models **PostgreSQL**. Drivers may use a subclass or generic `SQLException`, so the classifier checks both.
- `23505` and `42601` default to `FAIL_FAST`: unique violations/syntax errors usually do not vanish simply by calling again.
- `RETRY_CONNECTION` applies only to phase **ACQUIRE**, before work starts. The demo **only classifies** this group and does not build a connection-opening retry loop.
- `SQLTimeoutException` during WORK is classified as `RECONCILE_FIRST` because a transient subtype **does not prove the statement caused no side effects**.
- `SQLTransientConnectionException` at COMMIT is also classified as `RECONCILE_FIRST` because the client may not know the outcome.
- `SQLRecoverableException` suggests closing the old connection and creating a new one; it must not be automatically interpreted as replay-safe.
- `Connection lifecycle` shows the failed attempt calling rollback, closing the handle, and the successful attempt starting on a **new connection**.
- `replaySafe=false` is a **safety gate** for work with unprotected external side effects. This does not mean SQL `UPDATE`s inside a rolled-back transaction must always be statement-level idempotent.
- `runTransaction` is a simplified simulation: it **does not** implement acquisition retries, jitter, retry deadline, or handling connection-close failures after a successful commit. Those are production requirements covered in subsequent sections.
- `fakeConnection` connects to no server and executes no SQL statements. Output reflects only method call ordering in the test double.

### 8.5. Do Not Copy the Illustrative Classifier Into Production Without Adding Context

The classifier in the demo is intentionally conservative yet still lacks attributes needed in production: real driver SQLState/vendor maps, nested SQLExceptions, rollback outcomes, auto-commit mode, trace IDs, external side effects, operation type, cancellation, and budgets. An `SQLTransactionRollbackException` with null SQLState is still classified for retry by the demo; in real deployment, confirm vendor mappings and **transaction-aborted semantics**.

Specifically, the demo calls `c.rollback()` in catch and then decides retry based on error type, **without checking whether rollback succeeded**. The integration template in section 9 handles rollback failures more strictly. A network failure leaving rollback unconfirmed can create an unknown outcome requiring further evaluation.

## 9. Java 17+ Template with Real JDBC (PostgreSQL)

### 9.1. Why Must the Retry Loop Wrap the Entire Transaction?

This Java class with `runTransaction`:

- Opens a **new connection per attempt**.
- Sets `autoCommit=false` before work.
- Executes a callback containing all SQL read/write steps to replay.
- Commits on success and returns the result.
- If `SQLException` is PostgreSQL `40001` or `40P01`, attempts rollback and discards the old connection; retries only if rollback succeeded and budget remains.
- If rollback fails, another exception occurs, or attempts are exhausted: **does not retry**.
- Backs off with jitter after the old attempt's connection is closed.
- Preserves interrupted status if sleep is cancelled.

**Design limitation:** the callback must contain only **database-only work** or properly protected side effects; never place email/payment HTTP calls inside and blindly retry. The template **does not automatically retry errors at `DriverManager.getConnection`** and **does not retry COMMIT connection-loss/timeout errors**, because only the two PostgreSQL SQLStates known to abort the transaction are retried.

### 9.2. Complete Source: `JdbcRetryRealTemplate.java`

~~~java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.Properties;
import java.util.concurrent.ThreadLocalRandom;

public final class JdbcRetryRealTemplate {
    @FunctionalInterface
    interface ConnectionFactory {
        Connection open() throws SQLException;
    }

    @FunctionalInterface
    interface UnitOfWork {
        int execute(Connection connection) throws SQLException;
    }

    static boolean knownPostgresAbort(SQLException error) {
        String state = error.getSQLState();
        return "40001".equals(state) || "40P01".equals(state);
    }

    static int runTransaction(ConnectionFactory factory,
                              UnitOfWork work,
                              int maxAttempts) throws SQLException {
        if (maxAttempts < 1) {
            throw new IllegalArgumentException("maxAttempts must be >= 1");
        }
        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            boolean retry = false;
            try (Connection connection = factory.open()) {
                connection.setAutoCommit(false);
                try {
                    int result = work.execute(connection);
                    connection.commit();
                    return result;
                } catch (SQLException error) {
                    boolean rolledBack = true;
                    try {
                        connection.rollback();
                    } catch (SQLException rollbackError) {
                        rolledBack = false;
                        error.addSuppressed(rollbackError);
                    }

                    if (!rolledBack || !knownPostgresAbort(error)
                            || attempt == maxAttempts) {
                        throw error;
                    }
                    retry = true;
                }
            }
            if (retry) {
                long ceilingMs = Math.min(200L, 25L * attempt);
                long jitterMs =
                        ThreadLocalRandom.current().nextLong(ceilingMs + 1);
                try {
                    Thread.sleep(jitterMs);
                } catch (InterruptedException interruption) {
                    Thread.currentThread().interrupt();
                    throw new SQLException(
                            "Interrupted during transaction retry",
                            interruption);
                }
            }
        }
        throw new SQLException("Retry attempts exhausted");
    }

    public static void main(String[] args) throws SQLException {
        String url = System.getenv("JDBC_URL");
        if (url == null || url.isBlank()) {
            System.out.println(
                    "Set JDBC_URL and install a PostgreSQL JDBC driver.");
            return;
        }

        Properties properties = new Properties();
        String user = System.getenv("JDBC_USER");
        String password = System.getenv("JDBC_PASSWORD");
        if (user != null) properties.setProperty("user", user);
        if (password != null) properties.setProperty("password", password);

        int rows = runTransaction(
                () -> DriverManager.getConnection(url, properties),
                connection -> {
                    try (PreparedStatement statement =
                            connection.prepareStatement(
                                "UPDATE inventory SET quantity = quantity - 1 "
                                + "WHERE sku = ? AND quantity > 0")) {
                        statement.setString(1, "SKU-DEMO");
                        return statement.executeUpdate();
                    }
                },
                3);
        System.out.println("Updated rows: " + rows);
    }
}
~~~

### 9.3. Compile, Guard, and Run Against a Real DB

~~~sh
javac --release 17 JdbcRetryRealTemplate.java
java JdbcRetryRealTemplate
~~~

Compiled successfully on JDK 24. When `JDBC_URL` is not configured, exact stdout:

~~~text
Set JDBC_URL and install a PostgreSQL JDBC driver.
~~~

This is the **executed guard branch**; it makes no database changes. To run real operations, you need:

- A JDK 17+ compatible PostgreSQL JDBC driver JAR on the runtime classpath.
- A PostgreSQL database and `JDBC_URL`, `JDBC_USER`, `JDBC_PASSWORD` environment variables.
- An **`inventory(sku, quantity)`** table with appropriate test data; `UPDATE` is a **real data-mutating** operation, so run only in a test environment you are authorized to modify.
- Suitable transaction policy, isolation level, and pool; `40001` typically corresponds to PostgreSQL transaction isolation levels such as Repeatable Read/Serializable.
- No external HTTP side effects inside the callback.

Example PostgreSQL URL:

~~~text
jdbc:postgresql://localhost:5432/appdb
~~~

This is a **syntax example**, with no server guaranteed at that address.

Linux/macOS command with a real JAR:

~~~sh
java -cp ".:/path/to/postgresql.jar" JdbcRetryRealTemplate
~~~

On Windows, use classpath separator `;`:

~~~text
java -cp ".;C:\drivers\postgresql.jar" JdbcRetryRealTemplate
~~~

**No fixed stdout is guaranteed for the real-database branch**, because updated row counts, retries, and locks depend on DB state. This lesson tested compilation and the guard branch, and **did not run UPDATE against a real DB** (no driver/server/credentials provided). If the table does not exist or the driver is missing from the classpath, `SQLException` is an expected outcome.

### 9.4. Safety Limitations of the Real-JDBC Template

The template is a **controlled starting point**, not a complete production transaction library:

- It verifies the rollback operation returns normally before retrying PostgreSQL `40001/40P01`. If rollback fails, it stops.
- Even if rollback succeeds, **any error other than a known abort is refused retry**, including connection loss at COMMIT.
- A failure from `connection.close()` after commit **is not automatically retried**; callers must distinguish cleanup failures from transaction outcomes.
- The code inspects only the first SQLState and has no vendor-specific error chain classifier. Add one per driver.
- It has at most 3 attempts without an **overall request deadline** or metrics/logging; add these before production use.
- No idempotency key; if the same HTTP request is resent outside the retry loop (e.g., client timeout), the code can still UPDATE again. Separate business-level idempotency is needed.
- `DriverManager` suits illustration; server apps typically use a `DataSource`/pool and one connection per transaction attempt.
- Do not use on other DBMSs by copying `knownPostgresAbort`; create separate per-vendor policies.

## 10. Distinguishing Three Levels of Idempotency

### 10.1. Idempotent Operation

An operation is **idempotent** if executing it multiple times with the same input produces the same final business state.

Conditional example:

~~~sql
UPDATE orders SET status = 'CONFIRMED' WHERE id = ?;
~~~

Assuming no triggers/side effects and no other changing context, setting the same status repeatedly can be state-idempotent. However, if a trigger emits an event on every UPDATE or the system writes an audit row, the overall result may **not be idempotent**. Do not judge from SQL text alone.

The following statement is clearly **not idempotent** when committed repeatedly:

~~~sql
UPDATE inventory SET quantity = quantity - 1 WHERE sku = ?;
~~~

If run and committed twice for the same request, quantity decreases by two units.

### 10.2. Safe Transaction Replay

When a transaction is guaranteed to have rolled back due to serialization/deadlock, re-running the entire transaction may avoid duplicate **database commits** even when using `quantity=quantity-1` inside. But the condition is that there are no non-DB side effects that fail to roll back.

Before each retry, check:

- Was the old transaction aborted by the DB under known semantics?
- Was the connection properly disposed/rolled back?
- Were there any emails/payments/cache mutations or queue publishes from the old attempt?
- Is decision logic **recomputed** when opening the new transaction?
- Are max attempts, deadline, and jitter present?
- Is cancellation respected?

### 10.3. Business Request Idempotency

Even when the retry loop is correct, an HTTP client or message broker can send the **same request multiple times**, possibly to different instances. That is why a business idempotency key, such as `order_request_id`, must persist **across retries and transport-level retries**.

**A bounded retry loop alone cannot prevent duplicate requests.** A committed transaction may look failed to a client due to a lost response; the subsequent request needs a way to recognize the prior result.

## 11. Transactional Outbox When Non-DB Side Effects Exist

Example business flow creating an order and sending an email/queue message:

~~~text
BEGIN TRANSACTION
  INSERT order
  INSERT outbox_event (event_id, payload)
COMMIT
         |
         v
Outbox worker reads committed event
         |
         v
Publish message / send notification
         |
         v
Consumer deduplicates event_id
~~~

This is the **transactional outbox** design. The DB transaction writes the order and an outbox row together. When the DB reports a serialization failure, both the order and outbox row of that attempt roll back, so retrying the entire transaction never emits external events before commit.

The outbox publisher outside the transaction may emit duplicates on network errors; consumers must handle idempotency/deduplication by `event_id` or equivalent. Outbox does not automatically guarantee end-to-end exactly-once delivery across all systems.

**Never** call `sendEmail()` or a payment API directly between SQL statements inside a transaction callback and automatically retry `40001` without protection.

## 12. Other Errors That Must Not Be Retried Blindly

### 12.1. Unique Violation `23505`

Unique errors can occur when:

- A user enters an already existing username.
- The same idempotency key is resubmitted.
- Two concurrent transactions try to create a key chosen after reading prior state.

PostgreSQL docs note there are **some situations** where unique violations arising from concurrency contention can be retried, yet that requires **well-informed business logic**. By default, `23505` is not a general transient error. When using an idempotency key, instead of infinitely retrying inserts, **look up the existing request_id and compare payload/result**.

### 12.2. Syntax, Schema, Permissions

Syntax errors, missing tables, missing privileges, or incompatible data types do not go away on repeated retries. During an active deploy/schema migration, some errors might clear once administrative steps finish, yet the general policy should still fail/alert instead of saturating the database with retries.

### 12.3. Timeout

`SQLTimeoutException` can occur on query timeout or login timeout. On login before opening a connection or running SQL, you can retry **connection acquisition** with bounds. On writes/commits, timeouts can leave an **unknown outcome**.

Do not write a rule like:

~~~java
if (e instanceof SQLTransientException) {
    return retryWholeTransaction();
}
~~~

This is an **anti-pattern**: `SQLTimeoutException` and `SQLTransientConnectionException` are also transient subclasses. The exception type indicates only potential transience, **not a certificate that replaying the transaction is safe**.

### 12.4. `SQLRecoverableException`

`SQLRecoverableException` JavaDoc requires recovery at minimum by **closing the current connection and acquiring a new connection** before retrying the transaction/branch. That differs from a promise that **the previous transaction definitely did not commit**. If the failure occurred near COMMIT or involves unclear side effects, reconcile; never reuse a `Connection` deemed unrecoverable by the driver.

### 12.5. Connection Pool and Stale Connections

A modern pool typically uses `Connection.isValid(timeout)` to check connections before lending/reusing when needed. However, a connection can drop after the check; applications must still handle `SQLException` at SQL operations.

If an error occurs while borrowing a connection before any SQL work, acquisition can be retried with backoff/deadline. Never share the same `Connection` across multiple transaction attempts; broken pooled connections must be returned/discarded per pool policy.

## 13. Transaction Lifecycle and Edge Cases Requiring Caution

### 13.1. Clear Rollback Moments

For a PostgreSQL serialization failure, the DB transaction aborts per explicit contract. This is a scenario where whole-transaction retry is viable. Even then, call rollback/close appropriately to leave the JDBC connection clean before returning it to the pool; never reuse a connection stuck in an aborted transaction.

### 13.2. When Rollback Also Fails

Suppose `work.execute` throws `SQLException`, and `connection.rollback` throws another `SQLException`:

~~~java
try {
    connection.rollback();
} catch (SQLException rollbackFailure) {
    originalFailure.addSuppressed(rollbackFailure);
    // Do not assume rollback was confirmed.
}
~~~

This is a snippet. Rollback failing to return normally leaves transaction outcome/connection health unknown; do not rely on a stale `retryable=true` flag to auto-replay. Discard the broken connection and apply recovery per DB semantics.

### 13.3. Connection Close Error After Commit

`try-with-resources` closes the connection upon leaving scope. If `commit()` returned successfully and then `close()` fails, **do not re-run the entire transaction**. Commit success and cleanup failure are two separate events. When a caller receives an exception without knowing the phase, telemetry/response logic is needed to prevent replaying an already succeeded request.

### 13.4. Auto-Commit Mode

When using a `Connection` with `autoCommit=true`, each statement may commit upon completion per the JDBC contract. You cannot wrap multiple statements in a retry loop and still call it "retry whole transaction".

For a unit needing atomicity, set `connection.setAutoCommit(false)`, execute the entire unit, `commit/rollback`, then close/return the connection. In a connection pool, a framework transaction manager may already control auto-commit and boundaries; do not manage them manually alongside `@Transactional` when the framework is the owner.

### 13.5. Nested Retries from Frameworks

A framework or driver may have its own retry/failover semantics. If repository, service layer, HTTP client, and message consumer each independently retry 3 times, total attempts can multiply enormously. Designate **one layer owning transaction retries**, cap the total budget, and enforce idempotency at business boundaries.

## 14. Observability: Knowing Whether Retries Actually Help

A useful diagnostic event can record:

~~~text
operation_name
request_id_hash / idempotency_key_hash
phase = ACQUIRE | WORK | COMMIT | CLEANUP
sql_state (nullable)
vendor_error_code
jdbc_exception_class
decision = RETRY_WHOLE_TRANSACTION | RETRY_CONNECTION | RECONCILE_FIRST | FAIL_FAST
attempt_number / max_attempts
rollback_confirmed
elapsed_ms / remaining_deadline_ms
pool_name / db_role
final_outcome = COMMITTED | ABORTED | UNKNOWN
~~~

This is an **illustrative telemetry schema**, not fields built into `SQLException`. Do not log credentials, full SQL parameters, personal data, or raw connection strings containing secrets.

Key metrics:

- Transaction retry success rate and attempt distribution.
- Counts of `40001` and `40P01` by operation, DB role, and deployment.
- Timeouts, connection acquisition failures, pool active/pending counts, saturation.
- Ratio of unknown-commit cases requiring reconciliation.
- Duplicate requests prevented by idempotency keys.
- Exhausted retries, cancellations, and rollback failures.
- p95/p99 latency **including** backoff time and retry attempts.

If retry attempts climb, you may need to improve transaction isolation/workload, lock ordering, indexes, transaction duration, or pool sizing rather than merely increasing maxRetries.

## 15. Integration Testing Plan

### 15.1. Classifier Unit Tests

Use fixtures with explicit SQLState and phase:

| Test | Phase | Expected |
| --- | --- | --- |
| `SQLTransactionRollbackException` / `40001` | WORK | `RETRY_WHOLE_TRANSACTION` |
| `SQLException("40P01")` | WORK | `RETRY_WHOLE_TRANSACTION` |
| `SQLException("23505")` | WORK | `FAIL_FAST` by default |
| `SQLTransientConnectionException("08006")` | ACQUIRE | `RETRY_CONNECTION` |
| `SQLTimeoutException` | WORK | `RECONCILE_FIRST` |
| `SQLTransientConnectionException("08006")` | COMMIT | `RECONCILE_FIRST` |
| `SQLRecoverableException` | WORK | `RECONCILE_FIRST` |
| `SQLException("42601")` | WORK | `FAIL_FAST` |
| Generic `SQLTransientException` without SQLState | WORK | `FAIL_FAST` for conservative policy |
| `40001` with `replaySafe=false` | WORK | No auto-replay |
| `40001` with exhausted retry budget | WORK | Propagate original SQLException |
| `40001` with rollback failure | WORK | Do not retry; attach suppressed rollback error |

### 15.2. Integration Tests with PostgreSQL

In a test DB where you control data/transactions:

1. Create a reproducible **serialization failure** scenario with two concurrent transactions and verify `40001`.
2. Ensure the callback re-runs **all read-and-decision logic**, not only the final UPDATE.
3. Verify each retry uses a **new transaction** and failed attempts leave no committed DB effects.
4. Induce a deadlock in the test environment if appropriate; verify `40P01` and bounded retries.
5. Test that unique constraint `23505` is not retried infinitely.
6. Simulate network drop at **COMMIT** and verify the service returns **unknown/reconcile** without creating extra business side effects.
7. Test sending the same idempotency key twice concurrently; DB has only **one logical result**.
8. Test rollback failures/close failures, connection pool exhaustion, and driver SQLState mappings.
9. Test cancellation, deadlines, and thundering herd to calibrate jitter.
10. Test duplicate delivery from queues/webhooks and consumer deduplication when using an outbox.

Never run fault injection, connection kills, or deadlock stress tests on production just for learning exercises.

## 16. Real-World Case: Order Creation and Inventory Decrement

Suppose a business operation:

~~~text
REQUEST (stable request_id)
    |
    v
Check if request_id already processed?
    |
    +--> Committed, matching payload -> return stored result
    |
    +--> Pending/unknown -> reconcile per policy
    |
    +--> Does not exist -> BEGIN TRANSACTION
          |
          +--> Check inventory and business constraints
          +--> Decrement inventory
          +--> Insert order
          +--> Insert request-id record + outbox event
          |
          +--> COMMIT
                |
                +--> Success -> return order id
                |
                +--> 40001 -> rollback, retry whole unit
                |
                +--> 08006 -> outcome unknown, reconcile by request_id
~~~

Key points to note:

- Retry the whole unit if PostgreSQL aborts with `40001`; **inventory decisions must be recomputed**.
- Side effects like publishing events go into an **outbox**, never sent to the broker before commit.
- A stable request ID and unique constraint identify duplicate requests from clients/workers.
- If connection drops at COMMIT, query the request ID from a new connection before re-attempting.
- If the request ID already exists with a different payload, treat it as a conflict to handle, not a duplicate success.
- If inventory is insufficient, that is a business outcome; **do not retry** just hoping it succeeds.

## 17. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `catch(SQLException) -> retry` | Duplicate writes, load storm, hidden logic bugs | Classify SQLState/subclass/phase and side effects |
| `instanceof SQLTransientException` is enough | Timeouts/dropped connections can have unknown outcomes | Not synonymous with replay-safe |
| Retrying only the failing SQL after `40001` | Uses stale snapshot and old decisions | Retry **entire transaction** |
| Retrying on the same aborted Connection | Driver/session state may be corrupted | Roll back/close, new transaction |
| `COMMIT` throwing `08006` assumed to be rollback | Server may have committed | Reconcile by business idempotency key |
| Treating `23505` as always transient | Can be a genuine duplicate | Fail fast or apply explicit business policy |
| Ignoring rollback error | Unknown whether transaction rolled back | Attach suppressed, stop retrying |
| Sending email inside transaction callback then retrying | Email sent twice | Transactional outbox/idempotent consumers |
| Using a new request ID per attempt | Loses deduplication capability | Keep stable request ID across all retries |
| Unbounded retries | Saturates pool/DB | Max attempts, deadline, jitter |
| Sleeping while holding connection/locks | Prolongs contention | Close attempt before backing off |
| Swallowing `InterruptedException` | Cannot cancel request | Re-interrupt and stop |
| Relying on exception message text | Fragile, localized/vendor-specific | SQLState + vendor code + phase |
| Applying `40P01` to all DBMSs | SQLState/vendor mappings differ | Driver-specific policy |
| Retrying across 3–4 layers simultaneously | Attempts multiply | Single retry owner and total budget |
| Treating `isValid(true)` as commit guarantee | Network can drop after check | Handle real SQL and unknown commit |
| Relying on a unit mock as real DB proof | Lacks real transactions/server | Integration tests with real rollback/commit |
| Not recording retry metrics | Blind to broken policies | Track phase, SQLState, attempts, outcome |

## 18. Knowledge Check Questions

**Question 1.** Does `SQLTransientException` mean an SQL write operation can definitely be re-run?

**Answer:** No. It is a JDBC classification of potentially temporary errors. A timeout or connection loss at COMMIT can have an unknown outcome; phase, semantics, and idempotency are required.

**Question 2.** PostgreSQL returns `40001`. Should you retry the final UPDATE or the entire transaction?

**Answer:** **The entire transaction**, including reading data and logic deciding SQL/values. Retry with a budget, new connection/transaction, and without replaying unsafe external side effects.

**Question 3.** What is PostgreSQL `40P01`?

**Answer:** Deadlock detected; can retry the whole transaction after rollback, subject to policy and max attempts.

**Question 4.** Why isn't `23505` retried by default?

**Answer:** A unique violation can be a real duplicate data error. Certain concurrency cases may be retried per PostgreSQL docs, but require a business-specific rule or idempotency reconciliation.

**Question 5.** When `connection.commit()` loses network reply, can you conclude it did not commit?

**Answer:** No. The server may have committed; if a connection/timeout error does not guarantee abort, reconcile using a stable business key instead of blind replay.

**Question 6.** What does `SQLRecoverableException` require?

**Answer:** At minimum closing the current connection and creating a new connection before retrying per the recovery contract; it does not mean the previous transaction definitely did not commit.

**Question 7.** Does retrying a rolled-back transaction require every SQL statement inside to be idempotent?

**Answer:** Not necessarily for database-only atomic effects when rollback is proven; however, side effects outside the database are not rolled back and must be idempotent or moved to an outbox.

**Question 8.** Why avoid `error.getMessage().contains("deadlock")`?

**Answer:** Messages vary across vendors, drivers, languages, and versions. Use verified SQLState, vendor code, and subclass.

**Question 9.** Should an idempotency key change or stay the same across retries?

**Answer:** **Stay the same** for the same logical business request. The previous result can be retrieved via the key when a response is lost.

**Question 10.** If `rollback()` throws SQLException, should you retry immediately?

**Answer:** Not by default. Rollback/connection health is unconfirmed; attach suppressed exception and stop or apply recovery per DB semantics.

**Question 11.** How does a timeout at ACQUIRE differ from a timeout at COMMIT?

**Answer:** At ACQUIRE no transaction work has started, so borrowing a new connection within budget is possible. At COMMIT, committed effects may exist while the client missed the reply, requiring reconciliation.

**Question 12.** Why not sleep between retries while still holding the old transaction?

**Answer:** It can hold locks/connection pool slots and worsen contention. Close/roll back the old attempt first, then back off with jitter.

**Question 13.** What does a JDBC retry unit test using dynamic proxies prove?

**Answer:** It proves classification logic and Java method call order per fixture. It **does not** prove real PostgreSQL/driver rollback, commit, or network drops.

**Question 14.** If a transaction callback calls an HTTP payment API, is retrying `40001` safe?

**Answer:** Not automatically. DB rollback does not undo HTTP payments. You need a provider idempotency key, outbox/saga, or protected side-effect design.

**Question 15.** Why shouldn't a driver close error after a successful commit trigger a retry?

**Answer:** Commit may have succeeded; a cleanup failure does not mean work failed. Track phase and outcome rather than using a catch over the whole resource scope to replay.

**Remember:** **Safe JDBC retry = error + timing/phase + business replayability**. PostgreSQL `40001` and many `40P01` cases allow retrying the **whole transaction** after rollback with a budget; `23505` usually requires failing/reconciling; connection loss/timeout at COMMIT is an **unknown outcome** and must be checked via a stable idempotency key. Separate DB transaction effects from non-DB side effects, use an outbox when needed, always open a new transaction, and never retry blindly.

### Current and Official Documentation

- [Oracle Java SE 26 — SQLException](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLException.html): SQLState, vendor code, nextException, causes.
- [Oracle Java SE 26 — SQLTransientException](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLTransientException.html): transient error group and subclasses.
- [Oracle Java SE 26 — SQLTransactionRollbackException](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLTransactionRollbackException.html): SQLState class 40, deadlock/serialization.
- [Oracle Java SE 26 — SQLRecoverableException](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLRecoverableException.html): recovery requiring a new connection.
- [Oracle Java SE 26 — SQLTimeoutException](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLTimeoutException.html): timeout is a transient subclass but does not confirm transaction outcome.
- [Oracle Java SE 26 — Connection](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Connection.html): autoCommit, commit, rollback, close.
- [PostgreSQL 18 — Serialization Failure Handling](https://www.postgresql.org/docs/18/mvcc-serialization-failure-handling.html): 40001, 40P01, 23505, and requirement to retry the complete transaction.
- [PostgreSQL 18 — Error Codes](https://www.postgresql.org/docs/18/errcodes-appendix.html): SQLState codes and error classes.
