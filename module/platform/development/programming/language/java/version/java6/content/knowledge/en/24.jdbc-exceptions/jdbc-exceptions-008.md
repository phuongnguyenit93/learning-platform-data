# Distinguishing Connection Recovery from Replaying a Statement

## 1. Core of the Lesson: Reconnect Is Not SQL Retry

When JDBC encounters a connection loss error, two very different actions exist:

- **Connection recovery**: closing/discarding the broken `Connection`, acquiring a new `Connection` from a `DataSource` or connection pool, and re-establishing required session state.
- **Statement/transaction replay**: re-sending an `INSERT`, `UPDATE`, `DELETE`, `SELECT`, or a sequence of statements in a previously attempted transaction.

**Obtaining a new connection does not prove the previous SQL execution rolled back.** The database may have recorded the change while the network lost the acknowledgment. Automatically replaying a balance increment, funds transfer, order write, or event emission can cause the application to execute the business effect **twice**.

~~~text
Application                              DB server
    |                                       |
    |---- INSERT payment ------------------>|
    |                                       | write
    |---- COMMIT -------------------------->| commit completed
    |                                       |
    X---- acknowledgement lost <------------X
    |                                       |
    | JDBC throws SQLException             |
    | (client sees failure)                 |
    |                                       |
    |---- request NEW Connection ---------->|  connection recovered
    |                                       |
    |---- replay INSERT again?             |  MAY DOUBLE WRITE
~~~

A client-side exception sometimes indicates only that **the client did not receive the result**, not that the server **did not execute** the operation.

**Safety principle:** reconnect to restore communication; replay only when **the transaction is known to have rolled back/not started**, or when **idempotency and reconciliation** are designed to guarantee the business effect is not duplicated.

### Learning Objectives

1. Explain `SQLRecoverableException`, `SQLTransientConnectionException`, `SQLTransactionRollbackException`, `SQLTimeoutException`, and the limits of relying solely on exception class.
2. Distinguish errors **before sending SQL**, errors **during execute**, and errors **during COMMIT** (outcome may be unknown).
3. Close the old connection/acquire a new connection without reusing consumed `PreparedStatement`, `ResultSet`, `Savepoint`, transaction, or streams.
4. Write bounded retries for **connection acquisition before any SQL**.
5. Understand idempotency keys/UNIQUE constraints, reading results from an authoritative DB, and handling key collisions/duplicate requests.
6. Test a Java 17+ fixture simulating **COMMIT actually applying while ACK is lost**, then **only recovering the connection and verifying**, without replaying INSERT.
7. Know when you can retry the **entire transaction** after a confirmed rollback, and when you must return UNKNOWN status.

## 2. JDBC Contracts That Still Apply in Modern Java

The JDBC exception subclasses `SQLRecoverableException`, `SQLTransientException`, and `SQLTransactionRollbackException` were introduced in **Java 6/JDBC 4.0** and **remain in Java SE 26**. They are not obsolete APIs to be replaced by another library. The illustrative program uses **Java 17+** and try-with-resources — try-with-resources itself for `Connection`/`Statement`/`ResultSet` was supported starting in **Java 7/JDBC 4.1**, not first introduced in Java 6.

| API | Still-Relevant Meaning |
| --- | --- |
| `javax.sql.DataSource.getConnection()` | Acquire connection from config/pool; preferred in real apps over scattered `DriverManager` calls |
| `Connection` | A session with the DB; manages auto-commit, isolation, transaction boundaries, schema/catalog, resources |
| `PreparedStatement` | SQL statement with bind parameters, bound to the creating connection |
| `ResultSet` | Cursor/rows also bound to statement/connection; must be closed |
| `Connection.commit/rollback` | Complete or abort transaction when application manages directly |
| `Connection.isValid(timeoutSeconds)` | Checks whether the **current** connection is valid; says nothing about historical commits |
| `SQLException` | Classify errors by subtype, SQLState, vendor code, cause/chain |
| `SQLRecoverableException` | Operation may succeed after recovery steps and retrying **entire transaction/branch**; at minimum must close old/get new connection |

### 2.1. Exact Points About SQLRecoverableException

Oracle Java SE 26 Javadoc for `SQLRecoverableException` states: a previously failed operation **might be able to succeed** if the application performs recovery steps and retries the **entire transaction** (or a transaction branch in a distributed transaction). **At a minimum**, it must **close the current connection and acquire a new connection**.

What Javadoc **does not say**:

- It does not claim the previous statement **did not run**.
- It does not claim the previous COMMIT **rolled back**.
- It does not allow taking the old transaction and continuing it on the new connection.
- It does not permit replaying **only the last SQL statement** when a transaction had multiple statements.
- It does not prove idempotency or eliminate side effects outside the database.
- It does not guarantee a driver can recover all session-local state.

**Important distinction:** `SQLRecoverableException` **directly inherits from `SQLException`**, **not** a subtype of `SQLTransientException`. Recovering a session does not mean SQL is safe to retry.

## 3. Taxonomy: One Exception Is Not Enough to Decide Retry

| SQLException Type | Primary Meaning | Context-Appropriate Retry |
| --- | --- | --- |
| `SQLRecoverableException` | Recoverable after application steps; usually requires replacing connection | Close old connection, get new; replay transaction **only when proven safe** |
| `SQLTransientConnectionException` | Temporary connection failure (subclass `SQLTransientException`, SQLState class `08` or vendor-specific) | Retrying **`getConnection` before sending SQL** can be safe with a budget |
| `SQLNonTransientConnectionException` | Non-temporary connection problem (subclass `SQLNonTransientException`) | Fix auth/config/server first; do not hammer the DB |
| `SQLTransactionRollbackException` | DB reports transaction rollback (subclass `SQLTransientException`, SQLState class `40` or vendor-specific) | If rollback is confirmed, retry **entire transaction** under business rules |
| `SQLTimeoutException` | Operation/login/query timeout (subclass `SQLTransientException`) | **Do not** assume operation did not run; check outcome |
| `SQLIntegrityConstraintViolationException` | Primary/unique/foreign-key constraint violation | No blanket-retry. If same idempotency key, check payload/result |
| `SQLFeatureNotSupportedException` | Driver lacks optional feature/overload/mode | Retrying will not make the API implemented |
| Generic `SQLException` | Vendor may not return expected subclass | Inspect SQLState, vendor code, phase of execution, operation |

**Do not** infer that every `SQLTransientException` allows replaying writes. `SQLTimeoutException` is transient in the sense that retrying the operation might succeed, yet a timeout can happen **after the server already executed**.

### 3.1. Distinguishing SQLState and Java Class

- SQLState class `08` usually relates to connection errors.
- Class `40` usually relates to transaction rollbacks.
- SQLState from `getSQLState()` can be **null**; drivers may use vendor-specific codes.
- `SQLRecoverableException` may carry class `08`, but not every instance is required to have that SQLState.
- `SQLTimeoutException` has no single fixed standard SQLState per Javadoc.

Therefore `e.getSQLState().startsWith("08")` can throw NPE when state is null, and even if true it **does not** prove a prior `INSERT` did not commit.

### 3.2. Minimal Classifier for Diagnostics Only

~~~java
static String describe(SQLException e) {
    String state = e.getSQLState();
    String stateClass = (state != null && state.length() >= 2)
            ? state.substring(0, 2) : "UNKNOWN";
    return e.getClass().getSimpleName() + ":SQLStateClass=" + stateClass;
}
~~~

This is only a **method snippet** requiring `import java.sql.SQLException`; it describes the error for filtered logs and **must not** decide automatic replay based on the returned string.

## 4. Which Phase Failed Makes the Biggest Difference

| Phase | Known Fact | Practical Decision |
| --- | --- | --- |
| **A — getConnection fails before SQL** | This request sent no statements over the requested connection | May perform bounded acquisition retry |
| **B — connection breaks before execute** | No side-effecting statement sent yet (under controlled flow) | Replace connection, start over when valid |
| **C — execute sent, no response received** | **Uncertain** what DB did | Do not blindly replay writes |
| **D — UPDATE succeeded, transaction uncommitted** | Client received statement result, yet transaction is incomplete | Ensure rollback/transaction manager handling; do not simply continue on a new connection |
| **E — COMMIT sent, ACK lost** | **UNKNOWN**: commit may have succeeded or not | Reconcile on authoritative DB; never assume rollback |
| **F — DB confirms transaction rollback** | Transaction did not commit per contract/vendor | May retry **entire transaction** if safe |
| **G — DB confirms COMMIT success** | Work completed | Do not replay work; same business request uses stored result |
| **H — Pure SELECT fails** | Usually no data mutation | Query retry may be reasonable if consistency/side effects are reviewed |

### 4.1. Failure at COMMIT: “Outcome Unknown” Does Not Mean Failed Write

~~~text
BEGIN
  INSERT payment_records (request_id, amount)
  UPDATE accounts SET ...
  INSERT outbox ...
COMMIT  -------------> DB applies COMMIT
                       X ACK lost
Java receives SQLException
                       |
                  UNKNOWN
                       |
              New Connection
                       |
              Query requestId
                 /           \
          FOUND/MATCH        NOT FOUND/UNCERTAIN
             |                    |
          Report done      Reconcile per DB consistency,
                           unique constraint and policy
~~~

With replicated databases, reading immediately from a **lagging read replica** may return NOT FOUND even though primary committed. You must query an **authoritative source with appropriate consistency**, and never interpret “row not yet visible” as absolute proof of no commit while failover/lag/race remain possible.

### 4.2. Auto-Commit Also Has Uncertainty

JDBC `Connection` defaults to auto-commit mode unless changed by pool/framework. If:

~~~java
int updated = ps.executeUpdate();
~~~

throws an exception due to lost response after DB execution, the command may **have auto-committed** even though the application never called `connection.commit()`. Thus **“no commit call seen in Java code” is not enough to prove rollback**.

### 4.3. setAutoCommit(true) Is Not a Harmless Reset Button

In JDBC, switching `setAutoCommit` from false to true while a transaction is active can **commit the transaction**. If code cleans up with `connection.setAutoCommit(true)` inside `finally` without resolving the transaction, it can accidentally commit.

With pooled connections, let the transaction manager/pool reset according to tested policy; never casually toggle auto-commit after a commit failure.

## 5. A New Connection Is Not the Old Session

A `Connection` represents a session. When closing the old connection and acquiring a new one:

- Old `PreparedStatement` and `ResultSet` cannot be moved to the new connection.
- `Savepoint`, active transactions, locks, and open cursors do not transfer to the new session.
- Auto-commit, isolation, read-only, schema, and catalog may need to be reconfigured.
- Tenant-specific variables, database roles, time zone, temporary tables, and vendor session settings may be lost.
- Stream parameters may already have been consumed to EOF and cannot be reused.
- Driver/pool may perform some session initialization, but there is no universal guarantee for custom session state.
- When using XA/distributed transactions, the coordinator/framework is responsible for branch recovery; do not create a separate transaction and pretend to continue the old branch.

### 5.1. Close Broken Connection and Create Fresh Resources

~~~text
FAILED CONNECTION
  - PreparedStatement  (invalid)
  - ResultSet          (invalid)
  - Savepoint          (invalid)
  - Transaction state  (not portable)
       |
       X close/discard
       |
NEW CONNECTION
  - NEW PreparedStatement
  - NEW ResultSet
  - NEW transaction if replay policy allows
~~~

Do not store `PreparedStatement` in a static field reused across connection failures. Do not share a `Connection` across concurrent requests unless explicitly allowed by driver/pool.

### 5.2. isValid Does Not Confirm Commit Status

`Connection.isValid(int timeout)` from JDBC 4.0 checks whether an open connection is valid. It **does not** know whether a transaction on an old connection committed or rolled back, does not restore SQL session state, does not verify side effects, and does not guarantee the next query will succeed.

A new connection with `isValid(1)==true` should only be understood as “the connection path is currently valid per driver”, **not** “the previous transaction did not run”.

## 6. Runnable Java 17+: Recover Without Replaying INSERT

The standalone example `RecoveryVsReplayDemo.java` builds a `FakeDataSource` and Java dynamic proxies simulating `Connection`/`PreparedStatement`/`ResultSet`.

Scenarios tested:

1. The first `DataSource.getConnection()` fails **before any SQL** with `SQLTransientConnectionException`; the second attempt acquires a connection successfully.
2. An INSERT is bound, `commit()` in the fake **applies the record**, then intentionally throws `SQLRecoverableException` to simulate a **lost ACK**.
3. The application **closes the old connection** via try-with-resources.
4. A **new** connection executes SELECT by `request_id` and verifies the row exists.
5. **No INSERT replay**, mock write count is strictly 1.
6. Verifies the exception hierarchy that `SQLRecoverableException` differs from `SQLTransientException`.

**Important note:** FakeDb uses a `HashMap`, not a database, and proxies execute no real SQL. This is a **contract/decision test** teaching a safe flow, not a reference JDBC driver or proof of PostgreSQL/MySQL/Oracle/SQL Server capabilities.

### 6.1. File RecoveryVsReplayDemo.java — Complete Source

~~~java
import java.io.PrintWriter;
import java.lang.reflect.*;
import java.sql.*;
import java.util.*;
import java.util.logging.Logger;
import javax.sql.DataSource;

public final class RecoveryVsReplayDemo {
    private static void check(boolean value, String reason) {
        if (!value) throw new AssertionError(reason);
    }

    static final class FakeDb {
        final Map<String, Long> committed = new HashMap<>();
        int physicalWrites;
    }

    static final class FakeDataSource implements DataSource {
        final FakeDb db = new FakeDb();
        boolean failFirstAcquire = true;
        boolean loseFirstCommitAcknowledgment = true;
        int acquisitionFailures;
        int opened;
        int closed;

        @Override public Connection getConnection() throws SQLException {
            if (failFirstAcquire) {
                failFirstAcquire = false;
                acquisitionFailures++;
                throw new SQLTransientConnectionException(
                        "Simulated pool checkout failure", "08001");
            }
            opened++;
            return new FakeSession(this).proxy();
        }

        @Override public Connection getConnection(String user, String password)
                throws SQLException {
            return getConnection();
        }
        @Override public PrintWriter getLogWriter() { return null; }
        @Override public void setLogWriter(PrintWriter out) {}
        @Override public void setLoginTimeout(int seconds) {}
        @Override public int getLoginTimeout() { return 0; }
        @Override public Logger getParentLogger() { return Logger.getLogger("demo"); }
        @Override public <T> T unwrap(Class<T> iface) throws SQLException {
            if (iface.isInstance(this)) return iface.cast(this);
            throw new SQLException("Not a wrapper");
        }
        @Override public boolean isWrapperFor(Class<?> iface) {
            return iface.isInstance(this);
        }
    }

    static final class FakeSession implements InvocationHandler {
        final FakeDataSource source;
        boolean closed;
        boolean autoCommit = true;
        String pendingKey;
        long pendingAmount;

        FakeSession(FakeDataSource source) { this.source = source; }

        Connection proxy() {
            return (Connection) Proxy.newProxyInstance(
                    Connection.class.getClassLoader(),
                    new Class<?>[]{Connection.class}, this);
        }

        private PreparedStatement statement(String sql) {
            InvocationHandler h = new InvocationHandler() {
                String requestId;
                long amount;
                boolean statementClosed;

                @Override public Object invoke(Object proxy, Method m, Object[] args)
                        throws Throwable {
                    if (statementClosed && !m.getName().equals("isClosed"))
                        throw new SQLException("Statement closed", "07000");
                    switch (m.getName()) {
                        case "setString":
                            check(((Integer) args[0]) == 1, "request id index");
                            requestId = (String) args[1];
                            return null;
                        case "setLong":
                            check(((Integer) args[0]) == 2, "amount index");
                            amount = (Long) args[1];
                            return null;
                        case "executeUpdate":
                            check(sql.startsWith("INSERT INTO payment_records"),
                                    "unknown INSERT");
                            check(!autoCommit, "transaction required");
                            check(requestId != null && amount > 0, "invalid payment");
                            pendingKey = requestId;
                            pendingAmount = amount;
                            return 1;
                        case "executeQuery":
                            check(sql.startsWith("SELECT amount_cents FROM payment_records"),
                                    "unknown SELECT");
                            Long value = source.db.committed.get(requestId);
                            return resultSet(value);
                        case "close": statementClosed = true; return null;
                        case "isClosed": return statementClosed;
                        default: throw new SQLFeatureNotSupportedException(
                                "Fixture statement: " + m.getName());
                    }
                }
            };
            return (PreparedStatement) Proxy.newProxyInstance(
                    PreparedStatement.class.getClassLoader(),
                    new Class<?>[]{PreparedStatement.class}, h);
        }

        private static ResultSet resultSet(Long value) {
            InvocationHandler h = new InvocationHandler() {
                boolean beforeFirst = true;
                boolean rowActive;
                boolean closedResult;
                @Override public Object invoke(Object proxy, Method m, Object[] args)
                        throws Throwable {
                    switch (m.getName()) {
                        case "next":
                            if (closedResult) throw new SQLException("ResultSet closed");
                            if (!beforeFirst) return false;
                            beforeFirst = false;
                            rowActive = value != null;
                            return rowActive;
                        case "getLong":
                            if (!rowActive) throw new SQLException("Cursor not on row");
                            return value.longValue();
                        case "close": closedResult = true; return null;
                        case "isClosed": return closedResult;
                        default: throw new SQLFeatureNotSupportedException(
                                "Fixture result: " + m.getName());
                    }
                }
            };
            return (ResultSet) Proxy.newProxyInstance(
                    ResultSet.class.getClassLoader(),
                    new Class<?>[]{ResultSet.class}, h);
        }

        @Override public Object invoke(Object proxy, Method m, Object[] args)
                throws Throwable {
            switch (m.getName()) {
                case "setAutoCommit": autoCommit = (Boolean) args[0]; return null;
                case "getAutoCommit": return autoCommit;
                case "prepareStatement":
                    if (closed) throw new SQLException("Connection closed", "08003");
                    return statement((String) args[0]);
                case "commit":
                    if (closed) throw new SQLException("Connection closed", "08003");
                    if (autoCommit) throw new SQLException("Auto-commit enabled");
                    if (pendingKey != null) {
                        if (!source.db.committed.containsKey(pendingKey)) {
                            source.db.committed.put(pendingKey, pendingAmount);
                            source.db.physicalWrites++;
                        }
                        pendingKey = null;
                    }
                    if (source.loseFirstCommitAcknowledgment) {
                        source.loseFirstCommitAcknowledgment = false;
                        throw new SQLRecoverableException(
                                "Commit applied, acknowledgment lost (fixture)", "08006");
                    }
                    return null;
                case "rollback": pendingKey = null; return null;
                case "close":
                    if (!closed) {
                        closed = true;
                        source.closed++;
                    }
                    return null;
                case "isClosed": return closed;
                case "isValid": return !closed;
                default: throw new SQLFeatureNotSupportedException(
                        "Fixture connection: " + m.getName());
            }
        }
    }

    static Connection acquireBeforeSql(DataSource source, int maxAttempts)
            throws SQLException {
        check(maxAttempts > 0, "maxAttempts must be positive");
        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            try {
                return source.getConnection();
            } catch (SQLTransientConnectionException e) {
                if (attempt == maxAttempts) throw e;
                // Test only. Real systems need bounded delay/jitter/deadline.
            }
        }
        throw new AssertionError("unreachable");
    }

    public static void main(String[] args) throws Exception {
        FakeDataSource source = new FakeDataSource();

        Connection original = acquireBeforeSql(source, 2);
        check(source.acquisitionFailures == 1, "expected one checkout failure");
        System.out.println("acquisition-retried-before-sql=true");

        boolean outcomeUnknown = false;
        try (original) {
            original.setAutoCommit(false);
            try (PreparedStatement insert = original.prepareStatement(
                    "INSERT INTO payment_records(request_id, amount_cents) VALUES (?, ?)")) {
                insert.setString(1, "request-42");
                insert.setLong(2, 500L);
                check(insert.executeUpdate() == 1, "insert");
            }
            try {
                original.commit();
                throw new AssertionError("expected lost commit acknowledgment");
            } catch (SQLRecoverableException e) {
                check("08006".equals(e.getSQLState()), "SQLState");
                outcomeUnknown = true;
                System.out.println("commit-outcome=UNKNOWN_TO_CLIENT");
            }
        }
        check(original.isClosed(), "failed connection should be closed");
        check(outcomeUnknown, "commit result should be unknown");
        check(source.db.physicalWrites == 1, "first commit should apply once");

        try (Connection recovered = source.getConnection();
             PreparedStatement query = recovered.prepareStatement(
                     "SELECT amount_cents FROM payment_records WHERE request_id = ?")) {
            query.setString(1, "request-42");
            try (ResultSet rows = query.executeQuery()) {
                check(rows.next(), "durable record not found");
                check(rows.getLong(1) == 500L, "wrong amount");
                check(!rows.next(), "duplicate idempotency key");
            }
            check(recovered.isValid(1), "new connection invalid");
            System.out.println("new-connection-valid=true");
        }
        System.out.println("replayed-insert=false");
        System.out.println("verified-amount-cents=" +
                source.db.committed.get("request-42"));
        System.out.println("physical-inserts=" + source.db.physicalWrites);
        check(source.closed == 2 && source.opened == 2,
                "connections should be closed and reacquired");

        SQLException recoverable = new SQLRecoverableException("recover", "08006");
        SQLException rollback = new SQLTransactionRollbackException("deadlock", "40001");
        System.out.println("recoverable-is-transient=" +
                (recoverable instanceof SQLTransientException));
        System.out.println("rollback-is-transient=" +
                (rollback instanceof SQLTransientException));
        System.out.println("tests=PASS");
    }
}
~~~

### 6.2. Compile and Run Commands

~~~bash
javac -encoding UTF-8 --release 17 RecoveryVsReplayDemo.java
java RecoveryVsReplayDemo
~~~

**Exact stdout** verified on **OpenJDK 24** targeting Java 17:

~~~text
acquisition-retried-before-sql=true
commit-outcome=UNKNOWN_TO_CLIENT
new-connection-valid=true
replayed-insert=false
verified-amount-cents=500
physical-inserts=1
recoverable-is-transient=false
rollback-is-transient=true
tests=PASS
~~~

### 6.3. What Do These Results Actually Say?

- `acquisition-retried-before-sql=true`: `getConnection` retry occurred strictly **before sending any SQL**.
- `commit-outcome=UNKNOWN_TO_CLIENT`: the fake DB applied the commit while the client received no acknowledgement; the exact scenario where an `SQLRecoverableException` cannot prove rollback.
- `new-connection-valid=true`: old connection closed, new connection acquired and checked with `isValid(1)`.
- `replayed-insert=false`: the program **did not re-send INSERT** after the commit failure.
- `verified-amount-cents=500` and `physical-inserts=1`: querying on the new connection found the mock row by request ID, simulating reconciliation.
- `recoverable-is-transient=false`: matches hierarchy; recoverable inherits directly from `SQLException`.
- `rollback-is-transient=true`: `SQLTransactionRollbackException` inherits from `SQLTransientException`.
- `tests=PASS`: assertions and connection resource closes passed.

**Do not overgeneralize:** a fake `HashMap` lacks durable transactions, WAL, networking, locking, failover, TLS, snapshot isolation, constraints, or a real database driver. The result tests only **application decision logic**. Proving no duplicate writes in production requires a real database, unique constraints/transactions, and chaos testing.

### 6.4. Limitations of the Acquisition Retry Demo

`acquireBeforeSql` intentionally **does not wait** between attempts so the lab runs fast, whereas production needs **bounded retries, exponential backoff, jitter, total deadline, cancellation, pool acquisition timeout, and circuit breaker**. Never copy the immediate retry loop verbatim into high-concurrency services. What makes the example relatively safe is that **no SQL was sent before acquisition failed**.

## 7. Idempotency Key: A Crucial Condition for Safe Write Replay

When a business request can be resent by an HTTP client, queue consumer, or job scheduler, the application must use the **same request ID** for the same logical operation. The database should enforce uniqueness of requestId inside the **same transaction** as the business changes.

Conceptual schema:

~~~sql
-- Illustrative DDL; adjust for your specific DBMS.
CREATE TABLE payment_records (
    request_id VARCHAR(128) NOT NULL UNIQUE,
    amount_cents BIGINT NOT NULL
);
~~~

This is a minimal schema for explanation; production needs tenant/account/currency/status/payloadHash, response record, and possibly an outbox. **The UNIQUE constraint must genuinely be DB-enforced**; an in-JVM Map or SELECT-then-INSERT **cannot prevent races** across two servers.

### 7.1. Compile-Only Example with Real DataSource

File `PaymentRepositoryExample.java`:

~~~java
import java.sql.*;
import java.util.Objects;
import java.util.OptionalLong;
import javax.sql.DataSource;

public final class PaymentRepositoryExample {
    private final DataSource source;

    public PaymentRepositoryExample(DataSource source) {
        this.source = Objects.requireNonNull(source);
    }

    public static final class CommitOutcomeUnknown extends Exception {
        public CommitOutcomeUnknown(String message, SQLException cause) {
            super(message, cause);
        }
    }

    // payment_records.request_id must have a DB-enforced UNIQUE constraint.
    // All business changes in the operation must share this same transaction.
    public void insertOnce(String requestId, long cents)
            throws SQLException, CommitOutcomeUnknown {
        if (requestId == null || requestId.isBlank() || cents <= 0) {
            throw new IllegalArgumentException("Invalid payment parameters");
        }
        try (Connection connection = source.getConnection()) {
            connection.setAutoCommit(false);
            try (PreparedStatement insert = connection.prepareStatement(
                    "INSERT INTO payment_records(request_id, amount_cents) VALUES (?, ?)")) {
                insert.setString(1, requestId);
                insert.setLong(2, cents);
                insert.executeUpdate();
            } catch (SQLException beforeCommit) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    beforeCommit.addSuppressed(rollbackFailure);
                }
                throw beforeCommit;
            }

            try {
                connection.commit();
            } catch (SQLException duringCommit) {
                throw new CommitOutcomeUnknown(
                        "Commit status unknown: reconcile requestId on authoritative DB",
                        duringCommit);
            }
        }
    }

    // Query an authoritative, appropriately consistent database, not a lagging replica.
    public OptionalLong findCommittedAmount(String requestId) throws SQLException {
        try (Connection connection = source.getConnection();
             PreparedStatement query = connection.prepareStatement(
                     "SELECT amount_cents FROM payment_records WHERE request_id = ?")) {
            query.setString(1, requestId);
            try (ResultSet rows = query.executeQuery()) {
                if (!rows.next()) return OptionalLong.empty();
                return OptionalLong.of(rows.getLong("amount_cents"));
            }
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 PaymentRepositoryExample.java
~~~

This code **compiled successfully** on OpenJDK 24 with `--release 17`, but **has no `main` and has not run against a real DB**. Integration requires a `DataSource`, real tables/schema, and DB-vendor-specific tests. Do not claim this snippet was tested for commit/rollback on a production DB.

### 7.2. Why Raise CommitOutcomeUnknown Instead of Retrying?

In `insertOnce`, when `commit` throws `SQLException`, the application **does not know** whether the transaction committed. The code elevates the error to `CommitOutcomeUnknown` so the caller performs **reconciliation**, rather than catching and immediately re-sending INSERT.

`findCommittedAmount` opens a **new connection** and queries by the **stable requestId**. If a row with the same amount (and in real apps also currency, target, payloadHash) is found, there is proper evidence that the DB recorded the operation. If the query finds no row, **do not automatically conclude rollback** while replica lag, failover, network delay, unfinished transactions, or unclear consistency policies exist.

### 7.3. SQL Error Before Commit

In the example, the catch before `commit` attempts `rollback()` and attaches any rollback error as suppressed. However, **calling rollback does not mean knowing for sure rollback succeeded** if the connection already dropped or rollback also threw. In sensitive systems, an I/O error during statement execution may still require UNKNOWN status/reconciliation; do not take “entered catch before commit” as proof all side effects were cancelled, especially with auto-commit, DDL implicit commits, and external side effects.

### 7.4. Same Key with Different Payload Must Be a Conflict

If requestId `req-42` was used for a payment of 500, a subsequent request with the same ID but amount 900 **must not** automatically return success. Store a payload hash/identity and compare. An `SQLIntegrityConstraintViolationException` when inserting the same key can be a genuine duplicate or a key collision; **never catch every unique violation and silently treat it as success**.

### 7.5. Idempotency Keys Do Not Protect Every Side Effect

A UNIQUE row only prevents duplicating that row. If you call an email service, payment gateway, or message broker **outside the DB transaction**, a replay may still double-send even if INSERT hits a unique conflict.

For events, the **transactional outbox** pattern stores the business update + outbox record in the **same DB transaction**; a worker sends messages with stable IDs and consumers deduplicate/are idempotent. Even so, you must design around downstream systems; **JDBC does not automatically provide end-to-end exactly-once**.

## 8. Retry After Deadlock/Rollback: Usually Must Re-Run Entire Transaction

`SQLTransactionRollbackException` can occur when the DB terminates a transaction, e.g., deadlock victim/serialization failure per vendor. If the **DB confirms the entire transaction rolled back**, an application can retry the transaction **from the beginning** provided:

- Same business requestId and payload, with an idempotency mechanism.
- No non-DB side effects already occurred before rollback, or they are protected by outbox/dedup.
- All statements, constraints, locks, and invariants execute in a **new transaction**.
- Inputs/queries are re-fetched under proper isolation; do not reuse old state/cursors as if the snapshot stayed unchanged.
- Attempt count and duration are bounded with backoff/jitter.
- If concurrency/DB overload remains too high, fail cleanly after budget rather than retrying infinitely.

**Never retry only the final statement** of a three-step transaction, because the earlier steps may have rolled back and no longer exist.

### 8.1. DB-Confirmed Rollback Differs from “rollback() Was Called”

If the connection broke before COMMIT, calling `connection.rollback()` may throw. A failed rollback call **does not** confirm the DB rolled back. Similarly, if COMMIT was already in progress, the transaction outcome may still be UNKNOWN.

In JTA/XA, the transaction coordinator is responsible for recovering the transaction branch. Never write your own SQL retry loop on a new connection to bypass the coordinator.

## 9. SELECT Can Be Retried, Subject to Consistency

Pure SELECTs usually carry less risk than INSERT/UPDATE, yet cannot be called unconditionally safe:

- `SELECT ... FOR UPDATE` acquires locks and usually sits inside a transaction, not harmless read-only.
- Stored functions/procedures inside SELECT can have side effects.
- Data can change between two SELECTs; a fresh query need not return the same snapshot.
- `OFFSET/LIMIT` paging and streaming ResultSets can lose order/duplicate/skip rows if restarted midway.
- Multi-table reporting queries need a consistent transaction/snapshot, not stitched results from two separate connections.
- Session tenant/schema/roles set on the old connection must be re-applied on the new connection.
- A half-read ResultSet cannot resume its cursor position simply by acquiring a new Connection.

Therefore, when replaying read-only queries, define a **consistency contract** and keep a retry budget. A UI product list may tolerate fresher data; financial reports or ledger snapshots have stricter requirements.

## 10. Timeouts and Exception Handling Are Not Auto-Retry Buttons

### 10.1. SQLTimeoutException

`SQLTimeoutException` is used when a timeout specified by a JDBC API expires. It is a subclass of `SQLTransientException`, yet **does not guarantee** the command has not executed or committed on the server. Statement cancellation and transaction state depend on the driver/DBMS.

Do not write “catch `SQLTimeoutException` → call executeUpdate again”. First check whether the statement was sent, auto-commit mode, whether business results already appeared, and whether an idempotency key exists.

### 10.2. Non-Transient Connection Errors

If `SQLNonTransientConnectionException` results from wrong credentials, bad DNS config, incompatible driver version, missing privileges, or an invalid JDBC URL, infinite retries will not solve it. Fix configuration, secrets, server availability, driver artifact, or privileges.

### 10.3. SQLRecoverableException Does Not Auto-Reset Transaction State

At a minimum per Oracle Javadoc, close old/get new. At that point, the application must re-establish transaction/session settings **in a controlled way** before doing other work. When using a framework/pool, separate framework responsibilities from repository code; avoid two retry layers multiplying and causing a retry storm.

### 10.4. Do Not Use Class.forName/Autoreconnect as a Business Retry Solution

Since JDBC 4.0, drivers are discovered automatically via Service Provider; calling `Class.forName` manually **does not resolve ambiguous commits**. A driver's auto-reconnect option also **cannot** guarantee complete transaction business logic/idempotency and session state. Never assume driver reconnect means safe replay.

## 11. Realistic Retry Policy: Bounds, Backoff, Deadline, and Circuit Breaker

For **acquisition before SQL**, bounded retries can look like:

~~~java
static Connection acquireBeforeSql(DataSource ds, int attempts)
        throws SQLException {
    for (int i = 1; i <= attempts; i++) {
        try {
            return ds.getConnection();
        } catch (SQLTransientConnectionException e) {
            if (i == attempts) throw e;
            // Production: exponential backoff + jitter + deadline.
        }
    }
    throw new AssertionError("unreachable");
}
~~~

This is a **method snippet** requiring `java.sql.*` and `javax.sql.DataSource` imports, equivalent to the fixture in section 6. **Retry only connection acquisition before SQL**. In production, replace the comment with your application/framework's tested retry policy; do not build multiple independent retry layers.

### 11.1. Production Constraints

- Limit attempt counts and total deadline; never increase delays without bound.
- Exponential backoff with jitter so multiple services do not cause a retry cascade when the DB is overloaded.
- Respect interruption/cancellation; never swallow `InterruptedException` when using `Thread.sleep`.
- Pool acquisition timeouts and circuit breakers to shed load during DB outages.
- Retry only justifiable errors; never auth/syntax/feature unsupported.
- Do not repeat operations that already produced side effects without confirming replay policy.
- Monitor failure rates, borrowed pool connections, wait times, timeouts, and connection invalidations.
- Protect sensitive data in logs; never record raw JDBC URLs with passwords/SQL parameters.

### 11.2. A Program Must Distinguish Four Scopes

~~~text
1. Acquisition retry:  no SQL yet, only getConnection
2. Statement retry:    repeat one SQL (must know side effects!)
3. Transaction retry:  repeat ENTIRE transaction (needs rollback certainty/idempotency)
4. Request retry:      client resends entire business operation (needs requestId/dedup)
~~~

A system combining HTTP client retries, message queue redelivery, ORM retries, and pool retries can cause **many executions** for a single business request if uncontrolled. Establish clear ownership and protect business effects with DB constraints/idempotency rather than assuming another layer “probably won't retry”.

## 12. Observability and Debugging: Log the Exact Stage Without Leaking Secrets

Within `SQLException`, useful fields typically include:

- **Operation name:** `getConnection`, `executeUpdate`, `commit`, `rollback`, `executeQuery`.
- **Stage:** BEFORE_SQL, SQL_SENT, EXECUTE_RESPONSE_RECEIVED, COMMIT_SENT, ACK_RECEIVED.
- Exception subtype; `getSQLState()` (nullable), `getErrorCode()`.
- `getCause()`, `getNextException()`, suppressed rollback/close failures.
- Driver/version, DB product/version, transaction manager/pool version.
- Auto-commit, isolation/transaction configuration.
- Request ID/idempotency key, payload hash **rather than raw payment data**.
- Retry attempt, total elapsed, deadline, backoff.
- Reconciliation state: CONFIRMED_COMMITTED, CONFIRMED_NOT_APPLIED, or UNKNOWN.

Do not log credentials, full URLs with passwords, tokens, PII, payment details, or SQL with literal secrets. Never send raw SQLState/vendor exceptions to the UI as messages for end users.

### 12.1. Preserving Both Rollback/Close Errors Without Losing the Primary Error

When a transaction fails, rollback can also throw `SQLException`. If needed, attach the rollback error via `original.addSuppressed(rollbackFailure)` and throw original; avoid letting a rollback/close error obscure a lost COMMIT ACK event. Try-with-resources manages suppressed exceptions when close errors occur after a body error.

### 12.2. Three-State Outcomes

Do not force every transaction into boolean success/fail on network errors:

~~~text
CONFIRMED_COMMITTED
CONFIRMED_ROLLED_BACK / NOT_APPLIED (with appropriate evidence)
UNKNOWN / NEEDS_RECONCILIATION
~~~

**UNKNOWN does not mean the transaction rolled back.** If unverified, return a pending/unknown status and expose a requestId lookup API, rather than letting callers generate a fresh request on every timeout.

## 13. Common Mistakes and How to Avoid Them

| Bad Habit | Risk | Right Practice |
| --- | --- | --- |
| Catch `SQLRecoverableException` and re-execute SQL | Prior COMMIT may have succeeded | Replace connection, reconcile outcome |
| Retry every `SQLException` | Syntax/auth/constraint errors are not transient | Classify exception + phase + operation |
| Use `isValid()` to gauge commit status | Only checks current connection | Query authoritative business record |
| Retry only last statement of multi-statement transaction | Broken invariants if whole transaction rolled back | Retry whole transaction when rollback confirmed |
| Retry `commit()` on broken session | Old commit outcome unknown | Close/replace, reconcile |
| Classify `SQLRecoverableException` as SQLTransientException | Wrong hierarchy | Read Javadoc: directly under SQLException |
| Treat SQLState `08` as “SQL did not run” | Error can happen after server commit | Stage-aware recovery |
| Treat timeout as “server did nothing” | Server may have executed | Idempotency/verify, vendor docs |
| Generate new requestId on every retry | Unique key cannot deduplicate | Keep same key per logical request |
| Use only in-memory Map to deduplicate | Multiple JVMs/races/restarts | DB-enforced UNIQUE + atomic transaction |
| Catch unique violation and return success | Same ID with different payload | Query result/payload hash; conflict if different |
| Read lagging replica and conclude row absent | False negative | Authoritative, appropriately consistent read |
| Call external API before commit then retry | External effect does not roll back | Transactional outbox/consumer dedup |
| Get new connection and reuse old PreparedStatement | Resources bound to old session | Recreate after confirming replay safety |
| Call `setAutoCommit(true)` in finally | May commit uncommitted transaction | Transaction manager or explicit commit/rollback |
| Retry without backoff | Adds load while DB is down | Bounded exponential backoff/jitter |
| Retry SELECT FOR UPDATE as read-only | Locks/side effects | Handle per transaction semantics |
| Keep consumed stream and retry | Missing/truncated payload | Reopen source if replay is permitted |
| Log full JDBC URL/PII | Leaks secrets | Filtered structured diagnostics |
| Ignore UNKNOWN outcomes | Prone to duplicate payments | Reconciliation/idempotency/request status |

## 14. Integration Testing: Mocks Do Not Replace a Real DB

The Java test in section 6 only simulates scenarios. Against a sandbox driver/database, verify:

| Scenario | Objective |
| --- | --- |
| `getConnection` error before SQL | Bounded acquisition, no statement replay |
| Pool returns stale connection | Close/evict session, establish new context |
| Connection dies mid-SELECT | Do not stitch mismatched cursors/snapshots |
| Connection dies on INSERT under auto-commit | No double INSERT |
| Connection dies mid-transaction | Do not continue old session |
| Connection loses ACK at COMMIT | UNKNOWN handling and authoritative reconciliation |
| Deadlock/serialization rollback | Bounded whole-transaction retry |
| Two clients with same requestId | UNIQUE constraint protects business effect |
| Same key with different payload | Conflict detected |
| Read replica lag | No false negative concluding rollback |
| Timeout/slow statement | Do not auto-replay writes |
| Tenant-specific session state | Properly restored when getting new connection |
| Outbox/external events | No double side effects |
| Driver/DB version change | Exception classification/recovery policy remains valid |
| Retry storm/load test | Backoff, pool size, circuit breaker |
| Cleanup failure | Statement/connection released, suppressed errors preserved |
| Security/logging | No credentials leaked; requestId exposes no sensitive info |

### 14.1. Fault Injection on COMMIT Must Hit the Exact Failpoint

A test that merely “kills the database at random” may miss the exact scenario where **COMMIT was applied yet ACK did not reach the client**. You need infrastructure/network proxies capable of injecting faults at specific points, then reconciling durable/audit data. Test only in a database sandbox, never against production payments/orders.

### 14.2. Assert Business Outcome, Not Just Reconnect

A reconnect test that PASSes while inserting two payment rows is a **failed** business test. Verify business effect counts, amount/target/currency, idempotency key, outbox event ID, resource leaks, retry attempts, and deadlines. Mock results only demonstrate flow; they do not prove an SQL vendor enforces exactly-once.

## 15. Self-Assessment Questions

**Question 1.** Does a successful reconnect prove the previous COMMIT rolled back?

**Answer:** No. It only restores connectivity; the transaction outcome must be verified separately.

**Question 2.** Does `SQLRecoverableException` inherit from `SQLTransientException`?

**Answer:** No; it directly inherits from `SQLException`. Javadoc requires at minimum closing old Connection/acquiring new Connection for recovery.

**Question 3.** Why does retrying `getConnection` before SQL differ from retrying `executeUpdate` after an error?

**Answer:** During acquisition, no SQL for this operation has been sent. After execute, the DB may have altered data/committed before losing the response.

**Question 4.** Does a timeout prove the statement did not commit?

**Answer:** No. `SQLTimeoutException` does not guarantee the server did not execute or rolled back; check operation/transaction semantics.

**Question 5.** Why not retry just the last statement after `SQLTransactionRollbackException`?

**Answer:** The entire transaction may have rolled back; preceding statements must re-execute in a new transaction.

**Question 6.** Why is a UNIQUE request_id needed?

**Answer:** The DB enforces uniqueness across concurrent requests; never rely on a Map or check-then-insert for cross-process protection.

**Question 7.** What if the same key arrives with a different amount?

**Answer:** Report a conflict, never automatically return success. Check request payload hash/identity.

**Question 8.** Why doesn't a replica not seeing a row prove rollback?

**Answer:** Replicas can lag or have different consistency; query authoritatively per protocol.

**Question 9.** Does `Connection.isValid(1)` know about transactions on an old connection?

**Answer:** No. It checks only the current connection.

**Question 10.** Are SELECTs always safe to retry?

**Answer:** No. SELECT FOR UPDATE, stored functions, snapshot/pagination, and session state can change the meaning of a replay.

**Question 11.** When reconnecting, can old PreparedStatements/ResultSets be reused?

**Answer:** No. They belong to the old connection and must be recreated if replay is allowed.

**Question 12.** How does a transactional outbox help?

**Answer:** Records event intent in the same DB transaction as the business update; delivery and consumer dedup reduce duplicate external side effects.

**Question 13.** Did `PaymentRepositoryExample` actually run SQL on a DB in this lesson?

**Answer:** No. The code compiled, but needs a real driver/DataSource/schema to run, unlike the executable mock.

**Question 14.** If `connection.rollback()` fails due to network loss, did the DB definitely roll back?

**Answer:** No. Treat the outcome as unclear and reconcile depending on error type/transaction phase.

### Exercises

1. Run `RecoveryVsReplayDemo` and explain the 9 stdout lines and why `physical-inserts=1`.
2. Set fixture `failFirstAcquire=false` and verify no checkout failure occurs (write a separate test).
3. Set `loseFirstCommitAcknowledgment=false` to observe the ACKed commit path and update assertions accordingly.
4. Create a mock case where commit fails **before** applying; make the client return UNKNOWN and prove reconciliation is needed instead of guessing.
5. Add a classifier distinguishing SQLState class `08`/`40` without auto-replaying.
6. Simulate `SQLTimeoutException` in `executeUpdate` and write a policy that does not auto-retry payments.
7. Create a sandbox DB with `payment_records(request_id UNIQUE)`, run `PaymentRepositoryExample`, and verify the same key does not double-write.
8. Ensure the same key with a different amount returns conflict after reading the authoritative result.
9. Write an outbox record in the same DB transaction, simulate duplicate queue delivery, and deduplicate by eventId.
10. Simulate replica lag; prove NOT FOUND on the replica is insufficient for rollback.
11. Test deadlock/serialization rollback on a test DB and retry the **full transaction** with a budget.
12. Measure reconnect/close counts, pool timeouts, and retry jitter during a brief DB outage.
13. Test SELECT paging/snapshot changes when a query restarts and design a consistency policy.
14. Write a status endpoint returning `CONFIRMED_COMMITTED`, `CONFIRMED_ROLLED_BACK`, or `UNKNOWN`.

## 16. Official Documentation and References

- [Oracle Java SE 26 — SQLRecoverableException](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLRecoverableException.html): at minimum close old/get new, potential retry of entire transaction/XA branch after recovery.
- [Oracle Java SE 26 — SQLTransientConnectionException](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLTransientConnectionException.html): transient connection errors, SQLState class 08.
- [Oracle Java SE 26 — SQLTransientException](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLTransientException.html): transient error classification.
- [Oracle Java SE 26 — SQLNonTransientConnectionException](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLNonTransientConnectionException.html): non-transient connection errors.
- [Oracle Java SE 26 — SQLTransactionRollbackException](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLTransactionRollbackException.html): transaction rollback, SQLState class 40.
- [Oracle Java SE 26 — SQLTimeoutException](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLTimeoutException.html): timeout exception semantics.
- [Oracle Java SE 26 — SQLException](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLException.html): SQLState, vendor codes, cause, and exception chain.
- [Oracle Java SE 26 — Connection](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Connection.html): auto-commit, commit/rollback, isValid, session lifecycle.
- [Oracle Java SE 26 — PreparedStatement](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/PreparedStatement.html): bind parameters/statement lifecycle.
- [Oracle Java SE 26 — ResultSet](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/ResultSet.html): cursor and lifecycle.
- [Oracle Java SE 26 — javax.sql.DataSource](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/javax/sql/DataSource.html): acquiring connections/pooling.
- [Oracle Java SE 26 — java.sql package summary](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/package-summary.html): JDBC 4.x history, current exception taxonomy.
- [Oracle Java SE 17 — SQLRecoverableException](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/SQLRecoverableException.html): confirms Java 17 target.
- [Microsoft Learn — Commit failure and idempotency](https://learn.microsoft.com/en-us/ef/core/miscellaneous/connection-resiliency): analysis of unknown commit outcome risks; documentation for another platform, though database transaction principles are not specific to JDBC.

**Remember:** `SQLRecoverableException` may require **closing the old connection + opening a new one**, but that is only **restoring communication**. A sent statement or in-flight COMMIT may have already mutated data before the client saw the error. Never auto-replay a write merely because “the connection recovered”; rely on **confirmed rollback** or designs with **idempotency keys/UNIQUE, transactions, authoritative reconciliation, and outbox** verified against a real DB. If the outcome cannot be determined, return **UNKNOWN**, never assuming “failed = not written”.
